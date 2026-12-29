"""Ground truth from completed Solana transactions: qualifying sells, trap evidence, windows, cohorts.

Pure functions over saved evidence. Nothing here reads the network, a price API or a Jupiter quote.
"""

MIN_NOTIONAL_USD = 50
MIN_PRICE_RATIO = 0.50
MIN_WALLETS = 3
WITHDRAWAL_SHARE = 0.90
MAX_TRANSFER_FEE_BPS = 1000
WINDOW_SECONDS = 3600


def usd(moves, sol_usd):
    """Dollar value of a wallet's SOL and dollar-coin change."""
    return sum(int(v) * (sol_usd / 1e9 if k == "SOL" else 1e-6) for k, v in moves.items() if k != "token")


def trades_both_ways(row):
    """True when one transaction both buys and sells the token, whichever wallets do it."""
    if int(row["token_into_pools"]) and int(row["token_out_of_pools"]):
        return True
    sides = set()
    for moves in row["wallets"].values():
        token, dollars = int(moves.get("token", 0)), sum(int(v) for k, v in moves.items() if k not in ("token", "SOL"))
        paid = dollars or int(moves.get("SOL", 0))  # a dollar-coin trade still spends a little SOL on fees
        if token and paid and (token > 0) != (paid > 0):
            sides.add(token > 0)
    return len(sides) == 2


def pool_change(row, pool):
    """((token before, after), (quote before, after)) for a pool this transaction touched."""
    token, quote = row["vaults"].get(pool["token_vault"]), row["vaults"].get(pool["quote_vault"])
    if not token or not quote:
        return None
    return tuple(map(int, token)), tuple(map(int, quote))


def liquidity_removers(rows, pools):
    """Signers of transactions that took both sides out of one pool."""
    found = set()
    for row in rows:
        for pool in pools:
            change = pool_change(row, pool)
            if change and change[0][1] < change[0][0] and change[1][1] < change[1][0]:
                found.update(row["signers"])
    return found


def bundlers(rows):
    """Wallets that traded or signed inside a transaction that both bought and sold the token."""
    found = set()
    for row in rows:
        if trades_both_ways(row):
            found.update(row["signers"])
            found.update(w for w, moves in row["wallets"].items() if int(moves.get("token", 0)))
    return found


def exclusions(token, rows):
    """{wallet: reason} of wallets whose sells never count for this token."""
    reasons = {}
    for wallet in liquidity_removers(rows, token["pools"]):
        reasons[wallet] = "liquidity withdrawer"
    for wallet in bundlers(rows):
        reasons[wallet] = "bundled buy and sell"
    for wallet in token.get("creator_funded", {}):
        reasons[wallet] = "funded directly by the creator"
    for wallet, role in token["insiders"].items():
        reasons[wallet] = role
    return reasons


def qualifying_sells(token, rows, excluded, sol_usd):
    """Sells that meet every rule, one entry per seller and transaction."""
    price, scale = token["price_T"], 10 ** token["decimals"]
    sells = []
    if not price:
        return sells
    for row in rows:
        if trades_both_ways(row):
            continue
        fell = any(c and c[1][1] < c[1][0] and c[0][1] > c[0][0] for c in (pool_change(row, p) for p in token["pools"]))
        if not fell:
            continue
        for wallet, moves in row["wallets"].items():
            sold, got = -int(moves.get("token", 0)), usd(moves, sol_usd)
            if sold <= 0 or got < MIN_NOTIONAL_USD or wallet in excluded:
                continue
            ratio = got / (sold / scale) / price
            if ratio >= MIN_PRICE_RATIO:
                sells.append({"signature": row["signature"], "time": row["time"], "wallet": wallet,
                              "usd": round(got, 2), "price_ratio": round(ratio, 4)})
    return sells


def withdrawals(token, rows, sol_usd):
    """Transactions that took 90% or more of one pool's SOL or dollar coin.

    The pool must have held enough for one qualifying sell. Emptied pools still see moves of a few
    lamports that pass 90%, and those say nothing about when the money left.
    A move that lands in another pool of the same token is a migration, not a withdrawal.
    """
    found = []
    for row in rows:
        for pool in token["pools"]:
            change = pool_change(row, pool)
            if not change:
                continue
            (token_before, token_after), (before, after) = change
            unit = sol_usd / 1e9 if pool["quote"] == "SOL" else 1e-6
            if before * unit < MIN_NOTIONAL_USD or (before - after) / before < WITHDRAWAL_SHARE:
                continue
            moved_on = sum(max(0, int(row["vaults"][p["quote_vault"]][1]) - int(row["vaults"][p["quote_vault"]][0]))
                           for p in token["pools"] if p is not pool and p["quote_vault"] in row["vaults"])
            if moved_on >= (before - after) / 2:
                continue
            found.append({"signature": row["signature"], "time": row["time"], "pool": pool["address"], "before_usd": round(before * unit, 2),
                          "removed_usd": round((before - after) * unit, 2), "share": round((before - after) / before, 6),
                          "kind": "both sides removed" if token_after < token_before else "drained by a sale"})
    return found


