#!/usr/bin/env python3
"""measure-cards.py - run the harness for every card that has a rule in the repo.

Reads scripts/re-measure-labels.json (card -> label -> module -> EVENTS key), groups the
cards by the module that registers them, and calls scripts/indicator-backtest.py once per
module with --only on that module's keys. The results are merged into one file keyed by
the EVENTS key, which is what scripts/append-remeasure-rows.py expects.

A card with no rule in the repo is printed and left alone: no figure is invented for it.

  python3 scripts/measure-cards.py --panel /tmp/panel.csv.gz --out /tmp/bt-cards.json
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--labels', default=os.path.join(HERE, 're-measure-labels.json'))
    ap.add_argument('--panel', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    doc = json.load(open(a.labels, encoding='utf-8'))
    groups, unmeasured = {}, []
    for r in doc['cards']:
        if not r.get('module') or not r.get('key'):
            unmeasured.append(r)
            continue
        groups.setdefault(r['module'], []).append(r['key'])

    merged, meta = {}, {}
    for module, keys in sorted(groups.items()):
        out = os.path.join(tempfile.mkdtemp(), 'bt.json')
        cmd = [sys.executable, os.path.join(HERE, 'indicator-backtest.py'),
               '--panel', a.panel, '--module', module, '--only', ','.join(keys), '--out', out]
        print('== %s: %d cards' % (module, len(keys)))
        rc = subprocess.call(cmd, cwd=ROOT)
        if rc != 0:
            sys.exit('harness failed on %s (exit %d)' % (module, rc))
        d = json.load(open(out, encoding='utf-8'))
        meta = meta or (d.get('_meta') or {})
        for k, v in d.items():
            if not k.startswith('_'):
                merged[k] = v

    merged['_meta'] = meta
    json.dump(merged, open(a.out, 'w', encoding='utf-8'), indent=1)
    print('measured %d rules into %s' % (len(merged) - 1, a.out))
    if unmeasured:
        print('%d cards have no rule in the repo and keep their figure:' % len(unmeasured))
        for r in unmeasured:
            print('  %-10s %s' % (r['card'], r['label']))


if __name__ == '__main__':
    main()
