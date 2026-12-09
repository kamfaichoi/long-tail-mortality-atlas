# Longitudinal Snapshot Plan

## Objective

Convert the single-point cross-sectional snapshot (`data/snapshot-live.json`, `2026-12-09`, `n=1,247`) into an append-only daily panel under `data/archive/YYYY-MM-DD.json` without fabricating historical `death_day` timestamps.

## Cadence & Schedule (UTC)

- **Daily capture window:** `06:00 UTC` (matches the baseline `2026-12-09T06:16:45Z` snapshot).
- **Pre-deadline sprint (2026-12-10 through 2026-12-15 23:59 UTC):**
  - Run `scripts/fetch_snapshot.py` once daily at `06:00 UTC` (`2026-12-10` .. `2026-12-15`, yielding 6 additional daily panels if executed each day).
  - Validate and archive immediately via `scripts/archive_snapshot.py`.
- **Post-deadline continuation (2026-12-16 onward):**
  - Continue daily `06:00 UTC` archiving for at least 30 days so newly observed pools accumulate full 1d, 7d, and 30d longitudinal trajectories.

## Archive Naming & Manifest

- **Dated snapshots:** `data/archive/YYYY-MM-DD.json` (UTC date parsed from `meta.generated_at`).
- **Manifest:** `data/archive/index.json` stores an ordered `snapshots` array where each entry records:
  - `date` (`YYYY-MM-DD`)
  - `file` (`YYYY-MM-DD.json`)
  - `n` (`n_tokens`)
  - `sha256` (hex digest of the archived JSON bytes)
  - `generated_at` (ISO-8601 UTC timestamp)
- **Immutability:** `scripts/archive_snapshot.py` refuses to overwrite an existing `YYYY-MM-DD.json` unless `--force` is explicitly passed.

## `death_day` Determination & Kaplan–Meier Assumptions

- **Single-snapshot honesty:** In a single snapshot, `death_day` and `death_day_strict` remain `null` (never backfilled or guessed).
- **Panel `death_day` rule:** Once multiple dated archives exist for a mint:
  - **Standard:** `reserve_usd_now >= 1000` AND `volume24h_usd_now >= 100`.
  - **Strict:** `reserve_usd_now >= 10000` AND `volume24h_usd_now >= 1000`.
  - `death_day` is assigned only when a token was observed **active** on at least one prior archive date and subsequently transitions to **inactive** on archive date `t_d`, measured as `(t_d - created_at)` in days.
  - Tokens already inactive at first observation are **left-truncated** (excluded from naive time-to-death averages or flagged separately).
  - Tokens still active at the latest archive date are **right-censored** at `(t_last - created_at)`.
- **Kaplan–Meier assumptions:**
  1. Right-censoring is non-informative conditional on launchpad stratum.
  2. Pools deleted completely from CoinGecko megafilter between snapshots must be tracked against the prior day's mint set (attrition = unobserved/deleted rather than silently dropped).

## Failure, Retry & Quality Gates

- **Fetch retries:** `scripts/fetch_snapshot.py` uses bounded retries (2 retries with linear backoff on HTTP 429/5xx or network timeout) and skips failed per-token enrichment calls without aborting the cohort.
- **Quality gates before archiving:**
  1. `meta.n_tokens == len(tokens)` and `n_tokens >= 1000`.
  2. `scripts/verify_atlas.py` snapshot invariants pass (fixed 30d threshold ladder monotonicity, age-decay monotonicity, non-null `alive_Xd` iff `age >= Xd`).
  3. `scripts/archive_snapshot.py --dry-run` succeeds before writing.
- **If a daily run fails:** Retry within 2 hours; if CoinGecko API quota or upstream outage persists, log the missed UTC date in the run notes and do **not** backfill with synthetic data.

## Manual GitHub Actions Example (`workflow_dispatch` only)

For reproducibility, automation should remain opt-in (`workflow_dispatch` only, no enabled cron schedule and no committed secrets):

```yaml
name: Manual Snapshot Archive
on:
  workflow_dispatch:
jobs:
  archive:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Fetch and archive snapshot
        env:
          COINGECKO_API_KEY: ${{ secrets.COINGECKO_API_KEY }}
          SOLANA_RPC_URL: ${{ vars.SOLANA_RPC_URL }}
        run: |
          python3 scripts/fetch_snapshot.py --out data/snapshot-live.json
          python3 scripts/archive_snapshot.py --snapshot data/snapshot-live.json --archive-dir data/archive
          python3 scripts/verify_atlas.py
```
