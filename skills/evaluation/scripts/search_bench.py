"""Benchmark our retrieval stack against Hermes's built-in web tools (docs/design/RFE36-search-benchmark).

    search_bench.py harvest --reports report/a-share --out bench
    search_bench.py run --tasks T.jsonl --arm a7k|hermes|general --out results-a7k.jsonl
    search_bench.py score --tasks T.jsonl --results results-*.jsonl --out scores.json
    search_bench.py summarize --dir /opt/data/bench/2026-11-02
    search_bench.py dataset --bench /opt/data/bench --out /opt/data/bench/train/2026-11-02
    search_bench.py all --reports report/a-share --out bench

Standard library only. The LLM key is ALPHASEEK_LLM_API_KEY; the crawler endpoint ALPHASEEK_CRAWLER_URL and the bearer
token ALPHASEEK_MCP_TOKEN let the scorer read cited pages.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bench_arms  # noqa: E402
import bench_data  # noqa: E402
import bench_harvest  # noqa: E402
import bench_net  # noqa: E402
import bench_score  # noqa: E402
import eval_run  # noqa: E402

DEFAULT_CONFIG = "/etc/alphaseek/hermes/config.yaml"


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def load_tasks(path: Path) -> list[dict]:
    """The tasks of a file without the vague ones (an approximate figure or a bound has no single right answer)."""
    return [t for t in read_jsonl(path) if not bench_score.is_vague(t)]


def fetcher() -> bench_net.Fetcher:
    return bench_net.Fetcher(
        os.environ.get("ALPHASEEK_CRAWLER_URL", ""), os.environ.get("ALPHASEEK_MCP_TOKEN", ""),
        user_agent=f"alphaseek-bench {os.environ.get('ALPHASEEK_SUPPORT_EMAIL', '')}".strip(),
    )  # fmt: skip


def config_text(args) -> str:
    return Path(args.config).read_text(encoding="utf-8")


def harvest(args, chat=None, fetch=None) -> Path:
    """Tasks from the newest run under --reports, into <out>/<run date>/. Idempotent: existing tasks are reused."""
    run = eval_run.newest_run(Path(args.reports), "a_share_pick.md")
    if run is None:
        raise SystemExit("no run with an a_share_pick.md under " + args.reports)
    stamp = re.match(r"(\d{4})(\d{2})(\d{2})-(\d{6})", run.name)  # the run directory: <date>-<time>-<pod>
    if stamp is None:
        raise SystemExit(f"{run.name} is not named <date>-<time>-<pod>")
    date = "-".join(stamp.groups()[:3])
    run_id = f"{date}-{stamp.group(4)}"
    folder = Path(args.out) / run_id  # one folder per run: a second run on the same day is a new benchmark
    if (folder / "tasks.jsonl").is_file() and not args.force:
        print(f"tasks of {run_id} exist, reused: {folder / 'tasks.jsonl'}")
        return folder
    settings = bench_net.llm_settings(config_text(args))
    chat = chat or (lambda system, user: bench_net.chat(settings, system, user))
    fetch = fetch or fetcher().get
    tasks, counts = bench_harvest.harvest(run, run_id, chat, fetch, date, folder / "sources")
    tasks = bench_harvest.distinct(tasks)
    gold = [t for t in tasks if t["kind"] == "gold"]
    gap = [t for t in tasks if t["kind"] == "gap"]
    tasks = bench_harvest.sample(gold, args.max_tasks) + gap
    tasks += bench_harvest.none_tasks([t for t in tasks if t["kind"] == "gold"])
    counts["tasks"] = len(tasks)
    if args.dry_run:
        print(json.dumps({"counts": counts, "tasks": tasks[:5]}, ensure_ascii=False, indent=2))
        return folder
    write_jsonl(folder / "tasks.jsonl", tasks)
    (folder / "harvest.json").write_text(json.dumps({"run": str(run), "counts": counts}, indent=2), encoding="utf-8")
    print(f"wrote {len(tasks)} tasks ({json.dumps(counts, ensure_ascii=False)}) to {folder}")
    return folder


def run_settings(args) -> dict:
    return {
        "maxTurns": args.max_turns,
        "batchSize": args.batch_size,
        "repeats": args.repeats,
        "timeout": args.timeout,
        "parallel": args.parallel,
    }


def run(args) -> int:
    tasks = read_jsonl(Path(args.tasks))
    tasks = [t for t in tasks if not (args.gold_only and t["kind"] != "gold")]
    out = Path(args.out)
    if getattr(args, "force", False):
        out.unlink(missing_ok=True)
    lines = bench_arms.run_arm(args.arm, tasks, run_settings(args), config_text(args), out=out)
    write_jsonl(out, lines)
    errors = sum(1 for x in lines if x["error"])
    print(f"{args.arm}: {len(lines)} results, {errors} with an error -> {args.out}")
    return 0


def score(args, fetch=None) -> dict:
    """Judge every result line, then each task by the majority of its repeats. Returns {arm: {task id: result}}."""
    tasks = {t["id"]: t for t in load_tasks(Path(args.tasks))}
    source = fetcher() if fetch is None else None
    fetch = fetch or source.get
    verdicts: dict[str, dict[str, list[str]]] = {}
    for path in args.results:
        for line in read_jsonl(Path(path)):
            task = tasks.get(line["task_id"])
            if task is None:
                continue
            answer = None
            if line.get("not_found"):
                answer = {"not_found": True}
            elif line.get("value") not in (None, ""):
                answer = {"value": line["value"], "unit": line.get("unit"), "source_url": line.get("source_url")}
            url = line.get("source_url")
            resolved, page = fetch(url) if (answer and url and not answer.get("not_found")) else (False, "")
            verdicts.setdefault(line["arm"], {}).setdefault(task["id"], []).append(
                bench_score.judge(task, answer, page, resolved)
            )
    arms = {
        arm: {tid: {**bench_score.majority(v), "verdicts": v} for tid, v in per.items()}
        for arm, per in verdicts.items()
    }
    if source is not None and source.failures:
        arms["_fetch"] = {"failed": len(source.failures), "examples": source.failures[:5]}
    if args.out:
        Path(args.out).write_text(json.dumps(arms, ensure_ascii=False, indent=1), encoding="utf-8")
    return arms


def versions(args) -> dict:
    try:
        hermes = subprocess.run(["hermes", "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        hermes = ""
    return {
        "hermes": hermes, "llm": bench_net.llm_settings(config_text(args)).get("model", ""),
        "sr1_model": os.environ.get("ALPHASEEK_SR1_MODEL", ""),
    }  # fmt: skip


def summarize(args) -> dict:
    folder = Path(args.dir)
    tasks = load_tasks(folder / "tasks.jsonl")
    scores = json.loads((folder / "scores.json").read_text(encoding="utf-8"))
    harvest_file = folder / "harvest.json"
    settings = {
        "minGoldTasks": args.min_gold_tasks,
        "minGoldRows": args.min_gold_rows,
        "margin": {"facts": args.margin_facts, "share": args.margin_share, "precision": args.margin_precision},
    }
    arms = {arm: per for arm, per in scores.items() if not arm.startswith("_")}
    decision = bench_score.decide(tasks, arms, settings)
    summary = {
        "date": folder.name, "arms": {a: bench_score.metrics(tasks, r) for a, r in arms.items()}, "decision": decision,
        "by_skill": bench_score.by_type(tasks, arms, "skill"), "by_found_by": bench_score.by_type(tasks, arms, "found_by"),
        "excluded_vague": sum(bench_score.is_vague(t) for t in read_jsonl(folder / "tasks.jsonl")),
        "fetch_failures": scores.get("_fetch", {}),
        "harvest": json.loads(harvest_file.read_text())["counts"] if harvest_file.is_file() else {},
        "versions": versions(args) if args.config and Path(args.config).is_file() else {},
        "written": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "settings": settings,
    }  # fmt: skip
    (folder / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "bench.md").write_text(report(summary), encoding="utf-8")
    print(f"decision: {decision['decision']}: {decision['reason']}")
    return summary


def report(summary: dict) -> str:
    out = [
        f"# Search benchmark {summary['date']}",
        "",
        f"**Decision: {summary['decision']['decision']}**. {summary['decision']['reason']}",
        "",
    ]
    if summary["decision"].get("attribution"):
        weak = summary["decision"]["attribution"]
        out += [f"Weak part: {weak['weak']}. Action: {weak['action']}.", ""]
    out += [
        "| arm | requested | answered | correct | wrong | unverified | missing | recall | precision | ungrounded | fabricated |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for arm, m in summary["arms"].items():
        out.append(
            f"| {arm} | {m['requested']} | {m['answered']} | {m['correct']} | {m['wrong']} | {m['unverified']} | {m['missing']} | {m['recall']} | {m['precision']} | {m['ungrounded_correct']} | {m['fabricated']} |"
        )
    if summary.get("fetch_failures"):
        failures = summary["fetch_failures"]
        out += [
            "",
            f"**Warning:** {failures['failed']} cited pages could not be read by the scorer. A correct value that cites one is `unverified`: it counts for neither arm, and is left out of the comparison. First: {failures['examples'][0]}",
        ]
    out += [
        "",
        f"Left out as vague (an approximate figure or a bound): {summary.get('excluded_vague', 0)} facts",
        f"Harvest: {json.dumps(summary['harvest'], ensure_ascii=False)}",
        f"Versions: {json.dumps(summary['versions'])}",
        "",
    ]
    return "\n".join(out)


def dataset(args) -> int:
    manifest = bench_data.build(Path(args.bench), Path(args.out), args.min_gold, args.hotpot_share)
    print(json.dumps(manifest, indent=2))
    return 0


def everything(args) -> int:
    folder = harvest(args)
    if not (folder / "tasks.jsonl").is_file():
        return 1
    tasks = folder / "tasks.jsonl"
    names = []
    for arm in args.arms:
        out = folder / f"results-{arm}.jsonl"
        try:
            args.tasks, args.arm, args.out_file = str(tasks), arm, str(out)
            if args.force:
                out.unlink(missing_ok=True)
            lines = bench_arms.run_arm(arm, read_jsonl(tasks), run_settings(args), config_text(args), out=out)
            write_jsonl(out, lines)
            names.append(str(out))
        except Exception as error:  # a failed arm is recorded; the others still score
            print(f"arm {arm} failed: {error}", file=sys.stderr)
    args.tasks, args.results, args.out, args.dir = str(tasks), names, str(folder / "scores.json"), str(folder)
    score(args)
    summarize(args)
    return 0


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="search_bench")
    sub = top.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("--config", default=os.environ.get("ALPHASEEK_CONFIG", DEFAULT_CONFIG))
        p.add_argument("--repeats", type=int, default=3)
        p.add_argument("--max-turns", type=int, default=12)
        p.add_argument("--batch-size", type=int, default=8)
        p.add_argument("--timeout", type=int, default=900)
        p.add_argument("--parallel", type=int, default=4, help="Hermes one-shots running at once within an arm")
        p.add_argument("--min-gold-tasks", type=int, default=30)
        p.add_argument("--min-gold-rows", type=int, default=15)
        p.add_argument("--margin-facts", type=float, default=3)
        p.add_argument("--margin-share", type=float, default=0.10)
        p.add_argument("--margin-precision", type=float, default=0.02)
        p.add_argument("--gold-only", action="store_true")

    def source(p):
        p.add_argument("--reports", required=True)
        p.add_argument("--out", default=os.environ.get("ALPHASEEK_BENCH_DIR", "/opt/data/bench"))
        p.add_argument("--max-tasks", type=int, default=60)
        p.add_argument("--dry-run", action="store_true")
        p.add_argument("--force", action="store_true")

    h = sub.add_parser("harvest")
    source(h)
    h.add_argument("--config", default=os.environ.get("ALPHASEEK_CONFIG", DEFAULT_CONFIG))
    r = sub.add_parser("run")
    common(r)
    r.add_argument("--tasks", required=True)
    r.add_argument("--arm", choices=bench_arms.ARMS, required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--force", action="store_true", help="discard results already written and run every batch again")
    s = sub.add_parser("score")
    s.add_argument("--tasks", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--out")
    z = sub.add_parser("summarize")
    common(z)
    z.add_argument("--dir", required=True)
    d = sub.add_parser("dataset")
    d.add_argument("--bench", default=os.environ.get("ALPHASEEK_BENCH_DIR", "/opt/data/bench"))
    d.add_argument("--out", required=True)
    d.add_argument("--min-gold", type=int, default=200)
    d.add_argument("--hotpot-share", type=float, default=0.75)
    a = sub.add_parser("all")
    common(a)
    source(a)
    a.add_argument("--arms", nargs="+", choices=bench_arms.ARMS, default=["a7k", "hermes"])
    return top


def main(argv: list[str]) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "harvest":
            harvest(args)
            return 0
        if args.command == "run":
            return run(args)
        if args.command == "score":
            score(args)
            return 0
        if args.command == "summarize":
            summarize(args)
            return 0
        if args.command == "dataset":
            return dataset(args)
        return everything(args)
    except SystemExit:
        raise
    except Exception as error:
        print(f"search_bench {args.command}: {type(error).__name__}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
