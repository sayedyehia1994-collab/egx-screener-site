#!/usr/bin/env python3
"""fetch-screener.py - one scanner request for the whole EGX tape, shaped for screener.html.

SOURCE
  TradingView's public scanner, the same endpoint the rest of the chain uses
  (scripts/fetch_scan.py, scripts/fetch-fundamentals.py). No login, no cookie: the
  data is the same for a signed-out request as for the account's own screener page.

WHY THIS FILE EXISTS
  The platform's screener tab filters the whole market in the browser, so it needs
  every stock's numbers in one file. One request returns all of them.

HONESTY RULES
  - A number the source does not have is written as null, never as 0. The page shows
    it as "—" and says how many names carry the field, so a filter on P/E never reads
    as "these are the profitable ones" when half the market has no P/E at all.
  - coverage{} counts, per field, how many rows carry a value. The page prints it.
  - The file is written only when the numbers change; a second run on an unchanged
    tape commits nothing.
"""
import argparse, json, os, re, sys, urllib.request

URL = 'https://scanner.tradingview.com/egypt/scan'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0 Safari/537.36')

# key -> scanner column. Order is the order of every row in screener.json.
COLS = [
    ('ticker', 'name'),
    ('name', 'description'),
    ('price', 'close'),
    ('change', 'change'),
    ('volume', 'volume'),
    ('turnover', 'Value.Traded'),
    ('relvol', 'relative_volume_10d_calc'),
    ('avgvol30', 'average_volume_30d_calc'),
    ('mcap', 'market_cap_basic'),
    ('pe', 'price_earnings_ttm'),
    ('eps', 'earnings_per_share_diluted_ttm'),
    ('div_yield', 'dividends_yield_current'),
    ('pb', 'price_book_ratio'),
    ('roe', 'return_on_equity'),
    ('perf_1w', 'Perf.W'),
    ('perf_1m', 'Perf.1M'),
    ('perf_3m', 'Perf.3M'),
    ('perf_6m', 'Perf.6M'),
    ('perf_ytd', 'Perf.YTD'),
    ('perf_1y', 'Perf.Y'),
    ('sma20', 'SMA20'),
    ('sma50', 'SMA50'),
    ('sma200', 'SMA200'),
    ('rsi', 'RSI'),
    ('adx', 'ADX'),
    ('tech', 'Recommend.All'),
    ('tech_ma', 'Recommend.MA'),
    ('tech_osc', 'Recommend.Other'),
    ('high_52w', 'price_52_week_high'),
    ('low_52w', 'price_52_week_low'),
    ('beta', 'beta_1_year'),
    ('volatility', 'Volatility.D'),
    ('sector', 'sector'),
    ('industry', 'industry'),
    ('delay', 'update_mode'),
    ('logoid', 'logoid'),
]

# TradingView's English sector vocabulary, in the Arabic the site speaks.
SECTOR_AR = {
    'Finance': 'المالية',
    'Process Industries': 'الصناعات التحويلية',
    'Non-Energy Minerals': 'معادن غير الطاقة',
    'Industrial Services': 'الخدمات الصناعية',
    'Consumer Services': 'خدمات المستهلك',
    'Consumer Non-Durables': 'سلع استهلاكية أساسية',
    'Producer Manufacturing': 'التصنيع الإنتاجي',
    'Health Technology': 'تكنولوجيا الصحة',
    'Distribution Services': 'خدمات التوزيع',
    'Technology Services': 'خدمات التكنولوجيا',
    'Consumer Durables': 'سلع معمرة',
    'Health Services': 'الخدمات الصحية',
    'Retail Trade': 'تجارة التجزئة',
    'Transportation': 'النقل',
    'Commercial Services': 'الخدمات التجارية',
    'Utilities': 'المرافق',
    'Communications': 'الاتصالات',
    'Energy Minerals': 'معادن الطاقة',
    'Electronic Technology': 'التكنولوجيا الإلكترونية',
    'Miscellaneous': 'متنوعة',
}


