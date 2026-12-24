/* شريط حالة واحد فوق كل الصفحات.
   السؤال اللي بيجاوب عليه: البيانات اللي قدامي دلوقتي هي بتاعة جلسة النهاردة، ولا فيه تاب
   واقف على جلسة أقدم؟ الشريط أخضر لما كل الملفات اللي بتقراها التابات تكون على جلسة
   status.json نفسها، وأحمر لما أي واحد منها يكون أقدم — ومكتوب اسمه وجلسته.

   قراءة بس: ما بيحسبش رقم وما بيلمسش أي ملف. */
(function () {
  var FILES = [
    { tab: 'الخطط',    file: 'plans.json',            key: 'asof' },
    { tab: 'القرار',   file: 'decision-v2.json',      key: 'asof' },
    { tab: 'الشارت',   file: 'chart-data-index.json', key: 'asof' },
    { tab: 'الفلاتر',  file: 'filters-shortlist.json', key: 'asof' },
    { tab: 'المستويات', file: 'levels.json',           key: 'asof' },
    { tab: 'التوقع',   file: 'probability.json',      key: 'asof' },
    { tab: 'المؤشرات', file: 'mcdx.json',             key: 'last_bar' }
  ];
  var GREEN = '#0f6b2e', RED = '#a51b12', GREY = '#4d5766';

  function day(x) {
    var s = String(x || '');
    return s.length >= 10 ? s.slice(8, 10) + '/' + s.slice(5, 7) : null;
  }
  function load(u) {
    return fetch(u, { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .catch(function () { return null; });
  }
  function mount() {
    if (document.getElementById('egxStatusBar')) return document.getElementById('egxStatusBar');
    var bar = document.createElement('div');
    bar.id = 'egxStatusBar';
    bar.setAttribute('dir', 'rtl');
    bar.setAttribute('role', 'status');
    bar.style.cssText = [
      'position:fixed', 'top:0', 'right:0', 'left:0', 'z-index:2147483000',
      'font:700 12.5px/1.7 system-ui,-apple-system,"Segoe UI",Tahoma,Arial,sans-serif',
      'padding:5px 14px', 'text-align:center', 'color:#fff', 'background:' + GREY,
      'box-shadow:0 1px 4px rgba(0,0,0,.22)', 'letter-spacing:.1px'
    ].join(';');
    bar.textContent = 'بنقرا حالة الجلسة…';
    (document.body || document.documentElement).appendChild(bar);
    return bar;
  }
  function pushContent(bar) {
    var h = bar.offsetHeight || 0;
    if (!h) return;
    var cur = parseFloat(getComputedStyle(document.body).paddingTop) || 0;
    if (cur < h) document.body.style.paddingTop = (h + 2) + 'px';
  }
  function run() {
    var bar = mount();
    pushContent(bar);
    load('status.json').then(function (st) {
      var session = st && st.session ? String(st.session).slice(0, 10) : null;
      var sday = day(session);
      return Promise.all(FILES.map(function (f) {
        return load(f.file).then(function (j) {
          var v = j ? j[f.key] : null;
          return { tab: f.tab, file: f.file, asof: v ? String(v).slice(0, 10) : null };
        });
      })).then(function (rows) {
        if (!session) {
          bar.style.background = GREY;
          bar.textContent = 'جلسة البيانات: مش معروفة — status.json مش مقروء';
          return;
        }
        var behind = rows.filter(function (r) { return !r.asof || r.asof < session; });
        if (!behind.length) {
          bar.style.background = GREEN;
          bar.textContent = 'جلسة البيانات: ' + sday + ' — كل التابات متسقة';
          bar.title = rows.map(function (r) { return r.tab + ': ' + (r.asof || '—'); }).join(' · ');
          return;
        }
        bar.style.background = RED;
        bar.textContent = 'تابات واقفة: ' + behind.map(function (r) {
          return r.tab + ' (' + (r.asof ? day(r.asof) : 'مفيش') + ')';
        }).join(' · ') + ' — والباقي على ' + sday;
        bar.title = rows.map(function (r) { return r.tab + ': ' + (r.asof || '—'); }).join(' · ');
      });
    }).catch(function () {
      bar.style.background = GREY;
      bar.textContent = 'جلسة البيانات: مش معروفة';
    });
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', run);
  } else {
    run();
  }
  window.addEventListener('resize', function () {
    var b = document.getElementById('egxStatusBar');
    if (b) pushContent(b);
  });
})();
