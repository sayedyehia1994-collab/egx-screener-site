/* الشارت — daily candles, Turtle channels, and the eight chart patterns that passed the measurement floor. */
(function(){
'use strict';

/* ---------- tab bar (same order as index.html, الشارت active here) ---------- */
var TABS=[
 ['تحديث السوق','index.html#/list','M13 8a5 5 0 1 1-1.5-3.6M13.2 2.9v3.3H9.9'],
 ['المؤشرات','index.html#/ind','M2 13V6h2.6v7H2zm4.7 0V3h2.6v10H6.7zm4.7 0V8h2.6v5H11.4z'],
 ['الاختراق','index.html#/va','M3 12.5 12.5 3M6.5 3h6v6'],
 ['الشارت','chart.html','M2 11.5l3.4-4 2.6 2.4 2.4-3.4 3.6 4.6M2 14h12'],
 ['فيبوناتشي','index.html#/fib','M2.5 4h11M2.5 8h7.5M2.5 12h4'],
 ['فلترة الأسهم','screener.html','M2 3h12L9.6 8.4V13l-3.2 1V8.4z'],
 ['القوائم المالية','fundamentals.html','M4.5 2.5h5L12 5v8.5H4.5zM6.2 7.2h3.6M6.2 9.5h3.6M6.2 11.8h2.2'],
 ['الأرشيف','archive.html','M2 5.2 8 2l6 3.2v6.4L8 14.8 2 11.6z']
];
document.getElementById('nav').innerHTML=TABS.map(function(t){
 var on=t[0]==='الشارت';
 return '<a class="sectab'+(on?' on':'')+'" href="'+t[1]+'"'+(on?' aria-current="page"':'')+
  '><svg viewBox="0 0 16 16" aria-hidden="true"><path d="'+t[2]+'" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg><span>'+t[0]+'</span></a>';
}).join('');

/* ---------- pattern engine: port of the catalogue rules (pattern-rules.py) ---------- */
var K=3, ATR_N=14;
function atrArr(h,l,c){
  var n=c.length,tr=new Array(n),out=new Array(n),i,sum=0;
  tr[0]=h[0]-l[0];
  for(i=1;i<n;i++) tr[i]=Math.max(h[i]-l[i],Math.abs(h[i]-c[i-1]),Math.abs(l[i]-c[i-1]));
  for(i=0;i<n;i++){ sum+=tr[i]; if(i>=ATR_N) sum-=tr[i-ATR_N]; out[i]=(i>=ATR_N-1)?sum/ATR_N:NaN; }
  return out;
}
function pivotsOf(h,l,k){
  var n=h.length,ph=[],pl=[],i,j,isH,isL;
  for(i=k;i<n-k;i++){
    isH=true; isL=true;
    for(j=i-k;j<=i+k;j++){ if(j===i) continue; if(h[j]>=h[i]) isH=false; if(l[j]<=l[i]) isL=false; }
    if(isH) ph.push(i); if(isL) pl.push(i);
  }
  return {ph:ph,pl:pl};
}
function mergePiv(ph,pl,h,l){
  var m=[],i;
  for(i=0;i<ph.length;i++) m.push([ph[i],h[ph[i]],1]);
  for(i=0;i<pl.length;i++) m.push([pl[i],l[pl[i]],-1]);
  m.sort(function(a,b){return (a[0]-b[0])||(a[1]-b[1])||(a[2]-b[2]);});
  var out=[];
  for(i=0;i<m.length;i++){
    var q=m[i], last=out[out.length-1];
    if(last && last[2]===q[2]){ if((q[2]===1&&q[1]>=last[1])||(q[2]===-1&&q[1]<=last[1])) out[out.length-1]=q; }
    else out.push(q);
  }
  return out;
}
function makeCtx(o,h,l,c,v){
  var pv=pivotsOf(h,l,K);
  return {o:o,h:h,l:l,c:c,v:v,n:c.length,atr:atrArr(h,l,c),piv:mergePiv(pv.ph,pv.pl,h,l),ph:pv.ph,pl:pv.pl};
}
function crossUp(c,level,s,e){
  var n=c.length; e=Math.min(e,n); var j=Math.max(1,s);
  while(j<e){ if(c[j]>level && c[j-1]<=level) return j; j++; }
  return -1;
}
function crossLine(c,i0,p0,slope,s,e){
  var n=c.length; e=Math.min(e,n); var j=Math.max(1,s);
  while(j<e){
    var lv=p0+slope*(j-i0), lvp=p0+slope*(j-1-i0);
    if(c[j]>lv && c[j-1]<=lvp) return j;
    j++;
  }
  return -1;
}
function tol(x,i,p,mult,floor){
  var a=x.atr[i]; if(!isFinite(a)||a<=0) a=p*0.02;
  return Math.max(floor,mult*a/p);
}
function priorDown(c,i,bars,drop){
  if(i<bars) return false;
  return c[i]/c[i-bars]-1<=drop;
}
function twoLines(x,t){
  var P=x.piv, hs=[],ls=[],i,q;
  for(i=Math.max(0,t-5);i<=t;i++){ q=P[i]; (q[2]===1?hs:ls).push(q); }
  if(hs.length<2||ls.length<2) return null;
  var H1=hs[hs.length-2],H2=hs[hs.length-1],L1=ls[ls.length-2],L2=ls[ls.length-1];
  if(H1[0]===H2[0]||L1[0]===L2[0]) return null;
  return {ih1:H1[0],ph1:H1[1],ih2:H2[0],ph2:H2[1],il1:L1[0],pl1:L1[1],il2:L2[0],pl2:L2[1]};
}

function ascTriangle(x){
  var out=[],P=x.piv,c=x.c,t,g;
  for(t=3;t<P.length;t++){
    g=twoLines(x,t); if(!g) continue;
    var span=Math.max(g.ih2,g.il2)-Math.min(g.ih1,g.il1);
    if(span<10||span>150) continue;
    if(g.il2<=g.il1) continue;
    if(Math.abs(g.ph2-g.ph1)/g.ph1>0.03) continue;
    if(g.pl2<=g.pl1) continue;
    var level=Math.max(g.ph1,g.ph2), iend=Math.max(g.ih2,g.il2);
    var j=crossUp(c,level,iend+K,iend+K+20);
    if(j>0) out.push({j:j,h1:[g.ih1,g.ph1],h2:[g.ih2,g.ph2],l1:[g.il1,g.pl1],l2:[g.il2,g.pl2],level:level,iend:iend});
  }
  return out;
}
function rectangle(x){
  var out=[],P=x.piv,c=x.c,t,g;
  for(t=3;t<P.length;t++){
    g=twoLines(x,t); if(!g) continue;
    var span=Math.max(g.ih2,g.il2)-Math.min(g.ih1,g.il1);
    if(span<10||span>150) continue;
    if(Math.abs(g.ph2-g.ph1)/g.ph1>0.04) continue;
    if(Math.abs(g.pl2-g.pl1)/g.pl1>0.04) continue;
    var level=Math.max(g.ph1,g.ph2), floor=Math.min(g.pl1,g.pl2);
    var height=(level-floor)/level;
    if(height<0.04||height>0.60) continue;
    var iend=Math.max(g.ih2,g.il2), j=crossUp(c,level,iend+K,iend+K+20);
    if(j>0) out.push({j:j,h1:[g.ih1,g.ph1],h2:[g.ih2,g.ph2],l1:[g.il1,g.pl1],l2:[g.il2,g.pl2],level:level,floor:floor,iend:iend});
  }
  return out;
}
function broadening(x){
  var out=[],P=x.piv,c=x.c,t,g;
  for(t=3;t<P.length;t++){
    g=twoLines(x,t); if(!g) continue;
    var span=Math.max(g.ih2,g.il2)-Math.min(g.ih1,g.il1);
    if(span<10||span>200) continue;
    if(g.ih2<=g.ih1||g.il2<=g.il1) continue;
    var sh=(g.ph2-g.ph1)/(g.ih2-g.ih1), sl=(g.pl2-g.pl1)/(g.il2-g.il1);
    if(sh<=0||sl>=0) continue;
    var iend=Math.max(g.ih2,g.il2), j=crossLine(c,g.ih1,g.ph1,sh,iend+K,iend+K+20);
    if(j>0) out.push({j:j,up:[g.ih1,g.ph1,sh],dn:[g.il1,g.pl1,sl],iend:iend});
  }
  return out;
}
function abcdBull(x){
  var out=[],P=x.piv,c=x.c,t,w;
  for(t=2;t<P.length;t++){
    w=P.slice(t-2,t+1);
    if(w[0][2]!==-1||w[1][2]!==1||w[2][2]!==-1) continue;
    var A=w[0],B=w[1],C=w[2], ab=B[1]-A[1];
    if(ab<=0) continue;
    if(C[0]-A[0]<8||C[0]-A[0]>150) continue;
    var retr=(B[1]-C[1])/ab;
    if(retr<0.382||retr>0.886) continue;
    if((C[1]-A[1])/ab < -0.1) continue;
    var j=crossUp(c,B[1],C[0]+K,C[0]+K+15);
    if(j>0) out.push({j:j,A:[A[0],A[1]],B:[B[0],B[1]],C:[C[0],C[1]],level:B[1]});
  }
  return out;
}
function poleFlag(x,minPole,maxFlag,minFlag,maxRetr,converging){
  var out=[],n=x.n,c=x.c,h=x.h,l=x.l,i,p,j;
  for(i=0;i<x.ph.length;i++){
    p=x.ph[i];
    if(p<22||p>=n-4) continue;
    var lo=Infinity;
    for(j=Math.max(0,p-20);j<=p;j++) lo=Math.min(lo,l[j]);
    var top=h[p];
    if(lo<=0||top/lo-1<minPole) continue;
    var hi=top;
    for(j=p+1;j<Math.min(n,p+maxFlag+2);j++){
      if(j-p>=minFlag){
        var segLow=Infinity;
        for(var q=p+1;q<j;q++) segLow=Math.min(segLow,l[q]);
        var ok=(top-segLow)/(top-lo)<=maxRetr;
        if(converging && j-p>=5){
          var first=0,last=0,f1=Infinity,l1=-Infinity,f2=Infinity,l2=-Infinity;
          for(q=p+1;q<=p+3;q++){ f1=Math.min(f1,l[q]); l1=Math.max(l1,h[q]); }
          for(q=j-3;q<j;q++){ f2=Math.min(f2,l[q]); l2=Math.max(l2,h[q]); }
          first=l1-f1; last=l2-f2;
          ok=ok && last<=0.6*first;
        }
        if(ok && c[j]>hi){ out.push({j:j,p:p,lo:lo,top:top,segLow:segLow}); break; }
      }
      if(h[j]>hi) hi=h[j];
    }
  }
  return out;
}
function bullFlag(x){ return poleFlag(x,0.10,25,4,0.45,false); }
function bullPennant(x){ return poleFlag(x,0.10,20,5,0.45,true); }
function quadFit(seg){
  var n=seg.length,i,x,x2,y,s0=n,s1=0,s2=0,s3=0,s4=0,t0=0,t1=0,t2=0;
  for(i=0;i<n;i++){ x=i; x2=x*x; y=seg[i]; s1+=x; s2+=x2; s3+=x2*x; s4+=x2*x2; t0+=y; t1+=x*y; t2+=x2*y; }
  function det(a,b,c,d,e,f,g,h,k){ return a*(e*k-f*h)-b*(d*k-f*g)+c*(d*h-e*g); }
  var D=det(s4,s3,s2, s3,s2,s1, s2,s1,s0);
  if(!isFinite(D)||Math.abs(D)<1e-12) return null;
  var D2=det(t2,s3,s2, t1,s2,s1, t0,s1,s0);
  var D1=det(s4,t2,s2, s3,t1,s1, s2,t0,s0);
  var D0=det(s4,s3,t2, s3,s2,t1, s2,s1,t0);
  return [D2/D,D1/D,D0/D];
}
function roundingBottom(x){
  var out=[],c=x.c,n=x.n,i;
  for(var q=0;q<x.pl.length;q++){
    i=x.pl[q];
    if(i<32||i+30>=n) continue;
    var seg=c.slice(i-30,i+31), f=quadFit(seg);
    if(!f) continue;
    var a2=f[0],a1=f[1],a0=f[2];
    if(a2<=0) continue;
    var v=-a1/(2*a2);
    if(v<10||v>50) continue;
    var bot=a0+a1*v+a2*v*v;
    var left=Math.max.apply(null,seg.slice(0,6)), right=Math.max.apply(null,seg.slice(seg.length-6));
    if(left<=0||right<=0) continue;
    var depth=(Math.min(left,right)-bot)/Math.min(left,right);
    if(depth<0.08||depth>0.45) continue;
    if(right<left*0.90) continue;
    var ss=0;
    for(var t2=0;t2<seg.length;t2++){ var fit=a0+a1*t2+a2*t2*t2; ss+=(seg[t2]-fit)*(seg[t2]-fit); }
    if(Math.sqrt(ss/seg.length)>0.6*(Math.min(left,right)-bot)) continue;
    var level=Math.max(left,right), j=crossUp(c,level,i+28,i+45);
    if(j>0) out.push({j:j,i0:i-30,i1:i+30,a2:a2,a1:a1,a0:a0,level:level,bottom:bot});
  }
  return out;
}
function cupHandle(x){
  var out=[],c=x.c,l=x.l,n=x.n,i,W,HL;
  for(i=0;i<x.ph.length;i++){
    var r=x.ph[i];
    if(r<45||r+4>=n) continue;
    var rim=c[r]; if(rim<=0) continue;
    var pick=null;
    var widths=[40,60,80,100];
    for(var wi=0;wi<widths.length;wi++){
      W=widths[wi];
      if(r-W<5) continue;
      var seg=c.slice(r-W,r+1), bi=0, mn=seg[0];
      for(var q=1;q<seg.length;q++) if(seg[q]<mn){ mn=seg[q]; bi=q; }
      if(bi<0.25*W||bi>0.75*W) continue;
      var depth=(rim-mn)/rim;
      if(depth<0.10||depth>0.40) continue;
      var lw=Math.max(5,Math.floor(W/6)), leftMax=-Infinity;
      for(q=r-W;q<r-W+lw;q++) leftMax=Math.max(leftMax,c[q]);
      if(leftMax<rim*0.90) continue;
      var cnt=0;
      for(q=0;q<seg.length;q++) if(seg[q]-mn<=depth*rim/3) cnt++;
      if(cnt/seg.length<0.15) continue;
      pick={W:W,depth:depth,low:mn}; break;
    }
    if(!pick) continue;
    for(HL=3;HL<=15;HL++){
      if(r+HL>=n) break;
      var hsMin=Infinity;
      for(var q2=r+1;q2<=r+HL;q2++) hsMin=Math.min(hsMin,l[q2]);
      if((rim-hsMin)/(pick.depth*rim)>0.5) break;
      if(hsMin<rim*(1-pick.depth*0.5)) break;
      var j=crossUp(c,rim,r+HL,r+HL+8);
      if(j>0){ out.push({j:j,r:r,W:pick.W,depth:pick.depth,rim:rim,low:pick.low,handleLow:hsMin}); break; }
    }
  }
  return out;
}

/* ---------- the eight patterns that passed the floor (n>=300, |t|>=2, both halves one side) ---------- */
var PATS=[
 {id:'broadening',ar:'توسع (ميجافون)',grade:'ممتاز',gc:'g3',n:1080,ex:1.02,t:3.97,h1:0.88,h2:1.16,fn:broadening},
 {id:'asc_triangle',ar:'مثلث صاعد',grade:'جيد جدًا',gc:'g',n:2884,ex:0.80,t:5.96,h1:0.69,h2:0.91,fn:ascTriangle},
 {id:'bull_pennant',ar:'رايه صاعدة',grade:'جيد جدًا',gc:'g',n:489,ex:0.69,t:2.00,h1:0.51,h2:0.86,fn:bullPennant},
 {id:'rounding_bottom',ar:'قاع مستدير',grade:'جيد جدًا',gc:'g',n:1246,ex:0.62,t:2.58,h1:0.37,h2:0.88,fn:roundingBottom},
 {id:'abcd_bull',ar:'AB=CD',grade:'جيد جدًا',gc:'g',n:3394,ex:0.61,t:4.90,h1:0.53,h2:0.68,fn:abcdBull},
 {id:'bull_flag',ar:'علم صاعد',grade:'جيد',gc:'g2',n:3996,ex:0.57,t:4.59,h1:0.64,h2:0.50,fn:bullFlag},
 {id:'rectangle',ar:'مستطيل (كسر لأعلى)',grade:'جيد',gc:'g2',n:2113,ex:0.54,t:3.60,h1:0.48,h2:0.59,fn:rectangle},
 {id:'cup_handle',ar:'كوب وعروة',grade:'جيد',gc:'g2',n:3711,ex:0.54,t:4.94,h1:0.29,h2:0.78,fn:cupHandle}
];

/* ---------- chart drawing (view-aware: pan + zoom) ---------- */
var cv=document.getElementById('cv'), cx=cv.getContext('2d');
var MONTHS=['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'];
var S={bars:null,up20:null,lo10:null,turtle:true,pats:true,insts:{},drawings:[],ctx:null,ticker:null,
       view:null,more:false,loadingOld:false,asof:'',reqSeq:0,tf:'D',barsDaily:null,barsW:null,sel:null,fs:false,scale:'auto',ind:{ma10:false,ma20:false,ma50:false,ma200:false,bb:false,macd:false,rsi:false,ema50100:false,loken:false,mcdx:false,mcdxMode:'r12'}};
function f1(v){ return (v==null||isNaN(v))?'—':Number(v).toFixed(1); }
function f2(x){return (Math.round(x*100)/100).toFixed(2)}
function defaultView(){
  var W=cv.parentNode.clientWidth||880, mob=W<520;
  var n=S.bars?S.bars.length:0, count=Math.min(n,mob?44:80);
  return {start:Math.max(0,n-count),count:count};
}
function clampView(v){
  var n=S.bars?S.bars.length:0;
  var count=Math.max(20,Math.min(Math.round(v.count),n));
  var start=Math.max(0,Math.min(Math.round(v.start),n-count));
  return {start:start,count:count};
}
function panBy(bars){
  if(!S.view) return;
  var v={start:S.view.start+bars,count:S.view.count};
  var before=S.view.start;
  S.view=clampView(v);
  if(S.view.start===0&&S.view.start!==before&&S.more&&!S.loadingOld) loadOlder();
  drawChart();
}
function zoomBy(factor,anchorFrac){
  if(!S.view) return;
  var v=S.view, n=S.bars.length;
  var newCount=Math.max(20,Math.min(n,Math.round(v.count*factor)));
  if(newCount===v.count) return;
  var frac=(anchorFrac==null)?0.5:anchorFrac;
  var anchorIndex=v.start+v.count*frac;
  var start=anchorIndex-newCount*frac;
  S.view=clampView({start:start,count:newCount});
  drawChart();
}
function visibleInstances(){
  var out=[], i, v=S.view;
  if(!v) return out;
  var lo=v.start, hi=v.start+v.count;
  var list=PATS;
  if(S.sel){ list=[]; for(i=0;i<PATS.length;i++) if(PATS[i].id===S.sel) list.push(PATS[i]); }
  for(i=0;i<list.length;i++){
    var arr=S.insts[list[i].id]||[];
    for(var k=arr.length-1;k>=0;k--){
      if(arr[k].j>=lo&&arr[k].j<=hi){ out.push({pat:list[i],inst:arr[k]}); break; }
    }
  }
  out.sort(function(a,b){return b.inst.j-a.inst.j;});
  return out.slice(0,2);
}
function drawShape(p,inst,g){
  var X=g.X,Y=g.Y,st=g.st,clipTop=g.y0,clipBot=g.y1;
  cx.lineWidth=(p===g.newest)?1.8:1.3;
  cx.strokeStyle='#ffb74d';
  cx.globalAlpha=(p===g.newest)?1:0.72;
  var id=inst.id;
  if(id==='asc_triangle'){
    cx.beginPath(); cx.moveTo(X(inst.h1[0]),Y(inst.h1[1])); cx.lineTo(X(inst.l1[0]),Y(inst.l1[1]));
    cx.lineTo(X(inst.l2[0]),Y(inst.l2[1])); cx.lineTo(X(inst.h2[0]),Y(inst.h2[1])); cx.closePath();
    cx.fillStyle='rgba(255,183,77,.06)'; cx.fill();
    cx.beginPath(); cx.moveTo(X(inst.h1[0]),Y(inst.level)); cx.lineTo(X(inst.j),Y(inst.level)); cx.stroke();
    var slope=(inst.l2[1]-inst.l1[1])/(inst.l2[0]-inst.l1[0]);
    cx.beginPath(); cx.moveTo(X(inst.l1[0]),Y(inst.l1[1])); cx.lineTo(X(inst.j),Y(inst.l1[1]+slope*(inst.j-inst.l1[0]))); cx.stroke();
    cx.beginPath(); cx.moveTo(X(inst.h1[0]),Y(inst.h1[1])); cx.lineTo(X(inst.h2[0]),Y(inst.h2[1])); cx.stroke();
  } else if(id==='rectangle'){
    cx.beginPath(); cx.moveTo(X(inst.h1[0]),Y(inst.level)); cx.lineTo(X(inst.j),Y(inst.level)); cx.stroke();
    cx.beginPath(); cx.moveTo(X(inst.l1[0]),Y(inst.floor)); cx.lineTo(X(inst.j),Y(inst.floor)); cx.stroke();
  } else if(id==='broadening'){
    cx.beginPath(); cx.moveTo(X(inst.up[0]),Y(inst.up[1])); cx.lineTo(X(inst.j),Y(inst.up[1]+inst.up[2]*(inst.j-inst.up[0]))); cx.stroke();
    cx.beginPath(); cx.moveTo(X(inst.dn[0]),Y(inst.dn[1])); cx.lineTo(X(inst.j),Y(inst.dn[1]+inst.dn[2]*(inst.j-inst.dn[0]))); cx.stroke();
  } else if(id==='rounding_bottom'){
    cx.beginPath();
    for(var i=inst.i0;i<=inst.i1;i++){
      var x=i-inst.i0, yy=inst.a0+inst.a1*x+inst.a2*x*x;
      if(i===inst.i0) cx.moveTo(X(i),Y(yy)); else cx.lineTo(X(i),Y(yy));
    }
    cx.stroke();
    cx.beginPath(); cx.moveTo(X(inst.i1-8),Y(inst.level)); cx.lineTo(X(inst.j),Y(inst.level)); cx.stroke();
  } else if(id==='cup_handle'){
    cx.beginPath();
    for(var k=inst.r-inst.W;k<=inst.r;k++){
      if(k===inst.r-inst.W) cx.moveTo(X(k),Y(S.ctx.c[k])); else cx.lineTo(X(k),Y(S.ctx.c[k]));
    }
    cx.stroke();
    cx.beginPath(); cx.moveTo(X(inst.r),Y(inst.rim)); cx.lineTo(X(inst.j),Y(inst.rim)); cx.stroke();
    cx.beginPath(); cx.moveTo(X(inst.r+1),Y(inst.handleLow)); cx.lineTo(X(inst.j-1),Y(inst.handleLow)); cx.stroke();
  } else if(id==='bull_flag'||id==='bull_pennant'){
    cx.beginPath(); cx.moveTo(X(inst.p-20),Y(inst.lo)); cx.lineTo(X(inst.p),Y(inst.top)); cx.stroke();
    cx.beginPath(); cx.moveTo(X(inst.p),Y(inst.top)); cx.lineTo(X(inst.j),Y(inst.top)); cx.stroke();
    cx.beginPath(); cx.moveTo(X(inst.p),Y(inst.segLow)); cx.lineTo(X(inst.j),Y(inst.segLow)); cx.stroke();
    if(id==='bull_pennant'){ cx.beginPath(); cx.moveTo(X(inst.p),Y(inst.top)); cx.lineTo(X(inst.j),Y(inst.segLow)); cx.stroke(); }
  } else if(id==='abcd_bull'){
    cx.beginPath(); cx.moveTo(X(inst.A[0]),Y(inst.A[1])); cx.lineTo(X(inst.B[0]),Y(inst.B[1]));
    cx.lineTo(X(inst.C[0]),Y(inst.C[1])); cx.lineTo(X(inst.j),Y(inst.B[1])); cx.stroke();
    cx.beginPath(); cx.moveTo(X(inst.C[0]),Y(inst.level)); cx.lineTo(X(inst.j),Y(inst.level)); cx.stroke();
  }
  var bx=X(inst.j), by=Y(S.bars[inst.j].l)+11;
  if(by<clipBot-4){
    cx.beginPath(); cx.moveTo(bx,by-6); cx.lineTo(bx-4,by+1); cx.lineTo(bx+4,by+1); cx.closePath();
    cx.fillStyle='#ffb74d'; cx.fill();
  }
  cx.globalAlpha=1;
}
function drawChart(){
  var W=cv.parentNode.clientWidth;
  if(W<200||!S.bars||!S.bars.length) return;
  var mob=W<520, dpr=2, i;
  var panes=[];
  if(S.ind.mcdx&&vis('mcdx')) panes.push({k:'mcdx',h:mob?110:140});
  if(S.ind.loken&&vis('loken')) panes.push({k:'loken',h:mob?96:126});
  if(S.ind.macd&&vis('macd')) panes.push({k:'macd',h:mob?54:72});
  if(S.ind.rsi&&vis('rsi')) panes.push({k:'rsi',h:mob?48:62});
  var panesH=0;
  for(i=0;i<panes.length;i++) panesH+=panes[i].h+5;
  var baseH=S.fs?Math.max(300,Math.min(620,Math.round(((window.innerHeight||720)-210)*0.72))):(mob?340:470);
  var H=baseH+panesH;
  cv.width=Math.round(W*dpr); cv.height=Math.round(H*dpr); cv.style.height=H+'px';
  cx.setTransform(dpr,0,0,dpr,0,0);
  var B=S.bars, n=B.length, v=clampView(S.view||defaultView()); S.view=v;
  var start=v.start, count=v.count;
  var axR=mob?40:50, axB=19, volH=mob?38:56;
  var x0=5,x1=W-axR,y0=7,y1=baseH-axB-volH-5,vy0=y1+5,vy1=vy0+volH;
  var hi=-Infinity,lo=Infinity;
  for(i=start;i<start+count;i++){ if(B[i].h>hi) hi=B[i].h; if(B[i].l<lo) lo=B[i].l; }
  var pad=(hi-lo)*0.05; hi+=pad; lo-=pad;
  var st=(x1-x0)/count;
  var sc=S.scale||'auto', base=(B[start]&&B[start].c>0)?B[start].c:1;
  if(sc==='pct'&&!(base>0)) sc='auto';
  if(sc==='log'&&!(lo>0)) sc='auto';
  function nrm(p){ if(sc==='log') return Math.log(p); if(sc==='pct') return (p/base-1)*100; return p; }
  function unrm(v){ if(sc==='log') return Math.exp(v); if(sc==='pct') return base*(1+v/100); return v; }
  var ylo=nrm(lo), yhi=nrm(hi);
  function X(g){return x0+(g-start+0.5)*st}
  function Y(p){return y1-(nrm(p)-ylo)/((yhi-ylo)||1e-9)*(y1-y0)}
  S.map={x0:x0,x1:x1,y0:y0,y1:y1,vy0:vy0,vy1:vy1,st:st,start:start,count:count,lo:lo,hi:hi,W:W,H:H,baseH:baseH,scale:sc,base:base,ylo:ylo,yhi:yhi};
  cx.fillStyle='#131722'; cx.fillRect(0,0,W,H);
  cx.font='10px system-ui,sans-serif';
  var lc=B[n-1].c, lcY=Y(lc);
  for(var k=0;k<=5;k++){
    var tv=ylo+(yhi-ylo)*k/5, p=unrm(tv), y=Math.round(Y(p))+0.5;
    cx.strokeStyle='#1e222d'; cx.lineWidth=1;
    cx.beginPath(); cx.moveTo(x0,y); cx.lineTo(x1,y); cx.stroke();
    if(Math.abs(y-lcY)>10){ cx.fillStyle='#787b86'; cx.textAlign='left';
      cx.fillText(sc==='pct'?('\u2066'+(tv>=0?'+':'')+tv.toFixed(1)+'%\u2069'):f2(p),x1+6,y+3.5); }
  }
  var placed=[],lastM=-1;
  function place(g,label){
    var xx=X(g);
    if(xx<26||xx>x1-16) return;
    for(var q=0;q<placed.length;q++) if(Math.abs(placed[q]-xx)<36) return;
    placed.push(xx);
    cx.strokeStyle='#1e222d'; cx.lineWidth=1;
    cx.beginPath(); cx.moveTo(Math.round(xx)+0.5,y0); cx.lineTo(Math.round(xx)+0.5,vy1); cx.stroke();
    cx.fillStyle='#787b86'; cx.textAlign='center'; cx.fillText(label,xx,H-5);
  }
  var step=Math.max(1,Math.round(count/7));
  for(i=start;i<start+count;i++){ var mo=new Date(B[i].d+'T00:00:00Z').getUTCMonth(); if(mo!==lastM){ place(i,MONTHS[mo]); lastM=mo; } }
  for(i=start;i<start+count;i+=step) place(i,String(new Date(B[i].d+'T00:00:00Z').getUTCDate()));
  var vmax=0; for(i=start;i<start+count;i++) if(B[i].v>vmax) vmax=B[i].v;
  for(i=start;i<start+count;i++){
    var b=B[i], bh=vmax?b.v/vmax*(vy1-vy0):0, bw=Math.max(1.2,st*0.62);
    cx.fillStyle=(b.c>=b.o?'rgba(38,166,154,.40)':'rgba(239,83,80,.40)');
    cx.fillRect(X(i)-bw/2,vy1-bh,bw,bh);
  }
  if(S.ind.mcdx && S.mcdx){
    var MV=S.mcdx[S.ind.mcdxMode||'r12']||S.mcdx.r12;
    cx.font='7.5px system-ui,sans-serif'; cx.textAlign='center';
    for(i=start;i<start+count;i++){
      var bb2=B[i], xx=X(i);
      if(xx<x0+6||xx>x1-6) continue;
      if(MV.gc[i]){ cx.fillStyle='#800080'; cx.fillRect(xx-5,Y(bb2.h)-16,10,10); cx.fillStyle='#fff'; cx.fillText('GC',xx,Y(bb2.h)-8); }
      else if(MV.dc[i]){ cx.fillStyle='#000'; cx.fillRect(xx-5,Y(bb2.h)-16,10,10); cx.fillStyle='#fff'; cx.fillText('DC',xx,Y(bb2.h)-8); }
      if(MV.dd[i]){ cx.fillStyle='#FF9800'; cx.fillRect(xx-6,Y(bb2.l)+6,12,10); cx.fillStyle='#000'; cx.fillText('DD',xx,Y(bb2.l)+14); }
    }
    cx.textAlign='left';
  }
  var pyy=vy1;
  for(i=0;i<panes.length;i++){
    var PN=panes[i], py0=pyy+5, py1=py0+PN.h;
    cx.strokeStyle='#2a2e39'; cx.lineWidth=1;
    cx.beginPath(); cx.moveTo(x0,Math.round(py0)-2.5); cx.lineTo(x1,Math.round(py0)-2.5); cx.stroke();
    cx.font='9.5px system-ui,sans-serif'; cx.textAlign='left';
    if(PN.k==='mcdx' && S.mcdx){
      var V=S.mcdx[S.ind.mcdxMode||'r12']||S.mcdx.r12, q;
      function MY(v){ return py1-(Math.max(0,Math.min(100,v))/100)*(py1-py0); }
      // bands
      cx.setLineDash([3,3]); cx.strokeStyle='rgba(120,123,134,0.55)';
      [75,50,25].forEach(function(bv){ cx.beginPath(); cx.moveTo(x0,MY(bv)); cx.lineTo(x1,MY(bv)); cx.stroke(); });
      cx.setLineDash([]);
      var bw4=Math.max(1.4,st*0.86);
      for(q=start;q<start+count;q++){
        var pv=V.pc[q], fp=(V.fplot?V.fplot[q]:null);
        // stacked overlay, drawn from 0: green (locked=100) then yellow (float) then pink/red (profit)
        if(V.lcplot[q]!=null){ cx.fillStyle='#39FF14'; cx.fillRect(X(q)-bw4/2,MY(100),bw4,MY(0)-MY(100)); }
        if(fp!=null){ cx.fillStyle='#FFFF00'; cx.fillRect(X(q)-bw4/2,MY(fp),bw4,MY(0)-MY(fp)); }
        if(pv!=null){ cx.fillStyle=(V.smaPC[q]!=null&&pv>=V.smaPC[q])?'#EB4C42':'#FFB7C5'; cx.fillRect(X(q)-bw4/2,MY(pv),bw4,MY(0)-MY(pv)); }
      }
      function mline2(arr,color,wdt){
        if(!arr) return;
        cx.strokeStyle=color; cx.lineWidth=wdt||1.1; cx.setLineDash([]); cx.beginPath(); var st2=false;
        for(var q2=Math.max(0,start-1);q2<Math.min(n,start+count);q2++){
          var v2=arr[q2]; if(v2==null) continue; var yy2=MY(v2);
          if(!st2){ cx.moveTo(X(q2),yy2); st2=true; } else cx.lineTo(X(q2),yy2);
        }
        cx.stroke();
      }
      mline2(V.smaPC,'#800000',1.2); mline2(V.smaLC,'#50C878',1.2);
      if(S.ind.mcdxSmaFC) mline2(V.smaFC,'#FFAE42',1.1);
      if(V.fund && S.ind.mcdxFund) mline2(V.fund,'#4FC3F7',1.1);
      // markers: GC purple square, DC black square, DD orange square
      cx.font='7px system-ui,sans-serif'; cx.textAlign='center';
      for(q=start;q<start+count;q++){
        if(V.gc[q]){ cx.fillStyle='#800080'; cx.fillRect(X(q)-4,py0+2,8,8); cx.fillStyle='#fff'; cx.fillText('GC',X(q),py0+9); }
        if(V.dc[q]){ cx.fillStyle='#000'; cx.fillRect(X(q)-4,py0+2,8,8); cx.fillStyle='#fff'; cx.fillText('DC',X(q),py0+9); }
        if(V.dd[q]){ cx.fillStyle='#FF9800'; cx.fillRect(X(q)-5,MY(75)-4,10,8); cx.fillStyle='#000'; cx.fillText('DD',X(q),MY(75)+3); }
      }
      cx.textAlign='left';
      // axis-style level labels at their real positions (like TradingView)
      cx.font='8px system-ui,sans-serif'; cx.textAlign='right';
      function lvl(v,color,txt){
        if(v==null||isNaN(v)) return;
        var yy=MY(v); if(yy<py0+2||yy>py1-2) return;
        cx.fillStyle='rgba(19,23,34,0.75)'; cx.fillRect(x1-42,yy-4,42,9);
        cx.fillStyle=color; cx.fillText(txt||f2(v),x1-2,yy+3);
      }
      lvl(100,'#39FF14','100.00');
      lvl(75,'#FFFF00','75.00');
      lvl(V.fplot?V.fplot[n-1]:null,'#FFFF00');
      lvl(V.smaLC?V.smaLC[n-1]:null,'#50C878');
      lvl(V.pc[n-1],(V.smaPC[n-1]!=null&&V.pc[n-1]>=V.smaPC[n-1])?'#EB4C42':'#FFB7C5');
      lvl(V.smaPC[n-1],'#800000');
      cx.textAlign='left';
      // table box (Profit / Float / Trap / classification)
      var clsT=(V===S.mcdx.r12?S.mcdx.r12.cls:'');
      var rowsT=[['Profit: '+f1(V.pc[n-1]),'#FFFF00'],['Float: '+f1(V.fc[n-1]),'#FFFF00'],['Trap: '+f1(V.lc[n-1]),'#39FF14'],[clsT||'—','rgba(120,123,134,0.85)']];
      var bw5=Math.min(74,(x1-x0)*0.34), bx5=x1-bw5-50;
      cx.font='8px system-ui,sans-serif'; cx.textAlign='left';
      for(var ri=0;ri<rowsT.length;ri++){
        var ry=py0+3+ri*11;
        cx.fillStyle=rowsT[ri][1]; cx.fillRect(bx5,ry,bw5,10);
        cx.fillStyle='#0b0e14'; cx.fillText(rowsT[ri][0],bx5+3,ry+8);
      }
      cx.font='9px system-ui,sans-serif';
      var l1b=V.title;
      cx.fillStyle='rgba(19,23,34,0.85)'; var w1b=cx.measureText(l1b).width; cx.fillRect(x0+1,py0+1,w1b+6,11);
      cx.fillStyle='#e6e8ec'; cx.fillText(l1b,x0+3,py0+9);
    }
    else if(PN.k==='loken' && S.lok){
      var LK=S.lok, L0=0, L1=20, q;
      function LY(v){ return py1-(Math.max(0,Math.min(20,v))/20)*(py1-py0); }
      function ll(arr,color,wdt){
        if(!arr) return;
        cx.strokeStyle=color; cx.lineWidth=wdt||1; cx.beginPath(); var st=false;
        for(q=Math.max(0,start-1);q<Math.min(n,start+count);q++){
          var vv=arr[q]; if(vv==null) continue; var yy=LY(vv);
          if(!st){ cx.moveTo(X(q),yy); st=true; } else cx.lineTo(X(q),yy);
        }
        cx.stroke();
      }
      // hot area
      cx.beginPath(); cx.moveTo(X(Math.max(0,start-1)),LY(0));
      for(q=Math.max(0,start-1);q<Math.min(n,start+count);q++){ if(LK.hot[q]==null) continue; cx.lineTo(X(q),LY(LK.hot[q])); }
      cx.lineTo(X(Math.min(n,start+count)-1),LY(0)); cx.closePath();
      cx.fillStyle='rgba(0,2,109,0.83)'; cx.fill();
      // banker histogram
      for(q=start;q<start+count;q++){
        var bv=LK.bank[q]; if(bv==null||bv<=0) continue;
        cx.fillStyle='#84afc9';
        var bw3=Math.max(1,st*0.62);
        cx.fillRect(X(q)-bw3/2,LY(bv),bw3,LY(0)-LY(bv));
      }
      // lines
      ll(LK.hotma,(LK.hotma[n-1]>LK.hotsignal[n-1])?'rgba(0,255,10,0.25)':'rgba(255,0,20,0.25)',1);
      ll(LK.hotsignal,(LK.hotma[n-1]>LK.hotsignal[n-1])?'rgba(0,255,10,0.25)':'rgba(255,136,30,0.25)',1);
      ll(LK.bankma,'rgba(0,255,10,0.75)',1.2);
      ll(LK.banksignal,'rgba(255,136,30,0.5)',1);
      ll(LK.lowampsignal,'rgba(229,215,92,0.35)',1);
      // 8.5 line
      cx.setLineDash([3,3]); cx.strokeStyle='rgba(0,47,176,0.7)';
      cx.beginPath(); cx.moveTo(x0,LY(8.5)); cx.lineTo(x1,LY(8.5)); cx.stroke(); cx.setLineDash([]);
      // hbma stepline (Trend Tracker)
      cx.lineWidth=1.2;
      for(q=Math.max(1,start);q<Math.min(n,start+count);q++){
        var h0=LK.hbma[q-1], h1=LK.hbma[q]; if(h0==null||h1==null) continue;
        cx.strokeStyle=(h1>8.5)?'rgba(0,134,44,0.5)':'rgba(187,0,0,0.5)';
        cx.beginPath(); cx.moveTo(X(q-1),LY(h0)); cx.lineTo(X(q),LY(h0)); cx.lineTo(X(q),LY(h1)); cx.stroke();
      }
      // signals
      cx.font='10px system-ui,sans-serif'; cx.textAlign='center';
      for(q=start;q<start+count;q++){
        var sg=LK.sig[q]; if(!sg) continue;
        var hy=LY(LK.hbma[q]==null?0:LK.hbma[q]);
        if(sg.up){ cx.fillStyle='#73ff00'; cx.beginPath(); cx.arc(X(q),hy,2.6,0,6.284); cx.fill(); }
        if(sg.down){ cx.fillStyle='#ff0000'; cx.beginPath(); cx.arc(X(q),hy,2.6,0,6.284); cx.fill(); }
        var mark=null,mcol=null;
        if(sg.bull){ mark='𓃓'; mcol='#81d9ff'; }
        else if(sg.bear){ mark='𓃾'; mcol='#ff0000'; }
        else if(sg.entry){ mark='𓄀'; mcol='#00862c'; }
        else if(sg.topsig){ mark='⤼'; mcol='#9e0045'; }
        else if(sg.climax){ mark='ᅐ'; mcol='#ff0000'; }
        else if(sg.bottom){ mark='⤷'; mcol='#ffffff'; }
        else if(sg.greed){ mark='💲'; mcol='#ff0000'; }
        else if(sg.longsig){ mark='＄'; mcol='#00862c'; }
        if(mark){ cx.fillStyle=mcol; cx.fillText(mark,X(q),hy-6); }
      }
      cx.fillStyle='#787b86'; cx.textAlign='left'; cx.font='9.5px system-ui,sans-serif';
      cx.fillText('LOKEN 𓃓  bank '+f2(LK.bank[n-1]||0)+' · hot '+f2(LK.hot[n-1]||0)+' · hbma '+f2(LK.hbma[n-1]||0),x0+2,py0+9);
    }
    else if(PN.k==='macd'){
      var mx=0, q;
      for(q=start;q<start+count;q++){ if(S.iMacd[q]!=null) mx=Math.max(mx,Math.abs(S.iMacd[q])); if(S.iSig[q]!=null) mx=Math.max(mx,Math.abs(S.iSig[q])); if(S.iHist[q]!=null) mx=Math.max(mx,Math.abs(S.iHist[q])); }
      if(!mx) mx=1;
      var mid=(py0+py1)/2, sc=(py1-py0)/2/mx;
      cx.strokeStyle='#2a2e39'; cx.beginPath(); cx.moveTo(x0,mid); cx.lineTo(x1,mid); cx.stroke();
      for(q=start;q<start+count;q++){
        var hv=S.iHist[q]; if(hv==null) continue;
        cx.fillStyle=hv>=0?'rgba(38,166,154,.55)':'rgba(239,83,80,.55)';
        var bh2=hv*sc, bw2=Math.max(1,st*0.6);
        cx.fillRect(X(q)-bw2/2, hv>=0?mid-bh2:mid, bw2, Math.abs(bh2)||1);
      }
      function mline(arr,color){
        cx.strokeStyle=color; cx.lineWidth=1.1; cx.beginPath(); var st2=false;
        for(var q2=Math.max(0,start-1);q2<Math.min(n,start+count);q2++){
          var val2=arr[q2]; if(val2==null) continue; var yy2=mid-val2*sc;
          if(!st2){ cx.moveTo(X(q2),yy2); st2=true; } else cx.lineTo(X(q2),yy2);
        }
        cx.stroke();
      }
      mline(S.iMacd,'#29b6f6'); mline(S.iSig,'#ffb74d');
      cx.fillStyle='#787b86'; cx.fillText('MACD 12/26/9',x0+2,py0+9);
    } else if(PN.k==='rsi'){
      var yyA=py1-(70/100)*(py1-py0), yyB=py1-(30/100)*(py1-py0);
      cx.setLineDash([3,3]); cx.strokeStyle='#2a2e39';
      cx.beginPath(); cx.moveTo(x0,yyA); cx.lineTo(x1,yyA); cx.stroke();
      cx.beginPath(); cx.moveTo(x0,yyB); cx.lineTo(x1,yyB); cx.stroke();
      cx.setLineDash([]);
      cx.strokeStyle='#ab47bc'; cx.lineWidth=1.1; cx.beginPath(); var st3=false;
      for(var q3=Math.max(0,start-1);q3<Math.min(n,start+count);q3++){
        var rv=S.iRsi[q3]; if(rv==null) continue; var yr=py1-(rv/100)*(py1-py0);
        if(!st3){ cx.moveTo(X(q3),yr); st3=true; } else cx.lineTo(X(q3),yr);
      }
      cx.stroke();
      cx.fillStyle='#787b86'; cx.fillText('RSI 14',x0+2,py0+9);
    } else {
      cx.fillStyle='#787b86'; cx.fillText('بيتحسب…',x0+2,py0+9);
    }
    pyy=py1;
  }
  cx.save();
  cx.beginPath(); cx.rect(x0,y0,x1-x0,vy1-y0); cx.clip();
  if(S.turtle){
    function stepLine(arr,color){
      cx.strokeStyle=color; cx.lineWidth=1.2; cx.globalAlpha=.9; cx.beginPath();
      var started=false;
      for(var q=Math.max(0,start-1);q<Math.min(n,start+count);q++){
        var val=arr[q]; if(val==null) continue;
        var yy=Y(val);
        if(!started){ cx.moveTo(X(q)-st/2,yy); started=true; } else cx.lineTo(X(q)-st/2,yy);
        cx.lineTo(X(q)+st/2,yy);
      }
      cx.stroke(); cx.globalAlpha=1;
    }
    stepLine(S.up20,'#2962ff'); stepLine(S.lo10,'#ff9800');
  }
  function oline(arr,color,wdt){
    if(!arr) return;
    cx.strokeStyle=color; cx.lineWidth=wdt||1.1; cx.beginPath();
    var st0=false;
    for(var q=Math.max(0,start-1);q<Math.min(n,start+count);q++){
      var val=arr[q]; if(val==null) continue; var yy=Y(val);
      if(!st0){ cx.moveTo(X(q),yy); st0=true; } else cx.lineTo(X(q),yy);
    }
    cx.stroke();
  }
  if(S.ind.bb&&vis('bb')&&S.iBbU){
    var q0=Math.max(0,start-1), q1=Math.min(n,start+count), any=false, qq;
    cx.beginPath();
    for(qq=q0;qq<q1;qq++){ if(S.iBbU[qq]==null) continue; var yy1=Y(S.iBbU[qq]); if(!any){ cx.moveTo(X(qq),yy1); any=true; } else cx.lineTo(X(qq),yy1); }
    for(qq=q1-1;qq>=q0;qq--){ if(S.iBbL[qq]==null) continue; cx.lineTo(X(qq),Y(S.iBbL[qq])); }
    if(any){ cx.closePath(); cx.fillStyle='rgba(120,144,156,.12)'; cx.fill(); }
    oline(S.iBbU,'#78909c',1); oline(S.iBbL,'#78909c',1);
  }
  if(S.ind.ma10&&vis('ma10')) oline(S.iMa10,'#f06292',1.1);
  if(S.ind.ma20&&vis('ma20')) oline(S.iMa20,'#ffd54f',1.1);
  if(S.ind.ma50&&vis('ma50')) oline(S.iMa50,'#ba68c8',1.1);
  if(S.ind.ma200&&vis('ma200')) oline(S.iMa200,'#cfd8dc',1.1);
  if(S.ind.ema50100&&vis('ema50100')){ oline(S.iEma50,'#ff0000',1); oline(S.iEma100,'#00ffff',1); }
  if(S.pats&&S.drawings.length){
    var newest=null,q2;
    for(q2=0;q2<S.drawings.length;q2++) if(newest===null||S.drawings[q2].inst.j>newest) newest=S.drawings[q2].inst.j;
    var g={X:X,Y:Y,st:st,y0:y0,y1:y1,newest:newest};
    for(q2=0;q2<S.drawings.length;q2++){ var d=S.drawings[q2]; d.inst.id=d.pat.id; drawShape(d.pat,d.inst,g); }
  }
  for(i=start;i<start+count;i++){
    var bb=B[i], x=X(i), bw2=Math.max(1.3,st*0.66), up=bb.c>=bb.o;
    cx.strokeStyle=up?'#26a69a':'#ef5350'; cx.fillStyle=up?'#26a69a':'#ef5350'; cx.lineWidth=1;
    cx.beginPath(); cx.moveTo(Math.round(x)+0.5,Y(bb.h)); cx.lineTo(Math.round(x)+0.5,Y(bb.l)); cx.stroke();
    var yt=Y(Math.max(bb.o,bb.c)), yb=Y(Math.min(bb.o,bb.c));
    cx.fillRect(x-bw2/2,yt,bw2,Math.max(1,yb-yt));
  }
  cx.restore();
  cx.setLineDash([3,3]); cx.strokeStyle='#26a69a'; cx.lineWidth=1;
  cx.beginPath(); cx.moveTo(x0,lcY); cx.lineTo(x1,lcY); cx.stroke(); cx.setLineDash([]);
  cx.fillStyle='#26a69a'; cx.fillRect(x1,lcY-8,axR,16);
  cx.fillStyle='#131722'; cx.font='bold 10px system-ui,sans-serif'; cx.textAlign='left';
  cx.fillText(f2(lc),x1+5,lcY+3.5);
  cx.strokeStyle='#2a2e39'; cx.lineWidth=1;
  cx.beginPath(); cx.moveTo(x1+0.5,0); cx.lineTo(x1+0.5,H-axB); cx.stroke();
  cx.beginPath(); cx.moveTo(0,H-axB+0.5); cx.lineTo(W,H-axB+0.5); cx.stroke();
  cx.font='10px system-ui,sans-serif';
  var boxes=[];
  for(i=0;i<S.drawings.length;i++){
    var dd=S.drawings[i], lx=X(dd.inst.j), ly=Y(B[dd.inst.j].h)-14;
    if(lx<x0+20||lx>x1-20) continue;
    var txt=dd.pat.ar, wdt=cx.measureText(txt).width+8;
    var box={x:lx-wdt/2,y:ly-11,w:wdt,h:14}, clash=false;
    for(var z=0;z<boxes.length;z++){ var o=boxes[z];
      if(box.x<o.x+o.w&&box.x+box.w>o.x&&box.y<o.y+o.h&&box.y+box.h>o.y){ clash=true; break; } }
    if(clash) continue;
    boxes.push(box);
    cx.fillStyle='rgba(19,23,34,.85)'; cx.fillRect(box.x,box.y,box.w,box.h);
    cx.strokeStyle='rgba(255,183,77,.55)'; cx.lineWidth=1; cx.strokeRect(box.x+0.5,box.y+0.5,box.w-1,box.h-1);
    cx.fillStyle='#ffb74d'; cx.textAlign='center'; cx.fillText(txt,lx,box.y+10);
  }
  var hint=el('panHint');
  if(hint){
    if(S.loadingOld) hint.textContent='بنجيب تاريخ أقدم…';
    else if(S.more&&v.start>0) hint.textContent='فيه تاريخ أقدم — اسحب لليمين أو صغّر';
    else hint.textContent='اسحب للتمرير · اعصر بإصبعين أو عجلة الماوس للتكبير';
  }
  var vi=Math.min(n-1,v.start+count-1);
  if(vi>=0&&el('legOHLC')){
    var lb=B[vi], pv=B[vi-1]||lb, lch=lb.c-pv.c, lchp=pv.c?lch/pv.c*100:0;
    el('legOHLC').innerHTML='O '+f2(lb.o)+' &nbsp;H '+f2(lb.h)+' &nbsp;L '+f2(lb.l)+' &nbsp;C <span style="color:'+(lb.c>=lb.o?'#26a69a':'#ef5350')+'">'+f2(lb.c)+'</span>'+
      ' &nbsp;<span style="color:'+(lch>=0?'#26a69a':'#ef5350')+'">'+(lch>=0?'+':'')+f2(lch)+' ('+(lchp>=0?'+':'')+lchp.toFixed(2)+'%)</span>'+
      ' &nbsp;<span class="dt" dir="rtl" style="color:#787b86">'+dAr(lb.d)+'</span>';
  }
  var li0=el('legInd');
  if(li0){
    var hidden=0; for(var hk in (S.hide||{})) if(S.hide[hk]) hidden++;
    if(hidden) li0.innerHTML+='<button type="button" class="chipk showall" data-k="__all">إظهار الكل ('+hidden+')</button>';
  }
  var li=el('legInd2');
  if(li){
    var idx=Math.min(n-1,v.start+count-1), bits=[];
    function chip(color,label,val,key){
      var off=(key&&!vis(key))?' off':'';
      return '<button type="button" class="chipk'+off+'" data-k="'+(key||'')+'" title="'+(key?'إظهار/إخفاء ':'')+label+'">'+
        '<span class="k" style="background:'+color+'"></span><span dir="rtl">'+label+'</span> <span class="l2" dir="ltr">'+val+'</span></button>';
    }
    if(S.ind.ma10&&S.iMa10[idx]!=null) bits.push(chip('#f06292','MA10',f2(S.iMa10[idx]),'ma10'));
    if(S.ind.ma20&&S.iMa20[idx]!=null) bits.push(chip('#ffd54f','MA20',f2(S.iMa20[idx]),'ma20'));
    if(S.ind.ma50&&S.iMa50[idx]!=null) bits.push(chip('#ba68c8','MA50',f2(S.iMa50[idx]),'ma50'));
    if(S.ind.ma200&&S.iMa200[idx]!=null) bits.push(chip('#cfd8dc','MA200',f2(S.iMa200[idx]),'ma200'));
    if(S.ind.bb&&S.iBbU[idx]!=null) bits.push(chip('#78909c','بولنجر 20/2',f2(S.iBbL[idx])+' – '+f2(S.iBbU[idx]),'bb'));
    if(S.ind.macd&&S.iMacd[idx]!=null) bits.push(chip('#29b6f6','MACD',f2(S.iMacd[idx])+' / '+f2(S.iSig[idx]),'macd'));
    if(S.ind.rsi&&S.iRsi[idx]!=null) bits.push(chip('#ab47bc','RSI14',f2(S.iRsi[idx]),'rsi'));
    if(S.ind.ema50100&&S.iEma50[idx]!=null) bits.push(chip('#ff0000','EMA50',f2(S.iEma50[idx]),'ema50100')+chip('#00ffff','EMA100',f2(S.iEma100[idx]),'ema50100'));
    if(S.ind.mcdx&&S.mcdx){ var MV=S.mcdx[S.ind.mcdxMode||'r12']||S.mcdx.r12; bits.push(chip('#EB4C42','PC',f2(MV.pc[idx]))+chip('#FFFF00','FC',f2(MV.fc[idx]))+chip('#39FF14','LC',f2(MV.lc[idx]))+chip('#FF9800',MV.title,(S.mcdx.r12.cls||''))); }
    if(S.ind.loken&&S.lok&&S.lok.hbma[idx]!=null) bits.push(chip('#00862c','LOKEN bank',f2(S.lok.bank[idx]),'loken')+chip('#84afc9','hot',f2(S.lok.hot[idx]),'loken')+chip('#e5d75c','hbma',f2(S.lok.hbma[idx]),'loken'));
    li.innerHTML=bits.join('');
  }
  var zb=el('zoomLbl'); if(zb) zb.textContent=count+' شمعة';
  if(window.EGXDRAW&&window.EGXDRAW.afterDraw){ try{ window.EGXDRAW.afterDraw(); }catch(e){} }
}
/* ---------- page wiring ---------- */
var IDX=null, NAMES=null, ASOF='', CUR='';
function el(id){return document.getElementById(id)}
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
var MONTHS_AR=['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'];
function dAr(iso){
  var p=String(iso||'').split('-');
  if(p.length!==3) return iso||'';
  return parseInt(p[2],10)+' '+MONTHS_AR[parseInt(p[1],10)-1]+' '+p[0];
}
function withB(u){ if(!window.__BUILD) return u; return u+(u.indexOf('?')>-1?'&':'?')+'b='+encodeURIComponent(window.__BUILD); }
function fetchJSON(url,ms){
  return new Promise(function(resolve,reject){
    var done=false;
    var to=setTimeout(function(){ if(!done){done=true; reject(new Error('timeout'));} },ms||20000);
    fetch(withB(url),{cache:'no-store'}).then(function(r){
      if(!r.ok) throw new Error('HTTP '+r.status);
      return r.json();
    }).then(function(j){ if(!done){done=true;clearTimeout(to);resolve(j);} })
      .catch(function(e){ if(!done){done=true;clearTimeout(to);reject(e);} });
  });
}
function setStatus(html){ var s=el('sess'); if(s) s.innerHTML=html; }
function showNoData(tk,why){
  var b=el('noData'); if(!b) return;
  var t=el('ndTitle'), w=el('ndWhy');
  if(t) t.textContent='مفيش شارت للسهم '+tk;
  if(w) w.textContent=why||'السهم ده مش داخل داتا الشموع في المنصة.';
  b.hidden=false;
  var lg=el('leg'); if(lg) lg.style.visibility='hidden';
  var rt=el('ndRetry');
  if(rt&&!rt._wired){ rt._wired=1; rt.addEventListener('click',function(){ var q=el('q'); if(q){ q.focus(); try{q.select();}catch(e){} q.scrollIntoView({block:'center'}); } }); }
}
var MIN_DRAW_BARS=20;
function showThinData(tk,reason){
  var b=el('noData'); if(!b) return;
  var t=el('ndTitle'), w=el('ndWhy');
  if(t) t.textContent='بيانات '+tk+' مش كفاية للرسم';
  if(w) w.textContent=reason||'بيانات السهم مش كفاية للرسم.';
  b.hidden=false;
  var lg=el('leg'); if(lg) lg.style.visibility='hidden';
  var px=el('px'), cg=el('chg');
  if(px){ px.textContent='—'; px.className='p'; }
  if(cg){ cg.textContent='مش كفاية بيانات'; cg.className='c'; }
  try{ cx.clearRect(0,0,cv.width,cv.height); }catch(e){}
  var rd=el('read'); if(rd) rd.innerHTML='<div class="rrow"><b>مش كفاية بيانات</b> · مفيش أرقام تتكتب على البيانات دي.</div>';
  var pl=el('patList'); if(pl) pl.innerHTML='';
  var pi=el('patInfo'); if(pi) pi.innerHTML='<b>مفيش نماذج</b> · مفيش بيانات تكفي.';
  var rt=el('ndRetry');
  if(rt&&!rt._wired){ rt._wired=1; rt.addEventListener('click',function(){ var q=el('q'); if(q){ q.focus(); try{q.select();}catch(e){} q.scrollIntoView({block:'center'}); } }); }
}
function hideNoData(){
  var b=el('noData'); if(b) b.hidden=true;
  var lg=el('leg'); if(lg) lg.style.visibility='';
}
function showError(title,detail){
  setStatus('<b>'+esc(title)+'</b>'+(detail?' — '+esc(detail):''));
  var rd=el('read');
  if(rd) rd.innerHTML='<div class="rrow"><b>مش قادر أجيب داتا الشموع.</b> يمكن النت قطع أو الصفحة اتفتحت على شبكة ضعيفة. '+
    '<button class="chip" id="retry" type="button">حاول تاني</button></div>';
  var pi=el('patInfo'); if(pi) pi.innerHTML='<b>مفيش نماذج</b> · الداتا ما وصلتش.';
  var pl=el('patList'); if(pl) pl.innerHTML='';
  var b=el('retry');
  if(b) b.addEventListener('click',function(){ start(CUR||'MMAT'); });
}
function renderRead(){
  var rows=[];
  if(S.turtle&&S.up20){
    rows.push('<div class="rrow"><b>قنوات السلاحف 20/10</b><span class="g">جيد</span> '+
      'مؤشر متقاس: <bdi>+0.50</bdi> نقطة بعد 5 جلسات، <bdi>t 6.11</bdi>، <bdi>7,264</bdi> إشارة. '+
      'أعلى 20 جلسة <bdi>'+f2(S.up20[S.up20.length-1])+'</bdi> وأدنى 10 جلسات <bdi>'+f2(S.lo10[S.lo10.length-1])+'</bdi>.</div>');
  }
  if(S.pats&&S.drawings.length){
    for(var i=0;i<S.drawings.length;i++){
      var d=S.drawings[i], p=d.pat, inst=d.inst;
      rows.push('<div class="rrow"><b>'+p.ar+'</b><span class="g '+p.gc+'">'+p.grade+'</span> '+
        'مرسوم على شموع '+esc(S.ticker)+' — الاختراق <bdi>'+dAr(S.bars[inst.j].d)+'</bdi>. '+
        'الكتالوج: <bdi>'+p.n.toLocaleString('en-US')+'</bdi> حالة، فائض <bdi>'+p.ex.toFixed(2)+'</bdi> نقطة بعد 5 جلسات، '+
        '<bdi>t '+p.t.toFixed(2)+'</bdi>، النصفين <bdi>+'+p.h1.toFixed(2)+'</bdi> و<bdi>+'+p.h2.toFixed(2)+'</bdi>.</div>');
    }
  } else if(S.pats&&S.bars){
    rows.push('<div class="rrow">مفيش نموذج من الثمانية في الجزء المعروض من شموع '+esc(S.ticker)+' — صغّر أو حرّك تشوف غيره.</div>');
  }
  el('read').innerHTML=rows.join('')||'<div class="rrow">—</div>';
}
var GRADE_RANK={'ممتاز':0,'جيد جدًا':1,'جيد':2};
function sortedPats(){
  return PATS.slice().sort(function(a,b){
    var ga=(GRADE_RANK[a.grade]==null)?9:GRADE_RANK[a.grade], gb=(GRADE_RANK[b.grade]==null)?9:GRADE_RANK[b.grade];
    if(ga!==gb) return ga-gb;
    return b.ex-a.ex;
  });
}
function patById(id){ for(var i=0;i<PATS.length;i++) if(PATS[i].id===id) return PATS[i]; return null; }
function focusPattern(id){
  var arr=S.insts[id]||[]; if(!arr.length||!S.bars) return false;
  var inst=arr[arr.length-1], v=S.view||defaultView();
  if(inst.j<v.start||inst.j>v.start+v.count-1){
    var count=Math.max(20,Math.min(v.count,60));
    var start=inst.j-Math.round(count*0.62);
    S.view=clampView({start:start,count:count});
    return true;
  }
  return false;
}
function renderPanel(){
  var i, p, list=sortedPats(), html='';
  html+='<button class="prow all'+(S.sel?'':' on')+'" type="button" data-id=""><span class="pn">كل النماذج</span><span class="pg gr">الأحدث على الشارت</span></button>';
  for(i=0;i<list.length;i++){
    p=list[i];
    html+='<button class="prow'+(S.sel===p.id?' on':'')+'" type="button" data-id="'+p.id+'">'+
      '<span class="pn">'+p.ar+'</span><span class="pg '+p.gc+'">'+p.grade+'</span>'+
      '<span class="pc">'+p.n.toLocaleString('en-US')+' حالة</span></button>';
  }
  if(el('patList')) el('patList').innerHTML=html;
  var info=el('patInfo');
  if(info){
    var s=S.sel?patById(S.sel):null, txt;
    if(s&&S.tf==='W'){
      txt='<b>'+s.ar+'</b> <span class="g '+s.gc+'">'+s.grade+'</span> · متقاس على الشموع اليومية — دوس على «يومي» عشان يترسم.';
    } else if(s){
      var arr=S.insts[s.id]||[], last=arr.length?arr[arr.length-1]:null, drawn=false;
      for(i=0;i<S.drawings.length;i++) if(S.drawings[i].pat.id===s.id) drawn=true;
      var head='<b>'+s.ar+'</b> <span class="g '+s.gc+'">'+s.grade+'</span> · <bdi>'+s.n.toLocaleString('en-US')+'</bdi> حالة · فائض <bdi>+'+s.ex.toFixed(2)+'</bdi> نقطة بعد 5 جلسات · <bdi>t '+s.t.toFixed(2)+'</bdi> · النصفين <bdi>+'+s.h1.toFixed(2)+'</bdi>/<bdi>+'+s.h2.toFixed(2)+'</bdi> · ';
      if(!arr.length){
        txt=head+'<b style="color:#b3261e">النمط ده مش ظهر على '+esc(S.ticker||'السهم')+' في كل تاريخه ('+((S.bars&&S.bars.length)||0).toLocaleString('en-US')+' جلسة).</b>';
      } else if(drawn){
        txt=head+'<b>مرسوم على الشارت</b> · آخر ظهور <bdi>'+dAr(S.bars[last.j].d)+'</bdi>'+(arr.length>1?' · ظهر '+arr.length+' مرة في تاريخ السهم':'');
      } else {
        txt=head+'آخر ظهور <bdi>'+dAr(S.bars[last.j].d)+'</bdi>'+(arr.length>1?' · ظهر '+arr.length+' مرة في تاريخ السهم':'');
      }
    } else {
      txt='<b>كل النماذج</b> · بيرسم أحدث نمطين ظاهرين. دوس على «النماذج» فوق واختار نمط عشان يترسم لوحده وتشوف أرقامه.';
    }
    info.innerHTML=txt;
  }
}
function renderHead(){
  var b=S.bars, last=b[b.length-1], prev=b[b.length-2]||last;
  /* the header's change is the closed session's change, whatever timeframe is drawn:
     on a monthly or 5-minute chart the last bar's own change is not the day's change. */
  var db=(S.barsDaily&&S.barsDaily.length)?S.barsDaily:null;
  var dLast=db?db[db.length-1]:last, dPrev=db?(db[db.length-2]||dLast):prev;
  var chg=dLast.c-dPrev.c, chgp=dPrev.c?chg/dPrev.c*100:0, cls=chg>=0?'up':'dn';
  var nm=(NAMES&&NAMES.names&&NAMES.names[S.ticker])?NAMES.names[S.ticker].ar:S.ticker;
  el('lg').textContent=S.ticker.slice(0,2);
  el('tk').textContent=S.ticker;
  el('nm').textContent=nm; el('nm').title=nm;
  var px=el('px'), cg=el('chg');
  px.textContent=f2(dLast.c); px.className='p '+cls;
  cg.textContent=(chg>=0?'+':'')+f2(chg)+' ('+(chgp>=0?'+':'')+chgp.toFixed(2)+'%)'; cg.className='c '+cls;
  el('symTxt').textContent=S.ticker+' · EGX';
  el('legSym').textContent=S.ticker+' · '+(({W:'1W','4H':'4H',M:'1M','1H':'1H','10M':'10M','5M':'5M'})[S.tf]||'1D')+' · EGX';
  el('legOHLC').innerHTML='O '+f2(last.o)+' &nbsp;H '+f2(last.h)+' &nbsp;L '+f2(last.l)+' &nbsp;C <span style="color:'+(last.c>=last.o?'#26a69a':'#ef5350')+'">'+f2(last.c)+'</span>'+
    ' &nbsp;<span style="color:'+(chg>=0?'#26a69a':'#ef5350')+'">'+(chg>=0?'+':'')+f2(chg)+' ('+(chgp>=0?'+':'')+chgp.toFixed(2)+'%)</span>';
  el('legInd').innerHTML=S.turtle?('<span class="k" style="background:#2962ff"></span><span dir="rtl">قنوات السلاحف 20/10</span><span class="l2" dir="ltr">'+f2(S.up20[S.up20.length-1])+' · '+f2(S.lo10[S.lo10.length-1])+'</span>'):'';
  if(S.tf==='W') setStatus('آخر أسبوع <b>'+dAr(ASOF||last.d)+'</b> · أسبوعي مجمّع من الشموع اليومية · <b>'+b.length.toLocaleString('en-US')+'</b> أسبوع محمّل');
  else if(S.tf==='4H') setStatus('آخر جلسة <b>'+dAr(ASOF||last.d)+'</b> · ٤ ساعات حقيقية من TradingView · <b>'+b.length.toLocaleString('en-US')+'</b> شمعة');
  else setStatus('آخر جلسة <b>'+dAr(ASOF||last.d)+'</b> · شموع يومية حقيقية · <b>'+b.length.toLocaleString('en-US')+'</b> جلسة محمّلة'+(S.more?' (وفيه أقدم)':''));
  el('foot').innerHTML='<b>حد النماذج المستخدم:</b> عدد الحالات n ≥ 300، و|t| ≥ 2، والنصفين في نفس الاتجاه. ثمانية نماذج عدّت من ٢٢ اتقاسوا؛ '+
    'حد كتالوج المؤشرات (5,000 حالة) مفيش نموذج وصله. الأرقام من كتالوج الأنماط المتقاس على 210 سهم و4,977 جلسة.<br>'+
    '<b>المصدر:</b> شموع يومية من بانل المنصة (ياهو، معدّل لعمليات الشركات) وآخر جلسة من البورصة — نفس السلسلة اللي اتقاس عليها الكتالوج. آخر تحديث '+dAr(ASOF)+'.<br>'+'<b>الأسبوعي:</b> مجمّع من نفس الشموع اليومية (أول افتتاح، أعلى هاي، أدنى لو، آخر إغلاق، مجموع الفوليوم) — من ٢٠٠٦. النماذج المتقاسة على اليومي مش بترسم على الأسبوعي.';
}
var IND_KEY='egxInd_v1';
var HIDE_KEY='egxHide_v1';
function loadHide(){ if(!S.hide) S.hide={}; try{ var r=localStorage.getItem(HIDE_KEY); if(!r) return; var o=JSON.parse(r); for(var k in o){ if(o[k]) S.hide[k]=1; } }catch(e){} }
function saveHide(){ try{ localStorage.setItem(HIDE_KEY,JSON.stringify(S.hide||{})); }catch(e){} }
function vis(k){ return !(S.hide&&S.hide[k]); }
var IND_DEF={ma10:false,ma20:false,ma50:false,ma200:false,bb:false,macd:false,rsi:false,ema50100:false,loken:false,mcdx:false,mcdxMode:'r12'};
function loadInd(){
  try{ var raw=localStorage.getItem(IND_KEY); if(!raw) return; var o=JSON.parse(raw); for(var k in IND_DEF){ if(typeof o[k]==='boolean') S.ind[k]=o[k]; } }catch(e){}
  loadHide();
}
function saveInd(){ try{ localStorage.setItem(IND_KEY,JSON.stringify(S.ind)); }catch(e){} }
function smaArr(a,n){
  var out=new Array(a.length), s=0, i;
  for(i=0;i<a.length;i++){ s+=a[i]; if(i>=n) s-=a[i-n]; out[i]=(i>=n-1)?s/n:null; }
  return out;
}
function emaArr(a,n){
  var out=new Array(a.length), k=2/(n+1), prev=null, i;
  for(i=0;i<a.length;i++){ prev=(prev==null)?a[i]:(a[i]*k+prev*(1-k)); out[i]=prev; }
  return out;
}
function rsiArr(c,n){
  var out=new Array(c.length), i, gain=0, loss=0, ag=0, al=0;
  for(i=1;i<c.length;i++){
    var d=c[i]-c[i-1], g=d>0?d:0, l=d<0?-d:0;
    if(i<=n){ gain+=g; loss+=l; if(i===n){ ag=gain/n; al=loss/n; out[i]=al===0?100:100-100/(1+ag/al); } else out[i]=null; }
    else { ag=(ag*(n-1)+g)/n; al=(al*(n-1)+l)/n; out[i]=al===0?100:100-100/(1+ag/al); }
  }
  return out;
}
function computeInd(){
  var b=S.bars||[]; if(!b.length) return;
  var c=b.map(function(x){return x.c}), i;
  S.iMa10=smaArr(c,10); S.iMa20=smaArr(c,20); S.iMa50=smaArr(c,50); S.iMa200=smaArr(c,200);
  var mid=S.iMa20, up=new Array(c.length), lo=new Array(c.length);
  for(i=0;i<c.length;i++){
    if(mid[i]==null){ up[i]=null; lo[i]=null; continue; }
    var s=0; for(var k=i-19;k<=i;k++) s+=Math.pow(c[k]-mid[i],2);
    var sd=Math.sqrt(s/20); up[i]=mid[i]+2*sd; lo[i]=mid[i]-2*sd;
  }
  S.iBbU=up; S.iBbL=lo;
  var e12=emaArr(c,12), e26=emaArr(c,26), macd=new Array(c.length);
  for(i=0;i<c.length;i++) macd[i]=e12[i]-e26[i];
  var sig=emaArr(macd,9), hist=new Array(c.length);
  for(i=0;i<c.length;i++) hist[i]=macd[i]-sig[i];
  S.iMacd=macd; S.iSig=sig; S.iHist=hist;
  S.iRsi=rsiArr(c,14);
  S.iEma50=emaArr(c,50); S.iEma100=emaArr(c,100);
  if(S.ind.loken) computeLoken();
  if(S.ind.mcdx) computeMcdx();
}
/* ---------- LOKEN 𓃓 (v4) BULLISH MCDX v2.2 — نقل حرفي من Pine ---------- */
function pSma(a,n){ var o=new Array(a.length),s=0,i; for(i=0;i<a.length;i++){ s+=a[i]; if(i>=n) s-=a[i-n]; o[i]=(i>=n-1)?s/n:null; } return o; }
function pEma(a,n){ var o=new Array(a.length),k=2/(n+1),p=null,i; for(i=0;i<a.length;i++){ p=(p==null)?a[i]:a[i]*k+p*(1-k); o[i]=p; } return o; }
function pRma(a,n){ var o=new Array(a.length),k=1/n,sum=0,p=null,i; for(i=0;i<a.length;i++){ sum+=a[i]; if(i<n-1){ o[i]=null; continue; } if(p==null){ p=sum/n; } else { p=a[i]*k+p*(1-k); } o[i]=p; if(i>=n) sum-=a[i-n+1]; } return o; }
function pWma(a,n){ var o=new Array(a.length),i,k,s,w,tot; for(i=0;i<a.length;i++){ if(i<n-1){ o[i]=null; continue; } s=0; tot=0; for(k=0;k<n;k++){ w=n-k; s+=a[i-k]*w; tot+=w; } o[i]=s/tot; } return o; }
function pRsi(c,n){
  var o=new Array(c.length),ag=0,al=0,gain=0,loss=0,i;
  for(i=0;i<c.length;i++) o[i]=null;
  for(i=1;i<c.length;i++){
    var d=c[i]-c[i-1], g=d>0?d:0, l=d<0?-d:0;
    if(i<=n){ gain+=g; loss+=l; if(i===n){ ag=gain/n; al=loss/n; o[i]=al===0?100:100-100/(1+ag/al); } }
    else { ag=(ag*(n-1)+g)/n; al=(al*(n-1)+l)/n; o[i]=al===0?100:100-100/(1+ag/al); }
  }
  return o;
}
function crossOver(a,b,i){ return i>0&&a[i]!=null&&b[i]!=null&&a[i-1]!=null&&b[i-1]!=null&&a[i]>b[i]&&a[i-1]<=b[i-1]; }
function crossUnder(a,b,i){ return i>0&&a[i]!=null&&b[i]!=null&&a[i-1]!=null&&b[i-1]!=null&&a[i]<b[i]&&a[i-1]>=b[i-1]; }
function pEmaNa(a,n){
  var o=new Array(a.length), k=2/(n+1), p=null, i;
  for(i=0;i<a.length;i++){ if(a[i]==null){ o[i]=null; continue; } p=(p==null)?a[i]:a[i]*k+p*(1-k); o[i]=p; }
  return o;
}
function pRmaNa(a,n){
  var o=new Array(a.length), k=1/n, p=null, cnt=0, sum=0, i;
  for(i=0;i<a.length;i++){
    if(a[i]==null){ o[i]=null; cnt=0; sum=0; p=null; continue; }
    if(p==null){ sum+=a[i]; cnt++; if(cnt===n){ p=sum/n; o[i]=p; } else o[i]=null; }
    else { p=a[i]*k+p*(1-k); o[i]=p; }
  }
  return o;
}
function pSmaNa(a,n){
  var o=new Array(a.length), i, k, s, ok;
  for(i=0;i<a.length;i++){
    if(i<n-1){ o[i]=null; continue; }
    s=0; ok=true;
    for(k=i-n+1;k<=i;k++){ if(a[k]==null){ ok=false; break; } s+=a[k]; }
    o[i]=ok?s/n:null;
  }
  return o;
}
function computeMcdx(){
  var b=S.bars||[]; if(b.length<12) return;
  var n=b.length, i, j;
  function fLo(nn,i){ var lo=Infinity,s=Math.max(0,i-nn+1); for(var j2=s;j2<=i;j2++) if(b[j2].l<lo) lo=b[j2].l; return lo; }
  function fHi(nn,i){ var hi=-Infinity,s=Math.max(0,i-nn+1); for(var j2=s;j2<=i;j2++) if(b[j2].h>hi) hi=b[j2].h; return hi; }
  function cl(x){ return Math.max(0,Math.min(100,x)); }
  function sma2(a,nn){ var o=new Array(a.length), j2; for(j2=0;j2<a.length;j2++){
      if(j2<nn-1){o[j2]=null;continue;}
      var s=0,bad=false; for(var k2=j2-nn+1;k2<=j2;k2++){ if(a[k2]==null){bad=true;break;} s+=a[k2]; }
      o[j2]=bad?null:s/nn; } return o; }
  function crossO(a,c2,idx){ return idx>0&&a[idx]!=null&&c2[idx]!=null&&a[idx-1]!=null&&c2[idx-1]!=null&&a[idx]>c2[idx]&&a[idx-1]<=c2[idx-1]; }
  function crossU(a,c2,idx){ return idx>0&&a[idx]!=null&&c2[idx]!=null&&a[idx-1]!=null&&c2[idx-1]!=null&&a[idx]<c2[idx]&&a[idx-1]>=c2[idx-1]; }
  function pin(i){ return (i===2||i>=100)?100:null; }

  // ---------- R12 (fmcdx, plain clamp) ----------
  var r12={pc:[],fc:[],lc:[],lcplot:[],mcdr:[]}, prevRaw=null;
  for(i=0;i<n;i++){
    var nn=Math.max(3,Math.min(i,100)), lo=fLo(nn,i), hi=fHi(nn,i);
    var step=((hi-lo)===0?0.01:(hi-lo))/100;
    var p=cl((b[i].c*((i<=100)?0.98:0.96)-lo)/step);
    var f=cl((b[i].c*((i<=100)?1.02:1.04)-lo)/step);
    r12.pc.push(p); r12.fc.push(f-p); r12.lc.push(100-f); r12.lcplot.push(pin(i)); r12.fplot=r12.fplot||[]; r12.fplot.push(f);
    var lo2=fLo(nn,i), hi2=fHi(nn,i), rng=Math.max(hi2-lo2,0.01), st2=rng/100;
    var raw=(b[i].c*((i<=100)?0.96:0.94)-lo2)/st2;
    var al=i<34?0.05:i<=50?0.04:i<=100?0.03:0.025;
    r12.mcdr.push(prevRaw===null?null:cl(al*raw+(1-al)*prevRaw));
    prevRaw=raw;
  }
  // ---------- R11 (fmcdx_pc / fmcdx_fc) ----------
  var r11={pc:[],fc:[],lc:[],lcplot:[]};
  for(i=0;i<n;i++){
    var N=Math.max(3,Math.min(i,100)), lo=fLo(N,i), hi=fHi(N,i);
    var rng=(hi-lo)===0?0.0001:(hi-lo), avg=(hi+lo)/2;
    var avg50=(fHi(50,i)+fLo(50,i))/2;
    var sma20v=0, c20=Math.min(i+1,20); for(j=i-c20+1;j<=i;j++) sma20v+=b[j].c; sma20v/=c20;
    var O=b[i].o, C=b[i].c, H=b[i].h, L=b[i].l;
    var fcraw=100-(hi-C)/rng*100+25;
    var big=(N>=100);
    var fc1 = big ? (C>O&&L>sma20v&&L>avg&&L>avg50) : (C>O&&L>sma20v&&L>avg);
    var fc2 = big ? (C>O&&C>sma20v&&C>avg&&C>avg50) : (C>O&&C>sma20v&&C>avg);
    var fc3 = big ? (C>sma20v&&O>avg&&O>avg50&&C>avg50&&C>avg) : (C>sma20v&&O>avg&&C>avg);
    var fc4 = big ? (C>=O&&H>avg&&C>avg50) : (C>=O&&H>avg&&C>avg);
    var fcv=(fc1||fc2||fc3||fc4)?100:fcraw;
    var floatC=cl(fcv);
    var pc1=(C-lo)/rng*100, pc2=(C-avg)/rng*100, pc3=(pc1+pc2)/2+25;
    var profit=cl(pc3);
    r11.pc.push(profit); r11.fc.push(floatC-profit); r11.lc.push(Math.abs(100-floatC)); r11.lcplot.push(pin(i)); r11.fplot=r11.fplot||[]; r11.fplot.push(floatC);
  }
  // ---------- MCD12 (fmcd adaptive on both) ----------
  var mcd={pc:[],fc:[],lc:[],lcplot:[]}, prevP=null, prevF=null;
  for(i=0;i<n;i++){
    var N2=Math.max(3,Math.min(i,100)), lo3=fLo(N2,i), hi3=fHi(N2,i);
    var rg=Math.max(hi3-lo3,0.01), st3=rg/100;
    var al2=i<34?0.05:i<=50?0.04:i<=100?0.03:0.025;
    var rawP=(b[i].c*((i<=100)?0.96:0.94)-lo3)/st3;
    var rawF=(b[i].c*((i<=100)?1.03:1.05)-lo3)/st3;
    var pcv=prevP===null?null:cl(al2*rawP+(1-al2)*prevP);
    var fcv2=prevF===null?null:cl(al2*rawF+(1-al2)*prevF);
    mcd.pc.push(pcv); mcd.fc.push((pcv==null||fcv2==null)?null:(fcv2-cl(pcv)));
    mcd.lc.push(fcv2==null?null:(100-fcv2)); mcd.lcplot.push(pin(i)); mcd.fplot=mcd.fplot||[]; mcd.fplot.push(fcv2);
    prevP=rawP; prevF=rawF;
  }
  function finish(v,hasFC){
    v.smaPC=sma2(v.pc,10); v.smaLC=sma2(v.lc,10); v.smaFC=hasFC?sma2(v.fc,10):null;
    v.gc=new Array(n); v.dc=new Array(n);
    for(i=0;i<n;i++){ v.gc[i]=crossO(v.smaPC,v.smaLC,i); v.dc[i]=crossU(v.smaPC,v.smaLC,i); }
    return v;
  }
  finish(r12,true); finish(r11,true); finish(mcd,false);
  // fund simulation + R12 DD/classification (unchanged)
  var frs=[]; for(i=0;i<n;i++){ var lo30=fLo(30,i), hi30=fHi(30,i); var d=(hi30-lo30); frs.push(d===0?0:(b[i].c-lo30)/d*100); }
  function fYs(src,N3,M3){ var alpha=M3/N3, out=[], pv=null; for(var q=0;q<src.length;q++){ pv=(pv===null)?src[q]:alpha*src[q]+(1-alpha)*pv; out.push(pv);} return out; }
  var fy1=fYs(frs,5,1), fy2=fYs(fy1,3,1), fund=[];
  for(i=0;i<n;i++) fund.push(cl(3*fy1[i]-2*fy2[i]));
  var fundSma=sma2(fund,5);
  var smaMcdr=sma2(r12.mcdr,10);
  r12.fund=fund; r12.fundSma=fundSma;
  r12.dd=new Array(n); r11.dd=new Array(n); mcd.dd=new Array(n);
  for(i=0;i<n;i++){
    var c1=(r12.mcdr[i]!=null&&smaMcdr[i]!=null)?(r12.mcdr[i]>smaMcdr[i]):false;
    var c2=b[i].c>b[i].o;
    var c3=(r12.mcdr[i]!=null&&r12.mcdr[i-1]!=null)?(r12.mcdr[i]>75&&r12.mcdr[i-1]<=75):false;
    var c4=(r12.mcdr[i]!=null&&r12.mcdr[i-1]!=null)?(r12.mcdr[i-1]<75&&r12.mcdr[i]>75):false;
    var mcdDD=c1&&c2&&c3&&c4;
    var x1=(r12.smaPC[i]!=null)?(r12.pc[i]>r12.smaPC[i]):false;
    var x3=(i>0)?(r12.pc[i]>75&&r12.pc[i-1]<=75):false;
    var x4=(i>0)?(r12.pc[i-1]<75&&r12.pc[i]>75):false;
    r12.dd[i]=mcdDD&&(x1||c2||(x3&&x4));
    mcd.dd[i]=mcdDD;
    r11.dd[i]=false;
  }
  r12.title='MCDX+12'; r11.title='MCDX+11'; mcd.title='MCD 12';
  // R12 classification
  var li=n-1;
  var up=(r12.smaPC[li]!=null&&r12.smaLC[li]!=null)?r12.smaPC[li]>r12.smaLC[li]:false;
  var down=(r12.smaPC[li]!=null&&r12.smaLC[li]!=null)?r12.smaPC[li]<r12.smaLC[li]:false;
  var ftr=(fundSma[li]!=null)?fund[li]>fundSma[li]:false, fmo=fund[li]>50;
  var sh1=(r12.pc[li]>80)&&(r12.lc[li]<=1)&&up&&(r12.smaPC[li]!=null&&fund[li]>r12.smaPC[li])&&ftr&&fmo;
  var sh2=(r12.pc[li]>90)&&(r12.fc[li]<10)&&(r12.lc[li]<1)&&(r12.smaPC[li]!=null&&r12.pc[li]>r12.smaPC[li]);
  var sh3=(r12.pc[li]>90)&&(r12.fc[li]<10)&&(r12.lc[li]<1);
  var shold=sh1||sh2||sh3;
  var bkr=(r12.pc[li]>50&&r12.pc[li]<80&&r12.lc[li]<10&&r12.smaPC[li]!=null&&r12.smaLC[li]!=null)?r12.smaPC[li]>r12.smaLC[li]:false;
  var acc=(r12.pc[li]<40)&&(r12.lc[li]>=20)&&up&&(r12.smaLC[li]!=null?fund[li]>r12.smaLC[li]:false)&&ftr&&fmo;
  var dist=(r12.pc[li]>85)&&(r12.lc[li]>5)&&down&&!ftr&&!fmo;
  r12.cls = dist?'Distribution' : shold?'Strong Hold' : bkr?'Breakout Ready' : acc?'Accumulation' : 'Neutral';
  S.mcdx={r12:r12,r11:r11,mcd:mcd};
}
function computeLoken(){
  var b=S.bars||[]; if(b.length<60) return;
  var c=b.map(function(x){return x.c}), n=c.length, i;
  var rsiB=pRsi(c,50), rsiH=pRsi(c,40);
  var bank=new Array(n), hot=new Array(n);
  for(i=0;i<n;i++){
    bank[i]=(rsiB[i]==null)?null:Math.max(0,Math.min(20,1.5*(rsiB[i]-50)));
    hot[i]=(rsiH[i]==null)?null:Math.max(0,Math.min(20,0.7*(rsiH[i]-30)));
  }
  var hotma2=pRmaNa(hot,2), bankma2=pSmaNa(bank,2), hotma7=pRmaNa(hot,7), bankma7=pEmaNa(bank,7),
      hotma31=pRmaNa(hot,31), bankma31=pEmaNa(bank,31);
  var hc=new Array(n), bc=new Array(n);
  for(i=0;i<n;i++){
    hc[i]=(hotma2[i]==null||hotma7[i]==null||hotma31[i]==null)?null:(hotma2[i]*34+hotma7[i]*33+hotma31[i]*33)/100;
    bc[i]=(bankma2[i]==null||bankma7[i]==null||bankma31[i]==null)?null:(bankma2[i]*70+bankma7[i]*20+bankma31[i]*10)/100;
  }
  var hotma=pEmaNa(hc,2);
  var bankma=pSmaNa(bc,1);
  var hotsignal=pRmaNa(hotma,2), banksignal=pRmaNa(bankma,4);
  var hb=new Array(n);
  for(i=0;i<n;i++){
    if(hot[i]==null||hotma[i]==null||hotsignal[i]==null||bankma[i]==null||banksignal[i]==null){ hb[i]=null; continue; }
    hb[i]=(hot[i]*10+hotma[i]*35+hotsignal[i]*15+bankma[i]*35+banksignal[i]*5)/100;
  }
  var major=pWma(hb,9);
  var lowmaster=new Array(n), lowamp=new Array(n);
  for(i=0;i<n;i++){
    if(bank[i]==null){ lowmaster[i]=null; lowamp[i]=null; continue; }
    var s6=bank[i]/2+bank[i]/3+bank[i]/4+bank[i]/5+bank[i]/6+bank[i]/7;
    lowmaster[i]=s6/6; lowamp[i]=s6;
  }
  var lowampsignal=pEmaNa(lowamp,31);
  var sig={};
  for(i=0;i<n;i++){
    sig[i]={
      topsig: crossUnder(bankma,banksignal,i)&&bank[i]!=null&&bank[i]<15&&hot[i]>10&&banksignal[i]>8,
      down: crossUnder(hotma,hotsignal,i),
      up: crossOver(hotma,hotsignal,i),
      bull: crossOver(bank,8.5,i)&&hot[i]>17&&bankma[i]>banksignal[i]&&hotma[i]>hotsignal[i]&&(i>=2&&bank[i-2]<6)&&(i>=5&&bank[i-5]<5)&&(i>=24&&bank[i-24]<12),
      bear: crossUnder(bank,8.5,i)&&hot[i]<18&&bankma[i]<banksignal[i]&&hotma[i]<hotsignal[i]&&bank[i]<5,
      entry: crossOver(hot,16,i)&&bank[i]>0&&(i>=3&&hot[i-3]<15)&&(i>=10&&hot[i-10]<13)&&(i>=20&&hot[i-20]<13),
      climax: crossOver(hb,19,i),
      bottom: crossUnder(hot,hb,i),
      greed: crossOver(lowampsignal,hb,i)&&lowampsignal[i]>12&&bank[i]>8.5,
      longsig: crossUnder(lowampsignal,banksignal,i)&&lowampsignal[i]<10
    };
  }
  S.lok={bank:bank,hot:hot,hotma:hotma,hotsignal:hotsignal,bankma:bankma,banksignal:banksignal,
         hbma:hb,major:major,lowampsignal:lowampsignal,sig:sig};
}
function weekKey(iso){
  var p=String(iso).split('-'); if(p.length!==3) return iso;
  var t=Date.UTC(parseInt(p[0],10),parseInt(p[1],10)-1,parseInt(p[2],10));
  var dow=new Date(t).getUTCDay(); /* 0=Sunday */
  return t-dow*86400000;
}
function weeklyBars(daily){
  var out=[],i,cur=null,key=null,k;
  for(i=0;i<daily.length;i++){
    var b=daily[i]; k=weekKey(b.d);
    if(k!==key){ if(cur) out.push(cur); cur={d:b.d,o:b.o,h:b.h,l:b.l,c:b.c,v:b.v||0}; key=k; }
    else { cur.h=Math.max(cur.h,b.h); cur.l=Math.min(cur.l,b.l); cur.c=b.c; cur.v=(cur.v||0)+(b.v||0); cur.d=b.d; }
  }
  if(cur) out.push(cur);
  return out;
}
function syncTfButtons(){
  var ids={tfM:'M',tfW:'W',tfD:'D',tf4H:'4H',tf1H:'1H',tf10M:'10M',tf5M:'5M'}, k, b;
  for(k in ids){ b=el(k); if(!b) continue; b.className='tf'+((S.tf===ids[k])?' on':''); if(S.tf===ids[k]) b.setAttribute('aria-current','true'); else b.removeAttribute('aria-current'); }
}
var BARS_STORE=null, BARS_IMPORT=null;
var TF_AR={'M':'شهري','W':'أسبوعي','4H':'٤ ساعات','D':'يومي','1H':'الساعة','10M':'١٠ دقايق','5M':'٥ دقايق'};
var TF_STORE={'M':'M','4H':'240','1H':'60','10M':'10','5M':'5'};
function loadBarstore(){
  if(BARS_IMPORT) return BARS_IMPORT;
  BARS_IMPORT=import('./data/bars/barstore.js').then(function(m){
    BARS_STORE=(m&&typeof m.loadBars==='function')?m:null;
    if(BARS_STORE) enableIntraday();
    return BARS_STORE;
  }).catch(function(){ BARS_STORE=null; return null; });
  return BARS_IMPORT;
}
function enableIntraday(){
  ['tfM','tf1H','tf10M','tf5M'].forEach(function(id){
    var b=el(id); if(!b) return;
    b.disabled=false; b.className='tf'; b.title='شموع محفوظة من مخزن الشموع';
  });
  var n=el('tfn');
  if(n) n.textContent='كل الفريمات بتتقرا من مخزن الشموع المحفوظ. لو ملف الفريم مش موجود بترجع لليومي.';
}
function barsFromStore(tk,tf){
  var tfk=TF_STORE[tf];
  if(!tfk) return Promise.reject(new Error('فريم غير مدعوم'));
  var sym='EGX_'+String(tk==null?'':tk).replace(/^EGX:/,'');
  return (BARS_STORE?Promise.resolve(BARS_STORE):loadBarstore()).then(function(m){
    if(!m) throw new Error('لا يوجد مخزن شموع');
    return m.loadBars(sym,tfk);
  }).then(function(res){
    if(!res||!res.t||!res.t.length) throw new Error('فاضي');
    var out=[];
    for(var i=0;i<res.t.length;i++){
      var t=res.t[i];
      var d=(typeof t==='number')?new Date(t<1e12?t*1000:t).toISOString().slice(0,10):String(t).slice(0,10);
      var o=+res.o[i],h=+res.h[i],l=+res.l[i],c=+res.c[i],v=+(res.v[i]||0);
      if(!(isFinite(o)&&isFinite(h)&&isFinite(l)&&isFinite(c)&&c>0&&h>=l)) continue;
      out.push({d:d,o:o,h:h,l:l,c:c,v:isFinite(v)?v:0});
    }
    if(out.length<30) throw new Error('قليل');
    return out;
  });
}
function store4H(){
  if(!S.barsDaily||!S.ticker) return;
  if(S.tf==='4H'){ syncTfButtons(); return; }
  var tk=S.ticker, seq=++S.reqSeq;
  S.tf='4H'; syncTfButtons();
  setStatus('بنزّل شموع ٤ ساعات لـ <b>'+esc(tk)+'</b>…');
  barsFromStore(tk,'4H').then(function(bars){
    if(seq!==S.reqSeq) return;
    buildSeries(tk,bars,false);
    syncTfButtons();
    setStatus('٤ ساعات حقيقية من TradingView · <b>'+bars.length.toLocaleString('en-US')+'</b> شمعة');
  }).catch(function(){
    if(seq!==S.reqSeq) return;
    S.tf='D'; syncTfButtons();
    buildSeries(tk,S.barsDaily,S.more);
    setStatus('<b>مش متاح ٤ ساعات للسهم ده</b> — مخزن الـ٤ ساعات فيه ٢٦٥ سهم بس. الشارت رجع لليومي.');
    try{ showToast('مش متاح ٤ ساعات للسهم ده — رجعنا لليومي'); }catch(e){}
  });
}
function storeTF(tf,fallback){
  if(!S.barsDaily||!S.ticker) return;
  if(S.tf===tf){ syncTfButtons(); return; }
  var tk=S.ticker, seq=++S.reqSeq;
  S.tf=tf; syncTfButtons();
  setStatus('بنزّل شموع '+TF_AR[tf]+' لـ <b>'+esc(tk)+'</b>…');
  barsFromStore(tk,tf).then(function(bars){
    if(seq!==S.reqSeq) return;
    buildSeries(tk,bars,false);
    syncTfButtons();
    setStatus('شموع '+TF_AR[tf]+' · <b>'+bars.length.toLocaleString('en-US')+'</b> شمعة من المخزن المحفوظ');
  }).catch(function(){
    if(seq!==S.reqSeq) return;
    S.tf=fallback||'D'; syncTfButtons();
    if(fallback==='W'){
      /* no weekly bars in the store: build them from the daily series this page already has,
         so the weekly view always draws instead of saying there is nothing */
      if(!S.barsW||!S.barsW.length) S.barsW=weeklyBars(S.barsDaily||[]);
      buildSeries(tk,S.barsW,false);
      setStatus('مفيش شموع أسبوعية في المخزن — الأسبوعي مجمّع من اليومي (<b>'+(S.barsW||[]).length+'</b> أسبوع).');
    }
    else { buildSeries(tk,S.barsDaily,S.more); setStatus('مفيش شموع '+TF_AR[tf]+' للسهم ده في المخزن — رجعت لليومي.'); }
  });
}
function applyTF(tf){
  if(!S.barsDaily) return;
  if(tf==='4H'&&BARS_STORE){ store4H(); return; }
  if(tf==='1H'||tf==='10M'||tf==='5M'){ storeTF(tf,'D'); return; }
  if(tf==='M'){ storeTF('M','D'); return; }
  if(tf==='W'&&BARS_STORE){ storeTF('W','W'); return; }
  S.tf=(tf==='W')?'W':((tf==='4H')?'4H':'D');
  var src=(S.tf==='W')?S.barsW:S.barsDaily;
  buildSeries(S.ticker,src,(S.tf==='W')?false:S.more);
  syncTfButtons();
}
function buildSeries(tk,bars,more){
  var i;
  if(!S.hide) S.hide={};
  S.ticker=tk; S.bars=bars; S.more=!!more; S.loadingOld=false;
  var _dist={}, _vsum=0, _n=bars.length, _k;
  for(_k=0;_k<_n;_k++){ _dist[bars[_k].c]=1; _vsum+=bars[_k].v||0; }
  if(_n<MIN_DRAW_BARS){
    showThinData(tk,'السهم ده عنده '+_n+' شمعة بس (أقل من '+MIN_DRAW_BARS+'). الشارت والمؤشرات مابيتحسبوش على بيانات أقل من كده.'); syncTfButtons(); return;
  }
  if(Object.keys(_dist).length<2 || _vsum<=0){
    showThinData(tk,'السهم ده مافيهوش حركة سعر في البيانات: كل الإقفالات '+Object.keys(_dist)[0]+' على '+_n+' جلسة'+( _vsum<=0?' ومفيش فوليوم':'')+'. مفيش حاجة تترسم ولا أرقام تتحسب.'); syncTfButtons(); return;
  }
  hideNoData();
  /* the legend names the timeframe actually drawn, whatever the switch was */
  try{ var _ls=el('legSym'); if(_ls) _ls.textContent=S.ticker+' · '+(({W:'1W','4H':'4H',M:'1M','1H':'1H','10M':'10M','5M':'5M'})[S.tf]||'1D')+' · EGX'; }catch(e){}
  S.up20=new Array(bars.length); S.lo10=new Array(bars.length);
  for(i=0;i<bars.length;i++){
    if(i>=19){ var mx=-Infinity; for(var q=i-19;q<=i;q++) mx=Math.max(mx,bars[q].h); S.up20[i]=mx; }
    if(i>=9){ var mn=Infinity; for(var q2=i-9;q2<=i;q2++) mn=Math.min(mn,bars[q2].l); S.lo10[i]=mn; }
  }
  S.ctx=makeCtx(bars.map(function(b){return b.o}),bars.map(function(b){return b.h}),
                bars.map(function(b){return b.l}),bars.map(function(b){return b.c}),
                bars.map(function(b){return b.v}));
  S.insts={};
  if(S.tf==='D'){
    for(i=0;i<PATS.length;i++){
      var list=[];
      try{ list=PATS[i].fn(S.ctx)||[]; }catch(e){ list=[]; }
      var seen={}, uniq=[];
      for(var u=0;u<list.length;u++){ if(!seen[list[u].j]){ seen[list[u].j]=1; uniq.push(list[u]); } }
      S.insts[PATS[i].id]=uniq;
    }
  }
  computeInd();
  S.view=defaultView();
  S.drawings=visibleInstances();
  renderHead(); renderRead(); renderPanel(); wireIndToggles(); drawChart();
}
function rowsToBars(rows){
  var out=[], i, d, o, h, l, c, v, ok;
  if(!rows||!rows.i||!rows.c) return out;
  for(i=0;i<rows.i.length;i++){
    d=IDX&&IDX.dates?IDX.dates[rows.i[i]]:null;
    o=+rows.o[i]; h=+rows.h[i]; l=+rows.l[i]; c=+rows.c[i]; v=+(rows.v?rows.v[i]:0);
    ok=!!d&&isFinite(o)&&isFinite(h)&&isFinite(l)&&isFinite(c)&&h>=l&&c>0;
    if(ok) out.push({d:d,o:o,h:h,l:l,c:c,v:isFinite(v)?v:0});
  }
  return out;
}
function loadOlder(){
  if(!S.more||S.loadingOld||!S.ticker) return;
  S.loadingOld=true; drawChart();
  var tk=S.ticker, anchor=S.view.start+S.view.count;
  fetchJSON('chart-data/'+encodeURIComponent(tk)+'-old.json',25000).then(function(rows){
    var old=rowsToBars(rows), add=old.length;
    S.barsDaily=old.concat(S.barsDaily); S.barsW=weeklyBars(S.barsDaily);
    S.more=!!rows.more;
    applyTF(S.tf);
    S.view=clampView({start:add+(anchor-S.view.count),count:S.view.count});
    S.drawings=visibleInstances();
    renderHead(); renderRead(); renderPanel(); wireIndToggles(); drawChart();
  }).catch(function(){
    S.loadingOld=false; drawChart();
  });
}
var EXTRA=null;
function loadExtra(){
  if(EXTRA) return Promise.resolve(EXTRA);
  return fetchJSON('chart-data-extra.json',30000).then(function(j){ EXTRA=j||{}; return EXTRA; });
}
function start(tk){
  tk=String(tk||'').toUpperCase(); CUR=tk;
  if(typeof stopSpeak==='function') stopSpeak();
  if(!IDX) return;
  if(IDX.tickers.indexOf(tk)<0){
    setStatus('مفيش شموع للسهم <b>'+esc(tk)+'</b> في داتا المنصة.');
    el('read').innerHTML='<div class="rrow">السهم ده مش داخل داتا الشموع في المنصة، فمفيش شارت يتعرض. '+
      '<a href="index.html">ارجع لفلاتر الأسهم</a> واختار سهم تاني.</div>';
    showNoData(tk,'السهم ده مش داخل داتا الشموع في المنصة ('+(IDX.tickers.length)+' سهم من '+((IDX&&IDX.universe)||'٢٩٩')+' عندهم شموع). اختار سهم تاني من فلترة الأسهم.');
    return;
  }
  hideNoData();
  setStatus('بنزّل شارت <b>'+esc(tk)+'</b>…');
  el('q').value=tk;
  var seq=++S.reqSeq;
  fetchJSON('chart-data/'+encodeURIComponent(tk)+'.json',20000).then(function(rows){
    if(seq!==S.reqSeq) return;
    useRows(tk,rows);
  }).catch(function(e){
    if(seq!==S.reqSeq) return;
    loadExtra().then(function(map){
      if(seq!==S.reqSeq) return;
      var rows=map?map[tk]:null;
      if(!rows) throw new Error('missing');
      useRows(tk,rows);
    }).catch(function(){
      if(seq!==S.reqSeq) return;
      showError('مش قادر أجيب شارت '+tk, e&&e.message?e.message:'network');
    });
  });
}
function useRows(tk,rows){
  var got=rowsToBars(rows);
  if(got.length<30){
    setStatus('مفيش داتا كفاية للسهم <b>'+esc(tk)+'</b> — لقيت <b>'+got.length+'</b> جلسة بس.');
    showNoData(tk,'داتا الشموع ناقصة — لقيت '+got.length+' جلسة بس، والرسم محتاج ٣٠ على الأقل.');
    var rd0=el('read'); if(rd0) rd0.innerHTML='<div class="rrow">السهم ده داتا شموعه ناقصة في المنصة، فمش هينفع نرسمه. جرّب سهم تاني من الخانة فوق.</div>';
    var pi0=el('patInfo'); if(pi0) pi0.innerHTML='<b>مفيش نماذج</b> · داتا السهم ناقصة.';
    return;
  }
  hideNoData();
  S.ticker=tk; S.barsDaily=got; S.barsW=weeklyBars(S.barsDaily); S.more=!!rows.more;
  try{ applyTF(S.tf); }catch(err){ showError('مش قادر أرسم شارت '+esc(tk),'الداتا شكلها ناقص'); }
  try{ history.replaceState(null,'','chart.html?ticker='+encodeURIComponent(tk)); }catch(e){}
}
function boot(){
  loadInd();
  loadBarstore();
  if(/[?&]dbg=1/.test(location.search)){
    window.__ind=function(){
      var out={}, idx=(S.bars?S.bars.length:0)-1, i, k;
      function tail(arr,k2){ var o=[],j; for(j=Math.max(0,arr.length-k2);j<arr.length;j++) o.push(arr[j]==null?null:Math.round(arr[j]*100)/100); return o; }
      if(S.mcdx){ ['r12','r11','mcd'].forEach(function(vv){ var VV=S.mcdx[vv]; ['pc','fc','lc','smaPC','smaFC','smaLC'].forEach(function(kk){ if(VV[kk]) out['mcdx_'+vv+'_'+kk]=tail(VV[kk],30); }); out['mcdx_'+vv+'_gc']=VV.gc.slice(-30); out['mcdx_'+vv+'_dc']=VV.dc.slice(-30); out['mcdx_'+vv+'_dd']=VV.dd.slice(-30); }); out['mcdx_r12_cls']=S.mcdx.r12.cls; out['mcdx_r12_mcdr']=tail(S.mcdx.r12.mcdr,30); out['mcdx_r12_fund']=tail(S.mcdx.r12.fund,30); }
      if(S.lok){ ['bank','hot','hotma','hotsignal','bankma','banksignal','hbma','major','lowampsignal'].forEach(function(kk){ out[kk]=tail(S.lok[kk],30); }); }
      if(S.iMa20) out.ma20=tail(S.iMa20,30);
      if(S.iEma50) out.ema50=tail(S.iEma50,30);
      out.ticker=S.ticker; out.n=(S.bars?S.bars.length:0);
      return out;
    };
  }
  setStatus('بنفتح الصفحة…');
  fetchJSON('chart-data-index.json',15000).then(function(ix){
    IDX=ix; ASOF=ix.asof||''; try{ window.__egxBarsV=String(ASOF).slice(0,10); }catch(e){}
    return fetchJSON('names_ar.json',15000).catch(function(){ return null; });
  }).then(function(na){
    NAMES=na;
    var list=IDX.tickers.slice().sort(), i, opts='';
    for(i=0;i<list.length;i++){
      var nm=(NAMES&&NAMES.names&&NAMES.names[list[i]])?NAMES.names[list[i]].ar:'';
      opts+='<option value="'+list[i]+'">'+esc(list[i])+(nm?' — '+esc(nm):'')+'</option>';
    }
    el('tickers').innerHTML=opts;
    var m=/[?&]ticker=([A-Za-z0-9._-]+)/.exec(location.search);
    var first=(m?m[1]:'').toUpperCase();
    if(!first) first=(IDX.tickers.indexOf('MMAT')>=0)?'MMAT':list[0];
    start(first);
  }).catch(function(e){
    showError('مش قادر أفتح صفحة الشارت', e&&e.message?e.message:'network');
  });
}
el('go').addEventListener('click',function(){ start(el('q').value.trim()); });
el('q').addEventListener('change',function(){ start(el('q').value.trim()); });
el('q').addEventListener('keydown',function(e){ if(e.key==='Enter'){ e.preventDefault(); start(el('q').value.trim()); } });
el('tTurtle').addEventListener('click',toggleTurtle);
function openPat(){ var w=el('patSheet'); if(w) w.hidden=false; el('tPats').setAttribute('aria-expanded','true'); el('tPats').classList.add('on'); }
function closePat(){ var w=el('patSheet'); if(w) w.hidden=true; el('tPats').setAttribute('aria-expanded','false'); }
el('tPats').addEventListener('click',function(e){
  e.preventDefault();
  var w=el('patSheet'); if(!w) return;
  if(w.hidden) openPat(); else closePat();
});
if(el('patBd')) el('patBd').addEventListener('click',closePat);
if(el('patClose')) el('patClose').addEventListener('click',closePat);
if(el('patList')) el('patList').addEventListener('click',function(e){
  var b=e.target.closest?e.target.closest('.prow'):null; if(!b) return;
  var id=b.getAttribute('data-id')||'';
  S.sel=id?id:null;
  if(id&&S.tf==='W') applyTF('D');
  closePat();
  if(S.bars){
    if(S.sel) focusPattern(S.sel);
    S.drawings=visibleInstances(); renderRead(); renderPanel(); drawChart();
  }
});
document.addEventListener('keydown',function(e){ if(e.key==='Escape'){ closePat(); if(S.fs) exitFS(); } });
document.addEventListener('pointerdown',function(e){
  var box=el('fsRes'); if(!box||box.hidden) return;
  if(e.target===el('fsQ')||box.contains(e.target)) return;
  box.hidden=true;
},true);
function toggleTurtle(){
  S.turtle=!S.turtle;
  var a=el('tTurtle'), b=el('fsTurtle');
  [a,b].forEach(function(x){ if(!x) return; x.classList.toggle('on',S.turtle); x.classList.toggle('off',!S.turtle); x.setAttribute('aria-pressed',S.turtle?'true':'false'); });
  if(S.bars){ renderHead(); renderRead(); drawChart(); }
}
function enterFS(){
  if(S.fs) return;
  var tv=el('tv'); if(!tv) return;
  S.fs=true;
  S._infoNext=el('patInfo')?el('patInfo').nextSibling:null;
  S._readNext=el('read')?el('read').nextSibling:null;
  tv.classList.add('tv-fs');
  if(el('fsRow')) el('fsRow').hidden=false;
  if(el('fsChips')) el('fsChips').hidden=false;
  if(el('patInfo')) tv.appendChild(el('patInfo'));
  if(el('read')) tv.appendChild(el('read'));
  document.body.classList.add('fs-open');
  if(el('fsBtn')){ el('fsBtn').textContent='⤡'; el('fsBtn').setAttribute('aria-label','اقفل ملء الشاشة'); }
  setTimeout(function(){ if(S.bars){ S.drawings=visibleInstances(); renderRead(); renderPanel(); drawChart(); } },60);
}
function exitFS(){
  if(!S.fs) return;
  var tv=el('tv'), wrap=tv?tv.parentNode:null;
  S.fs=false;
  if(tv) tv.classList.remove('tv-fs');
  if(el('fsRow')) el('fsRow').hidden=true;
  if(el('fsChips')) el('fsChips').hidden=true;
  if(el('fsRes')){ el('fsRes').hidden=true; el('fsRes').innerHTML=''; }
  if(el('fsQ')) el('fsQ').value='';
  document.body.classList.remove('fs-open');
  if(wrap){
    if(el('patInfo')){ if(S._infoNext&&S._infoNext.parentNode===wrap) wrap.insertBefore(el('patInfo'),S._infoNext); else wrap.appendChild(el('patInfo')); }
    if(el('read')){ if(S._readNext&&S._readNext.parentNode===wrap) wrap.insertBefore(el('read'),S._readNext); else wrap.appendChild(el('read')); }
  }
  if(el('fsBtn')){ el('fsBtn').textContent='⛶'; el('fsBtn').setAttribute('aria-label','ملء الشاشة'); }
  setTimeout(function(){ if(S.bars){ S.drawings=visibleInstances(); renderRead(); renderPanel(); drawChart(); } },60);
}
function fsSearch(){
  var box=el('fsRes'), q=el('fsQ').value.trim();
  if(!box) return;
  if(!q||!IDX){ box.hidden=true; box.innerHTML=''; return; }
  var qu=q.toUpperCase(), out=[], i, t, nm, hit, rank;
  for(i=0;i<IDX.tickers.length;i++){
    t=IDX.tickers[i]; nm=(NAMES&&NAMES.names&&NAMES.names[t])?NAMES.names[t].ar:'';
    hit=(t.indexOf(qu)>-1)||(nm&&nm.indexOf(q)>-1);
    if(!hit) continue;
    rank=(t===qu)?0:((t.indexOf(qu)===0)?1:2);
    out.push({t:t,nm:nm,rank:rank});
  }
  out.sort(function(a,b){ return a.rank-b.rank || (a.t.length-b.t.length) || (a.t<b.t?-1:1); });
  out=out.slice(0,8);
  box.innerHTML=out.length?out.map(function(o){ return '<button type="button" data-t="'+o.t+'"><span class="rk">'+esc(o.t)+'</span><span class="rn">'+esc(o.nm||'')+'</span></button>'; }).join(''):'<button type="button" disabled>مفيش سهم بالاسم ده</button>';
  box.hidden=false;
}
var IND_ROWS=[
 {k:'ema50100',ar:'EMA 50/100',g:'mine',c:'#ff0000'},
 {k:'loken',ar:'LOKEN 𓃓 (v4) BULLISH MCDX v2.2',g:'mine',c:'#00862c'},
 {k:'mcdx',ar:'MCDX Master',g:'mine',c:'#39FF14'},
 {k:'ma10',ar:'متوسط ١٠',g:'top',c:'#f06292'},
 {k:'ma20',ar:'متوسط ٢٠',g:'top',c:'#ffd54f'},
 {k:'ma50',ar:'متوسط ٥٠',g:'top',c:'#ba68c8'},
 {k:'ma200',ar:'متوسط ٢٠٠',g:'top',c:'#cfd8dc'},
 {k:'bb',ar:'بولنجر ٢٠/٢',g:'top',c:'#78909c'},
 {k:'macd',ar:'MACD ١٢/٢٦/٩',g:'bot',c:'#29b6f6'},
 {k:'rsi',ar:'RSI ١٤',g:'bot',c:'#ab47bc'}
];
function renderInd(){
  var mine='', top='', bot='', i, r, html;
  for(i=0;i<IND_ROWS.length;i++){
    r=IND_ROWS[i];
    html='<button class="prow'+(S.ind[r.k]?' on':'')+'" type="button" data-k="'+r.k+'"><span class="pn"><span style="background:'+r.c+';display:inline-block;width:9px;height:9px;border-radius:2px;margin-inline-end:7px"></span>'+r.ar+'</span><span class="sw"></span></button>';
    if(r.g==='mine') mine+=html; else if(r.g==='top') top+=html; else bot+=html;
  }
  if(S.ind.mcdx){
    var seg='<div style="display:flex;gap:6px;padding:2px 2px 8px"><button type="button" data-mcdx="r12" class="prow'+(S.ind.mcdxMode==='r12'?' on':'')+'" style="flex:1;min-height:40px;justify-content:center">MCDX+12</button><button type="button" data-mcdx="r11" class="prow'+(S.ind.mcdxMode==='r11'?' on':'')+'" style="flex:1;min-height:40px;justify-content:center">MCDX+11</button><button type="button" data-mcdx="mcd" class="prow'+(S.ind.mcdxMode==='mcd'?' on':'')+'" style="flex:1;min-height:40px;justify-content:center">MCD 12</button></div>';
    mine=mine+seg;
  }
  if(el('indMine')) el('indMine').innerHTML=mine;
  if(el('indTop')) el('indTop').innerHTML=top;
  if(el('indBot')) el('indBot').innerHTML=bot;
}
function openInd(){ var w=el('indSheet'); if(!w) return; renderInd(); w.hidden=false; el('indBtn').setAttribute('aria-expanded','true'); el('indBtn').classList.add('on'); }
function closeInd(){ var w=el('indSheet'); if(w) w.hidden=true; var b=el('indBtn'); if(b){ b.setAttribute('aria-expanded','false'); b.classList.remove('on'); } }
function toggleInd(k){
  if(!(k in S.ind)) return;
  S.ind[k]=!S.ind[k];
  saveInd(); renderInd();
  if(S.bars){
    if(S.ind[k] && ((k==='loken'&&!S.lok)||(k==='mcdx'&&!S.mcdx))) computeInd();
    S.drawings=visibleInstances(); renderRead(); renderPanel(); drawChart();
  }
}
if(el('indBtn')) el('indBtn').addEventListener('click',function(e){ e.preventDefault(); var w=el('indSheet'); if(!w) return; if(w.hidden) openInd(); else closeInd(); });
if(el('fsInd')) el('fsInd').addEventListener('click',function(e){ e.preventDefault(); openInd(); });
if(el('indBd')) el('indBd').addEventListener('click',closeInd);
if(el('indClose')) el('indClose').addEventListener('click',closeInd);
['indMine','indTop','indBot'].forEach(function(id){
  var box=el(id);
  if(box) box.addEventListener('click',function(e){
    var m=e.target.closest?e.target.closest('[data-mcdx]'):null;
    if(m){ e.preventDefault(); S.ind.mcdxMode=m.getAttribute('data-mcdx'); saveInd(); renderInd(); if(S.bars) drawChart(); return; }
    var b=e.target.closest?e.target.closest('.prow'):null; if(!b) return; toggleInd(b.getAttribute('data-k')); });
});
document.addEventListener('keydown',function(e){ if(e.key==='Escape') closeInd(); });
if(el('fsBtn')) el('fsBtn').addEventListener('click',function(){ if(S.fs) exitFS(); else enterFS(); });
if(el('fsClose')) el('fsClose').addEventListener('click',exitFS);
if(el('fsPats')) el('fsPats').addEventListener('click',function(){ openPat(); });
if(el('fsTurtle')) el('fsTurtle').addEventListener('click',toggleTurtle);
if(el('fsQ')){
  el('fsQ').addEventListener('input',fsSearch);
  el('fsQ').addEventListener('keydown',function(e){ if(e.key==='Enter'){ e.preventDefault(); var b=el('fsRes').querySelector('button[data-t]'); if(b){ el('fsRes').hidden=true; var t=b.getAttribute('data-t'); el('fsQ').value=''; start(t); } } });
}
if(el('fsRes')) el('fsRes').addEventListener('click',function(e){ var b=e.target.closest?e.target.closest('button[data-t]'):null; if(!b) return; var t=b.getAttribute('data-t'); el('fsRes').hidden=true; el('fsQ').value=''; start(t); });
function tfAr(){ return S.tf==='W'?'أسبوعي':(S.tf==='4H'?'٤ ساعات':'يومي'); }
function analysisLine(){
  var parts=[(S.ticker||'')+' — '+tfAr()], b=S.bars, v=S.view, i, px='';
  if(b&&v){ i=Math.min(b.length-1, v.start+v.count-1); if(b[i]) px=f2(b[i].c); }
  if(px) parts.push(px);
  var pn='';
  if(S.sel){ var p=patById(S.sel); if(p) pn=p.ar; }
  else if(S.drawings&&S.drawings.length) pn=S.drawings[0].pat.ar;
  if(pn) parts.push(pn);
  return parts.join(' — ');
}
function legacyCopy(t){
  try{
    var ta=document.createElement('textarea'); ta.value=t; ta.setAttribute('readonly','');
    ta.style.cssText='position:fixed;top:-1000px;left:0;opacity:0'; document.body.appendChild(ta);
    ta.select(); ta.setSelectionRange(0,t.length);
    var ok=document.execCommand('copy'); document.body.removeChild(ta); return !!ok;
  }catch(e){ return false; }
}
function copyText(t){
  if(navigator.clipboard&&navigator.clipboard.writeText){
    return navigator.clipboard.writeText(t).then(function(){ return true; }).catch(function(){ return legacyCopy(t); });
  }
  return Promise.resolve(legacyCopy(t));
}
var toastT=null;
function showToast(txt,status){
  var w=el('toast'); if(!w) return;
  el('toastTxt').textContent=txt;
  el('toastSt').textContent=status||'';
  w.hidden=false;
  clearTimeout(toastT); toastT=setTimeout(function(){ w.hidden=true; },9000);
}
/* ---------- تحليل منطوق ---------- */
var SP0=['صفر','واحد','اتنين','تلاتة','أربعة','خمسة','ستة','سبعة','تمانية','تسعة'];
var SP10=['عشرة','حداشر','اتناشر','تلتاشر','أربعتاشر','خمستاشر','ستاشر','سبعتاشر','تمنتاشر','تسعتاشر'];
var SPT=['','عشرة','عشرين','تلاتين','أربعين','خمسين','ستين','سبعين','تمانين','تسعين'];
var SPH=['','مية','ميتين','تلتمية','أربعمية','خمسمية','ستمية','سبعمية','تمنمية','تسعمية'];
function sp3(n){
  var out=[], hh=Math.floor(n/100), r=n%100;
  if(hh) out.push(SPH[hh]);
  if(r){
    if(r<10) out.push(SP0[r]);
    else if(r<20) out.push(SP10[r-10]);
    else { var t=Math.floor(r/10), u=r%10; out.push(SPT[t]); if(u) out.push(SP0[u]); }
  }
  return out.join(' و');
}
function spInt(n){
  n=Math.round(Math.abs(n));
  if(n===0) return 'صفر';
  var parts=[], th=Math.floor(n/1000), rest=n%1000;
  if(th){ if(th===1) parts.push('ألف'); else if(th===2) parts.push('ألفين'); else parts.push(sp3(th)+' آلاف'); }
  if(rest) parts.push(sp3(rest));
  return parts.join(' و');
}
function spPrice(x){ var i=Math.floor(x), f=Math.round((x-i)*100); if(f>=100){ i++; f=0; } return spInt(i)+' جنيه'+(f?' و'+spInt(f)+' قرش':''); }
function spPct(x){ return spInt(Math.round(Math.abs(x)))+' في المية'; }
function maAt(arr,n,i){ if(i<n-1) return null; var s=0,k; for(k=i-n+1;k<=i;k++) s+=arr[k]; return s/n; }
function analysisData(){
  var b=S.bars; if(!b||b.length<60) return null;
  var n=b.length, last=b[n-1], prev=b[n-2]||last, i, j;
  var c=last.c, closes=b.map(function(x){return x.c}), vols=b.map(function(x){return x.v||0});
  var v20=maAt(vols,20,n-1), v60=maAt(vols,60,n-1);
  var ma10=maAt(closes,10,n-1), ma20=maAt(closes,20,n-1), ma50=maAt(closes,50,n-1), ma200=maAt(closes,200,n-1);
  var ma20prev=maAt(closes,20,n-11);
  var slope=(ma20!=null&&ma20prev!=null)?(ma20-ma20prev):null;
  var K=3, hs=[], ls=[];
  for(i=Math.max(K,n-90);i<n-K;i++){
    var isH=true, isL=true;
    for(j=i-K;j<=i+K;j++){ if(j===i) continue; if(b[j].h>=b[i].h) isH=false; if(b[j].l<=b[i].l) isL=false; }
    if(isH) hs.push(b[i].h);
    if(isL) ls.push(b[i].l);
  }
  var hh=(hs.length>=2)?(hs[hs.length-1]>hs[hs.length-2]):null;
  var hl=(ls.length>=2)?(ls[ls.length-1]>ls[ls.length-2]):null;
  var lo20=Infinity, hi20=-Infinity;
  for(i=Math.max(0,n-20);i<n;i++){ if(b[i].l<lo20) lo20=b[i].l; if(b[i].h>hi20) hi20=b[i].h; }
  var res=null, sup=null;
  for(i=Math.max(0,n-60);i<n;i++){
    if(b[i].h>c&&(res==null||b[i].h<res)) res=b[i].h;
    if(b[i].l<c&&(sup==null||b[i].l>sup)) sup=b[i].l;
  }
  if(res==null) res=hi20;
  if(sup==null) sup=lo20;
  var outIdx=-1;
  if(v20>0){ for(i=Math.max(0,n-10);i<n;i++){ if(vols[i]>=3*v20) outIdx=i; } }
  var above=0, below=0, pairs=0;
  if(ma10!=null){ pairs++; if(c>=ma10) above++; else below++; }
  if(ma20!=null){ pairs++; if(c>=ma20) above++; else below++; }
  if(ma50!=null){ pairs++; if(c>=ma50) above++; else below++; }
  if(ma200!=null){ pairs++; if(c>=ma200) above++; else below++; }
  var maScore=0;
  if(ma20!=null) maScore+=(c>=ma20?1:-1);
  if(ma50!=null) maScore+=(c>=ma50?1:-1);
  if(ma200!=null) maScore+=(c>=ma200?1:-1);
  if(slope!=null) maScore+=(slope>0?1:-1);
  var pivScore=(hh===true&&hl===true)?1:((hh===false&&hl===false)?-1:0);
  var score=maScore+pivScore, trend;
  if(maScore<0&&pivScore>0) trend='mixed_down';
  else if(maScore>0&&pivScore<0) trend='mixed_up';
  else trend=(score>=2?'up':(score<=-2?'down':'flat'));
  return {c:c,ma10:ma10,ma20:ma20,ma50:ma50,ma200:ma200,slope:slope,hh:hh,hl:hl,
          lo20:lo20,hi20:hi20,res:res,sup:sup,vToday:vols[n-1],v20:v20,v60:v60,outIdx:outIdx,
          above:above,below:below,pairs:pairs,score:score,maScore:maScore,pivScore:pivScore,trend:trend,n:n,lastDate:last.d};
}
function isoNums(s){ return String(s).replace(/[0-9][0-9.,+\-%]*/g,function(m){ return '\u2066'+m+'\u2069'; }); }
function analysisText(){
  var d=analysisData();
  if(!d) return {txt:'مفيش داتا كفاية للتحليل.', spk:'مفيش داتا كفاية للتحليل.'};
  var txt=[], spk=[];
  var tf=tfAr();
  // 1) الاتجاه
  function abovePhrase(){
    if(!d.pairs) return 'مفيش متوسطات محسوبة';
    if(d.above===0) return 'السعر تحت '+(d.pairs===4?'الأربعة كلهم':spInt(d.pairs)+' متوسطات');
    if(d.above===d.pairs) return 'السعر فوق '+(d.pairs===4?'الأربعة كلهم':spInt(d.pairs)+' متوسطات');
    return 'السعر فوق '+spInt(d.above)+' من '+spInt(d.pairs);
  }
  var slopeTxt=(d.slope==null)?'':('متوسط ٢٠ '+(d.slope>0?'طالع':'نازل')+' على آخر ١٠ جلسات');
  var slopeSpk=(d.slope==null)?'':('متوسط عشرين جلسة '+(d.slope>0?'طالع':'نازل')+' على آخر عشر جلسات');
  var pivTxt=(d.hh!=null&&d.hl!=null)?((d.hh&&d.hl)?'قمم وقيعان أعلى':((!d.hh&&!d.hl)?'قمم وقيعان أقل':'قمم وقيعان متلخبطة')):'';
  if(d.trend==='mixed_down'||d.trend==='mixed_up'){
    var mMix=(d.trend==='mixed_down')?'أعلى':'أقل';
    txt.push('الاتجاه: إشارات متضاربة — '+abovePhrase()+(slopeTxt?' و'+slopeTxt:'')+'، بس القمم والقيعان لسه '+mMix+'.');
    spk.push('الاتجاه: إشارات متضاربة. '+abovePhrase()+(slopeSpk?' و'+slopeSpk:'')+'، بس القمم والقيعان لسه '+mMix+'.');
  } else {
    var trAr=d.trend==='up'?'صاعد':(d.trend==='down'?'هابط':'عرضي');
    var parts=[abovePhrase()], partsS=[abovePhrase()];
    if(slopeTxt){ parts.push(slopeTxt); partsS.push(slopeSpk); }
    if(pivTxt){ parts.push(pivTxt); partsS.push(pivTxt); }
    txt.push('الاتجاه '+trAr+': '+parts.join('، ')+'.');
    spk.push('الاتجاه '+trAr+'. '+partsS.join('، ')+'.');
  }
  // 2) قوة الحركة
  if(d.vToday>0&&d.v20>0){
    var r=d.vToday/d.v20;
    var lvlTxt = r<0.7?'فوليوم ضعيف':(r>1.5?'فوليوم عالي غير معتاد':'فوليوم طبيعي');
    var lvlSpk = r<0.7?'فوليوم ضعيف':(r>1.5?'فوليوم عالي غير معتاد':'فوليوم طبيعي');
    var judge = (d.trend==='up'&&r>=1)?'الحركة مدعومة بفوليوم':((d.trend==='up'&&r<0.7)?'الحركة على فوليوم ضعيف':((d.trend==='down'&&r<0.7)?'الهبوط على فوليوم ضعيف':((d.trend==='down'&&r>1.5)?'الهبوط مدعوم بفوليوم عالي':'مفيش إشارة قوية من الفوليوم')));
    txt.push('قوة الحركة: فوليوم الجلسة '+Math.round(r*100)+'% من متوسط ٢٠ جلسة و'+(d.v60>0?Math.round(d.vToday/d.v60*100):'—')+'% من متوسط ٦٠ — '+lvlTxt+'، '+judge+'.');
    spk.push('قوة الحركة. فوليوم الجلسة '+spPct(r*100)+' من متوسط عشرين جلسة'+(d.v60>0?' و'+spPct(d.vToday/d.v60*100)+' من متوسط ستين جلسة':'')+'، '+lvlSpk+'، '+judge+'.');
  } else {
    txt.push('قوة الحركة: فوليوم الجلسة الأخيرة مش متاح في الداتا، فمش هحكم على الفوليوم.');
    spk.push('قوة الحركة. فوليوم الجلسة الأخيرة مش متاح في الداتا، فمش هحكم على الفوليوم.');
  }
  if(d.outIdx>=0){
    txt.push('فيه يوم فوليوم شاذ في آخر ١٠ جلسات: '+dAr(S.bars[d.outIdx].d)+' بفوليوم '+Math.round(S.bars[d.outIdx].v/d.v20)+' أضعاف المتوسط.');
    spk.push('وفيه يوم فوليوم شاذ في آخر عشر جلسات: '+dAr(S.bars[d.outIdx].d)+'، بفوليوم '+spInt(Math.round(S.bars[d.outIdx].v/d.v20))+' أضعاف المتوسط.');
  }
  // 3) النموذج
  var p=S.sel?patById(S.sel):null;
  if(p){
    txt.push('النموذج: '+p.ar+'، درجة '+p.grade+'، '+p.n.toLocaleString('en-US')+' حالة في الكتالوج، فائض +'+p.ex.toFixed(2)+' نقطة بعد ٥ جلسات.');
    spk.push('النموذج المختار '+p.ar+'، درجته '+p.grade+'، عدد حالاته في الكتالوج '+spInt(p.n)+'، وفايضه بعد خمس جلسات '+spPrice(p.ex)+'.');
  } else {
    txt.push('النموذج: مفيش نمط مختار.');
    spk.push('النموذج: مفيش نمط مختار.');
  }
  // 4) الخلاصة
  var volUp=(d.vToday>0&&d.v20>0)?(d.vToday/d.v20):null;
  var narrow=(d.c>0&&((d.res-d.sup)/d.c)<0.01);
  var concl, conclS;
  if(narrow){
    concl='السهم محصور في نطاق ضيق بين '+f2(d.sup)+' و'+f2(d.res)+' — استنى خروج منه.';
    conclS='السهم محصور في نطاق ضيق بين '+spPrice(d.sup)+' و'+spPrice(d.res)+'. استنى خروج منه.';
  } else if(d.trend==='mixed_down'||d.trend==='mixed_up'){
    concl='إشارات متضاربة — استنى وضوح: فوق '+f2(d.res)+' أو تحت '+f2(d.sup)+'.';
    conclS='إشارات متضاربة. استنى وضوح: فوق '+spPrice(d.res)+'، أو تحت '+spPrice(d.sup)+'.';
  } else if(d.trend==='down'){
    if(volUp!=null&&volUp<0.7){ concl='استنى — مفيش سبب تدخل: الاتجاه هابط والهبوط على فوليوم ضعيف.'; conclS='استنى. مفيش سبب تدخل. الاتجاه هابط والهبوط على فوليوم ضعيف.'; }
    else { concl='ابعد — الاتجاه هابط، والكلام يتغير لو قفل فوق '+f2(d.res)+'.'; conclS='ابعد. الاتجاه هابط، والكلام يتغير لو قفل فوق '+spPrice(d.res)+'.'; }
  } else if(d.trend==='up'){
    if(volUp!=null&&volUp>=1){ concl='الحركة مدعومة — أقرب منطقة اهتمام فوق '+f2(d.res)+'، والوقف تحت '+f2(d.sup)+'.'; conclS='الحركة مدعومة. أقرب منطقة اهتمام فوق '+spPrice(d.res)+'، والوقف تحت '+spPrice(d.sup)+'.'; }
    else { concl='صاعد بس الفوليوم مش سانده — استنى تأكيد فوق '+f2(d.res)+'.'; conclS='صاعد، بس الفوليوم مش سانده. استنى تأكيد فوق '+spPrice(d.res)+'.'; }
  } else {
    concl='مفيش اتجاه — استنى كسر '+f2(d.res)+' فوق أو '+f2(d.sup)+' تحت.'; conclS='مفيش اتجاه. استنى كسر '+spPrice(d.res)+' فوق، أو '+spPrice(d.sup)+' تحت.';
  }
  txt.push('الخلاصة: '+concl);
  spk.push('الخلاصة. '+conclS);
  // 5) اللي يغيّر الكلام
  if(narrow){
    txt.push('اللي يغيّر الكلام: خروج من النطاق '+f2(d.sup)+' – '+f2(d.res)+'.');
    spk.push('اللي يغيّر الكلام: خروج من النطاق بين '+spPrice(d.sup)+' و'+spPrice(d.res)+'.');
  } else {
    var upNote=(d.c>=d.res)?' (السعر عند أعلى قمة في ٢٠ جلسة)':'';
    txt.push('اللي يغيّر الكلام: فوق '+f2(d.res)+upNote+'، وتحت '+f2(d.sup)+'.');
    spk.push('اللي يغيّر الكلام: مستوى فوق '+spPrice(d.res)+(upNote?'. السعر عند أعلى قمة في عشرين جلسة':'')+'، ومستوى تحت '+spPrice(d.sup)+'.');
  }
  return {txt:isoNums(txt.join(' ')), spk:spk.join(' '), trend:d.trend};
}
var SPK={on:false,u:null,voice:null};
function pickVoice(){
  if(!('speechSynthesis' in window)) return null;
  var vs=speechSynthesis.getVoices()||[];
  if(!vs.length) return null;
  var eg=[], ar=[];
  for(var i=0;i<vs.length;i++){ var l=(vs[i].lang||'').toLowerCase(); if(l.indexOf('ar-eg')===0) eg.push(vs[i]); else if(l.indexOf('ar')===0) ar.push(vs[i]); }
  return eg[0]||ar[0]||null;
}
function syncAnBtn(){
  var on=SPK.on;
  var a=el('anBtn'), b=el('fsAn');
  if(a){ a.textContent=on?'وقف ■':'تحليل 🔊'; a.classList.toggle('on',on); }
  if(b){ b.textContent=on?'وقف ■':'تحليل 🔊'; b.classList.toggle('on',on); }
}
function stopSpeak(){
  try{ if('speechSynthesis' in window) speechSynthesis.cancel(); }catch(e){}
  SPK.on=false; SPK.u=null; syncAnBtn();
}
function speakAnalysis(){
  var A=analysisText();
  if(!('speechSynthesis' in window)){ showToast(A.txt,'مفيش صوت عربي على الجهاز'); return; }
  var v=pickVoice();
  if(!v){
    // الأصوات بتوصل متأخرة في كروم — نستنى مرة واحدة
    setTimeout(function(){
      var v2=pickVoice();
      if(!v2){ console.log('[voice] none'); showToast(A.txt,'مفيش صوت عربي على الجهاز'); return; }
      startSpeak(A,v2);
    },350);
    return;
  }
  startSpeak(A,v);
}
function startSpeak(A,v){
  try{ speechSynthesis.cancel(); }catch(e){}
  var u=new SpeechSynthesisUtterance(A.spk);
  u.voice=v; u.lang=v.lang||'ar-EG'; u.rate=0.95; u.pitch=1;
  u.onend=function(){ SPK.on=false; syncAnBtn(); };
  u.onerror=function(){ SPK.on=false; syncAnBtn(); };
  SPK.u=u; SPK.on=true; SPK.voice=v;
  console.log('[voice] '+(v.name||'')+' | '+v.lang+' | rate 0.95 | chars '+A.spk.length);
  showToast(A.txt, 'بيتكلم بصوت '+(v.lang||'ar'));
  try{ speechSynthesis.speak(u); }catch(e){ SPK.on=false; showToast(A.txt,'مفيش صوت عربي على الجهاز'); }
  syncAnBtn();
}
function toggleSpeak(){ if(SPK.on) stopSpeak(); else speakAnalysis(); }
function doCopy(){
  var t=analysisLine();
  copyText(t).then(function(ok){ showToast(t, ok?'اتنسخ ✓':'دوس «انسخ»'); });
}
function wireIndToggles(){
  var lg=el('leg'); if(!lg||lg._tog) return; lg._tog=1;
  lg.addEventListener('click',function(ev){
    var b=ev.target&&ev.target.closest?ev.target.closest('[data-k]'):null;
    if(!b) return;
    var k=b.getAttribute('data-k');
    if(k==='__all'){ S.hide={}; }
    else if(k){ if(S.hide[k]) delete S.hide[k]; else S.hide[k]=1; }
    saveHide(); renderHead(); drawChart();
    ev.preventDefault(); ev.stopPropagation();
  });
}
if(el('anBtn')) el('anBtn').addEventListener('click',toggleSpeak);
if(el('fsAn')) el('fsAn').addEventListener('click',toggleSpeak);
if(el('anCopy')) el('anCopy').addEventListener('click',doCopy);
if(el('fsAnCopy')) el('fsAnCopy').addEventListener('click',doCopy);
window.addEventListener('pagehide',stopSpeak);
document.addEventListener('visibilitychange',function(){ if(document.hidden) stopSpeak(); });
if(el('tfW')) el('tfW').addEventListener('click',function(){ applyTF('W'); });
if(el('tfD')) el('tfD').addEventListener('click',function(){ applyTF('D'); });
if(el('tf4H')) el('tf4H').addEventListener('click',function(){ applyTF('4H'); });
if(el('tfM')) el('tfM').addEventListener('click',function(){ applyTF('M'); });
if(el('tf1H')) el('tf1H').addEventListener('click',function(){ applyTF('1H'); });
if(el('tf10M')) el('tf10M').addEventListener('click',function(){ applyTF('10M'); });
if(el('tf5M')) el('tf5M').addEventListener('click',function(){ applyTF('5M'); });
el('zIn').addEventListener('click',function(){ zoomBy(0.8); });
el('zOut').addEventListener('click',function(){ zoomBy(1.25); });
el('zLast').addEventListener('click',function(){ S.view=defaultView(); S.drawings=visibleInstances(); renderRead(); renderPanel(); drawChart(); });
/* pan + zoom */
var ptrs={}, lastDist=0, moved=false;
function dist(){ var k=Object.keys(ptrs); if(k.length<2) return 0;
  var a=ptrs[k[0]], b=ptrs[k[1]]; var dx=a.x-b.x, dy=a.y-b.y; return Math.sqrt(dx*dx+dy*dy); }
cv.addEventListener('pointerdown',function(e){
  ptrs[e.pointerId]={x:e.clientX,y:e.clientY}; moved=false;
  S._t0=Date.now(); S._x0=e.clientX; S._y0=e.clientY;
  if(cv.setPointerCapture) cv.setPointerCapture(e.pointerId);
  if(Object.keys(ptrs).length===2) lastDist=dist();
});
cv.addEventListener('pointermove',function(e){
  var prev=ptrs[e.pointerId]; if(!prev) return;
  ptrs[e.pointerId]={x:e.clientX,y:e.clientY};
  var ids=Object.keys(ptrs);
  if(ids.length>=2){
    var d=dist(); if(lastDist>0&&d>0) zoomBy(lastDist/d); lastDist=d; moved=true;
  } else {
    var dx=e.clientX-prev.x;
    if(Math.abs(dx)>2){
      moved=true;
      var W=cv.parentNode.clientWidth||880, v=S.view||defaultView();
      var plotW=W-(W<520?40:50)-5;
      var barsPerPx=v.count/Math.max(1,plotW);
      panBy(-dx*barsPerPx); /* drag right = older bars, like TradingView */
    }
  }
});
function endPtr(e){ delete ptrs[e.pointerId]; lastDist=0; }
cv.addEventListener('pointerup',function(e){
  var tap=(S.fs&&!moved&&S._t0&&(Date.now()-S._t0)<320&&Math.abs(e.clientX-S._x0)<10&&Math.abs(e.clientY-S._y0)<10);
  S._t0=0;
  endPtr(e);
  if(tap) exitFS();
});
cv.addEventListener('pointercancel',endPtr);
cv.addEventListener('pointerleave',function(e){ if(ptrs[e.pointerId]) endPtr(e); });
cv.addEventListener('wheel',function(e){
  e.preventDefault();
  var r=cv.getBoundingClientRect();
  var frac=(e.clientX-r.left)/Math.max(1,r.width);
  zoomBy(e.deltaY>0?1.12:0.89,1-frac);
},{passive:false});
var rt=null;
window.addEventListener('resize',function(){
  clearTimeout(rt);
  rt=setTimeout(function(){ if(!S.bars) return; S.drawings=visibleInstances(); renderRead(); renderPanel(); drawChart(); },150);
});
window.addEventListener('error',function(ev){
  if(!S.bars) showError('حصل خطأ والصفحة واقفة',(ev&&ev.message)||'script error');
});
window.EGXDRAW={S:S,cv:cv,redraw:drawChart,setScale:function(m){ S.scale=m; drawChart(); }};
boot();
})();
