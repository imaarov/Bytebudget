import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from bytebudget.cli import main

from .helpers import FIXTURES

MAP = str(FIXTURES / "probe" / "fw.map")  # 367 bytes flash, 22 bytes RAM


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = main(list(args))
    return status, out.getvalue(), err.getvalue()


class Labels(unittest.TestCase):
    def test_a_string_constant_shows_its_text_not_its_number(self):
        from bytebudget.report import label
        self.assertEqual(label({"name": "__str_0", "text": "Temp: %d\\n"}), '"Temp: %d\\n"')

    def test_a_long_string_is_cut_to_the_column(self):
        from bytebudget.report import label
        shown = label({"name": "__str_1", "text": "x" * 80})
        self.assertEqual(len(shown), 32)
        self.assertTrue(shown.endswith('..."'))

    def test_other_symbols_keep_their_names(self):
        from bytebudget.report import label
        self.assertEqual(label({"name": "main"}), "main")


class Cli(unittest.TestCase):
    def test_within_budget(self):
        status, out, _ = run(MAP, "--max-flash", "367", "--max-ram", "1024")
        self.assertEqual(status, 0)
        self.assertIn("FLASH  367 bytes of 367  (100.0%)", out)
        self.assertNotIn("OVER", out)

    def test_over_flash_budget(self):
        status, out, _ = run(MAP, "--max-flash", "366")
        self.assertEqual(status, 1)
        self.assertIn("OVER BUDGET by 1", out)

    def test_over_ram_budget(self):
        self.assertEqual(run(MAP, "--max-ram", "21")[0], 1)  # variables alone do not fit

    def test_the_stack_must_fit_too(self):
        # variables end at address 23 and the worst stack is 33 bytes
        status, out, _ = run(MAP, "--max-ram", "56")
        self.assertEqual(status, 0)
        status, out, _ = run(MAP, "--max-ram", "55")
        self.assertEqual(status, 1)
        self.assertIn("OVER BUDGET by 1", out)
        self.assertIn("can need 33 bytes", out)

    def test_top_still_accounts_for_every_byte(self):
        out = run(MAP, "--top", "1")[1]
        self.assertIn("243  (10 more)", out)  # 367 - 124 (__mullong)

    def test_missing_file(self):
        status, _, err = run("no-such.map")
        self.assertEqual(status, 2)
        self.assertIn("bytebudget:", err)

    def test_not_a_map_file(self):
        self.assertEqual(run(str(FIXTURES / "probe" / "main.c"))[0], 2)

    def test_missing_listing_is_reported_not_hidden(self):
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(MAP, folder)
            status, _, err = run(str(Path(folder) / "fw.map"))
        self.assertEqual(status, 0)
        self.assertIn("no .rst found for drv.rel", err)


if __name__ == "__main__":
    unittest.main()
