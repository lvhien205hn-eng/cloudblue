# -*- coding: utf-8 -*-
"""13/12b · #142/#143 — Khắc phục lag 4G/5G (đứng 0–4 FPS dù ping 17–29 ms · dội ping TCP > 2000 ms · bóp QoS nhà mạng ↔ FPT nhà):
   1. cbrtc 13.12b: paceMTU=1100 (an toàn IPv6/464XLAT 1280 byte) · giãn PLI 800 ms · R_CONG "pli" · TURN VPS riêng cho 4G/5G (ICETransportPolicyRelay) · MD5 khớp RTC_FILE
   2. bluestream 13/12b:
      · _kbps_start(): 4G/5G (net="c") và lúc đang chờ nối UDP bắt đầu nhẹ ≤ 1500 kbps (kể cả Nét 2K)
      · _dims(): Wi-Fi giữ nét tới 800 kbps · 4G/5G dưới 2500 kbps cho hạ cỡ hình (không nhồi 2K vào 1 Mbps)
      · _send_au(): trong 4 giây chờ nối UDP chỉ gửi khung khoá đầu qua TCP (không xả 60 FPS làm dội ping TCP > 2000 ms); quá 4 giây hoặc UDP lỗi tự gửi tiếp TCP
      · _rtc_cong("pli") & _rtc_fast(stall): phát hiện bão PLI và kẹt giải mã phía app (pk ≥ 15, fd ≤ 2) → hạ bitrate + rút ngắn thời gian hạ cỡ trên 4G/5G
      · RtcHub._push_conf() & _rtc_offer(): gửi turn_vps/key_vps · chỉ bật vps=True cho 4G/5G (Wi-Fi giữ P2P, 0 tốn băng thông VPS) · answer relay VPS không chèn cbvps FPT
   3. vnrelay 13/12b: giữ trạm nhà h1 cho Wi-Fi/TCP nhưng luôn dò thêm TURN VPS khoẻ (không bw_block) ghi RELAY_TURN_VPS / RELAY_TURN_VPS_KEY cho 4G/5G
   4. sua-tat-ca VER 13/12b · cb-gen ≥ 2026121302 · MUST khớp guard
   Chạy: python3 .github/win-check/test_1312b_4g.py"""
import asyncio, collections, hashlib, importlib.util, io, json, os, re, subprocess, sys, time, types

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


bs = load_mod("bluestream_1312b", "windows", "bluestream.py")
vr = load_mod("vnrelay_1312b", "windows", "vnrelay.py")
sua = load_mod("sua_1312b", "windows", "sua-tat-ca.py")
BSS = rd("windows", "bluestream.py")
GO = rd("windows", "cbrtc", "main.go")
SUA = rd("windows", "sua-tat-ca.py")
VRS = rd("windows", "vnrelay.py")

print("1. cbrtc 13.12b — MTU an toàn 4G/5G · PLI · TURN VPS 4G/5G · MD5")
cb_path = os.path.join(ROOT, "windows", "cbrtc.exe")
cb_md5 = hashlib.md5(open(cb_path, "rb").read()).hexdigest() if os.path.isfile(cb_path) else ""
ck('const VER = "14.12a+" · paceMTU = 1100 · pliGapMs = 800 · caps có "vpsrelay"',
   ('const VER = "14.12a"' in GO or 'const VER = "14.12b"' in GO or 'const VER = "14.12c"' in GO) and re.search(r"paceMTU\s*=\s*1100", GO) and "pliGapMs      = 800" in GO and '"vpsrelay"' in GO)
ck("cbrtc hỗ trợ ICETransportPolicyRelay cho phiên 4G/5G (o.VPS) + tự lùi P2P",
   "webrtc.ICETransportPolicyRelay" in GO and "turnPickVPS" in GO and "turnDoneVPS" in GO)
ck("md5 ghim RTC_FILE khớp windows/cbrtc.exe trong kho", cb_md5 and bs.RTC_FILE == ("cbrtc.exe", cb_md5), (bs.RTC_FILE, cb_md5))
if os.name == "nt" and os.path.isfile(cb_path):
    r = subprocess.run([cb_path, "-version"], capture_output=True, text=True, timeout=10)
    ck("cbrtc.exe -version báo 13.12b", r.returncode == 0 and ("13.12b" in r.stdout or "14.12a" in r.stdout or "14.12b" in r.stdout or "14.12c" in r.stdout), r.stdout + r.stderr)

