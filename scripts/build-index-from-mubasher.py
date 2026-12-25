#!/usr/bin/env python3
"""build-index-from-mubasher.py - the EGX30 series, from Mubasher only, from 2019-01-02.

The index chart used to be Yahoo ^CASE30 hourly bars with Mubasher daily sessions appended
after the cutover. The owner removed Yahoo from the platform, so this rebuilds the series
from Mubasher's own index feed and nothing else, on the same floor as the stock archive.

  python3 scripts/build-index-from-mubasher.py --out index_series.json
"""
import argparse
import datetime
import json
import urllib.request

API = 'https://www.mubasher.info/api/v1/tadawuly/companyPrices/chartData?symbol=EGX30'
REFERER = 'https://www.mubasher.info/markets/EGX/indices/EGX30'
FLOOR = '2019-01-02'


def fetch(timeout=45):
    req = urllib.request.Request(API, headers={
        'User-Agent': 'Mozilla/5.0 (compatible; egx-screener/1.0)',
        'Referer': REFERER,
        'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='index_series.json')
    a = ap.parse_args()
    doc = fetch()
    rows = []
    for r in doc.get('data') or []:
        d = datetime.datetime.utcfromtimestamp(r['time']).strftime('%Y-%m-%d')
        if d < FLOOR:
            continue
        rows.append({'d': d, 'o': r.get('open'), 'h': r.get('highPrice'),
                     'l': r.get('lowPrice'), 'c': r.get('closePrice')})
    rows.sort(key=lambda x: x['d'])
    if not rows:
        raise SystemExit('no EGX30 session on or after %s in the Mubasher answer' % FLOOR)
    out = {
        'symbol': 'EGX30',
        'label': 'EGX30',
        'window': {'from': rows[0]['d'], 'to': rows[-1]['d'], 'sessions': len(rows)},
        'sessions': rows,
        'asof': rows[-1]['d'],
        'source': 'Mubasher EGX30 daily OHLC, %s onward' % rows[0]['d'],
        'source_ranges': {'mubasher': {'provider': 'Mubasher Info', 'frequency': 'daily',
                                       'from': rows[0]['d'], 'through': rows[-1]['d']}},
        'source_note_ar': 'المؤشر كله من مباشر من %s، ومفيش أي بيانات ياهو.' % rows[0]['d'],
        'caveat': 'One source: Mubasher daily EGX30. The Yahoo hourly history is removed from the platform.',
    }
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('index: %d sessions %s..%s -> %s' % (len(rows), rows[0]['d'], rows[-1]['d'], a.out))


if __name__ == '__main__':
    main()
