#!/usr/bin/env python3
"""Automated verification suite for Long-Tail Mortality Atlas.
Checks:
1. Live snapshot invariants & statistical consistency.
2. .env.example & .gitignore hygiene (matches fetch_snapshot.py, zero secrets).
3. README.md exact H2 heading order, links, embed/mint/stale docs, and screenshots.
4. Longitudinal plan & scripts/archive_snapshot.py (--help, --dry-run, temp-dir archive/overwrite/--force/manifest).
5. index.html canonical / OG / Twitter meta tags & existing og:image target.
6. Headless Chrome E2E verification on desktop (1440x900) and mobile (390x844):
   - Freshness/Updated/stale badge, Daily Mortality Brief + Copy for X (<=280 chars)
   - 100-dot Icon Array (7d 27/100 & 30d 25/100 toggle, accessible role/aria-label)
   - Scannable Launchpad Survival Bars near top (with n, Wilson CI, Low n)
   - ?embed=1 compact mode, ?mint=<valid> & ?mint=INVALID_MINT deep links
   - Small-sample shrinkage (byreal), zero console errors, zero horizontal overflow
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXPECTED_H2_ORDER = [
    "Live Demo",
    "Headline Findings",
    "Daily Mortality Brief",
    "Embed & Share",
    "Setup",
    "Environment Variables",
    "How CoinGecko API & Solana RPC Are Used",
    "Methodology & Limitations",
    "Longitudinal Snapshot Plan",
    "Verification",
    "Repo Layout",
]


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


def check_env_and_gitignore():
    env_ex = ROOT / ".env.example"
    assert env_ex.exists(), ".env.example missing"
    env_text = env_ex.read_text(encoding="utf-8")
    assert "COINGECKO_API_KEY=" in env_text, ".env.example missing COINGECKO_API_KEY="
    assert "SOLANA_RPC_URL=https://api.mainnet-beta.solana.com" in env_text, ".env.example missing default SOLANA_RPC_URL"
    for line in env_text.splitlines():
        if line.startswith("COINGECKO_API_KEY="):
            val = line.split("=", 1)[1].strip()
            assert val == "", f"COINGECKO_API_KEY in .env.example must be empty, got {val!r}"
    assert not re.search(r"CG-[A-Za-z0-9]{10,}", env_text), "Possible real CoinGecko key found in .env.example!"

    fetch_src = (ROOT / "scripts" / "fetch_snapshot.py").read_text(encoding="utf-8")
    for var in ("COINGECKO_API_KEY", "SOLANA_RPC_URL"):
        assert var in fetch_src, f"{var} missing from fetch_snapshot.py"

    gi = ROOT / ".gitignore"
    assert gi.exists(), ".gitignore missing"
    gi_lines = [l.strip() for l in gi.read_text(encoding="utf-8").splitlines()]
    assert ".env" in gi_lines, ".gitignore must ignore .env"
    print("[PASS] .env.example & .gitignore hygiene: vars match fetch_snapshot.py, zero secrets")


def check_head_meta():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    for needle in [
        '<link rel="canonical" href="https://kamfaichoi.github.io/long-tail-mortality-atlas/">',
        'property="og:title"',
        'property="og:description"',
        'property="og:url"',
        'property="og:image" content="https://kamfaichoi.github.io/long-tail-mortality-atlas/screenshots/dashboard-live.png"',
        'name="twitter:card"',
        'name="twitter:image" content="https://kamfaichoi.github.io/long-tail-mortality-atlas/screenshots/dashboard-live.png"',
    ]:
        assert needle in html, f"index.html missing meta tag: {needle}"
    assert (ROOT / "screenshots" / "dashboard-live.png").exists(), "og:image target screenshots/dashboard-live.png missing"
    print("[PASS] Head metadata: canonical, OG, Twitter tags & existing og:image verified")


def check_archive_and_plan():
    plan = ROOT / "docs" / "longitudinal-snapshot-plan.md"
    assert plan.exists(), "docs/longitudinal-snapshot-plan.md missing"
    plan_txt = plan.read_text(encoding="utf-8")
    for kw in ("2026-12-10", "2026-12-15", "death_day", "workflow_dispatch", "Kaplan"):
        assert kw in plan_txt, f"Plan doc missing keyword: {kw}"

    arch_script = ROOT / "scripts" / "archive_snapshot.py"
    assert arch_script.exists(), "scripts/archive_snapshot.py missing"

    r_help = subprocess.run([sys.executable, str(arch_script), "--help"], capture_output=True, text=True, check=True)
    assert "--dry-run" in r_help.stdout and "--force" in r_help.stdout

    r_dry = subprocess.run([sys.executable, str(arch_script), "--dry-run"], capture_output=True, text=True, check=True)
    assert "[DRY-RUN]" in r_dry.stdout

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp) / "archive"
        subprocess.run(
            [sys.executable, str(arch_script), "--snapshot", str(ROOT / "data" / "snapshot-live.json"), "--archive-dir", str(tmp_dir)],
            capture_output=True, text=True, check=True,
        )
        archived = tmp_dir / "2026-12-09.json"
        manifest_path = tmp_dir / "index.json"
        assert archived.exists(), "Archived file not created in temp dir"
        assert manifest_path.exists(), "Manifest index.json not created in temp dir"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        snaps = manifest.get("snapshots", [])
        assert len(snaps) == 1 and snaps[0]["date"] == "2026-12-09" and snaps[0]["n"] == 1247 and len(snaps[0]["sha256"]) == 64

        r_dup = subprocess.run(
            [sys.executable, str(arch_script), "--snapshot", str(ROOT / "data" / "snapshot-live.json"), "--archive-dir", str(tmp_dir)],
            capture_output=True, text=True,
        )
        assert r_dup.returncode != 0, "Expected overwrite refusal without --force"

        subprocess.run(
            [sys.executable, str(arch_script), "--snapshot", str(ROOT / "data" / "snapshot-live.json"), "--archive-dir", str(tmp_dir), "--force"],
            capture_output=True, text=True, check=True,
        )

    print("[PASS] Longitudinal plan & archive_snapshot.py: --help, --dry-run, overwrite refusal, --force, manifest sha256")


def check_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "TODO" not in readme, "README.md still contains TODO!"
    h2s = re.findall(r"^## (.+)$", readme, flags=re.MULTILINE)
    assert h2s == EXPECTED_H2_ORDER, f"README H2 order mismatch:\n  got:      {h2s}\n  expected: {EXPECTED_H2_ORDER}"
    assert "https://kamfaichoi.github.io/long-tail-mortality-atlas/" in readme, "Missing live demo URL in README.md"
    assert "https://youtu.be/gdYvFwelWAE" in readme, "Missing YouTube URL in README.md"
    assert "?embed=1" in readme and "<iframe" in readme, "Missing embed iframe snippet in README.md"
    assert "?mint=" in readme, "Missing mint deep-link example in README.md"
    assert "48h" in readme and "Stale" in readme, "Missing stale rules in README.md"
    assert "verify_atlas.py" in readme and "archive_snapshot.py" in readme, "Missing verification commands in README.md"
    for m in re.findall(r"!\[[^\]]*\]\((screenshots/[^)]+)\)", readme):
        p = ROOT / m
        assert p.exists() and p.stat().st_size > 10000, f"Screenshot missing or too small: {m}"
    print("[PASS] README.md exact H2 sequence (11 headings), links, embed/mint/stale docs & screenshots")


def run_browser_checks():
    node_script = r"""
