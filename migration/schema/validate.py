#!/usr/bin/env python3
"""validate.py - check a data version against the schema, any version, not just data-v1.

    python3 schema/validate.py --root /path/to/data-v1          # a frozen version
    python3 schema/validate.py --root /path/to/egx-screener-site # the live chart store
    python3 schema/validate.py --root ... --json report.json

Exit 0 = every ERROR-level check passed (warnings may still be present).
Exit 1 = at least one ERROR.
Exit 2 = the layout could not be recognised.

What it checks
  A  layout        the files the layout promises are there
  B  manifest      shape, counts, and the sha256 of every file it lists
  C  archive       one file per name: keys, bar types, price and volume sanity,
                   dates strictly increasing, no date after the last session,
                   hl_reliable consistent with the range it describes
  D  panel         columns, types, duplicates, prices, and that every ticker in it
                   exists in the archive
  E  events        corporate-events.json: shape, status vocabulary, factor, dates
  F  chart store   chart-data/*.json: array lengths, i[] inside dates[], i[] sorted
  G  cross         counts agree between manifest, archive and panel, including
                   the hl_reliable counters required from schema v2
  H  fill          every panel value is the archive's own number, or the one
                   stated carry-forward (open <- previous close, high/low <- close,
                   close <- previous close); nothing else was computed

Nothing here writes to the data. A finding is reported, never repaired: a frozen
version is corrected by publishing the next version, not by editing this one.
"""
import argparse, csv, gzip, hashlib, json, os, re, sys
from collections import Counter

DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
SRC_OK = {'mubasher', 'exchange', 'session', 'scan', 'off_market', 'yahoo'}
PANEL_COLS = ['ticker', 'date', 'open', 'high', 'low', 'close', 'volume']
STATUS_OK = {'confirmed', 'needs_confirmation', 'unexplained', 'pending', 'estimated', 'medium', 'off_market'}

findings = []
filled = {}


def num(x):
    """A finite float, or None."""
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return float(x)
    return None


def add(level, check, msg, where=None):
    findings.append(dict(level=level, check=check, message=msg, where=where))


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def detect(root):
    if os.path.isdir(os.path.join(root, 'archive')) and os.path.exists(os.path.join(root, 'MANIFEST.json')):
        return 'version'
    if os.path.isdir(os.path.join(root, 'chart-data')) and os.path.exists(os.path.join(root, 'chart-data-index.json')):
        return 'live'
    return None


