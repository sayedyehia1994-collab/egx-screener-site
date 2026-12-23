#!/usr/bin/env python3
"""rules_w1_src21.py - worker 1, batch 21: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np


def src_YdFEGm0o(o, h, l, c, v):
    """YdFEGm0o L52-71,235-242: two log-scale regression channels, each fitted at the length
    with the highest absolute Pearson correlation among candidates (short: 20 to 200 in
    steps of 10), with bands at the regression line times and divided by
    exp(2.5 x residual sd). The event ported here is eOutS, a close outside the upper band
    of the short channel - the channel-breakout reading. The long-channel events and the
    ceiling/floor confirmations are not part of it. The length is chosen on the current bar
    and applied to the previous bar for the crossing test, which is the one deviation from
    the source."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    y = np.log(np.maximum(c, 1e-9))
    lens = list(range(20, 201, 10))
    best_r = np.full(m, -1.0)
    best_up = np.full(m, np.nan)
    for L in lens:
        if m <= L + 2:
            continue
        x = np.arange(L) - (L - 1) / 2.0
        sxx = float((x * x).sum())
        ones = np.ones(L)
        sy = np.convolve(y, ones, mode='valid') / L
        syy = np.convolve(y * y, ones, mode='valid') / L
        sxy = np.convolve(y, x[::-1], mode='valid') / sxx
        mean = sy
        slope = sxy
        var_y = np.maximum(syy - mean * mean, 0.0)
        var_res = np.maximum(var_y - slope * slope * sxx / L, 0.0)
        sd = np.sqrt(var_res)
        sdy = np.sqrt(var_y)
        with np.errstate(all='ignore'):
            r = np.where(sdy > 0, slope * np.sqrt(sxx) / (sdy * np.sqrt(L)), 0.0)
        fit_now = mean + slope * x[-1]
        up = np.exp(fit_now + 2.5 * sd)
        # align: the valid window ends at bar (L-1 + k)
        pad = np.full(m, np.nan)
        rpad = np.full(m, -1.0)
        pad[L - 1:] = up
        rpad[L - 1:] = np.abs(r)
        better = rpad > best_r
        best_r = np.where(better, rpad, best_r)
        best_up = np.where(better, pad, best_up)
    for i in range(60, m):
        if not np.isfinite(best_up[i]) or not np.isfinite(best_up[i - 1]):
            continue
        if c[i] > best_up[i] and c[i - 1] <= best_up[i - 1]:
            out[i] = True
    return out


EVENTS = {'YdFEGm0o': src_YdFEGm0o}
NOTES = {'YdFEGm0o': 'من الكود: قناة انحدار لوغاريتمية بأفضل طول ارتباط (20-200)، والحدث إغلاق خارج الحد الأعلى للقناة القصيرة'}
