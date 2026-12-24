#!/usr/bin/env python3
"""batch-2026-12-24-a.py - batch 1 of the four «ممتاز» rows, ported from the Pine source.

Every rule here is a port of the open-source Pine that the author published on the script
page (fetched 2026-12-24, saved under scripts/pine/<id>.pine). Nothing is reconstructed
from a description. Long side only, as MEASURE.md requires.

Keys are the catalogue ids, so a measurement writes straight back onto the catalogue row.
"""
import numpy as np

EVENTS = {}


def rule(cid):
    def deco(fn):
        EVENTS[cid] = fn
        fn.catalogue_id = cid
        return fn
    return deco


# ---------------------------------------------------------------- pine built-ins
def sma(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    cs = np.cumsum(np.nan_to_num(x, nan=0.0))
    out[n - 1:] = (cs[n - 1:] - np.concatenate([[0.0], cs[:-n]])) / n
    return out


def ema(x, n):
    out = np.full(len(x), np.nan)
    fin = np.flatnonzero(np.isfinite(x))
    if fin.size < n:
        return out
    s = int(fin[0])
    if len(x) - s < n:
        return out
    out[s + n - 1] = np.nanmean(x[s:s + n])
    a = 2.0 / (n + 1.0)
    for i in range(s + n, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def rma(x, n):
    """ta.rma: seeded with the sma of the first n values, then (prev*(n-1)+x)/n."""
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    out[n - 1] = np.nanmean(x[:n])
    for i in range(n, len(x)):
        out[i] = (out[i - 1] * (n - 1) + x[i]) / n
    return out


def tr_series(h, l, c):
    n = len(c)
    tr = np.zeros(n)
    tr[0] = h[0] - l[0]
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    return tr


def atr(h, l, c, n=14):
    return rma(tr_series(h, l, c), n)


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0])
    up = np.where(d > 0, d, 0.0)
    dn = np.where(d < 0, -d, 0.0)
    au = rma(up, n)
    ad = rma(dn, n)
    with np.errstate(all='ignore'):
        out = 100.0 - 100.0 / (1.0 + au / ad)
    out[ad == 0] = 100.0
    return out


def roll_max(x, n):
    """out[i] = max(x[i-n:i])  (pine: ta.highest(x, n)[1])"""
    m = len(x)
    out = np.full(m, np.nan)
    from collections import deque
    dq = deque()
    for i in range(m):
        j = i - 1
        if j >= 0:
            while dq and x[dq[-1]] <= x[j]:
                dq.pop()
            dq.append(j)
        while dq and dq[0] < i - n:
            dq.popleft()
        if i >= n and dq:
            out[i] = x[dq[0]]
    return out


def roll_min(x, n):
    return -roll_max(-x, n)


def pivot_high(h, left, right):
    """ta.pivothigh(h, left, right): value at bar i is the high of bar i-right when that bar
    is strictly above the `left` bars before it and the `right` bars after it."""
    m = len(h)
    out = np.full(m, np.nan)
    for i in range(left + right, m):
        p = i - right
        v = h[p]
        ok = True
        for k in range(1, left + 1):
            if not (v > h[p - k]):
                ok = False
                break
        if ok:
            for k in range(1, right + 1):
                if not (v > h[p + k]):
                    ok = False
                    break
        if ok:
            out[i] = v
    return out


def pivot_low(l, left, right):
    return -pivot_high(-l, left, right)


# ---------------------------------------------------------------- 7iE4jpFE Freedom SMA's
# Pine: four SMAs of close (25/50/100/200), prior52WeekHigh = highest(high[1],252), and the
# weekly stochastic (19, smoothed 4/4) rising: K>32, K>K[1], D>D[1]. powerStock = close above
# all four and a new 52-week high, while the weekly stochastic rises.
# The weekly series is built from 5-session blocks (the EGX week is Sunday-Thursday), and the
# daily bar sees the last COMPLETED week, which is what request.security(lookahead_off) gives.
@rule('7iE4jpFE')
def freedom_smas(o, h, l, c, v):
    n = len(c)
    ma = [sma(c, k) for k in (25, 50, 100, 200)]
    prior = roll_max(h, 252)
    new_high = np.isfinite(prior) & (h > prior)
    k = 5
    nb = (n + k - 1) // k
    WH = np.full(nb, np.nan); WL = np.full(nb, np.nan); WC = np.full(nb, np.nan)
    for b in range(nb):
        s = b * k; e = min(n, s + k)
        WH[b] = np.max(h[s:e]); WL[b] = np.min(l[s:e]); WC[b] = c[e - 1]
    raw = np.full(nb, np.nan)
    for b in range(19 - 1, nb):
        hh = np.nanmax(WH[b - 19 + 1:b + 1]); ll = np.nanmin(WL[b - 19 + 1:b + 1])
        if hh > ll:
            raw[b] = 100.0 * (WC[b] - ll) / (hh - ll)
    K = sma(raw, 4); D = sma(K, 4)
    rising = np.zeros(nb, dtype=bool)
    for b in range(1, nb):
        if np.isfinite(K[b]) and np.isfinite(K[b - 1]) and np.isfinite(D[b]) and np.isfinite(D[b - 1]):
            rising[b] = K[b] > 32 and K[b] > K[b - 1] and D[b] > D[b - 1]
    wk = np.zeros(n, dtype=bool)
    for i in range(n):
        b = i // k - 1          # the last completed week
        if b >= 0:
            wk[i] = rising[b]
    up = (c > ma[0]) & (c > ma[1]) & (c > ma[2]) & (c > ma[3]) & np.isfinite(ma[3])
    return up & new_high & wk


