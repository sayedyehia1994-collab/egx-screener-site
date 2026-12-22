#!/usr/bin/env python3
"""fundamentals-crosssection.py - what the fundamentals line up with, on one date.

WHAT THIS IS, AND WHAT IT IS NOT
  It is a single cross-section: today's fundamentals against what each stock has
  already done. It describes the past; it does not test prediction. A prediction
  test needs fundamentals as they stood on each past date, and we hold exactly one
  snapshot, so no such test is possible from this data. The output says so in the
  file itself, and the page must show that line with the numbers.

METHOD
  For every name that has both a fundamentals value and a price series:
    trailing return over 5, 20 and 250 sessions (close-to-close, our own panel)
    excess = the name's return minus the equal-weighted return of the covered names
  Names are split into quintiles by the factor, ordered so that Q1 is the side the
  folklore calls good (cheap, high yield, high growth) and Q5 the other side.
  Reported per factor: n, quintile means, Q1-Q5 spread, Spearman rank correlation,
  and a Welch t on the Q1 vs Q5 means. One date, one observation: the t is a shape
  of the cross-section, not evidence of an edge.

USAGE
  python3 scripts/fundamentals-crosssection.py --panel panel3.csv.gz \
      --fundamentals fundamentals.json --out fundamentals-crosssection.json
"""
import argparse, csv, gzip, json, math

FACTORS = [
    # key, label (ar), direction: +1 means high value is the "good" side
    ('pe', 'مكرر الربحية P/E', -1),
    ('div_yield', 'عائد التوزيع', +1),
    ('eps_growth', 'نمو ربحية السهم', +1),
    ('roe', 'العائد على حقوق الملكية', +1),
    ('pb', 'مضاعف الدفترية P/B', -1),
]
HORIZONS = (5, 20, 250)
CLIP = 0.25


def load_panel(path):
    P = {}
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt') as f:
        for r in csv.DictReader(f):
            P.setdefault(r['ticker'], []).append((r['date'], float(r['close'])))
    for t in P:
        P[t].sort()
    return P


def trailing(P, t, h):
    rows = P.get(t) or []
    if len(rows) < h + 1:
        return None
    a, b = rows[-1][1], rows[-1 - h][1]
    if not (a > 0 and b > 0):
        return None
    r = a / b - 1.0
    # same clip as the indicator harness: a bad print or an unrepairable corporate
    # action must not decide a bucket mean on its own
    return max(-CLIP, min(CLIP, r))


def spearman(xs, ys):
    n = len(xs)
    if n < 5:
        return None

    def ranks(v):
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if dx == 0 or dy == 0:
        return None
    return num / (dx * dy)


def median(xs):
    v = sorted(xs)
    n = len(v)
    if not n:
        return None
    m = n // 2
    return v[m] if n % 2 else (v[m - 1] + v[m]) / 2.0


def welch(a, b):
    if len(a) < 3 or len(b) < 3:
        return None
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a) / (len(a) - 1)
    vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1)
    den = math.sqrt(va / len(a) + vb / len(b))
    if den == 0:
        return None
    return (ma - mb) / den


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--fundamentals', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--asof', default=None)
    a = ap.parse_args()

    P = load_panel(a.panel)
    F = json.load(open(a.fundamentals, encoding='utf-8'))
    tick = F.get('tickers') or {}
    asof = a.asof or (sorted({r[0] for v in P.values() for r in v})[-1])

    covered = [t for t in tick if t in P]
    # trailing returns per horizon, over the covered names
    rets = {h: {} for h in HORIZONS}
    for t in covered:
        for h in HORIZONS:
            r = trailing(P, t, h)
            if r is not None:
                rets[h][t] = r
    bench = {h: (sum(v.values()) / len(v) if v else None) for h, v in rets.items()}

    out = {
        'asof': asof,
        'kind': 'cross-section, descriptive only',
        'disclaimer': ('ده وصف للي حصل، مش اختبار تنبؤ: عندنا لقطة أساسيات واحدة بتاريخ النهارده، '
                       'ومفيش سلسلة أساسيات تاريخية. الرقم بيوصف علاقة في تاريخ واحد، ومش دليل على ميزة.'),
        'n_covered': len(covered),
        'n_with_fundamentals': F.get('count'),
        'benchmark': {str(h): (None if bench[h] is None else round(100 * bench[h], 2)) for h in HORIZONS},
        'factors': [],
    }

    for key, label, direction in FACTORS:
        vals = []
        for t in covered:
            r = tick[t]
            v = r.get(key)
            st = r.get(key + '_state')
            if st != 'value' or v is None:
                continue
            vals.append((t, float(v)))
        if len(vals) < 20:
            out['factors'].append({'key': key, 'label': label, 'n': len(vals), 'note': 'too few names'})
            continue
        # order so the first bucket is the "good" side
        vals.sort(key=lambda x: x[1] * direction)
        k = 5
        buckets = [[] for _ in range(k)]
        for i, (t, v) in enumerate(vals):
            buckets[min(k - 1, i * k // len(vals))].append(t)
        entry = {'key': key, 'label': label, 'n': len(vals), 'direction': direction, 'horizons': {}}
        for h in HORIZONS:
            bmeans, bmed, bsizes = [], [], []
            for b in buckets:
                xs = [rets[h][t] - bench[h] for t in b if t in rets[h]]
                bmeans.append(round(100 * sum(xs) / len(xs), 2) if xs else None)
                bmed.append(round(100 * median(xs), 2) if xs else None)
                bsizes.append(len(xs))
            q1 = [rets[h][t] - bench[h] for t in buckets[0] if t in rets[h]]
            q5 = [rets[h][t] - bench[h] for t in buckets[-1] if t in rets[h]]
            xs = [v for _, v in vals if v is not None]
            ys = [rets[h].get(t) for t, _ in vals]
            pair = [(x, y) for x, y in zip(xs, ys) if y is not None]
            rho = spearman([p[0] for p in pair], [p[1] for p in pair]) if len(pair) >= 5 else None
            entry['horizons'][str(h)] = {
                'q_excess_pp': bmeans,
                'q_median_pp': bmed,
                'q_n': bsizes,
                'spread_q1_q5_pp': (None if (q1 and q5) else None) if not (q1 and q5) else round(100 * (sum(q1) / len(q1) - sum(q5) / len(q5)), 2),
                'welch_t': (None if welch(q1, q5) is None else round(welch(q1, q5), 2)),
                'spearman': (None if rho is None else round(rho, 3)),
            }
        out['factors'].append(entry)

    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print('asof', asof, '| covered names', len(covered), '| snapshot names', F.get('count'))
    print('benchmark trailing return (equal-weighted, covered names):',
          {h: out['benchmark'][str(h)] for h in HORIZONS})
    for f in out['factors']:
        if 'note' in f:
            print('%-28s n=%d %s' % (f['label'], f['n'], f['note']))
            continue
        print('\n%s  (n=%d, Q1 = %s)' % (f['label'], f['n'],
              'الطرف اللي العرف بيسميه كويس' if f['direction'] > 0 else 'الأرخص/الأقل'))
        for h in HORIZONS:
            e = f['horizons'][str(h)]
            print('  %3ds excess by quintile %s  spread %s pp  welch t %s  rho %s' % (
                h, e['q_excess_pp'], e['spread_q1_q5_pp'], e['welch_t'], e['spearman']))


if __name__ == '__main__':
    main()
