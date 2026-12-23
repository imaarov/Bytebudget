"""The interactive report: one HTML file with everything inside, no network needed.

The page is drawn in the browser from the model (see model.py). Both languages are
inside the file and the reader switches between them; ``lang`` only picks the first one.
"""

from __future__ import annotations

import base64
import json
import re
from importlib import resources
from pathlib import Path

from . import messages

ORDER = ("core.js", "maps.js", "views.js", "drawer.js", "main.js")
LANGUAGES = ("en", "fa")


def asset(name: str) -> bytes:
    return resources.files("bytebudget").joinpath("report", name).read_bytes()


def with_texts(model: dict) -> dict:
    """The model plus every sentence the page shows that the Python side words."""
    out = dict(model)
    out["insights"] = [dict(item, text={lang: messages.insight(model, item, lang) for lang in LANGUAGES})
                       for item in model["insights"]]
    if model.get("stack"):
        stack = dict(model["stack"])
        stack["problems"] = [dict(p, **words(p)) for p in stack["problems"]]
        out["stack"] = stack
    return out


def words(problem: dict) -> dict:
    return {
        "title": {lang: messages.problem_title(problem, lang) for lang in LANGUAGES},
        "help": {lang: messages.text(f"problem.{problem['code']}.help", lang) for lang in LANGUAGES},
    }


def script_json(value) -> str:
    """JSON that is safe inside a <script> element."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def render_html(model: dict, lang: str = "en") -> str:
    lang = lang if lang in LANGUAGES else "en"
    title = messages.text("doc.title", lang, file=re.sub(r"\.map$", "", model["build"]["map"]))
    parts = {
        "lang": lang,
        "dir": "rtl" if lang == "fa" else "ltr",
        "version": model["tool"]["version"],
        "title": title.replace("&", "&amp;").replace("<", "&lt;"),
        "font": base64.b64encode(asset("vazirmatn-subset.woff2")).decode("ascii"),
        "css": asset("report.css").decode("utf-8"),
        "js": "\n".join(asset(name).decode("utf-8") for name in ORDER).replace("</script", "<\\/script"),
        "model": script_json(with_texts(model)),
        "messages": script_json(messages.catalogue()),
    }
    template = asset("index.html").decode("utf-8")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: parts[m.group(1)], template)


def write_html(model: dict, path: str | Path, lang: str = "en") -> None:
    Path(path).write_text(render_html(model, lang), encoding="utf-8")
