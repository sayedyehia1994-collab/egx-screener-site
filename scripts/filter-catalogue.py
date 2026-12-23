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
    ap.add_argument('--min-ex', dest='min_ex', type=float, default=0.40,
                    help='a measured row whose figure is below this leaves the graded list')
    ap.add_argument('--tier2-t', dest='tier2_t', type=float, default=4.0,
                    help='tier two: figure below min-ex but t at or above this...')
    ap.add_argument('--tier2-n', dest='tier2_n', type=int, default=5000,
                    help='...and at least this many events')
    ap.add_argument('--min-events', dest='min_events', type=int, default=200,
                    help='a measured row with fewer events than this is not graded: too little to say')
    ap.add_argument('--from-weak', action='store_true',
                    help='also re-sort rows already in removed_weak into tier two')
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
    cat['counts'] = [[k, st[k]] for k in ('waiting', 'waiting_intraday', 'cannot', 'measured', 'insufficient') if k in st]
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
            # idempotent: re-filtering must not lose rows that a previous pass moved out.
            # The candidate pool is everything the catalogue still carries, wherever it sits.
            pool = list(cat['rows'])
            seen = {r['id'] for r in pool}
            for key in ('removed_weak', 'tier_two'):
                for r in (cat.get(key) or {}).get('rows') or []:
                    if r['id'] not in seen:
                        pool.append(r); seen.add(r['id'])
            held = {r['id'] for r in (cat.get('description_ports') or {}).get('rows') or []}
            pool = [r for r in pool if r['id'] not in held]
            cat['rows'] = pool
            keep2 = []
            tier2 = []
            def qualifies(f):
                t = float(f['t5']) if f.get('t5') else 0.0
                n = int(float(f['n5'])) if f.get('n5') else 0
                return t >= a.tier2_t and n >= a.tier2_n
            for r in cat['rows']:
                f = figure(r['name'])
                nev = int(float(f['n5'])) if (f and f.get('n5')) else None
                tt = float(f['t5']) if (f and f.get('t5')) else None
                if r['state'] == 'measured' and f and ((nev is not None and nev < a.min_events)
                                                       or (tt is not None and abs(tt) < 2)):
                    r['state'] = 'insufficient'
                    r['line'] = (r.get('line') or '') + ' · دليل غير كافٍ: ' + (
                        't %s' % tt if (tt is not None and abs(tt) < 2) else 'n %s' % nev)
                    keep2.append(r)
                    continue
                if r['state'] == 'measured' and f and nev is not None and nev < a.min_events:
                    weak.append(dict(r, ex5=float(f['ex5']), t5=(float(f['t5']) if f.get('t5') else None),
                                     n5=nev, removed_reason='too few events to say anything'))
                elif r['state'] == 'measured' and f and float(f['ex5']) < a.min_ex:
                    rec = dict(r, ex5=float(f['ex5']), t5=(float(f['t5']) if f.get('t5') else None),
                               n5=(int(float(f['n5'])) if f.get('n5') else None))
                    if qualifies(f):
                        rec['removed_reason'] = 'small but real: t and event count hold'
                        tier2.append(rec)
                    else:
                        rec['removed_reason'] = 'figure below the survive threshold'
                        weak.append(rec)
                else:
                    keep2.append(r)
            if a.from_weak and cat.get('removed_weak'):
                still = []
                for r in cat['removed_weak']['rows']:
                    t = r.get('t5') or 0.0
                    n = r.get('n5') or 0
                    if t >= a.tier2_t and n >= a.tier2_n:
                        r['removed_reason'] = 'small but real: t and event count hold'
                        tier2.append(r)
                    else:
                        still.append(r)
                cat['removed_weak']['rows'] = still
                cat['removed_weak']['count'] = len(still)
            cat['rows'] = keep2
            cat['removed_weak'] = {
                'why': 'measured, and the figure came in below the graded line without the evidence to sit '
                       'on the small-but-real shelf either. Kept with its figure so a re-measurement can '
                       'bring it back.',
                'min_ex': a.min_ex,
                'count': len(weak),
                'rows': weak,
            }
            # below-line group: every measured row that carries a real figure but did not clear
            # the grade. The graded list stays as it is; these sit directly under it, labelled,
            # with the figure, t, event count and window plus the line saying what kept them out.
            bl = []
            _seen_bl = set()
            for r in weak + tier2:
                if r['id'] in _seen_bl:
                    continue
                _seen_bl.add(r['id'])
                t5 = r.get('t5'); n5 = r.get('n5'); ex5 = r.get('ex5')
                strong = (t5 is not None and abs(float(t5)) >= a.tier2_t
                          and n5 is not None and int(n5) >= a.tier2_n)
                f = figure(r['name'])
                if strong:
                    why_out = ('الرقم تحت خط +0.40 · الدليل قوي (t ≥ %s و ≥ %s إشارة) فمكانه الرف تحت الخط'
                               % (a.tier2_t, format(a.tier2_n, ',')))
                else:
                    why_out = ('الرقم تحت خط +0.40 · الدليل تحت سقف الرف (t ≥ %s و ≥ %s إشارة)'
                               % (a.tier2_t, format(a.tier2_n, ',')))
                bl.append(dict(r, ex5=ex5, t5=t5, n5=n5,
                               window=(f or {}).get('window'),
                               window_start=(f or {}).get('window_start'),
                               window_end=(f or {}).get('window_end'),
                               kept_out=why_out))
            cat['below_line'] = {
                'why': 'measured rows with a real figure that did not clear the grade. Not promoted, '
                       'not hidden: the graded list stays at the top and this group sits under it, '
                       'each row readable with its figure, t, event count, window and what kept it out.',
                'label': 'متقاس تحت الخط',
                'min_ex': a.min_ex,
                'count': len(bl),
                'rows': bl,
            }
            cat['tier_two'] = {
                'why': 'a small effect with real evidence: the figure is under the graded line but the '
                       't-stat is at least %s on at least %s events. Shown below the graded list, '
                       'labelled, never mixed into it.' % (a.tier2_t, a.tier2_n),
                'label': 'أثر حقيقي بس صغير',
                'min_t': a.tier2_t,
                'min_n': a.tier2_n,
                'count': len(tier2),
                'rows': tier2,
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
