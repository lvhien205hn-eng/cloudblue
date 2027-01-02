# -*- coding: utf-8 -*-
"""06/12a — đường UDP (WebRTC) cho web: cbrtc.exe (Go · pion) + RtcHub trong bluestream + play.html web-3.24.

    1. RtcHub ↔ cbrtc giả (asyncio): xác thực / chào · offer → answer (sid) · khung hình [cờ][pts][Annex-B] · đóng · tin state / PLI / stats / "in"
       chuyển đúng phiên · cbrtc chết → mọi phiên về TCP
    2. Logic phiên: offer khi máy chủ chưa bật → err · "on" → thôi gửi hình TCP (khung đi cbrtc) · "off" / cbrtc dừng → về TCP chờ khung khoá,
       bitrate về mức của TCP · mất gói 3 lần liền → hạ · đường khoẻ → tăng nhanh 1 lần · tăng thường chỉ khi ước lượng đủ chỗ ·
       kênh "in" chỉ nhận loại thao tác
    3. Mã nguồn bluestream: _receiver đi chung _input · bỏ ACK khi UDP · WELCOME rtc chỉ khi cbrtc sẵn sàng · UPnP UDP · tường lửa theo chương trình
    4. Web play.html: HELLO rtc · bộ loại thao tác khớp máy chủ · bỏ S_VIDEO khi on · tự về TCP · cú pháp JS (node --check)
    5. Phát hành: BS_SUB / sua-tat-ca VER / FILES / MARK_RUN / MUST / guard · cb-gen ≥ 2026120601 · md5 ghim = cbrtc.exe · tài liệu giao thức §7
"""
import asyncio, hashlib, importlib.util, io, json, os, re, shutil, struct, subprocess, sys, tempfile, time, types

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


bs = load_mod("bluestream_0612a", "windows", "bluestream.py")
sua = load_mod("sua_0612a", "windows", "sua-tat-ca.py", silence_stdout=True)
grd = load_mod("guard_0612a", ".github", "guard", "check.py")
BSS = rd("windows", "bluestream.py")
SUA = rd("windows", "sua-tat-ca.py")
WEB = rd("blueroblox-site", "play.html")
DOC = rd("docs", "STREAM-PROTOCOL.md")
GO = rd("windows", "cbrtc", "main.go")
bs.log = lambda *a: None


# ========================================================================= 1. RtcHub ↔ cbrtc giả
print("1. RtcHub ↔ cbrtc giả (khung nội bộ [u32 dài][u8 loại][u32 sid][dữ liệu])")


class FakeSess:
    def __init__(self):
        self.calls = []; self.rtc_sid = 0; self.name = "cp_thu"; self.closed = False
    def _rtc_state(self, s): self.calls.append(("state", s))
    def _rtc_pli(self): self.calls.append(("pli",))
    def _rtc_stats(self, j): self.calls.append(("stats", j))
    def _rtc_input(self, b): self.calls.append(("in", bytes(b)))
    def _rtc_stop(self, why, tell=True): self.calls.append(("stop", why)); self.rtc_sid = 0


