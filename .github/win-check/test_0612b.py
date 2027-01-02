# -*- coding: utf-8 -*-
"""06/12b — đường UDP (WebRTC) mượt cả khi mạng kém:
    1. cbrtc (Go · pion): rải gói đều (pacing, kênh đệm 6 khung, đầy thì bỏ + xin khung khoá), TrackLocalStaticRTP,
       cờ -pace / -tloss / -tjit (lossyConn), số liệu q / qdrop / pace_ms, file pace_test.go
    2. Web play.html (web-3.25): bộ đệm chống giật tự điều chỉnh 0..150 ms (không đặt cứng 0 suốt phiên),
       gửi jb_t, rtcLine() hiện "đệm N ms", kiểm cú pháp + chạy thật logic chỉnh đệm qua node
    3. bluestream: BS_SUB 06/12b, md5 RTC_FILE khớp windows/cbrtc.exe, S_STATS admin thêm uq / uqdrop / upace_ms / ujb_t
       (giữ nguyên logic hạ/tăng bitrate và st["q"])
    4. Phát hành: sua-tat-ca VER 06/12b · cb-gen ≥ 2026120602 · FILES / MARK_RUN / MUST · guard · tài liệu giao thức §7
"""
import hashlib, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, time, types

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def load_mod(mod_name, *rel, silence_stdout=False):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    _o = sys.stdout
    if silence_stdout: sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = _o
    return m


bs = load_mod("bluestream_0612b", "windows", "bluestream.py")
sua = load_mod("sua_0612b", "windows", "sua-tat-ca.py", silence_stdout=True)
grd = load_mod("guard_0612b", ".github", "guard", "check.py")
BSS = rd("windows", "bluestream.py")
SUA = rd("windows", "sua-tat-ca.py")
WEB = rd("blueroblox-site", "play.html")
DOC = rd("docs", "STREAM-PROTOCOL.md")
GO = rd("windows", "cbrtc", "main.go")
GO_TEST = os.path.join(ROOT, "windows", "cbrtc", "pace_test.go")
bs.log = lambda *a: None

# ========================================================================= 1. cbrtc (Go)
print("1. cbrtc: pacing · kênh đệm 6 khung · TrackLocalStaticRTP · giả lập mạng kém")
ck("cbrtc VER 06.12b · TrackLocalStaticRTP · rtp.NewPacketizer(paceMTU, …, H264Payloader)",
   re.search(r'const VER = "(06\.12[bk]|10\.12[a-z]+|13\.12[a-z]+|14\.12[a-z]+)"', GO) and "NewTrackLocalStaticRTP" in GO and "TrackLocalStaticSample" not in GO
   and "rtp.NewPacketizer(" in GO and "&codecs.H264Payloader{}" in GO)
ck("kênh đệm 6 khung · goroutine gửi (sendLoop) · kênh đầy → qdrop + keyed=false + askKey",
   "frameQCap     = 6" in GO and "go s.sendLoop(ss)" in GO and "ss.qdrop.Add(1)" in GO
   and "ss.keyed.Store(false)" in GO and "s.askKey(ss)" in GO and "close(ss.done)" in GO)
ck("cờ -pace (mặc định true) · -tloss · -tjit · bọc WriteTo qua lossyConn · log cảnh báo",
   'flag.Bool("pace", true' in GO and 'flag.Float64("tloss", 0' in GO and 'flag.Int("tjit", 0' in GO
   and "type lossyConn struct" in GO and "func (l *lossyConn) WriteTo(" in GO and "CẢNH BÁO: đang bật giả lập mạng kém" in GO)
ck("tStats có q / qdrop / pace_ms · có file pace_test.go",
   'st["q"] = len(ss.q)' in GO and 'st["qdrop"] = ss.qdrop.Load()' in GO and 'st["pace_ms"] = paceMs' in GO
   and os.path.isfile(GO_TEST))

