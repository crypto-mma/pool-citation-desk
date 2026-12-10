"use strict";
// Pool Citation Desk client. English by default; ?lang=ko or the header switch selects Korean.
// Every URL is resolved against document.baseURI so the app works under any sub-path.
const el = id => document.getElementById(id);
const STRINGS = window.POOL_DESK_STRINGS;
const LANGS = Object.keys(STRINGS);
const escapeHTML = value => String(value ?? "").replace(/[&<>"']/g, ch => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[ch]));
// Hosting hooks: a static host may supply its own fetch and force saved-observation mode.
const request = (url, options) => (window.poolDeskFetch ?? window.fetch).call(window, url, options);
const archiveOnly = () => window.poolDeskHosting?.mode === "archive";

function readLang() {
  const query = new URLSearchParams(location.search).get("lang");
  if (LANGS.includes(query)) return query;
  const cookie = document.cookie.match(/(?:^|;\s*)pool_desk_lang=(en|ko)(?:;|$)/);
  if (cookie) return cookie[1];
  try {
    const stored = localStorage.getItem("pool_desk_lang");
    if (LANGS.includes(stored)) return stored;
  } catch {}
  return "en";
}
let lang = readLang();

function rememberLang() {
  const path = new URL(".", document.baseURI).pathname;
  document.cookie = "pool_desk_lang=" + lang + "; path=" + path + "; max-age=31536000; SameSite=Lax";
  try { localStorage.setItem("pool_desk_lang", lang); } catch {}
}

const t = (key, vars = {}) => (STRINGS[lang][key] ?? STRINGS.en[key] ?? key).replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "");
const fmt = (n, opts) => n.toLocaleString("en-US", opts);
const unknown = () => t("unknown");
const price = n => n == null ? unknown() : "$" + fmt(n, {maximumSignificantDigits: 7});
const money = n => n == null ? unknown() : "$" + fmt(n, n > 0 && n < 0.1 ? {maximumSignificantDigits: 5} : {minimumFractionDigits: 2, maximumFractionDigits: 2});
const count = n => n == null ? unknown() : fmt(n) + (lang === "ko" ? "건" : "");
const utc = at => at ? at.replace("T", " ").replace(/(\.\d+)?Z$/, "") + " UTC" : unknown();
const clock = at => at ? at.replace("T", " ").replace(/(\.\d+)?Z$/, "") : unknown();
const short = x => x && x.length > 12 ? x.slice(0, 4) + "…" + x.slice(-4) : x || "";
const absolute = path => new URL(path.replace(/^\//, ""), document.baseURI).href;
const link = (url, title, cls = "") => '<a' + (cls ? ' class="' + cls + '"' : "") + ' target="_blank" rel="noopener" href="' +
  escapeHTML(/^https?:/.test(url) ? url : absolute(url)) + '">' + escapeHTML(title) + '</a>';
const dex = p => ({orca: "Orca", raydium: "Raydium", meteora: "Meteora", zerofi: "ZeroFi"})[p.dex] || p.dex || unknown();
const explorer = signature => "https://explorer.solana.com/tx/" + signature;
const poolPage = address => "https://www.geckoterminal.com/solana/pools/" + address;
const mintPage = mint => "https://explorer.solana.com/address/" + mint;
const letters = "ABC";
const providerName = d => d.provider === "demo" ? "CoinGecko Demo" : "GeckoTerminal";
const COPY_ICON = '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="5.5" y="5.5" width="8" height="8" rx="1.5"/><path d="M10.5 3.5v-.5A1.5 1.5 0 0 0 9 1.5H3A1.5 1.5 0 0 0 1.5 3v6A1.5 1.5 0 0 0 3 10.5h.5"/></svg>';

function modeName(d) {
  if (d.mode === "live") return t("modeLiveName", {provider: providerName(d)});
  return d.mode === "archive" ? t("modeArchiveName") : t("modeSavedName");
}

let mode = "saved";
let catalog = {};
let generation = 0;
let controller;
let current = null;   // last successful result
let failure = null;   // last error payload
let marketSequence = 0;
let market = null;    // last market reference answer

function applyStatic() {
  document.documentElement.lang = lang;
  for (const node of document.querySelectorAll("[data-t]")) node.textContent = t(node.dataset.t);
  for (const node of document.querySelectorAll("[data-ta]")) {
    for (const pair of node.dataset.ta.split(";")) {
      const [name, key] = pair.split(":");
      node.setAttribute(name, t(key));
    }
  }
  for (const a of document.querySelectorAll("[data-lang]")) {
    if (a.dataset.lang === lang) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
  }
}

function setLang(next) {
  if (!LANGS.includes(next) || next === lang) return;
  lang = next;
  rememberLang();
  const url = new URL(location.href);
  url.searchParams.set("lang", lang);
  history.replaceState(null, "", url);
  applyStatic();
  // Re-render what is on screen. No new request is made, so a live result is never re-read.
  if (current) render(current); else if (failure) errorBox(failure);
  updateCredit();
}

function clearResult() {
  generation++;
  controller?.abort();
  current = failure = market = null;
  el("results").replaceChildren();
  el("results").hidden = true;
  el("message").replaceChildren();
  el("message").hidden = true;
  el("address").removeAttribute("aria-invalid");
  for (const button of document.querySelectorAll("[data-case]")) {
    button.setAttribute("aria-pressed", mode === "saved" && catalog[button.dataset.case] === el("address").value.trim());
  }
}

function setMode(next) {
  mode = archiveOnly() ? "saved" : next;
  for (const radio of document.querySelectorAll('input[name="mode"]')) radio.checked = radio.value === mode;
  el("side").hidden = mode !== "live";
  el("provider").hidden = mode !== "live";
}

function updateCredit() {
  const demo = current ? current.provider === "demo" : mode === "live" && el("provider").value === "demo";
  el("credit").innerHTML = demo
    ? 'Powered by <a href="https://www.coingecko.com/en/api" target="_blank" rel="noopener">CoinGecko API</a>'
    : 'On-chain data provided by <a href="https://www.geckoterminal.com" target="_blank" rel="noopener">GeckoTerminal</a>';
}

function openCase(symbol) {
  setMode("saved");
  el("address").value = catalog[symbol];
  return lookup();
}

function sourceLabel(s, pools, sources) {
  if (s.url.includes("/tokens/")) return t("labelPools");
  if (s.url.endsWith("/trades")) {
    const address = s.url.split("/pools/").pop().split("/")[0];
    const index = pools.findIndex(p => p.address === address);
    let label = t("labelTrades", {letter: index >= 0 ? letters[index] : "?"});
    if (sources.slice(sources.indexOf(s) + 1).some(other => other.url === s.url)) label += t("labelFirst");
    return label;
  }
  return t("labelDetail");
}

function sourceTable(sources, pools = [], collapsible = false) {
  const rows = sources.map(s => {
    const raw = s.raw ? link(s.raw, s.raw.startsWith("/observations/") ? short(s.raw.split("/").pop().split(".")[0]) : s.raw.split("/").pop(), "mono") : "-";
    const receipt = s.receipt ? link(s.receipt, t("receipt")) : "";
    return '<tr><td data-l="' + escapeHTML(t("cRequest")) + '">' + escapeHTML(sourceLabel(s, pools, sources)) +
      '<small class="url' + (collapsible ? " rec-url" : "") + '">' + link(s.url, s.url) + '</small></td>' +
      '<td class="n' + (s.http === 200 ? "" : " hold") + '" data-l="' + t("cHttp") + '">' + escapeHTML(s.http ?? t("noResponse")) + '</td>' +
      '<td class="n" data-l="' + escapeHTML(t("cReceived")) + '">' + escapeHTML(clock(s.at)) + '</td>' +
      '<td class="n" data-l="' + escapeHTML(t("cRaw")) + '">' + raw + (receipt ? ' · ' + receipt : "") + '</td></tr>';
  }).join("");
  return '<table class="data req"><thead><tr><th>' + t("cRequest") + '</th><th class="n">' + t("cHttp") + '</th><th class="n">' +
    t("cReceived") + '</th><th class="n">' + t("cRaw") + '</th></tr></thead><tbody>' + rows + '</tbody></table>';
}

function errorBox(data) {
  failure = data;
  const box = el("message");
  const sources = data.sources || [];
  const message = data.messages?.[lang] ?? (data.key ? t(data.key) : data.message);
  let action = "";
  if (data.kind === "unlisted" && !archiveOnly()) action = '<button type="button" class="btn" id="goLive">' + t("goLive") + '</button>';
  else if (mode === "live" || data.kind === "unlisted") action = '<button type="button" class="btn" data-open="SAMO">' + escapeHTML(t("openSaved", {symbol: "SAMO"})) + '</button>';
  box.innerHTML = '<h2>' + escapeHTML(t("err_title_" + data.kind) === "err_title_" + data.kind ? t("err_title_default") : t("err_title_" + data.kind)) +
    '</h2><p>' + escapeHTML(message) + '</p>' + action +
    (sources.length ? '<details><summary>' + t("triedSources") + ' · ' + escapeHTML(t("requestCount", {n: sources.length})) + '</summary>' + sourceTable(sources) + '</details>' : "");
  box.hidden = false;
  el("goLive")?.addEventListener("click", () => { setMode("live"); lookup(); });
  if (data.kind === "invalid") el("address").setAttribute("aria-invalid", "true");
}

function loading() {
  el("results").innerHTML = '<p class="loading">' + escapeHTML(t("loading")) + '</p>';
  el("results").hidden = false;
}

async function lookup() {
  clearResult();
  const ticket = generation;
  controller = new AbortController();
  const address = el("address").value.trim();
  const query = new URLSearchParams({address, mode});
  if (mode === "live") {
    query.set("side", el("side").value);
    query.set("provider", el("provider").value);
  }
  updateCredit();
  el("status").textContent = t(mode === "live" ? "statusLoadingLive" : "statusLoadingSaved");
  if (!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(address)) {
    errorBox({kind: "invalid", key: "err_invalid"});
    el("status").textContent = t("statusInvalid");
    return;
  }
  if (mode === "live" && !navigator.onLine) {
    errorBox({kind: "network", key: "err_offline"});
    el("status").textContent = t("statusOffline");
    return;
  }
  loading();
  try {
    const response = await request("./api/check?" + query, {signal: controller.signal, cache: "no-store"});
    const data = await response.json();
    if (ticket !== generation) return;
    if (!response.ok) {
      el("results").hidden = true;
      errorBox(data);
      el("status").textContent = t("statusFailed");
      return;
    }
    render(data);
    el("status").textContent = t(data.mode === "live" ? "statusDoneLive" : "statusDoneSaved");
    loadMarket(data, ticket);
  } catch {
    if (ticket !== generation) return;
    el("results").hidden = true;
    errorBox({kind: "network", key: "err_local"});
    el("status").textContent = t("statusLocal");
  }
}

function figure(d) {
  if (d.verdict === "inactive" && d.ratio != null) {
    return {value: fmt(d.ratio, {minimumFractionDigits: 2, maximumFractionDigits: 2}), unit: t("ratioUnit"), caption: t("ratioCaption")};
  }
  if (d.verdict === "confirmed" && d.gap != null) {
    return {value: fmt(d.gap, {maximumFractionDigits: 3}), unit: "%", caption: t("gapCaption")};
  }
  return {value: String(d.eligible), unit: t("eligibleUnit"), caption: t("eligibleCaption")};
}

function vsReported(a, p) {
  if (!a.price || p.price == null) return unknown();
  const diff = (p.price / a.price - 1) * 100;
  const digits = Math.abs(diff) < 1 ? 3 : 2;
  return (diff > 0 ? "+" : diff < 0 ? "−" : "") + fmt(Math.abs(diff), {minimumFractionDigits: digits, maximumFractionDigits: digits}) + "%";
}

function copyButton(value, labelKey) {
  return '<button type="button" class="icon" data-copy="' + escapeHTML(value) + '" aria-label="' + escapeHTML(t(labelKey)) +
    '" title="' + escapeHTML(t(labelKey)) + '">' + COPY_ICON + '</button>';
}

function compareBars(d) {
  const [a, b] = d.pools;
  if (!a || !b || !a.price || !b.price) return "";
  const hold = d.verdict !== "confirmed";
  const hi = Math.max(a.price, b.price);
  const lo = Math.min(a.price, b.price);
  const ratio = hi / lo;
  let wA, wB;
  if (ratio >= 2) {
    const floor = lo / 4;
    const span = Math.log10(hi) - Math.log10(floor);
    wA = Math.max(12, Math.min(94, ((Math.log10(a.price) - Math.log10(floor)) / span) * 92));
    wB = Math.max(12, Math.min(94, ((Math.log10(b.price) - Math.log10(floor)) / span) * 92));
  } else {
    wA = Math.max(20, (a.price / hi) * 88);
    wB = Math.max(20, (b.price / hi) * 88);
  }
  const gapLabel = d.verdict === "inactive" && d.ratio != null
    ? fmt(d.ratio, {minimumFractionDigits: 2, maximumFractionDigits: 2}) + t("ratioUnit")
    : d.gap != null
      ? fmt(d.gap, {maximumFractionDigits: 3}) + "%"
      : fmt(ratio, {maximumFractionDigits: 2}) + t("ratioUnit");
  const aTrades = a.count == null ? unknown() : t("barTrades", {n: fmt(a.count)});
  const bTrades = b.count == null ? unknown() : t("barTrades", {n: fmt(b.count)});
  return '<div class="compare-bars">' +
    '<div class="compare-bar-item"><div class="compare-bar-head"><span class="compare-bar-name">' + escapeHTML(t("barReported")) + '</span>' +
    '<span class="compare-bar-val">' + escapeHTML(price(a.price)) + ' <span>· ' + escapeHTML(aTrades) + '</span></span></div>' +
    '<div class="compare-bar-track"><div class="compare-bar-fill' + (hold ? " is-ghost" : "") + '" style="width:' + wA.toFixed(1) + '%"></div></div></div>' +
    '<div class="compare-bar-gap' + (hold ? " is-hold" : "") + '"><span>' + escapeHTML(gapLabel) + '</span></div>' +
    '<div class="compare-bar-item"><div class="compare-bar-head"><span class="compare-bar-name">' + escapeHTML(t("barComparison")) + '</span>' +
    '<span class="compare-bar-val">' + escapeHTML(price(b.price)) + ' <span>· ' + escapeHTML(bTrades) + '</span></span></div>' +
    '<div class="compare-bar-track"><div class="compare-bar-fill" style="width:' + wB.toFixed(1) + '%"></div></div></div>' +
    '</div>';
}

function answer(d, text, copyText, url) {
  const [a, b] = d.pools;
  const f = figure(d);
  const hold = d.verdict !== "confirmed";
  const when = d.mode === "live" ? t("readAt", {time: utc(d.observed)}) : t("capturedAt", {time: utc(d.observed)});
  const metrics = [[t("mReported"), price(a.price), hold]];
  if (b) {
    metrics.push([t("mComparison"), price(b.price), false]);
    metrics.push([t("mTrades"), t("mTradesValue", {a: a.count == null ? unknown() : fmt(a.count), b: b.count == null ? unknown() : fmt(b.count)}), false]);
    metrics.push([t("mVolume"), money(b.volume), false]);
  } else {
    metrics.push([t("mTrades"), count(a.count), false]);
  }
  const gaps = d.pools.map((p, i) => ["found", "empty"].includes(p.tradeState) ? "" :
    '<li>' + letters[i] + ' · ' + escapeHTML(dex(p) + " " + p.name) + ': ' + escapeHTML(t("trade_" + p.tradeState)) + '</li>').join("");
  const warning = gaps ? '<div class="warn"><p>' + escapeHTML(t("limitsTitle")) + '</p><ul>' + gaps + '</ul></div>' : "";
  const within = d.verdict === "confirmed" && d.others ? '<p class="within">' + escapeHTML(t("within", {within: d.within, others: d.others})) + '</p>' : "";
  return '<section class="answer"><div class="verdict"><p class="meta">' + escapeHTML(t("metaLine", {symbol: d.symbol, mode: modeName(d), when})) + '</p>' +
    '<h1 class="title' + (hold ? " hold" : " ok") + '">' + escapeHTML(text.verdict) + '</h1>' +
    '<p class="figure' + (hold ? " is-hold" : "") + '"><strong>' + escapeHTML(f.value) + '<span>' + escapeHTML(f.unit) + '</span></strong> ' + escapeHTML(f.caption) + '</p>' +
    '<dl class="metrics">' + metrics.map(([k, v, isGhost]) => '<div><dt>' + escapeHTML(k) + '</dt><dd' + (isGhost ? ' class="ghost-val"' : "") + '>' + escapeHTML(v) + '</dd></div>').join("") + '</dl>' +
    compareBars(d) + within + warning + '</div>' +
    '<div class="share"><p class="share-label">' + escapeHTML(t("shareLabel")) + '</p><p class="notice-text" id="noticeText">' + escapeHTML(copyText) + '</p>' +
    '<div class="actions"><button type="button" class="btn primary" id="copy">' + escapeHTML(t("copy")) + '</button>' +
    '<a class="btn" id="openEvidence" target="_blank" rel="noopener" href="' + escapeHTML(url) + '">' + escapeHTML(t("openEvidence")) + '</a></div>' +
    '<p class="feedback" id="feedback" role="status"></p><textarea hidden class="manual" readonly id="manual" aria-label="' + escapeHTML(t("manualLabel")) + '"></textarea></div></section>';
}

function poolTable(d) {
  const a = d.pools[0];
  const hold = d.verdict !== "confirmed";
  const head = [t("cPool"), t("cDex"), t("cPrice"), t("cVs"), t("cTrades"), t("cVolume"), t("cReserve")];
  const rows = d.pools.map((p, i) => {
    const cells = [dex(p), price(p.price), i ? vsReported(a, p) : t("reported"), count(p.count), money(p.volume), money(p.reserve)];
    const rowCls = i ? "" : (hold ? ' class="mark is-hold"' : ' class="mark"');
    return '<tr' + rowCls + '><td data-l="' + escapeHTML(head[0]) + '"><b>' + letters[i] + '</b> ' + link(poolPage(p.address), p.name) +
      '<small>' + escapeHTML(i ? t("comparison") : t("reported")) + ' · <code title="' + escapeHTML(p.address) + '">' + escapeHTML(short(p.address)) + '</code>' +
      copyButton(p.address, "copyAddress") + '</small></td>' +
      cells.map((v, k) => {
        const isAlert = !i && hold && (k === 1 || k === 3);
        return '<td class="' + (k ? "n" : "") + (isAlert ? " hold" : "") + '" data-l="' + escapeHTML(head[k + 1]) + '">' + escapeHTML(v) + '</td>';
      }).join("") + '</tr>';
  }).join("");
  let scope = t("poolsScope", {returned: d.returned, eligible: d.eligible});
  if (d.unpricedPeers) scope += " " + t("unpricedPeers", {n: d.unpricedPeers});
  const sample = d.sample.map(p => '<tr><td class="n" data-l="' + escapeHTML(t("cRow")) + '">' + p.row + '</td><td data-l="' + escapeHTML(t("cPool")) + '">' +
    link(poolPage(p.address), p.name) + '</td><td data-l="' + escapeHTML(t("cDex")) + '">' + escapeHTML(dex(p)) + '</td><td data-l="' + escapeHTML(t("cSide")) + '">' +
    p.side + '</td><td class="n" data-l="' + escapeHTML(t("cPrice")) + '">' + escapeHTML(price(p.price)) + '</td><td data-l="' + escapeHTML(t("cStatus")) + '">' +
    escapeHTML(p.eligible == null ? unknown() : p.eligible ? t("eligible") : t("below")) + '</td></tr>').join("");
  return '<section class="block"><h2>' + escapeHTML(t("poolsTitle")) + '</h2><p class="sub">' + escapeHTML(scope) + '</p>' +
    '<table class="data"><thead><tr>' + head.map((h, k) => '<th class="' + (k > 1 ? "n" : "") + '">' + escapeHTML(h) + '</th>').join("") + '</tr></thead><tbody>' + rows + '</tbody></table>' +
    '<details class="more"><summary>' + escapeHTML(t("sampleSummary", {n: d.matched})) + '</summary><table class="data"><thead><tr><th class="n">' + t("cRow") + '</th><th>' + t("cPool") +
    '</th><th>' + t("cDex") + '</th><th>' + t("cSide") + '</th><th class="n">' + t("cPrice") + '</th><th>' + t("cStatus") + '</th></tr></thead><tbody>' + sample + '</tbody></table></details></section>';
}

function tradeTable(d) {
  const signatures = d.pools.map(p => p.trade?.signature).filter(Boolean);
  const repeated = new Set(signatures.filter((s, i) => signatures.indexOf(s) !== i));
  const head = [t("cPool"), t("cTime"), t("cType"), t("cTradePrice"), t("cValue"), t("cSignature")];
  const rows = d.pools.map((p, i) => {
    const tx = p.trade;
    const name = '<td data-l="' + escapeHTML(head[0]) + '"><b>' + letters[i] + '</b> ' + escapeHTML(dex(p) + " " + p.name) + '</td>';
    if (!tx) {
      const raw = p.tradeSource?.raw ? ' · ' + link(p.tradeSource.raw, t("cRaw")) : "";
      return '<tr>' + name + '<td colspan="5" class="' + (p.tradeState === "empty" ? "muted" : "hold") + '">' + escapeHTML(t("trade_" + p.tradeState)) + raw + '</td></tr>';
    }
    const same = tx.signature && repeated.has(tx.signature);
    const sig = tx.signature ? link(explorer(tx.signature), short(tx.signature), "mono") + copyButton(tx.signature, "copySignature") +
      (same ? '<small class="same">' + escapeHTML(t("sameTx")) + '</small>' : "") : "-";
    return '<tr' + (same ? ' class="same-row"' : "") + '>' + name +
      '<td class="n" data-l="' + escapeHTML(head[1]) + '">' + escapeHTML(clock(tx.at)) + '</td>' +
      '<td data-l="' + escapeHTML(head[2]) + '">' + escapeHTML(tx.side ? t(tx.side) : "-") + '</td>' +
      '<td class="n" data-l="' + escapeHTML(head[3]) + '">' + escapeHTML(price(tx.price)) + '</td>' +
      '<td class="n" data-l="' + escapeHTML(head[4]) + '">' + escapeHTML(money(tx.usd)) + '</td>' +
      '<td data-l="' + escapeHTML(head[5]) + '">' + sig + '</td></tr>';
  }).join("");
  const dup = [...repeated].map(s => d.pools.map((p, i) => p.trade?.signature === s ? letters[i] : "").filter(Boolean).join(lang === "ko" ? "·" : " and "))[0];
  const note = dup ? t("dupNote", {pools: dup}) : t("tradesNote");
  return '<section class="block"><h2>' + escapeHTML(t("tradesTitle")) + '</h2><table class="data trades"><thead><tr>' +
    head.map((h, k) => '<th class="' + ([1, 3, 4].includes(k) ? "n" : "") + '">' + escapeHTML(h) + '</th>').join("") + '</tr></thead><tbody>' + rows +
    '</tbody></table><p class="sub' + (dup ? " dup" : "") + '">' + escapeHTML(note) + '</p></section>';
}

function provenance(d) {
  const savedNote = d.symbol === "SAMO" && d.mode === "saved" ?
    '<p class="sub">' + escapeHTML(t("screenNote")) + ' ' + link("/evidence/SAMO/screen-a.capture", t("screenLink")) + '</p>' : "";
  const fallback = d.fallback ? '<p class="sub">' + escapeHTML(t("fallbackNote")) + '</p>' : "";
  return '<section class="block" id="provenance"><h2>' + escapeHTML(t("requestsTitle")) + '</h2>' +
    '<p class="sub">' + escapeHTML(modeName(d) + " · " + utc(d.observed) + " · " + t("requestCount", {n: d.sources.length})) + '</p>' +
    '<p class="mint"><span>' + escapeHTML(t("mintLabel")) + '</span> ' + link(mintPage(d.mint), d.symbol) + ' <code>' + escapeHTML(d.mint) + '</code>' + copyButton(d.mint, "copyAddress") + '</p>' +
    fallback + sourceTable(d.sources, d.pools, true) +
    '<p class="url-toggle-row"><button type="button" class="textbtn" id="toggleUrls" aria-expanded="false">' + escapeHTML(t("showUrls")) + '</button></p>' +
    savedNote + '<div id="market"></div></section>';
}

function reach() {
  const host = location.hostname.toLowerCase().replace(/\.$/, "");
  const loopback = host === "localhost" || host.endsWith(".localhost") || /^127\./.test(host) || host === "[::1]";
  return t(loopback ? "scopeLocal" : archiveOnly() ? "scopePublic" : "scopeServer");
}

function render(d) {
  current = d;
  const text = d.text[lang];
  const url = absolute(d.reportPath);
  const copyText = text.body + "\n" + t("evidenceLine", {scope: reach(), url});
  el("results").innerHTML = answer(d, text, copyText, url) + poolTable(d) + tradeTable(d) + provenance(d);
  current.copyText = copyText;
  current.ticket = generation;
  el("results").hidden = false;
  el("copy").addEventListener("click", copyNotice);
  el("toggleUrls")?.addEventListener("click", event => {
    const sec = el("provenance");
    const on = sec.classList.toggle("show-urls");
    event.currentTarget.setAttribute("aria-expanded", String(on));
    event.currentTarget.textContent = t(on ? "hideUrls" : "showUrls");
  });
  if (market) renderMarket(market);
  updateCredit();
}

// Optional CoinGecko market reference supplied by the host. It stays in the provenance area,
// keeps its own timestamp and never changes the verdict.
async function loadMarket(d, ticket, requestedMode) {
  const source = window.poolDeskMarket;
  if (!source) return;
  const preferLive = requestedMode ? requestedMode === "live" : d.mode === "live" && !archiveOnly();
  const fn = preferLive ? (source.live ?? source.recorded) : (source.recorded ?? (archiveOnly() ? null : source.live));
  if (typeof fn !== "function") return;
  const sequence = ++marketSequence;
  let answerValue;
  try {
    answerValue = await fn.call(source, d.mint, {signal: controller.signal});
  } catch (err) {
    answerValue = {status: err?.status ?? null};
  }
  if (sequence !== marketSequence || ticket !== generation || !current) return;
  market = answerValue || {status: null};
  renderMarket(market);
}

const stampOf = value => {
  if (value == null || value === "") return null;
  const date = typeof value === "number" ? new Date(value < 1e12 ? value * 1000 : value) : new Date(value);
  return isNaN(date) ? null : date.toISOString().replace(/\.\d+Z$/, "Z");
};

function renderMarket(m) {
  const box = el("market");
  if (!box) return;
  const ok = Number.isFinite(m.usd) && (m.status == null || m.status === 200 || m.status === "ok");
  const source = window.poolDeskMarket;
  const controls = [];
  if (typeof source?.live === "function") {
    controls.push('<button type="button" class="btn" data-market="live">' + escapeHTML(t("marketRefresh")) + '</button>');
  }
  if (m.mode === "live" && typeof source?.recorded === "function") {
    controls.push('<button type="button" class="btn" data-market="recorded">' + escapeHTML(t("marketRestore")) + '</button>');
  }
  const times = [stampOf(m.updatedAt) && t("marketUpdated", {time: utc(stampOf(m.updatedAt))}),
    stampOf(m.observedAt) && t("marketObserved", {time: utc(stampOf(m.observedAt))})].filter(Boolean);
  const links = [m.raw && link(m.raw, t("cRaw")), m.receipt && link(m.receipt, t("receipt")),
    m.source && link(m.source, t("marketSource"))].filter(Boolean);
  const statusKey = {rate_limited: "marketRate", unlisted: "marketUnlisted", invalid: "marketInvalid", 429: "marketRate"}[m.status] ?? "marketUnavailable";
  const value = ok ? price(m.usd) : t(statusKey);
  box.innerHTML = '<div class="market"><p><span>' + escapeHTML(t("marketTitle")) + '</span> <strong>' + escapeHTML(value) + '</strong> · ' +
    escapeHTML(m.mode === "live" ? t("marketLive") : t("marketRecorded")) + (times.length ? ' · ' + escapeHTML(times.join(" · ")) : "") +
    (links.length ? ' · ' + links.join(" · ") : "") + '</p><p class="sub">' + escapeHTML(t("marketNote")) + ' ' +
    link("https://www.coingecko.com/en/api", "Powered by CoinGecko API") + '</p>' + controls.join(" ") + '</div>';
  for (const button of box.querySelectorAll("[data-market]")) {
    button.addEventListener("click", () => {
      for (const other of box.querySelectorAll("[data-market]")) other.disabled = true;
      loadMarket(current, generation, button.dataset.market);
    });
  }
}

async function writeClipboard(text) {
  if (navigator.clipboard?.writeText) return navigator.clipboard.writeText(text);
  throw new Error("clipboard unavailable");
}

async function copyNotice() {
  const job = current;
  if (!job || generation !== job.ticket) return;
  try {
    await writeClipboard(job.copyText);
    if (current !== job) return;
    el("feedback").textContent = t("copied");
    el("manual").hidden = true;
    el("noticeText").classList.add("copied");
  } catch {
    if (current !== job) return;
    el("feedback").textContent = t("copyFailed");
    el("manual").value = job.copyText;
    el("manual").hidden = false;
    el("manual").focus();
    el("manual").select();
  }
}

async function copyValue(button) {
  try {
    await writeClipboard(button.dataset.copy);
    button.classList.add("done");
    button.setAttribute("aria-label", t("copiedShort"));
    setTimeout(() => { button.classList.remove("done"); }, 1500);
  } catch {}
}

el("form").addEventListener("submit", event => { event.preventDefault(); lookup(); });
el("address").addEventListener("input", () => { clearResult(); el("status").textContent = t("statusChanged"); });
el("provider").addEventListener("change", lookup);
el("side").addEventListener("change", lookup);
for (const radio of document.querySelectorAll('input[name="mode"]')) {
  radio.addEventListener("change", () => { setMode(radio.value); lookup(); });
}
document.addEventListener("click", event => {
  const langLink = event.target.closest("[data-lang]");
  if (langLink) { event.preventDefault(); setLang(langLink.dataset.lang); return; }
  const copy = event.target.closest("[data-copy]");
  if (copy) { copyValue(copy); return; }
  const button = event.target.closest("[data-case], [data-open]");
  if (button && catalog[button.dataset.case || button.dataset.open]) openCase(button.dataset.case || button.dataset.open);
});

if (new URLSearchParams(location.search).has("lang")) rememberLang();
if (archiveOnly()) el("liveOption").hidden = true;
applyStatic();
setMode("saved");

(async () => {
  const initial = generation;
  try {
    const response = await request("./api/cases");
    catalog = await response.json();
    if (generation === initial) openCase("SAMO");
  } catch {
    if (generation === initial) {
      errorBox({kind: "network", key: "err_cases"});
      el("status").textContent = t("statusLocal");
    }
  }
})();

if ("serviceWorker" in navigator && !archiveOnly()) {
  navigator.serviceWorker.register("./sw.js").catch(() => {
    // The local HTTP server also serves every saved case without an internet connection.
  });
}
