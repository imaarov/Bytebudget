"""The texts shown to people, in English and Persian (data/messages.json).

The HTML report carries the whole catalogue and picks the language in the browser.
The terminal report uses the English side of the same file.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from importlib import resources


@lru_cache(maxsize=None)
def catalogue() -> dict[str, dict[str, str]]:
    return json.loads(resources.files("bytebudget").joinpath("data/messages.json").read_text("utf-8"))


def text(key: str, lang: str = "en", **params) -> str:
    messages = catalogue()[lang]
    return messages[key].format(**params)


def isolate(code: str, lang: str) -> str:
    """Keep an identifier left to right inside right-to-left text.

    Without this the underscores that SDCC names start and end with jump to the other side.
    """
    return f"\u2066{code}\u2069" if lang == "fa" else code


def names(model: dict, ids: list[int], limit: int = 4, lang: str = "en") -> str:
    shown = [isolate(model["symbols"][i]["name"], lang) for i in ids[:limit] if i is not None]
    return ", ".join(shown) + (f" +{len(ids) - limit}" if len(ids) > limit else "")


def problem_title(problem: dict, lang: str = "en") -> str:
    key = f"problem.{problem['code']}.title"
    detail = problem.get("detail", "")
    return text(key, lang, detail=detail) if key in catalogue()[lang] else problem["code"]


def insight(model: dict, item: dict, lang: str = "en") -> str:
    """One finding as a sentence."""
    code, params = item["code"], dict(item["params"])
    params["names"] = names(model, item["symbols"], lang=lang)
    if code in ("flash_budget", "ram_budget", "stack_budget"):
        key = f"insight.{code}.{item['level']}"
        if key not in catalogue()[lang]:
            key = f"insight.{code}.ok"
    elif code == "stack_unproven":
        key = f"insight.{code}.{params['status']}"
        params["reasons"] = ", ".join(
            re.sub(r"\s*\(.*\)", "", text(f"problem.{c}.title", lang, detail="…")) +
            (f" ×{n}" if n > 1 else "") for c, n in params["reasons"].items())
    elif code == "stack_nesting":
        params["reasons"] = ", ".join(text(f"nesting.{r['code']}", lang, name=isolate(r["name"], lang))
                                      for r in params["reasons"])
        key = "insight.stack_nesting"
    else:
        key = f"insight.{code}"
    return text(key, lang, **params)
