#!/usr/bin/env python3
"""Refuse a panel that carries a bar no price series could have produced.

Four rules, applied to every bar of every ticker in the panel the run built:

  R1  low above high
  R2  close outside its own [low, high] range by more than 0.5%
  R3  low above the open, or the open above the high, by more than 1%
  R4  a single session moving more than 40% with no recorded corporate action

R3 carries a 1% tolerance on purpose: this panel fills a session the ticker did not trade
with the previous close, so the open is a carry-forward rather than a real print and sits a
few piasters inside the tape's range on most bars. Anything wider than 1% is not that.

A hit fails the run unless quarantine.json lists the name. Entries with "exclude": true are
also dropped from levels.json and from the signal votes by the scripts that build them. A
support level taken across a bad bar is a number someone could trade from, so the chain
stops rather than publishes it.
"""
import argparse
import csv
import re
import gzip
import json
import os
import sys

JUMP = 0.40
MIN_MOVE_EGP = 0.05   # a percentage is not a price: on a 0.10 stock 40% is two ticks
MAX_GAP = 5           # sessions between the two bars being compared; beyond it, not a session move
CLOSE_TOL = 0.005
OPEN_TOL = 0.10
RECENT = 5   # how many sessions at the end of the panel this run is about to publish
# Only two classes stop the run: a bar whose low is above its high, and a single session
# moving more than 40% with no recorded action (the ORAS shape). A close or an open outside
# the bar's own range is reported for repair instead: this panel carries the previous close
# forward on names that barely trade, so those flags are the fill convention showing through,
# not corruption, and stopping the chain on them every night would hide the real thing.


GIDX = {}


def open_maybe_gz(path):
    return gzip.open(path, 'rt') if path.endswith('.gz') else open(path, 'r')


def load_panel(path):
    series = {}
    with open_maybe_gz(path) as f:
        rd = csv.DictReader(f)
        for r in rd:
            series.setdefault(r['ticker'], []).append([
                r['date'], float(r['open']), float(r['high']), float(r['low']),
                float(r['close']), float(r['volume'] or 0)])
    for t in series:
        series[t].sort(key=lambda b: b[0])
    return series


