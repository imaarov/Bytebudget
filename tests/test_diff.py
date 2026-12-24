import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from bytebudget import diff
from bytebudget.cli import main
from bytebudget.model import build_model

OLD_C = """\
#include <stdint.h>
volatile uint8_t sink;
volatile uint8_t buffer[16];
const char *volatile first = "alpha";
const char *volatile second = "beta";
void blink(void) { static volatile uint8_t ticks; ticks++; sink ^= ticks; }
void main(void) {
    for (;;) { blink(); sink = first[sink & 3] + second[0]; buffer[sink & 15] = sink; }
}
"""

# The same firmware plus a string above the others (every ___str_N shifts), a static declared
# above blink's (its numeric suffix shifts), a bigger buffer, and printf with a local array.
NEW_C = """\
#include <stdint.h>
#include <stdio.h>
volatile uint8_t sink;
volatile uint8_t buffer[48];
const char *volatile zero = "zero";
const char *volatile first = "alpha";
const char *volatile second = "beta";
int putchar(int ch) { sink = ch; return ch; }
void extra(void) { static volatile uint8_t calls; calls++; }
void blink(void) { static volatile uint8_t ticks; ticks++; sink ^= ticks; }
void report(void) { volatile uint8_t t[20]; t[0] = sink; printf("%d\\n", t[0]); }
void main(void) {
    for (;;) { blink(); extra(); report();
               sink = first[sink & 3] + second[0] + zero[0]; buffer[sink & 15] = sink; }
}
"""


def symbol(name, size, kind="function", region="flash", origin="user", **more):
    return {"id": 0, "name": name, "label": "_" + name, "size": size, "kind": kind, "region": region,
            "origin": origin, "module": "fw", **more}


def model(symbols, flash=None, ram=None, stack=None, insights=(), flash_limit=8192, ram_limit=1024):
    flash = sum(s["size"] for s in symbols if s["region"] == "flash") if flash is None else flash
    ram = sum(s["size"] for s in symbols if s["region"] == "ram") if ram is None else ram
    return {"build": {"map": "fw.map", "ihx": None, "compiler": "SDCC 4.2.0"},
            "chip": {"name": "test", "flash": flash_limit, "ram": ram_limit},
            "totals": {"flash": flash, "ram": ram}, "symbols": list(symbols), "stack": stack,
            "insights": list(insights)}


def figure(total, status):
    return {"total": total, "status": status}


class Matching(unittest.TestCase):
    def test_a_renumbered_string_is_the_same_string(self):
        old = model([symbol("___str_0", 6, kind="const", text="alpha"),
                     symbol("___str_1", 5, kind="const", text="beta")])
        new = model([symbol("___str_0", 5, kind="const", text="zero"),
                     symbol("___str_1", 6, kind="const", text="alpha"),
                     symbol("___str_2", 5, kind="const", text="beta")])
        result = diff.compare(old, new)
        self.assertEqual([r["text"] for r in result["symbols"]], ["zero"])
        self.assertEqual(result["symbols"][0]["status"], "added")
        self.assertEqual(result["unchanged"], 2)

    def test_a_local_static_is_matched_by_function_and_name_not_by_its_suffix(self):
        old = model([symbol("ticks", 1, kind="variable", region="ram", scope="blink")])
        new = model([symbol("ticks", 1, kind="variable", region="ram", scope="blink"),
                     symbol("ticks", 1, kind="variable", region="ram", scope="other")])
        result = diff.compare(old, new)
        self.assertEqual([(r["scope"], r["status"]) for r in result["symbols"]], [("other", "added")])

    def test_pieces_with_the_same_identity_are_summed(self):
        old = model([symbol("(no label)", 4, kind="unlabeled", origin="unknown"),
                     symbol("(no label)", 6, kind="unlabeled", origin="unknown")])
        new = model([symbol("(no label)", 10, kind="unlabeled", origin="unknown")])
        self.assertEqual(diff.compare(old, new)["symbols"], [])

    def test_flash_and_ram_symbols_with_one_name_stay_apart(self):
        old = model([symbol("zero", 2, kind="variable", region="ram")])
        new = model([symbol("zero", 2, kind="variable", region="ram"),
                     symbol("zero", 2, kind="initial_values")])
        rows = diff.compare(old, new)["symbols"]
        self.assertEqual([(r["region"], r["status"]) for r in rows], [("flash", "added")])

    def test_status_and_order(self):
        old = model([symbol("a", 10), symbol("b", 10), symbol("c", 10), symbol("d", 10)])
        new = model([symbol("a", 12), symbol("b", 4), symbol("c", 10), symbol("e", 30)])
        rows = diff.compare(old, new)["symbols"]
        self.assertEqual([(r["name"], r["status"], r["delta"]) for r in rows],
                         [("e", "added", 30), ("d", "removed", -10), ("b", "shrunk", -6), ("a", "grown", 2)])

    def test_a_changed_stack_frame_counts_even_when_the_size_does_not(self):
        old = model([symbol("f", 10, stack={"own": 2, "status": "exact"})])
        new = model([symbol("f", 10, stack={"own": 6, "status": "exact"})])
        row = diff.compare(old, new)["symbols"][0]
        self.assertEqual((row["delta"], row["frame"]), (0, {"old": 2, "new": 6, "delta": 4}))

    def test_totals_by_origin(self):
        old = model([symbol("a", 10), symbol("lib", 100, origin="library")])
        new = model([symbol("a", 12), symbol("lib", 40, origin="library")])
        origin = diff.compare(old, new)["by_origin"]
        self.assertEqual((origin["user"]["delta"], origin["library"]["delta"]), (2, -60))


