#!/usr/bin/env python3
"""Extend charts.json with sessions that landed after its own asof.

charts.json holds, per ticker, one plain list of closes (back-adjusted where a
corporate action is recorded). Back-adjustment is a factor applied to bars
BEFORE the action date; every bar after the last action is already raw, so a
new session's close can simply be appended. The recorded factors and the
corporate_actions_applied block are never touched.

Refuses to write unless every ticker's original series is byte-identical after
the extension, and refuses to append across a recorded action date.

usage: extend-charts.py [--root .] [--dry-run]
"""
import json, sys, os, argparse

ap = argparse.ArgumentParser()
ap.add_argument('--root', default='.')
ap.add_argument('--dry-run', action='store_true')
a = ap.parse_args()
root = a.root

def rd(p):
    with open(os.path.join(root, p), encoding='utf-8') as f:
        return json.load(f)

charts = rd('charts.json')
ohlc = rd('ohlc.json')

asof = str(charts.get('asof') or '')
ctick = charts.get('tickers') or {}
otick = ohlc.get('tickers') or {}
oasof = str(ohlc.get('asof') or '')
if not asof or not oasof:
    sys.exit('extend-charts: charts.json or ohlc.json has no asof')

actions = charts.get('corporate_actions_applied') or {}
last_action = {}
for t, recs in actions.items():
    ds = [r.get('date') for r in recs if isinstance(r, dict) and r.get('date')]
    if ds:
        last_action[t] = max(ds)

if oasof <= asof:
    print('extend-charts: nothing to do, charts asof %s >= ohlc asof %s' % (asof, oasof))
    sys.exit(0)

added_sessions = 0
extended = 0
untouched = []
blocked = []
out = {}
for t, series in ctick.items():
    o = otick.get(t)
    if not isinstance(series, list) or not o or not isinstance(o.get('c'), list) or not isinstance(o.get('d'), list):
        untouched.append(t); out[t] = series; continue
    # dates in ohlc that are newer than charts.asof, in order
    pairs = [(d, c) for d, c in zip(o['d'], o['c']) if d and c is not None and str(d) > asof]
    if not pairs:
        untouched.append(t); out[t] = series; continue
    if t in last_action and any(str(d) > last_action[t] for d, _ in pairs) and last_action[t] > asof:
        blocked.append(t); out[t] = series; continue
    out[t] = list(series) + [float(c) for _, c in pairs]
    added_sessions = max(added_sessions, len(pairs))
    extended += 1

# every original value must survive untouched
for t, series in ctick.items():
    new = out[t]
    if not isinstance(series, list):
        if new != series: sys.exit('extend-charts: ticker %s changed type' % t)
        continue
    if new[:len(series)] != series:
        sys.exit('extend-charts: ticker %s changed inside the old window' % t)
    if len(new) < len(series):
        sys.exit('extend-charts: ticker %s lost bars' % t)

newasof = oasof
payload = {
    'asof': newasof,
    'n': max(len(v) for v in out.values() if isinstance(v, list)) if out else charts.get('n'),
    'tickers': out,
    'corporate_actions_applied': charts.get('corporate_actions_applied'),
    'corporate_actions_note': charts.get('corporate_actions_note'),
}
# keep any other top-level keys the producer had
for k, v in charts.items():
    if k not in payload:
        payload[k] = v

print(json.dumps({
    'from_asof': asof, 'to_asof': newasof, 'sessions_added': added_sessions,
    'tickers_extended': extended, 'tickers_untouched': len(untouched),
    'untouched_sample': untouched[:8], 'blocked_by_action': blocked,
    'old_window_identical': True,
    'n_before': charts.get('n'), 'n_after': payload['n'],
}, ensure_ascii=False))

if blocked:
    sys.exit('extend-charts: refusing to append across a recorded action date for: %s' % ', '.join(blocked))

if a.dry_run:
    print('extend-charts: dry run, nothing written')
    sys.exit(0)

with open(os.path.join(root, 'charts.json'), 'w', encoding='utf-8') as f:
    json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
print('extend-charts: wrote charts.json asof %s' % newasof)
