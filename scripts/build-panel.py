#!/usr/bin/env python3
"""
build-panel.py - build the corporate-action-corrected EGX daily panel.

SOURCE
  Yahoo Finance chart API, one request per ticker:
      https://query1.finance.yahoo.com/v8/finance/chart/<TICKER>.CA
          ?range=20y&interval=1d&events=div%2Csplits
  range=20y is the maximum daily history Yahoo serves for EGX (about 4,970
  sessions from 2006-12-21). NEVER use range=max: it silently returns MONTHLY
  bars (about 250 rows dated at month end), which would poison every indicator.

CORRECTION RULES (exactly the logic validated on 2026-12-22)
  Yahoo's EGX closes are NOT adjusted for EGX bonus issues, and Yahoo's split
  list is incomplete and sometimes dated after the actual price gap. The rules,
  in this order:

  1. Listed splits. For every split Yahoo records (ratio r, date d), look for an
     actual price gap within 25 sessions of d: a day where close[t-1]/close[t]
     is within 25% of r. If such a gap exists, splice at the gap (divide the
     OHLC of every earlier bar by the observed factor, multiply volume by it).
     If no gap exists, Yahoo already applied the split to its prices: do
     nothing. This is the case for roughly 270 of the 340 recorded splits.

  2. Unlisted corporate actions. A single-day drop whose implied factor is
     >= 1.40 and within 2.5% of a simple bonus ratio (k/(k-1) for k=2..21, or
     2,3,4,5,6,8,10) is spliced, but only if the next day's move is within
     +/-15% (a bonus gap is followed by a flat day; a genuine crash tends to
     continue). This catches bonus issues Yahoo never listed.

  3. Reverse splits / capital reductions. A single-day jump >= 1.40 that
     matches a simple ratio within 2.5%, with a flat next day, is spliced
     upward (multiply earlier bars by the factor, divide volume).

  Nothing is applied twice, and nothing is applied where Yahoo already did it.

OUTPUT FORMAT (documented contract)
  CSV, header row, columns: ticker,date,open,high,low,close,volume
  date as YYYY-MM-DD, prices in EGP to 6 decimals, corporate actions already
  repaired, volume as share count. Only sessions the ticker actually traded:
  no forward fill, no dividend adjustment. Gzipped automatically when the
  output path ends in .gz. Deterministic: same inputs, byte-identical output.

KNOWN RESIDUAL NOISE (measured on the 210-ticker panel, 2006-2026)
  - 397 single-day drops beyond -20% and 149 jumps beyond +35% remain dated
    before 2017, versus 66 and 25 after. Roughly six times the density. Some
    are genuine resumptions after long suspensions (the old EGX suspended
    names for months); some are corporate actions that could not be identified
    from the ratio test. Pre-2012 data is usable for trend and structure work,
    noisier for volume and momentum.
  - A few individual series carry extreme moves that are not corporate actions
    and are left as they are, e.g. AIFI (+632% on 2024-08-22), COSG (+373% on
    2025-08-31), ACGC (-47% on 2018-06-14). The script reports every remaining
    move beyond the residual threshold so they are never silent.

USAGE
  python3 build-panel.py --tickers-file tickers.txt --out panel.csv.gz
  python3 build-panel.py --tickers-json archive/2026-12-21.json --out panel.csv.gz
  python3 build-panel.py --tickers-file tickers.txt --out panel.csv --cache-dir raw --strict

EXIT CODES
  0 success, 1 build failure (named PanelBuildError), 2 bad arguments.
"""

import argparse
import calendar
import csv
import gzip
import json
import os
import random
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BONUS_FACTORS = sorted({k / (k - 1) for k in range(2, 22)} | {2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0})
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0 Safari/537.36')


import re as _re
TICKER_RE = _re.compile(r'^[A-Z]{3,6}$')


class PanelBuildError(Exception):
    """Named, loud failure. The message always starts with a machine-readable code."""


def nearest_ratio(factor, tol):
    best = None
    for f in BONUS_FACTORS:
        if abs(factor / f - 1) <= tol and (best is None or abs(factor / f - 1) < abs(factor / best - 1)):
            best = f
    return best


