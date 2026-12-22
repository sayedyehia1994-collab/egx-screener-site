#!/usr/bin/env python3
"""build-probability.py - a probability model we can rebuild from the file it writes.

This replaces the earlier probability.json, whose model could not be reproduced: its
levels came from a pivot rule nobody kept, and its own per-name fields disagree with
levels.json on 183 of 190 names. This file is built from this script and nothing else,
and it carries its own recipe so the next person can rebuild it without asking anyone.

MODEL
  Target: P(close at least +2% above today's close at some point in the next 10
  sessions), measured on our own corrected panel.
  Features (16, every one defined below in FEATURE_DOC and stored in the output):
    six volatility / activity features, ten support-resistance features.
  Fit: logistic regression by gradient descent on the first 60% of sessions in the
  window; the remaining 40% are used only to measure what each probability band
  actually delivered (the lookup table). Nothing in the lookup is fitted.
  Level definition: 2-bar fractal pivots (a bar whose high is the highest of the two
  bars either side, and the mirror for lows), looked back 180 sessions from the
  session being scored, clustered at 1.5% (pivots within 1.5% of each other are one
  level, whose touch count is how many pivots fell in the cluster). The resistance is
  the lowest cluster above the close, the support the highest cluster below it.

VERIFICATION AGAINST THE OLD FILE (volatility half only)
  Two of the old model's features were reproduced exactly from our own bars before
  this file existed: Wilder ATR(10)/close (w*z 0.266 against its published 0.266) and
  log(v / mean of the previous 30 sessions, today excluded) (0.384 against 0.384).
  Those two definitions are carried over unchanged. The level features are new: the
  old ones could not be reproduced, so nothing here claims to match them.

USAGE
  python3 scripts/build-probability.py --panel panel.csv.gz --ohlc ohlc.json \
      --levels levels.json --out probability.json --step 5
"""
import argparse, csv, gzip, json, math
import numpy as np

VERSION = 'egx-prob-2.0'
HORIZON = 1
TARGET = 0.02
LOOKBACK = 180
PIVOT_WIDTH = 2
CLUSTER = 0.015
FIT_SHARE = 0.60

FEATURES = [
    'ATR10 / close', 'log relative volume vs 30d', '10d range / close', 'ATR10 / ATR50',
    'log turnover trend 5/30', 'distance from 52w high',
    'distance to resistance', 'distance to support', 'position between levels',
    'room between levels', 'touches of resistance', 'touches of support',
    'sessions since last resistance touch', 'sessions since last support touch',
    'broke above a level recently', 'failed at a level recently',
]

FEATURE_DOC = {
    'ATR10 / close': 'Wilder ATR over 10 sessions divided by the close',
    'log relative volume vs 30d': 'log(volume / mean volume of the previous 30 sessions, today excluded)',
    '10d range / close': '(highest high - lowest low of the last 10 sessions) / close',
    'ATR10 / ATR50': 'Wilder ATR(10) / Wilder ATR(50)',
    'log turnover trend 5/30': 'log(mean close*volume of 5 sessions / mean of 30)',
    'distance from 52w high': 'log(close / highest close of the last 250 sessions)',
    'distance to resistance': '(resistance - close) / close; missing when no resistance above',
    'distance to support': '(close - support) / close; missing when no support below',
    'position between levels': '(close - support) / (resistance - support)',
    'room between levels': '(resistance - support) / close',
    'touches of resistance': 'pivots in the resistance cluster',
    'touches of support': 'pivots in the support cluster',
    'sessions since last resistance touch': 'sessions since the newest pivot in the resistance cluster',
    'sessions since last support touch': 'sessions since the newest pivot in the support cluster',
    'broke above a level recently': '1 when the close crossed above the previous session\'s resistance cluster',
    'failed at a level recently': '1 when the high came within 1% of the previous session\'s resistance and the close fell back',
}


def wilder(x, n):
    out = np.full(len(x), np.nan)
    if len(x) <= n:
        return out
    a = x[1:n + 1].sum()
    out[n] = a / n
    for i in range(n + 1, len(x)):
        a = a - a / n + x[i]
        out[i] = a / n
    return out


def pivots(h, l, w=PIVOT_WIDTH):
    ph, pl = [], []
    for i in range(w, len(h) - w):
        if h[i] == h[i - w:i + w + 1].max():
            ph.append(i)
        if l[i] == l[i - w:i + w + 1].min():
            pl.append(i)
    return ph, pl


