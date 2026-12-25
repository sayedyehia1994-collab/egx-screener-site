#!/usr/bin/env python3
"""indicator-backtest.py - measure a TradingView indicator on the EGX panel.

METHOD (identical for every indicator, so the numbers are comparable):
  event at the close of session i -> entry at the open of i+1 -> exit at the close
  of i+h, for h = 5, 10, 20 sessions. The benchmark is the equal-weighted return of
  the liquid names of the same session (turnover at or above the session median,
  close at or above 2 EGP). Excess = event return - benchmark return, in percentage
  points. Each event's forward return is clipped at +-25% before the excess is taken:
  the corrected panel still carries a residue of unrepairable corporate actions and
  bad prints (see build-archive.py), and one +600% print would otherwise decide the
  mean of a thousand events on its own. Every row carries the clip it used.

  Reported per horizon: ex (mean excess, pp), t (t-stat of that mean), h1/h2 (the same
  mean over the first and second half of the sample, by date), n (events with a
  forward return), med (median excess), hit (share of events with positive excess).

  events are measured from 2019-01-02 onwards (the 200-bar warmup of the
  indicators plus the start of the usable panel).

USAGE
  python3 scripts/indicator-backtest.py --panel panel.csv.gz --only "Smooth Move XL"
  python3 scripts/indicator-backtest.py --panel panel.csv.gz --merge results.csv
"""
import argparse, csv, gzip, importlib.util, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CLIP = 0.25

HORIZONS = (2, 3, 5, 6, 10, 15, 20, 40)


def load_tv(module='tv-indicators.py'):
    spec = importlib.util.spec_from_file_location('tv', os.path.join(HERE, module))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def load_panel(path, min_bars=200):
    P = {}
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt') as f:
        for row in csv.DictReader(f):
            P.setdefault(row['ticker'], []).append((row['date'], float(row['open']), float(row['high']),
                                                    float(row['low']), float(row['close']), float(row['volume'])))
    for t in P:
        P[t].sort()
    dates = sorted({r[0] for v in P.values() for r in v})
    didx = {d: i for i, d in enumerate(dates)}
    tickers = [t for t in sorted(P) if len(P[t]) >= min_bars]
    n, m = len(tickers), len(dates)
    G = {k: np.full((n, m), np.nan) for k in ('open', 'high', 'low', 'close', 'volume')}
    for i, t in enumerate(tickers):
        for d, o, h, l, c, v in P[t]:
            j = didx[d]
            G['open'][i, j] = o; G['high'][i, j] = h; G['low'][i, j] = l
            G['close'][i, j] = c; G['volume'][i, j] = v
    turn = G['close'] * G['volume']
    with np.errstate(all='ignore'):
        med = np.nanmedian(turn, axis=0)
    liquid = (turn >= med) & (G['close'] >= 2.0) & np.isfinite(G['close'])
    fwd = {}
    for h in HORIZONS:
        f = np.full((n, m), np.nan)
        if m > h + 1:
            f[:, :m - h - 1] = G['close'][:, h + 1:] / G['open'][:, 1:m - h] - 1.0
        fwd[h] = np.clip(f, -CLIP, CLIP)
    bench = {}
    for h in HORIZONS:
        f = fwd[h]; b = np.full(m, np.nan)
        for j in range(m):
            col = f[:, j][liquid[:, j] & np.isfinite(f[:, j])]
            if col.size:
                b[j] = col.mean()
        bench[h] = b
    return dict(P=P, dates=dates, didx=didx, tickers=tickers, G=G, liquid=liquid, fwd=fwd, bench=bench, m=m, n=n)

