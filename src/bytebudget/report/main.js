/* State changes, rendering and start-up. */

const VIEWS = { overview: viewOverview, symbols: viewSymbols, stack: viewStack, source: viewSource };

function applyDocument() {
  const root = document.documentElement;
  root.lang = S.lang;
  root.dir = isFa() ? "rtl" : "ltr";
  root.dataset.theme = S.theme === "auto" ? "" : S.theme;
  if (S.theme === "auto") root.removeAttribute("data-theme");
  document.title = t("doc.title", { file: M.build.map.replace(/\.map$/, "") });
}

function renderTop() {
  $("#top").replaceChildren(buildTop());
  rulerEls.flash && renderPins();
  const measure = () => document.documentElement.style.setProperty("--top-h", $("#top").offsetHeight + "px");
  measure();
}

function renderMain() {
  const main = $("#main");
  const keepScroll = window.scrollY;
  main.replaceChildren(VIEWS[S.view]());
  main.setAttribute("aria-labelledby", "tab-" + S.view);
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", String(b.id === "tab-" + S.view)));
  window.scrollTo(0, keepScroll);
}

function renderAll() {
  applyDocument();
  renderTop();
  renderMain();
  renderDrawer();
  $("#skip").textContent = t("skip");
  $("#foot").textContent = t("foot", { version: M.tool.version, file: M.build.map });
}

function markSelected() {
  document.querySelectorAll("[data-id]").forEach((el) => {
    if (!el.matches("tr, .rank-row")) return;
    const on = +el.dataset.id === S.sel;
    el.classList.toggle("on", on);
    if (el.matches("tr")) { on ? el.setAttribute("aria-selected", "true") : el.removeAttribute("aria-selected"); }
  });
}

function select(id, opts) {
  if (id === null || id === undefined || !SY[id]) return;
  if (S.sel !== null && S.sel !== id && !(opts && opts.noHistory)) S.history.push(S.sel);
  S.sel = id;
  renderDrawer(); renderPins(); markSelected(); writeHash();
  const drawer = $("#drawer");
  if (innerWidth < 1180) drawer.scrollTop = 0;
  else drawer.scrollTop = 0;
}
function back() {
  const prev = S.history.pop();
  if (prev !== undefined) select(prev, { noHistory: true });
}
function closeDrawer() { S.sel = null; S.history = []; renderDrawer(); renderPins(); markSelected(); writeHash(); }

function setView(v) { S.view = v; renderMain(); writeHash(); window.scrollTo(0, 0); }
function setLang(l) { S.lang = l; store.set("lang", l); renderAll(); }
function setTheme(v) { S.theme = v; store.set("theme", v); applyDocument(); renderTop(); }
function setDigits(v) { S.digits = v; store.set("digits", v); renderAll(); }

function writeHash() {
  const parts = ["view=" + S.view];
  if (S.sel !== null) parts.push("sym=" + S.sel);
  try { history.replaceState(null, "", "#" + parts.join("&")); } catch (e) { /* file:// in some browsers */ }
}
function readHash() {
  const params = new URLSearchParams(location.hash.slice(1));
  const view = params.get("view");
  if (view && VIEWS[view]) S.view = view;
  const sym = params.get("sym");
  if (sym !== null && SY[+sym]) S.sel = +sym;
}

document.addEventListener("keydown", (e) => {
  const typing = e.target.matches && e.target.matches("input, select, textarea");
  if (e.key === "Escape" && S.sel !== null && !typing) { closeDrawer(); return; }
  if (e.key === "/" && !typing) {
    e.preventDefault();
    if (S.view !== "symbols") { S.view = "symbols"; renderMain(); writeHash(); }
    const box = $("#search");
    if (box) box.focus();
  }
});
addEventListener("resize", () => document.documentElement.style.setProperty("--top-h", $("#top").offsetHeight + "px"));

readHash();
renderAll();
