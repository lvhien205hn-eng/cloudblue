# -*- coding: utf-8 -*-
"""05/12b · MuMu "VỠ HÌNH" khi chơi game — bluestream khai đúng số khung/giây thật cho bộ nén scrcpy trong máy.
   Gốc lỗi (đo CI .github/a9-check/test_rate.py): scrcpy 2.4 luôn khai KEY_FRAME_RATE = 60; bộ nén phần mềm c2.android.avc.encoder (MuMu)
   chia bitrate theo số khung KHAI → máy ra 15–30 khung thì mỗi khung chỉ được 1/4–1/2 dữ liệu (API 31: khai 60 dùng 57% bitrate, khai 30 dùng 104%).
   python3 .github/win-check/test_0512b.py"""
import importlib.util, io, os, re, sys, types

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])
def rd(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")

spec = importlib.util.spec_from_file_location("bluestream_0512b", os.path.join(ROOT, "windows", "bluestream.py"))
bs = importlib.util.module_from_spec(spec); spec.loader.exec_module(bs)
spec = importlib.util.spec_from_file_location("sua_0512b", os.path.join(ROOT, "windows", "sua-tat-ca.py"))
sua = importlib.util.module_from_spec(spec)
_out = sys.stdout; sys.stdout = io.StringIO()
try: spec.loader.exec_module(sua)
finally: sys.stdout = _out
BSS, SUA, GRD = rd("windows", "bluestream.py"), rd("windows", "sua-tat-ca.py"), rd(".github", "guard", "check.py")
S = "127.0.0.1:16384"
T0 = 100_000.0

def reset():
    bs._DECL_MEM.clear(); bs._DECL_BAD.clear(); bs.DECL_ON = True

print("1. số khung khai cho bộ nén (decl_fps / decl_learn)")
reset()
ck("chưa đo → khai DECL_DEF = 30 (xin 60)", bs.DECL_DEF == 30 and bs.decl_fps(S, 60, T0) == 30, bs.decl_fps(S, 60, T0))
ck("… không khai quá số khung khách xin (xin 20 → 20) · xin rác → coi 60", bs.decl_fps(S, 20, T0) == 20 and bs.decl_fps(S, "x", T0) == 30)
bs.decl_learn(S, 18.0, T0)
ck("đã đo lúc màn chuyển động 18 khung/giây → khai 18", bs.decl_fps(S, 60, T0 + 5) == 18, bs.decl_fps(S, 60, T0 + 5))
v = bs.decl_learn(S, 28.0, T0 + 4)
ck("trung bình trượt 0,7 / 0,3 (18 → 28 = 21)", abs(v - 21.0) < 1e-9 and bs.decl_fps(S, 60, T0 + 5) == 21, v)
ck("số đo cũ hơn 30 phút → bỏ, khai lại 30", bs.decl_fps(S, 60, T0 + 4 + bs.DECL_MEM_S + 1) == 30)
v = bs.decl_learn(S, 40.0, T0 + 4 + bs.DECL_MEM_S + 1)
ck("… lần đo đầu sau khi cũ → lấy thẳng số mới (không trộn số cũ)", v == 40.0, v)
bs.decl_learn("127.0.0.1:16416", 11.0, T0)
ck("không khai dưới DECL_MIN = 10", bs.decl_fps("127.0.0.1:16416", 60, T0) == 11 and bs.DECL_MIN == 10
   and bs.decl_fps("127.0.0.1:16448", 5, T0) == 10)
bs._DECL_BAD[S] = T0 + 100
ck("máy đang bị đánh dấu 'không nhận frame-rate' → 0 (scrcpy khai 60 như cũ) · hết hạn thì khai lại", bs.decl_fps(S, 60, T0) == 0 and bs.decl_fps(S, 60, T0 + 101) > 0)
reset(); bs.DECL_ON = False
ck("STREAM_DECL_FPS=0 → tắt hẳn (0)", bs.decl_fps(S, 60, T0) == 0)
reset()

print("2. lệnh scrcpy")
c0 = bs.scrcpy_short_cmd("/data/local/tmp/s.jar", 0x1234, 1280, 60, 4000, 1.0)
c1 = bs.scrcpy_short_cmd("/data/local/tmp/s.jar", 0x1234, 1280, 60, 4000, 0.5, 25)
ck("lệnh rút gọn (máy thật) mặc định KHÔNG có frame-rate (máy thật không đổi gì)", "frame-rate" not in c0, c0)
ck("… có decl → thêm ',frame-rate=N' ngay sau khoảng khung khoá", "video_codec_options=i-frame-interval:float=0.5,frame-rate=25" in c1, c1)
ck("lệnh dài (máy ảo) nối ',frame-rate={decl}' khi decl > 0",
   '+ (f",frame-rate={self.decl}" if self.decl > 0 else ""))' in BSS)
v1 = bs.ScrcpyVideo(S, 1280, 60, 3000, lambda *a: None, kind="scrcpy", decl=24)
v2 = bs.ScrcpyVideo(S, 1280, 60, 3000, lambda *a: None, kind="cbv", decl=24)
v3 = bs.ScrcpyVideo(S, 1280, 60, 3000, lambda *a: None)
ck("ScrcpyVideo giữ decl · cbvideo (Android 9) luôn 0 · mặc định 0", v1.decl == 24 and v2.decl == 0 and v3.decl == 0, (v1.decl, v2.decl, v3.decl))

print("3. phiên: ai được khai · khoảng khung khoá")
def sess(**kw):
    f = types.SimpleNamespace(is_preview=False, a9=False, kf_legacy=False, phone={"port": 16384}, serial=S, name="MuMu-1",
                              restart_req=None, last_restart=0.0)
    f.__dict__.update(kw)
    f._decl = lambda fps, now=None: bs.Session._decl(f, fps, now)
    return f
ck("máy ảo MuMu → khai (30 khi chưa đo)", bs.Session._decl(sess(), 60) == 30)
ck("KHÔNG khai: máy thật · Android 9 · ô xem trước",
   bs.Session._decl(sess(phone={"real": True}), 60) == 0 and bs.Session._decl(sess(a9=True), 60) == 0 and bs.Session._decl(sess(is_preview=True), 60) == 0)
f = sess()
k = bs.key_every(3000)
ck("có khai → khoảng khung khoá = SCR_KEY_S giây THẬT (bộ nén đếm theo số khung khai)",
   abs(bs.Session._iframe(f, 60, 3000, 30) - max(0.1, min(5.0, bs.SCR_KEY_S * k))) < 1e-9, bs.Session._iframe(f, 60, 3000, 30))
ck("không khai → công thức cũ (giây ở 60 khung) giữ nguyên",
   abs(bs.Session._iframe(f, 30, 3000) - max(0.1, min(5.0, bs.SCR_KEY_S * k * 30 / 60.0))) < 1e-9)
ck("kf_legacy → SCR_IFRAME dù có khai", bs.Session._iframe(sess(kf_legacy=True), 60, 3000, 30) == bs.SCR_IFRAME)
ck("_start_video_scrcpy: mk() tính decl mỗi lần bật (cbv = 0) và đưa vào cả _iframe lẫn ScrcpyVideo",
   'dc = self._decl(fps) if kd != "cbv" else 0' in BSS and bool(__import__("re").search(r"iframe=self\._iframe\(fps, kbps, dc\), quick=qk, ready_wait=wait, kind=kd, decl=dc(, ov=self\._ov_want\(\))?\)", BSS)))   # 22/12f: + ov

print("4. đo số khung thật → nhớ + bật lại bộ nén khi lệch")
logs = []
bs_log = bs.log; bs.log = lambda *a: logs.append(" ".join(str(x) for x in a))
try:
    reset(); f = sess(); e = types.SimpleNamespace(enc="scrcpy", decl=30, fps=60)
    bs.Session._decl_watch(f, e, 15.0, T0); bs.Session._decl_watch(f, e, 15.0, T0 + 4)
    ck("2 lần đo lệch (khai 30, ra 15) → chưa bật lại", f.restart_req is None and f._dw == 2, (f.restart_req, f._dw))
    bs.Session._decl_watch(f, e, 15.0, T0 + 8)
    ck("lần thứ 3 → restart_req = 'fps', lần bật sau khai 15", f.restart_req == "fps" and bs.decl_fps(S, 60, T0 + 9) == 15 and any("khai lại 15" in x for x in logs), (f.restart_req, logs))
    f.restart_req = None; f.last_restart = T0 + 9; e2 = types.SimpleNamespace(enc="scrcpy", decl=15, fps=60)
    for i in range(4): bs.Session._decl_watch(f, e2, 40.0, T0 + 12 + 4 * i)
    ck("lệch tiếp ngay sau đó → KHÔNG bật lại trong DECL_GAP = 90 giây (mỗi lần bật lại đứng hình ~1 giây)", f.restart_req is None and bs.DECL_GAP == 90.0)
    bs.Session._decl_watch(f, e2, 40.0, T0 + 8 + bs.DECL_GAP + 1)
    ck("… quá 90 giây → bật lại với số mới (tăng lên)", f.restart_req == "fps" and bs.decl_fps(S, 60, T0 + 100) > 25, (f.restart_req, bs._DECL_MEM.get(S)))
    reset(); f = sess()
    for i in range(5): bs.Session._decl_watch(f, e, 8.0, T0 + 4 * i)
    ck("màn đứng yên (< 12 khung/giây — scrcpy chỉ lặp khung) → không nhớ, không bật lại", f.restart_req is None and S not in bs._DECL_MEM)
    for i in range(5): bs.Session._decl_watch(f, e, 24.0, T0 + 4 * i)
    ck("lệch ít (khai 30, ra 24 < ×1,5) → không bật lại (chỉ nhớ)", f.restart_req is None and S in bs._DECL_MEM)
    reset(); f = sess()
    for i in range(5): bs.Session._decl_watch(f, types.SimpleNamespace(enc="nvenc", decl=0, fps=60), 60.0, T0 + 4 * i)
    ck("bộ nén ffmpeg (quay cửa sổ WGC) → không đo / không nhớ (ra đều số khung)", f.restart_req is None and S not in bs._DECL_MEM)
    reset(); f = sess(phone={"real": True})
    for i in range(5): bs.Session._decl_watch(f, types.SimpleNamespace(enc="scrcpy", decl=0, fps=60), 20.0, T0 + 4 * i)
    ck("máy thật → không nhớ, không bật lại", f.restart_req is None and S not in bs._DECL_MEM)
    reset(); f = sess(restart_req="quality")
    for i in range(5): bs.Session._decl_watch(f, e, 15.0, T0 + 4 * i)
    ck("đang chờ bật lại vì lý do khác → không ghi đè lý do", f.restart_req == "quality")
finally:
    bs.log = bs_log; reset()
ck("_fps_watch gọi _decl_watch mỗi lần đo 4 giây", "self._fw = [e, now, n, hits]\n        self._decl_watch(e, got, now)" in BSS)

print("5. máy không nhận frame-rate → tự về cách cũ 6 giờ")
ck("bật lần đầu lỗi khi đang khai → _DECL_BAD 6 giờ (không đụng kf_legacy)",
   'if getattr(e_, "enc", "") == "scrcpy" and int(getattr(e_, "decl", 0) or 0) > 0:\n                    _DECL_BAD[self.serial] = time.time() + 6 * 3600' in BSS)
ck("scrcpy dừng khi chưa ra khung mà đang khai → _DECL_BAD 6 giờ + ghi nhật ký",
   "if int(getattr(self.enc, \"decl\", 0) or 0) > 0:\n                            _DECL_BAD[self.serial] = time.time() + 6 * 3600" in BSS and "máy này về cách cũ 6 giờ rồi bật lại" in BSS)
ck("thông số admin có dfps (số khung đang khai)", 'st["dfps"] = self.enc.decl' in BSS)

print("6. phát hành")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("bluestream BS_SUB 05/12d · số đời ≥ 2026120509", 'BS_SUB = "06/12g"' in BSS and gen(BSS) >= 2026120509)
ck("sua-tat-ca VER 05/12d · số đời ≥ 2026120509 · dấu bản bluestream 05/12d",
   sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120509 and ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES)
ck("lớp bảo vệ phải có (MUST) thêm decl_fps — sua-tat-ca và guard giống nhau, có thật trong file",
   "def decl_fps(" in sua.MUST["bluestream.py"] and '"def sec_daemon_up(", "def decl_fps("' in GRD and all(m in BSS for m in sua.MUST["bluestream.py"]))
ck("ghi chú 05/12b ở đầu sua-tat-ca · dòng khởi động của bản mới (sua-tat-ca chờ dòng này sau khi bật lại) có trong bluestream",
   "#        05/12b — MuMu hết \"vỡ hình\"" in SUA and sua.MARK_RUN["bluestream"] == "bản 06/12g: lệnh tại chỗ cho bộ nén" and 'log("' + sua.MARK_RUN["bluestream"] in BSS)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