def events_grid(pn, fn):
    n, m = pn['n'], pn['m']
    ev = np.zeros((n, m), dtype=bool)
    use = pn.get('use')
    for i, t in enumerate(pn['tickers']):
        if use is not None and not use[i]:
            continue
        rows = pn['P'][t]
        d = [r[0] for r in rows]
        o = np.array([r[1] for r in rows]); h = np.array([r[2] for r in rows])
        l = np.array([r[3] for r in rows]); c = np.array([r[4] for r in rows]); v = np.array([r[5] for r in rows])
        try:
            e = fn(o, h, l, c, v)
        except Exception as exc:
            print('skip %s: %s' % (t, exc), file=sys.stderr)
            continue
        for k, flag in enumerate(e):
            if flag:
                ev[i, pn['didx'][d[k]]] = True
    return ev

def stats(pn, ev, window):
    out = {}
    for h in HORIZONS:
        extra = {}
        f = pn['fwd'][h] - pn['bench'][h][None, :]
        mask = ev & np.isfinite(f) & pn['liquid'] & window[None, :]
        idx = np.argwhere(mask)
        if idx.size == 0:
            out[h] = dict(n=0, ex=None, t=None, h1=None, h2=None, med=None, hit=None); continue
        vals = f[idx[:, 0], idx[:, 1]]
        cnt = vals.size
        mean = float(vals.mean()) * 100
        sd = float(vals.std(ddof=1)) if cnt > 1 else 0.0
        t = mean / 100 / (sd / np.sqrt(cnt)) if cnt > 1 and sd > 0 else None
        order = np.argsort(idx[:, 1]); vs = vals[order]; half = len(vs) // 2
        if h == 40:
            # what an investor's question actually asks: the chance the stock touches +20%, +30%
            # or +50% at any point inside the forty sessions, touch not close
            G = pn['G']
            ent = G['open'][idx[:, 0], np.minimum(idx[:, 1] + 1, pn['m'] - 1)]
            hi = np.full(idx.shape[0], -np.inf)
            for k in range(1, 41):
                jj = np.minimum(idx[:, 1] + k, pn['m'] - 1)
                hi = np.maximum(hi, G['high'][idx[:, 0], jj] / ent - 1.0)
            okh = np.isfinite(hi)
            if okh.any():
                extra = dict(t20=round(float((hi[okh] >= 0.20).mean()), 3),
                             t30=round(float((hi[okh] >= 0.30).mean()), 3),
                             t50=round(float((hi[okh] >= 0.50).mean()), 3))
            else:
                extra = {}
        if h == 5:
            # what the trade offered before it came back: best and worst price inside the five
            # sessions after the signal, as a share of the entry (next bar's open)
            G = pn['G']
            ent = G['open'][idx[:, 0], np.minimum(idx[:, 1] + 1, pn['m'] - 1)]
            hs = []; ls = []
            for k in range(1, 6):
                jj = np.minimum(idx[:, 1] + k, pn['m'] - 1)
                hs.append(G['high'][idx[:, 0], jj] / ent - 1.0)
                ls.append(G['low'][idx[:, 0], jj] / ent - 1.0)
            hh = np.vstack(hs); ll = np.vstack(ls)
            with np.errstate(invalid='ignore'):
                mfe = np.nanmax(hh, axis=0); mae = np.nanmin(ll, axis=0)
            ok = np.isfinite(mfe) & np.isfinite(mae)
            if ok.any():
                extra = dict(mfe5=round(float(mfe[ok].mean()) * 100, 2),
                             mae5=round(float(mae[ok].mean()) * 100, 2))
            else:
                extra = {}
        out[h] = dict(n=int(cnt), ex=round(mean, 3), t=round(t, 2) if t is not None else None,
                      h1=round(float(vs[:half].mean()) * 100, 3) if half else None,
                      h2=round(float(vs[half:].mean()) * 100, 3) if len(vs) - half else None,
                      med=round(float(np.median(vals)) * 100, 3),
                      hit=round(float((vals > 0).mean()), 3))
        if h in (5, 40) and extra:
            out[h].update(extra)
    return out

