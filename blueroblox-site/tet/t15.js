(function(){
var H=document.documentElement,P='tt15';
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
layer.appendChild(el('div',P+'-sun15'));
layer.appendChild(el('div',P+'-mt',"<svg viewBox=\"0 0 520 120\" preserveAspectRatio=\"xMidYMax slice\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M0 120 L0 64 Q72 20 144 58 Q210 18 286 52 Q368 14 452 54 L520 42 L520 120 Z\" fill=\"#1f2937\" opacity=\".22\"/><path d=\"M0 120 L0 80 Q95 42 188 78 Q272 36 370 76 Q448 46 520 74 L520 120 Z\" fill=\"#1f2937\" opacity=\".42\"/><path d=\"M0 120 L0 94 Q112 68 232 96 Q356 64 468 94 L520 88 L520 120 Z\" fill=\"#111827\" opacity=\".72\"/></svg>"));
layer.appendChild(el('div',P+'-mist '+P+'-hide-mob','<div class="'+P+'-mist-tr"><div></div><div></div></div>'));
layer.appendChild(el('div',P+'-twig','<svg viewBox="0 0 140 96" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"><path d="M140 12 Q96 22 62 46 Q38 62 14 78 M82 32 Q62 24 44 18" fill="none" stroke="#1f2937" stroke-width="3.2" stroke-linecap="round"/></svg>'));
var _bf="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><ellipse cx=\"18.0\" cy=\"9.6\" rx=\"7.2\" ry=\"5.4\" fill=\"#dc2626\" transform=\"rotate(-90 18.0 9.6)\"/><ellipse cx=\"26.0\" cy=\"15.4\" rx=\"7.2\" ry=\"5.4\" fill=\"#dc2626\" transform=\"rotate(-18 26.0 15.4)\"/><ellipse cx=\"22.9\" cy=\"24.8\" rx=\"7.2\" ry=\"5.4\" fill=\"#dc2626\" transform=\"rotate(54 22.9 24.8)\"/><ellipse cx=\"13.1\" cy=\"24.8\" rx=\"7.2\" ry=\"5.4\" fill=\"#dc2626\" transform=\"rotate(126 13.1 24.8)\"/><ellipse cx=\"10.0\" cy=\"15.4\" rx=\"7.2\" ry=\"5.4\" fill=\"#dc2626\" transform=\"rotate(198 10.0 15.4)\"/><circle cx=\"18.0\" cy=\"18.0\" r=\"3.6\" fill=\"#fde047\"/></svg>";
var _b0=el('div','tt15-art tt15-bl ',_bf);_b0.style.cssText='left:89%;top:9%;width:16px;height:16px;animation-delay:0.20s';layer.appendChild(_b0);
var _b1=el('div','tt15-art tt15-bl ',_bf);_b1.style.cssText='left:84%;top:14%;width:18px;height:18px;animation-delay:0.27s';layer.appendChild(_b1);
var _b2=el('div','tt15-art tt15-bl  tt15-hide-mob',_bf);_b2.style.cssText='left:80%;top:18%;width:16px;height:16px;animation-delay:0.34s';layer.appendChild(_b2);
var _b3=el('div','tt15-art tt15-bl  tt15-hide-mob',_bf);_b3.style.cssText='left:76%;top:11%;width:15px;height:15px;animation-delay:0.41s';layer.appendChild(_b3);
var _b4=el('div','tt15-art tt15-bl  tt15-hide-mob',_bf);_b4.style.cssText='left:73%;top:22%;width:17px;height:17px;animation-delay:0.48s';layer.appendChild(_b4);
layer.appendChild(el('div',P+'-seal '+P+'-hide-mob','Xuân'));
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#f7f1e3\" stroke=\"#1b1b1b\" stroke-width=\"1.6\"/><rect x=\"10\" y=\"10\" width=\"16\" height=\"16\" rx=\"2\" fill=\"#b91c1c\"/><text x=\"18\" y=\"21\" text-anchor=\"middle\" font-size=\"8.5\" font-weight=\"900\" fill=\"#fff7ed\" font-family=\"sans-serif\">X</text></svg>";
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
