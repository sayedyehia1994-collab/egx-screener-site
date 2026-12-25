#!/usr/bin/env python3
"""Build forward-test.html + normalise ledger.json for the daily forward test.

Rules enforced here (decided 2026-12-25):
  * one unit = one trade. The same plan (set, ticker, entry, stop, target) re-frozen
    on a later session is a carry of the first trade, not a new unit.
  * no percentage below MIN_RESOLVED resolved trades, anywhere on the page.
  * every group is labelled with its own rule; the filter group is the shortlist
    as published at freeze time, with the snapshot fingerprint beside it.
  * counts must add up to the sample: NO_PLAN and NO_DATA are shown as their own
    line, PENDING is shown as «معلق» and never as «مفتوح».
"""
import json, hashlib, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
MIN_RESOLVED = 10

GROUPS = {
    "shortlist_oneill": ("الفلتر — أونيل + انتقائي",
        "قسم ١: اختراق مؤكد بمعيار أونيل (إغلاق فوق أعلى ٢٠ جلسة + فوليوم ≥ ١.٥× + إغلاق في أعلى ٢٥٪ من المدى، بدون تحذير) · قسم ٢: فلتر انتقائي واحد على الأقل (≤١٠٪) وبدون تحذير"),
    "indicator_agreed": ("المؤشرات المتفقة",
        "٣ أصوات أو أكتر من مؤشرات الكتالوج على نفس السهم"),
    "badge": ("شارة فرصة الشراء",
        "كل سهم ظهرت عليه شارة «فرصة شراء» على المنصة قبل الافتتاح"),
    "consensus_12cond": ("توافق ١٢ شرط — قاعدة ملغية",
        "١٢ شرط من الكتالوج — القاعدة القديمة اللي اتلغت من ٢٧/١٢، مسجّلة باسمها ومش بتتخلط مع أي قاعدة تانية"),
}
ORDER = ["shortlist_oneill", "indicator_agreed", "badge", "consensus_12cond"]

STATUS_AR = {"WIN": "فوز", "LOSS": "خسارة", "PENDING": "معلق", "OPEN": "مفتوح",
             "VOID": "باطل", "NO_LEVELS": "مفيش مستويات", "NOT_ARMED": "ما اتنفذش",
             "UNKNOWN": "غير معروف", "NO_PLAN": "بلا خطة", "NO_DATA": "مفيش بيانات"}
BUCKETS = ["WIN", "LOSS", "PENDING", "OPEN", "VOID", "NO_LEVELS", "NOT_ARMED", "UNKNOWN", "NO_PLAN", "NO_DATA"]
RESOLVED = ("WIN", "LOSS")


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def num(v):
    if v is None or v == "":
        return "—"
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)


def pct(v):
    if v is None:
        return "—"
    return ("+" if v > 0 else "") + f"{v:.2f}%"


def trade_key(p):
    if p.get("entry") is None or p.get("stop") is None or p.get("target") is None:
        return None
    return f"{p['set']}|{p['tick']}|{num(p['entry'])}|{num(p['stop'])}|{num(p['target'])}"


