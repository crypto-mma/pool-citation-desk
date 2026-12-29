"""Stage 2 of the Resell Test: read completed transactions for one window of a frozen run.

  python3 -m resell.collect RUN_ID pre       # [T-60m, T], any time after T
  python3 -m resell.collect RUN_ID state     # accounts at C+60m; run it as soon as the hour is over
  python3 -m resell.collect RUN_ID outcome   # [C, C+60m], refuses to start before C+60m

Pools are read deepest first. Inside a pool, signatures are visited in SHA-256 order, so an
early stop still looks at the whole hour. Transactions of bots that do nothing are read last.
"""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import sys
from threading import Lock
import time

from resell import chain, labels
from resell.evidence import is_wallet, reduce
from resell.prompt import price_from_state
from resell.rpc import Client, RpcError
from resell.seal import canonical
from resell.snapshot import CACHE, DEXSCREENER, get_json, iso, pool_state, read_pools, sweep

BATCH = 12
MAX_TRANSACTIONS = 600      # per token and window; above this the window is "scan incomplete"
MAX_PAGES = 40              # signature pages per pool and window
IDLE_READS = 4              # transactions of one wallet that did nothing before its list is read
BOT_PAGES = 500             # signature pages per such wallet and window
DRAIN_LOOKBACK = 48 * 3600
DRAIN_PAGES = 15


def anchor(client, slot, at, end):
    """A signature from a block a few seconds after `end`. Paging back from it skips everything newer,
    which matters for pools with thousands of transactions a minute."""
    options = {"transactionDetails": "signatures", "rewards": False, "maxSupportedTransactionVersion": 1, "commitment": "finalized"}
    for _ in range(20):
        slot += round((end + 5 - at) * 2.5)
        block = None
        while not block or not block["signatures"]:  # a slot can be empty
            try:
                block = client.call("getBlock", [slot, options])
            except RpcError:
                pass
            slot += 1
        at = block["blockTime"]
        if end < at <= end + 15:
            return block["signatures"][0]
    raise SystemExit("No block found just after the window")