async def hub_test():
    got, key = [], "khoa-thu"
    ready = asyncio.Event()

    async def fake_cbrtc(r, w):
        def snd(t, sid, body=b""):
            w.write(struct.pack(">IBI", 5 + len(body), t, sid) + body)
        try:
            while True:
                n, t, sid = struct.unpack(">IBI", await r.readexactly(9))
                body = await r.readexactly(n - 5) if n > 5 else b""
                got.append((t, sid, body))
                if t == 0x00:
                    if body.decode() != key: w.close(); return
                    snd(0x80, 0, json.dumps({"ver": "06.12a", "udp": 8189}).encode())
                elif t == 0x01:
                    snd(0x81, sid, json.dumps({"sdp": "v=0\r\nanswer"}).encode())
                    snd(0x82, sid, json.dumps({"s": "connected"}).encode())
                    snd(0x83, sid)
                    snd(0x84, sid, json.dumps({"bwe": 3000, "kbps": 1400, "loss": 0.0, "rtt": 12}).encode())
                    snd(0x85, sid, bytes([0x10, 0, 0, 0x80, 0, 0x80, 0]))
                    snd(0x84, 999, b"{}")                                     # phiên lạ → bỏ qua
                    await w.drain(); ready.set()
                elif t == 0x03:
                    ready.set()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            w.close()

    srv = await asyncio.start_server(fake_cbrtc, "127.0.0.1", 0)
    port = srv.sockets[0].getsockname()[1]
    hub = bs.RtcHub()
    ck("hub mới: chưa sẵn sàng → offer trả lỗi ngay", (await hub.offer(FakeSess(), "v=0", 1000)).get("err", "").startswith("đường UDP chưa sẵn sàng"))
    r, w = await asyncio.open_connection("127.0.0.1", port)
    hub.w = w; hub._send(hub.T_AUTH, 0, key.encode())
    rd_task = asyncio.ensure_future(hub._reader(r))
    for _ in range(50):
        if hub.ver: break
        await asyncio.sleep(0.02)
    ck("cbrtc chào sau khi nhận khoá (ver)", hub.ver == "06.12a", hub.ver)
    hub.ready = True
    s = FakeSess()
    res = await hub.offer(s, "v=0\r\noffer", 1500)
    ck("offer → answer + sid (sid > 0)", res.get("sdp") == "v=0\r\nanswer" and res.get("sid", 0) > 0, res)
    sid = res.get("sid", 0); s.rtc_sid = sid
    off = [b for t, i, b in got if t == 0x01]
    ck("cbrtc nhận offer JSON {sdp, kbps} (06/12k: + pd playout-delay)", off and {k: v for k, v in json.loads(off[0]).items() if k != "pd"} == {"sdp": "v=0\r\noffer", "kbps": 1500}
       and json.loads(off[0]).get("pd") in (None, [10, 100], [10, 80]), off)   # 22/12a: 4G/5G 10–100 · Wi-Fi 10–80
    await asyncio.wait_for(ready.wait(), 3); ready.clear()
    await asyncio.sleep(0.1)
    kinds = [c[0] for c in s.calls]
    ck("tin state / PLI / stats / 'in' của cbrtc tới đúng phiên (phiên lạ bị bỏ)", kinds == ["state", "pli", "stats", "in"]
       and s.calls[0][1] == "connected" and s.calls[2][1]["bwe"] == 3000 and s.calls[3][1][0] == 0x10, s.calls)
    au = b"\x00\x00\x00\x01\x67\x42\x00\x00\x00\x01\x65" + b"\x88" * 3000
    hub.au(sid, True, 123456789, au)
    hub.au(sid + 77, True, 1, b"x")                                           # sid không còn → không gửi
    await w.drain(); await asyncio.sleep(0.15)
    aus = [(i, b) for t, i, b in got if t == 0x02]
    ck("khung hình → cbrtc: [cờ khoá][pts µs][Annex-B nguyên vẹn], sid lạ không gửi",
       len(aus) == 1 and aus[0][0] == sid and aus[0][1][0] == 1 and struct.unpack(">Q", aus[0][1][1:9])[0] == 123456789 and aus[0][1][9:] == au, len(aus))
    hub.close(sid); await w.drain(); await asyncio.wait_for(ready.wait(), 3)
    ck("đóng phiên → gửi tClose, phiên rời sổ", any(t == 0x03 and i == sid for t, i, b in got) and sid not in hub.sess)
    s2 = FakeSess(); r2 = await hub.offer(s2, "v=0\r\n2", 900); s2.rtc_sid = r2.get("sid", 0)
    ck("sid tăng dần cho phiên mới", r2.get("sid", 0) > sid, r2)
    hub._drop_all("cbrtc dừng")
    ck("cbrtc chết → phiên đang mở về TCP (_rtc_stop) · hub hết sẵn sàng · sổ trống",
       ("stop", "cbrtc dừng") in s2.calls and not hub.ready and not hub.sess and hub.w is None, s2.calls)
    rd_task.cancel()
    srv.close()
    try: await asyncio.wait_for(srv.wait_closed(), 2)
    except Exception: pass

