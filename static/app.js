"use strict";
const el = id => document.getElementById(id);
const escapeHTML = value => String(value ?? "").replace(/[&<>"']/g, ch => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[ch]));
const fmt = (n, opts) => n == null ? "미상" : n.toLocaleString("en-US", opts);
const price = n => n == null ? "미상" : "$" + fmt(n, {maximumSignificantDigits: 7});
const money = n => n == null ? "미상" : "$" + fmt(n, n > 0 && n < 0.1 ? {maximumSignificantDigits: 5} : {maximumFractionDigits: 2});
const count = n => n == null ? "미상" : fmt(n) + "건";
const utc = at => at ? at.replace("T", " ").replace(/(\.\d+)?Z$/, "") + " UTC" : "시각 미상";
const stamp = at => utc(at).replace(/^\d{4}-\d{2}-\d{2} /, "");
const abbrev = x => x.slice(0, 5) + "…" + x.slice(-5);
const absolute = path => new URL(path.replace(/^\//, ""), document.baseURI).href;
const link = (url, title) => '<a target="_blank" rel="noopener" href="' + escapeHTML(url.startsWith("/") ? absolute(url) : url) + '">' + escapeHTML(title) + '</a>';
const dex = p => ({orca: "Orca", raydium: "Raydium", meteora: "Meteora", zerofi: "ZeroFi"})[p.dex] || p.dex || "DEX 미상";
const explorer = signature => "https://explorer.solana.com/tx/" + signature;
const poolPage = address => "https://www.geckoterminal.com/solana/pools/" + address;
const mintPage = mint => "https://explorer.solana.com/address/" + mint;
const letters = "ABC";
const modeName = mode => mode === "live" ? "실시간 조회" : mode === "archive" ? "과거 실시간 관측" : "저장 사례";
const tradeLabel = {empty: "빈 거래 응답 · 마지막 체결 시각 미상", no_match: "기준 시각 이전 대상 거래 미확인",
  schema: "거래 응답 필드 미상", rate: "거래 API 요청 한도 (429)", missing: "거래 API 대상 없음 (404)",
  auth: "거래 API 인증 실패", network: "거래 API 연결 실패", upstream: "거래 API 응답 오류", skipped: "앞선 요청 실패로 거래 조회 생략"};
const errorTitle = {auth:"CoinGecko Demo 인증 확인 필요",storage:"근거 저장소 오류",invalid:"잘못된 풀 주소", empty:"빈 API 결과", missing:"API 대상 없음 (404)", rate:"요청 한도 도달 (429)",
  schema:"API 응답을 해석할 수 없음", network:"네트워크 연결 실패", upstream:"공개 API 응답 오류", unlisted:"저장 사례에 없는 주소"};
let mode = "saved";
let catalog = {};
let generation = 0;
let controller;
let current;

function clearResult() {
  generation++;
  controller?.abort();
  current = null;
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
  mode = next;
  el("live").setAttribute("aria-pressed", next === "live");
  el("saved").setAttribute("aria-pressed", next === "saved");
  el("side").hidden = next !== "live";
  el("provider").hidden = next !== "live";
}

function openCase(symbol) {
  setMode("saved");
  el("address").value = catalog[symbol];
  return lookup();
}

function retryButtons() {
  return Object.keys(catalog).sort().map(s => '<button data-open="' + s + '">' + s + ' 저장 사례 열기</button>').join("");
}

function sourceList(sources) {
  return '<ul class="sources">' + sources.map(s => {
    const links = [s.raw && link(s.raw, "고정 원응답"), s.receipt && link(s.receipt, "요청 기록"), link(s.url, "공개 API ↗")];
    return '<li><strong>' + escapeHTML(s.label) + '</strong> · ' + (s.http ? 'HTTP ' + s.http : '응답 없음') +
      '<small>' + escapeHTML(utc(s.at)) + '</small><div class="linkline">' + links.filter(Boolean).join("") + '</div></li>';
  }).join("") + '</ul>';
}

function errorBox(data) {
  const box = el("message");
  box.className = "notice";
  const sources = data.sources || [];
  box.innerHTML = '<h2>' + escapeHTML(errorTitle[data.kind] || "조회 실패") + '</h2><p>' + escapeHTML(data.message) +
    '</p>' + (data.kind === "unlisted" ? '<button id="goLive">이 주소 실시간 조회</button>' : "") +
    (mode === "live" || data.kind === "unlisted" ? '<div>' + retryButtons() + '</div>' : "") +
    (sources.length ? '<details><summary>시도한 공개 API와 응답</summary>' + sourceList(sources) + '</details>' : "");
  box.hidden = false;
  el("goLive")?.addEventListener("click", () => { setMode("live"); lookup(); });
  if (data.kind === "invalid") el("address").setAttribute("aria-invalid", "true");
}

async function lookup() {
  clearResult();
  const ticket = generation;
  controller = new AbortController();
  const address = el("address").value.trim();
  const query = new URLSearchParams({address, mode});
  const demo = mode === "live" && el("provider").value === "demo";
  const credit = el("credit");
  credit.textContent = demo ? "Powered by CoinGecko API ↗" : "On-chain data provided by GeckoTerminal ↗";
  credit.href = demo ? "https://www.coingecko.com/en/api" : "https://www.geckoterminal.com";
  if (mode === "live") {
    query.set("side", el("side").value);
    query.set("provider", el("provider").value);
  }
  el("status").textContent = (mode === "live" ? "공개 API" : "저장 사례") + " 조회 중…";
  if (!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(address)) {
    errorBox({kind:"invalid", message:"Base58 형식의 Solana 풀 주소를 입력하세요."});
    el("status").textContent = "주소 확인 필요";
    return;
  }
  if (mode === "live" && !navigator.onLine) {
    errorBox({kind:"network",message:"브라우저가 오프라인입니다. 공개 API에 요청을 보내려면 연결을 복구하세요."});
    el("status").textContent = "오프라인 · 실시간 조회 불가";
    return;
  }
  try {
    const response = await fetch("./api/check?" + query, {signal:controller.signal, cache:"no-store"});
    const data = await response.json();
    if (ticket !== generation) return;
    if (!response.ok) {
      errorBox(data);
      el("status").textContent = modeName(mode) + " 실패";
      return;
    }
    render(data);
    el("status").textContent = (mode === "live" ? "실시간" : "저장 사례") + " 조회 완료";
  } catch (err) {
    if (ticket !== generation) return;
    errorBox({kind:"network", message:"로컬 서버 응답을 받지 못했습니다. 서버 실행 및 브라우저 연결 상태를 확인하세요."});
    el("status").textContent = "로컬 연결 실패";
  }
}

function interpretation(d) {
  const [a,b] = d.pools;
  const s = d.symbol;
  const summary = {
    inactive: ["제보 풀의 최근 체결가 인용 보류", "제보 풀의 24시간 거래는 0건입니다."],
    confirmed: ["복수 DEX에서 가격 교차 확인", "다른 DEX의 적격 풀에서도 제보가의 1% 이내를 관측했습니다."],
    single: ["제보 풀의 표시가만 인용 가능", "다른 DEX의 적격 풀에서 1% 이내 교차 근거를 확보하지 못했습니다."],
    thin: ["제보 풀의 거래 근거 부족", "제보 풀은 24시간 거래·준비금 기준에 미달합니다."],
    unknown: ["제보 풀의 판정 보류", "거래 또는 준비금 필드에 공백이 있습니다."],
    unpriced: ["USD 가격 비교 보류", "제보 풀의 양수 USD 가격을 확인할 수 없습니다."]
  }[d.verdict];
  let figure, unit, caption;
  if (d.verdict === "inactive" && d.ratio != null) {
    figure = fmt(d.ratio, {maximumFractionDigits:2}); unit = "배"; caption = "제보가 ÷ 비교 풀 B";
  } else if (d.verdict === "confirmed" && d.gap != null) {
    figure = fmt(d.gap, {maximumFractionDigits:3}); unit = "%"; caption = "A 대비 B 표시가 차이";
  } else {
    figure = String(d.eligible); unit = "개"; caption = "첫 페이지 적격 풀";
  }
  return {title:summary[0], detail:summary[1], figure, unit, caption};
}

function duplicate(d) {
  const groups = new Map();
  d.pools.forEach((p,i) => {
    const sig = p.trade?.signature;
    if (sig) groups.set(sig, [...(groups.get(sig) || []), letters[i]]);
  });
  const group = [...groups.values()].find(indices => indices.length > 1);
  return group ? group.join("·") + " 풀의 최근 기록은 같은 서명의 고유 트랜잭션 1건입니다." : "";
}
function partial(d) {
  return d.pools.some(p => !["found","empty"].includes(p.tradeState));
}

function reach() {
  const host = location.hostname.toLowerCase().replace(/\.$/, "");
  const loopback = host === "localhost" || host.endsWith(".localhost") || /^127\./.test(host) || host === "[::1]";
  return loopback ? "링크를 만든 기기에서만 열림" : "같은 서버에 접속 가능한 환경에서 열림";
}

function noticeBody(d) {
  return [d.notice, d.limits.length ? d.limits.join(" · ") + ". 해당 체결 미확인." : "",
    "관측 " + utc(d.observed) + " · " + modeName(d.mode) + " · " + (d.provider === "demo" ? "CoinGecko Demo" : "GeckoTerminal")].filter(Boolean).join("\n");
}

function poolTable(d) {
  const rows = d.pools.map((p,i) => {
    const values = [price(p.price), count(p.count), money(p.volume), money(p.reserve)];
    const cells = values.map((val,k) => '<td class="' + (k === 0 ? "price-cell" : "") + '"><span class="extra-mobile">' +
      ["표시가","24h 거래","24h 거래대금","풀 준비금"][k] + '</span>' + escapeHTML(val) + '</td>').join("");
    return '<tr><td><div class="pool-id"><span class="letter ' + (!i ? "report-letter" : "") + '">' + letters[i] +
      '</span><span><span class="pair">' + escapeHTML(p.name) + '</span><small>' + (i ? "비교 풀" : "제보 풀") +
      ' · ' + escapeHTML(dex(p)) + '</small></span></div></td>' + cells + '</tr>';
  }).join("");
  let scope = "첫 페이지 " + d.returned + "행에서 적격 " + d.eligible + "개";
  if (d.others) scope += " · A를 제외한 적격 " + d.others + "개 중 " + d.within + "개가 A 대비 1% 이내";
  if (d.unpricedPeers) scope += " · 가격 비교 미상 " + d.unpricedPeers + "개";
  const sample = d.sample.map(p => '<tr><td>' + p.row + '</td><td>' + link(poolPage(p.address), p.name) + '</td><td>' +
    escapeHTML(dex(p)) + '</td><td>' + p.side + '</td><td>' + escapeHTML(price(p.price)) + '</td><td>' +
    (p.eligible == null ? "미상" : p.eligible ? "적격" : "미달") + '</td></tr>').join("");
  return '<section class="card poolcard"><div class="sec-head"><h2>같은 민트의 풀 비교</h2><span class="tag">' + escapeHTML(d.symbol) +
    ' / USD</span></div><div class="tablewrap"><table class="pool-table"><thead><tr><th>풀 · DEX</th><th>1개 표시가</th><th>24h 거래</th><th>24h 거래대금</th><th>풀 준비금</th></tr></thead><tbody>' +
    rows + '</tbody></table></div><div class="explain"><strong>표본</strong> &nbsp;' + scope +
    '.</div><details class="sample"><summary>첫 페이지 전체 비교 · 일치한 풀 ' + d.matched + '개</summary><table><thead><tr><th>행</th><th>풀</th><th>DEX</th><th>민트 쪽</th><th>표시가</th><th>판정</th></tr></thead><tbody>' +
    sample + '</tbody></table></details></section>';
}

function records(d) {
  const rows = d.pools.map((p,i) => {
    const t = p.trade;
    return '<div class="record"><span class="letter">' + letters[i] + '</span><div><strong>' + escapeHTML(t ? utc(t.at) : "거래 시각 미상") +
      '</strong> <span class="desc">' + escapeHTML(t ? "· 체결가 " + price(t.price) : tradeLabel[p.tradeState] || "증거 미상") +
      '</span></div>' + (t?.signature ? link(explorer(t.signature), "체결 서명 ↗") : p.tradeSource?.raw ? link(p.tradeSource.raw, "원응답 ↗") : "") + '</div>';
  }).join("");
  const note = duplicate(d) || "민트가 일치하는 체결 중 풀 관측 시각까지 가장 최근에 수록된 기록입니다.";
  return '<section class="card trades"><div class="sec-head"><h2>최근 수록 체결</h2><span class="tag">Solana Explorer ↗</span></div><div class="records">' +
    rows + '</div><p class="records-note">' + escapeHTML(note) + '</p></section>';
}

function evidence(d) {
  const list = d.pools.map((p,i) => '<li><strong>' + letters[i] + " · " + escapeHTML(p.name) + '</strong> · ' + escapeHTML(p.side) +
    ' · ' + (p.row ? "목록 " + p.row + "행" : "풀 상세") + '<small>' + escapeHTML(utc(p.observed)) + ' · 매수 ' + count(p.buys) + ' / 매도 ' + count(p.sells) +
    '</small><div class="linkline">' + link(poolPage(p.address), abbrev(p.address) + " ↗") +
    ' ' + link(mintPage(p.base),"base 민트 ↗") + ' ' + link(mintPage(p.quote),"quote 민트 ↗") + '</div></li>').join("");
  const savedNote = d.symbol === "SAMO" && d.mode === "saved" ?
    '<p class="meta">수집 당시 A 풀 웹 화면 제목은 404였습니다. 표시가는 민트별 풀 목록의 해당 행에서 확인했습니다. ' +
    link("/evidence/SAMO/screen-a.capture","당시 화면 기록") + '</p>' : "";
  const fallback = d.fallback ? '<p class="meta">풀 상세 조회 실패 후 같은 민트의 실시간 목록에서 동일한 풀 주소를 확인했습니다.</p>' : "";
  return '<section class="card sourcecard"><div class="aside-head"><h2>관측 출처</h2><span class="tag">' + modeName(d.mode) + '</span></div><p class="meta">' +
    escapeHTML(utc(d.observed)) + ' · 민트 목록 수신</p><p class="meta">대상 민트 · ' + link(mintPage(d.mint), d.symbol + ' ↗') +
    '</p><code class="mint">' + escapeHTML(d.mint) + '</code>' + fallback +
    '<details><summary>고정 원응답과 공개 API · ' + d.sources.length + '개 요청</summary>' + sourceList(d.sources) + savedNote +
    '</details><details><summary>풀 주소와 원본 행 확인</summary><ul class="sources">' + list + '</ul></details></section>';
}

function render(d) {
  const v = interpretation(d);
  const body = noticeBody(d);
  const url = absolute(d.reportPath);
  const scope = reach();
  const copyText = body + "\n근거 (" + scope + ") " + url;
  const warning = d.limits.length ? '<div class="limits"><strong>최근 체결 일부 미확인</strong><ul>' +
    d.limits.map(l => '<li>' + escapeHTML(l) + '</li>').join("") + '</ul></div>' : "";
  const tag = modeName(d.mode) + " · " + d.symbol + " · " + stamp(d.observed);
  el("results").innerHTML = warning + '<div class="layout"><div class="left"><section class="verdict"><div><div class="kicker"><i class="status-dot"></i>' + escapeHTML(tag) +
    '</div><h2>' + escapeHTML(v.title) + '</h2><p>' + escapeHTML(v.detail) + '</p></div><div class="metric"><strong>' + escapeHTML(v.figure) +
    '<small>' + v.unit + '</small></strong><small>' + v.caption + '</small></div></section>' +
    poolTable(d) + records(d) + '</div><div class="right"><section class="card quote"><div class="aside-head"><h2>공지에 붙일 답변</h2></div>' +
    '<blockquote id="noticeText">' + escapeHTML(body) + '</blockquote><p class="report-link">' +
    link(url, "관측 당시 근거 페이지 ↗") + ' · ' + escapeHTML(scope) + '</p><div class="copybox"><button class="copy" id="copy"><i class="copy-icon" aria-hidden="true"></i> 공지와 근거 링크 복사</button>' +
    '<p class="feedback" id="feedback" role="status"></p><textarea hidden class="manual" readonly id="manual" aria-label="직접 복사할 공지와 근거"></textarea></div></section>' +
    evidence(d) + (partial(d) ? '<div class="notice"><strong>거래 근거 일부 미확인</strong><p>각 풀의 거래 응답 상태를 확인하세요.</p>' + retryButtons() + '</div>' : "") + '</div></div>';
  current = {copyText, scope, ticket:generation};
  el("results").hidden = false;
  el("copy").addEventListener("click", copy);
}

async function copy() {
  const job = current;
  if (!job || generation !== job.ticket) return;
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(job.copyText);
    } else {
      const field = el("manual");
      field.hidden = false;
      field.value = job.copyText;
      field.select();
      if (!document.execCommand("copy")) throw new Error("clipboard unavailable");
      el("copy").focus();
    }
    if (current !== job) return;
    el("feedback").textContent = "복사 완료 · " + job.scope;
    el("manual").hidden = true;
  } catch {
    if (current !== job) return;
    el("feedback").textContent = "클립보드 쓰기에 실패했습니다. 아래 선택된 문안을 직접 복사하세요.";
    el("manual").value = job.copyText;
    el("manual").hidden = false;
    el("manual").focus();
    el("manual").select();
  }
}

el("form").addEventListener("submit", event => {event.preventDefault(); lookup();});
el("address").addEventListener("input", () => {clearResult(); el("status").textContent = "주소 변경됨 · 조회 필요";});
el("provider").addEventListener("change", lookup);
el("side").addEventListener("change", lookup);
for (const key of ["saved","live"]) el(key).addEventListener("click", () => {setMode(key); lookup();});
document.addEventListener("click", event => {
  const button = event.target.closest("[data-case], [data-open]");
  if (button && catalog[button.dataset.case || button.dataset.open]) openCase(button.dataset.case || button.dataset.open);
});

(async () => {
  const initial = generation;
  try {
    const response = await fetch("./api/cases");
    catalog = await response.json();
    if (generation === initial) openCase("SAMO");
  } catch {
    if (generation === initial) {
      errorBox({kind:"network",message:"로컬 서버에서 사례 목록을 읽지 못했습니다."});
      el("status").textContent = "로컬 연결 실패";
    }
  }
})();

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("./sw.js").catch(() => {
    // The local HTTP server also serves every saved case without an internet connection.
  });
}
