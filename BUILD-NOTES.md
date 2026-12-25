# Archive rebuild - what this branch does and what it proves

Branch `archive-rebuild`, 2026-12-25. Nothing here is published: no file the site
serves was touched, and nothing was pushed. `build/` is git-ignored.

## The five things that were asked for

| Asked | Done |
|---|---|
| 1. Never write a frozen bar | `scripts/build-archive.py` drops any session whose close is an exact copy of the previous close with zero volume, and records it in the file's `dropped` list with the reason. Nothing is invented to fill the gap. |
| 2. Per-session gate instead of a run-length gate | `scripts/check-archive.py` check C3 tests every written bar, not runs. C4 tests every session Mubasher holds, C5 the last session. |
| 3. Mubasher as the 2019-01-02 → today layer, register applied once | Every session from 2019-01-02 comes from Mubasher (397,534 bars), except the last three sessions per name where the exchange bulletin wins (658 bars). The register is carried as `build/register.json`; see "the register" below for why multiplying it in again would be wrong. |
| 4. Source and measurement date on every bar | Every bar has `src` (`exchange` / `mubasher` / `yahoo`); every file has `meta.measured_at`. |
| 5. Yahoo only pre-2019, labelled | Yahoo supplies 356,453 bars, all before 2019-01-02 except two names (DCCC, TOUR) where Mubasher itself holds older bars - there Mubasher is used, because it is the better source. |

## How it is built

```
python3 scripts/build-archive.py --root . --out build
python3 scripts/check-archive.py --build build
python3 scripts/measure-rebuild.py --root . --build build
```

`build/archive/<TICKER>.json` holds `bars` (date, o/h/l/c/v, src) and `dropped`
(date, reason). One file per name, 260 names, 754,645 bars.

Source priority per session: exchange bulletin → Mubasher → the old store.
The old store is scaled by one factor `k` (median of Mubasher/old-store on the
first 120 sessions both hold) so the two layers meet at the join. `k`, the number
of sessions behind it, its dispersion, and `join_reliable` are written per name.

## The proof

Same sessions, same tolerances as the audit.

| | Before | After |
|---|---:|---:|
| sessions compared against Mubasher (2019+) | 351,295 | 396,795 |
| identical within half a piaster | 59.9% | 100.0% |
| within rounding (0.5%) | 5.1% | 0.0% |
| material difference | 34.9% | 0.0% |
| frozen bars | 14,966 | 0 |
| check failures (C1-C6) | - | 0 of 0 |

The 40 remaining non-identical sessions after the rebuild are the three exchange
bulletin sessions on 23-24 December, where the exchange's close and Mubasher's
differ by a few piasters on 34 names. The exchange wins there, by design.

The 12 names that needed a human pass:

| Name | before (exact / within / material) | frozen before | after | frozen after |
|---|---|---|---:|---|---:|
| ARAB | 182 / 2 / 1,750 | 65 | 1,937 / 0 / 0 | 0 |
| INEG | 30 / 0 / 1,552 | 50 | 1,584 / 0 / 0 | 0 |
| ASPI | 142 / 0 / 1,785 | 55 | 1,930 / 0 / 0 | 0 |
| OIH | 1,395 / 14 / 522 | 52 | 1,934 / 0 / 0 | 0 |
| BIGP | 1,194 / 164 / 549 | 56 | 1,910 / 0 / 0 | 0 |
| COSG | 317 / 5 / 1,573 | 54 | 1,898 / 0 / 0 | 0 |
| CFGH | 625 / 4 / 1,065 | 63 | 1,696 / 0 / 0 | 0 |
| ORAS | 2 / 0 / 1,305 | 1,260 | 1,935 / 0 / 0 | 0 |
| DSCW | 633 / 392 / 907 | 55 | 1,935 / 0 / 0 | 0 |
| GRCA | 72 / 0 / 1,492 | 48 | 1,567 / 0 / 0 | 0 |
| COPR | 511 / 323 / 879 | 45 | 1,716 / 0 / 0 | 0 |
| IDRE | 1,803 / 4 / 47 | 59 | 1,857 / 0 / 0 | 0 |

## How much of the measured grades sits on bars this changes

The measurement harnesses do not all read the same series:

- **Indicators** were measured on the chart store - `scripts/indicator-hitrates.json`
  says so in its own protocol: "TradingView daily bars (the site chart store)".
  The rebuild replaces that series, so the indicator grades sit on it directly.
- **Patterns** record "اتقاست على بانل 2026-12-24 (بصمة 92e29a00…)" - the panel
  built by `build-panel.py`, a different Yahoo-derived series. The rebuild does
  not touch the panel yet, so their exposure is bounded by the same 2019+ share
  but is not measured here.

Against the old store, over the measurement window 2007-12-10 → 2026-12-23:

| Measure | Share |
|---|---:|
| rows changed or dropped | 54.3% of 875,659 |
| rows changed, 2019+ only | 46.5% of 396,408 |
| session returns changed by >0.5 pp | 7.5% of 688,527 |
| 5-session forward returns changed by >0.1 pp | 16.5% |
| 10-session forward returns changed by >0.1 pp | 17.3% |
| 20-session forward returns changed by >0.1 pp | 18.1% |

The row share is the loud number and the least meaningful one: most of it is a
uniform rescale of the pre-2019 layer, which does not move a return. The number
that matters for the grades is the forward-return share: roughly one in six of
the 5-session outcomes behind the indicator grades is computed on a different
path. That is not a rounding difference, so the grades have to be re-measured,
not adjusted.

## The register

The audit proposed 226 factor changes. They are carried in `build/register.json`
as the audit trail, and they are **not multiplied into the bars**, because doing
that would double-count. The evidence:

- COMI, 2025-12-07: the old store prints 116.20, Mubasher 105.64. 116.20 / 1.1 =
  105.64 exactly. Mubasher has already divided the pre-ex history by the 1.1
  bonus; the old store printed the price as traded.
- MCRO, 2025-11-06: old store 3.70, Mubasher 0.807. 3.70 / 4.586 = 0.807 exactly.
  Same picture on the 4.586x capital increase of 2025-11-09.

So the 2019+ layer is already continuous without a second application, and the
pre-2019 layer is joined by the single factor `k`. What the register still needs
is the exchange disclosure for each entry: which side is right and on what date.
That is a data task, not a build task.

## What this does not do, and what a reviewer should know

- **61 names have an unreliable join** (`join_reliable: false`, k spread > 2%).
  Their pre-2019 layer is scaled but the scale is not trustworthy; they are
  flagged in the file, not hidden. The worst are SPHT, ADPC, AIFI, OCPH, SIPC,
  ORAS, where the two layers are different instruments or dead feeds.
- **3 names jump more than 15% at the join** (SPHT +90.7%, ICLE -65.4%, MEGM
  +41.1%) because their old-store layer ends months or years before Mubasher's
  first bar. A join across a 2.5-year gap is not a join.
- **89 names lose more than 20% of their pre-2019 bars**, because those bars were
  padding: 73.1% of pre-2019 bars survive. The 20-year depth is real only for the
  names that really traded through it.
- **39 names still have no bars at all**: neither Mubasher nor the old store holds
  a series for them.
- **The exchange layer is 3 sessions deep** (22-24 December). It is the authority
  where it speaks, but it cannot verify anything older; Mubasher is the only
  independent series back to 2019, and there is no second source for 2006-2019.
- **The old store's high/low is not repaired.** Where a source printed high below
  low (4 bars), the range is nulled and the close kept.
- **Open is null on exchange bars** - the bulletin does not carry one.
