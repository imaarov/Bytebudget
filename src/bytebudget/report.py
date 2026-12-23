"""The report for a terminal, read from the model (see model.py)."""

from __future__ import annotations

from . import messages

LEVEL = {"error": "ERROR", "warn": "WARN ", "info": "info ", "ok": "ok   "}


def bar(used: int, limit: int, width: int = 40) -> str:
    filled = min(width, round(width * used / limit)) if limit else 0
    return "[" + "#" * filled + "." * (width - filled) + "]"


def label(symbol: dict, width: int = 32) -> str:
    """The name column. A string constant's own name is only a number, so show its text."""
    text = symbol.get("text")
    if text is None:
        return symbol["name"]
    room = width - 2  # the quotes
    return '"' + (text if len(text) <= room else text[:room - 3] + "...") + '"'


def where(model: dict, symbol: dict) -> str:
    if symbol.get("decl") is not None:
        source = model["sources"][symbol["decl"]]
        place = f"{source['file']}:{source['line']}"
    else:
        place = symbol["module"] or symbol["origin"]
    return place + (" static" if symbol["static"] else "")


def _section(model: dict, title: str, region: str, total: int, top: int | None) -> list[str]:
    symbols = sorted((s for s in model["symbols"] if s["region"] == region and s["size"]),
                     key=lambda s: (-s["size"], s["name"]))
    lines = [f"{title}  {total} bytes"]
    if not symbols:
        return lines
    lines.append(f"  {'bytes':>6}  {'area':<11}  {'symbol':<32}  where")
    shown = symbols[:top] if top else symbols
    for s in shown:
        lines.append(f"  {s['size']:>6}  {s['area']:<11}  {label(s):<32}  {where(model, s)}")
    if rest := symbols[len(shown):]:
        lines.append(f"  {sum(s['size'] for s in rest):>6}  ({len(rest)} more)")
    return lines


def _stack(model: dict) -> list[str]:
    stack = model["stack"]
    if stack is None:
        return ["STACK  not analysed (needs the .ihx next to the .map)"]
    exact = {"exact": "exact", "bounded": "upper bound", "partial": "lower bound only"}
    lines = [f"STACK  worst case {stack['total']} bytes ({exact[stack['status']]})"]
    for tower in stack["towers"]:
        parts = [f"{layer['name']} {layer['frame']}" + (f" (+{layer['ret']} return)" if layer["ret"] else "")
                 for layer in tower["layers"]]
        if tower["kind"] == "main":
            lines.append(f"  main program   {tower['total']:>4}  " + " > ".join(parts))
        else:
            label = "TLI" if tower["kind"] == "tli" else f"IRQ{tower['irq']}"
            lines.append(f"  {label:<5} {tower['name']:<8} {tower['total']:>4}  "
                         f"CPU saves {tower['context']}" + "".join(" > " + p for p in parts))
    for problem in stack["problems"]:
        if problem["effect"] == "lower":
            lines.append(f"  not followed: {messages.problem_title(problem)} in {problem['unit']}")
    wider: dict[str, int] = {}
    for problem in stack["problems"]:
        if problem["effect"] == "upper":
            title = messages.problem_title(problem)
            wider[title] = wider.get(title, 0) + 1
    for title, count in wider.items():
        lines.append(f"  upper bound because: {title}" + (f" at {count} places" if count > 1 else ""))
    return lines


def format_report(model: dict, top: int | None = None) -> str:
    totals, chip, stack = model["totals"], model["chip"], model["stack"]
    head = [model["build"]["map"]]
    if model["build"]["compiler"]:
        head.append(model["build"]["compiler"])
    if chip["name"]:
        head.append(chip["name"])
    lines = [" | ".join(head), ""]

    flash = f"FLASH  {totals['flash']} bytes"
    if chip["flash"]:
        flash += f" of {chip['flash']}  ({100 * totals['flash'] / chip['flash']:.1f}%)"
        flash += f"  {bar(totals['flash'], chip['flash'])}"
        if totals["flash"] > chip["flash"]:
            flash += f"  OVER BUDGET by {totals['flash'] - chip['flash']}"
    lines += [flash] + _section(model, "  by symbol", "flash", totals["flash"], top)[1:] + [""]

    ram = f"RAM    variables {totals['ram']} bytes"
    if stack and chip["ram"]:
        used = totals["variables_end"] + stack["total"]
        ram = (f"RAM    {used} of {chip['ram']}  ({100 * used / chip['ram']:.1f}%)  "
               f"{bar(used, chip['ram'])}  variables end at {totals['variables_end']}, "
               f"worst stack {stack['total']}")
        if stack["free"] is not None and stack["free"] < 0:
            ram += f"  OVER BUDGET by {-stack['free']}"
    elif chip["ram"]:
        ram += f" of {chip['ram']}  (stack not analysed)"
    lines += [ram] + _section(model, "  by symbol", "ram", totals["ram"], top)[1:] + [""]
    lines += _stack(model) + [""]

    if model["insights"]:
        lines.append("FINDINGS")
        for item in model["insights"]:
            lines.append(f"  {LEVEL[item['level']]}  {messages.insight(model, item)}")
    for warning in model["warnings"]:
        lines.append(f"warning: {warning}")
    return "\n".join(lines).rstrip() + "\n"
