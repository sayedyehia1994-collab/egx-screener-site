#!/usr/bin/env python3
"""Write the honest coverage ledger for a session: who is in the universe, who we can compute
from, and for everyone else why not.

Three numbers the page's percentages silently depend on:

  computable      names with enough bars to compute an indicator from
  thin            names with some bars but under the 60 needed
  no_bars         names in the universe with nothing at all, split into the ones that traded
                  today (a real gap we own) and the ones that did not (correctly absent)

Every name in the last group carries the reason its fetch gave, taken from the panel build's
own skips file, so the count adds up without anyone guessing. A name that trades and has no
history is a gap, not an absence, and this file is where that distinction lives.
"""
import argparse
import csv
import gzip
import json
import os

MIN_BARS = 60

REASON = {
    'NO_SERIES': 'the source has no series for this ticker',
    'SHORT_SERIES': 'the source series is shorter than %d bars' % MIN_BARS,
    'FETCH_SHORT': 'the source returned a truncated series',
    'FETCH_FAILED': 'the fetch failed after retries',
    'CACHE_CORRUPT': 'the cached payload was not valid JSON',
}


def open_maybe_gz(path):
    return gzip.open(path, 'rt') if path.endswith('.gz') else open(path, 'r')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--universe', required=True)
    ap.add_argument('--scan', default=None, help='the scanner tape: who traded today')
    ap.add_argument('--skips', default=None, help='panel-skips.json from the panel build')
    ap.add_argument('--signals', default='signals.json', help='for the session date')
    ap.add_argument('--asof', default=None,
                    help='the session this run produced; wins over the signals file')
    ap.add_argument('--out', default='coverage.json')
    a = ap.parse_args()

    bars = {}
    with open_maybe_gz(a.panel) as f:
        for r in csv.DictReader(f):
            bars[r['ticker']] = bars.get(r['ticker'], 0) + 1

    with open(a.universe, encoding='utf-8') as f:
        universe = sorted({line.strip() for line in f if line.strip()})

    scan = {}
    if a.scan and os.path.exists(a.scan):
        scan = json.load(open(a.scan, encoding='utf-8')).get('names') or {}

    skips = {}
    if a.skips and os.path.exists(a.skips):
        skips = json.load(open(a.skips, encoding='utf-8')).get('skipped') or {}

    asof = a.asof or None
    if not asof:
        try:
            asof = json.load(open(a.signals, encoding='utf-8')).get('asof')
        except Exception:
            pass

    names, counts = {}, {'universe': len(universe), 'computable': 0, 'thin': 0,
                         'no_bars': 0, 'no_bars_traded': 0, 'no_bars_suspended': 0}
    for t in universe:
        n = bars.get(t, 0)
        if n >= MIN_BARS:
            counts['computable'] += 1
            continue
        s = scan.get(t) or {}
        vol = s.get('volume')
        traded = bool(vol and float(vol) > 0)
        if n:
            counts['thin'] += 1
            names[t] = {'state': 'thin', 'bars': n, 'traded': traded,
                        'reason': 'only %d bar(s) in the panel' % n}
            continue
        counts['no_bars'] += 1
        counts['no_bars_traded' if traded else 'no_bars_suspended'] += 1
        sk = skips.get(t) or {}
        code = sk.get('code')
        names[t] = {'state': 'no_bars', 'bars': 0, 'traded': traded,
                    'volume': vol,
                    'reason': REASON.get(code, sk.get('detail') or 'no series and no recorded reason'),
                    'source_code': code}

    doc = {'schema': 'coverage-v1', 'asof': asof,
           'note': ('every name in the universe, whether we can compute from it, and why not when '
                    'we cannot; a name that traded and has no history is a gap we own, a name that '
                    'did not trade is correctly absent'),
           'counts': counts, 'names': names}
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
    print(('coverage: universe %(universe)d, computable %(computable)d, thin %(thin)d, '
           'no bars %(no_bars)d (%(no_bars_traded)d traded, %(no_bars_suspended)d not traded)') % counts)


if __name__ == '__main__':
    main()
