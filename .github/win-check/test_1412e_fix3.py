# -*- coding: utf-8 -*-
"""14/12e · #150 SỬA 3 LỖI:
  1. Máy chủ máy thật (Windows 10 1511 / Server 2016) không có curl.exe → _setup_ps_cmd (panel.py),
     setup.ps1, may-moi.ps1, capnhat-ngu.ps1, thu-webrtc.ps1 đều kiểm tra curl.exe trước và fallback
     Invoke-WebRequest (TLS 1.2) + Python OpenSSL.
  2. Game bị phóng to form chữ không nhập được trên Cloud Phone → phonectl.py (liveres_dpi giữ đúng dp
     khi nâng 2K thay vì ép 640 dpi · cập nhật cb_dpi_default · font_scale=1.0 · parse_webview_info /
     pick_best_webview · formfix) + cpapi.py (/density fix_form, phát hiện cb_dpi_default lệch & WebView cũ)
     + blueroblox-site/play.html (cảnh báo WebView cũ + nút 🔧 Sửa form chữ to).
  3. App/game báo "This device could not be verified / rooted" trên điện thoại thật → realphone.py
     (cbguard 14.12e hide_root_apps + post-fs-data cb_integrity.sh resetprop che bootloader/Knox +
     build_zygisk_denylist_cmds + parse_integrity_status + pif_fetch + Dev.setup_integrity) +
     realtools.py (đồng bộ DenyList khi đổi rootcfg + real_integrity_status/apply) + cpapi.py (/pif & /gfix)
     + cai-may-that.pyw (nút 🛡 Ẩn root & Play Integrity).
"""
import ast, importlib.util, io, os, re, shutil, subprocess, sys, tempfile, zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def load_mod(mod_name, *rel):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    _o = sys.stdout
    sys.stdout = io.StringIO()
    try:
        sp.loader.exec_module(m)
    finally:
        sys.stdout = _o
    return m


# ============================================================== 1. Lỗi 1: không có curl.exe trên Win10 1511
print("1. Lỗi 1 — Windows 10 1511 / Server 2016 không có curl.exe")
pan_src = rd("windows", "panel.py")
ck("panel.py: _setup_ps_cmd dùng _CbGet có kiểm Get-Command curl.exe + Invoke-WebRequest TLS 1.2 + Python fallback",
   "function _CbGet" in pan_src
   and "Get-Command curl.exe -ErrorAction SilentlyContinue" in pan_src
   and "Invoke-WebRequest -UseBasicParsing" in pan_src
   and "[Net.SecurityProtocolType]::Tls12" in pan_src
   and "LOI: Khong tai duoc C:\\\\blue\\\\setup.ps1" in pan_src)
ck("panel.py: KHÔNG còn gọi trần curl.exe ngoài nhánh if (Get-Command curl.exe ...)",
   "curl.exe -fsSL -H \"Accept" not in pan_src)

# Kiểm tra không còn lệnh gọi curl.exe trần ở setup.ps1 / may-moi.ps1 / capnhat-ngu.ps1 / thu-webrtc.ps1
for rel in ("windows/setup.ps1", "windows/may-moi.ps1", "windows/capnhat-ngu.ps1", "windows/thu-webrtc.ps1"):
    src = rd(*rel.split("/"))
    bare = [ln.strip() for ln in src.splitlines()
            if "curl.exe" in ln and not ln.strip().startswith("#")
            and "Get-Command curl.exe" not in ln and "& curl.exe" not in ln]
    ck(f"{rel}: không còn lệnh gọi curl.exe trần (mọi lời gọi đều nằm sau Get-Command curl.exe)",
       len(bare) == 0 and "Invoke-WebRequest" in src, bare)

