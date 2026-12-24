#!/usr/bin/env python3
"""screener-fields.py - point-in-time series for the TradingView screener criteria
that can be reconstructed from the corrected EGX daily panel (OHLCV only).

Every function takes one ticker's dense arrays (oldest first) and returns a float
array of the same length: the value of the vendor field at the close of that session,
computed only from data available up to that close. NaN where undefined (warmup).

Field semantics follow TradingView's documented definitions/parameters where the
catalogue carries them (length=14 on the technical fields, RSI/ATR/ADX Wilder, etc.).
Where a vendor definition is not published (VWAP on a daily bar, the composite
ratings, the candlestick pattern set) the adaptation is stated in NOTES and repeated
in every result row's note, per MEASURE.md section 7.
"""
import numpy as np

# ---------------------------------------------------------------- helpers

def sma(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    cs = np.cumsum(np.insert(x, 0, 0.0))
    out[n - 1:] = (cs[n:] - cs[:-n]) / n
    return out


def ema(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    a = 2.0 / (n + 1.0)
    prev = x[:n].mean()
    out[n - 1] = prev
    for i in range(n, len(x)):
        prev = a * x[i] + (1 - a) * prev
        out[i] = prev
    return out


def rma(x, n):
    """Wilder smoothing (TradingView's ta.rma)."""
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    prev = np.nanmean(x[:n])
    out[n - 1] = prev
    for i in range(n, len(x)):
        prev = (prev * (n - 1) + x[i]) / n
        out[i] = prev
    return out


def rolling_max(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        out[i] = x[i - n + 1:i + 1].max()
    return out


def rolling_min(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        out[i] = x[i - n + 1:i + 1].min()
    return out


def rolling_sum(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    cs = np.cumsum(np.insert(x, 0, 0.0))
    out[n - 1:] = cs[n:] - cs[:-n]
    return out


def true_range(h, l, c):
    pc = np.roll(c, 1)
    pc[0] = c[0]
    return np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))


def pct(a, b):
    """percent distance of a from b, NaN-safe"""
    with np.errstate(all='ignore'):
        return (a / b - 1.0) * 100.0


def _ratio(a, b):
    with np.errstate(all='ignore'):
        return a / b


# ---------------------------------------------------------------- technical fields

def f_average_daily_range(o, h, l, c, v):
    return sma(h - l, 14)


def f_average_day_range_percent(o, h, l, c, v):
    return _ratio(sma(h - l, 14), sma(c, 14)) * 100.0


def f_average_true_range(o, h, l, c, v):
    return rma(true_range(h, l, c), 14)


def f_average_true_range_percent(o, h, l, c, v):
    return _ratio(rma(true_range(h, l, c), 14), c) * 100.0


def _dmi_parts(h, l, c, n=14):
    up = np.zeros(len(c)); dn = np.zeros(len(c))
    for i in range(1, len(c)):
        u = h[i] - h[i - 1]; d = l[i - 1] - l[i]
        up[i] = u if (u > d and u > 0) else 0.0
        dn[i] = d if (d > u and d > 0) else 0.0
    atr_ = rma(true_range(h, l, c), n)
    with np.errstate(all='ignore'):
        dip = 100.0 * rma(up, n) / atr_
        dim = 100.0 * rma(dn, n) / atr_
        dx = 100.0 * np.abs(dip - dim) / (dip + dim)
    return dip, dim, dx


def f_average_directional_index(o, h, l, c, v):
    dip, dim, dx = _dmi_parts(h, l, c, 14)
    return rma(dx, 14)


def f_directional_movement_index(o, h, l, c, v):
    dip, dim, dx = _dmi_parts(h, l, c, 14)
    with np.errstate(all='ignore'):
        return 100.0 * (dip - dim) / (dip + dim)


def f_awesome_oscillator(o, h, l, c, v):
    med = (h + l) / 2.0
    return sma(med, 5) - sma(med, 34)


def f_bb_power(o, h, l, c, v):
    e = ema(c, 13)
    return (h - e) + (l - e)


def f_chaikin_money_flow(o, h, l, c, v):
    rng = h - l
    with np.errstate(all='ignore'):
        mfm = np.where(rng > 0, ((c - l) - (h - c)) / rng, 0.0)
    mfv = mfm * v
    with np.errstate(all='ignore'):
        return rolling_sum(mfv, 20) / rolling_sum(v, 20)


def f_ema_distance(o, h, l, c, v):
    return pct(c, ema(c, 14))


def f_ma_distance(o, h, l, c, v):
    return pct(c, sma(c, 14))


def f_momentum(o, h, l, c, v):
    out = np.full(len(c), np.nan)
    out[14:] = c[14:] - c[:-14]
    return out


def f_money_flow(o, h, l, c, v):
    tp = (h + l + c) / 3.0
    raw = tp * v
    pos = np.zeros(len(c)); neg = np.zeros(len(c))
    for i in range(1, len(c)):
        if tp[i] > tp[i - 1]:
            pos[i] = raw[i]
        elif tp[i] < tp[i - 1]:
            neg[i] = raw[i]
    with np.errstate(all='ignore'):
        return 100.0 - 100.0 / (1.0 + rolling_sum(pos, 14) / rolling_sum(neg, 14))


def f_rate_of_change(o, h, l, c, v):
    out = np.full(len(c), np.nan)
    out[14:] = pct(c[14:], c[:-14])
    return out


def f_rsi(o, h, l, c, v):
    d = np.diff(c, prepend=c[0])
    gain = np.where(d > 0, d, 0.0)
    loss = np.where(d < 0, -d, 0.0)
    ag = rma(gain, 14); al = rma(loss, 14)
    with np.errstate(all='ignore'):
        rs = ag / al
        r = 100.0 - 100.0 / (1.0 + rs)
    r[np.isfinite(al) & (al == 0)] = 100.0
    return r


def f_psar_distance(o, h, l, c, v):
    n = len(c)
    psar = np.full(n, np.nan)
    if n < 3:
        return psar
    af0, step, maxaf = 0.02, 0.02, 0.2
    up = True
    af = af0
    ep = h[1]; psar[1] = l[0]
    for i in range(2, n):
        prev = psar[i - 1]
        cur = prev + af * (ep - prev)
        if up:
            cur = min(cur, l[i - 1], l[i - 2] if i >= 2 else l[i - 1])
            if l[i] < cur:
                up = False; cur = ep; ep = l[i]; af = af0
            elif h[i] > ep:
                ep = h[i]; af = min(af + step, maxaf)
        else:
            cur = max(cur, h[i - 1], h[i - 2] if i >= 2 else h[i - 1])
            if h[i] > cur:
                up = True; cur = ep; ep = h[i]; af = af0
            elif l[i] < ep:
                ep = l[i]; af = min(af + step, maxaf)
        psar[i] = cur
    return pct(c, psar)


def f_ultimate_oscillator(o, h, l, c, v):
    bp = c - np.minimum(l, np.roll(c, 1))
    tr_ = true_range(h, l, c)
    bp[0] = 0.0; tr_[0] = 0.0
    def ratio(n):
        sb = rolling_sum(bp, n); st = rolling_sum(tr_, n)
        with np.errstate(all='ignore'):
            r = np.where(st > 1e-9, sb / st, np.nan)
        return np.clip(r, 0.0, 1.0)
    a1, a2, a3 = ratio(7), ratio(14), ratio(28)
    return 100.0 * (4 * a1 + 2 * a2 + a3) / 7.0


def f_vwap_distance(o, h, l, c, v):
    tp = (h + l + c) / 3.0
    with np.errstate(all='ignore'):
        vwap = rolling_sum(tp * v, 20) / rolling_sum(v, 20)
    return pct(c, vwap)


def f_vwma_distance(o, h, l, c, v):
    with np.errstate(all='ignore'):
        vwma = rolling_sum(c * v, 20) / rolling_sum(v, 20)
    return pct(c, vwma)


def f_williams_percent_range(o, h, l, c, v):
    hh = rolling_max(h, 14); ll = rolling_min(l, 14)
    with np.errstate(all='ignore'):
        return -100.0 * (hh - c) / (hh - ll)


# ---------------------------------------------------------------- composite ratings

MA_SET = [(5, 'sma'), (10, 'sma'), (20, 'sma'), (50, 'sma'), (100, 'sma'), (200, 'sma'),
          (5, 'ema'), (10, 'ema'), (20, 'ema'), (50, 'ema'), (100, 'ema'), (200, 'ema')]


def _ma_score(o, h, l, c, v):
    """TradingView's moving-average rating, reconstructed: +1 for every MA the close
    sits above, -1 for every MA it sits below, over 12 MAs (SMA and EMA 5..200)."""
    score = np.zeros(len(c))
    for n, kind in MA_SET:
        m = sma(c, n) if kind == 'sma' else ema(c, n)
        with np.errstate(all='ignore'):
            score = score + np.where(np.isfinite(m), np.where(c > m, 1.0, -1.0), 0.0)
    return score


def f_rating_ma(o, h, l, c, v):
    return _ma_score(o, h, l, c, v)


def _osc_score(o, h, l, c, v):
    """Oscillator rating, reconstructed: one vote each from RSI14 (50 line),
    Stoch %K14 (50 line), Williams %R14 (-50), CCI20 (0), momentum10 (0),
    MACD 12/26 (0), ultimate oscillator (50) and money flow (50)."""
    votes = []
    r = f_rsi(o, h, l, c, v)
    votes.append(np.where(np.isfinite(r), np.where(r > 50, 1.0, -1.0), 0.0))
    hh = rolling_max(h, 14); ll = rolling_min(l, 14)
    with np.errstate(all='ignore'):
        k = 100.0 * (c - ll) / (hh - ll)
    votes.append(np.where(np.isfinite(k), np.where(k > 50, 1.0, -1.0), 0.0))
    w = f_williams_percent_range(o, h, l, c, v)
    votes.append(np.where(np.isfinite(w), np.where(w > -50, 1.0, -1.0), 0.0))
    tp = (h + l + c) / 3.0
    cci = (tp - sma(tp, 20)) / (0.015 * np.where(np.isfinite(sma(tp, 20)), _rolling_mad(tp, 20), np.nan))
    votes.append(np.where(np.isfinite(cci), np.where(cci > 0, 1.0, -1.0), 0.0))
    m10 = np.full(len(c), np.nan); m10[10:] = c[10:] - c[:-10]
    votes.append(np.where(np.isfinite(m10), np.where(m10 > 0, 1.0, -1.0), 0.0))
    macd = ema(c, 12) - ema(c, 26)
    votes.append(np.where(np.isfinite(macd), np.where(macd > 0, 1.0, -1.0), 0.0))
    u = f_ultimate_oscillator(o, h, l, c, v)
    votes.append(np.where(np.isfinite(u), np.where(u > 50, 1.0, -1.0), 0.0))
    mf = f_money_flow(o, h, l, c, v)
    votes.append(np.where(np.isfinite(mf), np.where(mf > 50, 1.0, -1.0), 0.0))
    return np.sum(votes, axis=0)


def _rolling_mad(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        w = x[i - n + 1:i + 1]
        out[i] = np.abs(w - w.mean()).mean()
    return out


def f_rating_oscillators(o, h, l, c, v):
    return _osc_score(o, h, l, c, v)


def f_technical_rating(o, h, l, c, v):
    """TradingView's overall technical rating: the MA score (12 MAs, -12..+12) and the
    oscillator score (8 oscillators, -8..+8) combined, rescaled to -100..+100."""
    ma = _ma_score(o, h, l, c, v) / 12.0
    osc = _osc_score(o, h, l, c, v) / 8.0
    return 50.0 * (ma + osc)


# ---------------------------------------------------------------- market data

def f_price(o, h, l, c, v):
    return c.copy()


def f_open(o, h, l, c, v):
    return o.copy()


def f_change(o, h, l, c, v):
    return pct(c, np.roll(c, 1))


def f_change_abs(o, h, l, c, v):
    return c - np.roll(c, 1)


def f_change_from_open(o, h, l, c, v):
    return pct(c, o)


def f_change_from_open_abs(o, h, l, c, v):
    return c - o


def f_gap(o, h, l, c, v):
    return pct(o, np.roll(c, 1))


def f_volume(o, h, l, c, v):
    return v.copy()


def f_volume_change(o, h, l, c, v):
    return pct(v, np.roll(v, 1))


def f_volume_change_abs(o, h, l, c, v):
    return v - np.roll(v, 1)


def f_turnover(o, h, l, c, v):
    return c * v


def f_relative_volume(o, h, l, c, v):
    with np.errstate(all='ignore'):
        return _ratio(v, sma(v, 50))


def f_performance(o, h, l, c, v):
    """TradingView's 'Performance %' field: the 12-month price change."""
    out = np.full(len(c), np.nan)
    out[250:] = pct(c[250:], c[:-250])
    return out


def f_volatility(o, h, l, c, v):
    """Annualised realised volatility of daily returns over 60 sessions."""
    r = np.full(len(c), np.nan)
    r[1:] = np.diff(c) / c[:-1]
    out = np.full(len(c), np.nan)
    for i in range(60, len(c)):
        w = r[i - 59:i + 1]
        out[i] = w.std(ddof=1) * np.sqrt(252) * 100.0
    return out


def f_beta(o, h, l, c, v):
    """Beta of the stock's daily return against the equal-weighted EGX panel return,
    250-session window. Computed per ticker here, benchmark filled by the runner."""
    r = np.full(len(c), np.nan)
    r[1:] = np.diff(c) / c[:-1]
    return r          # replaced by the runner with a real beta once the panel exists


# ---------------------------------------------------------------- candlestick patterns
# TradingView's 'Pattern' field is a list of named patterns. The vendor does not publish
# its detector, so these are standard textbook definitions, tested one pattern at a time.

def _body(o, c):
    return np.abs(c - o)


def p_doji(o, h, l, c, v):
    rng = h - l
    with np.errstate(all='ignore'):
        return np.where(rng > 0, _body(o, c) / rng < 0.1, False)


def p_hammer(o, h, l, c, v):
    body = _body(o, c); rng = h - l
    lower = np.minimum(o, c) - l
    upper = h - np.maximum(o, c)
    with np.errstate(all='ignore'):
        return (lower > 2 * body) & (upper < body) & (rng > 0)


def p_shooting_star(o, h, l, c, v):
    body = _body(o, c); rng = h - l
    lower = np.minimum(o, c) - l
    upper = h - np.maximum(o, c)
    with np.errstate(all='ignore'):
        return (upper > 2 * body) & (lower < body) & (rng > 0)


def p_bullish_engulfing(o, h, l, c, v):
    out = np.zeros(len(c), dtype=bool)
    for i in range(1, len(c)):
        out[i] = (c[i - 1] < o[i - 1]) and (c[i] > o[i]) and (c[i] > o[i - 1]) and (o[i] < c[i - 1])
    return out


def p_bearish_engulfing(o, h, l, c, v):
    out = np.zeros(len(c), dtype=bool)
    for i in range(1, len(c)):
        out[i] = (c[i - 1] > o[i - 1]) and (c[i] < o[i]) and (c[i] < o[i - 1]) and (o[i] > c[i - 1])
    return out


def p_morning_star(o, h, l, c, v):
    out = np.zeros(len(c), dtype=bool)
    for i in range(2, len(c)):
        b0 = c[i - 2] - o[i - 2]
        b1 = abs(c[i - 1] - o[i - 1])
        b2 = c[i] - o[i]
        out[i] = (b0 < 0) and (b1 < abs(b0) * 0.5) and (b2 > 0) and (c[i] > (o[i - 2] + c[i - 2]) / 2)
    return out


def p_evening_star(o, h, l, c, v):
    out = np.zeros(len(c), dtype=bool)
    for i in range(2, len(c)):
        b0 = c[i - 2] - o[i - 2]
        b1 = abs(c[i - 1] - o[i - 1])
        b2 = c[i] - o[i]
        out[i] = (b0 > 0) and (b1 < b0 * 0.5) and (b2 < 0) and (c[i] < (o[i - 2] + c[i - 2]) / 2)
    return out


def p_three_white_soldiers(o, h, l, c, v):
    out = np.zeros(len(c), dtype=bool)
    for i in range(2, len(c)):
        out[i] = all(c[k] > o[k] and c[k] > c[k - 1] for k in (i - 2, i - 1, i))
    return out


def p_three_black_crows(o, h, l, c, v):
    out = np.zeros(len(c), dtype=bool)
    for i in range(2, len(c)):
        out[i] = all(c[k] < o[k] and c[k] < c[k - 1] for k in (i - 2, i - 1, i))
    return out


def p_marubozu(o, h, l, c, v):
    rng = h - l
    with np.errstate(all='ignore'):
        return np.where(rng > 0, _body(o, c) / rng > 0.9, False)


FIELDS = {
    'AverageDailyRange': f_average_daily_range,
    'AverageDayRangePercent': f_average_day_range_percent,
    'AverageTrueRange': f_average_true_range,
    'AverageTrueRangePercent': f_average_true_range_percent,
    'AverageDirectionalIndex': f_average_directional_index,
    'DirectionalMovementIndex': f_directional_movement_index,
    'AwesomeOscillator': f_awesome_oscillator,
    'BBPower': f_bb_power,
    'ChaikinMoneyFlow': f_chaikin_money_flow,
    'Ema': f_ema_distance,
    'Ma': f_ma_distance,
    'Momentum': f_momentum,
    'MoneyFlow': f_money_flow,
    'RateOfChange': f_rate_of_change,
    'RelativeStrengthIndex': f_rsi,
    'Psar': f_psar_distance,
    'UltimateOscillator': f_ultimate_oscillator,
    'VolumeWeightedAveragePrice': f_vwap_distance,
    'VolumeWeightedMovingAverage': f_vwma_distance,
    'WilliamsPercentRange': f_williams_percent_range,
    'RatingMa': f_rating_ma,
    'RatingOscillators': f_rating_oscillators,
    'TechnicalRating': f_technical_rating,
    'Price': f_price,
    'Open': f_open,
    'Change': f_change,
    'ChangeAbs': f_change_abs,
    'ChangeFromOpen': f_change_from_open,
    'ChangeFromOpenAbs': f_change_from_open_abs,
    'Gap': f_gap,
    'Volume': f_volume,
    'VolumeChange': f_volume_change,
    'VolumeChangeAbs': f_volume_change_abs,
    'VolumePrice': f_turnover,
    'RelativeVolume': f_relative_volume,
    'Performance': f_performance,
    'Volatility': f_volatility,
    'Beta': f_beta,
}

PATTERNS = {
    'Doji': p_doji,
    'Hammer': p_hammer,
    'ShootingStar': p_shooting_star,
    'BullishEngulfing': p_bullish_engulfing,
    'BearishEngulfing': p_bearish_engulfing,
    'MorningStar': p_morning_star,
    'EveningStar': p_evening_star,
    'ThreeWhiteSoldiers': p_three_white_soldiers,
    'ThreeBlackCrows': p_three_black_crows,
    'Marubozu': p_marubozu,
}

NOTES = {
    'Ema': 'field is the EMA(14) value; tested as the close distance to it (%), the way the field is used',
    'Ma': 'field is the SMA(14) value; tested as the close distance to it (%), the way the field is used',
    'VolumeWeightedAveragePrice': 'vendor VWAP is intraday; on daily bars adapted to a rolling 20-session VWAP, tested as close distance (%)',
    'VolumeWeightedMovingAverage': 'VWMA(20) value; tested as close distance (%)',
    'Psar': 'PSAR(0.02, 0.2); tested as close distance to the PSAR (%)',
    'Performance': 'vendor period not published; taken as the 12-month price change',
    'Volatility': 'vendor definition not published; adapted to annualised 60-session realised volatility',
    'Beta': 'adapted: 250-session beta of daily returns against the equal-weighted EGX panel, not the vendor benchmark',
    'RatingMa': 'vendor list of 12 MAs not published; reconstructed from SMA and EMA 5/10/20/50/100/200 (score -12..+12)',
    'RatingOscillators': 'vendor oscillator set not published; reconstructed from RSI14, Stoch14, W%R14, CCI20, momentum10, MACD12/26, UO, MFI (score -8..+8)',
    'TechnicalRating': 'vendor combination rule not published; reconstructed as 50*(MA score/12 + oscillator score/8)',
    'AverageDayRangePercent': 'ADR(14) as a share of the 14-session mean close',
    'AverageDailyRange': 'SMA(14) of the daily high-low range',
}
