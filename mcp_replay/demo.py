"""Self-contained demo: record once, replay against a healthy and a broken twin."""

from __future__ import annotations

import os
import sys
import tempfile

from .cassette import Cassette
from .grade import grade
from .record import record_from_messages
from .replay import replay
from .report import to_console

HEALTHY = [sys.executable, "-m", "mcp_replay.samples.sample_server"]
REGRESSED = [sys.executable, "-m", "mcp_replay.samples.sample_server_regressed"]

DEMO_MESSAGES = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "echo", "arguments": {"text": "hello"}},
    },
    {
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {"name": "add", "arguments": {"a": 2, "b": 3}},
    },
    {
        "jsonrpc": "2.0",
        "id": 5,
        "method": "tools/call",
        "params": {"name": "ping_time", "arguments": {}},
    },
]


def run(out_dir: str = None, color: bool = True) -> int:
    tmp = out_dir or tempfile.mkdtemp(prefix="mcp-replay-demo-")
    os.makedirs(tmp, exist_ok=True)
    cassette_path = os.path.join(tmp, "session.jsonl")

    cas = record_from_messages(HEALTHY, DEMO_MESSAGES)
    cas.save(cassette_path)
    print(f"Recorded {len(cas.requests)} requests -> {cassette_path}\n")

    loaded = Cassette.load(cassette_path)

    print("== Replay against the HEALTHY server (expect grade A, no regressions) ==")
    healthy = replay(HEALTHY, loaded)
    print(to_console(healthy, grade(healthy), color=color))

    print(
        "\n== Replay against the REGRESSED server "
        "(same tool surface, changed behaviour) =="
    )
    regressed = replay(REGRESSED, loaded)
    print(to_console(regressed, grade(regressed), color=color))

    print(
        "\nNote: tools/list is identical between the two servers, so a static "
        "surface diff sees nothing. mcp-replay catches the behaviour change."
    )
    return 0
