// barstore.js - read a saved bar file for the chart.
//
//   import { loadBars, toCandles, mergeLastBar } from './data/bars/barstore.js';
//   const bars = await loadBars('EGX_COMI', 'D');
//   chart.setData(toCandles(bars));
//
// Every timeframe is a plain JSON file, one bar per line, at data/bars/<TF>/<SYMBOL>.json.
// Nothing is fetched from TradingView when a chart opens.
//
// The live candle is the last bar. A refresh rewrites that bar in place with the same opening
// timestamp, so a chart that re-reads the file replaces the last candle instead of adding one.

const TF_DIRS = new Set(['M', 'W', 'D', '240', '60', '10', '5']);
const BASE = 'https://cdn.jsdelivr.net/gh/sayedyehia1994-collab/egx-screener-site@work/bars-store/data/bars';

const cache = new Map();

export async function loadBars(symbol, tf, { base = BASE, cache: useCache = true } = {}) {
  if (!TF_DIRS.has(String(tf))) throw new Error(`unknown timeframe: ${tf}`);
  const key = `${tf}/${symbol}`;
  if (useCache && cache.has(key)) return cache.get(key);

  const v = (typeof window !== 'undefined' && window.__egxBarsV) ? ('?v=' + encodeURIComponent(window.__egxBarsV)) : '';
  const res = await fetch(`${base}/${tf}/${symbol}.json${v}`);
  if (!res.ok) return null;

  const doc = await res.json();
  const rows = doc.bars || [];
  const bars = {
    s: doc.s,
    tf: doc.tf,
    t: rows.map((b) => b.t),
    o: rows.map((b) => b.o),
    h: rows.map((b) => b.h),
    l: rows.map((b) => b.l),
    c: rows.map((b) => b.c),
    v: rows.map((b) => b.v),
  };
  if (useCache) cache.set(key, bars);
  return bars;
}

export function toCandles(bars) {
  if (!bars) return [];
  const out = new Array(bars.t.length);
  for (let i = 0; i < bars.t.length; i += 1) {
    out[i] = { time: bars.t[i], open: bars.o[i], high: bars.h[i], low: bars.l[i], close: bars.c[i], volume: bars.v[i] };
  }
  return out;
}

// Replace the last candle in place when the refreshed bar carries the same opening time.
export function mergeLastBar(candles, bar) {
  if (!candles.length) return [bar];
  const last = candles[candles.length - 1];
  if (bar.time === last.time) {
    candles[candles.length - 1] = bar;
  } else if (bar.time > last.time) {
    candles.push(bar);
  }
  return candles;
}

export function listTimeframes() {
  return ['M', 'W', 'D', '240', '60', '10', '5'];
}
