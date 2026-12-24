#!/usr/bin/env python3
"""batch-2026-12-24-b.py - batch 2 rules, each ported from the author's open Pine source.

Sources: scripts/pine/<catalogue id>.pine (fetched 2026-12-24). Long side only.
Where a rule cannot be reproduced on daily bars at all, the function is absent and the reason
is written here, so the row is reported as not measurable instead of invented.
"""
import numpy as np

EVENTS = {}


def rule(cid):
    def deco(fn):
        EVENTS[cid] = fn
        fn.catalogue_id = cid
        return fn
    return deco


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


# ---------------------------------------------------------------- sZ6D5V0E MA Ribbon
# Pine defaults: EMA, six lines, fastest 10, step 5 -> 10/15/20/25/30/35. upEvent is the first
# confirmed close on which every line sits in order, fastest on top (stackUp and not stackUp[1]).
@rule('sZ6D5V0E')
def ma_ribbon_aligned(o, h, l, c, v, start=10, step=5, count=6):
    lens = [start + step * k for k in range(count)]
    m = [ema(c, L) for L in lens]
    stack = np.ones(len(c), dtype=bool)
    for k in range(count - 1):
        with np.errstate(invalid='ignore'):
            stack &= (m[k] > m[k + 1])
    stack &= np.isfinite(m[-1])
    out = np.zeros(len(c), dtype=bool)
    out[1:] = stack[1:] & ~stack[:-1]
    return out


# ---------------------------------------------------------------- LuUmzY6N Raw Range Expansion Highlighter
# barRange = high - low; avgRange = sma(barRange[1], 20), i.e. the twenty bars BEFORE this one;
# a bar is flagged when its own range exceeds 2.0 x that average (the script's defaults).
@rule('LuUmzY6N')
def range_expansion(o, h, l, c, v, n=20, mult=2.0):
    rng = h - l
    prior = np.concatenate([[np.nan], rng[:-1]])
    avg = sma(prior, n)
    with np.errstate(invalid='ignore'):
        return np.isfinite(avg) & (rng > mult * avg)


# ---------------------------------------------------------------- xh8dEFW8 Trend Strength Mesh
# Twelve trend-strength lines, each the correlation of close against bar index over a length
# 8, 12, ... 52. The consensus is their average; the script's bullish alert is the confirmed
# close on which the consensus crosses above zero.
@rule('xh8dEFW8')
def trend_strength_mesh(o, h, l, c, v, first=8, step=4, lines=12):
    n = len(c)
    t = np.arange(n, dtype=float)
    total = np.zeros(n)
    defined = np.ones(n, dtype=bool)
    for k in range(lines):
        L = first + step * k
        x = c; y = t
        cx = np.concatenate([[0.0], np.cumsum(x)])
        cy = np.concatenate([[0.0], np.cumsum(y)])
        cxx = np.concatenate([[0.0], np.cumsum(x * x)])
        cyy = np.concatenate([[0.0], np.cumsum(y * y)])
        cxy = np.concatenate([[0.0], np.cumsum(x * y)])
        r = np.full(n, np.nan)
        i = np.arange(L - 1, n)
        sx = cx[i + 1] - cx[i + 1 - L]; sy = cy[i + 1] - cy[i + 1 - L]
        sxx = cxx[i + 1] - cxx[i + 1 - L]; syy = cyy[i + 1] - cyy[i + 1 - L]
        sxy = cxy[i + 1] - cxy[i + 1 - L]
        num = L * sxy - sx * sy
        den = np.sqrt((L * sxx - sx * sx) * (L * syy - sy * sy))
        with np.errstate(invalid='ignore', divide='ignore'):
            r[i] = np.where(den > 0, num / den, np.nan)
        total += np.nan_to_num(r, nan=0.0)
        defined &= np.isfinite(r)
    with np.errstate(invalid='ignore'):
        cons = np.where(defined, total / lines, np.nan)
    out = np.zeros(n, dtype=bool)
    out[1:] = np.isfinite(cons[1:]) & np.isfinite(cons[:-1]) & (cons[1:] >= 0) & (cons[:-1] < 0)
    return out


