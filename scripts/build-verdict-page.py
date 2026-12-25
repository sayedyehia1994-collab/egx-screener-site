#!/usr/bin/env python3
"""build-verdict-page.py - render the «الرأي النهائي» screen for one session.

Reads the JSON final-verdict.py writes and produces a self-contained page: the data is
inlined, so the page renders from file:// and can be screenshotted without a server.

usage: build-verdict-page.py --verdict /workspace/verdict-2026-12-23.json --out preview.html
"""
import argparse, json, os, html

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو',
             'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
AR_DAYS = ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد']


def session_label(d):
    import datetime
    dt = datetime.date.fromisoformat(d)
    return '%s %d %s %d' % (AR_DAYS[dt.weekday()], dt.day, AR_MONTHS[dt.month - 1], dt.year)


def esc(x):
    return html.escape(str(x if x is not None else ''))


CSS = """
:root{
  --bg:#f6f7f9; --panel:#ffffff; --panel2:#eef1f5; --line:#e4e7ec;
  --ink:#111418; --dim:#55606e; --green:#146c2e; --red:#a51b12;
  --amber:#8a5a00; --blue:#1d4ed8; --grey:#4b5563;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:var(--bg);color:var(--ink);
  font-family:system-ui,-apple-system,"Segoe UI",Tahoma,Arial,sans-serif;-webkit-text-size-adjust:100%}
body{padding-bottom:34px}
.wrap{max-width:880px;margin:0 auto;padding:0 12px}
header{padding:16px 0 2px}
h1{font-size:24px;margin:0;font-weight:700;letter-spacing:0}
.sub{font-size:12.5px;color:var(--dim);line-height:1.85;margin-top:7px}
.sub b{color:var(--ink);font-weight:600}

/* hero: the one number */
.hero{margin:14px 0 4px;background:var(--panel);border:1px solid var(--line);border-radius:14px;
  padding:16px 16px 13px}
.hero .n{font-size:46px;font-weight:800;line-height:1;direction:ltr;text-align:right;unicode-bidi:isolate}
.hero .n.zero{color:var(--red)}
.hero .lbl{font-size:15px;font-weight:600;margin-top:8px}
.hero .asof{font-size:11.5px;color:var(--dim);margin-top:5px}
.hero .chain{display:flex;flex-wrap:wrap;gap:6px;margin-top:11px}
.hero .chip{font-size:11px;color:var(--dim);background:var(--panel2);border:1px solid var(--line);
  border-radius:8px;padding:3px 8px}
.hero .chip b{color:var(--ink);font-weight:700}
.hero .whyzero{font-size:12.5px;color:var(--amber);line-height:1.9;margin-top:10px;
  background:#fbf7ee;border:1px solid #f0e6cf;border-radius:10px;padding:8px 10px}

/* cards */
.cards{display:flex;flex-direction:column;gap:10px;margin-top:12px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:12px 13px}
.card .top{display:flex;align-items:center;gap:8px}
.nm{display:flex;align-items:center;gap:8px;min-width:0;flex:1}
.lg{position:relative;width:30px;height:30px;border-radius:8px;background:#e7edf4;flex:0 0 auto;overflow:hidden;
  display:flex;align-items:center;justify-content:center}
.lg img{position:absolute;inset:2px;width:calc(100% - 4px);height:calc(100% - 4px);object-fit:contain}
.lgf{font-size:11px;font-weight:800;color:#4b5563}
.tkw{display:flex;flex-direction:column;min-width:0}
.tk{font-size:15px;font-weight:700;line-height:1.2;direction:ltr;text-align:right}
.nmx{font-size:11.5px;color:var(--dim);line-height:1.5;white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis;max-width:100%}
.badge{font-size:12.5px;font-weight:700;border-radius:9px;padding:5px 10px;white-space:nowrap;flex:0 0 auto}
.badge.enter{color:#0f5c26;background:#e9f5ec;border:1px solid #cfe9d6}
.badge.wait{color:#7a4f00;background:#fbf3e2;border:1px solid #efe0bf}
.badge.no{color:#8d160f;background:#fbebea;border:1px solid #f0d3d1}

.levels{display:grid;grid-template-columns:repeat(3,1fr);gap:7px;margin-top:11px}
.lv{background:var(--panel2);border:1px solid var(--line);border-radius:10px;padding:7px 9px}
.lv .k{font-size:10.5px;color:var(--dim)}
.lv .v{font-size:16px;font-weight:700;direction:ltr;text-align:right;margin-top:2px;line-height:1.25}
.lv .p{font-size:10.5px;color:var(--grey);direction:ltr;text-align:right}
.lv.entry .v{color:var(--blue)}
.lv.stop .v{color:var(--red)}
.lv.target .v{color:var(--green)}

.hit{font-size:11.5px;color:var(--dim);margin-top:9px}
.hit b{color:var(--ink);font-weight:700}
.why{font-size:12.5px;line-height:1.8;margin-top:7px;color:#2b3238}
.why b{font-weight:600}
.more{margin-top:9px;background:none;border:1px solid var(--line);border-radius:9px;color:#0051ac;
  font-family:inherit;font-size:11px;padding:5px 10px;cursor:pointer}
.det{display:none;margin-top:9px;border-top:1px dashed var(--line);padding-top:8px;
  font-size:11.5px;color:var(--dim);line-height:1.9}
.det.open{display:block}
.det .row{display:flex;gap:6px}
.det .row span:first-child{color:var(--grey);flex:0 0 auto}
.det ul{margin:4px 0 0;padding-inline-start:16px}
.det li{line-height:1.75}

footer{margin-top:14px;font-size:11px;color:var(--grey);line-height:1.9}
.excl{margin:11px 2px 0;font-size:11px;color:var(--grey)}
.none{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px;
  font-size:12.5px;color:var(--dim);line-height:1.9;margin-top:12px}
"""

