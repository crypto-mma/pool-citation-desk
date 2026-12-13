# Superteam Earn submission draft (Analytics, Data & Media)

Paste each answer into the matching field. Figures below match census run `20261210T091308Z` (`2026-12-10 09:13:08 UTC`, 5 published runs, authenticated `CoinGecko API (pro key)`, GitHub Actions run `48512244486`, commit `5a1a0b0`). The 2:53 demo video (updated hybrid Flow Ultra intro + v2 demo) was recorded live against the public site, and the live site continues to add a new run every 4 hours. Before pasting, refresh the headline figures from `static/census/latest.json` if a newer run has been published.

**Live URL**
https://crypto-mma.github.io/pool-citation-desk/census.html (Desk: https://crypto-mma.github.io/pool-citation-desk/)

**Public GitHub repository**
https://github.com/crypto-mma/pool-citation-desk

**Demo video (up to 3 minutes, viewable by anyone with the link)**
https://youtu.be/kcrBqsSJNww
(2:53, 1080p, updated hybrid Flow Ultra intro + v2 live-recorded demo with English narration, calm background music, and English captions.)

**Project name and one-line pitch**
Ghost Price Census (with Pool Citation Desk): a recorded, re-checkable census of which Solana pool prices and volumes are safe to quote. 70 of the top 100 Solana pools by reported 24h volume held under $1,000 of reserve yet reported $716.3M of volume in the 10 Dec 09:13 UTC run (69 to 73 across 5 published runs; a GitHub Actions job runs every 4 hours and logs skipped attempts), and every number links to its raw response and an on-chain Solana check.

**What role does Coingecko API play in your project?**
CoinGecko data produces every finding. The onchain endpoints (top pools sorted by `h24_volume_usd_desc`, and pools by token) supply prices, 24h trades, volume, and reserve for 100 top pools and 464 token pools in run `20261210T091308Z` (401 to 464 token pools across 5 published runs). `/simple/token_price/solana` supplies the aggregate USD price each pool is judged against. CoinGecko's aggregate ignored every ghost pool. It stayed within 0.41% of the liquid pool for all 5 affected tokens (`TNSR` -0.08%, `MEW` -0.19%, `DRIFT` -0.41%, `SKHY` -0.23%, `MU` -0.22%), and within 1% for 21 of 22 listed tokens. It also lists 0 of the 17 volume-leader tokens (out of 25) that have no quotable pool. Each response is stored byte for byte with a receipt, and the page is recomputed offline from those bytes. Runs 1 through 4 ran key-free on the public hosts. Run 5 (`20261210T091308Z`, commit `5a1a0b0`, GitHub Actions run `48512244486`) ran authenticated with the CoinGecko Analyst key (`CoinGecko API (pro key)`). It returned 107/107 HTTP 200 across 91 requests to `pro-api.coingecko.com` and 16 Solana RPC calls in 1 minute 57 seconds. Keys are sent only in CoinGecko's official header and never appear in URLs, receipts, or committed files.

**How does your project use Solana?**
It analyses Solana DEX pools only. Every flagged pool account is read from Solana mainnet with `getMultipleAccounts` at finalized commitment, which confirms account existence and names the owner program (PumpSwap AMM, Orca Whirlpool, Meteora DLMM, and others). For SOL-paired near-empty pools it reads the pool's own wrapped-SOL vault with `getTokenAccountsByOwner`. In run `20261210T091308Z` (`09:13 UTC`), `STRN / SOL` (rank #2, PumpSwap AMM) reported $47.6M of 24h volume from 113,000 trades against a $0.024 reported reserve while its own SOL vault held `0.000000082 SOL` (82 lamports) at finalized slot `479,745,120`. For the top 3 pools it also reads `getSignaturesForAddress` to show the newest transaction before capture. The Desk validates 32-byte base58 mints and 64-byte transaction signatures and links each trade to Solana Explorer.

**Team members' X handles**
`<JD: your X handle>`

**Any feedback on building with Coingecko API?** (optional)
The public `/simple/token_price` endpoint allows one contract address per call, so a 43-token census (25 volume leaders plus 18 established tokens) takes 15 to 25 minutes with pacing on the key-free path, whereas the authenticated Analyst key (`pro-api.coingecko.com`) completed all 91 CoinGecko calls with 0 errors in 1 minute 57 seconds. In the top-pools list, `reserve_in_usd` close to zero alongside millions of `volume_usd` is common, and a lookalike non-Latin `ՍЅᎠТ / ՍЅᎠТ` pool appeared in the top 4 across runs 1 through 4 (rank #4 with $29M from 2 trades in `20261210T032208Z`, and rank #1 with $954M to $998M from 16 to 17 trades in the 3 earlier runs). A flag for "volume on near-empty reserve" would help downstream users who sort by volume.
