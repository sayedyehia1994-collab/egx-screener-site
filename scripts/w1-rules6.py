#!/usr/bin/env python3
"""rules_w1_src6.py - worker 1, batch 6: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _ema, _atr


def src_q1KiLkSn(o, h, l, c, v):
    """q1KiLkSn L39-55,97-150: the trail line is an EMA(hlc3,14) displaced by 1.8 ATR(14);
    in an uptrend it only rises, a close below it flips the trend down, and while a range
    zone is open the line is frozen. upSig = a flip up (UP entry) or a close beyond the
    zone's top plus the 0.1 ATR buffer in the trend direction (BUY entry). Zone: the line
    moved no more than 0.05 ATR(100) over 5 bars and those bars spanned under 2.2 ATR(100).
    useTrend false, so no trend-EMA gate. WARM 110 bars."""
    m = len(c)
    hlc3 = (h + l + c) / 3.0
    mid = _ema(hlc3, 14)
    atrL = _atr(h, l, c, 14)
    atrZ = _atr(h, l, c, 100)
    out = np.zeros(m, dtype=bool)
    tLine = np.nan
    tDir = 0
    zOn = False
    zTop = zBot = np.nan
    zEnd = -1000
    hist = []
    for i in range(110, m):
        if not (np.isfinite(mid[i]) and np.isfinite(atrL[i]) and np.isfinite(atrZ[i])):
            continue
        bandLo = mid[i] - 1.8 * atrL[i]
        bandHi = mid[i] + 1.8 * atrL[i]
        flipNow = 0
        breakNow = 0
        if zOn:
            if c[i] > zTop + 0.1 * atrZ[i]:
                breakNow = 1
            elif c[i] < zBot - 0.1 * atrZ[i]:
                breakNow = -1
        frozen = zOn and breakNow == 0
        if not np.isfinite(tLine):
            tDir = 1 if c[i] >= mid[i] else -1
            tLine = bandLo if tDir == 1 else bandHi
        elif not frozen:
            bw = bandLo if tDir == 1 else bandHi
            tLine = max(tLine, bw) if tDir == 1 else min(tLine, bw)
            if tDir * c[i] < tDir * tLine:
                tDir = -tDir
                tLine = bandLo if tDir == 1 else bandHi
                flipNow = tDir
        against = breakNow != 0 and breakNow != tDir
        spanHi = h[i - 4:i + 1].max()
        spanLo = l[i - 4:i + 1].min()
        tLine = float(tLine)
        hist.append(tLine)
        hist = hist[-5:]
        drift = (max(hist) - min(hist)) if len(hist) == 5 else np.inf
        if breakNow != 0:
            zOn = False
            zEnd = i
        if (not zOn and breakNow == 0 and i - zEnd >= 5 and drift <= 0.05 * atrZ[i]
                and spanHi - spanLo < 2.2 * atrZ[i]):
            zOn = True
            zTop = spanHi
            zBot = spanLo
        if (flipNow == 1) or (breakNow == 1 and not against):
            out[i] = True
    return out


def src_ktL4W0WA(o, h, l, c, v):
    """ktL4W0WA L21-110: a box opens when the last 20 bars span no more than 3 ATR(14); the
    event is the first close beyond the box top. The box ends on a close beyond either
    edge or after 500 bars. WARM 100 bars."""
    m = len(c)
    a = _atr(h, l, c, 14)
    out = np.zeros(m, dtype=bool)
    building = False
    birth = 0
    top = bot = np.nan
    for i in range(100, m):
        if not np.isfinite(a[i]):
            continue
        if building:
            if i - birth > 500:
                building = False
            elif c[i] > top:
                out[i] = True
                building = False
            elif c[i] < bot:
                building = False
        else:
            hiN = h[i - 19:i + 1].max()
            loN = l[i - 19:i + 1].min()
            if hiN - loN <= 3.0 * a[i]:
                building = True
                birth = i
                top, bot = hiN, loN
    return out


EVENTS = {
    'q1KiLkSn': src_q1KiLkSn,
    'ktL4W0WA': src_ktL4W0WA,
}

NOTES = {
    'q1KiLkSn': 'من الكود: خط تتبع EMA14(hlc3) ±1.8 ATR؛ الشراء عند انقلاب الخط لأعلى أو إغلاق فوق سقف نطاق +0.1 ATR',
    'ktL4W0WA': 'من الكود: صندوق نطاق (20 جلسة بمدى ≤3 ATR) ثم أول إغلاق فوق سقفه',
}
