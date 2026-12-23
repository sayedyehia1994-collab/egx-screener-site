#!/usr/bin/env python3
"""measure-w3.py - catalogue rows 501-748 (worker 3), one rule per script.

Every rule is registered in EVENTS under the script's 8-character catalogue id, and is our
port of that script's Pine source on the EGX daily panel. Where the source was not used, or
where part of it is not reproduced, the comment on the rule says so.

Long side only, entry at the next open, five/ten/twenty sessions, excess over the equal-weighted
liquid universe, forward returns clipped at +-25%: all of that is the harness's
(scripts/indicator-backtest.py), not this file's.
"""
import numpy as np


# ---------------------------------------------------------------- helpers

def _ema(x, n):
    out = np.full(len(x), np.nan)
    if len(x) == 0: return out
    k = 2.0 / (n + 1.0); a = None
    for i in range(len(x)):
        xv = x[i]
        if not np.isfinite(xv): continue
        a = xv if a is None else a + k * (xv - a)
        out[i] = a
    return out


def _sma(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n: return out
    cs = np.cumsum(np.nan_to_num(x, nan=0.0))
    out[n-1:] = (cs[n-1:] - np.concatenate([[0.0], cs[:-n]])) / n
    return out


def _atr(h, l, c, n=14):
    m = len(c); tr = np.zeros(m)
    for i in range(1, m):
        tr[i] = max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
    out = np.full(m, np.nan)
    if m > n:
        a = tr[1:n+1].mean(); out[n] = a
        for i in range(n+1, m):
            a = (a*(n-1)+tr[i])/n; out[i] = a
    return out


def _rsi(c, n=14):
    m = len(c); out = np.full(m, np.nan); ag = al = 0.0
    if m <= n: return out
    for i in range(1, n+1):
        d = c[i]-c[i-1]; ag += max(d, 0.0); al += max(-d, 0.0)
    ag /= n; al /= n; out[n] = 100.0 if al == 0 else 100 - 100/(1+ag/al)
    for i in range(n+1, m):
        d = c[i]-c[i-1]
        ag = (ag*(n-1)+max(d, 0.0))/n; al = (al*(n-1)+max(-d, 0.0))/n
        out[i] = 100.0 if al == 0 else 100 - 100/(1+ag/al)
    return out


def _pivots(h, l, before, after):
    """Confirmed pivots, thinned so two of the same kind are at least `before` bars apart: on a
    flat series every bar is a pivot and a dense list turns the pair scans quadratic."""
    m = len(h); hi, lo = [], []
    for i in range(before, m-after):
        if h[i] == h[i-before:i+after+1].max():
            if not hi or i - hi[-1] >= before: hi.append(i)
            elif h[i] >= h[hi[-1]]: hi[-1] = i
    for i in range(before, m-after):
        if l[i] == l[i-before:i+after+1].min():
            if not lo or i - lo[-1] >= before: lo.append(i)
            elif l[i] <= l[lo[-1]]: lo[-1] = i
    return hi[-400:], lo[-400:]


# ---------------------------------------------------------------- rules

# 9hJzElOK - Candlestick Patterns (Engulfing, Pin Bar, Doji & Stats)
# DESCRIPTION READING. The script marks eight patterns and scores each. The long event here is a
# bar carrying any of the four bullish ones: bullish engulfing, hammer, morning star, bullish
# harami. Candles under 0.5 ATR are ignored, as the script ignores them. Its ATR follow-through
# test is its scoreboard, not an entry; the doji is directionless and is not an entry.
def cdl_patterns(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    a = _atr(h, l, c, 14)
    for i in range(2, m):
        if not np.isfinite(a[i]) or a[i] <= 0: continue
        rng = max(h[i]-l[i], 1e-12); body = abs(c[i]-o[i])
        if rng < 0.5*a[i]: continue
        up = c[i] > o[i]; pdn = c[i-1] < o[i-1]
        pb = abs(c[i-1]-o[i-1])
        lower = min(o[i], c[i]) - l[i]; upper = h[i] - max(o[i], c[i])
        eng = up and pdn and c[i] >= o[i-1] and o[i] <= c[i-1] and body > pb
        pin = lower >= 2*body and lower >= 0.6*rng and upper <= body
        star = (pdn and pb >= 0.5*abs(c[i-2]-o[i-2]) and up
                and c[i] > (o[i-2] + c[i-2]) / 2.0)
        harami = (up and pdn and pb > 0 and o[i] >= min(o[i-1], c[i-1])
                  and c[i] <= max(o[i-1], c[i-1]))
        if eng or pin or star or harami: out[i] = True
    return out


# 9FOD5gH2 - Cerlogic Trend Indicator
# PINE SOURCE PORT. A bar is bullish when its whole real body (min(open,close)) sits above the
# 21 EMA and the 8 EMA is above the 21 EMA; the trend is confirmed up on two consecutive bullish
# bars. The script runs a five-state machine (sideways, up, up-bent, down, down-bent): the trend
# bends on the first body not entirely above the slow EMA, is invalidated by two bodies below
# it, and is restored by a fresh confirmation. The event is the bar the trend enters UPTREND.
def cerlogic_trend(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    f = _ema(c, 8); s = _ema(c, 21)
    SIDE, UP, UPB, DN, DNB = 0, 1, 2, -1, -2
    trend = SIDE
    for i in range(1, m):
        if not (np.isfinite(f[i]) and np.isfinite(s[i]) and np.isfinite(f[i-1]) and np.isfinite(s[i-1])):
            continue
        body_low = min(o[i], c[i]); body_high = max(o[i], c[i])
        body_low1 = min(o[i-1], c[i-1]); body_high1 = max(o[i-1], c[i-1])
        above = body_low > s[i]; below = body_high < s[i]
        above1 = body_low1 > s[i-1]; below1 = body_high1 < s[i-1]
        bull_align = f[i] > s[i]; bear_align = f[i] < s[i]
        bull_align1 = f[i-1] > s[i-1]; bear_align1 = f[i-1] < s[i-1]
        up_conf = above and bull_align and above1 and bull_align1
        dn_conf = below and bear_align and below1 and bear_align1
        up_bent = below or (not above and not below)
        dn_bent = above or (not above and not below)
        up_inval = below and below1
        prev = trend
        if trend == SIDE:
            if up_conf: trend = UP
            elif dn_conf: trend = DN
        elif trend == UP:
            if up_bent: trend = UPB
        elif trend == UPB:
            if dn_conf: trend = DN
            elif up_inval: trend = SIDE
            elif up_conf: trend = UP
        elif trend == DN:
            if dn_bent: trend = DNB
        elif trend == DNB:
            if up_conf: trend = UP
            elif dn_conf and not (above1 and bear_align1): trend = SIDE
        if trend == UP and prev != UP: out[i] = True
    return out


# swNNIEuE - CPR Width Classes: Narrow Day Statistics
# SOURCE-CONFIRMED. The central pivot range is built from the previous finished day and its width
# is compared with the average width of the previous 20 days: at or below 0.6x is a narrow day.
# The event is the narrow day it marks. Its statistics table is reporting, not an entry.
def cpr_narrow(o, h, l, c, v, look=20, narrow=0.6):
    m = len(c); out = np.zeros(m, dtype=bool)
    w = np.full(m, np.nan)
    for i in range(1, m):
        p = (h[i-1] + l[i-1] + c[i-1]) / 3.0
        if p <= 0: continue
        bc = (h[i-1] + l[i-1]) / 2.0; tc = 2*p - bc
        w[i] = (tc - bc) / p
    for i in range(look + 1, m):
        hist = w[i-look:i]; hist = hist[np.isfinite(hist)]
        if hist.size < 10: continue
        if w[i] <= narrow * hist.mean(): out[i] = True
    return out


# hHqIAEwH - Dawn Rejection Block
# PINE SOURCE PORT. Pivot length 3 either side and a lower wick of at least 1.5 times the body
# (the script's defaults): a session that trades below the latest confirmed swing low, closes
# back above it, and carries that wick. The event is that rejection session.
def dawn_rejection(o, h, l, c, v, length=3, wick=1.5):
    m = len(c); out = np.zeros(m, dtype=bool)
    lowpiv = [i for i in range(length, m-length) if l[i] == l[i-length:i+length+1].min()]
    pi = 0; last = None
    for i in range(m):
        while pi < len(lowpiv) and lowpiv[pi] + length < i:
            last = lowpiv[pi]; pi += 1
        if last is None: continue
        sl = l[last]
        body = abs(c[i]-o[i]); lower = min(o[i], c[i]) - l[i]
        if l[i] < sl and c[i] > sl and body > 0 and lower >= wick*body:
            out[i] = True
    return out


# Oe805vBO - Kawaii Ichimoku
# PINE SOURCE PORT. The bullish state the script alerts on is the transition into
# state_bullish = close above the cloud, tenkan (9) above kijun (26), and the Chikou span above
# the past candle's high 26 bars back (its default wick comparison); the higher-timeframe cloud
# filter is off by default. The event is the bar that state turns true.
def kawaii_ichimoku(o, h, l, c, v, tenkan=9, kijun=26, senkou=52, off=26):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < senkou + off + 2: return out
    def rmax(x, k):
        o_ = np.full(m, np.nan)
        for i in range(k-1, m): o_[i] = x[i-k+1:i+1].max()
        return o_
    def rmin(x, k):
        o_ = np.full(m, np.nan)
        for i in range(k-1, m): o_[i] = x[i-k+1:i+1].min()
        return o_
    ten = (rmax(h, tenkan)+rmin(l, tenkan))/2.0
    kij = (rmax(h, kijun)+rmin(l, kijun))/2.0
    sa = (ten + kij)/2.0
    sb = (rmax(h, senkou)+rmin(l, senkou))/2.0
    state = np.zeros(m, dtype=bool)
    for i in range(senkou + off, m):
        if not (np.isfinite(ten[i]) and np.isfinite(kij[i]) and np.isfinite(sa[i]) and np.isfinite(sb[i])):
            continue
        state[i] = (c[i] > max(sa[i], sb[i])) and (ten[i] > kij[i]) and (c[i] > h[i-off])
    for i in range(1, m):
        if state[i] and not state[i-1]: out[i] = True
    return out


# gmZNNnDJ - MA Gap Mix
# PINE SOURCE PORT. The source is ohlc4 and the blend is the plain average of every ticked gap,
# each (fast - slow)/slow*100. Ticked by default: 9/26 EMA, 20/55 EMA, 50/200 SMA and price
# against its own 20 average. The signal is the blend crossing above zero.
def ma_gap_mix(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    src = (o + h + l + c)/4.0
    pairs = [(9, 26, True), (20, 55, True), (50, 200, False), (1, 20, True)]
    gaps = []
    for fast, slow, is_ema in pairs:
        if fast == 1: f = src
        elif is_ema: f = _ema(src, fast)
        else: f = _sma(src, fast)
        sl = _ema(src, slow) if is_ema else _sma(src, slow)
        g = np.full(m, np.nan)
        ok = np.isfinite(f) & np.isfinite(sl) & (sl != 0)
        g[ok] = (f[ok]-sl[ok])/sl[ok]*100.0
        gaps.append(g)
    G = np.vstack(gaps)
    with np.errstate(all='ignore'):
        blend = np.nanmean(G, axis=0)
    for i in range(1, m):
        if np.isfinite(blend[i]) and np.isfinite(blend[i-1]) and blend[i-1] <= 0 < blend[i]:
            out[i] = True
    return out


# AQZIHzhv - Market Structure Breaks (BOS & CHoCH)
# DESCRIPTION READING of the break logic, with the source's pivot length (6 bars). A close above
# the latest confirmed swing high while the last break was to the downside is the CHoCH up, and
# that is the long event. The script's level-tracking state machine, its rails and its table are
# not reproduced.
def bos_choch(o, h, l, c, v, length=6):
    m = len(c); out = np.zeros(m, dtype=bool)
    highpiv = [i for i in range(length, m-length) if h[i] == h[i-length:i+length+1].max()]
    lowpiv = [i for i in range(length, m-length) if l[i] == l[i-length:i+length+1].min()]
    up = False; hi_i = 0; lo_i = 0; last_hi = None; last_lo = None
    for i in range(m):
        while hi_i < len(highpiv) and highpiv[hi_i] + length < i:
            last_hi = highpiv[hi_i]; hi_i += 1
        while lo_i < len(lowpiv) and lowpiv[lo_i] + length < i:
            last_lo = lowpiv[lo_i]; lo_i += 1
        if last_hi is None or last_lo is None: continue
        if c[i] > h[last_hi]:
            if not up: out[i] = True
            up = True; last_hi = None
        elif c[i] < l[last_lo]:
            up = False; last_lo = None
    return out


# hlAOmpVM - Real vs Fake CHoCH (Close Confirmation)
# PINE SOURCE PORT: swing length 5 and two consecutive closes beyond the protected swing high,
# which is the script's own anti-fake filter. The event is that confirmation.
def choch_close_confirmed(o, h, l, c, v, length=5, need=2):
    m = len(c); out = np.zeros(m, dtype=bool)
    highpiv = [i for i in range(length, m-length) if h[i] == h[i-length:i+length+1].max()]
    lowpiv = [i for i in range(length, m-length) if l[i] == l[i-length:i+length+1].min()]
    up = False; hi_i = lo_i = 0; last_hi = last_lo = None; run = 0
    for i in range(m):
        while hi_i < len(highpiv) and highpiv[hi_i] + length < i:
            last_hi = highpiv[hi_i]; hi_i += 1
        while lo_i < len(lowpiv) and lowpiv[lo_i] + length < i:
            last_lo = lowpiv[lo_i]; lo_i += 1
        if last_hi is None or last_lo is None: continue
        if c[i] > h[last_hi]:
            run += 1
            if not up and run >= need:
                out[i] = True; up = True; run = 0; last_hi = None
        else:
            run = 0
            if c[i] < l[last_lo]:
                up = False; last_lo = None
    return out


# 0qVOEmYt - RSI Divergence - Confirmation Profile
# PINE SOURCE PORT: RSI(14), pivots 5/5, 60-bar maximum separation, minimum RSI difference 2.0,
# and both regular and hidden divergences (the script's mode default is Both). The event is the
# confirmation bar of the second pivot, which is the moment the script says the divergence
# becomes observable.
def rsi_divergence(o, h, l, c, v, length=5, min_diff=2.0, max_sep=60):
    m = len(c); out = np.zeros(m, dtype=bool)
    r = _rsi(c, 14)
    lows = [i for i in range(length, m-length) if l[i] == l[i-length:i+length+1].min()]
    for k in range(1, len(lows)):
        p1, p2 = lows[k-1], lows[k]
        if p2 - p1 > max_sep: continue
        if not (np.isfinite(r[p1]) and np.isfinite(r[p2])): continue
        regular = l[p2] < l[p1] and r[p2] > r[p1] + min_diff
        hidden = l[p2] > l[p1] and r[p2] < r[p1] - min_diff
        if regular or hidden:
            j = p2 + length
            if j < m: out[j] = True
    return out


# CyxUdqnp - Shockwave [TradeIQ]
# PINE SOURCE PORT. mv = |close - close[3]|; norm = sma(mv, 50) one bar back; rv = volume /
# sma(volume, 20) one bar back. A shock is uu = mv/norm >= 2.5 with rv >= 1.5 and the close
# beyond the shock line, whose speed is driven by the accumulated energy of the shocks. A buy
# signal is a shock in the up direction that flips the direction state, and only above the 200
# EMA (the script's trend filter, on by default).
def shockwave(o, h, l, c, v, K=2.5, volK=1.5, normN=50, emaLen=200):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < 260: return out
    mv = np.zeros(m); mv[3:] = np.abs(c[3:] - c[:-3])
    norm = _sma(mv, normN)
    volA = _sma(v, 20)
    emaT = _ema(c, emaLen)
    en = 0.0; ln = c[0]; dirS = 0
    for i in range(3, m):
        if not np.isfinite(norm[i-1]) or norm[i-1] <= 0: continue
        uu = mv[i]/norm[i-1]
        rv = v[i]/volA[i-1] if (np.isfinite(volA[i-1]) and volA[i-1] > 0) else 0.0
        en = max(0.0, max(en*0.85, min(4.0, uu-1)*(1.0 if rv >= 1 else 0.6)))
        ln = ln + (0.04 + 0.31*min(1.0, en/3.0))*(c[i]-ln)
        chg = c[i] - c[i-3]
        if chg == 0: continue
        d = 1 if chg > 0 else -1
        if uu >= K and rv >= volK and (c[i]-ln)*d > 0:
            if d != dirS:
                dirS = d
                if d > 0 and np.isfinite(emaT[i]) and c[i] > emaT[i]:
                    out[i] = True
    return out


# FN5rbVvJ - TTM Trend Candles (Wick colored)
# PINE SOURCE PORT: a candle is blue when the close is above the simple average of hl2 over 6
# bars. The long signal is its strong alert, two consecutive blue candles that both closed in the
# top 20% of their range; the event is the second candle.
def ttm_trend_candles(o, h, l, c, v, n=6, strong=0.8):
    m = len(c); out = np.zeros(m, dtype=bool)
    med = (h + l) / 2.0; avg = _sma(med, n)
    blue = np.zeros(m, dtype=bool); strongbar = np.zeros(m, dtype=bool)
    for i in range(n, m):
        if not np.isfinite(avg[i]): continue
        blue[i] = c[i] > avg[i]
        rng = h[i] - l[i]
        strongbar[i] = rng > 0 and (c[i] - l[i]) / rng > strong
    for i in range(1, m):
        if blue[i] and blue[i-1] and strongbar[i] and strongbar[i-1]: out[i] = True
    return out


# Vq7RRlzN - Weinstein Stage Analysis + Mansfield RS
# PINE SOURCE PORT of the stage test: weekly bars (five sessions, how the EGX week runs), a
# 30-week SMA, the slope over 4 weeks required to be at least 0.5% in total, a new trend needing
# a 1% buffer above the average, and two consecutive weekly observations before the stage is
# confirmed. The event is the session of the confirming week. Mansfield RS needs the benchmark
# index, which the panel does not carry, so that half is absent.
def weinstein_stage2(o, h, l, c, v, maLen=30, slopeLen=4, minSlope=0.5, band=1.0, persistence=2):
    m = len(c); out = np.zeros(m, dtype=bool)
    nw = m // 5
    if nw < maLen + slopeLen + persistence + 1: return out
    wclose = np.array([c[min(m-1, (k+1)*5-1)] for k in range(nw)])
    ma = _sma(wclose, maLen)
    ok = np.zeros(nw, dtype=bool)
    for k in range(maLen + slopeLen, nw):
        if not np.isfinite(ma[k]) or not np.isfinite(ma[k-slopeLen]) or ma[k-slopeLen] <= 0: continue
        slope = (ma[k]-ma[k-slopeLen])/ma[k-slopeLen]*100.0
        ok[k] = (slope >= minSlope) and (wclose[k] > ma[k]*(1.0+band/100.0))
    run = 0
    for k in range(nw):
        run = run + 1 if ok[k] else 0
        if run == persistence:
            out[min(m-1, (k+1)*5-1)] = True
    return out


# i4LESAAL - Power Bar Finder
# PINE SOURCE PORT: body = |close - open|, avgBody = sma(body, 50), and a bullish power bar is a
# green candle whose body is at least 3.0 times that average (the script's defaults).
def power_bar(o, h, l, c, v, n=50, mult=3.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    body = np.abs(c - o); avg = _sma(body, n)
    for i in range(n, m):
        if not np.isfinite(avg[i]) or avg[i] <= 0: continue
        if c[i] > o[i] and body[i] >= mult*avg[i]: out[i] = True
    return out


# YqtzxI1X - Two Keltner Curves with Baseline Cross
# PINE SOURCE PORT: basisB (EMA 4) crossing above basisA (EMA 20) is the golden cross.
def keltner_baseline_cross(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    f = _ema(c, 4); s = _ema(c, 20)
    for i in range(1, m):
        if not (np.isfinite(f[i]) and np.isfinite(s[i]) and np.isfinite(f[i-1]) and np.isfinite(s[i-1])):
            continue
        if f[i-1] <= s[i-1] and f[i] > s[i]: out[i] = True
    return out


# Xo7OdNgf - Net Drift Ratio (NDR)
# PINE SOURCE PORT. P = average(r)/average(|r|) over 21 bars (SMA) clipped to [-1,1]; signal =
# SMA(P,9); trend threshold 0.30 with a fade level at half of it. The regime is a state machine:
# a BULL regime ends when P crosses below the signal or fades under 0.15, and starts when P is
# above 0.30 (one bar to confirm) and the lock left by a cross-exit has cleared. The event is the
# bar the BULL regime starts.
def ndr_bull(o, h, l, c, v, length=21, thr=0.30, siglen=9, exitfrac=0.50, confirm=1):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < length + siglen + 2: return out
    r = np.zeros(m)
    prev = np.where(c[:-1] != 0, c[:-1], 1.0)
    r[1:] = np.where(c[:-1] != 0, (c[1:]-c[:-1])/np.abs(prev), 0.0)
    n = _sma(r, length); t = _sma(np.abs(r), length)
    P = np.full(m, np.nan)
    for i in range(m):
        if np.isfinite(n[i]) and np.isfinite(t[i]) and t[i] > 0:
            P[i] = max(-1.0, min(1.0, n[i]/t[i]))
    sig = _sma(np.nan_to_num(P, nan=0.0), siglen)
    rg = 0; bull_lock = False; cnt = 0
    for i in range(1, m):
        if not np.isfinite(P[i]) or not np.isfinite(sig[i]): continue
        want_bull = P[i] > thr
        x_dn = P[i] < sig[i] and P[i-1] >= sig[i-1]
        if rg == 1 and (P[i] < thr*exitfrac or x_dn): rg = 0
        if x_dn and want_bull: bull_lock = True
        if not want_bull: bull_lock = False
        cnt = cnt + 1 if (want_bull and not bull_lock) else 0
        if cnt >= confirm: rg = 1
        if rg == 1 and want_bull and cnt >= confirm: out[i] = True
    return out


# OpzHJ2ia - First Part vs Last Part: A Forward Test on Your Own Chart
# PINE SOURCE PORT: the rule it tests is long when the close crosses above a 50-session SMA
# (its default length). Its split-date accounting is the script's own forward test, not an entry.
def sma_cross_up(o, h, l, c, v, n=50):
    m = len(c); out = np.zeros(m, dtype=bool)
    s = _sma(c, n)
    for i in range(1, m):
        if not (np.isfinite(s[i]) and np.isfinite(s[i-1])): continue
        if c[i-1] <= s[i-1] and c[i] > s[i]: out[i] = True
    return out


# 6bvNaqRs - Change in State of Delivery (CISD)
# PINE SOURCE PORT. A bullish CISD is the run of down-closed candles whose low is the lowest low
# of the last 10 bars when the run ends, and the first close above the open of the run's first
# candle within 20 bars. The event is that close.
def cisd(o, h, l, c, v, swingN=10, window=20):
    m = len(c); out = np.zeros(m, dtype=bool)
    i = 1
    while i < m:
        if c[i] < o[i]:
            j = i
            while j + 1 < m and c[j+1] < o[j+1]: j += 1
            if l[i:j+1].min() <= l[max(0, j-swingN+1):j+1].min():
                lvl = o[i]
                for k in range(j+1, min(m, j+1+window)):
                    if c[k] > lvl:
                        out[k] = True; break
            i = j + 1
        else:
            i += 1
    return out


# 2QWeQmfO - Market Structure (BOS / CHoCH / MSB)
# PINE SOURCE PORT of the swing layer: pivots of 10 bars, break confirmed on the close. A close
# above the latest unbroken swing high while the trend is down is the bullish CHoCH it labels.
# Its internal-structure layer, order blocks and fair value gaps are not part of the event.
def msb_choch(o, h, l, c, v, length=10):
    return bos_choch(o, h, l, c, v, length=length)


# UdGxQHU6 - Gear Shift - Market Structure BOS/CHoCH [CUAT]
# PINE SOURCE PORT of the swing layer: 10-bar swings, break confirmed on the close, no minimum
# ATR distance. The swing CHoCH up is the long event; the internal layer and the stats panel are
# not part of it.
def gear_shift_choch(o, h, l, c, v, length=10):
    return bos_choch(o, h, l, c, v, length=length)


# FJu2lrvy - Itsayans Thunder Candle
# PINE SOURCE PORT. A bullish thunder candle is a green candle whose body opens below and closes
# above all four of the 5, 9 and 15 EMAs and the 20 SMA, with the close also above the 50 EMA.
def thunder_candle(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    e5 = _ema(c, 5); e9 = _ema(c, 9); e15 = _ema(c, 15); s20 = _sma(c, 20); e50 = _ema(c, 50)
    for i in range(50, m):
        if not all(np.isfinite(x[i]) for x in (e5, e9, e15, s20, e50)): continue
        if (c[i] > o[i] and o[i] < e5[i] and c[i] > e5[i]
                and o[i] < e9[i] and c[i] > e9[i]
                and o[i] < e15[i] and c[i] > e15[i]
                and o[i] < s20[i] and c[i] > s20[i]
                and c[i] > e50[i]):
            out[i] = True
    return out


# YL3IoseV - Kernel Regression Bands [Badr Edge]
# PINE SOURCE PORT: Gaussian-kernel weighted regression over a 60-bar window with an 8-bar
# bandwidth, bands at 1.5 and 3.0 times the average absolute error over 60 bars. The event is
# the first session price reaches the lower outer (3x) band from above, which is the touch the
# script marks; its 8-bar return-to-centre test is its scoreboard.
def kernel_band_touch(o, h, l, c, v, n=60, bw=8.0, outer=3.0, errLen=60):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < n + errLen: return out
    x = np.arange(n); w = np.exp(-0.5*((x - (n-1)/2.0)/bw)**2)
    errs = np.full(m, np.nan); cent = np.full(m, np.nan)
    for i in range(n-1, m):
        y = c[i-n+1:i+1]
        if not np.all(np.isfinite(y)): continue
        sw = w.sum(); xb = (w*x).sum()/sw; yb = (w*y).sum()/sw
        var = (w*(x-xb)**2).sum()
        if var <= 0: continue
        slope = (w*(x-xb)*(y-yb)).sum()/var
        fit = yb + slope*(x-xb)
        cent[i] = fit[-1]; errs[i] = float(np.abs(y - fit).mean())
    for i in range(1, m):
        if not np.isfinite(cent[i]) or not np.isfinite(errs[i-1]): continue
        e = errs[max(0, i-errLen+1):i+1]; e = e[np.isfinite(e)]
        if e.size < errLen: continue
        lo = cent[i] - outer*e.mean(); lo0 = cent[i-1] - outer*errs[i-1]
        if np.isfinite(lo0) and c[i] < lo and c[i-1] >= lo0:
            out[i] = True
    return out


# MZN8CIGL - Auto Cup & Handle [ITA]
# PINE SOURCE PARAMETERS (pivot 5, rims within 5%, 30 to 200 bars, depth 8-35%, roundness >= 50,
# handle at most 30 bars): two swing highs within 5% with no high between them above the lower
# rim, a cup low giving a depth in range, the roundness score the script defines (40% from where
# the low sits, 60% from the share of closes in the bottom third), the handle staying in the upper
# half, and a close above the right rim within 30 bars. The event is that breakout close.
def cup_handle(o, h, l, c, v, piv=5, tol=0.05, dmin=0.08, dmax=0.35, minscore=50, handle_max=30):
    m = len(c); out = np.zeros(m, dtype=bool)
    hi, _ = _pivots(h, l, piv, piv)
    for a in range(len(hi)):
        r1 = hi[a]
        for b in range(a+1, len(hi)):
            r2 = hi[b]
            if r2 - r1 < 30: continue
            if r2 - r1 > 200: break
            rim_lo = min(h[r1], h[r2])
            if abs(h[r2] - h[r1]) / rim_lo > tol: continue
            if h[r1+1:r2].size and h[r1+1:r2].max() > rim_lo: continue
            cup_low = l[r1:r2+1].min(); depth = (rim_lo - cup_low) / rim_lo
            if not (dmin <= depth <= dmax): continue
            k = int(np.argmin(l[r1:r2+1])); pos = k / float(r2 - r1)
            sp = 40.0 if 0.3 <= pos <= 0.7 else max(0.0, 40.0*(1 - (abs(pos-0.5)-0.2)/0.3))
            third = cup_low + (rim_lo - cup_low)/3.0
            share = float((c[r1:r2+1] <= third).mean())
            if sp + 60.0*min(1.0, share/0.5) < minscore: continue
            mid = (rim_lo + cup_low)/2.0
            for i in range(r2+1, min(m, r2+1+handle_max)):
                if c[i] < mid: break
                if c[i] > h[r2]:
                    out[i] = True; break
            else:
                continue
            break
    return out


# 12PrFd2Q / gcKT4xDB - double (and triple) bottom neckline break
# DESCRIPTION READING with the source's three swing scales (6/12/24 bars before, 2/4/8 after).
# Two swing lows 10 to 150 bars apart, differing by at most 15% of the height, height at least
# 3 ATR, no bar between them below the lower low, and a swing high before the first low above the
# neckline. The event is the first close above the neckline. gcKT4xDB publishes no swing sizes, so
# it runs this same test; its break-rate table is its own reporting.
def _double_bottom_one(o, h, l, c, v, before=6, after=2, tol=0.15, minatr=3.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < 30: return out
    a14 = _atr(h, l, c, 14)
    hi, lo = _pivots(h, l, before, after)
    for a in range(len(lo)):
        b1 = lo[a]
        for b in range(a+1, len(lo)):
            b2 = lo[b]
            if b2 - b1 < 10: continue
            if b2 - b1 > 150: break
            if b1 + 1 >= b2: continue
            neck = h[b1+1:b2].max()
            if not np.isfinite(neck): continue
            low2 = min(l[b1], l[b2]); height = neck - low2
            if height <= 0: continue
            if not np.isfinite(a14[b2]) or height < minatr*a14[b2]: continue
            if abs(l[b2] - l[b1]) > tol*height: continue
            if l[b1:b2+1].min() < low2: continue
            prev = [x for x in hi if x < b1]
            if not prev or h[prev[-1]] <= neck: continue
            span = max(int(1.5*(b2 - b1)), 5)
            for i in range(b2+after, min(m, b2+after+span)):
                if c[i] > neck:
                    out[i] = True; break
    return out


def double_bottom_break(o, h, l, c, v, scales=((6, 2), (12, 4), (24, 8)), tol=0.15, minatr=3.0):
    out = np.zeros(len(c), dtype=bool)
    for _b, _a in scales:
        out |= _double_bottom_one(o, h, l, c, v, _b, _a, tol, minatr)
    return out


def double_bottom_break_fc(o, h, l, c, v):
    return double_bottom_break(o, h, l, c, v)


# Ays45bdt - Chart Patterns: Head and Shoulders [Saikix]
# DESCRIPTION READING with the source's three swing scales. Inverse head and shoulders: six
# alternating swings, the head below both shoulders by at least 10% of the height, shoulders
# within 30%, both shoulders below the neckline, neither side of the head more than twice the
# other, height at least 3 ATR, 10 to 200 bars shoulder to shoulder. The event is the first close
# above the (possibly sloping) neckline within 1.5 times the head-to-shoulder bars.
def _inverse_hs_one(o, h, l, c, v, before=6, after=2, minatr=3.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < 40: return out
    a14 = _atr(h, l, c, 14)
    hi, lo = _pivots(h, l, before, after)
    sw = sorted([(i, 1) for i in hi] + [(i, -1) for i in lo])
    alt = []
    for i, t in sw:
        if alt and alt[-1][1] == t:
            if t == 1 and h[i] > h[alt[-1][0]]: alt[-1] = (i, t)
            if t == -1 and l[i] < l[alt[-1][0]]: alt[-1] = (i, t)
        else:
            alt.append((i, t))
    for k in range(len(alt) - 5):
        seq = alt[k:k+6]
        if [t for _, t in seq] != [1, -1, 1, -1, 1, -1]: continue
        start, ls, ap1, head, ap2, rs = [i for i, _ in seq]
        if not (10 <= rs - ls <= 200): continue
        if not np.isfinite(a14[rs]): continue
        nl1 = h[ap1]; nl2 = h[ap2]
        def neck_at(x, nl1=nl1, nl2=nl2, ap1=ap1, ap2=ap2):
            if ap2 == ap1: return nl1
            return nl1 + (nl2 - nl1)*(x - ap1)/float(ap2 - ap1)
        head_low = l[head]; height = neck_at(head) - head_low
        if height <= 0 or height < minatr*a14[rs]: continue
        if not (l[ls] > head_low + 0.10*height and l[rs] > head_low + 0.10*height): continue
        if abs(l[ls] - l[rs]) > 0.30*height: continue
        if not (l[ls] < neck_at(ls) and l[rs] < neck_at(rs)): continue
        if max(head-ls, rs-head) > 2*min(head-ls, rs-head): continue
        if not (h[start] > nl1): continue
        lim = int(1.5*max(rs-head, 5))
        for i in range(rs+after, min(m, rs+after+lim)):
            if c[i] > neck_at(i):
                out[i] = True; break
    return out


def inverse_hs_break(o, h, l, c, v, scales=((6, 2), (12, 4), (24, 8)), minatr=3.0):
    out = np.zeros(len(c), dtype=bool)
    for _b, _a in scales:
        out |= _inverse_hs_one(o, h, l, c, v, _b, _a, minatr)
    return out


# HmncKUQc - Eye Candle Patterns [EyeAlgo]
# DESCRIPTION READING of the script's confirmation step, which is its signal: a bullish candle
# pattern is confirmed when a later candle within 3 bars closes beyond the pattern's high. Seven
# of its 18 patterns are bullish and are the ones reproduced: bullish engulfing, hammer, inverted
# hammer, morning star, piercing line, bullish harami and a bullish tweezer bottom. The 0-100
# score, its targets and its Echo band are its reporting.
def eye_candle_confirmed(o, h, l, c, v, window=3):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < 4: return out
    for p in range(2, m-1):
        body = abs(c[p]-o[p]); rng = max(h[p]-l[p], 1e-12)
        pb = abs(c[p-1]-o[p-1])
        up = c[p] > o[p]
        lower = min(o[p], c[p]) - l[p]; upper = h[p] - max(o[p], c[p])
        pat = False
        if up and c[p-1] < o[p-1] and c[p] >= o[p-1] and o[p] <= c[p-1] and body > pb: pat = True
        if lower >= 2*body and upper <= max(body, 0.1*rng): pat = True
        if upper >= 2*body and lower <= max(body, 0.1*rng): pat = True
        if up and c[p-1] < o[p-1] and c[p] > (o[p-1]+c[p-1])/2.0 and o[p] < c[p-1]: pat = True
        if up and c[p-1] < o[p-1] and o[p] >= min(o[p-1], c[p-1]) and c[p] <= max(o[p-1], c[p-1]):
            pat = True
        if p >= 2 and c[p-2] < o[p-2] and abs(c[p-1]-o[p-1]) < 0.5*pb and up and c[p] > (o[p-2]+c[p-2])/2.0:
            pat = True
        if l[p-1] == l[p] and up: pat = True
        if not pat: continue
        lvl = h[p]
        for i in range(p+1, min(m, p+1+window)):
            if c[i] > lvl:
                out[i] = True; break
    return out


# xh8dEFW8 - Trend Strength Mesh
# PINE SOURCE PORT. The Trend Strength Index is ta.correlation(close, bar_index, len): the
# correlation between price and time over the window. Twelve lengths run at once (8 to 52 step 4,
# the script's defaults). The event is the script's own long alert: the first bar on which all
# twelve lines are above zero. Correlation with time is unchanged by an affine shift of the
# index, so the rolling sums use the absolute bar index.
def _corr_time(y, n):
    m = len(y); out = np.full(m, np.nan)
    if m < n: return out
    j = np.arange(m, dtype=float)
    ok = np.isfinite(y)
    yv = np.where(ok, y, 0.0)
    cs = lambda a: np.concatenate([[0.0], np.cumsum(a)])
    Sx = cs(j); Sxx = cs(j*j); Sy = cs(yv); Syy = cs(yv*yv); Sxy = cs(j*yv); C = cs(ok.astype(float))
    for i in range(n-1, m):
        a, b = i-n+1, i+1
        if C[b]-C[a] < n: continue
        sx = Sx[b]-Sx[a]; sxx = Sxx[b]-Sxx[a]; sy = Sy[b]-Sy[a]
        syy = Syy[b]-Syy[a]; sxy = Sxy[b]-Sxy[a]
        vx = n*sxx - sx*sx; vy = n*syy - sy*sy
        if vx <= 0 or vy <= 0: continue
        out[i] = (n*sxy - sx*sy) / np.sqrt(vx*vy)
    return out


def tsm_all_up(o, h, l, c, v, first=8, step=4):
    m = len(c); out = np.zeros(m, dtype=bool)
    lens = [first + step*k for k in range(12)]
    grid = np.vstack([_corr_time(c, n) for n in lens])
    with np.errstate(invalid='ignore'):
        up = grid > 0
    allup = up.all(axis=0) & np.isfinite(grid).all(axis=0)
    for i in range(1, m):
        if allup[i] and not allup[i-1]: out[i] = True
    return out


# xNUJP2R0 - Standard Deviation Mesh
# PINE SOURCE PORT. Twelve z-score lines of the close, lookbacks 20 to 130 step 10 (its defaults),
# each z = (close - mean)/stdev over its own window. The event is the script's own long alert: the
# first bar on which all twelve z-scores are above their average, that is above zero.
def _zscore(x, n):
    m = len(x); out = np.full(m, np.nan)
    if m < n: return out
    cs = np.concatenate([[0.0], np.cumsum(np.nan_to_num(x, nan=0.0))])
    cs2 = np.concatenate([[0.0], np.cumsum(np.nan_to_num(x, nan=0.0)**2)])
    for i in range(n-1, m):
        s = cs[i+1]-cs[i+1-n]; s2 = cs2[i+1]-cs2[i+1-n]
        mu = s/n; var = s2/n - mu*mu
        if var <= 0: continue
        out[i] = (x[i]-mu)/np.sqrt(var)
    return out


def sdmesh_all_up(o, h, l, c, v, first=20, step=10):
    m = len(c); out = np.zeros(m, dtype=bool)
    lens = [first + step*k for k in range(12)]
    grid = np.vstack([_zscore(c, n) for n in lens])
    allup = np.isfinite(grid).all(axis=0) & (grid > 0).all(axis=0)
    for i in range(1, m):
        if allup[i] and not allup[i-1]: out[i] = True
    return out


# WtcqNOBY - Entropy Weighted MA + Kalman Filter
# PINE SOURCE PORT. Normalized Shannon entropy of the log returns over 36 bars in 10 bins,
# smoothed with a 6-bar EMA, sets the EWMA alpha between 0.04 (chaotic) and 0.45 (orderly); a
# Kalman tracker with base gain 0.10 is blended 55/45 with that EWMA, and the slope of the blend
# is the trend read. Low entropy is <= 0.55, or a strong directional move (net six-bar move
# beyond 1.25 ATR in the slope's direction). The event is the script's long alert: low entropy
# with the slope crossing above zero.
def entropy_kalman_bull(o, h, l, c, v, entLen=36, entBins=10, entSmooth=6, fastAlpha=0.45,
                        slowAlpha=0.04, kalGain=0.10, kalBlend=0.55, lowEnt=0.55, highEnt=0.82,
                        trendStrength=1.25):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < entLen + 10: return out
    ret = np.zeros(m)
    for i in range(1, m):
        if c[i-1] > 0 and c[i] > 0: ret[i] = np.log(c[i]/c[i-1])
    ent = np.full(m, 0.5)
    maxH = np.log(float(entBins))
    for i in range(entLen-1, m):
        w = ret[i-entLen+1:i+1]
        lo = w.min(); hi = w.max(); span = hi-lo
        if span <= 1e-12: continue
        idx = np.clip(((w-lo)/span*entBins).astype(int), 0, entBins-1)
        cnt = np.bincount(idx, minlength=entBins)
        p = cnt[cnt > 0]/float(entLen)
        ent[i] = min(1.0, max(0.0, float(-(p*np.log(p)).sum())/maxH))
    entS = _ema(ent, entSmooth)
    a14 = _atr(h, l, c, 14)
    ewma = c[0]; kal = c[0]; prev_slope = 0.0; prev_combo = c[0]
    for i in range(entLen, m):
        if not np.isfinite(entS[i]) or not np.isfinite(a14[i]): continue
        order = 1.0 - entS[i]
        alpha = slowAlpha + (fastAlpha - slowAlpha)*order
        ewma = ewma + alpha*(c[i]-ewma)
        dyn = kalGain*(0.40 + 0.60*order)
        kal = kal + dyn*(c[i]-kal)
        combo = (1.0-kalBlend)*ewma + kalBlend*kal
        slope = combo - prev_combo
        prev_combo = combo
        netMove = c[i] - c[max(0, i-6)]
        strongBull = (netMove > a14[i]*trendStrength) and slope > 0
        strongBear = (netMove < -a14[i]*trendStrength) and slope < 0
        low = (entS[i] <= lowEnt) or strongBull or strongBear
        if low and prev_slope <= 0 < slope: out[i] = True
        prev_slope = slope
    return out


# jvOXOLGb - Gaussian Forecast Disparity Oscillator
# PINE SOURCE PORT. A Gaussian-weighted regression of log price over 50 bars (sigma 15) is fitted
# to the prior bars only, giving the expected price for the current bar; the surprise is the
# prediction error divided by the regression's residual volatility, and its EWMA volatility (50)
# sets the band at 1.9 times. The event is the script's Bullish Signal: the state flipping to
# bullish when the surprise rises above that band.
def gfd_bullish(o, h, l, c, v, length=50, sigma=15.0, upperMult=1.9):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < length + 10: return out
    lp = np.where(c > 0, np.log(np.where(c > 0, c, 1.0)), np.nan)
    i_arr = np.arange(1, length+1, dtype=float)
    w = np.exp(-0.5*((i_arr - 1)/sigma)**2)
    wsum = w.sum()
    x = -i_arr
    meanX = float((w*x).sum()/wsum)
    varX = float((w*(x-meanX)**2).sum())
    surprise = np.full(m, np.nan)
    for i in range(length, m):
        y = lp[i-length:i][::-1]
        if not np.all(np.isfinite(y)): continue
        meanY = float((w*y).sum()/wsum)
        cov = float((w*(x-meanX)*(y-meanY)).sum())
        slope = cov/varX if varX > 0 else np.nan
        if not np.isfinite(slope): continue
        intercept = meanY - slope*meanX
        resid = y - (intercept + slope*x)
        rv = float(np.sqrt((w*resid**2).sum()/wsum))
        if rv <= 1e-9: continue
        surprise[i] = (lp[i] - intercept)/rv
    e2 = _ema(np.nan_to_num(surprise**2, nan=0.0), length)
    state = 0
    for i in range(length+1, m):
        if not np.isfinite(surprise[i]) or not np.isfinite(e2[i-1]): continue
        band = np.sqrt(e2[i-1])*upperMult
        bull = surprise[i] > band
        prev = state
        if bull: state = 1
        elif surprise[i] < -np.sqrt(e2[i-1])*1.5: state = -1
        if state == 1 and prev != 1: out[i] = True
    return out


def _alma(x, n, offset=0.85, sigma=6.0):
    """Arnaud Legoux moving average, as ta.alma: weights exp(-((i-m)^2)/(2s^2)) with m = offset*(n-1)
    and s = n/sigma, applied to the most recent bar first. Computed by FFT convolution."""
    L = len(x); out = np.full(L, np.nan)
    if L < n or n < 1: return out
    m = offset*(n-1); s = n/sigma
    j = np.arange(n)
    w = np.exp(-((j-m)**2)/(2*s*s)); w = w/w.sum()
    nfft = 1 << int(np.ceil(np.log2(L+n)))
    y = np.fft.irfft(np.fft.rfft(x, nfft)*np.fft.rfft(w, nfft), nfft)[:L]
    out[n-1:] = y[n-1:]
    return out


# OJTfvvKx - Pat Ink Guppy: Traders vs Investors
# PINE SOURCE PORT of the state the alert names. The default preset is Fibo 3-610 (traders 3, 5,
# 8, 13, 21, 34; investors 55, 89, 144, 233, 377, 610) and the default average type is ALMA at
# offset 0.85, sigma 6. The state is 1 when every trader line is above every investor line, -1
# when the reverse, 0 when they overlap, and it needs at least two investor lines to exist. The
# event is the bar the state becomes 1. The fan-width and slope readings in its panel are not
# part of the event.
def guppy_traders_above(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    tr = [3, 5, 8, 13, 21, 34]; inv = [55, 89, 144, 233, 377, 610]
    tlines = np.vstack([_alma(c, n) for n in tr])
    ilines = np.vstack([_alma(c, n) for n in inv])
    state = np.zeros(m, dtype=int)
    for i in range(m):
        ti = tlines[:, i]; ii = ilines[:, i]
        if not np.all(np.isfinite(ti)): continue
        fin = ii[np.isfinite(ii)]
        if fin.size < 2: continue
        if ti.min() > fin.max(): state[i] = 1
        elif ti.max() < fin.min(): state[i] = -1
    for i in range(1, m):
        if state[i] == 1 and state[i-1] != 1: out[i] = True
    return out


EVENTS = {
    'OJTfvvKx': guppy_traders_above,
    'jvOXOLGb': gfd_bullish,
    'WtcqNOBY': entropy_kalman_bull,
    'xNUJP2R0': sdmesh_all_up,
    'xh8dEFW8': tsm_all_up,
    '9hJzElOK': cdl_patterns,
    '9FOD5gH2': cerlogic_trend,
    'swNNIEuE': cpr_narrow,
    'hHqIAEwH': dawn_rejection,
    'Oe805vBO': kawaii_ichimoku,
    'gmZNNnDJ': ma_gap_mix,
    'AQZIHzhv': bos_choch,
    'hlAOmpVM': choch_close_confirmed,
    '0qVOEmYt': rsi_divergence,
    'CyxUdqnp': shockwave,
    'FN5rbVvJ': ttm_trend_candles,
    'Vq7RRlzN': weinstein_stage2,
    'i4LESAAL': power_bar,
    'YqtzxI1X': keltner_baseline_cross,
    'Xo7OdNgf': ndr_bull,
    'OpzHJ2ia': sma_cross_up,
    '6bvNaqRs': cisd,
    '2QWeQmfO': msb_choch,
    'UdGxQHU6': gear_shift_choch,
    'FJu2lrvy': thunder_candle,
    'YL3IoseV': kernel_band_touch,
    'MZN8CIGL': cup_handle,
    '12PrFd2Q': double_bottom_break,
    'gcKT4xDB': double_bottom_break_fc,
    'Ays45bdt': inverse_hs_break,
    'HmncKUQc': eye_candle_confirmed,
}
