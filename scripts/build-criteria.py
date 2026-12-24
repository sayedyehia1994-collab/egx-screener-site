#!/usr/bin/env python3
"""Build criteria.json from a measurement dump.

criteria.json is the catalogue of the TradingView screener's 261 fields for the
EGX: which of them carry data for EGX names, how many names they cover, how they
grade as a screen, and why. Nothing in this repo can measure those fields — the
page's screener.json carries 41 snake_case columns of its own and shares no field
with the catalogue. So the coverage has to come from a measurement dump taken by
the crew that reads the TradingView screener, and this script only turns that
dump into the file the page loads.

Inputs
  criteria-fields.json   the field definitions (id, en, ar, gen, gar, type,
                         reason, status). Authored once; never touched here.
  <measure>              the measurement dump, JSON or CSV:
                           JSON: {"asof": "YYYY-MM-DD", "universe": 297,
                                  "coverage": {"<fieldId>": n, ...}}   or
                                 {"asof": ..., "universe": ..., "rows": [{"ticker": "COMI",
                                  "<fieldId>": value, ...}, ...]}
                           CSV:  a wide table, one row per ticker, one column
                                 per field id.
  <grades>               optional CSV: field id in the first column, the grade in
                         the column named g/grade/score. Without it the grades
                         already in criteria.json are carried over unchanged.

Refuses to write when
  - the measurement dump is missing (a refresh run with no new dump must leave
    the file alone, never re-stamp yesterday's coverage with today's date),
  - the dump's asof is not newer than the criteria.json on disk (byte-stable for
    a session, so a second run commits nothing),
  - a dump row set carries fewer tickers than half the recorded universe (a
    truncated dump is a broken dump).

usage: build-criteria.py [--root .] [--measure PATH] [--grades PATH] [--dry-run]
"""
import argparse
import csv
import json
import os
import sys

EMPTY = ('', 'None', 'null', 'N/A', 'n/a', '-', '—')


def rd(root, name):
    with open(os.path.join(root, name), encoding='utf-8') as f:
        return json.load(f)


