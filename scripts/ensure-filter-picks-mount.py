#!/usr/bin/env python3
"""Keep the filter-consensus mount on the two pages that carry it.

screener.html and index.html are hand-maintained, and more than one agent edits them. An edit
made from a copy taken before the mount existed silently drops the lines that load
filter-picks.js, and the ranked filter list disappears from the live page. This puts them back
when they are missing and changes nothing else. Run by
.github/workflows/filter-picks-guard.yml after every push.
"""
import os, sys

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


def main():
    for spec in PAGES:
        path = os.path.join(ROOT, spec['page'])
        if not os.path.exists(path):
            print('%s: missing, skipped' % spec['page'])
            continue
        html = open(path, encoding='utf-8').read()
        if spec['marker'] in html and 'filter-picks.js' in html:
            print('%s: mount present, nothing to do' % spec['page'])
            continue
        if html.count(spec['anchor']) != 1 or html.count('</body>') != 1:
            print('%s: WARNING anchors moved (anchor %d, </body> %d) - not touched; a human has to '
                  'place the mount' % (spec['page'], html.count(spec['anchor']), html.count('</body>')))
            continue
        html = html.replace(spec['anchor'], spec['div'] + spec['anchor'], 1)
        html = html.replace('</body>', spec['load'] + '</body>', 1)
        open(path, 'w', encoding='utf-8').write(html)
        print('%s: mount restored' % spec['page'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
