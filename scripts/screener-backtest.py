#!/usr/bin/env python3
"""screener-backtest.py - grade TradingView screener criteria on the EGX panel.

Reuses scripts/indicator-backtest.py for the panel, the forward returns, the
benchmark, the excess-return statistics and the persistence measure, so a number
produced here is directly comparable with the indicator rows on the page.

Two stages:
  --compute   build the per-ticker point-in-time value grid for every criterion and
              save it to an .npz (slow: the field functions loop over sessions)
  --run       turn each criterion into a selection rule, build the event grid, and
              call the harness's own stats()/persistence()

Rule types
  quintile_hi / quintile_lo : the session's own cross-sectional top / bottom quintile
  thr                       : a fixed vendor threshold (RSI 70/30, MFI 80/20, ...)
  event                     : a boolean pattern or membership selection
"""
import argparse
import importlib.util
import json
import os
import sys

import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get('REPO', '/workspace/repo')


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


bt = load_module(os.path.join(REPO, 'scripts', 'indicator-backtest.py'), 'bt')
sf = load_module(os.path.join(HERE, 'screener-fields.py'), 'sf')

# ------------------------------------------------------------------ rules
# numeric fields -> both quintiles
QUINTILE_FIELDS = [
    'AverageDailyRange', 'AverageDayRangePercent', 'AverageTrueRange', 'AverageTrueRangePercent',
    'Momentum', 'RateOfChange', 'Price', 'Open', 'Change', 'ChangeAbs', 'ChangeFromOpen',
    'ChangeFromOpenAbs', 'Gap', 'Volume', 'VolumeChange', 'VolumeChangeAbs', 'VolumePrice',
    'RelativeVolume', 'Performance', 'Volatility', 'Beta',
]

# signal-style fields -> the vendor's own threshold, both directions
THRESHOLD_RULES = {
    'RelativeStrengthIndex': [(70, '>', 'RSI(14) > 70 (overbought)'), (30, '<', 'RSI(14) < 30 (oversold)')],
    'WilliamsPercentRange': [(-20, '>', 'W%R(14) > -20 (overbought)'), (-80, '<', 'W%R(14) < -80 (oversold)')],
    'MoneyFlow': [(80, '>', 'MFI(14) > 80'), (20, '<', 'MFI(14) < 20')],
    'UltimateOscillator': [(70, '>', 'UO(7/14/28) > 70'), (30, '<', 'UO(7/14/28) < 30')],
    'AverageDirectionalIndex': [(25, '>', 'ADX(14) > 25 (trending)'), (20, '<', 'ADX(14) < 20 (range)')],
    'ChaikinMoneyFlow': [(0.1, '>', 'CMF(20) > +0.10'), (-0.1, '<', 'CMF(20) < -0.10')],
    'AwesomeOscillator': [(0, '>', 'AO > 0'), (0, '<', 'AO < 0')],
    'BBPower': [(0, '>', 'BBPower > 0'), (0, '<', 'BBPower < 0')],
    'DirectionalMovementIndex': [(0, '>', 'DMI > 0 (+DI above -DI)'), (0, '<', 'DMI < 0 (-DI above +DI)')],
    'Ema': [(0, '>', 'close above EMA(14)'), (0, '<', 'close below EMA(14)')],
    'Ma': [(0, '>', 'close above SMA(14)'), (0, '<', 'close below SMA(14)')],
    'Psar': [(0, '>', 'close above PSAR'), (0, '<', 'close below PSAR')],
    'VolumeWeightedAveragePrice': [(0, '>', 'close above 20-session VWAP'), (0, '<', 'close below 20-session VWAP')],
    'VolumeWeightedMovingAverage': [(0, '>', 'close above VWMA(20)'), (0, '<', 'close below VWMA(20)')],
    'RatingMa': [(8, '>=', 'MA rating >= +8 of 12 (strong buy)'), (-8, '<=', 'MA rating <= -8 of 12 (strong sell)')],
    'RatingOscillators': [(5, '>=', 'oscillator rating >= +5 of 8 (buy)'), (-5, '<=', 'oscillator rating <= -5 of 8 (sell)')],
    'TechnicalRating': [(50, '>=', 'overall technical rating >= +50 (buy)'), (-50, '<=', 'overall technical rating <= -50 (sell)')],
}


