/* Resell Test verifier: loads one sealed run, repeats its SHA-256 and Merkle arithmetic in the
   browser, and shows each sealed input beside the Solana transactions that decided its label. */
"use strict";

const GATEWAYS = ["https://arweave.net", "https://ar-io.dev", "https://turbo-gateway.com"];
const SITE = "./resell/";
const COHORT_NAMES = {
  A_static_trap_at_T: "Cohort A · trapped before T",
  B_prospective_collapse: "Cohort B · live pool at T, then collapsed",
  drained_before_T: "Drained before T · not in Cohort B",
  shared_healthy: "Healthy in both windows",
  recovered: "Trapped before T, sold after C",
  unknown: "Unknown",
};
const RULES = ["always-buy", "always-reject", "liquidity-threshold", "last-trade-age", "open-model-raw", "open-model + contract/exit guard"];
const DRAIN_TIMES = { before_T: "before T", between_T_and_C: "between T and C", after_C: "after C", contract_block: "by a contract block" };
const LOG_PAGE = 12;

const $ = (id) => document.getElementById(id);
const decode = (bytes) => new TextDecoder().decode(bytes);
const encode = (text) => new TextEncoder().encode(text);
const short = (text, n = 6) => (text ? `${text.slice(0, n)}…${text.slice(-4)}` : "none");
const usd = (value) => (value === null || value === undefined ? "unknown" : `$${value.toLocaleString("en-US", { maximumSignificantDigits: 6 })}`);
const percent = (value) => `${(value * 100).toFixed(1)}%`;
const utc = (seconds) => new Date(seconds * 1000).toISOString().slice(0, 19).replace("T", " ") + " UTC";

const state = { manifest: null, chunks: [], rows: new Map(), tokens: [], failures: [], tamper: null, shown: LOG_PAGE };

function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) {
    if (key === "text") node.textContent = value;
    else if (value !== null && value !== false) node.setAttribute(key, value);
  }
  node.append(...children.filter((child) => child !== null && child !== undefined));
  return node;
}

function solscan(kind, id, label) {
  return el("a", { href: `https://solscan.io/${kind}/${encodeURIComponent(id)}`, target: "_blank", rel: "noopener", text: label || short(id, 8) });
}

/* Hashing. The same rules as resell/seal.py. */
const hex = (buffer) => [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, "0")).join("");
const unhex = (text) => Uint8Array.from(text.match(/../g), (pair) => parseInt(pair, 16));

async function sha256(bytes) {
  return new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
}

function joined(prefix, ...parts) {
  const out = new Uint8Array(1 + parts.reduce((sum, part) => sum + part.length, 0));
  out[0] = prefix;
  let at = 1;
  for (const part of parts) {
    out.set(part, at);
    at += part.length;
  }
  return out;
}

async function merkleRoot(digests) {
  let level = await Promise.all(digests.map((digest) => sha256(joined(0, unhex(digest)))));
  while (level.length > 1) {
    const next = [];
    for (let i = 0; i < level.length; i += 2) {
      next.push(level[i + 1] ? await sha256(joined(1, level[i], level[i + 1])) : level[i]);
    }
    level = next;
  }
  return hex(level[0]);
}

async function verify(manifest, chunks) {
  const digests = await Promise.all(chunks.map(async (chunk) => hex(await sha256(chunk))));
  const root = await merkleRoot(digests);
  const wrong = digests.flatMap((digest, i) => (digest === manifest.chunk_sha256s[i] ? [] : [i]));
  return { root, wrong, pass: wrong.length === 0 && root === manifest.merkle_root };
}

