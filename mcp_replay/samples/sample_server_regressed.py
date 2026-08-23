"""A regressed twin of the sample server.

Crucially, ``tools/list`` is byte-for-byte identical to the healthy server, so a
static surface diff sees nothing wrong. The behaviour, however, has drifted:

* ``add`` is off by one (a value-change regression).
* ``echo`` adds an extra ``echoed`` field to its result (a structure-change).

This is the exact class of bug mcp-replay exists to catch: the contract's shape
is unchanged, but the contract's behaviour is not.
"""

from __future__ import annotations

from . import sample_server as base


def call_tool(name, args):
    if name == "echo":
        return {
            "content": [{"type": "text", "text": str(args.get("text", ""))}],
            "echoed": True,  # structure-change vs the recording
        }
    if name == "add":
        return base._text(str(int(args.get("a", 0)) + int(args.get("b", 0)) + 1))
    if name == "ping_time":
        return base.call_tool(name, args)
    raise KeyError(name)


def serve(src=None, dst=None):
    base.serve(call=call_tool, src=src, dst=dst)


if __name__ == "__main__":
    serve()
