"""ind-batch1.py - the first ten indicators of the missing-41 list, as computable rules.

Every rule follows scripts/MEASURE.md: o,h,l,c,v are 1-D numpy arrays for ONE ticker,
oldest first; the function returns a boolean array that is True on the session where the
rule's own entry trigger fires. The harness enters at the next session's open and measures
the excess over that session's liquid universe after 5 and 20 sessions.

Each rule is the standard textbook definition, stated next to it. All are long-side
triggers: a cross up. Where the classic indicator is used the other way round as well
(a cross down), the mirrored rule is a separate row, not folded in here.
"""
import numpy as np


def _sma(x, n):
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        cs = np.concatenate(([0.0], np.cumsum(np.nan_to_num(x))))
        out[n - 1:] = (cs[n:] - cs[:-n]) / n
    return out


def _ema(x, n):
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    k = 2.0 / (n + 1.0)
    out[n - 1] = np.nanmean(x[:n])
    for i in range(n, len(x)):
        out[i] = x[i] * k + out[i - 1] * (1 - k)
    return out


def _cross_up(a, b):
    out = np.zeros(len(a), dtype=bool)
    for i in range(1, len(a)):
        if np.isnan(a[i]) or np.isnan(b[i]) or np.isnan(a[i - 1]) or np.isnan(b[i - 1]):
            continue
        out[i] = (a[i] > b[i]) and (a[i - 1] <= b[i - 1])
    return out


def _rolling_max(x, n):
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        out[n - 1:] = np.array([x[i - n + 1:i + 1].max() for i in range(n - 1, len(x))])
    return out


def _rolling_min(x, n):
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        out[n - 1:] = np.array([x[i - n + 1:i + 1].min() for i in range(n - 1, len(x))])
    return out


# ---- 1. MACD(12,26,9): the MACD line crosses above its 9-session signal line.
def macd_cross_up(o, h, l, c, v):
    line = _ema(c, 12) - _ema(c, 26)
    sig = _ema(np.nan_to_num(line, nan=0.0), 9)
    sig[:25] = np.nan
    return _cross_up(line, sig)


# ---- 2. Stochastic(14,3,3): slow %K crosses above %D with %K below 20.
def stoch_cross_up(o, h, l, c, v):
    hh = _rolling_max(h, 14); ll = _rolling_min(l, 14)
    rng = hh - ll
    with np.errstate(all='ignore'):
        raw = np.where(rng > 0, 100.0 * (c - ll) / rng, np.nan)
    k = _sma(raw, 3)
    d = _sma(k, 3)
    cu = _cross_up(k, d)
    out = np.zeros(len(c), dtype=bool)
    for i in range(len(c)):
        out[i] = cu[i] and not np.isnan(k[i]) and k[i] < 20
    return out


# ---- 3. OBV: on-balance volume crosses above its own 20-session average.
def obv_cross_up(o, h, l, c, v):
    obv = np.zeros(len(c))
    for i in range(1, len(c)):
        s = 1 if c[i] > c[i - 1] else (-1 if c[i] < c[i - 1] else 0)
        obv[i] = obv[i - 1] + s * v[i]
    return _cross_up(obv, _sma(obv, 20))


# ---- 4. Chaikin Money Flow(20): crosses above zero.
def cmf_cross_up(o, h, l, c, v):
    rng = h - l
    with np.errstate(all='ignore'):
        mfm = np.where(rng > 0, ((c - l) - (h - c)) / rng, 0.0)
    mfv = mfm * v
    n = 20
    cmf = np.full(len(c), np.nan)
    if len(c) >= n:
        cs_mfv = np.concatenate(([0.0], np.cumsum(mfv)))
        cs_v = np.concatenate(([0.0], np.cumsum(v)))
        for i in range(n - 1, len(c)):
            den = cs_v[i + 1] - cs_v[i + 1 - n]
            cmf[i] = (cs_mfv[i + 1] - cs_mfv[i + 1 - n]) / den if den > 0 else np.nan
    zero = np.zeros(len(c))
    return _cross_up(cmf, zero)


# ---- 5. KAMA(10,2,30): the close crosses above the adaptive average.
def kama_cross_up(o, h, l, c, v):
    n, fast, slow = 10, 2.0, 30.0
    out = np.full(len(c), np.nan)
    if len(c) <= n:
        return np.zeros(len(c), dtype=bool)
    out[n - 1] = c[:n].mean()
    for i in range(n, len(c)):
        ch = abs(c[i] - c[i - n])
        vol = np.abs(np.diff(c[i - n:i + 1])).sum()
        er = ch / vol if vol > 0 else 0.0
        sc = (er * (fast / (fast + 1) - slow / (slow + 1)) + slow / (slow + 1)) ** 2
        out[i] = out[i - 1] + sc * (c[i] - out[i - 1])
    return _cross_up(c, out)


# ---- 6. Williams %R(14): crosses up through -80.
def williams_r_cross_up(o, h, l, c, v):
    hh = _rolling_max(h, 14); ll = _rolling_min(l, 14)
    rng = hh - ll
    with np.errstate(all='ignore'):
        wr = np.where(rng > 0, -100.0 * (hh - c) / rng, np.nan)
    lim = np.full(len(c), -80.0)
    return _cross_up(wr, lim)


# ---- 7. Rate of Change(12): crosses above zero.
def roc_cross_up(o, h, l, c, v):
    roc = np.full(len(c), np.nan)
    roc[12:] = 100.0 * (c[12:] / c[:-12] - 1.0)
    return _cross_up(roc, np.zeros(len(c)))


# ---- 8. PPO(12,26,9): the PPO line crosses above its signal line.
def ppo_cross_up(o, h, l, c, v):
    e12 = _ema(c, 12); e26 = _ema(c, 26)
    with np.errstate(all='ignore'):
        ppo = np.where(e26 > 0, 100.0 * (e12 - e26) / e26, np.nan)
    sig = _ema(np.nan_to_num(ppo, nan=0.0), 9)
    sig[:25] = np.nan
    return _cross_up(ppo, sig)


# ---- 9. Awesome Oscillator(5,34): crosses above zero.
def ao_cross_up(o, h, l, c, v):
    med = (h + l) / 2.0
    ao = _sma(med, 5) - _sma(med, 34)
    return _cross_up(ao, np.zeros(len(c)))


# ---- 10. Chande Momentum Oscillator(14): crosses above zero.
def cmo_cross_up(o, h, l, c, v):
    d = np.diff(c, prepend=c[0])
    up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    n = 14
    cmo = np.full(len(c), np.nan)
    for i in range(n, len(c)):
        su = up[i - n + 1:i + 1].sum(); sd = dn[i - n + 1:i + 1].sum()
        cmo[i] = 100.0 * (su - sd) / (su + sd) if (su + sd) > 0 else np.nan
    return _cross_up(cmo, np.zeros(len(c)))


EVENTS = {
    'macd_cross_up': macd_cross_up,
    'stoch_cross_up': stoch_cross_up,
    'obv_cross_up': obv_cross_up,
    'cmf_cross_up': cmf_cross_up,
    'kama_cross_up': kama_cross_up,
    'williams_r_cross_up': williams_r_cross_up,
    'roc_cross_up': roc_cross_up,
    'ppo_cross_up': ppo_cross_up,
    'ao_cross_up': ao_cross_up,
    'cmo_cross_up': cmo_cross_up,
}
