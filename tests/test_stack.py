"""Worst-case stack analysis: hand-checked numbers and hand-made machine code."""

import unittest
from pathlib import Path

from bytebudget.image import Image
from bytebudget.sizes import Entry, analyze
from bytebudget.stack import Analyzer, analyze_stack

from .helpers import FIXTURES

MAIN, ISR, B = 0x8100, 0x8200, 0x8300


def build(**code):
    """An image from raw machine code. Names: main, isr, isr2, b. Each gets its own page."""
    where = {"main": 0x8100, "isr": 0x8200, "b": 0x8300, "isr2": 0x8400}
    data, entries = {}, []
    for name, raw in code.items():
        if name == "vectors":
            for offset, byte in enumerate(raw):
                data[0x8000 + offset] = byte
            continue
        for offset, byte in enumerate(raw):
            data[where[name] + offset] = byte
        entries.append(Entry("_" + name, 0x100, "CODE", "t", where[name]))
    return Image(data), entries


def vectors(slots):
    """A vector table from {slot: address}, as SDCC writes it (0 = unused)."""
    table = bytearray()
    for slot in range(max(slots, default=0) + 1):
        target = slots.get(slot, 0)
        table += bytes([0x82, target >> 16, target >> 8 & 0xFF, target & 0xFF])
    return bytes(table)


def need(**code):
    image, entries = build(**code)
    analyzer = Analyzer(image, entries)
    analyzer.discover([MAIN])
    return analyzer.need(MAIN), analyzer


class ProbeFirmware(unittest.TestCase):
    """tests/fixtures/probe, worked out by hand from its disassembly.

    main: pushw x, pushw x (4 bytes) + call (2) -> scale
    scale: sub sp,#4 + four pushw (12 bytes) + call (2) -> __mullong, which uses 4
           = 18; it also calls _helper at depth 4: 4 + 2 + 0
    main = 4 + 2 + 18 = 24. The timer interrupt only has the 9 bytes the CPU pushes.
    """

    @classmethod
    def setUpClass(cls):
        folder = FIXTURES / "probe"
        usage = analyze(folder / "fw.map")
        cls.report = analyze_stack(Image.from_file(folder / "fw.ihx"), usage.flash)

    def test_numbers_match_the_hand_calculation(self):
        r = self.report
        self.assertEqual(r.main.need, 24)
        self.assertEqual([(i.name, i.irq, i.total) for i in r.interrupts], [("_tim_isr", 23, 9)])
        self.assertEqual((r.total, r.status, r.nesting), (33, "exact", "none"))

    def test_the_chain_names_the_worst_path(self):
        names = [unit.name for unit, _ in self.report.chain(self.report.reset)]
        self.assertEqual(names[-3:], ["_main", "_scale", "__mullong"])


class Calls(unittest.TestCase):
    def test_skip_idiom_jrf_never_jumps(self):
        # 21 7E = jrf: SDCC uses it to skip a byte. It must not count as a jump.
        result, _ = need(main=bytes.fromhex("217E81"))
        self.assertEqual((result.need, result.status), (0, "exact"))

    def test_callee_that_drops_its_own_arguments(self):
        # caller pushes 4 bytes; b: ldw x,(1,sp); addw sp,#6; jp (x)
        main = bytes.fromhex("4B014B014B014B01" "CD8300" "81")
        b = bytes.fromhex("1E01" "5B06" "FC")
        result, analyzer = need(main=main, b=b)
        self.assertEqual((result.need, result.status), (6, "exact"))
        self.assertEqual(analyzer.unit(MAIN).net, 0)
        self.assertEqual(analyzer.unit(B).net, -4)

    def test_return_through_a_popped_address(self):
        # caller pushes 2 bytes; b: popw y; addw sp,#2; jp (y)
        main = bytes.fromhex("89" "CD8300" "81")
        b = bytes.fromhex("9085" "5B02" "90FC")
        result, analyzer = need(main=main, b=b)
        self.assertEqual((result.need, result.status), (4, "exact"))
        self.assertEqual(analyzer.unit(B).net, -2)

    def test_function_pointer_makes_the_result_a_bound(self):
        # ldw x,#_b ; call (x): b needs 5 (sub sp,#5), the call 2
        main = bytes.fromhex("AE8300" "FD" "81")
        b = bytes.fromhex("5205" "5B05" "81")
        result, analyzer = need(main=main, b=b)
        self.assertEqual((result.need, result.status), (7, "bounded"))
        self.assertEqual(result.step[1], B)  # the call that sets the maximum goes to b

    def test_indirect_call_without_any_known_target_is_partial(self):
        result, _ = need(main=bytes.fromhex("AE0100" "FD" "81"))
        self.assertEqual(result.status, "partial")
        self.assertIn("indirect_call", {p.code for _, p in result.problems})

    def test_far_call_through_retf(self):
        # SDCC large model: push the 3 bytes to return to, then the 3 bytes of the
        # function, then retf. Here: return to 0x810C, function at 0x8300.
        # The six pushed bytes are the deepest point, and b adds nothing on top.
        main = bytes.fromhex("4B0C4B814B00" "AE8300" "89" "88" "87" "81")
        b = bytes.fromhex("87")
        result, analyzer = need(main=main, b=b)
        self.assertEqual((result.need, result.status), (6, "bounded"))
        self.assertEqual(analyzer.unit(MAIN).net, 0)
        self.assertNotIn(0x810C, analyzer._pointers)  # a place to come back to

    def test_recursion_is_reported_and_not_looped_on(self):
        # main: call main
        result, _ = need(main=bytes.fromhex("CD8100" "81"))
        self.assertEqual(result.status, "partial")
        self.assertIn("recursion", {p.code for _, p in result.problems})

    def test_branches_that_disagree_about_the_depth_are_reported(self):
        # tnz a ; jreq +1 ; push a ; ret
        result, _ = need(main=bytes.fromhex("4D" "2701" "88" "81"))
        codes = {p.code for _, p in result.problems}
        self.assertEqual(result.status, "partial")
        self.assertIn("inconsistent_depth", codes)

    def test_loading_the_stack_pointer_is_reported(self):
        result, _ = need(main=bytes.fromhex("94" "81"))  # ldw sp,x ; ret
        self.assertEqual(result.status, "partial")
        self.assertIn("sp_load", {p.code for _, p in result.problems})

    def test_bytes_that_are_no_instruction_are_reported(self):
        result, _ = need(main=bytes.fromhex("75"))  # not an STM8 opcode
        self.assertEqual(result.status, "partial")
        self.assertIn("undecodable", {p.code for _, p in result.problems})


