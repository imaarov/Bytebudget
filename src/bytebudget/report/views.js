/* The four views: overview, symbols, stack, source. */

const panel = (title, ...kids) => h("section", { class: "panel" }, title ? h("h2", { text: title }) : null, ...kids);

function icon(level) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 20 20");
  svg.setAttribute("class", "ico " + level);
  svg.setAttribute("aria-hidden", "true");
  const shapes = {
    error: '<circle cx="10" cy="10" r="8.2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M6.8 6.8l6.4 6.4M13.2 6.8l-6.4 6.4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    warn: '<path d="M10 2.6L18.2 16.8H1.8z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M10 8v4M10 14.2v.1" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    ok: '<circle cx="10" cy="10" r="8.2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M6.2 10.3l2.6 2.6 5-5.4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    info: '<circle cx="10" cy="10" r="8.2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M10 9v5M10 6v.1" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
  };
  svg.innerHTML = shapes[level] || shapes.info; // fixed markup above, no data in it
  return svg;
}

const symChip = (id) => {
  const s = SY[id];
  return h("button", { type: "button", class: "chip", title: displayName(s), onclick: () => select(id), onmouseenter: () => setHover(id), onmouseleave: () => setHover(null) }, displayName(s));
};

/* A ranked list of horizontal bars: the bar shows the share, the number is always printed. */
function rankList(items, total) {
  const max = Math.max(1, ...items.map((i) => i.value));
  return h("div", { class: "rank" }, items.map((i) => {
    const row = h("button", {
      type: "button", class: "rank-row" + (S.sel === i.id ? " on" : ""), "data-id": i.id,
      onclick: () => (i.id !== undefined ? select(i.id) : i.go && i.go()),
      onmouseenter: (e) => { if (i.id !== undefined) setHover(i.id); },
      onmouseleave: () => setHover(null),
    },
    h("span", { class: "nm code", text: i.label }),
    h("span", { class: "track" }, h("div", { class: "fill k-" + i.cat + (i.hatch ? " hatch" : ""), style: { width: (100 * i.value) / max + "%" } })),
    h("span", { class: "val num" }, i.valueText || bytes(i.value), total ? " " : "", total ? h("span", { class: "muted", text: share(i.value, total) }) : null));
    return row;
  }));
}

function segmented(parts) {
  const total = parts.reduce((a, p) => a + p.value, 0) || 1;
  return h("div", { class: "seg-bar", role: "img", "aria-label": parts.map((p) => p.label + " " + bytes(p.value)).join(", ") },
    parts.filter((p) => p.value > 0).map((p) => h("div", {
      class: "k-" + p.cat + (p.hatch ? " hatch" : ""), style: { width: (100 * p.value) / total + "%" }, title: p.label + ": " + bytes(p.value),
    }, (100 * p.value) / total >= 9 ? pct((100 * p.value) / total) : "")));
}

function breakdownTable(parts, total) {
  return h("table", { class: "breakdown" }, h("tbody", {}, parts.map((p) => h("tr", {},
    h("td", {}, h("i", { class: "sw k-" + p.cat + (p.hatch ? " hatch" : "") })),
    h("td", { text: p.label }),
    h("td", { class: "num", text: bytes(p.value) }),
    h("td", { class: "num muted", text: total ? share(p.value, total) : "" })))));
}

/* ======================= overview ======================= */
const LEVEL_ORDER = { error: 0, warn: 1, info: 2, ok: 3 };

function findingsPanel() {
  const items = M.insights.slice().sort((a, b) => LEVEL_ORDER[a.level] - LEVEL_ORDER[b.level]);
  return panel(t("ov.findings"), items.map((it) => h("div", { class: "finding" },
    icon(it.level),
    h("div", {},
      h("p", {}, h("span", { class: "lv", text: t("level." + it.level) }), it.text[S.lang] || it.text.en),
      it.symbols.length ? h("div", { class: "chips" }, it.symbols.filter((i) => i !== null).slice(0, 12).map(symChip)) : null))));
}