def rows_from_history(bars):
    """Rows for the panel from a Mubasher history block, plus the dates with no range.

    The source prints a close it trusts and sometimes no high/low for the same session. Such a
    bar is carried with high = low = close, so no arithmetic downstream sees a hole, and its
    date is returned so the levels builder can refuse to compute across it. The open is the
    previous close, which is what the exchange publishes; nothing here invents an auction open.
    """
    rows, no_range = [], []
    print_dropped = []
    for b in bars:
        d = b.get('date')
        c = b.get('close')
        if not d or c is None:
            continue
        try:
            ts = int(calendar.timegm(time.strptime(d, '%Y-%m-%d')))   # UTC midnight, so the
            # date the source printed is the date the panel prints, whatever the runner's TZ is
        except Exception:
            continue
        h = b.get('high')
        l = b.get('low')
        if h is None or l is None:
            h = l = c
            no_range.append(d)
        o = b.get('open')
        if o is None:
            o = c
        rows.append([ts, float(o), float(h), float(l), float(c), int(b.get('volume') or 0)])
    rows.sort(key=lambda r: r[0])
    # A print that jumps away from the session before it and comes straight back is a bad tick,
    # not a session: the main source's splice rules cannot touch this series (they would treat a
    # real corporate step as a fake split), so the only correction allowed here is to undo the
    # print itself. A move that holds - a genuine re-rating or a capital event - has one side
    # only, so it is left exactly as the source prints it.
    for i in range(1, len(rows) - 1):
        prev, cur, nxt = rows[i - 1][4], rows[i][4], rows[i + 1][4]
        if prev <= 0 or cur <= 0 or nxt <= 0:
            continue
        up = cur / prev
        back = nxt / cur
        # a fall can only be -100%, so the test is on the ratio, not the percentage: a print that
        # moves more than SPIKE either way and comes straight back is a bad tick
        far_up = max(up, 1.0 / up) if up > 0 else 1e9
        far_back = max(back, 1.0 / back) if back > 0 else 1e9
        if far_up > SPIKE and far_back > SPIKE and (up - 1) * (back - 1) < 0:
            rows[i][1] = rows[i][2] = rows[i][3] = rows[i][4] = prev
            rows[i][5] = 0
            print_dropped.append(time.strftime('%Y-%m-%d', time.gmtime(rows[i][0])))
    return rows, no_range, print_dropped


def load_history(path):
    """The names the history file carries, keyed by ticker. Absent file means none."""
    try:
        with open(path, encoding='utf-8') as fh:
            doc = json.load(fh)
    except FileNotFoundError:
        return {}
    except Exception as exc:                       # noqa: BLE001 - reported, not swallowed
        print('panel: history file %s is unreadable (%s); every name goes to the source'
              % (path, repr(exc)[:120]), file=sys.stderr)
        return {}
    names = doc.get('names') or {}
    keep = {}
    for t, rec in names.items():
        if isinstance(rec, dict) and rec.get('bars'):
            keep[t] = rec['bars']
    return keep


# a print that moves more than this many times either way and comes straight back is a bad tick
SPIKE = 3.0


