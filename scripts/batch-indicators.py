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


# ---- batch four: five more, same adaptation note ----

# kmz41apn - CHoCH | BOS (written for US index futures and BTC)
# Change of character: price breaks the last swing high after a run of lower highs.
# The event is the close that clears that swing high.
def choch_bos(o, h, l, c, v, width=3):
    n = len(c); out = np.zeros(n, dtype=bool)
    highs = [i for i in range(width, n-width) if h[i] == h[i-width:i+width+1].max()]
    for i in range(1, n):
        cand = [p for p in highs if p < i - 1]
        if len(cand) < 2: continue
        last, prev = cand[-1], cand[-2]
        if not (h[last] < h[prev]): continue      # needs a lower high to change character from
        if c[i] > h[last] and c[i-1] <= h[last]:
            out[i] = True
    return out

# jmG3XXNR - Williams %R Trend Signals (written for crypto and US stocks)
# Williams %R turning up out of the oversold zone while price is above its 50-session mean.
def williams_trend(o, h, l, c, v, n=14, level=-80.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    s50 = _sma(c, 50)
    for i in range(n + 1, m):
        hh = h[i-n+1:i+1].max(); ll = l[i-n+1:i+1].min()
        if not (hh > ll): continue
        wr = -100.0 * (hh - c[i]) / (hh - ll)
        hh1 = h[i-n:i].max(); ll1 = l[i-n:i].min()
        if not (hh1 > ll1): continue
        wr1 = -100.0 * (hh1 - c[i-1]) / (hh1 - ll1)
        if np.isfinite(s50[i]) and c[i] > s50[i] and wr1 < level <= wr:
            out[i] = True
    return out

# QBgnbe4b - ADX Adaptive Baseline (written for US futures)
# An event is ADX crossing up through 20 with +DI above -DI: the adaptive baseline the
# script uses to switch between trend and range behaviour.
def adx_baseline(o, h, l, c, v, n=14, thr=20.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    if m < n * 2: return out
    tr = np.zeros(m); pdm = np.zeros(m); ndm = np.zeros(m)
    for i in range(1, m):
        tr[i] = max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
        up = h[i]-h[i-1]; dn = l[i-1]-l[i]
        pdm[i] = up if (up > dn and up > 0) else 0.0
        ndm[i] = dn if (dn > up and dn > 0) else 0.0
    def wilder(x):
        a = np.full(m, np.nan)
        if m <= n: return a
        a[n] = x[1:n+1].sum()
        for i in range(n+1, m): a[i] = a[i-1] - a[i-1]/n + x[i]
        return a
    atr = wilder(tr); p = wilder(pdm); q = wilder(ndm)
    with np.errstate(all='ignore'):
        pdi = 100.0 * p / atr; ndi = 100.0 * q / atr
        dx = 100.0 * np.abs(pdi - ndi) / (pdi + ndi)
    adx = np.full(m, np.nan)
    first = 2 * n
    if m > first:
        adx[first] = np.nanmean(dx[n+1:first+1])
        for i in range(first+1, m):
            adx[i] = (adx[i-1]*(n-1) + dx[i]) / n
    for i in range(first+1, m):
        if np.isfinite(adx[i]) and np.isfinite(adx[i-1]) and np.isfinite(pdi[i]) and np.isfinite(ndi[i]):
            out[i] = adx[i-1] < thr <= adx[i] and pdi[i] > ndi[i]
    return out

# HmapRbaj - TamilMan Swing Completion (written for Indian indices)
# A swing completes when price takes out the last pivot high and closes back above it:
# the event is the close that reclaims the broken pivot.
def swing_completion(o, h, l, c, v, width=4):
    n = len(c); out = np.zeros(n, dtype=bool)
    highs = [i for i in range(width, n-width) if h[i] == h[i-width:i+width+1].max()]
    for i in range(1, n):
        cand = [p for p in highs if p <= i - 2]
        if not cand: continue
        pv = cand[-1]
        if c[i] > h[pv] and c[i-1] <= h[pv]:
            out[i] = True
    return out

# iyNAS66o - Stair Reversal Ladder (written for US small caps)
# A ladder of higher lows after a fall: three consecutive higher lows, then a close
# above the high of the last stair.
def stair_reversal(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    for i in range(4, n):
        if l[i-3] < l[i-2] < l[i-1] < l[i] and c[i] > h[i-1]:
            out[i] = True
    return out

EVENTS.update({
    'kmz41apn': choch_bos,
    'jmG3XXNR': williams_trend,
    'QBgnbe4b': adx_baseline,
    'HmapRbaj': swing_completion,
    'iyNAS66o': stair_reversal,
})


# ---- batch five: another five, same adaptation note ----

# RFhm3iRg - Order Blocks, measured (written for BTC daily)
# A bullish order block is the last down candle before a move that closes above the high
# of the three candles before it. An event is the close back above the block's high after
# price has traded into the block.
def order_block_return(o, h, l, c, v, lookback=60):
    n = len(c); out = np.zeros(n, dtype=bool)
    blocks = []          # (index of the down candle, block high, block low)
    for i in range(3, n):
        if c[i] > o[i] and c[i] > h[i-1] and c[i-1] < o[i-1]:
            blocks.append((i - 1, h[i-1], l[i-1]))
    blocks = blocks[-lookback:]
    for i in range(1, n):
        for bi, bh, bl in blocks:
            if bi >= i - 1:
                continue
            if l[i-1] <= bh and c[i] > bh and c[i-1] <= bh:
                out[i] = True; break
    return out

# RWUgQfmi - Smart Money Radar (written for S&P futures)
# The same block idea with the script's strength rule: only a block that price left with a
# move of at least twice the 14-session ATR counts. An event is the return to it.
def smc_radar_block(o, h, l, c, v, mult=2.0):
    n = len(c); out = np.zeros(n, dtype=bool)
    a = _atr(h, l, c, 14)
    blocks = []
    for i in range(3, n):
        if not np.isfinite(a[i]): continue
        if c[i] > o[i] and c[i-1] < o[i-1] and (c[i] - l[i-1]) >= mult * a[i]:
            blocks.append((i - 1, h[i-1]))
    blocks = blocks[-40:]
    for i in range(1, n):
        for bi, bh in blocks:
            if bi >= i - 1: continue
            if l[i-1] <= bh and c[i] > bh and c[i-1] <= bh:
                out[i] = True; break
    return out

# 7PcdQxsk - Smart Money Fibonacci AI (written for Nasdaq futures)
# Swing high and low over 60 sessions, the 61.8% retracement between them; an event is a
# close back above that level after the previous close was below it, with the swing high
# still above price.
def fib_618_reclaim(o, h, l, c, v, n=60, ratio=0.618):
    m = len(c); out = np.zeros(m, dtype=bool)
    for i in range(n, m):
        hi = h[i-n:i+1].max(); lo = l[i-n:i+1].min()
        if not (hi > lo): continue
        lvl = hi - (hi - lo) * ratio
        if c[i] > lvl and c[i-1] <= lvl and c[i] < hi:
            out[i] = True
    return out

# sC964a3T - Market Regime Transition Map Strategy (written for crypto 4h)
# The script buys when a bull expansion begins. We define the regime from the 50-session
# mean slope and the 20-session realised range: expansion = the mean rising and the range
# above its own 100-session median. The event is the session that switches into it.
def regime_transition(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    s50 = _sma(c, 50)
    rng = np.full(m, np.nan)
    for i in range(20, m):
        rng[i] = (h[i-19:i+1].max() - l[i-19:i+1].min()) / c[i]
    for i in range(120, m):
        if not np.isfinite(s50[i]) or not np.isfinite(s50[i-10]) or not np.isfinite(rng[i]):
            continue
        med = np.nanmedian(rng[i-100:i])
        if not np.isfinite(med): continue
        rising = s50[i] > s50[i-10]
        expanding = rng[i] > med
        prev = (s50[i-1] > s50[i-11]) and np.isfinite(rng[i-1]) and (rng[i-1] > np.nanmedian(rng[i-101:i-1]))
        if rising and expanding and not prev and c[i] > s50[i]:
            out[i] = True
    return out

# 6uh8RiNs - Supertrend Settings Test (written for BTC and SPY)
# The author's settings, not the ones we already ship: ATR(10) with a 3.0 multiplier, long
# when the Supertrend flips to the long side.
def supertrend_settings(o, h, l, c, v, n=10, mult=3.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    a = _atr(h, l, c, n)
    up = np.full(m, np.nan); dn = np.full(m, np.nan); trend = np.ones(m, dtype=int)
    for i in range(1, m):
        if not np.isfinite(a[i]): continue
        mid = (h[i] + l[i]) / 2.0
        bu = mid + mult * a[i]; bd = mid - mult * a[i]
        if not np.isfinite(up[i-1]):
            up[i] = bu; dn[i] = bd; continue
        up[i] = min(bu, up[i-1]) if c[i-1] > up[i-1] else bu
        dn[i] = max(bd, dn[i-1]) if c[i-1] < dn[i-1] else bd
        if trend[i-1] == 1 and c[i] < dn[i]:
            trend[i] = -1
        elif trend[i-1] == -1 and c[i] > up[i]:
            trend[i] = 1
        else:
            trend[i] = trend[i-1]
        if trend[i] == 1 and trend[i-1] == -1:
            out[i] = True
    return out

EVENTS.update({
    'RFhm3iRg': order_block_return,
    'RWUgQfmi': smc_radar_block,
    '7PcdQxsk': fib_618_reclaim,
    'sC964a3T': regime_transition,
    '6uh8RiNs': supertrend_settings,
})


# ---- batch six: five from the stock queue (SMC / liquidity family) ----

# x3fbryON - Fair Value Gaps (FVG)
# A gap is the imbalance left when the low of a candle sits above the high of the candle
# two bars back (bullish). An event is the close back inside that gap after price returns
# to it: the retest the script marks.
def fvg_retest(o, h, l, c, v, lookback=40):
    n = len(c); out = np.zeros(n, dtype=bool)
    gaps = []          # (index of the middle candle, gap low, gap high)
    for i in range(2, n):
        if l[i] > h[i-2]:
            gaps.append((i, h[i-2], l[i]))
    gaps = gaps[-lookback:]
    for i in range(1, n):
        for gi, glo, ghi in gaps:
            if gi >= i: continue
            if l[i] <= ghi and c[i] > glo and c[i] > c[i-1]:
                out[i] = True; break
    return out

# d533X18t - Inverse Fair Value Gaps (IFVG) - Retest
# A gap that price closed through becomes the opposite kind of zone. An event is the first
# close back to it from the other side that holds.
def ifvg_retest(o, h, l, c, v, lookback=40):
    n = len(c); out = np.zeros(n, dtype=bool)
    filled = []        # (index it was filled, gap low, gap high, direction)
    for i in range(2, n):
        if l[i] > h[i-2]:                     # bullish gap
            for j in range(i+1, min(n, i+15)):
                if c[j] < h[i-2]:             # closed through it: now inverse, resistance
                    filled.append((j, h[i-2], l[i], -1)); break
        if h[i] < l[i-2]:                     # bearish gap
            for j in range(i+1, min(n, i+15)):
                if c[j] > l[i-2]:
                    filled.append((j, h[i], l[i-2], 1)); break
    filled = filled[-lookback:]
    for i in range(1, n):
        for fi, glo, ghi, dr in filled:
            if fi >= i: continue
            if dr == 1 and l[i] <= ghi and c[i] > ghi:
                out[i] = True; break
            if dr == -1 and h[i] >= glo and c[i] < glo:
                out[i] = True; break
    return out

# WRpivNsX - Order Block Zones [AshiAlgo]
# Zone-based blocks: the last opposite candle before a displacement candle, kept as a zone
# between its open and close. An event is a retest of the zone that closes back out of it.
def ob_zone_retest(o, h, l, c, v, lookback=50):
    n = len(c); out = np.zeros(n, dtype=bool)
    zones = []
    for i in range(1, n):
        if c[i] > o[i] and c[i-1] < o[i-1]:
            zones.append((i-1, min(o[i-1], c[i-1]), max(o[i-1], c[i-1])))
    zones = zones[-lookback:]
    for i in range(1, n):
        for zi, zlo, zhi in zones:
            if zi >= i - 1: continue
            if l[i] <= zhi and l[i] >= zlo and c[i] > zhi:
                out[i] = True; break
    return out

# X9xUcktm - Liquidity Sweeps & Stop Hunts
# A sweep takes out the prior swing low and closes back above it: the stop hunt. Long side
# only, matching how every other rule here is measured.
def sweep_stop_hunt(o, h, l, c, v, n=20):
    m = len(c); out = np.zeros(m, dtype=bool)
    for i in range(n + 1, m):
        low_n = l[i-n:i].min()
        if l[i] < low_n and c[i] > low_n:
            out[i] = True
    return out

# Rt19FSDQ - Smart Money Fakeout Detector
# A break of the prior 20-session high that closes back below it: the breakout failed.
# The event is that close, which the script marks as a fakeout.
def fakeout_detector(o, h, l, c, v, n=20):
    m = len(c); out = np.zeros(m, dtype=bool)
    for i in range(n + 1, m):
        high_n = h[i-n:i].max()
        if h[i] > high_n and c[i] < high_n and c[i] > o[i]:
            out[i] = True
    return out

EVENTS.update({
    'x3fbryON': fvg_retest,
    'd533X18t': ifvg_retest,
    'WRpivNsX': ob_zone_retest,
    'X9xUcktm': sweep_stop_hunt,
    'Rt19FSDQ': fakeout_detector,
})


# ---- batch seven: five from the stock queue, different concepts ----

# G14i3Jhx - Bollinger Bands Squeeze Breakout Profile
# A squeeze is the band width in the bottom fifth of its own last 100 sessions; the event is
# the close that then clears the upper band.
def bb_squeeze_breakout(o, h, l, c, v, n=20, k=2.0, look=100):
    m = len(c); out = np.zeros(m, dtype=bool)
    s = _sma(c, n)
    sd = np.full(m, np.nan)
    for i in range(n - 1, m):
        sd[i] = c[i-n+1:i+1].std()
    width = 2 * k * sd / np.where(s > 0, s, np.nan)
    for i in range(look + n, m):
        w = width[i-look:i+1]
        w = w[np.isfinite(w)]
        if w.size < 50 or not np.isfinite(width[i]): continue
        if width[i] <= np.quantile(w, 0.2) and c[i] > s[i] + k * sd[i] and c[i-1] <= s[i-1] + k * sd[i-1]:
            out[i] = True
    return out

# jZDQicaJ - MOMENTUM BREAKOUT PRO
# A close above the prior 20-session high with 10-session momentum positive.
def momentum_breakout_pro(o, h, l, c, v, n=20):
    m = len(c); out = np.zeros(m, dtype=bool)
    hh = _rollmax(h, n)
    for i in range(n + 10, m):
        if np.isfinite(hh[i]) and c[i] > hh[i] and c[i] > c[i-10]:
            out[i] = True
    return out

# OCQTmPeg - Fractal Double Breakout V2
# Two fractal highs in a row, each higher than the last, and a close above the second.
def fractal_double_breakout(o, h, l, c, v, width=2):
    m = len(c); out = np.zeros(m, dtype=bool)
    piv = [i for i in range(width, m - width) if h[i] == h[i-width:i+width+1].max()]
    for i in range(1, m):
        cand = [p for p in piv if p < i - 1]
        if len(cand) < 2: continue
        p1, p2 = cand[-2], cand[-1]
        if h[p2] > h[p1] and c[i] > h[p2] and c[i-1] <= h[p2]:
            out[i] = True
    return out

# c3o5EDms - Rolling Volume Profile
# A rolling 60-session volume profile. The value area is the 70% of traded volume around the
# price that carries the most of it; here its upper edge is read as the 85th percentile of the
# volume-weighted price distribution (the top of a centred 70% band). The event is a close
# above that edge when the previous close was below it.
# Rewritten vectorised: the first version walked 60 bars per session in Python and could not
# finish 20 years of 210 names.
def rolling_volume_profile(o, h, l, c, v, n=60, top=0.85):
    m = len(c); out = np.zeros(m, dtype=bool)
    vah = np.full(m, np.nan)
    for i in range(n - 1, m):
        wc = c[i-n+1:i+1]; wv = v[i-n+1:i+1]
        tot = wv.sum()
        if not (tot > 0): continue
        order = np.argsort(wc, kind='stable')
        cs = np.cumsum(wv[order])
        k = int(np.searchsorted(cs, top * tot))
        vah[i] = wc[order][min(len(wc) - 1, k)]
    for i in range(n, m):
        if np.isfinite(vah[i]) and np.isfinite(vah[i-1]) and c[i] > vah[i] and c[i-1] <= vah[i-1]:
            out[i] = True
    return out

# YwTU0PTB - ATR-14 Dollar Range
# A range-expansion signal: the session's true range above 1.5 times ATR(14) with the close
# above the open.
def atr_range_expansion(o, h, l, c, v, n=14, mult=1.5):
    m = len(c); out = np.zeros(m, dtype=bool)
    a = _atr(h, l, c, n)
    tr = np.zeros(m)
    for i in range(1, m):
        tr[i] = max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
    for i in range(n + 1, m):
        if np.isfinite(a[i]) and a[i] > 0 and tr[i] > mult * a[i] and c[i] > o[i]:
            out[i] = True
    return out

EVENTS.update({
    'G14i3Jhx': bb_squeeze_breakout,
    'jZDQicaJ': momentum_breakout_pro,
    'OCQTmPeg': fractal_double_breakout,
    'c3o5EDms': rolling_volume_profile,
    'YwTU0PTB': atr_range_expansion,
})


# ---- batch eight: five more from the stock queue ----

# 5wGdA8aZ - Dummy SMA Crossover
# The plainest rule in the catalogue: the 50-session mean crossing above the 200-session one.
def dummy_sma_crossover(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    s50 = _sma(c, 50); s200 = _sma(c, 200)
    for i in range(201, m):
        if np.isfinite(s50[i]) and np.isfinite(s200[i]) and s50[i-1] <= s200[i-1] and s50[i] > s200[i]:
            out[i] = True
    return out

# qj9oRKIH - HULL Moving Average PRO
# Hull moving average (20) turning up with the close above it: the event is the session the
# HMA's slope flips positive while price is on top of it.
def hma_pro(o, h, l, c, v, n=20):
    m = len(c); out = np.zeros(m, dtype=bool)
    def wma(x, k):
        w = np.arange(1, k + 1, dtype=float)
        return np.convolve(x, w[::-1] / w.sum(), mode='valid')
    if m < n + 10: return out
    half = max(1, n // 2); root = max(1, int(np.sqrt(n)))
    w1 = wma(c, half); w2 = wma(c, n)
    # align: w1 has len m-half+1, w2 len m-n+1; the raw series starts at n-1
    raw = 2 * w1[n - half:] - w2
    hma = wma(raw, root)
    base = n - 1 + root - 1
    for k in range(2, len(hma)):
        i = base + k
        if i >= m: break
        if hma[k] > hma[k-1] and hma[k-1] <= hma[k-2] and c[i] > hma[k]:
            out[i] = True
    return out

# wiAm0A7t - Breakout Retest Master PRO
# A break of the prior 20-session high, then a later session that trades back to that level and
# closes above it: the retest holds.
def breakout_retest_master(o, h, l, c, v, n=20, life=6):
    m = len(c); out = np.zeros(n and m, dtype=bool)
    for i in range(n, m):
        hh = h[i-n:i].max()
        if c[i] > hh:
            for j in range(i + 1, min(m, i + 1 + life)):
                if l[j] <= hh and c[j] > hh:
                    out[j] = True; break
    return out

# Xk7XksEx - Pat Ink Stoch RSI
# Stoch RSI(14) of RSI(14) crossing up out of the pinned low zone.
def stoch_rsi_cross(o, h, l, c, v, n=14, level=20.0):
    m = len(c); out = np.zeros(m, dtype=bool)
    d = np.zeros(m); d[1:] = np.diff(c)
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    au = _sma(up, n); ad = _sma(dn, n)
    with np.errstate(all='ignore'):
        rsi = 100.0 - 100.0 / (1.0 + au / np.where(ad > 0, ad, np.nan))
    st = np.full(m, np.nan)
    for i in range(n, m):
        w = rsi[i-n+1:i+1]
        w = w[np.isfinite(w)]
        if w.size < n: continue
        lo = w.min(); hi = w.max()
        if hi > lo:
            st[i] = 100.0 * (rsi[i] - lo) / (hi - lo)
    for i in range(n + 1, m):
        if np.isfinite(st[i]) and np.isfinite(st[i-1]) and st[i-1] < level <= st[i]:
            out[i] = True
    return out

# lWsY4Unm - Proven Pivots by KingDonut
# Confirmed pivot highs (three bars either side); the event is a close clearing the newest one.
def proven_pivots(o, h, l, c, v, width=3):
    m = len(c); out = np.zeros(m, dtype=bool)
    piv = [i for i in range(width, m - width) if h[i] == h[i-width:i+width+1].max()]
    for i in range(1, m):
        cand = [p for p in piv if p + width <= i - 1]
        if not cand: continue
        pv = cand[-1]
        if c[i] > h[pv] and c[i-1] <= h[pv]:
            out[i] = True
    return out

EVENTS.update({
    '5wGdA8aZ': dummy_sma_crossover,
    'qj9oRKIH': hma_pro,
    'wiAm0A7t': breakout_retest_master,
    'Xk7XksEx': stoch_rsi_cross,
    'lWsY4Unm': proven_pivots,
})


# ---- batch nine: five more ----

# UjEaxLlD - MA Reflected Candles & Structure Breakout (Auto Length)
# Price above an auto-length mean (length = the fastest of 10/20/50 that price has held for
# 20 sessions) and a close above the prior 20-session high.
def ma_reflected_breakout(o, h, l, c, v, n=20):
    m = len(c); out = np.zeros(m, dtype=bool)
    hh = _rollmax(h, n)
    s10 = _sma(c, 10); s20 = _sma(c, 20); s50 = _sma(c, 50)
    for i in range(60, m):
        if not np.isfinite(hh[i]): continue
        above = [x[i] for x in (s10, s20, s50) if np.isfinite(x[i]) and c[i] > x[i]]
        if above and c[i] > hh[i]:
            out[i] = True
    return out

# KhecQPIM - EMA Crossover Auto Signals
# EMA(9) crossing above EMA(21) while the 200-session mean is rising.
def ema_cross_auto(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    def ema(x, n):
        a = np.full(len(x), np.nan)
        if len(x) < n: return a
        k = 2.0 / (n + 1)
        a[n-1] = x[:n].mean()
        for i in range(n, len(x)):
            a[i] = x[i] * k + a[i-1] * (1 - k)
        return a
    e9 = ema(c, 9); e21 = ema(c, 21); s200 = _sma(c, 200)
    for i in range(210, m):
        if np.isfinite(e9[i]) and np.isfinite(e21[i]) and np.isfinite(s200[i]) and np.isfinite(s200[i-10]):
            if e9[i-1] <= e21[i-1] and e9[i] > e21[i] and s200[i] > s200[i-10]:
                out[i] = True
    return out

# 05krIkqn - Anchored Regression Channel Oscillator
# The oscillator is the close's distance from an anchored regression line, in residual
# standard deviations; the event is it crossing up through zero from below.
def anchored_regression_osc(o, h, l, c, v, n=60):
    m = len(c); out = np.zeros(m, dtype=bool)
    x = np.arange(n) - (n - 1) / 2.0
    denom = float((x * x).sum())
    z = np.full(m, np.nan)
    for i in range(n - 1, m):
        y = c[i-n+1:i+1]
        if not np.all(np.isfinite(y)): continue
        slope = float((x * (y - y.mean())).sum()) / denom
        fit = y.mean() + slope * x
        sd = float(np.std(y - fit))
        if sd > 0:
            z[i] = (c[i] - fit[-1]) / sd
    for i in range(n, m):
        if np.isfinite(z[i]) and np.isfinite(z[i-1]) and z[i-1] < 0 <= z[i]:
            out[i] = True
    return out

# 31bKNJU9 - Support & Resistance Zones [AshiAlgo]
# The nearest zone above the close is the resistance, the nearest below is the support; the
# event is a close that clears the resistance with the previous close still under it.
def sr_zone_break(o, h, l, c, v, width=3, look=180):
    m = len(c); out = np.zeros(m, dtype=bool)
    ph = [i for i in range(width, m - width) if h[i] == h[i-width:i+width+1].max()]
    for i in range(look, m):
        cand = [p for p in ph if i - look <= p < i]
        if not cand: continue
        above = [h[p] for p in cand if h[p] > c[i-1]]
        if not above: continue
        res = min(above)
        if c[i] > res:
            out[i] = True
    return out

# 2fWLVhrL - Value Zone Trend [QuantAlgo]
# A value zone is the mean +- 1 ATR(20); the event is the close leaving the zone upward after
# three sessions inside it.
def value_zone_trend(o, h, l, c, v, n=20):
    m = len(c); out = np.zeros(m, dtype=bool)
    s = _sma(c, n); a = _atr(h, l, c, n)
    for i in range(n + 3, m):
        if not (np.isfinite(s[i]) and np.isfinite(a[i])): continue
        up = s[i] + a[i]; lo = s[i] - a[i]
        inside = all(np.isfinite(s[j]) and np.isfinite(a[j]) and (s[j] - a[j]) <= c[j] <= (s[j] + a[j])
                     for j in (i-3, i-2, i-1))
        if inside and c[i] > up:
            out[i] = True
    return out

EVENTS.update({
    'UjEaxLlD': ma_reflected_breakout,
    'KhecQPIM': ema_cross_auto,
    '05krIkqn': anchored_regression_osc,
    '31bKNJU9': sr_zone_break,
    '2fWLVhrL': value_zone_trend,
})


# ---- batch ten: five more ----

# X7Dohim0 - Support and Resistance Scorecard
# Five yes/no tests, one point each: above SMA20, above SMA50, above SMA200, within 5% of the
# 52-week high, and a positive 20-session return. The event is the session the score reaches
# five from below.
def sr_scorecard(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    s20 = _sma(c, 20); s50 = _sma(c, 50); s200 = _sma(c, 200)
    for i in range(260, m):
        if not (np.isfinite(s20[i]) and np.isfinite(s50[i]) and np.isfinite(s200[i])): continue
        hi52 = c[i-249:i+1].max()
        score = sum([c[i] > s20[i], c[i] > s50[i], c[i] > s200[i],
                     hi52 > 0 and c[i] >= 0.95 * hi52, c[i] > c[i-20]])
        if i > 0:
            hi52p = c[i-250:i].max()
            prev = sum([c[i-1] > s20[i-1], c[i-1] > s50[i-1], c[i-1] > s200[i-1],
                        hi52p > 0 and c[i-1] >= 0.95 * hi52p, c[i-1] > c[i-21]])
            if score == 5 and prev < 5:
                out[i] = True
    return out

# Nbuylk7G - Expected Range Map
# The session's expected travel is ATR(14). The event is a close more than half an expected
# range above the previous close with the day going with it.
def expected_range_map(o, h, l, c, v, n=14, k=0.5):
    m = len(c); out = np.zeros(m, dtype=bool)
    a = _atr(h, l, c, n)
    for i in range(n + 1, m):
        if np.isfinite(a[i]) and c[i] > c[i-1] + k * a[i] and c[i] > o[i]:
            out[i] = True
    return out

# aPNVgKvJ - Range DNA
# A narrow-range session (its range in the bottom fifth of the last 100) followed by a close
# above that session's high: the coil releases.
def range_dna(o, h, l, c, v, look=100):
    m = len(c); out = np.zeros(m, dtype=bool)
    rng = np.where(c > 0, (h - l) / c, np.nan)
    for i in range(look, m):
        w = rng[i-look:i]
        w = w[np.isfinite(w)]
        if w.size < 50 or not np.isfinite(rng[i-1]): continue
        if rng[i-1] <= np.quantile(w, 0.2) and c[i] > h[i-1]:
            out[i] = True
    return out

# t51m9Maz - Volatility Regime - Forward Range Statistics
# Realised 20-session volatility crossing above its own 100-session median while price holds
# above the 50-session mean: the regime change the script measures forward from.
def volatility_regime(o, h, l, c, v):
    m = len(c); out = np.zeros(m, dtype=bool)
    r = np.zeros(m); r[1:] = np.log(c[1:] / np.where(c[:-1] > 0, c[:-1], np.nan))
    rv = np.full(m, np.nan)
    for i in range(20, m):
        w = r[i-19:i+1]
        if np.all(np.isfinite(w)):
            rv[i] = float(np.std(w))
    s50 = _sma(c, 50)
    for i in range(130, m):
        if not (np.isfinite(rv[i]) and np.isfinite(rv[i-1]) and np.isfinite(s50[i])): continue
        med = np.nanmedian(rv[i-100:i])
        if not np.isfinite(med): continue
        if rv[i-1] <= med < rv[i] and c[i] > s50[i]:
            out[i] = True
    return out

# koWkCXPJ - Genuine Breakout/Breakdown Detector
# A close above the prior 20-session high that the session's volume confirms: at least 1.5
# times the 20-session average.
def genuine_breakout(o, h, l, c, v, n=20, k=1.5):
    m = len(c); out = np.zeros(m, dtype=bool)
    hh = _rollmax(h, n); av = _sma(v, n)
    for i in range(n + 1, m):
        if np.isfinite(hh[i]) and np.isfinite(av[i]) and av[i] > 0:
            if c[i] > hh[i] and v[i] >= k * av[i]:
                out[i] = True
    return out

EVENTS.update({
    'X7Dohim0': sr_scorecard,
    'Nbuylk7G': expected_range_map,
    'aPNVgKvJ': range_dna,
    't51m9Maz': volatility_regime,
    'koWkCXPJ': genuine_breakout,
})
