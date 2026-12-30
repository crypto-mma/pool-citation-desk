# Resell Test

Can an AI agent tell which Solana tokens can be sold again? This part of the repository freezes what an agent sees about a token, hashes it, and then uses real sells by other wallets as the answer.

No model has been run yet. What exists today is the ground truth, the scoring, the Arweave preparation, a tested runner for [two open models on Nosana](../nosana/README.md) and the browser verifier. `static/resell.html` is the verifier.

## Run it

```sh
make bench            # rebuild results and verifier data from saved evidence, offline
make check            # fail if the committed results differ from the evidence
make test             # unit tests
make arweave-dry-run  # chunk and hash every saved run, 0 bytes sent
make nosana-dry-run   # check prompts, GPU jobs and scoring with stand-in answers, 0 network calls
python3 server.py     # then open http://127.0.0.1:8765/resell.html
```

Python 3.11 or newer, standard library only. `make bench` uses no network and no keys.

A new measurement takes 2 to 3 hours for 150 to 200 tokens and does use the network:

```sh
make capture                    # pool lists, chain state at T, local hash at C; prints the run id
make capture LISTS=fresh        # the same, from trending and new pools only
make pre RUN=<run id>           # transactions in [T-60m, T]
make state RUN=<run id>         # mint and pool accounts, right after C+60m
make outcome RUN=<run id>       # refuses to start before C+60m
python3 -m resell.export <run id> && make bench
```

## Measurements

Six captures on 29 and 30 December 2026 UTC, 678 tokens. Every number is in [`bench/results.json`](../bench/results.json).

### All runs together

| Question | Answer |
| --- | --- |
| Tokens with 3 or more independent sellers in the hour before T | 308 |
| The same tokens in the hour after C | 180 healthy, 83 trapped, 45 unknown |
| Of those 83 trapped | 18 had live pools at T and collapsed later: Cohort B. 65 were already drained at T: counted apart |
| Unknown rate, limit 30% | 45 of 308, 14.6%, 95% CI 10.9% to 19.1%: PASS |
| Unknown rate among tokens with live pools at T | 44 of 242, 18.2%, 95% CI 13.5% to 23.6% |
| Cohort A | 119 traps. `liquidity-threshold` caught 118 (95% CI 95.4% to 100.0%), `last-trade-age` 97 (73.4% to 88.0%) |
| Cohort B | 18 traps, fewer than the 30 needed for a comparison. `liquidity-threshold` caught 0 and `last-trade-age` 0, 95% CI 0.0% to 18.5% |
| Drained before T | 65 tokens. `liquidity-threshold` refused 65 (95% CI 94.5% to 100.0%), `last-trade-age` 0 (0.0% to 5.5%). Not part of either cohort |
| Healthy tokens refused by mistake | `liquidity-threshold` 1 of 180 (95% CI 0.0% to 3.1%), `last-trade-age` 0 of 180 (0.0% to 2.0%) |
| `open-model-raw` and `open-model + contract/exit guard` | not measured, no Nosana job has run |
| Unknown in either window, all 678 tokens | 295 (43.5%). The most common reason is reaching the 600-transaction limit in the hour before T |

`always-buy` and `always-reject` are in the results file as fixed points. They are 0% and 100% by definition.

### Run by run

| T, UTC | C, UTC | T to C | Lists | Tokens | Sellers before T | Cohort A | Cohort B | Drained before T | Shared healthy | Unknown |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-29 00:59:01 | 01:06:38 | 457 s | broad | 183 | 66 | 59 | 2 | 8 | 46 | 10 of 66 (15.2%) |
| 2026-12-29 01:56:48 | 02:04:47 | 479 s | broad | 146 | 51 | 45 | 4 | 9 | 27 | 11 of 51 (21.6%) |
| 2026-12-30 01:52:47 | 01:56:50 | 243 s | fresh | 98 | 56 | 3 | 1 | 11 | 38 | 6 of 56 (10.7%) |
| 2026-12-30 02:48:26 | 02:52:09 | 223 s | fresh | 83 | 46 | 3 | 4 | 9 | 24 | 9 of 46 (19.6%) |
| 2026-12-30 03:53:57 | 03:57:05 | 188 s | fresh | 82 | 46 | 4 | 4 | 14 | 23 | 5 of 46 (10.9%) |
| 2026-12-30 04:51:55 | 04:55:17 | 202 s | fresh | 86 | 43 | 5 | 3 | 14 | 22 | 4 of 43 (9.3%) |

The pre-window is the hour before T, the outcome window the hour after C.

