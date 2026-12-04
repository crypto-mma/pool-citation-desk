# Pool Citation Desk

A tool for Solana community moderators deciding whether a reported pool price belongs in an announcement. Paste a pool address, compare the same mint across pools, inspect the latest trades, and copy a short verdict with one permanent evidence link. The interface is in English by default; add `?lang=ko` or use the EN/KO switch in the header for Korean (the choice is remembered in a cookie). The copied notice follows the chosen language. Numbers, UTC times and the evidence link are identical in both.

In the saved SAMO example, a pool displayed **57.05×** the comparison price and recorded **zero trades** in 24 hours. The comparison pool recorded **412 trades and $3,017.53**. The app recommends withholding the reported price. These figures describe the observation on **2 December 2026 at 04:45:48 UTC**. On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com).

## Open the public demo

[Open Pool Citation Desk](https://f-lab-jd.github.io/pool-citation-desk/). Start with SAMO, check its timestamp, copy the moderator notice, then open its evidence link to verify the price comparison against the original responses. Three saved cases and a fourth, partially rate-limited observation can be replayed on mobile or desktop.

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

The pool comparisons use on-chain DEX data. The separate market reference reads CoinGecko’s [token price by contract address](https://docs.coingecko.com/reference/simple-token-price) with the exact Solana mint, USD currency and the provider’s last-update timestamp. Each saved market reference is verified against its SHA-256 receipt and raw bytes. Saved examples and the default live provider use GeckoTerminal. The **CoinGecko Demo** live option calls CoinGecko Onchain directly. Each provider supplies pool detail, first-page token pools and recent trades via its own host. The notice and immutable report identify which provider supplied the observation. On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com). The direct option is powered by [CoinGecko API](https://www.coingecko.com/en/api/). [Provider relationship](https://www.geckoterminal.com/dex-api) · [GeckoTerminal API](https://api.geckoterminal.com/docs/index.html) · [Attribution guide](https://brand.coingecko.com/resources/attribution-guide)

| Live selection | HTTPS GET base | Access |
| --- | --- | --- |
| GeckoTerminal | `https://api.geckoterminal.com/api/v2/networks/solana` | Public, no key |
| CoinGecko Demo | `https://api.coingecko.com/api/v3/onchain/networks/solana` | Optional server environment variable `COINGECKO_DEMO_API_KEY` sent only as the official Demo header |

| Suffix appended to the selected base | Fields used | Official Demo reference |
| --- | --- | --- |
| `/pools/{pool}` | Exact pool address, DEX, base and quote mints | [Pool by address](https://docs.coingecko.com/demo/reference/pool-address) |
| `/tokens/{mint}/pools?page=1` | Same-mint USD prices, buys, sells, USD volume and reserve | [Pools by token](https://docs.coingecko.com/demo/reference/top-pools-contract-address) |
| `/pools/{pool}/trades` | Mint side, USD execution price, UTC block time and transaction signature | [Latest trades](https://docs.coingecko.com/demo/reference/pool-trades-contract-address) |

With an authorized free Demo key set in the server environment, restart, select **Live API → CoinGecko Demo**, check SAMO and open the evidence page. Confirm HTTP 200 from the CoinGecko host for all three request types, with matching raw bytes and times. Anonymous checks of all three returned HTTP 401 on 2 December 2026 UTC. A real authenticated success has yet to be measured. Keys never belong in the browser, URL, report or source tree. Transport uses a fixed HTTPS destination and rejects redirects. [Demo authentication](https://docs.coingecko.com/demo/reference/authentication)

A pool qualifies with ≥1 trade, ≥$100 in 24-hour volume and ≥$1,000 in reserve. Corroboration requires the reported pool and an eligible pool on a different DEX within 1% of the reported price. Only the first returned page is sampled. Exact base/quote mint matching selects the correct USD price, including for quote-side tokens. A missing value, an empty trade response and an explicit zero trade count have distinct meanings. A reserve figure does not determine executable sale proceeds.

## How Solana is used

Pool accounts and token mints are case-sensitive, 32-byte base58 addresses on Solana mainnet. For each recent trade, the app matches the mint on the from/to side and validates the 64-byte signature before linking to Solana Explorer. Two pools can show the same transaction. In the saved SAMO case, the two 04:44:28 UTC records share one signature. The app reads on-chain observations without connecting a wallet. [Solana accounts](https://solana.com/docs/core/accounts) · [Recorded SAMO transaction](https://explorer.solana.com/tx/5pGb1syT2ThS3Nu6My8sGYxLdpXnN6NDee1tDpBejLXbeiDz3uY3SSxtahPMoVGvbzxGvpwuqo1GvMaB6ZL5eXZf)

## Evidence and scope

[Saved responses](evidence/) preserve the GeckoTerminal bytes and per-request receipts. The [archived partial observation](archives/partial/requests.tsv) preserves four attempted requests from 2 December 2026. The Raydium SAMO/RAY trade call returned HTTP 429. The following Orca SAMO/USDC trade lookup was skipped. Both trade details remain unknown.

Each `reports/{sha256}` URL identifies the HTML bytes. One evidence page holds the English record (shown by default) and the Korean record (`#ko`), so both languages share one link. Its raw and receipt links also include their SHA-256 digests. New live reads create new observations. Keep `POOL_OBSERVATIONS_DIR` on persistent storage outside release directories to retain old links across server restarts and new releases. The default store is `.observations` beside the server. The standard WSGI entry point is `server:application`. A failed write returns HTTP 507 without issuing a new evidence link.

## Static hosting hooks

All app URLs are relative, so the desk works under a sub-path (for example `https://host/pool-citation-desk/`). A static host can define these before `app.js` loads:

- `window.poolDeskFetch(url, options)` replaces `fetch` for `./api/cases` and `./api/check`.
- `window.poolDeskHosting = {mode: "archive"}` hides the live option, so every result is labelled as a saved observation with its original capture time.
- `window.poolDeskMarket.recorded(mint)` / `.live(mint)` may return `{usd, updatedAt, observedAt, mode, source, raw, receipt, status}`. The value appears as one "CoinGecko market reference" row in the provenance section with its own timestamp, separate from the pool prices and the verdict. A missing value or an HTTP error shows one quiet line instead.

## Built from 1 December 2026 onward

The working desk was built on 2–3 December KST. On 4 December KST the interface became English-first with a Korean switch, and the evidence page was rewritten as a bilingual receipt. It adds mint-side comparison and trade deduplication, three evidence-based replays, live lookups, partial-response handling, a one-link moderator notice, immutable observation pages, a direct CoinGecko Demo provider and a WSGI entry point with a configurable permanent store. Source market snapshots were collected on 2 December UTC. Zero real users participated. Changes in moderation time and accuracy have not been measured.

## Screens

| SAMO · reported price and moderator notice | BONK · comparison across active pools |
| --- | --- |
| ![SAMO saved observation in English](screenshots/01-samo.png) | ![BONK saved observation in English](screenshots/02-bonk.png) |

![Timestamped evidence receipt for the SAMO observation](screenshots/05-evidence.png)

On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com). Market reference powered by [CoinGecko API](https://www.coingecko.com/en/api).
