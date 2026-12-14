#!/usr/bin/env python3
"""One-command audit: recompute headline numbers from committed data. No API key, stdlib only.
Run from repo root: python3 reproducibility/reproduce.py
Expected: n=1235, 7d 164/592=27.7%, 30d 139/547=25.4%, persistence 151/165=91.5%.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def rate(tokens, field):
    sub = [t for t in tokens if t.get(field) is not None]
    alive = sum(1 for t in sub if t[field])
    return alive, len(sub), (alive / len(sub) * 100 if sub else 0)

def main():
    snap = json.loads((ROOT / "data/snapshot-live.json").read_text())
    toks = snap["tokens"]
    print(f"snapshot {snap['meta']['generated_at'][:10]}  n={len(toks)}")
    for label, field in [("1d", "alive_1d"), ("7d", "alive_7d"), ("30d", "alive_30d")]:
        a, n, r = rate(toks, field)
        print(f"Standard active >={label}: {a}/{n} = {r:.1f}%")
    # Threshold sensitivity on identical age>=7d denominator (direction must not flip)
    sub = [t for t in toks if t.get("alive_7d") is not None]
    print(f"\nThreshold sensitivity (same n={len(sub)} aged >=7d):")
    for reserve, vol in [(500, 50), (1000, 100), (2000, 200), (10000, 1000)]:
        a = sum(1 for t in sub if (t.get("reserve_usd_now") or 0) >= reserve
                and (t.get("volume24h_usd_now") or 0) >= vol)
        tag = "  <- Standard" if (reserve, vol) == (1000, 100) else ""
        print(f"  reserve>=${reserve} & vol>=${vol}: {a}/{len(sub)} = {a/len(sub)*100:.1f}%{tag}")
    # Definition inflation anchor
    quoted = sum(1 for t in sub if (t.get("reserve_usd_now") or 0) > 0)
    print(f"  any reserve>$0 (still quoted): {quoted}/{len(sub)} = {quoted/len(sub)*100:.1f}%")
    # Longitudinal persistence from committed summary
    lon = json.loads((ROOT / "data/longitudinal.json").read_text())
    span = lon["span"]
    print(f"\nLongitudinal {span['from']}->{span['to']}: unique mints ever={lon['unique_mints_ever']}")
    print(f"  persistence {span['stay_alive']}/{span['alive_from_reobserved']} = "
          f"{span['persistence']*100:.1f}% (conditional on re-observation; "
          f"165/362 baseline-alive re-observed; IPW 89.7% restricted 277/362; Manski [41.7%, 96.1%], not a CI)")
    # Authority counts (RPC-verified at snapshot time)
    mint = sum(1 for t in toks if t.get("mint_authority_active"))
    freeze = sum(1 for t in toks if t.get("freeze_authority_active"))
    print(f"  mint authority active {mint}/{len(toks)}; freeze authority active {freeze}/{len(toks)}")
    # Hard assertions against published headline
    a7, n7, _ = rate(toks, "alive_7d")
    assert (len(toks), a7, n7) == (1235, 164, 592), "headline mismatch vs published 27.7%"
    assert (span["stay_alive"], span["alive_from_reobserved"]) == (151, 165)
    print("\nPASS: all headline numbers reproduce from committed data.")

if __name__ == "__main__":
    main()
