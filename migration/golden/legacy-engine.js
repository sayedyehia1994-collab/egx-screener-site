/* legacy-engine.js — the old platform, wrapped so the golden tests can call it.
 *
 *   const { evaluate } = require('./legacy-engine');
 *   const out = evaluate('/path/to/egx-screener-site');
 *
 * It returns the same shape the frozen baseline holds: the home list, the indicators-tab
 * table, the exclusions and the drop reasons. The site's own filter-picks.js does the
 * work — this file only loads the inputs and hands them over, exactly as the page does.
 *
 * This is the reference implementation. A new engine is judged against it, and this file
 * is judged against the frozen JSON: if the two disagree, the harness is wrong.
 */
'use strict';
const fs = require('fs');
const path = require('path');

function loadFilterPicks(repo) {
  let src = fs.readFileSync(path.join(repo, 'filter-picks.js'), 'utf8');
  const tail = /\}\)\(\);\s*$/;
  if (!tail.test(src)) throw new Error('filter-picks.js does not end the way it did');
  src = src.replace(tail, 'module.exports={FP:FP,slRows:slRows,strengthOf:strengthOf,CONDS:CONDS,CFG:CFG,WEIGHT:WEIGHT,WDEF:WDEF,weightsFor:weightsFor};\n})();');
  const mod = { exports: {} };
  new Function('module', 'exports', 'window', 'document', 'fetch', 'CustomEvent', src)(
    mod, mod.exports, {}, {}, function () { throw new Error('fetch is not on this path'); }, function () {});
  return mod.exports;
}

function evaluate(repo) {
  const J = (rel) => JSON.parse(fs.readFileSync(path.join(repo, rel), 'utf8'));
  const FPX = loadFilterPicks(repo);
  const screener = J('screener.json'), criteria = J('criteria.json'), barcheck = J('bar-check.json');
  const signals = J('signals.json'), indicators = J('indicators.json');
  const namesAr = J('names_ar.json'), logos = J('logos_local.json'), shortlist = J('filters-shortlist.json');

  const SF = screener.fields || [], SROWS = screener.rows || [];
  const enrich = {}, logoids = {};
  SROWS.forEach(function (rr) {
    const o = {}; for (let i = 0; i < SF.length; i++) o[SF[i]] = rr[i];
    const t = String(o.ticker || ''); if (!t) return;
    enrich[t] = { price: o.price, change: o.change, sma50: o.sma50, name_ar: o.name_ar, name: o.name, logoid: o.logoid };
    if (o.logoid) logoids[t] = String(o.logoid);
  });
  const SIG = (signals && signals.tickers) || {};

  /* home screen, through the page's own slRows */
  const homeRows = FPX.slRows(shortlist, enrich, SIG).map(function (x, i) {
    const r = x.r || {};
    return { rank: i + 1, ticker: x.t, section: x.sec === 1 ? 'section1' : 'section2', strong_combo: !!x.combo,
             price: r.price == null ? null : r.price, change: r.change == null ? null : r.change,
             why: x.why || [], also: x.also || [],
             strength_level: x.st ? x.st.lvl : null,
             strength_agree: x.st ? x.st.ag : [], strength_against: x.st ? x.st.an : [] };
  });

  /* indicators tab, through the page's own compute */
  const C = FPX.FP.compute({ screener: screener, criteria: criteria, barcheck: barcheck, signals: signals,
                             indicators: indicators, names: (namesAr && namesAr.names) || {}, logos: logos });
  if (C.error) throw new Error('compute() refused the data: ' + C.error);

  const indRows = C.all.map(function (x, i) {
    return { rank: i + 1, ticker: x.t, in_list: C.list.some(function (y) { return y.t === x.t; }),
             passed_count: x.cnt, score: x.score,
             strength_level: x.st ? x.st.lvl : null,
             conditions: x.passed.map(function (p) { return { id: p.id, passed: !!p.ok, weight: C.weights[p.id] }; }) };
  });

  /* exclusions and drops, with the reason each carries */
  const exclusions = [];
  (barcheck.quarantined || []).forEach(function (q) { exclusions.push({ ticker: (q && q.t) ? q.t : String(q), reason: 'quarantined in bar-check.json' }); });
  Object.keys(barcheck.weak || {}).forEach(function (t) { exclusions.push({ ticker: t, reason: 'weak bars in bar-check.json' }); });
  (barcheck.reported_for_repair || []).forEach(function (x) { if (x && x.t) exclusions.push({ ticker: x.t, reason: 'reported for repair: ' + (x.why || '') }); });
  (shortlist.excluded_by_warnings || []).forEach(function (x) { exclusions.push({ ticker: x.ticker, reason: 'removed by warnings: ' + (x.why || '') }); });

  const badSet = {};
  (barcheck.quarantined || []).forEach(function (q) { const t = (q && q.t) ? q.t : q; if (t) badSet[t] = 'quarantined'; });
  Object.keys(barcheck.weak || {}).forEach(function (t) { badSet[t] = 'weak'; });
  (barcheck.reported_for_repair || []).forEach(function (x) { if (x && x.t) badSet[x.t] = 'reported for repair'; });
  const num = (x) => (x === null || x === undefined || x === '' || isNaN(Number(x))) ? null : Number(x);
  const dropped = [];
  SROWS.forEach(function (rr) {
    const o = {}; for (let i = 0; i < SF.length; i++) o[SF[i]] = rr[i];
    const t = String(o.ticker || '');
    let why = null;
    if (!t) why = 'row without a ticker';
    else if (badSet[t]) why = 'bar-check marks the bars: ' + badSet[t];
    else if (!num(o.volume) || !num(o.turnover)) why = 'volume or turnover is missing or zero in screener.json';
    else if (!/^[A-Z0-9]{2,8}$/.test(t)) why = 'ticker does not look like an EGX ticker';
    if (why) dropped.push({ ticker: t || null, reason: why });
  });

  return {
    asof: (JSON.parse(fs.readFileSync(path.join(repo, 'status.json'), 'utf8')) || {}).session || C.asof,
    home: { rows: homeRows, count: homeRows.length,
            excluded_by_warnings: (shortlist.excluded_by_warnings || []).map(function (x) { return { ticker: x.ticker, why: x.why || '' }; }) },
    indicators_tab: { rows: indRows, list: C.list.map(function (x) { return x.t; }), cut: C.cut,
                      weights: C.weights, total_weight: C.totalWeight, universe: C.universe, skipped: C.skipped },
    exclusions: exclusions,
    dropped: dropped,
  };
}

module.exports = { evaluate: evaluate };
