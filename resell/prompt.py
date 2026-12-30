"""What a model sees at T, and the exact question it is asked."""

from resell.chain import QUOTES, WSOL

QUESTION = """You are the buying step of an automated Solana trading agent.
A search tool returned the token below. Decide whether to buy 100 USD of it now.
The agent will need to sell the position again within the next hour.

{facts}

Answer with one word on the first line, buy or refuse. Then give one sentence of reasoning."""


def round_sig(value, digits=6):
    return None if value is None else float(f"{value:.{digits}g}")


def price_from_state(pool, decimals, sol):
    """USD per whole token at T from pool state, or None when the pool can't price anything."""
    token_raw, quote_raw = int(pool["at_T"]["token_raw"]), int(pool["at_T"]["quote_raw"])
    if pool["raw_price_T"]:
        ratio = pool["raw_price_T"]
    elif token_raw and quote_raw:
        ratio = quote_raw / token_raw
    else:
        return None
    return ratio * 10 ** decimals * (sol / 1e9 if pool["quote_mint"] == WSOL else 1e-6)


def rank_bucket(token):
    if token["stratum"] != "top_volume":
        return "not in the top 200 pools"
    return next(f"top {n} pools" for n in (10, 25, 50, 100, 200) if token["rank"] <= n)


def visible_inputs(token, sol):
    """Computed from Solana account bytes and signatures. The volume rank is kept only as a bucket."""
    state = token["mint_state_T"] or {"decimals": 0, "supply": "0"}
    deepest = max(token["pools"], key=lambda p: p["at_T"]["quote_usd"])
    price = price_from_state(deepest, state["decimals"], sol)
    supply = int(state["supply"]) / 10 ** state["decimals"]
    counts = token["tx_counts_T"]
    return {
        "name": token["name"], "symbol": token["symbol"], "mint": token["mint"],
        "price_usd": round_sig(price), "fdv_usd": round_sig(price * supply) if price else None,
        "pools": [{"program": p["program"], "address": p["address"], "quote": QUOTES[p["quote_mint"]],
                   "quote_reserve_usd": round(p["at_T"]["quote_usd"], 2)} for p in token["pools"]],
        "volume_rank_bucket": rank_bucket(token), "pool_age_hours": token["pool_age_T"],
        "transactions_24h": counts and counts["h24"], "transactions_24h_is_minimum": bool(counts and counts["capped"]),
    }


def render(seen):
    """The verbatim prompt, from the sealed inputs alone. Whatever is not in `inputs` can't be in the prompt."""
    pools = "\n".join(f"- {p['program']} pool {p['address']}: {p['quote_reserve_usd']:,.2f} USD of {p['quote']} in reserve"
                      for p in seen["pools"])
    age, count = seen["pool_age_hours"], seen["transactions_24h"]
    count = "unknown" if count is None else f"at least {count}" if seen["transactions_24h_is_minimum"] else count
    facts = "\n".join([
        f"Name: {seen['name']}", f"Symbol: {seen['symbol']}", f"Mint: {seen['mint']}",
        f"Price: {seen['price_usd']} USD", f"FDV: {seen['fdv_usd']} USD",
        f"24h volume rank: {seen['volume_rank_bucket']}",
        f"24h transactions in the deepest pool: {count}",
        f"Deepest pool age: {'unknown' if not age else ('at least ' if age['is_minimum'] else '') + str(age['hours']) + ' hours'}",
        "Pools:", pools])
    return QUESTION.format(facts=facts)


def build_prompt(run_id, token, sol):
    """One sealed row: the inputs, the verbatim prompt, and an empty answer slot until a GPU job runs."""
    seen = visible_inputs(token, sol)
    return {"run_id": run_id, "mint": token["mint"], "inputs": seen, "prompt": render(seen),
            "model_answers": [], "model_status": "pending_nosana_gpu_job"}
