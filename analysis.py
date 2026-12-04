"""Pool comparisons built from the GeckoTerminal JSON:API response."""

from datetime import datetime
import math

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
BASE = "https://api.geckoterminal.com/api/v2/networks/solana"
DEMO_BASE = "https://api.coingecko.com/api/v3/onchain/networks/solana"


def base58_size(text):
    if not isinstance(text, str) or not 1 <= len(text) <= 88:
        return 0
    value = 0
    for ch in text:
        if ch not in ALPHABET:
            return 0
        value = value * 58 + ALPHABET.index(ch)
    return len(text) - len(text.lstrip("1")) + (value.bit_length() + 7) // 8


def obj(value):
    return value if isinstance(value, dict) else {}


def number(value):
    if type(value) not in (float, int, str):
        return None
    try:
        n = float(value)
    except (ValueError, OverflowError):
        return None
    return n if math.isfinite(n) and n >= 0 else None


def relation(row, key):
    rel = obj(obj(row.get("relationships")).get(key))
    value = obj(rel.get("data")).get("id")
    if not isinstance(value, str):
        return None
    if key == "dex":
        return value or None
    if value.startswith("solana_") and base58_size(value[7:]) == 32:
        return value[7:]
    return None


def pool(row, mint, index, observed):
    row = obj(row)
    attr = obj(row.get("attributes"))
    address = attr.get("address")
    base, quote = relation(row, "base_token"), relation(row, "quote_token")
    if base58_size(address) != 32 or not base or not quote or mint not in (base, quote):
        return None
    side = "base" if mint == base else "quote"
    h24 = obj(obj(attr.get("transactions")).get("h24"))
    buys, sells = (number(h24.get(k)) for k in ("buys", "sells"))
    count = (
        int(buys + sells)
        if buys is not None and sells is not None and buys.is_integer() and sells.is_integer()
        else None
    )
    volume = number(obj(attr.get("volume_usd")).get("h24"))
    reserve = number(attr.get("reserve_in_usd"))
    checks = [(count, 1), (volume, 100), (reserve, 1000)]
    eligible = (
        False
        if any(x is not None and x < limit for x, limit in checks)
        else None
        if any(x is None for x, _ in checks)
        else True
    )
    return dict(
        address=address,
        # A language-neutral fallback: the shortened pool address.
        name=str(attr.get("name") or address[:4] + "…" + address[-4:]),
        dex=relation(row, "dex"),
        base=base,
        quote=quote,
        side=side,
        price=number(attr.get(side + "_token_price_usd")),
        count=count,
        buys=buys,
        sells=sells,
        volume=volume,
        reserve=reserve,
        eligible=eligible,
        row=index,
        observed=observed,
    )


def difference(a, b):
    if not a["price"] or b["price"] is None:
        return None
    return abs(b["price"] / a["price"] - 1) * 100


def other_dex(a, b):
    return bool(a["dex"] and b["dex"] and a["dex"] != b["dex"])


def agrees(a, b):
    gap = difference(a, b)
    return (
        a["eligible"] is True
        and b["eligible"] is True
        and other_dex(a, b)
        and gap is not None
        and gap <= 1 + 1e-12
    )


def compare(primary, rows, mint, observed, detail_time, preferred=()):
    a = pool(primary, mint, None, detail_time)
    if not a:
        raise ValueError("unreadable pool address or base/quote mint")
    sample = {}
    for i, row in enumerate(rows, 1):
        p = pool(row, mint, i, observed)
        if p:
            sample.setdefault(p["address"], p)
    a = sample.get(a["address"], a)
    peers = [p for p in sample.values() if p["address"] != a["address"]]
    qualified = [p for p in peers if p["eligible"]]
    close = [p for p in qualified if difference(a, p) is not None and difference(a, p) <= 1 + 1e-12]

    def rank(p):
        same_pair = {a["base"], a["quote"]} == {p["base"], p["quote"]}
        return (
            p["eligible"] is True and bool(p["price"]),
            agrees(a, p),
            bool(p["count"]),
            same_pair,
            other_dex(a, p),
            p["volume"] or 0,
        )

    chosen = [a]
    if preferred:
        chosen.extend(sample[address] for address in preferred)
    elif peers:
        b = max(peers, key=rank)
        chosen.append(b)
        if not a["eligible"] and b["eligible"]:
            alternatives = [p for p in peers if agrees(b, p)]
            if alternatives:
                chosen.append(max(alternatives, key=lambda p: p["volume"] or 0))
    b = chosen[1] if len(chosen) > 1 else None
    confirmed = any(agrees(a, p) for p in peers)
    verdict = (
        "unpriced"
        if not a["price"]
        else "inactive"
        if a["count"] == 0
        else "unknown"
        if a["eligible"] is None
        else "thin"
        if not a["eligible"]
        else "confirmed"
        if confirmed
        else "single"
    )
    return dict(
        mint=mint,
        observed=observed,
        pools=chosen,
        verdict=verdict,
        gap=difference(a, b) if b else None,
        ratio=a["price"] / b["price"] if b and b["price"] and a["price"] is not None else None,
        returned=len(rows),
        eligible=sum(bool(p["eligible"]) for p in sample.values()),
        others=len(qualified),
        within=len(close),
        matched=len(sample),
        sample=list(sample.values()),
        unpricedPeers=sum(difference(a, p) is None for p in qualified),
    )


def instant(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo else None
    except (ValueError, AttributeError, TypeError):
        return None


def latest_trade(rows, mint, as_of):
    cutoff = instant(as_of)
    latest = when = None
    for row in rows:
        attr = obj(obj(row).get("attributes"))
        t = instant(attr.get("block_timestamp"))
        if not t or t > cutoff or (when and t <= when):
            continue
        side = next((k for k in ("from", "to") if attr.get(k + "_token_address") == mint), None)
        if not side:
            continue
        sig = attr.get("tx_hash")
        latest = dict(
            at=attr["block_timestamp"],
            price=number(attr.get("price_" + side + "_in_usd")),
            signature=sig if base58_size(sig) == 64 else None,
            # Receiving the mint is a buy of it; sending it is a sell, whichever side of the pool it is.
            side="buy" if side == "to" else "sell",
            usd=number(attr.get("volume_in_usd")),
        )
        when = t
    return latest
