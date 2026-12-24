/* filter-picks.js — الفلاتر هي اللي تختار.
   Computes, in the browser, the ranked filter-consensus list from the site's own data
   files (screener.json + criteria.json + bar-check.json) and the indicators' reading of
   the same names (signals.json + indicators.json). No figure is typed in here: every
   number comes from a file the site already refreshes.
   Mounted by screener.html (فلترة الأسهم) and index.html (#/ind). */
(function(){
'use strict';
var FP={version:'1.0'};

var CFG={
  cutStart:10,      /* pass at least this many of the 12 conditions */
  minNames:5,       /* if fewer names pass, the cut steps down until at least this many */
  minCut:7,
  maxNames:15,
  barCheck:'bar-check.json'
};

var WEIGHT={'ممتاز':4,'جيد جدا':3,'جيد':2,'مقبول':1.5,'ضعيف':0.75,'ضعيف جدا':0.5,'دليل غير كاف':1};
var WDEF=1;

/* ---------- small helpers ---------- */
function nv(x){ return (x===null||x===undefined||x===''||isNaN(Number(x)))?null:Number(x); }
function esc(s){ return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];}); }
function iso(t){ return '\u2066'+t+'\u2069'; }
function n(x,d){ var v=nv(x); if(v===null) return '—'; return iso(v.toLocaleString('en-US',{minimumFractionDigits:(d==null?0:d),maximumFractionDigits:(d==null?2:d)})); }
function pc(x,d){ var v=nv(x); if(v===null) return '—'; return iso((v>0?'+':(v<0?'−':''))+Math.abs(v).toLocaleString('en-US',{minimumFractionDigits:(d==null?2:d),maximumFractionDigits:(d==null?2:d)})+'%'); }
function mil(x){ var v=nv(x); if(v===null) return '—'; var a=Math.abs(v), t;
  if(a>=1e9) t=iso((v/1e9).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}))+' مليار';
  else if(a>=1e6) t=iso((v/1e6).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}))+' مليون';
  else if(a>=1e3) t=iso((v/1e3).toLocaleString('en-US',{minimumFractionDigits:1,maximumFractionDigits:1}))+' ألف';
  else t=iso(v.toLocaleString('en-US',{maximumFractionDigits:0}));
  return t; }
function dTag(d){ d=String(d||''); return d.length>=10?('\u2066'+d.slice(8,10)+'/'+d.slice(5,7)+'\u2069'):''; }
function jget(p){ return fetch(p).then(function(r){ if(!r.ok) throw new Error(p+' HTTP '+r.status); return r.json(); }).catch(function(){ return null; }); }

/* ---------- the twelve conditions ----------
   Each is one filter the tab already offers, read in its rising direction. `crit` is the
   provider criterion on the criteria page it belongs to, when one exists; its measured
   grade sets the weight (see weightsFor). */
var CONDS=[
 {id:'sma50',  crit:'Ma', ar:'الإغلاق فوق متوسط 50',
  test:function(r){ return r.price!=null&&r.sma50!=null&&r.price>r.sma50; },
  val:function(r){ return n(r.price,2)+' فوق '+n(r.sma50,2); }},
 {id:'sma200', crit:null, ar:'الإغلاق فوق متوسط 200',
  test:function(r){ return r.price!=null&&r.sma200!=null&&r.price>r.sma200; },
  val:function(r){ return n(r.price,2)+' فوق '+n(r.sma200,2); }},
 {id:'align',  crit:null, ar:'متوسط 50 فوق متوسط 200',
  test:function(r){ return r.sma50!=null&&r.sma200!=null&&r.sma50>r.sma200; },
  val:function(r){ return n(r.sma50,2)+' مقابل '+n(r.sma200,2); }},
 {id:'adx',    crit:'AverageDirectionalIndex', ar:'ADX(14) 20 أو أكتر',
  test:function(r){ return r.adx!=null&&r.adx>=20; },
  val:function(r){ return 'ADX '+n(r.adx,1); }},
 {id:'rsi',    crit:'RelativeStrengthIndex', ar:'RSI(14) بين 50 و75',
  test:function(r){ return r.rsi!=null&&r.rsi>=50&&r.rsi<=75; },
  val:function(r){ return 'RSI '+n(r.rsi,1); }},
 {id:'m1',     crit:'Performance', ar:'أداء الشهر موجب',
  test:function(r){ return r.perf_1m!=null&&r.perf_1m>0; },
  val:function(r){ return pc(r.perf_1m); }},
 {id:'m3',     crit:null, ar:'أداء 3 شهور موجب',
  test:function(r){ return r.perf_3m!=null&&r.perf_3m>0; },
  val:function(r){ return pc(r.perf_3m); }},
 {id:'y1',     crit:null, ar:'أداء السنة موجب',
  test:function(r){ return r.perf_1y!=null&&r.perf_1y>0; },
  val:function(r){ return pc(r.perf_1y); }},
 {id:'near',   crit:null, ar:'جوه 10% من أعلى قمة 52 أسبوع',
  test:function(r){ return r.dist_52w!=null&&r.dist_52w>=-10; },
  val:function(r){ return pc(r.dist_52w)+' من القمة'; }},
 {id:'relvol', crit:'RelativeVolume', ar:'حجم نسبي 1 أو أكتر',
  test:function(r){ return r.relvol!=null&&r.relvol>=1; },
  val:function(r){ return '×'+n(r.relvol,2); }},
 {id:'turn',   crit:'VolumePrice', ar:'قيمة تداول 5 مليون جنيه أو أكتر',
  test:function(r){ return r.turnover!=null&&r.turnover>=5e6; },
  val:function(r){ return mil(r.turnover)+' جنيه'; }},
 {id:'tech',   crit:'TechnicalRating', ar:'التقييم الفني +0.1 أو أعلى',
  test:function(r){ return r.tech!=null&&r.tech>=0.1; },
  val:function(r){ return 'التقييم '+n(r.tech,2); }}
];

/* ---------- weights ----------
   A condition whose criterion has a measured grade on the criteria page carries that grade's
   weight; a condition with no measured grade counts 1, like every other ungraded one. The map
   is a stated convention, not a figure: no measured number is invented or moved. */
