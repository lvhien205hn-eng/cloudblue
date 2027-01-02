# -*- coding: utf-8 -*-
"""06/12k — 4G/5G ÍT TRỄ + SIÊU NÉT NÉT HƠN (chủ shop 06/12: "kết nối wifi thì rất mượt mà chuyển qua 4-5gb thì bị delay khá cao" ·
   20:33: "lắm lúc bấm phần nét mà trong ảnh nó vẫn chưa đc thực sự nét").
   1. cbrtc 06.12k: gắn RTP header extension playout-delay (min 10 · max 100 ms) vào MỌI gói hình → bộ đệm chống giật của Chrome /
      app Android không bao giờ > 100 ms. Trước: web tự nâng bộ đệm tới 150–250 ms khi 4G mất gói / ping nhảy. KHÔNG min 0 (libwebrtc
      "low-latency rendering" bỏ đệm hẳn → đo Chrome thật 4G rung: giật gấp ~10 lần).
   2. bluestream: offer gửi "pd" (STREAM_RTC_PD, mặc định "10,100" · "off" = tắt) · nhật ký "bộ đệm chống giật của app ≤ 100 ms" ·
      hạ bitrate khi RTT dồn (hàng chờ trạm 4G/5G không mất gói mà trễ tăng dần) — mốc RTT tính lại sau mỗi lần hạ (ping chỉ nhảy thì không hạ mãi)
   3. bluestream _dims: Siêu nét 10000 kbps (trước 6000) · máy thật Siêu nét cạnh dài 1920 (trước 1600) · Android 9 (nén phần mềm) giữ 6000
   4. web play.html web-3.38: bộ đệm chống giật trần 60 ms (trước 150 / 250) — vẫn đứng hình ≥ 2 lần / 30 giây dù đã kịch 60 thì cho
      lên 100 · tự hạ nhanh hơn (5 giây ổn → −20 ms, trước 10 giây)
   5. Phát hành: cbrtc.exe md5 ghim mới · sua-tat-ca VER 06/12k · cb-gen · MUST + guard có rtc_pd
   6. Màn đứng yên ≠ đứng hình (đo thật S10): cbrtc gán nhãn thời gian RTP theo đồng hồ thật khi nghỉ ≥ 2 giây (trước +16 ms → jitter
      207 ms trên LAN 1 ms) · web chỉ tính "đứng hình" của Chrome khi có khung tới muộn hơn nhãn thời gian > 100 ms · máy chủ bỏ qua báo
      đứng hình của app / web 4,5 giây sau mỗi quãng chính nó không gửi khung (trước: S10 đứng yên → hạ bitrate oan)
"""
import ast, asyncio, collections, hashlib, importlib.util, io, json, os, re, shutil, subprocess, sys, types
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
BSS = rd("windows", "bluestream.py")
BSM = ast.parse(BSS)
def pick(names, g, src=BSS, mod=BSM):
    body = [n for n in mod.body if (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names)
            or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
    exec(compile(ast.Module(body=body, type_ignores=[]), "x.py", "exec"), g)
    return g
def method(cls, name):
    c = next(n for n in BSM.body if isinstance(n, ast.ClassDef) and n.name == cls)
    f = next(n for n in c.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    return ast.get_source_segment(BSS, f)

# ========================================================================= 1
print("1. cbrtc 06.12k: playout-delay trên mọi gói hình")
GO = rd("windows", "cbrtc", "main.go")
ck("VER 06.12k+ (10/12a+: 10.12a+) · URI playout-delay chuẩn libwebrtc", re.search(r'const VER = "(06\.12k|10\.12[a-z]+|13\.12[a-z]+|14\.12[a-z]+)"', GO)
   and 'const pdURI = "http://www.webrtc.org/experiments/rtp-hdrext/playout-delay"' in GO)
ck("pdPayload: kiểm min ≤ max ≤ 40950 ms · đơn vị 10 ms (làm tròn) · dùng rtp.PlayoutDelayExtension",
   "func pdPayload(minMs, maxMs int) ([]byte, bool) {" in GO and "minMs > maxMs || maxMs > 40950" in GO
   and "rtp.PlayoutDelayExtension{MinDelay: uint16((minMs + 5) / 10), MaxDelay: uint16((maxMs + 5) / 10)}" in GO)
ck("chỉ đăng ký extension khi bluestream xin (offer có pd hợp lệ) · số hiệu lấy từ thoả thuận (1…14) · không đề nghị → không gửi",
   "if pd {" in GO and "m.RegisterHeaderExtension(webrtc.RTPHeaderExtensionCapability{URI: pdURI}, webrtc.RTPCodecTypeVideo)" in GO
   and "s.newAPI(o.Kbps, pdb != nil," in GO and "sender.GetParameters().HeaderExtensions" in GO
   and "e.URI == pdURI && e.ID > 0 && e.ID < 15" in GO and re.search(r'^	PD +\[\]int +`json:"pd,omitempty"`', GO, re.M))
ck("mọi gói RTP của khung đều mang extension (mất gói đầu vẫn còn) · answer báo lại pd khi đã bật",
   "if ss.pdID > 0 {\n\t\t\t_ = p.Header.SetExtension(ss.pdID, ss.pdBuf)" in GO and 'ans["pd"] = o.PD' in GO)
PDT = rd("windows", "cbrtc", "pd_test.go")
ck("pd_test.go: 3 bài Go (payload · mọi gói · thoả thuận pion↔pion đầu-cuối) — CI chạy ở bước go test",
   all(("func " + n + "(t *testing.T)") in PDT for n in ("TestPdPayload", "TestPacketizePlayoutDelayEveryPacket", "TestPlayoutDelayNegotiationEndToEnd")))
TST = rd("windows", "cbrtc", "ts_test.go")
ck("nhãn thời gian RTP: nghỉ ≥ 2 giây (màn đứng yên) / pts lùi → theo đồng hồ thật ≤ 10 phút (trước +16 ms → app tưởng mạng rung 200 ms, tự nâng đệm) · ts_test.go",
   "var nowFn = time.Now" in GO and "} else if pts != ss.lastPts && !ss.lastAt.IsZero() {" in GO and "if w := now.Sub(ss.lastAt); w > 0 {" in GO
   and "ss.lastAt = now" in GO and "func TestNextTimingWallClockAfterLongGap(t *testing.T)" in TST)
cb = os.path.join(ROOT, "windows", "cbrtc.exe")
md5 = hashlib.md5(open(cb, "rb").read()).hexdigest() if os.path.isfile(cb) else ""
m = re.search(r'^RTC_FILE = \("cbrtc\.exe", "([0-9a-f]{32})"\)', BSS, re.M)
ck("md5 ghim RTC_FILE KHỚP windows/cbrtc.exe (máy chủ tự tải bản mới theo md5)", m and md5 and m.group(1) == md5, (m and m.group(1), md5))
if os.name == "nt" and md5:
    r = subprocess.run([cb, "-version"], capture_output=True, text=True, timeout=20)
    ck("cbrtc.exe chạy được và báo bản 06.12k+", r.returncode == 0 and ("06.12k" in r.stdout or "10.12" in r.stdout or "13.12" in r.stdout or "14.12" in r.stdout), r.stdout + r.stderr)

# ========================================================================= 2
print("2. bluestream: xin playout-delay · hạ khi RTT dồn")
g2 = pick({"rtc_pd"}, {})
pd = g2["rtc_pd"]
ck('rtc_pd (22/12a: min ép ≥ 5 — min 0 làm libwebrtc bỏ nhịp): "0,100" → [5, 100] · " 0 , 80 " → [5, 80] · "20,20" → [20, 20] · "0.0,100.9" → [5, 100] · "0,3" → [5, 5]',
   pd("0,100") == [5, 100] and pd(" 0 , 80 ") == [5, 80] and pd("20,20") == [20, 20] and pd("0.0,100.9") == [5, 100] and pd("0,3") == [5, 5])
ck('rtc_pd: "off" / "" / None / "100" / "0,100,5" / "50,10" (min > max) / "-1,10" / "0,2000" (> 1000) → None (không gắn, như 06/12b)',
   all(pd(x) is None for x in ("off", "", None, "100", "0,100,5", "50,10", "-1,10", "0,2000")))
ck('mặc định STREAM_RTC_PD "10,100" / "10,50" / "10,35" (KHÔNG min 0 cho 4G/5G) · RTC_BLOAT_MS ≥ 40 (mặc định 100) · cửa sổ RTT 30 giây',
   ('RTC_PD = rtc_pd(C.get("STREAM_RTC_PD", "10,100"))' in BSS or 'RTC_PD = rtc_pd(C.get("STREAM_RTC_PD", "10,50"))' in BSS or 'RTC_PD = rtc_pd(C.get("STREAM_RTC_PD", "10,35"))' in BSS) and 'RTC_BLOAT_MS = max(40, _int_conf("STREAM_RTC_BLOAT_MS", 100))' in BSS
   and re.search(r"^RTC_RTT_WIN = 30\.0", BSS, re.M))

# --- RtcHub.offer gửi pd và trả lại pd của cbrtc
SENT = []
gh = {"asyncio": asyncio, "json": json, "RTC_PD": [10, 100], "rtc_mob": lambda s: getattr(s, "net", "") == "c"}
exec(compile("class H:\n    T_OFFER = 0x81\n    " + method("RtcHub", "offer"), "offer.py", "exec"), gh)
def mk_hub(reply):
    h = gh["H"](); h.ready = True; h.nsid = 0; h.pend = {}; h.sess = {}; h.opened = 0; h.why = ""; h.closed = []
    h._push_conf = lambda: None
    h.close = lambda sid: h.closed.append(sid)
    def _send(t, sid, payload):
        o = json.loads(payload.decode()); SENT.append(o)
        asyncio.get_running_loop().call_soon(h.pend[sid].set_result, reply(o))
        return True
    h._send = _send
    return h
r1 = asyncio.run(mk_hub(lambda o: {"sdp": "v=0", "pd": o.get("pd")}).offer(object(), "OFFER", 3000))
ck('offer → cbrtc có "pd": [10, 100] · kết quả có "pd" cbrtc trả về', SENT and SENT[-1] == {"sdp": "OFFER", "kbps": 3000, "pd": [10, 100]}
   and r1 == {"sid": 1, "sdp": "v=0", "pd": [10, 100]}, (SENT, r1))
r2 = asyncio.run(mk_hub(lambda o: {"sdp": "v=0"}).offer(object(), "OFFER", 0))
ck("cbrtc cũ / trình duyệt không đề nghị extension → pd None (phiên vẫn mở bình thường)", r2 == {"sid": 1, "sdp": "v=0", "pd": None}, r2)
gh["RTC_PD"] = None; SENT.clear()
asyncio.run(mk_hub(lambda o: {"sdp": "v=0"}).offer(object(), "OFFER", 1500))
ck('STREAM_RTC_PD=off → offer KHÔNG có "pd" (cbrtc không gắn)', SENT == [{"sdp": "OFFER", "kbps": 1500}], SENT)

# --- _rtc_offer ghi nhật ký 1 lần / phiên
LOGS = []; LINK = []
class FakeHub2:
    async def offer(self, s, sdp, kbps): return {"sid": 7, "sdp": "ANS", "pd": [10, 100]}
    def close(self, sid): pass
go = {"asyncio": asyncio, "json": json, "RTC_HUB": FakeHub2(), "rtc_vps_addr": lambda: None, "rtc_sdp_add_vps": lambda s, a: s,
      "S_RTC": 0x8B, "log": LOGS.append}
exec(compile("class S:\n    " + method("Session", "_rtc_offer"), "ro.py", "exec"), go)
so = go["S"](); so.rtc_sid = 0; so.closed = False; so.kbps_cur = 3000; so.kbps_cap = 3000; so.name = "Máy 1"
so.link = types.SimpleNamespace(send_nowait=lambda t, b: LINK.append((t, json.loads(b.decode()))))
so._rtc_stop = lambda why, tell=True, note="fall": setattr(so, "rtc_sid", 0)
asyncio.run(so._rtc_offer("O1")); asyncio.run(so._rtc_offer("O2"))
ck('_rtc_offer: nhật ký "bộ đệm chống giật của app ≤ 100 ms" CHỈ 1 lần · answer vẫn gửi cả 2 lần',
   sum("đường UDP: bộ đệm chống giật của app ≤ 100 ms" in x for x in LOGS) == 1
   and [x[1]["t"] for x in LINK] == ["answer", "answer"] and LINK[0][1]["sdp"] == "ANS", (LOGS, LINK))

class FakeHub3:
    async def offer(self, s, sdp, kbps): return {"sid": 8, "sdp": "ANS3", "pd": 5}
    def close(self, sid): pass
go["RTC_HUB"] = FakeHub3(); LOGS.clear(); LINK.clear()
so3 = go["S"](); so3.__dict__.update(so.__dict__); so3.__dict__.pop("_pd_said", None); so3.rtc_sid = 0
asyncio.run(so3._rtc_offer("O3"))
ck("cbrtc trả \"pd\" lạ (không phải [min, max]) → không lỗi, không ghi nhật ký, answer vẫn gửi",
   not LOGS and LINK and LINK[-1][1] == {"t": "answer", "sdp": "ANS3"}, (LOGS, LINK))

# --- _rtt_bloat
T = [1000.0]
g3 = {"collections": collections, "RTC_BLOAT_MS": 100, "RTC_RTT_WIN": 30.0, "RTC_LOSS_BAD": 0.08, "RATE_DOWN_GAP": 8.0, "MIN_KBPS": 180,
      "CEIL_S": 600.0, "RATE_HOLD_MIN": 40.0, "RTC_START_KBPS": 3000, "RTC_SGAP_HOLD": 4.5, "time": types.SimpleNamespace(time=lambda: T[0]),
      "RTC_FAST": True, "RTC_EV": False, "rtc_mob": lambda s: getattr(s, "net", "") == "c", "rtc_capk": lambda f, now, cur, *a: int(cur), "ScrcpyVideo": type("ScrcpyVideo", (), {}), "RTC_Q_SEV": 200, "RTC_Q_MOD": 60, "vt_note": lambda k, now=None: None}   # 10/12a: phiên giả không có bộ nén nhận B → luật cũ
L3 = []; g3["log"] = L3.append
exec(compile("class S:\n    " + method("Session", "_rtt_bloat") + "\n    " + method("Session", "_ov_note") + "\n    " + method("Session", "_rtc_stats") + "\n    " + method("Session", "_rtc_fast_ok")
             + "\n    " + method("Session", "_rtc_fast"), "rs.py", "exec"), g3)     # 10/12a: phiên giả không có bộ nén nhận B → luật cũ
def sess():
    o = g3["S"](); o.__dict__.update(dict(rtc_st=None, rtc_sth=collections.deque(maxlen=10), rtc_on=True, closed=False, is_preview=False,
        kbps_cur=6000, kbps_cap=6000, rtc_cst={}, rtc_bad=0, congest=collections.deque(maxlen=50), calm_since=0.0, rate_t=0.0,
        restart_req=None, ceil_kbps=0, ceil_s=0, ceil_until=0, hold_s=0, hold_until=0, last_cong=0, name="Máy 1", rtc_boost=True,
        q="auto", rtc_on_t=0.0, saves=0))
    o._rate_save = lambda n: setattr(o, "saves", o.saves + 1)
    return o
o = sess()
seq = [(t, o._rtt_bloat(1000.0 + t, r)) for t, r in enumerate([40, 45, 42, 60, 130, 150, 160, 200])]
ck("RTT 40 → 45 → 42 → 60 (chưa đủ 4 mẫu / chưa dồn) → 0 · 130 / 150 / 160 / 200 → +90 (< 100: 0) / +110 / +120 / +160",
   [b for _, b in seq] == [0, 0, 0, 0, 0, 110, 120, 160], seq)
ck("RTT 0 / None / 'x' / > 5000 ms (số rác) → 0 và KHÔNG ghi vào lịch sử",
   [o._rtt_bloat(1010.0, x) for x in (0, None, "x", 9000)] == [0, 0, 0, 0] and len(o._rtt_h) == 8)
ck("quá 30 giây: mẫu thấp cũ (40) rơi khỏi cửa sổ → mốc mới = RTT đang có (200 đều) → 0",
   [o._rtt_bloat(1040.0 + i, 200) for i in range(5)][-1] == 0 and min(x[1] for x in o._rtt_h) >= 160)
o2 = sess()
for i, r in enumerate([40, 42, 41, 43]): o2._rtt_bloat(1000.0 + i, r)
ck("ping 4G nhảy 1 nhịp (40 → 180 → 45) → chỉ 1 giây xấu, không đủ 3 giây liền để hạ",
   [o2._rtt_bloat(1004.0 + i, r) for i, r in enumerate([180, 45, 44])] == [140, 0, 0])

# --- _rtc_stats: hạ khi RTT dồn 3 giây liền
o = sess(); L3.clear()
def tick(o, t, rtt, loss=0.0, bwe=0, kbps=6000):
    T[0] = t; o._rtc_stats({"rtt": rtt, "loss": loss, "bwe": bwe, "kbps": kbps})
for i, r in enumerate([40, 42, 41, 43, 40]): tick(o, 1000.0 + i, r)
ck("mạng 4G êm (RTT 40 ms, không mất gói) → không hạ", o.kbps_cur == 6000 and o.rtc_bad == 0 and not L3, (o.kbps_cur, L3))
for i, r in enumerate([170, 260, 380]): tick(o, 1005.0 + i, r)
ck('RTT dồn 3 giây liền (40 → 170 → 260 → 380, KHÔNG mất gói, chưa có ước lượng) → hạ 6000 → 4500 · nhật ký "trễ dồn +340 ms"',
   o.kbps_cur == 4500 and o.restart_req == "quality" and o.ceil_kbps == 6000 and o.saves == 1
   and any("trễ dồn +340 ms" in x and "hạ còn 4500 kbps" in x for x in L3), (o.kbps_cur, L3))
ck("sau khi hạ: mốc RTT tính lại (lịch sử RTT xoá) → ping 380 đều (đường dài / trạm xa, không phải hàng chờ) KHÔNG hạ tiếp",
   len(o._rtt_h) == 0)
o.restart_req = None
for i in range(12): tick(o, 1009.0 + i, 380, kbps=4500)
ck("… 12 giây RTT 380 đều sau khi hạ → giữ 4500 (không hạ dây chuyền xuống tận đáy)", o.kbps_cur == 4500 and o.rtc_bad == 0, (o.kbps_cur, L3[-1:]))
for i, r in enumerate([500, 520, 560]): tick(o, 1021.0 + i, r, kbps=4500)
ck("… hàng chờ vẫn dồn tiếp (380 → 500 → 520 → 560, tức +120…+180 so với mốc mới) → hạ tiếp 4500 → 3375",
   o.kbps_cur == 3375 and any("trễ dồn +180 ms" in x for x in L3), (o.kbps_cur, L3[-1:]))
o = sess(); L3.clear()
for i in range(4): tick(o, 1000.0 + i, 40)
tick(o, 1004.0, 40, loss=0.12); tick(o, 1005.0, 40, loss=0.12); tick(o, 1006.0, 40, loss=0.12)
ck("mất gói 12% 3 giây liền (RTT êm) vẫn hạ như cũ · nhật ký không có \"trễ dồn\" · lịch sử RTT giữ nguyên",
   o.kbps_cur == 4500 and L3 and "trễ dồn" not in L3[-1] and len(o._rtt_h) == 7, (o.kbps_cur, L3))
# --- 06/12k (đo thật S10): màn đứng yên — máy chủ không gửi khung → app / web báo "đứng hình" → KHÔNG hạ bitrate
def tickf(o, t, sgap):
    T[0] = t; o.t_sgap = sgap; o.rtc_cst = {"_t": t, "frz": 1}; o._rtc_stats({"rtt": 40, "loss": 0.0, "bwe": 0, "kbps": 6000})
o = sess(); L3.clear()
for i in range(4): tick(o, 1000.0 + i, 40)
for i in range(4): tickf(o, 1004.0 + i, 1003.5 + i)
ck("web / app báo đứng hình 4 giây liền NGAY SAU quãng máy chủ không gửi khung (màn đứng yên) → không hạ (trước: hạ 6000 → 4500)",
   o.kbps_cur == 6000 and o.rtc_bad == 0 and not L3, (o.kbps_cur, L3))
o = sess(); L3.clear()
for i in range(4): tick(o, 1000.0 + i, 40)
for i in range(3): tickf(o, 1004.0 + i, 990.0)
ck("… máy chủ gửi đều (quãng nghỉ cuối cách > 4,5 giây) mà vẫn đứng hình 3 giây liền = mạng → hạ như cũ · nhật ký \"web đứng hình\"",
   o.kbps_cur == 4500 and any("web đứng hình" in x for x in L3), (o.kbps_cur, L3))
o = sess(); L3.clear()
for i in range(3): tickf(o, 1000.0 + i, 0.0)
ck("… chưa có quãng nghỉ nào (t_sgap = 0) → tính như cũ", o.kbps_cur == 4500, (o.kbps_cur, L3))
g5 = {"RTC_SGAP_S": 0.15, "RTC_VUI": False, "RTC_TS_GRID": False, "struct": __import__("struct"), "time": types.SimpleNamespace(time=lambda: T[0])}   # 22/12b: tắt lưới nhãn (bài này thử t_sgap)
AU = []
g5["RTC_HUB"] = types.SimpleNamespace(au=lambda sid, key, pts, data: AU.append(pts))
src5 = method("Session", "_send_au")
exec(compile("class S:\n    " + src5, "sa.py", "exec"), g5)
s5 = g5["S"](); s5.__dict__.update(dict(rtc_sid=3, rtc_on=True, sent=0, bytes=0, t_au=0.0, t_sgap=0.0, key_grace=0, last_key_sent=0))
s5._rtc_vui = lambda d: d
def au(t):
    T[0] = t; asyncio.run(s5._send_au((1, b"x", False, False, int(t * 1e6), 0)))
au(2000.0); sg0 = s5.t_sgap
for i in range(1, 10): au(2000.0 + i / 60)
sg1 = s5.t_sgap
au(2003.0); sg2 = s5.t_sgap
au(2003.1); sg3 = s5.t_sgap
ck("_send_au: khung đầu / khung đều 60/giây → không đánh dấu · nghỉ 2,85 giây rồi gửi → t_sgap = lúc gửi lại · cách 100 ms → giữ nguyên",
   sg0 == 0.0 and sg1 == 0.0 and sg2 == 2003.0 and sg3 == 2003.0 and s5.t_au == 2003.1 and s5.sent == 12, (sg0, sg1, sg2, sg3, s5.t_au, s5.sent))
ck("hằng số: RTC_SGAP_S = 0.15 · RTC_SGAP_HOLD = 4.5 · t_sgap khởi tạo trong Session.__init__",
   re.search(r"^RTC_SGAP_S = 0\.15\b", BSS, re.M) and re.search(r"^RTC_SGAP_HOLD = 4\.5\b", BSS, re.M) and "self.t_sgap = 0.0" in method("Session", "__init__"))
ck("ước lượng băng thông (GCC) < 0,6 × mức hiện tại vẫn hạ như cũ (điều kiện cũ còn nguyên)",
   "bad = loss >= RTC_LOSS_BAD or frz or bloat > 0 or (bwe > 0 and sent >= cur * 0.5 and bwe < cur * 0.6)" in BSS)

# ========================================================================= 3
print("3. Siêu nét nét hơn: 10000 kbps · máy thật 1920 · Android 9 giữ 6000")
g4 = pick({"PRESETS", "AUTO_TIERS"}, {})
PRE = g4["PRESETS"]
ck("PRESETS Siêu nét (hd) = (1600, 120, 10000) · Cân bằng / Tiết kiệm như cũ",
   PRE in ({"eco": (960, 30, 1500), "bal": (1280, 120, 3000), "hd": (1600, 120, 10000)},
           {"eco": (960, 30, 1500), "bal": (1280, 120, 3000), "hd": (1600, 120, 10000), "uhd": (1920, 120, 12000)},
           {"eco": (960, 30, 1500), "bal": (1280, 120, 3000), "hd": (1600, 120, 10000), "uhd": (1920, 120, 12000), "2k": (2560, 120, 12000)}), PRE)      # 12/12h: thêm Siêu nét (uhd) · 12/12i: + Nét 2K
ck("REAL_HD_MAXH mặc định 1920 (STREAM_REAL_HD_MAXH, kẹp 1280…2560) · A9_HD_KBPS 6000",
   'REAL_HD_MAXH = max(1280, min(2560, _int_conf("STREAM_REAL_HD_MAXH", 1920)))' in BSS and re.search(r"^A9_HD_KBPS = 6000\b", BSS, re.M)
   and BSS.index("def _int_conf(") < BSS.index("REAL_HD_MAXH = "))
g4.update({"A9_MAXH": 960, "RTC_AUTO_KBPS": 6000, "A9_HD_KBPS": 6000, "REAL_HD_MAXH": 1920,
           "KEEP_RES_KBPS": 0, "REAL_UHD_MAXH": 2560, "REAL_UHD_KBPS": 16000, "REAL_2K_MAXH": 3200, "REAL_2K_KBPS": 20000,
           "RTC_CELL_MAX_KBPS": 0})    # 22/12b: trần UDP 4G/5G thử ở test_2212d_4g_ping.py    # 12/12h: KEEP_RES_KBPS=0 = cách hạ cỡ cũ (bài này); mặc định 800 → test_1212h_sieunet
exec(compile("class S:\n    " + method("Session", "_dims"), "dims.py", "exec"), g4)
def dims(phone, q="hd", a9=False, cw=1440, ch=3040, kbps_cur=None, kbps_req=0, maxh_req=0, rtc_on=False):
    o = g4["S"](); o.__dict__.update(dict(cur_q=q if q != "auto" else "bal", q=q, a9=a9, maxh_req=maxh_req, fps_req=60, phone=phone,
                                         kbps_req=kbps_req, rtc_on=rtc_on, kbps_cur=kbps_cur, fps_over=1.0,
                                         src=types.SimpleNamespace(cw=cw, ch=ch)))
    o.real_hz = 60 if phone.get("real") else 0
    r = o._dims()
    return r + (o.kbps_cap,)
d = dims({"real": True, "fps": 60})
ck("máy thật (S10 1440×3040) Siêu nét → 904×1920 · 60 khung · 10000 kbps (trước 752×1600 · 6000)", d[:4] == (904, 1920, 60, 10000), d)
d = dims({"fps": 60}, cw=1080, ch=1920)
ck("máy ảo 1080×1920 Siêu nét → 896×1600 · 10000 kbps (cỡ như cũ — máy ảo nén bằng CPU máy chủ)", d[:4] == (896, 1600, 60, 10000), d)
d = dims({"fps": 60}, a9=True, cw=720, ch=1280)
ck("Android 9 (LDPlayer, nén phần mềm) Siêu nét → 6000 kbps như cũ", d[3] == 6000 and d[4] == 6000, d)
d = dims({"real": True, "fps": 60}, q="bal")
ck("máy thật Cân bằng → 1280 · 3000 (không đổi)", d[1] == 1280 and d[3] == 3000, d)
d = dims({"real": True, "fps": 60}, maxh_req=1280)
ck("app xin cỡ nhỏ hơn (maxh 1280) → vẫn theo app", d[1] == 1280, d)
d = dims({"real": True, "fps": 60}, kbps_cur=2500)
ck("Siêu nét mà mạng kéo xuống 2500 kbps → giữ 1920 · 60 khung (chỉ < 2000 mới bớt điểm ảnh như cũ)", d[1] == 1920 and d[2] == 60 and d[3] == 2500, d)
d = dims({"real": True, "fps": 60}, kbps_cur=1200)
ck("… mạng kéo xuống 1200 kbps → 1024 · 30 khung (AUTO_TIERS, không vỡ ô)", d[1] == 1024 and d[2] == 30, d)
g4["KEEP_RES_KBPS"] = 800; d = dims({"real": True, "fps": 60}, kbps_cur=1200); g4["KEEP_RES_KBPS"] = 0
ck("12/12h (STREAM_KEEP_RES_KBPS 800 mặc định): Nét 1200 kbps → GIỮ 1920, chỉ hạ còn 30 khung", d[1] == 1920 and d[2] == 30, d)
d = dims({"real": True, "fps": 60}, kbps_req=20000)
ck("admin tự đặt kbps (kbps_req 20000) → 20000 (trần cũ)", d[3] == 20000, d)

# ========================================================================= 4
print("4. web play.html web-3.38: bộ đệm chống giật trần 60 ms (mạng giật mạnh → 100), hạ nhanh hơn")
PH = rd("blueroblox-site", "play.html")
vm = re.search(r'^const VER = "web-3\.(\d+)";', PH, re.M)
ck("VER web-3.39+ (web-3.39: answer chỉ nhận khi offer của chính kết nối đã gửi)", vm and int(vm.group(1)) >= 39)
def jsfn(name):
    i = PH.index("function " + name + "(")
    j = PH.index("\n}\n", i) + 2
    return PH[i:j]
ADJ = jsfn("rtcAdjJB")
CAPM = re.search(r"^const RTC_JB_CAP = (\d+), RTC_JB_CAP_HI = (\d+);", PH, re.M)
ck("RTC_JB_CAP ≤ 60 · RTC_JB_CAP_HI ≤ 100 · rtcAdjJB kẹp theo cap (hết 150 / 250) · hạ nhanh sau ổn định",
   CAPM and CAPM.groups() in (("60", "100"), ("35", "70")) and "lossRate > 0.03 ? 250 : 150" not in ADJ and ADJ.count("Math.min(cap,") == 2
   and ("RT.jbGood >= 5)" in ADJ or "RT.jbGood >= 3)" in ADJ or "RT.jbGood >= (mob ? 5 : 3))" in ADJ), (CAPM and CAPM.group(0), ADJ[:300]))
ck("đổi phiên UDP → xoá sổ đứng hình (RT.frzAt = []) + mốc khung tới muộn (RT.fAt / fTs / lateT)",
   PH.count("RT.jb = 0; RT.jbGood = 0; RT.frzAt = []; RT.fAt = 0; RT.fTs = NaN; RT.lateT = 0; RT.lossT = 0;") == 2)
FRM = jsfn("rtcFrame"); STS = PH[PH.index("async function rtcStats("):PH.index("function rtcLine(")]
RST = jsfn("rtcStart"); CLS = jsfn("rtcClose")
ck("RT.offT = 0 khi tạo kết nối mới (rtcStart) và khi đóng (rtcClose) · chỉ gán ngay TRƯỚC khi gửi offer",
   "RT.offT = 0;" in RST and "RT.offT = 0;" in CLS and RST.index("RT.offT = Date.now();") < RST.index('sendJSON(T_RTC, { t: "offer"')
   and RST.index("RT.offT = Date.now();") > RST.index("await pc.setLocalDescription("), RST[:200])
ck("rtcFrame gọi rtcLate(f, now) TRƯỚC khi ghi RT.lastF · rtcStats chỉ tính đứng hình khi ≤ 2,5 giây qua có khung tới muộn HOẶC mất gói / NACK — cả bộ đệm lẫn số gửi máy chủ",
   FRM.index("rtcLate(f, now);") < FRM.index("RT.lastF = now")
   and "if (dlost > 0 || dnack > 0) RT.lossT = now;" in STS
   and STS.index("if (dlost > 0 || dnack > 0) RT.lossT = now;") < STS.index("const dfrz = ")
   and "const dfrz = dfrz0 > 0 && (now - (RT.lateT || 0) < 2500 || now - (RT.lossT || 0) < 2500) ? dfrz0 : 0;" in STS
   and "rtcAdjJB(jitMs, dfrz, lossRate, ddrp, RT.rtt || 0);" in STS and 'frz: dfrz, lost: dlost' in STS, STS[:200])
NODE = shutil.which("node")
if NODE:
    js = ("let RT = {jb: 0, jbGood: 0}, SET = [];\nfunction rtcSetJB(ms) { SET.push(ms); }\n" + CAPM.group(0) + "\n" + ADJ + "\n"
          "function run(seq) { RT = {jb: 0, jbGood: 0}; SET = []; const jb = []; for (const a of seq) { rtcAdjJB(...a); jb.push(RT.jb); } return jb; }\n"
          "const o = {};\n"
          "o.clean = run(Array(12).fill([2, 0, 0, 0, 30]));\n"
          "o.jit12 = run([[12, 0, 0, 0, 40], [14, 0, 0.005, 0, 40]]);\n"
          "o.jit4g = run([[25, 0, 0, 0, 60], [30, 0, 0, 0, 60], [28, 0, 0, 0, 60]]);\n"
          "o.jit16 = run([[16, 0, 0, 0, 40]]);\n"
          "o.loss = run([[5, 0, 0.08, 0, 180]]);\n"
          "o.bigjit = run([[90, 1, 0.2, 0, 400]]);\n"
          "o.frzClean = run([[3, 1, 0, 0, 30]]);\n"
          "o.decay = run([[60, 1, 0.1, 0, 200]].concat(Array(16).fill([3, 0, 0, 0, 40])));\n"
          "o.drop = run([[60, 0, 0.1, 0, 200], [3, 0, 0, 1, 40], [3, 0, 0, 1, 40], [3, 0, 0, 0, 40], [3, 0, 0, 0, 40], [3, 0, 0, 0, 40], [3, 0, 0, 0, 40], [3, 0, 0, 0, 40]]);\n"
          "o.set = run([[16, 0, 0, 0, 40], [16, 0, 0, 0, 40], [3, 0, 0, 0, 40]]) && SET;\n"
          "const B = [20, 0, 0.02, 0, 60], F = [20, 1, 0.02, 0, 60];\n"
          "o.hi = run([B, F, B, B, F, B, B]);\n"
          "o.hiOne = run([B, F].concat(Array(10).fill(B)));\n"
          "o.hiSpread = run([B, F].concat(Array(30).fill(B), [F, B]));\n"
          "o.hiEnd = run([B, F, F].concat(Array(30).fill(B)));\n"
          "o.frzLow = run([[13, 1, 0, 0, 20], F, B]);\n"
          "o.frzClean2 = run([B, [3, 1, 0, 0, 30], [3, 1, 0, 0, 30], B]);\n"
          "console.log(JSON.stringify(o));\n")
    r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try: o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: o = {}
    ck("node: mạng sạch (jitter 2 ms) → đệm 0 suốt (Wi-Fi tốt: như cũ)", o.get("clean") == [0] * 12, (o, r.stderr[-400:]))
    ck("node: jitter 12–14 ms, mất < 1 % → chưa tăng (để Chrome tự lo trong khung 10…100 ms)", o.get("jit12") == [0, 0], o)
    ck("node: jitter 16 ms → kẹp trần 35 · 4G rung 25–30 ms → 35 (14/12c siêu thấp trễ)",
       o.get("jit16") == [35] and o.get("jit4g") == [35, 35, 35], o)
    ck("node: 4G mất gói 8 % · RTT 180 → kẹp 35 (trước 250 ms)", o.get("loss") == [35], o)
    ck("node: đứt quãng nặng (jitter 90 · mất 20 % · đứng hình) → 35 (trần)", o.get("bigjit") == [35], o)
    ck("node: đứng hình mà mạng sạch (máy chủ đổi bitrate) → KHÔNG tăng đệm (như 06/12b)", o.get("frzClean") == [0], o)
    dc = o.get("decay") or []
    ck("node: hết nghẽn → 3 giây ổn hạ 15 ms → 35 → 0 sau 9 giây",
       len(dc) == 17 and dc[0] == 35 and dc[2] == 35 and dc[3] == 20 and dc[6] == 5 and dc[9] == 0 and dc[16] == 0, dc)
    ck("node: đang bỏ khung (giải mã không kịp) → chưa hạ đệm", o.get("drop") == [35, 35, 35, 35, 35, 20, 20, 20], o)
    ck("node: chỉ gọi rtcSetJB khi đổi số (không gọi thừa mỗi giây)", o.get("set") == [35], o)
    ck("node: mạng rung + đứng hình 2 lần trong 30 giây dù đệm đã 35 → trần 70",
       o.get("hi") == [35, 35, 35, 35, 70, 70, 70], o)
    ck("node: chỉ 1 lần đứng hình ở trần → vẫn 35", o.get("hiOne") == [35] * 12, o)
    ck("node: 2 lần đứng hình cách nhau > 30 giây → vẫn 35", set(o.get("hiSpread") or [0]) == {35}, o)
    he = o.get("hiEnd") or []
    ck("node: hết 30 giây không đứng hình → trần về 35 (giây xấu kế tiếp kéo 70 → 35)",
       len(he) == 33 and he[1] == 35 and he[2] == 70 and he[30] == 70 and he[31] == 35 and he[32] == 35, he)
    ck("node: đứng hình khi đệm CHƯA tới trần / mạng sạch → không tính (không nâng trần oan)",
       o.get("frzLow") == [35, 35, 35] and o.get("frzClean2") == [35, 35, 35, 35], o)
else:
    print("  – bỏ qua phần chạy JS (máy không có node)")
if NODE:
    js = ("let RT = {fAt: 0, fTs: NaN, lateT: 0};\n" + jsfn("rtcLate") + "\n"
          "function run(fr) { RT = {fAt: 0, fTs: NaN, lateT: 0}; const out = []; for (const [now, ts] of fr) { rtcLate(ts === null ? null : {timestamp: ts}, now); out.push(RT.lateT); } return out; }\n"
          "const o = {}; let F = []; for (let i = 0; i < 10; i++) F.push([1000 + i * 17, i * 16667]);\n"
          "o.steady = run(F);\n"
          "o.still = run([[1000, 0], [4000, 3000000], [4017, 3016667], [12300, 11300000]]);\n"
          "o.net = run([[1000, 0], [1017, 16667], [1267, 33333], [1284, 50000]]);\n"
          "o.small = run([[1000, 0], [1140, 16667]]);\n"
          "o.mix = run([[1000, 0], [1420, 300000]]);\n"
          "o.nots = run([[1000, null], [1200, null]]);\n"
          "o.back = run([[1000, 5000000], [1300, 0]]);\n"
          "console.log(JSON.stringify(o));\n")
    r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try: o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: o = {}
    ck("node rtcLate: khung đều 60/giây → không có khung tới muộn", o.get("steady") == [0] * 10, (o, r.stderr[-400:]))
    ck("node rtcLate: màn đứng yên 3 giây / 8,3 giây (nhãn thời gian cũng cách 3 / 8,3 giây — cbrtc 06.12k) → KHÔNG tính (đo thật S10: 8306 / 8304 ms)",
       o.get("still") == [0, 0, 0, 0], o)
    ck("node rtcLate: mạng nghẽn — khung cách 16,7 ms mà tới sau 250 ms → tính (lateT = lúc tới)", o.get("net") == [0, 0, 1267, 1267], o)
    ck("node rtcLate: khoảng ≤ 150 ms → không tính · khung thưa 300 ms mà tới trễ 120 ms → tính", o.get("small") == [0, 0] and o.get("mix") == [0, 1420], o)
    ck("node rtcLate: không có nhãn thời gian / nhãn lùi (Safari / bộ nén bật lại) → tính như cũ (không bỏ sót đứng hình thật)",
       o.get("nots") == [0, 1200] and o.get("back") == [0, 1300], o)
if NODE:
    js = ("let RT = {}, DOWN = [], SET = [];\nfunction rtcDown(w) { DOWN.push(w); }\nfunction errText(e) { return String(e && e.message || e); }\n"
          + jsfn("rtcMsg") + "\n"
          "function mk(st, fail) { return { signalingState: st, setRemoteDescription(d) { SET.push(st + ':' + d.type); return fail ? Promise.reject(new Error('lỗi sdp')) : Promise.resolve(); } }; }\n"
          "RT.offT = 1; RT.pc = mk('stable'); rtcMsg({t: 'answer', sdp: 'x'});\n"
          "RT.pc = mk('closed'); rtcMsg({t: 'answer', sdp: 'x'});\n"
          "RT.offT = 0; RT.pc = mk('have-local-offer'); rtcMsg({t: 'answer', sdp: 'cu'});\n"
          "RT.offT = 1; RT.pc = mk('have-local-offer'); rtcMsg({t: 'answer', sdp: 'x'});\n"
          "RT.pc = mk('have-local-offer', true); rtcMsg({t: 'answer', sdp: 'x'});\n"
          "setTimeout(() => console.log(JSON.stringify({DOWN, SET})), 20);\n")
    r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try: o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: o = {}
    ck("node rtcMsg: answer tới khi không chờ answer (stable · closed) HOẶC offer của kết nối này chưa gửi (RT.offT = 0 — answer của offer cũ) "
       "→ BỎ QUA, không về TCP (đo thật S10 06/12 sau khi máy chủ khởi động lại) · đang chờ → nhận · answer hỏng thật → vẫn về TCP như cũ",
       o.get("SET") == ["have-local-offer:answer", "have-local-offer:answer"] and o.get("DOWN") == ["answer · lỗi sdp"], (o, r.stderr[-300:]))
DOC = rd("docs", "STREAM-PROTOCOL.md")
ck("tài liệu giao thức §7 ghi 06/12k playout-delay + STREAM_RTC_PD", "06/12k" in DOC and "playout-delay" in DOC and "STREAM_RTC_PD" in DOC)

# ========================================================================= 5
print("5. Phát hành")
def load_mod(name, rel):
    sp = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel)); mm = importlib.util.module_from_spec(sp)
    _o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(mm)
    finally: sys.stdout = _o
    return mm
gen = lambda s: int(re.search(r"cb-gen: (\d+)", s).group(1))
sua = load_mod("sua_0612k", os.path.join("windows", "sua-tat-ca.py"))
grd = load_mod("grd_0612k", os.path.join(".github", "guard", "check.py"))
SUA = rd("windows", "sua-tat-ca.py")
ck("sua-tat-ca VER 06/12k · cb-gen ≥ 2026120610 · lịch sử 06/12k", sua.VER in ("06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120610 and "#        06/12k —" in SUA)
ck("bluestream cb-gen ≥ 2026120610 · dấu FILES (BS_SUB 06/12g) + MARK_RUN khớp",
   gen(BSS) >= 2026120610 and ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES
   and 'log("' + sua.MARK_RUN["bluestream"] in BSS)
ck("MUST bluestream có rtc_pd (+ real_hz 06/12j) · sua-tat-ca và guard GIỐNG HỆT · mọi dấu có trong file",
   "def rtc_pd(" in sua.MUST["bluestream.py"] and "def real_hz(" in sua.MUST["bluestream.py"]
   and tuple(sua.MUST["bluestream.py"]) == tuple(grd.MUST["windows/bluestream.py"]) and all(x in BSS for x in sua.MUST["bluestream.py"]))

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
