# -*- coding: utf-8 -*-
"""10/12f — 🪶 MÁY NHẸ 2 (chủ shop: chỉ giữ CH Play + Chrome cho khách dùng, tắt app hệ thống không cần thiết cho máy đỡ nặng).
   Kiểm:
   1. LITE2_PKGS ∩ LITE2_KEEP = ∅ · không gói CloudBlue · CH Play / GMS / GSF / Chrome / WebView / Play Games / launcher / IME không bị tắt
   2. lite2_plan(...): chỉ gói hệ thống đang bật, bỏ app ở màn trước, browser chỉ tắt khi chrome_on=True
   3. LITE2_SH: dấu .br_lite2 + .br_lite2_off, pm disable-user --user 0, .cb_lite2, không pm uninstall, không cached_apps_freezer · chạy thật trong sh giả
   4. TUNE chứa LITE2_SH và kết thúc bằng chmod 666 /dev/tun · PERM_SH chứa LITE2_SH và kết thúc ; true
   5. lệnh phonectl lite [TÊN…] [--all] [--dry] [--undo] [--force] · bỏ máy thật / kind == "gpu"
   6. phát hành 10/12f (PCTL_SUB, sua-tat-ca VER / FILES / MARK_RUN / MUST, guard MUST)
   Chạy: python3 .github/win-check/test_1012f_lite.py"""
import ast, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:1500], flush=True)


PCS = open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read()
SUA = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
GRD = open(os.path.join(ROOT, ".github", "guard", "check.py"), encoding="utf-8").read()
PCM = ast.parse(PCS)


def pick(names, g):
    for node in PCM.body:
        if isinstance(node, (ast.FunctionDef, ast.Assign)) and (getattr(node, "name", None) in names or
                                                               (isinstance(node, ast.Assign) and any(getattr(t, "id", "") in names for t in node.targets))):
            exec(compile(ast.Module(body=[node], type_ignores=[]), "phonectl.py", "exec"), g)
    return g


G = {}
pick({"BROWSERS", "PLAY_FREE_SH", "LITE2_PKGS", "LITE2_BROWSERS", "LITE2_KEEP", "LITE2_SH", "STORE_ON_SH", "CLONE_BOOT_SH", "lite2_plan", "PERM_SH", "TUNE"}, G)
PKGS = G["LITE2_PKGS"]
BRW = G["LITE2_BROWSERS"]
KEEP = G["LITE2_KEEP"]
SH_STR = G["LITE2_SH"]
PLAN = G["lite2_plan"]
PERM = G["PERM_SH"]
TUNE = G["TUNE"]

# ============================================================== 1. danh sách giữ / tắt
print("1. danh sách LITE2_PKGS & LITE2_KEEP")
ck("LITE2_PKGS là tuple không rỗng · không trùng lặp", isinstance(PKGS, tuple) and len(PKGS) >= 60 and len(PKGS) == len(set(PKGS)), len(PKGS))
ck("LITE2_PKGS ∩ LITE2_KEEP = ∅ (và LITE2_BROWSERS ∩ LITE2_KEEP = ∅)", not (set(PKGS) & set(KEEP)) and not (set(BRW) & set(KEEP)),
   (set(PKGS) & set(KEEP), set(BRW) & set(KEEP)))
ck("không gói nào bắt đầu vn.cloudblue hoặc shop.blueroblox",
   not any(p.startswith(("vn.cloudblue", "shop.blueroblox")) for p in PKGS + BRW))
MUST_KEEP = ("com.android.vending", "com.google.android.gms", "com.google.android.gsf", "com.android.chrome",
             "com.android.chromium", "com.google.android.webview", "com.android.webview", "com.google.android.play.games",
             "app.lawnchair", "com.android.settings", "com.android.systemui", "com.android.inputmethod.latin",
             "com.android.gallery3d")        # chọn ảnh trên Android 9 / 12 (chưa có photopicker)
ck("mọi gói lõi (CH Play / GMS / GSF / Chrome / WebView / Play Games / launcher / IME) nằm trong LITE2_KEEP và không trong LITE2_PKGS",
   all(p in KEEP and p not in PKGS for p in MUST_KEEP), [p for p in MUST_KEEP if p not in KEEP or p in PKGS])
ck("có assert kiểm giao rỗng lúc nạp phonectl.py", "assert not (set(LITE2_PKGS) & LITE2_KEEP)" in PCS)

