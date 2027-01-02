# -*- coding: utf-8 -*-
"""14/12c · #148 — Siêu mượt không độ trễ · Màn hình nét tối đa · Dùng VPS nhà h1 bỏ r1 · Quản lý & đếm băng thông 1.1.1.1:
   1. cbrtc 14.12c: sửa lỗi timer Windows gây tràn ss.q (paceKeyBatch=6 · paceKeyMaxRate=55Mbps · paceKeyMaxCap=28ms · paceMinSleep=700µs)
      + báo dbytes & turn_src ("cf" | "own") để đếm chính xác băng thông 1.1.1.1 + MD5 khớp RTC_FILE
   2. bluestream 14/12c:
      · Tự động UDP mở Full HD 1920 (cloud) / 2K 2560 (máy thật) & 12 Mbps (hết kẹt 592p mờ)
      · AUTO_TIERS giữ 60 FPS từ 1300 kbps và 1600p ở 2000–3500 kbps
      · playout-delay tách riêng: Wi-Fi 0,20 ms (không đệm) · 4G/5G 10,35 ms
      · Khởi đầu Wi-Fi 3500 kbps (nét ngay khung đầu) · nhảy UDP 5000 (4G) / 8000 (Wi-Fi) kbps
      · Dò lên nhanh (×1,35/2.5s Wi-Fi · ×1,25/3s 4G) · trần tạm 20s · hàng đợi UDP 45 ms · NVENC spatial-aq
      · Đồng bộ 1.1.1.1 từ Supabase (cloud_relay id=99 + settings.data.cf_turn) + đếm lưu lượng cf_bw + tự dừng khi ≥ park_pct
   3. vnrelay 14/12c: bỏ qua dòng 99 (cf-turn) · máy chủ cùng LAN với trạm nhà h1 giữ UDP & dùng TURN qua LAN (không tụt về TCP)
   4. cpapi 14/12c: POST admin/cf-turn (lưu khoá kín vào cloud_relay id=99, kiểm thử 1.1.1.1, xoá mã)
   5. Web play.html (web-3.62) & Admin index.html (#cf-card, rvVpsOff bỏ cảnh báo đỏ r1 khi đã tắt VPS thuê ngoài, cfCalc/cfAlerts)
   6. App Android RtcLink.java: WebRTC-ZeroPlayoutDelay
   Chạy: python3 .github/win-check/test_1412c_ultra.py"""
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


bs = load_mod("bluestream_1412c", "windows", "bluestream.py")
vn = load_mod("vnrelay_1412c", "windows", "vnrelay.py")
sua = load_mod("sua_1412c", "windows", "sua-tat-ca.py")
GO = rd("windows", "cbrtc", "main.go")
PLAY = rd("blueroblox-site", "play.html")
IDX = rd("blueroblox-site", "index.html")
CPAPI = rd("cpapi.py")
RTC_JAVA = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "RtcLink.java")

print("1. cbrtc 14.12c — sửa lỗi timer Windows + rải khung khoá 28 ms / 55 Mbps + turn_src/dbytes + MD5")
cb_path = os.path.join(ROOT, "windows", "cbrtc.exe")
cb_md5 = hashlib.md5(open(cb_path, "rb").read()).hexdigest() if os.path.isfile(cb_path) else ""
ck('cbrtc 14.12c có paceKeyBatch=6 · paceKeyMaxRate=55M · paceKeyMaxCap=28ms · paceMinSleep=700µs · turnSource · dbytes',
   'const VER = "14.12c"' in GO and 'paceKeyBatch   = 6' in GO and 'paceKeyMaxRate = 55_000_000.0' in GO
   and 'paceKeyMaxCap  = 28 * time.Millisecond' in GO and 'paceMinSleep   = 700 * time.Microsecond' in GO
   and 'func (s *server) turnSource(' in GO and 'st["dbytes"] = db' in GO)
ck("RTC_FILE khớp MD5 cbrtc.exe 14.12c", cb_md5 and bs.RTC_FILE == ("cbrtc.exe", cb_md5), (bs.RTC_FILE, cb_md5))
if os.name == "nt" and os.path.isfile(cb_path):
    r = subprocess.run([cb_path, "-version"], capture_output=True, text=True, timeout=10)
    ck("cbrtc.exe -version báo 14.12c", r.returncode == 0 and "14.12c" in r.stdout, r.stdout + r.stderr)

print("2. bluestream 14/12c — Tự động UDP nét Full HD/2K · 0..20 ms Wi-Fi · 10..35 ms 4G · đếm & tự dừng 1.1.1.1")
ck("RTC_AUTO_KBPS=12000 · RTC_PD=[10,100] · RTC_PD_WIFI=[10,80] (22/12a: không còn min 0) · BOOST 3500/8000",
   bs.RTC_AUTO_KBPS == 12000 and bs.RTC_PD == [10, 100] and bs.RTC_PD_WIFI == [10, 80]
   and bs.RTC_ON_BOOST_CELL == 3500 and bs.RTC_ON_BOOST_WIFI == 8000,
   (bs.RTC_AUTO_KBPS, bs.RTC_PD, bs.RTC_PD_WIFI, bs.RTC_ON_BOOST_CELL, bs.RTC_ON_BOOST_WIFI))

