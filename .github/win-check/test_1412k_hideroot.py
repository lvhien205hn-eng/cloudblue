# -*- coding: utf-8 -*-
"""14/12k · #165 · Kiểm tra toàn diện bản sửa dứt điểm Ẩn root & Play Integrity cho máy thật:
  1. realphone.py:
     - GUARD_VER == '14.12k' · cbguard.sh & cb_integrity.sh che đủ bootloader/Knox/recovery/debug/tags/type/SELinux + gỡ cả GMS & Vending khỏi DenyList khi có PIFork
     - model_root_via_recovery nhận cả SM_G973F (dấu gạch dưới từ adb devices -l) và phần cứng Exynos 9820 / beyond* (Box P30 đổi model)
     - parse_pkg_processes trích đúng tiến trình phụ từ dumpsys package · build_zygisk_denylist_cmds thêm cả tiến trình phụ & gỡ cả com.android.vending
     - build_pif_prop + pif_prop_ok + pif_prop_fetch sinh đúng custom.pif.prop (spoofProvider=1, first_api <= 34, ro.board.first_api_level=32) & lưu cache kho-app
     - parse_integrity_status kiểm tra trung thực cả máy đã root (Zygisk/DenyList/PIF/PIF_STAGE/PIF_FP/spoofProvider=0 không TrickyStore/Magisk app lộ/boot.mode=recovery/ro.debuggable=1)
       lẫn máy chưa root (phân biệt ROM gốc sạch vs máy mở bootloader/ROM tuỳ biến Box P30 cần nạp Magisk)
     - Dev._root_mode hỗ trợ su -c, direct, su 0, và full-path su (/debug_ramdisk/su, /data/adb/ksu/bin/su, ...)
     - Dev.hide_magisk_manager sao lưu APK vào /data/adb/cb_magisk_bak.apk rồi gỡ gói com.topjohnwu.magisk khỏi PackageManager
     - Dev.setup_integrity: đẩy custom.pif.prop vào cả modules & modules_update, tôn trọng TrickyStore, chạy killpi, ẩn Magisk app, trả ok trung thực (không báo OK giả khi thiếu vân tay/lỗi resetprop)
  2. realtools.py:
     - real_az_all tải sẵn custom.pif.prop 1 lần trên máy chủ · dùng `reboot recovery` (không phải plain `reboot`) cho Galaxy S10 / Exynos 9820 · chẩn đoán & báo rõ máy chưa root nhưng lộ bootloader mở (unrooted_leaks)
  3. cloudphoned.py, cpapi.py, cai-may-that.pyw, play.html, index.html, sua-tat-ca.py:
     - cloudphoned.real_do_pif tự reboot recovery cho S10 + kiểm lại kết quả thật sau khởi động lại
     - cpapi /pif hỗ trợ reboot=True (recovery trên S10) + hide_magisk_app
     - play.html (web-3.64) có hộp chẩn đoán & nút 🛡 Ẩn root & Play Integrity (1 chạm) trong #rootdlg
     - index.html có nút 🛡 Ẩn root trực tiếp trên từng thẻ máy thật
     - sua-tat-ca.py VER == '14/12k' · cb-gen >= 2026121410 · mọi FILES mark & MUST khớp 100%
"""
import ast, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, zipfile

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


print("=== 14/12k · #165 Sửa dứt điểm Ẩn root & Play Integrity máy thật ===")
rp = load_mod("realphone_1412k", "windows", "realphone.py")
rt = load_mod("realtools_1412k", "windows", "realtools.py")
sua = load_mod("sua_1412k", "realphone", "sua-may-that.py")

# 1. Cú pháp AST toàn bộ file chạm tới
for rel in ("windows/realphone.py", "windows/realtools.py", "windows/cai-may-that.pyw", "realphone/sua-may-that.py", "realphone/real_daemon.py", "realphone/real_api.py"):
    ast.parse(rd(*rel.split("/")), rel)
ck("1. AST hợp lệ cho 6 file Python/pyw", True)

