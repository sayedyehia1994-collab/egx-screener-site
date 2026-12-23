#!/usr/bin/env python3
"""rules_w1_src18.py - worker 1, batch 18: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _pivlow


def src_Tl7h2xfX(o, h, l, c, v):
    """Tl7h2xfX L12-15,97-128: the reaction zone of the active up leg is the 0.50 to 0.618
    retracement of it (zoneLo/zoneHi defaults), and the alert fires on the first close that
    enters that zone. The leg is the last confirmed swing low to the highest high since,
    which is how the script anchors its auto-Fibonacci; the goal/failure bookkeeping is not
    part of the event."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    pivc = _pivlow(l, 12)
    j = 0
    leg_lo = None
    leg_hi = None
    for i in range(13, m):
        while j < len(pivc) and pivc[j][0] <= i:
            leg_lo = pivc[j][2]
            leg_hi = h[i]
            j += 1
        if leg_lo is None:
            continue
        leg_hi = max(leg_hi, h[i])
        if leg_hi <= leg_lo:
            continue
        rng = leg_hi - leg_lo
        z_hi = leg_hi - rng * 0.50
        z_lo = leg_hi - rng * 0.618
        if z_lo <= c[i] <= z_hi and not (z_lo <= c[i - 1] <= z_hi):
            out[i] = True
    return out


EVENTS = {'Tl7h2xfX': src_Tl7h2xfX}
NOTES = {'Tl7h2xfX': 'من الكود: أول إغلاق يدخل منطقة رد الفعل 0.50-0.618 لتصحيح الموجة الصاعدة'}
