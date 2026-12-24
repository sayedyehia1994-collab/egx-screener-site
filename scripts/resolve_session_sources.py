#!/usr/bin/env python3
"""Resolve the current session from scanner reads made in this run.

The persisted HLC ledger is deliberately not consulted to select the current session.
"""
import argparse
import datetime as dt
import json
import re
import sys
from zoneinfo import ZoneInfo

from run_failure import record_failure

CAIRO = ZoneInfo('Africa/Cairo')
CLOSE_MINUTES = 14 * 60 + 30
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def session_from(doc):
    value = doc.get('session_date') or doc.get('session')
    if isinstance(value, str) and DATE_RE.fullmatch(value):
        return value
    return None


def fail(code, summary, details):
    record_failure('Resolve this run\'s session', code, summary, details)
    print(summary, file=sys.stderr)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scan', required=True, help='same-run compact scanner response')
    ap.add_argument('--out', required=True, help='write the resolved session record here')
    ap.add_argument('--session-text', required=True, help='write YYYY-MM-DD for existing workflow steps')
    ap.add_argument('--now', help='ISO timestamp for deterministic tests')
    a = ap.parse_args()
    try:
        scan = json.load(open(a.scan, encoding='utf-8'))
    except Exception:
        return fail('SESSION_SOURCE_UNREADABLE', 'مدخلات المسح في هذا التشغيل مش مقروءة؛ مفيش جلسة هتتخمن.', {})
    scan_session = session_from(scan)
    if not scan_session:
        return fail('SESSION_DATE_MISSING', 'طابع جلسة المسح ناقص؛ مفيش جلسة هتتخمن.',
                    {'scan_session': scan_session})
    try:
        now = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(CAIRO)
        if now.tzinfo is None:
            now = now.replace(tzinfo=CAIRO)
        now = now.astimezone(CAIRO)
        today = now.date().isoformat()
        minutes = now.hour * 60 + now.minute
    except Exception:
        return fail('CLOCK_UNREADABLE', 'وقت التشغيل غير واضح؛ الجلسة لم تتحدد.',
                    {'scan_session': scan_session})
    if scan_session > today:
        return fail('SESSION_FROM_FUTURE', 'طابع المسح أحدث من تاريخ التشغيل؛ السلسلة اتوقفت.',
                    {'scan_session': scan_session, 'today_cairo': today})
    if scan_session == today and minutes < CLOSE_MINUTES:
        return fail('SESSION_NOT_CLOSED', 'المسح على جلسة اليوم قبل إغلاقها؛ السلسلة اتوقفت بدل اعتماد شمعة جزئية.',
                    {'scan_session': scan_session, 'checked_at_cairo': now.isoformat()})
    result = {
        'session': scan_session,
        'scan_session': scan_session,
        'resolved_at': now.isoformat(timespec='seconds'),
        'selection_basis': 'same-run scanner timestamps; no HLC ledger lookup',
    }
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    with open(a.session_text, 'w', encoding='utf-8') as fh:
        fh.write(scan_session + '\n')
    print('same-run scanner response resolves to session %s' % scan_session)
    return 0


if __name__ == '__main__':
    sys.exit(main())
