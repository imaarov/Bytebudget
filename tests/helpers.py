from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"


def ihx_bytes(path: Path) -> int:
    """Count the data bytes of an Intel HEX file: what really gets flashed.

    Each record is ":LLAAAATT..." where LL is the length and TT the type
    (00 = data).
    """
    records = path.read_text().split()
    return sum(int(r[1:3], 16) for r in records if r[7:9] == "00")
