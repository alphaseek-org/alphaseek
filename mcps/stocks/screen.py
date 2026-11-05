"""The stage-1 screen of the a-share intent, on the cached data: percentile scores with fixed weights, a shortlist, and
a sensitivity test. Deterministic: the same cache and the same arguments give the same answer.

Quality is ROE, net margin, gross margin and the liability ratio (lower is better); growth is net profit growth and
revenue growth; valuation is P/E and P/B (lower is better, and a non-positive one is unavailable, never favourable);
liquidity is traded value and turnover. A metric is a percentile of the universe (financials are ranked among
themselves), a component is the mean of its available metrics, and a name needs components worth at least 70% of the
weight to be scored. One financial period is used for every name: the latest that at least 70% of the universe had
announced by the date.
"""

from __future__ import annotations

import re
from typing import Any

from common import ToolError
from store import Store

WEIGHTS = {"quality": 0.40, "growth": 0.25, "valuation": 0.20, "liquidity": 0.15}
MIN_COVERAGE = 0.70
FINANCIAL_INDUSTRY = re.compile(
    r"^(金融业|银行|证券|保险|多元金融)"
)  # banks, brokers, insurers, other finance (CSRC or Shenwan names)

# metric -> (component, higher is better, usable when)
METRICS = {
    "roe": ("quality", True, lambda v: True),
    "net_margin": ("quality", True, lambda v: True),
    "gross_margin": ("quality", True, lambda v: True),
    "liability_to_asset": ("quality", False, lambda v: v >= 0),
    "net_profit_yoy": ("growth", True, lambda v: True),
    "revenue_yoy": ("growth", True, lambda v: True),
    "pe": ("valuation", False, lambda v: v > 0),
    "pb": ("valuation", False, lambda v: v > 0),
    "amount": ("liquidity", True, lambda v: v >= 0),
    "turnover": ("liquidity", True, lambda v: v >= 0),
}


def percentile(value: float, ordered: list[float], higher_is_better: bool) -> float:
    """100 * (average_rank - 1) / (n - 1), mirrored for lower-is-better; ties take the average rank."""
    n = len(ordered)
    if n < 5:
        raise ValueError("percentiles need at least five comparable values")
    below = sum(1 for v in ordered if v < value)
    equal = sum(1 for v in ordered if v == value)
    score = 100 * (below + (equal + 1) / 2 - 1) / (n - 1)
    return score if higher_is_better else 100 - score


def is_financial(industry: str | None) -> bool:
    return bool(FINANCIAL_INDUSTRY.match(industry or ""))


def component_scores(rows: list[dict]) -> dict[str, dict[str, float]]:
    """Per code, the mean percentile of each component, ranking financials among themselves."""
    scores: dict[str, dict[str, list[float]]] = {r["code"]: {} for r in rows}
    for cohort in (True, False):
        members = [r for r in rows if is_financial(r.get("industry")) is cohort]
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
    scale = (1 - moved[component]) / sum(w for c, w in moved.items() if c != component)
    return {c: (w if c == component else w * scale) for c, w in moved.items()}


def sensitivity(rows: list[dict], weights: dict[str, float], list_size: int, step: float = 0.05) -> dict[str, Any]:
    """Which shortlist names change place or leave the top list_size when a weight moves by 5 points, and the ties
    under one point."""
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
    unstable: list[str] = []
    for a, b in zip(base, base[1:]):
        if a["rank"] <= 2 * list_size and a["score"] - b["score"] < 1:
            unstable += [c for c in (a["code"], b["code"]) if c not in unstable]
    left = sorted(
        c
        for c, ranks in moves.items()
        if base_rank[c] <= list_size and any(int(m.split(":")[1]) > list_size for m in ranks)
    )
    return {"moved": moves, "unstable": unstable, "leave_top_list": left}


def choose_period(codes: list[str], by_code: dict[str, list[dict]]) -> str | None:
    """The latest period that at least 70% of the codes have announced (their rows already respect as_of)."""
    periods = sorted({r["period"] for rows in by_code.values() for r in rows}, reverse=True)
    for period in periods:
        if sum(1 for c in codes if any(r["period"] == period for r in by_code.get(c, []))) / len(codes) >= MIN_COVERAGE:
            return period
    return None


METRIC_FIELDS = (
    "roe",
    "net_margin",
    "gross_margin",
    "liability_to_asset",
    "net_profit_yoy",
    "revenue_yoy",
    "pe",
    "pb",
    "amount",
    "turnover",
)


def run_screen(
    store: Store,
    as_of: str | None,
    top_x: int,
    list_size: int,
    industries: list[str] | None,
    max_price: float | None = None,
) -> dict[str, Any]:
    universe = store.universe(as_of, top_x, industries, max_price)
    if not universe["rows"]:
        raise ToolError("the cache has no quotes on or before that date; check `status` and wait for a refresh")
    codes = [r["code"] for r in universe["rows"]]
    by_code = store.financials(codes, as_of, 8)
    period = choose_period(codes, by_code)
    if period is None:
        raise ToolError("no financial period was announced for 70% of the universe by that date; check `status`")
    rows, unscored = [], []
    for u in universe["rows"]:
        fin = next((r for r in by_code[u["code"]] if r["period"] == period), None)
        if fin is None:
            unscored.append(
                {"code": u["code"], "name": u["name"], "reason": f"no {period} figures announced by the date"}
            )
            continue
        rows.append({**u, **{k: fin[k] for k in METRIC_FIELDS if k in fin}, "notice_date": fin["notice_date"]})
    ranked = rank(rows, WEIGHTS)
    scored = {r["code"] for r in ranked}
    unscored += [
        {"code": r["code"], "name": r["name"], "reason": "too few metrics (coverage under 70%)"}
        for r in rows
        if r["code"] not in scored
    ]
    shortlist = [
        {
            "rank": r["rank"], "code": r["code"], "name": r["name"], "industry": r["industry"], "score": r["score"],
            "coverage": r["coverage"], "components": {c: round(v, 1) for c, v in r["components"].items()},
            "metrics": {k: r.get(k) for k in METRIC_FIELDS}, "mktcap": r["mktcap"], "notice_date": r["notice_date"],
        }
        for r in ranked[: 2 * list_size]
    ]  # fmt: skip
    return {
        "as_of": as_of,
        "quote_date": universe["quote_date"],
        "final": universe["final"],
        "vintage": period,
        "weights": WEIGHTS,
        "universe": len(codes),
        "scored": len(ranked),
        "unscored": unscored,
        "shortlist": shortlist,
        "sensitivity": sensitivity(rows, WEIGHTS, list_size),
    }
