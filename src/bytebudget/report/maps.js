/* The tooltip, the two address rulers that stay in view, and the top bar. */

/* ---------- tooltip ---------- */
const tipEl = h("div", { class: "tip", role: "tooltip", hidden: true });
document.body.append(tipEl);
function showTip(event, lines) {
  tipEl.replaceChildren(...lines);
  tipEl.hidden = false;
  const pad = 14, w = tipEl.offsetWidth, hgt = tipEl.offsetHeight;
  let x = event.clientX + pad, y = event.clientY + pad;
  if (x + w > innerWidth - 8) x = event.clientX - w - pad;
  if (y + hgt > innerHeight - 8) y = event.clientY - hgt - pad;
  tipEl.style.left = Math.max(8, x) + "px";
  tipEl.style.top = Math.max(8, y) + "px";
}
const hideTip = () => { tipEl.hidden = true; };

function symbolTip(s) {
  const lines = [h("b", { text: displayName(s) })];
  const range = hex(s.addr) + (s.size ? "\u2013" + hex(s.addr + s.size - 1) : "");
  lines.push(h("span", {}, ltr(range), " \u00a0", bytes(s.size)));
  lines.push(h("span", {}, catName(category(s)) + (s.module ? ", " + s.module : "")));
  return lines;
}

/* ---------- the rulers ---------- */
let hoverId = null;
const rulerEls = { flash: null, ram: null };

function pct4(x) { return (Math.round(x * 1e4) / 1e2).toFixed(2) + "%"; }

function block(s, start, span, cls) {
  const left = (s.addr - start) / span, width = s.size / span;
  return h("button", {
    class: "blk k-" + cls, tabindex: "-1", "data-id": s.id, "aria-hidden": "true",
    style: { left: pct4(left), width: pct4(width) },
  });
}

function stackZone(spanEnd) {
  if (!STACK || !stackTotal) return null;
  const left = (spanEnd - stackTotal) / spanEnd;
  const cls = "blk k-stack " + (stackKind === "bounded" ? "hatch" : stackKind === "partial" ? "open-end" : "");
  const zone = h("button", {
    class: cls, tabindex: "-1", "data-stack": "1", "aria-hidden": "true",
    style: { left: pct4(left), width: pct4(stackTotal / spanEnd) },
  });
  return zone;
}

function buildFlashRuler() {
  const used = flashSyms.reduce((m, s) => Math.max(m, s.addr + s.size), flashStart);
  const span = chipFlash || used - flashStart;
  const el = h("div", { class: "ruler", role: "img", "aria-label": t("map.flash.aria", { used: fmt(flashUsed), total: chipFlash ? fmt(chipFlash) : "?" }) });
  for (const s of flashSyms) if (s.size) el.append(block(s, flashStart, span, category(s)));
  rulerEls.flash = { el, start: flashStart, span };
  return { el, ticks: [hex(flashStart), hex(flashStart + span - 1)] };
}

function buildRamRuler() {
  const span = chipRam || ramUsed + 1 + stackTotal;
  const el = h("div", { class: "ruler", role: "img", "aria-label": t("map.ram.aria", { vars: fmt(ramUsed), stack: fmt(stackTotal) }) });
  for (const s of ramSyms) if (s.size) el.append(block(s, 0, span, "var"));
  const zone = stackZone(span);
  if (zone) {
    if (!chipRam) zone.style.left = pct4((M.totals.variables_end) / span);
    el.append(zone);
  }
  rulerEls.ram = { el, start: 0, span };
  return { el, ticks: [hex(0), hex(span - 1)] };
}

function stackWord() {
  if (!STACK) return null;
  const n = fmt(stackTotal);
  if (stackKind === "bounded") return t("fig.stack.upper", { n });
  if (stackKind === "partial") return t("fig.stack.lower", { n });
  return t("fig.stack.exact", { n });
}

function freeFigure() {
  if (!STACK || STACK.free === null || STACK.free === undefined) return null;
  const n = fmt(Math.abs(STACK.free));
  if (STACK.free < 0) return h("b", { text: t("fig.over", { n }) });
  const key = stackKind === "bounded" ? "fig.free.atleast" : stackKind === "partial" ? "fig.free.atmost" : "fig.free.exact";
  return h("span", {}, h("b", { text: t(key, { n }) }));
}

