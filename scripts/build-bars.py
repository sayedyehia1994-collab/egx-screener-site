#!/usr/bin/env python3
"""build-bars.py - build data/bars from the source, self-contained, for the scheduled job.

What it does, in order:
  1. pull daily bars for the whole universe from TradingView (anonymous, no account)
  2. pull 5m, 1h and 4h bars for the whole universe
  3. build weekly and monthly from daily locally - no extra request
  4. build 10m from 5m locally - no extra request
  5. write one file per symbol per timeframe, update manifest.json, print the sizes

The live candle: a bar is keyed by its opening timestamp, so a refresh rewrites the last bar in
place instead of appending a second copy of it. upsert_bar() is that rule.

Rolling window: intraday timeframes keep the last N sessions (default 60) so the repository does
not grow without limit; daily, weekly and monthly keep the full history. --full-intraday keeps
everything instead.

usage: python3 scripts/build-bars.py [--out data/bars] [--universe universe.txt]
                                     [--sessions 60] [--full-intraday] [--workers 8]
"""
import argparse, datetime, gzip, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TFS = ['M', 'W', 'D', '240', '60', '10', '5']
INTRADAY = ['5', '60', '240']


def read_csv_gz(path):
    rows = []
    with gzip.open(path, 'rt') as f:
        f.readline()
        for line in f:
            p = line.strip().split(',')
            if len(p) < 6:
                continue
            rows.append((int(p[0]), float(p[1]), float(p[2]), float(p[3]), float(p[4]), float(p[5])))
    rows.sort(key=lambda r: r[0])
    return rows


def upsert_bar(bars, bar):
    """Replace the bar with the same opening timestamp, or append if it is newer."""
    if bars and bars[-1][0] == bar[0]:
        bars[-1] = bar
        return bars
    if bars and bar[0] < bars[-1][0]:
        out = [b for b in bars if b[0] != bar[0]]
        out.append(bar)
        out.sort(key=lambda r: r[0])
        return out
    bars.append(bar)
    return bars


def aggregate(bars, keyfn):
    out = []
    cur = None
    for ts, o, h, l, c, v in bars:
        k = keyfn(ts)
        if k != cur:
            cur = k
            out.append([ts, o, h, l, c, v])
        else:
            b = out[-1]
            b[2] = max(b[2], h)
            b[3] = min(b[3], l)
            b[4] = c
            b[5] += v
    return [tuple(b) for b in out]


def week_key(ts):
    iso = datetime.datetime.utcfromtimestamp(ts).isocalendar()
    return (iso[0], iso[1])


def month_key(ts):
    d = datetime.datetime.utcfromtimestamp(ts)
    return (d.year, d.month)


def pair_up(bars):
    out = []
    i = 0
    n = len(bars)
    while i < n:
        b = bars[i]
        if i + 1 < n:
            nxt = bars[i + 1]
            if b[0] // 86400 == nxt[0] // 86400 and nxt[0] - b[0] == 300:
                out.append((b[0], b[1], max(b[2], nxt[2]), min(b[3], nxt[3]), nxt[4], b[5] + nxt[5]))
                i += 2
                continue
        out.append(b)
        i += 1
    return out


def last_sessions(bars, sessions):
    """Keep the last N exchange days of bars, where a day is a UTC date bucket."""
    if not bars:
        return bars
    days = []
    seen = set()
    for b in reversed(bars):
        d = b[0] // 86400
        if d not in seen:
            if len(days) >= sessions:
                break
            seen.add(d)
            days.append(d)
    cutoff = min(days) * 86400
    return [b for b in bars if b[0] >= cutoff]


TEXT_TFS = ('D', 'W', 'M', '240', '60', '10', '5')