asyncio.run(asyncio.wait_for(hub_test(), 30))


# ========================================================================= 2. Logic phiên
print("2. Logic phiên (on / off / hạ / tăng / kênh in)")
SENT, AUS, CLOSED = [], [], []


class FakeHub:
    ready = True
    def au(self, sid, key, pts, data): AUS.append((sid, key, pts, len(data)))
    def close(self, sid): CLOSED.append(sid)
    async def offer(self, s, sdp, kbps): return {"sid": 41, "sdp": "v=0 ans"}


bs.RTC_HUB = FakeHub()


class Link:
    def __init__(self): self.out = []
    def send_nowait(self, t, p=b""): self.out.append((t, p))
    async def send(self, t, p=b"", timeout=None): self.out.append((t, p))


def mk():
    S = bs.Session
    s = types.SimpleNamespace()
    for k in ("_rtc_msg", "_rtc_offer", "_rtc_stop", "_rtc_state", "_rtc_pli", "_rtc_stats", "_rtc_raise_ok", "_rtc_input", "_send_au", "_raise_to",
              "_rtc_vui", "_rtc_diag", "_rtt_bloat", "_rtc_fast_ok", "_rtc_fast"):     # 10/12a: bộ điều nhanh (phiên giả không có bộ nén B → luật cũ)                            # 06/12g: SPS khung đi UDP · nhật ký về TCP
        setattr(s, k, getattr(S, k).__get__(s))
    s.link = Link(); s.name = "cp_thu"; s.closed = False; s.is_preview = False; s.want_rtc = True
    s.rtc_sid = 0; s.rtc_on = False; s.rtc_on_t = 0.0; s.rtc_bad = 0; s.rtc_boost = False; s.rtc_n = 0; s.rtc_in_n = 0
    s.rtc_st = {}; s.rtc_cst = {}
    s._vui_said = False; s.t_au = 0.0; s.rtc_csth = __import__("collections").deque(maxlen=6); s.rtc_sth = __import__("collections").deque(maxlen=6)   # 06/12g
    s.inflight = __import__("collections").deque([(1, 10, time.time())]); s.ack_pts = 5; s.wait_key = False
    s.sent = 0; s.bytes = 0; s.key_grace = 0; s.last_key_sent = 0.0; s.last_restart = 0.0; s.restart_req = None
    s.cur_q = "bal"; s.q = "auto"; s.kbps_req = 0; s.kbps_cur = 1500; s.kbps_cap = 3000
    s.congest = __import__("collections").deque(); s.calm_since = 0; s.rate_t = 0; s.ceil_kbps = 0; s.ceil_s = 0; s.ceil_until = 0
    s.hold_s = 0; s.hold_until = 0; s.last_cong = 0; s.saved = []
    s._rate_save = lambda bump=0: s.saved.append(bump)
    s._cbv = lambda: False; s._kcmd = lambda: False; s._cbv_key = lambda force=False: None     # 06/12g: _kcmd = cbvideo hoặc scrcpy bản cbsec
    s.ctl = object(); s.inputs = []
    s._input = lambda t, p: s.inputs.append((t, bytes(p)))
    return s


s = mk(); s.want_rtc = False
s._rtc_msg(json.dumps({"t": "offer", "sdp": "v=0 x"}).encode())
ck("máy chủ không nhận UDP cho phiên này → S_RTC err (không mở cbrtc)", s.link.out and s.link.out[0][0] == bs.S_RTC and json.loads(s.link.out[0][1])["t"] == "err", s.link.out)

