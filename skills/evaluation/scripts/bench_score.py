"""Matching, grounding, metrics and the decision of the search benchmark (docs/design/RFE36-search-benchmark).

Everything here is deterministic and standard library only: a task and an answer go in, a verdict comes out.
"""

from __future__ import annotations

import math
import re
import unicodedata

# Scale of each unit word relative to one yuan or dollar; a percent stays a percent.
SCALES = {
    "万亿": 1e12, "trillion": 1e12, "亿": 1e8, "billion": 1e9, "bn": 1e9, "百万": 1e6, "million": 1e6, "mn": 1e6,
    "万": 1e4, "thousand": 1e3, "千": 1e3, "k": 1e3,
}  # fmt: skip
CURRENCY = r"(?:元|美元|港元|人民币|rmb|cny|yuan|usd|dollars?|\$)?"
UNIT = "|".join(sorted((re.escape(u) for u in SCALES), key=len, reverse=True))
NUMBER = re.compile(rf"(-?\d[\d,]*(?:\.\d+)?)\s*(%|bps?|个百分点|{UNIT})?\s*{CURRENCY}", re.IGNORECASE)
NUMBER_ONLY = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def decimals(text: str) -> int:
    """Decimals of a number as written ("222.38" -> 2)."""
    text = text.replace(",", "").strip()
    return len(text.split(".", 1)[1]) if "." in text else 0


def to_number(text: str) -> float | None:
    found = NUMBER_ONLY.search(str(text).replace(" ", ""))
    return float(found.group().replace(",", "")) if found else None


def scale(unit: str | None) -> float:
    """The multiplier of a unit string such as 亿元, billion USD or %; 1 when it has no scale word."""
    unit = (unit or "").lower()
    for word in sorted(SCALES, key=len, reverse=True):
        if word in unit:
            return SCALES[word]
    return 1.0


def is_percent(unit: str | None) -> bool:
    unit = (unit or "").lower()
    return "%" in unit or "percent" in unit or "百分" in unit or unit in ("bp", "bps")


def percent_value(value: float, unit: str | None) -> float:
    """A ratio in percent; basis points are divided by 100."""
    return value / 100 if (unit or "").lower() in ("bp", "bps") else value


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", str(text)).lower()
    return re.sub(r"[\s\W_]+", "", text)


def tolerance(task: dict) -> dict:
    return task.get("tolerance") or {"rel": 0.005}


def same_amount(gold: float, answer: float, gold_decimals: int, rel: float, gold_scale: float) -> bool:
    """Within `rel`, or equal at the gold's own rounding, whichever is looser, never looser than 2%."""
    if gold == answer:
        return True
    half_step = 0.5 * 10 ** (-gold_decimals) * gold_scale
    loosest = min(max(rel, half_step / abs(gold)) if gold else rel, 0.02)
    return abs(gold - answer) <= loosest * abs(gold)


def split_answer(answer: dict) -> tuple[float | None, str]:
    """The answer's number and its unit; the unit may also be inside a value such as "222.38亿元"."""
    raw = str(answer.get("value", ""))
    number = to_number(raw)
    unit = str(answer.get("unit") or "")
    tail = NUMBER_ONLY.sub("", raw, count=1).strip()
    return number, unit or tail


def matches(task: dict, answer: dict) -> bool:
    """Whether the answer's value is the task's gold, by the rule of the task's value kind."""
    if task.get("kind") == "none":
        return bool(answer.get("not_found"))
    if answer.get("not_found") or task.get("value") is None:
        return False
    kind = task.get("value_kind", "amount")
    if kind == "text":
        return normalize_text(answer.get("value", "")) == normalize_text(task["value"])
    number, unit = split_answer(answer)
    if number is None:
        return False
    if kind == "ratio":
        places = tolerance(task).get("decimals", task.get("decimals", 2))
        return round(percent_value(number, unit), places) == round(
            percent_value(float(task["value"]), task.get("unit")), places
        )
    gold_scale = scale(task.get("unit"))
    ours = number * (scale(unit) if unit else gold_scale)
    return same_amount(
        float(task["value"]) * gold_scale, ours, task.get("decimals", decimals(str(task["value"]))),
        tolerance(task).get("rel", 0.005), gold_scale,
    )  # fmt: skip


def numbers_in(text: str) -> list[tuple[float, str]]:
    """Every number in the text with the unit word after it (empty when none)."""
    found = []
    for match in NUMBER.finditer(text):
        try:
            found.append((float(match.group(1).replace(",", "")), (match.group(2) or "").lower()))
        except ValueError:
            continue
    return found


def grounded(task: dict, answer: dict, page: str) -> bool:
    """Whether the answer's value appears in the cited page, as written or after unit conversion."""
    if not page:
        return False
    if task.get("value_kind") == "text":
        return normalize_text(answer.get("value", "")) in normalize_text(page)
    number, unit = split_answer(answer)
    if number is None:
        return False
    flat = page.replace(",", "")
    plain = str(answer.get("value", "")).replace(",", "")
    shown = re.sub(r"[^\d.\-]", "", plain)
    if shown and re.search(rf"(?<![\d.]){re.escape(shown)}(?!\d)", flat):
        return True  # the page prints the number as the answer does ("222.38" under a 亿元 heading)
    probe = dict(task, value_kind=task.get("value_kind", "amount"))
    for candidate, unit_word in numbers_in(page):
        if matches(probe, {"value": candidate, "unit": unit_word or "元"}):
            return True  # a number with its own unit word, or a bare amount in yuan
        if not unit_word and matches(probe, {"value": candidate, "unit": task.get("unit")}):
            return True  # a bare number under the unit of its table heading
    return False


