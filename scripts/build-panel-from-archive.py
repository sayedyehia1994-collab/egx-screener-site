#!/usr/bin/env python3
"""build-panel-from-archive.py - the measurement panel, built from the rebuilt archive.

scripts/build-panel.py pulls Yahoo and repairs corporate actions on the way. The
archive has already done that work, with a source on every bar, so this builder
is only a formatter: it writes the panel the harness expects.

  columns: ticker,date,open,high,low,close,volume   (gzipped CSV)
  rows:    one per session the archive holds, oldest first per ticker
  names:   every name with at least one bar (the harness itself drops <200)

One difference from build-panel.py, stated rather than hidden: the open. The
archive carries the open the source gave. Mubasher's open is a carry-forward of
the previous close (96.3% of 2019+ sessions), the old store's was too on 88.1%,
and the exchange bulletin carries no open at all (658 bars). Those 658 bars take
the previous close as their open, which is the same carry-forward rule, so the
column is one rule applied everywhere rather than two.

A bar this builder cannot format is named and counted, never written as a
plausible-looking number: a partial panel that passes the guard downstream is
worse than a loud stop. Run 51805625921 died here with a bare exit 1 and no log
line, so every value is now coerced explicitly, every skip has a reason, and an
exception prints the ticker and the bar before it re-raises.

USAGE
  python3 scripts/build-panel-from-archive.py --build build --out /tmp/panel.csv.gz
"""
import argparse
import gzip
import json
import os
import sys
import traceback


def num(x):
    """A finite float, or None when the value is not one."""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        f = float(x)
    else:
        try:
            f = float(str(x).replace(',', '').replace('%', '').strip())
        except Exception:
            return None
    if f != f or f in (float('inf'), float('-inf')):
        return None
    return f


def vol_int(v):
    f = num(v)
    if f is None or f < 0:
        return 0
    return int(f)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', default='build')
    ap.add_argument('--out', default='/tmp/panel.csv.gz')
    a = ap.parse_args(argv)

    arch = os.path.join(a.build, 'archive')
    # One look at the log has to say what this step read, whatever happens next.
    print('panel builder: archive dir %s (absolute %s)' % (arch, os.path.abspath(arch)))
    print('panel builder: build dir %s · output %s' % (os.path.abspath(a.build), os.path.abspath(a.out)))
    if not os.path.isdir(arch):
        print('panel builder: %s does not exist; %s holds %s' % (
            arch, a.build, sorted(os.listdir(a.build))[:10] if os.path.isdir(a.build) else 'nothing'),
            file=sys.stderr)
        raise SystemExit('panel builder: no archive directory at %s' % arch)
    files = sorted(os.listdir(arch))
    print('panel builder: %d files in the archive, first %s last %s' % (
        len(files), files[0] if files else '-', files[-1] if files else '-'))

    rows = 0
    names = 0
    skipped = {}
    carried = 0
    with gzip.open(a.out, 'wt', encoding='utf-8', newline='') as fh:
        fh.write('ticker,date,open,high,low,close,volume\n')
        for fn in files:
            path = os.path.join(arch, fn)
            try:
                doc = json.load(open(path, encoding='utf-8'))
            except Exception:
                print('panel builder: cannot read %s' % path, file=sys.stderr)
                traceback.print_exc()
                raise
            ticker = doc.get('ticker') or (fn[:-5] if fn.endswith('.json') else fn)
            bars = doc.get('bars') or []
            if not isinstance(bars, list) or not bars:
                skipped['file with no bars'] = skipped.get('file with no bars', 0) + 1
                continue
            names += 1
            prev_close = None
            for b in bars:
                try:
                    d = b.get('d')
                    if not isinstance(d, str) or len(d) != 10:
                        key = 'bar without a date'
                        skipped[key] = skipped.get(key, 0) + 1
                        continue
                    c = num(b.get('c'))
                    if c is None:
                        if prev_close is None:
                            key = 'no close and nothing before it to carry'
                            skipped[key] = skipped.get(key, 0) + 1
                            continue
                        c = prev_close
                        carried += 1
                    o = num(b.get('o'))
                    if o is None:
                        o = prev_close if prev_close is not None else c
                    h = num(b.get('h'))
                    l = num(b.get('l'))
                    h = c if h is None else h
                    l = c if l is None else l
                    fh.write('%s,%s,%.6f,%.6f,%.6f,%.6f,%d\n' % (
                        ticker, d, o, h, l, c, vol_int(b.get('v'))))
                    rows += 1
                    prev_close = c
                except Exception:
                    print('panel builder: failed on ticker %s bar %r' % (ticker, b), file=sys.stderr)
                    traceback.print_exc()
                    raise
    print('panel: %d names, %d rows -> %s' % (names, rows, a.out))
    if carried:
        print('panel: %d bars had no close and took the previous close' % carried)
    if skipped:
        for why, n in sorted(skipped.items(), key=lambda kv: -kv[1]):
            print('panel: skipped %d bars - %s' % (n, why))
    else:
        print('panel: nothing skipped')
    if rows == 0:
        raise SystemExit('panel builder: wrote no rows; the archive holds no formattable bar')


if __name__ == '__main__':
    main()