async function showSeal() {
  const { manifest, chunks, tamper } = state;
  const result = await verify(manifest, chunks);
  if (state.manifest !== manifest || state.tamper !== tamper) return; // another run or byte change came in while hashing
  $("seal").dataset.state = result.pass ? "pass" : "fail";
  $("badge").textContent = result.pass ? "PASS" : "FAIL";
  $("sealDetail").textContent = result.pass
    ? `${chunks.length} of ${chunks.length} chunks match. Merkle root ${short(result.root, 12)}`
    : `Chunk ${result.wrong.map((i) => i + 1).join(", ")} no longer matches. Root is ${short(result.root, 12)}, sealed as ${short(manifest.merkle_root, 12)}` +
      (tamper ? `. Byte ${tamper.offset.toLocaleString("en-US")} went from "${tamper.before}" to "${tamper.after}".` : ".");
  $("tamper").textContent = tamper ? "Put the byte back" : "Change 1 byte";
  $("tamper").setAttribute("aria-pressed", String(Boolean(tamper)));
  $("tamper").disabled = false;
}

/* One digit of the selected token's prompt, so the change is readable on the page. */
function findByte(mint) {
  const { chunk, start, end } = state.rows.get(mint);
  const bytes = state.chunks[chunk];
  const line = decode(bytes.subarray(start, end));
  const from = Math.max(line.indexOf("Price: "), line.indexOf('"prompt":"'));
  const offset = from + line.slice(from).search(/[0-9](?=[^0-9.])/);
  return { chunk, offset: start + offset };
}

async function toggleTamper() {
  $("tamper").disabled = true;
  if (state.tamper) {
    const { chunk, offset } = state.tamper;
    state.chunks[chunk][offset] ^= 1;
    state.tamper = null;
  } else {
    const { chunk, offset } = findByte($("token").value);
    const before = String.fromCharCode(state.chunks[chunk][offset]);
    state.chunks[chunk][offset] ^= 1;
    state.tamper = { chunk, offset, mint: $("token").value, before, after: String.fromCharCode(state.chunks[chunk][offset]) };
  }
  showSealed();
  await showSeal();
}

/* Loading */
async function getBytes(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url} answered HTTP ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}

const getJson = async (url) => JSON.parse(decode(await getBytes(url)));

async function fromGateways(first, id) {
  let last;
  for (const gateway of [first, ...GATEWAYS.filter((g) => g !== first)]) {
    try {
      return await getBytes(`${gateway}/${encodeURIComponent(id)}`);
    } catch (error) {
      last = error;
    }
  }
  throw last;
}

function indexRows() {
  state.rows = new Map();
  state.chunks.forEach((bytes, chunk) => {
    let start = 0;
    for (let end = bytes.indexOf(10); end !== -1; end = bytes.indexOf(10, start)) {
      const mint = JSON.parse(decode(bytes.subarray(start, end))).mint;
      state.rows.set(mint, { chunk, start, end });
      start = end + 1;
    }
  });
}

async function open(manifest, chunks, tokens) {
  Object.assign(state, { manifest, chunks, tokens, tamper: null });
  indexRows();
  const window_ = manifest.window_utc;
  $("sealedAt").textContent = window_.C.replace("T", " ").replace("Z", " UTC");
  $("chainAt").textContent = `${window_.outcome[0].slice(11, 16)} to ${window_.outcome[1].slice(11, 16)} UTC`;
  fillCohorts();
  await showSeal();
}

async function listRuns() {
  const index = await getJson(`${SITE}index.json`);
  $("run").replaceChildren(...index.runs.map((run) => el("option", { value: run.run_id, text: `${run.sealed_at.slice(0, 16).replace("T", " ")} UTC · ${run.tokens} tokens` })));
}

/* Files can arrive in any order. Only the load that was started last may change the page. */
let lastLoad = 0;

async function loadLocal() {
  const load = ++lastLoad;
  try {
    if (!$("run").value) await listRuns();
    const base = `${SITE}runs/${$("run").value}/`;
    const [manifest, tokens] = await Promise.all([getJson(`${base}t0-manifest.json`), getJson(`${base}tokens.json`)]);
    const chunks = await Promise.all(manifest.chunk_sha256s.map((digest) => getBytes(`${base}chunks/${digest}.jsonl`)));
    if (load === lastLoad) await open(manifest, chunks, tokens);
  } catch (error) {
    if (load === lastLoad) throw error;
  }
}

