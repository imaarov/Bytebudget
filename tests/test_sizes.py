import unittest

from bytebudget.parse_map import Area, Symbol
from bytebudget.sizes import NO_LABEL, analyze, split_area

from .helpers import FIXTURES, ihx_bytes


class SplitArea(unittest.TestCase):
    area = Area("CODE", 0x8000, 20)

    def test_size_is_distance_to_next_symbol(self):
        entries = split_area(
            self.area, [Symbol("_b", 0x8006), Symbol("_a", 0x8000)]
        )
        self.assertEqual([(e.name, e.size) for e in entries], [("_a", 6), ("_b", 14)])

    def test_bytes_before_first_label_are_not_lost(self):
        entries = split_area(self.area, [Symbol("_a", 0x8005)])
        self.assertEqual([(e.name, e.size) for e in entries], [(NO_LABEL, 5), ("_a", 15)])

    def test_area_without_symbols(self):
        entries = split_area(self.area, [])
        self.assertEqual([(e.name, e.size) for e in entries], [(NO_LABEL, 20)])

    def test_first_symbol_at_an_address_wins(self):
        symbols = [Symbol("_full_name", 0x8000), Symbol("_full_na", 0x8000)]
        self.assertEqual(split_area(self.area, symbols)[0].name, "_full_name")

    def test_entries_know_their_address(self):
        entries = split_area(self.area, [Symbol("_a", 0x8005)])
        self.assertEqual([e.address for e in entries], [0x8000, 0x8005])

    def test_symbols_outside_the_area_are_ignored(self):
        entries = split_area(self.area, [Symbol("_a", 0x8000), Symbol("_x", 0x8014)])
        self.assertEqual([e.name for e in entries], ["_a"])


class RealBuilds(unittest.TestCase):
    def test_flash_total_equals_the_hex_file(self):
        for name in ("probe", "longnames"):
            with self.subTest(name):
                usage = analyze(FIXTURES / name / "fw.map")
                self.assertEqual(usage.flash_total, ihx_bytes(FIXTURES / name / "fw.ihx"))
                self.assertEqual(usage.warnings, [])

    def test_static_and_library_functions_are_found(self):
        usage = analyze(FIXTURES / "probe" / "fw.map")
        flash = {e.name: e for e in usage.flash}
        self.assertEqual(flash["_helper"].size, 9)  # static: only in the .rst
        self.assertEqual(flash["_helper"].module, "drv")
        self.assertEqual(flash["__mullong"].size, 124)  # library: only in the .map

    def test_ram(self):
        usage = analyze(FIXTURES / "probe" / "fw.map")
        self.assertEqual(
            {e.name: e.size for e in usage.ram},
            {"_out": 4, "_buf": 16, "_counter": 2},
        )

    def test_names_cut_by_the_map_are_recovered(self):
        usage = analyze(FIXTURES / "longnames" / "fw.map")
        names = [e.name for e in usage.flash]
        self.assertIn(
            "_this_is_a_really_long_function_name_that_goes_past_"
            "the_map_column_width_limit_ok",
            names,
        )


if __name__ == "__main__":
    unittest.main()
