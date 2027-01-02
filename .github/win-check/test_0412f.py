# -*- coding: utf-8 -*-
"""04/12f · CỨU MÁY KẸT KHỞI ĐỘNG CHẮC HƠN — windows/phonectl.py (home_heal tắt hẳn CloudBlue Home bản cũ + set_launcher bật lại + diag màn hình chính).
   Đo 05/12 trên 2 máy khách Android 15: bản 04/12e đã tự cứu (đổi màn hình chính + khởi động lại) nhưng lần bật sau Android VẪN mở CloudBlue
   Home bản cũ → vẫn kẹt. Đo trên MuMu 15: app đã "pm disable-user" thì Android khởi động thẳng vào màn hình chính gốc, không thử mở nó lần nào;
   "pm enable" + đặt lại → CloudBlue Home bình thường. Ở đây chạy ĐÚNG các hàm của phonectl với adb giả.
   python3 .github/win-check/test_0412f.py"""
import ast, json, os, re, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])
def rd(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()

PCS, SUA = rd("windows/phonectl.py"), rd("windows/sua-tat-ca.py")
gen = lambda s: int((re.search(r"^# cb-gen: (\d+)", s, re.M) or [0, 0])[1])
mod = ast.parse(PCS)
FN = {n.name: n for n in mod.body if isinstance(n, ast.FunctionDef)}
class R:
    def __init__(s, o="", e=""): s.stdout, s.stderr = o, e
tmp = tempfile.mkdtemp()
HEAL_F = os.path.join(tmp, "redroid", "home_heal.json")
STUCK = "B=\nV=35\nU=612\nH=vn.cloudblue.launcher app.lawnchair/.LawnchairLauncher\nD=0\nS=BOOTING\nM=f108f5800000\n"


def env(set_ok=True, dis_ok=True, busy=False, top="app.lawnchair/.LawnchairLauncher", up=95, srv_ver="33f4c5fc9520", mark="33f4c5fc9520"):
    calls, bg = [], []
    def adb(*a, timeout=None):
        c = a[-1] if a else ""; calls.append(c)
        if "echo B=" in c: return R(STUCK)
        if "cat /data/local/tmp/.cb_home_old" in c: return R("app.lawnchair/.LawnchairLauncher\n")
        if "set-home-activity" in c: return R("Success\n" if set_ok else "Error: Failed to set default home.\n")
        if "pm disable-user" in c: return R("Package vn.cloudblue.launcher new state: disabled-user\n" if dis_ok else "Error: java.lang.SecurityException\n")
        if "pm enable" in c: return R("Package vn.cloudblue.launcher new state: enabled\n")
        if "ResumedActivity" in c: return R("  topResumedActivity=ActivityRecord{1 u0 %s t2}\n" % top)
        return R("Success\n")
    g = {"adb": adb, "adb_connect": lambda port: None, "IDX": lambda p: 3, "_op_busy": lambda i: busy, "_restart_write": lambda n: None,
         "_HOME_CACHE": {}, "re": re, "time": time, "json": json, "os": os, "print": lambda *a, **k: None,
         "_bg_pctl": lambda *a: (bg.append(a), True)[1], "LCH_PKG": "vn.cloudblue.launcher", "LCH_HOME": "vn.cloudblue.launcher/.Home",
         "_CMP_RX": re.compile(r"[A-Za-z][\w.]*/[\w.$]+"), "HEAL_S": 330, "HEAL_GAP": 1200, "HEAL_F": HEAL_F, "HOME_NUDGE_S": 1200,
         "HOMES": {"vn.cloudblue.launcher", "app.lawnchair", "com.mumu.launcher"}, "_LCH_E": {}, "_LCH_U": {"127.0.0.1:16416": up},
         "launcher_file": lambda: ("x.apk", srv_ver), "_lch_state": lambda s_: (mark, True, "vn.cloudblue.launcher/.Home"),
         "launcher_ver": lambda: "", "lch_may_upgrade": lambda m, v, f: True, "_lch_dev_ver": lambda s_: "1.26", "LCH_VER_F": "/data/local/tmp/.cb_home_v", "home_dpi": lambda *a: False, "brand_hide": lambda *a: False}
    body = [FN[k] for k in ("_home_old", "_heal_load", "_heal_put", "heal_hold", "heal_need", "home_heal", "set_launcher") if k in FN]
    exec(compile(ast.Module(body=body, type_ignores=[]), "phonectl.py", "exec"), g)
    return g, calls, bg
def reset():
    try: os.remove(HEAL_F)
    except OSError: pass

print("== home_heal: trả màn hình chính gốc + TẮT bản cũ + ghi xuống đĩa → khởi động lại")
reset(); g, calls, bg = env()
r = g["home_heal"]("cp_x", 16416, {"name": "cp_x"})
i_set = next((i for i, c in enumerate(calls) if "set-home-activity app.lawnchair" in c), -1)
i_dis = next((i for i, c in enumerate(calls) if "pm disable-user --user 0 vn.cloudblue.launcher" in c), -1)
ck("máy kẹt → đổi màn hình chính gốc rồi pm disable-user CloudBlue Home (kèm sync) rồi lệnh nền restart", r is True and 0 <= i_set < i_dis
   and "sync" in calls[i_dis] and bg == [("restart", "cp_x")], (calls, bg))
rec = g["_heal_load"]().get("cp_x", {})
ck("sổ cứu ghi bản đã cài + dis=True", rec.get("ver") == "f108f5800000" and rec.get("dis") is True, rec)
reset(); g, calls, bg = env(set_ok=False)
ck("đổi màn hình chính lỗi lúc kẹt nhưng TẮT được bản cũ → vẫn cứu (app tắt thì Android không chọn được)",
   g["home_heal"]("cp_x", 16416, None) is True and bg == [("restart", "cp_x")])
reset(); g, calls, bg = env(set_ok=False, dis_ok=False)
ck("không đổi được + không tắt được → KHÔNG khởi động lại, không ghi sổ", g["home_heal"]("cp_x", 16416, None) is False and not bg and not g["_heal_load"]())
reset(); g, calls, bg = env(set_ok=True, dis_ok=False)
ck("đổi được màn hình chính mà không tắt được → vẫn cứu như 04/12e (dis=False)", g["home_heal"]("cp_x", 16416, None) is True
   and g["_heal_load"]()["cp_x"]["dis"] is False)

print("== bản ghi cũ của 04/12e (chưa tắt app) không chặn lượt cứu mới")
reset(); os.makedirs(os.path.dirname(HEAL_F), exist_ok=True)
json.dump({"cp_x": {"t": int(time.time()) - 60, "ver": "f108f5800000"}}, open(HEAL_F, "w"))
g, calls, bg = env()
ck("máy vừa được 04/12e cứu 1 phút trước (vẫn kẹt) → cứu lại NGAY bằng cách mới", g["home_heal"]("cp_x", 16416, None) is True and bg)
g, calls, bg = env()
ck("… vừa cứu bằng cách mới (< 20 phút) → không làm gì (không cả adb)", g["home_heal"]("cp_x", 16416, None) is False and not calls)

print("== set_launcher: máy đã bị tắt bản cũ khi cứu")
reset(); os.makedirs(os.path.dirname(HEAL_F), exist_ok=True)
T0 = int(time.time()) - 300
json.dump({"cp_x": {"t": T0, "ver": "f108f5800000", "dis": True}}, open(HEAL_F, "w"))
g, calls, bg = env(srv_ver="33f4c5fc9520", mark="f108f5800000")
r = g["set_launcher"]("cp_x", 16416, quiet=True)
i_en = next((i for i, c in enumerate(calls) if "pm enable --user 0 vn.cloudblue.launcher" in c), -1)
ck("máy chủ đã có bản mới → pm enable TRƯỚC khi cài / đặt màn hình chính", i_en == 0 and len(calls) > 1, calls[:4])
rec = g["_heal_load"]().get("cp_x", {})
ck("… sổ cứu: dis=False, GIỮ mốc giờ cứu (không làm lệch 20 phút)", rec.get("dis") is False and rec.get("t") == T0, rec)
json.dump({"cp_x": {"t": T0, "ver": "f108f5800000", "dis": True}}, open(HEAL_F, "w"))
g, calls, bg = env(srv_ver="f108f5800000", mark="f108f5800000")
ck("máy chủ vẫn chỉ có ĐÚNG bản cũ → không bật lại (giữ tắt, khỏi kẹt lần sau)", g["set_launcher"]("cp_x", 16416, quiet=True) is False and not calls, calls)
g, calls, bg = env(srv_ver="f108f5800000", mark="f108f5800000")
g["set_launcher"]("cp_x", 16416, force=True, quiet=True)
ck("admin ép (--force) → bật lại", any("pm enable" in c for c in calls), calls[:3])
reset(); g, calls, bg = env()
g["set_launcher"]("cp_y", 16416, quiet=True)
ck("máy chưa từng bị cứu → không gửi pm enable (không thêm lệnh adb cho máy thường)", not any("pm enable" in c for c in calls), calls)

print("== diag in màn hình chính")
CD = ast.get_source_segment(PCS, FN["cmd_diag"]) if "cmd_diag" in FN else ""
ck("lệnh diag có khối ---HOME: vai trò HOME, resolve, lựa chọn (preferred-xml), trạng thái user 0, app đã tắt, directBootAware",
   all(x in CD for x in ("echo ---HOME", "get-role-holders --user 0 android.app.role.HOME", "resolve-activity", "preferred-xml",
                         "am get-started-user-state 0", "pm list packages -d", "DIRECT_BOOT_AWARE")) and " -E" not in CD.split("---HOME")[1].split("---CRASH")[0])
ck("dòng đầu mỗi máy ghi đã tự cứu lúc nào / đã tắt bản cũ", "đã tự cứu lúc" in CD and "(đã tắt bản cũ)" in CD)
ns = {"re": re, "DIAG_TAGS": re.compile("ActivityManager"), "DIAG_SKIP": re.compile("chatty")}
exec(compile(ast.Module(body=[FN["diag_text"]], type_ignores=[]), "phonectl.py", "exec"), ns)
t = ns["diag_text"]("---PROP\nsys.boot_completed=\n---HOME\nrole=vn.cloudblue.launcher\nresolve=app.lawnchair/.LawnchairLauncher\ncbhome_off=1\n---CRASH\n---LOG\n")
ck("diag_text in các dòng [HOME]", "[HOME] role=vn.cloudblue.launcher" in t and "[HOME] cbhome_off=1" in t, t)

print("== dấu bản (sua-tat-ca cài theo dấu này)")
ck("phonectl PCTL_SUB 04/12f · số đời 2026120501", re.search(r'^PCTL_SUB = "(04/12[f-z]|0[5-9]/12[a-z]|1[0-9]/12[a-z])"', PCS, re.M) and gen(PCS) >= 2026120501)
ck("sua-tat-ca VER 04/12f · số đời 2026120502 · FILES theo dấu phonectl mới · có dòng giải thích",
   re.search(r'^VER = "(04/12[f-z]|05/12[a-z]|(0[6-9]|[12][0-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"$', SUA, re.M) and gen(SUA) >= 2026120502
   and re.search(r"""\("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "(04/12[f-z]|0[5-9]/12[a-z]|1[0-9]/12[a-z])"', None\)""", SUA) and "04/12f — phonectl: cứu máy kẹt khởi động chắc hơn" in SUA)

print(f"\n{OK} đạt · {FAIL} hỏng")
sys.exit(1 if FAIL else 0)
