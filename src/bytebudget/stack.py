"""Worst-case stack depth, found by reading the machine code in the .ihx.

Nothing is guessed. Every instruction that moves the stack pointer is followed
along every path; calls add their callee's depth; a call or jump whose target
cannot be proved is reported with the reason, and the number then only counts
as a lower bound.

Facts taken from ST's documents (RM0016 and PM0044):
  * a call pushes 2 bytes (``call``, ``callr``) or 3 bytes (``callf``);
  * an interrupt, and the ``trap`` instruction, push 9 bytes: CC, A, X, Y and
    the 3-byte PC;
  * after reset every interrupt has software priority level 3, so a running
    interrupt handler can only be interrupted by TLI, TRAP or RESET;
  * nesting needs ITC_SPR1..8 (0x7F70..0x7F77) to be changed, or ``rim``
    to be executed inside a handler.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field

from .access import INDEXED, READ_WRITE, WRITE, accesses
from .decode import Insn, decode
from .image import Image
from .sizes import Entry

INTERRUPT_CONTEXT = 9
RETURN_SIZE = {"call": 2, "callr": 2, "callf": 3, "tail": 0, "indirect": 2,
               "indirectf": 3, "trap": INTERRUPT_CONTEXT}
INDIRECT = ("indirect", "indirectf")
ITC_SPR = range(0x7F70, 0x7F78)
VECTOR_BASE, VECTOR_SLOTS = 0x8000, 32
RESET_SLOT, TRAP_SLOT, TLI_SLOT = 0, 1, 2
STATUS_RANK = {"exact": 0, "bounded": 1, "partial": 2}


@dataclass(frozen=True)
class Problem:
    """Something the analysis could not prove. ``code`` is a stable id."""

    code: str
    address: int
    detail: str = ""


@dataclass(frozen=True)
class CallSite:
    address: int
    kind: str  # call | callf | callr | tail | indirect | indirectf | trap
    depth: int  # bytes this function has pushed when the call happens
    target: int | None

    @property
    def size(self) -> int:
        return RETURN_SIZE[self.kind]


@dataclass
class Unit:
    """One routine: the code reachable from an entry without calls."""

    entry: int
    name: str
    peak: int = 0  # deepest the function itself goes, callees not included
    calls: list[CallSite] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)
    nets: set[int] = field(default_factory=set)  # SP change seen at each return
    ret_kind: str | None = None
    immediates: set[int] = field(default_factory=set)  # #16 operands, for pointers
    rim: bool = False
    itc_write: bool = False
    tables: list[tuple[int, int, int]] = field(default_factory=list)  # jp, table, n
    body: dict[int, Insn] = field(default_factory=dict)  # every instruction found
    refs: set[tuple[int, str]] = field(default_factory=set)  # (address, r|w|rw|a)

    @property
    def insns(self) -> int:
        return len(self.body)

    @property
    def net(self) -> int:
        """Net stack change when the routine returns (0, or minus its arguments)."""
        return max(self.nets) if self.nets else 0


@dataclass
class Result:
    need: int
    status: str  # exact | bounded | partial
    problems: list[tuple[str, Problem]] = field(default_factory=list)  # (unit, why)
    step: tuple[CallSite, int | None] | None = None  # the call that sets the maximum


@dataclass
class Interrupt:
    slot: int
    entry: int
    name: str
    result: Result

    @property
    def irq(self) -> int:
        return self.slot - 2

    @property
    def kind(self) -> str:
        return {TRAP_SLOT: "trap", TLI_SLOT: "tli"}.get(self.slot, "irq")

    @property
    def total(self) -> int:
        return INTERRUPT_CONTEXT + self.result.need


@dataclass
class StackReport:
    reset: int | None
    main: Result | None
    interrupts: list[Interrupt]
    total: int
    status: str
    nesting: str  # none | possible
    nesting_reasons: list[Problem]
    breakdown: dict[str, int]
    units: dict[int, Unit]
    results: dict[int, Result]
    pointer_targets: list[int]

    def chain(self, entry: int) -> list[tuple[Unit, CallSite | None]]:
        """The call chain that sets the maximum, from ``entry`` down."""
        out, seen = [], set()
        while entry is not None and entry not in seen:
            seen.add(entry)
            unit, step = self.units[entry], self.results[entry].step
            out.append((unit, step[0] if step else None))
            entry = step[1] if step else None
        return out


class Analyzer:
    def __init__(self, image: Image, flash: list[Entry]):
        self.image = image
        self.entries = sorted((e for e in flash if e.size), key=lambda e: e.address)
        self.starts = [e.address for e in self.entries]
        self.func_starts = {e.address for e in self.entries if e.area == "CODE"}
        self.units: dict[int, Unit] = {}
        self.results: dict[int, Result] = {}
        self._active: list[int] = []
        self._pointers: set[int] = set()
        self._rejected: set[int] = set()
        self.entry_points: set[int] = set()  # addresses known to start a routine
        self.trap_target: int | None = None
        for slot, target in self.vectors():
            if slot == TRAP_SLOT:
                self.trap_target = target

    # ---- symbols -----------------------------------------------------------
    def owner(self, address: int) -> Entry | None:
        i = bisect_right(self.starts, address) - 1
        if i >= 0:
            entry = self.entries[i]
            if address < entry.address + entry.size:
                return entry
        return None

    def is_code(self, address: int) -> bool:
        owner = self.owner(address)
        return owner is not None and owner.area == "CODE"

    def name_of(self, address: int) -> str:
        """The symbol's name; a private library routine has none, so it gets its address."""
        owner = self.owner(address)
        if owner is not None and not owner.name.startswith("("):
            if owner.address == address:
                return owner.name
            if address not in self.entry_points:
                return f"{owner.name}+0x{address - owner.address:x}"
        return f"sub_{address:04x}"

    # ---- one routine -------------------------------------------------------
    def unit(self, entry: int) -> Unit:
        if entry not in self.units:
            self.units[entry] = self._analyze(entry)
        return self.units[entry]

    def _analyze(self, entry: int) -> Unit:
        unit = Unit(entry, self.name_of(entry))
        self._active.append(entry)
        owner = self.owner(entry)
        low, high = (owner.address, owner.address + owner.size) if owner else (entry, entry + 1)
        read = self.image.read
        depth_at: dict[int, int] = {}
        by_end: dict[int, Insn] = {}
        work = [(entry, 0)]

        def problem(code: str, address: int, detail: str = "") -> None:
            item = Problem(code, address, detail)
            if item not in unit.problems:
                unit.problems.append(item)

        def go(target: int, depth: int, site: int) -> None:
            """A jump: inside this routine it is a branch, outside a tail call."""
            if low <= target < high:
                work.append((target, depth))
                return
            # With bytes still pushed this is a jump into code shared with another
            # routine. The callee's depths are relative to its entry, so they add up.
            callee = self._callee(unit, target, site)
            unit.calls.append(CallSite(site, "tail", depth, target))
            if callee is not None:
                unit.nets.add(depth + callee.net)
                self._note_return(unit, callee.ret_kind, site)

        addresses: dict[int, int] = {}  # three pushed bytes that spell a code address

        def retf_call(address: int, depth: int, pushes: list[tuple[int, int, int]]) -> bool:
            """SDCC's far call through a pointer in the large model.

            It pushes the 3-byte address to come back to, then the 3-byte address of
            the function, and executes retf, which "returns" into the function.
            """
            if len(pushes) < 3:
                return False
            (d0, low_byte, _), (d1, mid_byte, _), (d2, high_byte, last) = pushes[-3:]
            back = high_byte << 16 | mid_byte << 8 | low_byte
            if not (d1 == d0 + 1 and d2 == d0 + 2 and depth == d0 + 6 and low <= back < high):
                return False
            addresses.pop(last, None)  # a place to come back to, not a function pointer
            unit.calls.append(CallSite(address, "indirectf", d0, None))
            work.append((back, d0))
            return True

        while work:
            address, depth = work.pop()
            pushes: list[tuple[int, int, int]] = []  # recent "push #imm8": depth, value, where
            while True:
                if address in depth_at:
                    if depth_at[address] != depth:
                        problem("inconsistent_depth", address,
                                f"{depth_at[address]} and {depth} bytes")
                    break
                depth_at[address] = depth
                insn = decode(read, address)
                if insn is None:
                    problem("undecodable", address)
                    break
                by_end[insn.next] = insn
                unit.body[address] = insn
                unit.peak = max(unit.peak, depth)
                self._scan(unit, insn)
                m, ops = insn.mnemonic, insn.operands
                first = ops[0][0] if ops else ""
                after = depth

                if m in ("ret", "retf", "iret"):
                    if m == "retf" and depth > 0 and retf_call(address, depth, pushes):
                        break
                    if depth > 0:
                        problem("return_with_frame", address, f"{depth} bytes still pushed")
                    unit.nets.add(depth)
                    self._note_return(unit, m, address)
                    break
                if m == "push":
                    after = depth + 1
                    if ops[0][0] == "#8":
                        pushes.append((depth, ops[0][1], address))
                        if len(pushes) >= 3 and [x[0] for x in pushes[-3:]] == [depth - 2, depth - 1, depth]:
                            (_, lo_b, _), (_, mid_b, _), (_, hi_b, _) = pushes[-3:]
                            value = hi_b << 16 | mid_b << 8 | lo_b
                            if self.is_code(value):
                                addresses[address] = value
                elif m == "pushw":
                    after = depth + 2
                elif m == "pop":
                    after = depth - 1
                elif m == "popw":
                    after = depth - 2
                elif first == "SP" and m == "sub":
                    after = depth + ops[1][1]
                elif first == "SP" and m == "addw":
                    after = depth - ops[1][1]
                elif first == "SP" and m == "ldw":
                    problem("sp_load", address)

                if m == "trap":
                    after = self._trap(unit, insn, depth, problem)
                elif m in ("call", "callf", "callr"):
                    after = self._call(unit, insn, depth, problem)
                elif m in ("jp", "jpf", "jra"):
                    kind, value = ops[-1]
                    if kind in ("long", "ext", "rel"):
                        go(value, depth, address)
                    else:
                        self._indirect_jump(unit, insn, depth, by_end, depth_at,
                                            (low, high), work, problem)
                    break
                elif (m.startswith("jr") and m != "jrf") or m in ("btjt", "btjf"):
                    # jrf never jumps: SDCC uses it to skip one byte (21 4f = jrf / clr a)
                    go(ops[-1][1], depth, address)

                unit.peak = max(unit.peak, after)
                depth, address = after, insn.next
        unit.immediates |= set(addresses.values())
        unit.immediates |= self._pushed_addresses(unit)
        self._active.pop()
        if self.owner(entry) is None and not unit.insns:
            unit.problems.append(Problem("undecodable", entry))
        return unit

    def _pushed_addresses(self, unit: Unit) -> set[int]:
        """A function pointer argument pushed as two bytes: ``push low, push high, call``.

        SDCC 4.0 passes printf's output routine this way, so no 16-bit constant
        ever appears. To keep two unrelated bytes from passing as a pointer, the
        address must begin a function: a linker symbol, or the byte after a ret.
        """
        found = set()
        for low in unit.body.values():
            high = unit.body.get(low.next)
            after = high and unit.body.get(high.next)
            if not (after and low.mnemonic == high.mnemonic == "push"
                    and after.mnemonic in ("call", "callf", "callr")
                    and low.value("#8") is not None and high.value("#8") is not None):
                continue
            word = high.value("#8") << 8 | low.value("#8")
            if self.is_code(word) and (word in self.func_starts
                                       or self.image.read(word - 1) in (0x81, 0x87)):
                found.add(word)
        return found

    def _note_return(self, unit: Unit, kind: str | None, address: int) -> None:
        if kind is None:
            return
        if unit.ret_kind not in (None, kind):
            unit.problems.append(Problem("mixed_returns", address))
        unit.ret_kind = unit.ret_kind or kind

    def _scan(self, unit: Unit, insn: Insn) -> None:
        """Note what the instruction says about pointers and interrupts."""
        for kind, value in insn.operands:
            if kind == "#16" and self.is_code(value):
                unit.immediates.add(value)
        if insn.mnemonic == "rim" or (
                insn.mnemonic == "ld" and insn.operands[0][0] == "CC"):
            unit.rim = True  # may lower the interrupt level
        indexed = any(kind in INDEXED for kind, _ in insn.operands)
        first = ITC_SPR[0] - (255 if indexed else 0)  # base + index can land on them
        for address, how in accesses(insn):
            unit.refs.add((address, how))
            if how in (WRITE, READ_WRITE) and first <= address <= ITC_SPR[-1]:
                unit.itc_write = True

    def _callee(self, unit: Unit, target: int, site: int) -> Unit | None:
        if target in self._active:
            unit.problems.append(Problem("recursion", site, self.name_of(target)))
            return None
        return self.unit(target)

    def _call(self, unit: Unit, insn: Insn, depth: int, problem) -> int:
        """Handle a call; returns the stack depth after it comes back."""
        kind, value = insn.operands[-1]
        if kind not in ("long", "ext", "rel"):
            far = "indirectf" if insn.mnemonic == "callf" else "indirect"
            unit.calls.append(CallSite(insn.address, far, depth, None))
            return depth
        unit.calls.append(CallSite(insn.address, insn.mnemonic, depth, value))
        self.entry_points.add(value)
        callee = self._callee(unit, value, insn.address)
        if callee is None:
            return depth
        wanted = "retf" if insn.mnemonic == "callf" else "ret"
        if callee.ret_kind not in (None, wanted):
            problem("return_mismatch", insn.address, self.name_of(value))
        return depth + callee.net

    def _trap(self, unit: Unit, insn: Insn, depth: int, problem) -> int:
        """``trap`` is an interrupt you call yourself: 9 bytes, then the TRAP handler."""
        if self.trap_target is None:
            problem("trap_without_handler", insn.address)
            unit.calls.append(CallSite(insn.address, "trap", depth, None))
            return depth
        unit.calls.append(CallSite(insn.address, "trap", depth, self.trap_target))
        self.entry_points.add(self.trap_target)
        self._callee(unit, self.trap_target, insn.address)
        return depth  # iret restores everything, the stack is as it was

    def _indirect_jump(self, unit, insn, depth, by_end, depth_at, bounds, work, problem):
        prev1 = by_end.get(insn.address)
        prev2 = by_end.get(prev1.address) if prev1 else None
        low, high = bounds
        reg = {"(X)": "X", "(Y)": "Y"}.get(insn.operands[0][0]) if len(insn.operands) == 1 else None

        def drops(i: Insn | None) -> bool:
            return bool(i and i.mnemonic == "addw" and i.operands[0][0] == "SP")

        def loads_return_address(i: Insn | None) -> bool:
            return bool(i and i.mnemonic == "ldw" and i.operands[0][0] == reg
                        and i.operands[1][0] == "sp")

        def pops_return_address(i: Insn | None) -> bool:
            return bool(i and i.mnemonic == "popw" and i.operands[0][0] == reg)

        returns = False
        if reg:
            # ldw R,(k,sp) ; addw sp,#n ; jp (R): fetch the return address, drop the
            # arguments with it, and go back. The caller finds its arguments gone.
            if loads_return_address(prev2) and drops(prev1):
                at = depth_at.get(prev2.address)
                returns = (at is not None and prev2.operands[1][1] == at + 1
                           and prev1.operands[1][1] >= at + 2)
            # popw R [; addw sp,#n] ; jp (R): the same, taking the address with a pop.
            elif pops_return_address(prev2) and drops(prev1):
                returns = depth_at.get(prev2.address) == 0
            elif pops_return_address(prev1):
                returns = depth_at.get(prev1.address) == 0
        if returns:
            unit.nets.add(depth + 2)
            self._note_return(unit, "ret", insn.address)
            return

        # ldw x,(table,x) ; jp (x): SDCC's jump table for a switch.
        if (reg == "X" and prev1 and prev1.mnemonic == "ldw"
                and prev1.operands[0][0] == "X" and prev1.operands[1][0] == "(l,X)"):
            table = prev1.operands[1][1]
            targets = self._jump_table(table, low, high)
            if targets:
                unit.tables.append((insn.address, table, len(targets)))
                for target in targets:
                    work.append((target, depth))
                return
        problem("indirect_jump", insn.address)

    def _jump_table(self, table: int, low: int, high: int) -> list[int]:
        """Read 16-bit case addresses. The cases start where the table ends."""
        targets: list[int] = []
        while True:
            at = table + 2 * len(targets)
            if targets and at >= min(targets):
                break
            word = self.image.word(at)
            if word is None or not low <= word < high or at < low:
                break
            targets.append(word)
        return targets

    # ---- stack needed, callees included -----------------------------------
    def need(self, entry: int, visiting: tuple[int, ...] = ()) -> Result:
        if entry in self.results:
            return self.results[entry]
        unit = self.unit(entry)
        visiting += (entry,)
        problems = [(unit.name, p) for p in unit.problems]
        if len(unit.nets) > 1:
            problems.append((unit.name, Problem(
                "inconsistent_returns", unit.entry, ", ".join(map(str, sorted(unit.nets))))))
        status = "partial" if problems else "exact"
        result = Result(unit.peak, status, problems)

        def consider(cost: int, site: CallSite, target: int | None, sub: Result | None):
            nonlocal status
            if sub:
                problems.extend(p for p in sub.problems if p not in problems)
                if STATUS_RANK[sub.status] > STATUS_RANK[status]:
                    status = sub.status
            if cost > result.need:
                result.need, result.step = cost, (site, target)

        for site in unit.calls:
            if site.kind == "trap" and site.target is None:
                consider(site.depth + site.size, site, None, None)
            elif site.kind in INDIRECT:
                targets = sorted(self._pointers)
                if not targets:
                    problems.append((unit.name, Problem("indirect_call", site.address)))
                    status = "partial"
                    consider(site.depth + site.size, site, None, None)
                    continue
                if STATUS_RANK[status] < STATUS_RANK["bounded"]:
                    status = "bounded"
                consider(site.depth + site.size, site, None, None)
                for target in targets:  # which one it is cannot be known: take the deepest
                    if target in visiting:
                        problems.append((unit.name, Problem("recursion", site.address,
                                                            self.name_of(target))))
                        status = "partial"
                        continue
                    sub = self.need(target, visiting)
                    consider(site.depth + site.size + sub.need, site, target, sub)
            elif site.target in visiting:
                problems.append((unit.name, Problem("recursion", site.address,
                                                    self.name_of(site.target))))
                status = "partial"
                consider(site.depth + site.size, site, None, None)
            else:
                sub = self.need(site.target, visiting)
                consider(site.depth + site.size + sub.need, site, site.target, sub)

        result.status = status
        result.problems = problems
        self.results[entry] = result
        return result

    # ---- whole program -----------------------------------------------------
    def vectors(self) -> list[tuple[int, int]]:
        found = []
        for slot in range(VECTOR_SLOTS):
            address = VECTOR_BASE + 4 * slot
            if self.image.read(address) != 0x82:
                break
            high, mid, low = (self.image.read(address + i) for i in (1, 2, 3))
            if None in (high, mid, low):
                break
            target = high << 16 | mid << 8 | low
            if target:
                found.append((slot, target))
        return found

    def discover(self, roots: list[int]) -> None:
        """Analyze everything reachable, including targets of function pointers."""
        seen: set[int] = set()
        pending = list(roots)
        while True:
            while pending:
                entry = pending.pop()
                if entry in seen:
                    continue
                seen.add(entry)
                unit = self.unit(entry)
                pending += [c.target for c in unit.calls if c.target is not None]
                pending += self._add_pointers(unit.immediates)
            if not self._indirect_calls_exist(seen):
                break
            # Function pointers stored in constant data (tables, initial values).
            pending = [t for t in self._add_pointers(self._table_pointers()) if t not in seen]
            if not pending:
                break
        self.reachable = seen

    def _add_pointers(self, candidates) -> list[int]:
        """Take addresses that may be function pointers; returns the new ones.

        An address inside code that is loaded as a constant might be a function
        pointer, so it counts. One where no instruction can start does not.
        """
        new = []
        for target in sorted(candidates):
            if target in self._pointers or target in self._rejected:
                continue
            if decode(self.image.read, target) is None:
                self._rejected.add(target)
                continue
            self._pointers.add(target)
            self.entry_points.add(target)
            new.append(target)
        return new

    def _indirect_calls_exist(self, seen: set[int]) -> bool:
        return any(c.kind in INDIRECT for e in seen for c in self.units[e].calls)

    def _table_pointers(self) -> set[int]:
        found = set()
        for entry in self.entries:
            if entry.area in ("CONST", "INITIALIZER"):
                for address in range(entry.address, entry.address + entry.size - 1):
                    word = self.image.word(address)
                    if word in self.func_starts or word in self.entry_points:
                        found.add(word)
        return found


