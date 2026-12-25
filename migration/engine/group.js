/* group.js — put every rule into a concept and a method, from its own definition.
 *
 *   node group.js --repo /path/to/egx-screener-site --out .
 *
 * Writes:
 *   groups-report.json      every rule, its group, the token that matched, and the ungrouped ones
 *   correlation-audit.json  the audit that can be run on this data version, and the one that cannot
 *
 * Membership comes from overlap-groups.json and nothing else. The correlation table never writes
 * a group: it can confirm one or raise an alarm, and an alarm is a decision for a person.
 */
'use strict';
const fs = require('fs');
const path = require('path');

const args = {};
process.argv.slice(2).forEach(function (a, i, arr) {
  if (a.startsWith('--')) args[a.slice(2)] = arr[i + 1] && !arr[i + 1].startsWith('--') ? arr[i + 1] : true;
});
const REPO = path.resolve(args.repo || '.');
const OUT = path.resolve(args.out || '.');
const TAX = JSON.parse(fs.readFileSync(path.join(__dirname, 'overlap-groups.json'), 'utf8'));
const REG = JSON.parse(fs.readFileSync(path.join(__dirname, 'rules-registry.json'), 'utf8'));
const { evaluate } = require('./engine.js');

const CATEGORY_CONCEPT = {
  'Trend and structure': 'trend', 'Moving averages': 'trend', 'Momentum': 'momentum', 'Oscillators': 'momentum',
  'Volatility': 'volatility', 'Volume': 'volume', 'Liquidity': 'levels', 'Support and resistance': 'levels',
  'Market internals': 'internals',
};

function matchConcept(text, cat) {
  const t = String(text || '').toLowerCase();
  for (const c of TAX.concepts) {
    for (const k of c.when) {
      if (t.indexOf(String(k).toLowerCase()) >= 0) return { concept: c.id, token: k, from: 'definition' };
    }
  }
  if (cat && CATEGORY_CONCEPT[cat]) return { concept: CATEGORY_CONCEPT[cat], token: null, from: 'category:' + cat };
  return { concept: null, token: null, from: null };
}

function matchMethod(text) {
  const t = String(text || '').toLowerCase();
  const byId = {};
  TAX.methods.forEach(function (m) { byId[m.id] = m; });
  for (const id of TAX.precedence) {
    const m = byId[id];
    if (!m) continue;
    for (const k of m.when) {
      if (t.indexOf(String(k).toLowerCase()) >= 0) return { method: m.id, token: k };
    }
  }
  return { method: null, token: null };
}

/* ---------- the three families ---------- */
const rules = [];

REG.conditions.forEach(function (c) {
  rules.push({ family: 'condition', id: c.id, name: c.label_ar, extra: c.criterion || '', cat: null });
});

const filters = JSON.parse(fs.readFileSync(path.join(REPO, 'filters.json'), 'utf8'));
(filters.catalogue || []).forEach(function (f) {
  rules.push({ family: 'filter', id: f.id, name: f.name_ar || f.id, extra: f.kind || '', cat: null });
});

const indicators = JSON.parse(fs.readFileSync(path.join(REPO, 'indicators.json'), 'utf8'));
const seen = {};
(indicators.indicators || []).forEach(function (r) {
  if (seen[r.id]) return; seen[r.id] = 1;
  rules.push({ family: 'indicator', id: r.id, name: r.name, extra: '', cat: null });
});
const cat = indicators.catalogue || {};
['below_line', 'description_ports', 'removed_weak', 'duplicates'].forEach(function (g) {
  ((cat[g] || {}).rows || []).forEach(function (r) {
    if (seen[r.id]) return; seen[r.id] = 1;
    rules.push({ family: 'indicator', id: r.id, name: r.name, extra: '', cat: r.cat || null });
  });
});

/* ---------- assign ---------- */
rules.forEach(function (r) {
  const text = [r.id, r.name, r.extra].join(' ');
  const c = matchConcept(text, r.cat);
  const m = matchMethod(text);
  r.concept = c.concept; r.concept_token = c.token; r.concept_from = c.from;
  r.method = m.method; r.method_token = m.token;
  r.group = (c.concept && m.method) ? (c.concept + ':' + m.method) : null;
  r.ungrouped_because = r.group ? null
    : (!c.concept ? 'no concept in the definition and no category to fall back on'
      : 'no method in the definition');
});

const groups = {};
rules.forEach(function (r) { if (r.group) { (groups[r.group] = groups[r.group] || []).push(r); } });

const ungrouped = rules.filter(function (r) { return !r.group; });

