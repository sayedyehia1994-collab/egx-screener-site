#!/usr/bin/env python3
"""rules_w1_src4.py - worker 1, batch 4: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _atr, _rsi, _pivlow, _sweep, _body


def _bull_engulf(o, h, l, c):
    """The script's own bullEngulf line: close > open, close[1] < open[1], open <= close[1],
    close >= open[1]."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    for i in range(1, m):
        out[i] = (c[i] > o[i] and c[i - 1] < o[i - 1]
                  and o[i] <= c[i - 1] and c[i] >= o[i - 1])
    return out


def _bull_reject(o, h, l, c):
    """The script's own bullReject line: close > open and the lower wick at least 1.5x the
    body."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    for i in range(m):
        body = c[i] - o[i]
        if body > 0 and (min(o[i], c[i]) - l[i]) >= body * 1.5:
            out[i] = True
    return out


def src_rxFvnybF(o, h, l, c, v):
    """rxFvnybF L96-117: sslSweep = low < level and close > level on an unswept SSL level
    (swingLen 8); the signal needs a confirmation candle (bullEngulf or bullReject,
    depending on the confirmation input) and the EMA/RSI filters are off by default.
    The confirmation input's default is not visible in the source, so the port takes the
    engulfing branch and the note says so."""
    sw = _sweep(l, c, _pivlow(l, 8))
    return sw & (_bull_engulf(o, h, l, c) | _bull_reject(o, h, l, c))


def src_dA4ZuUAk(o, h, l, c, v):
    """dA4ZuUAk L172: bullCollapse = sweptLow on a confirmed bar: the low trades into the
    stop-liquidity zone under a swing low (pivots 5, band 0.12 ATR) and the bar closes back
    above the level."""
    a = _atr(h, l, c, 14)
    return _sweep(l, c, _pivlow(l, 5), minpen=0.12, a=a)


def src_QUb76M4X(o, h, l, c, v):
    """QUb76M4X L105-119: bullishSweep = low < level and close > level on an unswept swing
    low (swingLen 8). The trap zone drawn afterwards is the script's display layer."""
    return _sweep(l, c, _pivlow(l, 8))


def src_QGcWM6Is(o, h, l, c, v):
    """QGcWM6Is L22-25: loTouch = rsi <= loLevel (14-period RSI, lower level 20); the candle
    the script marks is the long-side event."""
    r = _rsi(c, 14)
    m = len(c)
    out = np.zeros(m, dtype=bool)
    for i in range(15, m):
        if np.isfinite(r[i]) and r[i] <= 20:
            out[i] = True
    return out


EVENTS = {
    'rxFvnybF': src_rxFvnybF,
    'dA4ZuUAk': src_dA4ZuUAk,
    'QUb76M4X': src_QUb76M4X,
    'QGcWM6Is': src_QGcWM6Is,
}

NOTES = {
    'rxFvnybF': 'من الكود: كسر قاع سوينج (8) وإغلاق فوقه + شمعة تأكيد (ابتلاع أو رفض بذيل 1.5× الجسم)',
    'dA4ZuUAk': 'من الكود: كسر قاع سوينج (5) باختراق 0.12 ATR وإغلاق فوقه',
    'QUb76M4X': 'من الكود: كسر قاع سوينج (8) وإغلاق فوقه',
    'QGcWM6Is': 'من الكود: RSI14 عند 20 أو أقل (الشمعة التي يعلّمها السكربت)',
}
