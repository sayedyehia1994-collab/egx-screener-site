#!/usr/bin/env python3
"""rules_w1_src2.py - worker 1, rows 1-250, batch 2: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import (_sma, _ema, _atr, _rsi, _pivlow, _pivhigh, _sweep, _break_level,
                          _body, _rng)


def src_MLazHlmA(o, h, l, c, v):
    """MLazHlmA L26: longSignal = ta.crossover(emaFast, emaSlow) and (not useRsiFilter or
    rsi >= rsiLongMin). Defaults 9/21 EMA, RSI 14, minimum 50."""
    ef = _ema(c, 9); es = _ema(c, 21); r = _rsi(c, 14)
    m = len(c); out = np.zeros(m, dtype=bool)
    for i in range(22, m):
        if np.isfinite(ef[i]) and np.isfinite(es[i]) and np.isfinite(r[i]):
            if ef[i] > es[i] and ef[i - 1] <= es[i - 1] and r[i] >= 50:
                out[i] = True
    return out


def src_d4BOvUex(o, h, l, c, v):
    """d4BOvUex L49-58: dip = up and (rsi2 < rsiMax or ibs <= ibsMax) with atr > 0;
    up = close > SMA(200); rsi2 = the two-bar RSI; ibs = where the close sits in the
    candle; rsiMax 10, ibs bottom 20%. Entry at the next open is the harness's own entry."""
    m = len(c)
    s200 = _sma(c, 200)
    r2 = _rsi(c, 2)
    rng = _rng(h, l)
    out = np.zeros(m, dtype=bool)
    a = _atr(h, l, c, 14)
    for i in range(201, m):
        if not (np.isfinite(s200[i]) and np.isfinite(a[i]) and a[i] > 0 and c[i] > s200[i]):
            continue
        ibs = (c[i] - l[i]) / rng[i] if rng[i] > 0 else np.nan
        if (np.isfinite(r2[i]) and r2[i] < 10) or (np.isfinite(ibs) and ibs <= 0.2):
            out[i] = True
    return out


def src_4XUZhsa0(o, h, l, c, v):
    """4XUZhsa0: fromBelow = close[1] < VAL[1] and close >= VAL and close < POC, on a
    rolling price-by-volume profile (each bar's volume into the bin of its close); the
    event is that reclaim. VAL/POC are the 70% value area of the rolling window."""
    m = len(c)
    n = 60
    val = np.full(m, np.nan); poc = np.full(m, np.nan)
    for i in range(n - 1, m):
        wc = c[i - n + 1:i + 1]; wv = v[i - n + 1:i + 1]
        tot = wv.sum()
        if not (tot > 0):
            continue
        order = np.argsort(wc, kind='stable')
        px = wc[order]; cw = np.cumsum(wv[order])
        poc[i] = px[int(np.argmax(wv))]
        lo_k = int(np.searchsorted(cw, 0.15 * tot))
        hi_k = int(np.searchsorted(cw, 0.85 * tot))
        val[i] = px[min(len(px) - 1, lo_k)]
        _ = hi_k
    out = np.zeros(m, dtype=bool)
    for i in range(n, m):
        if np.isfinite(val[i]) and np.isfinite(val[i - 1]) and np.isfinite(poc[i]):
            if c[i - 1] < val[i - 1] and c[i] >= val[i] and c[i] < poc[i]:
                out[i] = True
    return out


def src_BGlnDytN(o, h, l, c, v):
    """BGlnDytN L66: breakUp = close > upLvl and close[1] <= upLvl, where upLvl is the
    active pivot-high resistance line. The strategy's paper-trading layer is not ported."""
    return _break_level(c, _pivhigh(h, 5), 5)