function weightsFor(crit){
  if(!crit||!crit.g) return {w:WDEF,g:null};
  var w=WEIGHT[crit.g];
  return (w==null)?{w:WDEF,g:crit.g}:{w:w,g:crit.g};
}

/* ---------- strength reading ----------
   The platform's own five readings that the filter file can support: SuperTrend, Ichimoku,
   CCI(20), close above SMA50, value-area breakout, against the bearish divergence. ADX is
   left out here because its reading needs +DI/−DI and those are not in screener.json. */
function strengthOf(row,sig){
  if(!sig) return null;
  var ag=[],an=[],st=sig.st||{},ik=sig.ik||{},c=nv(sig.cci);
  if(st.d===1) ag.push('سوبر ترند'); else if(st.d===-1) an.push('سوبر ترند');
  if(ik.s==='up') ag.push('إيشيموكو'); else if(ik.s==='down') an.push('إيشيموكو');
  if(c!=null&&c>100) ag.push('CCI'); else if(c!=null&&c<-100) an.push('CCI');
  if(row&&row.price!=null&&row.sma50!=null) (row.price>row.sma50?ag:an).push('فوق متوسط 50');
  if(sig.va) ag.push('منطقة القيمة');
  if(sig.div) an.push('دايفرجنس');
  var lvl=(ag.length>=3&&an.length===0)?'قوي':((ag.length>=2&&an.length<=1)?'متوسط':'ضعيف');
  return {ag:ag,an:an,lvl:lvl,cls:(lvl==='قوي'?'q':(lvl==='متوسط'?'m':'d')),total:5};
}

/* ---------- the list ---------- */
function compute(D){
  var S=D.screener;
  if(!S||!S.fields||!S.rows) return {error:'ملف الفلاتر مش موجود',asof:null,list:[],cut:CFG.cutStart};
  var F=S.fields, rows=S.rows.map(function(a){ var o={}; for(var i=0;i<F.length;i++) o[F[i]]=a[i]; return o; });
  var CR={}, LN={}; ((D.criteria&&D.criteria.fields)||[]).forEach(function(f){ CR[f.id]=f; if(f&&f.line) LN[f.id]=String(f.line); });
  /* the filters file may carry one line per field too: fields[i] -> lines[i] or fields[i].line */
  try{ (S.lines||[]).forEach(function(x,i){ var k=S.fields[i]; if(k&&x&&!LN[k]) LN[k]=String(x); }); }catch(e){}
  try{ (S.fields||[]).forEach(function(k,i){ var f2=(S.field_meta||[])[i]; if(f2&&f2.line&&!LN[k]) LN[k]=String(f2.line); }); }catch(e){}
  var W={}, TW=0;
  CONDS.forEach(function(c){ var x=weightsFor(c.crit?CR[c.crit]:null); W[c.id]=x.w; TW+=x.w; });
  var bad={}, BC=D.barcheck||{};
  (BC.quarantined||[]).forEach(function(q){ var t=(q&&q.t)?q.t:q; if(t) bad[t]=1; });  /* the file has carried both a ticker list and a list of objects */
  Object.keys(BC.weak||{}).forEach(function(t){ bad[t]=1; });
  (BC.reported_for_repair||[]).forEach(function(x){ if(x&&x.t) bad[x.t]=1; });
  var SIG=(D.signals&&D.signals.tickers)||{};
  var picks={}, indRows=((D.indicators&&D.indicators.indicators)||[]);
  indRows.forEach(function(ind){
    (ind.picks||[]).forEach(function(p){ if(!p||!p.t) return;
      (picks[p.t]=picks[p.t]||[]).push({name:ind.name,ex5:(ind.stats||{}).ex5,why:p.why||''}); });
  });
  var logoids={};
  rows.forEach(function(r){ var t=String(r.ticker||''); if(t&&r.logoid) logoids[t]=String(r.logoid); });
  var out=[], skipped=0;
  rows.forEach(function(r){
    var t=String(r.ticker||'');
    if(!t) return;
    if(bad[t]){ skipped++; return; }
    if(!nv(r.volume)||!nv(r.turnover)){ skipped++; return; }
    if(!/^[A-Z0-9]{2,8}$/.test(t)){ skipped++; return; }
    var passed=[], cnt=0, sc=0;
    CONDS.forEach(function(c){ var ok=false; try{ ok=!!c.test(r); }catch(e){ ok=false; }
      passed.push({id:c.id,ok:ok,val:c.val(r)}); if(ok){ cnt++; sc+=W[c.id]; } });
    out.push({t:t,row:r,cnt:cnt,score:Math.round(sc*100)/100,passed:passed,
              st:strengthOf(r,SIG[t]),picks:picks[t]||[]});
  });
  out.sort(function(a,b){
    if(b.score!==a.score) return b.score-a.score;
    if(b.cnt!==a.cnt) return b.cnt-a.cnt;
    var da=nv(a.row.dist_52w), db=nv(b.row.dist_52w);
    if(da!==db) return (da==null?999:da)-(db==null?999:db);
    return (nv(b.row.turnover)||0)-(nv(a.row.turnover)||0);
  });
  var cut=CFG.cutStart;
  function passing(k){ return out.filter(function(x){ return x.cnt>=k; }); }
  while(cut>CFG.minCut && passing(cut).length<CFG.minNames) cut--;
  var list=passing(cut).slice(0,CFG.maxNames);
  return {error:null, asof:S.asof||null, universe:out.length, skipped:skipped, all:out,
          totalWeight:Math.round(TW*100)/100, weights:W, cut:cut, list:list,
          maxCnt:(out[0]?out[0].cnt:0), names:D.names, logos:D.logos, logoids:logoids,
          sigAsof:(D.signals&&D.signals.asof)||null,
          indAsof:(D.indicators&&D.indicators.asof)||null,
          critAsof:(D.criteria&&D.criteria.asof)||null,
          gradesAsof:(D.criteria&&D.criteria.grades_asof)||null,
          indTotal:indRows.length};
}

