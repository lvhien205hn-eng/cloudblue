(function(){
var H=document.documentElement,P='tt13';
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
function tt13Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt13Tick);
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
rafId=requestAnimationFrame(tt13Tick);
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
function makePollen(){
var ps=[],rips=[],rt=0.5;
function step(c,w,h,dt,t,m){
c.clearRect(0,0,w,h);
var cap=m.mob?14:26;
while(ps.length<cap)ps.push({x:Math.random()*w,y:h*(0.55+Math.random()*0.45),vy:10+Math.random()*14,ph:Math.random()*6.28,r:1.4+Math.random()*1.4});
rt-=dt;
if(rt<=0){rt=1.4;rips.push({x:w*(0.16+Math.random()*0.68),y:h-Math.max(12,m.bb*(0.2+Math.random()*0.35)),t:0,dur:2.8})}
for(var i=rips.length-1;i>=0;i--){
var rg=rips[i];rg.t+=dt;if(rg.t>=rg.dur){rips.splice(i,1);continue}
var u=rg.t/rg.dur;
c.save();c.strokeStyle='#ffe9a8';c.lineWidth=1.3;c.globalAlpha=(1-u)*0.55;
c.beginPath();c.ellipse(rg.x,rg.y,6+u*32,2+u*9,0,0,6.2832);c.stroke();c.restore();
}
c.save();c.globalCompositeOperation='lighter';
for(var i=0;i<ps.length;i++){
var p=ps[i];p.ph+=dt*2;p.y-=p.vy*dt;p.x+=Math.sin(p.ph)*10*dt;
if(p.y<h*0.1){p.y=h-4;p.x=Math.random()*w}
c.globalAlpha=0.55+0.35*Math.sin(p.ph*1.5);c.fillStyle='#ffe9a8';
c.beginPath();c.arc(p.x,p.y,p.r,0,6.2832);c.fill();
}
c.restore();
}
function drawStatic(c,w,h,m){
c.clearRect(0,0,w,h);
c.strokeStyle='rgba(255,233,168,.4)';c.lineWidth=1.2;
c.beginPath();c.ellipse(w*0.26,h-Math.max(12,m.bb*0.28),22,6,0,0,6.2832);c.stroke();
c.beginPath();c.ellipse(w*0.74,h-Math.max(12,m.bb*0.25),18,5,0,0,6.2832);c.stroke();
}
return {step:step,drawStatic:drawStatic};
}
if(layer){
layer.appendChild(el('div',P+'-pond',"<svg viewBox=\"0 0 520 120\" preserveAspectRatio=\"xMidYMax slice\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><g class=\"tt13-pad\" style=\"animation-delay:0s\"><ellipse cx=\"95\" cy=\"96\" rx=\"46\" ry=\"13\" fill=\"#0d9488\" stroke=\"#5eead4\" stroke-width=\"1.2\"/></g><g class=\"tt13-pad\" style=\"animation-delay:-1.1s\"><ellipse cx=\"260\" cy=\"102\" rx=\"54\" ry=\"14\" fill=\"#0f766e\" stroke=\"#5eead4\" stroke-width=\"1.2\"/></g><g class=\"tt13-pad\" style=\"animation-delay:-2.0s\"><ellipse cx=\"425\" cy=\"96\" rx=\"46\" ry=\"13\" fill=\"#0d9488\" stroke=\"#5eead4\" stroke-width=\"1.2\"/></g><g transform=\"translate(95,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.20s;--la:-58deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(95,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.26s;--la:-40deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(95,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.32s;--la:-24deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(95,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.38s;--la:-10deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(95,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.44s;--la:10deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(95,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.50s;--la:24deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(95,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.56s;--la:40deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(95,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.62s;--la:58deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><circle cx=\"95\" cy=\"88.0\" r=\"4.0\" fill=\"#fde047\"/><g transform=\"translate(260,96) scale(1.15)\"><path class=\"tt13-lp\" style=\"animation-delay:0.32s;--la:-58deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(260,96) scale(1.15)\"><path class=\"tt13-lp\" style=\"animation-delay:0.38s;--la:-40deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(260,96) scale(1.15)\"><path class=\"tt13-lp\" style=\"animation-delay:0.44s;--la:-24deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(260,96) scale(1.15)\"><path class=\"tt13-lp\" style=\"animation-delay:0.50s;--la:-10deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(260,96) scale(1.15)\"><path class=\"tt13-lp\" style=\"animation-delay:0.56s;--la:10deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(260,96) scale(1.15)\"><path class=\"tt13-lp\" style=\"animation-delay:0.62s;--la:24deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(260,96) scale(1.15)\"><path class=\"tt13-lp\" style=\"animation-delay:0.68s;--la:40deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(260,96) scale(1.15)\"><path class=\"tt13-lp\" style=\"animation-delay:0.74s;--la:58deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><circle cx=\"260\" cy=\"91.4\" r=\"4.6\" fill=\"#fde047\"/><g transform=\"translate(425,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.44s;--la:-58deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(425,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.50s;--la:-40deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(425,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.56s;--la:-24deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(425,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.62s;--la:-10deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(425,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.68s;--la:10deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(425,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.74s;--la:24deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#fbcfe8\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(425,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.80s;--la:40deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><g transform=\"translate(425,92) scale(1.0)\"><path class=\"tt13-lp\" style=\"animation-delay:0.86s;--la:58deg\" d=\"M0 0 C-7-14 -5-28 0-34 C5-28 7-14 0 0 Z\" fill=\"#f472b6\" stroke=\"#be185d\" stroke-width=\".6\"/></g><circle cx=\"425\" cy=\"88.0\" r=\"4.0\" fill=\"#fde047\"/></svg>"));
var df='<svg viewBox="0 0 28 18" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"><line x1="6" y1="9" x2="24" y2="9" stroke="#fde047" stroke-width="1.8" stroke-linecap="round"/><ellipse cx="15" cy="5" rx="6" ry="2.4" fill="rgba(255,255,255,.7)"/><ellipse cx="15" cy="13" rx="6" ry="2.4" fill="rgba(255,255,255,.7)"/></svg>';
var d1=el('div',P+'-dfly '+P+'-hide-mob',df);d1.style.cssText='left:12%;top:42%';layer.appendChild(d1);
var d2=el('div',P+'-dfly '+P+'-hide-mob',df);d2.style.cssText='right:12%;top:48%;animation-delay:-2s';layer.appendChild(d2);
var pl=makePollen();initCanvas(pl.step,pl.drawStatic);
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#0b4d4a\" stroke=\"#ffe9a8\" stroke-width=\"1.6\"/><path d=\"M18 9c3 5 3 11 0 15c-3-4-3-10 0-15z\" fill=\"#f9a8d4\"/><path d=\"M18 24c-6-1-10-6-9-11c4 1 7 5 9 11zm0 0c6-1 10-6 9-11c-4 1-7 5-9 11z\" fill=\"#f472b6\"/><ellipse cx=\"18\" cy=\"25.5\" rx=\"9\" ry=\"2.2\" fill=\"#2dd4bf\"/></svg>";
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