# ========================================================================= 2. Web play.html
print("2. Web play.html (web-3.25 · bộ đệm chống giật tự điều chỉnh)")
ck("play.html VER web-3.25+", re.search(r'const VER = "web-3\.(2[5-9]|[3-9]\d|\d{3,})"', WEB))
ck("jitterBufferTarget không còn đặt cứng 0 suốt phiên · tự chỉnh qua rtcSetJB / rtcAdjJB trong rtcStats()",
   "e.receiver.jitterBufferTarget = 0" not in WEB and "e.receiver.playoutDelayHint = 0" not in WEB
   and "function rtcSetJB(" in WEB and "function rtcAdjJB(" in WEB
   and "rx.jitterBufferTarget = ms" in WEB and "rx.playoutDelayHint = ms / 1000" in WEB
   and "rtcSetJB(0)" in WEB and "rtcAdjJB(jitMs, dfrz, lossRate, ddrp, RT.rtt || 0)" in WEB
   and "nackCount" in WEB and "dnack / drcv" in WEB)
ck("giữ đường thao tác (IR): send() chỉ đổi đường khi không còn ngón/phím giữ · nhả qua TCP khi về TCP / đỗ nền / đóng",
   "const IR = { route: \"tcp\"" in WEB and "function irCanDc()" in WEB and "function irFlush(end)" in WEB
   and "if (!IR.ptr.size && !IR.key.size) IR.route = irCanDc() ? \"dc\" : \"tcp\";" in WEB
   and "irFlush(false);" in WEB and WEB.count("irFlush(true)") >= 4
   and "(RT.on && RTC_IN.has(type) && rtcSend(type, payload))" not in WEB)
ck("gói st gửi kèm jb_t: RT.jb · rtcLine() có 'đệm N ms'",
   "jb_t: RT.jb" in WEB and '" · đệm " + RT.jb + " ms)"' in WEB)

