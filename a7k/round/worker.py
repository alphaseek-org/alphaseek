"""Run one isolated assignment inside a Flame agent session."""

import base64
import json
import os
import sys
import tempfile
from pathlib import Path

from runtime import hermes, identifier, read_artifact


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
    for ref in task["inputs"]:
        read_artifact(run, ref)
        inputs.append(str(run / ref))
    dest = run / role / key
    dest.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        prompt = (
            f"Assignment: {task['description']}\nInputs to read: {json.dumps(inputs)}\n"
            f"Working directory: {work}. Goal skill scripts: {methods}. "
            "Read only the listed evidence. Use this private directory for scratch files. "
            "Return your full Markdown handoff as your final response, including cited evidence. "
            "The coordinator publishes all reports. Do not write shared files."
        )
        result = hermes(
            base64.b64decode(os.environ["A7K_CONFIG_B64"], validate=True).decode(),
            spec + "\nResearch goal:\n" + goal,
            prompt,
            int(os.environ["A7K_TIMEOUT"]),
            work=work,
            skills=methods,
        )
    if not result:
        raise ValueError("empty Hermes handoff")
    output = dest / {"exec": "findings.md", "eval": "evaluation.md"}.get(role, "handoff.md")
    output.write_text(result)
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
