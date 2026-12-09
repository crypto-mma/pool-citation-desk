# Superteam Earn submission draft (Analytics, Data & Media)

Paste each answer into the matching field. Before pasting, refresh the numbers from `static/census/latest.json` if a newer run was published.

**Public GitHub repository**
https://github.com/f-lab-jd/pool-citation-desk

**Demo video (up to 3 minutes, viewable by anyone with the link)**
`<JD: public YouTube/Loom/X link to the new census-first video>`

**Project name and one-line pitch**
Ghost Price Census (with Pool Citation Desk): a recorded, re-checkable census of which Solana pool prices and volumes are safe to quote. 73 of the top 100 Solana pools by reported volume turned out to be nearly empty (70–73 across 3 published runs; a GitHub Actions job is scheduled to add a run every 4 hours), and every number links to its raw response and an on-chain check.

**What role does Coingecko API play in your project?**
CoinGecko data produces every finding. The onchain endpoints (top pools sorted by `h24_volume_usd_desc`, and pools by token) supply prices, 24h trades, volume and reserve for 100 top pools and 400+ token pools per run. `/simple/token_price/solana` supplies the aggregate price each pool is judged against. The census shows CoinGecko's aggregate ignored every ghost pool: within 2.6% of the liquid pool for all affected tokens. It also lists none of the 20 volume-leader tokens that have no quotable pool. Each response is stored byte for byte with a receipt, and the page is recomputed from those bytes. The capture runs key-free on the public hosts. With `COINGECKO_API_KEY` set (Analyst or Demo), every call goes to the CoinGecko API host with the official header.

**How does your project use Solana?**
It analyses Solana DEX pools only. Every flagged pool account is read from Solana mainnet with `getMultipleAccounts` at finalized commitment, which gives existence and owner program (PumpSwap, Orca Whirlpool, Meteora DLMM…). For SOL-paired near-empty pools it reads the pool's own wrapped-SOL vault with `getTokenAccountsByOwner`. For example, QRL/SOL reported $41.6M of 24h volume while its vault held 0.00012 SOL (run 20261209T115956Z). It also reads `getSignaturesForAddress` to find the pool's newest transaction. The Desk validates mint sides and 64-byte transaction signatures and links each trade to Solana Explorer.

**Team members' X handles**
`<JD: your X handle>`

**Any feedback on building with Coingecko API?** (optional)
The public `/simple/token_price` endpoint allows one contract address per call, so a 45-token census needs pacing on the key-free path. In the top-pools list, `reserve_in_usd` close to zero alongside millions of `volume_usd` is common, and a lookalike `USDT / USDT` pool ranked #1 with $954M–$998M from 16–17 trades across runs. A flag for "volume on near-empty reserve" would help downstream users who sort by volume.
