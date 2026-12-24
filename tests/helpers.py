import shutil
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"
# The STM8 simulator: "sstm8" up to SDCC 4.4, "ucsim_stm8" in SDCC 4.5.
SIMULATOR = shutil.which("sstm8") or shutil.which("ucsim_stm8")


def ihx_bytes(path: Path) -> int:
    """Count the data bytes of an Intel HEX file: what really gets flashed.

    Each record is ":LLAAAATT..." where LL is the length and TT the type
    (00 = data).
    """
    records = path.read_text().split()
    return sum(int(r[1:3], 16) for r in records if r[7:9] == "00")


def write_ihx(path: Path, data: bytes, base: int) -> None:
    lines = []
    for offset in range(0, len(data), 32):
        chunk, address = data[offset:offset + 32], base + offset
        record = [len(chunk), address >> 8 & 0xFF, address & 0xFF, 0, *chunk]
        lines.append(":" + "".join(f"{b:02X}" for b in record)
                     + f"{-sum(record) & 0xFF:02X}")
    path.write_text("\n".join(lines + [":00000001FF"]) + "\n")
