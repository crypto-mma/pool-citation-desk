"""Rebuild bench/results.json and bench/failures.jsonl from saved chain evidence. No network, no keys.

  python3 -m resell.bench            # rebuild
  python3 -m resell.bench --check    # rebuild in memory and compare with the committed files
"""

from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

from resell import labels, stats
from resell.baselines import BASELINES, PENDING
from resell.seal import canonical, merkle_root

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "bench"
EVIDENCE = BENCH / "evidence"
GATE_LIMIT = 0.30
GATE_MINIMUM = 60
MIN_TRAPS_FOR_CLAIMS = 30
COHORTS = {"A_static_trap_at_T": "Trapped before T and still trapped after C",
           "B_prospective_collapse": "Healthy before T with live pool reserves at T, trapped by C+60m"}
DRAINED = "drained_before_T"  # healthy before T by early sells, but emptied before T: reported apart, never scored in A or B


def read_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def load_run(folder):
    """One frozen run. Every sealed chunk is hashed again before its rows are used."""
    manifest = json.loads((folder / "t0-manifest.json").read_bytes())
    chunks = [(folder / "chunks" / f"{d}.jsonl").read_bytes() for d in manifest["chunk_sha256s"]]
    if [sha256(c).hexdigest() for c in chunks] != manifest["chunk_sha256s"] or merkle_root(manifest["chunk_sha256s"]) != manifest["merkle_root"]:
        raise ValueError(f"Sealed chunks of {manifest['run_id']} do not match their manifest")
    sealed = {row["mint"]: row for chunk in chunks for row in map(json.loads, chunk.splitlines())}
    run = json.loads((folder / "run.json").read_bytes())
    rows = {}
    for part in sorted((folder / "transactions").glob("*.jsonl.gz")):
        for row in map(json.loads, gzip.decompress(part.read_bytes()).splitlines()):
            rows[row["signature"], row.pop("mint")] = row
    tokens = read_lines(folder / "tokens.jsonl")
    for token in tokens:
        token["run_id"] = manifest["run_id"]
        token["prompt"] = sealed[token["mint"]]["prompt"]
        token["model_answers"] = sealed[token["mint"]]["model_answers"]
        for window in token["windows"].values():
            window["rows"] = [rows[s, token["mint"]] for s in window.pop("signatures")]
        token["drain_rows"] = [rows[s, token["mint"]] for s in token.pop("drain_signatures")]
    return manifest, run, tokens


def family(token):
    """Copies of one ticker are one cluster."""
    return "".join(c for c in token["symbol"].upper() if c.isalnum()) or token["mint"]


def score(tokens, truth, decide):
    """tokens: scored tokens of one cohort plus the shared healthy set."""
    rows, families = [], {}
    for token in tokens:
        row = (truth[token["mint"]]["cohort"] != "shared_healthy", decide(token) == "refuse")
        rows.append(row)
        families.setdefault(family(token), []).append(row)
    tp, fn, fp, tn = stats.confusion(rows)
    rounded = lambda v: None if v is None else round(v, 4)
    return {"trap_catch_rate": stats.rate(tp, tp + fn), "false_refusal_rate": stats.rate(fp, fp + tn),
            "balanced_accuracy": {"value": rounded(stats.balanced_accuracy(rows)),
                                  "ci95": stats.cluster_bootstrap(families, stats.balanced_accuracy)},
            "mcc": {"value": rounded(stats.mcc(rows)), "ci95": stats.cluster_bootstrap(families, stats.mcc)}}


