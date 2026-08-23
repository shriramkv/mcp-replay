"""Spawn and talk to a stdio MCP server over newline-delimited JSON-RPC.

MCP's stdio transport frames each JSON-RPC 2.0 message as one UTF-8 line
terminated by ``\\n`` with no embedded newlines. This module wraps a server
subprocess with a background reader thread so callers get timeouts on an
otherwise-blocking read, plus a synchronous ``request`` helper that waits for
the response whose ``id`` matches the request while forwarding anything else
(notifications, server-initiated requests) to an optional callback.
"""

from __future__ import annotations

import json
import queue
import shlex
import subprocess
import threading
from typing import Any, Callable, Optional, Union

_SENTINEL = object()


class ServerProcess:
    """A running stdio MCP server subprocess."""

    def __init__(
        self,
        cmd: Union[str, list],
        cwd: Optional[str] = None,
        env: Optional[dict] = None,
    ) -> None:
        self.cmd = shlex.split(cmd) if isinstance(cmd, str) else list(cmd)
        self.cwd = cwd
        self.env = env
        self.proc: Optional[subprocess.Popen] = None
        self._q: "queue.Queue[Any]" = queue.Queue()
        self._stderr: list = []
        self._reader: Optional[threading.Thread] = None
        self._errreader: Optional[threading.Thread] = None

    # -- lifecycle ---------------------------------------------------------
    def start(self) -> "ServerProcess":
        self.proc = subprocess.Popen(
            self.cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=self.cwd,
            env=self.env,
            text=True,
            bufsize=1,
        )
        self._reader = threading.Thread(target=self._read_stdout, daemon=True)
        self._reader.start()
        self._errreader = threading.Thread(target=self._read_stderr, daemon=True)
        self._errreader.start()
        return self

    def _read_stdout(self) -> None:
        assert self.proc and self.proc.stdout
        for line in self.proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                self._q.put(json.loads(line))
            except json.JSONDecodeError:
                # A well-behaved server should not emit non-JSON on stdout;
                # surface it as a marker rather than silently dropping it.
                self._q.put({"__nonjson__": line})
        self._q.put(_SENTINEL)

    def _read_stderr(self) -> None:
        assert self.proc and self.proc.stderr
        for line in self.proc.stderr:
            self._stderr.append(line.rstrip("\n"))

    # -- io ----------------------------------------------------------------
    def _write(self, line: str) -> bool:
        """Write one line to the server. Returns False if the pipe is gone."""
        if not (self.proc and self.proc.stdin):
            return False
        try:
            self.proc.stdin.write(line + "\n")
            self.proc.stdin.flush()
            return True
        except (BrokenPipeError, OSError, ValueError):
            # Server has exited or closed its stdin: treat as no-op so callers
            # observe a missing response rather than an exception.
            return False

    def send(self, message: dict) -> bool:
        return self._write(json.dumps(message, ensure_ascii=False))

    def send_raw(self, line: str) -> bool:
        return self._write(line)

    def next_message(self, timeout: float) -> Optional[dict]:
        try:
            item = self._q.get(timeout=timeout)
        except queue.Empty:
            return None
        if item is _SENTINEL:
            return None
        return item

    def request(
        self,
        message: dict,
        timeout: float = 5.0,
        on_other: Optional[Callable[[dict], None]] = None,
    ) -> Optional[dict]:
        """Send a request and return the matching-id response, or None."""
        want = message.get("id")
        if not self.send(message):
            return None
        while True:
            msg = self.next_message(timeout)
            if msg is None:
                return None
            if isinstance(msg, dict) and msg.get("id") == want and (
                "result" in msg or "error" in msg
            ):
                return msg
            if on_other is not None:
                on_other(msg)

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stderr_text(self) -> str:
        return "\n".join(self._stderr)

    def close(self) -> None:
        if not self.proc:
            return
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except Exception:
            pass
        try:
            self.proc.terminate()
            self.proc.wait(timeout=3)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass
        for stream in (self.proc.stdout, self.proc.stderr):
            try:
                if stream:
                    stream.close()
            except Exception:
                pass

    def __enter__(self) -> "ServerProcess":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.close()
