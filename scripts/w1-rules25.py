#!/usr/bin/env python3
"""rules_w1_src25.py - worker 1, batch 25: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _atr, _pivhigh, _pivlow


def src_nvoZPYJt(o, h, l, c, v):
    """nvoZPYJt L33-52,140-190,345-390,400-476: buySignal = bullStage == 2 and
    bar_index > bullBreakBar and bullRetest and bullConfirm and close > longStop.
    A bullish sweep (low through the swing low, close back above it, level not already
    taken) opens stage 1; it dies after 20 bars or if the low takes out the sweep low; a
    close above the swing high moves it to stage 2. The entry needs a retest of the zone
    the move left (a bullish three-bar gap or the order block, "FVG or OB" by default) and
    a confirmation candle with a body of at least 50% of its range, with the close above
    the sweep low minus 0.2 ATR."""
    m = len(c)
    a = _atr(h, l, c, 14)
    pl = _pivlow(l, 5)
    ph = _pivhigh(h, 5)
    out = np.zeros(m, dtype=bool)
    jl = jh = 0
    swing_low = swing_high = None
    low_taken = high_taken = False
    stage = 0
    start = brk_bar = -10 ** 6
    sweep_low = np.nan
    fvg = None
    ob = None
    for i in range(10, m):
        while jl < len(pl) and pl[jl][0] <= i:
            swing_low = pl[jl][2]; jl += 1; low_taken = False
        while jh < len(ph) and ph[jh][0] <= i:
            swing_high = ph[jh][2]; jh += 1; high_taken = False
        if not np.isfinite(a[i]):
            continue
        bull_sweep = (swing_low is not None and not low_taken
                      and l[i] < swing_low and c[i] > swing_low)
        bull_bos = (swing_high is not None and not high_taken and c[i] > swing_high)
        if bull_sweep:
            low_taken = True
            stage = 1
            start = i
            sweep_low = l[i]
            fvg = None
            ob = None
        if stage > 0 and (i - start > 20 or l[i] < sweep_low):
            stage = 0
        if stage == 1 and bull_bos and i > start:
            stage = 2
            brk_bar = i
            # the order block: the last down candle of the leg into the break
            k = i - 1
            while k > start and c[k] >= o[k]:
                k -= 1
            ob = (h[k], l[k]) if k > start else None
        if bull_bos:
            high_taken = True
        # a bullish gap left after the break becomes the zone the entry waits for
        if stage == 2 and i > brk_bar and l[i] > h[i - 2] and i - brk_bar <= 20:
            fvg = (l[i], h[i - 2])
        if stage != 2:
            continue
        rng = h[i] - l[i]
        confirm = rng > 0 and c[i] > o[i] and abs(c[i] - o[i]) >= rng * 0.50
        retest = False
        if fvg is not None and i > brk_bar:
            retest = retest or (h[i] >= fvg[1] and l[i] <= fvg[0])
        if ob is not None:
            retest = retest or (l[i] <= ob[0] and h[i] >= ob[1])
        if retest and confirm and c[i] > sweep_low - 0.2 * a[i]:
            out[i] = True
    return out


EVENTS = {'nvoZPYJt': src_nvoZPYJt}
NOTES = {'nvoZPYJt': 'من الكود: كسر سيولة ثم كسر هيكل (مرحلتان)، ثم إعادة اختبار الفجوة أو بلوك الأوامر مع شمعة تأكيد بجسم 50%'}
