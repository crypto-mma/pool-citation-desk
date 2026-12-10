# Public archive deployment

GitHub Pages serves the reviewed English frontend and the real Solana pool reports under the project path. It exposes recorded pool evidence and one live read-only feature: retrieving CoinGecko's asset-wide USD reference price for a Solana mint. Pool-level historical observations and the market reference have separate UTC timestamps. The reviewer may independently refresh the latter in their browser. No key, account or server-side credential is necessary for this route.

The full Python WSGI application continues to support arbitrary live pool comparisons using GeckoTerminal or the optional server-only CoinGecko Demo key. This Pages archive does not offer arbitrary live pool comparisons. A new market-reference quote does not change any historical pool verdict.

## Frontend integration

- The archive build injects `archive-runtime.js` before application boot. In both products use `(window.poolDeskFetch ?? window.fetch)(...)` for the existing `./api/cases` and `./api/check` calls. During Pages boot, `window.poolDeskHosting?.mode === "archive"`; show the recorded pool selector, remove the live arbitrary-pool submission control, and label the pool/report time as a recorded observation. The WSGI interface retains its live controls. Register the WSGI offline service worker only when there is no archive deployment mode.
- Load `./market-reference/reader.js` in the page before `app.js`. Both `window.poolDeskMarket.recorded(mint, {signal})` and `.live(mint, {signal})` return an object with `status`, `mode`, `usd`, `updatedAt` (CoinGecko's price timestamp), `observedAt` (request time), `source`, `raw`, and `receipt`. The status is `ok`, `unlisted`, `unavailable`, `rate_limited` or `invalid`. A failed refresh has no price and does not silently substitute a recorded value. Raw and receipt are permanent links for the archived reference only. The browser verifies both raw and receipt SHA-256 before displaying the price. A freshly fetched quote has no archived receipt. Display “Powered by CoinGecko API” linking to https://www.coingecko.com/en/api where appropriate.
- `static/market-reference/` contains only the public reader, three source responses, three UTC request receipts and a mint-to-receipt manifest. `server.py` has an explicit static route for these filenames. Original raw evidence from the four pool cases is left intact.

## Build, verify and preview locally

From the root of the integrated public-source checkout, run:

```sh
python3 -m unittest discover -s tests
python3 deployment/pages/build.py --output /tmp/pool-site-preview/pool-citation-desk
python3 -m http.server 8765 --bind 127.0.0.1 --directory /tmp/pool-site-preview
```

The new output directory must be empty. Visit `http://127.0.0.1:8765/pool-citation-desk/`. Switch through BONK, SAMO, MOTHER and WEN/SAMO. Open the report, a raw response and a receipt from each case. The rate-limited WEN/SAMO example retains its recorded 429. Open the USD market reference, refresh it directly, and compare its update timestamp to the pool's observation time. To test the exporter before the English interface is ready, add `--fixtures-only`; this creates no product homepage. A normal release build refuses the previous Korean UI and checks that generated share pages are English. Original capture files remain byte-identical, including original source labels.

Repeated builds use the checked-in market reference, never the live network. The maintainer can explicitly capture a new official market benchmark with `python3 deployment/pages/capture_market.py`. Keep the named digest files for every prior observation.

## Publish after the private HTML has been sent

Destination: https://crypto-mma.github.io/pool-citation-desk/. Scope: branch `gh-pages` of `crypto-mma/pool-citation-desk`, source path `/`. No production account, billing or custom domain is involved. The repository `main` holds reviewed source, including the assets from DESIGNER. Push only the confirmed English release. Never push the private review HTML or QA workspace to either branch.

1. Check out the previous `gh-pages` release into a separate private temporary working directory, if it already exists. For a first release, initialize an empty Git checkout with initial branch `gh-pages` and set origin to this project only.
2. Build into a second, clean directory using `build.py --output <new-directory>`. If the previous branch exists, add `--previous <old-directory>`, so all historic content-addressed reports and source objects carry forward with digest validation.
3. Preview the new site from the real `/pool-citation-desk/` prefix. Copy the built files, including `.nojekyll`, into the isolated `gh-pages` checkout. Review the diff, commit, and perform a normal fast-forward push. Use an authenticated maintainer push for branch-based GitHub Pages.
4. If Pages had not previously been enabled, specify the branch and root folder through the GitHub Pages API using the project admin identity; the equivalent repository setting is **Pages → Deploy from a branch → gh-pages / (root)**. A site with an existing Pages configuration should retain its intended source.
5. Verify the GitHub Pages build, public homepage, a report, a raw-source digest, a fixed reference receipt and anonymous browser live refresh under the actual HTTPS URL. Report the project URL only after its public checks pass. Original sources, SHA-256s, fallback limits and video listed on the submission HTML must match this release.

References: [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages), [CoinGecko's contract-address price endpoint](https://docs.coingecko.com/reference/simple-token-price), [competition rules](https://superteam.fun/earn/listing/long-tail-analytics-data-and-media-with-coingecko-data).