s = mk()
asyncio.run(s._rtc_offer("v=0 x"))
ck("offer → S_RTC answer + giữ sid", s.rtc_sid == 41 and json.loads(s.link.out[-1][1]) == {"t": "answer", "sdp": "v=0 ans"}, s.link.out)
asyncio.run(s._send_au((1, b"\x00" * 100, True, False, 777, 0)))
ck("chưa 'on': khung đi CẢ cbrtc lẫn TCP", len(AUS) == 1 and any(t == bs.S_VIDEO for t, p in s.link.out), (AUS, [t for t, p in s.link.out]))
s._rtc_msg(json.dumps({"t": "on", "ms": 640}).encode())
ck("'on' → rtc_on, bỏ sổ ACK", s.rtc_on and not s.inflight and s.ack_pts is None)
n_tcp = sum(1 for t, p in s.link.out if t == bs.S_VIDEO)
asyncio.run(s._send_au((1, b"\x00" * 100, False, False, 778, 0)))
ck("đã 'on': khung CHỈ đi cbrtc (TCP không gửi hình), vẫn đếm sent / bytes", len(AUS) == 2 and sum(1 for t, p in s.link.out if t == bs.S_VIDEO) == n_tcp
   and s.sent == 2 and s.bytes == 200)
s._rtc_input(bytes([0x10, 0, 0, 1, 0, 2, 0])); s._rtc_input(bytes([0x15, 1, 2])); s._rtc_input(bytes([0x1A] + [0] * 8)); s._rtc_input(b"")
ck("kênh 'in': chỉ nhận loại thao tác (chạm qua · PING / ACK / rỗng bị bỏ)", s.inputs == [(0x10, bytes([0, 0, 1, 0, 2, 0]))] and s.rtc_in_n == 1, s.inputs)
# mất gói 3 lần liền → hạ
s.kbps_cur = 3000; s.rate_t = 0
for _ in range(3): s._rtc_stats({"loss": 0.12, "bwe": 2000, "kbps": 2500, "rtt": 30})
ck("mất 12% gói 3 báo cáo liền → hạ ≤ 0,75× (theo ước lượng) + bật lại bộ nén ở mức mới", s.kbps_cur <= 2250 and s.restart_req == "quality" and s.saved, (s.kbps_cur, s.restart_req))
s2 = mk(); s2.rtc_sid = 41; s2.rtc_on = True; s2.rtc_on_t = time.time() - 6
s2._rtc_stats({"loss": 0.0, "bwe": 3000, "kbps": 1400, "rtt": 15})
ck("vừa lên UDP, đường khoẻ (ước lượng 3000) → tăng nhanh 1 lần 1500 → 2400 kbps", s2.kbps_cur == 2400 and s2.restart_req == "quality" and s2.rtc_boost, (s2.kbps_cur, s2.restart_req))
s3 = mk(); s3.rtc_sid = 41; s3.rtc_on = True; s3.rtc_on_t = time.time() - 6; s3.last_cong = 0
s3.rtc_st = {"_t": time.time() - 10, "bwe": 9000, "loss": 0}
ck("tăng thường: số liệu UDP cũ (> 3 giây) → chưa tăng", s3._rtc_raise_ok(time.time()) is False)
s3.rtc_st = {"_t": time.time(), "bwe": 1000, "loss": 0}
ck("… ước lượng không đủ chỗ (< 1,25× mức mới) → chưa tăng", s3._rtc_raise_ok(time.time()) is False)
s3.rtc_st = {"_t": time.time(), "bwe": 9000, "loss": 0.0}
ck("… ước lượng đủ, không mất gói → được tăng · đường TCP không bị chặn bởi luật này", s3._rtc_raise_ok(time.time()) is True and mk()._rtc_raise_ok(time.time()) is True)
# về TCP
s4 = mk(); s4.rtc_sid = 41; s4.rtc_on = True; s4.kbps_cur = 5200
CLOSED.clear(); s4._rtc_stop("UDP failed")
ck("về TCP: đóng cbrtc · chờ khung khoá · bitrate về mức của TCP (Cân bằng 3000) · báo web 'down'",
   CLOSED == [41] and s4.wait_key and not s4.rtc_on and s4.rtc_sid == 0 and s4.kbps_cur == 3000 and s4.restart_req == "quality"
   and json.loads(s4.link.out[-1][1])["t"] == "down", (CLOSED, s4.kbps_cur, s4.link.out[-1:]))
