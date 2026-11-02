"""A-share universe and stage-1 screen for the china-top-company skill, run in the Flame sandbox with baostock.

Run it through the `run_code` tool's `script` argument (`china-top-company/scripts/a_share_screen.py`). It keeps its work in /tmp/ashare, and the
long steps run as a detached process because a tool call may not outlive 420 s; poll with `status`.

    universe start --cutoff YYYY-MM-DD [--top-x 100] [--workers 8]   build the candidate pool and the universe
    screen start --cutoff YYYY-MM-DD [--list-size 10] [--workers 8]  score the universe, shortlist, test sensitivity
    status                                                           progress of the running or last step
    result universe|screen                                           the finished table

The industries and the weights are the defaults of this skill; an intent may state others. Only the Python standard library and
baostock are used; the script installs baostock on first use.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
from datetime import date, timedelta

WORK = os.environ.get("ASHARE_WORK", "/tmp/ashare")
STATE = os.path.join(WORK, "state.json")

# CSRC industries whose companies can serve AI. A name is only a candidate here; exposure is confirmed from its filings.
AI_INDUSTRIES = (
    "计算机、通信和其他电子设备制造业",
    "软件和信息技术服务业",
    "互联网和相关服务",
    "电气机械和器材制造业",
    "专用设备制造业",
    "通用设备制造业",
    "电力、热力生产和供应业",
)
FINANCIAL_INDUSTRY = re.compile(
    r"^[JK]?(66|67|68|69)"
)  # CSRC J66-J69: banks, capital markets, insurance, other finance
WEIGHTS = {"quality": 0.40, "growth": 0.25, "valuation": 0.20, "liquidity": 0.15}
MIN_COVERAGE = 0.70
BATCH = 25  # items per worker process
LOGIN_FAILED = 3  # exit status of a worker that could not log in
STALL = 60  # seconds without a result before a worker process is killed and its items go out again
A_SHARE = re.compile(r"^(sh\.6\d{5}|sz\.(00|30)\d{4})$")


def percentile(value: float, ordered: list[float], higher_is_better: bool) -> float:
    """100 * (average_rank - 1) / (n - 1), mirrored for lower-is-better; ties take the average rank."""
    n = len(ordered)
    if n < 5:
        raise ValueError("percentiles need at least five comparable values")
    below = sum(1 for v in ordered if v < value)
    equal = sum(1 for v in ordered if v == value)
    average_rank = below + (equal + 1) / 2
    score = 100 * (average_rank - 1) / (n - 1)
    return score if higher_is_better else 100 - score


# metric -> (component, higher is better, usable when). The rest of a metric is unavailable, never favourable.
METRICS = {
    "roe": ("quality", True, lambda v: True),
    "net_margin": ("quality", True, lambda v: True),
    "gross_margin": ("quality", True, lambda v: True),
    "cfo_to_np": ("quality", True, lambda v: True),
    "liability_to_asset": ("quality", False, lambda v: v >= 0),
    "np_growth": ("growth", True, lambda v: True),
    "equity_growth": ("growth", True, lambda v: True),
    "pe": ("valuation", False, lambda v: v > 0),
    "pb": ("valuation", False, lambda v: v > 0),
    "amount": ("liquidity", True, lambda v: v >= 0),
    "turn": ("liquidity", True, lambda v: v >= 0),
}


def is_financial(industry: str) -> bool:
    return bool(FINANCIAL_INDUSTRY.match(industry or ""))


def component_scores(rows: list[dict]) -> dict[str, dict[str, float]]:
    """Per code, the average percentile of each component. Financials are ranked among themselves."""
    scores: dict[str, dict[str, list[float]]] = {r["code"]: {} for r in rows}
    for cohort in (True, False):
        members = [r for r in rows if is_financial(r.get("industry", "")) is cohort]
        for metric, (component, higher, usable) in METRICS.items():
            have = [
                (r["code"], r[metric]) for r in members if isinstance(r.get(metric), (int, float)) and usable(r[metric])
            ]
            if len(have) < 5:
                continue
            ordered = sorted(v for _, v in have)
            for code, value in have:
                scores[code].setdefault(component, []).append(percentile(value, ordered, higher))
    return {code: {c: sum(v) / len(v) for c, v in parts.items()} for code, parts in scores.items()}


def final_score(components: dict[str, float], weights: dict[str, float]) -> tuple[float | None, float]:
    """Weighted mean over the available components, and the coverage (sum of the weights available)."""
    coverage = sum(w for c, w in weights.items() if c in components)
    if coverage < MIN_COVERAGE:
        return None, coverage
    return sum(w * components[c] for c, w in weights.items() if c in components) / coverage, coverage


def rank(rows: list[dict], weights: dict[str, float]) -> list[dict]:
    components = component_scores(rows)
    ranked = []
    for r in rows:
        score, coverage = final_score(components[r["code"]], weights)
        if score is not None:
            ranked.append(
                {**r, "components": components[r["code"]], "score": round(score, 2), "coverage": round(coverage, 2)}
            )
    ranked.sort(key=lambda r: (-r["score"], r["code"]))
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    return ranked


def shifted(weights: dict[str, float], component: str, delta: float) -> dict[str, float]:
    """Move one weight by delta and scale the others so the total stays 1."""
    moved = {**weights, component: weights[component] + delta}
    rest = sum(w for c, w in moved.items() if c != component)
    scale = (1 - moved[component]) / rest
    return {c: (w if c == component else w * scale) for c, w in moved.items()}


def sensitivity(rows: list[dict], weights: dict[str, float], list_size: int, step: float = 0.05) -> dict:
    """Which names change place or leave the top list_size when a weight moves by 5 points, and the ties under a point."""
    base = rank(rows, weights)
    base_rank = {r["code"]: r["rank"] for r in base}
    moves: dict[str, list[str]] = {}
    for component in weights:
        for sign in (1, -1):
            for r in rank(rows, shifted(weights, component, sign * step)):
                if (
                    r["code"] in base_rank
                    and base_rank[r["code"]] <= 2 * list_size
                    and r["rank"] != base_rank[r["code"]]
                ):
                    moves.setdefault(r["code"], []).append(
                        f"{component}{'+' if sign > 0 else '-'}{int(step * 100)}:{r['rank']}"
                    )
    unstable = []
    for a, b in zip(base, base[1:]):
        if a["rank"] <= 2 * list_size and a["score"] - b["score"] < 1:
            unstable += [c for c in (a["code"], b["code"]) if c not in unstable]
    left = sorted(
        c
        for c, ranks in moves.items()
        if base_rank[c] <= list_size and any(int(m.split(":")[1]) > list_size for m in ranks)
    )
    return {"moved": moves, "unstable": unstable, "leave_top_list": left}


def ai_pool(industry_rows: list[tuple[str, str, str]], industries: tuple[str, ...] = AI_INDUSTRIES) -> list[dict]:
    """(code, name, industry) rows in the AI-relevant industries; the CSRC letter and number prefix is ignored."""
    pool = []
    for code, name, industry in industry_rows:
        label = re.sub(r"^[A-Z]\d*", "", industry or "")
        if label in industries:
            pool.append({"code": code, "name": name, "industry": industry})
    return pool


def listed_a_shares(all_stock: list[tuple[str, str, str]]) -> list[tuple[str, str]]:
    """(code, name) of tradable SSE and SZSE A-shares that are not ST or delisting."""
    keep = []
    for code, status, name in all_stock:
        if A_SHARE.match(code) and status == "1" and "ST" not in name.upper() and "退" not in name:
            keep.append((code, name))
    return keep


def vintage_candidates(cutoff: date) -> list[tuple[int, int]]:
    """Reporting periods from the latest possible one downwards, as (year, quarter)."""
    periods = [(cutoff.year, q) for q in (4, 3, 2, 1)] + [(cutoff.year - 1, q) for q in (4, 3, 2, 1)]
    quarter_end = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}
    return [(y, q) for y, q in periods if date(y, *quarter_end[q]) < cutoff]


# ---- baostock side: each worker process logs in on its own, since baostock keeps one global socket ----


def _number(value) -> float | None:
    try:
        return float(value) if value not in ("", None) else None
    except ValueError:
        return None


def _rows(rs) -> list[list[str]]:
    out = []
    while rs.next():
        out.append(rs.get_row_data())  # rs.next() only advances once the row is read
    return out


def _industry(code: str) -> tuple[str, str]:
    import baostock as bs

    rows = _rows(bs.query_stock_industry(code=code))
    return code, rows[0][3] if rows else ""


def _market(args: tuple[str, str]) -> dict:
    """Close, valuation, liquidity and total shares on the cutoff session for one code."""
    import baostock as bs

    code, cutoff = args
    d = date.fromisoformat(cutoff)
    k = _rows(
        bs.query_history_k_data_plus(
            code,
            "date,close,peTTM,pbMRQ,amount,turn",
            start_date=(d - timedelta(days=10)).isoformat(),
            end_date=cutoff,
            frequency="d",
        )
    )
    out: dict = {"code": code}
    if k:
        day, close, pe, pb, amount, turn = k[-1]
        out.update(
            day=day, close=_number(close), pe=_number(pe), pb=_number(pb), amount=_number(amount), turn=_number(turn)
        )
    for year, quarter in vintage_candidates(d):
        rows = _rows(bs.query_profit_data(code=code, year=year, quarter=quarter))
        if rows and rows[0][1] and rows[0][1] <= cutoff:
            out.update(total_share=_number(rows[0][9]), share_stat_date=rows[0][2])
            break
    if out.get("close") and out.get("total_share"):
        out["mcap"] = out["close"] * out["total_share"]
    return out


def _financials(args: tuple[str, str, int, int]) -> dict:
    """The stage-1 inputs for one code in one reporting period; empty fields stay missing."""
    import baostock as bs

    code, cutoff, year, quarter = args
    out: dict = {"code": code}

    def first(rs):
        rows = _rows(rs)
        return dict(zip(rs.fields, rows[0])) if rows and rows[0][1] <= cutoff else {}

    p = first(bs.query_profit_data(code=code, year=year, quarter=quarter))
    g = first(bs.query_growth_data(code=code, year=year, quarter=quarter))
    b = first(bs.query_balance_data(code=code, year=year, quarter=quarter))
    c = first(bs.query_cash_flow_data(code=code, year=year, quarter=quarter))
    out["published"] = bool(p)
    out.update(
        roe=_number(p.get("roeAvg")),
        net_margin=_number(p.get("npMargin")),
        gross_margin=_number(p.get("gpMargin")),
        net_profit=_number(p.get("netProfit")),
        np_growth=_number(g.get("YOYNI")),
        equity_growth=_number(g.get("YOYEquity")),
        liability_to_asset=_number(b.get("liabilityToAsset")),
        cfo_to_np=_number(c.get("CFOToNP")),
    )
    return out


KINDS = {"industry": "_industry", "market": "_market", "financials": "_financials"}


def login(bs, attempts: int = 4) -> bool:
    """Log in, waiting a little longer after each refusal; baostock refuses logins when too many arrive at once."""
    for attempt in range(attempts):
        if bs.login().error_code == "0":
            return True
        time.sleep(2 * (attempt + 1) + random.random() * 3)
    return False


def run_chunk(path: str) -> None:
    """Child process: log in on its own, work through the items of one task file, append each result as a JSON line."""
    import baostock as bs

    task = json.load(open(path))
    fn = globals()[KINDS[task["kind"]]]
    if not login(bs):
        print("baostock login failed", file=sys.stderr)
        sys.exit(LOGIN_FAILED)
    with open(task["out"], "a") as out:
        for item in task["items"]:
            out.write(json.dumps(fn(item), ensure_ascii=False) + "\n")
            out.flush()
    bs.logout()


def parallel(kind: str, items: list, workers: int, progress=None) -> list:
    """Run the items in separate processes (baostock keeps one global socket per process; forking it hangs).

    The items go out in small batches, at most `workers` processes at a time, so a slow batch does not hold the rest
    back. A process that makes no progress for STALL seconds (baostock calls have no timeout) is killed and the items it
    had not finished go out again. Each result carries its `code`, so the order of results does not matter.
    """
    os.makedirs(os.path.join(WORK, "tasks"), exist_ok=True)
    todo = [(items[i : i + BATCH], 0) for i in range(0, len(items), BATCH)]  # (batch, stalls without progress)
    batches_total = list(todo)
    refused = 0
    running: list[dict] = []
    outs: list[str] = []
    started = 0
    while todo or running:
        while todo and len(running) < workers:
            batch, stalls = todo.pop(0)
            path = os.path.join(WORK, "tasks", f"{kind}-{started}.json")
            started += 1
            out = path.replace(".json", ".out")
            open(out, "w").close()
            json.dump({"kind": kind, "items": batch, "out": out}, open(path, "w"), ensure_ascii=False)
            proc = subprocess.Popen([sys.executable, os.path.abspath(__file__), "chunk", path])
            running.append(
                {"proc": proc, "out": out, "batch": batch, "stalls": stalls, "size": 0, "moved": time.time()}
            )
            outs.append(out)
        time.sleep(1)
        for job in running[:]:
            size = os.path.getsize(job["out"])
            if size != job["size"]:
                job["size"], job["moved"] = size, time.time()
            code = job["proc"].poll()
            if code is None and time.time() - job["moved"] > STALL:
                job["proc"].kill()
                job["proc"].wait()
                done = sum(1 for _ in open(job["out"]))
                stalls = 0 if done else job["stalls"] + 1
                if stalls >= 3:
                    raise RuntimeError(f"{kind}: no progress on {job['batch'][done]} after three tries")
                todo.append((job["batch"][done:], stalls))
                running.remove(job)
            elif code is not None:
                running.remove(job)
                if code == LOGIN_FAILED:  # refused logins: let the others finish, then try this batch again
                    refused += 1
                    if refused > 2 * len(batches_total):
                        raise RuntimeError(
                            f"{kind}: baostock keeps refusing logins; use fewer workers or try again later"
                        )
                    done = sum(1 for _ in open(job["out"]))
                    todo.append((job["batch"][done:], job["stalls"]))
                    time.sleep(5)
                elif code != 0:
                    raise RuntimeError(f"{kind}: a worker exited with {code} on {job['out']}")
        if progress:
            progress(sum(sum(1 for _ in open(o)) for o in outs))
    results = []
    for out in outs:
        results += [json.loads(line) for line in open(out)]
    if len(results) != len(items):
        raise RuntimeError(f"{kind}: {len(results)} results for {len(items)} items")
    return results


# ---- steps ----


def write_state(**fields) -> None:
    os.makedirs(WORK, exist_ok=True)
    try:
        state = json.load(open(STATE))
    except (OSError, ValueError):
        state = {}
    state.update(fields, updated=time.strftime("%FT%TZ", time.gmtime()))
    json.dump(state, open(STATE, "w"), ensure_ascii=False)


def trading_day(cutoff: str) -> tuple[str, list[tuple[str, str, str]]]:
    """The last trading day on or before the cutoff, with that day's stock list."""
    import baostock as bs

    d = date.fromisoformat(cutoff)
    for _ in range(10):
        rows = _rows(bs.query_all_stock(day=d.isoformat()))
        if rows:
            return d.isoformat(), [tuple(r) for r in rows]
        d -= timedelta(days=1)
    raise RuntimeError(f"no trading day found within 10 days before {cutoff}")