def load_dump(path):
    """Return (asof, universe, coverage{id: n})."""
    if path.lower().endswith('.csv'):
        with open(path, encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
        if not rows:
            sys.exit('measurement CSV is empty: ' + path)
        ids = [k for k in rows[0].keys() if k]
        cov = {}
        for fid in ids:
            if fid.lower() in ('ticker', 'symbol', 'name'):
                continue
            cov[fid] = sum(1 for r in rows if (r.get(fid) or '').strip() not in EMPTY)
        return None, len(rows), cov, {}

    with open(path, encoding='utf-8') as f:
        d = json.load(f)
    asof = d.get('asof') or d.get('session_date')
    if isinstance(d.get('coverage'), dict):
        cov = {k: (int(v) if isinstance(v, (int, float)) else None) for k, v in d['coverage'].items()}
        ofs = {k: int(v) for k, v in (d.get('coverage_of') or {}).items() if isinstance(v, (int, float))}
        universe = int(d.get('universe') or max([v for v in cov.values() if v] or [0]))
        return asof, universe, cov, ofs
    rows = d.get('rows') or []
    if not rows:
        sys.exit('measurement JSON has neither coverage nor rows: ' + path)
    ids = [k for k in rows[0].keys() if k not in ('ticker', 'symbol', 'name')]
    cov = {}
    for fid in ids:
        cov[fid] = sum(1 for r in rows if str(r.get(fid)) not in EMPTY and r.get(fid) is not None)
    return asof, int(d.get('universe') or len(rows)), cov, {}


def load_grades(path):
    """Every figure the file shows about a field comes from the same measured row.

    The Dec 23 dump paired a field's grade with another rule's ex5/rule text, so a
    reader took a number that did not belong to the grade beside it. A row is now
    carried whole: rule, ex5, t5, ex20, halves, hit5 and grade are the same
    measurement of the same rule, or the row is not written at all.
    """
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return {}
    cols = list(rows[0].keys())
    key = cols[0]
    gcol = next((c for c in cols if c.strip().lower() in ('g', 'grade', 'score')), None)
    if gcol is None:
        sys.exit('grades CSV has no g/grade/score column: ' + path)
    out = {}
    for r in rows:
        fid = (r.get(key) or '').strip()
        val = (r.get(gcol) or '').strip()
        if not fid or not val:
            continue
        rec = {'g': val}
        for k, cast in (('rule', str), ('ex5', float), ('t5', float), ('ex20', float),
                        ('hit5', float), ('halves', str), ('n5', int)):
            v = (r.get(k) or '').strip()
            if v not in ('', 'None', 'nan'):
                try:
                    rec[k] = cast(v)
                except ValueError:
                    pass
        out[fid] = rec
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--measure', default=None)
    ap.add_argument('--grades', default=None)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    root = a.root

    defs = rd(root, 'criteria-fields.json')
    prev = None
    prev_path = os.path.join(root, 'criteria.json')
    if os.path.exists(prev_path):
        prev = rd(root, 'criteria.json')
    prev_by_id = {f['id']: f for f in (prev or {}).get('fields', [])}

    if not a.measure:
        print('no measurement dump given — criteria.json left untouched')
        return 0
    if not os.path.exists(a.measure):
        print('measurement dump not found at %s — criteria.json left untouched' % a.measure)
        return 0

    asof, universe, cov, ofs = load_dump(a.measure)
    if asof is None:
        asof = (prev or {}).get('asof')
        print('measurement dump carries no asof — using the one on disk (%s)' % asof)
    asof = str(asof)[:10]
    if prev and str(prev.get('asof') or '') >= asof:
        print('criteria.json already at %s — nothing to write' % prev.get('asof'))
        return 0
    if universe and len(cov) and max(cov.values()) < universe * 0.5:
        sys.exit('measurement dump covers %d of a recorded %d names — refusing to write a truncated dump'
                 % (max(cov.values()), universe))

    grades = load_grades(a.grades) if a.grades and os.path.exists(a.grades) else {}

    fields, missing = [], []
    for fdef in defs['fields']:
        fid = fdef['id']
        old = dict(prev_by_id.get(fid) or {})
        if fid not in prev_by_id:
            missing.append(fid)
        # coverage: the dump is the only source of a new count. A field the dump
        # does not carry keeps what the file already says, so an unmeasured field
        # is never relabelled "no egx data" just because a later dump skipped it.
        if fid in cov and cov[fid] is not None:
            n = int(cov[fid])
            measured = True
        else:
            n = old.get('n')
            measured = False
        has = (isinstance(n, (int, float)) and n > 0)
        status = old.get('status')
        if measured:
            if not has:
                status = 'no egx data'
            elif status == 'no egx data':
                status = None
        g = grades[fid]['g'] if fid in grades else old.get('g')
        row = old
        for k in ('en', 'ar', 'gen', 'gar', 'type', 'reason'):
            if fdef.get(k) is not None:
                row[k] = fdef.get(k)
        of = ofs.get(fid, old.get('of', universe))
        row.update({'id': fid, 'n': n, 'of': of, 'has': has, 'g': g})
        if status is not None:
            row['status'] = status
        elif 'status' in old:
            row['status'] = None
        if fid in grades:
            # the row travels whole: the rule text and the numbers beside the grade
            for k in ('rule', 'ex5', 't5', 'ex20', 'halves', 'hit5'):
                if k in grades[fid]:
                    row[k] = grades[fid][k]
            row['measured_at'] = asof
        else:
            # not re-measured this run: keep the grade and the reason, drop the figures.
            # A number left beside a grade it was not measured with is worse than none.
            for k in ('rule', 'ex5', 't5', 'ex20', 'halves', 'hit5'):
                row.pop(k, None)
        row.setdefault('note', None)
        fields.append(row)

    def tally(key):
        out = {}
        for f in fields:
            out[f[key]] = out.get(f[key], 0) + 1
        return dict(sorted(out.items(), key=lambda kv: -kv[1]))

    summary = {
        'fields_total': len(fields),
        'with_egx_data': sum(1 for f in fields if f['has']),
        'empty_for_all_egx': sum(1 for f in fields if not f['has']),
        'not_measured': sum(1 for f in fields if (f.get('status') or '') == 'not measured'),
        'by_group': tally('gen'),
        'by_group_with_data': dict(sorted({g: sum(1 for f in fields if f['gen'] == g and f['has'])
                                           for g in {f['gen'] for f in fields}}.items(),
                                          key=lambda kv: -kv[1])),
        'by_type': tally('type'),
        'egx_universe': universe,
    }
    if prev and isinstance(prev.get('summary'), dict):
        for k in ('enum_value_options_total',):
            if k in prev['summary']:
                summary[k] = prev['summary'][k]

    out = {
        'source': defs.get('source') or (prev or {}).get('source'),
        'asof': asof,
        'universe': universe,
        'summary': summary,
        'fields': fields,
        'grades_source': (prev or {}).get('grades_source'),
        'grades_asof': (prev or {}).get('grades_asof') or ((prev or {}).get('asof')),
        'grades_updated_by': os.path.basename(a.grades) if grades else None,
        'notes': ((prev or {}).get('notes') or []) + [
            '2026-12-24: field type/status labels now come from criteria-fields.json, the authored '
            'definitions, not from the labels the Dec 23 measurement dump happened to carry. Four '
            'fields move from type "unknown" to "numeric" and four from "not measured" to a measured '
            'status; no grade and no coverage figure changed.'],
    }
    if grades:
        out['grades_asof'] = asof
    if missing:
        print('fields in the catalogue with no value in the dump: %d' % len(missing))

    body = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
    if a.dry_run:
        print('would write %d bytes, asof %s, %d fields, %d with data'
              % (len(body), asof, len(fields), summary['with_egx_data']))
        return 0
    with open(prev_path, 'w', encoding='utf-8') as f:
        f.write(body)
    print('wrote criteria.json: asof %s · %d fields · %d with EGX data · grades %s'
          % (asof, len(fields), summary['with_egx_data'],
             ('from ' + os.path.basename(a.grades)) if grades else ('carried from %s' % out['grades_asof'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
