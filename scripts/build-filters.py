#!/usr/bin/env python3
"""build-filters.py - rebuild filters.json and filters-shortlist.json for one session.

WHAT IT DOES
  Reads the session's screener snapshot (screener.json, TradingView scanner) for the
  session date, and the corrected daily panel for history, then writes the two files
  the page reads:
    filters.json           the graded catalogue (fixed research result) + this session's asof
    filters-shortlist.json this session's two-section shortlist

WHY THE PANEL IS NEEDED
  screener.json carries only one session: price, change, volume, relvol, sma20/50/200,
  rsi, adx, high_52w, low_52w, dist_52w, perf_*, volatility. It does NOT carry open,
  the previous session's volume, the 20/55-session high, Bollinger bands, Parabolic SAR
  or candles. Every rule below that needs those needs the daily panel; there is no way
  to reproduce the published numbers from screener.json alone.

THE GATE (this is the bug this script exists to prevent)
  The panel's last session MUST equal the screener's session date. If they differ the
  script exits non-zero and writes nothing, instead of publishing a shortlist measured
  on an older session next to a page showing a newer one.

USAGE
  python3 scripts/build-filters.py \
      --screener screener.json --panel /tmp/panel.csv.gz \
      --out-filters filters.json --out-shortlist filters-shortlist.json

  In the refresh workflow the panel is built earlier in the same run
  (scripts/build-panel-from-archive.py --out /tmp/panel.csv.gz), so pass that path.

RULES AND THRESHOLDS ARE THE MEASURED ONES. Do not tune them here: the grades in
CATALOGUE come from the 19-year measurement in filters-results/filters-final-contract.csv
and the shortlist rules were fixed before this script existed.
"""
import argparse
import gzip
import hashlib, json
import os
import sys
from datetime import date, datetime

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- rules
# Each rule is computed on the wide (dates x tickers) panel. Definitions are the ones
# that were measured; comments give the measured grade where it is published.

def sma(x, n):
    return x.rolling(n, min_periods=max(5, n // 2)).mean()

def rsi(x, n):
    d = x.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d).clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))

def sar_bull(high, low):
    """Parabolic SAR (0.02/0.2) state per ticker; True while the trend is up."""
    out = pd.DataFrame(False, index=high.index, columns=high.columns)
    for t in high.columns:
        h = high[t].values; l = low[t].values
        n = len(h)
        if n < 10:
            continue
        up = True; af = 0.02; ep = h[0]; sar = l[0]
        col = np.zeros(n, dtype=bool)
        for i in range(1, n):
            sar = sar + af * (ep - sar)
            if up:
                if l[i] < sar:
                    up = False; sar = ep; ep = l[i]; af = 0.02
                elif h[i] > ep:
                    ep = h[i]; af = min(0.2, af + 0.02)
            else:
                if h[i] > sar:
                    up = True; sar = ep; ep = h[i]; af = 0.02
                elif l[i] < ep:
                    ep = l[i]; af = min(0.2, af + 0.02)
            col[i] = up
        out[t] = col
    return out


