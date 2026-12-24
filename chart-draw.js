/* أدوات الرسم على الشارت — طبقة فوق الشموع الموجودة. مبتغيّرش أي فريم ولا مؤشر ولا رقم. */
(function(){
'use strict';
var EG=window.EGXDRAW;
if(!EG){ return; }
var S=EG.S, cv=EG.cv;
var wrap=cv.parentNode;

/* ---------- style ---------- */
var st=document.createElement('style');
st.textContent=
'.dbar{display:flex;align-items:center;gap:4px;padding:6px 8px;border-bottom:1px solid var(--tv-line);background:#181c25;overflow-x:auto;overflow-y:hidden;-webkit-overflow-scrolling:touch;scrollbar-width:none}'+
'.dbar::-webkit-scrollbar{display:none}'+
'.db{flex:0 0 auto;display:inline-flex;align-items:center;gap:4px;font-family:inherit;font-size:11.5px;font-weight:600;color:#b2b5be;background:none;border:1px solid transparent;border-radius:6px;padding:5px 8px;line-height:1;cursor:pointer;white-space:nowrap}'+
'.db svg{width:13px;height:13px;display:block;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}'+
'.db:active{background:#232733}'+
'.db.on{background:#2962ff;color:#fff;border-color:#2962ff}'+
'.db.warn.on{background:#8a5a00;border-color:#8a5a00;color:#ffe0a3}'+
'.dsep{flex:0 0 auto;width:1px;height:18px;background:#2a2e39;margin:0 3px}'+
'.dstat{padding:3px 9px 5px;font-size:11px;color:#787b86;border-bottom:1px solid var(--tv-line);background:#181c25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;direction:rtl;min-height:18px}'+
'.dstat b{color:#d1d4dc;font-weight:700}'+
'#dov{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:0;touch-action:none}'+
'.dfib{display:flex;gap:6px;align-items:center;padding:5px 9px;background:#1b1f29;border-bottom:1px solid var(--tv-line);overflow-x:auto;font-size:11px;color:#b2b5be;scrollbar-width:none}'+
'.dfib[hidden]{display:none}'+
'.dfib::-webkit-scrollbar{display:none}'+
'.dfib .dlab{flex:0 0 auto;color:#787b86}'+
'.dw{position:absolute;left:8px;bottom:8px;z-index:3;background:rgba(19,23,34,.92);border:1px solid #2a2e39;border-radius:8px;padding:6px 8px;font-size:10.5px;line-height:1.55;color:#b2b5be;direction:rtl;pointer-events:none;max-width:calc(100% - 16px)}'+
'.dw[hidden]{display:none}'+
'.dw b{color:#d1d4dc;font-weight:700}'+
'.dw .n{direction:ltr;unicode-bidi:isolate;color:#e8eaed}'+
'.dw .up{color:#26a69a}.dw .dn{color:#ef5350}'+
'.dfib input{flex:0 0 auto;font-family:inherit;font-size:11px;background:#131722;color:#d1d4dc;border:1px solid #2a2e39;border-radius:5px;padding:3px 6px;width:180px;direction:ltr;text-align:left}'+
'.cwrap .leg{z-index:2}';
document.head.appendChild(st);

/* ---------- toolbar ---------- */
var TOOLS=[
 {k:'cursor',ar:'مؤشر',ic:'M3 2l7 11 1.6-4.4L16 7 3 2z'},
 {k:'tl',ar:'اتجاه',ic:'M2.5 12.5 13.5 3.5'},
 {k:'hl',ar:'أفقي',ic:'M2.5 8h11'},
 {k:'hr',ar:'شعاع أفقي',ic:'M2.5 8h11M11.5 5.5 14 8l-2.5 2.5'},
 {k:'vl',ar:'رأسي',ic:'M8 2.5v11'},
 {k:'ray',ar:'شعاع',ic:'M3 12.5 13 4M9.5 3.5 13.5 3.5 13.5 7.5'},
 {k:'ext',ar:'ممتد',ic:'M2 13 14 3M2 3l1.5 1.5M2 3l1.5-1.5M14 13l-1.5-1.5M14 13l-1.5 1.5'},
 {k:'ch',ar:'قناة',ic:'M2.5 6.5 13.5 3.5M2.5 12 13.5 9'},
 {k:'fib',ar:'فيب',ic:'M2.5 13 13.5 3.5M2.5 8h11M2.5 10.6h11M2.5 6h11'},
 {k:'meas',ar:'قياس',ic:'M2.5 9.5 9.5 2.5l4 4-7 7zM5.6 6.4l1.4 1.4M7.6 4.4l1.4 1.4M3.6 8.4l1.4 1.4'}
];
var bar=document.createElement('div');
bar.className='dbar'; bar.id='dbar';
bar.setAttribute('role','toolbar'); bar.setAttribute('aria-label','أدوات الرسم');
function btn(k,ar,ic,cls){
 return '<button class="db'+(cls?' '+cls:'')+'" id="db_'+k+'" type="button" data-k="'+k+'" title="'+ar+'" aria-label="'+ar+'">'+
  (ic?'<svg viewBox="0 0 16 16" aria-hidden="true"><path d="'+ic+'"/></svg>':'')+'<span>'+ar+'</span></button>';
}
bar.innerHTML=TOOLS.map(function(t){return btn(t.k,t.ar,t.ic);}).join('')+
 '<span class="dsep"></span>'+
 btn('mag','مغناطيس','M4 2v6a4 4 0 0 0 8 0V2M4 5h3M9 5h3','warn')+
 btn('lock','قفل','M4.5 7V5a3.5 3.5 0 0 1 7 0v2M3.5 7h9v6.5h-9z','warn')+
 btn('hide','إخفاء','M2 8s2.4-4 6-4 6 4 6 4-2.4 4-6 4-6-4-6-4zM6.4 8a1.6 1.6 0 1 0 3.2 0','warn')+
 btn('del','امسح المحدد','M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5 5 14h6l.5-9.5','warn')+
 btn('clear','مسح الكل','M2.5 2.5l11 11M13.5 2.5l-11 11','warn')+
 '<span class="dsep"></span>'+
 btn('undo','تراجع','M6 4 2.5 7.5 6 11M2.5 7.5h7A3.5 3.5 0 0 1 13 11v1.5')+
 btn('redo','إعادة','M10 4l3.5 3.5L10 11M13.5 7.5h-7A3.5 3.5 0 0 0 3 11v1.5')+
 btn('dw','بيانات','M2.5 3.5h11v9h-11zM2.5 6.5h11M6 6.5v6')+
 btn('sc','سكيل','M2.5 13.5 6 6.5l3.2 4 2.4-6 2.4 9')+
 btn('cmp','مقارنة','M3 12V6M3 8l3-4 3 5 3-3v6');
var tvbar=document.querySelector('.tvbar');
var stat=document.createElement('div'); stat.className='dstat'; stat.id='dHint'; stat.textContent='مفيش أداة';
var cmpBox=document.createElement('div'); cmpBox.className='dfib'; cmpBox.id='dcmp'; cmpBox.hidden=true;
cmpBox.innerHTML='<span class="dlab">قارن مع</span><input id="dcmpTk" placeholder="كود السهم" autocomplete="off" aria-label="كود سهم المقارنة" style="width:110px">'+
 '<button class="db" id="dcmpGo" type="button">اعرض</button>'+
 '<button class="db" id="dcmpOff" type="button">شيل</button>';
var fibBox=document.createElement('div'); fibBox.className='dfib'; fibBox.id='dfib'; fibBox.hidden=true;
fibBox.innerHTML='<span class="dlab">ارتداد</span><input id="dfibR" inputmode="decimal" value="0, 23.6, 38.2, 50, 61.8, 78.6, 100" aria-label="مستويات الارتداد">'+
 '<span class="dlab">امتداد</span><input id="dfibE" inputmode="decimal" value="127.2, 161.8" aria-label="مستويات الامتداد">'+
 '<button class="db" id="dfibOk" type="button">تم</button>'+
 '<button class="db" id="dfibReset" type="button">أرقام صفحة الفيب</button>';
if(tvbar&&tvbar.parentNode){ tvbar.parentNode.insertBefore(cmpBox,tvbar.nextSibling); tvbar.parentNode.insertBefore(fibBox,tvbar.nextSibling); tvbar.parentNode.insertBefore(stat,tvbar.nextSibling); tvbar.parentNode.insertBefore(bar,tvbar.nextSibling); }
else { wrap.parentNode.insertBefore(cmpBox,wrap); wrap.parentNode.insertBefore(fibBox,wrap); wrap.parentNode.insertBefore(stat,wrap); wrap.parentNode.insertBefore(bar,wrap); }

/* ---------- overlay canvas ---------- */
var oc=document.createElement('canvas'); oc.id='dov'; oc.setAttribute('aria-hidden','true');
wrap.appendChild(oc);
var ox=oc.getContext('2d');

/* ---------- state ---------- */
var KEY='egxDraw_v1';
var cur=null, list=[], armed='cursor', mag=false, lockAll=false, hidden=false, sel=null, pending=[], drag=null, seq=1, meas=null;
var undoS={}, redoS={};
var COL='#2962ff', COL_S='#f0b90b';

function readAll(){
 try{ var r=JSON.parse(localStorage.getItem(KEY)||'{}'); return (r&&r.tickers)||{}; }catch(e){ return {}; }
}
function writeAll(o){
 try{ localStorage.setItem(KEY,JSON.stringify({v:1,tickers:o})); }catch(e){}
}
function saveList(){
 var all=readAll(); if(cur){ all[cur]=list; } writeAll(all);
}
function loadFor(tk){
 cur=tk; var all=readAll(); list=all[tk]||[]; sel=null; pending=[]; drag=null;
 if(!undoS[tk]) undoS[tk]=[]; if(!redoS[tk]) redoS[tk]=[];
}
function snap(){
 if(!cur) return;
 var st=undoS[cur]||(undoS[cur]=[]);
 st.push(JSON.stringify(list)); if(st.length>60) st.shift();
 redoS[cur]=[];
}
function undo(){
 var u=undoS[cur]; if(!u||!u.length){ hint('مفيش حاجة أترجع'); return; }
 var r=redoS[cur]||(redoS[cur]=[]); r.push(JSON.stringify(list));
 list=JSON.parse(u.pop()); sel=null; pending=[]; saveList(); paint(); hint('رجعت خطوة');
}
function redo(){
 var r=redoS[cur]; if(!r||!r.length){ hint('مفيش حاجة تتعاد'); return; }
 var u=undoS[cur]||(undoS[cur]=[]); u.push(JSON.stringify(list));
 list=JSON.parse(r.pop()); sel=null; pending=[]; saveList(); paint(); hint('تعادت خطوة');
}

/* ---------- geometry ---------- */
function M(){ return S.map; }
function xOf(i){ var m=M(); return m.x0+(i-m.start+0.5)*m.st; }
function nrm(p){ var m=M(); if(m.scale==='log') return Math.log(p); if(m.scale==='pct') return (p/m.base-1)*100; return p; }
function unrm(v){ var m=M(); if(m.scale==='log') return Math.exp(v); if(m.scale==='pct') return m.base*(1+v/100); return v; }
function yOf(p){ var m=M(); return m.y1-(nrm(p)-m.ylo)/((m.yhi-m.ylo)||1e-9)*(m.y1-m.y0); }
function iAt(x){ var m=M(); return m.start+(x-m.x0)/m.st-0.5; }
function pAt(y){ var m=M(); return unrm(m.ylo+(m.y1-y)/(m.y1-m.y0)*(m.yhi-m.ylo)); }
function idxOfDate(t){
 var B=S.bars||[], n=B.length, i, best=-1;
 if(!n) return 0;
 for(i=0;i<n;i++){ if(B[i].d===t) return i; if(B[i].d<=t) best=i; }
 if(best<0) return 0;
 return best;
}
function pxOf(pt){
 return {x:xOf(idxOfDate(pt.t)), y:yOf(pt.p)};
}
function dateAt(i){
 var B=S.bars||[]; i=Math.max(0,Math.min(B.length-1,Math.round(i)));
 return B.length?B[i].d:null;
}
function priceAt(i,py){
 var B=S.bars||[]; i=Math.max(0,Math.min(B.length-1,Math.round(i)));
 var b=B[i]; if(!b) return pAt(py);
 if(!mag) return pAt(py);
 var cand=[b.o,b.h,b.l,b.c], best=cand[0], d=1e9, k, yy;
 for(k=0;k<cand.length;k++){ yy=yOf(cand[k]); if(Math.abs(yy-py)<d){ d=Math.abs(yy-py); best=cand[k]; } }
 return best;
}
function dist2seg(px,py,ax,ay,bx,by){
 var dx=bx-ax, dy=by-ay, L=dx*dx+dy*dy, t=L?((px-ax)*dx+(py-ay)*dy)/L:0;
 t=Math.max(0,Math.min(1,t));
 var qx=ax+t*dx, qy=ay+t*dy;
 return Math.sqrt((px-qx)*(px-qx)+(py-qy)*(py-qy));
}
function lineToEdge(a,b,right){
 /* a,b in px; extend from a through b to the right edge, or both edges */
 var m=M(), dx=b.x-a.x, dy=b.y-a.y, out=[a.x,a.y,b.x,b.y];
 if(Math.abs(dx)>0.001){
  var tR=(m.x1-a.x)/dx, tL=(m.x0-a.x)/dx;
  if(right){ var t=tR; out=[a.x,a.y,a.x+t*dx,a.y+t*dy]; }
  else { var t1=tL,t2=tR; out=[a.x+t1*dx,a.y+t1*dy,a.x+t2*dx,a.y+t2*dy]; }
 }
 return out;
}
function chanPts(d){
 var A=pxOf(d.pts[0]), B=pxOf(d.pts[1]), C=pxOf(d.pts[2]);
 var m=M(), off=C.y-((A.y+(B.y-A.y)*((C.x-A.x)/((B.x-A.x)||1e-6))));
 var A2={x:A.x,y:A.y+off}, B2={x:B.x,y:B.y+off};
 var e1=lineToEdge(A,B,false), e2=lineToEdge(A2,B2,false);
 return {base:e1, par:e2, A:A, B:B, C:C};
}

/* ---------- fibonacci (نفس أرقام صفحة الفيب) ---------- */
var FIB_R=[0,23.6,38.2,50,61.8,78.6,100], FIB_E=[127.2,161.8];
function fibVal(p0,p1,pc){ return (pc<=100)?(p0+(p1-p0)*(pc/100)):(p0+(p0-p1)*((pc-100)/100)); }
function fibLv(d){ return {r:(d&&d.lv&&d.lv.r&&d.lv.r.length)?d.lv.r:FIB_R, e:(d&&d.lv&&d.lv.e)?d.lv.e:FIB_E}; }

/* ---------- paint ---------- */
function fit(){
 var dpr=cv.width/Math.max(1,cv.clientWidth);
 if(oc.width!==cv.width||oc.height!==cv.height){ oc.width=cv.width; oc.height=cv.height; }
 oc.style.height=cv.style.height;
 ox.setTransform(dpr,0,0,dpr,0,0);
 return dpr;
}
function seg(a,b,color,w,dash){
 ox.save(); ox.strokeStyle=color; ox.lineWidth=w||1.4; ox.setLineDash(dash||[]);
 ox.beginPath(); ox.moveTo(a.x,a.y); ox.lineTo(b.x,b.y); ox.stroke(); ox.restore();
}
function tag(x,y,txt,color){
 ox.save(); ox.font='10px system-ui,sans-serif';
 var w=ox.measureText(txt).width+8;
 var m=M();
 if(x+w>m.x1) x=m.x1-w-2;
 ox.fillStyle=color; ox.globalAlpha=.92;
 ox.fillRect(x,y-8,w,15); ox.globalAlpha=1;
 ox.fillStyle='#fff'; ox.textAlign='center'; ox.fillText(txt,x+w/2,y+3); ox.restore();
}
function fmtP(p){ return (Math.round(p*100)/100).toFixed(2); }
function drawOne(d,color){
 var m=M(), p=d.pts, A, B, e, i;
 if(!m||!p||!p.length) return;
 color=color||d.c||COL;
 if(d.type==='hl'){
  var y=yOf(p[0].p); seg({x:m.x0,y:y},{x:m.x1,y:y},color); if(y>=m.y0&&y<=m.y1) tag(m.x1+2,y-7,fmtP(p[0].p),color); return;
 }
 if(d.type==='hr'){
  A=pxOf(p[0]); seg({x:A.x,y:A.y},{x:m.x1,y:A.y},color); if(A.y>=m.y0&&A.y<=m.y1) tag(m.x1+2,A.y-7,fmtP(p[0].p),color); return;
 }
 if(d.type==='vl'){
  var x=xOf(idxOfDate(p[0].t)); seg({x:x,y:m.y0},{x:x,y:m.vy1},color); return;
 }
 if(!p[1]) return;
 A=pxOf(p[0]); B=pxOf(p[1]);
 if(d.type==='tl'){ seg(A,B,color); return; }
 if(d.type==='ray'){ e=lineToEdge(A,B,true); seg({x:e[0],y:e[1]},{x:e[2],y:e[3]},color); return; }
 if(d.type==='ext'){ e=lineToEdge(A,B,false); seg({x:e[0],y:e[1]},{x:e[2],y:e[3]},color); return; }
 if(d.type==='fib'){
  var lv=fibLv(d), xa=Math.min(A.x,B.x), xb=Math.max(A.x,B.x), p0=p[0].p, p1=p[1].p, rows=[], li, r0, v0, y0p;
  for(li=0;li<lv.r.length;li++) rows.push({pc:lv.r[li],ext:false});
  for(li=0;li<lv.e.length;li++) rows.push({pc:lv.e[li],ext:true});
  ox.save(); ox.beginPath(); ox.rect(m.x0,m.y0,Math.max(0,m.x1-m.x0),Math.max(0,m.y1-m.y0)); ox.clip();
  seg(A,B,'#787b86',1,[3,3]);
  for(li=0;li<rows.length;li++){ r0=rows[li]; v0=fibVal(p0,p1,r0.pc); y0p=yOf(v0);
   seg({x:xa,y:y0p},{x:xb,y:y0p},color,(r0.pc===0||r0.pc===100)?1.6:1,r0.ext?[5,3]:[]); }
  ox.restore();
  ox.save(); ox.font='10px system-ui,sans-serif'; ox.textAlign='left';
  for(li=0;li<rows.length;li++){ r0=rows[li]; v0=fibVal(p0,p1,r0.pc); y0p=yOf(v0);
   if(y0p<m.y0+9||y0p>m.y1-5) continue;
   var txt=r0.pc+'%  '+fmtP(v0), tw=ox.measureText(txt).width+6;
   var tx=(xb+tw+4<m.x1)?(xb+4):(xa-tw-4);
   if(tx<m.x0) tx=m.x0+2;
   ox.fillStyle=color; ox.globalAlpha=.92; ox.fillRect(tx-2,y0p-7.5,tw,14); ox.globalAlpha=1;
   ox.fillStyle='#fff'; ox.fillText(txt,tx+1,y0p+3);
  }
  ox.restore();
  return;
 }
 if(d.type==='ch'){
  if(!p[2]){ seg(A,B,color); return; }
  var c=chanPts(d);
  seg({x:c.base[0],y:c.base[1]},{x:c.base[2],y:c.base[3]},color);
  seg({x:c.par[0],y:c.par[1]},{x:c.par[2],y:c.par[3]},color,.9,[4,3]);
  seg(c.A,c.C,color,.9,[2,3]);
  return;
 }
}
function handles(d){
 var out=[], i, q;
 for(i=0;i<d.pts.length;i++){ q=pxOf(d.pts[i]); out.push(q); }
 return out;
}
function curFib(){
 var i; if(!sel) return null;
 for(i=0;i<list.length;i++) if(list[i].id===sel&&list[i].type==='fib') return list[i];
 return null;
}
function parseLv(t){
 var out=(t||'').split(/[^0-9.\-]+/).map(function(x){return parseFloat(x);}).filter(function(x){return isFinite(x);});
 out.sort(function(a,b){return a-b;});
 return out.slice(0,12);
}
function syncFib(){
 var d=curFib();
 if(!d){ fibBox.hidden=true; return; }
 if(!fibBox.hidden) return;
 var lv=fibLv(d);
 document.getElementById('dfibR').value=lv.r.join(', ');
 document.getElementById('dfibE').value=lv.e.join(', ');
 fibBox.hidden=false;
}
document.getElementById('dcmpGo').addEventListener('click',function(){ setCmp(document.getElementById('dcmpTk').value); });
document.getElementById('dcmpOff').addEventListener('click',function(){ setCmp(''); });
document.getElementById('dcmpTk').addEventListener('keydown',function(e){ if(e.key==='Enter'){ e.preventDefault(); setCmp(this.value); } });
document.getElementById('dfibOk').addEventListener('click',function(){
 var d=curFib(); if(!d) return;
 var r=parseLv(document.getElementById('dfibR').value), e=parseLv(document.getElementById('dfibE').value);
 if(!r.length){ hint('اكتب مستوى واحد على الأقل في الارتداد'); return; }
 snap(); d.lv={r:r,e:e}; saveList(); paint(); hint('المستويات اتعدلت');
});
document.getElementById('dfibReset').addEventListener('click',function(){
 var d=curFib(); if(!d) return;
 snap(); d.lv={r:FIB_R.slice(),e:FIB_E.slice()}; saveList(); paint(); hint('رجعت أرقام صفحة الفيب');
});
var dwOn=false;
try{ dwOn=(localStorage.getItem('egxDw')==='1'); }catch(e){}
var dwEl=document.createElement('div'); dwEl.className='dw'; dwEl.id='dw'; dwEl.hidden=true; wrap.appendChild(dwEl);
function f2d(x){ return (x==null||!isFinite(x))?'—':(Math.round(x*100)/100).toFixed(2); }
function fVol(x){ if(!x) return '0'; if(x>=1e6) return (x/1e6).toFixed(2)+'M'; if(x>=1e3) return (x/1e3).toFixed(1)+'K'; return String(x); }
function dwShow(q){
 if(!dwOn||!S.bars||!S.bars.length||armed!=='cursor'){ dwEl.hidden=true; return; }
 var i=Math.round(iAt(q.x)); i=Math.max(0,Math.min(S.bars.length-1,i));
 var B=S.bars, b=B[i], pv=(i>0?B[i-1].c:b.o), ch=pv?((b.c/pv-1)*100):0;
 var up=ch>=0, rows=[], k;
 rows.push('<b>'+b.d+'</b>');
 rows.push('ف <span class="n">'+f2d(b.o)+'</span> · ع <span class="n">'+f2d(b.h)+'</span> · ن <span class="n">'+f2d(b.l)+'</span> · ق <span class="n">'+f2d(b.c)+'</span>');
 rows.push('<span class="'+(up?'up':'dn')+'">'+(up?'+':'')+ch.toFixed(2)+'%</span> · حجم <span class="n">'+fVol(b.v)+'</span>');
 if(S.ind.rsi&&S.iRsi&&S.iRsi[i]!=null) rows.push('RSI14 <span class="n">'+f2d(S.iRsi[i])+'</span>');
 if(S.ind.ema50100&&S.iEma50&&S.iEma50[i]!=null) rows.push('EMA50 <span class="n">'+f2d(S.iEma50[i])+'</span> · EMA100 <span class="n">'+f2d(S.iEma100[i])+'</span>');
 if(S.ind.ma10&&S.iMa10&&S.iMa10[i]!=null) rows.push('MA10 <span class="n">'+f2d(S.iMa10[i])+'</span>');
 if(S.ind.ma20&&S.iMa20&&S.iMa20[i]!=null) rows.push('MA20 <span class="n">'+f2d(S.iMa20[i])+'</span>');
 if(S.ind.ma50&&S.iMa50&&S.iMa50[i]!=null) rows.push('MA50 <span class="n">'+f2d(S.iMa50[i])+'</span>');
 if(S.ind.ma200&&S.iMa200&&S.iMa200[i]!=null) rows.push('MA200 <span class="n">'+f2d(S.iMa200[i])+'</span>');
 if(S.ind.macd&&S.iMacd&&S.iMacd[i]!=null) rows.push('MACD <span class="n">'+f2d(S.iMacd[i])+'</span> / <span class="n">'+f2d(S.iSig[i])+'</span>');
 if(S.ind.loken&&S.lok&&S.lok.hbma&&S.lok.hbma[i]!=null) rows.push('LOKEN <span class="n">'+f2d(S.lok.bank[i])+'</span> · hot <span class="n">'+f2d(S.lok.hot[i])+'</span> · hbma <span class="n">'+f2d(S.lok.hbma[i])+'</span>');
 rows.push('<span style="color:#787b86">شمعة '+(i+1)+' من '+B.length+'</span>');
 dwEl.innerHTML=rows.join('<br>');
 dwEl.hidden=false;
}
/* ---------- مقارنة سهمين بالنسبة ---------- */
var cmp=null, CMPCOL='#ff9800', IDXC=null;
function loadIdxC(){
 if(IDXC) return Promise.resolve(IDXC);
 return fetch('chart-data-index.json').then(function(r){return r.json();}).then(function(j){ IDXC=j.dates; return IDXC; });
}
function setCmp(tk){
 tk=(tk||'').trim().toUpperCase();
 if(!tk){ cmp=null; paint(); hint('المقارنة اتشالت'); return; }
 Promise.all([loadIdxC(), fetch('chart-data/'+encodeURIComponent(tk)+'.json').then(function(r){ if(!r.ok) throw 0; return r.json(); })]).then(function(res){
  var D=res[0], j=res[1], by={}, k;
  for(k=0;k<j.i.length;k++){ var dt=D[j.i[k]]; if(dt&&j.c[k]!=null) by[dt]=j.c[k]; }
  if(!Object.keys(by).length) throw 0;
  cmp={tk:tk,by:by}; paint(); hint('مقارنة مع '+tk+' — النسبة من أول شمعة ظاهرة');
 }).catch(function(){ cmp=null; paint(); hint('مفيش بيانات للسهم '+tk); });
}
function drawCmp(){
 if(!cmp||!S.bars||!M()) return;
 var m=M(), B=S.bars, n=B.length, st=m.start, cnt=Math.min(n,st+m.count), k;
 if(!B[st]) return;
 var p0=B[st].c, c0=null;
 for(k=st;k<cnt;k++){ var v=cmp.by[B[k].d]; if(v!=null){ c0=v; break; } }
 if(!c0) return;
 ox.save(); ox.beginPath(); ox.rect(m.x0,m.y0,Math.max(0,m.x1-m.x0),Math.max(0,m.y1-m.y0)); ox.clip();
 ox.strokeStyle=CMPCOL; ox.lineWidth=1.7; ox.beginPath();
 var started=false, lastY=null, lastK=null;
 for(k=st;k<cnt;k++){
  var c=cmp.by[B[k].d]; if(c==null) continue;
  var x=xOf(k), y=yOf(p0*(c/c0));
  if(!started){ ox.moveTo(x,y); started=true; } else ox.lineTo(x,y);
  lastY=y; lastK=k;
 }
 ox.stroke();
 ox.restore();
 if(lastK!=null&&lastY!=null&&lastY>=m.y0&&lastY<=m.y1){
  var lastC=cmp.by[B[lastK].d], pct=(lastC/c0-1)*100;
  var txt=cmp.tk+' '+(pct>=0?'+':'')+pct.toFixed(2)+'%';
  ox.font='10px system-ui,sans-serif';
  var tw=ox.measureText(txt).width+8;
  ox.fillStyle=CMPCOL; ox.fillRect(m.x1-tw-2, Math.max(m.y0+2,lastY-8), tw, 15);
  ox.fillStyle='#111'; ox.textAlign='center'; ox.fillText(txt, m.x1-tw/2-2, Math.max(m.y0+2,lastY-8)+11);
 }
 ox.restore();
}
function drawMeas(){
 if(!meas||meas.pts.length<2) return;
 var m=M(); if(!m) return;
 var A=pxOf(meas.pts[0]), B=pxOf(meas.pts[1]);
 var i0=idxOfDate(meas.pts[0].t), i1=idxOfDate(meas.pts[1].t);
 var p0=meas.pts[0].p, p1=meas.pts[1].p, up=p1>=p0, col=up?'#26a69a':'#ef5350';
 var x=Math.min(A.x,B.x), y=Math.min(A.y,B.y), w=Math.abs(B.x-A.x), h=Math.abs(B.y-A.y);
 ox.save();
 ox.fillStyle=up?'rgba(38,166,154,.14)':'rgba(239,83,80,.14)'; ox.fillRect(x,y,w,h);
 ox.strokeStyle=col; ox.lineWidth=1; ox.strokeRect(x+0.5,y+0.5,w,h);
 var bars=Math.abs(i1-i0), pct=p0?((p1/p0-1)*100):0;
 var dd=Math.round((new Date(meas.pts[1].t+'T00:00:00Z')-new Date(meas.pts[0].t+'T00:00:00Z'))/86400000);
 var L='\u2066', P='\u2069';
 var txt=L+(pct>=0?'+':'')+pct.toFixed(2)+'%'+P+'  ·  '+L+bars+P+' شمعة  ·  '+L+Math.abs(dd)+P+' يوم';
 ox.font='11px system-ui,sans-serif';
 var tw=ox.measureText(txt).width+12, tx=(x+w/2)-tw/2, ty=(y+h/2)-9;
 if(tx<m.x0+2) tx=m.x0+2;
 if(tx+tw>m.x1-2) tx=m.x1-tw-2;
 if(ty<m.y0+2) ty=m.y0+2;
 if(ty+20>m.y1) ty=m.y1-20;
 ox.fillStyle=col; ox.fillRect(tx,ty,tw,20);
 ox.fillStyle='#fff'; ox.textAlign='center'; ox.fillText(txt,tx+tw/2,ty+14);
 ox.restore();
}
function paint(){
 if(!oc||!ox) return;
 fit();
 syncFib();
 ox.clearRect(0,0,cv.clientWidth,cv.clientHeight||0);
 var m=M();
 if(!S.bars||!m) return;
 var tk=S.ticker||'';
 if(tk!==cur) loadFor(tk);
 if(hidden) return;
 var i, d;
 for(i=0;i<list.length;i++) drawOne(list[i], list[i].id===sel?COL_S:null);
 /* preview while placing */
 if(armed!=='cursor'&&pending.length){
  var pv={type:armed,pts:pending.slice()};
  if(preview&&(armed==='tl'||armed==='ray'||armed==='ext'||armed==='ch')) pv.pts=pending.concat([preview]);
  drawOne(pv,'#2962ff');
 }
 drawCmp();
 drawMeas();
 if(sel){
  for(i=0;i<list.length;i++) if(list[i].id===sel){
   var hs=handles(list[i]);
   for(var k=0;k<hs.length;k++){
    ox.save(); ox.fillStyle='#f0b90b'; ox.strokeStyle='#131722'; ox.lineWidth=1.5;
    ox.beginPath(); ox.arc(hs[k].x,hs[k].y,4.5,0,6.2832); ox.fill(); ox.stroke(); ox.restore();
   }
  }
 }
}
var preview=null;

/* ---------- hit test ---------- */
function hit(px,py){
 var m=M(); if(!m) return null;
 var i, d, A, B, e, best=null, bd=1e9, dd, hs;
 var R=(cv.clientWidth<520)?13:9;
 for(i=list.length-1;i>=0;i--){
  d=list[i];
  hs=handles(d);
  for(var k=0;k<hs.length;k++){
   dd=Math.sqrt((px-hs[k].x)*(px-hs[k].x)+(py-hs[k].y)*(py-hs[k].y));
   if(dd<R+3&&dd<bd){ bd=dd; best={id:d.id,mode:'pt',idx:k}; }
  }
  if(best&&best.id===d.id) continue;
  if(d.type==='hl'||d.type==='hr'){ dd=Math.abs(py-yOf(d.pts[0].p)); if(dd<R&&dd<bd){bd=dd;best={id:d.id,mode:'body'};} }
  else if(d.type==='vl'){ dd=Math.abs(px-xOf(idxOfDate(d.pts[0].t))); if(dd<R&&dd<bd){bd=dd;best={id:d.id,mode:'body'};} }
  else if(d.pts.length>1){
   A=pxOf(d.pts[0]); B=pxOf(d.pts[d.pts.length-1]);
   if(d.type==='ray'){ e=lineToEdge(A,B,true); dd=dist2seg(px,py,e[0],e[1],e[2],e[3]); }
   else if(d.type==='ext'){ e=lineToEdge(A,B,false); dd=dist2seg(px,py,e[0],e[1],e[2],e[3]); }
   else dd=dist2seg(px,py,A.x,A.y,B.x,B.y);
   if(dd<R&&dd<bd){ bd=dd; best={id:d.id,mode:'body'}; }
   if(d.type==='fib'&&d.pts.length>1){
    var lv2=fibLv(d), xa2=Math.min(A.x,B.x), xb2=Math.max(A.x,B.x), all=lv2.r.concat(lv2.e), k2;
    for(k2=0;k2<all.length;k2++){
     dd=Math.abs(py-yOf(fibVal(d.pts[0].p,d.pts[1].p,all[k2])));
     if(dd<R&&px>=xa2-4&&px<=xb2+4&&dd<bd){ bd=dd; best={id:d.id,mode:'body'}; }
    }
   }
   if(d.type==='ch'&&d.pts.length>2){
    var c=chanPts(d);
    dd=dist2seg(px,py,c.par[0],c.par[1],c.par[2],c.par[3]);
    if(dd<R&&dd<bd){ bd=dd; best={id:d.id,mode:'body'}; }
   }
  }
 }
 return best;
}

/* ---------- hint / toolbar state ---------- */
var hintEl=null;
function hint(t){
 hintEl=document.getElementById('dHint');
 if(!hintEl) return;
 var n=list.length, tail=n?(' · <b>'+n+'</b> رسمة'):'';
 hintEl.innerHTML=(t||'')+tail;
}
function syncBar(){
 var scb=document.getElementById('db_sc');
 if(scb){ var cm=(S.scale||'auto'); scb.querySelector('span').textContent=(cm==='auto'?'سكيل: تلقائي':(cm==='log'?'سكيل: لوغ':'سكيل: %'));
  scb.className='db'+((cm!=='auto')?' on':''); }
 var bs=bar.querySelectorAll('.db'), i, b;
 for(i=0;i<bs.length;i++){
  b=bs[i]; var k=b.getAttribute('data-k');
  var on=(k===armed&&(k==='cursor'||TOOLS.some(function(t){return t.k===k;})))?true:
         (k==='mag'&&mag)||(k==='lock'&&lockAll)||(k==='hide'&&hidden)||(k==='dw'&&dwOn);
  if(k==='cursor') on=(armed==='cursor');
  b.className='db'+((k==='mag'||k==='lock'||k==='hide'||k==='del'||k==='clear')?' warn':'')+(on?' on':'');
  if(on) b.setAttribute('aria-pressed','true'); else b.removeAttribute('aria-pressed');
 }
}
function setArmed(k){
 armed=k; pending=[]; preview=null; if(k!=='cursor') dwEl.hidden=true;
 if(k!=='cursor') sel=null;
 syncBar();
 if(k==='cursor') hint('مؤشر — اسحب بيتحرك الشارت');
 else if(k==='hl'||k==='hr'||k==='vl') hint('اضغط على الشارت تحدد المكان');
 else if(k==='ch') hint('اضغط ٣ نقط: الضلع الأول وتاني نقطة وتالت نقطة');
 else if(k==='meas') hint('اضغط نقطة البداية، وبعدها نقطة النهاية');
 else hint('اضغط نقطة البداية');
 paint();
}

/* ---------- pointer ---------- */
var tapQ=null;
function cssPt(e){ var r=cv.getBoundingClientRect(); return {x:e.clientX-r.left, y:e.clientY-r.top}; }
function need(){ return (armed==='hl'||armed==='hr'||armed==='vl')?1:(armed==='ch'?3:2); }
function place(q){
 var i=iAt(q.x); if(i<0||i>((S.bars||[]).length-1)) return;
 var t=dateAt(i), p=priceAt(i,q.y);
 if(!t||!isFinite(p)) return;
 pending.push({t:t,p:p});
 if(armed==='meas'){
  if(pending.length>=2){ meas={pts:pending.slice()}; pending=[]; setArmed('cursor'); paint(); hint('القياس جاهز — اضغط في أي حتة تمسحه'); }
  else { paint(); hint('اضغط نقطة النهاية'); }
  return;
 }
 if(pending.length>=need()){
  snap();
  var o={id:'d'+(Date.now()%1e7)+'_'+(seq++),type:armed,pts:pending.slice()};
  list.push(o); sel=o.id; pending=[]; saveList();
  setArmed('cursor'); sel=o.id; paint(); hint('الرسمة اتضافت');
 } else { paint(); hint('نقطة '+(pending.length+1)+' من '+need()); }
}
function startDrag(h,q){
 var d=null,i;
 for(i=0;i<list.length;i++) if(list[i].id===h.id) d=list[i];
 if(!d) return;
 snap();
 drag={id:h.id,mode:h.mode,idx:h.idx,x0:q.x,y0:q.y,orig:JSON.parse(JSON.stringify(d.pts))};
}
function moveDrag(q){
 if(!drag) return;
 var i,d=null,k;
 for(i=0;i<list.length;i++) if(list[i].id===drag.id) d=list[i];
 if(!d) return;
 var di=(q.x-drag.x0)/(M().st);
 var dp=pAt(q.y)-pAt(drag.y0);
 if(drag.mode==='pt'){
  var ii=iAt(q.x), t=dateAt(ii);
  if(t) d.pts[drag.idx]={t:t,p:priceAt(ii,q.y)};
 } else {
  for(k=0;k<d.pts.length;k++){
   var o=drag.orig[k], ni=idxOfDate(o.t)+di;
   d.pts[k]={t:dateAt(ni)||o.t,p:o.p+dp};
  }
 }
 paint();
}
function endDrag(){ if(drag){ drag=null; saveList(); hint('اتعدّلت'); } }
cv.addEventListener('pointerdown',function(e){
 if(!S.bars||!M()) return;
 if(e.button&&e.button!==0) return;
 var q=cssPt(e);
 if(armed!=='cursor'){ e.stopPropagation(); e.preventDefault(); place(q); return; }
 if(!lockAll&&sel){
  var h=hit(q.x,q.y);
  if(h&&h.id===sel){ e.stopPropagation(); e.preventDefault(); startDrag(h,q); return; }
 }
 if(meas){ meas=null; paint(); }
 tapQ={x:q.x,y:q.y,moved:false};
},true);
cv.addEventListener('pointermove',function(e){
 var q=cssPt(e);
 if(drag){ e.stopPropagation(); moveDrag(q); return; }
 if(armed!=='cursor'){ e.stopPropagation(); preview=q; paint(); return; }
 if(tapQ&&(Math.abs(q.x-tapQ.x)>6||Math.abs(q.y-tapQ.y)>6)) tapQ.moved=true;
 dwShow(q);
},true);
cv.addEventListener('pointerup',function(e){
 if(drag){ e.stopPropagation(); endDrag(); return; }
 if(armed!=='cursor'){ e.stopPropagation(); return; }
 if(tapQ&&!tapQ.moved){
  var q=cssPt(e), h=hit(q.x,q.y);
  sel=h?h.id:null;
  if(sel&&lockAll) sel=null;
  paint(); hint(sel?'اتحددت — اسحبها أو امسحها':'مفيش تحديد');
 }
 tapQ=null;
},true);
cv.addEventListener('pointerleave',function(){ dwEl.hidden=true; },true);
cv.addEventListener('pointercancel',function(){ endDrag(); tapQ=null; },true);
document.addEventListener('keydown',function(e){
 if(e.key==='Escape'){ setArmed('cursor'); sel=null; meas=null; paint(); }
 if((e.key==='Delete'||e.key==='Backspace')&&sel&&!lockAll){
  e.preventDefault(); snap();
  list=list.filter(function(d){return d.id!==sel;}); sel=null; saveList(); paint(); hint('اتمسحت');
 }
});

/* ---------- toolbar actions ---------- */
function findBtn(t){ while(t&&t!==bar){ if(t.classList&&t.classList.contains('db')) return t; t=t.parentNode; } return null; }
bar.addEventListener('click',function(e){
 var b=findBtn(e.target); if(!b) return;
 var k=b.getAttribute('data-k');
 e.preventDefault();
 if(k==='mag'){ mag=!mag; syncBar(); hint(mag?'المغناطيس شغال — بيلزق على أعلى/أقل/فتح/قفل الشمعة':'المغناطيس مقفول'); return; }
 if(k==='lock'){ lockAll=!lockAll; if(lockAll){ sel=null; drag=null; } syncBar(); paint(); hint(lockAll?'الرسومات مقفولة — مفيش تحريك ولا مسح':'الرسومات اتفتحت'); return; }
 if(k==='hide'){ hidden=!hidden; syncBar(); paint(); hint(hidden?'الرسومات مخفية':'الرسومات ظاهرة'); return; }
 if(k==='del'){
  if(!sel){ hint('اختار رسمة الأول بالضغط عليها'); return; }
  if(lockAll){ hint('الرسومات مقفولة'); return; }
  snap(); list=list.filter(function(d){return d.id!==sel;}); sel=null; saveList(); paint(); hint('الرسمة اتمسحت'); return;
 }
 if(k==='clear'){
  if(!list.length){ hint('مفيش رسومات على السهم ده'); return; }
  if(lockAll){ hint('الرسومات مقفولة'); return; }
  snap(); list=[]; sel=null; saveList(); paint(); hint('اتمسح كله — تقدر ترجع بـ«تراجع»'); return;
 }
 if(k==='cmp'){ cmpBox.hidden=!cmpBox.hidden; if(!cmpBox.hidden){ var el2=document.getElementById('dcmpTk'); if(el2){ el2.value=cmp?cmp.tk:''; el2.focus(); } } return; }
 if(k==='sc'){
  var order=['auto','log','pct'], cur2=(S.scale||'auto'), nx=order[(order.indexOf(cur2)+1)%3];
  if(EG.setScale) EG.setScale(nx);
  syncBar(); paint();
  hint(nx==='auto'?'السكيل: تلقائي (سعري)':(nx==='log'?'السكيل: لوغاريتمي — بيوزن النسب مش الجنيهات':'السكيل: نسبة % — كل حاجة بتبدأ من أول شمعة ظاهرة'));
  return;
 }
 if(k==='dw'){ dwOn=!dwOn; try{ localStorage.setItem('egxDw',dwOn?'1':'0'); }catch(e){} if(!dwOn) dwEl.hidden=true; syncBar(); hint(dwOn?'خانة البيانات شغالة — حرّك الماوس على الشموع':'خانة البيانات مقفولة'); return; }
 if(k==='undo'){ undo(); return; }
 if(k==='redo'){ redo(); return; }
 setArmed(k);
});

/* ---------- boot ---------- */
loadFor(S.ticker||'');
syncBar();
EG.afterDraw=paint;
window.addEventListener('resize',function(){ setTimeout(paint,80); });
window.addEventListener('orientationchange',function(){ setTimeout(paint,250); });
setInterval(function(){
 if(!S.bars||!M()) return;
 var tk=S.ticker||'';
 if(tk!==cur){ loadFor(tk); syncBar(); hint(''); }
},1200);
paint();
})();
