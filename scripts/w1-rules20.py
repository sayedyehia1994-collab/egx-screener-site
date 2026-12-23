#!/usr/bin/env python3
"""rules_w1_src20.py - worker 1, batch 20: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _atr, _pivhigh, _pivlow


def src_HEJ9QSDw(o, h, l, c, v):
    """HEJ9QSDw L124-154,191-206,470-500: fibonacci levels from the last 8 swing legs
    (swing strength 5, minimum leg 1.0 ATR) at the script's own ratios 0.382 / 0.5 / 0.618 /
    0.705 / 0.786 measured back from the end of the leg and 1.272 / 1.618 beyond it; levels
    within 0.25 ATR of each other form a cluster; the long event is a bar whose low touches
    a support cluster and whose close stays above its bottom, with the previous close above
    the cluster mid, the cluster holding at least 3 levels, a bullish candle with a body of
    at least 30% of its range closing in its upper half, and 5 bars since the last signal.
    The trend filter is off by default."""
    m = len(c)
    a = _atr(h, l, c, 14)
    ph = _pivhigh(h, 5)
    pl = _pivlow(l, 5)
    ratios = (0.382, 0.5, 0.618, 0.705, 0.786, 1.272, 1.618)
    out = np.zeros(m, dtype=bool)
    last_sig = -10 ** 6
    jh = jl = 0
    highs = []
    lows = []
    clusters = []
    need = True
    for i in range(20, m):
        while jh < len(ph) and ph[jh][0] <= i:
            highs.append((ph[jh][1], ph[jh][2]))
            jh += 1
            need = True
        while jl < len(pl) and pl[jl][0] <= i:
            lows.append((pl[jl][1], pl[jl][2]))
            jl += 1
            need = True
        if len(highs) > 8:
            highs = highs[-8:]
        if len(lows) > 8:
            lows = lows[-8:]
        if not np.isfinite(a[i]) or a[i] <= 0 or not highs or not lows:
            continue
        if need or not clusters:
            levels = []
            for hp, hv in highs:
                for lp, lv in lows:
                    if hv <= lv or abs(hv - lv) < 1.0 * a[i]:
                        continue
                    rng = hv - lv
                    for r in ratios:
                        levels.append(hv - rng * r if r <= 1.0 else hv + rng * (r - 1.0))
            levels.sort()
            clusters = []
            if levels:
                cur = [levels[0]]
                for x in levels[1:]:
                    if x - cur[-1] <= 0.25 * a[i]:
                        cur.append(x)
                    else:
                        clusters.append((max(cur), min(cur), len(cur)))
                        cur = [x]
                clusters.append((max(cur), min(cur), len(cur)))
            need = False
        best = None
        best_cnt = 0
        for top, bot, cnt in clusters:
            mid = (top + bot) / 2.0
            if l[i] <= top and c[i] >= bot and c[i - 1] > mid and cnt > best_cnt:
                best = (top, bot)
                best_cnt = cnt
        if best is None or best_cnt < 3:
            continue
        rng = h[i] - l[i]
        body = abs(c[i] - o[i])
        if (rng > 0 and c[i] > o[i] and body >= rng * 0.30 and c[i] >= l[i] + rng * 0.5
                and i - last_sig > 5):
            out[i] = True
            last_sig = i
    return out


EVENTS = {'HEJ9QSDw': src_HEJ9QSDw}
NOTES = {'HEJ9QSDw': 'من الكود: تجمع مستويات فيبوناتشي (آخر 8 أرجل، 7 نسب، تسامح 0.25 ATR) ثم شمعة صاعدة تلمس التجمع الداعم وتغلق فوق قاعه بنصف علوي وجسم 30%'}
