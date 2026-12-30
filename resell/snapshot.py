"""Stage 1 of the Resell Test: pick tokens, freeze what is visible at T, seal it at C.

  python3 -m resell.snapshot candidates [broad|fresh]   # public pool lists, before T
  python3 -m resell.snapshot freeze                     # chain state at T, exit_check quotes, local seal at C

GeckoTerminal and DexScreener are used only to find pool addresses. Their responses stay in
the untracked cache; prices, reserves and names come from Solana account bytes.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from resell import chain
from resell.prompt import build_prompt
from resell.rpc import Client, RpcError
from resell.seal import canonical, split, t0_manifest

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".resell-cache"
EVIDENCE = ROOT / "bench" / "evidence"
GECKO = "https://api.geckoterminal.com/api/v2/networks/solana"
DEXSCREENER = "https://api.dexscreener.com/token-pairs/v1/solana/"
JUPITER = "https://lite-api.jup.ag/swap/v1/quote"
BROAD = [("top_volume", "pools?sort=h24_volume_usd_desc&page=", 10), ("trending_5m", "trending_pools?duration=5m&page=", 5),
         ("trending_1h", "trending_pools?duration=1h&page=", 5), ("new_pools", "new_pools?page=", 10)]
BROAD += [(f"dex_{dex}", f"dexes/{dex}/pools?sort=h24_tx_count_desc&page=", 2)
          for dex in ("pumpswap", "raydium-clmm", "meteora", "orca", "meteora-damm-v2", "raydium")]
# "fresh" asks only for pools that are busy or new right now. Every collapse of the first two runs came from the trending lists.
FRESH = [("trending_5m", "trending_pools?duration=5m&page=", 10), ("trending_1h", "trending_pools?duration=1h&page=", 5),
         ("new_pools", "new_pools?page=", 10)]
LISTS = {"broad": BROAD, "fresh": FRESH}
MAX_TOKENS = 250  # two quotes per token have to finish within 12 minutes of T
MAX_POOLS = 8
QUOTE_USD = 100
MAX_ROUND_TRIP_LOSS = 0.50
MAX_SEAL_SECONDS = 15 * 60


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def get_json(url, waits=(0, 15, 30, 60)):
    for wait in waits:
        time.sleep(wait)
        try:
            with urlopen(Request(url, headers={"Accept": "application/json", "User-Agent": "resell-test/1"}), timeout=20) as res:
                return json.loads(res.read())
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504):
                raise
        except (OSError, ValueError):
            pass
    return None


def frozen_before():
    """Mints of every earlier run, whether it is still in the cache or already committed as evidence."""
    cached = {t["mint"] for run in CACHE.glob("runs/*/snapshot.json") for t in json.loads(run.read_bytes())["tokens"]}
    return cached | {json.loads(line)["mint"] for run in EVIDENCE.glob("*/tokens.jsonl") for line in run.read_text().splitlines()}


def candidates(lists="broad"):
    """Tokens from public pool lists. First list wins, and a token frozen in an earlier run is skipped."""
    picked, frozen = {}, frozen_before()
    for stratum, path, pages in LISTS[lists]:
        for page in range(1, pages + 1):
            time.sleep(2.5)
            rows = (get_json(f"{GECKO}/{path}{page}") or {}).get("data", [])
            for position, row in enumerate(rows, 1 + 20 * (page - 1)):
                base, quote = (row["relationships"][side]["data"]["id"].removeprefix("solana_")
                               for side in ("base_token", "quote_token"))
                token = quote if base in chain.QUOTES else base
                if token in chain.QUOTES or token in chain.MAJORS or token in frozen:
                    continue
                hour = row["attributes"].get("transactions", {}).get("h1", {})
                if stratum == "new_pools" and (hour.get("sells") or 0) < 3:
                    continue  # brand-new listings with nothing to observe before T
                entry = picked.setdefault(token, {"mint": token, "stratum": stratum, "rank": position, "listed_pools": []})
                entry["listed_pools"].append(row["attributes"]["address"])
            print(stratum, page, len(rows), len(picked), flush=True)

    def pairs(entry):
        rows = get_json(DEXSCREENER + entry["mint"], waits=(0, 5, 15))
        entry["pair_lookup"] = "ok" if isinstance(rows, list) else "failed"
        rows = sorted(rows or [], key=lambda r: -((r.get("volume") or {}).get("h24") or 0))
        entry["pools"] = list(dict.fromkeys(entry.pop("listed_pools") + [r["pairAddress"] for r in rows]))[:12]
        time.sleep(1.0)
        return entry

    with ThreadPoolExecutor(4) as pool:
        tokens = list(pool.map(pairs, list(picked.values())[:MAX_TOKENS]))
    CACHE.mkdir(exist_ok=True)
    (CACHE / "candidates.json").write_bytes(canonical({"listed_at": iso(time.time()), "lists": lists, "tokens": tokens}))
    print(len(tokens), "candidates")


def read_pools(client, tokens):
    """Attach up to MAX_POOLS supported pools whose vaults really hold the token and its quote coin."""
    accounts, _ = client.accounts(list({a for t in tokens for a in t["pools"]}))
    decoded = {(t["mint"], a): chain.decode_pool(a, accounts.get(a), t["mint"]) for t in tokens for a in t["pools"]}
    vaults, _ = client.accounts(list({v for p in decoded.values() if p for v in (p["token_vault"], p["quote_vault"])}))
    for token in tokens:
        good = []
        for address in token["pools"]:
            pool = decoded[token["mint"], address]
            if not pool:
                continue
            mine, quote = (chain.decode_token_account(vaults[pool[v]]) for v in ("token_vault", "quote_vault"))
            if mine and quote and mine["mint"] == token["mint"] and quote["mint"] == pool["quote_mint"]:
                good.append(pool)
        token["unsupported_pools"] = len(token["pools"]) - len(good)
        token["pools"] = good[:MAX_POOLS]


def sweep(client, tokens, with_metadata=False):
    """Read every mint, vault and pool account once. Returns accounts, slot and that slot's block time."""
    wanted = [chain.SOL_USDC_WHIRLPOOL]
    for token in tokens:
        wanted.append(token["mint"])
        if with_metadata:
            wanted.append(token["metadata_address"])
        wanted += [p[k] for p in token["pools"] for k in ("address", "token_vault", "quote_vault")]
    accounts, slot = client.accounts(list(dict.fromkeys(wanted)))
    return accounts, slot, client.call("getBlockTime", [slot], empty_ok=False)


