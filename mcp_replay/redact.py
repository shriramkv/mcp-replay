"""Redact secrets before they are written to a cassette.

Cassettes are meant to be committed and shared, so anything sensitive that
flowed through the proxy has to be scrubbed at record time. Two mechanisms:

* key redaction  -- any dict key whose lowercased name matches a sensitive
  token (built-in list plus user-supplied ``--redact`` keys) has its value
  replaced with ``"<REDACTED>"``, at any depth.
* pattern redaction -- obvious secret-shaped strings (bearer tokens, long
  hex/base64 blobs) are masked wherever they appear as string leaves.
"""

from __future__ import annotations

import copy
import re
from typing import Any, Iterable

DEFAULT_KEYS = {
    "authorization",
    "api_key",
    "apikey",
    "token",
    "access_token",
    "refresh_token",
    "secret",
    "password",
    "passwd",
    "client_secret",
    "private_key",
}

_PATTERNS = [
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]+"),
    # Long opaque tokens (hex / base64). No hyphens, so UUIDs are left alone
    # for normalization to handle as volatile values rather than secrets.
    re.compile(r"\b[A-Za-z0-9_]{32,}\b"),
]

REDACTED = "<REDACTED>"


def _mask_string(value: str) -> str:
    out = value
    for pat in _PATTERNS:
        out = pat.sub(REDACTED, out)
    return out


def redact(obj: Any, extra_keys: Iterable[str] = ()) -> Any:
    """Return a deep-redacted copy of ``obj``."""
    keys = DEFAULT_KEYS | {k.lower() for k in extra_keys}
    return _walk(copy.deepcopy(obj), keys)


def _walk(obj: Any, keys: set) -> Any:
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if str(k).lower() in keys:
                out[k] = REDACTED
            else:
                out[k] = _walk(v, keys)
        return out
    if isinstance(obj, list):
        return [_walk(v, keys) for v in obj]
    if isinstance(obj, str):
        return _mask_string(obj)
    return obj
