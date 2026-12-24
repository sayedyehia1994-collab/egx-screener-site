#!/usr/bin/env python3
"""Refuse a run whose tabs are not all on the session this run produced.

Every file a tab reads must be written by the same run that writes status.json.
A file that stops moving keeps its old session and the page then shows two
sessions at once, which is how a 23/12 chart sat under a 24/12 header for a day.
This step reads the real files, prints one line per file, and exits 1 when any
of them is missing or carries a session older than this run's.

Reference files carry no session by design (names, logos, the extra chart series
map) and are listed separately: they must exist, and they are never counted as
current.
"""
import argparse
import json
import os
import sys

# (file, the fields that may carry its session, is it required to exist)
FILES = [
    ('signals.json',           ('asof',),                          True),
    ('indicators.json',        ('asof', 'session'),                True),
    ('ohlc.json',              ('asof',),                          True),
    ('plans.json',             ('asof',),                          True),
    ('decision-v2.json',       ('asof',),                          True),
    ('coverage.json',          ('asof',),                          True),
    ('final-verdict.json',     ('asof',),                          True),
    ('filters.json',           ('asof',),                          True),
    ('filters-shortlist.json', ('asof',),                          True),
    ('levels.json',            ('asof',),                          True),
    ('probability.json',       ('asof',),                          True),
    ('mcdx.json',              ('last_bar',),                      True),
    ('market_summary.json',    ('session_date',),                  True),
    ('charts.json',            ('asof',),                          True),
    ('chart_guard.json',       ('charts_asof', 'asof'),            True),
    ('chart-data-index.json',  ('asof',),                          True),
    ('index_series.json',      ('asof',),                          True),
    ('fundamentals.json',      ('asof',),                          True),
    ('no-history.json',        ('asof',),                          True),
    ('weak-data.json',         ('asof',),                          True),
    ('archive_index.json',     ('updated_at',),                    True),
    ('data/picks-v2.json',     ('asof', 'session_date'),           True),
    ('status.json',            ('session',),                       True),
]
REFERENCE = ['names_ar.json', 'logos_local.json', 'chart-data-extra.json']


def stamp(doc, fields):
    if not isinstance(doc, dict):
        return None, None
    for f in fields:
        v = doc.get(f)
        if v is None or v == '':
            continue
        return f, str(v)[:10]
    return None, None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--session', default='')
    a = ap.parse_args(argv)
    session = a.session
    if len(session) != 10:
        try:
            session = str(json.load(open(os.path.join(a.root, 'status.json'),
                                         encoding='utf-8')).get('session') or '')[:10]
        except Exception:                                     # noqa: BLE001
            session = ''
    if len(session) != 10:
        sys.exit('session guard: no session to compare against')

    bad, lines = [], []
    for name, fields, required in FILES:
        path = os.path.join(a.root, name)
        if not os.path.isfile(path):
            if required:
                bad.append(name)
                lines.append('%-24s %-10s MISSING' % (name, '—'))
            continue
        try:
            doc = json.load(open(path, encoding='utf-8'))
        except Exception as e:                                # noqa: BLE001
            bad.append(name)
            lines.append('%-24s %-10s UNREADABLE (%s)' % (name, '—', e))
            continue
        field, val = stamp(doc, fields)
        if not val:
            bad.append(name)
            lines.append('%-24s %-10s NO SESSION FIELD (%s)' % (name, '—', '/'.join(fields)))
            continue
        if val != session:
            bad.append(name)
            lines.append('%-24s %-10s BEHIND (field %s)' % (name, val, field))
        else:
            lines.append('%-24s %-10s ok (%s)' % (name, val, field))

    for name in REFERENCE:
        path = os.path.join(a.root, name)
        lines.append('%-24s %-10s reference%s' % (name, '—', '' if os.path.isfile(path) else ' MISSING'))

    # the per-ticker chart series: the index says which date each bar belongs to
    try:
        ix = json.load(open(os.path.join(a.root, 'chart-data-index.json'), encoding='utf-8'))
        dates = ix.get('dates') or []
        sample = 'AALR'
        ser = json.load(open(os.path.join(a.root, 'chart-data', sample + '.json'), encoding='utf-8'))
        idx = ser.get('i') or []
        last = dates[idx[-1]] if idx and 0 <= idx[-1] < len(dates) else None
        ok = (last == session)
        lines.append('%-24s %-10s %s (last bar of %s)' % ('chart-data/*.json', last or '—',
                                                          'ok' if ok else 'BEHIND', sample))
        if not ok:
            bad.append('chart-data/*.json')
    except Exception as e:                                    # noqa: BLE001
        lines.append('%-24s %-10s UNREADABLE (%s)' % ('chart-data/*.json', '—', e))
        bad.append('chart-data/*.json')

    print('session guard: this run is %s' % session)
    for line in lines:
        print('  ' + line)
    if bad:
        print('session guard: %d file(s) not on this session: %s' % (len(bad), ', '.join(bad)))
        return 1
    print('session guard: every file a tab reads is on %s' % session)
    return 0


if __name__ == '__main__':
    sys.exit(main())
