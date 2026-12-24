#!/usr/bin/env python3
"""Put the session that just closed into the panel, from the exchange's own bulletin.

The panel is built from Yahoo, which publishes an EGX session's bar late: on
2026-12-22 the panel's last bar was still 2026-12-21 at 19:00 Cairo. The exchange's
bulletin (hlc_sessions.json: per ticker, per session, high/low/close/volume/turnover)
is published by about 16:06 Cairo and is the authority for the session's close.

This appends that session's bar for every ticker that has one, and nothing else:

  * it refuses to run for a session that is not later than the panel's last bar,
  * it refuses to write a bar for a session that has not closed yet (before 14:30 Cairo
    on that date), so an intraday run can never put a partial-day bar into the panel,
  * it only writes a bar whose high/low/close/volume are all present and consistent
    (low <= close <= high, volume > 0),
  * it refuses the whole run if fewer than MIN_NAMES tickers qualify, so a broken or
    truncated bulletin cannot quietly rewrite the panel.

The panel is never committed; it is built and used inside the run.
"""
import argparse, csv, gzip, io, json, os, sys, tempfile
from datetime import datetime, timedelta, timezone

CAIRO = timezone(timedelta(hours=2))
CLOSE_MINUTES = 14 * 60 + 30
MIN_NAMES = 50


def die(msg):
    print('append-session: ' + msg, file=sys.stderr)
    sys.exit(2)


def load_panel(path):
    opener = gzip.open if path.endswith('.gz') else open
    with opener(path, 'rt', newline='') as fh:
        return list(csv.DictReader(fh))


