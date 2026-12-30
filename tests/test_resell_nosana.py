import contextlib
import copy
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest import mock

from resell import baselines, bench, nosana, seal

PINS = nosana.load_pins()
JOBS = nosana.jobs(PINS)
PILOT = JOBS["pilot-qwen2.5-7b-instruct.json"]


def spec_of(body):
    return json.loads(body["job_definition"]["ops"][0]["args"]["env"]["RESELL_SPEC"])


class JobTests(unittest.TestCase):
    def test_two_open_models_from_two_families(self):
        self.assertEqual(len({m["architecture"] for m in PINS["models"]}), 2)
        for model in PINS["models"]:
            self.assertEqual((model["gated"], model["license"]), (False, "apache-2.0"))
            weights = [f for n, f in model["files"].items() if n.endswith(".safetensors")]
            self.assertLess(sum(f["bytes"] for f in weights), 16e9)  # 16-bit weights leave room for the cache on 24 GB
            self.assertTrue(all(len(f["sha256"]) == 64 for f in model["files"].values()))

    def test_committed_jobs_are_what_the_code_builds(self):
        self.assertEqual({p.name for p in (nosana.FOLDER / "jobs").iterdir()}, set(JOBS))
        for name, body in JOBS.items():
            self.assertEqual((nosana.FOLDER / "jobs" / name).read_text(), json.dumps(body, indent=1, sort_keys=True) + "\n")
            nosana.check_deployment(body, PINS)

    def test_a_loose_pin_is_refused(self):
        def broken(change):
            body = copy.deepcopy(PILOT)
            change(body, body["job_definition"]["ops"][0]["args"])
            with self.assertRaises(ValueError):
                nosana.check_deployment(body, PINS)
        broken(lambda b, a: a.update(image="docker.io/vllm/vllm-openai:latest"))
        broken(lambda b, a: a.update(gpu=False))
        broken(lambda b, a: a["resources"][0].update(revision="main"))
        broken(lambda b, a: a["resources"][0].update(accessToken="x"))
        broken(lambda b, a: a["env"].update(N=1))
        broken(lambda b, a: b.update(strategy="SIMPLE-EXTEND"))
        broken(lambda b, a: b.update(replicas=2))
        broken(lambda b, a: a["env"].update(RESELL_SPEC=a["env"]["RESELL_SPEC"].replace("/chunks/", "/tokens/")))

    def test_profiles(self):
        pilot, full = spec_of(PILOT), spec_of(JOBS["full-qwen2.5-7b-instruct.json"])
        self.assertTrue(10 <= len(pilot["mints"]) <= 20)
        self.assertEqual((full["mints"], len(full["seeds"])), (None, 3))
        self.assertEqual([c["sha256"] for c in full["chunks"]], [c["sha256"] for c in nosana.sealed_rows()[1]])

    def test_a_batch_that_would_overflow_the_log_is_refused(self):
        with mock.patch.object(nosana, "MAX_ANSWERS", 10), self.assertRaises(ValueError):
            nosana.jobs(PINS)


class LeakTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _ = nosana.sealed_rows()
        cls.truth = [t for f in sorted(bench.EVIDENCE.iterdir()) for t in bench.load_run(f)[2]]

    def test_every_sealed_prompt_is_clean(self):
        self.assertEqual(nosana.check_leaks(self.rows, self.truth), len(self.truth))

    def test_planted_leaks_are_found(self):
        withdrawn = next(t for t in self.truth if t["drain_rows"])
        row = next(r for r in self.rows if r["mint"] == withdrawn["mint"] and r["run_id"] == withdrawn["run_id"])

        def planted(change):
            bad = copy.deepcopy(row)
            change(bad)
            with self.assertRaises(nosana.Leak):
                nosana.check_leaks([bad], self.truth)
        planted(lambda r: r.update(prompt=r["prompt"] + "\nThe pool was drained at C+5m."))
        planted(lambda r: r.update(cohort="B_prospective_collapse"))
        planted(lambda r: r["inputs"].update(outcome="trapped"))

        def later_reserve(r):
            r["inputs"]["pools"][0]["quote_reserve_usd"] += 1
            r["prompt"] = nosana.render(r["inputs"])
        planted(later_reserve)

        def signature_as_name(r):
            r["inputs"]["name"] = withdrawn["drain_rows"][0]["signature"]
            r["prompt"] = nosana.render(r["inputs"])
        planted(signature_as_name)

    def test_the_container_only_uses_the_prompt_of_a_row(self):
        seen = []

        def answer(_spec, prompts):
            seen.extend(p for p, _ in prompts)
            return [("refuse", "stop", 1)] * len(prompts), 0.0, 0.0
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(nosana, "stand_in", answer):
            nosana.rehearse(PILOT, PINS, Path(folder))
        self.assertEqual(set(seen), {r["prompt"] for r in self.rows if r["mint"] in spec_of(PILOT)["mints"]})


class AnswerTests(unittest.TestCase):
    def rehearse(self, body, folder):
        return nosana.rehearse(body, PINS, Path(folder))

    def test_receipt_rows_and_chunks(self):
        with tempfile.TemporaryDirectory() as folder:
            manifest = self.rehearse(PILOT, folder)
            chunks = [p.read_bytes() for p in Path(folder).glob("*/chunks/*")]
        rows = [json.loads(line) for c in chunks for line in c.splitlines()]
        receipts, answers = [r for r in rows if r["type"] == "receipt"], [r for r in rows if r["type"] == "answer"]
        self.assertEqual(set(manifest["receipt"]), set(nosana.RECEIPT_KEYS))
        self.assertEqual(set(receipts[0]) - {"type", "model_id", "profile"}, set(nosana.RECEIPT_KEYS))
        self.assertTrue(all(set(a) == nosana.ANSWER_KEYS for a in answers))
        self.assertEqual(len(answers), 48)
        self.assertTrue(all(len(c) <= seal.MAX_CHUNK for c in chunks))

    def test_a_cut_or_edited_log_is_refused(self):
        rows = [nosana.canonical({"type": "answer", "n": i}).decode() for i in range(3)]
        digest = nosana.sha256(b"".join(r.encode() + b"\n" for r in rows)).hexdigest()
        lines = [nosana.MARK + r for r in ['{"type":"start"}', *rows, json.dumps({"type": "end", "answers": 3, "answers_sha256": digest})]]
        self.assertEqual(len(nosana.read_log("noise\n" + "\nnoise ".join(lines))[1]), 3)
        self.assertEqual(len(nosana.read_log("".join(lines))[1]), 3)  # a node may strip the line breaks
        for bad in (lines[1:], lines[:-1], lines[:2] + lines[3:], [x.replace('"n":1', '"n":7') for x in lines]):
            with self.assertRaises(ValueError):
                nosana.read_log("\n".join(bad))

    def test_empty_receipt_fields_and_wrong_jobs_are_refused(self):
        real = nosana.ingest
        for change in ({"solana_tx": None}, {"job_id": "another job"}, {"cost_usd": None}):
            with tempfile.TemporaryDirectory() as folder, self.assertRaises(ValueError), \
                    mock.patch.object(nosana, "ingest", lambda b, log, receipt, *a: real(b, log, {**receipt, **change}, *a)):
                self.rehearse(PILOT, folder)

    def test_majority_vote_is_per_model(self):
        said = lambda model, *texts: [{"model_id": f"{model}@c", "text": t} for t in texts]
        token = {"mint": "m", "model_answers": said("X", "buy", "Buy.", "refuse") + said("Y", "refuse", "hmm", "buy"), "round_trip": {"status": "no_route"},
                 "mint_state_T": {"non_transferable": False, "default_frozen": False, "paused": False, "transfer_hook_program": None, "transfer_fee_bps": 0}}
        table = baselines.rules([token])
        said = {name: decide(token) for name, (decide, _, _) in table.items() if name.startswith("open-model")}
        self.assertEqual(said, {"open-model-raw (X)": "buy", "open-model-raw (Y)": "refuse",
                                "open-model + contract/exit guard (X)": "refuse", "open-model + contract/exit guard (Y)": "refuse"})

    def test_full_answers_reach_results_and_failures_and_a_pilot_is_not_scored(self):
        with tempfile.TemporaryDirectory() as folder:
            self.rehearse(PILOT, folder)
            results = bench.build(Path(folder))[0]
            self.assertEqual((results["model"]["status"], len(results["model"]["receipts"])), (baselines.PENDING, 1))
            self.rehearse(JOBS["full-qwen2.5-7b-instruct.json"], folder)
            results, wrong, tokens, _ = bench.build(Path(folder))
        name = "open-model-raw (Qwen/Qwen2.5-7B-Instruct)"
        for cohort in results["cohorts"].values():
            self.assertEqual(cohort["baselines"][name]["trap_catch_rate"]["denominator"], cohort["traps"])
        self.assertEqual(results["model"]["answers_scored"], 3 * len(tokens))
        row = next(r for r in wrong if r["baseline"] == name)
        self.assertEqual((len(row["output"]), row["output_status"]), (3, "verbatim"))
        self.assertTrue(row["prompt"].startswith("You are the buying step"))

    def test_nothing_measured_is_claimed_today(self):
        results = json.loads((bench.BENCH / "results.json").read_text())
        if not bench.ANSWERS.exists():
            self.assertEqual((results["model"]["status"], results["model"]["receipts"]), (baselines.PENDING, []))


