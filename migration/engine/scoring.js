/* scoring.js — the v2 score: a fixed cap per concept, shared by the rules inside it.
 *
 *   node scoring.js --repo /path/to/egx-screener-site --out .
 *
 * The rule, decided on 2026-12-25:
 *   - 100 points in total, split equally between the concepts that have at least one member.
 *   - a concept's points are shared by its members by count, so one concept cannot outvote the
 *     rest no matter how many rules it holds.
 *   - a rule with no concept scores nothing. Not "neutral": zero. If nobody knows what it
 *     measures, it does not move a ranking.
 *   - a member is worth cap / members-of-its-concept. Grouping inside a concept therefore
 *     changes nothing in the arithmetic (group share / group size = cap / concept size); it
 *     exists for the correlation audit and for reading the screen, and this file says so
 *     rather than pretending otherwise.
 *
 * It writes weights.json (the numbers this taxonomy version produces) and before-after.json
 * (the old order against the new one, name by name). Nothing is applied to the platform.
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
const HERE = __dirname;

const TAX = JSON.parse(fs.readFileSync(path.join(HERE, 'overlap-groups.json'), 'utf8'));
const GROUPS = JSON.parse(fs.readFileSync(path.join(OUT, 'groups-report.json'), 'utf8'));
const { evaluate } = require('./engine.js');

const TOTAL = 100;

/* ---------- concept sizes, from the taxonomy, not from the data ---------- */
const conceptMembers = {}, conceptLabel = {};
TAX.concepts.forEach(function (c) { conceptMembers[c.id] = 0; conceptLabel[c.id] = c.label; });
GROUPS.assignments.forEach(function (a) { if (a.concept) conceptMembers[a.concept]++; });
const liveConcepts = Object.keys(conceptMembers).filter(function (k) { return conceptMembers[k] > 0; });
const capPerConcept = TOTAL / liveConcepts.length;
const weights = {};
liveConcepts.forEach(function (k) {
  weights[k] = { concept: k, label: conceptLabel[k], members: conceptMembers[k],
                 cap: Math.round(capPerConcept * 1000) / 1000,
                 per_member: Math.round((capPerConcept / conceptMembers[k]) * 10000) / 10000,
                 evidence_weight: null,
                 weight_source: 'structural_placeholder' };
});

const weightsDoc = {
  schema: 'egx-scoring-weights-v1',
  generated_at: new Date().toISOString(),
  taxonomy_version: TAX.version,
  total_points: TOTAL,
  concepts_with_members: liveConcepts.length,
  cap_per_concept: Math.round(capPerConcept * 1000) / 1000,
  weights: weights,
  weight_source: 'structural_placeholder',
  weight_source_note: 'the per-concept weight is a placeholder, not a measurement: the concepts share the 100 points equally and the rules inside a concept carry their measured grade weight. The real weight of a concept is how much it predicts, and that number arrives with the signal matrix from the measurement layer. Each concept carries evidence_weight: null until then, so the real number drops into a place that already exists instead of a rebuild.',
  inside_concept: 'grade weight (criteria.json `g` -> the weight map), capped by the concept cap',
  unclassified: { weight: 0, count: GROUPS.ungrouped_count,
                  note: 'a rule with no concept scores nothing until it is classified; the classification change is a new taxonomy version with a reason' },
  derived_from: 'overlap-groups.json (the decision) + groups-report.json (the assignments). Neither is changed here.',
};

/* ---------- the score ---------- */
const out = evaluate(REPO);
const scored = out.indicators_tab.rows;
const idToConcept = {};
GROUPS.assignments.forEach(function (a) { if (a.concept) idToConcept[a.id] = a.concept; });

function scoreOf(row) {
  const byConcept = {};
  row.conditions.forEach(function (c) {
    const concept = idToConcept[c.id];
    if (!concept) return;                       /* unclassified: zero */
    if (!c.passed) return;
    byConcept[concept] = (byConcept[concept] || 0) + weights[concept].per_member;
  });
  let total = 0;
  const detail = {};
  Object.keys(byConcept).forEach(function (k) {
    const capped = Math.min(byConcept[k], weights[k].cap);
    detail[k] = { raw: Math.round(byConcept[k] * 1000) / 1000, capped: Math.round(capped * 1000) / 1000,
                  capped_hit: byConcept[k] > weights[k].cap };
    total += capped;
  });
  return { score: Math.round(total * 100) / 100, by_concept: detail };
}

