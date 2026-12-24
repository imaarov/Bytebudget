"""A function pointer passed as two pushed bytes, as SDCC 4.0 passes printf's output routine."""

import tempfile
import unittest
from pathlib import Path

from bytebudget.image import Image
from bytebudget.sizes import Entry
from bytebudget.stack import Analyzer

from .helpers import write_ihx


class BytePairPointers(unittest.TestCase):
    def pushed(self, code: list[int]) -> set[int]:
        # 0x8000: the code under test. 0x8020: a routine with no linker symbol, after a ret.
        data = bytearray(64)
        data[:len(code)] = bytes(code)
        data[0x1F] = 0x81                      # ret
        data[0x20] = 0x81
        data[0x30] = 0x81
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.ihx"
            write_ihx(path, bytes(data), 0x8000)
            analyzer = Analyzer(Image.from_file(path), [Entry("_f", 64, "CODE", None, 0x8000)])
        return analyzer._pushed_addresses(analyzer.unit(0x8000))

    def test_low_then_high_before_a_call(self):
        # push #0x20 ; push #0x80 ; call 0x8030 ; ret
        self.assertEqual(self.pushed([0x4B, 0x20, 0x4B, 0x80, 0xCD, 0x80, 0x30, 0x81]), {0x8020})

    def test_an_address_that_does_not_start_a_function_is_not_a_pointer(self):
        self.assertEqual(self.pushed([0x4B, 0x24, 0x4B, 0x80, 0xCD, 0x80, 0x30, 0x81]), set())

    def test_two_pushes_without_a_call_are_just_bytes(self):
        self.assertEqual(self.pushed([0x4B, 0x20, 0x4B, 0x80, 0x5B, 0x02, 0x81]), set())


if __name__ == "__main__":
    unittest.main()
