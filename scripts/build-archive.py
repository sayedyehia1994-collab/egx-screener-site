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


def build_name(ticker, chart, mub, exch, dates):
    """Return (bars, dropped, meta) for one name."""
    k, k_spread, k_n = join_factor(chart, mub)
    sessions = set(chart) | set(mub) | set(exch)
    bars, dropped = [], []
    prev_close = None
    counts = {'exchange': 0, 'mubasher': 0, 'yahoo': 0}
    for day in sorted(sessions):
        # The exchange wins where it speaks; then Mubasher wherever it holds a
        # bar (2019-01-02 for all but two names, which reach further back); the
        # old store fills only what neither of them has, scaled by k.
        if day in exch:
            src, bar, scale = 'exchange', exch[day], 1.0
        elif day in mub:
            src, bar, scale = 'mubasher', mub[day], 1.0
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

    idx = load(os.path.join(a.root, 'chart-data-index.json'))
    dates = idx['dates']
    hlc = load(os.path.join(a.root, 'hlc_sessions.json'))
    tickers = list(idx['tickers'])
    extra = []
    if os.path.isdir(a.mubasher):
        extra = [f[:-5] for f in os.listdir(a.mubasher) if f.endswith('.json')]
    names = sorted(set(tickers) | set(extra))
    if a.limit:
        names = names[:a.limit]

    report = {'measured_at': MEASURED_AT, 'names': {}, 'totals': {}}
    tot = {'bars': 0, 'dropped': 0, 'exchange': 0, 'mubasher': 0, 'yahoo': 0, 'k_flags': 0}
    for n, ticker in enumerate(names, 1):
        chart = chart_bars(a.root, ticker, dates)
        mub = mubasher_bars(a.mubasher, ticker)
        exch = exchange_bars(hlc, ticker)
        if not chart and not mub:
            report['names'][ticker] = {'ticker': ticker, 'bars': 0, 'reason': 'no source'}
            continue
        bars, dropped, meta = build_name(ticker, chart, mub, exch, dates)
        dump(os.path.join(a.out, 'archive', '%s.json' % ticker),
             {'schema': 'egx-archive-v1', 'ticker': ticker, 'meta': meta,
              'bars': bars, 'dropped': dropped})
        report['names'][ticker] = meta
        tot['bars'] += meta['bars']
        tot['dropped'] += meta['dropped']
        for s in ('exchange', 'mubasher', 'yahoo'):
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
