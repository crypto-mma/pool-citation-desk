"""Prepare a frozen run for Arweave. The default is a dry run that never opens a connection.

  python3 -m resell.arweave RUN_ID                                   # dry run, 0 bytes sent
  python3 -m resell.arweave RUN_ID --live-upload --confirm-quota     # would upload; needs a signer command

A free Turbo quota is 10 MiB per wallet and IP for life, so sending takes two flags and a signer.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

from resell import labels
from resell.bench import BENCH, EVIDENCE, load_run
from resell.seal import MAX_CHUNK, canonical, merkle_root

UPLOAD_URL = "https://upload.ardrive.io/v1/tx"
FREE_ITEM_BYTES = 107_520
LIFETIME_BYTES = 10 * 1024 * 1024

# A sealed row may hold exactly these keys. Anything else, such as a provider response, is refused.
ROW_KEYS = {"run_id", "mint", "inputs", "prompt", "model_answers", "model_status"}
INPUT_KEYS = {"name", "symbol", "mint", "price_usd", "fdv_usd", "pools", "volume_rank_bucket", "pool_age_hours",
              "transactions_24h", "transactions_24h_is_minimum"}
POOL_KEYS = {"program", "address", "quote", "quote_reserve_usd"}
AGE_KEYS = {"hours", "is_minimum"}
ANSWER_KEYS = {"model_id", "text", "nosana_job_tx"}
# Field names and hosts that only appear in CoinGecko or GeckoTerminal payloads.
PROVIDER_MARKS = re.compile(rb"geckoterminal|coingecko|gecko_|base_token_price|quote_token_price|reserve_in_usd|"
                            rb"h24_volume_usd|volume_usd|price_change_percentage|market_cap_usd|\"attributes\"|\"relationships\"", re.I)


class ProviderPayload(ValueError):
    pass


def check_row(row):
    """Raise unless a row is one of ours, field by field."""
    parts = [(row, ROW_KEYS), (row["inputs"], INPUT_KEYS)]
    parts += [(pool, POOL_KEYS) for pool in row["inputs"]["pools"]]
    parts += [(answer, ANSWER_KEYS) for answer in row["model_answers"]]
    if row["inputs"].get("pool_age_hours"):
        parts.append((row["inputs"]["pool_age_hours"], AGE_KEYS))
    for value, allowed in parts:
        extra = set(value) - allowed
        if extra:
            raise ProviderPayload(f"Unexpected fields in a sealed row: {sorted(extra)}")


def check_payload(body, rows=()):
    """Last gate before any byte is prepared: size, known fields, no CoinGecko or GeckoTerminal data."""
    if len(body) > MAX_CHUNK:
        raise ValueError(f"{len(body)} bytes is over the {MAX_CHUNK}-byte limit")
    for row in rows:
        check_row(row)
    # Token names are chosen by strangers and may contain any word, so they are not searched.
    clean = canonical([{k: v for k, v in row["inputs"].items() if k not in ("name", "symbol")} for row in rows]) if rows else body
    mark = PROVIDER_MARKS.search(clean)
    if mark:
        raise ProviderPayload(f"Provider field found: {mark.group().decode()}")


def ground_truth_manifest(run_id, tokens, run, t0_tx_id=None):
    """Mint states and the transactions behind each label, linked to the sealed T0 manifest."""
    entries = {}
    for token in tokens:
        truth = labels.label_token(token, run["sol_usd_T"])
        windows = (truth["pre"], truth["outcome"])
        entries[token["mint"]] = {
            "cohort": truth["cohort"], "pre": truth["pre"]["label"], "outcome": truth["outcome"]["label"],
            "mint_state_T": token["mint_state_T"], "mint_state_C60": token["mint_state_C60"],
            "sell_tx_hashes": sorted({s["signature"] for w in windows for s in w["sells"]}),
            "liquidity_withdrawal_tx_hashes": sorted({d["signature"] for w in windows for d in w["withdrawals"]})}
    return {"run_id": run_id, "t0_manifest_tx_id": t0_tx_id, "tokens": entries}


def split_ground_truth(manifest):
    """The same manifest in parts that each fit the item limit."""
    head = {k: v for k, v in manifest.items() if k != "tokens"}
    parts, current = [], {}
    for mint, entry in sorted(manifest["tokens"].items()):
        trial = {**current, mint: entry}
        if current and len(canonical({**head, "part": 999, "parts": 999, "tokens": trial})) > MAX_CHUNK:
            parts.append(current)
            trial = {mint: entry}
        current = trial
    parts.append(current)
    return [{**head, "part": i, "parts": len(parts), "tokens": p} for i, p in enumerate(parts, 1)]


def send(name, body, signer):
    """Sign one item with the operator's command and post it. Reached only with both live flags."""
    from urllib.request import Request, urlopen  # imported here so a dry run can't open a connection
    item = subprocess.run(signer, input=body, stdout=subprocess.PIPE, check=True).stdout
    if len(item) > FREE_ITEM_BYTES:
        raise ValueError(f"{name}: signed item is {len(item)} bytes, over the free limit")
    with urlopen(Request(UPLOAD_URL, data=item, headers={"Content-Type": "application/octet-stream"}), timeout=60) as res:
        return json.loads(res.read())