def write_tf(out, tf, sym, bars):
    """Daily, weekly and monthly are written as plain JSON, one bar per line, so that a daily
    refresh appends one line per symbol and git stores only the delta. The intraday frames stay
    gzipped: they are rewritten inside a rolling window, so line deltas would not help there."""
    d = os.path.join(out, tf)
    os.makedirs(d, exist_ok=True)
    if tf in TEXT_TFS:
        p = os.path.join(d, sym + '.json')
        with open(p, 'w') as f:
            f.write('{"s":"%s","tf":"%s",\n"bars":[\n' % (sym, tf))
            n = len(bars)
            for i, b in enumerate(bars):
                f.write('{"t":%d,"o":%.2f,"h":%.2f,"l":%.2f,"c":%.2f,"v":%d}%s\n'
                        % (b[0], b[1], b[2], b[3], b[4], int(round(b[5])), ',' if i < n - 1 else ''))
            f.write(']}\n')
        return os.path.getsize(p), len(bars)
    payload = {'s': sym, 'tf': tf,
               't': [b[0] for b in bars],
               'o': [round(b[1], 2) for b in bars], 'h': [round(b[2], 2) for b in bars],
               'l': [round(b[3], 2) for b in bars], 'c': [round(b[4], 2) for b in bars],
               'v': [int(round(b[5])) for b in bars]}
    p = os.path.join(d, sym + '.json.gz')
    with gzip.open(p, 'wt', compresslevel=6) as f:
        json.dump(payload, f, separators=(',', ':'))
    return os.path.getsize(p), len(bars)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'data', 'bars'))
    ap.add_argument('--universe', default=os.path.join(ROOT, 'scripts', 'universe.txt'))
    ap.add_argument('--sessions', type=int, default=60)
    ap.add_argument('--full-intraday', action='store_true')
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--skip-pull', action='store_true', help='use the raw directory as it is')
    ap.add_argument('--raw', default=None, help='use this raw directory instead of pulling')
    args = ap.parse_args()

    raw = args.raw or tempfile.mkdtemp(prefix='tvcache-')
    symbols = [l.strip() for l in open(args.universe) if l.strip()]
    with open(os.path.join(raw, 'symbols.txt'), 'w') as f:
        f.write('\n'.join(symbols))

    if not args.skip_pull and not args.raw:
        for reslist in ('D', '5,60,240'):
            subprocess.run([sys.executable, os.path.join(HERE, 'pull_tv.py'),
                            os.path.join(raw, 'symbols.txt'), raw, reslist, str(args.workers)],
                           check=True)

    stats = {tf: {'symbols': 0, 'bars': 0, 'bytes': 0} for tf in TFS}
    missing = {'no_daily': [], 'no_intraday': []}

    for sym in symbols:
        key = sym.replace(':', '_')
        dpath = os.path.join(raw, 'bars', key + '_D.csv.gz')
        if not os.path.exists(dpath):
            missing['no_daily'].append(sym)
            continue
        daily = read_csv_gz(dpath)
        if not daily:
            missing['no_daily'].append(sym)
            continue
        for tf, bars in (('D', daily), ('W', aggregate(daily, week_key)), ('M', aggregate(daily, month_key))):
            n, nb = write_tf(args.out, tf, key, bars)
            stats[tf]['symbols'] += 1; stats[tf]['bars'] += nb; stats[tf]['bytes'] += n

        has_intraday = False
        for res in INTRADAY:
            p = os.path.join(raw, 'bars', '%s_%s.csv.gz' % (key, res))
            if not os.path.exists(p):
                continue
            bars = read_csv_gz(p)
            if not bars:
                continue
            has_intraday = True
            if not args.full_intraday:
                bars = last_sessions(bars, args.sessions)
            n, nb = write_tf(args.out, res, key, bars)
            stats[res]['symbols'] += 1; stats[res]['bars'] += nb; stats[res]['bytes'] += n
            if res == '5':
                ten = pair_up(bars)
                n10, nb10 = write_tf(args.out, '10', key, ten)
                stats['10']['symbols'] += 1; stats['10']['bars'] += nb10; stats['10']['bytes'] += n10
        if not has_intraday:
            missing['no_intraday'].append(sym)

    manifest = {
        'built': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
        'source': {'D': 'TradingView, anonymous, splits-adjusted, 6000-bar cap',
                   'W': 'built from D', 'M': 'built from D',
                   '240': 'TradingView, anonymous', '60': 'TradingView, anonymous',
                   '10': 'built from 5m', '5': 'TradingView, anonymous'},
        'format': 'daily/weekly/monthly: <TF>/<SYMBOL>.json, plain text, one bar per line; intraday: <TF>/<SYMBOL>.json.gz with t,o,h,l,c,v arrays',
        'live_candle_rule': 'a bar is keyed by its opening timestamp; the last bar is rewritten in place, never appended twice',
        'intraday_window_sessions': None if args.full_intraday else args.sessions,
        'timeframes': stats,
        'total_bytes': sum(s['bytes'] for s in stats.values()),
        'missing': {'note': 'no data returned by the source - nothing invented here',
                    'no_daily': missing['no_daily'], 'no_intraday': missing['no_intraday']},
    }
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, 'manifest.json'), 'w') as f:
        json.dump(manifest, f, indent=1)

    for tf in TFS:
        s = stats[tf]
        print('%-4s symbols %-4d bars %-9d %6.2f MB' % (tf, s['symbols'], s['bars'], s['bytes'] / 1e6))
    print('total %.2f MB | no daily data: %d | no intraday data: %d'
          % (manifest['total_bytes'] / 1e6, len(missing['no_daily']), len(missing['no_intraday'])))


if __name__ == '__main__':
    main()