# ============================================================== 2. lite2_plan
print("\n2. hàm thuần lite2_plan(...)")
sys_sample = [
    "package:com.android.camera2", "package:com.android.deskclock", "package:com.mumu.store",
    "package:com.nemu.oaidmanager", "package:com.android.browser", "package:org.chromium.browser",
    "package:com.android.vending", "package:com.google.android.gms", "package:com.google.android.gsf",
    "package:com.android.chrome", "package:com.google.android.webview", "package:com.android.webview",
    "package:com.google.android.play.games", "package:vn.cloudblue.launcher", "package:shop.blueroblox.app",
    "package:com.roblox.client",
]
p1 = PLAN(sys_sample, focus="", chrome_on=True)
ck("tắt đúng app hệ thống trong LITE2_PKGS + browser khi chrome_on=True · không đụng Play / GMS / GSF / Chrome / WebView / Play Games / CloudBlue / game",
   set(p1) == {"com.android.camera2", "com.android.deskclock", "com.nemu.oaidmanager", "com.android.browser", "org.chromium.browser"}, p1)
p2 = PLAN(sys_sample, focus="", chrome_on=False)
ck("chrome_on=False → GIỮ trình duyệt mặc định (không tắt com.android.browser / org.chromium.browser)",
   "com.android.browser" not in p2 and "org.chromium.browser" not in p2 and "com.android.camera2" in p2, p2)
p3 = PLAN(sys_sample, focus="  mCurrentFocus=Window{1234 u0 com.android.camera2/.CameraActivity}", chrome_on=True)
ck("bỏ qua app đang ở màn trước (mCurrentFocus)", "com.android.camera2" not in p3 and "com.android.deskclock" in p3, p3)
p3b = PLAN(["com.android.camera", "com.android.camera2"], focus="  mCurrentFocus=Window{1234 u0 com.android.camera2/.Main}", chrome_on=False)
ck("focus com.android.camera2/ không bỏ nhầm com.android.camera", p3b == ["com.android.camera"], p3b)
p4 = PLAN(["com.android.deskclock"], focus="", chrome_on=True)
ck("gói không có trong tập hệ thống đang bật (vd chỉ là app khách cài / đã tắt) → không nằm trong kết quả", p4 == ["com.android.deskclock"], p4)
ck("tập rỗng → danh sách rỗng", PLAN([], focus="", chrome_on=True) == [])

# ============================================================== 3. LITE2_SH + TUNE + PERM_SH
print("\n3. LITE2_SH · TUNE · PERM_SH")
ck("LITE2_SH có dấu .br_lite2, .br_lite2_off, pm disable-user --user 0, .cb_lite2",
   all(x in SH_STR for x in ("/data/local/tmp/.br_lite2", "/data/local/tmp/.br_lite2_off", "pm disable-user --user 0", "/data/local/tmp/.cb_lite2")))
ck("LITE2_SH KHÔNG có pm uninstall, KHÔNG có cached_apps_freezer",
   "pm uninstall" not in SH_STR and "cached_apps_freezer" not in SH_STR)
ck("TUNE chứa LITE2_SH và vẫn kết thúc bằng chmod 666 /dev/tun",
   SH_STR in TUNE and TUNE.rstrip().endswith("chmod 666 /dev/tun"))
ck("PERM_SH chứa LITE2_SH và kết thúc bằng ; true",
   SH_STR in PERM and PERM.rstrip().endswith("; true"))

