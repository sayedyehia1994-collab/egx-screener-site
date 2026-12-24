#!/usr/bin/env python3
"""Check that every data file the page reads carries the session it is supposed to.

The refresh chain only ever wrote four of the files at the repo root (signals,
indicators, ohlc, status). The rest arrive from other producers, each with its own
input, and a producer that ran from an older bar source still writes a fresh
`generated_at` over stale data. So the check reads the *session* each file carries
inside it - asof, session, session_date, last_bar or the per-ticker asof - never the
run timestamp, and compares it with the session the chain just produced.

It also compares that session with the calendar: the last trading day whose close plus two
hours has passed. Data behind the calendar is reported as session_missing - the case where no
run happened at all and every file still agrees with every other file.

Exit code 0 only when every required file is on that session. Anything else prints
one line per file saying what it carries, and exits 1, so a run cannot report success
while a layer the stock card reads is behind.
"""
import argparse
import datetime
import json
import os
import sys

# (file, session marker, required)
#   required = the stock card shows numbers from it, so a stale copy is a wrong number
MANIFEST = [
    ('signals.json',        'asof',        True),
    ('indicators.json',     'asof',        True),
    ('ohlc.json',           'asof',        True),
    ('probability.json',    'asof',        True),   # build-probability.py stamps asof; 'session' was never written
    ('charts.json',         'asof',        True),
    ('levels.json',         'ticker_asof', True),
    ('mcdx.json',           'last_bar',    True),
    ('market_summary.json', 'session_date', True),
    ('chart_guard.json',    'charts_asof', False),
    ('index_series.json',   'window_to',   True),    # the page draws the EGX30 line from it; it has a producer now
    ('hlc_sessions.json',   'last_session', False),
]


# The exchange closes at 14:30 Cairo. Two hours after that the session must have produced
# data; if it has not, the platform has to say so instead of serving yesterday as if it were
# today. GitHub's scheduled delivery is not a promise (on 2026-12-23 the 16:45 UTC slot never
# fired at all), so "nothing ran" is a state this check has to detect by itself, from the
# calendar, not from the files: a frozen status.json always agrees with itself.
CLOSE_HHMM = (14, 30)
GRACE_HOURS = 2
# EGX holidays (YYYY-MM-DD). No session is expected on these, so they are not "missing".
HOLIDAYS = (
)


def _cairo(now):
    """Cairo wall clock. zoneinfo carries the summer-time rule; the fixed offset is the floor."""
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo('Africa/Cairo'))
    except Exception:
        return now.astimezone(datetime.timezone(datetime.timedelta(hours=2)))


def _trading_day(d):
    # the exchange trades Sunday..Thursday; datetime.weekday() is Monday=0 .. Sunday=6
    return d.weekday() in (6, 0, 1, 2, 3) and d.isoformat() not in HOLIDAYS


def _deadline(d, tzinfo):
    return (datetime.datetime.combine(d, datetime.time(*CLOSE_HHMM), tzinfo=tzinfo)
            + datetime.timedelta(hours=GRACE_HOURS))


def expected_session(now):
    """(session the data must carry now, when it was due, when the next one is due).

    The middle value is the instant this session's data had to exist; the last is the instant
    the following session's data is due, which the page compares against the clock so silence
    turns red without any workflow having to run.
    """
    c = _cairo(now)
    d = c.date()
    if c < _deadline(d, c.tzinfo):
        d -= datetime.timedelta(days=1)
    while not _trading_day(d):
        d -= datetime.timedelta(days=1)
    nxt = d + datetime.timedelta(days=1)
    while not _trading_day(nxt):
        nxt += datetime.timedelta(days=1)
    utc = datetime.timezone.utc
    return (d.isoformat(), _deadline(d, c.tzinfo).astimezone(utc),
            _deadline(nxt, c.tzinfo).astimezone(utc))


