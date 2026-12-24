#!/usr/bin/env python3
"""fix-relative-time-data.py - strip the relative-time words from the built JSON the page serves.

The generators (scripts/refresh-signals.py, build-filters.py, build-decision.py,
rebuild-catalogue.py) no longer write «النهاردة / بكرة / دلوقتي / أمس / امبارح». The four
JSON files in the repo were built before that fix, so run this once after merging; from the
next pipeline run they come out clean on their own. Idempotent: a file already clean is left
untouched.

usage: python3 scripts/fix-relative-time-data.py [--root .]
"""
import argparse, io, os, sys

FILES = ['indicators.json', 'indicators-catalogue.json', 'filters.json', 'decision-v2.json']

# the same wording the generators now use: a session, named as a session
PAIRS = [
    ('عدّوه النهاردة', 'عدّوه في الجلسة'),
    ('عدّى 100 النهاردة', 'عدّى 100 في الجلسة'),
    ('فوق قمة أمس', 'فوق قمة الجلسة السابقة'),
    ('· النهاردة ', '· في الجلسة '),
    (' النهاردة ', ' في الجلسة '),
    ('النهاردة ', 'في الجلسة '),
    (' امبارح ', ' الجلسة السابقة '),
    ('امبارح ', 'الجلسة السابقة '),
    (' عن أمس', ' عن الجلسة السابقة'),
    ('دلوقتي', ''),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    a = ap.parse_args()
    changed = 0
    for name in FILES:
        p = os.path.join(a.root, name)
        if not os.path.exists(p):
            print('skip (absent): %s' % name)
            continue
        s = io.open(p, encoding='utf-8').read()
        o = s
        for old, new in PAIRS:
            s = s.replace(old, new)
        if s != o:
            io.open(p, 'w', encoding='utf-8').write(s)
            changed += 1
            print('fixed %s' % name)
    print('%d file(s) changed' % changed)
    return 0


if __name__ == '__main__':
    sys.exit(main())
