# -*- coding: utf-8 -*-
"""pattern-rules-b4.py - batch 4: the three shapes still missing from the user's list
(diamond, hanging man, gravestone doji), written as numeric rules before measuring.
"""
import importlib.util
import os
import numpy as np

_s = importlib.util.spec_from_file_location('pr', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pattern-rules-b3.py'))
pr = importlib.util.module_from_spec(_s); _s.loader.exec_module(pr)
K = pr.K
_ctx = pr._ctx
_cross_up = pr._cross_up
_dn = pr.pr._prior_down
_up = pr.pr._prior_up


def diamond_bottom(o, h, l, c, v):
    """Diamond bottom, numeric rule (flagged as a judgement call in the catalogue):
    six alternating pivots L-H-L-H-L-H over 20-200 bars. The first half widens
    (later high above the first high AND later low below the first low), the second half
    narrows (the last high is below the middle high and the last low is above the middle
    low). Trigger: close above the highest high of the pattern."""
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    P = x['piv']
    for t in range(5, len(P)):
        w = P[t - 5:t + 1]
        kinds = [q[2] for q in w]
        if kinds not in ([-1, 1, -1, 1, -1, 1], [1, -1, 1, -1, 1, -1]):
            continue
        idx = [q[0] for q in w]
        if not (20 <= idx[-1] - idx[0] <= 200):
            continue
        lo1, hi1 = x['l'][idx[0]], x['h'][idx[1]]
        lo2, hi2 = x['l'][idx[2]], x['h'][idx[3]]
        lo3, hi3 = x['l'][idx[4]], x['h'][idx[5]]
        widen = (max(hi1, hi2) > hi1 * 1.01) and (min(lo1, lo2) < lo1 * 0.99)
        narrow = (hi3 < max(hi1, hi2)) and (lo3 > min(lo1, lo2))
        if not (widen and narrow):
            continue
        level = max(hi1, hi2, hi3)
        j = _cross_up(c, level, idx[-1] + K, idx[-1] + K + 20)
        if j > 0:
            out[j] = True
    return out


def hanging_man(o, h, l, c, v):
    """Same candle as the hammer (small body in the top third, lower shadow >= 2x the body,
    upper shadow <= 15% of the range) but after a RISE of 3% in the prior 10 sessions."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        r = h[i] - l[i]
        if r <= 0:
            continue
        b = abs(c[i] - o[i])
        if b > 0.35 * r:
            continue
        upper = h[i] - max(o[i], c[i]); lower = min(o[i], c[i]) - l[i]
        if lower < 2.0 * max(b, 1e-9) or upper > 0.15 * r:
            continue
        if not _up(c, i):
            continue
        out[i] = True
    return out


def gravestone_doji(o, h, l, c, v):
    """Doji (body <= 10% of the range) with an upper shadow >= 60% of the range and a lower
    shadow <= 10%, after a rise of 3% in the prior 10 sessions."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(11, n):
        r = h[i] - l[i]
        if r <= 0 or abs(c[i] - o[i]) > 0.1 * r:
            continue
        upper = h[i] - max(o[i], c[i]); lower = min(o[i], c[i]) - l[i]
        if upper < 0.6 * r or lower > 0.1 * r:
            continue
        if not _up(c, i):
            continue
        out[i] = True
    return out




def doji_plain(o, h, l, c, v):
    """Plain doji: the body is at most 10% of the range, AND it is neither a dragonfly
    (lower shadow >= 60% of the range) nor a gravestone (upper shadow >= 60% of the range):
    both shadows must be at least 20% of the range. No trend filter, no direction."""
    n = len(c); out = np.zeros(n, bool)
    for i in range(5, n):
        r = h[i] - l[i]
        if r <= 0 or abs(c[i] - o[i]) > 0.1 * r:
            continue
        upper = h[i] - max(o[i], c[i]); lower = min(o[i], c[i]) - l[i]
        if upper < 0.2 * r or lower < 0.2 * r:
            continue
        out[i] = True
    return out

EVENTS = dict(pr.EVENTS)
EVENTS.update({'diamond_bottom': diamond_bottom, 'hanging_man': hanging_man, 'gravestone_doji': gravestone_doji, 'doji_plain': doji_plain})
