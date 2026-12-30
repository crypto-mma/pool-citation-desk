# Open models on a Nosana GPU

No job has run yet. This folder holds everything the first one needs. Costs below are limits, not measurements.

```sh
make nosana-dry-run   # checks prompts, jobs, log reading and scoring with stand-in answers; 0 network calls, 0 USD
```

## What is pinned

Checked on 2026-12-30 against the Hugging Face API, Docker Hub and the Nosana markets API. The values are in [`pins.json`](pins.json).

| Item | Pin |
| --- | --- |
| Model 1 | [`Qwen/Qwen2.5-7B-Instruct`](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) at commit `a09a354`, Apache-2.0, not gated, 15.2 GB |
| Model 2 | [`mistralai/Mistral-7B-Instruct-v0.3`](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3) at commit `c170c70`, Apache-2.0, not gated, 14.5 GB |
| Container | `docker.io/vllm/vllm-openai:v0.32.0` by digest `sha256:befccf0e...`, the version Nosana's own job templates use |
| GPU | `nvidia-3090` market, 24 GB, 0.1745 USD an hour plus the 10% network fee listed there |

Every model file has a SHA-256 in `pins.json`. The container hashes the files again and stops before loading the model if one differs.

Why these two:

- They come from two companies and two architectures, and both fit in 16-bit weights on one 24 GB GPU.
- Neither needs an account or a token. `meta-llama/Llama-3.1-8B-Instruct` is gated by manual approval: its files answer HTTP 401 without a login. A job with that model would need a personal token inside a job definition that Nosana stores publicly.
- `allenai/OLMo-2-1124-7B-Instruct` is also open and not gated. In this vLLM version it runs only through the general Transformers fallback, while Qwen2 and Mistral have their own implementations.

## What a job does

[`runner.py`](runner.py) travels inside the job definition as text. It downloads sealed prompt chunks from this repository, checks each against the SHA-256 that was sealed at C, and asks the model every prompt three times with seeds 1, 2 and 3 at temperature 0.7. At temperature 0 the three answers would be one answer. It reads no labels, no ground truth file and no transaction.

One job runs one model with the Simple strategy and one replica, so it stops when the batch ends.

| Profile | Tokens | Answers per model | Time limit | Cost limit per model |
| --- | --- | --- | --- | --- |
| `pilot` | 16 from the first run, picked by the hash of their address | 48 | 60 minutes | 0.19 USD |
| `full` | every token of every saved run | 3 per token | 120 minutes | 0.38 USD |

The pilot shows whether the container starts, how long it takes, what it costs and whether its Solana transaction opens in an explorer. Its answers are stored and never scored.

## Running it

This spends Nosana credits. It needs an API key in `NOSANA_API_KEY`, and the sealed chunks have to be on the public `main` branch. The pilot uses only chunks that are already there.

```sh
python3 -m resell.nosana submit --profile pilot --live --confirm-spend   # prints one deployment id per model
python3 -m resell.nosana fetch <deployment id> --live                    # after the job ends
python3 -m resell.nosana submit --profile full --live --confirm-spend
make bench
```

`submit` and `fetch` were tested against answers built from the published API schema, not against the live service.

`fetch` compares the definition Nosana ran with the one in this repository, checks that no answer is missing, and writes `bench/model-answers/<profile>-<model>/`:

- a receipt with `job_id`, `solana_tx`, `container_digest`, `model_digest`, `gpu_type`, `latency_seconds` and `cost_usd`,
- every prompt and every raw answer as JSONL chunks of at most 97,280 bytes, with their SHA-256 values and Merkle root, ready for Arweave.

`cost_usd` is run time multiplied by the market's hourly rate and fee. Compare it with the credit balance after the pilot.

## Scoring

`make bench` takes the majority of the three answers. Each model gets its own `open-model-raw` row and its own `open-model + contract/exit guard` row, in Cohort A and Cohort B separately. An answer that is neither buy nor refuse does not count as buy, and `answers_not_buy_or_refuse` reports how many there were.

## What these answers can prove

The prompts of the saved runs were hashed before the outcome hour. Model answers to them are made afterwards. The models were published before these tokens were captured, so they can't know the outcome, but "the answer was sealed first" is only true for a future run where the job finishes before C. The pilot's run time shows whether a job fits in the 15 minutes between T and C.
