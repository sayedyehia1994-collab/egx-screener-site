# Changelog: the data schema

How the schema changes, what counts as a breaking change, and every change made so
far. The field-by-field description lives in `schema/data-v1.md`; this file is the
history and the procedure.

Document version: 1 (2026-12-25), including the v2 rules agreed the same day.
Covers: `egx-data-snapshot-v1`, `egx-data-snapshot-v2`, `egx-corporate-events-v1`, `egx-chart-store-v1`.

---

## 1. What the version numbers mean

Three schema ids, each with a major number at the end:

| id | where it is written | covers |
| --- | --- | --- |
| `egx-data-snapshot-v1` | `MANIFEST.json` → `schema` | a frozen data version: `archive/`, `panel.csv.gz`, `corporate-events.json`, `MANIFEST.json` |
| `egx-data-snapshot-v2` | `MANIFEST.json` → `schema` | the same, plus the high/low reliability rule and its two manifest counters |
| `egx-corporate-events-v1` | `corporate-events.json` → `schema` | the corporate-actions file, which also travels inside a data version |
| `egx-chart-store-v1` | `chart-data-index.json` (implicit, by shape) | the live store the site reads |

A **data version** (`data-v1`, `data-v2`, ...) is a snapshot. A **schema version**
is the shape of the snapshot. They move independently: `data-v2` can be cut with no
schema change at all, and that is the normal case. When the shape changes, the
schema number moves, and a version cut under the new shape says so in its manifest.

The major number changes only on a breaking change. There is no minor number: a
change either keeps every existing reader working or it does not, and the answer is
binary, so one number is enough.

---

## 2. What counts as a breaking change

A change is breaking when a program that read the previous version correctly would
now be wrong, silently or loudly.

| change | breaking? | why |
| --- | --- | --- |
| a field is renamed | **yes** | every reader of the old name gets nothing |
| a field is removed | **yes** | same |
| a field's meaning changes without a rename (`volume` in shares becomes thousands) | **yes** | the reader cannot tell |
| a field's unit or sign changes (EGP becomes piastres, a return becomes a percentage) | **yes** | numbers stay numbers, answers turn wrong |
| a bar's `high`/`low` stops being the source's number and becomes `null` where the range was impossible | **yes**, and it is why v1 became v2 | every range measure changes its sample, and a reader that filled the gap would be inventing values again |
| a new required field appears | **yes** | an existing version cannot supply it |
| a value that was a number becomes `null`, or the reverse, without a stated rule | **yes** | arithmetic breaks or, worse, silently skips |
| a file is renamed or moves | **yes** | the manifest path is the contract |
| the date format changes (`yyyy-mm-dd` to anything else) | **yes** | sorting and comparison break |
| the meaning of `src: off_market` changes (it starts being included in the panel) | **yes** | every measurement changes without any number moving |
| a new optional field appears, documented in `data-v1.md` | no | old readers ignore it |
| a new value is added to an existing vocabulary (`src`, `status`, `kind`) | no, if `validate.py` accepts it in the same change | old readers must tolerate it, so the vocabulary is validated, not assumed |
| a new file is added and listed in the manifest | no | unlisted files are not part of the contract |
| counts change (`tickers`, `sessions`, `panel_rows`) because a new version holds more history | no | the manifest carries the numbers; a reader that hardcodes them is the bug |
| a warning becomes an error in `validate.py` | no, unless a published version fails it | it tightens the check, not the data |

The test is not "did a field change" but "can a reader that worked yesterday still
tell what it is holding". If it cannot, the schema number moves.

---

## 3. How a change is made

1. **Write the rule first.** A change to the shape or the rules is written into
   `schema/data-v1.md` (or the new document) before any data is cut, so the
   validator and the document never disagree.
2. **Make `validate.py` agree.** A new rule is a new check, or a new value in a
   vocabulary. A rule that cannot be checked is written down as prose and named as
   unchecked in this file.
3. **Validate both layouts.** The live store and a version must both pass, or the
   reason they cannot is written in the entry.
4. **Cut a new version.** Never edit a published one. `data-vN+1` gets its own
   manifest, its own sha256 seals, and its own line in `VERSIONS.md`.
5. **Publish the release asset** (`egx-data-validity-package.tar.gz`, tag `data-vN`)
   and keep the tree copy. Both, not either.
6. **Write the entry below**, newest first: date, what changed, which schema number
   it produced, what a reader must do, and the validator's verdict on the version
   that carries it.
7. **Update `data-v1.md`** so the document describes the current shape.

A breaking change also names the last version under the old shape, so a reader can
pick which one to read.

### Deprecation

A field can be deprecated in one schema version and removed in the next. The
deprecating entry says which field, what replaces it, and from which version the
reader can stop reading it. Removal is a breaking change and moves the number.
Nothing is removed silently, and nothing is removed in the same version it is
deprecated in.

### Never

