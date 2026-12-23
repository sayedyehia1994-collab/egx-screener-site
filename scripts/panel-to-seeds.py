#!/usr/bin/env python3
"""Write the corrected panel out as per-ticker seed files for scripts/mcdx.mjs.

mcdx.mjs is the MCDX Plus r12 / LOKEN BULLISH port and wants one JSON per ticker:

    {"ticker": "COMI", "bars": [[date, open, high, low, close, volume], ...]}

It was built against a five-year seed directory, so this keeps the last five years of each
name, which is the window the Pine sources look back over. A name with fewer than 60 bars in
that window is skipped, exactly as the port skips it.

  python3 scripts/panel-to-seeds.py --panel /tmp/panel.csv.gz --out-dir /tmp/seeds
"""
import argparse
import csv
import datetime
import gzip
import json
import os

MIN_BARS = 60


def open_maybe_gz(path):
    return gzip.open(path, 'rt') if path.endswith('.gz') else open(path, 'r')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--out-dir', required=True)
    ap.add_argument('--years', type=int, default=5)
    a = ap.parse_args()

    rows = {}
    with open_maybe_gz(a.panel) as f:
        for r in csv.DictReader(f):
            rows.setdefault(r['ticker'], []).append(r)

    os.makedirs(a.out_dir, exist_ok=True)
    written = skipped = 0
    for ticker, rs in rows.items():
        rs.sort(key=lambda r: r['date'])
        last = datetime.date.fromisoformat(rs[-1]['date'])
        cutoff = last.replace(year=last.year - a.years)
        keep = [r for r in rs if datetime.date.fromisoformat(r['date']) >= cutoff]
        if len(keep) < MIN_BARS:
            skipped += 1
            continue
        bars = [[r['date'], float(r['open']), float(r['high']), float(r['low']),
                 float(r['close']), float(r.get('volume') or 0)] for r in keep]
        with open(os.path.join(a.out_dir, '%s.json' % ticker), 'w', encoding='utf-8') as fh:
            json.dump({'ticker': ticker, 'bars': bars}, fh, separators=(',', ':'))
        written += 1
    print('seeds: %d tickers written to %s, %d skipped (under %d bars in %d years)'
          % (written, a.out_dir, skipped, MIN_BARS, a.years))


if __name__ == '__main__':
    main()