function flashPanel() {
  const sums = flashBuckets();
  const parts = ["code", "lib", "data", "other"].map((c) => ({ cat: c, label: catName(c), value: sums[c] }));
  const top = flashSyms.filter((s) => s.size).sort((a, b) => b.size - a.size).slice(0, 10)
    .map((s) => ({ id: s.id, label: displayName(s), value: s.size, cat: category(s) }));
  return panel(t("ov.flash"),
    h("p", { class: "lede", text: t("ov.flash.lede") }),
    segmented(parts), breakdownTable(parts, flashUsed),
    h("h3", { text: t("ov.biggest"), style: { marginBlockStart: "18px", marginBlockEnd: "6px" } }),
    rankList(top, flashUsed));
}

function ramPanel() {
  const free = chipRam ? Math.max(0, chipRam - ramUsed - stackTotal) : 0;
  const parts = [{ cat: "var", label: catName("var"), value: ramUsed }];
  if (STACK) parts.push({ cat: "stack", label: catName("stack") + " (" + t("status." + stackKind) + ")", value: stackTotal, hatch: stackKind === "bounded" });
  if (chipRam) parts.push({ cat: "other", label: t("fig.free"), value: free });
  const top = ramSyms.filter((s) => s.size).sort((a, b) => b.size - a.size).slice(0, 8)
    .map((s) => ({ id: s.id, label: s.scope ? s.scope + "::" + s.name : s.name, value: s.size, cat: "var" }));
  const rows = top.slice();
  if (STACK) rows.unshift({ label: t("cat.stack"), value: stackTotal, cat: "stack", hatch: stackKind === "bounded", go: () => setView("stack"),
    valueText: (stackKind === "bounded" ? "\u2264 " : stackKind === "partial" ? "\u2265 " : "") + bytes(stackTotal) });
  return panel(t("ov.ram"),
    h("p", { class: "lede", text: t("ov.ram.lede") }),
    segmented(parts), breakdownTable(parts, chipRam || ramUsed + stackTotal),
    h("h3", { text: t("ov.biggest.ram"), style: { marginBlockStart: "18px", marginBlockEnd: "6px" } }),
    rankList(rows, null));
}

function aboutPanel() {
  const items = ["sizes", "stack", "pointers", "interrupts", "names", "cycles", "scope"];
  return h("section", { class: "panel" }, h("details", { class: "about" },
    h("summary", { text: t("about.title") }),
    h("ul", {}, items.map((k) => h("li", { text: t("about." + k) })))));
}

function viewOverview() {
  return h("div", {}, h("div", { class: "cols overview" }, findingsPanel(), h("div", {}, flashPanel(), ramPanel())), h("div", { style: { marginBlockStart: "16px" } }, aboutPanel()));
}

/* ======================= symbols ======================= */
const kindGroup = (s) => (s.kind === "function" ? "function" : s.kind === "variable" ? "variable" : s.kind === "const" || s.kind === "initial_values" ? "const" : "other");

function haystack(s) {
  return [s.name, s.label, s.text || "", s.module || "", s.scope || "", hex(s.addr), whereIs(s) || ""].join(" ").toLowerCase();
}

function filteredSymbols() {
  const q = S.q.trim().toLowerCase();
  return SY.filter((s) => {
    if (S.region !== "all" && s.region !== S.region) return false;
    if (S.kind !== "all" && kindGroup(s) !== S.kind) return false;
    if (S.origin !== "all" && s.origin !== S.origin) return false;
    if (S.flags.has("unreachable") && s.reachable !== false) return false;
    if (S.flags.has("isr") && !s.interrupt) return false;
    if (S.flags.has("static") && !s.static) return false;
    return !q || haystack(s).includes(q);
  });
}

const SORTERS = {
  name: (a, b) => displayName(a).localeCompare(displayName(b)),
  kind: (a, b) => kindGroup(a).localeCompare(kindGroup(b)) || a.size - b.size,
  addr: (a, b) => a.region.localeCompare(b.region) || a.addr - b.addr,
  size: (a, b) => a.size - b.size,
  stack: (a, b) => (a.stack ? a.stack.need : -1) - (b.stack ? b.stack.need : -1),
};