class Interrupts(unittest.TestCase):
    """Slot 0 is reset, slot 1 TRAP, slot 2 TLI, and IRQn is slot n + 2."""

    def report(self, **code):
        image, entries = build(**code)
        return analyze_stack(image, entries)

    def test_one_handler_adds_the_nine_bytes_the_cpu_pushes(self):
        r = self.report(vectors=vectors_for(irq={3: ISR}), main=bytes.fromhex("20FE"),
                        isr=bytes.fromhex("80"))
        self.assertEqual((r.total, r.nesting, r.status), (9, "none", "exact"))

    def test_without_nesting_only_the_deepest_handler_counts(self):
        # isr needs 4 (sub sp,#4), isr2 needs 6
        r = self.report(vectors=vectors_for(irq={3: ISR, 4: 0x8400}), main=bytes.fromhex("20FE"),
                        isr=bytes.fromhex("5204" "5B04" "80"), isr2=bytes.fromhex("5206" "5B06" "80"))
        self.assertEqual((r.total, r.nesting), (9 + 6, "none"))

    def test_rim_inside_a_handler_allows_nesting_so_all_handlers_add_up(self):
        r = self.report(vectors=vectors_for(irq={3: ISR, 4: 0x8400}), main=bytes.fromhex("20FE"),
                        isr=bytes.fromhex("9A" "5204" "5B04" "80"),
                        isr2=bytes.fromhex("5206" "5B06" "80"))
        self.assertEqual((r.total, r.nesting, r.status), ((9 + 4) + (9 + 6), "possible", "bounded"))
        self.assertEqual([p.code for p in r.nesting_reasons], ["rim_in_handler"])

    def test_writing_a_priority_register_allows_nesting(self):
        # mov 0x7F70,#0x55 in main
        r = self.report(vectors=vectors_for(irq={3: ISR}),
                        main=bytes.fromhex("35557F70" "20FE"), isr=bytes.fromhex("80"))
        self.assertEqual(r.nesting, "possible")
        self.assertEqual([p.code for p in r.nesting_reasons], ["priority_register_written"])

    def test_reading_a_priority_register_does_not(self):
        r = self.report(vectors=vectors_for(irq={3: ISR}),
                        main=bytes.fromhex("C67F70" "20FE"), isr=bytes.fromhex("80"))
        self.assertEqual(r.nesting, "none")

    def test_the_trap_instruction_is_a_call_with_the_nine_byte_frame(self):
        # main: trap ; jra . ;  TRAP handler needs 3
        r = self.report(vectors=vectors_for(trap=ISR), main=bytes.fromhex("83" "20FE"),
                        isr=bytes.fromhex("5203" "5B03" "80"))
        self.assertEqual((r.main.need, r.total), (9 + 3, 9 + 3))

    def test_trap_with_no_handler_is_reported(self):
        r = self.report(vectors=vectors_for(), main=bytes.fromhex("83" "20FE"))
        self.assertEqual(r.status, "partial")

    def test_tli_can_arrive_during_any_handler(self):
        r = self.report(vectors=vectors_for(irq={3: ISR}, tli=0x8400), main=bytes.fromhex("20FE"),
                        isr=bytes.fromhex("5204" "5B04" "80"), isr2=bytes.fromhex("5206" "5B06" "80"))
        self.assertEqual(r.total, (9 + 4) + (9 + 6))


def vectors_for(irq=None, trap=0, tli=0):
    """Reset -> main, then TRAP, TLI and IRQ slots (IRQn is slot n + 2)."""
    slots = {0: MAIN, 1: trap, 2: tli}
    slots.update({n + 2: target for n, target in (irq or {}).items()})
    return vectors(slots)


if __name__ == "__main__":
    unittest.main()
