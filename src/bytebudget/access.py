"""Which memory an instruction reads, writes, or takes the address of.

Only addresses written in the instruction itself are visible: ``ld a,0x1234``,
``inc 0x20``, ``ld a,(_table,x)``. A pointer that is computed at run time is not,
so a missing access never proves that nothing touches a variable.
"""

from __future__ import annotations

from .decode import Insn

DIRECT = ("short", "long", "ext")
INDEXED = ("(l,X)", "(l,Y)", "(e,X)", "(e,Y)")
POINTER = ("[s]", "[l]", "[e]", "([s],X)", "([l],X)", "([e],X)",
           "([s],Y)", "([l],Y)", "([e],Y)")
JUMPS = ("call", "callf", "jp", "jpf")

STORE_FIRST = {"ld", "ldw", "ldf", "mov"}  # the first operand is written, the rest read
STORES = {"clr", "clrw", "pop", "popw"}
MODIFIES = {"inc", "dec", "incw", "decw", "cpl", "cplw", "neg", "negw", "sll", "sllw",
            "sla", "slaw", "srl", "srlw", "sra", "sraw", "rlc", "rlcw", "rrc", "rrcw",
            "swap", "swapw", "bset", "bres", "bcpl", "bccm", "exg", "exgw"}

READ, WRITE, READ_WRITE, ADDRESS = "r", "w", "rw", "a"


def mode(mnemonic: str, position: int) -> str:
    if mnemonic in STORE_FIRST:
        return WRITE if position == 0 else READ
    if mnemonic in STORES:
        return WRITE
    if mnemonic in MODIFIES:
        return READ_WRITE
    return READ


def accesses(insn: Insn) -> list[tuple[int, str]]:
    """``(address, mode)`` for every memory operand; ``a`` = the address is loaded."""
    found = []
    for position, (kind, value) in enumerate(insn.operands):
        if kind == "#16":
            found.append((value, ADDRESS))
        elif kind in DIRECT + INDEXED and not (insn.mnemonic in JUMPS):
            found.append((value, mode(insn.mnemonic, position)))
        elif kind in POINTER:
            found.append((value, READ))  # the pointer variable is read
    return found
