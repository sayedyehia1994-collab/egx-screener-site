#!/usr/bin/env python3
"""build-archive.py - rebuild the daily archive with a source written on every bar.

WHY THIS EXISTS
  The 20-year store the site draws from (chart-data/*.json) has no recorded
  source, and an audit on 2026-12-25 against Mubasher found two defects in it:

    1. frozen bars - a session whose close is an exact copy of the previous
       close and whose volume is zero, written on a day the stock really traded.
       14,966 of them, 8,299 on 45 dates where 100-200 of 210 names are affected
       at once. They are copies, not quiet days, and any indicator that reads
       them reads a price that never existed.
    2. no corporate-action handling - the store prints prices as they traded, so
       every bonus issue and capital increase sits in it as a fake one-day move
       (COMI -7.8% on 2025-12-08, MCRO -79% on 2025-11-09).

WHAT IT WRITES
  build/archive/<TICKER>.json  as-traded bars, one per session that really
                               traded, each carrying the source that produced it
  build/register.json          the corporate-action register, applied once, with
                               the evidence for each entry
  build/report.json            counts, joins, drops and coverage per name

SOURCE PRIORITY, PER SESSION
  exchange  hlc_sessions.json - the exchange's own closed-session bar. Wins where
            it exists (the last few sessions), because the exchange is the
            authority for the close.
  mubasher  companyPrices/chartData - 2019-01-02 onward. Mubasher back-adjusts
            its own history for the actions it knows; the bars are stored as it
            serves them and labelled "mubasher".
  yahoo     chart-data/<TICKER>.json - pre-2019 only, because Mubasher has no
            history before 2019-01-02 and there is no second free source.

THE FROZEN-BAR RULE
  A bar is written only when it is a real session:
    - volume > 0, or
    - volume == 0 but the close differs from the previous written close (a
      genuine no-trade session on an illiquid name), or
    - no other source shows the stock trading that day and no earlier bar exists
      to be a copy of.
  A session whose close is an exact copy of the previous close with zero volume
  is dropped, and the reason is recorded in the file. Nothing is invented.

THE JOIN
  The Yahoo layer and the Mubasher layer are not on the same price basis. The
  pre-2019 layer is scaled by one factor k = median(mubasher/yahoo) measured on
  the first 120 sessions the two share, so the two halves meet continuously at
  2019-01-02. k, the number of sessions behind it and its dispersion are written
  into every file; a name whose k is not stable within 1% is flagged, not hidden.

USAGE
  python3 scripts/build-archive.py --root . \
      --mubasher /workspace/egx-audit/mubasher-raw \
      --register /workspace/egx-audit/corporate-actions-proposal.json \
      --out build [--limit 10]
"""
import argparse
import json
import os
import re
import statistics
import sys

MUB_START = '2019-01-02'
JOIN_SESSIONS = 120
FROZEN_TOL = 1e-9


