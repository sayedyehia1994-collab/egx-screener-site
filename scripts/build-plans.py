#!/usr/bin/env python3
"""Entry, stop and target for every ticker on the panel — the same measurement the
indicators group uses, applied to the whole board.

This is `_trade_plan()` from scripts/refresh-signals.py, unchanged in its rules, run
over every ticker instead of only the ones an indicator voted for:

  entry   the higher of the 20-session high (today excluded) and last week's high
  stop    the nearest invalidation: the most recent swing low (a low that is the
          minimum of its own 7-bar window, searched over the last 25 bars) or
          entry - 2*ATR14, whichever sits closer to the entry; if that lands at or
          above the entry, entry - 1.5*ATR14
  target  the first swing high above the entry (a high that is the maximum of its
          7-bar window, searched over the last 60 bars) when it is within 3R,
          otherwise entry + 2*risk

It refuses to print a level rather than invent one: fewer than 60 bars, a last bar
whose close sits outside its own range, a one-bar jump beyond 40%, or a series that
does not reach the session being priced.

usage: build-plans.py [--root .] [--ohlc ohlc.json] [--session YYYY-MM-DD] [--out plans.json]
"""
import argparse
import json
import os
import sys


def plan(series, session):
    d = series.get('d') or []
    o = series.get('o') or []
    h = series.get('h') or []
    l = series.get('l') or []
    c = series.get('c') or []
    v = series.get('v') or []
    n = len(c)
    if n < 60:
        return {'suspect': 'بارات أقل من ٦٠ جلسة (%d)' % n}
    if session and str(d[-1])[:10] != session:
        return {'suspect': 'آخر بار %s مش جلسة %s' % (str(d[-1])[:10], session)}
    for k in range(max(0, n - 5), n):
        if l[k] > c[k] + 1e-9 or h[k] < c[k] - 1e-9 or l[k] > h[k] + 1e-9:
            return {'suspect': 'البيانات مش متسقة في آخر جلسة (الإغلاق بره مدى الجلسة)'}
    if n > 1 and abs(c[-1] / c[-2] - 1) > 0.40:
        return {'suspect': 'قفزة أكبر من 40% في جلسة واحدة، غالباً إجراء على رأس المال مش متصلح'}

    hh20 = max(h[-21:-1]) if n > 21 else None
    wk = min(5, n - 1)
    pw = max(h[-wk - 1:-1]) if n > wk + 1 else None
    cands = []
    if hh20:
        cands.append((hh20, 'قمة 20 جلسة'))
    if pw:
        cands.append((pw, 'قمة الأسبوع اللي فات'))
    if not cands:
        return {'suspect': 'مفيش قمة متقاسة في آخر ٢٠ جلسة'}
    entry, label = max(cands, key=lambda x: x[0])

    tr = [0.0] * n
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    atr = sum(tr[-14:]) / 14.0 if n > 15 else None

    swing = None
    for i in range(n - 3, max(2, n - 25), -1):
        if l[i] == min(l[i - 3:i + 4]):
            swing = l[i]
            break
    stops = []
    if swing and swing < entry:
        stops.append(swing)
    if atr:
        stops.append(entry - 2.0 * atr)
    if not stops:
        return {'suspect': 'مفيش قاع متأرجح ولا ATR يتحسب منهم الوقف'}
    stop = max(stops) if len(stops) > 1 else stops[0]
    if stop >= entry:
        stop = entry - 1.5 * atr if atr else entry * 0.95
    risk = entry - stop
    if risk <= 0:
        return {'suspect': 'المخاطرة صفر أو سالبة'}

    res = None
    for i in range(n - 3, max(2, n - 60), -1):
        if h[i] == max(h[i - 3:i + 4]) and h[i] > entry * 1.005:
            res = h[i]
            break
    # the first measured resistance is the target only when it pays for the risk;
    # below 1R the plan loses by construction, so use the 2R measured move instead
    if res and res <= entry + 3 * risk and (res - entry) >= risk:
        target, tlabel = res, 'أول قمة متقاسة'
    else:
        target, tlabel = entry + 2 * risk, 'هدف 2R'
    rr = (target - entry) / risk
    e2, s2, t2 = round(entry, 2), round(stop, 2), round(target, 2)
    if not (s2 < e2 < t2):
        return {'suspect': 'السعر صغير جدًا لتحسب له مستويات'}
    return {'entry': e2, 'entry_label': label, 'stop': s2,
            'stop_pct': round((entry - stop) / entry * 100, 1),
            'target': t2, 'target_label': tlabel, 'target_pct': round((target - entry) / entry * 100, 1),
            'rr': round(rr, 1), 'atr': round(atr, 2) if atr else None,
            'last': str(d[-1])[:10], 'close': round(c[-1], 2),
            'entry_gap_pct': round((entry / c[-1] - 1) * 100, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--ohlc', default='ohlc.json')
    ap.add_argument('--bars', default='ohlc', choices=['ohlc', 'chart-data', 'auto'])
    ap.add_argument('--session', default=None)
    ap.add_argument('--out', default='plans.json')
    ap.add_argument('--overlay', default='indicators.json',
                    help='plans already measured on the panel win over the recomputed ones')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    root = a.root
    if a.bars == 'auto':
        # ohlc.json is written by every run. chart-data-index.json is not written by anything
        # in this repo, so it stopped at 2026-12-23 and dragged plans.json's asof with it: the
        # page showed a 23/12 plan under a 24/12 session. The session now comes from ohlc.json,
        # and ohlc wins for every name it carries; chart-data only fills the names it does not.
        # plan() still refuses any series that does not reach the session, so a stale chart
        # series shows as a written reason, never as a level.
        try:
            with open(os.path.join(root, a.ohlc), encoding='utf-8') as f:
                oh = json.load(f)
        except Exception:
            oh = {}
        tickers = dict(oh.get('tickers') or {})
        session = a.session or str(oh.get('asof') or '')[:10] or None
        if not session:
            best = ''
            for ser in tickers.values():
                d = ser.get('d') or []
                if d and str(d[-1])[:10] > best:
                    best = str(d[-1])[:10]
            session = best or None
        try:
            with open(os.path.join(root, 'chart-data-index.json'), encoding='utf-8') as f:
                ix = json.load(f)
            dates = ix.get('dates') or []
            cdir = os.path.join(root, 'chart-data')
            if os.path.isdir(cdir):
                for fn in sorted(os.listdir(cdir)):
                    if not fn.endswith('.json'):
                        continue
                    tk = fn[:-5]
                    if tk in tickers:
                        continue
                    try:
                        with open(os.path.join(cdir, fn), encoding='utf-8') as f:
                            b = json.load(f)
                    except Exception:
                        continue
                    idx = b.get('i') or []
                    tickers[tk] = {'d': [dates[i] if 0 <= i < len(dates) else '' for i in idx],
                                   'o': b.get('o') or [], 'h': b.get('h') or [],
                                   'l': b.get('l') or [], 'c': b.get('c') or [], 'v': b.get('v') or []}
        except Exception:
            pass
    elif a.bars == 'chart-data':
        # the per-ticker chart series carries o/h/l/c/v and runs to the session the page draws
        with open(os.path.join(root, 'chart-data-index.json'), encoding='utf-8') as f:
            ix = json.load(f)
        dates = ix['dates']
        session = a.session or str(ix.get('asof') or '')[:10] or None
        tickers = {}
        cdir = os.path.join(root, 'chart-data')
        for fn in sorted(os.listdir(cdir)):
            if not fn.endswith('.json'):
                continue
            tk = fn[:-5]
            try:
                with open(os.path.join(cdir, fn), encoding='utf-8') as f:
                    b = json.load(f)
            except Exception:
                continue
            idx = b.get('i') or []
            ser = {'d': [dates[i] if 0 <= i < len(dates) else '' for i in idx],
                   'o': b.get('o') or [], 'h': b.get('h') or [],
                   'l': b.get('l') or [], 'c': b.get('c') or [], 'v': b.get('v') or []}
            tickers[tk] = ser
    else:
        with open(os.path.join(root, a.ohlc), encoding='utf-8') as f:
            ohlc = json.load(f)
        session = a.session or str(ohlc.get('asof') or '')[:10] or None
        tickers = ohlc.get('tickers') or {}
    out = {}
    for tk, ser in tickers.items():
        out[tk] = plan(ser, session)
    overlaid = 0
    if a.overlay and os.path.exists(os.path.join(root, a.overlay)):
        try:
            with open(os.path.join(root, a.overlay), encoding='utf-8') as f:
                ind = json.load(f)
            for r in ((ind.get('consensus') or {}).get('rows') or []):
                t, pl = r.get('t'), r.get('plan') or {}
                if not t or 'entry' not in pl:
                    continue
                keep = {k: pl.get(k) for k in ('entry', 'entry_label', 'stop', 'stop_pct',
                                               'target', 'target_pct', 'rr', 'atr') if pl.get(k) is not None}
                # a plan that pays less than 1R loses by construction: the target is the 2R
                # measured move, exactly like plan() above, whatever the overlay carried
                _e, _s = keep.get('entry'), keep.get('stop')
                if _e is not None and _s is not None and _e > _s:
                    _risk = _e - _s
                    if (keep.get('rr') or 0) < 1 or (keep.get('target') or 0) <= _e + _risk:
                        keep['target'] = round(_e + 2 * _risk, 2)
                        keep['target_pct'] = round((keep['target'] - _e) / _e * 100, 1)
                        keep['rr'] = 2.0
                        keep['target_label'] = 'هدف 2R'
                    else:
                        keep['target_label'] = 'أول قمة متقاسة' if (keep.get('rr') or 0) < 1.99 else 'هدف 2R'
                else:
                    keep['target_label'] = 'أول قمة متقاسة' if (pl.get('rr') or 0) < 1.99 else 'هدف 2R'
                keep['source'] = 'panel'
                prev = out.get(t) or {}
                if 'close' in prev and prev['close']:
                    keep['close'] = prev['close']
                    keep['entry_gap_pct'] = round((pl['entry'] / prev['close'] - 1) * 100, 1)
                keep['last'] = prev.get('last')
                out[t] = keep
                overlaid += 1
        except Exception as e:
            print('overlay skipped:', e)
    plans = sum(1 for r in out.values() if 'entry' in r)
    body = json.dumps({'asof': session, 'source': 'ohlc.json bars · _trade_plan rules (entry/stop/target)',
                       'count': len(out), 'with_levels': plans, 'tickers': out},
                      ensure_ascii=False, separators=(',', ':'))
    if a.dry_run:
        print('would write %d bytes · %d tickers · %d with levels' % (len(body), len(out), plans))
        return 0
    with open(os.path.join(root, a.out), 'w', encoding='utf-8') as f:
        f.write(body)
    print('wrote %s: %d tickers · %d with levels · %d from the panel · session %s'
          % (a.out, len(out), plans, overlaid, session))
    return 0


if __name__ == '__main__':
    sys.exit(main())