/* the applied scheme (decided 2026-12-25): the concept cap, with the grade weight inside it */
const ranked = scored.map(function (r) {
  const byC = {};
  r.conditions.forEach(function (c) {
    const k = idToConcept[c.id];
    if (!k || !c.passed) return;
    byC[k] = (byC[k] || 0) + (c.weight || 0);
  });
  const detail = {};
  let total = 0;
  Object.keys(byC).forEach(function (k) {
    const capped = Math.min(byC[k], weights[k].cap);
    detail[k] = { raw: Math.round(byC[k] * 1000) / 1000, capped: Math.round(capped * 1000) / 1000,
                  capped_hit: byC[k] > weights[k].cap };
    total += capped;
  });
  return { ticker: r.ticker, score: Math.round(total * 100) / 100, by_concept: detail,
           passed_count: r.passed_count, legacy_score: r.score, in_list_legacy: r.in_list,
           strength_level: r.strength_level };
});
ranked.sort(function (a, b) {
  if (b.score !== a.score) return b.score - a.score;
  if (b.passed_count !== a.passed_count) return b.passed_count - a.passed_count;
  return a.ticker < b.ticker ? -1 : (a.ticker > b.ticker ? 1 : 0);
});
ranked.forEach(function (r, i) { r.rank_v2 = i + 1; });

/* ---------- the sensitivity table: the same cap, three rules for what a rule is worth ---------- */
function rankUnder(scheme) {
  const rows = scored.map(function (r) {
    const byC = {};
    r.conditions.forEach(function (c) {
      const k = idToConcept[c.id];
      if (!k || !c.passed) return;
      let w;
      if (scheme === 'per_member') w = weights[k].per_member;
      else if (scheme === 'equal_per_rule') w = 1;
      else w = (c.weight || 0);
      byC[k] = (byC[k] || 0) + w;
    });
    let t = 0;
    Object.keys(byC).forEach(function (k) { t += Math.min(byC[k], weights[k].cap); });
    return { ticker: r.ticker, score: Math.round(t * 100) / 100, passed_count: r.passed_count };
  });
  rows.sort(function (a, b) {
    if (b.score !== a.score) return b.score - a.score;
    if (b.passed_count !== a.passed_count) return b.passed_count - a.passed_count;
    return a.ticker < b.ticker ? -1 : (a.ticker > b.ticker ? 1 : 0);
  });
  rows.forEach(function (r, i) { r.rank = i + 1; });
  return rows;
}
const SENS = { per_member: rankUnder('per_member'), equal_per_rule: rankUnder('equal_per_rule'), grade: rankUnder('grade') };
const sensRanks = {};
Object.keys(SENS).forEach(function (k) { sensRanks[k] = {}; SENS[k].forEach(function (r) { sensRanks[k][r.ticker] = r.rank; }); });
function movedBetween(a, b) { return Object.keys(sensRanks[a]).filter(function (t) { return sensRanks[a][t] !== sensRanks[b][t]; }).length; }
const sensitivity = {
  schema: 'egx-scoring-sensitivity-v1',
  generated_at: new Date().toISOString(),
  question: 'does the ranking depend on which weight rule we picked?',
  names: scored.length,
  schemes: {
    per_member: { what: 'the concept cap split by member count (the first rule)', top8: SENS.per_member.slice(0, 8).map(function (r) { return r.ticker; }) },
    equal_per_rule: { what: 'every rule inside a concept worth 1, capped per concept', top8: SENS.equal_per_rule.slice(0, 8).map(function (r) { return r.ticker; }) },
    grade: { what: 'the rule keeps its measured grade weight, capped per concept (applied)', top8: SENS.grade.slice(0, 8).map(function (r) { return r.ticker; }) }
  },
  moved: {
    per_member_vs_grade: movedBetween('per_member', 'grade'),
    equal_per_rule_vs_grade: movedBetween('equal_per_rule', 'grade'),
    per_member_vs_equal_per_rule: movedBetween('per_member', 'equal_per_rule')
  },
  verdict: 'the ranking is sensitive to the weight rule: ' + movedBetween('per_member', 'grade') + ' of ' + scored.length
           + ' names sit in a different position between the member-count split and the grade weight. The order is not a property of the data, it is a property of the rule, which is why the rule is written down and versioned.',
  ranks: sensRanks
};
fs.writeFileSync(path.join(OUT, 'sensitivity.json'), JSON.stringify(sensitivity, null, 1));

/* ---------- the before/after ---------- */
const baseline = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'baseline', 'legacy-results.json'), 'utf8'));
const oldTab = baseline.indicators_tab.rows.slice().sort(function (a, b) { return a.rank - b.rank; });
/* ---------- option C: the same cap, but the grade weight still decides inside it ---------- */
const gradedC = scored.map(function (r) {
  const byC = {};
  r.conditions.forEach(function (c) {
    const k = idToConcept[c.id];
    if (!k || !c.passed) return;
    byC[k] = (byC[k] || 0) + (c.weight || 0);
  });
  let t = 0;
  Object.keys(byC).forEach(function (k) { t += Math.min(byC[k], weights[k].cap); });
  return { ticker: r.ticker, score: Math.round(t * 100) / 100, passed_count: r.passed_count, in_list_legacy: r.in_list };
});
gradedC.sort(function (a, b) {
  if (b.score !== a.score) return b.score - a.score;
  if (b.passed_count !== a.passed_count) return b.passed_count - a.passed_count;
  return a.ticker < b.ticker ? -1 : (a.ticker > b.ticker ? 1 : 0);
});
gradedC.forEach(function (r, i) { r.rank = i + 1; });
const oldRankC = {};
oldTab.forEach(function (r) { oldRankC[r.ticker] = r.rank; });

