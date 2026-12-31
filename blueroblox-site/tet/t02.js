(function(){
var H=document.documentElement,P='tt02';
if(H.classList.contains(P))return;
H.classList.add(P);
var IMG='/tet/img/ny/',VER='?v=11';
var cleans=[],dead=false;
function onClean(fn){cleans.push(fn)}
function cleanup(){
if(dead)return;dead=true;
for(var i=0;i<cleans.length;i++){try{cleans[i]()}catch(e){}}
cleans.length=0;
}
function el(tag,cls,html,pub){
var n=document.createElement(tag);
if(cls)n.className=cls;
if(html!==undefined&&html!==null)n.innerHTML=html;
if(!pub)n.setAttribute('aria-hidden','true');
return n;
}
function imgEl(cls,file,alt,lazy,w,h,pub){
var im=document.createElement('img');
if(cls)im.className=cls;
im.src=IMG+file+VER;
im.alt=alt||'';
im.decoding='async';
im.draggable=false;
im.setAttribute('draggable','false');
if(lazy)im.loading='lazy';
if(w)im.width=w;
if(h)im.height=h;
if(!pub)im.setAttribute('aria-hidden','true');
return im;
}
function txt(vi,en){return typeof L==='function'?L(vi,en):vi}
function pad2(n){return n<10?'0'+n:''+n}
function isCalm(){return H.classList.contains('lite')||H.classList.contains('tet-calm')}
var win=document.querySelector('.m3h-win');
var layer=null,hny=null,hnyT=null,dropEl=null,ballEl=null;
var hHand=null,mHand=null,sHand=null;
var M={w:524,h:446,bt:128,bb:128,sl:94,sr:94,mob:false};
var onResize=null,worldEl=null;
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
if(dropEl&&ballEl){
var tv=Math.max(24,Math.round(dropEl.offsetHeight-ballEl.offsetHeight));
layer.style.setProperty('--tv',tv+'px');
}
syncGreetMode();
}
var flashTm=0;
function triggerHnyFlash(){
if(!hny||isCalm())return;
clearTimeout(flashTm);
hny.classList.add(P+'-flash');
flashTm=setTimeout(function(){flashTm=0;if(hny)hny.classList.remove(P+'-flash')},300);
}
onClean(function(){clearTimeout(flashTm)});
var GREETS=[
['HAPPY NEW YEAR','en'],
['CHÚC MỪNG NĂM MỚI','vi'],
['BONNE ANNÉE','fr'],
['¡FELIZ AÑO NUEVO!','es'],
['あけましておめでとう','ja'],
['FROHES NEUES JAHR','de'],
['FELIZ ANO NOVO','pt'],
['새해 복 많이 받으세요','ko'],
['BUON ANNO','it'],
['С НОВЫМ ГОДОМ','ru'],
['GODT NYTÅR','da'],
['新年快乐','zh']
];
var gIdx=0,greetTm=0,greetSwapTm=0,inLive60=false;
function clearGreetTimers(){
if(greetTm){clearTimeout(greetTm);greetTm=0}
if(greetSwapTm){clearTimeout(greetSwapTm);greetSwapTm=0}
}
onClean(clearGreetTimers);
function setHnyText(str,lang){
if(!hnyT)return;
if(hnyT.textContent!==str)hnyT.textContent=str;
if(lang&&hnyT.getAttribute('lang')!==lang)hnyT.setAttribute('lang',lang);
}
function scheduleGreet(){
clearGreetTimers();
if(dead||!hnyT||!H.classList.contains(P)||document.hidden||M.mob||isCalm()||inLive60)return;
greetTm=setTimeout(function(){
greetTm=0;
if(dead||!hnyT||!H.classList.contains(P)){cleanup();return}
if(document.hidden||M.mob||isCalm()||inLive60)return;
hnyT.classList.add(P+'-out');
greetSwapTm=setTimeout(function(){
greetSwapTm=0;
if(hnyT)hnyT.classList.remove(P+'-out');
if(dead||!hnyT||!H.classList.contains(P)||inLive60)return;
if(M.mob||isCalm()){gIdx=0;setHnyText(GREETS[0][0],GREETS[0][1]);return}
gIdx=(gIdx+1)%GREETS.length;
setHnyText(GREETS[gIdx][0],GREETS[gIdx][1]);
scheduleGreet();
},260);
},2540);
}
function syncGreetMode(){
if(!hnyT||inLive60)return;
if(M.mob||isCalm()){
clearGreetTimers();
hnyT.classList.remove(P+'-out');
gIdx=0;
setHnyText(GREETS[0][0],GREETS[0][1]);
}else if(!greetTm&&!greetSwapTm&&!document.hidden){
scheduleGreet();
}
}
function clockSvg(){
var ticks='';
for(var i=0;i<12;i++){
var maj=i%3===0;
ticks+='<line x1="50" y1="'+(maj?14:15)+'" x2="50" y2="'+(maj?23:20)+'" stroke="#ffe9ad" stroke-width="'+(maj?3.6:2)+'" stroke-linecap="round" transform="rotate('+(i*30)+',50,50)"/>';
}
return '<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">'+
'<defs><linearGradient id="tt02g-rim" x1="0" y1="0" x2="1" y2="1">'+
'<stop offset="0" stop-color="#fff1bf"/>'+
'<stop offset="0.5" stop-color="#e9c46a"/>'+
'<stop offset="1" stop-color="#b57a14"/>'+
'</linearGradient></defs>'+
'<circle cx="50" cy="50" r="44" fill="#0b1238" stroke="url(#tt02g-rim)" stroke-width="11"/>'+
ticks+
'<line class="tt02-hh" x1="50" y1="50" x2="50" y2="28" stroke="#fff6d6" stroke-width="5.2" stroke-linecap="round"/>'+
'<line class="tt02-mh" x1="50" y1="50" x2="50" y2="19" stroke="#fff6d6" stroke-width="3.6" stroke-linecap="round"/>'+
'<line class="tt02-sh" x1="50" y1="57" x2="50" y2="16" stroke="#ff5c8a" stroke-width="1.8" stroke-linecap="round"/>'+
'<circle cx="50" cy="50" r="4.2" fill="#e9c46a" stroke="#fff1bf" stroke-width="1"/>'+
'</svg>';
}
function buildHny(){
var d=el('div',P+'-hny');
hnyT=el('span',P+'-hny-t');
hnyT.setAttribute('lang','en');
hnyT.textContent=GREETS[0][0];
var y=el('b',P+'-hny-y',
'<span class="'+P+'-d '+P+'-d0" data-c="2" aria-hidden="true">2</span>'+
'<span class="'+P+'-clk" aria-hidden="true">'+clockSvg()+'</span>'+
'<span class="'+P+'-d '+P+'-d2" data-c="2" aria-hidden="true">2</span>'+
'<span class="'+P+'-d '+P+'-d3" data-c="7" aria-hidden="true">7</span>');
d.appendChild(hnyT);
d.appendChild(y);
hHand=y.querySelector('.tt02-hh');
mHand=y.querySelector('.tt02-mh');
sHand=y.querySelector('.tt02-sh');
return d;
}
var cv=null,ctx=null,rafId=0,vis=true,lastT=0,CW=524,CH=446,DPR=1,tElap=0,fxTop=false,syncCanvas=null;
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
function tt02Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt02Tick);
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
if(!vis||document.hidden){stopRaf();return}
if(!rafId){
lastT=performance.now();
rafId=requestAnimationFrame(tt02Tick);
}
}
syncCanvas=syncRun;
if(typeof IntersectionObserver!=='undefined'){
var io=new IntersectionObserver(function(es){
vis=!!(es[0]&&es[0].isIntersecting);
if(!vis)stopRaf();else syncRun();
});
io.observe(win);
onClean(function(){io.disconnect()});
}
onClean(stopRaf);
syncRun();
}
function makeFireworks(cfg){
var shells=[],parts=[],flashes=[],nextT=cfg.firstDelay!==undefined?cfg.firstDelay:0.25;
var firstDone=false,secondDone=false,finT=8.5,finQ=[],finGap=0,idx=0;
var styles=cfg.styles||['peony','ring','willow'];
var pals=cfg.pals||[['#ffd75e','#fff6c9'],['#4cc9f0','#ffffff']];
function topCol(hex){
var n=parseInt(hex.slice(1),16),r=n>>16&255,g=n>>8&255,b=n&255,mx=Math.max(r,g,b),mn=Math.min(r,g,b);
if(mx-mn<24)return '#ffb300';
var f=function(v){return Math.round(mx*0.96-(mx-v)/(mx-mn)*mx*0.92)};
return 'rgb('+f(r)+','+f(g)+','+f(b)+')';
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
var ty=fxTop?h*(0.40+Math.random()*0.26):(opts.ty!==undefined?opts.ty:h*(0.11+Math.random()*0.29));
var dur=opts.dur||(0.75+Math.random()*0.30);
var st=opts.style||styles[(idx++)%styles.length];
var pal=opts.pal||pals[idx%pals.length];
shells.push({sx:x,sy:h+4,tx:x+(Math.random()-0.5)*16,ty:ty,t:0,dur:dur,st:st,pal:pal,trail:[],first:!!opts.first});
}
function explode(sh,w,h,mob){
var cap=mob?110:220;
var n=mob?((fxTop?24:18)+Math.floor(Math.random()*9)):(36+Math.floor(Math.random()*17));
if(parts.length+n>cap)n=Math.max(8,cap-parts.length);
var rad=Math.min(w,h)*(0.18+Math.random()*0.10);
var pal=sh.pal,st=sh.st,lifeBase=st==='willow'?1.95:(1.25+Math.random()*0.4);
flashes.push({x:sh.tx,y:sh.ty,r:rad*(fxTop?0.42:0.58),t:0,dur:0.16,c:fxTop?topCol(pal[0]):pal[0],top:fxTop});
if(sh.first)triggerHnyFlash();
if(cfg.onBurst)cfg.onBurst(sh.tx,sh.ty,pal[0]);
for(var i=0;i<n;i++){
var vx,vy,a,spd,col=pal[i%pal.length],trLen=st==='willow'?10:(st==='chrys'?7:5);
if(st==='ring'){
a=(i/n)*6.2832;spd=rad*2.15;
vx=Math.cos(a)*spd;vy=Math.sin(a)*spd;
}else{
a=(i/n)*6.2832+(Math.random()-0.5)*0.22;
spd=rad*(st==='peony'?(1.35+Math.random()*1.15):(1.15+Math.random()*1.3));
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
if(fxTop){
c.globalCompositeOperation='source-over';c.fillStyle=cfg.under||'#0b1238';
for(var i=0;i<parts.length;i++){
var p=parts[i],u=p.t/p.life;if(u>=1)continue;
c.globalAlpha=Math.pow(1-u,1.5)*0.4*Math.min(1,p.t/0.14);
c.beginPath();c.arc(p.x,p.y,p.sz*1.4,0,6.2832);c.fill();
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
c.beginPath();c.arc(tr[j][0],tr[j][1],r,0,6.2832);c.fill();
}
}
for(var i=0;i<parts.length;i++){
var p=parts[i],u=p.t/p.life;if(u>=1)continue;
var al=Math.pow(1-u,1.5);
if(u>0.75)al*=0.45+0.55*Math.abs(Math.sin(p.t*28+p.tw));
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
if(cfg.reflect&&!mob&&M.bb>20){
var wy=h-M.bb*0.21;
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
var b1=[w*0.24,Math.max(24,h*0.26),pals[0]];
var b2=[w*0.79,Math.max(26,h*0.28),pals[1%pals.length]];
c.save();
c.globalCompositeOperation='lighter';
[b1,b2].forEach(function(b){
var bx=b[0],by=b[1],pl=b[2],n=mob?18:30;
for(var i=0;i<n;i++){
var a=(i/n)*6.2832,dx=Math.cos(a)*r,dy=Math.sin(a)*r;
c.strokeStyle=pl[i%pl.length];c.globalAlpha=0.5;c.lineWidth=1.5;
c.beginPath();c.moveTo(bx+dx*0.35,by+dy*0.35);c.lineTo(bx+dx,by+dy);c.stroke();
c.globalAlpha=0.92;c.fillStyle=pl[i%pl.length];
c.beginPath();c.arc(bx+dx,by+dy,2.1,0,6.2832);c.fill();
}
});
c.restore();
}
return {step:step,drawStatic:drawStatic};
}
if(win){
layer=el('div',P+'-layer');
win.appendChild(layer);
var sky=el('div',P+'-sky');
sky.appendChild(imgEl(P+'-sky-d','sky.svg'));
sky.appendChild(imgEl(P+'-sky-m','sky-m.svg'));
layer.appendChild(sky);
layer.appendChild(imgEl(P+'-wire '+P+'-wire-l','wire-l.svg'));
layer.appendChild(imgEl(P+'-wire '+P+'-wire-r','wire-r.svg'));
dropEl=el('div',P+'-drop');
dropEl.appendChild(el('i',P+'-pole'));
ballEl=imgEl(P+'-ball','ball-s.svg');
ballEl.onload=measure;
dropEl.appendChild(ballEl);
layer.appendChild(dropEl);
var cheer=el('div',P+'-cheer');
cheer.appendChild(imgEl('','cheers.svg'));
for(var bi=0;bi<4;bi++)cheer.appendChild(el('i',P+'-bub'));
layer.appendChild(cheer);
hny=buildHny();
layer.appendChild(hny);
measure();
var fw=makeFireworks({
firstStyle:'chrys',
styles:['chrys','ring','peony','willow'],
pals:[['#ffd75e','#fff6c9'],['#4cc9f0','#ffffff'],['#ff5c8a','#ffd3e2'],['#b388ff','#ffe9a8'],['#7bf1a8','#ffffff']],
reflect:true,
under:'#0b1238'
});
initCanvas(fw.step,fw.drawStatic,true);
if(typeof ResizeObserver!=='undefined'){
var ro=new ResizeObserver(function(){
if(!layer.isConnected){cleanup();return}
measure();
if(typeof onResize==='function')onResize();
tt02Side();
});
ro.observe(win);
var lg0=document.querySelector('.m3h-logo .cbl-in');
if(lg0)ro.observe(lg0);
if(dropEl)ro.observe(dropEl);
onClean(function(){ro.disconnect()});
}
}
var CITIES=[
['syd',11,'Sydney · Úc','Sydney · Australia','Happy New Year!','en','Pháo hoa rực trên Cầu Cảng và Nhà hát Con Sò.','Fireworks light up the Harbour Bridge and the Opera House.'],
['tyo',9,'Tokyo · Nhật Bản','Tokyo · Japan','あけましておめでとう','ja','Chuông chùa điểm 108 tiếng, cả nhà ăn mì soba giao thừa.','Temple bells ring 108 times and families share soba noodles.'],
['vnm',7,'Việt Nam','Vietnam','Chúc mừng năm mới!','vi','Đếm ngược ở phố đi bộ Hồ Gươm, Nguyễn Huệ rồi cùng ngắm pháo hoa.','Countdown on the walking streets of Hanoi and Saigon, then fireworks.'],
['dxb',4,'Dubai · UAE','Dubai · UAE','سنة جديدة سعيدة','ar','Toà tháp Burj Khalifa hoá màn ánh sáng và pháo hoa khổng lồ.','Burj Khalifa turns into a giant light and firework show.'],
['ath',2,'Athens · Hy Lạp','Athens · Greece','Καλή χρονιά!','el','Cắt bánh vasilopita, ai trúng đồng xu là may mắn cả năm.','Cut the vasilopita cake: find the coin and be lucky all year.'],
['par',1,'Paris · Pháp','Paris · France','Bonne année !','fr','Tiệc Réveillon, nâng ly sâm-panh đúng nửa đêm.','Réveillon dinner and a champagne toast at midnight.'],
['mad',1,'Madrid · Tây Ban Nha','Madrid · Spain','¡Feliz Año Nuevo!','es','Ăn 12 quả nho theo 12 tiếng chuông, mỗi quả một điều may.','Eat 12 grapes with the 12 chimes, one lucky wish each.'],
['cph',1,'Copenhagen · Đan Mạch','Copenhagen · Denmark','Godt nytår!','da','Đập đĩa trước cửa nhà bạn bè để chúc nhau may mắn.',"Smash plates on friends' doorsteps to wish them luck."],
['lon',0,'London · Anh','London · UK','Happy New Year!','en','Big Ben điểm 12 tiếng, nắm tay nhau hát Auld Lang Syne.','Big Ben strikes twelve and everyone sings Auld Lang Syne.'],
['rio',-3,'Rio de Janeiro · Brazil','Rio de Janeiro · Brazil','Feliz Ano Novo!','pt','Mặc đồ trắng ra biển, nhảy qua 7 con sóng và ước.','Dress in white, jump seven waves and make wishes.'],
['nyc',-5,'New York · Mỹ','New York · USA','Happy New Year!','en','Quả cầu pha lê hạ xuống Quảng trường Thời Đại: 10, 9, 8… 1!','The crystal ball drops in Times Square: ten… one!'],
['all',null,'Khắp thế giới','All over the world','Cheers!','en','Viết mục tiêu năm mới và ôm nhau lúc nửa đêm.','Write resolutions and hug someone at midnight.']
];
var GLOBE_SVG='<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4.5" ry="9.5"/><path d="M2.8 12h18.4M4.5 7.5h15M4.5 16.5h15"/></svg>';
var wtB=null,wtSm=null,wcdEl=null,wrEl=null,btnPrev=null,btnNext=null,wbtn=null;
var wCards=[],worldMin=false,lastWcd='';
function tt02Side(){
if(!worldEl||!worldEl.isConnected)return;
var r=worldEl.getBoundingClientRect();
if(!r.width)return;
var iw=window.innerWidth||H.clientWidth||0;
var nav=iw>=1280?document.querySelector('header.top nav'):null;
var navR=nav?nav.getBoundingClientRect().right+14:0;
var free=Math.min(r.left+38-navR,iw-r.right+38);
if(free>=150){
worldEl.classList.add(P+'-wide');
worldEl.style.setProperty('--sw',Math.round(Math.min(220,free-26))+'px');
}else{
worldEl.classList.remove(P+'-wide');
worldEl.style.removeProperty('--sw');
}
}
function paintWorldLang(){
if(!worldEl)return;
var title=txt('Thế giới đón năm mới 2027','The world rings in 2027');
worldEl.setAttribute('aria-label',title);
if(wtB.textContent!==title)wtB.textContent=title;
var sub=txt('Giao thừa và phong tục khắp nơi, giờ tính theo máy của bạn','Midnight and customs around the world, shown in your local time');
if(wtSm.textContent!==sub)wtSm.textContent=sub;
btnPrev.setAttribute('aria-label',txt('Xem nơi trước','Previous places'));
btnNext.setAttribute('aria-label',txt('Xem nơi tiếp','Next places'));
var bt=worldMin?txt('Mở ra','Show'):txt('Thu gọn','Hide');
if(wbtn.textContent!==bt)wbtn.textContent=bt;
for(var i=0;i<wCards.length;i++){
var it=wCards[i],c=it.c,nm=txt(c[2],c[3]),cp=txt(c[6],c[7]);
if(it.im.alt!==nm)it.im.alt=nm;
if(it.wn.textContent!==nm)it.wn.textContent=nm;
if(it.wp.textContent!==cp)it.wp.textContent=cp;
}
}
function buildWorld(){
var hero=document.querySelector('section.hero.m3h');
if(!hero||!hero.parentNode)return;
try{worldMin=localStorage.getItem('cb_tt02_world')==='0'}catch(e){worldMin=false}
worldEl=el('section',P+'-world wrap'+(worldMin?' '+P+'-min':''),null,true);
worldEl.appendChild(imgEl(P+'-side '+P+'-side-l','bal-l.svg','',true));
worldEl.appendChild(imgEl(P+'-side '+P+'-side-r','bal-r.svg','',true));
var box=el('div',P+'-wbox',null,true);
var wh=el('div',P+'-wh',null,true);
wh.appendChild(el('span',P+'-wic',GLOBE_SVG,true));
var wt=el('div',P+'-wt',null,true);
wtB=el('b','',null,true);
wtSm=el('small','',null,true);
wt.appendChild(wtB);wt.appendChild(wtSm);
wh.appendChild(wt);
wcdEl=el('span',P+'-wcd',null,true);
wh.appendChild(wcdEl);
var nav=el('span',P+'-wnav',null,true);
btnPrev=el('button','',null,true);btnPrev.type='button';btnPrev.setAttribute('data-d','-1');btnPrev.textContent='‹';
btnNext=el('button','',null,true);btnNext.type='button';btnNext.setAttribute('data-d','1');btnNext.textContent='›';
function scrollCards(dir){
if(!wrEl||!wCards.length)return;
var step=wCards.length>1?(wCards[1].el.offsetLeft-wCards[0].el.offsetLeft):0;
if(!step||step<40)step=(wCards[0].el.offsetWidth||208)+12;
var dx=dir*step*3;
if(wrEl.scrollBy)wrEl.scrollBy({left:dx,behavior:isCalm()?'auto':'smooth'});
else wrEl.scrollLeft+=dx;
}
btnPrev.onclick=function(){scrollCards(-1)};
btnNext.onclick=function(){scrollCards(1)};
nav.appendChild(btnPrev);nav.appendChild(btnNext);
wh.appendChild(nav);
wbtn=el('button',P+'-wbtn',null,true);
wbtn.type='button';
wbtn.setAttribute('aria-expanded',worldMin?'false':'true');
wbtn.onclick=function(){
worldMin=!worldMin;
worldEl.classList.toggle(P+'-min',worldMin);
wbtn.setAttribute('aria-expanded',worldMin?'false':'true');
wbtn.textContent=worldMin?txt('Mở ra','Show'):txt('Thu gọn','Hide');
try{localStorage.setItem('cb_tt02_world',worldMin?'0':'1')}catch(e){}
};
wh.appendChild(wbtn);
box.appendChild(wh);
wrEl=el('div',P+'-wr',null,true);
wrEl.setAttribute('role','list');
for(var i=0;i<CITIES.length;i++){
var c=CITIES[i];
var art=el('article',P+'-wc',null,true);
art.setAttribute('role','listitem');
art.setAttribute('data-k',c[0]);
var wi=el('div',P+'-wi',null,true);
var im=imgEl('','c-'+c[0]+'.svg',txt(c[2],c[3]),true,208,108,true);
var wg=el('em',P+'-wg',null,true);
wg.setAttribute('lang',c[5]);
wg.textContent=c[4];
wi.appendChild(im);wi.appendChild(wg);
var wn=el('b',P+'-wn',null,true);
var wp=el('p',P+'-wp',null,true);
var ws=el('span',P+'-ws',null,true);
art.appendChild(wi);art.appendChild(wn);art.appendChild(wp);art.appendChild(ws);
wrEl.appendChild(art);
wCards.push({c:c,el:art,im:im,wn:wn,wp:wp,ws:ws,st:-1,tx:''});
}
box.appendChild(wrEl);
worldEl.appendChild(box);
hero.parentNode.insertBefore(worldEl,hero.nextSibling);
paintWorldLang();
tt02Side();
}
buildWorld();
var prevDiff=null;
function syncTime(){
var nowMs=Date.now(),now=new Date(nowMs);
var targetMs=new Date(2027,0,1,0,0,0).getTime();
var diff=targetMs-nowMs;
if(hHand&&mHand&&sHand){
var sc=now.getSeconds(),mn=now.getMinutes(),hr=now.getHours()%12;
hHand.setAttribute('transform','rotate('+(hr*30+mn*0.5+sc/120).toFixed(2)+',50,50)');
mHand.setAttribute('transform','rotate('+(mn*6+sc*0.1).toFixed(1)+',50,50)');
sHand.setAttribute('transform','rotate('+(sc*6)+',50,50)');
}
if(prevDiff!==null&&prevDiff>0&&diff<=0&&-diff<=5000){
if(window.tetMidnight)window.tetMidnight();
triggerHnyFlash();
}
prevDiff=diff;
var remSec=diff>0?Math.ceil(diff/1000):0;
if(hny)hny.classList.toggle(P+'-ten',remSec>=1&&remSec<=10);
if(dropEl){
if(remSec>60){
dropEl.classList.remove(P+'-live');
dropEl.classList.remove(P+'-done');
dropEl.style.removeProperty('--p');
if(inLive60){
inLive60=false;
if(M.mob||isCalm())gIdx=0;
setHnyText(GREETS[gIdx][0],GREETS[gIdx][1]);
syncGreetMode();
}
}else if(remSec>=1){
dropEl.classList.add(P+'-live');
dropEl.classList.remove(P+'-done');
dropEl.style.setProperty('--p',((60-remSec)/60).toFixed(4));
if(!inLive60){inLive60=true;clearGreetTimers();if(hnyT)hnyT.classList.remove(P+'-out')}
var cdTxt=remSec<=10?String(remSec):('⏳ '+Math.floor(remSec/60)+':'+pad2(remSec%60));
setHnyText(cdTxt);
}else{
dropEl.classList.remove(P+'-live');
dropEl.classList.add(P+'-done');
dropEl.style.removeProperty('--p');
if(inLive60){
inLive60=false;
if(M.mob||isCalm())gIdx=0;
setHnyText(GREETS[gIdx][0],GREETS[gIdx][1]);
syncGreetMode();
}
}
}
if(wcdEl){
var wcdHtml;
if(diff>0){
var d0=Math.floor(remSec/86400),h0=Math.floor((remSec%86400)/3600),m0=Math.floor((remSec%3600)/60),s0=remSec%60;
var hms=pad2(h0)+':'+pad2(m0)+':'+pad2(s0);
if(d0>0)wcdHtml=txt('⏳ Còn <b>'+d0+' ngày '+hms+'</b> nữa là 2027','⏳ <b>'+d0+'d '+hms+'</b> to 2027');
else wcdHtml=txt('⏳ Còn <b>'+hms+'</b> nữa là 2027','⏳ <b>'+hms+'</b> to 2027');
}else if(now.getFullYear()===2027){
var jan1=new Date(2027,0,1),td0=new Date(2027,now.getMonth(),now.getDate());
var dayN=Math.round((td0-jan1)/86400000)+1;
wcdHtml=txt('🎉 Hôm nay là ngày thứ <b>'+dayN+'</b> của năm 2027','🎉 Day <b>'+dayN+'</b> of 2027');
}else{
wcdHtml=txt('🎉 Chúc mừng năm mới','🎉 Happy New Year');
}
if(wcdHtml!==lastWcd){lastWcd=wcdHtml;wcdEl.innerHTML=wcdHtml}
}
if(wCards.length){
var utc27=Date.UTC(2027,0,1),minF=Infinity;
for(var i=0;i<wCards.length;i++){
var of=wCards[i].c[1];
if(of===null)continue;
var dm=utc27-of*3600000-nowMs;
if(dm>0&&dm<minF)minF=dm;
}
var ny=now.getFullYear(),nm0=now.getMonth(),nd=now.getDate();
for(var i=0;i<wCards.length;i++){
var it=wCards[i],of=it.c[1],st=0,tx;
if(of===null){
tx=txt('🌍 Mọi múi giờ','🌍 Every time zone');
}else{
var cm=utc27-of*3600000,dm=cm-nowMs;
if(dm<=0){
st=1;
tx=txt('✓ Đã sang 2027','✓ Already in 2027');
}else if(dm===minF){
st=2;
var rs=Math.ceil(dm/1000);
if(rs>=86400){
var ds=Math.floor(rs/86400);
tx=txt('⏳ Còn '+ds+' ngày','⏳ In '+ds+(ds===1?' day':' days'));
}else{
var rh=Math.floor(rs/3600),rm=Math.floor((rs%3600)/60),rse=rs%60;
var rhms=pad2(rh)+':'+pad2(rm)+':'+pad2(rse);
tx=txt('⏳ Còn '+rhms,'⏳ In '+rhms);
}
}else{
var cd=new Date(cm),hhmm=pad2(cd.getHours())+':'+pad2(cd.getMinutes());
if(cd.getFullYear()===ny&&cd.getMonth()===nm0&&cd.getDate()===nd){
tx='🕛 '+hhmm+' '+txt('hôm nay','today');
}else{
tx='🕛 '+hhmm+' · '+cd.getDate()+'/'+(cd.getMonth()+1);
}
}
}
if(it.st!==st){
it.st=st;
it.el.classList.toggle(P+'-past',st===1);
it.el.classList.toggle(P+'-next',st===2);
}
if(it.tx!==tx){it.tx=tx;it.ws.textContent=tx}
}
}
}
function tt02Sec(){
if(dead||!H.classList.contains(P)||(layer&&!layer.isConnected)||(worldEl&&!worldEl.isConnected)){cleanup();return}
if(document.hidden)return;
syncTime();
}
syncTime();
if(wrEl&&wCards.length){
var firstNext=null;
for(var wi0=0;wi0<wCards.length;wi0++){
if(wCards[wi0].st===2){firstNext=wCards[wi0].el;break}
}
if(firstNext){
var padL=parseFloat(getComputedStyle(wrEl).paddingLeft)||0;
wrEl.scrollLeft=Math.max(0,Math.round(firstNext.getBoundingClientRect().left-wrEl.getBoundingClientRect().left+wrEl.scrollLeft-padL));
}else{
wrEl.scrollLeft=0;
}
}
var secIv=setInterval(tt02Sec,1000);
onClean(function(){clearInterval(secIv)});
var onWinR=function(){
if(dead||!H.classList.contains(P)||(layer&&!layer.isConnected)){cleanup();return}
if(win){measure();if(typeof onResize==='function')onResize()}
tt02Side();
};
window.addEventListener('resize',onWinR);
onClean(function(){window.removeEventListener('resize',onWinR)});
var onVis=function(){
if(dead||!H.classList.contains(P)){cleanup();return}
if(syncCanvas)syncCanvas();
if(document.hidden){
clearGreetTimers();
if(hnyT)hnyT.classList.remove(P+'-out');
}else{
syncGreetMode();
tt02Sec();
}
};
document.addEventListener('visibilitychange',onVis);
onClean(function(){document.removeEventListener('visibilitychange',onVis)});
var onLang=function(){
if(dead||!H.classList.contains(P)){cleanup();return}
paintWorldLang();
syncTime();
};
document.addEventListener('br-lang',onLang);
onClean(function(){document.removeEventListener('br-lang',onLang)});
if(typeof MutationObserver!=='undefined'){
var moH=new MutationObserver(function(){
if(!H.classList.contains(P)||(cv&&!cv.isConnected)||(layer&&!layer.isConnected)){cleanup();return}
if(syncCanvas)syncCanvas();
syncGreetMode();
});
moH.observe(H,{attributes:true,attributeFilter:['class']});
onClean(function(){moH.disconnect()});
}
var MINI_SVG='<svg viewBox="0 0 36 36" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="tt02g-mrim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff1bf"/><stop offset="0.5" stop-color="#e9c46a"/><stop offset="1" stop-color="#b57a14"/></linearGradient></defs><circle cx="18" cy="18" r="15" fill="#0b1238" stroke="url(#tt02g-mrim)" stroke-width="3.2"/><path d="M18 6.5v2.4M18 27.1v2.4M6.5 18h2.4M27.1 18h2.4" stroke="#ffe9ad" stroke-width="1.6" stroke-linecap="round"/><line x1="18" y1="18" x2="18" y2="11" stroke="#ffe9ad" stroke-width="2.8" stroke-linecap="round"/><line x1="18" y1="18" x2="18" y2="8" stroke="#fff6d6" stroke-width="2" stroke-linecap="round"/><circle cx="18" cy="18" r="2.1" fill="#e9c46a"/></svg>';
var tIcon=el('span',P+'-title-ic',MINI_SVG);
function decTitle(){
if(dead||!H.classList.contains(P))return;
var ct=document.getElementById('cat-title');
if(ct&&tIcon.parentNode!==ct)ct.prepend(tIcon);
}
decTitle();
var ctEl=document.getElementById('cat-title');
if(ctEl&&typeof MutationObserver!=='undefined'){
var moT=new MutationObserver(decTitle);
moT.observe(ctEl,{childList:true});
onClean(function(){moT.disconnect()});
}
var ORN=['star','clock','ball'],YR4=['n2','n0','n2','n7'];
function decCards(){
if(dead||!H.classList.contains(P))return;
var cards=document.querySelectorAll('#grid > article');
var has4=cards.length>=4;
for(var i=0;i<cards.length;i++){
var c=cards[i];
if(c.dataset[P]!=='1')c.dataset[P]='1';
var o=has4?(i<4?YR4[i]:ORN[(i-4)%3]):ORN[i%3];
if(c.dataset[P+'o']!==o)c.dataset[P+'o']=o;
if(!c.querySelector('.'+P+'-flap'))c.insertBefore(el('div',P+'-flap'),c.firstChild);
}
}
decCards();
var gEl=document.getElementById('grid');
if(gEl&&typeof MutationObserver!=='undefined'){
var moG=new MutationObserver(decCards);
moG.observe(gEl,{childList:true});
onClean(function(){moG.disconnect()});
}
})();
