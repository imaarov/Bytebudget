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


#       008086 30 31 32 33 34 35 36   239 	.ascii "0123456789ABCDEF"
#       00001B                         22 	.ds 32
# The columns of SDCC's listing are fixed: address, up to 7 bytes, line number.
_DATA_BYTES = re.compile(r"(?:[0-9A-F]{2}\s)*[0-9A-F]{2}")
_DATA_REST = re.compile(r"\s*\d+\s(?P<text>.*)$")
_SPACE = re.compile(r"\.(?:ds|blkb)\s+(?P<size>\d+)")


def _data_row(line: str) -> tuple[int, int] | None:
    """(address, length) of a line that places bytes without an instruction in it."""
    if len(line) < 36 or line[:6].strip() or line[12] != " ":
        return None
    try:
        address = int(line[6:12], 16)
    except ValueError:
        return None
    raw, rest = line[13:34].strip(), _DATA_REST.match(line[34:])
    if not rest or "[" in raw:
        return None
    if raw:
        return (address, len(raw.split())) if _DATA_BYTES.fullmatch(raw) else None
    space = _SPACE.search(rest["text"])
    return (address, int(space["size"])) if space else None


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
    # area -> (first address, end address) of the bytes this module puts in it
    extents: dict[str, tuple[int, int]] = field(default_factory=dict)


def _extend(listing: Listing, area: str, start: int, length: int) -> None:
    if area and length:
        low, high = listing.extents.get(area, (start, start))
        listing.extents[area] = (min(low, start), max(high, start + length))


_CONTINUATION = re.compile(r"^ {13}(?P<raw>(?:[0-9A-F]{2} ?)+)\s*$")


def parse_listing(text: str) -> Listing:
    listing = Listing()
    index: dict[Source, int] = {}
    area, current, announced, last = "", None, None, None
    for line in text.splitlines():
        if (match := _CONTINUATION.match(line)) and last:
            more = len(match["raw"].split())  # a long .ascii goes on over several lines
            _extend(listing, last[0], last[1] + last[2], more)
            last = (last[0], last[1], last[2] + more)
            continue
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
            address = int(match["address"], 16)
            listing.rows.append(Row(address, raw, match["text"].strip(),
                                    int(match["cycles"]), area, current))
            _extend(listing, area, address, len(raw))
            last = (area, address, len(raw))
        elif data := _data_row(line):
            _extend(listing, area, *data)
            last = (area, data[0], data[1])
    return listing