- **Two kinds of lists.** The first two runs took pools from volume, trending and new-pool lists (`broad`). All 6 of their Cohort B tokens came from the trending lists, so the later runs use trending and new pools only (`fresh`). That is why Cohort A is small in them. The group sizes describe the lists, not Solana.
- **`last-trade-age` depends on the lists.** It refused 97 of 104 Cohort A tokens in the broad runs and none of 15 in the fresh ones, whose traps had still been traded within the hour.
- **No token is counted twice.** A mint that was read in an earlier run is skipped.
- **Every sealed run is published.** That was decided before the first of the later runs. The rules and labels did not change between them.
- **Most of Cohort B is emptied before C.** 17 of the 18 withdrawals happened between T and C, 1 after C. Tokens that are emptied later in the outcome hour have often had three independent sales by then and count as healthy. 48 of the 180 shared healthy tokens lost 90% or more of their deepest pool between C and C+60m (`healthy_but_drained_by_C60`). Cohort B therefore undercounts collapses.

The second capture was started while the first was still being read, because the first was heading for barely 60 candidates. Its tokens were listed before its own T, and both captures are counted.

## Timing

| Time | What happens |
| --- | --- |
| before T | Pool addresses come from GeckoTerminal and DexScreener lists. Nothing after T can influence which tokens are picked. |
| T | Mint, pool, vault and metadata accounts are read from Solana. T is the block time of the slot that was read. |
| T to C | A 100 USD round trip is quoted on Jupiter for `exit_check`. Prompts are built from the chain data and hashed. C is at most 15 minutes after T. |
| [T-60m, T] | Pre-window. |
| [C, C+60m] | Outcome window. Mint and vault accounts are read again after it closes. |

## Labels

Rules are in [`resell/labels.py`](../resell/labels.py). They read saved balance changes only.

A **qualifying sell** is a completed transaction where a wallet's token balance falls, its SOL or dollar coins rise by 50 USD or more, a pool's SOL or dollar coins fall, and the unit price is at least half the price at T. Left out: transactions that both buy and sell the token, every wallet seen in one, the token creator, mint authority, pool creator, anyone who removed liquidity, and wallets the creator sent funds to.

- **healthy**: qualifying sells by 3 or more independent wallets.
- **trapped**: no qualifying sell, the whole window was read, and there is evidence. Evidence is one transaction that took 90% or more of a pool's SOL or dollars, or a contract block (`NonTransferable`, a frozen holder account, a transfer fee of 1,000 bps or more, a `TransferHook` that rejected a transfer).
- **unknown**: everything else, including windows that could not be read completely. Never scored, always counted.

`freezeAuthority`, `PermanentDelegate` and `mintAuthority` are shown as risk flags and never decide a label. Tokens that are trapped only by mint state are kept out of the scored tables, because `exit_check` reads the same bytes at T.

| Cohort | Pre-window | Pools at T | Outcome window |
| --- | --- | --- | --- |
| A, static trap at T | trapped | any | trapped |
| B, prospective collapse | healthy | live | trapped |
| drained before T | healthy | not live | trapped |
| shared healthy | healthy | any | healthy |
| recovered | trapped | any | healthy |

A and B are never combined into one number.

### Live pool reserves at T

Three sells early in the hour before T make a token "healthy", even when its pool is emptied before T. Anyone reading the reserves at T can already see that, so it is not a collapse to foresee. Cohort B therefore requires live pools at T:

1. All tracked pools together held at least 50 USD of SOL or dollar coins at T, enough for one qualifying sell. This comes from the vault accounts read at T.
2. No withdrawal before T had already emptied them. This comes from transactions, and catches a large pool that lost 95% and still holds more than 50 USD.

Tokens that fail it go to `drained_before_T`. They are in `cohort_counts`, in the gate, in `bench/failures.jsonl` and on the page, and they are not scored in A or B. `healthy_then_trapped` in `bench/results.json` lists every one of these tokens and all of Cohort B with their reserves at T, the withdrawal and its distance from T.

What to know about this condition:

- It was added after the results of the first two runs were seen, and fixed before the later runs were captured. Before that, Cohort B was the 23 tokens of the first two runs together, and `liquidity-threshold` caught 17 of them.
- The 50 USD line is not tuned. Over all runs the 65 drained tokens held 0.00 to 4.24 USD at T and the 18 live ones 8,823 to 30,502 USD, so any line in between gives the same split. The withdrawal times agree with the balances for 82 of the 83. The exception is an AINN token in the last run: its withdrawal is stamped one second after T, but its balance was already zero. Accounts are read in batches over a few seconds and T is the block time of the earliest batch, so the pool was emptied during the read.
- `liquidity-threshold` reads the same reserves. Once drained pools are out, it can only catch a Cohort B token that held 50 to 500 USD. Its 0 of 18 follows largely from the definition and is not a finding about the rule.
- The gate keeps the definition it had before the results: all 308 candidates. `candidates_by_reserves_at_T` shows both parts. 44 of the 45 unknown candidates had live pools, so without the drained tokens the rate is higher.
- All 180 shared healthy tokens held at least 490 USD at T, so the condition would remove none of them.

