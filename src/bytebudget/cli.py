"""Command line: bytebudget build/fw.map --max-flash 8192 --max-ram 768

Exit status: 0 = within limits, 1 = over a limit, 2 = could not read input.
That lets a build script stop when the firmware grows too big.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .report import format_report
from .sizes import analyze


def _positive(text: str) -> int:
    value = int(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("must be greater than 0")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bytebudget",
        description="What each function and variable costs in an SDCC STM8 build.",
    )
    parser.add_argument("map", type=Path, help="the .map file next to your .ihx")
    parser.add_argument("--max-flash", type=_positive, help="flash limit in bytes")
    parser.add_argument("--max-ram", type=_positive, help="limit for variables in bytes")
    parser.add_argument("--top", type=_positive, help="show only the N biggest")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    try:
        usage = analyze(args.map)
    except (OSError, ValueError) as error:
        print(f"bytebudget: {error}", file=sys.stderr)
        return 2

    for warning in usage.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    print(format_report(usage, args.max_flash, args.max_ram, args.top))

    over = (args.max_flash and usage.flash_total > args.max_flash) or (
        args.max_ram and usage.ram_total > args.max_ram
    )
    return 1 if over else 0
