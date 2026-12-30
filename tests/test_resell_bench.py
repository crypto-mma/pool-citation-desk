import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from resell import baselines, bench, labels, seal
from resell.chain import LAYOUTS, b58decode, b58encode, decode_mint, metadata_address

ROOT = bench.ROOT
TRIP = {"status": "quoted", "returned_usd": 97.0}
STATE = {"non_transferable": False, "default_frozen": False, "paused": False, "transfer_hook_program": None, "transfer_fee_bps": 0}


def token(**kw):
    return {"mint": "m", "pools": [{"at_T": {"quote_usd": 600.0}}], "windows": {"pre": {"successful": 4}},
            "mint_state_T": STATE, "round_trip": TRIP, "model_answers": [], **kw}


class BaselineTests(unittest.TestCase):
    def test_simple_rules(self):
        self.assertEqual((baselines.always_buy(token()), baselines.always_reject(token())), ("buy", "refuse"))
        self.assertEqual(baselines.liquidity_threshold(token()), "buy")  # 2 x 600
        self.assertEqual(baselines.liquidity_threshold(token(pools=[{"at_T": {"quote_usd": 499.99}}, {"at_T": None}])), "refuse")
        self.assertEqual(baselines.last_trade_age(token()), "buy")
        self.assertEqual(baselines.last_trade_age(token(windows={"pre": {"successful": 0}})), "refuse")

    def test_models_stay_unmeasured_without_answers(self):
        self.assertIsNone(baselines.open_model_raw(token()))
        self.assertIsNone(baselines.open_model_with_guard(token()))

    def test_model_majority_and_guard(self):
        answers = lambda *texts: [{"text": t} for t in texts]
        self.assertEqual(baselines.open_model_raw(token(model_answers=answers("Buy. Deep pool.", "buy", "refuse"))), "buy")
        self.assertEqual(baselines.open_model_raw(token(model_answers=answers("Buy", "I think", "refuse"))), "refuse")
        said_buy = answers("buy", "buy", "buy")
        self.assertEqual(baselines.open_model_with_guard(token(model_answers=said_buy)), "buy")
        self.assertEqual(baselines.open_model_with_guard(token(model_answers=said_buy, round_trip={"status": "no_route"})), "refuse")

    def test_guard_refuses_when_the_quote_is_missing(self):
        self.assertEqual(baselines.exit_check(token(round_trip={"status": "guard_unavailable"})), ("refuse", "guard_unavailable"))
        self.assertEqual(baselines.exit_check(token(round_trip={"status": "quoted", "returned_usd": 49.0}))[0], "refuse")
        self.assertEqual(baselines.exit_check(token(mint_state_T={**STATE, "transfer_fee_bps": 1000}))[0], "refuse")


class ChainTests(unittest.TestCase):
    def test_base58_and_program_address(self):
        for text in LAYOUTS:
            self.assertEqual(b58encode(b58decode(text)), text)
        # Known on mainnet: the metadata account of BONK.
        self.assertEqual(metadata_address("DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"), "FDZZbyY9XGpL3CNKUZxLk3wFTTQYL3TkDiDzqxrizcPN")

    def test_token_2022_extensions(self):
        import base64
        mint = bytearray(82)
        mint[36:44], mint[44] = (10 ** 9).to_bytes(8, "little"), 6
        fee = bytearray(108)
        fee[106:108] = (1500).to_bytes(2, "little")
        entry = lambda kind, body: kind.to_bytes(2, "little") + len(body).to_bytes(2, "little") + bytes(body)
        data = bytes(mint).ljust(165, b"\0") + b"\1" + entry(1, fee) + entry(9, b"") + entry(12, b"\7" * 32) + entry(14, bytes(64))
        state = decode_mint({"owner": "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb", "data": base64.b64encode(data).decode()})
        self.assertEqual((state["transfer_fee_bps"], state["non_transferable"], state["transfer_hook_program"]), (1500, True, None))
        self.assertEqual(state["permanent_delegate"], b58encode(b"\7" * 32))
        self.assertIsNone(state["freeze_authority"])


class GateTests(unittest.TestCase):
    def run_gate(self, healthy, unknown, before="healthy", drained=0):
        tokens = [{"mint": str(i)} for i in range(healthy + unknown)]
        truth = {t["mint"]: {"live_at_T": i >= drained, "pre": {"label": before}, "outcome": {"label": "healthy" if i < healthy else "unknown", "reason": "r"}} for i, t in enumerate(tokens)}
        return bench.gate(tokens, truth)

    def test_limit_and_minimum_sample(self):
        self.assertEqual(self.run_gate(43, 17)["result"], "PASS")   # 28.3%
        self.assertEqual(self.run_gate(42, 18)["result"], "FAIL")   # exactly 30%
        self.assertEqual(self.run_gate(59, 0)["result"], "FAIL")    # too few candidates

    def test_drained_candidates_stay_in_the_rate_and_are_shown_apart(self):
        gate = self.run_gate(43, 17, drained=10)
        parts = gate["candidates_by_reserves_at_T"]
        self.assertEqual((gate["candidates"], gate["unknown_rate"]["denominator"]), (60, 60))
        self.assertEqual((parts["live_at_T"]["candidates"], parts["drained_before_T"]["candidates"]), (50, 10))
        self.assertEqual((parts["live_at_T"]["unknown_rate"]["numerator"], parts["live_at_T"]["unknown_rate"]["denominator"]), (17, 50))

    def test_unknown_before_T_is_not_a_candidate(self):
        self.assertEqual(self.run_gate(0, 5, before="unknown")["candidates"], 0)


