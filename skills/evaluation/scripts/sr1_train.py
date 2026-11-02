"""Start a training run of the sr1 search model and wait for it, for the Argo workflow's training step.

    sr1_train.py --url http://alphaseek-sr1.alphaseek-system.svc:8080/mcp [--steps 50] [--name NAME]

The bearer token is read from ALPHASEEK_MCP_TOKEN. It calls the `train` tool, then polls `status` for the job until it
is no longer `running`, and exits 0 only when the job is `published`. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request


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
    with urllib.request.urlopen(request, timeout=120) as response:
        reply = json.loads(response.read())
    if "error" in reply:
        raise RuntimeError(f"{name}: {reply['error']}")
    result = reply["result"]
    if result.get("isError"):
        raise RuntimeError(f"{name}: {result['content'][0]['text'][:300]}")
    return json.loads(result["content"][0]["text"])


def wait(status, interval: float, sleep=time.sleep) -> dict:
    """Poll `status()` until the job leaves `running`; returns its last status."""
    while True:
        job = status()
        if job.get("state") != "running":
            return job
        sleep(interval)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="sr1_train")
    parser.add_argument("--url", required=True)
    parser.add_argument("--steps", type=int)
    parser.add_argument("--name")
    parser.add_argument("--interval", type=float, default=300)
    args = parser.parse_args(argv)
    token = os.environ.get("ALPHASEEK_MCP_TOKEN", "")
    arguments = {k: v for k, v in (("steps", args.steps), ("name", args.name)) if v is not None}
    started = call_tool(args.url, token, "train", arguments)
    job_id = started["job_id"]
    print("started", json.dumps(started, ensure_ascii=False), flush=True)
    job = wait(lambda: call_tool(args.url, token, "status", {"job_id": job_id}), args.interval)
    print("finished", json.dumps(job, ensure_ascii=False), flush=True)
    return 0 if job.get("state") == "published" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
