# Legacy baseline — the platform as it stands

Frozen 2026-12-25, before any migration code. This folder is the reference the new engine is
measured against: whatever the rewrite does, these files say what the old one did on the
session it did it on.

**Nothing in the repo was changed to produce it.** The repo was read at commit
`b4049740c5df85cc4e4a991ce69881ad9ad92a79` (main, 2026-12-25 17:11 UTC) with a clean
`git status`, and every input file's sha256 is recorded in `legacy-manifest.json`.

## What is in here

| file | what it holds |
| --- | --- |
| `legacy-results.json` | what each screen showed: the home list (11 names) and the indicators-tab list (13 names out of 245 scored), with every name's rank, the rules it passed and failed, its weight, its score, its reading, and why each dropped name was dropped |
| `legacy-rules.json` | every rule as the repo states it: 261 criteria fields, 38 graded criteria, 46 filters — each with its id, grade, weight, coverage and figures, plus the 16 places where `criteria.json` and `criteria-grades.csv` disagree |
| `legacy-indicators.json` | the indicators: the graded 33, the catalogue's 932 rows by state, the stated 240 measured, the consensus rows, the market-state reading, and the measurement window each group was measured on |
| `legacy-config.json` | the engine's settings: the 12 conditions and their weights, the cut, the screening gates, the liquidity and price floors, the bar-check rules, the session |
| `legacy-manifest.json` | the commit, the data version, the last session, the counts, the sha256 of every input and of the four files above, and the screenshot slots (pending) |

## How it was produced

```
node build-baseline.js --repo /path/to/egx-screener-site --out migration/baseline
```

The two lists are not recomputed by a reimplementation: the script loads the site's own
`filter-picks.js`, calls `slRows()` for the home screen and `compute()` for the indicators
tab, exactly as the page does. The numbers are the page's numbers.

## The counts, and that they add up

| | |
| --- | --- |
| screener rows | 299 |
| scored by the 12 conditions | 245 |
| skipped | 54 — 46 with no volume or turnover that session, 4 marked by `bar-check.json`, 4 with a non-ticker symbol |
| on the indicators list | 13 (cut at 10 of 12 conditions, total weight 11.25) |
| on the home list | 11 (1 confirmed breakout + 10 candidates) |
| removed by warnings from the home list | 5 |

`legacy-results.json` → `reconciliation.adds_up` is `true`: 245 + 54 = 299. The script refuses
to write the files if that ever stops being true.

## What it records rather than repairs

**Do not fix these on the way past.** Every one of them is a known disagreement that gets
resolved in a later phase, with a decision and a record. Repairing one by accident while
rewriting something else would move the reference the whole migration is measured against,
and the change would look like a bug fix instead of a decision.

- **16 grade conflicts.** For 16 of the 38 graded criteria, `criteria.json` gives one grade and
  `criteria-grades.csv` gives another, both dated 2026-12-24: Beta, Change, ChangeFromOpenAbs,
  Volatility, Volume, VolumeChange, VolumeChangeAbs, AverageDailyRange, AverageDayRangePercent,
  AverageDirectionalIndex, AverageTrueRange, AverageTrueRangePercent, AwesomeOscillator,
  MoneyFlow, RateOfChange, UltimateOscillator. Both values are kept side by side in
  `legacy-rules.json` → `conflicts`. Nothing was picked.
- **Two measurement windows.** The 46 filters were measured on the older 2006-2026 panel (209
  names); the indicators were re-measured on the archive panel. `legacy-indicators.json` →
  `window` states both.
- **Two counts that do not match their own files.** `indicators.json` states 240 measured while
  its catalogue carries 302 rows in state `measured`; `filters.json` states 112 measured rules
  while its catalogue carries 46 graded rows. Both readings are recorded; neither was changed.

## Pending

Screenshots are not taken here. `legacy-manifest.json` → `screenshots` lists the five slots
(390px and 1280px home, 390px and 1280px indicators, 1280px filters) with `status: pending`.

## How this folder gets committed

It is meant to sit in the repo at `migration/baseline/`, committed with the schema package in
one commit, so the freeze is tied to the commit it was read at (`legacy-manifest.json` →
`repo.commit`). It is data and documents only: no platform file is touched by it.
