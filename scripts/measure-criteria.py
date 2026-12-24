#!/usr/bin/env python3
"""measure-criteria.py - measure the TradingView screener criteria on this session's panel.

Produces the two inputs scripts/build-criteria.py needs:
  criteria-measure.json   {asof, universe, coverage{field: n}}   the dump
  criteria-grades.csv     criterion,grade,rule,ex5,t5,ex20,halves,hit5,n5

WHAT IS MEASURED HERE AND WHAT IS CARRIED
  The grades are recomputed from the panel every session: the same field
  reconstructions (scripts/screener-fields.py) and the same rules the measurement
  crew used on 2026-12-23, scored through scripts/indicator-backtest.py so a grade
  stays comparable with the numbers Sayed already saw.

  Coverage (how many of the vendor's 297 EGX names carry a value) is NOT ours to
  recompute: it is the vendor's own coverage, taken by the crew from the TradingView
  screener, and our panel holds 200-odd names. So coverage is carried over from the
  previous criteria.json unchanged, and the file keeps saying where it came from.

A criterion with no usable series in our data (fundamentals, ratings, membership)
simply does not appear in the grades file; build-criteria.py then keeps its previous
row and its date, and the page shows that date.

usage:
  python3 scripts/measure-criteria.py --panel /tmp/panel.csv.gz --prev criteria.json \
      --out-dump /tmp/criteria-measure.json --out-grades /tmp/criteria-grades.csv \
      [--cache /tmp/criteria-grids.npz] [--budget 90]
"""
import argparse, csv, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault('REPO', os.path.dirname(HERE))
sys.path.insert(0, HERE)


def load_module(path, name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', default='/tmp/panel.csv.gz')
    ap.add_argument('--prev', default=os.path.join(os.path.dirname(HERE), 'criteria.json'))
    ap.add_argument('--out-dump', default='/tmp/criteria-measure.json')
    ap.add_argument('--out-grades', default='/tmp/criteria-grades.csv')
    ap.add_argument('--cache', default='/tmp/criteria-grids.npz')
    ap.add_argument('--budget', type=float, default=None)
    a = ap.parse_args()

    sb = load_module(os.path.join(HERE, 'screener-backtest.py'), 'sb')
    sb.grids_for(a.panel, a.cache, budget=a.budget)
    rows_path = a.out_grades + '.rows.json'
    sb.run(a.cache, a.panel, rows_path)
    rows = json.load(open(rows_path))

    best = {}
    ORDER = {'ممتاز': 6, 'جيد جدا': 5, 'جيد': 4, 'مقبول': 3, 'ضعيف': 2, 'ضعيف جدا': 1, 'دليل غير كاف': 0}
    for r in rows:
        if r['id'].startswith('Pattern:'):
            # ten patterns, one 'Pattern' field in the catalogue: collapsing them into
            # the best pattern would make the field look better than it is, so the field
            # stays ungraded until each pattern has its own row.
            continue
        cur = best.get(r['id'])
        k = (ORDER.get(r['grade'], 0), r['ex5'] if r['ex5'] is not None else -9)
        if cur is None or k > (ORDER.get(cur['grade'], 0), cur['ex5'] if cur['ex5'] is not None else -9):
            best[r['id']] = r

    prev = json.load(open(a.prev, encoding='utf-8')) if os.path.exists(a.prev) else {'fields': [], 'universe': None}
    coverage = {f['id']: f['n'] for f in prev.get('fields', []) if f.get('n') is not None}
    # the panel's last session, from the grid metadata the measurement just wrote
    import numpy as np
    meta = json.loads(str(np.load(a.cache)['meta']))
    asof = meta['dates'][-1]

    dump = {'asof': asof, 'universe': prev.get('universe'), 'coverage': coverage,
            'coverage_source': 'vendor coverage carried from criteria.json as of %s; not recomputed from the panel'
                               % (prev.get('asof') or 'unknown')}
    json.dump(dump, open(a.out_dump, 'w'), ensure_ascii=False)

    with open(a.out_grades, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['criterion', 'grade', 'rule', 'ex5', 't5', 'ex20', 'halves', 'hit5', 'n5'])
        for cid, r in sorted(best.items()):
            halves = ''
            if r['h1_5'] is not None and r['h2_5'] is not None:
                halves = 'agree' if (r['h1_5'] > 0) == (r['h2_5'] > 0) else 'split'
            w.writerow([cid, r['grade'], r['rule'], r['ex5'], r['t5'], r['ex20'], halves, r['hit5'], r['n5']])
    print('measure: %d fields graded, %d coverage entries, asof %s -> %s + %s'
          % (len(best), len(coverage), asof, a.out_dump, a.out_grades))
    return 0


if __name__ == '__main__':
    sys.exit(main())