JS = """
document.addEventListener('click', function (e) {
  var b = e.target.closest('.more');
  if (!b) return;
  var d = b.parentNode.querySelector('.det');
  var open = d.classList.toggle('open');
  b.textContent = open ? 'إخفاء التفاصيل' : 'التفاصيل';
});
"""


def card_html(r, logos):
    verdict = r.get('verdict') or 'متخشش'
    cls = {'ادخل': 'enter', 'استنى': 'wait'}.get(verdict, 'no')
    logo = logos.get(r['t']) or ''
    if logo:
        lg = '<span class="lg"><img src="%s" alt=""></span>' % logo
    else:
        lg = '<span class="lg"><span class="lgf">%s</span></span>' % esc(r['t'][:2])
    stop_pct = r.get('stop_pct')
    tgt_pct = r.get('target_pct')
    close = r.get('close')
    entry = r.get('entry')
    if close is not None and entry is not None and float(entry) > float(close):
        entry_note = 'أمر شراء · يتنفّذ لو عدّى'
    else:
        entry_note = r.get('entry_label') or ''
    inds = r.get('inds') or []
    detail = [
        '<div class="row"><span>الاختراق</span><span>قمة 20 جلسة اتكسرت في %s (منذ %d جلسة)</span></div>'
        % (esc(r.get('breakout_day')), int(r.get('sessions_since') or 0)),
        '<div class="row"><span>السيولة</span><span>%s مليون جنيه في الجلسة</span></div>' % esc(r.get('turnover')),
        '<div class="row"><span>المؤشرات</span><span>%d مؤكد من الـ20</span></div>' % len(inds),
        '<ul>%s</ul>' % ''.join('<li>%s</li>' % esc(x) for x in inds),
        '<div class="row"><span>المخاطرة/الربح</span><span>%s</span></div>' % esc(r.get('rr')),
    ]
    return """
<article class="card">
  <div class="top">
    <div class="nm">%s<div class="tkw"><span class="tk">%s</span><span class="nmx">%s</span></div></div>
    <span class="badge %s">%s</span>
  </div>
  <div class="levels">
    <div class="lv entry"><div class="k">الدخول</div><div class="v">%s</div><div class="p">%s</div></div>
    <div class="lv stop"><div class="k">الوقف</div><div class="v">%s</div><div class="p">−%s%%</div></div>
    <div class="lv target"><div class="k">الهدف</div><div class="v">%s</div><div class="p">+%s%%</div></div>
  </div>
  <div class="hit">نسبة نجاح القاعدة <b>38%%</b> · اختراق أعلى 20 جلسة</div>
  <div class="why">%s</div>
  <button class="more">التفاصيل</button>
  <div class="det">%s</div>
</article>""" % (lg, esc(r['t']), esc(r.get('nm') or ''), cls, esc(verdict),
                 esc(r.get('entry')), esc(entry_note),
                 esc(r.get('stop')), esc(stop_pct),
                 esc(r.get('target')), esc(tgt_pct),
                 why_line(r), ''.join(detail))


