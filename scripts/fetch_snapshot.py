#!/usr/bin/env python3
"""Build a live snapshot from CoinGecko onchain (Solana) data + Solana
public-RPC mint/freeze verification. Stdlib only.

Usage:
  set -a; . ./.env; set +a
  python3 scripts/fetch_snapshot.py --out data/snapshot-live.json

Key handling: COINGECKO_API_KEY from env only, never hardcoded, never
written to output. Analyst keys (CG-...) are forced onto the Pro host
(pro-api.coingecko.com + x-cg-pro-api-key); there is no silent fallback to
the demo host. --plan demo exists only for explicit demo keys.

Robustness: every request has a short timeout, bounded retries with
backoff on 429/5xx/network errors, and skip-on-fail at the call site, so a
single slow RPC batch or holders call can never hang the run. Enrichment
runs concurrently (Analyst allows 500 RPM) under an overall deadline.

Cohort honesty note: megafilter has no creation-date filter, so this is a
stratified cross-section, not a random launch cohort: newest pools
(pool_created_at_desc), quietest pools (h24_volume_usd_asc /
h24_tx_count_asc) and most active pools (h24_volume_usd_desc), each token
tagged with sample_stratum. alive_1d/7d/30d = current reserve/volume vs
the alive definition for tokens already older than that horizon; younger
tokens get null and leave that horizon's denominator. True historical
survival needs repeated daily snapshots — run daily and archive outputs
(data/archive/YYYY-MM-DD.json); the schema is stable for merging.
"""
import argparse, base64, json, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ALIVE = {"min_reserve_usd": 1000, "min_volume24h_usd": 100}
ALIVE_STRICT = {"min_reserve_usd": 10000, "min_volume24h_usd": 1000}
RPC = os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
# (megafilter sort, pages of 20) — stratified cross-section, see docstring.
STRATA = [("pool_created_at_desc", 10), ("h24_volume_usd_asc", 8),
          ("h24_tx_count_asc", 4), ("h24_volume_usd_desc", 25),
          ("reserve_in_usd_desc", 20)]  # balanced so aged-alive is represented
START = time.time()
DEADLINE = 600  # seconds; enrichment stages skip once exceeded

def log(*a):
    print(f"[{time.time()-START:6.1f}s]", *a, flush=True)

def http_json(url, headers=None, payload=None, timeout=10, retries=2):
    """Bounded retries on 429/5xx/network; raises last error otherwise."""
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                url, headers=headers or {},
                data=json.dumps(payload).encode() if payload else None,
                method="POST" if payload else "GET")
            if payload: req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            last = e
            if e.code != 429 and e.code < 500:
                raise
        except Exception as e:  # timeout / DNS / reset: retry, then skip upstream
            last = e
        if attempt < retries:
            time.sleep(1.5 * (attempt + 1))
    raise last

class CoinGecko:
    def __init__(self, key, plan):
        self.plan = plan
        if plan == "demo":
            self.base, self.headers = "https://api.coingecko.com/api/v3", {"x-cg-demo-api-key": key}
        else:  # analyst / paid: force Pro host, never demo fallback
            self.base, self.headers = "https://pro-api.coingecko.com/api/v3", {"x-cg-pro-api-key": key}
    def get(self, path, timeout=10, retries=2):
        return http_json(self.base + path, self.headers, timeout=timeout, retries=retries)

def band_of(liq):
    if liq is None: return "unknown"
    return "<$1k" if liq < 1e3 else "$1k–10k" if liq < 1e4 else "$10k–100k" if liq < 1e5 else ">$100k"

def parse_pool(p, stratum):
    a = p.get("attributes", {})
    rel = p.get("relationships", {})
    base = (rel.get("base_token") or {}).get("data", {}).get("id", "")
    addr = base.split("_", 1)[-1] if "_" in base else base
    reserve = float(a["reserve_in_usd"]) if a.get("reserve_in_usd") else None
    vol = (a.get("volume_usd") or {}).get("h24")
    dex = (rel.get("dex") or {}).get("data", {}).get("id", "unknown")
    return {
        "address": addr, "symbol": (a.get("name") or "?").split("/")[0].strip(),
        "name": a.get("name"), "launchpad": dex, "dex": dex,
        "created_at": a.get("pool_created_at"),
        "initial_liquidity_usd": reserve,  # current reserve proxy; see README limits
        "liquidity_band": band_of(reserve),
        "reserve_usd_now": reserve,
        "volume24h_usd_now": float(vol) if vol else None,
        "price_usd": float(a["base_token_price_usd"]) if a.get("base_token_price_usd") else None,
        "sample_stratum": stratum,
        "mint_authority_active": None, "freeze_authority_active": None,
        "top10_holder_share": None, "gt_score": None, "death_day": None,
        "death_day_strict": None, "cause_of_death": None,
        "deployer_prior_launches": None, "serial_deployer": None,
        "mint_tx_count_capped": None, "lp_burned": None,
    }

