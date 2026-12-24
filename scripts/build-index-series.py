#!/usr/bin/env python3
"""Append the newly closed EGX30 session to index_series.json from Mubasher daily OHLC.

The existing Yahoo hourly history is intentionally preserved. This adds only dates after the
file's current end, so the source boundary is explicit and historical rows are never rewritten.
"""
import argparse
import datetime as dt
import json
import math
import os
import random
import sys
import time
import urllib.error
import urllib.request

API_URL = 'https://www.mubasher.info/api/v1/tadawuly/companyPrices/chartData?symbol=EGX30'
REFERER = 'https://www.mubasher.info/markets/EGX/indices/EGX30'
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0 Safari/537.36')
RETRIES = 4


def _status(path, state, session=None, reason=None, http_status=None, attempts=0,
            provider_session=None, added=0):
    if not path:
        return
    out = {
        'provider': 'Mubasher',
        'symbol': 'EGX30',
        'state': state,
        'session_requested': session,
        'provider_session': provider_session,
        'added': added,
        'attempts': attempts,
    }
    if reason:
        out['reason'] = reason
    if http_status is not None:
        out['http_status'] = http_status
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _retry_delay(attempt, retry_after=None):
    if retry_after:
        try:
            return min(30.0, max(0.0, float(retry_after))) + random.random()
        except (TypeError, ValueError):
            pass
    return min(30.0, 2.0 ** (attempt + 1)) + random.random()


def fetch():
    """Return (payload, error_code, attempts). Error text from the provider is not propagated."""
    last_code = None
    attempts = 0
    for attempt in range(RETRIES):
        attempts = attempt + 1
        retry_after = None
        req = urllib.request.Request(API_URL, headers={
            'User-Agent': UA,
            'Accept': 'application/json',
            'Referer': REFERER,
        })
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                doc = json.load(response)
            status = doc.get('status')
            data = doc.get('data')
            if status == 200 and isinstance(data, list):
                return doc, None, attempt + 1
            last_code = 'provider_status_%s' % (status if status is not None else 'missing')
            if isinstance(status, int) and 400 <= status < 500:
                break
        except urllib.error.HTTPError as exc:
            last_code = 'http_%d' % exc.code
            if exc.code in (400, 404):
                break
            retry_after = exc.headers.get('Retry-After') if exc.headers else None
        except urllib.error.URLError as exc:
            # Preserve only the error type, not provider-supplied body or instructions.
            last_code = 'url_error'
            retry_after = None
        except Exception as exc:
            last_code = type(exc).__name__
            retry_after = None
        if attempt + 1 < RETRIES:
            delay = _retry_delay(attempt, locals().get('retry_after'))
            print('index series: Mubasher request %s; retry %d/%d in %.1fs' %
                  (last_code, attempt + 1, RETRIES - 1, delay), file=sys.stderr)
            time.sleep(delay)
    return None, last_code or 'unreachable', attempts


def _number(value):
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def rows_from_feed(doc):
    """Parse Mubasher's daily chartData response into complete EGX30 session rows."""
    data = doc.get('data') if isinstance(doc, dict) else None
    if not isinstance(data, list):
        return {}
    out = {}
    utc = dt.timezone.utc
    for record in data:
        try:
            timestamp = int(record['time'])
            day = dt.datetime.fromtimestamp(timestamp, utc).date().isoformat()
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            continue
        o = _number(record.get('open'))
        h = _number(record.get('highPrice'))
        l = _number(record.get('lowPrice'))
        c = _number(record.get('closePrice'))
        if None in (o, h, l, c) or min(o, h, l, c) <= 0:
            continue
        # Mubasher emits full daily OHLC. Keep the complete bar only when its traded range
        # contains the close. Open may be the prior close and can sit outside that range.
        if h < l or c < l - 0.015 or c > h + 0.015:
            continue
        out[day] = {
            'd': day,
            'o': round(o, 1),
            'h': round(h, 1),
            'l': round(l, 1),
            'c': round(c, 1),
            'hb': 1,
            'thin': False,
            'source': 'mubasher_daily',
        }
    return out


