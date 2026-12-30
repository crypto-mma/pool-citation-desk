"""Runs inside the pinned vLLM container on one Nosana GPU. The job definition carries this file as text.

It asks one open model the sealed prompts and prints every raw answer as a marked JSON line. It reads
the sealed chunks and nothing else, so no label and no transaction after T can reach the model.
Files that do not match their pinned SHA-256 stop the job before the GPU is used.
"""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.request import urlopen

MARK = "RESELL1 "


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def emit(kind, **row):
    line = canonical({"type": kind, **row})
    print(MARK + line + "\n", end="", flush=True)  # one write per row
    return line


def file_sha256(path):
    digest = sha256()
    with open(path, "rb") as file:
        while block := file.read(1 << 24):
            digest.update(block)
    return digest.hexdigest()


def read_prompts(spec, fetch):
    """[(run_id, mint, prompt)] from chunks whose bytes match the hash sealed at C."""
    rows = []
    for chunk in spec["chunks"]:
        body = fetch(chunk["url"])
        if sha256(body).hexdigest() != chunk["sha256"]:
            raise SystemExit(f"Chunk {chunk['sha256']} does not match its sealed hash")
        rows += [(r["run_id"], r["mint"], r["prompt"]) for r in map(json.loads, body.splitlines())]
    wanted = spec["mints"]
    return [r for r in rows if wanted is None or r[1] in wanted]


def vllm_answers(spec, prompts):
    """[(text, finish reason, tokens)] for every prompt, and the seconds spent loading and generating."""
    from vllm import LLM, SamplingParams
    started = time.monotonic()
    model = LLM(model=spec["model"]["path"], tokenizer_mode="hf", dtype="bfloat16", max_model_len=4096, gpu_memory_utilization=0.9, seed=0)
    loaded = time.monotonic()
    chats = [[{"role": "user", "content": prompt}] for prompt, _ in prompts]
    done = model.chat(chats, [SamplingParams(seed=seed, **spec["sampling"]) for _, seed in prompts], use_tqdm=False)
    finished = time.monotonic()
    return [(d.outputs[0].text, d.outputs[0].finish_reason, len(d.outputs[0].token_ids)) for d in done], loaded - started, finished - loaded


def gpu():
    fields = "name,memory.total,driver_version"
    found = subprocess.run(["nvidia-smi", f"--query-gpu={fields}", "--format=csv,noheader"], capture_output=True, text=True, check=True)
    return found.stdout.strip()


def main(spec, fetch, answer=vllm_answers, read_gpu=gpu):
    folder = Path(spec["model"]["path"])
    files = {name: file_sha256(folder / name) for name in sorted(spec["model"]["files"])}
    if files != spec["model"]["files"]:
        raise SystemExit(f"Model files differ from their pins: {sorted(n for n in files if files[n] != spec['model']['files'][n])}")
    tokens = read_prompts(spec, fetch)
    emit("start", job_id=os.environ.get("RESELL_JOB_ID"), profile=spec["profile"], model_id=spec["model"]["id"], gpu_type=read_gpu(),
         model_digest=sha256(canonical(files).encode()).hexdigest(), tokens=len(tokens), repeats=len(spec["seeds"]))
    asked = [(token, repeat, seed) for repeat, seed in enumerate(spec["seeds"], 1) for token in tokens]
    answers, load_seconds, latency_seconds = answer(spec, [(token[2], seed) for token, _, seed in asked])
    digest = sha256()
    for ((run_id, mint, prompt), repeat, seed), (text, reason, size) in zip(asked, answers, strict=True):
        line = emit("answer", run_id=run_id, mint=mint, repeat=repeat, seed=seed, prompt_sha256=sha256(prompt.encode()).hexdigest(),
                    response=text, finish_reason=reason, output_tokens=size)
        digest.update(line.encode() + b"\n")
    emit("end", answers=len(answers), answers_sha256=digest.hexdigest(), load_seconds=round(load_seconds, 3),
         latency_seconds=round(latency_seconds, 3))


def download(url):
    with urlopen(url, timeout=60) as response:
        return response.read()


if __name__ == "__main__":
    main(json.loads(os.environ["RESELL_SPEC"]), download)