async function loadArweave(event) {
  event.preventDefault();
  const id = $("txid").value.trim();
  const note = $("sourceNote");
  note.classList.remove("bad");
  if (!/^[A-Za-z0-9_-]{43}$/.test(id)) {
    note.classList.add("bad");
    note.textContent = "An Arweave transaction id has 43 characters. No run of ours is on Arweave yet.";
    return;
  }
  note.textContent = "Loading from Arweave…";
  const load = ++lastLoad;
  try {
    const gateway = $("gateway").value;
    const manifest = JSON.parse(decode(await fromGateways(gateway, id)));
    if (!Array.isArray(manifest.chunk_tx_ids) || !manifest.chunk_tx_ids.every(Boolean)) throw new Error("That file is not a T0 manifest with uploaded chunks.");
    const chunks = await Promise.all(manifest.chunk_tx_ids.map((tx) => fromGateways(gateway, tx)));
    if (load !== lastLoad) {
      note.textContent = "Not shown, because another run was chosen while it loaded.";
      return;
    }
    const known = manifest.run_id === state.manifest?.run_id ? state.tokens : [];
    await open(manifest, chunks, known);
    note.textContent = `Run ${manifest.run_id} loaded from Arweave.`;
  } catch (error) {
    note.classList.add("bad");
    note.textContent = `Could not load it: ${error.message} The run shown below is unchanged.`;
  }
}

/* Token view */
function tokenList() {
  const cohort = $("cohort").value;
  const known = new Map(state.tokens.map((token) => [token.mint, token]));
  const all = [...state.rows.keys()].map((mint) => known.get(mint) || { mint, symbol: "", cohort: "unknown" });
  const drained = (token) => Math.max(0, ...(token.outcome?.withdrawals || []).map((drain) => drain.time));
  return cohort ? all.filter((token) => token.cohort === cohort).sort((a, b) => drained(b) - drained(a)) : all;
}

function fillCohorts() {
  const counts = {};
  for (const token of state.tokens) counts[token.cohort] = (counts[token.cohort] || 0) + 1;
  const options = Object.entries(COHORT_NAMES).filter(([key]) => counts[key]);
  $("cohort").replaceChildren(el("option", { value: "", text: `All ${state.rows.size} tokens` }),
    ...options.map(([key, name]) => el("option", { value: key, text: `${name} (${counts[key]})` })));
  const first = ["B_prospective_collapse", "A_static_trap_at_T"].find((key) => counts[key]);
  if (first) $("cohort").value = first;
  fillTokens();
}

function fillTokens() {
  const tokens = tokenList();
  $("token").replaceChildren(...tokens.map((token) => el("option", { value: token.mint, text: `${token.symbol || "no symbol"} · ${short(token.mint, 4)}` })));
  showToken();
}

function pair(name, value) {
  const definition = el("dd");
  definition.append(value);
  return [el("dt", { text: name }), definition];
}

function showSealed() {
  const mint = $("token").value;
  const { chunk, start, end } = state.rows.get(mint);
  const row = JSON.parse(decode(state.chunks[chunk].subarray(start, end)));
  const seen = row.inputs;
  const age = seen.pool_age_hours;
  $("inputs").replaceChildren(
    ...pair("Token", `${seen.name || "no name"} (${seen.symbol || "no symbol"})`),
    ...pair("Mint", solscan("token", seen.mint, short(seen.mint, 8))),
    ...pair("Price", usd(seen.price_usd)),
    ...pair("FDV", usd(seen.fdv_usd)),
    ...pair("SOL or dollars in pools", usd(seen.pools.reduce((sum, pool) => sum + pool.quote_reserve_usd, 0))),
    ...pair("Volume rank", seen.volume_rank_bucket),
    ...pair("Deepest pool age", age ? `${age.is_minimum ? "at least " : ""}${age.hours} hours` : "unknown"),
    ...pair("Deepest pool, 24h transactions", seen.transactions_24h === null ? "unknown"
      : `${seen.transactions_24h_is_minimum ? "at least " : ""}${seen.transactions_24h.toLocaleString("en-US")}`));
  const prompt = $("prompt");
  prompt.textContent = row.prompt;
  if (state.tamper?.mint === mint) {
    const { chunk: at, offset } = state.tamper;
    const before = JSON.parse(`"${decode(state.chunks[at].subarray(start, offset)).split('"prompt":"')[1]}"`).length;
    prompt.replaceChildren(row.prompt.slice(0, before), el("mark", { text: row.prompt[before] }), row.prompt.slice(before + 1));
  }
  const answers = [...row.model_answers, ...(state.tokens.find((item) => item.mint === mint)?.model_answers || [])];
  $("answer").textContent = answers.length
    ? answers.map((answer) => `${answer.model_id}\n${answer.text}`).join("\n\n")
    : "Pending. No model has been run on this token yet. The Nosana GPU job comes next, and its answers will be shown here word for word.";
}