def normalise(led):
    first = {}
    for sess in sorted(led["sessions"], key=lambda s: s["session"]):
        for p in sess["picks"]:
            p.setdefault("standard", "v1")
            if p.get("standard") in (None, "", "none"):
                p["standard"] = "v1"
            k = trade_key(p)
            p.pop("carry_of", None)
            if k and k in first and first[k] != sess["session"]:
                p["carry_of"] = first[k]
                p["counted"] = False
            else:
                if k:
                    first.setdefault(k, sess["session"])
                p["counted"] = True

    running = {}
    for sess in led["sessions"]:
        for p in sess["picks"]:
            if not p["counted"]:
                continue
            std = p["standard"]
            bucket = running.setdefault(std, {}).setdefault(p["set"], {
                "start": sess["session"], **{b: 0 for b in BUCKETS}, "n": 0,
                "resolved": 0, "wins": 0, "losses": 0, "rate_pct": None,
                "rate_visible": False, "min_resolved_to_show": MIN_RESOLVED,
                "direction": {"n": 0, "up": 0, "down": 0, "flat": 0, "mean_move_pct": None},
            })
            g = bucket
            g["start"] = min(g["start"], sess["session"])
            g["n"] += 1
            g[p["status"]] = g.get(p["status"], 0) + 1
            if p["status"] in RESOLVED:
                g["resolved"] += 1
            if p["status"] == "WIN":
                g["wins"] += 1
            if p["status"] == "LOSS":
                g["losses"] += 1
            mv = p.get("session_move_pct")
            if mv is not None:
                d = g["direction"]
                d["n"] += 1
                d["up" if mv > 0 else "down" if mv < 0 else "flat"] += 1
                prev = d["mean_move_pct"]
                d["mean_move_pct"] = round(mv if prev is None else (prev * (d["n"] - 1) + mv) / d["n"], 2)
    for std, groups in running.items():
        for name, g in groups.items():
            g["resolved"] = g["wins"] + g["losses"]
            g["rate_visible"] = g["resolved"] >= MIN_RESOLVED
            g["rate_pct"] = round(100.0 * g["wins"] / g["resolved"]) if g["rate_visible"] else None
            g["label_ar"], g["rule_ar"] = GROUPS.get(name, (name, ""))
            if not g["n"]:
                continue
            for b in BUCKETS:
                g.setdefault(b, 0)
    running.setdefault("v2", {"v2_picks": {"start": None, **{b: 0 for b in BUCKETS}, "n": 0,
                                           "resolved": 0, "wins": 0, "losses": 0, "rate_pct": None,
                                           "rate_visible": False, "min_resolved_to_show": MIN_RESOLVED}})
    led["running"] = running
    led["groups_meta"] = {k: {"label_ar": v[0], "rule_ar": v[1], "order": i}
                          for i, (k, v) in enumerate(GROUPS.items())}
    return led


def card(name, g):
    label, rule = GROUPS.get(name, (name, ""))
    rows = [f'<div class="lbl">{esc(label)}</div><div class="sub2">{esc(rule)}</div>']
    if g["resolved"] >= MIN_RESOLVED:
        rows.append(f'<div class="big">{g["rate_pct"]}<small>%</small></div>')
        rows.append(f'<div class="n">مكسب <b>{g["wins"]}</b> من <b>{g["resolved"]}</b> محسوم</div>')
    else:
        rows.append(f'<div class="none">محسوم <b>{g["resolved"]}</b> من <b>{g["n"]}</b>'
                    f'<br><span class="small">النسبة بتظهر لما المحسوم يوصل {MIN_RESOLVED}</span></div>')
    buckets = " · ".join(f'{STATUS_AR[b]} <b>{g.get(b, 0)}</b>' for b in BUCKETS if g.get(b, 0))
    rows.append(f'<div class="n">العينة <b>{g["n"]}</b> سهم · بدأت <b>{g["start"]}</b><br>{buckets}'
                f'<br>المجموع <b>{sum(g.get(b, 0) for b in BUCKETS)}</b> = العينة <b>{g["n"]}</b></div>')
    d = g.get("direction") or {}
    if d.get("n"):
        rows.append(f'<div class="n">اتجاه: صعد <b>{d["up"]}</b> · نزل <b>{d["down"]}</b> · متحركش <b>{d["flat"]}</b>'
                    f' · متوسط <b>{pct(d["mean_move_pct"])}</b></div>')
    return '<div class="card">' + "".join(rows) + '</div>'


