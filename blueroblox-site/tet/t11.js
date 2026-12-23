(function(){
var H=document.documentElement,P='tt11';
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
function tt11Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt11Tick);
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
rafId=requestAnimationFrame(tt11Tick);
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
function makeDrumWave(){
var waves=[],sparks=[],tm=1.2;
function step(c,w,h,dt,t,m){
c.clearRect(0,0,w,h);
tm-=dt;
if(tm<=0){
tm=4.0;
waves.push({r:Math.min(w,h)*0.12,maxR:Math.hypot(w,h)*0.56,t:0,dur:2.2});
var n=m.mob?14:26;
for(var i=0;i<n;i++){
var a=(i/n)*6.2832+(Math.random()-0.5)*0.15;
sparks.push({a:a,r:Math.min(w,h)*0.18,vr:90+Math.random()*65,t:0,life:1.5+Math.random()*0.5});
}
}
var cx=w*0.5,cy=h*0.52;
c.save();c.globalCompositeOperation='lighter';
for(var i=waves.length-1;i>=0;i--){
var wv=waves[i];wv.t+=dt;if(wv.t>=wv.dur){waves.splice(i,1);continue}
var u=wv.t/wv.dur,rad=wv.r+(wv.maxR-wv.r)*u;
c.strokeStyle='#ffd75e';c.lineWidth=3*(1-u)+0.6;c.globalAlpha=(1-u)*0.7;
c.beginPath();c.arc(cx,cy,rad,0,6.2832);c.stroke();
}
for(var i=sparks.length-1;i>=0;i--){
var s=sparks[i];s.t+=dt;if(s.t>=s.life){sparks.splice(i,1);continue}
s.r+=s.vr*dt;var u=s.t/s.life;
c.globalAlpha=(1-u)*0.9;c.fillStyle='#fff3c4';
c.beginPath();c.arc(cx+Math.cos(s.a)*s.r,cy+Math.sin(s.a)*s.r,2.1*(1-u*0.4),0,6.2832);c.fill();
}
c.restore();
}
function drawStatic(c,w,h){
c.clearRect(0,0,w,h);
c.save();c.strokeStyle='rgba(255,215,94,.38)';c.lineWidth=2;
c.beginPath();c.arc(w*0.5,h*0.52,Math.min(w,h)*0.42,0,6.2832);c.stroke();c.restore();
}
return {step:step,drawStatic:drawStatic};
}
if(layer){
layer.appendChild(el('div',P+'-drum',"<svg viewBox=\"0 0 400 400\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><defs><radialGradient id=\"dsg\" cx=\"50%\" cy=\"50%\" r=\"50%\"><stop offset=\"0%\" stop-color=\"#8a5a1e\" stop-opacity=\".55\"/><stop offset=\"70%\" stop-color=\"#4e3312\" stop-opacity=\".42\"/><stop offset=\"100%\" stop-color=\"#1f1409\" stop-opacity=\"0\"/></radialGradient></defs><g class=\"tt11-drum-main\"><circle cx=\"200\" cy=\"200\" r=\"190\" fill=\"url(#dsg)\" stroke=\"#e3b35a\" stroke-width=\"2\" opacity=\".7\"/><circle cx=\"200\" cy=\"200\" r=\"172\" fill=\"none\" stroke=\"#e3b35a\" stroke-width=\"1.5\" stroke-dasharray=\"4 4\" opacity=\".65\"/><circle cx=\"200\" cy=\"200\" r=\"120\" fill=\"none\" stroke=\"#e3b35a\" stroke-width=\"1.8\" stroke-dasharray=\"7 4\" opacity=\".65\"/><circle cx=\"200\" cy=\"200\" r=\"96\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\" stroke-dasharray=\"2 3\" opacity=\".6\"/><circle cx=\"200\" cy=\"200\" r=\"74\" fill=\"none\" stroke=\"#e3b35a\" stroke-width=\"2\" opacity=\".7\"/><polygon points=\"200.0,144.0 204.5,180.5 224.3,149.5 212.5,184.4 243.8,165.1 218.0,191.3 254.6,187.5 220.0,200.0 254.6,212.5 218.0,208.7 243.8,234.9 212.5,215.6 224.3,250.5 204.5,219.5 200.0,256.0 195.5,219.5 175.7,250.5 187.5,215.6 156.2,234.9 182.0,208.7 145.4,212.5 180.0,200.0 145.4,187.5 182.0,191.3 156.2,165.1 187.5,184.4 175.7,149.5 195.5,180.5\" fill=\"#e3b35a\" opacity=\".72\"/><circle cx=\"200\" cy=\"200\" r=\"18\" fill=\"#fde68a\" opacity=\".82\"/></g><g class=\"tt11-drum-birds\"><g transform=\"rotate(0 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g><g transform=\"rotate(30 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g><g transform=\"rotate(60 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g><g transform=\"rotate(90 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g><g transform=\"rotate(120 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g><g transform=\"rotate(150 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g><g transform=\"rotate(180 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g><g transform=\"rotate(210 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g><g transform=\"rotate(240 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g><g transform=\"rotate(270 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g><g transform=\"rotate(300 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g><g transform=\"rotate(330 200 200)\"><path d=\"M190 54 q10-8 22-2 l-7 4 q-6 2-15 3 z\" fill=\"#e3b35a\" opacity=\".78\"/><path d=\"M196 47 q6-6 12-1\" fill=\"none\" stroke=\"#fde68a\" stroke-width=\"1.4\"/></g></g></svg>"));
var dw=makeDrumWave();initCanvas(dw.step,dw.drawStatic);
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#2a1a0b\" stroke=\"#e3b35a\" stroke-width=\"1.6\"/><circle cx=\"18\" cy=\"18\" r=\"11.5\" fill=\"none\" stroke=\"#e3b35a\" stroke-width=\"1.2\" stroke-dasharray=\"2 1.5\"/><polygon points=\"18.0,9.0 19.3,14.0 23.3,10.7 21.4,15.5 26.6,15.2 22.2,18.0 26.6,20.8 21.4,20.5 23.3,25.3 19.3,22.0 18.0,27.0 16.7,22.0 12.7,25.3 14.6,20.5 9.4,20.8 13.8,18.0 9.4,15.2 14.6,15.5 12.7,10.7 16.7,14.0\" fill=\"#fde047\"/></svg>";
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
