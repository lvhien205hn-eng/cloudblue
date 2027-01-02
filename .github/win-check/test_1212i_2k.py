# -*- coding: utf-8 -*-
"""12/12i · #124 (chủ shop 22:08: "chưa đc nét lắm … thêm chế độ nét 2K đi vì bh toàn máy độ phân giải 2K"): mức NÉT 2K.
   1. q_pick: web / app gửi 2K dạng {q:"hd", uhd:2} (máy chủ 12/12h hiểu là Siêu nét, máy chủ cũ hơn là Nét) · "2k" thẳng cũng nhận
   2. _dims (hàm thật của Session):
      · 2k: máy cloud đã nâng lên 1440x2560 ra ĐỦ 1440x2560 · 12000 kbps (trần bộ nén mềm MuMu) · máy dưới 2K ra đủ cỡ gốc (không phóng to giả)
      · máy 20:9 nâng lên 1440x3200 → cạnh dài 2560 (giới hạn bộ nén mềm) · máy thật 1440x3040 → đủ 3040 · 20000 kbps
      · mạng kéo bitrate xuống (≥ KEEP_RES_KBPS): GIỮ đủ điểm ảnh, chỉ bớt khung / giây · dưới KEEP_RES_KBPS → bậc như cũ
      · Android 9: 2k không bị trần 960, bitrate vẫn A9_HD_KBPS · Nét / Siêu nét / Cân bằng không đổi
   3. Kiểm tĩnh: sua-tat-ca VER 12/12i · cb-gen ≥ 2026121208 · dòng khởi động · scrcpy tự lùi 1920 khi bộ nén từ chối 2560
   Chạy: python3 .github/win-check/test_1212i_2k.py"""
import importlib.util, io, os, re, sys, types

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


bs = load_mod("bluestream_1212i", "windows", "bluestream.py")
BSS = rd("windows", "bluestream.py")

print("1. q_pick — Nét 2K")
qp = bs.q_pick
ck('{q:"hd", uhd:2} (web / app mới) → 2k', qp({"q": "hd", "uhd": 2}) == "2k")
ck('{q:"hd", uhd:"2"} → 2k · uhd:3 → 2k', qp({"q": "hd", "uhd": "2"}) == "2k" and qp({"q": "hd", "uhd": 3}) == "2k")
ck('{q:"hd", uhd:1} / uhd:true / uhd:"x" → uhd (Siêu nét như 12/12h)', qp({"q": "hd", "uhd": 1}) == "uhd" and qp({"q": "hd", "uhd": True}) == "uhd"
   and qp({"q": "hd", "uhd": "x"}) == "uhd")
ck('{q:"hd", uhd:0} → hd · {q:"2k"} → 2k · {q:"eco", uhd:2} → eco', qp({"q": "hd", "uhd": 0}) == "hd" and qp({"q": "2k"}) == "2k"
   and qp({"q": "eco", "uhd": 2}) == "eco")
ck("sai / thiếu → None", qp({"q": "4k"}) is None and qp({}) is None and qp(None) is None and qp({"q": None, "uhd": 2}) is None)
ck("PRESETS 2k: cạnh dài 2560 · 120 FPS · 12000 kbps (trần bộ nén mềm MuMu)", bs.PRESETS.get("2k") == (2560, 120, 12000), bs.PRESETS.get("2k"))
ck("Nét / Siêu nét / Cân bằng / Tiết kiệm giữ nguyên", bs.PRESETS["hd"] == (1600, 120, 10000) and bs.PRESETS["uhd"] == (1920, 120, 12000)
   and bs.PRESETS["bal"] == (1280, 120, 3000) and bs.PRESETS["eco"] == (960, 30, 1500))
ck("máy thật 2K: REAL_2K_MAXH 3200 · REAL_2K_KBPS 20000 (kẹp 1280…3200 · 3000…20000)", bs.REAL_2K_MAXH == 3200 and bs.REAL_2K_KBPS == 20000
   and 'REAL_2K_MAXH = max(1280, min(3200, _int_conf("STREAM_REAL_2K_MAXH", 3200)))' in BSS
   and 'REAL_2K_KBPS = max(3000, min(20000, _int_conf("STREAM_REAL_2K_KBPS", 20000)))' in BSS
   and BSS.index("def _int_conf(") < BSS.index("REAL_2K_MAXH = "))

print("2. _dims — cỡ hình / FPS / bitrate")


