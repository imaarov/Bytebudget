"""STM8 instruction decoder (lengths, operands and control flow).

Source of truth for the encoding is ST's PM0044 programming manual. The tests
compare every opcode behind every prefix with the disassembler of SDCC's
simulator (uCsim), so the table is checked, not trusted.

Operand kinds, and how many bytes each takes after the opcode:

    A X Y SP XL XH YL YH CC   register, 0 bytes
    #8 #16                    immediate, 1 / 2
    sp                        (offset,SP), 1
    short long ext            direct address, 1 / 2 / 3
    rel                       signed branch offset, 1
    (X) (s,X) (l,X) (e,X)     indexed, 0 / 1 / 2 / 3   (same for Y)
    [s] [l] [e]               indirect through memory, 1 / 2 / 2
    ([s],X) ([l],X) ([e],X)   indirect indexed, 1 / 2 / 2  (same for Y)
    bit                       encoded in the opcode, 0
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

_WIDTH = {
    "#8": 1, "#16": 2, "sp": 1, "short": 1, "long": 2, "ext": 3, "rel": 1,
    "(s,X)": 1, "(l,X)": 2, "(e,X)": 3, "(s,Y)": 1, "(l,Y)": 2, "(e,Y)": 3,
    "[s]": 1, "[l]": 2, "[e]": 2,
    "([s],X)": 1, "([l],X)": 2, "([e],X)": 2, "([s],Y)": 1, "([e],Y)": 2,
}

# Single-operand instructions share a low nibble across several rows.
_UNARY = {
    0x0: "neg", 0x3: "cpl", 0x4: "srl", 0x6: "rrc", 0x7: "sra", 0x8: "sll",
    0x9: "rlc", 0xA: "dec", 0xC: "inc", 0xD: "tnz", 0xE: "swap", 0xF: "clr",
}
_BRANCH = (
    "jra jrf jrugt jrule jrnc jrc jrne jreq jrnv jrv jrpl jrmi jrsgt jrsle "
    "jrsge jrslt"
).split()


@dataclass(frozen=True)
class Spec:
    mnemonic: str
    operands: tuple[str, ...] = ()
    swapped: bool = False  # bytes are stored source first (MOV)


Table = dict[int, Spec]


def _alu_row(table: Table, row: int, mode: str, index: str = "X") -> None:
    """Rows 1x and Ax..Fx: <op> A,<mode> and friends."""
    for low, name in ((0x0, "sub"), (0x1, "cp"), (0x2, "sbc"), (0x4, "and"),
                      (0x5, "bcp"), (0x8, "xor"), (0x9, "adc"), (0xA, "or"),
                      (0xB, "add")):
        table[row | low] = Spec(name, ("A", mode))
    table[row | 0x6] = Spec("ld", ("A", mode))


def _base_table() -> Table:
    t: Table = {}

    for low, name in _UNARY.items():
        t[0x00 | low] = Spec(name, ("sp",))
        t[0x30 | low] = Spec(name, ("short",))
        t[0x40 | low] = Spec(name, ("A",))
        t[0x60 | low] = Spec(name, ("(s,X)",))
        t[0x70 | low] = Spec(name, ("(X)",))
    t[0x01] = Spec("rrwa", ("X",))
    t[0x02] = Spec("rlwa", ("X",))

    _alu_row(t, 0x10, "sp")
    t[0x13] = Spec("cpw", ("X", "sp"))
    t[0x16] = Spec("ldw", ("Y", "sp"))
    t[0x17] = Spec("ldw", ("sp", "Y"))
    t[0x1C] = Spec("addw", ("X", "#16"))
    t[0x1D] = Spec("subw", ("X", "#16"))
    t[0x1E] = Spec("ldw", ("X", "sp"))
    t[0x1F] = Spec("ldw", ("sp", "X"))

    for low, name in enumerate(_BRANCH):
        t[0x20 | low] = Spec(name, ("rel",))

    t[0x31] = Spec("exg", ("A", "long"))
    t[0x32] = Spec("pop", ("long",))
    t[0x35] = Spec("mov", ("long", "#8"), swapped=True)
    t[0x3B] = Spec("push", ("long",))

    t[0x41] = Spec("exg", ("A", "XL"))
    t[0x42] = Spec("mul", ("X", "A"))
    t[0x45] = Spec("mov", ("short", "short"), swapped=True)
    t[0x4B] = Spec("push", ("#8",))

    for low, name in ((0x0, "negw"), (0x3, "cplw"), (0x4, "srlw"), (0x6, "rrcw"),
                      (0x7, "sraw"), (0x8, "sllw"), (0x9, "rlcw"), (0xA, "decw"),
                      (0xC, "incw"), (0xD, "tnzw"), (0xE, "swapw"), (0xF, "clrw")):
        t[0x50 | low] = Spec(name, ("X",))
    t[0x51] = Spec("exgw", ("X", "Y"))
    t[0x52] = Spec("sub", ("SP", "#8"))
    t[0x55] = Spec("mov", ("long", "long"), swapped=True)
    t[0x5B] = Spec("addw", ("SP", "#8"))

    t[0x61] = Spec("exg", ("A", "YL"))
    t[0x62] = Spec("div", ("X", "A"))
    t[0x65] = Spec("divw", ("X", "Y"))
    t[0x6B] = Spec("ld", ("sp", "A"))
    t[0x7B] = Spec("ld", ("A", "sp"))

    for op, name, args in (
        (0x80, "iret", ()), (0x81, "ret", ()), (0x82, "int", ("ext",)),
        (0x83, "trap", ()), (0x84, "pop", ("A",)), (0x85, "popw", ("X",)),
        (0x86, "pop", ("CC",)), (0x87, "retf", ()), (0x88, "push", ("A",)),
        (0x89, "pushw", ("X",)), (0x8A, "push", ("CC",)), (0x8B, "break", ()),
        (0x8C, "ccf", ()), (0x8D, "callf", ("ext",)), (0x8E, "halt", ()),
        (0x8F, "wfi", ()),
        (0x93, "ldw", ("X", "Y")), (0x94, "ldw", ("SP", "X")),
        (0x95, "ld", ("XH", "A")), (0x96, "ldw", ("X", "SP")),
        (0x97, "ld", ("XL", "A")), (0x98, "rcf", ()), (0x99, "scf", ()),
        (0x9A, "rim", ()), (0x9B, "sim", ()), (0x9C, "rvf", ()),
        (0x9D, "nop", ()), (0x9E, "ld", ("A", "XH")), (0x9F, "ld", ("A", "XL")),
    ):
        t[op] = Spec(name, args)

    _alu_row(t, 0xA0, "#8")
    t[0xA3] = Spec("cpw", ("X", "#16"))
    t[0xA7] = Spec("ldf", ("(e,X)", "A"))
    t[0xAC] = Spec("jpf", ("ext",))
    t[0xAD] = Spec("callr", ("rel",))
    t[0xAE] = Spec("ldw", ("X", "#16"))
    t[0xAF] = Spec("ldf", ("A", "(e,X)"))

    for row, mode in ((0xB0, "short"), (0xC0, "long"), (0xD0, "(l,X)"),
                      (0xE0, "(s,X)"), (0xF0, "(X)")):
        _alu_row(t, row, mode)
        t[row | 0x7] = Spec("ld", (mode, "A"))
    for row, mode in ((0xB0, "short"), (0xC0, "long")):
        t[row | 0x3] = Spec("cpw", ("X", mode))
        t[row | 0xE] = Spec("ldw", ("X", mode))
        t[row | 0xF] = Spec("ldw", (mode, "X"))
    t[0xBC] = Spec("ldf", ("A", "ext"))
    t[0xBD] = Spec("ldf", ("ext", "A"))
    t[0xCC] = Spec("jp", ("long",))
    t[0xCD] = Spec("call", ("long",))
    for row, mode in ((0xD0, "(l,X)"), (0xE0, "(s,X)"), (0xF0, "(X)")):
        t[row | 0x3] = Spec("cpw", ("Y", mode))
        t[row | 0xC] = Spec("jp", (mode,))
        t[row | 0xD] = Spec("call", (mode,))
        t[row | 0xE] = Spec("ldw", ("X", mode))
        t[row | 0xF] = Spec("ldw", (mode, "Y"))
    return t


def _swap_xy(operand: str) -> str:
    return operand.translate(str.maketrans("XY", "YX"))


def _y_table(base: Table) -> Table:
    """Prefix 90: the same instructions with Y in place of X."""
    t: Table = {}
    uses_y = [
        0x01, 0x02,
        *(0x40 | low for low in _UNARY),  # 90 4x is (long,Y), fixed below
        0x42,
        *(0x50 | low for low in (0, 3, 4, 6, 7, 8, 9, 0xA, 0xC, 0xD, 0xE, 0xF)),
        *(0x60 | low for low in _UNARY), 0x62,
        *(0x70 | low for low in _UNARY),
        0x85, 0x89, 0x93, 0x94, 0x95, 0x96, 0x97, 0x9E, 0x9F,
        0xA3, 0xA7, 0xAE, 0xAF,
        0xB3, 0xBE, 0xBF, 0xC3, 0xCE, 0xCF,
        *range(0xD0, 0x100),
    ]
    for op in uses_y:
        spec = base.get(op)
        if spec is None:
            continue
        operands = spec.operands
        if op in (0x93,):
            operands = ("Y", "X")
        else:
            operands = tuple(_swap_xy(o) for o in operands)
        t[op] = Spec(spec.mnemonic, operands, spec.swapped)

    for low, name in _UNARY.items():
        t[0x40 | low] = Spec(name, ("(l,Y)",))
    t[0x42] = Spec("mul", ("Y", "A"))
    # CPW and LDW (..),Y use "the other" index register.
    for row, mode in ((0xD0, "(l,Y)"), (0xE0, "(s,Y)"), (0xF0, "(Y)")):
        t[row | 0x3] = Spec("cpw", ("X", mode))
        t[row | 0xE] = Spec("ldw", ("Y", mode))
        t[row | 0xF] = Spec("ldw", (mode, "X"))

    for bit in range(8):
        t[0x10 + 2 * bit] = Spec("bcpl", ("long", "bit"))
        t[0x11 + 2 * bit] = Spec("bccm", ("long", "bit"))
    for low, name in ((0x8, "jrnh"), (0x9, "jrh"), (0xC, "jrnm"), (0xD, "jrm"),
                      (0xE, "jril"), (0xF, "jrih")):
        t[0x20 | low] = Spec(name, ("rel",))
    return t


def _wide_table() -> Table:
    """Prefix 72: bit operations and 16-bit address forms."""
    t: Table = {}
    for bit in range(8):
        t[0x00 + 2 * bit] = Spec("btjt", ("long", "bit", "rel"))
        t[0x01 + 2 * bit] = Spec("btjf", ("long", "bit", "rel"))
        t[0x10 + 2 * bit] = Spec("bset", ("long", "bit"))
        t[0x11 + 2 * bit] = Spec("bres", ("long", "bit"))
    for row, mode in ((0x30, "[l]"), (0x40, "(l,X)"), (0x50, "long"),
                      (0x60, "([l],X)")):
        for low, name in _UNARY.items():
            t[row | low] = Spec(name, (mode,))
    t[0x8F] = Spec("wfe")
    t[0xA2] = Spec("subw", ("Y", "#16"))
    t[0xA9] = Spec("addw", ("Y", "#16"))
    for low, name, reg in ((0x0, "subw", "X"), (0x2, "subw", "Y"),
                           (0x9, "addw", "Y"), (0xB, "addw", "X")):
        t[0xB0 | low] = Spec(name, (reg, "long"))
        t[0xF0 | low] = Spec(name, (reg, "sp"))
    for row, mode in ((0xC0, "[l]"), (0xD0, "([l],X)")):
        _alu_row(t, row, mode)
        t[row | 0x7] = Spec("ld", (mode, "A"))
        t[row | 0xC] = Spec("jp", (mode,))
        t[row | 0xD] = Spec("call", (mode,))
    t[0xC3] = Spec("cpw", ("X", "[l]"))
    t[0xCE] = Spec("ldw", ("X", "[l]"))
    t[0xCF] = Spec("ldw", ("[l]", "X"))
    t[0xD3] = Spec("cpw", ("Y", "([l],X)"))
    t[0xDE] = Spec("ldw", ("X", "([l],X)"))
    t[0xDF] = Spec("ldw", ("([l],X)", "Y"))
    return t


def _indirect_table(index: str) -> Table:
    """Prefix 92 (index X) and 91 (index Y): short pointers in memory."""
    t: Table = {}
    idx = f"([s],{index})"
    far = f"([e],{index})"
    if index == "X":
        for low, name in _UNARY.items():
            t[0x30 | low] = Spec(name, ("[s]",))
        _alu_row(t, 0xC0, "[s]")
        t[0xC7] = Spec("ld", ("[s]", "A"))
        t[0xC3] = Spec("cpw", ("X", "[s]"))
        t[0xCC] = Spec("jp", ("[s]",))
        t[0xCD] = Spec("call", ("[s]",))
        t[0xCE] = Spec("ldw", ("X", "[s]"))
        t[0xCF] = Spec("ldw", ("[s]", "X"))
        t[0x8D] = Spec("callf", ("[e]",))
        t[0xAC] = Spec("jpf", ("[e]",))
        t[0xBC] = Spec("ldf", ("A", "[e]"))
        t[0xBD] = Spec("ldf", ("[e]", "A"))
    else:
        t[0xC3] = Spec("cpw", ("Y", "[s]"))
        t[0xCE] = Spec("ldw", ("Y", "[s]"))
        t[0xCF] = Spec("ldw", ("[s]", "Y"))
    for low, name in _UNARY.items():
        t[0x60 | low] = Spec(name, (idx,))
    t[0xA7] = Spec("ldf", (far, "A"))
    t[0xAF] = Spec("ldf", ("A", far))
    _alu_row(t, 0xD0, idx)
    other = "Y" if index == "X" else "X"
    t[0xD7] = Spec("ld", (idx, "A"))
    t[0xD3] = Spec("cpw", (other, idx))
    t[0xDC] = Spec("jp", (idx,))
    t[0xDD] = Spec("call", (idx,))
    t[0xDE] = Spec("ldw", (index, idx))
    t[0xDF] = Spec("ldw", (idx, other))
    return t


_BASE = _base_table()
TABLES: dict[int | None, Table] = {
    None: _BASE,
    0x72: _wide_table(),
    0x90: _y_table(_BASE),
    0x91: _indirect_table("Y"),
    0x92: _indirect_table("X"),
}


@dataclass(frozen=True)
class Insn:
    address: int
    raw: bytes
    mnemonic: str
    operands: tuple[tuple[str, int], ...]  # (kind, value), in assembly order

    @property
    def length(self) -> int:
        return len(self.raw)

    @property
    def next(self) -> int:
        return self.address + len(self.raw)

    def value(self, kind: str) -> int | None:
        return next((v for k, v in self.operands if k == kind), None)

    def text(self, name_of: Callable[[int], str | None] = lambda a: None) -> str:
        """Assembly text. ``name_of`` turns an address into a symbol name."""
        parts = []
        for kind, value in self.operands:
            if kind in ("#8", "#16"):
                named = name_of(value) if kind == "#16" else None
                parts.append(f"#{named}" if named else
                             f"#0x{value:0{2 if kind == '#8' else 4}x}")
            elif kind in ("short", "long", "ext", "rel"):
                parts.append(name_of(value) or f"0x{value:04x}")
            elif kind == "bit":
                parts.append(f"#{value}")
            elif kind == "sp":
                parts.append(f"(0x{value:02x}, sp)")
            elif kind.startswith("(") and kind[1] in "sle" and kind[2] == ",":
                named = name_of(value) if kind[1] != "s" else None
                parts.append(f"({named or f'0x{value:x}'}, {kind[3].lower()})")
            elif "[" in kind:
                parts.append(kind.replace("[s]", f"[0x{value:02x}]")
                             .replace("[l]", f"[0x{value:04x}]")
                             .replace("[e]", f"[0x{value:04x}]").lower())
            else:
                parts.append(kind.lower())
        return f"{self.mnemonic} {', '.join(parts)}" if parts else self.mnemonic


def decode(read: Callable[[int], int | None], address: int) -> Insn | None:
    """Decode one instruction. ``read`` returns the byte at an address or None.

    Returns None for an illegal opcode or when the bytes are not all there.
    """
    first = read(address)
    if first is None:
        return None
    raw = [first]
    prefix = first if first in TABLES else None
    if prefix is not None:
        opcode = read(address + 1)
        if opcode is None:
            return None
        raw.append(opcode)
    else:
        opcode = first

    spec = TABLES[prefix].get(opcode)
    if spec is None:
        return None

    stored = tuple(reversed(spec.operands)) if spec.swapped else spec.operands
    values = []
    for kind in stored:
        if kind == "bit":
            values.append((kind, (opcode >> 1) & 7))
            continue
        width = _WIDTH.get(kind, 0)
        value = 0
        for _ in range(width):
            byte = read(address + len(raw))
            if byte is None:
                return None
            raw.append(byte)
            value = value << 8 | byte
        values.append((kind, value))

    end = address + len(raw)
    values = [
        (kind, (end + (value - 256 if value > 127 else value)) if kind == "rel" else value)
        for kind, value in values
    ]
    if spec.swapped:
        values.reverse()
    return Insn(address, bytes(raw), spec.mnemonic, tuple(values))
