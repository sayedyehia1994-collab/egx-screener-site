#!/usr/bin/env python3
"""tv-indicators.py - the TradingView community indicators added on 2026-12-22.

Each function takes one ticker's daily arrays and returns a boolean event series
aligned to those bars. A True at index i means the indicator fired on the close of
bar i, so the trade is entered at the open of bar i+1 (no look-ahead anywhere).

The rules below are our implementation of each script's published description. Where
a description leaves a number open we take its stated default and say so in the card
text; where it cannot be reproduced faithfully the indicator is not given a score at
all. Nothing here is tuned to make a number look good.
"""
import os
import numpy as np

# ---------- shared helpers ----------

def atr(h, l, c, n=14):
    n_ = len(c)
    tr = np.zeros(n_)
    for i in range(1, n_):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i-1]), abs(l[i] - c[i-1]))
    out = np.full(n_, np.nan)
    if n_ <= n:
        return out
    a = tr[1:n+1].mean()
    out[n] = a
    for i in range(n+1, n_):
        a = (a * (n - 1) + tr[i]) / n
        out[i] = a
    return out

def supertrend(h, l, c, n=10, mult=3.0):
    a = atr(h, l, c, n)
    n_ = len(c)
    dr = np.zeros(n_, dtype=int)
    lv = np.full(n_, np.nan)
    up = np.full(n_, np.nan); dn = np.full(n_, np.nan)
    for i in range(n_, ):
        if np.isnan(a[i]):
            continue
        hl2 = (h[i] + l[i]) / 2.0
        bu = hl2 + mult * a[i]; bd = hl2 - mult * a[i]
        if i and not np.isnan(up[i-1]):
            bu = min(bu, up[i-1]) if c[i-1] <= up[i-1] else bu
            bd = max(bd, dn[i-1]) if c[i-1] >= dn[i-1] else bd
        up[i], dn[i] = bu, bd
        if np.isnan(a[i-1]):
            dr[i] = 1; lv[i] = bd; continue
        if dr[i-1] == 1:
            dr[i] = -1 if c[i] < bd else 1
        else:
            dr[i] = 1 if c[i] > bu else -1
        lv[i] = bd if dr[i] == 1 else bu
    return dr, lv

def ema(x, n):
    a = 2.0 / (n + 1)
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    out[n-1] = x[:n].mean()
    for i in range(n, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i-1]
    return out

def ewma(x, halflife):
    """Exponential mean with the given half-life, NaN-safe at the start."""
    lam = 0.5 ** (1.0 / halflife)
    out = np.full(len(x), np.nan)
    m = None
    for i, v in enumerate(x):
        if not np.isfinite(v):
            continue
        m = v if m is None else lam * m + (1 - lam) * v
        out[i] = m
    return out


def roll_mean_std(x, w):
    """Rolling mean and stdev via cumulative sums (O(n))."""
    n = len(x)
    xs = np.nan_to_num(x, nan=0.0)
    ok = np.isfinite(x).astype(float)
    cs = np.cumsum(xs); cs2 = np.cumsum(xs * xs); ck = np.cumsum(ok)
    mean = np.full(n, np.nan); sd = np.full(n, np.nan)
    for i in range(w, n):
        k = ck[i] - ck[i-w]
        if k < w * 0.9:
            continue
        s1 = cs[i] - cs[i-w]; s2 = cs2[i] - cs2[i-w]
        m = s1 / k
        var = max(s2 / k - m * m, 0.0)
        mean[i] = m; sd[i] = np.sqrt(var)
    return mean, sd

def pivots(h, l, width=5):
    """Confirmed swing highs/lows: a pivot at i is confirmed only at i+width."""
    n = len(h)
    ph = np.zeros(n, dtype=bool); pl = np.zeros(n, dtype=bool)
    for i in range(width, n - width):
        if h[i] == h[i-width:i+width+1].max():
            ph[i] = True
        if l[i] == l[i-width:i+width+1].min():
            pl[i] = True
    return ph, pl

