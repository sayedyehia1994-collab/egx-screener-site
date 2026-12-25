#!/usr/bin/env python3
"""build-panel-old-open.py - the second panel for the re-measure: same bars, old opens.

Why it exists. The archive panel takes each bar's open from the source, and where a
source gives none it carries the previous close forward. The old store's opens were a
carry-forward too, but on 88.1% of sessions rather than 96.3%. A grade that moves
between the old measurement and the new one could have moved for two reasons: the bars
changed (new closes, new history, repaired ranges), or the entry price changed (a
different open on a bar whose close is the same). One panel cannot tell those apart.

So this writes the archive panel with one substitution: on a bar whose close is
unchanged from the old store, the open is the old store's open. Where the close moved,
the bar is genuinely new data and keeps the archive's open. Running the harness on both
panels separates the entry effect from the data effect.

  python3 scripts/build-panel-old-open.py --panel /tmp/panel.csv.gz \
      --store archive-old --out /tmp/panel-old-open.csv.gz
"""
import argparse
import csv
import gzip
import json
import os

TOL = 5e-4


def load_store(store, index):
    if not os.path.isdir(store):
        return None, None
    if not os.path.isfile(index):
        return None, None
    dates = json.load(open(index, encoding='utf-8')).get('dates') or []
    out = {}
    for fn in os.listdir(store):
        if not fn.endswith('.json') or fn == 'chart-data-index.json':
            continue
        try:
            doc = json.load(open(os.path.join(store, fn), encoding='utf-8'))
        except Exception:
            continue
        ticker = doc.get('ticker') or fn[:-5]
        o, c, i = doc.get('o') or [], doc.get('c') or [], doc.get('i') or []
        bars = {}
        for k in range(min(len(i), len(c))):
            if i[k] is None or i[k] >= len(dates):
                continue
            bars[dates[i[k]]] = (o[k] if k < len(o) else None, c[k])
        out[ticker] = bars
    return dates, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--store', default='archive-old')
    ap.add_argument('--index', default='')
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)

    store = a.store
    index = a.index or os.path.join(store, 'chart-data-index.json')
    if not os.path.isdir(store):
        # before the archive is published the old store is still the live one
        store, index = 'chart-data', 'chart-data-index.json'
    dates, old = load_store(store, index)
    if not old:
        raise SystemExit('no old store at %s (index %s) - cannot build the variant' % (store, index))
    print('old store: %d names from %s (asof %s)' % (
        len(old), store, json.load(open(index, encoding='utf-8')).get('asof')))

    rows = kept = moved = missing = 0
    with gzip.open(a.panel, 'rt', encoding='utf-8', newline='') as src, \
            gzip.open(a.out, 'wt', encoding='utf-8', newline='') as dst:
        r = csv.reader(src)
        head = next(r)
        dst.write(','.join(head) + '\n')
        ti, di, oi, hi, li, ci, vi = (head.index(x) for x in
                                      ('ticker', 'date', 'open', 'high', 'low', 'close', 'volume'))
        for row in r:
            rows += 1
            ticker, date = row[ti], row[di]
            bar = (old.get(ticker) or {}).get(date)
            if bar is None:
                missing += 1
            elif bar[1] is not None and abs(float(bar[1]) - float(row[ci])) <= TOL * max(1.0, abs(float(row[ci]))):
                if bar[0] is not None:
                    row[oi] = '%.6f' % float(bar[0])
                    kept += 1
                else:
                    moved += 1
            else:
                moved += 1
            dst.write(','.join(row) + '\n')
    print('panel: %d bars · open taken from the old store on %d (%.1f%%) · kept the archive open on %d · no old bar %d'
          % (rows, kept, 100.0 * kept / max(1, rows), moved, missing))
    print('wrote %s' % a.out)


if __name__ == '__main__':
    main()
