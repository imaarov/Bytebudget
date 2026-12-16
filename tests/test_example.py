import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from bytebudget.sizes import analyze

from .helpers import ihx_bytes

EXAMPLE = Path(__file__).parent.parent / "examples" / "pin_toggle"


@unittest.skipUnless(shutil.which("sdcc"), "sdcc is not installed")
class BuildTheExample(unittest.TestCase):
    """Runs the real compiler, so it notices if SDCC's output format changes."""

    def build(self, name, folder):
        ihx = Path(folder) / f"{name}.ihx"
        subprocess.run(
            ["sdcc", "-mstm8", "--opt-code-size", str(EXAMPLE / f"{name}.c"), "-o", str(ihx)],
            check=True,
            capture_output=True,
        )
        usage = analyze(ihx.with_suffix(".map"))
        self.assertEqual(usage.flash_total, ihx_bytes(ihx))
        self.assertEqual(usage.warnings, [])
        return {entry.name for entry in usage.flash}

    def test_static_inline_leaves_unused_copies_and_inline_does_not(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertNotIn("_pin_toggle", self.build("inline", folder))
            self.assertIn("_pin_toggle", self.build("static_inline", folder))


if __name__ == "__main__":
    unittest.main()
