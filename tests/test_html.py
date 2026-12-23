"""The interactive report: what is inside the file, and that it runs in a browser."""

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from bytebudget import html as report_html
from bytebudget import messages
from bytebudget.chips import find_chip
from bytebudget.model import build_model

from .helpers import FIXTURES

PROBE = FIXTURES / "probe"
REPORT = Path(report_html.__file__).parent / "report"


def probe_model():
    ihx = PROBE / "fw.ihx"
    return build_model(PROBE / "fw.map", ihx_path=ihx if ihx.exists() else None, chip=find_chip("STM8S103F3"))


def embedded(text, element):
    match = re.search(rf'<script type="application/json" id="{element}">(.*?)</script>', text, re.S)
    return json.loads(match.group(1))


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = probe_model()
        cls.page = report_html.render_html(cls.model, "en")

    def test_it_holds_the_model_and_both_languages(self):
        model = embedded(self.page, "model")
        self.assertEqual(model["totals"], self.model["totals"])
        self.assertEqual(set(embedded(self.page, "messages")), {"en", "fa"})
        for finding in model["insights"]:
            self.assertTrue(finding["text"]["en"] and finding["text"]["fa"])
        for problem in model["stack"]["problems"]:
            self.assertTrue(problem["title"]["fa"] and problem["help"]["en"])

    def test_it_needs_no_network(self):
        # Everything is inline: no external script, style, font or image.
        self.assertNotRegex(self.page, r'(?:src|href)="https?://')
        self.assertNotRegex(self.page, r"url\(\s*['\"]?https?://")
        self.assertNotIn("@import", self.page)

    def test_the_first_language_comes_from_the_caller(self):
        persian = report_html.render_html(self.model, "fa")
        self.assertIn('<html lang="fa" dir="rtl" data-lang="fa">', persian)
        self.assertIn('<html lang="en" dir="ltr" data-lang="en">', self.page)

    def test_text_from_the_build_cannot_close_the_script(self):
        model = probe_model()
        model["symbols"][0]["name"] = "</script><img src=x onerror=alert(1)>"
        model["sources"][0]["text"] = "<!-- \u2028 -->"
        page = report_html.render_html(model, "en")
        self.assertEqual(len(re.findall(r"<script", page)), 3)
        self.assertEqual(len(re.findall(r"</script>", page)), 3)
        self.assertEqual(embedded(page, "model")["symbols"][0]["name"], model["symbols"][0]["name"])

    def test_the_font_is_inside_and_licensed(self):
        self.assertIn("data:font/woff2;base64,", self.page)
        self.assertTrue((REPORT / "OFL-Vazirmatn.txt").exists())


class Catalogue(unittest.TestCase):
    cat = messages.catalogue()
    source = "\n".join((REPORT / name).read_text("utf-8") for name in report_html.ORDER)

    def test_both_languages_have_the_same_keys_and_placeholders(self):
        self.assertEqual(set(self.cat["en"]), set(self.cat["fa"]))
        for key in self.cat["en"]:
            holes = lambda lang: sorted(re.findall(r"\{(\w+)\}", self.cat[lang][key]))
            self.assertEqual(holes("en"), holes("fa"), key)

    def test_every_persian_text_is_translated(self):
        same = [k for k, v in self.cat["fa"].items() if v == self.cat["en"][k] and re.search(r"[A-Za-z]{4}", v)
                and k not in {"flag.static", "flag.filter.static"}]
        self.assertEqual(same, [])

    def test_every_key_the_page_asks_for_exists(self):
        asked = {k for k in re.findall(r'\bt\("([\w.]+)"', self.source) if not k.endswith(".")}  # "a." + x: a family
        self.assertEqual([k for k in sorted(asked) if k not in self.cat["en"]], [])
        families = {
            "cat.": ["code", "lib", "data", "var", "stack", "other"],
            "kind.": ["function", "vectors", "startup", "const", "initial_values", "variable", "unlabeled"],
            "kindf.": ["all", "function", "variable", "const", "other"],
            "status.": ["exact", "bounded", "partial"],
            "origin.": ["all", "user", "library", "startup", "unknown"],
            "level.": ["error", "warn", "info", "ok"],
            "tab.": ["overview", "symbols", "stack", "source"],
            "flag.filter.": ["unreachable", "isr", "static"],
            "sym.mode.": ["table", "treemap"],
            "src.sort.": ["line", "bytes"],
            "about.": ["sizes", "stack", "pointers", "interrupts", "names", "cycles", "scope"],
            "stack.sum.": ["exact", "bounded", "partial"],
            "stack.eff.": ["upper", "lower"],
            "nesting.": ["none", "possible"],
            "asm.flag.": ["o", "d", "t"],
            "theme.": ["auto", "light", "dark"],
            "region.": ["all", "flash", "ram"],
        }
        missing = [p + s for p, items in families.items() for s in items if p + s not in self.cat["en"]]
        self.assertEqual(missing, [])

    def test_every_kind_the_model_can_produce_has_a_label(self):
        from bytebudget import model as model_module
        kinds = set(re.findall(r'"(function|vectors|startup|const|initial_values|variable|unlabeled)"', Path(model_module.__file__).read_text()))
        self.assertTrue(all(f"kind.{k}" in self.cat["en"] for k in kinds))

    def test_every_problem_the_stack_analysis_can_raise_is_explained_in_both_languages(self):
        from bytebudget import stack
        codes = set(re.findall(r'"(\w+)"', "\n".join(
            line for line in Path(stack.__file__).read_text().splitlines() if "Problem(" in line or "problem(" in line)))
        for code in codes & {k.split(".")[1] for k in self.cat["en"] if k.startswith("problem.")}:
            for lang in ("en", "fa"):
                self.assertIn(f"problem.{code}.help", self.cat[lang])


