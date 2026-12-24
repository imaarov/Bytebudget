"""Everything bytebudget knows about one build, as plain data.

``build_model`` returns a dict that can be written as JSON. The terminal report and
the HTML report both read it, so they can never disagree. Nothing in it is a guess:
what the tool could not prove is marked (``status``, ``problems``).
"""

from __future__ import annotations

import re
import sys
from bisect import bisect_right
from pathlib import Path

from . import __version__
from .access import ADDRESS, READ, READ_WRITE, WRITE
from .chips import Chip
from .decode import Insn
from .image import Image
from .sizes import NO_LABEL, Entry, Usage, analyze
from .stack import INDIRECT, INTERRUPT_CONTEXT, Analyzer, StackReport, analyze_stack

SCHEMA = 1
CODE_AREAS = ("CODE", "HOME", "GSINIT", "GSFINAL")
SPECIAL_LOW, SPECIAL_HIGH = 0x4000, 0x8000  # EEPROM, option bytes, peripheral registers
MAX_DATA_DUMP = 4096
THRESHOLDS = {"flash_warn": 0.90, "stack_free_warn": 32, "big_frame": 64}
MODES = {READ: 1, WRITE: 2, READ_WRITE: 3, ADDRESS: 4}


# ---------------------------------------------------------------------------
def classify(entry: Entry, own: set[str] | None = None) -> tuple[str, str]:
    """(kind, origin): what the bytes are, and who put them there.

    ``own`` holds the modules of the object files you linked. The map also names the module
    of some library routines (printf, the 32-bit divide), so an entry is yours only when its
    module is in that list. Without the list the old rule applies: a module name means yours.
    """
    def mine() -> str:
        return "user" if (entry.module in own if own else entry.module) else "library"

    if entry.name == NO_LABEL:
        if entry.area in ("HOME", "GSINIT", "GSFINAL"):
            return "startup", "startup"
        return "unlabeled", "unknown"
    if entry.area in ("DATA", "INITIALIZED"):
        return "variable", mine()
    if entry.area == "CONST":
        return "const", mine()
    if entry.area == "INITIALIZER":
        return "initial_values", "user"
    if entry.area == "HOME":
        return ("vectors" if entry.name == "__interrupt_vect" else "startup"), "startup"
    if entry.area in ("GSINIT", "GSFINAL"):
        return "startup", "startup"
    return "function", mine()


def display_name(entry: Entry, kind: str, origin: str) -> str:
    """The name as written in C. SDCC puts one underscore in front of C names."""
    name = entry.name
    if kind == "initial_values" and name.startswith("__xinit_"):
        return name[len("__xinit_"):].lstrip("_") or name
    if kind in ("function", "variable", "const") and origin != "startup" and name.startswith("_") and len(name) > 1:
        return name[1:]
    return name


ESCAPES = {10: "\\n", 13: "\\r", 9: "\\t", 34: '\\"', 92: "\\\\"}


def string_literal(raw: bytes) -> str | None:
    """A string constant as C source, or None when the bytes are not one string."""
    if not raw or raw[-1] != 0 or 0 in raw[:-1]:
        return None
    out = []
    for byte in raw[:-1]:
        if byte in ESCAPES:
            out.append(ESCAPES[byte])
        elif 32 <= byte < 127:
            out.append(chr(byte))
        else:
            return None
    return "".join(out)


