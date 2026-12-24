/* The details drawer: one place for a function, a variable or a constant. */

function kv(pairs) {
  const dl = h("dl", { class: "kv" });
  for (const [k, v] of pairs) if (v !== null && v !== undefined && v !== "") dl.append(h("dt", { text: k }), h("dd", { class: "num" }, v));
  return dl;
}

function hexdump(hexString, base) {
  const rows = [];
  for (let off = 0; off < hexString.length / 2; off += 16) {
    const chunk = [];
    for (let i = off; i < Math.min(off + 16, hexString.length / 2); i++) chunk.push(parseInt(hexString.substr(i * 2, 2), 16));
    const hx = chunk.map((b) => b.toString(16).padStart(2, "0")).join(" ").padEnd(47, " ");
    const asc = chunk.map((b) => (b >= 32 && b < 127 ? String.fromCharCode(b) : ".")).join("");
    rows.push(hex(base + off) + "  " + hx + "  " + asc);
  }
  return h("pre", { class: "hex", tabindex: "0", "aria-label": t("dr.hexdump") }, rows.join("\n"));
}

function asmTable(s) {
  const body = h("tbody");
  let last = null;
  for (const [addr, bytesHex, text, cycles, srcIdx, flag] of s.asm) {
    if (srcIdx !== null && srcIdx !== undefined && srcIdx !== last) {
      const src = M.sources[srcIdx];
      body.append(h("tr", { class: "src" }, h("td", { colspan: "4" }, h("span", { class: "mono ltr", text: src.file + ":" + src.line }), "  ", h("span", { class: "mono ltr", text: src.text }))));
      last = srcIdx;
    }
    const note = flag ? "  ; " + t("asm.flag." + flag) : "";
    body.append(h("tr", { class: flag ? "flag" : "" },
      h("td", { class: "a", text: hex(addr) }), h("td", { class: "b", text: bytesHex }), h("td", { text: text + note }), h("td", { class: "c", text: cycles === null || cycles === undefined ? "" : String(cycles) })));
  }
  return h("div", { class: "scroll" }, h("table", { class: "asm" },
    h("thead", {}, h("tr", { class: "sr" }, h("th", { text: t("col.addr") }), h("th", { text: t("asm.bytes") }), h("th", { text: t("asm.insn") }), h("th", { text: t("asm.cycles") }))),
    body));
}

function sourceLinesTable(s) {
  const rows = (s.lines || []).filter(([idx]) => M.sources[idx]).sort((a, b) => M.sources[a[0]].line - M.sources[b[0]].line);
  if (!rows.length) return null;
  const max = Math.max(1, ...rows.map((r) => r[1]));
  return h("div", { class: "scroll" }, h("table", { class: "grid", style: { minWidth: "380px" } },
    h("thead", {}, h("tr", {}, h("th", { class: "r", scope: "col", text: t("src.line") }), h("th", { scope: "col", text: t("src.code") }), h("th", { class: "r", scope: "col", text: t("src.bytes") }))),
    h("tbody", {}, rows.map(([idx, b]) => h("tr", {},
      h("td", { class: "r num", text: String(M.sources[idx].line) }),
      h("td", {}, h("span", { class: "nm-main", style: { whiteSpace: "pre-wrap" }, text: M.sources[idx].text })),
      h("td", { class: "r" }, h("div", { class: "sizebar" }, h("i", { class: "k-code", style: { width: Math.max(1, (70 * b) / max) + "px" } }), h("span", { class: "num", text: fmt(b) }))))))));
}

function usersList(s) {
  const list = users.get(s.id) || [];
  if (!list.length) return h("p", { class: "note", text: t("dr.nousers") });
  return h("div", { class: "chips" }, list.map(([fid, mode]) => h("span", { style: { display: "inline-flex" } }, symChip(fid), h("span", { class: "mode", text: modeText(mode), title: t("mode.help") }))));
}

