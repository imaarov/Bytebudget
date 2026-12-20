"""Read the relocated listings (.rst) to get every label with its final address.

This is where ``static`` functions and full-length names come from.
Only labels starting with ``_`` count: SDCC puts that prefix on every C
symbol, while its jump targets inside a function look like ``00102$``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .parse_map import Symbol

#       008025                         66 _led_init:
_LABEL = re.compile(
    r"^\s+(?P<address>[0-9A-F]{6,8})\s+\d+\s+(?P<name>_[\w.$]*)::?\s*(?:;.*)?$"
)
#                                       5     .module drv
_MODULE = re.compile(r"^\s+\d+\s+\.module\s+(?P<name>\S+)")


def parse_rst(text: str) -> list[Symbol]:
    module = None
    symbols = []
    for line in text.splitlines():
        if match := _MODULE.match(line):
            module = match["name"]
        elif match := _LABEL.match(line):
            symbols.append(Symbol(match["name"], int(match["address"], 16), module))
    return symbols


# ---------------------------------------------------------------------------
# The same listing, read for what each instruction is and which C line made it.

#       0080B9 A4 03            [ 1]   61 	and	a, #0x03
_CODE_LINE = re.compile(
    r"^\s+(?P<address>[0-9A-F]{6,8})\s+(?P<raw>(?:[0-9A-F]{2} )+)\s*"
    r"\[\s*(?P<cycles>\d+)\]\s+\d+\s(?P<text>.*)$"
)
#                                      56 ;	drv.c: 5: static uint8_t helper(...)
_SOURCE = re.compile(r"^\s+\d+\s;\t(?P<file>[^:]+): (?P<line>\d+): ?(?P<text>.*)$")
#                                      58 ;	 function helper
_BANNER = re.compile(r"^\s+\d+\s;\t function (?P<name>\S+)\s*$")
#                                      55 	.area CODE
_AREA = re.compile(r"^\s+\d+\s\t\.area\s+(?P<name>\w+)")
#                                       3 ; Version 4.2.0 #13081 (Linux)
_VERSION = re.compile(r"^\s+\d+\s; Version (?P<text>.+?)\s*$")


@dataclass(frozen=True)
class Source:
    """One line of C, as SDCC quotes it in the listing."""

    file: str
    line: int
    text: str


@dataclass(frozen=True)
class Row:
    address: int
    raw: bytes
    text: str  # as the assembler read it, with symbol names
    cycles: int
    area: str
    source: int | None  # index into Listing.sources


@dataclass
class Listing:
    module: str | None = None
    compiler: str | None = None
    rows: list[Row] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)
    declared: dict[str, int] = field(default_factory=dict)  # "_name" -> index in sources


def parse_listing(text: str) -> Listing:
    listing = Listing()
    index: dict[Source, int] = {}
    area, current, announced = "", None, None
    for line in text.splitlines():
        if match := _MODULE.match(line):
            listing.module = match["name"]
        elif match := _VERSION.match(line):
            listing.compiler = "SDCC " + match["text"]
        elif match := _AREA.match(line):
            area = match["name"]
        elif match := _SOURCE.match(line):
            source = Source(match["file"], int(match["line"]), match["text"].rstrip())
            current = index.setdefault(source, len(index))
            if current == len(listing.sources):
                listing.sources.append(source)
            announced = current
        elif match := _BANNER.match(line):
            if announced is not None:
                listing.declared["_" + match["name"]] = announced
        elif match := _CODE_LINE.match(line):
            raw = bytes.fromhex(match["raw"])
            listing.rows.append(Row(int(match["address"], 16), raw, match["text"].strip(),
                                    int(match["cycles"]), area, current))
    return listing
