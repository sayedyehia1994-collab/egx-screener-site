#!/usr/bin/env python3
"""Regenerate the page's derived data files from the corrected daily panel.

Usage:
  python3 scripts/refresh-signals.py --panel panel.csv[.gz] [--results indicator-results.csv] [--out .]

Panel format (required): a CSV with a header row and exactly these columns:
  ticker,date,open,high,low,close,volume
  - date is YYYY-MM-DD
  - one row per ticker per session, any order
  - prices in EGP, corporate actions already repaired
  - volume is a share count
The file may be gzipped; the .gz suffix is detected.

Outputs (all in --out, default the repo root):
  signals.json      value-area breakout, bearish divergence, Ichimoku direction, CCI(20) and
                    SuperTrend(10,4) direction + trailing stop, per ticker
  indicators.json   the eight indicator cards: tested figures + the picks for the latest session,
                    plus the market-state reading (Choppiness below 38 with close above SMA50)
  ohlc.json         last 250 daily bars of every ticker (d,o,h,l,c,v), for the candle chart

Blank cells in indicator-results.csv mean the measurement was not supplied for that cell; they
are never filled by estimate. The CCI / Choppiness / SuperTrend rows were added 2026-12-22 from
the measured results supplied by the research document, so only the cells that document states
carry a number.

Determinism: the same panel always produces the same bytes. No wall-clock timestamp is
written; every file is stamped with the session date of its last bar (`asof`).

Staleness guard: if a file already exists and its `asof` is newer than the panel's last
session, the script refuses to write and exits with status 2.
"""
import argparse, csv, gzip, json, os, sys
from collections import defaultdict
import numpy as np
from run_failure import record_failure

def die(msg, code=2):
    print('refresh-signals: '+msg, file=sys.stderr); sys.exit(code)

def open_maybe_gz(path):
    return gzip.open(path,'rt') if path.endswith('.gz') else open(path,'r')

def load_panel(path):
    need={'ticker','date','open','high','low','close','volume'}
    P=defaultdict(list)
    with open_maybe_gz(path) as f:
        rd=csv.DictReader(f)
        if not need.issubset(set(rd.fieldnames or [])):
            die('panel is missing columns: '+', '.join(sorted(need-set(rd.fieldnames or []))))
        for r in rd:
            P[r['ticker']].append((r['date'],float(r['open']),float(r['high']),float(r['low']),float(r['close']),float(r['volume'] or 0)))
    if not P: die('panel has no rows')
    for t in P: P[t].sort(key=lambda x:x[0])
    return P

# ---------- indicator maths (lifted verbatim from the generator that produced the shipped files) ----------
def rsi(c, n=14):
    d = np.diff(c); up = np.where(d > 0, d, 0.0); dn = np.where(d < 0, -d, 0.0)
    au = np.zeros(len(c)); ad = np.zeros(len(c))
    if len(c) <= n: return np.full(len(c), np.nan)
    au[n] = up[:n].mean(); ad[n] = dn[:n].mean()
    for i in range(n + 1, len(c)):
        au[i] = (au[i-1]*(n-1) + up[i-1]) / n
        ad[i] = (ad[i-1]*(n-1) + dn[i-1]) / n
    out = np.full(len(c), np.nan)
    with np.errstate(divide='ignore', invalid='ignore'):
        out[n:] = 100 - 100 / (1 + au[n:] / np.where(ad[n:] == 0, np.nan, ad[n:]))
    return out

def ema(x, n):
    k = 2 / (n + 1); out = np.full(len(x), np.nan)
    if len(x) == 0: return out
    out[0] = x[0]
    for i in range(1, len(x)): out[i] = x[i]*k + out[i-1]*(1-k)
    return out

def macd_line(c):
    return ema(c, 12) - ema(c, 26)

def stoch_k(h, l, c, n=14, s=3):
    k = np.full(len(c), np.nan)
    for i in range(n, len(c)):
        hh = h[i-n+1:i+1].max(); ll = l[i-n+1:i+1].min()
        k[i] = 100 * (c[i] - ll) / (hh - ll) if hh > ll else np.nan
    out = np.full(len(c), np.nan)
    for i in range(s, len(c)):
        w = k[i-s+1:i+1]
        if not np.isnan(w).any(): out[i] = w.mean()
    return out

def obv(c, v):
    out = np.zeros(len(c))
    for i in range(1, len(c)):
        out[i] = out[i-1] + (v[i] if c[i] > c[i-1] else (-v[i] if c[i] < c[i-1] else 0))
    return out

def cmf(h, l, c, v, n=20):
    mfm = np.zeros(len(c))
    for i in range(len(c)):
        rng = h[i] - l[i]
        mfm[i] = ((c[i] - l[i]) - (h[i] - c[i])) / rng if rng > 0 else 0.0
    mfv = mfm * v
    out = np.full(len(c), np.nan)
    for i in range(n - 1, len(c)):
        sv = v[i-n+1:i+1].sum()
        if sv > 0: out[i] = mfv[i-n+1:i+1].sum() / sv
    return out

def sma(x, n):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)): out[i] = x[i-n+1:i+1].mean()
    return out

def cci20(h, l, c, n=20):
    """Commodity Channel Index on the typical price."""
    tp = (h + l + c) / 3.0
    out = np.full(len(c), np.nan)
    for i in range(n - 1, len(c)):
        w = tp[i-n+1:i+1]; ma = w.mean(); md = np.abs(w - ma).mean()
        if md > 0: out[i] = (tp[i] - ma) / (0.015 * md)
    return out

def chop14(h, l, c, n=14):
    """Choppiness index: 100 means pure chop, 0 a straight trend."""
    L = len(c)
    tr1 = np.zeros(L); tr1[0] = h[0] - l[0]
    for i in range(1, L):
        tr1[i] = max(h[i] - l[i], abs(h[i] - c[i-1]), abs(l[i] - c[i-1]))
    out = np.full(L, np.nan)
    for i in range(n - 1, L):
        s = tr1[i-n+1:i+1].sum(); rng = h[i-n+1:i+1].max() - l[i-n+1:i+1].min()
        if rng > 0 and s > 0: out[i] = 100 * np.log10(s / rng) / np.log10(n)
    return out

def supertrend(h, l, c, n=10, mult=4.0):
    """SuperTrend direction (+1/-1) and the stop level it implies."""
    tr = np.zeros(len(c)); tr[0] = h[0] - l[0]
    for i in range(1, len(c)):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i-1]), abs(l[i] - c[i-1]))
    atr = np.full(len(c), np.nan)
    if len(c) > n:
        atr[n] = tr[1:n+1].mean()
        for i in range(n + 1, len(c)): atr[i] = (atr[i-1] * (n - 1) + tr[i]) / n
    L = len(c)
    fu = np.full(L, np.nan); fl = np.full(L, np.nan); st = np.full(L, np.nan); dr = np.zeros(L, int)
    for i in range(L):
        if np.isnan(atr[i]): continue
        hl2 = (h[i] + l[i]) / 2.0; bu = hl2 + mult * atr[i]; bl = hl2 - mult * atr[i]
        if i == 0 or np.isnan(fu[i-1]):
            fu[i] = bu; fl[i] = bl; dr[i] = 1 if c[i] > hl2 else -1
            st[i] = fl[i] if dr[i] > 0 else fu[i]; continue
        fu[i] = bu if (bu < fu[i-1] or c[i-1] > fu[i-1]) else fu[i-1]
        fl[i] = bl if (bl > fl[i-1] or c[i-1] < fl[i-1]) else fl[i-1]
        dr[i] = (-1 if c[i] < fl[i] else 1) if dr[i-1] > 0 else (1 if c[i] > fu[i] else -1)
        st[i] = fl[i] if dr[i] > 0 else fu[i]
    return dr, st