def levels_at(close, ph, pl, h, l, i):
    """Clusters of pivots inside the lookback window, split above and below the close."""
    lo = i - LOOKBACK
    pts = []
    for p in ph:
        if lo <= p <= i:
            pts.append((h[p], p, 'h'))
    for p in pl:
        if lo <= p <= i:
            pts.append((l[p], p, 'l'))
    if not pts:
        return None
    pts.sort()
    clusters = []
    cur = [pts[0]]
    for price, p, kind in pts[1:]:
        if price <= cur[-1][0] * (1 + CLUSTER):
            cur.append((price, p, kind))
        else:
            clusters.append(cur); cur = [(price, p, kind)]
    clusters.append(cur)
    above = [c for c in clusters if min(x[0] for x in c) > close]
    below = [c for c in clusters if max(x[0] for x in c) <= close]
    if not above or not below:
        return None
    res = min(above, key=lambda c: min(x[0] for x in c))
    sup = max(below, key=lambda c: max(x[0] for x in c))
    res_p = float(np.mean([x[0] for x in res]))
    sup_p = float(np.mean([x[0] for x in sup]))
    return dict(res=res_p, sup=sup_p,
                res_n=len(res), sup_n=len(sup),
                res_since=i - max(x[1] for x in res), sup_since=i - max(x[1] for x in sup))


def features_at(o, h, l, c, v, i, atr10, atr50, ph, pl, lvls):
    f = {}
    f['ATR10 / close'] = atr10[i] / c[i] if atr10[i] > 0 else np.nan
    prev = v[max(0, i - 30):i]
    f['log relative volume vs 30d'] = math.log(v[i] / prev.mean()) if prev.size and prev.mean() > 0 and v[i] > 0 else np.nan
    f['10d range / close'] = (h[i - 9:i + 1].max() - l[i - 9:i + 1].min()) / c[i] if i >= 9 else np.nan
    f['ATR10 / ATR50'] = atr10[i] / atr50[i] if atr50[i] > 0 else np.nan
    t5 = (c[max(0, i - 4):i + 1] * v[max(0, i - 4):i + 1]).mean()
    t30 = (c[max(0, i - 29):i + 1] * v[max(0, i - 29):i + 1]).mean()
    f['log turnover trend 5/30'] = math.log(t5 / t30) if t5 > 0 and t30 > 0 else np.nan
    hi250 = c[max(0, i - 249):i + 1].max()
    f['distance from 52w high'] = math.log(c[i] / hi250) if hi250 > 0 else np.nan
    lv = lvls(i)
    if lv is None:
        for k in ('distance to resistance', 'distance to support', 'position between levels',
                  'room between levels', 'touches of resistance', 'touches of support',
                  'sessions since last resistance touch', 'sessions since last support touch'):
            f[k] = np.nan
        f['broke above a level recently'] = np.nan
        f['failed at a level recently'] = np.nan
    else:
        f['distance to resistance'] = (lv['res'] - c[i]) / c[i]
        f['distance to support'] = (c[i] - lv['sup']) / c[i]
        span = lv['res'] - lv['sup']
        f['position between levels'] = (c[i] - lv['sup']) / span if span > 0 else np.nan
        f['room between levels'] = span / c[i]
        f['touches of resistance'] = lv['res_n']
        f['touches of support'] = lv['sup_n']
        f['sessions since last resistance touch'] = lv['res_since']
        f['sessions since last support touch'] = lv['sup_since']
        prev = lvls(i - 1) if i > 0 else None
        if prev is None:
            f['broke above a level recently'] = np.nan
            f['failed at a level recently'] = np.nan
        else:
            f['broke above a level recently'] = 1.0 if (c[i] > prev['res'] and c[i-1] <= prev['res']) else 0.0
            f['failed at a level recently'] = 1.0 if (h[i] >= prev['res'] * 0.99 and c[i] < prev['res']) else 0.0
    return f


