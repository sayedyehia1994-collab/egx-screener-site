"""pattern-rules.py - classic chart patterns as computable rules for the EGX harness.

Every rule follows the scripts/MEASURE.md contract: o,h,l,c,v are 1-D numpy arrays
for ONE ticker, oldest first; the function returns a boolean array that is True on
the session where the pattern's own trigger fires (the neckline / boundary close).
The harness then enters at the next session's open.

Shared machinery
  * swing pivots: a bar is a pivot high when its high is the strict maximum of the
    K=3 bars on each side, and it is only used from bar i+K onward (the bar that
    confirms it). Pivots alternate high/low after merging.
  * tolerances are ATR-relative where a price equality is required (two bottoms at
    "the same" level), because EGX names differ by an order of magnitude in price.
  * no lookahead: every anchor a rule uses is confirmed at or before the trigger bar.
"""
import numpy as np

K = 3
ATR_N = 14
_cache = {}

try:
    from numpy.lib.stride_tricks import sliding_window_view as _swv
except Exception:                                        # pragma: no cover
    _swv = None


def _atr(h, l, c, n=ATR_N):
    N = len(c)
    tr = np.empty(N)
    tr[0] = h[0] - l[0]
    if N > 1:
        tr[1:] = np.maximum(h[1:] - l[1:], np.maximum(np.abs(h[1:] - c[:-1]), np.abs(l[1:] - c[:-1])))
    out = np.full(N, np.nan)
    if N >= n:
        cs = np.concatenate(([0.0], np.cumsum(tr)))
        out[n - 1:] = (cs[n:] - cs[:-n]) / n
    return out


def _pivots(h, l, k=K):
    """Indices of strict pivot highs and pivot lows, K bars each side."""
    N = len(h)
    ph, pl = [], []
    if N < 2 * k + 1:
        return ph, pl
    if _swv is not None:
        Wh = _swv(h, 2 * k + 1)
        Wl = _swv(l, 2 * k + 1)
        mid_h = Wh[:, k]
        mid_l = Wl[:, k]
        ismax = (Wh.max(axis=1) == mid_h) & ((Wh == mid_h[:, None]).sum(axis=1) == 1)
        ismin = (Wl.min(axis=1) == mid_l) & ((Wl == mid_l[:, None]).sum(axis=1) == 1)
        ph = list(np.nonzero(ismax)[0] + k)
        pl = list(np.nonzero(ismin)[0] + k)
    else:                                                # pragma: no cover
        for i in range(k, N - k):
            seg = h[i - k:i + k + 1]
            if seg.max() == h[i] and (seg == h[i]).sum() == 1:
                ph.append(i)
            seg = l[i - k:i + k + 1]
            if seg.min() == l[i] and (seg == l[i]).sum() == 1:
                pl.append(i)
    return ph, pl


def _merge(ph, pl, h, l):
    """One alternating pivot sequence: (index, price, +1 high / -1 low)."""
    marks = [(i, float(h[i]), 1) for i in ph] + [(i, float(l[i]), -1) for i in pl]
    marks.sort()
    out = []
    for i, p, s in marks:
        if out and out[-1][2] == s:
            if (s == 1 and p >= out[-1][1]) or (s == -1 and p <= out[-1][1]):
                out[-1] = (i, p, s)
        else:
            out.append((i, p, s))
    return out


def _ctx(o, h, l, c, v):
    key = (len(c), float(o[0]), float(c[-1]), float(h.max()), float(v.sum() % 1e9))
    e = _cache.get(key)
    if e is not None:
        return e
    ph, pl = _pivots(h, l)
    ctx = dict(o=o, h=h, l=l, c=c, v=v, n=len(c), atr=_atr(h, l, c), piv=_merge(ph, pl, h, l), ph=ph, pl=pl)
    ctx['keep'] = (o, h, l, c, v)
    if len(_cache) > 600:
        _cache.clear()
    _cache[key] = ctx
    return ctx


