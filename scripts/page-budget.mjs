#!/usr/bin/env node
/* Page budget: the home page must arrive in 1 MB or less and be interactive within 5 s on
   a Slow 4G mobile connection. This is a check, not advice: it exits non-zero and prints the
   number that broke, by how much, and what is carrying the weight.

   Budget, per page (index.html is the one the budget is about; screener.html is held to the
   same numbers because it is the other half of the same site):
     transferred bytes  <= 1,048,576
     time to interactive <= 5,000 ms

   Method: the repo is served locally with gzip, the way GitHub Pages serves it, and measured
   in Chrome at 390x844 with Lighthouse's Slow 4G profile (1.6 Mbps down, 750 kbps up, 150 ms
   RTT), CPU throttled 4x, cache disabled. Time to interactive is the first moment after first
   contentful paint when the main thread has had no task over 50 ms for five seconds.

   usage: node scripts/page-budget.mjs [--root .] [--json]
   Requires puppeteer-core and a Chrome binary (CHROME_PATH, or the usual locations). */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
let puppeteer;
try { puppeteer = require('puppeteer-core'); }
catch { console.error('page-budget: puppeteer-core is not installed (npm i puppeteer-core)'); process.exit(2); }

const args = process.argv.slice(2);
const ROOT = args.includes('--root') ? args[args.indexOf('--root') + 1] : '.';
const AS_JSON = args.includes('--json');

const BUDGET = { bytes: 1048576, tti: 5000 };
const PAGES = ['index.html', 'screener.html'];
const TYPES = { '.html': 'text/html', '.json': 'application/json', '.js': 'text/javascript',
                '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon' };

