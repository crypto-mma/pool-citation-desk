"""Batch inference on a Nosana GPU: build the jobs, submit them, turn their logs into sealed answer chunks.

  python3 -m resell.nosana build                                   # write nosana/jobs/*.json, offline
  python3 -m resell.nosana dry-run                                 # check everything with stand-in answers, 0 network calls
  python3 -m resell.nosana submit --profile pilot --live --confirm-spend     # spends credits; needs NOSANA_API_KEY
  python3 -m resell.nosana fetch DEPLOYMENT_ID --live              # reads the finished job, writes its answers

One job runs one model, so every model has its own Solana transaction, digest, run time and cost.
"""

import argparse
from collections import Counter
from hashlib import sha256
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import socket
import tempfile
from contextlib import redirect_stdout
from unittest import mock

from resell import arweave, bench
from resell.prompt import render
from resell.seal import MAX_CHUNK, canonical, merkle_root, split

FOLDER = bench.ROOT / "nosana"
API = "https://api.nosana.com"
CHUNK_URL = "https://raw.githubusercontent.com/crypto-mma/pool-citation-desk/main/bench/evidence/{run_id}/chunks/{digest}.jsonl"
SEEDS = [1, 2, 3]  # one per repeat
SAMPLING = {"temperature": 0.7, "top_p": 0.95, "max_tokens": 96}  # at temperature 0 the three repeats would be one answer
PROFILES = {"pilot": {"tokens": 16, "timeout_minutes": 60}, "full": {"tokens": None, "timeout_minutes": 120}}
RECEIPT_KEYS = ("job_id", "solana_tx", "container_digest", "model_digest", "gpu_type", "latency_seconds", "cost_usd")
ANSWER_KEYS = {"type", "job_id", "run_id", "mint", "model_id", "repeat", "seed", "prompt", "response", "finish_reason", "output_tokens"}
# A Nosana argument travels as one Linux argument or variable, which the kernel caps at 128 KiB.
MAX_ARGUMENT = 128 * 1024
MAX_ANSWERS = 20_000  # a Nosana node keeps the newest 24,999 log entries of a job
MARK = "RESELL1 "  # starts every row that nosana/runner.py prints
SIGNATURE = re.compile(r"[1-9A-HJ-NP-Za-km-z]{64,88}")


class Leak(ValueError):
    pass


def load_pins():
    return json.loads((FOLDER / "pins.json").read_bytes())


def model_digest(model):
    """One hash over the SHA-256 of every pinned file. The container computes the same from the bytes it loaded."""
    return sha256(canonical({name: f["sha256"] for name, f in model["files"].items()})).hexdigest()


# Prompts

def sealed_rows():
    """Every sealed row of every saved run, and the chunk each run keeps it in."""
    rows, chunks = [], []
    for folder in sorted(p for p in bench.EVIDENCE.iterdir() if p.is_dir()):
        manifest = json.loads((folder / "t0-manifest.json").read_bytes())
        for digest in manifest["chunk_sha256s"]:
            body = (folder / "chunks" / f"{digest}.jsonl").read_bytes()
            chunks.append({"run_id": manifest["run_id"], "sha256": digest, "url": CHUNK_URL.format(run_id=manifest["run_id"], digest=digest)})
            rows += [{**json.loads(line), "chunk": digest} for line in body.splitlines()]
    return rows, chunks


def check_leaks(rows, truth_tokens):
    """Prove that a prompt holds nothing but facts visible at T.

    The prompt has to be the exact text rendered from the sealed inputs, the inputs may only have the
    allowed fields, every reserve has to be the balance read at T, and no transaction from the evidence may appear.
    """
    evidence = {(t["run_id"], t["mint"]): t for t in truth_tokens}
    for row in rows:
        mint = row["mint"]
        try:
            arweave.check_row({k: v for k, v in row.items() if k != "chunk"})
        except ValueError as exc:
            raise Leak(f"{mint}: {exc}") from exc
        if row["prompt"] != render(row["inputs"]):
            raise Leak(f"{mint}: the prompt says something its sealed inputs do not")
        token = evidence[row["run_id"], mint]
        at_t = {p["address"]: round(p["at_T"]["quote_usd"], 2) for p in token["pools"] if p["at_T"]}
        if {p["address"]: p["quote_reserve_usd"] for p in row["inputs"]["pools"]} != at_t:
            raise Leak(f"{mint}: a reserve is not the balance at T")
        if SIGNATURE.search(row["prompt"]):
            raise Leak(f"{mint}: a transaction signature is in the prompt")
    return len(rows)