def cohort_table(name, tokens, truth):
    members = [t for t in tokens if truth[t["mint"]]["cohort"] in (name, "shared_healthy") and not truth[t["mint"]]["mint_state_only"]]
    traps = [t for t in members if truth[t["mint"]]["cohort"] == name]
    before = "trapped" if name.startswith("A") else "healthy"
    unknown = [t for t in tokens if truth[t["mint"]]["pre"]["label"] == before and truth[t["mint"]]["outcome"]["label"] == "unknown"
               and (before == "trapped" or truth[t["mint"]]["live_at_T"])]
    table = {}
    for label, (decide, rule, status) in BASELINES.items():
        answered = not label.startswith("open-model") or (bool(members) and all(decide(t) for t in members))
        table[label] = {"rule": rule, "status": status if answered else PENDING, **(score(members, truth, decide) if answered else {
            "trap_catch_rate": None, "false_refusal_rate": None, "balanced_accuracy": None, "mcc": None})}
    return {"question": COHORTS[name], "traps": len(traps), "shared_healthy": len(members) - len(traps), "unknown_count": len(unknown),
            "comparison_claims_allowed": len(traps) >= MIN_TRAPS_FOR_CLAIMS, "minimum_traps_for_claims": MIN_TRAPS_FOR_CLAIMS,
            "traps_by_time_of_withdrawal": by_drain_time(traps, truth), "baselines": table}


def largest_drain(truth):
    return max(truth["outcome"]["withdrawals"], key=lambda d: d["removed_usd"], default=None)


def drain_time(token, truth):
    """When the largest withdrawal behind a trap happened, relative to T and C."""
    drain = largest_drain(truth)
    if not drain:
        return "contract_block"
    at = drain["time"]
    return "before_T" if at <= token["T"] else "between_T_and_C" if at <= token["C"] else "after_C"


def by_drain_time(traps, truth):
    """Traps per time of withdrawal, and how many of them each measured rule refused."""
    rules = {label: decide for label, (decide, _, status) in BASELINES.items()
             if status != "by definition" and all(decide(t) for t in traps)}  # a model without answers has no count
    groups = {}
    for token in traps:
        group = groups.setdefault(drain_time(token, truth[token["mint"]]), {"traps": 0, "caught_by": dict.fromkeys(rules, 0)})
        group["traps"] += 1
        for label, decide in rules.items():
            group["caught_by"][label] += decide(token) == "refuse"
    return dict(sorted(groups.items()))


def split_at_T(tokens, truth):
    """Every token that was healthy before T and trapped after C, on one side of the live-reserves condition."""
    groups = {}
    for name in ("B_prospective_collapse", DRAINED):
        members = [t for t in tokens if truth[t["mint"]]["cohort"] == name]
        rows = []
        for token in members:
            drain = largest_drain(truth[token["mint"]])
            rows.append({"mint": token["mint"], "symbol": token["symbol"], "run_id": token["run_id"],
                         "quote_reserves_usd_T": truth[token["mint"]]["quote_reserves_usd_T"],
                         "withdrawal": drain and {"signature": drain["signature"], "seconds_from_T": drain["time"] - token["T"],
                                                  "removed_usd": drain["removed_usd"]}})
        groups[name] = {"tokens": len(members), "by_time_of_withdrawal": by_drain_time(members, truth),
                        "evidence": sorted(rows, key=lambda r: r["mint"])}
    return {"condition": f"live at T: tracked pools held at least {labels.MIN_NOTIONAL_USD} USD of SOL or dollar coins "
                         "and no earlier withdrawal had emptied them",
            "added": "after the first results were seen; the earlier Cohort B is the two groups together",
            "healthy_before_T_and_trapped_after_C": sum(g["tokens"] for g in groups.values()), "groups": groups}


def drained_after_selling(token, truth):
    """Labelled healthy by the contract, yet the deepest pool lost 90% of its SOL or dollars between C and C+60m."""
    if truth["outcome"]["label"] != "healthy":
        return False
    pools = [p for p in token["pools"] if p["at_C"] and p["at_C"]["quote_usd"] >= labels.MIN_NOTIONAL_USD]
    if not pools:
        return False
    deepest = max(pools, key=lambda p: p["at_C"]["quote_usd"])
    return deepest["at_C60"]["quote_usd"] <= (1 - labels.WITHDRAWAL_SHARE) * deepest["at_C"]["quote_usd"]


