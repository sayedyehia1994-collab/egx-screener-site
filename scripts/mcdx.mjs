/* Computes the two MCDX-family indicators from the 5-year daily bars.
   Both are ported from the Pine sources the user sent:
     - MCDX Plus revision 12 (Kent_RichProFit_93): profit / float / locked chips
       and the MCD support price.
     - LOKEN BULLISH MCDX v2.2 (LOKEN94): banker + hot-money series and the
       hbma state.
   Pine semantics followed exactly: rma = Wilder (alpha = 1/n, seeded with the
   first value), ema alpha = 2/(n+1) seeded with an SMA, wma weights n..1,
   vwma weighted by volume, sma plain. */
import fs from 'fs';
import path from 'path';

// Paths come from the command line so the daily chain can feed it the panel it just built:
//   node scripts/mcdx.mjs <seed-dir> <out.json>
const SEED = process.argv[2] || '/downloads/bars5y/egx-seed';
const OUT = process.argv[3] || '/downloads/egx-screener/bars/mcdx.json';

const clamp = (x, a, b) => Math.max(a, Math.min(b, x));

function sma(src, n) {
  const out = new Array(src.length).fill(null);
  let sum = 0;
  for (let i = 0; i < src.length; i++) {
    const v = src[i];
    if (v == null) { sum = null; continue; }
    if (sum == null) { // re-seed after a gap
      let s = 0, ok = true;
      for (let k = Math.max(0, i - n + 1); k <= i; k++) { if (src[k] == null) { ok = false; break; } s += src[k]; }
      if (ok && i >= n - 1) { sum = s; out[i] = s / n; }
      continue;
    }
    sum += v;
    if (i >= n) sum -= src[i - n];
    if (i >= n - 1) out[i] = sum / n;
  }
  return out;
}

function rma(src, n) { // Wilder
  const out = new Array(src.length).fill(null);
  const a = 1 / n;
  let prev = null;
  for (let i = 0; i < src.length; i++) {
    const v = src[i];
    if (v == null) continue;
    if (prev == null) {
      if (i >= n - 1) {
        let s = 0, ok = true;
        for (let k = i - n + 1; k <= i; k++) { if (src[k] == null) { ok = false; break; } s += src[k]; }
        if (ok) { prev = s / n; out[i] = prev; }
      }
      continue;
    }
    prev = a * v + (1 - a) * prev;
    out[i] = prev;
  }
  return out;
}

function ema(src, n) {
  const out = new Array(src.length).fill(null);
  const a = 2 / (n + 1);
  let prev = null;
  for (let i = 0; i < src.length; i++) {
    const v = src[i];
    if (v == null) continue;
    if (prev == null) {
      if (i >= n - 1) {
        let s = 0, ok = true;
        for (let k = i - n + 1; k <= i; k++) { if (src[k] == null) { ok = false; break; } s += src[k]; }
        if (ok) { prev = s / n; out[i] = prev; }
      }
      continue;
    }
    prev = a * v + (1 - a) * prev;
    out[i] = prev;
  }
  return out;
}

function wma(src, n) {
  const out = new Array(src.length).fill(null);
  const denom = n * (n + 1) / 2;
  for (let i = n - 1; i < src.length; i++) {
    let s = 0, ok = true;
    for (let k = 0; k < n; k++) {
      const v = src[i - k];
      if (v == null) { ok = false; break; }
      s += v * (n - k);
    }
    if (ok) out[i] = s / denom;
  }
  return out;
}

function rsi(src, n) { // Pine ta.rsi: rma of gains/losses
  const up = new Array(src.length).fill(null);
  const dn = new Array(src.length).fill(null);
  for (let i = 1; i < src.length; i++) {
    if (src[i] == null || src[i - 1] == null) continue;
    const ch = src[i] - src[i - 1];
    up[i] = Math.max(ch, 0);
    dn[i] = Math.max(-ch, 0);
  }
  const ru = rma(up, n), rd = rma(dn, n);
  const out = new Array(src.length).fill(null);
  for (let i = 0; i < src.length; i++) {
    if (ru[i] == null || rd[i] == null) continue;
    if (rd[i] === 0) { out[i] = 100; continue; }
    const rs = ru[i] / rd[i];
    out[i] = 100 - 100 / (1 + rs);
  }
  return out;
}