def build_rules(o, h, l, c, v):
    """Return (filters, warnings, breakout, selective, triple) as boolean DataFrames."""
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
    top_pct = (c - l) / rng          # where the close sits in the day's range (0 = low, 1 = high)
    chg = c.pct_change(fill_method=None)
    chg_open = c / o - 1
    gap = o / prev_close - 1
    chg_prev = chg.shift(1)
    relvol_prev = relvol.shift(1)
    psar = sar_bull(h, l)
    psar_flip = psar & ~psar.shift(1).fillna(False).astype(bool)
    cmf = sma(((c - l) - (h - c)) / rng * v, 20) / sma(v, 20).replace(0, np.nan)

    f = {}
    # --- breakout family (section 1)
    f['above_upper_price_channel_55'] = c > hi55_prev
    f['donchian20_break'] = c > hi20_prev
    f['breakout_vol'] = (c > hi20_prev) & (v >= 1.4 * avgvol20)   # old rule, kept for reference only
    # O'Neil breakout: price clears the 20-session high, volume >= 1.5x its 50-session average,
    # and the close sits in the top quarter of the day's range (accumulation, not distribution).
    f['oneil_breakout'] = (c > hi20_prev) & (v >= 1.5 * avgvol50) & (top_pct >= 0.75)
    # institutional accumulation badge: double volume and a close in the top quarter
    f['inst_accum'] = (v >= 2 * avgvol50) & (top_pct >= 0.75)
    # --- kept filters (section 2)
    f['new_52w_high'] = c >= hi52
    f['near_52w_high_5'] = dist_hi > -0.05
    f['strong_vol_gainer'] = (chg > 0.03) & (relvol > 1.5)
    f['bb_above_upper'] = c > bb_up
    f['chg_gt3'] = chg > 0.03
    f['psar_flip_up'] = psar_flip
    f['rsi14_gt70'] = rsi14 > 70
    f['chgopen_gt2'] = chg_open > 0.02
    f['two_day_follow'] = (chg > 0.02) & (chg_prev > 0.02)
    tenkan = (h.rolling(9, min_periods=5).max() + l.rolling(9, min_periods=5).min()) / 2
    kijun = (h.rolling(26, min_periods=13).max() + l.rolling(26, min_periods=13).min()) / 2
    senkou_a = ((tenkan + kijun) / 2).shift(26)
    senkou_b = ((h.rolling(52, min_periods=26).max() + l.rolling(52, min_periods=26).min()) / 2).shift(26)
    cloud_top = np.maximum(senkou_a, senkou_b)
    f['ichimoku_entered'] = (c > cloud_top) & (prev_close <= cloud_top.shift(1))
    f['vol_dryup_then_up'] = (relvol_prev < 0.6) & (chg > 0.02)
    f['weekly_up'] = (c > c.shift(5)) & (chg > 0.01)
    f['close_in_range_top'] = chg_open > 0.01
    f['relvol_gt2'] = relvol > 2
    f['three_white'] = (c > o) & (c.shift(1) > o.shift(1)) & (c.shift(2) > o.shift(2)) & (c > c.shift(1)) & (c.shift(1) > c.shift(2))
    f['cmf_gt0_1'] = cmf > 0.1
    f['bull_engulf'] = (c > o) & (prev_close < o.shift(1)) & (c >= o.shift(1)) & (o <= prev_close)
    f['stoch_gt80'] = stoch_k > 80
    f['keltner_above'] = c > kc_up
    f['ult_gt70'] = ult > 70
    f['mfi_gt80'] = mfi > 80
    f['perf5_gt5'] = c.pct_change(5, fill_method=None) > 0.05
    f['relvol_gt1_5'] = relvol > 1.5
    f['volchg_gt50'] = (v / prev_vol.replace(0, np.nan) - 1) > 0.5
    f['ema_stack'] = (c > ema12) & (ema12 > ema26)
    f['px_gt_vwap20'] = c > vwap20
    f['macd_gt_sig'] = macd > macd_sig
    f['ichimoku_above'] = c > cloud_top
    f['mom10_pos'] = (c - c.shift(10)) > 0
    f['psar_bullish'] = psar
    f['px_gt_sma20'] = c > ma20
    f['macd_cross_up'] = (macd > macd_sig) & (macd.shift(1) <= macd_sig.shift(1))
    f['macd_hist_turn'] = ((macd - macd_sig) > 0) & ((macd - macd_sig).shift(1) <= 0)

    # --- warnings (the seven that survived: daily-clustered t <= -4 and effect <= -0.15pp)
    w = {}
    w['below_lower_channel_55'] = c < lo55_prev
    w['gap_up_3'] = gap > 0.03
    w['hollow_red'] = (c < o) & (c > prev_close) & (body > 0.3 * rng)
    w['cci_lt_m100'] = cci < -100
    w['drawdown_20_35'] = (dist_hi <= -0.20) & (dist_hi > -0.35)
    w['hammer'] = (lower >= 2 * body) & (upper <= 0.3 * rng) & (body <= 0.4 * rng)
    w['gap_up_1'] = gap > 0.01
    w['hanging_man'] = (lower >= 2 * body) & (upper <= 0.3 * rng) & (body <= 0.4 * rng) & (c > ma50)
    w['dragonfly_doji'] = (body <= 0.1 * rng) & (lower >= 0.66 * rng) & (upper <= 0.1 * rng)
    w['mfi_lt20'] = mfi < 20
    w['bear_engulf'] = (c < o) & (prev_close > o.shift(1)) & (c <= o.shift(1)) & (o >= prev_close)
    w['strong_vol_decliner'] = (chg < -0.03) & (relvol > 1.5)
    w['breakaway_gap_up'] = (gap > 0.03) & (relvol > 1.5) & (c > ma50)

    breakout = f['oneil_breakout']
    selective = (f['near_52w_high_5'] | f['bb_above_upper'] | f['three_white']
                 | f['psar_flip_up'] | f['two_day_follow'] | f['strong_vol_gainer'])
    triple = f['above_upper_price_channel_55'] & f['vol_dryup_then_up'] & f['near_52w_high_5']
    return f, w, breakout, selective, triple