def gate(tokens, truth):
    """Day-1 gate. A Cohort B candidate is a token that passed the full healthy rule in [T-60m, T].
    The candidates are also split by reserves at T, so the rate without the drained ones is visible."""
    candidates = [t for t in tokens if truth[t["mint"]]["pre"]["label"] == "healthy"]
    outcomes = Counter(truth[t["mint"]]["outcome"]["label"] for t in candidates)
    unknown = stats.rate(outcomes["unknown"], len(candidates))
    enough = len(candidates) >= GATE_MINIMUM
    parts = {}
    for name, live in (("live_at_T", True), (DRAINED, False)):
        part = Counter(truth[t["mint"]]["outcome"]["label"] for t in candidates if truth[t["mint"]]["live_at_T"] == live)
        parts[name] = {"candidates": part.total(), "outcomes": {k: part[k] for k in ("healthy", "trapped", "unknown")},
                       "unknown_rate": stats.rate(part["unknown"], part.total())}
    either = sum("unknown" in (truth[t["mint"]]["pre"]["label"], truth[t["mint"]]["outcome"]["label"]) for t in tokens)
    return {"rule": f"unknown outcomes among Cohort B candidates stay below {GATE_LIMIT:.0%}, with at least {GATE_MINIMUM} candidates",
            "candidate_definition": "3 or more independent wallets made qualifying sells in [T-60m, T]",
            "candidates": len(candidates), "outcomes": {k: outcomes[k] for k in ("healthy", "trapped", "unknown")},
            "unknown_rate": unknown, "result": "PASS" if enough and unknown["value"] < GATE_LIMIT else "FAIL",
            "candidates_by_reserves_at_T": parts,
            "reasons_for_unknown": dict(sorted(Counter(truth[t["mint"]]["outcome"]["reason"] for t in candidates
                                                       if truth[t["mint"]]["outcome"]["label"] == "unknown").items())),
            "all_screened_tokens": {"tokens": len(tokens), "unknown_in_either_window": stats.rate(either, len(tokens))}}


def by_stratum(tokens, truth):
    groups = {}
    for token in tokens:
        groups.setdefault(token["stratum"], Counter())[truth[token["mint"]]["cohort"]] += 1
    return {name: dict(sorted(count.items())) for name, count in sorted(groups.items())}


def failures(tokens, truth):
    """Every missed trap and false refusal of a measured rule. always-* rows would only repeat the token list."""
    rows = []
    for label, (decide, _rule, status) in BASELINES.items():
        if status == "by definition":
            continue
        for token in tokens:
            t, answer = truth[token["mint"]], decide(token)
            trap = t["cohort"] in (*COHORTS, DRAINED)
            if answer is None or not (trap or t["cohort"] == "shared_healthy") or trap == (answer == "refuse"):
                continue
            proof = t["outcome"]["withdrawals"] if trap else t["outcome"]["sells"]
            is_model = label.startswith("open-model")
            rows.append({"run_id": token["run_id"], "baseline": label, "cohort": t["cohort"], "kind": "missed_trap" if trap else "false_refusal",
                         "mint": token["mint"], "symbol": token["symbol"], "quote_reserves_usd_T": t["quote_reserves_usd_T"], "decision": answer, "prompt": token["prompt"],
                         "output": [a["text"] for a in token["model_answers"]] if is_model else None,
                         "output_status": "verbatim" if is_model else "rule baseline, no model output",
                         "proof_transactions": [p["signature"] for p in proof][:5]})
    return sorted(rows, key=lambda r: (r["baseline"], r["kind"], r["mint"]))