# 2. model_root_via_recovery (kể cả SM_G973F gạch dưới & Box P30 đổi model trên phần cứng exynos9820/beyond*)
ck("2. model_root_via_recovery nhận SM-G973F, SM_G973F và Armor-33-Pro trên board exynos9820/beyond1",
   rp.model_root_via_recovery("SM-G973F")
   and rp.model_root_via_recovery("SM_G973F")
   and rp.model_root_via_recovery("Armor-33-Pro", "exynos9820")
   and rp.model_root_via_recovery("Armor-34-Pro", "beyond1lte")
   and not rp.model_root_via_recovery("SM-G960F", "exynos9810"))

# 3. cb_integrity.sh & cbguard.sh 14.12k che đủ mọi thuộc tính nhạy cảm
ips = rp.integrity_props_script()
gsh = rp.guard_script(85, "SM_G973F")
ck("3a. GUARD_VER == '14.12k+' & cb_integrity.sh che đủ bootloader, Knox, S10 recovery, debuggable, secure, selinux, compact",
   rp.GUARD_VER in ("14.12k", "14.12o", "15.12a", "15.12d", "15.12e", "15.12f", "15.12r1", "19.12r5", "19.12r7", "21.12r9", "21.12r10", "23.12r1", "26.12r1", "01.01r1", "01.01r2", "01.01r3", "01.01r4")
   and (("cb_integrity 14.12k" in ips or "cb_integrity 14.12o" in ips or "cb_integrity 15.12r1" in ips) or ("cb_integrity 14.12o" in ips or "cb_integrity 15.12r1" in ips))
   and all(x in ips for x in (
       "resetprop -n ro.boot.verifiedbootstate green",
       "resetprop -n vendor.boot.verifiedbootstate green",
       "resetprop -n ro.boot.vbmeta.device_state locked",
       "resetprop -n ro.boot.flash.locked 1",
       "resetprop -n ro.boot.warranty_bit 0",
       "resetprop -n ro.debuggable 0",
       "resetprop -n ro.secure 1",
       "resetprop -n ro.adb.secure 1",
       'resetprop -n ro.boot.mode unknown',
       'resetprop -n ro.bootmode unknown',
       "resetprop --compact",
   )))
ck("3b. cbguard.sh 14.12k dùng RB=reboot,recovery cho SM_G973F & gỡ cả com.android.vending khi có PIFork",
   "RB=reboot,recovery" in gsh
   and "magisk --denylist rm com.android.vending" in gsh
   and "resetprop -n ro.debuggable 0" in gsh
   and "resetprop -n ro.boot.mode unknown" in gsh)

# 4. parse_pkg_processes + build_zygisk_denylist_cmds (tiến trình phụ + GMS/Vending theo pif_installed)
dmp_sample = """
  Package [com.realm.legends] (12345):
    userId=10250
    processName=com.realm.legends
    Service{abc com.realm.legends/.AntiCheatSvc processName=com.realm.legends:guard}
    Provider{def com.realm.legends/.InitProv processName=com.realm.legends:remote}
  Package [com.other.app] (99999):
    processName=com.other.app:bg
"""
procs = rp.parse_pkg_processes(dmp_sample, ["com.realm.legends"])
ck("4a. parse_pkg_processes trích đúng tiến trình phụ của game",
   procs == {"com.realm.legends": ["com.realm.legends:guard", "com.realm.legends:remote"]}, procs)

dl_pif = "\n".join(rp.build_zygisk_denylist_cmds(["com.realm.legends", "com.android.vending"], unhide_pkgs=["com.termux"], pif_installed=True, hide_procs=procs))
dl_nopif = "\n".join(rp.build_zygisk_denylist_cmds(["com.realm.legends"], pif_installed=False))
ck("4b. build_zygisk_denylist_cmds (có PIF): gỡ cả GMS & Vending, thêm game + 2 tiến trình phụ, gỡ app root",
   "magisk --denylist rm com.google.android.gms" in dl_pif
   and "magisk --denylist rm com.android.vending" in dl_pif
   and "magisk --denylist add com.realm.legends " not in dl_pif.split("\n")[0]
   and "magisk --denylist add com.realm.legends com.realm.legends:guard" in dl_pif
   and "magisk --denylist add com.realm.legends com.realm.legends:remote" in dl_pif
   and "magisk --denylist rm com.termux" in dl_pif, dl_pif)
