# Demo script (target 2:50, English voice-over)

Numbers in `{braces}` come from `static/census/latest.json` of the run shown on screen. Read them from the page at recording time. Never round them up.

| Time | Screen | Voice-over |
|---|---|---|
| 0:00–0:15 | Census page, lead sentence and tiles | "Here are the top {pools} Solana pools ranked by reported 24-hour volume. {thinPools} of them hold under a thousand dollars. Together they report {thinUsd} of volume." |
| 0:15–0:45 | Scroll to section 1, bar chart and table | "How can a pool holding almost nothing do tens of millions in volume? Each swap in a nearly empty pool moves the price wildly, and USD volume is computed from those prices. So repeated swaps of a few tokens can add up to millions in 'volume' with almost nothing at stake. Use those numbers in a post and you're quoting noise." |
| 0:45–1:15 | Click "Explorer" on the first row; return; point at "SOL in vault" and "Program" | "We don't take the provider's word for it. For each pool we read the pool account on Solana mainnet at finalized commitment: it exists, and it's owned by the PumpSwap program. Its own SOL vault held {solVault} SOL. Tens of millions of 'volume', and nothing inside." |
| 1:15–1:25 | Tiles 21/25 and 0/21 | "{unquotable} of the {leaders} tokens leading that ranking have no pool that passes a basic depth check, and CoinGecko lists an aggregate price for {unquotableListed} of them. CoinGecko's own filter already leaves them out." |
| 1:25–1:45 | Section 2, histogram and ghost table | "Second finding: ghost prices. For {tokens} tokens we compared every pool with the token's liquid pool. {tokensWithGhost} tokens have a pool quoting at least 5% off with zero trades in 24 hours. Even among established tokens it's {established}. The worst is {worst}." |
| 1:45–2:05 | Section 3, token table, CoinGecko aggregate column | "CoinGecko's aggregate price ignored the ghosts: for all {ghostTokens} affected tokens it stayed within {ghostTokensMaxGap}% of the liquid pool, while the ghosts sat up to {worstTimes} off. So the advice is simple: quote the aggregate, not a pool." |
| 2:05–2:25 | Click "Download share card", show PNG; click "Copy X thread"; show "Copy embed code" | "Every finding exports as a card, a four-post thread, or an embed that updates whenever a new census run is published." |
| 2:25–2:40 | Method, sources and limits → open receipts JSON, open one raw object | "And every number is recomputed from the stored provider bytes. The receipts list the URL, UTC time, HTTP status and SHA-256 of each response. The test suite fails if the page and the bytes disagree." |
| 2:40–2:50 | "Check any token now", paste a mint, Run; then click "Desk" | "Paste any mint to run the same rules live in your browser. When a moderator gets a single suspicious price, the Desk turns it into a one-link verdict. Ghost Price Census, built on CoinGecko API and Solana." |

Recording notes: 1440×900 browser at 100% zoom, light theme. Use the public Pages URL so no `127.0.0.1` link appears. Keep the Desk to the last 10 seconds. The census is the story.
