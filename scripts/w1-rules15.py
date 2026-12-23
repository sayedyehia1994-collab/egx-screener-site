#!/usr/bin/env python3
"""rules_w1_src15.py - worker 1, batch 15: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np


def src_uIwPor0E(o, h, l, c, v):
    """uIwPor0E L8-26,120-160,231-270, all defaults: a post-move consolidation box is
    confirmed when a 12-bar move of at least 1.75x the pre-move ATR(30) was at least 40%
    efficient, the following 8-bar base is at most 4 ATR and at most 1.10x the move wide,
    retraces at most 80% of it, is at most 60% efficient, drifts at most 0.70 of its width,
    averages at least 0.15 candle overlap and its mean true range is at most 1.10x the
    move's. The event is a close above the box top; the box expires after 60 bars and a new
    one waits 3 bars."""
    m = len(c)
    tr = np.zeros(m)
    tr[0] = h[0] - l[0]
    for i in range(1, m):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    atr = np.full(m, np.nan)
    n = 30
    if m > n:
        a = tr[:n].mean()
        atr[n - 1] = a
        for i in range(n, m):
            a = (a * (n - 1) + tr[i]) / n
            atr[i] = a
    step = np.zeros(m)
    step[1:] = np.abs(np.diff(c))
    out = np.zeros(m, dtype=bool)
    box = None
    last_end = -10 ** 6
    for i in range(60, m):
        baseLen, impulseLen = 8, 12
        j0 = i - baseLen - impulseLen
        if j0 < 31 or not np.isfinite(atr[j0]):
            continue
        move_size = abs(c[i - baseLen] - c[j0])
        move_dir = 1 if c[i - baseLen] > c[j0] else (-1 if c[i - baseLen] < c[j0] else 0)
        prior_atr = atr[j0]
        move_path = step[i - baseLen - impulseLen + 1:i - baseLen + 1].sum()
        move_eff = move_size / move_path if move_path > 0 else 0.0
        move_mean_tr = tr[i - baseLen - impulseLen + 1:i - baseLen + 1].mean()
        if box is not None:
            if c[i] > box[0]:
                out[i] = True
                box = None
                last_end = i
                continue
            if c[i] < box[1]:
                box = None
                last_end = i
                continue
            if i - box[2] >= 60:
                box = None
                last_end = i
                continue
        if box is not None or i - last_end < 3:
            continue
        top = h[i - baseLen + 1:i + 1].max()
        bot = l[i - baseLen + 1:i + 1].min()
        width = top - bot
        base_net = abs(c[i] - c[i - baseLen + 1])
        base_path = step[i - baseLen + 2:i + 1].sum()
        base_eff = base_net / base_path if base_path > 0 else 0.0
        base_drift = base_net / width if width > 0 else 1.0
        ov = []
        for k in range(i - baseLen + 2, i + 1):
            pr = min(h[k] - l[k], h[k - 1] - l[k - 1])
            inter = max(0.0, min(h[k], h[k - 1]) - max(l[k], l[k - 1]))
            ov.append(min(1.0, inter / pr) if pr > 0 else 0.0)
        overlap = float(np.mean(ov)) if ov else 0.0
        base_mean_tr = tr[i - baseLen + 1:i + 1].mean()
        range_ratio = base_mean_tr / move_mean_tr if move_mean_tr > 0 else np.nan
        adverse = (c[i - baseLen] - bot) if move_dir == 1 else (top - c[i - baseLen])
        retrace = adverse / move_size if move_size > 0 else np.nan
        if not np.isfinite(range_ratio) or not np.isfinite(retrace):
            continue
        meaningful = move_dir != 0 and move_size >= 1.75 * prior_atr and move_eff >= 0.40
        sideways = (width <= 4.0 * prior_atr and width <= 1.10 * move_size
                    and base_eff <= 0.60 and base_drift <= 0.70 and overlap >= 0.15)
        if meaningful and sideways and retrace <= 0.80 and range_ratio <= 1.10:
            box = (top, bot, i)
    return out


EVENTS = {'uIwPor0E': src_uIwPor0E}
NOTES = {'uIwPor0E': 'من الكود: حركة 12 جلسة ≥1.75 ATR ثم صندوق تجميع 8 جلسات بشروط العرض والكفاءة والتراجع، والحدث إغلاق فوق سقف الصندوق'}