class StackChange(unittest.TestCase):
    def compare(self, old, new):
        return diff.compare(model([], stack=old), model([], stack=new))["stack"]

    def test_two_exact_figures_are_subtracted(self):
        stack = self.compare(figure(20, "exact"), figure(35, "exact"))
        self.assertEqual((stack["exact"], stack["least"], stack["most"]), (True, 15, 15))
        self.assertEqual(diff.stack_change(stack), "+15 bytes")

    def test_two_upper_bounds_say_nothing_about_the_change(self):
        stack = self.compare(figure(90, "bounded"), figure(104, "bounded"))
        self.assertFalse(stack["exact"])
        self.assertEqual((stack["least"], stack["most"]), (None, None))
        self.assertIn("cannot be told", diff.stack_change(stack))
        self.assertNotIn("+14", diff.stack_change(stack))

    def test_an_exact_figure_and_an_upper_bound_give_only_the_limit_that_holds(self):
        stack = self.compare(figure(2, "exact"), figure(93, "bounded"))
        self.assertEqual((stack["least"], stack["most"]), (None, 91))
        self.assertIn("+91 bytes or less", diff.stack_change(stack))
        back = self.compare(figure(93, "bounded"), figure(2, "exact"))
        self.assertEqual((back["least"], back["most"]), (-91, None))

    def test_a_lower_bound_above_an_exact_figure_proves_growth(self):
        stack = self.compare(figure(20, "exact"), figure(50, "partial"))
        self.assertEqual((stack["least"], stack["most"]), (30, None))
        self.assertEqual(diff.stack_change(stack), "grew by at least 30 bytes")

    def test_an_exact_new_figure_below_a_lower_bound_proves_a_shrink(self):
        stack = self.compare(figure(50, "partial"), figure(20, "exact"))
        self.assertEqual((stack["least"], stack["most"]), (None, -30))
        self.assertEqual(diff.stack_change(stack), "shrank by at least 30 bytes")

    def test_a_lower_bound_and_an_upper_bound(self):
        stack = self.compare(figure(30, "partial"), figure(40, "bounded"))
        self.assertEqual((stack["least"], stack["most"]), (None, 10))

    def test_the_stack_is_not_compared_when_a_build_has_none(self):
        stack = self.compare(None, figure(20, "exact"))
        self.assertEqual(stack, {"comparable": False, "reason": "missing"})

    def test_figures_use_ascii_for_the_terminal_and_signs_for_documents(self):
        stack = self.compare(figure(2, "exact"), figure(93, "bounded"))
        self.assertEqual(diff.stack_figures(stack, ascii_only=True), "2 -> <= 93 bytes")
        self.assertEqual(diff.stack_figures(stack), "2 \u2192 \u2264 93 bytes")


class Findings(unittest.TestCase):
    def test_a_new_warning_is_listed_and_a_fixed_one_is_gone(self):
        warn = {"code": "stack_unproven", "level": "warn", "symbols": [],
                "params": {"status": "bounded", "reasons": {"function_pointer": 2}}}
        info = {"code": "biggest", "level": "info", "symbols": [],
                "params": {"percent": 40.0, "bytes": 100}}
        result = diff.compare(model([], insights=[info]), model([], insights=[warn, info]))
        self.assertEqual([f["level"] for f in result["findings"]["new"]], ["warn"])
        self.assertEqual(result["findings"]["gone"], [])
        back = diff.compare(model([], insights=[warn, info]), model([], insights=[info]))
        self.assertEqual([f["level"] for f in back["findings"]["gone"]], ["warn"])