/* ---------- styles ---------- */
var CSS=[
'.fp{background:#fff;border:1px solid #dbe3ef;border-radius:14px;padding:14px 14px 12px;margin:14px 0;font-family:"Segoe UI","Noto Kufi Arabic",Tahoma,system-ui,sans-serif;color:#111418}',
'.fp *{box-sizing:border-box}',
'.fp h3.fp-h{font-size:15px;margin:0 0 3px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}',
'.fp .fp-meta{font-size:11.5px;color:#5b6472;line-height:1.85}',
'.fp .fp-meta b{color:#111418;font-weight:600}',
'.fp .fp-rule{margin:9px 0 0;background:#f7fafd;border:1px solid #e2ebf6;border-radius:10px;padding:9px 11px;font-size:11.5px;line-height:1.95;color:#374151}',
'.fp .fp-rule b{color:#1d4ed8}',
'.fp .fp-cgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px 12px;margin-top:6px}',
'@media (max-width:760px){.fp .fp-cgrid{grid-template-columns:repeat(2,minmax(0,1fr))}}',
'@media (max-width:430px){.fp .fp-cgrid{grid-template-columns:1fr}}',
'.fp .fp-cgline{display:block;flex-basis:100%;font-size:10.5px;color:#787b86;line-height:1.75;margin:1px 0 4px}',
'.fp .fp-cg{font-size:10.5px;color:#4b5563;line-height:1.6;display:flex;gap:5px;align-items:baseline}',
'.fp .fp-cg i{font-style:normal;color:#9aa4b2;font-variant-numeric:tabular-nums;flex:0 0 auto}',
'.fp .fp-rows{margin-top:11px;display:flex;flex-direction:column;gap:5px}',
'.fp .fp-row{display:grid;grid-template-columns:22px 30px minmax(0,1fr) 76px 70px 84px 92px;gap:6px;align-items:center;background:#fff;border:1px solid #e6ebf2;border-radius:10px;padding:7px 9px;cursor:pointer;text-align:start;font:inherit;color:inherit;width:100%}',
'.fp .fp-row:hover{border-color:#bcd3f2;background:#fbfdff}',
'.fp .fp-row.on{border-color:#1d4ed8;background:#f5f9ff}',
'@media (max-width:640px){'
+'.fp .fp-row{grid-template-columns:18px 30px minmax(0,1fr) auto auto;grid-template-areas:"rk lg tkw px ch" "rk lg tkw vt vt" "st st st st st";column-gap:5px;row-gap:5px;align-content:center;min-height:74px;padding:9px 10px}'
+'.fp .fp-row .fp-rk{grid-area:rk}.fp .fp-row .fp-lg{grid-area:lg;margin:0}.fp .fp-row .fp-tkw{grid-area:tkw}'
+'.fp .fp-row .fp-px{grid-area:px}.fp .fp-row .fp-ch{grid-area:ch;justify-self:end;display:inline-flex;align-items:center;gap:3px;padding:2px 7px;border-radius:999px;background:#f3f6fa;font-size:11px}'
+'.fp .fp-row .fp-ch.up{background:#e9f7ee;color:#0f6b2e}.fp .fp-row .fp-ch.dn{background:#fbeceb;color:#a51b12}.fp .fp-row .fp-ch.fl{background:#f4f5f7}'
+'.fp .fp-row .fp-vt{grid-area:vt;align-items:flex-end;gap:2px}.fp .fp-row .fp-vt b{font-size:12px}.fp .fp-row .fp-bar{width:64px}'
+'.fp .fp-row .fp-st{grid-area:st;justify-self:start;border:0;background:transparent;padding:0;font-size:10.5px;font-weight:600;color:#6b7280;line-height:1.65;white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;text-align:start}'
+'.fp .fp-row .fp-st.q{color:#0f6b2e}.fp .fp-row .fp-st.m{color:#8a6d1f}.fp .fp-row .fp-st.n{color:#9aa4b2}'
+'}',
'.fp .fp-rk{font-size:11px;color:#8a93a0;font-variant-numeric:tabular-nums;text-align:center}',
'.fp .fp-row:nth-child(-n+3) .fp-rk{color:#1d4ed8;font-weight:700}',
'.fp .fp-lg{position:relative;width:30px;height:30px;border-radius:8px;background:#f1f4f9;border:1px solid #e6ebf2;display:flex;align-items:center;justify-content:center;overflow:hidden;flex:0 0 auto}',
'.fp .fp-lg img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;background:#fff}',
'.fp .fp-lg span{font-size:10px;font-weight:700;color:#5b6472;letter-spacing:.3px}',
'.fp .fp-tkw{min-width:0;display:flex;flex-direction:column;line-height:1.35}',
'.fp .fp-tkw b{font-size:12.5px;direction:ltr;unicode-bidi:isolate;text-align:start}',
'.fp .fp-tkw i{font-style:normal;font-size:10.5px;color:#5b6472;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
'.fp .fp-px{font-size:12px;font-variant-numeric:tabular-nums;text-align:end}',
'.fp .fp-ch{font-size:11.5px;font-variant-numeric:tabular-nums;text-align:end;font-weight:700}',
'.fp .fp-ch.up{color:#146c2e}.fp .fp-ch.dn{color:#a51b12}.fp .fp-ch.fl{color:#6b7280;font-weight:400}',
'.fp .fp-vt{display:flex;flex-direction:column;gap:3px;align-items:stretch}',
'.fp .fp-vt b{font-size:12px;font-variant-numeric:tabular-nums;text-align:center}',
'.fp .fp-vt b em{font-style:normal;color:#8a93a0;font-weight:400;font-size:10.5px}',
'.fp .fp-bar{display:block;height:4px;border-radius:2px;background:#e9eef5;overflow:hidden}',
'.fp .fp-bar b{display:block;height:100%;background:linear-gradient(90deg,#1d4ed8,#3f8ae0);border-radius:2px}',
'.fp .fp-st{font-size:10px;font-weight:700;padding:3px 8px;border-radius:999px;border:1px solid;text-align:center;white-space:nowrap}',
'.fp .fp-st.q{background:#e7f6ec;border-color:#b7e4c7;color:#0f6b2e}',
'.fp .fp-st.m{background:#fdf7e3;border-color:#f0e0b8;color:#8a6d1f}',
'.fp .fp-st.d{background:#f4f5f7;border-color:#e4e7ec;color:#5b6472}',
'.fp .fp-st.n{background:#f6f7f9;border-color:#e4e7ec;color:#9aa4b2;font-weight:400}',
'.fp .fp-det{margin:0 0 4px;border:1px solid #dbe3ef;border-radius:10px;background:#fbfcfe;padding:11px 12px}',
'.fp .fp-dh{display:flex;align-items:center;gap:9px;flex-wrap:wrap;margin-bottom:8px}',
'.fp .fp-dh .fp-lg{width:38px;height:38px;border-radius:10px}',
'.fp .fp-dh b{font-size:14px;direction:ltr;unicode-bidi:isolate}',
'.fp .fp-dh i{font-style:normal;font-size:11.5px;color:#5b6472}',
'.fp .fp-sec{font-size:11px;font-weight:700;color:#1d4ed8;margin:10px 0 5px}',
'.fp .fp-clist{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:3px 14px}',
'@media (max-width:640px){.fp .fp-clist{grid-template-columns:1fr}}',
'.fp .fp-c{font-size:11px;line-height:1.7;display:flex;gap:6px;align-items:baseline;color:#374151}',
'.fp .fp-c .m{flex:0 0 auto;font-weight:700;width:11px;text-align:center}',
'.fp .fp-c.ok .m{color:#146c2e}.fp .fp-c.no .m{color:#c3c9d2}',
'.fp .fp-c.no{color:#8a93a0}',
'.fp .fp-c .v{margin-inline-start:auto;color:#6b7280;font-size:10.5px;font-variant-numeric:tabular-nums;white-space:nowrap}',
'.fp .fp-wt{font-size:9.5px;border:1px solid #e4e7ec;border-radius:999px;padding:0 5px;color:#8a93a0;white-space:nowrap}',
'.fp .fp-rd{font-size:11.5px;line-height:1.95;color:#374151}',
'.fp .fp-rd b{color:#111418}',
'.fp .fp-kv{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px 10px;font-size:11px;margin-top:6px}',
'@media (max-width:640px){.fp .fp-kv{grid-template-columns:repeat(2,minmax(0,1fr))}}',
'.fp .fp-kv div{background:#fff;border:1px solid #e9eef5;border-radius:8px;padding:5px 7px;line-height:1.5}',
'.fp .fp-kv span{display:block;color:#8a93a0;font-size:10px}',
'.fp .fp-kv b{font-variant-numeric:tabular-nums;font-weight:600}',
'.fp .fp-foot{font-size:10.5px;color:#6b7280;line-height:1.9;margin-top:10px;border-top:1px solid #eef1f5;padding-top:8px}',
'.fp .fp-foot b{color:#374151}',
'.fp .fp-link{display:inline-block;margin-top:8px;font-size:11.5px;color:#1d4ed8;text-decoration:none;border:1px solid #cfe0f8;border-radius:999px;padding:4px 11px;background:#f7fbff}',
'.fp .fp-link:hover{background:#eef4fd}',
'.fp .fp-empty{font-size:12px;color:#5b6472;line-height:1.9;padding:6px 2px}',
'.fp .fp-err{background:#fdecec;border:1px solid #fbd5d5;color:#a51b12;border-radius:10px;padding:9px 11px;font-size:12px}',
'.fp .fpo-chip{font-style:normal;display:inline-block;font-size:10px;color:#1d4ed8;background:#eef4fd;border:1px solid #dbe7f8;border-radius:999px;padding:1px 8px;margin:0 0 3px 4px}',
'.fp .fpo-why{grid-column:3/7;font-size:10.5px;line-height:1.9;color:#5b6472}',
'.fp .fpo-also{font-size:10px;color:#8a93a0;display:block;line-height:1.7}',
'.fp .fpo-row{display:grid;grid-template-columns:22px 30px minmax(0,1fr) 66px 60px 118px;gap:3px 10px;align-items:center;background:#fff;border:1px solid #e6ebf2;border-radius:10px;padding:7px 9px;cursor:pointer;text-align:start;font:inherit;color:inherit;width:100%}',
'.fp .fpo-row:hover{border-color:#bcd3f2;background:#fbfdff}',
'.fp .fpo-row.t0{border-color:#cbe7d6;background:#fbfefc}',
'.fp .fpo-f{display:flex;flex-direction:column;align-items:center;line-height:1.25}',
'.fp .fpo-f b{font-size:12.5px;font-variant-numeric:tabular-nums}',
'.fp .fpo-f em{font-style:normal;font-size:9.5px;color:#8a93a0}',
'.fp .fpo-i{display:flex;flex-direction:column;align-items:center;gap:2px}',
'.fp .fpo-i em{font-style:normal;font-size:9.5px;color:#6b7280;white-space:nowrap}',
'.fp .fpo-names{grid-column:3/7;font-size:10.5px;color:#6b7280;line-height:1.7;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}',
'.fp .fpo-names b{color:#374151;font-weight:600}',
'.fp .fpo-badge{font-size:9px;font-weight:700;color:#0f6b2e;background:#e7f6ec;border:1px solid #b7e4c7;border-radius:999px;padding:0 6px;white-space:nowrap}',
'.fp .fpo-note{font-size:10.5px;color:#6b7280;line-height:1.9;margin-top:8px}',
'.fp .fp-liq{font-size:11px;color:#1d4ed8;background:#eef4fd;border:1px solid #dbe7f8;border-radius:8px;padding:3px 9px;display:inline-block;margin:4px 0 6px}',
'.fp .fpo-lul{font-size:10.5px;color:#5b6472;background:#f7f9fc;border:1px solid #e6ebf2;border-radius:8px;padding:5px 9px;margin-top:8px;line-height:1.8}',
'.fp .fpo-w{font-size:10.5px;color:#8a5a00;background:#fff8e8;border:1px solid #f3e2bb;border-radius:8px;padding:5px 9px;margin-top:8px;line-height:1.8}',
'.fp .fpo-tier{display:flex;align-items:baseline;gap:8px;margin:10px 2px 5px;font-size:10.5px;color:#5b6472}',
'.fp .fpo-tier b{color:#1d4ed8;font-weight:700}',
'.fp .fpo-tier span{color:#8a93a0}',
'@media (max-width:760px){.fp .fpo-row{grid-template-columns:20px 28px minmax(0,1fr) 58px;grid-auto-rows:auto}.fp .fpo-i{grid-column:3/5;flex-direction:row;gap:8px;justify-content:flex-start}.fp .fpo-why,.fp .fpo-names{grid-column:2/5;white-space:normal}}'
].join('\n');

