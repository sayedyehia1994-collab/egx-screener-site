#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Card by card: every number on the 33 indicator cards against the measured rows.

indicators.json carries one card per indicator: the five numbers it shows (ex5, ex20,
t5, t20, events) and the text under them. scripts/indicator-results.csv carries the
measurement rows those numbers are supposed to come from (330 rows, 303 names, some
names measured on more than one window).

The join key is `events`, not the name: a name can be reworded on the card, but a
measurement with the same event count is the same measurement. For each card:

  ok         a row with the same events exists and ex5, ex20, t5, t20 agree
  differ     a row exists but at least one of the four numbers disagrees
  unmeasured the card shows no numbers (allowed: the card says so)
  no_row     the card shows numbers that no row in the CSV carries

Also checks that each card's own text repeats its own ex5, ex20 and events, so the
number on screen cannot drift from the number recorded.
"""
import csv
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS = os.path.join(ROOT, "indicators.json")
ROWS = os.path.join(ROOT, "scripts", "indicator-results.csv")
TOL = 0.006


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def close(a, b):
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(a - b) <= TOL


def main():
    cards = json.load(open(CARDS, encoding="utf-8"))["indicators"]
    rows = list(csv.DictReader(open(ROWS, encoding="utf-8")))
    by_events = {}
    for r in rows:
        e = num(r.get("events"))
        if e is not None:
            by_events.setdefault(int(e), []).append(r)

    counts = {"ok": 0, "differ": 0, "unmeasured": 0, "no_row": 0}
    problems = []
    text_problems = []
    for c in cards:
        s = c.get("stats") or {}
        ev = s.get("events")
        if ev is None:
            counts["unmeasured"] += 1
            continue
        cands = by_events.get(int(ev), [])
        if not cands:
            counts["no_row"] += 1
            problems.append((c["id"], "no row carries %d events" % ev))
            continue
        r = cands[0]
        want = (s.get("ex5"), s.get("ex20"), s.get("t5"), s.get("t20"))
        got = (num(r.get("ex5")), num(r.get("ex20")), num(r.get("t5")), num(r.get("t20")))
        if all(close(want[i], got[i]) for i in range(4)):
            counts["ok"] += 1
        else:
            counts["differ"] += 1
            problems.append((c["id"], "%s card=%s csv=%s" % (r["indicator"], want, got)))
        text = ((c.get("line1") or "") + " " + (c.get("line2") or "")).replace(",", "")
        shown = [abs(num(x)) for x in re.findall(r"-?\d+\.?\d*", text)]
        missing = [k for k in ("ex5", "ex20", "events")
                   if s.get(k) is not None
                   and not any(abs(v - abs(float(s[k]))) <= TOL for v in shown)]
        if missing:
            text_problems.append((c["id"], missing))

    print("indicator cards: %d · ok %d · differ %d · unmeasured %d · no_row %d"
          % (len(cards), counts["ok"], counts["differ"], counts["unmeasured"], counts["no_row"]))
    for pid, why in problems:
        print("  %-10s %s" % (pid, why))
    for pid, missing in text_problems:
        print("  text     %-10s does not repeat %s" % (pid, ", ".join(missing)))
    return 0 if not (counts["differ"] or counts["no_row"]) else 1


if __name__ == "__main__":
    sys.exit(main())
