#!/usr/bin/env python3
"""Record a step that fell back to the previous session's file.

Three steps keep the previous file when their source does not answer (history, screener
tape, funnel). Until now the run stayed green and status.json said nothing, so a file on an
older session was only visible by opening it. This writes one entry per fallback into a log
that the status step turns into status.json warnings; the page shows them.

It changes no number: it only names the step, the file and the session the file is on.
"""
import argparse, datetime, json, os


def session_of(path):
    try:
        d = json.load(open(path, encoding='utf-8'))
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    for k in ('asof', 'session', 'charts_asof', 'last_session'):
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()[:10]
    p = d.get('panel')
    if isinstance(p, dict) and p.get('last_session'):
        return str(p['last_session'])[:10]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--step', required=True)
    ap.add_argument('--file', required=True)
    ap.add_argument('--label', default=None, help='Arabic name of the step for the page')
    ap.add_argument('--log', default='/tmp/fallbacks.json')
    a = ap.parse_args()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    sess = session_of(a.file)
    entry = {'step': a.step, 'label': a.label or a.step, 'file': a.file,
             'session': sess, 'at': now}
    rows = []
    if os.path.exists(a.log):
        try:
            rows = json.load(open(a.log, encoding='utf-8'))
            if not isinstance(rows, list):
                rows = []
        except Exception:
            rows = []
    rows.append(entry)
    json.dump(rows, open(a.log, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('fallback: %s kept %s on session %s' % (entry['label'], a.file, sess or 'unknown'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
