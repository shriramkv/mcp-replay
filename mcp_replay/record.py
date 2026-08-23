"""Record MCP traffic into a cassette.

Two entry points share one core:

* :func:`record_from_messages` -- drive a server with a known list of client
  messages (used by ``demo`` and by tests). Requests are sent and their
  responses captured; notifications are sent fire-and-forget and captured
  without a response.
* :func:`proxy_record` -- a transparent stdio proxy. It reads client messages
  from an input stream, forwards them to the real server, streams responses and
  server notifications back to the client, and tees request/response pairs into
  the cassette. Wire it into a client (e.g. Claude Desktop) in place of the
  server command to capture a real session.
"""

from __future__ import annotations

import json
import sys
from typing import IO, Iterable, List, Optional

from .cassette import Cassette
from .process import ServerProcess
from .redact import redact


def _is_request(msg: dict) -> bool:
    return isinstance(msg, dict) and "id" in msg and "method" in msg


def _is_notification(msg: dict) -> bool:
    return isinstance(msg, dict) and "id" not in msg and "method" in msg


def record_from_messages(
    server_cmd,
    messages: Iterable[dict],
    redact_keys: Iterable[str] = (),
    timeout: float = 5.0,
    cwd: Optional[str] = None,
) -> Cassette:
    cas = Cassette(meta={"server": server_cmd})
    server = ServerProcess(server_cmd, cwd=cwd).start()
    try:
        for msg in messages:
            if _is_request(msg):
                resp = server.request(msg, timeout=timeout)
                cas.add_request(redact(msg, redact_keys), redact(resp, redact_keys))
            elif _is_notification(msg):
                server.send(msg)
                cas.add_notification(redact(msg, redact_keys))
            else:
                server.send(msg)
    finally:
        server.close()
    return cas


def proxy_record(
    server_cmd,
    cassette_path: str,
    redact_keys: Iterable[str] = (),
    timeout: float = 30.0,
    src: Optional[IO] = None,
    dst: Optional[IO] = None,
    cwd: Optional[str] = None,
) -> Cassette:
    src = src or sys.stdin
    dst = dst or sys.stdout
    cas = Cassette(meta={"server": server_cmd})
    server = ServerProcess(server_cmd, cwd=cwd).start()

    def emit(obj: dict) -> None:
        dst.write(json.dumps(obj, ensure_ascii=False) + "\n")
        dst.flush()

    try:
        for line in src:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                server.send_raw(line)
                continue
            if _is_request(msg):
                resp = server.request(msg, timeout=timeout, on_other=emit)
                if resp is not None:
                    emit(resp)
                cas.add_request(redact(msg, redact_keys), redact(resp, redact_keys))
            elif _is_notification(msg):
                server.send(msg)
                cas.add_notification(redact(msg, redact_keys))
            else:
                # A response from client to a server-initiated request: forward.
                server.send(msg)
            cas.save(cassette_path)
    finally:
        server.close()
        cas.save(cassette_path)
    return cas
