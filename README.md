# Long-Tail Mortality Atlas

**Across 1,247 Solana tokens sampled from 5 CoinGecko megafilter strata, how many remain active past 1, 7, and 30 days — and which launchpads, reserve regimes, and onchain flags separate active pools from dead ones?**

A cohort survival and market-structure study for the CoinGecko Long Tail hackathon (Analytics & Insights track). Static-first: a Python fetch script writes a cached snapshot JSON (`data/snapshot-live.json`); the dashboard is a single zero-build `index.html` with no client-side API key.

## Live Demo

- **Live demo:** https://kamfaichoi.github.io/long-tail-mortality-atlas/
- **Demo video:** https://youtu.be/gdYvFwelWAE
- **Snapshot:** `2026-12-09T06:16:45Z` (`n = 1,247` unique Solana tokens across 5 CoinGecko strata; not a random launch cohort)

![Dashboard overview and Paste-a-Mint calculator](screenshots/dashboard-live.png)

![Fixed-cohort threshold ladder and Standard vs. Strict sensitivity](screenshots/survival-live.png)

![Authority Simpson's paradox check and shareable cohort card](screenshots/red-flags-live.png)

![Mobile 390px responsive layout](screenshots/mobile-live.png)

## Headline Findings

From `data/snapshot-live.json` (`2026-12-09`): **1,247 unique Solana tokens** across 5 CoinGecko `/onchain/pools/megafilter` strata (`h24_volume_usd_desc` 443, `reserve_in_usd_desc` 385, `pool_created_at_desc` 187, `h24_volume_usd_asc` 158, `h24_tx_count_asc` 74).

| Metric / Horizon | Active | Denominator | Rate | 95% Wilson CI |
|---|---|---|---|---|
| Active among age ≥ 1d (Standard) | 197 | 718 | 27.4% | [24.3%–30.8%] |
| Active among age ≥ 7d (Standard) | 159 | 587 | 27.1% | [23.6%–30.8%] |
| Active among age ≥ 30d (Standard) | 135 | 548 | 24.6% | [21.2%–28.4%] |
| Active among age ≥ 7d (Strict) | 153 | 587 | 26.1% | [22.7%–29.8%] |

"Standard active" = pool reserve ≥ $1,000 **and** 24h volume ≥ $100 at observation ("Strict" = ≥ $10,000 reserve and ≥ $1,000 volume).

1. **Launchpad divergence (groups with n ≥ 20 aged ≥ 7d):** Established CLMMs retain far higher 7-day activity (**`orca`: 61.3%** [19/31], **`raydium-clmm`: 37.9%** [127/335]) than bonding/meme DEXs (**`pumpswap`: 4.2%** [4/95], **`pump-fun`: 0.0%** [0/27]). Small-sample DEXs (`byreal`, `manifest`, `raydium-launchlab`, `meteora-dbc`) are flagged **Low n** and excluded from rankings.
2. **Fixed-denominator monotonicity:** On the fixed mature cohort (`age ≥ 30d`, n=548), activity decreases monotonically across stricter thresholds: any 24h volume > $0 (**58.2%**, 319/548) → vol ≥ $100 (**24.6%**, 135/548) → Standard (**24.6%**, 135/548) → Strict (**23.9%**, 131/548) → Deep ≥$100k/≥$10k (**23.0%**, 126/548).
3. **Simpson's paradox on mint/freeze authority:** Mint and freeze authority are verified directly onchain via Solana RPC (`1,247/1,247` = 100%). Raw active-mint tokens appear more active (`69.2%` vs `24.1%` revoked) because active-mint tokens are predominantly institutional/bridged assets (`USDT`, `PYUSD`, `WBTC`, `TSLAx`) on CLMM DEXs, while long-tail launchpads revoke authority by default.
4. **Phantom CLMM reserves:** `261` pools (`247` on `raydium-clmm`) report `≥$10M` reserve with `<$100` 24h volume (stale/virtual concentrated-liquidity quotes), demonstrating why reserve alone cannot define token survival.

## Daily Mortality Brief

The dashboard computes a **Daily Mortality Brief** directly from the loaded snapshot (`data/snapshot-live.json`) near the top of the page, summarizing:

- Snapshot UTC date and total observed tokens (`n=1,247`)
- 7d (`27.1%`, `159/587`) and 30d (`24.6%`, `135/548`) Standard active rates
- Best and weakest launchpads among groups with `n ≥ 20` aged ≥ 7d (`orca 61.3%` vs. `pump-fun 0.0%` / `pumpswap 4.2%`)
- Phantom/ghost reserve count (`261` pools ≥$10M reserve with <$100 24h volume) and the 5-strata non-random sample caveat
- **Copy for X** button producing a ≤280-character post with the live demo URL and clipboard fallback feedback, alongside a **100-token icon array** (`27/100` at 7d, toggleable to `25/100` at 30d)

## Embed & Share

### Compact Embed Mode (`?embed=1`)

Append `?embed=1` to hide secondary deep-dive tables and render only the header, freshness badge, headline KPIs, Daily Mortality Brief, 100-token icon array, scannable launchpad bars, and Paste-a-Mint calculator:

```html
<iframe
  src="https://kamfaichoi.github.io/long-tail-mortality-atlas/?embed=1"
  title="Long-Tail Mortality Atlas — Solana Token Survival"
  loading="lazy"
  width="100%"
  height="720"
  style="border:1px solid #e2e5eb;border-radius:12px;">
</iframe>
```

### Mint Deep Links (`?mint=<address>`)

Share or bookmark any Solana mint address directly. On load, `index.html` validates the base58 format, pre-fills Paste-a-Mint, runs the cohort forecast + live Solana RPC authority check, and syncs the URL via `history.replaceState` on subsequent queries:

- Example (cohort member): `https://kamfaichoi.github.io/long-tail-mortality-atlas/?mint=So11111111111111111111111111111111111111112`
- Invalid `?mint=` values show an inline format error without crashing.

### Freshness & Stale Rules

The header parses `meta.generated_at` in UTC and displays data age:

- `≤ 48h`: **Fresh**
- `> 48h – 7d`: **Aging**
- `> 7d`: **Stale** warning banner
- Date-only timestamps (no time component) display only the date and never claim live status.

## Setup

Requirements: Python 3.10+ (stdlib only) and Node.js 20+ + Google Chrome (optional, for browser E2E checks).

```bash
# 1. Clone and enter
git clone https://github.com/kamfaichoi/long-tail-mortality-atlas.git
cd long-tail-mortality-atlas

# 2. Run the dashboard locally (prefers data/snapshot-live.json)
python3 -m http.server 8000
# open http://localhost:8000
```

To fetch a fresh live snapshot:

```bash
cp .env.example .env
# Edit .env with your CoinGecko API key (never commit .env)
set -a; . ./.env; set +a
python3 scripts/fetch_snapshot.py --out data/snapshot-live.json
```

## Environment Variables

Defined in `.env.example` (and ignored via `.gitignore` when copied to `.env`):

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `COINGECKO_API_KEY` | Yes, for live fetch | *(empty)* | CoinGecko Onchain API key (`CG-...` uses `pro-api.coingecko.com`; pass `--plan demo` for Demo keys). Read from env only, never written to output or client code. |
| `SOLANA_RPC_URL` | No | `https://api.mainnet-beta.solana.com` | Solana JSON-RPC endpoint for onchain SPL mint/freeze authority verification. |

## How CoinGecko API & Solana RPC Are Used

| Source | Endpoint / Method | Used for |
|---|---|---|
| CoinGecko Onchain | `/onchain/pools/megafilter?networks=solana` (5 sort strata) | Pool cohort screening: `reserve_usd_now`, `volume24h_usd_now`, `created_at`, `dex`/`launchpad` |
| CoinGecko Onchain | `/onchain/networks/solana/tokens/{address}/info` | `symbol`, `name`, `gt_score` |
| CoinGecko Onchain | `/onchain/networks/solana/tokens/{address}/top_holders` | `top10_holder_share` |
| Solana JSON-RPC | `getMultipleAccounts` & `getAccountInfo` | Direct SPL mint layout verification (`mint_authority_active` bytes 0–3, `freeze_authority_active` bytes 46–49) |

Attribution ("Market data by CoinGecko; mint/freeze authority verified via Solana RPC.") is shown wherever data appears; all derived survival rates, Wilson CIs, Empirical Bayes shrinkage, and caveats are this project's own methodology.

## Methodology & Limitations

- **Sample frame:** Stratified cross-section across 5 CoinGecko megafilter sort orders, de-duplicated by mint keeping the deepest pool. Rates are sample statistics, not random population launch rates.
- **Single-snapshot survivorship & reserve proxy:** A single snapshot misses fully deleted pools, and current reserve proxies initial liquidity (`<$1k` reserve is 0% active by definition).
- **Small-sample shrinkage:** The Paste-a-Mint calculator applies Empirical Bayes shrinkage (`k = 10` toward the overall cohort prior) so small cohorts (e.g. `byreal` n=2) never emit misleading `100.0%` predictions.
- **Unmeasured / biased covariates:** `gt_score` and `top10_holder_share` enrichment in the initial snapshot clustered on the first 400 tokens (`pool_created_at_desc` and `h24_volume_usd_asc`); `scripts/fetch_snapshot.py` has been updated to use stratified round-robin sampling for future runs. `death_day`, `cause_of_death`, `serial_deployer`, and `lp_burned` are `null` in single-snapshot mode and are never fabricated.

## Longitudinal Snapshot Plan

See [docs/longitudinal-snapshot-plan.md](docs/longitudinal-snapshot-plan.md) for the daily `06:00 UTC` capture cadence (2026-12-10 through 2026-12-15 and post-deadline continuation), `death_day` transition rules, Kaplan–Meier censoring assumptions, retry/quality gates, and manual `workflow_dispatch` example.

Archive a validated snapshot locally with:

```bash
python3 scripts/archive_snapshot.py --dry-run
python3 scripts/archive_snapshot.py --snapshot data/snapshot-live.json --archive-dir data/archive
```

`scripts/archive_snapshot.py` refuses to overwrite existing `data/archive/YYYY-MM-DD.json` files unless `--force` is passed, and maintains `data/archive/index.json` with `date`, `n`, `sha256`, and `generated_at`.

## Verification

Run the automated statistical, documentation, archive, and headless Chrome E2E suite:

```bash
python3 scripts/verify_atlas.py
python3 scripts/archive_snapshot.py --help
python3 scripts/archive_snapshot.py --dry-run
```

## Repo Layout

```text
index.html                         Zero-build dashboard (vanilla JS + inline SVG, ?embed=1, ?mint=)
README.md                          Project documentation & methodology
.env.example                       Environment variable template (COINGECKO_API_KEY, SOLANA_RPC_URL)
.gitignore                         Excludes .env secrets and Python cache files
data/snapshot-live.json            Live CoinGecko + Solana RPC snapshot (2026-12-09, n=1,247)
docs/longitudinal-snapshot-plan.md Daily UTC archiving plan, death_day & KM rules
scripts/fetch_snapshot.py          CoinGecko + Solana RPC pipeline (stratified enrichment)
scripts/archive_snapshot.py        Stdlib-only snapshot validator & dated archive manifest builder
scripts/verify_atlas.py            Automated statistical, README, archive, and browser E2E checks
screenshots/                       Live dashboard screenshots (desktop & mobile)
```
