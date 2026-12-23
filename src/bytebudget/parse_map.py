"""Read the linker map (.map) that SDCC writes next to the .ihx file.

The map gives the size of every memory area, the address of every *public*
symbol, and the list of object files that were linked. It does not list
``static`` functions, and it cuts long names to 32 characters; both are
recovered from the .rst listings (see parse_rst.py).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# CODE      0000808E    000000E1 =    225. bytes (REL,CON)
_AREA = re.compile(
    r"^(?P<name>\S+)\s+(?P<start>[0-9A-F]{8})\s+(?P<size>[0-9A-F]{8})"
    r"\s+=\s+\d+\.\s+bytes"
)
#      000080C2  _scale      drv
_SYMBOL = re.compile(
    r"^\s+(?P<address>[0-9A-F]{8})\s+(?P<name>\S+)(?:\s+(?P<module>\S+))?\s*$"
)
# /usr/share/sdcc/lib/stm8/stm8.lib  [ _mullong.rel ]
_LIBRARY = re.compile(r"^\S.*\.lib\s+\[\s*(?P<name>\S+)\s*\]\s*$")
# main.rel      [ main ]
_OBJECT = re.compile(r"^(?P<path>\S.*?\.rel)(?:\s+\[\s*(?P<modules>.*?)\s*\])?\s*$")


@dataclass(frozen=True)
class Area:
    name: str
    start: int
    size: int

    @property
    def end(self) -> int:
        return self.start + self.size


@dataclass(frozen=True)
class Symbol:
    name: str
    address: int
    module: str | None = None


@dataclass
class LinkerMap:
    areas: list[Area] = field(default_factory=list)
    symbols: list[Symbol] = field(default_factory=list)
    objects: list[str] = field(default_factory=list)  # linked .rel paths
    libraries: list[str] = field(default_factory=list)  # object files taken from .lib files
    modules: list[str] = field(default_factory=list)  # modules of the files you linked


def parse_map(text: str) -> LinkerMap:
    result = LinkerMap()
    in_area = False  # symbols before the first area are linker constants
    in_files = False
    in_libraries = False

    for line in text.splitlines():
        if line.startswith("Files Linked"):
            in_files, in_libraries = True, False
        elif line.startswith("Libraries Linked"):
            in_files, in_libraries = False, True
        elif line.startswith("User Base Address"):
            in_files = in_libraries = False
        elif in_libraries:
            if match := _LIBRARY.match(line):
                result.libraries.append(match["name"])
        elif in_files:
            if match := _OBJECT.match(line):
                result.objects.append(match["path"])
                result.modules += (match["modules"] or "").replace(",", " ").split()
        elif match := _AREA.match(line):
            in_area = True
            area = Area(match["name"], int(match["start"], 16), int(match["size"], 16))
            if area not in result.areas:  # headers can repeat across pages
                result.areas.append(area)
        elif in_area and (match := _SYMBOL.match(line)):
            result.symbols.append(
                Symbol(match["name"], int(match["address"], 16), match["module"])
            )

    return result