def _cross_up(c, level, s, e):
    """First bar j in [s, e) where close crosses from at-or-below level to above it."""
    N = len(c)
    e = min(e, N)
    j = max(1, s)
    while j < e:
        if c[j] > level and c[j - 1] <= level:
            return j
        j += 1
    return -1


def _cross_line(c, i0, p0, slope, s, e):
    """First bar j in [s, e) closing above the line p0 + slope*(j-i0)."""
    N = len(c)
    e = min(e, N)
    j = max(1, s)
    while j < e:
        lv = p0 + slope * (j - i0)
        lv_prev = p0 + slope * (j - 1 - i0)
        if c[j] > lv and c[j - 1] <= lv_prev:
            return j
        j += 1
    return -1


def _tol(x, i, p, mult=1.2, floor=0.04):
    a = x['atr'][i]
    if not np.isfinite(a) or a <= 0:
        a = p * 0.02
    return max(floor, mult * a / p)


def _prior_downtrend(c, i, bars=40, drop=-0.05):
    if i < bars:
        return False
    return c[i] / c[i - bars] - 1.0 <= drop


def _prior_uptrend(c, i, bars=40, rise=0.05):
    if i < bars:
        return False
    return c[i] / c[i - bars] - 1.0 >= rise


def hs_bottom(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool); P = x['piv']
    for t in range(4, len(P)):
        w = P[t - 4:t + 1]
        if [q[2] for q in w] != [-1, 1, -1, 1, -1]:
            continue
        (i1, p1, _), (i2, p2, _), (i3, p3, _), (i4, p4, _), (i5, p5, _) = w
        if not (20 <= i5 - i1 <= 180):
            continue
        if i2 - i1 < 3 or i3 - i2 < 3 or i4 - i3 < 3 or i5 - i4 < 3:
            continue
        if not (p3 < p1 and p3 < p5):
            continue
        if abs(p1 - p5) / p1 > _tol(x, i5, p1, 1.5, 0.06):
            continue
        if abs(p2 - p4) / max(p2, p4) > 0.12:
            continue
        if not _prior_downtrend(c, i1):
            continue
        if (min(p2, p4) - p3) / min(p2, p4) < 0.05:
            continue
        level = max(p2, p4)
        j = _cross_up(c, level, i5 + K, i5 + K + 15)
        if j > 0:
            out[j] = True
    return out


def hs_bottom_vol(o, h, l, c, v):
    """Same geometry; the neckline break must come on volume >= 1.5x its 20-session mean."""
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool); P = x['piv']
    for t in range(4, len(P)):
        w = P[t - 4:t + 1]
        if [q[2] for q in w] != [-1, 1, -1, 1, -1]:
            continue
        (i1, p1, _), (i2, p2, _), (i3, p3, _), (i4, p4, _), (i5, p5, _) = w
        if not (20 <= i5 - i1 <= 180):
            continue
        if not (p3 < p1 and p3 < p5):
            continue
        if abs(p1 - p5) / p1 > _tol(x, i5, p1, 1.5, 0.06):
            continue
        if abs(p2 - p4) / max(p2, p4) > 0.12 or not _prior_downtrend(c, i1):
            continue
        if (min(p2, p4) - p3) / min(p2, p4) < 0.05:
            continue
        level = max(p2, p4)
        j = _cross_up(c, level, i5 + K, i5 + K + 15)
        if j > 20:
            base = v[j - 20:j].mean()
            if base > 0 and v[j] >= 1.5 * base:
                out[j] = True
    return out


def double_bottom(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool); P = x['piv']
    for t in range(2, len(P)):
        w = P[t - 2:t + 1]
        if [q[2] for q in w] != [-1, 1, -1]:
            continue
        (i1, p1, _), (i2, p2, _), (i3, p3, _) = w
        if not (12 <= i3 - i1 <= 180):
            continue
        if i2 - i1 < 3 or i3 - i2 < 3:
            continue
        if abs(p1 - p3) / p1 > _tol(x, i3, p1, 1.5, 0.04):
            continue
        if p3 < p1 * 0.97:
            continue
        if (p2 - min(p1, p3)) / p2 < 0.05:
            continue
        if not _prior_downtrend(c, i1):
            continue
        j = _cross_up(c, p2, i3 + K, i3 + K + 15)
        if j > 0:
            out[j] = True
    return out


