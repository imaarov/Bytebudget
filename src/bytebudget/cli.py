"""Command line: bytebudget build/fw.map --chip stm8s103f3 --html report.html

Exit status: 0 = fits, 1 = over a limit (flash, RAM, or the stack does not fit),
2 = could not read input. That lets a build script stop when the firmware grows.

    bytebudget diff old/fw.map new/fw.map --markdown comment.md

compares two builds. It exits 1 when a --fail-*-growth budget is broken or the new
build is over a limit, so a pull request check can stop a change that costs too much.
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


def _chip_from(args):
    """The chip named on the command line, None if none was named, or 2 (after saying so) if unknown."""
    if not args.chip:
        return None
    chip = find_chip(args.chip)
    if chip is None:
        print(f"bytebudget: no sizes known for {args.chip!r}; use --flash-size and --ram-size",
              file=sys.stderr)
        return 2
    return chip


def diff_main(argv: list[str]) -> int:
    from .diff import compare, exceeded, format_diff, format_markdown

    parser = argparse.ArgumentParser(
        prog="bytebudget diff",
        description="What a change cost: two builds of the same firmware, compared symbol by symbol.")
    parser.add_argument("old", type=Path, help="the .map of the build before the change")
    parser.add_argument("new", type=Path, help="the .map of the build after the change")
    parser.add_argument("--old-ihx", type=Path, help="the old .ihx (default: next to the old .map)")
    parser.add_argument("--new-ihx", type=Path, help="the new .ihx (default: next to the new .map)")
    parser.add_argument("--chip", help="known chips: " + ", ".join(sorted(CHIPS)))
    parser.add_argument("--flash-size", dest="flash", type=_positive, help="flash size in bytes")
    parser.add_argument("--ram-size", dest="ram", type=_positive, help="RAM size in bytes")
    parser.add_argument("--top", type=_positive, default=12, help="list the N biggest changes (default 12)")
    parser.add_argument("--markdown", type=Path, metavar="FILE",
                        help="write a pull request comment (Markdown)")
    parser.add_argument("--json", type=Path, metavar="FILE", help="write the comparison as JSON")
    parser.add_argument("--fail-flash-growth", type=int, metavar="BYTES",
                        help="exit 1 if flash grew by more than this many bytes")
    parser.add_argument("--fail-ram-growth", type=int, metavar="BYTES",
                        help="exit 1 if RAM variables grew by more than this many bytes")
    args = parser.parse_args(argv)

    chip = _chip_from(args)
    if isinstance(chip, int):
        return 2
    models = []
    for label, path, ihx in (("old", args.old, args.old_ihx), ("new", args.new, args.new_ihx)):
        try:
            model = build_model(path, ihx, chip, args.flash, args.ram, with_asm=False)
        except (OSError, ValueError) as error:
            print(f"bytebudget: {label} build: {error}", file=sys.stderr)
            return 2
        for warning in model["warnings"]:
            print(f"warning ({label} build): {warning}", file=sys.stderr)
        models.append(model)
    old, new = models

    result = compare(old, new)
    print(format_diff(result, args.top), end="")
    if args.markdown:
        args.markdown.write_text(format_markdown(result, args.top), encoding="utf-8")
    if args.json:
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    broken = exceeded(result, args.fail_flash_growth, args.fail_ram_growth)
    for sentence in broken:
        print(f"bytebudget: {sentence}", file=sys.stderr)
    over = [item for item in new["insights"] if item["level"] == "error"]
    return 1 if broken or over else 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "diff":
        return diff_main(argv[1:])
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
    parser.add_argument("--why", metavar="NAME",
                        help="say what pulls this function or variable into the firmware")
    parser.add_argument("--json", type=Path, metavar="FILE", help="write everything as JSON")
    parser.add_argument("--no-asm", action="store_true",
                        help="leave the disassembly out of --html and --json (much smaller)")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    chip = _chip_from(args)
    if isinstance(chip, int):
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
    if args.why:
        from .why import explain
        answer = explain(model, args.why)
        if answer is None:
            print(f"bytebudget: no symbol called {args.why!r} in {args.map.name}", file=sys.stderr)
            return 2
        print(answer, end="")
    else:
        print(format_report(model, args.top), end="")

    if args.json:
        args.json.write_text(json.dumps(model, ensure_ascii=False), encoding="utf-8")
    if args.html:
        from .html import write_html
        write_html(model, args.html, args.lang)

    return 1 if any(item["level"] == "error" for item in model["insights"]) else 0
