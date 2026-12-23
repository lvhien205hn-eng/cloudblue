(function(){
var H=document.documentElement,P='tt16';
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
function tt16Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt16Tick);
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
rafId=requestAnimationFrame(tt16Tick);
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
function makeSkyLanterns(){
var ls=[],stars=[],tm=0.2;
function initStars(w,h){
stars=[];for(var i=0;i<28;i++)stars.push({x:Math.random()*w,y:Math.random()*h*0.85,r:0.8+Math.random()*1.3,ph:Math.random()*6.28});
}
function spawn(w,h,mob,anyY){
var r=Math.random();
var x=r<0.42?w*(0.06+Math.random()*0.22):(r<0.84?w*(0.72+Math.random()*0.22):w*(0.30+Math.random()*0.40));
ls.push({x:x,y:anyY?(h*(0.2+Math.random()*0.72)):(h+14),vy:14+Math.random()*8,ph:Math.random()*6.28,sw:7+Math.random()*8});
}
function drawL(c,x,y,sc,al,fl){
c.save();c.translate(x,y);c.scale(sc,sc);c.globalAlpha=al;
var g=c.createRadialGradient(0,2,1,0,0,18);
g.addColorStop(0,'rgba(255,220,110,'+(0.55+fl*0.2).toFixed(2)+')');g.addColorStop(1,'rgba(255,140,40,0)');
c.fillStyle=g;c.beginPath();c.arc(0,0,18,0,6.2832);c.fill();
var lg=c.createLinearGradient(0,-13,0,11);
lg.addColorStop(0,'#ff6b35');lg.addColorStop(0.55,'#ffb703');lg.addColorStop(1,'#fff3b0');
c.fillStyle=lg;c.beginPath();
c.moveTo(-7,-11);c.quadraticCurveTo(0,-15,7,-11);c.lineTo(9,2);c.quadraticCurveTo(6,10,4,11);
c.lineTo(-4,11);c.quadraticCurveTo(-6,10,-9,2);c.closePath();c.fill();
c.fillStyle='#fffbe6';c.beginPath();c.arc(0,7,2.2+fl*0.6,0,6.2832);c.fill();
c.restore();
}
function step(c,w,h,dt,t,m){
c.clearRect(0,0,w,h);
if(!stars.length)initStars(w,h);
var cap=m.mob?5:9;
if(!ls.length)for(var k=0;k<Math.min(4,cap);k++)spawn(w,h,m.mob,true);
for(var i=0;i<stars.length;i++){
var s=stars[i];c.globalAlpha=0.3+0.65*Math.abs(Math.sin(t*1.6+s.ph));
c.fillStyle='#fff4cc';c.beginPath();c.arc(s.x,s.y,s.r,0,6.2832);c.fill();
}
tm-=dt;
if(tm<=0&&ls.length<cap){spawn(w,h,m.mob,false);tm=1.6+Math.random()*1.0}
for(var i=ls.length-1;i>=0;i--){
var l=ls[i];l.ph+=dt*1.1;l.y-=l.vy*dt;l.x+=Math.sin(l.ph)*l.sw*dt;
var prog=1-l.y/h;
var sc=(1-prog*0.55)*(m.mob?0.78:1);
var al=l.y<h*0.15?Math.max(0,l.y/(h*0.15)):0.95;
if(l.y<-20){ls.splice(i,1);continue}
drawL(c,l.x,l.y,sc,al,Math.sin(t*11+l.ph)*0.5+0.5);
}
}
function drawStatic(c,w,h,m){
c.clearRect(0,0,w,h);
var sc=m.mob?0.75:1;
[[0.12,0.42,0.8],[0.86,0.36,0.75],[0.18,0.72,0.95],[0.82,0.70,0.9]].forEach(function(p){
drawL(c,w*p[0],h*p[1],p[2]*sc,0.92,0.5);
});
}
return {step:step,drawStatic:drawStatic};
}
if(layer){var sl=makeSkyLanterns();initCanvas(sl.step,sl.drawStatic);}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#1b1464\" stroke=\"#ffcf70\" stroke-width=\"1.6\"/><path d=\"M12 10q6-4 12 0l1 9q-3 6-7 6t-7-6z\" fill=\"#fbbf24\" stroke=\"#ff6b35\" stroke-width=\"1.2\"/><circle cx=\"18\" cy=\"21\" r=\"2.2\" fill=\"#fffbeb\"/></svg>";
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
