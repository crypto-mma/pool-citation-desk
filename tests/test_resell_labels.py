import copy
import unittest

from resell import labels
from resell.evidence import reduce

POOL = {"address": "pool", "token_vault": "tv", "quote_vault": "qv", "quote": "SOL",
        "at_T": {"quote_usd": 0.0}, "at_C60": {"quote_usd": 0.0}}
SOL = 100.0  # USD
MINT = {"non_transferable": False, "transfer_fee_bps": 0, "transfer_hook_program": None,
        "freeze_authority": None, "permanent_delegate": None, "mint_authority": None}


def trade(signature, wallets, token=(1000, 1100), quote=(100, 99), time=100, signers=None, legs=("1", "0")):
    lamports = lambda pair: [str(int(v * 1e9)) for v in pair]
    return {"signature": signature, "slot": time, "time": time, "signers": signers or list(wallets),
            "vaults": {"tv": [str(v) for v in token], "qv": lamports(quote)},
            "wallets": {w: {"token": str(t), "SOL": str(int(s * 1e9))} for w, (t, s) in wallets.items()},
            "token_into_pools": legs[0], "token_out_of_pools": legs[1]}


def sell(signature, wallet, tokens=100, sol=1.0, **kw):
    return trade(signature, {wallet: (-tokens, sol)}, **kw)


def token(pre=(), outcome=(), drains=(), complete=True, **kw):
    window = lambda rows, start, end: {"start": start, "end": end, "rows": list(rows), "complete": complete,
                                       "successful": len(rows)}
    return {"mint": "m", "name": "n", "symbol": "s", "stratum": "x", "decimals": 0, "price_T": 1.0,
            "pools": [copy.deepcopy(POOL)], "insiders": {"creator": "token creator"}, "creator_funded": {},
            "mint_state_T": dict(MINT), "mint_state_C60": dict(MINT), "frozen_holders": [], "hook_rejections": [],
            "drain_rows": list(drains), "windows": {"pre": window(pre, 0, 3600), "outcome": window(outcome, 4000, 7600)}, **kw}


def healthy_rows(prefix, time):
    return [sell(f"{prefix}{i}", f"w{prefix}{i}", time=time) for i in range(3)]


DRAIN = trade("drain", {"lp": (500, 99.0)}, token=(1000, 0), quote=(99, 0), time=50, legs=("0", "1"))


class QualifyingSellTests(unittest.TestCase):
    def sells(self, *rows, **kw):
        t = token(outcome=rows, **kw)
        return labels.qualifying_sells(t, rows, labels.exclusions(t, rows), SOL)

    def test_plain_sell_counts(self):
        self.assertEqual([s["wallet"] for s in self.sells(sell("a", "w"))], ["w"])

    def test_notional_and_price_floors(self):
        self.assertEqual(self.sells(sell("a", "w", tokens=40, sol=0.49)), [])      # $49
        self.assertEqual(len(self.sells(sell("a", "w", tokens=50, sol=0.50))), 1)   # $50
        self.assertEqual(self.sells(sell("a", "w", tokens=201, sol=1.0)), [])       # 0.4975 of the price at T
        self.assertEqual(len(self.sells(sell("a", "w", tokens=200, sol=1.0))), 1)   # exactly 0.50

    def test_pool_quote_must_fall(self):
        self.assertEqual(self.sells(sell("a", "w", quote=(100, 100))), [])
        self.assertEqual(self.sells(sell("a", "w", quote=(100, 101))), [])

    def test_bundled_buy_and_sell_is_excluded_across_wallets(self):
        bundle = trade("b", {"seller": (-100, 1.0), "buyer": (99, -1.01)})
        self.assertEqual(self.sells(bundle), [])
        # and neither wallet counts later, even in a clean sell
        self.assertEqual(self.sells(bundle, sell("c", "seller"), sell("d", "buyer"), sell("e", "other"))[0]["wallet"], "other")

    def test_one_wallet_round_trip_is_seen_through_transfer_legs(self):
        loop = trade("loop", {"bot": (-100, 1.0)}, legs=("500", "400"))
        self.assertEqual(self.sells(loop, sell("later", "bot")), [])

    def test_insiders_and_funded_wallets_are_excluded(self):
        self.assertEqual(self.sells(sell("a", "creator")), [])
        self.assertEqual(self.sells(sell("a", "friend"), creator_funded={"friend": "sig"}), [])

    def test_liquidity_withdrawer_is_excluded_even_for_a_small_withdrawal(self):
        partial = trade("lp", {"lp": (10, 1.0)}, token=(1000, 990), quote=(100, 99), legs=("0", "10"))
        self.assertEqual(self.sells(partial, sell("a", "lp")), [])


