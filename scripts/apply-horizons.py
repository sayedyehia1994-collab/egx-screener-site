#!/usr/bin/env python3
"""apply-horizons.py - put the longer horizons and the play label on every measured row.

The 5-session figure stays exactly where it is. This adds, beside it, the 10, 15 and 20
session excess with their t-stats, the share of the next 20 sessions that closed above the
entry price, the mean maximum adverse excursion inside those 20, and one label in the
owner's words: a row whose effect is at 5 and gone by 20 is «مضاربة قصيرة ٥ جلسات»; a row
that holds across 10 and 20 is «حالة صعود ١٠–٢٠ جلسة». A row with no recomputed horizons
says so rather than looking equal to the rest.

usage: python3 scripts/apply-horizons.py --in CAT.json --out CAT.json --recalc DIR
"""
import argparse, glob, json, os


def text_for(rec):
    st = rec.get('stats') or {}
    p = rec.get('persist') or {}
    g = lambda h, k: (st.get(str(h)) or {}).get(k)
    if g(20, 'ex') is None:
        return ' · 10/15/20 جلسة: لسه ماتحسبوش'
    parts = []
    for h, word in ((10, '10 جلسات'), (15, '15 جلسة'), (20, '20 جلسة')):
        ex, t = g(h, 'ex'), g(h, 't')
        if ex is None:
            continue
        parts.append('%s %+.2f (t %s)' % (word, ex, t))
    line = ' · ' + ' · '.join(parts)
    if p.get('held') is not None:
        line += ' · صمد في %d%% من الـ20 · أقصى هبوط %.2f%%' % (round(p['held'] * 100), p['mae'])
    e5, e10, e20 = g(5, 'ex'), g(10, 'ex'), g(20, 'ex')
    if e5 is not None and e10 is not None and e20 is not None:
        if e5 > 0 and e10 > 0 and e20 > 0:
            line += ' · حالة صعود ١٠–٢٠ جلسة'
        elif e5 > 0 and e20 < 0:
            line += ' · مضاربة قصيرة ٥ جلسات: الأثر في أول ٥ جلسات وبعدها بيتلاشى'
        elif e5 < 0 and e10 < 0 and e20 < 0:
            line += ' · سلبية على كل الآفاق'
    return line


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--recalc', required=True)
    a = ap.parse_args()
    rec = {}
    for f in glob.glob(os.path.join(a.recalc, '*.json')):
        if os.path.basename(f) in ('plan.json', 'progress.json'):
            continue
        try:
            rec.update(json.load(open(f)))
        except Exception:
            pass
    doc = json.load(open(a.inp, encoding='utf-8'))
    c = doc['catalogue']
    hit = 0
    for k in ('rows', 'tier_two', 'removed_weak', 'description_ports', 'removed_instruments', 'duplicates'):
        arr = c[k] if isinstance(c[k], list) else c[k]['rows']
        for r in arr:
            if r['state'] != 'measured' or r['id'] not in rec:
                continue
            base = r.get('line') or ''
            marker = ' · 10 جلسات'
            if marker in base:
                base = base.split(marker)[0]
            r['line'] = base + text_for(rec[r['id']])
            hit += 1
    json.dump(doc, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('horizons applied to %d rows of %d recomputed' % (hit, len(rec)))


if __name__ == '__main__':
    main()
