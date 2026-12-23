#!/usr/bin/env python3
"""Build levels.json - support, resistance and trend duration - from the panel this run built.

The file that used to arrive from outside the chain was made by a script whose whole method is
written into the file it produced: swing pivots with a 2-bar fractal over a 180-session
lookback, clustered at 1.5%, and trend duration as the count of consecutive sessions with the
close above or below SMA50 / SMA200. This is that method, unchanged, fed from the same
twenty-year panel the chain already builds (build-panel.py fetches range=20y, about 4,970
sessions from 2006-12-21) plus the session append_session.py just closed.

Two things it will not do: write a file whose last bar is not the session this run produced,
and invent a number where the panel has none. It exits non-zero in the first case so the run
fails loudly, and leaves the previous levels.json in place.
"""
import argparse
import csv
import datetime
import gzip
import json
import os
import sys

LOOKBACK = 180
FRACTAL = 2
CLUSTER_TOL = 0.015
TOP = 3


def die(msg, code=2):
    print('build-levels: ' + msg, file=sys.stderr)
    sys.exit(code)


def open_maybe_gz(path):
    return gzip.open(path, 'rt') if path.endswith('.gz') else open(path, 'r')


def load_panel(path):
    need = {'ticker', 'date', 'open', 'high', 'low', 'close', 'volume'}
    series = {}
    with open_maybe_gz(path) as f:
        rd = csv.DictReader(f)
        if not need.issubset(set(rd.fieldnames or [])):
            die('panel is missing columns: ' + ', '.join(sorted(need - set(rd.fieldnames or []))))
        for r in rd:
            series.setdefault(r['ticker'], []).append([
                r['date'], float(r['open']), float(r['high']), float(r['low']),
                float(r['close']), int(float(r['volume'] or 0))])
    if not series:
        die('panel has no rows')
    for t in series:
        series[t].sort(key=lambda b: b[0])
    return series


