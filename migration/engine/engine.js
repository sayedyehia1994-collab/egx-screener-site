/* engine.js — the rule engine: reads rules from rules-registry.json, holds none in code.
 *
 *   const { evaluate } = require('./engine');
 *   const out = evaluate('/path/to/egx-screener-site');
 *
 * The output is the golden contract's shape, so the same harness that judges the old code
 * judges this one. Nothing here names a rule: a rule is a row in the registry, and this file
 * only knows how to read a comparison, apply a weight, order a list and cut it.
 *
 * If a rule cannot be expressed in the registry, it does not belong in this file either —
 * it belongs in orphans.json until someone decides what it is.
 */
'use strict';
const fs = require('fs');
const path = require('path');

const REGISTRY = path.join(__dirname, 'rules-registry.json');

/* ---------- small helpers ---------- */
function num(x) {
  if (x === null || x === undefined || x === '' || typeof x === 'boolean') return null;
  const v = Number(x);
  return isNaN(v) ? null : v;
}
function getPath(ctx, p) {
  if (!p) return undefined;
  return p.split('.').reduce(function (o, k) { return (o === null || o === undefined) ? undefined : o[k]; }, ctx);
}
function compareOp(op, a, b) {
  switch (op) {
    case 'gt': return a > b;
    case 'gte': return a >= b;
    case 'lt': return a < b;
    case 'lte': return a <= b;
    case 'eq': return a === b;
    case 'neq': return a !== b;
    default: throw new Error('unknown op in the registry: ' + op);
  }
}

/* a condition's test: {op, left, right} | {op:'between', field, min, max} */
function evalTest(test, row) {
  if (test.op === 'between') {
    const v = num(row[test.field]);
    if (v === null) return false;
    return v >= test.min && v <= test.max;
  }
  const a = test.left.value !== undefined ? test.left.value : num(row[test.left.field]);
  const b = test.right.value !== undefined ? test.right.value : num(row[test.right.field]);
  if (a === null || b === null || a === undefined || b === undefined) return false;
  return compareOp(test.op, a, b);
}

/* a strength reading: {op, path, value} | {op, path, value_path} | {op:'truthy', path} */
function evalWhen(when, ctx) {
  const raw = getPath(ctx, when.path);
  if (when.op === 'truthy') return !!raw;
  if (typeof when.value === 'string') return raw === when.value;
  const a = num(raw);
  const b = when.value_path !== undefined ? num(getPath(ctx, when.value_path)) : when.value;
  if (a === null || b === null) return false;
  return compareOp(when.op, a, b);
}

function strengthOf(reg, row, sig) {
  const ctx = { row: row, sig: sig || {} };
  const ag = [], an = [];
  reg.strength.readings.forEach(function (r) {
    if (r.agree_when && evalWhen(r.agree_when, ctx)) { ag.push(r.label); return; }
    if (r.against_when && evalWhen(r.against_when, ctx)) an.push(r.label);
  });
  let level = reg.strength.fallback;
  for (const lv of reg.strength.levels) {
    const w = lv.when;
    const okAgree = w.agree_gte === undefined || ag.length >= w.agree_gte;
    const okAgreeLte = w.agree_lte === undefined || ag.length <= w.agree_lte;
    const okAgainstEq = w.against_eq === undefined || an.length === w.against_eq;
    const okAgainstLte = w.against_lte === undefined || an.length <= w.against_lte;
    if (okAgree && okAgreeLte && okAgainstEq && okAgainstLte) { level = lv.level; break; }
  }
  return { level: level, agree: ag, against: an };
}

/* generic ordering: a list of {by, dir, nulls} */
function sortBy(reg, keys, rows, extra) {
  const val = function (x, k) {
    if (k.indexOf('row.') === 0) return x.row ? x.row[k.slice(4)] : undefined;
    if (k === 'strength_rank') {
      const r = reg.ordering.strength_rank;
      return r[x.strength_level] !== undefined ? r[x.strength_level] : r['null'];
    }
    return x[k];
  };
  return rows.sort(function (a, b) {
    for (const k of keys) {
      const av = val(a, k.by), bv = val(b, k.by);
      let cmp;
      if (k.by === 'ticker') {
        cmp = String(av) < String(bv) ? -1 : (String(av) > String(bv) ? 1 : 0);
      } else {
        let x = num(av), y = num(bv);
        if (x === null && y === null) cmp = 0;
        else if (x === null) cmp = (k.nulls === 'last' ? 1 : -1);
        else if (y === null) cmp = (k.nulls === 'last' ? -1 : 1);
        else cmp = x === y ? 0 : (x < y ? -1 : 1);
      }
      if (cmp !== 0) return k.dir === 'desc' ? -cmp : cmp;
    }
    return 0;
  });
}