function buildMaps() {
  const flash = buildFlashRuler();
  const ram = buildRamRuler();
  const flashFig = chipFlash
    ? h("div", { class: "map-fig" },
        h("div", {}, h("b", { text: fmt(flashUsed) }), " ", t("fig.of"), " ", fmt(chipFlash), " ", t("unit.bytes"), " (", pct((100 * flashUsed) / chipFlash), ")"),
        h("div", { class: "muted" }, fmt(chipFlash - flashUsed), " ", t("fig.free")))
    : h("div", { class: "map-fig" }, h("div", {}, h("b", { text: fmt(flashUsed) }), " ", t("unit.bytes")), h("div", { class: "muted", text: t("fig.nochip") }));
  const sw = stackWord();
  const ramFig = h("div", { class: "map-fig" },
    h("div", {}, h("b", { text: fmt(ramUsed) }), " ", t("fig.vars"), sw ? [" + ", sw] : "", chipRam ? [" ", t("fig.of"), " ", fmt(chipRam)] : ""),
    h("div", { class: "muted" }, STACK ? freeFigure() || t("fig.nochip") : t("fig.nostack")));
  const row = (name, rulerInfo, fig, region) => h("div", { class: "map-row" },
    h("div", { class: "map-name", text: name }),
    h("div", { class: "map-body" }, rulerInfo.el, h("div", { class: "ticks", "aria-hidden": "true" }, h("span", { text: rulerInfo.ticks[0] }), h("span", { text: rulerInfo.ticks[1] }))),
    fig);
  const legend = h("div", { class: "legend" },
    ["code", "lib", "data", "other"].map((c) => h("span", {}, h("i", { class: "sw k-" + c }), catName(c))),
    h("span", {}, h("i", { class: "sw k-var" }), catName("var")),
    h("span", {}, h("i", { class: "sw k-stack" + (stackKind === "bounded" ? " hatch" : "") }), catName("stack"),
      stackKind ? " (" + t("status." + stackKind) + ")" : ""));
  const maps = h("div", { class: "maps" }, row(t("map.flash"), flash, flashFig), row(t("map.ram"), ram, ramFig), legend);
  for (const region of ["flash", "ram"]) wireRuler(rulerEls[region].el);
  return maps;
}

function wireRuler(el) {
  el.addEventListener("mousemove", (e) => {
    const b = e.target.closest(".blk");
    if (!b) return hideTip();
    if (b.dataset.stack) {
      showTip(e, [h("b", { text: t("cat.stack") }), h("span", { text: t("status." + stackKind) + ": " + bytes(stackTotal) })]);
      return;
    }
    const s = SY[+b.dataset.id];
    showTip(e, symbolTip(s));
    setHover(s.id);
  });
  el.addEventListener("mouseleave", () => { hideTip(); setHover(null); });
  el.addEventListener("click", (e) => {
    const b = e.target.closest(".blk");
    if (!b) return;
    if (b.dataset.stack) return setView("stack");
    select(+b.dataset.id);
  });
}

/* A frame round the hovered and the selected symbol, on whichever ruler it lives. */
function setHover(id) { hoverId = id; renderPins(); }
function renderPins() {
  for (const region of ["flash", "ram"]) {
    const r = rulerEls[region];
    if (!r) continue;
    r.el.querySelectorAll(".pin-band").forEach((n) => n.remove());
  }
  for (const id of new Set([S.sel, hoverId])) {
    if (id === null || id === undefined) continue;
    const s = SY[id], r = rulerEls[s.region];
    if (!r || !s.size) continue;
    const left = (s.addr - r.start) / r.span, width = Math.max(s.size / r.span, 0.004);
    r.el.append(h("div", { class: "pin-band", style: { left: pct4(left - (width > s.size / r.span ? (width - s.size / r.span) / 2 : 0)), width: pct4(width) } }));
  }
}

/* ---------- the top bar ---------- */
function buildTop() {
  const chip = M.chip && M.chip.name ? M.chip.name : t("top.nochip");
  const seg = (items, current, on) => h("div", { class: "seg", role: "group" },
    items.map(([value, label, lang]) => h("button", { type: "button", "aria-pressed": String(current === value), lang, onclick: () => on(value) }, label)));
  const controls = h("div", { class: "controls" },
    seg([["en", "English", "en"], ["fa", "فارسی", "fa"]], S.lang, setLang),
    isFa() ? seg([["latin", "123", "en"], ["fa", "۱۲۳", "fa"]], S.digits, setDigits) : null,
    seg([["auto", t("theme.auto")], ["light", t("theme.light")], ["dark", t("theme.dark")]], S.theme, setTheme));
  const attention = M.insights.filter((i) => i.level === "error" || i.level === "warn").length;
  const tabs = h("div", { class: "tabs", role: "tablist", "aria-label": t("tabs.aria") },
    ["overview", "symbols", "stack", "source"].map((v) => h("button", {
      type: "button", role: "tab", id: "tab-" + v, "aria-selected": String(S.view === v), "aria-controls": "main", onclick: () => setView(v),
    }, t("tab." + v), v === "overview" && attention ? h("span", { class: "count", text: digitize(String(attention)), "aria-label": t("tab.attention", { n: attention }) }) : null)));
  return h("div", { class: "top-in" },
    h("div", { class: "bar" },
      h("div", { class: "brand", text: "bytebudget" }),
      h("div", { class: "build" }, h("b", { class: "ltr", text: M.build.map }), "  ", h("span", { class: "ltr", text: chip }), "  ", h("span", { class: "ltr", text: M.build.compiler || "" })),
      controls),
    buildMaps(), tabs);
}
