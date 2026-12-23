#!/usr/bin/env python3
"""rules_w1_src9.py - worker 1, batch 9: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _sma, _ema, _atr, _rsi, _pivhigh


def src_ehYkSAVg(o, h, l, c, v):
    """ehYkSAVg L28-124,215-520, all defaults: longSignal = calculationsReady and
    cooldownPassed and (bullishBreakRaw or bullishReclaimRaw) and bullishBody and
    longFiltersPassed and longScore >= 60.
      src = hlc3; trend = hlc3 > EMA34 and (EMA34 - EMA34[8])/ATR14 > 0.08
      break = crossover(close, lastSwingHigh) with pivots 4/4
      reclaim = trend and low <= EMA13 and close > EMA13 and close > open
      body = close > open and |c-o|/(h-l) >= 0.30
      filters: flow >= 0.04, efficiency >= 0.22, RSI14 >= 53, ATR/ATR50 in [0.60,1.85]
      score = 25 trend + 25 structure (15 reclaim) + min(20, flow*20)
              + min(20, ER/0.6*20) + min(15, max(0,(RSI-50)/20*15))
    Cooldown 3 bars."""
    m = len(c)
    src = (h + l + c) / 3.0
    atr = _atr(h, l, c, 14)
    e13 = _ema(src, 13)
    e34 = _ema(src, 34)
    atr50 = _sma(atr, 50)
    rsi = _rsi(src, 14)
    ph = _pivhigh(h, 4)
    # flow pressure
    rng = np.where((h - l) > 0, h - l, np.nan)
    with np.errstate(all='ignore'):
        cp = (2.0 * c - h - l) / rng
    wv = _ema(np.nan_to_num(cp * v, nan=0.0), 13)
    va = _ema(v, 13)
    with np.errstate(all='ignore'):
        flow = wv / np.maximum(va, 1e-6)
    # efficiency
    absc = np.zeros(m)
    absc[1:] = np.abs(np.diff(c))
    path = _sma(absc, 20) * 20
    with np.errstate(all='ignore'):
        er = np.where(np.isfinite(path) & (path > 0), np.minimum(1.0, np.abs(c - np.concatenate([np.full(20, np.nan), c[:-20]])) / path), 0.0)
    out = np.zeros(m, dtype=bool)
    last_sig = -10 ** 6
    j = 0
    swing_hi = None
    for i in range(60, m):
        while j < len(ph) and ph[j][0] <= i:
            swing_hi = ph[j][2]
            j += 1
        if not (np.isfinite(e34[i]) and np.isfinite(e34[i - 8]) and np.isfinite(atr[i]) and atr[i] > 0):
            continue
        drift = (e34[i] - e34[i - 8]) / atr[i]
        bull_trend = src[i] > e34[i] and drift > 0.08
        brk = swing_hi is not None and c[i] > swing_hi and c[i - 1] <= swing_hi
        rec = (bull_trend and np.isfinite(e13[i]) and l[i] <= e13[i] and c[i] > e13[i] and c[i] > o[i])
        body = rng[i]
        body_ok = body > 0 and c[i] > o[i] and abs(c[i] - o[i]) / body >= 0.30
        vol_ratio = atr[i] / atr50[i] if np.isfinite(atr50[i]) and atr50[i] > 0 else np.nan
        filt = (bull_trend and np.isfinite(flow[i]) and flow[i] >= 0.04
                and np.isfinite(er[i]) and er[i] >= 0.22
                and np.isfinite(rsi[i]) and rsi[i] >= 53
                and np.isfinite(vol_ratio) and 0.60 <= vol_ratio <= 1.85)
        score = (25.0 if bull_trend else 0.0)
        score += 25.0 if brk else (15.0 if rec else 0.0)
        score += min(20.0, max(0.0, flow[i] if np.isfinite(flow[i]) else 0.0) * 20.0)
        score += min(20.0, max(0.0, er[i] if np.isfinite(er[i]) else 0.0) / 0.60 * 20.0)
        score += min(15.0, max(0.0, ((rsi[i] if np.isfinite(rsi[i]) else 50.0) - 50.0) / 20.0 * 15.0))
        if (brk or rec) and body_ok and filt and score >= 60 and i - last_sig > 3:
            out[i] = True
            last_sig = i
            if brk:
                swing_hi = None
    return out


EVENTS = {'ehYkSAVg': src_ehYkSAVg}
NOTES = {'ehYkSAVg': 'من الكود: كسر قمة سوينج (4) أو استعادة EMA13، مع ميل EMA34، تدفق شمعة 0.04، كفاءة اتجاهية 0.22، RSI≥53، تقلب 0.6-1.85، ودرجة ≥60'}
