#!/usr/bin/env python3
"""rules_w1_src17.py - worker 1, batch 17: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _pivlow


def src_4Fg363sp(o, h, l, c, v):
    """4Fg363sp L9-43,855-1054: an up dealing range runs from the pullback low (100%) to the
    highest high since (0%); the OTE is the 0.62 to 0.786 retracement of it, and the alert
    "Bullish OTE reached" fires when price first reaches that band. The leg comes from the
    script's ZigZag (depth 12); the pullback low is the last confirmed swing low, the range
    high the highest high since it, and the leg is dead once price closes below the low.
    The higher-timeframe rows of the same table are not reproduced."""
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
        if c[i] < leg_lo or leg_hi <= leg_lo:
            continue
        rng = leg_hi - leg_lo
        r = (leg_hi - c[i]) / rng
        r_prev = (leg_hi - c[i - 1]) / rng
        if 0.62 <= r <= 0.786 and r_prev < 0.62:
            out[i] = True
    return out


EVENTS = {'4Fg363sp': src_4Fg363sp}
NOTES = {'4Fg363sp': 'من الكود: نطاق صاعد من قاع التصحيح إلى أعلى قمة، والحدث أول وصول لتراجع 0.62-0.786 (OTE)'}
