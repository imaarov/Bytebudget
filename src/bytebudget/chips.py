"""Flash and RAM sizes of chips, so a report can say how much is left.

Only values read from ST's datasheets are listed here. For any other chip, give the
sizes yourself (``--flash-size`` and ``--ram-size``) instead of trusting a guess.

On all of these the stack starts at the end of RAM and grows down ("The top of the
stack is at the RAM end address in each case", memory map section of each datasheet).
"""

from __future__ import annotations

from dataclasses import dataclass

K = 1024


@dataclass(frozen=True)
class Chip:
    name: str
    flash: int  # bytes
    ram: int  # bytes
    source: str


_S003 = "STM8S003F3 datasheet, Table 7 (Flash, Data EEPROM and RAM boundary addresses)"
_S103 = "STM8S103F3 datasheet, memory map"
_L051 = "STM8L051F3 datasheet, Table 5"
_S20X = "STM8S207xx/STM8S208xx datasheet, Table 2 (features per part)"

CHIPS = {
    chip.name: chip
    for chip in (
        Chip("STM8S003F3", 8 * K, 1 * K, _S003),
        Chip("STM8S103F3", 8 * K, 1 * K, _S103),
        Chip("STM8L051F3", 8 * K, 1 * K, _L051),
        Chip("STM8S207C6", 32 * K, 2 * K, _S20X),
        Chip("STM8S207K6", 32 * K, 2 * K, _S20X),
        Chip("STM8S207R6", 32 * K, 2 * K, _S20X),
        Chip("STM8S207C8", 64 * K, 4 * K, _S20X),
        Chip("STM8S207R8", 64 * K, 4 * K, _S20X),
        Chip("STM8S207CB", 128 * K, 6 * K, _S20X),
        Chip("STM8S207RB", 128 * K, 6 * K, _S20X),
        Chip("STM8S208C6", 32 * K, 6 * K, _S20X),
        Chip("STM8S208C8", 64 * K, 6 * K, _S20X),
        Chip("STM8S208CB", 128 * K, 6 * K, _S20X),
    )
}


def find_chip(text: str) -> Chip | None:
    """``stm8s103f3`` or a full ordering code such as ``STM8S103F3P6`` -> the chip."""
    wanted = text.strip().upper()
    for name, chip in CHIPS.items():
        if wanted.startswith(name):
            return chip
    return None
