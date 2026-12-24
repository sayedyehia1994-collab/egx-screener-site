#!/usr/bin/env python3
"""final-verdict.py - the one screen that answers «كام سهم أدخل فيهم؟».

No relative-time words anywhere on the screen: the session date is the only time reference.

Every number on it comes from the panel and the repo's own rules; nothing is invented here.

THE FIVE GATES (all must hold on the same session)
  1 official breakout   close > the highest HIGH of the previous 20 sessions (donchian20_break)
  2 fresh breakout      that breakout happened on this session, or one of the two before it
  3 liquidity           turnover (close x volume) on the session >= 1,000,000 EGP
  4 a confirmed vote    at least one of the 20 confirmed indicators (hit rate >= 34%, |t| >= 2)
                        fires on the same session
  5 sane stop           entry - stop <= 8% of entry

Verdict per name: ادخل (all five) / استنى (1-4 hold, stop wider than 8%) / متخشش (with the reason).

usage: final-verdict.py --panel /tmp/panel.csv.gz --session 2026-12-23 --out /tmp/verdict-2026-12-23.json
"""
import argparse, csv, gzip, importlib.util, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
LIQ = 1_000_000.0
STOP_MAX = 8.0
FRESH = 3
MIN_PRICE = 2.0          # the site's own price floor (build-filters / screener gate)

# the 20 confirmed indicators: hit rate >= 34% and |t| >= 2 on the 2026-12-24 measurement
CONFIRMED = [
    ('7iE4jpFE', "Freedom SMA's"),
    ('rVl6bofO', 'Adaptive Breakout Pattern Filter'),
    ('jZDQicaJ', 'MOMENTUM BREAKOUT PRO [Kelly carter]'),
    ('6CMpDeM5', 'RVOL Breakout Candles'),
    ('i4LESAAL', 'Power Bar Finder'),
    ('N6uZaEsY', 'Regression Channel [Signal Pilot]'),
    ('iyNAS66o', 'Stair Reversal Ladder Strategy [BullByte X PineIndicators]'),
    ('sC964a3T', 'Market Regime Transition Map Strategy'),
    ('LuUmzY6N', 'Raw Range Expansion Highlighter'),
    ('X7Dohim0', 'Support and Resistance Scorecard [Quantum Algo]'),
    ('c3o5EDms', 'Rolling Volume Profile'),
    ('MzQ33Ghn', 'Nadaraya-Watson Envelope [Signal Pilot]'),
    ('E88XeBrh', 'Slipstream | Pressure Breakout with Swing-Vector Target'),
    ('YwTU0PTB', 'ATR-14 Dollar Range'),
    ('o6ITfsST', 'ALBERT Market Structure Intelligence V6'),
    ('xh8dEFW8', 'Trend Strength Mesh'),
    ('Nbuylk7G', 'Expected Range Map'),
    ('hcrvrGbc', 'KS_QuantEdge'),
    ('FqxQvZI5', 'Channel Ratchet Desk [AlgoNexta]'),
    ('sZ6D5V0E', 'MA Ribbon: 2-8 Lines [JG]'),
]
RULE_HIT = 0.38          # the official rule's hit rate, from scripts/indicator-hitrates.json


