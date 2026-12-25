#!/usr/bin/env python3
"""check-archive.py - fail the build if a frozen bar, a gap or an unexplained absence survives.

Checks, per name, over build/archive/<TICKER>.json:

  C1  dates strictly increasing
  C2  close > 0, volume >= 0, high >= low where both exist
  C3  no bar with volume 0 whose close equals the previous close (the frozen bar)
  C4  every session Mubasher holds from 2019-01-02 onward is present, or its absence is
      recorded in the file's own dropped list with a reason
  C5  the last bar is the last session Mubasher holds, unless the sessions after it were
      dropped on purpose and recorded
  C6  every bar carries a source from the allowed set

The distinction C4 and C5 make is the point of them: an absence is not a failure, an
unexplained absence is. The builder drops bars for stated reasons - a zero-volume pad at
a price the previous close does not support, a single bar between two agreeing neighbours
at a different level - and it writes each one into `dropped` with the reason. A gate that
counted those as gaps would punish the builder for doing the right thing, which is what
run 51808243073 showed: 19 names flagged for exactly the 21 bars the outlier rule had
just removed on purpose.

Exit code 1 if any check fails. Prints every failure, not the first ten: nineteen names
with nine of them hidden is how a run becomes a guessing game.

USAGE
  python3 scripts/check-archive.py --build build --mubasher /tmp/mubasher
"""
import argparse
import datetime
import json
import os
import sys

# Deliberate, and the enforcement point for the owner's decision: the platform runs on
# Mubasher and the exchange bulletin, and the old Yahoo store is gone. A bar labelled
# 'yahoo' - from a stale file, a resurrected code path, or an old build left in the tree -
# fails C6 here and stops the run, rather than reaching the page as if it were measured
# data. Do not add it back without the owner's word.
ALLOWED = {'exchange', 'mubasher', 'session'}
MUB_START = '2019-01-02'


def day_of(row):
    return datetime.datetime.utcfromtimestamp(row['time']).strftime('%Y-%m-%d')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', default='build')
    ap.add_argument('--mubasher', default='/workspace/egx-audit/mubasher-raw')
    a = ap.parse_args(argv)

    arch = os.path.join(a.build, 'archive')
    print('gate: archive %s (absolute %s) · mubasher %s' % (arch, os.path.abspath(arch), a.mubasher))
    if not os.path.isdir(arch):
        raise SystemExit('gate: no archive directory at %s' % arch)

    fails = {k: [] for k in ('C1', 'C2', 'C3', 'C4', 'C5', 'C6')}
    explained = {'C4': 0, 'C5': 0}
    explained_reasons = {}
    checked = 0
    for fn in sorted(os.listdir(arch)):
        ticker = fn[:-5]
        doc = json.load(open(os.path.join(arch, fn), encoding='utf-8'))
        bars = doc.get('bars') or []
        checked += 1
        dropped = {}
        for d in doc.get('dropped') or []:
            if isinstance(d, dict) and d.get('d'):
                dropped[d['d']] = d.get('reason') or 'no reason recorded'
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
        mub = json.load(open(path, encoding='utf-8')).get('data') or []
        if not mub:
            continue
        have = {b['d'] for b in bars}
        missing, excused = [], []
        for r in mub:
            day = day_of(r)
            if day < MUB_START or day in have:
                continue
            if day in dropped:
                excused.append(day)
                explained_reasons[dropped[day]] = explained_reasons.get(dropped[day], 0) + 1
            else:
                missing.append(day)
        if excused:
            explained['C4'] += len(excused)
        if missing:
            fails['C4'].append((ticker, len(missing), sorted(missing)[:5]))
        last_mub = max(day_of(r) for r in mub)
        last_arch = bars[-1]['d'] if bars else None
        if last_arch and last_arch < last_mub:
            tail = sorted(d for d in {day_of(r) for r in mub} if last_arch < d)
            unexplained = [d for d in tail if d not in dropped]
            if unexplained:
                fails['C5'].append((ticker, last_arch, last_mub, unexplained[:5]))
            else:
                explained['C5'] += 1

    total = sum(len(v) for v in fails.values())
    print(json.dumps({'names_checked': checked,
                      'failures': {k: len(v) for k, v in fails.items()},
                      'explained_by_the_dropped_list': explained}, indent=1))
    if explained_reasons:
        print(' gate: absences accepted because the builder recorded why:')
        for reason, n in sorted(explained_reasons.items(), key=lambda kv: -kv[1]):
            print('   %3d  %s' % (n, reason))
    for k in ('C1', 'C2', 'C3', 'C4', 'C5', 'C6'):
        for item in fails[k]:
            print(' %s %s' % (k, item))
    if total:
        print('gate: %d failure(s)' % total, file=sys.stderr)
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