# ---------- 1. Trend Target Probabilities (Kaptain6) ----------
# ATR trailing stop (Supertrend basis) on confirmed closes defines the legs; risk is
# frozen at the flip, floored at 0.5 ATR. We measure the survival odds it reports:
# of the legs that reached T1, how many reached T2, T3, T4.
def ttp_legs(h, l, c, n=10, mult=3.0, floor_mult=0.5):
    dr, lv = supertrend(h, l, c, n, mult)
    a = atr(h, l, c, 14)
    legs = []
    start = None
    for i in range(1, len(c)):
        if np.isnan(lv[i]) or np.isnan(a[i]):
            continue
        if dr[i] == 1 and dr[i-1] == -1:
            start = i
        elif dr[i] == -1 and dr[i-1] == 1 and start is not None:
            entry = c[start]
            risk = max(abs(entry - lv[start]), floor_mult * a[start])
            if risk > 0:
                hi = h[start+1:i+1].max() if i > start else c[start]
                legs.append((start, i, (hi - entry) / risk))
            start = None
    return dr, lv, a, legs

def ttp_event(o, h, l, c, v):
    dr, lv, a, _ = ttp_legs(h, l, c)
    out = np.zeros(len(c), dtype=bool)
    for i in range(1, len(c)):
        out[i] = (dr[i] == 1 and dr[i-1] == -1)
    return out

# ---------- 2. Auto Multi-Timeframe S/R Zones (Pineify) ----------
# Confirmed swings clustered within 0.5 ATR into one zone; event = a confirmed close
# breaks above the nearest resistance zone that existed before that bar.
def srzone_event(o, h, l, c, v, atr_mult=0.5, lookback=250):
    n = len(c)
    a = atr(h, l, c, 14)
    ph, pl = pivots(h, l, 5)
    hidx = np.where(ph)[0]; lidx = np.where(pl)[0]
    lvl = np.where(ph, h, np.where(pl, l, np.nan))
    out = np.zeros(n, dtype=bool)
    for i in range(40, n):
        if np.isnan(a[i]):
            continue
        lo = i - lookback
        cand = lvl[lo:i-5] if lo > 0 else lvl[:i-5]
        cand = cand[np.isfinite(cand)]
        if cand.size == 0:
            continue
        above = cand[cand > c[i-1]]
        if above.size == 0:
            continue
        zone = above.min()
        if c[i] > zone and (c[i] - zone) <= 2 * a[i]:
            out[i] = True
    return out

# ---------- 3. Regime Switch Desk (AlgoNexta) ----------
# Score = z(downside dev, hl 10) - 0.5*(z(Sortino 20) + z(Sortino 60)), z over 500 bars.
# Stressed when the score stays above +0.5 for 5 closed bars, Calm when below -0.5 for 5.
# Entry on the switch to Calm, or while Calm on a new 20-bar high.
def regime_events(o, h, l, c, v):
    n = len(c)
    out = np.zeros(n, dtype=bool)
    if n < 600:
        return out
    r = np.zeros(n); r[1:] = np.log(c[1:] / c[:-1])
    neg = np.where(r < 0, r * r, 0.0)
    dd = np.sqrt(np.maximum(ewma(neg, 10), 0))
    m20 = ewma(r, 20); m60 = ewma(r, 60)
    s20 = np.where(dd > 0, m20 / dd, np.nan)
    s60 = np.where(dd > 0, m60 / dd, np.nan)
    def z(x, w=500):
        mean, sd = roll_mean_std(x, w)
        zz = np.where(sd > 0, (x - mean) / sd, np.nan)
        return zz
    zdd, z20, z60 = z(dd), z(s20), z(s60)
    score = zdd - 0.5 * (np.nan_to_num(z20, nan=0.0) + np.nan_to_num(z60, nan=0.0))
    state = 0; run = 0; prev = 0
    hh20 = np.full(n, np.nan)
    for i in range(20, n):
        hh20[i] = c[i-20:i].max()
    for i in range(501, n):
        if not np.isfinite(score[i]):
            continue
        if score[i] > 0.5:
            run = run + 1 if run > 0 else 1
            if run >= 5: state = 1
        elif score[i] < -0.5:
            run = run - 1 if run < 0 else -1
            if run <= -5: state = 0
        else:
            run = 0
        if state == 0 and prev == 1:
            out[i] = True                      # switch to Calm
        elif state == 0 and np.isfinite(hh20[i]) and c[i] > hh20[i]:
            out[i] = True                      # back in after a stop, new 20-bar high
        prev = state
    return out

