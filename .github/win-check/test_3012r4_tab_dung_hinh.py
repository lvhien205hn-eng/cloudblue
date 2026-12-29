# -*- coding: utf-8 -*-
"""30/12r4 · #133 (chỉ máy thật, KHÔNG đụng Cloud Phone) — 🗗 mở 3 tab cùng 1 game thì 1 tab đứng hình.
Gốc: Android 10 chỉ cho app TRÊN CÙNG của mỗi ngăn (stack) chạy; máy bận thì cách thu nhỏ dự phòng dời tab vào ngăn của tab nhỏ có sẵn → 2 tab chung ngăn, thay nhau PAUSED.
Kiểm (không cần điện thoại — lệnh chạy thật bằng sh của máy này, `am` / `getprop` / `dumpsys`… GIẢ giữ danh sách ngăn trong 1 tệp tạm, in đúng dạng của S9+ Android 10):
  1. hàm thuần win_tach_plan: dữ liệu thật của S9+, tab nào phải dời, đưa lên lại đúng thứ tự, khi nào không đụng
  2. lệnh tách chạy thật: 3 tab chung 1 ngăn → mỗi tab 1 ngăn, đúng khung, đúng thứ tự, Cài đặt được đóng · máy chậm · không mở được Cài đặt → không dời gì
  3. win_run mini / tile trên máy giả Android 10 mà lệnh thu nhỏ thường KHÔNG ăn (máy bận): 3 tab đều chạy
  4. win_tach / real_win_heal: 1 lệnh đọc khi không có gì, chữa, nghỉ 1 giờ khi chưa xong, tắt bằng REAL_WIN_TACH=0
  5. vòng canh app: tự hết hạn, tắt vòng cũ, mất đầu nghe thì dừng, hết hạn mở lượt mới ngay
  6. tải tệp .apk: tệp « ….part » được cài bằng tên .apk, tệp gốc còn nguyên, thư mục tạm sạch
  7. nguồn: bản 30/12r4, lớp bảo vệ, cpapi.py của Cloud Phone không đổi
Chạy: python .github/win-check/test_3012r4_tab_dung_hinh.py"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile, threading, time, types

sys.dont_write_bytecode = True
CD = "com.android.settings"
G = "game.online.app"


class May:
    """Điện thoại Android 10 giả: ks = các ngăn từ TRÊN xuống, mỗi ngăn {id, mode, type, t: [tab từ DƯỚI lên]}; trạng thái nằm trong 1 tệp JSON để `am` giả
       (tiến trình khác, gọi từ sh) và bài kiểm cùng dùng."""
    def __init__(s, f): s.f = f; s.j = json.load(open(f, encoding="utf-8"))
    def luu(s): json.dump(s.j, open(s.f, "w", encoding="utf-8"))
    def tim(s, tid): return next(((k, t) for k in s.j["ks"] for t in k["t"] if t["id"] == tid), (None, None))
    def don(s): s.j["ks"] = [k for k in s.j["ks"] if k["t"]]
    def moi(s, mode, t, typ="standard"):
        s.j["sid"] += 1; s.j["ks"].insert(0, {"id": s.j["sid"], "mode": mode, "type": typ, "t": [t]}); return s.j["sid"]
    def len_tren(s, k): s.j["ks"].remove(k); s.j["ks"].insert(0, k)
    def chay(s): return {k["t"][-1]["id"] for k in s.j["ks"]}                       # Android 10: chỉ tab trên cùng của mỗi ngăn RESUMED

    def danh_sach(s):
        o = []
        for k in s.j["ks"]:
            if any(t.get("tre") for t in k["t"]): continue                           # Cài đặt đang mở dở (máy chậm) → chưa có trong danh sách
            o += [f"Stack id={k['id']} bounds=[0,0][1080,2220] displayId=0 userId=0",
                  " configuration={1.1 ?mcc?mnc [vi_VN] ldltr sw411dp w411dp h773dp 420dpi nrml long hdr port -touch -keyb/v/h -nav/h winConfig={ mBounds=Rect(0, 0 - 1080, 2220) "
                  f"mAppBounds=Rect(0, 0 - 1080, 2094) mWindowingMode={k['mode']} mDisplayWindowingMode=fullscreen mActivityType={k['type']} mAlwaysOnTop=on mRotation=ROTATION_0}} s.1}}"]
            o += [f"  taskId={t['id']}: {t['comp']} bounds=[{t['b'][0]},{t['b'][1]}][{t['b'][2]},{t['b'][3]}] userId={t['user']} visible=true topActivity=ComponentInfo{{{t['comp']}}}"
                  for t in k["t"]] + [""]
        return "\n".join(o)

    def am(s, a):
        j = s.j; j["log"].append(" ".join(a)); o = ""
        if a[:2] == ["stack", "list"]:
            for k in j["ks"]:
                for t in k["t"]: t["tre"] = max(0, t.get("tre", 0) - 1)
            o = s.danh_sach()
        elif a[:2] == ["stack", "move-task"]:
            k0, t = s.tim(int(a[2])); k = next((x for x in j["ks"] if x["id"] == int(a[3])), None)
            if t is None or k is None: o = "Error: no such stack"
            else: k0["t"].remove(t); k["t"].append(t); s.don(); s.len_tren(k)
        elif a[:2] == ["task", "focus"]:
            k, t = s.tim(int(a[2]))
            if t: k["t"].remove(t); k["t"].append(t); s.len_tren(k); o = f"Setting focus to task {a[2]}"
        elif a[:2] == ["task", "resize"]:
            k, t = s.tim(int(a[2]))
            if t: t["b"] = [int(x) for x in a[3:7]]
        elif a[0] == "force-stop":
            for k in j["ks"]: k["t"] = [t for t in k["t"] if not t["comp"].startswith(a[-1] + "/")]
            s.don()
        elif a[0] == "start" and "android.settings.SETTINGS" in a:
            if not j["cd_hong"]:
                j["tid"] += 1
                s.moi("freeform" if "5" in a else "fullscreen", {"id": j["tid"], "comp": f"{CD}/{CD}.homepage.SettingsHomepageActivity", "user": 0, "b": [100, 100, 900, 900], "tre": j["cham"]})
        elif a[0] == "start":
            tid = int(a[a.index("--task") + 1]) if "--task" in a else None
            comp = a[a.index("-n") + 1]; user = int(a[a.index("--user") + 1]) if "--user" in a else 0
            k, t = s.tim(tid) if tid else next(((k, t) for k in j["ks"] for t in k["t"] if t["comp"] == comp and t["user"] == user), (None, None))
            md = {"5": "freeform", "1": "fullscreen"}[a[a.index("--windowingMode") + 1]]
            if t:
                if k["mode"] == md or j["ban"]: k["t"].remove(t); k["t"].append(t); s.len_tren(k)     # máy bận: lệnh chỉ đưa tab lên, KHÔNG đổi chế độ
                else: k["t"].remove(t); s.don(); s.moi(md, t)                                         # Android 10 tự tạo ngăn mới cho cửa sổ nổi
            o = "Starting: Intent"
        s.luu(); return o


if len(sys.argv) > 3 and sys.argv[1] == "--gia":                                     # vai `am` / `input` giả, gọi từ sh
    m = May(sys.argv[2])
    if sys.argv[3] == "am": print(m.am(sys.argv[4:]))
    elif sys.argv[3:] [:3] == ["input", "keyevent", "3"]:
        m.j["log"].append("HOME"); h = next(k for k in m.j["ks"] if k["type"] == "home"); m.len_tren(h); m.luu()
    sys.exit(0)

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")]
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ĐẠT:", name, flush=True)
    else: print("  LỖI:", name, "→", str(extra)[:1500], flush=True)


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def rd(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f: return f.read()


def tim_sh():
    for c in (r"C:\Program Files\Git\usr\bin\sh.exe", r"C:\Program Files\Git\bin\sh.exe", shutil.which("sh"), "/bin/sh"):
        if c and os.path.isfile(c): return c


import realtools as RT
SH = tim_sh(); TMP = tempfile.mkdtemp(prefix="cb_3012r4_"); BIN = os.path.join(TMP, "bin"); os.makedirs(BIN)
px = lambda p: p.replace("\\", "/")


def viet(ten, body):
    with open(os.path.join(BIN, ten), "w", encoding="utf-8", newline="\n") as f: f.write("#!/bin/sh\n" + body + "\n")
    os.chmod(os.path.join(BIN, ten), 0o755)


for t in ("am", "input"): viet(t, f'exec "{px(sys.executable)}" -X utf8 "{px(os.path.abspath(__file__))}" --gia "$MAY_JSON" {t} "$@"')
viet("getprop", 'case "$1" in ro.build.version.sdk) echo "${MAY_SDK:-29}" ;; esac')
viet("dumpsys", 'case "$*" in "window displays") echo "  Display: mDisplayId=0"; echo "    init=1080x2220 420dpi cur=1080x2220 app=1080x2094 rng=1080x1000-2220x2000" ;; esac')
viet("wm", 'case "$1" in density) echo "Physical density: 420" ;; size) echo "Physical size: 1080x2220" ;; esac')
viet("settings", 'case "$*" in "get global enable_freeform_support"|"get global force_resizable_activities") echo 1 ;; get*) echo null ;; esac')
viet("cmd", "exit 0"); viet("sleep", "exit 0")
N = [0]


def may(ks, **kw):
    """Máy giả mới. ks: danh sách ngăn từ trên xuống: (chế độ, [(tab, người dùng)… từ dưới lên]) — luôn có màn chính ở đáy."""
    N[0] += 1; f = os.path.join(TMP, f"may{N[0]}.json"); j = dict({"ks": [], "sid": 100, "tid": 900, "log": [], "cham": 0, "cd_hong": False, "ban": False}, **kw)
    for n, (md, ts) in enumerate(ks):
        j["ks"].append({"id": 50 + n, "mode": md, "type": "standard", "t": [{"id": i, "comp": f"{G}/{G}.Main", "user": u, "b": [0, 63 + 100 * n, 1080, 740 + 100 * n]} for i, u in ts]})
    j["ks"].append({"id": 0, "mode": "fullscreen", "type": "home", "t": [{"id": 1, "comp": "vn.cloudblue.launcher/.Home", "user": 0, "b": [0, 0, 1080, 2220]}]})
    json.dump(j, open(f, "w", encoding="utf-8")); return f


LENH = []
def sh_may(f, sdk="29"):
    env = dict(os.environ, MAY_JSON=px(f), MAY_SDK=sdk)
    env["PATH"] = BIN + os.pathsep + os.path.dirname(SH) + os.pathsep + env.get("PATH", "")
    def sh(cmd, timeout=30):
        LENH.append(cmd)
        pre = f'PATH="$(cd "{px(BIN)}" && pwd):$PATH"; '                             # Git Bash: bảo đảm lệnh giả đứng trước lệnh thật
        r = subprocess.run([SH, "-c", pre + cmd], capture_output=True, timeout=90, env=env, stdin=subprocess.DEVNULL)
        return (r.stdout + r.stderr).decode("utf-8", "replace")
    return sh


ngan = lambda f: [[t["id"] for t in k["t"]] for k in May(f).j["ks"] if k["type"] == "standard"]
nhat_ky = lambda f: May(f).j["log"]
khung = lambda f: {t["id"]: t["b"] for k in May(f).j["ks"] for t in k["t"]}

print("1. win_tach_plan (hàm thuần)")
THAT = """Stack id=104 bounds=[0,0][1080,2220] displayId=0 userId=0
 configuration={1.1 ?mcc?mnc [vi_VN] ldltr sw411dp winConfig={ mBounds=Rect(0, 0 - 1080, 2220) mAppBounds=Rect(0, 0 - 1080, 2094) mWindowingMode=freeform mDisplayWindowingMode=fullscreen mActivityType=standard mAlwaysOnTop=on mRotation=ROTATION_0} s.4360 desktop/d}
  taskId=109: a.b.c/a.b.c.MainActivity bounds=[0,63][1080,740] userId=0 visible=true topActivity=ComponentInfo{a.b.c/a.b.c.MainActivity}
  taskId=2100001: a.b.c/a.b.c.MainActivity bounds=[0,1417][1080,2094] userId=21 visible=true topActivity=ComponentInfo{a.b.c/a.b.c.MainActivity}