- Never edit a published version, its manifest or its hashes.
- Never reuse a version number, even for a version that was never released.
- Never loosen a check to make a version pass. A version that fails is reported as
  failing; the next version is the fix.
- Never let the document and the validator drift apart: if they disagree, the
  validator is wrong until the document is amended in the same change.

---

## 4. Entries

### 2026-12-25 - schema v2: a range that cannot hold its own close is dropped

**Schema:** `egx-data-snapshot-v2` (rule agreed and written down; no version declares
it yet - `data-v1` stays on v1 and stays frozen).

- A bar whose close sits outside its own `[low, high]` no longer keeps a range. `h`
  and `l` become `null` and the bar carries `hl_reliable: false`. `null` is the
  honest record: the source gave no usable range. Nothing fills it.
- `MANIFEST.json` gains `hl_unreliable_bars` and `hl_unreliable_names`, both required
  from v2 and both cross-checked against the archive.
- `scripts/build-archive.py` stops widening. It used to stretch the range to contain
  the close and set `range_repaired: true` - a number the source never published,
  which is the one thing the data layer may not do. It now drops the range, flags the
  bar, and prints how many bars and names it touched on every build.
- `validate.py` judges a version by the schema number in its own manifest: under v1 an
  out-of-range close is a warning (so a frozen version keeps passing), under v2 it is
  an error with the fix named in the message.
- New `schema/cut-version.py`: seals a built archive into `data-vN`, writes every
  count, the delisted list and the sha256 of every file, and refuses to write over an
  existing version.

**Why, with the measurement:** on `data-v1`, 2 of 266 names carry a close outside
their range - ACRO 537 of its 1,412 main-market bars (436 of them close above the
high, median gap 1.59 EGP, worst 5.56) and ESRS 2 of 1,507. The other 262 names have
zero. So this is one bad source series, not a pattern to expect everywhere, and the
rule catches it without a name list.

**A reader must:** from v2, treat `hl_reliable: false` as "this bar has no range" and
skip it in every measure that needs `high` or `low`. Anyone still reading
`range_repaired` will find it gone; the flag replaces it.

**`data-v1` is unaffected:** still 0 errors and the same 539 warnings, which now read
as the known defect the v2 rule exists to remove.

### 2026-12-25 - schema v1 written down, `data-v1` validated

**Schema:** `egx-data-snapshot-v1`, `egx-corporate-events-v1`, `egx-chart-store-v1`.
First written description; no shape change, so no number moved.

- `schema/data-v1.md`: every field of the manifest, the archive, the panel, the
  corporate-events file and the live chart store; the empty-value rule (`null` is
  "the source published nothing", never `0` and never a guess); the eight things
  forbidden in the data layer.
- `schema/validate.py`: one validator for any version, not only `data-v1`. Codes
  A layout, B manifest, C archive, D panel, E events, F chart store, G cross-counts,
  H fill. Exit 1 on any ERROR, exit 2 on an unrecognised layout. It never writes to
  the data: a frozen version is corrected by publishing the next version.
- The H check is the one that matters most: every panel value must be the archive's
  own number, or the single stated carry-forward (`open` from the previous close,
  `high`/`low` from the close, `close` from the previous close). A number that was
  computed rather than read fails the version.
- `panel.csv.gz` may now carry an optional trailing `src` column, because
  `append_session.py` writes one once any row has a source. The validator accepts
  both shapes.

**Verdict on `data-v1`** (266 names, 1,938 sessions, 400,009 bars, 5,279 off-market
bars, 394,730 panel rows):

- 0 errors.
- 539 warnings, all of one kind: a close outside its own `[low, high]` range.
  537 of them are ACRO, 2 are ESRS. ACRO is the name added for survivorship from
  Mubasher, and Mubasher's high/low for it are wrong on 537 of its 1,412
  main-market bars (436 of those have the close above the high, median gap 1.59
  EGP, worst 5.56). ESRS is 2 bars of 1,507 on the days around its delisting.
- The panel's fills are exactly as documented: 661 opens, 1 high, 1 low, no closes.
- The live store (264 names) passes with 0 errors and 0 warnings.

ACRO's high/low are not repaired in `data-v1`, which is frozen. What to do with
them belongs to `data-v2`: either mark ACRO's `h`/`l` as `null` where Mubasher's
are wrong, so high/low measures skip the name instead of reading a bad number, or
keep them and state the exclusion in the manifest. The archive's close and volume
for ACRO are sound and are what survivorship work needs.

### 2026-12-25 - `data-v1` published

**Schema:** `egx-data-snapshot-v1` (first version under it).

- 266 names, 2019-01-02 to 2026-12-24, 1,938 sessions.
- 15 delisted names carried for the whole period they traded; ESRS and ACRO added
  from Mubasher for historical measurement only (`visible: false`).
- 5,279 bars flagged `src: off_market` and excluded from the panel.
- Three confirmed corporate actions applied (ODIN, IEEC, ENGC); AMES 2022-01-17
  stays `unexplained` and is reported on every run.
- MISR carried as `delisting_pending`.
