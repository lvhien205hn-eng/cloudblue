(function(){
var H=document.documentElement,P='tt18';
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
function tt18Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt18Tick);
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
rafId=requestAnimationFrame(tt18Tick);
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
function makeKites(){
var ks=[
{cx:0.13,cy:0.32,rx:0.06,ry:0.08,per:6.4,ph:0,ax:0.16,col:'#ef4444',col2:'#fde047'},
{cx:0.87,cy:0.30,rx:0.06,ry:0.08,per:7.4,ph:2.2,ax:0.82,col:'#f97316',col2:'#fff7ed'},
{cx:0.84,cy:0.64,rx:0.05,ry:0.07,per:8.0,ph:4.1,ax:0.74,col:'#ec4899',col2:'#fde047'}
];
function pos(k,t,w,h){
var a=(t/k.per)*6.2832+k.ph;
return [w*(k.cx+Math.sin(a)*k.rx),h*(k.cy+Math.sin(a*2)*0.5*k.ry),Math.cos(a)*0.22];
}
function drawK(c,k,t,w,h,sc){
var p=pos(k,t,w,h),kx=p[0],ky=p[1],tilt=p[2];
c.save();c.strokeStyle='rgba(80,100,120,.45)';c.lineWidth=1;
c.beginPath();c.moveTo(w*k.ax,h-8);c.quadraticCurveTo((w*k.ax+kx)*0.5+14,(h+ky)*0.55,kx,ky);c.stroke();
var p1=pos(k,t-0.18,w,h),p2=pos(k,t-0.36,w,h),p3=pos(k,t-0.54,w,h);
c.strokeStyle=k.col2;c.lineWidth=2.2*sc;c.lineCap='round';
c.beginPath();c.moveTo(kx,ky+10*sc);c.lineTo(p1[0]-4,p1[1]+20*sc);c.lineTo(p2[0]-8,p2[1]+30*sc);c.lineTo(p3[0]-12,p3[1]+40*sc);c.stroke();
c.translate(kx,ky);c.rotate(tilt);c.scale(sc,sc);
c.fillStyle=k.col;c.beginPath();c.moveTo(0,-14);c.lineTo(11,0);c.lineTo(0,15);c.lineTo(-11,0);c.closePath();c.fill();
c.fillStyle=k.col2;c.beginPath();c.moveTo(0,-14);c.lineTo(11,0);c.lineTo(0,0);c.closePath();c.fill();
c.beginPath();c.moveTo(0,15);c.lineTo(-11,0);c.lineTo(0,0);c.closePath();c.fill();
c.restore();
}
function step(c,w,h,dt,t,m){
c.clearRect(0,0,w,h);
var n=m.mob?2:3,sc=m.mob?0.7:1;
for(var i=0;i<n;i++)drawK(c,ks[i],t,w,h,sc);
}
function drawStatic(c,w,h,m){step(c,w,h,0,1.2,m)}
return {step:step,drawStatic:drawStatic};
}
if(layer){
var cl='<svg viewBox="0 0 520 38" xmlns="http://www.w3.org/2000/svg"><g fill="#fff" opacity=".88"><path d="M30 30c-8 0-9-9-2-10c2-8 16-9 22-2c7-2 12 12 2 12z"/><path d="M340 24c-7 0-8-8-2-9c2-7 14-8 18-2c6-2 11 11 2 11z"/></g></svg>';
layer.appendChild(el('div',P+'-cld18 '+P+'-hide-mob',cl+cl));
layer.appendChild(el('div',P+'-field',"<svg viewBox=\"0 0 520 112\" preserveAspectRatio=\"xMidYMax slice\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M0 112V74 Q140 56 270 74 T520 68V112Z\" fill=\"#65a30d\"/><path d=\"M0 112V88 Q160 72 320 90 T520 82V112Z\" fill=\"#84cc16\"/><g stroke=\"#15803d\" stroke-width=\"3.2\" stroke-linecap=\"round\"><path d=\"M26 110 Q30 70 22 30\"/><path d=\"M38 110 Q44 72 48 36\"/><path d=\"M50 110 Q52 78 60 44\"/></g><g fill=\"#22c55e\"><ellipse cx=\"18\" cy=\"36\" rx=\"9\" ry=\"3\" transform=\"rotate(-24 18 36)\"/><ellipse cx=\"52\" cy=\"40\" rx=\"9\" ry=\"3\" transform=\"rotate(20 52 40)\"/><ellipse cx=\"32\" cy=\"52\" rx=\"8\" ry=\"2.8\" transform=\"rotate(-18 32 52)\"/></g></svg>"));
var kt=makeKites();initCanvas(kt.step,kt.drawStatic);
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#bfe9ff\" stroke=\"#ff7a00\" stroke-width=\"1.6\"/><polygon points=\"18,7 26,17 18,27 10,17\" fill=\"#ef4444\" stroke=\"#fde047\" stroke-width=\"1.3\"/><path d=\"M18 27q2 3-1 5\" fill=\"none\" stroke=\"#f97316\" stroke-width=\"1.5\"/></svg>";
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