# ------------------------------------------------------------------- the catalogue
# The graded table is a research result over 2006-12-24..2026-12-22 measured with
# scripts/indicator-backtest.py on the corrected panel (liquid names only). It does not
# change per session; only asof and the shortlist do. Rows: id, Arabic name, grade,
# 5-session excess (pp), t, events, 20-session excess, kind.
CATALOGUE = [
    {
        "id": "s1_breakout_veto",
        "name_ar": "s1_breakout_veto",
        "grade": "ممتاز",
        "ex5_raw": 1.095,
        "ex5": 1.09,
        "t5": 15.57,
        "n5": 15394,
        "kind": "composite",
        "ex20": 0.696,
        "t20": 7.2
    },
    {
        "id": "above_upper_price_channel_55",
        "name_ar": "اختراق قناة 55 جلسة",
        "grade": "ممتاز",
        "ex5_raw": 1.037,
        "ex5": 1.04,
        "t5": 12.93,
        "n5": 13070,
        "kind": "filter",
        "ex20": 0.305,
        "t20": 2.81
    },
    {
        "id": "breakout_vol",
        "name_ar": "اختراق بفوليوم 1.5× وإغلاق في أعلى 25%",
        "grade": "ممتاز",
        "ex5_raw": 1.321,
        "ex5": 1.32,
        "t5": 10.83,
        "n5": 6084,
        "kind": "filter",
        "ex20": 0.519,
        "t20": 3.24,
        "note": "الرقم مقاس على تعريف أونيل الجديد (فوليوم 1.5× متوسط 50 + إغلاق في أعلى 25% من المدى)، مش على قاعدة 1.4× القديمة — فمينفعش يتقارن بالصف القديم ويطلع فرق وهمي. والعينة أضيق: 6,084 إشارة مقابل 16,540، والأفق 20 جلسة أضعف: t 3.24 مقابل 4.62",
        "line": "تعريف أونيل الجديد، مش 1.4× · العينة أضيق: 6,084 إشارة (كانت 16,540) · 20 جلسة أضعف: t 3.24 (كان 4.62)"
    },
    {
        "id": "donchian20_break",
        "name_ar": "اختراق أعلى 20 جلسة",
        "grade": "جيد جدًا",
        "ex5_raw": 0.795,
        "ex5": 0.8,
        "t5": 13.48,
        "n5": 20596,
        "kind": "filter",
        "ex20": 0.419,
        "t20": 5.11
    },
    {
        "id": "gravestone_doji",
        "name_ar": "gravestone_doji",
        "grade": "جيد جدًا",
        "ex5_raw": 0.726,
        "ex5": 0.73,
        "t5": 11.44,
        "n5": 11477,
        "kind": "filter",
        "ex20": 1.396,
        "t20": 14.42
    },
    {
        "id": "strong_vol_gainer",
        "name_ar": "صعود +3% بفوليوم 1.5×",
        "grade": "جيد",
        "ex5_raw": 0.562,
        "ex5": 0.56,
        "t5": 11.37,
        "n5": 29110,
        "kind": "filter",
        "ex20": 0.063,
        "t20": 0.92
    },
    {
        "id": "bb_above_upper",
        "name_ar": "فوق البولنجر العلوي",
        "grade": "جيد",
        "ex5_raw": 0.464,
        "ex5": 0.46,
        "t5": 9.98,
        "n5": 30616,
        "kind": "filter",
        "ex20": 0.361,
        "t20": 5.53
    },
    {
        "id": "chg_gt3",
        "name_ar": "جلسة +3%",
        "grade": "جيد",
        "ex5_raw": 0.414,
        "ex5": 0.41,
        "t5": 10.3,
        "n5": 42889,
        "kind": "filter",
        "ex20": 0.002,
        "t20": 0.04
    },
    {
        "id": "chgopen_gt2",
        "name_ar": "إغلاق فوق الافتتاح +2%",
        "grade": "جيد",
        "ex5_raw": 0.404,
        "ex5": 0.4,
        "t5": 12.06,
        "n5": 53548,
        "kind": "filter",
        "ex20": 0.116,
        "t20": 2.4
    },
    {
        "id": "oversold_improving_rsi",
        "name_ar": "oversold_improving_rsi",
        "grade": "مقبول",
        "ex5_raw": 0.379,
        "ex5": 0.38,
        "t5": 4.92,
        "n5": 7187,
        "kind": "filter",
        "ex20": 0.846,
        "t20": 7.27
    },
    {
        "id": "two_day_follow",
        "name_ar": "جلستين +2% متتاليتين",
        "grade": "مقبول",
        "ex5_raw": 0.331,
        "ex5": 0.33,
        "t5": 4.93,
        "n5": 17352,
        "kind": "filter",
        "ex20": -0.254,
        "t20": -2.75
    },
    {
        "id": "shortlist_union",
        "name_ar": "shortlist_union",
        "grade": "مقبول",
        "ex5_raw": 0.399,
        "ex5": 0.4,
        "t5": 14.99,
        "n5": 68187,
        "kind": "composite",
        "ex20": 0.298,
        "t20": 7.48
    },
    {
        "id": "close_in_range_top",
        "name_ar": "إغلاق فوق الافتتاح +1%",
        "grade": "مقبول",
        "ex5_raw": 0.294,
        "ex5": 0.29,
        "t5": 11.12,
        "n5": 75781,
        "kind": "filter",
        "ex20": 0.123,
        "t20": 3.15
    },
    {
        "id": "macd_cross_up",
        "name_ar": "MACD كروس لأعلى",
        "grade": "مقبول",
        "ex5_raw": 0.286,
        "ex5": 0.29,
        "t5": 4.65,
        "n5": 12332,
        "kind": "filter",
        "ex20": 0.17,
        "t20": 1.85
    },
    {
        "id": "macd_hist_turn",
        "name_ar": "تحوّل MACD للموجب",
        "grade": "مقبول",
        "ex5_raw": 0.286,
        "ex5": 0.29,
        "t5": 4.65,
        "n5": 12332,
        "kind": "filter",
        "ex20": 0.17,
        "t20": 1.85
    },
    {
        "id": "psar_flip_up",
        "name_ar": "انقلاب Parabolic SAR",
        "grade": "مقبول",
        "ex5_raw": 0.304,
        "ex5": 0.3,
        "t5": 5.66,
        "n5": 16085,
        "kind": "filter",
        "ex20": 0.123,
        "t20": 1.52
    },
    {
        "id": "bull_engulf",
        "name_ar": "ابتلاع شرائي",
        "grade": "مقبول",
        "ex5_raw": 0.273,
        "ex5": 0.27,
        "t5": 6.03,
        "n5": 22524,
        "kind": "filter",
        "ex20": 0.103,
        "t20": 1.52
    },
    {
        "id": "near_52w_high_5",
        "name_ar": "داخل 5% من أعلى 52 أسبوع",
        "grade": "مقبول",
        "ex5_raw": 0.388,
        "ex5": 0.39,
        "t5": 11.79,
        "n5": 41019,
        "kind": "filter",
        "ex20": 0.227,
        "t20": 4.52
    },
    {
        "id": "shooting_star",
        "name_ar": "shooting_star",
        "grade": "مقبول",
        "ex5_raw": 0.266,
        "ex5": 0.27,
        "t5": 7.87,
        "n5": 37608,
        "kind": "filter",
        "ex20": 0.54,
        "t20": 10.24
    },
    {
        "id": "vol_dryup_then_up",
        "name_ar": "جفاف فوليوم ثم صعود",
        "grade": "مقبول",
        "ex5_raw": 0.233,
        "ex5": 0.23,
        "t5": 4.61,
        "n5": 21474,
        "kind": "filter",
        "ex20": 0.181,
        "t20": 2.45
    },
    {
        "id": "weekly_up",
        "name_ar": "أسبوع صاعد +1%",
        "grade": "مقبول",
        "ex5_raw": 0.232,
        "ex5": 0.23,
        "t5": 8.24,
        "n5": 69663,
        "kind": "filter",
        "ex20": 0.035,
        "t20": 0.85
    },
    {
        "id": "three_white",
        "name_ar": "ثلاث شموع بيضاء",
        "grade": "مقبول",
        "ex5_raw": 0.212,
        "ex5": 0.21,
        "t5": 4.52,
        "n5": 24874,
        "kind": "filter",
        "ex20": 0.012,
        "t20": 0.17
    },
    {
        "id": "cmf_gt0_1",
        "name_ar": "Chaikin Money Flow فوق 0.1",
        "grade": "مقبول",
        "ex5_raw": 0.2,
        "ex5": 0.2,
        "t5": 6.75,
        "n5": 58471,
        "kind": "filter",
        "ex20": 0.091,
        "t20": 2.07
    },
    {
        "id": "relvol_gt2",
        "name_ar": "فوليوم 2× المعدل",
        "grade": "ضعيف",
        "ex5_raw": 0.19,
        "ex5": 0.19,
        "t5": 6.91,
        "n5": 67100,
        "kind": "filter",
        "ex20": 0.081,
        "t20": 2.02
    },
    {
        "id": "elder_green",
        "name_ar": "elder_green",
        "grade": "ضعيف",
        "ex5_raw": 0.155,
        "ex5": 0.15,
        "t5": 4.09,
        "n5": 26100,
        "kind": "filter",
        "ex20": 0.238,
        "t20": 3.94
    },
    {
        "id": "rsi14_gt70",
        "name_ar": "RSI(14) فوق 70",
        "grade": "مقبول",
        "ex5_raw": 0.205,
        "ex5": 0.2,
        "t5": 6.12,
        "n5": 51067,
        "kind": "filter",
        "ex20": -0.02,
        "t20": -0.42
    },
    {
        "id": "keltner_above",
        "name_ar": "فوق كيلتنر العلوي",
        "grade": "ضعيف",
        "ex5_raw": 0.165,
        "ex5": 0.17,
        "t5": 5.01,
        "n5": 57644,
        "kind": "filter",
        "ex20": -0.13,
        "t20": -2.73
    },
    {
        "id": "new_52w_high",
        "name_ar": "أعلى 52 أسبوع جديد",
        "grade": "جيد",
        "ex5_raw": 0.409,
        "ex5": 0.41,
        "t5": 8.54,
        "n5": 13503,
        "kind": "filter",
        "ex20": 0.143,
        "t20": 1.91
    },
    {
        "id": "mfi_gt80",
        "name_ar": "MFI فوق 80",
        "grade": "ضعيف",
        "ex5_raw": 0.141,
        "ex5": 0.14,
        "t5": 4.13,
        "n5": 46738,
        "kind": "filter",
        "ex20": 0.024,
        "t20": 0.48
    },
    {
        "id": "s2_selective_veto",
        "name_ar": "s2_selective_veto",
        "grade": "ضعيف",
        "ex5_raw": 0.196,
        "ex5": 0.2,
        "t5": 7.12,
        "n5": 52793,
        "kind": "composite",
        "ex20": 0.182,
        "t20": 4.22
    },
    {
        "id": "aroon_up_gt70",
        "name_ar": "aroon_up_gt70",
        "grade": "ضعيف",
        "ex5_raw": 0.122,
        "ex5": 0.12,
        "t5": 5.46,
        "n5": 103924,
        "kind": "filter",
        "ex20": 0.056,
        "t20": 1.69
    },
    {
        "id": "volchg_gt50",
        "name_ar": "الفوليوم +50% عن الجلسة السابقة",
        "grade": "ضعيف",
        "ex5_raw": 0.122,
        "ex5": 0.12,
        "t5": 6.76,
        "n5": 127648,
        "kind": "filter",
        "ex20": 0.198,
        "t20": 7.15
    },
    {
        "id": "perf5_gt5",
        "name_ar": "+5% في 5 جلسات",
        "grade": "ضعيف",
        "ex5_raw": 0.105,
        "ex5": 0.1,
        "t5": 3.39,
        "n5": 65309,
        "kind": "filter",
        "ex20": -0.261,
        "t20": -5.83
    },
    {
        "id": "relvol_gt1_5",
        "name_ar": "فوليوم 1.5× المعدل",
        "grade": "ضعيف",
        "ex5_raw": 0.107,
        "ex5": 0.11,
        "t5": 4.96,
        "n5": 103163,
        "kind": "filter",
        "ex20": 0.069,
        "t20": 2.14
    },
    {
        "id": "roc20_pos",
        "name_ar": "roc20_pos",
        "grade": "ضعيف",
        "ex5_raw": 0.075,
        "ex5": 0.07,
        "t5": 4.05,
        "n5": 140948,
        "kind": "filter",
        "ex20": 0.002,
        "t20": 0.09
    },
    {
        "id": "mom10_pos",
        "name_ar": "مومنتيوم 10 موجب",
        "grade": "ضعيف",
        "ex5_raw": 0.074,
        "ex5": 0.07,
        "t5": 4.09,
        "n5": 144282,
        "kind": "filter",
        "ex20": -0.003,
        "t20": -0.1
    },
    {
        "id": "px_gt_vwap20",
        "name_ar": "السعر فوق VWAP 20",
        "grade": "ضعيف",
        "ex5_raw": 0.077,
        "ex5": 0.08,
        "t5": 4.21,
        "n5": 143805,
        "kind": "filter",
        "ex20": 0.02,
        "t20": 0.72
    },
    {
        "id": "adx_gt25",
        "name_ar": "adx_gt25",
        "grade": "ضعيف",
        "ex5_raw": 0.076,
        "ex5": 0.08,
        "t5": 4.02,
        "n5": 131830,
        "kind": "filter",
        "ex20": 0.058,
        "t20": 2.0
    },
    {
        "id": "psar_bullish",
        "name_ar": "Parabolic SAR صاعد",
        "grade": "ضعيف",
        "ex5_raw": 0.093,
        "ex5": 0.09,
        "t5": 5.66,
        "n5": 162032,
        "kind": "filter",
        "ex20": 0.004,
        "t20": 0.14
    },
    {
        "id": "px_gt_sma20",
        "name_ar": "السعر فوق متوسط 20",
        "grade": "ضعيف",
        "ex5_raw": 0.046,
        "ex5": 0.05,
        "t5": 2.6,
        "n5": 149028,
        "kind": "filter",
        "ex20": -0.025,
        "t20": -0.92
    },
    {
        "id": "ema_stack",
        "name_ar": "EMA12 فوق EMA26 والسعر فوقهما",
        "grade": "ضعيف",
        "ex5_raw": 0.017,
        "ex5": 0.02,
        "t5": 0.88,
        "n5": 126526,
        "kind": "filter",
        "ex20": -0.13,
        "t20": -4.38
    },
    {
        "id": "ichimoku_above",
        "name_ar": "السعر فوق سحابة Ichimoku",
        "grade": "ضعيف",
        "ex5_raw": 0.023,
        "ex5": 0.02,
        "t5": 1.14,
        "n5": 125469,
        "kind": "filter",
        "ex20": -0.115,
        "t20": -3.81
    },
    {
        "id": "ichimoku_entered",
        "name_ar": "دخول سحابة Ichimoku",
        "grade": "مقبول",
        "ex5_raw": 0.254,
        "ex5": 0.25,
        "t5": 3.3,
        "n5": 8400,
        "kind": "filter",
        "ex20": 0.514,
        "t20": 4.57
    },
    {
        "id": "macd_gt_sig",
        "name_ar": "MACD فوق إشارته",
        "grade": "ضعيف",
        "ex5_raw": 0.063,
        "ex5": 0.06,
        "t5": 3.87,
        "n5": 165102,
        "kind": "filter",
        "ex20": 0.015,
        "t20": 0.6
    },
    {
        "id": "stoch_gt80",
        "name_ar": "ستوكاستيك فوق 80",
        "grade": "ضعيف جدًا",
        "ex5_raw": -0.015,
        "ex5": -0.01,
        "t5": -0.57,
        "n5": 68176,
        "kind": "filter",
        "ex20": -0.354,
        "t20": -8.79
    },
    {
        "id": "ult_gt70",
        "name_ar": "Ultimate Oscillator فوق 70",
        "grade": "ضعيف جدًا",
        "ex5_raw": -0.012,
        "ex5": -0.01,
        "t5": -0.53,
        "n5": 91328,
        "kind": "filter",
        "ex20": -0.294,
        "t20": -8.51
    }
]

