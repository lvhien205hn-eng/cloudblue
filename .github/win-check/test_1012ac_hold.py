# -*- coding: utf-8 -*-
"""10/12ac — GIỮ TRẦN THÍCH ỨNG cho đường UDP (bluestream _rtc_fast / _rtc_cong / _rtc_hold) + cloudphoned VT_KEYS "hold".
   Số đo 2 giờ (routes.vt2h): win61 370 lần "cut", win4 148 … mà mỗi máy chủ chỉ vài chục phiên UDP — đường lên nghẽn theo đợt: hạ → 60 giây
   sau hết chặn trần → tăng ×1,15 / 5 giây → 1–3 phút lại nghẽn (răng cưa, mỗi lần khách khựng). Nay phiên bị hạ ≥ 3 lần / 10 phút → giữ trần
   0,9 × trung vị các mức lúc hạ trong 60 × 2^(k−2) giây (≤ 600), đang giữ mà hạ tiếp → gia hạn; hết giữ → 5 phút dò chậm +5% / 20 giây.
   k chỉ đếm lần hạ mà mức đã TĂNG lại kể từ lần hạ trước (răng cưa) — 1 cú nghẽn _rtc_fast + R_CONG hạ dồn nhiều lần = 1 lần.
   1. hằng số: RTC_HOLD (STREAM_RTC_HOLD, mặc định bật, "0" = tắt) · CEIL_S 600 · RATE_HOLD_MAX 600
   2. _rtc_hold: công thức (k=3..8 → 120/240/480/600 giây · trung vị lẻ / chẵn · sàn MIN_KBPS · cửa sổ 600 giây · gia hạn không rút ngắn
      · hạ dồn không tăng lại giữa chừng chỉ tính 1 lần)
   3. phiên ổn (< 3 lần hạ) → tăng y như cũ (×1,15 + 50 / 5 giây · 0,95 × mức nghẽn trong 60 giây), bật / tắt RTC_HOLD ra cùng một dãy
   4. 3 lần hạ / 600 giây → giữ trần (0,9 × trung vị, 120 giây) · trong lúc giữ không vượt trần · hết giữ → +5% mỗi 20 giây · quá 5 phút → như cũ
   5. hạ tiếp lúc đang giữ → gia hạn (k tăng → giữ lâu hơn, tối đa 600) · vt_note("hold") + nhật ký "giữ trần" chỉ 1 lần mỗi đợt giữ
   6. lần hạ từ _rtc_cong (R_CONG) cũng được đếm · STREAM_RTC_HOLD=0 → y như cũ
   7. mô phỏng đường lên nghẽn theo đợt: số lần hạ giảm rõ; mạng khoẻ → không đổi gì
   8. cloudphoned VT_KEYS thêm "hold" (sau "cong") · routes_info / route_state cho qua "hold" · cb-gen 2026121022 · giữ CRLF
   Chạy: python .github/win-check/test_1012ac_hold.py"""
import ast, collections, os, re, sys, tempfile, types, json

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
CPD = rd("cloudphoned.py")
CPM = ast.parse(CPD)