def analyze_stack(image: Image, flash: list[Entry],
                  keep: list[Analyzer] | None = None) -> StackReport:
    """Worst-case stack of a whole program. ``keep`` collects the Analyzer for callers
    that want the call graph and the decoded instructions as well."""
    analyzer = Analyzer(image, flash)
    if keep is not None:
        keep.append(analyzer)
    vectors = analyzer.vectors()
    reset = next((t for s, t in vectors if s == RESET_SLOT), None)
    handlers = [(s, t) for s, t in vectors if s != RESET_SLOT]
    analyzer.discover(([reset] if reset else []) + [t for _, t in handlers])

    main = analyzer.need(reset) if reset else None
    interrupts = [Interrupt(s, t, analyzer.name_of(t), analyzer.need(t)) for s, t in handlers]

    reasons: list[Problem] = []
    for entry in analyzer.reachable:
        unit = analyzer.units[entry]
        if unit.itc_write:
            reasons.append(Problem("priority_register_written", entry, unit.name))
    isr_reach = _closure(analyzer, [h.entry for h in interrupts])
    for entry in sorted(isr_reach):
        if analyzer.units[entry].rim:
            reasons.append(Problem("rim_in_handler", entry, analyzer.units[entry].name))
    nesting = "possible" if reasons else "none"

    # TRAP is not here on purpose: only the trap instruction raises it, and that
    # is already a call in the graph. TLI can arrive at any moment, at any level.
    normal = [i for i in interrupts if i.kind == "irq"]
    top_level = [i for i in interrupts if i.kind == "tli"]
    breakdown = {"main": main.need if main else 0}
    if nesting == "none":
        breakdown["interrupt"] = max((i.total for i in normal), default=0)
    else:
        breakdown["interrupt"] = sum(i.total for i in normal)
    breakdown["tli"] = sum(i.total for i in top_level)

    counted = [i for i in interrupts if i.kind != "trap"]
    statuses = [r.status for r in ([main] if main else []) + [i.result for i in counted]]
    status = max(statuses, key=STATUS_RANK.get, default="exact")
    if nesting == "possible" and STATUS_RANK[status] < STATUS_RANK["bounded"]:
        status = "bounded"

    return StackReport(
        reset=reset, main=main, interrupts=interrupts,
        total=sum(breakdown.values()), status=status, nesting=nesting,
        nesting_reasons=reasons, breakdown=breakdown,
        units=analyzer.units, results=analyzer.results,
        pointer_targets=sorted(analyzer._pointers),
    )


def _closure(analyzer: Analyzer, roots: list[int]) -> set[int]:
    """Everything the roots can reach, function pointers included."""
    seen, pending = set(), list(roots)
    while pending:
        entry = pending.pop()
        if entry in seen:
            continue
        seen.add(entry)
        unit = analyzer.units[entry]
        pending += [c.target for c in unit.calls if c.target is not None]
        if any(c.kind in INDIRECT for c in unit.calls):
            pending += sorted(analyzer._pointers)
    return seen
