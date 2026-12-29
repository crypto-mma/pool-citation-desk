/* Ghost Price Census: renders the recorded run in Census Editorial layout
   and runs the same rules live for any Solana token mint. */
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
  const times = ref ? quoted / ref : 1 + g / 100;
  return times >= 2 ? times.toFixed(times >= 100 ? 0 : 1) + "×" : (g > 0 ? "+" : "") + g.toFixed(1) + "%";
};
const gtPool = (a) => `https://www.geckoterminal.com/solana/pools/${encodeURIComponent(a)}`;
const gtToken = (m) => `https://www.geckoterminal.com/solana/tokens/${encodeURIComponent(m)}`;
const explorer = (a) => `https://explorer.solana.com/address/${encodeURIComponent(a)}`;
const link = (href, text, cls = "") =>
  `<a href="${esc(href)}" target="_blank" rel="noopener"${cls ? ` class="${cls}"` : ""}>${esc(text)}</a>`;
const program = (acct) => {
  if (!acct) return "not read";
  if (!acct.exists) return "account absent";
  return PROGRAMS[acct.owner] || short(acct.owner);
};
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const fmtStamp = (iso) => {
  if (!iso) return "unknown";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const hh = String(d.getUTCHours()).padStart(2, "0");
  const mm = String(d.getUTCMinutes()).padStart(2, "0");
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}, ${hh}:${mm} UTC`;
};

function waffleCounts(volume) {
  const total = Math.max(1, volume?.pools || 100);
  const thin = Math.max(0, Math.min(total, volume?.thinPools || 0));
  const book = Math.max(0, Math.min(total - thin, volume?.orderBookPools || 0));
  const deep = Math.max(0, total - thin - book);
  if (total === 100) {
    return { total, thin, deep, book, cellsThin: thin, cellsDeep: deep, cellsBook: book };
  }
  const cellsThin = Math.round((thin / total) * 100);
  const cellsBook = Math.round((book / total) * 100);
  const cellsDeep = Math.max(0, 100 - cellsThin - cellsBook);
  return { total, thin, deep, book, cellsThin, cellsDeep, cellsBook };
}

function ghostMultiple(g) {
  if (g.reference && g.price && g.price >= g.reference) return g.price / g.reference;
  if (g.reference && g.price && g.price > 0) return Math.max(1, g.reference / g.price);
  return Math.max(1, 1 + Math.abs(g.gap || 0) / 100);
}

function dumbbellScale(rows) {
  const maxVal = Math.max(...rows.map(ghostMultiple), 10);
  const upper = [20, 50, 100, 200, 500, 1000, 2000, 5000].find((cap) => cap >= maxVal) || Math.ceil(maxVal);
  const allTicks = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000].filter((t) => t <= upper);
  if (allTicks[allTicks.length - 1] !== upper) allTicks.push(upper);
  const majorTicks = allTicks.filter((t) => {
    if (t === 1 || t === 10 || t === 100 || t === 1000) return true;
    return t === upper && upper / 100 >= 5;
  });
  const pos = (v) => {
    const clamped = Math.max(1, Math.min(upper, v));
    return (Math.log10(clamped) / Math.log10(upper)) * 100;
  };
  return { upper, allTicks, majorTicks, pos };
}

let data = null;
let gapShown = 10;
const browser = typeof document !== "undefined";
const embed = browser && new URLSearchParams(location.search).get("embed") === "1";
if (embed) document.body.classList.add("embed");

function renderWaffle(volume) {
  const w = waffleCounts(volume);
  const cell = 24;
  const gap = 5;
  const size = 10 * cell + 9 * gap + 2;
  let rects = "";
  for (let i = 0; i < 100; i++) {
    const x = 1 + (i % 10) * (cell + gap);
    const y = 1 + Math.floor(i / 10) * (cell + gap);
    const cls = i < w.cellsThin ? "c-thin" : i < w.cellsThin + w.cellsDeep ? "c-deep" : "c-book";
    rects += `<rect class="${cls}" x="${x}" y="${y}" width="${cell}" height="${cell}" rx="1"/>`;
  }
  $("waffle").innerHTML = `<svg viewBox="0 0 ${size} ${size}" role="img" aria-label="10 by 10 waffle chart: ${w.thin} near-empty pools under $1,000, ${w.deep} pools with depth, ${w.book} order books excluded">${rects}</svg>`;
  $("waffleKey").innerHTML =
    `<li><i class="sw thin" aria-hidden="true"></i><b>${w.thin}</b><span>near-empty (under $1,000 reserve)</span></li>` +
    `<li><i class="sw deep" aria-hidden="true"></i><b>${w.deep}</b><span>has depth ($1,000 or more)</span></li>` +
    `<li><i class="sw book" aria-hidden="true"></i><b>${w.book}</b><span>order book, excluded</span></li>`;
}

function renderDumbbell() {
  const { price: p, aggregate: a, tokens } = data;
  const rows = p.worst || [];
  const tokenMap = new Map((tokens || []).map((t) => [t.mint, t]));
  const maxGapText = a.ghostTokensMaxGap != null ? `${a.ghostTokensMaxGap.toFixed(1)}%` : "1%";

  if (!rows.length) {
    $("h-gap").textContent = "No ghost prices recorded in this run";
    $("gapChart").innerHTML = `<p class="sub">Zero pools quoted 5% or more away from the liquid price with 0 trades in 24h.</p>`;
    $("gapMoreWrap").hidden = true;
    return;
  }

  const worst = rows[0];
  $("h-gap").textContent = `The worst ghost prices were up to ${gapText(worst.gap, worst.price, worst.reference)} the tradable price`;
  const co = p.cohorts || {};
  const coText = Object.entries(co)
    .map(([k, c]) => `${k}: ${c.tokensWithGhost} of ${c.tokens} tokens (${c.ghostPools} pools)`)
    .join("; ");
  $("priceNote").textContent = `Pools quoting at least ${GHOST_GAP}% away from the token's liquid pool with 0 trades in 24 hours. Scale is logarithmic; CoinGecko's aggregate stayed within ${maxGapText} of the liquid price. By cohort: ${coText}.`;

  $("gapKey").innerHTML =
    `<span><i class="liq" aria-hidden="true"></i>Liquid price (1×)</span>` +
    `<span><i class="cg" aria-hidden="true"></i>CoinGecko aggregate (within ${esc(maxGapText)})</span>` +
    `<span><i class="q" aria-hidden="true"></i>Ghost pool quote (0 trades in 24h)</span>`;

  const scale = dumbbellScale(rows);
  const axisTicks = scale.majorTicks
    .map((tick) => {
      const pct = scale.pos(tick).toFixed(2);
      const cls = tick === 1 ? "edge0" : tick === scale.upper ? "edge100" : "";
      return `<span class="${cls}" style="left:${pct}%">${tick}×</span>`;
    })
    .join("");
  const axisHtml =
    `<div class="gap-axis">` +
    `<span class="h-name">Pool</span>` +
    `<div class="gap-ticks">${axisTicks}</div>` +
    `<span class="h-val">Off by</span>` +
    `<span class="h-side">Quoted vs tradable · 24h</span>` +
    `</div>`;

  const slice = rows.slice(0, gapShown);
  const gridHtml = scale.allTicks
    .map((tick) => {
      const major = tick === 10 || tick === 100 ? " major" : "";
      return `<i class="grid${major}" style="left:${scale.pos(tick).toFixed(2)}%"></i>`;
    })
    .join("");

  const rowsHtml = slice
    .map((g) => {
      const mult = ghostMultiple(g);
      const pct = scale.pos(mult);
      const tok = tokenMap.get(g.mint);
      const aggMult = tok?.aggregateGap != null ? 1 + Math.abs(tok.aggregateGap) / 100 : null;
      const cgPct = aggMult != null ? Math.max(0.7, scale.pos(aggMult)) : null;
      const venue = g.account ? program(g.account) : dexName(g.dex);
      const cgDot = cgPct != null ? `<i class="dot cg" style="left:${cgPct.toFixed(2)}%" title="CoinGecko aggregate (${tok.aggregateGap.toFixed(2)}% from liquid)"></i>` : "";
      return (
        `<div class="gap-row">` +
        `<div class="name">${esc(g.name)} <span>· ${esc(venue)}</span></div>` +
        `<div class="gap-track">${gridHtml}<i class="bar" style="left:0;width:${pct.toFixed(2)}%"></i><i class="dot liq" style="left:0" title="Liquid price ${esc(price(g.reference))}"></i>${cgDot}<i class="dot q" style="left:${pct.toFixed(2)}%" title="Ghost quote ${esc(price(g.price))}"></i></div>` +
        `<div class="val">${esc(gapText(g.gap, g.price, g.reference))}</div>` +
        `<div class="side">${esc(price(g.price))} vs ${esc(price(g.reference))} · ${g.trades ?? 0} trades</div>` +
        `</div>`
      );
    })
    .join("");

  $("gapChart").innerHTML = axisHtml + rowsHtml;

  const moreWrap = $("gapMoreWrap");
  if (rows.length > 10) {
    moreWrap.hidden = false;
    $("gapMore").textContent = gapShown === 10 ? `Show all ${rows.length} recorded ghost pools` : "Show top 10 only";
  } else {
    moreWrap.hidden = true;
  }

  const bucketLabels = {
    "over 10×": "over 10×",
    "2\u201310×": "between 2× and 10×",
    "20\u2013100%": "between 20% and 100% off",
    "5\u201320%": "between 5% and 20% off",
  };
  const histoParts = (p.histogram || [])
    .slice()
    .reverse()
    .map((b) => `${b.count} ${bucketLabels[b.label] || b.label}`);
  $("gapHisto").textContent = `All ${p.ghostPools} ghost pools by gap: ${histoParts.join(", ")}.`;
}

function sparkline(el, history, getValue, formatValue, hi) {
  const W = 520;
  const H = 148;
  const L = 12;
  const R = 74;
  const T = 22;
  const B = 28;
  const vals = history.map(getValue);
  const maxVal = hi ?? Math.max(...vals, 1) * 1.15;
  const xs = (i) => (vals.length <= 1 ? L : L + (i * (W - L - R)) / (vals.length - 1));
  const ys = (v) => T + ((maxVal - v) / maxVal) * (H - T - B);
  const path = vals.map((v, i) => `${i ? "L" : "M"}${xs(i).toFixed(1)} ${ys(v).toFixed(1)}`).join(" ");
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img"><line class="ax" x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}"/>`;
  svg += `<path class="ln" d="${path}"/>`;
  vals.forEach((v, i) => {
    const last = i === vals.length - 1;
    const when = history[i].startedAt ? history[i].startedAt.slice(5, 16).replace("T", " ") : history[i].run;
    svg += `<circle class="pt${last ? " last" : ""}" cx="${xs(i).toFixed(1)}" cy="${ys(v).toFixed(1)}" r="4"><title>${esc(when)} UTC: ${esc(formatValue(v))}</title></circle>`;
  });
  svg += `<text class="v" x="${xs(0).toFixed(1)}" y="${(ys(vals[0]) - 10).toFixed(1)}" text-anchor="start">${esc(formatValue(vals[0]))}</text>`;
  const lastIdx = vals.length - 1;
  svg += `<text class="v" x="${(xs(lastIdx) + 10).toFixed(1)}" y="${(ys(vals[lastIdx]) + 4).toFixed(1)}" text-anchor="start">${esc(formatValue(vals[lastIdx]))}</text>`;
  const midIdx = history.length >= 5 ? Math.floor(lastIdx / 2) : -1;
  history.forEach((h, i) => {
    if (i !== 0 && i !== lastIdx && i !== midIdx) return;
    const d = new Date(h.startedAt);
    const lbl = Number.isNaN(d.getTime())
      ? h.run
      : `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")}`;
    const anchor = i === 0 ? "start" : i === lastIdx ? "end" : "middle";
    svg += `<text x="${xs(i).toFixed(1)}" y="${H - 6}" text-anchor="${anchor}">${esc(lbl)}</text>`;
  });
  el.innerHTML = svg + "</svg>";
}