def fetch_pools(cg, page_scale=1.0):
    jobs = [(sort, page) for sort, pages in STRATA
            for page in range(1, max(1, round(pages * page_scale)) + 1)]
    pools, failed = [], 0
    def one(job):
        sort, page = job
        data = cg.get(f"/onchain/pools/megafilter?networks=solana&sort={sort}&page={page}").get("data", [])
        return [parse_pool(p, sort) for p in data]
    with ThreadPoolExecutor(max_workers=6) as ex:
        for fut in as_completed({ex.submit(one, j): j for j in jobs}):
            try:
                pools += fut.result()
            except Exception as e:
                failed += 1
                log(f"megafilter page skipped: {e}")
    log(f"megafilter: {len(pools)} pools from {len(jobs)-failed}/{len(jobs)} pages")
    if not pools:
        raise SystemExit("megafilter returned nothing; check key/plan (no demo fallback by design)")
    # de-dupe by token address, keep deepest pool
    best = {}
    for t in pools:
        if t["address"] and (t["address"] not in best or
           (t["reserve_usd_now"] or 0) > (best[t["address"]]["reserve_usd_now"] or 0)):
            best[t["address"]] = t
    return list(best.values())

def stratified_sample(tokens, limit):
    """Select up to `limit` tokens evenly across sample_stratum so enrichment
    never clusters on the first stratum alone."""
    if limit >= len(tokens):
        return list(tokens)
    buckets = {}
    for t in tokens:
        buckets.setdefault(t.get("sample_stratum") or "unknown", []).append(t)
    out, keys = [], list(buckets.keys())
    idx = 0
    while len(out) < limit and any(buckets.values()):
        k = keys[idx % len(keys)]
        if buckets[k]:
            out.append(buckets[k].pop(0))
        idx += 1
    return out

def enrich(cg, tokens, limit, kind):
    """Concurrent token-info / top-holders enrichment, skip-on-fail."""
    if kind == "holders" and cg.plan == "demo":
        return 0
    todo = stratified_sample(tokens, limit)
    if time.time() - START > DEADLINE:
        log(f"{kind}: skipped (deadline)"); return 0
    def one(t):
        if kind == "info":
            d = cg.get(f"/onchain/networks/solana/tokens/{t['address']}/info",
                       timeout=8, retries=1).get("data", {}).get("attributes", {})
            t["gt_score"] = d.get("gt_score")
            if d.get("symbol"): t["symbol"] = d["symbol"]
            if d.get("name"): t["name"] = d["name"]
            # CoinGecko-reported authorities; RPC below remains the verifier
            # and overwrites these where it succeeds.
            if d.get("mint_authority") is not None:
                t["mint_authority_active"] = bool(d["mint_authority"])
            if d.get("freeze_authority") is not None:
                t["freeze_authority_active"] = bool(d["freeze_authority"])
        else:
            d = cg.get(f"/onchain/networks/solana/tokens/{t['address']}/top_holders",
                       timeout=8, retries=1).get("data", {})
            holders = (d.get("attributes") or {}).get("holders") or []
            shares = [float(h.get("percentage") or 0) for h in holders]
            if shares:
                t["top10_holder_share"] = round(sum(sorted(shares, reverse=True)[:10]) / 100.0, 4)
        return True
    ok = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        for fut in as_completed([ex.submit(one, t) for t in todo]):
            try:
                ok += bool(fut.result())
            except Exception:
                pass  # skip-on-fail: field stays null, never guessed
    log(f"{kind}: {ok}/{len(todo)} enriched")
    return ok

def rpc_mint_authorities(addresses):
    """Verify mint/freeze authority directly on Solana via public RPC.
    Mint layout: COption<Pubkey> mint_authority (36B), u64 supply, u8
    decimals, bool is_initialized, COption<Pubkey> freeze_authority (36B).
    COption tag u32 LE: 0 = None (revoked), 1 = Some (active).
    Batch failures are skipped, never fatal."""
    out = {}
    # sequential 100-batches: concurrent calls make public RPC truncate
    # responses (IncompleteRead); one at a time is fast and reliable
    batches = [addresses[i:i + 100] for i in range(0, len(addresses), 100)]
    def one(batch):
        resp = http_json(RPC, payload={"jsonrpc": "2.0", "id": 1,
            "method": "getMultipleAccounts",
            "params": [batch, {"encoding": "base64"}]}, timeout=10, retries=2)
        got = {}
        for addr, acc in zip(batch, resp.get("result", {}).get("value", [])):
            if not acc: continue
            raw = base64.b64decode(acc["data"][0])
            if len(raw) >= 82:
                got[addr] = (int.from_bytes(raw[0:4], "little") == 1,
                             int.from_bytes(raw[46:50], "little") == 1)
        return got
    with ThreadPoolExecutor(max_workers=1) as ex:
        for fut in as_completed([ex.submit(one, b) for b in batches]):
            try:
                out.update(fut.result())
            except Exception as e:
                log(f"rpc batch skipped: {e}")
    log(f"rpc mint/freeze verified: {len(out)}/{len(addresses)}")
    return out

