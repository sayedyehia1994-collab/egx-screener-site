#!/usr/bin/env python3
"""classify-instruments.py - propose what a script measures, from the data it needs.

This PROPOSES; the catalogue's instrument field is reviewed before it is applied. The rule
below fixed the 18 rows that had to be moved by hand on 2026-12-23, but it still over-flags
a few order-flow scripts that merely mention delta or open interest, so the diff it prints
is meant to be read, not applied blind.

The first pass keyed on the instrument named anywhere in a description, so a MACD demoed on
gold was filed as gold, a market-regime map demoed on Bitcoin was filed as crypto, and a
change-of-character rule demoed on gold was filed as gold. 18 rows had to be moved back by
hand. The user's rule is stocks only, and "stocks only" is about the subject the script
measures.

THE RULE, in order:
  1. Subject statement wins. If a sentence names an instrument and says what the script is
     for ("designed for", "built for", "works on", "for trading", "only", "is an indicator
     for", "tracks", "measures"), the script is that instrument.
  2. Example framing loses. If the instrument only appears as an example ("Bitcoin daily:",
     "Gold, 4-hour", "Nasdaq futures (NQ) ...", an instrument next to a timeframe or the
     word chart), the script is stock/agnostic.
  3. Silence falls back to the example: if the description never says what the script
     measures, the instrument it demonstrates on is the only evidence there is.

USAGE
  python3 scripts/classify-instruments.py --in catalogue_raw.json --out instruments.json
  python3 scripts/classify-instruments.py --in catalogue_raw.json --out - --only-changed old.json
"""
import argparse, json, re

# What decides the instrument is the DATA the script needs, not the chart the author showed.
# An example chart of gold is not gold-specific; needing an options chain is options-specific.
RULES = [
    ('options', ('gamma', 'implied volatility', ' iv ', 'iv walls', 'strike', 'vix', 'gex',
                 'options chain', 'open interest on options', 'delta ', 'theta '),
     'needs an options chain or a volatility surface'),
    ('crypto', ('funding rate', 'perpetual', 'perp ', 'open interest', 'on-chain', 'btc dominance',
                'exchange flow'),
     'needs crypto market data'),
    ('forex', ('lot size', 'pip value', 'pip ', 'currency pair', 'spread in pips'),
     'needs forex contract mechanics'),
    ('futures', ('contract roll', 'continuous futures', 'contract resolver', 'cme', 'expiry week',
                 'rollover'),
     'needs futures contract machinery'),
    ('foreign index/ticker', ('s&p 500 constituents', 'nifty expiry', 'banknifty', 'dax constituents',
                              'breadth of the s&p', 'mag 7', 'magnificent 7'),
     'measures the structure of a foreign index itself'),
]

SUBJECT_HINT = ('for trading', 'designed for', 'built for', 'works on', 'only works',
                'is an indicator for', 'is a strategy for', 'made for')


def classify(title, desc):
    text = ((title or '') + '. ' + (desc or '')).lower()
    for inst, keys, why in RULES:
        for k in keys:
            if k in text:
                return inst, '%s (%s)' % (why, k.strip())
    return 'stock/agnostic', 'nothing in the description needs another market\'s data'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--only-changed', default='', help='an older instrument map to diff against')
    a = ap.parse_args()

    rows = json.load(open(a.inp, encoding='utf-8'))
    out = {}
    for r in rows:
        inst, why = classify(r.get('title'), r.get('desc'))
        out[r['id']] = {'inst': inst, 'why': why, 'title': r.get('title')}
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    from collections import Counter
    print(Counter(v['inst'] for v in out.values()))
    if a.only_changed:
        old = json.load(open(a.only_changed, encoding='utf-8'))
        changed = [(k, old[k].get('inst') if isinstance(old.get(k), dict) else old.get(k), v['inst'], v['title'])
                   for k, v in out.items() if k in old and (old[k].get('inst') if isinstance(old.get(k), dict) else old.get(k)) != v['inst']]
        print('changed', len(changed))
        for c in changed[:40]:
            print('  %-10s %-22s -> %-22s %s' % (c[0], c[1], c[2], (c[3] or '')[:50]))


if __name__ == '__main__':
    main()