def descriptive(pn, tv, window):
    """Statistics for the two indicators that carry no entry signal."""
    out = {}
    # Movement Cost Reality: share of 20-bar windows whose displacement clears a 1.5% cost
    tot = clr = 0
    for i, t in enumerate(pn['tickers']):
        rows = pn['P'][t]
        d = [r[0] for r in rows]
        c = np.array([r[4] for r in rows]); o = np.array([r[1] for r in rows])
        h = np.array([r[2] for r in rows]); l = np.array([r[3] for r in rows]); v = np.array([r[5] for r in rows])
        disp, eff = tv.mcost_state(o, h, l, c, v)
        for k in range(len(c)):
            if not np.isfinite(disp[k]) or not window[pn['didx'][d[k]]]:
                continue
            tot += 1
            if disp[k] > 0.015:
                clr += 1
    out['Movement Cost Reality'] = dict(windows=tot, cleared=clr, share=round(clr / tot, 3) if tot else None,
                                        note='20-session displacement against a 1.5% round-trip cost')
    # Stop Loss & TP Hit Rates: target-before-stop rates on every fifth session
    r1 = r2 = r3 = st = n = 0
    for i, t in enumerate(pn['tickers']):
        rows = pn['P'][t]
        d = [r[0] for r in rows]
        o = np.array([r[1] for r in rows]); h = np.array([r[2] for r in rows])
        l = np.array([r[3] for r in rows]); c = np.array([r[4] for r in rows]); v = np.array([r[5] for r in rows])
        res, stopped = tv.sltp_outcomes(o, h, l, c, v)
        for k in range(len(c)):
            if not window[pn['didx'][d[k]]]:
                continue
            if res[1][k] or res[2][k] or res[3][k] or stopped[k]:
                n += 1; r1 += bool(res[1][k]); r2 += bool(res[2][k]); r3 += bool(res[3][k]); st += bool(stopped[k])
    out['Stop Loss & Take Profit Hit Rates'] = dict(entries=n, t1=round(r1 / n, 3) if n else None,
                                                    t2=round(r2 / n, 3) if n else None,
                                                    t3=round(r3 / n, 3) if n else None,
                                                    stopped=round(st / n, 3) if n else None,
                                                    note='1R/2R/3R before the stop, stop = the 90% level of the past 250 entries over 10 bars')
    return out
def persistence(pn, ev, window):
    """After the signal: how many of the next 20 sessions closed above the entry price,
    and how far below the entry the price went inside those 20 sessions."""
    G = pn['G']; closes = G['close']; lows = G['low']; opens = G['open']
    idx = np.argwhere(ev & window[None, :] & pn['liquid'])
    held, mae = [], []
    for i, j in idx:
        entry = opens[i, j + 1] if j + 1 < pn['m'] else np.nan
        if not np.isfinite(entry) or entry <= 0:
            continue
        c = closes[i, j + 2:j + 22]; lo = lows[i, j + 2:j + 22]
        c = c[np.isfinite(c)]
        if c.size < 5:
            continue
        held.append(float((c > entry).mean()))
        lo = lo[np.isfinite(lo)]
        if lo.size:
            mae.append(float((lo.min() - entry) / entry) * 100)
    if not held:
        return dict(n=0, held=None, mae=None)
    return dict(n=len(held), held=round(float(np.mean(held)), 3),
                mae=round(float(np.mean(mae)), 2) if mae else None)


