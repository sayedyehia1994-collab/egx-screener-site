#!/usr/bin/env python3
"""rules_w1_src22.py - worker 1, batch 22: ported from the published Pine source."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from rules_w1_src import _atr, _pivhigh, _pivlow


def _react_points(ratio):
    return 35 if ratio >= 0.5 else 20 if ratio >= 0.3 else 10 if ratio >= 0.1 else 0


def src_vjHyz1vV(o, h, l, c, v):
    """vjHyz1vV L50-58,310-345,368-410: pivot highs become resistance zones and pivot lows
    support zones (pivLen 5), each with a half width of 0.25 ATR; a later pivot joins the
    nearest same-side zone within half an ATR and pulls its centre to the running mean of
    its pivots. A touch is price entering the zone; five bars later the bounce is scored
    (35/20/10 points at 0.5/0.3/0.1 ATR). Score = min(touches,5)x8 + mean reaction points +
    recency (25/15/5/0 by age), and a zone expires after 100 bars without a touch. The long
    event is a bounce off a support zone scoring at least 70 (close above the upper edge,
    up candle, close in the upper half) or a break through a resistance zone scoring 70
    (close through it on a 50% body)."""
    m = len(c)
    a = _atr(h, l, c, 14)
    ph = _pivhigh(h, 5)
    pl = _pivlow(l, 5)
    zones = []          # dict: side(1 res,-1 sup), centre, half, touches, react_sum, react_n, last_touch, broken, pend
    out = np.zeros(m, dtype=bool)
    jh = jl = 0
    for i in range(20, m):
        if not np.isfinite(a[i]) or a[i] <= 0:
            continue
        newpiv = []
        while jh < len(ph) and ph[jh][0] <= i:
            newpiv.append((1, ph[jh][2], ph[jh][1])); jh += 1
        while jl < len(pl) and pl[jl][0] <= i:
            newpiv.append((-1, pl[jl][2], pl[jl][1])); jl += 1
        for side, price, pbar in newpiv:
            best = None
            bestd = 0.5 * a[i]
            for z in zones:
                if z['side'] == side and not z['broken'] and i - z['last_touch'] <= 100:
                    d = abs(z['centre'] - price)
                    if d <= bestd:
                        best, bestd = z, d
            if best is None:
                z = {'side': side, 'sum': price, 'n': 1, 'centre': price, 'half': 0.25 * a[i],
                     'touches': 1, 'react_sum': 0, 'react_n': 0, 'last_touch': pbar,
                     'broken': False, 'pend': None}
                zones.append(z)
            else:
                best['sum'] += price
                best['n'] += 1
                best['centre'] = best['sum'] / best['n']
                best['half'] = 0.25 * a[i]
                best['touches'] += 1
                best['last_touch'] = max(best['last_touch'], pbar)
        # reaction bookkeeping
        for z in zones:
            p = z['pend']
            if p is not None:
                if z['side'] == -1:
                    p['best'] = max(p['best'], h[i] - p['ref'])
                else:
                    p['best'] = max(p['best'], p['ref'] - l[i])
                if i - p['bar'] >= 5:
                    z['react_sum'] += _react_points(p['best'] / a[i]) if a[i] > 0 else 0
                    z['react_n'] += 1
                    z['pend'] = None
        # entry
        rng = h[i] - l[i]
        big_body = rng > 0 and abs(c[i] - o[i]) >= 0.5 * rng
        upper_half = rng > 0 and c[i] >= l[i] + 0.5 * rng
        fired = False
        for z in zones:
            if z['broken'] or i - z['last_touch'] > 100:
                continue
            age = i - z['last_touch']
            rec = 25 if age <= 20 else 15 if age <= 50 else 5 if age <= 100 else 0
            score = min(z['touches'], 5) * 8 + (round(z['react_sum'] / z['react_n']) if z['react_n'] else 0) + rec
            hi_e = z['centre'] + z['half']
            lo_e = z['centre'] - z['half']
            # a touch is price entering the zone, whatever the score: it feeds the score
            if z['pend'] is None and l[i] <= hi_e and c[i] >= lo_e:
                z['pend'] = {'bar': i, 'ref': hi_e, 'best': 0.0}
                z['last_touch'] = i
            if score < 70:
                continue
            if z['side'] == -1:
                bounce = l[i] <= hi_e and c[i] > hi_e and c[i] > o[i] and upper_half
                if bounce:
                    fired = True
                    z['pend'] = {'bar': i, 'ref': hi_e, 'best': 0.0}
                    z['last_touch'] = i
                    break
            else:
                brk = c[i] > hi_e and c[i - 1] <= hi_e and c[i] > o[i] and big_body
                if brk:
                    fired = True
                    z['broken'] = True
                    break
        if fired:
            out[i] = True
        zones = [z for z in zones if i - z['last_touch'] <= 100 and not z['broken']][-40:]
    return out


EVENTS = {'vjHyz1vV': src_vjHyz1vV}
NOTES = {'vjHyz1vV': 'من الكود: مناطق دعم/مقاومة من السوينج بنصف عرض 0.25 ATR، تقييم 0-100 (لمسات + قوة الارتداد + الحداثة)، والحدث ارتداد أو كسر لمنطقة بتقييم ≥70'}