# Job definitions

def job_spec(profile, model, rows, chunks):
    """What the container reads. Pilot tokens come from the first run in the order of their hashed address, so no label picks them."""
    limit = PROFILES[profile]["tokens"]
    mints = None
    if limit:
        first = [r for r in rows if r["run_id"] == chunks[0]["run_id"]]
        picked = sorted(first, key=lambda r: sha256(r["mint"].encode()).digest())[:limit]
        mints = sorted(r["mint"] for r in picked)
        chunks = [c for c in chunks if c["sha256"] in {r["chunk"] for r in picked}]
    if (limit or len(rows)) * len(SEEDS) > MAX_ANSWERS:
        raise ValueError("Split the batch: the job log would lose its first answers")
    return {"profile": profile, "chunks": chunks, "mints": mints, "seeds": SEEDS, "sampling": SAMPLING,
            "model": {"id": f"{model['repo']}@{model['revision']}", "path": f"/models/{model['slug']}",
                      "files": {name: f["sha256"] for name, f in model["files"].items()}}}


def deployment(profile, model, pins, rows, chunks):
    """The body of POST /deployments/create: one Simple-strategy replica on a 24 GB GPU."""
    container, market = pins["container"], pins["market"]
    spec = job_spec(profile, model, rows, chunks)
    return {
        "name": f"resell-test-{profile}-{model['slug']}", "market": market["address"], "replicas": 1, "strategy": "SIMPLE",
        "timeout": PROFILES[profile]["timeout_minutes"],
        "job_definition": {
            "version": "0.1", "type": "container",
            "meta": {"trigger": "api", "system_resources": {"required_vram": market["vram_gb"]}},
            "ops": [{"type": "container/run", "id": "resell", "args": {
                "image": f"{container['image']}@{container['digest']}", "gpu": True, "shm_size": "8g", "required_vram": market["vram_gb"],
                "entrypoint": ["python3", "-u", "-c"], "cmd": [(FOLDER / "runner.py").read_text()],
                "env": {"RESELL_SPEC": canonical(spec).decode(), "RESELL_JOB_ID": "%%globals.job%%", "HF_HUB_OFFLINE": "1", "VLLM_NO_USAGE_STATS": "1"},
                "resources": [{"type": "HF", "repo": model["repo"], "revision": model["revision"], "files": sorted(model["files"]),
                               "target": f"/models/{model['slug']}"}]}}]}}


def check_deployment(body, pins):
    """Structure and pins of one job. Raises ValueError with the first problem."""
    def need(ok, why):
        if not ok:
            raise ValueError(f"{body.get('name')}: {why}")
    need(set(body) == {"name", "market", "replicas", "strategy", "timeout", "job_definition"}, "unexpected deployment fields")
    need((body["strategy"], body["replicas"]) == ("SIMPLE", 1), "not one Simple replica")
    need(body["market"] == pins["market"]["address"] and pins["market"]["vram_gb"] == 24, "not the 24 GB market")
    job = body["job_definition"]
    need((job["version"], job["type"]) == ("0.1", "container"), "wrong schema version")
    need(len(job["ops"]) == 1 and job["ops"][0]["type"] == "container/run", "not one container")
    args = job["ops"][0]["args"]
    need(re.fullmatch(r"docker\.io/[\w./-]+:v[\d.]+@sha256:[0-9a-f]{64}", args["image"]), "image is not pinned by digest")
    need(args["gpu"] is True and args["required_vram"] == 24, "no 24 GB GPU asked for")
    need(all(isinstance(v, str) for v in args["env"].values()), "env values must be text")
    need(max(len(v.encode()) for v in (*args["env"].values(), *args["cmd"])) < MAX_ARGUMENT, "an argument is over 128 KiB")
    need("%%" not in args["cmd"][0] + args["env"]["RESELL_SPEC"], "text that Nosana would replace")
    model = next((m for m in pins["models"] if m["repo"] == args["resources"][0]["repo"]), None)
    need(model and args["resources"][0]["revision"] == model["revision"] and re.fullmatch("[0-9a-f]{40}", model["revision"]), "model commit is not pinned")
    need(model["gated"] is False and "accessToken" not in args["resources"][0], "model needs a token")
    spec = json.loads(args["env"]["RESELL_SPEC"])
    need(set(spec) == {"profile", "chunks", "mints", "seeds", "sampling", "model"}, "unexpected spec fields")
    need(all(c["url"].endswith(f"/chunks/{c['sha256']}.jsonl") for c in spec["chunks"]), "reads something other than sealed chunks")
    return spec