def baseline_touch(pn, window, horizons=(20, 30, 50), span=40):
    """The bar every row's touch odds are compared against.

    On the same panel, the same session window and the same entry rule (next bar's open), what
    share of all liquid stock-sessions touch +20%, +30% or +50% at any point inside the next
    forty sessions. This is the base rate: a row whose odds match it has shown nothing.
    """
    G = pn['G']
    m = pn['m']
    ent = np.full((pn['n'], m), np.nan)
    ent[:, :m - 1] = G['open'][:, 1:]
    hi = np.full((pn['n'], m), -np.inf)
    for k in range(1, span + 1):
        shifted = np.full((pn['n'], m), np.nan)
        shifted[:, :m - k] = G['high'][:, k:]
        with np.errstate(invalid='ignore'):
            hi = np.maximum(hi, shifted / ent - 1.0)
    ok = np.isfinite(hi) & pn['liquid'] & window[None, :]
    out = {'n': int(ok.sum()), 'span': span}
    for t in horizons:
        out['t%d' % t] = round(float((hi[ok] >= t / 100.0).mean()), 3) if ok.any() else None
    return out



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--only', default='')
    ap.add_argument('--out', default='')
    ap.add_argument('--from', dest='start', default='2019-01-02')
    ap.add_argument('--module', default='tv-indicators.py')
    ap.add_argument('--to', dest='end', default='')
    ap.add_argument('--sample-top', dest='sample_top', type=int, default=0,
                    help='measure on the N most liquid tickers only, chosen by median turnover in '
                         'the window (liquidity, never the result); the sample is recorded in _meta')
    a = ap.parse_args()
    tv = load_tv(a.module)
    pn = load_panel(a.panel)
    m = pn['m']
    lo = pn['didx'].get(a.start, 0)
    hi = pn['didx'].get(a.end, m-1) if a.end else m-1
    window = np.zeros(m, dtype=bool); window[lo:hi+1] = True
    sample_meta = None
    if a.sample_top and a.sample_top < pn['n']:
        turn = pn['G']['close'] * pn['G']['volume']
        turn = np.where(window[None, :], turn, np.nan)
        with np.errstate(invalid='ignore'):
            med = np.nanmedian(turn, axis=1)
        order = np.argsort(-np.nan_to_num(med, nan=-1.0))[:a.sample_top]
        keep = np.zeros(pn['n'], dtype=bool); keep[order] = True
        pn['liquid'] = pn['liquid'] & keep[:, None]
        pn['use'] = keep
        sample_meta = dict(n=int(a.sample_top), of=int(pn['n']), by='median turnover in the window',
                           tickers=[pn['tickers'][i] for i in order])
        print('sample: %d most liquid of %d' % (a.sample_top, pn['n']))
    names = [x.strip() for x in a.only.split(',') if x.strip()] or list(tv.EVENTS)
    res = {}
    # the runner empties the file to start a fresh set: an empty file is no prior result,
    # while a non-empty one that will not parse is still an error worth seeing.
    if a.out and os.path.exists(a.out) and os.path.getsize(a.out):
        res = json.load(open(a.out))
    for name in names:
        if name in tv.EVENTS:
            ev = events_grid(pn, tv.EVENTS[name])
            st = stats(pn, ev, window)
            res[name] = dict(kind='signal', stats={str(k): v for k, v in st.items()},
                             persist=persistence(pn, ev, window))
            s5 = st[5]
            print('%-38s events %6d  ex5 %s  t5 %s  med5 %s  hit5 %s' % (
                name, s5['n'], s5['ex'], s5['t'], s5['med'], s5['hit']))
    if not a.only and hasattr(tv, 'mcost_state'):
        res.update({k: dict(kind='descriptive', **v) for k, v in descriptive(pn, tv, window).items()})
        for k, v in res.items():
            if v.get('kind') == 'descriptive':
                print(k, {kk: vv for kk, vv in v.items() if kk != 'kind'})
    base = baseline_touch(pn, window)
    print('base rate (any liquid stock, %d sessions):' % base['span'],
          {k: base[k] for k in base if k.startswith('t')})
    res['_meta'] = dict(window_start=pn['dates'][lo], window_end=pn['dates'][-1],
                        base_touch=base, sample=sample_meta,
                        sessions=int(window.sum()), tickers=pn['n'], clip=CLIP)
    if a.out:
        json.dump(res, open(a.out, 'w'), indent=1)
        print('wrote', a.out)

if __name__ == '__main__':
    main()
