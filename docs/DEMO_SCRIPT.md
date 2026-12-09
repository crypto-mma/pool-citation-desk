# Demo script (as recorded, 2:58, English voice-over and burned-in captions)

The narration is generated from the published `census/latest.json`, so every spoken number matches the run on screen. The table below is the recorded cut of run `20261209T115956Z` (3 published runs). When a newer run is published, regenerate the script instead of editing numbers by hand.

| Start | Screen | Voice-over / caption |
|---|---|---|
| 0:00 | Census page top: lead sentence highlighted, then the first tile | This is the Ghost Price Census: which Solana prices and volumes are safe to quote, measured across the market. Of the top 100 Solana pools ranked by reported 24h volume, 73 hold under $1,000. Together they report $755.4M of volume. |
| 0:19 | Section 1 bar chart, then the first row of the near-empty pool table | How can a nearly empty pool report millions in volume? Either swaps against near-zero depth were priced wildly, or the pool was drained during the day. Either way, it's not a figure to quote. QRL / SOL reports $41.6M of 24h volume against a reported reserve of $0.0012. |
| 0:43 | Same table: Program column, then "SOL in vault (on chain)", then "Newest tx before capture" | We don't take the provider's word for it. Every flagged pool account is read from Solana mainnet at finalized commitment: it exists, and here is the program that owns it. QRL / SOL's own SOL vault held 0.00012 SOL at slot 479,394,543. Millions in volume, nothing inside. |
| 1:08 | Tiles "volume leaders with no quotable pool" and "of those listed by CoinGecko" | 20 of the 24 tokens leading that ranking have no pool that passes a basic activity and depth check. CoinGecko lists an aggregate price for none of them. One more token couldn't be read in this run, so it is left out. |
| 1:21 | Section 2 histogram, then the worst ghost row | Second finding: ghost prices. For 22 tokens we compared every pool with the token's liquid pool. 3 have a pool quoting 5%+ off with zero trades in 24h. All 3 are established tokens. Worst: DRIFT on Meteora, at 147× the liquid price. |
| 1:41 | Section 3, CoinGecko aggregate and Gap columns, then the Ghosts column | Next to each liquid pool, we put CoinGecko's aggregate price. For all 3 tokens with ghosts, the aggregate stayed within 2.6% of the liquid pool. Quote the aggregate, not a pool. |
| 1:54 | "Run by run" charts: volume columns, then ghost-pool columns | A GitHub Actions job is scheduled to add a run every four hours. A failed run is skipped and logged, never filled in. Each published run adds a column (3 so far): near-empty pool volume, and ghost pools found. |
| 2:09 | Download share card (PNG shown), Copy X thread (text shown), Copy embed code | Every finding exports. A share card with the headline numbers, a four-post thread for X, with the numbers already filled in, and an embed code. The embed always loads the latest published run. |
| 2:21 | Method text, then the run's receipts JSON, then one raw stored response | And every number is recomputed from the stored provider bytes. The receipts list each request's URL, UTC time, HTTP status, and the SHA-256 of the raw response. The test suite fails if the page and the stored bytes disagree. |
| 2:38 | "Check any token now": paste the TNSR mint, Run, verdict; then the Desk link | Paste any token mint to run the same rules live in your browser. And when a moderator gets a single suspicious price, the Desk turns it into a one-link verdict. |
| 2:51 | Back to the census lead | Ghost Price Census · built on the CoinGecko API and Solana |

## How it was made

- Screen: the public Pages URL (`https://f-lab-jd.github.io/pool-citation-desk/census.html`), recorded headless at 1280×632 CSS px ×1.5 with a Chrome DevTools screencast, a drawn cursor and blue highlight boxes. No `127.0.0.1` link appears.
- Voice: Kokoro-82M v0.19 (Apache-2.0), voice af_sarah, speed 1.1, run locally. The listing and the hackathon page set no rule against synthetic voice (checked 2026-12-09). No music.
- Captions: burned in (Inter SemiBold), plus a separate `.srt`. Loudness −16 LUFS.
- Pipeline (outside the repo, next to this worktree): `census-video/tools/make.sh` runs `gen_script.py` (script from latest.json) → `tts.py` → `record.mjs` → `build.py`.
- The live check in the video makes a real read of GeckoTerminal and CoinGecko for TNSR at recording time; its numbers are not part of the recorded census.