const fs = require('fs');

const cdpUrl = 'http://127.0.0.1:9223/json';
async function waitForCdp() {
  for (let i = 0; i < 30; i++) {
    try {
      const res = await fetch(cdpUrl);
      if (res.ok) {
        const targets = await res.json();
        const page = targets.find(t => t.type === 'page');
        if (page) return page;
      }
    } catch (_) {}
    await new Promise(r => setTimeout(r, 300));
  }
  throw new Error('CDP endpoint did not become ready in time');
}

async function main() {
  const page = await waitForCdp();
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
    const overflow = document.documentElement.scrollWidth > window.innerWidth;
    const snapBadge = document.getElementById('snapDateBadge').textContent.trim();
    const freshBadge = document.getElementById('freshnessBadge').textContent.trim();
    const briefText = document.getElementById('briefBody').textContent.trim();
    const waffleDots = document.querySelectorAll('#waffleGrid .waffle-dot').length;
    const waffleActive = document.querySelectorAll('#waffleGrid .waffle-dot.active').length;
    const waffleAria = document.getElementById('waffleGrid').getAttribute('aria-label');
    const waffleRole = document.getElementById('waffleGrid').getAttribute('role');
    const lpBarItems = document.querySelectorAll('#lpBars .lp-bar-item').length;
    const lpBarText = document.getElementById('lpBars').textContent;
    return {
      bannerDisp, errDisp, calcLp,
      hasZeroZero: flagHtml.includes('(0/0)'),
      causeBars: document.querySelectorAll('#causeChart .bar-row').length,
      overflow, snapBadge, freshBadge, briefText, xText: LATEST_X_TEXT,
      waffleDots, waffleActive, waffleAria, waffleRole,
      lpBarItems, lpBarText
    };
  })()`);

  if (checks.bannerDisp !== 'none') throw new Error('Sample banner is visible on live snapshot!');
  if (checks.errDisp !== 'none') throw new Error('Error box is visible!');
  if (checks.calcLp !== 'pumpswap') throw new Error('Default launchpad should be pumpswap, got: ' + checks.calcLp);
  if (checks.hasZeroZero) throw new Error('Found (0/0) empty row in flagTable!');
  if (checks.causeBars !== 4) throw new Error('Expected 4 failure-mode bars, got: ' + checks.causeBars);
  if (checks.overflow) throw new Error('Desktop horizontal overflow detected!');
  if (!checks.snapBadge.includes('Updated') || !checks.snapBadge.includes('UTC')) {
    throw new Error('Snapshot badge missing Updated UTC: ' + checks.snapBadge);
  }
  if (!/Fresh|Aging|Stale/.test(checks.freshBadge)) {
    throw new Error('Freshness badge invalid: ' + checks.freshBadge);
  }
  if (!checks.briefText.includes('27.1%') || !checks.briefText.includes('159/587')) {
    throw new Error('Brief missing 27.1% (159/587)');
  }
  if (!checks.xText || checks.xText.length > 280 || !checks.xText.includes('https://kamfaichoi.github.io/long-tail-mortality-atlas/')) {
    throw new Error('Invalid Copy for X text: ' + checks.xText);
  }
  if (checks.waffleDots !== 100 || checks.waffleActive !== 27 || checks.waffleRole !== 'img' || !checks.waffleAria.includes('27 of 100')) {
    throw new Error('Waffle 7d check failed: ' + JSON.stringify({ dots: checks.waffleDots, active: checks.waffleActive, role: checks.waffleRole, aria: checks.waffleAria }));
  }
  if (checks.lpBarItems < 4 || !checks.lpBarText.includes('Low n')) {
    throw new Error('Launchpad survival bars missing items or Low n badge');
  }

  // Test Copy for X button feedback and 30d waffle toggle
  const afterToggle = await evalJS(`(async () => {
    document.getElementById('copyXBtn').click();
    await new Promise(r => setTimeout(r, 150));
    const status = document.getElementById('briefStatus').textContent.trim();
    document.getElementById('waffle30Btn').click();
    const active30 = document.querySelectorAll('#waffleGrid .waffle-dot.active').length;
    const sum30 = document.getElementById('waffleSummary').textContent;
    document.getElementById('waffle7Btn').click();
    return { status, active30, sum30 };
  })()`);
  if (!afterToggle.status) throw new Error('Copy for X produced no visible status feedback');
  if (afterToggle.active30 !== 25 || !afterToggle.sum30.includes('135/548')) {
    throw new Error('Waffle 30d toggle failed: ' + JSON.stringify(afterToggle));
  }

  // Test small-sample shrinkage: select byreal (n=2) and verify forecast is NOT 100.0%
  const byrealForecast = await evalJS(`(async () => {
    const sel = document.getElementById('calcLp');
    sel.value = 'byreal';
    await runCalc(false);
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
  await evalJS(`(async () => { document.getElementById('calcLp').value = 'pumpswap'; await runCalc(false); window.scrollTo(0, 0); })()`);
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

  // Test ?embed=1 compact mode
  await send('Emulation.setDeviceMetricsOverride', { width: 1200, height: 800, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: 'http://127.0.0.1:8766/?embed=1' });
  await wait(1200);
  const embedCheck = await evalJS(`(() => ({
    hasClass: document.body.classList.contains('embed-mode'),
    curveDisp: getComputedStyle(document.getElementById('curveSection')).display,
    briefDisp: getComputedStyle(document.getElementById('briefSection')).display,
    lpDisp: getComputedStyle(document.getElementById('launchpadBarsSection')).display
  }))()`);
  if (!embedCheck.hasClass || embedCheck.curveDisp !== 'none' || embedCheck.briefDisp === 'none' || embedCheck.lpDisp === 'none') {
    throw new Error('Embed mode check failed: ' + JSON.stringify(embedCheck));
  }

  // Test ?mint=<valid_in_cohort> and ?mint=INVALID_MINT
  const firstMint = await evalJS(`TOKENS[0].address`);
  await send('Page.navigate', { url: 'http://127.0.0.1:8766/?mint=' + firstMint });
  await wait(1200);
  const validMintCheck = await evalJS(`(() => ({
    val: document.getElementById('calcMint').value,
    out: document.getElementById('calcOut').textContent
  }))()`);
  if (validMintCheck.val !== firstMint || !validMintCheck.out.includes('Found in cohort')) {
    throw new Error('Valid ?mint= deep link failed: ' + JSON.stringify(validMintCheck));
  }

  await send('Page.navigate', { url: 'http://127.0.0.1:8766/?mint=INVALID_MINT' });
  await wait(1000);
  const badMintCheck = await evalJS(`document.getElementById('calcOut').textContent`);
  if (!badMintCheck.includes('Invalid Solana mint format')) {
    throw new Error('Invalid ?mint= check failed: ' + badMintCheck);
  }

  if (consoleErrors.length) throw new Error('Console errors: ' + consoleErrors.join('; '));
  console.log('[PASS] Browser E2E checks: brief (X len=' + checks.xText.length + '), waffle 27/100 & 25/100, embed=1, mint deep links, desktop+mobile zero overflow');
  ws.close();
}
main().catch(e => { console.error(e); process.exit(1); });
"""
    chrome_dir = tempfile.mkdtemp(prefix="atlas-chrome-")
    srv = subprocess.Popen(["python3", "-m", "http.server", "8766"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    chrome = subprocess.Popen([
        "google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
        f"--user-data-dir={chrome_dir}", "--remote-debugging-port=9223", "about:blank"
    ], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        res = subprocess.run(["node", "-e", node_script], cwd=ROOT, capture_output=True, text=True, timeout=45)
        print(res.stdout.strip())
        if res.returncode != 0:
            print(res.stderr.strip(), file=sys.stderr)
            sys.exit(res.returncode)
    finally:
        chrome.terminate()
        srv.terminate()
        shutil.rmtree(chrome_dir, ignore_errors=True)


if __name__ == "__main__":
    check_snapshot()
    check_env_and_gitignore()
    check_head_meta()
    check_archive_and_plan()
    if "--skip-readme" not in sys.argv:
        check_readme()
    run_browser_checks()
