# How to produce a measurement that can go on the page

Anyone measuring a catalogue script must produce a number that is comparable with the
numbers already there. This file is the whole contract. If you follow it, your row can be
applied without a second look. If you deviate, say so in the row's `note` and expect it to
be rejected.

## 1. The data

The panel is the corrected daily panel: one row per ticker per session, columns
`ticker,date,open,high,low,close,volume`, gzipped CSV.

- In the repo's own pipeline it is built fresh each run at `/tmp/panel.csv.gz` by
  `scripts/build-panel.py`.
- For a measurement run outside that pipeline, ask for the current `panel.csv.gz` and use it
  as-is. Do not rebuild it from another source: a number measured on a different panel is not
  comparable, and the correction pass (corporate actions, carried-forward closes, bad prints)
  is part of what makes these numbers honest.
- Only names with at least 200 sessions are used. Anything else is silently dropped by the
  harness.

## 2. The harness

`scripts/indicator-backtest.py` owns the method. You supply one function per script:

```python
def my_rule(o, h, l, c, v):
    """o,h,l,c,v are 1-D numpy arrays for ONE ticker, oldest first, same length.
    Return a boolean array of the same length: True on a session where the rule fires."""
    ...
    return out
```

Register it in a module's `EVENTS` dict under the catalogue id of the script, then run:

```bash
python3 scripts/indicator-backtest.py \
    --panel panel.csv.gz \
    --module your_module.py \
    --only <catalogue_id>,<catalogue_id> \
    --out your_results.json
```

The catalogue id is the 8-character id in the script's TradingView URL
(`tradingview.com/script/<id>-...`). Every row you produce must carry it, because that is how
the result is written back onto the right catalogue row.

## 3. What the harness guarantees, and why you must not change it

- **Entry:** the signal is read at the close of session *i*; entry is the **open of session
  *i+1***. No same-bar fills, no lookahead.
- **Horizons:** 5, 10 and 20 sessions. The page grades on the 5-session figure (`ex5`).
- **Excess return:** each event's return minus the equal-weighted return of that session's
  liquid universe. Liquid means turnover (close x volume) at or above that session's median
  and close at or above 2 EGP.
- **Clipping:** every forward return is clipped at +-25% before the excess is taken. The
  panel still carries a residue of unrepairable corporate actions, and one +600% print would
  otherwise decide the mean of a thousand events on its own.
- **Window:** events from 2019-01-02 onward (the 200-bar warmup plus the start of the usable
  panel).
  Changed on 2026-12-25: it read 2007-12-10 while the panel carried a pre-2019 Yahoo layer.
  The owner removed that layer and the platform now runs on Mubasher and the exchange
  bulletin alone, whose history starts 2019-01-02, so 2007-12-10 no longer exists in the
  data. Every grade on the page was measured inside this window; a grade measured before
  this date is not comparable with one measured after it, which is why each row carries the
  panel and the date it was measured on.
- **Long side only.** Short rules are not measured, and a short-only script is reported as
  not measured rather than inverted into a long one.
- **t-stat:** the t of the mean excess, plus the mean over the first and second half of the
  sample by date. A figure whose t is under 2 is shown as «غير مؤكد» and is never presented
  as established.

If your rule needs a warmup longer than 200 bars, say so in `note`; the harness will simply
produce fewer events.

## 4. The result row

`--out` writes one JSON object per catalogue id:

```json
{
  "<catalogue_id>": {
    "kind": "signal",
    "stats": {
      "5":  {"n": 12179, "ex": 1.055, "t": 13.51, "h1": 1.2, "h2": 0.9, "med": -0.6, "hit": 0.446},
      "10": {"n": 12100, "ex": 1.4,  "t": 12.0,  "h1": 1.1, "h2": 1.0, "med": -0.5, "hit": 0.45},
      "20": {"n": 12000, "ex": 1.8,  "t": 11.0,  "h1": 1.2, "h2": 1.1, "med": -0.4, "hit": 0.46}
    }
  },
  "_meta": {"window_start": "2019-01-02", "window_end": "2026-12-24",
            "sessions": 4977, "tickers": 210, "clip": 0.25}
}
```

