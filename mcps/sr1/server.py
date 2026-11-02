"""AlphaSeek sr1 MCP server: train, search, status (and stop) over Streamable HTTP.

The server embeds flamepy.app and stays up, so it holds the Flame application itself: deep-search
models and training runs are service instances (sessions) of that one application. A search model's session
stays open until the server exits; a training run's closes when it is done. Clients call the tools asynchronously: `train` returns a job id at once,
`status` reports progress, and `search` answers when its model is ready. Every request needs
`Authorization: Bearer $ALPHASEEK_MCP_TOKEN`; /healthz is open.
"""

from __future__ import annotations

import asyncio
import atexit
import hmac
import os
import time
from typing import Any

import calls
import common
import flame
import metrics
from common import REPO_ID, ToolError
from deep import DeepSearch
from jobs import Jobs

jobs = Jobs(flame.cluster)
deep = DeepSearch(flame.cluster)
metrics.track_loaded(lambda: len(deep.status()))


def published_model() -> str | None:
    """The model `train` publishes by default, <namespace>/<name>, when both are configured."""
    namespace, name = os.environ.get("ALPHASEEK_HF_NAMESPACE"), os.environ.get("ALPHASEEK_HF_MODEL")
    return f"{namespace}/{name}" if namespace and name else None


def record_call(item: dict[str, Any]) -> None:
    calls.record(item)
    metrics.observe(item)


async def search(
    question: str,
    model: str | None = None,
    job_id: str | None = None,
    max_turns: int = 4,
) -> dict[str, Any]:
    """Answer a hard factual question by deep search of the web.

    A Hugging Face model reasons, issues web searches (DuckDuckGo by default), reads the results, and
    answers. It runs on a Flame GPU executor; its session stays open between calls, so the first call for
    a model takes minutes and later ones seconds. The model is the one `train` publishes by default;
    pass `model` (a Hugging Face repo id) for another, or job_id (from train) to use that training
    run's latest weights. Returns answer (null when the model gave none), searches, turns, reasoning,
    model, retriever, and sources (the URLs read), and complete (it searched and answered) with
    reason when it did not (no_search, no_answer). An answer of a call that is not complete is not
    evidence.
    """
    if not isinstance(question, str) or not question.strip():
        raise ToolError("question must be a non-empty string")
    turns = common.bounded_int({"max_turns": max_turns}, "max_turns", 4, 1, 8)
    web = os.environ.get("ALPHASEEK_WEB_PROVIDER") or "ddg"
    checkpoint = None
    if job_id:
        checkpoint = await asyncio.to_thread(jobs.checkpoint, job_id)
        model = checkpoint["model"]
    else:
        model = model or published_model()
    if not model or not REPO_ID.fullmatch(model):
        raise ToolError("model must be a Hugging Face repo id like owner/name (none configured)")
    started = time.monotonic()
    try:
        result = await deep.ask(model, None, question, turns, checkpoint, web)
    except ToolError as error:
        record_call(calls.entry(question, model, started, None, str(error)))
        raise
    complete, reason = calls.assess(result)
    record_call(calls.entry(question, model, started, result))
    return {**result, "complete": complete, "reason": reason}


def train(
    name: str | None = None,
    base_model: str | None = None,
    steps: int = 100,
    prompts_per_step: int = 64,
    group_size: int = 5,
) -> dict[str, Any]:
    """Train a new Search-R1 model on the Flame GPU cluster and publish it to Hugging Face.

    Starts the run and returns a job_id at once; training takes hours. The model is published as a
    private repo <namespace>/<name>; name defaults to the server's configured model name. The number of GPU trainers and rollout executors is the server's
    configuration. Follow progress with status; use the job_id with search to try
    the latest weights while it trains.
    """
    return jobs.start(
        {
            "name": name,
            "base_model": base_model,
            "steps": steps,
            "prompts_per_step": prompts_per_step,
            "group_size": group_size,
        }
    )


def status(job_id: str | None = None) -> dict[str, Any]:
    """Report a training job: state (running, published, failed, stopped), latest metrics, and the
    published repo. Without job_id, list the known jobs and the loaded search models."""
    if job_id:
        return jobs.status(job_id)
    return {**jobs.status(), "search_models": deep.status()}


def stop(job_id: str) -> dict[str, Any]:
    """Cancel a running training job; it stops at its next step and releases its GPUs."""
    return jobs.stop(job_id)


TOOLS = (train, search, status, stop)


def shutdown() -> None:
    """Close every Flame session this server holds, then the application itself."""
    jobs.stop_all()
    deep.close_all_sync()
    flame.cluster().close()


class BearerAuth:
    """ASGI middleware: Bearer token on everything except /healthz and /metrics."""

    def __init__(self, app: Any, token: str):
        self.app, self.token = app, token.strip().encode()

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        if scope["path"] == "/healthz":
            return await self._reply(send, 200, b"ok")
        if scope["path"] == "/metrics":  # counters only, no questions or answers; the NetworkPolicy limits who can ask
            body, content_type = metrics.exposition()
            return await self._reply(send, 200, body, content_type.encode())
        headers = dict(scope["headers"])
        supplied = headers.get(b"authorization", b"")
        if not (supplied.startswith(b"Bearer ") and hmac.compare_digest(supplied[7:], self.token)):
            return await self._reply(send, 401, b"unauthorized")
        await self.app(scope, receive, send)

    @staticmethod
    async def _reply(send: Any, status: int, body: bytes, content_type: bytes = b"text/plain") -> None:
        await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", content_type)]})
        await send({"type": "http.response.body", "body": body})


def build_app(token: str | None = None) -> Any:
    token = (token if token is not None else os.environ.get("ALPHASEEK_MCP_TOKEN") or "").strip()
    if not token:
        raise SystemExit("ALPHASEEK_MCP_TOKEN is required")
    from mcp.server.fastmcp import FastMCP
    from mcp.server.transport_security import TransportSecuritySettings

    # The default allow-list only admits localhost Host headers, which rejects the in-cluster Service
    # name. DNS-rebinding protection guards browsers reaching local servers; here every request must
    # carry the bearer token and the NetworkPolicy limits who can connect.
    security = TransportSecuritySettings(enable_dns_rebinding_protection=False)
    server = FastMCP("alphaseek-sr1", stateless_http=True, json_response=True, transport_security=security)
    for tool in TOOLS:
        server.tool()(tool)
    return BearerAuth(server.streamable_http_app(), token)


def main() -> None:
    import uvicorn

    common.use_src()
    os.chdir(common.ROOT)  # flamepy.app packages the working directory
    atexit.register(shutdown)
    uvicorn.run(
        build_app(),
        host=os.environ.get("ALPHASEEK_MCP_HOST", "0.0.0.0"),
        port=int(os.environ.get("ALPHASEEK_MCP_PORT", "8080")),
        timeout_graceful_shutdown=30,
    )


if __name__ == "__main__":
    main()
