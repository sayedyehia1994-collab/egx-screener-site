#!/usr/bin/env python3
"""Build one immutable public session archive from this run's screener.json tape."""
import argparse
import datetime as dt
import json
import math
import os
import pathlib
import sys

RULES = {
    'liquidity': {'turnover_gte_market_median': True, 'min_close_egp': 2},
    'trend': {'close_above_sma50': True, 'sma50_above_sma200': True,
              'close_gte_1_3x_52w_low': 1.3, 'close_gte_0_75x_52w_high': 0.75,
              'perf_6m_gt': 0, 'perf_3m_gt': 0, 'low_3m_above_low_6m': True,
              'rs_percentile_gte': 70},
    'setup': {'from_52w_high_pct_between': [-10, 0], 'rsi_between': [45, 70],
              'pos_in_1m_range_gte': 0.70, 'volume_dry_up_avg10_lt_avg30': True},
    'trigger': {'rel_volume_vs_market_median_gte': 2, 'change_pct_between': [1, 9],
                'turnover_vs_own_10d_avg_gte': 1.5},
    'regime': {'above_sma50_pct_gt': 55, 'above_sma50_pct_off_below': 35},
    'ranking_weights': {'rs_percentile': 0.35, 'proximity_to_52w_high': 0.25,
                        'rel_volume': 0.20, 'liquidity_percentile': 0.10,
                        'inverse_volatility': 0.10},
}
STAGE_AR = {'liquidity': 'السيولة — دوران ≥ وسيط السوق والسعر ≥ 2', 'trend': 'الترند', 'setup': 'التجهيز',
            'trigger': 'التفعيل', 'armed': 'مؤهل'}
WD = ['الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت']
MO = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس',
      'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']


def num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def r4(v):
    return None if v is None or not math.isfinite(v) else round(v, 4)


def median(vals):
    vals = sorted(x for x in vals if x is not None and math.isfinite(x))
    if not vals:
        return None
    n = len(vals)
    return vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2


def pct_rank(v, arr):
    return None if v is None or not arr else round(100 * sum(x <= v for x in arr) / len(arr))


def session_of(sec, tz):
    return dt.datetime.fromtimestamp(sec, tz).date().isoformat() if sec else None