# ---------------------------------------------------------------- i4LESAAL Power Bar Finder
# Pine: body = |close-open|, avgBody = sma(body,50); a bullish power bar is a green candle
# whose body is at least 3.0 x the average (the script's defaults, Regular candles).
@rule('i4LESAAL')
def power_bar(o, h, l, c, v, n=50, mult=3.0):
    body = np.abs(c - o)
    avg = sma(body, n)
    with np.errstate(invalid='ignore'):
        return (c > o) & np.isfinite(avg) & (avg > 0) & (body >= mult * avg)


# ---------------------------------------------------------------- 93PGIvsh Smart Money Reversal Matrix [Leo]
# Pine: bullSignal = (sellSideSweep or bullChoch) and bullDisplacement and bullFilter.
# sellSideSweep = low < swingLow and close > swingLow. bullChoch = a close above the live
# swing high while marketTrend is bearish. bullDisplacement = green candle with body >=
# 0.8 ATR(14). bullFilter = close > EMA(50). The swing levels are confirmed pivots (5,5)
# that arrive five bars late, exactly as ta.pivothigh does.
@rule('93PGIvsh')
def smart_money_reversal(o, h, l, c, v, pivot=5, body_mult=0.8, ema_len=50):
    n = len(c)
    a = atr(h, l, c, 14)
    e = ema(c, ema_len)
    ph = pivot_high(h, pivot, pivot)
    pl = pivot_low(l, pivot, pivot)
    out = np.zeros(n, dtype=bool)
    swing_high = np.nan; swing_low = np.nan
    high_broken = False; low_broken = False
    trend = 0
    body = np.abs(c - o)
    for i in range(n):
        if np.isfinite(ph[i]):
            swing_high = ph[i]; high_broken = False
        if np.isfinite(pl[i]):
            swing_low = pl[i]; low_broken = False
        bull_break = np.isfinite(swing_high) and c[i] > swing_high and not high_broken
        bear_break = np.isfinite(swing_low) and c[i] < swing_low and not low_broken
        bull_choch = bull_break and trend == -1
        sell_sweep = np.isfinite(swing_low) and l[i] < swing_low and c[i] > swing_low
        if bull_break:
            high_broken = True; trend = 1
        if bear_break:
            low_broken = True; trend = -1
        if not np.isfinite(a[i]) or not np.isfinite(e[i]):
            continue
        disp = c[i] > o[i] and body[i] >= a[i] * body_mult
        filt = c[i] > e[i]
        out[i] = (sell_sweep or bull_choch) and disp and filt
    return out


