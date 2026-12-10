import json
from pathlib import Path
import shutil
import subprocess
import unittest

from census import analyze, replay
import server

ROOT = Path(__file__).resolve().parents[1]
CENSUS = ROOT / "static/census"
MINT = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"
SOL = "So11111111111111111111111111111111111111112"


def row(address, price, buys, sells, volume, reserve, dex="orca"):
    return {
        "attributes": {
            "address": address,
            "name": "SAMO / SOL",
            "base_token_price_usd": str(price),
            "transactions": {"h24": {"buys": buys, "sells": sells}},
            "volume_usd": {"h24": str(volume)},
            "reserve_in_usd": str(reserve),
        },
        "relationships": {
            "base_token": {"data": {"id": "solana_" + MINT}},
            "quote_token": {"data": {"id": "solana_" + SOL}},
            "dex": {"data": {"id": dex}},
        },
    }


POOLS = [
    "DpN1dwfsCMPhsrTBpUv9xoU3UjLxR4JPxj6KhjgzaL5A",
    "7qbRF6YsyGuLUVs6Y1q64bdVrfe4ZcUUz1JRdoVNUJnm",
    "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE",
    "58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2",
]


class CensusRules(unittest.TestCase):
    def test_failed_token_read_is_unmeasured_not_unquotable(self):
        token = lambda status: dict(mint=status, observed="t", reference=None, pools=0, ghosts=[], status=status,
                                    aggregate=None, aggregateGap=None, cohort="volume leader")
        leaders = analyze.summarize([], [token("no-liquid-reference"), token("unmeasured")], {}, {})["leaders"]
        self.assertEqual((leaders["tokens"], leaders["unquotable"], leaders["unmeasured"]), (1, 1, 1))

    def sample(self):
        return [
            row(POOLS[0], 1.00, 50, 50, 20000, 90000),          # liquid reference (largest eligible reserve)
            row(POOLS[1], 1.004, 10, 10, 500, 5000, "raydium"),   # eligible, agrees
            row(POOLS[2], 57.0, 0, 0, 0, 2000, "meteora"),         # ghost: 57x, zero trades
            row(POOLS[3], 1.03, 0, 0, 0, 3000, "meteora"),         # dead but only 3% off: not a ghost
        ]

    def test_ghost_needs_both_gap_and_no_trading(self):
        t = analyze.token_census(MINT, self.sample(), "2026-12-09T00:00:00Z", aggregate=1.002)
        self.assertEqual(t["reference"]["address"], POOLS[0])
        self.assertEqual([g["address"] for g in t["ghosts"]], [POOLS[2]])
        self.assertAlmostEqual(t["ghosts"][0]["gap"], 5600.0)
        self.assertAlmostEqual(t["aggregateGap"], 0.2)

    def test_implausible_volume_cannot_be_the_liquid_reference(self):
        rows = self.sample()
        rows.insert(0, row(POOLS[3], 0.99, 9, 8, 998_000_000, 1_700_000_000, "meteora-damm-v2"))
        t = analyze.token_census(MINT, rows, "x")
        self.assertEqual(t["reference"]["address"], POOLS[0])

    def test_no_eligible_pool_means_no_reference(self):
        t = analyze.token_census(MINT, [row(POOLS[2], 57.0, 0, 0, 0, 2000)], "x")
        self.assertEqual(t["status"], "no-liquid-reference")

    def test_browser_live_check_uses_the_same_rules(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        script = ("const {classify}=require(process.argv[1]);let s='';process.stdin.on('data',d=>s+=d)"
                  ".on('end',()=>{const r=classify(process.argv[2],JSON.parse(s));"
                  "console.log(JSON.stringify({ref:r.ref&&r.ref.address,ghosts:r.ghosts.map(g=>g.address),"
                  "implausible:r.implausible.map(p=>p.address)}))})")
        extra_thin_traded = row("9xQeWvG816bUx9EPjHmaT23yvVM2ZWbrrpZb9PusVFin", 1.25, 1, 1, 50, 400, "raydium")
        rows_with_implausible = [row(POOLS[3], 0.99, 9, 8, 998_000_000, 1_700_000_000, "meteora-damm-v2")] + self.sample()
        rows_with_thin_traded = self.sample() + [extra_thin_traded]
        for sample, expected_implausible in (
            (self.sample(), []),
            (rows_with_implausible, [POOLS[3]]),
            (rows_with_thin_traded, []),
        ):
            py_res = analyze.token_census(MINT, sample, "x")
            out = subprocess.run([node, "-e", script, str(ROOT / "static/census.js"), MINT],
                                 input=json.dumps(sample), capture_output=True, text=True, check=True)
            self.assertEqual(
                json.loads(out.stdout),
                {
                    "ref": py_res["reference"]["address"],
                    "ghosts": [g["address"] for g in py_res["ghosts"]],
                    "implausible": expected_implausible,
                },
            )

    def test_browser_guards_for_lookalikes_and_rate_limits(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        script = (
            "const {classify,detectLookalike,formatAggregateLine}=require(process.argv[1]);"
            "const sol='So11111111111111111111111111111111111111112';"
            "const fake='SnsJYYnDSQNG4ECzjeAG43NXLAUfGdFXNzXyMKC4ta2';"
            "const r=classify(fake,[{attributes:{address:'5UF6iVpadXBzy4PPKCRkeS6CsmJrHfBobFsZWhxeA8fc',name:'bonk/SOL 0.3%',"
            "base_token_price_usd:'0.001',transactions:{h24:{buys:5,sells:5}},volume_usd:{h24:'500'},reserve_in_usd:'10'},"
            "relationships:{base_token:{data:{id:'solana_'+fake}},quote_token:{data:{id:'solana_'+sol}},dex:{data:{id:'pumpswap'}}}}]);"
            "console.log(JSON.stringify({"
            "homoglyph:detectLookalike('8dusxw3ypZFFQ8Cv5eSY7QqrcyN3JtyEeeQKS5y3DzFv',['\\u054d\\u0405\\u13a0\\u0422'],['\\u054d\\u0405\\u13a0\\u0422 / \\u054d\\u0405\\u13a0\\u0422']),"
            "fakeBonk:r.lookalike,"
            "realBonk:detectLookalike('DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263',['BONK'],['BONK / SOL']),"
            "wCoin:detectLookalike(fake,['W Coin'],['W Coin / SOL']),"
            "rate429:formatAggregateLine({status:'rate_limited'},1),"
            "netErr:formatAggregateLine({status:'network'},1),"
            "unlisted:formatAggregateLine({status:'unlisted'},1)"
            "}))"
        )
        out = subprocess.run([node, "-e", script, str(ROOT / "static/census.js")],
                             capture_output=True, text=True, check=True)
        got = json.loads(out.stdout)
        self.assertTrue(got["homoglyph"]["nonAscii"])
        self.assertEqual(got["fakeBonk"]["impersonates"]["expectedSymbol"], "BONK")
        self.assertFalse(got["realBonk"]["nonAscii"])
        self.assertIsNone(got["realBonk"]["impersonates"])
        self.assertIsNone(got["wCoin"]["impersonates"])
        self.assertIn("429", got["rate429"])
        self.assertNotIn("lists no aggregate", got["rate429"])
        self.assertIn("network error", got["netErr"])
        self.assertIn("lists no aggregate", got["unlisted"])

    def test_sol_vault_sum_ignores_other_mints(self):
        values = [
            {"account": {"data": {"parsed": {"info": {"mint": SOL, "tokenAmount": {"uiAmountString": "0.25"}}}}}},
            {"account": {"data": {"parsed": {"info": {"mint": MINT, "tokenAmount": {"uiAmountString": "999"}}}}}},
        ]
        self.assertEqual(analyze.sol_in_vaults(values), 0.25)

    def test_human_readable_formatting_avoids_scientific_notation_and_marks_lookalikes(self):
        self.assertEqual(analyze.fmt_sol(8.2e-8), "0.000000082 SOL")
        self.assertEqual(analyze.fmt_sol(1e-9), "0.000000001 SOL")
        self.assertEqual(analyze.fmt_sol(0.00012), "0.00012 SOL")
        self.assertEqual(analyze.fmt_sol(0.0), "0 SOL")
        self.assertEqual(analyze.dex_name("meteora"), "Meteora")
        self.assertEqual(analyze.dex_name("raydium-clmm"), "Raydium CLMM")
        node = shutil.which("node")
        if node:
            script = (
                "const {usd,price,sol,dexName}=require(process.argv[1]);"
                "console.log(JSON.stringify({"
                "vault:sol(8.2e-8),lamport:sol(1e-9),res:usd(2.8086e-6),"
                "bonk:price(1.896760631e-6),dex:dexName('raydium-clmm')"
                "}))"
            )
            out = subprocess.run([node, "-e", script, str(ROOT / "static/census.js")],
                                 capture_output=True, text=True, check=True)
            self.assertEqual(
                json.loads(out.stdout),
                {
                    "vault": "0.000000082 SOL",
                    "lamport": "0.000000001 SOL",
                    "res": "$0.0000028",
                    "bonk": "$0.000001897",
                    "dex": "Raydium CLMM",
                },
            )


class CaptureGate(unittest.TestCase):
    def recorder(self, statuses):
        from census import capture
        rec = capture.Recorder(capture.Provider())
        rec.receipts = [dict(kind=k, http=h) for k, h in statuses]
        return capture, rec

    def test_incomplete_ranking_is_skipped_not_published(self):
        capture, rec = self.recorder([("top-pools", 200)] * 4 + [("top-pools", 429)])
        with self.assertRaises(capture.Skip):
            capture.gate(rec, [(i, {}) for i in range(80)])

    def test_too_many_failed_requests_is_skipped(self):
        capture, rec = self.recorder([("top-pools", 200)] * 5 + [("token-pools", 429)] * 20 + [("token-pools", 200)] * 20)
        with self.assertRaises(capture.Skip):
            capture.gate(rec, [(i, {}) for i in range(100)])

    def test_healthy_run_passes_and_nothing_is_written_before_flush(self):
        capture, rec = self.recorder([("top-pools", 200)] * 5 + [("token-pools", 200)] * 40 + [("token-pools", 429)] * 3)
        capture.gate(rec, [(i, {}) for i in range(100)])
        name = rec.store(b'{"probe": true}')
        self.assertFalse((CENSUS / "objects" / name).exists())


class RecordedCensus(unittest.TestCase):
    def test_published_summary_is_recomputed_from_stored_bytes(self):
        latest = json.loads((CENSUS / "latest.json").read_text())
        meta = {k: v for k, v in latest["meta"].items() if k != "slot"}
        again = replay.replay(CENSUS / meta["receipts"], meta)
        self.assertEqual(json.loads(json.dumps(again)), latest)

    def test_every_receipt_points_to_a_stored_object(self):
        latest = json.loads((CENSUS / "latest.json").read_text())
        receipts = json.loads((CENSUS / latest["meta"]["receipts"]).read_text())
        self.assertEqual(len(receipts), latest["meta"]["requests"])
        for r in receipts:
            replay.load(r["raw"])  # raises on a digest mismatch
            self.assertNotIn("key", r["source"].lower())

    def test_headline_numbers_come_from_the_summary(self):
        latest = json.loads((CENSUS / "latest.json").read_text())
        self.assertEqual(latest["headline"], analyze.headline(latest))
        ghost = f"{latest['price']['tokensWithGhost']} of {latest['price']['tokens']} quotable tokens"
        self.assertTrue(any(ghost in line for line in latest["headline"]))
        for line in latest["headline"]:
            self.assertNotRegex(line, r"\d(?:\.\d+)?e[+-]?\d+", line)
        if any(not x["name"].isascii() for x in latest["volume"].get("implausible", [])):
            self.assertTrue(any("lookalike non-Latin letters" in line for line in latest["headline"]))

    def test_server_serves_census_page_and_data(self):
        for path in ("/census.html", "/census.js", "/census.css", "/census/latest.json"):
            code, body, _ = server.route(path, "")
            self.assertEqual(code, 200, path)
            self.assertTrue(body)
        code, _, _ = server.route("/census/../server.py", "")
        self.assertNotEqual(code, 200)


    def test_waffle_and_dumbbell_helpers(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        script = (
            "const {waffleCounts,dumbbellScale,ghostMultiple}=require(process.argv[1]);"
            "const w=waffleCounts({pools:100,thinPools:70,orderBookPools:3});"
            "const s=dumbbellScale([{price:1.108,reference:0.007364,gap:14951},{price:0.20,reference:0.01,gap:1900}]);"
            "console.log(JSON.stringify({"
            "w,upper:s.upper,p1:Number(s.pos(1).toFixed(2)),p10:Number(s.pos(10).toFixed(2)),"
            "p200:Number(s.pos(200).toFixed(2)),mLow:Number(ghostMultiple({price:0.1,reference:1.0,gap:-90}).toFixed(1))"
            "}))"
        )
        out = subprocess.run([node, "-e", script, str(ROOT / "static/census.js")],
                             capture_output=True, text=True, check=True)
        got = json.loads(out.stdout)
        self.assertEqual((got["w"]["cellsThin"], got["w"]["cellsDeep"], got["w"]["cellsBook"]), (70, 27, 3))
        self.assertEqual(got["upper"], 200)
        self.assertEqual(got["p1"], 0.0)
        self.assertGreater(got["p10"], 40.0)
        self.assertEqual(got["p200"], 100.0)
        self.assertEqual(got["mLow"], 10.0)

    def test_no_em_dash_in_tracked_files(self):
        files = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines()
        hits = []
        for rel in files:
            path = ROOT / rel
            if not path.is_file() or path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico"}:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if "\u2014" in text:
                hits.append(rel)
        self.assertEqual(hits, [], f"Found em dash (U+2014) in tracked files: {hits}")


if __name__ == "__main__":
    unittest.main()
