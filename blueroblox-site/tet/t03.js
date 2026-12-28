(function(){
var H=document.documentElement,P='tt03';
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
function tt03Tick(now){
rafId=0;
if(dead||!cv||!cv.isConnected||!H.classList.contains(P)){cleanup();return}
if(isCalm()){place();ctx.setTransform(DPR,0,0,DPR,0,0);staticFn(ctx,CW,CH,M);return}
if(!vis||document.hidden)return;
var dt=lastT?Math.min(0.05,Math.max(0,(now-lastT)/1000)):0.016;
lastT=now;tElap+=dt;
ctx.setTransform(DPR,0,0,DPR,0,0);
stepFn(ctx,CW,CH,dt,tElap,M);
if(!dead&&cv.isConnected&&H.classList.contains(P)&&!isCalm()&&vis&&!document.hidden){
rafId=requestAnimationFrame(tt03Tick);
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
rafId=requestAnimationFrame(tt03Tick);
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
c.save();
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
layer.appendChild(el('div',P+'-lake',"<svg class='tt03g-s' width='0' height='0' style='position:absolute' aria-hidden='true' xmlns='http://www.w3.org/2000/svg'><defs><pattern id='tt03g-bo' width='96' height='26' patternUnits='userSpaceOnUse'><path d='M4 26V13l6-5 6 5v13ZM26 26V10h10v16ZM50 26V14l7-6 7 6v12ZM74 26V12h9v14Z' fill='#0d2760'/><g fill='#fde68a' opacity='.8'><rect x='8' y='15' width='1.8' height='2.2'/><rect x='29' y='13' width='1.8' height='2.2'/><rect x='32.6' y='18' width='1.8' height='2.2'/><rect x='55' y='15' width='1.8' height='2.2'/><rect x='77' y='15' width='1.8' height='2.2'/></g><path d='M0 26V19q6-8 13-3 6-8 14-2 7-7 14 1 7-8 15-2 7-7 14 0 7-6 13-1 6-5 13 7V26Z' fill='#0a1f4d'/></pattern><g id='tt03g-den'><circle cx='-9' cy='-27' r='7.5' fill='#ffd75e' opacity='.16'/><circle cx='9' cy='-27' r='7.5' fill='#ffd75e' opacity='.16'/><path d='M0 0V-33M0-30q-6-5-9 0M0-30q6-5 9 0' fill='none' stroke='#4a6cc4' stroke-width='1.5' stroke-linecap='round'/><rect x='-2.4' y='-3' width='4.8' height='3' fill='#4a6cc4'/><circle cx='0' cy='-34' r='1.5' fill='#fde68a'/><circle cx='-9' cy='-27.4' r='2.4' fill='#fff3bf'/><circle cx='9' cy='-27.4' r='2.4' fill='#fff3bf'/></g><pattern id='tt03g-pho' width='173' height='46' patternUnits='userSpaceOnUse'><path d='M0 21Q43 21 86.5 8Q130 21 173 21' fill='none' stroke='#fde68a' stroke-width='1.8' stroke-linecap='round' stroke-dasharray='.1 6.55' opacity='.95'/><path d='M0 36H173' stroke='#2c4687' stroke-width='7' stroke-dasharray='1.4 10.957'/><path d='M0 32.6H173' stroke='#5b7fd6' stroke-width='1.1'/><use href='#tt03g-den' x='86.5' y='40'/><rect y='40' width='173' height='6' fill='#1b3474'/><path d='M0 40.4H173' stroke='#9cc7ff' stroke-width='.8' opacity='.6'/></pattern><g id='tt03g-thap'><g fill='#fde68a' opacity='.16'><rect x='-19' y='5' width='5' height='14' rx='2.5'/><rect x='-2.5' y='5' width='5' height='19' rx='2.5'/><rect x='14' y='5' width='5' height='14' rx='2.5'/></g><ellipse cx='0' cy='1' rx='43' ry='5.5' fill='#0c285e'/><path d='M-40 0q8-7 16-3 6-6 13-1M14-3q7-5 13 0 7-4 13 3' fill='none' stroke='#123a7a' stroke-width='3.4' stroke-linecap='round'/><rect x='-31' y='-6' width='62' height='5' fill='#16305f'/><g fill='#1e3a6e' stroke='#ffd75e' stroke-width='1'><rect x='-28' y='-27' width='56' height='21'/><rect x='-22' y='-45' width='44' height='16'/><rect x='-15' y='-58' width='30' height='11'/><rect x='-7' y='-66' width='14' height='6.5'/></g><g fill='#ffd75e'><rect x='-30.5' y='-29.5' width='61' height='2.6' rx='1'/><rect x='-24.5' y='-47.4' width='49' height='2.4' rx='1'/><rect x='-17.5' y='-60.3' width='35' height='2.3' rx='1'/><path d='M-13-65.5q7-1.5 9-6.5h8q2 5 9 6.5q-6.5-1.2-13-1.2t-13 1.2Z'/><rect x='-.6' y='-79' width='1.2' height='8'/></g><path d='M.6-79h7.5v5h-7.5Z' fill='#e11d48'/><path d='M4.35-78l.35 1.01 1.08.03-.86.64.31 1.03-.88-.61-.88.61.31-1.03-.86-.64 1.08-.03Z' fill='#ffd75e'/><g fill='#fde68a'><path d='M-21-6v-11q0-5 4-7 4 2 4 7v11ZM-4-6v-11q0-5 4-7 4 2 4 7v11ZM13-6v-11q0-5 4-7 4 2 4 7v11Z'/><path d='M-16-29.5v-8q0-3.6 3-5 3 1.4 3 5v8ZM-3-29.5v-8q0-3.6 3-5 3 1.4 3 5v8ZM10-29.5v-8q0-3.6 3-5 3 1.4 3 5v8Z'/><circle cx='0' cy='-52.5' r='3'/><rect x='-11' y='-55' width='2.6' height='5' rx='1.3'/><rect x='8.4' y='-55' width='2.6' height='5' rx='1.3'/><rect x='-1.6' y='-64.5' width='3.2' height='4' rx='1.6'/></g></g><g id='tt03g-ngoc'><ellipse cx='-28' cy='2' rx='52' ry='5.5' fill='#0c285e'/><path d='M-58 0v-9M-44 0v-12M-27 0v-10' stroke='#081a42' stroke-width='2'/><g fill='#0d2b63'><circle cx='-62' cy='-12' r='11'/><circle cx='-47' cy='-20' r='14'/><circle cx='-28' cy='-16' r='12'/><circle cx='-36' cy='-27' r='10'/></g><g fill='#113777'><circle cx='-55' cy='-22' r='8'/><circle cx='-40' cy='-31' r='7'/><circle cx='-22' cy='-23' r='7'/></g><g fill='#fb7185'><circle cx='-52' cy='-8' r='1.7'/><circle cx='-38' cy='-12' r='1.7'/><circle cx='-24' cy='-8' r='1.7'/></g><g fill='#1e3a6e' stroke='#ffd75e' stroke-width='.9'><rect x='-9' y='-15' width='18' height='15'/><rect x='-6' y='-27' width='12' height='9'/></g><g fill='#ffd75e'><path d='M-14-14.2q5.5-1.2 7-5.3h14q1.5 4.1 7 5.3q-7-1-14-1t-14 1Z'/><path d='M-10.5-26.3q4-1 5.3-4.7h10.4q1.3 3.7 5.3 4.7q-5.2-.8-10.5-.8t-10.5.8Z'/><rect x='-.5' y='-34.5' width='1' height='3.6'/></g><path d='M-3.4 0v-6.5q0-3.4 3.4-4.4 3.4 1 3.4 4.4V0Z' fill='#fde68a'/><circle cx='0' cy='-22.6' r='2.4' fill='#fde68a'/></g><g id='tt03g-cau' fill='none'><path d='M0 11Q59 32 118 11' stroke='#e11d48' stroke-width='3' opacity='.2'/><path d='M10-2V7M24-5.5V7M38-7.7V7M52-8.9V7M66-8.9V7M80-7.7V7M94-5.5V7M108-2V7' stroke='#9f1239' stroke-width='2.2'/><path d='M0 0Q59-20 118 0' stroke='#e11d48' stroke-width='4.6' stroke-linecap='round'/><path d='M1-4.6Q59-24.6 117-4.6' stroke='#e11d48' stroke-width='5' stroke-dasharray='1.1 3.5'/><path d='M0-7.6Q59-27.6 118-7.6' stroke='#fb7185' stroke-width='1.5' stroke-linecap='round'/></g><g id='tt03g-but'><path d='M-7 0q2-6 7-6t7 6Z' fill='#16305f'/><path d='M-3.2-5L-2.2-24h4.4L3.2-5Z' fill='#2a4687' stroke='#9cc7ff' stroke-width='.5'/><path d='M-2.2-24L0-31 2.2-24Z' fill='#ffd75e'/><path d='M-2.9-10h5.8M-2.7-15h5.4M-2.4-20h4.8' stroke='#9cc7ff' stroke-width='.5' opacity='.7'/></g><g id='tt03g-ng'><circle cx='0' cy='-11.6' r='1.7'/><path d='M-1.9-9.4h3.8l.7 5.6h-1.3l-.5 3.8h-1.7l-.5-3.8h-1.3Z'/></g><g id='tt03g-ao'><path d='M-1.6-9.2h3.2l1.6 9.2h-6.4Z' fill='#fb7185'/><circle cx='0' cy='-11' r='1.5' fill='#f8d9c0'/><path d='M-4-10.9L0-14.2 4-10.9Z' fill='#fde68a'/></g><g id='tt03g-be'><circle cx='0' cy='-7.2' r='1.3'/><path d='M-1.4-5.6h2.8l.5 3.4h-1l-.3 2.2h-1.2l-.3-2.2h-1Z'/><path d='M1.2-4.6L4-12' fill='none' stroke='#9cc7ff' stroke-width='.4'/><ellipse cx='4.4' cy='-14.6' rx='2.3' ry='2.8' fill='#fb7185'/></g><g id='tt03g-ganh'><circle cx='0' cy='-11' r='1.5'/><path d='M-1.7-9h3.4l.6 5.4h-1.2l-.4 3.6h-1.4l-.4-3.6h-1.2Z'/><path d='M-4-10.9L0-13.9 4-10.9Z' fill='#fde68a'/><path d='M-9-8.6Q0-10.6 9-8.6M-9-8.6v4.2M9-8.6v4.2' fill='none' stroke='#c9a36a' stroke-width='.6'/><path d='M-11.4-4.4h4.8l-.8 3h-3.2ZM6.6-4.4h4.8l-.8 3h-3.2Z' fill='#c9a36a'/></g></defs></svg><svg class='tt03g-d' viewBox='0 0 520 128' preserveAspectRatio='xMidYMax meet' xmlns='http://www.w3.org/2000/svg'><g transform='translate(0 26)'><rect x='-2000' width='4520' height='26' fill='url(#tt03g-bo)'/></g><rect x='-2000' y='52' width='4520' height='76' fill='#061438' opacity='.9'/><g stroke='#9cc7ff' stroke-width='1' opacity='.24' fill='none'><path d='M-2000 62H2520' stroke-dasharray='38 96'/><path d='M-1970 74H2520' stroke-dasharray='64 120'/><path d='M-1940 88H2520' stroke-dasharray='50 84'/></g><use href='#tt03g-thap' x='166' y='90'/><use href='#tt03g-cau' x='348' y='83'/><use href='#tt03g-ngoc' x='340' y='84'/><path d='M454 84q-10 2-14 9t-20 13H2520V84Z' fill='#0b1b4a'/><g fill='#0d2b63'><circle cx='484' cy='72' r='13'/><circle cx='505' cy='66' r='15'/><circle cx='527' cy='74' r='13'/></g><g fill='#113777'><circle cx='494' cy='62' r='8'/><circle cx='514' cy='58' r='8'/></g><use href='#tt03g-but' x='468' y='84'/><path d='M20 112V66' stroke='#081a42' stroke-width='3.4'/><g fill='#0d2b63'><circle cx='14' cy='56' r='17'/><circle cx='34' cy='48' r='15'/><circle cx='6' cy='40' r='13'/></g><g fill='#113777'><circle cx='24' cy='42' r='9'/><circle cx='40' cy='54' r='7'/></g><g transform='translate(0 66)'><rect x='-2000' width='4520' height='46' fill='url(#tt03g-pho)'/></g><rect x='-2000' y='112' width='4520' height='16' fill='#1b3474'/><path d='M-2000 119H2520' stroke='#9cc7ff' stroke-width='.8' opacity='.2' stroke-dasharray='22 3'/><g fill='#071236'><use href='#tt03g-ganh' x='122' y='123'/><use href='#tt03g-ng' x='210' y='122'/><use href='#tt03g-ng' x='215.6' y='122.6'/><use href='#tt03g-be' x='224' y='123'/><use href='#tt03g-ao' x='300' y='124'/><use href='#tt03g-ng' x='392' y='121.6'/><use href='#tt03g-ao' x='398' y='122.4'/></g></svg><svg class='tt03g-m' viewBox='0 0 520 64' preserveAspectRatio='xMidYMax meet' xmlns='http://www.w3.org/2000/svg'><g transform='translate(0 -4)'><rect x='-2000' width='4520' height='26' fill='url(#tt03g-bo)'/></g><rect x='-2000' y='22' width='4520' height='42' fill='#061438' opacity='.9'/><g stroke='#9cc7ff' stroke-width='1' opacity='.24' fill='none'><path d='M-2000 31H2520' stroke-dasharray='38 96'/><path d='M-1970 44H2520' stroke-dasharray='64 120'/></g><use href='#tt03g-thap' transform='translate(106 56) scale(.7)'/><use href='#tt03g-cau' transform='translate(318 51.4) scale(.7)'/><use href='#tt03g-ngoc' transform='translate(312 52) scale(.7)'/><path d='M398 52q-8 2-11 6t-12 6H2520V52Z' fill='#0b1b4a'/><g fill='#0d2b63'><circle cx='424' cy='44' r='9'/><circle cx='440' cy='40' r='10'/><circle cx='456' cy='45' r='9'/></g><use href='#tt03g-but' transform='translate(408 52) scale(.7)'/><rect x='-2000' y='59' width='4520' height='5' fill='#1b3474'/><path d='M-2000 59.4H2520' stroke='#9cc7ff' stroke-width='.8' opacity='.6'/></svg>"));
var fw=makeFireworks({firstStyle:'chrys',styles:['chrys','ring'],pals:[['#ffd75e','#38bdf8'],['#f472b6','#fef08a'],['#4ade80','#ffffff'],['#fb923c','#93c5fd']],reflect:true,under:'#0b1f5c'});
initCanvas(fw.step,fw.drawStatic,true);
}
if(layer){
hny=buildHny();
layer.appendChild(hny);
}
var MINI_SVG="<svg viewBox=\"0 0 36 36\" width=\"100%\" height=\"100%\" xmlns=\"http://www.w3.org/2000/svg\"><circle cx=\"18\" cy=\"18\" r=\"16\" fill=\"#0d1f5c\" stroke=\"#9cc7ff\" stroke-width=\"1.6\"/><path d=\"M9 27h18v2H9zm2-2h14l-1-5H12zm1-6h12l-2-4H14zm2-5h8l-4-6z\" fill=\"#fde047\"/><rect x=\"16\" y=\"21\" width=\"4\" height=\"4\" fill=\"#0d1f5c\"/></svg>";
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