ck("4c. build_zygisk_denylist_cmds (chưa có PIF): thêm com.google.android.gms.unstable & com.android.vending vào DenyList",
   "magisk --denylist add com.google.android.gms com.google.android.gms.unstable" in dl_nopif
   and "magisk --denylist add com.android.vending" in dl_nopif, dl_nopif)

# 5. build_pif_prop & pif_prop_fetch (mock Google endpoints -> ưu tiên Pixel first_api <= 34 & spoofProvider=1)
prop_txt = rp.build_pif_prop("Pixel 7", "panther_beta", "panther", "ZP11.261016.008", "16754936", "2026-11-05", first_api=33, spoof_provider=True, canary_id="canary-202611")
ck("5a. build_pif_prop sinh custom.pif.prop đúng chuẩn PlayIntegrityFork v19 (spoofProvider=1, ro.board.first_api_level=32)",
   rp.pif_prop_ok(prop_txt)
   and "spoofProvider=1" in prop_txt
   and "spoofBuild=1" in prop_txt
   and "spoofProps=1" in prop_txt
   and "ro.board.first_api_level=32" in prop_txt
   and "FINGERPRINT=google/panther_beta/panther:CANARY/ZP11.261016.008/16754936:user/release-keys" in prop_txt)

td_pif = tempfile.mkdtemp(prefix="cbpif1412k_")
def _fake_google_get(u, timeout=20, headers=None):
    if u.endswith("/about/versions"):
        return b'<a href="/about/versions/18">18</a>'
    if u.endswith("/about/versions/18"):
        return b'<a href="/about/versions/18/download-ota">OTA</a>'
    if u.endswith("/download-ota"):
        return b'<tr id="frankel"><td>Pixel 10</td></tr><tr id="panther"><td>Pixel 7</td></tr>'
    if "flash.android.com" in u:
        return b'<body data-client-config="foo;FAKEKEY123&bar">'
    if "content-flashstation-pa.googleapis.com" in u:
        assert "product=panther_beta" in u, f"Phải ưu tiên panther (API 33) trước frankel (API 36), nhận: {u}"
        return json.dumps({"flashstationBuild": [{
            "releaseCandidateName": "ZP11.261016.008",
            "buildId": "16754936",
            "previewMetadata": {"id": "canary-202611", "canary": True},
        }]}).encode("utf-8")
    if "security/bulletin/pixel" in u:
        return b"<tr><td>2026-11-05</td></tr>"
    return b""

got_prop = rp.pif_prop_fetch([td_pif], get=_fake_google_get)
ck("5b. pif_prop_fetch ưu tiên Pixel API <= 34, lưu cache custom.pif.prop hợp lệ với spoofProvider=1",
   bool(got_prop) and os.path.isfile(got_prop)
   and "MODEL=Pixel 7" in open(got_prop, encoding="utf-8").read()
   and "SECURITY_PATCH=2026-11-05" in open(got_prop, encoding="utf-8").read()
   and "spoofProvider=1" in open(got_prop, encoding="utf-8").read(), got_prop)

# 6. parse_integrity_status: kiểm đủ ca lỗi thật
st_sp0 = rp.parse_integrity_status("ROOTED=1\nZYGISK=1\nDENYLIST=1\nPIF=1\nPIF_FP=1\nPIF_SP=0\nTRICKY=0\nPROPS_SH=1\nVB=green\nWB=0\nMAGISK_APP=0\n")
ck("6a. parse_integrity_status bắt được bẫy spoofProvider=0 khi không có TrickyStore",
   not st_sp0["ok"] and any("spoofProvider=0" in x for x in st_sp0["issues"]), st_sp0)

st_sp0_ts = rp.parse_integrity_status("ROOTED=1\nZYGISK=1\nDENYLIST=1\nPIF=1\nPIF_FP=1\nPIF_SP=0\nTRICKY=1\nPROPS_SH=1\nVB=green\nWB=0\nMAGISK_APP=0\n")
ck("6b. parse_integrity_status cho qua spoofProvider=0 khi CÓ TrickyStore",
   st_sp0_ts["ok"], st_sp0_ts)

