#!/usr/bin/env python3
"""apply-batch.py - write measured figures back onto the catalogue rows.

Input is what indicator-backtest.py writes (--out). For every catalogue id in it:
  state -> measured
  verdict -> daily (the rule ran on our daily bars)
  line -> the figure, the t, the event count and the window, in the same wording the
          other measured rows use, plus the note that the rule was adapted when it was
          written for another market.

Also appends the same numbers to indicator-results.csv so the record and the page never
disagree.

USAGE
  python3 scripts/apply-batch.py --results res_batch2.json \
      --catalogue indicators.json --out indicators.json \
      --csv scripts/indicator-results.csv --asof 2026-12-22 \
      --note "مكتوب لسوق تاني واتظبط على اليومي هنا"
"""
import argparse, csv, json, os

COLS = ['indicator', 'window', 'window_start', 'window_end', 'sessions', 'events',
        'ex5', 't5', 'h1_5', 'h2_5', 'ex10', 't10', 'h1_10', 'h2_10',
        'ex20', 't20', 'h1_20', 'h2_20', 'n5', 'n10', 'n20', 'med5', 'hit5',
        'clip', 'note', 'share', 't1', 't2', 't3', 'stopped', 'windows', 'measured_at']


def fmt_line(r, note, meta):
    s5 = r['stats']['5']
    ex = s5['ex']
    sign = '+' if (ex or 0) >= 0 else ''
    head = 'متقاس: %s%.2f نقطة بعد 5 جلسات · t %s · %s إشارة · %s إلى %s' % (
        sign, ex, s5['t'], '{:,}'.format(s5['n']), meta.get('window_start',''), meta.get('window_end',''))
    h1, h2 = s5.get('h1'), s5.get('h2')
    if h1 is not None and h2 is not None:
        head += ' · النص الأول %+.2f والنص التاني %+.2f' % (h1, h2)
        if (h1 > 0) != (h2 > 0):
            head += ' (الاتنين مش في نفس الاتجاه: الرقم كله من نص واحد)'
    else:
        head += ' · مفيش تقسيم نصين للصف ده'
    short = []
    for hh, word in ((2, '2 جلسة'), (3, '3 جلسات'), (6, '6 جلسات')):
        sh = r['stats'].get(str(hh)) or {}
        if sh.get('ex') is not None:
            short.append('%s %+.2f' % (word, sh['ex']))
    if short:
        head += ' · المدى القصير: ' + ' · '.join(short)
    s40 = r['stats'].get('40') or {}
    if s40.get('ex') is not None:
        head += ' · 40 جلسة %+.2f (t %s)' % (s40['ex'], s40.get('t'))
    if s40.get('t20') is not None:
        head += ' · احتمال لمس +20%%: %d%% · +30%%: %d%% · +50%%: %d%% جوه 40 جلسة' % (
            round(s40['t20'] * 100), round(s40['t30'] * 100), round(s40['t50'] * 100))
        bt = meta.get('base_touch') or {}
        if bt.get('t20') is not None:
            head += ' · القاعدة على نفس الداتا: %d%% / %d%% / %d%%' % (
                round(bt['t20'] * 100), round(bt['t30'] * 100), round(bt['t50'] * 100))
            head += ' (الفرق: %+d / %+d / %+d نقطة)' % (
                round((s40['t20'] - bt['t20']) * 100),
                round((s40['t30'] - bt['t30']) * 100),
                round((s40['t50'] - bt['t50']) * 100))
    mfe, mae = s5.get('mfe5'), s5.get('mae5')
    if mfe is not None and mae is not None:
        # what the trade offered inside the five sessions after the signal, before it came back:
        # the best and worst price reached, as a share of the entry price
        head += ' · جوه الـ5 جلسات: أعلى نقطة %+.2f%% وأدنى نقطة %+.2f%%' % (mfe, mae)
    return head + (' · ' + note if note else '')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--results', required=True)
    ap.add_argument('--catalogue', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--csv', default='')
    ap.add_argument('--asof', default='')
    ap.add_argument('--note', default='')
    a = ap.parse_args()

    R = json.load(open(a.results, encoding='utf-8'))
    doc = json.load(open(a.catalogue, encoding='utf-8'))
    cat = doc['catalogue']
    by_id = {r['id']: r for r in cat['rows']}
    meta = R.get('_meta') or {}

    done = []
    for key, val in R.items():
        if key.startswith('_') or not isinstance(val, dict) or val.get('kind') != 'signal':
            continue
        row = by_id.get(key)
        if not row:
            continue
        row['state'] = 'measured'
        row['verdict'] = 'daily'
        row['line'] = fmt_line(val, a.note, meta)
        done.append((key, row['name'], val['stats']['5']))

    # counts, kept in the shape the page reads
    from collections import Counter
    c = Counter(r['state'] for r in cat['rows'])
    cat['counts'] = [[k, c[k]] for k in ('waiting', 'waiting_intraday', 'cannot', 'measured') if k in c]
    v = Counter(r['verdict'] for r in cat['rows'])
    cat['verdict_counts'] = [[k, v[k]] for k in ('daily', 'intraday', 'cannot') if k in v]

    json.dump(doc, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

    if a.csv:
        rows = []
        exists = os.path.exists(a.csv)
        if exists:
            with open(a.csv, encoding='utf-8') as f:
                rows = list(csv.DictReader(f))
        have = {r['indicator']: i for i, r in enumerate(rows)}
        for key, name, s5 in done:
            if name in have:
                # a re-measurement replaces the record: the csv must never carry a stale figure
                rows[have[name]] = None
            st = R[key]['stats']
            st10 = st.get('10') or {}
            st20 = st.get('20') or {}
            rec = {k: '' for k in COLS}
            rec.update({'indicator': name, 'window': '20y',
                        'window_start': meta.get('window_start', ''), 'window_end': meta.get('window_end', ''),
                        'sessions': meta.get('sessions', ''), 'events': s5['n'],
                        'ex5': s5['ex'], 't5': s5['t'], 'h1_5': s5['h1'], 'h2_5': s5['h2'],
                        'ex10': st10.get('ex', ''), 't10': st10.get('t', ''), 'h1_10': st10.get('h1', ''), 'h2_10': st10.get('h2', ''),
                        'ex20': st20.get('ex', ''), 't20': st20.get('t', ''), 'h1_20': st20.get('h1', ''), 'h2_20': st20.get('h2', ''),
                        'n5': s5['n'], 'n10': st10.get('n', ''), 'n20': st20.get('n', ''),
                        'med5': s5['med'], 'hit5': s5['hit'], 'clip': meta.get('clip', ''),
                        'note': a.note, 'measured_at': a.asof})
            rows.append(rec)
        rows = [r for r in rows if r is not None]
        with open(a.csv, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            for r in rows:
                w.writerow({k: r.get(k, '') for k in COLS})
        print('csv rows', len(rows))

    print('rows updated', len(done), '| counts', cat['counts'], '| verdicts', cat['verdict_counts'])
    for key, name, s5 in done:
        print('  %-10s %-42s ex5 %+.2f t %s n %d' % (key, name[:42], s5['ex'], s5['t'], s5['n']))


if __name__ == '__main__':
    main()
