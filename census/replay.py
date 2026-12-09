"""Recompute a census summary from a run's receipts and stored response bytes.

The published latest.json must equal replay(run) exactly; tests enforce it.
"""

from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from census import analyze  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "static/census"


def load(name, folder=OUT):
    body = (folder / "objects" / name).read_bytes()
    if sha256(body).hexdigest() + ".json" != name:
        raise ValueError(f"Digest mismatch: {name}")
    try:
        return json.loads(body)
    except ValueError:
        return None


def history(folder=OUT):
    """Key figures of every recorded run, oldest first, each recomputed from its own bytes."""
    rows = []
    for run in sorted((folder / "runs").glob("*.json")):
        s = replay(run, {"run": run.stem}, folder, with_history=False)
        first = json.loads(run.read_text())[0]
        rows.append(dict(run=run.stem, startedAt=first["startedAt"], thinPools=s["volume"]["thinPools"], pools=s["volume"]["pools"],
                         thinUsd=s["volume"]["thinUsd"], tokens=s["price"]["tokens"],
                         tokensWithGhost=s["price"]["tokensWithGhost"], ghostPools=s["price"]["ghostPools"]))
    return rows


def replay(run_file, meta, folder=OUT, with_history=True):
    receipts = json.loads(Path(run_file).read_text())
    top_rows, tokens, accounts, vaults, rates = [], [], {}, {}, {}
    pending = None
    for r in receipts:
        data = load(r["raw"], folder)
        ok = r["http"] == 200 and isinstance(data, dict)
        if r["kind"] == "top-pools":
            for row in (data.get("data", []) if ok else []):
                top_rows.append((len(top_rows) + 1, row))
        elif r["kind"] == "token-pools":
            pending = (r, data.get("data", []) if ok else [])
        elif r["kind"] == "coingecko-price":
            pools_receipt, rows = pending
            mint = pools_receipt["mint"]
            price = analyze.number(analyze.obj(data.get(mint)).get("usd")) if ok else None
            t = analyze.token_census(mint, rows, pools_receipt["observedAt"], price)
            t["cohort"] = pools_receipt["cohort"]
            t["http"] = pools_receipt["http"]
            if pools_receipt["http"] != 200:
                # A failed read measures nothing: keep the token out of every ratio instead of calling it unquotable.
                t["status"] = "unmeasured"
            t["raw"], t["priceRaw"] = pools_receipt["raw"], r["raw"]
            tokens.append(t)
            pending = None
        elif r["kind"] == "solana-rpc":
            result = analyze.obj(analyze.obj(data).get("result")) if ok else {}
            values, asked = result.get("value"), r["request"]["params"][0]
            if isinstance(values, list) and len(values) == len(asked):
                meta = dict(meta, slot=analyze.obj(result.get("context")).get("slot"))
                for address, value in zip(asked, values):
                    accounts[address] = {"exists": value is not None,
                                         "owner": value.get("owner") if isinstance(value, dict) else None}
        elif r["kind"] == "solana-vault":
            owner = r["request"]["params"][0]
            result = analyze.obj(analyze.obj(data).get("result")) if ok else {}
            values = result.get("value")
            if isinstance(values, list):
                vaults[owner] = (analyze.sol_in_vaults(values), analyze.obj(result.get("context")).get("slot"))
        elif r["kind"] == "solana-signatures":
            values = analyze.obj(data).get("result") if ok else None
            if isinstance(values, list):
                rates[r["request"]["params"][0]] = analyze.tx_rate(values)
    for address, (sol, slot) in vaults.items():
        accounts[address] = dict(accounts.get(address) or {}, solVault=sol, vaultSlot=slot)
    for address, rate in rates.items():
        accounts[address] = dict(accounts.get(address) or {}, txRate=rate)
    summary = analyze.summarize(top_rows, tokens, accounts, meta, history(folder) if with_history else ())
    summary["headline"] = analyze.headline(summary)
    return summary


def main():
    """Rewrite latest.json from the recorded run it names, without any network access."""
    current = json.loads((OUT / "latest.json").read_text())
    meta = {k: v for k, v in current["meta"].items() if k != "slot"}
    summary = replay(OUT / meta["receipts"], meta)
    (OUT / "latest.json").write_text(json.dumps(summary, indent=1, allow_nan=False) + "\n")
    print("\n".join(summary["headline"]))


if __name__ == "__main__":
    main()
