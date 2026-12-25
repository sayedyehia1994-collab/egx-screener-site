#!/usr/bin/env python3
"""export-chart-data.py - write the site's chart store from the rebuilt archive.

The chart tab reads chart-data-index.json (one dates[] array plus the ticker
list) and chart-data/<TICKER>.json (five arrays o,h,l,c,v plus i[], the positions
in dates[] that this ticker actually traded). This script produces exactly that
format from build/archive/<TICKER>.json, so the chart code does not change.

Before it overwrites anything it copies the current chart-data and index to
archive-old/ once, so the before/after can be shown for one session. A later run
with --drop-old removes that copy.

  python3 scripts/export-chart-data.py --build build --root . [--drop-old] [--dry-run]
"""
import argparse
import json
import os
import shutil


def load(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', default='build')
    ap.add_argument('--root', default='.')
    ap.add_argument('--out', default='chart-data')
    ap.add_argument('--index', default='chart-data-index.json')
    ap.add_argument('--keep-old', default='archive-old')
    ap.add_argument('--drop-old', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)

    names = {}
    dates = set()
    for fn in sorted(os.listdir(os.path.join(a.build, 'archive'))):
        doc = load(os.path.join(a.build, 'archive', fn))
        bars = doc.get('bars') or []
        if not bars:
            continue
        names[doc['ticker']] = bars
        dates.update(b['d'] for b in bars)
    dates = sorted(dates)
    pos = {d: i for i, d in enumerate(dates)}
    asof = dates[-1] if dates else None
    print('names %d  sessions %d  %s .. %s' % (len(names), len(dates), dates[0], dates[-1]))

    if a.dry_run:
        return

    # keep one copy of what the site serves today, for one session only: a copy
    # whose asof is older than the store it sits beside has already served its
    # purpose and is removed on the next run.
    old_dir = os.path.join(a.root, a.keep_old)
    old_index = os.path.join(old_dir, 'chart-data-index.json')
    if a.drop_old and os.path.exists(old_dir):
        shutil.rmtree(old_dir)
        print('removed %s' % old_dir)
    elif os.path.exists(old_dir) and os.path.exists(old_index):
        try:
            old_asof = json.load(open(old_index)).get('asof')
        except Exception:
            old_asof = None
        if old_asof and asof and old_asof != asof:
            shutil.rmtree(old_dir)
            print('removed %s (it held %s, this run is %s)' % (old_dir, old_asof, asof))
    if not a.drop_old and not os.path.exists(old_dir):
        os.makedirs(old_dir)
        src = os.path.join(a.root, a.out)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(old_dir, 'chart-data'))
        idx = os.path.join(a.root, a.index)
        if os.path.exists(idx):
            shutil.copy2(idx, os.path.join(old_dir, 'chart-data-index.json'))
        print('kept the old store in %s' % old_dir)

    out = os.path.join(a.root, a.out)
    os.makedirs(out, exist_ok=True)
    for ticker, bars in names.items():
        doc = {
            'i': [pos[b['d']] for b in bars],
            'o': [b['o'] for b in bars],
            'h': [b['h'] for b in bars],
            'l': [b['l'] for b in bars],
            'c': [b['c'] for b in bars],
            'v': [b['v'] for b in bars],
        }
        with open(os.path.join(out, '%s.json' % ticker), 'w', encoding='utf-8') as fh:
            json.dump(doc, fh, ensure_ascii=False, separators=(',', ':'))

    index = {'asof': asof, 'dates': dates, 'tickers': sorted(names)}
    with open(os.path.join(a.root, a.index), 'w', encoding='utf-8') as fh:
        json.dump(index, fh, ensure_ascii=False, separators=(',', ':'))
    print('wrote %d chart files and %s' % (len(names), a.index))


if __name__ == '__main__':
    main()
