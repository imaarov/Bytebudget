"""``--why NAME``: what pulls a function or variable into the firmware, as text."""

from __future__ import annotations


def find(model: dict, query: str) -> list[dict]:
    """Symbols called ``query``: by shown name, linker label, or ``function.variable``."""
    return [s for s in model["symbols"]
            if query in (s["name"], s.get("label"),
                         f"{s['scope']}.{s['name']}" if s.get("scope") else None)]


def _chain(model: dict, ids: list[int]) -> str:
    by_id = {s["id"]: s for s in model["symbols"]}
    return " -> ".join(by_id[i]["name"] for i in ids)


def _reason(model: dict, symbol: dict) -> list[str]:
    by_id = {s["id"]: s for s in model["symbols"]}
    via = symbol.get("via")
    if not via:
        if symbol.get("reachable") is None:
            return ["not known: the calls cannot be fully read (no .ihx, or a call through",
                    "a pointer whose target was not found)"]
        if symbol["reachable"]:
            return ["no chain of calls from main or an interrupt was found"]
        return ["nothing calls it: it takes flash and never runs"]
    if via["how"] == "root":
        if via["kind"] == "main":
            return ["execution starts here: the startup code jumps to main()"]
        return [f"interrupt handler for IRQ {symbol['interrupt']['irq']}: the vector table points to it"]
    if via["how"] == "calls":
        return [_chain(model, via["chain"]),
                "(the shortest chain of direct calls; other callers may exist)"]
    if via["how"] == "pointer":
        return ["no chain of direct calls, but its address is used as a value,",
                "so it may be called through a function pointer"]
    mate = by_id[via["with"]]
    return [f"nothing calls it. It is in the library module {via['module']}.rel with {mate['name']},",
            "which is in use, and the linker always takes a whole module"]


def explain(model: dict, query: str) -> str | None:
    """The answer for every symbol called ``query``, or None if there is none."""
    matches = find(model, query)
    if not matches:
        return None
    lines = []
    for symbol in matches:
        where = "RAM" if symbol["region"] == "ram" else "flash"
        name = f"{symbol['scope']}.{symbol['name']}" if symbol.get("scope") else symbol["name"]
        lines.append(f"{name}: {symbol['kind'].replace('_', ' ')}, {symbol['size']:,} bytes of {where}")
        if symbol["kind"] == "function":
            lines += ["  " + line for line in _reason(model, symbol)]
            continue
        users = [f for f in model["symbols"] if f["kind"] == "function"
                 and any(i == symbol["id"] for i, _ in f.get("touches", ()))]
        if not users:
            lines.append("  no function was seen using it directly")
        for user in users[:5]:
            via = user.get("via")
            path = _chain(model, via["chain"]) if via and via["how"] == "calls" else user["name"]
            lines.append(f"  used by {user['name']}" + (f"   ({path})" if path != user["name"] else ""))
        if len(users) > 5:
            lines.append(f"  and {len(users) - 5} more functions")
    return "\n".join(lines) + "\n"
