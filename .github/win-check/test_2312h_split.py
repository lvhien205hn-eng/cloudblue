# -*- coding: utf-8 -*-
"""23/12h (#14) · ◫ Chia đôi màn hình — kiểm nhanh máy chủ (cpapi.win_split + win_run('split') + handler + so chuỗi giữ nguyên nhánh cũ).
   Chạy:  python .github/win-check/test_2312h_split.py"""
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
home = tempfile.mkdtemp(prefix="cpapi_split_")
open(os.path.join(home, "cloudphone.conf"), "w").write(
    "SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\n"
)
os.environ["HOME"] = home
os.environ["USERPROFILE"] = home
os.environ["CB_HOME"] = home
os.makedirs(os.path.join(home, "logs"), exist_ok=True)
os.makedirs(os.path.join(home, "redroid"), exist_ok=True)


def _load(name, relpath):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, relpath))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


cp = _load("cpapi_sp", "cpapi.py")
ra = _load("real_api_sp", os.path.join("realphone", "real_api.py"))
MODS = [("cpapi.py", cp), ("realphone/real_api.py", ra)]

OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", str(extra)[:700], flush=True)


def geo(w, h, dpi=320, nav=96, top=48, cap=72, mn=440, right=0):
    return {"w": w, "h": h, "dpi": dpi, "nav": nav, "top": top, "right": right, "bottom": nav, "cap": cap, "min": mn}


def inside(a, r):
    return r[0] >= a[0] and r[1] >= a[1] and r[2] <= a[2] and r[3] <= a[3] and r[0] >= 0 and r[1] >= 0 and r[2] > r[0] and r[3] > r[1]


