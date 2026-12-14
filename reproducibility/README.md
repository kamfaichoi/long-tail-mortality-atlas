# Reproducibility pack — audit in under a minute

No API key, no build, Python 3 standard library only.

```bash
git clone https://github.com/kamfaichoi/long-tail-mortality-atlas.git
cd long-tail-mortality-atlas
python3 reproducibility/reproduce.py
```

Expected output (2026-12-12 snapshot): `n=1235`, 7d `164/592 = 27.7%`,
30d `139/547 = 25.4%`, persistence `151/165 = 91.5%`, final line `PASS`.
The script asserts the published headline; any drift fails loudly.

## What it recomputes

| Published number | Source file | Definition |
|---|---|---|
| 1,235 tokens | `data/snapshot-live.json` | Unique mints, 5 CoinGecko megafilter strata, deepest pool per mint |
| 27.7% (164/592) | same | Age ≥7d, reserve ≥$1k and 24h volume ≥$100 (Standard) |
| 91.5% (151/165) | `data/longitudinal.json` + `data/archive/2026-12-08..12.json` | Same-mint 4-day persistence, conditional on re-observation (165/362 re-observed; IPW 89.7% restricted 277/362; Manski [41.7%, 96.1%], not a CI) |
| Mint 44 / freeze 39 active | snapshot authority fields | Verified via Solana RPC at snapshot time |

## Threshold sensitivity (same n=592 aged ≥7d, recomputed by the script)

| Reserve / volume gate | Alive | Rate |
|---|---|---|
| ≥$500 / ≥$50 | 210/592 | 35.5% |
| **≥$1,000 / ≥$100 (Standard)** | **164/592** | **27.7%** |
| ≥$2,000 / ≥$200 | 163/592 | 27.5% |
| ≥$10,000 / ≥$1,000 (Strict) | 156/592 | 26.4% |
| Any reserve > $0 (still quoted) | 587/592 | 99.2% |

Reading: near the Standard gate the rate is flat (27.7% → 27.5% → 26.4%);
the headline is not a knife-edge threshold artefact. The 99.2% row is the
definition-inflation warning — "still quoted" is not "alive".

## Honest limits

- Indexed sample, not a birth cohort: 27.7% ≠ launch survival (~0.4–2.3% in cohort studies).
- Absence from a later archive is censoring, not death; persistence conditions on re-observation.
- Fresh data needs your own CoinGecko key: `scripts/fetch_snapshot.py` (key from env only).
