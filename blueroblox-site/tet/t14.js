(function(){
var H=document.documentElement,P='tt14';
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
function tt14Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt14Tick);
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
rafId=requestAnimationFrame(tt14Tick);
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
function makeButterflies(){
var bs=[
{cx:0.14,cy:0.46,rx:0.07,ry:0.16,fx:0.7,fy:1.4,ph:0,col:'#ff6b6b',col2:'#ffd166'},
{cx:0.86,cy:0.48,rx:0.07,ry:0.15,fx:0.65,fy:1.3,ph:2.1,col:'#f472b6',col2:'#fff0f5'},
{cx:0.50,cy:0.84,rx:0.22,ry:0.05,fx:0.55,fy:1.1,ph:4.2,col:'#fb923c',col2:'#fef08a'}
];
function drawBf(c,x,y,ang,flap,col,col2,sc){
c.save();c.translate(x,y);c.rotate(ang);c.scale(sc,sc);
var wy=0.35+0.65*Math.abs(Math.sin(flap));
c.fillStyle=col;
c.beginPath();c.ellipse(-2,-6*wy,6.5,5*wy,-0.3,0,6.2832);c.fill();
c.beginPath();c.ellipse(-2,6*wy,6.5,5*wy,0.3,0,6.2832);c.fill();
c.fillStyle=col2;
c.beginPath();c.ellipse(-4,-4*wy,3,2.5*wy,0,0,6.2832);c.fill();
c.beginPath();c.ellipse(-4,4*wy,3,2.5*wy,0,0,6.2832);c.fill();
c.fillStyle='#3b1d0f';c.fillRect(-5,-1,10,2);
c.restore();
}
function step(c,w,h,dt,t,m){
c.clearRect(0,0,w,h);
var n=m.mob?2:3,sc=m.mob?0.72:1;
for(var i=0;i<n;i++){
var b=bs[i],a1=t*b.fx+b.ph,a2=t*b.fy+b.ph;
var x=w*(b.cx+Math.sin(a1)*b.rx),y=h*(b.cy+Math.sin(a2)*b.ry);
var dx=w*Math.cos(a1)*b.rx*b.fx,dy=h*Math.cos(a2)*b.ry*b.fy;
drawBf(c,x,y,Math.atan2(dy,dx),t*14+i*2,b.col,b.col2,sc);
}
}
function drawStatic(c,w,h,m){
c.clearRect(0,0,w,h);
var sc=m.mob?0.72:1;
drawBf(c,w*0.14,h*0.44,-0.3,0.9,bs[0].col,bs[0].col2,sc);
drawBf(c,w*0.86,h*0.46,-2.7,0.9,bs[1].col,bs[1].col2,sc);
}
return {step:step,drawStatic:drawStatic};
}
if(layer){
layer.appendChild(el('div',P+'-mkt',"<svg viewBox=\"0 0 520 116\" preserveAspectRatio=\"xMidYMax slice\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M46 84h56l-8 28H54z\" fill=\"#b45309\" stroke=\"#78350f\" stroke-width=\"1.6\"/><ellipse cx=\"74\" cy=\"70\" rx=\"36\" ry=\"20\" fill=\"#15803d\"/><g fill=\"#facc15\" stroke=\"#ca8a04\" stroke-width=\".8\"><circle cx=\"52\" cy=\"64\" r=\"9\"/><circle cx=\"74\" cy=\"56\" r=\"10\"/><circle cx=\"96\" cy=\"64\" r=\"9\"/><circle cx=\"62\" cy=\"74\" r=\"8.5\"/><circle cx=\"86\" cy=\"74\" r=\"8.5\"/></g><path d=\"M226 86h68l-8 26h-52z\" fill=\"#991b1b\" stroke=\"#fde047\" stroke-width=\"1.5\"/><path d=\"M260 86 Q254 64 236 52 M260 76 Q272 58 292 48\" fill=\"none\" stroke=\"#5c2d16\" stroke-width=\"5\" stroke-linecap=\"round\"/><g fill=\"#f472b6\"><circle cx=\"232\" cy=\"50\" r=\"6\"/><circle cx=\"246\" cy=\"44\" r=\"6.5\"/><circle cx=\"268\" cy=\"48\" r=\"6\"/><circle cx=\"288\" cy=\"46\" r=\"6.5\"/><circle cx=\"278\" cy=\"60\" r=\"5.5\"/></g><path d=\"M412 84h58l-8 28h-42z\" fill=\"#c2410c\" stroke=\"#7c2d12\" stroke-width=\"1.6\"/><path d=\"M441 84V62\" stroke=\"#5c2d16\" stroke-width=\"5\"/><ellipse cx=\"441\" cy=\"52\" rx=\"34\" ry=\"26\" fill=\"#15803d\"/><g class=\"tt14-kumq\" fill=\"#f97316\" stroke=\"#fde047\" stroke-width=\".9\"><circle cx=\"424\" cy=\"44\" r=\"5.5\"/><circle cx=\"442\" cy=\"36\" r=\"5.5\"/><circle cx=\"458\" cy=\"46\" r=\"5.5\"/><circle cx=\"430\" cy=\"60\" r=\"5.5\"/><circle cx=\"452\" cy=\"60\" r=\"5.5\"/><circle cx=\"441\" cy=\"50\" r=\"5\"/></g></svg>"));
var mb="<svg viewBox=\"0 0 520 46\" preserveAspectRatio=\"xMidYMid meet\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><path d=\"M8 6 Q260 18 512 6\" fill=\"none\" stroke=\"#ffe14d\" stroke-width=\"2\"/><g class=\"tt14-p14\" style=\"transform-origin:80.0px 10px;animation-delay:-0.00s\"><polygon points=\"23.0,10 137.0,10 80.0,38\" fill=\"#e85d04\" stroke=\"#7a0c14\" stroke-width=\".8\"/></g><g class=\"tt14-p14\" style=\"transform-origin:200.0px 10px;animation-delay:-0.14s\"><polygon points=\"143.0,10 257.0,10 200.0,38\" fill=\"#dc2626\" stroke=\"#7a0c14\" stroke-width=\".8\"/></g><g class=\"tt14-p14\" style=\"transform-origin:320.0px 10px;animation-delay:-0.28s\"><polygon points=\"263.0,10 377.0,10 320.0,38\" fill=\"#facc15\" stroke=\"#7a0c14\" stroke-width=\".8\"/></g><g class=\"tt14-p14\" style=\"transform-origin:440.0px 10px;animation-delay:-0.42s\"><polygon points=\"383.0,10 497.0,10 440.0,38\" fill=\"#e85d04\" stroke=\"#7a0c14\" stroke-width=\".8\"/></g></svg>";
layer.appendChild(el('div',P+'-buntL '+P+'-hide-mob',mb));
layer.appendChild(el('div',P+'-buntR '+P+'-hide-mob',mb));
var bf=makeButterflies();initCanvas(bf.step,bf.drawStatic);
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#fff4c2\" stroke=\"#e85d04\" stroke-width=\"1.6\"/><path d=\"M12 22h12l-2 7h-8z\" fill=\"#c2410c\"/><circle cx=\"18\" cy=\"15\" r=\"7.5\" fill=\"#15803d\"/><circle cx=\"15\" cy=\"13\" r=\"2\" fill=\"#f97316\"/><circle cx=\"21\" cy=\"14\" r=\"2\" fill=\"#f97316\"/><circle cx=\"18\" cy=\"18\" r=\"2\" fill=\"#fb923c\"/></svg>";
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