def load_rules():
    order = ['rules_w1_src.py', 'w1-rules.py', 'w1-rules3.py', 'w1-rules6.py', 'w1-rules12.py',
             'w1-rules13.py', 'w1-rules21.py', 'w2-rules.py', 'w4-rules.py',
             'batch-indicators.py', 'measure-w3.py', 'batch-2026-12-24-a.py']
    ev = {}
    for f in order:
        p = os.path.join(HERE, f)
        if not os.path.exists(p):
            continue
        spec = importlib.util.spec_from_file_location('fv_' + f.replace('-', '_').replace('.', '_'), p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        for k, fn in (getattr(m, 'EVENTS', {}) or {}).items():
            ev[k] = fn
    return ev


def load_plans_module():
    spec = importlib.util.spec_from_file_location('fv_plans', os.path.join(HERE, 'build-plans.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def load_panel(path, min_bars=200):
    P = {}
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt') as f:
        for row in csv.DictReader(f):
            P.setdefault(row['ticker'], []).append(
                (row['date'], float(row['open']), float(row['high']),
                 float(row['low']), float(row['close']), float(row['volume'])))
    out = {}
    for t, rows in P.items():
        rows.sort()
        if len(rows) < min_bars:
            continue
        out[t] = {
            'd': [r[0] for r in rows],
            'o': np.array([r[1] for r in rows]),
            'h': np.array([r[2] for r in rows]),
            'l': np.array([r[3] for r in rows]),
            'c': np.array([r[4] for r in rows]),
            'v': np.array([r[5] for r in rows]),
        }
    return out


def breakout_series(h, c, n=20):
    """close > the highest high of the previous n sessions (the official rule, shift(1))."""
    m = len(c)
    out = np.zeros(m, dtype=bool)
    for i in range(n, m):
        out[i] = c[i] > h[i - n:i].max()
    return out


def run(session, panel, events, plans_mod, names, logos, universe=None):
    rows = []
    funnel = {'panel': len(panel), 'traded': 0, 'breakout_today': 0,
              'breakout_fresh': 0, 'liquid': 0, 'priced': 0, 'voted': 0, 'stop_ok': 0,
              'excluded_price': 0, 'excluded_short_history': 0}
    candidates = []
    for tk, s in panel.items():
        d = s['d']
        if session not in d:
            continue
        i = d.index(session)
        if i < 60:
            continue
        funnel['traded'] += 1
        bo = breakout_series(s['h'], s['c'])
        if bo[i]:
            funnel['breakout_today'] += 1
        fresh = [j for j in range(max(0, i - FRESH + 1), i + 1) if bo[j]]
        if not fresh:
            continue
        funnel['breakout_fresh'] += 1
        turnover = float(s['c'][i] * s['v'][i])
        if turnover < LIQ:
            continue
        funnel['liquid'] += 1
        if float(s['c'][i]) < MIN_PRICE:
            # the site's price floor is a standing rule; a sub-2-EGP name is out, not «استنى»
            funnel['excluded_price'] += 1
            continue
        funnel['priced'] += 1
        # condition 4: a confirmed indicator firing on this session
        votes = []
        for cid, nm in CONFIRMED:
            fn = events.get(cid)
            if not fn:
                continue
            try:
                e = fn(s['o'], s['h'], s['l'], s['c'], s['v'])
            except Exception:
                continue
            if len(e) == len(s['c']) and bool(e[i]):
                votes.append(nm)
        if not votes:
            continue
        funnel['voted'] += 1
        # condition 5: the plan's stop, measured from the plan's own entry
        ser = {k: list(v[:i + 1]) for k, v in s.items()}
        pl = plans_mod.plan(ser, session)
        if 'entry' not in pl:
            continue
        stop_pct = pl.get('stop_pct')
        ok_stop = stop_pct is not None and stop_pct <= STOP_MAX
        if ok_stop:
            funnel['stop_ok'] += 1
        bo_day = d[max(fresh)]
        candidates.append({
            't': tk,
            'nm': names.get(tk) or tk,
            'logo': (logos.get(tk) or ''),
            'entry': pl['entry'], 'entry_label': pl.get('entry_label'),
            'stop': pl['stop'], 'stop_pct': stop_pct,
            'target': pl['target'], 'target_pct': pl.get('target_pct'),
            'rr': pl.get('rr'),
            'close': pl.get('close'),
            'turnover': round(turnover / 1e6, 1),
            'breakout_day': bo_day,
            'sessions_since': i - max(fresh),
            'n': len(votes), 'inds': votes,
            'hit': RULE_HIT,
            'verdict': 'ادخل' if ok_stop else 'استنى',
            'reason': ('اختراق جديد · %d مؤكد · سيولة %.1fم' % (len(votes), turnover / 1e6)) if ok_stop
                      else ('الوقف بعيد %.1f%%' % (stop_pct or 0)),
        })
    # ادخل first, then by how many confirmed indicators agree, then by liquidity
    candidates.sort(key=lambda r: (0 if r['verdict'] == 'ادخل' else 1, -r['n'], -r['turnover']))
    # names on the board with too little history to run the confirmed indicators on
    if universe:
        for tk in universe:
            if tk not in panel:
                funnel['excluded_short_history'] += 1
    return {'asof': session, 'rule_hit': RULE_HIT, 'gates': {
        'breakout': 'إغلاق فوق أعلى high في الـ20 جلسة السابقة',
        'fresh': 'الاختراق في آخر 3 جلسات',
        'liquidity_egp': LIQ, 'min_price_egp': MIN_PRICE,
        'confirmed_indicators': len(CONFIRMED), 'stop_max_pct': STOP_MAX},
        'funnel': funnel,
        'passed': sum(1 for c in candidates if c['verdict'] == 'ادخل'),
        'rows': candidates}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--session', required=True)
    ap.add_argument('--names-json', default=None, help='platform session JSON for names/logos')
    ap.add_argument('--logos', default='logos_local.json')
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    root = os.path.dirname(HERE)
    panel = load_panel(a.panel)
    events = load_rules()
    plans_mod = load_plans_module()
    names, logos = {}, {}
    if a.names_json and os.path.exists(a.names_json):
        doc = json.load(open(a.names_json, encoding='utf-8'))
        for s in doc.get('stocks') or []:
            names[s['ticker']] = s.get('name')
            if s.get('logo_id'):
                names[s['ticker']] = s.get('name')
    lp = os.path.join(root, a.logos)
    if os.path.exists(lp):
        logos = json.load(open(lp, encoding='utf-8'))
    universe = None
    if a.names_json and os.path.exists(a.names_json):
        doc = json.load(open(a.names_json, encoding='utf-8'))
        universe = [s['ticker'] for s in (doc.get('stocks') or [])
                    if s.get('traded_this_session') or s.get('has_data')]
    res = run(a.session, panel, events, plans_mod, names, logos, universe)
    body = json.dumps(res, ensure_ascii=False, separators=(',', ':'))
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(body)
    print('session %s · passed %d · candidates %d · funnel %s'
          % (a.session, res['passed'], len(res['rows']), json.dumps(res['funnel'])))
    for r in res['rows'][:8]:
        print('  %-5s %-28s %s · دخول %s · وقف %s (%s%%) · هدف %s · %d مؤشر'
              % (r['t'], (r['nm'] or '')[:28], r['verdict'], r['entry'], r['stop'],
                 r['stop_pct'], r['target'], r['n']))


if __name__ == '__main__':
    sys.exit(main())