function renderTrend(skipped) {
  const h = data.history || [];
  if (h.length < 3) return;
  $("trendSection").hidden = false;
  const first = h[0];
  const last = h[h.length - 1];
  const minThin = Math.min(...h.map((r) => r.thinPools));
  const maxThin = Math.max(...h.map((r) => r.thinPools));
  $("trendNote").textContent = `${h.length} published runs from ${fmtStamp(first.startedAt)} to ${fmtStamp(last.startedAt)}. New runs come from a job scheduled every 4 hours; failed runs are skipped.${skipped.length ? ` ${skipped.length} attempt${skipped.length === 1 ? " was" : "s were"} skipped due to upstream failures.` : ""}`;
  $("trendVolSub").textContent = `${minThin} to ${maxThin} of the top ${last.pools} pools each run`;
  const maxUsd = Math.max(...h.map((r) => r.thinUsd), 1) * 1.15;
  const maxGhosts = Math.max(...h.map((r) => r.ghostPools), 10) * 1.2;
  sparkline($("trendVolume"), h, (r) => r.thinUsd, (v) => usd(v), maxUsd);
  sparkline($("trendGhosts"), h, (r) => r.ghostPools, (v) => `${v} pools`, maxGhosts);
}

const ago = (t) => {
  const s = Math.round(Date.parse(data.meta.startedAt) / 1000 - t);
  return s < 0 ? "during the run" : s < 3600 ? Math.round(s / 60) + " min" : (s / 3600).toFixed(1) + " h";
};

