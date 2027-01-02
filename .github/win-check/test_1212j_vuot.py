# -*- coding: utf-8 -*-
"""12/12j · #127 (khách báo 22:39 + ảnh 22:45): "đa nhiệm ở Android nhiều lúc vuốt tìm các app khác mãi không được" · "chưa mượt".
   Gốc: (1) mạng khách giật → lệnh "kéo" tới máy chủ DỒN CỤC → scrcpy bơm vào máy cùng 1 mili giây rồi im > 40 ms → Android
   (VelocityTracker) coi ngón đã dừng → đà vuốt = 0 / sai → màn đa nhiệm bật về app cũ; (2) cứ 2 lần xoay máy (game ngang ⇄ đa nhiệm
   dọc) là bluestream tưởng scrcpy nhớ cỡ cũ → hạ xuống lệnh input chậm.
   #123: Android 12+ hiện viên "Shell đã dán từ bảng nhớ tạm" sau MỖI chữ có dấu → tắt 1 lần mỗi máy (chỉ khi chưa ai đặt).
   1. Luồng gửi thật (_writer): lệnh tới đều (60 / 120 Hz) không chờ · lệnh kéo dồn cục được giãn theo nhịp thật của máy khách ·
      chờ tối đa TOUCH_PACE kể từ lúc tới · nhấc ngón đi liền sau lệnh kéo cuối · 2 ngón · TOUCH_PACE_MS=0 = như cũ
   2. Mô phỏng VelocityTracker của Android (xoá lịch sử khi 2 mẫu cách > 40 ms · bình phương tối thiểu 100 ms cuối):
      mạng dồn 4 lệnh / 67 ms → trước: đà sai hẳn · sau: đà gần đúng
   3. Xoay máy: hình chưa xoay theo → không đếm, không hạ xuống input · lệch hướng > 8 giây → như cũ · scrcpy nhớ cỡ cũ (cùng hướng)
      → vẫn nối lại như cũ · set_view đổi hướng → xoá đếm
   4. _clipn_off: lệnh chỉ đặt 0 khi đang null · 1 lần / máy · adb lỗi → lần sau thử lại · CLIPN_OFF=0 / SELFTEST → không gọi
   5. touch(): chế độ scrcpy → hàng đợi loại "touch" kèm giờ tới · chế độ input như cũ
   6. Kiểm tĩnh: sua-tat-ca VER 12/12j · cb-gen ≥ 2026121209 · MUST _pace_wait (sua + guard) · lịch sử · dòng khởi động · không IP
   Chạy: python3 .github/win-check/test_1212j_vuot.py"""
import importlib.util, io, os, queue, re, struct, sys, threading, time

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


bs = load_mod("bluestream_1212j", "windows", "bluestream.py")
BSS = rd("windows", "bluestream.py")
PACE = bs.TOUCH_PACE


def mk_ctl():
    c = object.__new__(bs.Control)
    c.q = queue.Queue(); c.ready = threading.Event(); c.ready.set(); c.dead = False; c.seq = 0
    c.serial = "test-1212j"; c.mode = "scrcpy"; c.fg = ""; c.fg_ic = ""; c.fg_t = time.time() + 999
    c.lw = {}; c.tw = {}; c.tiv = 0.007; c.n_pace = 0; c.rot_t = 0.0
    c.held = {}; c.active = set(); c.tlock = threading.Lock(); c.lock = threading.Lock(); c.dpos = {}; c.down = {}
    c.nat = (720, 1280); c.vw, c.vh = 720, 1280; c.nat_t = time.time()
    c.n_tap = c.n_late = 0; c.stat_t = time.time(); c.dfix = False; c.dfix_busy = False; c.dfix_at = 0.0
    c.miss_t = 0.0; c.miss_log = time.time(); c.n_miss = 0; c.miss_same = 0; c.retrying = False
    return c


def run_feed(plan, pace=None):
    """plan: [(giờ gửi tính từ đầu (giây), action, pointer, x)] — đưa lệnh vào hàng đợi ĐÚNG GIỜ như mạng thật
       → ([(giờ máy nhận, action, pointer, x)], [giờ tới], luồng gửi còn sống?)."""
    old = bs.TOUCH_PACE
    if pace is not None: bs.TOUCH_PACE = pace
    try:
        c = mk_ctl(); out = []

        def raw(b):
            if not b: return
            _, a, ptr, x, y, w, h, pr, ab, bb = struct.unpack(">BBqiiHHHii", b)
            out.append((time.perf_counter(), a, ptr, x))
        c._raw = raw
        th = threading.Thread(target=c._writer, daemon=True); th.start()
        t0 = time.perf_counter() + 0.03; arr = []
        for off, a, ptr, x in plan:
            d = t0 + off - time.perf_counter()
            if d > 0: time.sleep(d)
            now = time.perf_counter(); arr.append(now)
            c.q.put(("touch", (c._pkt(a, ptr, x, 100, 720, 1280), a, ptr, now)))
        c.q.put(None); th.join(5)
        return out, arr, th.is_alive(), c
    finally:
        bs.TOUCH_PACE = old


