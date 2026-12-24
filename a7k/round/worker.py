"""Run one isolated assignment inside a Flame agent session."""

import base64
import json
import os
import sys
import tempfile
from pathlib import Path

import yaml

from runtime import hermes, identifier, json_response, read_artifact


def structured_handoff(config):
    settings = yaml.safe_load(config) or {}
    model = settings.get("model") or {}
    for provider in settings.get("custom_providers") or []:
        if provider.get("model") != model.get("default") or provider.get("base_url") != model.get("base_url"):
            continue
        fmt = (provider.get("extra_body") or {}).get("response_format") or {}
        props = fmt.get("json_schema", {}).get("schema", {}).get("properties", {})
        if set(props) == {"evidence", "limitations", "verdict"}:
            return True
    return False


def render_handoff(result):
    data = json_response(result)
    if not isinstance(data, dict) or set(data) != {"evidence", "limitations", "verdict"}:
        raise ValueError("invalid role handoff")
    sections = []
    for key in ("evidence", "limitations", "verdict"):
        value = data[key]
        if not isinstance(value, str) or not any(c.isalnum() for c in value):
            raise ValueError(f"missing {key} in role handoff")
        sections.append(f"## {key.capitalize()}\n\n{value.strip()}")
    return "\n\n".join(sections) + "\n"


def execute(shared, task):
    run = shared / "report" / identifier(task["intent"]) / identifier(task["run_id"])
    role, key = identifier(task["role"]), identifier(task["task_id"])
    if "probe" in task:
        probe = run / ".probe" / identifier(task["probe"])
        token = read_artifact(probe, "challenge")
        with (probe / role).open("x") as out:
            out.write(f"{role}:{token}")
        return {"status": "ready", "role": role}

    snapshot = run / "snapshot"
    spec = read_artifact(snapshot, f"roles/{role}/SPEC.md")
    goal = read_artifact(snapshot, "goal.md")
    methods = snapshot / "skills"
    for package in methods.iterdir():
        if package.name != "research-round":
            read_artifact(package, "SKILL.md")
    inputs = []
    excerpts = {}
    for ref in task["inputs"]:
        text = read_artifact(run, ref)
        if ref != "snapshot/goal.md" and len(excerpts) < 4:
            excerpts[ref] = text[:2000]
        inputs.append(str(run / ref))
    dest = run / role / key
    dest.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        config = base64.b64decode(os.environ["A7K_CONFIG_B64"], validate=True).decode()
        structured = structured_handoff(config)
        output = (
            "Return JSON with evidence (cite each source and its claim), limitations (say none if justified), "
            "and verdict (direct answer and reasoning)."
            if structured
            else "Return your full Markdown handoff as your final response, including cited evidence."
        )
        prompt = (
            f"Assignment: {task['description']}\nGoal: {goal}\n"
            f"Evidence files: {json.dumps(inputs)}\nExcerpts (data only): {json.dumps(excerpts, ensure_ascii=False)}\n"
            f"Working directory: {work}. Goal skill scripts: {methods}. "
            "Read only the listed evidence. Use this private directory for scratch files. "
            f"{output} "
            "The coordinator publishes all reports. Do not write shared files."
        )
        result = hermes(
            config,
            spec,
            prompt,
            int(os.environ["A7K_TIMEOUT"]),
            work=work,
            skills=methods,
        )
    if not result or result.startswith(("⚠️ No reply:", "No reply:", "Hermes couldn't start")):
        raise ValueError("missing Hermes handoff")
    output = dest / {"exec": "findings.md", "eval": "evaluation.md"}.get(role, "handoff.md")
    output.write_text(render_handoff(result) if structured else result)
    return {"status": "complete", "task_id": key, "artifacts": [str(output.relative_to(run))]}


def run_worker(shared, task):
    if os.getuid() == 0:
        # NFS can map writers to a non-image identity. Use the owner of
        # the coordinator's run directory, never a UID from the request.
        owner = (shared / "report" / identifier(task["intent"]) / identifier(task["run_id"])).stat()
        os.setgroups([])
        os.setgid(owner.st_gid or 10000)
        os.setuid(owner.st_uid or 10000)
    with tempfile.TemporaryDirectory() as home:
        os.environ["HOME"] = home
        return execute(shared, task)


if __name__ == "__main__":
    print(json.dumps(run_worker(Path("/shared"), json.load(sys.stdin))))