WARNING_LABELS = {
    'below_lower_channel_55': 'تحت قناة 55 جلسة',
    'gap_up_3': 'فجوة لأعلى >3%',
    'hollow_red': 'شمعة حمراء مجوفة',
    'cci_lt_m100': 'CCI تحت -100',
    'drawdown_20_35': 'درو داون 20-35%',
    'hammer': 'هامر',
    'gap_up_1': 'فجوة لأعلى >1%',
    'hanging_man': 'الرجل المشنوق',
    'dragonfly_doji': 'دراجونفلاي دوجي',
    'mfi_lt20': 'MFI تحت 20',
    'bear_engulf': 'ابتلاع بيعي',
    'strong_vol_decliner': 'بائع بفوليوم 1.5×',
    'breakaway_gap_up': 'فجوة انطلاق',
}

COUNT_NOTE = 'graded on 112 rules measured 2026-12-24 on the liquidity definition below'
METHOD = ("corrected EGX daily panel, 209 names, 2006-12-24..2026-12-22; signal at close, entry next open; "
          "excess vs that session's liquid universe (turnover >= session median, close >= 2 EGP); forward "
          "return clipped at +/-25%; events counted on liquid names only; t as reported by scripts/indicator-backtest.py")
HIDDEN = "weak (10) / very weak (5) / not enough evidence (58) are not shown as recommendations"


