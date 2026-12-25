# Schema: egx-data-snapshot-v1

Field by field, what a data version is made of, what counts as an empty value, and
what may never appear in one. Written 2026-12-25 against `data-v1`.
`schema/validate.py` enforces every rule marked **check** below.

A rule that only applies from schema v2 is marked **(v2)**. A version is judged by the
rules of the schema number its own manifest declares, so `data-v1` keeps passing
while a version that declares `egx-data-snapshot-v2` must meet the v2 rules.

Two layouts exist, and they carry the same facts:

| layout | where | read by |
| --- | --- | --- |
| version | `<version>/archive/*.json.gz`, `panel.csv.gz`, `corporate-events.json`, `MANIFEST.json` | the measurement harness, `apply-corporate-actions.py` |
| live | `<repo>/chart-data/*.json`, `chart-data-index.json` | the site's charts and pages |

A version is frozen once published. Corrections are a new version, never an edit.
`VERSIONS.md` owns the version list and the freeze rule.

---

## 1. Version layout

### 1.1 `MANIFEST.json`

Identity and integrity of one version. Everything a consumer needs to know what it
is holding without opening a single data file.

| field | type | meaning | rule |
| --- | --- | --- | --- |
| `schema` | string | `egx-data-snapshot-v1` | **check** must start with `egx-data-snapshot-` |
| `name` | string | `data-v1`, `data-v2`, ... | **check** required |
| `created_at` | `yyyy-mm-dd` | the day the version was cut | **check** date shape |
| `asof` | `yyyy-mm-dd` | last session the version is complete for | **check** date shape |
| `first_session` | `yyyy-mm-dd` | first session in the archive | **check** date shape |
| `last_session` | `yyyy-mm-dd` | last session any bar carries | **check** date shape; no bar may be dated after it |
| `sessions` | int | distinct sessions across the archive | **check** must equal the count in the archive |
| `tickers` | int | names in the archive | **check** must equal the count in the archive |
| `ticker_list` | string[] | the names, sorted | **check** must match the archive exactly, both directions |
| `delisted_names` | int | how many of them are delisted | excludes a name whose delisting is still `pending`; that name is in `delisting_pending` |
| `delisted` | object[] | `{ticker, date, name, confidence}` | `confidence` in `confirmed` / `estimated` / `pending` |
| `off_market_bars` | int | bars flagged `src: off_market` | **check** must equal the count in the archive |
| `hl_unreliable_bars` | int | bars carrying `hl_reliable: false` **(v2)** | **check** required from v2, must equal the count in the archive |
| `hl_unreliable_names` | int | how many names those bars belong to **(v2)** | **check** required from v2 |
| `panel_rows` | int | rows in `panel.csv.gz` | **check** must equal the row count |
| `source` | object | plain-language provenance: price series, exchange source, corrections | informational, never empty |
| `files` | object | `{relative path: {sha256, bytes, ticker?}}` | **check** every listed file exists, matches its size and its sha256 |
| `delisting_pending` | object[] | `{ticker, date, name, confidence}` for a name whose delisting is not settled | optional |

`files` covers `archive/*.json.gz`, `panel.csv.gz` and `corporate-events.json`. A
file that is not listed is not part of the version; a listed file that is missing,
or whose bytes changed, fails the version.

### 1.2 `archive/<TICKER>.json.gz`

One file per name, the whole history the source gave for it, delisted names
included. This is the raw record: nothing here is adjusted, filled or smoothed.

| field | type | meaning |
| --- | --- | --- |
| `ticker` | string | the name; must equal the file name without `.json.gz` |
| `delisted` | bool | the name no longer trades on the main market |
| `delisting` | object | `{ticker, date, name, status, source, url}`; `status` in `confirmed` / `estimated` / `pending` |
| `meta` | object | `{source, added, visible}`; `added` says why a name entered a version after the fact, `visible: false` keeps a delisted or measurement-only name off the screen |
| `bars` | object[] | the sessions, oldest first, strictly increasing dates |

One bar:

| key | type | meaning | rule |
| --- | --- | --- | --- |
| `d` | `yyyy-mm-dd` | session | **check** date shape, strictly after the previous bar, never after `last_session` |
| `o` | number or null | open | **check** positive when present |
| `h` | number or null | high | **check** positive, never below `l` |
| `l` | number or null | low | **check** positive, never above `h` |
| `c` | number or null | close | **check** positive; warn when it falls outside `[l, h]` |
| `v` | number or null | volume in shares | **check** not negative; `0` is a real value |
| `src` | string | where the bar came from | **check** one of `mubasher`, `exchange`, `session`, `scan`, `off_market`, `yahoo` |
| `hl_reliable` | bool | the range is usable **(v2)**; `false` means the source's high/low could not be true and were dropped to `null` | **check** `false` requires `h` and `l` to be `null`; `true` requires both present |

#### High/low reliability **(v2)**