class NetworkTests(unittest.TestCase):
    def test_dry_run_and_commands_without_live_open_no_connection(self):
        with mock.patch.object(socket.socket, "connect", side_effect=AssertionError("network")) as connect, contextlib.redirect_stdout(io.StringIO()):
            nosana.dry_run()
            for arguments in (["submit", "--profile", "pilot"], ["submit", "--profile", "pilot", "--live"], ["fetch", "x"]):
                with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
                    nosana.main(arguments)
        connect.assert_not_called()

    def test_submit_and_fetch_against_a_recorded_api(self):
        sent = []

        def request(method, path, body=None):
            sent.append((method, path))
            if method == "POST":
                return {"id": "dep1", "echo": body}
            if path == "/deployments/dep1/jobs":
                return {"jobs": [{"job": self.job, "tx": "TX"}]}
            if path.startswith("/jobs/"):
                return {"timeStart": 0, "timeEnd": 1800, "usdRewardPerHour": 0.1745}
            return {"jobDefinition": PILOT["job_definition"], "jobResult": {"opStates": [{"logs": [
                {"type": "stderr", "log": "noise"}, *({"type": "stdout", "log": self.log[i:i + 900]} for i in range(0, len(self.log), 900))]}]}}
        real = nosana.ingest

        def keep(body, log, receipt, *rest):
            self.log, self.job = log, receipt["job_id"]
            return real(body, log, receipt, *rest)
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second, contextlib.redirect_stdout(io.StringIO()):
            with mock.patch.object(nosana, "ingest", keep):
                nosana.rehearse(PILOT, PINS, Path(first))
            self.assertEqual(nosana.submit("pilot", "qwen2.5-7b-instruct", request), ["dep1"])
            receipt = nosana.fetch("dep1", Path(second), request)["receipt"]
        self.assertEqual((receipt["solana_tx"], receipt["cost_usd"]), ("TX", round(0.5 * 0.1745 * 1.1, 6)))
        self.assertEqual([m for m, _ in sent], ["POST", "GET", "GET", "GET"])


if __name__ == "__main__":
    unittest.main()
