"""Compare two builds of the same firmware: what a change cost, per symbol and in total.

Symbols are matched by what they are, not by the number SDCC happened to give them:
a string constant by its text (``___str_3`` becomes ``___str_4`` when a string is added
above it), a local ``static`` by its function and name (the ``_65536_19`` suffix counts
declarations), anything else by kind and name. Entries with the same identity are summed.

One rule keeps the stack honest. A stack figure is exact, an upper bound ("at most") or a
lower bound ("at least"). Two exact figures can be subtracted. Otherwise the real change is
only known to lie in a range, computed below, and that range is what gets reported: "at most
90" becoming "at most 104" says the bound moved, not that the stack grew by 14.
"""

from __future__ import annotations

from . import messages

SCHEMA = 1
ORIGINS = ("user", "library", "startup", "unknown")


def _key(symbol: dict) -> tuple:
    region, kind = symbol["region"], symbol["kind"]
    if symbol.get("text") is not None:
        return (region, "string", symbol["text"])
    if symbol.get("scope"):
        return (region, kind, symbol["scope"], symbol["name"], symbol.get("module"))
    if kind in ("function", "variable", "const"):
        return (region, kind, symbol["name"], symbol.get("module") if symbol.get("static") else None)
    return (region, kind, symbol["name"], symbol.get("origin"))


def _index(model: dict) -> dict[tuple, dict]:
    entries: dict[tuple, dict] = {}
    for symbol in model["symbols"]:
        entry = entries.setdefault(_key(symbol), {
            "name": symbol["name"], "kind": symbol["kind"], "region": symbol["region"],
            "origin": symbol["origin"], "module": symbol.get("module"),
            "scope": symbol.get("scope"), "text": symbol.get("text"),
            "size": 0, "count": 0, "frame": None})
        entry["size"] += symbol["size"]
        entry["count"] += 1
        stack = symbol.get("stack")
        if stack and stack["status"] == "exact" and entry["count"] == 1:
            entry["frame"] = stack["own"]
    return entries


def _pair(old: int, new: int, limit: int | None = None) -> dict:
    out = {"old": old, "new": new, "delta": new - old}
    if limit:
        out["limit"] = limit
    return out


def _range(figure: dict) -> tuple[int, int | None]:
    """What the real stack depth can be, given one figure: (at least, at most or None)."""
    value = figure["total"]
    if figure["status"] == "exact":
        return value, value
    if figure["status"] == "bounded":      # an upper bound
        return 0, value
    return value, None                     # a lower bound


def _stack(old: dict | None, new: dict | None) -> dict:
    if not old or not new:
        return {"comparable": False, "reason": "missing"}
    low_old, high_old = _range(old)
    low_new, high_new = _range(new)
    # A limit that only says "the stack is not below zero" is left out (None): it is true of every
    # pair of builds and would make "at most 93" look like "between -2 and +91".
    least = None if high_old is None or new["status"] == "bounded" else low_new - high_old
    most = None if high_new is None or old["status"] == "bounded" else high_new - low_old
    exact = least is not None and least == most
    return {
        "comparable": True,
        "old": old["total"], "old_status": old["status"],
        "new": new["total"], "new_status": new["status"],
        # The change in the real stack lies in [least, most]; None: no limit worth stating that way.
        "least": least, "most": most, "exact": exact,
    }


def compare(old: dict, new: dict) -> dict:
    before, after = _index(old), _index(new)
    rows, same = [], 0
    for key in before.keys() | after.keys():
        x, y = before.get(key), after.get(key)
        ref = y or x
        old_size = x["size"] if x else None
        new_size = y["size"] if y else None
        delta = (new_size or 0) - (old_size or 0)
        if x and y and delta == 0 and x["frame"] == y["frame"]:
            same += 1
            continue
        status = ("added" if x is None else "removed" if y is None else
                  "grown" if delta > 0 else "shrunk" if delta < 0 else "same")
        row = {"name": ref["name"], "kind": ref["kind"], "region": ref["region"],
               "origin": ref["origin"], "module": ref["module"], "scope": ref["scope"],
               "text": ref["text"], "status": status, "old": old_size, "new": new_size,
               "delta": delta}
        if x and y and x["frame"] is not None and y["frame"] is not None and x["frame"] != y["frame"]:
            row["frame"] = {"old": x["frame"], "new": y["frame"], "delta": y["frame"] - x["frame"]}
        rows.append(row)
    rows.sort(key=lambda r: (-abs(r["delta"]), r["name"]))

    def flash_by(group) -> dict[str, dict]:
        sums: dict[str, list[int]] = {}
        for column, entries in ((0, before), (1, after)):
            for entry in entries.values():
                if entry["region"] == "flash":
                    sums.setdefault(group(entry), [0, 0])[column] += entry["size"]
        return {name: _pair(*pair) for name, pair in sorted(sums.items())}

    totals_old, totals_new = old["totals"], new["totals"]
    chip = new["chip"]
    return {
        "schema": SCHEMA,
        "old": {"map": old["build"]["map"], "compiler": old["build"]["compiler"], "chip": old["chip"]["name"]},
        "new": {"map": new["build"]["map"], "compiler": new["build"]["compiler"], "chip": chip["name"]},
        "flash": _pair(totals_old["flash"], totals_new["flash"], chip["flash"]),
        "ram": _pair(totals_old["ram"], totals_new["ram"], chip["ram"]),
        "stack": _stack(old["stack"], new["stack"]),
        "by_origin": flash_by(lambda e: e["origin"]),
        "by_kind": flash_by(lambda e: e["kind"]),
        "symbols": rows,
        "unchanged": same,
        "findings": _findings(old, new),
    }


