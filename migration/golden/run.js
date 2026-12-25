#!/usr/bin/env node
/* run.js — run the golden comparison.
 *
 *   node run.js --engine legacy                                    # the self-check: must be zero differences
 *   node run.js --engine ../engine/evaluate.js --out report.json   # a candidate engine
 *
 *   --baseline DIR   where the frozen files live            (default: ../baseline)
 *   --repo DIR       the site the engine reads              (default: ../../..)
 *   --engine X       "legacy" or a path to a module exporting evaluate(repo)
 *   --out FILE       write the JSON report here
 *   --md FILE        write a short markdown report here
 *
 * Exit 0 when every check passes, 1 when any check fails, 2 when it could not run.
 * The first acceptance test is the self-check: the old code against the frozen baseline
 * has to come out identical. If it does not, the harness is wrong, not the platform.
 */
'use strict';
const fs = require('fs');
const path = require('path');
const { compare } = require('./compare');

const args = {};
process.argv.slice(2).forEach(function (a, i, arr) {
  if (a.startsWith('--')) args[a.slice(2)] = arr[i + 1] && !arr[i + 1].startsWith('--') ? arr[i + 1] : true;
});

const HERE = __dirname;
const BASELINE = path.resolve(args.baseline || path.join(HERE, '..', 'baseline'));
const REPO = path.resolve(args.repo || path.join(HERE, '..', '..'));
const ENGINE = args.engine || 'legacy';

function loadBaseline() {
  const p = path.join(BASELINE, 'legacy-results.json');
  if (!fs.existsSync(p)) { console.error('no baseline at ' + p); process.exit(2); }
  return JSON.parse(fs.readFileSync(p, 'utf8'));
}

function loadEngine() {
  if (ENGINE === 'legacy') return require('./legacy-engine');
  const p = path.resolve(ENGINE);
  if (!fs.existsSync(p)) { console.error('no engine module at ' + p); process.exit(2); }
  const m = require(p);
  if (typeof m.evaluate === 'function') return m;
  if (typeof m === 'function') return { evaluate: m };
  console.error('the engine module exports neither evaluate(repo) nor a function');
  process.exit(2);
}

const baseline = loadBaseline();
const engine = loadEngine();
let candidate;
try {
  candidate = engine.evaluate(REPO);
} catch (e) {
  console.error('the engine threw: ' + (e && e.message));
  process.exit(2);
}

const report = compare(baseline, candidate);
report.meta = { engine: ENGINE === 'legacy' ? 'legacy (the site\'s own filter-picks.js)' : ENGINE,
                repo: REPO, baseline: BASELINE, at: new Date().toISOString() };

if (args.out) fs.writeFileSync(path.resolve(args.out), JSON.stringify(report, null, 1));

const lines = [];
lines.push('# golden report');
lines.push('');
lines.push('- engine: `' + report.meta.engine + '`');
lines.push('- baseline: `' + report.meta.baseline + '`');
lines.push('- repo: `' + report.meta.repo + '`');
lines.push('');
lines.push('**' + report.summary.verdict + '** — ' + report.summary.passed + '/' + report.summary.checks + ' checks pass, ' + report.summary.failed + ' fail.');
lines.push('');
lines.push('| kind | pass | fail |');
lines.push('| --- | --- | --- |');
Object.keys(report.summary.by_kind).sort().forEach(function (k) {
  lines.push('| ' + k + ' | ' + report.summary.by_kind[k].pass + ' | ' + report.summary.by_kind[k].fail + ' |');
});
if (report.failures.length) {
  lines.push('');
  lines.push('## failures');
  report.failures.slice(0, 30).forEach(function (f) {
    const d = f.missing ? ('missing ' + JSON.stringify(f.missing.slice(0, 8)) + ' extra ' + JSON.stringify(f.extra.slice(0, 8)))
            : (f.differences ? JSON.stringify(f.differences.slice(0, 5)) : JSON.stringify(f));
    lines.push('- `' + f.id + '` (' + f.kind + '): ' + d);
  });
  if (report.failures.length > 30) lines.push('- … and ' + (report.failures.length - 30) + ' more, in the JSON report');
}
if (args.md) fs.writeFileSync(path.resolve(args.md), lines.join('\n') + '\n');
console.log(lines.join('\n'));

process.exit(report.summary.failed ? 1 : 0);
