#!/usr/bin/env python3
"""rules_w1_src13.py - worker 1, batch 13: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _ema, _atr, _pivhigh, _pivlow


def src_E88XeBrh(o, h, l, c, v):
    """E88XeBrh L15-27,74-100,152-240, all defaults: pressure = EMA8 of (close - avg of the
    last 3 pivot lows)/ATR(100) minus the same for the average pivot high, and
      armL = 6 bars while pressure sits above the 85th percentile of its own last 400 bars
             (and one bar less each bar after it leaves)
      brkL = armed and close > high[1] and the bar closes up
      resL = pressure above its 70th percentile and rising, previous bar was a pullback,
             and this close is above the previous high
      the event is the first trigger while no trade is open and 10 bars after the last exit.
    The trade management (stop, targets, half-out, pauses) is not part of the event."""
    m = len(c)
    a = _atr(h, l, c, 100)
    ph = _pivhigh(h, 3)
    pl = _pivlow(l, 3)
    out = np.zeros(m, dtype=bool)
    up_dist = np.full(m, np.nan)
    dn_dist = np.full(m, np.nan)
    jh = jl = 0
    hiA = []
    loA = []
    for i in range(m):
        while jh < len(ph) and ph[jh][0] <= i:
            hiA.append(ph[jh][2]); jh += 1
        while jl < len(pl) and pl[jl][0] <= i:
            loA.append(pl[jl][2]); jl += 1
        hiA = hiA[-3:]
        loA = loA[-3:]
        if not hiA or not loA or not np.isfinite(a[i]) or a[i] <= 0:
            continue
        up_dist[i] = max(0.0, c[i] - np.mean(loA)) / a[i]
        dn_dist[i] = max(0.0, np.mean(hiA) - c[i]) / a[i]
    net = _ema(np.nan_to_num(up_dist, nan=0.0), 8) - _ema(np.nan_to_num(dn_dist, nan=0.0), 8)
    armL = 0
    last_exit = -10 ** 6
    in_trade = False
    for i in range(410, m):
        hist = net[i - 400:i]
        hist = hist[np.isfinite(hist)]
        if hist.size < 100 or not np.isfinite(net[i]):
            continue
        hiBand = max(np.percentile(hist, 85), 0.0)
        rgHi = max(np.percentile(hist, 70), 0.0)
        inHi = net[i] > hiBand
        regL = net[i] > rgHi and net[i] > net[i - 1]
        armL = 6 if inHi else (0 if net[i] < 0 else max(armL - 1, 0))
        brkL = armL > 0 and c[i] > h[i - 1] and c[i] > o[i]
        resL = regL and c[i - 1] < o[i - 1] and c[i] > h[i - 1] and c[i] > o[i]
        if (brkL or resL) and not in_trade and i - last_exit >= 10:
            out[i] = True
            in_trade = True
            last_exit = i
        if in_trade and i - last_exit >= 2:
            in_trade = False
    return out


EVENTS = {'E88XeBrh': src_E88XeBrh}
NOTES = {'E88XeBrh': 'من الكود: ضغط سعري (EMA8 لمسافة السعر عن متوسط 3 قمم/قيعان بوحدات ATR100) في منطقة نادرة (شريحة 85) + إغلاق فوق قمة الشمعة السابقة'}
