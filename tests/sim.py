"""Run firmware in SDCC's simulator (uCsim) and measure how deep the stack really went.

The RAM below the stack is painted with a pattern, the program runs until it
parks in its final ``for (;;)``, and the lowest byte that no longer has the
pattern is where the stack reached. Two patterns are used, so a pushed value
that happens to equal one of them cannot hide a byte.
"""

import re
import subprocess
from pathlib import Path

from .helpers import SIMULATOR

PAINT_FROM, PAINT_TO = 0x1000, 0x17FF  # simulated STM8S208 RAM; stack starts at the top
PATTERNS = (0xAA, 0x55)
ROW = re.compile(r"^0x([0-9a-f]{5})\s+((?:[0-9a-f]{2} ){16})", re.M)
SP = re.compile(r"SP= 0x([0-9a-f]+)")


def run(ihx: Path, steps: int, pattern: int) -> tuple[int, dict[int, int]]:
    """Returns the stack pointer right after reset and the painted RAM after the run."""
    script = (f'file "{ihx}"\nfill rom 0x{PAINT_FROM:x} 0x{PAINT_TO:x} {pattern}\n'
              f"step 1\nstate\nstep {steps}\ndump rom 0x{PAINT_FROM:x} 0x{PAINT_TO:x} 16\nquit\n")
    out = subprocess.run([SIMULATOR, "-t", "STM8S208", "-b"], input=script,
                         capture_output=True, text=True, errors="replace",
                         timeout=120).stdout
    sp = int(SP.findall(out)[0], 16)  # after the first instruction, a jump: nothing pushed yet
    memory = {}
    for address, row in ROW.findall(out):
        for offset, byte in enumerate(row.split()):
            memory[int(address, 16) + offset] = int(byte, 16)
    return sp, memory


def measure_stack(ihx: Path, steps: int = 30000) -> int:
    """Deepest stack use in bytes, measured from the stack pointer after reset."""
    depth = 0
    for pattern in PATTERNS:
        sp, memory = run(ihx, steps, pattern)
        assert len(memory) == PAINT_TO - PAINT_FROM + 1, "simulator output not understood"
        touched = [a for a, b in memory.items() if b != pattern]
        if touched:
            depth = max(depth, sp - min(touched) + 1)
    return depth
