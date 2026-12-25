#!/usr/bin/env python3
"""check-archive.py - fail the build if a frozen bar or a gap survives.

Checks, per name, over build/archive/<TICKER>.json:

  C1  dates strictly increasing
  C2  close > 0, volume >= 0, high >= low where both exist
  C3  no bar with volume 0 whose close equals the previous close (the frozen bar)
  C4  every session Mubasher holds from 2019-01-02 onward is present
  C5  the last bar is the last session Mubasher holds (no stale tail)
  C6  every bar carries a source from the allowed set

Exit code 1 if any check fails. Prints one line per failure and a summary.
"""
import argparse
import json
import os
import sys

ALLOWED = {'exchange', 'mubasher', 'session', 'yahoo'}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', default='build')
    ap.add_argument('--mubasher', default='/workspace/egx-audit/mubasher-raw')
    a = ap.parse_args(argv)

    import datetime
    fails = {k: [] for k in ('C1', 'C2', 'C3', 'C4', 'C5', 'C6')}
    checked = 0
    for fn in sorted(os.listdir(os.path.join(a.build, 'archive'))):
        ticker = fn[:-5]
        doc = json.load(open(os.path.join(a.build, 'archive', fn)))
        bars = doc['bars']
        checked += 1
        prev = None
        for b in bars:
            if prev is not None and b['d'] <= prev['d']:
                fails['C1'].append((ticker, b['d']))
            if b['c'] is None or b['c'] <= 0 or (b['v'] or 0) < 0:
                fails['C2'].append((ticker, b['d'], b['c'], b['v']))
            if b['h'] is not None and b['l'] is not None and b['h'] < b['l']:
                fails['C2'].append((ticker, b['d'], 'h<l'))
            if prev is not None and (b['v'] or 0) == 0 and abs(b['c'] - prev['c']) <= 1e-9:
                fails['C3'].append((ticker, b['d']))
            if b.get('src') not in ALLOWED:
                fails['C6'].append((ticker, b['d'], b.get('src')))
            prev = b
        # C4 / C5 against Mubasher
        path = os.path.join(a.mubasher, '%s.json' % ticker)
        if not os.path.exists(path):
            continue
        mub = json.load(open(path)).get('data') or []
        if not mub:
            continue
        have = {b['d'] for b in bars}
        missing = []
        for r in mub:
            day = datetime.datetime.utcfromtimestamp(r['time']).strftime('%Y-%m-%d')
            if day not in have:
                missing.append(day)
        if missing:
            fails['C4'].append((ticker, len(missing), missing[:3]))
        last_mub = max(datetime.datetime.utcfromtimestamp(r['time']).strftime('%Y-%m-%d') for r in mub)
        last_arch = bars[-1]['d'] if bars else None
        if last_arch and last_arch < last_mub:
            fails['C5'].append((ticker, last_arch, last_mub))

    total = sum(len(v) for v in fails.values())
    print(json.dumps({'names_checked': checked, 'failures': {k: len(v) for k, v in fails.items()}}, indent=1))
    for k, v in fails.items():
        for item in v[:10]:
            print(' %s %s' % (k, item))
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
