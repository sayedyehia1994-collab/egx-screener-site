#!/usr/bin/env python3
"""Extend index_series.json with the EGX30 session that just closed.

The page draws the index line from this file, and the file had no producer: whoever built it
by hand left it on 22 December while every other layer moved on, so the chart fell a day behind
and nothing said so. This is the producer.

Source: Yahoo's ^CASE30 60-minute feed, the last bar's close per Cairo date. The daily feed
serves a single bar for this symbol, which is why the hourly one is used.

Append-only: a date already in the file is never rewritten, so the history stays exactly as it
was, including the four sessions that carry only one or two hourly bars and are marked thin.
Running twice on the same session writes nothing the second time.
"""
import argparse
import datetime
import json
import os
import sys
import urllib.request

SYMBOL = '^CASE30'
# both hosts are the same feed; one of them rate-limits (429) while the other answers, so a
# run tries them in turn instead of giving up on the first refusal
HOSTS = ('query1.finance.yahoo.com', 'query2.finance.yahoo.com')
# two ranges: the long one carries the whole window, the short one is what an append needs and
# is far less likely to be refused when the feed rate-limits the big payload
RANGES = ('730d', '1mo')
PATH = '/v8/finance/chart/%5ECASE30?range={r}&interval=60m&includePrePost=false'
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0 Safari/537.36')


def _tz():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo('Africa/Cairo')
    except Exception:
        return datetime.timezone(datetime.timedelta(hours=2))


def fetch():
    """The feed payload, or None.

    A refusal is not a reason to fail the run: the file stays as it is, the freshness check
    names it as the layer that is behind, and the page says so.
    """
    last = None
    for rng in RANGES:
        for host in HOSTS:
            url = 'https://' + host + PATH.replace('{r}', rng)
            try:
                req = urllib.request.Request(url, headers={'User-Agent': UA,
                                                           'Accept': 'application/json'})
                with urllib.request.urlopen(req, timeout=30) as r:
                    return json.loads(r.read().decode('utf-8'))
            except Exception as e:
                last = e
                print('index series: %s range=%s failed: %s' % (host, rng, e), file=sys.stderr)
    print('index series: WARNING the feed could not be read (%s); index_series.json is '
          'untouched and the freshness check will name it' % last)
    return None


def rows_from_feed(doc):
    """One row per Cairo date: first bar's open, the day's high and low, the last close."""
    res = (doc.get('chart') or {}).get('result') or []
    if not res:
        return {}
    r = res[0]
    ts = r.get('timestamp') or []
    q = ((r.get('indicators') or {}).get('quote') or [{}])[0]
    opens, highs, lows, closes = (q.get('open') or [], q.get('high') or [],
                                  q.get('low') or [], q.get('close') or [])
    tz = _tz()
    out = {}
    for i, t in enumerate(ts):
        c = closes[i] if i < len(closes) else None
        if c is None:
            continue
        d = datetime.datetime.fromtimestamp(t, tz).date().isoformat()
        row = out.get(d)
        if row is None:
            o = opens[i] if i < len(opens) else None
            h = highs[i] if i < len(highs) else None
            l = lows[i] if i < len(lows) else None
            row = {'d': d, 'o': round(o if o is not None else c, 1),
                   'h': round(h if h is not None else c, 1),
                   'l': round(l if l is not None else c, 1), 'c': round(c, 1),
                   'hb': 0, 'thin': False}
            out[d] = row
        h = highs[i] if i < len(highs) else None
        l = lows[i] if i < len(lows) else None
        if h is not None:
            row['h'] = round(max(row['h'], h), 1)
        if l is not None:
            row['l'] = round(min(row['l'], l), 1)
        row['c'] = round(c, 1)
        row['hb'] += 1
    for row in out.values():
        row['thin'] = row['hb'] <= 2
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--out', default=None, help='default: <root>/index_series.json')
    ap.add_argument('--session', default=None,
                    help='the session this run is for; reported, never invented')
    ap.add_argument('--feed-file', default=None,
                    help='read a saved feed payload instead of fetching (replay and tests)')
    a = ap.parse_args()

    path = a.out or os.path.join(a.root, 'index_series.json')
    try:
        with open(path, encoding='utf-8') as f:
            raw = f.read()
        doc = json.loads(raw)
    except Exception as e:
        raise SystemExit('index series: cannot read %s: %s' % (path, e))

    rows = doc.get('sessions') or []
    have = set(r.get('d') for r in rows)
    if a.feed_file:
        with open(a.feed_file, encoding='utf-8') as f:
            feed = rows_from_feed(json.load(f))
    else:
        payload = fetch()
        if payload is None:
            return 0
        feed = rows_from_feed(payload)
    if not feed:
        print('index series: the feed carried no bars; the file is untouched')
        return 0

    last = max(have) if have else None
    added = [feed[d] for d in sorted(feed) if d not in have]
    if not added:
        print('index series: nothing to add, the file already reaches %s (feed reaches %s)'
              % (last, max(feed)))
        return 0

    rows.extend(added)
    rows.sort(key=lambda r: r['d'])
    doc['sessions'] = rows
    doc['window'] = {'from': (doc.get('window') or {}).get('from') or rows[0]['d'],
                     'to': rows[-1]['d'], 'sessions': len(rows)}
    doc['thin_sessions'] = [r['d'] for r in rows if r.get('thin')]

    out = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
    if out == raw:
        print('index series: unchanged')
        return 0
    with open(path, 'w', encoding='utf-8') as f:
        f.write(out)

    print('index series: added %d session(s) %s..%s; the file now reaches %s over %d sessions'
          % (len(added), added[0]['d'], added[-1]['d'], rows[-1]['d'], len(rows)))
    for r in added:
        print('  %s o %.1f h %.1f l %.1f c %.1f bars %d%s'
              % (r['d'], r['o'], r['h'], r['l'], r['c'], r['hb'],
                 ' (thin)' if r['thin'] else ''))
    if a.session and a.session not in have and a.session not in feed:
        print('index series: WARNING the feed carries no bar for %s yet; the file stops at %s'
              % (a.session, rows[-1]['d']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
