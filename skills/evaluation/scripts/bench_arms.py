"""The benchmark's arms: one Hermes agent, a different set of tools (docs/design/RFE36-search-benchmark, section 3).

Each arm gets a scratch HERMES_HOME with its own config.yaml, made from the chart's config of the intent: the model, the
turn budget and the prompt stay the same, and only the tools differ.
"""

from __future__ import annotations

import concurrent.futures
import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ARMS = ("a7k", "hermes", "general")
HERE = Path(__file__).resolve().parent
PROMPT = """Answer these questions about facts that may have changed recently, as of {as_of}. Use the tools you have to find each fact in an official or primary source, and read the source before you answer. Do not answer from memory.

{tools}

{questions}

Reply with only a JSON array, one object per question: {{"id": the question id, "value": the number or text, "unit": its unit, "source_url": the URL you read, "not_found": false}}. When you cannot find a value that exists in a source, or the fact does not exist, reply {{"id": ..., "not_found": true}}."""


# One line per arm naming the tools it has, as the intents and skills name theirs in production. Hermes defers MCP tools
# behind tool_search, so an arm that is not told its tools may never look for them.
TOOLS = {
    "hermes": "Your tools: web_search to find sources and web_extract to read a page.",
    "a7k": (
        "Your tools: mcp__sr1__search to find sources (ask it one narrow question at a time that names the entity, the "
        "metric, the period and the official source) and mcp__crawler__crawl to read a page. If you cannot see them, find "
        "them with tool_search."
    ),
    "general": (
        "Your tools: mcp__ddg__web_search to find sources and mcp__crawler__crawl to read a page. If you cannot see them, "
        "find them with tool_search."
    ),
}


def split_top_level(text: str) -> dict[str, str]:
    """A YAML file's top-level keys with their blocks (no parser: the chart's config is flat and simple)."""
    blocks: dict[str, list[str]] = {}
    key = None
    for line in text.splitlines():
        match = re.match(r"^([A-Za-z_][\w-]*):", line)
        if match:
            key = match.group(1)
            blocks[key] = []
        if key is not None:
            blocks[key].append(line)
    return {k: "\n".join(v) for k, v in blocks.items()}


def mcp_servers(block: str) -> dict[str, str]:
    """The servers of an `mcp_servers:` block, each with its lines."""
    servers: dict[str, list[str]] = {}
    name = None
    for line in block.splitlines()[1:]:
        match = re.match(r"^  ([\w-]+):\s*$", line)
        if match:
            name = match.group(1)
            servers[name] = []
        if name is not None:
            servers[name].append(line)
    return {k: "\n".join(v) for k, v in servers.items()}


def arm_config(base: str, arm: str, max_turns: int, ddg_command: list[str] | None = None) -> str:
    """The config.yaml of an arm. `hermes`: the built-in web toolset, no MCP servers. `a7k`: no web toolset, the sr1 and
    crawler MCP tools. `general`: no web toolset, the crawler and a DuckDuckGo search server."""
    if arm not in ARMS:
        raise ValueError(f"unknown arm {arm}")
    keep = {k: v for k, v in split_top_level(base).items() if k in ("model", "fallback_providers")}
    servers = mcp_servers(split_top_level(base).get("mcp_servers", ""))
    toolsets = "[web, todo]" if arm == "hermes" else "[todo]"
    parts = [keep.get("model", ""), keep.get("fallback_providers", "")]
    parts.append(f"platform_toolsets:\n  cli: {toolsets}")
    parts.append(f"agent:\n  max_turns: {max_turns}\n  reasoning_effort: medium")
    chosen = {"hermes": [], "a7k": ["sr1", "crawler"], "general": ["crawler"]}[arm]
    lines = [servers[n] for n in chosen if n in servers]
    if arm == "general":
        command = ddg_command or [sys.executable, str(HERE / "ddg_mcp.py")]
        lines.append("  ddg:\n    command: " + json.dumps(command[0]) + "\n    args: " + json.dumps(command[1:]))
    if lines:
        parts.append("mcp_servers:\n" + "\n".join(lines))
    return "\n".join(p for p in parts if p) + "\n"


def batches(tasks: list[dict], size: int) -> list[list[dict]]:
    """Batches of tasks on the same entity (a source is read once per batch), at most `size` each."""
    by_entity: dict[str, list[dict]] = {}
    for task in tasks:
        by_entity.setdefault(task["entity"], []).append(task)
    out: list[list[dict]] = []
    for group in by_entity.values():
        out += [group[i : i + size] for i in range(0, len(group), size)]
    return out


def prompt(batch: list[dict], arm: str = "hermes") -> str:
    questions = "\n".join(f"- {t['id']}: {t['question']}" for t in batch)
    return PROMPT.format(as_of=batch[0]["as_of"], tools=TOOLS[arm], questions=questions)


def parse_answers(output: str) -> list[dict]:
    """The JSON array in the agent's reply (the last one); [] when there is none."""
    for match in reversed(list(re.finditer(r"\[\s*\{.*?\}\s*\]", output, re.DOTALL))):
        try:
            data = json.loads(match.group())
        except json.JSONDecodeError:
            continue
        if isinstance(data, list) and all(isinstance(x, dict) for x in data):
            return data
    return []