class Budgets(unittest.TestCase):
    def test_a_growth_limit_is_inclusive(self):
        result = diff.compare(model([symbol("a", 100)]), model([symbol("a", 150)]))
        self.assertEqual(diff.exceeded(result, 50, None), [])
        self.assertEqual(len(diff.exceeded(result, 49, None)), 1)

    def test_ram_and_flash_are_checked_separately(self):
        result = diff.compare(model([symbol("a", 100), symbol("v", 4, kind="variable", region="ram")]),
                              model([symbol("a", 100), symbol("v", 40, kind="variable", region="ram")]))
        self.assertEqual(diff.exceeded(result, 0, None), [])
        self.assertIn("RAM", diff.exceeded(result, 0, 10)[0])

    def test_shrinking_never_breaks_a_budget(self):
        result = diff.compare(model([symbol("a", 100)]), model([symbol("a", 10)]))
        self.assertEqual(diff.exceeded(result, 0, 0), [])


class Formats(unittest.TestCase):
    def setUp(self):
        old = model([symbol("a", 100), symbol("___str_0", 6, kind="const", text="a|b`c")],
                    stack=figure(20, "exact") | {"status": "exact"})
        new = model([symbol("a", 160), symbol("b", 8)], stack=figure(80, "bounded"))
        self.result = diff.compare(old, new)

    def test_the_terminal_text_is_plain_ascii(self):
        text = diff.format_diff(self.result)
        text.encode("ascii")
        self.assertIn("+60", text)
        self.assertIn("<= 80", text)

    def test_the_comment_starts_with_a_marker_so_a_workflow_can_update_it(self):
        text = diff.format_markdown(self.result)
        self.assertEqual(text.splitlines()[0], "<!-- bytebudget-diff -->")
        self.assertIn("| Flash |", text)
        self.assertIn("(at most)", text)
        self.assertIn("<details>", text)

    def test_table_cells_survive_pipes_and_backticks_in_a_string(self):
        text = diff.format_markdown(self.result)
        row = next(line for line in text.splitlines() if "a\\|b" in line)
        self.assertNotIn("`c", row.replace("'c", ""))
        self.assertEqual(row.count("|") - row.count("\\|"), 6)

    def test_the_list_is_cut_at_top(self):
        old = model([symbol(f"f{i}", 10) for i in range(30)])
        new = model([symbol(f"f{i}", 10 + i + 1) for i in range(30)])
        text = diff.format_diff(diff.compare(old, new), top=5)
        self.assertIn("and 25 smaller changes", text)

    def test_an_unchanged_build_says_so(self):
        same = model([symbol("a", 10)])
        self.assertIn("No symbol changed size", diff.format_diff(diff.compare(same, same)))


