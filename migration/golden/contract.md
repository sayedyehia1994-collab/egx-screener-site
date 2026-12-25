# The golden contract

What a new engine must produce, and how it is judged. Written before any new engine exists,
because a test written after the code measures the code, not the platform.

The reference is `../baseline/legacy-results.json`: the old platform's own output on session
2026-12-24, frozen at commit `b404974`. The old code is the first thing tested against it, and
the only acceptable result there is **zero differences**. If the old code disagrees with the
frozen file, the harness is wrong.

## What an engine exports

A module with one function:

```js
exports.evaluate = function (repo) {
  return {
    home: { rows: [...], excluded_by_warnings: [...] },
    indicators_tab: { rows: [...], list: [...], cut, weights, total_weight, universe, skipped },
    exclusions: [...],
    dropped: [...],
  };
};
```

`repo` is the path to the site checkout. The engine reads whatever it needs from there.

### `home.rows[]` — the home screen, in the order it is shown

| field | type | meaning |
| --- | --- | --- |
| `ticker` | string | the name |
| `rank` | int | 1-based position on the screen |
| `section` | `"section1"` / `"section2"` | which block it appears in |
| `strong_combo` | bool | carries the strong-combination badge |
| `strength_level` | `"قوي"` / `"متوسط"` / `"ضعيف"` / null | the indicators' reading of the name |
| `why` | string[] | the filters that put it there, as the row shows them |
| `also` | string[] | the secondary filters it also passed |

`home.excluded_by_warnings[]` — `{ticker, why}` for the names the warnings removed.

### `indicators_tab.rows[]` — every name that was scored, in ranked order

| field | type | meaning |
| --- | --- | --- |
| `ticker` | string | the name |
| `rank` | int | 1-based position in the full table |
| `in_list` | bool | on the published list or not |
| `passed_count` | int | how many of the rules it passed |
| `score` | number | the weighted score, rounded to 2 decimals exactly as the old engine rounds it |
| `strength_level` | string / null | the indicators' reading |
| `conditions` | `{id, passed, weight}[]` | every rule, one entry each, in the engine's own order |

`indicators_tab.list` — the tickers on the published list, in order.
`indicators_tab.cut` — the threshold the list was cut at.
`indicators_tab.weights` — `{ruleId: weight}`, the weight each rule carried.
`indicators_tab.total_weight`, `.universe`, `.skipped` — the totals, for the guard checks.

### `exclusions[]` and `dropped[]`

`{ticker, reason}` for every name kept out of a screen, and every name that never reached
scoring. The `reason` string is compared as text: a different wording is a different reason.

## How it is judged

| check | kind | what it means |
| --- | --- | --- |
| `rule.<id>.membership` | membership | exactly the same names pass that rule |
| `rule.<id>.weight` | grade | the rule carries the same weight |
| `home.order`, `tab.order` | rank | the same names in the same positions |
| `home.section`, `home.strong_combo`, `home.excluded_by_warnings`, `tab.list` | membership | same names in the same bucket |
| `home.strength`, `tab.score_per_name`, `tab.cut`, `tab.total_weight` | grade | same reading, same score, same cut |
| `exclusions.reason_per_name`, `dropped.reason_per_name` | exclusion | same names out, each for the same stated reason |
| `totals.*` | guard | the counts agree — a guard against a silent collapse, never the acceptance test |

**Totals are not the test.** Two engines can put eleven names on the screen and share none of
them. The comparison is per rule and per name, so a list that is the right length and the wrong
names fails on `rule.<id>.membership` and on `tab.order` before any total is consulted.

**There is no tolerance.** Scores are compared exactly. The old engine rounds with
`Math.round(x*100)/100`; an engine that keeps more precision will differ in the last decimal and
must either round the same way or bring a recorded decision that says why the figure moves.

**Rounding is part of the contract, not a detail.** A new engine must produce the same two-decimal
rounding as the old one, on the same value, at the same point in the pipeline. The only way a score
is allowed to differ is a decision written in the CHANGELOG with its reason — a different rounding
that nobody wrote down is drift, and drift is what this harness exists to catch. If a change of
rounding is ever wanted, it is one line in the CHANGELOG and one line here, and the baseline gets a
new frozen version; it is never a quiet adjustment inside an engine.

## Running it

```
node run.js --engine legacy                     # the self-check, must be 0 failures
node run.js --engine ../engine/evaluate.js --out report.json --md report.md
```

`--baseline DIR` defaults to `../baseline`, `--repo DIR` to the checkout two levels up.
Exit `0` = every check passed, `1` = at least one failed, `2` = it could not run.

## The two runs that matter

| engine | result |
| --- | --- |
| `legacy` — the site's own `filter-picks.js` | **PASS**, 39/39, zero differences |
| `../engine/engine.js` — the new engine, rules read from `rules-registry.json` | **PASS**, 39/39, zero differences |
| a deliberately broken engine (negative control) | **FAIL**, 7 of 39, each naming the rule, the name and both values |

The first line proves the harness is right. The second proves the extraction is faithful: the new
engine holds no rule of its own, and it reproduces the old platform exactly. The third proves the
harness can still fail.

## What the checks caught in the negative control

A deliberately wrong engine (one name dropped from the home list, one rule flipped for one
name, one exclusion reason reworded) produced 7 failures out of 39 checks, each naming the
name and the value:

```
home.order            position 11: baseline ZMID, candidate null
home.section          ZMID: section2 -> null
rule.adx.membership   missing [SNFC]
tab.score_per_name    SNFC: 11.25/12 -> 10.5/11
exclusions.reason…    NBKE: "reported for repair: …" -> "something else"
```

That is the shape of a useful failure: it says which rule, which name, and both values.