def table(sess, name, picks):
    votes = name == "indicator_agreed"
    head = ["السهم", "الاسم", "أصوات" if votes else "قوة المنصة", "قراية القوة", "دخول", "وقف", "هدف",
            "تنفيذ", "الحالة", "النتيجة", "مقابل المؤشر"]
    out = ['<div class="scroll"><table><thead><tr>' +
           "".join(f'<th>{h}</th>' for h in head) + '</tr></thead><tbody>']
    for p in picks:
        status = f'<span class="tag {p["status"]}">{STATUS_AR[p["status"]]}</span>'
        if p.get("carry_of"):
            status += f'<div class="carry">نفس صفقة {p["carry_of"]} — محسوبة مرة واحدة</div>'
        cells = [
            f'<td><span class="tick">{esc(p["tick"])}</span></td>',
            f'<td class="nmar">{esc(p.get("name_ar") or "")}</td>',
            f'<td class="num">{num(p.get("votes") if votes else p.get("score"))}</td>',
            f'<td class="mut">{esc(p.get("strength") or "—")}</td>',
            f'<td class="num">{num(p.get("entry"))}</td>',
            f'<td class="num">{num(p.get("stop"))}</td>',
            f'<td class="num">{num(p.get("target"))}</td>',
            f'<td class="num">{num(p.get("fill_price"))}</td>',
            f'<td>{status}</td>',
            f'<td class="num">{pct(p.get("result_pct"))}</td>',
            f'<td class="num">{pct(p.get("excess_pct"))}</td>',
        ]
        out.append("<tr>" + "".join(cells) + "</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


def verdict_row(p):
    mv = p.get("session_move_pct")
    if mv is None:
        return None
    if mv > 0:
        v, cls, why = "صعد", "WIN", f"صعد {mv:.2f}% من إغلاق الجلسة السابقة"
    elif mv < 0:
        v, cls, why = "نزل", "LOSS", f"نزل {abs(mv):.2f}% من إغلاق الجلسة السابقة"
    else:
        v, cls, why = "متحركش", "UNKNOWN", "قفل زي ما هو 0.00% — مش صعود ومش نزول"
    if p.get("score") is not None:
        said = f'فرصة شراء · درجة {p["score"]}'
    else:
        said = "—"
    return (f'<tr><td><span class="tick">{esc(p["tick"])}</span></td>'
            f'<td class="nmar">{esc(p.get("name_ar") or "")}</td>'
            f'<td>{esc(said)}</td><td class="num">{pct(mv)}</td>'
            f'<td><span class="tag {cls}">{v}</span></td><td class="why">{esc(why)}</td></tr>')


def direction_block(sess, name="badge"):
    picks = [p for p in sess["picks"]
             if p["set"] == name and p["counted"] and p.get("session_move_pct") is not None]
    if not picks:
        return ""
    up = sum(1 for p in picks if p["session_move_pct"] > 0)
    down = sum(1 for p in picks if p["session_move_pct"] < 0)
    flat = len(picks) - up - down
    mean = round(sum(p["session_move_pct"] for p in picks) / len(picks), 2)
    rows = "".join(r for r in (verdict_row(p) for p in picks) if r)
    return (f'<div class="score"><div class="top"><div class="lbl">اتجاه شارة فرصة الشراء — جلسة {sess["session"]}</div>'
            f'<div class="side">صعد <b>{up}</b> · نزل <b>{down}</b> · متحركش <b>{flat}</b> من <b>{len(picks)}</b>'
            f'<br>متوسط الحركة <b>{pct(mean)}</b><br>المؤشر: <b>لسه ما اتنشرش</b> — مفيش مقارنة بالمؤشر</div>'
            f'<div class="prov">اتجاه فقط — مفيش نسبة قبل {MIN_RESOLVED} نتيجة محسومة</div></div>'
            f'<details><summary>افتح القايمة: السهم، المنصة قالت إيه، اتحرك كام</summary>'
            f'<div class="scroll"><table><thead><tr><th>السهم</th><th>الاسم</th><th>المنصة قالت إيه</th>'
            f'<th class="num">الحركة</th><th>الحكم</th><th>السبب</th></tr></thead><tbody>{rows}</tbody></table></div>'
            f'</details></div>')


def snapshot_block(snap):
    if not snap:
        return ""
    return (f'<div class="panel"><ul><li><b>بصمة القايمة المسجلة:</b> '
            f'<span class="mono">{snap["file_sha256"][:16]}</span> · '
            f'<b>{snap["n"]}</b> سهم · نسخة ملف الفلتر <span class="mono">{snap["file_ref"]}</span> (asof {snap["asof"]}).</li>'
            f'<li>الملف المنشور دلوقتي بصمته <span class="mono">{snap["published_file_sha256"][:16]}</span> و<b>{snap["published_n"]}</b> سهم. '
            f'الفرق بين البصمتين هو الفرق بين القايمة المسجلة يوم التجميد والقايمة الحالية — السجل مش بيتعاد كتابته.</li></ul></div>')


CSS = open(pathlib.Path(__file__).with_name("forward-test.css")).read() if pathlib.Path(__file__).with_name("forward-test.css").exists() else ""


def build(led):
    sessions = sorted(led["sessions"], key=lambda s: s["session"])
    latest = sessions[-1]
    v1 = led["running"].get("v1", {})
    parts = []
    parts.append('<div class="wrap"><header><h1>سجل النجاح اليومي — الفلاتر والمؤشرات</h1>'
                 '<div class="sub">اختبار أمامي بيمشي جلسة ورا جلسة: المنصة بتختار قبل الافتتاح، وبنقيس النتيجة بعد الإغلاق، وبنكبّر العينة كل جلسة.</div>'
                 f'<div class="meta">آخر تحديث <b>{esc(led["updated_at"].replace("T", " · ")[:18])}</b> · الجلسات المسجلة <b>{len(sessions)}</b>'
                 f' · آخر جلسة مقاسة <b>{latest["session"]}</b> · المؤشر <b>EGX30</b></div></header>')
    parts.append(direction_block(latest))
    parts.append('<div class="stdhead"><b>المعيار القديم — v1</b> <span>الصفوف المسجلة قبل ٢٧/١٢، متسابة زي ما هي</span></div><div class="cards">')
    for name in ORDER:
        if name in v1:
            parts.append(card(name, v1[name]))
    parts.append('</div>')
    parts.append(snapshot_block((led.get("snapshots") or {}).get(latest["session"], {}).get("shortlist")))
    parts.append('<div class="panel"><ul>'
                 f'<li><b>قاعدة النسبة واحدة على الصفحة كلها:</b> مفيش نسبة تحت <b>{MIN_RESOLVED}</b> نتيجة محسومة — لا في الكروت ولا في التقييم.</li>'
                 '<li><b>الوحدة = صفقة واحدة:</b> نفس الخطة بنفس المستويات لو اتجمّدت تاني في جلسة بعدها بتتحسب <b>مرة واحدة</b>، والصف المتكرر معروض في جدول جلسته ومعلّم «نفس صفقة».</li>'
                 '<li><b>مجاميع الحالات = العينة:</b> «بلا خطة» و«مفيش بيانات» ليهم سطر لوحدهم، و«معلق» مش بيتعرض كـ«مفتوح».</li>'
                 '</ul></div>')
    parts.append('<div class="panel"><ul>'
                 '<li><b>المعيار اتغير من ٢٧/١٢.</b> الصفوف القديمة (٢٣ و٢٤/١٢) مسجلة <b>v1</b> واتسابت زي ما هي — مش هتتحول ومش هتتخلط.</li>'
                 '<li><b>v2:</b> اختراق مستوى + حجم ≥ ٢× · هيكل صاعد · وقف إلزامي · سيولة ٥ مليون كشرط خروج · هدف <b>2R</b>.</li>'
                 '<li>الحسم في v2: <b>الهدف قبل الوقف</b> بس. اللي مايحسمش خلال ٥ جلسات بيتعرض لوحده كـ«ما اتحسمش» ومش داخل في النسبة.</li>'
                 '<li>الصف اللي مالوش دخول ووقف وهدف 2R بيتسجل <b>«بلا خطة — مش قابل للقياس»</b> ومش بيتحسب.</li>'
                 '</ul></div>')
    parts.append('<h2>التعريفات</h2><div class="panel"><ul>'
                 '<li>الوحدة: اختيار واحد = سهم واحد في مجموعة أوامر منصة مجمّدة لجلسة واحدة، ونفس الصفقة مش بتتحسب مرتين. النافذة: 5 جلسات.</li>'
                 '<li>فوز WIN: السعر لمس الهدف قبل الوقف. خسارة LOSS: الوقف اتلمس الأول. ترتيب غير معروف: الاتنين اتلمسوا في نفس الشمعة والشمعة مش بتحدد الترتيب — مش فوز ومش خسارة.</li>'
                 '<li>باطل VOID: الخطة مش قابلة للتنفيذ زي ما هي مطبوعة. مفتوح OPEN: ولا الهدف ولا الوقف اتلمسوا. معلق PENDING: الدخول اتوصل عند الإغلاق والمركز يبدأ الجلسة الجاية.</li>'
                 '<li>كل مجموعة بتتحسب على قاعدتها لوحدها: <b>الفلتر</b> (قايمة القسم ١ + القسم ٢)، <b>المؤشرات المتفقة</b> (٣ أصوات أو أكتر)، <b>شارة فرصة الشراء</b> (درجة المنصة)، و<b>توافق ١٢ شرط</b> (قاعدة ملغية). مفيش رقم بيجمع أكتر من قاعدة.</li>'
                 '<li>التداخل: أي سهم في أكتر من مجموعة بيتحسب في كل مجموعة بقاعدتها، والتداخل معروض مش متخبي.</li>'
                 '</ul></div>')
    parts.append('<h2>طريقة القياس</h2><div class="panel"><ul>'
                 '<li>التجميد: قبل الافتتاح (٠٩:٠٠ القاهرة) بتتجمّد اختيارات المنصة كما هي معروضة، بملف محفوظ وبصمة sha256.</li>'
                 '<li>التنفيذ: الخطة اللي سعر دخولها اتوصل في نفس الجلسة بتتنفذ بسعر الافتتاح، وسعر الافتتاح مطبوع في السجل.</li>'
                 '<li>القياس: بعد الإغلاق، من شموع الجلسة اليومية (افتتاح/أعلى/أدنى/إغلاق).</li>'
                 '<li>ما اتنفذش NOT_ARMED: سعر الدخول ما اتوصلش خلال الجلسة؛ الخطة بتفضل حية لحد الـ٥ جلسات.</li>'
                 '<li>الجلسة الأولى مش حكم: النسبة بتتعرض دايمًا مع عددها وعدد الجلسات.</li>'
                 '</ul></div>')
    for sess in reversed(sessions):
        parts.append(f'<div class="sessionhd"><span class="d">{sess["session"]}</span>'
                     f'<span class="i">مقابل {sess.get("baseline_session") or "—"} · '
                     f'{"المؤشر " + str(sess["index"]["close"]) if (sess.get("index") or {}).get("close") else "المؤشر لسه ما اتنشرش"}'
                     f' · لقطة تجميد {esc(sess.get("frozen_source") or "—")}</span></div>')
        for name in ORDER:
            picks = [p for p in sess["picks"] if p["set"] == name]
            if not picks:
                continue
            label, rule = GROUPS.get(name, (name, ""))
            counted = sum(1 for p in picks if p["counted"])
            extra = "" if counted == len(picks) else f" · منها <b>{len(picks) - counted}</b> تكرار صفقة مش محسوب"
            parts.append(f'<h2>{esc(label)} ({len(picks)})</h2><div class="sub2" style="margin:-4px 0 6px">{esc(rule)}{extra}</div>')
            parts.append(table(sess, name, picks))
    overlaps = {}
    for p in latest["picks"]:
        overlaps.setdefault(p["tick"], set()).add(p["set"])
    multi = sorted(t for t, s in overlaps.items() if len(s) > 1)
    if multi:
        word = "سهم واحد" if len(multi) == 1 else ("سهمين" if len(multi) == 2 else f"{len(multi)} أسهم")
        parts.append(f'<div class="foot">{word} ظهروا في أكتر من مجموعة: <b>{esc("، ".join(multi))}</b>. '
                     'كل واحد بيتحسب في مجموعته بقاعدتها.</div>')
    parts.append('<div class="foot">دي مش توصية، ومش وعد إن السهم هيصعد. ده سجل بيقيس الطريقة على نفسها.</div>'
                 '<div class="foot">ملف البيانات: <span class="mono">ledger.json</span></div></div>')
    return ('<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>سجل النجاح اليومي — الفلاتر والمؤشرات</title><style>' + CSS + '</style></head><body>'
            + "".join(parts) + '</body></html>')


def main():
    led = json.loads((ROOT / "ledger.json").read_text(encoding="utf-8"))
    led = normalise(led)
    (ROOT / "ledger.json").write_text(json.dumps(led, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (ROOT / "forward-test.html").write_text(build(led), encoding="utf-8")
    v1 = led["running"]["v1"]
    for name in ORDER:
        if name in v1:
            g = v1[name]
            print(f'{name}: n={g["n"]} resolved={g["resolved"]} rate={g["rate_pct"]} '
                  + " ".join(f'{b}={g.get(b,0)}' for b in BUCKETS if g.get(b, 0)))


if __name__ == "__main__":
    main()
