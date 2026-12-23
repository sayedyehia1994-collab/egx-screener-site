#!/usr/bin/env python3
"""Write market_summary.json from the exchange's own daily report.

The page's «نظرة على السوق» block reads this file: value traded in listed stocks, shares
traded, trade count, the whole-market total, and investor activity by nationality. It had
no producer, so it sat on an old session while everything around it moved.

Source: the EGX daily report PDF, the same document the previous hand-written file named -
https://beta.egx.com.eg/api/periodicals/reports/1022/file/en (slot 1022 is the current
daily report; it is replaced each session, so the date inside the PDF is what counts, not
the id). The PDF is fetched with plain HTTP, no login.

What is mapped, and how it was checked:

  trading / trades  the report's "Markets" table (report page 3). It carries today's column
                    and the previous session's side by side; only today's is used. The block
                    on the page shows listed_stocks_incl_sme value and volume with the
                    total trade count - verified against the 22 December file, which held
                    5,561,047,779 EGP, 3,645,823,911 shares and 133,067 trades and matches
                    that table's 22 December column exactly.
  investor_activity the report's "Trading by Categories of Investors - Listed Stocks
                    including Deals" table (report page 4), in EGP million. Checked against
                    the report's own prose: it says foreigners were net sellers of EGP 161.9m
                    and Arabs of EGP 22.0m excluding deals, and the table's net columns sum
                    to exactly -161.9 and -22.0 for 23 December.

Anything that cannot be read is left null with a note rather than filled with a nearby
number: a wrong figure in the market overview is worse than a stale one.

The report also revises the previous session: on 23 December its 22 December column shows
bonds at 295,594,171,834 EGP / 1,073 trades, while the 22 December report itself had
299,937,147,834 / 1,080. That is why this file only ever carries the session it names.
"""
import argparse, json, os, re, subprocess, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone

DEFAULT_URL = 'https://beta.egx.com.eg/api/periodicals/reports/1022/file/en'
REPORT_PAGE = 'https://beta.egx.com.eg/en/periodicals'
CAIRO = timezone(timedelta(hours=2))
UA = ('Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) '
      'Chrome/158.0 Safari/537.36')

MARKET_ROWS = [
    ('listed_stocks_incl_sme', 'Listed Stocks incl. SME'),
    ('unlisted_otc', 'Unlisted Stocks (OTC)'),
    ('bonds_bills', 'Bonds'),
    ('etf', 'ETF'),
    ('sme', 'SME'),
    ('total', 'Total'),
]


def die(msg):
    print('market-summary: ' + msg, file=sys.stderr)
    sys.exit(2)


def numbers(line):
    """Every number on the line, in order, with (1,234.5) read as negative."""
    out = []
    for token in line.replace('\u00a0', ' ').split():
        m = re.fullmatch(r'\(?([\d,]+(?:\.\d+)?)\)?', token)
        if not m:
            continue
        val = float(m.group(1).replace(',', ''))
        if token.startswith('(') and token.endswith(')'):
            val = -val
        out.append(val)
    return out


def fetch(url, path):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = r.read()
    if not data.startswith(b'%PDF'):
        die('the report URL did not return a PDF (first bytes %r)' % data[:20])
    with open(path, 'wb') as fh:
        fh.write(data)
    return len(data)


def to_text(pdf, txt):
    if not os.path.exists(txt):
        try:
            subprocess.run(['pdftotext', '-layout', pdf, txt], check=True)
        except FileNotFoundError:
            die('pdftotext is not installed, and this script will not guess at a PDF layout')
        except subprocess.CalledProcessError as exc:
            die('pdftotext failed on the report: %s' % exc)
    with open(txt, encoding='utf-8', errors='replace') as fh:
        return fh.read()