/* ---- serve the repo the way Pages does: gzip for text, ten-minute cache ---- */
const server = http.createServer((req, res) => {
  const rel = decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '') || 'index.html';
  const rootAbs = path.resolve(ROOT);
  const file = path.resolve(rootAbs, rel);
  if (!file.startsWith(rootAbs) || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
    res.writeHead(404); res.end('not found'); return;
  }
  const type = TYPES[path.extname(file)] || 'application/octet-stream';
  let body = fs.readFileSync(file);
  const gz = /gzip/.test(req.headers['accept-encoding'] || '') && /^(text|application\/(json|javascript)|image\/svg)/.test(type) && body.length > 1024;
  if (gz) body = zlib.gzipSync(body);
  res.writeHead(200, { 'Content-Type': type, 'Content-Length': body.length, 'Cache-Control': 'max-age=600', ...(gz ? { 'Content-Encoding': 'gzip' } : {}) });
  res.end(body);
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}/`;

function chromePath() {
  const cands = [process.env.CHROME_PATH, '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable',
                 '/usr/bin/chromium', '/usr/bin/chromium-browser', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'];
  for (const c of cands) if (c && fs.existsSync(c)) return c;
  return null;
}

async function measure(page) {
  const browser = await puppeteer.launch({
    executablePath: chromePath() || undefined,
    headless: 'new',
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
  });
  try {
    const tab = await browser.newPage();
    await tab.setRequestInterception(true);
    tab.on('request', (r) => {
      const u = r.url();
      // GitHub Pages has no api/scan proxy and TradingView blocks a cross-origin call, so in
      // production both fail. Blocked here too, or the sandbox measures a page the visitor
      // never gets.
      if (u.includes('scanner.tradingview.com') || u.includes('s3-symbol-logo.tradingview.com')) return r.abort();
      return r.continue();
    });
    await tab.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    const cdp = await tab.createCDPSession();
    await cdp.send('Network.enable');
    await cdp.send('Network.setCacheDisabled', { cacheDisabled: true });
    await cdp.send('Network.emulateNetworkConditions', {
      offline: false, latency: 150,
      downloadThroughput: (1.6 * 1024 * 1024) / 8, uploadThroughput: (750 * 1024) / 8,
    });
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });

    let bytes = 0, count = 0;
    const files = [];
    cdp.on('Network.loadingFinished', (e) => { count++; bytes += e.encodedDataLength || 0; });
    cdp.on('Network.responseReceived', (e) => {
      files.push({ url: e.response.url.split('/').pop().split('?')[0], status: e.response.status });
    });
    await tab.evaluateOnNewDocument(() => {
      window.__lt = [];
      new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__lt.push({ s: e.startTime, d: e.duration }); })
        .observe({ entryTypes: ['longtask'] });
    });

    const t0 = Date.now();
    await tab.goto(base + page, { waitUntil: 'domcontentloaded', timeout: 120000 });
    let last = -1, quiet = Date.now();
    while (Date.now() - t0 < 90000) {
      if (count !== last) { last = count; quiet = Date.now(); }
      if (Date.now() - quiet > 2500) break;
      await new Promise((r) => setTimeout(r, 200));
    }
    await new Promise((r) => setTimeout(r, 2500));

    const m = await tab.evaluate(() => {
      const paints = {};
      for (const p of performance.getEntriesByType('paint')) paints[p.name] = p.startTime;
      const lt = (window.__lt || []).slice().sort((a, b) => a.s - b.s);
      const fcp = paints['first-contentful-paint'] || null;
      let tti = null;
      if (fcp != null) {
        const end = Math.max(performance.now(), fcp);
        for (let t = Math.round(fcp); t <= Math.round(end); t += 50) {
          let busy = false;
          for (const x of lt) { if (x.s <= t + 5000 && x.s + x.d > t) { busy = true; break; } }
          if (!busy) { tti = t; break; }
        }
        if (tti === null) tti = Math.round(end);
      }
      const res = performance.getEntriesByType('resource')
        .map((r) => ({ name: r.name.split('/').pop().split('?')[0], size: r.transferSize || 0 }))
        .sort((a, b) => b.size - a.size);
      return { fcp, tti, dom: document.getElementsByTagName('*').length, longTasks: lt.length, top: res.slice(0, 6) };
    });

    return { page, requests: count, bytes, fcpMs: m.fcp && Math.round(m.fcp), ttiMs: m.tti,
             domNodes: m.dom, longTasks: m.longTasks, top: m.top, files };
  } finally {
    await browser.close();
  }
}

/* One measurement is not a verdict: the same commit has measured 4.5 s and 6.8 s on a loaded
   machine. Each page is measured three times and the median decides; the individual runs are
   printed beside it so a wide spread is visible instead of hidden behind one number. */
const RUNS = 3;
const median = (xs) => { const a = xs.slice().sort((x, y) => x - y); return a[Math.floor(a.length / 2)]; };

const results = [];
let failed = false;
for (const p of PAGES) {
  if (!fs.existsSync(path.join(ROOT, p))) continue;
  const runs = [];
  for (let i = 0; i < RUNS; i++) runs.push(await measure(p));
  const bytesMed = median(runs.map((r) => r.bytes));
  const ttiMed = median(runs.map((r) => r.ttiMs || 0));
  const r = { ...runs[0], bytes: bytesMed, ttiMs: ttiMed,
              runs: runs.map((x) => ({ bytes: x.bytes, ttiMs: x.ttiMs, fcpMs: x.fcpMs, requests: x.requests })) };
  const over = [];
  if (bytesMed > BUDGET.bytes) over.push(`transferred ${(bytesMed / 1048576).toFixed(2)} MB (median of ${RUNS}) > 1.00 MB by ${((bytesMed - BUDGET.bytes) / 1024).toFixed(0)} KB`);
  if (ttiMed > BUDGET.tti) over.push(`time to interactive ${ttiMed} ms (median of ${RUNS}) > 5000 ms by ${ttiMed - BUDGET.tti} ms`);
  r.over = over;
  if (over.length) failed = true;
  results.push(r);
}
server.close();

if (AS_JSON) {
  console.log(JSON.stringify({ budget: BUDGET, results }, null, 1));
} else {
  for (const r of results) {
    const ttis = r.runs.map((x) => x.ttiMs).join(' / ');
    const spread = Math.max(...r.runs.map((x) => x.ttiMs)) - Math.min(...r.runs.map((x) => x.ttiMs));
    console.log(`${r.page}: ${(r.bytes / 1048576).toFixed(2)} MB, ${r.requests} requests, FCP ${r.fcpMs} ms, TTI ${r.ttiMs} ms (median of ${RUNS}: ${ttis} ms, spread ${spread} ms), ${r.domNodes} nodes`);
    if (r.over.length) {
      console.error(`  OVER BUDGET on ${r.page}: ${r.over.join('; ')}`);
      console.error('  heaviest: ' + r.top.map((t) => `${t.name} ${(t.size / 1024).toFixed(0)} KB`).join(', '));
    }
  }
}
if (failed) {
  console.error('page-budget: FAILED. The home page carries more than the budget allows; see the numbers above.');
  process.exit(1);
}
console.log('page-budget: within budget');
