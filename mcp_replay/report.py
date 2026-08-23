"""Render a replay result and grade as console text, JSON, Markdown or badge."""

from __future__ import annotations

import json
from typing import Optional

from .grade import Grade
from .replay import ReplayResult

_COLOR = {"A": "brightgreen", "B": "green", "C": "yellow", "D": "orange", "F": "red"}
_DIM_LABEL = {
    "responsiveness": "Responsiveness",
    "match_rate": "Match rate",
    "error_parity": "Error parity",
    "structural_stability": "Structural stability",
}


def to_json(result: ReplayResult, g: Grade) -> str:
    payload = {
        "grade": g.letter,
        "score": g.score,
        "capped_by_missing": g.capped,
        "totals": {
            "requests": result.total,
            "matches": result.matches,
            "regressions": len(result.regressions),
            "missing": len(result.missing),
        },
        "dimensions": g.dimensions,
        "comparisons": [c.to_json() for c in result.comparisons],
    }
    return json.dumps(payload, indent=2)


def to_badge(g: Grade) -> str:
    payload = {
        "schemaVersion": 1,
        "label": "mcp-replay",
        "message": f"{g.letter} ({g.score:.0f})",
        "color": _COLOR.get(g.letter, "lightgrey"),
    }
    return json.dumps(payload)


def to_markdown(result: ReplayResult, g: Grade) -> str:
    lines = [
        f"# mcp-replay report",
        "",
        f"**Grade: {g.letter} ({g.score:.1f}/100)**"
        + ("  _(capped at D by a missing response)_" if g.capped else ""),
        "",
        f"- Requests replayed: {result.total}",
        f"- Matches: {result.matches}",
        f"- Regressions: {len(result.regressions)}",
        f"- Missing responses: {len(result.missing)}",
        "",
        "## Dimensions",
        "",
        "| Dimension | Rate |",
        "| --- | --- |",
    ]
    for k, v in g.dimensions.items():
        lines.append(f"| {_DIM_LABEL.get(k, k)} | {v * 100:.0f}% |")
    problems = result.regressions + result.missing
    if problems:
        lines += ["", "## Findings", "", "| Seq | Method | Status | Kinds | Detail |", "| --- | --- | --- | --- | --- |"]
        for c in problems:
            kinds = ", ".join(c.kinds) or "-"
            detail = (c.detail or "").replace("|", "\\|")
            lines.append(f"| {c.seq} | {c.method} | {c.status} | {kinds} | {detail} |")
    else:
        lines += ["", "_No regressions detected._"]
    return "\n".join(lines) + "\n"


def to_console(result: ReplayResult, g: Grade, color: bool = True) -> str:
    def paint(text: str, code: str) -> str:
        if not color:
            return text
        return f"\033[{code}m{text}\033[0m"

    grade_color = {"A": "32", "B": "32", "C": "33", "D": "33", "F": "31"}.get(
        g.letter, "37"
    )
    out = []
    out.append("mcp-replay: behavioral regression check")
    out.append("-" * 42)
    for c in result.comparisons:
        if c.status == "match":
            mark = paint("PASS", "32")
        elif c.status == "missing":
            mark = paint("MISS", "31")
        else:
            mark = paint("FAIL", "31")
        line = f"  [{mark}] #{c.seq} {c.method}"
        if c.kinds:
            line += "  " + paint(", ".join(c.kinds), "31")
        out.append(line)
        if c.detail and c.status != "match":
            out.append(f"         {c.detail}")
    out.append("-" * 42)
    for k, v in g.dimensions.items():
        out.append(f"  {_DIM_LABEL.get(k, k):<22} {v * 100:5.0f}%")
    out.append("-" * 42)
    grade_line = f"  GRADE {g.letter}  ({g.score:.1f}/100)"
    if g.capped:
        grade_line += "  capped at D by a missing response"
    out.append(paint(grade_line, grade_color))
    return "\n".join(out)
