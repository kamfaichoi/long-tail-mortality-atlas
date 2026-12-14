#!/usr/bin/env python3
"""True longitudinal follow-up from dated daily archives.

Tracks the same mint addresses across data/archive/*.json snapshots.
IMPORTANT: absence from a later snapshot is NOT death -- the megafilter
strata rotate (newest/quietest strata turn over almost completely), so
presence retention is reported separately from conditional persistence
(alive at t+k given alive at t AND re-observed at t+k). This reconciles
the cross-sectional sample rate with birth-cohort studies: they measure
different populations (see README).
"""
import argparse, glob, json, math, os

ROOT = os.path.join(os.path.dirname(__file__), "..")

def alive(t, strict=False):
    r, v = t.get("reserve_usd_now"), t.get("volume24h_usd_now")
    if r is None or v is None:
        return False
    return r >= (10000 if strict else 1000) and v >= (1000 if strict else 100)

def wilson(k, n):
    if n == 0:
        return [None, None]
    p, z = k / n, 1.96
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(c - m, 4), round(c + m, 4)]

def km_curve(days, dates, strict=False):
    """Discrete-time Kaplan-Meier from baseline-alive mints (first archive day).
    Event = first later archive where the mint is re-observed inactive
    (absorbing-state convention; later revivals ignored). Censoring = last
    archive where re-observed alive; absence is censoring, never death.
    Mints never re-observed are censored at day 0 and enter no risk set --
    censoring is plausibly informative (strata rotate), so read with the
    Manski bounds / IPW in span, not as an unconditional survival curve."""
    base=[x for x,t in days[dates[0]].items() if alive(t,strict)]
    obs=[]
    for x in base:
        event,last=None,0
        for i,d in enumerate(dates[1:],1):
            if x in days[d]:
                last=i
                if not alive(days[d][x],strict):
                    event=i; break
        obs.append((event if event else last, 1 if event else 0))
    S,var,rows=1.0,0.0,[{"day":0,"at_risk":len(base),"events":0,"censored":sum(1 for t,e in obs if t==0),
                         "survival":1.0,"se":0.0,"ci95":[1.0,1.0]}]
    for tt in range(1,len(dates)):
        risk=sum(1 for t,e in obs if t>=tt)
        deaths=sum(1 for t,e in obs if t==tt and e)
        cens=sum(1 for t,e in obs if t==tt and not e)
        if risk and deaths:
            if risk>deaths: var+=deaths/(risk*(risk-deaths))  # Greenwood
            S*=1-deaths/risk
        se=S*math.sqrt(var)
        rows.append({"day":tt,"at_risk":risk,"events":deaths,"censored":cens,
                     "survival":round(S,4),"se":round(se,4),
                     "ci95":[round(max(0,S-1.96*se),4),round(min(1,S+1.96*se),4)]})
    return {"baseline_alive":len(base),"never_reobserved_censored_day0":rows[0]["censored"],
            "definition":"strict >=$10k/>= $1k" if strict else "standard >=$1k/>= $100","rows":rows}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--through", default="2026-12-12",
                    help="last archive date for headline span (frozen 2026-12-12; use latest date to extend)")
    args = ap.parse_args()
    days = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "data/archive/*.json"))):
        if os.path.basename(f)[:-5] > args.through:
            continue
        d = json.load(open(f))
        days[os.path.basename(f)[:-5]] = {t["address"]: t for t in d["tokens"]}
    dates = sorted(days)
    out = {"dates": dates, "n_per_day": {d: len(days[d]) for d in dates},
           "unique_mints_ever": len(set().union(*[set(v) for v in days.values()])),
           "transitions": [], "note": "Absence from a later stratified snapshot is not death; "
           "persistence is conditional on re-observation. See README."}
    for a, b in zip(dates, dates[1:]):
        both = set(days[a]) & set(days[b])
        aa = sum(alive(days[a][x]) for x in both)
        stay = sum(alive(days[a][x]) and alive(days[b][x]) for x in both)
        out["transitions"].append({
            "from": a, "to": b, "reobserved": len(both),
            "presence_retention": round(len(both) / len(days[a]), 4),
            "alive_from_reobserved": aa, "stay_alive": stay,
            "persistence": round(stay / aa, 4) if aa else None,
            "persistence_ci95": wilson(stay, aa),
            "died": sum(alive(days[a][x]) and not alive(days[b][x]) for x in both),
            "revived": sum(not alive(days[a][x]) and alive(days[b][x]) for x in both)})
    a, b = dates[0], dates[-1]
    both = set(days[a]) & set(days[b])
    aa = sum(alive(days[a][x]) for x in both)
    stay = sum(alive(days[a][x]) and alive(days[b][x]) for x in both)
    out["span"] = {"from": a, "to": b, "days": len(dates) - 1,
                   "reobserved": len(both), "of": len(days[a]),
                   "presence_retention": round(len(both) / len(days[a]), 4),
                   "alive_from_reobserved": aa, "stay_alive": stay,
                   "persistence": round(stay / aa, 4) if aa else None,
                   "persistence_ci95": wilson(stay, aa),
                   "retention_by_stratum": {
                       s: {"n": sum(1 for t in days[a].values() if t["sample_stratum"] == s),
                           "reobserved": sum(1 for x, t in days[a].items()
                                             if t["sample_stratum"] == s and x in days[b])}
                       for s in sorted(set(t["sample_stratum"] for t in days[a].values()))}}
    # IPW restricted to strata with re-observation (positivity); Manski bounds assumption-free
    base_alive = {x: t for x, t in days[a].items() if alive(t)}
    strata = {}
    for x, t in base_alive.items():
        d = strata.setdefault(t["sample_stratum"], {"base": 0, "re": 0, "stay": 0})
        d["base"] += 1
        if x in days[b]:
            d["re"] += 1
            d["stay"] += alive(days[b][x])
    inc = {k: v for k, v in strata.items() if v["re"] > 0}
    ipw_den = sum(v["base"] for v in inc.values())
    ipw = sum(v["base"] * v["stay"] / v["re"] for v in inc.values()) / ipw_den if ipw_den else None
    out["span"]["baseline_alive"] = len(base_alive)
    out["span"]["ipw_restricted"] = round(ipw, 4) if ipw else None
    out["span"]["ipw_coverage"] = f"{ipw_den}/{len(base_alive)} baseline-alive; strata with 0 re-observed excluded (positivity limit)"
    out["span"]["manski_bounds"] = [round(stay / len(base_alive), 4),
                                    round((stay + len(base_alive) - aa) / len(base_alive), 4)]
    out["span"]["strata_baseline_alive"] = strata
    out["km"]={"from":a,"to":b,"standard":km_curve(days,dates,False),"strict":km_curve(days,dates,True),
               "caveat":"Absence=censoring at last re-observation; first inactive=event (revivals ignored); never-reobserved censored day 0, enter no risk set; informative censoring likely -- read with Manski/IPW."}
    path = os.path.join(ROOT, "data/longitudinal.json")
    json.dump(out, open(path, "w"), indent=1)
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    main()