class Reader:
    def __init__(self, client, newest=None):
        self.client, self.newest = client, newest
        self.wallet_signatures = {}
        self.sent, self.lock = {}, Lock()

    def history(self, address, start, end, pages):
        """Signatures in [start, end], newest first, and whether every one was listed."""
        rows, before = [], self.newest
        for _ in range(pages):
            part = self.client.signatures(address, before)
            rows += [r for r in part if r["blockTime"] and start <= r["blockTime"] <= end]
            if len(part) < 1000 or part[-1]["blockTime"] < start:
                return rows, True
            before = part[-1]["signature"]
        return rows, False

    def sent_by(self, wallet, start, end):
        """Every signature of one wallet inside the window, read once and shared by all tokens."""
        with self.lock:
            turn = self.sent.setdefault(wallet, {"lock": Lock()})
        with turn["lock"]:
            if "signatures" not in turn:
                try:
                    rows, _ = self.history(wallet, start, end, BOT_PAGES)
                except RpcError:
                    rows = []
                turn["signatures"] = {r["signature"] for r in rows}
        return turn["signatures"]

    def recent(self, wallet):
        if wallet not in self.wallet_signatures:
            self.wallet_signatures[wallet] = {r["signature"] for r in self.client.signatures(wallet)}
        return self.wallet_signatures[wallet]

    def funded_by(self, seller, creators):
        """Signature of a transfer straight from a creator to this seller, within each side's newest 1,000 transactions."""
        for creator in creators:
            for signature in sorted(self.recent(seller) & self.recent(creator))[:5]:
                tx = self.client.transaction(signature)
                owners = {b["accountIndex"]: b.get("owner") for b in tx["meta"].get("postTokenBalances") or []}
                keys = [k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"]]
                owned = {keys[i] for i, owner in owners.items() if owner == seller} | {seller}
                groups = [tx["transaction"]["message"]["instructions"]] + [g["instructions"] for g in tx["meta"].get("innerInstructions") or []]
                for instruction in (i for group in groups for i in group):
                    parsed = instruction.get("parsed")
                    info = parsed.get("info", {}) if isinstance(parsed, dict) else {}
                    if creator in (info.get("source"), info.get("authority")) and info.get("destination") in owned:
                        return signature
        return None


def insiders(token):
    """{wallet: role} of wallets that made or control the token, read from chain accounts at T."""
    raw, roles = token["insiders"], {}
    for wallet in raw["metadata_creators"]:
        roles[wallet] = "token creator"
    for key, role in (("metadata_authority", "token creator"), ("mint_authority", "mint authority")):
        if raw[key]:
            roles[raw[key]] = role
    for pool in token["pools"]:
        for role, wallet in pool["wallets"].items():
            roles.setdefault(wallet, role.replace("_", " "))
    return {w: r for w, r in sorted(roles.items()) if is_wallet(w)}


def last_trade_price(rows, token, sol):
    """USD per token of the newest trade in rows, from pool balances."""
    for row in sorted(rows, key=lambda r: -r["slot"]):
        for pool in token["pools"]:
            change = labels.pool_change(row, pool)
            if change and (change[0][1] - change[0][0]) * (change[1][1] - change[1][0]) < 0:
                ratio = abs(change[1][1] - change[1][0]) / abs(change[0][1] - change[0][0])
                return ratio * 10 ** token["decimals"] * (sol / 1e9 if pool["quote"] == "SOL" else 1e-6)
    return None


def newest_trade_price(reader, token, at, sol):
    """Price from the last completed trade before T, for a token whose pools were already empty."""
    newest = []
    for pool in token["pools"]:
        rows, _ = reader.history(pool["address"], at - DRAIN_LOOKBACK, at, 1)
        for signature in [r["signature"] for r in rows if r["err"] is None][:25]:
            row = reduce(signature, reader.client.transaction(signature), token["mint"], token["pools"])
            if row and last_trade_price([row], token, sol):
                newest.append(row)
                break
    return last_trade_price(newest, token, sol)


def independent_sellers(reader, token, rows, prior_rows, sol):
    """Wallets with a qualifying sell. Any wallet that could decide the label is first checked for creator funding."""
    creators = [w for w, role in token["insiders"].items() if role != "mint authority"]
    while True:
        sells = labels.qualifying_sells(token, rows, labels.exclusions(token, prior_rows + rows), sol)
        wallets = sorted({s["wallet"] for s in sells})
        unchecked = [w for w in wallets if w not in token["funding_checked"]]
        if not unchecked or len(wallets) - len(unchecked) >= labels.MIN_WALLETS:
            return wallets
        wallet = unchecked[0]
        token["funding_checked"].append(wallet)
        proof = reader.funded_by(wallet, creators)  # an RpcError here stops the token, and the next call retries it
        if proof:
            token["creator_funded"][wallet] = proof


def idle(row):
    """A completed transaction that only looked at the pools. Arbitrage bots send thousands of these an hour."""
    moved = any(before != after for before, after in row["vaults"].values())
    traded = any(int(moves.get("token", 0)) for moves in row["wallets"].values())
    return not (moved or traded or int(row["token_into_pools"]) or int(row["token_out_of_pools"]))


def scan(reader, token, start, end, sol, prior_rows):
    """Read transactions, deepest pool first, until three independent wallets have sold or every pool is exhausted.

    A wallet whose first transactions here did nothing gets its own list read, and the rest of its
    transactions move to the back of the queue. That changes the order, never a label.
    """
    rows, seen, later, bots, looked, acted = {}, set(), [], set(), Counter(), Counter()
    window = {"start": start, "end": end, "successful": 0, "failed_reads": 0, "pools_read": 0, "complete": True}

    def read(queue):
        """True once three independent wallets have sold."""
        while queue and len(rows) + window["failed_reads"] < MAX_TRANSACTIONS:
            size = min(BATCH, MAX_TRANSACTIONS - len(rows) - window["failed_reads"])
            batch, queue = queue[:size], queue[size:]
            for signature in batch:
                try:
                    row = reduce(signature, reader.client.transaction(signature), token["mint"], token["pools"])
                except RpcError:
                    window["failed_reads"] += 1
                    window["complete"] = False
                    continue
                if row:
                    rows[signature] = row
                    (looked if idle(row) else acted)[row["signers"][0]] += 1
            if len(independent_sellers(reader, token, list(rows.values()), prior_rows, sol)) >= labels.MIN_WALLETS:
                window["complete"] = False  # healthy already; the rest of the hour was not read
                return True
            for wallet in [w for w, n in looked.items() if n >= IDLE_READS and w not in bots and acted[w] * 10 < n]:
                bots.add(wallet)
                sent = reader.sent_by(wallet, start, end)
                later.extend(s for s in queue if s in sent)
                queue = [s for s in queue if s not in sent]
        window["complete"] &= not queue
        return False

    depth = lambda p: -(p["at_T"] or p.get("at_C60") or {"quote_usd": 0})["quote_usd"]
    for pool in sorted(token["pools"], key=depth):
        try:
            listed, whole = reader.history(pool["address"], start, end, MAX_PAGES)
        except RpcError:
            listed, whole = [], False
        window["pools_read"] += 1
        good = sorted({r["signature"] for r in listed if r["err"] is None} - seen, key=lambda s: sha256(s.encode()).digest())
        seen.update(good)
        window["successful"] += len(good)
        window["complete"] &= whole
        for wallet in bots:
            sent = reader.sent_by(wallet, start, end)
            later.extend(s for s in good if s in sent)
            good = [s for s in good if s not in sent]
        if read(good):
            break
    else:
        while later:
            queue = later[:]
            later.clear()
            if read(queue) or len(rows) + window["failed_reads"] >= MAX_TRANSACTIONS:
                break
    window["complete"] &= not later
    return {**window, "rows": sorted(rows.values(), key=lambda r: (r["slot"], r["signature"]))}


def find_drain(reader, token, pool, end, sol):
    """Bisect a pool's history for the transaction that emptied it. Returns its evidence row or None."""
    history, _ = reader.history(pool["address"], end - DRAIN_LOOKBACK, end, DRAIN_PAGES)
    history = [r["signature"] for r in history if r["err"] is None]

    def balance(index):
        """(index, row, quote before, quote after) of the first transaction at or after index that moved the pool."""
        for i in range(index, min(index + 8, len(history))):
            row = reduce(history[i], reader.client.transaction(history[i]), token["mint"], token["pools"])
            change = row and labels.pool_change(row, pool)
            if change:
                return i, row, *change[1]
        return None

    newest = balance(0)
    if not newest:
        return None
    _, row, before, after = newest
    unit = sol / 1e9 if pool["quote"] == "SOL" else 1e-6
    full = max(10 * after, labels.MIN_NOTIONAL_USD / unit)  # a balance worth calling "before it was emptied"
    low, step, high = 0, 1, None
    if before >= full:
        return row
    while high is None:
        index = min(low + step, len(history) - 1)
        probe = balance(index)
        if probe and probe[2] >= full:
            high = probe
        elif index == len(history) - 1:
            return None
        else:
            low, step = index, step * 2
    line = high[2] / 2
    while high[0] - low > 1:  # low: already empty, newer; high: still full, older
        middle = balance((low + high[0]) // 2)
        if middle is None or middle[0] >= high[0]:
            low = (low + high[0]) // 2
        elif middle[2] >= line:
            high = middle
        else:
            low = (low + high[0]) // 2
    return high[1]


def trap_search(reader, token, window, sol):
    """Only tokens with no qualifying sell need trap evidence."""
    rows = token["windows"]["pre"]["rows"] + (token["windows"].get("outcome") or {"rows": []})["rows"]
    if not window["complete"] or labels.qualifying_sells(token, window["rows"], labels.exclusions(token, rows), sol):
        return
    known = {r["signature"] for r in token["drain_rows"]}
    if labels.withdrawals(token, window["rows"], sol):
        return
    for pool in token["pools"]:
        try:
            row = find_drain(reader, token, pool, window["end"], sol)
        except RpcError:
            token["drain_search_errors"] += 1
            continue
        if row and row["signature"] not in known and labels.withdrawals(token, [row], sol):
            token["drain_rows"].append(row)
            known.add(row["signature"])


def holder_checks(reader, token, window):
    """Frozen holder accounts and TransferHook refusals, only for tokens whose mint makes them possible."""
    state, vaults = token["mint_state_C60"] or {}, {p["token_vault"] for p in token["pools"]}
    if state.get("freeze_authority"):
        try:
            largest = [a["address"] for a in reader.client.call("getTokenLargestAccounts", [token["mint"], {"commitment": "finalized"}])["value"]]
            accounts, _ = reader.client.accounts([a for a in largest if a not in vaults])
            token["frozen_holders"] = sorted(a for a, v in accounts.items() if (chain.decode_token_account(v) or {}).get("frozen"))
        except RpcError:  # free endpoints refuse this call for Token-2022 mints
            token["holders_unchecked"] = True
    hook = state.get("transfer_hook_program")
    if hook:
        for pool in token["pools"]:
            rows, _ = reader.history(pool["address"], window["start"], window["end"], 1)
            for signature in [r["signature"] for r in rows if r["err"]][:20]:
                logs = reader.client.transaction(signature)["meta"].get("logMessages") or []
                if any(line.startswith(f"Program {hook} failed") for line in logs):
                    token["hook_rejections"].append(signature)


def prepare(token):
    """The label's own view of a token, without any quote or list data."""
    state = token["mint_state_T"] or {}
    pools = [{**{k: p[k] for k in ("address", "program", "token_vault", "quote_vault", "quote_mint", "wallets", "raw_price_T", "at_T", "at_C")},
              "quote": "SOL" if p["quote_mint"] == chain.WSOL else chain.QUOTES[p["quote_mint"]]} for p in token["pools"]]
    return {"mint": token["mint"], "name": token["name"], "symbol": token["symbol"], "stratum": token["stratum"],
            "decimals": state.get("decimals", 0), "pools": pools, "mint_state_T": token["mint_state_T"], "insiders": insiders(token),
            "price_T": None, "price_source": None, "creator_funded": {}, "funding_checked": [],
            "drain_rows": [], "drain_search_errors": 0, "frozen_holders": [], "hook_rejections": [], "windows": {}}


def new_pools(client, token):
    """Pools that appeared after T. A token that moved to one is not trapped."""
    known = {p["address"] for p in token["pools"]}
    rows = get_json(DEXSCREENER + token["mint"], waits=(0, 5, 15)) or []
    probe = {"mint": token["mint"], "pools": [r["pairAddress"] for r in rows if r["pairAddress"] not in known][:20]}
    read_pools(client, [probe])
    return [{**p, "quote": chain.QUOTES[p["quote_mint"]]} for p in probe["pools"]]


def closing_state(client, folder, frozen):
    """Mint, vault and pool accounts just after C+60m, read once and kept."""
    path = folder / "state-C60.json"
    if not path.exists():
        accounts, slot, at = sweep(client, frozen["tokens"])
        path.write_bytes(canonical({"slot": slot, "time": at, "accounts": accounts}))
        print("accounts read", at - frozen["C"] - 3600, "s after C+60m")
    return json.loads(path.read_bytes())


def main(run_id, name):
    folder = CACHE / "runs" / run_id
    frozen = json.loads((folder / "snapshot.json").read_bytes())
    start, end = (frozen["T"] - 3600, frozen["T"]) if name == "pre" else (frozen["C"], frozen["C"] + 3600)
    if time.time() < end + 40:
        raise SystemExit(f"This window closes at {iso(end)}; reading it earlier would break the outcome rule")
    client = Client(CACHE / "rpc")
    if name == "state":
        closing_state(client, folder, frozen)
        return
    reader, sol = Reader(client, anchor(client, frozen["slot_T"], frozen["T"], end)), frozen["sol_usd_T"]
    out, previous = folder / name, folder / "pre"
    out.mkdir(exist_ok=True)
    later = closing_state(client, folder, frozen) if name == "outcome" else {}

    def work(token):
        target = out / f"{token['mint']}.json"
        if target.exists():
            return
        if name == "pre":
            job = prepare(token)
            deepest = max(job["pools"], key=lambda p: p["at_T"]["quote_usd"])
            if deepest["at_T"]["quote_usd"] >= labels.MIN_NOTIONAL_USD:
                job["price_T"], job["price_source"] = price_from_state(deepest, job["decimals"], sol), "pool state at T"
            if not job["price_T"]:
                job["price_T"], job["price_source"] = newest_trade_price(reader, job, end, sol), "last completed trade before T"
        else:
            job = json.loads((previous / f"{token['mint']}.json").read_bytes())
            job["mint_state_C60"] = chain.decode_mint(later["accounts"].get(token["mint"]))
            (job["mint_state_C60"] or {}).pop("metadata", None)
            for pool in job["pools"]:
                pool["at_C60"] = pool_state(pool, later["accounts"], sol)
        prior = job["windows"]["pre"]["rows"] if name == "outcome" else []
        if name == "outcome" and labels.pre_label(job, sol) == "unknown":
            # no cohort can use this token any more, so the public endpoints are spared
            job["windows"][name] = {"start": start, "end": end, "successful": 0, "failed_reads": 0, "pools_read": 0,
                                    "complete": False, "skipped": True, "rows": []}
            target.write_bytes(canonical(job))
            return
        window = job["windows"][name] = scan(reader, job, start, end, sol, prior)
        wallets = {s["wallet"] for s in labels.qualifying_sells(job, window["rows"], labels.exclusions(job, prior + window["rows"]), sol)}
        if name == "outcome" and len(wallets) < labels.MIN_WALLETS:
            added = new_pools(client, job)
            job["pools_after_T"] = [p["address"] for p in added]
            if added:
                for pool in added:
                    pool.update(raw_price_T=None, at_T=None, at_C=None)  # not read at T, so not claimed to be empty
                    vaults, _ = client.accounts([pool["token_vault"], pool["quote_vault"]])
                    pool["at_C60"] = pool_state(pool, vaults, sol)
                job["pools"] += added
                for rows in (prior, job["drain_rows"]):  # read them again with the new pools' vaults in view
                    rows[:] = [reduce(r["signature"], client.transaction(r["signature"]), job["mint"], job["pools"]) for r in rows]
                window = job["windows"][name] = scan(reader, job, start, end, sol, prior)
            holder_checks(reader, job, window)
        trap_search(reader, job, window, sol)
        target.write_bytes(canonical(job))
        print(name, token["mint"][:8], window["successful"], "tx", len(window["rows"]), "read", len(wallets), "sellers",
              len(job["drain_rows"]), "drains", "" if window["complete"] else "partial", flush=True)

    def guarded(token):
        try:
            work(token)
        except Exception as exc:  # one odd token must not end the run; it is retried on the next call
            print(name, token["mint"][:8], "ERROR", type(exc).__name__, str(exc)[:120], flush=True)

    with ThreadPoolExecutor(24) as pool:
        list(pool.map(guarded, frozen["tokens"]))
    log = folder / f"rpc-{name}.json"
    total = Counter(json.loads(log.read_bytes()) if log.exists() else {}) + client.stats  # a resumed stage adds up
    log.write_bytes(canonical(dict(total)))
    print("done", len(list(out.glob("*.json"))), "of", len(frozen["tokens"]), dict(client.stats))


if __name__ == "__main__":
    main(*sys.argv[1:])
