#!/usr/bin/env python3
"""append-remeasure-rows.py - put a re-measurement into scripts/indicator-results.csv.

docs/ADD-INDICATOR.md: a label that already has a 20y row is not replaced, the new row is
appended, and `fig()` in refresh-signals.py takes the last row for that label. So a
re-measurement supersedes the earlier figure without deleting the record of it.

Input: one or more result files written by scripts/indicator-backtest.py, plus
scripts/re-measure-labels.json, which says which card each measured key belongs to and
under which label the CSV knows it.

  python3 scripts/append-remeasure-rows.py --labels scripts/re-measure-labels.json \
      --results /tmp/bt-*.json --csv scripts/indicator-results.csv --asof 2026-12-25
"""
import argparse
import csv
import glob
import json
import os

COLS = ['indicator', 'window', 'window_start', 'window_end', 'sessions', 'events',
        'ex5', 't5', 'h1_5', 'h2_5', 'ex10', 't10', 'h1_10', 'h2_10',
        'ex20', 't20', 'h1_20', 'h2_20', 'n5', 'n10', 'n20', 'med5', 'hit5',
        'clip', 'note', 'share', 't1', 't2', 't3', 'stopped', 'windows', 'measured_at']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--labels', default='scripts/re-measure-labels.json')
    ap.add_argument('--results', nargs='+', required=True)
    ap.add_argument('--csv', default='scripts/indicator-results.csv')
    ap.add_argument('--asof', required=True)
    ap.add_argument('--note', default='')
    a = ap.parse_args()

    doc = json.load(open(a.labels, encoding='utf-8'))
    key_to_label = {}
    for r in doc['cards']:
        if r.get('key'):
            key_to_label[r['key']] = (r['card'], r['label'])

    R, meta = {}, {}
    for path in a.results:
        for p in glob.glob(path):
            d = json.load(open(p, encoding='utf-8'))
            meta = meta or (d.get('_meta') or {})
            for k, v in d.items():
                if k.startswith('_'):
                    continue
                if isinstance(v, dict) and v.get('kind') == 'signal':
                    R[k] = v

    rows = list(csv.DictReader(open(a.csv, encoding='utf-8')))
    appended, skipped = [], []
    for key, val in R.items():
        hit = key_to_label.get(key)
        if not hit:
            skipped.append(key)
            continue
        card, label = hit
        st = val['stats']
        s5, s10, s20 = st.get('5') or {}, st.get('10') or {}, st.get('20') or {}
        rec = {k: '' for k in COLS}
        rec.update({'indicator': label, 'window': '20y',
                    'window_start': meta.get('window_start', ''),
                    'window_end': meta.get('window_end', ''),
                    'sessions': meta.get('sessions', ''),
                    'events': s5.get('n'), 'ex5': s5.get('ex'), 't5': s5.get('t'),
                    'h1_5': s5.get('h1'), 'h2_5': s5.get('h2'),
                    'ex10': s10.get('ex'), 't10': s10.get('t'),
                    'ex20': s20.get('ex'), 't20': s20.get('t'),
                    'n5': s5.get('n'), 'n10': s10.get('n'), 'n20': s20.get('n'),
                    'med5': s5.get('med'), 'hit5': s5.get('hit'),
                    'clip': meta.get('clip', ''),
                    'note': a.note or 're-measured on the archive panel',
                    'measured_at': a.asof})
        rows.append(rec)
        appended.append((card, label, s5.get('n'), s5.get('ex'), s5.get('t')))

    with open(a.csv, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, '') for k in COLS})

    for card, label, n, ex, t in appended:
        print('%-10s %-46s n %s · ex5 %s · t %s' % (card, label[:46], n, ex, t))
    print('appended %d rows · %d measured keys not on a card (ignored)' % (len(appended), len(skipped)))
    if skipped:
        print('ignored:', ', '.join(sorted(skipped))[:400])


if __name__ == '__main__':
    main()