function drawerFor(s) {
  const region = s.region === "flash" ? flashUsed : ramUsed;
  const tags = [h("span", { class: "tag", text: t("kind." + s.kind) }), h("span", { class: "tag", text: t("origin." + (s.origin || "unknown")) })];
  flagTags(s).forEach((x) => tags.push(x));
  const head = h("div", { class: "dr-head" },
    h("div", { class: "dr-tools" },
      S.history.length ? h("button", { type: "button", onclick: back, "aria-label": t("dr.back"), title: t("dr.back"), text: isFa() ? "\u2192" : "\u2190" }) : null,
      h("button", { type: "button", onclick: closeDrawer, "aria-label": t("dr.close"), title: t("dr.close"), text: "\u2715" })),
    h("span", { class: "nm-main", text: displayName(s) }),
    s.scope ? h("div", { class: "nm-sub" }, t("sym.in"), " ", ltr(s.scope, "code")) : null,
    s.text !== undefined ? h("div", { class: "nm-sub ltr code", text: s.name }) : null,
    h("div", { style: { marginBlockStart: "6px" } }, tags));
  const body = h("div", { class: "dr-body" });
  const range = hex(s.addr) + (s.size ? "\u2013" + hex(s.addr + s.size - 1) : "");
  const where = whereIs(s);
  body.append(kv([
    [t("col.addr"), ltr(range, "code")],
    [t("col.size"), h("span", {}, bytes(s.size), " ", h("span", { class: "muted", text: "(" + share(s.size, region) + " " + t(s.region === "flash" ? "dr.ofFlash" : "dr.ofRam") + ")" }))],
    [t("dr.section"), ltr(s.area, "code")],
    [t("dr.module"), s.origin === "user" && s.module ? ltr(s.module, "code") : moduleName(s)],
    [t("dr.declared"), where ? ltr(where, "code") : null],
    [t("dr.label"), s.label !== s.name ? ltr(s.label, "code") : null],
    s.init_flash ? [t("dr.initflash"), bytes(s.init_flash)] : null,
  ].filter(Boolean)));

  if (s.kind === "function") {
    if (s.stack) {
      const mark = s.stack.status === "bounded" ? t("status.bounded") : s.stack.status === "partial" ? t("status.partial") : t("status.exact");
      body.append(h("div", {}, h("h3", { text: t("dr.stack") }),
        h("div", { class: "stat-line" }, h("span", {}, t("dr.stack.own"), " ", h("b", { text: bytes(s.stack.own) })), h("span", {}, t("dr.stack.need"), " ", h("b", { text: stackCell(s) + " " + t("unit.b") })), h("span", { class: "tag", text: mark })),
        h("p", { class: "muted", text: t("dr.stack.help") })));
    }
    if (s.interrupt) body.append(h("p", { class: "note", text: t("dr.isr", { n: s.interrupt.irq, slot: s.interrupt.slot }) }));
    if (s.reachable === false && !(s.via && s.via.how === "module")) body.append(h("p", { class: "note", text: s.iret ? t("dr.unwired") : t("dr.unreachable") }));
    const why = whySection(s);
    if (why) body.append(why);
    if (s.address_taken) body.append(h("p", { class: "note", text: t("dr.addrtaken") }));
    if (s.via_pointer) body.append(h("p", { class: "note", text: t("dr.viaptr") }));
    if ((s.calls || []).length) body.append(h("div", {}, h("h3", { text: t("dr.calls") }), h("div", { class: "chips" }, s.calls.map(symChip))));
    if ((s.called_by || []).length) body.append(h("div", {}, h("h3", { text: t("dr.calledby") }), h("div", { class: "chips" }, s.called_by.map(symChip))));
    if ((s.touches || []).length) {
      body.append(h("div", {}, h("h3", { text: t("dr.touches") }), h("div", { class: "chips" }, s.touches.map(([vid, mode]) => h("span", { style: { display: "inline-flex" } }, symChip(vid), h("span", { class: "mode", text: modeText(mode), title: t("mode.help") }))))));
    }
    if ((s.io || []).length) body.append(h("div", {}, h("h3", { text: t("dr.io") }), h("div", { class: "chips" }, s.io.map((a) => h("span", { class: "chip ltr", text: hex(a) }))), h("p", { class: "muted", text: t("dr.io.help") })));
    const lines = sourceLinesTable(s);
    if (lines) body.append(h("div", {}, h("h3", { text: t("dr.lines") }), lines));
    if (s.asm && s.asm.length) {
      body.append(h("details", { open: s.asm.length <= 90 ? "open" : null },
        h("summary", { style: { cursor: "pointer", fontWeight: "650" }, text: t("dr.asm", { n: fmt(s.asm.length) }) }),
        h("p", { class: "muted", text: t("dr.asm.help") }), asmTable(s)));
    }
  } else if (s.kind === "variable") {
    body.append(h("div", {}, h("h3", { text: t("dr.usedby") }), usersList(s), h("p", { class: "muted", text: t("dr.usedby.help") })));
  } else if (s.kind === "initial_values") {
    if (s.of !== undefined && s.of !== null) body.append(h("div", {}, h("h3", { text: t("dr.initof") }), h("div", { class: "chips" }, symChip(s.of))));
    if (s.data) body.append(h("div", {}, h("h3", { text: t("dr.bytes") }), hexdump(s.data, s.addr)));
  } else if (s.kind === "const") {
    if (s.text !== undefined) body.append(h("div", {}, h("h3", { text: t("dr.text") }), h("pre", { class: "hex", style: { whiteSpace: "pre-wrap" }, text: '"' + s.text + '"' })));
    if (s.data) body.append(h("div", {}, h("h3", { text: t("dr.bytes") }), hexdump(s.data, s.addr)));
    const u = users.get(s.id);
    if (u && u.length) body.append(h("div", {}, h("h3", { text: t("dr.usedby") }), usersList(s)));
  } else if (s.kind === "vectors") {
    body.append(h("p", { class: "note", text: t("dr.vectors") }));
  } else if (s.kind === "unlabeled") {
    body.append(h("p", { class: "note", text: t("dr.unlabeled") }));
  }
  return [head, body];
}