st_mg_vis = rp.parse_integrity_status("ROOTED=1\nZYGISK=1\nDENYLIST=1\nPIF=1\nPIF_FP=1\nPIF_SP=1\nTRICKY=0\nPROPS_SH=1\nVB=green\nWB=0\nMAGISK_APP=1\nBOOT_MODE=recovery\nDBG=1\n")
ck("6c. parse_integrity_status bắt đủ app Magisk còn lộ + boot.mode=recovery + ro.debuggable=1",
   not st_mg_vis["ok"]
   and any("com.topjohnwu.magisk" in x for x in st_mg_vis["issues"])
   and any("boot.mode=recovery" in x and "ro.debuggable=1" in x for x in st_mg_vis["issues"]), st_mg_vis)

st_unroot_clean = rp.parse_integrity_status("ROOTED=0\nVB=green\nWB=0\nVBMETA=locked\nFLASH_LOCK=1\nDBG=0\nTAGS=release-keys\nTYPE=user\nMAGISK_APP=0\nSU_PATHS=\n")
st_unroot_p30 = rp.parse_integrity_status("ROOTED=0\nVB=orange\nWB=1\nVBMETA=unlocked\nFLASH_LOCK=0\nDBG=1\nTAGS=test-keys\nTYPE=userdebug\nHW=exynos9820\nMODEL=Armor-33-Pro\nMAGISK_APP=0\nSU_PATHS=\n")
ck("6d. parse_integrity_status (máy chưa root): phân biệt ROM gốc sạch (ok=True, clean_stock=True) vs Box P30 mở bootloader/test-keys (ok=False + gợi ý nạp Magisk)",
   st_unroot_clean["ok"] and st_unroot_clean["clean_stock"]
   and (not st_unroot_p30["ok"]) and (not st_unroot_p30["clean_stock"])
   and any("bootloader" in x and "Magisk" in x for x in st_unroot_p30["issues"]), (st_unroot_clean, st_unroot_p30))

# 7. Dev._root_mode full-path su + Dev.setup_integrity end-to-end (pif_prop + ẩn Magisk app + không báo OK giả)
cmds_k = []
magisk_uninstalled = [False]
def _sh_full(cmd, timeout=30):
    cmds_k.append(cmd)
    if cmd == "su -c id":
        return 1, "su: not found"
    if cmd == "id":
        return 0, "uid=2000(shell)"
    if cmd == "su 0 id":
        return 1, "su: not found"
    if "SUPATH=" in cmd:
        return 0, "SUPATH=/debug_ramdisk/su"
    if "ROOT_KIND=" in cmd and "echo ZYGISK=" in cmd:
        return 0, "ROOT_KIND=magisk\nZYGISK=0\nDENYLIST=0\nPIF=0\nPIF_STAGE=0\nPIF_FP=0\nTRICKY=0\nPROPS_SH=0\nVB=orange\nWB=1"
    if "echo VB=" in cmd and "MAGISK_APP=" in cmd:
        return 0, "VB=orange\nWB=1\nVBMETA=unlocked\nFLASH_LOCK=0\nBOOT_MODE=recovery\nDBG=1\nTAGS=release-keys\nTYPE=user\nHW=exynos9820\nMODEL=Armor-33-Pro\nROOT_APPS=com.topjohnwu.magisk\nMAGISK_APP=1\nSU_PATHS=/debug_ramdisk/su"
    if "CBINT_OK" in cmd:
        return 0, "CBINT_OK"
    if "magisk --install-module" in cmd:
        return 0, "PIF_MOD_VERIFIED"
    if cmd == "pm list packages -U -3":
        return 0, "package:com.realm.legends uid:10301\npackage:com.topjohnwu.magisk uid:10200"
    if "SELECT uid FROM policies" in cmd:
        return 0, ""
    if "dumpsys package packages" in cmd:
        return 0, dmp_sample
    if "PIF_FP_OK" in cmd:
        return 0, "PIF_FP_OK\nAUTOPIF_DONE"
    if cmd == "pm path com.topjohnwu.magisk":
        return (0, "") if magisk_uninstalled[0] else (0, "package:/data/app/com.topjohnwu.magisk/base.apk")
    if "MG_OK" in cmd:
        return 0, "MG_OK"
    if "pm uninstall --user 0 com.topjohnwu.magisk" in cmd:
        magisk_uninstalled[0] = True
        return 0, "Success"
    return 0, ""