def session_of(doc, marker):
    """Return the session date a file carries, or None when it carries none."""
    if not isinstance(doc, dict):
        return None
    if marker == 'ticker_asof':
        vals = []
        t = doc.get('tickers')
        if isinstance(t, dict):
            for v in t.values():
                if isinstance(v, dict) and isinstance(v.get('asof'), str):
                    vals.append(v['asof'])
        if vals:
            return max(vals)
        if isinstance(doc.get('asof'), str):
            return doc['asof']
        s = doc.get('sessions')
        if isinstance(s, list) and s:
            last = s[-1]
            if isinstance(last, dict):
                for k in ('date', 'd', 'session'):
                    if isinstance(last.get(k), str):
                        return last[k]
            elif isinstance(last, str):
                return last
        return None
    if marker == 'window_to':
        # index_series.json stamps the session as window.to; reading ticker_asof there reported
        # "no-session-marker" for a file that was current, so the check never verified it at all
        w = doc.get('window')
        if isinstance(w, dict):
            v = w.get('to')
            return v if isinstance(v, str) else None
        return None
    if marker == 'last_session':
        s = doc.get('sessions')
        if isinstance(s, list) and s:
            last = s[-1]
            if isinstance(last, dict):
                for k in ('date', 'd', 'session'):
                    if isinstance(last.get(k), str):
                        return last[k]
            elif isinstance(last, str):
                return last
        return None
    v = doc.get(marker)
    if isinstance(v, str):
        return v
    # an older copy of a file may carry its session under 'session'; accept it rather than
    # reporting "no-session-marker" for a file that is in fact on the right session
    if marker == 'asof':
        v = doc.get('session')
        return v if isinstance(v, str) else None
    return None


