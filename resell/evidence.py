"""Reduce one completed transaction to the balance changes a label needs.

Direction always comes from balances and token transfers, never from instruction names.
"""

from functools import lru_cache

from resell.chain import QUOTES, WSOL, b58decode, on_curve

TRANSFERS = {"transfer", "transferChecked", "transferCheckedWithFee"}


@lru_cache(maxsize=100_000)
def is_wallet(address):
    """A key someone can sign with. Program-owned addresses (pool authorities) are off the curve."""
    raw = b58decode(address)
    return len(raw) == 32 and on_curve(raw)


def parsed_transfers(tx):
    """(source account, destination account, raw amount) of every SPL transfer, inner ones included."""
    groups = [tx["transaction"]["message"]["instructions"]] + [g["instructions"] for g in tx["meta"].get("innerInstructions") or []]
    for instruction in (i for group in groups for i in group):
        parsed = instruction.get("parsed")
        if isinstance(parsed, dict) and parsed.get("type") in TRANSFERS:
            info = parsed["info"]
            amount = info.get("amount") or (info.get("tokenAmount") or {}).get("amount")
            if amount and info.get("source") and info.get("destination"):
                yield info["source"], info["destination"], int(amount)


def reduce(signature, tx, token, pools):
    """Evidence row for one transaction, or None when it failed on chain."""
    meta = tx["meta"]
    if meta is None or meta.get("err") is not None:
        return None
    keys = [k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"]]
    signers = [k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"] if k["signer"]]
    before = {b["accountIndex"]: b for b in meta.get("preTokenBalances") or []}
    after = {b["accountIndex"]: b for b in meta.get("postTokenBalances") or []}
    amount = lambda row: int(row["uiTokenAmount"]["amount"]) if row else 0
    vaults = {p[v] for p in pools for v in ("token_vault", "quote_vault")}
    held, moved = {}, {}
    for index in before.keys() | after.keys():
        row = after.get(index) or before[index]
        old, new, account = amount(before.get(index)), amount(after.get(index)), keys[index]
        if account in vaults:
            held[account] = [str(old), str(new)]
        elif row.get("owner") and row["mint"] in (token, *QUOTES):
            name = "token" if row["mint"] == token else QUOTES[row["mint"]]
            wallet = moved.setdefault(row["owner"], {})
            wallet[name] = wallet.get(name, 0) + new - old
    fee_payer = keys[0]
    for index, key in enumerate(keys):
        if key in signers or key in moved:
            change = meta["postBalances"][index] - meta["preBalances"][index] + (meta["fee"] if key == fee_payer else 0)
            wallet = moved.setdefault(key, {})
            wallet["SOL"] = wallet.get("SOL", 0) + change
    token_vaults = {p["token_vault"] for p in pools}
    legs = {"in": 0, "out": 0}
    for source, target, size in parsed_transfers(tx):
        if source != target:
            legs["in"] += size if target in token_vaults else 0
            legs["out"] += size if source in token_vaults else 0
    return {
        "signature": signature, "slot": tx["slot"], "time": tx["blockTime"], "signers": signers,
        "vaults": dict(sorted(held.items())),
        "wallets": {w: {k: str(v) for k, v in sorted(c.items()) if v} for w, c in sorted(moved.items())
                    if (c.get("token") or w in signers) and any(c.values()) and is_wallet(w)},
        "token_into_pools": str(legs["in"]), "token_out_of_pools": str(legs["out"]),
    }