function evaluate(repo) {
  const reg = JSON.parse(fs.readFileSync(REGISTRY, 'utf8'));
  const J = function (rel) { return JSON.parse(fs.readFileSync(path.join(repo, rel), 'utf8')); };
  const screener = J('screener.json'), criteria = J('criteria.json'), barcheck = J('bar-check.json');
  const signals = J('signals.json'), indicators = J('indicators.json'), shortlist = J('filters-shortlist.json');
  const status = J('status.json');

  /* ---------- the criteria grades the weights come from ---------- */
  const grade = {};
  (criteria.fields || []).forEach(function (f) { grade[f.id] = f.g == null ? null : f.g; });
  const weights = {}, conds = reg.conditions;
  let totalWeight = 0;
  conds.forEach(function (c) {
    let w = reg.weights.default;
    if (c.criterion && grade[c.criterion] != null && reg.weights.map[grade[c.criterion]] !== undefined) {
      w = reg.weights.map[grade[c.criterion]];
    }
    weights[c.id] = w; totalWeight += w;
  });

  /* ---------- exclusions ---------- */
  const bad = {};
  (reg.exclusions.bar_check_lists || []).forEach(function (spec) {
    const v = barcheck[spec.list];
    if (Array.isArray(v)) v.forEach(function (q) { const t = (q && q.t) ? q.t : q; if (t) bad[t] = spec; });
    else if (v && typeof v === 'object') Object.keys(v).forEach(function (t) { bad[t] = spec; });
  });
  const tickerRe = new RegExp(reg.exclusions.ticker_pattern);
  const requireFields = reg.exclusions.require_nonzero || [];

  /* ---------- the screener rows ---------- */
  const F = screener.fields || [], RAW = screener.rows || [];
  const rows = RAW.map(function (a) { const o = {}; for (let i = 0; i < F.length; i++) o[F[i]] = a[i]; return o; });
  const SIG = (signals && signals.tickers) || {};

  const exclusions = [], dropped = [], scored = [];
  let skipped = 0;
  rows.forEach(function (r) {
    const t = String(r.ticker || '');
    if (!t) { skipped++; dropped.push({ ticker: null, reason: 'row without a ticker' }); return; }
    if (bad[t]) { skipped++; dropped.push({ ticker: t, reason: 'bar-check marks the bars: ' + bad[t].short }); return; }
    if (requireFields.some(function (f) { return !num(r[f]); })) {
      skipped++; dropped.push({ ticker: t, reason: 'volume or turnover is missing or zero in screener.json' }); return;
    }
    if (!tickerRe.test(t)) { skipped++; dropped.push({ ticker: t, reason: 'ticker does not look like an EGX ticker' }); return; }
    const conditions = [], passedList = [];
    let count = 0, score = 0;
    conds.forEach(function (c) {
      const ok = evalTest(c.test, r);
      conditions.push({ id: c.id, passed: ok, weight: weights[c.id] });
      if (ok) { count++; score += weights[c.id]; }
    });
    const st = strengthOf(reg, r, SIG[t]);
    scored.push({ ticker: t, row: r, passed_count: count, score: Math.round(score * 100) / 100,
                  strength_level: st.level, conditions: conditions });
  });

  sortBy(reg, reg.ordering.indicators, scored);

  const sel = reg.selection;
  const passing = function (k) { return scored.filter(function (x) { return x.passed_count >= k; }); };
  let cut = sel.cut_start;
  while (cut > sel.min_cut && passing(cut).length < sel.min_names) cut--;
  const list = passing(cut).slice(0, sel.max_names).map(function (x) { return x.ticker; });

  const tabRows = scored.map(function (x, i) {
    return { ticker: x.ticker, rank: i + 1, in_list: list.indexOf(x.ticker) >= 0,
             passed_count: x.passed_count, score: x.score, strength_level: x.strength_level,
             conditions: x.conditions };
  });

  /* ---------- the home screen ---------- */
  const enrich = {}, nameByTicker = {};
  rows.forEach(function (r) {
    const t = String(r.ticker || ''); if (!t) return;
    enrich[t] = r;
  });
  const homeRows = [], seen = {};
  (reg.home_screen.sections || []).forEach(function (key, idx) {
    const sec = shortlist[key] || {};
    (sec.stocks || []).forEach(function (s) {
      if (!s || !s.ticker || seen[s.ticker]) return;
      seen[s.ticker] = 1;
      const r = enrich[s.ticker] || null;
      const st = strengthOf(reg, r || {}, SIG[s.ticker]);
      homeRows.push({ ticker: s.ticker, section: key, section_index: idx + 1, strong_combo: !!s.strong_combo,
                      strength_level: st.level, strength_agree: st.agree, strength_against: st.against,
                      why: s.why || [], also: s.also || [], row: r });
    });
  });
  sortBy(reg, reg.ordering.home, homeRows);
  homeRows.forEach(function (x, i) { x.rank = i + 1; delete x.row; delete x.section_index; });

  (shortlist.excluded_by_warnings || []).forEach(function (x) {
    exclusions.push({ ticker: x.ticker, reason: 'removed by warnings: ' + (x.why || '') });
  });
  (reg.exclusions.bar_check_lists || []).forEach(function (spec) {
    const v = barcheck[spec.list];
    const reasonFor = function (q) { return spec.exclusion.replace('{why}', (q && q.why) || ''); };
    if (Array.isArray(v)) v.forEach(function (q) {
      const t = (q && q.t) ? q.t : q;
      if (t) exclusions.push({ ticker: t, reason: reasonFor(q) });
    });
    else if (v && typeof v === 'object') Object.keys(v).forEach(function (t) {
      exclusions.push({ ticker: t, reason: reasonFor(v[t]) });
    });
  });

  return {
    asof: status.session,
    home: { rows: homeRows.map(function (x) { return { ticker: x.ticker, rank: x.rank, section: x.section,
              strong_combo: x.strong_combo, strength_level: x.strength_level, why: x.why, also: x.also }; }),
            excluded_by_warnings: (shortlist.excluded_by_warnings || []).map(function (x) { return { ticker: x.ticker, why: x.why || '' }; }) },
    indicators_tab: { rows: tabRows, list: list, cut: cut, weights: weights, total_weight: Math.round(totalWeight * 100) / 100,
                      universe: scored.length, skipped: skipped },
    exclusions: exclusions,
    dropped: dropped,
  };
}

module.exports = { evaluate: evaluate };