function stackCell(s) {
  if (!s.stack) return "";
  const mark = s.stack.status === "bounded" ? "\u2264\u00a0" : s.stack.status === "partial" ? "\u2265\u00a0" : "";
  return mark + fmt(s.stack.need);
}

function flagTags(s) {
  const tags = [];
  if (s.interrupt) tags.push(h("span", { class: "tag isr", text: t("flag.isr", { n: s.interrupt.irq }) }));
  if (s.static) tags.push(h("span", { class: "tag", text: t("flag.static") }));
  if (s.reachable === false) tags.push(h("span", { class: "tag", text: t("flag.unreachable") }));
  if (s.address_taken) tags.push(h("span", { class: "tag", text: t("flag.pointer") }));
  if (s.kind === "unlabeled") tags.push(h("span", { class: "tag", text: t("flag.nolabel") }));
  return tags;
}

let rowLimit = 300;
function symbolsTable(list) {
  const key = S.sort.key, dir = S.sort.dir;
  const sorted = list.slice().sort((a, b) => dir * (SORTERS[key](a, b) || a.addr - b.addr));
  const max = Math.max(1, ...list.map((s) => s.size));
  const th = (k, label, cls) => h("th", { class: cls || "", scope: "col", "aria-sort": S.sort.key === k ? (S.sort.dir > 0 ? "ascending" : "descending") : "none" },
    h("button", { type: "button", onclick: () => { S.sort = { key: k, dir: S.sort.key === k ? -S.sort.dir : k === "name" || k === "addr" ? 1 : -1 }; renderMain(); } }, label));
  const shown = sorted.slice(0, rowLimit);
  const body = h("tbody", {}, shown.map((s) => {
    const where = whereIs(s);
    return h("tr", { tabindex: "0", "data-id": s.id, class: S.sel === s.id ? "on" : "", "aria-selected": S.sel === s.id ? "true" : null },
      h("td", { class: "name" },
        h("span", { class: "nm-main", text: displayName(s) }),
        s.scope ? h("div", { class: "nm-sub" }, t("sym.in"), " ", ltr(s.scope, "code")) : null),
      h("td", {}, h("span", { class: "kind-sw k-" + category(s) }), t("kind." + s.kind)),
      h("td", {}, ltr(hex(s.addr), "code")),
      h("td", { class: "r" }, h("div", { class: "sizebar" }, h("i", { class: "k-" + category(s), style: { width: Math.max(1, (110 * s.size) / max) + "px" } }), h("span", { class: "num", text: fmt(s.size) }))),
      h("td", { class: "r num", text: stackCell(s) }),
      h("td", {}, where ? ltr(where, "code") : s.origin === "user" && s.module ? ltr(s.module, "code") : h("span", { class: "muted", text: moduleName(s) })),
      h("td", {}, flagTags(s)));
  }));
  body.addEventListener("click", (e) => { const tr = e.target.closest("tr"); if (tr) select(+tr.dataset.id); });
  body.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.matches("tr")) { e.preventDefault(); select(+e.target.dataset.id); } });
  body.addEventListener("mousemove", (e) => { const tr = e.target.closest("tr"); setHover(tr ? +tr.dataset.id : null); });
  body.addEventListener("mouseleave", () => setHover(null));
  const more = sorted.length > shown.length
    ? h("button", { type: "button", class: "toggle", style: { marginBlockStart: "10px" }, onclick: () => { rowLimit += 400; renderMain(); } }, t("sym.more", { n: fmt(sorted.length - shown.length) }))
    : null;
  return h("div", {},
    h("div", { class: "scroll" }, h("table", { class: "grid" },
      h("caption", { class: "sr", text: t("sym.caption") }),
      h("thead", {}, h("tr", {}, th("name", t("col.name")), th("kind", t("col.kind")), th("addr", t("col.addr")), th("size", t("col.size"), "r"), th("stack", t("col.stack"), "r"),
        h("th", { scope: "col", text: t("col.where") }), h("th", { scope: "col", text: t("col.flags") }))),
      body)),
    more);
}