@unittest.skipUnless(shutil.which("sdcc"), "sdcc is not installed")
class RealBuilds(unittest.TestCase):
    """Two real SDCC builds, so a change in SDCC's naming would show up here."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.paths = {}
        for name, source in (("old", OLD_C), ("new", NEW_C)):
            folder = Path(cls.folder.name) / name
            folder.mkdir()
            (folder / "fw.c").write_text(source)
            subprocess.run(["sdcc", "-mstm8", "--opt-code-size", "fw.c", "-o", "fw.ihx"],
                           cwd=folder, check=True, capture_output=True)
            cls.paths[name] = folder / "fw.map"
        cls.old = build_model(cls.paths["old"], with_asm=False)
        cls.new = build_model(cls.paths["new"], with_asm=False)
        cls.result = diff.compare(cls.old, cls.new)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def rows(self):
        return {(r["scope"], r["name"], r["kind"]): r for r in self.result["symbols"]}

    def test_the_totals_are_the_linker_totals(self):
        self.assertEqual(self.result["flash"]["delta"], self.new["totals"]["flash"] - self.old["totals"]["flash"])
        self.assertEqual(self.result["ram"]["delta"], self.new["totals"]["ram"] - self.old["totals"]["ram"])
        self.assertGreater(self.result["flash"]["delta"], 1000)

    def test_the_symbol_changes_add_up_to_the_flash_change(self):
        flash = sum(r["delta"] for r in self.result["symbols"] if r["region"] == "flash")
        self.assertEqual(flash, self.result["flash"]["delta"])
        ram = sum(r["delta"] for r in self.result["symbols"] if r["region"] == "ram")
        self.assertEqual(ram, self.result["ram"]["delta"])

    def test_printf_arrives_as_runtime_library(self):
        added = {name for (_, name, _), r in self.rows().items()
                 if r["status"] == "added" and r["origin"] == "library"}
        self.assertIn("printf", added)
        self.assertIn("_print_format", added)
        self.assertGreater(self.result["by_origin"]["library"]["delta"], 1000)

    def test_a_bigger_array_is_a_grown_variable(self):
        row = self.rows()[(None, "buffer", "variable")]
        self.assertEqual((row["status"], row["old"], row["new"]), ("grown", 16, 48))

    def test_strings_are_matched_by_their_text(self):
        strings = {r["text"]: r["status"] for r in self.result["symbols"] if r["text"] is not None}
        self.assertEqual(strings.get("zero"), "added")
        self.assertNotIn("alpha", strings)
        self.assertNotIn("beta", strings)

    def test_a_local_static_is_not_reported_when_only_its_suffix_changed(self):
        scopes = {(r["scope"], r["name"]) for r in self.result["symbols"] if r["scope"]}
        self.assertIn(("extra", "calls"), scopes)
        self.assertNotIn(("blink", "ticks"), scopes)

    def test_an_exact_stack_and_a_bound_do_not_give_a_number(self):
        stack = self.result["stack"]
        self.assertEqual((stack["old_status"], stack["new_status"]), ("exact", "bounded"))
        self.assertFalse(stack["exact"])
        self.assertEqual(stack["most"], stack["new"] - stack["old"])
        self.assertIsNone(stack["least"])

    def test_a_build_compared_with_itself_has_no_changes(self):
        same = diff.compare(self.new, self.new)
        self.assertEqual(same["symbols"], [])
        self.assertEqual((same["flash"]["delta"], same["ram"]["delta"]), (0, 0))

    def test_reversing_the_builds_reverses_every_delta(self):
        back = diff.compare(self.new, self.old)
        self.assertEqual(back["flash"]["delta"], -self.result["flash"]["delta"])
        self.assertEqual(sorted(r["delta"] for r in back["symbols"]),
                         sorted(-r["delta"] for r in self.result["symbols"]))

    def test_the_new_unproven_stack_is_a_new_finding(self):
        self.assertTrue(any("upper bound" in f["text"] for f in self.result["findings"]["new"]))


@unittest.skipUnless(shutil.which("sdcc"), "sdcc is not installed")
class CommandLine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        RealBuilds.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["diff", str(self.paths["old"]), str(self.paths["new"]), *args])
        return code, out.getvalue(), err.getvalue()

    def test_it_prints_the_comparison(self):
        code, out, _ = self.run_cli("--chip", "stm8s103f3")
        self.assertEqual(code, 0)
        self.assertIn("FLASH", out)
        self.assertIn("_print_format", out)
        self.assertIn("% of 8,192", out)

    def test_it_writes_markdown_and_json(self):
        md, js = Path(self.folder.name) / "c.md", Path(self.folder.name) / "c.json"
        code, _, _ = self.run_cli("--markdown", str(md), "--json", str(js))
        self.assertEqual(code, 0)
        self.assertTrue(md.read_text(encoding="utf-8").startswith("<!-- bytebudget-diff -->"))
        data = json.loads(js.read_text(encoding="utf-8"))
        self.assertEqual(data["flash"]["delta"], self.result["flash"]["delta"])

    def test_a_growth_budget_fails_the_run(self):
        code, _, err = self.run_cli("--fail-flash-growth", "500")
        self.assertEqual(code, 1)
        self.assertIn("flash grew by", err)
        self.assertEqual(self.run_cli("--fail-flash-growth", "5000")[0], 0)
        self.assertEqual(self.run_cli("--fail-ram-growth", "10")[0], 1)

    def test_a_build_that_no_longer_fits_fails_the_run(self):
        code, _, _ = self.run_cli("--flash-size", "1000", "--ram-size", "1024")
        self.assertEqual(code, 1)

    def test_a_missing_file_is_an_input_error(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["diff", "nope.map", str(self.paths["new"])])
        self.assertEqual(code, 2)
        self.assertIn("old build", err.getvalue())

    def test_the_single_map_form_still_works(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main([str(self.paths["new"])])
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
