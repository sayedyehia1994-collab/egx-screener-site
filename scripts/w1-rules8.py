#!/usr/bin/env python3
"""rules_w1_src8.py - worker 1, batch 8: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _pivhigh


def src_RZ3YobrS(o, h, l, c, v):
    """RZ3YobrS L38-45,285-315: a falling resistance line through the last two swing highs
    (pivLen 5, the newer one lower, the line must not have been closed through between
    them), and the event is a close above the line after a close at or below it a slope
    earlier. The line lives 150 bars. The script's higher-timeframe trend gate (trendOn,
    true by default) is not reproduced on a daily-only panel, so this fires on every break
    rather than only with-trend ones; the row note says so. The line is dropped if any
    close between the two swings already crossed it, as the source requires."""
    m = len(c)
    ph = _pivhigh(h, 5)
    out = np.zeros(m, dtype=bool)
    res = None            # (bar1, px1, bar2, px2, slope)
    j = 0
    for i in range(10, m):
        while j < len(ph) and ph[j][0] <= i:
            p, pv = ph[j][1], ph[j][2]
            j += 1
            prev = None
            for k in range(j - 2, -1, -1):
                if ph[k][1] < p:
                    prev = (ph[k][1], ph[k][2])
                    break
            if prev is None or not (pv < prev[1]):
                continue
            slope = (pv - prev[1]) / (p - prev[0])
            ok = True
            for k in range(prev[0] + 1, p + 1):
                if c[k] > prev[1] + slope * (k - prev[0]):
                    ok = False          # a close already crossed the line: not a live line
                    break
            if ok:
                res = (prev[0], prev[1], p, pv, slope)
        if res is None:
            continue
        b1, p1, b2, p2, s = res
        if i - b2 > 150:
            res = None
            continue
        line = p1 + s * (i - b1)
        prevline = p1 + s * (i - 1 - b1)
        if c[i] > line and c[i - 1] <= prevline:
            out[i] = True
            res = None
    return out


EVENTS = {'RZ3YobrS': src_RZ3YobrS}
NOTES = {'RZ3YobrS': 'من الكود: كسر خط مقاومة هابط بين آخر قمتين (5) بإغلاق فوقه؛ فلتر الترند الأعلى غير منقول'}