def kama(x, n=10, fast=2, slow=30):
    out = np.full(len(x), np.nan)
    if len(x) < n + 1: return out
    out[n] = x[n]
    for i in range(n + 1, len(x)):
        change = abs(x[i] - x[i-n]); vol = np.abs(np.diff(x[i-n:i+1])).sum()
        er = change / vol if vol > 0 else 0
        sc = (er * (2/(fast+1) - 2/(slow+1)) + 2/(slow+1)) ** 2
        out[i] = out[i-1] + sc * (x[i] - out[i-1])
    return out

def psar(h, l, c, af0=0.02, afmax=0.2):
    n = len(c); ps = np.zeros(n); trend = np.ones(n)
    if n < 3: return ps, trend
    bull = True; af = af0; ep = h[0]; ps[0] = l[0]
    for i in range(1, n):
        prev = ps[i-1]
        if bull:
            ps[i] = prev + af * (ep - prev)
            ps[i] = min(ps[i], l[i-1], l[i-2] if i >= 2 else l[i-1])
            if l[i] < ps[i]:
                bull = False; ps[i] = ep; ep = l[i]; af = af0
            else:
                if h[i] > ep: ep = h[i]; af = min(afmax, af + af0)
        else:
            ps[i] = prev + af * (ep - prev)
            ps[i] = max(ps[i], h[i-1], h[i-2] if i >= 2 else h[i-1])
            if h[i] > ps[i]:
                bull = True; ps[i] = ep; ep = h[i]; af = af0
            else:
                if l[i] < ep: ep = l[i]; af = min(afmax, af + af0)
        trend[i] = 1 if bull else -1
    return ps, trend

def shockwave_now(h, l, c, v):
    """The published Shockwave rule at the last bar: a 3-bar move of at least 2.5x its own
    50-bar average, volume at least 1.5x its 20-bar average, close above the shock line
    (KAMA(10) here) and above the 200-bar average, and up on the day."""
    n = len(c)
    if n < 210: return 0
    line = kama(c, 10); e200 = ema(c, 200)
    if np.isnan(line[-1]) or np.isnan(e200[-1]) or np.isnan(e200[-2]): return 0
    move3 = c[3:] - c[:-3]
    j = len(move3) - 1                      # the move ending at the last bar
    if j < 55: return 0
    norm = np.nanmean(np.abs(move3[max(0, j-50):j]))
    if not (norm > 0): return 0
    surprise = abs(move3[j]) / norm
    vol20 = v[n-20:n].mean()
    if surprise < 2.5 or vol20 <= 0 or v[-1] < 1.5 * vol20: return 0
    if c[-1] > line[-1] and c[-1] > e200[-1] and c[-1] > c[-2]: return 1
    return 0

def value_area_high(h, l, c, v, bars=150, bins=50, coverage=0.70):
    """Return the upper edge of the 70% value area of the volume profile over the
    trailing `bars` bars, plus the point of control."""
    if len(c) < bars: return None, None
    hh = h[-bars:].max(); ll = l[-bars:].min()
    if not (hh > ll): return None, None
    edges = np.linspace(ll, hh, bins + 1)
    prof = np.zeros(bins)
    tp = (h[-bars:] + l[-bars:] + c[-bars:]) / 3.0
    idx = np.clip(np.digitize(tp, edges) - 1, 0, bins - 1)
    for k, vv in zip(idx, v[-bars:]): prof[k] += vv
    tot = prof.sum()
    if tot <= 0: return None, None
    poc = int(prof.argmax())
    lo = hi = poc; acc = prof[poc]
    while acc < coverage * tot and (lo > 0 or hi < bins - 1):
        left = prof[lo-1] if lo > 0 else -1
        right = prof[hi+1] if hi < bins - 1 else -1
        if right >= left: hi += 1; acc += prof[hi]
        else: lo -= 1; acc += prof[lo]
    return float(edges[hi+1]), float((edges[poc] + edges[poc+1]) / 2)

def confirmed_swings(h, l, width=50):
    """last confirmed swing high/low at each bar: a pivot at j is known at j+width."""
    n = len(h); sh = np.full(n, np.nan); sl = np.full(n, np.nan)
    for i in range(n):
        j = i - width
        if j - width < 0: continue
        # most recent pivot high at or before j
        for k in range(j, width - 1, -1):
            if h[k] == h[k-width:k+width+1].max():
                sh[i] = h[k]; break
        for k in range(j, width - 1, -1):
            if l[k] == l[k-width:k+width+1].min():
                sl[i] = l[k]; break
    return sh, sl

def bearish_divergences(c, osc, h, pivot=5, lookback=(5, 60)):
    """Return the bar index where each bearish divergence becomes knowable (pivot+5)."""
    n = len(c); hits = []
    ph = []
    for j in range(pivot, n - pivot):
        if h[j] == h[j-pivot:j+pivot+1].max(): ph.append(j)
    for a, b in zip(ph[:-1], ph[1:]):
        if b - a < lookback[0] or b - a > lookback[1]: continue
        if not (h[b] > h[a]): continue
        if np.isnan(osc[a]) or np.isnan(osc[b]): continue
        if osc[b] < osc[a]: hits.append(b + pivot)
    return hits

# ---------- per-ticker computation ----------
def spike_offenders(P, window=200, move=0.90):
    """Names whose last `window` bars contain a single-bar spike that the next bar
    reverses by at least `move` in the other direction. Those are data faults, not
    market moves, and any flag computed on a window containing one is meaningless."""
    bad=[]
    for t in sorted(P):
        # This guard needs a complete `window` of returns, which takes window+1 bars.
        # Newer listings can still be scored with min_bars, but they do not have a full
        # spike-check window. Skip them here instead of indexing before the series starts.
        rows=P[t]
        if len(rows) < window + 1:
            continue
        window_rows=rows[-window-1:]
        c=[x[4] for x in window_rows]
        for i in range(1,len(c)-1):
            if c[i-1]<=0 or c[i]<=0: continue
            r1=c[i]/c[i-1]-1; r2=c[i+1]/c[i]-1
            if abs(r1)>=move and r2*r1<0 and abs(r2)>=move:
                bad.append((t, window_rows[i][0], round(r1*100,1), round(r2*100,1)))
                break
    return bad

