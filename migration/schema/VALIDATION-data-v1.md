# validate.py against data-v1 — the run

Run 2026-12-25. `data-v1` was not changed: it is frozen, and the validator never
writes to the data it reads.

```
python3 schema/validate.py --root pkg/data-v1 --json validate-data-v1.json
python3 schema/validate.py --root /workspace/egx-screener-site --json validate-live.json
```

## Verdict

| target | layout | scope | errors | warnings | exit |
| --- | --- | --- | --- | --- | --- |
| `data-v1` | version | 266 names, 1,938 sessions, 400,009 bars, 5,279 off-market bars, 394,730 panel rows | **0** | 539 | 0 |
| the live store | live | 264 names, 1,938 sessions | **0** | 0 | 0 |

`data-v1` passes every ERROR-level check. The manifest's sha256 seals match on all
268 listed files, the archive and the panel agree with the manifest's counts, no
name is duplicated, no date runs past 2026-12-24, no price is negative, no `high`
sits below its `low`, and every one of the 394,730 panel rows is the archive's own
number or the one stated carry-forward.

The panel's fills, counted by the validator itself: **661 opens, 1 high, 1 low, 0
closes.** Every one of them equals exactly the documented fill, and no other panel
value differs from the archive by a single unit in the last decimal.

## The 539 warnings

All of one kind: a close outside its own `[low, high]` range.

| name | bars | main-market bars | close outside `[l, h]` | of those, close above `h` | worst gap |
| --- | --- | --- | --- | --- | --- |
| ACRO | 1,486 | 1,412 | 537 (38%) | 436 | 5.56 EGP (median 1.59) |
| ESRS | 1,685 | 1,507 | 2 (0.1%) | 1 | 0.15 EGP |

ACRO is the name added for survivorship straight from Mubasher, and Mubasher's
high/low for it are wrong on more than a third of its bars: on 2019-01-03 the bar
reads open 15.77, high 15.75, low 15.30, close 15.77 — the close is above the high
on the first session and keeps being so. ESRS is 2 bars on the sessions around its
delisting, which is a source glitch on a dying name and changes nothing.

The archive's ACRO **close and volume are sound** and are what survivorship work
needs; it is the high/low that cannot be trusted. Consequences, stated plainly:

- Any measure built on `high`/`low` (range, ATR, high/low patterns, the 52-week
  high/low) reads a wrong number for ACRO across 2019-2026.
- ACRO is `visible: false` and is used for historical measurement only, so nothing
  on the page shows it. But a measurement that pools names would carry its error.
- `data-v1` is frozen and is not repaired. The choice for `data-v2` is either to
  write `null` for ACRO's `h`/`l` where Mubasher's are impossible, so high/low
  measures skip the name instead of reading a bad number, or to keep them and state
  the exclusion in the manifest.

## Proof that the validator catches problems

Five deliberate faults were planted in a throwaway copy of `data-v1`; every one was
caught by the code meant to catch it, and the run exited 1.

| fault planted | code that fired | message |
| --- | --- | --- |
| an archive open set to `-5` | C.archive | `o is not positive: -5.0` (AALR bar 5) |
| a bar dated 2027-01-05 | C.archive | `date is after the manifest last_session 2026-12-24` |
| a panel close multiplied by 1.01 | H.fill | `panel c 129.027500 is not the archive c 127.750000` (COMI 2026-12-24) |
| `factor: -2` on the ODIN event | E.events | `factor is not positive: -2` |
| `tickers: 999`, `panel_rows` +7 | G.cross | three count mismatches, both directions |
| (any edited file) | B.manifest | size and sha256 no longer match the seal |

That is the whole point of the manifest's hashes: an edited version cannot pass,
even when the edit looks plausible.

## What this run produced in the schema

The 539 warnings are the reason schema v2 exists. From `data-v2` a bar whose close sits
outside its own range keeps no range: `h` and `l` become `null` and the bar carries
`hl_reliable: false`, and the manifest counts them in `hl_unreliable_bars` /
`hl_unreliable_names`. The archive builder no longer widens the range to contain the
close, which was a number nobody published. `data-v1` is not touched; the validator
judges each version by the schema number in its own manifest, so v1 keeps passing with
its warnings and a v2 version fails if it leaves an impossible range in place.

## What is still unchecked

The validator checks shape, arithmetic and internal consistency. It cannot check
whether a number is the *right* number: a source that publishes a wrong price, or a
name that is missing from a version entirely, passes every check here. Those are
the jobs of the survivorship audit and the corporate-action events file, and they
are stated in the manifest and in `README.md` rather than enforced by the validator.
