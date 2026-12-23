#!/usr/bin/env python3
"""rules_w1_src10.py - worker 1, batch 10: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _sma, _atr, _pivlow


def _stoch(c, h, l, n=14):
    m = len(c)
    raw = np.full(m, np.nan)
    for i in range(n - 1, m):
        hh = h[i - n + 1:i + 1].max()
        ll = l[i - n + 1:i + 1].min()
        if hh > ll:
            raw[i] = 100.0 * (c[i] - ll) / (hh - ll)
    return _sma(np.nan_to_num(raw, nan=0.0), 3)


def src_RaU3FHoG(o, h, l, c, v):
    """RaU3FHoG L38-52,140-160: triggerLong = piercedLow and validWick and isBearExhausted,
    with piercedLow = low < level and close > level, validWick = lower wick >= 38% of the
    candle, isBearExhausted = smoothed stochastic(14,3) <= 25 and low <= TMA lower band
    (centre - 1.5 ATR). The TMA length is the script's input; 20 is used here (SMA of two
    SMA 10s), and the row note says so."""
    m = len(c)
    a = _atr(h, l, c, 14)
    st = _stoch(c, h, l, 14)
    sma10 = _sma(c, 10)
    tma = _sma(np.nan_to_num(sma10, nan=np.nan), 10)
    out = np.zeros(m, dtype=bool)
    pivc = _pivlow(l, 15)
    j = 0
    stack = []
    for i in range(m):
        while j < len(pivc) and pivc[j][0] <= i:
            stack.append(pivc[j][2])
            j += 1
        stack = stack[-5:]
        if not stack or not np.isfinite(a[i]) or not np.isfinite(tma[i]) or not np.isfinite(st[i]):
            continue
        lvl = stack[-1]
        rng = h[i] - l[i]
        if rng <= 0:
            continue
        wick = (min(o[i], c[i]) - l[i]) / rng
        if l[i] < lvl and c[i] > lvl and wick >= 0.38 and st[i] <= 25 and l[i] <= tma[i] - 1.5 * a[i]:
            out[i] = True
            stack.pop()
    return out


def src_2zLU3Npn(o, h, l, c, v):
    """2zLU3Npn L47-154,283-310: the bullish (sell-side) sweep = low < level - 0.05 ATR and
    close > level with the lower wick at least 30% of the bar, on a confirmed bar, against
    a pool that lives 250 bars (pivot strength 6)."""
    m = len(c)
    a = _atr(h, l, c, 14)
    out = np.zeros(m, dtype=bool)
    pivc = _pivlow(l, 6)
    j = 0
    stack = []
    for i in range(m):
        while j < len(pivc) and pivc[j][0] <= i:
            stack.append((pivc[j][1], pivc[j][2]))
            j += 1
        stack = [s for s in stack if i - s[0] <= 250][-5:]
        if not stack or not np.isfinite(a[i]):
            continue
        p, lvl = stack[-1]
        rng = h[i] - l[i]
        if rng <= 0:
            continue
        wick = (min(o[i], c[i]) - l[i]) / rng
        if l[i] < lvl - 0.05 * a[i] and c[i] > lvl and wick >= 0.30:
            out[i] = True
            stack.pop()
    return out


EVENTS = {'RaU3FHoG': src_RaU3FHoG, '2zLU3Npn': src_2zLU3Npn}
NOTES = {'RaU3FHoG': 'من الكود: كسر قاع سيولة بذيل 38% + ستوكاستيك 14/3 ≤25 + تحت قناة TMA السفلى (طول TMA 20 هنا)',
         '2zLU3Npn': 'من الكود: كسر قاع سيولة باختراق 0.05 ATR وإغلاق فوقه + ذيل 30%'}