/* ---------- render ---------- */
function logoHTML(t,logos,logoids){
  var ini='<span>'+esc(String(t).slice(0,2))+'</span>';
  var src=logos&&logos[t];
  if(src) return '<span class="fp-lg">'+ini+'<img alt="" src="'+esc(src)+'" onerror="this.remove()"></span>';
  var lo=logoids&&logoids[t];
  if(lo) return '<span class="fp-lg">'+ini+'<img alt="" src="https://s3-symbol-logo.tradingview.com/'+encodeURIComponent(lo)+'--big.svg" onerror="this.remove()"></span>';
  return '<span class="fp-lg">'+ini+'</span>';
}
function nmOf(t,names){ var m=names&&names[t]; return (m&&m.ar)||''; }
function secOf(t,names,row){ var m=names&&names[t]; return (m&&m.sector_ar)||(row&&row.sector_ar)||(row&&row.sector)||''; }
function pctOf(v){ var x=nv(v); var a=(x==null||x===0)?'':(x>0?'▲ ':'▼ '); return iso(a+(x>0?'+':(x<0?'−':''))+Math.abs(x||0).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})+'%'); }
function chCls(v){ var x=nv(v); return (x==null||x===0)?'fl':(x>0?'up':'dn'); }

function headHTML(C,opts){
  var names=C.names, h='';
  h+='<h3 class="fp-h">'+esc(opts.title||'أقوى الأسهم بإجماع الفلاتر')+'</h3>';
  h+='<div class="fp-meta">جلسة <b>'+esc(dTag(C.asof))+'</b> · <b>'+C.list.length+'</b> سهم عدّوا <b>'+C.cut+'</b> شرط من '+CONDS.length+
     ' · من <b>'+C.universe+'</b> سهم بعد استبعاد '+C.skipped+' (بيانات مش سليمة أو مفيش تداول)'+
     ' · وزن الشرط الكامل <b>'+n(C.totalWeight,2)+'</b></div>';
  h+='<div class="fp-rule">'+
     '<b>القاعدة:</b> كل شرط تحت بيتحسب صوت للسهم، والترتيب بمجموع أوزان الشروط اللي عدّاها. الوزن <b>1</b> لكل شرط، إلا اللي معياره على صفحة المعايير عنده تقييم مقاس: وزنه يبقى تقييمه (ممتاز 4 · جيد جدا 3 · جيد 2 · مقبول 1.5 · ضعيف 0.75 · ضعيف جدا 0.5 · دليل غير كاف 1). اللي معياره مش مقاس بيحسب 1 زي أي شرط.<br>'+
     '<b>الترتيب:</b> مجموع الأوزان، وبعده عدد الشروط، وبعده الأقرب لأعلى قمة 52 أسبوع، وبعده أعلى قيمة تداول.<br>'+
     '<b>بصراحة:</b> ده إجماع فلاتر على قراية صعود من أرقام الجلسة — مش توصية، ومش وعد إن السهم هيصعد. الفلاتر بترتب وبتضيّق، والقرار قرارك.'+
     '<div class="fp-cgrid">';
  CONDS.forEach(function(c,i){
    var w=C.weights[c.id];
    var ln=(c.crit&&LN[c.crit])?LN[c.crit]:(LN[c.id]||'');
    h+='<div class="fp-cg"><i>'+(i+1)+'.</i><span>'+esc(c.ar)+'</span>'+(w!==1?('<span class="fp-wt">وزن '+n(w,2)+'</span>'):'')+
      (ln?('<span class="fp-cgline">'+esc(ln)+'</span>'):'')+'</div>';
  });
  h+='</div>';
  if(opts.mode!=='indicators') h+='<div style="margin-top:7px"><a class="fp-link" href="./index.html#/ind">نفس الأسماء دي في تاب المؤشرات، والمؤشرات بتقول رأيها فيهم</a></div>';
  h+='</div>';
  return h;
}

