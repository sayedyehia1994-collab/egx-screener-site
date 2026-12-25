# -*- coding: utf-8 -*-
"""pattern-rules-b5.py - layer 2: liquidity/Wyckoff volume shapes, the remaining candle family,
three drives. Every rule is written numerically before it is measured; the ones whose
thresholds are mine (not from a published source) are marked in the catalogue as judgement calls.
"""
import importlib.util
import os
import numpy as np

_s = importlib.util.spec_from_file_location('pr', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pattern-rules-b4.py'))
pr = importlib.util.module_from_spec(_s); _s.loader.exec_module(pr)
K = pr.K
_ctx = pr._ctx
_cross_up = pr._cross_up
def _dn(c, i, bars=10, drop=-0.03):
    return i >= bars and c[i - 1] / c[i - bars - 1] - 1.0 <= drop


def _up(c, i, bars=10, rise=0.03):
    return i >= bars and c[i - 1] / c[i - bars - 1] - 1.0 >= rise


def _vol_avg(v, i, n=20):
    return float(np.mean(v[i - n:i])) if i >= n else 0.0


# ---------------- Wyckoff / liquidity ----------------
def spring(o, h, l, c, v):
    """Wyckoff spring: the low breaks the 20-session support, the close comes back above it,
    on volume at least 1.2x the 20-session average."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        sup = float(np.min(l[i - 20:i]))
        avg = _vol_avg(v, i)
        if l[i] < sup and c[i] > sup and avg > 0 and v[i] >= 1.2 * avg:
            out[i] = True
    return out


def upthrust(o, h, l, c, v):
    """Wyckoff upthrust: the high breaks the 20-session resistance, the close falls back below
    it, on volume at least 1.2x the 20-session average. Bearish."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        res = float(np.max(h[i - 20:i]))
        avg = _vol_avg(v, i)
        if h[i] > res and c[i] < res and avg > 0 and v[i] >= 1.2 * avg:
            out[i] = True
    return out


def volume_climax_bottom(o, h, l, c, v):
    """Selling climax: volume >= 3x its 20-session average, the low is the lowest of 20 sessions,
    and the close finishes in the upper half of the day's range."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        r = h[i] - l[i]
        avg = _vol_avg(v, i)
        if r <= 0 or avg <= 0:
            continue
        if v[i] >= 3.0 * avg and l[i] <= float(np.min(l[i - 20:i])) and c[i] >= l[i] + 0.5 * r:
            out[i] = True
    return out


def volume_climax_top(o, h, l, c, v):
    """Buying climax (bearish): volume >= 3x average, the high is the highest of 20 sessions,
    and the close finishes in the lower half of the range."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        r = h[i] - l[i]
        avg = _vol_avg(v, i)
        if r <= 0 or avg <= 0:
            continue
        if v[i] >= 3.0 * avg and h[i] >= float(np.max(h[i - 20:i])) and c[i] <= h[i] - 0.5 * r:
            out[i] = True
    return out


def ad_divergence_bull(o, h, l, c, v):
    """Accumulation/distribution divergence (judgement call): the close makes a 20-session low
    while the cumulative A/D line (Chaikin: ((c-l)-(h-c))/(h-l) x volume) does not."""
    n = len(c); out = np.zeros(n, bool)
    mf = np.zeros(n)
    for i in range(n):
        r = h[i] - l[i]
        mf[i] = (((c[i] - l[i]) - (h[i] - c[i])) / r * v[i]) if r > 0 else 0.0
    ad = np.cumsum(mf)
    for i in range(45, n):
        if c[i] > float(np.min(c[i - 20:i])):
            continue
        prev = i - 20 + int(np.argmin(c[i - 20:i]))
        if ad[i] > ad[prev]:
            out[i] = True
    return out


# ---------------- remaining candle family ----------------
def three_inside_up(o, h, l, c, v):
    """Three inside up: bearish bar, an inside bar, then a close above the first bar's open."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if not (c[i - 2] < o[i - 2]):
            continue
        if not (h[i - 1] < h[i - 2] and l[i - 1] > l[i - 2]):
            continue
        if c[i] > o[i - 2] and c[i] > o[i]:
            out[i] = True
    return out


def three_inside_down(o, h, l, c, v):
    """Three inside down: bullish bar, an inside bar, then a close below the first bar's open."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if not (c[i - 2] > o[i - 2]):
            continue
        if not (h[i - 1] < h[i - 2] and l[i - 1] > l[i - 2]):
            continue
        if c[i] < o[i - 2] and c[i] < o[i]:
            out[i] = True
    return out


def three_outside_up(o, h, l, c, v):
    """Three outside up: bearish bar, a bullish engulfing of it, then a close above that bar's high."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if not (c[i - 2] < o[i - 2] and c[i - 1] > o[i - 1]):
            continue
        if not (o[i - 1] <= c[i - 2] and c[i - 1] >= o[i - 2]):
            continue
        if c[i] > h[i - 1]:
            out[i] = True
    return out


def three_outside_down(o, h, l, c, v):
    """Three outside down: bullish bar, a bearish engulfing of it, then a close below that bar's low."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if not (c[i - 2] > o[i - 2] and c[i - 1] < o[i - 1]):
            continue
        if not (o[i - 1] >= c[i - 2] and c[i - 1] <= o[i - 2]):
            continue
        if c[i] < l[i - 1]:
            out[i] = True
    return out


def matching_high(o, h, l, c, v):
    """Matching high (bearish): two bullish bars with equal closes after a rise."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (c[i] > o[i] and c[i - 1] > o[i - 1]):
            continue
        if abs(c[i] - c[i - 1]) / max(c[i - 1], 1e-9) > 0.005:
            continue
        if _up(c, i - 1):
            out[i] = True
    return out


def concealing_baby_swallow(o, h, l, c, v):
    """Concealing baby swallow (bullish): four consecutive bearish bars in a decline, and the
    last bar's body engulfs the third bar's body."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if not all(c[k] < o[k] for k in (i - 3, i - 2, i - 1, i)):
            continue
        if not (o[i] >= o[i - 1] and c[i] <= c[i - 1]):
            continue
        if not _dn(c, i - 3):
            continue
        out[i] = True
    return out


# ---------------- three drives ----------------
def three_drives_bottom(o, h, l, c, v):
    """Three drives bottom (judgement call): three descending swing lows with two intervening
    highs; the trigger is the first close above the second intervening high."""
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    P = x['piv']
    for t in range(4, len(P)):
        w = P[t - 4:t + 1]
        if [q[2] for q in w] != [-1, 1, -1, 1, -1]:
            continue
        (i1, p1, _), (i2, p2, _), (i3, p3, _), (i4, p4, _), (i5, p5, _) = w
        if not (p1 > p3 > p5):
            continue
        if not (10 <= i5 - i1 <= 200):
            continue
        j = _cross_up(c, p4, i5 + K, i5 + K + 20)
        if j > 0:
            out[j] = True
    return out


EVENTS = dict(pr.EVENTS)
EVENTS.update({'spring': spring, 'volume_climax_bottom': volume_climax_bottom,
               'ad_divergence_bull': ad_divergence_bull, 'three_inside_up': three_inside_up,
               'three_outside_up': three_outside_up, 'concealing_baby_swallow': concealing_baby_swallow,
               'three_drives_bottom': three_drives_bottom})
BEARISH = {'upthrust': upthrust, 'volume_climax_top': volume_climax_top,
           'three_inside_down': three_inside_down, 'three_outside_down': three_outside_down,
           'matching_high': matching_high}
