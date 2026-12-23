#!/usr/bin/env python3
"""measure-w3.py - catalogue rows 501-748 (worker 3), one rule per script.

Every rule is our implementation of the script's published description on the EGX daily
panel, long side only. Where a description carries a part we do not reproduce, the note
says which part. Registered under the 8-character catalogue id.
"""
import numpy as np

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

# 9hJzElOK - Candlestick Patterns (Engulfing, Pin Bar, Doji & Stats)
# The script marks eight patterns on closed bars and then scores each one. Long side only,
# so the event is a bar carrying any of the four bullish patterns it defines: bullish
# engulfing, hammer (pin), morning star, bullish harami. Candles under 0.5 ATR are ignored,
# as the script ignores them. The script's own ATR follow-through test is its scoreboard,
# not an entry, so it is not reproduced; the doji is directionless and is not an entry.
def cdl_patterns(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    a = _atr(h, l, c, 14)
    for i in range(2, m):
        if not np.isfinite(a[i]) or a[i] <= 0: continue
        rng = max(h[i]-l[i], 1e-12); body = abs(c[i]-o[i])
        if rng < 0.5*a[i]: continue
        up = c[i] > o[i]; dn = c[i] < o[i]
        pb = abs(c[i-1]-o[i-1]); pup = c[i-1] > o[i-1]; pdn = c[i-1] < o[i-1]
        lower = min(o[i], c[i]) - l[i]; upper = h[i] - max(o[i], c[i])
        eng = up and pdn and c[i] >= o[i-1] and o[i] <= c[i-1] and body > pb
        pin = lower >= 2*body and lower >= 0.6*rng and upper <= body
        star = (pdn and pb >= 0.5*abs(c[i-2]-o[i-2]) and up
                and c[i] > (o[i-2] + c[i-2]) / 2.0)
        harami = up and pdn and pb > 0 and o[i] >= min(o[i-1], c[i-1]) and c[i] <= max(o[i-1], c[i-1])
        if eng or pin or star or harami: out[i] = True
    return out

# 9FOD5gH2 - Cerlogic Trend Indicator
# Ported from the Pine source. A bar is a bullish bar when the whole real body (min(open,close))
# sits above the 21 EMA and the 8 EMA is above the 21 EMA; the trend is confirmed up on two
# consecutive bullish bars. The script runs a five-state machine (sideways, up, up-bent, down,
# down-bent): the trend bends on the first body that is not entirely above the slow EMA, is
# invalidated by two bodies below it, and is restored by a fresh confirmation. The event is the
# bar the trend enters UPTREND.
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
# The script draws the central pivot range and sorts every day by its width against the
# average width of the previous 20 days: at or below 0.6 is a narrow day. The event is the
# narrow day it marks, measured long. Its statistics table is reporting, not an entry.
def cpr_narrow(o, h, l, c, v, look=20, narrow=0.6):
    m = len(c); out = np.zeros(m, dtype=bool)
    w = np.full(m, np.nan)
    for i in range(1, m):
        p = (h[i-1] + l[i-1] + c[i-1]) / 3.0
        if p <= 0: continue
        bc = (h[i-1] + l[i-1]) / 2.0; tc = 2*p - bc
        w[i] = (tc - bc) / p
    for i in range(look + 1, m):
        hist = w[i-look:i]
        hist = hist[np.isfinite(hist)]
        if hist.size < 10: continue
        if w[i] <= narrow * hist.mean(): out[i] = True
    return out

# hHqIAEwH - Dawn Rejection Block
# A bullish rejection block is a session that trades below the latest confirmed swing low
# and closes back above it, with a lower wick at least 1.5 times the body. Pivot length 3 either
# side, the script's defaults. The event is that rejection session.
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

EVENTS = {
    '9hJzElOK': cdl_patterns,
    '9FOD5gH2': cerlogic_trend,
    'swNNIEuE': cpr_narrow,
    'hHqIAEwH': dawn_rejection,
}

# Oe805vBO - Kawaii Ichimoku
# Ported from the Pine source. The bullish state the script alerts on is the transition into
# state_bullish = close above the cloud, tenkan (9) above kijun (26), and the Chikou span above
# the past candle's high 26 bars back (its default wick comparison), with the optional
# higher-timeframe cloud filter off by default. The event is the bar that state turns true.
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
        cloud_max = max(sa[i], sb[i])
        state[i] = (c[i] > cloud_max) and (ten[i] > kij[i]) and (c[i] > h[i-off])
    for i in range(1, m):
        if state[i] and not state[i-1]: out[i] = True
    return out

# gmZNNnDJ - MA Gap Mix
# Ported from the Pine source. The source is ohlc4 and the blend is the plain average of every
# ticked gap, each (fast - slow)/slow*100. Ticked by default: 9/26 EMA, 20/55 EMA, 50/200 SMA
# and price against its own 20 average. The signal is the blend crossing above zero.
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
# Swing highs and lows confirmed with 6 bars either side, the script's default. A close above the latest confirmed
# swing high while the last break was to the downside is the CHoCH reversal the script marks;
# the event is that reversal, long side only. BOS continuations are its other label.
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

EVENTS.update({
    'Oe805vBO': kawaii_ichimoku,
    'gmZNNnDJ': ma_gap_mix,
    'AQZIHzhv': bos_choch,
})

def _rsi(c, n=14):
    m = len(c); out = np.full(m, np.nan); ag = al = 0.0
    if m <= n: return out
    for i in range(1, n+1):
        d = c[i]-c[i-1]; ag += max(d, 0.0); al += max(-d, 0.0)
    ag /= n; al /= n; out[n] = 100.0 if al == 0 else 100 - 100/(1+ag/al)
    for i in range(n+1, m):
        d = c[i]-c[i-1]
        ag = (ag*(n-1)+max(d,0.0))/n; al = (al*(n-1)+max(-d,0.0))/n
        out[i] = 100.0 if al == 0 else 100 - 100/(1+ag/al)
    return out

# hlAOmpVM - Real vs Fake CHoCH (Close Confirmation)
# Swings confirmed with 5 bars either side. A CHoCH up is confirmed only after two consecutive
# closes beyond the protected swing high (the script's whole point against one-close fakes);
# the event is that confirmation.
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
# Regular bullish divergence between consecutive confirmed price swing lows: price makes a
# lower low while RSI(14) makes a higher value, at least 1.0 RSI point apart, within 60 bars
# of each other. The event is the bar where the divergence becomes observable (the second
# pivot's confirmation bar), which is what the script is built to separate from the pivot.
# Source defaults: pivots 5/5, 60-bar maximum separation, minimum RSI difference 2.0, and both
# regular and hidden divergences (the script's mode default is Both).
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
# Ported from the Pine source. mv = |close - close[3]|; norm = sma(mv, 50) one bar back; rv =
# volume / sma(volume, 20) one bar back. A shock is uu = mv/norm >= 2.5 with rv >= 1.5 and the
# close beyond the shock line, whose speed is driven by the accumulated energy of the shocks.
# A buy signal is a shock in the up direction that flips the direction state, and only when the
# close is above the 200 EMA (the script's trend filter, on by default).
def shockwave(o, h, l, c, v, K=2.5, volK=1.5, normN=50, emaLen=200, trailK=5.0):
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
# A candle is blue when the close is above the simple average of the median price (h+l)/2 over
# 6 bars. The script's strong alert is the long signal: two consecutive blue candles that both
# closed in the top 20% of their range. The event is the second candle.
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
# Stage 2 is price above a rising 30-week average. Our bars are daily and the rule is handed no
# dates, so the week is five sessions, which is how the EGX week runs. Mansfield relative
# strength needs the benchmark index, which is not in the panel, so the RS half of the script
# is not reproduced and this is the stage change alone.
def weinstein_stage2(o, h, l, c, v, weeks=30):
    m = len(c); out = np.zeros(m, dtype=bool)
    n = weeks * 5; ma = _sma(c, n)
    for i in range(n + 1, m):
        if not (np.isfinite(ma[i]) and np.isfinite(ma[i-5]) and np.isfinite(ma[i-1]) and np.isfinite(ma[i-6])):
            continue
        if c[i] > ma[i] and ma[i] > ma[i-5] and not (c[i-1] > ma[i-1] and ma[i-1] > ma[i-6]):
            out[i] = True
    return out

EVENTS.update({
    'hlAOmpVM': choch_close_confirmed,
    '0qVOEmYt': rsi_divergence,
    'CyxUdqnp': shockwave,
    'FN5rbVvJ': ttm_trend_candles,
    'Vq7RRlzN': weinstein_stage2,
})

# i4LESAAL - Power Bar Finder
# From the Pine source: body = |close-open|, avgBody = sma(body, 50), and a power bar is a
# bullish candle whose body is at least 3.0 times that average. Defaults read off the script.
def power_bar(o, h, l, c, v, n=50, mult=3.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    body = np.abs(c - o); avg = _sma(body, n)
    for i in range(n, m):
        if not np.isfinite(avg[i]) or avg[i] <= 0: continue
        if c[i] > o[i] and body[i] >= mult*avg[i]: out[i] = True
    return out

# YqtzxI1X - Two Keltner Curves with Baseline Cross
# Two Keltner curves, 20/2 and 4/1, and the signal is a crossover of their baselines. The
# baselines are the EMAs of the same lengths; the fast one crossing above the slow one is the
# long event.
def keltner_baseline_cross(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    f = _ema(c, 4); s = _ema(c, 20)
    for i in range(1, m):
        if not (np.isfinite(f[i]) and np.isfinite(s[i]) and np.isfinite(f[i-1]) and np.isfinite(s[i-1])):
            continue
        if f[i-1] <= s[i-1] and f[i] > s[i]: out[i] = True
    return out

# Xo7OdNgf - Net Drift Ratio (NDR)
# Ported from the Pine source. One-bar return r, P = average(r)/average(|r|) over 21 bars
# (SMA), clipped to [-1,1]; signal = SMA(P,9); trend threshold 0.30, fade level 0.5 of it.
# The regime is a state machine: a BULL regime ends when P crosses below the signal line or
# fades under 0.15, and starts when P is above 0.30 (one bar to confirm) and the same-direction
# lock left by a cross-exit has cleared. The event is the bar the BULL regime starts.
def ndr_bull(o, h, l, c, v, length=21, thr=0.30, siglen=9, exitfrac=0.50, confirm=1):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < length + siglen + 2: return out
    r = np.zeros(m); r[1:] = np.where(c[:-1] != 0, (c[1:]-c[:-1])/np.abs(np.where(c[:-1] != 0, c[:-1], 1)), 0.0)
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
        bull_fade = P[i] < thr*exitfrac
        if rg == 1 and (bull_fade or x_dn): rg = 0
        if x_dn and want_bull: bull_lock = True
        if not want_bull: bull_lock = False
        cnt = cnt + 1 if (want_bull and not bull_lock) else 0
        if cnt >= confirm: rg = 1
        if rg == 1 and P[i] > thr and cnt >= confirm:
            out[i] = True
    return out

# OpzHJ2ia - First Part vs Last Part: A Forward Test on Your Own Chart
# The rule the script tests: long when the close crosses above a simple moving average. The
# description gives no default length, so this measures the 50-session average. Its split
# date and its trade accounting are the script's own forward test and are not reproduced.
def sma_cross_up(o, h, l, c, v, n=50):
    m = len(c); out = np.zeros(m, dtype=bool)
    s = _sma(c, n)
    for i in range(1, m):
        if not (np.isfinite(s[i]) and np.isfinite(s[i-1])): continue
        if c[i-1] <= s[i-1] and c[i] > s[i]: out[i] = True
    return out

# 6bvNaqRs - Change in State of Delivery (CISD)
# A bullish CISD: the run of down candles that delivered price into a swing low, and a later
# close above the open of the first candle of that run. Swings confirmed with 5 bars either
# side. The event is that close, which is the confirmation the script marks.
def cisd(o, h, l, c, v, length=5):
    m = len(c); out = np.zeros(m, dtype=bool)
    lows = [i for i in range(length, m-length) if l[i] == l[i-length:i+length+1].min()]
    for p in lows:
        j = p
        while j > 0 and c[j] < o[j]: j -= 1
        if j == p: continue
        lvl = o[j+1]; conf = p + length
        for i in range(conf, min(m, conf + 20)):
            if c[i] > lvl:
                out[i] = True; break
    return out

# 2QWeQmfO - Market Structure (BOS / CHoCH / MSB)
# Confirmed pivots with 5 bars each side; the most recent unbroken swing high is tracked. A
# close above it while the trend is down is the CHoCH the script labels, and that is the long
# event. Its order blocks and fair value gaps are drawing, not entries.
def msb_choch(o, h, l, c, v, length=5):
    return bos_choch(o, h, l, c, v, length=length)

# UdGxQHU6 - Gear Shift - Market Structure BOS/CHoCH [CUAT]
# Same structure read as above: the long event is the confirmed CHoCH up. The script's stats
# panel is its own test of the breaks and is not reproduced.
def gear_shift_choch(o, h, l, c, v, length=5):
    return choch_close_confirmed(o, h, l, c, v, length=length)

# FJu2lrvy - Itsayans Thunder Candle
# A white (bullish) candle that closes above the 5, 9 and 15 EMAs and above the 50 EMA, with a
# body larger than the average body of the last five bars. The script's higher-timeframe MACD
# and resistance filter are its discretionary checks and are not reproduced.
def thunder_candle(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    e5 = _ema(c, 5); e9 = _ema(c, 9); e15 = _ema(c, 15); e50 = _ema(c, 50)
    body = np.abs(c - o); ab = _sma(body, 5)
    for i in range(50, m):
        if not all(np.isfinite(x[i]) for x in (e5, e9, e15, e50)) or not np.isfinite(ab[i]):
            continue
        if (c[i] > o[i] and c[i] > e5[i] and c[i] > e9[i] and c[i] > e15[i] and c[i] > e50[i]
                and body[i] > ab[i]):
            out[i] = True
    return out

# YL3IoseV - Kernel Regression Bands [Badr Edge]
# A Gaussian-kernel weighted regression of the close (lookback 50, bandwidth a fifth of it)
# gives the centre line; the bands sit at 1.5 and 3 times the average distance between price
# and the line. The event is the first session price reaches the outer band from below, which
# is the touch the script marks. Whether it returns to the centre is its scoreboard.
def kernel_band_touch(o, h, l, c, v, n=50, outer=3.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < n + 2: return out
    x = np.arange(n); bw = max(n/5.0, 1.0)
    w = np.exp(-0.5*((x - (n-1)/2.0)/bw)**2)
    for i in range(n, m):
        y = c[i-n+1:i+1]
        if not np.all(np.isfinite(y)): continue
        sw = w.sum()
        xb = (w*x).sum()/sw; yb = (w*y).sum()/sw
        var = (w*(x-xb)**2).sum()
        if var <= 0: continue
        slope = (w*(x-xb)*(y-yb)).sum()/var
        fit = yb + slope*(x-xb)
        err = float(np.abs(y - fit).mean())
        if err <= 0: continue
        centre = fit[-1]; lo = centre - outer*err
        if c[i] < lo and c[i-1] >= (centre - outer*err):
            out[i] = True
    return out

EVENTS.update({
    'i4LESAAL': power_bar,
    'YqtzxI1X': keltner_baseline_cross,
    'Xo7OdNgf': ndr_bull,
    'OpzHJ2ia': sma_cross_up,
    '6bvNaqRs': cisd,
    '2QWeQmfO': msb_choch,
    'UdGxQHU6': gear_shift_choch,
    'FJu2lrvy': thunder_candle,
    'YL3IoseV': kernel_band_touch,
})

def _pivots(h, l, before, after):
    """Confirmed pivots, thinned so that two of the same kind are at least `before` bars apart:
    on a flat series every bar is a pivot, and a dense list turns the pair scans quadratic."""
    m = len(h)
    hi, lo = [], []
    for i in range(before, m-after):
        if h[i] == h[i-before:i+after+1].max():
            if not hi or i - hi[-1] >= before: hi.append(i)
            elif h[i] >= h[hi[-1]]: hi[-1] = i
    for i in range(before, m-after):
        if l[i] == l[i-before:i+after+1].min():
            if not lo or i - lo[-1] >= before: lo.append(i)
            elif l[i] <= l[lo[-1]]: lo[-1] = i
    return hi[-400:], lo[-400:]

# MZN8CIGL - Auto Cup & Handle [ITA]
# The script's own definitions: two swing highs (rims) within 5% of each other, 30 to 200 bars
# apart, no high between them above the lower rim; depth from the lower rim to the cup low
# between 8% and 35%; a roundness score (40% from where the low sits, 60% from the share of
# closes in the bottom third of the depth) of at least 50; the handle staying in the upper half
# of the cup; and the breakout, a close above the right rim within 30 bars of it. The event is
# that breakout close. Pivot length is not published; 5 bars either side is used.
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
            score = sp + 60.0*min(1.0, share/0.5)
            if score < minscore: continue
            mid = (rim_lo + cup_low)/2.0
            broke = False
            for i in range(r2+1, min(m, r2+1+handle_max)):
                if c[i] < mid: break
                if c[i] > h[r2]:
                    out[i] = True; broke = True; break
            if broke: break
    return out

# 12PrFd2Q - Chart Patterns: Double and Triple Tops and Bottoms [Saikix]
# Double bottoms only (the triple is a third bottom inside the same 15% before the break).
# Swings: a high above the 6 bars before it with none of the next 2 higher. A double bottom is
# two swing lows 10 to 150 bars apart, differing by at most 15% of the height, with a height of
# at least 3 ATR, no bar between them below the lower low, and a swing high before the first
# low above the neckline. The event is the first close above the neckline.
def double_bottom_break(o, h, l, c, v, before=6, after=2, tol=0.15, minatr=3.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < 30: return out
    a14 = _atr(h, l, c, 14)
    hi, lo = _pivots(h, l, before, after)
    lo = [x for x in lo]
    for a in range(len(lo)):
        b1 = lo[a]
        for b in range(a+1, len(lo)):
            b2 = lo[b]
            if b2 - b1 < 10: continue
            if b2 - b1 > 150: break
            if b1 + 1 >= b2: continue
            seg = slice(b1+1, b2)
            neck = h[seg].max() if b2 > b1+1 else np.nan
            if not np.isfinite(neck): continue
            low2 = min(l[b1], l[b2]); height = neck - low2
            if height <= 0: continue
            if not np.isfinite(a14[b2]) or height < minatr*a14[b2]: continue
            if abs(l[b2] - l[b1]) > tol*height: continue
            if l[b1:b2+1].min() < low2: continue
            prev = [x for x in hi if x < b1]
            if not prev or h[prev[-1]] <= neck: continue
            span = int(1.5*(b2 - b1))
            for i in range(b2+after, min(m, b2+after+max(span, 5))):
                if c[i] > neck:
                    out[i] = True; break
    return out

# Ays45bdt - Chart Patterns: Head and Shoulders [Saikix]
# Inverse head and shoulders only (the long side): six alternating swings, low-shoulder,
# armpit, head, armpit, shoulder; head below both shoulders by at least 10% of the height,
# shoulders within 30% of it, both shoulders below the neckline, neither side of the head more
# than twice the other, height at least 3 ATR, 10 to 200 bars from shoulder to shoulder. The
# event is the first close above the neckline within 1.5 times the head-to-shoulder bars.
def inverse_hs_break(o, h, l, c, v, before=6, after=2, minatr=3.0):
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
        if not (np.isfinite(a14[rs])): continue
        nl1 = h[ap1]; nl2 = h[ap2]
        def neck_at(x):
            if ap2 == ap1: return nl1
            return nl1 + (nl2 - nl1)*(x - ap1)/float(ap2 - ap1)
        head_low = l[head]; neck_head = neck_at(head)
        height = neck_head - head_low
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

# gcKT4xDB - Double Top and Double Bottom + Break Rate [ForexCracked]
# The long event is the close above a double bottom's neckline, which is the break it counts.
# Its swing sizes are not published, so this uses the same 6/2 pivot and the same acceptance
# test as the other double-bottom script measured here; its break-rate table is its own
# reporting and is not reproduced.
def double_bottom_break_fc(o, h, l, c, v):
    return double_bottom_break(o, h, l, c, v)

# HmncKUQc - Eye Candle Patterns [EyeAlgo]
# The script's confirmation step is the signal: a bullish candle pattern is confirmed when a
# later candle within 3 bars closes beyond the pattern's confirmation level. Seven of its 18
# patterns are bullish and are the ones reproduced here: bullish engulfing, hammer, inverted
# hammer, morning star, piercing line, bullish harami and a bullish tweezer bottom. The event
# is the confirming close. The 0-100 score, its targets and its Echo band are its reporting.
def eye_candle_confirmed(o, h, l, c, v, window=3):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < 4: return out
    for p in range(2, m-1):
        body = abs(c[p]-o[p]); rng = max(h[p]-l[p], 1e-12)
        pb = abs(c[p-1]-o[p-1])
        up = c[p] > o[p]; dn = c[p] < o[p]
        lower = min(o[p], c[p]) - l[p]; upper = h[p] - max(o[p], c[p])
        pat = False
        if up and c[p-1] < o[p-1] and c[p] >= o[p-1] and o[p] <= c[p-1] and body > pb: pat = True   # engulfing
        if lower >= 2*body and upper <= max(body, 0.1*rng): pat = True                                # hammer
        if upper >= 2*body and lower <= max(body, 0.1*rng): pat = True                                # inverted hammer
        if up and c[p-1] < o[p-1] and c[p] > (o[p-1]+c[p-1])/2.0 and o[p] < c[p-1]: pat = True        # piercing
        if up and c[p-1] < o[p-1] and o[p] >= min(o[p-1], c[p-1]) and c[p] <= max(o[p-1], c[p-1]): pat = True  # harami
        if p >= 2 and c[p-2] < o[p-2] and abs(c[p-1]-o[p-1]) < 0.5*pb and up and c[p] > (o[p-2]+c[p-2])/2.0:
            pat = True                                                                                # morning star
        if p >= 1 and l[p-1] == l[p] and up: pat = True                                               # tweezer bottom
        if not pat: continue
        lvl = h[p]
        for i in range(p+1, min(m, p+1+window)):
            if c[i] > lvl:
                out[i] = True; break
    return out

EVENTS.update({
    'MZN8CIGL': cup_handle,
    '12PrFd2Q': double_bottom_break,
    'Ays45bdt': inverse_hs_break,
    'gcKT4xDB': double_bottom_break_fc,
    'HmncKUQc': eye_candle_confirmed,
})