def compute(P, min_bars=160, guard=0.40):
    dates=sorted({d for v in P.values() for d,_,_,_,_,_ in v})
    didx={d:i for i,d in enumerate(dates)}; last=len(dates)-1
    sig={}; va_hits=div_hits=0; skipped=[]
    # session liquidity gate: turnover at or above the session median and close at or above 2 EGP
    turn_by_date=defaultdict(list)
    for t in P:
        for d,o,hh,ll,cc,vv in P[t]: turn_by_date[d].append(cc*vv)
    med_turn={d:float(np.median(v)) for d,v in turn_by_date.items() if v}
    share=defaultdict(lambda:[0,0])   # date -> [names in the trend state, liquid names]
    for t in sorted(P):
        s=P[t]
        if len(s)<min_bars: continue
        c=np.array([x[4] for x in s]); h=np.array([x[2] for x in s]); l=np.array([x[3] for x in s]); v=np.array([x[5] for x in s])
        if didx[s[-1][0]]!=last: continue
        w=min(len(c),200)
        if np.abs(np.diff(c[-w:])/c[-w:-1]).max()>guard: skipped.append(t); continue
        hh20=h[-21:-1].max() if len(h)>21 else None
        vah,poc=value_area_high(h,l,c,v)
        va=bool(hh20 is not None and vah is not None and c[-1]>hh20 and c[-1]>vah)
        oscs=[rsi(c),macd_line(c),stoch_k(h,l,c),obv(c,v),cmf(h,l,c,v)]
        votes=defaultdict(int)
        for o in oscs:
            for kk in bearish_divergences(c,o,h): votes[kk]+=1
        conf=sorted(kk for kk,n in votes.items() if n>=3)
        div=bool(conf and (len(c)-1-conf[-1])<=10)
        div_bars=(len(c)-1-conf[-1]) if conf else None
        # ichimoku direction
        ik=None
        n=len(c)
        if n>=60:
            ten=(h[-9:].max()+l[-9:].min())/2; kij=(h[-26:].max()+l[-26:].min())/2
            sa=(ten+kij)/2; sb=(h[-52:].max()+l[-52:].min())/2
            top=max(sa,sb); bot=min(sa,sb)
            pos='above' if c[-1]>top else ('below' if c[-1]<bot else 'inside')
            tk='up' if ten>kij else 'down'
            cross=''
            for kk in range(1,6):
                j=n-1-kk
                if j<27: break
                t0=(h[j-8:j+1].max()+l[j-8:j+1].min())/2; k0=(h[j-25:j+1].max()+l[j-25:j+1].min())/2
                t1=(h[j-7:j+2].max()+l[j-7:j+2].min())/2; k1=(h[j-24:j+2].max()+l[j-24:j+2].min())/2
                if t0<=k0 and t1>k1: cross='up'; break
                if t0>=k0 and t1<k1: cross='down'; break
            state='up' if (pos=='above' and tk=='up') else ('down' if (pos=='below' and tk=='down') else 'flat')
            ik={'s':state,'pos':pos,'tk':tk,'x':cross}
        if va: va_hits+=1
        if div: div_hits+=1
        C20=cci20(h,l,c); st_dr,st_lv=supertrend(h,l,c)
        ch14=chop14(h,l,c); s50=sma(c,50)
        # market-state reading: Choppiness below 38 with the close above SMA50, counted over the
        # liquid names of each session (the last 300 sessions cover the trailing year)
        tail0=max(0,len(c)-300)
        for i in range(tail0,len(c)):
            if np.isnan(ch14[i]) or np.isnan(s50[i]): continue
            d=s[i][0]
            if c[i]*v[i] < med_turn.get(d,0) or c[i] < 2.0: continue
            share[d][1]+=1
            if ch14[i] < 38 and c[i] > s50[i]: share[d][0]+=1
        cci_last=None if np.isnan(C20[-1]) else round(float(C20[-1]),1)
        cci_cross=int(len(C20)>1 and not np.isnan(C20[-1]) and not np.isnan(C20[-2]) and C20[-2]<=100<C20[-1])
        st_block=None
        if not np.isnan(st_lv[-1]): st_block={'d':int(st_dr[-1]),'s':round(float(st_lv[-1]),2)}
        # the state is only read on names that pass the session's liquidity gate, so the card's
        # picks and the market-state count are the same population
        liq_now=bool(c[-1]*v[-1] >= med_turn.get(s[-1][0],0) and c[-1] >= 2.0)
        ch_now=int(liq_now and not np.isnan(ch14[-1]) and not np.isnan(s50[-1]) and ch14[-1]<38 and c[-1]>s50[-1])
        ps_lv,ps_tr=psar(h,l,c)
        psar_x=int(ps_tr[-1]==1 and ps_tr[-2]==-1 and c[-1]>ps_lv[-1])
        sw_now=shockwave_now(h,l,c,v)
        st_flip=int(len(st_dr)>1 and st_dr[-1]==1 and st_dr[-2]==-1)
        sig[t]={'va':int(va),'hh20':round(float(hh20),4) if hh20 is not None else None,
                'vah':round(float(vah),4) if vah is not None else None,'poc':round(float(poc),4) if poc is not None else None,
                'div':int(div),'divBars':div_bars,'cci':cci_last,'cciX':cci_cross,
                'st':st_block,'stX':st_flip,'ch':ch_now,'psarX':psar_x,'sw':sw_now}
        if ik: sig[t]['ik']=ik
    return dates, sig, va_hits, div_hits, skipped, market_state(share, dates)

def market_state(share, dates):
    """Share of the session's liquid names in the trend state (Choppiness < 38 and close above
    SMA50). The verdict compares today's share with the quartiles of the trailing 250 sessions:
    top quartile = trending, bottom quartile = chopping, in between = mixed."""
    ds=[d for d in dates if share.get(d) and share[d][1]>=20]
    if not ds: return None
    pct=[100.0*share[d][0]/share[d][1] for d in ds]
    tail=pct[-250:]; today=pct[-1]
    p25=float(np.percentile(tail,25)); p75=float(np.percentile(tail,75))
    state='trend' if today>=p75 else ('chop' if today<=p25 else 'mixed')
    return {'asof':ds[-1],'names':share[ds[-1]][1],'in_state':share[ds[-1]][0],
            'share':round(today,1),'p25':round(p25,1),'median':round(float(np.median(tail)),1),
            'p75':round(p75,1),'state':state,'trailing':len(tail),
            'series':[round(x,1) for x in pct[-20:]],
            'rule':('Choppiness(14) below 38 with the close above SMA50, counted on the liquid names of the '
                    'session (turnover at or above the session median, close at or above 2 EGP). trend = today in the '
                    'top quartile of the trailing 250 sessions, chop = bottom quartile, mixed = in between.')}

def ohlc_block(P, bars=250):
    out={}
    for t in sorted(P):
        w=P[t][-bars:]
        out[t]={'d':[x[0] for x in w],'o':[round(x[1],2) for x in w],'h':[round(x[2],2) for x in w],
                'l':[round(x[3],2) for x in w],'c':[round(x[4],2) for x in w],
                # volume rides along: the page already draws a volume panel when O.v is
                # there, and the probability model needs it as a feature
                'v':[int(round(x[5])) for x in w]}
    return out

def names_map(path):
    m={}
    if path and os.path.exists(path):
        with open_maybe_gz(path) as f:
            for r in csv.DictReader(f):
                if 'name' in r: m[r['ticker']]=r['name']
    return m

def load_results(path):
    rows=[]
    if path and os.path.exists(path):
        with open(path) as f:
            for r in csv.DictReader(f):
                rows.append(r)
    return rows