class Model:
    def __init__(self, usage: Usage, image: Image | None, chip: Chip | None,
                 flash_size: int | None, ram_size: int | None, files: dict[str, str],
                 with_asm: bool = True):
        self.usage, self.image, self.with_asm = usage, image, with_asm
        self.chip = chip
        self.flash_size = flash_size or (chip.flash if chip else None)
        self.ram_size = ram_size or (chip.ram if chip else None)
        self.files = files
        self.symbols: list[dict] = []
        self.entries: list[Entry] = []
        self.sources: list[dict] = []
        self._source_index: dict[tuple, int] = {}
        self.rows: dict[int, tuple] = {}  # address -> (Row, global source index)

    # ---- symbols ---------------------------------------------------------
    def build_symbols(self) -> None:
        usage = self.usage
        ordered = sorted(usage.flash + usage.ram, key=lambda e: (e.area in ("DATA", "INITIALIZED"), e.address))
        names = {}
        for entry in ordered:
            kind, origin = classify(entry, set(usage.modules))
            symbol = {
                "id": len(self.symbols), "name": display_name(entry, kind, origin),
                "label": entry.name, "addr": entry.address, "size": entry.size,
                "region": "ram" if entry.area in ("DATA", "INITIALIZED") else "flash",
                "area": entry.area, "module": entry.module, "kind": kind, "origin": origin,
                "static": kind in ("function", "variable", "const") and origin == "user"
                and entry.name not in usage.public,
            }
            self.symbols.append(symbol)
            self.entries.append(entry)
            names[entry.name] = symbol["id"]
        self.by_label = names
        self._name_locals()
        for symbol in self.symbols:  # an initial value belongs to its variable
            if symbol["kind"] == "initial_values":
                target = self.by_label.get("_" + symbol["name"])
                symbol["of"] = target
                if target is not None:
                    self.symbols[target]["init_flash"] = symbol["size"]
        self.starts = [(e.address, i) for i, e in enumerate(self.entries) if e.size]
        self.flash_index = sorted((e.address, e.size, i) for i, e in enumerate(self.entries)
                                  if self.symbols[i]["region"] == "flash" and e.size)
        self.ram_index = sorted((e.address, e.size, i) for i, e in enumerate(self.entries)
                                if self.symbols[i]["region"] == "ram" and e.size)

    def _name_locals(self) -> None:
        """SDCC names a function's static variable ``_func_var_65536_19``. Show ``var``
        and remember the function it belongs to."""
        functions = sorted((s["name"] for s in self.symbols
                            if s["kind"] == "function" and s["origin"] == "user"),
                           key=len, reverse=True)
        for symbol in self.symbols:
            if symbol["kind"] not in ("variable", "const") or symbol["origin"] != "user":
                continue
            match = re.fullmatch(r"(.+)_\d+_\d+", symbol["name"])
            if not match:
                continue
            for function in functions:
                rest = match.group(1)
                if rest.startswith(function + "_") and len(rest) > len(function) + 1:
                    symbol["scope"] = function
                    symbol["name"] = rest[len(function) + 1:]
                    break

    def symbol_at(self, address: int) -> int | None:
        for index in (self.flash_index, self.ram_index):
            at = bisect_right(index, (address, float("inf"), 0)) - 1
            if at >= 0 and index[at][0] <= address < index[at][0] + index[at][1]:
                return index[at][2]
        return None

    def name_at(self, address: int) -> str | None:
        """A name for an address, for the disassembly. None means: show it as a number."""
        if SPECIAL_LOW <= address < SPECIAL_HIGH:
            return None
        found = self.symbol_at(address)
        if found is None:
            return None
        symbol = self.symbols[found]
        if symbol["kind"] in ("unlabeled",):
            return None
        offset = address - symbol["addr"]
        return symbol["name"] if offset == 0 else f"{symbol['name']}+{offset}"

    # ---- source lines ----------------------------------------------------
    def build_sources(self) -> None:
        for listing in self.usage.listings:
            local = {}
            for i, source in enumerate(listing.sources):
                key = (source.file, source.line, source.text)
                if key not in self._source_index:
                    self._source_index[key] = len(self.sources)
                    self.sources.append({"file": source.file, "line": source.line,
                                         "text": source.text})
                local[i] = self._source_index[key]
            for row in listing.rows:
                self.rows[row.address] = (row, local.get(row.source))
            for label, i in listing.declared.items():
                at = self.by_label.get(label)
                if at is not None:
                    self.symbols[at]["decl"] = local[i]

    # ---- code analysis ---------------------------------------------------
    def analyze_code(self) -> tuple[StackReport, Analyzer] | None:
        """Decode the image, follow every call, find the worst-case stack."""
        if self.image is None:
            return None
        sys.setrecursionlimit(max(sys.getrecursionlimit(), 10000))
        flash = [e for e in self.entries if e.area not in ("DATA", "INITIALIZED")]
        kept: list[Analyzer] = []
        report = analyze_stack(self.image, flash, kept)
        return None if report.reset is None else (report, kept[0])

    def code_symbols(self):
        return [(i, e) for i, e in enumerate(self.entries)
                if e.area == "CODE" and e.name != NO_LABEL and e.size]

    def link_code(self, report: StackReport, analyzer: Analyzer) -> None:
        """Calls, reachability, stack per function, and who touches which variable."""
        covered = [a for entry in analyzer.reachable for a in analyzer.units[entry].body]
        reached = set()
        for address in covered:
            found = self.symbol_at(address)
            if found is not None:
                reached.add(found)
        blind = any(p.code == "indirect_call" for r in ([report.main] if report.main else [])
                    + [i.result for i in report.interrupts] for _, p in r.problems)
        for i, _ in self.code_symbols():  # decode the rest too, so it can be shown
            analyzer.unit(self.entries[i].address)
        self.bodies: dict[int, Insn] = {}
        owner_of_unit = {}
        for entry, unit in analyzer.units.items():
            self.bodies.update(unit.body)
            owner_of_unit[entry] = self.symbol_at(entry)

        for symbol, entry in zip(self.symbols, self.entries):
            if symbol["kind"] != "function":
                continue
            symbol["reachable"] = symbol["id"] in reached
            if not symbol["reachable"] and blind:
                symbol["reachable"] = None  # a call with no known target could be to it
            symbol["calls"], symbol["via_pointer"] = set(), False
            symbol["touches"] = {}
            symbol["io"] = set()
        for entry, unit in analyzer.units.items():
            at = owner_of_unit[entry]
            if at is None or self.symbols[at]["kind"] != "function":
                continue
            mine = self.symbols[at]
            for call in unit.calls:
                if call.target is None:
                    mine["via_pointer"] = True
                else:
                    target = self.symbol_at(call.target)
                    if target is not None and target != at or call.target == entry:
                        mine["calls"].add(target)
            for address, how in unit.refs:
                self._touch(mine, address, how)
            if any(insn.mnemonic == "iret" for insn in unit.body.values()):
                mine["iret"] = True
        for symbol in self.symbols:
            if symbol["kind"] != "function":
                continue
            symbol["calls"] = sorted(symbol["calls"])
            symbol["io"] = sorted(symbol["io"])
            symbol["touches"] = [[k, v] for k, v in sorted(symbol["touches"].items())]
        callers: dict[int, set[int]] = {}
        for symbol in self.symbols:
            for target in symbol.get("calls", []):
                callers.setdefault(target, set()).add(symbol["id"])
        for symbol in self.symbols:
            if symbol["kind"] == "function":
                symbol["called_by"] = sorted(callers.get(symbol["id"], ()))
                symbol["address_taken"] = self.entries[symbol["id"]].address in set(
                    report.pointer_targets)
                result = analyzer.results.get(symbol["addr"]) or analyzer.need(symbol["addr"])
                unit = analyzer.units[symbol["addr"]]
                symbol["stack"] = {"own": unit.peak, "need": result.need,
                                   "status": result.status}
        # isr marks
        for slot, target in analyzer.vectors():
            at = self.symbol_at(target)
            if at is not None and slot != 0:
                self.symbols[at]["interrupt"] = {"slot": slot, "irq": slot - 2,
                                                 "kind": {1: "trap", 2: "tli"}.get(slot, "irq")}
        self._link_chains()

    def _link_chains(self) -> None:
        """Why each function is in the image, as far as the map and the code prove it.

        ``via`` is one of
          root     it is main or an interrupt handler: the hardware or the startup code starts it
          calls    a chain of direct calls from a root (the shortest; ids, root first)
          pointer  no chain of direct calls, but its address is used as a value
          module   a library function the linker took along because it sits in the same object
                   module as a function that is in use (the linker links whole modules)
        and absent when nothing is known to pull it in.
        """
        funcs = {s["id"]: s for s in self.symbols if s["kind"] == "function"}
        roots = [s for s in funcs.values() if s["name"] == "main" and s["origin"] == "user"]
        roots += sorted((s for s in funcs.values() if s.get("interrupt")),
                        key=lambda s: s["interrupt"]["slot"])
        parent: dict[int, int | None] = {}
        queue: list[int] = []
        for root in roots:
            if root["id"] not in parent:
                parent[root["id"]] = None
                queue.append(root["id"])
        for node in queue:                       # grows while it is walked: a breadth-first search
            for target in funcs[node]["calls"]:
                if target in funcs and target not in parent:
                    parent[target] = node
                    queue.append(target)

        def chain(of: int) -> list[int]:
            out = [of]
            while parent[out[-1]] is not None:
                out.append(parent[out[-1]])
            return out[::-1]

        chains = {i: chain(i) for i in parent}
        for symbol in funcs.values():
            i = symbol["id"]
            if i in parent:
                symbol["via"] = ({"how": "root", "kind": "main" if symbol["name"] == "main" else "interrupt"}
                                 if parent[i] is None else {"how": "calls", "chain": chains[i]})
            elif symbol.get("address_taken"):
                symbol["via"] = {"how": "pointer"}
            elif symbol["origin"] == "library" and symbol.get("module"):
                mates = [m for m in funcs.values() if m["module"] == symbol["module"]
                         and m["origin"] == "library" and m["id"] in parent]
                if mates:
                    mate = min(mates, key=lambda m: (len(chains[m["id"]]), m["id"]))
                    symbol["via"] = {"how": "module", "module": symbol["module"], "with": mate["id"]}

    def _touch(self, symbol: dict, address: int, how: str) -> None:
        if SPECIAL_LOW <= address < SPECIAL_HIGH:
            symbol["io"].add(address)
            return
        found = self.symbol_at(address)
        if found is None or self.symbols[found]["kind"] not in ("variable", "const"):
            return
        symbol["touches"][found] = symbol["touches"].get(found, 0) | MODES[how]

    # ---- disassembly -----------------------------------------------------
    def disassemble(self, analyzer: Analyzer) -> None:
        tables = {}
        for unit in analyzer.units.values():
            for _, table, count in unit.tables:
                tables[table] = count
        for symbol, entry in zip(self.symbols, self.entries):
            if symbol["region"] != "flash" or not entry.size:
                continue
            start, end = entry.address, entry.address + entry.size
            if symbol["kind"] in ("const", "initial_values"):
                if self.image:
                    data = [self.image.read(a) for a in range(start, min(end, start + MAX_DATA_DUMP))]
                    raw = bytes(b or 0 for b in data)
                    symbol["data"] = raw.hex()
                    literal = string_literal(raw) if entry.name.startswith("___str_") else None
                    if literal is not None:
                        symbol["text"] = literal
                continue
            if not self.with_asm or self.image is None:
                continue
            symbol["asm"] = self._rows(start, end, tables)
            symbol["lines"] = self._lines(symbol["asm"])

    def _rows(self, start: int, end: int, tables: dict[int, int]) -> list[list]:
        read = self.image.read
        rows, address, cursor = [], start, start
        starts = sorted(a for a in self.bodies if start <= a < end)
        pending = iter(starts)
        nxt = next(pending, None)
        while address < end:
            if nxt is not None and nxt == address:
                insn = self.bodies[address]
                listed = self.rows.get(address)
                rows.append([address, bytes(insn.raw).hex(), insn.text(self.name_at), listed[0].cycles if listed else None,
                             listed[1] if listed else None,
                             "o" if address < cursor else ""])
                cursor = max(cursor, insn.next)
                address = insn.next
                nxt = next(pending, None)
                while nxt is not None and nxt < address:  # entered in the middle of an instruction
                    insn = self.bodies[nxt]
                    rows.append([nxt, bytes(insn.raw).hex(), insn.text(self.name_at), None, None, "o"])
                    nxt = next(pending, None)
                continue
            if address in tables:  # SDCC's switch table: 16-bit case addresses
                count = tables[address]
                for k in range(count):
                    word = self.image.word(address + 2 * k)
                    rows.append([address + 2 * k, f"{word >> 8:02x}{word & 0xFF:02x}",
                                 f".dw {self.name_at(word) or hex(word)}", None, None, "t"])
                address += 2 * count
                continue
            stop = min(nxt if nxt is not None else end, end, address + 8)
            data = [read(a) or 0 for a in range(address, stop)]
            rows.append([address, bytes(data).hex(), ".db " + ", ".join(f"0x{b:02x}" for b in data),
                         None, None, "d"])
            address = stop
        return rows

    @staticmethod
    def _lines(rows: list[list]) -> list[list]:
        """C line -> [source index, bytes, listed cycles], in the order they first appear."""
        order: dict[int, list] = {}
        for _, hexbytes, _, cycles, source, flag in rows:
            if source is None or flag:
                continue
            item = order.setdefault(source, [source, 0, 0])
            item[1] += len(hexbytes) // 2
            item[2] += cycles or 0
        return list(order.values())

    # ---- stack -----------------------------------------------------------
    def pretty(self, label: str) -> str:
        at = self.by_label.get(label)
        return self.symbols[at]["name"] if at is not None else label

    def layers(self, report: StackReport, entry: int) -> list[dict]:
        out = []
        for unit, site in report.chain(entry):
            frame, ret = (site.depth, site.size) if site else (unit.peak, 0)
            out.append({"fn": self.symbol_at(unit.entry), "name": self.pretty(unit.name),
                        "frame": frame, "ret": ret, "ret_kind": site.kind if site else None})
        return out

    def stack_section(self, report: StackReport, analyzer: Analyzer) -> dict:
        variables_end = max((a.end for a in self.usage.areas
                             if a.name in ("DATA", "INITIALIZED") and a.size), default=0)
        room = self.ram_size - variables_end if self.ram_size else None
        problems, seen = [], set()
        results = [report.main] + [i.result for i in report.interrupts if i.kind != "trap"]
        for result in results:
            for unit_name, problem in result.problems:
                key = (unit_name, problem.code, problem.address)
                if key not in seen:
                    seen.add(key)
                    problems.append({"unit": self.pretty(unit_name), "code": problem.code,
                                     "address": problem.address, "detail": problem.detail,
                                     "effect": "lower"})
        # What only widens the figure into an upper bound.
        for entry in sorted(analyzer.reachable):
            unit = report.units[entry]
            for call in unit.calls:
                if call.kind in INDIRECT:
                    problems.append({"unit": self.pretty(unit.name), "code": "function_pointer",
                                     "address": call.address,
                                     "detail": str(len(report.pointer_targets)), "effect": "upper"})
        if report.nesting == "possible":
            problems.append({"unit": "", "code": "nesting", "address": None,
                             "detail": "", "effect": "upper"})
        interrupts = [{
            "slot": i.slot, "irq": i.irq, "kind": i.kind, "name": self.pretty(i.name),
            "fn": self.symbol_at(i.entry), "need": i.result.need, "total": i.total,
            "status": i.result.status} for i in report.interrupts]
        towers = [{"kind": "main", "name": "main", "total": report.main.need,
                   "layers": self.layers(report, report.reset)}]
        wanted = [i for i in report.interrupts if i.kind != "trap"]
        if report.nesting == "none":
            normal = [i for i in wanted if i.kind == "irq"]
            wanted = ([max(normal, key=lambda i: i.total)] if normal else []) + \
                     [i for i in wanted if i.kind == "tli"]
        for i in wanted:
            towers.append({"kind": i.kind, "name": self.pretty(i.name), "irq": i.irq,
                           "total": i.total, "context": INTERRUPT_CONTEXT,
                           "layers": self.layers(report, i.entry)})
        free = room - report.total if room is not None else None
        return {
            "status": report.status, "total": report.total, "nesting": report.nesting,
            "nesting_reasons": [{"code": p.code, "name": self.pretty(p.detail)}
                                for p in report.nesting_reasons],
            "breakdown": report.breakdown, "variables_end": variables_end, "room": room,
            "free": free, "interrupts": interrupts, "problems": problems, "towers": towers,
            "context": INTERRUPT_CONTEXT, "reset": self.symbol_at(report.reset),
            "pointer_targets": [{"address": t, "name": self.pretty(analyzer.name_of(t)),
                                 "fn": self.symbol_at(t)} for t in report.pointer_targets],
        }

    # ---- findings --------------------------------------------------------
    def insights(self, totals: dict, stack: dict | None) -> list[dict]:
        out: list[dict] = []

        def add(code: str, level: str, symbols=(), **params) -> None:
            out.append({"code": code, "level": level, "symbols": list(symbols), "params": params})

        funcs = [s for s in self.symbols if s["kind"] == "function"]
        flash_used, flash_limit = totals["flash"], self.flash_size
        if flash_limit:
            share = flash_used / flash_limit
            add("flash_budget", "error" if flash_used > flash_limit
                else "warn" if share >= THRESHOLDS["flash_warn"] else "ok",
                used=flash_used, limit=flash_limit, free=flash_limit - flash_used,
                over=max(0, flash_used - flash_limit), percent=round(100 * share, 1))
        if self.ram_size:
            end = totals["variables_end"]
            add("ram_budget", "error" if end > self.ram_size else "ok",
                used=end, limit=self.ram_size, variables=totals["ram"], percent=round(100 * end / self.ram_size, 1))
        if stack:
            if stack["room"] is not None:
                free = stack["free"]
                add("stack_budget",
                    "error" if free < 0 else "warn" if free < THRESHOLDS["stack_free_warn"] else "ok",
                    need=stack["total"], room=stack["room"], free=free, status=stack["status"])
            if stack["status"] != "exact":
                reasons: dict[str, int] = {}
                for problem in stack["problems"]:
                    reasons[problem["code"]] = reasons.get(problem["code"], 0) + 1
                add("stack_unproven", "warn", status=stack["status"], reasons=reasons)
            if stack["nesting"] == "possible":
                add("stack_nesting", "info", reasons=stack["nesting_reasons"])
            unwired = [s for s in funcs if s.get("iret") and "interrupt" not in s]
            if unwired:
                add("isr_unwired", "warn", [s["id"] for s in unwired], count=len(unwired))
            dead = [s for s in funcs if s.get("reachable") is False and s["origin"] == "user" and s not in unwired]
            if dead:
                size = sum(s["size"] for s in dead)
                big = flash_limit and size >= 0.05 * flash_limit
                add("unreferenced", "warn" if big else "info",
                    [s["id"] for s in sorted(dead, key=lambda s: -s["size"])[:8]],
                    bytes=size, count=len(dead))
            frames = sorted((s for s in funcs if s.get("stack", {}).get("own", 0) >= THRESHOLDS["big_frame"]
                             and s.get("reachable")), key=lambda s: -s["stack"]["own"])
            if frames:
                add("big_frames", "warn" if frames[0]["stack"]["own"] >= 128 else "info",
                    [s["id"] for s in frames[:4]], bytes=frames[0]["stack"]["own"])
        biggest = sorted(funcs, key=lambda s: -s["size"])[:3]
        if biggest and totals["flash"]:
            add("biggest", "info", [s["id"] for s in biggest],
                percent=round(100 * biggest[0]["size"] / totals["flash"], 1), bytes=biggest[0]["size"])
        library = [s for s in funcs if s["origin"] == "library"]
        if library:
            size = sum(s["size"] for s in library)
            add("runtime_library", "info", [s["id"] for s in sorted(library, key=lambda s: -s["size"])[:4]],
                bytes=size, percent=round(100 * size / totals["flash"], 1))
        printf_names = {"__print_format", "_printf", "_sprintf", "_vprintf", "_vsprintf", "_printf_small"}
        formatters = [s for s in library if s["label"] in printf_names or s["label"] == "_putchar"]
        if any(s["label"] == "__print_format" for s in formatters):
            add("printf_family", "info", [s["id"] for s in formatters],
                bytes=sum(s["size"] for s in formatters))
        floats = [s for s in library if s["label"].startswith("___fs")]
        if floats:
            add("float_library", "info", [s["id"] for s in floats], bytes=sum(s["size"] for s in floats))
        initial = [s for s in self.symbols if s["kind"] == "initial_values"]
        if initial:
            add("initial_values", "info", [s["of"] for s in initial if s.get("of") is not None],
                bytes=sum(s["size"] for s in initial), count=len(initial))
        vectors = next((s for s in self.symbols if s["kind"] == "vectors"), None)
        if vectors and stack:
            slots = vectors["size"] // 4
            used = len([i for i in stack["interrupts"]]) + 1
            add("vector_table", "info", [vectors["id"]], bytes=vectors["size"], slots=slots, used=used)
        order = {"error": 0, "warn": 1, "info": 2, "ok": 3}
        return sorted(out, key=lambda item: order[item["level"]])


