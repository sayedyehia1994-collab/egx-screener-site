#!/usr/bin/env python3
"""rules_w1_src24.py - worker 1, batch 24: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _atr, _pivhigh


def src_z5B14R17(o, h, l, c, v):
    """z5B14R17 L54,300-390: a bullish order block is the lowest candle of the leg into a
    close above the 3-bar swing high. A test starts when price trades into the block, and
    the test is held when a bar closes confK (1.0) ATR beyond the block's near edge, the ATR
    being the one measured when the test started; that held test is evConf, the event
    ported here. The block is broken when the close falls below it. The zone padding and
    the depth grading the script draws are not reproduced."""
    m = len(c)
    a = _atr(h, l, c, 14)
    ph = _pivhigh(h, 3)
    out = np.zeros(m, dtype=bool)
    j = 0
    lvl = None
    zones = []      # [top, bot, testOn, tAtr, dead]
    for i in range(10, m):
        while j < len(ph) and ph[j][0] <= i:
            lvl = (ph[j][1], ph[j][2])
            j += 1
        if lvl is not None and i > 2 and c[i] > lvl[1] and c[i - 1] <= lvl[1]:
            lo = lvl[0] + 1
            if lo < i:
                k = lo + int(np.argmin(l[lo:i]))
                zones.append([h[k], l[k], False, np.nan, False])
            lvl = None
        zones = zones[-30:]
        if not np.isfinite(a[i]):
            continue
        for z in zones:
            if z[4]:
                continue
            top, bot = z[0], z[1]
            if c[i] < bot:
                z[4] = True
                continue
            if not z[2] and l[i] <= top and l[i] >= bot:
                z[2] = True
                z[3] = a[i]
                continue
            if z[2] and np.isfinite(z[3]) and c[i] >= top + 1.0 * z[3]:
                out[i] = True
                z[2] = False
                break
    return out


EVENTS = {'z5B14R17': src_z5B14R17}
NOTES = {'z5B14R17': 'من الكود: بلوك طلب صاعد (أدنى شمعة قبل كسر قمة 3) يُختبر ثم يُغلق 1 ATR فوق حدّه العلوي = تأكيد البلوك'}
