"""Evaluate one run of the a-share intent and decide whether the search model needs training.

    eval_run.py --reports /opt/inputs/a-share/a7k --sr1-metrics-url http://alphaseek-sr1.alphaseek-system.svc:8080/metrics \\
        --state /opt/data/eval/state.json --out /opt/data/eval/eval.json --metrics-dir /opt/data/eval/metrics

Two kinds of finding, kept apart:

* `report`: deterministic checks of the newest run (files, headings, handoff statuses, verification rows). They tell a
  person what is wrong with the report; they never start training, because a weak report can come from the data, the
  skills or the main model as well as from sr1.
* `search`: how the sr1 `search` tool did since the previous evaluation. sr1 serves cumulative counters at
  /metrics (the cluster's Prometheus runs in agent mode and has no query API), so the script keeps the counters of its
  last evaluation in `--state` and takes the difference; a counter that went down means sr1 restarted, and the
  current value is then the whole window. The first evaluation covers everything since sr1 started. Running it again
  for the same run gives the same window, so it is safe to run twice. The script only measures: whether the search
  model is retrained is the evaluation's decision.

Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

REPORTS = (
    "a_share_pick.md",
    "china_macro.md",
    "usa_macro.md",
    "industry_trend.md",
    "usa_top_company.md",
    "china_top_company.md",
    "enterprise_analysis.md",
)
SECTIONS = ("## A股优选排名", "### 核验表", "### 未入榜", "### 决策表", "### 方法与数据缺口")
STATUS = re.compile(r"^[-* ]*status:\s*(complete|incomplete|failed)", re.IGNORECASE | re.MULTILINE)


def newest_run(reports: Path) -> Path | None:
    """The run directory (reports/a7k/<date>/run-<time>) with the newest a_share_pick.md."""
    picks = sorted(reports.glob("*/run-*/a_share_pick.md"), key=lambda p: p.stat().st_mtime)
    return picks[-1].parent if picks else None


def table_rows(text: str, heading: str) -> int:
    """Data rows of the first markdown table under the heading."""
    section = text.split(heading, 1)[1] if heading in text else ""
    rows = []
    for line in section.splitlines()[1:]:
        if line.startswith("#"):
            break
        if line.startswith("|"):
            rows.append(line)
        elif rows:
            break
    return max(0, len(rows) - 2)  # the header and the separator


def report_checks(run: Path) -> dict:
    issues = []
    for name in REPORTS:
        if not (run / name).is_file():
            issues.append(f"missing {name}")
            continue
        handoff = run / name.replace(".md", "_handoff.md")
        status = STATUS.search(handoff.read_text(encoding="utf-8")) if handoff.is_file() else None
        if status is None:
            issues.append(f"{handoff.name}: no status line")
        elif status.group(1).lower() != "complete":
            issues.append(f"{handoff.name}: status {status.group(1).lower()}")
    pick = run / "a_share_pick.md"
    text = pick.read_text(encoding="utf-8") if pick.is_file() else ""
    for heading in SECTIONS:
        if heading not in text:
            issues.append(f"a_share_pick.md: no {heading}")
    rows = table_rows(text, "### 核验表")
    if text and rows < 9:
        issues.append(f"a_share_pick.md: {rows} verification rows (at least 3 per finalist, 5 finalists = 15 expected)")
    return {"run": str(run), "verification_rows": rows, "issues": issues, "ok": not issues}


def rates(stats: dict) -> dict:
    """Shares of the calls that never searched or never answered; zero when there were no calls."""
    calls = stats.get("calls", 0)
    return {
        "no_search_rate": round(stats.get("no_search", 0) / calls, 4) if calls else 0.0,
        "no_answer_rate": round(stats.get("no_answer", 0) / calls, 4) if calls else 0.0,
    }


CALL_LINE = re.compile(r"^sr1_search_calls_total\{([^}]*)\}\s+([0-9.eE+-]+)", re.MULTILINE)
LABEL = re.compile(r'(\w+)="([^"]*)"')
KEYS = ("calls", "complete", "no_search", "no_answer", "error")


def parse_calls(text: str) -> dict[str, int]:
    """The cumulative call counts in a Prometheus exposition, over all models."""
    counts = dict.fromkeys(KEYS, 0)
    for labels, value in CALL_LINE.findall(text):
        label = dict(LABEL.findall(labels))
        n = int(float(value))
        counts["calls"] += n
        if label.get("complete") == "true":
            counts["complete"] += n
        elif label.get("reason") in counts:
            counts[label["reason"]] += n
    return counts


def window(current: dict[str, int], previous: dict[str, int] | None) -> dict[str, int]:
    """Calls since the previous evaluation; after a restart of sr1 (a counter went down) the current counts."""
    if not previous or any(current[k] < previous.get(k, 0) for k in KEYS):
        return dict(current)
    return {k: current[k] - previous.get(k, 0) for k in KEYS}


def fetch(url: str) -> str:
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read().decode("utf-8", "replace")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="eval_run")
    parser.add_argument("--reports", required=True, help="reports/a7k directory")
    parser.add_argument(
        "--sr1-metrics-url", required=True, help="for example http://alphaseek-sr1.alphaseek-system.svc:8080/metrics"
    )
    parser.add_argument("--state", required=True, help="file that keeps the counters of the last evaluation")
    parser.add_argument("--out", help="write the result (JSON) here")
    args = parser.parse_args(argv)
    run = newest_run(Path(args.reports))
    current = parse_calls(fetch(args.sr1_metrics_url))
    state = Path(args.state)
    for target in (args.state, args.out):
        if target:
            Path(target).parent.mkdir(parents=True, exist_ok=True)
    try:
        saved = json.loads(state.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = None
    if saved and "counters" not in saved:  # the state of an older version: the counters alone
        saved = {"counters": saved}
    if saved and run and saved.get("run") == str(run) and saved.get("window"):
        stats = saved["window"]  # this run was already evaluated: the same window, nothing consumed twice
    else:
        stats = window(current, saved["counters"] if saved else None)
        state.write_text(
            json.dumps({"counters": current, "run": str(run) if run else None, "window": stats}), encoding="utf-8"
        )
    result = {
        "report": report_checks(run) if run else {"run": None, "issues": ["no run found"], "ok": False},
        "search": stats,
        "rates": rates(stats),
    }
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
