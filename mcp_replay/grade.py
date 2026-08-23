"""Turn a replay result into an A-F behavioral-stability grade.

Four weighted dimensions, each a 0..1 rate over the replayed requests:

* responsiveness    (25%) -- every request got a well-formed response.
* match_rate        (45%) -- normalized response matched the recording.
* error_parity      (20%) -- result/error class matched the recording.
* structural_stab.  (10%) -- no keys added/removed, no type flips.

Any missing response (crash / silence) caps the grade at D, because a server
that stops answering is not "mostly stable".
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from .replay import ReplayResult

WEIGHTS = {
    "responsiveness": 0.25,
    "match_rate": 0.45,
    "error_parity": 0.20,
    "structural_stability": 0.10,
}


@dataclass
class Grade:
    score: float
    letter: str
    dimensions: Dict[str, float]
    capped: bool


def _letter(score: float) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _worst(a: str, b: str) -> str:
    order = "ABCDF"
    return a if order.index(a) >= order.index(b) else b


def grade(result: ReplayResult) -> Grade:
    n = result.total
    if n == 0:
        return Grade(0.0, "F", {k: 0.0 for k in WEIGHTS}, False)

    responded = [c for c in result.comparisons if c.status != "missing"]
    n_resp = len(responded)

    responsiveness = n_resp / n
    match_rate = result.matches / n
    error_parity = (
        sum("error-status-change" not in c.kinds for c in responded) / n
        if n
        else 0.0
    )
    structural = (
        sum("structure-change" not in c.kinds for c in responded) / n if n else 0.0
    )

    dims = {
        "responsiveness": responsiveness,
        "match_rate": match_rate,
        "error_parity": error_parity,
        "structural_stability": structural,
    }
    score = 100.0 * sum(dims[k] * w for k, w in WEIGHTS.items())
    letter = _letter(score)
    capped = False
    if result.missing:
        capped = letter in ("A", "B", "C")
        letter = _worst(letter, "D")
    return Grade(round(score, 1), letter, {k: round(v, 4) for k, v in dims.items()}, capped)
