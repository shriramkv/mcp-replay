"""Replay a cassette against a target server and compare responses."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, List, Optional

from .cassette import Cassette
from .normalize import diff
from .process import ServerProcess


@dataclass
class Comparison:
    seq: int
    method: str
    status: str  # "match" | "regression" | "missing"
    kinds: List[str] = field(default_factory=list)
    detail: str = ""

    def to_json(self) -> dict:
        return {
            "seq": self.seq,
            "method": self.method,
            "status": self.status,
            "kinds": self.kinds,
            "detail": self.detail,
        }


@dataclass
class ReplayResult:
    comparisons: List[Comparison] = field(default_factory=list)
    server_cmd: object = None

    @property
    def total(self) -> int:
        return len(self.comparisons)

    @property
    def matches(self) -> int:
        return sum(c.status == "match" for c in self.comparisons)

    @property
    def regressions(self) -> List[Comparison]:
        return [c for c in self.comparisons if c.status == "regression"]

    @property
    def missing(self) -> List[Comparison]:
        return [c for c in self.comparisons if c.status == "missing"]


def replay(
    server_cmd,
    cassette: Cassette,
    ignore_paths: Iterable[str] = (),
    allow_reorder: bool = False,
    timeout: float = 5.0,
    cwd: Optional[str] = None,
) -> ReplayResult:
    result = ReplayResult(server_cmd=server_cmd)
    server = ServerProcess(server_cmd, cwd=cwd).start()
    try:
        for it in cassette.interactions:
            if it.kind == "notification":
                server.send(it.message)
                continue
            replayed = server.request(it.message, timeout=timeout)
            kinds, detail = diff(
                it.response, replayed, ignore_paths, allow_reorder
            )
            if replayed is None:
                status = "missing"
            elif kinds:
                status = "regression"
            else:
                status = "match"
            result.comparisons.append(
                Comparison(it.seq, it.method, status, sorted(kinds), detail)
            )
    finally:
        server.close()
    return result
