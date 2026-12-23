#!/usr/bin/env python3
"""Keep the filter-consensus mount on the two pages that carry it.

screener.html and index.html are hand-maintained, and more than one agent edits them. An edit
made from a copy taken before the mount existed silently drops the lines that load
filter-picks.js, and the ranked filter list disappears from the live page. This puts them back
when they are missing and changes nothing else.

Safety rule: the page is read, patched in memory, then read again immediately before the write.
If the file changed in between, nothing is written and the run fails, because pushing a page
read before someone else's commit is the same fault this guard exists to repair.
"""
import hashlib, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PAGES = [
    {
        'page': 'screener.html',
        'marker': 'id="fpFilter"',
        'anchor': '<div class="preset" id="presetCard">',
        'div': ('<!-- filter-consensus section (filter-picks.js). Keep these three lines: the ranked\n'
                '     filter list and the handoff into the indicators tab are mounted from here. -->\n'
                '<div id="fpFilter"></div>\n'),
        'load': ('<script src="./filter-picks.js"></script>\n'
                 '<script>try{FILTER_PICKS.mount(document.getElementById(\'fpFilter\'),'
                 '{mode:\'screener\',title:\'أقوى الأسهم بإجماع الفلاتر\'});}catch(e){}</script>\n'),
    },
    {
        'page': 'index.html',
        'marker': 'id="fpTop"',
        'anchor': '<div class="top10" id="top10"></div>',
        'div': ('<!-- «المنصة بتقول إيه» — the one screen: filters and indicators side by side\n'
                '     (filter-picks.js). Keep these three lines: the section is mounted from here. -->\n'
                '<div id="fpTop"></div>\n'),
        'load': ('<script src="./filter-picks.js"></script>\n'
                 '<script>try{FILTER_PICKS.mountOverview(document.getElementById(\'fpTop\'),'
                 '{title:\'المنصة بتقول إيه\'});}catch(e){}</script>\n'),
    },
    {
        'page': 'index.html',
        'marker': 'id="fpInd"',
        'anchor': '<div class="indbox" id="indBox"></div>',
        'div': ('<!-- filter-consensus section (filter-picks.js). Keep these three lines: the ranked\n'
                '     filter list and the handoff into the indicators tab are mounted from here. -->\n'
                '<div id="fpInd"></div>\n'),
        'load': ('<script src="./filter-picks.js"></script>\n'
                 '<script>try{FILTER_PICKS.mount(document.getElementById(\'fpInd\'),'
                 '{mode:\'indicators\',title:\'المرشحون من الفلاتر — ورأي المؤشرات فيهم\'});}catch(e){}</script>\n'),
    },
]


def read_bytes(path):
    with open(path, 'rb') as f:
        data = f.read()
    return data, hashlib.sha256(data).hexdigest()


def main():
    rc = 0
    for spec in PAGES:
        path = os.path.join(ROOT, spec['page'])
        if not os.path.exists(path):
            print('%s: missing, skipped' % spec['page'])
            continue
        raw, before = read_bytes(path)
        html = raw.decode('utf-8')
        if spec['marker'] in html and 'filter-picks.js' in html:
            print('%s: mount present, nothing to do' % spec['page'])
            continue
        if html.count(spec['anchor']) != 1 or html.count('</body>') != 1:
            print('%s: WARNING anchors moved (anchor %d, </body> %d) - not touched; a human has to '
                  'place the mount' % (spec['page'], html.count(spec['anchor']), html.count('</body>')))
            continue
        html = html.replace(spec['anchor'], spec['div'] + spec['anchor'], 1)
        html = html.replace('</body>', spec['load'] + '</body>', 1)
        _, now = read_bytes(path)
        if now != before:
            print('%s: ABORT - the file changed while it was being patched (%s -> %s); nothing written. '
                  'A newer commit owns this page; the guard will run again on it.'
                  % (spec['page'], before[:12], now[:12]), file=sys.stderr)
            rc = 1
            continue
        with open(path, 'wb') as f:
            f.write(html.encode('utf-8'))
        print('%s: mount restored' % spec['page'])
    return rc


if __name__ == '__main__':
    sys.exit(main())
