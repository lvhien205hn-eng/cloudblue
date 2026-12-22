# -*- coding: utf-8 -*-
"""10/12a — 4G/5G trễ cao (Wi-Fi thì không): đường UDP bám TRỄ THẬT.

   1. cbrtc 10.12a đọc Receiver Report của khách → báo bluestream "rtt" (ms, LSR/DLSR) + "loss" (tỉ lệ mất trong RR) + "lost".
      Trước: pion v4.2.29 GetStats() không có RemoteInboundRTP → rtt rỗng, loss = 0 → luật "trễ dồn" 06/12k / "mất ≥ 8%" chưa từng chạy.
   2. bluestream _rtc_fast (bộ nén nhận lệnh B + cbrtc có RR): trễ dồn ≥ 200 ms / mất ≥ 15% → hạ 1/2 ngay · ≥ 60 ms / mất ≥ 5% / app đứng
      hình 2 giây liền → 0,7 · vừa hạ thì chờ hàng chờ rút (không hạ chồng) · hạ rồi mà trễ không bớt → ping nền đổi · yên → tăng từng bậc
      (4G ×1,15 / 5 giây · Wi-Fi ×1,25 / 4 giây), 60 giây sau nghẽn không vượt 0,95 × mức nghẽn · không có B / cbrtc cũ → luật cũ.
   2b. Khung khoá thưa trên đường UDP (bộ nén hiểu lệnh K): 1 → 4 giây — khung khoá to làm 4G khựng mỗi giây.
   3. Phát hành: md5 ghim = windows/cbrtc.exe · VER / FILES / MUST.
"""
import ast, collections, hashlib, os, re, sys, types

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
def method(cls, name):
    c = next(n for n in BSM.body if isinstance(n, ast.ClassDef) and n.name == cls)
    f = next(n for n in c.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    return ast.get_source_segment(BSS, f)
def const(name):
    for n in BSM.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
            return ast.get_source_segment(BSS, n)
    raise KeyError(name)

# ========================================================================= 1
print("1. cbrtc 10.12a: RTT + mất gói từ Receiver Report")
GO = rd("windows", "cbrtc", "main.go")
ck("VER 10.12a+", re.search(r'const VER = "(10|13|14)\.12[a-z]+"', GO))
ck("vòng đọc RTCP: ReceiverReport → onRR (trước: chỉ PLI / FIR)",
   "if rr, ok := p.(*rtcp.ReceiverReport); ok {" in GO and "ss.onRR(rr, time.Now())" in GO)
ck("RTT = bây giờ − LSR − DLSR (đơn vị 1/65536 giây, RFC 3550 §6.4.1) · LSR = 0 / âm / > 10 giây → bỏ",
   "func ntpMid(t time.Time) uint32 {" in GO and "d := int64(int32(now - lsr - dlsr))" in GO and "if lsr == 0 {" in GO and "if ms > 10000 {" in GO)
ck("số liệu mỗi giây: có RR thì loss / lost / rtt lấy từ RR (RTT cũ quá 5 giây → không gửi)",
   'st["loss"] = float64(ss.rrLoss.Load()) / 256' in GO and 'st["rtt"] = ms' in GO and "time.Now().UnixMilli()-ss.rrAt.Load() < 5000" in GO)
RRT = rd("windows", "cbrtc", "rr_test.go")
ck("rr_test.go: ntpMid · rrRTTms (qua mốc tràn) · onRR", all(("func " + n + "(t *testing.T)") in RRT for n in ("TestNtpMidRoundTrip", "TestRRRTT", "TestOnRR")))

# ========================================================================= 2
print("2. bluestream _rtc_fast")
T = [1000.0]
L = []
class SV:
    def __init__(self, ok=True): self.cmd_ok = ok
g = {"collections": collections, "time": types.SimpleNamespace(time=lambda: T[0]), "log": L.append, "ScrcpyVideo": SV, "vt_note": lambda k, now=None: None,
     "RTC_BLOAT_MS": 100, "RTC_RTT_WIN": 30.0, "RTC_LOSS_BAD": 0.08, "RATE_DOWN_GAP": 8.0, "MIN_KBPS": 180, "CEIL_S": 600.0,
     "RATE_HOLD_MIN": 40.0, "RTC_START_KBPS": 3000, "RTC_SGAP_HOLD": 4.5}
g["C"] = {}; g["_int_conf"] = lambda k, d: d
g.update(RTC_EV=False, rtc_mob=lambda s: getattr(s, "net", "") == "c", rtc_capk=lambda f, now, cur, *a: int(cur))   # 20/12b: bài này thử luật cũ (bộ lọc bóp oan tắt) — luật mới ở test_2012b_4g_mau_do.py
for c in ("RTC_FAST", "RTC_Q_SEV", "RTC_Q_MOD"):
    exec(compile(const(c), c, "exec"), g)
ck("mặc định: bật · nặng 200 ms · vừa 60 ms", g["RTC_FAST"] is True and g["RTC_Q_SEV"] == 200 and g["RTC_Q_MOD"] == 60)
src = "class S:\n" + "\n".join("    " + method("Session", n) for n in ("_fq_get", "_ov_note", "_rtc_stats", "_rtt_bloat", "_rtc_fast_ok", "_rtc_fast", "_rtc_raise_ok"))
exec(compile(src, "s.py", "exec"), g)
def sess(cur=3000, cap=6000, net="", enc=True):
    o = g["S"]()
    o.__dict__.update(dict(rtc_st=None, rtc_sth=collections.deque(maxlen=10), rtc_on=True, closed=False, is_preview=False, kbps_cur=cur,
        kbps_cap=cap, rtc_cst={}, rtc_bad=0, congest=collections.deque(maxlen=50), calm_since=0.0, rate_t=0.0, restart_req=None,
        ceil_kbps=0, ceil_s=0, ceil_until=0, hold_s=0, hold_until=0, last_cong=0, name="Máy 1", rtc_boost=True, q="auto",
        rtc_on_t=0.0, saves=[], net=net, enc=SV(True) if enc else None, t_sgap=0.0))
    o.rate_t = 1000.0                                    # vừa đổi mức lúc bắt đầu
    o._rate_save = lambda n: o.saves.append(n)
    o._raise_to = lambda now: 9999
    return o
def tick(o, t, rtt=40, loss=0.0, bwe=0, kbps=None, rr=True):
    T[0] = 1000.0 + t
    j = {"rtt": rtt, "bwe": bwe, "kbps": kbps if kbps is not None else int(o.kbps_cur or 0)}
    if rr: j["loss"] = loss
    o._rtc_stats(j)
    if o.restart_req: o.restart_req = None             # vòng chính đã đổi bitrate tại chỗ
    return int(o.kbps_cur)

def warm(o):
    for t in range(3): tick(o, t, 40)                    # 3 giây yên (RTT 40) — đủ mẫu để có mức nền
o = sess(); warm(o)
L.clear(); k = tick(o, 3, 320, bwe=2000)
ck("trễ dồn +280 ms (≥ 200) → hạ NGAY còn 1/2 (kẹp GCC 0,85 × 2000 = 1700, không dưới 0,4 × 3000)", k == 1500 and o.ceil_kbps == 3000 and o.saves == [1], (k, o.ceil_kbps, L))
ck("… nhật ký có trễ dồn + 'tại chỗ'", L and "trễ dồn +280 ms" in L[-1] and "hạ ngay 3000 → 1500 kbps (tại chỗ)" in L[-1], L)
k2 = tick(o, 5, 330, bwe=1500)
ck("vừa hạ (< 3,5 giây) mà trễ chưa rút → KHÔNG hạ chồng (đo: 3354 → 1362 → 681 oan)", k2 == 1500, k2)
k3 = tick(o, 6, 480, bwe=1500)
ck("… nhưng trễ còn TĂNG thêm ≥ 100 ms → hạ tiếp (750)", k3 == 750, k3)

o = sess(); warm(o)
ks = [tick(o, 3, 110), tick(o, 4, 115)]
ck("trễ dồn +70 / +75 ms (≥ 60) 2 giây liền → còn 0,7 (3000 → 2100)", ks == [3000, 2100], ks)
o = sess(); warm(o)
ks = [tick(o, 3, 120), tick(o, 4, 42), tick(o, 5, 125)]
ck("ping 4G nhảy lẻ (+80 rồi về) → không hạ", ks == [3000, 3000, 3000], ks)
o = sess(); warm(o)
ks = [tick(o, 3, 40, loss=0.06), tick(o, 4, 40, loss=0.07)]
ck("mất 6–7% gói 2 giây liền → 0,7", ks == [3000, 2100], ks)
o = sess(); warm(o)
ck("mất 20% 1 giây → 1/2 ngay", tick(o, 3, 40, loss=0.2) == 1500)
o = sess(); warm(o)
o.rtc_cst = {"_t": 1003.0, "frz": 1}; a_ = tick(o, 3, 40); o.rtc_cst = {"_t": 1004.0, "frz": 1}; b_ = tick(o, 4, 40)
ck("app báo đứng hình 2 giây liền (không phải màn đứng yên) → 0,7", (a_, b_) == (3000, 2100), (a_, b_))

o = sess(); warm(o)
tick(o, 3, 110); tick(o, 4, 112)
L.clear()
ks = [tick(o, 5 + i, 112) for i in range(8)]
ck("hạ vì trễ mà 5 giây sau ping vẫn cao như cũ → ping nền đổi: lấy làm nền, KHÔNG hạ dây chuyền",
   all(k >= 2100 for k in ks) and any("ping nền của mạng đổi" in x for x in L), (ks, L))

o = sess(cur=1500); warm(o)
ks = [tick(o, 3 + i, 40) for i in range(13)]
ck("Wi-Fi yên → 14/12c tăng nhanh ×1,35 + 50 mỗi 2,5 giây (1500 → 2075 → 2851 → 3898 → 6000)", ks[0] == 2075 and ks[3] == 2851 and ks[6] == 3898 and ks[-1] == 6000, ks)
o = sess(cur=1500, net="c"); warm(o)
ks = [tick(o, 3 + i, 40) for i in range(13)]
ck("4G/5G (app báo net=c) → 14/12c tăng nhanh ×1,25 + 50 mỗi 3 giây (1500 → 1925 → 2456 → 3120)", ks[0] == 1925 and ks[3] == 2456 and ks[6] == 3120, ks)
o = sess(cur=5500); warm(o)
ks = [tick(o, 3 + i, 40) for i in range(10)]
ck("không vượt trần của mức chất lượng (6000)", max(ks) == 6000, ks)
o = sess(cur=4000); warm(o)
tick(o, 3, 300)                                          # 4000 → 2000, nhớ mức nghẽn 4000
ks = [tick(o, 4 + i, 40) for i in range(58)]
ck("sau nghẽn: 8 giây đầu không tăng · 20 giây đầu không vượt 0,95 × mức vừa nghẽn (3800) · sau 20 giây mở lại lên trần",
   all(k == 2000 for k in ks[:7]) and max(ks[:18]) <= 3800 and ks[-1] == 6000, ks)
ck("bộ điều nhanh tự tăng → luật tăng cũ (45 giây, tin GCC) tắt", o._rtc_raise_ok(T[0]) is False)

o = sess(enc=False); warm(o)
ks = [tick(o, 3, 320), tick(o, 4, 320)]
ck("bộ nén KHÔNG nhận lệnh B → luật cũ (06/12k: 3 giây dồn mới hạ)", ks == [3000, 3000], ks)
o = sess()
for t in range(3): tick(o, t, 40, rr=False)
ks = [tick(o, 3, 0, rr=False), tick(o, 4, 0, rr=False)]
ck("cbrtc cũ (không có 'loss' từ RR) → luật cũ", ks == [3000, 3000] and o._rtc_fast_ok({"rtt": 0}) is False, ks)
o = sess(); o.enc = SV(False)
ck("scrcpy chưa báo CBCMD on → luật cũ", o._rtc_fast_ok({"loss": 0.0}) is False)

# ========================================================================= 3
# ========================================================================= 2b
print("2b. khung khoá thưa trên đường UDP")
def fn(name):
    f = next(n for n in BSM.body if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.get_source_segment(BSS, f)
hub = types.SimpleNamespace(ready=True)
gk = {"SCR_KEY_S": 1.0, "SCR_IFRAME": 1.0, "SCR_IFRAME_A9": 5.0, "LOW_KEY_KBPS": 450, "_CMD_SAID": {}, "RTC_HUB": hub,
      "C": {}, "_float_conf": lambda k, d: d, "cmd_jar_ok": lambda s: False}     # 22/12d: chưa có bản cbsec ở máy chủ
for nm in ("RTC_KEY_S", "RTC_KEY_S_PC", "TCP_KEY_S"):
    exec(compile(const(nm), nm, "exec"), gk)
exec(compile(fn("key_base_s"), "key_base_s", "exec"), gk)
exec(compile(fn("key_every"), "key_every", "exec"), gk)
exec(compile("class S:\n" + "\n".join("    " + x for x in method("Session", "_iframe").split("\n")), "S", "exec"), gk)
def ss(**kw):
    o = gk["S"](); o.is_preview = False; o.a9 = False; o.kf_legacy = False; o.want_rtc = True; o.serial = "127.0.0.1:16384"
    o.__dict__.update(kw); return o
ck("mặc định STREAM_RTC_KEY_S = 15 giây · PC 4 giây · TCP 3 giây (10/12aa)",
   gk["RTC_KEY_S"] == 15.0 and gk["RTC_KEY_S_PC"] == 4.0 and gk["TCP_KEY_S"] == 3.0, (gk["RTC_KEY_S"], gk["RTC_KEY_S_PC"], gk["TCP_KEY_S"]))
ck("máy chưa báo hiểu lệnh K → như cũ (1 giây)", ss()._iframe(60, 3000, 30) == 1.0, ss()._iframe(60, 3000, 30))
gk["_CMD_SAID"]["127.0.0.1:16384"] = 1.0
ck("đường UDP web + bộ nén hiểu lệnh K → khung khoá mỗi 15 giây (có khai) · app PC giữ 4 giây",
   ss()._iframe(60, 3000, 30) == 15.0 and ss(hello={"client": "pc"})._iframe(60, 3000, 30) == 4.0, ss()._iframe(60, 3000, 30))
ck("… không khai (máy thật): tính theo khung/giây đang phát (30 → 7,5 ở 60 khung = 15 giây thật)", ss()._iframe(30, 3000) == 7.5, ss()._iframe(30, 3000))
ck("… bitrate rất thấp (× 2) kẹp trần 30 cho web UDP và trần 5 cho PC",
   ss()._iframe(60, 300, 30) == 30.0 and ss(hello={"client": "pc"})._iframe(60, 300, 30) == 5.0, ss()._iframe(60, 300, 30))
ck("phiên không đi UDP (HELLO không rtc) + lệnh K → TCP_KEY_S (3 giây)", ss(want_rtc=False)._iframe(60, 3000, 30) == 3.0)
hub.ready = False
ck("máy chủ chưa có cbrtc (RTC_HUB chưa sẵn) + lệnh K → TCP_KEY_S (3 giây)", ss()._iframe(60, 3000, 30) == 3.0)
hub.ready = True
ck("Android 9 / ô xem trước / kiểu cũ → như trước",
   ss(a9=True)._iframe(60, 3000) == 5.0 and ss(is_preview=True)._iframe(60, 3000) == 1.0 and ss(kf_legacy=True)._iframe(60, 3000, 30) == 1.0)
gk["RTC_KEY_S"] = 0.0; gk["TCP_KEY_S"] = 0.0
ck("STREAM_RTC_KEY_S=0 + STREAM_TCP_KEY_S=0 → tắt (1 giây)", ss()._iframe(60, 3000, 30) == 1.0)
ck("phiên giả không có want_rtc (test cũ) → SCR_KEY_S", gk["key_base_s"](types.SimpleNamespace()) == 1.0)
ck("mất gói / bỏ khung vẫn xin khung IDR ngay (PLI · _dropx)",
   "if now - float(self._kq_t or 0.0) >= RTC_PLI_GAP: self._cbv_key(force=True)" in method("Session", "_rtc_pli") and "if self._kcmd(): self._cbv_key()" in method("Session", "_dropx"))

print("3. Phát hành")
cb = os.path.join(ROOT, "windows", "cbrtc.exe")
md5 = hashlib.md5(open(cb, "rb").read()).hexdigest() if os.path.isfile(cb) else ""
m = re.search(r'^RTC_FILE = \("cbrtc\.exe", "([0-9a-f]{32})"\)', BSS, re.M)
ck("md5 ghim RTC_FILE KHỚP windows/cbrtc.exe (máy chủ tự tải cbrtc 10.12a)", m and md5 and m.group(1) == md5, (m and m.group(1), md5))
ck("cbrtc.exe trong kho là bản 10.12a+ (chuỗi VER nằm trong tệp)", os.path.isfile(cb) and any(v in open(cb, "rb").read() for v in (b"10.12a", b"13.12b", b"14.12a", b"14.12b", b"14.12c")))
SUA = rd("windows", "sua-tat-ca.py")
ck("sua-tat-ca: MUST có _rtc_fast (lớp bảo vệ không bị bản cũ ghi đè)", '"def _rtc_fast(' in SUA)
GUARD = rd(".github", "guard", "check.py")
ck("guard check.py: MUST có _rtc_fast", '"def _rtc_fast(' in GUARD)

print(f"\n{OK} đạt · {FAIL} hỏng")
sys.exit(1 if FAIL else 0)
