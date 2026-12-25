#!/usr/bin/env python3
"""cut-version.py - seal a built archive into a numbered, frozen data version.

    python3 schema/cut-version.py --archive build/archive --panel build/panel.csv.gz \
        --events scripts/corporate-events.json --name data-v2 --out ../data-v2

Writes <out>/archive/*.json.gz, <out>/panel.csv.gz, <out>/corporate-events.json,
<out>/MANIFEST.json and <out>/README.md. The manifest carries the identity of the
version, the counts a reader can verify, and the sha256 of every file it lists.

What it counts, and why each one is in the manifest
  tickers, sessions, panel_rows   what the version holds, so a reader can check it
  off_market_bars                 bars that are records only, never main-market prices
  hl_unreliable_bars / _names     bars whose high/low the source got wrong, dropped and
                                  flagged hl_reliable: false (schema v2)
  delisted                        the names that stopped trading, with the date and its
                                  confidence, so survivorship is visible, not hidden

It never edits a bar: the archive it is pointed at is the record, and sealing only
describes it. A version that already exists is never overwritten.
"""
import argparse, gzip, hashlib, json, os, shutil, sys


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def read_archive(path):
    if path.endswith('.gz'):
        with gzip.open(path, 'rt', encoding='utf-8') as f:
            return json.load(f)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def write_archive(doc, path):
    with gzip.open(path, 'wt', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--archive', required=True, help='the built archive: one json or json.gz per name')
    ap.add_argument('--panel', required=True, help='panel.csv.gz built from that archive')
    ap.add_argument('--events', required=True, help='corporate-events.json')
    ap.add_argument('--name', required=True, help='data-v2, data-v3, ...')
    ap.add_argument('--out', required=True, help='the directory to write the version into')
    ap.add_argument('--schema', default=None, help='default: egx-data-snapshot-v2')
    ap.add_argument('--created', default=None, help='yyyy-mm-dd, default today')
    a = ap.parse_args()

    if not a.name.startswith('data-v'):
        sys.exit('cut-version: --name must look like data-v2')
    out = os.path.abspath(a.out)
    if os.path.exists(os.path.join(out, 'MANIFEST.json')):
        sys.exit('cut-version: %s already holds a version; a closed version is never rewritten' % out)

    schema = a.schema or 'egx-data-snapshot-v2'
    created = a.created or __import__('datetime').date.today().isoformat()

    files = sorted(f for f in os.listdir(a.archive) if f.endswith(('.json', '.json.gz')))
    if not files:
        sys.exit('cut-version: no archive files under %s' % a.archive)

    os.makedirs(os.path.join(out, 'archive'), exist_ok=True)
    tickers, dates = [], set()
    off_market = hl_bars = n_bars = 0
    hl_names = set()
    delisted = []
    pending_names = []
    first_session = last_session = None
    for fn in files:
        doc = read_archive(os.path.join(a.archive, fn))
        t = doc.get('ticker') or os.path.splitext(os.path.splitext(fn)[0])[0]
        tickers.append(t)
        for b in doc.get('bars') or []:
            d = b.get('d')
            if not d:
                continue
            dates.add(d)
            n_bars += 1
            first_session = d if first_session is None or d < first_session else first_session
            last_session = d if last_session is None or d > last_session else last_session
            if b.get('src') == 'off_market':
                off_market += 1
            if b.get('hl_reliable') is False:
                hl_bars += 1
                hl_names.add(t)
        if doc.get('delisted'):
            dl = doc.get('delisting') or {}
            entry = {'ticker': t, 'date': dl.get('date'), 'name': dl.get('name') or '',
                     'confidence': dl.get('status') or 'confirmed'}
            # a name whose delisting is not settled yet is not counted as delisted:
            # it goes to delisting_pending, which is what data-v1 does for MISR.
            if entry['confidence'] == 'pending':
                pending_names.append(entry)
            else:
                delisted.append(entry)
        write_archive(doc, os.path.join(out, 'archive', t + '.json.gz'))

    shutil.copyfile(a.panel, os.path.join(out, 'panel.csv.gz'))
    shutil.copyfile(a.events, os.path.join(out, 'corporate-events.json'))

    with gzip.open(os.path.join(out, 'panel.csv.gz'), 'rt', encoding='utf-8') as f:
        panel_rows = sum(1 for _ in f) - 1
    ev = json.load(open(a.events, encoding='utf-8'))
    pending = pending_names or [{'ticker': d.get('ticker'), 'date': d.get('date'),
                                  'name': d.get('name') or '', 'confidence': 'pending'}
                                 for d in ev.get('delistings', []) if (d.get('status') or '') == 'pending']

    files_map = {}
    for fn in sorted(os.listdir(os.path.join(out, 'archive'))):
        p = os.path.join(out, 'archive', fn)
        files_map['archive/' + fn] = {'sha256': sha256(p), 'bytes': os.path.getsize(p),
                                      'ticker': fn[:-8]}
    for fn in ('panel.csv.gz', 'corporate-events.json'):
        p = os.path.join(out, fn)
        files_map[fn] = {'sha256': sha256(p), 'bytes': os.path.getsize(p)}

    man = {
        'schema': schema,
        'name': a.name,
        'created_at': created,
        'asof': last_session,
        'first_session': first_session,
        'last_session': last_session,
        'sessions': len(dates),
        'tickers': len(tickers),
        'ticker_list': sorted(tickers),
        'delisted_names': len(delisted),
        'delisted': sorted(delisted, key=lambda x: x['ticker']),
        'off_market_bars': off_market,
        'hl_unreliable_bars': hl_bars,
        'hl_unreliable_names': len(hl_names),
        'panel_rows': panel_rows,
        'source': {
            'price_series': 'Mubasher companyPrices/chartData, as served',
            'exchange': 'EGX daily bulletin (hlc_sessions.json) for the last sessions',
            'corrections': 'scripts/corporate-events.json, applied by scripts/apply-corporate-actions.py',
        },
        'files': files_map,
        'delisting_pending': pending,
    }
    json.dump(man, open(os.path.join(out, 'MANIFEST.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)

    readme = os.path.join(out, 'README.md')
    if not os.path.exists(readme):
        open(readme, 'w', encoding='utf-8').write(
            '# %s\n\n'
            'Frozen data version, sealed %s. Never edited: a correction is the next version.\n\n'
            '| | |\n| --- | --- |\n'
            '| names | %d |\n| sessions | %d (%s to %s) |\n| bars | %d |\n'
            '| off-market bars (records only) | %d |\n| bars with an unreliable high/low | %d on %d names |\n'
            '| panel rows | %d |\n| delisted names | %d |\n\n'
            '`MANIFEST.json` holds the sha256 of every file. Check a version with\n'
            '`python3 schema/validate.py --root <this folder>`. The field-by-field\n'
            'description is `schema/data-v1.md`.\n'
            % (a.name, created, len(tickers), len(dates), first_session, last_session,
               n_bars, off_market, hl_bars, len(hl_names), panel_rows, len(delisted)))

    print('cut %s: %d names, %d sessions (%s..%s), %d bars, %d panel rows, %d off-market, '
          '%d hl_reliable:false on %d names, %d delisted'
          % (a.name, len(tickers), len(dates), first_session, last_session, n_bars, panel_rows,
             off_market, hl_bars, len(hl_names), len(delisted)))
    print('manifest: %s' % os.path.join(out, 'MANIFEST.json'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
