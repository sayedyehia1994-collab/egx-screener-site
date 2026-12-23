#!/usr/bin/env python3
"""Check that every data file the page reads carries the session it is supposed to.

The refresh chain only ever wrote four of the files at the repo root (signals,
indicators, ohlc, status). The rest arrive from other producers, each with its own
input, and a producer that ran from an older bar source still writes a fresh
`generated_at` over stale data. So the check reads the *session* each file carries
inside it - asof, session, session_date, last_bar or the per-ticker asof - never the
run timestamp, and compares it with the session the chain just produced.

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
    ('state.json',          'last_bar',    False),  # no producer anywhere; the card's chip is off until one exists
    ('market_summary.json', 'session_date', True),
    ('chart_guard.json',    'charts_asof', False),
    ('index_series.json',   'window_to',   False),   # the file carries window.to, never a ticker asof
    ('hlc_sessions.json',   'last_session', False),
]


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
    for name, _m, _r in MANIFEST:
        v = files[name]
        flag = 'ok  ' if v['state'] == 'fresh' else 'STALE'
        print('%-22s %s %-8s carries %s' % (name, flag, v['state'], v['session']))
    print('expected session %s -> %s' % (expect, 'all files on it' if ok else 'BEHIND'))

    result = {
        'expected': expect,
        'checked_at': datetime.datetime.now(datetime.timezone.utc)
                      .isoformat(timespec='seconds').replace('+00:00', 'Z'),
        'ok': ok,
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
        st['freshness'] = {k: result[k] for k in ('expected', 'checked_at', 'ok',
                                                  'stale', 'missing')}
        st['freshness']['files'] = {n: {'session': v['session'], 'state': v['state']}
                                    for n, v in files.items()}
        if ok:
            # every layer agrees, so this is the moment the data was last known good
            # 'success' is what index.html tests; the writer used to say 'ok', which made the
            # page's live-session branch unreachable on every good run
            st['last_attempt_status'] = 'success'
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