s5 = mk(); s5.rtc_sid = 41; s5.rtc_on = True
s5._rtc_msg(json.dumps({"t": "off", "why": "đứng hình UDP 2.6 giây"}).encode())
ck("web báo 'off' → về TCP, KHÔNG gửi lại 'down'", not s5.rtc_on and s5.wait_key and not s5.link.out)
s6 = mk(); s6.rtc_sid = 41
s6._rtc_state("failed")
ck("cbrtc báo failed trước 'on' → đóng phiên (web tự về TCP khi nhận 'down')", s6.rtc_sid == 0 and json.loads(s6.link.out[-1][1])["t"] == "down")
s7 = mk(); s7.rtc_sid = 41; s7.rtc_on = True; s7.last_key_sent = time.time() - 5; s7.last_restart = time.time() - 5
s7._rtc_pli()
ck("trình duyệt xin khung khoá (PLI) khi > 2,5 giây chưa có khung khoá → bật lại bộ nén lấy khung khoá", s7.restart_req == "key")
s8 = mk(); s8.rtc_sid = 41; s8.rtc_on = True; s8.last_key_sent = time.time() - 0.5; s8.last_restart = time.time() - 9
s8._rtc_pli()
ck("… vừa có khung khoá → không bật lại bộ nén (khỏi đứng hình)", s8.restart_req is None)

# ========================================================================= 3. Mã nguồn bluestream
print("3. Mã nguồn bluestream")
rcv = BSS[BSS.index("    async def _receiver(self):\n        last_pong"):] if "    async def _receiver(self):\n        last_pong" in BSS else BSS
ck("_receiver: thao tác đi chung _input (TCP / WebSocket = kênh 'in'), C_RTC → _rtc_msg, ACK bỏ khi UDP",
   re.search(r"if t in RTC_INPUT:\s+self\._input\(t, p\)", BSS) and re.search(r"elif t == C_RTC:\s+self\._rtc_msg\(p\)", BSS)
   and "if not self.rtc_on: self._on_ack(" in BSS)
ck("RTC_INPUT = chạm · phím · chữ · cuộn · lệnh · dán", bs.RTC_INPUT == (bs.C_TOUCH, bs.C_KEY, bs.C_TEXT, bs.C_SCROLL, bs.C_CMD, bs.C_CLIP) and (bs.C_RTC, bs.S_RTC) == (0x1E, 0x8B))
ck("WELCOME rtc=1 chỉ khi phiên xin + cbrtc sẵn sàng · xem trước không dùng UDP",
   'if self.want_rtc and RTC_HUB.ready: wel["rtc"] = 1' in BSS and 'self.want_rtc = bool(hello.get("rtc")) and not self.is_preview and RTC_ON' in BSS)
ck("app chậm (ACK) không bỏ khung khi hình đi UDP · Tự động lên tới RTC_AUTO_KBPS khi UDP",
   "if not self.rtc_on and self._behind_ms() > lim:" in BSS and "elif self.rtc_on and self.q == \"auto\": kbps = max(kbps, RTC_AUTO_KBPS)" in BSS and bs.RTC_AUTO_KBPS >= 3000)
ck("UPnP mở thêm cổng UDP (cùng hàm, proto) · tường lửa theo chương trình cbrtc.exe",
   'upnp_open(port=RTC_UDP_PORT, proto="UDP")' in BSS and '("NewProtocol", proto)' in BSS and "f\"program={RTC_EXE}\"" in BSS)
ck("cbrtc chạy bằng khoá ngẫu nhiên mỗi lần (CBRTC_KEY) · nghe 127.0.0.1 · nhật ký logs\\cbrtc.log",
   "secrets.token_hex(16)" in BSS and '"-ctl", f"127.0.0.1:{port}"' in BSS and '"CBRTC_KEY": key' in BSS and '"cbrtc.log"' in BSS)