def tokens(usage: dict) -> int | None:
    values = [v for k, v in usage.items() if isinstance(v, int) and ("token" in k) and "total" in k]
    if values:
        return values[0]
    parts = [v for k, v in usage.items() if isinstance(v, int) and "token" in k]
    return sum(parts) if parts else None


def hermes_home() -> Path:
    """The Hermes home the agent runs in. The image's Hermes only accepts its own home (HERMES_HOME, /opt/data), so the arms
    share it and swap config.yaml, as run-intent does, instead of using a home of their own."""
    return Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")


@contextlib.contextmanager
def arm_config_in_place(config: str):
    """Write the arm's config.yaml into the Hermes home for the arm's runs and put the previous one back afterwards."""
    target = hermes_home() / "config.yaml"
    previous = target.read_text(encoding="utf-8") if target.is_file() else None
    target.write_text(config, encoding="utf-8")
    try:
        yield
    finally:
        if previous is None:
            target.unlink(missing_ok=True)
        else:
            target.write_text(previous, encoding="utf-8")


def run_batch(arm: str, batch: list[dict], timeout: int, hermes: str = "hermes") -> dict:
    """One Hermes one-shot for a batch, with the arm's config already in place. Returns {answers, seconds, tokens, error}."""
    with tempfile.TemporaryDirectory(prefix=f"bench-{arm}-") as scratch:
        usage_file = Path(scratch, "usage.json")
        started = time.monotonic()
        try:
            done = subprocess.run(
                [hermes, "-z", prompt(batch, arm), "--usage-file", str(usage_file)],
                capture_output=True, text=True, timeout=timeout,
            )  # fmt: skip
            output, error = done.stdout, (done.stderr[-300:] if done.returncode else "")
        except subprocess.TimeoutExpired:
            output, error = "", f"timed out after {timeout}s"
        usage = {}
        if usage_file.is_file():
            try:
                usage = json.loads(usage_file.read_text())
            except json.JSONDecodeError:
                usage = {}
    return {
        "answers": parse_answers(output), "seconds": round(time.monotonic() - started, 1),
        "tokens": tokens(usage), "error": error,
    }  # fmt: skip


def result_lines(arm: str, batch: list[dict], repeat: int, outcome: dict) -> list[dict]:
    answered = {str(a.get("id")): a for a in outcome["answers"]}
    lines = []
    for task in batch:
        answer = answered.get(task["id"], {})
        lines.append(
            {
                "task_id": task["id"], "arm": arm, "repeat": repeat, "value": answer.get("value"),
                "unit": answer.get("unit"), "source_url": answer.get("source_url"),
                "not_found": bool(answer.get("not_found")), "answered": bool(answer),
                "seconds": round(outcome["seconds"] / len(batch), 1),
                "tokens": outcome["tokens"], "error": outcome["error"],
            }
        )  # fmt: skip
    return lines


def load_done(out: Path | None) -> dict[tuple[str, int], dict]:
    """The result lines already written to `out`, by (task id, repeat); the last line of a key wins."""
    done: dict[tuple[str, int], dict] = {}
    if out is not None and out.is_file():
        for text in out.read_text(encoding="utf-8").splitlines():
            if text.strip():
                line = json.loads(text)
                done[(line["task_id"], line["repeat"])] = line
    return done


def run_arm(
    arm: str,
    tasks: list[dict],
    settings: dict,
    base_config: str,
    runner=run_batch,
    sleep=time.sleep,
    out: Path | None = None,
) -> list[dict]:
    """Result lines of one arm: one per task per repeat. A failed batch yields lines without a value.

    The arm's config is in place for the whole arm, so its batches and repeats are independent and run `parallel` at a time
    (each is a Hermes one-shot; behind them sr1 and the crawler scale out on Flame). The arms themselves run one after the
    other, because they swap the one config. Lines come back in batch and repeat order whatever the finishing order.

    With `out`, every finished batch is appended to that file at once, and a batch whose lines are already there without an
    error is not run again: a retry after an evicted pod resumes where the arm stopped.
    """
    config = arm_config(base_config, arm, settings["maxTurns"])
    jobs = [(batch, repeat) for batch in batches(tasks, settings["batchSize"]) for repeat in range(settings["repeats"])]
    done = load_done(out)
    lock = threading.Lock()

    def one(job: tuple[list[dict], int]) -> list[dict]:
        batch, repeat = job
        kept = [done.get((t["id"], repeat)) for t in batch]
        if all(line is not None and not line["error"] for line in kept):
            return kept
        outcome = runner(arm, batch, settings.get("timeout", 900))
        sleep(settings.get("spacing", 2))
        lines = result_lines(arm, batch, repeat, outcome)
        if out is not None:
            with lock, out.open("a", encoding="utf-8") as handle:
                handle.writelines(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
        return lines

    with arm_config_in_place(config) if runner is run_batch else contextlib.nullcontext():
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, settings.get("parallel", 1))) as pool:
            return [line for lines in pool.map(one, jobs) for line in lines]
