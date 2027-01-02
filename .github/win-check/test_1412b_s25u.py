# -*- coding: utf-8 -*-
"""14/12b · #145/#146 — Đo thật trên S25 Ultra 5G Viettel → khắc phục triệt để 4 nguyên nhân lag mạng di động:
   1. cbrtc 14.12b: paceKeySpread (rải khung khoá I-frame êm ≤ 35 Mbps · lô 2 gói · ≤ 45 ms, hết burst 200+ Mbps gây rớt gói 4G/5G)
      + giãn R_CONG "pli" ≥ 4 giây & đặt lại pliAt (diệt tận gốc vòng xoáy hạ 19 Mbps → 180 kbps dù BWE 30 Mbps) + MD5 khớp RTC_FILE
   2. bluestream 14/12b:
      · vừa vào UDP (t="on") nhảy ngay lên 3500 kbps (4G/5G) / 4800 kbps (Wi-Fi) — hết 12 giây đầu mờ 592p & 15 FPS
      · RTC_PD mặc định 10,50 ms (giảm ½ bộ đệm chống giật trên 4G/5G)
      · _rtc_fast: dò lên nhanh (×1,28 / 3s) khi đường sạch + thoát sớm giữ trần chậm sau 15 giây yên tuyệt đối
      · _rtc_cong("pli"): giãn ≥ 4 giây + hạ vừa ×0,78 khi GCC theo trễ vẫn báo dư băng thông
   3. App Android (RtcLink.java + StreamClient.java):
      · LowLatencyDecoding + LossBasedBweV2 (diệt đệm 10 khung Qualcomm c2.qti.avc.decoder trên S25 Ultra)
      · GATHER_CONTINUALLY + iceCandidatePoolSize=1 + chuyển UDP ở khung đầu (n>=1) + tự lùi ALL khi RELAY lỗi
      · 4G/5G bỏ IP LAN 192.168.x.x + ưu tiên WSS VPS Việt Nam trước Cloudflare + DSCP EF 0xB8
   4. Web play.html (web-3.61): chuyển UDP ở khung đầu + lùi ALL khi relay lỗi + RTC_JB_CAP 40/70 ms
   Chạy: python3 .github/win-check/test_1412b_s25u.py"""
import collections, hashlib, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, time, types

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


def load_mod(mod_name, *rel):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    _o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = _o
    return m


bs = load_mod("bluestream_1412b", "windows", "bluestream.py")
sua = load_mod("sua_1412b", "windows", "sua-tat-ca.py")
GO = rd("windows", "cbrtc", "main.go")
PLAY = rd("blueroblox-site", "play.html")
RTC_JAVA = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "RtcLink.java")
SC_JAVA = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "StreamClient.java")

print("1. cbrtc 14.12b — rải khung khoá I-frame êm + diệt vòng xoáy congPLI + MD5")
cb_path = os.path.join(ROOT, "windows", "cbrtc.exe")
cb_md5 = hashlib.md5(open(cb_path, "rb").read()).hexdigest() if os.path.isfile(cb_path) else ""
ck('cbrtc 14.12b+ có paceKeySpread + paceKeyBatch + pliCongGapMs',
   ('const VER = "14.12b"' in GO or 'const VER = "14.12c"' in GO) and 'func paceKeySpread(' in GO and re.search(r'paceKeyBatch\s*=\s*[26]', GO) and 'pliCongGapMs  = 4000' in GO)
ck("RTC_FILE khớp MD5 cbrtc.exe 14.12b+", cb_md5 and bs.RTC_FILE == ("cbrtc.exe", cb_md5), (bs.RTC_FILE, cb_md5))
if os.name == "nt" and os.path.isfile(cb_path):
    r = subprocess.run([cb_path, "-version"], capture_output=True, text=True, timeout=10)
    ck("cbrtc.exe -version báo 14.12b+", r.returncode == 0 and ("14.12b" in r.stdout or "14.12c" in r.stdout), r.stdout + r.stderr)

