# -*- coding: utf-8 -*-
"""20/12b · #9 — 4G/5G hết bị bóp oan. Chạy ĐÚNG hàm điều khiển của bluestream / real_stream với đồng hồ giả:
  · màn đứng yên rớt 1 gói trong 2 → không hạ · sóng rớt lẻ → hạ thử 1 lần rồi trả mức · nghẽn thật → vẫn hạ, hàng chờ rút thì trả ~85 % sức tải
  · đứng yên thì không leo mù · sóng sập rồi khoẻ lại thì về nhanh (20/12c) · iPhone tính như 4G/5G · Wi-Fi / máy tính giữ mức cũ · STREAM_RTC_EV=0 tắt được.
Chạy: python .github/win-check/test_2012b_4g_mau_do.py"""
import collections, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, types
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:400])
def rd(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")

class Clk:
    t = 1e6
    def time(s): return s.t
    def monotonic(s): return s.t
    def __getattr__(s, k): import time; return getattr(time, k)

def load(path, conf=""):
    home = tempfile.mkdtemp(prefix="cb2012b-")
    os.environ["CB_HOME"] = home
    sp = importlib.util.spec_from_file_location("bs2012b", path); m = importlib.util.module_from_spec(sp); o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = o
    m.log = lambda *a: None; m.vt_note = lambda *a, **k: None; m.time = Clk()
    if conf == "off": m.RTC_EV = False
    return m

class May:
    """1 khách đang xem: mỗi giây() = 1 báo cáo của cbrtc."""
    def __init__(self, m, net, os_, kbps, cap=8000):
        self.m, self.ck, self.lost, S = m, m.time, 0, m.Session; now = self.ck.t
        self.s = s = types.SimpleNamespace(net=net, os=os_, name="t", kbps_cur=kbps, kbps_cap=cap, kbps_req=0, is_preview=False, last_cong=0, restart_req=None,
            rate_t=now - 60, rtc_on=True, rtc_sid=1, rtc_n=0, rtc_on_t=now - 60, inflight=collections.deque(), ack_pts=None, closed=False, calm_since=now,
            last_key_sent=now, rtc_bad=0, congest=collections.deque(maxlen=20), ceil_kbps=0, ceil_s=0, ceil_until=0, _dims_due=0.0, rtc_st=None, rtc_cst=None,
            enc=None, q="auto", t_sgap=0.0, rtc_sth=[])
        for n in ("_fq_get", "_rtc_fast", "_rtc_cong", "_rtc_hold"): setattr(s, n, types.MethodType(getattr(S, n), s))
        s._rate_save = lambda *a: None; s._rtc_fast_ok = lambda j=None: True
        self.ha = self.len = 0; self.min = self.max = kbps
    def giay(self, n, sent, loss=0.0, rtt=40, bwe=0, lost=None, frz=False):
        for _ in range(n):
            self.ck.t += 1.0; s = self.s; s.restart_req = None
            k = sent * s.kbps_cur if sent <= 1.5 else sent                     # ≤ 1.5 = phần của mức hiện tại
            self.lost += (round(k / 9.6 * loss) if lost is None else lost)
            j = {"rtt": rtt, "loss": loss, "lost": self.lost, "kbps": int(k), "bwe": int(bwe), "_t": self.ck.t}; s.rtc_st = j
            a = s.kbps_cur; s._rtc_fast(self.ck.t, j, a, loss, int(bwe), frz, False)
            self.ha += s.kbps_cur < a; self.len += s.kbps_cur > a; self.min = min(self.min, s.kbps_cur); self.max = max(self.max, s.kbps_cur)
        return self.s.kbps_cur

for nhan, p in (("cloud phone", ("windows", "bluestream.py")), ("máy thật", ("realphone", "real_stream.py"))):
    print("==", nhan, "==")
    m = load(os.path.join(ROOT, *p)); NS = types.SimpleNamespace
    ck("4G/5G + iPhone + Android không báo mạng = di động; Wi-Fi + máy tính = không",
       [m.rtc_mob(NS(net=n, os=o)) for n, o in (("c", "win"), ("", "ios 18.7"), ("", "iPadOS 17"), ("", "android 14"), ("w", "ios 18"), ("w", "android 14"), ("", "win"), ("", ""))]
       == [True, True, True, True, False, False, False, False])
    ck("mức vào UDP: 4G 3500 · iPhone 4500 · Wi-Fi 8000 · đệm 10–100 / 10–80 (22/12a) · trần 8000 / 12000",
       [m.rtc_boost_k(NS(net=n, os=o)) for n, o in (("c", "android"), ("", "ios 18"), ("w", "android"), ("", "win"))] == [3500, 4500, 8000, 8000]
       and m.RTC_PD == [10, 100] and m.RTC_PD_WIFI == [10, 80] and (m.RTC_AUTO_MOB_KBPS, m.RTC_AUTO_KBPS) == (8000, 12000))
    a = May(m, "c", "android 14", 4000)
    for _ in range(20): a.giay(1, 20, loss=0.5, lost=1); a.giay(2, 20)
    ck("màn đứng yên, cứ 3 giây rớt 1 trong 2 gói (báo « mất 50 % ») suốt 1 phút → không hạ lần nào", a.ha == 0 and a.s.kbps_cur >= 4000, (a.ha, a.s.kbps_cur))
    ck("màn đứng yên 1 phút → không leo mù (không vượt mức vào UDP / mức đang có)", a.max <= 4000, a.max)
    a = May(m, "c", "android 14", 4000); a.giay(90, 0.9, loss=0.04)
    ck("sóng rớt lẻ 4 % không trễ dồn, 90 giây → hạ thử tối đa 1 lần rồi trả mức, cuối cùng không thấp hơn lúc đầu", a.ha <= 1 and a.s.kbps_cur >= 4000, (a.ha, a.s.kbps_cur))
    a = May(m, "c", "android 14", 4000); a.giay(60, 0.9, loss=0.12)
    ck("rớt 12 % do sóng (hạ rồi vẫn mất y như cũ) → không tụt dần về đáy", a.s.kbps_cur >= 3500 and a.min >= 1400, (a.ha, a.min, a.s.kbps_cur))
    a = May(m, "c", "android 14", 6000); a.giay(30, 0.9); k0 = a.s.kbps_cur
    a.giay(3, 0.9, rtt=640, bwe=3000); k1 = a.s.kbps_cur
    ck("nghẽn thật (trễ dồn +600 ms, đường chỉ 3000) → hạ ngay dưới sức tải", k1 < 3000 and k1 >= k0 * 0.3, (k0, k1))
    a.giay(5, 0.9, bwe=3000); k2 = a.s.kbps_cur
    # 22/12b: trễ dồn +600 ms LÚC ĐANG GỬI THẬT mà GCC ước lượng 3000 = trạm hết sức (S25U 4G 22/12: « trả lại 10200 » 16 giây sau dồn +380 ms)
    #   → không trả lại 85 % mức cũ nữa, ở quanh sức tải đo được; đường khoẻ lại thì leo về (xem test_2212d_4g_ping.py)
    ck("trễ dồn lúc đang gửi thật, ước lượng theo trễ 3000 → hàng chờ rút KHÔNG trả lại 85 % mức cũ, ở quanh sức tải đo được (22/12b)", k2 <= 3100, (k0, k1, k2))
    a.giay(3, 0.9, rtt=640, bwe=3000); k3 = a.s.kbps_cur; a.giay(5, 0.9, bwe=3000); k4 = a.s.kbps_cur
    ck("nghẽn LẶP LẠI (đường yếu hẳn) → lần này về theo sức tải đo được ~3000, không bật lại mức cũ", k3 < 3000 and 1800 <= k4 <= 3100, (k3, k4))
    q = tre = 0.0; h0 = a.ha                                                   # nối tiếp 2 phút với hàng chờ trạm thật: đường 3000 kbps, đệm 700 ms
    for _ in range(120):
        q = min(2100.0, max(0.0, q + a.s.kbps_cur * 0.9 - 3000)); d = q / 3.0; tre += d > 150
        a.giay(1, min(3000, a.s.kbps_cur * 0.9) if a.s.kbps_cur > 10 else 0.9, rtt=int(40 + d), bwe=2700)
    ck("đường yếu hẳn 3000 kbps, chơi liền 2 phút → hạ ≤ 5 lần, dưới 12 % số giây bị trễ dồn, vẫn dùng ≥ 2000 kbps", a.ha - h0 <= 5 and tre <= 14 and a.s.kbps_cur >= 2000, (a.ha - h0, tre, a.s.kbps_cur))
    for giay, kb in ((8, 300), (25, 200), (60, 600)):                          # 20/12c: thang máy / hầm xe — sóng sập sâu rồi khoẻ lại hẳn
        a = May(m, "c", "android 14", 3500); a.giay(30, 0.9); q = 0.0; lau = None
        for i in range(giay + 90):
            cap = kb if i < giay else 9000; c = a.s.kbps_cur
            q = min(cap * 0.8, max(0.0, q + c * 0.9 - cap)); a.giay(1, max(20, min(cap, c * 0.9)), rtt=int(40 + 1000 * q / cap), bwe=int(cap * 0.85) if q else 0)
            if i >= giay and lau is None and a.s.kbps_cur >= 3000: lau = i - giay
        ck(f"sóng sập {giay} giây còn {kb} kbps rồi khoẻ lại → về ≥ 3000 kbps trong 60 giây", lau is not None and lau <= 60, (lau, a.s.kbps_cur))
    a = May(m, "c", "android 14", 3500); a.giay(10, 0.9); q = tre = 0.0; h0 = a.ha     # hết dung lượng: 600 kbps cố định
    for i in range(240):
        c = a.s.kbps_cur; q = max(0.0, q + c * 0.9 - 600); mat = max(0.0, q - 540) / (c * 0.9); q = min(540.0, q); d = q / 0.6; tre += d > 150 and i > 15
        a.giay(1, min(600, c * 0.9) if mat < 0.02 else c * 0.9, loss=round(min(1.0, mat) * 256) / 256, rtt=int(40 + d), bwe=510 if q else 0)
    ck("mạng 600 kbps cố định 4 phút → thử lại thưa dần: ≤ 3 lần hạ / phút, dưới 10 % số giây bị trễ dồn", a.ha - h0 <= 12 and tre <= 24, (a.ha - h0, tre, a.s.kbps_cur))
    a = May(m, "c", "android 14", 4000); a.giay(3, 0.9, loss=0.16, bwe=100)
    ck("mất 16 % không trễ dồn, GCC ước lượng sai 100 kbps → hạ theo hình thật tới nơi (≥ 45 %), không cắt 65 %", a.ha == 1 and a.min >= 1800, (a.ha, a.min))
    a = May(m, "c", "android 14", 5000)                                       # 20/12e: cứ 10 giây rớt 25 % trong 1 giây, đường không nghẽn
    for _ in range(18): a.giay(1, 0.9, loss=0.25, bwe=300); a.giay(9, 0.9)
    ck("sóng rớt gói theo đợt 3 phút → không tụt dần về đáy", a.s.kbps_cur >= 3000 and a.min >= 1700, (a.ha, a.min, a.s.kbps_cur))
    a = May(m, "c", "android 14", 2300); g = a.s._fq_get(); g["noisy"] = 0.25; g["noisy_u"] = a.ck.t + 300      # 20/12f: nhà mạng bóp thẳng 2500 mà lỡ nhận nhầm là « rớt do sóng »
    for _ in range(240): k = a.s.kbps_cur * 0.95; a.giay(1, k, loss=int(256 * max(0.0, (k - 2500) / k)) / 256, bwe=2400)
    ck("nhận nhầm « rớt do sóng » trên đường bị bóp 2500 kbps → không leo kịch trần (≤ 4200)", a.max <= 4200, a.max)
    a = May(m, "w", "android 14", 6000, 12000); a.giay(40, 0.95, loss=0.03)
    ck("Wi-Fi mất 3 % → không dính luật hạ thử của 4G", a.ha == 0, (a.ha, a.s.kbps_cur))
    a = May(m, "c", "android 14", 1500); a.giay(20, 0.9, bwe=1500); k0 = a.s.kbps_cur                         # 20/12g: mất sóng hẳn 2 giây, 4 lần liền (đo thật ở khách 4G: rớt 54–100 % gói dù chỉ gửi 400–900 kbps)
    for _ in range(4): a.giay(2, 0.9, loss=0.7, bwe=100); a.giay(12, 0.9, bwe=1500)
    ck("mất sóng hẳn 2 giây × 4 → về lại mức cũ, không bị ghìm", a.s.kbps_cur >= k0 * 0.85 and not a.s._fq_get()["hold_u"], (k0, a.s.kbps_cur, a.s._fq_get()["hold_u"]))
    a = May(m, "c", "android 14", 4000); a.giay(20, 0.9, bwe=4000)
    for t in range(25):
        k = a.s.kbps_cur * 0.9; a.giay(1, k, loss=int(256 * max(0.0, (k - 1000) / k)) / 256, bwe=900)
        if t == 8: a.max = 0
    ck("sức đường sụt thật còn 1000 kbps → hạ về sát mức đó, không vọt lên lại (≤ 1600)", a.s.kbps_cur <= 1600 and a.max <= 1600, (a.s.kbps_cur, a.max))
    a = May(m, "c", "android 14", 4000); a.giay(20, 0.9, bwe=4000); a.giay(3, 0.9, loss=0.7, rtt=110, bwe=600)
    ck("mất gói kèm trễ dồn 70 ms → là nghẽn, không coi là mất sóng", not a.s._fq_get().get("rd"), a.s._fq_get().get("rd"))
    a = May(m, "c", "android 14", 4000); a.giay(6, 1.0, loss=0.3, bwe=1500)
    ck("mất thật 30 % lúc đang gửi đủ → vẫn hạ", a.ha >= 1 and a.s.kbps_cur < 2600, (a.ha, a.s.kbps_cur))
    a = May(m, "c", "android 14", 3000); a.giay(60, 0.95)
    ck("đường 4G tốt, đang chơi → vẫn leo tới gần trần trong 1 phút", a.s.kbps_cur >= 7000 and a.ha == 0, (a.s.kbps_cur, a.ha))
    a = May(m, "w", "android 14", 6000, 12000); a.giay(30, 0.95)
    ck("Wi-Fi: vẫn leo nhanh tới trần 12000", a.s.kbps_cur >= 11500, a.s.kbps_cur)
    a = May(m, "c", "android 14", 4000); a.ck.t += 5; a.s._fq_get()
    a.s._rtc_cong({"why": "gcc", "dly": 900, "sent": 60})
    ck("GCC báo nghẽn lúc gần như không gửi gì (60 kbps) → bỏ qua", a.s.kbps_cur == 4000, a.s.kbps_cur)
    a.s._rtc_cong({"why": "gcc", "dly": 2000, "sent": 3800}); k = a.s.kbps_cur
    ck("GCC báo nghẽn lúc đang gửi nhiều → hạ ngay", 1400 <= k < 2000, k)
    a.ck.t += 1.2; a.s.restart_req = None; a.s._rtc_cong({"why": "gcc", "dly": 1200, "sent": 1800})
    ck("4G/5G: không hạ chồng lần 2 trong 2,5 giây", a.s.kbps_cur == k, a.s.kbps_cur)
    m = load(os.path.join(ROOT, *p), "off"); a = May(m, "c", "android 14", 4000)
    for _ in range(4): a.giay(1, 20, loss=0.5, lost=1); a.giay(2, 20)
    ck("công tắc STREAM_RTC_EV=0 → chạy theo cách cũ, không lỗi (đối chứng: cách cũ hạ oan)", a.ha >= 1, a.ha)

print("== web play.html ==")
PLAY = rd("blueroblox-site", "play.html"); node = shutil.which("node")
fn = PLAY[PLAY.index("const RTC_JB_CAP_MOB = 60"):PLAY.index("const RTC_JB_CAP = 35")] + PLAY[PLAY.index("const RTC_JB_CAP = 35"):]
fn = fn[:fn.index("if (njb !== RT.jb) { RT.jb = njb; rtcSetJB(RT.jb); }\n}") + len("if (njb !== RT.jb) { RT.jb = njb; rtcSetJB(RT.jb); }\n}")]
if node:
    js = """const out=[];for(const [net,ios,ua] of [["c",false,"Android"],[undefined,true,"iPhone"],["w",false,"Android"],[undefined,false,"Windows"]]){
 const r=new Function("IS_IOS","navigator","netHint","RT","rtcSetJB",SRC+";for(let i=0;i<3;i++)rtcAdjJB(30,0,0,0,40);const a=RT.jb;for(let i=0;i<6;i++)rtcAdjJB(30,1,0.02,0,90);return [a,RT.jb];")(ios,{userAgent:ua},()=>({net}),{jb:0,jbGood:0},()=>{});out.push(r);}
console.log(JSON.stringify(out));"""
    r = subprocess.run([node, "-e", "const SRC=" + json.dumps(fn) + ";" + js], capture_output=True, text=True, encoding="utf-8")
    ck("đệm chống giật: 4G + iPhone 60 → 100 ms · Wi-Fi + máy tính 35 → 70 ms", r.stdout.strip() == "[[60,100],[60,100],[35,70],[35,70]]", r.stdout + r.stderr[-300:])
ck("web-3.78+", int(re.search(r'const VER = "web-3\.(\d+)"', PLAY).group(1)) >= 78)

print("== số bản + chặn tái phát ==")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
BS, RS, SUA, MT, GU = rd("windows", "bluestream.py"), rd("realphone", "real_stream.py"), rd("windows", "sua-tat-ca.py"), rd("realphone", "sua-may-that.py"), rd(".github", "guard", "check.py")
ck("cb-gen ≥ 2026122007 ở 4 file", min(map(gen, (BS, RS, SUA, MT))) >= 2026122007, [gen(x) for x in (BS, RS, SUA, MT)])
for nm, ln in (("sua-tat-ca", re.search(r'^        "bluestream\.py": \(.*$', SUA, re.M)), ("sua-may-that", re.search(r'^        "bluestream\.py": \(.*$', MT, re.M)),
               ("guard cloud phone", re.search(r'^    "windows/bluestream\.py": \(.*$', GU, re.M)), ("guard máy thật", re.search(r'^    "realphone/real_stream\.py": \(.*$', GU, re.M))):
    ck(f"{nm}: bắt buộc có bộ lọc bóp oan + #205", all(f'"{d}"' in ln.group(0) for d in ("def rtc_ev(", "def rtc_mob(", "def rtc_capk(", "sess.last_rx = time.time()")))
f = lambda s, a, b: s[s.index(a):s.index(b, s.index(a) + 10)]
ck("bộ điều mức của 2 file giống hệt nhau", f(BS, "def rtc_mob(", "\nRTC_BUF_MAX") == f(RS, "def rtc_mob(", "\nRTC_BUF_MAX") and f(BS, "    def _rtc_fast(", "\n    def ") == f(RS, "    def _rtc_fast(", "\n    def "))
print(f"\nTổng kết 20/12b: {OK}/{OK + FAIL} đạt"); sys.exit(1 if FAIL else 0)
