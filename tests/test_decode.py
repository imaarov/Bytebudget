"""Check the decoder against SDCC's simulator (uCsim), opcode by opcode."""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from bytebudget.decode import TABLES, decode

from .helpers import SIMULATOR, write_ihx

SLOT = 8
BASE = 0x8000
FILL = [0x12, 0x34, 0x56, 0x07]

# Slots where uCsim 0.6.4 gives another length than PM0044. SDCC's assembler
# agrees with PM0044 for A7, 72B2, 72F2 and 72F9 (checked by AgainstAssembler);
# the rest are indirect forms that SDCC does not emit, so they rest on PM0044.
UCSIM_DIFFERS = {
    (None, 0xA7), (0x72, 0xB2), (0x72, 0xF2), (0x72, 0xF9), (0x91, 0xCE),
    (0x91, 0xCF), (0x91, 0xDE), (0x91, 0xDF), (0x92, 0xBC), (0x92, 0xBD),
}


def all_opcodes():
    for prefix in (None, 0x72, 0x90, 0x91, 0x92):
        for opcode in range(256):
            if prefix is None and opcode in TABLES:
                continue  # a prefix on its own is not an instruction
            yield prefix, opcode


def ucsim_lengths(image: bytes, addresses):
    """Length of the instruction uCsim sees at each address."""
    with tempfile.TemporaryDirectory() as folder:
        ihx = Path(folder) / "all.ihx"
        write_ihx(ihx, image, BASE)
        script = f'file "{ihx}"\n'
        script += "".join(f"dc 0x{a:x} 0x{a + 5:x}\n" for a in addresses)
        out = subprocess.run(
            [SIMULATOR, "-t", "STM8S208", "-b"], input=script + "quit\n",
            capture_output=True, text=True, timeout=120,
        ).stdout
    # uCsim echoes the commands into the same stream, so lines are not anchored.
    seen = [int(a, 16) for a in re.findall(r"0x0([0-9a-f]{4}) +(?:[?*] +)?[0-9a-f]{2} ", out)]
    lengths, position = {}, 0
    for address in addresses:
        position = seen.index(address, position)
        lengths[address] = seen[position + 1] - address
    return lengths


@unittest.skipUnless(SIMULATOR, "uCsim (sstm8) is not installed")
class AgainstUcsim(unittest.TestCase):
    def test_every_legal_opcode_has_the_same_length(self):
        image, slots = bytearray(), []
        for prefix, opcode in all_opcodes():
            code = ([prefix] if prefix else []) + [opcode] + FILL
            slots.append((BASE + len(image), prefix, opcode))
            image += bytes(code[:SLOT]).ljust(SLOT, b"\x9d")
        expected = ucsim_lengths(bytes(image), [a for a, _, _ in slots])

        def read(address):
            offset = address - BASE
            return image[offset] if 0 <= offset < len(image) else None

        wrong = []
        for address, prefix, opcode in slots:
            insn = decode(read, address)
            if (insn and insn.length != expected[address]
                    and (prefix, opcode) not in UCSIM_DIFFERS):
                wrong.append((prefix and hex(prefix), hex(opcode), insn.mnemonic,
                              insn.length, expected[address]))
        self.assertEqual(wrong, [], "(prefix, opcode, mnemonic, ours, uCsim)")

# The assembler accepts other spellings of a few conditions.
ALIASES = {"jrt": "jra", "jruge": "jrnc", "jrult": "jrc"}

# "      000008 72 B2 12 34      [ 2]    4 \tsubw y, 0x1234"
LISTED = re.compile(
    r"^\s+([0-9A-F]{6}) ((?:[0-9A-F]{2} )+)\s*\[\s*\d+\]\s+\d+\s+([a-z]+)", re.M
)


def check_listing(test, text: str) -> int:
    """Every instruction in an assembler listing must decode the same way."""
    count = 0
    for address, raw, mnemonic in LISTED.findall(text):
        address, raw = int(address, 16), bytes.fromhex(raw)

        def read(a, address=address, raw=raw):
            # Listings show unresolved operands, the length is what matters.
            return raw[a - address] if 0 <= a - address < len(raw) else None

        insn = decode(read, address)
        test.assertIsNotNone(insn, f"{mnemonic} {raw.hex()}")
        test.assertEqual(
            (insn.mnemonic, insn.length), (ALIASES.get(mnemonic, mnemonic), len(raw)),
            raw.hex(),
        )
        count += 1
    return count


@unittest.skipUnless(shutil.which("sdasstm8"), "sdasstm8 is not installed")
class AgainstAssembler(unittest.TestCase):
    def test_broad_list_of_instruction_forms(self):
        source = Path(__file__).parent / "asm" / "all_forms.s"
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(source, Path(folder) / "forms.s")
            subprocess.run(["sdasstm8", "-l", "-o", "forms.rel", "forms.s"],
                           cwd=folder, check=True, capture_output=True)
            checked = check_listing(self, (Path(folder) / "forms.lst").read_text())
        self.assertGreater(checked, 400)


if __name__ == "__main__":
    unittest.main()
