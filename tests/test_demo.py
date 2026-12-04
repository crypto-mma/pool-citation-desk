"""Managed transport checks. No real credentials and no external traffic."""
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import server


class DemoTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Path(tmp.name)
        self.enterContext(patch.object(server, "CAPTURES", self.store))
        # Ephemeral marker only. Never print or persist a request/header.
        self.marker = secrets.token_hex(20)
        self.enterContext(patch.dict(os.environ, COINGECKO_DEMO_API_KEY=self.marker))
        self.address = server.CASES["SAMO"]["addresses"][0]

    def test_demo_data_and_source_chain(self):
        inputs = server.ROOT / "evidence/SAMO"
        rows = json.loads((inputs / "pools.json").read_bytes())
        primary = next(r for r in rows["data"] if r["attributes"]["address"] == self.address)
        calls = []

        def transport(req, timeout):
            self.assertTrue(req.full_url.startswith(server.DEMO_BASE + "/"))
            self.assertTrue(dict((k.lower(),v) for k,v in req.header_items()).get("x-cg-demo-api-key") == self.marker)
            url = req.full_url
            calls.append(url)
            if url.endswith("/trades"):
                obj = {"data": []}
            elif "/tokens/" in url:
                obj = rows
            else:
                obj = {"data": primary}
            body = io.BytesIO(json.dumps(obj).encode())
            body.status, body.headers = 200, {}
            return body

        with patch.object(server, "urlopen", side_effect=transport):
            result = server.publish(server.live(self.address, "base", provider="demo"))
        self.assertEqual(result["provider"], "demo")
        self.assertEqual(len(calls), 2 + len(result["pools"]))
        page = (self.store / (result["reportPath"].split("/")[-1] + ".html")).read_text()
        self.assertIn("CoinGecko API", page)
        self.assertIn(server.DEMO_BASE, page)
        for file in self.store.iterdir():
            self.assertTrue(self.marker.encode() not in file.read_bytes())
            self.assertEqual(file.stem, hashlib.sha256(file.read_bytes()).hexdigest())

    def test_only_official_hosts_and_no_redirect(self):
        for url in ("http://api.coingecko.com", "https://example.invalid", server.DEMO_BASE + "/unrecognized"):
            with patch.object(server, "urlopen") as transport, self.assertRaises(server.Issue):
                server.fetch(url, "test", [])
            transport.assert_not_called()
        self.assertIsNone(server.NoRedirect().redirect_request(None,None,302,"",{},"https://example.invalid"))
        for base in (server.BASE, server.DEMO_BASE):
            url = base + "/pools/" + self.address

            def redirect(req, timeout):
                header_names = {k.lower() for k,v in req.header_items()}
                self.assertEqual("x-cg-demo-api-key" in header_names, base == server.DEMO_BASE)
                raise HTTPError(url, 302, "Moved", {"Location": "https://example.invalid"}, io.BytesIO(b""))

            with patch.object(server, "urlopen", side_effect=redirect) as transport, self.assertRaises(server.Issue):
                server.fetch(url, "test", [])
            transport.assert_called_once()

    def test_reflected_key_is_omitted(self):
        url = server.DEMO_BASE + "/pools/" + self.address
        failure = HTTPError(url, 401, "", {"Date": self.marker}, io.BytesIO(self.marker.encode()))
        with patch.object(server, "urlopen", side_effect=failure), self.assertRaises(server.Issue) as err:
            server.fetch(url, "test", [])
        src = err.exception.sources[0]
        self.assertEqual(err.exception.kind, "auth")
        self.assertNotIn("raw", src)
        self.assertIsNone(src["serverDate"])
        self.assertTrue(all(self.marker.encode() not in f.read_bytes() for f in self.store.iterdir()))