def judge(task: dict, answer: dict | None, page: str | None, resolved: bool) -> str:
    """One repeat's verdict: correct, ungrounded_correct, wrong, fabricated or missing."""
    if answer is None or (answer.get("not_found") and task.get("kind") != "none"):
        return "missing"
    if task.get("kind") == "none":
        return "correct" if answer.get("not_found") else "fabricated"
    if answer.get("value") in (None, ""):
        return "missing"
    if matches(task, answer):
        return "correct" if resolved and grounded(task, answer, page or "") else "ungrounded_correct"
    return "wrong" if resolved else "fabricated"


def majority(verdicts: list[str]) -> dict:
    """A task's result over its repeats: correct or answered when so in at least half of them (rounded up)."""
    need = math.ceil(len(verdicts) / 2)
    correct = sum(v == "correct" for v in verdicts) >= need
    answered = sum(v != "missing" for v in verdicts) >= need
    flags = {v: sum(x == v for x in verdicts) >= need for v in ("ungrounded_correct", "fabricated")}
    return {"answered": answered, "correct": correct, **flags}


def metrics(tasks: list[dict], results: dict[str, dict]) -> dict:
    """The per-arm metrics of the design. `results` maps a task id to `majority(...)`."""
    gold = [t for t in tasks if t["kind"] == "gold" and t["id"] in results]
    answered = sum(results[t["id"]]["answered"] for t in gold)
    correct = sum(results[t["id"]]["correct"] for t in gold)
    other = [t for t in tasks if t["kind"] != "gold" and t["id"] in results]
    return {
        "requested": len(gold), "answered": answered, "correct": correct, "wrong": answered - correct,
        "missing": len(gold) - answered,
        "recall": round(correct / len(gold), 3) if gold else None,
        "precision": round(correct / answered, 3) if answered else None,
        "ungrounded_correct": sum(results[t["id"]]["ungrounded_correct"] for t in gold),
        "fabricated": sum(results[t["id"]]["fabricated"] for t in gold + other),
        "gap_found": sum(results[t["id"]]["correct"] for t in other if t["kind"] == "gap"),
        "none_correct": sum(results[t["id"]]["correct"] for t in other if t["kind"] == "none"),
        "none_requested": sum(t["kind"] == "none" for t in other),
    }  # fmt: skip


def paired(tasks: list[dict], one: dict[str, dict], two: dict[str, dict]) -> dict:
    """Gold tasks where only `one` was correct, only `two` was, and the lead of `one` over `two`."""
    ids = [t["id"] for t in tasks if t["kind"] == "gold" and t["id"] in one and t["id"] in two]
    only_one = sum(one[i]["correct"] and not two[i]["correct"] for i in ids)
    only_two = sum(two[i]["correct"] and not one[i]["correct"] for i in ids)
    return {"tasks": len(ids), "only_first": only_one, "only_second": only_two, "lead": only_one - only_two}


def decide(tasks: list[dict], arms: dict[str, dict[str, dict]], settings: dict) -> dict:
    """Does `ours` beat `hermes`? The decision of the design (section 3, Decision)."""
    margin = settings.get("margin", {})
    out = {"decision": "cannot_judge", "reason": "", "attribution": None}
    if "ours" not in arms or "hermes" not in arms:
        out["reason"] = "both the ours and the hermes arms are needed"
        return out
    both = paired(tasks, arms["ours"], arms["hermes"])
    need = max(margin.get("facts", 3), margin.get("share", 0.10) * both["tasks"])
    if both["tasks"] < settings.get("minGoldTasks", 30):
        out["reason"] = (
            f"{both['tasks']} gold tasks answered by both arms, at least {settings.get('minGoldTasks', 30)} needed"
        )
        return out
    ours, theirs = metrics(tasks, arms["ours"]), metrics(tasks, arms["hermes"])
    precision_ok = (ours["precision"] or 0) >= (theirs["precision"] or 0) - margin.get("precision", 0.02)
    wins = both["lead"] >= need and both["only_first"] >= 2 * both["only_second"] and precision_ok
    out.update(paired=both, margin=need, precision_ok=precision_ok)
    if wins:
        out.update(
            decision="ours_wins",
            reason=f"lead {both['lead']} >= margin {need:g}, {both['only_first']} against {both['only_second']} only-correct",
        )
        return out
    out["decision"] = "hermes_wins_or_ties"
    out["reason"] = (
        f"lead {both['lead']} (margin {need:g}), {both['only_first']} ours-only against {both['only_second']} hermes-only, precision ok: {precision_ok}"
    )
    out["attribution"] = attribute(tasks, arms, need, both)
    return out


def attribute(tasks: list[dict], arms: dict[str, dict[str, dict]], need: float, both: dict) -> dict | None:
    """When ours does not win, which part is weak, from the `general` arm (design section 3, Decision)."""
    if "general" not in arms:
        return None
    general = paired(tasks, arms["general"], arms["ours"])
    if general["lead"] >= need:
        return {
            "weak": "sr1",
            "action": "train sr1 on the benchmark's tasks, or drop sr1 and keep the crawler",
            "general_vs_ours": general,
        }
    if abs(general["lead"]) < need and both["lead"] <= -need:
        return {
            "weak": "retrieval path",
            "action": "fix sources, extraction or query rules",
            "general_vs_ours": general,
        }
    return {"weak": "undetermined", "action": "inspect the per-type results", "general_vs_ours": general}


def by_type(tasks: list[dict], arms: dict[str, dict[str, dict]], key: str) -> dict:
    """Metrics per arm for each value of a task field (`skill` or `found_by`)."""
    groups = sorted({t.get(key) or "other" for t in tasks if t["kind"] == "gold"})
    return {
        group: {
            arm: metrics([t for t in tasks if (t.get(key) or "other") == group], results)
            for arm, results in arms.items()
        }
        for group in groups
    }