def enrich_mint_activity(addresses, cap=1000):
    """Serial-deployer proxy (partial): mint-account signature count,
    capped. True deployer identity / LP-burn need archive RPC + per-DEX
    layouts — TODO; those fields stay null rather than fabricated."""
    out = {}
    if time.time() - START > DEADLINE:
        log("activity: skipped (deadline)"); return out
    def one(addr):
        resp = http_json(RPC, payload={"jsonrpc": "2.0", "id": 1,
            "method": "getSignaturesForAddress",
            "params": [addr, {"limit": cap}]}, timeout=8, retries=1)
        return addr, len(resp.get("result") or [])
    with ThreadPoolExecutor(max_workers=2) as ex:
        for fut in as_completed([ex.submit(one, a) for a in addresses]):
            try:
                addr, n = fut.result(); out[addr] = n
            except Exception:
                pass
    log(f"mint activity: {len(out)}/{len(addresses)}")
    return out

def main():
    global DEADLINE
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", choices=["analyst", "demo"], default="analyst",
                    help="analyst (default) forces the Pro host")
    ap.add_argument("--page-scale", type=float, default=1.0,
                    help="scale megafilter pages per stratum")
    ap.add_argument("--info-limit", type=int, default=400)
    ap.add_argument("--holders-sample", type=int, default=250)
    ap.add_argument("--activity-sample", type=int, default=40)
    ap.add_argument("--deadline-seconds", type=int, default=600)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "data" / "snapshot-live.json"))
    args = ap.parse_args()
    DEADLINE = args.deadline_seconds
    key = os.environ.get("COINGECKO_API_KEY")
    if not key:
        sys.exit("COINGECKO_API_KEY not set. Copy .env.example to .env, fill it, "
                 "then: set -a; . ./.env; set +a  (key is never committed).")
    cg = CoinGecko(key, args.plan)
    log(f"plan={args.plan} host={cg.base}")
    tokens = fetch_pools(cg, args.page_scale)
    log(f"unique tokens: {len(tokens)}")
    enrich(cg, tokens, args.info_limit, "info")
    enrich(cg, tokens, args.holders_sample, "holders")
    auth = rpc_mint_authorities([t["address"] for t in tokens])
    activity = enrich_mint_activity([t["address"] for t in tokens[:args.activity_sample]])
    now = datetime.now(timezone.utc)
    for t in tokens:
        if t["address"] in auth:  # RPC is authoritative over CoinGecko info
            t["mint_authority_active"], t["freeze_authority_active"] = auth[t["address"]]
        if t["address"] in activity:
            t["mint_tx_count_capped"] = activity[t["address"]]
        alive_now = ((t["reserve_usd_now"] or 0) >= ALIVE["min_reserve_usd"] and
                     (t["volume24h_usd_now"] or 0) >= ALIVE["min_volume24h_usd"])
        alive_strict_now = ((t["reserve_usd_now"] or 0) >= ALIVE_STRICT["min_reserve_usd"] and
                            (t["volume24h_usd_now"] or 0) >= ALIVE_STRICT["min_volume24h_usd"])
        age = None
        if t["created_at"]:
            age = (now - datetime.fromisoformat(t["created_at"].replace("Z", "+00:00"))).total_seconds() / 86400
        for horizon in (1, 7, 30):
            t[f"alive_{horizon}d"] = alive_now if (age is not None and age >= horizon) else None
            t[f"alive_strict_{horizon}d"] = alive_strict_now if (age is not None and age >= horizon) else None
    snap = {"meta": {"generated_at": now.isoformat(), "source": "coingecko-live",
                     "label": f"Live snapshot via CoinGecko API ({args.plan} plan, Pro host) + Solana RPC verification",
                     "cohort_window": (f"stratified megafilter cross-section observed {now.date()} "
                                       "(newest / quietest / most-active Solana pools; not a random "
                                       "launch cohort — see README cohort limits)"),
                     "alive_definition": ALIVE, "alive_definition_strict": ALIVE_STRICT,
                     "n_tokens": len(tokens),
                     "attribution": "Market data by CoinGecko; mint/freeze authority verified via Solana RPC."},
            "tokens": tokens}
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snap, indent=1))
    log(f"wrote {out} n={len(tokens)} rpc_verified={len(auth)}")

if __name__ == "__main__":
    main()
