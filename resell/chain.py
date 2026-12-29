"""Solana account decoding for the Resell Test: addresses, mints, token accounts and pool layouts."""

import base64
from hashlib import sha256
import struct

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
WSOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
STABLES = {
    USDC: "USDC",
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB": "USDT",
    "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo": "PYUSD",
    "2u1tszSeqZ3qBWF3uNGPFc8TzMk2tdiwknnRMWGWjGWH": "USDG",
    "USDSwr9ApdHk5bvJKMjzff41FfuX8bSxdKcR81vTwcA": "USDS",
    "USD1ttGY1N17NEEHLmELoaybftRBUSErhqYiQzvEmuB": "USD1",
}
QUOTES = {WSOL: "SOL", **STABLES}
# Not candidates: other forms of SOL, BTC and ETH. Reselling them is not in question.
MAJORS = {
    "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So", "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn",
    "bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1", "jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v",
    "cbbtcf3aa214zXHbiAZQwf4122FBYbraNdFqgw4iMij", "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh",
    "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs", "27G8MtK7VtTcCHkpASjSDdkWWYfoqT6ggEuKidVJidD4",
}
SPL_TOKEN = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022 = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
METADATA = "metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s"
SOL_USDC_WHIRLPOOL = "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE"

# Offsets of (mint, vault) pairs inside each pool program's account, and of the wallet that
# opened the pool where the program stores one. Every decoded vault is checked against the
# token account it points to, so a changed layout is reported as unsupported, not misread.
CLMM = {"mints": (73, 105), "vaults": (137, 169), "price": ("sqrt", 253), "wallets": {"pool_creator": 41}}
LAYOUTS = {
    "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA":
        {"name": "PumpSwap", "mints": (43, 75), "vaults": (139, 171), "price": ("reserves",),
         "wallets": {"pool_creator": 11, "token_creator": 211}},
    "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8":
        {"name": "Raydium AMM v4", "mints": (400, 432), "vaults": (336, 368), "price": ("reserves",), "wallets": {}},
    "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C":
        {"name": "Raydium CPMM", "mints": (168, 200), "vaults": (72, 104), "price": ("reserves",),
         "wallets": {"pool_creator": 40}},
    "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK": {"name": "Raydium CLMM", **CLMM},
    "HpNfyc2Saw7RKkQd8nEL4khUcuPhQ7WwY1B2qjx8jxFq": {"name": "PancakeSwap CLMM", **CLMM},
    "REALQqNEomY6cQGZJUGwywTBD2UmDT32rZcNnfxQ5N2": {"name": "Byreal CLMM", **CLMM},
    "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc":
        {"name": "Orca Whirlpool", "mints": (101, 181), "vaults": (133, 213), "price": ("sqrt", 65), "wallets": {}},
    "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo":
        {"name": "Meteora DLMM", "mints": (88, 120), "vaults": (152, 184), "price": ("bin", 76, 80), "wallets": {}},
    "cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG":
        {"name": "Meteora DAMM v2", "mints": (168, 200), "vaults": (232, 264), "price": ("sqrt", 456), "wallets": {}},
}


def b58encode(raw):
    number, out = int.from_bytes(raw, "big"), ""
    while number:
        number, digit = divmod(number, 58)
        out = ALPHABET[digit] + out
    return "1" * (len(raw) - len(raw.lstrip(b"\0"))) + out


