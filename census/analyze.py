"""Turn one recorded census run into the published Ghost Price Census summary.

Pure functions only: every input is a provider response body that was stored
with a receipt, so the same run always produces the same summary.
"""

from statistics import median

from analysis import number, obj, pool, relation

# A displayed price this far from the token's liquid reference is a "ghost"
# when the pool recorded zero trades in 24 hours. The liquid reference is the
# token's eligible pool (>=1 trade, >=$100 volume, >=$1,000 reserve) with the
# largest reserve.
GHOST_GAP = 5.0
# Reported 24h volume divided by reported trades. Above this, the volume figure is
# implausible (e.g. a lookalike "USDT/USDT" pair reporting ~$1B from 17 trades), so
# the pool can neither serve as a liquid reference nor count as real volume.
IMPLAUSIBLE_AVG_TRADE_USD = 1_000_000
THIN_RESERVE = 1000
# Wrapped SOL and the main USD stablecoins are quote assets, not subjects.
WSOL = "So11111111111111111111111111111111111111112"
# Order-book venues hold no pooled reserve by design, so a zero reserve there is not "thin".
ORDER_BOOK_DEXES = ("manifest", "phoenix", "openbook")
DEX_NAMES = {
    "meteora": "Meteora",
    "meteora-dlmm": "Meteora DLMM",
    "meteora-damm-v2": "Meteora DAMM v2",
    "orca": "Orca",
    "pumpswap": "PumpSwap",
    "raydium": "Raydium",
    "raydium-clmm": "Raydium CLMM",
    "raydium-cpmm": "Raydium CPMM",
    "zerofi": "ZeroFi",
}
QUOTE_MINTS = {
    "So11111111111111111111111111111111111111112",
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
}


def dex_name(slug):
    return DEX_NAMES.get(slug, slug)


def fmt_sol(amount):
    """Format a SOL balance in plain decimal without scientific notation."""
    if amount == 0:
        return "0 SOL"
    if abs(amount) >= 1:
        text = f"{amount:,.4f}".rstrip("0").rstrip(".")
    else:
        text = f"{amount:.9f}".rstrip("0").rstrip(".")
        if text in ("", "0", "-0"):
            text = f"{amount:.12f}".rstrip("0").rstrip(".") or "0"
    return f"{text} SOL"


def sol_in_vaults(values):
    """Sum wrapped-SOL held by token accounts a pool owns (jsonParsed getTokenAccountsByOwner)."""
    total = 0.0
    for value in values:
        info = obj(obj(obj(obj(obj(value).get("account")).get("data")).get("parsed")).get("info"))
        amount = number(obj(info.get("tokenAmount")).get("uiAmountString"))
        if info.get("mint") == WSOL and amount is not None:
            total += amount
    return total


def gap(price, reference):
    if not price or not reference:
        return None
    return (price / reference - 1) * 100


def avg_trade(volume, trades):
    return volume / trades if volume is not None and trades else None


def implausible(volume, trades):
    a = avg_trade(volume, trades)
    return a is not None and a > IMPLAUSIBLE_AVG_TRADE_USD


def top_pool(row, rank):
    """One row of the network-wide top pools list (ranked by 24h volume)."""
    attr = obj(obj(row).get("attributes"))
    h24 = obj(obj(attr.get("transactions")).get("h24"))
    buys, sells = number(h24.get("buys")), number(h24.get("sells"))
    reserve = number(attr.get("reserve_in_usd"))
    volume = number(obj(attr.get("volume_usd")).get("h24"))
    base = relation(obj(row), "base_token")
    return dict(
        rank=rank,
        address=attr.get("address"),
        name=str(attr.get("name") or ""),
        dex=relation(obj(row), "dex"),
        base=base,
        reserve=reserve,
        volume=volume,
        trades=int(buys + sells) if buys is not None and sells is not None else None,
        turnover=volume / reserve if volume is not None and reserve else None,
        implausible=implausible(volume, int(buys + sells) if buys is not None and sells is not None else None),
        orderBook=any(word in (relation(obj(row), "dex") or "") for word in ORDER_BOOK_DEXES),
    )


def is_thin(p):
    return p["reserve"] is not None and p["reserve"] < THIN_RESERVE and not p["orderBook"]


