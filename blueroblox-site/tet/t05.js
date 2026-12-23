(function(){
var H=document.documentElement,P='tt05';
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
var cv=null,ctx=null,rafId=0,vis=true,lastT=0,CW=524,CH=446,DPR=1,tElap=0,onResize=null,fxTop=false;
function initCanvas(stepFn,staticFn,top){
if(!layer)return;
cv=el('canvas',P+'-fx');
layer.insertBefore(cv,layer.firstChild);
ctx=cv.getContext&&cv.getContext('2d');
if(!ctx)return;
function place(){
var st=win.parentNode,want=!!(top&&M.mob&&st&&!isCalm());
if(want===fxTop)return;
fxTop=want;
if(want){cv.className=P+'-fx '+P+'-fxtop';cv.style.borderRadius=getComputedStyle(win).borderRadius;st.appendChild(cv)}
else{cv.className=P+'-fx';cv.style.borderRadius='';layer.insertBefore(cv,layer.firstChild)}
}
function sizeCv(){
if(!cv||!cv.isConnected){cleanup();return}
place();
DPR=Math.min(2,window.devicePixelRatio||1);
CW=M.w||win.clientWidth||524;
CH=M.h||win.clientHeight||446;
cv.width=Math.max(1,Math.round(CW*DPR));
cv.height=Math.max(1,Math.round(CH*DPR));
if(isCalm()){ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M)}
}
onResize=sizeCv;
sizeCv();
function stopRaf(){if(rafId){cancelAnimationFrame(rafId);rafId=0}}
function tt05Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt05Tick);
}
}
function syncRun(){
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
place();
if(isCalm()){
stopRaf();
ctx.setTransform(DPR,0,0,DPR,0,0);
staticFn(ctx,CW,CH,M);
return;
}
if(vis&&!document.hidden&&!rafId){
lastT=performance.now();
rafId=requestAnimationFrame(tt05Tick);
}
}
if(typeof IntersectionObserver!=='undefined'){
var io=new IntersectionObserver(function(es){
vis=!!(es[0]&&es[0].isIntersecting);
if(!vis)stopRaf();else syncRun();
});
io.observe(win);
onClean(function(){io.disconnect()});
}
var onVis=function(){if(document.hidden)stopRaf();else syncRun()};
document.addEventListener('visibilitychange',onVis);
onClean(function(){document.removeEventListener('visibilitychange',onVis)});
if(mql&&mql.addEventListener){
var onMq=function(){syncRun()};
mql.addEventListener('change',onMq);
onClean(function(){mql.removeEventListener('change',onMq)});
}
if(typeof MutationObserver!=='undefined'){
var moH=new MutationObserver(function(){
if(!H.classList.contains(P)||!cv.isConnected){cleanup();return}
syncRun();
});
moH.observe(H,{attributes:true,attributeFilter:['class']});
onClean(function(){moH.disconnect()});
}
onClean(stopRaf);
syncRun();
}
function makeFireflies(){
var fs=[];
function init(w,h,mob){
var n=mob?14:26;fs=[];
for(var i=0;i<n;i++)fs.push({x:Math.random()*w,y:Math.random()*h,vy:9+Math.random()*12,ph:Math.random()*6.28,sw:10+Math.random()*16,r:1.5+Math.random()*1.8});
}
function step(c,w,h,dt,t,m){
c.clearRect(0,0,w,h);
if(!fs.length)init(w,h,m.mob);
c.save();c.globalCompositeOperation='lighter';
for(var i=0;i<fs.length;i++){
var f=fs[i];f.ph+=dt*1.9;f.y-=f.vy*dt;f.x+=Math.sin(f.ph)*f.sw*dt;
if(f.y<-10){f.y=h+8;f.x=Math.random()*w}
var al=0.25+0.7*Math.abs(Math.sin(f.ph*1.3));
var g=c.createRadialGradient(f.x,f.y,0,f.x,f.y,f.r*4);
g.addColorStop(0,'rgba(255,244,180,'+al.toFixed(2)+')');g.addColorStop(1,'rgba(255,200,60,0)');
c.fillStyle=g;c.beginPath();c.arc(f.x,f.y,f.r*4,0,6.2832);c.fill();
}
c.restore();
}
function drawStatic(c,w,h,m){
c.clearRect(0,0,w,h);
for(var i=0;i<14;i++){
var x=w*(0.08+((i*67)%84)/100),y=h*(0.18+((i*47)%72)/100);
var g=c.createRadialGradient(x,y,0,x,y,7);
g.addColorStop(0,'rgba(255,244,180,.85)');g.addColorStop(1,'rgba(255,200,60,0)');
c.fillStyle=g;c.beginPath();c.arc(x,y,7,0,6.2832);c.fill();
}
}
return {step:step,drawStatic:drawStatic};
}
if(layer){
var _l0=el('div','tt05-art tt05-lant','<i class="tt05-cord" style="height:14px"></i>'+'<div class="tt05-lbody" style="width:30px;height:52px">'+"<svg viewBox=\"0 0 44 76\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"16\" y=\"4\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><ellipse cx=\"22\" cy=\"26\" rx=\"17\" ry=\"18\" fill=\"#ef4444\" stroke=\"#ffd27a\" stroke-width=\"1.5\"/><ellipse cx=\"18\" cy=\"22\" rx=\"7\" ry=\"13\" fill=\"#fca5a5\" opacity=\".45\"/><path d=\"M22 8v36M13 10c-5 10-5 22 0 32M31 10c5 10 5 22 0 32\" fill=\"none\" stroke=\"#ffd27a\" stroke-width=\"1\"/><rect x=\"16\" y=\"43\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><g class=\"tt05-tassel\"><line x1=\"22\" y1=\"48\" x2=\"22\" y2=\"70\" stroke=\"#ffd27a\" stroke-width=\"2.4\" stroke-linecap=\"round\"/><line x1=\"19\" y1=\"53\" x2=\"17\" y2=\"68\" stroke=\"#ef4444\" stroke-width=\"1.6\" stroke-linecap=\"round\"/><line x1=\"25\" y1=\"53\" x2=\"27\" y2=\"68\" stroke=\"#ef4444\" stroke-width=\"1.6\" stroke-linecap=\"round\"/></g></svg>"+'</div>');_l0.style.cssText='left:14px;top:0;animation-duration:2.77s;animation-delay:-0.0s;--ld:2.77s;--lp:-0.0s';layer.appendChild(_l0);
var _l1=el('div','tt05-art tt05-lant tt05-hide-mob','<i class="tt05-cord" style="height:34px"></i>'+'<div class="tt05-lbody" style="width:26px;height:45px">'+"<svg viewBox=\"0 0 44 76\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"16\" y=\"4\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><ellipse cx=\"22\" cy=\"26\" rx=\"17\" ry=\"18\" fill=\"#f59e0b\" stroke=\"#ffd27a\" stroke-width=\"1.5\"/><ellipse cx=\"18\" cy=\"22\" rx=\"7\" ry=\"13\" fill=\"#fde68a\" opacity=\".45\"/><path d=\"M22 8v36M13 10c-5 10-5 22 0 32M31 10c5 10 5 22 0 32\" fill=\"none\" stroke=\"#ffd27a\" stroke-width=\"1\"/><rect x=\"16\" y=\"43\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><g class=\"tt05-tassel\"><line x1=\"22\" y1=\"48\" x2=\"22\" y2=\"70\" stroke=\"#ffd27a\" stroke-width=\"2.4\" stroke-linecap=\"round\"/><line x1=\"19\" y1=\"53\" x2=\"17\" y2=\"68\" stroke=\"#f59e0b\" stroke-width=\"1.6\" stroke-linecap=\"round\"/><line x1=\"25\" y1=\"53\" x2=\"27\" y2=\"68\" stroke=\"#f59e0b\" stroke-width=\"1.6\" stroke-linecap=\"round\"/></g></svg>"+'</div>');_l1.style.cssText='left:54px;top:0;animation-duration:3.01s;animation-delay:-0.55s;--ld:3.01s;--lp:-0.55s';layer.appendChild(_l1);
var _l2=el('div','tt05-art tt05-lant','<i class="tt05-cord" style="height:16px"></i>'+'<div class="tt05-lbody" style="width:30px;height:52px">'+"<svg viewBox=\"0 0 44 76\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"16\" y=\"4\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><ellipse cx=\"22\" cy=\"26\" rx=\"17\" ry=\"18\" fill=\"#ec4899\" stroke=\"#ffd27a\" stroke-width=\"1.5\"/><ellipse cx=\"18\" cy=\"22\" rx=\"7\" ry=\"13\" fill=\"#fbcfe8\" opacity=\".45\"/><path d=\"M22 8v36M13 10c-5 10-5 22 0 32M31 10c5 10 5 22 0 32\" fill=\"none\" stroke=\"#ffd27a\" stroke-width=\"1\"/><rect x=\"16\" y=\"43\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><g class=\"tt05-tassel\"><line x1=\"22\" y1=\"48\" x2=\"22\" y2=\"70\" stroke=\"#ffd27a\" stroke-width=\"2.4\" stroke-linecap=\"round\"/><line x1=\"19\" y1=\"53\" x2=\"17\" y2=\"68\" stroke=\"#ec4899\" stroke-width=\"1.6\" stroke-linecap=\"round\"/><line x1=\"25\" y1=\"53\" x2=\"27\" y2=\"68\" stroke=\"#ec4899\" stroke-width=\"1.6\" stroke-linecap=\"round\"/></g></svg>"+'</div>');_l2.style.cssText='left:86%;top:0;animation-duration:2.79s;animation-delay:-1.1s;--ld:2.79s;--lp:-1.1s';layer.appendChild(_l2);
var _l3=el('div','tt05-art tt05-lant tt05-hide-mob','<i class="tt05-cord" style="height:38px"></i>'+'<div class="tt05-lbody" style="width:25px;height:43px">'+"<svg viewBox=\"0 0 44 76\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"16\" y=\"4\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><ellipse cx=\"22\" cy=\"26\" rx=\"17\" ry=\"18\" fill=\"#10b981\" stroke=\"#ffd27a\" stroke-width=\"1.5\"/><ellipse cx=\"18\" cy=\"22\" rx=\"7\" ry=\"13\" fill=\"#6ee7b7\" opacity=\".45\"/><path d=\"M22 8v36M13 10c-5 10-5 22 0 32M31 10c5 10 5 22 0 32\" fill=\"none\" stroke=\"#ffd27a\" stroke-width=\"1\"/><rect x=\"16\" y=\"43\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><g class=\"tt05-tassel\"><line x1=\"22\" y1=\"48\" x2=\"22\" y2=\"70\" stroke=\"#ffd27a\" stroke-width=\"2.4\" stroke-linecap=\"round\"/><line x1=\"19\" y1=\"53\" x2=\"17\" y2=\"68\" stroke=\"#10b981\" stroke-width=\"1.6\" stroke-linecap=\"round\"/><line x1=\"25\" y1=\"53\" x2=\"27\" y2=\"68\" stroke=\"#10b981\" stroke-width=\"1.6\" stroke-linecap=\"round\"/></g></svg>"+'</div>');_l3.style.cssText='left:76%;top:0;animation-duration:3.06s;animation-delay:-1.65s;--ld:3.06s;--lp:-1.65s';layer.appendChild(_l3);
var _l4=el('div','tt05-art tt05-lant tt05-hide-mob','<i class="tt05-cord" style="height:24px"></i>'+'<div class="tt05-lbody" style="width:28px;height:48px">'+"<svg viewBox=\"0 0 44 76\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"16\" y=\"4\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><ellipse cx=\"22\" cy=\"26\" rx=\"17\" ry=\"18\" fill=\"#f97316\" stroke=\"#ffd27a\" stroke-width=\"1.5\"/><ellipse cx=\"18\" cy=\"22\" rx=\"7\" ry=\"13\" fill=\"#fed7aa\" opacity=\".45\"/><path d=\"M22 8v36M13 10c-5 10-5 22 0 32M31 10c5 10 5 22 0 32\" fill=\"none\" stroke=\"#ffd27a\" stroke-width=\"1\"/><rect x=\"16\" y=\"43\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><g class=\"tt05-tassel\"><line x1=\"22\" y1=\"48\" x2=\"22\" y2=\"70\" stroke=\"#ffd27a\" stroke-width=\"2.4\" stroke-linecap=\"round\"/><line x1=\"19\" y1=\"53\" x2=\"17\" y2=\"68\" stroke=\"#f97316\" stroke-width=\"1.6\" stroke-linecap=\"round\"/><line x1=\"25\" y1=\"53\" x2=\"27\" y2=\"68\" stroke=\"#f97316\" stroke-width=\"1.6\" stroke-linecap=\"round\"/></g></svg>"+'</div>');_l4.style.cssText='left:18px;top:145px;animation-duration:2.89s;animation-delay:-2.2s;--ld:2.89s;--lp:-2.2s';layer.appendChild(_l4);
var _l5=el('div','tt05-art tt05-lant tt05-hide-mob','<i class="tt05-cord" style="height:28px"></i>'+'<div class="tt05-lbody" style="width:28px;height:48px">'+"<svg viewBox=\"0 0 44 76\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"16\" y=\"4\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><ellipse cx=\"22\" cy=\"26\" rx=\"17\" ry=\"18\" fill=\"#eab308\" stroke=\"#ffd27a\" stroke-width=\"1.5\"/><ellipse cx=\"18\" cy=\"22\" rx=\"7\" ry=\"13\" fill=\"#fef08a\" opacity=\".45\"/><path d=\"M22 8v36M13 10c-5 10-5 22 0 32M31 10c5 10 5 22 0 32\" fill=\"none\" stroke=\"#ffd27a\" stroke-width=\"1\"/><rect x=\"16\" y=\"43\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><g class=\"tt05-tassel\"><line x1=\"22\" y1=\"48\" x2=\"22\" y2=\"70\" stroke=\"#ffd27a\" stroke-width=\"2.4\" stroke-linecap=\"round\"/><line x1=\"19\" y1=\"53\" x2=\"17\" y2=\"68\" stroke=\"#eab308\" stroke-width=\"1.6\" stroke-linecap=\"round\"/><line x1=\"25\" y1=\"53\" x2=\"27\" y2=\"68\" stroke=\"#eab308\" stroke-width=\"1.6\" stroke-linecap=\"round\"/></g></svg>"+'</div>');_l5.style.cssText='left:88%;top:152px;animation-duration:2.94s;animation-delay:-2.75s;--ld:2.94s;--lp:-2.75s';layer.appendChild(_l5);
var _l6=el('div','tt05-art tt05-lant','<i class="tt05-cord" style="height:12px"></i>'+'<div class="tt05-lbody" style="width:24px;height:41px">'+"<svg viewBox=\"0 0 44 76\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"16\" y=\"4\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><ellipse cx=\"22\" cy=\"26\" rx=\"17\" ry=\"18\" fill=\"#dc2626\" stroke=\"#ffd27a\" stroke-width=\"1.5\"/><ellipse cx=\"18\" cy=\"22\" rx=\"7\" ry=\"13\" fill=\"#fb7185\" opacity=\".45\"/><path d=\"M22 8v36M13 10c-5 10-5 22 0 32M31 10c5 10 5 22 0 32\" fill=\"none\" stroke=\"#ffd27a\" stroke-width=\"1\"/><rect x=\"16\" y=\"43\" width=\"12\" height=\"5\" rx=\"1.5\" fill=\"#ffd27a\"/><g class=\"tt05-tassel\"><line x1=\"22\" y1=\"48\" x2=\"22\" y2=\"70\" stroke=\"#ffd27a\" stroke-width=\"2.4\" stroke-linecap=\"round\"/><line x1=\"19\" y1=\"53\" x2=\"17\" y2=\"68\" stroke=\"#dc2626\" stroke-width=\"1.6\" stroke-linecap=\"round\"/><line x1=\"25\" y1=\"53\" x2=\"27\" y2=\"68\" stroke=\"#dc2626\" stroke-width=\"1.6\" stroke-linecap=\"round\"/></g></svg>"+'</div>');_l6.style.cssText='left:48%;top:78%;animation-duration:2.74s;animation-delay:-3.3s;--ld:2.74s;--lp:-3.3s';layer.appendChild(_l6);
var ff=makeFireflies();initCanvas(ff.step,ff.drawStatic);
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#062a33\" stroke=\"#ffd27a\" stroke-width=\"1.6\"/><line x1=\"18\" y1=\"5\" x2=\"18\" y2=\"10\" stroke=\"#ffd27a\" stroke-width=\"1.5\"/><ellipse cx=\"18\" cy=\"18\" rx=\"8.5\" ry=\"7.5\" fill=\"#ef4444\" stroke=\"#ffd27a\" stroke-width=\"1.2\"/><path d=\"M18 10.5v15M14 11.5c-2 4-2 9 0 13M22 11.5c2 4 2 9 0 13\" fill=\"none\" stroke=\"#ffd27a\" stroke-width=\".9\"/><line x1=\"18\" y1=\"25.5\" x2=\"18\" y2=\"30\" stroke=\"#ffd27a\" stroke-width=\"1.6\"/></svg>";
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
