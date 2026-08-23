"""Command-line interface for mcp-replay."""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from . import demo as demo_mod
from .cassette import Cassette
from .grade import grade
from .record import proxy_record
from .replay import replay
from .report import to_badge, to_console, to_json, to_markdown

_GRADES = "ABCDF"


def _worse_than(letter: str, minimum: str) -> bool:
    return _GRADES.index(letter) > _GRADES.index(minimum)


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="mcp-replay",
        description=(
            "Record MCP traffic and replay it to catch behavioral regressions "
            "between server versions."
        ),
    )
    sub = p.add_subparsers(dest="command", required=True)

    rec = sub.add_parser(
        "record",
        help="transparent stdio proxy that tees a live session into a cassette",
    )
    rec.add_argument("--server", required=True, help="server command to run")
    rec.add_argument("--cassette", required=True, help="output cassette path")
    rec.add_argument(
        "--redact",
        action="append",
        default=[],
        metavar="KEY",
        help="extra dict key to redact (repeatable)",
    )
    rec.add_argument("--timeout", type=float, default=30.0)

    rep = sub.add_parser(
        "replay", help="replay a cassette against a target server and grade it"
    )
    rep.add_argument("--server", required=True, help="target server command")
    rep.add_argument("--cassette", required=True, help="cassette path")
    rep.add_argument(
        "--ignore-path",
        action="append",
        default=[],
        metavar="PATH",
        help="response path to ignore, e.g. result.content[].text (repeatable)",
    )
    rep.add_argument("--allow-reorder", action="store_true")
    rep.add_argument("--timeout", type=float, default=5.0)
    rep.add_argument("--json", action="store_true", help="emit JSON report")
    rep.add_argument("--markdown", action="store_true", help="emit Markdown report")
    rep.add_argument("--badge", metavar="FILE", help="write shields.io badge JSON")
    rep.add_argument("--no-color", action="store_true")
    rep.add_argument(
        "--min-grade", metavar="LETTER", help="exit 1 if grade is below LETTER"
    )
    rep.add_argument(
        "--fail-on-regression",
        action="store_true",
        help="exit 1 if any regression or missing response is found",
    )

    d = sub.add_parser("demo", help="run a self-contained record + replay demo")
    d.add_argument("--dir", help="output directory (default: a temp dir)")
    d.add_argument("--no-color", action="store_true")

    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.command == "record":
        proxy_record(
            args.server,
            args.cassette,
            redact_keys=args.redact,
            timeout=args.timeout,
        )
        return 0

    if args.command == "demo":
        return demo_mod.run(out_dir=args.dir, color=not args.no_color)

    if args.command == "replay":
        cassette = Cassette.load(args.cassette)
        result = replay(
            args.server,
            cassette,
            ignore_paths=args.ignore_path,
            allow_reorder=args.allow_reorder,
            timeout=args.timeout,
        )
        g = grade(result)

        if args.badge:
            with open(args.badge, "w", encoding="utf-8") as fh:
                fh.write(to_badge(g))
        if args.json:
            print(to_json(result, g))
        elif args.markdown:
            print(to_markdown(result, g))
        else:
            print(to_console(result, g, color=not args.no_color))

        exit_code = 0
        if args.fail_on_regression and (result.regressions or result.missing):
            exit_code = 1
        if args.min_grade:
            minimum = args.min_grade.upper()
            if minimum in _GRADES and _worse_than(g.letter, minimum):
                exit_code = 1
        return exit_code

    return 2


if __name__ == "__main__":
    sys.exit(main())
