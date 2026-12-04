/* A market-wide CoinGecko quote is separate from the price and time of a pool trade. */
(() => {
  "use strict";
  const root = new URL("./", document.currentScript.src);
  const mintPattern = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
  const objectPattern = /^[0-9a-f]{64}\.json$/;
  const now = () => new Date().toISOString();
  const sourceFor = mint => {
    const endpoint = new URL("https://api.coingecko.com/api/v3/simple/token_price/solana");
    endpoint.search = new URLSearchParams({
      contract_addresses: mint, vs_currencies: "usd", include_last_updated_at: "true"
    });
    return endpoint.href;
  };
  function empty(mode, mint) {
    return {
      mode, status: "unavailable", usd: null, updatedAt: null, observedAt: null,
      source: mintPattern.test(mint) ? sourceFor(mint) : null, raw: null, receipt: null
    };
  }
  function parse(quote, mint, base) {
    if (!quote || typeof quote !== "object" || Array.isArray(quote)) return base;
    if (!Object.hasOwn(quote, mint)) return {...base, status: "unlisted"};
    const row = quote[mint];
    if (!row || !Number.isFinite(row.usd) || row.usd <= 0 ||
        !Number.isSafeInteger(row.last_updated_at) || row.last_updated_at <= 0) return base;
    const updated = new Date(row.last_updated_at * 1000);
    if (!Number.isFinite(updated.getTime())) return base;
    return {...base, status: "ok", usd: row.usd, updatedAt: updated.toISOString()};
  }
  async function object(file, signal) {
    if (!objectPattern.test(file)) throw new Error("Invalid archive digest");
    const res = await fetch(new URL(file, root), {signal});
    if (!res.ok) throw new Error("Missing archive object");
    const bytes = await res.arrayBuffer();
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    const hex = Array.from(hash, b => b.toString(16).padStart(2, "0")).join("");
    if (hex !== file.slice(0, 64)) throw new Error("Archive digest mismatch");
    return JSON.parse(new TextDecoder().decode(bytes));
  }
  async function recorded(mint, {signal} = {}) {
    const result = empty("recorded", mint);
    if (!result.source) return {...result, status: "invalid"};
    try {
      const res = await fetch(new URL("manifest.json", root), {cache: "no-cache", signal});
      if (!res.ok) return result;
      const manifest = await res.json();
      if (!Object.hasOwn(manifest, mint)) return {...result, status: "unlisted"};
      const receipt = await object(manifest[mint], signal);
      if (receipt.source !== result.source || receipt.http !== 200 ||
          !Number.isFinite(Date.parse(receipt.observedAt))) return result;
      const data = await object(receipt.raw, signal);
      return parse(data, mint, {...result, observedAt: receipt.observedAt,
        raw: new URL(receipt.raw, root).href, receipt: new URL(manifest[mint], root).href});
    } catch (err) {
      if (err.name === "AbortError") throw err;
      return result;
    }
  }
  async function live(mint, {signal} = {}) {
    const result = empty("live", mint);
    if (!result.source) return {...result, status: "invalid"};
    try {
      const res = await fetch(result.source, {credentials: "omit", cache: "no-store", signal});
      result.observedAt = now();
      if (!res.ok) return {...result, status: res.status === 429 ? "rate_limited" : "unavailable"};
      return parse(await res.json(), mint, result);
    } catch (err) {
      if (err.name === "AbortError") throw err;
      return result;
    }
  }
  window.poolDeskMarket = Object.freeze({recorded, live});
})();