def fetch_raw(ticker, cache_dir, retries=4, timeout=25):
    """Return the parsed Yahoo payload for one ticker, using the cache when present."""
    if cache_dir:
        path = os.path.join(cache_dir, '%s.json' % ticker)
        if os.path.exists(path) and os.path.getsize(path) > 200:
            try:
                with open(path, 'rb') as fh:
                    return json.loads(fh.read())
            except ValueError:
                raise PanelBuildError('CACHE_CORRUPT: %s is not valid JSON' % path)
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/%s.CA'
           '?range=20y&interval=1d&events=div%%2Csplits' % ticker)
    last = None
    notfound = 0
    for attempt in range(retries):
        retry_after = None
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
            payload = json.loads(body)
            if cache_dir:
                os.makedirs(cache_dir, exist_ok=True)
                tmp = os.path.join(cache_dir, '.%s.tmp' % ticker)
                with open(tmp, 'wb') as fh:
                    fh.write(body)
                os.replace(tmp, os.path.join(cache_dir, '%s.json' % ticker))
            return payload
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                # Yahoo answers 404 intermittently for a ticker it does serve: GTWL came back
                # 404 inside the 2026-12-22 panel build and 4,977 bars on the next single
                # request, which dropped a real series out of the panel and the levels. A 404
                # gets its own short retry before the series is called absent; the retry is
                # short so the genuinely absent names (81 of them) do not stretch the build.
                notfound += 1
                if notfound < 2:
                    time.sleep(0.8 + random.random())
                    continue
                raise PanelBuildError('NO_SERIES: %s has no Yahoo series (404 on %d attempts)'
                                      % (ticker, notfound))
            last = 'HTTP %s' % exc.code
            if exc.code == 429 and exc.headers:
                retry_after = exc.headers.get('Retry-After')
        except Exception as exc:                      # noqa: BLE001 - retried below
            last = repr(exc)[:120]
        if attempt + 1 < retries:
            try:
                delay = min(30.0, max(0.0, float(retry_after))) if retry_after else min(30.0, 2.0 ** (attempt + 1))
            except (TypeError, ValueError):
                delay = min(30.0, 2.0 ** (attempt + 1))
            delay += random.random()
            if last == 'HTTP 429':
                print('panel: Yahoo rate-limited %s; retry %d/%d in %.1fs' %
                      (ticker, attempt + 1, retries - 1, delay), file=sys.stderr)
            time.sleep(delay)
    raise PanelBuildError('FETCH_FAILED: %s after %d attempts (%s)' % (ticker, retries, last))


def extract(payload, ticker):
    chart = payload.get('chart') or {}
    result = chart.get('result')
    if not result:
        raise PanelBuildError('NO_SERIES: %s returned no data (%s)' % (ticker, chart.get('error')))
    block = result[0]
    stamps = block.get('timestamp') or []
    quote = (block.get('indicators') or {}).get('quote') or [{}]
    q = quote[0]
    rows = []
    for i, ts in enumerate(stamps):
        close = q.get('close', [None] * len(stamps))[i]
        if close is None:
            continue
        rows.append([ts,
                     q['open'][i] if q.get('open') else close,
                     q['high'][i] if q.get('high') else close,
                     q['low'][i] if q.get('low') else close,
                     close,
                     q['volume'][i] or 0 if q.get('volume') else 0])
    rows.sort(key=lambda r: r[0])
    splits = sorted((block.get('events') or {}).get('splits', {}).values(), key=lambda s: s['date'])
    # A name that has traded for years cannot have a handful of bars: a payload like that is
    # a truncated fetch, not a new listing, and it must fail loudly instead of sliding under
    # the 60-bar floor and disappearing from levels without a word (GTWL, 2026-12-22).
    meta = block.get('meta') or {}
    first_trade = meta.get('firstTradeDate')
    if first_trade:
        age_years = (time.time() - first_trade) / (365.25 * 86400)
        if age_years > 2 and len(rows) < 200:
            raise PanelBuildError('FETCH_SHORT: %s first traded %s but the payload carries only %d bars'
                                  % (ticker, time.strftime('%Y-%m-%d', time.gmtime(first_trade)), len(rows)))
    return rows, splits


def splice(rows, idx, factor):
    for row in rows[:idx]:
        for k in (1, 2, 3, 4):
            if row[k] is not None:
                row[k] = row[k] / factor
        row[5] = row[5] * factor


def repair(rows, splits, ticker):
    """Apply the three correction rules. Returns the action log for this ticker."""
    log = []

    def gaps():
        out = []
        for i in range(1, len(rows)):
            if rows[i - 1][4] > 0 and rows[i][4] > 0:
                factor = rows[i - 1][4] / rows[i][4]
                if factor >= 1.15:
                    out.append((i, factor))
        return out

    for split in splits:
        ratio = split['numerator'] / split['denominator']
        date = split['date']
        candidates = [(i, f) for i, f in gaps()
                      if abs(rows[i][0] - date) <= 25 * 86400 and abs(f / ratio - 1) <= 0.25]
        if candidates:
            i, factor = min(candidates, key=lambda x: abs(rows[x[0]][0] - date))
            splice(rows, i, factor)
            log.append((ticker, rows[i][0], 'listed_split_spliced', round(factor, 6)))
        else:
            log.append((ticker, date, 'listed_split_already_applied', round(ratio, 6)))

    for i, factor in gaps():
        ratio = nearest_ratio(factor, 0.025)
        if factor < 1.40 or ratio is None:
            continue
        nxt = rows[i + 1][4] / rows[i][4] - 1 if i + 1 < len(rows) else 0.0
        if abs(nxt) > 0.15:
            continue
        splice(rows, i, ratio)
        log.append((ticker, rows[i][0], 'unlisted_splice', round(ratio, 6)))

    for i in range(1, len(rows)):
        if rows[i - 1][4] <= 0 or rows[i][4] <= 0:
            continue
        jump = rows[i][4] / rows[i - 1][4]
        if jump < 1.40:
            continue
        ratio = nearest_ratio(jump, 0.025)
        if ratio is None:
            continue
        nxt = rows[i + 1][4] / rows[i][4] - 1 if i + 1 < len(rows) else 0.0
        if abs(nxt) > 0.15:
            continue
        for row in rows[:i]:
            for k in (1, 2, 3, 4):
                if row[k] is not None:
                    row[k] = row[k] * ratio
            row[5] = row[5] / ratio
        log.append((ticker, rows[i][0], 'reverse_split_spliced', round(ratio, 6)))
    return log


