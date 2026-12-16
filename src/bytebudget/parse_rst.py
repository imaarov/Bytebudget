"""Read the relocated listings (.rst) to get every label with its final address.

This is where ``static`` functions and full-length names come from.
Only labels starting with ``_`` count: SDCC puts that prefix on every C
symbol, while its jump targets inside a function look like ``00102$``.
"""

from __future__ import annotations

import re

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