const oldRank = {}; oldTab.forEach(function (r) { oldRank[r.ticker] = r.rank; });
const newRank = {}; ranked.forEach(function (r) { newRank[r.ticker] = r.rank_v2; });

const moved = ranked.filter(function (r) { return oldRank[r.ticker] !== r.rank_v2; })
  .map(function (r) {
    const top = Object.keys(r.by_concept).sort(function (a, b) { return r.by_concept[b].capped - r.by_concept[a].capped; })[0];
    return { ticker: r.ticker, old_rank: oldRank[r.ticker], new_rank: r.rank_v2,
             delta: oldRank[r.ticker] - r.rank_v2,
             score_v2: r.score, score_legacy: r.legacy_score,
             raised_by: top ? { concept: top, label: weights[top].label, points: r.by_concept[top].capped } : null };
  })
  .sort(function (a, b) { return Math.abs(b.delta) - Math.abs(a.delta); });

const oldHome = baseline.home_screen.rows.slice().sort(function (a, b) { return a.rank - b.rank; });
const newHomeScoreFirst = oldHome.map(function (r) {
  const s = ranked.find(function (x) { return x.ticker === r.ticker; });
  return { ticker: r.ticker, old_rank: r.rank, score_v2: s ? s.score : null, passed_count: s ? s.passed_count : null,
           by_concept: s ? s.by_concept : {} };
}).sort(function (a, b) {
  if (b.score_v2 !== a.score_v2) return b.score_v2 - a.score_v2;
  if (b.passed_count !== a.passed_count) return b.passed_count - a.passed_count;
  return a.ticker < b.ticker ? -1 : 1;
});
newHomeScoreFirst.forEach(function (r, i) { r.new_rank = i + 1; });
const sectionOf = {};
oldHome.forEach(function (r) { sectionOf[r.ticker] = r.section; });
const newHomeSectionFirst = newHomeScoreFirst.slice().sort(function (a, b) {
  const sa = sectionOf[a.ticker] === 'section1' ? 0 : 1, sb = sectionOf[b.ticker] === 'section1' ? 0 : 1;
  if (sa !== sb) return sa - sb;
  if (b.score_v2 !== a.score_v2) return b.score_v2 - a.score_v2;
  if (b.passed_count !== a.passed_count) return b.passed_count - a.passed_count;
  return a.ticker < b.ticker ? -1 : 1;
});
newHomeSectionFirst.forEach(function (r, i) { r.rank_section_first = i + 1; });
const newHome = newHomeSectionFirst;