def double_bottom_vol(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool); P = x['piv']
    for t in range(2, len(P)):
        w = P[t - 2:t + 1]
        if [q[2] for q in w] != [-1, 1, -1]:
            continue
        (i1, p1, _), (i2, p2, _), (i3, p3, _) = w
        if not (12 <= i3 - i1 <= 180) or i2 - i1 < 3 or i3 - i2 < 3:
            continue
        if abs(p1 - p3) / p1 > _tol(x, i3, p1, 1.5, 0.04) or p3 < p1 * 0.97:
            continue
        if (p2 - min(p1, p3)) / p2 < 0.05 or not _prior_downtrend(c, i1):
            continue
        j = _cross_up(c, p2, i3 + K, i3 + K + 15)
        if j > 20:
            base = v[j - 20:j].mean()
            if base > 0 and v[j] >= 1.5 * base:
                out[j] = True
    return out


def triple_bottom(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool); P = x['piv']
    for t in range(4, len(P)):
        w = P[t - 4:t + 1]
        if [q[2] for q in w] != [-1, 1, -1, 1, -1]:
            continue
        (i1, p1, _), (i2, p2, _), (i3, p3, _), (i4, p4, _), (i5, p5, _) = w
        if not (20 <= i5 - i1 <= 200):
            continue
        lows = (p1, p3, p5)
        tol = _tol(x, i5, min(lows), 2.0, 0.05)
        if (max(lows) - min(lows)) / min(lows) > tol:
            continue
        if abs(p2 - p4) / max(p2, p4) > 0.10:
            continue
        if not _prior_downtrend(c, i1):
            continue
        if (min(p2, p4) - min(lows)) / min(p2, p4) < 0.05:
            continue
        j = _cross_up(c, max(p2, p4), i5 + K, i5 + K + 15)
        if j > 0:
            out[j] = True
    return out