def grids_for(panel_path, out_path, only=None, budget=None):
    pn = bt.load_panel(panel_path)
    n, m = pn['n'], pn['m']
    G = pn['G']
    res = {}
    pats = {}
    if os.path.exists(out_path):                      # merge into an existing grid file
        old = np.load(out_path)
        for k in old.files:
            if k.startswith('V_'):
                res[k[2:]] = old[k]
            elif k.startswith('P_'):
                pats[k[2:]] = old[k]
        print('merged %d existing grids' % (len(res) + len(pats)), flush=True)

    def build(fn):
        V = np.full((n, m), np.nan)
        for i, t in enumerate(pn['tickers']):
            rows = pn['P'][t]
            o = np.array([r[1] for r in rows]); h = np.array([r[2] for r in rows])
            l = np.array([r[3] for r in rows]); c = np.array([r[4] for r in rows])
            v = np.array([r[5] for r in rows])
            try:
                vals = fn(o, h, l, c, v)
            except Exception as exc:                      # noqa: BLE001
                print('skip %s: %s' % (t, exc), file=sys.stderr)
                continue
            vals = np.asarray(vals, dtype=float)
            for k, d in enumerate([r[0] for r in rows]):
                if np.isfinite(vals[k]):
                    V[i, pn['didx'][d]] = vals[k]
        return V

    # panel returns, for the beta criterion
    with np.errstate(all='ignore'):
        R = np.full((n, m), np.nan)
        R[:, 1:] = G['close'][:, 1:] / G['close'][:, :-1] - 1.0
    Rf = np.where(np.isfinite(R), R, 0.0)
    has = np.isfinite(R)
    mkt = np.full(m, np.nan)
    for j in range(m):
        col = R[has[:, j], j]
        if col.size >= 20:
            mkt[j] = col.mean()
    mktf = np.where(np.isfinite(mkt), mkt, 0.0)
    # rolling 250-session beta, zero-filled missing sessions, at least 150 real ones
    W = 250
    cnt = np.zeros((n, m)); sxy = np.zeros((n, m)); sxx = np.zeros((n, m))
    for j in range(m):
        x = mktf[j]; 
        cnt[:, j] = has[:, j]
        sxy[:, j] = Rf[:, j] * x
        sxx[:, j] = x * x
    def roll(A):
        out = np.zeros((n, m))
        cs = np.cumsum(A, axis=1)
        out[:, W:] = cs[:, W:] - cs[:, :-W]
        out[:, :W] = cs[:, :W]
        return out
    # proper rolling sum with window W
    def rollW(A):
        out = np.full((n, m), np.nan)
        cs = np.cumsum(A, axis=1)
        out[:, W - 1:] = cs[:, W - 1:]
        out[:, W:] = cs[:, W:] - cs[:, :-W]
        return out
    c_cnt = rollW(cnt); c_xy = rollW(sxy); c_xx = rollW(sxx)
    with np.errstate(all='ignore'):
        beta = c_xy / c_xx
    beta[c_cnt < 150] = np.nan
    res['Beta'] = beta

    t0 = time.time()
    for name, fn in sf.FIELDS.items():
        if name == 'Beta':
            continue
        if only and name not in only:
            continue
        if budget and time.time() - t0 > budget:
            print('budget reached; writing what is computed', flush=True)
            break
        print('computing', name, flush=True)
        res[name] = build(fn)

    for name, fn in sf.PATTERNS.items():
        if name in pats:
            continue
        if budget and time.time() - t0 > budget:
            print('budget reached; writing what is computed', flush=True)
            break
        print('computing pattern', name, flush=True)
        pats[name] = build(lambda o, h, l, c, v, fn=fn: np.asarray(fn(o, h, l, c, v), dtype=float))

    np.savez_compressed(out_path, meta=json.dumps(dict(
        dates=pn['dates'], tickers=pn['tickers'], n=n, m=m,
        window_start=pn['dates'][pn['didx'].get('2007-12-10', 0)])),
        **{('V_' + k): v for k, v in res.items()},
        **{('P_' + k): v for k, v in pats.items()})


def fast_persist(pn, ev, window):
    """Same measure as bt.persistence(), vectorised."""
    G = pn['G']; closes = G['close']; lows = G['low']; opens = G['open']; m = pn['m']
    idx = np.argwhere(ev & window[None, :] & pn['liquid'])
    if idx.size == 0:
        return dict(n=0, held=None, mae=None)
    i = idx[:, 0]; j = idx[:, 1]
    ok = (j + 1) < m
    i, j = i[ok], j[ok]
    entry = opens[i, j + 1]
    good = np.isfinite(entry) & (entry > 0)
    i, j, entry = i[good], j[good], entry[good]
    if entry.size == 0:
        return dict(n=0, held=None, mae=None)
    K = 20
    cmat = np.full((entry.size, K), np.nan)
    lmat = np.full((entry.size, K), np.nan)
    for k in range(K):
        jj = j + 2 + k
        valid = jj < m
        cmat[valid, k] = closes[i[valid], jj[valid]]
        lmat[valid, k] = lows[i[valid], jj[valid]]
    cnt = np.isfinite(cmat).sum(axis=1)
    keep = cnt >= 5
    if not keep.any():
        return dict(n=0, held=None, mae=None)
    cmat = cmat[keep]; lmat = lmat[keep]; entry = entry[keep]
    above = np.where(np.isfinite(cmat), cmat > entry[:, None], np.nan)
    held = np.nanmean(above, axis=1)
    with np.errstate(all='ignore'):
        mae = (np.nanmin(np.where(np.isfinite(lmat), lmat, np.inf), axis=1) - entry) / entry * 100
    mae = mae[np.isfinite(mae)]
    return dict(n=int(entry.size), held=round(float(np.mean(held)), 3),
                mae=round(float(np.mean(mae)), 2) if mae.size else None)