node = shutil.which("node")
if node:
    # Kiểm cú pháp toàn bộ script + chạy thật logic rtcSetJB / rtcAdjJB trích từ play.html
    blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", WEB, re.S)
    bad = []
    with tempfile.TemporaryDirectory() as td:
        for i, b in enumerate(blocks):
            f = os.path.join(td, f"b{i}.js"); open(f, "w", encoding="utf-8").write(b)
            r = subprocess.run([node, "--check", f], capture_output=True, text=True)
            if r.returncode: bad.append(r.stderr[-400:])
        ck("cú pháp JS của play.html (node --check)", not bad, bad)
        m1 = re.search(r"function rtcSetJB\(ms\)\s*\{.*?\n\}", WEB, re.S)
        m2 = re.search(r"function rtcAdjJB\(jitMs,\s*dfrz,\s*lossRate,\s*ddrp,\s*rtt\)\s*\{.*?\n\}", WEB, re.S)
        m0 = re.search(r"^const RTC_JB_CAP = \d+(?:, RTC_JB_CAP_HI = \d+)?;", WEB, re.M)   # 06/12k: trần bộ đệm là hằng riêng (web-3.38: 60 ms, mạng giật mạnh 100)
        if m1 and m2:
            test_js = (
                "const RT = { rx: { jitterBufferTarget: -1, playoutDelayHint: -1 }, jb: 0, jbGood: 0 };\n"
                + (m0.group(0) + "\n" if m0 else "") + m1.group(0) + "\n" + m2.group(0) + "\n"
                + """
const assert = (c, m) => { if (!c) { console.error("FAIL:", m, RT); process.exit(1); } };
rtcSetJB(0);
assert(RT.rx.jitterBufferTarget === 0 && RT.rx.playoutDelayHint === 0, "init 0");
assert(RTC_JB_CAP === 60, "06/12k cap 60");
// mạng tốt → giữ 0
for (let i = 0; i < 12; i++) rtcAdjJB(5, 0, 0, 0, 20);
assert(RT.jb === 0, "stay 0 on good net");
// jitter 12 ms (≤ 15, không mất gói) → chưa tăng
rtcAdjJB(12, 0, 0, 0, 20);
assert(RT.jb === 0, "jitter 12 -> stay 0");
// jitter 13 + đứng hình → round(13*3+20)=59, +30 → kẹp 60
rtcAdjJB(13, 1, 0, 0, 20);
assert(RT.jb === 60 && RT.rx.jitterBufferTarget === 60 && Math.abs(RT.rx.playoutDelayHint - 0.06) < 1e-9, "freeze +30 -> cap 60");
// đứng hình mà mạng sạch (máy chủ đổi bitrate) → KHÔNG tăng
rtcAdjJB(5, 1, 0, 0, 20);
assert(RT.jb === 60, "clean-net freeze does not raise");
// mất gói 5% + RTT 100 (06/12b: 230 → 250) → 06/12k kẹp 60
rtcAdjJB(45, 1, 0.05, 0, 100);
assert(RT.jb === 60, "06/12k cap 60 even at loss > 3%");
// 4 giây tốt → chưa hạ; giây thứ 5 → hạ 20 xuống 40
for (let i = 0; i < 4; i++) rtcAdjJB(4, 0, 0, 0, 20);
assert(RT.jb === 60, "not reduced before 5s");
rtcAdjJB(4, 0, 0, 0, 20);
assert(RT.jb === 40 && RT.rx.jitterBufferTarget === 40, "reduced at 5s -> 40");
// framesDropped > 0 → đặt lại chuỗi tốt (không hạ sớm)
for (let i = 0; i < 3; i++) rtcAdjJB(4, 0, 0, 0, 20);
rtcAdjJB(4, 0, 0, 1, 20);
for (let i = 0; i < 4; i++) rtcAdjJB(4, 0, 0, 0, 20);
assert(RT.jb === 40, "framesDropped resets good streak");
rtcAdjJB(4, 0, 0, 0, 20);
assert(RT.jb === 20, "5th clean sec after drop reduces -> 20");
// 30 giây tốt liên tiếp → về hẳn 0
for (let i = 0; i < 30; i++) rtcAdjJB(2, 0, 0, 0, 20);
assert(RT.jb === 0 && RT.rx.jitterBufferTarget === 0 && RT.rx.playoutDelayHint === 0, "returns to 0");
console.log("OK");
"""
            )
            tf = os.path.join(td, "jb_test.js"); open(tf, "w", encoding="utf-8").write(test_js)
            r = subprocess.run([node, tf], capture_output=True, text=True)
            ck("chạy thử logic rtcAdjJB / rtcSetJB bằng node (tăng, bỏ qua đứng hình mạng sạch, +30, 06/12k: kẹp 60 ms, hạ sau 5 giây tốt, về 0)",
               r.returncode == 0 and "OK" in r.stdout, r.stdout + r.stderr)
        else:
            ck("trích được hàm rtcSetJB / rtcAdjJB", False, "không tìm thấy hàm")
    # Chạy thật bộ định tuyến thao tác IR (trích từ play.html) với WebSocket / kênh UDP giả
    ma = WEB.find("const IR = {"); mb = WEB.find("\n}\n", WEB.find("function send(type, payload)"))
    if ma >= 0 and mb > ma:
        ir_js = ('const T={TOUCH:0x10,KEY:0x11,BYE:0x19}; const RTC_IN=new Set([0x10,0x11,0x12,0x13,0x14,0x18]);\nconst log=[]; const P={ws:{}, sst:null, sstT:0}; const RT={on:false, dc:null, lastF:0};\nfunction wsSend(w,t,p){ log.push(["tcp",t,Array.from(p||[])]); return true; }\nfunction rtcSend(t,p){ if(!RT.dc||RT.dc.readyState!=="open") return false; log.push(["dc",t,Array.from(p||[])]); return true; }\n' + WEB[ma:mb + 3] + 'const tb=(a,id,x,y)=>new Uint8Array([a,id,x>>8,x&255,y>>8,y&255]);\nconst A=(c,m)=>{ if(!c){console.error("FAIL",m,JSON.stringify(log)); process.exit(1);} };\n// (a) DOWN qua TCP rồi UDP bật giữa cử chỉ → MOVE/UP vẫn TCP\nsend(T.TOUCH,tb(0,0,100,100)); RT.on=true; RT.dc={readyState:"open"}; RT.lastF=Date.now();\nsend(T.TOUCH,tb(2,0,110,110)); send(T.TOUCH,tb(1,0,110,110));\nA(log.every(x=>x[0]==="tcp"),"gesture stays tcp"); log.length=0;\n// cử chỉ mới → DC\nsend(T.TOUCH,tb(0,1,200,200)); send(T.TOUCH,tb(2,1,210,220)); A(log.every(x=>x[0]==="dc"),"new gesture dc");\n// UDP đứng giữa cử chỉ (khung cũ > 1 giây) → vẫn DC cho tới hết cử chỉ\nRT.lastF=Date.now()-5000; send(T.TOUCH,tb(2,1,215,225)); A(log[log.length-1][0]==="dc","held keeps dc");\n// về TCP: nhả qua TCP với toạ độ cuối\nlog.length=0; irFlush(false); A(log.length===1 && log[0][0]==="tcp" && log[0][2][0]===3 && log[0][2][1]===1 && ((log[0][2][2]<<8)|log[0][2][3])===215,"cancel via tcp at last xy");\nA(IR.route==="tcp" && IR.ptr.size===0,"reset");\n// UDP đứng (khung cũ, máy chủ 30 fps) → cử chỉ mới TCP; màn đứng yên (<3 fps) → DC\nlog.length=0; P.sst={fps:30}; P.sstT=Date.now(); send(T.TOUCH,tb(0,0,1,1)); A(log[0][0]==="tcp","stalled → tcp"); send(T.TOUCH,tb(1,0,1,1));\nlog.length=0; P.sst={fps:1}; send(T.TOUCH,tb(0,0,1,1)); A(log[0][0]==="dc","static screen → dc");\n// phím giữ trên DC rồi đóng → KEY up qua TCP\nconst kb=(a,c,m)=>{const b=new Uint8Array(9),d=new DataView(b.buffer);b[0]=a;d.setUint32(1,c);d.setUint32(5,m);return b;};\nsend(T.TOUCH,tb(1,0,1,1)); log.length=0; send(T.KEY,kb(0,59,1)); A(log[0][0]==="dc","key dc");\nirFlush(true); A(log.length===2 && log[1][0]==="tcp" && log[1][1]===0x11 && log[1][2][0]===1 && log[1][2][4]===59 && log[1][2][8]===1,"key up via tcp");\n// kênh lỗi giữa cử chỉ → tin đó đi TCP\nlog.length=0; send(T.TOUCH,tb(0,0,5,5)); RT.dc.readyState="closing"; send(T.TOUCH,tb(1,0,5,5)); A(log[0][0]==="dc" && log[1][0]==="tcp","dc fail → tcp for that msg");\n// BYE luôn TCP\nlog.length=0; send(T.BYE); A(log[0][0]==="tcp","bye tcp");\nconsole.log("IR OK");\n')
        with tempfile.TemporaryDirectory() as td:
            tf = os.path.join(td, "ir_test.js"); open(tf, "w", encoding="utf-8").write(ir_js)
            r = subprocess.run([node, tf], capture_output=True, text=True)
        ck("chạy thử bộ định tuyến IR bằng node (giữ đường cả cử chỉ · UDP đứng → TCP · màn yên → UDP · nhả cancel / KEY up qua TCP · kênh lỗi → TCP)",
           r.returncode == 0 and "IR OK" in r.stdout, r.stdout + r.stderr)
    else:
        ck("trích được khối IR / send()", False, "không tìm thấy")
