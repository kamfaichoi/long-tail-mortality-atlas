# Long-Tail Mortality Atlas

**Of every 100 tokens launched on Solana, how many are still alive a week
later — and which launchpad, liquidity band and red flags predicted it?**

A cohort survival study for the Superteam Earn × CoinGecko Long Tail
hackathon (Analytics, Data & Media track), built 1–15 Dec 2026.
Static-first: a scheduled Python fetch writes a cached snapshot JSON; the
dashboard is one HTML file with no build step and no client-side API key.

**Live demo:** https://kamfaichoi.github.io/long-tail-mortality-atlas/
**Demo video (2:32):** https://youtu.be/gdYvFwelWAE
**Repository:** https://github.com/kamfaichoi/long-tail-mortality-atlas

## Headline findings (live snapshot, 2026-12-08)

From `data/snapshot-live.json`: 1,243 unique Solana tokens (stratified
megafilter cross-section — newest / quietest / most-active pools; see
Limitations before quoting as a population rate).

| Horizon | Alive | Denominator | Rate |
|---|---|---|---|
| 1 day | 196 | 711 | 27.6% |
| 7 days | 158 | 574 | 27.5% |
| 30 days | 137 | 541 | 25.3% |

"Alive" = reserve ≥ $1,000 **and** 24h volume ≥ $100 at observation.
Mint authority still active on 38/1,243 tokens (3.1%) and freeze authority
on 34/1,243 (2.7%), both verified directly via Solana RPC. DEX mix:
pumpswap 443, raydium-clmm 426, pump-fun 202, meteora-damm-v2 68,
raydium 45, orca 29, others 30.

> The bundled `data/snapshot.json` is **SAMPLE data** (synthetic,
> production schema) so the UI also runs with no key. The dashboard prefers
> `data/snapshot-live.json` and shows a SAMPLE banner whenever the loaded
> snapshot has `meta.source == "sample"`. Never quote sample numbers.

## Setup

Requirements: Python 3.10+ (stdlib only — nothing to pip install) and any
static file server.

```bash
# 1. Clone and enter
git clone <repo-url> && cd <repo>

# 2. Run the dashboard (uses the bundled live snapshot; sample fallback)
python3 -m http.server 8000
# open http://localhost:8000

# 3. (Optional) regenerate the labelled sample snapshot
python3 scripts/make_sample.py
```

## Fetch fresh live data

```bash
cp .env.example .env        # fill in COINGECKO_API_KEY; .env is gitignored
set -a; . ./.env; set +a
python3 scripts/fetch_snapshot.py --out data/snapshot-live.json
```

Environment variables (see `.env.example`):

| Variable | Required | Purpose |
|---|---|---|
| `COINGECKO_API_KEY` | Yes, for live fetch | Analyst-plan key; read from env only, never written to output or client code |
| `SOLANA_RPC_URL` | No | Override the public Solana RPC endpoint (default `https://api.mainnet-beta.solana.com`) |

Run the fetch daily and keep the dated copies under `data/archive/`
(e.g. `data/archive/2026-12-08.json`): repeated snapshots are what turn
horizon reads into true death-day / median-time-to-death measurement
(Kaplan–Meier curves, cause-of-death).

## How CoinGecko API is used

CoinGecko onchain data is the core dataset — every number on the page
derives from it:

| Endpoint | Plan | Used for |
|---|---|---|
| `/onchain/pools/megafilter?networks=solana` (multiple sort strata) | Analyst+ | Cohort screening: pools with reserve, 24h volume, creation time, DEX |
| `/onchain/networks/solana/new_pools` | All | Demo-tier fallback cohort source |
| `/onchain/networks/solana/tokens/{address}/info` | All | Symbol/name, GT Score, reported mint/freeze authority |
| `/onchain/networks/solana/tokens/{address}/top_holders` | Analyst+ | Top-10 holder concentration covariate |

The key lives only in the fetch script's environment
(`x-cg-pro-api-key` header on `pro-api.coingecko.com`). The browser never
sees it — the dashboard reads the cached snapshot JSON. Attribution
("Market data by CoinGecko") is shown wherever data appears; survival
statistics are this project's own methodology, not CoinGecko fields.

## How Solana is used