/* ---------- treemap ---------- */
function layoutTree(items, x, y, w, hh) {
  const total = items.reduce((a, i) => a + i.v, 0);
  if (!total || w <= 0 || hh <= 0) return;
  const k = (w * hh) / total;
  let i = 0;
  while (i < items.length) {
    const side = Math.min(w, hh);
    const worst = (areas, sum) => { const mx = Math.max(...areas), mn = Math.min(...areas); return Math.max((side * side * mx) / (sum * sum), (sum * sum) / (side * side * mn)); };
    let areas = [items[i].v * k], sum = areas[0], j = i + 1;
    while (j < items.length) {
      const a = items[j].v * k;
      if (worst(areas.concat(a), sum + a) <= worst(areas, sum)) { areas.push(a); sum += a; j++; } else break;
    }
    const row = items.slice(i, j), thick = sum / side;
    let off = 0;
    if (w >= hh) {
      for (const it of row) { const len = (it.v * k) / thick; it.r = { x, y: y + off, w: thick, h: len }; off += len; }
      x += thick; w -= thick;
    } else {
      for (const it of row) { const len = (it.v * k) / thick; it.r = { x: x + off, y, w: len, h: thick }; off += len; }
      y += thick; hh -= thick;
    }
    i = j;
  }
}

function treemap(list) {
  const region = S.region === "ram" ? "ram" : "flash";
  const syms = list.filter((s) => s.region === region && s.size > 0);
  const groups = new Map();
  for (const s of syms) {
    const g = moduleName(s);
    if (!groups.has(g)) groups.set(g, { name: g, v: 0, kids: [] });
    const grp = groups.get(g);
    grp.v += s.size; grp.kids.push({ s, v: s.size });
  }
  const list2 = [...groups.values()].sort((a, b) => b.v - a.v);
  const box = h("div", { class: "treemap", role: "group", "aria-label": t("tm.aria") });
  const draw = () => {
    box.replaceChildren();
    const W = box.clientWidth, H = box.clientHeight;
    if (!list2.length || !W) return;
    layoutTree(list2, 0, 0, W, H);
    for (const g of list2) {
      const r = g.r;
      if (!r) continue;
      const title = 16, pad = 2;
      const gEl = h("div", { class: "tm-group", style: { left: r.x + "px", top: r.y + "px", width: r.w + "px", height: r.h + "px" } },
        r.w > 44 && r.h > 24 ? h("div", { class: "tm-title ltr", text: g.name + "  " + fmt(g.v) }) : null);
      const inner = { x: pad, y: r.h > 40 ? title : pad, w: r.w - 2 * pad, h: r.h - (r.h > 40 ? title : pad) - pad };
      g.kids.sort((a, b) => b.v - a.v);
      layoutTree(g.kids, inner.x, inner.y, inner.w, inner.h);
      for (const k of g.kids) {
        if (!k.r) continue;
        const c = k.r, s = k.s;
        const label = c.w > 54 && c.h > 30;
        gEl.append(h("button", {
          type: "button", class: "tm-cell k-" + category(s), "data-id": s.id, "aria-label": displayName(s) + ", " + bytes(s.size),
          style: { left: c.x + "px", top: c.y + "px", width: Math.max(0, c.w) + "px", height: Math.max(0, c.h) + "px" },
        }, label ? [h("b", { text: displayName(s) }), fmt(s.size)] : null));
      }
      box.append(gEl);
    }
  };
  box.addEventListener("mousemove", (e) => {
    const c = e.target.closest(".tm-cell");
    if (!c) { hideTip(); return; }
    showTip(e, symbolTip(SY[+c.dataset.id])); setHover(+c.dataset.id);
  });
  box.addEventListener("mouseleave", () => { hideTip(); setHover(null); });
  box.addEventListener("click", (e) => { const c = e.target.closest(".tm-cell"); if (c) select(+c.dataset.id); });
  requestAnimationFrame(draw);
  new ResizeObserver(() => draw()).observe(box);
  return list2.length ? box : h("p", { class: "empty", text: t("sym.none") });
}

