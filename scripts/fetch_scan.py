#!/usr/bin/env python3
"""One scanner request for the whole EGX tape, written to a small JSON file.

Used only to fill names the exchange's bulletin does not carry for a session, so a
stock that traded today is not left without a bar (and therefore without votes). It
is the same feed the page reads for price, so a bar taken from here agrees with what
the page shows.
"""
import argparse, json, sys, urllib.request

URL = 'https://scanner.tradingview.com/egypt/scan'
COLS = ['name', 'close', 'high', 'low', 'volume', 'change', 'time']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='/tmp/scan.json')
    a = ap.parse_args()
    body = {'filter': [], 'options': {'lang': 'en'}, 'markets': ['egypt'],
            'symbols': {'query': {'types': []}, 'tickers': []},
            'columns': COLS, 'range': [0, 2000]}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={'Content-Type': 'text/plain'})
    with urllib.request.urlopen(req, timeout=60) as r:
        doc = json.load(r)
    out = {}
    for row in doc.get('data') or []:
        d = row.get('d') or []
        if len(d) < len(COLS):
            continue
        tick = d[0]
        if not tick:
            continue
        out[tick] = {'close': d[1], 'high': d[2], 'low': d[3], 'volume': d[4], 'change': d[5], 'time': d[6]}
    if len(out) < 50:
        sys.exit('scanner returned only %d names' % len(out))
    json.dump({'source': 'TradingView scanner (egypt)', 'names': out}, open(a.out, 'w'), ensure_ascii=False)
    print('scan: %d names -> %s' % (len(out), a.out))


if __name__ == '__main__':
    main()
