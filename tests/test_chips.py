import unittest

from bytebudget.chips import CHIPS, find_chip


class Chips(unittest.TestCase):
    def test_the_chip_this_project_was_built_for(self):
        chip = find_chip("stm8s103f3")
        self.assertEqual((chip.flash, chip.ram), (8192, 1024))

    def test_ordering_codes_find_their_chip(self):
        self.assertEqual(find_chip("STM8S103F3P6").name, "STM8S103F3")
        self.assertEqual(find_chip(" stm8s208cbt6 ").name, "STM8S208CB")

    def test_unknown_chips_are_not_guessed(self):
        self.assertIsNone(find_chip("STM8S105C6"))
        self.assertIsNone(find_chip("STM32F103"))

    def test_every_entry_says_where_it_comes_from(self):
        for chip in CHIPS.values():
            self.assertIn("datasheet", chip.source)
            self.assertEqual(chip.flash % 1024 + chip.ram % 1024, 0)


if __name__ == "__main__":
    unittest.main()
