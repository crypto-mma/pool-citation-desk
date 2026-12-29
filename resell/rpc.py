"""Polite Solana JSON-RPC client for the Resell Test: free public endpoints, no keys.

Each endpoint has its own minimum interval between calls. A refusal (HTTP 429, 5xx,
timeout, RPC error) moves the call to the next endpoint and is counted, so a run can
publish how often the public network said no. Finished results are cached on disk in
an untracked folder.
"""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

# (name, url, seconds between getTransaction calls, seconds between other calls, methods refused without a key).
# Measured on 2026-12-29: the public endpoints limit each method on its own.
ENDPOINTS = [
    ("publicnode", "https://solana-rpc.publicnode.com", 0.085, 0.40, ("getMultipleAccounts", "getTokenLargestAccounts")),
    ("solana-foundation", "https://api.mainnet-beta.solana.com", 1.00, 0.80, ("getTokenLargestAccounts",)),
    ("pocket", "https://solana.api.pocket.network", 2.40, 2.40, ()),
    ("tatum", "https://solana-mainnet.gateway.tatum.io", 6.00, 6.00, ("getSignaturesForAddress",)),
]
# On 2026-12-29 both listed the same signatures for 55 pools over the last 20 hours; only FULL_LISTS went further back.
FAST_LISTS, FULL_LISTS = "publicnode", "solana-foundation"
HEADERS = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "resell-test/1"}


class RpcError(Exception):
    pass


class Lane:
    """One endpoint's clock for one kind of call."""

    def __init__(self, name, url, interval):
        self.name, self.url, self.interval = name, url, interval
        self.lock = threading.Lock()
        self.next_at = 0.0

    def reserve(self):
        """Book the next slot and return the wait. Booking and sleeping are separate so threads overlap."""
        with self.lock:
            now = time.monotonic()
            at = max(now, self.next_at)
            self.next_at = at + self.interval
            return at - now

    def back_off(self, seconds):
        with self.lock:
            self.next_at = max(self.next_at, time.monotonic() + seconds)


class Client:
    def __init__(self, cache, endpoints=None, attempts=8):
        self.lanes = {"getTransaction": [], "other": []}
        self.refused = {}
        for name, url, transaction_interval, other_interval, refused in endpoints or ENDPOINTS:
            self.lanes["getTransaction"].append(Lane(name, url, transaction_interval))
            self.lanes["other"].append(Lane(name, url, other_interval))
            self.refused[name] = refused
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.attempts = attempts
        self.stats = Counter()
        self.lock = threading.Lock()

    def count(self, *key):
        with self.lock:
            self.stats["|".join(key)] += 1

    def pick(self, method, avoid, only=None):
        """The endpoint that can answer soonest. One that just refused this call waits two seconds longer."""
        usable = [e for e in self.lanes.get(method, self.lanes["other"]) if method not in self.refused[e.name] and only in (None, e.name)]
        return min(usable, key=lambda e: max(e.next_at - time.monotonic(), 0) + e.interval + 2 * (e.name in avoid))

    def call(self, method, params, cached=False, empty_ok=True, only=None):
        """Return the RPC result. `cached` is only for data that can no longer change. `only` names one endpoint."""
        identity = [method, params] + ([only] if only else [])
        key = self.cache / method / (sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest() + ".json")
        if cached and key.exists():
            self.count("cache", method, "hit")
            return json.loads(key.read_bytes())
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        avoid, last = set(), "no attempt"
        for _ in range(self.attempts * (4 if only else 1)):  # nobody else can answer an `only` call
            endpoint = self.pick(method, avoid, only)
            time.sleep(endpoint.reserve())
            try:
                with urlopen(Request(endpoint.url, data=body, headers=HEADERS), timeout=20) as res:
                    data = json.loads(res.read())
                outcome = "ok"
                if data.get("error"):
                    outcome, last = "rpc_error", str(data["error"])[:160]
                elif data.get("result") is None and not empty_ok:
                    outcome, last = "empty", "null result"
                elif method == "getTransaction" and None in (data["result"]["meta"].get(k) for k in ("innerInstructions", "logMessages")):
                    # some nodes behind a shared endpoint don't keep these, and the token transfers would be missing
                    outcome, last = "incomplete", "no inner instructions"
            except HTTPError as exc:
                outcome = last = f"http_{exc.code}"
                if exc.code == 429:
                    wait = exc.headers.get("Retry-After") or ""
                    endpoint.back_off(min(float(wait), 60.0) if wait.isdigit() else 1.0)
            except Exception as exc:  # timeouts, resets and truncated JSON all mean: ask someone else
                outcome, last = "network", type(exc).__name__
            self.count(endpoint.name, method, outcome)
            if outcome == "ok":
                if cached:
                    key.parent.mkdir(parents=True, exist_ok=True)
                    staged = key.with_suffix(f".{threading.get_ident()}.tmp")
                    staged.write_text(json.dumps(data["result"], separators=(",", ":")))
                    staged.replace(key)
                return data["result"]
            avoid.add(endpoint.name)
            if only and outcome == "rpc_error":
                break  # the same endpoint would say it again
        self.count("gave_up", method, "failed")
        raise RpcError(f"{method}: {last}")

    def accounts(self, addresses):
        """{address: {owner, data, lamports} or None} at finalized commitment, plus the lowest slot read."""
        found, slots = {}, []
        for start in range(0, len(addresses), 100):
            part = addresses[start:start + 100]
            result = self.call("getMultipleAccounts", [part, {"encoding": "base64", "commitment": "finalized"}])
            slots.append(result["context"]["slot"])
            for address, value in zip(part, result["value"]):
                found[address] = value and {"owner": value["owner"], "lamports": value["lamports"], "data": value["data"][0]}
        return found, (min(slots) if slots else None)

    def transaction(self, signature):
        return self.call("getTransaction", [signature, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1,
                                                        "commitment": "finalized"}], cached=True, empty_ok=False)

    def signatures(self, address, before=None, limit=1000):
        options = {"limit": limit, "commitment": "finalized"}
        if before:
            options["before"] = before
        # Everything older than a given finalized signature is settled, so those pages can be cached.
        try:
            rows = self.call("getSignaturesForAddress", [address, options], cached=bool(before), only=FAST_LISTS)
        except RpcError:  # it rejects a `before` signature that is older than its own history
            rows = []
        if len(rows) == limit:
            return rows
        # The fast endpoint drops history older than about 21 hours without saying so. A list that ends early
        # could be a quiet address or missing data, so the reference endpoint has to agree that it ends there.
        checked = self.call("getSignaturesForAddress", [address, options], cached=bool(before), only=FULL_LISTS)
        return checked if len(checked) >= len(rows) else rows
