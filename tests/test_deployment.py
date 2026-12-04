import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from deployment.pages import build
import server


class DeploymentTests(unittest.TestCase):
    def test_archive_links_include_content_addressed_source_bytes(self):
        with TemporaryDirectory() as folder:
            out = Path(folder)
            old = server.CAPTURES
            server.CAPTURES = out / "scratch"
            self.addCleanup(setattr, server, "CAPTURES", old)
            cases = build.export_cases(out, server)
            self.assertEqual(set(cases), {"SAMO", "MOTHER", "BONK", "WEN/SAMO"})
            for address in cases.values():
                data = json.loads((out / "data/check" / (address + ".json")).read_bytes())
                page = out / data["reportPath"]
                self.assertEqual(build.digest(page.read_bytes()), page.stem)
                for source in data["sources"]:
                    for key in ("raw", "receipt"):
                        if source.get(key):
                            file = out / source[key].lstrip("/")
                            self.assertEqual(build.digest(file.read_bytes()), file.stem)
            partial = json.loads((out / "data/check" / (cases["WEN/SAMO"] + ".json")).read_bytes())
            self.assertIn(429, [source["http"] for source in partial["sources"]])
            with TemporaryDirectory() as fresh:
                build.copy_history(Path(fresh), out)
                self.assertEqual(sorted(p.name for p in (Path(fresh) / "observations").iterdir()),
                                 sorted(p.name for p in (out / "observations").iterdir()))

    def test_market_reference_objects_and_routes(self):
        def body(name):
            code, data, _mime = server.route("/market-reference/" + name, "")
            self.assertEqual(code, 200)
            if build.HASHED_FILE.fullmatch(name):
                self.assertEqual(hashlib.sha256(data).hexdigest(), Path(name).stem)
            return data

        manifest = json.loads(body("manifest.json"))
        self.assertEqual(set(manifest), {data["mint"] for data in server.CASES.values()})
        for mint, receipt_file in manifest.items():
            receipt = json.loads(body(receipt_file))
            self.assertEqual(receipt["http"], 200)
            self.assertIn("contract_addresses=" + mint + "&", receipt["source"])
            quote = json.loads(body(receipt["raw"]))
            self.assertGreater(quote[mint]["usd"], 0)
            self.assertGreater(quote[mint]["last_updated_at"], 0)
        self.assertTrue(body("reader.js"))
        self.assertEqual(server.route("/market-reference/../server.py", "")[0], 404)


if __name__ == "__main__":
    unittest.main()