VISIBLE_GRADES = ('ممتاز', 'جيد جدًا', 'جيد')


def grade_of(ex5, n5):
    """MEASURE.md section 6 applied to the row's own five-session excess. A row with fewer
    than 5,000 events is not graded at all: it is «دليل غير كافٍ». """
    if n5 < 5000:
        return 'دليل غير كافٍ'
    if ex5 >= 0.90:
        return 'ممتاز'
    if ex5 >= 0.60:
        return 'جيد جدًا'
    if ex5 >= 0.40:
        return 'جيد'
    if ex5 >= 0.20:
        return 'مقبول'
    if ex5 >= 0:
        return 'ضعيف'
    return 'ضعيف جدًا'


def session_date_from_screener(doc):
    # session_date is the trading session the screener was built for. asof is when the scan ran,
    # which is a later timestamp (a scan at 02:02 on the 24th still describes the 23rd's close),
    # so it is only a fallback for old files that do not carry session_date.
    raw = doc.get('session_date') or doc.get('asof')
    if not raw:
        raise SystemExit('SCREENER_NO_DATE: screener.json carries neither session_date nor asof')
    if isinstance(raw, str) and len(raw) >= 10:
        return raw[:10]
    raise SystemExit('SCREENER_BAD_DATE: cannot read a session date from %r' % (raw,))