Mint and freeze authority are **verified directly onchain**, not taken from
any aggregator: `scripts/fetch_snapshot.py` calls Solana JSON-RPC
`getMultipleAccounts` (public RPC by default, `SOLANA_RPC_URL` to override)
on each mint account and parses the SPL mint layout — COption tag at bytes
0–3 for mint authority, bytes 46–49 for freeze authority; tag 0 = revoked.
In the 2026-12-08 run all 1,243 mints were RPC-verified. These two
covariates are the study's headline red flags, so they are read from the
chain itself. The Paste-a-Mint calculator also checks unknown mints live
in-browser via Solana RPC `getAccountInfo`, with graceful fallback.
(CoinGecko's onchain Solana data also satisfies the track's Solana
requirement; the RPC check makes it independently verifiable.)

## Features

- **Paste-a-Mint Live Survival Calculator** (above the fold): cohort lookup
  if the mint is in the snapshot; otherwise launchpad/liquidity/flag inputs
  forecast from that cohort's base rates adjusted by flag hazard multipliers
  (proportional-hazards approximation; multipliers are unadjusted, so
  correlated flags double-count somewhat — stated in UI). Individual token
  share card exports as PNG.
- **Survival by launchpad/DEX and liquidity band** at 1/7/30 days, plus
  **Kaplan–Meier curves** over observed `death_day` with a standard/strict
  death-definition toggle (strict: reserve ≥ $10k, volume ≥ $1k) and
  right-censoring at token age.
- **Cause-of-death breakdown** and **GT Score calibration** (7d/30d survival
  by GT band) once daily snapshots accumulate death days.
- **Red-flag table**: mint/freeze authority, top-10 holder share > 50%,
  GT Score < 40, sub-$1k liquidity, serial-deployer / LP-burn covariates
  (schema present; live fetch leaves deployer/LP fields null with TODOs —
  nulls are never guessed).
- **CSV + JSON cohort downloads** so anyone can re-cut the thresholds.

## Methodology in one paragraph

Cohort = tokens with an observed Solana pool, de-duplicated by mint keeping
the deepest pool, sampled in labelled strata (`sample_stratum` per token).
"Alive" at a horizon = reserve ≥ $1,000 **and** 24h volume ≥ $100. A token
enters only horizons it is old enough to have reached (younger = null,
excluded from the denominator, never counted dead). Survival is reported by
launchpad/DEX and liquidity band at 1/7/30 days, plus unadjusted red-flag
comparisons.

## Limitations (stated in the UI too)

- The live snapshot is a **stratified cross-section, not a random launch
  cohort** (megafilter has no creation-date filter); rates are sample
  statistics, not population survival. Daily archiving builds the true
  cohort prospectively.
- A single snapshot sees pools that still exist — survivorship bias against
  fully-removed pools.
- "Initial liquidity" is proxied by observed reserve until daily snapshots
  accumulate true launch values.
- Launchpad attribution follows the DEX of the deepest pool.
- Red-flag comparisons are unadjusted and correlational.

## Screenshots

<!-- TODO before submission: retake all screenshots against LIVE data
     (no SAMPLE banner) and replace the placeholders below. Existing
     dashboard-sample.png / dashboard-v2.png / km-v2.png show sample data
     and must not be submitted as results. -->

1. `screenshots/dashboard-live.png` — _TODO: dashboard top, live KPIs_
2. `screenshots/survival-live.png` — _TODO: survival / Kaplan–Meier view_
3. `screenshots/red-flags-live.png` — _TODO: red-flag table_
4. `screenshots/share-card-live.png` — _TODO: Paste-a-Mint + share card_

## Repo layout

```
index.html                  dashboard (vanilla JS + inline SVG, no build)
data/snapshot-live.json     live CoinGecko snapshot the page prefers
data/snapshot.json          labelled synthetic sample, same schema
data/archive/               dated daily snapshots (true-cohort build-up)
scripts/fetch_snapshot.py   CoinGecko + Solana RPC pipeline (stdlib only)
scripts/make_sample.py      labelled synthetic snapshot generator
screenshots/                submission screenshots (live data only)
.env.example                key template (real key never committed)
.gitignore                  excludes .env and other secrets
```

## Attribution

Market data by [CoinGecko](https://www.coingecko.com). Mint/freeze
authority verified via Solana RPC. Survival methodology and all derived
statistics are this project's own.
