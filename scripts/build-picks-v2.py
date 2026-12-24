#!/usr/bin/env python3
"""Build the v2 standard picks block (data/picks-v2.json) from the repo panel.

Rules are the published v2 standard, nothing invented:
  universe   EGX100 members (index_members.json) that have a bar on the session
             and a 200-session history in the panel.
  liquidity  percentile of average daily turnover over the previous 20 sessions;
             names below the 10th percentile are out (top 90% rule).
  trend      close > SMA50 and close > SMA200 and SMA50 > SMA200.
  breakout   close > the highest high of the previous 20 sessions.
             breakout_level is that high.
  volume     rel_volume = volume / mean(volume, previous 20 sessions) >= 2.
  stop/target  the v2 standard requires a stop and a 2R target, but the published
             file carries no pick, so the stop derivation is not observable.
             --stop-rule must be given to emit picks; without it the script
             refuses to write a picks list rather than invent levels.

Usage:
  python3 scripts/build-picks-v2.py --panel ohlc.json --members index_members.json \
      --session 2026-12-24 --out data/picks-v2.json [--stop-rule none]
"""
import argparse, json, statistics, sys, datetime, zoneinfo


def mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


def load_panel(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if "tickers" in d:
        return d["tickers"]
    raise SystemExit("panel format not recognised: expected ohlc.json with 'tickers'")


def index_of(series, session):
    dts = series.get("d") or []
    if session not in dts:
        return None
    i = dts.index(session)
    return i if series["c"][i] is not None else None


# A ticker that must never enter a calculation, whatever list it appears on.
EXCLUDED = {
    "VLMR": "duplicate ticker code for VLMRA (Valmore Holding): stale price 0.62 against "
            "24.32 on the live code, so counting it would measure one company twice",
}


def universe(members, panel, session):
    idx = members.get("indices", {}).get("EGX100 EWI") or []
    third = members.get("indices_third_party", {}).get("EGX100 EWI") or []
    pool = sorted(set(idx) | set(third))
    out = []
    for t in pool:
        if t in EXCLUDED:
            continue
        s = panel.get(t)
        if not s:
            continue
        i = index_of(s, session)
        if i is None or i < 199:
            continue
        out.append(t)
    return out


def rows_for(panel, names, session):
    rows = {}
    for t in names:
        s = panel[t]
        i = index_of(s, session)
        c, h, v = s["c"], s["h"], s["v"]
        avg_turn = mean([c[j] * (v[j] or 0) for j in range(max(0, i - 20), i)])
        rows[t] = dict(
            index=i, close=c[i],
            sma50=mean(c[max(0, i - 49):i + 1]),
            sma200=mean(c[max(0, i - 199):i + 1]),
            breakout_level=max([x for x in h[i - 20:i] if x is not None], default=None) if i >= 20 else None,
            rel_volume=(v[i] / mean(v[i - 20:i]) if mean(v[i - 20:i]) else None),
            avg_turnover=avg_turn,
        )
    return rows


def percentile(values):
    arr = sorted(v for v in values.values() if v)
    n = len(arr)
    out = {}
    for t, v in values.items():
        out[t] = None if not v else round(100.0 * sum(1 for y in arr if y < v) / max(1, n - 1), 0)
    return out


def atr14(series, i):
    h, l, c = series["h"], series["l"], series["c"]
    trs = []
    for j in range(max(1, i - 13), i + 1):
        prev = c[j - 1] if j > 0 and c[j - 1] is not None else c[j]
        if h[j] is None or l[j] is None or prev is None:
            continue
        trs.append(max(h[j] - l[j], abs(h[j] - prev), abs(l[j] - prev)))
    return sum(trs) / len(trs) if trs else None


def stop_for(rule, entry, series, i):
    if rule in ("atr20", "atr15"):
        a = atr14(series, i)
        if a is None:
            return None
        return entry - (2.0 if rule == "atr20" else 1.5) * a
    if rule == "pct2":
        return entry * 0.98
    if rule == "low20":
        lows = [x for x in series["l"][i - 20:i] if x is not None]
        return min(lows) if lows else None
    return None


def build(panel, members, session, stop_rule):
    names = universe(members, panel, session)
    rows = rows_for(panel, names, session)
    pct = percentile({t: r["avg_turnover"] for t, r in rows.items()})

    liq = [t for t in rows if (pct[t] or 0) >= 10]
    trend = [t for t in liq if rows[t]["sma200"] and rows[t]["close"] > rows[t]["sma50"] > rows[t]["sma200"]]
    breakout = [t for t in trend if rows[t]["breakout_level"] and rows[t]["close"] > rows[t]["breakout_level"]]
    volume = [t for t in breakout if rows[t]["rel_volume"] and rows[t]["rel_volume"] >= 2]

    gates = dict(liquidity_blocked=len(rows) - len(liq),
                 trend_blocked=len(liq) - len(trend),
                 breakout_blocked=len(trend) - len(breakout),
                 volume_blocked=len(breakout) - len(volume),
                 passed=len(volume))

    below = [t for t in trend if rows[t]["breakout_level"] and rows[t]["close"] <= rows[t]["breakout_level"]]
    closest = []
    for t in sorted(below, key=lambda x: rows[x]["close"] / rows[x]["breakout_level"] - 1, reverse=True)[:5]:
        r = rows[t]
        closest.append(dict(ticker=t, close=round(r["close"], 2),
                            breakout_level=round(r["breakout_level"], 2),
                            gap_to_breakout_pct=round((r["close"] / r["breakout_level"] - 1) * 100, 2),
                            rel_volume=round(r["rel_volume"], 2) if r["rel_volume"] else None,
                            liquidity_pctile=pct[t]))

    volume_blocked = []
    for t in sorted(breakout, key=lambda x: -(rows[x]["rel_volume"] or 0)):
        r = rows[t]
        volume_blocked.append(dict(ticker=t, close=round(r["close"], 2),
                                   breakout_level=round(r["breakout_level"], 2),
                                   above_level_pct=round((r["close"] / r["breakout_level"] - 1) * 100, 2),
                                   rel_volume=round(r["rel_volume"], 2) if r["rel_volume"] else None,
                                   liquidity_pctile=pct[t]))

    picks = []
    for t in volume:
        r = rows[t]
        entry = r["breakout_level"]
        stop = stop_for(stop_rule, entry, panel[t], r["index"])
        if stop is None or stop >= entry:
            raise SystemExit("%s passed every gate but the %s stop could not be computed; "
                             "no picks list written" % (t, stop_rule))
        target = entry + 2 * (entry - stop)
        picks.append(dict(ticker=t, session_date=session, entry=round(entry, 2),
                          stop=round(stop, 2), target_2r=round(target, 2),
                          stop_rule=stop_rule, stop_pct=round((entry - stop) / entry * 100, 2),
                          atr14=round(atr14(panel[t], r["index"]) or 0, 3),
                          rel_volume=round(r["rel_volume"], 2),
                          breakout_level=round(entry, 2),
                          liquidity_value=round(r["avg_turnover"] or 0, 0),
                          schools=None, standard="v2"))
    if picks and not stop_rule:
        raise SystemExit("a name passed every gate but no --stop-rule is configured: "
                         "the v2 stop derivation is not documented, so the picks list is not written")

    above200 = sum(1 for r in rows.values() if r["sma200"] and r["close"] > r["sma200"])
    above_pct = round(100.0 * above200 / len(rows)) if rows else 0

    if not picks:
        if trend and not breakout:
            reason = ("مفيش سهم عدّى بوابة الاختراق: %d سهم عدّوا السيولة والاتجاه، وكلهم تحت قمة 20 جلسة."
                      % len(trend))
            if closest:
                reason += " أقربهم %s ناقصه %.2f%%." % (closest[0]["ticker"], abs(closest[0]["gap_to_breakout_pct"]))
        elif breakout and not volume:
            reason = ("مفيش سهم عدّى بوابة الحجم: %d سهم اخترقوا قمة 20 جلسة، وكلهم حجمهم النسبي تحت 2×."
                      % len(breakout))
            if volume_blocked:
                v0 = volume_blocked[0]
                reason += " أعلى واحد %s بحجم %.2f× (فوق المستوى %.2f%%)." % (
                    v0["ticker"], v0["rel_volume"], v0["above_level_pct"])
        elif not trend:
            reason = ("مفيش سهم عدّى بوابة الاتجاه: %d من %d سهم فشلوا في شرط الاتجاه الصاعد "
                      "(السعر فوق متوسط 50 وفوق 200 و50 فوق 200)." % (gates["trend_blocked"], len(rows)))
            if closest:
                reason += " أقربهم للاختراق %s ناقصه %.2f%% عن قمة 20 جلسة." % (
                    closest[0]["ticker"], abs(closest[0]["gap_to_breakout_pct"]))
        else:
            reason = "مفيش سهم عدّى بوابات السيولة والاتجاه والاختراق والحجم في الجلسة دي."
        reason += (" السوق نفسه: %d%% من أسهم EGX100 فوق متوسط 200 يوم." % above_pct)

    return dict(
        standard="v2",
        session_date=session,
        generated_at=datetime.datetime.now(zoneinfo.ZoneInfo("Africa/Cairo")).isoformat(timespec="seconds"),
        universe=len(rows),
        count=len(picks),
        picks=picks,
        liquidity_rule="أعلى 90% من متوسط قيمة التداول على 20 جلسة (نسبي) — بيستبعد أقل 10% بس، ودي اللي مش ممكن تخرج منها",
        reason=(reason if not picks else ""),
        gate_diagnostics=gates,
        closest_to_passing=closest,
        volume_blocked=volume_blocked,
        execution_warning="حجم الصفقة ≤ 1% من متوسط قيمة تداول السهم اليومية.",
        data_note="مبني من بانل الريبو المصحح (ohlc.json) لجلسة %s." % session,
        universe_definition=("EGX100 lists (indices['EGX100 EWI'] union indices_third_party['EGX100 EWI']) "
                             "intersected with the panel: a bar on the session and >=200 sessions of history"),
        excluded=EXCLUDED,
        entry_basis="the breakout level; the executable fill is the next session's open and is "
                    "recorded by the ledger, never mixed with this printed entry",
        stop_rule_evidence="stop-rule study 2006-2026 on 10,229 breakouts: ATR20 mean R +0.334 with a "
                           "next-open entry, stable across four eras; see v2-standard.md",
        source=dict(panel="ohlc.json", members="index_members.json",
                    universe_rule="EGX100 members with a bar on the session and 200 sessions of history",
                    rel_volume="volume / mean(volume, previous 20 sessions)",
                    breakout="close > highest high of the previous 20 sessions"),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", required=True)
    ap.add_argument("--members", default="index_members.json")
    ap.add_argument("--session", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--stop-rule", default=None)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    panel = load_panel(a.panel)
    members = json.load(open(a.members, encoding="utf-8"))
    out = build(panel, members, a.session, a.stop_rule)
    if not a.dry_run:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(dict(session=a.session, universe=out["universe"], count=out["count"],
                          gates=out["gate_diagnostics"],
                          closest=[c["ticker"] for c in out["closest_to_passing"]],
                          written=None if a.dry_run else a.out), ensure_ascii=False))


if __name__ == "__main__":
    main()
