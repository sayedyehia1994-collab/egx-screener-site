# -*- coding: utf-8 -*-
"""pattern-rules-b3.py - batch 3: remaining candlesticks, reversal bars, gaps, volume, SMC, harmonics."""
import importlib.util
import os
import numpy as np

_s = importlib.util.spec_from_file_location('pr', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pattern-rules-b2.py'))
pr = importlib.util.module_from_spec(_s); _s.loader.exec_module(pr)
K = pr.K
_ctx = pr._ctx
_cross_up = pr._cross_up
_dn = pr._prior_down
_up = pr._prior_up


def _bull(o, c, i):
    return c[i] > o[i]


def _bear(o, c, i):
    return c[i] < o[i]


def _body(o, c, i):
    return abs(c[i] - o[i])


def _rng(h, l, i):
    return max(h[i] - l[i], 1e-9)


def _avg_body(o, c, i, n=10):
    if i < n:
        return 0.0
    return float(np.mean(np.abs(c[i - n:i] - o[i - n:i])))


def _maru_bull(o, c, h, l, i, frac=0.85):
    r = _rng(h, l, i)
    return c[i] > o[i] and (c[i] - o[i]) >= frac * r


def _maru_bear(o, c, h, l, i, frac=0.85):
    r = _rng(h, l, i)
    return c[i] < o[i] and (o[i] - c[i]) >= frac * r


def belt_hold_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (_bear(o, c, i - 1) and _maru_bull(o, c, h, l, i)):
            continue
        if abs(o[i] - l[i - 1]) / max(l[i - 1], 1e-9) > 0.01:
            continue
        if _dn(c, i - 1):
            out[i] = True
    return out


def counterattack_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (_bear(o, c, i - 1) and _bull(o, c, i)):
            continue
        if not (o[i] < c[i - 1] and abs(c[i] - c[i - 1]) / max(c[i - 1], 1e-9) < 0.005):
            continue
        if _dn(c, i - 1):
            out[i] = True
    return out


def homing_pigeon(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (_bear(o, c, i - 1) and _bear(o, c, i)):
            continue
        if not (o[i] <= o[i - 1] and c[i] >= c[i - 1]):
            continue
        if _dn(c, i - 1):
            out[i] = True
    return out


def in_neck(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (_bear(o, c, i - 1) and _bull(o, c, i)):
            continue
        mid = (o[i - 1] + c[i - 1]) / 2.0
        if not (c[i - 1] < c[i] < mid and o[i] < c[i - 1]):
            continue
        if _dn(c, i - 1):
            out[i] = True
    return out


def on_neck(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (_bear(o, c, i - 1) and _bull(o, c, i)):
            continue
        if not (abs(c[i] - c[i - 1]) / max(c[i - 1], 1e-9) < 0.005 and o[i] < c[i - 1]):
            continue
        if _dn(c, i - 1):
            out[i] = True
    return out


def kicking_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if _maru_bear(o, c, h, l, i - 1) and _maru_bull(o, c, h, l, i) and o[i] > o[i - 1]:
            out[i] = True
    return out


def matching_low(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (_bear(o, c, i - 1) and _bear(o, c, i)):
            continue
        if abs(c[i] - c[i - 1]) / max(c[i - 1], 1e-9) > 0.005:
            continue
        if _dn(c, i - 1):
            out[i] = True
    return out


def separating_lines_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if _bull(o, c, i - 1) and _bull(o, c, i) and o[i] > o[i - 1]:
            out[i] = True
    return out


def side_by_side_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (_bull(o, c, i - 1) and _bull(o, c, i)):
            continue
        if abs(o[i] - o[i - 1]) / max(o[i - 1], 1e-9) > 0.005:
            continue
        if l[i - 1] <= h[i - 2]:
            continue
        out[i] = True
    return out


def star_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if not (_bear(o, c, i - 1) and _body(o, c, i - 1) > 1.2 * _avg_body(o, c, i - 1)):
            continue
        if not (_body(o, c, i) < 0.4 * _body(o, c, i - 1) and max(o[i], c[i]) < c[i - 1]):
            continue
        if _dn(c, i - 1):
            out[i] = True
    return out


def doji_star_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if not (_bear(o, c, i - 1) and _body(o, c, i - 1) > 1.2 * _avg_body(o, c, i - 1)):
            continue
        if not (_body(o, c, i) <= 0.1 * _rng(h, l, i) and max(o[i], c[i]) < c[i - 1]):
            continue
        if _dn(c, i - 1):
            out[i] = True
    return out


def stick_sandwich(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if not (_bear(o, c, i - 2) and _bull(o, c, i - 1) and _bear(o, c, i)):
            continue
        if abs(c[i] - c[i - 2]) / max(c[i - 2], 1e-9) > 0.005:
            continue
        if _dn(c, i - 2):
            out[i] = True
    return out


def tasuki_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if l[i - 1] <= h[i - 2]:
            continue
        if not (_bull(o, c, i - 1) and _bear(o, c, i)):
            continue
        if not (c[i] > c[i - 2] and c[i] < o[i - 1]):
            continue
        out[i] = True
    return out


def three_line_strike_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if not all(_bear(o, c, k) for k in (i - 3, i - 2, i - 1)):
            continue
        if not (c[i - 3] > c[i - 2] > c[i - 1]):
            continue
        if not (_bull(o, c, i) and c[i] > o[i - 3] and o[i] < c[i - 1]):
            continue
        out[i] = True
    return out


def rising_three_methods(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(14, n):
        if not (_bull(o, c, i - 4) and _bull(o, c, i)):
            continue
        if not (c[i] > c[i - 4] and max(o[i - 1], c[i - 1]) < c[i - 4]):
            continue
        if not all(_body(o, c, k) < 0.6 * _body(o, c, i - 4) for k in (i - 3, i - 2, i - 1)):
            continue
        out[i] = True
    return out


def three_stars_south(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        ks = (i - 2, i - 1, i)
        if not all(o[k] < o[k - 1] and _body(o, c, k) < 0.4 * _rng(h, l, k)
                   and (min(o[k], c[k]) - l[k]) > _body(o, c, k) for k in ks):
            continue
        out[i] = True
    return out


def tri_star_bottom(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if all(_body(o, c, k) <= 0.1 * _rng(h, l, k) for k in (i - 2, i - 1, i)):
            out[i] = True
    return out


def inside_day(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if h[i] < h[i - 1] and l[i] > l[i - 1]:
            out[i] = True
    return out


def outside_day(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if h[i] > h[i - 1] and l[i] < l[i - 1]:
            out[i] = True
    return out


def nr4(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        r = h[i] - l[i]
        if r <= min(h[k] - l[k] for k in range(i - 3, i)):
            out[i] = True
    return out


def nr7(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        r = h[i] - l[i]
        if r <= min(h[k] - l[k] for k in range(i - 6, i)):
            out[i] = True
    return out


def high_wave(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(15, n):
        r = h[i] - l[i]
        avg = float(np.mean([h[k] - l[k] for k in range(i - 10, i)]))
        if r > 2.0 * avg and _body(o, c, i) < 0.25 * r:
            out[i] = True
    return out


def long_body(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if _body(o, c, i) > 1.5 * _avg_body(o, c, i):
            out[i] = True
    return out


def short_body(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if _body(o, c, i) < 0.5 * _avg_body(o, c, i):
            out[i] = True
    return out


def long_shadows(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        b = max(_body(o, c, i), 1e-9)
        up = h[i] - max(o[i], c[i]); lo = min(o[i], c[i]) - l[i]
        if up > 2 * b and lo > 2 * b:
            out[i] = True
    return out


def hikkake_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if not (h[i - 2] < h[i - 3] and l[i - 2] > l[i - 3]):
            continue
        if not (l[i - 1] < l[i - 2] and c[i - 1] < l[i - 2]):
            continue
        if c[i] > h[i - 2]:
            out[i] = True
    return out


def breakaway_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(15, n):
        if not (_bear(o, c, i - 4) and _body(o, c, i - 4) > 1.2 * _avg_body(o, c, i - 4)):
            continue
        if h[i - 3] >= l[i - 4]:
            continue
        if not all(_bear(o, c, k) for k in (i - 3, i - 2)):
            continue
        if not (_bull(o, c, i) and c[i] > (o[i - 4] + c[i - 4]) / 2.0):
            continue
        out[i] = True
    return out


def key_reversal_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if l[i] < l[i - 1] and c[i] > c[i - 1] and _bull(o, c, i) and _dn(c, i - 1):
            out[i] = True
    return out


def one_day_reversal_bottom(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if l[i] < l[i - 1] and c[i] > (h[i - 1] + l[i - 1]) / 2.0 and _dn(c, i - 1):
            out[i] = True
    return out


def hook_reversal_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if _up(c, i - 1, 5, 0.03) and l[i] < l[i - 1] and c[i] > c[i - 1] and c[i] > o[i]:
            out[i] = True
    return out


def pivot_point_reversal_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        pp = (h[i - 1] + l[i - 1] + c[i - 1]) / 3.0
        if l[i] < pp and c[i] > pp and c[i] > o[i]:
            out[i] = True
    return out


def closing_price_reversal_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if _dn(c, i - 1) and c[i] < c[i - 1] and c[i] > (h[i] + l[i]) / 2.0 and h[i] > h[i - 1]:
            out[i] = True
    return out


def open_close_reversal_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if o[i] < c[i - 1] and c[i] > o[i - 1] and _bull(o, c, i) and _dn(c, i - 1):
            out[i] = True
    return out


def two_close_reversal_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        if _dn(c, i - 1) and c[i - 1] < c[i - 2] and c[i] > c[i - 1] and c[i] > o[i]:
            out[i] = True
    return out


def wide_range_day_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(15, n):
        r = h[i] - l[i]
        avg = float(np.mean([h[k] - l[k] for k in range(i - 10, i)]))
        if r > 2 * avg and _bull(o, c, i) and c[i] > (h[i] + l[i]) / 2.0:
            out[i] = True
    return out


def weekly_reversal_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(20, n):
        if i % 5:
            continue
        lo_prev = float(np.min(l[i - 10:i - 5]))
        if float(np.min(l[i - 5:i])) < lo_prev and c[i - 1] > c[i - 6]:
            out[i - 1] = True
    return out


def vertical_run_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(12, n):
        if c[i] / c[i - 6] - 1.0 >= 0.25 and all(_bull(o, c, k) for k in range(i - 3, i + 1)):
            out[i] = True
    return out


def flat_base(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(46, n):
        seg_h = h[i - 5:i + 1].max(); seg_l = l[i - 5:i + 1].min()
        if (seg_h - seg_l) / max(seg_l, 1e-9) <= 0.05 and c[i] >= seg_h * 0.995 and _up(c, i - 6, 40, 0.05):
            out[i] = True
    return out


def pullback(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        if _up(c, i - 1, 20, 0.08) and l[i] <= c[i - 1] * 0.97 and c[i] > o[i] and c[i] > c[i - 1] * 0.99:
            out[i] = True
    return out


def busted_pattern(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        lo = float(np.min(l[i - 20:i]))
        if l[i] < lo:
            for j in range(i + 1, min(n, i + 4)):
                if c[j] > lo:
                    out[j] = True
                    break
    return out


def _gap_up(h, l, i, frac=0.02):
    return l[i] > h[i - 1] * (1 + frac)


def gap_breakaway(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        if _gap_up(h, l, i) and c[i] > o[i] and float(np.max(h[i - 20:i])) <= l[i]:
            out[i] = True
    return out


def gap_runaway(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        if _gap_up(h, l, i) and _up(c, i - 1, 15, 0.08):
            out[i] = True
    return out


def gap_exhaustion(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        if _gap_up(h, l, i) and _up(c, i - 1, 15, 0.20):
            out[i] = True
    return out


def gap_common(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        if _gap_up(h, l, i, 0.005):
            rng20 = (float(np.max(h[i - 20:i])) - float(np.min(l[i - 20:i]))) / float(np.min(l[i - 20:i]))
            if rng20 < 0.15:
                out[i] = True
    return out


def gap2h(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        if _gap_up(h, l, i) and _gap_up(h, l, i - 1):
            out[i] = True
    return out


def _vol_shape(v, i, kind, w=20):
    if i < w + 5:
        return False
    seg = v[i - w:i]
    h1 = float(np.mean(seg[:w // 2])); h2 = float(np.mean(seg[w // 2:]))
    if kind == 'u':
        return h1 > h2 * 1.3 and v[i] > h2 * 1.3
    if kind == 'dome':
        return h1 < h2 * 0.7 and v[i] < h2 * 0.7
    return abs(h1 / max(h2, 1e-9) - 1) < 0.15


def volume_u_shape(o, h, l, c, v):
    n = len(c); return np.array([_vol_shape(v, i, 'u') for i in range(n)], dtype=bool)


def volume_dome(o, h, l, c, v):
    n = len(c); return np.array([_vol_shape(v, i, 'dome') for i in range(n)], dtype=bool)


def volume_random(o, h, l, c, v):
    n = len(c); return np.array([_vol_shape(v, i, 'rand') for i in range(n)], dtype=bool)


def breakout_day_volume(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(25, n):
        if c[i] > float(np.max(h[i - 20:i])) and v[i] > 2.0 * float(np.mean(v[i - 20:i])):
            out[i] = True
    return out


def smc_eqh(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    ph = x['ph']
    for t in range(1, len(ph)):
        i1, i2 = ph[t - 1], ph[t]
        if abs(x['h'][i1] - x['h'][i2]) / x['h'][i1] > 0.002:
            continue
        j = _cross_up(c, max(x['h'][i1], x['h'][i2]), i2 + K, i2 + K + 20)
        if j > 0:
            out[j] = True
    return out


def smc_idm(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    pl = x['pl']
    for t in range(2, len(pl)):
        i1, i2 = pl[t - 1], pl[t]
        if x['l'][i2] >= x['l'][i1]:
            continue
        for j in range(i2 + K, min(n, i2 + K + 15)):
            if c[j] > x['h'][max(0, i1 - 3):i1 + 4].max():
                out[j] = True
                break
    return out


def smc_premium_discount(o, h, l, c, v):
    n = len(c); out = np.zeros(n, bool)
    for i in range(70, n):
        hi = float(np.max(h[i - 60:i])); lo = float(np.min(l[i - 60:i]))
        mid = (hi + lo) / 2.0
        if l[i - 1] < mid and c[i] > mid:
            out[i] = True
    return out


def smc_ote(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    P = x['piv']
    for t in range(1, len(P)):
        (i1, p1, s1), (i2, p2, s2) = P[t - 1], P[t]
        if not (s1 == -1 and s2 == 1):
            continue
        leg = p2 - p1
        if leg <= 0:
            continue
        for j in range(i2 + K, min(n, i2 + K + 12)):
            r = (p2 - l[j]) / leg
            if 0.62 <= r <= 0.79 and c[j] > o[j]:
                out[j] = True
                break
    return out


def alt_bat_bull(o, h, l, c, v):
    x = _ctx(o, h, l, c, v)
    return pr._harm(x, lambda r: 0.35 <= r['B'] <= 0.55 and 0.35 <= r['C'] <= 0.90 and 0.95 <= r['D'] <= 1.10)


def deep_crab_bull(o, h, l, c, v):
    x = _ctx(o, h, l, c, v)
    return pr._harm(x, lambda r: 0.85 <= r['B'] <= 0.95 and 0.35 <= r['C'] <= 0.90 and 1.55 <= r['D'] <= 1.72)


def shark_bull(o, h, l, c, v):
    x = _ctx(o, h, l, c, v)
    return pr._harm(x, lambda r: 1.10 <= r['B'] <= 1.70 and 1.55 <= r['C'] <= 2.30 and 0.80 <= r['D'] <= 0.95)


def five_zero_bull(o, h, l, c, v):
    x = _ctx(o, h, l, c, v)
    return pr._harm(x, lambda r: 1.10 <= r['B'] <= 1.70 and 1.55 <= r['C'] <= 2.30 and 0.45 <= r['D'] <= 0.55)


EVENTS = dict(pr.EVENTS)
EVENTS.update({
 'belt_hold_bull': belt_hold_bull, 'counterattack_bull': counterattack_bull, 'homing_pigeon': homing_pigeon,
 'in_neck': in_neck, 'on_neck': on_neck, 'kicking_bull': kicking_bull, 'matching_low': matching_low,
 'separating_lines_bull': separating_lines_bull, 'side_by_side_up': side_by_side_up, 'star_bull': star_bull,
 'doji_star_bull': doji_star_bull, 'stick_sandwich': stick_sandwich, 'tasuki_up': tasuki_up,
 'three_line_strike_bull': three_line_strike_bull, 'rising_three_methods': rising_three_methods,
 'three_stars_south': three_stars_south, 'tri_star_bottom': tri_star_bottom, 'inside_day': inside_day,
 'outside_day': outside_day, 'nr4': nr4, 'nr7': nr7, 'high_wave': high_wave, 'long_body': long_body,
 'short_body': short_body, 'long_shadows': long_shadows, 'hikkake_bull': hikkake_bull,
 'breakaway_bull': breakaway_bull, 'key_reversal_bull': key_reversal_bull,
 'one_day_reversal_bottom': one_day_reversal_bottom, 'hook_reversal_up': hook_reversal_up,
 'pivot_point_reversal_up': pivot_point_reversal_up, 'closing_price_reversal_up': closing_price_reversal_up,
 'open_close_reversal_up': open_close_reversal_up, 'two_close_reversal_bull': two_close_reversal_bull,
 'wide_range_day_up': wide_range_day_up, 'weekly_reversal_up': weekly_reversal_up,
 'vertical_run_up': vertical_run_up, 'flat_base': flat_base, 'pullback': pullback,
 'busted_pattern': busted_pattern, 'gap_breakaway': gap_breakaway, 'gap_runaway': gap_runaway,
 'gap_exhaustion': gap_exhaustion, 'gap_common': gap_common, 'gap2h': gap2h,
 'volume_u_shape': volume_u_shape, 'volume_dome': volume_dome, 'volume_random': volume_random,
 'breakout_day_volume': breakout_day_volume, 'smc_eqh': smc_eqh, 'smc_idm': smc_idm,
 'smc_premium_discount': smc_premium_discount, 'smc_ote': smc_ote,
 'alt_bat_bull': alt_bat_bull, 'deep_crab_bull': deep_crab_bull, 'shark_bull': shark_bull,
 'five_zero_bull': five_zero_bull,
})
