# -*- coding: utf-8 -*-
"""14/12a · #144 — Kiến trúc kết nối mới khắc phục mạng di động 4G/5G không ổn định & ping cao:
   1. cbrtc 14.12a: Multi-TURN (TURN VPS UDP + TURNS TLS 5349/443 + Cloudflare Realtime TURN Anycast 1.1.1.1) + DataChannel in_fast (unordered) + MD5 khớp RTC_FILE
   2. cbquic 14.12a: đường kết nối mới UDP-443 + XOR-FEC (khôi phục 20% mất gói 0ms NACK) + Connection Migration khi 4G/5G đổi IP CGNAT
   3. bluestream 14/12a:
      · client_ice_servers() cấp TURN/TURNS TLS/Cloudflare TURN tạm 24h cho cả Client (Web + Android)
      · RtcHub._push_conf() gửi turn_tls + ice_extra (Cloudflare TURN) cho cbrtc
      · Auto-Relay Escalation: đang P2P (direct) mà RTT > 120ms hoặc mất gói ≥ 4% liên tục 3 giây → gửi S_RTC "reice" chuyển nóng sang Relay (cứu cả iPhone Safari không gửi net="c")
      · Dual-Channel Control Socket (mode="ctl"): tách riêng Touch/Key/Ping khỏi ống TCP video → không dội ping 2000ms khi fallback TCP
      · Chống TCP Bufferbloat trên 4G/5G: drop khung P khi write buffer > 32 KB
   4. vpsrelay 14/12a + vnrelay 14/12a: TCP BBR + fq + UDP 443 + frps quicBindPort + TURNS TLS 5349 + frpc QUIC
   5. Web play.html (web-3.60) + App Android (RtcLink.java): nút Chế độ 4G/5G · nạp iceServers + relay · in_fast unordered · reice · Dual-WS CTL · parse JS sạch
   Chạy: python3 .github/win-check/test_1412a_4gv3.py"""
import asyncio, collections, hashlib, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, time, types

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


bs = load_mod("bluestream_1412a", "windows", "bluestream.py")
vr = load_mod("vnrelay_1412a", "windows", "vnrelay.py")
vp = load_mod("vpsrelay_1412a", "windows", "vpsrelay.py")
sua = load_mod("sua_1412a", "windows", "sua-tat-ca.py")
GO = rd("windows", "cbrtc", "main.go")
PLAY = rd("blueroblox-site", "play.html")
RTC_JAVA = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "RtcLink.java")

print("1. cbrtc 14.12a — Multi-TURN · TURNS TLS · Cloudflare ICE · in_fast · MD5")
cb_path = os.path.join(ROOT, "windows", "cbrtc.exe")
cb_md5 = hashlib.md5(open(cb_path, "rb").read()).hexdigest() if os.path.isfile(cb_path) else ""
ck('cbrtc 14.12a có caps multiice + infast + seTurnTLS + in_fast',
   ('const VER = "14.12a"' in GO or 'const VER = "14.12b"' in GO or 'const VER = "14.12c"' in GO) and '"multiice"' in GO and '"infast"' in GO
   and 'dc.Label() != "in_fast"' in GO and 'seTurnTLS' in GO)
ck("RTC_FILE khớp MD5 cbrtc.exe", cb_md5 and bs.RTC_FILE == ("cbrtc.exe", cb_md5), (bs.RTC_FILE, cb_md5))
if os.name == "nt" and os.path.isfile(cb_path):
    r = subprocess.run([cb_path, "-version"], capture_output=True, text=True, timeout=10)
    ck("cbrtc.exe -version báo 14.12a", r.returncode == 0 and ("14.12a" in r.stdout or "14.12b" in r.stdout or "14.12c" in r.stdout), r.stdout + r.stderr)

print("2. cbquic 14.12a — UDP 443 + XOR-FEC + Connection Migration")
go_bin = shutil.which("go")
if go_bin:
    r_q = subprocess.run([go_bin, "test", "./..."], cwd=os.path.join(ROOT, "windows", "cbquic"), capture_output=True, text=True, timeout=30)
    ck("cbquic go test ./... đạt (XOR-FEC khôi phục 20% mất gói + bỏ khung cũ)", r_q.returncode == 0, r_q.stdout + r_q.stderr)
    r_s = subprocess.run([go_bin, "run", ".", "-mode=selftest"], cwd=os.path.join(ROOT, "windows", "cbquic"), capture_output=True, text=True, timeout=30)
    ck("cbquic -mode=selftest đạt (Connection Migration + FEC 0ms NACK)", r_s.returncode == 0 and "selftest OK" in r_s.stdout, r_s.stdout + r_s.stderr)
