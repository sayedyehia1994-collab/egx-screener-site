# Saved chart bars

Every timeframe the chart draws is a file here. The chart reads our own file instead of asking
TradingView on every open.

## What is here

| timeframe | symbols | bars | plain size |
|---|---|---|---|
| M (monthly) | 299 | 53,289 | 3.6 MB |
| W (weekly) | 299 | 223,899 | 14.9 MB |
| D (daily) | 299 | 987,462 | 64.8 MB |
| 240 (4h) | 263 | 29,230 | 2.0 MB |
| 60 (1h) | 263 | 70,530 | 4.8 MB |
| 10 (10m) | 265 | 334,032 | 22.3 MB |
| 5 (5m) | 265 | 612,709 | 40.6 MB |

Daily, weekly and monthly keep the full history. The intraday frames keep the last 60 sessions
(`--sessions 60`), which is what makes the daily growth small.

## File format

`data/bars/<TF>/<SYMBOL>.json`, plain JSON, one bar per line:

```json
{"s":"EGX_COMI","tf":"D",
"bars":[
{"t":989996400,"o":36.00,"h":36.00,"l":36.00,"c":36.00,"v":1440},
{"t":990082800,"o":37.50,"h":37.50,"l":37.50,"c":37.50,"v":720}
]}
```

`t` is the bar's opening time in Unix seconds UTC, strictly increasing, no duplicates. Prices are
two decimals, volume an integer. Daily bars open at 08:00 UTC, the 10:00 Cairo session open.

Text rather than gzip is deliberate: git stores a whole new copy of a compressed file every time
it changes, but it stores a delta of a text file that only gained a line. Measured, one session
of refresh costs about 3.2 MB of repository growth this way, against roughly 50 MB with gzip.

## The live candle

A bar is keyed by its opening timestamp. A refresh rewrites the last bar in place with the same
timestamp; it never appends a second copy. `upsert_bar()` in the build script is that rule, and
`mergeLastBar()` in barstore.js does the same on the chart side.

## Refresh

`.github/workflows/build-bars.yml` runs Sunday to Thursday at 13:00 UTC (15:00 Cairo, after the
14:30 close). It pulls the bars anonymously, rebuilds every timeframe, and commits the result.

`scripts/build-bars.py` does the work and can be run by hand:
`python scripts/build-bars.py --sessions 60`. Add `--full-intraday` to keep all intraday history.

## Missing data

Recorded in `manifest.json` under `missing`, as "no data returned by the source - nothing
invented here". Currently no symbol lacks daily data; 34 lack intraday bars.