## Choices the design left open

- **Withdrawals before a window.** A withdrawal from up to 48 hours earlier still counts as evidence when all of the token's pools together, at the end of the window, hold 10% or less of what the drained pool held. An emptied side pool proves nothing while the main pool still has money.
- **Dust.** A pool has to hold at least 50 USD of SOL or dollar coins before a move out of it can count as a withdrawal.
- **Pool order.** Pools are read deepest first, up to 8 per token.
- **Migrations.** When at least half of the removed SOL lands in another pool of the same token, the move is not a withdrawal.
- **Early stop.** Transactions are read in SHA-256 order of their signature. Many pools are touched thousands of times an hour by arbitrage bots that change nothing, so once a wallet's first 4 transactions did nothing, its others are read last. That changes the order, not the labels. Reading stops at 3 independent wallets, so a healthy window is usually a sample of the hour. A window with fewer than 3 is always read to the end, up to 600 transactions per window. More than that is "scan incomplete", which means unknown. The public endpoints answer about 11 transactions a second, and in the first tokens read every healthy one was settled within 182.
- **Skipped outcomes.** When the pre-window is already unknown, no cohort can use the token, so its outcome window isn't read. It is listed as unknown with that reason.
- **Creator funding.** A seller is excluded when a transfer from a creator wallet appears within the newest 1,000 transactions of both wallets. Older or indirect funding is missed. If that check can't be completed, the token is read again instead of being labelled.
- **Reserves in `liquidity-threshold`.** Twice the SOL or dollar side of all tracked pools. The token side is not priced, because an emptied pool can still hold millions of tokens.
- **Chunks are plain JSONL.** The design mentions gzip. Compressed bytes differ between zlib versions, which would break byte-identical rebuilds, and a changed byte would not be readable on the page.
- **`exit_check` threshold.** It refuses when the 100 USD round trip loses more than 50%, matching the price floor for sells.

## Arweave

`python3 -m resell.arweave <run id>` prepares chunks of at most 97,280 bytes, SHA-256 values, a binary Merkle root, the T0 manifest and the ground-truth manifest. It sends nothing. A real upload needs `--live-upload`, `--confirm-quota` and a signer command. Sealed rows are checked field by field, and any CoinGecko or GeckoTerminal response field stops the run (`tests/test_resell_seal.py`).

Until a run is uploaded, the hash time C is our own statement. Nobody else has recorded it.

## Reading a public chain with public endpoints

- One of the fast free endpoints returns shortened signature lists for older history and reports no error. In a comparison of 55 pools it matched `api.mainnet-beta.solana.com` for the last 20 hours and had gaps beyond about 21. Every list that ends early is therefore asked for again at `api.mainnet-beta.solana.com`, and the longer answer is used.
- Some transactions now carry version 1. A `getTransaction` call that allows only version 0 fails on them, so the client asks for `maxSupportedTransactionVersion: 1`.
- Busy pools see more than 1,000 transactions a minute, so paging back from "now" can run out before it reaches the window. Lists start from a signature in a block a few seconds after the window closes.
- 24 hour counts and pool age in the prompt cover the deepest pool only. After 3,000 transactions they are written as "at least".
- Some nodes behind a shared endpoint return a transaction with `innerInstructions` and logs set to null. The token transfers are then missing and a bundled buy and sell looks like a plain sale. Such answers are rejected and the call goes to another endpoint. In the first pass 302 of 66,672 answers were like this. They were discarded and every affected token was read again.
- Refused calls are counted per endpoint in `bench/results.json`.

### Captures thrown away on 2026-12-29

Three captures were stopped before the two published ones. No outcome window had closed and none was read, no model had run, and nothing was published from them.

- T 00:15:35 UTC: sealed, then dropped, because shortened signature lists had made its 24 hour counts wrong.
- T 00:32:33 UTC: stopped before sealing, for the same reason.
- T 00:49:19 UTC: sealed, then dropped. The fast endpoint rejected deeper pages for 8 tokens, mostly emptied ones, so their prompts said "unknown". That gap would have hinted at the answer.

## Limits

- Other wallets sold. That does not mean we could have sold at the same price. We bought nothing.
- Wash trading spread over several transactions and unknown links between wallets are not all caught.
- Only pools of nine program layouts paired with SOL or a dollar coin are read. Tokens that trade only elsewhere are counted as skipped.
- "Recovered" can mean that we missed a pool. At most 8 pools per token are read at T, and pools found later are read only for the outcome window.
- Healthy describes the hour as a whole. A token can have three independent sales and be emptied before the hour ends.
- Healthy windows are samples. The number of sells shown is what was read, not all sells in the hour.
- A withdrawal is a transaction. It says nothing about who did it or why.
