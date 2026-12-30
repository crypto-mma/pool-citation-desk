"""Copy the measured run into static/resell for the browser verifier. Offline and deterministic."""

import shutil

from resell import labels
from resell.arweave import prepare
from resell.bench import ANSWERS, BENCH, EVIDENCE, ROOT, load_answers, load_run
from resell.seal import canonical

SITE = ROOT / "static" / "resell"
SELLS_SHOWN = 6


def display(token, sol_usd):
    """The on-chain side of one token. Signatures here are a short list; the ground-truth manifest has all of them."""
    truth = labels.label_token(token, sol_usd)
    windows = {}
    for name in ("pre", "outcome"):
        window = truth[name]
        windows[name] = {"label": window["label"], "reason": window["reason"], "sells": window["sells"][:SELLS_SHOWN],
                         "sells_found": len(window["sells"]), "inspected": window["inspected"], "complete": token["windows"][name]["complete"],
                         "successful_transactions": window["successful_transactions"], "contract_blocks": window["contract_blocks"],
                         "withdrawals": [{k: w[k] for k in ("signature", "time", "removed_usd", "share", "kind")} for w in window["withdrawals"]]}
    keep = ("program", "mint_authority", "freeze_authority", "permanent_delegate", "transfer_fee_bps", "transfer_hook_program",
            "non_transferable", "data_sha256")
    state = lambda s: s and {k: s[k] for k in keep}
    return {"mint": token["mint"], "name": token["name"], "symbol": token["symbol"], "cohort": truth["cohort"],
            "stratum": token["stratum"], "quote_reserves_usd_T": truth["quote_reserves_usd_T"], "mint_state_only": truth["mint_state_only"], "risk_flags": truth["risk_flags"],
            "mint_state_T": state(token["mint_state_T"]), "mint_state_C60": state(token["mint_state_C60"]), **windows}


def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir(parents=True)
    runs, (_, answers) = [], load_answers(ANSWERS)
    for folder in sorted(p for p in EVIDENCE.iterdir() if p.is_dir()):
        manifest, run, tokens = load_run(folder)
        target = SITE / "runs" / manifest["run_id"]
        target.mkdir(parents=True)
        _, items = prepare(folder)  # the exact bytes a live upload would send
        for name, body in items:
            (target / name).parent.mkdir(exist_ok=True)
            (target / name).write_bytes(body)
        (target / "tokens.json").write_bytes(canonical([
            {**display(t, run["sol_usd_T"]), "model_answers": answers.get((manifest["run_id"], t["mint"]), [])} for t in tokens]))
        runs.append({"run_id": manifest["run_id"], "tokens": len(tokens), "sealed_at": manifest["window_utc"]["C"]})
    (SITE / "index.json").write_bytes(canonical({"runs": runs}))
    for name in ("results.json", "failures.jsonl"):
        shutil.copy(BENCH / name, SITE / name)
    print("site:", len(runs), "runs,", sum(p.stat().st_size for p in SITE.rglob("*") if p.is_file()), "bytes")


if __name__ == "__main__":
    main()