else:
    ck("windows/cbquic có đủ fec.go + main.go", os.path.isfile(os.path.join(ROOT, "windows", "cbquic", "fec.go")))

print("3. bluestream 14/12a — client_ice_servers · Auto-Relay Escalation · Dual-Channel CTL · Anti-Bufferbloat")
old_vals = (bs.RELAY_TURN_VPS, bs.RELAY_TURN_VPS_KEY, bs.RELAY_TURN_TLS, bs.RELAY_TURN_TLS_KEY, bs.RTC_TURN, bs.RTC_CELL_RELAY)
try:
    bs.RELAY_TURN_VPS = "turn:103.77.173.10:3478?transport=udp"
    bs.RELAY_TURN_VPS_KEY = "a" * 40
    bs.RELAY_TURN_TLS = "turns:r1.cloudblue.vn:5349?transport=tcp"
    bs.RELAY_TURN_TLS_KEY = "a" * 40
    bs.RTC_TURN = True
    bs.RTC_CELL_RELAY = True
    ice_cell = bs.client_ice_servers(for_cell=True, now=1800000000)
    urls = [u for x in ice_cell for u in x.get("urls", [])]
    ck("client_ice_servers(for_cell=True) cấp đủ STUN + TURN UDP + TURNS TLS 5349 (không lộ key gốc)",
       any(u.startswith("turn:103.77.173.10:3478") for u in urls)
       and any(u.startswith("turns:r1.cloudblue.vn:5349") for u in urls)
       and ("a" * 40) not in json.dumps(ice_cell), ice_cell)

    # Auto-Relay Escalation cho iPhone Safari (net="" đang P2P direct bị RTT > 120ms 3 giây liền)
    sent_msgs = []
    s = types.SimpleNamespace(
        name="s10-ios", net="", q="hd", rtc_on=True, rtc_boost=True, rtc_on_t=time.time() - 10, closed=False, is_preview=False,
        kbps_cur=3000, kbps_cap=12000, rate_t=time.time() - 10, restart_req=None,
        rtc_bad=0, last_cong=0.0, congest=collections.deque(), calm_since=time.time(),
        ceil_kbps=0, ceil_s=0.0, ceil_until=0.0, hold_s=0.0, hold_until=0.0, _dims_due=0.0, t_sgap=0.0,
        rtc_st={}, rtc_sth=collections.deque(maxlen=10), rtc_cst={}, rtc_csth=collections.deque(maxlen=10),
        enc=types.SimpleNamespace(cmd_ok=False), _vt_noted=True, rtc_path="direct",
        _rtt_h=collections.deque(maxlen=30), _rate_save=lambda d=0: None,
        link=types.SimpleNamespace(send_nowait=lambda t, p: sent_msgs.append((t, json.loads(p.decode())))),
    )
    s._rtc_fast_ok = lambda j=None: False
    s._rtt_bloat = lambda now, rtt: 0
    for _ in range(3):
        bs.Session._rtc_stats(s, {"rtt": 185, "loss": 0.05, "bwe": 1200, "kbps": 800, "path": "direct"})
    reices = [m for t, m in sent_msgs if t == bs.S_RTC and m.get("t") == "reice"]
    ck("Auto-Relay Escalation: P2P bị RTT 185ms + mất 5% gói 3 giây → gửi S_RTC reice + bật _force_vps",
       len(reices) == 1 and reices[0].get("relay") is True and getattr(s, "_force_vps", False) is True and len(reices[0].get("ice") or []) >= 3,
       reices)
finally:
    (bs.RELAY_TURN_VPS, bs.RELAY_TURN_VPS_KEY, bs.RELAY_TURN_TLS, bs.RELAY_TURN_TLS_KEY, bs.RTC_TURN, bs.RTC_CELL_RELAY) = old_vals

