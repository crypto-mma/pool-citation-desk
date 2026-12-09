"""Record one Ghost Price Census run: every provider response is kept with a receipt.

Sources (all read-only, no wallet):
  1. Solana top pools by 24h volume (CoinGecko onchain data; GeckoTerminal host by default).
  2. The first page of pools for every studied token mint.
  3. CoinGecko's aggregate USD price for each mint (/simple/token_price/solana).
  4. Solana mainnet getMultipleAccounts (finalized) for every flagged pool account.

Usage:
  python3 census/capture.py                 # key-free public hosts
  COINGECKO_API_KEY=... COINGECKO_API_PLAN=pro python3 census/capture.py   # hackathon Analyst key
  COINGECKO_API_KEY=... COINGECKO_API_PLAN=demo python3 census/capture.py  # free Demo key

The key is read from the process environment only, sent only as CoinGecko's
official header, and never written to a receipt, URL or file.
"""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from census import analyze, replay  # noqa: E402

OUT = ROOT / "static/census"
RPC = "https://api.mainnet-beta.solana.com"
TOP_PAGES = 5
LEADERS = 25
# Long-lived Solana tokens studied in every run, alongside the day's volume leaders.
# Chosen as well-known ecosystem tokens before any census ran; the Desk's own
# saved examples (SAMO, MOTHER) are deliberately excluded to avoid picking known cases.
ESTABLISHED = {
    "JUP": "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",
    "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    "WIF": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
    "RAY": "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R",
    "JTO": "jtojtomepa8beP8AuQc6eXt5FriJwfFMwQx2v2f9mCL",
    "PYTH": "HZ1JovNiVvGrGNiiYvEozEVgZ58xaU3RKwX8eACQBCt3",
    "ORCA": "orcaEKTdK7LKz57vaAYr9QeNsVEPfiu6QeMU1kektZE",
    "POPCAT": "7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr",
    "MEW": "MEW1gQWJ3nEXg2qgERiKu7FAFj79PHvQVREQUzScPP5",
    "W": "85VBFQZC9TZkfaptBWjvUw7YbZjy52A6mjtPGjstQAmQ",
    "TNSR": "TNSRxcUxoT9xBG3de7PiJyTDYu7kskLqcpddxnEJAS6",
    "DRIFT": "DriFtupJYLTosbwoN8koMbEYSx54aFAVLddWsbksjwg7",
    "RENDER": "rndrizKT3MK1iimdxRdWabcF7Zg7AR5T4nud4EkHBof",
    "HNT": "hntyVP6YFm1Hg25TN9WGLqM12b8TQmcknKrdu1oxWux",
    "PENGU": "2zMMhcVQEXDtdE6vsFS7S7D5oUodfJHE8vd1gnBouauv",
    "TRUMP": "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN",
    "FARTCOIN": "9BB6NFEcjBCtnNLFko2FqVQBq8HHM13kCyYcdQbgpump",
    "WEN": "WENWENvqqNya429ubCdR81ZmD69brwQaaBYY6p3LCpk",
}


def instant():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class Provider:
    def __init__(self):
        key = os.environ.get("COINGECKO_API_KEY", "").strip()
        plan = os.environ.get("COINGECKO_API_PLAN", "pro").strip().lower()
        if key and plan not in ("pro", "demo"):
            raise SystemExit("COINGECKO_API_PLAN must be pro or demo")
        self.key = key
        if key:
            host = "https://pro-api.coingecko.com" if plan == "pro" else "https://api.coingecko.com"
            self.header = "x-cg-pro-api-key" if plan == "pro" else "x-cg-demo-api-key"
            self.onchain = host + "/api/v3/onchain/networks/solana"
            self.simple = host + "/api/v3/simple/token_price/solana"
            self.label = f"CoinGecko API ({plan} key)"
            self.pause = 0.3 if plan == "pro" else 2.2
        else:
            self.header = None
            self.onchain = "https://api.geckoterminal.com/api/v2/networks/solana"
            self.simple = "https://api.coingecko.com/api/v3/simple/token_price/solana"
            self.label = "CoinGecko onchain data via GeckoTerminal public API (no key)"
            self.pause = 3.2


# A run is published only if it passes this gate; otherwise nothing it fetched is
# written and the attempt is logged in skipped.json. No partial or invented values.
MAX_FAILED_SHARE = 0.15
SKIPPED = OUT / "skipped.json"