def contract_blocks(state, frozen_holders=(), hook_rejections=()):
    """Contract states that stop a holder from selling. Authorities alone are never here."""
    blocks = []
    if state and state["non_transferable"]:
        blocks.append("NonTransferable")
    if frozen_holders:
        blocks.append("holder account frozen")
    if state and state["transfer_fee_bps"] >= MAX_TRANSFER_FEE_BPS:
        blocks.append(f"transfer fee {state['transfer_fee_bps']} bps")
    if state and state["transfer_hook_program"] and hook_rejections:
        blocks.append("TransferHook rejected a transfer")
    return blocks


def risk_flags(state):
    """Shown next to a token, never used as a label. USDT and PYUSD carry some of these too."""
    names = {"freeze_authority": "freezeAuthority", "permanent_delegate": "PermanentDelegate", "mint_authority": "mintAuthority"}
    return [label for key, label in names.items() if state and state[key]]


def judge(sells, drains, blocks, complete):
    """healthy, trapped or unknown for one window, with the reason."""
    wallets = {s["wallet"] for s in sells}
    if len(wallets) >= MIN_WALLETS:
        return "healthy", f"{len(wallets)} independent wallets sold"
    if not complete:
        return "unknown", "scan incomplete"
    if sells:
        return "unknown", f"only {len(wallets)} independent wallet{'s' if len(wallets) > 1 else ''} sold"
    if drains or blocks:
        return "trapped", "liquidity withdrawal" if drains else "contract block"
    return "unknown", "no qualifying sell and no trap evidence"


def quote_reserves_usd(token, reading):
    """SOL and dollar coins in all tracked pools at one reading ("at_T" or "at_C60")."""
    return sum(p[reading]["quote_usd"] for p in token["pools"] if p[reading])


def is_evidence(drain, token, reading):
    """A withdrawal explains a trap only if the token's pools, all of them together, are still 90% below
    what that one pool held. Emptying a small side pool, or a pool that was refilled, explains nothing."""
    return quote_reserves_usd(token, reading) <= (1 - WITHDRAWAL_SHARE) * drain["before_usd"]


def pre_label(token, sol_usd):
    """The pre-window's label before the outcome window has been read."""
    return window_label({**token, "windows": {**token["windows"], "outcome": {"rows": []}}}, "pre", sol_usd)["label"]


def window_label(token, name, sol_usd):
    """Label one window. Trap evidence may predate the window if the pool never refilled."""
    window = token["windows"][name]
    rows = window["rows"]
    excluded = exclusions(token, token["windows"]["pre"]["rows"] + token["windows"]["outcome"]["rows"] + token["drain_rows"])
    sells = qualifying_sells(token, rows, excluded, sol_usd)
    known = {r["signature"]: r for r in token["drain_rows"] + token["windows"]["pre"]["rows"] + rows if r["time"] <= window["end"]}
    late = name == "outcome"
    drains = [d for d in withdrawals(token, known.values(), sol_usd)
              if is_evidence(d, token, "at_C60" if late else "at_T")]
    blocks = contract_blocks(token["mint_state_C60" if late else "mint_state_T"],
                             token["frozen_holders"] if late else (), token["hook_rejections"] if late else ())
    label, reason = judge(sells, drains, blocks, window["complete"])
    if window.get("skipped"):
        reason = "not read, the pre-window was already unknown"
    return {"label": label, "reason": reason, "sells": sells, "withdrawals": drains, "contract_blocks": blocks,
            "excluded_wallets": len(excluded), "inspected": len(rows) + window.get("idle", 0), "successful_transactions": window["successful"]}


def live_at_T(token, pre):
    """True when a collapse was still ahead at T: the pools could pay for one qualifying sell, and no
    withdrawal before T had already emptied them. `pre` is the token's pre-window label."""
    return quote_reserves_usd(token, "at_T") >= MIN_NOTIONAL_USD and not pre["withdrawals"]


def cohort(pre, outcome, live):
    """A and B are never merged. Tokens with an unknown window belong to neither.

    Three sells early in the hour make a token healthy even if its pool was emptied before T. Anyone
    reading the reserves at T can see that, so such a token is no collapse to foresee and stays out of B."""
    if (pre, outcome) == ("healthy", "trapped"):
        return "B_prospective_collapse" if live else "drained_before_T"
    return {("trapped", "trapped"): "A_static_trap_at_T",
            ("healthy", "healthy"): "shared_healthy", ("trapped", "healthy"): "recovered"}.get((pre, outcome), "unknown")


def label_token(token, sol_usd):
    pre, outcome = (window_label(token, name, sol_usd) for name in ("pre", "outcome"))
    trapped = [w for w in (pre, outcome) if w["label"] == "trapped"]
    return {"mint": token["mint"], "name": token["name"], "symbol": token["symbol"], "stratum": token["stratum"],
            "pre": pre, "outcome": outcome, "cohort": cohort(pre["label"], outcome["label"], live_at_T(token, pre)),
            "live_at_T": live_at_T(token, pre), "quote_reserves_usd_T": round(quote_reserves_usd(token, "at_T"), 2),
            # exit_check reads the same mint bytes at T, so these tokens stay out of its headline numbers
            "mint_state_only": bool(trapped) and any(not w["withdrawals"] for w in trapped),
            "risk_flags": risk_flags(token["mint_state_T"])}