A bar whose close sits outside its own `[low, high]` is telling you the source's range
is wrong: the close is the field the exchange corroborates, and the range is the field
that drifts on illiquid names. Schema v1 kept such a range, and the archive builder of
the time widened it to contain the close, which is a number the source never published.

From v2 the rule is: **drop the range, keep the close.** `h` and `l` become `null` and
the bar carries `hl_reliable: false`. `null` says exactly what happened - the source
gave nothing usable - and every measure that needs a range skips the bar instead of
reading a number we made up. Nothing fills it: not the close, not the previous close,
not a neighbour's range.

Consequence for the measurement layer, stated as a rule: **any measure that needs
`high` or `low` must skip a bar with `hl_reliable: false`, not fill it.** A name with
unreliable ranges contributes nothing to a range measure on those sessions; that is
the honest reading, and the manifest's `hl_unreliable_bars` / `hl_unreliable_names`
say how much of the version is affected.

In `data-v1` this case is real and documented rather than enforced: ACRO has 537 bars
and ESRS 2 bars whose close falls outside the range the source gave. They are the
reason `data-v1` reports 539 warnings, and the reason the rule was written into v2.

`src` meanings:

- `mubasher` - Mubasher `companyPrices/chartData`, as served.
- `exchange` - the EGX daily bulletin, used where Mubasher has no bar.
- `session` - written by the daily session archive step.
- `scan` - the same-run scanner fallback in `append_session.py`; the bar is the
  scanner's high/low/close/volume, and its `open` is the previous close.
- `off_market` - an OTC print after a delisting. It is kept as a record and is
  **never** read as a main-market price: the panel, the charts and the filters all
  skip it.
- `yahoo` - the retired source. No new bar may carry it; existing bars keep their
  label so the history stays traceable.

### 1.3 `panel.csv.gz`

The measurement panel: one row per name per session, gzipped CSV, oldest first
within a name.

```
ticker,date,open,high,low,close,volume
```

| column | type | rule |
| --- | --- | --- |
| `ticker` | string | **check** must exist in the archive |
| `date` | `yyyy-mm-dd` | **check** shape, never after `last_session` |
| `open`,`high`,`low`,`close` | float | **check** positive; `high >= low` |
| `volume` | int | **check** not negative |
| `src` | string | optional trailing column, written by `append_session.py` once any row carries one; **check** a known `src` when present |

**check** no `(ticker, date)` appears twice, no row is built from an `off_market`
bar, and every value is the archive's own number or the one stated fill in
section 3.

### 1.4 `corporate-events.json`

Corporate actions and delistings, each with the source it was confirmed from. This
is the only place a price adjustment is recorded.

| field | type | meaning |
| --- | --- | --- |
| `schema` | string | `egx-corporate-events-v1` |
| `note` | string | how the apply script behaves, in plain words |
| `events` | object[] | the corporate actions |
| `delistings` | object[] | the delistings with their evidence |

One event:

| field | type | rule |
| --- | --- | --- |
| `ticker` | string | **check** must exist in the archive |
| `date` | `yyyy-mm-dd` | **check** date shape; the first session of the post-split series |
| `factor` | number | **check** positive; the divisor applied to every bar before `date` |
| `kind` | string | `par_value_split`, `par_value_split_relisting`, `horizontal_split`, `unexplained_gap`, ... |
| `status` | string | **check** one of `confirmed`, `needs_confirmation`, `unexplained`, `pending`, `estimated`, `medium`, `off_market` |
| `source` | string | the evidence, in words | **check** present |
| `source_url` | string | the page it was read from |

Only `status: confirmed` is ever applied, and only when the gap is still in the
data, so a second run cannot apply a factor twice. `unexplained` and
`needs_confirmation` are reported on every run and never applied.

One delisting: `{ticker, date, name, status, source, url}`. **check** the ticker
exists in the archive and the date is not after `last_session`.

### 1.5 `README.md`

How to read the folder: what the version is, how many names and sessions, which
names are delisted, what is pending. No facts that the manifest does not carry.

---

## 2. Live layout

### 2.1 `chart-data-index.json`

| field | type | meaning | rule |
| --- | --- | --- | --- |
| `asof` | `yyyy-mm-dd` | the last session the store is complete for | **check** not after the last date in `dates` |
| `dates` | `yyyy-mm-dd[]` | the shared session axis, sorted | **check** sorted, no duplicates, date shape |
| `tickers` | string[] | the names the store carries | **check** every one has a file |

### 2.2 `chart-data/<TICKER>.json`

Parallel arrays, one entry per bar. No dates are repeated inside the file: a bar's
date is `dates[i[k]]` from the index.

| key | type | meaning | rule |
| --- | --- | --- | --- |
| `i` | int[] | position in `dates[]` | **check** strictly increasing, inside `0..len(dates)-1` |
| `o` | (number or null)[] | open | `null` where the source gave no open |
| `h` | (number or null)[] | high | |
| `l` | (number or null)[] | low | |
| `c` | number[] | close | **check** positive |
| `v` | number[] | volume | **check** not negative |

**check** all six arrays have the same length. A name that listed late has fewer
bars than `dates` has sessions; `i` says which sessions it covers.