def src_UjEaxLlD(o, h, l, c, v):
    """UjEaxLlD L186-207: after a close across the moving average the setup is armed, and
    the signal is a close above trigLevel = the lower of the swing high of the five bars
    before the crossover and the crossover bar's high, with a bullish candle."""
    m = len(c)
    s = _sma(c, 50)
    out = np.zeros(m, dtype=bool)
    for i in range(51, m):
        if not (np.isfinite(s[i]) and c[i] > s[i] and c[i - 1] <= s[i - 1]):
            continue
        trig = min(h[i - 5:i].max(), h[i])
        for k in range(i + 1, min(m, i + 21)):
            if c[k] < s[k]:
                break
            if c[k] > trig and c[k] > o[k]:
                out[k] = True
                break
    return out


def src_koWkCXPJ(o, h, l, c, v):
    """koWkCXPJ L9-24: genuine_bull_breakout = high > local_resistance and close >
    local_resistance and has_high_volume and (close - low) >= range * 0.8, with
    local_resistance = highest(high, lookback)[1]. lookback and the volume multiple are
    the script's inputs; 20 and 1.5 are used here."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    for i in range(21, m):
        res = h[i - 20:i].max()
        av = v[i - 20:i].mean()
        rng = h[i] - l[i]
        if rng <= 0:
            continue
        if h[i] > res and c[i] > res and av > 0 and v[i] > av * 1.5 and (c[i] - l[i]) >= rng * 0.8:
            out[i] = True
    return out


def src_UhvduEgv(o, h, l, c, v):
    """UhvduEgv L42: bullBOS = ta.crossover(close, lastSwingHigh), the structure break the
    script marks as the potential bullish order block formation."""
    return _break_level(c, _pivhigh(h, 5), 5)


def src_6oLXUSIc(o, h, l, c, v):
    """6oLXUSIc: the first touch of a bullish three-candle gap (low > high[2]) is the
    'First touch' event the script alerts on."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    for i in range(2, m):
        if l[i] > h[i - 2]:
            ghi = l[i]
            for k in range(i + 1, min(m, i + 60)):
                if l[k] <= ghi:
                    out[k] = True
                    break
    return out


def src_xxpyfbQg(o, h, l, c, v):
    """xxpyfbQg: newLong (a bullish gap overlapping a bearish one) and firstTest, the first
    time price trades into a live BPR. The event here is that first test."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    bull = [(i, h[i - 2], l[i]) for i in range(2, m) if l[i] > h[i - 2]]
    bear = [(i, h[i], l[i - 2]) for i in range(2, m) if h[i] < l[i - 2]]
    bi = 0
    for si, slo, shi in bear:
        while bi < len(bull) and bull[bi][0] < si - 10:
            bi += 1
        for k in range(bi, len(bull)):
            bix, blo, bhi = bull[k]
            if bix >= si:
                break
            lo, hi = max(blo, slo), min(bhi, shi)
            if lo >= hi:
                continue
            for t in range(si + 1, min(m, si + 60)):
                if l[t] <= hi:
                    out[t] = True
                    break
    return out


def src_iFRYE9wZ(o, h, l, c, v):
    """iFRYE9wZ L122-133: sweepLow, an equal-lows pool traded through. The pool is two
    swing lows (pivot 5) within the script's tolerance; the event is the bar that trades
    through the pool's low."""
    m = len(c)
    a = _atr(h, l, c, 14)
    pivc = _pivlow(l, 5)
    out = np.zeros(m, dtype=bool)
    j = 0; live = []
    for i in range(m):
        while j < len(pivc) and pivc[j][0] <= i:
            live.append(pivc[j][2]); j += 1
        live = live[-6:]
        if len(live) < 2 or not np.isfinite(a[i]):
            continue
        lv = min(live[-2:])
        if abs(live[-1] - live[-2]) <= 0.25 * a[i] and l[i] < lv:
            out[i] = True
    return out