def sma(vals, n):
    out = [None] * len(vals)
    s = 0.0
    for i, v in enumerate(vals):
        s += v
        if i >= n:
            s -= vals[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def pivots(bars, k=FRACTAL, lookback=LOOKBACK):
    n = len(bars)
    start = max(k, n - lookback)
    highs, lows = [], []
    for i in range(start, n - k):
        h = bars[i][2]
        l = bars[i][3]
        if all(bars[j][2] <= h for j in range(i - k, i + k + 1) if j != i):
            highs.append((i, h))
        if all(bars[j][3] >= l for j in range(i - k, i + k + 1) if j != i):
            lows.append((i, l))
    return highs, lows


def cluster(levels, tol=CLUSTER_TOL):
    out = []
    for idx, price in levels:
        hit = None
        for o in out:
            if abs(o['p'] - price) / price <= tol:
                hit = o
                break
        if hit:
            hit['n'] += 1
            if idx > hit['idx']:
                hit['idx'] = idx
                hit['p'] = price
        else:
            out.append({'p': price, 'idx': idx, 'n': 1})
    return out


def run(series):
    res = {}
    for tick, bars in series.items():
        bars = [b for b in bars if b and b[4] is not None]
        if not tick or len(bars) < 60:
            continue
        closes = [b[4] for b in bars]
        close = closes[-1]
        asof = bars[-1][0]
        s50 = sma(closes, 50)
        s200 = sma(closes, 200)
        above50 = 0
        for i in range(len(closes) - 1, -1, -1):
            if s50[i] is not None and closes[i] > s50[i]:
                above50 += 1
            else:
                break
        below50 = 0
        for i in range(len(closes) - 1, -1, -1):
            if s50[i] is not None and closes[i] < s50[i]:
                below50 += 1
            else:
                break
        above200 = 0
        for i in range(len(closes) - 1, -1, -1):
            if s200[i] is not None and closes[i] > s200[i]:
                above200 += 1
            else:
                break
        highs, lows = pivots(bars)
        sup = [c for c in cluster(lows) if c['p'] < close]
        rsi = [c for c in cluster(highs) if c['p'] > close]
        sup.sort(key=lambda c: -c['p'])
        rsi.sort(key=lambda c: c['p'])
        pack = lambda c: {'p': round(c['p'], 2), 'd': bars[c['idx']][0], 'n': c['n']}
        res[tick] = {'asof': asof, 'close': round(close, 2), 'bars': len(bars),
                     'a50': above50, 'b50': below50, 'a200': above200,
                     'sup': [pack(c) for c in sup[:TOP]], 'res': [pack(c) for c in rsi[:TOP]]}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--out', default='levels.json')
    ap.add_argument('--signals', default='signals.json',
                    help='the run session comes from this file; the file written must match it')
    a = ap.parse_args()

    series = load_panel(a.panel)
    # no support level is computed across a bar the panel cannot justify
    try:
        with open(os.path.join(os.path.dirname(a.out) or '.', 'quarantine.json'), encoding='utf-8') as f:
            _q = json.load(f)
        for _t, _e in _q.items():
            if _t != 'note' and isinstance(_e, dict) and _e.get('exclude'):
                series.pop(_t, None)
                print('quarantine: %s kept out of levels (%s)' % (_t, _e.get('since')))
    except FileNotFoundError:
        pass
    # A session the history source prints with a close and no high/low is a session with no
    # range: pivots taken from it would be pivots of a gap. A name whose lookback window holds
    # one of those gets no levels at all, and is named here instead of being given a number.
    no_levels = {}
    rmp = os.path.join(os.path.dirname(a.out) or '.', 'history-range-missing.json')
    try:
        with open(rmp, encoding='utf-8') as f:
            _rm = json.load(f)
    except FileNotFoundError:
        _rm = {}
    for _t, _rec in _rm.items():
        bars = series.get(_t)
        if not bars:
            continue
        window_start = bars[-LOOKBACK][0] if len(bars) >= LOOKBACK else bars[0][0]
        bad = [d for d in (_rec.get('dates') or []) if d >= window_start]
        if bad:
            series.pop(_t, None)
            no_levels[_t] = {'reason': 'session with a close but no high/low inside the %d-session '
                                       'lookback' % LOOKBACK, 'sessions': _rec.get('sessions'),
                             'last': _rec.get('last')}
            print('levels: %s not computable (%s, last %s)' % (_t, no_levels[_t]['reason'],
                                                               _rec.get('last')))
    tickers = run(series)
    if not tickers:
        die('no ticker had enough bars to build levels')
    session = max(v['asof'] for v in tickers.values())
    first = min(bars[0][0] for bars in series.values() if bars)

    # the same wording the shipped file carried, with the range it actually covers
    out = {
        'generated_at': datetime.datetime.now(datetime.timezone.utc)
                        .isoformat(timespec='seconds').replace('+00:00', 'Z'),
        'asof': session,
        'source': ('corrected twenty-year daily panel (%s..%s, corporate actions repaired); '
                   'pivots = 2-bar fractal, 180-session lookback, clustered at 1.5%%' % (first, session)),
        'method': ('support/resistance from swing pivots; trend duration = consecutive sessions '
                   'with close above SMA50 / SMA200 on the same bars'),
        'count': len(tickers),
        'tickers': tickers,
    }
    if no_levels:
        out['not_computable'] = no_levels

    want = None
    if a.signals and os.path.exists(a.signals):
        try:
            with open(a.signals, encoding='utf-8') as f:
                want = json.load(f).get('asof')
        except Exception as e:
            die('cannot read the run session from %s: %s' % (a.signals, e))

    if want and session != want:
        die('panel ends on %s but this run is %s - refusing to write %s'
            % (session, want, a.out), 3)

    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print('wrote %s (%d bytes) - asof %s - %d tickers'
          % (a.out, os.path.getsize(a.out), session, len(tickers)))


if __name__ == '__main__':
    main()
