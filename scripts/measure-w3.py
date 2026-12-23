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
# Trend is confirmed up when the 8 EMA crosses above the 21 EMA and then two consecutive
# candles close with their whole real body above the 21 EMA. The event is that confirmation,
# which is what the script calls the switch to an uptrend.
def cerlogic_trend(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    e8 = _ema(c, 8); e21 = _ema(c, 21); crossed = False
    for i in range(1, m):
        if not (np.isfinite(e8[i]) and np.isfinite(e21[i]) and np.isfinite(e8[i-1]) and np.isfinite(e21[i-1])):
            continue
        if e8[i] > e21[i] and e8[i-1] <= e21[i-1]: crossed = True
        elif e8[i] < e21[i] and e8[i-1] >= e21[i-1]: crossed = False
        if crossed and min(o[i], c[i]) > e21[i] and min(o[i-1], c[i-1]) > e21[i-1]:
            out[i] = True; crossed = False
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
# and closes back above it, with a lower wick at least twice the body. Pivot length 5 either
# side, the script's default. The event is that rejection session.
def dawn_rejection(o, h, l, c, v, length=5, wick=2.0):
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
# The three confirmation pillars the script checks: a TK cross (9/26), price above the cloud,
# and the Chikou span above the close 26 sessions back. The event is the session where all
# three agree in the up direction. The cloud smoothing the script applies is not reproduced.
def kawaii_ichimoku(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < 80: return out
    def rmax(x, k):
        o_ = np.full(m, np.nan)
        for i in range(k-1, m): o_[i] = x[i-k+1:i+1].max()
        return o_
    def rmin(x, k):
        o_ = np.full(m, np.nan)
        for i in range(k-1, m): o_[i] = x[i-k+1:i+1].min()
        return o_
    ten = (rmax(h,9)+rmin(l,9))/2.0; kij = (rmax(h,26)+rmin(l,26))/2.0
    sb = (rmax(h,52)+rmin(l,52))/2.0; sa = (ten + kij)/2.0
    for i in range(60, m):
        if not (np.isfinite(ten[i]) and np.isfinite(kij[i]) and np.isfinite(sa[i]) and np.isfinite(sb[i])):
            continue
        if not (np.isfinite(ten[i-1]) and np.isfinite(kij[i-1])): continue
        cross = ten[i-1] <= kij[i-1] and ten[i] > kij[i]
        above = c[i] > max(sa[i], sb[i])
        chikou = c[i] > c[i-26]
        if cross and above and chikou: out[i] = True
    return out

# gmZNNnDJ - MA Gap Mix
# Each pair is reduced to (fast - slow)/slow*100 and the pane plots the blend; the signal is
# the blend crossing zero. The description gives no default pair list, so this measures the
# 9/26 EMA pair it names in its own example.
def ma_gap_mix(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    f = _ema(c, 9); s = _ema(c, 26)
    for i in range(1, m):
        if not (np.isfinite(f[i]) and np.isfinite(s[i]) and np.isfinite(f[i-1]) and np.isfinite(s[i-1])):
            continue
        if s[i] > 0 and s[i-1] > 0:
            g, g0 = (f[i]-s[i])/s[i], (f[i-1]-s[i-1])/s[i-1]
            if g0 <= 0 < g: out[i] = True
    return out

# AQZIHzhv - Market Structure Breaks (BOS & CHoCH)
# Swing highs and lows confirmed with 5 bars either side. A close above the latest confirmed
# swing high while the last break was to the downside is the CHoCH reversal the script marks;
# the event is that reversal, long side only. BOS continuations are its other label.
def bos_choch(o, h, l, c, v, length=5):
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
def rsi_divergence(o, h, l, c, v, length=5, min_diff=1.0, max_sep=60):
    m = len(c); out = np.zeros(m, dtype=bool)
    r = _rsi(c, 14)
    lows = [i for i in range(length, m-length) if l[i] == l[i-length:i+length+1].min()]
    for k in range(1, len(lows)):
        p1, p2 = lows[k-1], lows[k]
        if p2 - p1 > max_sep: continue
        if not (np.isfinite(r[p1]) and np.isfinite(r[p2])): continue
        if l[p2] < l[p1] and r[p2] > r[p1] + min_diff:
            j = p2 + length
            if j < m: out[j] = True
    return out

# CyxUdqnp - Shockwave [TradeIQ]
# Surprise: the three-candle move is at least 2.5 times the normal three-candle move of the
# 50 candles before it. Volume: at least 1.5 times the 20-candle average. Direction up gives
# the long event. The shock line's own smoothing is display only and is not reproduced.
def shockwave(o, h, l, c, v, mult=2.5, vmult=1.5):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < 60: return out
    mv = np.full(m, np.nan)
    for i in range(3, m):
        if c[i-3] > 0: mv[i] = abs(c[i]/c[i-3] - 1.0)
    for i in range(55, m):
        hist = mv[i-50:i]
        hist = hist[np.isfinite(hist)]
        if hist.size < 30: continue
        norm = hist.mean()
        av = v[i-20:i].mean()
        if norm <= 0 or av <= 0: continue
        if mv[i] >= mult*norm and v[i] >= vmult*av and c[i] > c[i-3]:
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
# A power bar is a candle whose body is at least the chosen multiple (default 1.8) of the
# average body over the lookback (default 20), in the candle's own direction. The event is a
# bullish power bar.
def power_bar(o, h, l, c, v, n=20, mult=1.8):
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
# P = average one-bar return / average absolute one-bar return over the window (default 20).
# The script calls BULL above its upper threshold, BEAR below the lower one and CHOP between.
# The event is the reading entering BULL, which is the state it labels as the long state.
def ndr_bull(o, h, l, c, v, n=20, thr=0.2):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < n + 2: return out
    r = np.zeros(m); r[1:] = np.where(c[:-1] > 0, c[1:]/np.where(c[:-1] > 0, c[:-1], 1) - 1.0, 0.0)
    for i in range(n + 1, m):
        w = r[i-n+1:i+1]
        den = np.abs(w).mean()
        if den <= 0: continue
        p = w.mean()/den; p0 = (r[i-n:i].mean() / np.abs(r[i-n:i]).mean()) if np.abs(r[i-n:i]).mean() > 0 else 0.0
        if p > thr and p0 <= thr: out[i] = True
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
    m = len(h)
    hi = [i for i in range(before, m-after) if h[i] == h[i-before:i+after+1].max()]
    lo = [i for i in range(before, m-after) if l[i] == l[i-before:i+after+1].min()]
    return hi, lo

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