Field meanings: `n` events with a forward return, `ex` mean excess in **percentage points**,
`t` the t-stat of that mean, `h1`/`h2` the same mean over the first and second half of the
sample, `med` the median excess, `hit` the share of events with a positive excess.

`ex` is the only number that is graded. Send `med` and `hit` too: they are what shows whether
a positive mean is a majority of small wins or a minority of large ones, and in this
catalogue it is almost always the second.

## 5. What a worker sends back

For each script measured, one line:

```
<catalogue_id> | <script title> | n <events> | ex5 <x.xx> | t5 <x.xx> | med5 <x.xx> | hit5 <0.xxx> | note <what you adapted, or blank>
```

Plus the module file with the rule functions, so the rule can be re-run and audited. A number
without its rule is not accepted: the whole point of this catalogue is that every figure can
be reproduced from something in the repo.

## 6. Grading, so you know where your row will land

| mean excess (5 sessions) | grade |
| --- | --- |
| >= +0.90 | ممتاز |
| +0.60 to +0.89 | جيد جدا |
| +0.40 to +0.59 | جيد |
| +0.20 to +0.39 | مقبول |
| 0 to +0.19 | ضعيف |
| below 0 | ضعيف جدا |

Only جيد and above stay in the visible list. A measured row below +0.40 leaves the list but
keeps its figure in the data, so a re-measurement can bring it back. A row whose t is under 2
is marked «غير مؤكد» and is not treated as established.

## 7. Two rules that come from the user, not from statistics

- **Stocks only.** A script whose subject is crypto, forex, gold, futures, options or a
  foreign index is out. A script merely *demonstrated* on one of those is fine if what it
  measures exists for stocks: MACD is MACD whether the author charted gold.
- **Adaptation is disclosed.** If the published description carries a part we do not
  reproduce, the row says which part. The figure is then ours, not the author's result, and
  the note says so.

## 8. Verification before a row is applied

The user's constraint is that speed must not touch accuracy: a "strong" that turns out weak
because it was measured badly is worse than a slow answer. So every batch that arrives from a
worker is verified before it goes on the page:

1. A sample is drawn: one row in ten, or five rows per batch, whichever is larger.
2. Each sampled row is re-run by the catalogue owner with the harness, from the worker's own
   rule file, and the numbers compared.
3. If a sampled row does not reproduce, the **whole batch is rejected** and reported back. Not
   cherry-picked: a batch that fails anywhere is not trustworthy anywhere.

Two consequences for a worker:
- Send the rule file with the numbers. A number without its rule is not accepted, however good
  it looks: it cannot be reproduced and therefore cannot be verified.
- Reproducibility means the same input gives the same output: no randomness, no wall-clock
  dependence, no hand-tuned parameter that is not in the file.

## 7. Grading a row, stated once and applied to every row

The grade is not a judgement call and not per-file. It is this, in this order:

1. **`|t5| < 2` → «مش مقاس».** A figure whose t is under 2 in either direction is not
   evidence, so it is not graded at all.
2. Otherwise, by `ex5` (percentage points of mean excess return after 5 sessions):

| ex5 | grade |
| --- | --- |
| >= +1.00 | ممتاز |
| +0.60 to +0.99 | جيد جدًا |
| +0.40 to +0.59 | جيد |
| +0.20 to +0.39 | مقبول |
| below +0.20 | مرفوض |

3. **`n < 30` carries a visible «عينة صغيرة» mark.** It still gets the grade the rule gives,
   but the reader is told the sample is too small to lean on.

A row whose grade in a file disagrees with this rule is a defect in the file, not an
exception. `patterns.json` carries the rule itself under `grade_rule`, and every measured
row carries the `panel_sha256` and `measured_at` it was measured on, so a number can always
be traced back to the data behind it.
