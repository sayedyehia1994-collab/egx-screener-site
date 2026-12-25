#!/usr/bin/env python3
"""build-funnel.py - the per-stock funnel for the tab «نتائج الفلتر والمؤشرات والنماذج».

WHAT IT DOES
  Takes the stocks the platform's own filter passed (filters-shortlist.json, written by
  build-filters.py) and asks every wired rule for its opinion on each one, on that stock's
  own last real session. Writes funnel.json for the page to read.

  It decides nothing. The set of stocks is exactly the set in filters-shortlist.json:
  this script never adds, drops or re-ranks a stock, and it does not re-run the filter.

WHEN THERE IS NO SESSION
  A Friday or a holiday leaves filters-shortlist.json and the panel on the previous
  session. The script still writes funnel.json, carrying that session's date, so the page
  shows the same numbers with an honest «آخر جلسة» instead of going red or blank.

WIRED RULES
  Patterns: every id in PATTERN_IDS below, imported from scripts/pattern-rules*.py. Those
  are the measured catalogue rules; each was checked against its own recorded event count
  before being wired (see the batch report). Adding an id here is the only way a pattern
  reaches the page.
  Indicators: every rule in scripts/ind-batch1.py with its measured grade.
"""
import argparse, csv, gzip, hashlib, importlib.util, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

PATTERN_IDS = [
    'abcd_bull', 'broadening', 'hs_bottom', 'hs_bottom_vol', 'gap_breakaway', 'gap_exhaustion',
    'breakout_day_volume', 'vertical_run_up', 'wide_range_day_up', 'bull_pennant',
    'rounding_bottom', 'price_channel_up', 'smc_eqh', 'smc_idm', 'diamond_bottom',
    'asc_triangle', 'gap2h',
]

PATTERN_AR = {
    'abcd_bull': 'AB=CD شراء', 'broadening': 'الاتساع', 'hs_bottom': 'الرأس والكتفين المقلوب',
    'hs_bottom_vol': 'الرأس والكتفين المقلوب + فوليوم', 'gap_breakaway': 'فجوة انطلاق',
    'gap_exhaustion': 'فجوة إنهاء', 'breakout_day_volume': 'اختراق بفوليوم',
    'vertical_run_up': 'صعود عمودي', 'wide_range_day_up': 'شمعة واسعة صاعدة',
    'bull_pennant': 'الراية الصاعدة', 'rounding_bottom': 'القاع الدائري',
    'price_channel_up': 'قناة صاعدة', 'smc_eqh': 'قمم متساوية', 'smc_idm': 'IDM',
    'diamond_bottom': 'النموذج الماسي', 'asc_triangle': 'المثلث الصاعد', 'gap2h': 'فجوة ساعتين',
}

INDICATOR_GRADE = {
    'macd_cross_up': ('MACD(12,26,9)', 'مقبول'), 'stoch_cross_up': ('Stochastic(14,3,3)', 'ضعيف'),
    'obv_cross_up': ('OBV', 'ضعيف'), 'cmf_cross_up': ('Chaikin MF(20)', 'مقبول'),
    'kama_cross_up': ('KAMA(10,2,30)', 'ضعيف'), 'williams_r_cross_up': ('Williams %R(14)', 'ضعيف جدًا'),
    'roc_cross_up': ('ROC(12)', 'ضعيف'), 'ppo_cross_up': ('PPO(12,26,9)', 'مقبول'),
    'ao_cross_up': ('Awesome Oscillator', 'مقبول'), 'cmo_cross_up': ('CMO(14)', 'ضعيف'),
}


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def load_panel(path):
    P = {}
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt') as fh:
        for row in csv.reader(fh):
            if not row or row[0] == 'ticker':
                continue
            try:
                P.setdefault(row[0], []).append(
                    (row[1], float(row[2]), float(row[3]), float(row[4]), float(row[5]), float(row[6])))
            except (ValueError, IndexError):
                continue
    return P