def load_panel(path):
    op = gzip.open if path.endswith('.gz') else open
    df = pd.read_csv(op(path, 'rt'))
    df['date'] = pd.to_datetime(df['date'])
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(description='Rebuild filters.json and filters-shortlist.json for one session.')
    ap.add_argument('--screener', required=True)
    ap.add_argument('--panel', default='/tmp/panel.csv.gz')
    ap.add_argument('--out-filters', default='filters.json')
    ap.add_argument('--out-shortlist', default='filters-shortlist.json')
    ap.add_argument('--catalogue', default='', help='existing filters.json to copy the graded catalogue from')
    ap.add_argument('--panel-commit', default='', help='repo commit the panel was built from, recorded in both outputs')
    a = ap.parse_args(argv)

    scr = json.load(open(a.screener, encoding='utf-8'))
    sess = session_date_from_screener(scr)
    df = load_panel(a.panel)
    panel_last = df['date'].max().strftime('%Y-%m-%d')
    if panel_last != sess:
        raise SystemExit('SESSION_MISMATCH: screener is %s, panel ends %s - refusing to write a shortlist '
                         'measured on a different session' % (sess, panel_last))

    # provenance: every published figure carries the panel it was measured on
    panel_sha = hashlib.sha256(open(a.panel, 'rb').read()).hexdigest() if os.path.exists(a.panel) else ''
    provenance = {'file': os.path.basename(a.panel), 'sha256': panel_sha,
                  'commit': a.panel_commit, 'last_session': panel_last}

    W = {k: df.pivot(index='date', columns='ticker', values=k).sort_index()
         for k in ('open', 'high', 'low', 'close', 'volume')}
    o, h, l, c, v = W['open'], W['high'], W['low'], W['close'], W['volume']
    f, w, breakout, selective, triple = build_rules(o, h, l, c, v)

    # Liquidity: the definition the published numbers were measured with - turnover at or
    # above the name's own 20-session median, and a close of at least 2 EGP.
    # NOTE: scripts/MEASURE.md describes the harness's definition instead (turnover at or
    # above that session's cross-sectional median). The two disagree (55 vs 87 names on
    # 2026-12-22); this script reproduces the published file, so it uses the former.
    turn = c * v
    turn_med20 = turn.rolling(20, min_periods=10).median()
    liq = (turn.iloc[-1] >= turn_med20.iloc[-1]) & (c.iloc[-1] >= 2.0) & (v.iloc[-1] > 0)
    warn = None
    for k, m in w.items():
        row = m.iloc[-1] & liq
        warn = row if warn is None else (warn | row)
    warn = warn.fillna(False).astype(bool)

    # The catalogue is a fixed research result, embedded so the page can never show grades from
    # an older measurement by accident. --catalogue is an explicit override, not the normal path.
    cat = json.load(open(a.catalogue, encoding='utf-8'))['catalogue'] if a.catalogue and os.path.exists(a.catalogue) else CATALOGUE
    weight = {row['id']: row.get('ex5', 0.0) for row in cat}
    label = {row['id']: row.get('name_ar', row['id']) for row in cat}
    label.update({'oneil_breakout': "اختراق أونيل (فوليوم 1.5× وإغلاق في أعلى 25%)"})
    rev = {v: k for k, v in label.items()}
    def names_ar(ids):
        return [label.get(k, k) for k in ids]
    def score(item):
        return sum(weight.get(rev.get(w, w), 0.0) for w in item['why'])
    names = [t for t in c.columns if liq.get(t, False)]
    s1, s2, excluded = [], [], []
    for t in names:
        brk = [k for k in ('oneil_breakout',) if bool(f[k].iloc[-1].get(t, False))]
        acc = bool(f['inst_accum'].iloc[-1].get(t, False))
        sel = [k for k in ('near_52w_high_5', 'bb_above_upper', 'three_white', 'psar_flip_up', 'two_day_follow', 'strong_vol_gainer')
               if bool(f[k].iloc[-1].get(t, False))]
        wn = [k for k in w if bool(w[k].iloc[-1].get(t, False))]
        if (brk or sel) and wn:
            excluded.append({'ticker': t, 'why': ' · '.join(WARNING_LABELS.get(k, k) for k in wn)})
        elif brk:
            s1.append({'ticker': t, 'why': names_ar(brk), 'also': names_ar(sel),
                       'strong_combo': bool(triple.iloc[-1].get(t, False)), 'inst_accum': acc})
        elif sel:
            s2.append({'ticker': t, 'why': names_ar(sel), 'strong_combo': bool(triple.iloc[-1].get(t, False)),
                       'inst_accum': acc})
    # Order inside each section: the combo badge first, then the sum of the measured
    # 5-session excess of the filters the name passed (the ordering the published file used).
    s1.sort(key=lambda s: (not s['strong_combo'], -score(s), s['ticker']))
    s2.sort(key=lambda s: (not s['strong_combo'], -score(s), s['ticker']))
    combo = [s['ticker'] for s in s1 + s2 if s['strong_combo']]

    counts = {}
    for row in cat:
        # the grade is a function of the row's own figure, never a separate opinion: a row whose
        # stored grade disagrees with MEASURE.md's table is a bug, so it stops the run.
        want = grade_of(row['ex5_raw'], row['n5'])
        if row['grade'] != want:
            raise SystemExit('GRADE_MISMATCH: %s carries %r but its own measured ex5 %.4f grades %r'
                             % (row['id'], row['grade'], row['ex5_raw'], want))
        row['visible'] = row['grade'] in VISIBLE_GRADES
        counts[row['grade']] = counts.get(row['grade'], 0) + 1
    n_vis = sum(1 for row in cat if row['visible'])
    filters_doc = {'asof': sess, 'panel': provenance, 'measured_rules': 112,
                   'shown': n_vis, 'in_data': len(cat), 'counts': counts,
                   'visible_rule': ' · '.join(VISIBLE_GRADES),
                   'note': 'بنعرض %d من %d — الباقي درجته أقل من جيد' % (n_vis, len(cat)),
                   'method': METHOD, 'hidden': HIDDEN, 'catalogue': cat}

    short_doc = {
        'asof': sess,
        'panel': provenance,
        'note': 'سيولة — دوران ≥ وسيط السهم نفسه لـ20 جلسة وإغلاق ≥ 2 جنيه (%d من %d في الجلسة)' % (len(names), len(c.columns)),
        'section1': {'title': 'اختراق مؤكد',
                     'rule': "معيار أونيل: إغلاق فوق أعلى 20 جلسة + فوليوم ≥ 1.5× متوسط 50 جلسة + الإغلاق في أعلى 25% من مدى الشمعة؛ ومن غير أي تحذير",
                     'note': 'القسم كامل (بعد التحذيرات الـ13): +1.37 نقطة في 5 جلسات (t 10.71 · 5,501 إشارة) · نصف أول +1.73 · نصف تاني +1.00',
                     'stocks': s1},
        'section2': {'title': 'مرشحين',
                     'rule': 'at least one selective filter (<=10% of names) and no warning',
                     'evidence': 'مقبول: +0.22 نقطة في 5 جلسات · t 9.89 على تعريف السيولة الحالي',
                     'stocks': s2},
        'excluded_by_warnings': excluded,
        'inst_accum': {'rule': 'فوليوم ≥ 2× متوسط 50 جلسة والإغلاق في أعلى 25% من مدى الشمعة',
                       'badge': 'تجميع مؤسسي',
                       'note': 'القاعدة لوحدها: +0.48 نقطة في 5 جلسات (t 6.9 · 13,657 إشارة)',
                       'tickers': [s['ticker'] for s in s1 + s2 if s.get('inst_accum')]},
        'strong_combo': {'rule': 'قناة 55 + جفاف فوليوم ثم صعود + داخل 5% من أعلى 52 أسبوع',
                         'badge': 'تركيبة قوية',
                         'line_under_list': 'التركيبة التلاتية: اختُبرت على نص السنين اللي مش دخل في اختيارها: +2.54 · t 6.38 · 920 إشارة',
                         'walk_forward': {'selected_on': '2007-2016', 'tested_on': '2017-2026', 'ex5': 2.54, 't': 6.38,
                                          'n': 920, 'rank_in_test_half': '1 من 113'},
                         'tickers': combo},
    }

    tmp_f = a.out_filters + '.tmp'
    tmp_s = a.out_shortlist + '.tmp'
    json.dump(filters_doc, open(tmp_f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(short_doc, open(tmp_s, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp_f, a.out_filters)
    os.replace(tmp_s, a.out_shortlist)
    print('filters: %s | asof %s | catalogue %d rows | counts %s' % (a.out_filters, sess, len(cat), counts))
    print('shortlist: %s | liquid %d/%d | section1 %d | section2 %d | excluded %d | combo %s | inst_accum %s'
          % (a.out_shortlist, len(names), len(c.columns), len(s1), len(s2), len(excluded), combo,
             short_doc['inst_accum']['tickers']))


if __name__ == '__main__':
    main()