def smooth(hz, n=12, step=20):
    iv = 1.0 / hz
    return [(0.0, 0, 0, 100)] + [(iv * k, 2, 0, 100 + step * k) for k in range(1, n + 1)] + [(iv * n + 0.002, 1, 0, 100 + step * n)]


def bunched(n=16, step=20, iv=1 / 60, burst=4):
    """Máy khách 60 Hz gửi đều; mạng giữ lại rồi thả 4 lệnh / lần (≈ 67 ms) — đúng kiểu 4G / UDP mất gói rồi gửi lại."""
    per = iv * burst; plan = [(0.0, 0, 0, 100)]
    for k in range(1, n + 1):
        plan.append((per * ((k + burst - 1) // burst), 2, 0, 100 + step * k))
    plan.append((plan[-1][0], 1, 0, 100 + step * n))           # nhấc ngón tới cùng cục cuối
    return plan


def moves(out, ptr=0):
    return [o for o in out if o[1] == 2 and o[2] == ptr]


def android_vx(evts):
    """Mô phỏng VelocityTracker (AOSP): MOVE cách mẫu trước > 40 ms → xoá lịch sử · UP cách mẫu cuối > 40 ms → đà 0 ·
       đà = bình phương tối thiểu bậc 1 trên các mẫu trong 100 ms cuối. Mẫu trùng giờ → vô cực (đà vô nghĩa)."""
    hist = []; last = None
    for t, a, ptr, x in evts:
        if a == 0:
            hist = [(t, x)]; last = t
        elif a == 2:
            if last is not None and t - last > 0.040: hist = []
            hist.append((t, x)); last = t
        elif a == 1:
            if last is None or t - last > 0.040: return 0.0
            break
    if not hist: return 0.0
    tn = hist[-1][0]; pts = [(t, x) for t, x in hist if tn - t <= 0.100]
    if len(pts) < 2: return 0.0
    mt = sum(t for t, _ in pts) / len(pts); mx = sum(x for _, x in pts) / len(pts)
    den = sum((t - mt) ** 2 for t, _ in pts)
    if den < 1e-9: return float("inf")
    return sum((t - mt) * (x - mx) for t, x in pts) / den


print("1. Luồng gửi thật (_writer) — giãn nhịp lệnh kéo dồn cục")
ck("mặc định chờ tối đa 40 ms · cấu hình TOUCH_PACE_MS", abs(PACE - 0.04) < 1e-9 and 'C.get("TOUCH_PACE_MS", "40")' in BSS, PACE)

for hz in (60, 120):
    out, arr, alive, c = run_feed(smooth(hz))
    dl = [o[0] - a for o, a in zip(out, arr)]
    ck(f"máy khách {hz} Hz, mạng êm (lệnh tới đều) → gửi gần như ngay (trễ thêm trung bình {sum(dl) / len(dl) * 1000:.1f} ms, "
       f"tối đa {max(dl) * 1000:.1f} ms)", not alive and len(out) == len(arr) and max(dl) < 0.006 and sum(dl) / len(dl) < 0.0015,
       (max(dl), sum(dl) / len(dl), c.n_pace))

PLAN = bunched()
out, arr, alive, c = run_feed(PLAN)
mv = moves(out); dl = [o[0] - a for o, a in zip(out, arr)]
inner = [mv[i + 1][0] - mv[i][0] for i in range(len(mv) - 1)]
ck("mạng dồn 4 lệnh / 67 ms → đủ 18 lệnh, đúng thứ tự (đặt · 16 kéo · nhấc)", not alive and [o[1] for o in out] == [0] + [2] * 16 + [1]
   and [o[3] for o in mv] == sorted(o[3] for o in mv), [(o[1], o[3]) for o in out])
ck(f"lệnh kéo trong 1 cục được giãn ra (≥ 3,5 ms / lệnh; nhỏ nhất {min(inner) * 1000:.1f} ms) thay vì cùng 1 mili giây",
   min(inner) >= 0.0035, [round(x * 1000, 1) for x in inner])
ck(f"không lệnh nào chờ quá TOUCH_PACE (+ 8 ms lệch đồng hồ) — chờ lâu nhất {max(dl) * 1000:.1f} ms", max(dl) <= PACE + 0.008, max(dl))
ck(f"khoảng hở lớn nhất giữa 2 lệnh kéo < 40 ms ({max(inner) * 1000:.1f} ms) → Android không coi ngón đã dừng",
   max(inner) < 0.040, [round(x * 1000, 1) for x in inner])
ck("nhấc ngón đi liền sau lệnh kéo cuối (≤ 5 ms) — Android giữ đà", out[-1][1] == 1 and out[-1][0] - mv[-1][0] <= 0.005, out[-1][0] - mv[-1][0])
ck("đã nhấc ngón → quên giờ gửi + nhịp của ngón đó", 0 not in c.lw and 0 not in c.tw, (c.lw, c.tw))
ck(f"đo được nhịp gửi thật của máy khách ≈ 16,7 ms ({c.tiv * 1000:.1f} ms)", 0.010 <= c.tiv <= 0.025, c.tiv)

out0, arr0, alive0, _ = run_feed(PLAN, pace=0.0)
mv0 = moves(out0)
gap0 = max(mv0[i + 1][0] - mv0[i][0] for i in range(len(mv0) - 1))
ck(f"TOUCH_PACE_MS=0 → như cũ: gửi ngay khi tới (dồn cục, hở {gap0 * 1000:.0f} ms)", not alive0 and len(out0) == 18
   and max(o[0] - a for o, a in zip(out0, arr0)) < 0.006 and gap0 > 0.050, gap0)

print("2. Mô phỏng VelocityTracker của Android (đà khi thả tay)")
TRUE_V = 20 * 60.0                                            # 20 điểm ảnh mỗi lệnh × 60 lệnh/giây
v_new, v_old = android_vx(out), android_vx(out0)
ck(f"đà thật {TRUE_V:.0f} px/s · giãn nhịp → Android tính {v_new:.0f} px/s (lệch ≤ 35 %)", abs(v_new - TRUE_V) <= 0.35 * TRUE_V, v_new)
ck(f"không giãn (bản cũ) → đà sai hẳn ({v_old:.0f} px/s: 0 hoặc gấp > 3 lần) — đúng lỗi khách gặp", v_old == 0 or v_old > 3 * TRUE_V, v_old)
late = PLAN[:-1] + [(PLAN[-1][0] + 0.004, 1, 0, PLAN[-1][3])]
out_l, _, _, _ = run_feed(late)
ck("nhấc ngón tới trễ 4 ms sau cục cuối vẫn giữ đà", android_vx(out_l) > 0.5 * TRUE_V, android_vx(out_l))

two = [(0.0, 0, 0, 100), (0.0005, 0, 1, 500)]
for b in range(1, 5):
    for k in range(4):
        i = (b - 1) * 4 + k + 1
        two += [(b * 0.0667, 2, 0, 100 + 20 * i), (b * 0.0667, 2, 1, 500 - 20 * i)]
two += [(4 * 0.0667, 1, 0, 420), (4 * 0.0667, 1, 1, 180)]
out2, arr2, alive2, _ = run_feed(two)
ok2 = not alive2 and len(out2) == len(two)
for p in (0, 1):
    m = moves(out2, p)
    g = [m[i + 1][0] - m[i][0] for i in range(len(m) - 1)]
    ok2 = ok2 and min(g) >= 0.003 and max(g) < 0.045
ck("2 ngón cùng dồn cục (chụm / game) → mỗi ngón đều được giãn, không ngón nào chờ quá mức",
   ok2 and max(o[0] - a for o, a in zip(out2, arr2)) <= PACE + 0.010, [(o[1], o[2], round((o[0] - out2[0][0]) * 1000)) for o in out2][:12])

print("3. Xoay máy — không hạ xuống lệnh input oan")


def mk_rot(view, cur, wm=(720, 1280)):
    c = mk_ctl(); c.vw, c.vh = view
    calls = {"cleanup": 0, "retry": 0}
    c._cleanup = lambda keep_queue=False: calls.__setitem__("cleanup", calls["cleanup"] + 1)
    c._kick_retry = lambda: calls.__setitem__("retry", calls["retry"] + 1)
    bs.device_size = lambda serial: wm
    bs.device_size_cur = lambda serial: cur
    return c, calls


_ds, _dc = bs.device_size, bs.device_size_cur
try:
    c, calls = mk_rot((720, 1280), (1280, 720))
    for _ in range(3): c._size_refresh()
    ck("máy đã xoay ngang, hình còn dọc (đang xoay) → 3 lần scrcpy bỏ chạm vẫn KHÔNG hạ xuống input", c.mode == "scrcpy"
       and calls["cleanup"] == 0 and c.miss_same == 0 and c.rot_t > 0, (c.mode, calls, c.miss_same))
    c.rot_t = time.time() - 9
    for _ in range(2): c._size_refresh()
    ck("lệch hướng quá 8 giây (hình không bao giờ xoay theo) → như cũ: nối lại scrcpy, tạm lệnh input", c.mode == "input"
       and calls["cleanup"] == 1 and calls["retry"] == 1, (c.mode, calls))
    c, calls = mk_rot((720, 1280), (720, 1280))
    for _ in range(2): c._size_refresh()
    ck("cùng hướng, cỡ không đổi mà scrcpy vẫn bỏ chạm (scrcpy nhớ cỡ cũ) → vẫn nối lại như 09/11", c.mode == "input"
       and calls["cleanup"] == 1, (c.mode, calls))
    c, calls = mk_rot((1280, 720), (1280, 720))
    c.rot_t = time.time() - 3; c._size_refresh()
    ck("hướng đã khớp → xoá mốc 'đang xoay'", c.rot_t == 0.0 and c.miss_same == 1, (c.rot_t, c.miss_same))
    c, calls = mk_rot((720, 1280), (1080, 1920), wm=(1080, 1920))
    c.miss_same = 1; c._size_refresh()
    ck("máy đổi độ phân giải (wm size mới) → nhận cỡ mới, xoá đếm", c.nat == (1080, 1920) and c.miss_same == 0 and c.mode == "scrcpy",
       (c.nat, c.miss_same))
    c, calls = mk_rot((720, 1280), None)
    c._size_refresh()
    ck("dumpsys lỗi (không đọc được cỡ đang hiện) → đếm như cũ, không văng", c.miss_same == 1 and c.mode == "scrcpy", c.miss_same)
finally:
    bs.device_size, bs.device_size_cur = _ds, _dc

c = mk_ctl(); c.miss_same = 1; c.rot_t = 5.0
c.set_view(1280, 720)
ck("set_view đổi hướng (máy xoay xong, hình mới tới) → xoá đếm + mốc xoay", c.miss_same == 0 and c.rot_t == 0.0 and (c.vw, c.vh) == (1280, 720))
c.miss_same = 1; c.set_view(1920, 1080)
ck("set_view cùng hướng (đổi chất lượng hình) → giữ đếm", c.miss_same == 1 and (c.vw, c.vh) == (1920, 1080))

print("4. Tắt viên \"Shell đã dán từ bảng nhớ tạm\" (#123)")
cmds = []; reply = {"r": (0, "null\n", "")}
_adb, _st, _co = bs.adb, bs.SELFTEST, bs.CLIPN_OFF


def wait_n(n, t=3.0):
    end = time.time() + t
    while time.time() < end and len(cmds) < n: time.sleep(0.01)
    time.sleep(0.05)


try:
    bs.adb = lambda serial, *a, **k: (cmds.append((serial, a)), reply["r"])[1]
    bs.SELFTEST = False; bs.CLIPN_OFF = True; bs._CLIPN.clear()
    c = mk_ctl(); c.serial = "clip-1"
    c._clipn_off(); wait_n(1)
    sh = cmds[0][1][-1] if cmds else ""
    ck("1 lệnh adb shell: đọc cài đặt, CHỈ đặt 0 khi đang null (khách tự bật lại thì giữ)", len(cmds) == 1 and cmds[0][1][0] == "shell"
       and "settings get secure clipboard_show_access_notifications" in sh
       and "[ x$v = xnull ] && settings put secure clipboard_show_access_notifications 0" in sh and '"' not in sh, cmds)
    c._clipn_off(); c2 = mk_ctl(); c2.serial = "clip-1"; c2._clipn_off(); wait_n(2, 0.3)
    ck("1 lần mỗi máy (phiên sau / nối lại scrcpy không gọi lại)", len(cmds) == 1, cmds)
    reply["r"] = (1, "", "error: device offline")
    c3 = mk_ctl(); c3.serial = "clip-2"; c3._clipn_off(); wait_n(2)
    ck("adb lỗi → bỏ dấu đã làm, lần nối sau thử lại", len(cmds) == 2 and "clip-2" not in bs._CLIPN, (cmds, bs._CLIPN))
    reply["r"] = (0, "1\n", "")
    c4 = mk_ctl(); c4.serial = "clip-3"; c4._clipn_off(); wait_n(3)
    ck("máy đã có giá trị (khách bật lại = 1) → lệnh chạy nhưng không đặt gì (điều kiện trong lệnh), vẫn đánh dấu xong",
       len(cmds) == 3 and "clip-3" in bs._CLIPN)
    bs.CLIPN_OFF = False; c5 = mk_ctl(); c5.serial = "clip-4"; c5._clipn_off(); wait_n(4, 0.3)
    ck("CLIPN_OFF=0 → không gọi", len(cmds) == 3)
    bs.CLIPN_OFF = True; bs.SELFTEST = True; c6 = mk_ctl(); c6.serial = "clip-5"; c6._clipn_off(); wait_n(4, 0.3)
    ck("SELFTEST → không gọi", len(cmds) == 3)
finally:
    bs.adb, bs.SELFTEST, bs.CLIPN_OFF = _adb, _st, _co
ck("gọi sau khi nối scrcpy xong (lần đầu + nối lại)", BSS.count("self._clipn_off()") == 2
   and 'self.mode = "scrcpy"; self.ready.set()\n            self._clipn_off()' in BSS)
ck("CLIPN_OFF mặc định BẬT", bs.CLIPN_OFF is True and 'C.get("CLIPN_OFF", "1")' in BSS)

print("5. touch() — đường thường đi hàng đợi loại \"touch\"")
c = mk_ctl(); _th = bs.TAP_HOLD
try:
    bs.TAP_HOLD = 0.0
    c.touch(0, 0, 32768, 32768); c.touch(2, 0, 33000, 32768); c.touch(1, 0, 33000, 32768)
    its = [c.q.get_nowait() for _ in range(c.q.qsize())]
    ck("đặt · kéo · nhấc → 3 mục 'touch' (gói scrcpy, action, ngón, giờ tới)", [i[0] for i in its] == ["touch"] * 3
       and [i[1][1] for i in its] == [0, 2, 1] and all(isinstance(i[1][3], float) for i in its)
       and struct.unpack(">BB", its[1][1][0][:2]) == (2, 2), its)
    c.mode = "input"; c._shell = lambda cmd: c.q.put(("shell", (cmd, time.time())))
    c.touch(0, 0, 100, 100); c.touch(1, 0, 100, 100)
    its = [c.q.get_nowait() for _ in range(c.q.qsize())]
    ck("chế độ input → như cũ (input tap), không có mục 'touch'", [i[0] for i in its] == ["shell"] and its[0][1][0].startswith("input tap"), its)
finally:
    bs.TAP_HOLD = _th

print("6. Kiểm tĩnh")
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
SUA = rd("windows", "sua-tat-ca.py"); GRD = rd(".github", "guard", "check.py")
sua = load_mod("sua_1212j", "windows", "sua-tat-ca.py")
ck("sua-tat-ca VER 12/12j · cb-gen sua + bluestream ≥ 2026121209 · lịch sử 12/12j", sua.VER in ("12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026121209
   and gen(BSS) >= 2026121209 and "12/12j — " in SUA, (sua.VER, gen(SUA), gen(BSS)))
ck("MUST bluestream có def _pace_wait( (sua-tat-ca + guard) và mọi MUST có thật trong file",
   "def _pace_wait(" in sua.MUST["bluestream.py"] and '"def q_pick(", "def _pace_wait("' in GRD and all(m in BSS for m in sua.MUST["bluestream.py"]))
ck("dòng khởi động có bản 12/12j", 'log("bản 12/12j: vuốt đa nhiệm / thả tay có đà' in BSS)
blk = BSS[BSS.index("# 12/12j · #127: mạng khách giật"):BSS.index("_CLIPN = set()")]
blk2 = BSS[BSS.index("    def _clipn_off(self):"):BSS.index("    def _kick_retry(self):")]
ck("không có địa chỉ IP / khoá bí mật trong phần thêm", not re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", blk + blk2)
   and "token" not in (blk + blk2).lower())

print(f"\n== {OK} đạt, {FAIL} lỗi ==")
sys.exit(1 if FAIL else 0)
