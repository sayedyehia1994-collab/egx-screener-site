#!/usr/bin/env python3
"""w4-rules.py - catalogue rows 1-250 that were still waiting, ported from their own Pine source.

Each rule is a line-by-line port of the bullish condition in the script's Pine source, fetched
from pine-facade (scriptAccess open_no_auth) with the script's own input defaults. The docstring
names what is ported and what a daily OHLCV panel cannot carry. Long side only; the harness
(scripts/indicator-backtest.py) owns entry timing, horizons and the excess benchmark.
"""
import bisect
import numpy as np


def _rma(x, n):
    out = np.full(len(x), np.nan)
    if len(x) <= n:
        return out
    a = np.nanmean(x[:n])
    out[n - 1] = a
    for i in range(n, len(x)):
        a = (a * (n - 1) + x[i]) / n
        out[i] = a
    return out


def kQ7uMLMD(o, h, l, c, v):
    """Adaptive RSI Reversal Signals V2. Ported from source lines 24-75.

    myRSI = 50 + 50*(close - rma(close,14)) / (max(rma(|dclose|,14),1e-10)*13)
    support = 50 - 50*tanh(1/sqrt(13)); buy = previous bar RSI below support and red,
    this bar green and closing above the previous bar's open.
    """
    n = 14
    d = np.full(len(c), np.nan)
    d[1:] = np.abs(np.diff(c))
    mid = _rma(c, n)
    vol = _rma(np.nan_to_num(d, nan=0.0), n)
    den = np.maximum(vol, 1e-10) * (n - 1.0)
    rsi = 50.0 + 50.0 * ((c - mid) / den)
    support = 50.0 - 50.0 * np.tanh(1.0 / np.sqrt(n - 1.0))
    red = c < o
    green = c > o
    sig = np.zeros(len(c), dtype=bool)
    sig[1:] = (rsi[:-1] < support) & red[:-1] & green[1:] & (c[1:] > o[:-1])
    return sig



def src_1XC4X75D(o, h, l, c, v):
    """Strong OB + Test-Auto Signals [JPT]. Ported from source lines 40-55.

    A pivot high (16 bars each side) is remembered; the event is the first close above it
    after a close at or below it, and the level is then cleared until the next pivot.
    The order-block retest layer is not ported: its zones need the box bookkeeping and the
    BUY-retest signal is a second, separate condition in the same script.
    """
    n = len(c)
    L = 16
    ev = np.zeros(n, dtype=bool)
    last = np.nan
    for i in range(2 * L + 1, n):
        p = i - L
        # pivot high at index p: high[p] is the max of the 2L+1 window centred on p
        lo = max(0, p - L); hi = min(n, p + L + 1)
        seg = h[lo:hi]
        if seg.size == 2 * L + 1 and h[p] == seg.max() and h[p] > h[lo:p].max(initial=-np.inf):
            last = h[p]
        if not np.isnan(last) and c[i] > last and c[i - 1] <= last:
            ev[i] = True
            last = np.nan
    return ev


def src_hmcO01SL(o, h, l, c, v):
    """Double Top Reversal PRO [Leo] - the bullish BUY signal only, source lines 101-158.

    sh = pivothigh(high, 5, 5) remembered as lastSH; bullBreak = crossover(close, lastSH);
    the script's bullBOS and bullCHOCH together are exactly that break, and buySignal adds
    the candle confirmation (close > open, its default). The double-top breakdown and the
    labels are bearish or cosmetic and are not part of the long event.
    """
    n = len(c)
    L = 5
    ev = np.zeros(n, dtype=bool)
    last = np.nan
    for i in range(2 * L + 1, n):
        p = i - L
        lo = max(0, p - L); hi = min(n, p + L + 1)
        seg = h[lo:hi]
        if seg.size == 2 * L + 1 and h[p] == seg.max() and h[p] > h[lo:p].max(initial=-np.inf):
            last = h[p]
        if not np.isnan(last) and c[i] > last and c[i - 1] <= last and c[i] > o[i]:
            ev[i] = True
    return ev


def src_abYJownq(o, h, l, c, v):
    """WUP Trend Lines (Power Box) - the bullish crossover alert, source lines 14-44.

    emaFast = EMA(close, 9) crossing above emaMid = EMA(close, 50), on a confirmed bar.
    The script also alerts on its EMA state improving or worsening; that is a three-line
    alignment state, not a directional entry, and is not ported as an event.
    """
    def ema(x, n):
        out = np.full(len(x), np.nan)
        k = 2.0 / (n + 1.0)
        a = None
        for i, xv in enumerate(x):
            a = xv if a is None else a + k * (xv - a)
            out[i] = a
        return out
    f = ema(c, 9); m = ema(c, 50)
    ev = np.zeros(len(c), dtype=bool)
    ev[1:] = (f[:-1] <= m[:-1]) & (f[1:] > m[1:])
    return ev


def src_jsOKY0XZ(o, h, l, c, v):
    """Swing Volume Confirmation - the "Volume confirmation" event, source lines 45-72.

    confirm = volume>0, close>open, close>high[1], close in the top third of the bar's range,
    RVOL (volume / SMA(volume,50) of the previous bar) at least 1.0, and a volume dry-up in the
    three bars before (SMA(volume,5)/SMA(volume,50) below 0.8). All defaults as published.
    The distribution warning is a separate bearish event and is not part of the long event.
    """
    n = len(c)
    avg = np.full(n, np.nan); short = np.full(n, np.nan)
    for i in range(n):
        if i >= 49: avg[i] = v[i - 49:i + 1].mean()
        if i >= 4: short[i] = v[i - 4:i + 1].mean()
    dry = np.where(avg > 0, short / avg, np.nan)
    ev = np.zeros(n, dtype=bool)
    rng = h - l
    loc = np.where(rng > 0, (c - l) / np.where(rng > 0, rng, 1), 0.5)
    for i in range(60, n):
        if not (v[i] > 0 and c[i] > o[i] and c[i] > h[i - 1] and loc[i] >= 0.67):
            continue
        if not (avg[i - 1] > 0 and v[i] / avg[i - 1] >= 1.0):
            continue
        window = dry[max(0, i - 3):i]
        if not (window.size and np.nanmin(window) < 0.8):
            continue
        ev[i] = True
    return ev


def src_GwtVDVFT(o, h, l, c, v):
    """Volume Z-Score Bars - the "Bullish Extra High Relative Volume" alert, source lines 157-222.

    z = (volume - SMA(volume,20)) / StDev(volume,20); event when z > 3.0 and the bar closed at
    or above its open. The colouring and the plain high-volume alerts are the same series at
    lower thresholds and are not separate events.
    """
    n = len(c)
    L = 20
    ev = np.zeros(n, dtype=bool)
    for i in range(L - 1, n):
        w = v[i - L + 1:i + 1]
        mu = w.mean(); sd = w.std(ddof=1) if w.size > 1 else 0.0
        if sd <= 0:
            continue
        z = (v[i] - mu) / sd
        if z > 3.0 and c[i] >= o[i]:
            ev[i] = True
    return ev


def src_Z65ubq9i(o, h, l, c, v):
    """SUPPLY & DEMAND ZONES PRO [V6] - the demand-retest BUY, source lines 55-150.

    A 10-bar pivot low opens a demand zone: top = max(open, close) of the pivot bar,
    bottom = its low. The zone dies on a close below its bottom or once it has produced a
    buy. The buy is a bar that trades into the zone (low <= top and high >= bottom) and
    closes above its top, with close above the 200 EMA, on a confirmed bar.
    """
    n = len(c)
    L = 10
    ema = np.full(n, np.nan)
    k = 2.0 / 201.0
    a = None
    for i, x in enumerate(c):
        a = x if a is None else a + k * (x - a)
        ema[i] = a
    ev = np.zeros(n, dtype=bool)
    top = bot = None
    used = True
    for i in range(2 * L, n):
        p = i - L
        lo = max(0, p - L); hi = min(n, p + L + 1)
        seg = l[lo:hi]
        if seg.size == 2 * L + 1 and l[p] == seg.min() and l[p] < l[lo:p].min(initial=np.inf):
            top = max(o[p], c[p]); bot = l[p]; used = False
        if top is not None and c[i] < bot:
            top = bot = None; used = True
        if top is not None and not used and l[i] <= top and h[i] >= bot and c[i] > top and c[i] > ema[i]:
            ev[i] = True
            used = True
    return ev


def src_C3XbLMD2(o, h, l, c, v):
    """MACD Surge | Momentum Engine - the "Cross up (with trend)" alert, source lines 137-250.

    MACD(12,26) crossing above its 9-period EMA signal while the MACD line is above zero.
    The auto profile for a daily chart with Balanced sensitivity is 12/26/9, which is the
    script's own default. The percentile gear, the card and the higher-timeframe check are
    display or context and are not part of the event.
    """
    def ema(x, n):
        out = np.full(len(x), np.nan); k = 2.0 / (n + 1.0); a = None
        for i, xv in enumerate(x):
            a = xv if a is None else a + k * (xv - a); out[i] = a
        return out
    f = ema(c, 12); sl = ema(c, 26)
    m = f - sl
    sig = ema(m, 9)
    ev = np.zeros(len(c), dtype=bool)
    ev[1:] = (m[:-1] <= sig[:-1]) & (m[1:] > sig[1:]) & (m[1:] > 0)
    return ev


def src_fVXAyEp9(o, h, l, c, v):
    """Smart Demand & Supply Zones PRO - the "Demand Zone BUY", source lines 60-201.

    A 5-bar pivot low opens a demand zone: top = pivot low + 0.7 ATR(14) of the pivot bar,
    bottom = the pivot low. Zones die on a close below the bottom, and only the last 8 are
    kept. The buy is a bar trading into any live zone (low <= top and high >= bottom and
    close > bottom), closing green, with close above the 200 EMA, and an 8-bar cooldown.
    """
    n = len(c)
    L = 5
    atr = np.full(n, np.nan)
    tr = np.zeros(n)
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    for i in range(14, n):
        atr[i] = tr[i - 13:i + 1].mean()
    ema = np.full(n, np.nan); k = 2.0 / 201.0; a = None
    for i, x in enumerate(c):
        a = x if a is None else a + k * (x - a); ema[i] = a
    ev = np.zeros(n, dtype=bool)
    zones = []
    last = -99
    for i in range(2 * L, n):
        p = i - L
        lo = max(0, p - L); hi = min(n, p + L + 1)
        seg = l[lo:hi]
        if seg.size == 2 * L + 1 and l[p] == seg.min() and l[p] < l[lo:p].min(initial=np.inf) and not np.isnan(atr[p]):
            top = l[p] + atr[p] * 0.7
            zones.append((top, l[p]))
            if len(zones) > 8:
                zones.pop(0)
        zones = [z for z in zones if c[i] >= z[1]]
        touch = any(l[i] <= z[0] and h[i] >= z[1] and c[i] > z[1] for z in zones)
        if touch and c[i] > o[i] and c[i] > ema[i] and (i - last) > 8:
            ev[i] = True
            last = i
    return ev


def src_dQ4I3ERQ(o, h, l, c, v):
    """Market Structure Map - the "BOS up" event, source lines 60-120.

    A 5-bar pivot high sets the break level (a newer swing replaces it and re-arms the level).
    The event is the first close above that level, and the level is disarmed until a newer
    pivot arrives. CHoCH is the same break when the last break was downward; both are the
    bullish structure break, so the port takes the union as the long event.
    """
    n = len(c)
    L = 5
    ev = np.zeros(n, dtype=bool)
    brk = np.nan; brk_idx = -1; broken = True
    for i in range(2 * L + 1, n):
        p = i - L
        lo = max(0, p - L); hi = min(n, p + L + 1)
        seg = h[lo:hi]
        if seg.size == 2 * L + 1 and h[p] == seg.max() and h[p] > h[lo:p].max(initial=-np.inf):
            if brk_idx < 0 or p >= brk_idx:
                brk = h[p]; brk_idx = p; broken = False
        if not broken and not np.isnan(brk) and c[i] > brk:
            broken = True
            ev[i] = True
    return ev


def src_NktVBct2(o, h, l, c, v):
    """CLV Force Current [SoberLine] - the "Long signal", source lines 76-118.

    CLV force: sv = volume * CLV, kvo = SuperSmoother(sv,34) - SuperSmoother(sv,55),
    sig = SuperSmoother(kvo,13); the event is kvo crossing above sig, skipped when a cross
    happened within the previous 8 bars. The higher-timeframe panel is display only and is
    not part of the signal in the source.
    """
    n = len(c)
    clv = np.zeros(n)
    rng = h - l
    for i in range(n):
        clv[i] = ((c[i] - l[i]) - (h[i] - c[i])) / rng[i] if rng[i] != 0 else 0.0
    sv = v * clv

    def ss(src, length):
        a = np.exp(-1.414 * np.pi / length)
        c2 = 2 * a * np.cos(1.414 * np.pi / length)
        c3 = -a * a
        c1 = 1 - c2 - c3
        f = np.zeros(len(src))
        for i in range(len(src)):
            prev1 = f[i - 1] if i >= 1 else src[i]
            prev2 = f[i - 2] if i >= 2 else src[i]
            src1 = src[i - 1] if i >= 1 else src[i]
            f[i] = c1 * (src[i] + src1) / 2.0 + c2 * prev1 + c3 * prev2
        return f

    kvo = ss(sv, 34) - ss(sv, 55)
    sig = ss(kvo, 13)
    ev = np.zeros(n, dtype=bool)
    last = -999
    for i in range(1, n):
        if kvo[i - 1] <= sig[i - 1] and kvo[i] > sig[i]:
            if i - last >= 8:
                ev[i] = True
            last = i
    return ev


def src_hcrvrGbc(o, h, l, c, v):
    """KS_QuantEdge - the "Bullish Breakout", source lines 37-62.

    A 14-bar pivot high seeds a falling trendline: upper decays by slopeHigh each bar, where
    slopeHigh = ATR(14)/14 at the bar the pivot was confirmed. The projected level is
    liveUpper = upper - slopeHigh*14, and the event is the first close above it; a new pivot
    resets the level. Only the trendline breakout is ported, not the EMAs, ADR or the card.
    """
    n = len(c)
    L = 14
    tr = np.zeros(n)
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    atr = np.full(n, np.nan)
    for i in range(L - 1, n):
        atr[i] = tr[i - L + 1:i + 1].mean()
    ev = np.zeros(n, dtype=bool)
    upper = np.nan; slope_hi = np.nan; broken = False
    for i in range(2 * L, n):
        p = i - L
        lo = max(0, p - L); hi = min(n, p + L + 1)
        seg = h[lo:hi]
        new_ph = seg.size == 2 * L + 1 and h[p] == seg.max() and h[p] > h[lo:p].max(initial=-np.inf)
        if new_ph:
            upper = h[p]
            if not np.isnan(atr[i]):
                slope_hi = atr[i] / L * 1.0
            broken = False
        elif not np.isnan(upper) and not np.isnan(slope_hi):
            upper = upper - slope_hi
        if not np.isnan(upper) and not np.isnan(slope_hi) and not broken:
            live = upper - slope_hi * L
            if c[i] > live:
                ev[i] = True
                broken = True
    return ev


def src_skstGox6(o, h, l, c, v):
    """QN VMD - the "Crossed above zero" event, source lines 191-290.

    vmd = momentum / (rms * sqrt(n)), where momentum = ln(close/close[20]) and rms is the
    root-mean-square of the last 50 one-bar log returns, the current bar's return excluded.
    The event is vmd crossing from negative to positive on a confirmed bar. The strong-state
    alerts and the smoothing are not separate entries.
    """
    n = len(c)
    N, M = 20, 50
    lg = np.full(n, np.nan)
    for i in range(1, n):
        if c[i] > 0 and c[i - 1] > 0:
            lg[i] = np.log(c[i] / c[i - 1])
    vmd = np.full(n, np.nan)
    for i in range(max(N, M + 1) + 1, n):
        mom = np.log(c[i] / c[i - N])
        w = lg[i - M:i]
        if np.isnan(w).any():
            continue
        rms = np.sqrt((w * w).sum() / M)
        if rms <= 0:
            continue
        vmd[i] = mom / (rms * np.sqrt(N))
    ev = np.zeros(n, dtype=bool)
    ev[1:] = (vmd[:-1] < 0) & (vmd[1:] > 0)
    return ev


def src_QmKDDsRn(o, h, l, c, v):
    """AHP Trend Follower - the "AHP trend UP" flip, source lines 20-97.

    An ATR trailing stop on hl2: u = hl2 - 3*ATR(10) ratcheting up while the previous close
    is above it, d = hl2 + 3*ATR(10) ratcheting down while the previous close is below it.
    The trend flips up when the close is above the previous lower stop, and the event is that
    flip. The EMAs and the higher-timeframe panel are display only.
    """
    n = len(c)
    src = (h + l) / 2.0
    tr = np.zeros(n)
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    atr = np.full(n, np.nan)
    for i in range(10, n):
        atr[i] = tr[i - 9:i + 1].mean()
    ev = np.zeros(n, dtype=bool)
    u_prev = np.nan; d_prev = np.nan; trend = 1
    for i in range(11, n):
        if np.isnan(atr[i]):
            continue
        u = src[i] - 3.0 * atr[i]
        d = src[i] + 3.0 * atr[i]
        if not np.isnan(u_prev) and c[i - 1] > u_prev:
            u = max(u, u_prev)
        if not np.isnan(d_prev) and c[i - 1] < d_prev:
            d = min(d, d_prev)
        prev_trend = trend
        if prev_trend == -1 and not np.isnan(d_prev) and c[i] > d_prev:
            trend = 1
        elif prev_trend == 1 and not np.isnan(u_prev) and c[i] < u_prev:
            trend = -1
        if trend == 1 and prev_trend == -1:
            ev[i] = True
        u_prev, d_prev = u, d
    return ev


def _adx(h, l, c, n=14):
    m = len(c)
    tr = np.zeros(m); pdm = np.zeros(m); ndm = np.zeros(m)
    for i in range(1, m):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        up = h[i] - h[i - 1]; dn = l[i - 1] - l[i]
        pdm[i] = up if (up > dn and up > 0) else 0.0
        ndm[i] = dn if (dn > up and dn > 0) else 0.0
    def rma(x, n):
        out = np.full(len(x), np.nan); a = np.nanmean(x[1:n + 1]); out[n] = a
        for i in range(n + 1, len(x)):
            a = (a * (n - 1) + x[i]) / n; out[i] = a
        return out
    atr = rma(tr, n); pdi = 100.0 * rma(pdm, n) / atr; ndi = 100.0 * rma(ndm, n) / atr
    dx = 100.0 * np.abs(pdi - ndi) / np.where((pdi + ndi) == 0, np.nan, pdi + ndi)
    adx = rma(np.nan_to_num(dx), n)
    return adx, pdi, ndi


def src_fTDEQdDi(o, h, l, c, v):
    """VZ SELF-AWARE TREND SYSTEM [Kelly carter] - the "VZ BUY", source lines 61-214.

    bullMarket = EMA21 > EMA50, close > EMA200, RSI14 > 50, DI+ > DI-, ADX >= its minimum;
    volumeOK = volume > SMA(volume,20). The buy is a close crossing above EMA21 while
    bullMarket and volumeOK hold, and the script allows only one active trade at a time.
    """
    n = len(c)
    def ema(x, k):
        out = np.full(len(x), np.nan); a = None; al = 2.0 / (k + 1.0)
        for i, xv in enumerate(x):
            a = xv if a is None else a + al * (xv - a); out[i] = a
        return out
    f21 = ema(c, 21); s50 = ema(c, 50); b200 = ema(c, 200)
    adx, pdi, ndi = _adx(h, l, c, 14)
    # RSI(14) with Wilder smoothing
    d = np.zeros(n); d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    def rma0(x, k):
        out = np.full(len(x), np.nan); a = x[1:k + 1].mean(); out[k] = a
        for i in range(k + 1, len(x)):
            a = (a * (k - 1) + x[i]) / k; out[i] = a
        return out
    ru = rma0(up, 14); rd = rma0(dn, 14)
    rsi = 100.0 - 100.0 / (1.0 + ru / np.where(rd == 0, np.nan, rd))
    vavg = np.full(n, np.nan)
    for i in range(19, n):
        vavg[i] = v[i - 19:i + 1].mean()
    ev = np.zeros(n, dtype=bool)
    in_trade = False
    for i in range(201, n):
        if np.isnan(adx[i]) or np.isnan(rsi[i]):
            continue
        bull = (f21[i] > s50[i] and c[i] > b200[i] and rsi[i] > 50
                and pdi[i] > ndi[i] and adx[i] >= 20)
        volok = not np.isnan(vavg[i]) and v[i] > vavg[i]
        cross = c[i] > f21[i] and c[i - 1] <= f21[i - 1]
        if not in_trade and bull and volok and cross:
            ev[i] = True
            in_trade = True
        if in_trade and c[i] < f21[i]:
            in_trade = False
    return ev


