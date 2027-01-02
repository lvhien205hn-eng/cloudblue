# -*- coding: utf-8 -*-
"""12/12h · #121 (chủ shop 20:34, ảnh khách iPhone: "bấm Nét vẫn mờ mờ … thêm mục Siêu nét, nét kiểu 2K"): SIÊU NÉT cho điện thoại.
   1. q_pick: web mới gửi Siêu nét của điện thoại dạng {q:"hd", uhd:1} (máy chủ cũ hiểu là Nét) · "uhd" thẳng cũng nhận · sai → None
   2. _dims (hàm thật của Session):
      · uhd: máy Full HD 1080x1920 ra ĐỦ 1080x1920 (Nét chỉ 1600) · 12000 kbps (trần bộ nén phần mềm c2.android.avc.encoder)
      · Nét / Siêu nét mà mạng kéo bitrate xuống (≥ KEEP_RES_KBPS): GIỮ đủ điểm ảnh, chỉ bớt khung / giây · dưới KEEP_RES_KBPS → bậc như cũ
      · Tiết kiệm / Cân bằng / Tự động: hạ bậc như cũ (không đổi) · máy thật uhd: cạnh dài tới REAL_UHD_MAXH, bitrate REAL_UHD_KBPS
      · Android 9: uhd không bị trần 960 (như Nét), bitrate vẫn A9_HD_KBPS
   3. HELLO rs=1 (web vừa Nâng máy lên Full HD) → bỏ số nhớ cỡ màn hình 10 phút → device_size đọc lại wm size mới
   4. Kiểm tĩnh: sua-tat-ca VER 12/12h · cb-gen ≥ 2026121207 · MUST q_pick (sua + guard) · dòng khởi động · gói đổi chất lượng dùng q_pick
   Chạy: python3 .github/win-check/test_1212h_sieunet.py"""
import importlib.util, io, os, re, sys, time, types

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


bs = load_mod("bluestream_1212h", "windows", "bluestream.py")
BSS = rd("windows", "bluestream.py")

print("1. q_pick — mức nét app / web xin")
qp = bs.q_pick
ck('{q:"hd", uhd:1} (web mới, điện thoại) → uhd', qp({"q": "hd", "uhd": 1}) == "uhd")
ck('{q:"hd"} → hd · {q:"uhd"} → uhd · {q:"auto"} → auto · {q:"eco", uhd:1} → eco', qp({"q": "hd"}) == "hd" and qp({"q": "uhd"}) == "uhd"
   and qp({"q": "auto"}) == "auto" and qp({"q": "eco", "uhd": 1}) == "eco")
ck("sai / thiếu → None (HELLO: auto · đổi giữa chừng: giữ mức cũ)", qp({"q": "4k"}) is None and qp({}) is None and qp(None) is None and qp({"q": None, "uhd": 1}) is None)
ck("PRESETS uhd: cạnh dài 1920 · 120 FPS · 12000 kbps (≤ trần 12 Mbps của c2.android.avc.encoder)", bs.PRESETS.get("uhd") == (1920, 120, 12000))
ck("Nét (hd) giữ nguyên 1600 · 10000 kbps", bs.PRESETS["hd"] == (1600, 120, 10000))

print("2. _dims — cỡ hình / FPS / bitrate")


def dims(q, kbps_cur=None, src=(720, 1280), real=False, a9=False, fps=60):
    o = types.SimpleNamespace(cur_q="bal" if q == "auto" else q, q=q, a9=a9, phone={"fps": fps, "real": real}, maxh_req=0, fps_req=0, real_hz=0,
                              kbps_req=0, rtc_on=False, kbps_cap=0, kbps_cur=kbps_cur, fps_over=1.0, src=types.SimpleNamespace(cw=src[0], ch=src[1]))
    return bs.Session._dims(o)


ck("uhd · máy Full HD 1080x1920 · mạng khoẻ → đủ 1080x1920 · 60 FPS · 12000 kbps", dims("uhd", src=(1080, 1920)) == (1080, 1920, 60, 12000),
   dims("uhd", src=(1080, 1920)))