class Skip(Exception):
    pass


class Recorder:
    def __init__(self, provider):
        self.provider = provider
        self.receipts = []
        self.pending = {}

    def store(self, body):
        name = sha256(body).hexdigest() + ".json"
        self.pending[name] = body
        return name

    def flush(self):
        (OUT / "objects").mkdir(parents=True, exist_ok=True)
        for name, body in self.pending.items():
            file = OUT / "objects" / name
            if file.exists() and file.read_bytes() != body:
                raise ValueError("Conflicting immutable object")
            file.write_bytes(body)

    def fetch(self, kind, url, data=None, keyed=True, retry=True):
        headers = {"Accept": "application/json", "User-Agent": "PoolCitationDesk-Census/1"}
        if keyed and self.provider.key and url.startswith(("https://pro-api.coingecko.com", "https://api.coingecko.com")):
            headers[self.provider.header] = self.provider.key
        if data is not None:
            headers["Content-Type"] = "application/json"
        start = instant()
        status, body = None, b""
        try:
            with urlopen(Request(url, data=data, headers=headers), timeout=20) as res:
                if res.geturl() != url:
                    raise ValueError("Unexpected provider redirect")
                status, body = res.status, res.read()
        except HTTPError as exc:
            status, body = exc.code, exc.read()[:4096]
        except URLError as exc:
            status, body = 0, json.dumps({"network_error": str(exc.reason)}).encode()
        if status == 429 and retry:
            time.sleep(65)
            return self.fetch(kind, url, data, keyed, retry=False)
        receipt = {"kind": kind, "source": url, "method": "POST" if data else "GET", "http": status,
                   "startedAt": start, "observedAt": instant(), "raw": self.store(body)}
        if data is not None:
            receipt["request"] = json.loads(data)
        self.receipts.append(receipt)
        time.sleep(self.provider.pause if kind != "solana-rpc" else 0.5)
        try:
            return status, json.loads(body)
        except ValueError:
            return status, None


def gate(rec, top_rows):
    top = [r for r in rec.receipts if r["kind"] == "top-pools"]
    if len(top) != TOP_PAGES or any(r["http"] != 200 for r in top) or len(top_rows) < TOP_PAGES * 20:
        raise Skip(f"top-pools ranking incomplete: HTTP {[r['http'] for r in top]}, {len(top_rows)} rows")
    failed = sum(r["http"] != 200 for r in rec.receipts)
    if failed > MAX_FAILED_SHARE * len(rec.receipts):
        raise Skip(f"{failed} of {len(rec.receipts)} requests failed (limit {MAX_FAILED_SHARE:.0%})")


def log_skip(started, rec, reason):
    entries = json.loads(SKIPPED.read_text()) if SKIPPED.exists() else []
    statuses = {}
    for r in rec.receipts:
        statuses[str(r["http"])] = statuses.get(str(r["http"]), 0) + 1
    entries.append(dict(startedAt=started, stoppedAt=instant(), reason=reason,
                        requests=len(rec.receipts), statuses=statuses))
    SKIPPED.write_text(json.dumps(entries, indent=1) + "\n")


def main():
    provider = Provider()
    rec = Recorder(provider)
    started = instant()
    try:
        run(provider, rec, started)
    except Skip as exc:
        log_skip(started, rec, str(exc))
        print("SKIPPED:", exc)
        sys.exit(3)
    except Exception as exc:  # network shapes we did not expect: log, publish nothing
        log_skip(started, rec, f"{type(exc).__name__}: {exc}"[:300])
        print("SKIPPED after error:", type(exc).__name__)
        sys.exit(3)


