"""w2-rules.py - catalogue rows 251-500, implemented from the published Pine source.

Every rule is a faithful numpy port of the script's own bullish/long condition, read from
the open-source Pine the author published (fetched per script id). Where the script defines
no entry condition at all (a pure plot), the row is reported as not measurable rather than
invented. Long side only, as MEASURE.md requires.
"""
import numpy as np

EVENTS = {}

def rule(cid):
    def deco(fn):
        EVENTS[cid] = fn
        fn.catalogue_id = cid
        return fn
    return deco

# ---------- helpers ----------
def _nan(n):
    return np.full(n, np.nan)

def sma(x, n):
    out = _nan(len(x))
    if n < 1 or len(x) < n: return out
    cs = np.cumsum(np.nan_to_num(x, nan=0.0))
    out[n-1:] = (cs[n-1:] - np.concatenate([[0.0], cs[:-n]])) / n
    return out

def ema(x, n):
    """ta.ema, starting at the first finite value (so an EMA of a series that begins with
    warmup NaNs, such as MACD, still seeds)."""
    out = _nan(len(x)); a = 2.0/(n+1.0)
    fin = np.flatnonzero(np.isfinite(x))
    if fin.size < n: return out
    s = int(fin[0])
    if len(x) - s < n: return out
    out[s+n-1] = np.nanmean(x[s:s+n])
    for i in range(s+n, len(x)):
        out[i] = a*x[i] + (1-a)*out[i-1]
    return out

def rma(x, n):
    """Wilder smoothing, as ta.rma: seeded with the SMA of the first n finite values."""
    out = _nan(len(x))
    fin = np.flatnonzero(np.isfinite(x))
    if fin.size < n: return out
    s = int(fin[0])
    if len(x) - s < n: return out
    out[s+n-1] = np.nanmean(x[s:s+n])
    for i in range(s+n, len(x)):
        out[i] = (out[i-1]*(n-1) + x[i])/n
    return out

def hma(x, n):
    """ta.hma: wma(2*wma(x,n/2) - wma(x,n), sqrt(n))"""
    half = max(1, int(n/2)); sq = max(1, int(np.sqrt(n)))
    return _wma(2*_wma(x, half) - _wma(x, n), sq)

def _wma(x, n):
    out = _nan(len(x))
    if len(x) < n: return out
    w = np.arange(1, n+1, dtype=float); ws = w.sum()
    for i in range(n-1, len(x)):
        seg = x[i-n+1:i+1]
        if np.isnan(seg).any():
            continue
        out[i] = float(np.dot(seg, w))/ws
    return out

def true_range(h, l, c):
    tr = np.zeros(len(c))
    tr[0] = h[0]-l[0]
    for i in range(1, len(c)):
        tr[i] = max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
    return tr

def atr(h, l, c, n=14):
    return rma(true_range(h, l, c), n)

def rsi(c, n=14):
    d = np.zeros(len(c)); d[1:] = np.diff(c)
    up = rma(np.maximum(d, 0), n); dn = rma(np.maximum(-d, 0), n)
    with np.errstate(all='ignore'):
        rs = np.where(dn > 0, up/dn, np.inf)
    return 100 - 100/(1+rs)

def crossover(a, b):
    out = np.zeros(len(a), dtype=bool)
    out[1:] = (a[1:] > b[1:]) & (a[:-1] <= b[:-1])
    out &= np.isfinite(a) & np.isfinite(b)
    return out

def crossunder(a, b):
    out = np.zeros(len(a), dtype=bool)
    out[1:] = (a[1:] < b[1:]) & (a[:-1] >= b[:-1])
    out &= np.isfinite(a) & np.isfinite(b)
    return out

def highest(x, n):
    out = _nan(len(x))
    for i in range(n-1, len(x)):
        out[i] = np.max(x[i-n+1:i+1])
    return out

def lowest(x, n):
    out = _nan(len(x))
    for i in range(n-1, len(x)):
        out[i] = np.min(x[i-n+1:i+1])
    return out

def supertrend(h, l, c, mult=3.0, period=10):
    """ta.supertrend. Returns (line, direction); direction -1 = uptrend, 1 = downtrend."""
    n = len(c); a = atr(h, l, c, period); hl2 = (h+l)/2.0
    up = hl2 - mult*a; dn = hl2 + mult*a
    line = _nan(n); direction = np.ones(n)
    up_prev = np.nan; dn_prev = np.nan; trend = 1
    for i in range(n):
        if not np.isfinite(a[i]):
            continue
        u = up[i]; d = dn[i]
        if np.isfinite(up_prev):
            u = max(u, up_prev) if c[i-1] > up_prev else u
        if np.isfinite(dn_prev):
            d = min(d, dn_prev) if c[i-1] < dn_prev else d
        if i > 0 and np.isfinite(up_prev) and np.isfinite(dn_prev):
            if trend == -1 and c[i] > dn_prev: trend = 1
            elif trend == 1 and c[i] < up_prev: trend = -1
        up_prev, dn_prev = u, d
        direction[i] = trend
        line[i] = d if trend == -1 else u
    return line, direction

# ---------- rows ----------

# 283 5wGdA8aZ - Dummy SMA Crossover (Dual SMA Trend & Crossover Signals)
# Fast SMA 9 crosses above slow SMA 21 on close.
@rule('5wGdA8aZ')
def sma_9_21_cross(o, h, l, c, v):
    return crossover(sma(c, 9), sma(c, 21))

# 285 KhecQPIM - EMA Crossover Auto Signals [LordFabrizio]
# EMA 9 crosses above EMA 50, signal confirmed on the close of that bar.
@rule('KhecQPIM')
def ema_9_50_cross(o, h, l, c, v):
    return crossover(ema(c, 9), ema(c, 50))

# 287 qj9oRKIH - HULL Moving Average PRO | BUY & SELL [GHS]
# HMA(55) turns from falling to rising: bullish now and not bullish on the previous bar.
@rule('qj9oRKIH')
def hma55_turn_up(o, h, l, c, v):
    m = hma(c, 55); bull = m > np.roll(m, 1); bull[0] = False
    prev = np.roll(bull, 1); prev[0] = True
    return bull & ~prev & np.isfinite(m)

# 298 2e9SjXYd - EMA 8 / 21 / 50 / 200
# The script's own bullish alert: EMA 8 crosses above EMA 21 (it also alerts the 50/200
# golden cross; the fast one is the entry the script marks).
@rule('2e9SjXYd')
def ema_8_21_cross(o, h, l, c, v):
    return crossover(ema(c, 8), ema(c, 21))

# 299 9Ep9fkUD - EMA Slope Oscillator
# Angle of EMA 50 over the last 10 bars, in ATR units: atan(mean move per bar / ATR)*180/pi,
# sensitivity 1.0. A candle turns bullish when the angle rises above +20 degrees.
@rule('9Ep9fkUD')
def ema_slope_20deg(o, h, l, c, v):
    e = ema(c, 50); a = atr(h, l, c, 14)
    ang = _nan(len(c))
    for i in range(10, len(c)):
        if not np.isfinite(e[i]) or not np.isfinite(e[i-10]) or not np.isfinite(a[i]) or a[i] <= 0:
            continue
        per = (e[i]-e[i-10])/10.0
        ang[i] = np.degrees(np.arctan((per/a[i])*1.0))
    return crossover(ang, np.full(len(c), 20.0))

# 290 zQWahkwl - 001 Claude Trade - Supertrend + EMA Reversal Strategy
# Supertrend(3.0, ATR 10) turns up while EMA 9 is above EMA 21, and the position is flat:
# the strategy takes every turn-up that agrees with the EMA pair, so flatness is what the
# next turn-up provides on its own.
@rule('zQWahkwl')
def supertrend_turnup_ema(o, h, l, c, v):
    line, d = supertrend(h, l, c, 3.0, 10)
    turn = (d < 0) & (np.roll(d, 1) > 0); turn[0] = False
    return turn & (ema(c, 9) > ema(c, 21))



# ---------- rows ----------


# 283 5wGdA8aZ - Dummy SMA Crossover (Dual SMA Trend & Crossover Signals)
# Fast SMA 9 crosses above slow SMA 21 on close.
@rule('5wGdA8aZ')
def sma_9_21_cross(o, h, l, c, v):
    return crossover(sma(c, 9), sma(c, 21))

