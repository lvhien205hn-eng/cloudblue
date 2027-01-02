# -*- coding: utf-8 -*-
"""04/12e · MÁY ANDROID 15 ĐEN MÀN, KHỞI ĐỘNG LẠI VẪN KHÔNG LÊN — windows/phonectl.py (home_heal) + launcher/ (CloudBlue Home bản mới).
   Nguyên nhân (dựng lại được trên MuMu 15): CloudBlue Home ≤ 1.16 không directBootAware → Android 15 chọn nó làm màn hình chính lúc người
   dùng chưa mở khoá rồi từ chối mở ("not encryption aware") → không bao giờ khởi động xong. App bản mới (sau 1.16): directBootAware + màn chờ.
   Máy ĐANG kẹt: lượt canh launcher trả màn hình chính gốc + khởi động lại Android. Ở đây chạy ĐÚNG các hàm của phonectl với adb giả.
   python3 .github/win-check/test_0412e.py"""
import ast, json, os, re, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])
def rd(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()

PCS, SUA = rd("windows/phonectl.py"), rd("windows/sua-tat-ca.py")
MAN, HOME_J = rd("launcher/AndroidManifest.xml"), rd("launcher/src/vn/cloudblue/launcher/Home.java")
TL = rd(".github/launcher/test_launcher.py")
gen = lambda s: int((re.search(r"^# cb-gen: (\d+)", s, re.M) or [0, 0])[1])

FN = ("_home_old", "_heal_load", "_heal_put", "heal_hold", "heal_need", "home_heal")
BG = []
src = {}
mod = ast.parse(PCS)
for node in mod.body:
    if isinstance(node, ast.FunctionDef) and node.name in FN: src[node.name] = node
    if isinstance(node, ast.FunctionDef) and node.name in ("set_launcher", "cmd_launcher"): src[node.name] = ast.get_source_segment(PCS, node)

print("== mã nguồn phonectl")
ck("có đủ hàm " + ", ".join(FN), all(k in src for k in FN), [k for k in FN if k not in src])
ck("HEAL_S = max(240, BOOT_WAIT + 30) (không chen lúc wait_boot còn chờ) · HEAL_GAP 20 phút · sổ redroid/home_heal.json",
   'HEAL_S = max(240, BOOT_WAIT + 30); HEAL_GAP = 1200; HEAL_F = os.path.join(HOME, "redroid", "home_heal.json")' in PCS)
CL = src.get("cmd_launcher", "")
ck("lượt canh (--guard): máy CHƯA khởi động xong → home_heal (kể cả máy không có tên trong launcher.on) rồi bỏ qua như cũ",
   re.search(r'if a\.guard and not booted\(p\["port"\]\):.*?\n\s+if not a\.off and a\.size is None:\n\s+try: home_heal\(p\["name"\], p\["port"\], p\)'
             r'.*?\n\s+continue\n\s+if a\.flagged and not launcher_on', CL, re.S) is not None)
SL = src.get("set_launcher", "")
ck("set_launcher: máy vừa được cứu với ĐÚNG bản đang có → không đặt lại (trừ --force)",
   "if not force and heal_hold(name, ver): return False" in SL and SL.index("heal_hold") < SL.index("_lch_state"))
ck("unset_launcher + home_heal dùng chung _home_old", "old = _home_old(s_)" in PCS and PCS.count("def _home_old(") == 1)
HH = ast.get_source_segment(PCS, src["home_heal"]) if "home_heal" in src else ""
ck("lệnh kiểm trong máy: grep chữ đơn giản (toybox grep -i -E bị Segmentation fault trên MuMu 15)",
   "grep -c DIRECT_BOOT_AWARE" in HH and " -E" not in HH and "grep -i" not in HH)
ck("khởi động lại như khách bấm (lệnh nền 'phonectl restart TÊN' — tắt-bật máy ảo); không chạy được lệnh nền mới dùng adb reboot + ghi dấu",
   '_bg_pctl("restart", name)' in HH and HH.index('_bg_pctl("restart"') < HH.index('"reboot"') and "_restart_write(name); adb(" in HH
   and "def _bg_pctl(*args):" in PCS)

print("== heal_need (hàm thuần)")
NS = {"LCH_PKG": "vn.cloudblue.launcher", "HEAL_S": 330, "re": re}
if "heal_need" in src: exec(compile(ast.Module(body=[src["heal_need"]], type_ignores=[]), "phonectl.py", "exec"), NS)
need = NS.get("heal_need", lambda kv, wait=None: None)
K = {"B": "", "V": "35", "U": "612", "H": "vn.cloudblue.launcher vn.cloudblue.launcher/.Home", "D": "0", "S": "BOOTING", "M": "f108f5800000"}
ck("kẹt thật (chưa xong, 612 giây, chủ màn hình chính là CloudBlue Home bản cũ, BOOTING) → cứu", need(dict(K)) is True)
ck("chỉ resolve-activity ra CloudBlue Home (dịch vụ role không trả lời) → cứu", need(dict(K, H="vn.cloudblue.launcher/.Home")) is True)
ck("đã khởi động xong → không", need(dict(K, B="1")) is False)
ck("mới chạy 200 giây (đang lên bình thường) → không", need(dict(K, U="200")) is False)
ck("đọc được giờ chạy → không đoán (U rỗng)", need(dict(K, U="")) is False)
ck("màn hình chính là app khác (lawnchair) → không", need(dict(K, H="app.lawnchair app.lawnchair/.LawnchairLauncher")) is False)
ck("vai trò HOME là CloudBlue Home nhưng resolve ra lawnchair (MuMu đặt lại lựa chọn lúc bật — đo trên MuMu 15) → vẫn cứu",
   need(dict(K, H="vn.cloudblue.launcher app.lawnchair/.LawnchairLauncher")) is True)
ck("tên gói chỉ GIỐNG (vn.cloudblue.launcherx) → không", need(dict(K, H="vn.cloudblue.launcherx vn.cloudblue.launcherx/.A")) is False)
ck("chỉ có chữ tên gói, không ra thành phần (com.android.settings/.FallbackHome) → không", need(dict(K, H="com.android.settings/.FallbackHome")) is False)
ck("CloudBlue Home bản MỚI (directBootAware) → không — kẹt vì lý do khác thì đổi màn hình chính không giúp gì", need(dict(K, D="2")) is False)
ck("người dùng đã mở khoá (RUNNING_UNLOCKED) → không", need(dict(K, S="RUNNING_UNLOCKED")) is False)
ck("RUNNING_LOCKED (Android 12) → cứu", need(dict(K, S="RUNNING_LOCKED", V="31")) is True)
ck("Android 9 (API 28) → không (Android 9 không chọn màn chính lúc khoá; bản mới cũng không directBootAware ở đó)", need(dict(K, V="28")) is False)
ck("không đọc được API → không đoán", need(dict(K, V="")) is False)

print("== home_heal với adb giả (chạy đúng hàm của phonectl)")
tmp = tempfile.mkdtemp()
class R:
    def __init__(s, o="", e=""): s.stdout, s.stderr = o, e
def make(kv_out, old="app.lawnchair/.LawnchairLauncher", set_ok=True, busy=False, bg_ok=True):
    calls = []; wrote = []; BG.clear()
    def adb(*a, timeout=None):
        calls.append(a); c = a[-1] if a else ""
        if a[-1:] == ("reboot",): return R()
        if "echo B=" in c: return R(kv_out)
        if "cat /data/local/tmp/.cb_home_old" in c: return R(old + "\n")
        if "query-activities" in c: return R("vn.cloudblue.launcher/.Home\napp.lawnchair/.LawnchairLauncher\ncom.android.settings/.FallbackHome\n")
        if "set-home-activity" in c: return R("Success\n" if set_ok else "Error: x\n")
        return R()
    g = {"adb": adb, "adb_connect": lambda port: None, "IDX": lambda p: 3, "_op_busy": lambda i: busy, "_restart_write": wrote.append,
         "_HOME_CACHE": {}, "re": re, "_bg_pctl": lambda *a: (BG.append(a), bg_ok)[1], "LCH_PKG": "vn.cloudblue.launcher", "_CMP_RX": re.compile(r"[A-Za-z][\w.]*/[\w.$]+"), "HEAL_S": 330, "HEAL_GAP": 1200,
         "HEAL_F": os.path.join(tmp, "redroid", "home_heal.json"), "time": time, "json": json, "os": os, "print": lambda *a, **k: None}
    exec(compile(ast.Module(body=[src[k] for k in FN if k in src], type_ignores=[]), "phonectl.py", "exec"), g)
    return g, calls, wrote
STUCK = "B=\nV=35\nU=612\nH=vn.cloudblue.launcher vn.cloudblue.launcher/.Home\nD=0\nS=BOOTING\nM=f108f5800000\n"
if all(k in src for k in FN):
    g, calls, wrote = make(STUCK)
    r = g["home_heal"]("cp_x", 16416, {"name": "cp_x"})
    sh = [c[-1] for c in calls]
    ck("máy kẹt → trả màn hình chính gốc (.cb_home_old) rồi lệnh nền 'restart cp_x' · True · không adb reboot", r is True
       and any("set-home-activity app.lawnchair/.LawnchairLauncher" in x for x in sh) and BG == [("restart", "cp_x")] and not any(c[-1:] == ("reboot",) for c in calls), (sh, BG))
    ck("ghi sổ cứu (bản đã cài f108f5800000); dấu khởi động lại do lệnh restart tự ghi", not wrote and g["_heal_load"]().get("cp_x", {}).get("ver") == "f108f5800000")
    ck("set_launcher giữ màn gốc khi máy chủ vẫn đúng bản cũ · bản mới thì đặt lại", g["heal_hold"]("cp_x", "f108f5800000") is True
       and g["heal_hold"]("cp_x", "aaaaaaaaaaaa") is False and g["heal_hold"]("cp_y", "f108f5800000") is False and g["heal_hold"]("cp_x", "") is False)
    n0 = len(calls); r2 = g["home_heal"]("cp_x", 16416, {"name": "cp_x"})
    ck("vừa cứu < 20 phút → không làm gì (không cả adb)", r2 is False and len(calls) == n0)
    g, calls, wrote = make(STUCK, bg_ok=False)
    r = g["home_heal"]("cp_q", 16416, None)
    ck("không chạy được lệnh nền → adb reboot + tự ghi dấu khởi động lại", r is True and calls[-1][-1] == "reboot" and wrote == ["cp_q"])
    g, calls, wrote = make(STUCK, old="")
    g["home_heal"]("cp_z", 16416, None)
    ck("không có .cb_home_old → lấy màn hình chính khác đầu tiên (bỏ CloudBlue Home / FallbackHome)",
       any("set-home-activity app.lawnchair/.LawnchairLauncher" in c[-1] for c in calls))
    g, calls, wrote = make(STUCK, set_ok=False)
    r = g["home_heal"]("cp_w", 16416, None)
    ck("đổi màn hình chính không được (và không tắt được bản cũ) → KHÔNG khởi động lại, không ghi sổ", r is False and not any(c[-1:] == ("reboot",) for c in calls) and not wrote and not BG
       and "cp_w" not in g["_heal_load"]())
    g, calls, wrote = make(STUCK, busy=True)
    r = g["home_heal"]("cp_b", 16416, {"name": "cp_b"})
    ck("lệnh khác đang tắt / bật máy đó → không chen (không cả adb)", r is False and not calls)
    g, calls, wrote = make(STUCK.replace("U=612", "U=120"))
    r = g["home_heal"]("cp_n", 16416, None)
    ck("máy đang lên bình thường → chỉ 1 lệnh kiểm, không đổi gì", r is False and len(calls) == 1 and not wrote)
    g, calls, wrote = make(STUCK.replace("D=0", "D=1"))
    ck("CloudBlue Home bản mới → không đụng", g["home_heal"]("cp_m", 16416, None) is False and not any(c[-1:] == ("reboot",) for c in calls) and not BG)

print("== set_launcher: máy vừa bật mà Android mở màn chính GỐC (vai trò HOME nạp chậm) → về CloudBlue Home")
SLN = next((n for n in mod.body if isinstance(n, ast.FunctionDef) and n.name == "set_launcher"), None)
def run_set(top, up, cur="vn.cloudblue.launcher/.Home", mark="f108f5800000", hold=False):
    cmds = []
    def adb(*a, timeout=None):
        cmds.append(a[-1])
        if "ResumedActivity" in a[-1]: return R("  topResumedActivity=ActivityRecord{1 u0 %s t2}\n" % top)
        return R("Success\n")
    g = {"adb": adb, "launcher_file": lambda: ("x.apk", "f108f5800000"), "heal_hold": lambda n, v: hold, "LCH_PKG": "vn.cloudblue.launcher",
         "LCH_HOME": "vn.cloudblue.launcher/.Home", "HOMES": {"vn.cloudblue.launcher", "app.lawnchair", "com.mumu.launcher", "com.android.launcher3"},
         "_HOME_CACHE": {}, "_LCH_E": {}, "_LCH_U": {"127.0.0.1:16416": up}, "HOME_NUDGE_S": 1200, "re": re, "print": lambda *a, **k: None,
         "_lch_state": lambda s_: (mark, True, cur), "home_dpi": lambda *a: False, "brand_hide": lambda *a: False,
         "launcher_ver": lambda: "", "lch_may_upgrade": lambda m, v, f: True, "_lch_dev_ver": lambda s_: "1.26", "LCH_VER_F": "/data/local/tmp/.cb_home_v", "_heal_load": lambda: {}, "_heal_put": lambda *a, **k: None}
    exec(compile(ast.Module(body=[SLN], type_ignores=[]), "phonectl.py", "exec"), g)
    g["_LCH_U"]["127.0.0.1:16416"] = up
    r = g["set_launcher"]("cp_x", 16416, st=(mark, True, cur))
    return r, cmds
if SLN is not None:
    r, cmds = run_set("app.lawnchair/.LawnchairLauncher", 95)
    ck("máy vừa bật 95 giây, mặc định là CloudBlue Home mà đang hiện lawnchair → bấm Home · True", r is True and "input keyevent 3" in cmds, cmds)
    r, cmds = run_set("com.roblox.client/.ActivityNativeMain", 95)
    ck("… đang mở app của khách → KHÔNG đụng", r is False and "input keyevent 3" not in cmds, cmds)
    r, cmds = run_set("vn.cloudblue.launcher/.Home", 95)
    ck("… đang ở CloudBlue Home → không đụng", r is False and "input keyevent 3" not in cmds, cmds)
    r, cmds = run_set("app.lawnchair/.LawnchairLauncher", 5000)
    ck("máy chạy đã lâu (> 20 phút) → không hỏi màn hình (đỡ 1 lệnh adb mỗi 2 phút cho mọi máy)", r is False and not any("ResumedActivity" in c for c in cmds), cmds)
    r, cmds = run_set("app.lawnchair/.LawnchairLauncher", 95, hold=True)
    ck("máy đang giữ màn chính gốc sau khi cứu (heal_hold) → không đụng", r is False and not cmds, cmds)
ck("phonectl restart TÊN → lệnh nền 'launcher TÊN --guard --wait' (lên xong về CloudBlue Home ngay, không chờ lượt canh 2 phút)",
   'if launcher_on(p["name"]): _bg_pctl("launcher", p["name"], "--guard", "--wait")' in PCS and 'lc.add_argument("--wait", action="store_true")' in PCS)

print("== CloudBlue Home bản mới (launcher/)")
BV, BV29 = rd("launcher/res/values/bools.xml"), rd("launcher/res/values-v29/bools.xml")
ck("AndroidManifest: .Home directBootAware theo bản Android — Android 10+ BẬT (values-v29) · Android 9 TẮT (bật thì mất 'mặc định' sau khởi động lại)",
   re.search(r'<activity\s+android:name="\.Home"\s+android:directBootAware="@bool/cb_dba"', MAN) is not None
   and '<bool name="cb_dba">false</bool>' in BV and '<bool name="cb_dba">true</bool>' in BV29)
ck("Home.java: chưa mở khoá → màn chờ, KHÔNG đọc cài đặt / danh sách app (bộ nhớ chính chưa mở được)",
   "if (!unlocked(this)) { lockedScreen(); return; }" in HOME_J and "if (!unlocked(base)) return;" in HOME_J
   and "isUserUnlocked()" in HOME_J and "ACTION_USER_UNLOCKED" in HOME_J)
ck("Home.java: mở khoá xong → dựng lại màn thật (recreate qua ui.post — Android 12 bỏ qua recreate trong onCreate)",
   re.search(r"void afterUnlock\(\) \{.*?ui\.post\(", HOME_J, re.S) is not None)
ck("thử launcher trên máy ảo CI: khởi động lại Android với CloudBlue Home làm mặc định → phải lên xong + giữ app đã ghim",
   '"reboot"' in TL and "sys.boot_completed" in TL and "DIRECT_BOOT_AWARE" in TL)

print("== dấu bản (sua-tat-ca cài theo dấu này)")
ck("phonectl PCTL_SUB 04/12e trở lên · số đời >= 2026120410", re.search(r'^PCTL_SUB = "(04/12[e-z]|0[5-9]/12[a-z]|1[0-9]/12[a-z])"', PCS, re.M) and gen(PCS) >= 2026120410)
ck("sua-tat-ca VER 04/12e trở lên · số đời >= 2026120411 · FILES theo dấu phonectl mới · có dòng giải thích",
   re.search(r'^VER = "(04/12[e-z]|05/12[a-z]|(0[6-9]|[12][0-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"$', SUA, re.M) and gen(SUA) >= 2026120411
   and re.search(r"""\("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "(04/12[e-z]|0[5-9]/12[a-z]|1[0-9]/12[a-z])"', None\)""", SUA) and "04/12e — phonectl: MÁY ANDROID 15 ĐEN MÀN" in SUA)

print(f"\n{OK} đạt · {FAIL} hỏng")
sys.exit(1 if FAIL else 0)
