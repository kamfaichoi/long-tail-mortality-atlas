# Long-Tail Mortality Atlas

**Across 1,235 Solana tokens sampled from 5 CoinGecko megafilter strata, how many remain active past 1, 7, and 30 days — and which launchpads, reserve regimes, and onchain flags separate active pools from dead ones?**

A cohort survival and market-structure study for the CoinGecko Long Tail hackathon (Analytics & Insights track). Static-first: a Python fetch script writes a cached snapshot JSON (`data/snapshot-live.json`); the dashboard is a single zero-build `index.html` with no client-side API key.

## Live Demo

- **Live demo:** https://kamfaichoi.github.io/long-tail-mortality-atlas/
- **Demo video:** https://github.com/kamfaichoi/long-tail-mortality-atlas/releases/download/demo-v5/long-tail-mortality-atlas-demo-v5.mp4 (V5 cut with 2026-12-12 figures; release: https://github.com/kamfaichoi/long-tail-mortality-atlas/releases/tag/demo-v5)
- **Snapshot:** `2026-12-12` (`n = 1,235` unique Solana tokens across 5 CoinGecko strata; not a random launch cohort)

![Dashboard overview and Paste-a-Mint calculator](screenshots/dashboard-live.png)

![Fixed-cohort threshold ladder and Standard vs. Strict sensitivity](screenshots/survival-live.png)

