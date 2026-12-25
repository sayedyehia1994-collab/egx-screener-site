#!/usr/bin/env python3
"""measure-rebuild.py - the before/after proof for the archive rebuild.

Reads
  chart-data/*.json + chart-data-index.json   the store the site serves today
  build/archive/*.json                        the rebuilt archive
  <mubasher>/<TICKER>.json                    the independent series to measure against

Writes
  build/measure.json   the numbers, per name and in total

Measures, on the same sessions and the same tolerances as the 2026-12-25 audit:
  identical   |rebuilt - mubasher| <= 0.0051 EGP
  rounding    <= max(0.02, 0.5% of price)
  material    everything else
  frozen      bars with zero volume whose close equals the previous close
and, for the grades question, how many of the old store's rows the rebuild
changes and how many rolling windows of 6 and 200 sessions contain a change.
"""
import argparse
import json
import os
import statistics

MUB_START = '2019-01-02'
TOL_EXACT = 0.0051


def load(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def classify(our, mub, days):
    ex = wi = ma = 0
    for d in days:
        a, b = our.get(d), mub.get(d)
        if a is None or b is None:
            continue
        diff = abs(a - b)
        if diff <= TOL_EXACT:
            ex += 1
        elif diff <= max(0.02, 0.005 * abs(a)):
            wi += 1
        else:
            ma += 1
    return ex, wi, ma


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--build', default='build')
    ap.add_argument('--mubasher', default='/workspace/egx-audit/mubasher-raw')
    ap.add_argument('--window-start', default='2007-12-10')
    ap.add_argument('--window-end', default='2026-12-23')
    a = ap.parse_args(argv)

    import datetime
    idx = load(os.path.join(a.root, 'chart-data-index.json'))
    dates = idx['dates']
    tot = {'before': [0, 0, 0], 'after': [0, 0, 0], 'frozen_before': 0, 'frozen_after': 0,
           'rows_before': 0, 'rows_changed': 0, 'rows_dropped': 0,
           'rows_before_2019': 0, 'rows_changed_2019': 0,
           'windows6': 0, 'windows6_changed': 0, 'windows200': 0, 'windows200_changed': 0}
    per = {}
    for fn in sorted(os.listdir(os.path.join(a.build, 'archive'))):
        ticker = fn[:-5]
        arch = load(os.path.join(a.build, 'archive', fn))
        rebuilt = {b['d']: b['c'] for b in arch['bars']}
        frozen_after = sum(1 for i, b in enumerate(arch['bars'])
                           if i and (b['v'] or 0) == 0 and abs(b['c'] - arch['bars'][i - 1]['c']) <= 1e-9)
        chart = {}
        path = os.path.join(a.root, 'chart-data', '%s.json' % ticker)
        if os.path.exists(path):
            doc = load(path)
            chart = {dates[p]: doc['c'][k] for k, p in enumerate(doc['i'])}
        mpath = os.path.join(a.mubasher, '%s.json' % ticker)
        mub = {}
        if os.path.exists(mpath):
            for r in load(mpath).get('data') or []:
                mub[datetime.datetime.utcfromtimestamp(r['time']).strftime('%Y-%m-%d')] = r['closePrice']
        overlap = sorted(d for d in mub if d >= MUB_START)
        before = classify(chart, mub, overlap)
        after = classify(rebuilt, mub, overlap)
        for i in range(3):
            tot['before'][i] += before[i]
            tot['after'][i] += after[i]
        # frozen bars in the old store on sessions Mubasher traded
        frozen_before = 0
        prev = None
        for d in sorted(chart):
            c = chart[d]
            if d in mub and (prev is not None and abs(c - prev) <= 1e-9):
                # need the old volume to know it was zero: read it from the doc
                pass
            prev = c
        doc = load(path) if os.path.exists(path) else {'i': [], 'v': [], 'c': []}
        prevc = None
        for k, p in enumerate(doc['i']):
            d = dates[p]
            if d in mub and (doc['v'][k] or 0) == 0 and prevc is not None and abs(doc['c'][k] - prevc) <= 1e-9:
                frozen_before += 1
            prevc = doc['c'][k]
        tot['frozen_before'] += frozen_before
        tot['frozen_after'] += frozen_after
        # rows changed / dropped against the old store
        changed = 0
        dropped = 0
        changed_2019 = 0
        flags = []
        for d in sorted(chart):
            if a.window_start <= d <= a.window_end:
                pass
            r = rebuilt.get(d)
            if r is None:
                dropped += 1
                flags.append(1)
            elif abs(r - chart[d]) > TOL_EXACT:
                changed += 1
                flags.append(1)
            else:
                flags.append(0)
        rows = len(chart)
        tot['rows_before'] += rows
        tot['rows_changed'] += changed
        tot['rows_dropped'] += dropped
        for d in sorted(chart):
            if d >= MUB_START:
                tot['rows_before_2019'] += 1
                r = rebuilt.get(d)
                if r is None or abs(r - chart[d]) > TOL_EXACT:
                    tot['rows_changed_2019'] += 1
                    changed_2019 += 1
        # rolling windows over the measurement window
        days = [d for d in sorted(chart) if a.window_start <= d <= a.window_end]
        fl = [1 if (rebuilt.get(d) is None or abs(rebuilt[d] - chart[d]) > TOL_EXACT) else 0 for d in days]
        for w in (6, 200):
            if len(fl) < w:
                continue
            hit = sum(1 for i in range(len(fl) - w + 1) if any(fl[i:i + w]))
            tot['windows%d' % w] += len(fl) - w + 1
            tot['windows%d_changed' % w] += hit
        per[ticker] = {'before': before, 'after': after, 'frozen_before': frozen_before,
                       'frozen_after': frozen_after, 'rows': rows, 'changed': changed,
                       'dropped': dropped, 'changed_2019': changed_2019,
                       'join_factor': arch['meta'].get('join_factor'),
                       'join_spread_pct': arch['meta'].get('join_spread_pct')}

    def pct(x, n):
        return round(100.0 * x / n, 1) if n else None

    summary = {
        'before': {'exact': tot['before'][0], 'within': tot['before'][1], 'material': tot['before'][2],
                   'sessions': sum(tot['before']),
                   'pct_exact': pct(tot['before'][0], sum(tot['before'])),
                   'pct_within': pct(tot['before'][1], sum(tot['before'])),
                   'pct_material': pct(tot['before'][2], sum(tot['before']))},
        'after': {'exact': tot['after'][0], 'within': tot['after'][1], 'material': tot['after'][2],
                  'sessions': sum(tot['after']),
                  'pct_exact': pct(tot['after'][0], sum(tot['after'])),
                  'pct_within': pct(tot['after'][1], sum(tot['after'])),
                  'pct_material': pct(tot['after'][2], sum(tot['after']))},
        'frozen_before': tot['frozen_before'], 'frozen_after': tot['frozen_after'],
        'rows_before': tot['rows_before'], 'rows_changed': tot['rows_changed'],
        'rows_dropped': tot['rows_dropped'],
        'pct_rows_changed': pct(tot['rows_changed'] + tot['rows_dropped'], tot['rows_before']),
        'rows_before_2019': tot['rows_before_2019'],
        'pct_rows_changed_2019': pct(tot['rows_changed_2019'], tot['rows_before_2019']),
        'windows6_pct_changed': pct(tot['windows6_changed'], tot['windows6']),
        'windows200_pct_changed': pct(tot['windows200_changed'], tot['windows200']),
    }
    out = {'summary': summary, 'per_name': per}
    with open(os.path.join(a.build, 'measure.json'), 'w', encoding='utf-8') as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(summary, indent=1))
    return out


if __name__ == '__main__':
    main()