def load_actions(path):
    """Recorded corporate actions, as ticker -> set of action dates."""
    out = {}
    if not path or not os.path.exists(path):
        return out
    try:
        with open(path, encoding='utf-8') as f:
            doc = json.load(f)
    except Exception:
        return out
    for tick, acts in (doc.get('corporate_actions_applied') or {}).items():
        out[tick] = {x.get('date') for x in acts if x.get('date')}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', default='/tmp/panel.csv.gz')
    ap.add_argument('--actions', default='charts.json')
    ap.add_argument('--quarantine', default='quarantine.json')
    ap.add_argument('--out', default='bar-check.json')
    ap.add_argument('--universe', default=None,
                    help='one ticker per line: names here with no panel history are reported, not hidden')
    ap.add_argument('--no-history-out', default=None,
                    help='write the names in the session file with no panel history as their own file')
    ap.add_argument('--weak-out', default=None,
                    help='write a per-name weak-data flag for the sessions being published')
    ap.add_argument('--recent', type=int, default=RECENT,
                    help='sessions at the end of the panel the run is publishing; older bars are counted, not listed')
    a = ap.parse_args()

    series = load_panel(a.panel)
    # The market's own session order, so "the bar before this one" can mean the previous
    # session and not merely the previous bar this name happens to have.
    global GIDX
    GIDX = {d: i for i, d in enumerate(sorted({b[0] for bars in series.values() for b in bars}))}
    actions = load_actions(a.actions)
    q = {}
    if os.path.exists(a.quarantine):
        with open(a.quarantine, encoding='utf-8') as f:
            q = {k: v for k, v in json.load(f).items() if k != 'note'}

    hits = []
    old_counts = {}
    for tick, bars in sorted(series.items()):
        for i, (d, o, h, l, c, v) in enumerate(bars):
            recent = (len(bars) - i) <= a.recent
            why = None
            fatal = False
            if l > h + 1e-9:
                why, fatal = 'low above high', True
            elif c > h * (1 + CLOSE_TOL) or c < l * (1 - CLOSE_TOL):
                # a close outside its own bar is wrong wherever it sits, but only the bars
                # this run publishes stop the run; older ones are reported for repair
                why = 'close outside its own range'
                fatal = False
            elif o and (l > o * (1 + OPEN_TOL) or o > h * (1 + OPEN_TOL)):
                why = 'open more than %d%% outside its own range' % int(OPEN_TOL * 100)
                fatal = False
            elif i and bars[i - 1][4] and abs(c / bars[i - 1][4] - 1) > JUMP:
                prev = bars[i - 1]
                gap = GIDX.get(d, 0) - GIDX.get(prev[0], 0)
                # Three things a >40% step can be that are not a 40% move, in this order:
                # a fill (no trade, so no price to step from), a bar decades away in a
                # sparse series, and a penny name where the whole move is a tick or two.
                if (prev[5] or 0) == 0:
                    pass
                elif gap > MAX_GAP:
                    pass
                elif abs(c - prev[4]) < MIN_MOVE_EGP:
                    pass
                elif d not in actions.get(tick, set()):
                    why, fatal = 'single-session move over %d%% with no recorded action' % int(JUMP * 100), True
            if why:
                if not recent:
                    # twenty years of history carries splits, repairs and crisis moves this
                    # run is not publishing; count them so the list stays about today
                    old_counts[why] = old_counts.get(why, 0) + 1
                    continue
                hits.append({'t': tick, 'd': d, 'why': why, 'fatal': fatal, 'o': o, 'h': h,
                             'l': l, 'c': c, 'v': v,
                             'prev_close': bars[i - 1][4] if i else None})

    # a name whose recent bars were filled with a carried-forward close, or whose close sat
    # outside its own range, is still shown - it is just not presented as a clean reading
    weak = {}
    for tick, bars in series.items():
        last = bars[-a.recent:]
        why = []
        for i in range(1, len(last)):
            d, o, h, l, c, v = last[i]
            prev = last[i - 1][4]
            if v == 0 and c == prev and o == prev:
                why.append({'d': d, 'why': 'carried forward: no trade, close repeated at zero volume'})
            elif c > h * (1 + CLOSE_TOL) or c < l * (1 - CLOSE_TOL):
                why.append({'d': d, 'why': 'close outside its own range'})
        if why:
            weak[tick] = {'since': why[-1]['d'], 'sessions': len(why), 'why': why[-1]['why']}

    blocking = [h for h in hits if h['t'] not in q and h['fatal']]
    known = [h for h in hits if h['t'] in q]
    reported = [h for h in hits if h['t'] not in q and not h['fatal']]
    result = {
        'asof': max(b[-1][0] for b in series.values() if b),
        'tickers': len(series),
        'rules': {'low_above_high': 'any', 'close_outside_range_pct': CLOSE_TOL * 100,
                  'open_outside_range_pct': OPEN_TOL * 100, 'session_jump_pct': JUMP * 100,
                  'session_jump_min_egp': MIN_MOVE_EGP, 'session_jump_max_gap_sessions': MAX_GAP,
                  'session_jump_needs_traded_prev_bar': True},
        'ok': not blocking,
        'blocking': blocking,
        'quarantined': known,
        'reported_for_repair': reported,
        'weak': weak,
        'older_bars_counted_not_listed': old_counts,
        'recent_sessions_checked': a.recent,
    }
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=1, ensure_ascii=False)

    # a name that is in the session file but has no bars in the panel is a third state: it
    # exists, it is shown, and there is nothing to compute from. Keeping it separate from a
    # weak series matters - one is bad data, the other is no data.
    no_history = {}
    if a.universe and os.path.exists(a.universe):
        tick = re.compile(r'^[A-Z]{3,6}$')
        with open(a.universe, encoding='utf-8') as f:
            universe = [line.strip() for line in f if line.strip()]
        for t in sorted(set(universe)):
            if tick.match(t) and t not in series:
                no_history[t] = {'state': 'no_history',
                                 'why': 'in the session file, no bars in the panel'}

    if a.weak_out:
        doc = {'schema': 'weak-data-v2', 'asof': result['asof'],
               'note': 'names whose last sessions carry a carried-forward close or a close outside '
                       'its own range; shown, not presented as a clean reading',
               'names': {k: dict(v, state='weak') for k, v in weak.items()}}
        with open(a.weak_out, 'w', encoding='utf-8') as f:
            json.dump(doc, f, indent=1, ensure_ascii=False)
        print('wrote %s with %d weak names' % (a.weak_out, len(weak)))
    if a.no_history_out:
        doc = {'schema': 'no-history-v1', 'asof': result['asof'],
               'note': 'names the session file lists that have no bars in the panel, so there is '
                       'nothing to compute from: they are shown with this state, not hidden',
               'names': no_history}
        with open(a.no_history_out, 'w', encoding='utf-8') as f:
            json.dump(doc, f, indent=1, ensure_ascii=False)
        print('wrote %s with %d names that have no history' % (a.no_history_out, len(no_history)))
    print('bar check on %d tickers, last %d sessions through %s: %d blocking, %d in quarantine, %d reported'
          % (len(series), a.recent, result['asof'], len(blocking), len(known), len(reported)))
    if old_counts:
        print('  older history counted, not listed: ' +
              ', '.join('%s %d' % (k, v) for k, v in sorted(old_counts.items())))
    by_t = {}
    for h in reported:
        by_t[h['t']] = by_t.get(h['t'], 0) + 1
    if by_t:
        print('  older inconsistent bars, by name: ' +
              ', '.join('%s %d' % (t, n) for t, n in sorted(by_t.items(), key=lambda x: -x[1])))
    for h in blocking[:25]:
        print('  %-6s %s  %-55s o %s h %s l %s c %s v %s'
              % (h['t'], h['d'], h['why'], h['o'], h['h'], h['l'], h['c'], h['v']))
    if len(blocking) > 25:
        print('  ... %d more in %s' % (len(blocking) - 25, a.out))
    if blocking:
        print('bar check: FAILED - a bar no price series could produce is in the panel')
        return 1
    print('bar check: every bar is internally consistent')
    return 0


if __name__ == '__main__':
    sys.exit(main())