# 285 KhecQPIM - EMA Crossover Auto Signals [LordFabrizio]
# EMA 9 crosses above EMA 50, signal confirmed on the close of that bar.
@rule('KhecQPIM')
def ema_9_50_cross(o, h, l, c, v):
    return crossover(ema(c, 9), ema(c, 50))

# 287 qj9oRKIH - HULL Moving Average PRO | BUY & SELL [GHS]
# HMA(55) turns from falling to rising: bullish now and not bullish on the previous bar.
@rule('qj9oRKIH')
def hma55_turn_up(o, h, l, c, v):
    m = hma(c, 55); bull = m > np.roll(m, 1); bull[0] = False
    prev = np.roll(bull, 1); prev[0] = True
    return bull & ~prev & np.isfinite(m)

# 298 2e9SjXYd - EMA 8 / 21 / 50 / 200
# The script's own bullish alert: EMA 8 crosses above EMA 21 (it also alerts the 50/200
# golden cross; the fast one is the entry the script marks).
@rule('2e9SjXYd')
def ema_8_21_cross(o, h, l, c, v):
    return crossover(ema(c, 8), ema(c, 21))

# 299 9Ep9fkUD - EMA Slope Oscillator
# Angle of EMA 50 over the last 10 bars, in ATR units: atan(mean move per bar / ATR)*180/pi,
# sensitivity 1.0. A candle turns bullish when the angle rises above +20 degrees.
@rule('9Ep9fkUD')
def ema_slope_20deg(o, h, l, c, v):
    e = ema(c, 50); a = atr(h, l, c, 14)
    ang = _nan(len(c))
    for i in range(10, len(c)):
        if not np.isfinite(e[i]) or not np.isfinite(e[i-10]) or not np.isfinite(a[i]) or a[i] <= 0:
            continue
        per = (e[i]-e[i-10])/10.0
        ang[i] = np.degrees(np.arctan((per/a[i])*1.0))
    return crossover(ang, np.full(len(c), 20.0))

# 290 zQWahkwl - 001 Claude Trade - Supertrend + EMA Reversal Strategy
# Supertrend(3.0, ATR 10) turns up while EMA 9 is above EMA 21, and the position is flat:
# the strategy takes every turn-up that agrees with the EMA pair, so flatness is what the
# next turn-up provides on its own.
@rule('zQWahkwl')
def supertrend_turnup_ema(o, h, l, c, v):
    line, d = supertrend(h, l, c, 3.0, 10)
    turn = (d < 0) & (np.roll(d, 1) > 0); turn[0] = False
    return turn & (ema(c, 9) > ema(c, 21))


# ---------- pivot helper (ta.pivothigh / ta.pivotlow) ----------
def pivots(x, left, right):
    """Value of the pivot confirmed at bar i (x[i-right] extreme of x[i-right-left : i+right+1])."""
    n = len(x); out = _nan(n)
    for i in range(left+right, n):
        k = i-right
        seg = x[k-left:k+right+1]
        if len(seg) < left+right+1: continue
        if x[k] == seg.max(): out[i] = x[k]
    return out

def pivotlows(x, left, right):
    n = len(x); out = _nan(n)
    for i in range(left+right, n):
        k = i-right
        seg = x[k-left:k+right+1]
        if len(seg) < left+right+1: continue
        if x[k] == seg.min(): out[i] = x[k]
    return out

# 308 4cGyKjpT - 5/20 SMA Cross
# SMA 5 crosses above SMA 20 on close.
@rule('4cGyKjpT')
def sma_5_20_cross(o, h, l, c, v):
    return crossover(sma(c, 5), sma(c, 20))

# 315 AcdMk6iQ - RSI Cross & EMA Alert Indicator
# RSI(14) crosses up through 60 while the close is above EMA(20).
@rule('AcdMk6iQ')
def rsi60_cross_above_ema20(o, h, l, c, v):
    return crossover(rsi(c, 14), np.full(len(c), 60.0)) & (c > ema(c, 20))

# 300 MobaUQcO - EMA Trend + RSI Labels [Masoodkhan1]
# EMA 20 crosses above EMA 50 (the script's bull cross label).
@rule('MobaUQcO')
def ema_20_50_cross(o, h, l, c, v):
    return crossover(ema(c, 20), ema(c, 50))