def token_census(mint, rows, observed, aggregate=None):
    """Classify every pool returned for one mint against its most liquid eligible pool."""
    sample = {}
    for index, row in enumerate(rows, 1):
        p = pool(row, mint, index, observed)
        if p and p["price"]:
            sample.setdefault(p["address"], p)
    pools = list(sample.values())
    eligible = [p for p in pools if p["eligible"] is True and not implausible(p["volume"], p["count"])]
    if not eligible:
        return dict(mint=mint, observed=observed, reference=None, pools=len(pools), ghosts=[],
                    status="no-liquid-reference", aggregate=aggregate, aggregateGap=None)
    ref = max(eligible, key=lambda p: (p["reserve"] or 0, p["volume"] or 0))
    ghosts = []
    for p in pools:
        if p is ref:
            continue
        g = gap(p["price"], ref["price"])
        if g is not None and abs(g) >= GHOST_GAP and p["count"] == 0:
            ghosts.append(dict(address=p["address"], name=p["name"], dex=p["dex"], price=p["price"],
                               gap=g, trades=p["count"], volume=p["volume"], reserve=p["reserve"]))
    ghosts.sort(key=lambda x: -abs(x["gap"]))
    symbol = ref["name"].split(" / ")[0] if ref["side"] == "base" else ref["name"].split(" / ")[-1]
    return dict(
        mint=mint,
        symbol=symbol.strip(),
        observed=observed,
        status="ok",
        pools=len(pools),
        eligible=len(eligible),
        reference=dict(address=ref["address"], name=ref["name"], dex=ref["dex"], price=ref["price"],
                       reserve=ref["reserve"], volume=ref["volume"], trades=ref["count"]),
        ghosts=ghosts,
        aggregate=aggregate,
        aggregateGap=gap(aggregate, ref["price"]) if aggregate else None,
    )


def tx_rate(values):
    """Summarize getSignaturesForAddress results: count and the time they span."""
    times = [obj(v).get("blockTime") for v in values if isinstance(obj(v).get("blockTime"), int)]
    if not times:
        return None
    return dict(count=len(values), seconds=max(times) - min(times), newest=max(times))


def cohort_stats(tokens):
    pools = sum(t["pools"] for t in tokens)
    ghosts = sum(len(t["ghosts"]) for t in tokens)
    return dict(tokens=len(tokens), tokensWithGhost=sum(bool(t["ghosts"]) for t in tokens),
                pools=pools, ghostPools=ghosts)


def summarize(top_rows, tokens, accounts, meta, history=()):
    """Build the published summary.

    top_rows: list of (rank, row) from the top-pools pages, sorted by reported 24h USD volume.
    tokens: list of token_census() results, each with a "cohort".
    accounts: {pool address: {"exists", "owner", "solVault"?, "txRate"?}} read from Solana mainnet.
    """
    top = [top_pool(row, rank) for rank, row in top_rows]
    top = [p for p in top if p["address"]]
    priced = [p for p in top if p["volume"] is not None]
    total = sum(p["volume"] for p in priced)
    thin = [p for p in priced if is_thin(p)]
    thin_volume = sum(p["volume"] for p in thin)
    for p in thin:
        p["account"] = accounts.get(p["address"])
    studied = [t for t in tokens if t["status"] == "ok"]
    all_ghosts = [dict(g, mint=t["mint"], symbol=t["symbol"], reference=t["reference"]["price"], cohort=t["cohort"])
                  for t in studied for g in t["ghosts"]]
    all_ghosts.sort(key=lambda g: -abs(g["gap"]))
    for g in all_ghosts:
        g["account"] = accounts.get(g["address"])
    buckets = [("5\u201320%", 5, 20), ("20\u2013100%", 20, 100), ("2\u201310×", 100, 900), ("over 10×", 900, float("inf"))]
    histogram = [dict(label=label, count=sum(lo <= abs(g["gap"]) < hi for g in all_ghosts))
                 for label, lo, hi in buckets]
    listed = [t for t in studied if t["aggregateGap"] is not None]
    ghosted = [t for t in listed if t["ghosts"]]
    # Tokens behind the near-empty pools: does CoinGecko give them an aggregate price at all?
    thin_mints = {p["base"] for p in thin if p["base"]}
    by_mint = {t["mint"]: t for t in tokens}
    thin_tokens = [by_mint[m] for m in thin_mints if m in by_mint]
    leaders = [t for t in tokens if t.get("cohort") == "volume leader" and t["status"] != "unmeasured"]
    unmeasured = [t for t in tokens if t["status"] == "unmeasured"]
    unquotable = [t for t in leaders if t["status"] == "no-liquid-reference"]
    return dict(
        schema=2,
        meta=meta,
        rules=dict(ghostGapPercent=GHOST_GAP, implausibleAvgTradeUsd=IMPLAUSIBLE_AVG_TRADE_USD, thinReserveUsd=THIN_RESERVE, orderBookDexes=list(ORDER_BOOK_DEXES),
                   eligible="at least 1 trade, $100 volume and $1,000 reserve in 24 hours",
                   sort="h24_volume_usd_desc"),
        volume=dict(
            pools=len(priced),
            totalUsd=total,
            thinPools=len(thin),
            thinUsd=thin_volume,
            orderBookPools=sum(p["orderBook"] for p in priced),
            implausible=[dict(rank=p["rank"], name=p["name"], dex=p["dex"], address=p["address"], volume=p["volume"],
                              trades=p["trades"], reserve=p["reserve"]) for p in priced if p["implausible"]],
            worst=sorted(thin, key=lambda p: -(p["volume"] or 0))[:12],
        ),
        price=dict(
            tokens=len(studied),
            skipped=[dict(mint=t["mint"], cohort=t["cohort"], status=t["status"], http=t.get("http"))
                     for t in tokens if t["status"] != "ok"],
            **{k: v for k, v in cohort_stats(studied).items() if k != "tokens"},
            cohorts={c: cohort_stats([t for t in studied if t["cohort"] == c])
                     for c in sorted({t["cohort"] for t in studied})},
            histogram=histogram,
            worst=all_ghosts[:20],
        ),
        aggregate=dict(
            tokens=len(listed),
            within1=sum(abs(t["aggregateGap"]) <= 1 for t in listed),
            medianAbsGap=median(abs(t["aggregateGap"]) for t in listed) if listed else None,
            ghostTokens=len(ghosted),
            ghostTokensWithin1=sum(abs(t["aggregateGap"]) <= 1 for t in ghosted),
            ghostTokensMaxGap=max((abs(t["aggregateGap"]) for t in ghosted), default=None),
            thinTokens=len(thin_tokens),
            thinTokensListed=sum(t["aggregate"] is not None for t in thin_tokens),
        ),
        leaders=dict(
            tokens=len(leaders),
            unquotable=len(unquotable),
            unquotableListed=sum(t["aggregate"] is not None for t in unquotable),
            unmeasured=sum(t.get("cohort") == "volume leader" for t in unmeasured),
        ),
        history=list(history),
        tokens=sorted(studied, key=lambda t: -len(t["ghosts"])),
        top=top,
    )


