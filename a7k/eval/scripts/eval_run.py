"""Measure one run of an intent: the checks of its report that a script can make.

    eval_run.py --reports report/<intent> --intent-dir intents/<intent>

The intent says what the run had to produce: the final report is the first of the `reports` in the front matter of its
`intent.md` and `practice.md`, the others are the reports its steps produce, `sections` are the headings the final report
must have, and `budget_minutes` is the run's own time budget. The result is written to `eval.json` in the directory of the run named in `ALPHASEEK_RUN`, else of the newest run (or to `--out`) and printed. It is `report`: deterministic checks of the newest
run (the files, the headings, the handoff statuses, the content of the evidence ledgers, the counts each handoff states
against what its ledger holds, the run's time, and a buy plan when the report has one: whole board lots, amounts, the total
against the budget). They tell a person what is wrong with the report. Reading the report as a whole is the evaluation's
job: the script only measures.

Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

STATUS = re.compile(r"^[-* ]*status:\s*(complete|incomplete|failed)", re.IGNORECASE | re.MULTILINE)
FIRST_WORD = re.compile(r"^\W*(complete|incomplete|failed)\b", re.IGNORECASE)


def handoff_status(text: str) -> str | None:
    """The status a handoff states: a `status:` line, or else its first line starting with the status word
    (`complete evidence_rows=20 ...`); None when it states none."""
    match = STATUS.search(text)
    if match is None:
        match = FIRST_WORD.match(next((line for line in text.splitlines() if line.strip()), ""))
    return match.group(1).lower() if match else None


def newest_run(reports: Path, final: str, named: str | None = None) -> Path | None:
    """The run directory (report/<intent>/<run>) the workflow named (ALPHASEEK_RUN), when it exists, else the one with
    the newest final report of the intent."""
    if named and (reports / named).is_dir():
        return reports / named
    picks = sorted(reports.glob(f"*/{final}"), key=lambda p: p.stat().st_mtime)
    return picks[-1].parent if picks else None


def front_list(path: Path, key: str) -> list[str]:
    """The items of `key: [a, b]` in the front matter of a file; empty when the file or the key is missing."""
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    front = text.split("\n---", 1)[0] if text.startswith("---") else ""
    match = re.search(rf"^{key}:[ \t]*\[(.*?)\][ \t]*(?:#.*)?$", front, re.MULTILINE)
    return [item.strip() for item in match.group(1).split(",") if item.strip()] if match else []


def intent_spec(intent_dir: Path | None) -> dict:
    """What the intent in a directory requires of a run: `reports` (the final report first, then the reports its practice
    lists, without the evidence and handoff files it lists beside a report: those are not reports of their own), `files`
    (every file listed, which the run must have written), `sections` (headings of the final report) and `budget_minutes`."""
    if intent_dir is None:
        return {"reports": [], "files": [], "sections": [], "budget_minutes": None}
    intent, practice = intent_dir / "intent.md", intent_dir / "practice.md"
    reports = []
    for name in [*front_list(intent, "reports"), *front_list(practice, "reports")]:
        if name not in reports:
            reports.append(name)
    return {
        "reports": [n for n in reports if not n.endswith(("_evidence.md", "_handoff.md"))],
        "files": reports,
        "sections": front_list(intent, "sections"),
        "budget_minutes": budget_minutes(intent),
    }


DATE = r"(?:\d{4}-\d{2}-\d{2}|\d{4}年\d{1,2}月\d{1,2}日)"
CLOCK = r"\d{1,2}:\d{2}(?::\d{2})?"
ZONE = r"(?:Z|[+-]\d{2}:?\d{2})"
# The separator requires the full first endpoint; the boundary prevents truncating an invalid last endpoint or offset.
SPAN = (
    rf"({DATE})[ T]*({CLOCK})({ZONE})?\s*(?:至|到|[—–~-])\s*"
    rf"(?:({DATE})[ T]*)?({CLOCK})({ZONE})?(?![\d:Z+-])"
)
RESEARCH_SPAN = re.compile(rf"(?:研究|分析)(?:起止(?:时间)?|时段|区间|时间)[于：:\s*]*{SPAN}")
LEGACY_SPAN = re.compile(SPAN)
LABELED_START = re.compile(rf"(?:研究|分析)开始(?:时间)?[于：:\s*]*({DATE})[ T]*({CLOCK})({ZONE})?(?![\d:Z+-])")
# A bare 结束 may finish an explicit research start, but 交易结束 is not a research label.
LABELED_END = re.compile(
    rf"(?:(?:研究|分析)结束|(?<![\w])结束)(?:时间)?[于：:\s*]*(?:({DATE})[ T]*)?({CLOCK})({ZONE})?(?![\d:Z+-])"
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


def stamp(day: str, clock: str, zone: str | None = None) -> datetime:
    """A dated endpoint, preserving an explicit UTC designator or numeric offset."""
    day = re.sub(r"[年月]", "-", day).removesuffix("日")
    fmt = "%Y-%m-%d %H:%M:%S" if clock.count(":") == 2 else "%Y-%m-%d %H:%M"
    return datetime.strptime(f"{day} {clock}{zone or ''}", fmt + ("%z" if zone else ""))


def run_time(report_text: str, budget: int | None) -> dict:
    """Measure explicit research times first, falling back to a legacy unlabelled range."""
    missing = {"start": None, "end": None, "minutes": None, "budget_minutes": budget, "budget_used": None}
    spans = [(match.start(), match.groups()) for match in RESEARCH_SPAN.finditer(report_text)]
    for first in LABELED_START.finditer(report_text):
        last = LABELED_END.search(report_text, first.end())
        following = LABELED_START.search(report_text, first.end())
        if last and (not following or last.start() < following.start()):
            spans.append((first.start(), (*first.groups(), *last.groups())))
    if spans:
        _, endpoints = min(spans, key=lambda item: item[0])
    elif re.search(r"(?:研究|分析)(?:开始|起止|时段|区间|时间)[于：:\s*]", report_text):
        return missing  # incomplete explicit research metadata must not turn market history into research time
    elif match := LEGACY_SPAN.search(report_text):
        endpoints = match.groups()
    else:
        return missing
    day, first, zone, end_day, last, end_zone = endpoints
    if bool(zone) != bool(end_zone):  # an unlabelled endpoint has no established timezone context
        return missing
    try:
        start, end = stamp(day, first, zone), stamp(end_day or day, last, end_zone)
    except ValueError:
        return missing
    if end < start and not end_day:  # the only inferred date change is an overnight, undated endpoint
        end += timedelta(days=1)
    if end < start:
        return missing
    if zone:
        shown = tuple(
            value.isoformat(timespec="seconds").replace("+00:00", "Z")
            if mark == "Z"
            else value.isoformat(timespec="seconds")
            for value, mark in ((start, zone), (end, end_zone))
        )
    else:
        fmt = "%Y-%m-%d %H:%M:%S" if first.count(":") == 2 or last.count(":") == 2 else "%Y-%m-%d %H:%M"
        shown = (start.strftime(fmt), end.strftime(fmt))
    minutes = round((end - start).total_seconds() / 60, 1)
    return {
        "start": shown[0], "end": shown[1], "minutes": minutes, "budget_minutes": budget,
        "budget_used": round(minutes / budget, 2) if budget else None,
    }  # fmt: skip


DEPTH_KEYS = ("verified", "tried", "searches", "pages_read", "evidence_rows", "checked_rows")
DEPTH_ALIASES = {
    "verified": ("verified", "names_verified"),
    "tried": ("tried", "names_tried"),
    "checked_rows": ("checked_rows", "evidence_rows_passed_content_check"),
}


def depth(handoff_text: str) -> dict:
    """Canonical depth counts, including current handoff aliases; canonical names take precedence, missing stays None."""
    found = {}
    for key in DEPTH_KEYS:
        found[key] = None
        for name in DEPTH_ALIASES.get(key, (key,)):
            if match := re.search(rf"^[-* \t]*{name}:[ \t]*(\d+)\b", handoff_text, re.MULTILINE):
                found[key] = int(match.group(1))
                break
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
    pass_values = {"verified", "pass"}
    unverified = [row for row in public if verified_at is not None and row[verified_at].lower() not in pass_values]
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
        if id(row) not in failing and (verified_at is None or cell(row, verified_at).lower() in pass_values)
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


ASSESSMENT_STEMS = {"eval", "oppo", "epsilon", "improve"}


def subject_artifacts(run: Path, final: str, suffix: str) -> list[Path]:
    """Keep research workers, excluding system assessments; an assessment final owns only its own artifacts."""
    final_stem = Path(final).stem
    return [
        path
        for path in sorted(run.glob(f"*{suffix}"))
        if (
            path.name == f"{final_stem}{suffix}"
            if final_stem in ASSESSMENT_STEMS
            else path.name.removesuffix(suffix) not in ASSESSMENT_STEMS
        )
    ]


def run_ledgers_content(run: Path, final: str) -> dict | None:
    """Check the subject's evidence, including research workers but excluding later assessment artifacts.

    Counts are summed and example ids are prefixed with their ledger's stem. A file with no table adds nothing.
    None when the subject's final ledger is missing.
    """
    if not (run / final.replace(".md", "_evidence.md")).is_file():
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
    for ledger in subject_artifacts(run, final, "_evidence.md"):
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


CLAIMED = re.compile(r"\b(?:checked_rows|evidence_rows_passed_content_check)\s*[:=]?\s*(\d+)")


def overstated_counts(run: Path, final: str) -> list[str]:
    """Handoffs that state more `checked_rows` than their ledger (the final one: all subject research ledgers) supports: rows the run itself marks candidate, rows with
    no excerpt and rows whose figure is not in the excerpt are not checked, whatever the handoff counts. A difference of up
    to 10% (and at least 3 rows) is allowed, because a row can be read in more than one way."""
    issues = []
    for handoff in subject_artifacts(run, final, "_handoff.md"):
        ledger = handoff.with_name(handoff.name.replace("_handoff.md", "_evidence.md"))
        claimed = CLAIMED.search(handoff.read_text(encoding="utf-8"))
        if not claimed or not ledger.is_file():
            continue
        if handoff.name == final.replace(
            ".md", "_handoff.md"
        ):  # the final handoff counts every ledger in the subject evidence scope
            measured = (run_ledgers_content(run, final) or {}).get("checked_rows", 0)
        else:
            measured = ledger_content(ledger.read_text(encoding="utf-8"))["checked_rows"]
        stated = int(claimed.group(1))
        if stated - measured > max(3, stated // 10):
            issues.append(
                f"{handoff.name}: states checked_rows {stated}, but {ledger.name} holds {measured} rows that are verified "
                "and pass the content check"
            )
    return issues


def content_issues(content: dict, final: str = "the final report") -> list[str]:
    """Findings of the content check of the ledger (the Content check in the references of the intent's practice)."""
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
            f"{final.replace('.md', '_evidence.md')}: the value is not in the excerpt for {content['numeric_rows'] - content['value_in_excerpt']} "
            f"of {content['numeric_rows']} numeric rows (for example {', '.join(content['value_not_in_excerpt_ids'])})"
        )
    return issues


