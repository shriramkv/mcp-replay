"""Normalize responses and diff them for behavioral regressions.

Replaying a request against a fresh server run produces a response that is
*equivalent* but not byte-identical: the JSON-RPC ``id`` may differ, and result
payloads often carry volatile fields (timestamps, UUIDs, request ids). We mask
those before comparing so that a stable server scores a clean match, while a
genuine behaviour change still shows up.

``diff`` classifies a change into one or more kinds:

* ``missing-response``     -- server returned nothing / crashed.
* ``error-status-change``  -- result<->error class flipped.
* ``structure-change``     -- keys added/removed or a value's type changed.
* ``ordering-change``      -- a list has the same members in a different order.
* ``value-change``         -- a leaf value differs.
"""

from __future__ import annotations

import copy
import re
from typing import Any, Iterable, List, Optional, Set, Tuple

_TS = re.compile(
    r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:?\d{2})?"
)
_UUID = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)

IGNORED = "<IGNORED>"


def _mask_leaf(value: str) -> str:
    value = _TS.sub("<TS>", value)
    value = _UUID.sub("<UUID>", value)
    return value


def _match_path(path: List[str], pattern: str) -> bool:
    """dotted pattern with ``[]`` array wildcard, e.g. result.content[].text."""
    parts = pattern.replace("[]", ".[]").split(".")
    parts = [p for p in parts if p != ""]
    pi = 0
    for token in path:
        if pi >= len(parts):
            return False
        want = parts[pi]
        if want == "[]":
            if token.isdigit():
                pi += 1
                continue
            return False
        if token == want:
            pi += 1
            continue
        return False
    return pi == len(parts)


def normalize(
    response: Optional[dict],
    ignore_paths: Iterable[str] = (),
    mask_volatile: bool = True,
) -> Optional[dict]:
    if response is None:
        return None
    obj = copy.deepcopy(response)
    if isinstance(obj, dict):
        obj.pop("id", None)
        obj.pop("jsonrpc", None)
    return _walk(obj, [], list(ignore_paths), mask_volatile)


def _walk(obj: Any, path: List[str], ignore: List[str], mask: bool) -> Any:
    for pat in ignore:
        if path and _match_path(path, pat):
            return IGNORED
    if isinstance(obj, dict):
        return {k: _walk(v, path + [str(k)], ignore, mask) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_walk(v, path + [str(i)], ignore, mask) for i, v in enumerate(obj)]
    if isinstance(obj, str) and mask:
        return _mask_leaf(obj)
    return obj


def _is_error(resp: Optional[dict]) -> bool:
    return isinstance(resp, dict) and "error" in resp


def diff(
    recorded: Optional[dict],
    replayed: Optional[dict],
    ignore_paths: Iterable[str] = (),
    allow_reorder: bool = False,
) -> Tuple[Set[str], str]:
    """Return (kinds, first-detail). Empty kinds means a clean match."""
    if replayed is None:
        return {"missing-response"}, "no response from server on replay"
    rec = normalize(recorded, ignore_paths)
    rep = normalize(replayed, ignore_paths)
    kinds: Set[str] = set()
    if _is_error(recorded) != _is_error(replayed):
        kinds.add("error-status-change")
    detail = _compare(rec, rep, [], kinds, allow_reorder)
    return kinds, detail


def _compare(
    a: Any, b: Any, path: List[str], kinds: Set[str], allow_reorder: bool
) -> str:
    loc = "$" + "".join(f".{p}" for p in path)
    if type(a) is not type(b) and not _numeric_pair(a, b):
        kinds.add("structure-change")
        return f"{loc}: type {type(a).__name__} -> {type(b).__name__}"
    if isinstance(a, dict):
        detail = ""
        for k in a.keys() | b.keys():
            if k not in a or k not in b:
                kinds.add("structure-change")
                detail = detail or f"{loc}: key '{k}' " + (
                    "removed" if k not in b else "added"
                )
        for k in a.keys() & b.keys():
            d = _compare(a[k], b[k], path + [str(k)], kinds, allow_reorder)
            detail = detail or d
        return detail
    if isinstance(a, list):
        if len(a) != len(b):
            kinds.add("structure-change")
            return f"{loc}: length {len(a)} -> {len(b)}"
        if a == b:
            return ""
        # Same members in a different order: a reorder, not a content change.
        if _same_multiset(a, b):
            if allow_reorder:
                return ""
            kinds.add("ordering-change")
            return f"{loc}: list reordered"
        detail = ""
        for i, (x, y) in enumerate(zip(a, b)):
            d = _compare(x, y, path + [str(i)], kinds, allow_reorder)
            detail = detail or d
        return detail
    if a != b:
        kinds.add("value-change")
        return f"{loc}: {a!r} -> {b!r}"
    return ""


def _numeric_pair(a: Any, b: Any) -> bool:
    return isinstance(a, (int, float)) and isinstance(b, (int, float))


def _same_multiset(a: list, b: list) -> bool:
    try:
        import json

        return sorted(json.dumps(x, sort_keys=True) for x in a) == sorted(
            json.dumps(y, sort_keys=True) for y in b
        )
    except TypeError:
        return False
