/* picks-v2.js — بلوك المعيار الجديد (v2) في تبويب «الفلاتر اختارت».
   كل رقم من data/picks-v2.json، ومفيش أي رقم مكتوب هنا.
   القايمة القديمة (v1) اللي filter-picks.js بيرسمها في #fsBlock بتفضل زي ما هي تحت فاصل واضح. */
(function(){
'use strict';
var SRC='data/picks-v2.json';

function esc(s){ return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];}); }
function iso(t){ return '\u2066'+t+'\u2069'; }
function num(x,d){ if(x==null||isNaN(Number(x))) return '—'; return iso(Number(x).toLocaleString('en-US',{minimumFractionDigits:(d==null?2:d),maximumFractionDigits:(d==null?2:d)})); }
function pc(x){ if(x==null||isNaN(Number(x))) return '—'; var v=Number(x); return iso((v>0?'+':(v<0?'−':''))+Math.abs(v).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})+'%'); }
function dTag(d){ d=String(d||''); return d.length>=10?(iso(d.slice(8,10)+'/'+d.slice(5,7)+'/'+d.slice(0,4))):''; }

var CSS=
'#pv2{margin:12px 0 4px;background:#fff;border:1px solid #e4e7ec;border-radius:14px;padding:12px 13px 11px}'+
'#pv2 .pv-h{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;margin:0 0 6px}'+
'#pv2 .pv-h b{font-size:14.5px}'+
'#pv2 .pv-h span{font-size:11px;color:#5b6472}'+
'#pv2 .pv-badge{font-size:10px;font-weight:800;padding:2px 6px;border-radius:6px;background:#1d4ed8;color:#fff;letter-spacing:.3px}'+
'#pv2 .pv-empty{background:#fff8e6;border:1px solid #f2e2b8;border-radius:10px;padding:9px 11px;margin:8px 0;font-size:12px;line-height:1.75;color:#5a4300}'+
'#pv2 .pv-empty b{color:#3d2d00}'+
'#pv2 .pv-gates{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0 4px}'+
'#pv2 .pv-gate{font-size:11px;font-weight:700;padding:3px 8px;border-radius:999px;background:#f2f4f8;color:#405671;border:1px solid #e6eaf0}'+
'#pv2 .pv-gate.zero{background:#fdf2f2;color:#a51b12;border-color:#f6dcd9}'+
'#pv2 .pv-t{width:100%;border-collapse:collapse;font-size:12px;margin:8px 0 2px}'+
'#pv2 .pv-t th{text-align:right;font-size:11px;color:#5b6472;font-weight:700;padding:5px 6px;border-bottom:1px solid #e4e7ec;white-space:nowrap}'+
'#pv2 .pv-t td{padding:6px;border-bottom:1px solid #f1f3f6;white-space:nowrap}'+
'#pv2 .pv-t td.tk{font-weight:800;direction:ltr;unicode-bidi:isolate}'+
'#pv2 .pv-t tr:last-child td{border-bottom:0}'+
'#pv2 .pv-sub{font-size:11.5px;color:#5b6472;margin:10px 0 4px;font-weight:700}'+
'#pv2 .pv-w{font-size:11.5px;color:#405671;line-height:1.9}'+
'#pv2 .pv-liq{margin-top:10px;font-size:11.5px;line-height:1.8;color:#3d2d00;background:#fbf7ea;border:1px solid #f0e7cd;border-radius:10px;padding:8px 10px}'+
'#pv2 .pv-liq b{color:#5a4300}'+
'#pv2 .pv-note{font-size:11px;color:#6b7280;margin-top:9px;line-height:1.7;border-top:1px dashed #e4e7ec;padding-top:7px}'+
'#pv2div{display:flex;align-items:center;gap:9px;margin:16px 0 6px;color:#5b6472;font-size:11.5px;font-weight:700}'+
'#pv2div::before,#pv2div::after{content:"";flex:1;height:1px;background:#e4e7ec}'+
'@media(max-width:520px){#pv2 .pv-t{font-size:11px}#pv2 .pv-t th,#pv2 .pv-t td{padding:5px 4px}}';

function gateChips(g){
 if(!g) return '';
 var order=[['trend_blocked','اتجاه'],['liquidity_blocked','سيولة'],['breakout_blocked','اختراق'],['volume_blocked','حجم'],['levels_missing','مستويات ناقصة'],['passed','عدّوا']];
 var out=[];
 order.forEach(function(o){
  if(g[o[0]]==null) return;
  var v=Number(g[o[0]])||0;
  out.push('<span class="pv-gate'+(v===0?' zero':'')+'">'+esc(o[1])+' <b>'+iso(String(v))+'</b></span>');
 });
 return out.length?'<div class="pv-gates">'+out.join('')+'</div>':'';
}

