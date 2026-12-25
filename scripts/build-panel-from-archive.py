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

USAGE
  python3 scripts/build-panel-from-archive.py --build build --out /tmp/panel.csv.gz
"""
import argparse
import gzip
import json
import os


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', default='build')
    ap.add_argument('--out', default='/tmp/panel.csv.gz')
    a = ap.parse_args(argv)

    rows = 0
    names = 0
    with gzip.open(a.out, 'wt', encoding='utf-8', newline='') as fh:
        fh.write('ticker,date,open,high,low,close,volume\n')
        for fn in sorted(os.listdir(os.path.join(a.build, 'archive'))):
            doc = json.load(open(os.path.join(a.build, 'archive', fn)))
            bars = doc.get('bars') or []
            if not bars:
                continue
            names += 1
            prev_close = None
            for b in bars:
                o = b['o'] if b['o'] is not None else prev_close
                if o is None:
                    o = b['c']
                h = b['h'] if b['h'] is not None else b['c']
                l = b['l'] if b['l'] is not None else b['c']
                fh.write('%s,%s,%.6f,%.6f,%.6f,%.6f,%d\n' % (
                    doc['ticker'], b['d'], o, h, l, b['c'], int(b['v'] or 0)))
                rows += 1
                prev_close = b['c']
    print('panel: %d names, %d rows -> %s' % (names, rows, a.out))


if __name__ == '__main__':
    main()
