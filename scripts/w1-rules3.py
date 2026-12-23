#!/usr/bin/env python3
"""rules_w1_src3.py - worker 1, batch 3: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _sma, _ema, _atr, _pivlow, _pivhigh, _body, _rng


def src_HXTuH0S0(o, h, l, c, v):
    """HXTuH0S0 L5-19: absorption = volZ >= 1.5 and barRange <= ATR(14) * 0.8 on a
    confirmed bar; the long-side marker is that bar when close >= open."""
    m = len(c)
    a = _atr(h, l, c, 14)
    out = np.zeros(m, dtype=bool)
    for i in range(21, m):
        w = v[i - 20:i]
        sd = w.std()
        if not (sd > 0) or not np.isfinite(a[i]):
            continue
        z = (v[i] - w.mean()) / sd
        if z >= 1.5 and (h[i] - l[i]) <= a[i] * 0.8 and c[i] >= o[i]:
            out[i] = True
    return out


def src_L85MMYVM(o, h, l, c, v):
    """L85MMYVM L91-111: bullRetest = low <= top and low[1] > top, where top is the top of
    a live bullish order block (the lowest candle of the leg into a break of a swing high),
    invalidated when the close falls below its bottom."""
    m = len(c)
    highs = _pivhigh(h, 3)
    out = np.zeros(m, dtype=bool)
    blocks = []          # [top, bot, live]
    j = 0
    lvl = None
    for i in range(m):
        while j < len(highs) and highs[j][0] <= i:
            lvl = (highs[j][1], highs[j][2])
            j += 1
        if lvl is not None and i > 2 and c[i] > lvl[1] and c[i - 1] <= lvl[1]:
            lo = lvl[0] + 1
            if lo < i:
                k = lo + int(np.argmin(l[lo:i]))
                blocks.append([h[k], l[k], True])
            lvl = None
        blocks = blocks[-20:]
        for b in blocks:
            if not b[2]:
                continue
            if c[i] < b[1]:
                b[2] = False
                continue
            if l[i] <= b[0] and l[i - 1] > b[0]:
                out[i] = True
                break
    return out


def src_pCWzte2E(o, h, l, c, v):
    """pCWzte2E L95-132: buySignal = bullRegime and recentSqueeze and breakout and volOk.
    bullRegime = close > SMA200 and close > EMA50; squeeze = Bollinger(20,2) inside
    Keltner(20,2); recentSqueeze = a squeeze in the last 5 bars; breakout = close >
    highest(high,20)[1]; volOk = volume >= 1.3 * SMA(volume,20)."""
    m = len(c)
    s200 = _sma(c, 200)
    e50 = _ema(c, 50)
    s20 = _sma(c, 20)
    sd20 = np.full(m, np.nan)
    for i in range(19, m):
        sd20[i] = c[i - 19:i + 1].std()
    a = _atr(h, l, c, 20)
    av = _sma(v, 20)
    sq = np.zeros(m, dtype=bool)
    for i in range(20, m):
        if not (np.isfinite(s20[i]) and np.isfinite(sd20[i]) and np.isfinite(a[i])):
            continue
        bbU, bbL = s20[i] + 2 * sd20[i], s20[i] - 2 * sd20[i]
        kcU, kcL = e50[i] + 2 * a[i], e50[i] - 2 * a[i]
        sq[i] = bbU < kcU and bbL > kcL
    out = np.zeros(m, dtype=bool)
    for i in range(201, m):
        if not (np.isfinite(s200[i]) and np.isfinite(e50[i]) and np.isfinite(av[i])):
            continue
        if not (c[i] > s200[i] and c[i] > e50[i]):
            continue
        if not sq[max(0, i - 5):i + 1].any():
            continue
        if c[i] > h[i - 20:i].max() and v[i] >= 1.3 * av[i]:
            out[i] = True
    return out


def src_oJnsMJuC(o, h, l, c, v):
    """oJnsMJuC: an excursion begins on a bar that closes past the channel edge with none
    already running; the long excursion is a close above the upper Donchian edge (20)."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    running = False
    for i in range(21, m):
        up = h[i - 20:i].max()
        mid = (h[i - 20:i].max() + l[i - 20:i].min()) / 2.0
        if c[i] > up and not running:
            out[i] = True
            running = True
        elif running and c[i] <= mid:
            running = False
    return out


def src_LuUmzY6N(o, h, l, c, v):
    """LuUmzY6N L7: a bar is flagged when its own range exceeds 2.0x the average range of
    the bars before it; the long-side reading is that bar closing up."""
    m = len(c)
    rng = _rng(h, l)
    out = np.zeros(m, dtype=bool)
    for i in range(21, m):
        av = rng[i - 20:i].mean()
        if av > 0 and rng[i] > 2.0 * av and c[i] > o[i]:
            out[i] = True
    return out


EVENTS = {
    'HXTuH0S0': src_HXTuH0S0,
    'L85MMYVM': src_L85MMYVM,
    'pCWzte2E': src_pCWzte2E,
    'oJnsMJuC': src_oJnsMJuC,
    'LuUmzY6N': src_LuUmzY6N,
}

NOTES = {
    'HXTuH0S0': 'من الكود: حجم z ≥ 1.5 ومدى الشمعة ≤ 0.8 ATR وإغلاق أخضر',
    'L85MMYVM': 'من الكود: أول لمسة لأعلى بلوك طلب (ذيل يدخل المنطقة والعودة فوقها)',
    'pCWzte2E': 'من الكود: فوق SMA200 وEMA50 + انضغاط بولي/كيلتنر خلال 5 جلسات + إغلاق فوق أعلى 20 + حجم 1.3×',
    'oJnsMJuC': 'من الكود: بداية خروج (إغلاق فوق قناة دونشيان 20) والجلسة التي تعود للمنتصف تنهيه',
    'LuUmzY6N': 'من الكود: مدى الشمعة أكثر من ضعف متوسط مدى آخر 20 جلسة وإغلاق أخضر',
}