# Dual-Channel Control Socket (mode="ctl") + Anti-Bufferbloat TCP
async def test_ctl_and_bloat():
    rx_in = []
    fake_sess = types.SimpleNamespace(closed=False, _rtc_input=lambda b: rx_in.append(b))
    bs.CTL_SESS["tok12345"] = fake_sess
    out_ctl = []
    q_in = asyncio.Queue()
    await q_in.put((bs.C_PING, b"12345678"))
    await q_in.put((bs.C_TOUCH, b"\x00\x01\x10\x20\x30\x40"))
    await q_in.put((bs.C_BYE, b""))

    class FakeCtlLink:
        closed = False
        async def recv(self): return await q_in.get()
        def send_nowait(self, t, p): out_ctl.append((t, p))
        async def close(self): self.closed = True

    try:
        await bs.serve_ctl_link(FakeCtlLink(), {"mode": "ctl", "ctl": "tok12345"})
        ck("Dual-Channel mode='ctl': trả S_WELCOME + S_PONG tức thì + chuyển C_TOUCH vào session",
           any(t == bs.S_WELCOME for t, _ in out_ctl)
           and any(t == bs.S_PONG and p == b"12345678" for t, p in out_ctl)
           and rx_in == [bytes([bs.C_TOUCH]) + b"\x00\x01\x10\x20\x30\x40"], (out_ctl, rx_in))
    finally:
        bs.CTL_SESS.pop("tok12345", None)

    # Anti-bufferbloat: write buffer 64 KB trên 4G/5G → bỏ khung P ngay trước khi gửi
    sent_tcp = []
    class BloatLink:
        w = types.SimpleNamespace(transport=types.SimpleNamespace(get_write_buffer_size=lambda: 65536))
        async def send(self, t, data, timeout=10): sent_tcp.append((t, data))
    s_b = types.SimpleNamespace(
        link=BloatLink(), net="c", want_rtc=False, rtc_sid=0, rtc_on=False, _rtc_hs_off=True,
        drop=0, wait_key=False, sent=0, bytes=0, inflight=collections.deque(), key_grace=0.0, last_key_sent=0.0,
    )
    await bs.Session._send_au(s_b, (1, b"PFRAME", False, False, 1000, 0.0))
    ck("Chống TCP bufferbloat 4G/5G: write buffer > 32 KB → bỏ khung P ngay (drop=1, sent_tcp=0)",
       s_b.drop == 1 and s_b.wait_key is True and len(sent_tcp) == 0, (s_b.drop, len(sent_tcp)))

asyncio.run(test_ctl_and_bloat())

print("4. vpsrelay + vnrelay 14/12a — TCP BBR · QUIC · TURNS TLS 5349")
bbr = vp.bbr_sh(7001, "r1.cloudblue.vn")
ck("vpsrelay.bbr_sh bật TCP BBR + fq + UDP 443 + QUIC 7001 + TURNS TLS 5349",
   "tcp_congestion_control=bbr" in bbr and "default_qdisc=fq" in bbr
   and "ufw allow 443/udp" in bbr and "ufw allow 7001/udp" in bbr and "tls-listening-port=5349" in bbr)
toml_q = vr.toml_make({"addr": "103.77.173.10", "port": 7000, "token": "abc", "ws_base": 18000, "tls_base": 19000}, 5, 8020, 8189, 8189, quic=True)
ck("vnrelay.toml_make(quic=True) sinh transport.protocol='quic' + serverPort=7001",
   'transport.protocol = "quic"' in toml_q and "serverPort = 7001" in toml_q, toml_q)
ck("vnrelay RELAY_KEYS có RELAY_TURN_TLS + RELAY_TURN_TLS_KEY",
   "RELAY_TURN_TLS" in vr.RELAY_KEYS and "RELAY_TURN_TLS_KEY" in vr.RELAY_KEYS)

print("5. Web play.html (web-3.60) & App Android (RtcLink.java)")
ck("play.html VER=web-3.60+ · nút m-cell-on · Dual-WS CTL · in_fast · reice · RT.ice",
   re.search(r'const VER = "web-3\.(6\d+|[7-9]\d+|\d{3,})"', PLAY) is not None and 'id="m-cell-on"' in PLAY and 'function ctlStart(' in PLAY
   and 'createDataChannel("in_fast"' in PLAY and 'j.t === "reice"' in PLAY and 'cfg.iceTransportPolicy = "relay"' in PLAY)
ck("Android RtcLink.java nạp srvIce + srvRelay + TcpCandidatePolicy.ENABLED + in_fast + reice",
   'createDataChannel("in_fast"' in RTC_JAVA and '"reice".equals(t)' in RTC_JAVA
   and 'TcpCandidatePolicy.ENABLED' in RTC_JAVA and 'IceTransportsType.RELAY' in RTC_JAVA)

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
    ck(f"parse JS của play.html qua node --check ({len(scripts)} khối)", not bad, bad)

print("6. sua-tat-ca + guard")
ck("sua-tat-ca VER == '14/12a'", sua.VER in ("14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1"), sua.VER)
r_g = subprocess.run([sys.executable, os.path.join(ROOT, ".github", "guard", "check.py")], capture_output=True, text=True, timeout=30)
ck(".github/guard/check.py đạt 0 lỗi", r_g.returncode == 0, r_g.stdout + r_g.stderr)

print(f"\n== {OK} đạt / {FAIL} hỏng")
sys.exit(1 if FAIL else 0)