def headline(summary):
    """Plain-English findings, every number taken from the summary."""
    v, p, a, meta = summary["volume"], summary["price"], summary["aggregate"], summary["meta"]
    lines = []
    if v["pools"]:
        lines.append(
            f"{v['thinPools']} of the top {v['pools']} Solana pools by reported 24h volume hold under "
            f"${THIN_RESERVE:,} of reserve, yet report ${v['thinUsd'] / 1e6:,.1f}M of volume between them. "
            f"Either that volume was priced off near-zero depth or the pools were drained during the day; "
            f"either way it is not a figure to quote."
        )
    proof = next((w for w in v["worst"] if (w.get("account") or {}).get("solVault") is not None), None)
    slot = proof and (proof["account"].get("vaultSlot") or meta.get("slot"))
    if proof and slot:
        lines.append(
            f"On chain, {proof['name']} (reported ${proof['volume'] / 1e6:,.1f}M of 24h volume) held "
            f"{fmt_sol(proof['account']['solVault'])} in its own vault at finalized slot {slot:,}."
        )
    if v["implausible"]:
        w = max(v["implausible"], key=lambda x: x["volume"] or 0)
        tag = f"lookalike non-Latin letters, rank #{w['rank']}" if not w["name"].isascii() else f"rank #{w['rank']}"
        lines.append(
            f"{len(v['implausible'])} top pool{'s report' if len(v['implausible']) != 1 else ' reports'} an average trade "
            f"above ${IMPLAUSIBLE_AVG_TRADE_USD / 1e6:.0f}M. The largest, {w['name']} ({tag}), reports "
            f"${w['volume'] / 1e6:,.0f}M from {w['trades']} trades."
        )
    lead = summary["leaders"]
    if lead["tokens"]:
        lines.append(
            f"{lead['unquotable']} of the {lead['tokens']} tokens leading that ranking have no pool that passes a basic "
            f"activity and depth check (1 trade, $100 volume, $1,000 reserve, average trade under $1M). "
            f"CoinGecko lists an aggregate price "
            f"for {lead['unquotableListed']} of those {lead['unquotable']}."
            + (f" {lead['unmeasured']} more {'was' if lead['unmeasured'] == 1 else 'were'} not readable (provider error) and {'is' if lead['unmeasured'] == 1 else 'are'} left out." if lead.get("unmeasured") else "")
        )
    if p["worst"]:
        w = p["worst"][0]
        times = w["price"] / w["reference"]
        size = f"{times:,.0f}× the liquid price" if times >= 2 else f"{w['gap']:+.0f}% off the liquid price"
        lines.append(
            f"Ghost prices: {p['tokensWithGhost']} of {p['tokens']} quotable tokens have a pool quoting "
            f"{GHOST_GAP:.0f}%+ away from their liquid pool with zero trades in 24h ({p['ghostPools']} pools). "
            f"Worst: a {w['symbol']} pool on {dex_name(w['dex'])} at {size}."
        )
    if a["ghostTokens"]:
        lines.append(
            f"CoinGecko's aggregate price ignored them: for all {a['ghostTokens']} listed tokens with ghost pools "
            f"it stayed within {a['ghostTokensMaxGap']:.1f}% of the liquid pool."
        )
    return lines