print("1. win_split — hàm thuần tính 2 ô")
for mname, mod in MODS:
    g_port = geo(720, 1280)
    a_port = mod.win_area(g_port)
    c1, c2 = mod.win_split(g_port)
    ck(f"[{mname}] 720×1280@320 (2 app thường): phủ kín win_area, không đè, không hở",
       inside(a_port, c1) and inside(a_port, c2) and mod._ovl(c1, c2) == 0
       and mod._area(c1) + mod._area(c2) == mod._area(a_port) and c1[3] == c2[1], (a_port, c1, c2))

    g_land = geo(1280, 720)
    a_land = mod.win_area(g_land)
    l1, l2 = mod.win_split(g_land)
    ck(f"[{mname}] 1280×720@320 (2 app thường): chia trái / phải, phủ kín, không đè, không hở",
       inside(a_land, l1) and inside(a_land, l2) and mod._ovl(l1, l2) == 0
       and mod._area(l1) + mod._area(l2) == mod._area(a_land) and l1[2] == l2[0], (a_land, l1, l2))

    fl1, fl2 = mod.win_split(g_port, ("land", ""))
    exp_fl1 = mod.win_shape(g_port, (a_port[0], a_port[1], a_port[2], a_port[1] + (a_port[3] - a_port[1]) // 2), "land")
    ck(f"[{mname}] app 1 ép ngang ('land'): ô 1 đúng 16:9 đủ bề ngang, ô 2 = hết phần còn lại",
       fl1 == exp_fl1 and fl1[2] - fl1[0] == 720 and fl2 == (a_port[0], fl1[3], a_port[2], a_port[3])
       and mod._ovl(fl1, fl2) == 0 and mod._area(fl1) + mod._area(fl2) == mod._area(a_port), (fl1, fl2, exp_fl1))

    rl1, rl2 = mod.win_split(g_port, ("", "land"))
    ck(f"[{mname}] chỉ app 2 ép ngang ('land'): ô 2 neo sát đáy, ô 1 = toàn bộ phần còn lại",
       rl2[3] == a_port[3] and rl1 == (a_port[0], a_port[1], a_port[2], rl2[1])
       and mod._ovl(rl1, rl2) == 0 and mod._area(rl1) + mod._area(rl2) == mod._area(a_port), (rl1, rl2))

    bb1, bb2 = mod.win_split(g_port, ("land", "land"))
    ck(f"[{mname}] cả 2 app đều ép hướng ('land', 'land'): trong win_area, không đè nhau",
       inside(a_port, bb1) and inside(a_port, bb2) and mod._ovl(bb1, bb2) == 0, (bb1, bb2))

    g_tiny = geo(500, 700, nav=60, top=40, cap=50, mn=440)
    a_tiny = mod.win_area(g_tiny)
    t1, t2 = mod.win_split(g_tiny)
    ck(f"[{mname}] màn nhỏ hơn 2×min: vẫn trong win_area, không âm, neo 2 đầu",
       inside(a_tiny, t1) and inside(a_tiny, t2) and t1[1] == a_tiny[1] and t2[3] == a_tiny[3], (a_tiny, t1, t2))

    g_odd = geo(721, 1281)
    a_odd = mod.win_area(g_odd)
    o1, o2 = mod.win_split(g_odd)
    ck(f"[{mname}] số lẻ (721×1281): không hở 1 px, phủ kín win_area",
       o1[3] == o2[1] and mod._area(o1) + mod._area(o2) == mod._area(a_odd), (a_odd, o1, o2))


class FakePhone:
    """Giả lập tối giản đủ lệnh shell mà win_run('split') gọi (sdk 28 / 29 / 31 / 35)."""

    def __init__(self, sdk=31, w=720, h=1280, tasks=None, fail_to=False, old_ids=None, fail_ids=None, mod=None, free=True):
        self.sdk = sdk
        self.w, self.h = w, h
        self.tasks = list(tasks or [])
        self.fail_to = fail_to
        self.old_ids = set(old_ids or [])
        self.fail_ids = set(fail_ids or [])
        self.mod = mod or cp
        self.free = free                 # False = máy CHƯA bật cài đặt cửa sổ nổi (lần bấm đầu trên bo máy thật)
        self.log = []
        self.recreated = []

    def _fmt_tasks(self):
        out = []
        hdr = "Stack" if self.sdk < 31 else "RootTask"
        for t in self.tasks:
            b = t["b"]
            out.append(f"{hdr} id={t['id']} bounds=[{b[0]},{b[1]}][{b[2]},{b[3]}] displayId=0 userId={t['user']}")
            out.append(f"  configuration={{mWindowingMode={t['mode']} mActivityType={t.get('type','standard')}}}")
            out.append(f"  taskId={t['id']}: {t['comp']} bounds=[{b[0]},{b[1]}][{b[2]},{b[3]}] userId={t['user']} visible={'true' if t.get('vis', True) else 'false'} topActivity=ComponentInfo{{{t['comp']}}}")
        return "\n".join(out)

    def _match_tasks(self, cmd):
        mt = re.search(r"--task (\d+)", cmd)
        if mt:
            tid = int(mt.group(1))
            return [t for t in self.tasks if t["id"] == tid]
        mu = re.search(r"--user (\d+)", cmd)
        u_want = int(mu.group(1)) if mu else None
        return [t for t in self.tasks if t["comp"] in cmd and (u_want is None or t["user"] == u_want)]

    def sh(self, cmd, timeout=30):
        self.log.append(cmd)
        if cmd == self.mod.WIN_STATE_SH:
            return "\n".join([
                str(self.sdk),
                "#S",
                self._fmt_tasks(),
                "#D",
                f"  mDisplayId=0 cur={self.w}x{self.h} app={self.w}x{self.h - 96}",
                "#W",
                "Physical density: 320",
                "#F",
                "1" if self.free else "0",
                "#R",
                "0" if self.sdk >= self.mod.WIN_SCM_SDK else "1",
                "1",
            ])
        if "am stack list" in cmd:
            return self._fmt_tasks()
        if cmd.startswith("dumpsys activity activities"):
            lines = []
            for idx, t in enumerate(self.tasks):
                rm = "RESIZE_MODE_UNRESIZEABLE" if t["id"] in self.old_ids else "RESIZE_MODE_RESIZEABLE"
                ori = "SCREEN_ORIENTATION_LANDSCAPE" if t.get("land") else "SCREEN_ORIENTATION_UNSPECIFIED"
                lines.append(f"  * Hist #{idx}: ActivityRecord{{abc u{t['user']} {t['comp']} t{t['id']}}}")
                lines.append(f"    mOrientation={ori}")
                lines.append(f"    resizeMode={rm}")
            return "\n".join(lines)
        if cmd.startswith("input keyevent 3"):
            for t in self.tasks:
                if t["mode"] == "fullscreen":
                    t["vis"] = False
            return ""
        m = re.search(r"am task resize (\d+) (\d+) (\d+) (\d+) (\d+)", cmd)
        if m:
            tid, x0, y0, x1, y1 = map(int, m.groups())
            for t in self.tasks:
                if t["id"] == tid:
                    t["b"] = (x0, y0, x1, y1)
            return ""
        if re.search(r"--windowingMode 5", cmd):
            if self.fail_to:
                return "Error"
            hits = self._match_tasks(cmd)
            for t in hits:
                if t["id"] in self.fail_ids:
                    return "Error"
                t["mode"] = "freeform"
                t["vis"] = True
            return "Starting"
        if re.search(r"--windowingMode 1", cmd):
            for t in self._match_tasks(cmd):
                t["mode"] = "fullscreen"
                t["vis"] = True
            return "Starting"
        m = re.search(r"am stack move-task (\d+) (\d+)", cmd)
        if m and not self.fail_to:
            tid = int(m.group(1))
            if tid not in self.fail_ids:
                for t in self.tasks:
                    if t["id"] == tid:
                        t["mode"] = "freeform"
                        t["vis"] = True
            return ""
        m = re.search(r"am start.*-n (\S+)", cmd)
        if m:
            comp = m.group(1)
            for t in self.tasks:
                if t["comp"] == comp:
                    t["vis"] = True
            return "Starting"
        return ""


def make_task(tid, pkg, mode="fullscreen", b=(0, 0, 720, 1280), vis=True, land=False, user=0):
    return {"id": tid, "comp": f"{pkg}/.Main", "pkg": pkg, "user": user, "mode": mode, "type": "standard", "b": b, "vis": vis, "land": land}


print("2. win_run('split') với máy giả (cpapi.py + realphone/real_api.py)")
orig_sleep = time.sleep
for mname, mod in MODS:
    orig_fix = mod.win_ui_fix
    orig_keep = mod.win_keep
    orig_recreate = mod.win_recreate
    mod.win_ui_fix = lambda *a, **k: False
    mod.win_keep = lambda *a, **k: None
    time.sleep = lambda s: None

    try:
        # < 2 apps -> 409 exact message
        fp0 = FakePhone(31, tasks=[make_task(10, "com.app.a")], mod=mod)
        code, j = mod.win_run(fp0.sh, "split", sleep=lambda s: None)
        ck(f"[{mname}] < 2 app → 409 đúng câu", code == 409 and j.get("error") == "Cần mở ít nhất 2 app rồi mới chia đôi được — mở thêm app thứ hai rồi bấm lại.", (code, j))

        # 2 fullscreen apps on sdk 28, 31, 35
        for sdk in (28, 31, 35):
            fp = FakePhone(sdk, tasks=[make_task(11, "com.app.a"), make_task(12, "com.app.b")], mod=mod)
            orig_winto = mod.win_to
            to_calls = []

            def fake_winto(sh, t, mode, s_sdk, sl, back=None, _fp=fp):
                to_calls.append(t["id"])
                if _fp.fail_to:
                    return None
                for x in _fp.tasks:
                    if x["id"] == t["id"]:
                        x["mode"] = "freeform"
                        x["vis"] = True
                return dict(t, mode="freeform", vis=True)

            mod.win_to = fake_winto
            code, j = mod.win_run(fp.sh, "split", sleep=lambda s: None)
            mod.win_to = orig_winto
            resizes = [c for c in fp.log if c.startswith("am task resize ")]
            ck(f"[{mname}] sdk {sdk}: 2 app toàn màn → có input keyevent 3, 2 lần win_to (dưới trước), 2 lệnh resize đúng 2 ô",
               code == 200 and "input keyevent 3" in fp.log and to_calls == [12, 11]
               and len(resizes) == 2 and j.get("ids") == [11, 12] and "(trên)" in j.get("msg", "") and "(dưới)" in j.get("msg", ""),
               (code, j, to_calls, resizes))

        # (a) sdk 29 (Android 10 như bo máy thật): real win_to -> --task {id} + --windowingMode 5 + 2 resize đúng 2 ô của win_split
        fp29 = FakePhone(29, tasks=[make_task(19, "com.app.a"), make_task(20, "com.app.b")], mod=mod)
        exp29 = mod.win_split(mod.win_state(fp29.sh)["geo"])
        fp29.log.clear()
        code, j = mod.win_run(fp29.sh, "split", sleep=lambda s: None)
        resizes29 = [c for c in fp29.log if c.startswith("am task resize ")]
        ck(f"[{mname}] sdk 29 (Android 10): 2 app toàn màn → lệnh mở kèm --task + --windowingMode 5, đúng 2 lệnh resize vào 2 ô win_split",
           code == 200
           and any("--task 19 " in c and "--windowingMode 5" in c for c in fp29.log)
           and any("--task 20 " in c and "--windowingMode 5" in c for c in fp29.log)
           and len(resizes29) == 2
           and any(f"am task resize 19 {exp29[0][0]} {exp29[0][1]} {exp29[0][2]} {exp29[0][3]} " in c for c in resizes29)
           and any(f"am task resize 20 {exp29[1][0]} {exp29[1][1]} {exp29[1][2]} {exp29[1][3]} " in c for c in resizes29),
           (code, j, exp29, resizes29, fp29.log))

        # 2 existing freeform windows -> no home(), only resize
        fp2 = FakePhone(31, tasks=[
            make_task(21, "com.app.a", mode="freeform", b=(10, 60, 400, 500)),
            make_task(22, "com.app.b", mode="freeform", b=(20, 100, 420, 540)),
        ], mod=mod)
        code, j = mod.win_run(fp2.sh, "split", sleep=lambda s: None)
        ck(f"[{mname}] 2 cửa sổ nổi sẵn → không input keyevent 3, chỉ đổi cỡ thành 2 nửa kín màn",
           code == 200 and "input keyevent 3" not in fp2.log
           and any("am task resize 21 " in c for c in fp2.log) and any("am task resize 22 " in c for c in fp2.log),
           (code, j, fp2.log))

        # 3 freeform windows -> 3rd not resized
        fp3 = FakePhone(31, tasks=[
            make_task(31, "com.app.a", mode="freeform", b=(10, 60, 400, 500)),
            make_task(32, "com.app.b", mode="freeform", b=(20, 100, 420, 540)),
            make_task(33, "com.app.c", mode="freeform", b=(30, 140, 430, 580)),
        ], mod=mod)
        code, j = mod.win_run(fp3.sh, "split", sleep=lambda s: None)
        ck(f"[{mname}] 3 cửa sổ nổi → cửa sổ thứ 3 (id=33) không bị resize",
           code == 200 and j.get("ids") == [31, 32] and not any("am task resize 33 " in c for c in fp3.log),
           (code, j, [c for c in fp3.log if "resize" in c]))

        # win_to fails -> 409 + reboot
        fp_fail = FakePhone(31, tasks=[make_task(41, "com.app.a"), make_task(42, "com.app.b")], fail_to=True, mod=mod)
        orig_winto = mod.win_to
        mod.win_to = lambda *a, **k: None
        code, j = mod.win_run(fp_fail.sh, "split", sleep=lambda s: None)
        mod.win_to = orig_winto
        ck(f"[{mname}] đổi chế độ hỏng → 409 + reboot=True", code == 409 and j.get("reboot") is True, (code, j))

        # old-style game -> win_recreate called once for resized app
        fp_old = FakePhone(31, tasks=[
            make_task(51, "com.game.old", mode="freeform", b=(0, 60, 400, 460), land=True),
            make_task(52, "com.app.norm", mode="freeform", b=(0, 500, 400, 900)),
        ], old_ids={51}, mod=mod)
        rec_calls = []

        def fake_recreate(sh, redo, sdk, sleep, order, mode):
            rec_calls.append([t["id"] for t in redo])
            return {t["id"]: t for t in redo}

        mod.win_recreate = fake_recreate
        code, j = mod.win_run(fp_old.sh, "split", sleep=lambda s: None)
        mod.win_recreate = orig_recreate
        ck(f"[{mname}] game kiểu cũ đổi cỡ → gọi win_recreate đúng 1 lần cho app đó, re=1",
           code == 200 and rec_calls == [[51]] and j.get("re") == 1 and "1 game đã mở lại" in j.get("msg", ""),
           (code, j, rec_calls))

        # (b) Chọn cặp
        fp_dup = FakePhone(31, tasks=[
            make_task(61, "com.android.documentsui", mode="fullscreen"),
            make_task(62, "com.android.documentsui", mode="freeform", b=(10, 60, 400, 500)),
            make_task(63, "com.app.b", mode="fullscreen"),
        ], mod=mod)
        code, j = mod.win_run(fp_dup.sh, "split", sleep=lambda s: None)
        ck(f"[{mname}] chọn cặp [A toàn màn, A-trùng cửa sổ nhỏ, B toàn màn] → cặp A+B, tab trùng không bị resize",
           code == 200 and j.get("ids") == [61, 63] and not any("am task resize 62 " in c for c in fp_dup.log),
           (code, j, [c for c in fp_dup.log if "resize" in c]))

        fp_same = FakePhone(31, tasks=[
            make_task(64, "com.android.documentsui", mode="fullscreen"),
            make_task(65, "com.android.documentsui", mode="fullscreen"),
        ], mod=mod)
        code, j = mod.win_run(fp_same.sh, "split", sleep=lambda s: None)
        ck(f"[{mname}] chọn cặp [A, A-trùng] (chỉ có 2 tab cùng app) → vẫn chia 2 tab đó, 200",
           code == 200 and j.get("ids") == [64, 65], (code, j))

        fp_clone = FakePhone(31, tasks=[
            make_task(66, "com.roblox.client", mode="fullscreen", user=0),
            make_task(67, "com.roblox.client", mode="fullscreen", user=10),
        ], mod=mod)
        code, j = mod.win_run(fp_clone.sh, "split", sleep=lambda s: None)
        ck(f"[{mname}] chọn cặp [A user 0, A user 10] (bản clone) → cặp là 2 bản đó, 200",
           code == 200 and j.get("ids") == [66, 67], (code, j))

        # (c) App không chuyển được (sdk 29 và sdk 31)
        for sdk in (29, 31):
            t_top = make_task(71, "com.android.vending", mode="fullscreen")
            t_bot = make_task(72, "com.app.b", mode="fullscreen")
            fp_c1 = FakePhone(sdk, tasks=[t_top, t_bot], fail_ids={71}, mod=mod)
            code, j = mod.win_run(fp_c1.sh, "split", sleep=lambda s: None)
            exp_err = f"Chưa chia đôi được — {mod.win_name(t_top)} không thu nhỏ thành cửa sổ được. Hãy chia đôi với app khác."
            ck(f"[{mname}] sdk {sdk}: app dưới chuyển được, app trên không → 409 đúng tên app, không reboot, trả app dưới (--windowingMode 1) + am task focus app trên sau cùng",
               code == 409 and j.get("error") == exp_err and "reboot" not in j and "cửa sổ nhỏ" not in j.get("error", "")
               and any("--windowingMode 1" in c and (t_bot["comp"] in c or "--task 72 " in c) for c in fp_c1.log)
               and fp_c1.log[-1] == "am task focus 71 2>&1",
               (code, j, fp_c1.log[-8:]))

            t_top2 = make_task(81, "com.app.top", mode="fullscreen")
            t_bot2 = make_task(82, "com.app.bot", mode="fullscreen")
            fp_c2 = FakePhone(sdk, tasks=[t_top2, t_bot2], fail_ids={81, 82}, mod=mod)
            code, j = mod.win_run(fp_c2.sh, "split", sleep=lambda s: None)
            ck(f"[{mname}] sdk {sdk}: cả 2 không chuyển được + 0 tab nhỏ → 409 + reboot=True, đúng câu mini, đã thử cả 2 app",
               code == 409 and j.get("reboot") is True
               and j.get("error") == "Máy chưa bật được cửa sổ nhỏ — bấm ⚡ Khởi động lại máy 1 lần rồi thử lại."
               and any("--windowingMode 5" in c and (t_bot2["comp"] in c or "--task 82 " in c) for c in fp_c2.log)
               and any("--windowingMode 5" in c and (t_top2["comp"] in c or "--task 81 " in c) for c in fp_c2.log),
               (code, j, fp_c2.log[-10:]))

            t_top3 = make_task(91, "com.app.top", mode="fullscreen")
            t_bot3 = make_task(92, "com.app.bot", mode="fullscreen")
            t_win3 = make_task(93, "com.app.win", mode="freeform", b=(10, 60, 400, 500))
            fp_c3 = FakePhone(sdk, tasks=[t_top3, t_bot3, t_win3], fail_ids={91, 92}, mod=mod)
            code, j = mod.win_run(fp_c3.sh, "split", sleep=lambda s: None)
            exp_err3 = f"Chưa chia đôi được — {mod.win_name(t_top3)} không thu nhỏ thành cửa sổ được. Hãy chia đôi với app khác."
            ck(f"[{mname}] sdk {sdk}: cả 2 không chuyển được + máy đang có 1 tab nhỏ → 409 tên app trên, không reboot",
               code == 409 and j.get("error") == exp_err3 and "reboot" not in j and "cửa sổ nhỏ" not in j.get("error", ""),
               (code, j))
        # (c2) Lần bấm ĐẦU trên máy chưa bật cài đặt cửa sổ (bo máy thật Android 10): 1 app chưa thu nhỏ được → báo KHỞI ĐỘNG LẠI (không đổ cho app), vẫn trả màn
        t_top4 = make_task(95, "com.game.top", mode="fullscreen")
        t_bot4 = make_task(96, "com.app.bot", mode="fullscreen")
        fp_c4 = FakePhone(29, tasks=[t_top4, t_bot4], fail_ids={95}, free=False, mod=mod)
        code, j = mod.win_run(fp_c4.sh, "split", sleep=lambda s: None)
        ck(f"[{mname}] sdk 29, máy VỪA được bật cài đặt cửa sổ ở lần bấm này: 1 app chưa thu nhỏ được → 409 + reboot=True (câu của mini), vẫn trả app dưới về toàn màn + am task focus app trên",
           code == 409 and j.get("reboot") is True
           and j.get("error") == "Máy chưa bật được cửa sổ nhỏ — bấm ⚡ Khởi động lại máy 1 lần rồi thử lại."
           and any("settings put global enable_freeform_support 1" in c for c in fp_c4.log)
           and any("--windowingMode 1" in c and (t_bot4["comp"] in c or "--task 96 " in c) for c in fp_c4.log)
           and fp_c4.log[-1] == "am task focus 95 2>&1",
           (code, j, fp_c4.log[-8:]))
    finally:
        mod.win_ui_fix = orig_fix
        mod.win_keep = orig_keep
        mod.win_recreate = orig_recreate
        time.sleep = orig_sleep


print("3. Handler, cb-gen, giống hệt giữa cpapi.py & real_api.py, và không sửa mini / tile / full so với origin/main")
src_now = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read().replace("\r\n", "\n")
src_real = open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8").read().replace("\r\n", "\n")
ck('[cpapi.py] chỗ nhận lệnh nhận "split"', '"mini", "split", "tile"' in src_now)
ck("[cpapi.py] cb-gen >= 2026122305 (28/12 #100: 2026122801)", int((re.search(r"# cb-gen: (\d+)", src_now) or [0, 0])[1]) >= 2026122305)
ck('[realphone/real_api.py] chỗ nhận lệnh nhận "split"', '"mini", "split", "tile"' in src_real)
ck("[realphone/real_api.py] cb-gen >= 2026122302 (28/12 #100: 2026122801)", int((re.search(r"# cb-gen: (\d+)", src_real) or [0, 0])[1]) >= 2026122302)


def extract_branch(src, start_pat, end_pat):
    i = src.index(start_pat)
    j = src.index(end_pat, i)
    return src[i:j]


def tile_end(src):
    return '    if do == "split":' if '    if do == "split":' in src else '    if do == "full":'


# (d) Giống hệt từng ký tự giữa 2 tệp + bỏ câu « cửa sổ tự do » ở real_api.py, giữ nguyên ở cpapi.py
ck("win_split giống hệt từng ký tự giữa cpapi.py và real_api.py",
   extract_branch(src_now, "def win_split(", "\nWIN_STEP =")
   == extract_branch(src_real, "def win_split(", "\nWIN_STEP ="))
ck("nhánh split giống hệt từng ký tự giữa cpapi.py và real_api.py",
   extract_branch(src_now, '    if do == "split":', '    if do == "full":')
   == extract_branch(src_real, '    if do == "split":', '    if do == "full":'))
ck("nhánh mini giống hệt từng ký tự giữa cpapi.py và real_api.py",
   extract_branch(src_now, '    if do == "mini":', '    if do == "tile":')
   == extract_branch(src_real, '    if do == "mini":', '    if do == "tile":'))
ck("nhánh tile giống hệt từng ký tự giữa cpapi.py và real_api.py",
   extract_branch(src_now, '    if do == "tile":', tile_end(src_now))
   == extract_branch(src_real, '    if do == "tile":', tile_end(src_real)))
ck("nhánh full giống hệt từng ký tự giữa cpapi.py và real_api.py",
   extract_branch(src_now, '    if do == "full":', '    if do in ("grow", "shrink"):')
   == extract_branch(src_real, '    if do == "full":', '    if do in ("grow", "shrink"):'))
ck("realphone/real_api.py không còn câu « cửa sổ tự do »", "cửa sổ tự do" not in src_real)
ck("cpapi.py vẫn giữ nguyên 2 dòng đổi câu cửa sổ tự do",
   'if p.get("real_device") and code == 409 and do != "list" and "cửa sổ nhỏ" in str(j.get("error") or ""):' in src_now
   and "cửa sổ tự do" in src_now)

# (e) So với origin/main (bền trên CI nông và sau khi gộp)
for rel, cur in (("cpapi.py", src_now), ("realphone/real_api.py", src_real)):
    try:
        src_main = subprocess.check_output(
            ["git", "-C", ROOT, "show", f"origin/main:{rel}"], stderr=subprocess.DEVNULL
        ).decode("utf-8").replace("\r\n", "\n")
    except (subprocess.CalledProcessError, OSError):
        print(f"  - bỏ qua so với origin/main ({rel})", flush=True)
        continue
    ck(f"[{rel}] nhánh mini không đổi 1 ký tự so với origin/main",
       extract_branch(cur, '    if do == "mini":', '    if do == "tile":')
       == extract_branch(src_main, '    if do == "mini":', '    if do == "tile":'))
    ck(f"[{rel}] nhánh tile không đổi 1 ký tự so với origin/main",
       extract_branch(cur, '    if do == "tile":', tile_end(cur))
       == extract_branch(src_main, '    if do == "tile":', tile_end(src_main)))
    ck(f"[{rel}] nhánh full không đổi 1 ký tự so với origin/main",
       extract_branch(cur, '    if do == "full":', '    if do in ("grow", "shrink"):')
       == extract_branch(src_main, '    if do == "full":', '    if do in ("grow", "shrink"):'))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
