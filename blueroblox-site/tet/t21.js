(function(){
var H=document.documentElement,P='tt21';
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
layer.appendChild(el('div',P+'-pines',"<svg viewBox=\"0 0 520 120\" preserveAspectRatio=\"xMidYMax slice\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><polygon points=\"24,56 42.2,92.0 5.8,92.0\" fill=\"#2d6a5c\"/><polygon points=\"24,73.4 50.0,118 -2.0,118\" fill=\"#2d6a5c\"/><polygon points=\"72,44 93.8,86.9 50.2,86.9\" fill=\"#2d6a5c\"/><polygon points=\"72,64.7 103.1,118 40.9,118\" fill=\"#2d6a5c\"/><polygon points=\"130,60 147.1,93.6 112.9,93.6\" fill=\"#2d6a5c\"/><polygon points=\"130,76.2 154.4,118 105.6,118\" fill=\"#2d6a5c\"/><polygon points=\"190,50 210.0,89.4 170.0,89.4\" fill=\"#2d6a5c\"/><polygon points=\"190,69.0 218.6,118 161.4,118\" fill=\"#2d6a5c\"/><polygon points=\"262,54 280.8,91.1 243.2,91.1\" fill=\"#2d6a5c\"/><polygon points=\"262,71.9 288.9,118 235.1,118\" fill=\"#2d6a5c\"/><polygon points=\"336,46 357.2,87.8 314.8,87.8\" fill=\"#2d6a5c\"/><polygon points=\"336,66.2 366.2,118 305.8,118\" fill=\"#2d6a5c\"/><polygon points=\"404,58 421.6,92.8 386.4,92.8\" fill=\"#2d6a5c\"/><polygon points=\"404,74.8 429.2,118 378.8,118\" fill=\"#2d6a5c\"/><polygon points=\"464,48 484.6,88.6 443.4,88.6\" fill=\"#2d6a5c\"/><polygon points=\"464,67.6 493.4,118 434.6,118\" fill=\"#2d6a5c\"/><polygon points=\"506,62 522.5,94.5 489.5,94.5\" fill=\"#2d6a5c\"/><polygon points=\"506,77.7 529.5,118 482.5,118\" fill=\"#2d6a5c\"/><polygon points=\"46,68 61.3,98.2 30.7,98.2\" fill=\"#17423a\"/><polygon points=\"46,82.6 67.8,120 24.2,120\" fill=\"#17423a\"/><polygon points=\"104,56 122.8,93.1 85.2,93.1\" fill=\"#17423a\"/><polygon points=\"104,73.9 130.9,120 77.1,120\" fill=\"#17423a\"/><polygon points=\"168,72 182.1,99.8 153.9,99.8\" fill=\"#17423a\"/><polygon points=\"168,85.4 188.2,120 147.8,120\" fill=\"#17423a\"/><polygon points=\"226,64 242.5,96.5 209.5,96.5\" fill=\"#17423a\"/><polygon points=\"226,79.7 249.5,120 202.5,120\" fill=\"#17423a\"/><polygon points=\"300,66 315.9,97.3 284.1,97.3\" fill=\"#17423a\"/><polygon points=\"300,81.1 322.7,120 277.3,120\" fill=\"#17423a\"/><polygon points=\"372,58 390.2,94.0 353.8,94.0\" fill=\"#17423a\"/><polygon points=\"372,75.4 398.0,120 346.0,120\" fill=\"#17423a\"/><polygon points=\"438,68 453.3,98.2 422.7,98.2\" fill=\"#17423a\"/><polygon points=\"438,82.6 459.8,120 416.2,120\" fill=\"#17423a\"/><polygon points=\"492,60 509.6,94.8 474.4,94.8\" fill=\"#17423a\"/><polygon points=\"492,76.8 517.2,120 466.8,120\" fill=\"#17423a\"/></svg>"));
['1','2','3'].forEach(function(n){layer.appendChild(el('div',P+'-mband '+P+'-m'+n+' '+P+'-hide-mob','<div class="'+P+'-mtr"><div></div><div></div></div>'))});
layer.appendChild(el('div',P+'-flock '+P+'-hide-mob','<svg viewBox="0 0 86 26" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"><g fill="none" stroke="#8a2752" stroke-width="1.6" stroke-linecap="round"><path d="M62 12q4-4 8 0q4-4 8 0"/><path d="M46 7q3-3 6 0q3-3 6 0"/><path d="M46 18q3-3 6 0q3-3 6 0"/><path d="M30 4q3-3 5 0q3-3 5 0"/><path d="M30 22q3-3 5 0q3-3 5 0"/></g></svg>'));
layer.appendChild(el('div',P+'-sak','<svg viewBox="0 0 130 94" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"><path d="M130 10 Q88 22 52 46 Q30 60 12 74" fill="none" stroke="#7c2d12" stroke-width="3" stroke-linecap="round"/></svg>'));
var _bf="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><ellipse cx=\"18.0\" cy=\"9.6\" rx=\"7.2\" ry=\"5.4\" fill=\"#f472b6\" transform=\"rotate(-90 18.0 9.6)\"/><ellipse cx=\"26.0\" cy=\"15.4\" rx=\"7.2\" ry=\"5.4\" fill=\"#f472b6\" transform=\"rotate(-18 26.0 15.4)\"/><ellipse cx=\"22.9\" cy=\"24.8\" rx=\"7.2\" ry=\"5.4\" fill=\"#f472b6\" transform=\"rotate(54 22.9 24.8)\"/><ellipse cx=\"13.1\" cy=\"24.8\" rx=\"7.2\" ry=\"5.4\" fill=\"#f472b6\" transform=\"rotate(126 13.1 24.8)\"/><ellipse cx=\"10.0\" cy=\"15.4\" rx=\"7.2\" ry=\"5.4\" fill=\"#f472b6\" transform=\"rotate(198 10.0 15.4)\"/><circle cx=\"18.0\" cy=\"18.0\" r=\"3.6\" fill=\"#fef08a\"/></svg>";
var _b0=el('div','tt21-art tt21-bl ',_bf);_b0.style.cssText='left:89%;top:8%;width:18px;height:18px;animation-delay:0.20s';layer.appendChild(_b0);
var _b1=el('div','tt21-art tt21-bl ',_bf);_b1.style.cssText='left:83%;top:13%;width:20px;height:20px;animation-delay:0.27s';layer.appendChild(_b1);
var _b2=el('div','tt21-art tt21-bl  tt21-hide-mob',_bf);_b2.style.cssText='left:77%;top:18%;width:18px;height:18px;animation-delay:0.34s';layer.appendChild(_b2);
var _b3=el('div','tt21-art tt21-bl  tt21-hide-mob',_bf);_b3.style.cssText='left:72%;top:12%;width:16px;height:16px;animation-delay:0.41s';layer.appendChild(_b3);
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#ffe9c9\" stroke=\"#ff9ec4\" stroke-width=\"1.6\"/><polygon points=\"18,7 26,20 10,20\" fill=\"#15803d\"/><polygon points=\"18,13 27,25 9,25\" fill=\"#166534\"/><rect x=\"16.5\" y=\"25\" width=\"3\" height=\"4\" fill=\"#78350f\"/></svg>";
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