def src_uhzCM1wK(o, h, l, c, v):
    """uhzCM1wK: the first touch of a live buy zone, a zone that runs from a swing low's
    wick to its body and dies when a candle closes through it. The script buys at the
    zone's top edge, so the event is the bar that trades into the zone and holds it."""
    m = len(c)
    pl = _pivlow(l, 5)
    out = np.zeros(m, dtype=bool)
    zones = []
    j = 0
    for i in range(m):
        while j < len(pl) and pl[j][0] <= i - 1:
            p, lv = pl[j][1], pl[j][2]
            zones.append([lv, max(o[p], c[p]), False])
            j += 1
        for z in zones:
            if z[2]:
                continue
            if c[i] < z[0]:
                z[2] = True
                continue
            if l[i] <= z[1] and c[i] > z[1] and c[i - 1] > z[1]:
                out[i] = True
                break
        zones = [z for z in zones if not z[2]][-30:]
    return out


def src_dvvmJjgI(o, h, l, c, v):
    """dvvmJjgI L178-185: lowerSweep = low < zoneBottom and close > zoneTop, for a zone
    built from a confirmed swing low (pivots 5). The zone's strength score is not ported."""
    m = len(c)
    a = _atr(h, l, c, 14)
    pl = _pivlow(l, 5)
    out = np.zeros(m, dtype=bool)
    j = 0; live = []
    for i in range(m):
        while j < len(pl) and pl[j][0] <= i:
            live.append(pl[j][2]); j += 1
        live = live[-20:]
        if not live or not np.isfinite(a[i]):
            continue
        zb = live[-1]
        zt = zb + 0.25 * a[i]
        if l[i] < zb and c[i] > zt:
            out[i] = True
    return out


EVENTS = {
    'MLazHlmA': src_MLazHlmA,
    'd4BOvUex': src_d4BOvUex,
    '4XUZhsa0': src_4XUZhsa0,
    'BGlnDytN': src_BGlnDytN,
    'UjEaxLlD': src_UjEaxLlD,
    'koWkCXPJ': src_koWkCXPJ,
    'UhvduEgv': src_UhvduEgv,
    '6oLXUSIc': src_6oLXUSIc,
    'xxpyfbQg': src_xxpyfbQg,
    'iFRYE9wZ': src_iFRYE9wZ,
    'uhzCM1wK': src_uhzCM1wK,
    'dvvmJjgI': src_dvvmJjgI,
}

NOTES = {
    'MLazHlmA': 'من الكود: تقاطع EMA9 فوق EMA21 وRSI14 ≥ 50',
    'd4BOvUex': 'من الكود: فوق SMA200 و(RSI2 < 10 أو الإغلاق في أسفل 20% من الشمعة)، الدخول عند الافتتاح التالي',
    '4XUZhsa0': 'من الكود: إغلاق فوق VAL من تحتها وأسفل POC (بروفايل حجمي متدحرج 60)',
    'BGlnDytN': 'من الكود: إغلاق فوق مقاومة سوينج (5)',
    'UjEaxLlD': 'من الكود: إغلاق فوق MA50 ثم إغلاق فوق أدنى من قمة 5 شموع قبل التقاطع وقمة شمعة التقاطع',
    'koWkCXPJ': 'من الكود: كسر أعلى قمة 20 جلسة بحجم 1.5× وإغلاق في أعلى 20% من الشمعة',
    'UhvduEgv': 'من الكود: تقاطع الإغلاق فوق قمة سوينج (5)',
    '6oLXUSIc': 'من الكود: أول لمسة لفجوة سعرية صاعدة',
    'xxpyfbQg': 'من الكود: أول اختبار لنطاق BPR (تداخل فجوة صاعدة وهابطة)',
    'iFRYE9wZ': 'من الكود: اختراق تجمع قيعان متساوية (سوينج 5، تسامح 0.25 ATR)',
    'uhzCM1wK': 'من الكود: أول لمسة لمنطقة شراء (من ذيل قاع سوينج إلى جسمه) مع الإغلاق فوقها',
    'dvvmJjgI': 'من الكود: ذيل تحت قاع منطقة سيولة وإغلاق فوق أعلاها',
}
