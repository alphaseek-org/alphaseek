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
from datetime import datetime, timedelta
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
SECTIONS = ("### 综合评分排名", "### 核验表", "### 未入榜", "### 评分表", "### 方法与数据缺口")
STATUS = re.compile(r"^[-* ]*status:\s*(complete|incomplete|failed)", re.IGNORECASE | re.MULTILINE)
FIRST_WORD = re.compile(r"^\W*(complete|incomplete|failed)\b", re.IGNORECASE)


def handoff_status(text: str) -> str | None:
    """The status a handoff states: a `status:` line, or else its first line starting with the status word
    (`complete evidence_rows=20 ...`); None when it states none."""
    match = STATUS.search(text)
    if match is None:
        match = FIRST_WORD.match(next((line for line in text.splitlines() if line.strip()), ""))
    return match.group(1).lower() if match else None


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


RUN_SPAN = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)\s*至\s*(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)")
LOCAL_SPAN = re.compile(
    r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})(?::\d{2})?\s*(?:至|到|[—–~-])\s*(?:(\d{4}-\d{2}-\d{2})[ T])?(\d{2}:\d{2})(?::\d{2})?"
)
BUDGET = re.compile(r"^budget_minutes:\s*(\d+)", re.MULTILINE)


def budget_minutes(intent_file: Path | None) -> int | None:
    """`budget_minutes` in the front matter of the intent that was run (not of this evaluation's own intent)."""
    if intent_file is None or not intent_file.is_file():
        return None
    text = intent_file.read_text(encoding="utf-8")
    front = text.split("---", 2)[1] if text.startswith("---") else ""
    match = BUDGET.search(front)
    return int(match.group(1)) if match else None