def jobs(pins=None):
    """{file name: deployment} for both profiles and both models."""
    pins = pins or load_pins()
    rows, chunks = sealed_rows()
    return {f"{profile}-{model['slug']}.json": deployment(profile, model, pins, rows, chunks) for profile in PROFILES for model in pins["models"]}


def build():
    target = FOLDER / "jobs"
    target.mkdir(exist_ok=True)
    for name, body in jobs().items():
        (target / name).write_text(json.dumps(body, indent=1, sort_keys=True) + "\n")
        print("wrote", (target / name).relative_to(bench.ROOT))


# Answers

def read_log(text):
    """(start, answers, end) of one job. A cut or edited log fails here."""
    lines, rows, at = [], [], 0
    while (at := text.find(MARK + "{", at)) >= 0:  # engine messages may sit between rows, with or without line breaks
        row, end = json.JSONDecoder().raw_decode(text, at + len(MARK))
        lines.append(text[at + len(MARK):end])
        rows.append(row)
        at = end
    kinds = Counter(row["type"] for row in rows)
    if kinds["start"] != 1 or kinds["end"] != 1 or rows[-1]["type"] != "end":
        raise ValueError("The job log is not complete")
    digest = sha256(b"".join(line.encode() + b"\n" for line, row in zip(lines, rows) if row["type"] == "answer")).hexdigest()
    answers = [row for row in rows if row["type"] == "answer"]
    if len(answers) != rows[-1]["answers"] or digest != rows[-1]["answers_sha256"]:
        raise ValueError("Answers in the job log do not match their hash")
    return rows[0], answers, rows[-1]


def ingest(body, log, receipt, target, pins=None):
    """Check one finished job against its definition and write its answers as sealed chunks with a manifest."""
    pins = pins or load_pins()
    spec = check_deployment(body, pins)
    start, answers, end = read_log(log)
    model = next(m for m in pins["models"] if spec["model"]["id"].startswith(m["repo"] + "@"))
    if (start["model_id"], start["model_digest"], start["profile"]) != (spec["model"]["id"], model_digest(model), spec["profile"]):
        raise ValueError("The job ran a different model than its definition")
    if start["job_id"] != receipt["job_id"]:
        raise ValueError("The log belongs to another job")
    receipt = {**receipt, "container_digest": pins["container"]["digest"], "model_digest": start["model_digest"],
               "gpu_type": start["gpu_type"], "latency_seconds": end["latency_seconds"]}
    if set(receipt) != set(RECEIPT_KEYS) or any(receipt[k] is None for k in RECEIPT_KEYS):
        raise ValueError(f"A receipt has exactly these fields, none empty: {', '.join(RECEIPT_KEYS)}")
    wanted = {c["sha256"] for c in spec["chunks"]}
    prompts = {(r["run_id"], r["mint"]): r["prompt"] for r in sealed_rows()[0]
               if r["chunk"] in wanted and (spec["mints"] is None or r["mint"] in spec["mints"])}
    expected = {(*key, repeat, seed) for key in prompts for repeat, seed in enumerate(spec["seeds"], 1)}
    got = Counter((a["run_id"], a["mint"], a["repeat"], a["seed"]) for a in answers)
    if set(got) != expected or max(got.values()) != 1:
        raise ValueError(f"{len(expected - set(got))} answers are missing, {sum(got.values()) - len(got)} are repeated")
    rows = [{"type": "receipt", "model_id": start["model_id"], "profile": spec["profile"], **receipt}]
    for a in sorted(answers, key=lambda a: (a["run_id"], a["mint"], a["repeat"])):
        prompt = prompts[a["run_id"], a["mint"]]
        if sha256(prompt.encode()).hexdigest() != a["prompt_sha256"]:
            raise ValueError(f"{a['mint']}: the model was asked something else")
        rows.append({"type": "answer", "job_id": receipt["job_id"], "model_id": start["model_id"], "prompt": prompt,
                     **{k: a[k] for k in ("run_id", "mint", "repeat", "seed", "response", "finish_reason", "output_tokens")}})
    chunks = split(rows)
    digests = [sha256(c).hexdigest() for c in chunks]
    folder = target / f"{spec['profile']}-{model['slug']}"
    (folder / "chunks").mkdir(parents=True)
    for digest, chunk in zip(digests, chunks):
        (folder / "chunks" / f"{digest}.jsonl").write_bytes(chunk)
    manifest = {"profile": spec["profile"], "model_id": start["model_id"], "receipt": receipt, "answers": len(answers), "repeats": len(spec["seeds"]),
                "chunk_sha256s": digests, "chunk_tx_ids": [None] * len(digests), "merkle_root": merkle_root(digests),
                "sealed_inputs": sorted(wanted)}
    (folder / "manifest.json").write_bytes(canonical(manifest))
    return manifest