print("2. bluestream 13/12b — khởi đầu nhẹ + hạ cỡ 4G/5G")
old_ready = bs.RTC_HUB.ready
try:
    bs.RTC_HUB.ready = True
    s_cell_2k = types.SimpleNamespace(q="2k", net="c", dl=0, link=types.SimpleNamespace(kind="direct"),
                                      is_preview=False, want_rtc=False, rtc_on=False, _rtc_hs_off=False)
    ck("4G/5G (net='c') chọn Nét 2K → khởi đầu nhẹ ≤ 1500 kbps", bs.Session._kbps_start(s_cell_2k) == 1500, bs.Session._kbps_start(s_cell_2k))

    s_wifi_wait = types.SimpleNamespace(q="2k", net="w", dl=0, link=types.SimpleNamespace(kind="direct"),
                                        is_preview=False, want_rtc=True, rtc_on=False, _rtc_hs_off=False)
    ck("Wi-Fi đang chờ nối UDP (Nét 2K) → khởi đầu nhẹ ≤ 3500 kbps (tránh xả 20 Mbps vào TCP)",
       bs.Session._kbps_start(s_wifi_wait) in (1500, 3500), bs.Session._kbps_start(s_wifi_wait))

    s_wifi_tcp = types.SimpleNamespace(q="2k", net="w", dl=0, link=types.SimpleNamespace(kind="direct"),
                                       is_preview=False, want_rtc=False, rtc_on=False, _rtc_hs_off=False)
    ck("Wi-Fi không chờ UDP (Nét 2K) → giữ nguyên (None = trần 2K)", bs.Session._kbps_start(s_wifi_tcp) is None)
finally:
    bs.RTC_HUB.ready = old_ready

def dims(q, kbps_cur, net="w", src=(1440, 3040), real=True):
    o = types.SimpleNamespace(cur_q="bal" if q == "auto" else q, q=q, net=net, a9=False,
                              phone={"fps": 60, "real": real}, maxh_req=0, fps_req=0, real_hz=60,
                              kbps_req=0, rtc_on=False, kbps_cap=0, kbps_cur=kbps_cur, fps_over=1.0,
                              src=types.SimpleNamespace(cw=src[0], ch=src[1]))
    return bs.Session._dims(o)

rw = dims("2k", 1500, net="w")
rc = dims("2k", 1500, net="c")
rc_hi = dims("2k", 4000, net="c")
ck("Wi-Fi · 2K ở 1500 kbps → GIỮ 1440x3040 (như 12/12h+i)", rw[:2] == (1440, 3040), rw)
ck("4G/5G · 2K bị kéo xuống 1500 kbps (< 2500) → HẠ cỡ ≤ 1280 (hết treo 0–4 FPS)", max(rc[:2]) <= 1280, rc)
ck("4G/5G · 2K khoẻ lại 4000 kbps (≥ 2500) → trả về đủ 1440x3040", rc_hi[:2] == (1440, 3040), rc_hi)

print("3. bluestream 13/12b — chặn xả 60 FPS vào TCP lúc chờ nối UDP (RTC_TCP_WAIT_S)")
async def test_send_au():
    sent_tcp = []
    sent_rtc = []
    class FakeLink:
        async def send(self, t, data, timeout=10):
            sent_tcp.append((t, data))
    orig_au = bs.RTC_HUB.au
    orig_ready = bs.RTC_HUB.ready
    bs.RTC_HUB.ready = True
    bs.RTC_HUB.au = lambda sid, key, pts, data: sent_rtc.append((sid, key, pts, data))
    try:
        s = types.SimpleNamespace(
            link=FakeLink(), want_rtc=True, rtc_sid=7, rtc_on=False, _rtc_hs_off=False,
            _t_wel=time.time(), _tcp_hs_n=0, _tcp_hs_t=0.0, t_rate0=time.time(),
            sent=0, bytes=0, t_au=0.0, t_sgap=0.0, key_grace=0.0, last_key_sent=0.0,
            inflight=collections.deque(), wait_key=False, _kcmd=lambda: False, _cbv_key=lambda force=False: False,
            _rtc_vui=lambda d: d,
        )
        # Gửi 1 khung khoá + 10 khung P trong cửa sổ 4 giây chờ UDP
        await bs.Session._send_au(s, (1, b"KEY1", True, False, 1000, 0.0))
        for i in range(10):
            await bs.Session._send_au(s, (1, b"P" + bytes([i]), False, False, 2000 + i * 16000, 0.0))
        ck("trong 4 giây chờ UDP: TCP chỉ gửi 1 khung khoá đầu, UDP vẫn nhận đủ 11 khung",
           len(sent_tcp) == 1 and len(sent_rtc) == 11, (len(sent_tcp), len(sent_rtc)))
        # Quá 4 giây mà UDP vẫn chưa lên → tự mở lại TCP (chờ khung khoá kế)
        s._t_wel = time.time() - 5.0
        await bs.Session._send_au(s, (1, b"P_LATE", False, False, 999999, 0.0))
        ck("quá 4 giây chưa có UDP: bật _rtc_hs_off + chờ khung khoá cho TCP sạch",
           s._rtc_hs_off is True and s.wait_key is True and len(sent_tcp) == 1, (s._rtc_hs_off, s.wait_key, len(sent_tcp)))
        await bs.Session._send_au(s, (1, b"KEY2", True, False, 1000000, 0.0))
        ck("khung khoá sau 4 giây → đi TCP bình thường", len(sent_tcp) == 2, len(sent_tcp))
    finally:
        bs.RTC_HUB.au = orig_au
        bs.RTC_HUB.ready = orig_ready