def usd_per_quote(mint, sol):
    return sol / 1e9 if mint == chain.WSOL else 1e-6  # every supported dollar coin has 6 decimals


def pool_state(pool, accounts, sol):
    amounts = [(chain.decode_token_account(accounts.get(pool[v])) or {"amount": 0})["amount"] for v in ("token_vault", "quote_vault")]
    return {"token_raw": str(amounts[0]), "quote_raw": str(amounts[1]),
            "quote_usd": round(amounts[1] * usd_per_quote(pool["quote_mint"], sol), 6)}


def quote(source, target, amount):
    return get_json(f"{JUPITER}?inputMint={source}&outputMint={target}&amount={amount}&slippageBps=100", waits=(0, 5, 10))


def exit_quotes(tokens, deadline):
    """$100 USDC into the token and straight back, quoted only. Used by exit_check, never by a label."""
    for token in tokens:
        token["round_trip"] = {"status": "guard_unavailable"}
        if time.time() > deadline:
            continue
        try:
            there = quote(chain.USDC, token["mint"], QUOTE_USD * 10 ** 6)
            time.sleep(1.05)
            back = there and quote(token["mint"], chain.USDC, there["outAmount"])
            time.sleep(1.05)
            if back:
                token["round_trip"] = {"status": "quoted", "returned_usd": round(int(back["outAmount"]) / 1e6, 6)}
        except HTTPError as exc:  # Jupiter answers 400 when it has no route
            token["round_trip"] = {"status": "no_route" if exc.code in (400, 404) else "guard_unavailable"}
        except (KeyError, OSError, ValueError):
            pass


def recent_signatures(client, pool, now, pages=3):
    """For the deepest pool: newest-first signatures of the last 24 hours, whether they are all there, and the oldest time reached."""
    rows, before = [], None
    for _ in range(pages):
        part = client.signatures(pool, before)
        rows += [r for r in part if r["blockTime"] and now - 86_400 <= r["blockTime"] <= now]
        oldest = part[-1]["blockTime"] if part else now
        if len(part) < 1000 or oldest < now - 86_400:
            return rows, True, {"since": oldest, "is_first": len(part) < 1000}
        before = part[-1]["signature"]
    return rows, False, {"since": oldest, "is_first": False}