# Dry run

def runner_module():
    spec = importlib.util.spec_from_file_location("resell_runner", FOLDER / "runner.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stand_in(_spec, prompts):
    """Answers made from the prompt's hash. They only exercise the code; nothing is written to bench/ or printed as a score."""
    return [(("buy" if sha256(f"{seed}{p}".encode()).digest()[0] % 2 else "refuse") + "\nSTAND-IN, not a model.", "stop", 9) for p, seed in prompts], 0.0, 0.0


def rehearse(body, pins, target):
    """Run the container's own code on one job with stand-in answers and local chunks, then ingest its log."""
    runner, spec = runner_module(), check_deployment(body, pins)
    local = {c["url"]: bench.EVIDENCE / c["run_id"] / "chunks" / f"{c['sha256']}.jsonl" for c in spec["chunks"]}
    log, job_id = io.StringIO(), f"DRY-RUN-{body['name']}"
    with mock.patch.object(runner, "file_sha256", lambda path: spec["model"]["files"][Path(path).name]), \
            mock.patch.dict(os.environ, RESELL_JOB_ID=job_id), redirect_stdout(log):
        print("INFO engine noise between the marked lines")
        runner.main(spec, lambda url: local[url].read_bytes(), stand_in, lambda: "DRY-RUN GPU")
    return ingest(body, log.getvalue(), {"job_id": job_id, "solana_tx": "DRY-RUN", "cost_usd": 0.0}, target, pins)


def no_network(*_args, **_kwargs):
    raise RuntimeError("A dry run must not open a connection")


def dry_run():
    """Build, check, rehearse and ingest every job, with sockets disabled."""
    with mock.patch.object(socket.socket, "connect", no_network), mock.patch.object(socket, "create_connection", no_network), \
            mock.patch.object(socket, "getaddrinfo", no_network):
        pins, before = load_pins(), {p: p.read_bytes() for p in (bench.BENCH / "results.json", bench.BENCH / "failures.jsonl")}
        made = jobs(pins)
        for name, body in made.items():
            if not (FOLDER / "jobs" / name).exists() or json.loads((FOLDER / "jobs" / name).read_bytes()) != body:
                raise SystemExit(f"nosana/jobs/{name} is out of date; run python3 -m resell.nosana build")
        rows, chunks = sealed_rows()
        truth = [t for folder in sorted(bench.EVIDENCE.iterdir()) if folder.is_dir() for t in bench.load_run(folder)[2]]
        print(f"prompts   {check_leaks(rows, truth)} sealed prompts hold only facts visible at T")
        with tempfile.TemporaryDirectory() as folder:
            for name, body in made.items():
                manifest = rehearse(body, pins, Path(folder))
                sizes = [p.stat().st_size for p in (Path(folder) / f"{manifest['profile']}-{name.split('-', 1)[1][:-5]}" / "chunks").iterdir()]
                hours, market = body["timeout"] / 60, pins["market"]
                ceiling = hours * market["usd_per_hour"] * (1 + market["network_fee_percent"] / 100)
                print(f"job       {name}: {manifest['answers']} answers in {len(sizes)} chunks, largest {max(sizes)} of {MAX_CHUNK} bytes, "
                      f"at most {ceiling:.2f} USD at the {body['timeout']}-minute limit")
            results, _, _, _ = bench.build(Path(folder))
        names = [n for n in results["cohorts"]["A_static_trap_at_T"]["baselines"] if n.startswith("open-model")]
        if len(names) != 2 * len(pins["models"]) or not results["model"]["receipts"]:
            raise SystemExit("Stand-in answers did not reach the scoring code")
        print(f"scoring   {len(names)} model rows were filled from stand-in answers in a temporary folder, then discarded")
        if {p: p.read_bytes() for p in before} != before:
            raise SystemExit("The dry run changed a results file")
    print("network   0 calls, 0 USD. Model scores: [PENDING: Nosana GPU run]")


# Live, reached only with --live

def call(method, path, body=None):
    from urllib.request import Request, urlopen  # imported here so a dry run can't open a connection
    key = os.environ.get("NOSANA_API_KEY") or exit("Set NOSANA_API_KEY")
    request = Request(API + path, method=method, data=body and json.dumps(body).encode(),
                      headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "resell-test/1"})
    with urlopen(request, timeout=60) as response:
        return json.loads(response.read())