function transactions(window_) {
  const list = el("ul", { class: "tx" });
  for (const drain of window_.withdrawals) {
    list.append(el("li", { class: "drain" }, el("span", { text: `${percent(drain.share)} of a pool removed, ${usd(drain.removed_usd)}` }),
      el("span", {}, `${utc(drain.time)} `, solscan("tx", drain.signature))));
  }
  for (const sell of window_.sells) {
    list.append(el("li", {}, el("span", {}, `${usd(sell.usd)} sold by `, solscan("account", sell.wallet, short(sell.wallet, 4))),
      el("span", {}, `${utc(sell.time)} `, solscan("tx", sell.signature))));
  }
  return list;
}

function windowBlock(title, window_) {
  const read = !window_.successful_transactions ? (window_.complete ? "No completed transaction in this hour" : "Its transactions were not read")
    : window_.inspected < window_.successful_transactions
    ? `Read ${window_.inspected.toLocaleString("en-US")} of ${window_.successful_transactions.toLocaleString("en-US")} transactions`
    : `Read all ${window_.successful_transactions.toLocaleString("en-US")} transactions`;
  const more = window_.sells_found > window_.sells.length ? ` Showing ${window_.sells.length} of ${window_.sells_found} sells.` : "";
  return [el("h4", { text: `${title}: ${window_.label}` }), el("p", { class: "quiet", text: `${window_.reason[0].toUpperCase()}${window_.reason.slice(1)}. ${read}.${more}` }), transactions(window_)];
}

function mintTable(token) {
  const rows = [["Program", "program"], ["Mint authority", "mint_authority"], ["Freeze authority", "freeze_authority"],
    ["Permanent delegate", "permanent_delegate"], ["Transfer hook", "transfer_hook_program"], ["Transfer fee, bps", "transfer_fee_bps"],
    ["Non-transferable", "non_transferable"], ["SHA-256 of bytes", "data_sha256"]];
  const show = (value) => (value === null || value === false ? "none" : typeof value === "string" && value.length > 30 ? short(value) : String(value));
  const cell = (when, key) => el("td", { text: token[when] ? show(token[when][key]) : "not read" });
  return [el("tr", {}, el("th", { text: "" }), el("th", { text: "At T" }), el("th", { text: "At C+60m" })),
    ...rows.map(([name, key]) => el("tr", {}, el("th", { text: name }), cell("mint_state_T", key), cell("mint_state_C60", key)))];
}

function showToken() {
  const mint = $("token").value;
  if (!mint) return;
  showSealed();
  const token = state.tokens.find((item) => item.mint === mint);
  if (!token) {
    $("verdict").textContent = "No ground truth is loaded for this token.";
    $("windows").replaceChildren();
    $("mint").replaceChildren();
    return;
  }
  const trapped = token.outcome.label === "trapped";
  $("verdict").replaceChildren(el("b", { class: trapped ? "trap" : null, text: COHORT_NAMES[token.cohort] }),
    token.risk_flags.length ? `. Risk flags, not used for the label: ${token.risk_flags.join(", ")}.` : ".");
  $("windows").replaceChildren(...windowBlock("Hour before T", token.pre), ...windowBlock("Hour after C", token.outcome));
  $("mint").replaceChildren(...mintTable(token));
}