# ---------------------------------------------------------------- Nbuylk7G Expected Range Map
# On a daily chart with the default "Auto" period the period IS the day, so the map is rebuilt
# every bar: avgRange = sma(high-low, 14) of the fourteen bars BEFORE this one, the period's
# running high and low are this bar's own, and the expected high is low + avgRange x mult, where
# mult is 1.0 normally, 1.5 once the period has already travelled its full average range, and
# absent once it has travelled 1.5x. The event is the bar whose high reaches the band while the
# previous bar's high was below it (the script's own alert condition).
@rule('Nbuylk7G')
def expected_range_map(o, h, l, c, v, avg_len=14, ext=1.5):
    rng = h - l
    prior = np.concatenate([[np.nan], rng[:-1]])
    avg = sma(prior, avg_len)
    n = len(c)
    up = np.full(n, np.nan)
    for i in range(n):
        if not np.isfinite(avg[i]) or avg[i] <= 0:
            continue
        used = (h[i] - l[i]) / avg[i] * 100.0
        if used >= ext * 100.0:
            continue                      # beyond the extended range: no band this period
        mult = ext if used >= 100.0 else 1.0
        up[i] = l[i] + avg[i] * mult
    out = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if np.isfinite(up[i]) and np.isfinite(up[i - 1]) and h[i] >= up[i] and h[i - 1] < up[i - 1]:
            out[i] = True
    return out