def write_result(path, data):
    if not path:
        return
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--run-id', default='')
    ap.add_argument('--result', default='/tmp/archive-result.json')
    args = ap.parse_args()
    root = pathlib.Path(args.root)
    result = {'state': 'not_written', 'written_by_workflow': False,
              'workflow_run': args.run_id or None}
    try:
        try:
            from zoneinfo import ZoneInfo
            cairo = ZoneInfo('Africa/Cairo')
        except Exception:
            cairo = dt.timezone(dt.timedelta(hours=2))
        now = dt.datetime.now(cairo)
        signal = json.loads((root / 'signals.json').read_text(encoding='utf-8'))
        screener = json.loads((root / 'screener.json').read_text(encoding='utf-8'))
        try:
            indicators = json.loads((root / 'indicators.json').read_text(encoding='utf-8'))
        except Exception:
            indicators = None
        session = str(signal.get('asof') or '')[:10]
        # the session the tape covers is its own field; asof is only when the scan ran and
        # can land on the next calendar day (a 05:30 Cairo run stamped after midnight), so it
        # is a fallback for old tapes and never the primary source
        scan_session = str(screener.get('session') or screener.get('session_date') or '')[:10]
        asof = str(screener.get('asof') or '')
        if not scan_session and len(asof) >= 10 and asof[4:5] == '-' and asof[7:8] == '-':
            scan_session = asof[:10]
        result.update({'session': session or None, 'expected_session': session or scan_session or None,
                       'screener_asof': asof or None, 'scan_session': scan_session or None})
        idx = json.loads((root / 'archive_index.json').read_text(encoding='utf-8'))
        sessions = idx.get('sessions')
        if not isinstance(sessions, list):
            raise ValueError('archive_index.json has no sessions array')
        existing = [x for x in sessions if str(x.get('date') or '') == session]
        if len(existing) > 1:
            raise ValueError('public archive index has duplicate date entries')
        file_path = root / (session + '.json') if session else None
        if existing and file_path and file_path.exists():
            saved = json.loads(file_path.read_text(encoding='utf-8'))
            capture = saved.get('capture') or {}
            result.update({'state': 'already_archived', 'file': file_path.name,
                           'written_by_workflow': capture.get('writer') == 'public_refresh_workflow',
                           'original_workflow_run': capture.get('workflow_run'),
                           'reason': 'session already exists; immutable archive record left unchanged'})
            write_result(args.result, result)
            print('archive: %s already indexed; left immutable' % session)
            return 0
        if existing and (not file_path or not file_path.exists()):
            raise ValueError('archive index has an entry for this date but its JSON file is missing')
        if file_path and file_path.exists():
            raise ValueError('session JSON exists but is not indexed; refusing to overwrite it')
        if not session or not scan_session:
            raise ValueError('signals or screener scan has no session date')
        if session != scan_session:
            raise ValueError('screener scan session %s does not match signals session %s' % (scan_session, session))
        if session == now.date().isoformat() and now.hour * 60 + now.minute < 14 * 60 + 30:
            raise ValueError('Cairo market has not closed; refusing a partial-session archive')

        rows = screener.get('archive_rows') or []
        if len(rows) < 50:
            raise ValueError('same-run screener archive rows are incomplete (%d)' % len(rows))
        source_time = max((num(x.get('time')) or 0 for x in rows), default=0)
        source_session = session_of(source_time, cairo)
        if source_session != session:
            raise ValueError('latest scanner row is for %s, not expected session %s' % (source_session, session))
        idxdata = screener.get('index') or {}
        idx_session = session_of(num(idxdata.get('time')) or 0, cairo)
        if idx_session != session or num(idxdata.get('close')) is None or num(idxdata.get('sma200')) is None:
            idxdata = None

        raw = []
        for x in rows:
            t = str(x.get('ticker') or '')
            if not t:
                continue
            r = {'ticker': t, 'symbol': 'EGX:' + t, 'name': x.get('name'),
                 'sector': x.get('sector') or None, 'logo_id': x.get('logoid') or None,
                 'close': num(x.get('price')), 'open': num(x.get('open')),
                 'high': num(x.get('high')), 'low': num(x.get('low')),
                 'change_pct': num(x.get('change')), 'volume': num(x.get('volume')),
                 'turnover_egp': None, 'rel_volume_10d': num(x.get('relvol')),
                 'avg_volume_10d': num(x.get('avgvol10')), 'avg_volume_30d': num(x.get('avgvol30')),
                 'sma50': num(x.get('sma50')), 'sma200': num(x.get('sma200')),
                 'rsi': num(x.get('rsi')), 'atr': num(x.get('atr')), 'adx': num(x.get('adx')),
                 'volatility_d_pct': num(x.get('volatility')),
                 'high_1m': num(x.get('high_1m')), 'low_1m': num(x.get('low_1m')),
                 'high_3m': num(x.get('high_3m')), 'low_3m': num(x.get('low_3m')),
                 'high_6m': num(x.get('high_6m')), 'low_6m': num(x.get('low_6m')),
                 'high_52w': num(x.get('high_52w')), 'low_52w': num(x.get('low_52w')),
                 'perf_3m_pct': num(x.get('perf_3m')), 'perf_6m_pct': num(x.get('perf_6m')),
                 'perf_week_pct': num(x.get('perf_1w')),
                 'shares_outstanding': num(x.get('shares_outstanding')),
                 'market_cap_egp': num(x.get('mcap')),
                 'bb_upper': num(x.get('bb_upper')), 'bb_lower': num(x.get('bb_lower')),
                 'keltner_upper': num(x.get('keltner_upper')), 'keltner_lower': num(x.get('keltner_lower')),
                 'adx_plus_di': num(x.get('adx_plus_di')), 'adx_minus_di': num(x.get('adx_minus_di')),
                 'time': num(x.get('time'))}
            r['turnover_egp'] = (r['close'] * r['volume']) if r['close'] is not None and r['volume'] is not None else None
            r['last_trade_session'] = session_of(r['time'] or 0, cairo)
            r['traded'] = r['last_trade_session'] == session
            r['has_data'] = all(r.get(k) is not None for k in ('close','sma50','sma200','rsi','high_52w','low_52w','perf_3m_pct','perf_6m_pct','high_1m','low_1m'))
            raw.append(r)

        uni = [r for r in raw if r['traded'] and r['has_data']]
        med_turn = median([r['turnover_egp'] for r in uni])
        med_rvol = median([r['rel_volume_10d'] for r in uni])
        rs_raw = [0.5 * r['perf_3m_pct'] + 0.5 * r['perf_6m_pct'] for r in uni]
        turn_arr = [r['turnover_egp'] for r in uni if r['turnover_egp'] is not None]
        vol_arr = [r['volatility_d_pct'] for r in uni if r['volatility_d_pct'] is not None]
        for r in uni:
            r['rs_percentile'] = pct_rank(0.5*r['perf_3m_pct']+0.5*r['perf_6m_pct'], rs_raw)
            r['liquidity_percentile'] = pct_rank(r['turnover_egp'], turn_arr)
            r['volatility_percentile'] = pct_rank(r['volatility_d_pct'], vol_arr)
            r['rel_volume_vs_market_median'] = (r['rel_volume_10d'] / med_rvol) if r['rel_volume_10d'] is not None and med_rvol else None
            r['pos_in_1m_range'] = ((r['close']-r['low_1m'])/(r['high_1m']-r['low_1m'])) if r['high_1m'] and r['high_1m']>r['low_1m'] else None
            r['from_52w_high_pct'] = (r['close']/r['high_52w']-1)*100 if r['high_52w'] else None
            r['volume_dry_up'] = r['avg_volume_10d'] < r['avg_volume_30d'] if r['avg_volume_10d'] is not None and r['avg_volume_30d'] is not None else None
            r['turnover_vs_own_10d_avg'] = (r['turnover_egp']/(r['close']*r['avg_volume_10d'])) if r['close'] and r['avg_volume_10d'] else None
            r['squeeze'] = None
        s1 = [r for r in uni if r['turnover_egp'] is not None and med_turn is not None and r['turnover_egp']>=med_turn and r['close']>=2]
        s3 = [r for r in s1 if r['close']>r['sma50'] and r['sma50']>r['sma200'] and r['close']>=1.3*r['low_52w'] and r['close']>=0.75*r['high_52w'] and r['perf_6m_pct']>0 and r['perf_3m_pct']>0 and r['low_3m'] is not None and r['low_6m'] is not None and r['low_3m']>r['low_6m'] and r['rs_percentile'] is not None and r['rs_percentile']>=70]
        s4 = [r for r in s3 if r['from_52w_high_pct']>=-10 and 45<=r['rsi']<=70 and r['pos_in_1m_range'] is not None and r['pos_in_1m_range']>=0.70 and r['volume_dry_up'] is True]
        s5 = [r for r in s4 if r['rel_volume_vs_market_median'] is not None and r['rel_volume_vs_market_median']>=2 and r['change_pct'] is not None and 1<=r['change_pct']<9 and r['turnover_vs_own_10d_avg'] is not None and r['turnover_vs_own_10d_avg']>=1.5]
        for r in raw:
            if not r['has_data'] or not r['traded']:
                r['score'] = None; r['funnel_stage'] = None; r['score_components'] = None
                continue
            rs=r.get('rs_percentile') or 0; prox=0.25*max(0,min(100,100*r['close']/r['high_52w'])) if r['high_52w'] else 0
            rv=0.20*(100*max(0,min(r.get('rel_volume_vs_market_median') or 0,4))/4)
            liq=0.10*(r.get('liquidity_percentile') or 0); vol=0.10*(100-(r.get('volatility_percentile') or 0))
            comp={'rs':0.35*rs,'proximity':prox,'rel_volume':rv,'liquidity':liq,'inverse_volatility':vol}
            r['score_components']={k:r4(v) for k,v in comp.items()}
            r['score']=round(sum(comp.values()))
            r['funnel_stage']=('liquidity' if r not in s1 else 'trend' if r not in s3 else 'setup' if r not in s4 else 'trigger' if r not in s5 else 'armed')
            r['funnel_stage_ar']=STAGE_AR.get(r['funnel_stage'])
        above50=sum(r['close']>r['sma50'] for r in uni)
        share=round(100*above50/len(uni)) if uni else None
        traded=[r for r in raw if r['traded']]
        with200=[r for r in traded if r['sma200'] is not None]
        above200=sum(r['close']>r['sma200'] for r in with200)
        breadth200=round(100*above200/len(with200)) if with200 else None
        idx_close=num(idxdata.get('close')) if idxdata else None
        idx_sma=num(idxdata.get('sma200')) if idxdata else None
        verdict=('يوم شراء' if idx_close is not None and idx_sma is not None and idx_close>idx_sma and breadth200 is not None and breadth200>=55 else ('يوم قعود' if idx_close is not None and idx_sma is not None else None))
        regime_state=('on' if share is not None and share>55 else ('neutral' if share is not None and share>=35 else ('off' if share is not None else None)))
        ranked_pool=s5 if s5 else s1
        ranked=sorted(ranked_pool,key=lambda r:r.get('score') or 0,reverse=True)[:25]
        rec={'schema_version':2,'capture':{'kind':'public_refresh','signals_asof':signal.get('asof'),'signals_is_session':signal.get('asof')==session,'captured_at':dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z'),'writer':'public_refresh_workflow','workflow_run':args.run_id},
             'session_date':session,'session_label':session_label(session),
             'generated_at':dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z'),'market_label_ar':'مصر','thresholds':RULES,
             'market':'EGX','kind':'universe','instrument':None,'currency':'EGP','bar_state':'closed',
             'source':{'name':'TradingView EGX screener','endpoint':'https://scanner.tradingview.com/egypt/scan','asof':asof,'note':'Rows and scores are computed from this run\'s screener tape; no prior-session ranking fields are copied.'},
             'raw_bar':{'fields':['open','high','low','close','volume','turnover_egp','change_pct'],'session_field':'last_trade_session','traded_flag':'traded','note':'One row per scanner symbol. Each row is tagged with its own scanner session date; rows from a different date are not scored for this session.'},
             'counts':{'rows_returned':len(raw),'excluded_not_traded':sum(not r['traded'] for r in raw),'excluded_missing_data':sum(r['traded'] and not r['has_data'] for r in raw)},
             'market_medians':{'turnover_egp':round(med_turn) if med_turn is not None else None,'relative_volume_10d':r4(med_rvol)},
             'regime':{'verdict':verdict,'verdict_rule':'Buy only when EGX30 is above SMA200 and at least 55% of traded names are above SMA200; otherwise sit.','idx_symbol':idxdata.get('symbol') if idxdata else None,'idx_close':r4(idx_close),'idx_sma200':r4(idx_sma),'pct_above_sma200':breadth200,'stocks_above_sma200':above200,'n_with_sma200':len(with200),'pct_above_sma50':share,'stocks_above_sma50':above50,'universe':len(uni),'state':regime_state if idx_close is not None else None},
             'funnel':{'universe':len(uni),'universe_basis':'session_rows','universe_label_ar':'أسهم الجلسة في الأرشيف (اللي ليها صف في تقرير البورصة)','liquidity':len(s1),'regime':len(s1),'trend':len(s3),'setup':len(s4),'trigger':len(s5),'armed':len(s5)},
             'armed':{'count':len(s5),'tickers':sorted(r.get('ticker') for r in s5 if r.get('ticker')),'basis':'funnel_trigger_stage','note':'المرحلة الأخيرة من الفلتر — الأسماء مرفقة عشان الرقم يبقى مسجّل مش محسوب في المتصفح'},
             'rule_versions':{'funnel':'funnel-v1','ranking':'strength-v1-6comp'},
             'reference_sources':{'signals':{'file':'signals.json','asof':signal.get('asof'),'is_session':signal.get('asof')==session},'indicators':{'file':'indicators.json','asof':indicators.get('asof') if indicators else None}},
             'ranked_basis':'armed' if s5 else 'liquidity_passed_watchlist',
             'ranked':[{'rank':i+1,'ticker':r['ticker'],'name':r['name'],'close':r4(r['close']),'change_pct':r4(r['change_pct']),'score':r['score'],'failed_stage':r['funnel_stage'],'failed_stage_ar':r.get('funnel_stage_ar'),'rel_volume_vs_market_median':r4(r.get('rel_volume_vs_market_median')),'rsi':r4(r.get('rsi')),'from_52w_high_pct':r4(r.get('from_52w_high_pct'))} for i,r in enumerate(ranked)],
             'stocks':raw}
        if not raw:
            raise ValueError('no normalized scan rows')
        # Write immutable session snapshot and append the public index. Existing files are never overwritten.
        # «اتداولوا» is this file's own traded flag, stock by stock; the market universe is every
        # row. Both are recorded with names so a count on the page can be checked, not recomputed.
        _traded = sorted(r.get('ticker') for r in raw if r.get('traded') is True and r.get('ticker'))
        rec['traded'] = {'count': len(_traded), 'tickers': _traded, 'basis': 'row.traded',
                         'note': 'الأسهم اللي ليها تداول في الجلسة، صف صف — تعريف «اتداولوا» الوحيد'}
        rec['market_universe'] = {'count': len(raw), 'basis': 'session_rows', 'label_ar': 'أسهم السوق'}
        file_path=root/(session+'.json')
        file_path.write_text(json.dumps(rec,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
        idx_entry={'date':session,'label':session_label(session),'market':'EGX','kind':'universe','instrument':None,'file':file_path.name,'regime':rec['regime'],'funnel':rec['funnel'],'armed':rec['funnel']['armed']}
        sessions.append(idx_entry); sessions.sort(key=lambda x:str(x.get('date')))
        idx['sessions']=sessions; idx['count']=len(sessions); idx['updated_at']=dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
        (root/'archive_index.json').write_text(json.dumps(idx,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
        result.update({'state':'written','written_by_workflow':True,'file':file_path.name,'rows':len(raw),'ranked_count':len(ranked),'funnel':rec['funnel'],'reason':None})
        write_result(args.result,result)
        print('archive: wrote %s from same-run screener (%d rows)'%(session,len(raw)))
        return 0
    except Exception as e:
        result.update({'state':'not_written','written_by_workflow':False,'reason':str(e)})
        write_result(args.result,result)
        print('archive: not written: %s'%e,file=sys.stderr)
        return 0


def session_label(value):
    d=dt.date.fromisoformat(value)
    return '%s %d %s %d'%(WD[(d.weekday()+1)%7],d.day,MO[d.month-1],d.year)


if __name__ == '__main__':
    sys.exit(main())