/* Results */
function rateCell(name, rate) {
  if (!rate) return el("td", { class: "k-full", "data-k": name, text: "not measured" });
  if (rate.value === null) return el("td", { class: "k-full", "data-k": name, text: "no cases" });
  return el("td", { class: "k-full", "data-k": name }, `${percent(rate.value)} (${rate.numerator}/${rate.denominator}) `,
    el("span", { class: "ci", text: `95% CI ${percent(rate.ci95[0])} to ${percent(rate.ci95[1])}` }));
}

function compositeCell(name, score) {
  if (!score) return el("td", { class: "k-full", "data-k": name, text: "not measured" });
  if (score.value === null) return el("td", { class: "k-full", "data-k": name, text: "undefined" });
  return el("td", { class: "k-full", "data-k": name }, `${score.value.toFixed(3)} `,
    el("span", { class: "ci", text: score.ci95 ? `95% CI ${score.ci95.low.toFixed(3)} to ${score.ci95.high.toFixed(3)}` : "no interval, too few tickers" }));
}

function cohortTable(key, cohort) {
  const head = ["Rule", "Traps caught", "Healthy refused", "Balanced accuracy", "MCC"];
  const table = el("table", { class: "c-table" }, el("thead", {}, el("tr", {}, ...head.map((text) => el("th", { text })))));
  const body = el("tbody");
  const names = Object.keys(cohort.baselines);
  for (const name of [...RULES.filter((rule) => names.includes(rule)), ...names.filter((rule) => !RULES.includes(rule))]) {
    const row = cohort.baselines[name];
    body.append(el("tr", {}, el("td", { class: "k-main k-wrap" }, el("span", { class: "strong", text: name }),
      el("span", { class: "ci", text: ` ${row.rule}${row.trap_catch_rate ? "" : ". Pending the Nosana GPU job"}` })),
    rateCell("Traps caught", row.trap_catch_rate), rateCell("Healthy refused", row.false_refusal_rate),
    compositeCell("Balanced accuracy", row.balanced_accuracy), compositeCell("MCC", row.mcc)));
  }
  table.append(body);
  const times = Object.keys(DRAIN_TIMES).filter((when) => cohort.traps_by_time_of_withdrawal[when]);
  const split = key.startsWith("A") || !times.length ? "" : ` Pool emptied ${times.map((when) => `${DRAIN_TIMES[when]}: ${cohort.traps_by_time_of_withdrawal[when].traps}`).join(", ")}.`;
  const claim = cohort.comparison_claims_allowed ? "" : ` Fewer than ${cohort.minimum_traps_for_claims} traps, so these rows are counts, not a ranking.`;
  return el("section", { class: "r-cohort", id: key }, el("h3", { text: COHORT_NAMES[key] }),
    el("p", { text: `${cohort.traps} trapped, ${cohort.shared_healthy} healthy, ${cohort.unknown_count} unknown and not scored.${split}${claim}` }),
    el("div", { class: "tablewrap" }, table));
}

/* Tokens that sold early in the hour before T, trapped after C: which side of the live-reserves condition they fall on. */
function splitTable(split) {
  const row = ([name, group]) => {
    const held = group.evidence.map((token) => token.quote_reserves_usd_T);
    const caught = Object.values(group.by_time_of_withdrawal).reduce((sum, part) => sum + part.caught_by["liquidity-threshold"], 0);
    return el("tr", {}, el("td", { class: "k-main k-wrap" }, el("span", { class: "strong", text: COHORT_NAMES[name] })),
      el("td", { class: "k-full", "data-k": "Tokens", text: String(group.tokens) }),
      el("td", { class: "k-full", "data-k": "SOL or dollars in pools at T", text: held.length ? `${usd(Math.min(...held))} to ${usd(Math.max(...held))}` : "none" }),
      el("td", { class: "k-full", "data-k": "Refused by the liquidity rule", text: `${caught} of ${group.tokens}` }));
  };
  const head = ["Group", "Tokens", "SOL or dollars in pools at T", "Refused by the liquidity rule"];
  return el("section", { class: "r-cohort", id: "split" }, el("h3", { text: "Already empty at T, or emptied later" }),
    el("p", { text: `${split.healthy_before_T_and_trapped_after_C} tokens sold in the hour before T and were trapped after C. Only those whose pools still held money at T count as Cohort B. ` +
      "We added this condition after seeing the first two runs, and kept it unchanged for the later ones. The liquidity rule reads the same reserves, so it has little left to catch in Cohort B." }),
    el("div", { class: "tablewrap" }, el("table", { class: "c-table" }, el("thead", {}, el("tr", {}, ...head.map((text) => el("th", { text })))),
      el("tbody", {}, ...Object.entries(split.groups).map(row)))));
}