def residual_moves(rows, threshold):
    """Every remaining single-day move beyond +/-threshold.

    Returns (ts, move, kind): kind is 'spike' when the next bar reverses at
    least 90% of the move (a single bad print, e.g. EEII 2011-01-09: +4123%
    then -97.5%), otherwise 'gap'.
    """
    out = []
    for i in range(1, len(rows)):
        if rows[i - 1][4] > 0 and rows[i][4] > 0:
            move = rows[i][4] / rows[i - 1][4] - 1
            if abs(move) > threshold:
                kind = 'gap'
                if i + 1 < len(rows) and rows[i][4] > 0:
                    nxt = rows[i + 1][4] / rows[i][4] - 1
                    if abs(nxt) > 0.9 * abs(move) and (nxt > 0) != (move > 0):
                        kind = 'spike'
                out.append((rows[i][0], move, kind))
    return out


def read_tickers(args):
    if args.tickers_json:
        with open(args.tickers_json) as fh:
            data = json.load(fh)
        stocks = data.get('stocks') or data.get('rows') or []
        tickers = [s['ticker'] for s in stocks if s.get('ticker')]
    else:
        with open(args.tickers_file) as fh:
            tickers = [line.strip() for line in fh if line.strip()]
    if not tickers:
        raise PanelBuildError('NO_TICKERS: the ticker list is empty')
    # An EGX ticker is three to six capitals. Anything else that turns up in a session file
    # - an ISIN such as EGS3I0S1C019, or an instrument key such as EGS48271C018-EGP - is not
    # a ticker and must not become one in the panel, the page or the levels.
    good, rejected = [], []
    for t in tickers:
        (good if TICKER_RE.match(t) else rejected).append(t)
    if rejected:
        print('universe: %d key(s) rejected as not an EGX ticker: %s'
              % (len(rejected), ', '.join(sorted(set(rejected)))))
    if not good:
        raise PanelBuildError('NO_TICKERS: every key was rejected as not an EGX ticker')
    return sorted(set(good))