print("2. bluestream 14/12b+ — nhảy bitrate ngay khi vào UDP · RTC_PD · chống vòng xoáy PLI · thoát sớm giữ trần")
ck("RTC_PD 4G/5G = [10, 100] (22/12a: trần 50 quá thấp → giật, đo thật S25U) · RTC_ON_BOOST_CELL ≥ 3500 · RTC_ON_BOOST_WIFI ≥ 4800",
   bs.RTC_PD == [10, 100] and bs.RTC_ON_BOOST_CELL >= 3500 and bs.RTC_ON_BOOST_WIFI >= 4800,
   (bs.RTC_PD, bs.RTC_ON_BOOST_CELL, bs.RTC_ON_BOOST_WIFI))

# Test boost on UDP t="on" for 4G/5G and Wi-Fi
def make_on_sess(net="c", cur=1500, cap=20000):
    return types.SimpleNamespace(
        name="s25u", net=net, is_preview=False, kbps_req=0, last_cong=0.0,
        kbps_cur=cur, kbps_cap=cap, rate_t=0.0, restart_req=None,
        rtc_sid=7, rtc_on=False, rtc_on_t=0.0, rtc_n=0,
        inflight=collections.deque([1, 2]), ack_pts=100,
    )

sc = make_on_sess("c", 1500, 20000)
bs.Session._rtc_msg(sc, json.dumps({"t": "on", "ms": 380}).encode())
ck("4G/5G vừa vào UDP (t='on') → nhảy ngay ≥ 3500 kbps (60 FPS nét ngay)",
   sc.rtc_on is True and sc.kbps_cur == bs.RTC_ON_BOOST_CELL and sc.restart_req == "quality", (sc.rtc_on, sc.kbps_cur, sc.restart_req))

sw = make_on_sess("w", 1500, 20000)
bs.Session._rtc_msg(sw, json.dumps({"t": "on", "ms": 180}).encode())
ck("Wi-Fi vừa vào UDP (t='on') → nhảy ngay ≥ 4800 kbps",
   sw.rtc_on is True and sw.kbps_cur == bs.RTC_ON_BOOST_WIFI and sw.restart_req == "quality", (sw.rtc_on, sw.kbps_cur, sw.restart_req))

# Test _rtc_cong("pli") cooldown 4s + gentle cut (0.78) when dly > cur
now = time.time()
sp = types.SimpleNamespace(
    name="s25u", net="c", rtc_on=True, closed=False, is_preview=False,
    kbps_cur=10000, kbps_cap=20000, rate_t=now - 10, restart_req=None,
    rtc_bad=0, last_cong=0.0, congest=collections.deque(), calm_since=now,
    ceil_kbps=0, ceil_s=0.0, ceil_until=0.0, _dims_due=0.0, t_sgap=0.0,
    rtc_st={"loss": 0.0, "rtt": 28}, rtc_sth=collections.deque(maxlen=10),
    rtc_cst={}, rtc_csth=collections.deque(maxlen=10),
    enc=types.SimpleNamespace(cmd_ok=True), _vt_noted=True, rtc_path="direct",
)
sp._fq_get = lambda: bs.Session._fq_get(sp)
sp._rtc_fast_ok = lambda j=None: True
sp._rtc_hold = lambda f, nw: bs.Session._rtc_hold(sp, f, nw)
sp._rate_save = lambda d=0: None

bs.Session._rtc_cong(sp, {"why": "pli", "dly": 30000, "sent": 5000})
ck("R_CONG 'pli' khi BWE theo trễ vẫn 30 Mbps (> cur) → hạ vừa 10000 → 7800 (×0,78 thay vì ×0,65)",
   sp.kbps_cur == 7800, sp.kbps_cur)
sp.restart_req = None
sp.rate_t = time.time() - 2.0  # chỉ mới 2 giây (< 4 giây giãn PLI)
sp._fq["drop_t"] = time.time() - 2.0
bs.Session._rtc_cong(sp, {"why": "pli", "dly": 30000, "sent": 4000})
ck("R_CONG 'pli' lặp lại sau 2 giây (< 4 giây) → bỏ qua, không hạ dồn về 180 kbps",
   sp.kbps_cur == 7800, sp.kbps_cur)