function viewSymbols() {
  const list = filteredSymbols();
  const flashSum = list.filter((s) => s.region === "flash").reduce((a, s) => a + s.size, 0);
  const ramSum = list.filter((s) => s.region === "ram").reduce((a, s) => a + s.size, 0);
  const sel = (key, options, label) => h("select", { "aria-label": label, onchange: (e) => { S[key] = e.target.value; rowLimit = 300; renderMain(); } },
    options.map(([v, l]) => h("option", { value: v, selected: S[key] === v ? "selected" : null, text: l })));
  const flag = (f) => h("button", { type: "button", class: "toggle", "aria-pressed": String(S.flags.has(f)), onclick: () => { S.flags.has(f) ? S.flags.delete(f) : S.flags.add(f); renderMain(); } }, t("flag.filter." + f));
  const input = h("input", { type: "search", id: "search", value: S.q, placeholder: t("sym.search"), "aria-label": t("sym.search"), autocomplete: "off", spellcheck: "false", dir: "auto" });
  input.addEventListener("input", () => {
    S.q = input.value; rowLimit = 300;
    clearTimeout(input._t);
    input._t = setTimeout(() => { renderMain(); const again = $("#search"); again.focus(); again.setSelectionRange(S.q.length, S.q.length); }, 120);
  });
  const view = h("div", { class: "seg", role: "group", "aria-label": t("sym.view") },
    ["table", "treemap"].map((m) => h("button", { type: "button", "aria-pressed": String(S.mode === m), onclick: () => { S.mode = m; renderMain(); } }, t("sym.mode." + m))));
  const tools = h("div", { class: "tools" },
    h("div", { class: "search" }, input),
    sel("region", [["all", t("region.all")], ["flash", t("region.flash")], ["ram", t("region.ram")]], t("col.region")),
    sel("kind", [["all", t("kindf.all")], ["function", t("kindf.function")], ["variable", t("kindf.variable")], ["const", t("kindf.const")], ["other", t("kindf.other")]], t("col.kind")),
    sel("origin", [["all", t("origin.all")], ["user", t("origin.user")], ["library", t("origin.library")]], t("col.origin")),
    flag("unreachable"), flag("isr"), flag("static"), view);
  const counts = h("p", { class: "count-line", role: "status" }, t("sym.count", { n: fmt(list.length), total: fmt(SY.length) }), "  ",
    flashSum ? t("sym.flashsum", { n: fmt(flashSum) }) + "  " : "", ramSum ? t("sym.ramsum", { n: fmt(ramSum) }) : "");
  return panel(null, tools, counts, list.length ? (S.mode === "table" ? symbolsTable(list) : treemap(list)) : h("p", { class: "empty", text: t("sym.none") }));
}

/* ======================= stack ======================= */
function stackSummary() {
  const bits = h("dl", { class: "kv" });
  const add = (k, v) => { bits.append(h("dt", { text: k }), h("dd", { class: "num" }, v)); };
  add(t("stack.worst"), (stackKind === "bounded" ? "\u2264 " : stackKind === "partial" ? "\u2265 " : "") + bytes(stackTotal));
  add(t("stack.main"), bytes(STACK.breakdown.main));
  add(t("stack.irq"), bytes(STACK.breakdown.interrupt));
  if (STACK.breakdown.tli) add(t("stack.tli"), bytes(STACK.breakdown.tli));
  add(t("stack.varsend"), h("span", {}, bytes(STACK.variables_end), " (", ltr(hex(STACK.variables_end), "code"), ")"));
  if (STACK.room !== null && STACK.room !== undefined) {
    add(t("stack.room"), bytes(STACK.room));
    add(t("stack.free"), (STACK.free < 0 ? "\u2212" : "") + bytes(Math.abs(STACK.free)) + (stackKind === "bounded" ? " " + t("stack.atleast") : stackKind === "partial" ? " " + t("stack.atmost") : ""));
  }
  add(t("stack.nesting"), t("nesting." + STACK.nesting));
  return panel(t("stack.title"),
    h("p", { style: { marginBlockEnd: "10px" } }, h("span", { class: "state" }, icon(stackKind === "exact" ? "ok" : "warn"), t("status." + stackKind))),
    h("p", { class: "lede", text: t("stack.sum." + stackKind) }),
    bits);
}

