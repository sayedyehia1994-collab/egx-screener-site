#!/usr/bin/env python3
"""rules_w1_fix144.py - correction of row 144 (2fWLVhrL), re-derived from source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np


def src_2fWLVhrL(o, h, l, c, v):
    """2fWLVhrL L13-46,105-175 with the script's own defaults: source hlc3, value window 50,
    zone width 1.0 volume-weighted sd, flow window 20, initiative edge 15%, volume split
    "Close Location", balance state enabled. The trend state turns bullish on
    netInitiative >= 0.15 with the close above the prior zone centre, and returns to
    balance when the close is back inside the zone and responsive volume exceeds
    initiative volume; the event is the bar the state turns bullish."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    src = (h + l + c) / 3.0
    valueLen, flowLen = 50, 20
    wv = np.maximum(v, 0.0)
    centre = np.full(m, np.nan)
    upper = np.full(m, np.nan)
    lower = np.full(m, np.nan)
    for i in range(valueLen - 1, m):
        w = wv[i - valueLen + 1:i + 1]
        px = src[i - valueLen + 1:i + 1]
        tot = w.sum()
        if tot > 0:
            cen = (px * w).sum() / tot
            var = (px * px * w).sum() / tot - cen * cen
            dev = np.sqrt(max(var, 0.0))
        else:
            cen, dev = px.mean(), px.std()
        centre[i] = cen
        upper[i] = cen + 1.0 * dev
        lower[i] = cen - 1.0 * dev
    rng = np.where((h - l) > 0, h - l, np.nan)
    with np.errstate(all='ignore'):
        buy_share = np.where(np.isfinite(rng), (c - l) / rng, 0.5)
    state = 0
    for i in range(valueLen + flowLen, m):
        if not (np.isfinite(upper[i - 1]) and np.isfinite(centre[i - 1])):
            continue
        ib = isell = rb = rsell = 0.0
        for k in range(i - flowLen + 1, i + 1):
            up_k = upper[k - 1] if np.isfinite(upper[k - 1]) else np.nan
            lo_k = lower[k - 1] if np.isfinite(lower[k - 1]) else np.nan
            if not np.isfinite(up_k):
                continue
            if c[k] > up_k:
                ib += wv[k] * buy_share[k]
                rsell += wv[k] * (1.0 - buy_share[k])
            elif c[k] < lo_k:
                isell += wv[k] * (1.0 - buy_share[k])
                rb += wv[k] * buy_share[k]
        flow_vol = wv[i - flowLen + 1:i + 1].sum()
        if flow_vol <= 0:
            continue
        net = (ib - isell) / flow_vol
        inside = c[i] <= upper[i - 1] and c[i] >= lower[i - 1]
        prev_state = state
        if net >= 0.15 and c[i] > centre[i - 1]:
            state = 1
        elif net <= -0.15 and c[i] < centre[i - 1]:
            state = -1
        elif state != 0 and inside and (rb + rsell) > (ib + isell):
            state = 0
        if state == 1 and prev_state != 1:
            out[i] = True
    return out


EVENTS = {'2fWLVhrL': src_2fWLVhrL}
NOTES = {'2fWLVhrL': 'من الكود: مصدر hlc3، حجم مبادرة ≥15% مع إغلاق فوق مركز المنطقة، مع رجوع الحالة للتوازن عندما يعود السعر داخل المنطقة ويغلب الحجم الاستجابي'}
