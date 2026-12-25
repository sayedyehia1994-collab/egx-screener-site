/* compare.js — the golden comparison: baseline against a candidate, rule by rule.
 *
 * The unit is the rule, not the total. For every rule the report says whether the same
 * names pass, whether the ranking they produce is the same, whether the weight (grade)
 * is the same, and whether every excluded name carries the same reason. A candidate that
 * gets the same number of names onto the list by choosing different names fails here.
 *
 * It accepts either the frozen shape (legacy-results.json) or the shape legacy-engine.js
 * returns, so a new engine can return whichever it finds natural.
 */
'use strict';

function normHome(x) {
  const s = x.strength || {};
  return {
    ticker: String(x.ticker || ''),
    rank: x.rank,
    section: x.section,
    strong_combo: !!x.strong_combo,
    strength_level: x.strength_level !== undefined ? x.strength_level : (s.level === undefined ? null : s.level),
    why: (x.why || []).slice(),
    also: (x.also || []).slice(),
  };
}

function normTab(x) {
  const s = x.strength || {};
  return {
    ticker: String(x.ticker || ''),
    rank: x.rank,
    in_list: !!x.in_list,
    passed_count: x.passed_count,
    score: x.score,
    strength_level: x.strength_level !== undefined ? x.strength_level : (s.level === undefined ? null : s.level),
    conditions: (x.conditions || []).map(function (c) {
      return { id: c.id, passed: !!c.passed, weight: c.weight };
    }),
  };
}

function normalise(doc) {
  const home = doc.home_screen || doc.home || {};
  const tab = doc.indicators_tab || {};
  return {
    home: { rows: (home.rows || []).map(normHome),
            excluded: (home.excluded_by_warnings || []).map(function (x) { return String(x.ticker || x); }) },
    tab: { rows: (tab.rows || []).map(normTab),
           list: (tab.list || []).map(String),
           cut: tab.cut, weights: tab.weights || {}, total_weight: tab.total_weight,
           universe: tab.universe, skipped: tab.skipped },
    exclusions: (doc.exclusions || []).map(function (x) { return { ticker: String(x.ticker || ''), reason: String(x.reason || '') }; }),
    dropped: (doc.dropped_before_scoring || doc.dropped || []).map(function (x) { return { ticker: String(x.ticker || ''), reason: String(x.reason || '') }; }),
  };
}

function diffSets(a, b) {
  const A = new Set(a), B = new Set(b);
  const missing = [...A].filter(function (x) { return !B.has(x); }).sort();
  const extra = [...B].filter(function (x) { return !A.has(x); }).sort();
  return { missing: missing, extra: extra, same: missing.length === 0 && extra.length === 0 };
}

function seqDiff(a, b) {
  const n = Math.max(a.length, b.length);
  const out = [];
  for (let i = 0; i < n; i++) if (a[i] !== b[i]) out.push({ position: i + 1, baseline: a[i] === undefined ? null : a[i], candidate: b[i] === undefined ? null : b[i] });
  return out;
}

