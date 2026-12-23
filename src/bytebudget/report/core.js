/* Shared helpers, translation, state and the numbers derived from the model. */

const M = JSON.parse(document.getElementById("model").textContent);
const CATALOGUE = JSON.parse(document.getElementById("messages").textContent);
const SY = M.symbols;
const STACK = M.stack;

const store = {
  get(key) { try { return localStorage.getItem("bytebudget." + key); } catch (e) { return null; } },
  set(key, value) { try { localStorage.setItem("bytebudget." + key, value); } catch (e) { /* private window */ } },
};

const S = {
  lang: store.get("lang") || document.documentElement.dataset.lang || "en",
  theme: store.get("theme") || "auto",
  digits: store.get("digits") || "latin",
  view: "overview",
  sel: null,
  history: [],
  q: "",
  region: "all",
  kind: "all",
  origin: "all",
  flags: new Set(),
  sort: { key: "size", dir: -1 },
  mode: "table",
  srcFile: null,
  srcSort: "line",
  asmOpen: true,
};

/* ---------- translation ---------- */
function t(key, params) {
  let s = (CATALOGUE[S.lang] && CATALOGUE[S.lang][key]);
  if (s === undefined) s = CATALOGUE.en[key];
  if (s === undefined) return key;
  return params ? s.replace(/\{(\w+)\}/g, (m, k) => (k in params ? params[k] : m)) : s;
}
const isFa = () => S.lang === "fa";
const persianDigits = () => S.lang === "fa" && S.digits === "fa";
const PD = "۰۱۲۳۴۵۶۷۸۹";
function digitize(text) {
  if (!persianDigits()) return text;
  return String(text).replace(/(?<![A-Za-z_0-9])\d+(?:[.,]\d+)*(?![A-Za-z_0-9])/g,
    (m) => m.replace(/\d/g, (d) => PD[d]).replace(/,/g, "٬").replace(/\./g, "٫"));
}
const fmt = (n) => digitize(Math.round(n).toLocaleString("en"));
const pct = (x) => digitize(x.toFixed(1) + "%");
const hex = (n, width = 4) => "0x" + n.toString(16).toUpperCase().padStart(width, "0");
const bytes = (n) => fmt(n) + "\u00a0" + t(n === 1 ? "unit.byte" : "unit.bytes");
const share = (n, total) => (total ? pct((100 * n) / total) : "");

/* ---------- DOM ---------- */
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  if (props) {
    for (const [k, v] of Object.entries(props)) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") el.className = v;
      else if (k === "text") el.textContent = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else if (k === "style") Object.assign(el.style, v);
      else el.setAttribute(k, v === true ? "" : v);
    }
  }
  const add = (kid) => {
    if (kid === null || kid === undefined || kid === false) return;
    if (Array.isArray(kid)) kid.forEach(add);
    else el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  };
  kids.forEach(add);
  return el;
}
const ltr = (text, cls) => h("span", { class: "ltr " + (cls || ""), text });
const $ = (sel, root) => (root || document).querySelector(sel);

/* ---------- classification ---------- */
function category(s) {
  if (s.region === "ram") return "var";
  if (s.kind === "function") return s.origin === "user" ? "code" : s.origin === "library" ? "lib" : "other";
  if (s.kind === "const" || s.kind === "initial_values") return "data";
  return "other";
}
const CATS = ["code", "lib", "data", "var", "stack", "other"];
const catName = (c) => t("cat." + c);

function displayName(s) {
  return s.text !== undefined ? '"' + s.text + '"' : s.name;
}
function whereIs(s) {
  if (s.decl !== undefined && s.decl !== null && M.sources[s.decl]) {
    const src = M.sources[s.decl];
    return src.file + ":" + src.line;
  }
  return null;
}
function moduleName(s) {
  if (s.origin === "user" && s.module) return s.module;
  if (s.origin === "library") return t("group.library");
  if (s.origin === "startup") return t("group.startup");
  return t("group.nolabel");
}

/* ---------- derived data ---------- */
const flashSyms = SY.filter((s) => s.region === "flash");
const ramSyms = SY.filter((s) => s.region === "ram");
const flashUsed = M.totals.flash;
const ramUsed = M.totals.ram;
const chipFlash = M.chip && M.chip.flash ? M.chip.flash : null;
const chipRam = M.chip && M.chip.ram ? M.chip.ram : null;
const flashStart = M.memory.flash.start;

const users = new Map(); // variable id -> [[function id, mode]]
for (const s of SY) {
  if (s.kind !== "function" || !s.touches) continue;
  for (const [vid, mode] of s.touches) {
    if (!users.has(vid)) users.set(vid, []);
    users.get(vid).push([s.id, mode]);
  }
}

const lineStats = new Map(); // source index -> {bytes, cycles, fns}
for (const s of SY) {
  if (!s.lines) continue;
  for (const [idx, b, c] of s.lines) {
    const row = lineStats.get(idx) || { bytes: 0, cycles: 0, fns: new Set() };
    row.bytes += b; row.cycles += c; row.fns.add(s.id);
    lineStats.set(idx, row);
  }
}

function modeText(mode) {
  if (mode === 4) return t("mode.address");
  return (mode & 1 ? "R" : "") + (mode & 2 ? "W" : "");
}

/* What the flash and RAM are made of, by the five colours. */
function flashBuckets() {
  const sums = { code: 0, lib: 0, data: 0, other: 0 };
  for (const s of flashSyms) sums[category(s)] += s.size;
  return sums;
}

/* Stack facts used by the rulers and the stack view. */
// An inequality sign is mirrored inside right-to-left text: "\u2264 90" would be drawn as
// "90 \u2265", which reads as the opposite bound. A bound is therefore its own left-to-right
// isolate (U+2066 ... U+2069), so the sign stays in front of the number in every language.
function bound(status, text) {
  const sign = status === "bounded" ? "\u2264" : status === "partial" ? "\u2265" : "";
  return sign ? "\u2066" + sign + "\u00a0" + text + "\u2069" : text;
}

// The same with the unit after the isolate, so it follows the number the way the language reads.
const boundBytes = (status, n) => bound(status, fmt(n)) + "\u00a0" + t(n === 1 ? "unit.byte" : "unit.bytes");

const stackKind = STACK ? STACK.status : null; // exact | bounded | partial
const stackTotal = STACK ? STACK.total : 0;
