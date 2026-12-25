#!/usr/bin/env python3
"""fetch-mubasher.py - pull Mubasher's daily series for a list of tickers.

One public JSON call per symbol, no key:

    https://www.mubasher.info/api/v1/tadawuly/companyPrices/chartData?symbol=<TICKER>

The response is kept byte-for-byte in <out>/<TICKER>.json so a build can be
replayed from what the source actually said.

  python3 scripts/fetch-mubasher.py --universe /tmp/tickers.txt --out /tmp/mubasher
"""
import argparse
import concurrent.futures
import json
import os
import time
import urllib.request

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0 Safari/537.36')


def fetch(symbol, out, tries=3):
    path = os.path.join(out, '%s.json' % symbol)
    if os.path.exists(path):
        return symbol, 'cached', 0
    url = ('https://www.mubasher.info/api/v1/tadawuly/'
           'companyPrices/chartData?symbol=%s' % symbol)
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': UA, 'Accept': 'application/json',
                'Referer': 'https://www.mubasher.info/markets/EGX/stocks/%s' % symbol,
            })
            with urllib.request.urlopen(req, timeout=25) as resp:
                body = resp.read()
            json.loads(body)                      # refuse a body that is not JSON
            with open(path, 'wb') as fh:
                fh.write(body)
            return symbol, 'ok', len(json.loads(body).get('data') or [])
        except Exception as exc:                  # noqa: BLE001
            last = '%s: %s' % (type(exc).__name__, exc)
            time.sleep(1.5 * (attempt + 1))
    return symbol, 'failed (%s)' % last, 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--universe', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--workers', type=int, default=6)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    names = [line.strip() for line in open(a.universe, encoding='utf-8') if line.strip()]
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
        for r in ex.map(lambda n: fetch(n, a.out), names):
            results.append(r)
    ok = [r for r in results if r[1] in ('ok', 'cached')]
    bad = [r for r in results if r not in ok]
    print(json.dumps({'asked': len(names), 'answered': len(ok), 'failed': len(bad),
                      'with_bars': sum(1 for r in ok if r[2] > 0),
                      'failures': [b[0] for b in bad][:20]}, indent=1))


if __name__ == '__main__':
    main()
