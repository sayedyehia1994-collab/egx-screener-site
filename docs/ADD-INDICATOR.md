# Adding a catalogue script to the indicators tab

The path is the same for every script, strong or weak. It has five steps and one gate. A row
that skips a step does not go on the page.

Everything below assumes the catalogue row exists in `indicators-catalogue.json` (the 932-row
catalogue, keyed by the 8-character id in the script's TradingView URL).

## 0. The gate, first

- **Code must be open.** Fetch the Pine source (step 1). If `scriptAccess` is not
  `open_no_auth`, or the source comes back empty, the row is marked «الكود مش متاح» and stops
  here. Nothing is rebuilt from a description and nothing is approximated: a guessed rule is
  worse than a missing row.
- **Stocks only.** A script whose subject is crypto, forex, gold, futures, options or a
  foreign index is out (MEASURE.md §7).
- **A number, or no card.** A script with no long-entry condition at all (a pure plot, a
  session clock, a dashboard) is not given a score; it can still have a card that says why.

## 1. Where the code comes from

```
python3 scripts/fetchpine.py <first> <last>      # the worker's sweep, for a range of rows
```

For a single id, the two calls it makes are:

1. `GET https://www.tradingview.com/script/<id>-...` and read `script_id_part":"PUB;<hex>"`.
2. `GET https://pine-facade.tradingview.com/pine-facade/get/PUB%3B<hex>/1?no_4h_data=true`
   and read `.source` and `.scriptAccess`.

Save the source as `scripts/pine/<id>.pine`. It is committed with the rule, so every figure on
the page can be traced back to the exact code it came from.

## 2. Where the rule lives

`scripts/tv-indicators.py` (or a `batch-YYYY-MM-DD-*.py` module next to it, for a batch).
One function per script:

```python
def my_rule(o, h, l, c, v):
    """o,h,l,c,v: one ticker's daily arrays, oldest first. Return a bool array, True on the
    session where the rule fires. Long side only."""
```

Register it in that module's `EVENTS` dict under the script's **display label** (the label the
card uses, which is also the `indicator` value in `scripts/indicator-results.csv`):

```python
EVENTS['My Script Name'] = my_rule
```

Port the rule from the source, not from the description: the same inputs, the same defaults,
the same state. If the source has a part that cannot be reproduced on a daily panel (a
higher-timeframe request, a 15-minute series, a pattern memory), say which part in the row's
`note` and in the card text, and expect the figure to be read as ours, not the author's.

## 3. Where the measurement comes from

```bash
python3 scripts/indicator-backtest.py --panel panel.csv.gz --module my-module.py \
        --only <catalogue id> --out my-results.json
```

The method is MEASURE.md and it is not negotiable: signal at the close of session *i*, entry
at the open of *i+1*, horizons 5/10/20, excess over the equal-weighted liquid universe of the
same session, forward returns clipped at ±25%, events from 2007-12-10, long side only, t-stat
plus the two halves. The 5-session figure (`ex5`) is the one graded.

Write one row per script into `scripts/indicator-results.csv`, `window` = `20y`. If the label
already has a `20y` row, **append** the new one: `fig()` in `refresh-signals.py` takes the
last row for a label, so a re-measurement supersedes the earlier one instead of being shadowed.

The hit rate (+2% within five sessions after the entry) is a second measure of the same rule
and lives in `scripts/indicator-hitrates.json`, keyed by catalogue id, with its `t` and its two
halves. It is what the card shows next to the excess return.

## 4. Where the row is built

`scripts/refresh-signals.py`, in the `tv_cards` list:

```python
tvcard('myscript', 'My Script Name', 'My Script Name',
       'https://www.tradingview.com/script/<id>-.../',
       'شرط الدخول بكلمات قليلة',
       line2_extra='أي حاجة مش متكررة في الوصف',
       cat='<catalogue id>'),
```

- `tvcard` reads the figures from the CSV row and the hit rate from the hit-rate file; nothing
  is typed by hand on the card.
- `cat=` is what makes the hit rate and its `· غير مؤكد` mark appear (|t| < 2).
- `hit_line1=True` puts the hit rate on the measured line itself.
- `picks` come from running the same function on the last bar of every ticker, gated by
  liquidity (turnover at or above the session median, close ≥ 2 EGP) and 220 bars of history.

## 5. The gate before the row ships

A row enters the tab only if all of these hold, measured on our own panel:

| test | threshold |
| --- | --- |
| hit rate (+2% in 5 sessions) | ≥ 34% (the base rate is 33.5% on the same panel) |
| hit-rate t | \|t\| ≥ 2 |
| mean excess, 5 sessions | ≥ +0.40 for «جيد» and above |
| events | ≥ 100 |
| halves | the two halves point the same way |

A row that fails stays out and says why in the report. A row that passes but is close to a
line carries its caveat on the card («غير مؤكد», or the shorter-horizon figure in the text).

## 6. What must not change

Adding a row must not change what the page already shows:

- `indicators.json` is edited by inserting the new card objects only. The `catalogue` block,
  the `consensus` block and every existing card stay byte-identical.
- A new card does **not** vote in the consensus block unless that is asked for separately:
  enrolling it changes which stocks the agreement list shows.
- `decision.json`, `signals.json` and `filters.json` are not touched by an indicator addition.

The check is a byte comparison, not a look at the page:

```bash
git show HEAD~1:indicators.json > /tmp/before.json
python3 - <<'PY'
import json
a=json.load(open('/tmp/before.json')); b=json.load(open('indicators.json'))
by={x['id']:x for x in b['indicators']}
print('existing rows identical:', all(json.dumps(x,sort_keys=True)==json.dumps(by[x['id']],sort_keys=True) for x in a['indicators']))
print('consensus identical:', json.dumps(a['consensus'],sort_keys=True)==json.dumps(b['consensus'],sort_keys=True))
print('rows', len(a['indicators']), '->', len(b['indicators']))
PY
```

## Worked example

Batch 2026-12-24 added four rows this way. `scripts/batch-2026-12-24-a.py` holds the rules,
`scripts/pine/` the four sources, the CSV the re-measured rows, and the cards in
`refresh-signals.py` are named `freedom`, `abpf`, `powerbar` and `smrm`. Three of the four
carried an earlier, looser build in the catalogue; the re-measured figures differ and the card
shows the re-measured one.