# ---------- 4. Viprasol Quantum Market X-Ray (viprasol) ----------
# Liquidity sweep: the bar takes out a confirmed swing low of the last 30 bars and
# closes back above it (failed breakout). The script also draws pressure bands; we
# score only the sweep, which is its signal.
def sweep_event(o, h, l, c, v, lookback=30):
    n = len(c)
    ph, pl = pivots(h, l, 3)
    out = np.zeros(n, dtype=bool)
    for i in range(lookback, n):
        lows = [l[k] for k in range(i - lookback, i - 3) if pl[k]]
        if not lows:
            continue
        lvl = min(lows)
        out[i] = (l[i] < lvl and c[i] > lvl)
    return out

# ---------- 5. Candle Follow-Through Reality (ARGunaSundar) ----------
# A large directional candle is one whose body exceeds 1.5 ATR. Bullish large candles
# are the events; the card reports the follow-through the script reports.
def follow_event(o, h, l, c, v, mult=1.5):
    a = atr(h, l, c, 14)
    body = c - o
    return np.isfinite(a) & (body > mult * a)

# ---------- 6. Movement Cost Reality (ARGunaSundar) ----------
# Descriptive: displacement over 20 bars against a round-trip cost, and the share of
# windows that clear it. No entry signal, so no strength score.
def mcost_state(o, h, l, c, v, period=20, cost=0.015):
    n = len(c)
    disp = np.full(n, np.nan); eff = np.full(n, np.nan)
    for i in range(period, n):
        disp[i] = abs(c[i] - c[i-period]) / c[i-period]
        path = np.abs(np.diff(c[i-period:i+1])).sum()
        eff[i] = abs(c[i] - c[i-period]) / path if path > 0 else np.nan
    return disp, eff

# ---------- 7. Auto Trend Channels + HTF (AuctionFoundry) ----------
# Parallel channel from the last two confirmed pivots; event = a confirmed close above
# the upper line. Higher timeframes are not used for the signal, only for display.
def channel_event(o, h, l, c, v):
    n = len(c)
    ph, pl = pivots(h, l, 5)
    hidx = np.where(ph)[0]
    out = np.zeros(n, dtype=bool)
    a = atr(h, l, c, 14)
    for i in range(40, n):
        if np.isnan(a[i]):
            continue
        prev = hidx[(hidx >= i - 120) & (hidx <= i - 5)]
        if prev.size < 2:
            continue
        k1, k2 = prev[-2], prev[-1]
        if k2 == k1:
            continue
        slope = (h[k2] - h[k1]) / (k2 - k1)
        upper = h[k2] + slope * (i - k2)
        upper_prev = h[k2] + slope * (i - 1 - k2)
        if c[i] > upper and c[i-1] <= upper_prev and (c[i] - upper) < 1.5 * a[i]:
            out[i] = True
    return out