else:
    print("  (bỏ qua node: máy không có node)")

# ========================================================================= 3. bluestream + số liệu admin
print("3. bluestream: _rtc_stats + số liệu admin uq / uqdrop / upace_ms / ujb_t")
s = types.SimpleNamespace()
s._rtc_stats = bs.Session._rtc_stats.__get__(s)
s._rtt_bloat = bs.Session._rtt_bloat.__get__(s)                  # 06/12k: hạ khi RTT dồn
s._rtc_fast_ok = bs.Session._rtc_fast_ok.__get__(s); s._rtc_fast = bs.Session._rtc_fast.__get__(s)   # 10/12a
s.rtc_on = True; s.closed = False; s.is_preview = False; s.name = "cp_thu"
s.kbps_cur = 3000; s.kbps_cap = 6000; s.q = "auto"; s.rtc_on_t = time.time() - 10
s.rtc_bad = 0; s.rtc_boost = True; s.rate_t = 0; s.restart_req = None
s.rtc_st = {}; s.rtc_cst = {"_t": time.time(), "jb_t": 60, "frz": 0}
s.rtc_sth = __import__("collections").deque(maxlen=6)              # 06/12g: lịch sử số liệu cbrtc (nhật ký về TCP)
s.congest = __import__("collections").deque(); s.calm_since = 0
s._rtc_stats({"bwe": 4500, "loss": 0.01, "rtt": 22, "kbps": 2800, "q": 1, "qdrop": 2, "pace_ms": 8.5})
ck("_rtc_stats lưu nguyên q / qdrop / pace_ms và KHÔNG đổi logic bitrate khi mạng ổn",
   s.rtc_st.get("q") == 1 and s.rtc_st.get("qdrop") == 2 and s.rtc_st.get("pace_ms") == 8.5
   and s.kbps_cur == 3000 and s.restart_req is None, s.rtc_st)