ck("hd · cùng máy → 896x1600 (Nét như cũ)", dims("hd", src=(1080, 1920))[:2] == (896, 1600), dims("hd", src=(1080, 1920)))
ck("uhd · máy 720x1280 → đủ 720x1280 (không phóng to giả)", dims("uhd")[:2] == (720, 1280), dims("uhd"))
r = dims("hd", kbps_cur=1000)
ck("Nét · mạng kéo xuống 1000 kbps → GIỮ 720x1280, chỉ hạ còn 30 FPS (trước: 576x1024)", r == (720, 1280, 30, 1000), r)
r = dims("uhd", kbps_cur=1500, src=(1080, 1920))
ck("Siêu nét · 1500 kbps → giữ 1080x1920 · 30 FPS", r == (1080, 1920, 30, 1500), r)
r = dims("hd", kbps_cur=700)
ck(f"Nét · dưới {bs.KEEP_RES_KBPS} kbps (700) → hạ bậc như cũ (cạnh dài ≤ 854 · 24 FPS)", max(r[:2]) <= 854 and r[2] <= 24, r)
r = dims("bal", kbps_cur=1000)
ck("Cân bằng · 1000 kbps → hạ bậc như cũ (cạnh dài ≤ 1024)", max(r[:2]) <= 1024, r)
r = dims("auto", kbps_cur=1000)
ck("Tự động · 1000 kbps → hạ bậc như cũ (cạnh dài ≤ 1024)", max(r[:2]) <= 1024, r)
r = dims("uhd", src=(1440, 3040), real=True, fps=120)
ck(f"máy thật Siêu nét → cạnh dài {bs.REAL_UHD_MAXH} · {bs.REAL_UHD_KBPS} kbps", max(r[:2]) == min(bs.REAL_UHD_MAXH, 3040) and r[3] == bs.REAL_UHD_KBPS, r)
r = dims("hd", src=(1440, 3040), real=True, fps=120)
ck("máy thật Nét → như cũ (REAL_HD_MAXH · 10000 kbps)", max(r[:2]) == bs.REAL_HD_MAXH and r[3] == 10000, r)
r = dims("uhd", src=(1080, 1920), a9=True)
ck("Android 9 · Siêu nét → không bị trần A9_MAXH (như Nét), bitrate A9_HD_KBPS", max(r[:2]) == 1920 and r[3] == bs.A9_HD_KBPS, r)
r = dims("bal", src=(1080, 1920), a9=True)
ck("Android 9 · Cân bằng → vẫn trần A9_MAXH như cũ", (not bs.A9_MAXH) or max(r[:2]) <= max(480, bs.A9_MAXH), r)
_k = bs.KEEP_RES_KBPS
try:
    bs.KEEP_RES_KBPS = 0
    r = dims("hd", kbps_cur=1000)
    ck("STREAM_KEEP_RES_KBPS=0 → tắt: Nét hạ bậc độ nét như cũ (1000 kbps → cạnh dài ≤ 1024)", max(r[:2]) <= 1024, r)
finally:
    bs.KEEP_RES_KBPS = _k

print("3. HELLO rs=1 → đọc lại cỡ màn hình")
ck("Session.__init__: HELLO rs → _devsize.pop(serial)", 'if hello.get("rs"): _devsize.pop(self.serial, None)' in BSS)
calls = []
_adb = bs.adb
try:
    sizes = iter(["Physical size: 720x1280\n", "Physical size: 720x1280\nOverride size: 1080x1920\n"])
    bs.adb = lambda serial, *a, **k: (calls.append(a), (0, next(sizes), ""))[1]
    bs._devsize.pop("t-1212h", None)
    a1 = bs.device_size("t-1212h"); a2 = bs.device_size("t-1212h")
    ck("có số nhớ → lần 2 không hỏi lại (cỡ cũ 720x1280)", a1 == (720, 1280) and a2 == (720, 1280) and len(calls) == 1, (a1, a2, calls))
    bs._devsize.pop("t-1212h", None)                   # = việc HELLO rs=1 làm
    a3 = bs.device_size("t-1212h")
    ck("bỏ số nhớ → đọc lại: Override size 1080x1920 (đã Nâng lên Full HD)", a3 == (1080, 1920) and len(calls) == 2, (a3, calls))
finally:
    bs.adb = _adb; bs._devsize.pop("t-1212h", None)

print("4. Kiểm tĩnh")
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
SUA = rd("windows", "sua-tat-ca.py"); GRD = rd(".github", "guard", "check.py")
sua = load_mod("sua_1212h", "windows", "sua-tat-ca.py")
ck("sua-tat-ca VER 12/12h · cb-gen sua + bluestream ≥ 2026121207", sua.VER in ("12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026121207 and gen(BSS) >= 2026121207,
   (sua.VER, gen(SUA), gen(BSS)))
ck("MUST bluestream có def q_pick( (sua-tat-ca + guard) và mọi MUST có thật trong file",
   "def q_pick(" in sua.MUST["bluestream.py"] and '"def paste_how(", "def q_pick("' in GRD and all(m in BSS for m in sua.MUST["bluestream.py"]))
ck("HELLO dùng q_pick (+ uhd) · gói đổi chất lượng dùng q_pick", 'self.q = q_pick(hello) or "auto"' in BSS and "if q_pick(j):" in BSS
   and 'self.q = hello.get("q") if hello.get("q") in ("eco", "bal", "hd", "auto")' not in BSS)
ck("dòng khởi động có bản 12/12h", 'log(f"bản 12/12h: Siêu nét cho điện thoại' in BSS)
blk = BSS[BSS.index("# 12/12h · #121 (chủ shop 20:34"):BSS.index("AUTO_CELL_KBPS = 1500")]
ck("không có địa chỉ IP / khoá bí mật trong phần thêm", not re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", blk) and "token" not in blk.lower())

print(f"\n== {OK} đạt, {FAIL} lỗi ==")
sys.exit(1 if FAIL else 0)