function towersPanel() {
  const max = Math.max(...STACK.towers.map((x) => x.total), 1);
  const px = Math.min(5, 300 / max);
  const cols = STACK.towers.map((tw) => {
    const layers = tw.layers.map((l) => ({ ...l, sym: l.fn !== null ? SY[l.fn] : null }));
    const tower = h("div", { class: "tower", role: "img", "aria-label": tw.name + ", " + bytes(tw.total) });
    if (tw.context) tower.append(h("div", { class: "layer ctx", style: { height: Math.max(3, tw.context * px) + "px" }, title: t("stack.context", { n: tw.context }) }, tw.context * px >= 14 ? h("span", { text: t("stack.ctx") }) : null));
    for (const l of layers) {
      const size = l.frame + l.ret;
      if (!size) continue;
      const lib = l.sym && l.sym.origin !== "user";
      const el = h("button", {
        type: "button", class: "layer" + (lib ? " lib" : ""), style: { height: Math.max(3, size * px) + "px" }, tabindex: "-1",
        onclick: () => l.sym && select(l.sym.id),
        onmousemove: (e) => showTip(e, [h("b", { text: l.name }), h("span", { text: t("stack.layer", { frame: l.frame, ret: l.ret }) })]),
        onmouseleave: hideTip,
      }, size * px >= 15 ? h("span", { text: l.name }) : null, l.ret ? h("i", { class: "ret", style: { width: "10px" } }) : null);
      tower.append(el);
    }
    const head = tw.kind === "main" ? "main" : tw.kind === "tli" ? "TLI" : "IRQ" + tw.irq;
    return h("div", { class: "tower-col" }, h("h3", {}, head, " ", h("span", { class: "muted ltr code", text: tw.name !== "main" ? tw.name : "" })), tower,
      h("div", { class: "base", text: hex((chipRam || ramUsed + stackTotal) - 1) + "  " + t("stack.base") }),
      h("div", { class: "num" }, h("b", { text: bytes(tw.total) })));
  });
  const parts = [t("stack.sum.formula", { main: fmt(STACK.breakdown.main), irq: fmt(STACK.breakdown.interrupt), total: fmt(stackTotal) })];
  const tables = STACK.towers.map((tw) => {
    let run = tw.context || 0;
    const rows = tw.layers.map((l, i) => { run += l.frame + l.ret; return { l, run }; });
    return h("details", { open: tw.kind === "main" ? "open" : null },
      h("summary", { style: { cursor: "pointer", fontWeight: "650" }, text: t("stack.chain", { name: tw.kind === "main" ? "main" : tw.name }) }),
      h("div", { class: "scroll" }, h("table", { class: "grid", style: { minWidth: "420px" } },
        h("thead", {}, h("tr", {}, h("th", { scope: "col", text: t("col.func") }), h("th", { class: "r", scope: "col", text: t("stack.col.frame") }), h("th", { class: "r", scope: "col", text: t("stack.col.ret") }), h("th", { class: "r", scope: "col", text: t("stack.col.run") }))),
        h("tbody", {}, tw.context ? h("tr", {}, h("td", { text: t("stack.ctx") }), h("td", { class: "r num", text: fmt(tw.context) }), h("td", { class: "r" }), h("td", { class: "r num", text: fmt(tw.context) })) : null,
          rows.map(({ l, run: r }) => h("tr", { onclick: () => l.fn !== null && select(l.fn), tabindex: "0" },
            h("td", {}, h("span", { class: "nm-main", text: l.name })), h("td", { class: "r num", text: fmt(l.frame) }), h("td", { class: "r num", text: fmt(l.ret) }), h("td", { class: "r num", text: fmt(r) })))))));
  });
  return panel(t("stack.towers"), h("p", { class: "lede", text: t("stack.towers.lede") }),
    h("div", { class: "stack-grid" },
      h("div", {}, h("div", { class: "towers" }, cols),
        STACK.nesting === "none" ? h("p", { class: "muted", style: { marginBlockStart: "6px", maxWidth: "46ch" }, text: parts[0] }) : null,
        h("div", { class: "legend", style: { marginBlockStart: "8px" } },
          h("span", {}, h("i", { class: "sw k-code" }), t("stack.leg.user")), h("span", {}, h("i", { class: "sw k-lib" }), t("stack.leg.lib")),
          h("span", {}, h("i", { class: "sw k-other" }), t("stack.ctx")), h("span", {}, t("stack.leg.ret")))),
      h("div", {}, tables)));
}

