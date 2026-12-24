#!/usr/bin/env python3
"""Append the verified session from this run to the HLC history ledger.

The current session comes from the run's scanner/panel agreement. Existing HLC content is
read only as append-only historical storage, never to choose the session for this run.
"""
import argparse
import csv
import gzip
import json
import math
import os
import sys
import tempfile
from datetime import datetime, timezone

from run_failure import record_failure


FIELDS = ('d', 'h', 'l', 'c', 'v', 't')


def fail(code, summary, details=None):
    record_failure('Write the HLC session ledger', code, summary, details or {})
    print(summary, file=sys.stderr)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--scan', required=True)
    ap.add_argument('--session-file', required=True)
    ap.add_argument('--out', default='hlc_sessions.json')
    a = ap.parse_args()
    try:
        session_record = json.load(open(a.session_file, encoding='utf-8'))
        scan = json.load(open(a.scan, encoding='utf-8'))
        session = session_record.get('session')
        scan_session = scan.get('session_date') or scan.get('session')
        if not isinstance(session, str) or scan_session != session:
            return fail('HLC_SESSION_CONFLICT', 'سجل الجلسة والمسح اختلفوا قبل كتابة سجل HLC؛ الملف القديم اتساب كما هو.',
                        {'resolved_session': session, 'scan_session': scan_session})
        opener = gzip.open if a.panel.endswith('.gz') else open
        with opener(a.panel, 'rt', newline='', encoding='utf-8') as fh:
            rows = list(csv.DictReader(fh))
    except Exception:
        return fail('HLC_INPUT_UNREADABLE', 'مدخلات سجل HLC مش مقروءة؛ الملف القديم اتساب كما هو.', {})

    panel_session = max((str(row.get('date') or '')[:10] for row in rows if row.get('date')), default=None)
    if panel_session != session:
        return fail('HLC_PANEL_CONFLICT',
                    f'البانل على جلسة {panel_session or "غير معروفة"} والمسح على جلسة {session}؛ سجل HLC ما اتكتبش.',
                    {'panel_session': panel_session, 'scan_session': session})

    latest = {}
    for row in rows:
        if str(row.get('date') or '')[:10] != session:
            continue
        ticker = str(row.get('ticker') or '').strip().upper()
        if not ticker:
            continue
        try:
            high = float(row['high']); low = float(row['low'])
            close = float(row['close']); volume = float(row['volume'])
        except (KeyError, TypeError, ValueError):
            continue
        if not (high >= low and low <= close <= high and volume >= 0):
            continue
        latest[ticker] = {'h': round(high, 4), 'l': round(low, 4), 'c': round(close, 4),
                          'v': int(round(volume)), 't': None}
    if len(latest) < 50:
        return fail('HLC_COVERAGE_LOW', f'جلسة {session} فيها {len(latest)} شمعة HLC صالحة فقط؛ السجل ما اتكتبش.',
                    {'session': session, 'names': len(latest), 'minimum': 50})

    if os.path.exists(a.out):
        try:
            doc = json.load(open(a.out, encoding='utf-8'))
        except Exception:
            return fail('HLC_HISTORY_UNREADABLE', 'سجل HLC التاريخي مش مقروء؛ مفيش استبدال هيحصل.', {})
    else:
        doc = {'schema_version': 1, 'layer': 'session-hlc-history', 'kind': 'HLC',
               'sessions': [], 'rules': {}, 'rejected': {}, 'tickers': {}, 'source_chain': {}}

    old_sessions = [d for d in doc.get('sessions', []) if isinstance(d, str)]
    if old_sessions and session < max(old_sessions):
        return fail('HLC_OUT_OF_ORDER', f'الجلسة {session} أقدم من آخر جلسة مسجلة {max(old_sessions)}؛ سجل HLC ما اتغيرش.',
                    {'session': session, 'latest_recorded': max(old_sessions)})

    already = session in old_sessions
    conflicts = []
    missing = []
    for ticker, bar in latest.items():
        series = (doc.get('tickers') or {}).get(ticker) or {}
        dates = series.get('d') or []
        if session not in dates:
            missing.append(ticker)
            continue
        i = dates.index(session)
        for key, value in bar.items():
            values = series.get(key) or []
            old = values[i] if i < len(values) else None
            if key == 't':
                continue
            if isinstance(value, (int, float)) and isinstance(old, (int, float)):
                if not math.isclose(float(value), float(old), rel_tol=0, abs_tol=0.0051):
                    conflicts.append(ticker)
                    break
            elif old != value:
                conflicts.append(ticker)
                break
    if conflicts:
        return fail('HLC_VALUE_CONFLICT',
                    f'جلسة {session} موجودة بقيم HLC مختلفة لـ{len(conflicts)} سهم؛ السجل ما اتكتبش.',
                    {'session': session, 'conflicting_tickers': sorted(set(conflicts))[:10]})
    if already and not missing:
        print('HLC ledger already records this same session and values: %s' % session)
        return 0

    doc.setdefault('sessions', [])
    doc.setdefault('tickers', {})
    doc.setdefault('source_chain', {})
    for ticker, bar in latest.items():
        if ticker not in doc['tickers']:
            doc['tickers'][ticker] = {field: [] for field in FIELDS}
        series = doc['tickers'][ticker]
        for field in FIELDS:
            series.setdefault(field, [None] * len(series.get('d') or []))
        if session in (series.get('d') or []):
            continue
        series['d'].append(session)
        for field in ('h', 'l', 'c', 'v', 't'):
            series[field].append(bar[field])

    if session not in old_sessions:
        doc['sessions'] = sorted(set(old_sessions + [session]))
    doc['schema_version'] = doc.get('schema_version') or 1
    doc['layer'] = 'session-hlc-history'
    doc['kind'] = 'HLC'
    doc['updated_at'] = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    doc.setdefault('rules', {})['current_session_basis'] = 'same-run panel/scanner session agreement; old HLC dates do not select the current session'
    doc['source_chain'][session] = {
        'built_at': doc['updated_at'],
        'chain': 'same-run verified panel; scanner fills only names whose per-name timestamp matches the resolved session',
        'session': session,
        'panel_rows': len(latest),
        'scan_names': len(scan.get('names') or {}),
        'turnover': 'not carried by the panel HLC output',
    }

    directory = os.path.dirname(os.path.abspath(a.out)) or '.'
    fd, tmp = tempfile.mkstemp(prefix='.hlc-', suffix='.tmp', dir=directory)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            json.dump(doc, fh, ensure_ascii=False, separators=(',', ':'))
            fh.write('\n')
        os.replace(tmp, a.out)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    print('HLC session ledger appended from the verified run: %s (%d tickers)' % (session, len(latest)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
