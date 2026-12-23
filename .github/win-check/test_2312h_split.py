# -*- coding: utf-8 -*-
"""23/12h (#14) · ◫ Chia đôi màn hình — kiểm nhanh máy chủ (cpapi.win_split + win_run('split') + handler + so chuỗi giữ nguyên nhánh cũ).
   Chạy:  python .github/win-check/test_2312h_split.py"""
import importlib.util
import os
import re
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
home = tempfile.mkdtemp(prefix="cpapi_split_")
open(os.path.join(home, "cloudphone.conf"), "w").write(
    "SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\n"
)
os.environ["HOME"] = home
os.environ["USERPROFILE"] = home

spec = importlib.util.spec_from_file_location("cpapi_sp", os.path.join(ROOT, "cpapi.py"))
cp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cp)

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
g_port = geo(720, 1280)
a_port = cp.win_area(g_port)
c1, c2 = cp.win_split(g_port)
ck("720×1280@320 (2 app thường): phủ kín win_area, không đè, không hở",
   inside(a_port, c1) and inside(a_port, c2) and cp._ovl(c1, c2) == 0
   and cp._area(c1) + cp._area(c2) == cp._area(a_port) and c1[3] == c2[1], (a_port, c1, c2))

g_land = geo(1280, 720)
a_land = cp.win_area(g_land)
l1, l2 = cp.win_split(g_land)
ck("1280×720@320 (2 app thường): chia trái / phải, phủ kín, không đè, không hở",
   inside(a_land, l1) and inside(a_land, l2) and cp._ovl(l1, l2) == 0
   and cp._area(l1) + cp._area(l2) == cp._area(a_land) and l1[2] == l2[0], (a_land, l1, l2))

