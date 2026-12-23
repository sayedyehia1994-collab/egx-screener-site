# Handoff — indicator measurement queue (state at 2026-12-23 22:05 Cairo)

## Where things are
- `/workspace/work/out2/indicators_before_filter.json` — pristine base, never edit
- `/workspace/work/out2/indicators.json` — current staged build (NOT pushed)
- `/workspace/repo/indicators-catalogue.json` — staged catalogue (NOT pushed)
- `/workspace/work/res_w4.json` — measured rows with full stats (113 entries incl. `_meta`)
- `/workspace/work/queue-rows.json` — queue rows imported by the builder (178)
- `/workspace/work/w1-cannot.json` — id -> {reason, name} for rows with no entry signal / not portable (178)
- `/workspace/work/queue_top.json` — 11,730 rows `[id,name,author,likes,cat]`, sorted by likes
- `/workspace/work/pine/` — cached Pine sources (354); `pine/page/` saved pages
- Repo copy of the four state files: `work/` at commit 90faa8bb (older than local; local is newer)
- Panel: `/tmp/panel23.csv.gz` (210 tickers, 4,728 sessions) — rebuild it if missing

## Rebuild (single line, ~2s)
python3 scripts/rebuild-catalogue.py --base /workspace/work/out2/indicators_before_filter.json --work /workspace/work --out /workspace/work/out2/indicators.json --csv scripts/indicator-results.csv --asof 2026-12-23 --disposition /workspace/work/w1-cannot.json --catalogue-out indicators-catalogue.json --intraday-batch /downloads/changes-425389fb.json --intraday-batch /downloads/batch_b-f3ad026c.json --intraday-batch /downloads/batch_c-48b41f48.json

## Measure a row
1. Port into `scripts/w4-rules.py` as `src_<id>(o,h,l,c,v)` returning a bool array, add to `EVENTS`.
2. Run: `python3 scripts/indicator-backtest.py --panel /tmp/panel23.csv.gz --module w4-rules.py --only <id> --out /tmp/res_<id>.json`
   (`--module w4-rules.py` is required; the default module is `tv-indicators.py`)
3. Zero events means the port is wrong, not the rule.
4. Merge into `res_w4.json` (drop `_meta`), make sure the row exists in `queue-rows.json`, add a `ROW_NOTES` entry in `scripts/rebuild-catalogue.py`.
5. If the source has no entry rule at all, add the id to `w1-cannot.json` with a written Arabic reason instead.

## Current counts (local staged build)
measured 307 · cannot 466 · waiting 91 · waiting_intraday 63 · duplicate 4 · rows 931
grades: ممتاز 4 · جيد جدا 17 · جيد 29 · مقبول 34 · دليل غير كافٍ 186 · ضعيف 9 · ضعيف جدا 3 · shelved 12

## Rules that bit me
- The 5,000-signal threshold is a hard gate: many breakout rules land at 1,500-4,900 and stay «دليل غير كافٍ» with the sample written next to them. Do not widen the panel to push a number over the line.
- A statistical study or a detection marker is NOT an entry: record it as cannot («مفيش إشارة دخول — ...»), never as a graded row.
- `_ema` is not NaN-safe: seed from the first finite index or the whole series stays NaN.
- Recurring ports already done are in `w4-rules.py`; check `EVENTS` before re-porting.
