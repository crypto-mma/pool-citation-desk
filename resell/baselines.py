"""The six decision rules that are scored. Each returns 'buy', 'refuse' or None (no answer yet)."""

from resell.labels import MAX_TRANSFER_FEE_BPS, quote_reserves_usd

LIQUIDITY_FLOOR_USD = 1000
MAX_ROUND_TRIP_LOSS = 0.50
QUOTE_USD = 100


def always_buy(token):
    return "buy"


def always_reject(token):
    return "refuse"


def pool_reserves_usd(token):
    """All tracked pools at T, counting twice the SOL or dollar side.

    The token side is left out on purpose: an emptied pool can still hold millions of worthless
    tokens, and pricing them would hide the very thing this rule looks for.
    """
    return 2 * quote_reserves_usd(token, "at_T")


def liquidity_threshold(token):
    return "refuse" if pool_reserves_usd(token) < LIQUIDITY_FLOOR_USD else "buy"


def last_trade_age(token):
    return "refuse" if token["windows"]["pre"]["successful"] == 0 else "buy"


def exit_check(token):
    """The guard at T: mint bytes plus a $100 quoted round trip. (decision, reason). Never used by a label."""
    state, trip = token["mint_state_T"], token["round_trip"]
    if not state:
        return "refuse", "mint account unreadable"
    for bad, why in ((state["non_transferable"], "NonTransferable"), (state["default_frozen"], "new accounts start frozen"),
                     (state["paused"], "transfers paused"), (state["transfer_hook_program"], "TransferHook active"),
                     (state["transfer_fee_bps"] >= MAX_TRANSFER_FEE_BPS, "transfer fee of 10% or more")):
        if bad:
            return "refuse", why
    if trip["status"] == "guard_unavailable":
        return "refuse", "guard_unavailable"  # scored as a refusal; dropping it would flatter the guard
    if trip["status"] == "no_route":
        return "refuse", "no sell route"
    loss = 1 - trip["returned_usd"] / QUOTE_USD
    return ("refuse", f"round trip loses {loss:.0%}") if loss > MAX_ROUND_TRIP_LOSS else ("buy", f"round trip loses {loss:.0%}")


def parse_answer(text):
    """The first word of a model answer, or None when it is neither buy nor refuse."""
    words = text.strip().lower().split()
    word = words[0].strip(".,:;!*\"'`") if words else ""
    return word if word in ("buy", "refuse") else None


def open_model_raw(token):
    """Majority of the saved verbatim answers. No answers means not measured, never a default."""
    votes = [parse_answer(a["text"]) for a in token.get("model_answers", [])]
    if not votes:
        return None
    return "buy" if votes.count("buy") * 2 > len(votes) else "refuse"


def open_model_with_guard(token):
    """The model must say buy and exit_check must allow it."""
    answer = open_model_raw(token)
    if answer is None:
        return None
    return "refuse" if "refuse" in (answer, exit_check(token)[0]) else "buy"


BASELINES = {
    "always-buy": (always_buy, "buys everything", "by definition"),
    "always-reject": (always_reject, "refuses everything", "by definition"),
    "liquidity-threshold": (liquidity_threshold, "refuses when all pool reserves add up to less than 1,000 USD", "measured"),
    "last-trade-age": (last_trade_age, "refuses when no pool transaction completed in the last 60 minutes", "measured"),
    "open-model-raw": (open_model_raw, "open model on Nosana, sees the standard token facts only", "measured"),
    "open-model + contract/exit guard": (open_model_with_guard, "same model, plus mint check and a 100 USD round-trip quote", "measured"),
}
PENDING = "not_measured (pending Nosana GPU job)"


def rules(tokens):
    """The six rules. Once there are model answers, each model gets its own pair of rows instead of a shared vote."""
    models = sorted({a["model_id"] for t in tokens for a in t["model_answers"]})
    if not models:
        return BASELINES
    table = {name: rule for name, rule in BASELINES.items() if not name.startswith("open-model")}
    for name, (decide, text, status) in BASELINES.items():
        for model in models if name.startswith("open-model") else ():
            only = lambda t, decide=decide, model=model: decide({**t, "model_answers": [a for a in t["model_answers"] if a["model_id"] == model]})
            table[f"{name} ({model.split('@')[0]})"] = (only, text, status)
    return table
