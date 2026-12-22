#!/usr/bin/env python3
"""archive-fundamentals.py - keep a point-in-time record of the fundamentals snapshot.

Why: fundamentals.json is overwritten on every run, so the snapshot we hold is always
"today". A test of whether a fundamental predicts anything needs the values as they
stood on each past date, and that history starts the day we begin recording it.

What it writes: one compact JSON line per session date in fundamentals-history.jsonl.
Only the numbers are kept, not the source's full record, so a year of history costs a
couple of megabytes rather than a copy of the file per day.

  {"d": "2026-12-22", "n": 299, "t": {"COMI": [pe, div_yield, eps_growth, roe, pb, eps]}}

A line for a date already present is left alone: a second run on the same session
changes nothing, so the workflow's commit step stays quiet.

USAGE
  python3 scripts/archive-fundamentals.py --in fundamentals.json \
      --history fundamentals-history.jsonl
"""
import argparse, json, os

KEYS = ('pe', 'div_yield', 'eps_growth', 'roe', 'pb', 'eps')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', default='fundamentals.json')
    ap.add_argument('--history', default='fundamentals-history.jsonl')
    ap.add_argument('--date', default=None)
    a = ap.parse_args()

    F = json.load(open(a.inp, encoding='utf-8'))
    day = a.date or str(F.get('asof') or '')[:10]
    if not day:
        raise SystemExit('no date: pass --date, or give fundamentals.json an asof')
    tick = F.get('tickers') or {}

    rec = {'d': day, 'n': F.get('count') or len(tick), 't': {}}
    for t, r in tick.items():
        vals = []
        for k in KEYS:
            st = r.get(k + '_state')
            v = r.get(k)
            vals.append(round(float(v), 4) if (st == 'value' and v is not None) else None)
        if any(x is not None for x in vals):
            rec['t'][t] = vals

    lines = []
    if os.path.exists(a.history):
        with open(a.history, encoding='utf-8') as f:
            lines = [l for l in f.read().splitlines() if l.strip()]
    for l in lines:
        try:
            if json.loads(l).get('d') == day:
                print('already recorded for', day, '- nothing to add')
                return
        except ValueError:
            continue
    lines.append(json.dumps(rec, ensure_ascii=False, separators=(',', ':')))
    lines.sort(key=lambda l: json.loads(l).get('d') or '')
    with open(a.history, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('recorded', day, 'names', len(rec['t']), 'history lines', len(lines))


if __name__ == '__main__':
    main()