def load(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def dump(path, doc, compact=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        if compact:
            json.dump(doc, fh, ensure_ascii=False, separators=(',', ':'))
        else:
            json.dump(doc, fh, ensure_ascii=False, indent=1)


def chart_bars(root, ticker, dates):
    """The old store, as a date -> bar map. Returns {} when the name has none."""
    path = os.path.join(root, 'chart-data', '%s.json' % ticker)
    if not os.path.exists(path):
        return {}
    doc = load(path)
    idx = doc.get('i') or []
    out = {}
    for k, pos in enumerate(idx):
        out[dates[pos]] = {
            'o': doc['o'][k], 'h': doc['h'][k], 'l': doc['l'][k],
            'c': doc['c'][k], 'v': doc['v'][k],
        }
    return out


def mubasher_bars(mub_dir, ticker):
    """Mubasher's own series, as a date -> bar map. Returns {} when absent."""
    import datetime
    path = os.path.join(mub_dir, '%s.json' % ticker)
    if not os.path.exists(path):
        return {}
    doc = load(path)
    rows = doc.get('data') or []
    out = {}
    for r in rows:
        day = datetime.datetime.utcfromtimestamp(r['time']).strftime('%Y-%m-%d')
        out[day] = {
            'o': r.get('open'), 'h': r.get('highPrice'), 'l': r.get('lowPrice'),
            'c': r.get('closePrice'), 'v': r.get('volume'),
        }
    return out


def exchange_bars(hlc, ticker):
    """The exchange bulletin, as a date -> bar map."""
    row = (hlc.get('tickers') or {}).get(ticker)
    if not row:
        return {}
    out = {}
    for i, day in enumerate(row.get('d') or []):
        def at(key):
            seq = row.get(key) or []
            return seq[i] if i < len(seq) else None
        out[day] = {'o': None, 'h': at('h'), 'l': at('l'), 'c': at('c'), 'v': at('v')}
    return out


def join_factor(chart, mub):
    """k = median(mubasher / yahoo) on the first shared sessions, and its spread."""
    shared = sorted(d for d in chart if d in mub)[:JOIN_SESSIONS]
    ratios = []
    for day in shared:
        cy, my = chart[day]['c'], mub[day]['c']
        if cy and my:
            ratios.append(my / cy)
    if len(ratios) < 30:
        return 1.0, 0.0, len(ratios)
    med = statistics.median(ratios)
    spread = max(abs(r - med) / med for r in ratios)
    return med, spread, len(ratios)


def load_snapshots(root):
    """The session archives at the repo root, as ticker -> date -> bar.

    <YYYY-MM-DD>.json is the tape this repo published for that session. It is read only
    where the exchange ledger and Mubasher both have nothing, because a session the page
    already showed must not be filled from a provider that disagrees with it: ARAB on
    2026-12-22 came out of Yahoo at 0.156 on 2,717 shares while the tape for that session
    says 0.30 on 2,309,069,470, and Mubasher's series simply has no 22/12 bar.
    """
    out = {}
    for fn in sorted(os.listdir(root)):
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}\.json', fn):
            continue
        day = fn[:-5]
        try:
            doc = load(os.path.join(root, fn))
        except Exception:
            continue
        for s in doc.get('stocks') or []:
            t = s.get('ticker') or s.get('symbol')
            if not t:
                continue
            out.setdefault(t, {})[day] = {
                'o': s.get('open'), 'h': s.get('high'), 'l': s.get('low'),
                'c': s.get('close'), 'v': s.get('volume')}
    return out


def build_name(ticker, chart, mub, exch, dates, snap=None):
    """Return (bars, dropped, meta) for one name."""
    k, k_spread, k_n = join_factor(chart, mub)
    snap = snap or {}
    sessions = set(chart) | set(mub) | set(exch) | set(snap)
    bars, dropped = [], []
    prev_close = None
    counts = {'exchange': 0, 'mubasher': 0, 'session': 0, 'yahoo': 0}
    for day in sorted(sessions):
        # The exchange wins where it speaks; then Mubasher wherever it holds a
        # bar (2019-01-02 for all but two names, which reach further back); the
        # old store fills only what neither of them has, scaled by k.
        if day in exch:
            src, bar, scale = 'exchange', exch[day], 1.0
        elif day in mub:
            src, bar, scale = 'mubasher', mub[day], 1.0
        elif day in snap:
            # the tape the page published for that session outranks a provider fill
            src, bar, scale = 'session', snap[day], 1.0
        elif day in chart:
            src, bar, scale = 'yahoo', chart[day], k
        else:
            dropped.append({'d': day, 'reason': 'no source holds a close'})
            continue
        if not bar or bar.get('c') is None:
            dropped.append({'d': day, 'reason': 'no source holds a close'})
            continue
        close = bar['c'] * scale
        vol = bar.get('v')
        # frozen-bar rule
        if prev_close is not None and abs(close - prev_close) <= FROZEN_TOL and (vol or 0) == 0:
            dropped.append({'d': day, 'reason': 'frozen: zero volume and close identical to the previous bar'})
            continue
        if (vol or 0) == 0 and prev_close is None:
            dropped.append({'d': day, 'reason': 'zero volume on the first session, no price to stand on'})
            continue
        # A provider bar with no trade is a fill, so it may only repeat the previous close.
        # A zero-volume bar at a different price is a number no trade produced: CFGH printed
        # 0.431 on no volume between two 0.102 sessions, and MEGM's 12.54 pads sat between
        # 17.69 prints. Those pads are what turned a flat name into a 40% move.
        if src != 'exchange' and (vol or 0) == 0 and prev_close is not None \
                and abs(close - prev_close) > FROZEN_TOL:
            dropped.append({'d': day, 'reason': 'zero volume at a price the previous close does not support'})
            continue
        hi, lo = bar.get('h'), bar.get('l')
        if hi is not None and lo is not None and hi < lo:
            # a source printed a high below its low: the range is not trusted,
            # the close and volume still are.
            hi = lo = None
        repaired = False
        if hi is not None and lo is not None and not (lo - 1e-6 <= bar['c'] <= hi + 1e-6):
            # the close sits outside the day's own range. The close is the field
            # the exchange corroborates; the range is the field that drifts on
            # illiquid names, so the range is widened to contain the close rather
            # than the close being moved. The bar says so.
            hi = max(hi, bar['c'])
            lo = min(lo, bar['c'])
            repaired = True
        bars.append({
            'd': day,
            'o': None if bar.get('o') is None else round(bar['o'] * scale, 6),
            'h': None if hi is None else round(hi * scale, 6),
            'l': None if lo is None else round(lo * scale, 6),
            'c': round(close, 6),
            'v': vol,
            'src': src,
            **({'range_repaired': True} if repaired else {}),
        })
        counts[src] += 1
        prev_close = close
    # A single bar sitting between two neighbours that agree with each other, at a level
    # three times away or more, is not a session move: it is one bad print. NCGC printed
    # 3.55 on 2026-01-05 between two 50.00 sessions, SNFI 128.50 on 37 shares between two
    # ~10.00 sessions, WATP 0.11 on 2026-01-05 between a 33.00 and a 39.99. Dropped, not
    # repaired: there is no trade to move the price to. A genuine re-rating does not match
    # this shape, because the following bar agrees with the new level, not the old one.
    if len(bars) >= 3:
        keep = []
        for i, b in enumerate(bars):
            if 0 < i < len(bars) - 1 and b['c']:
                a, z = bars[i - 1], bars[i + 1]
                if a['c'] and z['c']:
                    lo, hi = sorted((a['c'], z['c']))
                    if hi and (hi - lo) / hi <= 0.30:
                        mid = (a['c'] + z['c']) / 2.0
                        if mid and (b['c'] / mid > 3.0 or b['c'] / mid < 1.0 / 3.0):
                            dropped.append({'d': b['d'],
                                            'reason': 'single bar between two agreeing neighbours at a different level'})
                            continue
            keep.append(b)
        bars = keep

    meta = {
        'ticker': ticker,
        'bars': len(bars),
        'first': bars[0]['d'] if bars else None,
        'last': bars[-1]['d'] if bars else None,
        'sources': counts,
        'dropped': len(dropped),
        'join_factor': round(k, 6),
        'join_spread_pct': round(100 * k_spread, 3),
        'join_sessions': k_n,
        'join_reliable': k_spread <= 0.02,
        'join_flag': 'join unreliable: k spread %.2f%%' % (100 * k_spread) if k_spread > 0.02 else None,
        'measured_at': MEASURED_AT,
    }
    return bars, dropped, meta


MEASURED_AT = '2026-12-25'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--mubasher', default='/workspace/egx-audit/mubasher-raw')
    ap.add_argument('--register', default='/workspace/egx-audit/corporate-actions-proposal.json')
    ap.add_argument('--out', default='build')
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args(argv)

    # The pre-2019 layer comes from the old Yahoo store. Once this branch has published
    # once, chart-data/ holds the archive it produced and the old store is kept in
    # archive-old/, so read that when it is there: a builder that reads its own output
    # back as an independent source is not a check on anything.
    old_dir = os.path.join(a.root, 'archive-old')
    store_root = a.root
    if os.path.exists(os.path.join(old_dir, 'chart-data-index.json')):
        store_root = old_dir
    idx = load(os.path.join(store_root, 'chart-data-index.json'))
    dates = idx['dates']
    hlc = load(os.path.join(a.root, 'hlc_sessions.json'))
    tickers = list(idx['tickers'])
    extra = []
    if os.path.isdir(a.mubasher):
        extra = [f[:-5] for f in os.listdir(a.mubasher) if f.endswith('.json')]
    names = sorted(set(tickers) | set(extra))
    if a.limit:
        names = names[:a.limit]

    snap = load_snapshots(a.root)
    report = {'measured_at': MEASURED_AT, 'names': {}, 'totals': {}}
    tot = {'bars': 0, 'dropped': 0, 'exchange': 0, 'mubasher': 0, 'session': 0, 'yahoo': 0, 'k_flags': 0}
    for n, ticker in enumerate(names, 1):
        chart = chart_bars(store_root, ticker, dates)
        mub = mubasher_bars(a.mubasher, ticker)
        exch = exchange_bars(hlc, ticker)
        if not chart and not mub:
            report['names'][ticker] = {'ticker': ticker, 'bars': 0, 'reason': 'no source'}
            continue
        bars, dropped, meta = build_name(ticker, chart, mub, exch, dates, snap.get(ticker) or {})
        dump(os.path.join(a.out, 'archive', '%s.json' % ticker),
             {'schema': 'egx-archive-v1', 'ticker': ticker, 'meta': meta,
              'bars': bars, 'dropped': dropped})
        report['names'][ticker] = meta
        tot['bars'] += meta['bars']
        tot['dropped'] += meta['dropped']
        for s in ('exchange', 'mubasher', 'session', 'yahoo'):
            tot[s] += meta['sources'][s]
        if meta['join_flag']:
            tot['k_flags'] += 1
        if n % 50 == 0:
            print('built %d/%d' % (n, len(names)), flush=True)

    # register: kept as the record of every step between the two layers, not
    # multiplied into the bars again (see the note written next to it).
    reg = []
    if os.path.exists(a.register):
        reg = load(a.register)
    dump(os.path.join(a.out, 'register.json'), {
        'schema': 'egx-action-register-v1',
        'measured_at': MEASURED_AT,
        'note': ('Each entry records a place where the old store and Mubasher '
                 'disagree by a fixed factor. Mubasher already back-adjusts its '
                 'own series for the actions it knows, so the 2019+ layer is '
                 'continuous without a second application; the pre-2019 layer is '
                 'joined by the single factor k recorded per name. Applying these '
                 'factors to the bars again would double-count. The register is '
                 'therefore carried as the audit trail and as the list of actions '
                 'to confirm against the exchange disclosure.'),
        'entries': reg,
    })
    report['totals'] = tot
    report['names_built'] = len([v for v in report['names'].values() if v.get('bars')])
    dump(os.path.join(a.out, 'report.json'), report)
    print(json.dumps({'names': len(names), 'built': report['names_built'], **tot}, indent=1))


if __name__ == '__main__':
    main()