function rowHTML(x,i,logos,names,showSt,logoids){
  var r=x.row, cls=chCls(r.change);
  var h='<button type="button" class="fp-row" data-fp="'+esc(x.t)+'">';
  h+='<span class="fp-rk">'+(i+1)+'</span>';
  h+=logoHTML(x.t,logos,logoids);
  h+='<span class="fp-tkw"><b>'+esc(x.t)+'</b><i>'+esc(nmOf(x.t,names)||r.name_ar||r.name||'')+'</i></span>';
  h+='<span class="fp-px">'+n(r.price,2)+'</span>';
  h+='<span class="fp-ch '+cls+'">'+pctOf(r.change)+'</span>';
  h+='<span class="fp-vt"><b>'+iso(x.cnt+'/'+CONDS.length)+'</b><span class="fp-bar"><b style="width:'+Math.round(100*x.cnt/CONDS.length)+'%"></b></span></span>';
  if(showSt!==false){
    var s=x.st;
    h+=(s?('<span class="fp-st '+s.cls+'">'+esc(s.lvl)+' '+iso(s.ag.length+'/'+s.total)+'</span>'):'<span class="fp-st n">مفيش قراية</span>');
  } else h+='<span class="fp-st n">وزن '+n(x.score,2)+'</span>';
  h+='</button>';
  return h;
}

