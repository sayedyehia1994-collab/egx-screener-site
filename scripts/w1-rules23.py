#!/usr/bin/env python3
"""rules_w1_src23.py - worker 1, batch 23: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _atr, _pivhigh, _pivlow


def src_xbpfQupQ(o, h, l, c, v):
    """xbpfQupQ L66-101: a sweep of a liquidity swing (length 8) must be followed within 20
    bars by a market structure shift (a close beyond the 3-bar structure swing), the shift
    must leave a bullish three-bar gap within 2 bars and at least 0.10 ATR wide, and a limit
    order is placed 50% into that gap and lives 20 bars. The event is the bar that fills
    that limit order - the entry the script actually trades, not the sweep. The trade
    management (stop, targets, reversal exit) is not part of the event."""
    m = len(c)
    a = _atr(h, l, c, 14)
    pool = _pivlow(l, 8)
    inner = _pivhigh(h, 3)
    out = np.zeros(m, dtype=bool)
    jp = ji = 0
    pools = []
    inner_hi = None
    pend_sweep = None      # bar of the sweep
    pend_mss = None        # (bar, gap_top, gap_bot)
    order = None           # (bar, entry_level)
    for i in range(20, m):
        while jp < len(pool) and pool[jp][0] <= i:
            pools.append((pool[jp][1], pool[jp][2]))
            jp += 1
        while ji < len(inner) and inner[ji][0] <= i:
            inner_hi = inner[ji][2]
            ji += 1
        if not np.isfinite(a[i]):
            continue
        # 1) sweep
        if pools:
            p, lv = pools[-1]
            if l[i] < lv and c[i] > lv:
                pend_sweep = i
                pools.pop()
        # 2) MSS after the sweep
        if pend_sweep is not None and i - pend_sweep <= 20:
            if inner_hi is not None and c[i] > inner_hi and c[i - 1] <= inner_hi:
                pend_mss = i
                pend_sweep = None
        elif pend_sweep is not None and i - pend_sweep > 20:
            pend_sweep = None
        # 3) the gap the shift left
        if pend_mss is not None and 0 <= i - pend_mss <= 2:
            if l[i] > h[i - 2] and (l[i] - h[i - 2]) >= 0.10 * a[i]:
                gap_top, gap_bot = l[i], h[i - 2]
                entry = gap_top - (gap_top - gap_bot) * 0.50
                order = (i, entry)
                pend_mss = None
        # 4) the fill
        if order is not None:
            bar, entry = order
            if i > bar and l[i] <= entry:
                out[i] = True
                order = None
            elif i - bar > 20:
                order = None
    return out


EVENTS = {'xbpfQupQ': src_xbpfQupQ}
NOTES = {'xbpfQupQ': 'من الكود: كسر سيولة (8) ثم كسر هيكل (3) خلال 20 جلسة، وفجوة صاعدة خلال جلستين، وأمر معلق عند 50% من الفجوة يُنفَّذ خلال 20 جلسة'}