fake_zip_path = os.path.join(td_pif, "PlayIntegrityFork.zip")
with zipfile.ZipFile(fake_zip_path, "w") as zf:
    zf.writestr("module.prop", "id=playintegrityfix\nversion=v19\n" + "x" * 25000)

dev_k = rp.Dev(_sh_full, model="Armor-33-Pro", log=lambda *a: None)
res_k = dev_k.setup_integrity(pif_zip=fake_zip_path, push_fn=lambda s, d, t=90: None, pif_prop=got_prop, clear_gms=True, hide_magisk_app=True)
ck("7a. Dev.setup_integrity hỗ trợ full-path /debug_ramdisk/su, đẩy custom.pif.prop vào modules+modules_update, thêm tiến trình phụ, ẩn app Magisk, nhận S10 recovery qua exynos9820",
   res_k["ok"] and res_k["pif"] and res_k["autopif"] and res_k["magisk_hidden"]
   and res_k["needs_reboot"] and res_k["recovery_reboot"]
   and res_k["hidden_procs"] == 2
   and any("/debug_ramdisk/su -c" in c for c in cmds_k)
   and any("modules_update/playintegrityfix" in c and "custom.pif.prop" in c for c in cmds_k)
   and any("cb_magisk_bak.apk" in c and "pm uninstall --user 0 com.topjohnwu.magisk" in c for c in cmds_k), (res_k, cmds_k[-5:]))

# 7b. Không báo OK giả khi resetprop thất bại
def _sh_fail_props(cmd, timeout=30):
    if cmd == "su -c id":
        return 0, "uid=0(root)"
    if "echo ZYGISK=" in cmd:
        return 0, "ROOT_KIND=magisk\nZYGISK=1\nDENYLIST=1\nPIF=1\nPIF_FP=1\nPROPS_SH=0\nVB=orange\nWB=1"
    if "CBINT_OK" in cmd:
        return 1, "permission denied"
    return 0, ""

res_fail = rp.Dev(_sh_fail_props, model="SM-G973F", log=lambda *a: None).setup_integrity(hide_magisk_app=False)
ck("7b. Dev.setup_integrity KHÔNG báo OK giả khi cài cb_integrity.sh thất bại (ok=False)",
   res_fail["ok"] is False and res_fail["props_ok"] is False, res_fail)

# 8. real_az_all: S10 dùng `reboot recovery` (không làm mất root S10!) + báo rõ máy Box P30 chưa root lộ bootloader
adb_log = []
def _az_adb(args, timeout=30):
    adb_log.append(list(args))
    if args == ["devices", "-l"]:
        return 0, (
            "List of devices attached\n"
            "S10ROOT01              device product:beyond1lte model:SM_G973F\n"
            "P30NOROOT2             device product:armor model:Armor-33-Pro\n"
        )
    if len(args) >= 3 and args[0] == "-s":
        sr, verb = args[1], args[2]
        if verb in ("push", "reboot"):
            return 0, ""
        if verb == "shell":
            cmd = args[3]
            if sr == "P30NOROOT2":
                if "echo VB=" in cmd:
                    return 0, "VB=orange\nWB=1\nVBMETA=unlocked\nFLASH_LOCK=0\nDBG=1\nTAGS=test-keys\nTYPE=userdebug\nHW=exynos9820\nMODEL=Armor-33-Pro\nMAGISK_APP=0\nSU_PATHS="
                return 1, "not found"
            if cmd == "su -c id":
                return 0, "uid=0(root)"
            if "GUARD_OK" in cmd:
                return 0, "cbguard 14.12k\nGUARD_OK\nPCT=85"
            if "echo ZYGISK=" in cmd:
                return 0, "ROOT_KIND=magisk\nZYGISK=0\nDENYLIST=0\nPIF=0\nPIF_FP=0\nPROPS_SH=0\nVB=orange\nWB=1"
            if "CBINT_OK" in cmd:
                return 0, "CBINT_OK"
            if "magisk --install-module" in cmd:
                return 0, "PIF_MOD_VERIFIED"
            if "PIF_FP_OK" in cmd:
                return 0, "PIF_FP_OK\nAUTOPIF_DONE"
            if cmd == "pm list packages -U -3":
                return 0, "package:com.realm.legends uid:10301"
            return 0, ""
    return 0, ""

