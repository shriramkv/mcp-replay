"""A tiny, deterministic stdio MCP server for demos and tests.

Speaks newline-delimited JSON-RPC 2.0 on stdin/stdout. Implements just enough
of MCP to exercise a replay: ``initialize``, ``tools/list``, ``tools/call`` for
three tools, and it ignores ``notifications/initialized``.

The ``ping_time`` tool deliberately returns volatile fields (a timestamp and a
UUID) so that normalization is exercised: a stable server should still score a
clean match on replay despite those fields changing run to run.
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone

SERVER_NAME = "sample-server"
PROTOCOL = "2025-06-18"

TOOLS = [
    {
        "name": "echo",
        "description": "Echo the provided text back.",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "add",
        "description": "Add two integers.",
        "inputSchema": {
            "type": "object",
            "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
            "required": ["a", "b"],
        },
    },
    {
        "name": "ping_time",
        "description": "Return a pong with the current time (volatile).",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _result(id_, result):
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def _error(id_, code, message):
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}


def _text(s):
    return {"content": [{"type": "text", "text": s}]}


def call_tool(name, args):
    """Overridden by the regressed variant to inject a behaviour change."""
    if name == "echo":
        return _text(str(args.get("text", "")))
    if name == "add":
        return _text(str(int(args.get("a", 0)) + int(args.get("b", 0))))
    if name == "ping_time":
        now = datetime.now(timezone.utc).isoformat()
        return {
            "content": [{"type": "text", "text": f"pong at {now}"}],
            "requestId": str(uuid.uuid4()),
        }
    raise KeyError(name)


def handle(msg, call=call_tool):
    method = msg.get("method")
    id_ = msg.get("id")
    if method == "initialize":
        return _result(
            id_,
            {
                "protocolVersion": PROTOCOL,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": "1.0.0"},
            },
        )
    if method == "tools/list":
        return _result(id_, {"tools": TOOLS})
    if method == "tools/call":
        params = msg.get("params", {})
        name = params.get("name")
        args = params.get("arguments", {})
        try:
            return _result(id_, call(name, args))
        except KeyError:
            return _error(id_, -32602, f"unknown tool: {name}")
    if method and method.startswith("notifications/"):
        return None
    return _error(id_, -32601, f"method not found: {method}")


def serve(call=call_tool, src=None, dst=None):
    src = src or sys.stdin
    dst = dst or sys.stdout
    for line in src:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle(msg, call=call)
        if resp is not None:
            dst.write(json.dumps(resp) + "\n")
            dst.flush()


if __name__ == "__main__":
    serve()
