#!/usr/bin/env python3
"""fetchpine.py - pull each waiting row's Pine source from TradingView.

Two plain GETs per row, no auth and no cookie: the script page carries the public id in
script_id_part":"PUB;<hex>", and pine-facade returns the source for version 1 with
no_4h_data=true. Everything is cached per row so a re-run costs nothing.

usage: python3 fetchpine.py <first> <last>
"""
import json, os, re, subprocess, sys, time

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0 Safari/537.36')
ROOT = '/workspace/work/pine'
PAGE = os.path.join(ROOT, 'page')
os.makedirs(PAGE, exist_ok=True)


def sh(args):
    return subprocess.run(args, capture_output=True, text=True).stdout


def order_key(r):
    n = (r['name'] or '').lower()
    for k, w in (('breakout', 0), ('range expansion', 1), ('expansion', 2), ('squeeze', 3)):
        if k in n:
            return w
    return 9


def main():
    first, last = int(sys.argv[1]), int(sys.argv[2])
    cat = json.load(open('/workspace/work/out2/indicators.json'))['catalogue']
    rows = [r for r in cat['rows'] if r['state'] == 'waiting' and r.get('verdict') == 'daily']
    rows.sort(key=lambda r: (order_key(r), r['n']))
    rows = rows[first:last]
    for r in rows:
        rid = r['id']
        meta = os.path.join(ROOT, rid + '.json')
        if os.path.exists(meta):
            continue
        page = os.path.join(PAGE, rid + '.html')
        if not (os.path.exists(page) and os.path.getsize(page) > 10000):
            sh(['curl', '-sL', '--max-time', '40', '-A', UA, r['href'], '-o', page])
        h = open(page, encoding='utf-8', errors='replace').read() if os.path.exists(page) else ''
        ids = re.findall(r'script_id_part":"(PUB;[^"]*)"', h)
        info = {'n': r['n'], 'id': rid, 'name': r['name'], 'pub': None, 'access': None, 'len': 0}
        if ids:
            pub = ids[0]
            info['pub'] = pub
            url = ('https://pine-facade.tradingview.com/pine-facade/get/%s/1?no_4h_data=true'
                   % pub.replace(';', '%3B'))
            raw = sh(['curl', '-s', '--max-time', '40', '-A', 'Mozilla/5.0', url])
            try:
                d = json.loads(raw)
            except Exception:
                d = {}
            src = d.get('source') or ''
            info['access'] = d.get('scriptAccess') or d.get('script_access') or ('none' if not d else 'unknown')
            if src:
                open(os.path.join(ROOT, rid + '.pine'), 'w').write(src)
                info['len'] = len(src)
        json.dump(info, open(meta, 'w'))
        print('%-10s %-8s %s' % (rid, info['access'], (r['name'] or '')[:44]), flush=True)
        time.sleep(0.2)


if __name__ == '__main__':
    main()
