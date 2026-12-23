(function(){
var H=document.documentElement,P='tt23';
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
function tt23Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt23Tick);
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
rafId=requestAnimationFrame(tt23Tick);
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
function makeSwallows(){
var sws=[
{cx:0.20,cy:0.26,rx:0.12,ry:0.06,spd:0.7,ph:0},
{cx:0.80,cy:0.24,rx:0.12,ry:0.06,spd:0.62,ph:1.7},
{cx:0.15,cy:0.56,rx:0.07,ry:0.10,spd:0.55,ph:3.4},
{cx:0.85,cy:0.54,rx:0.07,ry:0.10,spd:0.58,ph:5.0}
];
function drawSw(c,x,y,ang,flap,sc){
c.save();c.translate(x,y);c.rotate(ang);c.scale(sc,sc);
var wv=Math.sin(flap)*4.5;
c.strokeStyle='#1e293b';c.lineWidth=2;c.lineCap='round';
c.beginPath();c.moveTo(-9,-wv);c.quadraticCurveTo(-3,-4,0,0);c.quadraticCurveTo(3,-4,9,-wv);c.stroke();
c.fillStyle='#f8fafc';c.beginPath();c.arc(0,1,1.6,0,6.2832);c.fill();
c.restore();
}
function step(c,w,h,dt,t,m){
c.clearRect(0,0,w,h);
var n=m.mob?2:4,sc=m.mob?0.72:1;
for(var i=0;i<n;i++){
var s=sws[i],a=t*s.spd+s.ph;
var x=w*(s.cx+Math.sin(a)*s.rx),y=h*(s.cy+Math.sin(a*2)*0.5*s.ry);
var bank=Math.cos(a)*0.32;
drawSw(c,x,y,bank,t*10+i*1.5,sc);
}
}
function drawStatic(c,w,h,m){step(c,w,h,0,1.0,m)}
return {step:step,drawStatic:drawStatic};
}
if(layer){
layer.appendChild(el('div',P+'-broc'));
var ter=el('div',P+'-ter',"<svg viewBox=\"0 0 520 122\" preserveAspectRatio=\"xMidYMax slice\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M0 122V56 Q130 34 260 58 T520 48V122Z\" fill=\"#2f9e62\"/><path d=\"M0 122V72 Q130 50 260 74 T520 66V122Z\" fill=\"#52b768\"/><path d=\"M0 122V88 Q130 68 260 90 T520 82V122Z\" fill=\"#8fd16c\"/><path d=\"M0 122V104 Q130 88 260 106 T520 98V122Z\" fill=\"#bfe67a\"/><g fill=\"none\" stroke=\"#fef9c3\" stroke-width=\"1.5\" opacity=\".65\"><path class=\"tt23-ridge\" d=\"M0 56 Q130 34 260 58 T520 48\"/><path class=\"tt23-ridge\" style=\"animation-delay:-1.5s\" d=\"M0 72 Q130 50 260 74 T520 66\"/><path class=\"tt23-ridge\" style=\"animation-delay:-3.0s\" d=\"M0 88 Q130 68 260 90 T520 82\"/></g><g transform=\"translate(414,24)\"><line x1=\"12\" y1=\"30\" x2=\"12\" y2=\"48\" stroke=\"#5c2d16\" stroke-width=\"3\"/><line x1=\"48\" y1=\"30\" x2=\"48\" y2=\"48\" stroke=\"#5c2d16\" stroke-width=\"3\"/><rect x=\"8\" y=\"16\" width=\"44\" height=\"16\" fill=\"#92400e\" stroke=\"#fde68a\" stroke-width=\"1.2\"/><polygon points=\"2,18 30,2 58,18\" fill=\"#78350f\" stroke=\"#fde68a\" stroke-width=\"1.2\"/><rect x=\"24\" y=\"21\" width=\"10\" height=\"8\" fill=\"#fde047\"/></g></svg>");
var sm=el('i',P+'-steam '+P+'-hide-mob');sm.style.cssText='right:11%;bottom:66%';ter.appendChild(sm);
layer.appendChild(ter);
layer.appendChild(el('div',P+'-ban','<svg viewBox="0 0 118 86" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"><path d="M2 10 Q42 20 74 44 Q94 58 110 72" fill="none" stroke="#5c2d16" stroke-width="3" stroke-linecap="round"/></svg>'));
var _bf="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><ellipse cx=\"18.0\" cy=\"9.6\" rx=\"7.2\" ry=\"5.4\" fill=\"#ffffff\" transform=\"rotate(-90 18.0 9.6)\"/><ellipse cx=\"26.0\" cy=\"15.4\" rx=\"7.2\" ry=\"5.4\" fill=\"#ffffff\" transform=\"rotate(-18 26.0 15.4)\"/><ellipse cx=\"22.9\" cy=\"24.8\" rx=\"7.2\" ry=\"5.4\" fill=\"#ffffff\" transform=\"rotate(54 22.9 24.8)\"/><ellipse cx=\"13.1\" cy=\"24.8\" rx=\"7.2\" ry=\"5.4\" fill=\"#ffffff\" transform=\"rotate(126 13.1 24.8)\"/><ellipse cx=\"10.0\" cy=\"15.4\" rx=\"7.2\" ry=\"5.4\" fill=\"#ffffff\" transform=\"rotate(198 10.0 15.4)\"/><circle cx=\"18.0\" cy=\"18.0\" r=\"3.6\" fill=\"#f472b6\"/></svg>";
var _b0=el('div','tt23-art tt23-bl ',_bf);_b0.style.cssText='left:8%;top:8%;width:20px;height:20px;animation-delay:0.20s';layer.appendChild(_b0);
var _b1=el('div','tt23-art tt23-bl ',_bf);_b1.style.cssText='left:14%;top:13%;width:22px;height:22px;animation-delay:0.27s';layer.appendChild(_b1);
var _b2=el('div','tt23-art tt23-bl  tt23-hide-mob',_bf);_b2.style.cssText='left:20%;top:18%;width:18px;height:18px;animation-delay:0.34s';layer.appendChild(_b2);
var sw=makeSwallows();initCanvas(sw.step,sw.drawStatic);
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#1f6f54\" stroke=\"#fde047\" stroke-width=\"1.6\"/><ellipse cx=\"18.0\" cy=\"11.6\" rx=\"5.5\" ry=\"4.1\" fill=\"#ffffff\" transform=\"rotate(-90 18.0 11.6)\"/><ellipse cx=\"24.1\" cy=\"16.0\" rx=\"5.5\" ry=\"4.1\" fill=\"#ffffff\" transform=\"rotate(-18 24.1 16.0)\"/><ellipse cx=\"21.8\" cy=\"23.2\" rx=\"5.5\" ry=\"4.1\" fill=\"#ffffff\" transform=\"rotate(54 21.8 23.2)\"/><ellipse cx=\"14.2\" cy=\"23.2\" rx=\"5.5\" ry=\"4.1\" fill=\"#ffffff\" transform=\"rotate(126 14.2 23.2)\"/><ellipse cx=\"11.9\" cy=\"16.0\" rx=\"5.5\" ry=\"4.1\" fill=\"#ffffff\" transform=\"rotate(198 11.9 16.0)\"/><circle cx=\"18.0\" cy=\"18.0\" r=\"2.8\" fill=\"#f472b6\"/></svg>";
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
