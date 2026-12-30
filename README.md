# Pool Citation Desk · Ghost Price Census

**Which Solana prices and volumes are safe to quote?** The **Ghost Price Census** measures it across the market. It ranks Solana pools by reported 24-hour volume, finds the near-empty pools that report millions in "volume", and finds pool prices nobody traded at. It then confirms the flagged pools on Solana mainnet and checks whether CoinGecko's aggregate price was fooled. Every number is recomputed from stored provider bytes with a receipt. The **Desk** turns one reported price into a one-link verdict for a moderator.

[Open the Ghost Price Census](https://crypto-mma.github.io/pool-citation-desk/census.html) · [Watch the 2:53 demo video](https://youtu.be/kcrBqsSJNww) · [Open the Desk](https://crypto-mma.github.io/pool-citation-desk/) · [Submission draft](docs/SUBMISSION.md) · [Demo script](docs/DEMO_SCRIPT.md)

Also in this repository: the [Resell Test](docs/RESELL_TEST.md), which checks whether a bought Solana token can be sold again, with a [browser verifier](https://crypto-mma.github.io/pool-citation-desk/resell.html).

Quick local verification (Python 3.11+ standard library only, no API key required):

```sh
python3 -m unittest discover -s tests -v && python3 census/replay.py && python3 server.py
```

### Judging criteria evidence map (Long Tail: Analytics, Data & Media)

Each official criterion from the [Superteam Earn track listing](https://superteam.fun/earn/listing/long-tail-analytics-data-and-media-with-coingecko-data) maps to live links, code lines, and reproducible commands:

| Official criterion (verbatim) | Evidence in this repository and live site |
| --- | --- |
| **Usefulness:** a real problem for a specific user. Would someone use it next week? | Built for Solana moderators, newsletter writers, and bot builders before quoting a pool price or volume. One-click live mint check with lookalike, implausible-volume, and HTTP 429 guards on [census.html](https://crypto-mma.github.io/pool-citation-desk/census.html) ([census.js#L55-L72](static/census.js#L55-L72), [census.js#L361-L484](static/census.js#L361-L484)), plus one-link moderator notices in [the Desk](https://crypto-mma.github.io/pool-citation-desk/). |
| **Coingecko data at work:** the data drives the product, and it's used well. | Three CoinGecko endpoints drive every number: top pools sorted by 24h volume ([capture.py#L187](census/capture.py#L187)), per-token pools ([capture.py#L202](census/capture.py#L202)), and `/simple/token_price/solana` aggregate prices ([capture.py#L208](census/capture.py#L208), [reader.js#L9](static/market-reference/reader.js#L9), [server.py#L233-L285](server.py#L233-L285)). Pro/Analyst and Demo key headers are wired in [capture.py#L66-L85](census/capture.py#L66-L85) and verified live with the Analyst key in GitHub Actions run [48512244486](https://github.com/crypto-mma/pool-citation-desk/actions/runs/48512244486) (commit `5a1a0b0`, `CoinGecko API (pro key)`, 107/107 HTTP 200, 91 requests to `pro-api.coingecko.com`). |
| **Execution:** it works end to end, and a judge can run it from the README. | Zero-login live GitHub Pages site, zero-dependency Python 3.11+ server, 128 automated tests (`python3 -m unittest discover -s tests -v`), offline byte-exact recomputation (`python3 census/replay.py`), fail-closed publish gate ([capture.py#L149-L155](census/capture.py#L149-L155)), and scheduled 4-hour cron ([census.yml](.github/workflows/census.yml)). |
| **Solana integration:** meaningful use of Solana: onchain data, wallets, payments, programs, Actions or Blinks. | Read-only Solana mainnet finalized RPC checks cross-verify flagged pools: `getMultipleAccounts` ([capture.py#L226-L236](census/capture.py#L226-L236)), `getTokenAccountsByOwner` wrapped-SOL vault balances ([capture.py#L243-L246](census/capture.py#L243-L246), [analyze.py#L60-L68](census/analyze.py#L60-L68)), and `getSignaturesForAddress` ([capture.py#L248-L250](census/capture.py#L248-L250)). The Desk validates 32-byte base58 mints and 64-byte transaction signatures ([analysis.py#L11-L19](analysis.py#L11-L19), [analysis.py#L189-L210](analysis.py#L189-L210)). |
| **Design and demo:** clear UX and a clear 3-minute story. | Census-first layout with charts, run-by-run trend, lookalike badges, one-click live sample checks, bilingual Desk (`EN`/`KO`), and a [2:53 1080p demo](https://youtu.be/kcrBqsSJNww) (updated hybrid Flow Ultra intro + v2 live-recorded demo) with English narration, calm background music, and English captions ([DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)). |
| **This track's lens:** is the insight original and accurate, and would people share it? | 70 of the top 100 Solana pools hold under $1,000 yet report $716.3M in 24h volume (69 to 73 across 5 published runs), confirmed on chain down to 82 lamports (`0.000000082 SOL`). Ships a 1200x675 PNG share card, 4-post X thread, and auto-updating `iframe` embed (`census.html?embed=1`). |

### Architecture

```text
  **CoinGecko API** (onchain top pools, token pools, /simple/token_price)
        + Solana mainnet finalized RPC (getMultipleAccounts, vaults, signatures)
                          |
                          v
        census/capture.py (publish gate: 5/5 top pages, <=15% errors; fails -> skipped.json)
                          |
                          v
        static/census/objects/<sha256>.json + runs/<run>.json  (immutable receipts)
                          |
                          v
        census/replay.py  (offline deterministic recomputation -> static/census/latest.json)
                          |
                          v
        GitHub Pages: census.html (charts, trend, PNG card, embed, live mint check)
                      index.html  (Desk: EN/KO moderator verdict + SHA-256 evidence viewer)
```

**Latest recorded census at the time of writing** (run `20261210T091308Z`, `2026-12-10T09:13:08Z` to `09:15:05Z`, `CoinGecko API (pro key)`, Solana slot 479,745,117, 107/107 HTTP 200 across 91 `pro-api.coingecko.com` calls and 16 Solana RPC calls, GitHub Actions run [48512244486](https://github.com/crypto-mma/pool-citation-desk/actions/runs/48512244486), commit `5a1a0b0`). The live page always shows the newest published run:

- 70 of the top 100 Solana pools by reported 24h volume hold under $1,000 of reserve, yet report $716.3M of volume between them. Either that volume was priced off near-zero depth or the pools were drained during the day; either way it is not a figure to quote.
- On chain, STRN / SOL (reported $47.6M of 24h volume) held 0.000000082 SOL in its own vault at finalized slot 479,745,120.
- 17 of the 25 tokens leading that ranking have no pool that passes a basic activity and depth check (1 trade, $100 volume, $1,000 reserve, average trade under $1M). CoinGecko lists an aggregate price for 0 of those 17.
- Ghost prices: 5 of 26 quotable tokens have a pool quoting 5%+ away from their liquid pool with zero trades in 24h (26 pools). Worst: a DRIFT pool on Meteora at 151× the liquid price.
- CoinGecko's aggregate price ignored them: for all 5 listed tokens with ghost pools (`TNSR`, `MEW`, `DRIFT`, `SKHY`, `MU`) it stayed within 0.4% (max 0.41%) of the liquid pool.

A GitHub Actions job (`.github/workflows/census.yml`) is scheduled to capture a new run every 4 hours, replay it, run the tests, commit it as `github-actions[bot]`, and republish Pages. Runs 1 and 2 were captured by hand, run 3 by manual dispatch, and run 4 by scheduled cron on the key-free public hosts (the [2:53 demo video](https://youtu.be/kcrBqsSJNww) pairs a hybrid Flow Ultra intro with the v2 live-recorded walkthrough on run 5, `20261210T091308Z`, in the Census Editorial redesign). Run 5 (`20261210T091308Z`, commit `5a1a0b0`, GitHub Actions run [48512244486](https://github.com/crypto-mma/pool-citation-desk/actions/runs/48512244486)) ran authenticated with the CoinGecko Analyst key (`CoinGecko API (pro key)`). It returned 107/107 HTTP 200 responses (91 to `pro-api.coingecko.com`, 16 to Solana mainnet RPC) in 1 minute 57 seconds. If the providers fail (incomplete ranking or more than 15% failed requests), nothing is published and the attempt is logged in `static/census/skipped.json` (1 skipped attempt so far). The page's "Run by run" charts show every published run.

Published runs when this README was written: 20261209T072718Z: 70/100 near-empty, $765.3M, 22 ghost pools · 20261209T074723Z: 71/100 near-empty, $772.1M, 22 ghost pools · 20261209T115956Z: 73/100 near-empty, $755.4M, 23 ghost pools · 20261210T032208Z: 69/100 near-empty, $748.0M, 23 ghost pools · 20261210T091308Z: 70/100 near-empty, $716.3M, 26 ghost pools (`CoinGecko API (pro key)`).

![Ghost Price Census share card](screenshots/09-share-card.png)

## Ghost Price Census (built 9 December 2026)

Who it's for: moderators, newsletter writers and bot builders who repeat "the price" or "the volume" of a Solana token. Next week they can open the page, or paste a mint, before they quote a number.

- **Near-empty pools:** the top 100 Solana pools sorted by `h24_volume_usd_desc`. A pool reporting under $1,000 of reserve is flagged. Order-book markets (Manifest, Phoenix, OpenBook) hold no pooled reserve by design and are excluded. Each SOL-paired flagged pool's own wrapped-SOL vault is read on Solana mainnet. For the first three, the time of their newest transaction signature is read too.
- **Ghost prices:** two cohorts of tokens. One is the first 25 distinct tokens of that ranking. The other is a fixed list of established Solana tokens, chosen before any run and excluding the Desk's own examples. For each token, every pool on its first page is compared with its liquid pool, meaning its eligible pool with the largest reserve. A ghost is 5%+ away and has zero trades in 24 hours.
- **CoinGecko as the filter:** each token's CoinGecko aggregate USD price is compared with its liquid pool. This shows whether the aggregate ignored the ghost pools, and whether CoinGecko lists the tokens behind the near-empty pools at all.
- **Share:** a 1200x675 PNG card, a four-post X thread and an `<iframe>` embed (`census.html?embed=1`) are generated from the same numbers. The embed loads `latest.json` on every view, so it shows each new published run.
- **Live:** paste any mint or click a sample button under "Check any token now". The browser reads its pools and CoinGecko's aggregate directly and applies the same rules, plus lookalike character/ticker, implausible-volume, and HTTP 429 rate-limit guards ([census.js#L55-L72](static/census.js#L55-L72), [census.js#L361-L484](static/census.js#L361-L484)). A test runs the browser code against the Python rules.

Reproduce or refresh it:

```sh
python3 census/capture.py          # ~15 to 25 minutes on the key-free public hosts (paced to avoid HTTP 429); writes static/census/
python3 census/replay.py           # recompute latest.json from the stored bytes, no network
COINGECKO_API_KEY=... COINGECKO_API_PLAN=pro python3 census/capture.py   # with the hackathon Analyst key
```

Limits: these are snapshots of the first page of pools only. Reserves are not executable sale proceeds. High volume on a near-empty pool shows the figure cannot be quoted as money at depth; a pool drained during the day looks the same, and the tool does not identify who traded. Runs 1 through 4 ran on the key-free public hosts, and run 5 (`20261210T091308Z`, commit `5a1a0b0`, GitHub Actions run [48512244486](https://github.com/crypto-mma/pool-citation-desk/actions/runs/48512244486)) measured authenticated CoinGecko Analyst key access (`CoinGecko API (pro key)`, 107/107 HTTP 200, 91 requests to `pro-api.coingecko.com`). The Desk's separate free Demo key path (`COINGECKO_DEMO_API_KEY`) has not yet been measured with a live Demo key. Zero external users participated.

## Resell Test

A separate module that asks a different question: can a bought token be sold again within the hour? It freezes what a trading agent would see about a token, hashes it, and scores answers against real sells by other wallets on Solana. No model has been run yet, and nothing has been uploaded to Arweave.

Open the [browser verifier](https://crypto-mma.github.io/pool-citation-desk/resell.html) to recompute the hashes in your browser and change one byte. Tokens that were already trapped, tokens that collapsed later, and tokens whose pool was drained before we looked are counted separately. Rules, timing and limits are in [docs/RESELL_TEST.md](docs/RESELL_TEST.md). `make bench` rebuilds every number offline from [bench/evidence](bench/evidence). The runner for two pinned open models on a Nosana GPU is in [nosana](nosana/README.md); `make nosana-dry-run` checks it with stand-in answers and no network.

## The Desk

A tool for Solana community moderators deciding whether a reported pool price belongs in an announcement. Paste a pool address, compare the same mint across pools, inspect the latest trades, and copy a short verdict with one permanent evidence link. The interface is in English by default; add `?lang=ko` or use the EN/KO switch in the header for Korean (the choice is remembered in a cookie). The copied notice follows the chosen language. Numbers, UTC times and the evidence link are identical in both.

In the saved SAMO example, a pool displayed **57.05×** the comparison price and recorded **zero trades** in 24 hours. The comparison pool recorded **412 trades and $3,017.53**. The app recommends withholding the reported price. These figures describe the observation on **2 December 2026 at 04:45:48 UTC**. On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com).

## Open the public demo

[Open Pool Citation Desk](https://crypto-mma.github.io/pool-citation-desk/). Start with SAMO, check its timestamp, copy the moderator notice, then open its evidence link to verify the price comparison against the original responses. Three saved cases and a fourth, partially rate-limited observation can be replayed on mobile or desktop.

Under **Where these numbers come from**, the **CoinGecko market reference** is the aggregate USD price for the selected mint. **Refresh live price** requests the latest quote directly from CoinGecko without an API key. The quote shows the provider timestamp and the time this browser read it. The recorded quote includes its raw response and a request receipt. Switching between them leaves the historical pool verdict and trades intact. A missing quote or rate limit leaves the reference price unavailable. The Python server also supports new pool-level lookups.

## Run and reproduce

Use Python 3.11+ and a browser. The app and its tests use the Python standard library. Extract the source ZIP, enter the directory containing `server.py`, then run:

```sh
python3 -m unittest discover -s tests -v
python3 server.py
```

Open [the local app](http://127.0.0.1:8765/). It binds to loopback. Press Ctrl+C to stop. [Optional server environment](.env.example) documents the supported variables. Set them in the server process environment before starting. The app does not read a dotenv file.

1. Keep **Saved observations** selected. Enter `DpN1dwfsCMPhsrTBpUv9xoU3UjLxR4JPxj6KhjgzaL5A` and press **Check**. A is the reported pool. Compare the USD price, 24-hour trades, volume and reserve with B/C. **Latest recorded trades** shows the latest matching trades, timestamps and explorer links.
2. Press **Copy notice**, or **Open evidence**. The copied text ends with one link. Open it and compare each request's original URL, UTC collection time, HTTP status and raw response; each raw response opens in a viewer that recomputes its SHA-256. When clipboard access fails, the app selects the notice for manual copying. A loopback link opens only on the device that created it.
3. Switch saved cases with **BONK**, **MOTHER** or **Archived 429**. For other mainnet pools, enter their address, choose **Live API**, the data provider, and the base or quote mint. A live error offers a saved example. Editing the address or changing provider invalidates the previous answer. Switching language re-renders the current result without a new request.
4. For a path-mounted local server, run `python3 server.py --port 8766 --base-path /desk/pools`. Start at `http://127.0.0.1:8766/desk/pools/`. Links inherit the browser origin and mount. Offline saved replay is available after the service worker has cached the saved responses.

## How CoinGecko API is used

**Census.** CoinGecko data produces both findings. The onchain endpoints are [top pools](https://docs.coingecko.com/reference/top-pools-network) sorted by 24h volume ([capture.py#L187](census/capture.py#L187)) and [pools by token](https://docs.coingecko.com/reference/top-pools-contract-address) ([capture.py#L202](census/capture.py#L202)). They supply prices, 24h trades, volume and reserve. [Token price by contract address](https://docs.coingecko.com/reference/simple-token-price) ([capture.py#L208](census/capture.py#L208)) supplies the aggregate price that each pool is judged against. Without a key, the onchain calls go to the GeckoTerminal public host, which serves the same CoinGecko onchain dataset. With `COINGECKO_API_KEY` and `COINGECKO_API_PLAN=pro|demo` in the environment ([capture.py#L66-L85](census/capture.py#L66-L85)), every call goes to the CoinGecko API host with the official header. The key never appears in a URL, receipt or file. Run 5 (`20261210T091308Z`, commit `5a1a0b0`, GitHub Actions run [48512244486](https://github.com/crypto-mma/pool-citation-desk/actions/runs/48512244486)) verified the Analyst key path live (`CoinGecko API (pro key)`). It returned 107/107 HTTP 200 across 91 requests to `pro-api.coingecko.com` and 16 Solana RPC calls in 1 minute 57 seconds.

**Desk.** The pool comparisons use on-chain DEX data. The separate market reference reads CoinGecko's [token price by contract address](https://docs.coingecko.com/reference/simple-token-price) ([reader.js#L9](static/market-reference/reader.js#L9)) with the exact Solana mint, USD currency and the provider's last-update timestamp. Each saved market reference is verified against its SHA-256 receipt and raw bytes. Saved examples and the default live provider use GeckoTerminal. The **CoinGecko Demo** live option calls CoinGecko Onchain directly ([server.py#L233-L285](server.py#L233-L285)). Each provider supplies pool detail, first-page token pools and recent trades via its own host. The notice and immutable report identify which provider supplied the observation. On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com). The direct option is powered by [CoinGecko API](https://www.coingecko.com/en/api/). [Provider relationship](https://www.geckoterminal.com/dex-api) · [GeckoTerminal API](https://api.geckoterminal.com/docs/index.html) · [Attribution guide](https://brand.coingecko.com/resources/attribution-guide)

| Live selection | HTTPS GET base | Access |
| --- | --- | --- |
| GeckoTerminal | `https://api.geckoterminal.com/api/v2/networks/solana` | Public, no key |
| CoinGecko Demo | `https://api.coingecko.com/api/v3/onchain/networks/solana` | Optional server environment variable `COINGECKO_DEMO_API_KEY` sent only as the official Demo header |

| Suffix appended to the selected base | Fields used | Official Demo reference |
| --- | --- | --- |
| `/pools/{pool}` | Exact pool address, DEX, base and quote mints | [Pool by address](https://docs.coingecko.com/demo/reference/pool-address) |
| `/tokens/{mint}/pools?page=1` | Same-mint USD prices, buys, sells, USD volume and reserve | [Pools by token](https://docs.coingecko.com/demo/reference/top-pools-contract-address) |
| `/pools/{pool}/trades` | Mint side, USD execution price, UTC block time and transaction signature | [Latest trades](https://docs.coingecko.com/demo/reference/pool-trades-contract-address) |

With an authorized free Demo key set in the server environment, restart, select **Live API** and **CoinGecko Demo**, check SAMO and open the evidence page. Confirm HTTP 200 from the CoinGecko host for all three request types, with matching raw bytes and times. Anonymous checks of all three returned HTTP 401 on 2 December 2026 UTC. A real authenticated success has yet to be measured. Keys never belong in the browser, URL, report or source tree. Transport uses a fixed HTTPS destination and rejects redirects. [Demo authentication](https://docs.coingecko.com/demo/reference/authentication)

A pool qualifies with at least 1 trade, $100 in 24-hour volume and $1,000 in reserve. Corroboration requires the reported pool and an eligible pool on a different DEX within 1% of the reported price. Only the first returned page is sampled. Exact base/quote mint matching selects the correct USD price, including for quote-side tokens. A missing value, an empty trade response and an explicit zero trade count have distinct meanings. A reserve figure does not determine executable sale proceeds.

## How Solana is used

**Census.** For every flagged pool, the app calls `getMultipleAccounts` on Solana mainnet at `finalized` commitment ([capture.py#L226-L236](census/capture.py#L226-L236)). This proves the account exists and names its owner program, for example PumpSwap AMM, Orca Whirlpool or Meteora DLMM. For SOL-paired near-empty pools it calls `getTokenAccountsByOwner` on the pool to read the wrapped-SOL its vault really holds ([capture.py#L243-L246](census/capture.py#L243-L246), [analyze.py#L60-L68](census/analyze.py#L60-L68)). For the first three, it calls `getSignaturesForAddress` (limit 100) to show when the empty pool last transacted ([capture.py#L248-L250](census/capture.py#L248-L250)). Every RPC request and response is stored with its receipt, and the slot is printed on the page.

**Desk.** Pool accounts and token mints are case-sensitive, 32-byte base58 addresses on Solana mainnet ([analysis.py#L11-L19](analysis.py#L11-L19)). For each recent trade, the app matches the mint on the from/to side and validates the 64-byte signature before linking to Solana Explorer ([analysis.py#L189-L210](analysis.py#L189-L210)). Two pools can show the same transaction. In the saved SAMO case, the two 04:44:28 UTC records share one signature. The app reads on-chain observations without connecting a wallet. [Solana accounts](https://solana.com/docs/core/accounts) · [Recorded SAMO transaction](https://explorer.solana.com/tx/5pGb1syT2ThS3Nu6My8sGYxLdpXnN6NDee1tDpBejLXbeiDz3uY3SSxtahPMoVGvbzxGvpwuqo1GvMaB6ZL5eXZf)

## Evidence and scope

[Saved responses](evidence/) preserve the GeckoTerminal bytes and per-request receipts. The [archived partial observation](archives/partial/requests.tsv) preserves four attempted requests from 2 December 2026. The Raydium SAMO/RAY trade call returned HTTP 429. The following Orca SAMO/USDC trade lookup was skipped. Both trade details remain unknown.

Each `reports/{sha256}` URL identifies the HTML bytes. One evidence page holds the English record (shown by default) and the Korean record (`#ko`), so both languages share one link. Its raw and receipt links also include their SHA-256 digests. New live reads create new observations. Keep `POOL_OBSERVATIONS_DIR` on persistent storage outside release directories to retain old links across server restarts and new releases. The default store is `.observations` beside the server. The standard WSGI entry point is `server:application`. A failed write returns HTTP 507 without issuing a new evidence link.

## Static hosting hooks

All app URLs are relative, so the desk works under a sub-path (for example `https://host/pool-citation-desk/`). A static host can define these before `app.js` loads:

- `window.poolDeskFetch(url, options)` replaces `fetch` for `./api/cases` and `./api/check`.
- `window.poolDeskHosting = {mode: "archive"}` hides the live option, so every result is labelled as a saved observation with its original capture time.
- `window.poolDeskMarket.recorded(mint)` / `.live(mint)` may return `{usd, updatedAt, observedAt, mode, source, raw, receipt, status}`. The value appears as one "CoinGecko market reference" row in the provenance section with its own timestamp, separate from the pool prices and the verdict. A missing value or an HTTP error shows one quiet line instead.

## Built from 1 December 2026 onward

All code in this repository was written from 2 December 2026 onward (first commit `92ef2df` on 4 December KST; zero code existed before 1 December 2026). The working desk was built on 2 and 3 December KST. On 4 December KST the interface became English-first with a Korean switch, and the evidence page was rewritten as a bilingual receipt. It adds mint-side comparison and trade deduplication, three evidence-based replays, live lookups, partial-response handling, a one-link moderator notice, immutable observation pages, a direct CoinGecko Demo provider and a WSGI entry point with a configurable permanent store. Source market snapshots were collected on 2 December UTC. Zero real users participated. Changes in moderation time and accuracy have not been measured.

On 9 and 10 December KST the Ghost Price Census was added. It includes `census/` for capture, pure analysis and offline replay, `static/census.*`, `tests/test_census.py`, the Solana RPC checks, the scheduled GitHub Actions workflow, the share card, thread, embed, and live mint check with lookalike and rate-limit guards.

## Screens

| Census · headline and key figures | Census · near-empty pools confirmed on chain |
| --- | --- |
| ![Ghost Price Census headline](screenshots/06-census.png) | ![Near-empty pools with on-chain vault balances](screenshots/07-census-proof.png) |

| Census · ghost prices | Desk · timestamped evidence receipt |
| --- | --- |
| ![Ghost prices table](screenshots/08-census-ghosts.png) | ![Timestamped evidence receipt for the SAMO observation](screenshots/05-evidence.png) |

On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com). Market reference powered by [CoinGecko API](https://www.coingecko.com/en/api).

## License

[MIT](LICENSE)
