"""A minimal MCP server over stdio with one tool, `web_search`, backed by DuckDuckGo (`ddgs`).

It exists only for the benchmark's `general` arm (DuckDuckGo search plus the crawler), so that arm runs in Hermes like
the others. It speaks just enough JSON-RPC for Hermes: initialize, tools/list, tools/call.
"""

from __future__ import annotations

import json
import sys

TOOL = {
    "name": "web_search",
    "description": "Search the web with DuckDuckGo. Returns a list of {title, url, snippet}.",
    "inputSchema": {
        "type": "object",
        "properties": {"query": {"type": "string"}, "max_results": {"type": "integer", "default": 8}},
        "required": ["query"],
    },
}


def search(query: str, max_results: int = 8) -> list[dict]:
    from ddgs import DDGS

    rows = DDGS().text(query, max_results=max(1, min(int(max_results), 20)))
    return [{"title": r.get("title"), "url": r.get("href"), "snippet": r.get("body")} for r in rows]


def handle(message: dict, run=search) -> dict | None:
    method, ident = message.get("method"), message.get("id")
    if ident is None:
        return None  # a notification
    if method == "initialize":
        result = {
            "protocolVersion": message.get("params", {}).get("protocolVersion", "2024-11-05"),
            "capabilities": {"tools": {}}, "serverInfo": {"name": "ddg", "version": "1"},
        }  # fmt: skip
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        arguments = message.get("params", {}).get("arguments", {})
        try:
            rows = run(str(arguments.get("query", "")), arguments.get("max_results", 8))
            result = {"content": [{"type": "text", "text": json.dumps(rows, ensure_ascii=False)}]}
        except Exception as error:
            result = {"isError": True, "content": [{"type": "text", "text": f"{type(error).__name__}: {error}"}]}
    else:
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        reply = handle(json.loads(line))
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