const beforeAfter = {
  schema: 'egx-before-after-v1',
  generated_at: new Date().toISOString(),
  session: baseline.asof,
  data: 'the same session and the same 245 scored names as the frozen baseline',
  applied_to_platform: false,
  decided: { home_order: 'option A - section first, then the score (2026-12-25)', scoring: 'option C - concept cap with the grade weight inside (2026-12-25)', selection: 'unchanged: the count cut, 10 of 12 (2026-12-25)' },
  decision_needed: 'Sayed approves the ordering (and any membership change) before anything on the platform moves',
  scoring: { total_points: TOTAL, cap_per_concept: weightsDoc.cap_per_concept, concepts_with_members: liveConcepts.length,
             unclassified_weight: 0, taxonomy_version: TAX.version },
  membership: {
    home: { old: oldHome.length, new: oldHome.length, entered: [], left: [],
            note: 'the home list membership comes from filters-shortlist.json and is untouched by scoring: same names, different order' },
    indicators_tab: { old: baseline.indicators_tab.list.length, new: ranked.filter(function (r) { return r.in_list_legacy; }).length,
                      entered: [], left: [],
                      note: 'the published list is still cut on how many conditions a name passes, exactly as before. Scoring changes the order, not who is on it. A score-based cut is shown as an option below and is NOT applied.' },
  },
  home: {
    old_order: oldHome.map(function (r) { return r.ticker; }),
    option_a_section_first: { order: newHomeSectionFirst.map(function (r) { return r.ticker; }),
      rule: 'section 1 first, then the score inside each section — keeps the confirmed-breakout block where it is',
      moved: newHomeSectionFirst.filter(function (r) { return r.old_rank !== r.rank_section_first; }).length },
    option_b_score_first: { order: newHomeScoreFirst.map(function (r) { return r.ticker; }),
      rule: 'the score alone decides the order, sections become labels — this moves AMPI, the only confirmed breakout, off the top',
      moved: newHomeScoreFirst.filter(function (r) { return r.old_rank !== r.new_rank; }).length },
    rows: newHomeScoreFirst.map(function (r) {
      const top = Object.keys(r.by_concept).sort(function (a, b) { return r.by_concept[b].capped - r.by_concept[a].capped; })[0];
      return { ticker: r.ticker, section: sectionOf[r.ticker], old_rank: r.old_rank,
               rank_option_a: r.rank_section_first, rank_option_b: r.new_rank,
               score_v2: r.score_v2, passed_count: r.passed_count,
               raised_by: top ? { concept: top, label: weights[top].label, points: r.by_concept[top].capped } : null,
               by_concept: r.by_concept };
    }),
  },
  indicators_tab: {
    old_order: oldTab.map(function (r) { return r.ticker; }),
    new_order: ranked.map(function (r) { return r.ticker; }),
    moved_count: moved.length,
    moved: moved,
    option_c_grade_weights_inside_cap: {
      rule: 'the same fixed cap per concept, but inside it the rule keeps its measured grade weight — the cap stops one concept dominating, the grade keeps the evidence',
      order: gradedC.map(function (r) { return r.ticker; }),
      top8: gradedC.slice(0, 8).map(function (r) { return { ticker: r.ticker, score: r.score }; }),
      moved_count: gradedC.filter(function (r) { return oldRankC[r.ticker] !== r.rank; }).length,
    },
  },
  option_score_cut: {
    applied: false,
    rule: 'publish the first 15 names by score instead of cutting on the count of conditions',
    today_list_size: baseline.indicators_tab.list.length,
    would_enter: ranked.slice(0, 15).filter(function (r) { return !r.in_list_legacy; }).map(function (r) { return r.ticker; }),
    would_leave: ranked.filter(function (r) { return r.in_list_legacy; }).slice(15).map(function (r) { return r.ticker; }),
    note: 'a change to who appears, so it is an option for Sayed and not a default',
  },
  ceiling: (function () {
    const evaluable = {};
    scored[0].conditions.forEach(function (c) { const k = idToConcept[c.id]; if (k) evaluable[k] = 1; });
    const n = Object.keys(evaluable).length;
    return {
      concepts_scored_today: n,
      concepts_in_taxonomy: liveConcepts.length,
      max_points_today: Math.round(n * capPerConcept * 100) / 100,
      max_points_when_all_online: TOTAL,
      note: 'only the 12 conditions carry a per-name signal today, so ' + n + ' of ' + liveConcepts.length
            + ' concepts can score and the ceiling is ' + (Math.round(n * capPerConcept * 100) / 100)
            + ' of 100. The cap per concept is fixed by the taxonomy, so bringing the filters and indicators online raises the ceiling without moving any weight.',
      concepts: Object.keys(evaluable).sort(),
    };
  })(),
  singleton_concepts: (function () {
    const single = liveConcepts.filter(function (k) { return weights[k].members === 1; });
    return {
      concepts: single.map(function (k) { return { concept: k, members: 1, per_member: weights[k].per_member, cap: weights[k].cap }; }),
      effect: 'a concept with one member gives that member the whole cap: one passing rule is worth '
              + (single.length ? weights[single[0]].per_member.toFixed(2) : '?')
              + ' points, against ' + (weights.trend ? weights.trend.per_member.toFixed(4) : '?')
              + ' for one trend rule. This follows the fixed-cap rule as decided; it is the one place where the rule can be lifted by a single indicator. Flagged for a decision, not changed here.',
    };
  })(),
};

fs.writeFileSync(path.join(OUT, 'weights.json'), JSON.stringify(weightsDoc, null, 1));
fs.writeFileSync(path.join(OUT, 'before-after.json'), JSON.stringify(beforeAfter, null, 1));

const top = ranked.slice(0, 8).map(function (r) { return r.ticker + ' ' + r.score; }).join(' · ');
console.log('concepts with members: ' + liveConcepts.length + ', cap ' + capPerConcept.toFixed(2) + ' each, per-member weights written');
console.log('v2 top: ' + top);
console.log('moved: %d of %d names changed position; home %d of %d', moved.length, ranked.length,
  newHome.filter(function (r) { return r.old_rank !== r.new_rank; }).length, newHome.length);
console.log('score-cut option would enter %s / leave %s',
  JSON.stringify(beforeAfter.option_score_cut.would_enter), JSON.stringify(beforeAfter.option_score_cut.would_leave));
