import contextlib
import io
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from bytebudget.cli import main
from bytebudget.model import build_model
from bytebudget.why import explain

SOURCE = """\
#include <stdint.h>
#include <stdio.h>
volatile uint8_t sink;
int putchar(int ch) { sink = ch; return ch; }
void leaf(void) { sink = 1; }
void middle(void) { leaf(); sink = 2; }
void top(void) { middle(); sink = 3; }
void by_pointer(void) { sink = 4; }
void never(void) { sink = 5; }
void (*volatile hook)(void) = by_pointer;
void tick(void) __interrupt(23) { leaf(); }
void main(void) { for (;;) { top(); hook(); printf("x%d", sink); } }
"""


@unittest.skipUnless(shutil.which("sdcc"), "sdcc is not installed")
class Why(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        folder = Path(cls.folder.name)
        (folder / "fw.c").write_text(SOURCE)
        subprocess.run(["sdcc", "-mstm8", "--opt-code-size", "fw.c", "-o", "fw.ihx"],
                       cwd=folder, check=True, capture_output=True)
        cls.map = folder / "fw.map"
        cls.model = build_model(cls.map, with_asm=False)
        cls.by_name = {s["name"]: s for s in cls.model["symbols"]}

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def chain(self, name):
        by_id = {s["id"]: s["name"] for s in self.model["symbols"]}
        return [by_id[i] for i in self.by_name[name]["via"]["chain"]]

    def test_the_shortest_chain_is_chosen_even_from_an_interrupt(self):
        # main reaches leaf in three calls, the timer handler in one.
        self.assertEqual(self.chain("leaf"), ["tick", "leaf"])
        self.assertEqual(self.chain("middle"), ["main", "top", "middle"])

    def test_roots(self):
        self.assertEqual(self.by_name["main"]["via"], {"how": "root", "kind": "main"})
        self.assertEqual(self.by_name["tick"]["via"], {"how": "root", "kind": "interrupt"})

    def test_a_function_reached_only_by_pointer_says_so_and_claims_no_chain(self):
        self.assertEqual(self.by_name["by_pointer"]["via"], {"how": "pointer"})
        self.assertIn("function pointer", explain(self.model, "by_pointer"))

    def test_a_dead_function_has_no_reason(self):
        self.assertNotIn("via", self.by_name["never"])
        self.assertIn("nothing calls it", explain(self.model, "never"))

    def test_a_library_function_linked_with_its_module(self):
        via = self.by_name["vprintf"]["via"]
        self.assertEqual((via["how"], via["module"]), ("module", "vprintf"))
        self.assertIn("with printf", explain(self.model, "vprintf"))

    def test_every_chain_is_made_of_real_calls(self):
        by_id = {s["id"]: s for s in self.model["symbols"]}
        for symbol in self.model["symbols"]:
            chain = symbol.get("via", {}).get("chain", [])
            for caller, callee in zip(chain, chain[1:]):
                self.assertIn(callee, by_id[caller]["calls"])

    def test_variables_name_their_users(self):
        self.assertIn("used by", explain(self.model, "hook"))

    def test_command_line(self):
        for query, code, text in (("middle", 0, "main -> top -> middle"), ("nothing_here", 2, "no symbol")):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(main([str(self.map), "--why", query]), code)
            self.assertIn(text, out.getvalue() + err.getvalue())


if __name__ == "__main__":
    unittest.main()