function cardHTML(x,C,opts){
  var r=x.row, names=C.names, h='<div class="fp-det">';
  h+='<div class="fp-dh">'+logoHTML(x.t,C.logos,C.logoids)+'<b>'+esc(x.t)+'</b><i>'+esc(nmOf(x.t,names)||r.name_ar||r.name||'')+'</i>'+
     (secOf(x.t,names,r)?('<i>· '+esc(secOf(x.t,names,r))+'</i>'):'')+'</div>';
  h+='<div class="fp-rd">عدّى <b>'+x.cnt+'</b> من '+CONDS.length+' شرط · الوزن <b>'+n(x.score,2)+'</b> من '+n(C.totalWeight,2)+
     ' · السعر <b>'+n(r.price,2)+'</b> · التغير <b>'+pctOf(r.change)+'</b></div>';
  h+='<div class="fp-sec">الشروط</div><div class="fp-clist">';
  x.passed.forEach(function(p,i){
    var c=CONDS[i], w=C.weights[c.id];
    h+='<div class="fp-c '+(p.ok?'ok':'no')+'"><span class="m">'+(p.ok?'✓':'✕')+'</span><span>'+esc(c.ar)+'</span>'+
       '<span class="v">'+esc(p.val)+'</span>'+(w!==1?('<span class="fp-wt">'+n(w,2)+'</span>'):'')+'</div>';
  });
  h+='</div>';
  h+='<div class="fp-sec">رأي المؤشرات</div><div class="fp-rd">';
  if(x.st){
    h+='<b>قراية القوة:</b> <span class="fp-st '+x.st.cls+'" style="display:inline-block">'+esc(x.st.lvl)+' '+iso(x.st.ag.length+'/'+x.st.total)+'</span> '+
       '<b>مع:</b> '+esc(x.st.ag.join('، ')||'مفيش')+' · <b>ضد:</b> '+esc(x.st.an.join('، ')||'مفيش')+
       '<div style="color:#6b7280;font-size:10.5px">خمس قراءات: سوبر ترند، إيشيموكو، CCI(20)، فوق متوسط 50، اختراق منطقة القيمة؛ وضدها الدايفرجنس'+
       (C.sigAsof?(' · قراءات '+dTag(C.sigAsof)):'')+'.</div>';
  } else h+='<span style="color:#6b7280">مفيش سلسلة إشارات كافية للسهم ده، فمفيش قراية قوة.</span>';
  if(x.picks.length){
    h+='<div style="margin-top:5px"><b>مؤشرات متقاسة اختارته:</b> '+x.picks.length+' — '+esc(x.picks.map(function(p){return p.name;}).join(' · '))+
       (C.indAsof?(' <span style="color:#6b7280">('+dTag(C.indAsof)+')</span>'):'')+'</div>';
  } else {
    h+='<div style="margin-top:5px"><b>مؤشرات متقاسة اختارته:</b> مفيش — محدش من الـ'+(C.indTotal||0)+' مؤشر المتقاس طلّع إشارة عليه في الجلسة دي.</div>';
  }
  h+='</div>';
  h+='<div class="fp-sec">أرقام السهم</div><div class="fp-kv">'+
     kv('RSI(14)',n(r.rsi,1))+kv('ADX(14)',n(r.adx,1))+kv('قيمة التداول',mil(r.turnover)+' جنيه')+kv('حجم نسبي','×'+n(r.relvol,2))+
     kv('من قمة 52 أسبوع',pc(r.dist_52w))+kv('أعلى 52 أسبوع',n(r.high_52w,2))+kv('قاع 52 أسبوع',n(r.low_52w,2))+kv('القيمة السوقية',mil(r.mcap)+' جنيه')+
     kv('مكرر الربحية',n(r.pe,1))+kv('مضاعف الدفترية',n(r.pb,2))+kv('العائد على حقوق الملكية',pc(r.roe))+kv('عائد الأرباح',pc(r.div_yield))+
     '</div>';
  var other=(opts.mode==='indicators')?['./screener.html','افتح قايمة الفلاتر كاملة']:['./index.html#/ind','شوف المؤشرات وتوافقها'];
  h+='<a class="fp-link" href="'+other[0]+'">'+other[1]+'</a>';
  h+='</div>';
  return h;
}
function kv(k,v){ return '<div><span>'+esc(k)+'</span><b>'+esc(v)+'</b></div>'; }

function footHTML(C,opts){
  var h='<div class="fp-foot">';
  if(C.gradesAsof){
    var gA=String(C.gradesAsof).slice(0,10), cA=String(C.critAsof||'').slice(0,10);
    h+='<br><b>درجات المعايير محسوبة على جلسة:</b> '+esc(gA)+' '+
       (cA&&cA!==gA?('<span style="color:#b45309">— أقدم من جلسة الملف ('+esc(cA)+')، يعني مش أرقام النهاردة</span>')
                  :'<span style="color:#6b7280">— نفس جلسة الملف</span>');
  }
  h+='<b>الأرقام من فين:</b> screener.json (سحب آخر جلسة) لشروط الفلاتر · criteria.json لتقييم المعايير · signals.json لقراية القوة · indicators.json للمؤشرات المتقاسة · bar-check.json للاستبعاد. مفيش رقم مكتوب في الصفحة من عندنا.';
  h+='<br><b>المستبعد:</b> السهم اللي عليه بلاغ في فحص البيانات، أو اللي تداوله صفر، أو الكود اللي مش رمز سهم — بيتشال قبل الترتيب، زي تاب الفلترة.';
  h+='<br><b>مش توصية:</b> الترتيب إجماع فلاتر على قراية صعود، مش ضمان إن السهم هيصعد.';
  h+='</div>';
  return h;
}

function render(el,C,opts){
  if(C.error){ el.innerHTML='<div class="fp"><div class="fp-err">'+esc(C.error)+'</div></div>'; return; }
  var showSt=(opts.mode==='indicators');
  var h='<div class="fp">'+headHTML(C,opts);
  if(!C.list.length){
    h+='<div class="fp-empty">مفيش سهم عدّى '+C.cut+' شروط في الجلسة دي. أعلى سهم عدّى '+C.maxCnt+' شروط.</div>';
  } else {
    h+='<div class="fp-rows">';
    C.list.forEach(function(x,i){
      h+='<div class="fp-item">'+rowHTML(x,i,C.logos,C.names,showSt,C.logoids)+
         '<div class="fp-detwrap" hidden>'+cardHTML(x,C,opts)+'</div></div>';
    });
    h+='</div>';
  }
  h+=footHTML(C,opts)+'</div>';
  el.innerHTML=h;
  var root=el.querySelector('.fp');
  if(!root) return;
  root.addEventListener('click',function(e){
    var b=e.target.closest?e.target.closest('.fp-row'):null;
    if(!b) return;
    e.preventDefault(); e.stopPropagation();
    var item=b.parentNode, det=item&&item.querySelector?item.querySelector('.fp-detwrap'):null;
    if(!det) return;
    var open=det.hasAttribute('hidden');
    if(open) det.removeAttribute('hidden'); else det.setAttribute('hidden','');
    if(open) b.classList.add('on'); else b.classList.remove('on');
  },true);
  if(opts.open){
    var items=root.querySelectorAll('.fp-item');
    for(var i=0;i<items.length;i++){
      var tk=items[i].querySelector('.fp-tkw b');
      if(tk&&tk.textContent===opts.open){ var btn=items[i].querySelector('.fp-row'); if(btn) btn.click(); break; }
    }
  }
}

