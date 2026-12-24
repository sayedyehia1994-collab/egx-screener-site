#!/usr/bin/env python3
"""The numeric indicator block of scripts/build-filters.py, twice.

pandas_block(): the code exactly as it is published today (copied from build-filters.py
lines 87-139, same calls, same parameters).
polars_block(): the same definitions on a long frame, each expression scoped to its ticker.

Nothing here is wired into the chain. This exists so the two can be compared cell by cell
on the same panel before anything replaces anything.
"""
import numpy as np
import pandas as pd
import polars as pl


# ---------------------------------------------------------------- pandas (as published)
def sma(x, n):
    return x.rolling(n, min_periods=max(5, n // 2)).mean()


def rsi(x, n):
    d = x.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d).clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def sar_bull(high, low):
    out = pd.DataFrame(False, index=high.index, columns=high.columns)
    for t in high.columns:
        h = high[t].values
        l = low[t].values
        n = len(h)
        if n < 10:
            continue
        up = True
        af = 0.02
        ep = h[0]
        sar = l[0]
        col = np.zeros(n, dtype=bool)
        for i in range(1, n):
            sar = sar + af * (ep - sar)
            if up:
                if l[i] < sar:
                    up = False
                    sar = ep
                    ep = l[i]
                    af = 0.02
                elif h[i] > ep:
                    ep = h[i]
                    af = min(0.2, af + 0.02)
            else:
                if h[i] > sar:
                    up = True
                    sar = ep
                    ep = h[i]
                    af = 0.02
                elif l[i] < ep:
                    ep = l[i]
                    af = min(0.2, af + 0.02)
            col[i] = up
        out[t] = col
    return out


def pandas_block(o, h, l, c, v):
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()]).groupby(level=0).max()
    body = (c - o).abs()
    rng = (h - l).replace(0, np.nan)
    upper = h - np.maximum(c, o)
    lower = np.minimum(c, o) - l
    prev_close = c.shift(1)
    prev_high = h.shift(1)
    prev_low = l.shift(1)
    prev_vol = v.shift(1)

    ma20, ma50, ma100, ma200 = sma(c, 20), sma(c, 50), sma(c, 100), sma(c, 200)
    sd20 = c.rolling(20, min_periods=10).std()
    bb_up = ma20 + 2 * sd20
    atr20 = tr.ewm(alpha=1 / 20, adjust=False, min_periods=20).mean()
    kc_up = c.ewm(span=20, adjust=False, min_periods=20).mean() + 1.5 * atr20
    rsi14 = rsi(c, 14)
    ema12 = c.ewm(span=12, adjust=False, min_periods=12).mean()
    ema26 = c.ewm(span=26, adjust=False, min_periods=26).mean()
    macd = ema12 - ema26
    macd_sig = macd.ewm(span=9, adjust=False, min_periods=9).mean()
    stoch_k = 100 * (c - l.rolling(14, min_periods=7).min()) / (
        (h.rolling(14, min_periods=7).max() - l.rolling(14, min_periods=7).min()).replace(0, np.nan))
    mfi_tp = (h + l + c) / 3
    _pos = pd.DataFrame(np.where(mfi_tp > mfi_tp.shift(1), mfi_tp * v, 0.0), index=c.index, columns=c.columns)
    _neg = pd.DataFrame(np.where(mfi_tp < mfi_tp.shift(1), mfi_tp * v, 0.0), index=c.index, columns=c.columns)
    mfi_pos = sma(_pos, 14)
    mfi_neg = sma(_neg, 14)
    mfi = 100 - 100 / (1 + mfi_pos / mfi_neg.replace(0, np.nan))
    bp = lambda n: (c - l.rolling(n, min_periods=n // 2).min()) / (
        (h.rolling(n, min_periods=n // 2).max() - l.rolling(n, min_periods=n // 2).min()).replace(0, np.nan))
    ult = 100 * (4 * bp(7) + 2 * bp(14) + bp(28)) / 7
    cci_tp = (h + l + c) / 3
    cci = (cci_tp - sma(cci_tp, 20)) / (0.015 * cci_tp.rolling(20, min_periods=10).std().replace(0, np.nan))
    vwap20 = sma(c * v, 20) / sma(v, 20).replace(0, np.nan)
    hi52 = h.rolling(250, min_periods=120).max()
    lo52 = l.rolling(250, min_periods=120).min()
    dist_hi = c / hi52 - 1
    dist_lo = c / lo52 - 1
    hi20_prev = h.shift(1).rolling(20, min_periods=10).max()
    hi55_prev = h.shift(1).rolling(55, min_periods=27).max()
    lo55_prev = l.shift(1).rolling(55, min_periods=27).min()
    avgvol20 = sma(v, 20)
    avgvol50 = sma(v, 50)
    relvol = v / avgvol20.replace(0, np.nan)
    top_pct = (c - l) / rng
    chg = c.pct_change(fill_method=None)
    chg_open = c / o - 1
    gap = o / prev_close - 1
    chg_prev = chg.shift(1)
    relvol_prev = relvol.shift(1)
    psar = sar_bull(h, l)
    cmf = sma(((c - l) - (h - c)) / rng * v, 20) / sma(v, 20).replace(0, np.nan)
    return dict(tr=tr, body=body, rng=rng, upper=upper, lower=lower, prev_close=prev_close,
                ma20=ma20, ma50=ma50, ma100=ma100, ma200=ma200, sd20=sd20, bb_up=bb_up,
                atr20=atr20, kc_up=kc_up, rsi14=rsi14, ema12=ema12, ema26=ema26, macd=macd,
                macd_sig=macd_sig, stoch_k=stoch_k, mfi=mfi, ult=ult, cci=cci, vwap20=vwap20,
                hi52=hi52, lo52=lo52, dist_hi=dist_hi, dist_lo=dist_lo, hi20_prev=hi20_prev,
                hi55_prev=hi55_prev, lo55_prev=lo55_prev, avgvol20=avgvol20, avgvol50=avgvol50,
                relvol=relvol, top_pct=top_pct, chg=chg, chg_open=chg_open, gap=gap,
                chg_prev=chg_prev, relvol_prev=relvol_prev, psar=psar, cmf=cmf)


# ---------------------------------------------------------------- polars (same definitions)
def _rmean(col, n, mp):
    return pl.col(col).rolling_mean(window_size=n, min_samples=mp).over('ticker')


def _rstd(col, n, mp):
    return pl.col(col).rolling_std(window_size=n, min_samples=mp, ddof=1).over('ticker')


def _rmin(col, n, mp):
    return pl.col(col).rolling_min(window_size=n, min_samples=mp).over('ticker')


def _rmax(col, n, mp):
    return pl.col(col).rolling_max(window_size=n, min_samples=mp).over('ticker')


def _sma(col, n):
    return _rmean(col, n, max(5, n // 2))


def _shift(col, k=1):
    return pl.col(col).shift(k).over('ticker')


def _ewm(col, alpha=None, span=None, mp=1):
    if alpha is None:
        alpha = 2.0 / (span + 1.0)
    # pandas' ewm default is ignore_na=False: a missing bar still counts in the weights.
    # polars' default skips nulls, which on this grid is a different series, so it is turned off.
    return pl.col(col).ewm_mean(alpha=alpha, adjust=False, min_samples=mp,
                                ignore_nulls=False).over('ticker')


def polars_block(df):
    """df: long frame with ticker, date, open, high, low, close, volume, sorted."""
    # The published code shifts and rolls on the wide (dates x tickers) frame, so "the previous
    # row" means the previous calendar row for every ticker at once - not the ticker's previous
    # bar. On a panel where a name is missing on a date, the two are different, so the grid is
    # materialised first and every window runs over it.
    _dates = df.select('date').unique()
    _ticks = df.select('ticker').unique()
    df = _ticks.join(_dates, how='cross').join(df, on=['ticker', 'date'], how='left')
    df = df.sort(['ticker', 'date'])
    e = []
    A = e.append
    A((pl.max_horizontal(pl.col('high') - pl.col('low'),
                         (pl.col('high') - _shift('close')).abs(),
                         (pl.col('low') - _shift('close')).abs())).alias('tr'))
    A(((pl.col('close') - pl.col('open')).abs()).alias('body'))
    A(pl.when(pl.col('high') - pl.col('low') == 0).then(None)
      .otherwise(pl.col('high') - pl.col('low')).alias('rng'))
    A(_shift('close').alias('prev_close'))
    for n in (20, 50, 100, 200):
        A(_sma('close', n).alias('ma%d' % n))
    A(_rstd('close', 20, 10).alias('sd20'))
    A(_ewm('close', span=20, mp=20).alias('ema20c'))
    A(_ewm('close', span=12, mp=12).alias('ema12'))
    A(_ewm('close', span=26, mp=26).alias('ema26'))
    A(_rmin('low', 14, 7).alias('l14'))
    A(_rmax('high', 14, 7).alias('h14'))
    A(_rmean('volume', 20, 10).alias('avgvol20'))
    A(_rmean('volume', 50, 25).alias('avgvol50'))
    A(_rmin('low', 250, 120).alias('lo52'))
    A(_rmax('high', 250, 120).alias('hi52'))
    A(_rmax('high', 55, 27).alias('hi55_raw'))
    A(_rmin('low', 55, 27).alias('lo55_raw'))
    A(_rmin('low', 7, 3).alias('l7'))
    A(_rmax('high', 7, 3).alias('h7'))
    A(_rmin('low', 28, 14).alias('l28'))
    A(_rmax('high', 28, 14).alias('h28'))
    df = df.with_columns(e)

    # second pass: series that need the first
    e2 = []
    A = e2.append
    A(_ewm('tr', alpha=1 / 20, mp=20).alias('atr20'))
    A((pl.col('ma20') + 2 * pl.col('sd20')).alias('bb_up'))
    A((pl.col('ema12') - pl.col('ema26')).alias('macd'))
    A((100 * (pl.col('close') - pl.col('l14')) /
       pl.when(pl.col('h14') - pl.col('l14') == 0).then(None)
       .otherwise(pl.col('h14') - pl.col('l14'))).alias('stoch_k'))
    A((pl.col('high') + pl.col('low') + pl.col('close')).alias('tp'))
    A((pl.col('close') / pl.col('hi52') - 1).alias('dist_hi'))
    A((pl.col('close') / pl.col('lo52') - 1).alias('dist_lo'))
    A((pl.col('volume') / pl.when(pl.col('avgvol20') == 0).then(None)
       .otherwise(pl.col('avgvol20'))).alias('relvol'))
    A(((pl.col('close') - pl.col('low')) /
       pl.when(pl.col('rng').is_null()).then(None).otherwise(pl.col('rng'))).alias('top_pct'))
    A((pl.col('close') / _shift('close') - 1).alias('chg'))
    A((pl.col('close') / pl.col('open') - 1).alias('chg_open'))
    A((pl.col('open') / _shift('close') - 1).alias('gap'))
    A(_shift('high', 1).alias('prev_high'))
    A((pl.col('close') * pl.col('volume')).alias('cv'))
    A(((pl.col('close') - pl.col('low')) - (pl.col('high') - pl.col('close'))).alias('mfnum'))
    A((((pl.col('high') + pl.col('low') + pl.col('close')) / 3) -
       (pl.col('high') + pl.col('low') + pl.col('close')).shift(1).over('ticker')).alias('tp_diff'))
    df = df.with_columns(e2)

    e3 = []
    A = e3.append
    A((pl.col('tp') / pl.col('tp') * 0).alias('_z'))  # placeholder keeps column order stable
    A((pl.col('ema20c') + 1.5 * pl.col('atr20')).alias('kc_up'))
    # prev-window highs/lows: shift then roll
    A((pl.col('high').shift(1).over('ticker').rolling_max(window_size=20, min_samples=10)
       .over('ticker')).alias('hi20_prev'))
    A((pl.col('high').shift(1).over('ticker').rolling_max(window_size=55, min_samples=27)
       .over('ticker')).alias('hi55_prev'))
    A((pl.col('low').shift(1).over('ticker').rolling_min(window_size=55, min_samples=27)
       .over('ticker')).alias('lo55_prev'))
    # up/down moves for RSI and MFI: 0 where the condition fails, like np.where
    A((pl.when(pl.col('tp_diff') > 0).then(pl.col('tp') * pl.col('volume')).otherwise(0.0)).alias('_mfipos'))
    A((pl.when(pl.col('tp_diff') < 0).then(pl.col('tp') * pl.col('volume')).otherwise(0.0)).alias('_mfineg'))
    A((pl.when(pl.col('close').diff().over('ticker') > 0).then(pl.col('close').diff().over('ticker')).otherwise(0.0)).alias('_up'))
    A((pl.when(pl.col('close').diff().over('ticker') < 0).then(-pl.col('close').diff().over('ticker')).otherwise(0.0)).alias('_dn'))
    df = df.with_columns(e3)

    e4 = []
    A = e4.append
    A(_ewm('_up', alpha=1 / 14, mp=14).alias('_rsi_up'))
    A(_ewm('_dn', alpha=1 / 14, mp=14).alias('_rsi_dn'))
    A(_ewm('macd', span=9, mp=9).alias('macd_sig'))
    A(_sma('_mfipos', 14).alias('_mfi_pos'))
    A(_sma('_mfineg', 14).alias('_mfi_neg'))
    A(_sma('tp', 20).alias('_cci_sma'))
    A(_rstd('tp', 20, 10).alias('_cci_std'))
    A(_sma('cv', 20).alias('_cv20'))
    A(_sma('volume', 20).alias('_v20'))
    A(_rmean('mfnum', 20, 10).alias('_mfnum20'))
    # breadth position for the ultimate oscillator
    for n, mp in ((7, 3), (14, 7), (28, 14)):
        A(((pl.col('close') - pl.col('l%d' % n)) /
           pl.when(pl.col('h%d' % n) - pl.col('l%d' % n) == 0).then(None)
           .otherwise(pl.col('h%d' % n) - pl.col('l%d' % n))).alias('_bp%d' % n))
    df = df.with_columns(e4)

    e5 = []
    A = e5.append
    A((100 - 100 / (1 + pl.col('_rsi_up') /
                    pl.when(pl.col('_rsi_dn') == 0).then(None).otherwise(pl.col('_rsi_dn')))).alias('rsi14'))
    A((100 - 100 / (1 + pl.col('_mfi_pos') /
                    pl.when(pl.col('_mfi_neg') == 0).then(None).otherwise(pl.col('_mfi_neg')))).alias('mfi'))
    A(((pl.col('tp') - pl.col('_cci_sma')) /
       (0.015 * pl.when(pl.col('_cci_std') == 0).then(None).otherwise(pl.col('_cci_std')))).alias('cci'))
    A((pl.col('_cv20') / pl.when(pl.col('_v20') == 0).then(None).otherwise(pl.col('_v20'))).alias('vwap20'))
    A((pl.col('_mfnum20') / pl.when(pl.col('_v20') == 0).then(None).otherwise(pl.col('_v20'))).alias('cmf'))
    A((100 * (4 * pl.col('_bp7') + 2 * pl.col('_bp14') + pl.col('_bp28')) / 7).alias('ult'))
    df = df.with_columns(e5)

    keep = ['ticker', 'date', 'tr', 'body', 'rng', 'prev_close', 'ma20', 'ma50', 'ma100', 'ma200',
            'sd20', 'bb_up', 'atr20', 'kc_up', 'rsi14', 'ema12', 'ema26', 'macd', 'macd_sig',
            'stoch_k', 'mfi', 'ult', 'cci', 'vwap20', 'hi52', 'lo52', 'dist_hi', 'dist_lo',
            'hi20_prev', 'hi55_prev', 'lo55_prev', 'avgvol20', 'avgvol50', 'relvol', 'top_pct',
            'chg', 'chg_open', 'gap', 'cmf']
    return df.select(keep)