def patch_archive(dirpath, asof):
    """Record in the session archive which session its bar-derived votes now come from.

    The snapshot writes the session record without waiting for this refresh, so the
    record can name an older signals_asof. After a refresh the record is corrected in
    place: signals_asof becomes the session the votes were actually computed to, and
    signals_is_session says whether that is the record's own session. The asof is
    never assumed to equal the session date.
    """
    if not dirpath or not os.path.isdir(dirpath):
        print('archive: no directory at %s, skipped'%dirpath)
        return
    cands=sorted(f for f in os.listdir(dirpath) if len(f)==15 and f.endswith('.json') and f[4]=='-' and f[7]=='-')
    if not cands:
        print('archive: no session files in %s, skipped'%dirpath)
        return
    target = asof + '.json'
    if target not in cands:
        print('archive: no record for exact session %s, left prior sessions untouched' % asof)
        return
    path=os.path.join(dirpath,target)
    try:
        rec=json.load(open(path,encoding='utf-8'))
    except Exception as e:
        die('archive: cannot read %s (%s)'%(path,e), 4)
    session=rec.get('session_date') or target[:-5]
    is_session = (asof == session)
    cap=rec.setdefault('capture',{})
    if cap.get('refreshed_asof')==asof and cap.get('signals_asof')==asof:
        print('archive: %s already records signals_asof %s, left unchanged'%(target,asof))
        return
    now=__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(timespec='seconds')
    cap['signals_asof']=asof
    cap['signals_is_session']=is_session
    cap['refreshed_at']=now
    cap['refreshed_asof']=asof
    ref=rec.setdefault('reference_sources',{}).setdefault('signals',{})
    ref['file']='signals.json'
    ref['asof']=asof
    ref['is_session']=is_session
    ref['refreshed_at']=now
    tmp=path+'.tmp'
    with open(tmp,'w',encoding='utf-8') as f:
        json.dump(rec,f,ensure_ascii=False,indent=1)
        f.write('\n')
    os.replace(tmp,path)
    print('archive: %s signals_asof %s is_session %s'%(target,asof,is_session))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--results', default='scripts/indicator-results.csv')
    ap.add_argument('--names', default='')
    ap.add_argument('--out', default='.')
    ap.add_argument('--archive-dir', default='archive')
    a=ap.parse_args()

    P=load_panel(a.panel)
    # a name with an unusable bar is kept out of every vote rather than scored on a series
    # that jumps ten-fold (quarantine.json carries the reason and the evidence)
    try:
        _q=json.load(open(os.path.join(a.out,'quarantine.json'),encoding='utf-8'))
        for _t,_e in _q.items():
            if _t!='note' and isinstance(_e,dict) and _e.get('exclude'):
                P.pop(_t,None)
                print('quarantine: %s kept out of the votes (%s)'%(_t,_e.get('since')))
    except FileNotFoundError:
        pass
    bad=spike_offenders(P)
    if bad:
        for t,d,r1,r2 in bad[:10]: print('spike: %s %s %+.1f%% then %+.1f%%'%(t,d,r1,r2), file=sys.stderr)
        record_failure('Refresh the data files and correct the session record',
                       'PANEL_SPIKE_REJECTED',
                       'حارس جودة الشموع رفض البانل لوجود %d سهم عليه قفزة شمعة منفردة.' % len(bad),
                       {'ticker_count': len(bad)})
        die('panel rejected: %d name(s) carry a single-bar spike inside the last 200 bars'%len(bad), 3)
    dates,sig,va_hits,div_hits,skipped,mkt=compute(P)
    asof=dates[-1]

    def guard_write(fn, obj):
        p=os.path.join(a.out, fn)
        if os.path.exists(p):
            try:
                old=json.load(open(p))
                if old.get('asof') and old['asof']>asof:
                    die('%s is stamped %s, newer than the panel session %s — refusing to overwrite'%(fn, old['asof'], asof))
            except json.JSONDecodeError:
                pass
        with open(p,'w',encoding='utf-8') as f:
            json.dump(obj,f,ensure_ascii=False,separators=(',',':'))
        print('wrote %s (%d bytes)'%(p,os.path.getsize(p)))

    guard_write('signals.json', {'asof':asof,
        'rule':('VA breakout: close > 20-session high and > value-area high of the trailing 150-bar profile (70% of volume around the POC). '
                'Bearish divergence: 5-bar pivot, prior pivot 5-60 bars back, >=3 of RSI14/MACD/Stoch14,3/OBV/CMF20, anchored at pivot+5, fired if confirmed within 10 bars. '
                'Ichimoku direction: price vs cloud, Tenkan vs Kijun, and any cross in the last 5 sessions.'),
        'tickers':sig})

    guard_write('ohlc.json', {'asof':asof,'bars':250,'source':'corrected daily panel','tickers':ohlc_block(P)})

    # indicators: tested figures come from the results CSV, picks from this panel
    res=load_results(a.results)
    def fig(label):
        # the LAST row wins: a re-measurement of the same label on the same window supersedes
        # the earlier one instead of being shadowed by it.
        hit=None
        for r in res:
            if r.get('indicator')==label and r.get('window')=='20y': hit=r
        return hit
    nm=names_map(a.names)
    def picks(pred, why):
        out=[]
        for t in sorted(sig):
            if pred(sig[t]): out.append({'t':t,'n':nm.get(t,''),'why':why})
        return out
    va_f=fig('Volume Profile VAH cross + 20d high'); sw_f=fig('Shockwave up'); ik_f=fig('Ichimoku TK cross + above cloud')
    dv_f=fig('Bearish divergence (>=3 oscillators)'); ps_f=fig('Parabolic SAR flip long')
    cc_f=fig('CCI(20) above 100'); ch_f=fig('Choppiness < 38 + close > SMA50'); st_f=fig('SuperTrend(10,4) flip long')
    def f2(x):
        try: return round(float(x),2)
        except Exception: return None
    cards=[
      {'id':'va','name':'الاختراق مع منطقة القيمة','link':'https://www.tradingview.com/script/kIY0znXs-Volume-Profile-Fixed-Range/','builtin':False,
       'line1':'%+0.2f نقطة مئوية بعد 5 جلسات و%+0.2f بعد 20 جلسة، على عشرين سنة'%(f2(va_f['ex5']),f2(va_f['ex20'])),
       'line2':'%s إشارة في الاختبار · في الجلسة %d سهم'%(va_f['events'],len(picks(lambda v:v['va'],''))),
       'stats':{'ex5':f2(va_f['ex5']),'ex20':f2(va_f['ex20']),'events':int(va_f['events'])},
       'picks':picks(lambda v:v['va'],'الإغلاق فوق قمة 20 جلسة وفوق قمة منطقة القيمة')},
      {'id':'shockwave','name':'Shockwave [TradeIQ]','link':'https://www.tradingview.com/script/CyxUdqnp-Shockwave-TradeIQ/','builtin':False,
       'line1':'%+0.2f نقطة مئوية بعد 5 جلسات و%+0.2f بعد 20 جلسة، على عشرين سنة'%(f2(sw_f['ex5']),f2(sw_f['ex20'])),
       'line2':'مصدر السكربت مش منشور، فالرقم فوق لتطبيقنا لقواعده المنشورة، والخط المتكيّف مقرّب بـ KAMA(10). %s إشارة على العشرين سنة · في الجلسة %d سهم.'%(
           sw_f['events'],len(picks(lambda v:v.get('sw'),''))),
       'stats':{'ex5':f2(sw_f['ex5']),'ex20':f2(sw_f['ex20']),'events':int(sw_f['events'])},
       'picks':picks(lambda v:v.get('sw'),'شوكة صاعدة بفوليوم، والإغلاق فوق خط الشوكة وفوق متوسط 200')},
      {'id':'ichimoku','name':'Ichimoku TK cross فوق السحابة','link':None,'builtin':True,
       'line1':'%+0.2f نقطة مئوية بعد 5 جلسات و%+0.2f بعد 20 جلسة، على عشرين سنة'%(f2(ik_f['ex5']),f2(ik_f['ex20'])),
       'line2':'%s إشارة على العشرين سنة · في الجلسة %d سهم'%(ik_f['events'],len(picks(lambda v:v.get('ik',{}).get('s')=='up' and v.get('ik',{}).get('x')=='up',''))),
       'stats':{'ex5':f2(ik_f['ex5']),'ex20':f2(ik_f['ex20']),'events':int(ik_f['events'])},
       'picks':picks(lambda v:v.get('ik',{}).get('s')=='up' and v.get('ik',{}).get('x')=='up','تقاطع تينكان صاعد جديد والإغلاق فوق السحابة')},
      {'id':'div','name':'الدايفرجنس الهابط','link':'https://www.tradingview.com/script/n8AGnIZd-Divergence-for-Many-Indicators-v4/','builtin':False,
       'line1':'%+0.2f نقطة مئوية بعد 5 جلسات و%+0.2f بعد 20 جلسة، على عشرين سنة'%(f2(dv_f['ex5']),f2(dv_f['ex20'])),
       'line2':'الفترتين سالبين · للتحذير والخروج بس، مش للشراء · في الجلسة %d سهم'%len(picks(lambda v:v['div'],'')),
       'stats':{'ex5':f2(dv_f['ex5']),'ex20':f2(dv_f['ex20']),'events':int(dv_f['events'])},
       'picks':picks(lambda v:v['div'],'دايفرجنس هبوطي مؤكد على 3 مؤشرات أو أكتر')},
      {'id':'psar','name':'Parabolic SAR انقلاب لصعود','link':None,'builtin':True,
       'line1':'%+0.2f نقطة مئوية بعد 5 جلسات و%+0.2f بعد 20 جلسة، على عشرين سنة'%(f2(ps_f['ex5']),f2(ps_f['ex20'])),
       'line2':'%s إشارة على العشرين سنة · في الجلسة %d سهم'%(ps_f['events'],len(picks(lambda v:v.get('psarX'),''))),
       'stats':{'ex5':f2(ps_f['ex5']),'ex20':f2(ps_f['ex20']),'events':int(ps_f['events'])},
       'picks':picks(lambda v:v.get('psarX'),'انقلاب SAR لصعود: الإغلاق فوق SAR')},
    ]
    # the three added 2026-12-22: CCI, Choppiness (market state), SuperTrend
    cci_picks=picks(lambda v:v.get('cciX'),'CCI(20) عدّى 100 في الجلسة')
    st_picks=picks(lambda v:v.get('stX'),'')
    for q in st_picks:
        stv=(sig.get(q['t']) or {}).get('st') or {}
        q['why']='انقلاب لصعود · ستوب %.2f'%(stv.get('s') or 0)
    chop_picks=picks(lambda v:v.get('ch'),'تشوب تحت 38 والإغلاق فوق متوسط 50')
    cards+=[
      {'id':'cci','name':'زخم CCI(20) فوق 100 [دخول]','link':None,'builtin':True,
       'line1':'%+0.2f نقطة مئوية بعد 5 جلسات و%+0.2f بعد 20 جلسة، على عشرين سنة'%(f2(cc_f['ex5']),f2(cc_f['ex20'])),
       'line2':'{:,} إشارة في الاختبار · الفترتين موجبين · t 11.6 · في الجلسة {} سهم فوق 100، منهم {} عدّوه في الجلسة'.format(
           int(cc_f['events']),sum(1 for t in sig if (sig[t].get('cci') or 0)>100),len(cci_picks)),
       'stats':{'ex5':f2(cc_f['ex5']),'ex20':f2(cc_f['ex20']),'events':int(cc_f['events'])},
       'picks':cci_picks},
      {'id':'chop','name':'تشوبي بيلو 38 مع إغلاق فوق متوسط 50 [حالة سوق]','link':None,'builtin':True,
       'line1':'%+0.2f نقطة مئوية بعد 5 جلسات و%+0.2f بعد 20 جلسة، على عشرين سنة'%(f2(ch_f['ex5']),f2(ch_f['ex20'])),
       'line2':('مش إشارة دخول لسهم، دي قراءة لحالة السوق كلها · الفترتين موجبين (%+.2f و%+.2f) · في الجلسة %s'%(
           f2(ch_f['h1_5']),f2(ch_f['h2_5']),
           ('%d من %d سهم في الحالة'%(mkt['in_state'],mkt['names'])) if mkt else 'مفيش قراءة')),
       'stats':{'ex5':f2(ch_f['ex5']),'ex20':f2(ch_f['ex20']),'events':int(ch_f['events'])},'picks':chop_picks},
      {'id':'supertrend','name':'SuperTrend(10,4) انقلاب لصعود [دخول + ستوب متحرك]','link':None,'builtin':True,
       'line1':'%+0.2f نقطة مئوية بعد 5 جلسات و%+0.2f بعد 20 جلسة، على عشرين سنة'%(f2(st_f['ex5']),f2(st_f['ex20'])),
       'line2':'{:,} إشارة · الفترتين موجبين في الأفقين (5 و20) · المضاعف 4 مش 3، على 3 النص التاني أضعف وعلى 2 بيبقى صفر · في الجلسة {} انقلاب، و{} سهم في اتجاه صاعد والستوب بتاع كل واحد على كارت السهم'.format(
           int(st_f['events']),len(st_picks),sum(1 for t in sig if (sig.get(t,{}).get('st') or {}).get('d')==1)),
       'stats':{'ex5':f2(st_f['ex5']),'ex20':f2(st_f['ex20']),'events':int(st_f['events'])},'picks':st_picks},
    ]
    # ---- TradingView community indicators (added 2026-12-22) ----
    # Rules live in scripts/tv-indicators.py, figures in scripts/indicator-results.csv.
    # Everything here is our implementation of each script's published description, and
    # the card says so. Nothing is scored that could not be measured on our own history.
    import importlib.util as _ilu
    _spec=_ilu.spec_from_file_location('tvind',os.path.join(os.path.dirname(os.path.abspath(__file__)),'tv-indicators.py'))
    tv=_ilu.module_from_spec(_spec); _spec.loader.exec_module(tv)
    _turn=defaultdict(list)
    for t in P:
        for d,o,hh,ll,cc,vv in P[t]: _turn[d].append(cc*vv)
    _med={d:float(np.median(v)) for d,v in _turn.items() if v}
    def tv_last(fn, min_bars=220):
        out=[]
        for t in sorted(P):
            ss=P[t]
            if len(ss)<min_bars: continue
            o=np.array([x[1] for x in ss]);h=np.array([x[2] for x in ss]);l=np.array([x[3] for x in ss])
            c=np.array([x[4] for x in ss]);v=np.array([x[5] for x in ss])
            try: e=fn(o,h,l,c,v)
            except Exception: continue
            if len(e) and bool(e[-1]) and c[-1]*v[-1]>=_med.get(ss[-1][0],0) and c[-1]>=2.0:
                out.append({'t':t,'n':nm.get(t,''),'why':''})
        return out
    def tvfig(label):
        return fig(label) or {}
    # hit rate: the share of signals whose entry closed 2% or more above the signal's close
    # five sessions later, measured on the same panel with sessions as clusters
    # (scripts/indicator-hitrates.json, written 2026-12-24). It is a second measure of the
    # same rule, not a replacement for the excess return: one says how often, the other how much.
    _HIT={}
    try:
        _hp=os.path.join(os.path.dirname(os.path.abspath(__file__)),'indicator-hitrates.json')
        for _r in json.load(open(_hp,encoding='utf-8')).get('rows',[]):
            _HIT[_r['id']]=_r
    except Exception:
        _HIT={}
    def tvcard(cid, label, name, link, why, line2_extra='', picks_fn=None, min_bars=220, cat=None, hit_line1=False):
        r=tvfig(label)
        ev=r.get('events') or 0
        ex5=f2(r.get('ex5')); ex20=f2(r.get('ex20')); med=f2(r.get('med5')); hit=f2(r.get('hit5'))
        pk=tv_last(tv.EVENTS[label], min_bars) if picks_fn is None else picks_fn()
        for q in pk: q['why']=why
        line1='%+0.2f نقطة مئوية بعد 5 جلسات و%+0.2f بعد 20 جلسة، مقاسة على %s جلسة من %s'%(
            ex5 or 0.0, ex20 or 0.0, '{:,}'.format(int(r.get('sessions') or 0)), r.get('window_start') or '')
        # the hit rate is the number the user asks for by name, so the batch-2026-12-24 cards
        # carry it on the measured line itself, next to the excess return
        if hit_line1 and cat and _HIT.get(cat):
            _h1=_HIT[cat]
            line1+=' · نسبة النجاح %.1f%% (t %.1f)%s'%(
                _h1['hit']*100.0,_h1['t'],' · غير مؤكد' if abs(_h1['t'])<2 else '')
        line2=('{:,} إشارة في الاختبار · الوسيط {:+.2f} نقطة · {:.0f}% من الإشارات موجبة · في الجلسة {} سهم').format(
            int(ev), med or 0.0, (hit or 0)*100, len(pk))
        _h=_HIT.get(cat) if (cat and not hit_line1) else None
        if _h:
            line2+=' · نسبة نجاح +2%% في 5 جلسات %.1f%% (t %.1f)%s'%(
                _h['hit']*100.0,_h['t'],' · غير مؤكد' if abs(_h['t'])<2 else '')
        if line2_extra: line2+=' · '+line2_extra
        return {'id':cid,'name':name,'link':link,'builtin':False,'line1':line1,'line2':line2,
                'stats':{'ex5':ex5,'ex20':ex20,'events':int(ev)},'picks':pk}
    tv_cards=[
      tvcard('tvttp','Trend Target Probabilities','Trend Target Probabilities (Kaptain6)',
             'https://www.tradingview.com/script/hkaxq2BB-Trend-Target-Probabilities/',
             'انقلاب ترند صاعد، وستوب المذبذب تحت السعر'),
      tvcard('tvsr','Auto Multi-Timeframe S/R Zones','Auto MTF S/R Zones [Pineify]',
             'https://www.tradingview.com/script/f32tC1JZ-Auto-Multi-Timeframe-S-R-Zones-Pineify/',
             'الإغلاق كسر أقرب منطقة مقاومة لفوق'),
      tvcard('tvreg','Regime Switch Desk','Regime Switch Desk [AlgoNexta]',
             'https://www.tradingview.com/script/9x8zQNEz-Regime-Switch-Desk-Long-When-Calm-Flat-in-Stress-AlgoNexta/',
             'السوق رجع حالة هدوء، أو قمة 20 جلسة في حالة هدوء'),
      tvcard('tvsweep','Viprasol Quantum Market X-Ray','Viprasol Quantum Market X-Ray',
             'https://www.tradingview.com/script/u0igi8zn-Viprasol-Quantum-Market-X-Ray/',
             'سحب سيولة تحت قاع مؤكد ورجوع فوقه','الفترتين سالبين، فالكارت للتحذير مش للشراء'),
      tvcard('tvfollow','Candle Follow-Through Reality','Candle Follow-Through Reality [TWC]',
             'https://www.tradingview.com/script/kMkVYj2N-Candle-Follow-Through-Reality-TWC/',
             'شمعة صاعدة كبيرة (جسم أكبر من 1.5 ATR)'),
      tvcard('tvchan','Auto Trend Channels + HTF','Auto Trend Channels + HTF [AFD]',
             'https://www.tradingview.com/script/idjMKQIF-Auto-Trend-Channels-HTF-AFD/',
             'كسر سقف قناة القمم المؤكدة'),
      tvcard('tvehlers','Ehlers Filter Factory','Ehlers Filter Factory [Qx]',
             'https://www.tradingview.com/script/C4ukhG7B-Ehlers-Filter-Factory-Qx/',
             'فلتر Ehlers (SuperSmoother 20) لف فوق والسعر فوقه'),
      tvcard('tvsmooth','Smooth Move XL','Smooth Move XL',
             'https://www.tradingview.com/script/oRkidaBl-Smooth-Move-XL/',
             'كفاءة الحركة فوق 0.5 على صعود 20 جلسة'),
      tvcard('tvlevels','Automated Major Price Levels','Automated Major Price Levels',
             'https://www.tradingview.com/script/QacHr3zD-Automated-Major-Price-Levels-support-resistance-and-tests/',
             'الإغلاق فوق قمة الأسبوع اللي فات'),
      # ---- batch 2026-12-24: the four «ممتاز» rows of the catalogue, ported from their own
      # open Pine source (scripts/pine/<catalogue id>.pine) and re-measured on today's panel.
      # Their figures are ours, not the catalogue's: the catalogue carried an earlier, looser
      # build for three of the four, and the card shows the re-measured number.
      tvcard('freedom',"Freedom SMA's","Freedom SMA's",
             'https://www.tradingview.com/script/7iE4jpFE-Freedom-SMA-s/',
             'قمة 52 أسبوع فوق الأربع متوسطات والستوكاستيك الأسبوعي صاعد',
             line2_extra='الستوكاستيك على آخر أسبوع مقفول · على 20 جلسة الرقم أصغر بكتير، فالقوة في الأفق القصير',
             cat='7iE4jpFE', hit_line1=True),
      tvcard('abpf','Adaptive Breakout Pattern Filter','Adaptive Breakout Pattern Filter',
             'https://www.tradingview.com/script/rVl6bofO-Adaptive-Breakout-Pattern-Filter/',
             'كسر نطاق 20 جلسة بـ0.10 ATR وعدّى فلتر تشابه الأنماط',
             line2_extra='بفلتر ذاكرة الأنماط نفسه: أقل من نصف الكسور بيعدّيه',
             cat='rVl6bofO', hit_line1=True),
      tvcard('powerbar','Power Bar Finder','Power Bar Finder',
             'https://www.tradingview.com/script/i4LESAAL-Power-Bar-Finder/',
             'شمعة خضراء جسمها 3 أضعاف متوسط 50 جسم',
             cat='i4LESAAL', hit_line1=True),
      tvcard('smrm','Smart Money Reversal Matrix [Leo]','Smart Money Reversal Matrix [Leo]',
             'https://www.tradingview.com/script/93PGIvsh-Smart-Money-Reversal-Matrix-Leo/',
             'سحب سيولة تحت قاع سوينج أو CHOCH صاعد، بجسم 0.8 ATR وفوق EMA50',
             line2_extra='كسور البوس العادية مش إشارة في السكربت، فالإشارات نص اللي في الكتالوج',
             cat='93PGIvsh', hit_line1=True),
      # ---- batch 2 (2026-12-24): re-ported from the source; the old description-based build
      # is replaced. Only the two that cleared both gates are here.
      tvcard('momentum','MOMENTUM BREAKOUT PRO [Kelly carter]','MOMENTUM BREAKOUT PRO [Kelly carter]',
             'https://www.tradingview.com/script/jZDQicaJ-MOMENTUM-BREAKOUT-PRO-Kelly-carter/',
             'كسر قمة 20 جلسة فوق EMA20/50، RSI>55، +DI>-DI، ADX>=20 وفوليوم فوق المتوسط',
             cat='jZDQicaJ', hit_line1=True),
      tvcard('rvolbo','RVOL Breakout Candles','RVOL Breakout Candles',
             'https://www.tradingview.com/script/6CMpDeM5-RVOL-Breakout-Candles/',
             'كسر قمة 20 جلسة بشمعة خضراء وفوليوم 1.3 ضعف متوسطه',
             cat='6CMpDeM5', hit_line1=True),
      # the three the reference table cleared and whose source ports the repo already carried
      tvcard('slipstream','Slipstream Pressure Breakout','Slipstream | Pressure Breakout with Swing-Vector Trendlines',
             'https://www.tradingview.com/script/E88XeBrh-Slipstream-Pressure-Breakout-with-Swing-Vector-Trendlines/',
             'كسر سقف قناة الضغط والاتجاه صاعد',
             cat='E88XeBrh', hit_line1=True),
      tvcard('albert','ALBERT Market Structure Intelligence V6','ALBERT Market Structure Intelligence V6',
             'https://www.tradingview.com/script/o6ITfsST-ALBERT-Market-Structure-Intelligence-V6/',
             'كسر بنية سوق صاعد مع اتجاه ALBERT',
             cat='o6ITfsST', hit_line1=True),
      tvcard('ratchet','Channel Ratchet Desk','Channel Ratchet Desk: Breakout with a Ratchet Stop',
             'https://www.tradingview.com/script/FqxQvZI5-Channel-Ratchet-Desk-Breakout-with-a-Ratchet-Stop/',
             'كسر سقف قناة الدونشيان 20 والسقاطة بتحمي الدخول',
             cat='FqxQvZI5', hit_line1=True),
      tvcard('srscore','Support and Resistance Scorecard','Support and Resistance Scorecard [Quantum Algo]',
             'https://www.tradingview.com/script/X7Dohim0-Support-and-Resistance-Scorecard-Quantum-Algo-v1/',
             'إغلاق فوق منطقة مقاومة اتختبرت، والمنطقة بتنقلب دعم',
             cat='X7Dohim0', hit_line1=True),
    ]
    # the two that are descriptive: a measured statistic, no entry signal, no strength score
    mc=tvfig('Movement Cost Reality'); sl=tvfig('Stop Loss & Take Profit Hit Rates')
    tv_cards+=[
      {'id':'tvcost','name':'Movement Cost Reality [TWC]','builtin':False,
       'link':'https://www.tradingview.com/script/QS0AKjMf-Movement-Cost-Reality-TWC/',
       'line1':('مفيش إشارة دخول فيه، فمفيش رقم قوة: بيقيس حركة السعر مقابل تكلفة. عندنا %.1f%% من نوافذ 20 جلسة حركتها عدّت تكلفة 1.5%% ذهاب وعودة')%((f2(mc.get('share')) or 0)*100),
       'line2':('{:,} نافذة مقاسة على نفس اللوحة · الأرقام من إعدادنا لقواعده المنشورة').format(int(f2(mc.get('windows')) or 0)),
       'stats':None,'picks':[]},
      {'id':'tvsltp','name':'Stop Loss & Take Profit Hit Rates [Signal Pilot]','builtin':False,
       'link':'https://www.tradingview.com/script/Pz4wgt4P-Stop-Loss-Take-Profit-Hit-Rates-Signal-Pilot/',
       'line1':('مفيش إشارة دخول فيه، فمفيش رقم قوة: بيقيس خطته. من {:,} دخول عندنا: {:.1f}% وصل 1R قبل الستوب، {:.1f}% وصل 2R، {:.1f}% وصل 3R، و{:.1f}% ضرب الستوب').format(
           int(f2(sl.get('events')) or 0),(f2(sl.get('t1')) or 0)*100,(f2(sl.get('t2')) or 0)*100,(f2(sl.get('t3')) or 0)*100,(f2(sl.get('stopped')) or 0)*100),
       'line2':'الستوب عند المستوى اللي 90% من الدخولات الـ250 السابقة ما لمستهوش في 10 جلسات، والأهداف 1R/2R/3R',
       'stats':None,'picks':[]},
      {'id':'tvsteve','name':"Steve's Levels (15 دقيقة)",'builtin':False,
       'link':'https://www.tradingview.com/script/zPci9XyJ-Steve-s-Levels/',
       'line1':'قاعدته إغلاق شمعة 15 دقيقة فوق قمة اليوم اللي فات، فمحتاج شريط 15 دقيقة مش يومي',
       'line2':'المصدر بيدي 15 شهر من شموع 15 دقيقة، فالتسجيل بيبدأ من الجلسة الجاية والتاريخ ده بيطول مع كل جلسة',
       'stats':None,'picks':[]},
    ]
    # the three that cannot run here, named with the reason and no number
    for cid,nm_,link,why in [
      ('tveoc','EOC Timer','https://www.tradingview.com/script/JLzU7fqr-EOC-Timer/',
       'مؤقت عدّاد لآخر الشمعة، مفيش إشارة تتحسب'),
      ('tvrush','Rush Hour - Session Ranges & Asian Box [CUAT]','https://www.tradingview.com/script/mV9UJod8-Rush-Hour-Session-Ranges-Asian-Box-CUAT/',
       'صناديق جلسات آسيا ولندن ونيويورك، والبورصة المصرية جلسة واحدة 10:00-14:30 بتوقيت القاهرة'),
      ('tvny','NY Macro Status','https://www.tradingview.com/script/gRWud01E-NY-Macro-Status/',
       'نوافذ ماكرو نيويورك 20 دقيقة، دي ساعة سوق أمريكي مش مصري')]:
        tv_cards.append({'id':cid,'name':nm_,'link':link,'builtin':False,'line1':why,
                         'line2':'مش هيطلع له رقم، والسبب مكتوب فوق','stats':None,'picks':[]})
    cards=cards+tv_cards
    # the full TradingView catalogue (892 scripts) ships with the same file, so the tab
    # can list everything that exists while the measurements fill in behind it
    _cat=None
    _catp=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','indicators-catalogue.json')
    if os.path.exists(_catp):
        try:
            _cat=json.load(open(_catp,encoding='utf-8'))
        except Exception:
            _cat=None
    # ---- consensus: which stocks the implemented indicators flagged on this session ----
    # Only indicators that actually ran on this session vote. A card that cannot run, or has
    # no signal, is not a voter; the count of voters is printed so a 3-of-4 is never read as
    # a 3-of-16. Long side only, which is what he trades.
    # the four batch-2026-12-24 cards show today's picks but do not vote yet: enrolling them
    # would change which stocks the agreement block lists, and that change is the user's call.
    _NOVOTE={'div','chop','tvcost','tvsltp','tvsteve','tveoc','tvrush','tvny',
             'freedom','abpf','powerbar','smrm','momentum','rvolbo','slipstream','albert','ratchet','regime','srscore'}
    _voters=[c for c in cards if c['id'] not in _NOVOTE]
    _votes=defaultdict(list)
    for c in _voters:
        for pk in (c.get('picks') or []):
            t=pk.get('t')
            if t: _votes[t].append(c['name'])
    def _trade_plan(t):
        """Entry, stop, target and size from the ticker's own bars. No opinion, no levels
        from an outside file. Refuses to print anything when the last bars are not
        internally consistent (a low above the open, a close outside its own range, or a
        single-bar jump beyond 40%): a wrong level is worse than no level."""
        ss=P.get(t) or []
        if len(ss)<60: return None
        o=np.array([x[1] for x in ss]); h=np.array([x[2] for x in ss])
        l=np.array([x[3] for x in ss]); c=np.array([x[4] for x in ss]); v=np.array([x[5] for x in ss])
        for k in range(max(0,len(c)-5), len(c)):
            if l[k]>c[k]+1e-9 or h[k]<c[k]-1e-9 or l[k]>h[k]+1e-9:
                return {'suspect':'البيانات مش متسقة في آخر جلسة (الإغلاق بره مدى الجلسة)'}
        if len(c)>1 and abs(c[-1]/c[-2]-1)>0.40:
            return {'suspect':'قفزة أكبر من 40% في جلسة واحدة، غالباً إجراء على رأس المال مش متصلح'}
        hh20=float(h[-21:-1].max()) if len(h)>21 else None
        # previous week high, 5-session buckets ending at the last bar
        wk=min(5,len(c)-1)
        pw=float(h[-wk-1:-1].max()) if len(h)>wk+1 else None
        cands=[]
        if hh20: cands.append((hh20,'قمة 20 جلسة'))
        if pw: cands.append((pw,'قمة الأسبوع اللي فات'))
        if not cands: return None
        entry,label=max(cands,key=lambda x:x[0])
        # ATR14
        tr=np.zeros(len(c))
        for i in range(1,len(c)):
            tr[i]=max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1]))
        atr=float(tr[-14:].mean()) if len(c)>15 else None
        swing=None
        for i in range(len(c)-3,max(2,len(c)-25),-1):
            if l[i]==l[i-3:i+4].min(): swing=float(l[i]); break
        stops=[]
        if swing and swing<entry: stops.append(swing)
        if atr: stops.append(entry-2.0*atr)
        if not stops: return None
        stop=max(stops) if len(stops)>1 else stops[0]   # nearest invalidation
        if stop>=entry: stop=entry-1.5*atr if atr else entry*0.95
        risk=entry-stop
        if risk<=0: return None
        # first resistance above the entry from the same bars, else a 2R measured move
        res=None
        for i in range(len(c)-3,max(2,len(c)-60),-1):
            if h[i]==h[i-3:i+4].max() and h[i]>entry*1.005: res=float(h[i]); break
        target=res if (res and res<=entry+3*risk) else entry+2*risk
        rr=(target-entry)/risk
        shares=int(1000.0/risk) if risk>0 else None
        return {'entry':round(entry,2),'entry_label':label,'stop':round(stop,2),
                'stop_pct':round((entry-stop)/entry*100,1),'target':round(target,2),
                'target_pct':round((target-entry)/entry*100,1),'rr':round(rr,1),
                'shares_100k':shares,'atr':round(atr,2) if atr else None}
    _cons_rows=[{'t':t,'n':len(v),'nm':nm.get(t,''),'inds':v,'plan':_trade_plan(t)} for t,v in _votes.items()]
    _cons_rows.sort(key=lambda r:(-r['n'], r['t']))
    consensus={'asof':asof,'voters':len(_voters),'catalogue_total':(len(_cat['rows']) if _cat else None),
               'rule':('كل مؤشر متقاس وبيقدر يشتغل على الجلسة دي بيصوّت لسهم واحد بس لو إشارته اشتغلت على قفلة الجلسة. '
                       'الترتيب بعدد المؤشرات المتفقة، والأرقام كلها من نفس اللوحة المصححة. ده اتفاق مؤشرات، مش توصية.'),
               'rows':_cons_rows[:60]}
    # The catalogue publisher adds measured_total and measured_definition to this file. Carry
    # them across a session refresh, or the next run strips two keys the indicators tab reads.
    _prev_ind={}
    try:
        _prev_ind=json.load(open('indicators.json',encoding='utf-8'))
    except Exception:
        _prev_ind={}
    _carried={k:_prev_ind[k] for k in ('measured_total','measured_definition') if k in _prev_ind}
    # The page puts a verdict on every card from the card's own figures. It needs the
    # significance of that same measurement to do it, and it must not read a second source,
    # so the t of the row each card was built from travels with the card.
    try:
        _byev={}
        for _r in res:
            if _r.get('window')=='20y' and _r.get('events'):
                try: _byev[int(float(_r['events']))]=_r
                except Exception: pass
        for _c in cards:
            _st=_c.get('stats') or {}
            _ev=_st.get('events')
            if _ev is None: continue
            _r=_byev.get(int(_ev))
            if not _r: continue
            for _k in ('t5','t20'):
                try: _st[_k]=round(float(_r[_k]),2)
                except Exception: pass
            _c['stats']=_st
    except Exception:
        pass
    guard_write('indicators.json', {**_carried, 'asof':asof,'bt_label':'رقم باك تست','sel_note':'الاختيار تحت جلسة %s، آخر جلسة مقفولة'%asof,
        'state':mkt,
        'basis':('corrected daily panel, excess over the equal-weighted liquid universe (names passing the liquidity gate that session), '
                 'entry at the next open, no look-ahead, no shorting. Figures are the measured backtest results from scripts/indicator-results.csv.'),
        'indicators':cards,
        'catalogue':_cat,
        'consensus':consensus})
    print('asof %s · tickers %d · va %d · div %d · skipped %d'%(asof,len(sig),va_hits,div_hits,len(skipped)))
    patch_archive(a.archive_dir, asof)

if __name__=='__main__':
    main()
