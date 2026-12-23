#!/usr/bin/env python3
"""Put one closed session into hlc_sessions.json from the exchange's own table plus the tape.

The exchange publishes every listed stock's closing price, traded volume, turnover and
trade count on its market page (beta.egx.com.eg/ar/market, the "متابعة السوق" table).
That page is fetched by a browser - its data API answers 404 to a plain HTTP client -
so the table is captured to JSON first and this script does the rest deterministically.
The page does not carry the session's high and low, so those come from the scanner tape
(TradingView's Egypt screener, the same feed the page shows for price).

The mix is only defensible because of the check: a name is accepted only when the tape's
close equals the exchange's close to the piaster, and the tape's volume agrees with the
exchange's volume column within that column's own rounding. Names that fail are dropped
and absent from the session - absence is honest, a wrong close is not.

The exchange's summary page (MarketSummry.aspx) is recorded for reference only. On
2026-12-23 it disagreed with the exchange's own per-stock table by 1.8% of volume and
37% of trades, so it cannot be a gate; the per-name agreement is the gate.

Usage:
  build-bulletin.py --exchange exchange-table-2026-12-23.json --scan /tmp/scan.json \
                    --hlc hlc_sessions.json --session 2026-12-23 [--summary summary.json] [--dry-run]
"""
import argparse, json, os, re, sys, tempfile
from datetime import datetime, timezone

MIN_MATCHED = 50          # a session this thin is a broken read, not a quiet day
MIN_MATCH_RATE = 0.90     # of the stock rows the exchange listed
CLOSE_TOLERANCE = 0.0051  # half a piaster plus float slack
ABBREV = {'ألف': 1e3, 'مليون': 1e6, 'مليار': 1e9}


def die(msg):
    print('build-bulletin: ' + msg, file=sys.stderr)
    sys.exit(2)


def abbrev(value):
    """The exchange's display number and the rounding it implies.

    '599.57 ألف' -> (599570, 5)      two decimals of thousands, so it is within 5
    '2.2 مليون'  -> (2200000, 50000) one decimal of millions, so it is within 50,000
    '271'        -> (271, 0.5)       a whole number
    """
    if value is None:
        return None, None
    s = str(value).replace('\xa0', ' ').replace('\u200e', '').strip()
    m = re.match(r'^([\d.,]+)\s*(ألف|مليون|مليار)?$', s)
    if not m:
        return None, None
    digits = m.group(1).replace(',', '')
    n = float(digits)
    decimals = len(digits.split('.')[1]) if '.' in digits else 0
    unit = 10 ** (-decimals) * ABBREV.get(m.group(2), 1)
    return n * ABBREV.get(m.group(2), 1), unit / 2.0


def is_rights(code):
    return '_r' in str(code).lower()


