(function(){
var H=document.documentElement,P='tt01';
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
var mql=null;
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
function tt01Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt01Tick);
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
rafId=requestAnimationFrame(tt01Tick);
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
function makeFireworks(cfg){
var shells=[],parts=[],flashes=[],nextT=cfg.firstDelay!==undefined?cfg.firstDelay:0.25;
var firstDone=false,secondDone=false,finT=8.5,finQ=[],finGap=0,idx=0;
var styles=cfg.styles||['peony','ring','willow'];
var pals=cfg.pals||[['#ffd75e','#fff6c9'],['#ff5a4d','#ffffff'],['#fde047','#f59e0b']];
function topCol(hex){
var n=parseInt(hex.slice(1),16),r=n>>16&255,g=n>>8&255,b=n&255,mx=Math.max(r,g,b),mn=Math.min(r,g,b);
if(mx-mn<24)return '#ffb300';
var f=function(v){return Math.round(mx*0.96-(mx-v)/(mx-mn)*mx*0.92)};
return 'rgb('+f(r)+','+f(g)+','+f(b)+')';
}
function starPts(n){
var out=[],pts=[];
for(var k=0;k<10;k++){
var a=-Math.PI/2+k*Math.PI/5,r=k%2===0?1:0.382;
pts.push([Math.cos(a)*r,Math.sin(a)*r]);
}
for(var i=0;i<n;i++){
var u=(i/n)*10,s=Math.floor(u)%10,f=u-Math.floor(u),p0=pts[s],p1=pts[(s+1)%10];
out.push([p0[0]+(p1[0]-p0[0])*f,p0[1]+(p1[1]-p0[1])*f]);
}
return out;
}
function launch(w,h,mob,opts){
opts=opts||{};
var x;
if(opts.zone==='L')x=w*(0.08+Math.random()*0.20);
else if(opts.zone==='R')x=w*(0.72+Math.random()*0.20);
else if(opts.zone==='C')x=w*(0.40+Math.random()*0.20);
else{
var r=Math.random();
x=r<0.35?w*(0.06+Math.random()*0.24):(r<0.70?w*(0.70+Math.random()*0.24):w*(0.36+Math.random()*0.28));
}
if(cfg.clipWin){
var z=opts.zone||(Math.random()<0.4?'L':(Math.random()<0.75?'R':'C'));
x=z==='L'?w*(0.05+Math.random()*0.10):(z==='R'?w*(0.85+Math.random()*0.10):w*(0.30+Math.random()*0.40));
}
var ty=fxTop?h*(0.40+Math.random()*0.26):(opts.ty!==undefined?opts.ty:h*(0.11+Math.random()*0.29));
var dur=opts.dur||(0.75+Math.random()*0.30);
var st=opts.style||styles[(idx++)%styles.length];
var pal=opts.pal||pals[idx%pals.length];
shells.push({sx:x,sy:h+4,tx:x+(Math.random()-0.5)*16,ty:ty,t:0,dur:dur,st:st,pal:pal,trail:[],first:!!opts.first});
}
function explode(sh,w,h,mob){
var cap=mob?110:220;
var n=mob?((fxTop?24:18)+Math.floor(Math.random()*9)):(36+Math.floor(Math.random()*17));
if(cfg.pixel)n=mob?16:24;
if(parts.length+n>cap)n=Math.max(8,cap-parts.length);
var rad=Math.min(w,h)*(0.18+Math.random()*0.10);
var pal=sh.pal,st=sh.st,lifeBase=st==='willow'?1.95:(1.25+Math.random()*0.4);
flashes.push({x:sh.tx,y:sh.ty,r:rad*(fxTop?0.42:0.58),t:0,dur:0.16,c:fxTop?topCol(pal[0]):pal[0],top:fxTop});
if(sh.first)triggerHnyFlash();
if(cfg.onBurst)cfg.onBurst(sh.tx,sh.ty,pal[0]);
var spts=st==='star5'?starPts(n):null;
for(var i=0;i<n;i++){
var vx,vy,col=pal[i%pal.length],trLen=st==='willow'?10:(st==='chrys'?7:5);
if(st==='star5'){
var sp=spts[i],spd=rad*2.3;
vx=sp[0]*spd;vy=sp[1]*spd;col=i%5===0?'#fffbeb':pal[0];
}else if(st==='ring'){
var a=(i/n)*6.2832,spd=rad*2.15;
vx=Math.cos(a)*spd;vy=Math.sin(a)*spd;
}else if(cfg.pixel){
var dirs=i%2===0?8:16,a=(i%dirs)/dirs*6.2832,spd=rad*(1.4+((i%3)*0.45));
vx=Math.cos(a)*spd;vy=Math.sin(a)*spd;trLen=3;
}else{
var a=(i/n)*6.2832+(Math.random()-0.5)*0.22;
var spd=rad*(st==='peony'?(1.35+Math.random()*1.15):(1.15+Math.random()*1.3));
vx=Math.cos(a)*spd;vy=Math.sin(a)*spd;
if(st==='peony')col=i%7===0?'#ffffff':pal[0];
}
if(fxTop)col=topCol(col);
parts.push({x:sh.tx,y:sh.ty,vx:vx,vy:vy,t:0,life:lifeBase*(0.85+Math.random()*0.3),col:col,
g:st==='willow'?(mob?54:92):(mob?34:60),sz:st==='willow'?2.3:(mob?(fxTop?2.4:2.2):2.9),tr:[],trMax:trLen,tw:Math.random()*6.28});
}
}
function drawScene(c,w,h,mob){
c.save();
if(cfg.clipWin){
c.beginPath();
var sl=M.sl||94,sr=M.sr||94,bt=M.bt||128;
c.rect(8,Math.max(bt*0.85,30),Math.max(24,sl-16),Math.max(40,h-bt*1.1-M.bb*0.9));
c.rect(w-Math.max(24,sr-16)-8,Math.max(bt*0.85,30),Math.max(24,sr-16),Math.max(40,h-bt*1.1-M.bb*0.9));
c.rect(sl*0.6,4,w-sl*0.6-sr*0.6,Math.max(24,bt-6));
c.clip();
}
if(fxTop){
c.globalCompositeOperation='source-over';c.fillStyle=cfg.under||'#6b0f1a';
for(var i=0;i<parts.length;i++){
var p=parts[i],u=p.t/p.life;if(u>=1)continue;
c.globalAlpha=Math.pow(1-u,1.5)*0.4*Math.min(1,p.t/0.14);
if(cfg.pixel)c.fillRect(Math.round(p.x/3)*3-1,Math.round(p.y/3)*3-1,5,5);
else{c.beginPath();c.arc(p.x,p.y,p.sz*1.4,0,6.2832);c.fill()}
}
}
c.globalCompositeOperation='lighter';
for(var i=0;i<flashes.length;i++){
var f=flashes[i],a=1-f.t/f.dur;
var gr=c.createRadialGradient(f.x,f.y,0,f.x,f.y,f.r*(0.6+0.6*(1-a)));
gr.addColorStop(0,f.top?f.c:'rgba(255,255,255,'+(a*0.9).toFixed(2)+')');
gr.addColorStop(0.5,f.c);gr.addColorStop(1,'rgba(0,0,0,0)');
c.globalAlpha=f.top?a*0.6:a;c.fillStyle=gr;c.beginPath();c.arc(f.x,f.y,f.r,0,6.2832);c.fill();
}
for(var i=0;i<shells.length;i++){
var s=shells[i],tr=s.trail;
for(var j=0;j<tr.length;j++){
c.globalAlpha=(j+1)/tr.length*0.75;c.fillStyle='#fff6d6';
var r=1.1+(j/tr.length)*1.4;
if(cfg.pixel)c.fillRect(Math.round(tr[j][0]/3)*3,Math.round(tr[j][1]/3)*3,3,3);
else{c.beginPath();c.arc(tr[j][0],tr[j][1],r,0,6.2832);c.fill()}
}
}
for(var i=0;i<parts.length;i++){
var p=parts[i],u=p.t/p.life;if(u>=1)continue;
var al=Math.pow(1-u,1.5);
if(u>0.75)al*=0.45+0.55*Math.abs(Math.sin(p.t*28+p.tw));
if(cfg.pixel){
al=Math.ceil(al*4)/4;
c.globalAlpha=al;c.fillStyle=p.col;
c.fillRect(Math.round(p.x/3)*3,Math.round(p.y/3)*3,3,3);
continue;
}
if(p.tr.length>1){
c.strokeStyle=p.col;c.lineWidth=p.sz*0.88;c.lineCap='round';c.globalAlpha=al*0.72;
c.beginPath();c.moveTo(p.tr[0][0],p.tr[0][1]);
for(var j=1;j<p.tr.length;j++)c.lineTo(p.tr[j][0],p.tr[j][1]);
c.stroke();
}
var rr=p.sz*(1-u*0.3);
c.globalAlpha=al*0.36;c.fillStyle=p.col;
c.beginPath();c.arc(p.x,p.y,rr*2.2,0,6.2832);c.fill();
c.globalAlpha=al;c.fillStyle=(u<0.28&&!fxTop)?'#ffffff':p.col;
c.beginPath();c.arc(p.x,p.y,rr,0,6.2832);c.fill();
}
c.restore();
if(cfg.reflect&&M.bb>20){
var wy=h-M.bb*0.62;
c.save();c.beginPath();c.rect(0,wy,w,h-wy);c.clip();
c.globalAlpha=0.34;c.globalCompositeOperation='lighter';
for(var i=0;i<parts.length;i++){
var p=parts[i],u=p.t/p.life;if(u>=1||p.y>wy)continue;
var ry=wy+(wy-p.y)*0.45;
var rx=p.x+Math.sin(ry*0.22+tElap*4.5)*3.5;
c.fillStyle=p.col;c.fillRect(rx-3.5,ry,7.5,2.2);
}
c.restore();
}
}
function step(c,w,h,dt,t,m,noClear){
var mob=m.mob;
if(!noClear)c.clearRect(0,0,w,h);
var maxSh=mob?(cfg.maxMob||2):(cfg.maxPc||3);
nextT-=dt;
if(!firstDone&&nextT<=0){
firstDone=true;
launch(w,h,mob,{zone:'C',ty:Math.max(22,m.bt*0.54),dur:0.85,style:cfg.firstStyle||styles[0],pal:pals[0],first:true});
nextT=0.55;
}else if(!secondDone&&nextT<=0){
secondDone=true;
launch(w,h,mob,{zone:'R',ty:h*0.22,dur:0.82});
if(!mob)launch(w,h,mob,{zone:'L',ty:h*0.26,dur:0.92});
nextT=cfg.minGap||0.95;
}else if(nextT<=0&&shells.length<maxSh&&finQ.length===0){
launch(w,h,mob);
var mn=cfg.minGap||0.9,mx=cfg.maxGap||1.7;
nextT=mn+Math.random()*(mx-mn);
}
if(cfg.finale!==false){
finT-=dt;
if(finT<=0){finQ=['L','R','C'];finGap=0;finT=8.5+Math.random()*1.8}
if(finQ.length>0){
finGap-=dt;
if(finGap<=0){launch(w,h,mob,{zone:finQ.shift()});finGap=0.18;if(finQ.length===0)nextT=Math.max(nextT,1.4)}
}
}
for(var i=shells.length-1;i>=0;i--){
var s=shells[i];s.t+=dt;
var u=Math.min(1,s.t/s.dur),e=1-Math.pow(1-u,2.2);
var cx=s.sx+(s.tx-s.sx)*u,cy=s.sy+(s.ty-s.sy)*e;
s.trail.push([cx,cy]);if(s.trail.length>8)s.trail.shift();
if(s.t>=s.dur){explode(s,w,h,mob);shells.splice(i,1)}
}
var drag=Math.exp(-2.2*dt);
for(var i=parts.length-1;i>=0;i--){
var p=parts[i];p.t+=dt;
if(p.t>=p.life){parts.splice(i,1);continue}
p.vx*=drag;p.vy=p.vy*drag+p.g*dt;
p.x+=p.vx*dt;p.y+=p.vy*dt;
p.tr.push([p.x,p.y]);if(p.tr.length>p.trMax)p.tr.shift();
}
for(var i=flashes.length-1;i>=0;i--){flashes[i].t+=dt;if(flashes[i].t>=flashes[i].dur)flashes.splice(i,1)}
drawScene(c,w,h,mob);
}
function drawStatic(c,w,h,m,noClear){
if(!noClear)c.clearRect(0,0,w,h);
var mob=m.mob,r=Math.min(w,h)*0.17;
var b1=[w*0.24,Math.max(24,h*0.26),cfg.firstStyle||styles[0],pals[0]];
var b2=[w*0.79,Math.max(26,h*0.28),styles[1%styles.length],pals[1%pals.length]];
if(cfg.clipWin){
b1=[w*0.10,h*0.44,cfg.firstStyle||styles[0],pals[0]];
b2=[w*0.90,h*0.44,styles[1%styles.length],pals[1%pals.length]];
r=Math.min(w,h)*0.09;
}
c.save();
if(cfg.clipWin){
c.beginPath();
var sl=M.sl||94,sr=M.sr||94,bt=M.bt||128;
c.rect(8,Math.max(bt*0.85,30),Math.max(24,sl-16),Math.max(40,h-bt*1.1-M.bb*0.9));
c.rect(w-Math.max(24,sr-16)-8,Math.max(bt*0.85,30),Math.max(24,sr-16),Math.max(40,h-bt*1.1-M.bb*0.9));
c.rect(sl*0.6,4,w-sl*0.6-sr*0.6,Math.max(24,bt-6));
c.clip();
}
c.globalCompositeOperation='lighter';
[b1,b2].forEach(function(b){
var bx=b[0],by=b[1],st=b[2],pl=b[3],n=mob?18:30;
var spts=st==='star5'?starPts(n):null;
for(var i=0;i<n;i++){
var dx,dy;
if(spts){dx=spts[i][0]*r;dy=spts[i][1]*r}
else{var a=(i/n)*6.2832;dx=Math.cos(a)*r;dy=Math.sin(a)*r}
c.strokeStyle=pl[i%pl.length];c.globalAlpha=0.5;c.lineWidth=1.5;
if(!cfg.pixel){c.beginPath();c.moveTo(bx+dx*0.35,by+dy*0.35);c.lineTo(bx+dx,by+dy);c.stroke()}
c.globalAlpha=0.92;c.fillStyle=pl[i%pl.length];
if(cfg.pixel)c.fillRect(Math.round((bx+dx)/3)*3,Math.round((by+dy)/3)*3,3,3);
else{c.beginPath();c.arc(bx+dx,by+dy,2.1,0,6.2832);c.fill()}
}
});
c.restore();
}
return {step:step,drawStatic:drawStatic};
}
if(layer){
var mai=el('div',P+'-mai','<img src="/tet/img/mai.webp" alt="" decoding="async"/>');
layer.appendChild(mai);
var _bf="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><ellipse cx=\"18.0\" cy=\"9.6\" rx=\"7.2\" ry=\"5.4\" fill=\"#fbbf24\" transform=\"rotate(-90 18.0 9.6)\"/><ellipse cx=\"26.0\" cy=\"15.4\" rx=\"7.2\" ry=\"5.4\" fill=\"#fbbf24\" transform=\"rotate(-18 26.0 15.4)\"/><ellipse cx=\"22.9\" cy=\"24.8\" rx=\"7.2\" ry=\"5.4\" fill=\"#fbbf24\" transform=\"rotate(54 22.9 24.8)\"/><ellipse cx=\"13.1\" cy=\"24.8\" rx=\"7.2\" ry=\"5.4\" fill=\"#fbbf24\" transform=\"rotate(126 13.1 24.8)\"/><ellipse cx=\"10.0\" cy=\"15.4\" rx=\"7.2\" ry=\"5.4\" fill=\"#fbbf24\" transform=\"rotate(198 10.0 15.4)\"/><circle cx=\"18.0\" cy=\"18.0\" r=\"3.6\" fill=\"#dc2626\"/></svg>";
var _b0=el('div','tt01-art tt01-bl ',_bf);_b0.style.cssText='left:50%;top:84%;width:22px;height:22px;animation-delay:0.20s';layer.appendChild(_b0);
var _b1=el('div','tt01-art tt01-bl ',_bf);_b1.style.cssText='left:62%;top:88%;width:20px;height:20px;animation-delay:0.27s';layer.appendChild(_b1);
var _b2=el('div','tt01-art tt01-bl  tt01-hide-mob',_bf);_b2.style.cssText='left:74%;top:82%;width:24px;height:24px;animation-delay:0.34s';layer.appendChild(_b2);
var _b3=el('div','tt01-art tt01-bl ',_bf);_b3.style.cssText='left:86%;top:74%;width:22px;height:22px;animation-delay:0.41s';layer.appendChild(_b3);
var _b4=el('div','tt01-art tt01-bl  tt01-hide-mob',_bf);_b4.style.cssText='left:89%;top:56%;width:20px;height:20px;animation-delay:0.48s';layer.appendChild(_b4);
var _b5=el('div','tt01-art tt01-bl  tt01-hide-mob',_bf);_b5.style.cssText='left:87%;top:38%;width:18px;height:18px;animation-delay:0.55s';layer.appendChild(_b5);
layer.appendChild(buildFlag(14,M.mob?1.5:3.0));
var fw=makeFireworks({firstStyle:'star5',styles:['star5','peony','willow','chrys'],pals:[['#ffe27a','#fffbe6'],['#ffc2cf','#ffffff'],['#ffe9a3','#ffc94d'],['#ffd75e','#ff9d8a']],minGap:0.7,maxGap:1.3,maxPc:4,maxMob:3});
initCanvas(fw.step,fw.drawStatic,true);
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#8f0f1e\" stroke=\"#fde047\" stroke-width=\"1.6\"/><ellipse cx=\"18.0\" cy=\"11.6\" rx=\"5.5\" ry=\"4.1\" fill=\"#fbbf24\" transform=\"rotate(-90 18.0 11.6)\"/><ellipse cx=\"24.1\" cy=\"16.0\" rx=\"5.5\" ry=\"4.1\" fill=\"#fbbf24\" transform=\"rotate(-18 24.1 16.0)\"/><ellipse cx=\"21.8\" cy=\"23.2\" rx=\"5.5\" ry=\"4.1\" fill=\"#fbbf24\" transform=\"rotate(54 21.8 23.2)\"/><ellipse cx=\"14.2\" cy=\"23.2\" rx=\"5.5\" ry=\"4.1\" fill=\"#fbbf24\" transform=\"rotate(126 14.2 23.2)\"/><ellipse cx=\"11.9\" cy=\"16.0\" rx=\"5.5\" ry=\"4.1\" fill=\"#fbbf24\" transform=\"rotate(198 11.9 16.0)\"/><circle cx=\"18.0\" cy=\"18.0\" r=\"2.8\" fill=\"#dc2626\"/></svg>";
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
var flapSeq=0;
function flapSvg(n){
var bg=P+'fb'+n,au=P+'fa'+n,pt=P+'fp'+n;
return '<svg viewBox="0 0 320 132" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">'+
'<defs>'+
'<linearGradient id="'+bg+'" x1="0" y1="0" x2="0" y2="1">'+
'<stop offset="0" stop-color="#c81622"/>'+
'<stop offset="0.62" stop-color="#a50f1b"/>'+
'<stop offset="1" stop-color="#7c0914"/>'+
'</linearGradient>'+
'<linearGradient id="'+au+'" x1="0" y1="0" x2="1" y2="0">'+
'<stop offset="0" stop-color="#d4951e"/>'+
'<stop offset="0.5" stop-color="#fef08a"/>'+
'<stop offset="1" stop-color="#d4951e"/>'+
'</linearGradient>'+
'<pattern id="'+pt+'" width="32" height="32" patternUnits="userSpaceOnUse">'+
'<path d="M0,16 Q8,8 16,16 T32,16 M16,0 Q24,8 16,16 T16,32" fill="none" stroke="#fde047" stroke-width="0.85" opacity="0.24"/>'+
'<circle cx="16" cy="16" r="2" fill="none" stroke="#fde047" stroke-width="0.7" opacity="0.24"/>'+
'</pattern>'+
'</defs>'+
'<path d="M0,0 L320,0 L320,56 Q160,128 0,56 Z" fill="#6b0a12" opacity="0.2" transform="translate(0,4)"/>'+
'<path d="M0,0 L320,0 L320,52 Q160,124 0,52 Z" fill="url(#'+bg+')"/>'+
'<path d="M0,0 L320,0 L320,52 Q160,124 0,52 Z" fill="url(#'+pt+')"/>'+
'<path d="M0,45 Q160,115 320,45" fill="none" stroke="#fde047" stroke-width="1" opacity="0.55"/>'+
'<path d="M0,52 Q160,124 320,52" fill="none" stroke="url(#'+au+')" stroke-width="2.8"/>'+
'<path d="M18,22 Q28,14 38,22 Q45,27 54,21 M16,31 Q26,26 36,32" fill="none" stroke="#fde047" stroke-width="1.4" stroke-linecap="round" opacity="0.68"/>'+
'<path d="M302,22 Q292,14 282,22 Q275,27 266,21 M304,31 Q294,26 284,32" fill="none" stroke="#fde047" stroke-width="1.4" stroke-linecap="round" opacity="0.68"/>'+
'</svg>';
}
function decCards(){
if(dead||!H.classList.contains(P))return;
document.querySelectorAll('#grid > article').forEach(function(card){
if(card.dataset[P])return;
card.dataset[P]='1';
var f=el('div',P+'-flap',flapSvg(++flapSeq));
card.insertBefore(f,card.firstChild);
});
}
decCards();
var gEl=document.getElementById('grid');
if(gEl&&typeof MutationObserver!=='undefined'){
var moG=new MutationObserver(decCards);
moG.observe(gEl,{childList:true});
onClean(function(){moG.disconnect()});
}
})();