ck("chỉ chạy cbrtc đúng md5 ghim (tải lại khi sai) · tắt bằng STREAM_RTC=0",
   "if _md5_file(RTC_EXE) == want:" in BSS and 'C.get("STREAM_RTC", "1")' in BSS)
ck("S_STATS: u / urtt cho mọi khách, ubwe / uloss / uin chỉ admin", 'st["u"] = 1' in BSS and 'if self._adm(): st["ubwe"]' in BSS)

# ========================================================================= 4. Web
print("4. Web play.html")
m = re.search(r"const RTC_IN = new Set\(\[([^\]]+)\]\)", WEB)
web_in = tuple(int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]+", m.group(1))) if m else ()
ck("web-3.24+ · HELLO gửi rtc:1 khi dùng được · WELCOME rtc → rtcStart", re.search(r'const VER = "web-3\.(2[4-9]|[3-9]\d|\d{3,})"', WEB) and "rtcCan() ? { rtc: 1 } : {}" in WEB
   and ("RT.want = !!j.rtc; if (RT.want && rtcCan()) rtcStart();" in WEB or "RT.want = !!j.rtc; if (RT.want) rtcSiteChk(); if (RT.want && rtcCan()) rtcStart();" in WEB))
ck("bộ loại thao tác đi kênh 'in' của web KHỚP máy chủ", web_in == bs.RTC_INPUT, web_in)
ck("send(): thao tác đi kênh 'in' khi UDP on (không thì WebSocket) · S_VIDEO bị bỏ khi on · S_RTC xử lý",
   ("return (RT.on && RTC_IN.has(type) && rtcSend(type, payload)) || wsSend(P.ws, type, payload);" in WEB
    or ("const ok = (IR.route === \"dc\" && rtcSend(type, payload)) || wsSend(P.ws, type, payload);" in WEB and "if (!RT.on || !dc || dc.readyState !== \"open\") return false;" in WEB))   # 06/12b: giữ đường thao tác
   and "if (t === T.VIDEO) { if (RT.on) return;" in WEB and "if (t === T_RTC_S) return rtcMsg(json(p));" in WEB)
ck("chỉ 'on' sau 3 khung UDP · khởi đầu bộ đệm 0 (playoutDelayHint) · H.264 packetization-mode=1 ưu tiên",
   "if (RT.n >= 3) {" in WEB and ("e.receiver.playoutDelayHint = 0" in WEB or ("playoutDelayHint" in WEB and "rtcSetJB(0)" in WEB)) and "packetization-mode=1" in WEB)
ck("tự về TCP: chưa on mà TCP có hình 6 giây · on mà đứng 2,5 giây khi máy chủ vẫn gửi · failed · thử lại 15 s / 60 s / 5 phút",
   "now - RT.offT > 6000 && P.lastVid > RT.offT + 2000" in WEB and "now - RT.lastF > 2500" in WEB and "[15000, 60000, 300000]" in WEB
   and 'pc.connectionState === "failed"' in WEB)
ck("về TCP: xin khung khoá · đóng khi rời máy / đỗ nền (báo 'off') · ô lưới / xem trước / máy PC không dùng · tắt ?rtc=0",
   "if (was) { P.needKey = true; P.lastAsk = 0; askKey(); swFlush(); }" in WEB and ("stopTimers(); rtcClose();" in WEB or "stopTimers(); irFlush(true); rtcClose();" in WEB)
   and 'wsSendJSON(ws, T_RTC, { t: "off", why: "đỗ nền" })' in WEB and '!PREVIEW && !TILE && P.kind !== "pc"' in WEB and 'Q.get("rtc") !== "0"' in WEB
   and re.search(r"const RTC_DEF = (true|false);", WEB) and 'Q.get("rtc") === "1"' in WEB)
