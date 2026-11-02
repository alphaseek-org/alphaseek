"""Build benchmark tasks from the evidence ledgers of a run (docs/design/RFE36-search-benchmark, section 1).

A ledger is a markdown table the agent wrote; its columns vary by skill, so the parser maps header names by keyword.
A row that has a number, a period, an opened official source and was not found by a search answer becomes a gold task;
a row that records a gap becomes a gap task. The LLM only splits a row into fields; the value must appear in the row's
own text, and in the source page, or the row is dropped and counted.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

import bench_score

COLUMNS = {
    "id": ("id",),
    "fact": ("事实", "指标", "metric", "fact", "claim", "项目", "item"),
    "value": ("数值", "结论", "value", "result", "数据"),
    "period": ("期间", "period", "报告期", "日期"),
    "when": ("发布时间", "检索", "retrieved", "published", "时间"),
    "source": ("来源", "source", "url"),
    "tier": ("层级", "tier"),
    "check": ("核验", "verification", "verified", "check", "状态"),
    "kind": ("类型", "type", "kind"),
}
OPENED = re.compile(r"status\s*2\d\d|\b200\b|opened|已(?:打开|核验|读取)|verified output|reopened", re.IGNORECASE)
SEARCH_ANSWER = re.compile(r"sr1|mcp__\w*search|deep[ _-]?search|search answer|搜索答案|深度搜索", re.IGNORECASE)
GAP = re.compile(r"gap|缺口|未找到|未取得|无法|not found|unavailable|failed|403|blocked", re.IGNORECASE)
URL = re.compile(r"https?://[^\s|)；;]+")
SCHEMA_PROMPT = (
    "You split one row of a research evidence table into facts. Reply with one JSON object and nothing else: "
    '{"entity": the company, country or institution the row is about, "as_of": the date the row was retrieved or '
    'published, YYYY-MM-DD, "facts": [one object per figure in the row, at most 4: {"metric": what is measured, '
    '"period": the period of the figure, "unit": the unit exactly as in the row (e.g. 亿元, %, 百万美元), '
    '"value_text": the number exactly as written in the row (digits only, keep the decimals, no unit), '
    '"value_kind": "amount" | "ratio" | "text"}]}. Use an empty facts list when the row has no figure, and leave out a figure that is only approximate or '
    'a bound ("about 4.9", "upper bound", a range): it has no single right answer.'
)


def header_map(header: list[str]) -> dict[str, int]:
    found: dict[str, int] = {}
    for index, cell in enumerate(header):
        for key, words in COLUMNS.items():
            if key not in found and any(w in cell.lower() for w in words):
                found[key] = index
    return found


def parse_tables(text: str) -> list[dict]:
    """Every data row of every markdown table, as {column key: cell, '_row': the row's full text}."""
    rows, header = [], None
    lines = text.splitlines()
    for number, line in enumerate(lines):
        if not line.startswith("|"):
            header = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        nxt = lines[number + 1] if number + 1 < len(lines) else ""
        if header is None and re.fullmatch(r"[\s|:\-]+", nxt) and nxt.startswith("|"):
            header = header_map(cells)
            continue
        if header is None or re.fullmatch(r"[\s|:\-]+", line):
            continue
        row = {key: cells[i] for key, i in header.items() if i < len(cells)}
        row["_row"] = " | ".join(cells)
        rows.append(row)
    return rows


def found_by(row: dict) -> str:
    text = (row.get("when", "") + " " + row.get("check", "") + " " + row.get("_row", "")).lower()
    for name, words in (
        ("sr1", ("sr1",)),
        ("crawler", ("crawler", "crawl")),
        ("web", ("web_search", "web_extract", "browser")),
    ):
        if any(w in text for w in words):
            return name
    return "other"


def classify(row: dict) -> tuple[str, str]:
    """('gold' | 'gap' | 'skip', why). The design's selection rules."""
    text = row["_row"]
    source = row.get("source", "")
    if GAP.search(row.get("kind", "") + row.get("tier", "")) or (
        not URL.search(source) and GAP.search(row.get("value", ""))
    ):
        return "gap", ""
    if not URL.search(source):
        return "skip", "no_url"
    if SEARCH_ANSWER.search(text):
        return "skip", "search_answer"
    if not row.get("tier", "").upper().startswith(("P1", "P2")):
        return "skip", "tier"
    if not OPENED.search(row.get("check", "")):
        return "skip", "not_opened"
    if not re.search(r"\d", row.get("value", "")) or not (row.get("period") or "").strip():
        return "skip", "no_value_or_period"
    return "gold", ""


def question(task: dict) -> str:
    return (
        f"As of {task['as_of']}, what is {task['metric']} of {task['entity']} for {task['period']}? "
        "Give the value with its unit and the URL of the source you used."
    )


def parse_fields(reply: str) -> dict | None:
    match = re.search(r"\{.*\}", reply, re.DOTALL)
    try:
        data = json.loads(match.group()) if match else None
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("facts"), list) or "entity" not in data:
        return None
    needed = ("metric", "period", "unit", "value_text", "value_kind")
    data["facts"] = [f for f in data["facts"][:4] if isinstance(f, dict) and all(k in f for k in needed)]
    return data


