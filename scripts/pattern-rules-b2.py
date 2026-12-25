# -*- coding: utf-8 -*-
"""pattern-rules-b2.py - batch 2: candlesticks, harmonics, SMC, and the classic variants.
Same contract as pattern-rules.py (scripts/MEASURE.md). Imports batch 1 and extends EVENTS.
"""
import importlib.util
import os
import numpy as np

_spec = importlib.util.spec_from_file_location('pr', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pattern-rules.py'))
pr = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(pr)
K = pr.K
_ctx = pr._ctx
_cross_up = pr._cross_up
_tol = pr._tol
_pivots = pr._pivots
_merge = pr._merge


def _body(o, c):
    return np.abs(c - o)


def _rng(h, l):
    return np.maximum(h - l, 1e-9)


def _prior_down(c, i, bars=10, drop=-0.03):
    return i >= bars and c[i - 1] / c[i - bars - 1] - 1.0 <= drop


def _prior_up(c, i, bars=10, rise=0.03):
    return i >= bars and c[i - 1] / c[i - bars - 1] - 1.0 >= rise


# ---------------- candlesticks (single / double / triple bar) ----------------
def hammer(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        b = abs(c[i] - o[i]); r = h[i] - l[i]
        if r <= 0 or b > 0.35 * r:
            continue
        upper = h[i] - max(o[i], c[i]); lower = min(o[i], c[i]) - l[i]
        if lower < 2.0 * max(b, 1e-9) or upper > 0.15 * r:
            continue
        if not _prior_down(c, i):
            continue
        out[i] = True
    return out


def inverted_hammer(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        b = abs(c[i] - o[i]); r = h[i] - l[i]
        if r <= 0 or b > 0.35 * r:
            continue
        upper = h[i] - max(o[i], c[i]); lower = min(o[i], c[i]) - l[i]
        if upper < 2.0 * max(b, 1e-9) or lower > 0.15 * r:
            continue
        if not _prior_down(c, i):
            continue
        out[i] = True
    return out


def engulfing_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (c[i] > o[i] and c[i - 1] < o[i - 1]):
            continue
        if not (o[i] <= c[i - 1] and c[i] >= o[i - 1]):
            continue
        if abs(c[i - 1] - o[i - 1]) < 0.2 * abs(c[i] - o[i]):
            continue
        if not _prior_down(c, i):
            continue
        out[i] = True
    return out


def piercing_line(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (c[i - 1] < o[i - 1] and c[i] > o[i]):
            continue
        mid = (o[i - 1] + c[i - 1]) / 2.0
        if not (o[i] < c[i - 1] and c[i] > mid and c[i] < o[i - 1]):
            continue
        if not _prior_down(c, i):
            continue
        out[i] = True
    return out


def harami_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (c[i - 1] < o[i - 1] and c[i] > o[i]):
            continue
        if not (o[i] >= c[i - 1] and c[i] <= o[i - 1]):
            continue
        if abs(c[i - 1] - o[i - 1]) < 2.0 * abs(c[i] - o[i]):
            continue
        if not _prior_down(c, i):
            continue
        out[i] = True
    return out


def morning_star(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if not (c[i - 2] < o[i - 2] and c[i] > o[i]):
            continue
        b1 = abs(c[i - 2] - o[i - 2]); b2 = abs(c[i - 1] - o[i - 1]); b3 = abs(c[i] - o[i])
        if b2 > 0.5 * b1 or b3 < 0.5 * b1:
            continue
        if max(o[i - 1], c[i - 1]) > c[i - 2]:
            continue
        if c[i] <= (o[i - 2] + c[i - 2]) / 2.0:
            continue
        if not _prior_down(c, i - 2):
            continue
        out[i] = True
    return out


def morning_doji_star(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if not (c[i - 2] < o[i - 2] and c[i] > o[i]):
            continue
        r2 = h[i - 1] - l[i - 1]
        if r2 <= 0 or abs(c[i - 1] - o[i - 1]) > 0.1 * r2:
            continue
        if max(o[i - 1], c[i - 1]) > c[i - 2]:
            continue
        if c[i] <= (o[i - 2] + c[i - 2]) / 2.0:
            continue
        if not _prior_down(c, i - 2):
            continue
        out[i] = True
    return out


def abandoned_baby_bottom(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        r2 = h[i - 1] - l[i - 1]
        if r2 <= 0 or abs(c[i - 1] - o[i - 1]) > 0.1 * r2:
            continue
        if not (h[i - 1] < l[i - 2] and l[i] > h[i - 1]):
            continue
        if not (c[i - 2] < o[i - 2] and c[i] > o[i]):
            continue
        out[i] = True
    return out


def three_white_soldiers(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        ok = True
        for k in (i - 2, i - 1, i):
            if c[k] <= o[k]:
                ok = False; break
            if k > i - 2 and c[k] <= c[k - 1]:
                ok = False; break
            if k > i - 2 and not (o[k] >= o[k - 1] and o[k] <= c[k - 1]):
                ok = False; break
        if ok:
            out[i] = True
    return out


def doji(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(5, n):
        r = h[i] - l[i]
        if r > 0 and abs(c[i] - o[i]) <= 0.1 * r:
            out[i] = True
    return out


def dragonfly_doji(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(5, n):
        r = h[i] - l[i]
        if r <= 0 or abs(c[i] - o[i]) > 0.1 * r:
            continue
        if h[i] - max(o[i], c[i]) > 0.1 * r and min(o[i], c[i]) - l[i] > 0.6 * r:
            out[i] = True
    return out


def marubozu_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(5, n):
        r = h[i] - l[i]
        if r > 0 and c[i] > o[i] and (c[i] - o[i]) >= 0.9 * r:
            out[i] = True
    return out


def spinning_top(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(5, n):
        r = h[i] - l[i]
        if r <= 0:
            continue
        b = abs(c[i] - o[i])
        upper = h[i] - max(o[i], c[i]); lower = min(o[i], c[i]) - l[i]
        if b <= 0.3 * r and upper >= 0.25 * r and lower >= 0.25 * r:
            out[i] = True
    return out


def tweezer_bottom(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if c[i] <= o[i]:
            continue
        if abs(l[i] - l[i - 1]) / max(l[i], 1e-9) > 0.002:
            continue
        if not _prior_down(c, i):
            continue
        out[i] = True
    return out


# ---------------- harmonics (XABCD, bullish) ----------------
def _xabcd(x):
    """Yield (X,A,B,C,D) pivot tuples L-H-L-H-L with D a low, alternating."""
    P = x['piv']
    for t in range(4, len(P)):
        w = P[t - 4:t + 1]
        if [q[2] for q in w] != [-1, 1, -1, 1, -1]:
            continue
        yield w


def _harm(x, band):
    """band(dict of ratios) -> True. Trigger: the bar that confirms D (D+K) while price is still near D."""
    n = x['n']; out = np.zeros(n, bool)
    for w in _xabcd(x):
        (ix, px, _), (ia, pa, _), (ib, pb, _), (ic, pc, _), (idd, pd, _) = w
        xa = pa - px; ab = pa - pb; bc = pc - pb; cd = pc - pd
        if xa <= 0 or ab <= 0 or bc <= 0 or cd <= 0:
            continue
        if idd - ix > 250 or idd - ix < 15:
            continue
        r = dict(B=ab / xa, C=bc / ab, D=(pa - pd) / xa, CD=cd / bc)
        if not band(r):
            continue
        j = idd + K
        if j >= n:
            continue
        if x['c'][j] > pd * 1.06 or x['c'][j] < pd * 0.97:
            continue
        out[j] = True
    return out


def gartley_bull(o, h, l, c, v):
    x = _ctx(o, h, l, c, v)
    return _harm(x, lambda r: 0.55 <= r['B'] <= 0.68 and 0.35 <= r['C'] <= 0.90 and 0.72 <= r['D'] <= 0.85)


def bat_bull(o, h, l, c, v):
    x = _ctx(o, h, l, c, v)
    return _harm(x, lambda r: 0.35 <= r['B'] <= 0.52 and 0.35 <= r['C'] <= 0.90 and 0.84 <= r['D'] <= 0.92)


def butterfly_bull(o, h, l, c, v):
    x = _ctx(o, h, l, c, v)
    return _harm(x, lambda r: 0.72 <= r['B'] <= 0.82 and 0.35 <= r['C'] <= 0.90 and 1.20 <= r['D'] <= 1.68)


def crab_bull(o, h, l, c, v):
    x = _ctx(o, h, l, c, v)
    return _harm(x, lambda r: 0.35 <= r['B'] <= 0.65 and 0.35 <= r['C'] <= 0.90 and 1.55 <= r['D'] <= 1.72)


def cypher_bull(o, h, l, c, v):
    x = _ctx(o, h, l, c, v)
    return _harm(x, lambda r: 0.35 <= r['B'] <= 0.65 and 1.10 <= r['C'] <= 1.45 and 0.72 <= r['D'] <= 0.85)


# ---------------- SMC ----------------
def smc_fvg_bull(o, h, l, c, v):
    """Bullish fair value gap: the low of bar j is above the high of bar j-2."""
    n = len(c); out = np.zeros(n, bool)
    for j in range(2, n):
        if l[j] > h[j - 2]:
            out[j] = True
    return out


def smc_bos_bull(o, h, l, c, v):
    """Break of structure: first close above the last confirmed swing high."""
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for t in range(1, len(x['ph'])):
        i = x['ph'][t]
        level = x['h'][i]
        j = _cross_up(c, level, i + K, i + K + 30)
        if j > 0:
            out[j] = True
    return out


def smc_choch_bull(o, h, l, c, v):
    """Change of character: lower highs sequence, then a close above the last lower high."""
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    ph = x['ph']
    for t in range(1, len(ph)):
        i1, i2 = ph[t - 1], ph[t]
        if x['h'][i2] >= x['h'][i1]:
            continue
        if x['l'][i2] >= x['l'][i1]:
            continue
        j = _cross_up(c, x['h'][i2], i2 + K, i2 + K + 25)
        if j > 0:
            out[j] = True
    return out


def smc_order_block_bull(o, h, l, c, v):
    """Last down-close bar before the break of structure; event at that break."""
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for t in range(1, len(x['ph'])):
        i = x['ph'][t]
        j = _cross_up(c, x['h'][i], i + K, i + K + 30)
        if j <= 0:
            continue
        lo = max(i, j - 40)
        ob = -1
        for k in range(j - 1, lo - 1, -1):
            if c[k] < o[k]:
                ob = k; break
        if ob >= 0:
            out[j] = True
    return out


def smc_liquidity_sweep_bull(o, h, l, c, v):
    """A bar that takes out the prior swing low and closes back above it."""
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for i in x['pl']:
        for j in range(i + K, min(n, i + K + 10)):
            if l[j] < x['l'][i] and c[j] > x['l'][i]:
                out[j] = True
                break
    return out


# ---------------- classic variants ----------------
def price_channel_up(o, h, l, c, v):
    """Rising channel: two ascending lows and two ascending highs with parallel slopes."""
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for t in range(3, len(x['piv'])):
        g = pr._two_lines(x, t)
        if not g:
            continue
        ih1, ph1, ih2, ph2, il1, pl1, il2, pl2 = g
        if ih2 <= ih1 or il2 <= il1 or ph2 <= ph1 or pl2 <= pl1:
            continue
        sh = (ph2 - ph1) / (ih2 - ih1)
        sl = (pl2 - pl1) / (il2 - il1)
        if sh <= 0 or sl <= 0:
            continue
        if max(sh, sl) / min(sh, sl) > 1.6:
            continue
        iend = max(ih2, il2)
        if not (10 <= iend - min(ih1, il1) <= 200):
            continue
        j = pr._cross_line(c, ih1, ph1, sh, iend + K, iend + K + 20)
        if j > 0:
            out[j] = True
    return out


def three_rising_valleys(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    P = x['piv']
    for t in range(4, len(P)):
        w = P[t - 4:t + 1]
        if [q[2] for q in w] != [-1, 1, -1, 1, -1]:
            continue
        (i1, p1, _), (i2, p2, _), (i3, p3, _), (i4, p4, _), (i5, p5, _) = w
        if not (p3 > p1 and p5 > p3):
            continue
        if not (10 <= i5 - i1 <= 200):
            continue
        level = max(p2, p4)
        j = _cross_up(c, level, i5 + K, i5 + K + 15)
        if j > 0:
            out[j] = True
    return out


def _double_bottom_variant(width_rule):
    def f(o, h, l, c, v):
        x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
        P = x['piv']
        for t in range(2, len(P)):
            w = P[t - 2:t + 1]
            if [q[2] for q in w] != [-1, 1, -1]:
                continue
            (i1, p1, _), (i2, p2, _), (i3, p3, _) = w
            if not (12 <= i3 - i1 <= 180) or i2 - i1 < 3 or i3 - i2 < 3:
                continue
            if abs(p1 - p3) / p1 > _tol(x, i3, p1, 1.5, 0.04) or p3 < p1 * 0.97:
                continue
            if (p2 - min(p1, p3)) / p2 < 0.05 or not pr._prior_downtrend(c, i1):
                continue
            w1 = int((l[max(0, i1 - 15):i1 + 16] <= p1 * 1.03).sum())
            w2 = int((l[max(0, i3 - 15):i3 + 16] <= p3 * 1.03).sum())
            if not width_rule(w1, w2):
                continue
            j = _cross_up(c, p2, i3 + K, i3 + K + 15)
            if j > 0:
                out[j] = True
        return out
    return f


adam_adam_double_bottom = _double_bottom_variant(lambda a, b: a <= 3 and b <= 3)
eve_adam_double_bottom = _double_bottom_variant(lambda a, b: a >= 5 and b <= 3)
eve_eve_double_bottom = _double_bottom_variant(lambda a, b: a >= 5 and b >= 5)

EVENTS = dict(pr.EVENTS)
EVENTS.update({
    'hammer': hammer, 'inverted_hammer': inverted_hammer, 'engulfing_bull': engulfing_bull,
    'piercing_line': piercing_line, 'harami_bull': harami_bull, 'morning_star': morning_star,
    'morning_doji_star': morning_doji_star, 'abandoned_baby_bottom': abandoned_baby_bottom,
    'three_white_soldiers': three_white_soldiers, 'doji': doji, 'dragonfly_doji': dragonfly_doji,
    'marubozu_bull': marubozu_bull, 'spinning_top': spinning_top, 'tweezer_bottom': tweezer_bottom,
    'gartley_bull': gartley_bull, 'bat_bull': bat_bull, 'butterfly_bull': butterfly_bull,
    'crab_bull': crab_bull, 'cypher_bull': cypher_bull,
    'smc_fvg_bull': smc_fvg_bull, 'smc_bos_bull': smc_bos_bull, 'smc_choch_bull': smc_choch_bull,
    'smc_order_block_bull': smc_order_block_bull, 'smc_liquidity_sweep_bull': smc_liquidity_sweep_bull,
    'price_channel_up': price_channel_up, 'three_rising_valleys': three_rising_valleys,
    'adam_adam_double_bottom': adam_adam_double_bottom, 'eve_adam_double_bottom': eve_adam_double_bottom,
    'eve_eve_double_bottom': eve_eve_double_bottom,
})
