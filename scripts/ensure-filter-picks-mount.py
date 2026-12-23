#!/usr/bin/env python3
"""Keep the filter-consensus mount on screener.html.

screener.html is hand-maintained, and more than one agent edits it. An edit made from a copy
taken before the mount existed silently drops the three lines that load filter-picks.js, and the
ranked filter list disappears from the live page. This puts them back when they are missing and
changes nothing else. Run by .github/workflows/filter-picks-guard.yml after every push.
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, 'screener.html')
ANCHOR = '<div class="preset" id="presetCard">'
DIV = ('<!-- filter-consensus section (filter-picks.js). Keep these three lines: the ranked filter\n'
       '     list and the handoff into the indicators tab are mounted from here. -->\n'
       '<div id="fpFilter"></div>\n')
LOAD = ('<script src="./filter-picks.js"></script>\n'
        '<script>try{FILTER_PICKS.mount(document.getElementById(\'fpFilter\'),'
        '{mode:\'screener\',title:\'أقوى الأسهم بإجماع الفلاتر\'});}catch(e){}</script>\n')


def main():
    if not os.path.exists(PAGE):
        sys.exit('screener.html is missing')
    html = open(PAGE, encoding='utf-8').read()
    if 'id="fpFilter"' in html and 'filter-picks.js' in html:
        print('mount present, nothing to do')
        return 0
    if html.count(ANCHOR) != 1 or html.count('</body>') != 1:
        print('WARNING: anchors moved (presetCard %d, </body> %d) - page not touched; '
              'a human has to place the mount' % (html.count(ANCHOR), html.count('</body>')))
        return 0
    html = html.replace(ANCHOR, DIV + ANCHOR, 1)
    html = html.replace('</body>', LOAD + '</body>', 1)
    open(PAGE, 'w', encoding='utf-8').write(html)
    print('mount restored')
    return 0


if __name__ == '__main__':
    sys.exit(main())