/* Why a function is in the firmware: the chain of calls from main or an interrupt, or the next best thing the map proves. */
function whySection(s) {
  const v = s.via;
  if (!v || (v.how === "root" && v.kind !== "main")) return null;
  const parts = [h("h3", { text: t("dr.why") })];
  if (v.how === "root") parts.push(h("p", { class: "muted", text: t("dr.why.main") }));
  else if (v.how === "calls") {
    const items = [];
    v.chain.forEach((id, i) => {
      if (i) items.push(h("span", { class: "arrow", "aria-hidden": "true", text: isFa() ? "\u2190" : "\u2192" }));
      items.push(id === s.id ? h("span", { class: "chip here", "aria-current": "true", text: displayName(SY[id]) }) : symChip(id));
    });
    parts.push(h("div", { class: "chain" }, items), h("p", { class: "muted", text: t("dr.why.calls") }));
  } else if (v.how === "pointer") parts.push(h("p", { class: "note", text: t("dr.why.pointer") }));
  else if (v.how === "module") {
    parts.push(h("p", { class: "note", text: t("dr.why.module") }),
      h("div", {}, h("h3", { text: t("dr.why.with") }), h("div", { class: "chips" }, symChip(v.with)), h("p", { class: "muted" }, ltr(v.module + ".rel", "code"))));
  }
  return h("div", {}, parts);
}

function renderDrawer() {
  const drawer = $("#drawer"), shell = $(".shell");
  if (S.sel === null) {
    drawer.hidden = true; shell.classList.remove("has-drawer"); drawer.replaceChildren();
    return;
  }
  drawer.hidden = false; shell.classList.add("has-drawer");
  drawer.replaceChildren(...drawerFor(SY[S.sel]));
  drawer.setAttribute("aria-label", t("dr.aria", { name: displayName(SY[S.sel]) }));
}