def _findings(old: dict, new: dict) -> dict:
    """Warnings and errors the new build has and the old one did not, and the reverse."""
    def worth(model: dict) -> dict[tuple, dict]:
        return {(i["code"], i["level"], i["params"].get("status")): i
                for i in model["insights"] if i["level"] in ("warn", "error")}
    before, after = worth(old), worth(new)
    return {
        "new": [{"level": after[k]["level"], "text": messages.insight(new, after[k])}
                for k in after if k not in before],
        "gone": [{"level": before[k]["level"], "text": messages.insight(old, before[k])}
                 for k in before if k not in after],
    }


# ---- text --------------------------------------------------------------------------------

ORIGIN_NAME = {"user": "your code", "library": "runtime library",
               "startup": "startup and vectors", "unknown": "other"}


KIND_NAME = {"function": "function", "variable": "variable", "const": "constant", "string": "string",
             "initial_values": "initial value", "unlabeled": "no label", "vectors": "vector table",
             "startup": "startup code"}


def kind_name(row: dict) -> str:
    return "string" if row["text"] is not None else KIND_NAME.get(row["kind"], row["kind"])


def signed(n: int, unit: str = "") -> str:
    return "no change" if n == 0 else f"{n:+,}{unit}"


def shown(row: dict, width: int | None = None) -> str:
    if row["text"] is not None:
        text = row["text"]
        if width is not None and len(text) > width - 2:
            text = text[:width - 5] + "..."
        return f'"{text}"'
    name = f"{row['scope']}.{row['name']}" if row["scope"] else row["name"]
    return name + " (initial value)" if row["kind"] == "initial_values" else name


def stack_change(stack: dict) -> str:
    """What the two figures prove about the change in the real stack, in words."""
    least, most = stack["least"], stack["most"]
    if stack["exact"]:
        return signed(least, " bytes")
    if least is not None and least > 0:
        return f"grew by at least {least:,} bytes" + (f", at most {most:,}" if most is not None else "")
    if most is not None and most < 0:
        return f"shrank by at least {-most:,} bytes" + (f", at most {-least:,}" if least is not None else "")
    if least is not None and most is not None:
        return f"between {least:+,} and {most:+,} bytes (a bound is involved)"
    if most is not None:
        return f"{most:+,} bytes or less (a bound, not a measurement)"
    if least is not None:
        return f"{least:+,} bytes or more (a bound, not a measurement)"
    if stack["old_status"] == stack["new_status"] == "bounded":
        return "both are upper bounds, so the real change cannot be told"
    return "cannot be told from these figures (they are bounds)"


def stack_figures(stack: dict, ascii_only: bool = False) -> str:
    mark = {"exact": "", "bounded": "<= " if ascii_only else "\u2264 ",
            "partial": ">= " if ascii_only else "\u2265 "}
    arrow = " -> " if ascii_only else " \u2192 "
    return (f"{mark[stack['old_status']]}{stack['old']}{arrow}"
            f"{mark[stack['new_status']]}{stack['new']} bytes")


def _percent(value: int, limit: int | None) -> str:
    return f" ({100 * value / limit:.1f}%)" if limit else ""


