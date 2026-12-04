import hashlib
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import server


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Path(tmp.name)
        mock = patch.object(server, "CAPTURES", self.store)
        mock.start()
        self.addCleanup(mock.stop)

    def report(self, result):
        path = self.store / (result["reportPath"].split("/")[-1] + ".html")
        body = path.read_bytes()
        self.assertEqual(hashlib.sha256(body).hexdigest(), path.stem)
        return body

    def test_fixed_page_and_saved_notice(self):
        for case in server.CASES:
            result = server.publish(server.saved(case))
            body = self.report(result)
            self.assertIn(result["notice"].encode(), body)
            self.assertNotIn(b"http://127.0.0.1", body)
            self.assertNotIn(b"<script", body)
            self.assertEqual(result["reportPath"], server.publish(server.saved(case))["reportPath"])

    def test_real_partial_capture_and_missing_data(self):
        archived = server.archived_partial()
        result = server.publish(archived)
        self.assertEqual([s["http"] for s in result["sources"]], [200, 200, 200, 429])
        self.assertEqual([p["tradeState"] for p in result["pools"]], ["found", "rate", "skipped"])
        b, c = result["pools"][1:]
        for pool, message in zip((b, c), result["limits"]):
            self.assertIn(pool["address"], message)
            self.assertIn(pool["name"], message)
            self.assertIn("최근 체결 조회", message)
            self.assertIsNone(pool["trade"])
        body = self.report(result)
        self.assertIn(b"fe01ad53fdd7d0cfad305454076eac66eb2621cb75eea3d52130e35f2b7a2542.json", body)
        self.assertNotIn("tradeSource", c)
        self.assertNotIn(c["address"], result["sources"][-1]["url"])

    def test_new_observation_does_not_mutate_old_page(self):
        result = server.saved("SAMO")
        first = server.publish(result)
        old = self.report(first)
        result["observed"] = "2026-12-04T08:30:00Z"
        result["pools"][0]["price"] = 0.03
        second = server.publish(result)
        self.assertNotEqual(first["reportPath"], second["reportPath"])
        self.assertEqual(old, self.report(first))
        self.assertNotEqual(old, self.report(second))