def fetch(columns):
    body = {'filter': [], 'options': {'lang': 'en'}, 'markets': ['egypt'],
            'symbols': {'query': {'types': []}, 'tickers': []},
            'columns': columns, 'range': [0, 3000]}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'text/plain', 'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def num(v):
    """A number or null. The source sends null for 'no figure'; never turn that into 0."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='screener.json')
    ap.add_argument('--names', default='names_ar.json', help='Arabic names/sectors, if present')
    ap.add_argument('--fetched-at', default=None, help='override the fetch stamp (testing)')
    a = ap.parse_args()

    scanner_cols = [c for _, c in COLS]
    doc = fetch(scanner_cols)
    rows = doc.get('data') or []
    if len(rows) < 50:
        sys.exit('scanner returned only %d names' % len(rows))

    arabic = {}
    if os.path.exists(a.names):
        try:
            arabic = (json.load(open(a.names, encoding='utf-8')) or {}).get('names') or {}
        except Exception as e:
            print('names file ignored: %s' % e, file=sys.stderr)

    keys = [k for k, _ in COLS]
    out = []
    for row in rows:
        d = row.get('d') or []
        if len(d) < len(scanner_cols):
            continue
        rec = {}
        for i, k in enumerate(keys):
            rec[k] = d[i]
        tick = rec.get('ticker')
        if not tick:
            continue
        for k in keys:
            if k in ('ticker', 'name', 'sector', 'industry', 'delay', 'logoid'):
                continue
            rec[k] = num(rec[k])
        sec = rec.get('sector')
        rec['sector_ar'] = SECTOR_AR.get(sec) if sec else None
        ar = arabic.get(tick) or {}
        rec['name_ar'] = ar.get('ar')
        # how far the price sits below its own 52-week high, in percent (0 = at the high)
        if rec.get('price') is not None and rec.get('high_52w'):
            rec['dist_52w'] = (rec['price'] / rec['high_52w'] - 1.0) * 100.0
        else:
            rec['dist_52w'] = None
        rec['above_sma50'] = None if (rec.get('price') is None or rec.get('sma50') is None) else rec['price'] > rec['sma50']
        rec['above_sma200'] = None if (rec.get('price') is None or rec.get('sma200') is None) else rec['price'] > rec['sma200']
        out.append(rec)

    out.sort(key=lambda r: (-(r.get('mcap') or -1), str(r.get('ticker'))))
    derived = ['sector_ar', 'name_ar', 'dist_52w', 'above_sma50', 'above_sma200']
    fields = keys + derived
    coverage = {}
    for k in fields:
        if k in ('ticker', 'name', 'sector', 'industry', 'delay', 'logoid'):
            continue
        coverage[k] = sum(1 for r in out if r.get(k) is not None)

    payload = {
        'source': 'TradingView scanner (egypt)',
        'market': 'egypt',
        'currency': 'EGP',
        'count': len(out),
        'fields': fields,
        'coverage': coverage,
        'sector_ar': SECTOR_AR,
        'rows': [[r.get(k) for k in fields] for r in out],
    }

    # unchanged tape: leave the file (and the git history) alone
    if os.path.exists(a.out):
        try:
            old = json.load(open(a.out, encoding='utf-8'))
            if old.get('rows') == payload['rows'] and old.get('fields') == fields:
                print('screener: unchanged (%d names); %s left as it is' % (len(out), a.out))
                return 0
        except Exception:
            pass

    payload['asof'] = a.fetched_at
    if not payload['asof']:
        from datetime import datetime, timezone, timedelta
        payload['asof'] = datetime.now(timezone(timedelta(hours=2))).strftime('%Y-%m-%dT%H:%M:%S+02:00')

    json.dump(payload, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    cov = coverage
    print('screener: %d names -> %s | P/E on %d, EPS on %d, yield on %d, mcap on %d, RSI on %d'
          % (len(out), a.out, cov.get('pe', 0), cov.get('eps', 0), cov.get('div_yield', 0),
             cov.get('mcap', 0), cov.get('rsi', 0)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