def rounding_bottom(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for i in x['pl']:
        if i < 32 or i + 30 >= n:
            continue
        seg = c[i - 30:i + 31]
        xx = np.arange(seg.size, dtype=float)
        try:
            a2, a1, a0 = np.polyfit(xx, seg, 2)
        except Exception:
            continue
        if a2 <= 0:
            continue
        vertex = -a1 / (2 * a2)
        if not (10 <= vertex <= 50):
            continue
        bot = a0 + a1 * vertex + a2 * vertex * vertex
        left = seg[:6].max(); right = seg[-6:].max()
        if left <= 0 or right <= 0:
            continue
        depth = (min(left, right) - bot) / min(left, right)
        if not (0.08 <= depth <= 0.45):
            continue
        if right < left * 0.90:
            continue
        fit = a0 + a1 * xx + a2 * xx * xx
        if np.sqrt(((seg - fit) ** 2).mean()) > 0.6 * (min(left, right) - bot):
            continue
        level = max(left, right)
        j = _cross_up(c, level, i + 28, i + 45)
        if j > 0:
            out[j] = True
    return out


def _two_lines(x, t):
    P = x['piv']
    hs = []; ls = []
    for q in P[max(0, t - 5):t + 1]:
        (hs if q[2] == 1 else ls).append(q)
    if len(hs) < 2 or len(ls) < 2:
        return None
    (ih1, ph1, _), (ih2, ph2, _) = hs[-2], hs[-1]
    (il1, pl1, _), (il2, pl2, _) = ls[-2], ls[-1]
    if ih1 == ih2 or il1 == il2:
        return None
    return ih1, ph1, ih2, ph2, il1, pl1, il2, pl2


def falling_wedge(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for t in range(3, len(x['piv'])):
        g = _two_lines(x, t)
        if not g:
            continue
        ih1, ph1, ih2, ph2, il1, pl1, il2, pl2 = g
        span = max(ih2, il2) - min(ih1, il1)
        if not (10 <= span <= 150) or ih2 <= ih1 or il2 <= il1:
            continue
        sh = (ph2 - ph1) / (ih2 - ih1)
        sl = (pl2 - pl1) / (il2 - il1)
        if sh >= 0 or sl >= 0:
            continue
        iend = max(ih2, il2)
        istart = max(ih1, il1)
        h_start = (ph1 + sh * (istart - ih1)) - (pl1 + sl * (istart - il1))
        h_now = (ph1 + sh * (iend - ih1)) - (pl1 + sl * (iend - il1))
        if h_now <= 0 or h_start / h_now < 1.5:
            continue
        j = _cross_line(c, ih1, ph1, sh, iend + K, iend + K + 20)
        if j > 0:
            out[j] = True
    return out


def sym_triangle(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for t in range(3, len(x['piv'])):
        g = _two_lines(x, t)
        if not g:
            continue
        ih1, ph1, ih2, ph2, il1, pl1, il2, pl2 = g
        span = max(ih2, il2) - min(ih1, il1)
        if not (10 <= span <= 150) or ih2 <= ih1 or il2 <= il1:
            continue
        sh = (ph2 - ph1) / (ih2 - ih1)
        sl = (pl2 - pl1) / (il2 - il1)
        if sh >= 0 or sl <= 0:
            continue
        iend = max(ih2, il2)
        istart = max(ih1, il1)
        h_start = (ph1 + sh * (istart - ih1)) - (pl1 + sl * (istart - il1))
        h_now = (ph1 + sh * (iend - ih1)) - (pl1 + sl * (iend - il1))
        if h_now <= 0 or h_start / h_now < 1.4:
            continue
        j = _cross_line(c, ih1, ph1, sh, iend + K, iend + K + 20)
        if j > 0:
            out[j] = True
    return out


def asc_triangle(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for t in range(3, len(x['piv'])):
        g = _two_lines(x, t)
        if not g:
            continue
        ih1, ph1, ih2, ph2, il1, pl1, il2, pl2 = g
        span = max(ih2, il2) - min(ih1, il1)
        if not (10 <= span <= 150) or il2 <= il1:
            continue
        if abs(ph2 - ph1) / ph1 > 0.03:
            continue
        level = max(ph1, ph2)
        iend = max(ih2, il2)
        j = _cross_up(c, level, iend + K, iend + K + 20)
        if j > 0:
            out[j] = True
    return out


def rectangle(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for t in range(3, len(x['piv'])):
        g = _two_lines(x, t)
        if not g:
            continue
        ih1, ph1, ih2, ph2, il1, pl1, il2, pl2 = g
        span = max(ih2, il2) - min(ih1, il1)
        if not (10 <= span <= 150):
            continue
        if abs(ph2 - ph1) / ph1 > 0.04 or abs(pl2 - pl1) / pl1 > 0.04:
            continue
        level = max(ph1, ph2)
        height = (level - min(pl1, pl2)) / level
        if not (0.04 <= height <= 0.60):
            continue
        iend = max(ih2, il2)
        j = _cross_up(c, level, iend + K, iend + K + 20)
        if j > 0:
            out[j] = True
    return out


def broadening(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for t in range(3, len(x['piv'])):
        g = _two_lines(x, t)
        if not g:
            continue
        ih1, ph1, ih2, ph2, il1, pl1, il2, pl2 = g
        span = max(ih2, il2) - min(ih1, il1)
        if not (10 <= span <= 200) or ih2 <= ih1 or il2 <= il1:
            continue
        sh = (ph2 - ph1) / (ih2 - ih1)
        sl = (pl2 - pl1) / (il2 - il1)
        if sh <= 0 or sl >= 0:
            continue
        iend = max(ih2, il2)
        j = _cross_line(c, ih1, ph1, sh, iend + K, iend + K + 20)
        if j > 0:
            out[j] = True
    return out


def _pole_flag(x, min_pole, pole_bars, max_flag, min_flag, max_retrace, converging=False):
    n = x['n']; out = np.zeros(n, bool)
    h = x['h']; l = x['l']; c = x['c']
    for p in x['ph']:
        if p < pole_bars + 2 or p >= n - 4:
            continue
        base = l[max(0, p - pole_bars):p + 1]
        if base.size < 5:
            continue
        lo = base.min()
        if lo <= 0:
            continue
        top = h[p]
        if top / lo - 1.0 < min_pole:
            continue
        hi = top
        for j in range(p + 1, min(n, p + max_flag + 2)):
            if j - p >= min_flag:
                seg_low = l[p + 1:j].min()
                retr = (top - seg_low) / (top - lo)
                ok = retr <= max_retrace
                if converging and j - p >= 5:
                    first = h[p + 1:p + 4].max() - l[p + 1:p + 4].min()
                    last = h[j - 3:j].max() - l[j - 3:j].min()
                    ok = ok and last <= 0.6 * first
                if ok and c[j] > hi:
                    out[j] = True
                    break
            if h[j] > hi:
                hi = h[j]
    return out


def bull_flag(o, h, l, c, v):
    return _pole_flag(_ctx(o, h, l, c, v), 0.10, 20, 25, 4, 0.45)


def high_tight_flag(o, h, l, c, v):
    return _pole_flag(_ctx(o, h, l, c, v), 0.50, 20, 15, 3, 0.25)


def bull_pennant(o, h, l, c, v):
    return _pole_flag(_ctx(o, h, l, c, v), 0.10, 20, 20, 5, 0.45, converging=True)


def cup_handle(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for r in x['ph']:
        if r < 45 or r + 4 >= n:
            continue
        rim = c[r]
        if rim <= 0:
            continue
        picked = None
        for W in (40, 60, 80, 100):
            if r - W < 5:
                continue
            seg = c[r - W:r + 1]
            bi = int(np.argmin(seg))
            if not (0.25 * W <= bi <= 0.75 * W):
                continue
            depth = (rim - seg.min()) / rim
            if not (0.10 <= depth <= 0.40):
                continue
            left = c[r - W:r - W + max(5, W // 6)].max()
            if left < rim * 0.90:
                continue
            flat = float(((seg - seg.min()) <= depth * rim / 3.0).mean())
            if flat < 0.15:
                continue
            picked = (W, depth)
            break
        if not picked:
            continue
        W, depth = picked
        for HL in range(3, 16):
            if r + HL >= n:
                break
            hs = l[r + 1:r + HL + 1]
            if hs.size < HL:
                break
            if (rim - hs.min()) / (depth * rim) > 0.5:
                break
            if hs.min() < rim * (1.0 - depth * 0.5):
                break
            j = _cross_up(c, rim, r + HL, r + HL + 8)
            if j > 0:
                out[j] = True
                break
    return out


def v_bottom(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for i in x['pl']:
        if i < 12 or i + K + 6 >= n:
            continue
        if c[i] / c[i - 10:i].max() - 1.0 > -0.08:
            continue
        j = _cross_up(c, h[i - 2:i + 1].max(), i + K, i + K + 6)
        if j > 0:
            out[j] = True
    return out


def pipe_bottom(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for i in range(2, n - 6):
        if c[i] / c[i - 1] - 1.0 > -0.04 or c[i - 1] / c[i - 2] - 1.0 > -0.04:
            continue
        if abs(l[i] - l[i - 1]) / l[i] > 0.02:
            continue
        level = max(o[i - 1], o[i])
        j = _cross_up(c, level, i + 1, i + 6)
        if j > 0:
            out[j] = True
    return out


def tower_bottom(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for b in range(4, n - 6):
        if not (c[b - 1] < c[b - 2] < c[b - 3]):
            continue
        if c[b - 1] / c[b - 4] - 1.0 > -0.06:
            continue
        for L in range(3, 11):
            if b + L >= n:
                break
            seg_h = h[b:b + L]; seg_l = l[b:b + L]
            if (seg_h.max() - seg_l.min()) / seg_l.min() > 0.05:
                break
            j = _cross_up(c, seg_h.max(), b + L, b + L + 4)
            if j > 0:
                out[j] = True
                break
    return out


def island_reversal_bottom(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool)
    for g in range(2, n - 5):
        if h[g] >= l[g - 1] * 0.98:
            continue
        for L in range(3, 11):
            k = g + L - 1
            if k + 1 >= n:
                break
            if l[k + 1] <= h[k] * 1.02:
                continue
            if h[g:k + 1].max() >= l[g - 1]:
                continue
            out[k + 1] = True
            break
    return out


def adam_eve_bottom(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool); P = x['piv']
    for t in range(2, len(P)):
        w = P[t - 2:t + 1]
        if [q[2] for q in w] != [-1, 1, -1]:
            continue
        (i1, p1, _), (i2, p2, _), (i3, p3, _) = w
        if not (12 <= i3 - i1 <= 180):
            continue
        if abs(p1 - p3) / p1 > _tol(x, i3, p1, 1.5, 0.04) or p3 < p1 * 0.97:
            continue
        if (p2 - min(p1, p3)) / p2 < 0.05 or not _prior_downtrend(c, i1):
            continue
        w1 = int((l[max(0, i1 - 15):i1 + 16] <= p1 * 1.03).sum())
        w2 = int((l[max(0, i3 - 15):i3 + 16] <= p3 * 1.03).sum())
        if not ((w1 <= 3 and w2 >= 5) or (w2 <= 3 and w1 >= 5)):
            continue
        j = _cross_up(c, p2, i3 + K, i3 + K + 15)
        if j > 0:
            out[j] = True
    return out


def bump_run_bottom(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool); P = x['piv']
    for t in range(2, len(P)):
        w = P[t - 2:t + 1]
        if [q[2] for q in w] != [1, -1, 1]:
            continue
        (i1, p1, _), (i2, p2, _), (i3, p3, _) = w
        if not (12 <= i3 - i1 <= 120):
            continue
        if c[i1] / c[max(0, i1 - 40)] - 1.0 > -0.05:
            continue
        if p2 / p1 - 1.0 > -0.12:
            continue
        if p3 < p1 * 0.9:
            continue
        j = _cross_up(c, p1, i3 + K, i3 + K + 15)
        if j > 0:
            out[j] = True
    return out


def abcd_bull(o, h, l, c, v):
    x = _ctx(o, h, l, c, v); n = x['n']; out = np.zeros(n, bool); P = x['piv']
    for t in range(2, len(P)):
        w = P[t - 2:t + 1]
        if [q[2] for q in w] != [-1, 1, -1]:
            continue
        (i1, p1, _), (i2, p2, _), (i3, p3, _) = w
        ab = p2 - p1
        if ab <= 0 or not (8 <= i3 - i1 <= 150):
            continue
        retr = (p2 - p3) / ab
        if not (0.382 <= retr <= 0.886):
            continue
        if (p3 - p1) / ab < -0.1:
            continue
        j = _cross_up(c, p2, i3 + K, i3 + K + 15)
        if j > 0:
            out[j] = True
    return out


EVENTS = {
    'hs_bottom': hs_bottom,
    'hs_bottom_vol': hs_bottom_vol,
    'double_bottom': double_bottom,
    'double_bottom_vol': double_bottom_vol,
    'triple_bottom': triple_bottom,
    'rounding_bottom': rounding_bottom,
    'falling_wedge': falling_wedge,
    'sym_triangle': sym_triangle,
    'asc_triangle': asc_triangle,
    'rectangle': rectangle,
    'broadening': broadening,
    'bull_flag': bull_flag,
    'high_tight_flag': high_tight_flag,
    'bull_pennant': bull_pennant,
    'cup_handle': cup_handle,
    'v_bottom': v_bottom,
    'pipe_bottom': pipe_bottom,
    'tower_bottom': tower_bottom,
    'island_reversal_bottom': island_reversal_bottom,
    'adam_eve_bottom': adam_eve_bottom,
    'bump_run_bottom': bump_run_bottom,
    'abcd_bull': abcd_bull,
}