def build_universe(cutoff: str, top_x: int, workers: int) -> None:
    import baostock as bs

    started = time.time()
    bs.login()
    day, all_stock = trading_day(cutoff)
    listed = listed_a_shares(all_stock)
    bs.logout()
    write_state(
        step="universe", stage="industries", done=0, total=len(listed), cutoff=cutoff, day=day, listed=len(listed)
    )
    codes = [c for c, _ in listed]
    names = dict(listed)
    found = dict(parallel("industry", codes, workers, lambda n: write_state(done=n)))
    if sum(1 for v in found.values() if v) < len(codes) / 2:
        raise RuntimeError("baostock answered most industry lookups with nothing; try again later with fewer workers")
    # baostock sometimes answers a call with nothing; ask again for the codes that came back without an industry
    for _ in range(2):
        empty = [c for c in codes if not found.get(c)]
        if not empty:
            break
        found.update(dict(parallel("industry", empty, workers)))
    industry_rows = [(code, names[code], found.get(code, "")) for code in codes]
    pool_rows = ai_pool(industry_rows)
    write_state(stage="market", done=0, total=len(pool_rows), pool=len(pool_rows))
    market = parallel("market", [[r["code"], day] for r in pool_rows], workers, lambda n: write_state(done=n))
    # baostock sometimes answers a call with nothing; ask again for the names that came back without a value
    for _ in range(2):
        missing = [m["code"] for m in market if not m.get("mcap")]
        if not missing:
            break
        again = {m["code"]: m for m in parallel("market", [[c, day] for c in missing], workers)}
        market = [again.get(m["code"], m) if not m.get("mcap") else m for m in market]
    by_code = {m["code"]: m for m in market}
    full = [{**r, **by_code.get(r["code"], {})} for r in pool_rows]
    have = sorted((r for r in full if r.get("mcap")), key=lambda r: -r["mcap"])
    universe = have[:top_x]
    json.dump(
        {
            "cutoff": cutoff,
            "day": day,
            "listed": len(listed),
            "pool": len(pool_rows),
            "with_market_cap": len(have),
            "dropped_without_value": [r["code"] for r in full if not r.get("mcap")],
            "universe": universe,
        },
        open(os.path.join(WORK, f"universe-{cutoff}.json"), "w"),
        ensure_ascii=False,
    )
    write_state(stage="done", elapsed=round(time.time() - started), universe=len(universe), with_market_cap=len(have))


