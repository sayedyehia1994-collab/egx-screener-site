#!/usr/bin/env python3
"""Append this session's indicator signals to signal-history.json.

indicators.json only ever holds the last session: one run replaces the previous one.
The two-vote decision rule needs to know whether a name was flagged inside the last
five sessions, so each run has to keep what it saw. This file is append-only, the way
charts.json is: an entry already recorded for a session is never rewritten, and a
session that is already in the file is left exactly as it was.

shape:
  {"updated": "<session>", "sessions": [
      {"session": "2026-12-23", "signals": {"ZEOT": ["Auto MTF S/R Zones [Pineify]", ...]}}
  ]}

usage: signal-history.py [--root .] [--indicators indicators.json] [--out signal-history.json] [--keep 30]
"""
import argparse
import json
import os
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--indicators', default='indicators.json')
    ap.add_argument('--out', default='signal-history.json')
    ap.add_argument('--keep', type=int, default=30)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    root = a.root

    ip = os.path.join(root, a.indicators)
    if not os.path.exists(ip):
        print('no indicators.json this run — history left as it is')
        return 0
    with open(ip, encoding='utf-8') as f:
        ind = json.load(f)
    session = str(ind.get('asof') or '')[:10]
    if not session:
        print('indicators.json carries no asof — history left as it is')
        return 0

    rows = ((ind.get('consensus') or {}).get('rows') or [])
    signals = {}
    for r in rows:
        t = r.get('t')
        inds = r.get('inds') or []
        if t and inds:
            signals[t] = sorted({str(x) for x in inds})

    op = os.path.join(root, a.out)
    hist = {'updated': session, 'sessions': []}
    if os.path.exists(op):
        try:
            with open(op, encoding='utf-8') as f:
                hist = json.load(f)
        except Exception:
            hist = {'updated': session, 'sessions': []}
    sessions = [s for s in (hist.get('sessions') or []) if s.get('session')]
    if any(s.get('session') == session for s in sessions):
        print('session %s already recorded — nothing to append' % session)
        return 0
    sessions.append({'session': session, 'signals': signals})
    sessions.sort(key=lambda s: s['session'])
    sessions = sessions[-a.keep:]
    out = {'updated': session, 'sessions': sessions,
           'note': 'إشارات كل مؤشر متقاس لكل سهم، جلسة بجلسة. append-only: الجلسة اللي اتسجلت مش بتتكتب تاني.'}
    body = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
    if a.dry_run:
        print('would write %d bytes · %d sessions · %d names this session' % (len(body), len(sessions), len(signals)))
        return 0
    with open(op, 'w', encoding='utf-8') as f:
        f.write(body)
    print('appended session %s: %d names · %d sessions kept · %d bytes'
          % (session, len(signals), len(sessions), len(body)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
