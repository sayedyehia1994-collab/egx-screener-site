#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Every file the page reads must carry the session of the run that just finished.

The list of files is not kept by hand. It is read out of index.html on every run:
every fetch target, every `paths=[...]` probe, every jget/tryPath/tryIdx call and
every quoted .json/.html name that is not a link to another page. If the page starts
reading a new file, that file shows up here on the next run with no edit to this file.

For each file the session is read from its own date field (session, session_date,
asof, charts_asof, last_bar, grades_asof, updated_at, generated_at). A file whose
session is not this run's session, a file with no date field at all, and a file that
is missing from the repo are each named with what was actually found, so the page bar
can say which part did not update instead of leaving it to whoever opens the file.

Output: completeness.json (read by index.html). Never fails the build unless --strict,
because a stale file must not take the whole page down.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = "index.html"
OUT = "completeness.json"

# names that are pages the visitor navigates to, not data the page reads
PAGE_NAMES = {
    "index.html", "chart.html", "archive.html", "screener.html", "it.html",
    "tomorrow.html", "health.html", "preview-light-archive.html",
}

# date fields in priority order; the first one present wins
DATE_KEYS = (
    "session", "session_date", "asof", "charts_asof", "data_session",
    "last_bar", "grades_asof", "generated_at", "updated_at", "measured_asof",
)

DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")

# reference lists the page reads that are not session data: they carry no date on purpose,
# and saying so once here is better than reporting them as broken on every run
# files the page reads that are not this run's business. They are shown quietly with their own
# last-update date instead of in the warning bar: a bar that never clears stops being read.
SEASONAL_FILES = {
    "backfill.json": ("طبقة باكفيل تاريخية بتتبني مرة واحدة، مفيش خطوة بتكتبها كل جلسة", None),
    "index_members.json": ("عضوية المؤشر بتتغير في مراجعة الدورة مش كل جلسة", "valid_until"),
    "egx_screen.json": ("سكانر خارجي من أداة تانية بيقرا فيد متأخر يوم، والصفحة بتعرض تاريخ تشغيله بنفسها", None),
}

STATIC_FILES = {
    "logos_local.json": "قايمة أسماء ملفات اللوجو، مش بيانات جلسة",
    "names_ar.json": "قايمة الأسماء العربي، مش بيانات جلسة",
}


def strip_comments(html):
    html = re.sub(r"/\*.*?\*/", " ", html, flags=re.S)
    html = re.sub(r"(?m)^\s*//.*$", " ", html)
    return html


def page_reads(root):
    """Return (reads, referenced) taken from the page's own code."""
    path = os.path.join(root, PAGE)
    try:
        html = open(path, encoding="utf-8").read()
    except OSError as exc:
        return None, None, "cannot read %s: %s" % (PAGE, exc)
    code = strip_comments(html)
    reads = set()
    for pat in (
        r"fetch\(\s*(?:sessUrl|jget|u|v|bust)\s*\(\s*['\"]([^'\"]+?\.(?:json|html))['\"]",
        r"fetch\(\s*['\"]([^'\"]+?\.(?:json|html))['\"]",
        r"paths\s*=\s*\[\s*['\"]([^'\"]+?\.(?:json|html))['\"]",
        r"\bjget\(\s*['\"]([^'\"]+?\.(?:json|html))['\"]",
        r"\btry(?:Path|Idx)\(\s*['\"]([^'\"]+?\.(?:json|html))['\"]",
    ):
        reads.update(re.findall(pat, code))
    # quoted names that are neither pages nor reads: the asof label map keys, for example.
    quoted = set(re.findall(r"['\"]([A-Za-z0-9_][A-Za-z0-9_.\-]*\.(?:json|html))['\"]", code))
    referenced = {q for q in quoted if q not in reads and q not in PAGE_NAMES}
    reads = {r for r in reads if r not in PAGE_NAMES}
    return sorted(reads), sorted(referenced), None


def html_session(path):
    """the session a generated fragment was built from, written into its root element."""
    try:
        with open(path, encoding="utf-8") as fh:
            head = fh.read()
    except OSError:
        return None, None
    m = re.search(r'data-session="(\d{4}-\d{2}-\d{2})"', head)
    if m:
        return m.group(1), "data-session"
    return None, None


def history_session(data):
    """(date, key) for a per-session history file: the last session it holds.

    A file like hlc_sessions.json keeps `updated_at` (when it was written) next to
    `sessions` (the sessions it holds). The write time is not the data date: the run
    that rebuilds it happens on the day after the session closes, so reading
    `updated_at` flags a file that is exactly on the session as a day ahead. The
    data date is the last session in the file.
    """
    sess = data.get("sessions")
    if isinstance(sess, list) and sess:
        last = sess[-1]
        if isinstance(last, dict):
            last = last.get("d") or last.get("date")
        if isinstance(last, str):
            m = DATE_RE.search(last)
            if m:
                return m.group(1), "sessions[-1]"
    return None, None