# Đặt sẵn PlayIntegrityFork.zip & custom.pif.prop trong td_pif/kho-app
os.makedirs(os.path.join(td_pif, "kho-app"), exist_ok=True)
shutil.copyfile(fake_zip_path, os.path.join(td_pif, "kho-app", "PlayIntegrityFork.zip"))
shutil.copyfile(got_prop, os.path.join(td_pif, "kho-app", "custom.pif.prop"))
az_logs = []
az = rt.real_az_all(td_pif, adb="adb.exe", cfg={}, log=az_logs.append, include_pif=True, reboot_idle=True, scan_lan=False, rented_serials=set(), _adb_run=_az_adb, _reallan=False)
ck("8a. real_az_all khởi động lại S10 bằng `reboot recovery` (giữ Magisk root, KHÔNG dùng plain reboot)",
   ["-s", "S10ROOT01", "reboot", "recovery"] in adb_log
   and ["-s", "S10ROOT01", "reboot"] not in adb_log, [c for c in adb_log if "reboot" in c])
ck("8b. real_az_all phát hiện & cảnh báo rõ máy Box P30 chưa root nhưng lộ bootloader mở (unrooted_leaks == 1)",
   az["unrooted_leaks"] == 1 and any("Cảnh báo ẩn root" in l for l in az_logs), (az.get("unrooted_leaks"), az_logs[-3:]))

# 9. Kiểm tra tích hợp cloudphoned, cpapi, play.html, index.html, sua-tat-ca
cpd_src = rd("realphone/real_daemon.py")
cp_src = rd("realphone/real_api.py")
play_src = rd("blueroblox-site", "play.html")
idx_src = rd("blueroblox-site", "index.html")
sua_src = rd("realphone", "sua-may-that.py")

ck("9a. cloudphoned.real_do_pif tự reboot recovery cho S10 + kiểm lại real_integrity_status sau khởi động lại",
   'real_adb(sr, "reboot", "recovery"' in cpd_src and "_rt.real_integrity_status(" in cpd_src)
ck("9b. cpapi /pif hỗ trợ hide_magisk_app & reboot (recovery trên S10)",
   "hide_magisk_app=bool(" in cp_src and '["reboot", "recovery"]' in cp_src)
ck("9c. play.html (>= web-3.64) có hộp chẩn đoán & nút 🛡 Ẩn root & Play Integrity trong #rootdlg",
   re.search(r'const VER = "web-3\.(6[4-9]|[7-9]\d|\d{3,})"', play_src) is not None and 'id="r-pif-box"' in play_src and "async function applyRealPif()" in play_src and "async function loadRealPif()" in play_src)
ck("9d. index.html có nút 🛡 Ẩn root trực tiếp trên từng thẻ máy thật",
   'btn("pif", "🛡 Ẩn root"' in idx_src)

miss = []
for gp, local, mark, _svc in sua.FILES:
    data = open(os.path.join(ROOT, *gp.split("/")), "rb").read()
    if mark.encode("utf-8") not in data:
        miss.append(f"mark:{local}")
    for m in sua.MUST.get(local, ()):
        if m.encode("utf-8") not in data:
            miss.append(f"must:{local}:{m}")
ck("9e. sua-tat-ca.py VER >= 14/12k · cb-gen >= 2026121410 · mọi FILES mark & MUST khớp 100%",
   sua.VER in ("14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e") and sua.gen_of(sua_src.encode()) >= 2026121410 and len(miss) == 0, miss)

total = OK + FAIL
print(f"\nKết quả test_1412k_hideroot: {OK}/{total} đạt ({FAIL} lỗi)")
sys.exit(1 if FAIL else 0)
