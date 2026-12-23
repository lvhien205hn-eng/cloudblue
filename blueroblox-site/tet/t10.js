(function(){
var H=document.documentElement,P='tt10';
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
layer.appendChild(el('div',P+'-sun'));
var cl='<svg viewBox="0 0 520 44" xmlns="http://www.w3.org/2000/svg"><g fill="#fff" opacity=".85"><path d="M24 34c-8 0-10-10-2-12c2-9 18-10 24-2c8-2 14 14 2 14z"/><path d="M220 28c-7 0-9-9-2-10c2-8 15-9 20-2c7-2 12 12 2 12z"/><path d="M410 36c-8 0-10-10-2-12c2-9 18-10 24-2c8-2 14 14 2 14z"/></g></svg>';
layer.appendChild(el('div',P+'-cld '+P+'-hide-mob',cl+cl));
var w1='<svg viewBox="0 0 520 110" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><path d="M0 110V56Q130 22 260 56T520 56V110Z" fill="#65a30d"/></svg>';
var w2='<svg viewBox="0 0 520 110" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><path d="M0 110V72Q130 44 260 72T520 72V110Z" fill="#84cc16"/></svg>';
layer.appendChild(el('div',P+'-wvwrap','<div class="'+P+'-wv '+P+'-h1">'+w1+w1+'</div><div class="'+P+'-wv '+P+'-h2">'+w2+w2+'</div>'));
layer.appendChild(el('div',P+'-goat','<img src="/tet/img/de2027.webp" alt="" decoding="async"/>'));
layer.appendChild(el('div',P+'-tag '+P+'-hide-mob','Xuân Đinh Mùi'));
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#fff1c1\" stroke=\"#c8102e\" stroke-width=\"1.6\"/><path d=\"M12 13c-3-4-1-8 3-6M24 13c3-4 1-8-3-6\" fill=\"none\" stroke=\"#b45309\" stroke-width=\"2\" stroke-linecap=\"round\"/><ellipse cx=\"18\" cy=\"19\" rx=\"7\" ry=\"8\" fill=\"#fef3c7\" stroke=\"#92400e\" stroke-width=\"1.3\"/><circle cx=\"15.5\" cy=\"17.5\" r=\"1.2\" fill=\"#1e293b\"/><circle cx=\"20.5\" cy=\"17.5\" r=\"1.2\" fill=\"#1e293b\"/><path d=\"M16 23q2 2 4 0\" fill=\"none\" stroke=\"#92400e\" stroke-width=\"1.3\"/></svg>";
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