def method_src(cls, name):
    c = next(n for n in BSM.body if isinstance(n, ast.ClassDef) and n.name == cls)
    f = next(n for n in c.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    return ast.get_source_segment(BSS, f)


def consts(tree, src, names, g):
    """Chạy đúng dòng gán hằng số trong mã nguồn (kể cả gán nhiều tên một lúc: CEIL_S, CEIL_MAX_S = …)."""
    left = set(names)
    for n in tree.body:
        if isinstance(n, ast.Assign):
            ids = {x.id for t in n.targets for x in ast.walk(t) if isinstance(x, ast.Name)}
            if ids & left:
                exec(compile(ast.get_source_segment(src, n), "c.py", "exec"), g); left -= ids
    if left: raise KeyError(sorted(left))
    return g


def pick(tree, names, g, fname="x.py"):
    keep = [n for n in tree.body if (isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name in names)
            or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
    exec(compile(ast.Module(body=keep, type_ignores=[]), fname, "exec"), g)
    return g


T = [1000.0]
LOGS = []
VTS = []


class SV:
    def __init__(self, ok=True): self.cmd_ok = ok


CONST = ("MIN_KBPS", "CEIL_S", "RATE_HOLD_MIN", "RATE_HOLD_MAX", "RATE_DOWN_GAP", "RTC_FAST", "RTC_CONG", "RTC_CONG_GAP", "RTC_Q_SEV",
         "RTC_Q_MOD", "RTC_HOLD", "RTC_RTT_WIN", "RTC_LOSS_BAD", "RTC_BLOAT_MS", "RTC_SGAP_HOLD", "RTC_START_KBPS")


def mk_globals(conf=None):
    g = {"rtc_mob": lambda s: getattr(s, "net", "") == "c", "collections": collections, "time": types.SimpleNamespace(time=lambda: T[0]), "log": LOGS.append, "ScrcpyVideo": SV,
         "vt_note": lambda k, now=None: VTS.append(k), "C": dict(conf or {})}
    g["_int_conf"] = lambda k, d: int(float(str(g["C"].get(k, d)).strip() or d))
    g["_float_conf"] = lambda k, d: float(str(g["C"].get(k, d)).strip() or d)
    consts(BSM, BSS, CONST, g)
    src = "class S:\n" + "\n".join("    " + method_src("Session", n) for n in
                                    ("_fq_get", "_rtc_fast_ok", "_rtc_cong", "_rtc_hold", "_rtc_fast", "_rtc_stats", "_rtt_bloat"))
    g.update(RTC_EV=False, rtc_mob=lambda s: getattr(s, "net", "") == "c", rtc_capk=lambda f, now, cur, *a: int(cur))   # 20/12b: bài này thử luật cũ (bộ lọc bóp oan tắt) — luật mới ở test_2012b_4g_mau_do.py
    exec(compile(src, "s_hold.py", "exec"), g)
    return g


# ========================================================================= 1
print("1. hằng số RTC_HOLD (STREAM_RTC_HOLD) · CEIL_S · RATE_HOLD_MAX")
G = mk_globals()
G_OFF = mk_globals({"STREAM_RTC_HOLD": "0"})
ck("mặc định: RTC_HOLD bật · CEIL_S = 600 (cửa sổ đếm lần hạ) · RATE_HOLD_MAX = 600 (giữ tối đa) · MIN_KBPS = 180",
   G["RTC_HOLD"] is True and G["CEIL_S"] == 600.0 and G["RATE_HOLD_MAX"] == 600.0 and G["MIN_KBPS"] == 180,
   (G["RTC_HOLD"], G["CEIL_S"], G["RATE_HOLD_MAX"], G["MIN_KBPS"]))
vals = {}
for v in ("0", " 0 ", "1", "", "yes"):
    vals[v] = consts(BSM, BSS, ["RTC_HOLD"], {"C": {"STREAM_RTC_HOLD": v}})["RTC_HOLD"]
ck('STREAM_RTC_HOLD "0" (kể cả có dấu cách) → tắt · giá trị khác → bật (đúng kiểu RTC_FAST / RTC_CONG)',
   G_OFF["RTC_HOLD"] is False and vals == {"0": False, " 0 ": False, "1": True, "": True, "yes": True}, vals)
ck("dòng công tắc viết đúng kiểu RTC_FAST / RTC_CONG",
   'RTC_HOLD = str(C.get("STREAM_RTC_HOLD", "1")).strip() != "0"' in BSS
   and BSS.index("RTC_CONG = str(") < BSS.index("RTC_HOLD = str(") < BSS.index("RTC_CONG_GAP = 1.0"))


def sess(g, cur=3000, cap=6000, net="c"):
    o = g["S"]()
    o.__dict__.update(dict(
        rtc_st={"loss": 0.0}, rtc_sth=collections.deque(maxlen=10), rtc_on=True, closed=False, is_preview=False, kbps_cur=cur,
        kbps_cap=cap, rtc_cst={}, rtc_bad=0, congest=collections.deque(maxlen=50), calm_since=0.0, rate_t=T[0], restart_req=None,
        ceil_kbps=0, ceil_s=0, ceil_until=0, hold_s=0, hold_until=0, last_cong=0, name="Máy 1", rtc_boost=True, q="auto",
        rtc_on_t=0.0, saves=[], net=net, enc=SV(True), t_sgap=0.0, rtc_path="", _vt_noted=True,
    ))
    o._rate_save = lambda n: o.saves.append(n)
    return o


def tick(o, t, rtt=40, loss=0.0, bwe=0):
    """1 nhịp số liệu cbrtc (mỗi giây) → _rtc_stats → _rtc_fast; vòng chính đổi bitrate tại chỗ (restart_req) ngay."""
    T[0] = float(t)
    o._rtc_stats({"rtt": rtt, "loss": loss, "bwe": bwe, "kbps": int(o.kbps_cur or 0)})
    if o.restart_req: o.restart_req = None
    return int(o.kbps_cur)


def calm(o, t0, t1, rtt=40):
    """Các nhịp yên từ t0 tới t1 (không gồm t1) → [(lúc, mức)]."""
    return [(t, tick(o, t, rtt)) for t in range(int(t0), int(t1))]


def cut_fast(o, t, level):
    """Phiên đang chạy ở `level` (đã leo tới đó từ trước) → 3 nhịp yên lấy mức RTT nền rồi trễ dồn +300 ms → _rtc_fast hạ còn 1/2 ngay."""
    o.kbps_cur = level; o.rate_t = t - 3.5                   # 3 nhịp yên ngay trước đó chưa đủ 4 giây → không tự tăng chen vào
    calm(o, t - 3, t)
    n = len(VTS); tick(o, t, rtt=340)
    assert VTS[n:n + 1] == ["cut"] and int(o.kbps_cur) == level // 2, (VTS[n:], o.kbps_cur, level)


def cut_cong(o, t, level):
    """Phiên đang ở `level` → cbrtc báo nghẽn sớm R_CONG → _rtc_cong hạ 0,8."""
    o.kbps_cur = level; o.rate_t = t - 20; T[0] = float(t)
    n = len(VTS); o._rtc_cong({"why": "gcc", "dly": 0, "sent": level})
    o.restart_req = None
    assert VTS[n:n + 1] == ["cong"] and int(o.kbps_cur) == int(level * 0.8), (VTS[n:], o.kbps_cur, level)


def hold_logs():
    return [x for x in LOGS if "giữ trần" in x]


# ========================================================================= 2
print("2. _rtc_hold — công thức trần giữ / thời gian giữ")


def hold_of(levels, now=5000.0, hu=0.0, g=G, ages=None, after=None):
    """levels: mức lúc hạ · after: mức sau hạ (mặc định 1/2 — lần hạ sau ở mức cao hơn = đã tăng lại = lần hạ mới)."""
    o = sess(g)
    f = o._fq_get()
    ages = ages or [10.0 * (len(levels) - i) for i in range(len(levels))]
    after = after or [c // 2 for c in levels]
    for a, c, nw in zip(ages, levels, after): f["cuts"].append((now - a, c, nw))
    f["hold_u"] = hu
    VTS.clear(); LOGS.clear()
    r = o._rtc_hold(f, now)
    return r, f, list(VTS), list(LOGS)


rows = {}
for k in range(2, 9):
    r, f, v, lg = hold_of([3000] * k)
    rows[k] = (r, int(f["hold_u"] - 5000.0) if f["hold_u"] else 0, f["hold_c"])
ck("k = 2 → chưa giữ · k = 3 / 4 / 5 / 6 / 7 / 8 → giữ 120 / 240 / 480 / 600 / 600 / 600 giây (60 × 2^(k−2), tối đa 600) · trần 0,9 × 3000 = 2700",
   rows[2] == (False, 0, 0) and [rows[k][1] for k in range(3, 9)] == [120, 240, 480, 600, 600, 600]
   and all(rows[k][0] is True and rows[k][2] == 2700 for k in range(3, 9)), rows)
r, f, v, lg = hold_of([3000, 2000, 2600])
ck("trung vị số lẻ: [3000, 2000, 2600] → 2600 → trần 2340 · vt_note('hold') + 1 dòng nhật ký đúng chữ",
   r is True and f["hold_c"] == 2340 and v == ["hold"]
   and lg == ["  Máy 1: đường UDP chập chờn (3 lần hạ / 10 phút) → giữ trần 2340 kbps trong 120 giây"], (f, v, lg))
r, f, v, lg = hold_of([3000, 2000, 2600, 2800])
ck("trung vị số chẵn: [3000, 2000, 2600, 2800] → (2600 + 2800) / 2 = 2700 → trần 2430 · giữ 240 giây",
   f["hold_c"] == 2430 and f["hold_u"] == 5240.0, (f["hold_c"], f["hold_u"]))
r, f, v, lg = hold_of([200, 190, 185])
ck("trần không dưới MIN_KBPS: trung vị 190 × 0,9 = 171 → 180", f["hold_c"] == 180, f["hold_c"])
r, f, v, lg = hold_of([3000, 3000, 3000, 3000], ages=[700.0, 650.0, 30.0, 20.0])
ck("chỉ đếm lần hạ trong 600 giây (2 lần cũ hơn 600 giây bị bỏ → k = 2 → chưa giữ)", r is False and not f["hold_u"] and v == [], (r, f["hold_u"], v))
r, f, v, lg = hold_of([3000, 1500, 1200, 960, 768], after=[1500, 1200, 960, 768, 614])
ck("1 cú nghẽn hạ dồn 5 lần liền (3000 → 1500 → 1200 → 960 → 768 → 614, không tăng lại giữa chừng) = 1 lần hạ → chưa giữ",
   r is False and not f["hold_u"] and v == [], (r, f["hold_u"], v))
r, f, v, lg = hold_of([3000, 1500, 2800, 2600], after=[1500, 1200, 1400, 1300])
ck("hạ dồn (3000 → 1500 → 1200) rồi 2 lần hạ sau khi đã tăng lại (2800, 2600) → k = 3 → giữ 120 giây; trung vị lấy CẢ 4 mức lúc hạ "
   "[1500, 2600, 2800, 3000] = 2700 → trần 2430 · nhật ký '(3 lần hạ / 10 phút)'",
   r is True and f["hold_c"] == 2430 and f["hold_u"] == 5120.0 and lg and "(3 lần hạ / 10 phút) → giữ trần 2430 kbps trong 120 giây" in lg[0],
   (r, f["hold_c"], f["hold_u"], lg))
o_ = sess(G); f_ = o_._fq_get(); f_["cuts"].extend([(4900.0, 3000), (4950.0, 3000), (4990.0, 3000)]); VTS.clear(); LOGS.clear()
ck("bản ghi cũ chỉ (lúc, mức) — thiếu mức sau hạ — vẫn đọc được (coi như lần hạ mới)", o_._rtc_hold(f_, 5000.0) is True and f_["hold_c"] == 2700,
   (f_["hold_c"], f_["hold_u"]))
r, f, v, lg = hold_of([3000, 3000, 3000], ages=[600.0, 300.0, 0.0])
ck("lần hạ đúng 600 giây trước vẫn tính (≤ CEIL_S)", r is True and f["hold_c"] == 2700, (r, f["hold_c"]))
r, f, v, lg = hold_of([3000, 3000, 3000], hu=5500.0)
ck("đang giữ (còn 500 giây) mà hạ tiếp → gia hạn KHÔNG rút ngắn (k = 3 chỉ 120 giây → giữ nguyên tới 5500) · không ghi lại nhật ký / vt_note",
   r is False and f["hold_u"] == 5500.0 and v == [] and lg == [], (r, f["hold_u"], v, lg))
r, f, v, lg = hold_of([3000] * 5, hu=5100.0)
ck("đang giữ (còn 100 giây) mà hạ tiếp, k = 5 → gia hạn tới now + 480", r is False and f["hold_u"] == 5480.0 and v == [], (f["hold_u"], v))
r, f, v, lg = hold_of([3000] * 4, g=G_OFF)
ck("STREAM_RTC_HOLD=0 → _rtc_hold không làm gì", r is False and not f["hold_u"] and not f["hold_c"] and v == [] and lg == [], (r, f))


# ========================================================================= 3
print("3. phiên ổn (< 3 lần hạ) → tăng y như cũ")


def scenario_two_cuts(g):
    VTS.clear(); LOGS.clear()
    o = sess(g, cur=3000, net="c")
    cut_fast(o, 1010, 3000)                     # 3000 → 1500
    cut_fast(o, 1100, 2400)                     # 2400 → 1200
    seq = calm(o, 1101, 1300)
    return o, seq, list(VTS), list(LOGS)


o_on, seq_on, vts_on, logs_on = scenario_two_cuts(G)
o_off, seq_off, vts_off, logs_off = scenario_two_cuts(G_OFF)
lv_on = [k for i, (t, k) in enumerate(seq_on) if i == 0 or k != seq_on[i - 1][1]]
up_t = [t for i, (t, k) in enumerate(seq_on) if i and k != seq_on[i - 1][1]]
# luật cũ (10/12a): 10 giây sau lần hạ mới tăng · 4G ×1,15 + 50 mỗi 5 giây · 60 giây đầu không vượt 0,95 × 2400 = 2280 · sau đó tới trần 6000
ck("2 lần hạ / 600 giây → tăng y như cũ: 1200 → 1430 → 1694 → 1998 → 2280 (0,95 × mức nghẽn trong 60 giây) → 2672 … → 6000",
   lv_on == [1200, 1430, 1694, 1998, 2280, 2672, 3122, 3640, 4236, 4921, 5709, 6000]
   and up_t[:5] == [1110, 1115, 1120, 1125, 1160], (lv_on, up_t))
ck("… bật hay tắt RTC_HOLD ra CÙNG một dãy mức + cùng nhật ký · không có 'hold' / 'giữ trần' / 'dò chậm'",
   seq_on == seq_off and logs_on == logs_off and vts_on == vts_off == ["cut", "cut"]
   and not hold_logs() and not any("dò chậm" in x for x in logs_on) and not o_on._fq["hold_u"], (seq_on[:5], vts_on))
ck("… f['cuts'] vẫn ghi (lúc, mức lúc hạ, mức sau hạ) cho cả 2 lần", [tuple(c[:3]) for c in o_on._fq["cuts"]] == [(1010.0, 3000, 1500), (1100.0, 2400, 1200)],
   list(o_on._fq["cuts"]))
VTS.clear(); LOGS.clear()
o = sess(G, cur=1500, net=""); o.rate_t = 1000.0
w = calm(o, 1000, 1013)
ck("Wi-Fi yên (chưa hạ lần nào) → ×1,25 + 50 mỗi 4 giây như cũ (1500 → 1925 → 2456 → 3120)",
   [k for _, k in w][3] == 1500 and [k for _, k in w][4] == 1925 and [k for _, k in w][8] == 2456 and [k for _, k in w][12] == 3120, w)


# ========================================================================= 4
print("4. 3 lần hạ / 600 giây → giữ trần · không vượt · hết giữ dò chậm +5% / 20 giây")


def scenario_three_cuts(g):
    VTS.clear(); LOGS.clear()
    o = sess(g, cur=3000, net="c")
    cut_fast(o, 1010, 3000)                     # 3000 → 1500
    cut_fast(o, 1100, 2800)                     # 2800 → 1400
    cut_fast(o, 1200, 2600)                     # 2600 → 1300 · k = 3 → giữ
    f = dict(o._fq)
    seq = calm(o, 1201, 1700)
    return o, f, seq, list(VTS), list(LOGS)


o3, f3, seq3, vts3, logs3 = scenario_three_cuts(G)
ck("lần hạ thứ 3 → giữ trần = 0,9 × trung vị(3000, 2800, 2600) = 2520 kbps trong 120 giây (tới 1320)",
   f3["hold_c"] == 2520 and f3["hold_u"] == 1320.0, (f3["hold_c"], f3["hold_u"]))
i_cut3 = next(i for i, x in enumerate(logs3) if "hạ ngay 2600 → 1300" in x)
ck("nhật ký: dòng hạ rồi NGAY SAU là 'đường UDP chập chờn (3 lần hạ / 10 phút) → giữ trần 2520 kbps trong 120 giây' · vt_note cut, cut, cut, hold",
   logs3[i_cut3 + 1:i_cut3 + 2] == ["  Máy 1: đường UDP chập chờn (3 lần hạ / 10 phút) → giữ trần 2520 kbps trong 120 giây"]
   and vts3 == ["cut", "cut", "cut", "hold"], (logs3[i_cut3:i_cut3 + 2], vts3))
during = [k for t, k in seq3 if t < 1320]
ck("trong lúc giữ (1200–1320) vẫn leo lại nhưng KHÔNG vượt trần 2520 (dừng ở 2470: bậc kế chỉ +2% < 4% thì thôi)",
   max(during) == 2470 and all(k <= 2520 for k in during), sorted(set(during)))
o3off, f3off, seq3off, vts3off, logs3off = scenario_three_cuts(G_OFF)
ck("… cùng lịch đó mà STREAM_RTC_HOLD=0 → như cũ: 60 giây sau lần hạ đã vượt 2520, 85 giây sau về trần 6000 (răng cưa)",
   max(k for t, k in seq3off if t < 1320) == 6000 and next(t for t, k in seq3off if k > 2520) == 1260
   and not f3off["hold_u"] and vts3off == ["cut"] * 3 and not any("giữ trần" in x for x in logs3off), seq3off[55:90])
lv_after = [(t, k) for i, (t, k) in enumerate(seq3) if t >= 1320 and k != seq3[i - 1][1]]
ck("hết giữ (1320) → dò chậm +5% mỗi 20 giây: 2470 → 2593 (1320) → 2722 (1340) → 2858 (1360) → 3000 (1380) …",
   lv_after[:4] == [(1320, 2593), (1340, 2722), (1360, 2858), (1380, 3000)], lv_after[:6])
gaps = [b[0] - a[0] for a, b in zip(lv_after, lv_after[1:]) if b[0] < 1620]
ck("… trong 5 phút dò chậm mọi bậc cách nhau ≥ 20 giây và ≤ +5% · nhật ký ghi '· dò chậm'",
   gaps and min(gaps) >= 20 and all(b[1] <= int(a[1] * 1.05) for a, b in zip(lv_after, lv_after[1:]) if b[0] < 1620)
   and any("→ tăng 2470 → 2593 kbps · dò chậm" in x for x in logs3), (gaps, lv_after))
after5 = [(t, k) for (t, k) in lv_after if t >= 1600]
ck("quá 5 phút sau khi hết giữ (1620) → bậc tăng như cũ ×1,15 + 50 (5125 → 5943), không còn kẹp +5%",
   after5[:2] == [(1600, 5125), (1620, int(5125 * 1.15 + 50))], (lv_after[-8:], after5))
ck("chỉ 1 lần vt_note('hold') + 1 dòng 'giữ trần' cho cả đợt · dòng tăng KHÔNG chứa chữ 'giữ trần' (web lọc theo chữ này)",
   vts3.count("hold") == 1 and len([x for x in logs3 if "giữ trần" in x]) == 1
   and all("giữ trần" not in x for x in logs3 if "→ tăng" in x), (vts3, [x for x in logs3 if "giữ trần" in x]))
# đang giữ mà mức hiện tại đã ≥ trần (hạ từ mức cao hơn trần) → không tăng
o = sess(G, cur=3000); f = o._fq_get()
f.update(hold_c=2000, hold_u=2000.0); o.kbps_cur = 2100
lv = [k for _, k in calm(o, 1000, 1060)]
ck("đang giữ mà mức hiện tại (2100) ≥ trần (2000) → không tăng, cũng không tự hạ", set(lv) == {2100}, set(lv))
lv = {}
for ago in (299, 301):
    o = sess(G, cur=1000); o.rate_t = 880.0; f = o._fq_get()
    f.update(hold_c=5000, hold_u=900.0 - ago, good=10)               # đã yên đủ lâu → nhịp 900 được tăng ngay
    lv[ago] = tick(o, 900)
ck("hết giữ 299 giây → vẫn dò chậm (+5%: 1000 → 1050) · 301 giây → như cũ (×1,15 + 50: 1000 → 1200)", lv == {299: 1050, 301: 1200}, lv)


# ========================================================================= 5
print("5. hạ tiếp lúc đang giữ → gia hạn · k tăng → giữ lâu hơn (≤ 600) · nhật ký 1 lần mỗi đợt")
VTS.clear(); LOGS.clear()
o = sess(G, cur=3000, net="c")
for t, lvl in ((1010, 3000), (1100, 2800), (1200, 2600)): cut_fast(o, t, lvl)
hu = [o._fq["hold_u"]]
for t, lvl in ((1250, 2400), (1300, 2400), (1350, 2400), (1400, 2400)):
    cut_fast(o, t, lvl); hu.append(o._fq["hold_u"])
ck("k = 3 → tới 1320 · k = 4 (1250) → 1250 + 240 = 1490 · k = 5 (1300) → 1780 · k = 6 (1350) → 1950 · k = 7 (1400) → 2000 (tối đa 600)",
   hu == [1320.0, 1490.0, 1780.0, 1950.0, 2000.0], hu)
ck("… trần tính lại mỗi lần (trung vị 7 lần hạ [3000, 2800, 2600, 2400×4] = 2400 → 2160)", o._fq["hold_c"] == 2160, o._fq["hold_c"])
ck("… cả đợt (1 lần bắt đầu + 4 lần gia hạn) chỉ 1 vt_note('hold') + 1 dòng 'giữ trần'",
   VTS.count("hold") == 1 and len(hold_logs()) == 1 and VTS.count("cut") == 7, (VTS, hold_logs()))
seq = calm(o, 1401, 2000)
ck("… trong lúc giữ (tới 2000) không vượt 2160", max(k for _, k in seq) <= 2160, max(k for _, k in seq))
# đợt giữ MỚI: hết giữ rồi lại hạ ≥ 3 lần / 600 giây
for t, lvl in ((2100, 2200), (2200, 2200), (2300, 2200)): cut_fast(o, t, lvl)
ck("hết giữ rồi lại hạ 3 lần / 600 giây → đợt giữ MỚI: thêm đúng 1 vt_note('hold') + 1 dòng nhật ký (3 lần hạ / 10 phút → 120 giây)",
   VTS.count("hold") == 2 and len(hold_logs()) == 2 and "(3 lần hạ / 10 phút) → giữ trần 1980 kbps trong 120 giây" in hold_logs()[-1],
   (VTS.count("hold"), hold_logs()))


# ========================================================================= 6
print("6. lần hạ từ _rtc_cong cũng được đếm · STREAM_RTC_HOLD=0 → như cũ")
VTS.clear(); LOGS.clear()
o = sess(G, cur=3000, net="c")
cut_fast(o, 1010, 3000)
cut_cong(o, 1100, 3000)                         # R_CONG: 3000 → 2400
ck("_rtc_cong ghi (lúc, mức lúc hạ, mức sau hạ) vào f['cuts'] · 2 lần → chưa giữ",
   [tuple(c[:3]) for c in o._fq["cuts"]] == [(1010.0, 3000, 1500), (1100.0, 3000, 2400)] and not o._fq["hold_u"], list(o._fq["cuts"]))
cut_cong(o, 1200, 2800)                         # lần 3 (R_CONG) → giữ
ck("lần hạ thứ 3 đến từ R_CONG → giữ trần 0,9 × 3000 = 2700 trong 120 giây · nhật ký 'giữ trần' ngay sau dòng 'GCC báo nghẽn'",
   o._fq["hold_c"] == 2700 and o._fq["hold_u"] == 1320.0 and VTS == ["cut", "cong", "cong", "hold"]
   and "GCC báo nghẽn" in LOGS[-2] and "giữ trần 2700 kbps trong 120 giây" in LOGS[-1], (o._fq["hold_c"], o._fq["hold_u"], VTS, LOGS[-2:]))
VTS.clear(); LOGS.clear()
o = sess(G, cur=3000, net="c")
for t in (1010, 1020, 1030): cut_cong(o, t, 3000)
ck("3 lần R_CONG, lần nào mức cũng đã lên lại 3000 (cách 10 giây) → giữ (k = 3)", o._fq["hold_u"] == 1150.0 and VTS.count("hold") == 1, (o._fq["hold_u"], VTS))
# 1 cú nghẽn: _rtc_fast hạ 1/2 rồi R_CONG hạ dồn tiếp 3 lần (mức KHÔNG tăng lại giữa chừng) → 4 lần hạ nhưng chỉ tính 1 → không giữ
VTS.clear(); LOGS.clear()
o = sess(G, cur=3000, net="c")
cut_fast(o, 1010, 3000)                         # 3000 → 1500
for t in (1012, 1014, 1016):
    T[0] = float(t); o._rtc_cong({"why": "q", "dly": 0, "sent": int(o.kbps_cur)}); o.restart_req = None
ck("1 cú nghẽn: _rtc_fast + 3 lần R_CONG hạ dồn (3000 → 1500 → 1050 → 735 → 514, không tăng lại) → 4 lần hạ = 1 → KHÔNG giữ",
   VTS == ["cut", "cong", "cong", "cong"] and [c[1:3] for c in o._fq["cuts"]] == [(3000, 1500), (1500, 1050), (1050, 735), (735, 514)]
   and not o._fq["hold_u"] and not hold_logs(), (VTS, list(o._fq["cuts"])))
VTS.clear(); LOGS.clear()
o = sess(G_OFF, cur=3000, net="c")
cut_fast(o, 1010, 3000); cut_cong(o, 1100, 3000); cut_cong(o, 1200, 2800); cut_fast(o, 1300, 2400)
ck("STREAM_RTC_HOLD=0: 4 lần hạ (fast + R_CONG) → không giữ, không 'hold', không nhật ký 'giữ trần'",
   not o._fq["hold_u"] and "hold" not in VTS and not hold_logs() and len(o._fq["cuts"]) == 4, (o._fq, VTS))
# _rtc_cong không đổi gì khác (y như test_1012aa_4g phần 2)
VTS.clear(); LOGS.clear()
o = sess(G, cur=3000); T[0] = 1000.0; o.rate_t = 990.0
o._rtc_cong({"why": "gcc", "dly": 0, "sent": 2900})
ck("_rtc_cong vẫn hạ 0,8 + ceil + vt_note('cong') như cũ", o.kbps_cur == 2400 and o.ceil_kbps == 3000 and VTS == ["cong"], (o.kbps_cur, VTS))


# ========================================================================= 7
print("7. mô phỏng đường lên nghẽn theo đợt (hàng chờ trạm, RTT dồn)")


def simulate(g, bw, dur=1800, net="c", start=3000, cong=0):
    """Nút cổ chai băng thông bw(giây) kbps, hàng chờ ≤ 800 ms (đầy thì rớt gói). Mỗi giây: RTT = 40 + hàng chờ → _rtc_stats.
       cong > 0: hàng chờ dồn > 50 ms thì cứ `cong` giây cbrtc báo nghẽn sớm R_CONG 1 lần (→ _rtc_cong)."""
    VTS.clear(); LOGS.clear()
    o = sess(g, cur=start, net=net); o.rate_t = 5000.0
    q = 0.0; over = 0; ks = []; seq = []
    for i in range(dur):
        cap = float(bw(i)); r = float(o.kbps_cur)
        q = max(0.0, min(800.0, q + (r - cap) / cap * 1000.0))
        loss = max(0.0, (r - cap) / r) if q >= 800.0 else 0.0
        if q >= 100: over += 1
        ks.append(tick(o, 5000 + i, rtt=40 + int(q), loss=round(loss, 3)))
        if cong and i % cong == cong - 1 and q > 50:
            o._rtc_cong({"why": "gcc", "dly": int(cap), "sent": int(r)}); o.restart_req = None
        seq.append(int(o.kbps_cur))
    return {"cuts": VTS.count("cut") + VTS.count("cong"), "holds": VTS.count("hold"), "tre100": over, "kbps_tb": int(sum(ks) / len(ks)),
            "_seq": seq, "_logs": list(LOGS)}


wave = lambda i: 6000 if i % 80 < 20 else 2500                  # 6000 kbps 20 giây · 2500 kbps 60 giây (lặp)
flat = lambda i: 2500
good = lambda i: 9000
rare = lambda i: 2000 if i % 400 < 10 else 9000                  # mạng khoẻ, cứ ~7 phút tụt còn 2000 kbps 10 giây
res = {}
for nm, bw, cg in (("wave", wave, 0), ("flat", flat, 0), ("good", good, 0), ("wave+R_CONG", wave, 3), ("rare+R_CONG", rare, 3), ("rare", rare, 0)):
    res[nm] = (simulate(G_OFF, bw, cong=cg), simulate(G, bw, cong=cg))
print("    (số đo mô phỏng 30 phút — cũ / mới):", json.dumps({k: [{a: b for a, b in x.items() if not a.startswith("_")} for x in v] for k, v in res.items()},
                                                          ensure_ascii=False))
(wo, wn), (fo, fn_), (go, gn) = res["wave"], res["flat"], res["good"]
ck("băng thông 6000 ↔ 2500 kbps + R_CONG: số lần hạ giảm ≥ 1/2 · số giây trễ dồn giảm",
   res["wave+R_CONG"][1]["cuts"] * 2 <= res["wave+R_CONG"][0]["cuts"] and res["wave+R_CONG"][1]["tre100"] < res["wave+R_CONG"][0]["tre100"],
   res["wave+R_CONG"])
ck("mạng khoẻ, ~7 phút tụt 1 lần 10 giây (có / không R_CONG — mỗi cú tụt hạ dồn 2–4 lần): KHÔNG giữ oan → y hệt cũ từng giây",
   all(res[k][0]["_seq"] == res[k][1]["_seq"] and res[k][0]["_logs"] == res[k][1]["_logs"] and res[k][1]["holds"] == 0 and res[k][1]["cuts"] >= 6
       for k in ("rare", "rare+R_CONG")), {k: res[k] for k in ("rare", "rare+R_CONG")})
ck("băng thông 6000 ↔ 2500 kbps (20 / 60 giây): số lần hạ giảm ≥ 1/2 · số giây trễ dồn ≥ 100 ms giảm",
   wn["cuts"] * 2 <= wo["cuts"] and wn["tre100"] < wo["tre100"] and wn["holds"] >= 1, res["wave"])
ck("nút cổ chai cố định 2500 kbps: số lần hạ giảm ≥ 1/2 · số giây trễ dồn giảm · bitrate trung bình không tụt quá 15%",
   fn_["cuts"] * 2 <= fo["cuts"] and fn_["tre100"] < fo["tre100"] and fn_["kbps_tb"] >= fo["kbps_tb"] * 0.85, res["flat"])
ck("mạng khoẻ (9000 kbps) → không hạ lần nào, mới / cũ y hệt", go == gn and go["cuts"] == 0 and gn["holds"] == 0, res["good"])
ck("STREAM_RTC_HOLD=0 → mọi kịch bản mô phỏng không có 'hold' / 'giữ trần' / 'dò chậm'",
   all(v[0]["holds"] == 0 and not any("giữ trần" in x or "dò chậm" in x for x in v[0]["_logs"]) for v in res.values()))


# ========================================================================= 8
print("8. cloudphoned VT_KEYS · routes_info / route_state · cb-gen · CRLF")
td = tempfile.mkdtemp(prefix="vt1012ac-")
gcpd = {"os": os, "json": json, "time": __import__("time"), "HOME": td}
pick(CPM, {"ROUTES_F", "ROUTE_KEYS", "VT_KEYS", "routes_info"}, gcpd)
ck('VT_KEYS = (…, "cut", "cong", "hold") — "hold" đặt sau "cong"',
   gcpd["VT_KEYS"] == ("turn", "frp", "direct", "udp", "tcp", "park", "fall", "cut", "cong", "hold"), gcpd["VT_KEYS"])
t0 = 1_800_000_000.0
rf = os.path.join(td, "routes.json")
json.dump({"t": int(t0), "vt2h": {"cut": 370, "cong": 12, "hold": 9, "hack": 1}}, open(rf, "w"))
ro = gcpd["routes_info"](rf, now=t0 + 10)
ck("routes_info cho qua vt2h.hold (bỏ khoá lạ)", ro == {"t": int(t0), "vt2h": {"cut": 370, "cong": 12, "hold": 9}}, ro)
gr = {"os": os, "json": json, "time": __import__("time"), "collections": collections, "B": td, "SESSIONS": {}, "_direct_ok_t": 0.0, "PCRELAY": None}
pick(BSM, {"ROUTES_F", "ROUTE_KEEP_S", "_ROUTES", "_VT", "vt_note", "link_route", "route_state", "routes_write"}, gr)
gr["vt_note"]("hold", now=t0 - 10); gr["vt_note"]("cut", now=t0 - 20); gr["vt_note"]("hold", now=t0 - 30)
st = gr["route_state"](now=t0)
ck("bluestream route_state đếm 'hold' vào vt2h (sổ đường hình)", st.get("vt2h") == {"hold": 2, "cut": 1}, st)
gen_of = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("cb-gen ≥ 2026121022 ở dòng 2 của bluestream.py và cloudphoned.py (11/12h: cloudphoned đã lên 2026121102)",
   all(s.split("\n")[1].startswith("# cb-gen: ") for s in (BSS, CPD)) and gen_of(BSS) >= 2026121022 and gen_of(CPD) >= 2026121022,
   (BSS.split("\n")[1][:30], CPD.split("\n")[1][:30]))
raw = {p: open(os.path.join(ROOT, *p), "rb").read() for p in (("windows", "bluestream.py"), ("cloudphoned.py",))}
ck("bluestream.py / cloudphoned.py không lẫn kiểu xuống dòng (toàn CRLF như máy Windows, hoặc toàn LF như kho GitHub / CI Linux)",
   all((b.count(b"\r\n") == b.count(b"\n") or b.count(b"\r\n") == 0) and b.count(b"\n") > 1000 for b in raw.values()),
   {"/".join(p): (b.count(b"\r\n"), b.count(b"\n")) for p, b in raw.items()})
LOGL = re.findall(r'log\(f?"[^\n]*', BSS)


def vt_calls(tree, key):
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "vt_note"
            and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == key]


ck("vt_note('hold') chỉ gọi ở _rtc_hold · '→ giữ trần' chỉ ở dòng nhật ký bắt đầu giữ (web lọc theo chữ này)",
   len(vt_calls(BSM, "hold")) == 1 and len(vt_calls(ast.parse(method_src("Session", "_rtc_hold")), "hold")) == 1
   and len([x for x in LOGL if "→ giữ trần" in x]) == 1 and "→ giữ trần {hc} kbps" in method_src("Session", "_rtc_hold"),
   [x for x in LOGL if "giữ trần" in x])
# dòng cũ của _rate_load (17/11e, đường TCP) cũng có chữ "giữ trần" ("…, không giữ trần cũ") → bộ lọc nhật ký nên khớp "→ giữ trần"
ck("ngoài dòng mới chỉ còn 1 dòng nhật ký cũ có chữ 'giữ trần' (_rate_load '… không giữ trần cũ' — không có '→ giữ trần')",
   [x for x in LOGL if "giữ trần" in x and "→ giữ trần" not in x] == [x for x in LOGL if "không giữ trần cũ" in x]
   and len([x for x in LOGL if "không giữ trần cũ" in x]) == 1 and "không giữ trần cũ" in method_src("Session", "_rate_load"))
TCP_M = ("_lower", "_raise_to", "_may_raise", "_calm", "_rate_save", "_rate_load", "_rate_forget", "_early_down")
HOLD_RX = r'"(cuts|hold_c|hold_u|up_t)"|_rtc_hold|RTC_HOLD'
ck("TCP không đổi: " + " / ".join(TCP_M) + " không đụng trạng thái giữ trần mới (f['cuts'] / hold_c / hold_u / up_t / _rtc_hold)",
   all(not re.search(HOLD_RX, method_src("Session", m)) for m in TCP_M), [m for m in TCP_M if re.search(HOLD_RX, method_src("Session", m))])
ck("_rtc_hold chỉ được gọi từ 2 chỗ hạ của đường UDP (_rtc_fast 'cut' · _rtc_cong 'cong'), khi đã ≥ 3 lần hạ",
   BSS.count("self._rtc_hold(f, now)") == 2
   and all('if len(f["cuts"]) >= 3: self._rtc_hold(f, now)' in method_src("Session", m) for m in ("_rtc_fast", "_rtc_cong")))

import shutil
shutil.rmtree(td, ignore_errors=True)
print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