node = shutil.which("node")
if node:
    blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", WEB, re.S)
    bad = []
    with tempfile.TemporaryDirectory() as td:
        for i, b in enumerate(blocks):
            f = os.path.join(td, f"b{i}.js"); open(f, "w", encoding="utf-8").write(b)
            r = subprocess.run([node, "--check", f], capture_output=True, text=True)
            if r.returncode: bad.append(r.stderr[-400:])
    ck("cú pháp JS của play.html (node --check từng khối <script>)", not bad, bad)
    tops = {}
    for i, b in enumerate(blocks):
        for nm in re.findall(r"^(?:const|let|class|function)\s+([A-Za-z_$][\w$]*)", b, re.M):
            tops.setdefault(nm, set()).add(i)
    dup = [k for k, v in tops.items() if len(v) > 1]
    ck("không trùng tên cấp cao giữa các khối <script> (RT / RTC_IN / T_RTC …)", not [d for d in dup if d.startswith(("RT", "rtc", "T_RTC", "HAS_RTC"))], dup)
else:
    print("  (bỏ qua node --check: máy không có node)")

# ========================================================================= 5. Phát hành
print("5. Phát hành")
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
cb = os.path.join(ROOT, "windows", "cbrtc.exe")
md5 = hashlib.md5(open(cb, "rb").read()).hexdigest() if os.path.isfile(cb) else ""
ck("bluestream BS_SUB 06/12a+ · cb-gen ≥ 2026120601 · dòng khởi động", bs.BS_SUB in ("06/12a", "06/12b", "06/12e", "06/12g") and gen(BSS) >= 2026120601 and 'log("bản 06/12a: đường UDP' in BSS)
ck("sua-tat-ca VER 06/12a+ · cb-gen ≥ 2026120601 · FILES + MARK_RUN + MUST",
   sua.VER in ("06/12a", "06/12b", "06/12c", "06/12d", "06/12e", "06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120601 and ("windows/bluestream.py", "bluestream.py", f'BS_SUB = "{bs.BS_SUB}"', "bluestream") in sua.FILES
   and sua.MARK_RUN["bluestream"].startswith(("bản 06/12a: đường UDP", "bản 06/12b: đường UDP", "bản 06/12e: đường UDP", "bản 06/12g: lệnh tại chỗ")) and 'log("' + sua.MARK_RUN["bluestream"] in BSS
   and "class RtcHub" in sua.MUST["bluestream.py"] and "def ensure_cbrtc(" in sua.MUST["bluestream.py"])
ck("guard: MUST bluestream có RtcHub + ensure_cbrtc", "class RtcHub" in grd.MUST["windows/bluestream.py"] and "def ensure_cbrtc(" in grd.MUST["windows/bluestream.py"])
ck("md5 ghim trong bluestream = windows/cbrtc.exe trong kho", md5 and bs.RTC_FILE == ("cbrtc.exe", md5), (bs.RTC_FILE, md5))
ck("nguồn cbrtc (Go · pion): 1 cổng UDP chung · GCC · NACK · kênh 'in' · thoát khi bluestream ngắt · khoá CBRTC_KEY",
   "NewUDPMuxDefault" in GO and "gcc.NewSendSideBWE" in GO and '"nack"' in GO and 'dc.Label() != "in"' in GO and "bluestream đã ngắt — thoát" in GO
   and 'os.Getenv("CBRTC_KEY")' in GO and os.path.isfile(os.path.join(ROOT, "windows", "cbrtc", "go.mod")))
ck("tài liệu giao thức §7 (UDP / WebRTC)", "## 7. UDP video path (WebRTC)" in DOC and "C_RTC 0x1E" in DOC and "S_RTC 0x8B" in DOC)
if os.name == "nt" and md5:
    r = subprocess.run([cb, "-version"], capture_output=True, text=True, timeout=20)
    ck("cbrtc.exe chạy được (-version)", r.returncode == 0 and any(v in r.stdout for v in ("06.12a", "06.12b", "06.12k", "10.12", "13.12")), r.stdout + r.stderr)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
