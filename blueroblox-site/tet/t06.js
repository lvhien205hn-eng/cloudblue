(function(){
var H=document.documentElement,P='tt06';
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
function tt06Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt06Tick);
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
rafId=requestAnimationFrame(tt06Tick);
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
function makeConfetti(cols,rate,originMode){
var cs=[],tm=0;
function spawn(w,h,mob,ox,oy,burst){
var cap=mob?32:65;
var cnt=burst?(mob?10:18):1;
for(var k=0;k<cnt&&cs.length<cap;k++){
var a=burst?(-Math.PI*0.78+Math.random()*Math.PI*0.56):0;
var sp=burst?(90+Math.random()*110):0;
cs.push({
x:ox!==undefined?ox:(Math.random()*w),
y:oy!==undefined?oy:(-8-Math.random()*20),
vx:burst?Math.cos(a)*sp:((Math.random()-0.5)*22),
vy:burst?Math.sin(a)*sp:(28+Math.random()*26),
rot:Math.random()*6.28,vr:(Math.random()-0.5)*5,
ph:Math.random()*6.28,sz:mob?4:5.5,col:cols[Math.floor(Math.random()*cols.length)],
t:0,life:burst?2.2:5.5
});
}
}
function step(c,w,h,dt,t,m,noClear){
if(!noClear)c.clearRect(0,0,w,h);
if(originMode==='fall'){
tm-=dt;if(tm<=0){spawn(w,h,m.mob);tm=rate||0.28}
}
for(var i=cs.length-1;i>=0;i--){
var p=cs[i];p.t+=dt;p.ph+=dt*4;
p.vy+=95*dt;p.vx*=Math.exp(-1.2*dt);
p.x+=(p.vx+Math.sin(p.ph)*26)*dt;p.y+=p.vy*dt;p.rot+=p.vr*dt;
if(p.y>h+12||p.t>p.life){cs.splice(i,1);continue}
var al=p.t>p.life*0.75?Math.max(0,(p.life-p.t)/(p.life*0.25)):0.92;
c.save();c.translate(p.x,p.y);c.rotate(p.rot);c.scale(Math.max(0.25,Math.abs(Math.cos(p.ph))),1);
c.globalAlpha=al;c.fillStyle=p.col;c.fillRect(-p.sz/2,-p.sz*0.35,p.sz,p.sz*0.7);c.restore();
}
}
function drawStatic(c,w,h,m,noClear){
if(!noClear)c.clearRect(0,0,w,h);
for(var i=0;i<14;i++){
c.save();c.translate(w*(0.1+((i*73)%80)/100),h*(0.15+((i*41)%70)/100));c.rotate(i*0.7);
c.globalAlpha=0.8;c.fillStyle=cols[i%cols.length];c.fillRect(-3,-2,6,4);c.restore();
}
}
return {step:step,drawStatic:drawStatic,burst:function(ox,oy,w,h,mob){spawn(w,h,mob,ox,oy,true)}};
}
function makeDrumLion(){
var rings=[],conf=makeConfetti(['#ffd75e','#ff4d4f','#fff3c4','#ffb020'],0.5,'burst'),beatT=0,beatN=0;
function step(c,w,h,dt,t,m){
c.clearRect(0,0,w,h);
beatT+=dt;
if(beatT>=1.2){
beatT-=1.2;beatN++;
var dx=w-(m.mob?34:56),dy=h-(m.mob?22:48);
if(beatN%2===0){
rings.push({x:dx,y:dy,r:8,maxR:m.mob?44:86,t:0,dur:0.85});
conf.burst(dx,dy-6,w,h,m.mob);
}
}
for(var i=rings.length-1;i>=0;i--){
var rg=rings[i];rg.t+=dt;if(rg.t>=rg.dur){rings.splice(i,1);continue}
var u=rg.t/rg.dur;
c.save();c.strokeStyle='#fff3c4';c.lineWidth=2.5*(1-u);c.globalAlpha=(1-u)*0.85;
c.beginPath();c.arc(rg.x,rg.y,rg.r+(rg.maxR-rg.r)*u,0,6.2832);c.stroke();c.restore();
}
conf.step(c,w,h,dt,t,m,true);
}
function drawStatic(c,w,h,m){conf.drawStatic(c,w,h,m)}
return {step:step,drawStatic:drawStatic};
}
if(layer){
layer.appendChild(el('div',P+'-lion','<img src="/tet/img/lan.webp" alt="" decoding="async"/>'));
layer.appendChild(el('div',P+'-drum','<svg viewBox="0 0 96 76" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"><ellipse cx="48" cy="50" rx="34" ry="22" fill="#b91c1c" stroke="#fde047" stroke-width="2.5"/><ellipse cx="48" cy="36" rx="31" ry="12" fill="#fef3c7" stroke="#f59e0b" stroke-width="2"/><circle cx="26" cy="50" r="2.5" fill="#fde047"/><circle cx="48" cy="56" r="2.5" fill="#fde047"/><circle cx="70" cy="50" r="2.5" fill="#fde047"/><line class="'+P+'-stL" x1="14" y1="24" x2="42" y2="35" stroke="#fde047" stroke-width="3.5" stroke-linecap="round"/><line class="'+P+'-stR" x1="82" y1="24" x2="54" y2="35" stroke="#fde047" stroke-width="3.5" stroke-linecap="round"/></svg>'));
var dl=makeDrumLion();initCanvas(dl.step,dl.drawStatic);
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#b91c1c\" stroke=\"#fff3c4\" stroke-width=\"1.6\"/><ellipse cx=\"18\" cy=\"19\" rx=\"10\" ry=\"7.5\" fill=\"#dc2626\" stroke=\"#fde047\" stroke-width=\"1.4\"/><ellipse cx=\"18\" cy=\"15.5\" rx=\"9\" ry=\"4\" fill=\"#fef3c7\" stroke=\"#f59e0b\" stroke-width=\"1\"/><line x1=\"10\" y1=\"10\" x2=\"17\" y2=\"15\" stroke=\"#fde047\" stroke-width=\"1.8\" stroke-linecap=\"round\"/><line x1=\"26\" y1=\"10\" x2=\"19\" y2=\"15\" stroke=\"#fde047\" stroke-width=\"1.8\" stroke-linecap=\"round\"/></svg>";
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
