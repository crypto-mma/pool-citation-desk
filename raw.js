"use strict";
// Read-only viewer for one stored response: raw.html?file=<sha256>.json&receipt=<sha256>.json|capture
// Every path is relative, so the viewer works under any sub-path and on a static host.
const STRINGS = window.POOL_DESK_STRINGS;
const params = new URLSearchParams(location.search);
const pick = value => (value in STRINGS ? value : null);
const cookie = (document.cookie.match(/(?:^|;\s*)pool_desk_lang=(en|ko)(?:;|$)/) || [])[1];
let lang = pick(params.get("lang")) || pick(cookie) || "en";
const t = (key, vars = {}) => (STRINGS[lang][key] ?? STRINGS.en[key] ?? key).replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "");
const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[ch]));
const clock = at => at ? String(at).replace("T", " ").replace(/(\.\d+)?Z$/, "") : "—";
const NAME = /^[0-9a-f]{64}\.(json|txt|capture)$/;
const file = NAME.test(params.get("file") || "") ? params.get("file") : null;
const receipt = NAME.test(params.get("receipt") || "") ? params.get("receipt") : null;
let state = null;

function applyStatic() {
  document.documentElement.lang = lang;
  for (const node of document.querySelectorAll("[data-t]")) node.textContent = t(node.dataset.t);
  for (const a of document.querySelectorAll("[data-lang]")) {
    if (a.dataset.lang === lang) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
  }
}

function parseReceipt(text, name) {
  if (name.endsWith(".capture")) return Object.fromEntries(text.split("\n").filter(Boolean).map(line => {
    const i = line.indexOf("=");
    return [line.slice(0, i), line.slice(i + 1)];
  }));
  const data = JSON.parse(text);
  return {url: data.url, http: data.http, start: data.start, end: data.at};
}

async function digest(bytes) {
  if (!crypto?.subtle) return null;
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(hash)].map(b => b.toString(16).padStart(2, "0")).join("");
}

function render() {
  const box = document.getElementById("receipt");
  if (!state || state.missing) {
    box.innerHTML = '<dt class="hold">' + esc(t("rawMissing")) + '</dt>';
    return;
  }
  const {meta, sha, size, text} = state;
  const expected = file.split(".")[0];
  const check = sha == null ? t("rawNoHash") : sha === expected ? t("rawMatch") : t("rawMismatch");
  const rows = [];
  if (meta) {
    rows.push([t("rawUrl"), '<a class="url" href="' + esc(meta.url) + '">' + esc(meta.url) + '</a>']);
    rows.push([t("rawHttp"), '<span class="' + (String(meta.http) === "200" ? "" : "hold") + '">' + esc(meta.http ?? "—") + '</span>']);
    rows.push([t("rawStart"), esc(clock(meta.start))]);
    rows.push([t("rawEnd"), esc(clock(meta.end))]);
  }
  rows.push([t("rawSha"), '<code>' + esc(sha ?? expected) + '</code><br><span class="' + (sha && sha !== expected ? "hold" : "sub-inline") + '">' + esc(check) + '</span>']);
  rows.push([t("rawSize"), esc(t("rawBytesUnit", {n: size.toLocaleString("en-US")}))]);
  const links = ['<a href="./observations/' + esc(file) + '">' + esc(t("rawExact")) + '</a>'];
  if (receipt) links.push('<a href="./observations/' + esc(receipt) + '">' + esc(t("rawReceipt")) + '</a>');
  rows.push(["", links.join(" · ")]);
  box.innerHTML = rows.map(([k, v]) => '<dt>' + esc(k) + '</dt><dd>' + v + '</dd>').join("");
  const body = document.getElementById("body");
  document.getElementById("bodySummary").textContent = t("rawShow") + " · " + t("rawBytesUnit", {n: size.toLocaleString("en-US")});
  if (!document.getElementById("json").textContent) {
    let pretty = text;
    try { pretty = JSON.stringify(JSON.parse(text), null, 2); } catch {}
    document.getElementById("json").textContent = pretty;
  }
  body.hidden = false;
}

async function load() {
  if (!file) { state = {missing: true}; render(); return; }
  try {
    const response = await fetch("./observations/" + file);
    if (!response.ok) throw new Error("missing");
    const bytes = await response.arrayBuffer();
    let meta = null;
    if (receipt) {
      const r = await fetch("./observations/" + receipt);
      if (r.ok) meta = parseReceipt(await r.text(), receipt);
    }
    state = {meta, sha: await digest(bytes), size: bytes.byteLength, text: new TextDecoder().decode(bytes)};
  } catch {
    state = {missing: true};
  }
  render();
}

document.addEventListener("click", event => {
  const a = event.target.closest("[data-lang]");
  if (!a) return;
  event.preventDefault();
  lang = a.dataset.lang;
  const url = new URL(location.href);
  url.searchParams.set("lang", lang);
  history.replaceState(null, "", url);
  applyStatic();
  if (state) render();
});
applyStatic();
load();
