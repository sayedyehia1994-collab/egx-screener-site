#!/usr/bin/env python3
"""apply-intraday.py - apply a closed intraday batch to the catalogue, exactly as sent.

The intraday worker measures on its own bars (5m and 240m from TradingView, split adjusted),
which is a different record from the 20-year daily panel. So this step:

  * leaves the verdict alone. A measured row keeps verdict "intraday" - the tab splits its
    sections from the verdict, and moving it to "daily" would put a 5m figure in the daily list.
  * writes state "measured" and the line text exactly as the record carries it.
  * keeps the record's own base, window, resolution and horizons on the row, so the row says
    what it was measured on instead of looking like a daily row.
  * writes the figures to scripts/indicator-results-intraday.csv, never to the daily record.
  * applies a cannot record verbatim: state and verdict "cannot", the reason as the line.

USAGE
  python3 scripts/apply-intraday.py --batch changes-XXXX.json --in indicators.json \
      --out indicators.json --csv scripts/indicator-results-intraday.csv --asof 2026-12-23
"""
import argparse, csv, json, os
from collections import Counter

COLS = ['indicator', 'window', 'window_start', 'window_end', 'sessions', 'events',
        'ex5', 't5', 'h1_5', 'h2_5', 'ex10', 't10', 'h1_10', 'h2_10',
        'ex20', 't20', 'h1_20', 'h2_20', 'n5', 'n10', 'n20', 'med5', 'hit5',
        'clip', 'note', 'share', 't1', 't2', 't3', 'stopped', 'windows', 'measured_at']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batch', required=True)
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--csv', default='')
    ap.add_argument('--asof', default='')
    a = ap.parse_args()

    B = json.load(open(a.batch, encoding='utf-8'))
    if isinstance(B, dict) and 'records' not in B and ('new_measured' in B or 'note_updates' in B):
        # later batches arrive in three named sections: new rows, note-only updates and cannots
        recs = []
        for r in B.get('new_measured') or []:
            recs.append(dict(r, _section='new'))
        for r in B.get('note_updates') or []:
            recs.append(dict(r, _section='note'))
        for r in B.get('explained') or []:
            recs.append(dict(r, _section='cannot'))
    else:
        recs = B['records'] if isinstance(B, dict) else B
    doc = json.load(open(a.inp, encoding='utf-8'))
    cat = doc['catalogue']
    by_id = {r['id']: r for r in cat['rows']}

    applied_m = applied_c = applied_n = missing = 0
    conflicts = []
    csv_rows = []
    for rec in recs:
        r = by_id.get(rec.get('id'))
        if r is None:
            missing += 1
            print('  not in the graded list, skipped:', rec.get('id'), rec.get('name', '')[:40])
            continue
        st = rec.get('state')
        sec = rec.get('_section')
        if sec == 'note':
            # note-only update: the line changes, no figure may move. Verify against what the row
            # already carries and refuse the row instead of replacing a line that disagrees.
            h = (r.get('horizons') or {}).get('5') or {}
            same = (h.get('n') == rec.get('n')
                    and h.get('ex') is not None and abs(float(h.get('ex')) - float(rec.get('ex', 0))) < 0.0015
                    and h.get('t') is not None and abs(float(h.get('t')) - float(rec.get('t', 0))) < 0.06)
            if not same:
                conflicts.append((rec.get('id'), h.get('n'), h.get('ex'), h.get('t'),
                                  rec.get('n'), rec.get('ex'), rec.get('t')))
                print('  NOTE CONFLICT, left alone:', rec.get('id'), rec.get('name', '')[:40])
                continue
            r['line'] = rec['line_ar']
            r['note_updated'] = B.get('batch_id')
            applied_n += 1
            continue
        if st == 'measured':
            r['state'] = 'measured'
            r['line'] = rec['line_ar']
            for k in ('base', 'window', 'res', 'resolution', 'horizons', 'n', 'ex', 't', 'med', 'hit'):
                if k in rec:
                    r[k] = rec[k]
            r['measured_batch'] = B.get('batch_id')
            applied_m += 1
            h = rec.get('horizons') or {}
            g = lambda k, f: (h.get(k) or {}).get(f)
            csv_rows.append({
                'indicator': rec.get('name', ''),
                'window': rec.get('res') or rec.get('resolution', ''),
                'window_start': (rec.get('window') or ['', ''])[0],
                'window_end': (rec.get('window') or ['', ''])[1],
                'sessions': '', 'events': g('5', 'n'),
                'ex5': g('5', 'ex'), 't5': g('5', 't'), 'h1_5': g('5', 'h1'), 'h2_5': g('5', 'h2'),
                'ex10': g('10', 'ex'), 't10': g('10', 't'), 'h1_10': g('10', 'h1'), 'h2_10': g('10', 'h2'),
                'ex20': g('20', 'ex'), 't20': g('20', 't'), 'h1_20': g('20', 'h1'), 'h2_20': g('20', 'h2'),
                'n5': g('5', 'n'), 'n10': g('10', 'n'), 'n20': g('20', 'n'),
                'med5': g('5', 'med'), 'hit5': g('5', 'hit'), 'clip': '',
                'note': rec.get('base', ''), 'measured_at': a.asof,
            })
        elif st == 'insufficient':
            r['state'] = 'insufficient'
            r['line'] = rec['line_ar']
            for k in ('base', 'window', 'res', 'resolution', 'horizons', 'n', 'ex', 't', 'med', 'hit'):
                if k in rec:
                    r[k] = rec[k]
            r['measured_batch'] = B.get('batch_id')
            applied_m += 1
            h = rec.get('horizons') or {}
            g = lambda k, f: (h.get(k) or {}).get(f)
            csv_rows.append({
                'indicator': rec.get('name', ''), 'window': rec.get('res') or rec.get('resolution', ''),
                'window_start': (rec.get('window') or ['', ''])[0], 'window_end': (rec.get('window') or ['', ''])[1],
                'sessions': '', 'events': g('5', 'n'),
                'ex5': g('5', 'ex'), 't5': g('5', 't'), 'h1_5': g('5', 'h1'), 'h2_5': g('5', 'h2'),
                'ex10': g('10', 'ex'), 't10': g('10', 't'), 'h1_10': g('10', 'h1'), 'h2_10': g('10', 'h2'),
                'ex20': g('20', 'ex'), 't20': g('20', 't'), 'h1_20': g('20', 'h1'), 'h2_20': g('20', 'h2'),
                'n5': g('5', 'n'), 'n10': g('10', 'n'), 'n20': g('20', 'n'),
                'med5': g('5', 'med'), 'hit5': g('5', 'hit'), 'clip': '',
                'note': rec.get('base', ''), 'measured_at': a.asof,
            })
        elif st == 'cannot':
            r['state'] = 'cannot'
            r['verdict'] = 'cannot'
            r['line'] = rec.get('reason_ar', '')
            if rec.get('evidence'):
                r['evidence'] = rec['evidence']
            r['measured_batch'] = B.get('batch_id')
            applied_c += 1
        else:
            print('  unknown state, left alone:', rec.get('id'), st)

    st = Counter(r['state'] for r in cat['rows'])
    cat['counts'] = [[k, st[k]] for k in ('waiting', 'waiting_intraday', 'cannot', 'measured', 'insufficient')
                     if k in st]
    vd = Counter(r['verdict'] for r in cat['rows'])
    cat['verdict_counts'] = [[k, vd[k]] for k in ('daily', 'intraday', 'cannot') if k in vd]
    json.dump(doc, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

    if a.csv and csv_rows:
        exists = os.path.exists(a.csv)
        rows = []
        if exists:
            with open(a.csv, encoding='utf-8') as f:
                rows = [r for r in csv.DictReader(f) if r.get('indicator')]
        names = {r['indicator'] for r in csv_rows}
        rows = [r for r in rows if r.get('indicator') not in names] + csv_rows
        with open(a.csv, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            for r in rows:
                w.writerow({k: r.get(k, '') for k in COLS})
        print('intraday csv rows', len(rows))

    print('intraday batch %s: measured %d, notes %d, cannot %d, missing %d, conflicts %d' % (
        B.get('batch_id', ''), applied_m, applied_n, applied_c, missing, len(conflicts)))
    for c in conflicts:
        print('  conflict:', c)
    print('counts', cat['counts'])


if __name__ == '__main__':
    main()
