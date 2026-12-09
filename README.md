# Long-Tail Mortality Atlas

**Across 1,247 Solana tokens sampled from 5 CoinGecko megafilter strata, how many remain active past 1, 7, and 30 days — and which launchpads, reserve regimes, and onchain flags separate active pools from dead ones?**

A cohort survival and market-structure study for the CoinGecko Long Tail hackathon (Analytics & Insights track). Static-first: a Python fetch script writes a cached snapshot JSON (`data/snapshot-live.json`); the dashboard is a single zero-build `index.html` with no client-side API key.

- **Live demo:** https://kamfaichoi.github.io/long-tail-mortality-atlas/
- **Demo video:** https://youtu.be/gdYvFwelWAE

## Headline findings (live snapshot, 2026-12-09)

From `data/snapshot-live.json`: **1,247 unique Solana tokens** across 5 CoinGecko `/onchain/pools/megafilter` strata (`h24_volume_usd_desc` 443, `reserve_in_usd_desc` 385, `pool_created_at_desc` 187, `h24_volume_usd_asc` 158, `h24_tx_count_asc` 74).

| Metric / Horizon | Active | Denominator | Rate | 95% Wilson CI |
|---|---|---|---|---|
| Active among age ≥ 1d (Standard) | 197 | 718 | 27.4% | [24.3%–30.8%] |
| Active among age ≥ 7d (Standard) | 159 | 587 | 27.1% | [23.6%–30.8%] |
| Active among age ≥ 30d (Standard) | 135 | 548 | 24.6% | [21.2%–28.4%] |
| Active among age ≥ 7d (Strict) | 153 | 587 | 26.1% | [22.7%–29.8%] |

"Standard active" = pool reserve ≥ $1,000 **and** 24h volume ≥ $100 at observation ("Strict" = ≥ $10,000 reserve and ≥ $1,000 volume).

### Key analytical takeaways

1. **Launchpad divergence (groups with n ≥ 20 aged ≥ 7d):** Established CLMMs retain far higher 7-day activity (**`orca`: 61.3%** [19/31], **`raydium-clmm`: 37.9%** [127/335]) than bonding/meme DEXs (**`pumpswap`: 4.2%** [4/95], **`pump-fun`: 0.0%** [0/27]). Small-sample DEXs (`byreal` n=1, `manifest` n=4, `raydium-launchlab` n=3, `meteora-dbc` n=4) are flagged **Low n** and excluded from rankings.
2. **Fixed-denominator monotonicity:** On the fixed mature cohort (`age ≥ 30d`, n=548), activity decreases monotonically across stricter thresholds: any 24h volume > $0 (**58.2%**, 319/548) → vol ≥ $100 (**24.6%**, 135/548) → Standard (**24.6%**, 135/548) → Strict (**23.9%**, 131/548) → Deep ≥$100k/≥$10k (**23.0%**, 126/548).
3. **Simpson's paradox on mint/freeze authority:** Mint and freeze authority are verified directly onchain via Solana RPC (`1,247/1,247` = 100%). Raw active-mint tokens appear more active (`69.2%` vs `24.1%` revoked) because active-mint tokens are predominantly institutional/bridged assets (`USDT`, `PYUSD`, `WBTC`, `TSLAx`) on CLMM DEXs, while long-tail launchpads revoke authority by default (`707/709` revoked).
4. **Phantom CLMM reserves:** `261` pools (`247` on `raydium-clmm`) report `≥$10M` reserve with `<$100` 24h volume (stale/virtual concentrated-liquidity quotes), demonstrating why reserve alone cannot define token survival.

## Screenshots (live snapshot, 2026-12-09)

![Dashboard overview and Paste-a-Mint calculator](screenshots/dashboard-live.png)

![Fixed-cohort threshold ladder and Standard vs. Strict sensitivity](screenshots/survival-live.png)

![Authority Simpson's paradox check and shareable cohort card](screenshots/red-flags-live.png)

![Mobile 390px responsive layout](screenshots/mobile-live.png)

## Setup & Verification

Requirements: Python 3.10+ (stdlib only) and Node.js + Chrome (optional, for browser E2E checks).

```bash
# 1. Clone and enter
git clone https://github.com/kamfaichoi/long-tail-mortality-atlas.git
cd long-tail-mortality-atlas

# 2. Run the dashboard locally (prefers data/snapshot-live.json)
python3 -m http.server 8000
# open http://localhost:8000

# 3. Run automated statistical, browser E2E, and README checks
python3 scripts/verify_atlas.py
```

## Fetch fresh live data

```bash
export COINGECKO_API_KEY="your-key"
python3 scripts/fetch_snapshot.py --out data/snapshot-live.json
```

| Variable | Required | Purpose |
|---|---|---|
| `COINGECKO_API_KEY` | Yes, for live fetch | Analyst-plan key; read from env only, never written to output or client code |
| `SOLANA_RPC_URL` | No | Override the public Solana RPC endpoint (default `https://api.mainnet-beta.solana.com`) |

Run the fetch daily and archive dated copies under `data/archive/YYYY-MM-DD.json` to accumulate true `death_day` timestamps for continuous Kaplan–Meier curves.

## How CoinGecko API & Solana RPC are used

| Source | Endpoint / Method | Used for |
|---|---|---|
| CoinGecko Onchain | `/onchain/pools/megafilter?networks=solana` (5 sort strata) | Pool cohort screening: reserve, 24h volume, creation time, DEX |
| CoinGecko Onchain | `/onchain/networks/solana/tokens/{address}/info` | Symbol/name, GT Score |
| CoinGecko Onchain | `/onchain/networks/solana/tokens/{address}/top_holders` | Top-10 holder concentration |
| Solana JSON-RPC | `getMultipleAccounts` & `getAccountInfo` | Direct SPL mint layout verification (bytes 0–3 mint authority, bytes 46–49 freeze authority) |

Attribution ("Market data by CoinGecko") is shown wherever data appears; all derived statistics, Empirical Bayes shrinkage, and caveats are this project's own methodology.

## Methodology & Limitations

- **Sample frame:** Stratified cross-section across 5 CoinGecko megafilter sort orders, de-duplicated by mint keeping the deepest pool. Rates are sample statistics, not random population launch rates.
- **Single-snapshot survivorship & reserve proxy:** A single snapshot misses fully deleted pools, and current reserve proxies initial liquidity (`<$1k` reserve is 0% active by definition).
- **Small-sample shrinkage:** The Paste-a-Mint calculator applies Empirical Bayes shrinkage (`k = 10` toward the overall cohort prior) so small cohorts (e.g. `byreal` n=2) never emit misleading `100.0%` predictions.
- **Unmeasured / biased covariates:** In the `2026-12-08` snapshot, `gt_score` (`354/1,243`) and `top10_holder_share` (`80/1,243`, all `>50%`) clustered on the first 400 tokens (`pool_created_at_desc` and `h24_volume_usd_asc`); `scripts/fetch_snapshot.py` has been updated to use stratified round-robin sampling for future runs. `death_day`, `cause_of_death`, `serial_deployer`, and `lp_burned` are `null` in single-snapshot mode and are omitted rather than padded with dashes.

## Repo layout

```text
index.html                  Zero-build dashboard (vanilla JS + inline SVG)
data/snapshot-live.json     Live CoinGecko + Solana RPC snapshot (2026-12-08, n=1,243)
scripts/fetch_snapshot.py   CoinGecko + Solana RPC pipeline (stratified enrichment)
scripts/verify_atlas.py     Automated statistical, browser E2E, and README checks
screenshots/                Live dashboard screenshots (desktop & mobile)
```
