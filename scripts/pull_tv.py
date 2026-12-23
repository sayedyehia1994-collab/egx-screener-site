#!/usr/bin/env python3
"""pull_tv.py - anonymous TradingView bar pull, no account, no key.

One websocket per symbol, a fresh chart session per resolution, a small sleep between symbols.
Written for the scheduled job: it is polite by default (serial symbols per worker, retry on a
dropped socket) and resumable (it skips a series already on disk unless --force).

usage: python3 pull_tv.py <symbols.txt> <outdir> <res,res,...> [workers]
"""
import gzip, json, os, random, re, string, sys, threading, time

try:
    import websocket
except ImportError:  # the workflow installs it; a local run may not have it
    websocket = None

HDR = ["Origin: https://data.tradingview.com"]
MAXBARS = 6000


def frame(m, p):
    body = json.dumps({"m": m, "p": p}, separators=(',', ':'))
    return "~m~%d~m~%s" % (len(body), body)


def parse(frames):
    out = []
    for fr in frames:
        for part in re.split(r'~m~\d+~m~', fr):
            part = part.strip()
            if not part or part.startswith('~h~'):
                continue
            try:
                out.append(json.loads(part))
            except Exception:
                pass
    return out


def rnd(n=12):
    return "".join(random.choice(string.ascii_letters) for _ in range(n))


def one_series(ws, sym, res, timeout=30):
    sid = "cs_" + rnd()
    ws.send(frame("set_auth_token", ["unauthorized_user_token"]))
    ws.send(frame("chart_create_session", [sid, ""]))
    ws.send(frame("resolve_symbol", [sid, "sds_sym_1", '={"symbol":"%s","adjustment":"splits"}' % sym]))
    ws.send(frame("create_series", [sid, "sds_1", "s1", "sds_sym_1", res, MAXBARS, ""]))
    t0 = time.time()
    bars = []
    while time.time() - t0 < timeout:
        try:
            raw = ws.recv()
        except Exception:
            break
        for msg in parse([raw]):
            if isinstance(msg, dict) and msg.get('m') == 'timescale_update':
                payload = msg.get('p', [None, {}])
                d = payload[1] if len(payload) > 1 else {}
                s = d.get('sds_1', {}).get('s', [])
                out = []
                for b in s:
                    v = b.get('v', [])
                    if len(v) >= 5:
                        out.append((int(v[0]), v[1], v[2], v[3], v[4], v[5] if len(v) > 5 else 0))
                if out:
                    return out
    return bars


def pull_symbol(sym, outdir, resolutions):
    if websocket is None:
        raise RuntimeError('websocket-client is not installed')
    ws = websocket.create_connection("wss://data.tradingview.com/socket.io/websocket",
                                     header=HDR, timeout=30)
    made = {}
    try:
        for res in resolutions:
            path = os.path.join(outdir, 'bars', '%s_%s.csv.gz' % (sym.replace(':', '_'), res))
            if os.path.exists(path) and not os.environ.get('FORCE'):
                continue
            bars = []
            for attempt in range(3):
                bars = one_series(ws, sym, res)
                if bars:
                    break
                time.sleep(1 + attempt)
            if not bars:
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with gzip.open(path, 'wt') as f:
                f.write('ts,open,high,low,close,volume\n')
                for b in bars:
                    f.write('%d,%.6f,%.6f,%.6f,%.6f,%.2f\n' % b)
            made[res] = len(bars)
    finally:
        try:
            ws.close()
        except Exception:
            pass
    return made


def main():
    syms_file, outdir, reslist = sys.argv[1], sys.argv[2], sys.argv[3]
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 8
    resolutions = [r for r in reslist.split(',') if r]
    symbols = [l.strip() for l in open(syms_file) if l.strip()]
    os.makedirs(os.path.join(outdir, 'bars'), exist_ok=True)
    lock = threading.Lock()
    queue = list(symbols)
    stats = {'done': 0, 'fail': 0, 'bars': 0}

    def worker():
        while True:
            with lock:
                if not queue:
                    return
                sym = queue.pop(0)
            try:
                made = pull_symbol(sym, outdir, resolutions)
                with lock:
                    stats['done'] += 1
                    stats['bars'] += sum(made.values())
            except Exception:
                with lock:
                    stats['fail'] += 1
            time.sleep(0.15)

    threads = [threading.Thread(target=worker) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print(json.dumps(stats))


if __name__ == '__main__':
    main()
