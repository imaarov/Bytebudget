import unittest

from bytebudget.image import Image

from .helpers import FIXTURES, ihx_bytes


class ImageTests(unittest.TestCase):
    def test_reads_the_fixture_and_counts_every_byte(self):
        path = FIXTURES / "probe" / "fw.ihx"
        image = Image.from_file(path)
        self.assertEqual(len(image), ihx_bytes(path))
        self.assertEqual(image.read(0x8000), 0x82)  # int (reset vector)
        self.assertEqual(image.word(0x8001), 0x0080)

    def test_missing_address(self):
        self.assertIsNone(Image().read(0x8000))
        self.assertIsNone(Image({0x8000: 1}).word(0x8000))

    def test_bad_checksum_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "checksum"):
            Image.from_ihx(":0100000012ED00\n:00000001FF\n".replace("ED00", "EE"))

    def test_extended_linear_address(self):
        text = ":020000040001F9\n:0100000042BD\n:00000001FF\n"
        self.assertEqual(Image.from_ihx(text).read(0x10000), 0x42)

    def test_not_hex(self):
        with self.assertRaises(ValueError):
            Image.from_ihx("hello")


if __name__ == "__main__":
    unittest.main()