const report = {
  schema: 'egx-groups-report-v1',
  generated_at: new Date().toISOString(),
  taxonomy: { file: 'overlap-groups.json', version: TAX.version, decided_at: TAX.decided_at },
  universe: {
    conditions: rules.filter(function (r) { return r.family === 'condition'; }).length,
    filters: rules.filter(function (r) { return r.family === 'filter'; }).length,
    indicators: rules.filter(function (r) { return r.family === 'indicator'; }).length,
    total: rules.length,
    note: 'the enumerable measured indicators are the graded list plus the catalogue groups; indicators.json states 240 measured and its catalogue states 302 rows in state measured, and neither number can be listed from the files (recorded in the baseline as a count disagreement)',
  },
  groups: Object.keys(groups).sort().map(function (k) {
    return { group: k, concept: k.split(':')[0], method: k.split(':')[1], size: groups[k].length,
             members: groups[k].map(function (r) { return { family: r.family, id: r.id, name: r.name, matched: r.concept_token || r.method_token }; }) };
  }),
  group_count: Object.keys(groups).length,
  grouped: rules.length - ungrouped.length,
  ungrouped_count: ungrouped.length,
  ungrouped: ungrouped.map(function (r) { return { family: r.family, id: r.id, name: r.name, why: r.ungrouped_because, concept: r.concept, method: r.method }; }),
  assignments: rules.map(function (r) { return { family: r.family, id: r.id, name: r.name, concept: r.concept, concept_from: r.concept_from,
                                                  method: r.method, group: r.group, matched: r.concept_token || r.method_token }; }),
};

/* ---------- the audit that can run today: the 12 conditions on the scored names ---------- */
const out = evaluate(REPO);
const scored = out.indicators_tab.rows;
const ids = out.indicators_tab.rows[0].conditions.map(function (c) { return c.id; });
const vec = {};
ids.forEach(function (id) {
  vec[id] = scored.map(function (r) { const c = r.conditions.find(function (z) { return z.id === id; }); return c && c.passed ? 1 : 0; });
});
function phi(a, b) {
  let n11 = 0, n10 = 0, n01 = 0, n00 = 0;
  for (let i = 0; i < a.length; i++) {
    if (a[i] && b[i]) n11++; else if (a[i]) n10++; else if (b[i]) n01++; else n00++;
  }
  const den = Math.sqrt((n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00));
  return den === 0 ? null : (n11 * n00 - n10 * n01) / den;
}
const pairs = [];
for (let i = 0; i < ids.length; i++) {
  for (let j = i + 1; j < ids.length; j++) {
    const r = phi(vec[ids[i]], vec[ids[j]]);
    const g1 = (report.assignments.find(function (a) { return a.id === ids[i]; }) || {}).group;
    const g2 = (report.assignments.find(function (a) { return a.id === ids[j]; }) || {}).group;
    pairs.push({ a: ids[i], b: ids[j], group_a: g1, group_b: g2, same_group: g1 === g2, phi: r === null ? null : Math.round(r * 1000) / 1000,
                 names: scored.length });
  }
}
pairs.sort(function (x, y) { return (y.phi === null ? -2 : Math.abs(y.phi)) - (x.phi === null ? -2 : Math.abs(x.phi)); });
const threshold = TAX.correlation_audit.cross_group_alarm.threshold;
const alarms = pairs.filter(function (p) { return !p.same_group && p.phi !== null && Math.abs(p.phi) >= threshold; });

const audit = {
  schema: 'egx-correlation-audit-v1',
  generated_at: new Date().toISOString(),
  data: { session: out.asof, names: scored.length, source: 'screener.json as the engine reads it' },
  taxonomy_version: TAX.version,
  computed: {
    scope: 'the 12 conditions of the screening engine, on the names it scored this session',
    metric: 'phi coefficient between two pass/fail vectors',
    pairs: pairs.length,
    threshold: threshold,
    alarms: alarms,
    highest_pairs: pairs.slice(0, 12),
  },
  not_computed: {
    scope: 'the 46 filters and the measured indicators',
    why: TAX.correlation_audit.inputs.indicators_and_filters,
    needed: 'a per-session signal matrix: indicator id, ticker, session, signal. One row per signal, written by the measurement layer.',
    status: 'blocked on that input, not skipped',
  },
};

fs.writeFileSync(path.join(OUT, 'groups-report.json'), JSON.stringify(report, null, 1));
fs.writeFileSync(path.join(OUT, 'correlation-audit.json'), JSON.stringify(audit, null, 1));

console.log('rules %d (%d conditions, %d filters, %d indicators) → %d groups, %d ungrouped',
  report.universe.total, report.universe.conditions, report.universe.filters, report.universe.indicators,
  report.group_count, report.ungrouped_count);
console.log('largest groups: ' + report.groups.slice().sort(function (a, b) { return b.size - a.size; }).slice(0, 6)
  .map(function (g) { return g.group + '(' + g.size + ')'; }).join(' '));
console.log('correlation: %d pairs over %d names, %d cross-group alarms at |phi| >= %s',
  pairs.length, scored.length, alarms.length, threshold);