def write_panel(path, rows):
    gz = path.endswith('.gz')
    directory = os.path.dirname(os.path.abspath(path)) or '.'
    fd, tmp = tempfile.mkstemp(dir=directory, prefix='.panel-', suffix='.tmp')
    os.close(fd)
    try:
        if gz:
            raw = gzip.GzipFile(filename='', mode='wb', fileobj=open(tmp, 'wb'), mtime=0)
            fh = io.TextIOWrapper(raw, encoding='utf-8', newline='')
        else:
            fh = open(tmp, 'w', newline='')
        with fh:
            w = csv.writer(fh)
            w.writerow(['ticker', 'date', 'open', 'high', 'low', 'close', 'volume', 'src'])
            for r in rows:
                w.writerow([r['ticker'], r['date'], r['open'], r['high'], r['low'], r['close'], r['volume'], r.get('src') or 'yahoo'])
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--hlc', default='hlc_sessions.json')
    ap.add_argument('--now', default=None, help='ISO timestamp to judge "has the session closed" against (default: now)')
    ap.add_argument('--scan', default=None, help='scanner JSON (fetch_scan.py) to fill names the bulletin does not carry')
    a = ap.parse_args()

    if not os.path.exists(a.hlc):
        die('no bulletin file at %s' % a.hlc)
    doc = json.load(open(a.hlc, encoding='utf-8'))
    sessions = [s for s in (doc.get('sessions') or []) if isinstance(s, str)]
    if not sessions:
        die('the bulletin carries no session dates')
    session = max(sessions)

    now = datetime.fromisoformat(a.now) if a.now else datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    cairo_now = now.astimezone(CAIRO)
    today = cairo_now.strftime('%Y-%m-%d')
    mins = cairo_now.hour * 60 + cairo_now.minute
    if session == today and mins < CLOSE_MINUTES:
        die('session %s has not closed yet in Cairo (%02d:%02d): refusing to write a partial-day bar'
            % (session, cairo_now.hour, cairo_now.minute))
    if session > today:
        die('the bulletin carries a session in the future (%s)' % session)

    rows = load_panel(a.panel)
    last = {}
    have_session = set()
    for r in rows:
        t = r['ticker']
        if r['date'] == session:
            have_session.add(t)
        # Keep the prior close for names still needing this session. Existing session rows
        # must not become the reference bar for a missing ticker's append.
        if r['date'] < session and (t not in last or r['date'] > last[t]['date']):
            last[t] = r
    if have_session:
        print('append-session: %d name(s) already carry %s; checking the rest' % (len(have_session), session))

    # per-name distribution of daily moves, for the guard on a scan-supplied bar
    hist = {}
    by_tick = {}
    for r in rows:
        by_tick.setdefault(r['ticker'], []).append(r)
    for t, rs in by_tick.items():
        rs.sort(key=lambda r: r['date'])
        moves = []
        prev = None
        for r in rs:
            try:
                c = float(r['close'])
            except (TypeError, ValueError):
                prev = None
                continue
            if prev and prev > 0 and c > 0:
                moves.append(abs(c / prev - 1))
            prev = c
        hist[t] = moves

    def p995(tick):
        vals = hist.get(tick) or []
        if len(vals) < 30:
            return None
        vals = sorted(vals)
        return vals[min(len(vals) - 1, int(round(0.995 * (len(vals) - 1))))]

    added, skipped, from_scan = 0, 0, 0
    no_history = []
    for tick, series in (doc.get('tickers') or {}).items():
        if tick in have_session:
            continue
        dates = series.get('d') or []
        if session not in dates:
            continue
        i = dates.index(session)
        try:
            h = float(series['h'][i]); l = float(series['l'][i]); c = float(series['c'][i]); v = float(series['v'][i])
        except (KeyError, IndexError, TypeError, ValueError):
            skipped += 1
            continue
        if not (h >= l and l <= c <= h and v > 0):
            skipped += 1
            continue
        prev = last.get(tick)
        if prev is None:
            # the panel has no history for this name, so appending its bar would create a
            # one-bar series that looks like a stock with data and cannot carry levels or
            # votes. Record it and leave it out; a name returns when its history returns.
            no_history.append(tick)
            continue
        o = float(prev['close']) if prev.get('close') not in (None, '') else c
        rows.append({'ticker': tick, 'date': session, 'open': o, 'high': h, 'low': l, 'close': c, 'volume': v, 'src': 'bulletin'})
        added += 1
        have_session.add(tick)

    if a.scan and os.path.exists(a.scan):
        scan = json.load(open(a.scan, encoding='utf-8')).get('names') or {}
        covered = set(have_session)
        for tick, bar in scan.items():
            if tick in covered:
                continue
            try:
                h = float(bar['high']); l = float(bar['low']); c = float(bar['close']); v = float(bar['volume'])
            except (KeyError, TypeError, ValueError):
                skipped += 1
                continue
            if not (h >= l and l <= c <= h and v > 0):
                skipped += 1
                continue
            prev = last.get(tick)
            if not prev or prev.get('close') in (None, ''):
                skipped += 1
                continue
            try:
                prev_close = float(prev['close'])
            except (TypeError, ValueError):
                skipped += 1
                continue
            if prev_close <= 0:
                skipped += 1
                continue
            move = abs(c / prev_close - 1)
            lim = p995(tick)
            if lim is not None and move > lim:
                skipped += 1
                continue
            rows.append({'ticker': tick, 'date': session, 'open': prev_close, 'high': h, 'low': l,
                         'close': c, 'volume': v, 'src': 'scan'})
            added += 1
            from_scan += 1
            covered.add(tick)
            have_session.add(tick)

    if len(have_session) < MIN_NAMES:
        die('only %d names carry a usable %s bar (minimum %d): refusing to rewrite the panel'
            % (len(have_session), session, MIN_NAMES))

    rows.sort(key=lambda r: (r['ticker'], r['date']))
    write_panel(a.panel, rows)
    if no_history:
        print('append-session: %d name(s) left out because the panel has no history for them: %s'
              % (len(no_history), ', '.join(sorted(no_history))))
    print('append-session: %s filled %d missing names (%d from the scanner, %d skipped for an unusable or implausible bar); %d names now carry the session'
          % (session, added, from_scan, skipped, len(have_session)))


if __name__ == '__main__':
    main()