const lowest = (arr, i, n) => { let m = Infinity; for (let k = i - n + 1; k <= i; k++) { if (k < 0 || arr[k] == null) return null; m = Math.min(m, arr[k]); } return m; };
const highest = (arr, i, n) => { let m = -Infinity; for (let k = i - n + 1; k <= i; k++) { if (k < 0 || arr[k] == null) return null; m = Math.max(m, arr[k]); } return m; };

function mcdxLength(mode, i) {
  if (mode === 'Auto') return i >= 100 ? 100 : Math.max(3, i);
  return Number(mode);
}

/* MCDX Plus r12: one fmcd() pass, exactly as the script writes it:
     pcraw = (X - lowest(low,N)) / (max(highest(high,N)-lowest(low,N), 0.01)/100)
     pcm   = al*pcraw + (1-al)*pcraw[1]   (previous RAW value, not previous pcm)
   al and the multipliers depend on bar_index, which is fixed for mature series. */
function mcdxR12(high, low, close, mode) {
  const n = close.length;
  const i = n - 1;
  const Nr = mcdxLength(mode, i);
  if (i < Nr + 1) return null;
  const lo = lowest(low, i, Nr), hi = highest(high, i, Nr);
  if (lo == null || hi == null) return null;
  const step = Math.max(hi - lo, 0.01) / 100;
  const al = i < 34 ? 0.05 : i <= 50 ? 0.04 : i <= 100 ? 0.03 : 0.025;
  const multPC = i <= 100 ? 0.96 : 0.94;
  const multFC = i <= 100 ? 1.03 : 1.05;
  const raw = (x, j) => (x[j] - lo) / step;
  const pcRawNow = raw(close.map((c) => c * multPC), i);
  const pcRawPrev = raw(close.map((c) => c * multPC), i - 1);
  const fcRawNow = raw(close.map((c) => c * multFC), i);
  const fcRawPrev = raw(close.map((c) => c * multFC), i - 1);
  const pc = clamp(al * pcRawNow + (1 - al) * pcRawPrev, 0, 100);
  const fcur = clamp(al * fcRawNow + (1 - al) * fcRawPrev, 0, 100);
  const fc = fcur - clamp(pc, 0, 100);
  const lc = 100 - fcur;
  const mcdPrice = lo + (hi - lo) * clamp(pc, 0, 100) / 100;
  return { nr: Nr, lo, hi, pc, fc, lc, mcd_price: mcdPrice };
}