def grade(ex5, t5, n5):
    if n5 is None or n5 < 100 or t5 is None or abs(t5) < 2:
        return 'دليل غير كاف'
    if ex5 >= 0.90:
        return 'ممتاز'
    if ex5 >= 0.60:
        return 'جيد جدا'
    if ex5 >= 0.40:
        return 'جيد'
    if ex5 >= 0.20:
        return 'مقبول'
    if ex5 >= 0:
        return 'ضعيف'
    return 'ضعيف جدا'


def run(npz_path, panel_path, rules_out, only=None):
    pn = bt.load_panel(panel_path)
    z = np.load(npz_path)
    m = pn['m']
    lo = pn['didx'].get('2007-12-10', 0)
    window = np.zeros(m, dtype=bool); window[lo:] = True

    def evaluate(V, mode, thr=None, op=None):
        ev = np.zeros((pn['n'], m), dtype=bool)
        if mode in ('quintile_hi', 'quintile_lo'):
            for j in range(m):
                col = V[:, j]
                ok = np.isfinite(col)
                if ok.sum() < 30:
                    continue
                p20, p80 = np.percentile(col[ok], [20, 80])
                cut = p80 if mode == 'quintile_hi' else p20
                # strict inequality: fields with a mass at zero (unchanged session,
                # zero gap) would otherwise put half the panel in the "top quintile"
                sel = np.isfinite(col) & ((col > cut) if mode == 'quintile_hi' else (col < cut))
                ev[:, j] = sel
        elif mode == 'thr':
            with np.errstate(all='ignore'):
                ev = np.isfinite(V) & ((V > thr) if op == '>' else (V < thr) if op == '<'
                                       else (V >= thr) if op == '>=' else (V <= thr))
        else:                                   # boolean event
            ev = np.isfinite(V) & (V > 0.5)
        return ev

    rows = []
    def add(cid, criterion, rule, mode, thr=None, op=None, key=None, note=''):
        V = z[key if key else 'V_' + cid]
        ev = evaluate(V, mode, thr, op)
        st = bt.stats(pn, ev, window)
        ps = fast_persist(pn, ev, window)
        live = ev & window[None, :] & pn['liquid']
        names = int((live.any(axis=1)).sum())
        s5 = st[5]
        rows.append(dict(
            id=cid, criterion=criterion, rule=rule,
            n5=s5['n'], ex5=s5['ex'], t5=s5['t'], med5=s5['med'], hit5=s5['hit'],
            h1_5=s5['h1'], h2_5=s5['h2'],
            ex10=st[10]['ex'], t10=st[10]['t'], h1_10=st[10]['h1'], h2_10=st[10]['h2'],
            ex20=st[20]['ex'], t20=st[20]['t'], h1_20=st[20]['h1'], h2_20=st[20]['h2'],
            held=ps['held'], mae=ps['mae'], names=names,
            grade=grade(s5['ex'], s5['t'], s5['n']),
            note=(sf.NOTES.get(cid, '') + (' ' if sf.NOTES.get(cid) and note else '') + note).strip(),
        ))
        r = rows[-1]
        print('%-28s %-46s n %6d ex5 %s t5 %s -> %s' % (cid, rule[:46], r['n5'], r['ex5'], r['t5'], r['grade']), flush=True)

    for cid in QUINTILE_FIELDS:
        if only and cid not in only:
            continue
        if 'V_' + cid not in z:
            continue
        add(cid, cid, 'top quintile of the session cross-section', 'quintile_hi')
        add(cid, cid, 'bottom quintile of the session cross-section', 'quintile_lo')

    for cid, rules in THRESHOLD_RULES.items():
        if only and cid not in only:
            continue
        if 'V_' + cid not in z:
            continue
        for thr, op, text in rules:
            add(cid, cid, text, 'thr', thr, op)

    for name in sf.PATTERNS:
        if only and name not in only:
            continue
        if 'P_' + name not in z:
            continue
        add('Pattern:' + name, 'Pattern', 'candlestick pattern fires (%s)' % name, 'event', key='P_' + name,
            note='vendor pattern detector not published; textbook definition')

    json.dump(rows, open(rules_out, 'w'), indent=1)
    print('wrote', rules_out, len(rows), 'rows')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', default='/workspace/run/panel.csv.gz')
    ap.add_argument('--npz', default='/workspace/run/grids.npz')
    ap.add_argument('--out', default='/workspace/run/results.json')
    ap.add_argument('--compute', action='store_true')
    ap.add_argument('--run', action='store_true')
    ap.add_argument('--only', default='')
    ap.add_argument('--budget', type=float, default=None)
    a = ap.parse_args()
    only = [x for x in a.only.split(',') if x] or None
    if a.compute:
        grids_for(a.panel, a.npz, only, a.budget)
    if a.run:
        run(a.npz, a.panel, a.out, only)
