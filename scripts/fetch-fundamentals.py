#!/usr/bin/env python3
"""fetch-fundamentals.py - one scanner request for the EGX fundamentals block.

SOURCE
  TradingView's public scanner (no login), the same endpoint the chain already uses for
  the session tape. One request returns the whole Egyptian market.

THREE STATES, never two
  A field is stored with its state, because "no P/E" has two very different causes:
    value        the number exists
    negative_eps the company is loss-making, so a P/E cannot exist (EPS is stored)
    missing      the source has nothing for this stock and this field
  A consumer must not render 'missing' as if it were a bad number, and must not render
  'negative_eps' as if the data were absent.
"""
import argparse, re, json, sys, urllib.request

URL = 'https://scanner.tradingview.com/egypt/scan'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0 Safari/537.36')
FIELDS = {
    'market_cap_basic': 'market_cap',
    'price_earnings_ttm': 'pe',
    'earnings_per_share_diluted_ttm': 'eps',
    'dividends_yield_current': 'div_yield',
    'earnings_per_share_diluted_yoy_growth_ttm': 'eps_growth',
    'total_revenue_yoy_growth_ttm': 'revenue_growth',
    'net_income_yoy_growth_ttm': 'income_growth',
    'price_book_ratio': 'pb',
    'return_on_equity': 'roe',
    'debt_to_equity': 'debt_equity',
}


def fetch(cols):
    body = {'filter': [], 'options': {'lang': 'en'}, 'markets': ['egypt'],
            'columns': ['name', 'close'] + cols, 'range': [0, 3000]}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'text/plain', 'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='fundamentals.json')
    ap.add_argument('--asof', default=None, help='session date this snapshot describes')
    a = ap.parse_args()
    cols = list(FIELDS)
    doc = fetch(cols)
    rows = doc.get('data') or []
    if len(rows) < 50:
        sys.exit('scanner returned only %d names' % len(rows))
    out = {}
    for row in rows:
        vals = row.get('d') or []
        if len(vals) < 2 + len(cols):
            continue
        tick = vals[0]
        if not tick:
            continue
        rec = {'close': vals[1]}
        for i, c in enumerate(cols):
            key = FIELDS[c]
            v = vals[2 + i]
            if v is None:
                rec[key] = None
                rec[key + '_state'] = 'missing'
            else:
                rec[key] = v
                rec[key + '_state'] = 'value'
        # a P/E that cannot exist because the company is loss-making is its own state
        if rec.get('pe') is None and rec.get('eps') is not None and rec['eps'] < 0:
            rec['pe_state'] = 'negative_eps'
        out[tick] = rec
    cov = {}
    for key in FIELDS.values():
        cov[key] = sum(1 for r in out.values() if r.get(key + '_state') == 'value')
    neg = sum(1 for r in out.values() if r.get('pe_state') == 'negative_eps')
    asof = a.asof
    if not asof:
        # the session this snapshot describes: the newest session file at the repo root,
        # so the block on the card can say which session its numbers belong to
        try:
            import glob
            files = sorted(f for f in glob.glob('*.json') if re.fullmatch(r'\d{4}-\d{2}-\d{2}\.json', f))
            if files:
                asof = str(json.load(open(files[-1], encoding='utf-8')).get('session_date') or files[-1][:-5])
        except Exception:
            asof = None
    json.dump({'source': 'TradingView scanner (egypt)', 'asof': asof,
               'fields': list(FIELDS.values()),
               'count': len(out), 'coverage': cov, 'pe_negative_eps': neg, 'tickers': out},
              open(a.out, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('fundamentals: %d names, P/E on %d, EPS on %d, dividend yield on %d, loss-making %d'
          % (len(out), cov['pe'], cov['eps'], cov['div_yield'], neg))
    return 0


if __name__ == '__main__':
    sys.exit(main())