def why_line(r):
    n = len(r.get('inds') or [])
    parts = []
    parts.append('اختراق جديد في %s' % esc(r.get('breakout_day')))
    parts.append('%d مؤشر مؤكد' % n)
    parts.append('سيولة %s مليون' % esc(r.get('turnover')))
    if r.get('verdict') == 'استنى':
        parts.append('الوقف بعيد %s%%' % esc(r.get('stop_pct')))
    return ' · '.join(parts)


def scope_css(css, scope='.fvRoot'):
    """Prefix every rule with the scope so the fragment can live inside index.html."""
    out = []
    for block in css.split('}'):
        if not block.strip():
            continue
        sel, _, body = block.partition('{')
        sels = [s.strip() for s in sel.split(',') if s.strip()]
        if not sels:
            continue
        out.append(', '.join((scope if s == ':root' else scope + ' ' + s) for s in sels) + '{' + body + '}')
    return '\n'.join(out)


def armed_from_session(doc):
    """The armed count comes from the session file, not from this page's own gates.

    The page used to print the number of stocks its six gates let through, under the same
    label the stage bar uses for the funnel's last stage. The two are different rules: on
    2026-12-24 the gates passed 2 (EFID, MMAT) while the funnel's trigger stage armed 1
    (SUGR). The session file records the funnel's armed set with names, so that is the
    number the hero shows; the gate count stays visible as its own chip.
    """
    try:
        rec = json.load(open(doc['asof'] + '.json', encoding='utf-8'))
    except Exception:
        return None
    rows = rec.get('stocks') or []
    if not rows:
        return None
    ticks = [r.get('ticker') for r in rows if r.get('funnel_stage') == 'armed' and r.get('ticker')]
    return {'count': len(ticks), 'tickers': ticks, 'basis': 'funnel_trigger_stage'}


def traded_from_session(doc):
    """«اتداولوا» is the session file's own traded count, stock by stock.

    final-verdict counted 228 through its panel; the session file records 279 rows with
    traded=true out of 299, and that is the only count that can be checked name by name.
    """
    try:
        rec = json.load(open(doc['asof'] + '.json', encoding='utf-8'))
    except Exception:
        return None, None
    t = rec.get('traded') or {}
    m = rec.get('market_universe') or {}
    return (t.get('count'), m.get('count'))