# ---------------------------------------------------------------- rVl6bofO Adaptive Breakout Pattern Filter
# Pine, in full: a breakout is a close beyond the previous 20-bar range by 0.10 ATR, with a
# five-bar cooldown per direction. Every breakout (both directions) is opened as a setup with
# TP 1.5 ATR and SL 1.0 ATR from the entry, resolved on a later bar by the stop, the target or
# a 30-bar time stop, and its win/loss is pushed into a memory of at most 500 resolved setups.
# A breakout is SIGNALLED only when the share of winners among the 20 most similar resolved
# setups (seven measurements, direction-mirrored, Manhattan distance) is at least the
# break-even rate plus the script's 8% edge, i.e. 0.48. That filter is the script: the row is
# measured with it, not without it.
def _adaptive_events(o, h, l, c, v, use_filter=True, rng_len=20, buf=0.10, cooldown=5,
                     atr_len=14, ema_len=200, tp_mult=1.5, sl_mult=1.0, horizon=30,
                     k_near=20, min_samples=50, max_memory=500, edge_pct=8.0, mintick=0.01):
    n = len(c)
    a = atr(h, l, c, atr_len)
    e = ema(c, ema_len)
    r = rsi(c, 14)
    atr_avg = sma(a, 100)
    vol_avg = sma(v, 20)
    top = roll_max(h, rng_len)
    bot = roll_min(l, rng_len)
    cost = 1.0 * mintick
    needed = sl_mult / (sl_mult + tp_mult) + edge_pct / 100.0
    body = np.abs(c - o)

    def clamp(x, lo, hi):
        return max(lo, min(hi, x))

    def features(i, d):
        bar_range = max(h[i] - l[i], mintick)
        width = clamp((top[i] - bot[i]) / a[i] / 8.0, 0.0, 1.0) if (np.isfinite(top[i]) and np.isfinite(a[i])) else 0.0
        bd = clamp(d * (c[i] - o[i]) / a[i] / 2.0, -1.0, 1.0)
        loc = (c[i] - l[i]) / bar_range if d == 1 else (h[i] - c[i]) / bar_range
        tr_ = clamp(d * (c[i] - e[i]) / a[i] / 10.0, -1.0, 1.0) if np.isfinite(e[i]) else 0.0
        mom = d * (r[i] - 50.0) / 50.0 if np.isfinite(r[i]) else 0.0
        if not np.isfinite(vol_avg[i]) or vol_avg[i] == 0:
            relvol = 0.33
        else:
            relvol = clamp(v[i] / vol_avg[i] / 3.0, 0.0, 1.0)
        vol_state = clamp(a[i] / atr_avg[i] / 2.0, 0.0, 1.0) if (np.isfinite(atr_avg[i]) and atr_avg[i] > 0) else 0.0
        return np.array([width, bd, loc, tr_, mom, relvol, vol_state])

    out = np.zeros(n, dtype=bool)
    pending = []            # list of dicts
    memF = np.zeros((0, 7)); memR = np.zeros(0)
    last_bull = -100000; last_bear = -100000
    start = max(rng_len, ema_len) + 1

    for i in range(n):
        # 1. resolve earlier setups on this bar
        if pending:
            keep = []
            for s in pending:
                hit_sl = (l[i] <= s['sl']) if s['dir'] == 1 else (h[i] >= s['sl'])
                hit_tp = (h[i] >= s['tp']) if s['dir'] == 1 else (l[i] <= s['tp'])
                expired = (i - s['born']) >= horizon
                if hit_sl or hit_tp or expired:
                    if hit_sl:
                        rr = -1.0
                    elif hit_tp:
                        rr = tp_mult / sl_mult
                    else:
                        rr = (s['dir'] * (c[i] - s['entry']) - cost) / s['risk']
                    win = 1.0 if rr > 0 else 0.0
                    memF = np.vstack([memF, s['feat']]); memR = np.append(memR, win)
                    if len(memR) > max_memory:
                        memF = memF[1:]; memR = memR[1:]
                else:
                    keep.append(s)
            pending = keep

        # 2. detect a new breakout
        if i < start or not np.isfinite(atr_avg[i]) or not np.isfinite(a[i]) or a[i] <= 0:
            continue
        if not (np.isfinite(top[i]) and np.isfinite(bot[i])):
            continue
        prev_top = top[i - 1] if i >= 1 else np.nan
        prev_bot = bot[i - 1] if i >= 1 else np.nan
        bull = (c[i] > top[i] + buf * a[i]) and np.isfinite(prev_top) and (c[i - 1] <= prev_top) \
            and (i - last_bull >= cooldown)
        bear = (c[i] < bot[i] - buf * a[i]) and np.isfinite(prev_bot) and (c[i - 1] >= prev_bot) \
            and (i - last_bear >= cooldown)
        d = 1 if bull else (-1 if bear else 0)
        if d == 0:
            continue
        if d == 1:
            last_bull = i
        else:
            last_bear = i
        feat = features(i, d)
        score = np.nan
        if use_filter and len(memR) >= min_samples:
            dist = np.abs(memF - feat[None, :]).sum(axis=1)
            k = min(k_near, len(memR))
            idx = np.argsort(dist)[:k]
            score = float(memR[idx].mean())
        take = (not use_filter) or (np.isfinite(score) and score >= needed)
        tp = c[i] + d * (cost + tp_mult * a[i])
        sl = c[i] + d * (cost - sl_mult * a[i])
        pending.append({'dir': d, 'born': i, 'entry': c[i], 'tp': tp, 'sl': sl,
                        'risk': sl_mult * a[i], 'feat': feat})
        if take and d == 1:
            out[i] = True
    return out


@rule('rVl6bofO')
def adaptive_breakout_filtered(o, h, l, c, v):
    return _adaptive_events(o, h, l, c, v, use_filter=True)


# diagnostic only: the same breakout with the pattern-memory filter switched off, which is
# what the catalogue row carried before this port. Kept so the difference can be reported.
def adaptive_breakout_unfiltered(o, h, l, c, v):
    return _adaptive_events(o, h, l, c, v, use_filter=False)


DIAGNOSTIC = {'rVl6bofO-unfiltered': adaptive_breakout_unfiltered}