class LabelTests(unittest.TestCase):
    def label(self, name="outcome", **kw):
        return labels.window_label(token(**kw), name, SOL)

    def test_three_independent_wallets_make_healthy(self):
        self.assertEqual(self.label(outcome=healthy_rows("o", 5000))["label"], "healthy")
        same = [sell(f"s{i}", "w", time=5000) for i in range(5)]
        self.assertEqual(self.label(outcome=same)["label"], "unknown")

    def test_silence_alone_is_unknown(self):
        self.assertEqual(self.label()["label"], "unknown")

    def test_withdrawal_with_no_sell_is_trapped(self):
        self.assertEqual(self.label(drains=[DRAIN])["label"], "trapped")

    def test_withdrawal_with_one_sell_is_unknown(self):
        self.assertEqual(self.label(drains=[DRAIN], outcome=[sell("a", "w", time=5000)])["label"], "unknown")

    def test_refilled_pool_is_not_evidence(self):
        pool = {**POOL, "at_C60": {"quote_usd": 5000.0}}  # held 9,900 USD before
        self.assertEqual(self.label(drains=[DRAIN], pools=[pool])["label"], "unknown")

    def test_side_pool_is_not_evidence_while_the_main_pool_is_full(self):
        main = {**POOL, "address": "main", "token_vault": "mtv", "quote_vault": "mqv", "at_C60": {"quote_usd": 48_776.0}}
        self.assertEqual(self.label(drains=[DRAIN], pools=[POOL, main])["label"], "unknown")

    def test_withdrawal_needs_ninety_percent(self):
        for left, count in ((10, 1), (10.1, 0)):
            row = trade("d", {"lp": (1, 1.0)}, token=(10, 1), quote=(100, left))
            self.assertEqual(len(labels.withdrawals(token(), [row], SOL)), count)

    def test_dust_leaving_an_empty_pool_is_not_a_withdrawal(self):
        dust = trade("dust", {"bot": (1, 0.0)}, token=(1000, 990), quote=(0.000001, 0), time=60)
        self.assertEqual(labels.withdrawals(token(), [dust], SOL), [])
        self.assertEqual(self.label(drains=[dust])["label"], "unknown")

    def test_migration_to_another_pool_is_not_a_withdrawal(self):
        second = {**POOL, "address": "p2", "token_vault": "tv2", "quote_vault": "qv2"}
        row = copy.deepcopy(DRAIN)
        row["vaults"].update(tv2=["0", "1000"], qv2=["0", str(int(98e9))])
        self.assertEqual(labels.withdrawals(token(pools=[POOL, second]), [row], SOL), [])

    def test_incomplete_scan_is_never_trapped(self):
        self.assertEqual(self.label(drains=[DRAIN], complete=False)["label"], "unknown")

    def test_a_skipped_outcome_is_unknown_and_says_why(self):
        t = token()
        self.assertEqual(labels.pre_label(t, SOL), "unknown")
        t["windows"]["outcome"].update(complete=False, skipped=True)
        truth = labels.label_token(t, SOL)
        self.assertEqual((truth["outcome"]["label"], truth["cohort"]), ("unknown", "unknown"))
        self.assertIn("not read", truth["outcome"]["reason"])

    def test_later_evidence_does_not_reach_back(self):
        late = {**DRAIN, "time": 5000}
        self.assertEqual(self.label("pre", drains=[late])["label"], "unknown")

    def test_authorities_are_flags_not_labels(self):
        state = {**MINT, "freeze_authority": "a", "permanent_delegate": "b", "mint_authority": "c"}
        self.assertEqual(self.label(mint_state_T=state, mint_state_C60=state)["label"], "unknown")
        self.assertEqual(labels.risk_flags(state), ["freezeAuthority", "PermanentDelegate", "mintAuthority"])

    def test_contract_blocks(self):
        for change, extra in (({"non_transferable": True}, {}), ({"transfer_fee_bps": 1000}, {}),
                              ({"freeze_authority": "f"}, {"frozen_holders": ["h"]}),
                              ({"transfer_hook_program": "p"}, {"hook_rejections": ["sig"]})):
            self.assertEqual(self.label(mint_state_C60={**MINT, **change}, **extra)["label"], "trapped", change)
        for change in ({"transfer_fee_bps": 999}, {"transfer_hook_program": "p"}):
            self.assertEqual(self.label(mint_state_C60={**MINT, **change})["label"], "unknown", change)