/* ---------- public ---------- */
FP.mount=function(el,opts){
  if(!el) return;
  opts=opts||{};
  /* The screener-tab list (mode 'screener', #fpFilter) is retired: the one screen is
     «المنصة بتقول إيه» on the home page (mountOverview / #fpTop). The ranked list stays for
     the indicators tab (mode 'indicators', #fpInd), which is the indicators' own opinion. */
  if(opts.mode==='screener') return;
  try{
    if(!document.getElementById('fpCss')){
      var st=document.createElement('style'); st.id='fpCss'; st.appendChild(document.createTextNode(CSS));
      (document.head||document.documentElement).appendChild(st);
    }
    el.innerHTML='<div class="fp"><div class="fp-empty">بنجهّز قايمة الفلاتر…</div></div>';
    Promise.all([jget('screener.json'),jget('criteria.json'),jget(CFG.barCheck),jget('signals.json'),
                 jget('indicators.json'),jget('names_ar.json'),jget('logos_local.json')])
      .then(function(a){
        var D={screener:a[0],criteria:a[1],barcheck:a[2],signals:a[3],indicators:a[4],
               names:(a[5]&&a[5].names)||{},logos:a[6]||{}};
        if(FP.announceAsof) FP.announceAsof(D);
        render(el,compute(D),opts);
      })
      .catch(function(e){ el.innerHTML='<div class="fp"><div class="fp-err">قايمة الفلاتر مش راضية تحمّل: '+esc((e&&e.message)||e)+'</div></div>'; });
  }catch(e){}
};
FP.conditions=CONDS;
FP.load=function(){ return Promise.all([jget('screener.json'),jget('criteria.json'),jget(CFG.barCheck),jget('signals.json'),jget('indicators.json'),jget('names_ar.json'),jget('logos_local.json')]).then(function(a){ return {screener:a[0],criteria:a[1],barcheck:a[2],signals:a[3],indicators:a[4],names:(a[5]&&a[5].names)||{},logos:a[6]||{}}; }); };
FP.compute=compute;
/* tell the page which session each file it just read carries, so the page can say when one lags */
FP.announceAsof=function(D){
  try{
    var d={ 'screener.json':(D.screener||{}).asof, 'signals.json':(D.signals||{}).asof,
            'indicators.json':(D.indicators||{}).asof, 'criteria.json':(D.criteria||{}).asof };
    if(window.noteAsof){ for(var k in d) window.noteAsof(k,d[k]); }
    else { window.dispatchEvent(new CustomEvent('egx-asof',{detail:d})); }
  }catch(e){}
};



/* ---------- «المنصة بتقول إيه»: one screen, one filter list ----------
   Built on filters-shortlist.json — the measured filter list decides who is on the screen. For
   every name it adds the indicators' own reading. Nothing is scored or re-ranked by us: the row
   shows the filters the name passed, the reading with the names that agree and disagree, and the
   strong-combination badge when the shortlist carries one. */
function slRows(SL,ENR,SIG){
  var out=[], seen={};
  function add(st,sec){
    if(!st||!st.ticker||seen[st.ticker]) return;
    seen[st.ticker]=1;
    var r=ENR[st.ticker]||null;
    out.push({t:st.ticker, why:st.why||[], also:st.also||[], combo:!!st.strong_combo, sec:sec,
              r:r, st:strengthOf(r||{},SIG[st.ticker])});
  }
  ((SL.section1&&SL.section1.stocks)||[]).forEach(function(s){ add(s,1); });
  ((SL.section2&&SL.section2.stocks)||[]).forEach(function(s){ add(s,2); });
  function lv(x){ return x.st?(x.st.lvl==='قوي'?0:(x.st.lvl==='متوسط'?1:2)):3; }
  out.sort(function(a,b){
    if(a.sec!==b.sec) return a.sec-b.sec;
    if(a.combo!==b.combo) return a.combo?-1:1;
    if(lv(a)!==lv(b)) return lv(a)-lv(b);
    return String(a.t)<String(b.t)?-1:(String(a.t)>String(b.t)?1:0);
  });
  return out;
}

function slRowHTML(o,i,C,names){
  var x=o, r=x.r||{}, cls=chCls(r.change);
  var h='<div class="fpo-row'+(x.combo?' t0':'')+'" data-open="'+esc(x.t)+'" role="button" tabindex="0">';
  h+='<span class="fp-rk">'+(i+1)+'</span>';
  h+=logoHTML(x.t,C.logos,C.logoids);
  h+='<span class="fp-tkw"><b>'+esc(x.t)+'</b>'+(x.combo?('<span class="fpo-badge">تركيبة قوية</span>'):'')+
     '<i>'+esc(nmOf(x.t,names)||r.name_ar||r.name||'')+'</i></span>';
  h+='<span class="fp-px">'+n(r.price,2)+'</span>';
  h+='<span class="fp-ch '+cls+'">'+pctOf(r.change)+'</span>';
  if(x.st){
    h+='<span class="fpo-i"><span class="fp-st '+x.st.cls+'">'+esc(x.st.lvl)+'</span><em>معاه '+x.st.ag.length+' · ضده '+x.st.an.length+'</em></span>';
  } else {
    h+='<span class="fpo-i"><span class="fp-st n">مفيش قراية</span><em>مفيش سلسلة إشارات</em></span>';
  }
  var chips=(x.why||[]).map(function(w){ return '<em class="fpo-chip">'+esc(w)+'</em>'; }).join('');
  var also=(x.also&&x.also.length)?('<span class="fpo-also">وأيضًا: '+esc(x.also.join(' · '))+'</span>'):'';
  h+='<span class="fpo-why">'+chips+also+'</span>';
  if(x.st){
    h+='<span class="fpo-names" title="'+esc('مع: '+(x.st.ag.join('، ')||'مفيش')+' · ضد: '+(x.st.an.join('، ')||'مفيش'))+'"><b>مع:</b> '+
       esc(x.st.ag.join('، ')||'مفيش')+' · <b>ضد:</b> '+esc(x.st.an.join('، ')||'مفيش')+'</span>';
  } else {
    h+='<span class="fpo-names">مفيش إشارات كافية للمؤشرات على السهم ده.</span>';
  }
  h+='</div>';
  return h;
}

