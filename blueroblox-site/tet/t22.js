(function(){
var H=document.documentElement,P='tt22';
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
var VN_STAR='45,12 49.04,24.44 62.12,24.44 51.54,32.12 55.58,44.56 45,36.88 34.42,44.56 38.46,32.12 27.88,24.44 40.96,24.44';
function buildFlag(slices,maxAmp){
var wrap=el('div',P+'-flag');
var pole=el('div',P+'-flag-pole');
var cloth=el('div',P+'-flag-cloth');
var sw=90/slices;
for(var i=0;i<slices;i++){
var t=slices>1?i/(slices-1):0;
var amp=(t*maxAmp).toFixed(2);
var delay=(-2.2+i*0.11).toFixed(2);
var sh=(t*0.26).toFixed(2);
var x0=(i*sw).toFixed(3);
var fs=el('div',P+'-fs','<svg viewBox="'+x0+' 0 '+sw.toFixed(3)+' 60" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><rect width="90" height="60" fill="#DA251D"/><polygon points="'+VN_STAR+'" fill="#FFFF00"/></svg>');
fs.style.setProperty('--fa',amp+'px');
fs.style.setProperty('--fd',delay+'s');
fs.style.setProperty('--fs',sh);
cloth.appendChild(fs);
}
wrap.appendChild(pole);
wrap.appendChild(cloth);
return wrap;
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
function tt22Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt22Tick);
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
rafId=requestAnimationFrame(tt22Tick);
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
function makeSeaShimmer(){
var gls=[];
function step(c,w,h,dt,t,m){
c.clearRect(0,0,w,h);
var wy=h-Math.max(20,m.bb*0.85);
var n=m.mob?14:26;
if(!gls.length)for(var i=0;i<n;i++)gls.push({x:Math.random(),y:Math.random(),w:6+Math.random()*14,ph:Math.random()*6.28});
c.save();c.globalCompositeOperation='lighter';
for(var i=0;i<gls.length;i++){
var g=gls[i],al=0.15+0.65*Math.pow(Math.abs(Math.sin(t*2.4+g.ph)),2);
c.globalAlpha=al;c.fillStyle='#fff3c4';
c.fillRect(g.x*w,wy+g.y*(h-wy-4),g.w,1.8);
}
c.restore();
}
function drawStatic(c,w,h,m){step(c,w,h,0,1.0,m)}
return {step:step,drawStatic:drawStatic};
}
if(layer){
layer.appendChild(el('div',P+'-sun22 '+P+'-hide-mob'));
layer.appendChild(el('div',P+'-isl',"<svg viewBox=\"0 0 520 120\" preserveAspectRatio=\"xMidYMax slice\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M126 62 Q144 36 168 48 Q186 38 202 62 Z\" fill=\"#1e4e6e\" opacity=\".72\"/><path d=\"M312 62 Q336 28 366 46 Q388 32 414 62 Z\" fill=\"#183f5c\" opacity=\".82\"/><path d=\"M446 62 Q466 40 486 48 Q500 42 514 62 Z\" fill=\"#143652\" opacity=\".75\"/><rect x=\"0\" y=\"60\" width=\"520\" height=\"60\" fill=\"#084a7a\" opacity=\".85\"/></svg>"));
var sw='<svg viewBox="0 0 520 60" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><path d="M0 60V24Q65 10 130 24T260 24T390 24T520 24V60Z" fill="#0e7490"/></svg>';
var sw2='<svg viewBox="0 0 520 60" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><path d="M0 60V34Q65 22 130 34T260 34T390 34T520 34V60Z" fill="#0369a1"/></svg>';
var sw3='<svg viewBox="0 0 520 60" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg"><path d="M0 60V44Q65 34 130 44T260 44T390 44T520 44V60Z" fill="#075985"/></svg>';
layer.appendChild(el('div',P+'-wvwrap','<div class="'+P+'-wv '+P+'-w1">'+sw+sw+'</div><div class="'+P+'-wv '+P+'-w2">'+sw2+sw2+'</div><div class="'+P+'-wv '+P+'-w3">'+sw3+sw3+'</div>'));
layer.appendChild(el('div',P+'-boat',"<svg viewBox=\"0 0 84 48\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M8 28 H76 L66 42 H18 Z\" fill=\"#92400e\" stroke=\"#fde68a\" stroke-width=\"1.6\"/><path d=\"M14 33 H70\" stroke=\"#f59e0b\" stroke-width=\"1.5\"/><rect x=\"30\" y=\"18\" width=\"22\" height=\"10\" rx=\"2\" fill=\"#fff7ed\" stroke=\"#92400e\" stroke-width=\"1.3\"/><rect x=\"35\" y=\"21\" width=\"5\" height=\"4\" fill=\"#0b6fa8\"/><rect x=\"43\" y=\"21\" width=\"5\" height=\"4\" fill=\"#0b6fa8\"/><line x1=\"41\" y1=\"2\" x2=\"41\" y2=\"18\" stroke=\"#fde68a\" stroke-width=\"2.4\"/></svg>"));
layer.appendChild(buildFlag(8,M.mob?1.0:1.8));
var gl='<svg viewBox="0 0 24 12" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"><path d="M2 8q5-6 10 0q5-6 10 0" fill="none" stroke="#fff8e1" stroke-width="1.8" stroke-linecap="round"/></svg>';
var g1=el('div',P+'-gull '+P+'-hide-mob',gl);g1.style.cssText='left:14%;top:28%';layer.appendChild(g1);
var g2=el('div',P+'-gull '+P+'-hide-mob',gl);g2.style.cssText='right:14%;top:22%;animation-delay:-3.5s';layer.appendChild(g2);
var ss=makeSeaShimmer();initCanvas(ss.step,ss.drawStatic);
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#0b6fa8\" stroke=\"#ffe9a8\" stroke-width=\"1.6\"/><path d=\"M8 22h20l-3 5H11z\" fill=\"#b45309\"/><path d=\"M18 9v13M18 10l8 10h-8z\" fill=\"#fff7ed\" stroke=\"#fff7ed\" stroke-width=\"1.2\"/><rect x=\"18\" y=\"8\" width=\"5\" height=\"3.3\" fill=\"#DA251D\"/></svg>";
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