def build(doc, logos, out, extra_note=None, fragment=False):
    f = doc['funnel']
    passed = doc['passed']
    armed = armed_from_session(doc) or {'count': passed, 'tickers': [], 'basis': 'final_verdict'}
    armed_n = armed['count']
    rows = doc['rows'][:5]
    label = session_label(doc['asof'])
    traded_n, market_n = traded_from_session(doc)
    chips = [
        ('اتداولوا', traded_n if traded_n is not None else f['traded']),
        ('أسهم السوق', market_n if market_n is not None else f['panel']),
        ('اختراق جديد (آخر 3 جلسات)', f['breakout_fresh']),
        ('عدّوا السيولة بعد الاختراق', f['liquid']),
        ('معاهم مؤشر مؤكد', f['voted']),
        ('وقفهم معقول', f['stop_ok']), ('قرار اليوم: ادخل', passed),
    ]
    chip_html = ''.join('<span class="chip"><b>%d</b> %s</span>' % (v, esc(k)) for k, v in chips)
    if armed_n:
        lbl = 'سهم عدّى شروط الفلتر كلها (آخر مرحلة)'
        zero = ''
    else:
        lbl = 'مفيش سهم عدّى كل الشروط'
        if f['breakout_fresh'] == 0:
            why = 'مفيش سهم كسر قمة 20 جلسة في آخر 3 جلسات.'
        elif f['liquid'] == 0:
            why = ('%d سهم كسروا قمة 20 جلسة، ومحدش فيهم عدّى مليون جنيه سيولة.'
                   % f['breakout_fresh'])
        elif f['voted'] == 0:
            why = ('%d سهم كسروا قمة 20 جلسة وعدّوا السيولة، ومفيش واحد فيهم معاه مؤشر مؤكد '
                   'من الـ20. الاختراق لوحده مش كفاية.' % f['liquid'])
        else:
            why = ('%d سهم عدّوا أول 4 شروط، ووقفهم كله أوسع من 8%%. الدخول بوقف بعيد '
                   'مش دخول.' % f['voted'])
        zero = '<div class="whyzero">%s</div>' % why
    cards = ''.join(card_html(r, logos) for r in rows)
    excl = f.get('excluded_short_history') or 0
    excl_line = ('<p class="excl">%d سهم مستبعدين لعدم كفاية البيانات</p>' % excl) if excl else ''
    if not cards:
        cards = ('<div class="none">مفيش سهم على الشاشة. الشاشة بتعرض بس اللي '
                 'عدّوا الاختراق الجديد والسيولة والمؤشر المؤكد.</div>')
    note = ('<footer>القاعدة الرسمية: إغلاق فوق أعلى high في الـ20 جلسة السابقة · الاختراق '
            'لازم يكون في آخر 3 جلسات · سيولة الجلسة ≥ مليون جنيه · مؤشر مؤكد واحد على الأقل '
            'من الـ20 (نسبة نجاح ≥ 34%% و|t| ≥ 2) · الوقف ≤ 8%% من الدخول. '
            'نسبة نجاح القاعدة 38%% مقاسة على 24,096 إشارة. '
            'ده تقييم فني، مش توصية شراء أو بيع.</footer>')
    if extra_note:
        note = '<footer>%s</footer>' % extra_note
    inner = """<section class="hero">
    <div class="n%s">%d</div>
    <div class="lbl">%s</div>
    <div class="asof">جلسة %s</div>
    <div class="chain">%s</div>
    %s
  </section>
  <div class="cards">%s</div>
  %s
  %s""" % (' zero' if not armed_n else '', armed_n, lbl, esc(label),
             chip_html, zero, cards, excl_line, note)
    if fragment:
        # the fragment carries the session it was built from, so the completeness check can
        # read it out of the file instead of trusting that the builder ran
        body = ('<style>%s</style>\n<div class="fvRoot" data-session="%s">\n%s\n</div>'
                % (scope_css(CSS), esc(doc['asof']), inner))
        open(out, 'w', encoding='utf-8').write(body)
        return out
    body = """<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#f6f7f9">
<title>الرأي النهائي · %s</title>
<style>%s</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>الرأي النهائي</h1>
    <div class="sub">كام سهم المنصة شايفاهم، وبأي دخول ووقف وهدف — من غير ما تشتري سهم
    في القمة أو سهم مفيهوش سيولة ومفيش مؤشر بيقول إنه في صعود.</div>
  </header>
  %s
</div>
<script>%s</script>
</body>
</html>""" % (esc(label), CSS, inner, JS)
    open(out, 'w', encoding='utf-8').write(body)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--verdict', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--logos', default=None)
    ap.add_argument('--fragment', action='store_true')
    a = ap.parse_args()
    lp = a.logos or os.path.join(ROOT, 'logos_local.json')
    logos = json.load(open(lp, encoding='utf-8')) if os.path.exists(lp) else {}
    doc = json.load(open(a.verdict, encoding='utf-8'))
    out = build(doc, logos, a.out, fragment=a.fragment)
    print('wrote', out, '· passed', doc['passed'], '· rows', len(doc['rows'][:5]))


if __name__ == '__main__':
    main()
