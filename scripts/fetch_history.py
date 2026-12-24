#!/usr/bin/env python3
"""Daily OHLCV history for EGX names the current chain cannot serve.

Source: Mubasher Info (mubasher.info), an FRA-licensed Egyptian market data
provider. One public JSON call per symbol returns the whole daily series:

    https://www.mubasher.info/api/v1/tadawuly/companyPrices/chartData?symbol=<TICKER>

No login, no API key, no credentials of any kind. robots.txt allows the whole
site. Their terms allow downloading for personal use with attribution and
forbid commercial use without written permission, so this job keeps the bars
for computation and never republishes the raw series.

What this writes
    one record per symbol: bars[] in the panel's shape
        {"date","open","high","low","close","volume","src","verified_by","open_basis"}

What it refuses
    A bar is written only when it passes every gate below. A bar that fails is
    dropped and recorded in "refused" with the rule that dropped it and both
    values, so the failure is visible instead of silently plausible.

    V1  internally consistent   high >= low, and close inside the day's own
                                range                           (1.5 piasters)
                                The open is deliberately left out: it is a
                                carry-forward of the previous close, so a
                                gap-down day legitimately prints a high below
                                it. The exchange side, when present, is what
                                catches a wrong high or low.
    V2  sane                    close > 0, volume >= 0
    V3  agrees with the exchange  when the chain's own exchange bulletin
                                (hlc_sessions.json) holds that session for the
                                name, the close must match within half a
                                piaster and the high/low within the same
                                tolerance
    V4  not a dead series       a run of >= 50 identical closes on zero volume
                                is the Yahoo failure mode (ORAS: 484 flat bars).
                                Shorter flat runs are real illiquidity and are
                                kept, counted in "flat_runs" for visibility.

    The open is recorded as the previous close, which is what EGX publishes:
    on ORAS 1931 of 1933 sessions have open == prior close. Every bar carries
    open_basis="previous_close" so nothing downstream mistakes it for a real
    auction open.

Run
    python3 fetch_history.py --tickers ACAP,NAPR,TORA --from 2025-01-01 \
        --exchange-hlc hlc_sessions.json --out history.json

    python3 fetch_history.py --coverage coverage.json --dead ORAS,BIDI,... \
        --exchange-hlc hlc_sessions.json --out history.json
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request

SOURCE = 'mubasher'
ENDPOINT = ('https://www.mubasher.info/api/v1/tadawuly/'
            'companyPrices/chartData?symbol=%s')
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0 Safari/537.36')
TOL = 0.0051          # half a piaster: cross-source close agreement
TICK_TOL = 0.015      # 1.5 piasters: the day's own range, rounding allowed
DEAD_RUN = 50         # identical closes on zero volume in a row = frozen feed
PAUSE = 0.4           # seconds between symbols


def fetch(symbol, tries=4):
    url = ENDPOINT % symbol
    last = None
    for attempt in range(tries):
        req = urllib.request.Request(url, headers={
            'User-Agent': UA,
            'Accept': 'application/json',
            'Referer': 'https://www.mubasher.info/markets/EGX/stocks/%s' % symbol,
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                doc = json.load(resp)
            if doc.get('status') != 200:
                return None, 'source status %s: %s' % (doc.get('status'), doc.get('message'))
            return doc.get('data') or [], None
        except urllib.error.HTTPError as e:
            last = 'HTTP %s' % e.code
            if e.code in (400, 404):
                break
        except Exception as e:                                  # noqa: BLE001
            last = '%s: %s' % (type(e).__name__, e)
        time.sleep(1.5 * (attempt + 1))
    return None, last or 'unreachable'


def day(ts):
    return time.strftime('%Y-%m-%d', time.gmtime(ts))


def check_close(bar, exchange_row):
    """Gates that decide whether the close and volume can be trusted."""
    c, v = bar['close'], bar['volume']
    if c is None:
        return 'V1 no close'
    if c <= 0:
        return 'V2 close %.4f not positive' % c
    if v is None or v < 0:
        return 'V2 volume %r invalid' % (v,)
    if exchange_row:
        ex_c = exchange_row.get('c')
        if ex_c is not None and abs(c - float(ex_c)) > TOL:
            return 'V3 close %.4f vs exchange %.4f' % (c, float(ex_c))
    return None


def check_range(bar, exchange_row):
    """Gates that decide whether the high and low can be trusted."""
    h, l, c = bar['high'], bar['low'], bar['close']
    if h is None or l is None:
        return 'V1 missing high/low'
    if h + TICK_TOL < l:
        return 'V1 high %.4f below low %.4f' % (h, l)
    if c is not None and c > h + TICK_TOL:
        return 'V1 close %.4f above high %.4f' % (c, h)
    if c is not None and c < l - TICK_TOL:
        return 'V1 close %.4f below low %.4f' % (c, l)
    if exchange_row:
        ex_h, ex_l = exchange_row.get('h'), exchange_row.get('l')
        if ex_h is not None and abs(h - float(ex_h)) > TOL:
            return 'V3 high %.4f vs exchange %.4f' % (h, float(ex_h))
        if ex_l is not None and abs(l - float(ex_l)) > TOL:
            return 'V3 low %.4f vs exchange %.4f' % (l, float(ex_l))
    return None


def build(symbol, rows, exchange, date_from, date_to):
    rec = {'source': SOURCE, 'symbol': symbol, 'bars': [], 'refused': [], 'gaps': []}
    seen = {}
    for row in rows:
        try:
            ts = int(row['time'])
        except (KeyError, TypeError, ValueError):
            rec['refused'].append({'date': None, 'why': 'V0 row without a timestamp'})
            continue
        d = day(ts)
        seen[d] = row
    days = sorted(seen)
    if not days:
        rec['error'] = 'the source returned no rows'
        return rec
    rec['first'] = days[0]
    rec['last'] = days[-1]

    # V4: dead-series guard, computed on the raw source before any filtering
    run = 1
    dead_days = set()
    for prev, cur in zip(days, days[1:]):
        a, b = seen[prev], seen[cur]
        same = (a.get('closePrice') == b.get('closePrice')
                and not (b.get('volume') or 0))
        run = run + 1 if same else 1
        if run >= DEAD_RUN:
            dead_days.add(cur)
        if run == 2:
            rec.setdefault('flat_runs', 0)
            rec['flat_runs'] += 1
    if dead_days:
        rec['dead_series_suspect'] = len(dead_days)

    for d in days:
        if date_from and d < date_from:
            continue
        if date_to and d > date_to:
            continue
        row = seen[d]
        if d in dead_days:
            rec['refused'].append({'date': d, 'why': 'V4 dead series: %d identical closes on zero volume'
                                   % DEAD_RUN})
            continue
        bar = {
            'date': d,
            'open': row.get('open'),
            'high': row.get('highPrice'),
            'low': row.get('lowPrice'),
            'close': row.get('closePrice'),
            'volume': row.get('volume'),
            'src': 'mubasher:companyPrices/chartData',
            'open_basis': 'previous_close',
        }
        ex_row = (exchange or {}).get(d)
        why = check_close(bar, ex_row)
        if why:
            rec['refused'].append({'date': d, 'why': why,
                                   'bar': {k: bar[k] for k in ('open', 'high', 'low', 'close', 'volume')}})
            continue
        # A close that passes can still come with a high/low that does not. On a
        # thinly traded name that is the usual shape: the close is the session's
        # real print, the range is stale. Keep the close, drop the range, say so.
        hl_why = check_range(bar, ex_row)
        if hl_why:
            bar['high'] = None
            bar['low'] = None
            bar['hl_status'] = 'refused: ' + hl_why
        else:
            bar['hl_status'] = 'ok'
        bar['verified_by'] = 'exchange-bulletin' if ex_row else 'internal'
        rec['bars'].append(bar)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tickers', help='comma separated tickers')
    ap.add_argument('--tickers-file', help='one ticker per line')
    ap.add_argument('--coverage', help='coverage.json: take every name with state no_bars')
    ap.add_argument('--dead', help='comma separated extra tickers (the dead-series names)')
    ap.add_argument('--also-in', dest='also_in', default=None,
                    help='a previous history.json: every name it already carries bars for '
                         'is asked again, so a series that grew keeps its source')
    ap.add_argument('--from', dest='date_from', default=None)
    ap.add_argument('--to', dest='date_to', default=None)
    ap.add_argument('--exchange-hlc', default=None,
                    help='hlc_sessions.json from the chain, used as the verification side')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    symbols = []
    if a.tickers:
        symbols += [s.strip().upper() for s in a.tickers.split(',') if s.strip()]
    if a.tickers_file:
        symbols += [l.strip().upper() for l in open(a.tickers_file) if l.strip()]
    if a.coverage:
        cov = json.load(open(a.coverage))
        symbols += [k for k, v in cov['names'].items() if v.get('state') == 'no_bars']
    if a.dead:
        symbols += [s.strip().upper() for s in a.dead.split(',') if s.strip()]
    if a.also_in:
        # A name the source already serves keeps being asked for: without this, a name that
        # Mubasher filled yesterday counts as computable today, is never asked again, and the
        # panel falls back to the short primary series. The file only shrinks that way.
        try:
            prev = json.load(open(a.also_in))
        except (OSError, ValueError):
            prev = {}
        for k, v in (prev.get('names') or {}).items():
            if isinstance(v, dict) and v.get('bars'):
                symbols.append(str(k).strip().upper())
    symbols = list(dict.fromkeys(symbols))
    if not symbols:
        sys.exit('no tickers given')

    exchange = {}
    if a.exchange_hlc:
        doc = json.load(open(a.exchange_hlc))
        for sym, h in (doc.get('tickers') or {}).items():
            exchange[sym] = {d: {'h': h['h'][i], 'l': h['l'][i], 'c': h['c'][i], 'v': h['v'][i]}
                             for i, d in enumerate(h['d'])}
        # The bulletin is the record of which sessions have closed. The source serves a bar
        # for the session that is still open (on 2026-12-24 at 12:10 UTC it returned a 24/12
        # bar forty minutes before the close), and writing that bar makes the panel guard see
        # a "future" session. Nothing after the newest closed session in the bulletin is
        # written unless --to says otherwise.
        closed_days = set()
        for rows_by_day in exchange.values():
            closed_days.update(rows_by_day.keys())
        if closed_days and not a.date_to:
            a.date_to = max(closed_days)
            print('history: writing up to the newest closed session in the bulletin: %s' % a.date_to)

    out = {'schema': 'egx-history-v1',
           'source': SOURCE,
           'source_note': ('Mubasher Info companyPrices/chartData. Personal use with '
                           'attribution; no commercial use without written permission.'),
           'generated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
           'window': {'from': a.date_from, 'to': a.date_to},
           'names': {}}

    for i, sym in enumerate(symbols, 1):
        rows, err = fetch(sym)
        if rows is None:
            out['names'][sym] = {'source': SOURCE, 'symbol': sym, 'error': err,
                                 'bars': [], 'refused': []}
        else:
            out['names'][sym] = build(sym, rows, exchange.get(sym), a.date_from, a.date_to)
        rec = out['names'][sym]
        print('%3d/%d %-6s bars=%-5d refused=%-3d %s' % (
            i, len(symbols), sym, len(rec.get('bars') or []), len(rec.get('refused') or []),
            rec.get('error') or ('%s..%s' % (rec.get('first'), rec.get('last')))), flush=True)
        if i < len(symbols):
            time.sleep(PAUSE)

    names = out['names']
    out['summary'] = {
        'names': len(names),
        'names_with_bars': sum(1 for r in names.values() if r.get('bars')),
        'names_without_bars': sorted(s for s, r in names.items() if not r.get('bars')),
        'bars_written': sum(len(r.get('bars') or []) for r in names.values()),
        'bars_refused': sum(len(r.get('refused') or []) for r in names.values()),
        'bars_close_only': sum(1 for r in names.values() for b in (r.get('bars') or [])
                               if b.get('high') is None),
        'bars_checked_against_exchange': sum(
            1 for r in names.values() for b in (r.get('bars') or [])
            if b.get('verified_by') == 'exchange-bulletin'),
    }
    json.dump(out, open(a.out, 'w'), indent=1)
    print('wrote %s: %s' % (a.out, json.dumps(out['summary'])))


if __name__ == '__main__':
    main()
