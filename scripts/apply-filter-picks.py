#!/usr/bin/env python3
"""Mount the filter-consensus module on the two pages.

One-off: adds a mount point and the loader for filter-picks.js on screener.html (فلترة الأسهم)
and on index.html (#/ind). It inserts only those lines and touches nothing else, and it is
idempotent: a page that already carries the mount point is left alone.

Anchors (each must appear exactly once, or the run fails without writing anything):
  screener.html : before <div class="preset" id="presetCard">
  index.html    : before <div class="indbox" id="indBox"></div> (top of the indicators tab)
Both get their loader immediately before </body>.
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCR_DIV = '<div id="fpFilter"></div>\n'
SCR_ANCHOR = '<div class="preset" id="presetCard">'
SCR_LOAD = (
    '<script src="./filter-picks.js"></script>\n'
    '<script>try{FILTER_PICKS.mount(document.getElementById(\'fpFilter\'),'
    '{mode:\'screener\',title:\'أقوى الأسهم بإجماع الفلاتر\'});}catch(e){}</script>\n'
)
IND_DIV = '<div id="fpInd"></div>\n'
IND_ANCHOR = '<div class="indbox" id="indBox"></div>'
IND_LOAD = (
    '<script src="./filter-picks.js"></script>\n'
    '<script>try{FILTER_PICKS.mount(document.getElementById(\'fpInd\'),'
    '{mode:\'indicators\',title:\'المرشحون من الفلاتر — ورأي المؤشرات فيهم\'});}catch(e){}</script>\n'
)


def patch(name, div, anchor, loader, marker):
    path = os.path.join(ROOT, name)
    with open(path, encoding='utf-8') as f:
        html = f.read()
    if marker in html:
        print('%-14s already carries the mount point, left alone' % name)
        return False
    if html.count(anchor) != 1:
        sys.exit('%s: anchor appears %d times, expected 1' % (name, html.count(anchor)))
    if html.count('</body>') != 1:
        sys.exit('%s: </body> appears %d times, expected 1' % (name, html.count('</body>')))
    if 'filter-picks.js' in html:
        sys.exit('%s: already loads filter-picks.js but has no mount point' % name)
    html = html.replace(anchor, div + anchor, 1)
    html = html.replace('</body>', loader + '</body>', 1)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(html)
    print('%-14s patched' % name)
    return True


def main():
    if not os.path.exists(os.path.join(ROOT, 'filter-picks.js')):
        sys.exit('filter-picks.js is missing from the repository root')
    a = patch('screener.html', SCR_DIV, SCR_ANCHOR, SCR_LOAD, 'id="fpFilter"')
    b = patch('index.html', IND_DIV, IND_ANCHOR, IND_LOAD, 'id="fpInd"')
    print('done: %d file(s) changed' % (int(a) + int(b)))


if __name__ == '__main__':
    main()
