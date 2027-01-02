# -*- coding: utf-8 -*-
"""22/12e · #6 — 4G/5G KẸT Ở 180 kbps. Đo S25U 4G 22/12 21:18–21:19 (LTE SNR −2 dB, ping tới trạm trung chuyển mất 11 %) + nhật ký win5:
   app báo « nhận gói nhưng không giải mã được » trong khi hàng chờ trạm không dồn (trễ dồn 0–18 ms) và RR không mất gói → luật cũ coi là nghẽn
   NẶNG: 585 → 292 → 180 (1 lần kẹt báo 2 giây liền = hạ 2 lần), 3 lần / 10 phút → ghìm trần 180 kbps 120 giây → hình 352x624 · 12 khung/giây.
   Bài này chạy ĐÚNG mã _rtc_fast của bluestream / real_stream (giống hệt) với đồng hồ giả:
   1. 4G/5G kẹt mà không trễ dồn / không mất gói → xin khung khoá (lệnh K) + hạ nhẹ 20 %, không ghìm trần / không nhớ mức / không đổi cỡ.
   2. Báo kẹt liền sau ≤ 4 giây = cùng 1 lần kẹt → không hạ thêm (vẫn xin khung khoá, cách ≥ RTC_PLI_GAP).
   3. Kẹt riêng lần thứ 3 trong 30 giây, hoặc kẹt liền > 6 giây → hạ như cũ (½ + ghi lần hạ).
   4. Wi-Fi · 4G có trễ dồn ≥ 40 ms · mất gói ≥ 5 % · STREAM_RTC_RS_CUT=0 → như cũ.
   5. Mô phỏng chuỗi S25U: mức cuối cao gấp ≥ 2 lần luật cũ, không ghìm trần.
   6. Hai file giống hệt nhau · MUST · số đời · VER.
   Chạy: python .github/win-check/test_2212f_ket_song.py"""
import collections, importlib.util, io, os, re, sys, tempfile, types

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
        FAIL += 1; print("  ✗", name, "→", str(extra)[:600])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


class Clk:
    t = 1e6
    def time(s): return s.t
    def monotonic(s): return s.t
    def __getattr__(s, k): import time; return getattr(time, k)


def load(rel):
    os.environ["CB_HOME"] = tempfile.mkdtemp(prefix="cb2212f-")
    sp = importlib.util.spec_from_file_location("m2212f_" + rel[-1].split(".")[0], os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp); o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = o
    m.LOGS = []; m.log = lambda *a: m.LOGS.append(" ".join(str(x) for x in a)); m.vt_note = lambda *a, **k: None; m.time = Clk()
    return m


def sess(m, net="c", os_="android 14", kbps=3000, cap=None):
    S = m.Session; now = m.time.t; cap = kbps if cap is None else cap      # trần = mức đầu: đường yên không tự leo trong bài
    s = types.SimpleNamespace(net=net, os=os_, name="t", kbps_cur=kbps, kbps_cap=cap, kbps_req=0, is_preview=False, last_cong=0, restart_req=None,
        rate_t=now - 60, rtc_on=True, rtc_sid=1, rtc_n=0, rtc_on_t=now - 60, inflight=collections.deque(), ack_pts=None, closed=False, calm_since=now,
        last_key_sent=now, rtc_bad=0, congest=collections.deque(maxlen=20), ceil_kbps=0, ceil_s=0, ceil_until=0, _dims_due=0.0, rtc_st=None, rtc_cst=None,
        enc=None, q="2k", cur_q="2k", t_sgap=0.0, rtc_sth=[], rtc_path="", _vt_noted=False, wait_key=False, _kq_t=0.0)
    for n in ("_fq_get", "_rtc_fast", "_rtc_cong", "_rtc_hold", "_rtc_stop", "_rtc_fall_mem"):
        setattr(s, n, types.MethodType(getattr(S, n), s))
    s.keys = []

    def cbv_key(force=False):
        s.keys.append((m.time.t, force)); s._kq_t = m.time.t; return True
    s._rate_save = lambda *a: None; s._rtc_fast_ok = lambda j=None: True; s._kcmd = lambda: True; s._cbv_key = cbv_key; s._rtc_diag = lambda: ""
    s.link = types.SimpleNamespace(send_nowait=lambda *a, **k: None)
    m.RTC_HUB = types.SimpleNamespace(close=lambda sid: None)
    return s


def tick(m, s, n=1, rtt=40, loss=0.0, stall=False, frac=0.95):
    for _ in range(n):
        m.time.t += 1.0; s.restart_req = None
        k = frac * s.kbps_cur
        s._lost = getattr(s, "_lost", 0) + int(k / 9.6 * loss)
        j = {"rtt": rtt, "loss": loss, "lost": s._lost, "kbps": int(k), "bwe": 0, "_t": m.time.t}; s.rtc_st = j
        s._rtc_fast(m.time.t, j, s.kbps_cur, loss, 0, False, stall)
    return s.kbps_cur


