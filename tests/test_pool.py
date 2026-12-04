import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import analysis
import server


def payload(symbol, name="pools"):
    return json.loads((server.ROOT / "evidence" / symbol / (name + ".json")).read_bytes())["data"]


def main_row(symbol):
    address = server.CASES[symbol]["addresses"][0]
    return next(r for r in payload(symbol) if r["attributes"]["address"] == address)


class AnalysisTests(unittest.TestCase):
    def test_saved_originals(self):
        samo = server.saved("SAMO")
        a, b, c = samo["pools"]
        self.assertEqual((samo["verdict"], a["count"], b["count"], a["row"]), ("inactive", 0, 412, 14))
        self.assertAlmostEqual(samo["ratio"], 57.05, places=2)
        self.assertAlmostEqual(b["volume"], 3017.53, places=2)
        self.assertEqual(a["tradeState"], "empty")
        self.assertEqual(b["trade"]["signature"], c["trade"]["signature"])
        bonk = server.saved("BONK")
        self.assertEqual((bonk["others"], bonk["within"], bonk["verdict"]), (19, 18, "confirmed"))
        self.assertAlmostEqual(bonk["gap"], 0.107, places=3)
        mother = server.saved("MOTHER")
        self.assertEqual((mother["returned"], mother["eligible"], mother["verdict"]), (20, 1, "single"))
        self.assertAlmostEqual(mother["pools"][1]["volume"], 0.061775, places=6)
        self.assertEqual(mother["pools"][1]["count"], 4)

    def test_missing_is_not_zero(self):
        row = main_row("BONK")
        row["attributes"]["transactions"]["h24"]["sells"] = None
        row["attributes"]["reserve_in_usd"] = None
        row["attributes"]["base_token_price_usd"] = None
        row["attributes"]["volume_usd"]["h24"] = "0"
        p = analysis.pool(row, server.CASES["BONK"]["mint"], 1, "now")
        self.assertEqual(
            (p["count"], p["reserve"], p["price"], p["volume"], p["eligible"]), (None, None, None, 0, False)
        )
        row["attributes"]["volume_usd"]["h24"] = 1000
        p = analysis.pool(row, server.CASES["BONK"]["mint"], 1, "now")
        self.assertIsNone(p["eligible"])

    def test_quote_side_and_sample_exclusion(self):
        row = payload("SAMO")[8]
        mint = server.CASES["SAMO"]["mint"]
        p = analysis.pool(row, mint, 9, "now")
        self.assertEqual(p["side"], "quote")
        self.assertEqual(p["price"], float(row["attributes"]["quote_token_price_usd"]))
        self.assertIsNone(analysis.pool(row, server.CASES["BONK"]["mint"], 9, "now"))
        detail = main_row("SAMO")
        result = analysis.compare(detail, [row, row, main_row("BONK")], mint, "list time", "detail time")
        self.assertIsNone(result["pools"][0]["row"])
        self.assertEqual(
            (result["matched"], result["returned"], result["pools"][0]["observed"]), (1, 3, "detail time")
        )

    def test_independent_dex_and_thresholds(self):
        a = {"price": 100, "dex": "orca", "eligible": True}
        b = {"price": 101, "dex": "raydium", "eligible": True}
        self.assertTrue(analysis.agrees(a, b))
        self.assertFalse(analysis.agrees(a, dict(b, price=101.01)))
        self.assertFalse(analysis.agrees(a, dict(b, dex="orca")))
        self.assertFalse(analysis.agrees(a, dict(b, eligible=None)))

    def test_signatures_time_and_side(self):
        row = payload("SAMO", "trades-b")[0]
        attr = row["attributes"]
        quote = attr["from_token_address"]
        t = analysis.latest_trade([row], quote, attr["block_timestamp"])
        self.assertEqual(t["price"], float(attr["price_from_in_usd"]))
        self.assertIsNone(analysis.latest_trade([row], quote, "2020-01-01T00:00:00Z"))
        self.assertIsNone(analysis.latest_trade([row], server.CASES["BONK"]["mint"], attr["block_timestamp"]))
        self.assertEqual(analysis.base58_size(t["signature"]), 64)
        self.assertEqual(analysis.base58_size("1" * 44), 44)
        self.assertEqual(analysis.base58_size("0" * 32), 0)


class LiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = patch.object(server, "CAPTURES", Path(tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_upstream_responses_and_receipts(self):
        url = analysis.BASE + "/pools/" + server.CASES["BONK"]["addresses"][0]
        for code, expected in [(404, "missing"), (429, "rate"), (403, "upstream"), (None, "network")]:
            err = (
                HTTPError(url, code, "error", {}, io.BytesIO(b'{"errors":[]}'))
                if code
                else URLError("offline")
            )
            with patch.object(server, "urlopen", side_effect=err), self.assertRaises(server.Issue) as caught:
                server.fetch(url, "test", [])
            self.assertEqual(caught.exception.kind, expected)
            s = caught.exception.sources[0]
            meta = json.loads((server.CAPTURES / s["receipt"].split("/")[-1]).read_bytes())
            self.assertEqual((meta["url"], meta["http"]), (url, code))
            if code:
                file = server.CAPTURES / s["raw"].split("/")[-1]
                self.assertEqual(file.stem, hashlib.sha256(file.read_bytes()).hexdigest())

    def test_only_exact_known_samo_may_recover(self):
        known = server.CASES["SAMO"]["addresses"][0]

        def fake(url, label, sources):
            s = {"label": label, "at": "2026-12-02T04:45:48Z", "url": url, "http": 200}
            sources.append(s)
            if url.endswith("/trades"):
                return [], s
            if "/tokens/" in url:
                return rows, s
            raise server.Issue("missing", sources)

        with patch.object(server, "fetch", side_effect=fake) as upstream:
            rows = payload("SAMO")
            self.assertTrue(server.live(known, "base")["fallback"])
            rows = [r for r in rows if r["attributes"]["address"] != known]
            with self.assertRaises(server.Issue) as missing:
                server.live(known, "base")
            self.assertEqual(missing.exception.kind, "missing")
            for addr, side in [(rows[0]["attributes"]["address"], "base"), (known, "quote")]:
                old = upstream.call_count
                with self.assertRaises(server.Issue):
                    server.live(addr, side)
                self.assertEqual(upstream.call_count - old, 1)

    def test_empty_list_and_trade_failure(self):
        address = main_row("BONK")["attributes"]["address"]
        rows = []

        def fake(url, label, sources):
            s = {"at": "2026-12-02T04:46:58Z", "http": 200, "url": url, "label": label}
            sources.append(s)
            if url.endswith("/trades"):
                raise server.Issue("rate", sources)
            return (rows if "/tokens/" in url else main_row("BONK")), s

        with patch.object(server, "fetch", side_effect=fake):
            with self.assertRaises(server.Issue) as empty:
                server.live(address, "base")
            self.assertEqual(empty.exception.kind, "empty")
            rows = payload("BONK")
            result = server.live(address, "base")
            self.assertEqual(result["mode"], "live")
            self.assertEqual([p["tradeState"] for p in result["pools"]], ["rate", "skipped"])
            self.assertIsNone(result["pools"][0]["trade"])


if __name__ == "__main__":
    unittest.main()