# ---------- 8. Ehlers Filter Factory (QuantXOR) ----------
# Two-pole filter: we run the Ehlers SuperSmoother (period 20), the filter its default
# panel names first, and fire when the filter turns up with the close above it.
def ehlers_event(o, h, l, c, v, period=20):
    n = len(c)
    out = np.zeros(n, dtype=bool)
    if n < period * 2:
        return out
    pi = 2 * np.pi
    a1 = np.exp(-np.sqrt(2) * pi / period)
    b1 = 2 * a1 * np.cos(np.sqrt(2) * pi / period)
    c2 = b1; c3 = -a1 * a1; c1 = 1 - c2 - c3
    f = np.full(n, np.nan)
    f[0] = c[0]
    for i in range(1, n):
        f[i] = c1 * c[i] + c2 * f[i-1] + c3 * (f[i-2] if i > 1 else f[i-1])
    for i in range(period, n):
        out[i] = (f[i] > f[i-1] and f[i-1] <= f[i-2] and c[i] > f[i])
    return out

# ---------- 9. Smooth Move XL (tgregg75) ----------
# Kaufman efficiency: net change over the total path, 20 bars. Event = efficiency
# above 0.5 on a positive net move (a clean rise, not a churn).
def smooth_event(o, h, l, c, v, period=20, thr=0.5):
    n = len(c)
    out = np.zeros(n, dtype=bool)
    for i in range(period, n):
        net = c[i] - c[i-period]
        path = np.abs(np.diff(c[i-period:i+1])).sum()
        if path > 0 and net > 0 and net / path > thr:
            out[i] = True
    return out

# ---------- 10. Automated Major Price Levels (JR_PA) ----------
# Previous week's high, low and midpoint; event = a confirmed close above last week's high.
def levels_event(o, h, l, c, v):
    n = len(c)
    out = np.zeros(n, dtype=bool)
    # weekly buckets from the bar index (5 sessions per week, as the EGX trades Sun-Thu)
    for i in range(10, n):
        w0 = (i // 5) * 5
        if w0 < 5:
            continue
        prev = slice(max(0, w0 - 5), w0)
        pw = h[prev].max()
        out[i] = c[i] > pw and c[i-1] <= pw
    return out

# ---------- 11. Stop Loss & Take Profit Hit Rates (SignalPilotLabs) ----------
# Descriptive: from an entry, a stop at the level 90% of past entries were not touched
# within 10 bars, targets at 1R/2R/3R. We report how often each target came first.
def sltp_outcomes(o, h, l, c, v, window=10, q=0.90, lookback=250, stride=5):
    """For every stride-th bar as an entry at the next open: did 1R/2R/3R come before the stop.

    The stop is the level that 90% of the past `lookback` entries were not touched
    against within `window` bars, as the script places it.
    """
    n = len(c)
    adv = np.where(np.isfinite(o), o - l, np.nan)
    stops = np.full(n, np.nan)
    if n > lookback + window:
        win = np.lib.stride_tricks.sliding_window_view(adv, lookback)
        pct = np.nanpercentile(win, q * 100, axis=1)
        stops[lookback + window - 1:] = pct[:n - (lookback + window) + 1]
    res = {1: np.zeros(n, dtype=bool), 2: np.zeros(n, dtype=bool), 3: np.zeros(n, dtype=bool)}
    stopped = np.zeros(n, dtype=bool)
    for i in range(lookback + window, n - window - 1, stride):
        s_ = stops[i]
        if not np.isfinite(s_) or s_ <= 0 or not np.isfinite(o[i+1]):
            continue
        entry = o[i+1]; stop = entry - s_
        hit = {1: False, 2: False, 3: False}; st = False
        for j in range(i+1, min(n, i+1+window)):
            if l[j] <= stop:
                st = True; break
            for k in (1, 2, 3):
                if not hit[k] and h[j] >= entry + k * s_:
                    hit[k] = True
        for k in (1, 2, 3):
            res[k][i] = hit[k]
        stopped[i] = st
    return res, stopped

# ---------- 12. Steve's Levels (AmberWaves) ----------
# 15-minute rule: a 15m close above the previous day's high. Implemented on the
# recorded 15-minute series, not on daily bars, because that is what the script does.
def steve_event_15m(day_high_prev, bar_close, bar_index_of_new_day):
    out = np.zeros(len(bar_close), dtype=bool)
    for i in range(1, len(bar_close)):
        if bar_index_of_new_day[i]:
            continue
        if bar_close[i] > day_high_prev[i] and bar_close[i-1] <= day_high_prev[i]:
            out[i] = True
    return out

EVENTS = {
    'Trend Target Probabilities': ttp_event,
    'Auto Multi-Timeframe S/R Zones': srzone_event,
    'Regime Switch Desk': regime_events,
    'Viprasol Quantum Market X-Ray': sweep_event,
    'Candle Follow-Through Reality': follow_event,
    'Auto Trend Channels + HTF': channel_event,
    'Ehlers Filter Factory': ehlers_event,
    'Smooth Move XL': smooth_event,
    'Automated Major Price Levels': levels_event,
}
# ---------- 13-16. the four «ممتاز» rows of batch 2026-12-24 ----------
# Ported from the author's open Pine source, saved under scripts/pine/<catalogue id>.pine.
# The rule lives in batch-2026-12-24-a.py so the measurement harness and the page run the
# same function; this block only names it for the card layer.
import importlib.util as _ilu
_b = _ilu.spec_from_file_location(
    'batch_2026_12_24_a', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'batch-2026-12-24-a.py'))
