"""The sr1 training set built from the benchmark's tasks (docs/design/RFE36-search-benchmark, *Training data*).

Reads every dated directory under the bench directory, keeps one example per distinct fact, holds out the latest run date and
one source domain in five, and writes the examples, a frozen corpus of the training sources' passages, and a manifest.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from bench_harvest import domain

EXAMPLE_FIELDS = (
    "id", "question", "kind", "value", "unit", "value_kind", "decimals", "tolerance", "as_of", "source_url",
    "source_sha256", "found_by", "skill",
)  # fmt: skip


def load(bench: Path) -> list[tuple[str, dict]]:
    """(run date, task) for every task of every dated directory, oldest first."""
    out = []
    for folder in sorted(p for p in bench.iterdir() if p.is_dir() and (p / "tasks.jsonl").is_file()):
        for line in (folder / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append((folder.name, json.loads(line)))
    return out


def fact(task: dict) -> tuple:
    return (task["entity"], task["metric"], task["period"])


def held_out_domain(url: str) -> bool:
    return int(hashlib.sha256(domain(url).encode()).hexdigest(), 16) % 5 == 0


def passages(text: str, size: int = 800) -> list[str]:
    """The text cut at paragraph breaks into passages of up to `size` characters."""
    out, current = [], ""
    for paragraph in (p.strip() for p in text.split("\n\n")):
        if not paragraph:
            continue
        while len(paragraph) > size:
            if current:
                out.append(current)
                current = ""
            out.append(paragraph[:size])
            paragraph = paragraph[size:]
        if len(current) + len(paragraph) + 2 > size and current:
            out.append(current)
            current = ""
        current = f"{current}\n\n{paragraph}" if current else paragraph
    return out + ([current] if current else [])


def example(task: dict, answers: list[str]) -> dict:
    return {**{k: task[k] for k in EXAMPLE_FIELDS if k in task}, "answers": answers}


def answer_forms(task: dict) -> list[str]:
    if task["kind"] == "none":
        return ["not_found"]
    value = f"{task['value']:g}" if isinstance(task["value"], (int, float)) else str(task["value"])
    return [f"{value}{task.get('unit') or ''}", value]


def build(bench: Path, out: Path, min_gold: int = 200, hotpot_share: float = 0.75) -> dict:
    """Write train.jsonl, heldout.jsonl, corpus.jsonl and manifest.json to `out`; returns the manifest."""
    tasks = load(bench)
    manifest: dict = {"hotpot_share": hotpot_share, "min_gold": min_gold}
    latest = tasks[-1][0] if tasks else ""
    gold: dict[tuple, tuple[str, dict]] = {}
    for date, task in tasks:
        if task["kind"] == "gold":
            gold[fact(task)] = (date, task)  # the latest run's version of a fact wins
    manifest["distinct_gold"] = len(gold)
    out.mkdir(parents=True, exist_ok=True)
    if len(gold) < min_gold:
        manifest["status"] = "collect_more"
        (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest
    nones: dict[tuple, tuple[str, dict]] = {fact(t): (d, t) for d, t in tasks if t["kind"] == "none"}
    nones = dict(list(nones.items())[: max(1, int(len(gold) * 0.10))])
    train, heldout = [], []
    for date, task in list(gold.values()) + list(nones.values()):
        hold = date == latest or (bool(task.get("source_url")) and held_out_domain(task["source_url"]))
        if task["kind"] == "none":  # a none task follows the fate of the gold task it came from
            origin = gold.get((task["entity"], task["metric"], gold_period(task)))
            hold = hold or (origin is not None and (origin[0] == latest or held_out_domain(origin[1]["source_url"])))
        (heldout if hold else train).append((date, task))
    corpus, seen = [], set()
    for date, task in train:
        sha = task.get("source_sha256")
        source = bench / date / "sources" / f"{sha}.txt"
        if sha and sha not in seen and source.is_file():
            seen.add(sha)
            title = domain(task["source_url"])
            corpus += [
                {"id": f"{sha[:12]}-{i}", "text": f"{title}: {p}"}
                for i, p in enumerate(passages(source.read_text(encoding="utf-8")))
            ]
    files = {
        "train.jsonl": [example(t, answer_forms(t)) for _, t in train],
        "heldout.jsonl": [example(t, answer_forms(t)) for _, t in heldout],
        "corpus.jsonl": corpus,
    }
    manifest["files"] = {}
    for name, rows in files.items():
        body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        (out / name).write_text(body, encoding="utf-8")
        manifest["files"][name] = {"rows": len(rows), "sha256": hashlib.sha256(body.encode()).hexdigest()}
    manifest.update(status="ready", latest_run_date=latest, runs=sorted({d for d, _ in tasks}))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def gold_period(none_task: dict) -> str:
    """The period of the gold task a none task was made from is not stored; none tasks carry it as `origin_period`."""
    return none_task.get("origin_period", "")
