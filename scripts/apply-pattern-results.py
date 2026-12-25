#!/usr/bin/env python3
"""apply-pattern-results.py - write a fresh measurement back onto the 91 pattern rows.

Input is what scripts/indicator-backtest.py writes when it is given the pattern rule
modules (scripts/pattern-rules*.py). For every row whose rid the harness measured:

  n, ex5, t5, ex20, t20, hit, med, h1, h2   <- the fresh numbers
  verdict                                    <- recomputed by the written rule, in order:
                                                |t5| < 2  -> «مش مقاس»
                                                else by ex5: >=1.00 ممتاز · >=0.60 جيد جدًا
                                                             >=0.40 جيد · >=0.20 مقبول · else مرفوض
  small_sample                               <- n < 30
  measured_at, panel_sha256                  <- what it was measured on

A row the harness could not measure keeps its old numbers and says why. Nothing is
invented and no grade is set by hand: the rule is the one in scripts/MEASURE.md §7.

USAGE
  python3 scripts/apply-pattern-results.py --measured res.json --out patterns.json \
      --asof 2026-12-25 --panel-sha <sha256 of the panel file>
"""
import argparse
import json


def grade(t5, ex5):
    if t5 is None:
        return 'مش مقاس'
    if abs(float(t5)) < 2:
        return 'مش مقاس'
    if ex5 is None:
        return 'مش مقاس'
    v = float(ex5)
    if v >= 1.00:
        return 'ممتاز'
    if v >= 0.60:
        return 'جيد جدًا'
    if v >= 0.40:
        return 'جيد'
    if v >= 0.20:
        return 'مقبول'
    return 'مرفوض'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--patterns', default='patterns.json')
    ap.add_argument('--measured', required=True)
    ap.add_argument('--out', default='patterns.json')
    ap.add_argument('--asof', required=True)
    ap.add_argument('--panel-sha', required=True)
    ap.add_argument('--note', default='')
    a = ap.parse_args(argv)

    doc = json.load(open(a.patterns, encoding='utf-8'))
    measured = json.load(open(a.measured, encoding='utf-8'))
    measured.pop('_meta', None)
    changed = 0
    graded = 0
    for row in doc['rows']:
        m = measured.get(row.get('rid'))
        if not m:
            row['why'] = row.get('why') or 'مفيش قياس جديد — القاعدة مش في الريبو'
            continue
        s5 = (m.get('stats') or {}).get('5') or {}
        s20 = (m.get('stats') or {}).get('20') or {}
        if s5.get('n') is None:
            row['why'] = 'القاعدة موجودة بس القياس مطلعش نتيجة على البانل'
            continue
        row['n'] = s5.get('n')
        # a rule can come back with n but no t (every window identical), and None is a
        # measurement we do not have, not a zero: round() on it kills the whole run.
        row['ex5'] = round(s5['ex'], 3) if s5.get('ex') is not None else None
        row['t5'] = round(s5['t'], 2) if s5.get('t') is not None else None
        row['hit'] = round(s5.get('hit', 0), 3) if s5.get('hit') is not None else None
        row['med'] = round(s5.get('med', 0), 3) if s5.get('med') is not None else None
        if s5.get('h1') is not None:
            row['h1'] = round(s5['h1'], 3)
        if s5.get('h2') is not None:
            row['h2'] = round(s5['h2'], 3)
        if s20.get('ex') is not None:
            row['ex20'] = round(s20['ex'], 3)
        if s20.get('t') is not None:
            row['t20'] = round(s20['t'], 2)
        row['verdict'] = grade(row['t5'], row['ex5'])
        row['small_sample'] = bool(row['n'] is not None and row['n'] < 30)
        row['measured_at'] = a.asof
        row['panel_sha256'] = a.panel_sha
        if a.note:
            row['note'] = a.note
        row.pop('why', None)
        changed += 1
        if row['verdict'] != 'مش مقاس':
            graded += 1

    doc['measurement'] = {'measured_at': a.asof, 'panel_sha256': a.panel_sha,
                          'rows_measured': changed, 'rows_graded': graded,
                          'source': 'scripts/apply-pattern-results.py over the archive panel'}
    doc['asof'] = a.asof
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
    print('patterns: %d rows measured, %d graded, %d left as they were'
          % (changed, graded, len(doc['rows']) - changed))


if __name__ == '__main__':
    main()