function render() {
  const { meta, volume: v, price: p, aggregate: a, leaders } = data;
  $("run").innerHTML = [
    `Recorded ${fmtStamp(meta.startedAt)}`,
    `${meta.requests} requests, ${meta.failed} failed`,
    `Solana slot ${meta.slot?.toLocaleString("en-US") ?? "unknown"}`,
  ]
    .map((part) => `<span class="nowrap">${esc(part)}</span>`)
    .concat(`<a href="#evidence" class="nowrap">Receipts</a>`)
    .join("");

  $("lead").textContent = `${v.thinPools} of Solana's top ${v.pools} pools are nearly empty.`;
  $("leadDek").innerHTML = `Each holds under $1,000. Together they report <b>${esc(usd(v.thinUsd))}</b> of 24h volume, so that figure is not money at depth.`;

  renderWaffle(v);

  const worst = p.worst?.[0];
  const over100 = (p.worst || []).filter((g) => ghostMultiple(g) >= 100).length;
  const maxGapText = a.ghostTokensMaxGap != null ? `${a.ghostTokensMaxGap.toFixed(1)}%` : "1%";
  const finding2Head =
    over100 > 0
      ? `${over100} pool${over100 === 1 ? " quotes" : "s quote"} over 100× the real price`
      : worst
        ? `Worst ghost quote is ${gapText(worst.gap, worst.price, worst.reference)} the real price`
        : "No ghost pools over 5% off";
  const finding2Body = worst
    ? `Worst: ${worst.name} on ${program(worst.account)} quotes ${price(worst.price)} while ${worst.symbol} trades at ${price(worst.reference)}.`
    : "Every recorded pool stayed within 5% of the liquid reference or recorded trades.";

  $("findings").innerHTML =
    `<li><strong class="ghost">${p.tokensWithGhost} of ${p.tokens} tokens have a ghost price</strong>Pools quoting ${GHOST_GAP}%+ away from the liquid pool with 0 trades in 24h (${p.ghostPools} pools total).</li>` +
    `<li><strong class="ghost">${esc(finding2Head)}</strong>${esc(finding2Body)}</li>` +
    `<li><strong>CoinGecko aggregate held within ${esc(maxGapText)}</strong>For all ${a.ghostTokens} listed tokens with ghost pools, the aggregate stayed next to the tradable price. ${leaders.unquotable} of ${leaders.tokens} volume-leader tokens have no quotable pool (${leaders.unquotableListed} listed).</li>`;

  $("tiles").innerHTML =
    [
      [`${v.thinPools}/${v.pools}`, `top pools by reported volume hold under $1K`, true],
      [usd(v.thinUsd), "24h volume reported by those near-empty pools", true],
      [`${leaders.unquotable}/${leaders.tokens}`, "volume-leader tokens with no pool passing a basic depth check" + (leaders.unmeasured ? ` (${leaders.unmeasured} unreadable, left out)` : ""), true],
      [`${leaders.unquotableListed}/${leaders.unquotable}`, "of those listed with a CoinGecko aggregate price", false],
      [`${p.tokensWithGhost}/${p.tokens}`, "quotable tokens with a ghost price (5%+ off, 0 trades)", false],
    ]
      .map(([b, s, alert]) => `<div class="tile${alert ? " alert" : ""}"><b>${esc(b)}</b><span>${esc(s)}</span></div>`)
      .join("") +
    `<p class="embedfoot">Ghost Price Census · data by CoinGecko API · ${esc(meta.startedAt.slice(0, 10))} · <a href="./census.html" target="_blank" rel="noopener">full census</a></p>`;

  if (embed) return;

  renderDumbbell();

  const implausibleNote = v.implausible?.length
    ? ` Separately, ${v.implausible.length} ${v.implausible.length === 1 ? "pool reports" : "pools report"} an average trade above $1M and ${v.implausible.length === 1 ? "is" : "are"} excluded as references: ${v.implausible.map((x) => `${x.name} (${hasNonAscii(x.name) ? "lookalike non-Latin letters, " : ""}rank #${x.rank}, ${usd(x.volume)} from ${x.trades} trades)`).join(", ")}.`
    : "";
  $("volumeNote").textContent = `Pools ranked by reported 24h USD volume (sort=h24_volume_usd_desc). ${v.thinPools} of the top ${v.pools} report under $1,000 of reserve; ${v.orderBookPools} order-book markets are excluded. SOL in vault is read straight from Solana mainnet at finalized commitment.${implausibleNote}`;

  const lookalikeTag = (r) => {
    const flag = detectLookalike(r.base, [poolSymbol(r.name, "base")], [r.name]);
    if (flag.nonAscii) return `<span class="tag-inline" title="Contains non-Latin lookalike characters">lookalike</span>`;
    if (flag.impersonates) {
      return `<span class="tag-inline" title="Mint ${esc(short(r.base))} is not canonical ${esc(flag.impersonates.expectedSymbol)} (${esc(short(flag.impersonates.expectedMint))})">lookalike</span>`;
    }
    return "";
  };

  const thin = (v.worst || []).slice(0, 12);
  $("thinTable").innerHTML =
    `<thead><tr><th>Rank</th><th>Pool</th><th class="num">24h volume</th><th class="num">Reserve</th><th class="num">Trades</th><th class="num">SOL in vault (on chain)</th><th class="num">Newest tx</th><th>Program</th><th class="num">Links</th></tr></thead><tbody>` +
    thin
      .map((r) => {
        const pairLinks = `${link(gtPool(r.address), "Pool")}${link(explorer(r.address), "Explorer")}`;
        const newest = r.account?.txRate ? ago(r.account.txRate.newest) : "n/a";
        return (
          `<tr>` +
          `<td class="k-hide">#${r.rank}</td>` +
          `<td class="k-main"><span class="strong">${esc(r.name)}</span>${lookalikeTag(r)}</td>` +
          `<td class="num k-val">${esc(usd(r.volume))}</td>` +
          `<td class="num bad k-hide">${esc(usd(r.reserve))}</td>` +
          `<td class="num k-hide">${esc(r.trades?.toLocaleString("en-US") ?? "unknown")}</td>` +
          `<td class="num k-hide">${esc(sol(r.account?.solVault))}</td>` +
          `<td class="num k-hide">${esc(newest)}</td>` +
          `<td class="k-hide">${esc(program(r.account))}</td>` +
          `<td class="num k-hide k-end"><span class="cell-links">${pairLinks}</span></td>` +
          `<td class="m-meta">#${r.rank}, reserve <span class="bad">${esc(usd(r.reserve))}</span>, vault ${esc(sol(r.account?.solVault))}, ${esc(program(r.account))}<span class="m-links">${pairLinks}</span></td>` +
          `</tr>`
        );
      })
      .join("") +
    `</tbody>`;

  const ghosts = (p.worst || []).slice(0, 20);
  $("ghostTableNote").textContent = `The ${ghosts.length} largest ghost-price pools in this run, ranked by gap from the token's liquid pool. Every row recorded 0 trades in 24 hours.`;
  $("ghostTable").innerHTML =
    `<thead><tr><th>Token</th><th>Ghost pool</th><th>DEX</th><th class="num">Quoted</th><th class="num">Liquid price</th><th class="num">Off by</th><th class="num">24h trades</th><th>Program (on chain)</th><th class="num">Links</th></tr></thead><tbody>` +
    ghosts
      .map((g) => {
        const pairLinks = `${link(gtPool(g.address), "Pool")}${link(explorer(g.address), "Explorer")}`;
        return (
          `<tr>` +
          `<td class="k-hide">${esc(g.symbol)}</td>` +
          `<td class="k-main"><span class="strong">${esc(g.name)}</span></td>` +
          `<td class="k-hide">${esc(dexName(g.dex))}</td>` +
          `<td class="num k-hide">${esc(price(g.price))}</td>` +
          `<td class="num k-hide">${esc(price(g.reference))}</td>` +
          `<td class="num bad k-val">${esc(gapText(g.gap, g.price, g.reference))}</td>` +
          `<td class="num k-hide">${g.trades ?? "unknown"}</td>` +
          `<td class="k-hide">${esc(program(g.account))}</td>` +
          `<td class="num k-hide k-end"><span class="cell-links">${pairLinks}</span></td>` +
          `<td class="m-meta">${esc(dexName(g.dex))}, quoted ${esc(price(g.price))}, liquid ${esc(price(g.reference))}, ${g.trades ?? 0} trades<span class="m-links">${pairLinks}</span></td>` +
          `</tr>`
        );
      })
      .join("") +
    `</tbody>`;

  const ghostGapNote =
    a.ghostTokens && a.ghostTokensMaxGap != null
      ? `, and within ${a.ghostTokensMaxGap.toFixed(1)}% for all ${a.ghostTokens} listed tokens with ghost pools, so the ghosts did not move it`
      : "";
  $("tokenNote").textContent = `CoinGecko's aggregate USD price was within 1% of the liquid pool for ${a.within1} of the ${a.tokens} tokens it lists (median gap ${a.medianAbsGap?.toFixed(2) ?? "unknown"}%)${ghostGapNote}. Of the ${a.thinTokens} studied tokens behind near-empty pools, CoinGecko lists an aggregate price for ${a.thinTokensListed}.`;
  $("tokenTable").innerHTML =
    `<thead><tr><th>Token</th><th>Cohort</th><th class="num">Pools</th><th class="num">Ghosts</th><th>Liquid reference pool</th><th class="num">Liquid price</th><th class="num">CoinGecko aggregate</th><th class="num">Gap</th><th class="num">Raw</th></tr></thead><tbody>` +
    (data.tokens || [])
      .map((t) => {
        const rawLinks = [t.raw ? link("./census/objects/" + t.raw, "pools") : "", t.priceRaw ? link("./census/objects/" + t.priceRaw, "price") : ""]
          .filter(Boolean)
          .join("");
        const gapStr = t.aggregateGap != null ? t.aggregateGap.toFixed(2) + "%" : "n/a";
        const aggStr = t.aggregate != null ? price(t.aggregate) : "not listed";
        return (
          `<tr>` +
          `<td class="k-main">${link(gtToken(t.mint), t.symbol, "strong")}</td>` +
          `<td class="k-hide">${esc(t.cohort)}</td>` +
          `<td class="num k-hide">${t.pools}</td>` +
          `<td class="num k-val${t.ghosts.length ? " bad" : ""}">${t.ghosts.length ? `${t.ghosts.length} ghost${t.ghosts.length === 1 ? "" : "s"}` : "0"}</td>` +
          `<td class="k-hide">${esc(t.reference.name)}, ${esc(dexName(t.reference.dex))}</td>` +
          `<td class="num k-hide">${esc(price(t.reference.price))}</td>` +
          `<td class="num k-hide">${esc(aggStr)}</td>` +
          `<td class="num k-hide">${esc(gapStr)}</td>` +
          `<td class="num k-hide k-end"><span class="cell-links">${rawLinks}</span></td>` +
          `<td class="m-meta">${esc(t.cohort)}, ${t.pools} pools, liquid ${esc(price(t.reference.price))}, CoinGecko ${esc(aggStr)} (${esc(gapStr)})${rawLinks ? `<span class="m-links">${rawLinks}</span>` : ""}</td>` +
          `</tr>`
        );
      })
      .join("") +
    `</tbody>`;

  $("method").textContent = `Source: ${meta.provider}, plus CoinGecko /simple/token_price and Solana mainnet RPC. Run ${meta.run}, ${meta.startedAt} to ${meta.finishedAt}. Every response was stored byte for byte with a receipt; the numbers above are recomputed from those bytes by census/replay.py, and the test suite checks they match.`;
  if (data.history?.length > 1) {
    $("method").textContent += ` Published runs so far: ${data.history.length}; every one is replayed from its own receipts when the summary is rebuilt.`;
  }
  $("evidence").innerHTML = `<span>Evidence:</span>${link("./census/" + meta.receipts, "all " + meta.requests + " request receipts (URL, UTC time, HTTP status, SHA-256)")}${link("./census/latest.json", "summary JSON")}`;
}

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
  const { volume: v, price: p, meta, leaders, aggregate } = data;
  const w = p.worst[0];
  const t = v.worst.find((r) => r.account?.solVault != null) || v.worst[0];
  const post3 = w
    ? `3/ Ghost prices: ${p.tokensWithGhost} of ${p.tokens} quotable tokens have a pool quoting ${GHOST_GAP}%+ off the liquid pool with zero trades in 24h. Worst: ${w.symbol} on ${dexName(w.dex)}, ${gapText(w.gap, w.price, w.reference)} the liquid price.`
    : `3/ Ghost prices: ${p.tokensWithGhost} of ${p.tokens} quotable tokens have a pool quoting ${GHOST_GAP}%+ off the liquid pool with zero trades in 24h.`;
  const aggGap =
    aggregate.ghostTokensMaxGap != null
      ? ` Where ghosts exist, its aggregate stayed within ${aggregate.ghostTokensMaxGap.toFixed(1)}% of the liquid pool.`
      : "";
  return [
    `1/ ${v.thinPools} of the top ${v.pools} Solana pools by reported 24h volume hold under $1K. Together they report ${usd(v.thinUsd)} of "volume". Census of ${meta.startedAt.slice(0, 10)}, data by @coingecko_api.`,
    `2/ Example: ${t.name} reports ${usd(t.volume)} in 24h. Its own SOL vault on Solana held ${t.account?.solVault != null ? sol(t.account.solVault) : "unknown"} at slot ${(t.account?.vaultSlot ?? meta.slot)?.toLocaleString("en-US")}. Reported volume cannot be quoted at depth.`,
    post3,
    `4/ ${leaders.unquotable} of the ${leaders.tokens} tokens leading that ranking have no pool passing a basic depth check; CoinGecko prices ${leaders.unquotableListed} of them.${aggGap} Quote the aggregate. Receipts: ${pageUrl()} @superteam`,
  ].join("\n\n");
}