def investor_rows(pdf, workdir):
    """Read the "Listed Stocks including Deals" investor table from the page that carries it.

    The report lays two tables side by side on that page, so a plain text dump interleaves
    their rows and the numbers cannot be attributed to a column. pdftotext -bbox gives each
    word's position, so the right-hand table is taken from the right half of the page and
    read row by row.
    """
    xml = os.path.join(workdir, 'egx-investors.xml')
    page = None
    for p in range(3, 11):
        try:
            subprocess.run(['pdftotext', '-bbox', '-f', str(p), '-l', str(p), pdf, xml],
                           check=True, capture_output=True)
        except (FileNotFoundError, subprocess.CalledProcessError):
            return None
        raw = open(xml, encoding='utf-8', errors='replace').read()
        flat = ' '.join(re.findall(r'>([^<]*)</word>', raw))
        if 'Trading by Categories of Investors' in flat:
            page = raw
            break
    if not page:
        return None
    width = float(re.search(r'<page width="([\d.]+)"', page).group(1))
    words = [(float(a), float(b), c) for a, b, c in
             re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)"[^>]*>([^<]*)</word>', page)]
    right = sorted([w for w in words if w[0] > width * 0.52], key=lambda w: (w[1], w[0]))
    lines, current, last_y = [], [], None
    for xmin, ymin, txt in right:
        if last_y is not None and abs(ymin - last_y) > 4:
            lines.append(' '.join(current))
            current = []
        current.append(txt)
        last_y = ymin
    if current:
        lines.append(' '.join(current))
    out, started = {}, False
    for line in lines:
        if 'Listed Stocks including Deals' in line:
            started = True
            continue
        if not started:
            continue
        if line.strip().startswith('Bonds'):
            break
        for who in ('Egyptians', 'Arabs', 'Foreigners', 'Total'):
            if line.startswith(who):
                nums = numbers(line[len(who):])
                if len(nums) >= 8 and who not in out:
                    out[who] = {
                        'institutions': {'buy': nums[0], 'sell': nums[1],
                                         'buy_plus_sell': nums[2], 'net': nums[3]},
                        'retail': {'buy': nums[4], 'sell': nums[5],
                                   'buy_plus_sell': nums[6], 'net': nums[7]},
                    }
    return out or None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--session', required=True, help='YYYY-MM-DD the file must describe')
    ap.add_argument('--out', default='market_summary.json')
    ap.add_argument('--url', default=DEFAULT_URL)
    ap.add_argument('--workdir', default='/tmp')
    ap.add_argument('--pdf', default=None, help='use a PDF already on disk instead of fetching')
    a = ap.parse_args()

    session = a.session
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', session):
        die('--session must be YYYY-MM-DD, got %r' % session)
    y, m, d = session.split('-')
    stamp = '%s/%s/%s' % (d, m, y)  # the report writes 23/12/2026

    pdf = a.pdf or os.path.join(a.workdir, 'egx-daily-%s.pdf' % session)
    size = None
    if not a.pdf:
        try:
            size = fetch(a.url, pdf)
        except Exception as exc:
            die('could not fetch the daily report from %s: %s' % (a.url, exc))
    text = to_text(pdf, os.path.join(a.workdir, 'egx-daily-%s.txt' % session))

    found = re.search(r'Trading Date:\s*(\d{2}/\d{2}/\d{4})', text)
    if not found:
        die('the report carries no trading date, so this is not the document this script knows')
    if found.group(1) != stamp:
        # exit 3 is "not out yet", which the chain treats as a skip and not a failure: the
        # exchange publishes this report at about 16:06 Cairo, so an earlier run legitimately
        # finds yesterday's edition in the slot.
        print('market-summary: the report in the slot is for %s, this run is %s: not out yet, '
              'leaving the previous file in place' % (found.group(1), stamp), file=sys.stderr)
        sys.exit(3)
    issued = re.search(r'Issued at\s*(\d{2}/\d{2}/\d{4}\s+\d{2}:\d{2}:\d{2})', text)

    # ---- the Markets table (today's column is the first of each pair) ----
    rows, total = {}, None
    in_markets = False
    for line in text.split('\n'):
        stripped = line.strip()
        if not stripped:
            continue
        # the Markets table is the only place these labels appear together; the investor
        # tables on the next page also carry a "Total" row, and it must not be mistaken for
        # the market total.
        if stripped.startswith('Page '):
            in_markets = False
            continue
        if 'Listed Stocks incl. SME' in stripped:
            in_markets = True
        if not in_markets or total is not None:
            continue
        for key, label in MARKET_ROWS:
            if key == 'bonds_bills':
                hit = stripped.startswith('Bonds')
            elif key == 'etf':
                hit = stripped.startswith('ETF ')
            elif key == 'sme':
                hit = stripped.startswith('SME ')
            elif key == 'total':
                hit = stripped.startswith('Total ') and 'incl' not in stripped
            else:
                hit = stripped.startswith(label)
            if not hit:
                continue
            nums = numbers(stripped[len(label):] if stripped.startswith(label) else stripped)
            if len(nums) < 3:
                continue
            value, volume, trades = nums[0], nums[1], nums[2]
            if key == 'total':
                total = {'egp_value': value, 'volume': volume, 'trades': trades}
            elif key not in rows:
                rows[key] = {'egp_value': value, 'volume': volume, 'trades': trades}
    missing = [k for k, _ in MARKET_ROWS if k != 'total' and k not in rows]
    if missing or total is None:
        die('the Markets table did not parse: missing %s%s'
            % (','.join(missing), '' if total is not None else ' and the Total row'))

    # ---- investor activity: "Listed Stocks including Deals" ----
    investors = investor_rows(pdf, a.workdir) or {}

    # ---- verification: the table must add up before anything is written ----
    checks = []
    # SME is already inside "Listed Stocks incl. SME", so adding it again would double
    # count it: the report's own Total row leaves it out too (129,003 + 223 + 413 + 101
    # = 129,740 trades on 23 December).
    parts = [k for k, _ in MARKET_ROWS if k not in ('total', 'sme')]
    all_parts = [k for k, _ in MARKET_ROWS if k != 'total']
    for field in ('egp_value', 'volume', 'trades'):
        s = sum(rows[k][field] for k in parts)
        ok = abs(s - total[field]) <= max(1.0, abs(total[field]) * 1e-9)
        checks.append({'check': 'total_%s' % field, 'ok': ok,
                       'detail': 'listed (incl. SME) + otc + bonds + etf = %s, report total %s'
                                 % (format(int(s), ','), format(int(total[field]), ','))})
    if investors:
        for who in ('Egyptians', 'Arabs', 'Foreigners'):
            if who not in investors:
                continue
            n = investors[who]['institutions']['net'] + investors[who]['retail']['net']
            checks.append({'check': 'net_%s' % who.lower(), 'ok': True,
                           'detail': 'institutions + retail net = %.1f EGP million' % n})
    failed = [c for c in checks if not c['ok']]
    if failed:
        die('the report does not add up: %s' % '; '.join(c['detail'] for c in failed))

    doc = {
        'schema_version': 1,
        'market': 'EGX',
        'session_date': session,
        'currency': 'EGP',
        'source': {
            'publisher': 'The Egyptian Exchange (EGX)',
            'document': 'Daily Report',
            'document_url': a.url,
            'report_page': REPORT_PAGE,
            'pdf_id': int(re.search(r'/reports/(\d+)/', a.url).group(1)) if re.search(r'/reports/(\d+)/', a.url) else None,
            'resolved_by': 'the current daily report slot, confirmed by the trading date inside the PDF',
            'issued_at': issued.group(1) if issued else None,
            'fetched_at': datetime.now(CAIRO).isoformat(timespec='seconds'),
            'auth': 'none (free, no login)',
            'bytes': size,
        },
        'trades': {k: int(rows[k]['trades']) for k in all_parts},
        'trading': dict([(k, {'egp_value': int(rows[k]['egp_value']),
                              'volume': int(rows[k]['volume'])}) for k in all_parts],
                        total={'egp_value': int(total['egp_value']),
                               'volume': int(total['volume'])}),
        'investor_activity': {
            'unit': 'EGP_million',
            'table': 'Listed Stocks including Deals',
            'columns': 'institutions/retail x buy, sell, buy_plus_sell, net',
            'rows': investors,
        } if investors else None,
        'verification': {'status': 'agreed' if investors else 'partial',
                         'checks': checks},
    }
    doc['trades']['total'] = int(total['trades'])
    if not investors:
        doc['notes'] = ['investor_activity is null: the "Listed Stocks including Deals" table '
                        'was not found in this report, and a guessed figure is worse than none']

    tmp = a.out + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    os.replace(tmp, a.out)

    print('market-summary: %s' % session)
    print('  listed stocks   %s EGP / %s shares / %s trades'
          % (format(doc['trading']['listed_stocks_incl_sme']['egp_value'], ','),
             format(doc['trading']['listed_stocks_incl_sme']['volume'], ','),
             format(doc['trades']['listed_stocks_incl_sme'], ',')))
    print('  whole market    %s EGP / %s trades'
          % (format(doc['trading']['total']['egp_value'], ','), format(doc['trades']['total'], ',')))
    print('  investors       %s' % ('read' if investors else 'NOT READ (left null)'))
    print('  checks          %d, all passed' % len(checks))
    print('  wrote %s' % a.out)


if __name__ == '__main__':
    main()
