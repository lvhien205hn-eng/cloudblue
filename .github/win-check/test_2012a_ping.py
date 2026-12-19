# -*- coding: utf-8 -*-
"""20/12a · #3 — giảm ping: đường nhanh (~18 ms) không bị bỏ oan 30 phút / 6 giờ → khách khỏi bị đẩy sang đường vòng (~50 ms).
Chạy THẬT đoạn chọn đường của play.html (pathBad · directBad · buildCands · race) bằng node với WebSocket giả + đồng hồ giả.
Chạy: python .github/win-check/test_2012a_ping.py"""
import os, re, shutil, subprocess, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")
OK = FAIL = 0
def ck(n, c, e=""):
    global OK, FAIL
    if c: OK += 1; print("  ✓", n)
    else: FAIL += 1; print("  ✗", n, "→", str(e)[:400])
PLAY = rd("blueroblox-site", "play.html"); JAVA = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "StreamClient.java")
doan = PLAY[PLAY.index("const badKey = c =>"):PLAY.index("async function connect() {")]
hang = re.search(r"const RACE_GAP = .*", PLAY).group(0)
JS = r"""
let NOW=1e12,Q=[],ID=0; Date.now=()=>NOW;
globalThis.setTimeout=(f,ms)=>{Q.push({t:NOW+(ms||0),f,i:++ID});return ID}; globalThis.clearTimeout=i=>{Q=Q.filter(x=>x.i!==i)};
globalThis.setInterval=()=>0; globalThis.clearInterval=()=>{};
const chay=ms=>{const e=NOW+ms;for(;;){Q.sort((a,b)=>a.t-b.t);if(!Q.length||Q[0].t>e)break;const x=Q.shift();NOW=x.t;x.f()}NOW=e};
const LS={},lsGet=k=>k in LS?LS[k]:null,lsSet=(k,v)=>{LS[k]=String(v)};
const P={bad:{},ovlKind:"",helpOn:false,cands:[]},GEO={abroad:false},IS_WEBKIT=false,PREVIEW=false,TILE=false,CTL={on:false},diagLine=()=>{},document={visibilityState:"visible"};
const quiet=w=>{w.dong=1},cfAlt=()=>"";
const NET={};                                              // url → "mo" | "tu-choi" | "treo"
class WebSocket{constructor(u){this.url=u;this.readyState=0;const k=NET[u];if(k==="mo")setTimeout(()=>{if(!this.dong){this.readyState=1;this.onopen()}},60);else if(k==="tu-choi")setTimeout(()=>{if(!this.dong){this.readyState=3;this.onerror&&this.onerror();this.onclose&&this.onclose()}},30)}}
globalThis.WebSocket=WebSocket;
__HANG__
__DOAN__
const N="wss://nhanh/v2",V="wss://vong/v2",EP={stream:{wss:N,ws:V}};
const mo=(n,v)=>{NET[N]=n;NET[V]=v;let kq="khong-vao",t0=NOW;const c=P.cands=buildCands(EP);race(c,(x,w)=>{kq=x.direct?"NHANH":"vong";P.cx={c:x,direct:x.direct};if(x.direct)pathGood(x)},()=>{});chay(9000);return kq};
const moi=()=>{for(const k in LS)delete LS[k];P.bad={}};
const out={};
moi();out.thuong=mo("mo","mo");
moi();mo("tu-choi","tu-choi");out.ca_mang_rot=mo("mo","mo");
moi();mo("treo","treo");out.ca_mang_treo=mo("mo","mo");
moi();out.hong_rieng=mo("tu-choi","mo");out.ngay_sau=mo("mo","mo");chay(121000);out.sau_2_phut=mo("mo","mo");
moi();mo("tu-choi","mo");chay(121000);mo("tu-choi","mo");chay(300000);out.hong_2_lan_5p=mo("mo","mo");chay(1800000);out.hong_2_lan_30p=mo("mo","mo");
moi();mo("treo","mo");chay(121000);out.treo_rieng_2p=mo("mo","mo");
moi();mo("tu-choi","mo");NET[N]="mo";fastProbe(P.cx);chay(13000);out.tu_do_lai=mo("mo","mo");
moi();mo("tu-choi","mo");NET[N]="tu-choi";fastProbe(P.cx);chay(13000);out.do_lai_van_hong=mo("mo","mo");
moi();mo("tu-choi","mo");lsSet("cb_wsd_nv:"+N,String(NOW));NET[N]="mo";fastProbe(P.cx);chay(13000);out.tung_khong_ra_hinh=mo("mo","mo");
console.log(JSON.stringify(out));
"""
node = shutil.which("node")
if not node: print("  (không có node — bỏ qua phần chạy thật)")
else:
    import json, tempfile
    f = os.path.join(tempfile.mkdtemp(), "t.js"); open(f, "w", encoding="utf-8").write(JS.replace("__HANG__", hang).replace("__DOAN__", doan))
    r = subprocess.run([node, f], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try: o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: o = {}; ck("node chạy được đoạn chọn đường", False, r.stderr[-600:])
    W = {"thuong": ("NHANH", "bình thường → đường nhanh"), "ca_mang_rot": ("NHANH", "cả mạng rớt rồi có lại → đường nhanh ngay (trước: bị bỏ 30 phút)"),
         "ca_mang_treo": ("NHANH", "cả mạng treo rồi có lại → đường nhanh ngay"), "hong_rieng": ("vong", "riêng đường nhanh hỏng → vẫn vào bằng đường vòng"),
         "ngay_sau": ("vong", "… mở lại ngay → chưa thử lại đường vừa hỏng"), "sau_2_phut": ("NHANH", "… sau 2 phút → về đường nhanh"),
         "hong_2_lan_5p": ("vong", "hỏng 2 lần liền (nhà mạng chặn) → sau 5 phút vẫn đi vòng, khỏi chờ"), "hong_2_lan_30p": ("NHANH", "… sau 30 phút thử lại"),
         "treo_rieng_2p": ("NHANH", "riêng đường nhanh treo → sau 2 phút thử lại"), "tu_do_lai": ("NHANH", "đang đi vòng tự dò lại thấy tốt → lần sau đường nhanh"),
         "do_lai_van_hong": ("vong", "tự dò lại vẫn hỏng → giữ đường vòng"), "tung_khong_ra_hinh": ("vong", "đường từng không ra hình → mở được chưa đủ để bỏ hạn")}
    for k, (w, t) in W.items(): ck(t, o.get(k) == w, o.get(k))
print("== kiểm chữ ==")
ck("play.html: kênh chạm thử đường nhanh trước, hỏng thì đi cùng đường với hình", "const fast = sameWay ? null : fastCand();" in PLAY and "ctlStart(tok, true); }" in PLAY)
ck("play.html: ping hiện = kênh đang chở cú chạm", "if (p.length >= 8 && !CTL.on) P.rtt" in PLAY)
ck("play.html: chuyển app / mất mạng không tính là lỗi đường nhanh", 'navigator.onLine !== false && document.visibilityState !== "hidden" && (blame' in PLAY)
ck("không còn chỗ nào bỏ đường nhanh thẳng 30 phút", "direct ? 30" not in PLAY)
ck("Android: 6 giờ → 10 phút, IP LAN hỏng không tính", "age < 600_000L" in JAVA and "6L * 3600_000L" not in JAVA and "!p.ws && p.timeout > 400" in JAVA)
ck("web-3.77+", int(re.search(r'const VER = "web-3\.(\d+)"', PLAY).group(1)) >= 77)
print(f"\nTổng kết 20/12a: {OK}/{OK + FAIL} đạt"); sys.exit(1 if FAIL else 0)