# Auto + UDP unlocks crisp Full HD (1920) on Cloud Phone & 2K (2560) on Real Phone
def test_dims(real=False, cw=1440, ch=3120, rtc_on=True, q="auto", cur=5000):
    o = types.SimpleNamespace(
        cur_q="bal" if q == "auto" else q, q=q, a9=False,
        phone={"real": real, "fps": 60}, real_hz=120 if real else 0,
        maxh_req=0, fps_req=0, kbps_req=0, rtc_on=rtc_on,
        kbps_cap=0, kbps_cur=cur, fps_over=1.0, net="w",
        src=types.SimpleNamespace(cw=cw, ch=ch),
    )
    return bs.Session._dims(o)

d_cloud = test_dims(real=False, cw=1080, ch=1920, rtc_on=True, q="auto", cur=5000)
d_real = test_dims(real=True, cw=1440, ch=3120, rtc_on=True, q="auto", cur=8000)
ck("Auto + UDP trên Cloud Phone 1080x1920 @ 5 Mbps → ra đủ 1080x1920 (không còn bị cắt mờ 720x1280)",
   d_cloud[0] == 1080 and d_cloud[1] == 1920 and d_cloud[2] == 60, d_cloud)
ck("Auto + UDP trên Máy thật 1440x3120 @ 8 Mbps → mở lên tới 2560px (không kẹt 592x1280)",
   max(d_real[0], d_real[1]) >= 2500 and d_real[2] == 120, d_real)

# Test CF TURN bandwidth metering & auto-cutoff
old_f = bs.CF_BW_F
tmp_bw = tempfile.NamedTemporaryFile(suffix=".json", delete=False).name
os.unlink(tmp_bw)
try:
    bs.CF_BW_F = tmp_bw
    bs._CF_BW.update(m="", bytes=0, sessions=0, flush_t=0.0)
    bs._CF_BW["sids"].clear()
    bs._CF_SB_CACHE.update(on=True, id="test_id_1234", tok="test_tok_5678", quota_gb=100.0, park_pct=95.0, offset_gb=0.0, offset_month="", fleet_gb=0.0)
    bs.cf_bw_add(50_000_000_000, sid=1, now=1797200000)  # 50 GB * 1.08 = 54 GB
    snap = bs.cf_bw_snapshot(now=1797200000)
    ck("cf_bw_add đếm lưu lượng 1.1.1.1 (kèm ×1,08 header) và báo cf_bw_snapshot",
       snap and 53.0 <= snap["gb"] <= 55.0 and snap["s"] == 1, snap)
    ck("54/100 GB (< 95%) → vẫn cấp mã 1.1.1.1", bs._cf_turn_creds_cfg() == ("test_id_1234", "test_tok_5678"))
    bs.cf_bw_add(45_000_000_000, sid=2, now=1797200005)  # +48.6 GB = 102.6 GB >= 95%
    ck("≥ 95% hạn mức 1.1.1.1 → TỰ DỪNG cấp mã 1.1.1.1 (quay về VPS nhà h1, không phát sinh phí)",
       bs._cf_turn_creds_cfg() == ("", ""), bs._cf_turn_creds_cfg())
finally:
    bs.CF_BW_F = old_f
    if os.path.isfile(tmp_bw): os.unlink(tmp_bw)

# Test _pub_turn_url for same-LAN home relay
bs.RELAY_DIRECT = "203.0.113.15:19038"
ck("_pub_turn_url đổi IP LAN trạm nhà sang IP công khai khi gửi cho khách",
   bs._pub_turn_url("turn:192.168.1.58:3478?transport=udp") == "turn:203.0.113.15:3478?transport=udp")

print("3. vnrelay 14/12c + cpapi 14/12c + Web & App Android")
vn_src = rd("windows", "vnrelay.py")
ck("vnrelay 14/12c lọc bỏ dòng 99 (cf-turn) + giữ UDP/TURN cho máy chủ cùng LAN với h1",
   "cf-turn.cloudblue.invalid" in vn_src and "TURN trạm nhà qua LAN" in vn_src)
ck("cpapi 14/12c có POST admin/cf-turn + cf_turn_probe + lưu khoá kín ở cloud_relay id=99",
   'if act == "cf-turn" and self.command == "POST":' in CPAPI and "def cf_turn_probe(" in CPAPI and "cf-turn.cloudblue.invalid" in CPAPI)
ck("play.html web-3.62+: đệm 35/70 ms · chạm 4 ms · 2K ≥ 2560px",
   re.search(r'const VER = "web-3\.(6[2-9]\d*|[7-9]\d+|\d{3,})"', PLAY) is not None and 'const RTC_JB_CAP = 35, RTC_JB_CAP_HI = 70;' in PLAY and "now - p.t >= 4" in PLAY)
ck("Admin index.html có thẻ #cf-card quản lý 1.1.1.1 + cfCalc/cfAlerts + rvVpsOff (không báo đỏ r1 khi đã tắt VPS thuê ngoài)",
   'id="cf-card"' in IDX and "function rvVpsOff(" in IDX and "function cfCalc(" in IDX and "function cfAlerts(" in IDX and "cf-turn.cloudblue.invalid" in IDX)
ck("RtcLink.java bật WebRTC-ZeroPlayoutDelay", "WebRTC-ZeroPlayoutDelay/" in RTC_JAVA)
ck("sua-tat-ca VER == '14/12c'", sua.VER in ("14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1"), sua.VER)

node = shutil.which("node")
if node:
    for fn, txt in (("index.html", IDX), ("play.html", PLAY)):
        scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", txt, re.S | re.I)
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
        ck(f"node --check {fn} ({len(scripts)} khối JS)", not bad, bad)

print(f"\n== {OK} đạt / {FAIL} hỏng")
sys.exit(1 if FAIL else 0)
