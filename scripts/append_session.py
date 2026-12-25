#!/usr/bin/env python3
"""Append same-run scanner bars to a panel after the session identities agree.

The caller resolves the session from current scanner timestamps. This module never reads
hlc_sessions.json to choose a session. It refuses to modify the panel if the panel's newest
bar is from another session.
"""
import argparse
import csv
import gzip
import io
import json
import math
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from run_failure import record_failure

CAIRO = ZoneInfo('Africa/Cairo')
CLOSE_MINUTES = 14 * 60 + 30
MIN_NAMES = 50


def die(code, summary, details=None, status=2):
    record_failure('Put the closed session into the panel', code, summary, details or {})
    print('append-session: ' + summary, file=sys.stderr)
    raise SystemExit(status)


def load_panel(path):
    opener = gzip.open if path.endswith('.gz') else open
    with opener(path, 'rt', newline='', encoding='utf-8') as fh:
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
            fh = open(tmp, 'w', newline='', encoding='utf-8')
        with fh:
            writer = csv.writer(fh)
            # The panel carries six columns, plus a source column only if it already had one.
            # An appended row is never labelled 'yahoo': that source no longer exists on this
            # platform, and a row that claimed it would be a lie the gate cannot see.
            cols = ['ticker', 'date', 'open', 'high', 'low', 'close', 'volume']
            if any('src' in (r or {}) for r in rows):
                cols.append('src')
            writer.writerow(cols)
            for row in rows:
                out = [row['ticker'], row['date'], row['open'], row['high'], row['low'],
                       row['close'], row['volume']]
                if len(cols) == 8:
                    out.append(row.get('src') or 'exchange')
                writer.writerow(out)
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
    ap.add_argument('--session-file', required=True, help='resolved from this run\'s scan timestamps')
    ap.add_argument('--scan', required=True, help='same-run scan response')
    ap.add_argument('--now', help='ISO timestamp for deterministic tests')
    a = ap.parse_args()

    try:
        session_record = json.load(open(a.session_file, encoding='utf-8'))
        scan_doc = json.load(open(a.scan, encoding='utf-8'))
        rows = load_panel(a.panel)
    except Exception:
        die('SESSION_INPUT_UNREADABLE', 'مدخلات الجلسة أو البانل مش مقروءة؛ مفيش تعديل اتعمل.', {})

    session = session_record.get('session')
    scan_session = scan_doc.get('session_date') or scan_doc.get('session')
    if not isinstance(session, str) or scan_session != session:
        die('SESSION_SOURCE_CONFLICT', 'سجل الجلسة والمسح في هذا التشغيل مش متفقين؛ مفيش تعديل اتعمل.',
            {'resolved_session': session, 'scan_session': scan_session})
    dates = [str(row.get('date') or '')[:10] for row in rows if row.get('date')]
    panel_session = max(dates) if dates else None
    if panel_session != session:
        die('PANEL_SESSION_MISMATCH',
            f'البانل على جلسة {panel_session or "غير معروفة"} والمسح على جلسة {session}؛ السلسلة اتوقفت ومفيش شموع هتتخلط.',
            {'panel_session': panel_session, 'scan_session': session})

    now = datetime.fromisoformat(a.now) if a.now else datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    cairo_now = now.astimezone(CAIRO)
    today = cairo_now.date().isoformat()
    minutes = cairo_now.hour * 60 + cairo_now.minute
    if session > today:
        die('SESSION_FROM_FUTURE', 'الجلسة المحسومة أحدث من تاريخ التشغيل؛ مفيش تعديل اتعمل.',
            {'session': session, 'today_cairo': today})
    if session == today and minutes < CLOSE_MINUTES:
        die('SESSION_NOT_CLOSED', 'جلسة اليوم لسه مفتوحة؛ مفيش شمعة جزئية هتتكتب.',
            {'session': session, 'checked_at_cairo': cairo_now.isoformat()})

    scan_names = scan_doc.get('names') or {}
    have = {str(row.get('ticker') or '') for row in rows if str(row.get('date') or '')[:10] == session}
    previous = {}
    by_ticker = {}
    for row in rows:
        ticker = str(row.get('ticker') or '')
        if not ticker:
            continue
        by_ticker.setdefault(ticker, []).append(row)
        row_date = str(row.get('date') or '')[:10]
        if row_date < session and (ticker not in previous or row_date > previous[ticker]['date']):
            previous[ticker] = {'date': row_date, 'close': row.get('close')}

    moves = {}
    for ticker, series in by_ticker.items():
        series.sort(key=lambda row: str(row.get('date') or ''))
        values = []
        prev_close = None
        for row in series:
            try:
                close = float(row['close'])
            except (KeyError, TypeError, ValueError):
                prev_close = None
                continue
            if prev_close and prev_close > 0 and close > 0:
                values.append(abs(close / prev_close - 1))
            prev_close = close
        moves[ticker] = sorted(values)

    def p995(ticker):
        values = moves.get(ticker) or []
        if len(values) < 30:
            return None
        return values[min(len(values) - 1, int(round(0.995 * (len(values) - 1))))]

    added = skipped = 0
    for ticker, bar in scan_names.items():
        ticker = str(ticker)
        if ticker in have:
            continue
        # The scanner keeps per-name candle timestamps. A stale row is not a bar for this session.
        if bar.get('session_date') != session:
            continue
        try:
            high = float(bar['high']); low = float(bar['low'])
            close = float(bar['close']); volume = float(bar['volume'])
        except (KeyError, TypeError, ValueError):
            skipped += 1
            continue
        if not (high >= low and low <= close <= high and volume > 0):
            skipped += 1
            continue
        prior = previous.get(ticker)
        if not prior or prior.get('close') in (None, ''):
            skipped += 1
            continue
        prior_close = float(prior['close'])
        if prior_close <= 0:
            skipped += 1
            continue
        limit = p995(ticker)
        if limit is not None and abs(close / prior_close - 1) > limit:
            skipped += 1
            continue
        rows.append({'ticker': ticker, 'date': session, 'open': prior_close,
                     'high': high, 'low': low, 'close': close, 'volume': volume,
                     'src': 'scan'})
        have.add(ticker)
        added += 1

    if len(have) < MIN_NAMES:
        die('SESSION_COVERAGE_LOW',
            f'على جلسة {session} فيه {len(have)} سهم بس بشمعة صالحة، والحد الأدنى {MIN_NAMES}؛ البانل ما اتكتبش.',
            {'session': session, 'names_with_bars': len(have), 'minimum': MIN_NAMES, 'skipped': skipped})

    rows.sort(key=lambda row: (str(row.get('ticker') or ''), str(row.get('date') or '')))
    write_panel(a.panel, rows)
    print('append-session: %s, %d names already/finally carry the session; added %d from the same-run scan; skipped %d' %
          (session, len(have), added, skipped))
    return 0


if __name__ == '__main__':
    sys.exit(main())