def _write(path, raw, doc):
    out = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
    if out == raw:
        return False
    directory = os.path.dirname(os.path.abspath(path)) or '.'
    os.makedirs(directory, exist_ok=True)
    fd, tmp = __import__('tempfile').mkstemp(dir=directory, prefix='.index-series-', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(out)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--out', default=None, help='default: <root>/index_series.json')
    ap.add_argument('--session', default=None,
                    help='closed session this run is for; no future session is invented')
    ap.add_argument('--feed-file', default=None,
                    help='read a saved Mubasher response instead of fetching (replay/tests)')
    ap.add_argument('--source-status', default='/tmp/index-series-source.json',
                    help='write a compact provider outcome for status.json (default: /tmp/index-series-source.json)')
    a = ap.parse_args()

    path = a.out or os.path.join(a.root, 'index_series.json')
    try:
        with open(path, encoding='utf-8') as f:
            raw = f.read()
        doc = json.loads(raw)
    except Exception as exc:
        _status(a.source_status, 'failed', a.session, 'index_series_unreadable')
        raise SystemExit('index series: cannot read existing file (%s)' % type(exc).__name__)

    if a.feed_file:
        try:
            with open(a.feed_file, encoding='utf-8') as f:
                payload = json.load(f)
        except Exception as exc:
            _status(a.source_status, 'failed', a.session, 'feed_file_unreadable')
            raise SystemExit('index series: cannot read feed file (%s)' % type(exc).__name__)
        attempts = 0
        error = None
    else:
        payload, error, attempts = fetch()

    if payload is None:
        reason = error or 'provider_unavailable'
        _status(a.source_status, 'unavailable', a.session, reason, attempts=attempts)
        print('index series: Mubasher daily feed unavailable (%s); index_series.json left unchanged' % reason,
              file=sys.stderr)
        return 0

    feed = rows_from_feed(payload)
    if not feed:
        _status(a.source_status, 'empty_feed', a.session, 'no_valid_daily_ohlc', attempts=attempts)
        print('index series: Mubasher response carried no valid daily OHLC; index_series.json left unchanged',
              file=sys.stderr)
        return 0

    rows = doc.get('sessions') or []
    have = set(r.get('d') for r in rows)
    last = max(have) if have else None
    provider_last = max(feed)
    if a.session and a.session in have:
        _status(a.source_status, 'already_current', a.session, attempts=attempts,
                provider_session=provider_last)
        print('index series: file already contains requested session %s' % a.session)
        return 0

    added = [feed[d] for d in sorted(feed) if d not in have and (last is None or d > last)
             and (not a.session or d <= a.session)]
    if a.session and a.session not in feed and a.session not in have:
        _status(a.source_status, 'missing_session', a.session, 'no_bar_for_requested_session',
                attempts=attempts, provider_session=provider_last)
        print('index series: Mubasher has no bar for requested session %s (latest %s); file unchanged' %
              (a.session, provider_last), file=sys.stderr)
        return 0
    if a.session and last and a.session <= last and a.session not in have:
        _status(a.source_status, 'gap_before_end', a.session, 'append_only_file_has_later_session',
                attempts=attempts, provider_session=provider_last)
        print('index series: requested session %s is absent before the file end %s; append-only file unchanged' %
              (a.session, last), file=sys.stderr)
        return 0
    if not added:
        _status(a.source_status, 'already_current', a.session, attempts=attempts,
                provider_session=provider_last)
        print('index series: nothing to add; file already reaches %s (Mubasher reaches %s)' %
              (last or 'nothing', provider_last))
        return 0

    rows.extend(added)
    rows.sort(key=lambda r: r['d'])
    doc['sessions'] = rows
    window = doc.get('window') or {}
    doc['window'] = {
        'from': window.get('from') or rows[0]['d'],
        'to': rows[-1]['d'],
        'sessions': len(rows),
    }
    doc['thin_sessions'] = [r['d'] for r in rows if r.get('thin')]

    # Preserve the historical source and record the daily-feed cutover without relabeling
    # any existing Yahoo rows.
    source_ranges = doc.get('source_ranges') or {}
    if 'yahoo' not in source_ranges:
        source_ranges['yahoo'] = {
            'provider': 'Yahoo Finance',
            'frequency': '60m',
            'from': window.get('from') or rows[0]['d'],
            'through': last,
        }
    mub = source_ranges.get('mubasher') or {
        'provider': 'Mubasher Info',
        'frequency': 'daily',
        'from': added[0]['d'],
    }
    mub['through'] = rows[-1]['d']
    source_ranges['mubasher'] = mub
    doc['source_ranges'] = source_ranges
    doc['source'] = 'Mixed history: Yahoo ^CASE30 60m through %s; Mubasher EGX30 daily OHLC from %s onward' % (
        source_ranges['yahoo'].get('through') or 'unknown', mub['from'])
    doc['caveat'] = ('Existing Yahoo historical rows are unchanged. Appended sessions use Mubasher daily OHLC; '
                     'the pre-cutover thin Yahoo sessions remain listed and excluded from return calculations.')
    doc['source_note_ar'] = ('احتُفظ بالتاريخ السابق كما هو من ياهو حتى %s؛ والجلسات المضافة من %s فصاعدًا '
                             'من OHLC اليومي لمباشر.' %
                             (source_ranges['yahoo'].get('through') or 'غير معروف', mub['from']))

    changed = _write(path, raw, doc)
    _status(a.source_status, 'updated' if changed else 'already_current', a.session,
            attempts=attempts, provider_session=provider_last, added=len(added))
    print('index series: appended %d Mubasher daily session(s) %s..%s; now reaches %s over %d sessions' %
          (len(added), added[0]['d'], added[-1]['d'], rows[-1]['d'], len(rows)))
    for row in added:
        print('  %s o %.1f h %.1f l %.1f c %.1f (Mubasher daily)' %
              (row['d'], row['o'], row['h'], row['l'], row['c']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