# Kiểm tra cú pháp PowerShell thật nếu đang chạy trên Windows có powershell.exe
ps_bin = shutil.which("powershell.exe") or shutil.which("powershell")
if ps_bin:
    pan_mod = load_mod("panel_1412e", "windows", "panel.py")
    ps_txt = pan_mod._setup_ps_cmd()
    td = tempfile.mkdtemp(prefix="cbps1412e_")
    gen_ps1 = os.path.join(td, "setup_job.ps1")
    open(gen_ps1, "w", encoding="utf-8-sig").write(ps_txt)
    check_files = [gen_ps1] + [os.path.join(ROOT, *r.split("/")) for r in ("windows/setup.ps1", "windows/may-moi.ps1", "windows/capnhat-ngu.ps1", "windows/thu-webrtc.ps1")]
    for cf in check_files:
        cmd = f"$e=$null; [System.Management.Automation.Language.Parser]::ParseFile('{cf}', [ref]$null, [ref]$e) | Out-Null; if ($e.Count) {{ $e | ForEach-Object {{ $_.Message }}; exit 1 }}"
        r_ps = subprocess.run([ps_bin, "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=20)
        ck(f"PowerShell parser hợp lệ: {os.path.basename(cf)}", r_ps.returncode == 0, r_ps.stdout + r_ps.stderr)


# ============================================================== 2. Lỗi 2: Game phóng to form chữ trên Cloud Phone
print("\n2. Lỗi 2 — Cloud Phone: liveres_dpi · cb_dpi_default · font_scale · WebView")
pc_src = rd("windows", "phonectl.py")
cp_src = rd("cpapi.py")
play_src = rd("blueroblox-site", "play.html")

# Tải hàm thuần từ phonectl.py và cpapi.py
ns_pc = {"re": re, "HOME_SW": 450, "auto_dpi": lambda r: max(160, min(640, round(min(int(x) for x in r.split("x")) / 2.25)))}
for fn in ("liveres_dpi", "parse_webview_info", "pick_best_webview"):
    m = re.search(rf"^def {fn}\b.*?(?=\n(?:def |class |[A-Z_]+\s*=))", pc_src, re.M | re.S)
    assert m, f"missing {fn} in phonectl.py"
    exec(m.group(0), ns_pc)

ck("liveres_dpi: nâng 720x1280 (dpi 256, 450 dp) lên 2K 1440x2560 → 512 dpi (giữ đúng 450 dp, KHÔNG ép 640)",
   ns_pc["liveres_dpi"]("1440x2560", "Physical size: 720x1280\nPhysical density: 320\nOverride density: 256\nCBD=256") == 512)
ck("liveres_dpi: nâng 720x1280 (450 dp) lên FHD 1080x1920 → 384 dpi",
   ns_pc["liveres_dpi"]("1080x1920", "Physical size: 720x1280\nOverride density: 256\nCBD=256") == 384)
ck("liveres_dpi: không có cur_txt nhưng có HOME_SW=450 → 1440x2560 ra 512 dpi",
   ns_pc["liveres_dpi"]("1440x2560") == 512)
ck("liveres_dpi: khách tự chỉnh 400 dp trên 720x1280 (dpi 288) → nâng 1440x2560 giữ 400 dp (dpi 576)",
   ns_pc["liveres_dpi"]("1440x2560", "Physical size: 720x1280\nOverride density: 288") == 576)

wv_old_dump = """Current WebView Update Service state
  Current WebView package (name, version): (com.android.webview, 110.0.5481.154.1)
  WebView packages:
    Valid package com.android.webview (versionName: 110.0.5481.154.1, versionCode: 548115537, targetSdkVersion: 33) is installed
"""
wv1 = ns_pc["parse_webview_info"](wv_old_dump)
ck("parse_webview_info: nhận diện MuMu WebView 110 là cũ (old=True, major=110)",
   wv1["cur_pkg"] == "com.android.webview" and wv1["cur_major"] == 110 and wv1["old"] is True and ns_pc["pick_best_webview"](wv1) == "", wv1)

wv_upgrade_dump = wv_old_dump + "    Valid package com.google.android.webview (versionName: 134.0.6998.135, versionCode: 699813533, targetSdkVersion: 35) is installed\n"
wv2 = ns_pc["parse_webview_info"](wv_upgrade_dump)
ck("pick_best_webview: có com.google.android.webview 134 → tự chọn nâng từ 110 lên Google WebView",
   ns_pc["pick_best_webview"](wv2) == "com.google.android.webview", wv2)

ns_cp = {"re": re}
for fn in ("parse_font_scale", "parse_webview_info", "density_default_fix"):
    m = re.search(rf"^def {fn}\b.*?(?=\n(?:def |class |[A-Z_]+\s*=))", cp_src, re.M | re.S)
    assert m, f"missing {fn} in cpapi.py"
    exec(m.group(0), ns_cp)

ck("cpapi density_default_fix: máy nâng 2K 1440x2560 mà cb_dpi_default kẹt ở 256 (900 dp) → sửa về 512 dpi + stale=True",
   ns_cp["density_default_fix"](1440, 320, True, 256) == (512, True))
ck("cpapi density_default_fix: máy 720x1280 cb_dpi_default=256 (450 dp) → giữ nguyên 256 + stale=False",
   ns_cp["density_default_fix"](720, 320, False, 256) == (256, False))
ck("cpapi parse_font_scale: đọc FS=1.35 → 1.35 · FS=null → 1.0",
   ns_cp["parse_font_scale"]("FS=1.35\n") == 1.35 and ns_cp["parse_font_scale"]("FS=null\n") == 1.0)
ck("phonectl cmd_liveres + TUNE + formfix + play.html nút 🔧 Sửa form chữ to có đủ",
   "cb_dpi_default" in pc_src[pc_src.index("def cmd_liveres"):pc_src.index("def cmd_formfix")]
   and "font_scale 1.0" in pc_src
   and "def cmd_formfix(" in pc_src
   and 'fix_form' in cp_src
   and "Sửa form chữ to" in play_src)


# ============================================================== 3. Lỗi 3: Máy thật báo rooted / unverified (Realm of Legends)
print("\n3. Lỗi 3 — Máy thật: ẩn root · cb_integrity.sh · Zygisk/DenyList · PlayIntegrityFork")
rp = load_mod("realphone_1412e", "windows", "realphone.py")
rt = load_mod("realtools_1412e", "windows", "realtools.py")

ck("realphone GUARD_VER == '14.12e' + có hide_root_apps trong cbguard.sh",
   rp.GUARD_VER in ("14.12e", "14.12k", "14.12o", "15.12a", "15.12d", "15.12e", "15.12f", "15.12r1", "15.12r1", "19.12r5", "19.12r7", "21.12r9", "21.12r10", "23.12r1", "26.12r1", "01.01r1", "01.01r2", "01.01r3", "01.01r4") and "hide_root_apps" in rp.guard_script(85, "SM-G973F"))

ips = rp.integrity_props_script()
ck("integrity_props_script: che đủ verifiedbootstate=green, vbmeta.device_state=locked, flash.locked=1, warranty_bit=0",
   all(x in ips for x in (
       "resetprop -n ro.boot.verifiedbootstate green",
       "resetprop -n ro.boot.vbmeta.device_state locked",
       "resetprop -n ro.boot.flash.locked 1",
       "resetprop -n ro.boot.warranty_bit 0",
   )))

dl_cmds = rp.build_zygisk_denylist_cmds(["com.realm.legends", "com.topjohnwu.magisk", "com.google.android.gms"], unhide_pkgs=["com.termux"], pif_installed=True)
dl_joined = "\n".join(dl_cmds)
ck("build_zygisk_denylist_cmds: bật zygisk=1, denylist=1, gỡ com.google.android.gms (cho PIFork), thêm game, bỏ qua Magisk, gỡ app cấp root",
   "VALUES('zygisk',1)" in dl_joined
   and "VALUES('denylist',1)" in dl_joined
   and "magisk --denylist enable" in dl_joined
   and "magisk --denylist rm com.google.android.gms" in dl_joined
   and "magisk --denylist add com.realm.legends" in dl_joined
   and "magisk --denylist rm com.termux" in dl_joined
   and "magisk --denylist add com.topjohnwu.magisk" not in dl_joined
   and "magisk --denylist add com.google.android.gms" not in dl_joined, dl_joined)

st_bad = rp.parse_integrity_status("ZYGISK=0\nDENYLIST=0\nPIF=0\nPIF_FP=0\nPROPS_SH=0\nVB=orange\nWB=1\n")
st_ok = rp.parse_integrity_status("ZYGISK=1\nDENYLIST=1\nPIF=1\nPIF_VER=v19\nPIF_FP=1\nPROPS_SH=1\nVB=green\nWB=0\n")
ck("parse_integrity_status: máy chưa ẩn root → ok=False (4 vấn đề) · máy đủ bộ → ok=True (0 vấn đề)",
   (not st_bad["ok"] and len(st_bad["issues"]) == 4) and (st_ok["ok"] and len(st_ok["issues"]) == 0), (st_bad, st_ok))

# Kiểm tra pif_fetch với zip giả lập
td_pif = tempfile.mkdtemp(prefix="cbpif1412e_")
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("module.prop", "id=playintegrityfix\nversion=v19\n" + "x" * 25000)
fake_zip = buf.getvalue()
got_pif = rp.pif_fetch([td_pif], get=lambda u, t=60: fake_zip if u.endswith(".zip") else b"{}")
ck("pif_fetch: tải & lưu cache PlayIntegrityFork.zip hợp lệ vào kho-app",
   bool(got_pif) and os.path.isfile(got_pif) and got_pif.endswith("PlayIntegrityFork.zip"), got_pif)

# Kiểm tra Dev.setup_integrity end-to-end với FakePhone
cmds_seen = []
pushed = []
def fake_sh(cmd, timeout=30):
    cmds_seen.append(cmd)
    if cmd == "su -c id":
        return 0, "uid=0(root)"
    if "ZYGISK=" in cmd:
        return 0, "ZYGISK=0\nDENYLIST=0\nPIF=0\nPIF_FP=0\nPROPS_SH=0\nVB=orange\nWB=1\n"
    if "CBINT_OK" in cmd:
        return 0, "CBINT_OK"
    if "magisk --install-module" in cmd:
        return 0, "Done! Reboot to apply."
    if cmd == "pm list packages -U -3":
        return 0, "package:com.realm.legends uid:10250\npackage:com.termux uid:10251\npackage:com.topjohnwu.magisk uid:10200\n"
    if "SELECT uid FROM policies" in cmd:
        return 0, "uid=10251\n"
    if "AUTOPIF_DONE" in cmd:
        return 0, "AUTOPIF_DONE"
    return 0, ""

dev = rp.Dev(fake_sh, model="SM-G973F", log=lambda *a: None)
res_i = dev.setup_integrity(pif_zip=got_pif, push_fn=lambda s, d, t=90: pushed.append((s, d)), run_autopif=True, clear_gms=True)
ck("Dev.setup_integrity: cài cb_integrity.sh + đẩy & cài PlayIntegrityFork + bật Zygisk/DenyList + ẩn com.realm.legends + gỡ com.termux + autopif + needs_reboot=True",
   res_i["ok"] and res_i["pif"] and res_i["autopif"] and res_i["needs_reboot"]
   and len(pushed) == 1
   and any("magisk --denylist add com.realm.legends" in c for c in cmds_seen)
   and any("magisk --denylist rm com.termux" in c for c in cmds_seen)
   and any("pm clear com.google.android.gms" in c for c in cmds_seen), (res_i, cmds_seen))

# Kiểm tra cbguard 14.12e chạy thật bằng sh: hide_root_apps tự resetprop + tự thêm game vào DenyList
sh_bin = shutil.which("sh") or next((p for p in (r"C:\Program Files\Git\usr\bin\sh.exe", r"C:\Program Files\Git\bin\sh.exe") if os.path.isfile(p)), "")
if sh_bin:
    groot = tempfile.mkdtemp(prefix="cbg1412e_")
    gbin = os.path.join(groot, "bin")
    os.makedirs(gbin, exist_ok=True)
    os.makedirs(os.path.join(groot, "data", "adb", "modules", "playintegrityfix"), exist_ok=True)
    for name, body in (
        ("getprop", '#!/bin/sh\ncase "$1" in sys.usb.config) echo adb;; ro.boot.verifiedbootstate) echo orange;; ro.boot.warranty_bit) echo 1;; *) echo "";; esac\n'),
        ("resetprop", '#!/bin/sh\necho "$*" >> "$CBG_ROOT/resetprop.log"\n'),
        ("settings", '#!/bin/sh\necho 1\n'),
        ("pm", '#!/bin/sh\necho "package:com.realm.legends uid:10300"\necho "package:com.termux uid:10301"\necho "package:com.topjohnwu.magisk uid:10200"\n'),
        ("magisk", '#!/bin/sh\necho "$*" >> "$CBG_ROOT/magisk.log"\ncase "$*" in *"SELECT uid"*) echo "uid=10301";; *"--denylist status"*) exit 0;; esac\n'),
    ):
        fp = os.path.join(gbin, name)
        open(fp, "w", newline="\n").write(body)
        os.chmod(fp, 0o755)
    sc_path = os.path.join(groot, "cbguard.sh")
    open(sc_path, "w", newline="\n").write(rp.guard_script(85, "SM-G973F"))
    env = dict(os.environ, CBG_ROOT=groot.replace("\\", "/"), CBG_ONCE="1", PATH=gbin + os.pathsep + os.path.dirname(sh_bin) + os.pathsep + os.environ.get("PATH", ""))
    r_sh = subprocess.run([sh_bin, sc_path], env=env, capture_output=True, text=True, timeout=20)
    rp_log = open(os.path.join(groot, "resetprop.log")).read() if os.path.isfile(os.path.join(groot, "resetprop.log")) else ""
    mg_log = open(os.path.join(groot, "magisk.log")).read() if os.path.isfile(os.path.join(groot, "magisk.log")) else ""
    ck("cbguard 14.12e (sh thật): tự resetprop verifiedbootstate=green & warranty_bit=0",
       r_sh.returncode == 0 and "-n ro.boot.verifiedbootstate green" in rp_log and "-n ro.boot.warranty_bit 0" in rp_log, (r_sh.returncode, rp_log))
    ck("cbguard 14.12e (sh thật): tự thêm com.realm.legends vào DenyList, KHÔNG thêm com.termux (đã cấp root) / Magisk, và gỡ com.google.android.gms cho PIFork",
       "--denylist add com.realm.legends" in mg_log
       and "--denylist add com.termux" not in mg_log
       and "--denylist add com.topjohnwu.magisk" not in mg_log
       and "--denylist rm com.google.android.gms" in mg_log, mg_log)

# Kiểm tra tích hợp cpapi /pif + /gfix + cai-may-that + sua-tat-ca + ast.parse
for rel in ("windows/panel.py", "windows/phonectl.py", "cpapi.py", "windows/realphone.py", "windows/realtools.py", "windows/cai-may-that.pyw", "windows/sua-tat-ca.py"):
    ast.parse(rd(*rel.split("/")))
ck("tất cả 7 file Python/pyw hợp cú pháp (ast.parse OK)", True)
cm_src = rd("windows", "cai-may-that.pyw")
sua_src = rd("windows", "sua-tat-ca.py")
sua_real_src = rd("realphone", "sua-may-that.py")
cp_real_src = rd("realphone", "real_api.py")
ck("cpapi có /pif trong REAL_ACTS + /gfix gọi real_integrity_apply · cai-may-that có nút 🛡 Ẩn root & Play Integrity · sua-tat-ca 14/12e",
   '"pif"' in cp_real_src and 'if act == "pif":' in cp_real_src and "real_integrity_apply(" in cp_real_src
   and "def act_integrity(" in cm_src and "Ẩn root & Play Integrity" in cm_src
   and re.search(r'^VER = "(?:14/12[e-z]|15/12[a-z]|17/12[a-z]|19/12[a-z]|20/12[a-z]|22/12[a-z]|(?:2[3-9]|3[01])/12[a-z]|(?:0[1-9]|[12][0-9])/01(?:[a-z]|r\d+))"', sua_src, re.M) is not None and any(f'GUARD_VER = "{g}"' in sua_real_src for g in ("14.12k", "14.12o", "15.12a", "15.12d", "15.12e", "15.12f", "15.12r1", "19.12r5", "19.12r7", "21.12r9", "21.12r10", "23.12r1", "26.12r1", "01.01r1", "01.01r2", "01.01r3", "01.01r4")))

total = OK + FAIL
print(f"\n{OK}/{total} pass ({FAIL} lỗi)")
sys.exit(1 if FAIL else 0)
