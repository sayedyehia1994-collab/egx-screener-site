#!/usr/bin/env python3
"""filter-catalogue.py - keep only stock (or instrument-agnostic) scripts in the catalogue.

Sayed works stocks only: crypto, forex, gold, futures, options and scripts whose subject
is a foreign index or a foreign ticker are not used at all.

This is a filter, not a delete. The removed rows move to catalogue.removed_instruments
with everything they carry, measurements included, so a later change of mind restores
them by moving them back. Every count the page reads is recomputed from what is left:
counts (by state), verdict_counts, category_counts and instrument_counts, and the
consensus block's catalogue_total.

USAGE
  python3 scripts/filter-catalogue.py --in indicators.json --out indicators.json
"""
import argparse, csv, json
from collections import Counter

KEEP = 'stock/agnostic'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--keep', default=KEEP)
    ap.add_argument('--results', default='', help='indicator-results.csv; enables the grade filter')
    ap.add_argument('--min-ex', dest='min_ex', type=float, default=0.20,
                    help='a measured row whose figure is below this leaves the visible list')
    a = ap.parse_args()

    doc = json.load(open(a.inp, encoding='utf-8'))
    cat = doc['catalogue']
    rows = cat['rows']
    before = len(rows)

    keep = [r for r in rows if r.get('inst', KEEP) == a.keep]
    out = [r for r in rows if r.get('inst', KEEP) != a.keep]

    cat['rows'] = keep
    cat['removed_instruments'] = {
        'why': 'Sayed works stocks only. These are kept here, measurements included, so they can be '
               'restored without re-measuring if that ever changes.',
        'count': len(out),
        'rows': out,
    }

    st = Counter(r['state'] for r in keep)
    cat['counts'] = [[k, st[k]] for k in ('waiting', 'waiting_intraday', 'cannot', 'measured') if k in st]
    vd = Counter(r['verdict'] for r in keep)
    cat['verdict_counts'] = [[k, vd[k]] for k in ('daily', 'intraday', 'cannot') if k in vd]
    cc = Counter(r['cat'] for r in keep)
    cat['category_counts'] = [[k, n] for k, n in sorted(cc.items(), key=lambda x: -x[1])]
    ic = Counter(r.get('inst', KEEP) for r in keep)
    cat['instrument_counts'] = dict(ic)

    weak = []
    if a.results:
        import os
        if os.path.exists(a.results):
            fig = {}
            for r in csv.DictReader(open(a.results, encoding='utf-8')):
                if r.get('ex5'):
                    fig[r['indicator']] = r
            # the csv carries short names ("Candle Follow-Through Reality") while the
            # catalogue row carries the long one ("... [TWC]"), so fall back to the
            # longest csv name the row name starts with
            def figure(name):
                if name in fig:
                    return fig[name]
                cands = [k for k in fig if name.startswith(k)]
                if not cands:
                    return None
                return fig[max(cands, key=len)]
            keep2 = []
            for r in cat['rows']:
                f = figure(r['name'])
                if r['state'] == 'measured' and f and float(f['ex5']) < a.min_ex:
                    weak.append(dict(r, ex5=float(f['ex5']), t5=(float(f['t5']) if f.get('t5') else None),
                                     removed_reason='figure below the survive threshold'))
                else:
                    keep2.append(r)
            cat['rows'] = keep2
            cat['removed_weak'] = {
                'why': 'measured, and the figure came in below +0.20 (ضعيف or ضعيف جدا). Removed from the '
                       'visible list, kept with its figure so a re-measurement can bring it back.',
                'min_ex': a.min_ex,
                'count': len(weak),
                'rows': weak,
            }
            st = Counter(r['state'] for r in cat['rows'])
            cat['counts'] = [[k, st[k]] for k in ('waiting', 'waiting_intraday', 'cannot', 'measured') if k in st]

    cons = doc.get('consensus') or {}
    if cons:
        cons['catalogue_total'] = len(cat['rows'])

    json.dump(doc, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

    print('rows %d -> %d (removed %d)' % (before, len(keep), len(out)))
    print('removed by instrument:', dict(Counter(r.get('inst') for r in out)))
    print('counts', cat['counts'])
    print('verdicts', cat['verdict_counts'])
    print('instruments left', cat['instrument_counts'])
    print('weak removed', len(weak), [w['name'][:40] for w in weak])
    print('final rows', len(cat['rows']), 'counts', cat['counts'])
    print('consensus catalogue_total', cons.get('catalogue_total'))


if __name__ == '__main__':
    main()