function reasonsPanel() {
  const groups = new Map();
  for (const p of STACK.problems) {
    const k = p.code + "|" + p.unit;
    if (!groups.has(k)) groups.set(k, { ...p, sites: [] });
    groups.get(k).sites.push(p.address);
  }
  const list = [...groups.values()];
  if (!list.length && !STACK.pointer_targets.length) return null;
  const items = list.map((g) => h("div", { class: "reason" + (g.effect === "lower" ? " low" : "") },
    h("p", {}, h("b", { text: (g.title && (g.title[S.lang] || g.title.en)) || g.code }), g.unit ? [" ", t("stack.in"), " ", ltr(g.unit, "code")] : null,
      g.sites.length > 1 ? " \u00d7" + fmt(g.sites.length) : ""),
    h("p", { class: "muted", text: (g.help && (g.help[S.lang] || g.help.en)) || "" }),
    h("p", { class: "muted" }, h("i", { text: t("stack.eff." + g.effect) })),
    g.sites.filter((a) => a !== null).length ? h("p", { class: "muted" }, t("stack.at"), " ", g.sites.filter((a) => a !== null).slice(0, 6).map((a) => ltr(hex(a) + " ", "code"))) : null));
  const targets = STACK.pointer_targets.length
    ? h("div", {}, h("h3", { text: t("stack.targets"), style: { marginBlockStart: "14px" } }), h("p", { class: "muted", text: t("stack.targets.lede") }),
        h("div", { class: "chips" }, STACK.pointer_targets.map((p) => p.fn !== null ? symChip(p.fn) : h("span", { class: "chip plain ltr", text: p.name }))))
    : null;
  return panel(t("stack.why"), h("p", { class: "lede", text: t("stack.why.lede") }), h("div", { class: "reasons" }, items), targets);
}

function treeNode(id, path, depth) {
  const s = SY[id];
  const onPath = STACK.towers.some((tw) => tw.layers.some((l) => l.fn === id));
  const callees = (s.calls || []).filter((c) => SY[c].kind === "function");
  const recursive = path.includes(id);
  const li = h("li", { role: "treeitem", "aria-expanded": callees.length && !recursive ? "false" : null });
  const row = h("button", { type: "button", class: "row", onclick: (e) => {
    if (e.target.closest(".name-hit") || !callees.length || recursive) { select(id); return; }
    toggle();
  } },
  h("span", { class: "twist", "aria-hidden": "true", text: callees.length && !recursive ? "\u25B8" : "" }),
  h("span", { class: "nm-main name-hit" + (onPath ? " path" : ""), text: s.name, onclick: (e) => { e.stopPropagation(); select(id); } }),
  recursive ? h("span", { class: "tag", text: t("tree.recursion") }) : null,
  s.via_pointer ? h("span", { class: "tag", text: t("tree.viaptr") }) : null,
  s.origin !== "user" ? h("span", { class: "tag", text: t("origin.library") }) : null,
  h("span", { class: "need num" }, s.stack ? stackCell(s) + " " + t("unit.b") : ""));
  li.append(row);
  let open = false, ul = null;
  function toggle() {
    open = !open;
    li.setAttribute("aria-expanded", String(open));
    row.firstChild.textContent = open ? "\u25BE" : "\u25B8";
    if (open && !ul) {
      ul = h("ul", { role: "group" });
      callees.slice().sort((a, b) => ((SY[b].stack || {}).need || 0) - ((SY[a].stack || {}).need || 0)).forEach((c) => ul.append(treeNode(c, path.concat(id), depth + 1)));
      li.append(ul);
    } else if (ul) ul.hidden = !open;
  }
  if (depth === 0) toggle();
  return li;
}

