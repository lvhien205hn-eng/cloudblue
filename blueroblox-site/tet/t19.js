(function(){
var H=document.documentElement,P='tt19';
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
function tt19Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt19Tick);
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
rafId=requestAnimationFrame(tt19Tick);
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
function makeCrackers(){
var conf=makeConfetti(['#dc2626','#ef4444','#ffd75e','#ff6b6b'],1,'burst');
var strs=[{side:'L',ph:0,lastK:-1,fl:0},{side:'R',ph:3.5,lastK:-1,fl:0}];
var N=8,PER=7.0;
function drawStr(c,s,w,h,t,mob){
var cyc=(t+s.ph)%PER;
var ax=s.side==='L'?(mob?16:36):(w-(mob?16:36));
var ay=mob?26:42,len=mob?78:150,stepY=len/N;
var ang=0,alive=N,sparkY=-1;
if(cyc<0.6){sparkY=ay+len-(cyc/0.6)*14}
else if(cyc<0.6+N*0.11){
var k=Math.floor((cyc-0.6)/0.11);
alive=N-1-k;
sparkY=ay+alive*stepY;
if(k!==s.lastK){s.lastK=k;s.fl=0.12;conf.burst(ax,sparkY,w,h,mob)}
ang=Math.sin(cyc*18)*0.12;
}else if(cyc<0.6+N*0.11+2.4){
alive=0;
var u=(cyc-(0.6+N*0.11))/2.4;
ang=Math.sin(u*18)*(9*Math.PI/180)*(1-u);
s.lastK=-1;
}else{
var reg=(cyc-(0.6+N*0.11+2.4))/(PER-(0.6+N*0.11+2.4));
alive=Math.min(N,Math.ceil(reg*N));
s.lastK=-1;
}
c.save();c.translate(ax,ay);c.rotate(ang);
c.strokeStyle='#fde047';c.lineWidth=2;c.beginPath();c.moveTo(0,0);c.lineTo(0,len*0.95);c.stroke();
c.fillStyle='#ffd75e';c.beginPath();c.arc(0,0,mob?4:6,0,6.2832);c.fill();
for(var i=0;i<alive;i++){
var yy=10+i*stepY,dir=(i%2===0?1:-1);
c.save();c.translate(dir*4,yy);c.rotate(dir*0.42);
c.fillStyle='#dc2626';c.fillRect(-3.5,-6,7,13);
c.fillStyle='#ffd75e';c.fillRect(-3.5,-6,7,2.2);c.fillRect(-3.5,4.8,7,2.2);
c.restore();
}
c.restore();
if(sparkY>0){
c.save();c.globalCompositeOperation='lighter';
var g=c.createRadialGradient(ax,sparkY,0,ax,sparkY,s.fl>0?22:10);
g.addColorStop(0,'#ffffff');g.addColorStop(0.45,'#ffd75e');g.addColorStop(1,'rgba(255,80,20,0)');
c.fillStyle=g;c.beginPath();c.arc(ax,sparkY,s.fl>0?22:10,0,6.2832);c.fill();c.restore();
}
}
function step(c,w,h,dt,t,m){
c.clearRect(0,0,w,h);
for(var i=0;i<strs.length;i++){
if(strs[i].fl>0)strs[i].fl=Math.max(0,strs[i].fl-dt);
drawStr(c,strs[i],w,h,t,m.mob);
}
conf.step(c,w,h,dt,t,m,true);
}
function drawStatic(c,w,h,m){
c.clearRect(0,0,w,h);
drawStr(c,{side:'L',ph:6.8,lastK:-1,fl:0},w,h,0,m.mob);
drawStr(c,{side:'R',ph:6.8,lastK:-1,fl:0},w,h,0,m.mob);
}
return {step:step,drawStatic:drawStatic};
}
if(layer){var cr=makeCrackers();initCanvas(cr.step,cr.drawStatic);}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#a50d24\" stroke=\"#ffd75e\" stroke-width=\"1.6\"/><rect x=\"14\" y=\"11\" width=\"8\" height=\"16\" rx=\"1.5\" fill=\"#ef4444\" stroke=\"#ffd75e\" stroke-width=\"1.3\"/><path d=\"M18 11q2-4 5-4\" fill=\"none\" stroke=\"#fef08a\" stroke-width=\"1.5\"/><circle cx=\"24\" cy=\"7\" r=\"2\" fill=\"#fff\"/></svg>";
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
