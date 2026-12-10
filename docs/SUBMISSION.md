# Superteam Earn submission draft (Analytics, Data & Media)

Paste each answer into the matching field. Figures below match census run `20261210T032208Z` (`2026-12-10 03:22:08 UTC`, 4 published runs) and the final 2:47 demo video (`pool-citation-final-1080p.mp4`). Before pasting, refresh the numbers from `static/census/latest.json` if a newer run has been published.

**Public GitHub repository**
https://github.com/f-lab-jd/pool-citation-desk

**Demo video (up to 3 minutes, viewable by anyone with the link)**
`<INSERT_FINAL_YOUTUBE_URL>`
<!-- Upload pool-citation-final-1080p.mp4 (2:47, English captions, run 20261210T032208Z / 03:22 UTC; or upload pool-citation-final-1080p-nocaps.mp4 with pool-citation-final-1080p.en.srt) and paste the public YouTube link above. -->

**Project name and one-line pitch**
Ghost Price Census (with Pool Citation Desk): a recorded, re-checkable census of which Solana pool prices and volumes are safe to quote. 69 of the top 100 Solana pools by reported 24h volume held under $1,000 of reserve yet reported $748.0M of volume in the 10 Dec 03:22 UTC run (69 to 73 across 4 published runs; a GitHub Actions job runs every 4 hours and logs skipped attempts), and every number links to its raw response and an on-chain Solana check.

**What role does Coingecko API play in your project?**
CoinGecko data produces every finding. The onchain endpoints (top pools sorted by `h24_volume_usd_desc`, and pools by token) supply prices, 24h trades, volume and reserve for 100 top pools and 421 token pools in run `20261210T032208Z` (401 to 421 token pools across the 4 recorded runs). `/simple/token_price/solana` supplies the aggregate USD price each pool is judged against. The census shows CoinGecko's aggregate ignored every ghost pool: within 0.9% (max 0.87%) of the liquid pool for all 3 affected tokens (`TNSR` -0.85%, `MEW` -0.26%, `DRIFT` +0.87%), and within 1% for all 20 listed tokens. It also lists 0 of the 21 volume-leader tokens (out of 25) that have no quotable pool. Each response is stored byte for byte with a receipt, and the page is recomputed from those bytes. The capture runs key-free on the public hosts. With `COINGECKO_API_KEY` set (Analyst or Demo), every call goes to the CoinGecko API host with the official header.

**How does your project use Solana?**
It analyses Solana DEX pools only. Every flagged pool account is read from Solana mainnet with `getMultipleAccounts` at finalized commitment, which gives existence and owner program (PumpSwap AMM, Orca Whirlpool, Meteora DLMM, and others). For SOL-paired near-empty pools it reads the pool's own wrapped-SOL vault with `getTokenAccountsByOwner`. In run `20261210T032208Z` (`03:22 UTC`), `STRN / SOL` (rank #2, PumpSwap AMM) reported $47.6M of 24h volume from 113,000 trades against a $0.024 reported reserve while its own SOL vault held `0.000000082 SOL` (82 lamports) at finalized slot `479,650,458`. For the top 3 pools it also reads `getSignaturesForAddress` to show the newest transaction before capture. The Desk validates mint sides and 64-byte transaction signatures and links each trade to Solana Explorer.

**Team members' X handles**
`<JD: your X handle>`

**Any feedback on building with Coingecko API?** (optional)
The public `/simple/token_price` endpoint allows one contract address per call, so a 43-token census (25 volume leaders plus 18 established tokens) needs pacing on the key-free path. In the top-pools list, `reserve_in_usd` close to zero alongside millions of `volume_usd` is common, and a lookalike non-Latin `ՍЅᎠТ / ՍЅᎠТ` pool appeared in the top 4 across all 4 runs (rank #4 with $29M from 2 trades in `20261210T032208Z`, and rank #1 with $954M to $998M from 16 to 17 trades in the 3 earlier runs). A flag for "volume on near-empty reserve" would help downstream users who sort by volume.