---

## 3. Empty values

One rule, everywhere: **a number means the source published that number; `null`
means the source published nothing.**

- `null` is never `0`, never `""`, never the previous value, never an estimate.
- `0` volume is a real session with no trades. It is not empty.
- A price of `0` or below is never valid: it is an error, not an empty value.
- The archive and the chart store keep the source's `null` exactly as served.

The panel is the single place where an empty value is filled, and only by the
carry-forward rule that `build-panel-from-archive.py` states in its own header:

| column | when the archive is null | filled with |
| --- | --- | --- |
| `open` | the source gave no open | the previous session's close |
| `high` | the source gave no high | that session's close |
| `low` | the source gave no low | that session's close |
| `close` | the source gave no close | the previous session's close; the builder counts and prints how many times this happened |

In `data-v1` this filled 661 opens, 1 high and 1 low, out of 394,730 panel rows,
and the validator confirms every one of them is exactly the stated fill and that
every other value is the archive's own number.

Nothing else is filled. A gap in the middle of a name's history stays a gap: the
series simply has no bar for that session, and the harness reads it as missing,
not as a flat day.

---

## 4. Forbidden in the data layer

These are errors even when the numbers look right:

1. **Computing a value the source did not publish.** No interpolation, no
   averaging across neighbours, no smoothing, no forward fill beyond the stated
   open rule, no "reasonable" number typed in by hand.
2. **Widening a range to contain the close.** A high or low that the source did not
   publish is still a computed value, even when it makes the bar look consistent. The
   bar is flagged `hl_reliable: false` instead **(v2)**.
3. **Adjusting a price inside the bars.** A split, bonus issue or par-value change
   is an entry in `corporate-events.json` with a factor and a source, applied by
   `apply-corporate-actions.py`. The archive holds the price as traded.
4. **Derived series.** Returns, moving averages, ATR, indicators, scores, grades
   and ranks belong to the measurement layer. A data version carries prices and
   volume, nothing derived from them.
5. **Deleting an inconvenient bar.** A bar that looks wrong is labelled, not
   removed: `off_market` for an OTC print, or left in place with the finding
   reported. History is not edited to look tidy.
6. **Dropping a name because it delisted.** Delisted names stay in the archive for
   the whole period they traded. Removing them is what makes a screen look better
   than it was; it is the one change that silently invalidates every measurement.
7. **Reading an OTC print as a main-market price.** After a delisting the shares
   trade off-market at prices that are not the exchange's. Such bars carry
   `src: off_market` and are excluded from the panel, the charts and the filters.
8. **A date outside the trading calendar**, a future date, or a bar after
   `last_session`.
9. **A silent gap.** If a version cannot cover a session for a name, that is
   stated in the manifest and in `README.md`, not left for the reader to discover.

---

## 5. The validator

```
python3 schema/validate.py --root /path/to/data-v1            # a frozen version
python3 schema/validate.py --root /path/to/egx-screener-site  # the live store
python3 schema/validate.py --root ... --json report.json
```

Exit `0` = every ERROR-level check passed (warnings may remain).
Exit `1` = at least one ERROR. Exit `2` = the layout was not recognised.

It works on any version, not only `data-v1`: it reads the version it is pointed at,
takes the schema number from its manifest, and applies that number's rules.

A version is sealed by `schema/cut-version.py`, which writes the archive, the panel,
the events file and the manifest with every count and hash in it. It refuses to write
into a directory that already holds a version.

| code | what it checks |
| --- | --- |
| A layout | the files the layout promises are present; otherwise exit 2 |
| B manifest | required fields, date shapes, and the size and sha256 of every listed file |
| C archive | keys, bar types, positive prices, `high >= low`, volume, dates strictly increasing, `src` vocabulary, `hl_reliable` consistent with the range it describes |
| D panel | columns, types, duplicates, positive prices, `high >= low`, `src` column when present |
| E events | `corporate-events.json` shape, status vocabulary, factor, dates, tickers that exist |
| F chart | array lengths, `i[]` sorted and inside `dates[]`, positive closes, `asof` inside the axis |
| G cross | manifest counts against the archive and the panel, in both directions, including the `hl_unreliable_*` counters from v2 |
| H fill | every panel value is the archive's own number or the stated carry-forward; no panel row from an off-market bar; no panel row without an archive bar |

`--max-per-check` (default 25) limits how many findings of one code are printed;
the JSON report always holds all of them.

A warning is a finding that does not invalidate the version: a close outside its
own `[low, high]` range is the main one, and it is a data-quality signal about the
source, not a schema breach.

---

## 6. Freezing and change

- A published version never changes. `MANIFEST.json` names it, the sha256 of every
  file seals it, and a reader who checks the hashes knows what they have.
- A correction is the next version: `data-v2`, its own manifest, its own release
  asset, its own line in `VERSIONS.md`. The old version stays readable forever.
- A change to this document that a reader must act on is a schema change and
  follows `CHANGELOG.md`.