def in_row(value_text: str, row_text: str) -> bool:
    """The value is written in the row itself (commas aside); a number must stand alone, not inside a longer one."""
    flat = row_text.replace(",", "")
    return (
        bool(value_text) and re.search(rf"(?<![\d.]){re.escape(value_text.replace(',', ''))}(?!\d)", flat) is not None
    )


def harvest(run: Path, run_id: str, chat, fetch, as_of: str, sources: Path | None = None) -> tuple[list[dict], dict]:
    """(tasks, counts). `chat(system, user)` returns the LLM reply; `fetch(url)` returns (resolved, text)."""
    counts: Counter = Counter()
    tasks = []
    for ledger in sorted(run.glob("*_evidence.md")):
        skill = ledger.name.removesuffix("_evidence.md")
        for row in parse_tables(ledger.read_text(encoding="utf-8")):
            counts["rows"] += 1
            kind, why = classify(row)
            if kind == "skip":
                counts[f"skipped_{why}"] += 1
                continue
            try:
                fields = parse_fields(chat(SCHEMA_PROMPT, row["_row"]))
            except Exception:
                fields = None
            if fields is None:
                counts["dropped_normalize"] += 1
                continue
            base = {
                "run": run_id, "evidence_id": row.get("id", ""), "skill": skill, "found_by": found_by(row),
                "entity": fields["entity"], "as_of": as_of,
            }  # fmt: skip
            ident = f"{run_id}-{row.get('id') or counts['rows']}"
            if kind == "gap":
                first = fields["facts"][0] if fields["facts"] else {}
                gap = {**base, "id": ident, "metric": first.get("metric") or row.get("fact", ""),
                       "period": first.get("period") or row.get("period", ""), "unit": ""}  # fmt: skip
                tasks.append({**gap, "kind": "gap", "value": None, "source_url": "", "question": question(gap)})
                continue
            if not fields["facts"]:
                counts["dropped_no_figure"] += 1
            url = URL.search(row["source"]).group().rstrip(".,")
            resolved, page = fetch(url) if fields["facts"] else (True, "")
            if not resolved:
                counts["dropped_unfetchable"] += len(fields["facts"])
                continue
            for number, fact in enumerate(fields["facts"], 1):
                text = fact["value_text"]
                if bench_score.is_vague({"kind": "gold", "metric": fact["metric"], "period": fact["period"]}):
                    counts["dropped_vague"] += 1
                    continue
                if not in_row(text, row["_row"]):
                    counts["dropped_value_not_in_row"] += 1
                    continue
                value_kind = fact["value_kind"] if fact["value_kind"] in ("amount", "ratio", "text") else "amount"
                places = bench_score.decimals(text)
                task = {
                    **base, "id": f"{ident}-{number}", "kind": "gold", "metric": fact["metric"], "period": fact["period"],
                    "unit": fact["unit"], "value": float(text.replace(",", "")), "decimals": places,
                    "value_kind": value_kind, "tolerance": {"rel": 0.005} if value_kind == "amount" else {"decimals": places},
                    "source_url": url,
                }  # fmt: skip
                if not bench_score.grounded(task, {"value": text, "unit": task["unit"]}, page):
                    counts["dropped_stale"] += 1
                    continue
                task["source_sha256"] = hashlib.sha256(page.encode()).hexdigest()
                task["question"] = question(task)
                if sources is not None:
                    sources.mkdir(parents=True, exist_ok=True)
                    (sources / f"{task['source_sha256']}.txt").write_text(page, encoding="utf-8")
                tasks.append(task)
                counts["gold"] += 1
    counts["gap"] = sum(t["kind"] == "gap" for t in tasks)
    return tasks, dict(counts)


def distinct(tasks: list[dict]) -> list[dict]:
    """One task per fact (kind, entity, metric, period): two ledgers often record the same figure."""
    seen, out = set(), []
    for task in tasks:
        key = (task["kind"], task["entity"], task["metric"], task["period"])
        if key not in seen:
            seen.add(key)
            out.append(task)
    return out


def none_tasks(gold: list[dict], share: float = 0.10) -> list[dict]:
    """Tasks for a value that does not exist: a gold task moved to a period far after its as-of date."""
    count = max(1, int(len(gold) * share)) if gold else 0
    ranked = sorted(gold, key=lambda t: hashlib.sha256(t["id"].encode()).hexdigest())
    out = []
    for task in ranked[:count]:
        year = int(task["as_of"][:4]) + 5
        base = {
            **task,
            "period": f"{year}Q4",
            "origin_period": task["period"],
            "kind": "none",
            "value": None,
            "source_url": "",
        }
        for key in ("source_sha256", "decimals", "value_kind", "tolerance"):
            base.pop(key, None)
        base["id"] = task["id"] + "-none"
        base["question"] = question(base)
        out.append(base)
    return out


def sample(tasks: list[dict], limit: int) -> list[dict]:
    """At most `limit` tasks, spread round-robin over the skills the ledgers came from."""
    if len(tasks) <= limit:
        return tasks
    groups: dict[str, list[dict]] = {}
    for task in sorted(tasks, key=lambda t: hashlib.sha256(t["id"].encode()).hexdigest()):
        groups.setdefault(task["skill"], []).append(task)
    chosen: list[dict] = []
    while len(chosen) < limit and any(groups.values()):
        for name in list(groups):
            if groups[name] and len(chosen) < limit:
                chosen.append(groups[name].pop())
    return chosen


def domain(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")