def file_session(path):
    """(date, key) from the file's own contents, or (None, None)."""
    if path.endswith((".html", ".htm")):
        return html_session(path)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None, None
    if isinstance(data, list):
        return None, None
    hist, hist_key = history_session(data)
    if hist:
        return hist, hist_key
    for key in DATE_KEYS:
        val = data.get(key)
        if isinstance(val, str):
            m = DATE_RE.search(val)
            if m:
                return m.group(1), key
        elif isinstance(val, (int, float)) and not isinstance(val, bool):
            continue
    return None, None


def expected_session(root, override):
    if override:
        return override, "--session"
    path = os.path.join(root, "status.json")
    try:
        st = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return None, None
    for key in ("expected_session", "session"):
        val = st.get(key)
        if isinstance(val, str) and DATE_RE.search(val):
            return DATE_RE.search(val).group(1), "status.json:" + key
    fr = st.get("freshness") or {}
    val = fr.get("expected")
    if isinstance(val, str) and DATE_RE.search(val):
        return DATE_RE.search(val).group(1), "status.json:freshness.expected"
    return None, None


def step_warnings(root):
    try:
        st = json.load(open(os.path.join(root, "status.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [str(w) for w in (st.get("warnings") or []) if str(w).strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--session", default=None, help="override the expected session")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--strict", action="store_true", help="exit 1 when anything is behind")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    root = os.path.abspath(args.root)

    reads, referenced, err = page_reads(root)
    if err:
        print("completeness: " + err, file=sys.stderr)
        return 0
    expected, expected_src = expected_session(root, args.session)
    warns = step_warnings(root)

    files = []
    for name in reads:
        rel = name.split("?")[0]
        path = os.path.join(root, rel)
        entry = {"file": rel, "read_by": "index.html"}
        if not os.path.exists(path):
            entry.update(state="missing", session=None, date_key=None,
                         reason="الملف مش موجود في الريبو")
            files.append(entry)
            continue
        if rel in SEASONAL_FILES:
            why, expiry_key = SEASONAL_FILES[rel]
            got, key = file_session(path)
            entry.update(state="seasonal", session=got, date_key=key,
                         reason=why + ((" · آخر تحديث " + got) if got else ""))
            if expiry_key:
                try:
                    data = json.load(open(path, encoding="utf-8"))
                except (OSError, ValueError):
                    data = {}
                until = data.get(expiry_key)
                m = DATE_RE.search(str(until)) if until else None
                entry["valid_until"] = m.group(1) if m else None
                today = dt.date.today().isoformat()
                if m and m.group(1) < today:
                    entry.update(state="stale",
                                 reason="صلاحية القايمة خلصت في " + m.group(1) + " ومحدش جددها")
            files.append(entry)
            continue
        if rel in STATIC_FILES:
            entry.update(state="static", session=None, date_key=None,
                         reason=STATIC_FILES[rel])
            files.append(entry)
            continue
        got, key = file_session(path)
        if got is None:
            entry.update(state="nodate", session=None, date_key=None,
                         reason="الملف مفتوح ومقروء لكن مفيش جواه أي تاريخ جلسة")
            files.append(entry)
            continue
        entry["date_key"] = key
        entry["session"] = got
        if expected and got != expected:
            why = "آخر تاريخ جواه " + got + "، والمطلوب " + expected
            hit = [w for w in warns if rel in w]
            if hit:
                why += " — " + hit[0]
            entry.update(state="stale", reason=why)
        else:
            entry.update(state="ok", reason="")
        files.append(entry)

    order = {"missing": 0, "nodate": 1, "stale": 2, "seasonal": 3, "static": 4, "ok": 5}
    files.sort(key=lambda e: (order[e["state"]], e["file"]))
    counts = {k: sum(1 for f in files if f["state"] == k) for k in order}
    bad = counts["missing"] + counts["nodate"] + counts["stale"]

    out = {
        "schema": 1,
        "checked_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "session": expected,
        "expected_source": expected_src,
        "files_checked": len(files),
        "counts": counts,
        "behind": bad,
        "files": files,
        "seasonal": [{"file": f["file"], "session": f["session"], "reason": f["reason"],
                      "valid_until": f.get("valid_until")} for f in files if f["state"] == "seasonal"],
        "referenced_not_read": referenced,
        "note_ar": ("كل ملف الصفحة بتقراه اتفحص: " + str(len(files)) +
                    " ملف، " + str(counts["ok"]) + " على الجلسة، " +
                    str(counts["seasonal"]) + " موسمي، " + str(counts["static"]) +
                    " قايمة ثابتة، " + str(bad) + " ورا."),
    }
    dest = os.path.join(root, args.out)
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
        fh.write("\n")

    if not args.quiet:
        print("completeness: session %s (%s), %d files, ok %d, stale %d, nodate %d, missing %d"
              % (expected or "?", expected_src or "?", len(files), counts["ok"],
                 counts["stale"], counts["nodate"], counts["missing"]))
        for f in files:
            if f["state"] not in ("ok", "static", "seasonal"):
                print("  %-9s %-28s %s" % (f["state"], f["file"], f["reason"]))
        for f in files:
            if f["state"] == "seasonal":
                print("  (seasonal) %-24s %s" % (f["file"], f["session"] or "-"))
        if referenced:
            print("  (mentioned but not read: %s)" % ", ".join(referenced))
    if args.strict and bad:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