PLAN = "### 今日买入计划"
NOTHING = re.compile(r"不买入|不买|无可买入|暂不买|没有可买入|不建议买入|无买入")


def to_number(cell: str) -> float | None:
    match = NUMBER.search(cell.replace(",", ""))
    return float(match.group().replace(",", "")) if match else None


def plan_checks(text: str, budget: float | None = None) -> dict:
    """The buy plan under `### 今日买入计划`: one row per purchase (code, close, quantity, amount). A purchase is whole
    board lots (100 shares, at least 200 on the STAR Market, codes starting 688), its amount is its close times its
    quantity, and the amounts add up to no more than the budget. No table is fine only when the section says nothing
    is bought."""
    body = text.split(PLAN, 1)[1].split("\n###", 1)[0] if PLAN in text else ""
    lines = [line for line in body.splitlines() if line.startswith("|")]
    issues, rows, total = [], 0, 0.0
    if len(lines) < 3:
        if PLAN in text and not NOTHING.search(body):
            issues.append("plan: no purchase table, and the plan does not say that nothing is bought")
        return {"rows": 0, "total": 0.0, "budget": budget, "issues": issues}
    header = [cell.lower() for cell in split_cells(lines[0])]
    code_at, price_at = column(header, "代码", "code"), column(header, "收盘价", "价格", "price", "close")
    quantity_at, amount_at = column(header, "数量", "股数", "quantity", "shares"), column(header, "金额", "amount")
    if None in (code_at, price_at, quantity_at, amount_at):
        return {
            "rows": 0,
            "total": 0.0,
            "budget": budget,
            "issues": ["plan: the table lacks a code, close, quantity or amount column"],
        }
    for line in lines[2:]:
        cells = split_cells(line)
        if len(cells) <= max(code_at, price_at, quantity_at, amount_at):
            continue
        code, price = cells[code_at], to_number(cells[price_at])
        quantity, amount = to_number(cells[quantity_at]), to_number(cells[amount_at])
        if price is None or quantity is None or amount is None:
            continue  # a total or a note line
        rows += 1
        total += amount
        lowest = 200 if code.startswith("688") else 100
        if quantity % 100 or quantity < lowest:
            issues.append(f"plan: {code} buys {quantity:g} shares, not whole board lots (at least {lowest}, in 100s)")
        if abs(price * quantity - amount) > max(1.0, 0.01 * amount):
            issues.append(f"plan: {code} amount {amount:g} is not its close {price:g} times {quantity:g} shares")
    if budget is not None and total > budget + 0.5:
        issues.append(f"plan: the amounts add up to {total:g} CNY, over the budget of {budget:g}")
    return {"rows": rows, "total": round(total, 2), "budget": budget, "issues": issues}