function compare(baselineDoc, candidateDoc) {
  const A = normalise(baselineDoc), B = normalise(candidateDoc);
  const checks = [];
  const add = (id, kind, pass, detail) => checks.push(Object.assign({ id: id, kind: kind, pass: !!pass }, detail || {}));

  /* ---------- home screen ---------- */
  const aHomeOrder = A.home.rows.slice().sort(function (x, y) { return x.rank - y.rank; }).map(function (x) { return x.ticker; });
  const bHomeOrder = B.home.rows.slice().sort(function (x, y) { return x.rank - y.rank; }).map(function (x) { return x.ticker; });
  add('home.order', 'rank', seqDiff(aHomeOrder, bHomeOrder).length === 0,
      { differences: seqDiff(aHomeOrder, bHomeOrder) });

  const aSec = {}; A.home.rows.forEach(function (x) { aSec[x.ticker] = x.section; });
  const bSec = {}; B.home.rows.forEach(function (x) { bSec[x.ticker] = x.section; });
  const secDiff = Object.keys(aSec).filter(function (t) { return aSec[t] !== bSec[t]; })
    .map(function (t) { return { ticker: t, baseline: aSec[t], candidate: bSec[t] === undefined ? null : bSec[t] }; });
  add('home.section', 'membership', secDiff.length === 0, { differences: secDiff });

  const aLvl = {}; A.home.rows.forEach(function (x) { aLvl[x.ticker] = x.strength_level; });
  const bLvl = {}; B.home.rows.forEach(function (x) { bLvl[x.ticker] = x.strength_level; });
  const lvlDiff = Object.keys(aLvl).filter(function (t) { return aLvl[t] !== bLvl[t]; })
    .map(function (t) { return { ticker: t, baseline: aLvl[t], candidate: bLvl[t] === undefined ? null : bLvl[t] }; });
  add('home.strength', 'grade', lvlDiff.length === 0, { differences: lvlDiff });

  const ex = diffSets(A.home.excluded, B.home.excluded);
  add('home.excluded_by_warnings', 'membership', ex.same, { missing: ex.missing, extra: ex.extra });

  const aCombo = A.home.rows.filter(function (x) { return x.strong_combo; }).map(function (x) { return x.ticker; }).sort();
  const bCombo = B.home.rows.filter(function (x) { return x.strong_combo; }).map(function (x) { return x.ticker; }).sort();
  const comboDiff = diffSets(aCombo, bCombo);
  add('home.strong_combo', 'membership', comboDiff.same, { missing: comboDiff.missing, extra: comboDiff.extra });

  /* ---------- indicators tab: one check per rule ---------- */
  const ruleIds = [];
  A.tab.rows.forEach(function (r) { r.conditions.forEach(function (c) { if (ruleIds.indexOf(c.id) < 0) ruleIds.push(c.id); }); });
  B.tab.rows.forEach(function (r) { r.conditions.forEach(function (c) { if (ruleIds.indexOf(c.id) < 0) ruleIds.push(c.id); }); });
  ruleIds.sort().forEach(function (id) {
    const passA = A.tab.rows.filter(function (r) { const c = r.conditions.find(function (z) { return z.id === id; }); return c && c.passed; }).map(function (r) { return r.ticker; });
    const passB = B.tab.rows.filter(function (r) { const c = r.conditions.find(function (z) { return z.id === id; }); return c && c.passed; }).map(function (r) { return r.ticker; });
    const d = diffSets(passA, passB);
    add('rule.' + id + '.membership', 'membership', d.same, { baseline_count: passA.length, candidate_count: passB.length, missing: d.missing, extra: d.extra });
    const wA = A.tab.weights[id], wB = B.tab.weights[id];
    add('rule.' + id + '.weight', 'grade', wA === wB, { baseline: wA === undefined ? null : wA, candidate: wB === undefined ? null : wB });
  });

  /* ---------- indicators tab: the ranking, the list, the grades ---------- */
  const aTabOrder = A.tab.rows.slice().sort(function (x, y) { return x.rank - y.rank; }).map(function (x) { return x.ticker; });
  const bTabOrder = B.tab.rows.slice().sort(function (x, y) { return x.rank - y.rank; }).map(function (x) { return x.ticker; });
  add('tab.order', 'rank', seqDiff(aTabOrder, bTabOrder).length === 0, { differences: seqDiff(aTabOrder, bTabOrder).slice(0, 40) });

  const listDiff = diffSets(A.tab.list, B.tab.list);
  add('tab.list', 'membership', listDiff.same, { baseline_count: A.tab.list.length, candidate_count: B.tab.list.length,
                                                 missing: listDiff.missing, extra: listDiff.extra });
  add('tab.cut', 'grade', A.tab.cut === B.tab.cut, { baseline: A.tab.cut, candidate: B.tab.cut });
  add('tab.total_weight', 'grade', A.tab.total_weight === B.tab.total_weight, { baseline: A.tab.total_weight, candidate: B.tab.total_weight });

  const aScore = {}; A.tab.rows.forEach(function (r) { aScore[r.ticker] = { s: r.score, c: r.passed_count }; });
  const scoreDiff = [];
  B.tab.rows.forEach(function (r) {
    const a = aScore[r.ticker];
    if (!a) { scoreDiff.push({ ticker: r.ticker, baseline: null, candidate: { score: r.score, passed_count: r.passed_count } }); return; }
    if (a.s !== r.score || a.c !== r.passed_count) scoreDiff.push({ ticker: r.ticker, baseline: a, candidate: { score: r.score, passed_count: r.passed_count } });
  });
  Object.keys(aScore).forEach(function (t) {
    if (!B.tab.rows.some(function (r) { return r.ticker === t; })) scoreDiff.push({ ticker: t, baseline: aScore[t], candidate: null });
  });
  add('tab.score_per_name', 'grade', scoreDiff.length === 0, { differences: scoreDiff.slice(0, 40), count: scoreDiff.length });

  /* ---------- exclusions and drops ---------- */
  const aExc = {}; A.exclusions.forEach(function (x) { aExc[x.ticker] = x.reason; });
  const bExc = {}; B.exclusions.forEach(function (x) { bExc[x.ticker] = x.reason; });
  const excDiff = [];
  Object.keys(aExc).forEach(function (t) {
    if (bExc[t] === undefined) excDiff.push({ ticker: t, baseline: aExc[t], candidate: null });
    else if (bExc[t] !== aExc[t]) excDiff.push({ ticker: t, baseline: aExc[t], candidate: bExc[t] });
  });
  Object.keys(bExc).forEach(function (t) { if (aExc[t] === undefined) excDiff.push({ ticker: t, baseline: null, candidate: bExc[t] }); });
  add('exclusions.reason_per_name', 'exclusion', excDiff.length === 0, { differences: excDiff, count: excDiff.length });

  const aDrop = {}; A.dropped.forEach(function (x) { aDrop[x.ticker] = x.reason; });
  const bDrop = {}; B.dropped.forEach(function (x) { bDrop[x.ticker] = x.reason; });
  const dropDiff = [];
  Object.keys(aDrop).forEach(function (t) {
    if (bDrop[t] === undefined) dropDiff.push({ ticker: t, baseline: aDrop[t], candidate: null });
    else if (bDrop[t] !== aDrop[t]) dropDiff.push({ ticker: t, baseline: aDrop[t], candidate: bDrop[t] });
  });
  Object.keys(bDrop).forEach(function (t) { if (aDrop[t] === undefined) dropDiff.push({ ticker: t, baseline: null, candidate: bDrop[t] }); });
  add('dropped.reason_per_name', 'exclusion', dropDiff.length === 0, { differences: dropDiff, count: dropDiff.length });

  /* ---------- the totals are a guard, never the criterion ---------- */
  add('totals.home_count', 'guard', A.home.rows.length === B.home.rows.length, { baseline: A.home.rows.length, candidate: B.home.rows.length });
  add('totals.tab_scored', 'guard', A.tab.rows.length === B.tab.rows.length, { baseline: A.tab.rows.length, candidate: B.tab.rows.length });
  add('totals.tab_skipped', 'guard', A.tab.skipped === B.tab.skipped, { baseline: A.tab.skipped, candidate: B.tab.skipped });

  const failed = checks.filter(function (c) { return !c.pass; });
  return {
    checks: checks,
    summary: { checks: checks.length, passed: checks.length - failed.length, failed: failed.length,
               by_kind: checks.reduce(function (m, c) { m[c.kind] = m[c.kind] || { pass: 0, fail: 0 }; m[c.kind][c.pass ? 'pass' : 'fail']++; return m; }, {}),
               verdict: failed.length ? 'FAIL' : 'PASS' },
    failures: failed,
  };
}

module.exports = { compare: compare, normalise: normalise };