# 294 nXCODM3r - Smart Structure BOS & CHOCH PRO [Thomas]
# Close breaks the last confirmed pivot high (5/5) with the previous close below it; the
# break is a BOS or a CHOCH depending on the prior trend, and both are the BUY side. A BUY
# needs the break bar to close above its open and at least 5 bars since the last signal.
@rule('nXCODM3r')
def bos_choch_break(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    ph = pivots(h, 5, 5); pl = pivotlows(l, 5, 5)
    lastHigh = np.nan; highBroken = False
    trend = 0; lastSig = -99
    for i in range(1, n):
        bull = (np.isfinite(lastHigh) and not highBroken and c[i] > lastHigh and c[i-1] <= lastHigh)
        if bull:
            trend = 1; highBroken = True
            if c[i] > o[i] and (i - lastSig) > 5:
                out[i] = True; lastSig = i
        if np.isfinite(ph[i]):
            lastHigh = ph[i]; highBroken = False
    return out

# 289 6w4vnvis - Supply & Demand Zones Pro [LordFabrizio]
# A demand zone is created at each confirmed pivot low (10/10): bottom = the pivot, top =
# bottom + 0.6 ATR(14) at the pivot bar. Five zones are kept, a zone is dropped when a close
# falls below its bottom, and the BUY is a bar that touches a live demand zone, closes above
# its open and closes above the zone's top.
@rule('6w4vnvis')
def demand_zone_rejection(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    pl = pivotlows(l, 10, 10); a = atr(h, l, c, 14)
    zones = []
    for i in range(n):
        if np.isfinite(pl[i]):
            k = i - 10
            if np.isfinite(a[k]):
                zones.append((pl[i], pl[i] + 0.6*a[k]))
                if len(zones) > 5: zones.pop(0)
        if zones:
            zones = [z for z in zones if not (c[i] < z[0])]
        for bot, top in zones:
            if l[i] <= top and h[i] >= bot and c[i] > o[i] and c[i] > top:
                out[i] = True
                break
    return out

# 291 73ERO3es - Hull Trend Enhanced [Badr Edge]
# Fast line a = HMA(hl2, 24); slow line b = the author's triple-Hull of close at 24. BUY when
# b crosses above a, the 200-session SMA is rising and volume is above the previous session's
# 20-session average. (The session filter is intraday-only, so it does not apply on daily bars.)
@rule('73ERO3es')
def hull_ribbon_cross_filtered(o, h, l, c, v):
    L = 24
    src = (h + l)/2.0
    a = hma(src, L)
    p = int(np.floor(L/2))
    b = _wma(_wma(c, int(np.floor(p/3)))*3 - _wma(c, int(np.floor(p/2))) - _wma(c, p), p)
    crossUp = (b > a) & (np.roll(b, 1) < np.roll(a, 1))
    slow = sma(c, 200); slope = np.sign(slow - np.roll(slow, 1))
    volAvg = np.roll(sma(v, 20), 1)
    volOk = ~np.isfinite(v) | ~np.isfinite(volAvg) | (v > 1.0*volAvg)
    out = crossUp & (slope == 1) & volOk
    out[0] = False
    return out

def weekly_blocks(o, h, l, c, k=5):
    """Weekly OHLC from k-session blocks (the EGX week runs Sunday-Thursday, five sessions).
    The last block is the partial week in progress, as TradingView's weekly series is."""
    n = len(c); nb = (n + k - 1)//k
    O = _nan(nb); H = _nan(nb); L = _nan(nb); C = _nan(nb)
    for b in range(nb):
        s = b*k; e = min(n, s+k)
        O[b] = o[s]; H[b] = np.nanmax(h[s:e]); L[b] = np.nanmin(l[s:e]); C[b] = c[e-1]
    return O, H, L, C

def map_weekly(w, n, k=5):
    out = _nan(n)
    for i in range(n):
        b = min(len(w)-1, i//k)
        if b >= 0: out[i] = w[b]
    return out

def stoch_kd(C, H, L, len_=19, smooth=4):
    n = len(C); raw = _nan(n)
    for i in range(len_-1, n):
        hh = np.nanmax(H[i-len_+1:i+1]); ll = np.nanmin(L[i-len_+1:i+1])
        raw[i] = 100.0*(C[i]-ll)/(hh-ll) if hh > ll else np.nan
    K = sma(raw, smooth)
    return K, sma(K, smooth)

# 326 7iE4jpFE - Freedom SMA's
@rule('7iE4jpFE')
def power_stock_52wk_high(o, h, l, c, v):
    n = len(c)
    ma = [sma(c, k) for k in (25, 50, 100, 200)]
    priorHigh = _nan(n)
    for i in range(1, n):
        s = max(0, i-252)
        priorHigh[i] = np.nanmax(h[s:i])
    up = (c > ma[0]) & (c > ma[1]) & (c > ma[2]) & (c > ma[3]) & (h > priorHigh)
    WO, WH, WL, WC = weekly_blocks(o, h, l, c, 5)
    K, D = stoch_kd(WC, WH, WL, 19, 4)
    Kr = np.zeros(len(K), dtype=bool); Kr[1:] = (K[1:] > K[:-1]) & (D[1:] > D[:-1])
    rising = (K > 32) & Kr
    return up & map_weekly(rising.astype(float), n, 5).astype(bool) & np.isfinite(ma[3])

# 327 sZ6D5V0E - MA Ribbon
@rule('sZ6D5V0E')
def ema_ribbon_alignment(o, h, l, c, v):
    lens = [10 + 5*k for k in range(6)]
    m = [ema(c, L) for L in lens]
    up = np.ones(len(c), dtype=bool)
    for k in range(5):
        up &= (m[k] > m[k+1])
    up &= np.isfinite(m[5])
    prev = np.roll(up, 1); prev[0] = False
    return up & ~prev

# 313 JcYYJnn0 - Four EMA + Supertrend
@rule('JcYYJnn0')
def supertrend_flip_up(o, h, l, c, v):
    line, d = supertrend(h, l, c, 3.0, 10)
    out = np.zeros(len(c), dtype=bool)
    out[1:] = (d[:-1] > d[1:])
    return out

# 311 quTAKY6k - EMA Crossover by GA
@rule('quTAKY6k')
def ema_9_21_cross_dema_filter(o, h, l, c, v):
    e1 = ema(c, 9); e2 = ema(c, 21)
    d = 2*ema(c, 100) - ema(ema(c, 100), 100)
    return crossover(e1, e2) & (c > d)

def stdev(x, n):
    out = _nan(len(x))
    for i in range(n-1, len(x)):
        out[i] = np.nanstd(x[i-n+1:i+1])
    return out

def linreg(x, n, offset=0):
    """ta.linreg: least-squares fitted value at `offset` bars back from the window end."""
    out = _nan(len(x)); t = np.arange(n, dtype=float); tc = t - t.mean(); den = (tc**2).sum()
    for i in range(n-1, len(x)):
        seg = x[i-n+1:i+1]
        if np.isnan(seg).any(): continue
        b = (tc*(seg - seg.mean())).sum()/den
        a = seg.mean() - b*t.mean()
        out[i] = a + b*(n-1-offset)
    return out

# 316 WqTJXqor - RSI Pro - Buy & Sell
# RSI(14) crosses up through the buy level of 20.
@rule('WqTJXqor')
def rsi_cross_20(o, h, l, c, v):
    return crossover(rsi(c, 14), np.full(len(c), 20.0))

# 314 RhqyGZRa - SGT MACD Pro
# MACD(12,26,9): the MACD line crosses above its signal line.
@rule('RhqyGZRa')
def macd_cross_up(o, h, l, c, v):
    macd = ema(c, 12) - ema(c, 26)
    sig = ema(macd, 9)
    return crossover(macd, sig)

# 312 uZl9ShEu - Trend_Pro
# EMA 24 crosses above EMA 50 (the script's fast pair; it also marks the 50/200 cross).
@rule('uZl9ShEu')
def ema_24_50_cross(o, h, l, c, v):
    return crossover(ema(c, 24), ema(c, 50))

# 324 U9rJAim7 - [PCA] Squeeze Momentum Pro
# Bollinger(20,2) inside Keltner(20,1.5 of true range) is the squeeze; the BUY alert is the
# squeeze releasing while the momentum value (linear regression of close minus the mean of
# the high-low mid and the 20-session SMA) is positive.
@rule('U9rJAim7')
def squeeze_release_up(o, h, l, c, v):
    bb_basis = sma(c, 20); bb_dev = 2.0*stdev(c, 20)
    ub = bb_basis + bb_dev; lb = bb_basis - bb_dev
    tr = true_range(h, l, c)
    kc_ma = sma(c, 20); kc_rng = sma(tr, 20)
    uk = kc_ma + kc_rng*1.5; lk = kc_ma - kc_rng*1.5
    on = (lb > lk) & (ub < uk)
    off = (lb < lk) & (ub > uk)
    mean_hl = (highest(h, 20) + lowest(l, 20))/2.0
    mean_all = (mean_hl + sma(c, 20))/2.0
    mom = linreg(c - mean_all, 20, 0)
    prev_on = np.roll(on, 1); prev_on[0] = False
    return off & prev_on & (mom > 0)

# 317 tTdK1CEW - KS_Equity Tool
# The BUY alert is the first bar of the bullish state: close at or above SMA(40) with
# EMA(10) above EMA(20), entering that state from anything else.
@rule('tTdK1CEW')
def equity_tool_buy(o, h, l, c, v):
    n = len(c)
    e1 = ema(c, 10); e2 = ema(c, 20); trend = sma(c, 40)
    dirTrend = np.where(c >= trend, 1, -1)
    buyCond = (dirTrend == 1) & (e1 > e2)
    sellCond = (dirTrend == -1) & (e1 < e2)
    cond = np.zeros(n, dtype=int)
    for i in range(1, n):
        if not np.isfinite(trend[i]) or not np.isfinite(e2[i]): continue
        prev = cond[i-1]
        if prev != 1 and buyCond[i]: cond[i] = 1
        elif prev != -1 and sellCond[i]: cond[i] = -1
        else: cond[i] = prev
    out = np.zeros(n, dtype=bool)
    out[1:] = (cond[1:] == 1) & (cond[:-1] != 1)
    return out

# 365 RdDADdk0 - Supertrend Indicator Trend Direction & BUY/SELL Signals
# Supertrend(3.0, ATR 10) flips from bearish to bullish.
@rule('RdDADdk0')
def supertrend_buy_flip(o, h, l, c, v):
    line, d = supertrend(h, l, c, 3.0, 10)
    out = np.zeros(len(c), dtype=bool)
    out[1:] = (d[:-1] > d[1:])
    return out

# 363 AjWtPUsm - Recovery Pace Map [Harmony Algo]
# A 24-session displacement of at least 2 ATR(21) and 0.35 of the 24-session absolute travel,
# closing beyond the prior 24-session extreme, arms a recovery in the opposite direction.
# The BUY is the second consecutive close beyond the halfway point of the 24-session move,
# while the close has not crossed the 0.15-ATR invalidation; the setup dies at its deadline.
@rule('AjWtPUsm')
def recovery_pace_buy(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    a = atr(h, l, c, 21); a = np.roll(a, 1); a[0] = np.nan
    chg = np.zeros(n); chg[1:] = np.abs(np.diff(c))
    direction = 0; consecutive = 0; lastSignal = None
    midpoint = np.nan; invalidation = np.nan; buffer = np.nan; deadline = 0; blankNext = False
    for i in range(25, n):
        travel = chg[i-23:i+1].sum()
        disp = c[i] - c[i-24]
        preH = np.max(c[i-24:i]); preL = np.min(c[i-24:i])
        unit = a[i]
        significant = (np.isfinite(unit) and unit > 0 and travel > 0 and abs(disp) >= 2.0*unit
                       and abs(disp) >= 0.35*travel)
        setupSide = 1 if (significant and c[i] < preL) else (-1 if (significant and c[i] > preH) else 0)
        if direction != 0:
            broken = direction*(c[i]-invalidation) < 0
            consecutive = consecutive+1 if direction*(c[i]-midpoint) >= buffer else 0
            buy = False
            if not broken and consecutive == 2:
                buy = direction == 1
            if broken or buy or i >= deadline:
                if buy: out[i] = True; lastSignal = i
                direction = 0; blankNext = True
        elif blankNext:
            blankNext = False
        elif setupSide != 0 and (lastSignal is None or i-lastSignal >= 12):
            center = (c[i] + c[i-24])/2.0
            legBars = 0
            for off in range(1, 13):
                if i-off < 0: break
                if setupSide*(c[i-off]-center) >= 0:
                    legBars = off; break
            if legBars >= 3:
                direction = setupSide; deadline = i+legBars; consecutive = 0
                midpoint = center
                invalidation = c[i] - direction*0.15*unit
                buffer = 0.05*unit
    return out

# 371 3Q7PDxTf - BNF Auto Deviation and Reversal Signals
# The BNF buy: close at least 20% below the 20-session SMA (the automatic threshold for a
# stock; SPY/QQQ use -6%/-10% but those are index modes), on volume at least 1.5x its
# 20-session average, with a lower wick of at least 40% of the bar's range. The EMA200
# condition only applies to the SPY/QQQ modes, so it does not apply here.
@rule('3Q7PDxTf')
def bnf_deviation_buy(o, h, l, c, v):
    s = sma(c, 20)
    dev = np.where(s != 0, (c - s)/np.where(s != 0, s, np.nan)*100.0, np.nan)
    volOk = v >= sma(v, 20)*1.5
    rng = h - l
    wick = np.where(rng > 0, (np.minimum(o, c) - l)/np.where(rng > 0, rng, np.nan)*100.0, np.nan)
    return (dev <= -20.0) & volOk & (wick >= 40.0)

# 364 W4GotYRG - SGT Supertrend
# Supertrend(3.0, ATR 10) flips up (bullish now, bearish on the previous bar).
@rule('W4GotYRG')
def sgt_supertrend_flip_up(o, h, l, c, v):
    line, d = supertrend(h, l, c, 3.0, 10)
    out = np.zeros(len(c), dtype=bool)
    out[1:] = (d[:-1] > d[1:])
    return out

# 366 a9vHK0Hg - ZACS RSI + OB/OS Return Signals
# RSI(14) crosses back above the 30 oversold level (the script's BUY return signal).
@rule('a9vHK0Hg')
def rsi_return_from_oversold(o, h, l, c, v):
    return crossover(rsi(c, 14), np.full(len(c), 30.0))

# 357 UlSIlvaG - Flip Scorecard
# Chandelier trail: long stop = highest high of 22 sessions - 3 x ATR(22), short stop = the
# mirror. The trend flips up when the close crosses above the short stop; the BUY is the flip.
@rule('UlSIlvaG')
def chandelier_flip_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    a = rma(true_range(h, l, c), 22)
    rawLong = highest(h, 22) - 3.0*a
    rawShort = lowest(l, 22) + 3.0*a
    longStop = np.nan; shortStop = np.nan; d = 0; prevD = 0
    for i in range(1, n):
        prevLong, prevShort = longStop, shortStop
        if np.isfinite(prevLong) and c[i-1] > prevLong: longStop = max(rawLong[i], prevLong)
        else: longStop = rawLong[i]
        if np.isfinite(prevShort) and c[i-1] < prevShort: shortStop = min(rawShort[i], prevShort)
        else: shortStop = rawShort[i]
        prevD = d
        if np.isfinite(prevShort) and c[i] > prevShort: d = 1
        elif np.isfinite(prevLong) and c[i] < prevLong: d = -1
        if d == 1 and prevD != 1 and i > 22: out[i] = True
    return out

# 411 novCQ32T - Ichimoku Cloud + Close Alerts
# BUY when the close is above the cloud that sits under the current bar (the leading spans
# taken 25 bars back), and the last signal was not already a BUY.
@rule('novCQ32T')
def ichimoku_close_above_cloud(o, h, l, c, v):
    n = len(c)
    def donchian(k):
        return (lowest(l, k) + highest(h, k))/2.0
    conv = donchian(9); base = donchian(26)
    lead1 = (conv + base)/2.0; lead2 = donchian(52)
    top = np.maximum(np.roll(lead1, 25), np.roll(lead2, 25))
    out = np.zeros(n, dtype=bool); trend = 0
    for i in range(n):
        if not np.isfinite(top[i]): continue
        if c[i] > top[i] and trend != 1:
            out[i] = True; trend = 1
        elif c[i] < np.minimum(np.roll(lead1, 25)[i], np.roll(lead2, 25)[i]):
            trend = -1
    return out

# 413 z68PCvqa - KacangKuaci Qullamaggie Screener (Steps 1-4)
# The screener's own signal column with its defaults (Step 4 off): signal 1, a liquid top
# performer that has gone quiet and is resting on its 10/20 SMA with volume drying up. The
# breakout flag (signal 2) is off by default, so the setup is the event the script reports.
@rule('z68PCvqa')
def qullamaggie_setup(o, h, l, c, v):
    adr = 100*(sma(h/np.where(l > 0, l, np.nan), 20) - 1)
    av20 = sma(v, 20); av50 = sma(v, 50); dol = sma(c*v, 20)/1e6
    step1 = (c >= 1.0) & (av20 >= 40000) & (dol >= 1.5) & (adr >= 2.2)
    p1 = 100*(c/np.roll(c, 21) - 1); p3 = 100*(c/np.roll(c, 63) - 1); p6 = 100*(c/np.roll(c, 126) - 1)
    step2 = (p1 >= 25.0) | (p3 >= 50.0) | (p6 >= 100.0)
    s10 = sma(c, 10); s20 = sma(c, 20); s50 = sma(c, 50)
    recentRange = 100*(sma(h/np.where(l > 0, l, np.nan), 5) - 1)
    recentVol = sma(v, 5)
    dist = np.minimum(100*np.abs(c-s10)/s10, 100*np.abs(c-s20)/s20)
    step3 = (s10 > s20) & (c > s50) & (recentRange <= 0.8*adr) & (dist <= 3.0) & (recentVol <= 0.8*av50)
    return step1 & step2 & step3

# 400 4o8VH5Rz - 200-Day Whipsaw Counter [Simple]
# The close crosses above its 200-session SMA (the script's up-cross; it also counts the
# whipsaw when price crosses back within 10 bars).
@rule('4o8VH5Rz')
def close_cross_200sma(o, h, l, c, v):
    return crossover(c, sma(c, 200))

# 390 8N5SixU8 - RSI Divergence + Median Line Cross Alerts
# RSI(14) crosses above the median level of 50.
@rule('8N5SixU8')
def rsi_median_cross_up(o, h, l, c, v):
    return crossover(rsi(c, 14), np.full(len(c), 50.0))

# 483 ROAioLv2 - Williams% Trend Signals
# %R(42) turns back up through -80 while the close is above a 200-session SMA that is higher
# than it was 10 bars ago; after a signal %R has to rise above -50 before the next one.
@rule('ROAioLv2')
def williams_pct_trend_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    hh = highest(h, 42); ll = lowest(l, 42)
    w = np.where(hh-ll > 0, -100.0*(hh-c)/np.where(hh-ll > 0, hh-ll, np.nan), np.nan)
    ma = sma(c, 200)
    up = (c > ma) & (ma > np.roll(ma, 10))
    arm = True
    for i in range(1, n):
        if np.isfinite(w[i-1]) and w[i-1] > -50.0: arm = True
        turnUp = np.isfinite(w[i]) and np.isfinite(w[i-1]) and w[i] > -80.0 and w[i-1] <= -80.0
        if turnUp and up[i] and arm:
            out[i] = True; arm = False
    return out

# 469 nyNkgDnt - SGT Stochastic RSI
# Stochastic of RSI(14) over 14 bars, K = SMA(3), D = SMA(3): the bullish marker is K crossing
# above D while K is still in the oversold zone (at or below 20).
@rule('nyNkgDnt')
def stoch_rsi_bull_cross_oversold(o, h, l, c, v):
    r = rsi(c, 14)
    n = len(c); raw = _nan(n)
    for i in range(13, n):
        hh = np.nanmax(r[i-13:i+1]); ll = np.nanmin(r[i-13:i+1])
        raw[i] = 100.0*(r[i]-ll)/(hh-ll) if hh > ll else np.nan
    K = sma(raw, 3); D = sma(K, 3)
    return crossover(K, D) & (K <= 20.0)

# 355 rrZZ9Te3 - Discipline Score
# A weighted score of MACD(12,26,9 with an SMA signal line), RSI(14) crossings and RSI level,
# plus a support/resistance adjustment against the prior 126-session low and high. The BUY is
# the first bar of score >= 3 with RSI at or below 72.
@rule('rrZZ9Te3')
def discipline_score_buy(o, h, l, c, v):
    n = len(c)
    r = rsi(c, 14)
    macd = ema(c, 12) - ema(c, 26); sig = sma(macd, 9); hist = macd - sig
    support = np.roll(lowest(l, 126), 1); resist = np.roll(highest(h, 126), 1)
    cu_m = crossover(macd, sig); cd_m = crossunder(macd, sig)
    cu_30 = crossover(r, np.full(n, 30.0)); cd_70 = crossunder(r, np.full(n, 70.0))
    cu_50 = crossover(r, np.full(n, 50.0)); cd_50 = crossunder(r, np.full(n, 50.0))
    score = np.zeros(n)
    for i in range(n):
        s = 0.0
        s += 2.0 if (np.isfinite(macd[i]) and np.isfinite(sig[i]) and macd[i] > sig[i]) else -2.0
        s += 0.75 if (np.isfinite(hist[i]) and np.isfinite(hist[i-1]) and hist[i] > hist[i-1]) else -0.75
        s += 2.0 if cu_m[i] else 0.0
        s += -2.0 if cd_m[i] else 0.0
        s += 3.5 if cu_30[i] else 0.0
        s += -3.5 if cd_70[i] else 0.0
        s += 2.0 if cu_50[i] else 0.0
        s += -2.0 if cd_50[i] else 0.0
        if np.isfinite(r[i]):
            s += 1.0 if r[i] >= 55 else (-1.0 if r[i] <= 45 else 0.0)
        if np.isfinite(support[i]) and np.isfinite(resist[i]) and support[i] > 0 and c[i] > 0:
            supDist = (c[i]/support[i] - 1)*100; resDist = (resist[i]/c[i] - 1)*100
            if s > 0:
                s += 1.0 if supDist < 3 else 0.0
                s += -2.0 if resDist < 2 else (-0.5 if resDist < 5 else 0.0)
            elif s < 0:
                s += 1.0 if resDist < 3 else 0.0
                s += -3.0 if supDist < 0 else (-1.0 if supDist < 3 else 0.0)
        score[i] = s
    buy = (score >= 3) & (r <= 72)
    prev = np.roll(buy, 1); prev[0] = False
    return buy & ~prev

# 388 pIuyqZwN - Ratchet Trail [SoberLine]
# The trail is an ATR ratchet (ATR 10, 2.2x) that flips direction when the close crosses it;
# the signal is the flip up, on a closed bar, not on the first bar after a market break
# (a daily series has no intraday breaks, so that hold-back never applies here).
@rule('pIuyqZwN')
def ratchet_trail_flip_up(o, h, l, c, v):
    line, d = supertrend(h, l, c, 2.2, 10)
    out = np.zeros(len(c), dtype=bool)
    out[1:] = (d[:-1] > d[1:])
    return out

# 459 4Wu5CA4x - Median Absolute Deviation Bands | NickJoan
# Median(35) of close with MAD(37) x 1.4826 bands (1.45 up, 1.20 down). The close closing
# above the previous bar's upper band turns the state bullish; the signal is the first bar of
# that state.
@rule('4Wu5CA4x')
def mad_band_break_up(o, h, l, c, v):
    n = len(c); med = _nan(n); mad = _nan(n)
    for i in range(34, n):
        med[i] = np.median(c[i-34:i+1])
        devs = np.abs(c[i-36:i+1] - med[i])
        mad[i] = np.median(devs)*1.4826
    ub = med + mad*1.45
    state = np.zeros(n, dtype=int)
    for i in range(1, n):
        if np.isfinite(ub[i-1]) and c[i] > ub[i-1]: state[i] = 1
        elif np.isfinite(med[i-1]) and np.isfinite(mad[i-1]) and c[i] < (med[i-1] - mad[i-1]*1.20): state[i] = -1
        else: state[i] = state[i-1]
    out = np.zeros(n, dtype=bool)
    out[1:] = (state[1:] == 1) & (state[:-1] != 1)
    return out

# 348 1hCeom4D - Auction Response Map [Harmony Algo]
# After a 24-session drift down of at least max(2 ATR(21), 0.25 of the 24-session travel) with
# the last six bars' down probes outweighing the up probes and the six-bar response positive,
# a closing trigger is set at the six-bar body high + 0.08 ATR with the six-bar wick low as the
# guard. The BUY is a close that holds the trigger without touching the guard.
@rule('1hCeom4D')
def auction_response_buy(o, h, l, c, v):
    n = len(c); span = 6; window = 8
    out = np.zeros(n, dtype=bool)
    a = atr(h, l, c, 21)
    unit = np.roll(a, span)
    drift = np.full(n, np.nan); travel = np.full(n, np.nan)
    chg = np.zeros(n); chg[1:] = np.abs(np.diff(c))
    for i in range(n):
        if i-span-24 >= 0: drift[i] = c[i-span] - c[i-span-24]
        if i >= 24: travel[i] = chg[i-23:i+1].sum()
    upProbe = np.full(n, np.nan); downProbe = np.full(n, np.nan); response = np.full(n, np.nan)
    bodyHigh = highest(np.maximum(o, c), span); bodyLow = lowest(np.minimum(o, c), span)
    wickLow = lowest(l, span)
    for i in range(span-1, n):
        sl = slice(i-span+1, i+1)
        upProbe[i] = (h[sl]-o[sl]).sum(); downProbe[i] = (o[sl]-l[sl]).sum(); response[i] = (c[sl]-o[sl]).sum()
    side = 0; armed = 0; lastSignal = -12; trigger = np.nan; guard = np.nan; scale = np.nan
    prevVisibleSide = 0
    for i in range(1, n):
        u = unit[i]; tr = np.roll(travel, span)[i]
        if not np.isfinite(u) or u <= 0: continue
        minDrift = max(2.0*u, 0.25*tr) if np.isfinite(tr) else np.nan
        candidate = 0
        if np.isfinite(minDrift) and np.isfinite(drift[i]) and np.isfinite(upProbe[i]) and np.isfinite(response[i]):
            buyWatch = (drift[i] <= -minDrift and downProbe[i] >= max(2.0*u, 1.10*upProbe[i])
                        and response[i] >= 0.28*u)
            if buyWatch: candidate = 1
        if side != 0:
            advance = side*(c[i]-trigger)
            failed = side*(c[i]-guard) < 0 or advance > 0.85*scale
            bought = False
            if not failed and advance >= 0:
                bought = True; lastSignal = i
            if bought and side == 1: out[i] = True
            if failed or bought or (i-armed) >= window: side = 0
        elif prevVisibleSide == 0 and (i-lastSignal) >= 12 and candidate == 1:
            candTrig = bodyHigh[i] + 0.08*u; candGuard = wickLow[i]
            width = candTrig - candGuard
            if 0.65*u <= width <= 4.0*u:
                side = 1; armed = i; scale = u; trigger = candTrig; guard = candGuard
        prevVisibleSide = side
    return out

# 333 zDhcYrnH - Waves of EMA + pi + cotraction CAT
# A green candle that closes at or above any of the nine EMAs (8/13/16/21/28/35/42/50/60)
# after closing below it on the previous bar. The 314 EMA is drawn but excluded from signals.
@rule('zDhcYrnH')
def ema_fan_reclaim(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    green = c > o
    for L in (8, 13, 16, 21, 28, 35, 42, 50, 60):
        e = ema(c, L)
        out |= green & (c >= e) & (np.roll(c, 1) < np.roll(e, 1)) & np.isfinite(e)
    out[0] = False
    return out

# 479 03HmOmHj - Volume Product MA [ZirveAlgo]
# VPMA = SMA(hl2 x volume, 50) / SMA(volume, 50). Its slope over five bars, divided by ATR(14),
# turning above +0.03 is the bullish trend start.
@rule('03HmOmHj')
def vpma_slope_bullish(o, h, l, c, v):
    hl2 = (h + l)/2.0
    av = sma(v, 50)
    vpma = sma(hl2*v, 50)/np.where(av > 0, av, np.nan)
    a = atr(h, l, c, 14)
    slope = np.where(a > 0, (vpma - np.roll(vpma, 5))/(5.0*np.where(a > 0, a, np.nan)), np.nan)
    bull = np.isfinite(slope) & (slope > 0.03)
    prev = np.roll(bull, 1); prev[0] = True
    return bull & ~prev

# 416 ucuaznYS - MACD Divergence - Momentum Profile [PSL]
# Regular bullish divergence on the MACD (12,26,9): a confirmed pivot low (5/5) in price that
# is lower than the previous pivot low while the MACD at that pivot is higher than at the
# previous one, the two pivots no more than 60 bars apart. The signal prints on the bar the
# pivot is confirmed.
@rule('ucuaznYS')
def macd_bull_divergence(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    macd = ema(c, 12) - ema(c, 26)
    pl = pivotlows(l, 5, 5)
    prevLow = np.nan; prevLowM = np.nan; prevAt = None
    for i in range(n):
        if np.isfinite(pl[i]):
            k = i-5
            pm = macd[k]
            if np.isfinite(pm) and prevAt is not None and np.isfinite(prevLow) and np.isfinite(prevLowM):
                recent = (k - prevAt) <= 60
                reg = recent and pl[i] < prevLow and pm > prevLowM and (pm - prevLowM) >= 0.0
                if reg: out[i] = True
            prevLow = pl[i]; prevLowM = pm; prevAt = k
    return out

# 397 CXkBXYSL - W%R + Supertrend Momentum Classification
# The script classifies a bullish signal three ways: GOOD when Williams %R(140) crossing up
# through -80 and the Supertrend (3.0, ATR 7) flip land on the same bar, MOMENTUM when the
# Supertrend confirms within 3 bars of a %R cross, LAG when the %R cross confirms within 3
# bars of a Supertrend flip. All three are the script's bullish alerts, so the event is any
# of them. The simultaneous-only version fires once in twenty years on this panel.
@rule('CXkBXYSL')
def wr_supertrend_bull_classified(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    hh = highest(h, 140); ll = lowest(l, 140)
    wr = np.where(hh-ll > 0, -100.0*(hh-c)/np.where(hh-ll > 0, hh-ll, np.nan), np.nan)
    wrBull = crossover(wr, np.full(n, -80.0))
    line, d = supertrend(h, l, c, 3.0, 7)
    stBull = np.zeros(n, dtype=bool); stBull[1:] = (d[:-1] > d[1:])
    window = 3
    wrBar = None; stBar = None
    for i in range(n):
        if wrBar is not None and i - wrBar > window: wrBar = None
        if stBar is not None and i - stBar > window: stBar = None
        if wrBull[i] or stBull[i]:
            if wrBull[i] and stBull[i]:
                out[i] = True; wrBar = None; stBar = None
            elif stBull[i] and wrBar is not None and (i - wrBar) <= window:
                out[i] = True; wrBar = None; stBar = None
            elif wrBull[i] and stBar is not None and (i - stBar) <= window:
                out[i] = True; wrBar = None; stBar = None
            else:
                if wrBull[i]: wrBar = i
                if stBull[i]: stBar = i
    return out

# 442 LuwqnL3q - Cruise Control - Adaptive Trend System [CUAT]
# An ATR ratchet whose distance widens as the trend gets noisier: multiplier = 1.5 + 2.5 x
# (1 - efficiency ratio over 20 bars). The line ratchets up while the regime is bullish and
# flips when the close crosses it; the BUY is the flip up.
@rule('LuwqnL3q')
def cruise_control_flip_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    a = atr(h, l, c, 14)
    chg = np.zeros(n); chg[1:] = np.abs(np.diff(c))
    d = 1; line = np.nan; prevDir = 1
    for i in range(20, n):
        if not np.isfinite(a[i]): continue
        change = abs(c[i] - c[i-20]); noise = chg[i-19:i+1].sum()
        er = change/noise if noise > 0 else 0.0
        mult = 1.5 + (4.0 - 1.5)*(1 - er)
        upLine = c[i] - mult*a[i]; dnLine = c[i] + mult*a[i]
        prevDir = d
        if not np.isfinite(line): line = upLine
        elif d == 1:
            line = max(line, upLine)
            if c[i] < line: d = -1; line = dnLine
        else:
            line = min(line, dnLine)
            if c[i] > line: d = 1; line = upLine
        if d == 1 and prevDir == -1: out[i] = True
    return out

def adx(h, l, c, diLen=14, adxLen=14):
    """ta.dmi: Wilder +DM/-DM, +DI/-DI, DX and its Wilder average."""
    n = len(c)
    pdm = np.zeros(n); ndm = np.zeros(n)
    for i in range(1, n):
        up = h[i]-h[i-1]; dn = l[i-1]-l[i]
        pdm[i] = up if (up > dn and up > 0) else 0.0
        ndm[i] = dn if (dn > up and dn > 0) else 0.0
    tr = true_range(h, l, c)
    atr_ = rma(tr, diLen)
    pdi = 100.0*rma(pdm, diLen)/np.where(atr_ > 0, atr_, np.nan)
    ndi = 100.0*rma(ndm, diLen)/np.where(atr_ > 0, atr_, np.nan)
    s = pdi + ndi
    dx = 100.0*np.abs(pdi-ndi)/np.where(s > 0, s, np.nan)
    return pdi, ndi, rma(dx, adxLen)

# 494 EOPpIxpz - ADX Adaptive Baseline | NAL
# The baseline blends a 40 EMA and an 80 EMA by the ADX(14) regime weight (clamped between
# ADX 10 and 50). The state turns bullish when the close is above the baseline and the
# baseline is rising; the signal is the first bar of that state.
@rule('EOPpIxpz')
def adx_adaptive_baseline_bull(o, h, l, c, v):
    n = len(c)
    _, _, a = adx(h, l, c, 14, 14)
    w = np.clip((a-10.0)/40.0, 0.0, 1.0)
    base = ema(c, 40)*w + ema(c, 80)*(1.0-w)
    state = np.zeros(n, dtype=int)
    for i in range(1, n):
        if not np.isfinite(base[i]) or not np.isfinite(base[i-1]): state[i] = state[i-1]; continue
        if c[i] > base[i] and base[i] > base[i-1]: state[i] = 1
        elif c[i] < base[i] and base[i] < base[i-1]: state[i] = -1
        else: state[i] = state[i-1]
    out = np.zeros(n, dtype=bool)
    out[1:] = (state[1:] == 1) & (state[:-1] != 1)
    return out

# 495 7IQQfU6N - Aggregated Volume Spike
# On a stock the series is the plain volume: a spike is volume at or above 1.4x the previous
# bar's 50-EMA of volume. The bullish marker is a spike on a candle that closes at or above
# its open. (The aggregation across exchanges only applies to crypto.)
@rule('7IQQfU6N')
def volume_spike_bull(o, h, l, c, v):
    base = np.roll(ema(v, 50), 1)
    spike = np.isfinite(base) & (v >= base*1.4)
    return spike & (c >= o)

# 407 BgYRbb99 - DipDaddyX Traffic Light
# Green light = close above EMA(21), EMA(21) above SMA(50), SMA(50) above SMA(200), and not
# capped by heavy distribution (6 or more distribution days in the last 25 sessions, where a
# distribution day is a down close of 0.2% or more on higher volume, cancelled when price
# closes 5% above it). The BUY is the first bar of green. Follow-through days reset the count.
@rule('BgYRbb99')
def traffic_light_green(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    e21 = ema(c, 21); s50 = sma(c, 50); s200 = sma(c, 200)
    chg = np.zeros(n); chg[1:] = (c[1:]/np.where(c[:-1] > 0, c[:-1], np.nan) - 1)*100
    ddBar = []; ddClose = []
    confirmed = True; ftdLow = np.nan; swingLow = np.nan; rallyDay = 0
    prev = 0
    for i in range(1, n):
        if not (np.isfinite(e21[i]) and np.isfinite(s200[i])): continue
        hasVol = np.isfinite(v[i]) and v[i] > 0
        isDD = hasVol and np.isfinite(chg[i]) and chg[i] <= -0.2 and v[i] > v[i-1]
        hi52 = np.nanmax(h[max(0, i-251):i+1])
        dd52 = (1 - c[i]/hi52)*100 if hi52 > 0 else np.nan
        isFTD = False
        if hasVol and np.isfinite(dd52):
            if dd52 >= 8.0 and confirmed and (not np.isfinite(ftdLow) or l[i] < ftdLow):
                confirmed = False; ftdLow = np.nan; swingLow = l[i]; rallyDay = 0
            if not confirmed:
                if not np.isfinite(swingLow) or l[i] < swingLow:
                    swingLow = l[i]; rallyDay = 0
                elif rallyDay == 0:
                    rallyDay = 1 if c[i] > c[i-1] else 0
                else:
                    rallyDay += 1
                if rallyDay >= 4 and np.isfinite(chg[i]) and chg[i] >= 1.7 and v[i] > v[i-1]:
                    isFTD = True; confirmed = True; ftdLow = swingLow; rallyDay = 0
                elif i >= 1 and h[i] >= np.nanmax(h[max(0, i-252):i]):
                    confirmed = True; ftdLow = np.nan; rallyDay = 0
            if confirmed and np.isfinite(ftdLow) and i >= 1 and h[i] >= np.nanmax(h[max(0, i-252):i]):
                ftdLow = np.nan
        if isDD: ddBar.append(i); ddClose.append(c[i])
        if isFTD: ddBar = []; ddClose = []
        keep = []
        for b, cl in zip(ddBar, ddClose):
            if not (i - b >= 25 or c[i] >= cl*(1 + 5.0/100)):
                keep.append((b, cl))
        if keep: ddBar = [k[0] for k in keep]; ddClose = [k[1] for k in keep]
        else: ddBar = []; ddClose = []
        heavy = len(ddBar) >= 6
        stackUp = (c[i] > e21[i]) and (e21[i] > s50[i]) and (s50[i] > s200[i])
        stackDn = (c[i] < e21[i]) and (c[i] < s50[i]) and (c[i] < s200[i]) and (e21[i] < s50[i])
        light = 0 if (stackUp and heavy) else (1 if stackUp else (-1 if stackDn else 0))
        if light == 1 and prev != 1: out[i] = True
        prev = light
    return out

# 445 TFOneXeI - Dual Relative Strength Index
# Regular bullish divergence on the fast RSI(6): a confirmed pivot low (5/5) where RSI 6 is
# below RSI 24 and no RSI 6/24 crossover has happened since the pivot; the second pivot has a
# lower close and a higher RSI 6, 5 to 60 bars after the first.
@rule('TFOneXeI')
def dual_rsi_bull_divergence(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    r1 = rsi(c, 6); r2 = rsi(c, 24)
    pl = pivotlows(r1, 5, 5)
    hasCross = np.zeros(n, dtype=bool)
    hasCross[1:] = ((r1[1:] > r2[1:]) != (r1[:-1] > r2[:-1]))
    lastCross = None; prevBar = None; prevRsi = np.nan; prevClose = np.nan
    for i in range(n):
        if hasCross[i]:
            lastCross = i; prevBar = None; prevRsi = np.nan; prevClose = np.nan
        if np.isfinite(pl[i]):
            pivotBar = i - 5
            r1LBR = r1[pivotBar]; r2LBR = r2[pivotBar]; closeLBR = c[pivotBar]
            noCross = (lastCross is None) or (lastCross < pivotBar)
            if noCross and np.isfinite(r1LBR) and np.isfinite(r2LBR) and r1LBR < r2LBR:
                if prevBar is None:
                    prevBar = pivotBar; prevRsi = r1LBR; prevClose = closeLBR
                else:
                    between = pivotBar - prevBar
                    if 5 <= between <= 60 and closeLBR < prevClose and r1LBR > prevRsi:
                        out[i] = True
                        prevBar = pivotBar; prevRsi = r1LBR; prevClose = closeLBR
                    elif r1LBR <= prevRsi or between > 60:
                        prevBar = pivotBar; prevRsi = r1LBR; prevClose = closeLBR
    return out

# 468 5xE4hmVu - SGT Divergence Scanner
# Regular bullish divergence at consecutive confirmed pivot lows (5/5) of price: the price low
# is lower than the previous one while either the RSI(14) or the MACD line at the pivot is
# higher. No distance limit between the pivots in the source.
@rule('5xE4hmVu')
def divergence_scanner_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    r = rsi(c, 14); macd = ema(c, 12) - ema(c, 26)
    pl = pivotlows(l, 5, 5)
    prevPrice = np.nan; prevRsi = np.nan; prevMacd = np.nan
    for i in range(n):
        if not np.isfinite(pl[i]): continue
        k = i - 5
        curRsi = r[k]; curMacd = macd[k]
        if np.isfinite(prevPrice):
            regBull = (pl[i] < prevPrice) and (
                (np.isfinite(curRsi) and np.isfinite(prevRsi) and curRsi > prevRsi) or
                (np.isfinite(curMacd) and np.isfinite(prevMacd) and curMacd > prevMacd))
            if regBull: out[i] = True
        prevPrice = pl[i]; prevRsi = curRsi; prevMacd = curMacd
    return out

# 330 KNUMbSn5 - SGT Supply Demand Zones
# A demand zone is set by a decisive up candle (body at least 55% of its range) that closes
# above the prior bar's high, on an impulse body of at least 0.75 ATR(14) over a prior bar
# whose range is under 1.10 ATR. The zone runs from the prior bar's low to the top of the
# prior bar's body (minimum height 0.18 ATR), eight zones are kept, and a zone breaks on a
# close below it. The bullish marker is the first close inside a live demand zone.
@rule('KNUMbSn5')
def demand_zone_entry(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    a = atr(h, l, c, 14)
    zones = []
    prev_in = False
    for i in range(1, n):
        if not np.isfinite(a[i]): continue
        baseRange = h[i-1]-l[i-1]; body = abs(c[i]-o[i])
        rng = h[i]-l[i]
        decisive = rng > 0 and body >= 0.55*rng
        isDemand = c[i] > o[i] and c[i] > h[i-1]
        if baseRange <= 1.10*a[i] and body >= 0.75*a[i] and decisive and isDemand:
            top = max(o[i-1], c[i-1]); bottom = l[i-1]; minH = 0.18*a[i]
            if top-bottom < minH: top = bottom+minH
            dup = any((bottom < z[1] and top > z[0]) for z in zones)
            if not dup:
                zones.append((bottom, top))
                if len(zones) > 8: zones.pop(0)
        zones = [z for z in zones if not (c[i] < z[0])]
        inDem = False
        if zones:
            bot, top = zones[-1]
            inDem = (c[i] <= top) and (c[i] >= bot)
        if inDem and not prev_in: out[i] = True
        prev_in = inDem
    return out

# 309 GgZ63j90 - Cold Ribbon Auto - EMA and Hull Trend Regimes
# Steady regime mode, auto profile, daily bars: fast EMA(12) and slow EMA(25) each blended with
# their Hull(5) (75% EMA / 25% Hull) form a ribbon; the regime needs two consecutive closes
# with the ribbon midpoint moving the right way and the EMA spread at or above 0.20 ATR, and
# it drops when the spread falls under 0.12 ATR. The BUY is the first bar of a bullish regime.
@rule('GgZ63j90')
def cold_ribbon_bull_regime(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    fe = ema(c, 12); se = ema(c, 25)
    fEdge = hma(fe, 5)*0.25 + fe*0.75
    sEdge = hma(se, 5)*0.25 + se*0.75
    mid = (fEdge + sEdge)/2.0
    a = atr(h, l, c, 14)
    spread = np.abs(fe - se)
    spreadAtr = np.where(a > 0, spread/np.where(a > 0, a, np.nan), np.nan)
    regime = 0; streak = 0; prevCand = 0
    for i in range(1, n):
        if not (np.isfinite(mid[i]) and np.isfinite(spreadAtr[i])): continue
        direction = 1 if fe[i] > se[i] else (-1 if fe[i] < se[i] else 0)
        aligned = (mid[i] > mid[i-1]) if direction == 1 else (direction == -1 and mid[i] < mid[i-1])
        cand = direction if (aligned and spreadAtr[i] >= 0.20) else 0
        streak = 0 if cand == 0 else (streak+1 if cand == prevCand else 1)
        prevRegime = regime
        if streak >= 2: regime = cand
        elif direction != regime or spreadAtr[i] < 0.12: regime = 0
        if regime == 1 and prevRegime != 1: out[i] = True
        prevCand = cand
    return out

# 421 oJVRA0eV - Nadaraya-Watson Viprasol Trend
# One-sided Gaussian kernel regression of close with a 50-bar window and a bandwidth of 16
# (8 x 2.0, the default preset). The trend turns when the path reverses by at least 0.1 ATR
# from its own extreme since the last turn; the BUY is the flip from down to up.
@rule('oJVRA0eV')
def nadaraya_watson_flip_up(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    win = 50; bw = 16.0
    w = np.exp(-((np.arange(win+1)/bw)**2)/2.0); ws = w.sum()
    vp = _nan(n)
    for i in range(win, n):
        seg = c[i-win:i+1][::-1]
        vp[i] = float(np.dot(seg, w))/ws
    a = atr(h, l, c, 14)
    trend = 0; ext = np.nan
    for i in range(win+1, n):
        if not (np.isfinite(vp[i]) and np.isfinite(vp[i-1])): continue
        if trend == 0:
            trend = 1 if vp[i] > vp[i-1] else (-1 if vp[i] < vp[i-1] else 0)
            ext = vp[i]
        else:
            ext = max(ext, vp[i]) if trend == 1 else min(ext, vp[i])
            turnDist = 0.1*a[i] if np.isfinite(a[i]) else 0.0
            turned = ((vp[i]-vp[i-1])*trend < 0) and (abs(vp[i]-ext) >= turnDist)
            if turned:
                if trend == -1: out[i] = True
                trend = -trend; ext = vp[i]
    return out

# 374 wQXjTCWr - Hurst-Adaptive SuperTrend [QuantAlgo]
# Supertrend whose multiplier adapts to the Hurst exponent of log returns over 64 bars:
# multiplier = 2.8 - (hurst - 0.5)/0.1 x 1.0, clamped to 1.0..6.5, on an RMA ATR(14) of true
# range, with the close as the reversal trigger. The BUY is the first bar of the bullish state.
@rule('wQXjTCWr')
def hurst_adaptive_supertrend_bull(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    L = 64
    ret = np.zeros(n)
    ret[1:] = np.where((c[1:] > 0) & (c[:-1] > 0), np.log(c[1:]/np.where(c[:-1] > 0, c[:-1], np.nan)), 0.0)
    ret = np.nan_to_num(ret, nan=0.0)
    meanR = sma(ret, L); devR = stdev(ret, L)
    # expected range constant for an even length
    gammaRatio = np.sqrt(np.pi); m = 2
    while m < L:
        gammaRatio *= (m-1.0)/m; m += 2
    rootSum = sum(np.sqrt((L-i)/i) for i in range(1, L))
    expectedRs = gammaRatio/np.sqrt(np.pi)*rootSum
    hurst = np.nan
    a = rma(true_range(h, l, c), 14)
    upperBand = np.nan; lowerBand = np.nan; state = 0
    for i in range(1, n):
        hr = np.nan
        if i >= L and np.isfinite(devR[i]) and devR[i] > 0:
            run = 0.0; hi = 0.0; lo = 0.0
            for k in range(L):
                run += ret[i-k] - meanR[i]
                hi = max(hi, run); lo = min(lo, run)
            rr = (hi-lo)/devR[i]
            if rr > 0:
                hr = 0.5 + np.log(rr/expectedRs)/np.log(L)
                hr = min(1.0, max(0.0, hr))
        if np.isfinite(hr):
            hurst = hr if not np.isfinite(hurst) else hurst + 2.0/6.0*(hr-hurst)
        mult = 2.8 if not np.isfinite(hurst) else 2.8 - (hurst-0.5)/0.1*1.0
        mult = max(1.0, min(6.5, mult))
        if not np.isfinite(a[i]): continue
        src = (h[i]+l[i])/2.0
        upRaw = src + mult*a[i]; loRaw = src - mult*a[i]
        if not np.isfinite(upperBand) or upRaw < upperBand or c[i-1] > upperBand: upperBand = upRaw
        if not np.isfinite(lowerBand) or loRaw > lowerBand or c[i-1] < lowerBand: lowerBand = loRaw
        prev = state
        if state != 1 and c[i] > upperBand: state = 1
        elif state != -1 and c[i] < lowerBand: state = -1
        if state == 1 and prev != 1: out[i] = True
    return out

# 386 eIcZQLSV - Quiet Base - Burst - Quiet Again (aha)
# A burst episode is a run of days whose volume is at least 1.8x the 20-day average. Three
# sessions after the last burst day the episode qualifies if it had two burst days or one
# day at 2.8x, the average relative volume of the ten days before it was at most 1.25, its low
# sat within 15% of the trailing 50-day low, and its last close stayed within 12% of that low.
# The signal fires on the bar the episode is finalised.
@rule('eIcZQLSV')
def quiet_base_burst(o, h, l, c, v):
    n = len(c); out = np.zeros(n, dtype=bool)
    volSma = sma(v, 20)
    relVol = np.where(volSma > 0, v/np.where(volSma > 0, volSma, np.nan), 0.0)
    preBaseAvg = np.roll(sma(relVol, 10), 1)
    trailLow = lowest(l, 50)
    inEp = False; epCount = 0; epBig = False; epLow = np.nan; epEnd = np.nan
    epBase = np.nan; epRef = np.nan; epPost = True; lastBurst = None
    for i in range(50, n):
        if not np.isfinite(relVol[i]): continue
        burst = relVol[i] >= 1.8
        big = relVol[i] >= 2.8
        if burst:
            if not inEp:
                inEp = True; epCount = 0; epBig = False; epLow = l[i]
                epBase = preBaseAvg[i]; epRef = trailLow[i]
            epCount += 1; epBig = epBig or big
            epLow = min(epLow, l[i]); epEnd = c[i]; lastBurst = i; epPost = True
        elif inEp:
            epPost = epPost and (c[i] > epLow)
            if lastBurst is not None and (i - lastBurst) >= 3:
                countOk = (epCount >= 2) or epBig
                baseOk = np.isfinite(epBase) and epBase <= 1.25
                locOk = np.isfinite(epRef) and epLow <= epRef*(1.0+0.15)
                endOk = epEnd <= epLow*(1.0+0.12)
                if countOk and baseOk and locOk and endOk: out[i] = True
                inEp = False; epCount = 0; epBig = False; epLow = np.nan; epEnd = np.nan
    return out

# 463 DJRPZgQi - POE-Candle
# The script's bullish candle patterns, each gated by the same filters: candle range at or
# above the 14-bar average range (the volume filter is off by default) and the low at or below
# the lower Bollinger band (20, 3 sigma). Outside bar: bull body, low under the prior low,
# close above the prior high. Engulfing: bull body after a bear body, covering it. Pin bar:
# lower wick at least 66% of the range with the body in the top quarter.
@rule('DJRPZgQi')
def poe_bull_candle(o, h, l, c, v):
    rng = h - l
    lowerW = np.minimum(c, o) - l
    basis = sma(c, 20); dev = 3.0*stdev(c, 20); bbLower = basis - dev
    avgSize = sma(rng, 14)
    large = rng >= avgSize*1.0
    bbOk = l <= bbLower
    bull = c > o; prevBear = np.roll(c, 1) < np.roll(o, 1)
    outBull = bull & (l < np.roll(l, 1)) & (c > np.roll(h, 1))
    engBull = bull & prevBear & (c >= np.roll(o, 1)) & (o <= np.roll(c, 1))
    pinBull = (lowerW >= rng*0.66) & (np.maximum(c, o) >= h - rng*0.25)
    sig = (outBull | engBull | pinBull) & large & bbOk
    sig[0] = False
    return sig