function loken(close, volume) {
  const n = close.length;
  const rb = rsi(close, 50).map((v) => (v == null ? null : clamp(1.5 * (v - 50), 0, 20)));
  const rh = rsi(close, 40).map((v) => (v == null ? null : clamp(0.7 * (v - 30), 0, 20)));
  const hm2 = rma(rh, 2), hm7 = rma(rh, 7), hm31 = rma(rh, 31);
  const bk2 = sma(rb, 2), bk7 = ema(rb, 7), bk31 = ema(rb, 31);
  const blendHot = rh.map((v, i) => (v == null || hm2[i] == null || hm7[i] == null || hm31[i] == null) ? null
    : ((hm2[i] * 34) + (hm7[i] * 33) + (hm31[i] * 33)) / 100);
  const hotma = ema(blendHot, 2);
  const blendBank = rb.map((v, i) => (v == null || bk2[i] == null || bk7[i] == null || bk31[i] == null) ? null
    : ((bk2[i] * 70) + (bk7[i] * 20) + (bk31[i] * 10)) / 100);
  const bankma = sma(blendBank, 1);
  const hotsignal = rma(hotma, 2);
  const banksignal = rma(bankma, 4);
  const hbBlend = rh.map((v, i) => (v == null || hotma[i] == null || hotsignal[i] == null || bankma[i] == null || banksignal[i] == null) ? null
    : ((v * 10) + (hotma[i] * 35) + (hotsignal[i] * 15) + (bankma[i] * 35) + (banksignal[i] * 5)) / 100);
  const hbma = hbBlend.slice(); // vwma(x, 1) === x
  const major = wma(hbma, 9);
  const lowmas = [2, 3, 4, 5, 6, 7].map((d) => rb.map((v) => (v == null ? null : v / d)));
  const sumLow = rb.map((v, i) => (v == null || lowmas.some((s) => s[i] == null)) ? null
    : lowmas.reduce((a, s) => a + s[i], 0));
  const lowmaster = sma(sumLow.map((v) => (v == null ? null : v / 6)), 1);
  const lowamp = sumLow;
  const lowampsignal = ema(lowamp, 31);

  const i = n - 1;
  const at = (arr, k) => arr[i - k];
  const crossOver = (a, b) => at(a, 1) != null && at(b, 1) != null && at(a, 1) <= at(b, 1) && at(a, 0) > at(b, 0);
  const crossUnder = (a, b) => at(a, 1) != null && at(b, 1) != null && at(a, 1) >= at(b, 1) && at(a, 0) < at(b, 0);

  const bullish = crossOver(rb, rb.map(() => 8.5)) && at(rh, 0) > 17 && at(bankma, 0) > at(banksignal, 0) &&
    at(hotma, 0) > at(hotsignal, 0) && at(rb, 2) < 6 && at(rb, 5) < 5 && at(rb, 24) < 12;
  const bearish = crossUnder(rb, rb.map(() => 8.5)) && at(rh, 0) < 18 && at(bankma, 0) < at(banksignal, 0) &&
    at(hotma, 0) < at(hotsignal, 0) && at(rb, 0) < 5;
  const entry = crossOver(rh, rh.map(() => 16)) && at(rb, 0) > 0 && at(rh, 3) < 15 && at(rh, 10) < 13 && at(rh, 20) < 13;
  const climax = crossOver(hbma, hbma.map(() => 19));
  const pump = crossOver(rb, hbma);
  const bottom = crossUnder(rh, hbma);
  const greed = crossOver(lowampsignal, hbma) && at(lowampsignal, 0) > 12 && at(rb, 0) > 8.5;
  const longsig = crossUnder(lowampsignal, banksignal) && at(lowampsignal, 0) < 10;
  const topsignals = crossUnder(bankma, banksignal) && at(rb, 0) < 15 && at(rh, 0) > 10 && at(banksignal, 0) > 8;
  const uptrend = crossOver(hotma, hotsignal);
  const downtrend = crossUnder(hotma, hotsignal);

  if (at(hbma, 0) == null || at(rb, 0) == null || at(rh, 0) == null) return null;
  return {
    banker: +at(rb, 0).toFixed(2), hotmoney: +at(rh, 0).toFixed(2),
    hbma: +at(hbma, 0).toFixed(2), major: at(major, 0) == null ? null : +at(major, 0).toFixed(2),
    above85: at(hbma, 0) > 8.5,
    bankma: +at(bankma, 0).toFixed(2), banksignal: at(banksignal, 0) == null ? null : +at(banksignal, 0).toFixed(2),
    hotma: +at(hotma, 0).toFixed(2), hotsignal: at(hotsignal, 0) == null ? null : +at(hotsignal, 0).toFixed(2),
    lowampsignal: at(lowampsignal, 0) == null ? null : +at(lowampsignal, 0).toFixed(2),
    signals: Object.entries({ bullish, bearish, entry, climax, pump, bottom, greed, long: longsig, topsignals, uptrend, downtrend })
      .filter(([, v]) => v).map(([k]) => k)
  };
}

const files = fs.readdirSync(SEED).filter((f) => f.endsWith('.json'));
const out = { generated_at: new Date().toISOString(), source: 'Yahoo 5y daily bars (bars5y/egx-seed)',
  method: 'MCDX Plus r12 (profit/float/locked chips, Auto=100 bars) and LOKEN BULLISH MCDX v2.2, ported from the Pine sources',
  last_bar: null, count: 0, tickers: {} };
let lastDate = '';
for (const f of files) {
  const d = JSON.parse(fs.readFileSync(path.join(SEED, f), 'utf8'));
  const bars = d.bars || [];
  if (bars.length < 60) continue;
  const high = bars.map((b) => b[2]), low = bars.map((b) => b[3]), close = bars.map((b) => b[4]), vol = bars.map((b) => b[5]);
  const asof = bars[bars.length - 1][0];
  if (asof > lastDate) lastDate = asof;
  const r12 = mcdxR12(high, low, close, 'Auto');
  const lk = loken(close, vol);
  if (!r12 && !lk) continue;
  out.tickers[d.ticker] = { asof, bars: bars.length, r12, loken: lk };
}
out.count = Object.keys(out.tickers).length;
out.last_bar = lastDate;
fs.writeFileSync(OUT, JSON.stringify(out));
console.log('tickers', out.count, 'last bar', lastDate, 'bytes', fs.statSync(OUT).size);
const t = out.tickers;
for (const k of ['ETRS', 'ETEL', 'COMI', 'AJWA', 'ADRI']) if (t[k]) console.log(k, JSON.stringify(t[k]));