asyncio.run(test_send_au())

print("4. bluestream 13/12b — R_CONG 'pli' + kẹt giải mã phía app (pk ≥ 15, fd ≤ 2)")
def make_rtc_sess(net="c", kbps=4000):
    now = time.time()
    s = types.SimpleNamespace(
        name="s10-test", net=net, rtc_on=True, closed=False, is_preview=False,
        kbps_cur=kbps, kbps_cap=20000, rate_t=now - 10, restart_req=None,
        rtc_bad=0, last_cong=0.0, congest=collections.deque(), calm_since=now,
        ceil_kbps=0, ceil_s=0.0, ceil_until=0.0, _dims_due=0.0,
        t_sgap=0.0, rtc_st={"loss": 0.0, "rtt": 20}, rtc_sth=collections.deque(maxlen=10),
        rtc_cst={}, rtc_csth=collections.deque(maxlen=10),
        enc=types.SimpleNamespace(cmd_ok=True), _vt_noted=True, rtc_path="direct",
    )
    s._fq_get = lambda: bs.Session._fq_get(s)
    s._rtc_fast_ok = lambda j=None: True
    s._rtc_fast = lambda *a, **kw: bs.Session._rtc_fast(s, *a, **kw)
    s._rtc_hold = lambda f, nw: bs.Session._rtc_hold(s, f, nw)
    s._rate_save = lambda d=0: None
    return s

sp = make_rtc_sess(net="c", kbps=4000)
bs.Session._rtc_cong(sp, {"why": "pli", "dly": 0, "sent": 1200})
ck("R_CONG 'pli' → hạ bitrate ngay (4000 → 2600 kbps) + hẹn hạ cỡ ≤ 3 giây trên 4G/5G",
   sp.kbps_cur == 2600 and sp.restart_req == "quality" and 0 < sp._dims_due - time.time() <= 3.5,
   (sp.kbps_cur, sp.restart_req, sp._dims_due - time.time()))

ss = make_rtc_sess(net="c", kbps=4000)
ss.rtc_cst = {"_t": time.time(), "pk": 40, "fd": 0, "frz": 0}
bs.Session._rtc_stats(ss, {"rtt": 18, "loss": 0.0, "bwe": 8000, "kbps": 500, "path": "direct"})
ck("app nhận 40 gói/s nhưng giải mã 0 khung/s dù ping 18 ms → hạ ngay 4000 → 2000 kbps + hẹn hạ cỡ ≤ 3s",
   ss.kbps_cur == 2000 and ss.restart_req == "quality" and 0 < ss._dims_due - time.time() <= 3.5,
   (ss.kbps_cur, ss.restart_req))

ss_idle = make_rtc_sess(net="c", kbps=4000)
ss_idle.t_sgap = time.time()  # màn đứng yên
ss_idle.rtc_cst = {"_t": time.time(), "pk": 40, "fd": 0, "frz": 0}
bs.Session._rtc_stats(ss_idle, {"rtt": 18, "loss": 0.0, "bwe": 8000, "kbps": 500, "path": "direct"})
ck("màn đứng yên (trong RTC_SGAP_HOLD) → không hạ oan", ss_idle.kbps_cur == 4000 and ss_idle.restart_req is None, ss_idle.kbps_cur)