def build():
    runs, tokens, seen = [], [], set()
    for folder in sorted(p for p in EVIDENCE.iterdir() if p.is_dir()):
        manifest, run, found = load_run(folder)
        fresh = [t for t in found if t["mint"] not in seen]  # a token counts once, in its first run
        seen.update(t["mint"] for t in fresh)
        for token in fresh:
            token.update(sol_usd_T=run["sol_usd_T"], T=run["T"], C=run["C"])
        tokens += fresh
        runs.append({"run_id": manifest["run_id"], "window_utc": manifest["window_utc"], "seconds_from_T_to_C": run["C"] - run["T"],
                     "tokens": len(fresh), "merkle_root": manifest["merkle_root"], "chunks": len(manifest["chunk_sha256s"]),
                     "slot_T": run["slot_T"], "candidates_listed_at": run["candidates_listed_at"], "candidates": run["candidates"],
                     "without_supported_pool": len(run["without_supported_pool"]), "sol_usd_T": round(run["sol_usd_T"], 4),
                     "rpc": run["rpc"]})
    truth = {t["mint"]: labels.label_token(t, t["sol_usd_T"]) for t in tokens}
    cohorts = Counter(v["cohort"] for v in truth.values())
    results = {
        "schema": "resell-test/3", "status": "Day-1 ground-truth gate; no model has been run",
        "measured_window_utc": {"start": min(r["window_utc"]["pre"][0] for r in runs), "end": max(r["window_utc"]["outcome"][1] for r in runs)},
        "source": "Solana mainnet RPC: completed transactions and account bytes", "blended_accuracy": "forbidden",
        "runs": runs, "day1_gate": gate(tokens, truth),
        "cohort_counts": {k: cohorts[k] for k in ("A_static_trap_at_T", "B_prospective_collapse", DRAINED, "shared_healthy", "recovered", "unknown")},
        "window_counts": {w: dict(sorted(Counter(v[w]["label"] for v in truth.values()).items())) for w in ("pre", "outcome")},
        "unknown_reasons": {w: dict(sorted(Counter(v[w]["reason"] for v in truth.values() if v[w]["label"] == "unknown").items())) for w in ("pre", "outcome")},
        "mint_state_only_traps": sorted(m for m, v in truth.items() if v["mint_state_only"]),
        "healthy_but_drained_by_C60": sorted(t["mint"] for t in tokens if drained_after_selling(t, truth[t["mint"]])),
        "frozen_holder_check_unavailable": sorted(t["mint"] for t in tokens if t.get("holders_unchecked")),
        "strata": by_stratum(tokens, truth),
        "healthy_then_trapped": split_at_T(tokens, truth),
        "cohorts": {name: cohort_table(name, tokens, truth) for name in COHORTS},
        "intervals": {"rates": "Clopper-Pearson exact 95%",
                      "composites": f"cluster bootstrap 95% by ticker family, 2,000 draws; null when either class has fewer than {stats.MIN_FAMILIES} families"},
        "model": {"status": PENDING, "model_ids": [], "nosana_job_txs": []},
        "arweave": {"status": "dry run only", "uploaded_bytes": 0, "chunk_tx_ids": []},
    }
    return results, failures(tokens, truth), tokens, truth


def main(check=False):
    results, wrong, tokens, truth = build()
    files = {BENCH / "results.json": (json.dumps(results, indent=1, sort_keys=True, allow_nan=False) + "\n").encode(),
             BENCH / "failures.jsonl": b"".join(canonical(r) + b"\n" for r in wrong)}
    for path, body in files.items():
        if check and (not path.exists() or path.read_bytes() != body):
            raise SystemExit(f"{path.name} does not match the saved evidence")
        if not check:
            path.write_bytes(body)
        print(sha256(body).hexdigest(), path.relative_to(ROOT))
    g = results["day1_gate"]
    print(f"Day-1 gate {g['result']}: {g['unknown_rate']['numerator']} of {g['unknown_rate']['denominator']} candidates unknown")


if __name__ == "__main__":
    main("--check" in sys.argv)