def report_checks(run: Path, intent_dir: Path | None = None, budget: float | None = None) -> dict:
    spec = intent_spec(intent_dir)
    final = spec["reports"][0] if spec["reports"] else None
    issues = []
    for name in spec["files"]:
        if not (run / name).is_file():
            issues.append(f"missing {name}")
    for name in spec["reports"]:
        if not (run / name).is_file():
            continue
        handoff = run / name.replace(".md", "_handoff.md")
        status = handoff_status(handoff.read_text(encoding="utf-8")) if handoff.is_file() else None
        if status is None:
            issues.append(f"{handoff.name}: no status line")
        elif status != "complete":
            issues.append(f"{handoff.name}: status {status}")
    text = (run / final).read_text(encoding="utf-8") if final and (run / final).is_file() else ""
    for heading in spec["sections"]:
        if heading not in text:
            issues.append(f"{final}: no {heading}")
    content = run_ledgers_content(run, final) if final else None
    if final and content is None:
        issues.append(f"missing {final.replace('.md', '_evidence.md')}")
    elif content is not None:
        issues += content_issues(content, final)
    if final:
        issues += overstated_counts(run, final)
    plan = plan_checks(text, budget)
    issues += plan["issues"]
    handoff = run / final.replace(".md", "_handoff.md") if final else None
    return {
        "run": str(run),
        "plan": plan,
        "content": content,
        "time": run_time(text, spec["budget_minutes"]),
        "depth": depth(handoff.read_text(encoding="utf-8") if handoff and handoff.is_file() else ""),
        "issues": issues,
        "ok": not issues,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="eval_run")
    parser.add_argument(
        "--reports", required=True, help="the report directory of the intent: one directory for each run"
    )
    parser.add_argument(
        "--intent-dir", required=True, help="the directory of the intent that was run: intent.md and practice.md"
    )
    parser.add_argument("--budget", type=float, help="the money the plan may spend, when the intent has such a budget")
    parser.add_argument(
        "--out", help="write the result (JSON) here; by default eval.json in the newest run's directory"
    )
    args = parser.parse_args(argv)
    intent_dir = Path(args.intent_dir)
    reports = intent_spec(intent_dir)["reports"]
    run = newest_run(Path(args.reports), reports[0], os.environ.get("ALPHASEEK_RUN")) if reports else None
    result = {
        "report": report_checks(run, intent_dir, args.budget)
        if run
        else {"run": None, "issues": ["no run found"], "ok": False},
    }
    text = json.dumps(result, ensure_ascii=False, indent=2)
    out = Path(args.out) if args.out else (run / "eval.json" if run else None)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