def dims(q, kbps_cur=None, src=(1440, 2560), real=False, a9=False, fps=60):
    o = types.SimpleNamespace(cur_q="bal" if q == "auto" else q, q=q, a9=a9, phone={"fps": fps, "real": real}, maxh_req=0, fps_req=0, real_hz=0,
                              kbps_req=0, rtc_on=False, kbps_cap=0, kbps_cur=kbps_cur, fps_over=1.0, src=types.SimpleNamespace(cw=src[0], ch=src[1]))
    return bs.Session._dims(o)


r = dims("2k")
ck("2k · máy 1440x2560 · mạng khoẻ → đủ 1440x2560 · 60 FPS · 12000 kbps", r == (1440, 2560, 60, 12000), r)
r = dims("2k", src=(2560, 1440))
ck("2k · máy đang ngang 2560x1440 → đủ 2560x1440", r[:2] == (2560, 1440), r)
r = dims("uhd")
ck("Siêu nét · cùng máy 2K → 1080x1920 (như 12/12h)", r[:2] == (1080, 1920), r)
r = dims("2k", src=(720, 1280))
ck("2k · máy 720x1280 (chưa nâng) → đủ 720x1280 (không phóng to giả)", r[:2] == (720, 1280), r)
r = dims("2k", src=(1440, 3200))
ck("2k · máy 1440x3200 → cạnh dài 2560 (1152x2560)", r[:2] == (1152, 2560), r)
r = dims("2k", src=(1440, 3040), real=True, fps=120)
ck("máy thật 2K · 1440x3040 → ĐỦ 1440x3040 · 20000 kbps", r[:2] == (1440, 3040) and r[3] == 20000, r)
r = dims("uhd", src=(1440, 3040), real=True, fps=120)
ck("máy thật Siêu nét → như 12/12h (2560 · 16000)", max(r[:2]) == bs.REAL_UHD_MAXH and r[3] == bs.REAL_UHD_KBPS, r)
r = dims("2k", kbps_cur=1500)
ck("2k · mạng kéo xuống 1500 kbps → GIỮ 1440x2560, chỉ hạ còn 30 FPS", r == (1440, 2560, 30, 1500), r)
r = dims("2k", kbps_cur=700)
ck(f"2k · dưới {bs.KEEP_RES_KBPS} kbps (700) → hạ bậc như cũ (cạnh dài ≤ 854 · 24 FPS)", max(r[:2]) <= 854 and r[2] <= 24, r)
r = dims("2k", src=(720, 1280), a9=True)
ck("Android 9 · 2k → không bị trần A9_MAXH, bitrate A9_HD_KBPS", r[:2] == (720, 1280) and r[3] == bs.A9_HD_KBPS, r)
r = dims("2k", fps=30)
ck("2k · máy gói 30 FPS → vẫn 30 FPS (không vượt gói)", r[2] == 30, r)

print("3. Kiểm tĩnh")
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
SUA = rd("windows", "sua-tat-ca.py")
sua = load_mod("sua_1212i", "windows", "sua-tat-ca.py")
ck("sua-tat-ca VER 12/12i · cb-gen sua + bluestream ≥ 2026121208 · lịch sử 12/12i", sua.VER in ("12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026121208
   and gen(BSS) >= 2026121208 and "12/12i — " in SUA, (sua.VER, gen(SUA), gen(BSS)))
ck("MUST bluestream vẫn đủ (q_pick …) và có thật trong file", "def q_pick(" in sua.MUST["bluestream.py"] and all(m in BSS for m in sua.MUST["bluestream.py"]))
ck("dòng khởi động 'bản 12/12i: Nét 2K'", "bản 12/12i: Nét 2K" in BSS)
ck("_dims: 2k tính là 'giữ nét' (sharp) như Nét / Siêu nét", 'sharp = self.cur_q in ("hd", "uhd", "2k")' in BSS)
ck("gói đổi chất lượng giữa chừng dùng q_pick (2K đổi được khi đang xem)", "if q_pick(j):" in BSS and "self.q = q_pick(j)" in BSS)
SE = rd(".github", "sec-check", "scrcpy", "SurfaceEncoder.java")
ck("scrcpy (cbsec) còn tự lùi cỡ khi bộ nén từ chối 2560: MAX_SIZE_FALLBACK 2560 → 1920 …", "MAX_SIZE_FALLBACK = {2560, 1920, 1600, 1280, 1024, 800}" in SE
   and "downsizeOnError" in SE)
ck("lệnh scrcpy KHÔNG tắt tự lùi cỡ (downsize_on_error)", "downsize_on_error=false" not in BSS)

print(f"\n== {OK} đạt / {FAIL} hỏng")
sys.exit(1 if FAIL else 0)
