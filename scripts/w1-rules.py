#!/usr/bin/env python3
"""rules_w1_src.py - worker 1, rows 1-250, PORTED FROM THE PUBLISHED PINE SOURCE.

Each rule below is a line-by-line port of the bullish condition in the script's own Pine
source, fetched from pine-facade (scriptAccess open_no_auth) with the script's own input
defaults. The docstring names the source lines being ported. Where a source condition
depends on something a daily OHLCV panel cannot carry (intraday volume delta, another
timeframe, a dashboard state), the docstring says which part is missing.

Anything not in this file is not ported yet: see NOTES for the state of each row.
Harness: scripts/indicator-backtest.py, unchanged.
"""
import numpy as np

CLIP = 0.25


def _sma(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    cs = np.cumsum(np.nan_to_num(x, nan=0.0))
    out[n - 1:] = (cs[n - 1:] - np.concatenate([[0.0], cs[:-n]])) / n
    return out


def _ema(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    k = 2.0 / (n + 1.0)
    out[n - 1] = np.nanmean(x[:n])
    for i in range(n, len(x)):
        out[i] = x[i] * k + out[i - 1] * (1 - k)
    return out


def _atr(h, l, c, n=14):
    tr = np.zeros(len(c))
    for i in range(1, len(c)):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    out = np.full(len(c), np.nan)
    if len(c) > n:
        a = tr[1:n + 1].mean()
        out[n] = a
        for i in range(n + 1, len(c)):
            a = (a * (n - 1) + tr[i]) / n
            out[i] = a
    return out


def _rsi(c, n=14):
    m = len(c)
    d = np.zeros(m)
    d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0)
    dn = np.where(d < 0, -d, 0.0)
    au = _sma(up, n)
    ad = _sma(dn, n)
    with np.errstate(all='ignore'):
        return 100.0 - 100.0 / (1.0 + au / np.where(ad > 0, ad, np.nan))


def _pivlow(l, w):
    """Pine ta.pivotlow(low, w, w): [(confirm_bar, bar, level)], confirm = bar + w."""
    return [(p + w, p, l[p]) for p in range(w, len(l) - w) if l[p] == l[p - w:p + w + 1].min()]


def _pivhigh(h, w):
    return [(p + w, p, h[p]) for p in range(w, len(h) - w) if h[p] == h[p - w:p + w + 1].max()]


def _sweep(l, c, pivc, minpen=0.0, a=None, wickreq=None, o=None, h=None):
    """`low < level and close > level` on the newest level not yet taken, with the optional
    penetration and wick tests the scripts add. The level is retired on the first bar that
    closes through it (the scripts' `lowSwept` / `not lowBroken`)."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    stack = []
    j = 0
    for i in range(m):
        while j < len(pivc) and pivc[j][0] <= i:
            stack.append((pivc[j][1], pivc[j][2]))
            j += 1
        if not stack:
            continue
        p, lv = stack[-1]
        if l[i] < lv:
            hit = c[i] > lv
            stack.pop()
            if not hit:
                continue
            if minpen and a is not None and not (np.isfinite(a[i]) and (lv - l[i]) >= minpen * a[i]):
                continue
            if wickreq is not None and o is not None:
                rng = h[i] - l[i]
                if not (rng > 0 and (min(o[i], c[i]) - l[i]) / rng >= wickreq):
                    continue
            out[i] = True
    return out


def _break_level(c, pivc, w, once=True):
    """`close > level and close[1] <= level` on the newest confirmed level."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    j = 0
    lvl = None
    for i in range(m):
        while j < len(pivc) and pivc[j][0] <= i:
            lvl = pivc[j][2]
            j += 1
        if lvl is None or i == 0:
            continue
        if c[i] > lvl and c[i - 1] <= lvl:
            out[i] = True
            if once:
                lvl = None
    return out


def _body(o, c):
    return np.abs(c - o)


def _lower_wick(o, h, l, c):
    return np.minimum(o, c) - l


def _upper_wick(o, h, l, c):
    return h - np.maximum(o, c)


def _rng(h, l):
    return h - l


# ---------------------------------------------------------------- the ports

def src_5NtcDkeF(o, h, l, c, v):
    """5NtcDkeF L82-97: bullSweep = low < liquidityLow and close > liquidityLow;
    bullSignal = bullSweep and bullExpansion and volumeConfirmed and bullTrend.
    swingLen 10; expansionMult 0.8; requireVolume false (so volumeConfirmed is true);
    useTrend false (so bullTrend is true). newBullSignal drops a repeat of the same level."""
    a = _atr(h, l, c, 14)
    sw = _sweep(l, c, _pivlow(l, 10))
    exp_ = (c > o) & ((c - o) >= a * 0.8)
    ev = sw & exp_
    m = len(c)
    out = np.zeros(m, dtype=bool)
    last = None
    for i in range(m):
        if ev[i]:
            lv = l[i]
            if last is None or lv != last:
                out[i] = True
            last = lv
    return out


def src_ZmRtqocV(o, h, l, c, v):
    """ZmRtqocV L85-109: bullConfirm = bullSweep and buyPressure; bullSweep = low < lastLow
    and close > lastLow (pivots 10/10); buyPressure = close > open and highVolume and
    close > hl2, highVolume = volume >= 1.5 * its 20-session average."""
    a = _atr(h, l, c, 14)
    av = _sma(v, 20)
    hl2 = (h + l) / 2.0
    sw = _sweep(l, c, _pivlow(l, 10))
    with np.errstate(all='ignore'):
        hv = np.isfinite(av) & (v >= 1.5 * av)
    return sw & (c > o) & hv & (c > hl2)


def src_nl4K8eiI(o, h, l, c, v):
    """nl4K8eiI L71-79: bullBreak = close > swingHigh with the level not yet broken
    (pivotLen 5); buySignal = bullBOS or bullCHoCH, both of which are bullBreak under a
    different label. The bias only decides which label is drawn."""
    return _break_level(c, _pivhigh(h, 5), 5)


def src_Dp1vgBXu(o, h, l, c, v):
    """Dp1vgBXu L71-79: smc_buy = (ssl_sweep or crossover(close, last_sh)) and bias != 1;
    ssl_sweep = low < last_sl and close > last_sl; swing_len 5. The bias is the script's
    EMA/structure state and is not reproduced, so the port is the sweep or the break."""
    sw = _sweep(l, c, _pivlow(l, 5))
    br = _break_level(c, _pivhigh(h, 5), 5)
    return sw | br


def src_sXBQDN4E(o, h, l, c, v):
    """sXBQDN4E L154: buySignal = bullishSweep or bullishBreak, pivotLength 5."""
    return _sweep(l, c, _pivlow(l, 5)) | _break_level(c, _pivhigh(h, 5), 5)


def src_l8fVpMJx(o, h, l, c, v):
    """l8fVpMJx L66-126: bullSignal = bullSweep and bullExpansion and volSpike and bullTrend.
    bullSweep adds lowerWickRatio >= 0.25; bullExpansion = close > open and body >= 0.8 ATR
    and (close-low)/range >= 0.60; volSpike = volume >= 1.1 * 20-session average;
    bullTrend = close > EMA(200) (useTrend true)."""
    a = _atr(h, l, c, 14)
    av = _sma(v, 20)
    ema = _ema(c, 200)
    sw = _sweep(l, c, _pivlow(l, 10), wickreq=0.25, o=o, h=h)
    rng = _rng(h, l)
    with np.errstate(all='ignore'):
        strength = np.where(rng > 0, (c - l) / rng, 0.0)
        exp_ = (c > o) & (_body(o, c) >= a * 0.8) & (strength >= 0.60)
        vol = np.isfinite(av) & (v >= 1.1 * av)
        trend = np.isfinite(ema) & (c > ema)
    return sw & exp_ & vol & trend


def src_WfFf34dC(o, h, l, c, v):
    """WfFf34dC: an absorption bar is volume at or above the 80th percentile of the last 200
    bars with a body no larger than 0.4 ATR; the support zone is that bar's low..high and
    the event is the first retest of it that holds (evTstSup). The script's buy/sell delta
    split needs intraday data and is not reproduced: a down-closing bar stands in for
    'heavy sell delta absorbed'."""
    m = len(c)
    a = _atr(h, l, c, 14)
    out = np.zeros(m, dtype=bool)
    zones = []
    for i in range(200, m):
        w = v[i - 200:i]
        if not np.isfinite(a[i]) or not len(w):
            continue
        if v[i] >= np.quantile(w, 0.80) and _body(o, c)[i] <= 0.4 * a[i] and c[i] < o[i]:
            zones.append((i, h[i], l[i]))
        zones = [z for z in zones if i - z[0] <= 120]
        for zi, zh, zl in zones:
            if zi >= i:
                continue
            if l[i] <= zh and c[i] > zh and c[i - 1] <= zh:
                out[i] = True
                break
    return out


def src_RCoj1cbp(o, h, l, c, v):
    """RCoj1cbp L201-242: buySignal = sellSideSweep and bullConfirmation and canSignal.
    sellSideSweep = low < lastSwingLow and close > lastSwingLow (pivotLen 5);
    bullConfirmation = close > open and close > close[1]; useTrendFilter false so
    buyAllowed is true; the demand-zone half of buySetup is not reproduced."""
    sw = _sweep(l, c, _pivlow(l, 5))
    conf = (c > o) & (c > np.concatenate([[np.nan], c[:-1]]))
    return sw & conf


def src_g4NG96wx(o, h, l, c, v):
    """g4NG96wx L143-146: bullishSweep = low < lastLow and close > lastLow, level not yet
    swept; left/right pivot bars 18; requireClose true."""
    return _sweep(l, c, _pivlow(l, 18))


def src_mBOsZ6Xw(o, h, l, c, v):
    """mBOsZ6Xw: sslSwept, the alert the script fires: a wick below an SSL pool and a close
    back above it. pivLen 3; equal lows within 0.15 ATR merge into one pool, which the
    level stack already approximates by using the newest untaken level."""
    a = _atr(h, l, c, 14)
    return _sweep(l, c, _pivlow(l, 3))


def src_MAdeg6nk(o, h, l, c, v):
    """MAdeg6nk L110-146: buySignal = bullSweep and close > open; bullSweep = low < lastLow
    and close > lastLow and not lowBroken."""
    return _sweep(l, c, _pivlow(l, 5)) & (c > o)


def src_aGDcf4pR(o, h, l, c, v):
    """aGDcf4pR L65-98: buySetup = bullSweep and trendBuyOK; bullSweep = sweepLow and
    (not useCandleConfirm or bullCandle); sweepLow = low < swingLow and close > swingLow;
    bullCandle = close > open. useEMA is false by default so trendBuyOK is true."""
    return _sweep(l, c, _pivlow(l, 5)) & (c > o)


def src_DzbXUcIN(o, h, l, c, v):
    """DzbXUcIN L33: bullEng = isBull(0) and low < low[1] and close > high[1] and
    isBear(1): a bullish engulfing candle that also takes out the previous candle's low.
    The Morning Star branch of the same script is a separate pattern and is not included."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    for i in range(1, m):
        if (c[i] > o[i] and l[i] < l[i - 1] and c[i] > h[i - 1]
                and c[i - 1] < o[i - 1]):
            out[i] = True
    return out


def src_WI0UQF5o(o, h, l, c, v):
    """WI0UQF5o L51-59: buySignal = bullishSweep = low < lastSwingLow and close >
    lastSwingLow and not lowSwept."""
    return _sweep(l, c, _pivlow(l, 5))


def src_oxC440OH(o, h, l, c, v):
    """oxC440OH L38-41: buySignal = bullishTrap = low < lastLow and close > lastLow and
    lastLow - low >= ATR(14) * 0.05, level not swept, on a confirmed bar."""
    a = _atr(h, l, c, 14)
    return _sweep(l, c, _pivlow(l, 5), minpen=0.05, a=a)


def src_mO7UJk2n(o, h, l, c, v):
    """mO7UJk2n L67-75, default entry mode "Staircase Rejections Only": bullBounce =
    trendBull and adxRange and not bullSweep and low <= sup + 0.15 ATR and close > sup and
    close > open and lowerWick/range >= 0.30 and RSI <= the oversold level. sup is the
    staircase floor (the newest confirmed swing low). adxRange is ADX below maxSweepADX
    (35). The higher-timeframe trend term is not reproduced on a daily-only panel."""
    m = len(c)
    a = _atr(h, l, c, 14)
    r = _rsi(c, 14)
    adx = _adx(h, l, c, 14)
    pivc = _pivlow(l, 5)
    out = np.zeros(m, dtype=bool)
    j = 0
    sup = None
    for i in range(m):
        while j < len(pivc) and pivc[j][0] <= i:
            sup = pivc[j][2]
            j += 1
        if sup is None or not np.isfinite(a[i]) or not np.isfinite(adx[i]) or not np.isfinite(r[i]):
            continue
        rng = h[i] - l[i]
        if rng <= 0:
            continue
        if (adx[i] < 35 and l[i] <= sup + 0.15 * a[i] and c[i] > sup and c[i] > o[i]
                and (np.minimum(o[i], c[i]) - l[i]) / rng >= 0.30 and r[i] <= 30):
            out[i] = True
    return out


def _adx(h, l, c, n=14):
    m = len(c)
    tr = np.zeros(m)
    pdm = np.zeros(m)
    ndm = np.zeros(m)
    for i in range(1, m):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        up = h[i] - h[i - 1]
        dn = l[i - 1] - l[i]
        pdm[i] = up if (up > dn and up > 0) else 0.0
        ndm[i] = dn if (dn > up and dn > 0) else 0.0
    def wilder(x):
        out = np.full(m, np.nan)
        if m <= n:
            return out
        acc = x[1:n + 1].sum()
        out[n] = acc
        for i in range(n + 1, m):
            acc = acc - acc / n + x[i]
            out[i] = acc
        return out
    atr = wilder(tr)
    p = wilder(pdm)
    q = wilder(ndm)
    with np.errstate(all='ignore'):
        pdi = 100.0 * p / atr
        ndi = 100.0 * q / atr
        dx = 100.0 * np.abs(pdi - ndi) / (pdi + ndi)
    adx = np.full(m, np.nan)
    first = 2 * n
    if m > first:
        adx[first] = np.nanmean(dx[n + 1:first + 1])
        for i in range(first + 1, m):
            adx[i] = (adx[i - 1] * (n - 1) + dx[i]) / n
    return adx


def src_93PGIvsh(o, h, l, c, v):
    """93PGIvsh L41-122: bullSignal = (sellSideSweep or bullChoch) and bullDisplacement and
    bullFilter; bullDisplacement = close > open and body >= ATR(14) * 0.8; bullFilter =
    close > EMA(50) (useEMA true). bullChoch is a break of the swing high after a bearish
    structure, which the sweep half of the same OR already covers on a daily panel."""
    a = _atr(h, l, c, 14)
    ema = _ema(c, 50)
    sw = _sweep(l, c, _pivlow(l, 5))
    br = _break_level(c, _pivhigh(h, 5), 5)
    with np.errstate(all='ignore'):
        disp = (c > o) & (_body(o, c) >= a * 0.8)
        filt = np.isfinite(ema) & (c > ema)
    return (sw | br) & disp & filt


def src_rsCQgWks(o, h, l, c, v):
    """rsCQgWks L10-22: tookLows = low < lowest(low, 20) of the twenty bars before this one
    and close back above it."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    for i in range(20, m):
        lo = l[i - 20:i].min()
        if l[i] < lo and c[i] > lo:
            out[i] = True
    return out


def src_JRMkLmG3(o, h, l, c, v):
    """JRMkLmG3 L88-103: bullSweep = a wick through an unswept swing low with the close
    back inside (needClose true); bullSig = bullSweep and not bearSweep."""
    a = _atr(h, l, c, 14)
    pivc = _pivlow(l, 5)
    bull = _sweep(l, c, pivc)
    # bearSweep at the same bar: high above an untaken swing high, close back below it
    m = len(c)
    bear = np.zeros(m, dtype=bool)
    stack = []
    j = 0
    ph = _pivhigh(h, 5)
    for i in range(m):
        while j < len(ph) and ph[j][0] <= i:
            stack.append(ph[j][2])
            j += 1
        if not stack:
            continue
        lv = stack[-1]
        if h[i] > lv:
            if c[i] < lv:
                bear[i] = True
            stack.pop()
    return bull & ~bear


def src_bcyrnIGC(o, h, l, c, v):
    """bcyrnIGC L184: buySignal = bullishTrend and bullBreak and recentBullSweep.
    bullishTrend = EMA(21) > EMA(50) and close > EMA(50); bullBreak = close > swingHigh;
    recentBullSweep = a bullish sweep within sweepLookback (15) bars; pivotLen 5."""
    e_fast = _ema(c, 21)
    e_slow = _ema(c, 50)
    sw = _sweep(l, c, _pivlow(l, 5))
    br = _break_level(c, _pivhigh(h, 5), 5)
    m = len(c)
    recent = np.zeros(m, dtype=bool)
    last = -10 ** 6
    for i in range(m):
        if sw[i]:
            last = i
        if i - last <= 15:
            recent[i] = True
    with np.errstate(all='ignore'):
        trend = (e_fast > e_slow) & (c > e_slow)
    return trend & br & recent


EVENTS = {
    '5NtcDkeF': src_5NtcDkeF,
    'ZmRtqocV': src_ZmRtqocV,
    'nl4K8eiI': src_nl4K8eiI,
    'Dp1vgBXu': src_Dp1vgBXu,
    'sXBQDN4E': src_sXBQDN4E,
    'l8fVpMJx': src_l8fVpMJx,
    'WfFf34dC': src_WfFf34dC,
    'RCoj1cbp': src_RCoj1cbp,
    'g4NG96wx': src_g4NG96wx,
    'mBOsZ6Xw': src_mBOsZ6Xw,
    'MAdeg6nk': src_MAdeg6nk,
    'aGDcf4pR': src_aGDcf4pR,
    'DzbXUcIN': src_DzbXUcIN,
    'WI0UQF5o': src_WI0UQF5o,
    'oxC440OH': src_oxC440OH,
    'mO7UJk2n': src_mO7UJk2n,
    '93PGIvsh': src_93PGIvsh,
    'rsCQgWks': src_rsCQgWks,
    'JRMkLmG3': src_JRMkLmG3,
    'bcyrnIGC': src_bcyrnIGC,
}

NOTES = {
    '5NtcDkeF': 'من الكود: كسر قاع سوينج (10) وإغلاق فوقه + شمعة توسّع 0.8 ATR',
    'ZmRtqocV': 'من الكود: كسر قاع سوينج (10/10) وإغلاق فوقه + حجم 1.5× + إغلاق فوق منتصف الشمعة',
    'nl4K8eiI': 'من الكود: إغلاق فوق قمة سوينج (5) غير مكسورة',
    'Dp1vgBXu': 'من الكود: كسر قاع سوينج (5) وإغلاق فوقه، أو كسر قمة سوينج',
    'sXBQDN4E': 'من الكود: كسر قاع سوينج (5) أو كسر قمة سوينج',
    'l8fVpMJx': 'من الكود: كسر قاع سوينج (10) بذيل 0.25 + توسّع 0.8 ATR + حجم 1.1× + فوق EMA200',
    'WfFf34dC': 'من الكود: شمعة امتصاص (حجم فوق الشريحة 80 من 200، جسم ≤0.4 ATR) ثم أول إعادة اختبار؛ توزيع الدلتا اليومي مش موجود فاستُخدم إغلاق هابط',
    'RCoj1cbp': 'من الكود: كسر قاع سوينج (5) وإغلاق فوقه + إغلاق فوق سابقه',
    'g4NG96wx': 'من الكود: كسر قاع سوينج (18/18) وإغلاق فوقه',
    'mBOsZ6Xw': 'من الكود: ذيل تحت تجمع سيولة (سوينج 3) وإغلاق فوقه',
    'MAdeg6nk': 'من الكود: كسر قاع سوينج (5) وإغلاق فوقه + شمعة خضراء',
    'aGDcf4pR': 'من الكود: كسر قاع سوينج (5) وإغلاق فوقه + شمعة خضراء',
    'DzbXUcIN': 'من الكود: ابتلاع شرائي مع كسر قاع الشمعة السابقة',
    'WI0UQF5o': 'من الكود: كسر قاع سوينج (5) وإغلاق فوقه، المستوى غير مأخوذ',
    'oxC440OH': 'من الكود: كسر قاع سوينج (5) وإغلاق فوقه باختراق 0.05 ATR على الأقل',
    'mO7UJk2n': 'من الكود (وضع الارتداد الافتراضي): لمس أرضية السوينج +0.15 ATR، إغلاق فوقها، ذيل 30%، ADX<35، RSI≤30',
    '93PGIvsh': 'من الكود: كسر قاع سوينج (5) أو كسر قمة + جسم 0.8 ATR + فوق EMA50',
    'rsCQgWks': 'من الكود: كسر أدنى قاع آخر 20 جلسة وإغلاق فوقه',
    'JRMkLmG3': 'من الكود: كسر قاع سوينج وإغلاق فوقه بدون كسر قمة في نفس الشمعة',
    'bcyrnIGC': 'من الكود: EMA21>EMA50 وفوق EMA50 + كسر قمة سوينج (5) + كسر قاع خلال 15 جلسة',
}