def choose_vintage(cutoff: str, codes: list[str], workers: int) -> tuple[tuple[int, int], dict[str, dict]]:
    """The latest reporting period that at least 70% of the universe had published by the cutoff."""
    d = date.fromisoformat(cutoff)
    for year, quarter in vintage_candidates(d):
        rows = parallel("financials", [[c, cutoff, year, quarter] for c in codes], workers)
        if sum(r["published"] for r in rows) / len(codes) >= MIN_COVERAGE:
            return (year, quarter), {r["code"]: r for r in rows}
    raise RuntimeError("no reporting period reached 70% publication by the cutoff")


def run_screen(cutoff: str, list_size: int, workers: int) -> None:
    started = time.time()
    universe = json.load(open(os.path.join(WORK, f"universe-{cutoff}.json")))["universe"]
    write_state(step="screen", stage="financials", done=0, total=len(universe), cutoff=cutoff)
    (year, quarter), fin = choose_vintage(cutoff, [r["code"] for r in universe], workers)
    rows = [{**r, **fin[r["code"]]} for r in universe]
    ranked = rank(rows, WEIGHTS)
    shortlist = ranked[: 2 * list_size]
    json.dump(
        {
            "cutoff": cutoff,
            "vintage": f"{year}Q{quarter}",
            "weights": WEIGHTS,
            "universe": len(universe),
            "scored": len(ranked),
            "unscored": [r["code"] for r in rows if r["code"] not in {x["code"] for x in ranked}],
            "shortlist": shortlist,
            "sensitivity": sensitivity(rows, WEIGHTS, list_size),
        },
        open(os.path.join(WORK, f"screen-{cutoff}.json"), "w"),
        ensure_ascii=False,
    )
    write_state(stage="done", elapsed=round(time.time() - started), scored=len(ranked), vintage=f"{year}Q{quarter}")


