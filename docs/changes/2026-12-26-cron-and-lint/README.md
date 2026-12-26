# 26 December 2026 — four scheduled slots, and a workflow-file check

Two changes, agreed with the owner on 26 December 2026. Nothing else moved: no
data file, no engine file, no page.

| commit | what |
|---|---|
| `2e65ed2f1421ca5ef691d7b1e71d1d9f347c152f` | `.github/workflows/refresh.yml` — the schedule block |
| `5b8e79a0aedb091aa220676038df32b3bed7d64c` | `.github/workflows/workflow-lint.yml` — new |

## 1. The scheduled slots

**Why.** GitHub's scheduler is best-effort here, not a timetable. Of the twelve
slots the old list offered on 23 and 24 December, three fired — seven to nine
hours late, and all three failed. Every run that actually published a session was
started by hand: 34 successful runs, all manual.

**What changed.** Five slots inside one two-hour band became four slots spread
across the day:

| UTC | Cairo (winter, UTC+2) | Cairo (summer, UTC+3) | why |
|---|---|---|---|
| `15:17` | 17:17 | 18:17 | first run — 71 minutes after the EGX daily report (issued ~16:06 Cairo) |
| `16:43` | 18:43 | 19:43 | retry, 86 minutes later |
| `18:07` | 20:07 | 21:07 | last retry of the evening, 84 minutes later |
| `03:37` | 05:37 | 06:37 | catch-up before the day starts |

Days stay **Sunday to Thursday** (`0-4`).

The times are fixed in UTC and are not adjusted for summer time: GitHub's cron
does not follow a local timezone, so Cairo moves around the slots instead. Egypt
adds an hour from the last Friday of April to the end of the last Thursday in
October, which lands every slot one hour later in summer. That is the safe
direction — the evening runs get staler rather than earlier than the report, and
the catch-up run still clears the 08:30 Cairo adjustment session by 1h53m.

**What the old list got wrong.** Five of its six slots sat in the 13:00-15:00 UTC
band and every one of them was on `:00` or `:30`; the only slot outside that band
(03:30) is the only one that ever fired. And the first slot of the day was 15:00
Cairo, which is 66 minutes *before* the exchange publishes its daily report — a
run then finds yesterday's edition, leaves `market_summary.json` pending, and the
chain treats that as a skip.

**What this does not fix.** It moves the odds; it does not guarantee a run. The
comparison that motivated it (3 of 12 slots here against 6 of 8 on
`screener-refresh.yml`) is a diagnostic signal, not proof — the real test is the
next several sessions.

## 2. The workflow-file check

**Why.** Twice in four days `refresh.yml` was invalid on `main`: a YAML syntax
error on 22 December (run #20, line 33) and a step id used twice on 24 December
(runs #47, #48, #50, #52 — `screener_tape`, introduced by `41536ea` and removed
4m41s later by `4a83c6a`). While a workflow file is invalid nothing on it can
start, scheduled runs included, and GitHub reports that only as a failed run on
the workflow itself.

**What it does.** On every push to `main` that touches `.github/workflows/**`, it
parses every workflow file and fails loudly on:

- a file that does not parse (with the line),
- a mapping key repeated (PyYAML keeps the last one silently),
- a step `id` used twice in the same job (with the step numbers, the step names
  and the line numbers),
- and as a warning, a `steps.<id>` reference that names no id in that same job.

**What it cannot do.** It cannot prevent the break: the commits are made from the
GitHub web UI, so there is no pre-commit hook to hang a check on. It turns a
silent break into a red run within seconds of the push. And if `workflow-lint.yml`
itself is broken, it cannot check itself — a known limit, not a design flaw.

It is read-only (`contents: read`) and touches no data file.

## Files here

- `refresh.yml` — the whole file as it stands after commit `2e65ed2`
- `workflow-lint.yml` — the new file as committed in `5b8e79a`
- `refresh.diff` — the schedule block, before and after
- `workflow-lint.diff` — the new file as a diff