def submit(profile, only=None, request=call):
    """Create and start one deployment per model. Prints the ids that `fetch` needs."""
    pins, started = load_pins(), []
    for model in pins["models"]:
        if only in (None, model["slug"]):
            body = json.loads((FOLDER / "jobs" / f"{profile}-{model['slug']}.json").read_bytes())
            check_deployment(body, pins)
            started.append(request("POST", "/deployments/create", {**body, "autostart": True})["id"])
            print(model["slug"], "deployment", started[-1])
    return started


def fetch(deployment_id, target, request=call):
    """Read a finished deployment, check that Nosana ran the definition in this repository, and ingest its answers."""
    listed = request("GET", f"/deployments/{deployment_id}/jobs")["jobs"]
    if len(listed) != 1:
        raise SystemExit(f"Expected one job, found {len(listed)}")
    job_id, tx = listed[0]["job"], listed[0]["tx"]
    job = request("GET", f"/deployments/{deployment_id}/jobs/{job_id}")
    if not (job.get("jobResult") or {}).get("opStates"):
        raise SystemExit("The job has no result yet")
    ran = job["jobDefinition"]["ops"][0]["args"]
    body = next((b for b in jobs().values() if b["job_definition"]["ops"][0]["args"]["cmd"] == ran["cmd"]
                 and b["job_definition"]["ops"][0]["args"]["image"] == ran["image"]
                 and b["job_definition"]["ops"][0]["args"]["env"]["RESELL_SPEC"] == ran["env"]["RESELL_SPEC"]), None)
    if not body:
        raise SystemExit("Nosana ran a different definition than the one in this repository")
    log = "".join(entry["log"] for entry in job["jobResult"]["opStates"][0]["logs"] if entry["type"] == "stdout")
    paid = request("GET", f"/jobs/{job_id}")
    fee = 1 + load_pins()["market"]["network_fee_percent"] / 100
    cost = round((paid["timeEnd"] - paid["timeStart"]) / 3600 * paid["usdRewardPerHour"] * fee, 6)  # billed per second at the market rate
    manifest = ingest(body, log, {"job_id": job_id, "solana_tx": tx, "cost_usd": cost}, target)
    print(json.dumps(manifest["receipt"], indent=1))
    return manifest


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build")
    commands.add_parser("dry-run")
    send = commands.add_parser("submit")
    send.add_argument("--profile", choices=PROFILES, required=True)
    send.add_argument("--model", help="one model slug; both by default")
    send.add_argument("--confirm-spend", action="store_true")
    read = commands.add_parser("fetch")
    read.add_argument("deployment_id")
    for live in (send, read):
        live.add_argument("--live", action="store_true")
    args = parser.parse_args(arguments)
    if args.command == "submit" and not (args.live and args.confirm_spend):
        parser.error("a submit spends credits and needs both --live and --confirm-spend; use dry-run otherwise")
    if args.command == "fetch" and not args.live:
        parser.error("a fetch opens a connection and needs --live")
    if args.command == "build":
        build()
    elif args.command == "dry-run":
        dry_run()
    elif args.command == "submit":
        submit(args.profile, args.model)
    else:
        fetch(args.deployment_id, bench.ANSWERS)


if __name__ == "__main__":
    main()