# ---------------------------------------------------------------- jZDQicaJ MOMENTUM BREAKOUT PRO
# Pine: bullSignal = bullTrend and bullMomentum and bullBreakout and adx >= 20 and volumeOK,
# where bullTrend = EMA20 > EMA50 and close > EMA20, bullMomentum = RSI14 > 55 and +DI > -DI,
# bullBreakout = close > highest(high, 20)[1], volumeOK = volume > sma(volume, 20).
def rma(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    out[n - 1] = np.nanmean(x[:n])
    for i in range(n, len(x)):
        out[i] = (out[i - 1] * (n - 1) + x[i]) / n
    return out


def rsi_series(c, n=14):
    d = np.diff(c, prepend=c[0])
    up = rma(np.where(d > 0, d, 0.0), n)
    dn = rma(np.where(d < 0, -d, 0.0), n)
    with np.errstate(all='ignore'):
        out = 100.0 - 100.0 / (1.0 + up / dn)
    out[dn == 0] = 100.0
    return out


def pivot_high(h, left, right):
    """ta.pivothigh(h, left, right): the value at bar i is the high of bar i-right when that bar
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


def atr(h, l, c, n=14):
    m = len(c)
    tr = np.zeros(m)
    tr[0] = h[0] - l[0]
    for i in range(1, m):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
    return rma(tr, n)


def dmi(h, l, c, di_len=14, smooth=14):
    n = len(c)
    tr = np.zeros(n); pdm = np.zeros(n); ndm = np.zeros(n)
    for i in range(1, n):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        up = h[i] - h[i - 1]; dn = l[i - 1] - l[i]
        pdm[i] = up if (up > dn and up > 0) else 0.0
        ndm[i] = dn if (dn > up and dn > 0) else 0.0
    atr_ = rma(tr, di_len)
    p = rma(pdm, di_len); q = rma(ndm, di_len)
    with np.errstate(all='ignore'):
        pdi = 100.0 * p / atr_
        ndi = 100.0 * q / atr_
        dx = 100.0 * np.abs(pdi - ndi) / (pdi + ndi)
    adx = rma(np.nan_to_num(dx, nan=0.0), smooth)
    adx[~np.isfinite(dx)] = np.nan
    return pdi, ndi, adx


@rule('jZDQicaJ')
def momentum_breakout_pro(o, h, l, c, v, fast=20, slow=50, rsi_len=14, brk=20, adx_min=20.0, vol_len=20):
    ef = ema(c, fast); es = ema(c, slow)
    r = rsi_series(c, rsi_len)
    pdi, ndi, adx = dmi(h, l, c, 14, 14)
    vol_avg = sma(v, vol_len)
    ph = np.full(len(c), np.nan)
    for i in range(brk, len(c)):
        ph[i] = h[i - brk:i].max()
    with np.errstate(invalid='ignore'):
        return (np.isfinite(es) & (ef > es) & (c > ef) & (r > 55) & (pdi > ndi)
                & (c > ph) & (adx >= adx_min) & np.isfinite(vol_avg) & (v > vol_avg))


# ---------------------------------------------------------------- 6CMpDeM5 RVOL Breakout Candles
# Pine, daily bars: rvol = volume / sma(volume, 20)[1]; isBull = close >= open;
# bullBO = close > highest(high, 20)[1] and isBull and rvol >= 1.3. startUp is that breakout,
# except while a bull displacement leg is still on its breakout bar.
@rule('6CMpDeM5')
def rvol_breakout_candles(o, h, l, c, v, rv_len=20, bk_len=20, th_elev=1.3, max_bars=30,
                          min_pb=2, pb_max=0.8, tol_atr=0.25):
    n = len(c)
    vol_sma = sma(v, rv_len)
    prior = np.concatenate([[np.nan], vol_sma[:-1]])
    hh = np.full(n, np.nan)
    for i in range(bk_len, n):
        hh[i] = h[i - bk_len:i].max()
    out = np.zeros(n, dtype=bool)
    direction = 0; disp = np.nan; bars_in = 0; pb_bars = 0; pb_clean = True
    for i in range(n):
        if not np.isfinite(prior[i]) or prior[i] <= 0 or not np.isfinite(hh[i]):
            continue
        rvol = v[i] / prior[i]
        is_bull = c[i] >= o[i]
        bull_bo = (c[i] > hh[i]) and is_bull and rvol >= th_elev
        if direction == 1:
            bars_in += 1
            if pb_bars == 0 and is_bull and rvol >= th_elev:
                disp = max(disp, v[i])
            else:
                pb_bars += 1
                if v[i] >= disp * pb_max:
                    pb_clean = False
            if bars_in > max_bars:
                direction = 0
        if bull_bo and not (direction == 1 and pb_bars == 0):
            direction = 1; disp = v[i]; bars_in = 0; pb_bars = 0; pb_clean = True
            out[i] = True
    return out

# ---------------------------------------------------------------- N6uZaEsY Regression Channel, measured
# TradingView's own linear regression channel: a least-squares line through the last 100 closes,
# edges two standard deviations of the residuals away. The script's bullish side is the touch of the
# LOWER edge (price stretched under the channel, target the middle, stop below), so that is the
# event measured; the upper-edge touch is the same trade mirrored and is not used here.
@rule('N6uZaEsY')
def regression_channel_touch(o, h, l, c, v, length=100, dev=2.0):
    n = len(c)
    x = np.arange(length, dtype=float)
    sx = x.sum(); sxx = (x * x).sum()
    den = length * sxx - sx * sx
    cy = np.concatenate([[0.0], np.cumsum(c)])
    cyy = np.concatenate([[0.0], np.cumsum(c * c)])
    mid = np.full(n, np.nan); sd = np.full(n, np.nan)
    for i in range(length - 1, n):
        seg = c[i - length + 1:i + 1]
        sy = cy[i + 1] - cy[i + 1 - length]
        syy = cyy[i + 1] - cyy[i + 1 - length]
        sxy = float((x * seg).sum())
        b = (length * sxy - sx * sy) / den
        a = (sy - b * sx) / length
        sse = syy - 2 * a * sy - 2 * b * sxy + a * a * length + 2 * a * b * sx + b * b * sxx
        mid[i] = a + b * (length - 1)
        sd[i] = np.sqrt(max(sse, 0.0) / length)
    dn = mid - dev * sd
    out = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if np.isfinite(dn[i]) and np.isfinite(dn[i - 1]) and l[i] <= dn[i] and l[i - 1] > dn[i - 1]:
            out[i] = True
    return out


# ---------------------------------------------------------------- MzQ33Ghn Nadaraya-Watson Envelope, measured
# The curve is a Gaussian-weighted average of the closes: bandwidth 8, the window reaching six
# bandwidths each way (K = 48, so 97 bars). The band stands 3x the average distance between the
# closes and the curve over the last 500 candles. The script marks the close that leaves the band:
# -1 above it, which is the long side. The event here is that upward crossing.
@rule('MzQ33Ghn')
def nadaraya_watson_break(o, h, l, c, v, bw=8.0, mult=3.0, N=500):
    n = len(c)
    K = int(np.ceil(6 * bw))
    d = np.abs(np.arange(2 * K + 1) - K).astype(float)
    w = np.exp(-0.5 * d * d / (bw * bw))
    w = w / w.sum()
    y = np.full(n, np.nan)
    if n >= 2 * K + 1:
        conv = np.convolve(c, w[::-1], mode='valid')
        y[K:K + conv.size] = conv
    er = np.abs(c - y)
    band = np.full(n, np.nan)
    if n > N:
        cs = np.concatenate([[0.0], np.cumsum(np.nan_to_num(er, nan=0.0))])
        cnt = np.concatenate([[0], np.cumsum(np.isfinite(er).astype(int))])
        for i in range(N, n):
            s = cs[i + 1] - cs[i + 1 - N]
            k = cnt[i + 1] - cnt[i + 1 - N]
            if k >= N * 0.9:
                band[i] = mult * s / N
    out = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if np.isfinite(band[i]) and np.isfinite(band[i - 1]) and np.isfinite(y[i]) and np.isfinite(y[i - 1]):
            if c[i] > y[i] + band[i] and c[i - 1] < y[i - 1] + band[i - 1]:
                out[i] = True
    return out

# ---------------------------------------------------------------- iyNAS66o Stair Reversal Ladder
# Pine, default settings (Long only, Entry = "New ladder"): a ladder starts on a close beyond the
# high of the previous 20 bars; its rung height is 0.75 ATR of that bar and never changes; the pace
# is the average bars taken by the first two rungs; a ladder is tiring once the current rung has
# taken twice that pace (at least three bars); a TURN is a close back through the base of the last
# completed rung while tiring. The event measured is `started`, the ladder start, which is the
# script's own entry. Note: the script sets its mayStart flag false on the first TURN and never
# sets it back, so in the source itself no ladder can start after the first turn; the port keeps
# that behaviour rather than fixing it.
@rule('iyNAS66o')
def stair_reversal_ladder(o, h, l, c, v, look=20, atr_len=14, rung_atr=0.75, pace_rungs=2,
                          tire_mult=2.0, tire_min=3, fresh_mult=1.25, idle_bars=40, max_rungs=30,
                          mintick=0.01):
    n = len(c)
    a = atr(h, l, c, atr_len)
    edge_top = np.full(n, np.nan); edge_bot = np.full(n, np.nan)
    for i in range(look, n):
        edge_top[i] = h[i - look:i].max()
        edge_bot[i] = l[i - look:i].min()
    out = np.zeros(n, dtype=bool)
    ld_dir = 0; ld_from = np.nan; ld_step = np.nan; ld_rungs = 0; ld_since = 0
    ld_sum = 0.0; ld_seen = 0; ld_pace = np.nan; ld_tired = False; ld_far = np.nan
    may_start = True
    for i in range(n):
        if not (np.isfinite(edge_top[i]) and np.isfinite(edge_bot[i]) and np.isfinite(a[i])):
            continue
        breakout = 1 if c[i] > edge_top[i] else (-1 if c[i] < edge_bot[i] else 0)
        rung_age = i - ld_since
        if ld_dir != 0:
            ld_far = max(ld_far, h[i]) if ld_dir > 0 else min(ld_far, l[i])
            turn_line = ld_from + ld_dir * max(ld_rungs - 1, 0) * ld_step
            if (not ld_tired) and np.isfinite(ld_pace) and rung_age >= max(tire_mult * ld_pace, tire_min):
                ld_tired = True
            reached = min(int(np.floor(ld_dir * (c[i] - ld_from) / ld_step)), max_rungs)
            if ld_dir * (c[i] - turn_line) < 0:
                if ld_tired:
                    may_start = False
                ld_dir = 0
            elif reached > ld_rungs:
                gained = reached - ld_rungs
                each = rung_age / float(gained)
                if ld_seen < pace_rungs:
                    part = min(gained, pace_rungs - ld_seen)
                    ld_sum += each * part
                    ld_seen += part
                    if ld_seen == pace_rungs:
                        ld_pace = max(ld_sum / pace_rungs, 1.0)
                ld_rungs = reached
                ld_since = i
                if ld_tired and np.isfinite(ld_pace) and each <= fresh_mult * ld_pace:
                    ld_tired = False
                if ld_rungs >= max_rungs:
                    ld_dir = 0
                    may_start = False
            elif rung_age >= idle_bars:
                ld_dir = 0
            if ld_dir != 0 and breakout == -ld_dir:
                ld_dir = 0
        if ld_dir == 0 and may_start and breakout != 0:
            ld_dir = breakout
            ld_from = edge_top[i] if breakout > 0 else edge_bot[i]
            ld_step = max(rung_atr * a[i], mintick)
            ld_far = h[i] if breakout > 0 else l[i]
            ld_tired = False
            ld_rungs = 0
            ld_since = i
            ld_sum = 0.0; ld_seen = 0; ld_pace = np.nan
            if breakout == 1:
                out[i] = True
    return out

# ---------------------------------------------------------------- sC964a3T Market Regime Transition Map
# Pine: three readings, each ranked 0-100 against its own last 200 bars (percentile rank): volatility
# (ATR/close), path efficiency (|net move over 14| / the distance walked) and the size of the EMA12-EMA34
# gap in ATR. The six regimes follow the script's own order (Compression, Volatile Balance, no direction,
# then Bull/Bear Expansion or Decay). The signal is the first bar of a Bull Expansion: regime 3 now and
# not 3 on the bar before.
@rule('sC964a3T')
def regime_transition(o, h, l, c, v, fast=12, slow=34, eff_len=14, atr_len=14, hist=200,
                      x_eff=62.0, x_gap=60.0, x_vol=45.0, c_vol=28.0, c_eff=45.0, b_vol=72.0,
                      b_eff=42.0, flat_gap=0.10):
    n = len(c)
    a = atr(h, l, c, atr_len)
    ef = ema(c, fast); es = ema(c, slow)
    with np.errstate(invalid='ignore'):
        gap = (ef - es) / a
        vol = a / c
    d = np.diff(c, prepend=c[0])
    walked = np.full(n, np.nan)
    for i in range(eff_len, n):
        walked[i] = np.abs(d[i - eff_len + 1:i + 1]).sum()
    netmove = np.full(n, np.nan)
    netmove[eff_len:] = np.abs(c[eff_len:] - c[:-eff_len])
    with np.errstate(invalid='ignore'):
        eff = np.where(walked > 0, netmove / walked, 0.0)

    def prank(x):
        out = np.full(n, np.nan)
        if n < hist:
            return out
        w = np.lib.stride_tricks.sliding_window_view(x, hist)
        cur = x[hist - 1:]
        less = (w < cur[:, None]).sum(axis=1)
        out[hist - 1:] = less / (hist - 1) * 100.0
        return out

    rk_vol = prank(vol); rk_eff = prank(eff); rk_gap = prank(np.abs(gap))
    reg = np.full(n, np.nan)
    for i in range(n):
        if not (np.isfinite(rk_vol[i]) and np.isfinite(rk_eff[i]) and np.isfinite(rk_gap[i])):
            continue
        strong = (rk_eff[i] >= x_eff) and (rk_gap[i] >= x_gap) and (rk_vol[i] >= x_vol)
        trendy = 3 if strong else 2
        if rk_vol[i] <= c_vol and rk_eff[i] <= c_eff:
            reg[i] = 0
        elif rk_vol[i] >= b_vol and rk_eff[i] <= b_eff:
            reg[i] = 1
        elif abs(gap[i]) <= flat_gap:
            reg[i] = 0 if rk_vol[i] < 50 else 1
        else:
            reg[i] = trendy if gap[i] > 0 else -trendy
    out = np.zeros(n, dtype=bool)
    for i in range(1, n):
        if np.isfinite(reg[i]) and np.isfinite(reg[i - 1]) and reg[i] == 3 and reg[i - 1] != 3:
            out[i] = True
    return out

# ---------------------------------------------------------------- X7Dohim0 Support and Resistance Scorecard
# Pine, all defaults: ATR(50), swing pivots (10,10), a zone is the pivot price +- 0.35 ATR, merged
# into an existing zone when the new pivot lands inside it, at most 8 live zones, retired after two
# breaks or 1500 bars. A zone arms once price closes 0.75 ATR away from it; the first touch after
# that opens a test; a close 0.10 ATR beyond the zone is a break (the zone flips), and a close back
# 0.75 ATR away is a hold. The long event measured is evBreakUp: a close above a resistance zone.
@rule('X7Dohim0')
def sr_scorecard_break(o, h, l, c, v, piv_len=10, width_mult=0.35, max_zones=8, max_breaks=2,
                       max_age=1500, react_mult=0.75, break_mult=0.10, atr_len=50):
    n = len(c)
    a = atr(h, l, c, atr_len)
    ph = pivot_high(h, piv_len, piv_len)
    pl = pivot_low(l, piv_len, piv_len)
    zones = []
    out = np.zeros(n, dtype=bool)

    def merge(price, half):
        for z in zones:
            if price <= z['top'] + half and price >= z['bot'] - half:
                mid = ((z['top'] + z['bot']) / 2 * (z['merges'] + 1) + price) / (z['merges'] + 2)
                z['top'] = mid + half
                z['bot'] = mid - half
                z['merges'] += 1
                return True
        return False

    for i in range(n):
        if not np.isfinite(a[i]):
            continue
        half = a[i] * width_mult
        react = a[i] * react_mult
        brk = a[i] * break_mult
        if np.isfinite(ph[i]):
            if not merge(ph[i], half):
                zones.append(dict(top=ph[i] + half, bot=ph[i] - half, born=i, isRes=True,
                                  holds=0, breaks=0, merges=0, armed=False, state=0,
                                  ext=np.nan, sinceFlip=-1, flipped=False))
        if np.isfinite(pl[i]):
            if not merge(pl[i], half):
                zones.append(dict(top=pl[i] + half, bot=pl[i] - half, born=i, isRes=False,
                                  holds=0, breaks=0, merges=0, armed=False, state=0,
                                  ext=np.nan, sinceFlip=-1, flipped=False))
        gone = []
        for idx in range(len(zones) - 1, -1, -1):
            z = zones[idx]
            drop = False
            if not z['armed']:
                z['armed'] = (c[i] <= z['bot'] - react) if z['isRes'] else (c[i] >= z['top'] + react)
            else:
                overlap = (h[i] >= z['bot'] and l[i] <= z['top'])
                through = (l[i] > z['top']) if z['isRes'] else (h[i] < z['bot'])
                if z['state'] == 0 and (overlap or through):
                    z['state'] = 1
                    z['ext'] = h[i] if z['isRes'] else l[i]
                if z['state'] == 1:
                    if (z['isRes'] and h[i] > z['ext']) or ((not z['isRes']) and l[i] < z['ext']):
                        z['ext'] = h[i] if z['isRes'] else l[i]
                    broke = (c[i] > z['top'] + brk) if z['isRes'] else (c[i] < z['bot'] - brk)
                    held = (not broke) and ((c[i] <= z['bot'] - react) if z['isRes'] else (c[i] >= z['top'] + react))
                    if broke:
                        if z['isRes']:
                            out[i] = True
                        z['breaks'] += 1
                        z['isRes'] = not z['isRes']
                        z['flipped'] = True
                        z['sinceFlip'] = 0
                        z['armed'] = False
                        z['state'] = 0
                        if z['breaks'] >= max_breaks:
                            drop = True
                    elif held:
                        z['holds'] += 1
                        z['state'] = 0
                        if z['sinceFlip'] >= 0:
                            z['sinceFlip'] += 1
            if i - z['born'] > max_age:
                drop = True
            if drop:
                gone.append(idx)
        for idx in gone:
            zones.pop(idx)
        while len(zones) > max_zones:
            far = 0; dmax = -1.0
            for k, z in enumerate(zones):
                dd = abs((z['top'] + z['bot']) / 2 - c[i])
                if dd > dmax:
                    dmax = dd; far = k
            zones.pop(far)
    return out

# Not measurable on daily bars, with the reason:
#   YwTU0PTB ATR-14 Dollar Range - the script plots ATR in money terms and a table; it has no
#   entry condition and no alert at all, so any "signal" would be invented here.