SH = shutil.which("sh") or shutil.which("bash")
if SH:
    r = subprocess.run([SH, "-n", "-c", SH_STR], capture_output=True, text=True, timeout=20)
    ck("LITE2_SH đúng cú pháp sh", r.returncode == 0, r.stderr)
    # chạy thử LITE2_SH trong sh với pm / dumpsys / settings / bmgr giả
    td = tempfile.mkdtemp(prefix="lite2-sh-")
    try:
        td_sh = td.replace("\\", "/")
        sh_local = SH_STR.replace("/data/local/tmp", td_sh)
        stub = (
            "dumpsys() { echo '  mCurrentFocus=Window{1 u0 com.android.camera2/.Cam}'; }; "
            "pm() { "
            "  if [ \"$1 $2 $3 $4\" = 'list packages -s -e' ]; then "
            "    case \"$5\" in com.android.camera2|com.android.deskclock|com.mumu.store|com.android.browser) echo \"package:$5\";; esac; return 0; "
            "  fi; "
            "  if [ \"$1 $2 $3\" = 'list packages -e' ] && [ \"$4\" = com.android.chrome ]; then "
            "    [ \"$HAS_CHR\" = 1 ] && echo 'package:com.android.chrome'; return 0; "
            "  fi; "
            "  if [ \"$1 $2 $3\" = 'disable-user --user 0' ]; then echo \"DIS:$4\" >&3; return 0; fi; "
            "  return 1; "
            "}; settings() { :; }; bmgr() { :; }; "
        )
        r1 = subprocess.run([SH, "-c", stub + "exec 3>&1; " + sh_local], capture_output=True, text=True,
                            env=dict(os.environ, HAS_CHR="1"), timeout=30)
        dis1 = [ln[4:] for ln in (r1.stdout or "").splitlines() if ln.startswith("DIS:")]
        cb1 = open(os.path.join(td, ".cb_lite2"), encoding="utf-8").read().split() if os.path.isfile(os.path.join(td, ".cb_lite2")) else []
        ck("chạy LITE2_SH trong sh giả: tắt deskclock + browser (có Chrome), GIỮ mumu.store (10/12z), BỎ camera2 (đang mở), ghi .cb_lite2 + .br_lite2",
           set(dis1) == {"com.android.deskclock", "com.android.browser"}
           and set(cb1) == set(dis1) and os.path.isfile(os.path.join(td, ".br_lite2")), (dis1, cb1, r1.stderr))
        r2 = subprocess.run([SH, "-c", stub + "exec 3>&1; " + sh_local], capture_output=True, text=True,
                            env=dict(os.environ, HAS_CHR="1"), timeout=30)
        ck("lượt 2 có dấu .br_lite2 → bỏ qua ngay (không tắt lại)", not (r2.stdout or "").strip(), r2.stdout)
        os.remove(os.path.join(td, ".br_lite2"))
        open(os.path.join(td, ".br_lite2_off"), "w").close()
        r3 = subprocess.run([SH, "-c", stub + "exec 3>&1; " + sh_local], capture_output=True, text=True,
                            env=dict(os.environ, HAS_CHR="1"), timeout=30)
        ck("sau --undo (có .br_lite2_off) → LITE2_SH bỏ qua, không tắt lại", not (r3.stdout or "").strip(), r3.stdout)
    finally:
        shutil.rmtree(td, ignore_errors=True)

# ============================================================== 4. lệnh phonectl lite
print("\n4. lệnh phonectl lite (argparse + cmd_lite)")
ck("argparse có lệnh con 'lite' với --dry / --undo / --all / --force",
   'add_parser("lite")' in PCS and 'lt.add_argument("--dry"' in PCS and 'lt.add_argument("--undo"' in PCS
   and 'lt.add_argument("--all"' in PCS and 'lt.add_argument("--force"' in PCS and 'lt.set_defaults(f=cmd_lite)' in PCS)
cmd_lite_src = PCS[PCS.find("def cmd_lite(a):"):PCS.find("def cmd_lite(a):") + 2600]
ck("cmd_lite bỏ máy thật / kind == 'gpu' · --undo tạo dấu .br_lite2_off và bật lại bằng pm enable --user 0",
   '"gpu"' in cmd_lite_src and ".br_lite2_off" in cmd_lite_src and "pm enable --user 0" in cmd_lite_src and "lite2_plan(" in cmd_lite_src)

# ============================================================== 5. phát hành 10/12f
print("\n5. phát hành 10/12f")
def gen(s):
    m = re.search(r"cb-gen:\s*(\d+)", s); return int(m.group(1)) if m else 0
ck("phonectl PCTL_SUB 10/12f · cb-gen ≥ 2026121006", re.search(r'^PCTL_SUB = "10/12j"', PCS, re.M) and gen(PCS) >= 2026121006)
ck("sua-tat-ca VER 10/12f · cb-gen ≥ 2026121006 · FILES + MARK_RUN · lịch sử 10/12f",
   re.search(r'^VER = "(10/12[f-j]|12/12[cfhij]|13/12[ab]|14/12[a-z]|15/12[a-z]|17/12[a-z]|19/12[a-z]|20/12[a-z]|22/12[a-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"', SUA, re.M) and gen(SUA) >= 2026121006
   and """("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "10/12j"', None)""" in SUA
   and '("cpapi.py", "cpapi.py", "cpapi bản 10/12j", "cpapi")' in SUA
   and '"cpapi": "cpapi bản 10/12j"' in SUA
   and "#        10/12f — 🪶" in SUA)
ck("MUST (sua-tat-ca + guard) có def lite2_plan(",
   '"def lite2_plan("' in SUA and '"def lite2_plan("' in GRD)
ck("không lộ khoá bí mật trong mã mới", not re.search(r"sb_secret_[A-Za-z0-9]{20,}|sbp_[A-Za-z0-9]{20,}", PCS + SUA))

print(f"\n== {OK[0]} đạt · {OK[1] - OK[0]} hỏng")
sys.exit(0 if OK[0] == OK[1] else 1)