def detach(args: list[str]) -> None:
    log = open(os.path.join(WORK, "worker.log"), "a")
    subprocess.Popen(
        [sys.executable, os.path.abspath(__file__), "run", *args],
        stdout=log,
        stderr=log,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )


def ensure_baostock() -> None:
    try:
        import baostock  # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "baostock"], check=True)


def show(kind: str) -> None:
    path = sorted(f for f in os.listdir(WORK) if f.startswith(f"{kind}-") and f.endswith(".json"))
    if not path:
        print(f"no {kind} result yet; run `status`")
        return
    data = json.load(open(os.path.join(WORK, path[-1])))
    print("file:", os.path.join(WORK, path[-1]))
    if kind == "universe":
        print({k: v for k, v in data.items() if k != "universe"})
        for i, r in enumerate(data["universe"], 1):
            print(i, r["code"], r["name"], r["industry"], round(r["mcap"] / 1e8), "亿", r.get("pe"), r.get("pb"))
    else:
        print({k: v for k, v in data.items() if k not in ("shortlist", "sensitivity")})
        for r in data["shortlist"]:
            parts = " ".join(f"{c[:1]}{v:.0f}" for c, v in r["components"].items())
            print(r["rank"], r["code"], r["name"], r["score"], r["coverage"], parts)
        print("sensitivity:", json.dumps(data["sensitivity"], ensure_ascii=False))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="ashare")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("universe", "screen"):
        p = sub.add_parser(name).add_subparsers(dest="action", required=True).add_parser("start")
        p.add_argument("--cutoff", required=True)
        p.add_argument("--workers", type=int, default=3)
        p.add_argument("--top-x", type=int, default=100)
        p.add_argument("--list-size", type=int, default=10)
    sub.add_parser("status")
    sub.add_parser("result").add_argument("kind", choices=("universe", "screen"))
    sub.add_parser("chunk").add_argument("path")
    run = sub.add_parser("run")
    run.add_argument("step", choices=("universe", "screen"))
    run.add_argument("--cutoff", required=True)
    run.add_argument("--workers", type=int, default=3)
    run.add_argument("--top-x", type=int, default=100)
    run.add_argument("--list-size", type=int, default=10)
    args = parser.parse_args(argv)
    os.makedirs(WORK, exist_ok=True)
    if args.cmd == "chunk":
        run_chunk(args.path)
    elif args.cmd == "status":
        print(open(STATE).read() if os.path.exists(STATE) else "{}")
    elif args.cmd == "result":
        show(args.kind)
    elif args.cmd in ("universe", "screen"):
        ensure_baostock()
        write_state(step=args.cmd, stage="starting", done=0, total=0)
        detach(
            [
                args.cmd,
                "--cutoff",
                args.cutoff,
                "--workers",
                str(args.workers),
                "--top-x",
                str(args.top_x),
                "--list-size",
                str(args.list_size),
            ]
        )
        print(f"{args.cmd} started in the background; poll with `status`")
    else:
        try:
            if args.step == "universe":
                build_universe(args.cutoff, args.top_x, args.workers)
            else:
                run_screen(args.cutoff, args.list_size, args.workers)
        except Exception as exc:  # the state file is how the caller learns of a failure
            write_state(stage="failed", error=f"{type(exc).__name__}: {exc}")
            raise
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
