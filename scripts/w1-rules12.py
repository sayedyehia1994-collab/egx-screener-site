#!/usr/bin/env python3
"""rules_w1_src12.py - worker 1, batch 12: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _ema, _atr


def src_FqxQvZI5(o, h, l, c, v):
    """FqxQvZI5 L429-456, channel entry mode (the default): trigL = min(Donchian-20 upper
    of the previous bar, Keltner upper of the previous bar = EMA20 + 2 ATR) and
    longSig = close >= trigL with the regime filter off. The script opens one trade at a
    time, so the event is the first close that reaches the trigger, not every close above
    it; the ratchet stop and the scaling ladder are not part of the signal."""
    m = len(c)
    a = _atr(h, l, c, 14)
    e = _ema(c, 20)
    out = np.zeros(m, dtype=bool)
    for i in range(21, m):
        if not np.isfinite(a[i - 1]) or not np.isfinite(e[i - 1]):
            continue
        trig = min(h[i - 20:i].max(), e[i - 1] + 2 * a[i - 1])
        if c[i] >= trig and c[i - 1] < trig:
            out[i] = True
    return out


def src_kE1nhTTj(o, h, l, c, v):
    """kE1nhTTj L284: evDH, the "PDH taken" alert - the long-side event is a close above
    the previous session's high. The week and month levels the script also draws are not
    ported; on a daily panel the session level is the one that can be carried."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    for i in range(1, m):
        if c[i] > h[i - 1] and c[i - 1] <= h[i - 1]:
            out[i] = True
    return out


EVENTS = {'FqxQvZI5': src_FqxQvZI5, 'kE1nhTTj': src_kE1nhTTj}
NOTES = {'FqxQvZI5': 'من الكود: إغلاق يبلغ الأدنى من قناة دونشيان 20 وكيلتنر (EMA20+2ATR) للشمعة السابقة',
         'kE1nhTTj': 'من الكود: إغلاق فوق قمة الجلسة السابقة (PDH taken)'}
