#!/usr/bin/env python3
"""build-opinions.py - one opinion per stock per session, for every stock in the panel.

Three lines per stock, computed once here and stored in opinions.json:
  filter      did it pass the published filter, and if not which condition stopped it
  patterns    the measured catalogue patterns active on its last real session, with verdicts
  indicators  the measured indicator rules active on that session, with grades

It changes no rule: the filter verdict comes from build-filters.py's own build_rules(), the
patterns from the same pattern-rules*.py modules the funnel uses, the indicators from
ind-batch1.py. A stock with nothing active says so with an empty list and a plain note.
A stock whose last bar is older than the session carries its own date.
"""
import argparse, csv, gzip, hashlib, importlib.util, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', default='/tmp/panel.csv.gz')
    ap.add_argument('--shortlist', default='filters-shortlist.json')
    ap.add_argument('--definitions', default=os.path.join(HERE, 'pattern-definitions.json'))
    ap.add_argument('--out', default='opinions.json')
    ap.add_argument('--min-bars', type=int, default=200)
    a = ap.parse_args()
    t0 = time.time()

    fn = load_module(os.path.join(HERE, 'build-funnel.py'), 'build_funnel')
    bf = load_module(os.path.join(HERE, 'build-filters.py'), 'build_filters')

    pats = {}
    for mod in ('pattern-rules.py', 'pattern-rules-b2.py', 'pattern-rules-b3.py',
                'pattern-rules-b4.py', 'pattern-rules-b5.py'):
        p = os.path.join(HERE, mod)
        if not os.path.exists(p):
            continue
        try:
            m = load_module(p, mod.replace('.py', '').replace('-', '_'))
            pats.update(getattr(m, 'EVENTS', {}) or {})
        except Exception as e:
            print('opinions: %s did not load (%s)' % (mod, e), file=sys.stderr)
    inds = {}
    ip = os.path.join(HERE, 'ind-batch1.py')
    if os.path.exists(ip):
        inds = dict(load_module(ip, 'ind_batch1').EVENTS)

    defs = {}
    if os.path.exists(a.definitions):
        for r in json.load(open(a.definitions, encoding='utf-8')):
            defs[r.get('id')] = r

    # ---- filter verdicts, from the published filter's own code -------------------------
    df = bf.load_panel(a.panel)
    W = {k: df.pivot(index='date', columns='ticker', values=k).sort_index()
         for k in ('open', 'high', 'low', 'close', 'volume')}
    o, h, l, c, v = W['open'], W['high'], W['low'], W['close'], W['volume']
    f, w, breakout, selective, triple = bf.build_rules(o, h, l, c, v)
    turn = c * v
    liq = ((turn.iloc[-1] >= turn.rolling(20, min_periods=10).median().iloc[-1])
           & (c.iloc[-1] >= 2.0) & (v.iloc[-1] > 0))
    warn = None
    for k, m in w.items():
        row = m.iloc[-1] & liq
        warn = row if warn is None else (warn | row)
    warn = warn.fillna(False).astype(bool)

    SEL_AR = {'near_52w_high_5': 'داخل 5% من أعلى 52 أسبوع', 'bb_above_upper': 'فوق البولنجر العلوي',
              'three_white': 'ثلاث شموع بيضاء', 'psar_flip_up': 'انقلاب Parabolic SAR',
              'two_day_follow': 'جلستين +2% متتاليتين', 'strong_vol_gainer': 'صعود قوي بفوليوم'}
    prev20 = h.shift(1).rolling(20, min_periods=20).max()
    vol50 = v.rolling(50, min_periods=50).mean()
    rng = (h - l).replace(0, np.nan)
    top25 = (h - c) / rng <= 0.25
    last = -1

    def filter_line(t):
        if t not in c.columns:
            return {'passed': False, 'section': None, 'why': ['مش في البانل'], 'detail': 'مش في البانل'}
        brk = bool(f['oneil_breakout'].iloc[last].get(t, False))
        sel = [k for k in SEL_AR if bool(f[k].iloc[last].get(t, False))]
        wn = [k for k in w if bool(w[k].iloc[last].get(t, False))]
        if not bool(liq.get(t, False)):
            fails = []
            if not (turn[t].iloc[last] >= turn[t].rolling(20, min_periods=10).median().iloc[last]):
                fails.append('السيولة أقل من متوسطها 20 جلسة')
            if not (c[t].iloc[last] >= 2.0):
                fails.append('الإغلاق أقل من 2 جنيه')
            return {'passed': False, 'section': None, 'why': fails or ['مش سائل'],
                    'detail': 'خرج من شرط السيولة'}
        if wn:
            return {'passed': False, 'section': None,
                    'why': ['تحذير: ' + bf.WARNING_LABELS.get(k, k) for k in wn],
                    'detail': 'مستبعد بتحذير'}
        if brk:
            return {'passed': True, 'section': 1, 'why': ['اختراق أونيل'], 'detail': 'عدّى القسم الأول'}
        if sel:
            return {'passed': True, 'section': 2, 'why': [SEL_AR[k] for k in sel], 'detail': 'عدّى القسم الثاني'}
        fails = []
        if not (c[t].iloc[last] > prev20[t].iloc[last]):
            fails.append('الإغلاق مش فوق أعلى 20 جلسة')
        if not (v[t].iloc[last] >= 1.5 * vol50[t].iloc[last]):
            fails.append('الفوليوم أقل من 1.5× متوسط 50')
        if not bool(top25[t].iloc[last]):
            fails.append('الإغلاق مش في أعلى 25% من المدى')
        return {'passed': False, 'section': None,
                'why': fails + ['ومفيش فلتر انتقائي شغال'],
                'detail': 'مفيش اختراق ومفيش فلتر انتقائي'}

    # ---- patterns and indicators, per stock -------------------------------------------
    P = fn.load_panel(a.panel)
    stocks = []
    for t in sorted(P):
        rows = P[t]
        fl = filter_line(t)
        entry = {'t': t, 'last': rows[-1][0], 'close': round(float(rows[-1][4]), 2),
                 'filter': fl, 'patterns': [], 'indicators': []}
        if len(rows) < a.min_bars:
            entry['note'] = 'مفيش شموع كفاية (%d بار)' % len(rows)
            stocks.append(entry)
            continue
        O, H, L, C, V = fn.series(rows)
        for pid in fn.PATTERN_IDS:
            fnn = pats.get(pid)
            if not fnn:
                continue
            try:
                sig = fnn(O, H, L, C, V)
            except Exception:
                continue
            if len(sig) and bool(sig[-1]):
                d = defs.get(pid) or {}
                entry['patterns'].append({'id': pid, 'ar': fn.PATTERN_AR.get(pid, pid),
                                          'verdict': d.get('verdict', 'مش مقاس')})
        for k, fnn in inds.items():
            try:
                sig = fnn(O, H, L, C, V)
            except Exception:
                continue
            if len(sig) and bool(sig[-1]):
                nm, g = fn.INDICATOR_GRADE.get(k, (k, ''))
                entry['indicators'].append({'name': nm, 'grade': g})
        if not entry['patterns'] and not entry['indicators']:
            entry['note'] = 'مفيش نمط ولا مؤشر شغال على آخر جلسة'
        stocks.append(entry)

    session = str(c.index[-1].date())
    doc = {'schema': 'opinions-v1', 'session': session,
           'panel_sha256': hashlib.sha256(open(a.panel, 'rb').read()).hexdigest(),
           'stocks_total': len(stocks),
           'passed_filter': sum(1 for s in stocks if s['filter']['passed']),
           'with_pattern': sum(1 for s in stocks if s['patterns']),
           'with_indicator': sum(1 for s in stocks if s['indicators']),
           'built_in_seconds': round(time.time() - t0, 1),
           'stocks': stocks}
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(',', ':'))
    print('opinions: %d stocks, session %s, filter %d, patterns %d, indicators %d, %.1fs, %d bytes'
          % (len(stocks), session, doc['passed_filter'], doc['with_pattern'], doc['with_indicator'],
             doc['built_in_seconds'], os.path.getsize(a.out)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