# ---------------------------------------------------------------------------
def build_model(map_path: Path, ihx_path: Path | None = None, chip: Chip | None = None,
                flash_size: int | None = None, ram_size: int | None = None,
                with_asm: bool = True) -> dict:
    usage = analyze(map_path)
    warnings = list(usage.warnings)
    ihx = ihx_path or map_path.with_suffix(".ihx")
    image = None
    try:
        image = Image.from_file(ihx)
    except OSError:
        warnings.append(f"no {ihx.name} next to the map: the stack and the disassembly are unavailable")
    except ValueError as error:
        warnings.append(f"{ihx.name} could not be read ({error}): the stack and the disassembly are unavailable")

    model = Model(usage, image, chip, flash_size, ram_size,
                  {"map": map_path.name, "ihx": ihx.name if image else None}, with_asm)
    model.build_symbols()
    model.build_sources()

    analysis = model.analyze_code()
    stack = None
    if analysis:
        report, analyzer = analysis
        model.link_code(report, analyzer)
        model.disassemble(analyzer)
        stack = model.stack_section(report, analyzer)
    elif image is not None:
        warnings.append("no reset vector found at 0x8000: the stack and reachability are unavailable")
    if image is not None and not analysis:
        pass

    totals = {
        "flash": usage.flash_total, "ram": usage.ram_total,
        "variables_end": stack["variables_end"] if stack else max(
            (a.end for a in usage.areas if a.name in ("DATA", "INITIALIZED") and a.size), default=0),
    }
    by_kind: dict[str, int] = {}
    for symbol in model.symbols:
        if symbol["region"] == "flash":
            by_kind[symbol["kind"]] = by_kind.get(symbol["kind"], 0) + symbol["size"]
    totals["flash_by_kind"] = by_kind
    files: dict[str, int] = {}
    for address, (row, source) in model.rows.items():
        if row.area == "CODE" and source is not None:
            name = model.sources[source]["file"]
            files[name] = files.get(name, 0) + len(row.raw)

    flash_areas = [a for a in usage.areas if a.size and a.name in
                   ("HOME", "GSINIT", "GSFINAL", "CONST", "INITIALIZER", "CODE")]
    ram_areas = [a for a in usage.areas if a.size and a.name in ("DATA", "INITIALIZED")]
    return {
        "schema": SCHEMA,
        "tool": {"name": "bytebudget", "version": __version__},
        "build": {**model.files, "compiler": next((l.compiler for l in usage.listings if l.compiler), None),
                  "modules": [l.module for l in usage.listings if l.module],
                  "libraries": usage.libraries},
        "chip": {"name": chip.name if chip else None, "flash": model.flash_size,
                 "ram": model.ram_size, "source": chip.source if chip else None},
        "memory": {
            "flash": {"start": min((a.start for a in flash_areas), default=0x8000),
                      "regions": [{"area": a.name, "start": a.start, "size": a.size} for a in flash_areas]},
            "ram": {"start": 0, "regions": [{"area": a.name, "start": a.start, "size": a.size}
                                           for a in ram_areas]},
        },
        "totals": totals,
        "symbols": model.symbols,
        "sources": model.sources,
        "files": [{"file": name, "bytes": size} for name, size in sorted(files.items(), key=lambda x: -x[1])],
        "stack": stack,
        "insights": model.insights(totals, stack),
        "warnings": warnings,
    }
