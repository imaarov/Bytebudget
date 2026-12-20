"""Command line: bytebudget build/fw.map --chip stm8s103f3 --html report.html

Exit status: 0 = fits, 1 = over a limit (flash, RAM, or the stack does not fit),
2 = could not read input. That lets a build script stop when the firmware grows.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .chips import CHIPS, find_chip
from .model import build_model
from .report import format_report


def _positive(text: str) -> int:
    value = int(text, 0)
    if value <= 0:
        raise argparse.ArgumentTypeError("must be greater than 0")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bytebudget",
        description="What each function and variable costs in an SDCC STM8 build, "
                    "and the worst-case stack, proven from the machine code.",
    )
    parser.add_argument("map", type=Path, help="the .map file next to your .ihx")
    parser.add_argument("--ihx", type=Path, help="the .ihx file (default: next to the .map)")
    parser.add_argument("--chip", help="known chips: " + ", ".join(sorted(CHIPS)))
    parser.add_argument("--flash-size", "--max-flash", dest="flash", type=_positive,
                        help="flash size in bytes")
    parser.add_argument("--ram-size", "--max-ram", dest="ram", type=_positive,
                        help="RAM size in bytes (variables and stack must fit)")
    parser.add_argument("--top", type=_positive, help="show only the N biggest symbols")
    parser.add_argument("--html", type=Path, metavar="FILE",
                        help="write an interactive report (one file, works offline)")
    parser.add_argument("--lang", choices=("en", "fa"), default="en",
                        help="language the HTML report opens in (it can be switched there)")
    parser.add_argument("--json", type=Path, metavar="FILE", help="write everything as JSON")
    parser.add_argument("--no-asm", action="store_true",
                        help="leave the disassembly out of --html and --json (much smaller)")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    chip = None
    if args.chip:
        chip = find_chip(args.chip)
        if chip is None:
            print(f"bytebudget: no sizes known for {args.chip!r}; use --flash-size and --ram-size",
                  file=sys.stderr)
            return 2

    try:
        model = build_model(args.map, args.ihx, chip, args.flash, args.ram,
                            with_asm=not args.no_asm and bool(args.html or args.json))
    except (OSError, ValueError) as error:
        print(f"bytebudget: {error}", file=sys.stderr)
        return 2

    for warning in model["warnings"]:
        print(f"warning: {warning}", file=sys.stderr)
    model["warnings"] = []  # said once, on stderr
    print(format_report(model, args.top), end="")

    if args.json:
        args.json.write_text(json.dumps(model, ensure_ascii=False), encoding="utf-8")
    if args.html:
        from .html import write_html
        write_html(model, args.html, args.lang)

    return 1 if any(item["level"] == "error" for item in model["insights"]) else 0
