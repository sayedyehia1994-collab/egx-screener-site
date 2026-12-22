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