ck("S_STATS admin chuyển uq / uqdrop / upace_ms / ujb_t (chỉ khi _adm(), không ghi đè st['q'])",
   'st["uq"] = rs_.get("q")' in BSS and 'st["uqdrop"] = rs_.get("qdrop")' in BSS
   and 'st["upace_ms"] = rs_.get("pace_ms")' in BSS and 'st["ujb_t"] = _jbt' in BSS
   and '"q": self.cur_q' in BSS)

# ========================================================================= 4. Phát hành 06/12b
print("4. Phát hành 06/12b")
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
cb = os.path.join(ROOT, "windows", "cbrtc.exe")
md5 = hashlib.md5(open(cb, "rb").read()).hexdigest() if os.path.isfile(cb) else ""
ck("bluestream BS_SUB 06/12b · cb-gen ≥ 2026120602 · dòng khởi động 06/12b",
   bs.BS_SUB in ("06/12b", "06/12e", "06/12g") and gen(BSS) >= 2026120602 and 'log("bản 06/12b: đường UDP mượt mạng kém' in BSS)
ck("md5 RTC_FILE trong bluestream KHỚP windows/cbrtc.exe", md5 and bs.RTC_FILE == ("cbrtc.exe", md5), (bs.RTC_FILE, md5))
ck("sua-tat-ca VER 06/12b+ · cb-gen ≥ 2026120602 · FILES + MARK_RUN + lịch sử đầu file",
   sua.VER in ("06/12b", "06/12c", "06/12d", "06/12e", "06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120602
   and ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES
   and sua.MARK_RUN["bluestream"] == "bản 06/12g: lệnh tại chỗ cho bộ nén"
   and 'log("' + sua.MARK_RUN["bluestream"] in BSS
   and "#        06/12b —" in SUA)
ck("guard khớp sua-tat-ca MUST bluestream", tuple(sua.MUST["bluestream.py"]) == tuple(grd.MUST["windows/bluestream.py"]))
ck("tài liệu giao thức §7 ghi nhận 06/12b + jb_t", "06/12b" in DOC and "jb_t" in DOC)
if os.name == "nt" and md5:
    r = subprocess.run([cb, "-version"], capture_output=True, text=True, timeout=20)
    ck("cbrtc.exe chạy được và báo bản 06.12b", r.returncode == 0 and ("06.12b" in r.stdout or "06.12k" in r.stdout or "10.12" in r.stdout or "13.12" in r.stdout), r.stdout + r.stderr)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