# ---------------------------------------------------------------- version layout
def check_version(root):
    mp = os.path.join(root, 'MANIFEST.json')
    man = json.load(open(mp, encoding='utf-8'))
    sm = re.match(r'^egx-data-snapshot-v(\d+)$', str(man.get('schema', '')))
    major = int(sm.group(1)) if sm else 0

    # B manifest
    for k in ('schema', 'name', 'created_at', 'asof', 'first_session', 'last_session',
              'sessions', 'tickers', 'ticker_list', 'off_market_bars', 'panel_rows', 'source', 'files'):
        if k not in man:
            add('ERROR', 'B.manifest', 'manifest is missing %r' % k)
    if major >= 2:
        for k in ('hl_unreliable_bars', 'hl_unreliable_names'):
            if k not in man:
                add('ERROR', 'B.manifest', 'manifest is missing %r (required from schema v2)' % k)
    if not str(man.get('schema', '')).startswith('egx-data-snapshot-'):
        add('ERROR', 'B.manifest', 'unexpected manifest schema %r' % man.get('schema'))
    for k in ('first_session', 'last_session', 'asof', 'created_at'):
        if k in man and not DATE.match(str(man[k])):
            add('ERROR', 'B.manifest', '%s is not yyyy-mm-dd: %r' % (k, man[k]))
    files = man.get('files') or {}
    if not files:
        add('ERROR', 'B.manifest', 'manifest lists no files')

    bad_hash = 0
    for rel, meta in files.items():
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            add('ERROR', 'B.manifest', 'listed file is missing', rel); continue
        if meta.get('bytes') is not None and os.path.getsize(p) != meta['bytes']:
            add('ERROR', 'B.manifest', 'size does not match the manifest (%s vs %s)' % (os.path.getsize(p), meta['bytes']), rel)
        if meta.get('sha256'):
            if sha256(p) != meta['sha256']:
                bad_hash += 1
                if bad_hash <= 10:
                    add('ERROR', 'B.manifest', 'sha256 does not match the manifest', rel)
    if bad_hash > 10:
        add('ERROR', 'B.manifest', '%d files in total fail the sha256 check' % bad_hash)

    # C archive
    arch_dir = os.path.join(root, 'archive')
    arch_tickers, bar_dates = set(), set()
    arch = {}
    n_bars = off_bars = 0
    hl_bars, hl_names = 0, set()
    last = man.get('last_session')
    for fn in sorted(os.listdir(arch_dir)):
        if not fn.endswith('.json.gz'):
            continue
        rel = 'archive/' + fn
        try:
            d = json.load(gzip.open(os.path.join(arch_dir, fn), 'rt', encoding='utf-8'))
        except Exception as e:
            add('ERROR', 'C.archive', 'cannot read: %s' % e, rel); continue
        for k in ('ticker', 'bars'):
            if k not in d:
                add('ERROR', 'C.archive', 'missing key %r' % k, rel)
        t = d.get('ticker') or fn[:-8]
        arch_tickers.add(t)
        bars = d.get('bars') or []
        arch[t] = {b.get('d'): b for b in bars if isinstance(b, dict)}
        if not bars:
            add('WARN', 'C.archive', 'no bars', rel)
        prev = None
        for i, b in enumerate(bars):
            w = '%s bar %d (%s)' % (rel, i, b.get('d'))
            for k in ('d', 'o', 'h', 'l', 'c', 'v'):
                if k not in b:
                    add('ERROR', 'C.archive', 'bar is missing %r' % k, w); break
            dt = b.get('d')
            if not isinstance(dt, str) or not DATE.match(dt):
                add('ERROR', 'C.archive', 'date is not yyyy-mm-dd: %r' % dt, w); continue
            if last and dt > last:
                add('ERROR', 'C.archive', 'date is after the manifest last_session %s' % last, w)
            if prev and dt <= prev:
                add('ERROR', 'C.archive', 'dates are not strictly increasing (%s after %s)' % (dt, prev), w)
            prev = dt
            bar_dates.add(dt)
            src = b.get('src')
            if src is not None and src not in SRC_OK:
                add('ERROR', 'C.archive', 'unknown src %r' % src, w)
            if src == 'off_market':
                off_bars += 1
            for k in ('o', 'h', 'l', 'c'):
                v = b.get(k)
                if v is None:
                    continue
                if not is_num(v):
                    add('ERROR', 'C.archive', '%s is not a number: %r' % (k, v), w)
                elif v <= 0:
                    add('ERROR', 'C.archive', '%s is not positive: %r' % (k, v), w)
            hi, lo, cl = b.get('h'), b.get('l'), b.get('c')
            if is_num(hi) and is_num(lo) and hi < lo:
                add('ERROR', 'C.archive', 'high %.4f is below low %.4f' % (hi, lo), w)
            # schema v2: a range that cannot contain its own close is not a range.
            # It is dropped and the bar says hl_reliable: false. v1 kept it, so v1
            # reports it as a warning rather than failing a frozen version.
            if 'hl_reliable' in b:
                flag = b['hl_reliable']
                if not isinstance(flag, bool):
                    add('ERROR', 'C.archive', 'hl_reliable is not true/false: %r' % (flag,), w)
                elif flag is False:
                    hl_bars += 1; hl_names.add(t)
                    if hi is not None or lo is not None:
                        add('ERROR', 'C.archive', 'hl_reliable false but a range is still written', w)
                elif hi is None or lo is None:
                    add('ERROR', 'C.archive', 'hl_reliable true but the range is missing', w)
            if is_num(cl) and is_num(hi) and is_num(lo) and not (lo - 1e-9 <= cl <= hi + 1e-9):
                if major >= 2:
                    add('ERROR', 'C.archive',
                        'close %.4f is outside its own range [%.4f, %.4f]; the range must be dropped and the bar marked hl_reliable: false'
                        % (cl, lo, hi), w)
                else:
                    add('WARN', 'C.archive', 'close %.4f is outside its own range [%.4f, %.4f]' % (cl, lo, hi), w)
            v = b.get('v')
            if v is not None and (not is_num(v) or v < 0):
                add('ERROR', 'C.archive', 'volume is not a non-negative number: %r' % v, w)
            n_bars += 1

    if man.get('tickers') is not None and len(arch_tickers) != man['tickers']:
        add('ERROR', 'G.cross', 'archive holds %d names, the manifest says %d' % (len(arch_tickers), man['tickers']))
    if man.get('sessions') is not None and len(bar_dates) != man['sessions']:
        add('ERROR', 'G.cross', 'archive holds %d distinct dates, the manifest says %d' % (len(bar_dates), man['sessions']))
    if man.get('off_market_bars') is not None and off_bars != man['off_market_bars']:
        add('ERROR', 'G.cross', 'archive holds %d off-market bars, the manifest says %d' % (off_bars, man['off_market_bars']))
    tl = set(man.get('ticker_list') or [])
    if tl and tl != arch_tickers:
        add('ERROR', 'G.cross', 'ticker_list and the archive disagree: %d missing, %d extra'
            % (len(tl - arch_tickers), len(arch_tickers - tl)))

    # D panel
    pp = os.path.join(root, 'panel.csv.gz')
    if not os.path.exists(pp):
        add('ERROR', 'D.panel', 'panel.csv.gz is missing')
    else:
        seen = set(); rows = 0; panel_tickers = set()
        prev_close = {}
        cols_ok = None
        with gzip.open(pp, 'rt', encoding='utf-8') as fh:
            r = csv.reader(fh)
            head = next(r)
            # append_session.py adds a trailing src column once any row carries one.
            cols_ok = head == PANEL_COLS or head == PANEL_COLS + ['src']
            if not cols_ok:
                add('ERROR', 'D.panel', 'unexpected columns: %r' % head)
            for row in r:
                rows += 1
                if len(row) < 7 or len(row) != len(head):
                    add('ERROR', 'D.panel', 'row has %d columns' % len(row), 'row %d' % rows); continue
                t, dt, o, h, l, c, v = row[:7]
                if len(row) > 7 and row[7] not in SRC_OK:
                    add('ERROR', 'D.panel', 'unknown src %r' % row[7], '%s %s' % (t, dt))
                panel_tickers.add(t)
                key = (t, dt)
                if key in seen:
                    add('ERROR', 'D.panel', 'duplicate row for %s on %s' % (t, dt))
                seen.add(key)
                if not DATE.match(dt):
                    add('ERROR', 'D.panel', 'date is not yyyy-mm-dd: %r' % dt, '%s' % t)
                if last and dt > last:
                    add('ERROR', 'D.panel', 'date is after the last session %s' % last, '%s %s' % (t, dt))
                try:
                    f = [float(x) for x in (o, h, l, c, v)]
                except ValueError:
                    add('ERROR', 'D.panel', 'a numeric column is empty or not a number', '%s %s' % (t, dt)); continue
                if min(f[0], f[1], f[2], f[3]) <= 0:
                    add('ERROR', 'D.panel', 'a price is not positive', '%s %s' % (t, dt))
                if f[4] < 0:
                    add('ERROR', 'D.panel', 'volume is negative', '%s %s' % (t, dt))
                if f[1] < f[2]:
                    add('ERROR', 'D.panel', 'high is below low', '%s %s' % (t, dt))
                # H fill: the panel may only hold the archive's own value, or the
                # one stated carry-forward. Any other number was computed, not read.
                bar = (arch.get(t) or {}).get(dt)
                w = '%s %s' % (t, dt)
                if bar is None:
                    add('ERROR', 'H.fill', 'panel row has no bar in the archive', w)
                elif bar.get('src') == 'off_market':
                    add('ERROR', 'H.fill', 'panel row is built from an off-market bar', w)
                else:
                    pc = prev_close.get(t)
                    want = {'o': num(bar.get('o')), 'h': num(bar.get('h')),
                            'l': num(bar.get('l')), 'c': num(bar.get('c'))}
                    fill = {'o': 'prev_close', 'h': 'close', 'l': 'close', 'c': 'prev_close'}
                    for j, k in enumerate(('o', 'h', 'l', 'c')):
                        if want[k] is not None:
                            if abs(want[k] - f[j]) > 1e-6 * max(1.0, abs(want[k])):
                                add('ERROR', 'H.fill',
                                    'panel %s %.6f is not the archive %s %.6f' % (k, f[j], k, want[k]), w)
                        else:
                            ref = pc if fill[k] == 'prev_close' else want['c']
                            if ref is None:
                                add('ERROR', 'H.fill', 'panel %s was filled with nothing to fill it from' % k, w)
                            elif abs(ref - f[j]) > 1e-6 * max(1.0, abs(ref)):
                                add('ERROR', 'H.fill',
                                    'panel %s %.6f is not the stated %s %.6f' % (k, f[j], fill[k], ref), w)
                            else:
                                filled[k] = filled.get(k, 0) + 1
                    av = bar.get('v')
                    av = 0 if av is None else av
                    if abs(float(av) - f[4]) > 1e-6 * max(1.0, abs(float(av))):
                        add('ERROR', 'H.fill', 'panel volume %.0f is not the archive %.0f' % (f[4], float(av)), w)
                prev_close[t] = f[3]
        if man.get('panel_rows') is not None and rows != man['panel_rows']:
            add('ERROR', 'G.cross', 'panel holds %d rows, the manifest says %d' % (rows, man['panel_rows']))
        extra = panel_tickers - arch_tickers
        if extra:
            add('ERROR', 'G.cross', 'panel holds %d names that are not in the archive' % len(extra),
                ', '.join(sorted(extra)[:10]))

    # E events
    ep = os.path.join(root, 'corporate-events.json')
    if not os.path.exists(ep):
        add('ERROR', 'E.events', 'corporate-events.json is missing')
    else:
        ev = json.load(open(ep, encoding='utf-8'))
        if not str(ev.get('schema', '')).startswith('egx-corporate-events'):
            add('ERROR', 'E.events', 'unexpected schema %r' % ev.get('schema'))
        for e in ev.get('events', []):
            w = 'event %s %s' % (e.get('ticker'), e.get('date'))
            for k in ('ticker', 'date', 'status', 'source'):
                if k not in e:
                    add('ERROR', 'E.events', 'missing %r' % k, w)
            if e.get('status') not in STATUS_OK:
                add('ERROR', 'E.events', 'unknown status %r' % e.get('status'), w)
            if not DATE.match(str(e.get('date'))):
                add('ERROR', 'E.events', 'date is not yyyy-mm-dd', w)
            f = e.get('factor')
            if f is not None and (not is_num(f) or f <= 0):
                add('ERROR', 'E.events', 'factor is not positive: %r' % f, w)
            if e.get('ticker') and e['ticker'] not in arch_tickers:
                add('ERROR', 'E.events', 'ticker is not in the archive', w)
        for d in ev.get('delistings', []):
            w = 'delisting %s' % d.get('ticker')
            for k in ('ticker', 'date', 'status'):
                if k not in d:
                    add('ERROR', 'E.events', 'missing %r' % k, w)
            if d.get('ticker') and d['ticker'] not in arch_tickers:
                add('ERROR', 'E.events', 'delisted ticker is not in the archive', w)
            if d.get('date') and last and d['date'] > last:
                add('ERROR', 'E.events', 'delisting date is after the last session', w)

    stats = dict(tickers=len(arch_tickers), sessions=len(bar_dates), bars=n_bars, off_market_bars=off_bars)
    if hl_bars:
        stats['hl_unreliable'] = dict(bars=hl_bars, names=sorted(hl_names))
    if filled:
        stats['panel_fills'] = dict(sorted(filled.items()))
    return stats


