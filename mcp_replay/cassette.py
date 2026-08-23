"""Read and write cassettes: a recorded session of MCP traffic.

A cassette is a JSONL file. The first line is a meta header; every following
line is an interaction. Two interaction kinds are recorded:

* ``request``      -- a client->server request and the server's response.
* ``notification`` -- a client->server notification (no response expected).

Notifications are kept because a strict server may require, for example, the
``notifications/initialized`` notification before it will honour ``tools/call``.
Replay sends them fire-and-forget so the handshake is reproduced faithfully.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, List, Optional

SCHEMA = "mcp-replay/cassette@1"


@dataclass
class Interaction:
    seq: int
    kind: str  # "request" | "notification"
    message: dict
    response: Optional[dict] = None
    ts: float = field(default_factory=time.time)

    @property
    def method(self) -> str:
        return str(self.message.get("method", "?"))

    def to_json(self) -> dict:
        return {
            "seq": self.seq,
            "kind": self.kind,
            "ts": round(self.ts, 6),
            "message": self.message,
            "response": self.response,
        }

    @classmethod
    def from_json(cls, obj: dict) -> "Interaction":
        return cls(
            seq=int(obj["seq"]),
            kind=str(obj["kind"]),
            message=obj["message"],
            response=obj.get("response"),
            ts=float(obj.get("ts", 0.0)),
        )


@dataclass
class Cassette:
    interactions: List[Interaction] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    # -- writing -----------------------------------------------------------
    def add_request(self, message: dict, response: Optional[dict]) -> Interaction:
        it = Interaction(len(self.interactions), "request", message, response)
        self.interactions.append(it)
        return it

    def add_notification(self, message: dict) -> Interaction:
        it = Interaction(len(self.interactions), "notification", message, None)
        self.interactions.append(it)
        return it

    def save(self, path: str) -> None:
        header = {"schema": SCHEMA, "meta": self.meta}
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(header, ensure_ascii=False) + "\n")
            for it in self.interactions:
                fh.write(json.dumps(it.to_json(), ensure_ascii=False) + "\n")

    # -- reading -----------------------------------------------------------
    @classmethod
    def load(cls, path: str) -> "Cassette":
        interactions: List[Interaction] = []
        meta: dict = {}
        with open(path, "r", encoding="utf-8") as fh:
            lines = [ln for ln in (l.strip() for l in fh) if ln]
        if not lines:
            raise ValueError("empty cassette")
        header = json.loads(lines[0])
        if isinstance(header, dict) and header.get("schema", "").startswith(
            "mcp-replay/cassette"
        ):
            meta = header.get("meta", {})
            body = lines[1:]
        else:
            # Tolerate a header-less file of bare interactions.
            body = lines
        for ln in body:
            interactions.append(Interaction.from_json(json.loads(ln)))
        return cls(interactions=interactions, meta=meta)

    @property
    def requests(self) -> List[Interaction]:
        return [i for i in self.interactions if i.kind == "request"]
