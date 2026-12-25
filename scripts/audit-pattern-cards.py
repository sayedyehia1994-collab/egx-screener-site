#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Card by card: every number on the 91 pattern cards against a fresh measurement.

patterns.json carries one row per pattern: the numbers the page shows (n, ex5, ex20,
t5, t20, hit, med) and the rule id (`rid`). The rule that produced them lives in
scripts/pattern-rules*.py. Nothing in the repo records which panel the rows were
measured on, so the only way to know whether a row still holds is to measure the same
rule again on today's panel and compare.

This runs the repo's own harness (scripts/indicator-backtest.py, the method in
scripts/MEASURE.md) over every rule the row names, then reports three numbers:

  exact      a fresh measurement reproduces n, ex5, ex20, t5, t20, hit and med
  differ     the rule runs but at least one number disagrees (with the size of the gap)
  unmeasured the row names a rule the repo cannot run (no rule function, or a sell-side
             rule the long-only harness does not measure)

It also names the rows whose t crosses the 2.0 line, because that line is what the page
turns into «غير مؤكد»: a row on one side and a fresh measurement on the other is a card
telling the reader something the current data does not support.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULES = ("pattern-rules.py", "pattern-rules-b2.py", "pattern-rules-b3.py",
           "pattern-rules-b4.py", "pattern-rules-b5.py")
PATTERNS = os.path.join(ROOT, "patterns.json")
HARNESS = os.path.join(ROOT, "scripts", "indicator-backtest.py")
TOL = 0.006


def close(a, b):
    if a is None or b is None:
        return a == b
    return abs(float(a) - float(b)) <= max(TOL, abs(float(a)) * 0.001)


def rule_names():
    """every function name defined in the five rule modules, and the module that has it"""
    found = {}
    for m in MODULES:
        for base in (os.path.join(ROOT, "scripts", m), os.path.join("/workspace/patterns", m)):
            if os.path.exists(base):
                src = open(base, encoding="utf-8").read()
                for name in re.findall(r"^def ([A-Za-z_][A-Za-z0-9_]*)\(", src, re.M):
                    found.setdefault(name, base)
                break
    return found


def build_module(dest):
    """one module that exposes every batch's EVENTS, so the harness can run any rule id"""
    lines = ["import importlib.util", "EVENTS = {}"]
    for m in MODULES:
        for base in (os.path.join(ROOT, "scripts", m), os.path.join("/workspace/patterns", m)):
            if os.path.exists(base):
                lines.append(
                    "spec = importlib.util.spec_from_file_location(%r, %r)\n"
                    "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)\n"
                    "EVENTS.update(getattr(mod, 'EVENTS', {}))" % (m, base))
                break
    open(dest, "w", encoding="utf-8").write("\n".join(lines) + "\n")


def measure(panel, ids, module_path):
    out = os.path.join(tempfile.mkdtemp(), "measured.json")
    cmd = [sys.executable, HARNESS, "--panel", panel, "--module", module_path,
           "--only", ",".join(ids), "--out", out]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    data = json.load(open(out, encoding="utf-8"))
    data.pop("_meta", None)
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", default="/tmp/panel.csv.gz")
    ap.add_argument("--measured", default="", help="skip the harness and read an existing run")
    ap.add_argument("--limit", type=int, default=0, help="measure only the first N rows")
    a = ap.parse_args()
    rows = json.load(open(PATTERNS, encoding="utf-8"))["rows"]
    if a.limit:
        rows = rows[:a.limit]
    rules = rule_names()
    runnable = [r["rid"] for r in rows if r["rid"] in rules]
    if a.measured:
        measured = json.load(open(a.measured, encoding="utf-8"))
        measured.pop("_meta", None)
    elif runnable:
        panel = a.panel
        if not os.path.exists(panel):
            print("pattern audit: no panel at %s, cannot measure" % panel, file=sys.stderr)
            return 0
        tmp = os.path.join(tempfile.mkdtemp(), "pattern-events.py")
        build_module(tmp)
        measured = measure(panel, runnable, tmp)
    else:
        measured = {}

    exact, differ, unmeasured, crossed = [], [], [], []
    for r in rows:
        m = measured.get(r["rid"])
        if not m:
            why = ("no rule function in the repo" if r["rid"] not in rules
                   else "rule exists but the harness produced no measurement")
            unmeasured.append((r["rid"], r.get("side"), why))
            continue
        s5 = (m.get("stats") or {}).get("5") or {}
        s20 = (m.get("stats") or {}).get("20") or {}
        want = (r.get("n"), r.get("ex5"), r.get("ex20"), r.get("t5"), r.get("t20"),
                r.get("hit"), r.get("med"))
        got = (s5.get("n"), s5.get("ex"), s20.get("ex"), s5.get("t"), s20.get("t"),
               s5.get("hit"), s5.get("med"))
        if all(close(want[i], got[i]) for i in range(7)):
            exact.append(r["rid"])
        else:
            gap = None
            if want[1] is not None and got[1] is not None:
                gap = round(abs(float(want[1]) - float(got[1])), 3)
            differ.append((r["rid"], gap, want, got))
        if want[3] is not None and got[3] is not None and (float(want[3]) >= 2) != (float(got[3]) >= 2):
            crossed.append((r["rid"], want[3], got[3]))

    print("pattern cards: %d · exact %d · differ %d · unmeasured %d"
          % (len(rows), len(exact), len(differ), len(unmeasured)))
    if differ:
        gaps = sorted((d[1] or 0) for d in differ)
        print("  ex5 gap: median %.3f · largest %.3f · over 0.05: %d"
              % (gaps[len(gaps) // 2], gaps[-1], sum(1 for g in gaps if g > 0.05)))
        for rid, gap, want, got in sorted(differ, key=lambda x: -(x[1] or 0))[:8]:
            print("  differ   %-22s ex5 %s -> %s (gap %s)" % (rid, want[1], got[1], gap))
    for rid, old, new in crossed:
        print("  t-line   %-22s t5 %s -> %s crosses 2.0" % (rid, old, round(new, 2)))
    for rid, side, why in unmeasured:
        print("  unmeasured %-22s %s" % (rid, why))
    return 0


if __name__ == "__main__":
    sys.exit(main())