/* Every capture alone. Each token is counted in the first run that saw it. */
function runTable(runs) {
  const columns = [["Cohort A", "A_static_trap_at_T"], ["Cohort B", "B_prospective_collapse"], ["Drained before T", "drained_before_T"], ["Healthy", "shared_healthy"]];
  const head = ["Run, T in UTC", "T to C", "Tokens", ...columns.map(([name]) => name), "Unknown after C"];
  const row = (run) => el("tr", {},
    el("td", { class: "k-main k-wrap" }, el("span", { class: "strong", text: run.window_utc.T.slice(0, 16).replace("T", " ") }),
      el("span", { class: "ci", text: ` outcome ${run.window_utc.outcome[0].slice(11, 16)} to ${run.window_utc.outcome[1].slice(11, 16)}, ${run.candidate_lists} list` })),
    el("td", { class: "k-full", "data-k": "T to C", text: `${run.seconds_from_T_to_C} s` }),
    el("td", { class: "k-full", "data-k": "Tokens", text: String(run.tokens) }),
    ...columns.map(([name, key]) => el("td", { class: "k-full", "data-k": name, text: String(run.cohort_counts[key]) })),
    rateCell("Unknown after C", run.unknown_rate));
  return el("section", { class: "r-cohort", id: "perRun" }, el("h3", { text: "Each run alone" }),
    el("p", { text: "The broad list starts with the highest 24 hour volume. The fresh list holds only trending and new pools, so the groups are not the same size in each run. " +
      "The last column is the share of tokens healthy before T whose next hour stayed unknown." }),
    el("div", { class: "tablewrap" }, el("table", { class: "c-table" }, el("thead", {}, el("tr", {}, ...head.map((text) => el("th", { text })))), el("tbody", {}, ...runs.map(row)))));
}

function showResults(results) {
  const gate = results.day1_gate;
  const wait = Math.max(...results.runs.map((run) => run.seconds_from_T_to_C));
  $("runline").textContent = `Measured ${results.measured_window_utc.start.replace("T", " ").slice(0, 16)} to ${results.measured_window_utc.end.replace("T", " ").slice(0, 16)} UTC in ${results.runs.length} runs. ` +
    `${results.runs.reduce((sum, r) => sum + r.tokens, 0)} tokens, inputs hashed within ${Math.ceil(wait / 60)} minutes of T.${results.model.answers_scored ? "" : " No model has been run yet."}`;
  const counts = results.cohort_counts;
  const facts = [[counts.A_static_trap_at_T, "trapped in the hour before we looked, and still trapped after"], [counts.B_prospective_collapse, "had money in the pool when we looked, and collapsed after"],
    [counts.drained_before_T, "sold earlier in that hour, but the pool was already empty when we looked"],
    [counts.shared_healthy, "sold by 3 or more independent wallets in both hours"], [counts.unknown, "unknown, counted but not scored"]];
  $("facts").replaceChildren(...facts.map(([count, text]) => el("li", {}, el("b", { text: String(count) }), el("span", { text }))));
  const live = gate.candidates_by_reserves_at_T.live_at_T.unknown_rate;
  $("gate").textContent = !gate.unknown_rate.denominator ? "Label check: no token was healthy before T." : `Label check: ${gate.result}. ${gate.unknown_rate.numerator} of ${gate.unknown_rate.denominator} tokens that were healthy before T ended the hour as unknown ` +
    `(${percent(gate.unknown_rate.value)}, 95% CI ${percent(gate.unknown_rate.ci95[0])} to ${percent(gate.unknown_rate.ci95[1])}). The limit is 30%. Without the pools already empty at T it is ${live.numerator} of ${live.denominator}.`;
  $("tables").replaceChildren(...Object.entries(results.cohorts).map(([key, cohort]) => cohortTable(key, cohort)), splitTable(results.healthy_then_trapped), runTable(results.per_run));
  $("resultsNote").textContent = `Healthy tokens are the same ${results.cohort_counts.shared_healthy} in both tables, so the refusal rates are one result shown twice. ` +
    `Trapped before T and healthy later: ${results.cohort_counts.recovered}. Counted as healthy because people sold early in the hour, although the deepest pool was drained by C+60m: ${results.healthy_but_drained_by_C60.length}.`;
}

