#!/usr/bin/env python3
"""import-worker-rows.py - turn a worker's measured rows into the harness result shape.

Workers send a flat list:

  [{"n": 503, "name": "...", "id": "9hJzElOK", "ex5": 0.066, "ex20": -0.002,
    "t5": 2.33, "events": 48274, "window": "2007-12-10 to 2026-12-21", "note": "..."}]

The catalogue is updated from the harness shape that scripts/apply-batch.py reads:

  {"<id>": {"kind": "signal", "stats": {"5": {"n", "ex", "t", ...}, "20": {...}}}, "_meta": {...}}

This converter also checks the row against the catalogue before anything is applied:
  - the id must exist in the catalogue
  - the name must match the catalogue row closely enough to be the same script
  - a row whose id or name does not match is reported and dropped, never guessed in

USAGE
  python3 scripts/import-worker-rows.py --rows worker.json --catalogue indicators.json \
      --out res_worker.json
"""
import argparse, json, re


def norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rows', required=True)
    ap.add_argument('--catalogue', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    rows = json.load(open(a.rows, encoding='utf-8'))
    if isinstance(rows, dict):            # worker 1 sends {"worker":..,"meta":..,"rows":[..]}
        rows = rows.get('rows') or []
    doc = json.load(open(a.catalogue, encoding='utf-8'))
    c = doc['catalogue']
    cat = {r['id']: r for r in c['rows']}
    for key in ('tier_two', 'removed_weak', 'description_ports', 'removed_instruments'):
        for r in (c.get(key) or {}).get('rows') or []:
            cat.setdefault(r['id'], r)

    out, problems = {}, []
    for r in rows:
        i = r.get('id')
        if not i:
            problems.append(('no id', r.get('name'))); continue
        row = cat.get(i)
        if row is None:
            problems.append(('id not in catalogue', '%s (%s)' % (r.get('name'), i))); continue
        if norm(r.get('name'))[:30] != norm(row['name'])[:30]:
            problems.append(('name mismatch: catalogue has %r' % row['name'], r.get('name'))); continue
        st = {
            '5': {'n': r.get('events'), 'ex': r.get('ex5'), 't': r.get('t5'),
                  'h1': r.get('h1_5'), 'h2': r.get('h2_5'), 'med': r.get('med5'), 'hit': r.get('hit5')},
            '20': {'n': r.get('events'), 'ex': r.get('ex20'), 't': r.get('t20'),
                   'h1': None, 'h2': None, 'med': None, 'hit': None},
        }
        out[i] = {'kind': 'signal', 'stats': st, 'note': r.get('note')}
    win = next((r.get('window') for r in rows if r.get('window')), '')
    parts = re.findall(r'\d{4}-\d{2}-\d{2}', win)
    out['_meta'] = {'window_start': parts[0] if parts else '', 'window_end': parts[1] if len(parts) > 1 else '',
                    'sessions': None, 'tickers': None, 'clip': 0.25}
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('converted', len(out) - 1, 'rows;', len(problems), 'problems')
    for p in problems:
        print('  %-45s %s' % (p[0], p[1]))


if __name__ == '__main__':
    main()
