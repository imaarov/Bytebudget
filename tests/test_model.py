"""The model: what the terminal and HTML reports are built from."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from bytebudget.chips import find_chip
from bytebudget.model import build_model

from .helpers import FIXTURES

MAP = FIXTURES / "probe" / "fw.map"
STACKPROGS = Path(__file__).parent / "stackprogs"


def by_name(model):
    return {s["name"]: s for s in model["symbols"]}


class Probe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = build_model(MAP, chip=find_chip("stm8s103f3"))
        cls.sym = by_name(cls.model)

    def test_it_is_plain_json(self):
        self.assertEqual(json.loads(json.dumps(self.model))["schema"], 1)

    def test_names_are_the_c_names(self):
        self.assertIn("scale", self.sym)
        self.assertEqual(self.sym["scale"]["label"], "_scale")
        self.assertIn("_mullong", self.sym)  # SDCC's underscore is dropped for library code too
        self.assertEqual(self.sym["_mullong"]["label"], "__mullong")  # the map's name is kept
        self.assertEqual(self.sym["_mullong"]["origin"], "library")

    def test_static_functions_and_where_they_are_declared(self):
        helper = self.sym["helper"]
        self.assertTrue(helper["static"])
        self.assertFalse(self.sym["scale"]["static"])
        source = self.model["sources"][helper["decl"]]
        self.assertEqual((source["file"], source["line"]), ("drv.c", 5))

    def test_who_touches_which_variable(self):
        out = self.sym["out"]["id"]
        self.assertEqual(dict(map(tuple, self.sym["tim_isr"]["touches"])), {out: 3})  # read+write
        self.assertEqual(dict(map(tuple, self.sym["helper"]["touches"])), {self.sym["table"]["id"]: 1})

    def test_calls_in_both_directions(self):
        self.assertEqual(self.sym["scale"]["calls"], [self.sym["helper"]["id"], self.sym["_mullong"]["id"]])
        self.assertEqual(self.sym["helper"]["called_by"], [self.sym["scale"]["id"]])
        self.assertEqual(self.sym["tim_isr"]["interrupt"], {"slot": 25, "irq": 23, "kind": "irq"})

    def test_stack_per_function_and_whole(self):
        self.assertEqual(self.sym["scale"]["stack"], {"own": 12, "need": 18, "status": "exact"})
        stack = self.model["stack"]
        self.assertEqual((stack["total"], stack["room"], stack["free"]), (33, 1001, 968))
        tower = stack["towers"][0]
        self.assertEqual(sum(l["frame"] + l["ret"] for l in tower["layers"]), tower["total"])

    def test_an_initial_value_is_tied_to_its_variable(self):
        counter = self.sym["counter"]  # two symbols share the name: the variable is in RAM
        variable = next(s for s in self.model["symbols"] if s["name"] == "counter" and s["region"] == "ram")
        initial = next(s for s in self.model["symbols"] if s["kind"] == "initial_values")
        self.assertEqual(initial["of"], variable["id"])
        self.assertEqual(variable["init_flash"], 2)

    def test_every_symbol_with_code_is_disassembled_to_its_exact_size(self):
        checked = 0
        for symbol in self.model["symbols"]:
            if "asm" in symbol:
                size = sum(len(row[1]) // 2 for row in symbol["asm"] if row[5] != "o")
                self.assertEqual(size, symbol["size"], symbol["name"])
                checked += 1
        self.assertGreater(checked, 8)

    def test_c_lines_add_up_to_the_function(self):
        scale = self.sym["scale"]
        self.assertEqual(sum(bytes_ for _, bytes_, _ in scale["lines"]), scale["size"])
        self.assertEqual(self.model["sources"][scale["lines"][0][0]]["line"], 6)

    def test_findings_know_the_chip(self):
        flash = next(i for i in self.model["insights"] if i["code"] == "flash_budget")
        self.assertEqual((flash["level"], flash["params"]["free"]), ("ok", 8192 - 367))

    def test_a_chip_that_is_too_small_is_an_error(self):
        model = build_model(MAP, flash_size=300, ram_size=50)
        levels = {i["code"]: i["level"] for i in model["insights"]}
        self.assertEqual((levels["flash_budget"], levels["ram_budget"]), ("error", "ok"))
        self.assertEqual(levels["stack_budget"], "error")  # 50 - 23 = 27 < 33

    def test_without_a_chip_nothing_is_invented(self):
        model = build_model(MAP)
        self.assertIsNone(model["chip"]["flash"])
        self.assertNotIn("flash_budget", {i["code"] for i in model["insights"]})
        self.assertIsNone(model["stack"]["room"])

    def test_without_the_ihx_the_stack_is_missing_not_guessed(self):
        with tempfile.TemporaryDirectory() as folder:
            for f in ("fw.map", "main.rst", "drv.rst"):
                shutil.copy(FIXTURES / "probe" / f, folder)
            model = build_model(Path(folder) / "fw.map")
        self.assertIsNone(model["stack"])
        self.assertTrue(any("stack" in w for w in model["warnings"]))
        self.assertNotIn("asm", by_name(model)["scale"])


@unittest.skipUnless(shutil.which("sdcc"), "needs SDCC")
class Unreferenced(unittest.TestCase):
    def test_a_function_nobody_reaches_is_found_and_pointer_targets_are_not(self):
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(STACKPROGS / "unused.c", folder)
            subprocess.run(["sdcc", "-mstm8", "--opt-code-size", "unused.c", "-o", "unused.ihx"],
                           cwd=folder, check=True, capture_output=True)
            model = build_model(Path(folder) / "unused.map", chip=find_chip("STM8S103F3"))
        reach = {s["name"]: s["reachable"] for s in model["symbols"] if s["kind"] == "function"}
        self.assertFalse(reach["never_called"])
        self.assertTrue(reach["by_pointer"])
        self.assertTrue(reach["plain"] and reach["main"])
        finding = next(i for i in model["insights"] if i["code"] == "unreferenced")
        self.assertEqual(finding["params"]["count"], 1)
        # it is still disassembled, so it can be inspected
        self.assertIn("asm", by_name(model)["never_called"])


@unittest.skipUnless(shutil.which("sdcc"), "needs SDCC")
class UnwiredInterrupt(unittest.TestCase):
    def build(self, folder, main_extra=""):
        for name in ("isr_main.c", "isr_other.c"):
            shutil.copy(STACKPROGS / name, folder)
        if main_extra:
            path = Path(folder) / "isr_main.c"
            path.write_text(path.read_text() + main_extra)
        run = lambda *args: subprocess.run(["sdcc", "-mstm8", *args], cwd=folder, check=True,
                                           capture_output=True)
        run("-c", "isr_main.c")
        run("-c", "isr_other.c")
        run("isr_main.rel", "isr_other.rel", "-o", "fw.ihx")
        return build_model(Path(folder) / "fw.map", chip=find_chip("STM8S103F3"))

    def test_a_handler_missing_from_the_vector_table_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            model = self.build(folder)
        finding = next(i for i in model["insights"] if i["code"] == "isr_unwired")
        self.assertEqual([model["symbols"][i]["name"] for i in finding["symbols"]], ["timer_isr"])
        self.assertNotIn("interrupt", by_name(model)["timer_isr"])
        self.assertNotIn("unreferenced", {i["code"] for i in model["insights"]})

    def test_declared_in_the_main_file_it_is_wired_and_the_warning_goes(self):
        with tempfile.TemporaryDirectory() as folder:
            model = self.build(folder, "void timer_isr(void) __interrupt(23);\n")
        self.assertNotIn("isr_unwired", {i["code"] for i in model["insights"]})
        self.assertEqual(by_name(model)["timer_isr"]["interrupt"]["irq"], 23)


class Origin(unittest.TestCase):
    def test_a_library_routine_with_a_module_name_is_still_library_code(self):
        from bytebudget.model import classify
        from bytebudget.parse_map import parse_map
        from bytebudget.sizes import Entry
        routine = Entry("__print_format", 1406, "CODE", "printf_large", 0x8541)
        mine = Entry("_main", 98, "CODE", "main", 0x8214)
        self.assertEqual(classify(routine, {"main", "uart"}), ("function", "library"))
        self.assertEqual(classify(mine, {"main", "uart"}), ("function", "user"))
        self.assertEqual(classify(routine), ("function", "user"))  # no list: a module name means yours
        text = "Files Linked                              [ module(s) ]\n\nbuild/main.rel                            [ main ]\n" \
               "build/two.rel                             [ two, three ]\n\n\nLibraries Linked                          [ object file ]\n\n"
        self.assertEqual(parse_map(text).modules, ["main", "two", "three"])


class StringsAndLocals(unittest.TestCase):
    def test_string_literal_text(self):
        from bytebudget.model import string_literal
        self.assertEqual(string_literal(b"ready\r\n\x00"), "ready\\r\\n")
        self.assertEqual(string_literal(b'say "x"\x00'), 'say \\"x\\"')
        self.assertIsNone(string_literal(b"a\x00b\x00"))   # two strings: not one literal
        self.assertIsNone(string_literal(b"abc"))            # no terminator
        self.assertIsNone(string_literal(b"\x01\x00"))       # not text


if __name__ == "__main__":
    unittest.main()
