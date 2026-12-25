# Orphan rules

Every rule the running platform applies, where it lives, and whether a definition file owns it.

A rule that exists only in code disappears silently in a rewrite: the code is replaced and nobody notices the rule was never written down. This file is the list of those.

| rule | where | decides | status |
| --- | --- | --- | --- |
| `conds-12` | `filter-picks.js:41-82` | which of 12 conditions a name passes | moved_to_registry |
| `cut-selection` | `filter-picks.js:11-17,150-157` | how many conditions a name must pass, and how many names are published | moved_to_registry |
| `weights-map` | `filter-picks.js:19-20` | what each grade is worth | moved_to_registry |
| `weight-source` | `filter-picks.js:84-88` | which grade a condition uses (criteria.json `g`), and the default when it has none | moved_to_registry |
| `strength-reading` | `filter-picks.js:94-106` | the قوي / متوسط / ضعيف reading shown on every row | moved_to_registry |
| `tab-ordering` | `filter-picks.js:142-149` | the order of the indicators table | moved_to_registry |
| `home-ordering` | `filter-picks.js:450-467` | the order of the home list | moved_to_registry |
| `ticker-pattern` | `filter-picks.js:136` | whether a row is a stock at all | moved_to_registry |
| `liquidity-gate` | `filter-picks.js:135` | whether a name reaches scoring | moved_to_registry |
| `bar-check-exclusion` | `filter-picks.js:127-130` | whether a name is kept out because its bars are suspect | moved_to_registry |
| `home-ordering-html` | `index.html:1034-1045` | the order and the visible count of the same home list | duplicate_implementation |
| `strength-reading-html` | `index.html:4225-4245` | the same reading on the chart and detail views | duplicate_implementation |
| `shortlist-sections` | `scripts/build-filters.py:86-211` | which names are in section1 (confirmed breakout) and section2 (candidates) | rule_in_generator |
| `shortlist-warnings` | `scripts/build-filters.py:86-211` | which names are removed by warnings | rule_in_generator |
| `shortlist-ordering` | `scripts/build-filters.py:910-911` | the order the shortlist is written in | rule_in_generator |
| `picks-v2-gates` | `scripts/build-picks-v2.py:8-20,123-175` | the v2 picks list | rule_in_generator |
| `final-verdict-gates` | `final-verdict.json` | the final verdict funnel | rule_in_output_only |
| `decision-v2-rule` | `decision-v2.json` | the decision screen | rule_in_output_only |
| `bar-check-thresholds` | `bar-check.json rules` | when a bar is flagged | defined_in_data |
| `criteria-rule-text` | `criteria-grades.csv column `rule`` | how each criterion is turned into a signal | rule_in_generator |

## Counts

- total: 20
- moved_to_registry: 10
- duplicate_implementation: 2
- rule_in_generator: 5
- rule_in_output_only: 2
- defined_in_data: 1

## The two that matter most

1. **The home list is ordered twice.** `filter-picks.js` orders it by section, then strong combination, then the reading, then ticker. `index.html` orders the same names by strong combination first, then the file order, capped at 15 and 10. Two live rules for one screen.
2. **The strength reading is implemented twice.** `filter-picks.js` reads five inputs; `index.html` reads six (it adds ADX), uses `close` instead of `price`, and appends a staleness suffix. Same thresholds, different inputs, so the two can disagree on the same name.

## What moved

The 10 rules marked `moved_to_registry` are now rows in `rules-registry.json`. `engine.js` holds no threshold, no list and no field name of its own. The golden harness runs that engine against the frozen baseline: 39 of 39 checks, zero differences.

The other 10 are still where they were. A rewrite that ignores them will drop them.

## عيب في المعروض — Presentation defects

These two are not internal tidiness. They change what a reader sees on the screen today, and they
are recorded here rather than fixed: fixing either one changes the order of the home list, and that
needs Sayed's approval with a before/after, in the phase that owns the ordering.

### 1. The home list is ordered by two different rules, and they disagree on 10 of 11 names

| | |
| --- | --- |
| who orders | `filter-picks.js` → `slRows()` (line 450) for the overview block; `index.html` → `loadFS()` (line 1034) for the `#fsBody` block |
| how | slRows: section, then strong combination, then the strength level (strong → medium → weak), then ticker. loadFS: strong combination first, then the order the file was written in, capped at 15 and 10 |
| what it costs today | the same 11 names appear in different positions depending on which block rendered |

The two orders on session 2026-12-24:

```
file order (what loadFS shows):  AMPI MMAT SUGR KABO MOIN AMER ZMID EGSA ACAP MENA TWSA
slRows order (what the overview shows): AMPI KABO MMAT SUGR TWSA MENA ACAP AMER EGSA MOIN ZMID
```

10 of the 11 names sit in a different position: KABO is 4th in one and 2nd in the other, MOIN 4th
and 10th, TWSA 11th and 5th. Nobody has to be wrong for this to happen — two renderers, two rules.

### 2. The strength reading is implemented twice, with different inputs

| | `filter-picks.js` (line 94) | `index.html` (line 4225) |
| --- | --- | --- |
| readings | 5: SuperTrend, Ichimoku, CCI, price vs SMA50, value area, divergence | 6: the same plus ADX |
| price field | `row.price` | `r.close` |
| labels | plain | a staleness suffix appended when the signals file lags |
| declared total | 5 | 6 |
| levels | 3 agree / 0 against = strong, 2 / ≤1 = medium, else weak | same thresholds |

Same thresholds, different inputs: one extra agree can turn متوسط into قوي on one screen and not the
other, and the two views can show different levels for the same name on the same session.