function closestTable(rows){
 if(!rows||!rows.length) return '';
 var h='<div class="pv-sub">أقرب السهم للنجاح</div><table class="pv-t"><thead><tr>'+
  '<th>السهم</th><th>القفل</th><th>مستوى الاختراق</th><th>الفرق عن الاختراق</th><th>الحجم النسبي</th><th>سيولة (مئين)</th></tr></thead><tbody>';
 rows.forEach(function(r){
  h+='<tr><td class="tk">'+esc(r.ticker)+'</td><td>'+num(r.close)+'</td><td>'+num(r.breakout_level)+'</td>'+
     '<td>'+pc(r.gap_to_breakout_pct)+'</td><td>'+num(r.rel_volume)+'×</td>'+
     '<td>'+(r.liquidity_pctile==null?'—':iso(String(Math.round(Number(r.liquidity_pctile))))+'٪')+'</td></tr>';
 });
 return h+'</tbody></table>';
}

function widening(w){
 if(!w) return '';
 var k=Object.keys(w); if(!k.length) return '';
 var rows=k.map(function(x){ return '<div>'+esc(x)+' → <b>'+iso(String(w[x]))+'</b> سهم</div>'; }).join('');
 return '<div class="pv-sub">لو وسّعنا الشرط</div><div class="pv-w">'+rows+'</div>';
}

function picksTable(rows){
 var h='<table class="pv-t"><thead><tr><th>السهم</th><th>دخول</th><th>وقف</th><th>هدف 2R</th><th>حجم نسبي</th><th>الاختراق</th><th>سيولة</th><th>المعيار</th></tr></thead><tbody>';
 rows.forEach(function(r){
  h+='<tr><td class="tk">'+esc(r.ticker)+'</td><td>'+num(r.entry)+'</td><td>'+num(r.stop)+'</td><td>'+num(r.target_2r)+'</td>'+
     '<td>'+num(r.rel_volume)+'×</td><td>'+num(r.breakout_level)+'</td><td>'+num(r.liquidity_value,0)+'</td>'+
     '<td><span class="pv-badge">'+esc(r.standard||'v2')+'</span></td></tr>';
 });
 return h+'</tbody></table>';
}

function block(d){
 var n=Number(d.count)||0;
 var h='<div id="pv2"><div class="pv-h"><span class="pv-badge">v2</span><b>المعيار الجديد</b>'+
  '<span>جلسة '+dTag(d.session_date)+' · '+iso(String(d.universe||0))+' سهم اتفحصوا · '+
  (n?('<b>'+iso(String(n))+'</b> اختارهم المعيار'):'<b>صفر</b> اختارهم المعيار')+'</span></div>';
 if(n&&d.picks&&d.picks.length){ h+=picksTable(d.picks); }
 else {
  if(d.reason) h+='<div class="pv-empty"><b>مفيش سهم عدّى المعيار النهاردة.</b><br>'+esc(d.reason)+'</div>';
  h+=gateChips(d.gate_diagnostics);
  h+=closestTable(d.closest_to_passing);
  h+=widening(d.widening_effect);
 }
 if(d.liquidity_rule||d.execution_warning){
  h+='<div class="pv-liq"><b>سيولة:</b> '+esc(d.liquidity_rule||'')+
     (d.liquidity_rule&&d.execution_warning?' · ':'')+esc(d.execution_warning||'')+'</div>';
 }
 if(d.data_note) h+='<div class="pv-note">'+esc(d.data_note)+'</div>';
 return h+'</div>';
}

function mount(){
 var view=document.getElementById('v-picks'); if(!view) return;
 if(document.getElementById('pv2')) return;
 if(!document.getElementById('pv2style')){ var st=document.createElement('style'); st.id='pv2style'; st.textContent=CSS; document.head.appendChild(st); }
 fetch(SRC+'?t='+Date.now(),{cache:'no-store'})
  .then(function(r){ if(!r.ok) throw 0; return r.json(); })
  .then(function(d){
    var holder=document.createElement('div');
    holder.innerHTML=block(d);
    view.insertBefore(holder.firstChild, view.firstChild);
    var div=document.createElement('div'); div.id='pv2div';
    div.textContent='المعيار القديم v1 — للمقارنة بس';
    var fs=document.getElementById('fsBlock');
    if(fs&&fs.parentNode) fs.parentNode.insertBefore(div, fs);
  })
  .catch(function(){
    var holder=document.createElement('div');
    holder.innerHTML='<div id="pv2"><div class="pv-h"><span class="pv-badge">v2</span><b>المعيار الجديد</b></div>'+
      '<div class="pv-empty">مش قادر أقرا ملف المعيار الجديد دلوقتي. جرّب تحديث الصفحة.</div></div>';
    view.insertBefore(holder.firstChild, view.firstChild);
  });
}

if(document.readyState==='loading') document.addEventListener('DOMContentLoaded', mount); else mount();
window.addEventListener('hashchange', function(){ setTimeout(mount,80); });
})();
