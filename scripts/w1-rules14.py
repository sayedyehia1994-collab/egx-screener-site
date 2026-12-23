#!/usr/bin/env python3
"""rules_w1_src14.py - worker 1, batch 14: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _atr, _pivlow


def src_cLCLIXsV(o, h, l, c, v):
    """cLCLIXsV L16-32,284-420: a sweep of a swing low (pivLen 5) opens a setup whose shift
    level is the highest high of the five candles before the sweep; the setup dies if the
    sweep wick is taken out or 20 candles pass, and the event is the close that clears the
    shift level. useTrend is false, oneAtATime true, so the event is the first entry while
    no trade is open. Targets at liquidity and the trade management are not part of the
    event."""
    m = len(c)
    a = _atr(h, l, c, 14)
    pivc = _pivlow(l, 5)
    out = np.zeros(m, dtype=bool)
    j = 0
    stack = []
    pend = []
    in_trade = False
    last_exit = -10 ** 6
    for i in range(10, m):
        while j < len(pivc) and pivc[j][0] <= i:
            stack.append((pivc[j][1], pivc[j][2]))
            j += 1
        stack = stack[-8:]
        swept = False
        if stack:
            p, lv = stack[-1]
            if l[i] < lv and c[i] > lv:
                swept = True
                stack.pop()
                shift = h[i - 5:i].max()
                pend.append({'bar': i, 'ext': l[i], 'shift': shift})
        # manage setups
        keep = []
        for s in pend:
            if i <= s['bar']:
                keep.append(s)
                continue
            if l[i] < s['ext'] or i - s['bar'] > 20:
                continue
            if c[i] > s['shift']:
                if not in_trade and i > last_exit:
                    out[i] = True
                    in_trade = True
                    last_exit = i
                continue
            keep.append(s)
        pend = keep
        if in_trade and i > last_exit:
            in_trade = False
    return out


EVENTS = {'cLCLIXsV': src_cLCLIXsV}
NOTES = {'cLCLIXsV': 'من الكود: كسر قاع سوينج (5) ثم إغلاق يتجاوز أعلى قمة آخر 5 شموع قبل الكسر خلال 20 جلسة'}