function treePanel() {
  const mainSym = SY.find((s) => s.kind === "function" && s.name === "main" && s.origin === "user");
  const roots = [];
  if (mainSym) roots.push(mainSym.id);
  for (const i of STACK.interrupts) if (i.fn !== null && i.fn !== undefined && !roots.includes(i.fn) && i.kind !== "trap") roots.push(i.fn);
  return panel(t("stack.tree"), h("p", { class: "lede", text: t("stack.tree.lede") }),
    h("ul", { class: "tree", role: "tree", "aria-label": t("stack.tree") }, roots.map((r) => treeNode(r, [], 0))));
}

function viewStack() {
  if (!STACK) return panel(t("stack.title"), h("p", { class: "empty", text: t("stack.none") }));
  return h("div", {}, stackSummary(), towersPanel(), reasonsPanel(), treePanel());
}

/* ======================= source ======================= */
function viewSource() {
  const files = M.files;
  if (!files.length) return panel(t("src.title"), h("p", { class: "empty", text: t("src.none") }));
  if (!S.srcFile || !files.some((f) => f.file === S.srcFile)) S.srcFile = files[0].file;
  const total = files.reduce((a, f) => a + f.bytes, 0);
  const rank = rankList(files.map((f) => ({ label: f.file, value: f.bytes, cat: "code", go: () => { S.srcFile = f.file; renderMain(); } })), total);
  rank.querySelectorAll(".rank-row").forEach((row, i) => { if (files[i].file === S.srcFile) row.classList.add("on"); });
  const rows = [];
  M.sources.forEach((src, idx) => { if (src.file === S.srcFile && lineStats.has(idx)) rows.push({ src, idx, st: lineStats.get(idx) }); });
  rows.sort(S.srcSort === "bytes" ? (a, b) => b.st.bytes - a.st.bytes : (a, b) => a.src.line - b.src.line);
  const max = Math.max(1, ...rows.map((r) => r.st.bytes));
  const sortBtn = (k) => h("button", { type: "button", class: "toggle", "aria-pressed": String(S.srcSort === k), onclick: () => { S.srcSort = k; renderMain(); } }, t("src.sort." + k));
  const table = h("div", { class: "scroll" }, h("table", { class: "grid" },
    h("caption", { class: "sr", text: t("src.caption", { file: S.srcFile }) }),
    h("thead", {}, h("tr", {}, h("th", { class: "r", scope: "col", text: t("src.line") }), h("th", { scope: "col", text: t("src.code") }), h("th", { class: "r", scope: "col", text: t("src.bytes") }),
      h("th", { class: "r", scope: "col", text: t("src.cycles") }), h("th", { scope: "col", text: t("col.func") }))),
    h("tbody", {}, rows.map(({ src, st }) => h("tr", { tabindex: "0", onclick: () => select([...st.fns][0]), onkeydown: (e) => { if (e.key === "Enter") select([...st.fns][0]); } },
      h("td", { class: "r num", text: String(src.line) }),
      h("td", {}, h("span", { class: "nm-main", style: { whiteSpace: "pre-wrap" }, text: src.text })),
      h("td", { class: "r" }, h("div", { class: "sizebar" }, h("i", { class: "k-code", style: { width: Math.max(1, (110 * st.bytes) / max) + "px" } }), h("span", { class: "num", text: fmt(st.bytes) }))),
      h("td", { class: "r num", text: fmt(st.cycles) }),
      h("td", {}, [...st.fns].slice(0, 3).map((f) => h("span", { class: "tag ltr", text: SY[f].name }))))))));
  return h("div", { class: "cols src" },
    panel(t("src.files"), h("p", { class: "lede", text: t("src.files.lede") }), rank),
    panel(S.srcFile, h("p", { class: "lede", text: t("src.lines.lede") }), h("div", { class: "tools" }, sortBtn("line"), sortBtn("bytes")), table));
}
