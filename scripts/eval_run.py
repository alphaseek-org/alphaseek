"""Evaluate one run of the a-share intent and decide whether the search model needs training.

    eval_run.py --reports /opt/data/reports/a7k --sr1-url http://alphaseek-sr1.alphaseek-system.svc:8080/mcp --out eval.json

Two kinds of finding, kept apart:

* `report`: deterministic checks of the newest run (files, headings, handoff statuses, verification rows). They tell a
  person what is wrong with the report; they never start training, because a weak report can come from the data, the
  skills or the main model as well as from sr1.
* `search` and `gate`: how the sr1 `search` tool did over the last `--hours` hours (from its call log, through the
  `search_stats` tool). Only this can say the search model needs training, and only with enough calls to judge.

The bearer token is read from the environment variable named by `--token-env` (default ALPHASEEK_MCP_TOKEN).
Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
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


def gate(stats: dict, min_calls: int, max_no_search: float, max_no_answer: float) -> dict:
    """Whether the search model needs training, from its call statistics alone."""
    calls = stats.get("calls", 0)
    if calls < min_calls:
        return {
            "needs_training": False,
            "reasons": [f"only {calls} search calls; at least {min_calls} are needed to judge"],
            "judged": False,
        }
    reasons = []
    for key, limit in (("no_search", max_no_search), ("no_answer", max_no_answer)):
        rate = stats.get(key, 0) / calls
        if rate > limit:
            reasons.append(f"{key} in {rate:.0%} of {calls} calls (limit {limit:.0%})")
    return {"needs_training": bool(reasons), "reasons": reasons, "judged": True}


def call_tool(url: str, token: str, name: str, arguments: dict) -> dict:
    """One tool call to a stateless MCP server over Streamable HTTP (JSON response)."""
    body = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    ).encode()
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        reply = json.loads(response.read())
    if "error" in reply:
        raise RuntimeError(f"{name}: {reply['error']}")
    result = reply["result"]
    if result.get("isError"):
        raise RuntimeError(f"{name}: {result['content'][0]['text'][:200]}")
    return json.loads(result["content"][0]["text"])


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="eval_run")
    parser.add_argument("--reports", required=True, help="reports/a7k directory")
    parser.add_argument("--sr1-url", required=True)
    parser.add_argument("--token-env", default="ALPHASEEK_MCP_TOKEN")
    parser.add_argument("--hours", type=float, default=24)
    parser.add_argument("--min-calls", type=int, default=10)
    parser.add_argument("--max-no-search", type=float, default=0.10)
    parser.add_argument("--max-no-answer", type=float, default=0.20)
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    run = newest_run(Path(args.reports))
    stats = call_tool(args.sr1_url, os.environ.get(args.token_env, ""), "search_stats", {"hours": args.hours})
    result = {
        "report": report_checks(run) if run else {"run": None, "issues": ["no run found"], "ok": False},
        "search": stats,
        "gate": gate(stats, args.min_calls, args.max_no_search, args.max_no_answer),
    }
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
