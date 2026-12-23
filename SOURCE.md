# Where hlc_sessions.json comes from

`hlc_sessions.json` is the exchange's closed-session bar for every listed stock, and it is the
input the whole chain depends on: the panel appends this session's bar from it, and everything
below that (signals, levels, charts, probability, mcdx) is computed from the panel. If this file
is missing a session, nothing downstream can reach that session.

It used to be uploaded by hand. It is now produced by `scripts/build-bulletin.py`.

## The source chain

| field | source | why |
| --- | --- | --- |
| close | the exchange's own market table, `beta.egx.com.eg/ar/market` ("متابعة السوق") | the exchange is the authority for the close |
| volume | the same table, cross-checked against the tape per name | exact in the tape, display-rounded on the exchange |
| high, low | the scanner tape (`scripts/fetch_scan.py`, TradingView's Egypt screener) | the exchange's table does not carry them |
| turnover | not carried for sessions built this way | the exchange column is display-rounded ("2.2 مليون"), and there is no exact figure to record |
| open | never stored or drawn | the exchange's open is a carry-forward of the prior close |

The exchange's market page is fetched by a browser: its data API answers 404 to a plain HTTP
client, and the page is not server-rendered. The table is therefore captured to JSON
(`exchange-table-<session>.json`) and `build-bulletin.py` does the rest deterministically.

## The gate: per-name agreement

A name enters the session only when all of these hold:

1. it is a stock (Reuters codes carrying `_r1`, `_r2` are rights, and are excluded),
2. the tape's close equals the exchange's close within half a piaster (0.0051),
3. the exchange's close sits inside the tape's own high and low,
4. the tape's volume sits inside the rounding of the exchange's displayed volume for that name,
5. the tape reports volume above zero.

Names that fail are dropped and recorded with their reason, and they are absent from the
session. Absence is honest; a wrong close is not.

The session is refused entirely when fewer than 50 names match, or fewer than 90% of the
exchange's stock rows match. A rate below that is a signal that one of the two ends changed,
not a quiet day.

## 2026-12-23, the first session built this way

- exchange rows 226: 222 stocks and 4 rights excluded (CCAP_r2, DEIN_r1, GTWL_r1, RUBX_r2)
- 217 of 222 stocks matched (97.7%), none dropped on close, volume or range
- 5 stocks are not on the tape at all and are absent: AIHC, EGBKRSK01CV, EGX30ETF, FCMD, KASABF
- volume over the matched names: tape 2,159,614,984 against the exchange's own column
  2,159,591,938, a difference of 23,046 shares on 2.16 billion (0.001%)

## The summary page, recorded but not used as a gate

The exchange also publishes a session summary (`egx.com.eg/ar/MarketSummry.aspx`). For
2026-12-23 it said 221 listed stocks, 2,120,925,146 shares, EGP 8,208,204,809 and 197,687
trades.

Its own per-stock table sums to 2,159,591,938 shares and 125,289 trades for the same session.
The two pages of the same site therefore disagree: 1.8% of volume and 37% of trades. We carry
the per-name column, and the per-name agreement with the tape is the gate. The summary figures
are recorded in the file's `source_chain` metadata for reference only.

This is deliberate and stated rather than quietly resolved: a summary gate that refuses a
session whose every name agrees to the piaster is a broken gate. If either number moves in a way
that changes this picture, it gets reported, not absorbed.

## Rules the file keeps

- append only: a session already in the file is never rewritten,
- a session later than the file's newest is the only one that can be added,
- close inside its own high and low, volume above zero,
- gaps: a session with no bar is absent from the series, never filled from the tape at a
  different close.

## Sessions can be restated

The exchange revises figures after the fact. On 2026-12-23 its report showed the 22nd's bonds at
295,594,171,834 EGP over 1,073 trades, while the report issued on the 22nd itself had
299,937,147,834 over 1,080. Our files therefore carry the session they name, as that session was
published at the time: an older session is never overwritten with newer numbers. If a figure for
a past session ever has to be corrected, it is a new, deliberate change with its own note - not a
side effect of a daily rebuild.

## A skip is not a stale layer

The daily report appears at about 16:06 Cairo. A run before that finds the previous edition in
the slot, and `build-market-summary.py` exits 3 rather than writing yesterday's numbers under
today's date. The chain records that as `market-summary-pending.json`, and the freshness check
reports the layer as `skipped` instead of `stale`: nothing is wrong, the document does not exist
yet. Anything else - a parse failure, a report that does not add up - still fails loudly.