# Test clean exit from _rtc_hold slow-probe after 15s clean
sf = types.SimpleNamespace(
    name="s25u", net="c", rtc_on=True, closed=False, is_preview=False,
    kbps_cur=2000, kbps_cap=20000, rate_t=now - 30, restart_req=None,
    rtc_bad=0, last_cong=0.0, congest=collections.deque(), calm_since=now - 30,
    ceil_kbps=0, ceil_s=0.0, ceil_until=0.0, _dims_due=0.0, t_sgap=0.0,
    rtc_st={"loss": 0.0, "rtt": 28}, rtc_sth=collections.deque(maxlen=10),
    rtc_cst={}, rtc_csth=collections.deque(maxlen=10),
    enc=types.SimpleNamespace(cmd_ok=True), _vt_noted=True, rtc_path="direct",
)
sf._fq_get = lambda: bs.Session._fq_get(sf)
sf._rtc_hold = lambda f, nw: bs.Session._rtc_hold(sf, f, nw)
sf._rate_save = lambda d=0: None
fq = sf._fq_get()
fq["hold_u"] = now - 5.0  # đang trong 5 phút dò chậm
fq["drop_t"] = now - 60.0
for i in range(16):
    sf.restart_req = None
    bs.Session._rtc_fast(sf, now + i, {"rtt": 28, "loss": 0.0, "bwe": 10000, "kbps": 2000}, sf.kbps_cur, 0.0, 10000, False, False)
ck("Đường 4G/5G sạch 15 giây liền (0% mất, trễ dồn < 15 ms) → thoát sớm dò chậm 5 phút (hold_u=0)",
   fq["hold_u"] == 0.0 and sf.kbps_cur > 2400, (fq["hold_u"], sf.kbps_cur))

print("3. App Android (RtcLink.java + StreamClient.java) & Web play.html (web-3.61)")
ck("RtcLink.java: LowLatencyDecoding · GATHER_CONTINUALLY · iceCandidatePoolSize=1 · khung đầu n>=1 · tự lùi ALL khi RELAY lỗi",
   "WebRTC-Video-LowLatencyDecoding/Enabled/" in RTC_JAVA
   and "GATHER_CONTINUALLY" in RTC_JAVA
   and "iceCandidatePoolSize = 1" in RTC_JAVA
   and "if (n >= 1L && !switchPosted)" in RTC_JAVA
   and "if (srvRelay && !wasOn)" in RTC_JAVA)
ck("StreamClient.java: 4G/5G bỏ IP LAN · ưu tiên WSS VPS Việt Nam trước Cloudflare · DSCP EF 0xB8",
   'if (isCell && pass == 0) continue;' in SC_JAVA
   and 'String wss = str(st, "wss").trim();' in SC_JAVA
   and 'setTrafficClass(0xB8)' in SC_JAVA)
ck("play.html web-3.61+: khung đầu RT.n>=1 · lùi ALL khi RT.relay lỗi",
   re.search(r'const VER = "web-3\.(6[1-9]\d*|[7-9]\d+|\d{3,})"', PLAY) is not None and 'if (RT.n >= 1)' in PLAY
   and 'if (had && RT.relay && !was)' in PLAY)

node = shutil.which("node")
if node:
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", PLAY, re.S | re.I)
    bad = []
    for i, code in enumerate(scripts):
        if not code.strip(): continue
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
            tf.write(code); pth = tf.name
        try:
            r = subprocess.run([node, "--check", pth], capture_output=True, text=True, timeout=20)
            if r.returncode != 0: bad.append(f"script#{i}: {(r.stderr or r.stdout)[:200]}")
        finally:
            try: os.unlink(pth)
            except OSError: pass
    ck(f"parse JS của play.html web-3.61 qua node --check ({len(scripts)} khối)", not bad, bad)

print("4. sua-tat-ca VER 14/12b + guard")
ck("sua-tat-ca VER == '14/12b+'", sua.VER in ("14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1"), sua.VER)
r_g = subprocess.run([sys.executable, os.path.join(ROOT, ".github", "guard", "check.py")], capture_output=True, text=True, timeout=30)
ck(".github/guard/check.py đạt 0 lỗi", r_g.returncode == 0, r_g.stdout + r_g.stderr)

print(f"\n== {OK} đạt / {FAIL} hỏng")
sys.exit(1 if FAIL else 0)
