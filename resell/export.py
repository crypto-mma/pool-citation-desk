"""Stage 3: move one finished run from the untracked cache into bench/evidence, reduced and sorted.

  python3 -m resell.export RUN_ID

Only our own reductions of Solana data are written. Pool-list and Jupiter responses stay in the cache.
"""

import gzip
import json
import shutil
import sys

from resell.bench import EVIDENCE
from resell.collect import idle
from resell.rpc import FAST_LISTS
from resell.seal import canonical
from resell.snapshot import CACHE

PART_BYTES = 4_000_000


def lines(rows):
    return b"".join(canonical(r) + b"\n" for r in rows)


def refusals(stats):
    """Per endpoint: answered calls and every kind of refusal."""
    table = {}
    for key, count in sorted(stats.items()):
        source, method, outcome = key.split("|")
        if source == "gave_up" and method == "getSignaturesForAddress":
            # a page the fast endpoint rejects goes to the reference endpoint next, so that call was not lost
            count -= stats.get(f"{FAST_LISTS}|{method}|rpc_error", 0)
        if not count:
            continue
        row = table.setdefault(source, {})
        row[outcome] = row.get(outcome, 0) + count
    return table


def main(run_id):
    source, target = CACHE / "runs" / run_id, EVIDENCE / run_id
    frozen = json.loads((source / "snapshot.json").read_bytes())
    at_t = {t["mint"]: t for t in frozen["tokens"]}
    jobs = [json.loads(p.read_bytes()) for p in sorted((source / "outcome").glob("*.json"))]
    missing = sorted(set(at_t) - {j["mint"] for j in jobs})
    if missing:
        raise SystemExit(f"{len(missing)} tokens have no outcome yet; run collect again: {missing[:5]}")
    transactions, tokens = {}, []
    for job in jobs:
        mint = job["mint"]
        for window in job["windows"].values():
            # transactions that moved nothing can't change a label, so only their number is kept
            read = len(window["rows"])
            window["rows"] = [r for r in window["rows"] if not idle(r)]
            window["idle"] = read - len(window["rows"])
            window["signatures"] = [r["signature"] for r in window["rows"]]
            transactions.update({(mint, r["slot"], r["signature"]): r for r in window.pop("rows")})
        transactions.update({(mint, r["slot"], r["signature"]): r for r in job["drain_rows"]})
        job["drain_signatures"] = [r["signature"] for r in job.pop("drain_rows")]
        job["round_trip"], job["tx_counts_T"] = at_t[mint]["round_trip"], at_t[mint]["tx_counts_T"]
        tokens.append(job)
    if target.exists():
        shutil.rmtree(target)
    (target / "transactions").mkdir(parents=True)
    shutil.copytree(source / "chunks", target / "chunks")
    shutil.copy(source / "t0-manifest.json", target / "t0-manifest.json")
    (target / "tokens.jsonl").write_bytes(lines(tokens))
    parts, body = [], b""
    for (mint, _, _), row in sorted(transactions.items()):
        body += canonical({"mint": mint, **row}) + b"\n"
        if len(body) > PART_BYTES:
            parts.append(body)
            body = b""
    for number, part in enumerate(parts + ([body] if body else []), 1):
        (target / "transactions" / f"{number:03d}.jsonl.gz").write_bytes(gzip.compress(part, mtime=0))
    rpc = {stage: refusals(json.loads((source / f"rpc-{stage}.json").read_bytes())) for stage in ("pre", "outcome")}
    rpc["freeze"] = refusals(frozen["rpc"])
    (target / "run.json").write_bytes(canonical({
        **{k: frozen[k] for k in ("run_id", "T", "C", "slot_T", "slot_C", "sol_usd_T", "candidates_listed_at", "candidate_lists", "candidates", "without_supported_pool")},
        "slot_C60": json.loads((source / "state-C60.json").read_bytes())["slot"], "rpc": rpc}))
    print(len(tokens), "tokens", len(transactions), "transactions", sum(p.stat().st_size for p in target.rglob("*") if p.is_file()), "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