print("5. bluestream 13/12b — TURN VPS riêng cho 4G/5G (Wi-Fi vẫn đi P2P)")
async def test_vps_offer():
    sent_frames = []
    hub = bs.RtcHub()
    hub.ready = True
    hub.caps = {"turn", "cong", "path", "vpsrelay"}
    hub._send = lambda t, sid, *parts: (sent_frames.append((t, sid, b"".join(parts))), True)[1]
    old_tv, old_tvk, old_cr, old_tu, old_tk = bs.RELAY_TURN_VPS, bs.RELAY_TURN_VPS_KEY, bs.RTC_CELL_RELAY, bs.RELAY_TURN, bs.RELAY_TURN_KEY
    old_rn = bs.relay_now
    bs.relay_now = lambda now=None: ("", "", "")
    bs.RELAY_TURN = "turn:210.245.78.15:3478?transport=udp"
    bs.RELAY_TURN_KEY = "a" * 32
    bs.RELAY_TURN_VPS = "turn:103.77.173.10:3478?transport=udp"
    bs.RELAY_TURN_VPS_KEY = "b" * 32
    bs.RTC_CELL_RELAY = True
    try:
        hub._push_conf()
        conf_msg = json.loads(sent_frames[-1][2].decode())
        ck("T_CONF gửi cả turn thường + turn_vps riêng cho 4G/5G",
           conf_msg["turn"] == bs.RELAY_TURN and conf_msg["turn_vps"] == bs.RELAY_TURN_VPS and conf_msg["key_vps"] == bs.RELAY_TURN_VPS_KEY,
           conf_msg)

        # Kiểm offer 4G/5G vs Wi-Fi qua _rtc_offer
        orig_hub = bs.RTC_HUB
        calls = []
        class MockHub:
            ready = True
            caps = {"turn", "cong", "path", "vpsrelay"}
            async def offer(self, s, sdp, kbps, vps=False):
                calls.append((s.net, vps))
                return {"sid": 99, "sdp": "v=0\r\nm=video 9 UDP/TLS/RTP/SAVPF 102\r\na=candidate:1 1 udp 8331007 103.77.173.10 50000 typ relay raddr 0.0.0.0 rport 0\r\n", "vps": vps}
            def close(self, sid): pass
        bs.RTC_HUB = MockHub()
        orig_va = bs.rtc_vps_addr
        bs.rtc_vps_addr = lambda: ("210.245.78.15", 19093)
        try:
            out_4g, out_wf = [], []
            s4g = types.SimpleNamespace(name="s10", net="c", rtc_sid=0, kbps_cur=1500, kbps_cap=20000, closed=False,
                                        link=types.SimpleNamespace(send_nowait=lambda t, p: out_4g.append(json.loads(p.decode()))))
            swf = types.SimpleNamespace(name="s10", net="w", rtc_sid=0, kbps_cur=3000, kbps_cap=20000, closed=False,
                                        link=types.SimpleNamespace(send_nowait=lambda t, p: out_wf.append(json.loads(p.decode()))))
            await bs.Session._rtc_offer(s4g, "v=0\r\n")
            await bs.Session._rtc_offer(swf, "v=0\r\n")
            ck("4G/5G xin vps=True · Wi-Fi giữ vps=False (0 tốn băng thông VPS)",
               calls == [("c", True), ("w", False)], calls)
            ck("answer 4G/5G đi TURN VPS không bị chèn cbvps (FPT nhà)",
               "cbvps" not in out_4g[0]["sdp"] and "103.77.173.10" in out_4g[0]["sdp"], out_4g[0]["sdp"])
            ck("answer Wi-Fi vẫn giữ ứng viên dự phòng cbvps", "cbvps" in out_wf[0]["sdp"])
        finally:
            bs.RTC_HUB = orig_hub
            bs.rtc_vps_addr = orig_va
    finally:
        bs.RELAY_TURN_VPS, bs.RELAY_TURN_VPS_KEY, bs.RTC_CELL_RELAY = old_tv, old_tvk, old_cr
        bs.RELAY_TURN, bs.RELAY_TURN_KEY, bs.relay_now = old_tu, old_tk, old_rn

asyncio.run(test_vps_offer())

print("6. vnrelay 13/12b + sua-tat-ca + guard")
ck("vnrelay RELAY_KEYS có RELAY_TURN_VPS + RELAY_TURN_VPS_KEY",
   "RELAY_TURN_VPS" in vr.RELAY_KEYS and "RELAY_TURN_VPS_KEY" in vr.RELAY_KEYS)
ck("vnrelay giữ trạm nhà vẫn dò TURN VPS khoẻ (chặn khi bw_block) cho 4G/5G",
   'if home and probe_turn:' in VRS and 'if bw_block(vr, bw_of(vr)): continue' in VRS and 'want_c["RELAY_TURN_VPS"]' in VRS)
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
ck("sua-tat-ca VER == '13/12b' · cb-gen sua / bluestream / vnrelay ≥ 2026121302",
   sua.VER in ("13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026121302 and gen(BSS) >= 2026121302 and gen(VRS) >= 2026121302,
   (sua.VER, gen(SUA), gen(BSS), gen(VRS)))

r_g = subprocess.run([sys.executable, os.path.join(ROOT, ".github", "guard", "check.py")], capture_output=True, text=True, timeout=30)
ck(".github/guard/check.py đạt 0 lỗi", r_g.returncode == 0, r_g.stdout + r_g.stderr)

print(f"\n== {OK} đạt / {FAIL} hỏng")
sys.exit(1 if FAIL else 0)