def format_diff(diff: dict, top: int = 12) -> str:
    flash, ram, stack = diff["flash"], diff["ram"], diff["stack"]
    lines = ["bytebudget diff",
             f"  old: {diff['old']['map']}   {diff['old']['compiler'] or ''}".rstrip(),
             f"  new: {diff['new']['map']}   {diff['new']['compiler'] or ''}".rstrip(), ""]
    lines.append(f"FLASH  {flash['old']:,} -> {flash['new']:,} bytes   {signed(flash['delta'])}"
                 + (f"   ({100 * flash['old'] / flash['limit']:.1f}% -> {100 * flash['new'] / flash['limit']:.1f}%"
                    f" of {flash['limit']:,})" if flash.get("limit") else ""))
    lines.append(f"RAM    variables {ram['old']:,} -> {ram['new']:,} bytes   {signed(ram['delta'])}")
    if stack["comparable"]:
        lines.append(f"STACK  {stack_figures(stack, ascii_only=True)}   {stack_change(stack)}")
    else:
        lines.append("STACK  not compared: one of the builds has no .ihx to analyse")
    lines.append("")
    parts = [f"{ORIGIN_NAME[o]} {signed(diff['by_origin'][o]['delta'])}"
             for o in ORIGINS if o in diff["by_origin"] and diff["by_origin"][o]["delta"]]
    if parts:
        lines += ["FLASH BY ORIGIN  " + ",  ".join(parts), ""]

    rows = diff["symbols"]
    if not rows:
        lines.append(f"No symbol changed size ({diff['unchanged']} compared).")
    else:
        lines.append(f"CHANGED  {len(rows)} of {len(rows) + diff['unchanged']} symbols, biggest first")
        for row in rows[:top]:
            note = ""
            if "frame" in row:
                note = f"   stack frame {row['frame']['old']} -> {row['frame']['new']}"
            where = "RAM  " if row["region"] == "ram" else "flash"
            lines.append(f"  {signed(row['delta']) if row['delta'] else 'frame only':>10}  {row['status']:<8} "
                         f"{where}  {shown(row, 32):<32} {ORIGIN_NAME[row['origin']]}{note}")
        if len(rows) > top:
            lines.append(f"  ... and {len(rows) - top} smaller changes")
    findings = diff["findings"]
    if findings["new"] or findings["gone"]:
        lines.append("")
        lines += [f"NEW      {f['text']}" for f in findings["new"]]
        lines += [f"GONE     {f['text']}" for f in findings["gone"]]
    return "\n".join(lines).rstrip() + "\n"


def _md(text: str) -> str:
    return text.replace("|", "\\|").replace("`", "'")


def format_markdown(diff: dict, top: int = 12) -> str:
    """A pull request comment. The first line is a marker so a workflow can update it."""
    flash, ram, stack = diff["flash"], diff["ram"], diff["stack"]
    head = [f"flash {signed(flash['delta'], ' B')}", f"RAM {signed(ram['delta'], ' B')}"]
    if stack["comparable"]:
        head.append("stack " + (signed(stack["least"], " B") if stack["exact"] else "not exact"))
    lines = ["<!-- bytebudget-diff -->", "### bytebudget: " + ", ".join(head), "",
             "| | before | after | change |", "|---|---:|---:|---:|"]
    lines.append(f"| Flash | {flash['old']:,} B{_percent(flash['old'], flash.get('limit'))} "
                 f"| {flash['new']:,} B{_percent(flash['new'], flash.get('limit'))} "
                 f"| **{signed(flash['delta'], ' B')}** |")
    lines.append(f"| RAM (variables) | {ram['old']:,} B | {ram['new']:,} B | {signed(ram['delta'], ' B')} |")
    if stack["comparable"]:
        label = {"exact": "exact", "bounded": "at most", "partial": "at least"}
        before = f"{stack['old']} B ({label[stack['old_status']]})"
        after = f"{stack['new']} B ({label[stack['new_status']]})"
        lines.append(f"| Worst-case stack | {before} | {after} | {stack_change(stack).replace(' bytes', ' B')} |")
    lines.append("")
    biggest = max(((diff['by_origin'][o]['delta'], o) for o in diff["by_origin"]), key=lambda p: abs(p[0]),
                  default=(0, None))
    if biggest[0] and flash["delta"] and biggest[1]:
        lines += [f"Most of the flash change is in {ORIGIN_NAME[biggest[1]]} ({signed(biggest[0], ' B')}).", ""]

    rows = diff["symbols"]
    if rows:
        lines += [f"<details><summary>{len(rows)} of {len(rows) + diff['unchanged']} symbols changed</summary>",
                  "", "| Symbol | Kind | Before | After | Change |", "|---|---|---:|---:|---:|"]
        for row in rows[:top]:
            before = "-" if row["old"] is None else f"{row['old']:,}"
            after = "-" if row["new"] is None else f"{row['new']:,}"
            change = signed(row["delta"], " B") if row["delta"] else "frame only"
            lines.append(f"| `{_md(shown(row, 40))}` | {kind_name(row)} ({ORIGIN_NAME[row['origin']]}) "
                         f"| {before} | {after} | {change} |")
        if len(rows) > top:
            lines.append(f"| ... {len(rows) - top} smaller changes | | | | |")
        lines += ["", "</details>", ""]
    findings = diff["findings"]
    for f in findings["new"]:
        lines.append(f"- **New:** {f['text']}")
    for f in findings["gone"]:
        lines.append(f"- Gone: {f['text']}")
    if findings["new"] or findings["gone"]:
        lines.append("")
    lines.append("_Sizes come from the linker map. A stack figure is exact only when it says so._")
    return "\n".join(lines) + "\n"


def exceeded(diff: dict, flash_growth: int | None, ram_growth: int | None) -> list[str]:
    """Which budgets the change broke, as sentences."""
    broken = []
    if flash_growth is not None and diff["flash"]["delta"] > flash_growth:
        broken.append(f"flash grew by {diff['flash']['delta']:,} bytes, more than the {flash_growth:,} allowed")
    if ram_growth is not None and diff["ram"]["delta"] > ram_growth:
        broken.append(f"RAM variables grew by {diff['ram']['delta']:,} bytes, more than the {ram_growth:,} allowed")
    return broken
