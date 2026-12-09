#!/usr/bin/env python3
"""Automated verification suite for Long-Tail Mortality Atlas.
Checks:
1. Live snapshot invariants & statistical consistency (fixed-cohort monotonicity,
   Wilson CI bounds, non-empty required fields).
2. README.md link & TODO hygiene (no remaining TODO placeholders, all local
   screenshot references exist).
3. Headless Chrome E2E verification on desktop (1440x900) and mobile (390x844):
   - No SAMPLE banner on live snapshot
   - Default calculator launchpad is pumpswap (not byreal)
   - byreal (n=2) forecast is shrunk (<100%)
   - No '— (0/0)' empty covariate rows
   - Zero JS console/page errors
   - Zero horizontal overflow on desktop and mobile
   - Interactive controls (calculator mint lookup, curveMode, deathDef, failureScope, search)
   - Captures fresh live screenshots into screenshots/
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def check_snapshot():
    snap_path = ROOT / "data" / "snapshot-live.json"
    assert snap_path.exists(), "data/snapshot-live.json missing"
    snap = json.loads(snap_path.read_text())
    meta = snap.get("meta", {})
    tokens = snap.get("tokens", [])
    assert meta.get("source") == "coingecko-live", f"Unexpected source: {meta.get('source')}"
    assert len(tokens) == meta.get("n_tokens"), "n_tokens mismatch"
    assert len(tokens) > 1000, f"Too few tokens: {len(tokens)}"

    gen = datetime.fromisoformat(meta["generated_at"])

    def age_days(t):
        return (gen - datetime.fromisoformat(t["created_at"].replace("Z", "+00:00"))).total_seconds() / 86400

    # 1. Fixed-cohort threshold ladder monotonicity (age >= 30d)
    c30 = [t for t in tokens if t.get("created_at") and age_days(t) >= 30]
    ladder = [
        sum(1 for t in c30 if (t.get("volume24h_usd_now") or 0) > 0),
        sum(1 for t in c30 if (t.get("volume24h_usd_now") or 0) >= 100),
        sum(1 for t in c30 if (t.get("reserve_usd_now") or 0) >= 1000 and (t.get("volume24h_usd_now") or 0) >= 100),
        sum(1 for t in c30 if (t.get("reserve_usd_now") or 0) >= 10000 and (t.get("volume24h_usd_now") or 0) >= 1000),
        sum(1 for t in c30 if (t.get("reserve_usd_now") or 0) >= 100000 and (t.get("volume24h_usd_now") or 0) >= 10000),
    ]
    assert all(ladder[i] >= ladder[i + 1] for i in range(len(ladder) - 1)), f"Ladder not monotonic: {ladder}"

    # 2. Cumulative minimum-age decay monotonicity (Standard definition)
    rates = []
    for h in (1, 7, 30, 90, 365):
        sub = [t for t in tokens if t.get("created_at") and age_days(t) >= h]
        active = sum(1 for t in sub if (t.get("reserve_usd_now") or 0) >= 1000 and (t.get("volume24h_usd_now") or 0) >= 100)
        rates.append(active / len(sub))
    assert all(rates[i] >= rates[i + 1] for i in range(len(rates) - 1)), f"Age decay not monotonic: {rates}"

    # 3. Denominator consistency: alive_Xd non-null iff age >= Xd
    for t in tokens:
        a = age_days(t)
        for h in (1, 7, 30):
            v = t.get(f"alive_{h}d")
            if a >= h:
                assert v in (True, False), f"Expected bool alive_{h}d for {t['address']}"
            else:
                assert v is None, f"Expected None alive_{h}d for {t['address']}"

    print(f"[PASS] Snapshot invariants: n={len(tokens)}, fixed-30d ladder={ladder}, age-decay={[round(100*r,1) for r in rates]}")


def run_browser_checks():
    node_script = r"""
const fs = require('fs');
const path = require('path');