def warm(m, s, n=12):
    """vài giây đường yên trước (sổ RTT có nền, sổ pv đủ mẫu)."""
    tick(m, s, n)


def sect(src, a, b):
    i = src.index(a); return src[i:src.index(b, i + len(a))]


for nhan, rel in (("bluestream (cloud phone · VPS GPU)", ("windows", "bluestream.py")), ("real_stream (máy thật)", ("realphone", "real_stream.py"))):
    print("==", nhan, "==")
    m = load(rel)

    # ------------------------------------------------------------------ 1. kẹt do sóng → khung khoá + hạ nhẹ
    s = sess(m); warm(m, s); k0 = s.kbps_cur; nk0 = len(s.keys)
    k1 = tick(m, s, stall=True); f = s._fq_get()
    ck("1a. 4G kẹt giải mã · trễ dồn 0 · không mất gói → hạ nhẹ 20 % (3000 → 2400), KHÔNG ½", k0 == 3000 and k1 == 2400 and s.restart_req == "quality", (k0, k1, s.restart_req))
    ck("1b. … xin khung khoá ngay (lệnh K, force)", len(s.keys) == nk0 + 1 and s.keys[-1][1] is True, s.keys[-3:])
    ck("1c. … không ghìm trần · không ghi lần hạ (giữ trần 120 giây) · không hẹn đổi cỡ · không đặt trần cũ",
       not f.get("ceil") and not f.get("cuts") and not s._dims_due and not s.ceil_kbps and not f.get("hold_u"), (f.get("ceil"), f.get("cuts"), s._dims_due, s.ceil_kbps))
    ck("1d. … nhật ký nói rõ « kẹt giải mã mà không trễ dồn (sóng chập chờn) … không ghìm »",
       any("kẹt giải mã mà không trễ dồn" in x and "không ghìm" in x for x in m.LOGS), m.LOGS[-3:])

    # ------------------------------------------------------------------ 2. cùng 1 lần kẹt báo liền → không hạ thêm
    k2 = tick(m, s, stall=True)
    ck("2a. báo kẹt giây kế tiếp (cùng 1 lần kẹt) → KHÔNG hạ thêm (trước: 2400 → 1200)", k2 == 2400 and not s.restart_req, (k2, s.restart_req))
    ck("2b. … vẫn xin khung khoá (cách lần trước ≥ RTC_PLI_GAP)", len(s.keys) == nk0 + 2)
    k3 = tick(m, s, 6); k4 = tick(m, s, 12)
    ck("2c. hết kẹt, đường yên → không bị ghìm: ≥ 8 giây sau hạ được leo lại tới trần cũ", k3 == 2400 and k4 > 2400, (k3, k4))

    # ------------------------------------------------------------------ 3. lần kẹt riêng thứ 3 / 30 giây → như cũ
    s = sess(m); warm(m, s)
    tick(m, s, stall=True); tick(m, s, 6); a = s.kbps_cur
    tick(m, s, stall=True); tick(m, s, 6); b = s.kbps_cur
    c0 = len(s._fq_get().get("cuts") or ())
    c = tick(m, s, stall=True)
    ck("3a. kẹt riêng lần 1, 2 (cách 7 giây) → hạ nhẹ mỗi lần (3000 → 2400 → 1920)", a == 2400 and b == 1920, (a, b))
    ck("3b. lần 3 trong 30 giây → hạ như cũ (½ = 960, ghi lần hạ)", c == 960 and len(s._fq_get().get("cuts") or ()) == c0 + 1, (c, s._fq_get().get("cuts")))
    ck("3b'. … nhật ký lần 3 là câu cũ « app nhận gói nhưng không giải mã được »", "không giải mã được" in m.LOGS[-1] or any("không giải mã được" in x for x in m.LOGS[-2:]), m.LOGS[-2:])
    s = sess(m); warm(m, s); tick(m, s, stall=True); ks = [tick(m, s, stall=True) for _ in range(7)]
    ck("3c. kẹt LIỀN > 6 giây → hạ như cũ (luật cũ lo tiếp, về TCP vẫn như cũ)", ks[-1] < 2400 and ks[0] == 2400, ks)

    # ------------------------------------------------------------------ 4. giữ nguyên luật cũ ở chỗ khác
    s = sess(m, net="w"); warm(m, s); w1 = tick(m, s, stall=True)
    ck("4a. Wi-Fi kẹt → như cũ (½)", w1 == 1500 and not s.keys, (w1, s.keys))
    s = sess(m); warm(m, s, 6); tick(m, s, 3, rtt=40); q1 = tick(m, s, rtt=95, stall=True)
    ck("4b. 4G kẹt KÈM trễ dồn ≥ 40 ms (nghẽn thật) → như cũ (½)", q1 == 1500, q1)
    s = sess(m); warm(m, s); tick(m, s, 2, loss=0.12); n0 = len(m.LOGS); l1 = tick(m, s, loss=0.12, stall=True)
    ck("4c. 4G kẹt KÈM mất gói (bằng chứng 3 giây ≥ 5 %) → luật cũ (½), không đi nhánh hạ nhẹ",
       l1 == 1500 and not any("kẹt giải mã mà không trễ dồn" in x for x in m.LOGS[n0:]), (l1, m.LOGS[n0 - 1:]))
    s = sess(m); warm(m, s); tick(m, s, 3, loss=0.12); k_a = s.kbps_cur; l2 = tick(m, s, loss=0.12, stall=True)
    ck("4c'. vừa hạ vì mất gói (RR giây sau thuộc mức cũ → bộ lọc tính 0 %) rồi app kẹt → chỉ hạ nhẹ thêm 20 % (trước: ½ lần nữa)",
       l2 == int(k_a * 0.8), (k_a, l2, m.LOGS[-2:]))
    m.RTC_RS_CUT = 0.0; s = sess(m); warm(m, s); o1 = tick(m, s, stall=True); m.RTC_RS_CUT = 0.2
    ck("4d. STREAM_RTC_RS_CUT=0 → tắt, như cũ (½)", o1 == 1500, o1)
    s = sess(m); warm(m, s); n1 = tick(m, s)
    ck("4e. không kẹt → không đụng (đường yên vẫn leo như cũ)", n1 >= 3000 and not s.keys, (n1, s.keys))

    # ------------------------------------------------------------------ 5. mô phỏng S25U: 4 lần kẹt do sóng (mỗi lần báo 3 giây liền), cách 20 giây
    def run(cut):
        m.RTC_RS_CUT = cut; s = sess(m, kbps=1500, cap=8000); warm(m, s, 4); lv = []
        for blk in range(4):
            for _ in range(3): lv.append(tick(m, s, stall=True))
            for _ in range(20): lv.append(tick(m, s))
        f = s._fq_get(); m.RTC_RS_CUT = 0.2
        return sum(lv) / len(lv), min(lv), bool(f.get("hold_u") and f["hold_u"] > m.time.t), lv
    oa, omin, oh, olv = run(0.0)
    na, nmin, nh, nlv = run(0.2)
    ck(f"5a. chuỗi S25U (4 lần kẹt / 92 giây): bitrate trung bình luật cũ {oa:.0f} → 22/12e {na:.0f} kbps (≥ 1,5 lần) · đáy {omin} → {nmin}",
       na >= 1.5 * oa and nmin > omin, (olv[::4], nlv[::4]))
    ck(f"5b. … 22/12e không ghìm trần sau các lần kẹt do sóng (luật cũ: {'ghìm' if oh else 'không ghìm'})", not nh, (oh, nh))