def run_time(report_text: str, budget: int | None) -> dict:
    """The start and end the report states (UTC stamps, or the reader's local time), the minutes between them, and the share of the run's budget used."""
    match = RUN_SPAN.search(report_text)
    if match:
        start, end = (datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ") for t in match.groups())
        shown = match.groups()
    elif local := LOCAL_SPAN.search(report_text):
        day, first, end_day, last = local.groups()
        start = datetime.strptime(f"{day} {first}", "%Y-%m-%d %H:%M")
        end = datetime.strptime(f"{end_day or day} {last}", "%Y-%m-%d %H:%M")
        if end < start and not end_day:  # past midnight
            end += timedelta(days=1)
        shown = (start.strftime("%Y-%m-%d %H:%M"), end.strftime("%Y-%m-%d %H:%M"))
    else:
        return {"start": None, "end": None, "minutes": None, "budget_minutes": budget, "budget_used": None}
    minutes = round((end - start).total_seconds() / 60, 1)
    return {
        "start": shown[0], "end": shown[1], "minutes": minutes, "budget_minutes": budget,
        "budget_used": round(minutes / budget, 2) if budget else None,
    }  # fmt: skip


DEPTH_KEYS = ("verified", "tried", "searches", "pages_read", "evidence_rows", "checked_rows")


def depth(handoff_text: str) -> dict:
    """The counts the final handoff states, one `key: number` per line (`- verified: 4` is read too); None when absent."""
    found = {}
    for key in DEPTH_KEYS:
        match = re.search(rf"^[-* ]*{key}:\s*(\d+)", handoff_text, re.MULTILINE)
        found[key] = int(match.group(1)) if match else None
    return found


NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
# A figure with a unit that scales it, as a report writes it (695.47亿元, 1.2 billion), and a mixed fraction, as a statement
# writes it (3-3/4 percent).
SCALED = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(万亿|亿|万|千|trillion|billion|million|thousand|tn|bn)?", re.IGNORECASE)
FRACTION = re.compile(r"(\d+)\s*[- ]\s*(\d+)\s*/\s*(\d+)")
UNITS = {
    "万亿": 1e12, "亿": 1e8, "万": 1e4, "千": 1e3,
    "trillion": 1e12, "tn": 1e12, "billion": 1e9, "bn": 1e9, "million": 1e6, "thousand": 1e3,
}  # fmt: skip
EMPTY = {"", "-", "n/a", "na", "none", "无"}
MIN_SHARE = 0.8  # of the public rows that must have an excerpt (and of the numeric ones that must contain their value)


def split_cells(line: str) -> list[str]:
    """The cells of one table line; an escaped pipe (`\\|`) stays inside its cell."""
    return [c.strip().replace("\0", "|") for c in line.strip().strip("|").replace("\\|", "\0").split("|")]


def ledger_rows(text: str) -> tuple[list[str], list[list[str]]]:
    """The header cells and the data rows of the first markdown table of the ledger.

    A quoted excerpt often holds a pipe of its own (a copied table row). A row with more cells than the header is
    read as having that surplus inside its Excerpt column, with the columns after the excerpt counted from the end.
    """
    lines = [line for line in text.splitlines() if line.startswith("|")]
    if len(lines) < 3:
        return [], []
    cells = [split_cells(line) for line in lines]
    header = [c.lower() for c in cells[0]]
    at = next((i for i, c in enumerate(header) if "excerpt" in c or "摘录" in c), None)
    rows = []
    for row in cells[2:]:
        if at is not None and len(row) > len(header):
            after = len(header) - at - 1
            end = len(row) - after
            row = row[:at] + [" | ".join(row[at:end])] + row[end:]
        rows.append(row)
    return header, rows


def excerpt_numbers(excerpt: str) -> list[float]:
    """Every figure in the excerpt as a number: commas dropped, and a mixed fraction (3-3/4) as its decimal."""
    numbers = [float(n.replace(",", "")) for n in NUMBER.findall(excerpt)]
    numbers += [int(a) + int(b) / int(c) for a, b, c in FRACTION.findall(excerpt) if int(c)]
    return numbers


def significant(text: str) -> str:
    """The digits of a figure without its sign, point, commas or the zeros at both ends: 4.434, 4,434 and 0.4434 are 4434."""
    return re.sub(r"\D", "", text).strip("0")


def figure_in_excerpt(value: str, excerpt: str) -> bool:
    """Whether any figure of the value is in the excerpt. It is when the digits are there as written (commas ignored), or the
    number is there once the unit is applied (695.47亿 is 69,547,000,000, within the rounding of its last digit), or the
    decimal of a mixed fraction is, or the significant digits agree, which is how one figure reads in another scale or unit
    ($4.434bn in a table of millions, 9.526bn as 95.26亿; at least three digits, and the value's may be the start of the
    excerpt's, since the value is often rounded)."""
    plain = excerpt.replace(",", "")
    numbers = excerpt_numbers(excerpt)
    theirs = [significant(n) for n in NUMBER.findall(excerpt)]
    for text, unit in SCALED.findall(value):
        if text.replace(",", "") in plain:
            return True
        number = float(text.replace(",", ""))
        decimals = len(text.split(".")[1]) if "." in text else 0
        for scale in {1.0, UNITS.get(unit.lower(), 1.0)}:
            if any(abs(number * scale - n) <= 0.5 * 10**-decimals * scale for n in numbers):
                return True
        digits = significant(text)
        if len(digits) >= 3 and any(t == digits or t.startswith(digits) for t in theirs):
            return True
    return False


def column(header: list[str], *names: str) -> int | None:
    for i, cell in enumerate(header):
        if any(name in cell for name in names):
            return i
    return None


def ledger_content(text: str) -> dict:
    """Whether the public rows of the ledger carry the content of their page: an excerpt, what it says, and (for a numeric
    value) the figure inside the excerpt. A row is public when a cell holds a URL. The figure test is textual: the
    figure of the value is in the excerpt, as written, or after its unit (亿, 万, million, billion) is applied, or as the decimal of a
    fraction; it can still fail on a figure written another way."""
    header, rows = ledger_rows(text)
    excerpt_at, says_at = column(header, "excerpt", "摘录"), column(header, "says", "说明")
    value_at, id_at = column(header, "value", "数值", "值"), column(header, "id")
    verified_at = column(header, "verification", "验证")
    public = [row for row in rows if any("http" in cell for cell in row)]
    # a row the run itself marks candidate, unavailable or conflict claims no content, so it is not tested
    unverified = [row for row in public if verified_at is not None and row[verified_at].lower() != "verified"]
    public = [row for row in public if row not in unverified]

    def cell(row: list[str], at: int | None) -> str:
        return row[at] if at is not None and at < len(row) else ""

    def has(row: list[str], at: int | None) -> bool:
        return cell(row, at).lower() not in EMPTY

    numeric = [row for row in public if NUMBER.search(cell(row, value_at))]
    in_excerpt = [row for row in numeric if figure_in_excerpt(cell(row, value_at), cell(row, excerpt_at))]
    missing = [row for row in public if not has(row, excerpt_at)]
    off = [row for row in numeric if row not in in_excerpt and has(row, excerpt_at)]
    # a row counts as checked when the run marks it verified and, if it cites a public page, the page's content passes:
    # an excerpt, and the figure inside it when the value is numeric
    failing = {id(row) for row in missing} | {id(row) for row in off}
    checked = [
        row for row in rows
        if id(row) not in failing and (verified_at is None or cell(row, verified_at).lower() == "verified")
    ]  # fmt: skip
    return {
        "rows": len(rows),
        "checked_rows": len(checked),
        "public_rows": len(public),
        "unverified_public_rows": len(unverified),
        "with_excerpt": len(public) - len(missing),
        "with_says": sum(has(row, says_at) for row in public),
        "numeric_rows": len(numeric),
        "value_in_excerpt": len(in_excerpt),
        "no_excerpt_ids": [cell(row, id_at) or "?" for row in missing[:5]],
        "value_not_in_excerpt_ids": [cell(row, id_at) or "?" for row in off[:5]],
        "has_columns": excerpt_at is not None and says_at is not None,
    }


def run_ledgers_content(run: Path) -> dict | None:
    """The content check over every evidence ledger of the run (`*_evidence.md`): a sub-agent writes its own, and the final
    one cites the others. Counts are summed, example ids are prefixed with their file's stem, and a file with no table
    (a note that points elsewhere) adds nothing. None when the final ledger is missing."""
    if not (run / "a_share_pick_evidence.md").is_file():
        return None
    total = {
        "rows": 0,
        "checked_rows": 0,
        "public_rows": 0,
        "unverified_public_rows": 0,
        "with_excerpt": 0,
        "with_says": 0,
    }
    total |= {"numeric_rows": 0, "value_in_excerpt": 0, "no_excerpt_ids": [], "value_not_in_excerpt_ids": []}
    columns, files = [], []
    for ledger in sorted(run.glob("*_evidence.md")):
        part = ledger_content(ledger.read_text(encoding="utf-8"))
        if not part["rows"]:
            continue
        files.append(ledger.name)
        columns.append(part["has_columns"])
        for key in total:
            if isinstance(total[key], list):
                total[key] += [f"{ledger.stem.removesuffix('_evidence')}:{i}" for i in part[key]]
            else:
                total[key] += part[key]
    total["no_excerpt_ids"], total["value_not_in_excerpt_ids"] = (
        total["no_excerpt_ids"][:5],
        total["value_not_in_excerpt_ids"][:5],
    )
    return total | {"has_columns": bool(columns) and all(columns), "ledgers": files}


CLAIMED = re.compile(r"checked_rows\s*[:=]?\s*(\d+)")


def overstated_counts(run: Path) -> list[str]:
    """Handoffs that state more `checked_rows` than their ledger (the final one: all ledgers of the run) supports: rows the run itself marks candidate, rows with
    no excerpt and rows whose figure is not in the excerpt are not checked, whatever the handoff counts. A difference of up
    to 10% (and at least 3 rows) is allowed, because a row can be read in more than one way."""
    issues = []
    for handoff in sorted(run.glob("*_handoff.md")):
        ledger = handoff.with_name(handoff.name.replace("_handoff.md", "_evidence.md"))
        claimed = CLAIMED.search(handoff.read_text(encoding="utf-8"))
        if not claimed or not ledger.is_file():
            continue
        if handoff.name == "a_share_pick_handoff.md":  # the final handoff counts the rows of every ledger of the run
            measured = (run_ledgers_content(run) or {}).get("checked_rows", 0)
        else:
            measured = ledger_content(ledger.read_text(encoding="utf-8"))["checked_rows"]
        stated = int(claimed.group(1))
        if stated - measured > max(3, stated // 10):
            issues.append(
                f"{handoff.name}: states checked_rows {stated}, but {ledger.name} holds {measured} rows that are verified "
                "and pass the content check"
            )
    return issues


def content_issues(content: dict) -> list[str]:
    """Findings of the content check of the ledger (the a-share intent's Content check)."""
    if not content["rows"]:
        return ["evidence ledgers: no ledger rows"]
    if not content["public_rows"]:
        return ["evidence ledgers: no row cites a public page (a URL)"]
    issues = []
    if not content["has_columns"]:
        issues.append("evidence ledgers: no Excerpt and Says columns, so no source can be checked for its content")
    elif content["with_excerpt"] < MIN_SHARE * content["public_rows"]:
        issues.append(
            f"evidence ledgers: {content['public_rows'] - content['with_excerpt']} of {content['public_rows']} "
            f"public rows have no excerpt (for example {', '.join(content['no_excerpt_ids'])})"
        )
    if (
        content["numeric_rows"]
        and content["value_in_excerpt"] < MIN_SHARE * content["numeric_rows"]
        and content["has_columns"]
    ):
        issues.append(
            f"a_share_pick_evidence.md: the value is not in the excerpt for {content['numeric_rows'] - content['value_in_excerpt']} "
            f"of {content['numeric_rows']} numeric rows (for example {', '.join(content['value_not_in_excerpt_ids'])})"
        )
    return issues


def report_checks(run: Path, intent_file: Path | None = None) -> dict:
    issues = []
    for name in REPORTS:
        if not (run / name).is_file():
            issues.append(f"missing {name}")
            continue
        handoff = run / name.replace(".md", "_handoff.md")
        status = handoff_status(handoff.read_text(encoding="utf-8")) if handoff.is_file() else None
        if status is None:
            issues.append(f"{handoff.name}: no status line")
        elif status != "complete":
            issues.append(f"{handoff.name}: status {status}")
    pick = run / "a_share_pick.md"
    text = pick.read_text(encoding="utf-8") if pick.is_file() else ""
    for heading in SECTIONS:
        if heading not in text:
            issues.append(f"a_share_pick.md: no {heading}")
    rows = table_rows(text, "### 核验表")
    if text and rows < 9:
        issues.append(f"a_share_pick.md: {rows} verification rows (at least 3 per finalist, 5 finalists = 15 expected)")
    content = run_ledgers_content(run)
    if content is None:
        issues.append("missing a_share_pick_evidence.md")
    else:
        issues += content_issues(content)
    issues += overstated_counts(run)
    return {
        "run": str(run),
        "content": content,
        "time": run_time(text, budget_minutes(intent_file)),
        "depth": depth(
            (run / "a_share_pick_handoff.md").read_text(encoding="utf-8")
            if (run / "a_share_pick_handoff.md").is_file()
            else ""
        ),
        "verification_rows": rows,
        "issues": issues,
        "ok": not issues,
    }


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
    parser.add_argument(
        "--intent-file", help="intent.md of the intent that was run: its budget_minutes is the budget of the run's time"
    )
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
        "report": report_checks(run, Path(args.intent_file) if args.intent_file else None)
        if run
        else {"run": None, "issues": ["no run found"], "ok": False},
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