![Authority Simpson's paradox check and shareable cohort card](screenshots/red-flags-live.png)

![Mobile 390px responsive layout](screenshots/mobile-live.png)

## Headline Findings

From `data/snapshot-live.json` (`2026-12-12`): **1,235 unique Solana tokens** across 5 CoinGecko `/onchain/pools/megafilter` strata (newest / quietest / most-active; not a random launch cohort).

> **Read this first — units and denominators:** **1,235** = unique mint addresses (tokens) in the 2026-12-12 snapshot, de-duplicated by mint keeping only each mint's deepest pool (other pools ignored; reserve/volume may understate total mint liquidity). **592** = subset of those 1,235 whose deepest pool was aged ≥7d (164/592 = 27.7%). **3,897** = union of unique mints across five daily archives 8–12 Dec (daily n ≈ 1,233–1,248), not a single-day denominator. Birth-cohort studies report day-7 survival ~0.4–2.3% (sources below); our 27.7% is an indexed-sample rate, not launch survival.
>
> **91.5%, same screen:** **151/165 = 91.5%** (95% CI 86–95%) of baseline-alive mints that were re-observed stayed alive over 4 days; only **165/362 (45.6%)** of baseline-alive mints were re-observed. Stratum IPW = **89.7%**. Assumption-free Manski bounds = **[41.7%, 96.1%]** — worst-case bounds if every unobserved mint died or survived, **not** a confidence interval. Do not quote 91.5% as survival of all 362. Daily persistence 88–93%; absence ≠ death. Reproduce: `python3 scripts/longitudinal.py`.

| Metric / Horizon | Active | Denominator | Rate | 95% Wilson CI |
|---|---|---|---|---|
| Active among age ≥ 1d (Standard) | 209 | 721 | 29.0% | 25.8–32.4% |
| Active among age ≥ 7d (Standard) | 164 | 592 | 27.7% | 24.3–31.4% |
| Active among age ≥ 30d (Standard) | 139 | 547 | 25.4% | 21.9–29.2% |
| Active among age ≥ 7d (Strict) | 156 | 592 | 26.4% | 23.0–30.0% |

"Standard active" = pool reserve ≥ $1,000 **and** 24h volume ≥ $100 at observation ("Strict" = ≥ $10,000 reserve and ≥ $1,000 volume).

1. **Launchpad divergence (groups with n ≥ 20 aged ≥ 7d):** Established CLMMs retain far higher 7-day activity (**`orca`: 81.5%** [22/27], **`raydium-clmm`: 36.5%** [128/351]) than bonding/meme DEXs (**`pumpswap`: 3.3%** [5/151]; `pump-fun` 0/11 is Low n — most survivors graduate off the bonding curve, so current deepest-pool DEX ≠ birth launchpad). Small-sample DEXs (`byreal`, `manifest`, `raydium-launchlab`, `meteora-dbc`) are flagged **Low n** and excluded from rankings.
2. **Fixed-denominator monotonicity:** On the fixed mature cohort (`age ≥ 30d`, n=547), activity is non-increasing across stricter thresholds: any 24h volume > $0 (**40.4%**, 221/547) → vol ≥ $100 (**25.4%**, 139/547) → Standard (**25.4%**, 139/547) → Strict (**24.7%**, 135/547) → Deep ≥$100k/≥$10k (**24.3%**, 133/547). The vol≥$100 and Standard steps coincide because every ≥30d pool with ≥$100 volume also holds ≥$1k reserve in this snapshot.
3. **Simpson's paradox on mint/freeze authority:** Mint and freeze authority are verified directly onchain via Solana RPC (mint active 44/1,235, freeze 39/1,235 in 2026-12-12 snapshot). Raw active-mint tokens appear more active (`87.8%` [36/41] vs `23.2%` [128/551] revoked) because active-mint tokens are predominantly institutional/bridged assets (`USDT`, `PYUSD`, `WBTC`, `TSLAx`) on CLMM DEXs, while long-tail launchpads revoke authority by default.
4. **Phantom CLMM reserves:** `265` pools report `≥$10M` reserve with `<$100` 24h volume (stale/virtual concentrated-liquidity quotes), demonstrating why reserve alone cannot define token survival.

## Definition inflation (original finding)

On the identical age-≥7d denominator (n=592, 2026-12-12), “alive” ranges from **99.2%** (587/592, any reserve > $0) to **78.2%** (reserve ≥$100), **41.9%** (any 24h volume), **27.7%** Standard (164/592), and **26.4%** Strict (156/592) — a **3.6× definition-inflation multiplier** inside one sample. Versus birth-cohort day-7 survival (~0.4–2.3%), the indexed-sample rate is **12–69×** higher purely from denominator choice. The dashboard publishes the full ladder; no single definition is hidden.


## Longitudinal original findings (8–12 Dec archives)

- **Age hazard cliff:** pooled daily death hazard by pool age: <1d **48.0%** (49/102) → 1–7d 16.5% → 7–30d **1.1%** (1/87) → 90–365d 0.9% (conditional on re-observation).
- **Two death modes, zero overlap:** 71 daily deaths = 41 reserve collapses (all pumpswap, median reserve $103,760 → $0.0025, volume rising) + 30 volume collapses (27 raydium-clmm, median reserve $1.65B unchanged, volume → $0).
- **Phantom immortality:** phantom pools stayed phantom in 1,013/1,015 re-observed transitions (99.8%).
- **Selection bounds:** 91.5% persistence conditions on re-observation (165/362 baseline-alive); IPW by stratum = 89.7%; Manski bounds [41.7%, 96.1%]. Pooled daily persistence 90.9% (709/780).

## Paste-a-Mint Risk Score (0–100)

Outputs are labelled by kind: **Observed profile** = measured snapshot facts (mint found in cohort); **Cohort-based estimate** = forecast from similar launchpad/reserve-band mints, **not** an individual prediction for that mint. Every mint gets a transparent score (higher = riskier): forecast mortality ≤55 + mint/freeze authority ≤24 (live Solana RPC when not in cohort) + reserve band ≤12 + current activity ≤9. Components are displayed with the score. Identical formula for all mints; not financial advice.

Boundary behaviour (all covered in `index.html` `runCalc`):

| Input | Behaviour |
|---|---|
| Malformed address (not 32–44 base58) | Inline format error, no forecast |
| Well-formed but non-existent mint | RPC returns no account → error shown, no forecast |
| Existing account that is not an SPL/Token-2022 mint | Error shown, no forecast |
| Mint not in snapshot | Cohort-based estimate + live RPC authority check |
| Small cohort (7d n < 30) | "Low n" badge; Empirical Bayes shrinkage k=10 toward overall prior |
| RPC timeout / HTTP error / rate limit | Authority shown as **UNKNOWN — not verified safe**; score marked provisional on selected flags, never shown as revoked/safe |

## One-chart insight cards

The insight-card generator exports 1600×900 PNGs (front-loaded mortality 91.5%, definition inflation, mortality funnel) with definition, denominator and CoinGecko attribution baked in, plus copy-ready post text — shareable without becoming misinformation.

## Reproducibility checklist

**Judge path, no API key, ~5 minutes** (uses the committed snapshot; numbers must match the live site):

```bash
git clone https://github.com/kamfaichoi/long-tail-mortality-atlas.git
cd long-tail-mortality-atlas
python3 -m http.server 8000        # open http://localhost:8000 — expect 27.7% (164/592), n=1,235
python3 scripts/longitudinal.py    # recomputes 91.5% (151/165), 165/362, IPW/Manski inputs from data/archive/
python3 scripts/verify_atlas.py --skip-browser   # snapshot invariants, README, archive checks (no Chrome needed)
python3 scripts/verify_atlas.py    # full suite incl. headless-Chrome E2E if Chrome is installed
```

Expected: headline 27.7% (164/592), 30d 25.4% (139/547), longitudinal 91.5% (151/165; 165/362 re-observed; IPW 89.7% (restricted to strata with re-observation, 277/362 baseline-alive; newest stratum 85 excluded — positivity limit); Manski [41.7%, 96.1%]). If `verify_atlas.py` prints `[SKIP] Browser E2E`, install Chrome/Chromium to run screenshot/overflow checks; all non-browser checks still run.

1. Exact inputs: `data/snapshot-live.json`, `data/longitudinal.json`, `data/archive/2026-12-08.json` … `2026-12-13.json`.
2. Regenerate fresh data (needs your own CoinGecko key, see Setup): `scripts/fetch_snapshot.py`; longitudinal: `scripts/longitudinal.py`; verify: `scripts/verify_atlas.py`.
3. Full cohort CSV/JSON download from the dashboard.
4. Permanent share surfaces: `?embed=1`, `?mint=<address>`, insight PNGs.
5. Zero build step, no client-side API key; `.env` is git-ignored and the key is read from env only, never written to output.

## Daily Mortality Brief

The dashboard computes a **Daily Mortality Brief** directly from the loaded snapshot (`data/snapshot-live.json`) near the top of the page, summarizing:

- Snapshot date and total observed tokens (`n=1,235`, 2026-12-12)
- 7d (`27.7%`, `164/592`) and 30d (`25.4%`, `139/547`) Standard active rates + longitudinal persistence 91.5%/4d
- Best and weakest launchpads among groups with `n ≥ 20` aged ≥ 7d (`orca 81.5%` vs. `pumpswap 3.3%`)
- Phantom/ghost reserve count (`265` pools ≥$10M reserve with <$100 24h volume) and the 5-strata non-random sample caveat
- **Copy for X** button producing a ≤280-character post with the live demo URL and clipboard fallback feedback, alongside a **100-token icon array** (`28/100` at 7d, toggleable to `25/100` at 30d)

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
- **Frozen cohort:** the headline cohort is intentionally frozen at the
  2026-12-12 snapshot (n=1,235) so every number reproduces exactly from
  committed data; daily archives continue in `data/archive/`
  (2026-12-08…13). An "Aging" badge after 2026-12-14 means
  frozen-for-reproducibility, not a broken pipeline. Paste-a-Mint
  mint/freeze authority checks remain live via Solana RPC.

### External cohort sources (0.4–2.3%) & Kaplan–Meier panel

The 0.4–2.3% birth-cohort range is cited from competitor hackathon studies
(definitions differ; cited for denominator contrast, never pooled with ours):

- **0.4%** = 11/3,126 Pump.fun tokens alive at day 7 (reserve ≥$1k & 24h vol ≥$100):
  https://github.com/letiggo/solana-launchpad-survival
- **2.3%** = 11/474 Dec-1 cohort alive at day 7 (reserve ≥$1k & 24h vol >$0):
  https://github.com/gitgit-ui/launchpad-survival-atlas

**Kaplan–Meier (activated from dated archives):** discrete-time KM on
baseline-alive mints (2026-12-08 → 2026-12-12), computed by
`scripts/longitudinal.py` into `data/longitudinal.json` (`km`). Event = first
archive day re-observed inactive (absorbing convention, revivals ignored);
absence = censoring at last re-observation, never death; never-re-observed
mints censored at day 0 enter no risk set. Standard S(4) and Strict S(4) are
printed by the script with at-risk/event/censored tables and Greenwood 95%
CIs on the dashboard. Censoring is plausibly informative (strata rotate), so
S(t) is conditional persistence — read with Manski [41.7%, 96.1%] / IPW 89.7%.

**Share surfaces:** `?mint=<address>` deep link (auto-runs Paste-a-Mint and
scrolls to it), Copy ?mint= link, Copy verdict + link, recent-query chips
(localStorage, this browser only), `?embed=1`.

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

- **Counting units:** 1 row = 1 mint (token) represented by its deepest pool. 1,235 = unique mints 2026-12-12; 592 = subset aged ≥7d; 3,897 = union of unique mints over 8–12 Dec archives. Multi-pool mints contribute one row, so reserve/volume are deepest-pool values, not summed liquidity.
- **Sample frame:** Stratified cross-section across 5 CoinGecko megafilter sort orders, de-duplicated by mint keeping the deepest pool. Rates are sample statistics, not random population launch rates.
- **Single-snapshot survivorship & reserve proxy:** A single snapshot misses fully deleted pools, and current reserve proxies initial liquidity (`<$1k` reserve is 0% active by definition).
- **Small-sample shrinkage:** The Paste-a-Mint calculator applies Empirical Bayes shrinkage (`k = 10` toward the overall cohort prior) so small cohorts (e.g. `byreal` n=2) never emit misleading `100.0%` predictions.
- **Unmeasured / biased covariates:** `gt_score` and `top10_holder_share` enrichment clustered on newest/quietest strata (GT Score: 185 newest + 160 quietest + 54 tx-asc + 1 active of 400); `scripts/fetch_snapshot.py` has been updated to use stratified round-robin sampling for future runs. `death_day`, `cause_of_death`, `serial_deployer`, and `lp_burned` are `null` in single-snapshot mode and are never fabricated.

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
data/snapshot-live.json            Live CoinGecko + Solana RPC snapshot (2026-12-12, n=1,235)
data/longitudinal.json             Same-mint follow-up 8–12 Dec (scripts/longitudinal.py)
docs/longitudinal-snapshot-plan.md Daily UTC archiving plan, death_day & KM rules
scripts/fetch_snapshot.py          CoinGecko + Solana RPC pipeline (stratified enrichment)
scripts/archive_snapshot.py        Stdlib-only snapshot validator & dated archive manifest builder
scripts/verify_atlas.py            Automated statistical, README, archive, and browser E2E checks
screenshots/                       Live dashboard screenshots (desktop & mobile)
```
