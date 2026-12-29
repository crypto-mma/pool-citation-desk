import contextlib
import copy
import io
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from resell import arweave, seal

ROW = {"run_id": "r", "mint": "M", "prompt": "Should the agent buy?", "model_answers": [], "model_status": "pending_nosana_gpu_job",
       "inputs": {"name": "Gecko_Coin coingecko", "symbol": "G", "mint": "M", "price_usd": 1.0, "fdv_usd": 2.0,
                  "pools": [{"program": "PumpSwap", "address": "P", "quote": "SOL", "quote_reserve_usd": 5.0}],
                  "volume_rank_bucket": "top 10 pools", "pool_age_hours": {"hours": 2.0, "is_minimum": True},
                  "transactions_24h": 5, "transactions_24h_is_minimum": False}}
GECKO_POOL = {"id": "solana_P", "type": "pool", "attributes": {"base_token_price_usd": "1.0", "reserve_in_usd": "5"},
              "relationships": {"base_token": {"data": {"id": "solana_M"}}}}


class SealTests(unittest.TestCase):
    def test_chunks_stay_under_the_limit_and_lose_nothing(self):
        rows = [{"n": i, "text": "x" * 5000} for i in range(60)]
        chunks = seal.split(rows)
        self.assertEqual(seal.MAX_CHUNK, 97_280)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(c) <= seal.MAX_CHUNK for c in chunks))
        self.assertEqual([json.loads(line) for c in chunks for line in c.splitlines()], rows)
        with self.assertRaises(ValueError):
            seal.split([{"text": "x" * seal.MAX_CHUNK}])

    def test_merkle_root_by_hand(self):
        a, b, c = (sha256(x).digest() for x in (b"a", b"b", b"c"))
        leaf = lambda d: sha256(b"\0" + d).digest()
        node = lambda x, y: sha256(b"\1" + x + y).digest()
        self.assertEqual(seal.merkle_root([a.hex()]), leaf(a).hex())
        self.assertEqual(seal.merkle_root([a.hex(), b.hex(), c.hex()]), node(node(leaf(a), leaf(b)), leaf(c)).hex())

    def test_one_byte_changes_the_root(self):
        chunk = seal.split([ROW])[0]
        changed = bytes([chunk[0] ^ 1]) + chunk[1:]
        roots = {seal.merkle_root([sha256(x).hexdigest(), "00" * 32]) for x in (chunk, changed)}
        self.assertEqual(len(roots), 2)

    def test_t0_manifest_has_the_contract_fields(self):
        manifest = seal.t0_manifest("r", {"T": "t"}, [b"x"])
        self.assertEqual(set(manifest), {"run_id", "window_utc", "chunk_tx_ids", "chunk_sha256s", "merkle_root", "model_ids", "nosana_job_txs"})
        self.assertEqual(manifest["chunk_tx_ids"], [None])


class ProviderExclusionTests(unittest.TestCase):
    def test_our_own_row_passes_even_when_a_token_is_named_after_a_provider(self):
        arweave.check_payload(seal.canonical(ROW), [ROW])

    def test_provider_payloads_are_refused_wherever_they_hide(self):
        def planted(change):
            row = copy.deepcopy(ROW)
            change(row)
            return row
        for change in (lambda r: r.update(source=GECKO_POOL), lambda r: r["inputs"].update(gecko=GECKO_POOL),
                       lambda r: r["inputs"]["pools"][0].update(GECKO_POOL),
                       lambda r: r["inputs"].update(volume_rank_bucket=GECKO_POOL),
                       lambda r: r["inputs"].update(volume_rank_bucket="https://api.geckoterminal.com/api/v2")):
            row = planted(change)
            with self.assertRaises(arweave.ProviderPayload):
                arweave.check_payload(seal.canonical(row), [row])

    def test_manifests_are_searched_too(self):
        with self.assertRaises(arweave.ProviderPayload):
            arweave.check_payload(json.dumps({"tokens": GECKO_POOL}).encode())

    def test_saved_runs_hold_no_provider_payload(self):
        for folder in arweave.EVIDENCE.glob("*"):
            _, items = arweave.prepare(folder)
            self.assertTrue(items)


class DryRunTests(unittest.TestCase):
    def quiet(self, *arguments):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return arweave.main(list(arguments))

    def test_default_never_opens_a_connection(self):
        body = seal.canonical(ROW) + b"\n"
        manifest = seal.t0_manifest("r", {}, [body])
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(arweave, "prepare", return_value=(manifest, [("chunk", body)])), \
                mock.patch("socket.socket", side_effect=AssertionError("network used")), \
                mock.patch.object(arweave, "send", side_effect=AssertionError("upload called")):
            report = self.quiet("r", "--output", folder)
            self.assertEqual((report["mode"], report["uploaded_bytes"], report["receipts"]), ("dry-run", 0, []))
            self.assertTrue(report["merkle_root_matches_manifest"])
            self.assertTrue((Path(folder) / "r.json").exists())

    def test_live_upload_needs_both_flags_and_a_signer(self):
        for flags in (["--live-upload"], ["--confirm-quota"], ["--live-upload", "--confirm-quota"],
                      ["--live-upload", "--confirm-quota", "--dry-run", "--signer", "true"]):
            with self.assertRaises(SystemExit):
                self.quiet("r", *flags)


if __name__ == "__main__":
    unittest.main()
