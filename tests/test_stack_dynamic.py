"""Compare the static stack numbers with what really happens in the simulator.

Each program in tests/stackprogs is built with SDCC and run in uCsim with the RAM
painted. The deepest byte that was written is the measured stack depth. Then:

  exact    the static number must equal the measured one
  bounded  it must be at least the measured one (it is an upper bound)
  partial  it is only a lower bound, so the program here is built to be deeper
           than that, and the reason must be named

The measurement sees the deepest byte written, not the stack pointer, so each
program writes the bottom of every frame; a compiler that drops such a store
would show up here as a difference of a few bytes.
"""

import shutil
import subprocess
import tempfile
import unittest
from functools import lru_cache
from pathlib import Path

from bytebudget.image import Image
from bytebudget.sizes import analyze
from bytebudget.stack import analyze_stack

from .helpers import SIMULATOR
from .sim import measure_stack

PROGRAMS = Path(__file__).parent / "stackprogs"
VARIANTS = {
    "medium, size": ["--opt-code-size"],
    "medium, speed": ["--opt-code-speed"],
    "large model": ["--model-large", "--opt-code-size"],
}
EXPECTED = {
    "nested": "exact", "bigframe": "exact", "switch": "exact", "trap": "exact",
    "pointers": "bounded", "library": "bounded", "recursion": "partial",
}
_folders = []


@lru_cache(maxsize=None)
def build(program: str, variant: str):
    """Compile once per run; returns (report, measured bytes)."""
    folder = Path(tempfile.mkdtemp())
    _folders.append(folder)
    shutil.copy(PROGRAMS / f"{program}.c", folder)
    subprocess.run(["sdcc", "-mstm8", *VARIANTS[variant], f"{program}.c", "-o", f"{program}.ihx"],
                   cwd=folder, check=True, capture_output=True)
    usage = analyze(folder / f"{program}.map")
    report = analyze_stack(Image.from_file(folder / f"{program}.ihx"), usage.flash)
    return report, measure_stack(folder / f"{program}.ihx")


def tearDownModule():
    for folder in _folders:
        shutil.rmtree(folder, ignore_errors=True)


@unittest.skipUnless(shutil.which("sdcc") and SIMULATOR,
                     "needs SDCC and its simulator (sstm8 or ucsim_stm8)")
class StaticAgainstSimulator(unittest.TestCase):
    def test_every_program_in_every_build(self):
        for variant in VARIANTS:
            for program, status in EXPECTED.items():
                with self.subTest(program=program, build=variant):
                    report, measured = build(program, variant)
                    self.assertEqual(report.status, status)
                    if status == "exact":
                        self.assertEqual(report.total, measured)
                    elif status == "bounded":
                        self.assertGreaterEqual(report.total, measured)
                    else:
                        self.assertLess(report.total, measured)

    def test_function_pointers_are_followed_to_the_deepest_target(self):
        # The program calls the shallow target, then the 20-byte one: the bound is tight.
        for variant in VARIANTS:
            with self.subTest(build=variant):
                report, measured = build("pointers", variant)
                self.assertEqual(report.total, measured)

    def test_recursion_is_named(self):
        report, _ = build("recursion", "medium, size")
        self.assertIn("recursion", {p.code for _, p in report.main.problems})

    def test_the_switch_program_really_uses_a_jump_table(self):
        report, _ = build("switch", "medium, size")
        self.assertTrue(any(u.tables for u in report.units.values()))

    def test_the_trap_frame_is_nine_bytes_in_the_simulator_too(self):
        # main -> fire -> trap -> handler -> helper, built with the same flags.
        report, measured = build("trap", "medium, size")
        trap = next(i for i in report.interrupts if i.kind == "trap")
        fire = next(u for u in report.units.values() if u.name == "_fire")
        site = next(c for c in fire.calls if c.kind == "trap")
        self.assertEqual(site.size, 9)
        self.assertEqual(measured, 2 + site.depth + 9 + trap.result.need)


if __name__ == "__main__":
    unittest.main()