class CohortTests(unittest.TestCase):
    LIVE = [{**POOL, "at_T": {"quote_usd": 9_900.0}}]

    def before_and_after(self, drain, pools=None):
        """Three sells early in the hour before T (T is 3600), nothing sold after C, one withdrawal."""
        extra = {"pools": copy.deepcopy(pools)} if pools else {}
        return labels.label_token(token(pre=healthy_rows("p", 40), drains=[drain], **extra), SOL)

    def test_pool_emptied_before_T_is_not_a_prospective_collapse(self):
        truth = self.before_and_after(DRAIN)
        self.assertEqual((truth["pre"]["label"], truth["outcome"]["label"]), ("healthy", "trapped"))
        self.assertEqual((truth["cohort"], truth["live_at_T"], truth["quote_reserves_usd_T"]), ("drained_before_T", False, 0.0))

    def test_pool_emptied_after_T_is_a_prospective_collapse(self):
        for time in (3601, 3900, 5000):  # just after T, between T and C, after C
            truth = self.before_and_after({**DRAIN, "time": time}, self.LIVE)
            self.assertEqual((truth["cohort"], truth["live_at_T"], truth["quote_reserves_usd_T"]), ("B_prospective_collapse", True, 9900.0))

    def test_live_reserves_need_one_qualifying_sell(self):
        later = {**DRAIN, "time": 3900}
        for held, cohort in ((49.99, "drained_before_T"), (50.0, "B_prospective_collapse")):
            self.assertEqual(self.before_and_after(later, [{**POOL, "at_T": {"quote_usd": held}}])["cohort"], cohort)

    def test_what_a_large_drain_leaves_behind_is_not_live(self):
        # 95% of the pool went before T. The 495 USD left would pay for a sell, but the collapse is over.
        left = [{**POOL, "at_T": {"quote_usd": 495.0}}]
        self.assertEqual(self.before_and_after(DRAIN, left)["cohort"], "drained_before_T")

    def test_four_cohorts(self):
        up, down = healthy_rows, [DRAIN]
        self.assertEqual(labels.label_token(token(drains=down), SOL)["cohort"], "A_static_trap_at_T")
        later = {**DRAIN, "time": 3900}
        self.assertEqual(labels.label_token(token(pre=up("p", 100), drains=[later], pools=copy.deepcopy(self.LIVE)), SOL)["cohort"], "B_prospective_collapse")
        self.assertEqual(labels.label_token(token(pre=up("p", 100), outcome=up("o", 5000)), SOL)["cohort"], "shared_healthy")
        self.assertEqual(labels.label_token(token(outcome=up("o", 5000), drains=down), SOL)["cohort"], "recovered")
        self.assertEqual(labels.label_token(token(), SOL)["cohort"], "unknown")

    def test_mint_only_traps_leave_the_headline(self):
        blocked = {**MINT, "non_transferable": True}
        self.assertTrue(labels.label_token(token(mint_state_T=blocked, mint_state_C60=blocked), SOL)["mint_state_only"])
        self.assertFalse(labels.label_token(token(drains=[DRAIN]), SOL)["mint_state_only"])


class ReduceTests(unittest.TestCase):
    SELLER = "GmZxJ8yc6qMXy6ocNGxBuzTKGF5J9tz4xoWbXZso3EBp"

    def tx(self, err=None):
        balance = lambda i, owner, mint, n: {"accountIndex": i, "owner": owner, "mint": mint, "uiTokenAmount": {"amount": str(n)}}
        wsol, authority = "So11111111111111111111111111111111111111112", "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1"
        return {"slot": 9, "blockTime": 5, "transaction": {"message": {
            "accountKeys": [{"pubkey": k, "signer": k == self.SELLER} for k in (self.SELLER, "ata", "tv", "qv")],
            "instructions": [{"parsed": {"type": "transferChecked", "info": {
                "source": "ata", "destination": "tv", "tokenAmount": {"amount": "70"}}}}]}},
            "meta": {"err": err, "fee": 5000, "preBalances": [10_000, 0, 0, 0], "postBalances": [1_005_000, 0, 0, 0],
                     "preTokenBalances": [balance(1, self.SELLER, "T", 70), balance(2, authority, "T", 5), balance(3, authority, wsol, 90)],
                     "postTokenBalances": [balance(1, self.SELLER, "T", 0), balance(2, authority, "T", 75), balance(3, authority, wsol, 20)]}}

    def test_reads_direction_from_balances(self):
        row = reduce("s", self.tx(), "T", [POOL])
        self.assertEqual(row["wallets"], {self.SELLER: {"SOL": "1000000", "token": "-70"}})  # fee added back
        self.assertEqual(row["vaults"], {"qv": ["90", "20"], "tv": ["5", "75"]})
        self.assertEqual((row["token_into_pools"], row["token_out_of_pools"]), ("70", "0"))

    def test_failed_transactions_are_never_evidence(self):
        self.assertIsNone(reduce("s", self.tx(err={"InstructionError": []}), "T", [POOL]))


if __name__ == "__main__":
    unittest.main()
