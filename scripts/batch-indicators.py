#!/usr/bin/env python3
"""batch-indicators.py - catalogue scripts implemented as event series, batch one.

Each entry is keyed by the catalogue id so the measurement can be written straight back
onto that row. Every rule is our implementation of the script's published description,
long side only, and the card/row text says so. Where a description carries a part we do
not reproduce, the note says which part.
"""
import numpy as np

def _sma(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n: return out
    cs = np.cumsum(np.nan_to_num(x, nan=0.0))
    out[n-1:] = (cs[n-1:] - np.concatenate([[0.0], cs[:-n]])) / n
    return out

def _atr(h, l, c, n=14):
    tr = np.zeros(len(c))
    for i in range(1, len(c)):
        tr[i] = max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
    out = np.full(len(c), np.nan)
    if len(c) > n:
        a = tr[1:n+1].mean(); out[n] = a
        for i in range(n+1, len(c)):
            a = (a*(n-1)+tr[i])/n; out[i] = a
    return out

def _rollmax(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n, len(x)):
        out[i] = x[i-n:i].max()
    return out

# rVl6bofO - Adaptive Breakout Pattern Filter
# Breakout = a close beyond the previous 20-bar high by a 0.25 ATR buffer. The script then
# filters by the historical similarity of seven measurements; that similarity model is not
# reproduced, so this is the unfiltered breakout rule it starts from.
def adaptive_breakout(o, h, l, c, v, n=20, buf=0.25):
    a = _atr(h, l, c, 14); hh = _rollmax(h, n)
    return np.isfinite(a) & np.isfinite(hh) & (c > hh + buf*a)

# 6CMpDeM5 - RVOL Breakout Candles
def rvol_breakout(o, h, l, c, v, n=20, thr=1.5):
    hh = _rollmax(h, n); av = _sma(v, 20)
    return np.isfinite(hh) & np.isfinite(av) & (av > 0) & (c > hh) & (v >= thr*av)

# vdeAi788 - Support Resistance Breakout + Volume
def sr_breakout_vol(o, h, l, c, v, width=5):
    n = len(c); out = np.zeros(n, dtype=bool); av = _sma(v, 20)
    piv = []
    for i in range(width, n-width):
        if h[i] == h[i-width:i+width+1].max():
            piv.append(i)
    pi = 0
    for i in range(n):
        while pi < len(piv) and piv[pi] <= i - width:
            pi += 1
        if pi == 0 or pi > len(piv): continue
        lvl = h[piv[pi-1]] if pi-1 < len(piv) else None
        if lvl is None or not np.isfinite(av[i]) or av[i] <= 0: continue
        out[i] = c[i] > lvl and v[i] > av[i]
    return out

# ghktCmi1 - MA Convergence Breakout [Dual-Mode]
def ma_convergence(o, h, l, c, v, tight=0.02):
    n = len(c); out = np.zeros(n, dtype=bool)
    s10, s20, s50 = _sma(c,10), _sma(c,20), _sma(c,50)
    s150, s200 = _sma(c,150), _sma(c,200)
    for i in range(200, n):
        vals = [s10[i], s20[i], s50[i], s150[i], s200[i]]
        if any(not np.isfinite(x) for x in vals): continue
        spread = (max(s10[i],s20[i],s50[i]) - min(s10[i],s20[i],s50[i])) / c[i]
        rising = s150[i] > s150[i-10] and s200[i] > s200[i-20]
        out[i] = spread <= tight and rising and c[i] > max(s10[i],s20[i],s50[i])
    return out

# G8yq83ZD - Ichimoku Cloud [GHS]: TK cross above the cloud with Chikou above past price
def ichimoku_chikou(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    if n < 80: return out
    def rmax(x, k):
        o_ = np.full(n, np.nan)
        for i in range(k-1, n): o_[i] = x[i-k+1:i+1].max()
        return o_
    def rmin(x, k):
        o_ = np.full(n, np.nan)
        for i in range(k-1, n): o_[i] = x[i-k+1:i+1].min()
        return o_
    ten = (rmax(h,9)+rmin(l,9))/2; kij = (rmax(h,26)+rmin(l,26))/2; sb = (rmax(h,52)+rmin(l,52))/2
    for i in range(60, n):
        if not np.isfinite(ten[i-1]) or not np.isfinite(kij[i-1]) or not np.isfinite(sb[i]): continue
        sa = (ten[i]+kij[i])/2; top = max(sa, sb[i])
        chikou = c[i] > c[i-26]
        out[i] = ten[i-1] <= kij[i-1] and ten[i] > kij[i] and c[i] > top and chikou
    return out

EVENTS = {
    'rVl6bofO': adaptive_breakout,
    '6CMpDeM5': rvol_breakout,
    'vdeAi788': sr_breakout_vol,
    'ghktCmi1': ma_convergence,
    'G8yq83ZD': ichimoku_chikou,
}


# ---- batch two: scripts written for another market, adapted to EGX daily bars ----
# Every rule below is our adaptation of a script published for a different market
# (crypto, Nasdaq, gold, US indices). The row text says so: the figure is what the
# rule does on our bars, not the author's own result.

# DDuCHFw9 - Myth Busting E12 - 1% Candle Breakout (written for BTC 4h)
# A green candle whose body is between 1% and 3% of its open sets a buy stop at its
# high; the trade is taken when a later close clears that high. Long side only, five
# sessions to trigger, which is the window the original uses.
def one_pct_candle_breakout(o, h, l, c, v, lo=0.01, hi=0.03, life=5):
    n = len(c); out = np.zeros(n, dtype=bool)
    for i in range(n):
        if o[i] <= 0 or c[i] <= o[i]: continue
        body = (c[i] - o[i]) / o[i]
        if not (lo < body < hi): continue
        trig = h[i]
        for j in range(i+1, min(n, i+1+life)):
            if c[j] > trig:
                out[j] = True; break
    return out

# 9g9B9AO3 - Noise Breakout Pro (written for the Nasdaq 100 intraday)
# The "noise area" is the distance price normally travels without meaning anything.
# We take it as the 14-session mean absolute daily move; an event is a close that
# clears the open by more than one noise area.
def noise_breakout(o, h, l, c, v, n=14, k=1.0):
    ret = np.zeros(len(c)); ret[1:] = c[1:] / np.where(o[1:] > 0, o[1:], np.nan) - 1
    noise = _sma(np.abs(np.nan_to_num(ret)), n)
    band = noise * c * k
    return np.isfinite(band) & (c > o + band)

# BPmRzj7v - Normal Week Range (written for BTC and SPY)
# A week's range is its high minus its low over its open; the normal week is the median
# of the last 52 completed weeks. An event is the first session of a week whose range
# has already gone further than the normal week, with the close above the week's open.
def normal_week_range(o, h, l, c, v, weeks=52):
    import datetime as _dt
    n = len(c); out = np.zeros(n, dtype=bool)
    # week key from the session index would need dates; the caller gives us none, so we
    # use a 5-session block, which is how the EGX week runs (Sunday to Thursday).
    wr = []
    for w0 in range(0, n, 5):
        w1 = min(n, w0 + 5)
        op = o[w0]
        if op <= 0: wr.append(None); continue
        wr.append((h[w0:w1].max() - l[w0:w1].min()) / op)
    for wi in range(weeks + 1, len(wr)):
        hist = [x for x in wr[wi - weeks:wi] if x is not None]
        if len(hist) < 20: continue
        normal = float(np.median(hist))
        w0 = wi * 5; w1 = min(n, w0 + 5)
        if o[w0] <= 0: continue
        for i in range(w0, w1):
            rng = (h[w0:i+1].max() - l[w0:i+1].min()) / o[w0]
            if rng > normal and c[i] > o[w0]:
                out[i] = True; break
    return out

# N6uZaEsY - Regression Channel, measured (written for gold 4h and BTC daily)
# Least-squares line over the last 100 sessions with a band at two residual standard
# deviations; an event is a close crossing above the upper edge.
def regression_channel_break(o, h, l, c, v, n=100, k=2.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    x = np.arange(n) - (n - 1) / 2.0
    denom = float((x * x).sum())
    for i in range(n, m):
        y = c[i-n+1:i+1]
        if not np.all(np.isfinite(y)): continue
        slope = float((x * (y - y.mean())).sum()) / denom
        fit = y.mean() + slope * x
        sd = float(np.std(y - fit))
        if sd <= 0: continue
        up_now = fit[-1] + k * sd
        up_prev = fit[-2] + k * sd
        if c[i] > up_now and c[i-1] <= up_prev:
            out[i] = True
    return out

# JQbGiXDJ - Trendlines with Breaks, measured (written for BTC and SPY)
# The falling line across the last two lower swing highs (pivot high with three bars
# either side); an event is a close breaking above that line.
def trendline_break(o, h, l, c, v, width=3):
    n = len(c); out = np.zeros(n, dtype=bool)
    piv = []
    for i in range(width, n - width):
        w = h[i-width:i+width+1]
        if h[i] == w.max():
            piv.append(i)
    for i in range(1, n):
        cand = [p for p in piv if p < i][-2:]
        if len(cand) < 2: continue
        p1, p2 = cand
        if not (h[p2] < h[p1]): continue
        slope = (h[p2] - h[p1]) / (p2 - p1)
        line = h[p1] + slope * (i - p1)
        prev = h[p1] + slope * (i - 1 - p1)
        if c[i] > line and c[i-1] <= prev:
            out[i] = True
    return out

EVENTS.update({
    'DDuCHFw9': one_pct_candle_breakout,
    '9g9B9AO3': noise_breakout,
    'BPmRzj7v': normal_week_range,
    'N6uZaEsY': regression_channel_break,
    'JQbGiXDJ': trendline_break,
})


# ---- batch three: another five, same adaptation note ----

# 0YjChBDO - Heikin Ashi Runs, measured (written for BTC and SPY)
# Heikin Ashi averages the bar before colouring it. An event is the close of the first
# bar that extends a run of at least three same-colour Heikin Ashi candles upward.
def heikin_ashi_runs(o, h, l, c, v, run=3):
    n = len(c); out = np.zeros(n, dtype=bool)
    if n < 3: return out
    ha_c = np.zeros(n); ha_o = np.zeros(n)
    ha_c[0] = (o[0] + h[0] + l[0] + c[0]) / 4.0; ha_o[0] = (o[0] + c[0]) / 2.0
    for i in range(1, n):
        ha_c[i] = (o[i] + h[i] + l[i] + c[i]) / 4.0
        ha_o[i] = (ha_o[i-1] + ha_c[i-1]) / 2.0
    green = ha_c > ha_o
    cnt = 0
    for i in range(n):
        cnt = cnt + 1 if green[i] else 0
        if cnt == run:            # the session the run reaches its length
            out[i] = True
    return out

# 7hV2zGHn - RSI Pullback Above the 200-Day (written for US index futures)
# Uptrend by the 200-session mean, a pullback into RSI below 50, and the event is the
# session RSI turns back up while price is still above the mean.
def rsi_pullback_200(o, h, l, c, v, n=14, thr=50.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    s200 = _sma(c, 200)
    d = np.zeros(m); d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    au = _sma(up, n); ad = _sma(dn, n)
    with np.errstate(all='ignore'):
        rsi = 100.0 - 100.0 / (1.0 + au / np.where(ad > 0, ad, np.nan))
    for i in range(201, m):
        if not np.isfinite(s200[i]) or not np.isfinite(rsi[i]) or not np.isfinite(rsi[i-1]):
            continue
        out[i] = c[i] > s200[i] and rsi[i-1] < thr <= rsi[i]
    return out

# pjX58cPH - RSI Overbought & Oversold, measured (written for BTC and SPY)
# The classic: an event is RSI crossing back above 30 out of oversold.
def rsi_cross_up_30(o, h, l, c, v, n=14, level=30.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    d = np.zeros(m); d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    au = _sma(up, n); ad = _sma(dn, n)
    with np.errstate(all='ignore'):
        rsi = 100.0 - 100.0 / (1.0 + au / np.where(ad > 0, ad, np.nan))
    for i in range(n + 1, m):
        if np.isfinite(rsi[i]) and np.isfinite(rsi[i-1]):
            out[i] = rsi[i-1] < level <= rsi[i]
    return out

# lJ9b9Rcy - Relative Volume & Spikes, measured (written for US small caps)
# An event is a session whose volume is at least twice its 20-session average and whose
# close is above the open: the volume spike with the day going with it.
def rvol_spike_up(o, h, l, c, v, n=20, k=2.0):
    av = _sma(v, n)
    return np.isfinite(av) & (av > 0) & (v >= k * av) & (c > o)

# MzQ33Ghn - Nadaraya-Watson Envelope, measured (written for BTC and gold)
# A kernel-smoothed centre line with bands at a multiple of the mean absolute
# deviation; an event is a close crossing above the upper band.
def nadaraya_watson_break(o, h, l, c, v, n=50, h_=8.0, mult=2.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    xs = np.arange(n, dtype=float)
    for i in range(n, m):
        y = c[i-n+1:i+1]
        if not np.all(np.isfinite(y)): continue
        w = np.exp(-0.5 * ((xs - (n - 1)) / h_) ** 2)
        w = w / w.sum()
        centre = float((w * y).sum())
        dev = float((w * np.abs(y - centre)).sum())
        if dev <= 0: continue
        if c[i] > centre + mult * dev and c[i-1] <= centre + mult * dev:
            out[i] = True
    return out

EVENTS.update({
    '0YjChBDO': heikin_ashi_runs,
    '7hV2zGHn': rsi_pullback_200,
    'pjX58cPH': rsi_cross_up_30,
    'lJ9b9Rcy': rvol_spike_up,
    'MzQ33Ghn': nadaraya_watson_break,
})
