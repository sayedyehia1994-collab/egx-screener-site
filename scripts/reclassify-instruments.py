#!/usr/bin/env python3
"""reclassify-instruments.py - move catalogue rows back to stock when the subject is not an instrument.

The first classifier keyed on the example instrument in each script's description ("Bitcoin
daily", "Gold, 4-hour", "NQ"), which put a MACD, a trendline rule and a market-regime map in
the gold, crypto and futures buckets. The rule from the user is stocks only, and what that
means is the subject the script measures, not the symbol the author happened to chart.

This moves named rows to stock/agnostic and records the move under catalogue.reclassified
so the decision is visible and reversible in the same shape as the other removals.

USAGE
  python3 scripts/reclassify-instruments.py --in indicators.json --out indicators.json \
      --ids id1,id2,... --reason "..."
"""
import argparse, json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--ids', required=True, help='comma separated catalogue ids')
    ap.add_argument('--reason', required=True)
    a = ap.parse_args()

    ids = [x.strip() for x in a.ids.split(',') if x.strip()]
    doc = json.load(open(a.inp, encoding='utf-8'))
    cat = doc['catalogue']
    by_id = {r['id']: r for r in cat['rows']}
    moved = []
    for i in ids:
        r = by_id.get(i)
        if not r:
            print('missing in rows:', i)
            continue
        moved.append({'id': i, 'name': r['name'], 'from': r.get('inst'), 'to': 'stock/agnostic',
                      'state': r.get('state')})
        r['inst'] = 'stock/agnostic'
    cat.setdefault('reclassified', {'why': a.reason, 'count': 0, 'rows': []})
    cat['reclassified']['rows'].extend(moved)
    cat['reclassified']['count'] = len(cat['reclassified']['rows'])
    json.dump(doc, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('moved', len(moved), 'of', len(ids))
    for m in moved:
        print('  %-10s %-12s -> stock  %s' % (m['id'], m['from'], m['name'][:55]))


if __name__ == '__main__':
    main()