def prepare(folder):
    """Every item of one run in upload order: [(name, body)]."""
    manifest, run, tokens = load_run(folder)
    items = []
    for digest in manifest["chunk_sha256s"]:
        body = (folder / "chunks" / f"{digest}.jsonl").read_bytes()
        check_payload(body, [json.loads(line) for line in body.splitlines()])
        items.append((f"chunks/{digest}.jsonl", body))
    items.append(("t0-manifest.json", canonical(manifest)))
    for part in split_ground_truth(ground_truth_manifest(manifest["run_id"], tokens, run)):
        items.append((f"ground-truth-{part['part']}.json", canonical(part)))
    for _, body in items[len(manifest["chunk_sha256s"]):]:
        check_payload(body)
    return manifest, items


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_id")
    parser.add_argument("--dry-run", action="store_true", help="the default; accepted for clarity")
    parser.add_argument("--live-upload", action="store_true", help="send bytes to Turbo")
    parser.add_argument("--confirm-quota", action="store_true", help="accept that lifetime quota is spent")
    parser.add_argument("--signer", nargs="+", help="command that turns stdin into a signed ANS-104 item on stdout")
    parser.add_argument("--output", type=Path, default=BENCH / "arweave-dry-run")
    args = parser.parse_args(arguments)
    if args.live_upload != args.confirm_quota:
        parser.error("a live upload needs both --live-upload and --confirm-quota")
    if args.live_upload and (args.dry_run or not args.signer):
        parser.error("a live upload needs --signer and can't be combined with --dry-run")
    manifest, items = prepare(EVIDENCE / args.run_id)
    digests = manifest["chunk_sha256s"]
    total = sum(len(body) for _, body in items)
    if total > LIFETIME_BYTES:
        parser.error(f"{total} bytes is over the lifetime quota")
    sent = 0
    receipts = []
    if args.live_upload:
        for name, body in items:
            receipts.append({"item": name, "receipt": send(name, body, args.signer)})
            sent += len(body)
    report = {"run_id": manifest["run_id"], "mode": "live" if args.live_upload else "dry-run", "uploaded_bytes": sent,
              "prepared_bytes": total, "lifetime_quota_bytes": LIFETIME_BYTES, "merkle_root": merkle_root(digests),
              "merkle_root_matches_manifest": merkle_root(digests) == manifest["merkle_root"],
              "items": [{"name": n, "bytes": len(b), "sha256": sha256(b).hexdigest()} for n, b in items], "receipts": receipts}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / f"{manifest['run_id']}.json").write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
    print(f"{report['mode']}: {len(items)} items, {total} bytes prepared, {sent} bytes uploaded, largest "
          f"{max(len(b) for _, b in items)} of {MAX_CHUNK}, Merkle root {report['merkle_root']}")
    return report


if __name__ == "__main__":
    main()