# ---------------------------------------------------------------------- 6. phát hành
print("== phát hành ==")
BS, RS = rd("windows", "bluestream.py"), rd("realphone", "real_stream.py")
SUA, SMT, GUARD = rd("windows", "sua-tat-ca.py"), rd("realphone", "sua-may-that.py"), rd(".github", "guard", "check.py")
ck("6a. _rtc_fast + hằng số 22/12e của 2 file giống hệt nhau",
   sect(BS, "    def _rtc_fast(", "\n    def ") == sect(RS, "    def _rtc_fast(", "\n    def ")
   and sect(BS, "# 22/12e · 4G/5G KẸT GIẢI MÃ DO SÓNG", "\ndef ") == sect(RS, "# 22/12e · 4G/5G KẸT GIẢI MÃ DO SÓNG", "\ndef "))
gb = int(re.search(r"cb-gen: (\d+)", BS).group(1)); gr = int(re.search(r"cb-gen: (\d+)", RS).group(1))
gs = int(re.search(r"cb-gen: (\d+)", SMT).group(1))
ck("6b. số đời bluestream / real_stream ≥ 2026122205 · sua-may-that ≥ 2026122204", gb >= 2026122205 and gr >= 2026122205 and gs >= 2026122204, (gb, gr, gs))
ck("6c. sua-tat-ca ≥ 22/12e · sua-may-that 22/12r4 · MUST (sua-tat-ca · sua-may-that · guard 2 file) có RTC_RS_CUT",
   re.search(r'VER = "(?:22/12[e-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"', SUA) and re.search(r'VER = "(?:22/12r([4-9]|\d\d)|23/12r\d+|26/12r\d+)"', SMT) and SUA.count('"RTC_RS_CUT = "') == 1 and SMT.count('"RTC_RS_CUT = "') == 1
   and GUARD.count('"RTC_RS_CUT = "') == 2)
ck("6d. giữ #205 + MUST cũ", all(x in BS and x in RS for x in ("sess.last_rx = time.time()", "if time.time() - self.last_rx <= 15:", "def cmd_jar_ok(", "def rtc_capk(")))

print(f"\n{OK} đạt · {FAIL} lỗi")
sys.exit(1 if FAIL else 0)