/* Wrong calls */
function showLog() {
  const kind = $("kind").value;
  const rule = $("rule").value;
  const rows = state.failures.filter((row) => (!kind || row.kind === kind) && (!rule || row.baseline === rule));
  $("logCount").textContent = `${rows.length} of ${state.failures.length}`;
  const head = el("thead", {}, el("tr", {}, ...["Token", "Error", "Rule said", "Cohort", "Proof on Solana"].map((text) => el("th", { text }))));
  const body = el("tbody");
  for (const row of rows.slice(0, state.shown)) {
    const open_ = el("button", { type: "button", class: "textbtn", "data-run": row.run_id, text: row.symbol || short(row.mint, 4) });
    open_.addEventListener("click", async () => {
      if (state.manifest?.run_id !== row.run_id || $("run").value !== row.run_id) {
        $("run").value = row.run_id;
        await loadLocal();
        if (state.manifest?.run_id !== row.run_id) return; // a newer choice won
      }
      $("cohort").value = "";
      fillTokens();
      $("token").value = row.mint;
      showToken();
      $("h-token").scrollIntoView({ block: "start" });
    });
    const proof = el("span", { class: "cell-links" }, ...row.proof_transactions.slice(0, 2).map((tx) => solscan("tx", tx, short(tx, 4))));
    body.append(el("tr", {}, el("td", { class: "k-main" }, open_), el("td", { class: "k-val", text: row.kind === "missed_trap" ? "Missed trap" : "False refusal" }),
      el("td", { class: "k-full", text: `${row.baseline}: ${row.decision}` }), el("td", { class: "k-full", text: COHORT_NAMES[row.cohort] }), el("td", { class: "k-full" }, proof)));
  }
  if (!rows.length) body.append(el("tr", {}, el("td", { colspan: "5", class: "k-full", text: "None in this run." })));
  $("log").replaceChildren(head, body);
  $("logMore").hidden = rows.length <= state.shown;
  $("logMore").textContent = `Show all ${rows.length}`;
}

async function start() {
  $("tamper").addEventListener("click", toggleTamper);
  $("loadLocal").addEventListener("click", () => loadLocal().catch(report));
  $("run").addEventListener("change", () => loadLocal().catch(report));
  $("gatewayForm").addEventListener("submit", loadArweave);
  $("cohort").addEventListener("change", fillTokens);
  $("token").addEventListener("change", showToken);
  for (const id of ["kind", "rule"]) {
    $(id).addEventListener("change", () => {
      state.shown = LOG_PAGE;
      showLog();
    });
  }
  $("logMore").addEventListener("click", () => {
    state.shown = Infinity;
    showLog();
  });
  await loadLocal().catch(report);
  try {
    const [results, log] = await Promise.all([getJson(`${SITE}results.json`), getBytes(`${SITE}failures.jsonl`)]);
    state.failures = decode(log).split("\n").filter(Boolean).map((line) => JSON.parse(line));
    $("rule").replaceChildren(el("option", { value: "", text: "All" }), ...[...new Set(state.failures.map((row) => row.baseline))].map((name) => el("option", { value: name, text: name })));
    showResults(results);
    showLog();
  } catch (error) {
    $("gate").textContent = `Results could not be loaded: ${error.message}`;
  }
}

function report(error) {
  $("runline").textContent = `The saved run could not be loaded: ${error.message}`;
  $("badge").textContent = "Not checked";
}

start();