try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None


@unittest.skipUnless(sync_playwright, "needs Playwright with Chromium")
class InBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.path = Path(cls.folder.name) / "report.html"
        report_html.write_html(probe_model(), cls.path, "en")
        cls.playwright = sync_playwright().start()
        try:
            cls.browser = cls.playwright.chromium.launch()
        except Exception as error:  # no browser installed
            cls.playwright.stop()
            cls.folder.cleanup()
            raise unittest.SkipTest(f"no Chromium: {error}")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.folder.cleanup()

    def open(self, lang="en", width=1280, path=None):
        context = self.browser.new_context(viewport={"width": width, "height": 900})
        page = context.new_page()
        self.problems = []
        page.on("console", lambda m: self.problems.append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: self.problems.append(str(e)))
        page.goto(f"file://{path or self.path}")
        page.evaluate("l => { localStorage.clear(); localStorage.setItem('bytebudget.lang', l); }", lang)
        page.reload()
        self.addCleanup(context.close)
        return page

    def test_every_view_draws_in_both_languages_without_errors(self):
        for lang in ("en", "fa"):
            page = self.open(lang)
            self.assertEqual(page.evaluate("document.documentElement.dir"), "rtl" if lang == "fa" else "ltr")
            for view in ("overview", "symbols", "stack", "source"):
                page.click(f"#tab-{view}")
                self.assertGreater(len(page.inner_text("#main").strip()), 40, (lang, view))
            self.assertEqual(self.problems, [], lang)

    def test_the_rulers_have_one_block_per_symbol_with_bytes(self):
        page = self.open()
        model = probe_model()
        flash = sum(1 for s in model["symbols"] if s["region"] == "flash" and s["size"])
        ram = sum(1 for s in model["symbols"] if s["region"] == "ram" and s["size"])
        counts = page.evaluate("[...document.querySelectorAll('.ruler')].map(r => r.querySelectorAll('.blk[data-id]').length)")
        self.assertEqual(counts, [flash, ram])

    def test_a_block_sits_at_its_address(self):
        page = self.open()
        model = probe_model()
        main = next(s for s in model["symbols"] if s["name"] == "main")
        start, span = model["memory"]["flash"]["start"], model["chip"]["flash"]
        left = page.evaluate(f"document.querySelector('.ruler .blk[data-id=\"{main['id']}\"]').style.left")
        self.assertAlmostEqual(float(left.rstrip("%")), 100 * (main["addr"] - start) / span, delta=0.006)  # under one byte

    def test_clicking_a_row_opens_the_drawer_and_escape_closes_it(self):
        page = self.open()
        page.click("#tab-symbols")
        page.click("tbody tr >> nth=0")
        self.assertFalse(page.is_hidden("#drawer"))
        self.assertIn("sym=", page.evaluate("location.hash"))
        page.keyboard.press("Escape")
        self.assertTrue(page.is_hidden("#drawer"))

    def test_search_narrows_the_table(self):
        page = self.open()
        page.click("#tab-symbols")
        total = page.locator("tbody tr").count()
        page.fill("#search", "main")
        page.wait_for_timeout(400)
        found = page.locator("tbody tr").count()
        self.assertTrue(0 < found < total)

    def test_the_treemap_draws_a_cell_for_each_flash_symbol(self):
        page = self.open()
        page.click("#tab-symbols")
        page.get_by_text("Treemap", exact=True).click()
        page.wait_for_timeout(300)
        model = probe_model()
        flash = sum(1 for s in model["symbols"] if s["region"] == "flash" and s["size"])
        self.assertEqual(page.locator(".tm-cell").count(), flash)

    def test_the_stack_view_shows_the_towers_and_the_label_of_the_figure(self):
        page = self.open()
        page.click("#tab-stack")
        self.assertGreater(page.locator(".tower").count(), 0)
        status = {"exact": "Exact", "bounded": "Upper bound", "partial": "Lower bound"}[probe_model()["stack"]["status"]]
        self.assertIn(status, page.inner_text(".state"))

    def test_the_phone_layout_does_not_scroll_sideways(self):
        # Persian is wider than English and runs right to left, so both are checked.
        for lang in ("en", "fa"):
            page = self.open(lang=lang, width=390)
            for view in ("overview", "symbols", "stack", "source"):
                page.click(f"#tab-{view}")
                self.assertLessEqual(
                    page.evaluate("document.documentElement.scrollWidth"), 390, f"{lang} {view}")
            page.click("#tab-symbols")
            page.locator("tbody tr").first.click()
            self.assertLessEqual(
                page.evaluate("document.documentElement.scrollWidth"), 390, f"{lang} drawer")

    def test_the_drawer_title_sits_at_the_start_edge_in_both_directions(self):
        # Names are always left to right, but the box that holds one still
        # belongs at the start edge of the page: right in Persian.
        for lang in ("en", "fa"):
            page = self.open(lang=lang, width=1400)
            page.click("#tab-symbols")
            page.locator("tbody tr").first.click()
            gap = page.evaluate(
                """() => {
                  const head = document.querySelector('.dr-head').getBoundingClientRect();
                  const range = document.createRange();   // the text itself, not its box
                  range.selectNodeContents(document.querySelector('.dr-head .nm-main'));
                  const name = range.getBoundingClientRect();
                  return document.documentElement.dir === 'rtl' ? head.right - name.right : name.left - head.left;
                }""")
            self.assertLess(gap, 24, lang)

    @unittest.skipUnless(shutil.which("sdcc"), "needs SDCC to build a program with an upper bound")
    def test_a_stack_bound_keeps_its_sign_in_front_of_the_number(self):
        # Inside right-to-left text Unicode mirrors the inequality signs, so an
        # upper bound "<= 90" was drawn as "90 >=": the opposite meaning at a glance.
        # The sign must be drawn on the left of its number, in every language.
        probe = """() => {
          const out = [];
          const walker = document.createTreeWalker(document.querySelector('main'), NodeFilter.SHOW_TEXT);
          for (let node; (node = walker.nextNode());) {
            const m = /([\u2264\u2265])\u00a0?\s*(\d)/.exec(node.data);
            if (!m || !node.parentElement.getClientRects().length) continue;
            const at = m.index, digit = m.index + m[0].length - 1;
            const rect = (i) => { const r = document.createRange(); r.setStart(node, i); r.setEnd(node, i + 1); return r.getBoundingClientRect(); };
            out.push({text: node.data.trim(), sign: rect(at).left, digit: rect(digit).left, glyph: m[1]});
          }
          return out;
        }"""
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        shutil.copy(Path(__file__).parent / "stackprogs" / "pointers.c", work)
        subprocess.run(["sdcc", "-mstm8", "--opt-code-size", "pointers.c", "-o", "pointers.ihx"],
                       cwd=work, check=True, capture_output=True)
        model = build_model(work / "pointers.map", ihx_path=work / "pointers.ihx", chip=find_chip("STM8S103F3"))
        self.assertEqual(model["stack"]["status"], "bounded")  # a call through a function pointer
        report_html.write_html(model, work / "report.html", "en")
        for lang in ("en", "fa"):
            page = self.open(lang=lang, width=1400, path=work / "report.html")
            seen = 0
            for tab in ("overview", "symbols", "stack"):
                page.click(f"#tab-{tab}")
                for hit in page.evaluate(probe):
                    seen += 1
                    self.assertLess(hit["sign"], hit["digit"], f"{lang} {tab}: {hit['text']!r}")
            self.assertGreaterEqual(seen, 3, f"{lang}: no bound was found, so the check proves nothing")

    def test_a_value_is_never_squeezed_into_a_sliver_on_a_phone(self):
        # The stack summary pairs a label with a value; on a phone the value
        # used to get a few characters of width and wrapped one word per line.
        for lang in ("en", "fa"):
            page = self.open(lang=lang, width=390)
            page.click("#tab-stack")
            narrowest = page.evaluate(
                "Math.min(...[...document.querySelectorAll('.kv dd')].map(e => e.getBoundingClientRect().width))")
            self.assertGreater(narrowest, 200, lang)


if __name__ == "__main__":
    unittest.main()
