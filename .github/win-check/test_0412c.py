# -*- coding: utf-8 -*-
"""04/12c · CỬA HÀNG PLAY HẾT VĂNG — windows/phonectl.py (PLAY_FREE_SH trong TUNE + PERM_SH).
   Khách báo 04/12: "vô CH Play nó toàn văng" trên Android 9 / 12 / 15. Bản cũ cấm Play chạy nền (appops RUN_ANY_IN_BACKGROUND ignore +
   nhóm restricted) → Android chặn dịch vụ tải / cài / khôi phục app của Play mỗi lần Play không ở màn trước. Bản này: không cấm nữa,
   máy đang bị cấm tự trả lại (perms 5 phút / lần · TUNE mỗi lần máy bật), Play đang ở màn trước thì để lượt sau.
   Chạy đoạn lệnh THẬT trong sh với cmd / dumpsys / am giả (ghi lại lệnh đã gọi).
   python3 .github/win-check/test_0412c.py"""
import ast, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])
def rd(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()

PCS, SUA = rd("windows/phonectl.py"), rd("windows/sua-tat-ca.py")
# lấy đúng 4 hằng chuỗi từ phonectl (không chạy cả file — file cần Windows / adb)
NS = {}
for node in ast.parse(PCS).body:
    if isinstance(node, ast.Assign) and any(getattr(t, "id", "") in ("BROWSERS", "PLAY_FREE_SH", "LITE2_PKGS", "LITE2_BROWSERS", "LITE2_KEEP", "LITE2_SH", "STORE_ON_SH", "CLONE_BOOT_SH", "PERM_SH", "TUNE") for t in node.targets):
        exec(compile(ast.Module(body=[node], type_ignores=[]), "phonectl.py", "exec"), NS)
PLAY, PERM, TUNE = NS.get("PLAY_FREE_SH", ""), NS.get("PERM_SH", ""), NS.get("TUNE", "")

print("== mã nguồn")
ck("có PLAY_FREE_SH, PERM_SH, TUNE", PLAY and PERM and TUNE)
ck("TUNE KHÔNG còn cấm Play chạy nền (không 'RUN_ANY_IN_BACKGROUND ignore', không nhóm restricted cho Play)",
   "RUN_ANY_IN_BACKGROUND ignore" not in TUNE and "com.android.vending restricted" not in TUNE and "set-standby-bucket com.android.vending restricted" not in PCS)
ck("TUNE (mỗi lần máy bật) chạy PLAY_FREE_SH", PLAY in TUNE)
ck("PERM_SH (phonectl perms — cloudphoned gọi 5 phút / lần cho mọi máy đang chạy) chạy PLAY_FREE_SH rồi kết thúc 'true'",
   PLAY in PERM and PERM.rstrip().endswith("; true"))
ck("PLAY_FREE_SH chỉ trả lại khi thấy 'ignore' · trả về allow (không phải ignore / deny)",
   "*ignore*)" in PLAY and "RUN_ANY_IN_BACKGROUND allow" in PLAY and " deny" not in PLAY and "RUN_ANY_IN_BACKGROUND ignore" not in PLAY)
ck("grep trong máy chỉ dùng mẫu chữ đơn giản (toybox grep -i -E mẫu dài bị Segmentation fault trên MuMu 15 — đo 04/12)",
   " -E " not in PLAY and " -i " not in PLAY)

print("== dấu bản (sua-tat-ca cài theo dấu này)")
gen = lambda s: int((re.search(r"^# cb-gen: (\d+)", s, re.M) or [0, 0])[1])
ck("phonectl PCTL_SUB 04/12c trở lên · số đời >= 2026120401 (> 2026120313 của 03/12m)", re.search(r'^PCTL_SUB = "(04/12[c-z]|0[5-9]/12[a-z]|1[0-9]/12[a-z])"', PCS, re.M) and gen(PCS) >= 2026120401)
ck("sua-tat-ca VER 04/12c trở lên · số đời >= 2026120403 · FILES theo dấu phonectl mới",
   re.search(r'^VER = "(04/12[c-z]|05/12[a-z]|(0[6-9]|[12][0-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"$', SUA, re.M) and gen(SUA) >= 2026120403
   and re.search(r"""\("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "(04/12[c-z]|0[5-9]/12[a-z]|1[0-9]/12[a-z])"', None\)""", SUA))
ck("sua-tat-ca có dòng giải thích 04/12c", "04/12c — phonectl: CỬA HÀNG PLAY HẾT VĂNG" in SUA)

print("== chạy thật trong sh (cmd / dumpsys / am giả)")
SH = shutil.which("sh") or shutil.which("bash")
def run(op_out, focus, script=None):
    """op_out: chữ 'cmd appops get' trả về · focus: gói đang ở màn trước. Trả (mã thoát, danh sách lệnh đã gọi)."""
    stub = ("LOG=\"\"; cmd() { if [ \"$1 $2\" = \"appops get\" ]; then printf '%s\\n' \"$OP\"; else echo \"CALL cmd $*\" >&3; fi; }; "
            "dumpsys() { echo \"DUMP $*\" >&3; printf '  mCurrentFocus=Window{8ecb316 u0 %s/.Main}\\n  mFocusedApp=x\\n' \"$FOC\"; }; "
            "am() { echo \"CALL am $*\" >&3; }; pm() { return 1; }; appops() { return 1; }; ")
    env = dict(os.environ, OP=op_out, FOC=focus)
    r = subprocess.run([SH, "-c", stub + "exec 3>&1; " + (script or PLAY) + "; echo RC=$?"], capture_output=True, text=True, env=env, timeout=30)
    out = r.stdout or ""
    calls = [l[5:] for l in out.splitlines() if l.startswith("CALL ")]
    rc = (re.findall(r"RC=(\d+)", out) or ["?"])[-1]
    return rc, calls, out + (r.stderr or "")

if not SH:
    ck("có sh để chạy thử", False, "không thấy sh / bash")
else:
    rc, calls, o = run("RUN_ANY_IN_BACKGROUND: ignore", "com.roblox.client")
    ck("máy bị cấm (Android 12/15: 'RUN_ANY_IN_BACKGROUND: ignore'), Roblox ở màn trước → trả lại allow + nhóm active",
       calls == ["cmd appops set com.android.vending RUN_ANY_IN_BACKGROUND allow", "am set-standby-bucket com.android.vending active"], o)
    rc, calls, o = run("RUN_ANY_IN_BACKGROUND: ignore; time=+5m2s123ms ago", "vn.cloudblue.launcher")
    ck("dạng có thời điểm (Android 9: '…: ignore; time=+5m ago') → cũng trả lại", "cmd appops set com.android.vending RUN_ANY_IN_BACKGROUND allow" in calls, o)
    rc, calls, o = run("RUN_ANY_IN_BACKGROUND: ignore", "com.android.vending")
    ck("Play ĐANG ở màn trước → KHÔNG đụng (lượt sau 5 phút làm)", calls == [], o)
    rc, calls, o = run("RUN_ANY_IN_BACKGROUND: allow", "com.roblox.client")
    ck("đã allow → không làm gì, không hỏi màn trước (rẻ, chạy 5 phút / lần được)", calls == [] and "DUMP" not in o, o)
    rc, calls, o = run("No operations.", "com.roblox.client")
    ck("máy chưa từng bị cấm ('No operations.') → không làm gì", calls == [] and "DUMP" not in o, o)
    rc, calls, o = run("", "")
    ck("máy chưa có Play / lệnh lỗi (chữ rỗng) → không làm gì", calls == [], o)
    rc, calls, o = run("RUN_ANY_IN_BACKGROUND: ignore", "com.roblox.client", PERM)
    ck("cả PERM_SH chạy được (không có trình duyệt nào) · trả lại Play · thoát 0", rc == "0" and "cmd appops set com.android.vending RUN_ANY_IN_BACKGROUND allow" in calls, o)
    r = subprocess.run([SH, "-n", "-c", TUNE], capture_output=True, text=True, timeout=30)
    ck("TUNE đúng cú pháp sh", r.returncode == 0, r.stderr)

print("== 🩺 chẩn đoán máy kẹt khởi động (phonectl diag · cpapi việc máy chủ 'diag') — chỉ đọc")
CPA = rd("cpapi.py")
DNS = {"re": re}
for node in ast.parse(PCS).body:
    if (isinstance(node, ast.Assign) and any(getattr(t, "id", "") in ("DIAG_PROPS", "DIAG_TAGS", "DIAG_SKIP") for t in node.targets)) \
       or (isinstance(node, ast.FunctionDef) and node.name == "diag_text"):
        exec(compile(ast.Module(body=[node], type_ignores=[]), "phonectl.py", "exec"), DNS)
dt = DNS.get("diag_text")
ck("có diag_text + cmd_diag + lệnh con 'diag' (nhận tên máy, không tên = mọi máy đang chạy mà chưa khởi động xong)",
   dt and "def cmd_diag(a):" in PCS and 'dg = s.add_parser("diag"); dg.add_argument("names", nargs="*"); dg.set_defaults(f=cmd_diag)' in PCS
   and 'if not want and bc == "1": continue' in PCS)
CD = PCS[PCS.find("def cmd_diag(a):"):PCS.find("def cmd_quyen(")]
ck("cmd_diag CHỈ ĐỌC: không root, không ghi / xoá / tắt / bật gì trong máy",
   CD and not re.search(r"\b(su|setprop|rm|pm (clear|uninstall|disable)|am (force-stop|start)|reboot|settings put|appops set|kill)\b", CD), CD[:300])
ck("cpapi có việc máy chủ 'diag' chạy phonectl.py diag, không cần gõ mã máy chủ (chỉ đọc) · cpapi bản 10/12j",
   '"diag": ("Chẩn đoán máy kẹt khởi động (chỉ đọc · 04/12c)", ["phonectl.py", "diag"], 900, False)' in CPA
   and 'CPAPI_VER = "10/12j"' in CPA and "cpapi bản 10/12j chạy" in CPA)
ck("sua-tat-ca cài cpapi theo dấu mới", """("cpapi.py", "cpapi.py", "cpapi bản 10/12j", "cpapi")""" in SUA)
if dt:
    L = lambda t, tag, msg, lv="E", pid=1234: f"12-04 22:5{len(msg) % 10}:0{pid % 10}.123  {pid}  {pid + 7} {lv} {tag}: {msg}"
    sample = "\n".join(["---PROP", "ro.build.version.release=15", "sys.boot_completed=", "sys.user.0.ce_available=", "uptime=812.3",
                        "---USERS", "Users:", "\tUserInfo{0:Chủ máy:c13} running", "---FOCUS", "  mCurrentFocus=null",
                        "---CRASH", "--------- beginning of crash", L(0, "AndroidRuntime", "FATAL EXCEPTION: main", "E"),
                        L(0, "AndroidRuntime", "Process: com.android.systemui, PID: 999", "E"),
                        "---LOG", "--------- beginning of main"]
                       + [L(0, "LockSettingsService", "Failed to unlock user 0: key not found", "E", 100 + i) for i in range(5)]
                       + [L(0, "ActivityManager", "Displayed com.x/.Main: +300ms", "E"),
                          L(0, "SomeGame", "texture missing", "E"),
                          L(0, "ActivityManager", "Start proc 1:com.y", "W"),
                          L(0, "vold", "Failed to mount /data/user/0", "E"),
                          L(0, "ActivityManager", "user 0 unlocking", "I"),
                          L(0, "keystore2", "super key not found", "W"), "---END"])
    t = dt(sample)
    ck("tóm tắt có Android / boot_completed / người dùng / màn trước", "[PROP] ro.build.version.release=15" in t and "[PROP] sys.boot_completed=" in t
       and "[USERS] UserInfo{0:Chủ máy:c13} running" in t and "[FOCUS] mCurrentFocus=null" in t, t)
    ck("có crash cuối (bỏ dòng 'beginning of')", "[CRASH]" in t and "FATAL EXCEPTION" in t and "com.android.systemui" in t and "beginning of" not in t, t)
    ck("lấy dòng E/W của dịch vụ khởi động (LockSettings, vold, keystore2) · bỏ I, bỏ app thường, bỏ 'Displayed' / 'Start proc'",
       "Failed to unlock user 0" in t and "Failed to mount" in t and "super key not found" in t and "user 0 unlocking" not in t
       and "texture missing" not in t and "Displayed" not in t and "Start proc" not in t, t)
    ck("lỗi lặp 5 lần (khác giờ / pid) → gộp 1 dòng kèm (×5)", t.count("Failed to unlock user 0") == 1 and "(×5) " in t, t)
    big = "\n".join(["---LOG"] + [L(0, "ActivityManager", f"err {i} " + "x" * 400, "E", i) for i in range(500)])
    tb = dt(big, 20, 30)
    ck("quét mọi máy (20 crash / 30 dòng, mỗi dòng ≤ 200 ký tự) → 1 máy < 7000 ký tự (cpapi giữ 12000 ký tự cuối)",
       len(tb) < 7000 and "err 499 " in tb and "err 400 " not in tb, len(tb))
    ck("chữ rỗng / máy không trả lời → chuỗi rỗng (cmd_diag tự báo 'máy không trả lời')", dt("") == "" and dt(None) == "")

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