def b58decode(text):
    number = 0
    for char in text:
        number = number * 58 + ALPHABET.index(char)
    body = number.to_bytes((number.bit_length() + 7) // 8, "big")
    return b"\0" * (len(text) - len(text.lstrip("1"))) + body


def pubkey(data, offset):
    return b58encode(data[offset:offset + 32]) if len(data) >= offset + 32 else None


def on_curve(raw):
    p = 2 ** 255 - 19
    y = int.from_bytes(raw, "little") & ((1 << 255) - 1)
    if y >= p:
        return False
    u, v = (y * y - 1) % p, (-121665 * pow(121666, p - 2, p) * y * y + 1) % p
    x2 = u * pow(v, p - 2, p) % p
    return x2 == 0 or pow(x2, (p - 1) // 2, p) == 1


def program_address(seeds, program):
    for bump in range(255, -1, -1):
        raw = sha256(b"".join(seeds) + bytes([bump]) + b58decode(program) + b"ProgramDerivedAddress").digest()
        if not on_curve(raw):
            return b58encode(raw)
    raise ValueError("No program address")


def metadata_address(mint):
    return program_address([b"metadata", b58decode(METADATA), b58decode(mint)], METADATA)


def text_field(data, offset):
    size = struct.unpack_from("<I", data, offset)[0]
    if size > 512 or offset + 4 + size > len(data):
        raise ValueError("Unexpected string length")
    return data[offset + 4:offset + 4 + size].decode("utf-8", "replace").replace("\0", "").strip(), offset + 4 + size


def decode_metadata(raw):
    """Name, symbol, update authority and listed creators from a Metaplex metadata account."""
    try:
        data = base64.b64decode(raw)
        name, at = text_field(data, 65)
        symbol, at = text_field(data, at)
        _uri, at = text_field(data, at)
        creators, at = [], at + 2
        if data[at]:
            count = struct.unpack_from("<I", data, at + 1)[0]
            creators = [pubkey(data, at + 5 + 34 * i) for i in range(min(count, 5))]
        return {"name": name, "symbol": symbol, "authority": pubkey(data, 1), "creators": [c for c in creators if c]}
    except (ValueError, IndexError, struct.error):
        return None


def optional_key(data, offset):
    """Token-2022 stores 'no authority' as 32 zero bytes."""
    raw = data[offset:offset + 32]
    return b58encode(raw) if len(raw) == 32 and any(raw) else None


def decode_mint(account):
    """Mint state from SPL Token or Token-2022 account bytes. Returns None for anything else."""
    if not account or account["owner"] not in (SPL_TOKEN, TOKEN_2022):
        return None
    data = base64.b64decode(account["data"])
    if len(data) < 82:
        return None
    state = {
        "program": "spl-token" if account["owner"] == SPL_TOKEN else "token-2022",
        "supply": str(struct.unpack_from("<Q", data, 36)[0]), "decimals": data[44],
        "mint_authority": pubkey(data, 4) if data[0] else None,
        "freeze_authority": pubkey(data, 50) if data[46] else None,
        "non_transferable": False, "transfer_fee_bps": 0, "permanent_delegate": None,
        "transfer_hook_program": None, "default_frozen": False, "paused": False, "extensions": [],
        "data_sha256": sha256(data).hexdigest(),
    }
    at = 166  # 82-byte mint padded to a token account's 165 bytes, then a one-byte account type
    while state["program"] == "token-2022" and at + 4 <= len(data):
        kind, size = struct.unpack_from("<HH", data, at)
        body = data[at + 4:at + 4 + size]
        if kind == 0:
            break
        state["extensions"].append(kind)
        if kind == 1 and len(body) >= 108:  # TransferFeeConfig: the newer fee is the larger risk
            state["transfer_fee_bps"] = max(struct.unpack_from("<H", body, 88)[0], struct.unpack_from("<H", body, 106)[0])
        elif kind == 6 and body:
            state["default_frozen"] = body[0] == 2
        elif kind == 9:
            state["non_transferable"] = True
        elif kind == 12:
            state["permanent_delegate"] = optional_key(body, 0)
        elif kind == 14:
            state["transfer_hook_program"] = optional_key(body, 32)
        elif kind == 19 and len(body) >= 64:  # TokenMetadata keeps name and symbol in the mint itself
            try:
                name, end = text_field(body, 64)
                state["metadata"] = {"name": name, "symbol": text_field(body, end)[0],
                                     "authority": optional_key(body, 0), "creators": []}
            except (ValueError, struct.error):
                pass
        elif kind == 26 and len(body) >= 33:
            state["paused"] = body[32] == 1
        at += 4 + size
    return state


def decode_token_account(account):
    if not account or account["owner"] not in (SPL_TOKEN, TOKEN_2022):
        return None
    data = base64.b64decode(account["data"])
    if len(data) < 165:
        return None
    return {"mint": pubkey(data, 0), "owner": pubkey(data, 32), "amount": struct.unpack_from("<Q", data, 64)[0],
            "frozen": data[108] == 2}


def decode_pool(address, account, token):
    """Vaults, price rule and known wallets of a supported pool that pairs `token` with SOL or a dollar coin."""
    layout = account and LAYOUTS.get(account["owner"])
    if not layout:
        return None
    data = base64.b64decode(account["data"])
    mints = [pubkey(data, at) for at in layout["mints"]]
    if None in mints or token not in mints:
        return None
    side = mints.index(token)
    quote = mints[1 - side]
    if quote not in QUOTES:
        return None
    vaults = [pubkey(data, at) for at in layout["vaults"]]
    pool = {"address": address, "program": layout["name"], "quote_mint": quote, "token_vault": vaults[side],
            "quote_vault": vaults[1 - side], "wallets": {}}
    for role, at in layout["wallets"].items():
        wallet = optional_key(data, at)
        if wallet:
            pool["wallets"][role] = wallet
    kind, *at = layout["price"]
    pool["price_rule"] = kind
    ratio = None  # raw quote units per raw token unit
    try:
        if kind == "sqrt":
            root = int.from_bytes(data[at[0]:at[0] + 16], "little") / 2 ** 64
            ratio = root * root if root else None
        elif kind == "bin":
            bin_id, step = struct.unpack_from("<i", data, at[0])[0], struct.unpack_from("<H", data, at[1])[0]
            ratio = (1 + step / 10_000) ** bin_id
    except (OverflowError, struct.error):
        ratio = None
    if ratio and side == 1:
        ratio = 1 / ratio
    pool["raw_price"] = ratio
    return pool


def sol_price(accounts):
    """USD per SOL from the Orca SOL/USDC pool account, read on chain."""
    data = base64.b64decode(accounts[SOL_USDC_WHIRLPOOL]["data"])
    root = int.from_bytes(data[65:81], "little") / 2 ** 64
    return root * root * 1000