def write_panel(path, data):
    """Write atomically: a failed run never leaves a half-written panel behind."""
    directory = os.path.dirname(os.path.abspath(path)) or '.'
    os.makedirs(directory, exist_ok=True)
    gz = path.endswith('.gz')
    fd, tmp = tempfile.mkstemp(dir=directory, prefix='.panel-', suffix='.tmp')
    os.close(fd)
    try:
        if gz:
            _gz = gzip.GzipFile(filename='', mode='wb', fileobj=open(tmp, 'wb'), mtime=0)
            fh = __import__('io').TextIOWrapper(_gz, encoding='utf-8', newline='')
        else:
            fh = open(tmp, 'w', newline='')
        with fh:
            writer = csv.writer(fh)
            writer.writerow(['ticker', 'date', 'open', 'high', 'low', 'close', 'volume'])
            for ticker in sorted(data):
                for row in sorted(data[ticker], key=lambda r: r[0]):
                    day = time.strftime('%Y-%m-%d', time.gmtime(row[0]))
                    writer.writerow([ticker, day,
                                     '%.6f' % row[1], '%.6f' % row[2], '%.6f' % row[3], '%.6f' % row[4],
                                     int(row[5])])
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Build the corrected EGX daily panel from Yahoo.')
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--tickers-file', help='one ticker per line')
    src.add_argument('--tickers-json', help='platform session JSON with stocks[].ticker')
    ap.add_argument('--out', required=True, help='output path; .gz suffix gzips it')
    ap.add_argument('--cache-dir', default=None, help='reuse/store raw Yahoo payloads here')
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--residual-threshold', type=float, default=0.20,
                    help='report any remaining single-day move beyond this (default 0.20)')
    ap.add_argument('--strict', action='store_true',
                    help='fail instead of reporting when a residual move is found')
    ap.add_argument('--skips-out', default=None,
                    help='write why each name that produced no usable series was left out')
    ap.add_argument('--exchange-hlc', default='hlc_sessions.json',
                    help='historical exchange bulletin used to verify historical H/L/C/V')
    ap.add_argument('--current-session', default=None,
                    help='same-run session resolved from scanner timestamps; overrides HLC latest date for the current cutoff')
    ap.add_argument('--mubasher-out', default='mubasher-fallback.json',
                    help='ledger of the names the Mubasher fallback filled')
    ap.add_argument('--no-mubasher-fallback', action='store_true',
                    help='do not fill names the main source refused from Mubasher')
    ap.add_argument('--previous', default=None,
                    help='the ohlc.json of the last run: a name that had a series there and returns '
                         'nothing now is a fetch failure, not a delisting')
    ap.add_argument('--allow-partial', action='store_true',
                    help='write the panel even if some tickers failed to fetch')
    ap.add_argument('--history', default='history.json',
                    help='Mubasher history for the names the main source cannot serve')
    ap.add_argument('--range-missing-out', default='history-range-missing.json',
                    help='sessions carried with a close but no high/low, per name')
    ap.add_argument('--prints-dropped-out', default='history-prints-dropped.json',
                    help='sessions whose print was flattened to the previous close, per name')
    ap.add_argument('--max-lost-share', type=float, default=0.05,
                    help='stop the run when more than this share of the names that carried a series '
                         'last run come back empty (default 0.05 = five percent)')
    args = ap.parse_args(argv)

    tickers = read_tickers(args)
    data, failures, skipped, log = {}, [], [], []
    history = load_history(args.history)
    range_missing = {}
    prints_dropped = {}
    from_history = []

    def work(ticker):
        try:
            if ticker in history:
                # carried exactly as the source prints it: its series is not adjusted the way
                # the main source's is, so the split rules must not rewrite it
                rows, no_range, dropped = rows_from_history(history[ticker])
                if no_range:
                    range_missing[ticker] = no_range
                if dropped:
                    prints_dropped[ticker] = dropped
                from_history.append(ticker)
                splits = []
            else:
                payload = fetch_raw(ticker, args.cache_dir)
                rows, splits = extract(payload, ticker)
            if len(rows) < 60:
                raise PanelBuildError('SHORT_SERIES: %s has only %d bars' % (ticker, len(rows)))
            return ticker, rows, splits, None
        except PanelBuildError as exc:
            return ticker, None, None, str(exc)

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        for ticker, rows, splits, err in pool.map(work, tickers):
            if err:
                if err.startswith('NO_SERIES') or err.startswith('SHORT_SERIES'):
                    skipped.append(err)
                else:
                    failures.append(err)
                continue
            if ticker in history:
                pass          # no repair: the history is the source of record for this name
            else:
                log.extend(repair(rows, splits, ticker))
            data[ticker] = rows

    if from_history:
        print('panel: %d names carried from the history file (%s)%s'
              % (len(from_history), ', '.join(sorted(from_history)[:6]),
                 ' ...' if len(from_history) > 6 else ''))
    if range_missing:
        with open(args.range_missing_out, 'w', encoding='utf-8') as fh:
            json.dump({t: {'sessions': len(d), 'last': d[-1], 'dates': d[-20:]}
                       for t, d in sorted(range_missing.items())}, fh, indent=1)
        print('panel: %d names carry sessions with a close but no range -> %s'
              % (len(range_missing), args.range_missing_out))
    if prints_dropped:
        with open(args.prints_dropped_out, 'w', encoding='utf-8') as fh:
            json.dump(prints_dropped, fh, indent=1)
        print('panel: %d names had a bad print flattened to the previous close -> %s'
              % (len(prints_dropped), args.prints_dropped_out))

    # A name the source serves can still come back 404 inside a full build. Yahoo answers 404
    # intermittently while six requests are in flight: GTWL returned 404 twice in a row inside a
    # build and 4,977 bars to a single request a minute later, and the ledger records that 404 as
    # "the source has no series". So every NO_SERIES name gets one more attempt on its own, after
    # the rest of the universe is in and the burst has passed, before it is called absent.
    noseries = [e for e in skipped if e.startswith('NO_SERIES')]
    if noseries:
        time.sleep(3.0)
        still, recovered = [], []
        for err in noseries:
            ticker = err.split(':', 1)[1].strip().split(' ')[0]
            try:
                payload = fetch_raw(ticker, args.cache_dir)
                rows, splits = extract(payload, ticker)
                if len(rows) < 60:
                    raise PanelBuildError('SHORT_SERIES: %s has only %d bars' % (ticker, len(rows)))
            except PanelBuildError as exc:
                still.append(str(exc))
                continue
            log.extend(repair(rows, splits, ticker))
            data[ticker] = rows
            recovered.append('%s(%d)' % (ticker, len(rows)))
        skipped = [e for e in skipped if not e.startswith('NO_SERIES')] + still

    # Mubasher fallback (2026-12-24): the main source answers 404/429 for a slice of the
    # universe from the runner's address, and a whole session is lost because of it. Those
    # names still trade and Mubasher -- the FRA-licensed provider the history step already
    # uses -- serves them. Only names the main source refused are filled; a bar that came
    # from the main source is never replaced. Every Mubasher bar passes the same gates
    # fetch_history.py applies (V1-V4) and is checked against the exchange bulletin, and a
    # bar for a session the bulletin does not carry (still open) is never written.
    noseries = [e for e in skipped if e.startswith('NO_SERIES')]
    if noseries and not args.no_mubasher_fallback:
        try:
            import fetch_history as FH
        except Exception as exc:
            FH = None
            print('mubasher fallback: module unavailable (%s)' % exc)
        if FH is not None:
            exchange = {}
            try:
                doc = json.load(open(args.exchange_hlc, encoding='utf-8'))
                for sym, h in (doc.get('tickers') or {}).items():
                    exchange[sym] = {d: {'h': h['h'][i], 'l': h['l'][i], 'c': h['c'][i], 'v': h['v'][i]}
                                     for i, d in enumerate(h['d'])}
            except Exception as exc:
                print('mubasher fallback: no exchange rows (%s)' % exc)
            closed_days = set()
            for rows_by_day in exchange.values():
                closed_days.update(rows_by_day.keys())
            # Historical HLC entries still verify prior bars. The current-run cutoff comes
            # from the scanner session resolved before this build, never from the ledger's max date.
            date_to = args.current_session or (max(closed_days) if closed_days else None)
            if args.current_session:
                print('mubasher fallback: current-session cutoff from same-run scan: %s' % date_to)
            elif date_to:
                print('mubasher fallback: historical cutoff from HLC ledger: %s' % date_to)
            filled, empty, refused_bars, filled_rec, spiked = [], [], 0, {}, []
            for err in noseries:
                ticker = err.split(':', 1)[1].strip().split(' ')[0]
                if ticker in data:
                    continue
                try:
                    raw, ferr = FH.fetch(ticker)
                except Exception as exc:
                    raw, ferr = None, str(exc)
                if raw is None:
                    empty.append(ticker)
                    continue
                rec = FH.build(ticker, raw, exchange.get(ticker), None, date_to)
                refused_bars += len(rec.get('refused') or [])
                rows = []
                for b in rec.get('bars') or []:
                    if b.get('high') is None or b.get('low') is None:
                        continue          # the panel needs a range; a close-only bar is not usable
                    ts = calendar.timegm(time.strptime(b['date'], '%Y-%m-%d'))
                    rows.append([ts, b['open'], b['high'], b['low'], b['close'], b['volume'] or 0])
                rows.sort(key=lambda r: r[0])
                if len(rows) < 60:
                    empty.append(ticker)
                    continue
                # A single bar that jumps and is reversed by the next one is a data fault, not a
                # market move: refresh-signals.py rejects the whole panel over one of them, so
                # such a name is not filled at all (NCGC, SNFI, WATP carried one on 2026-01-05).
                spike = None
                if len(rows) >= 201:
                    win = rows[-201:]
                    for i in range(1, len(win) - 1):
                        a, b, c2 = win[i - 1][4], win[i][4], win[i + 1][4]
                        if a <= 0 or b <= 0:
                            continue
                        r1 = b / a - 1.0
                        r2 = c2 / b - 1.0
                        if abs(r1) >= 0.90 and r2 * r1 < 0 and abs(r2) >= 0.90:
                            spike = (time.strftime('%Y-%m-%d', time.gmtime(win[i][0])),
                                     round(r1 * 100, 1), round(r2 * 100, 1))
                            break
                if spike:
                    spiked.append((ticker, spike))
                    continue
                data[ticker] = rows
                filled.append(ticker)
                filled_rec[ticker] = {
                    'source': 'mubasher:companyPrices/chartData',
                    'bars': len(rows),
                    'first': rows[0][0] and time.strftime('%Y-%m-%d', time.gmtime(rows[0][0])),
                    'last': time.strftime('%Y-%m-%d', time.gmtime(rows[-1][0])),
                    'verified_by': 'exchange-bulletin' if exchange.get(ticker) else 'internal',
                    'refused_bars': len(rec.get('refused') or []),
                    'open_basis': 'previous_close',
                }
                skipped = [e for e in skipped if not e.startswith('NO_SERIES: ' + ticker)]
            print('mubasher fallback: %d of %d refused names filled, %d still empty, %d bars refused by the gates'
                  % (len(filled), len(noseries), len(empty), refused_bars))
            if filled:
                print('mubasher fallback filled: ' + ', '.join(sorted(filled)[:12])
                      + (' ...' if len(filled) > 12 else ''))
            if empty:
                print('mubasher fallback still empty: ' + ', '.join(sorted(empty)[:12])
                      + (' ...' if len(empty) > 12 else ''))
            if spiked:
                print('mubasher fallback refused a spiked series: '
                      + ', '.join('%s@%s' % (t, sp[0]) for t, sp in spiked[:6]))
            try:
                with open(args.mubasher_out, 'w', encoding='utf-8') as fh:
                    json.dump({'schema': 'mubasher-fallback-v1',
                               'generated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                               'closed_session': date_to,
                               'filled': filled_rec,
                               'refused_spike': {t: {'date': sp[0], 'move_pct': sp[1], 'reverse_pct': sp[2]}
                                                 for t, sp in spiked},
                               'still_empty': sorted(empty)}, fh, indent=1, ensure_ascii=False)
            except Exception as exc:
                print('mubasher fallback: ledger not written (%s)' % exc)
        print('second pass: %d of %d no-series names came back%s'
              % (len(recovered), len(noseries), (': ' + ', '.join(recovered)) if recovered else ''))

    hard = failures
    if hard and not args.allow_partial:
        raise PanelBuildError('PARTIAL_PULL: %d tickers failed to build, refusing to write. First: %s'
                              % (len(hard), hard[0]))
    if not data:
        raise PanelBuildError('EMPTY_PANEL: no ticker produced a series')

    residual, spikes = [], []
    for ticker in sorted(data):
        for ts, move, kind in residual_moves(data[ticker], args.residual_threshold):
            rec = (ticker, time.strftime('%Y-%m-%d', time.gmtime(ts)), round(move * 100, 1))
            (spikes if kind == 'spike' else residual).append(rec)

    if args.previous and os.path.exists(args.previous):
        # GTWL, 2026-12-22: a name with twenty years of history returned no series at all from
        # the runner and slid quietly out of the panel and the levels. A name that was in the
        # last run's ohlc and comes back empty is a fetch problem and must stop the run.
        try:
            with open(args.previous, encoding='utf-8') as fh:
                prev = set((json.load(fh).get('tickers') or {}).keys())
        except Exception:
            prev = set()
        lost = [s for s in skipped if s.split(':')[1].strip().split()[0] in prev] if prev else []
        if lost and not args.allow_partial:
            # One name that refuses is not a reason to lose the whole session: the exchange
            # closed, the other 200-odd names fetched, and a run that publishes nothing leaves
            # the page on yesterday. The name is absent from this session, which is honest, and
            # it is named here and in panel-skips.json. A wide failure is still fatal, because
            # that is a broken source rather than one stubborn ticker.
            share = len(lost) / float(max(1, len(prev)))
            detail = '%d of the %d names that carried a series last run returned nothing (%.1f%%): %s' % (
                len(lost), len(prev), share * 100, '; '.join(lost[:5]))
            if share > args.max_lost_share:
                from run_failure import record_failure
                record_failure('Build the panel', 'PANEL_SOURCE_GAP',
                               'حارس التغطية أوقف البانل: غابت %d من %d سلسلة كانت موجودة في التشغيل السابق (%.1f%%).' %
                               (len(lost), len(prev), share * 100),
                               {'missing_series': len(lost), 'previous_series': len(prev),
                                'missing_share_percent': round(share * 100, 1)})
                raise PanelBuildError('LOST_SERIES: ' + detail +
                                      ' - above the %.0f%% limit, so the source is broken, not one name'
                                      % (args.max_lost_share * 100))
            print('panel: LOST_SERIES within the limit, these names are absent from this session: ' + detail)

    if args.strict and skipped:
        raise PanelBuildError('UNUSABLE_SERIES: %d tickers have no usable series, first %s'
                              % (len(skipped), skipped[0]))
    if args.strict and (residual or spikes):
        raise PanelBuildError('RESIDUAL_MOVE: %d single-day moves beyond %.0f%% remain, first %s %s %.1f%%'
                              % (len(residual), args.residual_threshold * 100, *residual[0]))

    write_panel(args.out, data)

    if args.skips_out:
        # the coverage ledger reads this: every name in the universe that produced no series,
        # with the reason the fetch gave, so the count adds up without anyone guessing
        why = {}
        for err in skipped + failures:
            head, _, rest = err.partition(':')
            tick = rest.strip().split()[0] if rest.strip() else ''
            if tick:
                why[tick] = {'code': head.strip(), 'detail': rest.strip()[:160]}
        with open(args.skips_out, 'w', encoding='utf-8') as fh:
            json.dump({'universe': sorted(tickers), 'skipped': why}, fh, indent=1, ensure_ascii=False)
        print('skips: %d names without a usable series -> %s' % (len(why), args.skips_out))
        # The next run's history fallback reads this before the panel is built, so a name the
        # main source dropped today is asked of the second source tomorrow morning instead of
        # sitting absent until someone notices. Plain names, one per line, next to the skips
        # file; the commit step stages the whole tree, so it publishes itself.
        lost_path = os.path.join(os.path.dirname(args.skips_out) or '.', 'lost.txt')
        with open(lost_path, 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(sorted(why)) + ('\n' if why else ''))
        print('lost.txt: %d names for the next run history fallback -> %s' % (len(why), lost_path))

    rows_total = sum(len(v) for v in data.values())
    print('panel: %d tickers, %d rows -> %s' % (len(data), rows_total, args.out))
    print('actions: %d logged (%d spliced, %d already applied by Yahoo)'
          % (len(log), sum(1 for a in log if a[2] != 'listed_split_already_applied'),
             sum(1 for a in log if a[2] == 'listed_split_already_applied')))
    if skipped:
        print('unusable: %d tickers (no series or under 60 bars), first: %s' % (len(skipped), skipped[0]))
    if residual:
        print('residual gaps beyond %.0f%%: %d, largest %s %s %.1f%%'
              % (args.residual_threshold * 100, len(residual),
                 *max(residual, key=lambda r: abs(r[2]))))
    if spikes:
        print('single-bar spikes (bad prints, left untouched): %d, largest %s %s %.1f%%'
              % (len(spikes), *max(spikes, key=lambda r: abs(r[2]))))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except PanelBuildError as exc:
        try:
            from run_failure import record_failure, failure_path
            if not os.path.exists(failure_path()):
                record_failure('Build the panel', 'PANEL_BUILD_FAILED',
                               'السبب مش مسجل في هذا التشغيل', {})
        except Exception:
            pass
        print('BUILD FAILED: %s' % exc, file=sys.stderr)
        sys.exit(1)