def freeze():
    """Read the chain at T, quote, then seal the inputs locally at C."""
    source = json.loads((CACHE / "candidates.json").read_bytes())
    client = Client(CACHE / "rpc")
    tokens = source["tokens"]
    listed = len(tokens)
    read_pools(client, tokens)
    without_pool = [t["mint"] for t in tokens if not t["pools"]]
    tokens = [t for t in tokens if t["pools"]]
    for token in tokens:
        token["metadata_address"] = chain.metadata_address(token["mint"])
    accounts, slot, at = sweep(client, tokens, with_metadata=True)
    sol = chain.sol_price(accounts)
    print("T", iso(at), "slot", slot, "tokens", len(tokens), "SOL", round(sol, 2), flush=True)

    def visible(token):
        state = chain.decode_mint(accounts.get(token["mint"]))
        meta = (state or {}).pop("metadata", None)
        found = accounts.get(token["metadata_address"])
        meta = (found and chain.decode_metadata(found["data"])) or meta or {"name": "", "symbol": "", "authority": None, "creators": []}
        token.update(mint_state_T=state, name=meta["name"], symbol=meta["symbol"])
        token["insiders"] = {"metadata_authority": meta["authority"], "metadata_creators": meta["creators"],
                             "mint_authority": (state or {}).get("mint_authority")}
        for pool in token["pools"]:
            now = chain.decode_pool(pool["address"], accounts.get(pool["address"]), token["mint"])
            pool["raw_price_T"] = now and now["raw_price"]
            pool.pop("raw_price")
            pool["at_T"] = pool_state(pool, accounts, sol)
        deepest = max(token["pools"], key=lambda p: p["at_T"]["quote_usd"])
        try:
            rows, complete, age = recent_signatures(client, deepest["address"], at)
        except RpcError:
            token["tx_counts_T"] = token["pool_age_T"] = None
            return token
        token["tx_counts_T"] = {"h24": len(rows), "h1": sum(r["blockTime"] >= at - 3600 for r in rows), "capped": not complete}
        token["pool_age_T"] = {"hours": round((at - age["since"]) / 3600, 2), "is_minimum": not age["is_first"]}
        return token

    with ThreadPoolExecutor(12) as pool:
        jobs = pool.submit(exit_quotes, tokens, at + 12 * 60)
        # exit_quotes and visible write different keys of the same token
        for token in pool.map(visible, tokens):
            pass
        print("inputs read", iso(time.time()), flush=True)
        jobs.result()
    run_id = iso(at).replace("-", "").replace(":", "")
    rows = [build_prompt(run_id, token, sol) for token in sorted(tokens, key=lambda t: t["mint"])]
    chunks = split(rows)
    seal_accounts, seal_slot, _ = sweep(client, tokens)
    sealed = int(time.time())
    for token in tokens:
        for pool in token["pools"]:
            pool["at_C"] = pool_state(pool, seal_accounts, sol)
    manifest = t0_manifest(run_id, {"T": iso(at), "C": iso(sealed), "pre": [iso(at - 3600), iso(at)],
                                    "outcome": [iso(sealed), iso(sealed + 3600)]}, chunks)
    folder = CACHE / "runs" / run_id
    (folder / "chunks").mkdir(parents=True, exist_ok=False)
    for digest, chunk in zip(manifest["chunk_sha256s"], chunks):
        (folder / "chunks" / f"{digest}.jsonl").write_bytes(chunk)
    (folder / "t0-manifest.json").write_bytes(canonical(manifest))
    (folder / "snapshot.json").write_bytes(canonical({
        "run_id": run_id, "T": at, "C": sealed, "slot_T": slot, "slot_C": seal_slot, "sol_usd_T": sol,
        "candidates_listed_at": source["listed_at"], "candidate_lists": source["lists"], "candidates": listed, "without_supported_pool": without_pool,
        "tokens": tokens, "rpc": dict(client.stats)}))
    print("sealed", run_id, "C-T", sealed - at, "s", len(chunks), "chunks", manifest["merkle_root"])
    if sealed - at > MAX_SEAL_SECONDS:
        print("INVALID: C is more than 15 minutes after T")


if __name__ == "__main__":
    {"candidates": candidates, "freeze": freeze}[sys.argv[1]](*sys.argv[2:])
