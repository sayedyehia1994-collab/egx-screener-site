#!/usr/bin/env python3
"""hold-description-ports.py - keep description ports out of the graded list.

A row measured from the author's Pine source is the author's rule. A row measured from the
description is our reading of what the indicator does, and the two are not the same kind of
evidence: Power Bar Finder measured +0.68 on 30,464 events from its description and +1.04 on
13,767 from its source. So a description port is held out of the graded list until it is
re-ported from source, and the row keeps its figure where it can be seen for what it is.

USAGE
  python3 scripts/hold-description-ports.py --in indicators.json --out indicators.json \
      --ids id1,id2,... --why "..."
"""
import argparse, json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--ids', required=True)
    ap.add_argument('--why', default='ported from the published description, not from the Pine source')
    a = ap.parse_args()
    ids = {x.strip() for x in a.ids.split(',') if x.strip()}

    doc = json.load(open(a.inp, encoding='utf-8'))
    cat = doc['catalogue']
    keep, held = [], list((cat.get('description_ports') or {}).get('rows') or [])
    already = {r['id'] for r in held}
    for r in cat['rows']:
        if r['id'] in ids and r['id'] not in already:
            r['held_reason'] = a.why
            held.append(r)
        else:
            keep.append(r)
    cat['rows'] = keep
    cat['description_ports'] = {'why': a.why, 'label': 'قراية من الوصف، مش من كود المؤلف',
                                'count': len(held), 'rows': held}
    from collections import Counter
    st = Counter(r['state'] for r in keep)
    cat['counts'] = [[k, st[k]] for k in ('waiting', 'waiting_intraday', 'cannot', 'measured') if k in st]
    if doc.get('consensus'):
        doc['consensus']['catalogue_total'] = len(keep)
    json.dump(doc, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('held', len(held), 'rows; graded list now', len(keep))


if __name__ == '__main__':
    main()