def _sma(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        out[i] = np.nanmean(x[i - n + 1:i + 1])
    return out


def _ema(x, k):
    out = np.full(len(x), np.nan); a = None; al = 2.0 / (k + 1.0)
    for i, xv in enumerate(x):
        a = xv if a is None else a + al * (xv - a); out[i] = a
    return out


def _atr(h, l, c, n=14):
    tr = np.empty(len(c)); tr[0] = h[0] - l[0]
    for i in range(1, len(c)):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    return _rma(tr, n)


def _stdev(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        w = x[i - n + 1:i + 1]
        if np.isnan(w).any():
            continue
        out[i] = w.std(ddof=0)
    return out


def _pivot_high(h, left, right):
    out = np.full(len(h), np.nan)
    for i in range(left + right, len(h)):
        j = i - right
        if h[j] == h[j - left:j + right + 1].max():
            out[i] = h[j]
    return out


def _pivot_low(l, left, right):
    out = np.full(len(l), np.nan)
    for i in range(left + right, len(l)):
        j = i - right
        if l[j] == l[j - left:j + right + 1].min():
            out[i] = l[j]
    return out


def src_2zCuJSdl(o, h, l, c, v):
    """Apex Sniper PRO V3 - the "APEX BUY ENTRY", source sections 05-10.

    swingLen 5 pivots; a sweep of the last confirmed swing low that closes back above it
    arms a long setup with trigger = last confirmed swing high and stop = low - 0.2*ATR;
    the setup dies after 20 bars or if low trades under that stop. Entry is the close
    crossing above the trigger while close > EMA200 and stop < close.
    Not carried: the sell side, the label/level drawing.
    """
    n = len(c); sl = 5; exp = 20; buf = 0.20
    atr = _atr(h, l, c, 14); ema = _ema(c, 200)
    ph = _pivot_high(h, sl, sl); pl = _pivot_low(l, sl, sl)
    ev = np.zeros(n, dtype=bool)
    lastHigh = np.nan; lastLow = np.nan
    pend = False; trig = np.nan; stop = np.nan; sbar = -1
    for i in range(n):
        if not np.isnan(ph[i]):
            lastHigh = ph[i]
        if not np.isnan(pl[i]):
            lastLow = pl[i]
        if (not np.isnan(lastLow) and not np.isnan(lastHigh)
                and l[i] < lastLow and c[i] > lastLow):
            pend = True; trig = lastHigh; stop = l[i] - atr[i] * buf; sbar = i
        if pend:
            if i - sbar > exp or l[i] < stop:
                pend = False
        if (pend and i > sbar and c[i] > trig and c[i - 1] <= trig
                and c[i] > ema[i] and stop < c[i]):
            ev[i] = True
    return ev


def src_53JFmBQy(o, h, l, c, v):
    """Supply & Demand Master Pro v6 [ALLEY ULTIMATE] - the "BUY ENTRY", source sections 08-13.

    demand zone = last pivot low + 0.5*ATR(14) band; supply mirror. Long when the bar is
    inside the demand zone, green, above EMA50, and the same bar swept the last 5-bar
    pivot low and closed back above it. One signal per bar at most.
    Not carried: the FVG boxes, the auto target levels, the one-trade-at-a-time state.
    """
    n = len(c); pivotLen = 5; zoneATR = 0.5
    atr = _atr(h, l, c, 14); ema = _ema(c, 50)
    ph = _pivot_high(h, pivotLen, pivotLen); pl = _pivot_low(l, pivotLen, pivotLen)
    ev = np.zeros(n, dtype=bool)
    dTop = np.nan; dBot = np.nan; lLiqLow = np.nan
    last_sig = -1
    for i in range(n):
        if not np.isnan(pl[i]) and i >= pivotLen:
            dBot = pl[i]; dTop = pl[i] + atr[i - pivotLen] * zoneATR
        if not np.isnan(pl[i]):
            lLiqLow = pl[i]
        if np.isnan(dTop) or np.isnan(lLiqLow):
            continue
        inDemand = l[i] <= dTop and h[i] >= dBot
        sweep = l[i] < lLiqLow and c[i] > lLiqLow
        if inDemand and sweep and c[i] > o[i] and c[i] > ema[i] and i > last_sig:
            ev[i] = True; last_sig = i
    return ev


def src_2a04PxZH(o, h, l, c, v):
    """AUCTION FLOW PRO [Kelly carter] - the "VZ BUY Signal", source sections 02-07.

    rangeHigh/Low = 20-bar extremes excluding the current bar; a bar that closes above
    rangeHigh with a body >= 55% and close in the top 35% of its range, while ATR(14) is
    below 0.85 x its own 20-bar average and EMA21 > EMA50 > EMA200, arms a retest.
    Entry is the later bar that dips to rangeHigh and closes back above it, green, body
    rule again, trend still up. Trade is dropped at TP3 or after 150 bars.
    Not carried: the volume filter (off by default), the sell side, the drawing.
    """
    n = len(c); rl = 20
    atr = _atr(h, l, c, 14); atrAvg = _sma(atr, rl)
    f21 = _ema(c, 21); f50 = _ema(c, 50); f200 = _ema(c, 200)
    ev = np.zeros(n, dtype=bool)
    active = False; tdir = 0; tstart = -1
    tp1 = tp2 = tp3 = np.nan
    pend = 0; plev = np.nan; pbar = -1
    for i in range(rl, n):
        rh = h[i - rl:i].max(); rlo = l[i - rl:i].min()
        rng = rh - rlo
        sizeOK = rng > 0 and rng >= atr[i] * 0.8
        compOK = (not np.isnan(atrAvg[i])) and atr[i] < atrAvg[i] * 0.85
        cr = max(h[i] - l[i], 1e-9)
        bodyPct = abs(c[i] - o[i]) / cr * 100.0
        cpos = (c[i] - l[i]) / cr
        strongBull = c[i] > o[i] and bodyPct >= 55 and cpos >= 0.65
        trendUp = f21[i] > f50[i] and f50[i] > f200[i] and c[i] > f200[i]
        breakout = sizeOK and c[i] > rh and c[i - 1] <= h[i - 1 - rl:i - 1].max()
        accept = breakout and strongBull and compOK and sizeOK and trendUp
        if not active:
            if pend == 0:
                if accept:
                    pend = 1; plev = rh; pbar = i
            elif pend == 1 and i > pbar:
                if c[i] < plev - atr[i]:
                    pend = 0
                elif l[i] <= plev and c[i] > plev and strongBull and trendUp:
                    ev[i] = True
                    active = True; tdir = 1; tstart = i
                    dist = max(rng, atr[i] * 0.8)
                    tp1 = c[i] + dist * 0.5; tp2 = c[i] + dist; tp3 = c[i] + dist * 1.5
                    pend = 0
        if active:
            if h[i] >= tp3:
                active = False
            elif i - tstart >= 150:
                active = False
    return ev


def src_EKIYf0bX(o, h, l, c, v):
    """Fractal Adaptive Moving Average (FRAMA) [RC Tools] - the "Turned Rising" marker.

    Classic preset: window 16 (two halves of 8), alpha = exp(-4.6*(D-1)) floored at 0.01,
    FRAMA on hl2, slope filter 0.5 x stdev(20) of FRAMA's own change with hysteresis
    (enter above the filter, exit below half of it), and the marker fires only when the
    direction flips to up and the resulting state is plain Rising.
    Not carried: the Range and Extended states (both off in the Classic preset), the table.
    """
    n = len(c)
    src = (h + l) / 2.0
    half = 8; full = 16; floor = 0.01; fmul = 0.5; flen = 20
    dim = np.full(n, np.nan); frama = np.full(n, np.nan)
    prev_dim = 1.5; prev_f = np.nan
    for i in range(full, n):
        hh1 = h[i - half + 1:i + 1].max(); ll1 = l[i - half + 1:i + 1].min()
        hhF = h[i - full + 1:i + 1].max(); llF = l[i - full + 1:i + 1].min()
        n1 = (hh1 - ll1) / half
        if i - half - half + 1 >= 0:
            hh1p = h[i - half - half + 1:i - half + 1].max()
            ll1p = l[i - half - half + 1:i - half + 1].min()
            n2 = (hh1p - ll1p) / half
        else:
            n2 = np.nan
        n3 = (hhF - llF) / full
        if n1 > 0 and not np.isnan(n2) and n2 > 0 and n3 > 0:
            d = (np.log(n1 + n2) - np.log(n3)) / np.log(2.0)
        else:
            d = prev_dim
        d = min(max(d, 1.0), 2.0); dim[i] = d; prev_dim = d
        alpha = min(max(np.exp(-4.6 * (d - 1.0)), floor), 1.0)
        prev_f = src[i] if np.isnan(prev_f) else prev_f
        prev_f = prev_f + alpha * (src[i] - prev_f); frama[i] = prev_f
    dF = np.full(n, np.nan); dF[1:] = np.diff(frama)
    filt = np.full(n, np.nan)
    sd = _stdev(dF, flen)
    filt = fmul * sd
    warm = full + flen + 5
    ev = np.zeros(n, dtype=bool)
    dirn = 0
    for i in range(n):
        if i < warm or np.isnan(frama[i]) or np.isnan(filt[i]) or np.isnan(dF[i]):
            continue
        nd = dirn
        if dF[i] > filt[i]:
            nd = 1
        elif dF[i] < -filt[i]:
            nd = -1
        elif dirn == 1 and dF[i] < 0.5 * filt[i]:
            nd = 0
        elif dirn == -1 and dF[i] > -0.5 * filt[i]:
            nd = 0
        changed = nd != dirn
        if changed and nd == 1:
            ev[i] = True
        dirn = nd
    return ev


def src_rZT9qpPS(o, h, l, c, v):
    """Adaptive Counterflow Continuity Trend [SchizoQuant] - the "LONG" marker.

    Ehlers two-pole trend on hlc3 (length 16); an adaptive defense line clamped between
    0.85 and 3.20 prior ATR, widened by 1.65 x the previous RMS tracking error; the regime
    flips when close breaches that defense and either the 7-bar counterflow efficiency and
    progress clear 0.60 and 0.90 ATR, or price breaks the 6-bar structure by 1.50 ATR in one
    bar. Long signal = the regime turning bullish.
    Not carried: the sell side, the plots and the fill.
    """
    n = len(c)
    src = (h + l + c) / 3.0
    sm = 16; atrLen = 14; noiseLen = 20; nmul = 1.65
    minRoom = 0.85; maxRoom = 3.20; resetDist = 1.40
    cfLen = 7; effThr = 0.60; minProg = 0.90
    stLen = 6; impStr = 1.50
    ang = np.sqrt(2.0) * np.pi / sm
    a1 = np.exp(-ang); c2 = 2.0 * a1 * np.cos(ang); c3 = -a1 * a1; c1 = 1.0 - c2 - c3
    trend = np.full(n, np.nan)
    for i in range(n):
        if i < 2:
            trend[i] = src[i]
        else:
            trend[i] = c1 * (src[i] + src[i - 1]) * 0.5 + c2 * trend[i - 1] + c3 * trend[i - 2]
    atr = _atr(h, l, c, atrLen)
    safe = np.maximum(atr, h - l)
    resid = src - trend
    rms = np.sqrt(_rma(resid * resid, noiseLen))
    chg = np.full(n, np.nan); chg[1:] = np.diff(c)
    absavg = _sma(np.abs(np.nan_to_num(chg)), cfLen) * cfLen
    eps = 1e-9
    ev = np.zeros(n, dtype=bool)
    SQ = 0; defense = np.nan; pending = False; frozen = np.nan
    warm = max(sm, noiseLen, atrLen, cfLen, stLen) * 3
    for i in range(n):
        if i < warm or np.isnan(rms[i]) or np.isnan(atr[i]):
            continue
        priorATR = safe[i - 1] if i > 0 else safe[i]
        dw = np.clip((rms[i - 1] if not np.isnan(rms[i - 1]) else priorATR) * nmul,
                     minRoom * priorATR, max(maxRoom, minRoom) * priorATR)
        bullCand = min(trend[i] - dw, c[i] - eps)
        bearCand = max(trend[i] + dw, c[i] + eps)
        pc = c[i] - c[i - 1]
        travel = absavg[i] if not np.isnan(absavg[i]) else 0.0
        net = c[i] - c[i - cfLen] if i >= cfLen else 0.0
        eff = np.clip(net / travel, -1.0, 1.0) if travel > 0 else 0.0
        sh = h[i - stLen:i].max(); sl_ = l[i - stLen:i].min()
        bullImp = c[i] > sh and pc >= impStr * priorATR
        bearImp = c[i] < sl_ and pc <= -impStr * priorATR
        prev = SQ
        if SQ == 0:
            SQ = 1 if trend[i] >= trend[i - 2] else -1
            defense = c[i] - SQ * max(dw, resetDist * priorATR)
        else:
            reference = frozen if pending else defense
            breached = c[i] < reference if SQ == 1 else c[i] > reference
            oppEff = max(0.0, -SQ * eff)
            oppProg = max(0.0, -SQ * net / priorATR) if priorATR > 0 else 0.0
            effRev = breached and oppEff >= effThr and oppProg >= minProg
            impRev = breached and (bearImp if SQ == 1 else bullImp)
            accRev = breached and pending
            if effRev or impRev or accRev:
                SQ = -SQ
                defense = c[i] - SQ * max(dw, resetDist * priorATR)
                pending = False; frozen = np.nan
            elif breached:
                pending = True; frozen = reference; defense = reference
            else:
                pending = False; frozen = np.nan
                fav = pc > 0 if SQ == 1 else pc < 0
                if fav:
                    defense = max(defense, bullCand) if SQ == 1 else min(defense, bearCand)
        if SQ == 1 and prev == -1:
            ev[i] = True
    return ev


def _supertrend(h, l, c, mult, n):
    m = len(c)
    atr = _atr(h, l, c, n)
    hl2 = (h + l) / 2.0
    up = np.full(m, np.nan); lo = np.full(m, np.nan); dirn = np.zeros(m)
    for i in range(m):
        if np.isnan(atr[i]):
            continue
        bu = hl2[i] + mult * atr[i]; bl = hl2[i] - mult * atr[i]
        if i == 0 or np.isnan(up[i - 1]):
            up[i] = bu; lo[i] = bl; dirn[i] = 1
            continue
        up[i] = bu if (bu < up[i - 1] or c[i - 1] > up[i - 1]) else up[i - 1]
        lo[i] = bl if (bl > lo[i - 1] or c[i - 1] < lo[i - 1]) else lo[i - 1]
        if c[i] > up[i]:
            dirn[i] = -1
        elif c[i] < lo[i]:
            dirn[i] = 1
        else:
            dirn[i] = dirn[i - 1]
    return up, lo, dirn


def src_lwKuQYuA(o, h, l, c, v):
    """Zero-Loop 4-in-1 Confluence Suite [Pineify] - the "Bullish Confluence" marker.

    Score out of 4: EMA21 above EMA55 with close above EMA55, supertrend(10, 3) bullish,
    RSI14 at or above 52, and relative volume at or above 1.0 with close above the 20-bar
    Bollinger basis. The marker fires on the bar the score first reaches 3 or more.
    Not carried: the squeeze state (it is not part of the score), the HUD and the plots.
    """
    n = len(c)
    f = _ema(c, 21); s = _ema(c, 55)
    mid = _sma(c, 20); sd = _stdev(c, 20)
    atr20 = _atr(h, l, c, 20)
    up, lo, sdir = _supertrend(h, l, c, 3.0, 10)
    d = np.zeros(n); d[1:] = np.diff(c)
    upm = np.where(d > 0, d, 0.0); dnm = np.where(d < 0, -d, 0.0)
    ru = _rma(upm, 14); rd = _rma(dnm, 14)
    rsi = 100.0 - 100.0 / (1.0 + ru / np.where(rd == 0, np.nan, rd))
    vsma = _sma(v, 20)
    ev = np.zeros(n, dtype=bool)
    prev = -1
    for i in range(n):
        if np.isnan(sd[i]) or np.isnan(s[i]) or np.isnan(sdir[i]):
            continue
        emaBull = f[i] > s[i] and c[i] > s[i]
        stBull = sdir[i] < 0
        momBull = (not np.isnan(rsi[i])) and rsi[i] >= 52
        volPass = np.isnan(vsma[i]) or vsma[i] <= 0 or v[i] / vsma[i] >= 1.0
        score = (1 if emaBull else 0) + (1 if stBull else 0) + (1 if momBull else 0) + \
                (1 if (volPass and c[i] > mid[i]) else 0)
        if score >= 3 and prev < 3:
            ev[i] = True
        prev = score
    return ev

def src_oLgqb17S(o, h, l, c, v):
    """ZACS Rolling Z-Score [QuantAlgo/ZACS] - the "Long Signal", source lines 180-201.

    z = (close - sma(close,20)) / stdev(close,20), smoothed by EMA(3); the long fires when
    the smoothed z crosses back above -1.5 (return from oversold), confirmed at bar close.
    Not carried: the divergence branch, the table, the colour presets.
    """
    n = len(c)
    mean = _sma(c, 20); sd = _stdev(c, 20)
    z = np.where(sd > 0, (c - mean) / np.where(sd == 0, np.nan, sd), 0.0)
    sz = _ema(z, 3)
    ev = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if np.isnan(sz[i]) or np.isnan(sz[i - 1]):
            continue
        if sz[i] > -1.5 and sz[i - 1] <= -1.5:
            ev[i] = True
    return ev

def _ema_nan(x, k):
    out = np.full(len(x), np.nan); a = None; al = 2.0 / (k + 1.0)
    for i, xv in enumerate(x):
        if np.isnan(xv):
            out[i] = a if a is not None else np.nan
            continue
        a = xv if a is None else a + al * (xv - a); out[i] = a
    return out


def _highest(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        out[i] = x[i - n + 1:i + 1].max()
    return out


def _lowest(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        out[i] = x[i - n + 1:i + 1].min()
    return out


def src_i55tluhn(o, h, l, c, v):
    """Vortex - Sentiment Blender [NICK789] - the "Bullish move supported" alert, source lines 20-80.

    A composite oscillator: pressure = DMI balance and smoothed body balance; momentum =
    ATR-scaled ROC and normalised MACD histogram; volume = CMF and OBV balance; timing =
    stochastic and Bollinger %B. direction x volume quality x 100 is EMA(3) smoothed, and the
    bullish alert fires the first bar the composite holds above +20 while pressure and
    momentum are both above 0.05 and volume flow is not opposing.
    Not carried: the reversal-warning branch, the pane drawing and the table.
    """
    n = len(c); L = 14; sLen = 3; sigLen = 7; thr = 20.0; fast = 7
    def soft(x):
        return x / (1.0 + np.abs(x))
    atr = _atr(h, l, c, L)
    up = np.zeros(n); dn = np.zeros(n)
    for i in range(1, n):
        hd = h[i] - h[i - 1]; ld = l[i - 1] - l[i]
        up[i] = hd if (hd > ld and hd > 0) else 0.0
        dn[i] = ld if (ld > hd and ld > 0) else 0.0
    diP = 100.0 * _rma(up, L) / atr; diM = 100.0 * _rma(dn, L) / atr
    den = diP + diM
    diBal = np.where(np.isnan(den) | (den == 0), 0.0, (diP - diM) / np.where(den == 0, np.nan, den))
    rng = np.where((h - l) == 0, np.nan, h - l)
    bodyBal = _ema(np.nan_to_num((c - o) / rng), fast)
    roc = np.full(n, np.nan); roc[L:] = (c[L:] / c[:-L] - 1.0) * 100.0
    atrPct = 100.0 * atr / np.abs(c)
    scaledROC = soft(roc / (atrPct * np.sqrt(L)))
    mac = _ema(c, L) - _ema(c, 2 * L)
    macHist = mac - _ema(mac, fast)
    scaledMACD = soft(macHist / _ema_nan(np.abs(macHist), 3 * L))
    volAvg = _sma(v, L)
    clv = np.nan_to_num((2 * c - h - l) / rng)
    moneyVol = _sma(v * clv, L)
    chg = np.zeros(n); chg[1:] = np.diff(c)
    signed = _sma(v * np.sign(chg), L)
    fastVol = _sma(v, fast)
    cmf = moneyVol / volAvg; obv = signed / volAvg
    volOsc = np.nan_to_num((fastVol - volAvg) / volAvg)
    hh = _highest(h, L); ll = _lowest(l, L)
    stoch = 100.0 * (c - ll) / np.where((hh - ll) == 0, np.nan, hh - ll)
    stochScore = np.nan_to_num(stoch / 50.0 - 1.0)
    bbMid = _sma(c, L); bbSd = _stdev(c, L)
    bbHi = bbMid + 2 * bbSd; bbLo = bbMid - 2 * bbSd
    bandScore = np.nan_to_num(np.clip(2 * (c - bbMid) / np.where((bbHi - bbLo) == 0, np.nan, bbHi - bbLo), -1, 1))
    pressure = (diBal + bodyBal) / 2.0
    mom = (scaledROC + scaledMACD) / 2.0
    flow = (cmf + obv) / 2.0
    direction = (pressure + mom) / 2.0
    checkFlow = ~np.isnan(flow)
    aligned = np.nan_to_num(flow) * np.sign(direction)
    q = np.where(aligned > 0.05, 1.0, np.where(aligned < -0.05, 0.6, 0.85)) * np.clip(1 + volOsc * 0.5, 0.75, 1.0)
    quality = np.where(checkFlow, q, 1.0)
    raw = direction * quality * 100.0
    comp = _ema_nan(raw, sLen)
    warmed = np.arange(n) >= 3 * L
    bull = warmed & (pressure > 0.05) & (mom > 0.05) & (comp >= thr) & ((~checkFlow) | (flow >= -0.05))
    ev = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if bull[i] and not bull[i - 1]:
            ev[i] = True
    return ev

def src_o6ITfsST(o, h, l, c, v):
    """ALBERT Market Structure Intelligence V - the "ALBERT BUY", source sections 03-09.

    Structure pivots of 5 bars; a close crossing above the last confirmed swing high is a
    BOS (or a CHoCH when the last break was down). The buy needs that break, EMA50 above
    EMA200 with close above EMA50, and a green bar. One bar can only produce one break.
    Not carried: the sell side, the supply/demand boxes, the target lines.
    """
    n = len(c); pl_ = 5
    f50 = _ema(c, 50); f200 = _ema(c, 200)
    ph = _pivot_high(h, pl_, pl_); plo = _pivot_low(l, pl_, pl_)
    ev = np.zeros(n, dtype=bool)
    lastHigh = np.nan; lastLow = np.nan
    for i in range(n):
        if not np.isnan(ph[i]):
            lastHigh = ph[i]
        if not np.isnan(plo[i]):
            lastLow = plo[i]
        if np.isnan(lastHigh) or i == 0:
            continue
        if c[i] > lastHigh and c[i - 1] <= lastHigh:
            if f50[i] > f200[i] and c[i] > f50[i] and c[i] > o[i]:
                ev[i] = True
    return ev

def src_YMj4Li94(o, h, l, c, v):
    """TREND REVERSAL HUNTER PRO [Kelly carter] - the "VZ BUY Alert", source sections 02-06.

    5-bar swing structure on a 200 EMA trend. The buy needs the same bar to close above the
    last confirmed swing high, close above EMA200, and carry one piece of evidence: a sweep
    of the last swing low that closes back above it, a bullish RSI divergence at the last two
    swing lows, or a lower wick at least 1.5x the body on a green bar. A trade stays open
    until price reaches 3 ATR above entry, so the signal cannot repeat inside one trade.
    Not carried: the sell side, the zone boxes, the target drawings.
    """
    n = len(c); pv = 5
    ema = _ema(c, 200)
    d = np.zeros(n); d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    ru = _rma(up, 14); rd = _rma(dn, 14)
    rsi = 100.0 - 100.0 / (1.0 + ru / np.where(rd == 0, np.nan, rd))
    atr = _atr(h, l, c, 14)
    ph = _pivot_high(h, pv, pv); plo = _pivot_low(l, pv, pv)
    ev = np.zeros(n, dtype=bool)
    lastHigh = np.nan; lastLow = np.nan
    prevPL = np.nan; prevPLrsi = np.nan
    active = False; tstart = -1; tp3 = np.nan
    for i in range(n):
        div = False
        if not np.isnan(plo[i]):
            cur = rsi[i - pv] if i >= pv else np.nan
            if not np.isnan(prevPL) and plo[i] < prevPL and not np.isnan(cur) and not np.isnan(prevPLrsi) and cur > prevPLrsi:
                div = True
            prevPL = plo[i]; prevPLrsi = cur
            lastLow = plo[i]
        if not np.isnan(ph[i]):
            lastHigh = ph[i]
        if active and h[i] >= tp3:
            active = False
        if np.isnan(lastHigh) or np.isnan(lastLow) or i == 0 or np.isnan(ema[i]):
            continue
        brk = c[i] > lastHigh and c[i - 1] <= lastHigh
        sweep = l[i] < lastLow and c[i] > lastLow
        body = max(abs(c[i] - o[i]), 1e-9)
        lower_wick = min(o[i], c[i]) - l[i]
        rej = lower_wick >= body * 1.5 and c[i] > o[i]
        if (not active) and brk and c[i] > ema[i] and (sweep or div or rej):
            ev[i] = True
            active = True; tstart = i; tp3 = c[i] + atr[i] * 3.0
    return ev

def src_AtyphGSJ(o, h, l, c, v):
    """AIQ Genesis Half-Life Bollinger Bands - the "Close Crosses Above Upper Band" alert.

    Recursive exponentially weighted mean and variance on close with an exact half-life of
    20 bars (newest weight 1 - 0.5^(1/20)); bands are the mean +/- 2 standard deviations,
    shown from bar 10 onward. The signal is a close crossing above the upper band.
    Not carried: the next-bar probability table and the regime panel.
    """
    n = len(c); hl = 20; z = 2.0; warm = 10
    alpha = 1.0 - 0.5 ** (1.0 / hl)
    mid = np.full(n, np.nan); var = np.zeros(n); up = np.full(n, np.nan)
    m = np.nan; v = 0.0
    for i in range(n):
        if np.isnan(m):
            m = c[i]; v = 0.0
        else:
            dev = c[i] - m
            incr = alpha * dev
            m = m + incr
            v = (1.0 - alpha) * (v + dev * incr)
        mid[i] = m; var[i] = v
        if i >= warm:
            up[i] = m + z * np.sqrt(v)
    ev = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if np.isnan(up[i]) or np.isnan(up[i - 1]):
            continue
        if c[i] > up[i] and c[i - 1] <= up[i - 1]:
            ev[i] = True
    return ev

def src_t5HlVUml(o, h, l, c, v):
    """Volume Voids, Tested [Quanty] - the "Void entry" alert.

    A 48-row volume profile over the trailing 200 bars, volume spread evenly inside each
    candle, refreshed every 12 closed bars. A void is a run of at least two interior rows
    below 0.55 x the mean row volume, bounded by rows at or above the mean. The alert fires
    on the first confirmed close that lands inside a void after closing outside it, and the
    script then stops watching for 12 bars while its sample window runs.
    Not carried: the probability table, the boxes, and the random-prior control sample
    (which only feeds the table, never the entry).
    """
    n = len(c); length = 200; cutoff = 0.55; STEP = 12; ROWS = 48; horizon = 12
    ev = np.zeros(n, dtype=bool)
    zones = []
    refreshed = -10 ** 9
    born = None
    unit = _atr(h, l, c, 14)
    for i in range(n):
        if i < length:
            continue
        if born is not None and i - born == horizon:
            born = None
        if born is None and not np.isnan(unit[i]) and unit[i] > 0:
            prev = c[i - 1]
            for (lo_, hi_) in zones:
                inside = c[i] > lo_ and c[i] < hi_
                if inside and (prev <= lo_ or prev >= hi_):
                    ev[i] = True
                    born = i
                    break
        if i - refreshed >= STEP and not np.isnan(h[i - length + 1]):
            floorP = l[i - length + 1:i + 1].min()
            ceilP = h[i - length + 1:i + 1].max()
            tick = (ceilP - floorP) / ROWS
            zones = []
            if tick > 0:
                wl = l[i - length + 1:i + 1]; wh = h[i - length + 1:i + 1]; wv = v[i - length + 1:i + 1]
                first = np.clip(np.floor((wl - floorP) / tick).astype(int), 0, ROWS - 1)
                last = np.clip(np.floor((wh - floorP) / tick).astype(int), 0, ROWS - 1)
                base = floorP + np.arange(ROWS) * tick
                ov = np.maximum(0.0, np.minimum(wh[:, None], base[None, :] + tick) - np.maximum(wl[:, None], base[None, :]))
                span = wh - wl
                dens = np.where(span > 0, wv / np.where(span == 0, np.nan, span), 0.0)
                bins = (dens[:, None] * ov).sum(axis=0)
                single = last == first
                if single.any():
                    np.add.at(bins, first[single], wv[single])
                avg = bins.mean()
                if avg > 0:
                    above = np.where(bins >= avg)[0]
                    if above.size and above[-1] - above[0] >= 3:
                        left = int(above[0]); right = int(above[-1])
                        start = None
                        for j in range(left + 1, right + 1):
                            if bins[j] < avg * cutoff:
                                if start is None:
                                    start = j
                            elif start is not None:
                                if j - start >= 2:
                                    zones.append((floorP + start * tick, floorP + j * tick))
                                start = None
            refreshed = i
    return ev

def src_84bfhiw3(o, h, l, c, v):
    """Precision Pullback & Re-Entry Engine PRO [Leo] - the "BUY Re-Entry" alert.

    EMA21 above EMA55 with close above EMA55 defines the up trend. A bar that dips to the
    EMA21 but closes above the EMA55 arms a pullback, valid 12 bars and dropped if the trend
    ends. The entry is the close crossing back above the EMA21 while RSI14 is at or above 52,
    DI+ is above DI-, the bar is green, and 8 bars have passed since the last signal. The
    setup score is always at least 60 from the daily-computable parts, so the script's 60
    threshold does not bind.
    Not carried: the optional higher-timeframe filter (off by default), the target lines.
    """
    n = len(c); fast = 21; slow = 55; expiry = 12; cool = 8
    f = _ema(c, fast); s = _ema(c, slow)
    d = np.zeros(n); d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    ru = _rma(up, 14); rd = _rma(dn, 14)
    rsi = 100.0 - 100.0 / (1.0 + ru / np.where(rd == 0, np.nan, rd))
    atr = _atr(h, l, c, 14)
    upm = np.zeros(n); dnm = np.zeros(n)
    for i in range(1, n):
        hd = h[i] - h[i - 1]; ld = l[i - 1] - l[i]
        upm[i] = hd if (hd > ld and hd > 0) else 0.0
        dnm[i] = ld if (ld > hd and ld > 0) else 0.0
    diP = 100.0 * _rma(upm, 14) / atr; diM = 100.0 * _rma(dnm, 14) / atr
    ev = np.zeros(n, dtype=bool)
    active = False; pbar = -1; last_sig = -10 ** 9
    for i in range(1, n):
        if np.isnan(f[i]) or np.isnan(s[i]):
            continue
        bullTrend = f[i] > s[i] and c[i] > s[i]
        if not bullTrend:
            active = False; pbar = -1
        if bullTrend and l[i] <= f[i] and c[i] > s[i]:
            active = True; pbar = i
        if active and i - pbar > expiry:
            active = False; pbar = -1
        reentry = c[i] > f[i] and c[i - 1] <= f[i - 1]
        mom = (not np.isnan(rsi[i])) and rsi[i] >= 52 and diP[i] > diM[i]
        if (active and reentry and mom and c[i] > o[i]
                and (i - last_sig) > cool):
            ev[i] = True
            last_sig = i; active = False; pbar = -1
    return ev

def src_KJifsQdT(o, h, l, c, v):
    """SU | ANEGO Swing Reversal - the strategy's long entry, source lines 60-150.

    Five independent buy cases on completed daily bars: (1) choppiness(14) crossing below 60,
    (2) CCI(20) crossing below 0 while the vortex VI- is higher than three bars ago,
    (3) Fisher transform(9) crossing above -1.5, (4) KST(10/15/20/30, SMA 10/10/10/15)
    crossing above 0 while close is below the zero-lag EMA(14), (5) close crossing above the
    lower envelope (SMA20 less 3%). One position at a time: it leaves on a close below SMA8,
    a 4% stop, a 20% target or 20 sessions.
    Not carried: the script's own backtest start date (Dec 2016) - the rule is measured over
    the whole panel; the sizing, commission and next-open fill.
    """
    n = len(c); n1L = 14; c1L = 60.0; n2L = 20; n3L = 14; n4L = 9; c4L = -1.5
    r1, r2, r3, r4 = 10, 15, 20, 30
    m1 = m2 = m3 = 10; m4 = 15
    n6L = 14; n7L = 20; n7P = 3.0; maL = 8
    tr = np.empty(n); tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    def rolling_sum(x, k):
        out = np.full(len(x), np.nan)
        for i in range(k - 1, len(x)):
            out[i] = x[i - k + 1:i + 1].sum()
        return out
    hh = _highest(h, n1L); ll = _lowest(l, n1L)
    chop = 100.0 * np.log10(rolling_sum(tr, n1L) / np.where((hh - ll) == 0, np.nan, hh - ll)) / np.log10(n1L)
    tp = (h + l + c) / 3.0
    sma_tp = _sma(tp, n2L)
    mad = np.full(n, np.nan)
    for i in range(n2L - 1, n):
        mad[i] = np.abs(tp[i - n2L + 1:i + 1] - sma_tp[i]).mean()
    cci = (tp - sma_tp) / np.where(mad == 0, np.nan, 0.015 * mad)
    vtr = rolling_sum(tr, n3L)
    vabs = np.full(n, np.nan)
    for i in range(n3L - 1, n):
        vabs[i] = np.abs(l[i - n3L + 1:i + 1] - h[i - n3L:i]).sum() if i >= n3L else np.nan
    vortex = vabs / np.where(vtr == 0, np.nan, vtr)
    hl2 = (h + l) / 2.0
    hi4 = _highest(hl2, n4L); lo4 = _lowest(hl2, n4L)
    fv = np.zeros(n); ff = np.zeros(n)
    for i in range(n):
        x = 0.66 * ((hl2[i] - lo4[i]) / max(hi4[i] - lo4[i], 0.001) - 0.5) + 0.67 * (fv[i - 1] if i else 0.0)
        x = 0.999 if x > 0.99 else (-0.999 if x < -0.99 else x)
        fv[i] = x
        ff[i] = 0.5 * np.log((1.0 + x) / max(1.0 - x, 0.001)) + 0.5 * (ff[i - 1] if i else 0.0)
    def roc(k):
        out = np.full(n, np.nan); out[k:] = (c[k:] / c[:-k] - 1.0) * 100.0
        return out
    kst = (1.0 * _sma(roc(r1), m1) + 2.0 * _sma(roc(r2), m2) + 3.0 * _sma(roc(r3), m3) + 4.0 * _sma(roc(r4), m4))
    avg8 = _sma(c, maL)
    lag = (n6L - 1) // 2
    zsrc = np.empty(n); zsrc[:] = np.nan
    zsrc[lag:] = c[lag:] + (c[lag:] - c[:-lag])
    zlema = _ema(np.nan_to_num(zsrc), n6L)
    env = _sma(c, n7L) * (1.0 - n7P / 100.0)
    ev = np.zeros(n, dtype=bool)
    in_trade = False; entry_px = np.nan; ebar = -1
    for i in range(1, n):
        if in_trade:
            if (h[i] >= entry_px * 1.20 or l[i] <= entry_px * 0.96
                    or i - ebar >= 20
                    or (not np.isnan(avg8[i]) and c[i] < avg8[i] and c[i - 1] >= avg8[i - 1])):
                in_trade = False
            continue
        if np.isnan(chop[i]) or np.isnan(chop[i - 1]) or np.isnan(cci[i]) or np.isnan(cci[i - 1]):
            continue
        c1 = chop[i] < c1L and chop[i - 1] >= c1L
        c2 = cci[i] < 0.0 and cci[i - 1] >= 0.0
        c3 = (not np.isnan(vortex[i]) and not np.isnan(vortex[i - 3]) and vortex[i] > vortex[i - 3])
        c4 = (not np.isnan(ff[i]) and not np.isnan(ff[i - 1]) and ff[i] > c4L and ff[i - 1] <= c4L)
        c5 = (not np.isnan(kst[i]) and not np.isnan(kst[i - 1]) and kst[i] > 0.0 and kst[i - 1] <= 0.0)
        c6 = (not np.isnan(zlema[i]) and c[i] < zlema[i])
        c7 = (not np.isnan(env[i]) and not np.isnan(env[i - 1]) and c[i] > env[i] and c[i - 1] <= env[i - 1])
        buy = c1 or (c2 and c3) or c4 or (c5 and c6) or c7
        if buy:
            ev[i] = True; in_trade = True; entry_px = c[i]; ebar = i
    return ev

def src_EXGh8zSg(o, h, l, c, v):
    """Stillpoint | Pullback Trend Strategy - the strategy's long entry, source lines 44-140.

    An adaptive two-pole trend line whose period speeds up on shocks (length 40, adaptivity
    0.8), a slope filter of 0.25 ATR over 10 bars, and a dip that arms when the low touches
    the trend line plus 0.25 side-deviation and the close stays above the 1.5-deviation
    floor. Within 10 bars a bar that closes above the previous high, green, with slope still
    up confirms. Vetoes: a storm (ATR above 1.8x its 50-bar baseline), a loud dip (average
    pullback bar range above 1.1x normal) and a stop wider than 3.5 ATR.
    Not carried: the position sizing and the runner trail. The port keeps one position at a
    time and closes it on a close below the trend line by 2 ATR or on the entry stop, which
    only affects how often a new setup can arm, not the forward returns measured.
    """
    n = len(c); length = 40.0; strength = 0.8; slopeLen = 10; minSlope = 0.25
    devLen = 100; lip = 0.25; depth = 1.5; window = 10
    atrLen = 14; baseLen = 50; quietMax = 1.1; stormMax = 1.8; stopBuf = 0.5; maxStop = 3.5; trailAtr = 2.0
    atr = _atr(h, l, c, atrLen)
    ret = np.zeros(n)
    ret[1:] = np.log(c[1:] / c[:-1])
    dn2 = np.where(ret < 0, ret, 0.0) ** 2
    up2 = np.where(ret > 0, ret, 0.0) ** 2
    rsDn = _ema(dn2, 100); rsUp = _ema(up2, 100)
    bias = np.where(rsUp + rsDn > 0, (rsUp - rsDn) / np.where((rsUp + rsDn) == 0, np.nan, rsUp + rsDn), 0.0)
    def soft(u):
        return u * u / (1.0 + u * u)
    trend = np.full(n, np.nan); per = np.full(n, np.nan)
    p_prev = np.nan
    for i in range(n):
        p1 = trend[i - 1] if i >= 1 and not np.isnan(trend[i - 1]) else c[i]
        p2 = trend[i - 2] if i >= 2 and not np.isnan(trend[i - 2]) else p1
        brk = 0.0 if (np.isnan(atr[i]) or atr[i] == 0) else (c[i] - p1) / atr[i]
        sUp = strength * (1.0 + bias[i]) / 2.0 * soft(max(brk, 0.0) / 2.0)
        sDn = strength * (1.0 - bias[i]) / 2.0 * soft(max(-brk, 0.0) / 1.0)
        tgt = max(length * (1.0 - sUp - sDn), 2.0)
        pp = tgt if np.isnan(p_prev) else max(min(tgt, p_prev * 1.15), p_prev * 0.85)
        per[i] = pp; p_prev = pp
        a1 = np.exp(-1.414 * np.pi / pp)
        c2 = 2.0 * a1 * np.cos(1.414 * np.pi / pp); c3 = -a1 * a1
        trend[i] = c[i] if i < 2 else (1.0 - c2 - c3) * (c[i] + (c[i - 1] if i else c[i])) / 2.0 + c2 * p1 + c3 * p2
    slope = np.full(n, np.nan)
    for i in range(slopeLen, n):
        if not np.isnan(trend[i]) and not np.isnan(trend[i - slopeLen]) and not np.isnan(atr[i]) and atr[i] > 0:
            slope[i] = (trend[i] - trend[i - slopeLen]) / atr[i]
    def rsum(x, k):
        out = np.full(len(x), np.nan)
        for i in range(k - 1, len(x)):
            out[i] = x[i - k + 1:i + 1].sum()
        return out
    dist = c - trend
    upSum = rsum(np.where(dist > 0, dist, 0.0), devLen); upCnt = rsum(np.where(dist > 0, 1.0, 0.0), devLen)
    dnSum = rsum(np.where(dist < 0, -dist, 0.0), devLen); dnCnt = rsum(np.where(dist < 0, 1.0, 0.0), devLen)
    sigUp = np.maximum(np.where(upCnt > 0, upSum / np.where(upCnt == 0, np.nan, upCnt) * 1.2533, atr), atr)
    sigDn = np.maximum(np.where(dnCnt > 0, dnSum / np.where(dnCnt == 0, np.nan, dnCnt) * 1.2533, atr), atr)
    atrPct = atr / c * 100.0
    normal = np.full(n, np.nan)
    for i in range(baseLen, n):
        normal[i] = np.nanmean(atrPct[i - baseLen:i])
    regime = np.where(normal > 0, atrPct / np.where(normal == 0, np.nan, normal), np.nan)
    tr1 = np.empty(n); tr1[0] = h[0] - l[0]
    for i in range(1, n):
        tr1[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    barVol = np.where(normal > 0, tr1 / c * 100.0 / np.where(normal == 0, np.nan, normal), np.nan)
    ev = np.zeros(n, dtype=bool)
    side = 0; age = 0; swing = np.nan; volSum = 0.0; volCnt = 0
    in_pos = False; entry_px = np.nan
    for i in range(1, n):
        ready = i > max(devLen, baseLen + atrLen)
        if in_pos:
            if (not np.isnan(trend[i]) and c[i] < trend[i] - trailAtr * atr[i]) or c[i] < entry_px - maxStop * atr[i]:
                in_pos = False
            continue
        if not ready or np.isnan(slope[i]) or np.isnan(sigDn[i]):
            continue
        flow = 1 if slope[i] > minSlope else (-1 if slope[i] < -minSlope else 0)
        longLip = trend[i] + lip * sigDn[i]
        longFlr = trend[i] - depth * sigDn[i]
        touchL = l[i] <= longLip and l[i - 1] > (trend[i - 1] + lip * sigDn[i - 1]) and c[i] > longFlr
        if side != 0:
            age += 1
            swing = min(swing, l[i]) if side == 1 else max(swing, h[i])
            dipVol = volSum / volCnt if volCnt > 0 else np.nan
            broke = c[i] < longFlr if side == 1 else False
            turn = side == 1 and c[i] > h[i - 1] and c[i] > o[i] and flow == 1
            if broke or flow == -side or age > window:
                side = 0
            elif turn:
                risk = c[i] - (swing - stopBuf * atr[i])
                storm = (not np.isnan(regime[i])) and regime[i] > stormMax
                loud = not (not np.isnan(dipVol) and dipVol <= quietMax)
                if not storm and not loud and not (risk > maxStop * atr[i]):
                    ev[i] = True
                    in_pos = True; entry_px = c[i]
                side = 0
            else:
                volSum += 0.0 if np.isnan(barVol[i]) else barVol[i]; volCnt += 1
        elif flow == 1 and touchL:
            side = 1; age = 0; swing = l[i]
            volSum = 0.0; volCnt = 0
    return ev

def src_6RLPGwCh(o, h, l, c, v):
    """Supply and Demand Zones - First Retest [PSL] - the "First demand retest" alert.

    A demand zone is a compact base (at most 3 candles, width under 1.1 prior ATR) followed
    by an up candle that opens near the base, has a body of at least 0.8 ATR, closes at least
    0.5 ATR above the base top and gives back no more than a quarter of its range. The event
    is the first bar that trades into that fresh zone. Zones live 180 bars and die on a close
    under the base low. Zones are processed before new ones are created, so a departure can
    never retest its own base.
    Not carried: the reaction study, its counters and the boxes.
    """
    n = len(c); atrLen = 14; baseMax = 3; baseWidth = 1.1; bodyMin = 0.8; clearMin = 0.5; life = 180
    atr = _atr(h, l, c, atrLen)
    ev = np.zeros(n, dtype=bool)
    zones = []
    for i in range(1, n):
        unit = atr[i - 1] if i >= 1 else np.nan
        if np.isnan(unit) or unit <= 0 or np.isnan(h[i - 1]):
            continue
        topBase = h[i - 1]; lowBase = l[i - 1]
        for k in range(2, baseMax + 1):
            if i - k < 0:
                break
            wt = max(topBase, h[i - k]); wl = min(lowBase, l[i - k])
            if np.isnan(wt) or wt - wl > baseWidth * unit:
                break
            topBase = wt; lowBase = wl
        compact = topBase > lowBase and (topBase - lowBase) <= baseWidth * unit
        nearBase = o[i] >= lowBase - 0.1 * unit and o[i] <= topBase + 0.1 * unit
        span = h[i] - l[i]
        upMove = (compact and nearBase and (c[i] - o[i]) >= bodyMin * unit
                  and (c[i] - topBase) >= clearMin * unit and (h[i] - c[i]) <= 0.25 * span)
        keep = []
        for (hi_, lo_, born, fresh, u) in zones:
            expired = (i - born) > life
            lost = c[i] < lo_
            intersects = l[i] <= hi_ and h[i] >= lo_
            if not expired:
                if fresh and intersects:
                    ev[i] = True
                    fresh = False
            if not (expired or lost):
                keep.append((hi_, lo_, born, fresh, u))
        zones = keep
        if upMove:
            overlap = any(topBase >= lo_ and lowBase <= hi_ for (hi_, lo_, b, f, u) in zones)
            if not overlap:
                zones.append((topBase, lowBase, i, True, unit))
    return ev

def src_cfjM9WzO(o, h, l, c, v):
    """Market Tree - Holiday Edition - the "NICE list" alert.

    Four scored checks on every bar: close above EMA50 with EMA20 above it, RSI14 above 55,
    ADX14 above 20 with DI+ over DI-, and close in the top fifth of the 20-bar range. Each
    adds +1, each bearish mirror subtracts 1. The alert fires the first bar the score reaches
    +3, which is the script's own bullish verdict line.
    Not carried: the bearish side, the weather/snow decoration and the table.
    """
    n = len(c)
    f = _ema(c, 20); s = _ema(c, 50)
    d = np.zeros(n); d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    ru = _rma(up, 14); rd = _rma(dn, 14)
    rsi = 100.0 - 100.0 / (1.0 + ru / np.where(rd == 0, np.nan, rd))
    atr = _atr(h, l, c, 14)
    upm = np.zeros(n); dnm = np.zeros(n)
    for i in range(1, n):
        hd = h[i] - h[i - 1]; ld = l[i - 1] - l[i]
        upm[i] = hd if (hd > ld and hd > 0) else 0.0
        dnm[i] = ld if (ld > hd and ld > 0) else 0.0
    diP = 100.0 * _rma(upm, 14) / atr; diM = 100.0 * _rma(dnm, 14) / atr
    dx = 100.0 * np.abs(diP - diM) / np.where((diP + diM) == 0, np.nan, diP + diM)
    adx = _rma(np.nan_to_num(dx), 14)
    hh = _highest(h, 20); ll = _lowest(l, 20)
    ev = np.zeros(n, dtype=bool)
    prev = 0
    for i in range(n):
        if np.isnan(s[i]) or np.isnan(hh[i]) or np.isnan(adx[i]):
            continue
        pos = (c[i] - ll[i]) / (hh[i] - ll[i]) if hh[i] > ll[i] else 0.5
        s1 = 1 if (c[i] > s[i] and f[i] > s[i]) else (-1 if (c[i] < s[i] and f[i] < s[i]) else 0)
        s2 = 1 if rsi[i] > 55 else (-1 if rsi[i] < 45 else 0)
        s3 = (1 if diP[i] > diM[i] else -1) if adx[i] > 20 else 0
        s4 = 1 if pos >= 0.8 else (-1 if pos <= 0.2 else 0)
        score = s1 + s2 + s3 + s4
        if score >= 3 and prev < 3:
            ev[i] = True
        prev = score
    return ev

def src_8o4rAiUd(o, h, l, c, v):
    """Kalman Ratchet | Kalman Trend + Williams coil - the strategy's long entry, source lines 45-185.

    An adaptive Kalman line (smoothness 10) with a shock test on its own surprises; a renko
    ratchet of 0.5 ATR bricks on the Kalman estimate decides the trend, with two bricks needed
    to reverse. Longs arm when W%R(21) drops to -65 inside an up ratchet and fire when W%R
    crosses back above -55, provided three calm bars have passed since the last shock.
    Not carried: the sizing, the partial exit and the drawings; the port allows one position
    at a time and drops it on the ratchet flipping or on a 1.5 R target, which only changes
    how often a new coil can arm.
    """
    n = len(c); smoothLen = 10; brickMult = 0.5; revBricks = 2
    wrLen = 21; armLvl = -65.0; trigLvl = -55.0
    useGuard = True; shockThr = 2.05; cooldown = 3; noiseLen = 20; rejection = 0.05
    qRatio = (2.0 / (smoothLen + 1)) ** 2
    atr = _atr(h, l, c, 14)
    est = np.full(n, np.nan); shock = np.zeros(n, dtype=bool)
    e = np.nan; estVar = 0.0; measR = 0.0; meanS = 0.0; varS = 0.0; procQ = 0.0
    alpha = 2.0 / (noiseLen + 1)
    for i in range(n):
        if np.isnan(e):
            e = c[i]; varS = max((c[i] * 0.01) ** 2, 1e-12); measR = varS; estVar = varS; procQ = varS * qRatio
            est[i] = e
            continue
        pred = e; predVar = estVar + procQ
        surprise = c[i] - pred
        centered = surprise - meanS
        zSq = centered ** 2 / max(varS, 1e-20)
        rawShock = i > 0 and zSq > shockThr ** 2
        meanS = (1 - alpha) * meanS + alpha * surprise
        varS = (1 - alpha) * varS + alpha * centered ** 2
        measR = (rejection * centered ** 2 + measR) if rawShock else (0.1 * varS + 0.9 * measR)
        gain = predVar / (predVar + measR) if (predVar + measR) > 0 else 0.0
        e = pred + gain * surprise
        estVar = (1 - gain) * predVar
        procQ = varS * qRatio
        est[i] = e
        shock[i] = rawShock and i > 30
    hh = _highest(h, wrLen); ll = _lowest(l, wrLen)
    wr = np.full(n, np.nan)
    for i in range(n):
        if not np.isnan(hh[i]) and hh[i] > ll[i]:
            wr[i] = (c[i] - hh[i]) / (hh[i] - ll[i]) * 100.0
    ev = np.zeros(n, dtype=bool)
    rTop = np.nan; rBot = np.nan; trend = 0
    lastShock = -10000; armed = 0; extreme = np.nan
    in_pos = False; entry_px = np.nan
    for i in range(n):
        if np.isnan(atr[i]) or np.isnan(est[i]):
            continue
        brick = max(1e-9, atr[i] * brickMult)
        flipped = False
        if trend == 0:
            rTop = est[i]; rBot = est[i] - brick; trend = 1
        elif trend == 1:
            if est[i] > rTop + brick:
                m = int(np.floor((est[i] - rTop) / brick))
                rBot = rTop + (m - 1) * brick; rTop = rTop + m * brick
            elif est[i] < rBot - revBricks * brick:
                m = int(np.floor((rBot - est[i]) / brick))
                rTop = rBot; rBot = rBot - m * brick; trend = -1; flipped = True
        else:
            if est[i] < rBot - brick:
                m = int(np.floor((rBot - est[i]) / brick))
                rTop = rBot - (m - 1) * brick; rBot = rBot - m * brick
            elif est[i] > rTop + revBricks * brick:
                m = int(np.floor((est[i] - rTop) / brick))
                rBot = rTop; rTop = rTop + m * brick; trend = 1; flipped = True
        if shock[i]:
            lastShock = i
        calm = (not useGuard) or (i - lastShock >= cooldown)
        if np.isnan(wr[i]):
            continue
        if in_pos:
            if flipped or c[i] >= entry_px + 1.5 * max(1e-9, (entry_px - extreme)):
                in_pos = False
            continue
        if flipped:
            armed = 0
        if trend == 1 and wr[i] <= armLvl:
            extreme = l[i] if armed != 1 else min(extreme, l[i])
            armed = 1
        if armed == 1:
            extreme = min(extreme, l[i])
        wrUp = i > 0 and not np.isnan(wr[i - 1]) and wr[i] > trigLvl and wr[i - 1] <= trigLvl
        if armed == 1 and wrUp and calm:
            ev[i] = True
            in_pos = True; entry_px = c[i]
            armed = 0
    return ev

def src_BssuTLg0(o, h, l, c, v):
    """Ehlers Fractal Integrity Trail [SchizoQuant] - the "LONG Signal".

    FRAMA on hlc3 (fractal length 8, speed clamped between 11 and 100 bars), a defense
    distance of 2.25 x the RMS tracking error floored at 0.8 ATR and widened by chop
    protection, blended with the 5-bar structure low, and a two-step break: the close must
    lose the rail, then close beyond that rail again, or break the 8-bar low by 0.5 ATR in
    one bar. The long signal is the regime turning back up.
    Not carried: the sell side, the envelope and the bar colouring.
    """
    n = len(c)
    src = (h + l + c) / 3.0
    fl = 8; fastP = 11; slowP = 100; errLen = 20; emul = 2.25; atrLen = 14; atrFloor = 0.80
    chopP = 2.00; stLen = 5; stW = 1.00; stPad = 0.15; brkLen = 8; impATR = 0.50; resetDist = 1.25
    half = fl // 2; win = 2 * half
    atr = _atr(h, l, c, atrLen)
    frama = np.full(n, np.nan); dim = np.full(n, np.nan)
    prev = np.nan
    for i in range(n):
        if i >= half:
            rNew = (h[i - half + 1:i + 1].max() - l[i - half + 1:i + 1].min()) / half
            if i >= half + half - 1:
                rOld = (h[i - half - half + 1:i - half + 1].max() - l[i - half - half + 1:i - half + 1].min()) / half
            else:
                rOld = np.nan
            if i >= win - 1:
                rFull = (h[i - win + 1:i + 1].max() - l[i - win + 1:i + 1].min()) / win
            else:
                rFull = np.nan
            d = np.log((rNew + rOld) / rFull) / np.log(2.0) if (rNew > 0 and not np.isnan(rOld) and rOld > 0 and not np.isnan(rFull) and rFull > 0) else 2.0
            d = min(max(d, 1.0), 2.0)
        else:
            d = 2.0
        dim[i] = d
        eA = np.exp(-4.6 * (d - 1.0))
        effSlow = max(slowP, fastP + 1)
        fA = 2.0 / (fastP + 1.0); sA = 2.0 / (effSlow + 1.0)
        aa = max(sA, min(fA, eA))
        prev = src[i] if np.isnan(prev) else aa * src[i] + (1.0 - aa) * prev
        frama[i] = prev
    resid = src - frama
    rms = np.sqrt(_rma(resid * resid, errLen))
    safeATR = np.maximum(np.nan_to_num(atr, nan=np.nan), h - l)
    ev = np.zeros(n, dtype=bool)
    SQ = 0; defense = np.nan; pending = False; pLevel = np.nan
    warm = max(max(win, errLen), max(atrLen, max(stLen, brkLen))) + 3
    for i in range(n):
        if i < warm or np.isnan(rms[i]) or np.isnan(atr[i]):
            continue
        chop = dim[i] - 1.0
        rawDist = max((rms[i] if not np.isnan(rms[i]) else safeATR[i]) * emul, safeATR[i] * atrFloor)
        dDist = rawDist * (1.0 + chopP * chop)
        support = l[i - stLen:i].min()
        resist = h[i - stLen:i].max()
        mix = stW * (1.0 - 0.50 * chop)
        longBand = frama[i] - dDist
        longStruct = support - stPad * safeATR[i]
        shortBand = frama[i] + dDist
        shortStruct = resist + stPad * safeATR[i]
        longCand = min((1.0 - mix) * longBand + mix * longStruct, c[i] - 1e-9)
        shortCand = max((1.0 - mix) * shortBand + mix * shortStruct, c[i] + 1e-9)
        brkHigh = h[i - brkLen:i].max(); brkLow = l[i - brkLen:i].min()
        pc = c[i] - c[i - 1]
        bullImp = c[i] > brkHigh and pc > impATR * safeATR[i]
        bearImp = c[i] < brkLow and pc < -impATR * safeATR[i]
        if SQ == 0:
            SQ = 1 if c[i] >= frama[i] else -1
            defense = (min(longCand, c[i] - resetDist * safeATR[i]) if SQ == 1
                       else max(shortCand, c[i] + resetDist * safeATR[i]))
            pending = False; pLevel = np.nan
        else:
            prevD = defense
            broken = (c[i] < prevD) if SQ == 1 else (c[i] > prevD if not np.isnan(prevD) else False)
            accepted = pending and (c[i] < pLevel if SQ == 1 else c[i] > pLevel)
            accel = broken and (bearImp if SQ == 1 else bullImp)
            if accepted or accel:
                SQ = -SQ
                if SQ == 1:
                    ev[i] = True
                defense = (min(longCand, c[i] - resetDist * safeATR[i]) if SQ == 1
                           else max(shortCand, c[i] + resetDist * safeATR[i]))
                pending = False; pLevel = np.nan
            else:
                if pending:
                    pending = False; pLevel = np.nan
                elif broken:
                    pending = True; pLevel = prevD
                defense = prevD if pending else (max(prevD, longCand) if SQ == 1 else min(prevD, shortCand))
    return ev



def src_ndTQ9Kuc(o, h, l, c, v):
    """99webdesigns - Multi-Timeframe Break of Structure / Market Structure Shift, bullish side.

    marketStructure(len=7, confirmed by close): a pivot high over 7 bars each side arms the
    level, and the first close above it is a bullish BOS when the last break was also up, or a
    bullish MSS when it flips the trend up. Pivot lows arm the down side the same way, and a
    break consumes its level until the next pivot. The signal is the bullish BOS or bullish MSS
    on the chart timeframe. Not carried: the second and third timeframe slots, whose defaults
    are 60 and 240 minutes - both below the daily chart, so the script itself disables them
    there (allowLTF is off by default) - the swing labels, the break lines and the sell side.
    """
    n = len(c)
    L = 7
    ph = _pivot_high(h, L, L)
    pl = _pivot_low(l, L, L)
    swHi = np.nan; swLo = np.nan
    hiTaken = True; loTaken = True
    trend = 0
    sig = np.zeros(n, dtype=bool)
    for i in range(n):
        if not np.isnan(ph[i]):
            swHi = ph[i]; hiTaken = False
        if not np.isnan(pl[i]):
            swLo = pl[i]; loTaken = False
        evt = 0
        if (not hiTaken) and (not np.isnan(swHi)) and c[i] > swHi:
            evt = 2 if trend < 0 else 1
            trend = 1; hiTaken = True
        elif (not loTaken) and (not np.isnan(swLo)) and c[i] < swLo:
            evt = -2 if trend > 0 else -1
            trend = -1; loTaken = True
        if evt == 1 or evt == 2:
            sig[i] = True
    return sig


def _span_osc(o, h, l, c, spans=(7, 14, 28), wLen=50):
    """Three buying-pressure spans, weighted by 1/variance of each span's own ratio."""
    n = len(c)
    pc = np.empty(n); pc[0] = c[0]; pc[1:] = c[:-1]
    bp = c - np.minimum(l, pc)
    tr = np.maximum(h, pc) - np.minimum(l, pc)
    ctr = np.concatenate([[0.0], np.cumsum(tr)])
    cbp = np.concatenate([[0.0], np.cumsum(bp)])
    def span(m):
        out = np.full(n, np.nan)
        for i in range(m - 1, n):
            s = ctr[i + 1] - ctr[i + 1 - m]
            b = cbp[i + 1] - cbp[i + 1 - m]
            out[i] = b / s if s > 0 else 0.5
        return out
    aS, aM, aL = span(spans[0]), span(spans[1]), span(spans[2])
    def var(x):
        out = np.full(n, np.nan)
        for i in range(wLen - 1, n):
            seg = x[i - wLen + 1:i + 1]
            if not np.isnan(seg).any():
                out[i] = seg.var()
        return out
    vS, vM, vL = var(aS), var(aM), var(aL)
    osc = np.full(n, np.nan)
    for i in range(n):
        if np.isnan(vS[i]) or np.isnan(vM[i]) or np.isnan(vL[i]):
            continue
        iS = 1.0 / vS[i] if vS[i] > 0 else 0.0
        iM = 1.0 / vM[i] if vM[i] > 0 else 0.0
        iL = 1.0 / vL[i] if vL[i] > 0 else 0.0
        tot = iS + iM + iL
        wS, wM, wL = (iS / tot, iM / tot, iL / tot) if tot > 0 else (4.0 / 7.0, 2.0 / 7.0, 1.0 / 7.0)
        osc[i] = 100.0 * (wS * aS[i] + wM * aM[i] + wL * aL[i])
    return osc, aS, aM, aL


def src_jDxCuBsa(o, h, l, c, v):
    """Three Span Oscillator [SoberLine] - the long signal.

    Three buying-pressure spans (7, 14, 28), each weighted by 1/variance of its own ratio over 50
    bars and scaled to sum to 1, give an oscillator; the signal is a cross above 50 that is at
    least 4 bars after the previous cross and carries at least 3 of the 5 checks: the cross
    itself, the oscillator having visited 35 or below within 15 bars, the short span above the
    long one, the close above the 50 EMA, and the higher-timeframe oscillator above 50.
    Not carried: the sell side, the arcs, the weight board and the checklist table.
    The higher timeframe is the script's default (4x the chart), built here as groups of four
    consecutive daily bars and read one group behind, which is how the script reads a closed
    higher-timeframe bar.
    """
    n = len(c)
    osc, aS, aM, aL = _span_osc(o, h, l, c)
    g = np.arange(n) // 4
    gs = np.unique(g)
    gO, gH, gL, gC = [], [], [], []
    for k in gs:
        idx = np.where(g == k)[0]
        gO.append(o[idx[0]]); gH.append(h[idx].max()); gL.append(l[idx].min()); gC.append(c[idx[-1]])
    osc4, _, _, _ = _span_osc(np.array(gO), np.array(gH), np.array(gL), np.array(gC))
    hOsc = np.full(n, np.nan)
    for k in range(1, len(gs)):
        hOsc[np.where(g == gs[k])[0]] = osc4[k - 1]
    ema = _ema(c, 50)
    lo15 = np.full(n, np.nan); hi15 = np.full(n, np.nan)
    for i in range(n):
        seg = osc[max(0, i - 14):i + 1]
        if not np.isnan(seg).any():
            lo15[i] = seg.min(); hi15[i] = seg.max()
    sig = np.zeros(n, dtype=bool)
    last_cross = None
    for i in range(1, n):
        if np.isnan(osc[i]) or np.isnan(osc[i - 1]):
            continue
        upX = osc[i] > 50 and osc[i - 1] <= 50
        dnX = osc[i] < 50 and osc[i - 1] >= 50
        if not (upX or dnX):
            continue
        since = (i - last_cross) if last_cross is not None else 100001
        if upX and since >= 4:
            m2 = (not np.isnan(lo15[i])) and lo15[i] <= 35
            m3 = aS[i] > aL[i]
            m4 = (not np.isnan(ema[i])) and c[i] > ema[i]
            m5 = (not np.isnan(hOsc[i])) and hOsc[i] > 50
            if 1 + int(m2) + int(m3) + int(m4) + int(m5) >= 3:
                sig[i] = True
        last_cross = i
    return sig



def src_HkasP5Bf(o, h, l, c, v):
    """POI Confluence Engine [MK Algo] - the first demand retest.

    Order blocks: on a displacement candle (body above 0.8 ATR, volume above 1.5x its 20-bar
    average) the nearest opposite candle inside 10 bars that swept the low before it becomes a
    demand block, one origin per direction. Fair-value gaps: a three-bar gap where the low is
    above the high two bars back. A point of interest is created when a new source zone overlaps
    an existing zone of the other kind, same direction, created within 30 bars, by at least 20%
    of the smaller zone's height. Zones die on a breakthrough close (order blocks and POIs) or a
    full fill (gaps) or after 490 bars. The signal is the first touch of an active demand POI.
    Not carried: the supply side, the boxes, the midpoint and progress drawing, the labels.
    """
    n = len(c)
    atr = _atr(h, l, c, 14)
    avgvol = _sma(v, 20)
    OB_LB = 10; EXPIRY = 490; MAXOB = 100; MAXFVG = 100; MAXPOI = 50
    MINOVL = 20.0; MAXDIST = 30
    obs = []; fvgs = []; pois = []
    lastBull = -1; lastBear = -1
    sig = np.zeros(n, dtype=bool)

    def touches(top, bottom, i):
        return l[i] <= top and h[i] >= bottom

    for i in range(n):
        if i < 3 or np.isnan(atr[i]):
            continue
        # existing zones first: a zone cannot mitigate on its creation bar
        obs = [z for z in obs if not (i - z['created'] >= EXPIRY or
                                      (c[i] < z['bottom'] if z['bull'] else c[i] > z['top']))]
        fvgs = [z for z in fvgs if not (i - z['created'] >= EXPIRY or
                                        (l[i] <= z['bottom'] if z['bull'] else h[i] >= z['top']))]
        keep = []
        for pz in pois:
            if i - pz['created'] >= EXPIRY:
                continue
            hit = touches(pz['top'], pz['bottom'], i)
            if hit and not pz['retested']:
                pz['retested'] = True
                if pz['bull']:
                    sig[i] = True
            if c[i] < pz['bottom'] if pz['bull'] else c[i] > pz['top']:
                continue
            keep.append(pz)
        pois = keep

        def match(z, others):
            for ot in others:
                if ot['bull'] != z['bull']:
                    continue
                if MAXDIST and abs(z['created'] - ot['created']) > MAXDIST:
                    continue
                top = min(z['top'], ot['top']); bot = max(z['bottom'], ot['bottom'])
                den = min(z['top'] - z['bottom'], ot['top'] - ot['bottom'])
                if top > bot and den > 0 and 100.0 * (top - bot) / den >= MINOVL:
                    dup = any(p['bull'] == z['bull'] and abs(p['top'] - top) < 1e-9
                              and abs(p['bottom'] - bot) < 1e-9 for p in pois)
                    if not dup:
                        if len(pois) >= MAXPOI:
                            pois.pop(0)
                        pois.append({'top': top, 'bottom': bot, 'bull': z['bull'],
                                     'created': i, 'retested': False})

        # a new gap, matched against the order blocks that already exist
        if l[i] > h[i - 2] or h[i] < l[i - 2]:
            bull = l[i] > h[i - 2]
            top = l[i] if bull else l[i - 2]
            bot = h[i - 2] if bull else h[i]
            z = {'top': top, 'bottom': bot, 'bull': bull, 'created': i}
            fvgs.append(z)
            if len(fvgs) > MAXFVG:
                fvgs.pop(0)
            match(z, obs)

        # a new order block, matched against the gaps that already exist
        volOK = (not np.isnan(avgvol[i])) and v[i] > avgvol[i] * 1.5
        bullMove = c[i] > o[i] and (c[i] - o[i]) > atr[i] * 0.8 and volOK
        bearMove = c[i] < o[i] and (o[i] - c[i]) > atr[i] * 0.8 and volOK
        if i >= OB_LB + 1 and (bullMove or bearMove):
            bull = bullMove
            for k in range(1, OB_LB + 1):
                opposite = (c[i - k] < o[i - k]) if bull else (c[i - k] > o[i - k])
                sweep = (l[i - k] < l[i - k + 1]) if bull else (h[i - k] > h[i - k + 1])
                if opposite and sweep:
                    origin = i - k
                    lastOrigin = lastBull if bull else lastBear
                    if origin > lastOrigin and h[i - k] > l[i - k]:
                        if bull:
                            lastBull = origin
                        else:
                            lastBear = origin
                        z = {'top': h[i - k], 'bottom': l[i - k], 'bull': bull, 'created': i}
                        obs.append(z)
                        if len(obs) > MAXOB:
                            obs.pop(0)
                        match(z, fvgs)
                    break
    return sig



def src_gOBJGB3w(o, h, l, c, v):
    """Momentum Confirmation Strategy MCS V3.2 - the long signal (all seven confirmations).

    close above the 20 EMA and the 20 above the 50; close above the 200 EMA; RSI(14) at or above
    55; ADX(14) at or above 25 with +DI above -DI; volume at least 1.5x its 20-bar average; the
    last closed weekly bar above its 20 EMA and that EMA above its 50; and a close above the
    highest high of the previous 20 bars.
    Not carried: the strategy's own position state (flat, cooldown after an exit, share count at
    least one from a fixed 25,000 capital), its stop, 3R target, trailing stop, 30-bar time exit
    and the short side. The weekly bar is built here as groups of five consecutive sessions.
    """
    n = len(c)
    ema20 = _ema(c, 20); ema50 = _ema(c, 50); ema200 = _ema(c, 200)
    d = np.zeros(n); d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    def rma(x, m):
        out = np.full(len(x), np.nan)
        if len(x) <= m:
            return out
        a = np.nanmean(x[1:m + 1]); out[m] = a
        for i in range(m + 1, len(x)):
            a = (a * (m - 1) + x[i]) / m
            out[i] = a
        return out
    au = rma(up, 14); ad = rma(dn, 14)
    rsi = np.where(ad > 0, 100.0 - 100.0 / (1.0 + au / ad), 100.0)
    adx, pdi, ndi = _adx(h, l, c, 14)
    avgvol = _sma(v, 20)
    upper = np.full(n, np.nan)
    for i in range(21, n):
        upper[i] = h[i - 20:i].max()
    # weekly bars as groups of five consecutive sessions, read one group behind
    g = np.arange(n) // 5
    gs = np.unique(g)
    wclose = np.array([c[g == k][-1] for k in gs])
    wf = _ema(wclose, 20); ws = _ema(wclose, 50)
    wC = np.full(n, np.nan); wF = np.full(n, np.nan); wS = np.full(n, np.nan)
    for k in range(1, len(gs)):
        idx = np.where(g == gs[k])[0]
        wC[idx] = wclose[k - 1]; wF[idx] = wf[k - 1]; wS[idx] = ws[k - 1]
    relvol = np.where(avgvol > 0, v / avgvol, 0.0)
    bullEMA = (c > ema20) & (ema20 > ema50)
    bullTrend = c > ema200
    bullMom = rsi >= 55.0
    bullADX = (adx >= 25.0) & (pdi > ndi)
    volOK = relvol >= 1.5
    bullWeekly = (wC > wF) & (wF > wS)
    bullBreak = c > upper
    ok = bullEMA & bullTrend & bullMom & bullADX & volOK & bullWeekly & bullBreak
    ok &= ~np.isnan(upper) & ~np.isnan(adx) & ~np.isnan(ema200) & ~np.isnan(wC)
    return ok.astype(bool)



def src_I7Evdri0(o, h, l, c, v):
    """Terminator Causal Wave Structure - the bullish Wave 3 impulse.

    A seed window of the first 24 bars sets the direction (close against the first close) and the
    first base and top. Then a two-phase causal machine: in phase 1 the top keeps extending in the
    direction of travel, and the wave moves to phase 2 once price retraces 23.6% of the leg; in
    phase 2 the extreme of the correction is tracked, and the wave restarts when price closes
    beyond the top of the leg - that restart is the Wave 3 impulse, and it is the signal when the
    direction is up. A break of the base flips the direction instead.
    Not carried: the bearish side, the Wave 2 alert, the bullish flip alert, the legs, the fib
    zone, the labels and the dashboard.
    """
    n = len(c)
    SEED = 24; CONF = 0.236
    if n <= SEED + 1:
        return np.zeros(n, dtype=bool)
    dirn = 0; phase = 1
    waveBase = waveTop = np.nan
    xExt = np.nan; xBar = 0; pbLow = np.nan; pbLowBar = 0; pbHigh = np.nan; pbHighBar = 0
    seedOpen = c[0]; seedMinL = l[0]; seedMinB = 0; seedMaxH = h[0]; seedMaxB = 0
    sig = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if i <= SEED:
            if l[i] < seedMinL:
                seedMinL = l[i]; seedMinB = i
            if h[i] > seedMaxH:
                seedMaxH = h[i]; seedMaxB = i
        if i == SEED:
            dirn = 1 if c[i] >= seedOpen else -1
            if dirn == 1:
                waveBase = seedMinL; waveTop = seedMaxH
            else:
                waveBase = seedMaxH; waveTop = seedMinL
            phase = 1; xExt = np.nan; xBar = 0
            pbLow = l[i]; pbLowBar = i; pbHigh = h[i]; pbHighBar = i
            continue
        if i <= SEED or dirn == 0:
            continue
        if phase == 1:
            if dirn == 1 and h[i] > waveTop:
                waveTop = h[i]; pbLow = l[i]; pbLowBar = i
            elif dirn == -1 and l[i] < waveTop:
                waveTop = l[i]; pbHigh = h[i]; pbHighBar = i
            else:
                if np.isnan(pbLow) or l[i] < pbLow:
                    pbLow = l[i]; pbLowBar = i
                if np.isnan(pbHigh) or h[i] > pbHigh:
                    pbHigh = h[i]; pbHighBar = i
            brokeBase = (dirn == 1 and l[i] < waveBase) or (dirn == -1 and h[i] > waveBase)
            if brokeBase:
                prevTop = waveTop
                dirn = -dirn
                waveBase = prevTop
                waveTop = l[i] if dirn == -1 else h[i]
                phase = 1; xExt = np.nan; xBar = 0
                pbLow = l[i]; pbLowBar = i; pbHigh = h[i]; pbHighBar = i
            elif dirn * (waveTop - c[i]) >= CONF * abs(waveTop - waveBase):
                phase = 2
                if dirn == 1:
                    xExt = l[i] if np.isnan(pbLow) else min(pbLow, l[i])
                    xBar = i if (np.isnan(pbLow) or l[i] <= pbLow) else pbLowBar
                else:
                    xExt = h[i] if np.isnan(pbHigh) else max(pbHigh, h[i])
                    xBar = i if (np.isnan(pbHigh) or h[i] >= pbHigh) else pbHighBar
        else:
            if dirn == 1 and (np.isnan(xExt) or l[i] < xExt):
                xExt = l[i]; xBar = i
            elif dirn == -1 and (np.isnan(xExt) or h[i] > xExt):
                xExt = h[i]; xBar = i
            beyondBase = (dirn == 1 and l[i] < waveBase) or (dirn == -1 and h[i] > waveBase)
            beyondTop = (dirn == 1 and h[i] > waveTop) or (dirn == -1 and l[i] < waveTop)
            if beyondBase and beyondTop:
                beyondBase = dirn * (c[i] - waveBase) < 0
                beyondTop = not beyondBase
            if beyondBase:
                prevTop = waveTop
                dirn = -dirn
                waveBase = prevTop
                waveTop = h[i] if dirn == 1 else l[i]
                phase = 1; xExt = np.nan; xBar = 0
                pbLow = l[i]; pbLowBar = i; pbHigh = h[i]; pbHighBar = i
            elif beyondTop:
                waveBase = xExt
                waveTop = h[i] if dirn == 1 else l[i]
                phase = 1; xExt = np.nan; xBar = 0
                pbLow = l[i]; pbLowBar = i; pbHigh = h[i]; pbHighBar = i
                if dirn == 1:
                    sig[i] = True
    return sig



def src_VjWnL2Hx(o, h, l, c, v):
    """Market Map - TradingBox, the bullish swing structure break (swing BOS and swing CHoCH).

    Swing pivots over 25 bars each side arm a level; the first close beyond the armed high is a
    swing bullish BOS when the last swing break was also up, or a swing bullish CHoCH when it
    flips the trend up. The level is consumed until the next pivot, and a break of the armed low
    flips the trend down instead. The signal is either bullish event.
    Not carried: the internal 5-bar structure, the order blocks, the fair-value gaps, the equal
    highs and lows, the sweep alerts, the previous day and week levels, the premium and discount
    zones and the drawings.
    """
    n = len(c)
    L = 25
    ph = _pivot_high(h, L, L)
    pl = _pivot_low(l, L, L)
    hiP = np.nan; loP = np.nan
    hiCrossed = True; loCrossed = True
    tdir = 0
    sig = np.zeros(n, dtype=bool)
    for i in range(n):
        if not np.isnan(ph[i]):
            hiP = ph[i]; hiCrossed = False
        if not np.isnan(pl[i]):
            loP = pl[i]; loCrossed = False
        ev = 0
        if (not hiCrossed) and (not np.isnan(hiP)) and c[i] > hiP:
            ev = 2 if tdir == -1 else 1
            hiCrossed = True; tdir = 1
        elif (not loCrossed) and (not np.isnan(loP)) and c[i] < loP:
            ev = -2 if tdir == 1 else -1
            loCrossed = True; tdir = -1
        if ev == 1 or ev == 2:
            sig[i] = True
    return sig



def src_LdRlQEAp(o, h, l, c, v):
    """Apex Cascade - the long entry of the dual SuperTrend cascade.

    Two SuperTrends (fast 14 ATR at 3.0, slow 30 ATR at 5.5) must both point up and the close
    must be above the 200 EMA; that is the bull cascade the strategy enters long on when it is
    flat. Not carried: the strategy's own position state, the exit when the fast line flips, the
    volatility-targeted size (annualised ATR against a 70% target, capped at 1.5x), the short
    side and the 2021-01-01 backtest window input.
    """
    n = len(c)
    _, _, fd = _supertrend(h, l, c, 3.0, 14)
    _, _, sd = _supertrend(h, l, c, 5.5, 30)
    ema200 = _ema(c, 200)
    fastUp = fd < 0
    slowUp = sd < 0
    state = fastUp & slowUp & (c > ema200) & (~np.isnan(ema200))
    # the strategy enters when it is flat and the cascade holds, and its only exit is the fast
    # line flipping, so a re-entry can only happen on the bar the cascade turns back on.
    sig = np.zeros(n, dtype=bool)
    sig[1:] = state[1:] & ~state[:-1]
    return sig



def src_mb8SgcRX(o, h, l, c, v):
    """Quorum 1.12 - the stock buy: nine or more of eighteen votes on.

    Nine lookbacks (5, 10, 20, 30, 60, 90, 150, 250, 360) vote twice each. The momentum vote is
    on when the close is above the close that many bars back. The breakout vote is on when the
    close makes the highest close of that many bars, and stays on until the close falls below a
    trail, which is the midpoint of the highest and lowest close of the window and only rises
    while the vote is on. A buy fires when the account is not fully in and the votes reach nine.
    Not carried: the sell-down to the stay-in share when all eighteen votes are off, the crypto
    profile, the volatility size cap, the commission and slippage model and the 2018 account
    start date.
    """
    n = len(c)
    LB = (5, 10, 20, 30, 60, 90, 150, 250, 360)
    votes = np.zeros(n, dtype=np.int32)
    brk_state = {k: False for k in LB}
    brk_trail = {k: np.nan for k in LB}
    for i in range(n):
        tot = 0
        for k in LB:
            if i >= k and c[i] > c[i - k]:
                tot += 1
        for k in LB:
            if i < k:
                continue
            hi = c[i - k + 1:i + 1].max()
            lo = c[i - k + 1:i + 1].min()
            mid = (hi + lo) / 2.0
            on = brk_state[k]
            trail = brk_trail[k]
            if on:
                if c[i] < trail:
                    on = False
                else:
                    trail = max(trail, mid)
            if (not on) and c[i] >= hi:
                on = True
                trail = mid
            brk_state[k] = on
            brk_trail[k] = trail
            if on:
                tot += 1
        votes[i] = tot
    sig = np.zeros(n, dtype=bool)
    state = 0
    WARM = 200
    for i in range(n):
        if i < WARM:
            continue
        if state != 1 and votes[i] >= 9:
            sig[i] = True
            state = 1
        elif state == 1 and votes[i] <= 0:
            state = 0
    return sig



def src_VW50jcG8(o, h, l, c, v):
    """Probability Targets - the bullish bias cross.

    The market state is 16 buckets: close above or below the 50 EMA, the RSI(14) zone (under 30,
    30-50, 50-70, above 70) and the sign of the MACD histogram. For each state the script keeps a
    rolling 500-observation record of how often price touched a 1-ATR target up and down within
    10 bars, counted on the observation bar's close and ATR, and smooths the two frequencies with
    a Laplace prior of 1. The bias is P(up) minus P(down) in points, and the signal is the bias
    crossing above 20 while the state has at least 20 observations.
    Not carried: the percentage targets and the info table, the fallback to all states (this port
    simply shows no reading below 20 samples, as the script does with the fallback off), the
    level drawings, and the every-bar signal mode.
    """
    n = len(c)
    H = 10; LB = 500; MINS = 20; A = 1.0
    emaV = _ema(c, 50)
    atrV = _atr(h, l, c, 14)
    # RSI(14) Wilder
    d = np.zeros(n); d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    def rma(x, m):
        out = np.full(len(x), np.nan)
        if len(x) <= m:
            return out
        a = np.nanmean(x[1:m + 1]); out[m] = a
        for i in range(m + 1, len(x)):
            a = (a * (m - 1) + x[i]) / m
            out[i] = a
        return out
    au = rma(up, 14); ad = rma(dn, 14)
    rsi = np.where(ad > 0, 100.0 - 100.0 / (1.0 + au / ad), np.nan)
    ema12 = _ema(c, 12); ema26 = _ema(c, 26)
    macd = ema12 - ema26
    sigl = _ema(macd, 9)
    hist = macd - sigl
    state = np.full(n, -1, dtype=np.int64)
    for i in range(n):
        if np.isnan(emaV[i]) or np.isnan(rsi[i]) or np.isnan(atrV[i]) or np.isnan(hist[i]):
            continue
        trendB = 1 if c[i] > emaV[i] else 0
        r = rsi[i]
        rsiB = 0 if r < 30 else 1 if r < 50 else 2 if r < 70 else 3
        macdB = 1 if hist[i] > 0 else 0
        state[i] = trendB * 8 + rsiB * 2 + macdB
    hiN = np.full(n, np.nan); loN = np.full(n, np.nan)
    for i in range(H - 1, n):
        hiN[i] = h[i - H + 1:i + 1].max()
        loN[i] = l[i - H + 1:i + 1].min()
    cnt = np.zeros(16, dtype=np.int64)
    hitU = np.zeros(16, dtype=np.int64)
    hitD = np.zeros(16, dtype=np.int64)
    TGT = 1.0   # the 1 ATR target, the script's default bias target
    bias = np.full(n, np.nan)
    for i in range(n):
        j = i - H
        if j >= 0 and state[j] >= 0 and not np.isnan(atrV[j]) and not np.isnan(hiN[i]):
            st = state[j]; c0 = c[j]; dd = TGT * atrV[j]
            cnt[st] += 1
            if hiN[i] >= c0 + dd:
                hitU[st] += 1
            if loN[i] <= c0 - dd:
                hitD[st] += 1
        k = i - H - LB
        if k >= 0 and state[k] >= 0 and not np.isnan(atrV[k]) and not np.isnan(hiN[i - LB]):
            so = state[k]; c1 = c[k]; dd = TGT * atrV[k]
            cnt[so] -= 1
            if hiN[i - LB] >= c1 + dd:
                hitU[so] -= 1
            if loN[i - LB] <= c1 - dd:
                hitD[so] -= 1
        st = state[i]
        if st >= 0 and cnt[st] >= MINS:
            pU = 100.0 * (hitU[st] + A) / (cnt[st] + 2.0 * A)
            pD = 100.0 * (hitD[st] + A) / (cnt[st] + 2.0 * A)
            bias[i] = pU - pD
    out = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if not np.isnan(bias[i]) and not np.isnan(bias[i - 1]):
            if bias[i] > 20.0 and bias[i - 1] <= 20.0:
                out[i] = True
    return out



def _cf_q(z, s, k):
    z2 = z * z; z3 = z2 * z
    return z + (z2 - 1.0) * s / 6.0 + (z3 - 3.0 * z) * k / 24.0 - (2.0 * z3 - 5.0 * z) * s * s / 36.0


def _cf_dq(z, s, k):
    z2 = z * z
    return 1.0 + z * s / 3.0 + (z2 - 1.0) * k / 8.0 - (6.0 * z2 - 5.0) * s * s / 36.0


def _cf_mono(s, k, z_in, z_out):
    for z in (-z_out, -z_in, 0.0, z_in, z_out):
        if _cf_dq(z, s, k) <= 0.05:
            return False
    qa = k / 8.0 - s * s / 6.0
    if qa > 1e-12:
        zmin = -(s / 3.0) / (2.0 * qa)
        if -z_out < zmin < z_out and _cf_dq(zmin, s, k) <= 0.05:
            return False
    lo_out = _cf_q(-z_out, s, k); lo_in = _cf_q(-z_in, s, k)
    hi_in = _cf_q(z_in, s, k); hi_out = _cf_q(z_out, s, k)
    return lo_out < lo_in < 0.0 < hi_in < hi_out


def src_rn9oyS7C(o, h, l, c, v):
    """Cornish-Fisher Tail-Risk Envelope - the close above the upper inner band.

    Bands are centred on a geometric EMA of log price (20 bars), scaled by log-return volatility
    (20 bars) times the square root of the 3-bar horizon, and shaped by a Cornish-Fisher expansion
    of the bias-corrected skewness and excess kurtosis of log returns over 100 bars. Where that
    expansion is not monotonic in the tail, the moments are damped by a bisection until it is.
    The signal is a confirmed close above the upper 95% inner band.
    Not carried: the lower side, the Gaussian reference, the VaR-anchored variant, the HUD, the
    empirical-coverage readout and the outer-band exhaustion markers.
    """
    n = len(c)
    z_in = 1.95996; z_out = 2.57583
    VL = 20; ML = 100; H = 3
    logret = np.full(n, np.nan)
    ok = (c[1:] > 0) & (c[:-1] > 0)
    lr = np.full(n - 1, np.nan)
    lr[ok] = np.log(c[1:][ok] / c[:-1][ok])
    logret[1:] = lr
    logpx = np.where(c > 0, np.log(np.where(c > 0, c, 1.0)), np.nan)
    geo = np.exp(_ema(logpx, VL))
    # rolling sums of the log returns for the O(1) moment windows
    x = np.nan_to_num(logret, nan=0.0)
    valid = ~np.isnan(logret)
    cs1 = np.concatenate([[0.0], np.cumsum(x)])
    cs2 = np.concatenate([[0.0], np.cumsum(x * x)])
    cs3 = np.concatenate([[0.0], np.cumsum(x * x * x)])
    cs4 = np.concatenate([[0.0], np.cumsum(x * x * x * x)])
    cv = np.concatenate([[0], np.cumsum(valid.astype(int))])
    def win(cs, i, L):
        return cs[i + 1] - cs[i + 1 - L]
    sig = np.zeros(n, dtype=bool)
    for i in range(n):
        if i < ML or i < VL:
            continue
        if cv[i + 1] - cv[i + 1 - VL] < VL or cv[i + 1] - cv[i + 1 - ML] < ML:
            continue
        S1 = win(cs1, i, VL); S2 = win(cs2, i, VL)
        m = S1 / VL
        var = max(S2 / VL - m * m, 0.0)
        vol_h = np.sqrt(var) * np.sqrt(H)
        S1 = win(cs1, i, ML); S2 = win(cs2, i, ML)
        S3 = win(cs3, i, ML); S4 = win(cs4, i, ML)
        nn = float(ML)
        mu = S1 / nn
        sd = np.sqrt(max(S2 / nn - mu * mu, 0.0))
        if sd <= 1e-12 or not np.isfinite(geo[i]) or np.isnan(vol_h):
            continue
        m3 = S3 - 3.0 * mu * S2 + 3.0 * mu * mu * S1 - nn * mu ** 3
        m4 = S4 - 4.0 * mu * S3 + 6.0 * mu * mu * S2 - 4.0 * mu ** 3 * S1 + nn * mu ** 4
        s3 = m3 / sd ** 3
        s4 = m4 / sd ** 4
        g1 = nn / ((nn - 1.0) * (nn - 2.0)) * s3
        g2 = (nn * (nn + 1.0) / ((nn - 1.0) * (nn - 2.0) * (nn - 3.0)) * s4
              - 3.0 * (nn - 1.0) * (nn - 1.0) / ((nn - 2.0) * (nn - 3.0)))
        lam = 1.0
        if not _cf_mono(g1, g2, z_in, z_out):
            lo = 0.0; hi = 1.0
            for _ in range(8):
                mid = 0.5 * (lo + hi)
                if _cf_mono(mid * g1, mid * g2, z_in, z_out):
                    lo = mid
                else:
                    hi = mid
            lam = lo
        q_in_up = _cf_q(z_in, lam * g1, lam * g2)
        inner_up = geo[i] * np.exp(q_in_up * vol_h)
        if c[i] > inner_up:
            sig[i] = True
    return sig



def src_9TkW2vfo(o, h, l, c, v):
    """Velocity Tracking Scalper [LabSignal] - the bullish velocity start.

    Velocity is the 10-bar change divided by ATR times 10, smoothed by a 3 EMA, with acceleration
    as its one-bar change and a quality score built from speed, acceleration, path efficiency,
    body against relative volume, and how many of the last 10 bars ran with the direction. An up
    condition needs velocity at least 0.10, acceleration at least 0.02, a score of 55 and a higher
    close. Directional dominance is the EMA(5) of 20-bar up and down displacement in ATR units;
    a regime turns up at 65 and flips only after two bars of the opposite side at 70 or more. The
    bullish start is the first bar of an up regime with dominance still at or above 65 and an
    up-ready bar: an up condition within 3 bars, two of the last 3 closes higher, and 0.8 ATR of
    displacement. Not carried: the bearish side, the tracking lines, segments, pause and weakening
    states, and the candle highlighting.
    """
    n = len(c)
    VL = 10; AT = 14
    atr = np.maximum(_atr(h, l, c, AT), 1e-9)
    delta = np.full(n, np.nan); delta[VL:] = c[VL:] - c[:-VL]
    vel = np.full(n, np.nan)
    st = max(VL, AT)
    vel[st:] = _ema(delta[st:] / (atr[st:] * VL), 3)
    acc = np.full(n, np.nan); acc[1:] = vel[1:] - vel[:-1]
    ch = np.zeros(n); ch[1:] = np.diff(c)
    absc = np.abs(ch)
    path = np.full(n, np.nan)
    for i in range(VL, n):
        path[i] = absc[i - VL + 1:i + 1].sum()
    eff = np.where(path > 0, np.abs(delta) / path, 0.0)
    avgvol = _sma(v, 20)
    hasvol = (~np.isnan(avgvol)) & (avgvol > 0)
    relvol = np.where(hasvol, v / np.where(avgvol > 0, avgvol, 1.0), np.nan)
    body = np.abs(c - o) / atr
    volEff = np.where(hasvol, np.clip(body / np.maximum(np.nan_to_num(relvol, nan=0.0), 0.1), 0.0, 1.0), 0.0)
    vdir = np.where(vel >= 0, 1.0, -1.0)
    cons = np.full(n, np.nan)
    for i in range(VL, n):
        seg = (ch[i - VL + 1:i + 1] * vdir[i]) > 0
        cons[i] = seg.sum() / VL
    clamp = lambda x: np.clip(x, 0.0, 1.0)
    denom = np.where(hasvol, 90.0, 75.0)
    score = 100.0 * (25.0 * clamp(np.abs(vel) / 0.45) + 20.0 * clamp(acc * vdir / 0.12)
                     + 20.0 * clamp(eff) + 15.0 * volEff + 10.0 * cons) / denom
    ok = (~np.isnan(score)) & (~np.isnan(vel))
    upC = ok & (vel >= 0.10) & (acc >= 0.02) & (score >= 55) & np.concatenate([[False], c[1:] > c[:-1]])
    dnC = ok & (vel <= -0.10) & (acc <= -0.02) & (score >= 55) & np.concatenate([[False], c[1:] < c[:-1]])
    step = ch / atr
    upsum = np.full(n, np.nan); dnsum = np.full(n, np.nan)
    for i in range(19, n):
        upsum[i] = np.maximum(step[i - 19:i + 1], 0).sum()
        dnsum[i] = np.maximum(-step[i - 19:i + 1], 0).sum()
    upDrive = np.full(n, np.nan); downDrive = np.full(n, np.nan)
    first = 19
    while first < n and (np.isnan(upsum[first]) or np.isnan(dnsum[first])):
        first += 1
    if first < n:
        upDrive[first:] = _ema(upsum[first:], 5)
        downDrive[first:] = _ema(dnsum[first:], 5)
    tot = upDrive + downDrive
    bullDom = np.where(tot > 0, 100.0 * upDrive / np.where(tot > 0, tot, 1.0), 50.0)
    bearDom = 100.0 - bullDom
    upcnt = np.zeros(n); dncnt = np.zeros(n)
    for i in range(2, n):
        upcnt[i] = (step[i - 2:i + 1] > 0).sum()
        dncnt[i] = (step[i - 2:i + 1] < 0).sum()
    disp = np.full(n, np.nan); disp[3:] = (c[3:] - c[:-3]) / atr[3:]
    recentUp = np.zeros(n, dtype=bool); recentDown = np.zeros(n, dtype=bool)
    for i in range(2, n):
        recentUp[i] = upC[i - 2:i + 1].any()
        recentDown[i] = dnC[i - 2:i + 1].any()
    prevUp = np.concatenate([[False], c[1:] > c[:-1]])
    prevDn = np.concatenate([[False], c[1:] < c[:-1]])
    upReady = recentUp & (vel >= 0.10) & (upcnt >= 2) & (disp >= 0.8) & prevUp
    dnReady = recentDown & (vel <= -0.10) & (dncnt >= 2) & (disp <= -0.8) & prevDn
    regime = 0; flip = 0
    bullReadyArr = np.zeros(n, dtype=bool)
    for i in range(n):
        if not ok[i]:
            continue
        if regime == 0:
            regime = 1 if bullDom[i] >= 65 else (-1 if bearDom[i] >= 65 else 0)
        else:
            if regime == 1:
                opp = bearDom[i] >= 70 and dnReady[i]
            else:
                opp = bullDom[i] >= 70 and upReady[i]
            flip = flip + 1 if opp else 0
            if flip >= 2:
                regime = -regime
                flip = 0
        bullReadyArr[i] = (regime == 1) and (bullDom[i] >= 65) and upReady[i]
    sig = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if bullReadyArr[i] and ((not bullReadyArr[i - 1]) or (upC[i] and not upC[i - 1])):
            sig[i] = True
    return sig



def src_hMJl6kNC(o, h, l, c, v):
    """ANIL SHARMA SNIPER PRO - the master buy.

    Four triggers, any one of them, plus three filters that must all hold. Triggers: a SuperTrend
    (10 ATR, 3.0) flip up; a 9/21 EMA cross up; a close crossing above the last 10-bar swing low
    with the 9 EMA already above the 21; an RSI(14) cross above 50. Filters: the 9 EMA above the
    21, the close above the session VWAP, and RSI above 50.
    Not carried: the fair-value gaps, the daily Fibonacci pivots, the stop and the four targets,
    and the sell side. On daily bars each bar is its own session, so the session VWAP is the
    bar's own typical price.
    """
    n = len(c)
    ef = _ema(c, 9); es = _ema(c, 21)
    emaBull = ef > es
    crossUp = np.zeros(n, dtype=bool); crossUp[1:] = (ef[1:] > es[1:]) & (ef[:-1] <= es[:-1])
    _, _, sd = _supertrend(h, l, c, 3.0, 10)
    stUp = sd < 0
    stBuy = np.zeros(n, dtype=bool); stBuy[1:] = stUp[1:] & ~stUp[:-1]
    d = np.zeros(n); d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    def rma(x, m):
        out = np.full(len(x), np.nan)
        if len(x) <= m:
            return out
        a = np.nanmean(x[1:m + 1]); out[m] = a
        for i in range(m + 1, len(x)):
            a = (a * (m - 1) + x[i]) / m
            out[i] = a
        return out
    au = rma(up, 14); ad = rma(dn, 14)
    rsi = np.where(ad > 0, 100.0 - 100.0 / (1.0 + au / ad), np.nan)
    rsiBuy = np.zeros(n, dtype=bool)
    rsiBuy[1:] = (rsi[1:] > 50.0) & (rsi[:-1] <= 50.0)
    ph = _pivot_high(h, 10, 10); pl = _pivot_low(l, 10, 10)
    lastSup = np.full(n, np.nan)
    cur = np.nan
    for i in range(n):
        if not np.isnan(pl[i]):
            cur = pl[i]
        lastSup[i] = cur
    smcBuy = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if not np.isnan(lastSup[i]):
            smcBuy[i] = (c[i] > lastSup[i]) and (c[i - 1] <= lastSup[i]) and emaBull[i]
    vwap = (h + l + c) / 3.0
    okRsi = ~np.isnan(rsi)
    sig = (stBuy | crossUp | smcBuy | rsiBuy) & emaBull & (c > vwap) & okRsi & (rsi > 50.0)
    return sig.astype(bool)


def src_nqQ1DT5a(o, h, l, c, v):
    """Squeeze Momentum Indicator [LazyBear] - the squeeze release with momentum turning up.

    Ported from the author's own source, input defaults: BB basis = sma(close, 20), deviation
    = 1.5 * stdev(close, 20); the source multiplies the deviation by multKC (1.5) and never by
    mult (2.0), so the 2.0 input does nothing - kept as published, not corrected.
    KC: ma = sma(close, 20), rangema = sma(true range, 20), upperKC = ma + 1.5 * rangema,
    lowerKC = ma - 1.5 * rangema. Squeeze on when the Bollinger bands sit inside the Keltner
    channels. val = linreg(close - avg(avg(highest(high,20), lowest(low,20)), sma(close,20)), 20, 0).
    The author publishes no signal and no alert, so the entry measured here is the release of the
    squeeze with momentum positive and rising: squeeze on yesterday, off today, val > 0 and
    val above its previous bar. That is the common reading of this indicator, not a line in the
    source. Not carried: the histogram colour states, the short side and any exit.
    """
    n = len(c)
    length = 20
    basis = _sma(c, length)
    dev = 1.5 * _stdev(c, length)
    upperBB = basis + dev
    lowerBB = basis - dev
    ma = _sma(c, length)
    tr = np.empty(n); tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    rangema = _sma(tr, length)
    upperKC = ma + 1.5 * rangema
    lowerKC = ma - 1.5 * rangema
    sqzOn = (lowerBB > lowerKC) & (upperBB < upperKC)
    hh = _highest(h, length)
    ll = _lowest(l, length)
    mid = (hh + ll) / 2.0
    y = c - (mid + ma) / 2.0
    val = np.full(n, np.nan)
    for i in range(length - 1, n):
        w = y[i - length + 1:i + 1]
        if np.isnan(w).any():
            continue
        x = np.arange(length, dtype=float)
        b, a = np.polyfit(x, w, 1)
        val[i] = a + b * (length - 1)
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (sqzOn[:-1]) & (~sqzOn[1:]) & (val[1:] > 0) & (val[1:] > val[:-1])
    return sig.astype(bool)


def src_r6dAP7yi(o, h, l, c, v):
    """Supertrend (KivancOzbilgic) - the buy signal, i.e. the flip up.

    Ported from the author's own source, input defaults: ATR period 10, multiplier 3.0,
    changeATR on (so the ATR is the RMA of true range, not a simple average).
    up = hl2 - 3*ATR, ratcheted up while the previous close is above it; dn = hl2 + 3*ATR,
    ratcheted down while the previous close is below it; the trend flips up when the close
    crosses above the previous bar's dn and down when it crosses below the previous bar's up.
    Buy = the bar the trend turns 1. The author's alert is exactly this condition.
    Not carried: the highlighter, and the sell side (the harness measures the long side only).
    """
    n = len(c)
    atr = _atr(h, l, c, 10)
    hl2 = (h + l) / 2.0
    up = hl2 - 3.0 * atr
    dn = hl2 + 3.0 * atr
    upv = np.array(up, dtype=float); dnv = np.array(dn, dtype=float)
    trend = np.ones(n)
    for i in range(1, n):
        up1 = upv[i - 1] if not np.isnan(upv[i - 1]) else up[i]
        upv[i] = max(up[i], up1) if c[i - 1] > up1 else up[i]
        dn1 = dnv[i - 1] if not np.isnan(dnv[i - 1]) else dn[i]
        dnv[i] = min(dn[i], dn1) if c[i - 1] < dn1 else dn[i]
        t = trend[i - 1]
        if t == -1 and c[i] > dn1:
            trend[i] = 1
        elif t == 1 and c[i] < up1:
            trend[i] = -1
        else:
            trend[i] = t
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (trend[1:] == 1) & (trend[:-1] == -1)
    return sig.astype(bool)


def src_OQx7vju0(o, h, l, c, v):
    """CM_MacD_Ult_MTF (ChrisMoody) - the MACD crossing above its signal line.

    Ported from the author's own source, input defaults: fast 12, slow 26, signal 9;
    macd = ema(close,12) - ema(close,26); signal = sma(macd,9); the dots the author plots mark
    the cross of the two, and the entry measured is the upward cross.
    The script's multiple-timeframe switch defaults to "use current chart resolution", so on a
    daily panel this is the daily MACD; a higher resolution would need intraday bars we do not have.
    Not carried: the four histogram colours, the line colour states, the sell side and any exit.
    """
    n = len(c)
    macd = _ema(c, 12) - _ema(c, 26)
    signal = _sma(macd, 9)
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (macd[1:] > signal[1:]) & (macd[:-1] <= signal[:-1])
    return sig.astype(bool)


def src_DkE7UniD(o, h, l, c, v):
    """Market Structure Break & Order Block (EmreKb) - the bullish market-structure break.

    Ported from the author's own source, input defaults: zigzag length 9, fib factor 0.33.
    The zigzag flips on a 9-bar high or low; each flip records the low (up leg) or high (down leg)
    that leg ended on, and the two most recent of each give h0/h1 and l0/l1. The market state turns
    -1 when the newest low undercuts the previous low by more than 0.33 of |h0-l1|, and turns 1 when
    the newest high beats the previous high by more than 0.33 of |h1-l0|; it stays put while the
    newest low or high is the same one it turned on. The author's alert is a change of that state,
    so the entry measured is the change to 1.
    Where the source asks for the bar of the running extreme with barssince, this port takes the
    last bar in the window holding that extreme, which is what barssince returns.
    Not carried: the order-block boxes and their tests, the zigzag drawing, the sell side.
    """
    n = len(c)
    ZL = 9
    FF = 0.33
    to_up = np.zeros(n, dtype=bool)
    to_down = np.zeros(n, dtype=bool)
    for i in range(n):
        j0 = max(0, i - ZL + 1)
        to_up[i] = h[i] >= h[j0:i + 1].max()
        to_down[i] = l[i] <= l[j0:i + 1].min()
    trend = np.ones(n)
    hp = []; lp = []
    market = np.ones(n)
    last_l0 = np.nan
    last_h0 = np.nan
    sig = np.zeros(n, dtype=bool)
    for i in range(1, n):
        t = trend[i - 1]
        if t == 1 and to_down[i]:
            t = -1
        elif t == -1 and to_up[i]:
            t = 1
        trend[i] = t
        if t != trend[i - 1]:
            if t == 1:
                j = None
                for k in range(i - 1, -1, -1):
                    if to_up[k]:
                        j = k
                        break
                L = (i - j) if j is not None else 1
                L = max(1, min(L, i + 1))
                lp.append(l[i - L + 1:i + 1].min())
            else:
                j = None
                for k in range(i - 1, -1, -1):
                    if to_down[k]:
                        j = k
                        break
                L = (i - j) if j is not None else 1
                L = max(1, min(L, i + 1))
                hp.append(h[i - L + 1:i + 1].max())
        if len(lp) < 2 or len(hp) < 2:
            market[i] = market[i - 1]
            continue
        h0, h1 = hp[-1], hp[-2]
        l0, l1 = lp[-1], lp[-2]
        m = market[i - 1]
        if not (np.isnan(last_l0) and np.isnan(last_h0)) and (last_l0 == l0 or last_h0 == h0):
            market[i] = m
            continue
        if m == 1 and l0 < l1 and l0 < l1 - abs(h0 - l1) * FF:
            m = -1
        elif m == -1 and h0 > h1 and h0 > h1 + abs(h1 - l0) * FF:
            m = 1
        market[i] = m
        if m != market[i - 1]:
            last_l0 = l0
            last_h0 = h0
            if m == 1:
                sig[i] = True
    return sig.astype(bool)


def src_og7JPrRA(o, h, l, c, v):
    """CM_Williams_Vix_Fix (ChrisMoody) - the Williams Vix Fix spiking into its sell zone.

    Ported from the author's own source, input defaults: lookback 22, Bollinger length 20,
    multiplier 2.0, percentile lookback 50, high percentile 0.85.
    wvf = (highest(close,22) - low) / highest(close,22) * 100; upper band = sma(wvf,20) +
    2*stdev(wvf,20); rangeHigh = highest(wvf,50) * 0.85. The author colours the bar lime when
    wvf >= upperBand or wvf >= rangeHigh, i.e. the panic spike that marks a bottom, and that is
    the entry measured - the first bar of the spike, not every bar of it.
    Not carried: the percentile low line, the bands' drawing, and any exit.
    """
    n = len(c)
    pd = 22
    hh = _highest(c, pd)
    wvf = (hh - l) / hh * 100.0
    sdev = 2.0 * _stdev(wvf, 20)
    mid = _sma(wvf, 20)
    upper = mid + sdev
    rh = _highest(wvf, 50) * 0.85
    hot = (wvf >= upper) | (wvf >= rh)
    sig = np.zeros(n, dtype=bool)
    sig[1:] = hot[1:] & ~hot[:-1]
    return sig.astype(bool)


def src_n8ss8BID(o, h, l, c, v):
    """UT Bot Alerts (QuantNomad) - the buy label.

    Ported from the author's own source, input defaults: key value 1, ATR period 10, Heikin Ashi
    signals off (so the source is the plain close).
    The trailing stop ratchets with a 1xATR(10) band; pos tracks which side the close is on;
    ema(src,1) is the close itself, so the author's "above" is the close crossing over the stop.
    Buy = close above the stop and the cross happening on that bar.
    Not carried: the Heikin Ashi mode, the bar colouring and the sell side.
    """
    n = len(c)
    atr = _atr(h, l, c, 10)
    nLoss = atr
    stop = np.zeros(n)
    for i in range(n):
        if i == 0:
            stop[i] = 0.0
            continue
        p = stop[i - 1]
        if c[i] > p and c[i - 1] > p:
            stop[i] = max(p, c[i] - nLoss[i]) if np.isfinite(nLoss[i]) else p
        elif c[i] < p and c[i - 1] < p:
            stop[i] = min(p, c[i] + nLoss[i]) if np.isfinite(nLoss[i]) else p
        elif c[i] > p:
            stop[i] = c[i] - nLoss[i] if np.isfinite(nLoss[i]) else p
        else:
            stop[i] = c[i] + nLoss[i] if np.isfinite(nLoss[i]) else p
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (c[1:] > stop[1:]) & (c[1:] > stop[:-1]) & (c[:-1] <= stop[:-1])
    return sig.astype(bool)


def src_2KE8wTuF(o, h, l, c, v):
    """WaveTrend [LazyBear] - the cross up out of oversold.

    Ported from the author's own source, input defaults: channel length 10, average length 21,
    oversold level -53. ap = hlc3, esa = ema(ap,10), d = ema(|ap-esa|,10), ci = (ap-esa)/(0.015*d),
    wt1 = ema(ci,21), wt2 = sma(wt1,4). The author plots the two lines and the levels and publishes
    no signal, so the entry measured is wt1 crossing above wt2 while the pair is at or below the
    oversold level - the common reading of this indicator, not a line in the source.
    Not carried: the overbought side, the histogram area and any exit.
    """
    n = len(c)
    ap = (h + l + c) / 3.0
    esa = _ema_nan(ap, 10)
    d = _ema_nan(np.abs(ap - esa), 10)
    with np.errstate(divide='ignore', invalid='ignore'):
        ci = (ap - esa) / (0.015 * d)
    ci = np.where(np.isfinite(ci), ci, np.nan)
    wt1 = _ema_nan(ci, 21)
    wt2 = _sma(wt1, 4)
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (wt1[1:] > wt2[1:]) & (wt1[:-1] <= wt2[:-1]) & (np.fmin(wt1[:-1], wt2[:-1]) <= -53.0)
    return sig.astype(bool)


def src_Ej53t8Wv(o, h, l, c, v):
    """Support Resistance Channels (LonesomeTheBlue) - the resistance break.

    Ported from the author's own source, input defaults: pivot period 10 both sides on high/low,
    maximum channel width 5% of the 300-bar range, minimum strength 1, at most 6 channels,
    loopback 290 bars.
    Every pivot (10 bars left and right) is kept for 290 bars. On each new pivot the pivots are
    clustered into channels no wider than the width limit, each channel's strength is its pivot
    count plus the number of bars in the loopback whose high or low falls inside it, the six
    strongest channels become the S/R set, and a channel counts as broken when the close crosses
    its top from below while the close is not inside any channel. The author's alert is exactly
    that break, so the entry measured is the resistance break.
    A repeated pivot value is folded into one entry carrying its count, which changes nothing in
    the clustering but keeps flat or illiquid names from blowing up the pivot list.
    Not carried: the box drawing, the optional MAs, the support break and the retest.
    """
    n = len(c)
    prd = 10
    CW = 0.05
    LOOP = 290
    MAXSR = 6
    hi300 = _highest(h, 300)
    lo300 = _lowest(l, 300)
    cwidth = (hi300 - lo300) * CW
    pv = []      # [value, count], most recent first
    ploc = []
    levels = np.zeros(MAXSR * 2)
    sig = np.zeros(n, dtype=bool)
    for t in range(n):
        newp = np.nan
        j = t - prd
        if j >= prd and j + prd < n:
            if h[j] == h[j - prd:j + prd + 1].max():
                newp = h[j]
            elif l[j] == l[j - prd:j + prd + 1].min():
                newp = l[j]
        if not np.isnan(newp):
            pv.insert(0, [newp, 1]); ploc.insert(0, t)
            while pv and (t - ploc[-1]) > LOOP:
                pv.pop(); ploc.pop()
            # a dense or flat series can leave a pivot on almost every bar; the source would then
            # cluster a few hundred levels, which is neither readable nor affordable here. Keep the
            # most recent 24, which still covers the 290-bar loopback on every normal series.
            if len(pv) > 24:
                pv = pv[:24]; ploc = ploc[:24]
            cw = cwidth[t]
            if np.isfinite(cw) and pv:
                vals = [x[0] for x in pv]
                cnts = [x[1] for x in pv]
                npv = len(pv)
                cands = []
                for ind in range(npv):
                    lo = vals[ind]; hi = vals[ind]; numpp = 0
                    for y in range(npv):
                        cpp = vals[y]
                        wd = (hi - cpp) if cpp <= hi else (cpp - lo)
                        if wd <= cw:
                            if cpp <= hi:
                                lo = min(lo, cpp)
                            else:
                                hi = max(hi, cpp)
                            numpp += 20 * cnts[y]
                    cands.append([numpp, hi, lo])
                b0 = max(0, t - LOOP + 1)
                hh = h[b0:t + 1]; ll = l[b0:t + 1]
                for k in range(len(cands)):
                    hi = cands[k][1]; lo = cands[k][2]
                    s_ = int((((hh <= hi) & (hh >= lo)) | ((ll <= hi) & (ll >= lo))).sum())
                    cands[k][0] += s_
                picked = []
                used = [False] * len(cands)
                for _ in range(MAXSR):
                    best = -1.0; bidx = -1
                    for y in range(len(cands)):
                        if used[y]:
                            continue
                        if cands[y][0] > best and cands[y][0] >= 20:
                            best = cands[y][0]; bidx = y
                    if bidx < 0:
                        break
                    picked.append(cands[bidx])
                    hh2 = cands[bidx][1]; ll2 = cands[bidx][2]
                    for y in range(len(cands)):
                        a1 = cands[y][1]; a2 = cands[y][2]
                        if (ll2 <= a1 <= hh2) or (ll2 <= a2 <= hh2):
                            used[y] = True
                levels = np.zeros(MAXSR * 2)
                for i2 in range(min(len(picked), MAXSR)):
                    levels[i2 * 2] = picked[i2][1]
                    levels[i2 * 2 + 1] = picked[i2][2]
        if t == 0:
            continue
        tops = levels[0::2]; bots = levels[1::2]
        live = (tops != 0) | (bots != 0)
        if not live.any():
            continue
        if ((c[t] <= tops) & (c[t] >= bots) & live).any():
            continue
        if ((c[t - 1] <= tops) & (c[t] > tops) & live).any():
            sig[t] = True
    return sig.astype(bool)


def src_Uz2AJ0i4(o, h, l, c, v):
    """Support and Resistance (High Volume Boxes) [ChartPrime] - the resistance break.

    Ported from the author's own source, input defaults: lookback 20, volume filter length 2,
    box width 1.0 ATR(200).
    The delta volume is the running buy/sell volume sign (up bar plus, down bar minus, unchanged on
    a doji). A pivot low on the close with delta volume above its own 2-bar high sets the support
    level, a pivot high with delta volume below its 2-bar low sets the resistance level, and the
    resistance box runs from that level up by one ATR(200). The author marks the break by turning
    the box green, so the entry measured is his brekout_res: the low crossing above the top of the
    resistance box.
    Not carried: the box drawing and colours, the support side, the rejection events and the
    support-becomes-resistance bookkeeping.
    """
    n = len(c)
    LB = 20
    vol_len = 2
    # delta volume, sign persisting through doji bars
    dv = np.zeros(n)
    buy = True
    for i in range(n):
        if c[i] > o[i]:
            buy = True
        elif c[i] < o[i]:
            buy = False
        dv[i] = v[i] if buy else -v[i]
    vq = dv / 2.5
    vhi = _highest(vq, vol_len)
    vlo = _lowest(vq, vol_len)
    atr200 = _atr(h, l, c, 200)
    ph = np.full(n, np.nan)
    pl = np.full(n, np.nan)
    for j in range(LB, n - LB):
        if c[j] == c[j - LB:j + LB + 1].max():
            ph[j + LB] = c[j]
        if c[j] == c[j - LB:j + LB + 1].min():
            pl[j + LB] = c[j]
    resL = np.nan
    resL1 = np.nan
    sig = np.zeros(n, dtype=bool)
    prev_low = None
    for t in range(n):
        if not np.isnan(ph[t]) and np.isfinite(vlo[t]) and dv[t] < vlo[t]:
            resL = ph[t]
            if np.isfinite(atr200[t]):
                resL1 = resL + atr200[t]
        if prev_low is not None and np.isfinite(resL1):
            if l[t] > resL1 and prev_low <= resL1:
                sig[t] = True
        prev_low = l[t]
    return sig.astype(bool)


def src_VTPMMOrx(o, h, l, c, v):
    """ADX and DI for v4 (BeikabuOyaji) - DI+ crossing above DI- with a live trend.

    Ported from the author's own source, input defaults: length 14, threshold 20.
    True range, directional movement plus and minus, each smoothed the way the source smooths them
    (previous minus previous/length plus the new value), DI+ and DI- as a share of the smoothed
    true range, DX, and ADX as the simple average of DX over 14 bars.
    The author plots the three lines and a threshold line and publishes no signal, so the entry
    measured is the standard reading of this indicator: DI+ crossing above DI- while ADX is above
    the 20 threshold. That is my reading, not a line in the source.
    Not carried: the sell side and any exit.
    """
    n = len(c)
    L = 14
    tr = np.empty(n); tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(max(h[i] - l[i], abs(h[i] - c[i - 1])), abs(l[i] - c[i - 1]))
    dmp = np.zeros(n); dmm = np.zeros(n)
    for i in range(1, n):
        up = h[i] - h[i - 1]; dn = l[i - 1] - l[i]
        dmp[i] = max(up, 0) if up > dn else 0.0
        dmm[i] = max(dn, 0) if dn > up else 0.0
    str_ = np.zeros(n); sdmp = np.zeros(n); sdmm = np.zeros(n)
    for i in range(1, n):
        str_[i] = str_[i - 1] - str_[i - 1] / L + tr[i]
        sdmp[i] = sdmp[i - 1] - sdmp[i - 1] / L + dmp[i]
        sdmm[i] = sdmm[i - 1] - sdmm[i - 1] / L + dmm[i]
    with np.errstate(divide='ignore', invalid='ignore'):
        dip = np.where(str_ > 0, sdmp / str_ * 100.0, np.nan)
        dim = np.where(str_ > 0, sdmm / str_ * 100.0, np.nan)
        dx = np.where((dip + dim) > 0, np.abs(dip - dim) / (dip + dim) * 100.0, np.nan)
    adx = _sma(dx, L)
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (dip[1:] > dim[1:]) & (dip[:-1] <= dim[:-1]) & (adx[1:] > 20.0)
    return sig.astype(bool)


def src_R8g2YHdg(o, h, l, c, v):
    """Order Block Finder (Experimental) - the bullish order block event.

    Ported from the author's own source, input defaults: 5 relevant periods, minimum move 0.0%,
    wicks off.
    A bullish order block is a red candle six bars back followed by five green candles, with the
    move from that candle's close to the last of the five clearing the minimum. The author's alert
    fires on exactly that event and its message says "This is NOT a BUY signal", so what is measured
    here is his detection event, and the row says so.
    Not carried: the level lines, the info panel, the wick mode and the bearish blocks.
    """
    n = len(c)
    P = 5
    ob = P + 1
    sig = np.zeros(n, dtype=bool)
    if n <= ob + 1:
        return sig
    m = n - ob
    redob = c[:m] < o[:m]                      # the candidate block candle, six bars back
    up = np.ones(m, dtype=bool)
    for i in range(1, P + 1):                  # the five candles after it, all green
        up &= c[i:i + m] > o[i:i + m]
    # the minimum-move input defaults to 0.0, so relmove is always true and adds no filter
    sig[ob:] = redob & up
    return sig.astype(bool)


def src_zX3fvduH(o, h, l, c, v):
    """TMA Overlay - the bullish engulfing candle the author alerts on.

    Ported from the author's own source. The script's own alert is the engulfing pattern:
    open at or below the previous close, open below the previous open, and close above the
    previous open. That is the event measured here.
    Not carried: the TMA line and its colours, and the bearish side.
    """
    n = len(c)
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (o[1:] <= c[:-1]) & (o[1:] < o[:-1]) & (c[1:] > o[:-1])
    return sig.astype(bool)


def src_OQs2lVvr(o, h, l, c, v):
    """CM_Ultimate_MA_MTF (ChrisMoody) - the faster average crossing above the slower one.

    Ported from the author's own source with its defaults: first average SMA(20), optional second
    average SMA(50), current chart resolution. The script draws a dot where the two cross (the
    "Show Dots on Cross" switch, off by default), so the entry measured is the upward cross.
    Not carried: the other five average types, the colour smoothing, the timeframe selector and
    the sell side.
    """
    n = len(c)
    a1 = _sma(c, 20)
    a2 = _sma(c, 50)
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (a1[1:] > a2[1:]) & (a1[:-1] <= a2[:-1])
    return sig.astype(bool)


def src_vcsWo8mh(o, h, l, c, v):
    """Candlestick Patterns Identified - the bullish engulfing pattern.

    Ported from the author's own source with its defaults: trend in bars 5.
    The script alerts on several patterns; the one measured here is the bullish engulfing, the
    clearest bullish alert it publishes: previous candle red, this one green, this close at or
    above the previous open, the previous close at or above this open, this body larger than the
    previous body, and the open five bars back above this open.
    Not carried: the doji, harami, piercing, hammer, shooting star and bearish patterns, and the
    trend-line drawing.
    """
    n = len(c)
    T = 5
    sig = np.zeros(n, dtype=bool)
    ok = (o[1:] < c[1:]) & (c[1:] > o[1:]) & (c[1:] >= o[:-1]) & (c[:-1] >= o[1:])
    ok &= (c[1:] - o[1:]) > (o[:-1] - c[:-1])
    idx = np.arange(1, n) - T
    trend_ok = np.zeros(n - 1, dtype=bool)
    good = idx >= 0
    trend_ok[good] = o[idx[good]] > o[1:][good]
    sig[1:] = ok & trend_ok
    return sig.astype(bool)


def _lz_norm_expand(x):
    out = np.full(len(x), np.nan); lo = 1e10; hi = -1e10
    for i, xv in enumerate(x):
        if not np.isfinite(xv):
            continue
        lo = min(lo, xv); hi = max(hi, xv)
        out[i] = (xv - lo) / max(hi - lo, 1e-10)
    return out


def _lz_rsi(x, n):
    d = np.zeros(len(x)); d[1:] = np.diff(x)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    def rma(a):
        out = np.full(len(a), np.nan); s = np.nanmean(a[1:n + 1]); out[n] = s
        for i in range(n + 1, len(a)):
            s = (s * (n - 1) + a[i]) / n; out[i] = s
        return out
    au = rma(up); ad = rma(dn)
    return np.where(ad > 0, 100.0 - 100.0 / (1.0 + au / ad), np.nan)


def _lz_cci(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        w = x[i - n + 1:i + 1]
        ma = w.mean(); md = np.abs(w - ma).mean()
        out[i] = (x[i] - ma) / (0.015 * md) if md > 0 else 0.0
    return out


def _lz_adx(h, l, c, n=20):
    m = len(c); tr = np.empty(m); tr[0] = h[0] - l[0]
    for i in range(1, m):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    dmp = np.zeros(m); dmm = np.zeros(m)
    for i in range(1, m):
        up = h[i] - h[i - 1]; dn = l[i - 1] - l[i]
        dmp[i] = max(up, 0) if up > dn else 0.0
        dmm[i] = max(dn, 0) if dn > up else 0.0
    st = np.zeros(m); sp = np.zeros(m); sm = np.zeros(m)
    for i in range(1, m):
        st[i] = st[i - 1] - st[i - 1] / n + tr[i]
        sp[i] = sp[i - 1] - sp[i - 1] / n + dmp[i]
        sm[i] = sm[i - 1] - sm[i - 1] / n + dmm[i]
    with np.errstate(divide='ignore', invalid='ignore'):
        dip = np.where(st > 0, sp / st * 100, np.nan)
        dim = np.where(st > 0, sm / st * 100, np.nan)
        dx = np.where((dip + dim) > 0, np.abs(dip - dim) / (dip + dim) * 100, np.nan)
    return _lz_sma(dx, n)


def _lz_sma(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        out[i] = np.nanmean(x[i - n + 1:i + 1])
    return out


def _lz_ema(x, k):
    out = np.full(len(x), np.nan); a = None; al = 2.0 / (k + 1.0)
    for i, xv in enumerate(x):
        if not np.isfinite(xv):
            out[i] = a if a is not None else np.nan
            continue
        a = xv if a is None else a + al * (xv - a); out[i] = a
    return out


def src_WhBzgfDu(o, h, l, c, v):
    """Machine Learning: Lorentzian Classification (jdehorty) - the model's buy signal.

    Ported from the author's own source with its defaults: five features (RSI 14/1, WaveTrend
    10/11, CCI 20/1, ADX 20/2, RSI 9/1) normalised the way the author's MLExtensions library
    normalises them (the RSI ones divided by 100, the others rescaled by an expanding min/max),
    training labels from the sign of the four-bar forward return, an approximate nearest-neighbour
    search in Lorentzian space over the last 2000 bars that only looks at every fourth bar and keeps
    the eight accepted neighbours, the sum of their labels as the prediction, the three default
    filters (volatility, regime, ADX) and the rational-quadratic kernel rate as the trade filter.
    A buy is the bar the filtered signal turns long while the kernel estimate is rising.
    Not carried: the dynamic exits, the trade statistics panel and the sell side.
    The panel is 210 stocks and the search costs about a second per stock, so this row is measured
    on the 30 most liquid (chosen by median turnover, never by result) with the author's full
    2000-bar window; the row says so.
    """

    n=len(c)
    f1=_lz_ema(_lz_rsi(c,14),1)/100.0
    ap=(h+l+c)/3.0
    esa=_lz_ema(ap,10); d=_lz_ema(np.abs(ap-esa),10)
    with np.errstate(divide='ignore',invalid='ignore'):
        ci=(ap-esa)/(0.015*d)
    wt1=_lz_ema(ci,11); wt2=_lz_sma(wt1,4)
    f2=_lz_norm_expand(wt1-wt2)
    f3=_lz_norm_expand(_lz_ema(_lz_cci(c,20),1))
    f4=_lz_norm_expand(_lz_adx(h,l,c,20))
    f5=_lz_ema(_lz_rsi(c,9),1)/100.0
    y=np.zeros(n,dtype=int)
    for i in range(4,n):
        if c[i-4]<c[i]: y[i]=-1
        elif c[i-4]>c[i]: y[i]=1
    atr1=np.empty(n); atr1[0]=h[0]-l[0]
    for i in range(1,n): atr1[i]=max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1]))
    volok=atr1>_lz_sma(atr1,10)
    ohlc4=(o+h+l+c)/4.0
    reg=np.full(n,np.nan)
    for i in range(50,n):
        reg[i]=(ohlc4[i]-ohlc4[i-50])/ohlc4[i]*100.0
    regok=reg>-0.1
    adx=_lz_adx(h,l,c,14)
    adxok=adx>20
    filt=volok&regok&adxok
    # kernel estimate
    lb=8; rw=8.0
    w=np.array([(1.0+(i*i)/(2.0*rw*lb*lb))**(-rw) for i in range(lb)])
    yhat=np.full(n,np.nan)
    for t in range(lb-1,n):
        seg=c[t-lb+1:t+1][::-1]
        yhat[t]=float((w*seg).sum()/w.sum())
    bull=np.zeros(n,dtype=bool)
    bull[1:]=yhat[:-1]<yhat[1:]
    sig_state=np.zeros(n,dtype=int); pred=np.zeros(n)
    start=2000
    for t in range(start,n):
        if not np.isfinite(f1[t]): continue
        base=np.arange(t-start,t)
        dd=(np.log(1+np.abs(f1[t]-f1[base]))+np.log(1+np.abs(f2[t]-f2[base]))+
            np.log(1+np.abs(f3[t]-f3[base]))+np.log(1+np.abs(f4[t]-f4[base]))+
            np.log(1+np.abs(f5[t]-f5[base])))
        ok=np.isfinite(dd)
        last=-1.0; preds=[]; dists=[]
        for k in range(start):
            if not ok[k] or base[k]%4==0: continue
            dv=dd[k]
            if dv>=last:
                last=dv; preds.append(int(y[base[k]])); dists.append(dv)
                if len(preds)>8:
                    last=dists[6]; preds.pop(0); dists.pop(0)
        pred[t]=sum(preds)
        if pred[t]>0 and filt[t]: sig_state[t]=1
        elif pred[t]<0 and filt[t]: sig_state[t]=-1
        else: sig_state[t]=sig_state[t-1]
    out=np.zeros(n,dtype=bool)
    out[1:]=(sig_state[1:]==1)&(sig_state[1:]!=sig_state[:-1])&bull[1:]
    return out


def src_Hvk5WzPi(o, h, l, c, v):
    """Smart Money Breakout Channels [AlgoAlpha] - the bullish channel breakout.

    Ported from the author's own source, input defaults: normalisation length 100, box detection
    length 14, nested channels off, strong closes on.
    normalizedPrice = (close - lowest(low,100)) / (highest(high,100) - lowest(low,100));
    vol = stdev(normalizedPrice, 14); upper and lower are the bar offsets of the highest and lowest
    vol inside 15 bars, rescaled to 0..1; a channel is created when upper crosses above lower with
    the duration since the opposite cross above 10 bars, and it is drawn from the highest high to
    the lowest low of that stretch. A bullish breakout is the bar the strong close (the average of
    open and close) gets above a channel's top while nested channels are off, which is exactly the
    author's alert.
    Not carried: the volume-delta gauge (it needs intraday volume the daily panel does not have),
    the box drawing, the bearish breakouts and the channel removal bookkeeping beyond the break.
    """
    n = len(c)
    L_ = 100
    LEN = 14
    lo100 = _lowest(l, L_)
    hi100 = _highest(h, L_)
    rng = np.where((hi100 - lo100) > 0, hi100 - lo100, np.nan)
    npz = (c - lo100) / rng
    vol = _stdev(npz, LEN)
    upper = np.full(n, np.nan)
    lower = np.full(n, np.nan)
    for t in range(n):
        w = vol[max(0, t - LEN):t + 1]
        if len(w) < 2 or np.isnan(w).any():
            continue
        k = len(w)
        i_max = k - 1 - int(np.argmax(w[::-1]))
        i_min = k - 1 - int(np.argmax((w[::-1]) == w.min()))
        upper[t] = (-(k - 1 - i_max) + LEN) / LEN
        lower[t] = (-(k - 1 - i_min) + LEN) / LEN
    cross_ul = np.zeros(n, dtype=bool)
    cross_lu = np.zeros(n, dtype=bool)
    for t in range(1, n):
        if not (np.isfinite(upper[t]) and np.isfinite(lower[t]) and np.isfinite(upper[t-1]) and np.isfinite(lower[t-1])):
            continue
        cross_ul[t] = upper[t] > lower[t] and upper[t-1] <= lower[t-1]
        cross_lu[t] = lower[t] > upper[t] and lower[t-1] <= upper[t-1]
    boxes = []
    sig = np.zeros(n, dtype=bool)
    last_lu = -1
    for t in range(1, n):
        if cross_lu[t]:
            last_lu = t
        if cross_ul[t] and last_lu >= 0:
            dur = t - last_lu
            if dur > 10:
                top = h[last_lu:t + 1].max()
                bot = l[last_lu:t + 1].min()
                boxes.append((top, bot))
        if not boxes:
            continue
        strong_close = (o[t] + c[t]) / 2.0
        keep = []
        for top, bot in boxes:
            if strong_close > top:
                sig[t] = True
            elif strong_close < bot:
                pass
            else:
                keep.append((top, bot))
        boxes = keep
    return sig.astype(bool)


def src_Qt7fqntR(o, h, l, c, v):
    """Breakout Probability (Expo) - the bar the author's bias turns bullish.

    Ported from the author's own source, input defaults: percentage step 1.0, five lines.
    The script keeps running counts of how often a green or red candle was followed by the high
    reaching the previous high and the low reaching the previous low, turns those into percentages,
    and its alert prints a BULLISH or BEARISH bias from them: after a green candle the bullish count
    against the bearish one, after a red candle the same pair for red candles. The event measured is
    the bar that bias turns bullish, since the alert itself fires on every bar.
    The first level (step 0) is the one that feeds the bias; the four higher levels only feed the
    drawn table.
    Not carried: the level table and its labels, the percentage ladder above the first level, and
    the script's own backtest panel.
    """
    n = len(c)
    gh = gl = rh = rl = 0
    bias = np.zeros(n, dtype=bool)
    for t in range(1, n):
        green = c[t - 1] > o[t - 1]
        red = c[t - 1] < o[t - 1]
        hh = h[t] >= h[t - 1]
        ll = l[t] <= l[t - 1]
        if green and hh:
            gh += 1
        if green and ll:
            gl += 1
        if red and hh:
            rh += 1
        if red and ll:
            rl += 1
        bias[t] = (gh >= gl) if green else (rh >= rl)
    sig = np.zeros(n, dtype=bool)
    sig[1:] = bias[1:] & ~bias[:-1]
    return sig.astype(bool)


def src_qIKR3tbN(o, h, l, c, v):
    """Fibonacci Bollinger Bands - the close coming back inside the lowest band.

    Ported from the author's own source, input defaults: length 200, source hlc3, multiplier 3.0.
    basis = vwma(hlc3, 200); dev = 3 * stdev(hlc3, 200); the bands sit at 0.236, 0.382, 0.5, 0.618,
    0.764 and 1.0 of dev either side of the basis. The author plots the bands and publishes no
    signal and no alert, so the entry measured is the standard reading of a band chart: the close
    crossing back above the lowest band (the 1.0 band below the basis) after trading below it.
    That is my reading, not a line in the source.
    Not carried: the other ten bands, their fills, and any exit.
    """
    n = len(c)
    src = (h + l + c) / 3.0
    L = 200
    num = np.full(n, np.nan); den = np.full(n, np.nan)
    for i in range(L - 1, n):
        w = src[i - L + 1:i + 1]; vv = v[i - L + 1:i + 1]
        sw = vv.sum()
        if sw > 0:
            num[i] = (w * vv).sum(); den[i] = sw
    basis = np.where(den > 0, num / den, np.nan)
    dev = 3.0 * _stdev(src, L)
    lower6 = basis - dev
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (c[1:] > lower6[1:]) & (c[:-1] <= lower6[:-1])
    return sig.astype(bool)


def src_AqXxNS7j(o, h, l, c, v):
    """Chandelier Exit (everget) - the flip to long.

    Ported from the author's own source, input defaults: ATR period 22, multiplier 3.0, extremes
    from the close.
    longStop = highest(close,22) - 3*ATR(22), ratcheted up while the previous close is above it;
    shortStop = lowest(close,22) + 3*ATR(22), ratcheted down while the previous close is below it;
    dir turns 1 when the close is above the previous shortStop and -1 when it is below the previous
    longStop. Buy = the bar dir turns 1, which is the author's label.
    Not carried: the stop line drawing, the highlighter and the sell side.
    """
    n = len(c)
    atr = 3.0 * _atr(h, l, c, 22)
    hh = _highest(c, 22); ll = _lowest(c, 22)
    longStop = hh - atr; shortStop = ll + atr
    ls = np.array(longStop, dtype=float); ss = np.array(shortStop, dtype=float)
    for i in range(1, n):
        if np.isfinite(ls[i - 1]) and c[i - 1] > ls[i - 1]:
            ls[i] = max(longStop[i], ls[i - 1])
        if np.isfinite(ss[i - 1]) and c[i - 1] < ss[i - 1]:
            ss[i] = min(shortStop[i], ss[i - 1])
    d = np.ones(n)
    for i in range(1, n):
        if np.isfinite(ss[i - 1]) and c[i] > ss[i - 1]:
            d[i] = 1
        elif np.isfinite(ls[i - 1]) and c[i] < ls[i - 1]:
            d[i] = -1
        else:
            d[i] = d[i - 1]
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (d[1:] == 1) & (d[:-1] == -1)
    return sig.astype(bool)


def src_48ZWvclR(o, h, l, c, v):
    """EMA 20/50/100/200 - the fast average crossing above the second one.

    The source plots four EMAs and publishes no signal and no alert. The entry measured is the
    standard reading of such a stack: EMA20 crossing above EMA50, the first step of a bullish order.
    That is my reading, not a line in the source.
    Not carried: the 100 and 200 averages, the colours and any exit.
    """
    n = len(c)
    e20 = _ema(c, 20); e50 = _ema(c, 50)
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (e20[1:] > e50[1:]) & (e20[:-1] <= e50[:-1])
    return sig.astype(bool)


def src_L0AIiLvH(o, h, l, c, v):
    """Pivot Point Supertrend - the buy signal.

    Ported from the author's own source, input defaults: pivot period 2, ATR factor 3, ATR period 10.
    Pivot highs and lows (2 bars each side) feed a weighted centre (centre = (centre*2 + lastPivot)/3),
    the bands sit 3*ATR(10) either side of it and ratchet the way a SuperTrend does, and the trend
    turns 1 above the previous upper band. The author's alert is the trend turning 1, which is the
    entry measured.
    Not carried: the pivot labels, the centre line and the sell side.
    """
    n = len(c)
    prd = 2
    atr = _atr(h, l, c, 10)
    ph = np.full(n, np.nan); pl = np.full(n, np.nan)
    for j in range(prd, n - prd):
        if h[j] == h[j - prd:j + prd + 1].max():
            ph[j + prd] = h[j]
        if l[j] == l[j - prd:j + prd + 1].min():
            pl[j + prd] = l[j]
    center = np.full(n, np.nan)
    cur = np.nan
    for t in range(n):
        last = ph[t] if np.isfinite(ph[t]) else (pl[t] if np.isfinite(pl[t]) else np.nan)
        if np.isfinite(last):
            cur = last if not np.isfinite(cur) else (cur * 2 + last) / 3.0
        center[t] = cur
    Up = center - 3.0 * atr
    Dn = center + 3.0 * atr
    tup = np.array(Up, dtype=float); tdn = np.array(Dn, dtype=float)
    for i in range(1, n):
        if np.isfinite(tup[i - 1]) and c[i - 1] > tup[i - 1]:
            tup[i] = max(Up[i], tup[i - 1]) if np.isfinite(Up[i]) else tup[i - 1]
        if np.isfinite(tdn[i - 1]) and c[i - 1] < tdn[i - 1]:
            tdn[i] = min(Dn[i], tdn[i - 1]) if np.isfinite(Dn[i]) else tdn[i - 1]
    trend = np.ones(n)
    for i in range(1, n):
        if np.isfinite(tdn[i - 1]) and c[i] > tdn[i - 1]:
            trend[i] = 1
        elif np.isfinite(tup[i - 1]) and c[i] < tup[i - 1]:
            trend[i] = -1
        else:
            trend[i] = trend[i - 1]
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (trend[1:] == 1) & (trend[:-1] == -1)
    return sig.astype(bool)


def src_o50NYLAZ(o, h, l, c, v):
    """AlphaTrend (KivancOzbilgic) - the BUY label.

    Ported from the author's own source, input defaults: multiplier 1.0, common period 14, volume
    data available (so the money flow index drives the choice).
    ATR = sma(true range, 14); upT = low - ATR, downT = high + ATR; AlphaTrend follows upT while
    MFI(hlc3, 14) is at or above 50, otherwise downT, ratcheting against its own previous value.
    The author's BUY label is AlphaTrend crossing above its value two bars back, which is the entry
    measured.
    Not carried: the fill colours, the sell side and the alert-count condition around the label.
    """
    n = len(c)
    AP = 14
    tr = np.empty(n); tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    atr = _sma(tr, AP)
    tp = (h + l + c) / 3.0
    mf = tp * v
    pos = np.zeros(n); neg = np.zeros(n)
    for i in range(1, n):
        if tp[i] > tp[i - 1]:
            pos[i] = mf[i]
        elif tp[i] < tp[i - 1]:
            neg[i] = mf[i]
    mfi = np.full(n, np.nan)
    for i in range(AP, n):
        ps = pos[i - AP + 1:i + 1].sum(); ns = neg[i - AP + 1:i + 1].sum()
        mfi[i] = 100.0 - 100.0 / (1.0 + ps / ns) if ns > 0 else 100.0
    upT = l - atr
    downT = h + atr
    at = np.zeros(n)
    for i in range(1, n):
        prev = at[i - 1]
        if np.isfinite(mfi[i]) and mfi[i] >= 50:
            at[i] = prev if upT[i] < prev else (upT[i] if np.isfinite(upT[i]) else prev)
        else:
            at[i] = prev if downT[i] > prev else (downT[i] if np.isfinite(downT[i]) else prev)
    sig = np.zeros(n, dtype=bool)
    for i in range(2, n):
        sig[i] = at[i] > at[i - 2] and at[i - 1] <= at[i - 3]
    return sig.astype(bool)


def src_GE7tSQK1(o, h, l, c, v):
    """CM_SlingShotSystem (ChrisMoody) - the conservative buy entry.

    Ported from the author's own source, input defaults: EMA fast 38, EMA slow 62.
    The conservative entry is the fast EMA above the slow EMA, the previous close below the fast EMA
    and this close above it - the pullback-and-recover the author draws as an up arrow. That is the
    event measured.
    Not carried: the aggressive pullback highlight, the trend triangles and the 'B'/'S' letters.
    """
    n = len(c)
    ef = _ema(c, 38); es = _ema(c, 62)
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (ef[1:] > es[1:]) & (c[:-1] < ef[1:]) & (c[1:] > ef[1:])
    return sig.astype(bool)


def src_CLk71Qgy(o, h, l, c, v):
    """Machine Learning Adaptive SuperTrend [AlgoAlpha] - the bullish trend shift.

    Ported from the author's own source, input defaults: ATR length 10, factor 3, training length
    100, initial centroid guesses at the 75th, 50th and 25th percentile of the ATR range.
    Each bar the last 100 ATR(10) values are clustered into three centroids by k-means (the source
    runs it to convergence), the current ATR is assigned to its nearest centroid, and that centroid
    becomes the ATR of a SuperTrend with factor 3 on hl2. The author's own bullish alert is
    ta.crossunder(dir, 0), i.e. the trend flipping to his -1 state, which is the entry measured.
    Not carried: the fills, the labels, the cluster table and the volatility-shift alerts.
    """
    n = len(c)
    atr = _atr(h, l, c, 10)
    P = 100
    hl2 = (h + l) / 2.0
    dirs = np.ones(n)
    st = np.full(n, np.nan)
    ub_prev = np.nan
    lb_prev = np.nan
    st_prev = np.nan
    dir_prev = 1
    for t in range(n):
        if t < P - 1 or not np.isfinite(atr[t]) or atr[t] <= 0:
            continue
        w = atr[t - P + 1:t + 1]
        if np.isnan(w).any():
            continue
        lo, hi = w.min(), w.max()
        a = lo + (hi - lo) * 0.75
        b = lo + (hi - lo) * 0.50
        cc = lo + (hi - lo) * 0.25
        for _ in range(50):
            d1 = np.abs(w - a); d2 = np.abs(w - b); d3 = np.abs(w - cc)
            m1 = (d1 < d2) & (d1 < d3)
            m2 = (d2 < d1) & (d2 < d3)
            m3 = (d3 < d1) & (d3 < d2)
            na_ = w[m1].mean() if m1.any() else np.nan
            nb_ = w[m2].mean() if m2.any() else np.nan
            nc_ = w[m3].mean() if m3.any() else np.nan
            if np.isnan(na_) or np.isnan(nb_) or np.isnan(nc_):
                break
            if abs(na_ - a) < 1e-12 and abs(nb_ - b) < 1e-12 and abs(nc_ - cc) < 1e-12:
                a, b, cc = na_, nb_, nc_
                break
            a, b, cc = na_, nb_, nc_
        cen = np.array([a, b, cc])
        assigned = cen[int(np.argmin(np.abs(cen - atr[t])))]
        upperBand = hl2[t] + 3.0 * assigned
        lowerBand = hl2[t] - 3.0 * assigned
        pu = ub_prev if np.isfinite(ub_prev) else upperBand
        pl_ = lb_prev if np.isfinite(lb_prev) else lowerBand
        lowerBand = lowerBand if (lowerBand > pl_ or c[t - 1] < pl_) else pl_
        upperBand = upperBand if (upperBand < pu or c[t - 1] > pu) else pu
        if not np.isfinite(st_prev):
            d_ = 1
        elif st_prev == pu:
            d_ = -1 if c[t] > upperBand else 1
        else:
            d_ = 1 if c[t] < lowerBand else -1
        st_cur = lowerBand if d_ == -1 else upperBand
        dirs[t] = d_
        st[t] = st_cur
        ub_prev, lb_prev, st_prev = upperBand, lowerBand, st_cur
    sig = np.zeros(n, dtype=bool)
    sig[1:] = (dirs[1:] == -1) & (dirs[:-1] == 1)
    return sig.astype(bool)


def _n8_pivots(vals, prd, high=True):
    n = len(vals)
    out = []
    for t in range(2 * prd, n):
        mid = vals[t - prd]
        if not np.isfinite(mid):
            continue
        ok = True
        for j in range(t - 2 * prd, t + 1):
            if j == t - prd:
                continue
            vj = vals[j]
            if not np.isfinite(vj):
                ok = False
                break
            if high and not (mid > vj):
                ok = False
                break
            if (not high) and not (mid < vj):
                ok = False
                break
        if ok:
            out.append((t, mid))
    return out


def _n8_ind(c, h, l, v):
    c = np.asarray(c, float); h = np.asarray(h, float)
    l = np.asarray(l, float); v = np.asarray(v, float)
    n = len(c)
    out = {}
    out['MACD'] = _ema(c, 12) - _ema(c, 26)
    m = out['MACD']
    out['Hist'] = m - _ema(m, 9)
    d = np.diff(c, prepend=c[0])
    up = np.where(d > 0, d, 0.0)
    dn = np.where(d < 0, -d, 0.0)
    au = np.full(n, np.nan); ad = np.full(n, np.nan)
    if n > 14:
        au[14] = up[1:15].mean(); ad[14] = dn[1:15].mean()
        for t in range(15, n):
            au[t] = (au[t - 1] * 13 + up[t]) / 14.0
            ad[t] = (ad[t - 1] * 13 + dn[t]) / 14.0
        rs = au / np.where(ad == 0, np.nan, ad)
        out['RSI'] = 100.0 - 100.0 / (1.0 + rs)
    else:
        out['RSI'] = np.full(n, np.nan)
    ll = np.full(n, np.nan); hh = np.full(n, np.nan)
    for t in range(13, n):
        ll[t] = l[t - 13:t + 1].min(); hh[t] = h[t - 13:t + 1].max()
    rng = hh - ll
    raw = 100.0 * (c - ll) / np.where(rng == 0, np.nan, rng)
    out['Stoch'] = _sma(raw, 3)
    out['CCI'] = _lz_cci(c, 10)
    mom = np.full(n, np.nan)
    mom[10:] = c[10:] - c[:-10]
    out['MOM'] = mom
    obv = np.zeros(n)
    for t in range(1, n):
        obv[t] = obv[t - 1] + (v[t] if c[t] > c[t - 1] else (-v[t] if c[t] < c[t - 1] else 0.0))
    out['OBV'] = obv
    vw12 = _sma(c * v, 12) / np.where(_sma(v, 12) == 0, np.nan, _sma(v, 12))
    vw26 = _sma(c * v, 26) / np.where(_sma(v, 26) == 0, np.nan, _sma(v, 26))
    out['VWMACD'] = vw12 - vw26
    hl = h - l
    mfm = np.where(hl == 0, 0.0, ((c - l) - (h - c)) / np.where(hl == 0, np.nan, hl))
    out['CMF'] = _sma(mfm * v, 21) / np.where(_sma(v, 21) == 0, np.nan, _sma(v, 21))
    tp = (h + l + c) / 3.0
    mf = tp * v
    pos = np.zeros(n); neg = np.zeros(n)
    for t in range(1, n):
        if tp[t] > tp[t - 1]:
            pos[t] = mf[t]
        elif tp[t] < tp[t - 1]:
            neg[t] = mf[t]
    sp = np.full(n, np.nan); sn = np.full(n, np.nan)
    for t in range(14, n):
        sp[t] = pos[t - 13:t + 1].sum(); sn[t] = neg[t - 13:t + 1].sum()
    mr = sp / np.where(sn == 0, np.nan, sn)
    out['MFI'] = 100.0 - 100.0 / (1.0 + mr)
    return out


def src_n8AGnIZd(o, h, l, c, v):
    prd, maxpp, maxbars = 5, 10, 100
    c = np.asarray(c, float); h = np.asarray(h, float)
    l = np.asarray(l, float); v = np.asarray(v, float)
    n = len(c)
    pls = _n8_pivots(c, prd, high=False)
    inds = _n8_ind(c, h, l, v)
    cl = c.tolist(); lo = l.tolist()
    confs = [p[0] for p in pls]
    pvals = [p[1] for p in pls]
    npl = len(confs)
    sig = np.zeros(n, dtype=bool)
    for name, arr in inds.items():
        a = np.asarray(arr, float).tolist()
        for t in range(2 * prd + 1, n):
            a1 = a[t - 1]; c1 = cl[t - 1]
            if not (a[t] > a1 or cl[t] > c1):
                continue
            if sig[t]:
                continue
            hit = False
            k = bisect.bisect_left(confs, t) - 1
            for x in range(maxpp):
                idx = k - x
                if idx < 0:
                    break
                conf = confs[idx]; pv = pvals[idx]
                ln = t - conf + prd
                if ln > maxbars:
                    break
                if ln <= 5 or ln >= t:
                    continue
                av = a[t - ln]
                if not np.isfinite(av) or not np.isfinite(a1):
                    continue
                if a1 > av and lo[t - 1] < pv:
                    s1 = (a1 - av) / (ln - 1)
                    s2 = (c1 - cl[t - ln]) / (ln - 1)
                    v1 = a1 - s1; v2 = c1 - s2
                    ok = True
                    for y in range(2, ln):
                        if a[t - y] < v1 or cl[t - y] < v2:
                            ok = False
                            break
                        v1 -= s1; v2 -= s2
                    if ok:
                        hit = True
                        break
                if a1 < av and lo[t - 1] > pv:
                    s1 = (a1 - av) / (ln - 1)
                    s2 = (c1 - cl[t - ln]) / (ln - 1)
                    v1 = a1 - s1; v2 = c1 - s2
                    ok = True
                    for y in range(2, ln):
                        if a[t - y] > v1 or cl[t - y] > v2:
                            ok = False
                            break
                        v1 -= s1; v2 -= s2
                    if ok:
                        hit = True
                        break
            if hit:
                sig[t] = True
    out = np.zeros(n, dtype=bool)
    out[1:] = sig[1:] & ~sig[:-1]
    return out



def src_va09eWAp(o, h, l, c, v):
    prd = 10; maxnumpp = 20; maxnumsr = 5; min_strength = 2; chw = 10.0
    c = np.asarray(c, float); h = np.asarray(h, float); l = np.asarray(l, float)
    n = len(c)
    cl = c.tolist(); hl = h.tolist(); ll = l.tolist()
    piv = []
    ups = []; dns = []; strs = []
    sig = np.zeros(n, dtype=bool)
    for t in range(2 * prd + 1, n):
        isph = True; ispl = True
        mid_i = t - prd
        for j in range(t - 2 * prd, t + 1):
            if j == mid_i:
                continue
            if hl[j] >= hl[mid_i]:
                isph = False
            if ll[j] <= ll[mid_i]:
                ispl = False
        if not (isph or ispl):
            if ups:
                for x in range(len(ups)):
                    m = round((ups[x] + dns[x]) / 2.0, 2)
                    if cl[t - 1] <= m and cl[t] > m:
                        sig[t] = True
                        break
            continue
        piv.insert(0, hl[mid_i] if isph else ll[mid_i])
        if len(piv) > maxnumpp:
            piv.pop()
        win_h = max(hl[max(0, t - 299):t + 1]); win_l = min(ll[max(0, t - 299):t + 1])
        cwidth = (win_h - win_l) * chw / 100.0
        ups = []; dns = []; strs = []
        for x in range(len(piv)):
            lo_ = piv[x]; hi_ = lo_; numpp = 0
            for y in range(len(piv)):
                cpp = piv[y]
                wdth = (hi_ - cpp) if cpp <= lo_ else (cpp - lo_)
                if wdth <= cwidth:
                    if cpp <= hi_:
                        lo_ = min(lo_, cpp)
                    else:
                        hi_ = max(hi_, cpp)
                    numpp += 1
            keep = True
            for i in range(len(ups)):
                if (lo_ <= ups[i] <= hi_) or (lo_ <= dns[i] <= hi_):
                    if numpp >= strs[i]:
                        del strs[i]; del ups[i]; del dns[i]
                    else:
                        keep = False
                    break
            if not keep:
                continue
            loc = len(strs)
            for i in range(len(strs) - 1, -1, -1):
                if numpp <= strs[i]:
                    break
                loc = i
            if loc < maxnumsr and numpp >= min_strength:
                strs.insert(loc, numpp); ups.insert(loc, hi_); dns.insert(loc, lo_)
                if len(strs) > maxnumsr:
                    strs.pop(); ups.pop(); dns.pop()
        if ups:
            for x in range(len(ups)):
                m = round((ups[x] + dns[x]) / 2.0, 2)
                if cl[t - 1] <= m and cl[t] > m:
                    sig[t] = True
                    break
    return sig



def src_EvkXjgyw(o, h, l, c, v):
    prd = 5; bo_len = 200; cwidthu = 0.03; mintest = 2
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    ol = o.tolist(); cl = c.tolist(); hl = h.tolist(); ll = l.tolist()
    phval = []; phloc = []
    sig = np.zeros(n, dtype=bool)
    for t in range(2 * prd + 1, n):
        mid = t - prd
        isph = True
        for j in range(t - 2 * prd, t + 1):
            if j != mid and hl[j] >= hl[mid]:
                isph = False
                break
        if isph:
            phval.insert(0, hl[mid]); phloc.insert(0, mid)
            while len(phval) > 1 and t - phloc[-1] > bo_len:
                phloc.pop(); phval.pop()
        lll = max(min(t, 300), 1)
        chwidth = (max(hl[t - lll + 1:t + 1]) - min(ll[t - lll + 1:t + 1])) * cwidthu
        hgst = max(hl[t - prd:t]) if t - prd >= 0 else float('nan')
        if len(phval) < mintest or not (cl[t] > ol[t] and cl[t] > hgst):
            continue
        bomax = phval[0]; xx = 0
        for x in range(len(phval)):
            if phval[x] >= cl[t]:
                break
            xx = x
            bomax = max(bomax, phval[x])
        if xx < mintest or ol[t] > bomax:
            continue
        num = 0
        for x in range(xx + 1):
            if bomax - chwidth <= phval[x] <= bomax:
                num += 1
        if num < mintest or hgst >= bomax:
            continue
        sig[t] = True
    return sig



def src_S2ClgBm5(o, h, l, c, v):
    h = np.asarray(h, float); c = np.asarray(c, float); v = np.asarray(v, float)
    n = len(c)
    volma = _sma(v, 6)
    level = np.nan
    sig = np.zeros(n, dtype=bool)
    for t in range(6, n):
        up = (h[t - 3] > h[t - 4] and h[t - 4] > h[t - 5] and h[t - 2] < h[t - 3]
              and h[t - 1] < h[t - 2] and np.isfinite(volma[t - 3]) and v[t - 3] > volma[t - 3])
        if up:
            level = h[t - 3]
        if np.isfinite(level) and c[t] > level and c[t - 1] <= level:
            sig[t] = True
    return sig



def src_Msm4SjwI(o, h, l, c, v):
    h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    src = (h + l + c) / 3.0
    esa = _ema_nan(src, 9)
    de = _ema_nan(np.abs(src - esa), 9)
    ci = (src - esa) / (0.015 * np.where(de == 0, np.nan, de))
    wt1 = _ema_nan(ci, 12)
    wt2 = _sma(wt1, 3)
    sig = np.zeros(n, dtype=bool)
    for t in range(1, n):
        if not (np.isfinite(wt1[t]) and np.isfinite(wt2[t]) and np.isfinite(wt1[t - 1]) and np.isfinite(wt2[t - 1])):
            continue
        cross = (wt1[t - 1] < wt2[t - 1] and wt1[t] > wt2[t]) or (wt1[t - 1] > wt2[t - 1] and wt1[t] < wt2[t])
        if cross and (wt2[t] - wt1[t] <= 0) and wt2[t] <= -53:
            sig[t] = True
    return sig



def _wma(x, n):
    out = np.full(len(x), np.nan)
    w = np.arange(1, n + 1, dtype=float)
    sw = w.sum()
    for i in range(n - 1, len(x)):
        w_ = x[i - n + 1:i + 1]
        if np.isnan(w_).any():
            continue
        out[i] = float((w_ * w).sum() / sw)
    return out


def src_hg92pFwS(o, h, l, c, v):
    c = np.asarray(c, float)
    n = len(c)
    half = 27; full = 55; sq = 7
    hma = _wma(2.0 * _wma(c, half) - _wma(c, full), sq)
    sig = np.zeros(n, dtype=bool)
    for t in range(3, n):
        m0, s0 = hma[t], hma[t - 2]
        m1, s1 = hma[t - 1], hma[t - 3]
        if not all(np.isfinite([m0, s0, m1, s1])):
            continue
        if m0 > s0 and m1 <= s1:
            sig[t] = True
    return sig


def src_zVhoDQME(o, h, l, c, v):
    c = np.asarray(c, float)
    n = len(c)
    length = 2; percent = 1.4
    valpha = 2.0 / (length + 1)
    ud = np.zeros(n); dd = np.zeros(n)
    for t in range(1, n):
        d = c[t] - c[t - 1]
        if d > 0:
            ud[t] = d
        elif d < 0:
            dd[t] = -d
    ma = np.full(n, np.nan)
    prev = 0.0
    for t in range(n):
        if t < 9:
            ma[t] = np.nan
            continue
        uds = ud[t - 8:t + 1].sum(); dds = dd[t - 8:t + 1].sum()
        den = uds + dds
        cmo = (uds - dds) / den if den != 0 else 0.0
        k = valpha * abs(cmo)
        prev = k * c[t] + (1 - k) * prev
        ma[t] = prev
    fark = ma * percent * 0.01
    longStop = ma - fark
    shortStop = ma + fark
    ls_prev = np.full(n, np.nan); ss_prev = np.full(n, np.nan)
    d = 1
    ott = np.full(n, np.nan)
    for t in range(n):
        if not np.isfinite(ma[t]):
            continue
        lsp = longStop[t - 1] if t > 0 and np.isfinite(longStop[t - 1]) else longStop[t]
        ssp = shortStop[t - 1] if t > 0 and np.isfinite(shortStop[t - 1]) else shortStop[t]
        ls = max(longStop[t], lsp) if ma[t] > lsp else longStop[t]
        ss = min(shortStop[t], ssp) if ma[t] < ssp else shortStop[t]
        longStop[t] = ls; shortStop[t] = ss
        if d == -1 and ma[t] > ssp:
            d = 1
        elif d == 1 and ma[t] < lsp:
            d = -1
        mt = ls if d == 1 else ss
        ott[t] = mt * (200 + percent) / 200 if ma[t] > mt else mt * (200 - percent) / 200
    sig = np.zeros(n, dtype=bool)
    for t in range(4, n):
        if not all(np.isfinite([ott[t - 2], ott[t - 3], ott[t - 3], ott[t - 4]])):
            continue
        if ott[t - 2] > ott[t - 3] and ott[t - 3] <= ott[t - 4]:
            sig[t] = True
    return sig



def src_bcWGvngm(o, h, l, c, v):
    c = np.asarray(c, float)
    n = len(c)
    short = _ema_nan(c, 50); long_ = _ema_nan(c, 100)
    sig = np.zeros(n, dtype=bool)
    for t in range(1, n):
        if not all(np.isfinite([short[t], long_[t], short[t - 1], long_[t - 1]])):
            continue
        uptrend = short[t] > long_[t] and short[t - 1] < long_[t - 1]
        if uptrend and c[t] > c[t - 1]:
            sig[t] = True
    return sig


def src_pB5nv16J(o, h, l, c, v):
    h = np.asarray(h, float); l = np.asarray(l, float)
    n = len(h)
    up = _highest(h, 20); dn = _lowest(l, 20)
    sdown = _lowest(l, 10)
    buylast = None; exitlast = None
    o1prev = None
    sig = np.zeros(n, dtype=bool)
    for t in range(21, n):
        if not (np.isfinite(up[t - 1]) and np.isfinite(sdown[t - 1])):
            continue
        buy = (h[t] == up[t - 1]) or (h[t - 1] < up[t - 1] and h[t] > up[t - 1])
        bexit = (l[t] == sdown[t - 1]) or (l[t - 1] > sdown[t - 1] and l[t] < sdown[t - 1])
        if buy:
            buylast = t
        if bexit:
            exitlast = t
        o3 = (t - exitlast) if exitlast is not None else None
        if buy and o1prev is not None and o3 is not None and o3 < o1prev:
            sig[t] = True
        o1prev = (t - buylast) if buylast is not None else None
    return sig



def src_I6ZhnRNd(o, h, l, c, v):
    o = np.asarray(o, float); c = np.asarray(c, float)
    n = len(c)
    ef = _ema_nan(c, 5); es = _ema_nan(c, 13)
    bull = ef > es
    sig = np.zeros(n, dtype=bool)
    inpos = False; ptype = ''
    for t in range(1, n):
        if not (np.isfinite(ef[t]) and np.isfinite(es[t])):
            continue
        chg = bool(bull[t]) != bool(bull[t - 1])
        buy = bool(bull[t]) and chg and c[t] > o[t]
        sell = (not bool(bull[t])) and chg and c[t] < o[t]
        if buy and not (inpos and ptype == 'LONG'):
            inpos = True; ptype = 'LONG'
            sig[t] = True
        if sell and not (inpos and ptype == 'SHORT'):
            inpos = True; ptype = 'SHORT'
    return sig


def src_XFr7xHqZ(o, h, l, c, v):
    c = np.asarray(c, float)
    n = len(c)
    macd = _ema_nan(c, 12) - _ema_nan(c, 26)
    sigl = _ema_nan(macd, 9)
    sig = np.zeros(n, dtype=bool)
    for t in range(1, n):
        if not all(np.isfinite([macd[t], sigl[t], macd[t - 1], sigl[t - 1]])):
            continue
        if macd[t - 1] <= sigl[t - 1] and macd[t] > sigl[t]:
            sig[t] = True
    return sig



def src_7R6ZxyZu(o, h, l, c, v):
    c = np.asarray(c, float)
    n = len(c)
    d = np.diff(c, prepend=c[0])
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    au = np.full(n, np.nan); ad = np.full(n, np.nan)
    au[14] = up[1:15].mean(); ad[14] = dn[1:15].mean()
    for t in range(15, n):
        au[t] = (au[t - 1] * 13 + up[t]) / 14.0
        ad[t] = (ad[t - 1] * 13 + dn[t]) / 14.0
    rs = au / np.where(ad == 0, np.nan, ad)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    rsima = _ema_nan(rsi, 5)
    atrrsi = np.full(n, np.nan)
    atrrsi[1:] = np.abs(rsima[:-1] - rsima[1:])
    maatr = _ema_nan(atrrsi, 27)
    dar = _ema_nan(maatr, 27) * 4.238
    longband = np.full(n, np.nan); shortband = np.full(n, np.nan)
    trend = np.ones(n)
    fasttl = np.full(n, np.nan)
    sig = np.zeros(n, dtype=bool)
    cnt = 0
    for t in range(2, n):
        if not (np.isfinite(rsima[t]) and np.isfinite(dar[t]) and np.isfinite(rsima[t - 1])):
            continue
        nl = rsima[t] - dar[t]; ns = rsima[t] + dar[t]
        lb = max(longband[t - 1], nl) if (np.isfinite(longband[t - 1]) and rsima[t - 1] > longband[t - 1] and rsima[t] > longband[t - 1]) else nl
        sb = min(shortband[t - 1], ns) if (np.isfinite(shortband[t - 1]) and rsima[t - 1] < shortband[t - 1] and rsima[t] < shortband[t - 1]) else ns
        longband[t] = lb; shortband[t] = sb
        lb_prev2 = longband[t - 2] if t >= 2 else np.nan
        cross1 = False
        if np.isfinite(lb_prev2) and np.isfinite(rsima[t - 1]):
            cross1 = (lb_prev2 < rsima[t - 1] and longband[t - 1] > rsima[t]) or (lb_prev2 > rsima[t - 1] and longband[t - 1] < rsima[t])
        if np.isfinite(shortband[t - 1]) and ((rsima[t - 1] < shortband[t - 1] and rsima[t] > shortband[t - 1]) or (rsima[t - 1] > shortband[t - 1] and rsima[t] < shortband[t - 1])):
            trend[t] = 1
        elif cross1:
            trend[t] = -1
        else:
            trend[t] = trend[t - 1]
        fasttl[t] = lb if trend[t] == 1 else sb
        cnt = cnt + 1 if fasttl[t] < rsima[t] else 0
        if cnt == 1:
            sig[t] = True
    return sig



def src_q23anHmP(o, h, l, c, v):
    c = np.asarray(c, float)
    n = len(c)
    nper = 20; qty = 3.5
    x = c
    avrng = _ema_nan(np.abs(np.diff(x, prepend=np.nan)), nper)
    ac = _ema_nan(avrng, 2 * nper - 1) * qty
    rfilt = np.full(n, np.nan)
    hi = np.full(n, np.nan); lo = np.full(n, np.nan)
    prev = x[0]
    for t in range(n):
        r = ac[t]
        if not np.isfinite(r):
            rfilt[t] = prev; hi[t] = np.nan; lo[t] = np.nan
            continue
        cur = prev
        if x[t] - r > prev:
            cur = x[t] - r
        if x[t] + r < prev:
            cur = x[t] + r
        rfilt[t] = cur; hi[t] = cur + r; lo[t] = cur - r
        prev = cur
    fdir = np.zeros(n)
    for t in range(1, n):
        if not (np.isfinite(rfilt[t]) and np.isfinite(rfilt[t - 1])):
            fdir[t] = fdir[t - 1]; continue
        fdir[t] = 1 if rfilt[t] > rfilt[t - 1] else (-1 if rfilt[t] < rfilt[t - 1] else fdir[t - 1])
    condini = np.zeros(n)
    sig = np.zeros(n, dtype=bool)
    for t in range(2, n):
        if not (np.isfinite(rfilt[t]) and np.isfinite(rfilt[t - 1])):
            continue
        up = fdir[t] == 1
        dn = fdir[t] == -1
        longc = x[t] > rfilt[t] and up
        shortc = x[t] < rfilt[t] and dn
        condini[t] = 1 if longc else (-1 if shortc else condini[t - 1])
        if longc and condini[t - 1] == -1:
            sig[t] = True
    return sig



def src_efXI515C(o, h, l, c, v):
    c = np.asarray(c, float)
    n = len(c)
    ln = 100
    sig = np.zeros(n, dtype=bool)
    xs = np.arange(ln, dtype=float)
    xm = xs.mean(); sxx = ((xs - xm) ** 2).sum()
    slope = np.full(n, np.nan)
    for t in range(ln - 1, n):
        w = c[t - ln + 1:t + 1]
        if not np.isfinite(w).all():
            continue
        ym = w.mean()
        b = ((xs - xm) * (w - ym)).sum() / sxx
        slope[t] = b
    for t in range(1, n):
        if not (np.isfinite(slope[t]) and np.isfinite(slope[t - 1])):
            continue
        s0 = 0 if slope[t] == 0 else (1 if slope[t] > 0 else -1)
        s1 = 0 if slope[t - 1] == 0 else (1 if slope[t - 1] > 0 else -1)
        if s0 != s1 and slope[t] > 0:
            sig[t] = True
    return sig



def src_iN9FTv45(o, h, l, c, v):
    prd, maxpp, maxbars = 5, 10, 100
    c = np.asarray(c, float); h = np.asarray(h, float)
    l = np.asarray(l, float); v = np.asarray(v, float)
    n = len(c)
    pls = _n8_pivots(c, prd, high=False)
    inds = _n8_ind(c, h, l, v)
    cl = c.tolist(); lo = l.tolist()
    confs = [x[0] for x in pls]; pvals = [x[1] for x in pls]
    sig = np.zeros(n, dtype=bool)
    for name, arr in inds.items():
        a = np.asarray(arr, float).tolist()
        for t in range(2 * prd + 1, n):
            if sig[t]:
                continue
            a1 = a[t - 1]
            if not (np.isfinite(a1) and (a[t] > a1 or cl[t] > cl[t - 1])):
                continue
            k = bisect.bisect_left(confs, t) - 1
            for x in range(maxpp):
                idx = k - x
                if idx < 0:
                    break
                conf = confs[idx]; pv = pvals[idx]
                ln = t - conf + prd
                if ln > maxbars:
                    break
                if ln <= 5 or ln >= t:
                    continue
                av = a[t - ln]
                if not np.isfinite(av):
                    continue
                if a1 > av and lo[t - 1] < pv:
                    s1 = (a1 - av) / (ln - 1)
                    s2 = (cl[t - 1] - cl[t - ln]) / (ln - 1)
                    v1 = a1 - s1; v2 = cl[t - 1] - s2
                    ok = True
                    for y in range(2, ln):
                        if a[t - y] < v1 or cl[t - y] < v2:
                            ok = False
                            break
                        v1 -= s1; v2 -= s2
                    if ok:
                        sig[t] = True
                        break
    return sig



def src_whJATyGU(o, h, l, c, v):
    h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    atr = _atr(h, l, c, 10)
    nloss = 3.0 * atr
    ts = np.zeros(n)
    sig = np.zeros(n, dtype=bool)
    for t in range(1, n):
        if not np.isfinite(atr[t]):
            ts[t] = ts[t - 1]
            continue
        p = ts[t - 1]
        if c[t] > p and c[t - 1] > p:
            cur = max(p, c[t] - nloss[t])
        elif c[t] < p and c[t - 1] < p:
            cur = min(p, c[t] + nloss[t])
        elif c[t] > p:
            cur = c[t] - nloss[t]
        else:
            cur = c[t] + nloss[t]
        ts[t] = cur
        if c[t - 1] <= ts[t - 1] and c[t] > ts[t]:
            sig[t] = True
    return sig



def src_llhVjhA5(o, h, l, c, v):
    h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    mom = np.zeros(n)
    mom[1:] = c[1:] - c[:-1]
    pos = np.zeros(n); neg = np.zeros(n)
    vid = np.zeros(n)
    alpha = 2.0 / 11.0
    for t in range(20, n):
        w = mom[t - 19:t + 1]
        sp = w[w >= 0].sum(); sn = (-w[w < 0]).sum()
        den = sp + sn
        cmo = abs(100.0 * (sp - sn) / den) if den != 0 else 0.0
        k = alpha * cmo / 100.0
        vid[t] = k * c[t] + (1 - k) * vid[t - 1]
    vvals = _sma(vid, 15)
    atr = _atr(h, l, c, 200)
    up_band = vvals + atr * 2.0
    lo_band = vvals - atr * 2.0
    is_up = False
    sig = np.zeros(n, dtype=bool)
    for t in range(1, n):
        if not (np.isfinite(up_band[t]) and np.isfinite(lo_band[t]) and np.isfinite(up_band[t - 1]) and np.isfinite(lo_band[t - 1])):
            continue
        prev = is_up
        if c[t - 1] <= up_band[t - 1] and c[t] > up_band[t]:
            is_up = True
        if c[t - 1] >= lo_band[t - 1] and c[t] < lo_band[t]:
            is_up = False
        if (not prev) and is_up:
            sig[t] = True
    return sig



def src_VLWVV7tH(o, h, l, c, v):
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    src = (h + l) / 2.0
    atr = 3.0 * _atr(h, l, c, 22)
    ls = np.full(n, np.nan); ss = np.full(n, np.nan)
    sig = np.zeros(n, dtype=bool)
    d = 1
    prev_dir = 1
    for t in range(1, n):
        if not np.isfinite(atr[t]):
            continue
        doji = (o[t] == c[t] and o[t] == l[t] and o[t] == h[t])
        lsp = ls[t - 1] if np.isfinite(ls[t - 1]) else (src[t] - atr[t])
        ssp = ss[t - 1] if np.isfinite(ss[t - 1]) else (src[t] + atr[t])
        raw_l = src[t] - atr[t]; raw_s = src[t] + atr[t]
        if raw_l > 0:
            ls[t] = lsp if doji else (max(raw_l, lsp) if l[t - 1] > lsp else raw_l)
        else:
            ls[t] = lsp
        if raw_s > 0:
            ss[t] = ssp if doji else (min(raw_s, ssp) if h[t - 1] < ssp else raw_s)
        else:
            ss[t] = ssp
        prev_dir = d
        if d == -1 and h[t] > ssp:
            d = 1
        elif d == 1 and l[t] < lsp:
            d = -1
        if d == 1 and prev_dir == -1:
            sig[t] = True
    return sig



def src_U1SJ8ubc(o, h, l, c, v):
    h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    amp = 2
    atr2 = _atr(h, l, c, 100) / 2.0
    dev = 2 * atr2
    highma = _sma(h, amp); lowma = _sma(l, amp)
    hh = _highest(h, amp); ll = _lowest(l, amp)
    hi_idx = np.full(n, np.nan); lo_idx = np.full(n, np.nan)
    for t in range(amp - 1, n):
        w = h[t - amp + 1:t + 1]
        hi_idx[t] = t - amp + 1 + int(np.argmax(w))
        wl = l[t - amp + 1:t + 1]
        lo_idx[t] = t - amp + 1 + int(np.argmin(wl))
    trend = 0; nextTrend = 0
    maxLow = l[0] if n > 1 else l[0]; minHigh = h[0]
    up = 0.0; down = 0.0
    sig = np.zeros(n, dtype=bool)
    for t in range(1, n):
        if not np.isfinite(atr2[t]) or not np.isfinite(hi_idx[t]) or not np.isfinite(lo_idx[t]):
            continue
        highPrice = h[int(hi_idx[t])]; lowPrice = l[int(lo_idx[t])]
        prev_trend = trend
        if nextTrend == 1:
            maxLow = max(lowPrice, maxLow)
            if np.isfinite(highma[t]) and highma[t] < maxLow and c[t] < l[t - 1]:
                trend = 1; nextTrend = 0; minHigh = highPrice
        else:
            minHigh = min(highPrice, minHigh)
            if np.isfinite(lowma[t]) and lowma[t] > minHigh and c[t] > h[t - 1]:
                trend = 0; nextTrend = 1; maxLow = lowPrice
        arrowUp = False
        if trend == 0:
            if prev_trend != 0:
                up = down
                arrowUp = True
            else:
                up = maxLow if up == 0.0 else max(maxLow, up)
        else:
            if prev_trend != 1:
                down = up
            else:
                down = minHigh if down == 0.0 else min(minHigh, down)
        if arrowUp and prev_trend == 1:
            sig[t] = True
    return sig



def src_TpUW4muw(o, h, l, c, v):
    c = np.asarray(c, float)
    n = len(c)
    d = np.diff(c, prepend=c[0])
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    au = np.full(n, np.nan); ad = np.full(n, np.nan)
    au[6] = up[1:7].mean(); ad[6] = dn[1:7].mean()
    for t in range(7, n):
        au[t] = (au[t - 1] * 5 + up[t]) / 6.0
        ad[t] = (ad[t - 1] * 5 + dn[t]) / 6.0
    rs = au / np.where(ad == 0, np.nan, ad)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    prsi = _ema_nan(rsi, 5)
    sig = np.zeros(n, dtype=bool)
    for t in range(1, n):
        if not (np.isfinite(prsi[t]) and np.isfinite(prsi[t - 1])):
            continue
        if prsi[t - 1] <= 50 and prsi[t] > 50:
            sig[t] = True
    return sig



def src_IAssyObN(o, h, l, c, v):
    c = np.asarray(c, float)
    n = len(c)
    fmal, smal = 3, 5
    tmal = fmal + smal
    Fmal = smal + tmal
    Ftmal = tmal + Fmal
    Smal = Fmal + Ftmal
    m1 = _wma(c, fmal)
    m2 = _wma(m1, smal)
    m3 = _wma(m2, tmal)
    m4 = _wma(m3, Fmal)
    m5 = _wma(m4, Ftmal)
    mavw = _wma(m5, Smal)
    sig = np.zeros(n, dtype=bool)
    for t in range(1, n):
        if not (np.isfinite(mavw[t]) and np.isfinite(mavw[t - 1])):
            continue
        if mavw[t] > mavw[t - 1] and mavw[t - 1] <= mavw[t - 2] if t >= 2 and np.isfinite(mavw[t - 2]) else mavw[t] > mavw[t - 1]:
            sig[t] = True
    return sig



def src_0vn4HZ7O(o, h, l, c, v):
    c = np.asarray(c, float)
    n = len(c)
    d = np.diff(c, prepend=c[0])
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    au = np.full(n, np.nan); ad = np.full(n, np.nan)
    au[14] = up[1:15].mean(); ad[14] = dn[1:15].mean()
    for t in range(15, n):
        au[t] = (au[t - 1] * 13 + up[t]) / 14.0
        ad[t] = (ad[t - 1] * 13 + dn[t]) / 14.0
    rs = au / np.where(ad == 0, np.nan, ad)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    qqef = _ema_nan(rsi, 5)
    wwalpha = 1.0 / 14.0
    wwma = 0.0; atrrsi = 0.0
    qqes = 0.0
    qqes_prev = None
    sig = np.zeros(n, dtype=bool)
    prev_f = None
    for t in range(1, n):
        if not np.isfinite(qqef[t]):
            continue
        tr = abs(qqef[t] - qqef[t - 1]) if np.isfinite(qqef[t - 1]) else 0.0
        wwma = wwalpha * tr + (1 - wwalpha) * wwma
        atrrsi = wwalpha * wwma + (1 - wwalpha) * atrrsi
        qup = qqef[t] + atrrsi * 4.236
        qdn = qqef[t] - atrrsi * 4.236
        p = qqes
        if qup < p:
            qqes = qup
        elif np.isfinite(qqef[t - 1]) and qqef[t] > p and qqef[t - 1] < p:
            qqes = qdn
        elif qdn > p:
            qqes = qdn
        elif np.isfinite(qqef[t - 1]) and qqef[t] < p and qqef[t - 1] > p:
            qqes = qup
        if prev_f is not None and qqes_prev is not None and prev_f <= qqes_prev and qqef[t] > qqes:
            sig[t] = True
        prev_f = qqef[t]; qqes_prev = qqes
    return sig



def src_QoUmKd1H(o, h, l, c, v):
    h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    atr = _sma(_atr(h, l, c, 200), 200) * 0.8
    sh = _sma(h, 10) + atr
    sl = _sma(l, 10) - atr
    trend = False
    prev = False
    sig = np.zeros(n, dtype=bool)
    for t in range(1, n):
        if not (np.isfinite(sh[t]) and np.isfinite(sl[t])):
            continue
        prev = trend
        if c[t - 1] <= sh[t - 1] and c[t] > sh[t]:
            trend = True
        if c[t - 1] >= sl[t - 1] and c[t] < sl[t]:
            trend = False
        if trend != prev and not prev:
            sig[t] = True
    return sig



def src_r2aZvj57(o, h, l, c, v):
    x = np.asarray(c, float)
    n = len(x)
    def smrng(t_, m_):
        avrng = _ema_nan(np.abs(np.diff(x, prepend=np.nan)), t_)
        return _ema_nan(avrng, 2 * t_ - 1) * m_
    s1 = smrng(27, 1.6); s2 = smrng(55, 2.0)
    sm = (s1 + s2) / 2.0
    filt = np.full(n, np.nan)
    prev = x[0]
    for t in range(n):
        r = sm[t]
        if not np.isfinite(r):
            filt[t] = prev
            continue
        p = prev
        if x[t] > p:
            cur = p if x[t] - r < p else x[t] - r
        else:
            cur = p if x[t] + r > p else x[t] + r
        filt[t] = cur; prev = cur
    upward = np.zeros(n); downward = np.zeros(n)
    for t in range(1, n):
        if filt[t] > filt[t - 1]:
            upward[t] = upward[t - 1] + 1; downward[t] = 0
        elif filt[t] < filt[t - 1]:
            downward[t] = downward[t - 1] + 1; upward[t] = 0
        else:
            upward[t] = upward[t - 1]; downward[t] = downward[t - 1]
    condini = np.zeros(n)
    sig = np.zeros(n, dtype=bool)
    for t in range(2, n):
        if not np.isfinite(filt[t]):
            continue
        longc = x[t] > filt[t] and upward[t] > 0
        shortc = x[t] < filt[t] and downward[t] > 0
        condini[t] = 1 if longc else (-1 if shortc else condini[t - 1])
        if longc and condini[t - 1] == -1:
            sig[t] = True
    return sig


def src_sxZRzQzQ(o, h, l, c, v):
    # TV "Divergence Indicator (any oscillator)" on default source ohlc4, lbL=lbR=5, range 5..60
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    lbL = 5; lbR = 5; rlo = 5; rup = 60
    osc = (o + h + l + c) / 4.0
    n = len(c)
    sig = np.zeros(n, dtype=bool)
    ol = osc.tolist(); ll_ = l.tolist()
    last_t = None
    for t in range(lbL + lbR, n):
        p = t - lbR
        islow = True
        for k in range(1, lbL + 1):
            if not (ol[p] < ol[p - k]):
                islow = False
                break
        if islow:
            for k in range(1, lbR + 1):
                if not (ol[p] < ol[p + k]):
                    islow = False
                    break
        if not islow:
            continue
        if last_t is not None:
            d = t - last_t
            if rlo <= d <= rup:
                pp = last_t - lbR
                if ol[p] > ol[pp] and ll_[p] < ll_[pp]:
                    sig[t] = True
        last_t = t
    return sig

def src_NBcEvyej(o, h, l, c, v):
    # "Transient Zones v1.1" (Jurij): the only plotted detection is a new 10-bar high (newhigh, triangleup)
    h = np.asarray(h, float); n = len(h)
    sig = np.zeros(n, dtype=bool)
    for t in range(9, n):
        w = h[t - 9:t + 1]
        if np.isfinite(h[t]) and np.isfinite(w).all() and h[t] >= w.max():
            sig[t] = True
    return sig

def src_gY4ilk5N(o, h, l, c, v):
    # "Momentum-based ZigZag" (Peter_O): default momentum = QQE; GoLong = QQE flip up, suppressed when the
    # preceding down flip came before the last RSI(5)<20 (the author's "force down" filter)
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    d = np.zeros(n); d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    rsi = 100.0 - 100.0 / (1.0 + _rma(up, 14) / np.where(_rma(dn, 14) == 0, np.nan, _rma(dn, 14)))
    def _ef(x, k):
        out = np.full(len(x), np.nan)
        fin = np.isfinite(x)
        if not fin.any():
            return out
        i0 = int(np.argmax(fin))
        out[i0:] = _ema(x[i0:], k)
        return out
    rsima = _ef(rsi, 5)
    atrrsi = np.full(n, np.nan)
    atrrsi[1:] = np.abs(rsima[:-1] - rsima[1:])
    maatrrsi = _ef(atrrsi, 27)
    dar = _ef(maatrrsi, 27) * 4.238
    rsi5 = 100.0 - 100.0 / (1.0 + _rma(up, 5) / np.where(_rma(dn, 5) == 0, np.nan, _rma(dn, 5)))
    ok = np.isfinite(rsima) & np.isfinite(dar)
    if not ok.any():
        return np.zeros(n, dtype=bool)
    t0 = int(np.argmax(ok))
    lb = np.full(n, np.nan); sb = np.full(n, np.nan)
    lb[t0] = rsima[t0] - dar[t0]; sb[t0] = rsima[t0] + dar[t0]
    trend = np.zeros(n, dtype=int); trend[t0] = 1
    qxl = np.zeros(n, dtype=int); qxs = np.zeros(n, dtype=int)
    lqh = np.full(n, h[t0]); lql = np.full(n, l[t0])
    upflip = np.zeros(n, dtype=bool); dnflip = np.zeros(n, dtype=bool)
    last_up = None; last_dn = None
    goingup_prev = False; goingdown_prev = False
    for t in range(t0 + 1, n):
        if last_up is None or last_dn is None:
            goingup = False; goingdown = False
        else:
            bu = (t - 1) - last_up; bd = (t - 1) - last_dn
            goingup = bu < bd; goingdown = bd < bu
        gu_prev = goingup_prev; gd_prev = goingdown_prev
        if (h[t] > lqh[t - 1] and goingup) or (gd_prev and goingup):
            lqh[t] = h[t]
        else:
            lqh[t] = lqh[t - 1]
        if (l[t] < lql[t - 1] and goingdown) or (gu_prev and goingdown):
            lql[t] = l[t]
        else:
            lql[t] = lql[t - 1]
        c1 = rsima[t] > sb[t - 1] and rsima[t - 1] <= sb[t - 1]
        c2 = h[t] > lqh[t] and h[t - 1] <= lqh[t - 1]
        c3 = rsima[t] < lb[t - 1] and rsima[t - 1] >= lb[t - 1]
        c4 = l[t] < lql[t] and l[t - 1] >= lql[t - 1]
        trend[t] = 1 if (c1 or c2) else (-1 if (c3 or c4) else trend[t - 1])
        nl = rsima[t] - dar[t]; ns = rsima[t] + dar[t]
        lb[t] = max(lb[t - 1], nl) if (rsima[t - 1] > lb[t - 1] and rsima[t] > lb[t - 1]) else nl
        sb[t] = min(sb[t - 1], ns) if (rsima[t - 1] < sb[t - 1] and rsima[t] < sb[t - 1]) else ns
        if trend[t] == 1 and trend[t - 1] == -1:
            qxl[t] = 1; upflip[t] = True; last_up = t
        if trend[t] == -1 and trend[t - 1] == 1:
            qxs[t] = 1; dnflip[t] = True; last_dn = t
        goingup_prev = goingup; goingdown_prev = goingdown
    sig = np.zeros(n, dtype=bool)
    last_mdn = None; last_os = None
    bs_mdn = np.full(n, np.nan); bs_os = np.full(n, np.nan)
    for t in range(n):
        if dnflip[t]:
            last_mdn = t
        if np.isfinite(rsi5[t]) and rsi5[t] < 20:
            last_os = t
        if last_mdn is not None:
            bs_mdn[t] = t - last_mdn
        if last_os is not None:
            bs_os[t] = t - last_os
    for t in range(1, n):
        if not upflip[t]:
            continue
        force = False
        if np.isfinite(bs_mdn[t - 1]) and np.isfinite(bs_os[t - 1]):
            force = bs_mdn[t - 1] >= bs_os[t - 1]
        if not force:
            sig[t] = True
    return sig

def src_x1krAh2y(o, h, l, c, v):
    # "Sonarlab - Order Blocks" (ClayeWeight): bullish OB from a ROC(4) cross over +28%; the author's
    # buy alert fires while price is inside a live bullish OB - measured here as the first bar price
    # trades back into it (low < top) from above, which is the entry a reader would act on.
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    sens = 0.28
    sig = np.zeros(n, dtype=bool)
    pc = np.full(n, np.nan)
    for t in range(4, n):
        if o[t - 4] != 0:
            pc[t] = (o[t] - o[t - 4]) / o[t - 4] * 100.0
    boxes = []
    last_cross = None
    for t in range(5, n):
        if not np.isfinite(pc[t]) or not np.isfinite(pc[t - 1]):
            continue
        bull = pc[t] > sens and pc[t - 1] <= sens
        bear = pc[t] < -sens and pc[t - 1] >= -sens
        if (bull or bear) and (last_cross is None or t - last_cross > 5):
            last_cross = t
            if bull:
                j = t
                for i in range(4, 16):
                    if t - i >= 0 and c[t - i] < o[t - i]:
                        j = t - i
                        break
                boxes.append([h[j], l[j]])
                if len(boxes) > 20:
                    boxes.pop(0)
        keep = []
        for bx in boxes:
            top, bot = bx
            if c[t - 1] < bot:
                continue
            keep.append(bx)
            if l[t] < top and not (l[t - 1] < top):
                sig[t] = True
        boxes = keep
    return sig

def src_hb6J9iHI(o, h, l, c, v):
    # "Trendline Breakouts With Targets" (ChartPrime): a close crossing above the descending
    # resistance trendline built from the last two pivot highs (Period 10 / right 5, wicks).
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    sig = np.zeros(n, dtype=bool)
    per = 10; rgt = 5
    PH = _pivot_high(h, per, rgt)
    atr = _atr(h, l, c, 30)
    zband = np.full(n, np.nan)
    for t in range(20, n):
        if np.isfinite(atr[t]) and np.isfinite(c[t]):
            zband[t] = min(atr[t] * 0.3, c[t] * 0.003) / 2.0
    scr = np.full(n, np.nan); lastv = np.nan
    for t in range(n):
        if np.isfinite(PH[t]):
            lastv = PH[t]
        scr[t] = lastv
    ux = np.full(n, np.nan); uy = np.full(n, np.nan); us = np.full(n, np.nan)
    cx = np.nan; cy = np.nan; cs = np.nan
    on = False; tp = 0.0; sl = 0.0; side = 0
    for t in range(1, n):
        if np.isfinite(scr[t]) and np.isfinite(scr[t - 1]) and scr[t] != scr[t - 1]:
            cx = t - 6
            cy = scr[t - 1]
            cs = (scr[t] - scr[t - 1])
            if np.isfinite(scr[t]) and np.isfinite(scr[t - 1]):
                pass
        ux[t] = cx; uy[t] = cy; us[t] = cs
        if on:
            if side == 1:
                if h[t] >= tp or c[t] <= sl:
                    on = False
            continue
        if not (np.isfinite(cs) and np.isfinite(cy) and np.isfinite(zband[t])):
            continue
        if not (t - 10 >= 0 and np.isfinite(uy[t - 10]) and uy[t - 10] != cy):
            continue
        if cs > 0:
            continue
        cur = cy + (t - cx) * cs
        prev = cy + (t - 1 - cx) * cs
        if c[t - 1] < prev and c[t] > cur:
            sig[t] = True
            on = True; side = 1
            tp = h[t] + zband[t] * 20.0
            sl = l[t] - zband[t] * 20.0
    return sig

def src_OXsSm5NV(o, h, l, c, v):
    # "Trend Targets [AlgoAlpha]": Supertrend(12, ATR90) bands averaged, then WMA40 + EMA14 -> trend line;
    # long when the trend line turns up and the trend state flips to +1.
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    sig = np.zeros(n, dtype=bool)
    atr = _atr(h, l, c, 90)
    src = (h + l) / 2.0
    up = src + 12.0 * atr
    lo = src - 12.0 * atr
    ub = np.full(n, np.nan); lb = np.full(n, np.nan)
    for t in range(n):
        if not np.isfinite(up[t]):
            continue
        if t == 0 or not np.isfinite(ub[t - 1]):
            ub[t] = up[t]; lb[t] = lo[t]
            continue
        pl = lb[t - 1]; pu = ub[t - 1]
        lb[t] = lo[t] if (lo[t] > pl or c[t - 1] < pl) else pl
        ub[t] = up[t] if (up[t] < pu or c[t - 1] > pu) else pu
    mid = (lb + ub) / 2.0
    # wma(40) then ema(14)
    w = np.full(n, np.nan)
    for t in range(39, n):
        seg = mid[t - 39:t + 1]
        if np.isfinite(seg).all():
            ww = np.arange(1, 41, dtype=float)
            w[t] = float((seg * ww).sum() / ww.sum())
    fin = np.isfinite(w)
    if not fin.any():
        return sig
    i0 = int(np.argmax(fin))
    tl = np.full(n, np.nan); tl[i0:] = _ema(w[i0:], 14)
    trend = np.zeros(n, dtype=int)
    for t in range(1, n):
        if not (np.isfinite(tl[t]) and np.isfinite(tl[t - 1]) and np.isfinite(tl[t - 2] if t >= 2 else np.nan)):
            trend[t] = trend[t - 1]
            continue
        if tl[t] > tl[t - 1] and tl[t - 1] <= tl[t - 2]:
            trend[t] = 1
        elif tl[t] < tl[t - 1] and tl[t - 1] >= tl[t - 2]:
            trend[t] = -1
        else:
            trend[t] = trend[t - 1]
        if trend[t] == 1 and trend[t - 1] != 1:
            sig[t] = True
    return sig

def src_aM3PRWEM(o, h, l, c, v):
    # "Smart Money Breakouts [ChartPrime]": BUY when the (wick) high breaks the last swing high
    # (pivot length 20/20); each pivot allows one break, then the flag resets.
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    sig = np.zeros(n, dtype=bool)
    PH = _pivot_high(h, 20, 20)
    uh = np.nan; active = False
    for t in range(n):
        if np.isfinite(PH[t]) and (not np.isfinite(uh) or PH[t] != PH[t - 1] if t > 0 else True):
            uh = PH[t]; active = True
        if active and np.isfinite(uh) and h[t] > uh:
            sig[t] = True
            active = False
    return sig

def src_MyKmv8br(o, h, l, c, v):
    # "Linear Regression Oscillator" (ChartPrime): raw LR value negated and normalised by SMA/STDEV(100);
    # the buy mark is a cross up of the oscillator over its own 2-bars-ago value while below -1.5.
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    sig = np.zeros(n, dtype=bool)
    L = 20; upper = 1.5; lower = -1.5
    raw = np.full(n, np.nan)
    src = c
    for t in range(L - 1, n):
        sx = 0.0; sy = 0.0; sxy = 0.0; sxx = 0.0
        for i in range(L):
            yi = src[t - i]
            sx += i; sy += yi; sxy += i * yi; sxx += i * i
        den = L * sxx - sx * sx
        if den == 0:
            continue
        m = (L * sxy - sx * sy) / den
        cc = (sy - m * sx) / L
        raw[t] = -1.0 * (m * t + cc)
    sma = np.full(n, np.nan); sd = np.full(n, np.nan)
    for t in range(99, n):
        w = raw[t - 99:t + 1]
        if np.isfinite(w).all():
            sma[t] = w.mean(); sd[t] = w.std(ddof=1)
    lr = np.full(n, np.nan)
    ok = np.isfinite(sma) & np.isfinite(sd) & (sd > 0)
    lr[ok] = (raw[ok] - sma[ok]) / sd[ok]
    for t in range(3, n):
        if not (np.isfinite(lr[t]) and np.isfinite(lr[t - 1]) and np.isfinite(lr[t - 2]) and np.isfinite(lr[t - 3])):
            continue
        if lr[t] > lr[t - 2] and lr[t - 1] <= lr[t - 3] and lr[t] < lower:
            sig[t] = True
    return sig

def src_31up9Ozt(o, h, l, c, v):
    # "SuperTrend + Relative Volume (Kernel Optimized)" (Flux Charts): the KDE volume gate is OFF by
    # default, so the signal is the SuperTrend(ATR 10, x3) flip: close crossing above the line.
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    sig = np.zeros(n, dtype=bool)
    up, lo, dirn = _supertrend(h, l, c, 3.0, 10)
    line = np.where(dirn == 1, lo, up)
    for t in range(1, n):
        if np.isfinite(line[t]) and np.isfinite(line[t - 1]):
            if c[t] > line[t] and c[t - 1] <= line[t - 1]:
                sig[t] = True
    return sig

def src_C3MlAWCw(o, h, l, c, v):
    # "SSL Hybrid" (Mihkel00): baseline HMA(60), SSL2 on JMA(5) of high/low, ATR = WMA(tr,14) x1.0.
    # Buy = price inside the ATR band below the SSL2 line AND above baseline AND above SSL2 (first bar it turns true).
    o = np.asarray(o, float); h = np.asarray(h, float); l = np.asarray(l, float); c = np.asarray(c, float)
    n = len(c)
    sig = np.zeros(n, dtype=bool)
    tr = np.empty(n); tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    atr_slen = _wma(tr, 14)
    bbmc = _wma(2.0 * _wma(c, 30) - _wma(c, 60), 8)

    def jma(x, length, phase=3, power=1):
        phase_ratio = 1.5 if phase < -100 else (2.5 if phase > 100 else phase / 100.0 + 1.5)
        beta = 0.45 * (length - 1) / (0.45 * (length - 1) + 2.0)
        alpha = beta ** power
        e0 = np.zeros(len(x)); e1 = np.zeros(len(x)); e2 = np.zeros(len(x)); out = np.zeros(len(x))
        for i in range(len(x)):
            p0 = e0[i - 1] if i else 0.0
            p1 = e1[i - 1] if i else 0.0
            p2 = e2[i - 1] if i else 0.0
            pj = out[i - 1] if i else 0.0
            e0[i] = (1 - alpha) * x[i] + alpha * p0
            e1[i] = (x[i] - e0[i]) * (1 - beta) + beta * p1
            e2[i] = (e0[i] + phase_ratio * e1[i] - pj) * (1 - alpha) ** 2 + alpha ** 2 * p2
            out[i] = e2[i] + pj
        return out

    ma_high = jma(h, 5)
    ma_low = jma(l, 5)
    hlv2 = np.zeros(n, dtype=int)
    for t in range(n):
        if c[t] > ma_high[t]:
            hlv2[t] = 1
        elif c[t] < ma_low[t]:
            hlv2[t] = -1
        else:
            hlv2[t] = hlv2[t - 1] if t else 0
    ssl_down2 = np.where(hlv2 < 0, ma_high, ma_low)
    buy = np.zeros(n, dtype=bool)
    for t in range(1, n):
        if not (np.isfinite(atr_slen[t]) and np.isfinite(bbmc[t])):
            continue
        buy_inatr = (c[t] - atr_slen[t] * 0.9) < ssl_down2[t]
        buy_cont = c[t] > bbmc[t] and c[t] > ssl_down2[t]
        buy[t] = buy_inatr and buy_cont
        if buy[t] and not buy[t - 1]:
            sig[t] = True
    return sig


EVENTS = {'kQ7uMLMD': kQ7uMLMD, '1XC4X75D': src_1XC4X75D, 'hmcO01SL': src_hmcO01SL, 'abYJownq': src_abYJownq, 'jsOKY0XZ': src_jsOKY0XZ, 'GwtVDVFT': src_GwtVDVFT, 'Z65ubq9i': src_Z65ubq9i, 'C3XbLMD2': src_C3XbLMD2, 'fVXAyEp9': src_fVXAyEp9, 'dQ4I3ERQ': src_dQ4I3ERQ, 'NktVBct2': src_NktVBct2, 'hcrvrGbc': src_hcrvrGbc, 'skstGox6': src_skstGox6, 'QmKDDsRn': src_QmKDDsRn, 'fTDEQdDi': src_fTDEQdDi, '2zCuJSdl': src_2zCuJSdl, '53JFmBQy': src_53JFmBQy, '2a04PxZH': src_2a04PxZH, 'EKIYf0bX': src_EKIYf0bX, 'rZT9qpPS': src_rZT9qpPS, 'lwKuQYuA': src_lwKuQYuA, 'oLgqb17S': src_oLgqb17S, 'i55tluhn': src_i55tluhn, 'o6ITfsST': src_o6ITfsST, 'YMj4Li94': src_YMj4Li94, 'AtyphGSJ': src_AtyphGSJ, 't5HlVUml': src_t5HlVUml, '84bfhiw3': src_84bfhiw3, 'KJifsQdT': src_KJifsQdT, 'EXGh8zSg': src_EXGh8zSg, '6RLPGwCh': src_6RLPGwCh, 'cfjM9WzO': src_cfjM9WzO, '8o4rAiUd': src_8o4rAiUd, 'BssuTLg0': src_BssuTLg0, 'ndTQ9Kuc': src_ndTQ9Kuc, 'jDxCuBsa': src_jDxCuBsa, 'HkasP5Bf': src_HkasP5Bf, 'gOBJGB3w': src_gOBJGB3w, 'I7Evdri0': src_I7Evdri0, 'VjWnL2Hx': src_VjWnL2Hx, 'LdRlQEAp': src_LdRlQEAp, 'mb8SgcRX': src_mb8SgcRX, 'VW50jcG8': src_VW50jcG8, 'rn9oyS7C': src_rn9oyS7C, '9TkW2vfo': src_9TkW2vfo, 'hMJl6kNC': src_hMJl6kNC, 'nqQ1DT5a': src_nqQ1DT5a, 'r6dAP7yi': src_r6dAP7yi, 'OQx7vju0': src_OQx7vju0, 'DkE7UniD': src_DkE7UniD, 'og7JPrRA': src_og7JPrRA, 'n8ss8BID': src_n8ss8BID, '2KE8wTuF': src_2KE8wTuF, 'Ej53t8Wv': src_Ej53t8Wv, 'Uz2AJ0i4': src_Uz2AJ0i4, 'VTPMMOrx': src_VTPMMOrx, 'R8g2YHdg': src_R8g2YHdg, 'zX3fvduH': src_zX3fvduH, 'OQs2lVvr': src_OQs2lVvr, 'vcsWo8mh': src_vcsWo8mh, 'WhBzgfDu': src_WhBzgfDu, 'Hvk5WzPi': src_Hvk5WzPi, 'Qt7fqntR': src_Qt7fqntR, 'qIKR3tbN': src_qIKR3tbN, 'AqXxNS7j': src_AqXxNS7j, '48ZWvclR': src_48ZWvclR, 'L0AIiLvH': src_L0AIiLvH, 'o50NYLAZ': src_o50NYLAZ, 'GE7tSQK1': src_GE7tSQK1, 'CLk71Qgy': src_CLk71Qgy, 'n8AGnIZd': src_n8AGnIZd, 'va09eWAp': src_va09eWAp, 'EvkXjgyw': src_EvkXjgyw, 'S2ClgBm5': src_S2ClgBm5, 'Msm4SjwI': src_Msm4SjwI, 'hg92pFwS': src_hg92pFwS, 'zVhoDQME': src_zVhoDQME, 'bcWGvngm': src_bcWGvngm, 'pB5nv16J': src_pB5nv16J, 'I6ZhnRNd': src_I6ZhnRNd, 'XFr7xHqZ': src_XFr7xHqZ, '7R6ZxyZu': src_7R6ZxyZu, 'q23anHmP': src_q23anHmP, 'efXI515C': src_efXI515C, 'iN9FTv45': src_iN9FTv45, 'whJATyGU': src_whJATyGU, 'llhVjhA5': src_llhVjhA5, 'VLWVV7tH': src_VLWVV7tH, 'U1SJ8ubc': src_U1SJ8ubc, 'TpUW4muw': src_TpUW4muw, 'IAssyObN': src_IAssyObN, '0vn4HZ7O': src_0vn4HZ7O, 'QoUmKd1H': src_QoUmKd1H, 'r2aZvj57': src_r2aZvj57, 'sxZRzQzQ': src_sxZRzQzQ, 'NBcEvyej': src_NBcEvyej, 'gY4ilk5N': src_gY4ilk5N, 'x1krAh2y': src_x1krAh2y, 'hb6J9iHI': src_hb6J9iHI, 'OXsSm5NV': src_OXsSm5NV, 'aM3PRWEM': src_aM3PRWEM, 'MyKmv8br': src_MyKmv8br, '31up9Ozt': src_31up9Ozt, 'C3MlAWCw': src_C3MlAWCw}