Stack id=106 bounds=[0,0][1080,2220] displayId=0 userId=0
 configuration={1.1 winConfig={ mBounds=Rect(0, 0 - 1080, 2220) mWindowingMode=freeform mDisplayWindowingMode=fullscreen mActivityType=standard mAlwaysOnTop=on mRotation=ROTATION_0} s.4360}
  taskId=2000001: a.b.c/a.b.c.MainActivity bounds=[0,740][1080,1417] userId=20 visible=true topActivity=ComponentInfo{a.b.c/a.b.c.MainActivity}

Stack id=0 bounds=[0,0][1080,2220] displayId=0 userId=0
 configuration={1.1 winConfig={ mWindowingMode=fullscreen mDisplayWindowingMode=fullscreen mActivityType=home mAlwaysOnTop=undefined mRotation=ROTATION_0} s.4360}
  taskId=2: vn.cloudblue.launcher/vn.cloudblue.launcher.Home bounds=[0,0][1080,2220] userId=0 visible=true
"""
ck("dữ liệu thật S9+: 2 tab chung ngăn → dời tab trên, giữ tab dưới, thứ tự đã đúng", RT.win_tach_plan(THAT) == ([2100001], []), RT.win_tach_plan(THAT))
ck("đọc được cả khi adb in CRLF", RT.win_tach_plan(THAT.replace("\n", "\r\n")) == ([2100001], []))
ch = lambda *ks, **kw: RT.win_tach_plan(May(may(list(ks))).danh_sach(), **kw)
F = "freeform"
ck("mỗi tab 1 ngăn → không có gì phải làm", ch((F, [(11, 0)]), (F, [(12, 20)]), (F, [(13, 21)])) == ([], []))
ck("3 tab chung 1 ngăn → dời 2 tab từ dưới lên", ch((F, [(11, 0), (12, 20), (13, 21)])) == ([12, 13], []))
ck("ngăn chung nằm DƯỚI tab khách đang dùng → dời xong đưa tab đó lên lại", ch((F, [(13, 21)]), (F, [(11, 0), (12, 20)])) == ([12], [13]), ch((F, [(13, 21)]), (F, [(11, 0), (12, 20)])))
ck("2 cặp chung ngăn → trả đúng thứ tự trên dưới cũ", ch((F, [(13, 0), (14, 0)]), (F, [(11, 0), (12, 0)])) == ([12, 14], [13, 14]), ch((F, [(13, 0), (14, 0)]), (F, [(11, 0), (12, 0)])))
ck("app toàn màn đang trên cùng → không đụng (không kéo cửa sổ lên đè)", ch(("fullscreen", [(10, 0)]), (F, [(11, 0), (12, 20)])) == ([], []))
ck("… nhưng force=True (kiểm lại) thì vẫn thấy", ch(("fullscreen", [(10, 0)]), (F, [(11, 0), (12, 20)]), force=True)[0] == [12])
ck("2 app toàn màn chung ngăn là chuyện thường của Android → không đụng", ch(("fullscreen", [(10, 0), (11, 0)])) == ([], []))
m0 = May(may([(F, [(11, 0), (12, 20)])])); m0.j["ks"][0]["t"][1]["comp"] = CD + "/.Main"
ck("Cài đặt chung ngăn với 1 app → không dời (nó là đồ nghề, đóng là hết chung)", RT.win_tach_plan(m0.danh_sach()) == ([], []))
ck("chữ rỗng / lỗi → không làm gì", RT.win_tach_plan("") == ([], []) and RT.win_tach_plan("error: closed") == ([], []) and RT.win_tach_plan(None) == ([], []))
c = RT.win_tach_cmd([7, "8"], [9])
ck("lệnh gửi máy: chỉ số tab, không còn chỗ trống @…@, ngắn", "for t in 7 8;" in c and "for t in 9;" in c and "@" not in c and len(c) < 1500, len(c))
try: RT.win_tach_cmd(["1; reboot"]); ck("từ chối thứ không phải số tab", False)
except ValueError: ck("từ chối thứ không phải số tab", True)

print("2. Lệnh tách chạy thật bằng sh")
f = may([(F, [(11, 0), (12, 20), (13, 21)])]); b0 = khung(f); r = RT.win_tach(sh_may(f)); m = May(f)
ck("3 tab chung ngăn → mỗi tab 1 ngăn, cả 3 cùng chạy", r and r["ok"] and r["ids"] == [12, 13] and ngan(f) == [[13], [12], [11]] and {11, 12, 13} <= m.chay(), (r, ngan(f)))
ck("… đúng khung cũ, Cài đặt đã đóng, không khởi động lại app nào", all(khung(f)[i] == b0[i] for i in (11, 12, 13)) and not any(CD in t["comp"] for k in m.j["ks"] for t in k["t"])
   and not any(G in x and ("force-stop" in x or "start" in x) for x in m.j["log"]), m.j["log"])
f = may([(F, [(13, 21)]), (F, [(11, 0), (12, 20)])]); r = RT.win_tach(sh_may(f))
ck("tab khách đang dùng nằm ngăn riêng → vẫn trên cùng sau khi tách", r and r["ok"] and ngan(f) == [[13], [12], [11]], (r, ngan(f)))
f = may([(F, [(11, 0), (12, 20)])], cham=4); r = RT.win_tach(sh_may(f))
ck("máy chậm: Cài đặt hiện muộn → chờ tới khi có ngăn rồi mới dời", r and r["ok"] and ngan(f) == [[12], [11]], (r, ngan(f), nhat_ky(f)))
f = may([(F, [(11, 0), (12, 20)])]); LENH.clear(); q = sh_may(f, "31"); ck("Android khác 10 → None, chỉ 1 lệnh đọc", RT.win_tach(q) is None and len(LENH) == 1, LENH)
f = may([(F, [(11, 0)]), (F, [(12, 20)])]); LENH.clear(); ck("không có tab chung ngăn → None, chỉ 1 lệnh đọc", RT.win_tach(sh_may(f)) is None and len(LENH) == 1)
s0 = RT.WIN_TACH_SH; RT.WIN_TACH_SH = s0.replace("%s)+12", "%s)+1")
f = may([(F, [(11, 0), (12, 20)])], cd_hong=True); r = RT.win_tach(sh_may(f)); RT.WIN_TACH_SH = s0
ck("không mở được Cài đặt → không dời gì, báo chưa xong", r and not r["ok"] and r["ids"] == [] and ngan(f) == [[11, 12]], (r, ngan(f)))

print("3. win_run trên máy thật Android 10")
home = tempfile.mkdtemp(prefix="cb_3012r4_h_"); os.makedirs(os.path.join(home, "logs"), exist_ok=True)
with open(os.path.join(home, "cloudphone.conf"), "w") as fh: fh.write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\nEMU=none\n")
_env = {k: os.environ.get(k) for k in ("HOME", "CB_HOME", "USERPROFILE")}
os.environ.update(HOME=home, CB_HOME=home, USERPROFILE=home)
A = load("real_api_3012r4", "realphone/real_api.py")
for k, v in _env.items():
    if v is None: os.environ.pop(k, None)
    else: os.environ[k] = v
A.time = types.SimpleNamespace(**{k: getattr(time, k) for k in dir(time) if not k.startswith("_")}); A.time.sleep = lambda s: None
nhanh = dict(sleep=lambda s: None)


def ba_tab(ban):
    """Khách mở game → thu nhỏ, 3 lần (bản chính, clone 1, clone 2). Trả (tệp máy, kết quả từng lần)."""
    f = may([], ban=ban); sh = sh_may(f); kq = []
    for n, u in enumerate((0, 20, 21)):
        m = May(f); m.moi("fullscreen", {"id": 11 + n, "comp": f"{G}/{G}.Main", "user": u, "b": [0, 0, 1080, 2220]}); m.luu()
        kq.append(A.win_run(sh, "mini", **nhanh))
    return f, sh, kq


f, sh, kq = ba_tab(False); m = May(f)
ck("máy rảnh: 3 lần thu nhỏ → 3 ngăn riêng, không cần mở Cài đặt", [x[0] for x in kq] == [200] * 3 and sorted(map(len, ngan(f))) == [1, 1, 1] and not any("SETTINGS" in x for x in m.j["log"]), (kq, ngan(f)))
f, sh, kq = ba_tab(True); m = May(f)
ck("máy bận (lệnh thu nhỏ thường không ăn): 3 tab vẫn mỗi tab 1 ngăn", [x[0] for x in kq] == [200] * 3 and sorted(map(len, ngan(f))) == [1, 1, 1] and {11, 12, 13} <= m.chay(), (kq, ngan(f)))
ck("… không lần nào dời tab vào ngăn của tab khác", all(re.search(r"move-task (\d+) (\d+)", x) for x in m.j["log"] if "move-task" in x)
   and len({re.search(r"move-task \d+ (\d+)", x).group(1) for x in m.j["log"] if "move-task" in x}) == sum("move-task" in x for x in m.j["log"]) == 3, [x for x in m.j["log"] if "move" in x])
code, j = A.win_run(sh, "tile", **nhanh); ck("sắp xếp tab: 3 tab vẫn riêng ngăn, khung không đè nhau", code == 200 and j["n"] == 3 and sorted(map(len, ngan(f))) == [1, 1, 1] and len({tuple(khung(f)[i]) for i in (11, 12, 13)}) == 3, (j, khung(f)))
code, j = A.win_run(sh, "list"); ck("danh sách tab có số ngăn (soi từ xa được tab nào chung ngăn)", code == 200 and len({t["sid"] for t in j["tabs"]}) == 3, j)
f = may([(F, [(11, 0), (12, 20)]), (F, [(13, 21)])]); r = A.win_own(sh_may(f)); ck("win_own: tab chung ngăn từ bản cũ được tách sau việc xếp tab", r and r["ok"] and ngan(f) == [[12], [11], [13]], (r, ngan(f)))
ck("win_own không bao giờ ném lỗi", A.win_own(lambda c, t=30: 1 / 0) is None)
f = may([("fullscreen", [(11, 0)]), (F, [(12, 20)])], ban=True); LENH.clear(); m = May(f); m.j["ks"][0]["t"][0]["comp"] = CD + "/.Main"; m.luu()
r = A.win_move_p(sh_may(f), {"id": 11, "pkg": CD, "user": 0, "comp": CD + "/.Main"}, 29)
ck("tab là chính app Cài đặt → không dùng Cài đặt để tách (khỏi tự đóng nó), không dời vào ngăn khác", r is None and ngan(f) == [[11], [12]] and not any("move-task" in x for x in nhat_ky(f)), (r, nhat_ky(f)))
f = may([(F, [(11, 0)]), (F, [(12, 20)])], ban=True); r = A.win_move_p(sh_may(f), {"id": 11, "pkg": G, "user": 0, "comp": f"{G}/{G}.Main"}, 29)
ck("lệnh trước vừa ăn muộn (tab đã là cửa sổ) → nhận luôn, không dời nữa", r and r["id"] == 11 and not any("move-task" in x for x in nhat_ky(f)), nhat_ky(f))
src = rd("realphone/real_api.py")
ck("chỗ nhận lệnh: chỉ máy thật, chỉ khi việc xếp tab thành công, trong lúc giữ khoá", 'if code == 200 and do != "list" and isinstance(port, RealSerial): win_own(wsh)' in src
   and src.index("win_own(wsh)") < src.index("finally: lk.release()", src.index("win_own(wsh)")))
shutil.rmtree(home, ignore_errors=True)

print("4. real_win_heal (10 phút 1 lần)")
D = rd("realphone/real_daemon.py"); fn = D[D.index("def real_win_heal("):D.index("def real_clone_heal(")]
X = {"sh": None}; DEM = []
def adb_gia(sr, *a, timeout=20): DEM.append(a[1]); return 0, X["sh"](a[1], timeout), ""
ns = {"_rl": {}, "time": time, "REAL_WIN_TACH": True, "real_adb": adb_gia, "real_short": lambda s: s[-4:]}
exec(compile(fn, "heal", "exec"), ns); heal = ns["real_win_heal"]
f = may([(F, [(11, 0)]), (F, [(12, 20)])]); X["sh"] = sh_may(f); ck("không có tab chung ngăn → đúng 1 lệnh đọc", heal({}, "s1") is None and len(DEM) == 1, DEM)
f = may([(F, [(11, 0), (12, 20)]), (F, [(13, 21)])]); X["sh"] = sh_may(f); DEM.clear(); r = heal({}, "s1")
ck("có → tách ngay, 3 lệnh", r and r["ok"] and len(DEM) == 3 and ngan(f) == [[12], [11], [13]], (r, len(DEM)))
RT.WIN_TACH_SH = s0.replace("%s)+12", "%s)+1"); f = may([(F, [(11, 0), (12, 20)])], cd_hong=True); X["sh"] = sh_may(f); r = heal({}, "s2"); RT.WIN_TACH_SH = s0; DEM.clear()
ck("chưa xong → 1 giờ sau mới thử lại (Cài đặt không nhấp nháy mỗi 10 phút)", r and not r["ok"] and heal({}, "s2") is None and not DEM)
X["sh"] = lambda c, t: 1 / 0; ck("mất kết nối → không vỡ vòng", heal({}, "s3") is None)
ns["REAL_WIN_TACH"] = False; DEM.clear(); ck("REAL_WIN_TACH=0 → tắt hẳn", heal({}, "s4") is None and not DEM)
ck("vòng kiểm 10 phút có gọi", "    real_win_heal(d, sr)\n    real_clone_heal(d, sr)\n    return ok" in D and "\nREAL_WIN_TACH = REAL_AUTO and _f(" in D)

print("5. Vòng canh app")
i = D.index("REAL_BLOCK_GUARD_ROUNDS = "); k = D.index("\n)\n", D.index("_REAL_BLOCK_GUARD_SH = (", i)) + 3
gs = {}; exec(compile(D[i:k], "guard", "exec"), gs); V = gs["_REAL_BLOCK_GUARD_SH"]
ck("sống có hạn (≤ 300 nhịp ~ 12 phút)", gs["REAL_BLOCK_GUARD_ROUNDS"] == 300 and "while [ $i -lt 300 ]" in V and "while true" not in V)
gb = os.path.join(TMP, "gb"); os.makedirs(gb)
def viet2(t, b):
    with open(os.path.join(gb, t), "w", encoding="utf-8", newline="\n") as fh: fh.write("#!/bin/sh\n" + b + "\n")
    os.chmod(os.path.join(gb, t), 0o755)
viet2("dumpsys", 'echo "    mResumedActivity: ActivityRecord{1 u0 a.b/.M t1}"'); viet2("pm", 'echo "package:a.b"'); viet2("sleep", "exit 0")
viet2("pgrep", f'cat "{px(gb)}/pids" 2>/dev/null; echo "$PPID"')                    # in cả số của chính vòng mới (cha của pgrep) — vòng mới không được tự tắt mình
def chay_vong(v, **kw): return subprocess.run([SH, "-c", f'PATH="$(cd "{px(gb)}" && pwd):$PATH"; ' + v], capture_output=True, timeout=120, stdin=subprocess.DEVNULL, **kw)
cu = subprocess.Popen([SH, "-c", f'echo $$ > "{px(gb)}/pids"; while true; do read x; done'], stdin=subprocess.PIPE)
for _ in range(50):
    if os.path.isfile(gb + "/pids") and os.path.getsize(gb + "/pids"): break
    time.sleep(0.1)
o = chay_vong(V.replace("-lt 300", "-lt 12")).stdout.decode("utf-8", "replace").split("\n")
try: cu.wait(timeout=10); het = True
except subprocess.TimeoutExpired: cu.kill(); het = False
ck("mở vòng mới → vòng cũ bị tắt, vòng mới chạy đủ rồi in @@HET", het and [x for x in o if x][-1] == "@@HET" and sum(x.startswith("@@TOP=") for x in o) == 12 and o.count("@@PKGS_BEGIN") == 2, (het, o[-5:]))
os.remove(gb + "/pids")
v = V.replace("-lt 300", "-lt 100000").replace('echo "@@TOP=$t" || exit 0', 'echo "@@TOP=$t" 2>/dev/null >&9 || exit 0')
r = subprocess.run([SH, "-c", f'PATH="$(cd "{px(gb)}" && pwd):$PATH"; exec 9>&-; ' + v], capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
ck("đầu nghe đã đóng (ghi không được) → vòng dừng ngay", b"@@HET" not in r.stdout and b"@@PKGS" not in r.stdout, r.stdout[:200])
i = D.index("def real_block_guard("); bg = D[i:D.index("def _real_block_guard_sync(")]
MO, CHO = [], []
class Dau:
    def __init__(s, ls): s.ls = list(ls)
    def readline(s): return s.ls.pop(0) if s.ls else b""
class Tien:
    def __init__(s, *a, **k): MO.append(a[0]); s.stdout = Dau([b"@@TOP=x\r\n", b"@@HET\r\n"] if len(MO) == 1 else [b"@@TOP=x\n"])
    def terminate(s): pass
    def wait(s, timeout=None): return 0
class Co:
    def __init__(s): s.n = False
    def is_set(s): return s.n
    def set(s): s.n = True
    def wait(s, t): CHO.append(t); s.n = s.n or len(CHO) >= 2
gn = {"real_block": types.SimpleNamespace(applies_to_device=lambda c, s: True, parse_top_pkg=lambda t: ""), "real_block_cfg": lambda: {}, "_real_block_guard_busy": lambda s: False, "WIN": False, "_rl": {},
      "subprocess": types.SimpleNamespace(PIPE=-1, DEVNULL=-3, Popen=Tien), "_REAL_BLOCK_GUARD_SH": V, "_real_block_guard_handle_pkg": lambda *a, **k: None}
exec(compile(bg, "bg", "exec"), gn); gn["real_block_guard"]("s", ["m"], Co())
ck("hết hạn đều đặn → mở lượt mới ngay (0,2 giây); rớt kết nối → nghỉ 5 giây như cũ", CHO == [0.2, 5.0] and len(MO) == 2, (CHO, len(MO)))

print("6. Tải tệp .apk lên máy thật")
up = os.path.join(TMP, "up"); os.makedirs(up); src_f = os.path.join(up, "abc123.part"); open(src_f, "wb").write(b"PK\x03\x04" + b"x" * 5000)
def cai(ten, p):
    r = {}
    def adb(args, timeout): r.update(args=args, t=timeout, n=os.path.getsize(args[-1]), duoi=args[-1].lower().endswith(".apk")); return "Success"
    r["o"] = RT.install_pkg_direct(adb, p, ten, up, 77); return r
r = cai("Game.APK", src_f); ck("tệp « .part » tên khách là .apk → cài bằng đường dẫn .apk, đủ dung lượng", r["o"] == "Success" and r["duoi"] and r["n"] == 5004 and r["args"][:3] == ["install", "-r", "-g"] and r["t"] == 77, r)
ck("… tệp gốc còn nguyên, thư mục tạm đã dọn", os.path.getsize(src_f) == 5004 and os.listdir(up) == ["abc123.part"], os.listdir(up))
lk = os.link; os.link = lambda *a, **k: (_ for _ in ()).throw(OSError("khác ổ"))
r = cai("g.apk", src_f); os.link = lk; ck("khác ổ đĩa (không thêm tên được) → chép sang, vẫn cài được", r["duoi"] and r["n"] == 5004 and os.listdir(up) == ["abc123.part"])
f2 = os.path.join(up, "kho.apk"); shutil.copyfile(src_f, f2); r = cai("kho.apk", f2); ck("tệp đã có đuôi .apk → dùng thẳng, không chép", r["args"][-1] == f2)
def hong(args, timeout): raise RuntimeError("adb rớt")
try: RT.install_pkg_direct(hong, src_f, "g.apk", up, 5); ck("adb lỗi", False)
except RuntimeError: ck("adb lỗi giữa chừng → vẫn dọn thư mục tạm", sorted(os.listdir(up)) == ["abc123.part", "kho.apk"], os.listdir(up))

print("7. Nguồn")
S = rd("realphone/sua-may-that.py")
ver = re.search(r'(?m)^VER = "(\d\d)/(\d\d)r(\d+)"', S)
ck("bản máy thật ≥ 30/12r4", ver and "30/12r4" in S and (ver.group(0) == 'VER = "30/12r4"' or S.index('VER = "') > 0), ver and ver.group(0))
gen = lambda s: int(re.search(r"cb-gen: (\d+)", s).group(1))
ck("số đời của 4 tệp đều đã tăng", all(gen(rd(p)) >= 2026123004 for p in ("realphone/sua-may-that.py", "realphone/real_api.py", "realphone/real_daemon.py", "windows/realtools.py")))
mu = S[S.index("MUST = {"):S.index("GEN_RX = ")]
for t in ('"def win_own("', '"def real_win_heal("', '"def win_tach("'): ck("lớp bảo vệ có " + t, t in mu)
def mot_kieu(p):
    with open(os.path.join(ROOT, p), "rb") as fh: b = fh.read()
    return b.count(b"\n") in (b.count(b"\r\n"), len(re.findall(rb"(?<!\r)\n", b)))
ck("4 tệp không lẫn 2 kiểu xuống dòng", all(mot_kieu(p) for p in ("realphone/sua-may-that.py", "realphone/real_api.py", "realphone/real_daemon.py", "windows/realtools.py")))
ck("Cloud Phone (cpapi.py ở gốc) không có phần này", "win_own" not in rd("cpapi.py") and "win_tach" not in rd("cpapi.py"))
shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)
