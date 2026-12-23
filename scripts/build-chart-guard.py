#!/usr/bin/env python3
"""Build chart_guard.json from charts.json.

The guard answers one question for every ticker the card can draw: is there a single
session in this series that moved 30% or more, with no recorded corporate action to explain
it? A series like that drawn as-is shows a stock falling 40% in a day, which never happened;
so the card prints the reason instead of the chart.

Rule, from the file it has always carried:
  A single session moving 30% or more is either a recorded corporate action or a bad splice.
  Where the EGX corporate-action record gives a factor, the series is back-adjusted by it and
  drawn; where it does not, the chart is not drawn and the reason is printed.

Append-only, like extend-charts.py: an entry already in the file is never rewritten, so a
name the guard stopped once stays stopped even if a later adjustment removes the jump from
the series. Only names that show a jump now and are not already in the file are added.

usage: build-chart-guard.py [--root .] [--dry-run]
"""
import argparse, json, os, sys

THRESHOLD = 30.0          # percent, the rule's own number
MAX_SPLIT = 20            # largest leg considered when naming the nearest split

ap = argparse.ArgumentParser()
ap.add_argument('--root', default='.')
ap.add_argument('--dry-run', action='store_true')
a = ap.parse_args()
root = a.root


def rd(p):
    with open(os.path.join(root, p), encoding='utf-8') as f:
        return json.load(f)


charts = rd('charts.json')
asof = str(charts.get('asof') or '')
if not asof:
    sys.exit('build-chart-guard: charts.json carries no asof')
tickers = charts.get('tickers') or {}
actions = charts.get('corporate_actions_applied') or {}

try:
    idx = rd('index_series.json')
    sessions = [s.get('d') for s in (idx.get('sessions') or []) if isinstance(s, dict) and s.get('d')]
except Exception:
    sessions = []

# The index calendar ends on its own last session; charts.json ends on its asof. Line the two
# up from the end, so a bar's date is read off the calendar by how far back it sits.
def date_for(series_len, i):
    back = series_len - 1 - i
    if back == 0:
        return asof
    if sessions:
        # the calendar's last date may be older than asof; find asof in it, else assume it is
        # one session past the calendar's end
        if sessions[-1] == asof:
            j = len(sessions) - 1 - back
        else:
            j = len(sessions) - back
        if 0 <= j < len(sessions):
            return sessions[j]
    return None


def index_move(date):
    if not date or not sessions:
        return None
    for k, s in enumerate(idx.get('sessions') or []):
        if s.get('d') == date:
            if k + 1 < len(idx['sessions']):
                c0, c1 = s.get('c'), idx['sessions'][k + 1].get('c')
                if c0 and c1:
                    return round((c1 / c0 - 1) * 100, 2)
            return None
    return None


def nearest_split(ratio):
    best = None
    for x in range(2, MAX_SPLIT + 1):
        for y in range(1, MAX_SPLIT + 1):
            if x == y:
                continue
            cand = x / y
            err = abs(ratio / cand - 1) * 100
            if best is None or err < best[2]:
                best = (x, y, err)
    if not best:
        return None, None
    return '%d:%d' % (best[0], best[1]), round(best[2], 1)


def find_jump(series):
    """The largest single-session move at or over the threshold, and where it sits."""
    worst = None
    for i in range(1, len(series)):
        a0, b0 = series[i - 1], series[i]
        if not a0 or not b0:
            continue
        mv = (b0 / a0 - 1) * 100
        if abs(mv) >= THRESHOLD and (worst is None or abs(mv) > abs(worst[1])):
            worst = (i, mv)
    return worst


try:
    guard = rd('chart_guard.json')
except Exception:
    guard = {'schema': 'chart-guard-v1', 'built_from': 'charts.json', 'rule': '',
             'names': {}, 'adjustments': {}}

names = guard.get('names') or {}
adjustments = guard.get('adjustments') or {}
added = []

for tick, series in tickers.items():
    if not isinstance(series, list) or tick in names:
        continue
    hit = find_jump(series)
    if not hit:
        continue
    i, mv = hit
    frm, to = series[i - 1], series[i]
    ratio = (to / frm) if frm else None
    if not ratio:
        continue
    split, err = nearest_split(ratio if ratio >= 1 else 1 / ratio)
    date = date_for(len(series), i)
    entry = {
        'action': 'stop',
        'date': date,
        'ratio': round(ratio, 6),
        'nearest_split': split,
        'split_error_pct': err,
        'from': frm,
        'to': to,
        'move_pct': round(mv, 1),
        'index_move_pct': index_move(date),
        'sessions_before_asof': len(series) - 1 - i,
    }
    # a name whose action record already carries a factor for that date is adjusted, not stopped
    rec = [r for r in (actions.get(tick) or []) if isinstance(r, dict) and r.get('date') == date]
    if rec:
        continue
    names[tick] = entry
    added.append((tick, entry))

if not added and guard.get('charts_asof') == asof:
    print('build-chart-guard: nothing to add, charts asof %s, %d names guarded' % (asof, len(names)))
    sys.exit(0)

guard['schema'] = 'chart-guard-v1'
guard['built_from'] = 'charts.json'
guard['charts_asof'] = asof
guard.setdefault('rule', '')
guard['names'] = names
guard.setdefault('adjustments', adjustments)

for tick, e in added:
    print('build-chart-guard: %-6s %s  %.2f -> %.2f  %+.1f%%  nearest %s (%.1f%% off)'
          % (tick, e['date'], e['from'], e['to'], e['move_pct'], e['nearest_split'], e['split_error_pct']))
print('build-chart-guard: %d added, %d guarded, charts asof %s' % (len(added), len(names), asof))

if a.dry_run:
    print('build-chart-guard: dry run, nothing written')
    sys.exit(0)

tmp = os.path.join(root, 'chart_guard.json.tmp')
with open(tmp, 'w', encoding='utf-8') as f:
    json.dump(guard, f, ensure_ascii=False, indent=1)
    f.write('\n')
os.replace(tmp, os.path.join(root, 'chart_guard.json'))
print('build-chart-guard: wrote chart_guard.json')
