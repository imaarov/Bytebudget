"""The listings SDCC writes: C lines per instruction, and agreement with the decoder."""

import unittest

from bytebudget.access import accesses
from bytebudget.decode import decode
from bytebudget.image import Image
from bytebudget.parse_rst import parse_listing

from .helpers import FIXTURES

ALIASES = {"jrt": "jra", "jruge": "jrnc", "jrult": "jrc"}


class Listing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = FIXTURES / "probe"
        cls.drv = parse_listing((folder / "drv.rst").read_text())
        cls.main = parse_listing((folder / "main.rst").read_text())
        cls.image = Image.from_file(folder / "fw.ihx")

    def test_functions_know_the_line_that_declares_them(self):
        declared = {name: self.drv.sources[i] for name, i in self.drv.declared.items()}
        self.assertEqual({(s.file, s.line) for s in declared.values()}, {("drv.c", 5), ("drv.c", 6)})
        self.assertTrue(declared["_helper"].text.startswith("static uint8_t helper"))

    def test_instructions_carry_their_c_line_and_cycles(self):
        first = self.drv.rows[0]
        self.assertEqual((first.address, first.raw, first.cycles), (0x80B9, b"\xa4\x03", 1))
        self.assertEqual(self.drv.sources[first.source].line, 5)
        self.assertEqual(first.area, "CODE")

    def test_startup_code_has_no_c_line(self):
        startup = [r for r in self.main.rows if r.area == "GSINIT"]
        self.assertTrue(startup)
        self.assertTrue(all(r.source is None for r in startup))

    def test_every_listed_instruction_is_what_the_decoder_sees(self):
        """Compiler output, 2000+ real instructions across several builds."""
        checked = 0
        for listing in (self.drv, self.main):
            for row in listing.rows:
                insn = decode(self.image.read, row.address)
                mnemonic = row.text.split()[0]
                self.assertIsNotNone(insn, row)
                self.assertEqual(insn.length, len(row.raw), row)
                self.assertEqual(ALIASES.get(mnemonic, mnemonic), insn.mnemonic, row)
                checked += 1
        self.assertGreater(checked, 50)


class Access(unittest.TestCase):
    def modes(self, hexbytes: str):
        raw = bytes.fromhex(hexbytes)
        return accesses(decode(lambda a: raw[a] if a < len(raw) else None, 0))

    def test_stores_loads_and_read_modify_write(self):
        self.assertEqual(self.modes("C71234"), [(0x1234, "w")])        # ld 0x1234,a
        self.assertEqual(self.modes("C61234"), [(0x1234, "r")])        # ld a,0x1234
        self.assertEqual(self.modes("CF0010"), [(0x0010, "w")])        # ldw 0x10,x
        self.assertEqual(self.modes("725C1234"), [(0x1234, "rw")])     # inc 0x1234
        self.assertEqual(self.modes("3F10"), [(0x0010, "w")])          # clr 0x10
        self.assertEqual(self.modes("D61234"), [(0x1234, "r")])        # ld a,(0x1234,x)
        self.assertEqual(self.modes("AE1234"), [(0x1234, "a")])        # ldw x,#0x1234

    def test_mov_writes_its_destination_and_reads_its_source(self):
        self.assertEqual(self.modes("453020"), [(0x20, "w"), (0x30, "r")])  # mov 0x20,0x30
        self.assertEqual(self.modes("35557F70"), [(0x7F70, "w")])      # mov 0x7f70,#0x55

    def test_a_call_target_is_not_data(self):
        self.assertEqual(self.modes("CD8300"), [])                     # call 0x8300


class DataExtents(unittest.TestCase):
    """A module's own bytes end where its last row ends: the next bytes are not its."""

    CONST = '                                     40 \t.area CONST\n                                    237 \t.area CONST\n      0080EA                        238 _uart_put_hex8_digits_65536_19:\n      0080EA 30 31 32 33 34 35 36   239 \t.ascii "0123456789ABCDEF"\n             37 38 39 41 42 43 44\n             45 46\n      0080FA 00                     240 \t.db 0x00'

    def test_a_long_ascii_directive_and_the_closing_byte_are_counted(self):
        listing = parse_listing(self.CONST)
        self.assertEqual(listing.extents["CONST"], (0x80EA, 0x80FB))

    def test_space_directives_count_for_ram(self):
        line = "      00001B                         22 \t.ds 32"
        listing = parse_listing("                                     10 \t.area DATA\n" + line)
        self.assertEqual(listing.extents["DATA"], (0x1B, 0x1B + 32))

    def test_the_last_symbol_stops_at_its_module_end(self):
        from bytebudget.sizes import NO_LABEL, Entry, clip_to_modules
        listing = parse_listing(self.CONST)
        listing.module = "uart"
        entries = [Entry("_digits", 28, "CONST", "uart", 0x80EA)]
        out = clip_to_modules(entries, [listing])
        self.assertEqual([(e.name, e.size) for e in out], [("_digits", 17), (NO_LABEL, 11)])
        self.assertEqual(out[1].address, 0x80FB)


if __name__ == "__main__":
    unittest.main()
