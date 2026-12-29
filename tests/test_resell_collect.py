import unittest
from unittest import mock

from resell import collect
from resell.rpc import RpcError


class Chain:
    """Blocks 0.4 seconds apart, with every tenth slot empty."""

    def call(self, method, params):
        slot = params[0]
        if slot % 10 == 0:
            raise RpcError("slot was skipped")
        return {"blockTime": int(slot * 0.4), "signatures": [f"block-{slot}"]}


class Lists:
    def __init__(self, times):
        self.rows, self.asked = [{"signature": f"s{t}", "blockTime": t, "err": None} for t in times], []

    def signatures(self, address, before=None):
        self.asked.append(before)
        return self.rows


def swap(signature, wallet, tokens, sol, vaults):
    return {"signature": signature, "slot": 1, "time": 10, "signers": [wallet], "vaults": vaults,
            "wallets": {wallet: {"token": str(tokens), "SOL": str(sol)}} if tokens else {},
            "token_into_pools": str(max(-tokens, 0)), "token_out_of_pools": "0"}


class ScanTests(unittest.TestCase):
    def scan(self, spam, sells):
        still = {"tv": ["10", "10"], "qv": ["900000000000", "900000000000"]}
        rows = {f"spam{i}": swap(f"spam{i}", "bot", 0, 0, still) for i in range(spam)}
        rows |= {f"sell{i}": swap(f"sell{i}", f"seller{i}", -100, 10 ** 9, {"tv": ["0", "100"], "qv": ["900000000000", "899000000000"]})
                 for i in range(sells)}
        read = []

        class Client:
            def signatures(self, address, before=None):
                return [{"signature": s, "blockTime": 10, "err": None} for s, r in rows.items() if address in ("pool", r["signers"][0])]

            def transaction(self, signature):
                read.append(signature)
                return rows[signature]

        token = {"mint": "m", "decimals": 0, "price_T": 1.0, "insiders": {}, "creator_funded": {}, "funding_checked": [],
                 "pools": [{"address": "pool", "token_vault": "tv", "quote_vault": "qv", "quote": "SOL", "at_T": {"quote_usd": 9.0}}]}
        with mock.patch.object(collect, "reduce", lambda signature, tx, mint, pools: tx):
            return collect.scan(collect.Reader(Client()), token, 0, 20, 100.0, []), read

    def test_sells_are_found_behind_thousands_of_idle_bot_transactions(self):
        window, read = self.scan(900, 3)
        self.assertEqual(sum(s.startswith("sell") for s in read), 3)
        self.assertLess(len(read), 4 * collect.BATCH)
        self.assertEqual(window["successful"], 903)

    def test_postponed_transactions_still_count_as_unread(self):
        window, read = self.scan(900, 1)
        self.assertEqual(len(read), collect.MAX_TRANSACTIONS)
        self.assertFalse(window["complete"])

    def test_a_window_is_complete_only_after_the_bots_are_read_too(self):
        window, read = self.scan(100, 1)
        self.assertEqual(len(read), 101)
        self.assertTrue(window["complete"])


class WindowTests(unittest.TestCase):
    def test_the_anchor_lies_just_after_the_window(self):
        for start in (1_000, 20_001):  # guesses from far before and far after
            slot = int(collect.anchor(Chain(), start, int(start * 0.4), 4_000).split("-")[1])
            self.assertTrue(4_000 < int(slot * 0.4) <= 4_015)

    def test_history_starts_at_the_anchor_and_keeps_only_the_window(self):
        lists = Lists([4_003, 4_000, 1_000, 400, 399])
        rows, whole = collect.Reader(lists, "anchor").history("pool", 400, 4_000, 5)
        self.assertEqual(lists.asked, ["anchor"])
        self.assertEqual([r["blockTime"] for r in rows], [4_000, 1_000, 400])
        self.assertTrue(whole)


if __name__ == "__main__":
    unittest.main()