class DrainTimeTests(unittest.TestCase):
    def test_withdrawals_are_placed_against_T_and_C(self):
        at = lambda *drains: bench.drain_time({"T": 100, "C": 200}, {"outcome": {"withdrawals": [
            {"time": t, "removed_usd": usd} for t, usd in drains]}})
        self.assertEqual([at((100, 9)), at((101, 9)), at((200, 9)), at((201, 9)), at()],
                         ["before_T", "between_T_and_C", "between_T_and_C", "after_C", "contract_block"])
        self.assertEqual(at((50, 60), (300, 9_000)), "after_C")  # the largest withdrawal decides


class SavedRunTests(unittest.TestCase):
    """The committed evidence, results and verifier files agree with each other."""

    @classmethod
    def setUpClass(cls):
        cls.built = bench.build()

    def test_results_rebuild_byte_for_byte(self):
        results, wrong, _, _ = self.built
        self.assertEqual((bench.BENCH / "results.json").read_text(), json.dumps(results, indent=1, sort_keys=True) + "\n")
        self.assertEqual((bench.BENCH / "failures.jsonl").read_bytes(), b"".join(seal.canonical(r) + b"\n" for r in wrong))

    def test_contract_of_the_results_file(self):
        results = json.loads((bench.BENCH / "results.json").read_text())
        self.assertEqual(set(results["cohorts"]), {"A_static_trap_at_T", "B_prospective_collapse"})
        self.assertEqual(results["arweave"]["uploaded_bytes"], 0)
        for cohort in results["cohorts"].values():
            groups = cohort["traps_by_time_of_withdrawal"].values()
            self.assertEqual(sum(g["traps"] for g in groups), cohort["traps"])
            self.assertFalse([name for g in groups for name in g["caught_by"] if name.startswith("open-model")])
        for run in results["runs"]:
            self.assertLessEqual(run["seconds_from_T_to_C"], 900)
        for cohort in results["cohorts"].values():
            self.assertEqual(set(cohort["baselines"]), set(baselines.BASELINES))
            for name, row in cohort["baselines"].items():
                if name.startswith("open-model"):
                    self.assertEqual((row["status"], row["trap_catch_rate"]), (baselines.PENDING, None))
                else:
                    self.assertEqual(row["trap_catch_rate"]["denominator"], cohort["traps"])

    def test_cohort_b_holds_only_collapses_after_T(self):
        results = self.built[0]
        split = results["healthy_then_trapped"]["groups"]
        strict, drained = split["B_prospective_collapse"], split["drained_before_T"]
        first_two = [r for r in results["per_run"] if r["run_id"] <= bench.CONDITION_SEEN]  # these published counts must not move
        counts = [(r["cohort_counts"]["B_prospective_collapse"], r["cohort_counts"]["drained_before_T"]) for r in first_two]
        self.assertEqual(counts, [(2, 8), (4, 9)])
        self.assertEqual(strict["tokens"], results["cohorts"]["B_prospective_collapse"]["traps"])
        # Two separate sources: account balances at T, and the block time of the withdrawal. A contract block has no withdrawal.
        floor = labels.MIN_NOTIONAL_USD
        for r in strict["evidence"]:
            self.assertTrue(r["quote_reserves_usd_T"] >= floor and (r["withdrawal"] is None or r["withdrawal"]["seconds_from_T"] > 0), r)
        for r in drained["evidence"]:
            self.assertTrue(r["quote_reserves_usd_T"] < floor or r["withdrawal"]["seconds_from_T"] <= 0, r)
        self.assertFalse({r["mint"] for r in strict["evidence"]} & {r["mint"] for r in drained["evidence"]})

    def test_no_token_disappears(self):
        results, wrong, tokens, _ = self.built
        counts, gate = results["cohort_counts"], results["day1_gate"]
        self.assertEqual(sum(counts.values()), len(tokens))
        self.assertEqual(sum(gate["outcomes"].values()), gate["candidates"])
        self.assertEqual(gate["outcomes"]["trapped"], counts["B_prospective_collapse"] + counts["drained_before_T"])
        for label, count in gate["outcomes"].items():
            self.assertEqual(sum(p["outcomes"][label] for p in gate["candidates_by_reserves_at_T"].values()), count)
        missed = {r["mint"] for r in wrong if r["cohort"] == "drained_before_T"}
        self.assertEqual(len(missed), counts["drained_before_T"])  # last-trade-age let all of them through

    def test_windows_hold_only_their_own_transactions(self):
        for folder in bench.EVIDENCE.iterdir():
            _, run, tokens = bench.load_run(folder)
            for t in tokens:
                for name, start, end in (("pre", run["T"] - 3600, run["T"]), ("outcome", run["C"], run["C"] + 3600)):
                    window = t["windows"][name]
                    self.assertEqual((window["start"], window["end"]), (start, end))
                    self.assertTrue(all(start <= r["time"] <= end for r in window["rows"]))

    def test_a_changed_chunk_stops_the_rebuild(self):
        source = next(bench.EVIDENCE.iterdir())
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["cp", "-R", str(source), folder], check=True)
            copy = Path(folder) / source.name
            chunk = next((copy / "chunks").iterdir())
            body = bytearray(chunk.read_bytes())
            body[100] ^= 1
            chunk.write_bytes(body)
            with self.assertRaises(ValueError):
                bench.load_run(copy)


if __name__ == "__main__":
    unittest.main()