def run(provider, rec, started):
    top_rows, leaders = [], []
    for page in range(1, TOP_PAGES + 1):
        status, data = rec.fetch("top-pools", f"{provider.onchain}/pools?page={page}&sort=h24_volume_usd_desc")
        rows = data.get("data", []) if status == 200 and isinstance(data, dict) else []
        for row in rows:
            top_rows.append((len(top_rows) + 1, row))
            base = analyze.relation(row, "base_token")
            quote = analyze.relation(row, "quote_token")
            subject = quote if base in analyze.QUOTE_MINTS else base
            if subject and subject not in analyze.QUOTE_MINTS and subject not in leaders:
                leaders.append(subject)
        print("top pools page", page, status, len(rows))
    cohorts = {mint: "volume leader" for mint in leaders[:LEADERS]}
    for mint in ESTABLISHED.values():
        cohorts.setdefault(mint, "established")
    tokens = []
    for mint, cohort in cohorts.items():
        status, data = rec.fetch("token-pools", f"{provider.onchain}/tokens/{mint}/pools?page=1")
        rec.receipts[-1].update(mint=mint, cohort=cohort)
        observed = rec.receipts[-1]["observedAt"]
        rows = data.get("data", []) if status == 200 and isinstance(data, dict) else []
        aggregate = None
        query = urlencode({"contract_addresses": mint, "vs_currencies": "usd", "include_last_updated_at": "true"})
        s2, price = rec.fetch("coingecko-price", f"{provider.simple}?{query}")
        if s2 == 200 and isinstance(price, dict):
            aggregate = analyze.number(analyze.obj(price.get(mint)).get("usd"))
        t = analyze.token_census(mint, rows, observed, aggregate)
        t["cohort"] = cohort
        t["http"] = status
        tokens.append(t)
        print(cohort[:11].ljust(11), mint[:8], status, s2, t["status"], len(t["ghosts"]), "ghosts")
    gate(rec, top_rows)
    flagged = []
    preview = analyze.summarize(top_rows, tokens, {}, {})
    for g in preview["price"]["worst"]:
        flagged.append(g["address"])
    for p in preview["volume"]["worst"]:
        flagged.append(p["address"])
    flagged = list(dict.fromkeys(a for a in flagged if a))[:100]
    accounts, slot = {}, None
    if flagged:
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts",
                           "params": [flagged, {"commitment": "finalized", "encoding": "base64",
                                                "dataSlice": {"offset": 0, "length": 0}}]}).encode()
        status, data = rec.fetch("solana-rpc", RPC, data=body, keyed=False)
        result = analyze.obj(analyze.obj(data).get("result"))
        values = result.get("value")
        if status == 200 and isinstance(values, list) and len(values) == len(flagged):
            slot = analyze.obj(result.get("context")).get("slot")
            for address, value in zip(flagged, values):
                accounts[address] = {"exists": value is not None,
                                     "owner": value.get("owner") if isinstance(value, dict) else None}
    # For SOL-paired thin pools, read the pool's own wrapped-SOL vault balance on chain,
    # and for the first three, how fast transactions are landing on the pool account.
    vault_reads = 0
    for p in preview["volume"]["worst"]:
        if not p["name"].endswith("/ SOL"):
            continue
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getTokenAccountsByOwner",
                           "params": [p["address"], {"mint": analyze.WSOL},
                                      {"encoding": "jsonParsed", "commitment": "finalized"}]}).encode()
        rec.fetch("solana-vault", RPC, data=body, keyed=False)
        if vault_reads < 3:
            body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getSignaturesForAddress",
                               "params": [p["address"], {"limit": 100, "commitment": "finalized"}]}).encode()
            rec.fetch("solana-signatures", RPC, data=body, keyed=False)
        vault_reads += 1
    gate(rec, top_rows)
    run_id = started.replace(":", "").replace("-", "")
    meta = dict(run=run_id, startedAt=started, finishedAt=instant(), provider=provider.label,
                slot=slot, requests=len(rec.receipts),
                failed=sum(r["http"] != 200 for r in rec.receipts),
                receipts=f"runs/{run_id}.json")
    rec.flush()
    (OUT / "runs").mkdir(exist_ok=True)
    run_file = OUT / "runs" / f"{run_id}.json"
    run_file.write_text(json.dumps(rec.receipts, indent=1) + "\n")
    meta.pop("slot")
    try:
        summary = replay.replay(run_file, meta)
        if summary["meta"].get("slot") != slot:
            raise ValueError("Replay disagrees with the live run")
    except Exception:
        run_file.unlink()  # never leave a run that the published summary can't reproduce
        raise
    staged = OUT / "latest.new"
    staged.write_text(json.dumps(summary, indent=1, allow_nan=False) + "\n")
    staged.replace(OUT / "latest.json")
    print("\n".join(summary["headline"]))


if __name__ == "__main__":
    main()
