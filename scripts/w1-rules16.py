#!/usr/bin/env python3
"""rules_w1_src16.py - worker 1, batch 16: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _atr


def src_davMa4cK(o, h, l, c, v):
    """davMa4cK L22,82-150,194,223: the ZigZag turns on a 3.0 ATR(14) move; the impulse is
    read from the last three turns (A, B, C: if |C-B| < |B-A| the impulse is A->B with C
    the pullback, otherwise B->C is the impulse and it is still running); the golden pocket
    is the 61.8% to 65% retracement of that impulse; and the alert fires on the first close
    inside the pocket. Only up impulses are long events. The target ladder and the
    confluence grid the script draws are not part of the event."""
    m = len(c)
    a = _atr(h, l, c, 14)
    out = np.zeros(m, dtype=bool)
    piv = []
    dir_ = 1
    ext = h[0]
    for i in range(1, m):
        if not np.isfinite(a[i]):
            continue
        d = 3.0 * a[i]
        if dir_ == 1:
            if h[i] > ext:
                ext = h[i]
            elif l[i] <= ext - d:
                piv.append(ext)
                dir_ = -1
                ext = l[i]
        else:
            if l[i] < ext:
                ext = l[i]
            elif h[i] >= ext + d:
                piv.append(ext)
                dir_ = 1
                ext = h[i]
        if len(piv) > 60:
            piv.pop(0)
        if len(piv) < 2:
            continue
        if len(piv) >= 3 and abs(piv[-1] - piv[-2]) < abs(piv[-2] - piv[-3]):
            aP, bP = piv[-3], piv[-2]
        else:
            aP, bP = piv[-2], piv[-1]
        if not (bP > aP):
            continue
        rng = bP - aP
        gp_hi = bP - rng * 0.618
        gp_lo = bP - rng * 0.65
        now = gp_lo <= c[i] <= gp_hi
        prev = gp_lo <= c[i - 1] <= gp_hi
        if now and not prev:
            out[i] = True
    return out


EVENTS = {'davMa4cK': src_davMa4cK}
NOTES = {'davMa4cK': 'من الكود: انعطاف ZigZag بـ3 ATR ثم أول إغلاق داخل الجيب الذهبي (61.8-65%) للاندفاع الصاعد'}