fl1, fl2 = cp.win_split(g_port, ("land", ""))
exp_fl1 = cp.win_shape(g_port, (a_port[0], a_port[1], a_port[2], a_port[1] + (a_port[3] - a_port[1]) // 2), "land")
ck("app 1 ép ngang ('land'): ô 1 đúng 16:9 đủ bề ngang, ô 2 = hết phần còn lại",
   fl1 == exp_fl1 and fl1[2] - fl1[0] == 720 and fl2 == (a_port[0], fl1[3], a_port[2], a_port[3])
   and cp._ovl(fl1, fl2) == 0 and cp._area(fl1) + cp._area(fl2) == cp._area(a_port), (fl1, fl2, exp_fl1))

rl1, rl2 = cp.win_split(g_port, ("", "land"))
ck("chỉ app 2 ép ngang ('land'): ô 2 neo sát đáy, ô 1 = toàn bộ phần còn lại",
   rl2[3] == a_port[3] and rl1 == (a_port[0], a_port[1], a_port[2], rl2[1])
   and cp._ovl(rl1, rl2) == 0 and cp._area(rl1) + cp._area(rl2) == cp._area(a_port), (rl1, rl2))

bb1, bb2 = cp.win_split(g_port, ("land", "land"))
ck("cả 2 app đều ép hướng ('land', 'land'): trong win_area, không đè nhau",
   inside(a_port, bb1) and inside(a_port, bb2) and cp._ovl(bb1, bb2) == 0, (bb1, bb2))

g_tiny = geo(500, 700, nav=60, top=40, cap=50, mn=440)
a_tiny = cp.win_area(g_tiny)
t1, t2 = cp.win_split(g_tiny)
ck("màn nhỏ hơn 2×min: vẫn trong win_area, không âm, neo 2 đầu",
   inside(a_tiny, t1) and inside(a_tiny, t2) and t1[1] == a_tiny[1] and t2[3] == a_tiny[3], (a_tiny, t1, t2))

g_odd = geo(721, 1281)
a_odd = cp.win_area(g_odd)
o1, o2 = cp.win_split(g_odd)
ck("số lẻ (721×1281): không hở 1 px, phủ kín win_area",
   o1[3] == o2[1] and cp._area(o1) + cp._area(o2) == cp._area(a_odd), (a_odd, o1, o2))


class FakePhone:
    """Giả lập tối giản đủ lệnh shell mà cpapi.win_run('split') gọi (sdk 28 / 31 / 35)."""

    def __init__(self, sdk=31, w=720, h=1280, tasks=None, fail_to=False, old_ids=None):
        self.sdk = sdk
        self.w, self.h = w, h
        self.tasks = list(tasks or [])
        self.fail_to = fail_to
        self.old_ids = set(old_ids or [])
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

    def sh(self, cmd, timeout=30):
        self.log.append(cmd)
        if cmd == cp.WIN_STATE_SH:
            return "\n".join([
                str(self.sdk),
                "#S",
                self._fmt_tasks(),
                "#D",
                f"  mDisplayId=0 cur={self.w}x{self.h} app={self.w}x{self.h - 96}",
                "#W",
                "Physical density: 320",
                "#F",
                "1",
                "#R",
                "0" if self.sdk >= cp.WIN_SCM_SDK else "1",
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
        m = re.search(r"--windowingMode 5", cmd)
        if m:
            if self.fail_to:
                return "Error"
            mt = re.search(r"--task (\d+)", cmd)
            if mt:
                tid = int(mt.group(1))
                for t in self.tasks:
                    if t["id"] == tid:
                        t["mode"] = "freeform"
                        t["vis"] = True
            else:
                for t in self.tasks:
                    if t["comp"] in cmd:
                        t["mode"] = "freeform"
                        t["vis"] = True
            return "Starting"
        m = re.search(r"am stack move-task (\d+) (\d+)", cmd)
        if m and not self.fail_to:
            tid = int(m.group(1))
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


def make_task(tid, pkg, mode="fullscreen", b=(0, 0, 720, 1280), vis=True, land=False):
    return {"id": tid, "comp": f"{pkg}/.Main", "pkg": pkg, "user": 0, "mode": mode, "type": "standard", "b": b, "vis": vis, "land": land}


print("2. win_run('split') với máy giả")
orig_fix = cp.win_ui_fix
orig_keep = cp.win_keep
orig_recreate = cp.win_recreate
cp.win_ui_fix = lambda *a, **k: False
cp.win_keep = lambda *a, **k: None

try:
    # < 2 apps -> 409 exact message
    fp0 = FakePhone(31, tasks=[make_task(10, "com.app.a")])
    code, j = cp.win_run(fp0.sh, "split", sleep=lambda s: None)
    ck("< 2 app → 409 đúng câu", code == 409 and j.get("error") == "Cần mở ít nhất 2 app rồi mới chia đôi được — mở thêm app thứ hai rồi bấm lại.", (code, j))

    # 2 fullscreen apps on sdk 28, 31, 35
    for sdk in (28, 31, 35):
        fp = FakePhone(sdk, tasks=[make_task(11, "com.app.a"), make_task(12, "com.app.b")])
        orig_winto = cp.win_to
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

        cp.win_to = fake_winto
        code, j = cp.win_run(fp.sh, "split", sleep=lambda s: None)
        cp.win_to = orig_winto
        resizes = [c for c in fp.log if c.startswith("am task resize ")]
        ck(f"sdk {sdk}: 2 app toàn màn → có input keyevent 3, 2 lần win_to (dưới trước), 2 lệnh resize đúng 2 ô",
           code == 200 and "input keyevent 3" in fp.log and to_calls == [12, 11]
           and len(resizes) == 2 and j.get("ids") == [11, 12] and "(trên)" in j.get("msg", "") and "(dưới)" in j.get("msg", ""),
           (code, j, to_calls, resizes))

    # 2 existing freeform windows -> no home(), only resize
    fp2 = FakePhone(31, tasks=[
        make_task(21, "com.app.a", mode="freeform", b=(10, 60, 400, 500)),
        make_task(22, "com.app.b", mode="freeform", b=(20, 100, 420, 540)),
    ])
    code, j = cp.win_run(fp2.sh, "split", sleep=lambda s: None)
    ck("2 cửa sổ nổi sẵn → không input keyevent 3, chỉ đổi cỡ thành 2 nửa kín màn",
       code == 200 and "input keyevent 3" not in fp2.log
       and any("am task resize 21 " in c for c in fp2.log) and any("am task resize 22 " in c for c in fp2.log),
       (code, j, fp2.log))

    # 3 freeform windows -> 3rd not resized
    fp3 = FakePhone(31, tasks=[
        make_task(31, "com.app.a", mode="freeform", b=(10, 60, 400, 500)),
        make_task(32, "com.app.b", mode="freeform", b=(20, 100, 420, 540)),
        make_task(33, "com.app.c", mode="freeform", b=(30, 140, 430, 580)),
    ])
    code, j = cp.win_run(fp3.sh, "split", sleep=lambda s: None)
    ck("3 cửa sổ nổi → cửa sổ thứ 3 (id=33) không bị resize",
       code == 200 and j.get("ids") == [31, 32] and not any("am task resize 33 " in c for c in fp3.log),
       (code, j, [c for c in fp3.log if "resize" in c]))

    # win_to fails -> 409 + reboot
    fp_fail = FakePhone(31, tasks=[make_task(41, "com.app.a"), make_task(42, "com.app.b")], fail_to=True)
    orig_winto = cp.win_to
    cp.win_to = lambda *a, **k: None
    code, j = cp.win_run(fp_fail.sh, "split", sleep=lambda s: None)
    cp.win_to = orig_winto
    ck("đổi chế độ hỏng → 409 + reboot=True", code == 409 and j.get("reboot") is True, (code, j))

    # old-style game -> win_recreate called once for resized app
    fp_old = FakePhone(31, tasks=[
        make_task(51, "com.game.old", mode="freeform", b=(0, 60, 400, 460), land=True),
        make_task(52, "com.app.norm", mode="freeform", b=(0, 500, 400, 900)),
    ], old_ids={51})
    rec_calls = []

    def fake_recreate(sh, redo, sdk, sleep, order, mode):
        rec_calls.append([t["id"] for t in redo])
        return {t["id"]: t for t in redo}

    cp.win_recreate = fake_recreate
    code, j = cp.win_run(fp_old.sh, "split", sleep=lambda s: None)
    ck("game kiểu cũ đổi cỡ → gọi win_recreate đúng 1 lần cho app đó, re=1",
       code == 200 and rec_calls == [[51]] and j.get("re") == 1 and "1 game đã mở lại" in j.get("msg", ""),
       (code, j, rec_calls))
finally:
    cp.win_ui_fix = orig_fix
    cp.win_keep = orig_keep
    cp.win_recreate = orig_recreate


print("3. Handler, cb-gen 2026122305, và không sửa mini / tile / full so với origin/main")
src_now = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read().replace("\r\n", "\n")
ck('chỗ nhận lệnh nhận "split"', '"mini", "split", "tile"' in src_now)
ck("cb-gen = 2026122305", "# cb-gen: 2026122305" in src_now)

src_main = subprocess.check_output(["git", "-C", ROOT, "show", "origin/main:cpapi.py"]).decode("utf-8").replace("\r\n", "\n")


def extract_branch(src, start_pat, end_pat):
    i = src.index(start_pat)
    j = src.index(end_pat, i)
    return src[i:j]


ck("nhánh mini không đổi 1 ký tự so với origin/main",
   extract_branch(src_now, '    if do == "mini":', '    if do == "tile":')
   == extract_branch(src_main, '    if do == "mini":', '    if do == "tile":'))
ck("nhánh tile không đổi 1 ký tự so với origin/main",
   extract_branch(src_now, '    if do == "tile":', '    if do == "split":')
   == extract_branch(src_main, '    if do == "tile":', '    if do == "full":'))
ck("nhánh full không đổi 1 ký tự so với origin/main",
   extract_branch(src_now, '    if do == "full":', '    if do in ("grow", "shrink"):')
   == extract_branch(src_main, '    if do == "full":', '    if do in ("grow", "shrink"):'))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
