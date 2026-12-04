# Pool Citation Desk · 풀 대조실

A Korean-language tool for Solana community moderators deciding whether a reported pool price belongs in an announcement. Paste a pool address, compare the same mint across pools, inspect the latest trades, and copy a short verdict with one permanent evidence link.

In the saved SAMO example, a pool displayed **57.05×** the comparison price and recorded **zero trades** in 24 hours. The comparison pool recorded **412 trades and $3,017.53**. The app recommends withholding the reported price. These figures describe the observation on **2 December 2026 at 04:45:48 UTC**. On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com).

## Run and reproduce

Use Python 3.11+ and a browser. The app and its tests use the Python standard library. Extract the source ZIP, enter the directory containing `server.py`, then run:

```sh
python3 -m unittest discover -s tests -v
python3 server.py
```

Open [the local app](http://127.0.0.1:8765/). It binds to loopback. Press Ctrl+C to stop. [Optional server environment](.env.example) documents the supported variables. Set them in the server process environment before starting. The app does not read a dotenv file.

1. Keep **저장 사례** (saved) selected. Enter `DpN1dwfsCMPhsrTBpUv9xoU3UjLxR4JPxj6KhjgzaL5A` and press **조회** (check). A is the reported pool. Compare the USD price, 24-hour trades, volume and reserve with B/C. **최근 수록 체결** shows the latest matching trades, timestamps and explorer links.
2. Press **공지와 근거 링크 복사** (copy notice and evidence). Open its single link. Compare each request's original URL, UTC collection time, HTTP status and raw response. When clipboard access fails, the app selects the notice for manual copying. A loopback link opens only on the device that created it.
3. Switch saved cases with **BONK**, **MOTHER** or **부분 429**. For other mainnet pools, enter their address, choose **실시간 API** (live), the data provider, and the base or quote mint. A live error offers explicit saved examples. Editing the address or changing provider invalidates the previous answer.
4. For a path-mounted local server, run `python3 server.py --port 8766 --base-path /desk/pools`. Start at `http://127.0.0.1:8766/desk/pools/`. Links inherit the browser origin and mount. Offline saved replay is available after the service worker has cached the saved responses.

## How CoinGecko API is used

All market observations come from on-chain DEX data. Saved examples and the default live provider use GeckoTerminal. The **CoinGecko Demo** live option calls CoinGecko Onchain directly. Each provider supplies pool detail, first-page token pools and recent trades via its own host. The notice and immutable report identify which provider supplied the observation. On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com). The direct option is powered by [CoinGecko API](https://www.coingecko.com/en/api/). [Provider relationship](https://www.geckoterminal.com/dex-api) · [GeckoTerminal API](https://api.geckoterminal.com/docs/index.html) · [Attribution guide](https://brand.coingecko.com/resources/attribution-guide)

| Live selection | HTTPS GET base | Access |
| --- | --- | --- |
| GeckoTerminal | `https://api.geckoterminal.com/api/v2/networks/solana` | Public, no key |
| CoinGecko Demo | `https://api.coingecko.com/api/v3/onchain/networks/solana` | Optional server environment variable `COINGECKO_DEMO_API_KEY` sent only as the official Demo header |

| Suffix appended to the selected base | Fields used | Official Demo reference |
| --- | --- | --- |
| `/pools/{pool}` | Exact pool address, DEX, base and quote mints | [Pool by address](https://docs.coingecko.com/demo/reference/pool-address) |
| `/tokens/{mint}/pools?page=1` | Same-mint USD prices, buys, sells, USD volume and reserve | [Pools by token](https://docs.coingecko.com/demo/reference/top-pools-contract-address) |
| `/pools/{pool}/trades` | Mint side, USD execution price, UTC block time and transaction signature | [Latest trades](https://docs.coingecko.com/demo/reference/pool-trades-contract-address) |

With an authorized free Demo key set in the server environment, restart, select **실시간 API → CoinGecko Demo**, check SAMO and open the evidence page. Confirm HTTP 200 from the CoinGecko host for all three request types, with matching raw bytes and times. Anonymous checks of all three returned HTTP 401 on 2 December 2026 UTC. A real authenticated success has yet to be measured. Keys never belong in the browser, URL, report or source tree. Transport uses a fixed HTTPS destination and rejects redirects. [Demo authentication](https://docs.coingecko.com/demo/reference/authentication)

A pool qualifies with ≥1 trade, ≥$100 in 24-hour volume and ≥$1,000 in reserve. Corroboration requires the reported pool and an eligible pool on a different DEX within 1% of the reported price. Only the first returned page is sampled. Exact base/quote mint matching selects the correct USD price, including for quote-side tokens. A missing value, an empty trade response and an explicit zero trade count have distinct meanings. A reserve figure does not determine executable sale proceeds.

## How Solana is used

Pool accounts and token mints are case-sensitive, 32-byte base58 addresses on Solana mainnet. For each recent trade, the app matches the mint on the from/to side and validates the 64-byte signature before linking to Solana Explorer. Two pools can show the same transaction. In the saved SAMO case, the two 04:44:28 UTC records share one signature. The app reads on-chain observations without connecting a wallet. [Solana accounts](https://solana.com/docs/core/accounts) · [Recorded SAMO transaction](https://explorer.solana.com/tx/5pGb1syT2ThS3Nu6My8sGYxLdpXnN6NDee1tDpBejLXbeiDz3uY3SSxtahPMoVGvbzxGvpwuqo1GvMaB6ZL5eXZf)

## Evidence and scope

[Saved responses](evidence/) preserve the GeckoTerminal bytes and per-request receipts. The [archived partial observation](archives/partial/requests.tsv) preserves four attempted requests from 2 December 2026. The Raydium SAMO/RAY trade call returned HTTP 429. The following Orca SAMO/USDC trade lookup was skipped. Both trade details remain unknown.

Each `reports/{sha256}` URL identifies the HTML bytes. Its raw and receipt links also include their SHA-256 digests. New live reads create new observations. Keep `POOL_OBSERVATIONS_DIR` on persistent storage outside release directories to retain old links across server restarts and new releases. The default store is `.observations` beside the server. The standard WSGI entry point is `server:application`. A failed write returns HTTP 507 without issuing a new evidence link.

## Built from 1 December 2026 onward

The working desk was built on 2–3 December KST. It adds mint-side comparison and trade deduplication, three evidence-based replays, live lookups, partial-response handling, a one-link moderator notice, immutable observation pages, a direct CoinGecko Demo provider and a WSGI entry point with a configurable permanent store. Source market snapshots were collected on 2 December UTC. Zero real users participated. Changes in moderation time and accuracy have not been measured.

## Screens

| SAMO · 57.05× and copy confirmation | BONK · 18 of 19 eligible peers within 1% |
| --- | --- |
| ![Saved SAMO verdict and copy confirmation](screenshots/01-samo.png) | ![Saved BONK comparison](screenshots/02-bonk.png) |
| MOTHER · one eligible pool in 20 rows | Archived WEN/SAMO · one limited and one skipped trade query |
| ![MOTHER on a phone viewport](screenshots/03-mother-mobile.png) | ![Archived partial HTTP 429](screenshots/04-archived-429.png) |

On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com).