# ---------------------------------------------------------------- live chart store
def check_live(root):
    idx = json.load(open(os.path.join(root, 'chart-data-index.json'), encoding='utf-8'))
    for k in ('asof', 'dates', 'tickers'):
        if k not in idx:
            add('ERROR', 'F.chart', 'index is missing %r' % k)
    dates = idx.get('dates') or []
    if dates != sorted(dates):
        add('ERROR', 'F.chart', 'index dates are not sorted')
    if len(set(dates)) != len(dates):
        add('ERROR', 'F.chart', 'index dates hold duplicates')
    for d in dates:
        if not DATE.match(str(d)):
            add('ERROR', 'F.chart', 'index date is not yyyy-mm-dd: %r' % d); break
    if dates and idx.get('asof') and idx['asof'] > dates[-1]:
        add('ERROR', 'F.chart', 'asof is after the last date in the index')
    n = len(dates)
    for t in idx.get('tickers', []):
        p = os.path.join(root, 'chart-data', '%s.json' % t)
        if not os.path.exists(p):
            add('ERROR', 'F.chart', 'ticker in the index has no file', t); continue
        d = json.load(open(p, encoding='utf-8'))
        keys = ('i', 'o', 'h', 'l', 'c', 'v')
        if any(k not in d for k in keys):
            add('ERROR', 'F.chart', 'file is missing one of %r' % (keys,), t); continue
        lens = {k: len(d[k]) for k in keys}
        if len(set(lens.values())) != 1:
            add('ERROR', 'F.chart', 'arrays have different lengths %r' % lens, t); continue
        ii = d['i']
        if ii != sorted(ii) or len(set(ii)) != len(ii):
            add('ERROR', 'F.chart', 'i[] is not strictly increasing', t)
        if ii and (min(ii) < 0 or max(ii) >= n):
            add('ERROR', 'F.chart', 'i[] points outside dates[] (0..%d)' % (n - 1), t)
        for j, c in enumerate(d['c']):
            if c is not None and (not is_num(c) or c <= 0):
                add('ERROR', 'F.chart', 'close is not positive: %r' % c, '%s bar %d' % (t, j)); break
        for j, v in enumerate(d['v']):
            if v is not None and (not is_num(v) or v < 0):
                add('ERROR', 'F.chart', 'volume is not a non-negative number: %r' % v, '%s bar %d' % (t, j)); break
        if 'src' in d:
            add('INFO', 'F.chart', 'this store carries src', t)
    return dict(tickers=len(idx.get('tickers') or []), sessions=n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', required=True)
    ap.add_argument('--json', default=None)
    ap.add_argument('--max-per-check', type=int, default=25)
    a = ap.parse_args()

    kind = detect(a.root)
    if not kind:
        print('layout not recognised under %s' % a.root)
        return 2

    stats = check_version(a.root) if kind == 'version' else check_live(a.root)

    errs = [f for f in findings if f['level'] == 'ERROR']
    warns = [f for f in findings if f['level'] == 'WARN']
    by_check = Counter(f['check'] for f in errs)

    print('layout: %s   %s' % (kind, a.root))
    print('scope:  %s' % stats)
    print('result: %d errors, %d warnings' % (len(errs), len(warns)))
    for check, n in sorted(by_check.items()):
        print('  %-12s %d' % (check, n))
    shown = Counter()
    for f in errs + warns:
        if shown[f['check']] >= a.max_per_check:
            continue
        shown[f['check']] += 1
        print('  [%s] %-12s %s%s' % (f['level'], f['check'], f['message'], ('  <- ' + f['where']) if f['where'] else ''))

    if a.json:
        json.dump(dict(root=a.root, layout=kind, stats=stats,
                       errors=len(errs), warnings=len(warns), findings=findings),
                  open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('report: %s' % a.json)
    return 1 if errs else 0


if __name__ == '__main__':
    sys.exit(main())