def series(rows):
    return (np.array([r[1] for r in rows], float), np.array([r[2] for r in rows], float),
            np.array([r[3] for r in rows], float), np.array([r[4] for r in rows], float),
            np.array([r[5] for r in rows], float))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', default='/tmp/panel.csv.gz')
    ap.add_argument('--shortlist', default='filters-shortlist.json')
    ap.add_argument('--definitions', default=os.path.join(HERE, 'pattern-definitions.json'))
    ap.add_argument('--out', default='funnel.json')
    ap.add_argument('--min-bars', type=int, default=200)
    a = ap.parse_args()

    if not os.path.exists(a.shortlist):
        print('funnel: no %s yet, nothing to write' % a.shortlist, file=sys.stderr)
        return 0
    with open(a.shortlist, 'rb') as f:
        shortlist_bytes = f.read()
    short = json.loads(shortlist_bytes)
    shortlist_sha = hashlib.sha256(shortlist_bytes).hexdigest()
    expected_panel_sha = (short.get('panel') or {}).get('sha256')
    digest = hashlib.sha256()
    with open(a.panel, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(chunk)
    if digest.hexdigest() != expected_panel_sha:
        sys.exit('funnel: panel fingerprint does not match the shortlist; keeping the previous output')
    picks = []
    for sec in ('section1', 'section2'):
        for s in (short.get(sec) or {}).get('stocks') or []:
            t = s.get('ticker')
            if t and t not in picks:
                picks.append(t)
    if not picks:
        print('funnel: the shortlist is empty this session; writing an empty funnel', file=sys.stderr)

    defs = {}
    if os.path.exists(a.definitions):
        for r in json.load(open(a.definitions, encoding='utf-8')):
            defs[r.get('id')] = r

    pats = {}
    for mod in ('pattern-rules.py', 'pattern-rules-b2.py', 'pattern-rules-b3.py',
                'pattern-rules-b4.py', 'pattern-rules-b5.py'):
        p = os.path.join(HERE, mod)
        if not os.path.exists(p):
            continue
        try:
            m = load_module(p, mod.replace('.py', '').replace('-', '_'))
            for k, fn in (getattr(m, 'EVENTS', {}) or {}).items():
                pats[k] = fn
        except Exception as e:                                  # a broken module must not stop the funnel
            print('funnel: %s did not load (%s)' % (mod, e), file=sys.stderr)

    inds = {}
    ip = os.path.join(HERE, 'ind-batch1.py')
    if os.path.exists(ip):
        try:
            inds = dict(load_module(ip, 'ind_batch1').EVENTS)
        except Exception as e:
            print('funnel: ind-batch1.py did not load (%s)' % (e,), file=sys.stderr)

    P = load_panel(a.panel)
    stocks = []
    for t in picks:
        rows = P.get(t) or []
        if len(rows) < a.min_bars:
            stocks.append({'t': t, 'last': None, 'close': None, 'chg': None,
                           'patterns': [], 'indicators': [],
                           'note': 'مفيش شموع كفاية في البانل لهذا السهم'})
            continue
        O, H, L, C, V = series(rows)
        p_out = []
        for pid in PATTERN_IDS:
            fn = pats.get(pid)
            if not fn:
                continue
            try:
                sig = fn(O, H, L, C, V)
            except Exception:
                continue
            if len(sig) and bool(sig[-1]):
                d = defs.get(pid) or {}
                p_out.append({'id': pid, 'ar': PATTERN_AR.get(pid, pid),
                              'side': d.get('side', ''), 'verdict': d.get('verdict', 'مش مقاس')})
        i_out = []
        for k, fn in inds.items():
            try:
                sig = fn(O, H, L, C, V)
            except Exception:
                continue
            if len(sig) and bool(sig[-1]):
                nm, g = INDICATOR_GRADE.get(k, (k, ''))
                i_out.append({'name': nm, 'grade': g})
        stocks.append({
            't': t, 'last': rows[-1][0], 'close': round(float(C[-1]), 2),
            'chg': round(float((C[-1] / C[-2] - 1) * 100), 2) if len(C) > 1 else None,
            'patterns': p_out, 'indicators': i_out,
        })

    note = str(short.get('note') or (short.get('panel') or {}).get('note') or '')
    liquid = {'note': note or None, 'names': None, 'universe': None,
              'last_session': (short.get('panel') or {}).get('last_session')}
    try:
        import re as _re
        m = _re.search(r'(\d+)\s*of\s*(\d+)', note)
        if m:
            liquid['names'] = int(m.group(1))
            liquid['universe'] = int(m.group(2))
    except Exception:
        pass
    doc = {'asof': short.get('asof'), 'entered': liquid.get('universe') or 251,
           'shortlist_sha256': shortlist_sha, 'panel_sha256': expected_panel_sha,
           'liquid': liquid,
           'picks': len(picks), 'stocks': stocks,
           'note': ('القايمة نفسها من filters-shortlist.json — مفيش سهم اتضاف أو اتشال هنا'
                    if picks else 'الفلتر مطلّعش حاجة الجلسة دي')}
    with open(a.out, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(',', ':'))
    fired_p = sum(1 for s in stocks if s['patterns'])
    fired_i = sum(1 for s in stocks if s['indicators'])
    print('funnel: %d stocks from the shortlist (%s); patterns fired on %d, indicators on %d'
          % (len(picks), doc['asof'], fired_p, fired_i))
    return 0


if __name__ == '__main__':
    sys.exit(main())