function card() {
  const { volume: v, price: p, aggregate: a, leaders, meta } = data;
  const c = document.createElement("canvas");
  c.width = 1200;
  c.height = 675;
  const x = c.getContext("2d");
  const font = (w, s) => `${w} ${s}px "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`;

  // Crisp light paper background
  x.fillStyle = "#FFFFFF";
  x.fillRect(0, 0, 1200, 675);

  // Top hairline bar
  x.fillStyle = "#111418";
  x.fillRect(0, 0, 1200, 6);

  // Kicker
  x.fillStyle = "#3D434B";
  x.font = font(600, 18);
  x.fillText(`GHOST PRICE CENSUS · SOLANA · ${fmtStamp(meta.startedAt).toUpperCase()}`, 64, 66);

  // Editorial headline (left column)
  x.fillStyle = "#111418";
  x.font = font(700, 56);
  x.fillText(`${v.thinPools} of Solana's top`, 64, 152);
  x.fillText(`${v.pools} pools are`, 64, 218);
  x.fillStyle = "#B4321F";
  x.fillText(`nearly empty.`, 64, 284);

  // Dek
  x.fillStyle = "#3D434B";
  x.font = font(400, 26);
  x.fillText(`Each holds under $1,000, yet they report`, 64, 342);
  x.fillStyle = "#111418";
  x.font = font(600, 26);
  x.fillText(`${usd(v.thinUsd)} of 24h volume.`, 64, 378);

  // 10x10 Waffle Chart (right column)
  const w = waffleCounts(v);
  const wx = 824;
  const wy = 92;
  const cell = 26;
  const gap = 5;
  for (let i = 0; i < 100; i++) {
    const cx = wx + (i % 10) * (cell + gap);
    const cy = wy + Math.floor(i / 10) * (cell + gap);
    if (i < w.cellsThin) {
      x.fillStyle = "#B4321F";
      x.fillRect(cx, cy, cell, cell);
    } else if (i < w.cellsThin + w.cellsDeep) {
      x.fillStyle = "#FFFFFF";
      x.fillRect(cx, cy, cell, cell);
      x.strokeStyle = "#111418";
      x.lineWidth = 1.5;
      x.strokeRect(cx + 0.75, cy + 0.75, cell - 1.5, cell - 1.5);
    } else {
      x.fillStyle = "#E3E5E8";
      x.fillRect(cx, cy, cell, cell);
    }
  }

  // Waffle legend
  x.font = font(500, 14);
  x.fillStyle = "#3D434B";
  x.fillText(`${w.thin} under $1K · ${w.deep} deep · ${w.book} order book`, wx, wy + 10 * (cell + gap) + 22);

  // Hairline rule above 3 bottom stats
  x.fillStyle = "#111418";
  x.fillRect(64, 444, 1072, 1.5);

  const worst = p.worst?.[0];
  const worstStr = worst ? gapText(worst.gap, worst.price, worst.reference) : "0%";
  const maxDrift = a.ghostTokensMaxGap != null ? `${a.ghostTokensMaxGap.toFixed(1)}%` : "n/a";
  const stats = [
    [`${p.ghostPools} ghost pools`, `Up to ${worstStr} off tradable price, 0 trades`, true],
    [`${leaders.unquotable} of ${leaders.tokens} leaders`, `No pool passes depth check (${leaders.unquotableListed} listed)`, true],
    [`Within ${maxDrift}`, `CoinGecko aggregate on ghost tokens`, false],
  ];

  stats.forEach(([big, sub, isAlert], i) => {
    const left = 64 + i * 368;
    if (i > 0) {
      x.fillStyle = "#E3E5E8";
      x.fillRect(left - 24, 464, 1, 110);
    }
    x.fillStyle = isAlert ? "#B4321F" : "#111418";
    x.font = font(700, 38);
    x.fillText(big, left, 514);
    x.fillStyle = "#3D434B";
    x.font = font(400, 18);
    x.fillText(sub, left, 550);
  });

  // Bottom hairline & footer
  x.fillStyle = "#E3E5E8";
  x.fillRect(64, 598, 1072, 1);
  x.fillStyle = "#3D434B";
  x.font = font(500, 16);
  x.fillText(
    `Data by CoinGecko API · GeckoTerminal · Solana slot ${meta.slot?.toLocaleString("en-US") ?? "unknown"} · ${meta.requests} requests, ${meta.failed} failed`,
    64,
    636,
  );

  c.toBlob((blob) => {
    if (!blob) return;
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
  $("gapMore")?.addEventListener("click", () => {
    gapShown = gapShown === 10 ? (data.price?.worst?.length || 10) : 10;
    renderDumbbell();
  });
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
if (typeof module !== "undefined") {
  module.exports = { classify, detectLookalike, formatAggregateLine, plainDecimal, usd, price, sol, dexName, waffleCounts, dumbbellScale, ghostMultiple };
}
