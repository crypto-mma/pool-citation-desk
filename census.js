/* Ghost Price Census: renders the recorded run and runs the same rules live for one mint. */
"use strict";

const GT = "https://api.geckoterminal.com/api/v2/networks/solana";
const CG_PRICE = "https://api.coingecko.com/api/v3/simple/token_price/solana";
const GHOST_GAP = 5;
const PROGRAMS = {
  pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA: "PumpSwap AMM",
  whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc: "Orca Whirlpool",
  LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo: "Meteora DLMM",
  Eo7WjKq67rjJQSZxS6z3YkapzY3eMj6Xy8X5EQVn5UaB: "Meteora Dynamic AMM",
  cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG: "Meteora DAMM v2",
  "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8": "Raydium AMM v4",
  CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK: "Raydium CLMM",
  CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C: "Raydium CPMM",
};
const DEX_NAMES = {
  meteora: "Meteora",
  "meteora-dlmm": "Meteora DLMM",
  "meteora-damm-v2": "Meteora DAMM v2",
  orca: "Orca",
  pumpswap: "PumpSwap",
  raydium: "Raydium",
  "raydium-clmm": "Raydium CLMM",
  "raydium-cpmm": "Raydium CPMM",
  zerofi: "ZeroFi",
};
const CANONICAL_MINTS = {
  sol: ["SOL", "So11111111111111111111111111111111111111112"],
  wsol: ["SOL", "So11111111111111111111111111111111111111112"],
  usdc: ["USDC", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"],
  usdt: ["USDT", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"],
  jup: ["JUP", "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN"],
  bonk: ["BONK", "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"],
  wif: ["WIF", "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm"],
  ray: ["RAY", "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R"],
  jto: ["JTO", "jtojtomepa8beP8AuQc6eXt5FriJwfFMwQx2v2f9mCL"],
  pyth: ["PYTH", "HZ1JovNiVvGrGNiiYvEozEVgZ58xaU3RKwX8eACQBCt3"],
  orca: ["ORCA", "orcaEKTdK7LKz57vaAYr9QeNsVEPfiu6QeMU1kektZE"],
  popcat: ["POPCAT", "7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr"],
  mew: ["MEW", "MEW1gQWJ3nEXg2qgERiKu7FAFj79PHvQVREQUzScPP5"],
  w: ["W", "85VBFQZC9TZkfaptBWjvUw7YbZjy52A6mjtPGjstQAmQ"],
  tnsr: ["TNSR", "TNSRxcUxoT9xBG3de7PiJyTDYu7kskLqcpddxnEJAS6"],
  drift: ["DRIFT", "DriFtupJYLTosbwoN8koMbEYSx54aFAVLddWsbksjwg7"],
  render: ["RENDER", "rndrizKT3MK1iimdxRdWabcF7Zg7AR5T4nud4EkHBof"],
  hnt: ["HNT", "hntyVP6YFm1Hg25TN9WGLqM12b8TQmcknKrdu1oxWux"],
  pengu: ["PENGU", "2zMMhcVQEXDtdE6vsFS7S7D5oUodfJHE8vd1gnBouauv"],
  trump: ["TRUMP", "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN"],
  fartcoin: ["FARTCOIN", "9BB6NFEcjBCtnNLFko2FqVQBq8HHM13kCyYcdQbgpump"],
  wen: ["WEN", "WENWENvqqNya429ubCdR81ZmD69brwQaaBYY6p3LCpk"],
  samo: ["SAMO", "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"],
};
const dexName = (slug) => DEX_NAMES[slug] || slug || "unknown";
const hasNonAscii = (text) => /[^\x00-\x7F]/.test(String(text || ""));
const poolSymbol = (name, side = "base") => {
  const parts = String(name || "").split("/");
  const raw = (side === "base" ? parts[0] : parts[parts.length - 1] || "").trim();
  return raw.replace(/\s+\d+(?:\.\d+)?%$/, "").trim();
};
function detectLookalike(mint, symbols, names = []) {
  const nonAscii = symbols.some(hasNonAscii) || names.some(hasNonAscii);
  let impersonates = null;
  for (const raw of symbols) {
    const sym = String(raw || "").trim();
    const canonical = CANONICAL_MINTS[sym.toLowerCase()];
    if (canonical && mint && mint !== canonical[1]) {
      impersonates = { symbol: sym, expectedSymbol: canonical[0], expectedMint: canonical[1] };
      break;
    }
  }
  return { nonAscii, impersonates };
}

const $ = (id) => document.getElementById(id);
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const short = (a) => (a ? a.slice(0, 4) + "…" + a.slice(-4) : "");
const plainDecimal = (n, sig) => {
  if (n === 0) return "0";
  const sign = n < 0 ? "-" : "";
  const a = Math.abs(n);
  const exp = Math.floor(Math.log10(a));
  const decimals = Math.min(Math.max(0, sig - 1 - exp), 12);
  const s = a.toFixed(decimals);
  return sign + (s.includes(".") ? s.replace(/\.?0+$/, "") : s);
};
const usd = (n) => {
  if (n == null) return "unknown";
  const a = Math.abs(n);
  if (a >= 1e9) return "$" + (n / 1e9).toFixed(2) + "B";
  if (a >= 1e6) return "$" + (n / 1e6).toFixed(1) + "M";
  if (a >= 1e3) return "$" + (n / 1e3).toFixed(1) + "K";
  if (a >= 1) return "$" + n.toFixed(2);
  if (a === 0) return "$0";
  return "$" + plainDecimal(n, 2);
};
const price = (n) => (n == null ? "unknown" : n >= 1 ? "$" + n.toFixed(4) : "$" + plainDecimal(n, 4));
const sol = (n) => {
  if (n == null) return "n/a";
  if (n === 0) return "0 SOL";
  if (Math.abs(n) >= 1) return Number(n.toFixed(4)).toLocaleString("en-US", { maximumFractionDigits: 4 }) + " SOL";
  const s = n.toFixed(9).replace(/\.?0+$/, "");
  return (s && s !== "0" ? s : plainDecimal(n, 2)) + " SOL";
};
const gapText = (g, quoted, ref) => {
  if (g == null) return "unknown";
  const times = quoted / ref;
  return times >= 2 ? times.toFixed(times >= 100 ? 0 : 1) + "×" : (g > 0 ? "+" : "") + g.toFixed(1) + "%";
};
const gtPool = (a) => `https://www.geckoterminal.com/solana/pools/${encodeURIComponent(a)}`;
const explorer = (a) => `https://explorer.solana.com/address/${encodeURIComponent(a)}`;
const link = (href, text, cls = "") =>
  `<a href="${esc(href)}" target="_blank" rel="noopener"${cls ? ` class="${cls}"` : ""}>${esc(text)}</a>`;
const program = (acct) => {
  if (!acct) return "not read";
  if (!acct.exists) return "account absent";
  return PROGRAMS[acct.owner] || short(acct.owner);
};

let data = null;
const browser = typeof document !== "undefined";
const embed = browser && new URLSearchParams(location.search).get("embed") === "1";
if (embed) document.body.classList.add("embed");

function bars(rows, { width = 720, label, value, max, color, note }) {
  const h = 26;
  const left = 170;
  const right = 120;
  const top = max ?? Math.max(...rows.map(value), 1);
  const body = rows
    .map((r, i) => {
      const w = Math.max(1, ((width - left - right) * value(r)) / top);
      const y = i * h;
      return `<text x="0" y="${y + 17}">${esc(label(r))}</text>
        <rect x="${left}" y="${y + 5}" width="${w}" height="16" rx="2" fill="${color(r)}"></rect>
        <text x="${left + w + 6}" y="${y + 17}" class="muted">${esc(note(r))}</text>`;
    })
    .join("");
  return `<svg viewBox="0 0 ${width} ${rows.length * h + 4}" role="img">${body}</svg>`;
}

function columns(rows, value, label, color) {
  const w = 480, h = 150, top = 18, base = 122;
  const max = Math.max(...rows.map(value), 1);
  const step = w / rows.length;
  const bw = Math.min(36, step * 0.6);
  const body = rows
    .map((r, i) => {
      const bh = Math.max(1, ((base - top) * value(r)) / max);
      const x = i * step + (step - bw) / 2;
      const when = r.startedAt ? r.startedAt.slice(5, 16).replace("T", " ") : r.run;
      return `<rect x="${x}" y="${base - bh}" width="${bw}" height="${bh}" rx="2" fill="${color}"><title>${esc(when)} UTC: ${esc(label(r))}</title></rect>
        <text x="${x + bw / 2}" y="${base - bh - 4}" text-anchor="middle" class="muted">${esc(label(r))}</text>
        ${rows.length <= 8 || i % Math.ceil(rows.length / 8) === 0 ? `<text x="${x + bw / 2}" y="${base + 16}" text-anchor="middle" class="muted">${esc(when.slice(6))}</text>` : ""}`;
    })
    .join("");
  return `<svg viewBox="0 0 ${w} ${h}" role="img">${body}<line x1="0" x2="${w}" y1="${base}" y2="${base}" stroke="var(--line)"></line></svg>`;
}

function renderTrend(skipped) {
  const h = data.history || [];
  if (h.length < 3) return;
  $("trendSection").hidden = false;
  const first = h[0], last = h[h.length - 1];
  $("trendNote").textContent = `${h.length} published runs from ${first.startedAt?.replace("T", " ").slice(0, 16)} to ${last.startedAt?.replace("T", " ").slice(0, 16)} UTC. New runs come from a job scheduled every 4 hours; a run that fails is skipped, not published.${skipped.length ? ` ${skipped.length} attempt${skipped.length === 1 ? " was" : "s were"} skipped because the providers failed; nothing from a skipped attempt is shown.` : ""} Near-empty top pools: ${Math.min(...h.map((r) => r.thinPools))}–${Math.max(...h.map((r) => r.thinPools))} of ${last.pools} per run.`;
  $("trendVolume").innerHTML = columns(h, (r) => r.thinUsd, (r) => usd(r.thinUsd), "var(--ghost)");
  $("trendGhosts").innerHTML = columns(h, (r) => r.ghostPools, (r) => String(r.ghostPools), "var(--depth)");
}

function render() {
  const { meta, volume: v, price: p, aggregate: a } = data;
  $("run").innerHTML = [
    `Recorded ${meta.startedAt.replace("T", " ").replace("Z", " UTC")}`,
    `${meta.requests} requests, ${meta.failed} failed`,
    `Solana slot ${meta.slot?.toLocaleString("en-US") ?? "unknown"}`,
  ]
    .map((part) => `<span class="nowrap">${esc(part)}</span>`)
    .join(" · ");
  $("lead").innerHTML = `<em>${v.thinPools} of the top ${v.pools}</em> Solana pools by reported volume hold under $1,000. Their ${usd(v.thinUsd)} of reported volume is not a figure to quote.`;
  const leadPrefix = `${v.thinPools} of the top ${v.pools} `;
  const bullets = data.headline.length > 1 && data.headline[0].startsWith(leadPrefix) ? data.headline.slice(1) : data.headline;
  $("findings").innerHTML = bullets.map((l) => `<li>${esc(l)}</li>`).join("");
  $("tiles").innerHTML =
    [
      [`${v.thinPools}/${v.pools}`, `top pools by reported volume hold under $1K`, true],
      [usd(v.thinUsd), "24h volume reported by those near-empty pools", true],
      [`${data.leaders.unquotable}/${data.leaders.tokens}`, "volume-leader tokens with no pool passing a basic depth check" + (data.leaders.unmeasured ? ` (${data.leaders.unmeasured} unreadable, left out)` : ""), true],
      [`${data.leaders.unquotableListed}/${data.leaders.unquotable}`, "of those listed with a CoinGecko aggregate price", false],
      [`${p.tokensWithGhost}/${p.tokens}`, "quotable tokens with a ghost price (5%+ off, 0 trades)", false],
    ]
      .map(([b, s, alert]) => `<div class="tile${alert ? " alert" : ""}"><b>${esc(b)}</b><span>${esc(s)}</span></div>`)
      .join("") + `<p class="embedfoot">Ghost Price Census · data by CoinGecko API · ${esc(meta.startedAt.slice(0, 10))} · <a href="./census.html" target="_blank" rel="noopener">full census</a></p>`;
  if (embed) return;

  $("volumeNote").textContent = `Pools ranked by reported 24h USD volume (sort=h24_volume_usd_desc). ${v.thinPools} of the top ${v.pools} report under $1,000 of reserve; ${v.orderBookPools} order-book markets, which hold no pooled reserve by design, are excluded from that count. In a nearly empty pool each swap moves the price wildly, so USD volume computed from those prices can balloon: repeated swaps of the same few tokens can add up to millions in "volume" with almost nothing at stake. We read each SOL-paired pool's own vault on Solana mainnet to confirm it is really empty. A pool that was deep earlier and drained during the day fits the same data; either way its 24h volume can't be quoted as money at depth. This measures the reported figures, not who traded.${v.implausible?.length ? ` Separately, ${v.implausible.length} ${v.implausible.length === 1 ? "pool reports" : "pools report"} an average trade above $1M and ${v.implausible.length === 1 ? "is" : "are"} excluded as references: ${v.implausible.map((x) => `${x.name} (${hasNonAscii(x.name) ? "lookalike non-Latin letters, " : ""}rank #${x.rank}, ${usd(x.volume)} from ${x.trades} trades)`).join(", ")}.` : ""}`;
  const thin = v.worst.slice(0, 10);
  $("volumeChart").innerHTML = bars(thin, {
    label: (r) => `${r.name}`.slice(0, 22),
    value: (r) => r.volume || 0,
    color: () => "var(--ghost)",
    note: (r) => `${usd(r.volume)} on ${usd(r.reserve)}`,
  });
  const lookalikeTag = (r) => {
    const flag = detectLookalike(r.base, [poolSymbol(r.name, "base")], [r.name]);
    if (flag.nonAscii) return `<span class="tag" title="Contains non-Latin lookalike characters">lookalike</span>`;
    if (flag.impersonates) {
      return `<span class="tag" title="Mint ${esc(short(r.base))} is not canonical ${esc(flag.impersonates.expectedSymbol)} (${esc(short(flag.impersonates.expectedMint))})">lookalike</span>`;
    }
    return "";
  };
  $("thinTable").innerHTML =
    `<thead><tr><th>Rank</th><th>Pool</th><th class="num">24h volume</th><th class="num">Reported reserve</th><th class="num">Trades</th><th class="num">SOL in vault (on chain)</th><th class="num">Newest tx before capture</th><th>Program</th><th>Links</th></tr></thead><tbody>` +
    thin
      .map(
        (r) => `<tr><td>#${r.rank}</td><td>${esc(r.name)}${lookalikeTag(r)}</td><td class="num">${usd(r.volume)}</td><td class="num bad">${usd(r.reserve)}</td><td class="num">${r.trades?.toLocaleString("en-US") ?? "unknown"}</td><td class="num">${sol(r.account?.solVault)}</td><td class="num">${r.account?.txRate ? ago(r.account.txRate.newest) : "–"}</td><td>${esc(program(r.account))}</td><td>${link(gtPool(r.address), "Pool")} · ${link(explorer(r.address), "Explorer")}</td></tr>`,
      )
      .join("") +
    "</tbody>";

  const co = p.cohorts || {};
  const coText = Object.entries(co).map(([k, c]) => `${k}: ${c.tokensWithGhost} of ${c.tokens} tokens, ${c.ghostPools} pools`).join("; ");
  $("priceNote").textContent = `For ${p.tokens} tokens, every pool on the first page was compared with the token's liquid pool (its eligible pool with the largest reserve). ${p.ghostPools} pools quoted a price at least ${GHOST_GAP}% away and recorded zero trades in 24 hours. By cohort: ${coText}. Anything that reads "a pool price" without checking activity can pick these up.`;
  $("gapChart").innerHTML = bars(p.histogram, {
    label: (r) => `${r.label} away`,
    value: (r) => r.count,
    color: (r) => (r.label.startsWith("5") ? "var(--muted-bar)" : "var(--ghost)"),
    note: (r) => `${r.count} ${r.count === 1 ? "pool" : "pools"}`,
  });
  $("ghostTable").innerHTML =
    `<thead><tr><th>Token</th><th>Ghost pool</th><th>DEX</th><th class="num">Quoted</th><th class="num">Liquid price</th><th class="num">Off by</th><th class="num">Trades 24h</th><th>Program (on chain)</th><th>Links</th></tr></thead><tbody>` +
    p.worst
      .slice(0, 15)
      .map(
        (g) => `<tr><td>${esc(g.symbol)}</td><td>${esc(g.name)}</td><td>${esc(dexName(g.dex))}</td><td class="num">${price(g.price)}</td><td class="num">${price(g.reference)}</td><td class="num bad">${gapText(g.gap, g.price, g.reference)}</td><td class="num">${g.trades ?? "unknown"}</td><td>${esc(program(g.account))}</td><td>${link(gtPool(g.address), "Pool")} · ${link(explorer(g.address), "Explorer")}</td></tr>`,
      )
      .join("") +
    "</tbody>";

  const ghostGapNote =
    a.ghostTokens && a.ghostTokensMaxGap != null
      ? `, and within ${a.ghostTokensMaxGap.toFixed(1)}% for all ${a.ghostTokens} listed tokens that have ghost pools, so the ghosts did not move it`
      : "";
  $("tokenNote").textContent = `CoinGecko's aggregate USD price was within 1% of the liquid pool for ${a.within1} of the ${a.tokens} tokens it lists (median gap ${a.medianAbsGap?.toFixed(2) ?? "unknown"}%)${ghostGapNote}. Of the ${a.thinTokens} studied tokens behind near-empty pools, CoinGecko lists an aggregate price for ${a.thinTokensListed}. Quote the aggregate, or a pool that passes the activity and depth check.`;
  $("tokenTable").innerHTML =
    `<thead><tr><th>Token</th><th>Cohort</th><th class="num">Pools</th><th class="num">Ghosts</th><th>Liquid reference pool</th><th class="num">Liquid price</th><th class="num">CoinGecko aggregate</th><th class="num">Gap</th><th>Raw</th></tr></thead><tbody>` +
    data.tokens
      .map(
        (t) => `<tr><td>${link(gtToken(t.mint), t.symbol)}</td><td>${esc(t.cohort)}</td><td class="num">${t.pools}</td><td class="num${t.ghosts.length ? " bad" : ""}">${t.ghosts.length}</td><td>${esc(t.reference.name)} · ${esc(dexName(t.reference.dex))}</td><td class="num">${price(t.reference.price)}</td><td class="num">${t.aggregate != null ? price(t.aggregate) : "not listed"}</td><td class="num">${t.aggregateGap != null ? t.aggregateGap.toFixed(2) + "%" : "–"}</td><td>${t.raw ? link("./census/objects/" + t.raw, "pools") : ""} ${t.priceRaw ? link("./census/objects/" + t.priceRaw, "price") : ""}</td></tr>`,
      )
      .join("") +
    "</tbody>";

  $("method").textContent = `Source: ${meta.provider}, plus CoinGecko /simple/token_price and Solana mainnet RPC. Run ${meta.run}, ${meta.startedAt} to ${meta.finishedAt}. Every response was stored byte for byte with a receipt; the numbers above are recomputed from those bytes by census/replay.py, and the test suite checks they match.`;
  if (data.history?.length > 1)
    $("method").textContent += ` Published runs so far: ${data.history.length}; every one is replayed from its own receipts when the summary is rebuilt.`;
  $("evidence").innerHTML = `Evidence: ${link("./census/" + meta.receipts, "all " + meta.requests + " request receipts (URL, UTC time, HTTP status, SHA-256 of the raw body)")} · ${link("./census/latest.json", "summary JSON")}`;
}

const ago = (t) => {
  const s = Math.round(Date.parse(data.meta.startedAt) / 1000 - t);
  return s < 0 ? "during the run" : s < 3600 ? Math.round(s / 60) + " min" : (s / 3600).toFixed(1) + " h";
};
const gtToken = (m) => `https://www.geckoterminal.com/solana/tokens/${encodeURIComponent(m)}`;

function say(text) {
  $("shareStatus").textContent = text;
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    $("manual").hidden = true;
    say("Copied.");
  } catch {
    const box = $("manual");
    box.hidden = false;
    box.value = text;
    box.select();
    say("Clipboard blocked. The text is selected; copy it manually.");
  }
}

function pageUrl() {
  return location.href.split(/[?#]/)[0];
}

function thread() {
  const { volume: v, price: p, meta } = data;
  const w = p.worst[0];
  const t = v.worst.find((r) => r.account?.solVault != null) || v.worst[0];
  const post3 = w
    ? `3/ Ghost prices: ${p.tokensWithGhost} of ${p.tokens} quotable tokens have a pool quoting ${GHOST_GAP}%+ off the liquid pool with zero trades in 24h. Worst: ${w.symbol} on ${dexName(w.dex)}, ${gapText(w.gap, w.price, w.reference)} the liquid price.`
    : `3/ Ghost prices: ${p.tokensWithGhost} of ${p.tokens} quotable tokens have a pool quoting ${GHOST_GAP}%+ off the liquid pool with zero trades in 24h.`;
  const aggGap = data.aggregate.ghostTokensMaxGap != null ? ` Where ghosts exist, its aggregate stayed within ${data.aggregate.ghostTokensMaxGap.toFixed(1)}% of the liquid pool.` : "";
  return [
    `1/ ${v.thinPools} of the top ${v.pools} Solana pools by reported 24h volume hold under $1K. Together they report ${usd(v.thinUsd)} of "volume". Census of ${meta.startedAt.slice(0, 10)}, data by @coingecko_api.`,
    `2/ Example: ${t.name} reports ${usd(t.volume)} in 24h. Its own SOL vault on Solana held ${t.account?.solVault != null ? sol(t.account.solVault) : "unknown"} at slot ${(t.account?.vaultSlot ?? meta.slot)?.toLocaleString("en-US")}. Reported volume cannot be quoted at depth.`,
    post3,
    `4/ ${data.leaders.unquotable} of the ${data.leaders.tokens} tokens leading that ranking have no pool passing a basic depth check; CoinGecko prices ${data.leaders.unquotableListed} of them.${aggGap} Quote the aggregate. Receipts: ${pageUrl()} @superteam`,
  ].join("\n\n");
}

function card() {
  const { volume: v, price: p, aggregate: a, meta } = data;
  const c = document.createElement("canvas");
  c.width = 1200;
  c.height = 675;
  const x = c.getContext("2d");
  const font = (w, s) => `${w} ${s}px -apple-system, "Segoe UI", Roboto, Arial, sans-serif`;
  x.fillStyle = "#121418";
  x.fillRect(0, 0, 1200, 675);
  x.fillStyle = "#9aa1ad";
  x.font = font(600, 24);
  x.fillText(`GHOST PRICE CENSUS · SOLANA · ${meta.startedAt.slice(0, 10)}`, 64, 82);
  x.fillStyle = "#ff8f78";
  x.font = font(800, 150);
  x.fillText(`${v.thinPools}/${v.pools}`, 56, 250);
  x.fillStyle = "#eceef2";
  x.font = font(600, 36);
  x.fillText(`top Solana pools by reported volume hold under $1K,`, 64, 310);
  x.fillText(`yet report ${usd(v.thinUsd)} of 24h "volume" between them.`, 64, 356);
  const tiles = [
    [`${data.leaders.unquotable}/${data.leaders.tokens}`, "volume leaders: unquotable"],
    [`${data.leaders.unquotableListed}/${data.leaders.unquotable}`, "of those priced by CoinGecko"],
    [`${p.tokensWithGhost}/${p.tokens}`, "tokens with a ghost price"],
  ];
  tiles.forEach(([b, s], i) => {
    const left = 64 + i * 370;
    x.fillStyle = "#1a1d23";
    x.fillRect(left, 410, 340, 150);
    x.fillStyle = i === 0 ? "#ff8f78" : "#8fb0ff";
    x.font = font(800, 60);
    x.fillText(b, left + 24, 490);
    x.fillStyle = "#9aa1ad";
    x.font = font(500, 21);
    x.fillText(s, left + 24, 532);
  });
  x.fillStyle = "#9aa1ad";
  x.font = font(500, 20);
  x.fillText(`Data by CoinGecko API · GeckoTerminal · Solana mainnet slot ${meta.slot ?? "unknown"} · every number has a receipt`, 64, 625);
  c.toBlob((blob) => {
    const a2 = document.createElement("a");
    a2.href = URL.createObjectURL(blob);
    a2.download = `ghost-price-census-${meta.run}.png`;
    a2.click();
    setTimeout(() => URL.revokeObjectURL(a2.href), 2000);
    say("Card downloaded.");
  }, "image/png");
}

/* Live check: same rules as census/analyze.py token_census(). */
const num = (v) => {
  const n = typeof v === "string" || typeof v === "number" ? Number(v) : NaN;
  return Number.isFinite(n) && n >= 0 ? n : null;
};
const relId = (row, key) => {
  const id = row?.relationships?.[key]?.data?.id;
  return typeof id === "string" && id.startsWith("solana_") ? id.slice(7) : null;
};

function classify(mint, rows) {
  const pools = [];
  const seen = new Set();
  for (const row of rows) {
    const at = row?.attributes || {};
    const base = relId(row, "base_token");
    const quote = relId(row, "quote_token");
    if (!at.address || seen.has(at.address) || (mint !== base && mint !== quote)) continue;
    const side = mint === base ? "base" : "quote";
    const p = num(at[side + "_token_price_usd"]);
    if (!p) continue;
    seen.add(at.address);
    const h = at.transactions?.h24 || {};
    const buys = num(h.buys);
    const sells = num(h.sells);
    const count = buys != null && sells != null ? buys + sells : null;
    const volume = num(at.volume_usd?.h24);
    const reserve = num(at.reserve_in_usd);
    const checks = [[count, 1], [volume, 100], [reserve, 1000]];
    const eligible = checks.some(([v, l]) => v != null && v < l) ? false : checks.some(([v]) => v == null) ? null : true;
    const name = at.name || short(at.address);
    const symbol = poolSymbol(name, side);
    const implausible = Boolean(count && volume != null && volume / count > 1e6);
    pools.push({ address: at.address, name, symbol, side, dex: relId(row, "dex") || row?.relationships?.dex?.data?.id, price: p, count, volume, reserve, eligible, implausible });
  }
  const lookalike = detectLookalike(mint, pools.map((p) => p.symbol), pools.map((p) => p.name));
  const implausible = pools.filter((p) => p.implausible);
  // Same as census/analyze.py: a reported average trade above $1M is implausible.
  const eligible = pools.filter((p) => p.eligible === true && !p.implausible);
  if (!eligible.length) return { pools, ref: null, ghosts: [], implausible, lookalike };
  const ref = eligible.reduce((m, p) => ((p.reserve || 0) > (m.reserve || 0) || ((p.reserve || 0) === (m.reserve || 0) && (p.volume || 0) > (m.volume || 0)) ? p : m));
  const ghosts = pools
    .filter((p) => p !== ref)
    .map((p) => ({ ...p, gap: (p.price / ref.price - 1) * 100 }))
    .filter((p) => Math.abs(p.gap) >= GHOST_GAP && p.count === 0)
    .sort((a, b) => Math.abs(b.gap) - Math.abs(a.gap));
  return { pools, ref, ghosts, implausible, lookalike };
}

let liveSeq = 0;
let liveController = null;

function formatAggregateLine(cgState, refPrice) {
  if (cgState.status === "ok") {
    const gapNote = refPrice ? ` (${((cgState.usd / refPrice - 1) * 100).toFixed(2)}% from the liquid pool)` : "";
    return ` CoinGecko aggregate: ${price(cgState.usd)}${gapNote}.`;
  }
  if (cgState.status === "unlisted") return " CoinGecko lists no aggregate price for this mint.";
  if (cgState.status === "rate_limited") return " CoinGecko aggregate lookup is rate limited (HTTP 429); try again in a minute.";
  if (cgState.status === "http_error") return ` CoinGecko aggregate lookup returned HTTP ${cgState.http}.`;
  return " CoinGecko aggregate lookup failed (network error).";
}

function guardBlock(r, mint) {
  const warnings = [];
  if (r.lookalike?.nonAscii) {
    warnings.push("Lookalike character warning: pool names contain non-Latin characters (for example, homoglyphs mimicking USDT). Verify the exact mint address before quoting.");
  }
  if (r.lookalike?.impersonates) {
    const imp = r.lookalike.impersonates;
    warnings.push(`Lookalike token warning: pool symbol matches established ${imp.expectedSymbol}, but mint ${short(mint)} is not the canonical ${imp.expectedSymbol} mint (${short(imp.expectedMint)}).`);
  }
  if (r.implausible?.length) {
    const top = r.implausible[0];
    warnings.push(`Implausible volume guard: excluded ${r.implausible.length} ${r.implausible.length === 1 ? "pool" : "pools"} reporting an average trade above $1M (${top.name}: ${usd(top.volume)} from ${top.count} trades).`);
  }
  return warnings.length ? `<div class="guard">${warnings.map((w) => `<p>${esc(w)}</p>`).join("")}</div>` : "";
}

async function live(event) {
  if (event) event.preventDefault();
  const mint = $("mint").value.trim();
  const out = $("liveOut");
  if (!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(mint)) {
    out.innerHTML = `<p class="verdict">That doesn't look like a Solana mint address.</p>`;
    return;
  }
  const seq = ++liveSeq;
  liveController?.abort();
  const ctrl = new AbortController();
  liveController = ctrl;
  const timer = setTimeout(() => ctrl.abort(), 15000);
  out.textContent = "Reading pools and CoinGecko's aggregate price…";
  const started = new Date().toISOString().slice(0, 19) + "Z";
  try {
    const [pr, cg] = await Promise.all([
      fetch(`${GT}/tokens/${mint}/pools?page=1`, { headers: { Accept: "application/json" }, signal: ctrl.signal }),
      fetch(`${CG_PRICE}?contract_addresses=${mint}&vs_currencies=usd&include_last_updated_at=true`, { signal: ctrl.signal }).catch(() => null),
    ]);
    if (seq !== liveSeq) return;
    if (pr.status === 429) throw new Error("The public pool API is rate limited right now (HTTP 429). Try again in a minute.");
    if (pr.status === 404) throw new Error("No pools found for this mint.");
    if (!pr.ok) throw new Error(`Pool lookup returned HTTP ${pr.status}.`);
    const rows = (await pr.json()).data || [];
    let cgState = { status: "network" };
    if (cg) {
      if (cg.status === 429) cgState = { status: "rate_limited" };
      else if (!cg.ok) cgState = { status: "http_error", http: cg.status };
      else {
        const agg = num((await cg.json())?.[mint]?.usd);
        cgState = agg != null ? { status: "ok", usd: agg } : { status: "unlisted" };
      }
    }
    if (seq !== liveSeq) return;
    const r = classify(mint, rows);
    const guards = guardBlock(r, mint);
    const aggLine = formatAggregateLine(cgState, r.ref?.price);
    if (!r.ref) {
      out.innerHTML = `<p class="verdict bad">None of the ${r.pools.length} priced pools passes the activity and depth check. No pool price here is safe to quote.${aggLine}</p>${guards}<p class="sub">Read live at ${started} from GeckoTerminal and CoinGecko. Not recorded.</p>`;
      return;
    }
    const list = r.ghosts
      .slice(0, 8)
      .map((g) => `<li>${esc(g.name)} on ${esc(dexName(g.dex))}: ${price(g.price)}, ${gapText(g.gap, g.price, r.ref.price)} off, ${g.count ?? "unknown"} trades · ${link(gtPool(g.address), "Pool")} · ${link(explorer(g.address), "Explorer")}</li>`)
      .join("");
    out.innerHTML = `<p class="verdict${r.ghosts.length ? " bad" : ""}"><b>${r.ghosts.length} ghost price${r.ghosts.length === 1 ? "" : "s"}</b> among ${r.pools.length} priced pools. Liquid reference: ${esc(r.ref.name)} on ${esc(dexName(r.ref.dex))} at ${price(r.ref.price)} (${usd(r.ref.reserve)} reserve, ${r.ref.count} trades).${aggLine}</p>${guards}${list ? `<ul>${list}</ul>` : ""}<p class="sub">Read live at ${started} from GeckoTerminal and CoinGecko. Not recorded.</p>`;
  } catch (err) {
    if (seq !== liveSeq) return;
    const msg = err?.name === "AbortError" ? "The live read timed out after 15 seconds." : err.message || "The live read failed.";
    out.innerHTML = `<p class="verdict">${esc(msg)} The recorded census above is unaffected.</p>`;
  } finally {
    clearTimeout(timer);
  }
}

async function boot() {
  try {
    const res = await fetch("./census/latest.json", { cache: "no-cache" });
    if (!res.ok) throw new Error("HTTP " + res.status);
    data = await res.json();
    render();
    let skipped = [];
    try {
      const sk = await fetch("./census/skipped.json", { cache: "no-cache" });
      if (sk.ok) skipped = await sk.json();
    } catch {}
    if (!embed) renderTrend(Array.isArray(skipped) ? skipped : []);
  } catch (err) {
    $("run").textContent = "The recorded census could not be loaded (" + err.message + ").";
    return;
  }
  $("card").addEventListener("click", card);
  $("thread").addEventListener("click", () => copy(thread()));
  $("embed").addEventListener("click", () =>
    copy(`<iframe src="${pageUrl()}?embed=1" width="100%" height="260" style="border:0" title="Ghost Price Census"></iframe>`),
  );
  $("liveForm").addEventListener("submit", live);
  for (const btn of document.querySelectorAll("[data-sample-mint]")) {
    btn.addEventListener("click", () => {
      $("mint").value = btn.dataset.sampleMint;
      live();
    });
  }
}

if (browser) boot();
if (typeof module !== "undefined") module.exports = { classify, detectLookalike, formatAggregateLine, plainDecimal, usd, price, sol, dexName };