def load_json(path, what):
    if not os.path.exists(path):
        die('no %s at %s' % (what, path))
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--exchange', required=True, help='the exchange table captured from beta.egx.com.eg (JSON rows)')
    ap.add_argument('--scan', required=True, help='fetch_scan.py output for the same session')
    ap.add_argument('--hlc', default='hlc_sessions.json')
    ap.add_argument('--session', required=True, help='YYYY-MM-DD the table covers')
    ap.add_argument('--summary', default=None, help='optional JSON of the exchange summary page totals, for the record')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    session = a.session
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', session):
        die('--session must be YYYY-MM-DD, got %r' % session)

    exchange = load_json(a.exchange, 'exchange table')
    if isinstance(exchange, dict):
        exchange = exchange.get('rows') or exchange.get('data') or []
    if not exchange:
        die('the exchange table carries no rows')
    scan = (load_json(a.scan, 'scanner tape').get('names') or {})

    doc = load_json(a.hlc, 'bulletin file')
    sessions = [s for s in (doc.get('sessions') or []) if isinstance(s, str)]
    if session in sessions:
        die('session %s is already in the file: this file is append only' % session)
    if sessions and session < max(sessions):
        die('session %s is older than the newest session in the file (%s)' % (session, max(sessions)))

    matched, dropped, excluded, no_tape = [], [], [], []
    volume_tape = 0.0
    volume_display = 0.0
    stock_rows = 0
    for row in exchange:
        code = str(row.get('code') or '').strip()
        if not code:
            continue
        if is_rights(code):
            excluded.append(code)
            continue
        stock_rows += 1
        tape = scan.get(code)
        if not tape:
            no_tape.append(code)
            continue
        try:
            close = float(str(row.get('close')).replace(',', ''))
        except (TypeError, ValueError):
            dropped.append({'code': code, 'why': 'the exchange row has no usable close'})
            continue
        try:
            t_close = float(tape.get('close'))
            t_high = float(tape.get('high'))
            t_low = float(tape.get('low'))
            t_vol = float(tape.get('volume'))
        except (TypeError, ValueError):
            dropped.append({'code': code, 'why': 'the tape row is missing close, high, low or volume'})
            continue
        if abs(t_close - close) > CLOSE_TOLERANCE:
            dropped.append({'code': code,
                            'why': 'close mismatch: exchange %s, tape %s' % (close, t_close)})
            continue
        if not (t_low <= close <= t_high):
            dropped.append({'code': code,
                            'why': 'exchange close %s outside the tape range %s-%s' % (close, t_low, t_high)})
            continue
        if t_vol <= 0:
            dropped.append({'code': code, 'why': 'the tape reports no volume'})
            continue
        shown, rounding = abbrev(row.get('vol'))
        if shown is not None:
            # the exchange column is rounded to its own display precision; the tape must
            # sit inside that rounding, not merely near it.
            if abs(t_vol - shown) > rounding + 0.5:
                dropped.append({'code': code,
                                'why': 'volume mismatch: exchange %s, tape %s' % (shown, t_vol)})
                continue
        matched.append((code, close, t_high, t_low, t_vol))
        volume_tape += t_vol
        if shown is not None:
            volume_display += shown

    if not stock_rows:
        die('the exchange table carries no stock rows')
    rate = len(matched) / stock_rows
    if len(matched) < MIN_MATCHED:
        die('only %d names matched (minimum %d): refusing to write a session' % (len(matched), MIN_MATCHED))
    if rate < MIN_MATCH_RATE:
        die('only %.1f%% of the exchange\'s %d stock rows matched (minimum %.0f%%): refusing to write a session'
            % (rate * 100, stock_rows, MIN_MATCH_RATE * 100))

    tickers = doc.setdefault('tickers', {})
    for code, close, high, low, vol in matched:
        series = tickers.setdefault(code, {'d': [], 'h': [], 'l': [], 'c': [], 'v': [], 't': []})
        for key in ('d', 'h', 'l', 'c', 'v', 't'):
            series.setdefault(key, [])
        if series['d'] and session <= series['d'][-1]:
            die('%s already carries %s: refusing to rewrite a session' % (code, series['d'][-1]))
        series['d'].append(session)
        series['h'].append(round(high, 4))
        series['l'].append(round(low, 4))
        series['c'].append(round(close, 4))
        series['v'].append(int(round(vol)))
        series['t'].append(None)  # the exchange's turnover column is display-rounded; no exact figure exists

    doc['sessions'] = sorted(set(sessions + [session]))
    doc['updated_at'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.') + \
        '%03dZ' % (datetime.now(timezone.utc).microsecond // 1000)
    doc.setdefault('source_chain', {})[session] = {
        'built_at': doc['updated_at'],
        'chain': 'exchange table (close, volume, trades) + scanner tape (high, low)',
        'exchange_rows': len(exchange),
        'exchange_stock_rows': stock_rows,
        'rights_excluded': sorted(excluded),
        'not_on_tape': sorted(no_tape),
        'matched': len(matched),
        'match_rate': round(rate, 4),
        'dropped': dropped,
        'volume_tape_matched': int(round(volume_tape)),
        'volume_exchange_displayed': int(round(volume_display)),
        'close_rule': 'tape close equals the exchange close within %.4f' % CLOSE_TOLERANCE,
        'turnover': 'not carried for this session: the exchange column is display-rounded (2.2 مليون)',
    }
    if a.summary:
        doc['source_chain'][session]['summary_reference'] = load_json(a.summary, 'summary')

    print('build-bulletin: %s' % session)
    print('  exchange rows        %d (%d stocks, %d rights excluded)' % (len(exchange), stock_rows, len(excluded)))
    print('  matched              %d of %d stocks (%.1f%%)' % (len(matched), stock_rows, rate * 100))
    print('  not on the tape      %d %s' % (len(no_tape), ','.join(sorted(no_tape)[:12])))
    print('  dropped              %d %s' % (len(dropped), '; '.join('%s (%s)' % (d['code'], d['why']) for d in dropped[:6])))
    print('  volume, tape side    %s' % format(int(round(volume_tape)), ','))
    print('  volume, exchange     %s' % format(int(round(volume_display)), ','))

    if a.dry_run:
        print('  dry run: nothing written')
        return
    directory = os.path.dirname(os.path.abspath(a.hlc)) or '.'
    fd, tmp = tempfile.mkstemp(dir=directory, prefix='.hlc-', suffix='.tmp')
    os.close(fd)
    try:
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=1)
            fh.write('\n')
        os.replace(tmp, a.hlc)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    print('  wrote %s' % a.hlc)


if __name__ == '__main__':
    main()
