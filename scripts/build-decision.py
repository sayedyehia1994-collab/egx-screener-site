#!/usr/bin/env python3
"""build-decision.py - the two-stage decision for one session, from the production panel.

RULE (agreed 24 Dec, measured on the build window only):
  the signal is the channel-55 breakout with volume dry-up:
      close > highest high of the previous 55 sessions
      and the previous session's volume < 0.6 x its 20-session average
      and the close is up more than 2% on the session
  the decision adds two conditions that held up on 15 years (see factor analysis):
      near_high_5pct  close within 5% of the 52-week high
      votes_3plus     at least 3 of the five confirmation filters:
                      near 52w high, above the upper Bollinger band, three white soldiers,
                      two consecutive +2% sessions, +3% day on 1.5x volume
  decision = names where BOTH hold. An empty decision is a valid outcome.

Usage: python3 build-decision.py --panel panel.csv.gz [--session 2026-12-23] --out decision-v2.json
"""
import argparse, hashlib, json, os, sys
import pandas as pd

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--panel', required=True)
    ap.add_argument('--session', default='')
    ap.add_argument('--out', default='decision-v2.json')
    ap.add_argument('--panel-commit', default='')
    a = ap.parse_args(argv)

    df = pd.read_csv(a.panel).sort_values(['ticker', 'date'])
    sess = a.session or df['date'].max()
    df = df[df['date'] <= sess]
    panel_last = df['date'].max()
    if panel_last != sess:
        raise SystemExit('SESSION_MISMATCH: asked for %s, panel ends %s' % (sess, panel_last))

    names = []
    for t, g in df.groupby('ticker'):
        g = g.reset_index(drop=True)
        if len(g) < 260 or g['date'].iloc[-1] != sess:
            continue
        c, h, l, o, v = g['close'], g['high'], g['low'], g['open'], g['volume']
        i = len(g) - 1
        hi55 = h.shift(1).rolling(55, min_periods=27).max().iloc[i]
        rv = v / v.rolling(20, min_periods=10).mean()
        chg = c.pct_change(fill_method=None)
        if not (c.iloc[i] > hi55 and rv.iloc[i - 1] < 0.6 and chg.iloc[i] > 0.02):
            continue
        hi52 = h.rolling(250, min_periods=120).max().iloc[i]
        dist = (c.iloc[i] / hi52 - 1) * 100
        near = c.iloc[i] >= 0.95 * hi52
        bbu = (c.rolling(20, min_periods=10).mean() + 2 * c.rolling(20, min_periods=10).std()).iloc[i]
        three = bool(c.iloc[i] > o.iloc[i] and c.iloc[i-1] > o.iloc[i-1] and c.iloc[i-2] > o.iloc[i-2]
                     and c.iloc[i] > c.iloc[i-1] and c.iloc[i-1] > c.iloc[i-2])
        two = bool(chg.iloc[i] > 0.02 and chg.iloc[i-1] > 0.02)
        svg = bool(chg.iloc[i] > 0.03 and rv.iloc[i] > 1.5)
        votes = int(near) + int(c.iloc[i] > bbu) + int(three) + int(two) + int(svg)
        names.append({'ticker': t, 'close': round(float(c.iloc[i]), 2),
                      'breakout_level': round(float(hi55), 2),
                      'relvol_prev': round(float(rv.iloc[i-1]), 2),
                      'change_pct': round(float(chg.iloc[i]) * 100, 2),
                      'dist_from_52w_high_pct': round(float(dist), 2),
                      'turnover': int(c.iloc[i] * v.iloc[i]),
                      'near_high_5pct': bool(near), 'votes': votes, 'votes_3plus': votes >= 3,
                      'strong': bool(near and votes >= 3)})
    names.sort(key=lambda x: (not x['strong'], -x['votes'], -x['turnover']))
    decision = [n['ticker'] for n in names if n['strong']]
    sha = hashlib.sha256(open(a.panel, 'rb').read()).hexdigest()
    doc = {
        'asof': sess,
        'rule': 'قناة 55 + جفاف فوليوم + جوه 5% من قمة 52 أسبوع + 3 أصوات أو أكتر',
        'rule_en': 'channel-55 breakout with volume dry-up, close within 5% of the 52-week high, and >=3 of the five confirmation filters',
        'decision': decision,
        'decision_note': ('مفيش سهم عدّى الشرطين في الجلسة — القرار صفر، وده مقبول' if not decision
                          else 'القرار: %d سهم عدّوا الشرطين' % len(decision)),
        'evidence': 'ملاحظة قوية على 15 سنة بناء (2007 ← 2022-06-29): المجموعة المفلترة n=742 · كسب 5 جلسات 56.2% · وسيط العائد الزائد +1.07 · 20 جلسة +1.33. مش قاعدة مقفولة — التحقق الحقيقي بالسجل اليومي.',
        'candidates': names,
        'panel': {'file': os.path.basename(a.panel), 'sha256': sha, 'commit': a.panel_commit, 'last_session': sess},
    }
    tmp = a.out + '.tmp'
    json.dump(doc, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, a.out)
    print('decision: %s | asof %s | candidates %d | decision %s' % (a.out, sess, len(names), decision))

if __name__ == '__main__':
    main()
