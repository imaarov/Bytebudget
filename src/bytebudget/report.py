"""Format a Usage as plain text."""

from __future__ import annotations

from .sizes import Entry, Usage


def _section(
    title: str, entries: list[Entry], total: int, limit: int | None, top: int | None
) -> list[str]:
    header = f"{title}  {total} bytes"
    if limit:
        header += f"  ({100 * total / limit:.1f}% of {limit})"
        if total > limit:
            header += f"  OVER BUDGET by {total - limit}"
    if not entries:
        return [header]
    lines = [header, f"  {'bytes':>6}  {'area':<11}  {'symbol':<32}  module"]

    ordered = sorted(entries, key=lambda e: (-e.size, e.name))
    shown = ordered[:top] if top else ordered
    for entry in shown:
        lines.append(
            f"  {entry.size:>6}  {entry.area:<11}  {entry.name:<32}  "
            f"{entry.module or '-'}"
        )
    if rest := ordered[len(shown):]:
        lines.append(f"  {sum(e.size for e in rest):>6}  ({len(rest)} more)")
    return lines


def format_report(
    usage: Usage,
    max_flash: int | None = None,
    max_ram: int | None = None,
    top: int | None = None,
) -> str:
    lines = _section("FLASH", usage.flash, usage.flash_total, max_flash, top)
    lines.append("")
    lines += _section("RAM", usage.ram, usage.ram_total, max_ram, top)
    lines.append("")
    lines.append("RAM counts variables only. Stack is NOT included.")
    return "\n".join(lines)
