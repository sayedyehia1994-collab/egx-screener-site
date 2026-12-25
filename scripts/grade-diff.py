#!/usr/bin/env python3
"""grade-diff.py - old measurement against new, item by item, for the re-measure report.

Reads the two indicator catalogues and the two pattern files (the committed ones and the
ones the re-measure just wrote) and prints, per item: the sample it rests on before and
after, the excess return and t after 5 sessions, the grade each file implies under the
rule in scripts/MEASURE.md §7, and whether the item crossed the |t| = 2 line or changed
band. Nothing here decides a grade; it only reads the rule that is already written.

  python3 scripts/grade-diff.py --old-indicators /tmp/old/indicators.json \
      --new-indicators indicators.json --old-patterns /tmp/old/patterns.json \
      --new-patterns patterns.json --md build/re-measure.md --json-out build/re-measure.json
"""
import argparse
import json
import os


def grade(t5, ex5):
    if t5 is None or ex5 is None:
        return 'مش مقاس'
    if abs(float(t5)) < 2:
        return 'مش مقاس'
    v = float(ex5)
    if v >= 1.00:
        return 'ممتاز'
    if v >= 0.60:
        return 'جيد جدًا'
    if v >= 0.40:
        return 'جيد'
    if v >= 0.20:
        return 'مقبول'
    return 'مرفوض'


def ind_rows(doc):
    out = {}
    for r in doc.get('indicators') or []:
        s = r.get('stats') or {}
        out[r.get('id')] = {'name': r.get('name'), 'n': s.get('events'),
                            'ex5': s.get('ex5'), 't5': s.get('t5'),
                            'ex20': s.get('ex20'), 't20': s.get('t20')}
    return out


def pat_rows(doc):
    out = {}
    for r in doc.get('rows') or []:
        out[r.get('rid')] = {'name': r.get('name_ar') or r.get('label'), 'n': r.get('n'),
                             'ex5': r.get('ex5'), 't5': r.get('t5'),
                             'ex20': r.get('ex20'), 't20': r.get('t20'),
                             'verdict': r.get('verdict')}
    return out


def diff(old, new, key_name):
    rows = []
    for k in sorted(set(old) | set(new), key=lambda x: str(x)):
        o, n = old.get(k) or {}, new.get(k) or {}
        og, ng = grade(o.get('t5'), o.get('ex5')), grade(n.get('t5'), n.get('ex5'))
        crossed = (o.get('t5') is not None and n.get('t5') is not None
                   and (abs(float(o['t5'])) >= 2) != (abs(float(n['t5'])) >= 2))
        rows.append({key_name: k, 'name': n.get('name') or o.get('name'),
                     'n_before': o.get('n'), 'n_after': n.get('n'),
                     'ex5_before': o.get('ex5'), 'ex5_after': n.get('ex5'),
                     't5_before': o.get('t5'), 't5_after': n.get('t5'),
                     'grade_before': og, 'grade_after': ng,
                     'grade_changed': og != ng, 'crossed_t2': crossed})
    return rows


def fmt(v, dp=2):
    if v is None:
        return '—'
    return ('%.' + str(dp) + 'f') % float(v)


def table(rows, label, out, key_name='id'):
    changed = [r for r in rows if r['grade_changed']]
    crossed = [r for r in rows if r['crossed_t2']]
    out.append('### %s' % label)
    out.append('')
    out.append('%d بند · %d غيّر التقدير · %d عدّى خط |t| = 2' % (len(rows), len(changed), len(crossed)))
    out.append('')
    out.append('| البند | n قبل | n بعد | ex5 قبل | ex5 بعد | t5 قبل | t5 بعد | التقدير قبل | التقدير بعد |')
    out.append('| --- | --- | --- | --- | --- | --- | --- | --- | --- |')
    for r in rows:
        mark = ' **' if r['grade_changed'] else ''
        out.append('| %s%s | %s | %s | %s | %s | %s | %s | %s | %s%s |' % (
            r.get('name') or r.get(key_name) or '',
            mark, fmt(r['n_before'], 0), fmt(r['n_after'], 0),
            fmt(r['ex5_before']), fmt(r['ex5_after']),
            fmt(r['t5_before']), fmt(r['t5_after']),
            r['grade_before'], r['grade_after'], mark))
    out.append('')
    return {'rows': len(rows), 'grade_changed': len(changed), 'crossed_t2': len(crossed)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--old-indicators', required=True)
    ap.add_argument('--new-indicators', required=True)
    ap.add_argument('--old-patterns', default='')
    ap.add_argument('--new-patterns', default='')
    ap.add_argument('--md', default='build/re-measure.md')
    ap.add_argument('--json-out', default='build/re-measure.json')
    a = ap.parse_args(argv)

    oi = ind_rows(json.load(open(a.old_indicators, encoding='utf-8')))
    ni = ind_rows(json.load(open(a.new_indicators, encoding='utf-8')))
    rows_i = diff(oi, ni, 'id')
    rows_p = []
    if a.old_patterns and a.new_patterns:
        rows_p = diff(pat_rows(json.load(open(a.old_patterns, encoding='utf-8'))),
                      pat_rows(json.load(open(a.new_patterns, encoding='utf-8'))), 'rid')

    out = ['# إعادة القياس بعد أرشيف جديد', '',
           'التقدير من نفس القاعدة المكتوبة في `scripts/MEASURE.md` §7: |t5| < 2 ← «مش مقاس»، '
           'وبعد كده بالشرائح على ex5. ** بجانب البند معناه إن التقدير اتغيّر.', '']
    si = table(rows_i, 'المؤشرات (33)', out, 'id')
    sp = table(rows_p, 'البترنز (91)', out, 'rid') if rows_p else None
    os.makedirs('build', exist_ok=True) if a.md.startswith('build/') else None
    open(a.md, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    json.dump({'indicators': rows_i, 'patterns': rows_p,
               'summary': {'indicators': si, 'patterns': sp}},
              open(a.json_out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('indicators: %d rows, %d changed grade, %d crossed |t|=2'
          % (si['rows'], si['grade_changed'], si['crossed_t2']))
    if sp:
        print('patterns: %d rows, %d changed grade, %d crossed |t|=2'
              % (sp['rows'], sp['grade_changed'], sp['crossed_t2']))
    print('wrote %s and %s' % (a.md, a.json_out))


if __name__ == '__main__':
    main()
