"""Turn areas and symbol addresses into "how many bytes does each thing take".

A symbol's size is the distance to the next symbol in the same area (or to the
end of the area). Bytes before the first label are reported as "(no label)".
So the entries of an area always add up to the area's size: nothing is hidden.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .parse_map import Area, Symbol, parse_map
from .parse_rst import Listing, parse_listing, parse_rst

FLASH_AREAS = ("HOME", "GSINIT", "GSFINAL", "CONST", "INITIALIZER", "CODE")
RAM_AREAS = ("DATA", "INITIALIZED")
# SSEG only marks where the stack starts; it says nothing about stack depth.
IGNORED_AREAS = ("SSEG", "DABS", "CABS")

NO_LABEL = "(no label)"


@dataclass(frozen=True)
class Entry:
    name: str
    size: int
    area: str
    module: str | None
    address: int = 0


@dataclass
class Usage:
    flash: list[Entry] = field(default_factory=list)
    ram: list[Entry] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    listings: list[Listing] = field(default_factory=list)
    areas: list[Area] = field(default_factory=list)
    libraries: list[str] = field(default_factory=list)  # object files taken from libraries
    modules: list[str] = field(default_factory=list)  # modules of the files you linked
    public: set[str] = field(default_factory=set)  # names in the map, i.e. not static

    @property
    def flash_total(self) -> int:
        return sum(entry.size for entry in self.flash)

    @property
    def ram_total(self) -> int:
        return sum(entry.size for entry in self.ram)


def split_area(area: Area, symbols: Iterable[Symbol]) -> list[Entry]:
    """Divide one area between its symbols. The first symbol at an address wins."""
    if area.size == 0:
        return []

    by_address: dict[int, Symbol] = {}
    for symbol in symbols:
        if area.start <= symbol.address < area.end:
            by_address.setdefault(symbol.address, symbol)

    addresses = sorted(by_address)
    entries = []
    first = addresses[0] if addresses else area.end
    if first > area.start:
        entries.append(Entry(NO_LABEL, first - area.start, area.name, None, area.start))

    for address, next_address in zip(addresses, addresses[1:] + [area.end]):
        symbol = by_address[address]
        entries.append(
            Entry(symbol.name, next_address - address, area.name, symbol.module, address)
        )
    return entries


def clip_to_modules(entries: list[Entry], listings: list[Listing]) -> list[Entry]:
    """Stop a symbol at the end of its own module's bytes.

    The distance to the next symbol is too long for the last symbol of a module when
    the next bytes belong to a library routine whose labels are private and so are
    not in the map. Those bytes become "(no label)" instead of being charged to a
    variable or table that does not own them.
    """
    ends = {(l.module, name): high for l in listings if l.module
            for name, (low, high) in l.extents.items()}
    out: list[Entry] = []
    for entry in entries:
        end = ends.get((entry.module, entry.area))
        if end is not None and entry.address < end < entry.address + entry.size:
            out.append(Entry(entry.name, end - entry.address, entry.area, entry.module, entry.address))
            out.append(Entry(NO_LABEL, entry.address + entry.size - end, entry.area, None, end))
        else:
            out.append(entry)
    return out


def find_listing(object_path: str, map_dir: Path) -> Path | None:
    """Find the .rst that belongs to a linked .rel.

    The path in the map is relative to where the linker was run, which we do
    not know, so try the map's folder and its parents.
    """
    listing = Path(object_path).with_suffix(".rst")
    if listing.is_absolute():
        candidates = [listing]
    else:
        candidates = [folder / listing for folder in (map_dir, *map_dir.parents)]
    candidates.append(map_dir / listing.name)
    return next((path for path in candidates if path.is_file()), None)


def analyze(map_path: Path) -> Usage:
    linker_map = parse_map(map_path.read_text(errors="replace"))
    if not any(area.name == "CODE" for area in linker_map.areas):
        raise ValueError(f"{map_path} does not look like an SDCC STM8 map file")

    usage = Usage(areas=linker_map.areas, libraries=linker_map.libraries, modules=linker_map.modules,
                  public={symbol.name for symbol in linker_map.symbols})
    listed: list[Symbol] = []
    for object_path in linker_map.objects:
        listing = find_listing(object_path, map_path.resolve().parent)
        if listing is None:
            usage.warnings.append(
                f"no .rst found for {object_path}: its static functions are "
                "counted with the symbol before them"
            )
        else:
            text = listing.read_text(errors="replace")
            listed += parse_rst(text)
            usage.listings.append(parse_listing(text))

    # Listing symbols go first so their full names win over the map's cut ones.
    symbols = listed + linker_map.symbols

    for area in linker_map.areas:
        if area.name in FLASH_AREAS:
            usage.flash += clip_to_modules(split_area(area, symbols), usage.listings)
        elif area.name in RAM_AREAS:
            usage.ram += clip_to_modules(split_area(area, symbols), usage.listings)
        elif area.name not in IGNORED_AREAS and area.size:
            usage.warnings.append(f"area {area.name} ({area.size} bytes) not counted")

    return usage
