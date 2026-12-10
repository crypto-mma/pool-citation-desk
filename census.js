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
const dexName = (slug) => DEX_NAMES[slug] || slug || "unknown";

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

  $("volumeNote").textContent = `Pools ranked by reported 24h USD volume (sort=h24_volume_usd_desc). ${v.thinPools} of the top ${v.pools} report under $1,000 of reserve; ${v.orderBookPools} order-book markets, which hold no pooled reserve by design, are excluded from that count. In a nearly empty pool each swap moves the price wildly, so USD volume computed from those prices can balloon: repeated swaps of the same few tokens can add up to millions in “volume” with almost nothing at stake. We read each SOL-paired pool's own vault on Solana mainnet to confirm it is really empty. A pool that was deep earlier and drained during the day fits the same data; either way its 24h volume can't be quoted as money at depth. This measures the reported figures, not who traded.${v.implausible?.length ? ` Separately, ${v.implausible.length} pool(s) report an average trade above $1M and are excluded as references: ${v.implausible.map((x) => `${x.name} (${/[^\x00-\x7F]/.test(x.name) ? "lookalike non-Latin letters, " : ""}rank #${x.rank}, ${usd(x.volume)} from ${x.trades} trades)`).join(", ")}.` : ""}`;
  const thin = v.worst.slice(0, 10);
  $("volumeChart").innerHTML = bars(thin, {
    label: (r) => `${r.name}`.slice(0, 22),
    value: (r) => r.volume || 0,
    color: () => "var(--ghost)",
    note: (r) => `${usd(r.volume)} on ${usd(r.reserve)}`,
  });
  $("thinTable").innerHTML =
    `<thead><tr><th>Rank</th><th>Pool</th><th class="num">24h volume</th><th class="num">Reported reserve</th><th class="num">Trades</th><th class="num">SOL in vault (on chain)</th><th class="num">Newest tx before capture</th><th>Program</th><th>Links</th></tr></thead><tbody>` +
    thin
      .map(
        (r) => `<tr><td>#${r.rank}</td><td>${esc(r.name)}</td><td class="num">${usd(r.volume)}</td><td class="num bad">${usd(r.reserve)}</td><td class="num">${r.trades?.toLocaleString("en-US") ?? "unknown"}</td><td class="num">${sol(r.account?.solVault)}</td><td class="num">${r.account?.txRate ? ago(r.account.txRate.newest) : "–"}</td><td>${esc(program(r.account))}</td><td>${link(gtPool(r.address), "Pool")} · ${link(explorer(r.address), "Explorer")}</td></tr>`,
      )
      .join("") +
    "</tbody>";

  const co = p.cohorts || {};
  const coText = Object.entries(co).map(([k, c]) => `${k}: ${c.tokensWithGhost} of ${c.tokens} tokens, ${c.ghostPools} pools`).join("; ");
  $("priceNote").textContent = `For ${p.tokens} tokens, every pool on the first page was compared with the token's liquid pool (its eligible pool with the largest reserve). ${p.ghostPools} pools quoted a price at least ${GHOST_GAP}% away and recorded zero trades in 24 hours. By cohort: ${coText}. Anything that reads “a pool price” without checking activity can pick these up.`;
  $("gapChart").innerHTML = bars(p.histogram, {
    label: (r) => `${r.label} away`,
    value: (r) => r.count,
    color: (r) => (r.label.startsWith("5") ? "var(--muted-bar)" : "var(--ghost)"),
    note: (r) => `${r.count} pools`,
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

  $("tokenNote").textContent = `CoinGecko's aggregate USD price was within 1% of the liquid pool for ${a.within1} of the ${a.tokens} tokens it lists (median gap ${a.medianAbsGap?.toFixed(2) ?? "unknown"}%), and within ${a.ghostTokensMaxGap?.toFixed(1)}% for all ${a.ghostTokens} listed tokens that have ghost pools, so the ghosts did not move it. Of the ${a.thinTokens} studied tokens behind near-empty pools, CoinGecko lists an aggregate price for ${a.thinTokensListed}. Quote the aggregate, or a pool that passes the activity and depth check.`;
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
  return [
    `1/ ${v.thinPools} of the top ${v.pools} Solana pools by reported 24h volume hold under $1K. Together they report ${usd(v.thinUsd)} of "volume". Census of ${meta.startedAt.slice(0, 10)}, data by @coingecko_api.`,
    `2/ Example: ${t.name} reports ${usd(t.volume)} in 24h. Its own SOL vault on Solana held ${t.account?.solVault != null ? sol(t.account.solVault) : "unknown"} at slot ${(t.account?.vaultSlot ?? meta.slot)?.toLocaleString("en-US")}. Huge volume, nothing at stake.`,
    `3/ Ghost prices: ${p.tokensWithGhost} of ${p.tokens} quotable tokens have a pool quoting ${GHOST_GAP}%+ off the liquid pool with zero trades in 24h. Worst: ${w.symbol} on ${dexName(w.dex)}, ${gapText(w.gap, w.price, w.reference)} the liquid price.`,
    `4/ ${data.leaders.unquotable} of the ${data.leaders.tokens} tokens leading that ranking have no pool passing a basic depth check; CoinGecko prices ${data.leaders.unquotableListed} of them. Where ghosts exist, its aggregate stayed within ${data.aggregate.ghostTokensMaxGap?.toFixed(1)}% of the liquid pool. Quote the aggregate. Receipts: ${pageUrl()} @superteam`,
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
    [`${data.leaders.unquotable}/${data.leaders.tokens}`, "volume leaders: no quotable pool"],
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
    x.font = font(500, 22);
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
    pools.push({ address: at.address, name: at.name || short(at.address), dex: relId(row, "dex") || row?.relationships?.dex?.data?.id, price: p, count, volume, reserve, eligible });
  }
  // Same as census/analyze.py: a reported average trade above $1M is implausible.
  const eligible = pools.filter((p) => p.eligible === true && !(p.count && p.volume / p.count > 1e6));
  if (!eligible.length) return { pools, ref: null, ghosts: [] };
  const ref = eligible.reduce((m, p) => ((p.reserve || 0) > (m.reserve || 0) || ((p.reserve || 0) === (m.reserve || 0) && (p.volume || 0) > (m.volume || 0)) ? p : m));
  const ghosts = pools
    .filter((p) => p !== ref)
    .map((p) => ({ ...p, gap: (p.price / ref.price - 1) * 100 }))
    .filter((p) => Math.abs(p.gap) >= GHOST_GAP && (p.count === 0 || p.eligible === false))
    .sort((a, b) => Math.abs(b.gap) - Math.abs(a.gap));
  return { pools, ref, ghosts };
}

async function live(event) {
  event.preventDefault();
  const mint = $("mint").value.trim();
  const out = $("liveOut");
  if (!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(mint)) {
    out.innerHTML = `<p class="verdict">That doesn't look like a Solana mint address.</p>`;
    return;
  }
  out.textContent = "Reading pools and CoinGecko's aggregate price…";
  const started = new Date().toISOString().slice(0, 19) + "Z";
  try {
    const [pr, cg] = await Promise.all([
      fetch(`${GT}/tokens/${mint}/pools?page=1`, { headers: { Accept: "application/json" } }),
      fetch(`${CG_PRICE}?contract_addresses=${mint}&vs_currencies=usd&include_last_updated_at=true`).catch(() => null),
    ]);
    if (pr.status === 429) throw new Error("The public API is rate limited right now. Try again in a minute.");
    if (pr.status === 404) throw new Error("No pools found for this mint.");
    if (!pr.ok) throw new Error(`Pool lookup returned HTTP ${pr.status}.`);
    const rows = (await pr.json()).data || [];
    let agg = null;
    if (cg && cg.ok) agg = num((await cg.json())?.[mint]?.usd);
    const r = classify(mint, rows);
    if (!r.ref) {
      out.innerHTML = `<p class="verdict bad">None of the ${r.pools.length} priced pools passes the activity and depth check. No pool price here is safe to quote.</p>`;
      return;
    }
    const aggLine = agg ? ` CoinGecko aggregate: ${price(agg)} (${((agg / r.ref.price - 1) * 100).toFixed(2)}% from the liquid pool).` : " CoinGecko lists no aggregate price for this mint.";
    const list = r.ghosts
      .slice(0, 8)
      .map((g) => `<li>${esc(g.name)} on ${esc(dexName(g.dex))}: ${price(g.price)}, ${gapText(g.gap, g.price, r.ref.price)} off, ${g.count ?? "unknown"} trades · ${link(gtPool(g.address), "Pool")} · ${link(explorer(g.address), "Explorer")}</li>`)
      .join("");
    out.innerHTML = `<p class="verdict${r.ghosts.length ? " bad" : ""}"><b>${r.ghosts.length} ghost price${r.ghosts.length === 1 ? "" : "s"}</b> among ${r.pools.length} priced pools. Liquid reference: ${esc(r.ref.name)} on ${esc(dexName(r.ref.dex))} at ${price(r.ref.price)} (${usd(r.ref.reserve)} reserve, ${r.ref.count} trades).${aggLine}</p>${list ? `<ul>${list}</ul>` : ""}<p class="sub">Read live at ${started} from GeckoTerminal and CoinGecko. Not recorded.</p>`;
  } catch (err) {
    out.innerHTML = `<p class="verdict">${esc(err.message || "The live read failed.")} The recorded census above is unaffected.</p>`;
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
}

if (browser) boot();
if (typeof module !== "undefined") module.exports = { classify, plainDecimal, usd, price, sol, dexName };
