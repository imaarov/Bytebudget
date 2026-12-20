"""The firmware as it is flashed: bytes by address, read from the .ihx file."""

from __future__ import annotations

from pathlib import Path


class Image:
    def __init__(self, data: dict[int, int] | None = None):
        self.data: dict[int, int] = data or {}

    @classmethod
    def from_ihx(cls, text: str) -> "Image":
        """Parse Intel HEX. Checks every record's checksum."""
        data: dict[int, int] = {}
        base = 0
        for number, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            if not line.startswith(":"):
                raise ValueError(f"line {number}: not an Intel HEX record")
            try:
                raw = bytes.fromhex(line[1:])
            except ValueError:
                raise ValueError(f"line {number}: not hexadecimal") from None
            if len(raw) < 5 or len(raw) != raw[0] + 5:
                raise ValueError(f"line {number}: wrong record length")
            if sum(raw) & 0xFF:
                raise ValueError(f"line {number}: checksum mismatch")
            length, kind = raw[0], raw[3]
            address = raw[1] << 8 | raw[2]
            payload = raw[4:4 + length]
            if kind == 0x00:
                for offset, byte in enumerate(payload):
                    data[base + address + offset] = byte
            elif kind == 0x01:
                break
            elif kind == 0x02:
                base = (payload[0] << 8 | payload[1]) << 4
            elif kind == 0x04:
                base = (payload[0] << 8 | payload[1]) << 16
        return cls(data)

    @classmethod
    def from_file(cls, path: Path) -> "Image":
        return cls.from_ihx(path.read_text(errors="replace"))

    def read(self, address: int) -> int | None:
        return self.data.get(address)

    def word(self, address: int) -> int | None:
        high, low = self.data.get(address), self.data.get(address + 1)
        return None if high is None or low is None else high << 8 | low

    def __len__(self) -> int:
        return len(self.data)