function ovHTML(SL,C,SIG,opts){
  var rows=slRows(SL,C.enrich,SIG);
  var combo=SL.strong_combo||{};
  var nCombo=rows.filter(function(x){return x.combo;}).length;
  var tapeD=String(SL.asof||'').slice(0,10), sigD=String(C.sigAsof||'').slice(0,10);
  var h='<h3 class="fp-h">'+esc(opts.title||'المنصة بتقول إيه')+'</h3>';
  h+='<div class="fp-meta">قايمة الفلاتر على جلسة <b>'+esc(dTag(tapeD))+'</b> · <b>'+rows.length+'</b> سهم'+
     (nCombo?(' · <b>'+nCombo+'</b> بشارة تركيبة قوية'):'')+
     (sigD&&sigD!==tapeD?(' · قراية المؤشرات من جلسة <b>'+esc(dTag(sigD))+'</b>'):'')+'</div>';
  var liq=/liqu?id[^()]*\((\d+)\s*of\s*(\d+)/i.exec(String(SL.note||''));
  if(liq) h+='<div class="fp-liq">الأسهم السائلة فقط ('+iso(liq[1])+' من '+iso(liq[2])+')</div>';
  h+='<div class="fp-rule"><b>الفلاتر المتقاسة هي اللي اختارت الأسهم دي، مش ترتيب من عندنا.</b> '+
     'كل صف بيوري الشروط اللي السهم عدّاها في قايمة الفلاتر، وجنبها رأي المؤشرات: '+
     '<b>قوي</b> = 3 على الأقل معاه ومفيش ولا واحد ضده، <b>متوسط</b> = 2 على الأقل معاه ومش أكتر من واحد ضده، غير كده <b>ضعيف</b>. '+
     'السهم اللي مفيش له سلسلة إشارات مكتوب «مفيش قراية» ومش محسوب صفر. '+
     (combo.rule?('الشارة <b>'+esc(combo.badge||'تركيبة قوية')+'</b>: '+esc(combo.rule)+'. '):'')+
     '<b>الترتيب:</b> صاحب الشارة الأول، وبعده قراية المؤشرات (قوي ثم متوسط ثم ضعيف ثم مفيش قراية). '+
     '<b>اتفاق الفلاتر والمؤشرات وصف لما الاتنين بيشوفوه، مش توصية.</b></div>';
  if(!rows.length){ h+='<div class="fp-empty">قايمة الفلاتر فاضية على الجلسة دي.</div>'; }
  else{
    var secNow=0, k=0;
    rows.forEach(function(o){
      if(o.sec!==secNow){
        secNow=o.sec; k=0;
        var secObj=(secNow===1?SL.section1:SL.section2)||{};
        var cnt=rows.filter(function(y){ return y.sec===secNow; }).length;
        h+='<div class="fpo-tier"><b>'+esc(secObj.title||(secNow===1?'اختراق مؤكد':'مرشحين'))+'</b><span>'+cnt+' أسهم</span></div>';
      }
      h+=slRowHTML(o,k,C,opts.names); k++;
    });
  }
  if(combo.line_under_list) h+='<div class="fpo-lul">'+esc(combo.line_under_list)+'</div>';
  var EX=(SL.excluded_by_warnings||[]).filter(function(x){ return x&&x.ticker; });
  if(EX.length){
    var reasons=[]; EX.forEach(function(x){ var w=String(x.why||''); if(w&&reasons.indexOf(w)<0) reasons.push(w); });
    h+='<div class="fpo-w">اتشالوا بالتحذيرات: '+EX.map(function(x){ return esc(x.ticker); }).join(' · ')+
       (reasons.length?(' ('+esc(reasons.join(' · '))+')'):'')+'</div>';
  }
  h+='<div class="fpo-note">دوس على أي سهم يفتح بطاقته. الشروط كاملة في تاب فلترة الأسهم، وتفاصيل كل مؤشر في تاب المؤشرات.</div>';
  h+='<div class="fp-foot"><b>الأرقام من فين:</b> filters-shortlist.json (قايمة الفلاتر المتقاسة) · screener.json (السعر والاسم واللوجو) · signals.json (قراية القوة). '+
     'مفيش رقم مكتوب هنا، ومفيش درجة مركّبة من عندنا.</div>';
  return '<div class="fp">'+h+'</div>';
}

FP.mountOverview=function(el,opts){
  if(!el) return;
  opts=opts||{};
  try{
    if(!document.getElementById('fpCss')){
      var st=document.createElement('style'); st.id='fpCss'; st.appendChild(document.createTextNode(CSS));
      (document.head||document.documentElement).appendChild(st);
    }
    el.innerHTML='<div class="fp"><div class="fp-empty">بنجهّز قراية المنصة…</div></div>';
    Promise.all([jget('filters-shortlist.json'),jget('screener.json'),jget('signals.json'),
                 jget('names_ar.json'),jget('logos_local.json')])
      .then(function(a){
        var SL=a[0];
        if(!SL){ el.innerHTML='<div class="fp"><div class="fp-err">قايمة الفلاتر (filters-shortlist.json) مش موجودة دلوقتي.</div></div>'; return; }
        var S=a[1], F=(S&&S.fields)||[], rows=(S&&S.rows)||[], enrich={}, logoids={};
        rows.forEach(function(rr){
          var o={}; for(var i=0;i<F.length;i++) o[F[i]]=rr[i];
          var t=String(o.ticker||''); if(!t) return;
          enrich[t]={price:o.price,change:o.change,sma50:o.sma50,name_ar:o.name_ar,name:o.name,logoid:o.logoid};
          if(o.logoid) logoids[t]=String(o.logoid);
        });
        var C={enrich:enrich,logos:a[4]||{},logoids:logoids,
               sigAsof:(a[2]&&a[2].asof)||null,
               names:(a[3]&&a[3].names)||{}};
        opts.names=C.names;
        el.innerHTML=ovHTML(SL,C,(a[2]&&a[2].tickers)||{},opts);
      })
      .catch(function(e){ el.innerHTML='<div class="fp"><div class="fp-err">القسم مش راضي يتحمّل: '+esc((e&&e.message)||e)+'</div></div>'; });
  }catch(e){}
};

if(typeof window!=='undefined') window.FILTER_PICKS=FP;
})();
