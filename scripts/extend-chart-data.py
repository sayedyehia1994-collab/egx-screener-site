#!/usr/bin/env python3
"""Append this run's session to the chart data the chart tab draws from.

chart-data-index.json holds one dates[] array and the list of tickers; each
chart-data/<TICKER>.json holds the same five arrays (o,h,l,c,v) plus i[], the
positions in dates[] that this ticker actually traded. Nothing in this repo
wrote either file, so the chart tab stopped on 2026-12-23 while every other tab
moved to 2026-12-24, and SUGR's chart showed 56.50 instead of 58.50.

This step is append-only and idempotent:
  * the session is added to dates[] only when it is not already the last date;
  * a ticker gets one more bar only when its own series stops before the session
    and ohlc.json carries that session for it;
  * no date is removed, reordered or rewritten, and no existing bar is touched.

A ticker ohlc.json does not carry, or one that did not trade this session, is
left exactly as it was and listed in the printed report.

usage: extend-chart-data.py [--root .] [--session 2026-12-24] [--dry-run]
"""
import argparse
import json
import os
import sys


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def dump(path, doc, compact=True):
    with open(path, 'w', encoding='utf-8') as f:
        if compact:
            json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
        else:
            json.dump(doc, f, ensure_ascii=False, indent=1)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--ohlc', default='ohlc.json')
    ap.add_argument('--index', default='chart-data-index.json')
    ap.add_argument('--dir', default='chart-data')
    ap.add_argument('--index-series', default='index_series.json')
    ap.add_argument('--session', default='')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)

    root = a.root
    ohlc_path = os.path.join(root, a.ohlc)
    try:
        oh = load(ohlc_path)
    except Exception as e:                                    # noqa: BLE001
        sys.exit('extend-chart-data: cannot read %s: %s' % (a.ohlc, e))
    session = a.session or str(oh.get('asof') or '')[:10]
    if len(session) != 10:
        sys.exit('extend-chart-data: no session to extend to')

    ix_path = os.path.join(root, a.index)
    ix = load(ix_path)
    dates = ix.get('dates') or []
    if not dates:
        sys.exit('extend-chart-data: %s carries no dates' % a.index)
    if dates[-1] > session:
        sys.exit('extend-chart-data: the index ends %s, ahead of this run (%s)'
                 % (dates[-1], session))

    added_date = False
    if dates[-1] < session:
        dates.append(session)
        ix['dates'] = dates
        added_date = True
    new_i = len(dates) - 1

    tickers = oh.get('tickers') or {}
    cdir = os.path.join(root, a.dir)
    if not os.path.isdir(cdir):
        sys.exit('extend-chart-data: %s is missing' % a.dir)

    extended, already, no_ohlc, no_session = [], [], [], []
    for fn in sorted(os.listdir(cdir)):
        if not fn.endswith('.json'):
            continue
        tk = fn[:-5]
        path = os.path.join(cdir, fn)
        try:
            ser = load(path)
        except Exception:                                     # noqa: BLE001
            continue
        idx = ser.get('i') or []
        if not idx:
            continue
        last = dates[idx[-1]] if 0 <= idx[-1] < len(dates) else None
        if last == session:
            already.append(tk)
            continue
        src = tickers.get(tk) or {}
        d = src.get('d') or []
        if session not in d:
            (no_ohlc if tk not in tickers else no_session).append(tk)
            continue
        k = d.index(session)
        try:
            bar = {key: src[key][k] for key in ('o', 'h', 'l', 'c', 'v')}
        except Exception:                                     # noqa: BLE001
            no_session.append(tk)
            continue
        if any(bar[key] is None for key in ('o', 'h', 'l', 'c', 'v')):
            no_session.append(tk)
            continue
        idx.append(new_i)
        ser['i'] = idx
        for key in ('o', 'h', 'l', 'c', 'v'):
            ser.setdefault(key, []).append(bar[key])
        if not a.dry_run:
            dump(path, ser)
        extended.append(tk)

    ix['asof'] = session
    if not a.dry_run:
        dump(ix_path, ix, compact=False)

    # index_series.json carried no date at all, so the page could not say which session its
    # EGX30 line ends on. The stamp is the only thing added here; every number stays as it is.
    isp = os.path.join(root, a.index_series)
    if os.path.exists(isp):
        try:
            isd = load(isp)
            if isd.get('asof') != session:
                isd['asof'] = session
                if not a.dry_run:
                    dump(isp, isd, compact=False)
        except Exception as e:                                # noqa: BLE001
            print('index_series: not stamped (%s)' % e)

    print('extend-chart-data: session %s · dates %d%s · extended %d · already %d · '
          'no ohlc %d · no session bar %d'
          % (session, len(dates), ' (+1)' if added_date else ' (no change)',
             len(extended), len(already), len(no_ohlc), len(no_session)))
    if no_ohlc:
        print('  not in ohlc.json: ' + ', '.join(no_ohlc[:20]))
    if no_session:
        print('  no bar for this session: ' + ', '.join(no_session[:20]))
    if a.dry_run:
        print('  dry run: nothing written')
    return 0


if __name__ == '__main__':
    sys.exit(main())