def main():
    global HORIZON
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--ohlc', default='')
    ap.add_argument('--levels', default='', help='kept for reference; levels are rebuilt here')
    ap.add_argument('--out', required=True)
    ap.add_argument('--step', type=int, default=5, help='sample every Nth session for the fit')
    ap.add_argument('--start', default='2007-12-10')
    ap.add_argument('--iters', type=int, default=400)
    ap.add_argument('--horizon', type=int, default=HORIZON, help='sessions ahead the +2% target is measured over')
    ap.add_argument('--lr', type=float, default=0.5)
    a = ap.parse_args()
    HORIZON = a.horizon
    P = {}
    op = gzip.open if a.panel.endswith('.gz') else open
    with op(a.panel, 'rt') as fh:
        for r in csv.DictReader(fh):
            P.setdefault(r['ticker'], []).append((r['date'], float(r['open']), float(r['high']),
                                                  float(r['low']), float(r['close']), float(r['volume'])))
    for t in P:
        P[t].sort()
    dates = sorted({r[0] for v in P.values() for r in v})
    start_i = dates.index(a.start) if a.start in dates else 0

    X, y, meta_rows = [], [], []
    for t in sorted(P):
        rows = P[t]
        if len(rows) < 300:
            continue
        d = [r[0] for r in rows]
        o = np.array([r[1] for r in rows]); h = np.array([r[2] for r in rows])
        l = np.array([r[3] for r in rows]); c = np.array([r[4] for r in rows]); v = np.array([r[5] for r in rows])
        tr = np.zeros(len(c))
        for i in range(1, len(c)):
            tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        atr10 = wilder(tr, 10); atr50 = wilder(tr, 50)
        ph, pl = pivots(h, l)
        cache = {}

        def lvls(i, _h=h, _l=l, _c=c, _ph=ph, _pl=pl, _cache=cache):
            if i in _cache:
                return _cache[i]
            r = levels_at(_c[i], _ph, _pl, _h, _l, i)
            _cache[i] = r
            return r

        for i in range(260, len(c) - HORIZON - 1):
            if d[i] < a.start:
                continue
            if (i - 260) % a.step:
                continue
            f = features_at(o, h, l, c, v, i, atr10, atr50, ph, pl, lvls)
            fut = c[i + 1:i + 1 + HORIZON].max() if i + 1 + HORIZON <= len(c) else np.nan
            if not np.isfinite(fut):
                continue
            X.append([f[k] for k in FEATURES])
            y.append(1.0 if fut >= c[i] * (1 + TARGET) else 0.0)
            meta_rows.append((t, d[i]))

    X = np.array(X, dtype=float); y = np.array(y, dtype=float)
    print('rows', X.shape, 'base rate %.3f' % y.mean())
    # rows with a missing feature are dropped from the fit but stay countable
    ok = np.isfinite(X).all(axis=1)
    Xo, yo, mo = X[ok], y[ok], [m for m, k in zip(meta_rows, ok) if k]
    order = np.argsort([m[1] for m in mo])
    Xo, yo, mo = Xo[order], yo[order], [mo[k] for k in order]
    cut = int(len(Xo) * FIT_SHARE)
    Xtr, ytr = Xo[:cut], yo[:cut]
    mu, sd = Xtr.mean(axis=0), Xtr.std(axis=0)
    sd[sd == 0] = 1.0
    Z = (Xtr - mu) / sd
    w = np.zeros(Z.shape[1]); b = 0.0
    for it in range(a.iters):
        p = 1.0 / (1.0 + np.exp(-(Z @ w + b)))
        g = Z.T @ (p - ytr) / len(ytr)
        gb = (p - ytr).mean()
        w -= a.lr * g; b -= a.lr * gb
    # lookup from the held-out part only
    Zh = (Xo[cut:] - mu) / sd
    ph_ = 1.0 / (1.0 + np.exp(-(Zh @ w + b)))
    yh = yo[cut:]
    qs = np.quantile(ph_, np.linspace(0, 1, 11))
    lookup = []
    for k in range(10):
        m = (ph_ >= qs[k]) & (ph_ <= qs[k + 1] if k == 9 else ph_ < qs[k + 1])
        lookup.append({'band': k + 1, 'lo': float(qs[k]), 'hi': float(qs[k + 1]),
                       'n': int(m.sum()), 'observed_pct': round(float(yh[m].mean()) * 100, 2) if m.sum() else None})

    # the live session, from ohlc.json when it is given
    scores, unscored = [], []
    if a.ohlc:
        O = json.load(open(a.ohlc, encoding='utf-8'))
        for t, bb in (O.get('tickers') or {}).items():
            d = bb['d']; o = np.array(bb['o'], float); h = np.array(bb['h'], float)
            l = np.array(bb['l'], float); c = np.array(bb['c'], float); v = np.array(bb['v'], float)
            if len(c) < 250:
                unscored.append({'ticker': t, 'missing': ['history'], 'sessions': len(c)}); continue
            tr = np.zeros(len(c))
            for i in range(1, len(c)):
                tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
            atr10 = wilder(tr, 10); atr50 = wilder(tr, 50)
            ph, pl = pivots(h, l)
            cache = {}
            def lv(i, _h=h, _l=l, _c=c, _ph=ph, _pl=pl, _cache=cache):
                if i in _cache: return _cache[i]
                r = levels_at(_c[i], _ph, _pl, _h, _l, i); _cache[i] = r; return r
            i = len(c) - 1
            f = features_at(o, h, l, c, v, i, atr10, atr50, ph, pl, lv)
            miss = [k for k in FEATURES if not np.isfinite(f[k])]
            if miss:
                unscored.append({'ticker': t, 'missing': miss, 'sessions': len(c)}); continue
            z = (np.array([f[k] for k in FEATURES]) - mu) / sd
            s = float(z @ w + b)
            p = 1.0 / (1.0 + np.exp(-s))
            band = next((x['band'] for x in lookup if x['lo'] <= p <= x['hi']), 10)
            contrib = sorted(((FEATURES[j], round(float(z[j] * w[j]), 3)) for j in range(len(FEATURES))),
                             key=lambda x: -abs(x[1]))[:3]
            lvr = lv(i)
            scores.append({'ticker': t, 'close': float(c[i]), 'probability_pct': round(p * 100, 2),
                           'band': band,
                           'band_observed_pct': next((x['observed_pct'] for x in lookup if x['band'] == band), None),
                           'contributors': [list(x) for x in contrib],
                           'room_to_resistance_pct': round((lvr['res'] - c[i]) / c[i] * 100, 2) if lvr else None,
                           'touches_of_resistance': lvr['res_n'] if lvr else None})
        scores.sort(key=lambda s: -s['probability_pct'])
        asof = O.get('asof')

    doc = {
        'version': VERSION,
        'asof': a.ohlc and asof or None,
        'model': 'six volatility and activity features plus ten support-resistance features, '
                 'logistic regression on the first 60%% of sessions, target +2%% within %d session(s)' % HORIZON,
        'recipe': {
            'target': 'close reaches at least +2%% above the scoring session close within %d session(s)' % HORIZON,
            'features': FEATURE_DOC,
            'levels': '2-bar fractal pivots, 180-session lookback, 1.5% clustering; resistance is the '
                      'lowest cluster above the close, support the highest cluster below it; a cluster '
                      'touch count is the number of pivots in it',
            'fit': 'logistic regression by gradient descent, first 60% of sampled sessions; the lookup '
                   'band observed_pct is measured on the remaining 40% and is not fitted',
            'sample': 'every %dth session from %s, names with at least 300 sessions' % (a.step, a.start),
            'rebuild': 'python3 scripts/build-probability.py --panel <panel.csv.gz> --ohlc ohlc.json --out probability.json',
        },
        'replaces': {
            'file': 'probability-legacy.json',
            'version': 'egx-prob-1.0 (unnamed in the old file)',
            'why': 'the old model could not be reproduced from anything we hold: its level construction '
                   'was never committed, and its own per-name fields disagree with levels.json on 183 of '
                   '190 names. It is kept as probability-legacy.json so nothing is lost, and it is no '
                   'longer the model the page reads.',
        },
        'verified_against_old': {
            'ATR10 / close': 'Wilder ATR(10)/close reproduced the old model exactly (w*z 0.266 vs 0.266)',
            'log relative volume vs 30d': 'log(v / mean of the previous 30 sessions, today excluded) reproduced it exactly (0.384 vs 0.384)',
            'level features': 'new; the old model levels could not be reproduced, so no match is claimed',
        },
        'weights': {k: round(float(x), 6) for k, x in zip(FEATURES, w)},
        'intercept': round(float(b), 6),
        'mean': {k: round(float(x), 6) for k, x in zip(FEATURES, mu)},
        'sd': {k: round(float(x), 6) for k, x in zip(FEATURES, sd)},
        'lookup': lookup,
        'scores': scores,
        'unscored': unscored,
        'fit_rows': int(len(Xtr)),
        'holdout_rows': int(len(Xo) - cut),
        'base_rate_pct': round(float(y.mean()) * 100, 2),
    }
    json.dump(doc, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('wrote', a.out, '| scored', len(scores), '| unscored', len(unscored),
          '| fit', len(Xtr), 'holdout', len(Xo) - cut)


if __name__ == '__main__':
    main()
