# golden report

- engine: `/tmp/broken-engine.js`
- baseline: `/downloads/migration/baseline`
- repo: `/workspace/egx-screener-site`

**FAIL** — 32/39 checks pass, 7 fail.

| kind | pass | fail |
| --- | --- | --- |
| exclusion | 1 | 1 |
| grade | 14 | 2 |
| guard | 2 | 1 |
| membership | 14 | 2 |
| rank | 1 | 1 |

## failures
- `home.order` (rank): [{"position":11,"baseline":"ZMID","candidate":null}]
- `home.section` (membership): [{"ticker":"ZMID","baseline":"section2","candidate":null}]
- `home.strength` (grade): [{"ticker":"ZMID","baseline":"ضعيف","candidate":null}]
- `rule.adx.membership` (membership): missing ["SNFC"] extra []
- `tab.score_per_name` (grade): [{"ticker":"SNFC","baseline":{"s":11.25,"c":12},"candidate":{"score":10.5,"passed_count":11}}]
- `exclusions.reason_per_name` (exclusion): [{"ticker":"NBKE","baseline":"reported for repair: open more than 10% outside its own range","candidate":"something else"}]
- `totals.home_count` (guard): {"id":"totals.home_count","kind":"guard","pass":false,"baseline":11,"candidate":10}