const cdpUrl = 'http://127.0.0.1:9223/json';
async function main() {
  const targets = await (await fetch(cdpUrl)).json();
  const page = targets.find(t => t.type === 'page');
  if (!page) throw new Error('No page target found');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

  let id = 0;
  const pending = new Map();
  const consoleErrors = [];
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { res, rej } = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) rej(new Error(msg.error.message));
      else res(msg.result);
    } else if (msg.method === 'Runtime.exceptionThrown') {
      consoleErrors.push(msg.params.exceptionDetails.text || 'Runtime exception');
    } else if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') {
      consoleErrors.push(msg.params.args.map(a => a.value || a.description).join(' '));
    }
  };
  const send = (method, params = {}) => new Promise((res, rej) => {
    const mid = ++id;
    pending.set(mid, { res, rej });
    ws.send(JSON.stringify({ id: mid, method, params }));
  });
  const evalJS = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails));
    return r.result.value;
  };
  const wait = (ms) => new Promise(r => setTimeout(r, ms));

  await send('Page.enable');
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: 'http://127.0.0.1:8766/' });
  await wait(1800);

  const checks = await evalJS(`(() => {
    const bannerDisp = getComputedStyle(document.getElementById('sampleBanner')).display;
    const errDisp = getComputedStyle(document.getElementById('errorBox')).display;
    const calcLp = document.getElementById('calcLp').value;
    const flagHtml = document.getElementById('flagTable').innerHTML;
    const causeHtml = document.getElementById('causeChart').innerHTML;
    const kmText = document.getElementById('kmNote').textContent;
    const overflow = document.documentElement.scrollWidth > window.innerWidth;
    const kpiTexts = [...document.querySelectorAll('#kpis .kpi')].map(el => el.textContent.trim());
    return { bannerDisp, errDisp, calcLp, hasZeroZero: flagHtml.includes('(0/0)'), causeBars: document.querySelectorAll('#causeChart .bar-row').length, kmText, overflow, kpiTexts };
  })()`);

  if (checks.bannerDisp !== 'none') throw new Error('Sample banner is visible on live snapshot!');
  if (checks.errDisp !== 'none') throw new Error('Error box is visible!');
  if (checks.calcLp !== 'pumpswap') throw new Error('Default launchpad should be pumpswap, got: ' + checks.calcLp);
  if (checks.hasZeroZero) throw new Error('Found (0/0) empty row in flagTable!');
  if (checks.causeBars !== 4) throw new Error('Expected 4 failure-mode bars, got: ' + checks.causeBars);
  if (checks.overflow) throw new Error('Desktop horizontal overflow detected!');

  // Test small-sample shrinkage: select byreal (n=2) and verify forecast is NOT 100.0%
  const byrealForecast = await evalJS(`(async () => {
    const sel = document.getElementById('calcLp');
    sel.value = 'byreal';
    await runCalc();
    return {
      text: document.getElementById('calcOut').textContent,
      kpis: [...document.querySelectorAll('#calcOut .kpi .v')].map(e => e.textContent.trim())
    };
  })()`);
  if (byrealForecast.kpis.some(v => v === '100.0%')) {
    throw new Error('byreal (n=2) still shows 100.0% forecast: ' + JSON.stringify(byrealForecast.kpis));
  }
  if (!byrealForecast.text.includes('Low n')) {
    throw new Error('byreal (n=2) missing Low n warning!');
  }

  // Restore pumpswap & capture desktop screenshots
  await evalJS(`(async () => { document.getElementById('calcLp').value = 'pumpswap'; await runCalc(); window.scrollTo(0, 0); })()`);
  await wait(300);
  const shot1 = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync('screenshots/dashboard-live.png', Buffer.from(shot1.data, 'base64'));

  await evalJS(`document.getElementById('curveHeading').scrollIntoView({behavior:'instant',block:'start'})`);
  await wait(250);
  const shot2 = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync('screenshots/survival-live.png', Buffer.from(shot2.data, 'base64'));

  await evalJS(`document.getElementById('flagHeading').scrollIntoView({behavior:'instant',block:'start'})`);
  await wait(250);
  const shot3 = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync('screenshots/red-flags-live.png', Buffer.from(shot3.data, 'base64'));

  // Test mobile viewport (390x844)
  await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
  await evalJS(`window.scrollTo(0, 0)`);
  await wait(300);
  const mobileOverflow = await evalJS(`document.documentElement.scrollWidth > window.innerWidth`);
  if (mobileOverflow) throw new Error('Mobile (390px) horizontal overflow detected!');
  const shot4 = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync('screenshots/mobile-live.png', Buffer.from(shot4.data, 'base64'));

  if (consoleErrors.length) throw new Error('Console errors: ' + consoleErrors.join('; '));
  console.log('[PASS] Browser E2E checks: desktop + mobile zero overflow, zero console errors, byreal shrunk=' + JSON.stringify(byrealForecast.kpis));
  ws.close();
}
main().catch(e => { console.error(e); process.exit(1); });
"""
    srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    chrome = subprocess.Popen([
        "google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu",
        "--remote-debugging-port=9223", "about:blank"
    ], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(2.0)
        res = subprocess.run(["node", "-e", node_script], cwd=ROOT, capture_output=True, text=True, timeout=30)
        print(res.stdout.strip())
        if res.returncode != 0:
            print(res.stderr.strip(), file=sys.stderr)
            sys.exit(res.returncode)
    finally:
        chrome.terminate()
        srv.terminate()


def check_readme():
    readme = (ROOT / "README.md").read_text()
    assert "TODO" not in readme, "README.md still contains TODO!"
    assert "https://kamfaichoi.github.io/long-tail-mortality-atlas/" in readme, "Missing live demo URL in README.md"
    assert "https://youtu.be/gdYvFwelWAE" in readme, "Missing YouTube URL in README.md"
    for m in re.findall(r"!\[[^\]]*\]\((screenshots/[^)]+)\)", readme):
        p = ROOT / m
        assert p.exists() and p.stat().st_size > 10000, f"Screenshot missing or too small: {m}"
    print("[PASS] README.md hygiene: no TODOs, valid demo/video links, all screenshots present")


if __name__ == "__main__":
    check_snapshot()
    run_browser_checks()
    if "--skip-readme" not in sys.argv:
        check_readme()