_bm = _ilu.module_from_spec(_b); _b.loader.exec_module(_bm)
_b2 = _ilu.spec_from_file_location(
    'batch_2026_12_24_b', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'batch-2026-12-24-b.py'))
_bm2 = _ilu.module_from_spec(_b2); _b2.loader.exec_module(_bm2)
EVENTS.update({
    'MOMENTUM BREAKOUT PRO [Kelly carter]': _bm2.EVENTS['jZDQicaJ'],
    'RVOL Breakout Candles': _bm2.EVENTS['6CMpDeM5'],
})
# batch 2 continued: the three whose source ports already lived in the repo
_w13 = _ilu.spec_from_file_location('w1r13', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'w1-rules13.py'))
_w13m = _ilu.module_from_spec(_w13); _w13.loader.exec_module(_w13m)
_w12 = _ilu.spec_from_file_location('w1r12', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'w1-rules12.py'))
_w12m = _ilu.module_from_spec(_w12); _w12.loader.exec_module(_w12m)
_w4 = _ilu.spec_from_file_location('w4r', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'w4-rules.py'))
_w4m = _ilu.module_from_spec(_w4); _w4.loader.exec_module(_w4m)
EVENTS.update({
    'Slipstream Pressure Breakout': _w13m.EVENTS['E88XeBrh'],
    'ALBERT Market Structure Intelligence V6': _w4m.EVENTS['o6ITfsST'],
    'Channel Ratchet Desk': _w12m.EVENTS['FqxQvZI5'],
    'Support and Resistance Scorecard': _bm2.EVENTS['X7Dohim0'],
})
EVENTS.update({
    "Freedom SMA's": _bm.EVENTS['7iE4jpFE'],
    'Adaptive Breakout Pattern Filter': _bm.EVENTS['rVl6bofO'],
    'Power Bar Finder': _bm.EVENTS['i4LESAAL'],
    'Smart Money Reversal Matrix [Leo]': _bm.EVENTS['93PGIvsh'],
})

DESCRIPTIVE = {'Movement Cost Reality', 'Stop Loss & Take Profit Hit Rates'}
NEEDS_15M = {'Steve\'s Levels'}
CANNOT_RUN = {
    'EOC Timer': 'bar-countdown display: no signal to measure',
    'Rush Hour - Session Ranges & Asian Box': 'Asia/London/New York session boxes; EGX has one session 10:00-14:30 Cairo',
    'NY Macro Status': 'ICT New York 20-minute macro windows: a US session clock',
}
