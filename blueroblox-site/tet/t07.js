(function(){
var H=document.documentElement,P='tt07';
if(H.classList.contains(P))return;
H.classList.add(P);
var cleans=[],dead=false;
function onClean(fn){cleans.push(fn)}
function cleanup(){
if(dead)return;dead=true;
for(var i=0;i<cleans.length;i++){try{cleans[i]()}catch(e){}}
cleans.length=0;
}
function el(tag,cls,html){
var n=document.createElement(tag);
if(cls)n.className=cls;
if(html!==undefined&&html!==null)n.innerHTML=html;
n.setAttribute('aria-hidden','true');
return n;
}
var mql=window.matchMedia?window.matchMedia('(prefers-reduced-motion: reduce)'):null;
function isCalm(){return H.classList.contains('lite')||H.classList.contains('tet-calm')||(mql&&mql.matches)}
var win=document.querySelector('.m3h-win');
var layer=null,hny=null,M={w:524,h:446,bt:128,bb:128,sl:94,sr:94,mob:false};
function measure(){
if(!win||!layer||!layer.isConnected){if(layer&&!layer.isConnected)cleanup();return}
var wr=win.getBoundingClientRect();
if(!wr.width||!wr.height)return;
var lg=document.querySelector('.m3h-logo .cbl-in')||document.querySelector('.m3h-logo');
var bt=Math.round(wr.height*0.28),bb=bt,sl=Math.round(wr.width*0.18),sr=sl;
if(lg){
var lr=lg.getBoundingClientRect();
if(lr.width>0&&lr.height>0){
bt=Math.max(24,Math.round(lr.top-wr.top));
bb=Math.max(24,Math.round(wr.bottom-lr.bottom));
sl=Math.max(20,Math.round(lr.left-wr.left));
sr=Math.max(20,Math.round(wr.right-lr.right));
}
}
M.w=Math.round(wr.width);M.h=Math.round(wr.height);
M.bt=bt;M.bb=bb;M.sl=sl;M.sr=sr;
M.mob=(M.w<430||M.bt<66);
layer.style.setProperty('--w',M.w+'px');
layer.style.setProperty('--h',M.h+'px');
layer.style.setProperty('--bt',M.bt+'px');
layer.style.setProperty('--bb',M.bb+'px');
layer.style.setProperty('--sl',M.sl+'px');
layer.style.setProperty('--sr',M.sr+'px');
layer.classList.toggle(P+'-mob',M.mob);
}
if(win){
layer=el('div',P+'-layer');
win.appendChild(layer);
measure();
if(typeof ResizeObserver!=='undefined'){
var ro=new ResizeObserver(function(){if(!layer.isConnected){cleanup();return}measure();if(typeof onResize==='function')onResize()});
ro.observe(win);
var lg0=document.querySelector('.m3h-logo .cbl-in');
if(lg0)ro.observe(lg0);
onClean(function(){ro.disconnect()});
}
var onWinR=function(){if(!layer.isConnected){cleanup();return}measure();if(typeof onResize==='function')onResize()};
window.addEventListener('resize',onWinR);
onClean(function(){window.removeEventListener('resize',onWinR)});
}
function buildHny(){
var d=el('div',P+'-hny',
'<span class="'+P+'-hny-t" aria-hidden="true">Chúc Mừng Năm Mới</span> '+
'<b class="'+P+'-hny-y" aria-hidden="true">'+
'<span class="'+P+'-d '+P+'-d0" data-c="2" aria-hidden="true">2</span>'+
'<span class="'+P+'-d '+P+'-d1" data-c="0" aria-hidden="true">0</span>'+
'<span class="'+P+'-d '+P+'-d2" data-c="2" aria-hidden="true">2</span>'+
'<span class="'+P+'-d '+P+'-d3" data-c="7" aria-hidden="true">7</span>'+
'</b>');
return d;
}
function triggerHnyFlash(){
if(!hny||isCalm())return;
hny.classList.add(P+'-flash');
var tm=setTimeout(function(){if(hny)hny.classList.remove(P+'-flash')},300);
onClean(function(){clearTimeout(tm)});
}
if(layer){
layer.appendChild(el('div',P+'-leaf',"<svg viewBox=\"0 0 150 110\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M10 104 Q32 34 134 14 Q98 78 10 104 Z\" fill=\"#16a34a\" stroke=\"#052e16\" stroke-width=\"1.8\"/><path d=\"M12 102 Q58 58 130 16\" fill=\"none\" stroke=\"#86efac\" stroke-width=\"2.2\"/><path d=\"M36 80 L58 64 M56 66 L82 48 M78 52 L104 34\" stroke=\"#86efac\" stroke-width=\"1.2\" opacity=\".7\"/></svg>"));
var bc=el('div',P+'-bc',"<svg viewBox=\"0 0 180 110\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><g transform=\"translate(88,16) rotate(8)\"><rect x=\"0\" y=\"0\" width=\"68\" height=\"68\" rx=\"8\" fill=\"#15803d\" stroke=\"#052e16\" stroke-width=\"2\"/><path d=\"M22 0v68M46 0v68M0 22h68M0 46h68\" stroke=\"#fde68a\" stroke-width=\"3.2\"/></g><g transform=\"translate(22,26) rotate(-5)\"><rect x=\"0\" y=\"0\" width=\"72\" height=\"72\" rx=\"8\" fill=\"#22c55e\" stroke=\"#14532d\" stroke-width=\"2\"/><path d=\"M24 0v72M48 0v72M0 24h72M0 48h72\" stroke=\"#fef08a\" stroke-width=\"3.5\"/><rect x=\"6\" y=\"6\" width=\"60\" height=\"60\" rx=\"5\" fill=\"none\" stroke=\"rgba(255,255,255,.22)\" stroke-width=\"1.5\"/></g></svg>");
for(var i=0;i<3;i++){var st=el('i',P+'-steam');st.style.cssText='left:'+(28+i*30)+'%;bottom:74%;animation-delay:-'+(i*1.2)+'s';bc.appendChild(st)}
layer.appendChild(bc);
var s4='<svg viewBox="0 0 20 20" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"><path d="M10 0 L12.5 7.5 L20 10 L12.5 12.5 L10 20 L7.5 12.5 L0 10 L7.5 7.5 Z" fill="#fef08a"/></svg>';
var pts=[[16,12,0],[24,22,0.7],[78,10,1.4],[86,24,2.1],[12,52,0.4],[88,54,1.8]];
pts.forEach(function(q,idx){var n=el('div',P+'-star4'+(idx>3?' '+P+'-hide-mob':''),s4);n.style.cssText='left:'+q[0]+'%;top:'+q[1]+'%;animation-delay:-'+q[2]+'s';layer.appendChild(n)});
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#0f5132\" stroke=\"#ffe9a8\" stroke-width=\"1.6\"/><rect x=\"9\" y=\"9\" width=\"18\" height=\"18\" rx=\"2.5\" fill=\"#22c55e\" stroke=\"#14532d\" stroke-width=\"1.4\"/><path d=\"M18 9v18M9 18h18\" stroke=\"#fef08a\" stroke-width=\"1.8\"/></svg>";
var tIcon=el('span',P+'-title-ic',MINI_SVG);
function decTitle(){
var ct=document.getElementById('cat-title');
if(ct&&tIcon.parentNode!==ct)ct.prepend(tIcon);
}
decTitle();
var ctEl=document.getElementById('cat-title');
if(ctEl&&typeof MutationObserver!=='undefined'){
new MutationObserver(decTitle).observe(ctEl,{childList:true});
}
function decCards(){
document.querySelectorAll('#grid > article').forEach(function(card){
if(card.dataset[P])return;
card.dataset[P]='1';
card.appendChild(el('div',P+'-card-ic',MINI_SVG));
});
}
decCards();
var gEl=document.getElementById('grid');
if(gEl&&typeof MutationObserver!=='undefined'){
new MutationObserver(decCards).observe(gEl,{childList:true});
}
})();