def _ts(v):
    """Parse the timestamps this repo writes, so they compare as instants."""
    try:
        return datetime.datetime.fromisoformat(str(v).replace('Z', '+00:00'))
    except Exception:
        return datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--expect', default=None,
                    help='session every file must carry (default: signals.json asof)')
    ap.add_argument('--out', default=None, help='write the result as JSON here')
    ap.add_argument('--status', default=None,
                    help='patch this status.json with the freshness block')
    ap.add_argument('--allow-missing', action='store_true',
                    help='a file that is not there is not a failure')
    ap.add_argument('--now', default=None,
                    help='treat this instant as now (tests): ISO 8601, e.g. 2026-12-23T15:00:00Z')
    a = ap.parse_args()

    expect = a.expect
    if not expect:
        try:
            with open(os.path.join(a.root, 'signals.json'), encoding='utf-8') as f:
                expect = json.load(f).get('asof')
        except Exception:
            expect = None
    if not expect:
        print('freshness: cannot tell which session to expect (no signals asof)')
        return 1

    now = datetime.datetime.now(datetime.timezone.utc)
    if a.now:
        now = datetime.datetime.fromisoformat(a.now.replace('Z', '+00:00'))
        if now.tzinfo is None:
            now = now.replace(tzinfo=datetime.timezone.utc)
    cal_session, cal_due, red_after = expected_session(now)

    # A producer that exits 3 has said "the exchange has not published this session yet".
    # That is a skip, not a stale layer: the file is behind because the document it is built
    # from does not exist, and calling it stale would turn an honest wait into a warning.
    pending = None
    pending_path = os.path.join(a.root, 'market-summary-pending.json')
    if os.path.exists(pending_path):
        try:
            with open(pending_path, encoding='utf-8') as fh:
                pend = json.load(fh)
            if pend.get('session') == expect:
                pending = pend.get('session')
        except Exception:
            pending = None

    files, stale, missing = {}, [], []
    for name, marker, required in MANIFEST:
        path = os.path.join(a.root, name)
        if not os.path.exists(path):
            files[name] = {'session': None, 'state': 'missing', 'required': required}
            if required and not a.allow_missing:
                missing.append(name)
            continue
        try:
            with open(path, encoding='utf-8') as f:
                doc = json.load(f)
        except Exception as e:
            files[name] = {'session': None, 'state': 'unreadable', 'required': required,
                           'error': str(e)[:120]}
            if required:
                stale.append(name)
            continue
        got = session_of(doc, marker)
        if got is None:
            state = 'no-session-marker'
        elif got == expect:
            state = 'fresh'
        elif got < expect:
            state = 'behind'
        else:
            state = 'ahead'
        if state == 'behind' and name == 'market_summary.json' and pending:
            state = 'skipped'
        files[name] = {'session': got, 'state': state, 'required': required,
                       'marker': marker}
        if required and state not in ('fresh', 'skipped'):
            stale.append(name)

    ok = not stale and not missing
    # Silence is not green: if the session the calendar says is due has not reached the data,
    # no run produced it. The files agree with each other, which is exactly why this has to be
    # compared against the calendar and not against signals.json's own asof.
    session_missing = bool(cal_session and expect and expect < cal_session)
    state = 'session_missing' if session_missing else ('ok' if ok else 'stale_layers')
    ok = ok and not session_missing
    for name, _m, _r in MANIFEST:
        v = files[name]
        flag = 'ok  ' if v['state'] == 'fresh' else 'STALE'
        print('%-22s %s %-8s carries %s' % (name, flag, v['state'], v['session']))
    print('expected session %s -> %s' % (expect, 'all files on it' if ok else 'BEHIND'))
    if session_missing:
        print('SESSION MISSING: the data carries %s, the calendar expects %s (due %s) '
              '- no run produced that session' % (expect, cal_session,
                                                  cal_due.isoformat(timespec='seconds')))
    print('calendar: expected %s, next deadline %s' % (cal_session,
                                                       red_after.isoformat(timespec='seconds')))

    result = {
        'expected': expect,
        'checked_at': now.isoformat(timespec='seconds').replace('+00:00', 'Z'),
        'ok': ok,
        'state': state,
        'calendar_expected': cal_session,
        'data_session': expect,
        'red_after': red_after.isoformat(timespec='seconds').replace('+00:00', 'Z'),
        'stale': stale,
        'missing': missing,
        'files': files,
    }
    if a.out:
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=1, ensure_ascii=False)

    if a.status and os.path.exists(a.status):
        try:
            with open(a.status, encoding='utf-8') as f:
                st = json.load(f)
        except Exception:
            st = {}
        st['freshness'] = {k: result[k] for k in ('expected', 'checked_at', 'ok', 'state',
                                                  'calendar_expected', 'data_session',
                                                  'red_after', 'stale', 'missing')}
        st['freshness']['files'] = {n: {'session': v['session'], 'state': v['state']}
                                    for n, v in files.items()}
        # The reporter does not fix the result of the run it is reporting on. A run that
        # failed keeps saying failed here, however healthy the layers look: on 2026-12-24 the
        # panel build failed, the run recorded 'failed', and this step turned it back into
        # 'success' ten minutes later, so the page read a green line over a failed refresh.
        keep_failed = st.get('last_attempt_status') in ('failed', 'stale_layers')
        if session_missing:
            # the page must not show a green line over a session nobody produced
            st['last_attempt_status'] = 'session_missing'
        elif ok and not keep_failed:
            # every layer agrees, so this is the moment the data was last known good
            # 'success' is what index.html tests; the writer used to say 'ok', which made the
            # page's live-session branch unreachable on every good run
            st['last_attempt_status'] = 'success'
        if ok:
            # last_success_at is the last time the data was known good, which the freshness
            # check is the authority on; only the attempt status belongs to the run.
            prev = st.get('last_success_at')
            if prev is None or _ts(prev) < _ts(result['checked_at']):
                st['last_success_at'] = result['checked_at']
        elif st.get('last_attempt_status') in ('ok', 'success'):
            # the chain computed fine, but the page would still show a stale layer
            st['last_attempt_status'] = 'stale_layers'
        with open(a.status, 'w', encoding='utf-8') as f:
            json.dump(st, f, indent=1, ensure_ascii=False)
        print('status.json patched with the freshness block')

    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
