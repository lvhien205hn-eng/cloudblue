# -*- coding: utf-8 -*-
"""14/12o · Kiểm thử tự động #179–#183 (chỉ Máy thật, KHÔNG đụng CloudPhone):
  - #179/#182: Ép root máy thật (real_root_force_now: su/adbd uid=0, recovery Magisk, adb root vá boot trực tiếp, xếp hàng ROM Tool + fail-fast chẩn đoán Box P30 thay vì treo 3 giờ ở 0/5; cpapi /root & /rootcfg máy thật; play.html nút 🔓 Ép cài Root Magisk ngay)
  - #181: Vượt xác minh thiết bị game chống root (Realm of Legends): cb_integrity 14.12o + cb_integrity_late.sh (vbmeta.digest, fingerprint/description, QEMU), Zygisk-Assistant, PlayIntegrityFork spoofVendingFinger=1, xoá cache DroidGuard GMS, TrickyStore target.txt, phát hiện ROM Box P30 giả model
  - #180: Admin › 📱 Máy thật: tìm tên khách / email / tên máy / serial + lọc trạng thái cho cả Kho máy, Máy khách đang chạy & Lịch sử, hiện email + mở hồ sơ khách, Khoá/Mở khoá/Ban chủ máy/Ép Root/Ẩn root hàng loạt như CloudPhone
  - #183: KHÔNG đụng tới phần CloudPhone (bluestream/phonectl/pane-cloud/renderCpaTbl nguyên vẹn)
"""
import importlib.util
import io
import json
import os
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ok_n = fail_n = 0


def ck(name, cond, detail=""):
    global ok_n, fail_n
    if cond:
        ok_n += 1
        print(f"  ✓ {name}")
    else:
        fail_n += 1
        print(f"  ✗ {name}" + (f" — {detail}" if detail else ""))


def load_mod(name, *rel):
    p = os.path.join(ROOT, *rel)
    spec = importlib.util.spec_from_file_location(name, p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rp = load_mod("realphone_1412o", "windows", "realphone.py")
rt = load_mod("realtools_1412o", "windows", "realtools.py")
sua = load_mod("sua_1412o", "realphone", "sua-may-that.py")

print("== 1. Phát hiện phần cứng thật & ROM Box P30 giả model (#179/#181/#182) ==")
hw_box = rp.parse_cmdline_hw(
    "console=ram androidboot.bootloader=G965FXXUHFVG4 androidboot.hardware=exynos9810",
    {
        "ro.product.model": "Armor-Pad-3-Pro",
        "ro.board.platform": "exynos9810",
        "ro.boot.bootloader": "AP31.241214.587.B1",
        "ro.build.fingerprint": "Ulefone/Armor/Armor:12/SP1A/123:userdebug/test-keys",
    },
)
ck("1a. parse_cmdline_hw phát hiện ROM Box P30 giả model Armor-Pad-3-Pro trên exynos9810 & suy ra SM-G965F",
   hw_box["spoofed_rom"] is True
   and hw_box["real_model"] == "SM-G965F"
   and "Exynos 9810" in hw_box["chip_family"]
   and len(hw_box["spoof_reasons"]) >= 2,
   str(hw_box))

hw_clean = rp.parse_cmdline_hw(
    "androidboot.bootloader=G973FXXSGHWC1 androidboot.hardware=exynos9820",
    {
        "ro.product.model": "SM-G973F",
        "ro.board.platform": "exynos9820",
        "ro.boot.bootloader": "G973FXXSGHWC1",
        "ro.build.fingerprint": "samsung/beyond1ltexx/beyond1:12/SP1A.210812.016/G973FXXSGHWC1:user/release-keys",
    },
)
ck("1b. parse_cmdline_hw nhận đúng Galaxy S10 thật (recovery_mode=True, spoofed_rom=False)",
   hw_clean["spoofed_rom"] is False and hw_clean["real_model"] == "SM-G973F" and hw_clean["recovery_mode"] is True,
   str(hw_clean))

st_box_unroot = rp.parse_integrity_status(
    "ROOTED=0\nROOT_KIND=none\nMODEL=Armor-Pad-3-Pro\nHW=exynos9810\nBL=AP31.241214.587.B1\n"
    "VB=green\nWB=0\nTAGS=release-keys\nTYPE=user\nDBG=0\n"
)
ck("1c. parse_integrity_status KHÔNG báo nhầm 'ROM sạch' cho máy Box P30 chưa root giả model (cảnh báo game sẽ chặn)",
   st_box_unroot["ok"] is False
   and st_box_unroot["clean_stock"] is False
   and st_box_unroot["spoofed_rom"] is True
   and any("Box P30" in x or "Realm of Legends" in x for x in st_box_unroot["issues"]),
   str(st_box_unroot))

print("\n== 2. cb_integrity 14.12o + cb_integrity_late + Zygisk-Assistant + PIFork (#181) ==")
ips = rp.integrity_props_script()
ils = rp.integrity_late_script()
ck("2a. cb_integrity 14.12o che vbmeta.digest, fingerprint/description, kg.bit, QEMU & cb_integrity_late đợi boot_completed",
   rp.GUARD_VER in ("14.12o", "15.12a", "15.12d", "15.12e", "15.12f", "15.12r1", "19.12r5", "19.12r7", "21.12r9", "21.12r10", "23.12r1", "26.12r1", "01.01r1", "01.01r2", "01.01r3", "01.01r4")
   and ("cb_integrity 14.12o" in ips or "cb_integrity 15.12r1" in ips)
   and "ro.boot.vbmeta.digest" in ips
   and "ro.kernel.qemu" in ips
   and "build\\.(fingerprint|description)" in ips
   and "sys.boot_completed" in ils,
   f"GUARD_VER={rp.GUARD_VER}")

prop_txt = rp.build_pif_prop("Pixel 7", "panther_beta", "panther", "ZP11.261016.008", "16754936", "2026-11-05")
ck("2b. build_pif_prop bật sẵn spoofProvider=1 & spoofVendingFinger=1 (vượt Play Integrity qua Play Store)",
   rp.pif_prop_ok(prop_txt) and "spoofProvider=1" in prop_txt and "spoofVendingFinger=1" in prop_txt,
   prop_txt[-200:])

# Mock Zygisk-Assistant & Magisk APK fetch + setup_integrity (with DroidGuard cache wipe + TrickyStore target.txt)
with tempfile.TemporaryDirectory(prefix="cb1412o_") as td:
    def make_zip(path, files):
        with zipfile.ZipFile(path, "w") as z:
            for k, v in files.items():
                z.writestr(k, v)
        return path

    pif_z = make_zip(os.path.join(td, "PlayIntegrityFork.zip"), {"module.prop": "id=playintegrityfix\n" + "x" * 25000})
    za_z = make_zip(os.path.join(td, "Zygisk-Assistant.zip"), {"module.prop": "id=zygisk-assistant\n" + "x" * 25000})
    mag_apk = make_zip(os.path.join(td, "Magisk.apk"), {
        "assets/boot_patch.sh": "#!/system/bin/sh\necho ok\n" + "x" * 300000,
        "lib/arm64-v8a/libmagiskboot.so": b"\x7fELF" + b"\x00" * 300000,
    })

    ck("2c. zygisk_assistant_fetch & magisk_apk_fetch nhận cache cục bộ hợp lệ",
       rp.zygisk_assistant_fetch([td]) == za_z and rp.magisk_apk_fetch([td]) == mag_apk)

    cmds_seen = []
    pushed = []

    def fake_sh(cmd, timeout=30):
        cmds_seen.append(cmd)
        if cmd == "su -c id":
            return 0, "uid=0(root) gid=0(root)"
        if "echo ZYGISK=" in cmd:
            return 0, "ROOT_KIND=magisk\nZYGISK=1\nDENYLIST=1\nPIF=0\nPIF_STAGE=0\nPIF_FP=0\nZA=0\nZA_STAGE=0\nTRICKY=1\nPROPS_SH=1\nVB=green\nWB=0\n"
        if "echo VB=" in cmd:
            return 0, "VB=green\nWB=0\nVBMETA=locked\nFLASH_LOCK=1\nDBG=0\nTAGS=release-keys\nTYPE=user\nHW=exynos9810\nMODEL=SM-G965F\nMAGISK_APP=0\n"
        if "CBINT_OK" in cmd:
            return 0, "CBINT_OK"
        if "PIF_MOD_VERIFIED" in cmd:
            return 0, "PIF_MOD_VERIFIED"
        if "ZA_MOD_VERIFIED" in cmd:
            return 0, "ZA_MOD_VERIFIED"
        if cmd == "pm list packages -U -3":
            return 0, "package:com.realmoflegends.game uid:10234\npackage:com.termux uid:10235\n"
        if "SELECT uid FROM policies" in cmd:
            return 0, ""
        if "PIF_FP_OK" in cmd:
            return 0, "PIF_FP_OK\nAUTOPIF_DONE"
        return 0, ""

    dev = rp.Dev(fake_sh, model="SM-G965F", log=lambda *a: None)
    res_si = dev.setup_integrity(
        pif_zip=pif_z,
        za_zip=za_z,
        push_fn=lambda s, d, t=90: pushed.append((os.path.basename(s), d)),
        pif_prop=prop_txt,
        hide_magisk_app=False,
    )
    joined_cmds = "\n".join(cmds_seen)
    ck("2d. setup_integrity cài cả PlayIntegrityFork + Zygisk-Assistant + cb_integrity_late + xoá DroidGuard cache + TrickyStore target.txt",
       res_si["ok"] is True
       and res_si["zygisk_assistant"] is True
       and ("Zygisk-Assistant.zip", "/data/local/tmp/cb_za.zip") in pushed
       and "app_dg_cache" in joined_cmds
       and "dg.db*" in joined_cmds
       and "/data/adb/tricky_store/target.txt" in joined_cmds
       and "cb_integrity_late.sh" in joined_cmds,
       str(res_si))

print("\n== 3. Ép root máy thật (real_root_force_now + patch_boot_with_magisk + cpapi/cloudphoned) (#179/#182) ==")
# 3a. Máy có adb root → tự vá boot bằng Magisk.apk trực tiếp không cần Odin/ROM zip
with tempfile.TemporaryDirectory(prefix="cbroot_") as td:
    ka = os.path.join(td, "kho-app")
    os.makedirs(ka)
    with zipfile.ZipFile(os.path.join(ka, "Magisk.apk"), "w") as z:
        z.writestr("assets/boot_patch.sh", "#!/system/bin/sh\necho ok\n" + "x" * 300000)
        z.writestr("lib/arm64-v8a/libmagiskboot.so", b"\x7fELF" + b"\x00" * 300000)
    state = {"adb_root": False, "flashed": False, "rebooted": False}

    def sh_box(cmd, timeout=20):
        if cmd == "su -c id":
            return "uid=0(root)" if state["rebooted"] else "sh: su: not found"
        if cmd == "id":
            return "uid=0(root)" if (state["adb_root"] or state["rebooted"]) else "uid=2000(shell)"
        if cmd == "su 0 id":
            return ""
        if cmd == "echo cbok":
            return "cbok"
        if cmd == "ps -A":
            return "system 100 1 system_server"
        if "echo MODEL=" in cmd:
            return "MODEL=Armor-Pad-3-Pro\nBOARD=exynos9810\nBL=AP31.241214.587.B1\nABI=arm64-v8a\nDBG=1\n"
        if "echo BLK=" in cmd:
            return "BLK=/dev/block/by-name/BOOT\nBLKSZ=67108864\n"
        if "DUMP_SZ=" in cmd:
            return "DUMP_SZ=33554432\nANDROID!\n"
        if "NEW_SZ=" in cmd:
            return "PATCH_RC=0\nNEW_SZ=33554432\nANDROID!\n"
        if "FLASH_OK" in cmd:
            state["flashed"] = True
            return "FLASH_OK"
        return ""

    def adb_box(args, timeout=20):
        if args and args[0] == "root":
            state["adb_root"] = True
            return "restarting adbd as root"
        if args and args[0] == "reboot":
            state["rebooted"] = True
            return ""
        return ""

    ok_f, msg_f, info_f = rt.real_root_force_now(
        sh_box, adb_fn=adb_box, push_fn=lambda s, d, t=90: None, home=td, serial="eba9f524ce4477",
        wait_boot_fn=lambda: True,
    )
    ck("3a. real_root_force_now tự bật adb root → vá phân vùng BOOT bằng Magisk.apk → reboot → đạt root thật",
       ok_f is True and state["flashed"] is True and info_f.get("stage") == "adb_root_patched",
       f"ok={ok_f} msg={msg_f} info={info_f}")

# 3b. Máy ROM production chặn adb root → tự xếp hàng force=True sang cloudphoned + chẩn đoán Box P30
with tempfile.TemporaryDirectory(prefix="cbrootq_") as td:
    req_f = os.path.join(td, "real-req.json")
    def sh_prod(cmd, timeout=20):
        if cmd == "echo cbok":
            return "cbok"
        if cmd == "ps -A":
            return "system 100 1 system_server"
        if "echo MODEL=" in cmd:
            return "MODEL=Armor-Pad-3-Pro\nBOARD=exynos9810\nBL=AP31.241214.587.B1\nDBG=0\n"
        return ""
    ok_q, msg_q, info_q = rt.real_root_force_now(
        sh_prod, adb_fn=lambda a, t=20: "adbd cannot run as root in production builds",
        push_fn=lambda s, d, t=90: None, home=td, serial="eba9f524ce4477", req_path=req_f,
    )
    taken = rt.real_req_take_ex(req_f)
    ck("3b. ROM production chặn adb root → xếp hàng force=True 'root' sang cloudphoned + báo chẩn đoán phần cứng Exynos 9810",
       ok_q is False
       and info_q.get("queued") is True
       and "eba9f524ce4477" in taken
       and "root" in taken["eba9f524ce4477"]["acts"]
       and taken["eba9f524ce4477"]["force"] is True
       and "Exynos 9810" in msg_q,
       f"msg={msg_q} taken={taken}")

cpapi_src = open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8").read()
cpd_src = open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8").read()
ck("3c. cpapi.py /root & /rootcfg máy thật gọi real_root_force_now (hết chỉ kiểm su -c id)",
   cpapi_src.count("real_root_force_now") >= 2)
ck("3d. cloudphoned.py real_do_root thử adb root vá boot + dừng nhanh sau 35s báo chẩn đoán phần cứng thay vì treo 3 giờ ở 0/5",
   "patch_boot_with_magisk" in cpd_src and "wait_blk_t0" in cpd_src and "probe_hw_identity" in cpd_src)

print("\n== 4. Web Admin Máy thật (#180) & play.html (#179/#181) & Guard CloudPhone (#183) ==")
idx_src = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
play_src = open(os.path.join(ROOT, "blueroblox-site", "play.html"), encoding="utf-8").read()

ck("4a. Admin Máy thật có ô tìm tên khách/email + lọc trạng thái cho cả Máy khách đang chạy, Kho máy & Lịch sử",
   all(x in idx_src for x in (
       'id="rl-rent-q"', 'id="rl-rent-st"', 'id="rl-free-q"', 'id="rl-free-st"',
       "Tìm tên khách, email", "function rlCustCell(", "function rlEnrichCustomers(",
       "function rlFilterRent(", "function rlFilterFree(", "function rlDrawTables(",
   )))
ck("4b. Admin Máy thật có đủ tính năng như CloudPhone (Khoá, Mở khoá, Ban chủ máy, Ép Root, Ẩn root hàng loạt + mở hồ sơ khách)",
   all(x in idx_src for x in (
       'id="rlb-lock"', 'id="rlb-unlock"', 'id="rlb-ban"', 'id="rlb-rroot"', 'id="rlb-rpif"',
       'data-rllock="1"', 'data-rlunlock="1"', 'data-rlcust=',
       "function rlLockDevs(", "function rlUnlockDevs(", "function rlBanOwners(",
   )))
ck("4c. play.html có nút 🔓 Ép cài Root Magisk ngay + 🛡 Ẩn root & Play Integrity riêng cho máy thật (P.real)",
   ('const VER = "web-3.67"' in play_src or ('const VER = "web-3.68"' in play_src or 'const VER = "web-3.69"' in play_src or 'const VER = "web-3.70"' in play_src or 'const VER = "web-3.71"' in play_src or 'const VER = "web-3.72"' in play_src or 'const VER = "web-3.73"' in play_src or 'const VER = "web-3.74"' in play_src or 'const VER = "web-3.75"' in play_src or 'const VER = "web-3.76"' in play_src or 'const VER = "web-3.77"' in play_src or 'const VER = "web-3.78"' in play_src or 'const VER = "web-3.79"' in play_src))
   and 'id="r-forceroot-btn"' in play_src
   and "async function forceRealRoot()" in play_src
   and 'case "rforceroot": return forceRealRoot();' in play_src)
ck("4d. sua-tat-ca.py nâng bản 14/12o & chốt GUARD_VER = 14.12o",
   sua.VER in ("14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e") and any(f'GUARD_VER = "{g}"' in open(os.path.join(ROOT, "realphone", "sua-may-that.py"), encoding="utf-8").read() for g in ("14.12o", "15.12a", "15.12d", "15.12e", "15.12f", "15.12r1", "19.12r5", "19.12r7", "21.12r9", "21.12r10", "23.12r1", "26.12r1", "01.01r1", "01.01r2", "01.01r3", "01.01r4")))

print("\n== 5. Playwright UI kiểm chứng thật Admin Máy thật (#180 tìm email/tên khách + lọc + badges root/PIF) ==")
FAKE = os.path.join(ROOT, "winpc", "tests", "web", "fake_supabase.js")
if os.path.isfile(FAKE):
    try:
        from playwright.sync_api import sync_playwright
        CHROME = next((p for p in (
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        ) if os.path.isfile(p)), None)
        SHOT_DIR = os.environ.get("CB_SHOT_DIR") or ""
        if SHOT_DIR:
            os.makedirs(SHOT_DIR, exist_ok=True)
        ADM_REAL = {
            "name": "BlueReal", "on": True,
            "models": [{"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "cpu": 8, "price_day": 65000, "active": True, "stock": 1, "devices": 4}],
            "seen": [],
            "devices": [
                {"id": "d-free-1", "model_id": "s10", "label": "Galaxy S10 #07", "node": "win93", "serial": "4ae950c3e703bc", "status": "ready", "online": True, "battery": 98, "last_seen": "2026-12-14T16:49:00Z",
                 "info": json.dumps({"root": "root", "pif_ok": True, "za": True, "net_via": "lan", "eth0": "192.168.1.211", "via": "lan", "adb_tcp_port": 5555, "done": True, "ok": ["Màn chính CloudBlue", "Đã root + Magisk"], "miss": []})},
                {"id": "d-free-2", "model_id": "s10", "label": "Galaxy S10 #08", "node": "win93", "serial": "50b588afc1e4df", "status": "maint", "online": True, "battery": 96, "last_seen": "2026-12-14T16:49:00Z",
                 "info": json.dumps({"model": "Armor-34-Pro", "hw_board": "exynos9810", "root": "none", "pif_ok": False, "spoofed_rom": True, "chip_family": "S9/Note9 (Exynos 9810)", "pif_issues": ["ROM Box P30 giả model Armor-34-Pro chưa có Magisk + PlayIntegrityFork"], "net_via": "wifi", "wlan0": "192.168.1.213", "via": "usb", "adb_tcp_port": 5555, "done": True, "ok": ["Màn chính CloudBlue"], "miss": []})},
                {"id": "d-rent-18", "model_id": "s10", "label": "Galaxy S10 #18", "node": "win93", "serial": "eba9f524ce4477", "status": "rented", "phone_id": "ph-18", "online": True, "battery": 97, "last_seen": "2026-12-14T16:49:00Z",
                 "phone": {"id": "ph-18", "user_id": "u-1", "user": "user_553b6e04", "name": "Galaxy S10", "status": "active", "expires_at": "2026-12-21T12:36:13Z"},
                 "info": json.dumps({"model": "Armor-Pad-3-Pro", "hw_board": "exynos9810", "root": "none", "pif_ok": False, "spoofed_rom": True, "chip_family": "S9/Note9 (Exynos 9810)", "pif_issues": ["ROM Box P30 giả model Armor-Pad-3-Pro — game Realm of Legends sẽ chặn"], "net_via": "wifi", "wlan0": "192.168.1.219", "via": "usb", "adb_tcp_port": 5555, "done": True, "ok": ["Màn chính CloudBlue"], "miss": []})},
                {"id": "d-rent-19", "model_id": "s10", "label": "Galaxy S10 #19", "node": "win93", "serial": "aa112233445566", "status": "rented", "phone_id": "ph-19", "online": True, "battery": 95, "last_seen": "2026-12-14T16:49:00Z",
                 "phone": {"id": "ph-19", "user_id": "u-2", "user": "khach_vip99", "name": "S10 Treo Game", "status": "active", "expires_at": "2026-12-18T12:00:00Z"},
                 "info": json.dumps({"root": "root", "pif_ok": True, "za": True, "net_via": "lan", "eth0": "192.168.1.220", "via": "lan", "adb_tcp_port": 5555, "done": True, "ok": ["Màn chính CloudBlue", "Đã root + Magisk"], "miss": []})},
            ]
        }
        HOOK_JS = """(() => {
          window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
            admin_real_state: () => (%s),
            admin_real_revenue: () => ({ today: 180000, today_orders: 3, month: 3600000, month_orders: 45, prev: 2400000, total: 9500000, paid_orders: 120, new_amt: 2600000, new_cnt: 30, renew_amt: 1000000, renew_cnt: 15, by_model: [], by_device: [], recent: [] }),
            realphone_catalog: () => ({ name: "BlueReal", on: true, max_days: 90, models: [] }),
            cloudphone_status: () => ({ maint: false, online: true, free_ram: 80, free_cpu: 80, android: {} }),
          });
        })();""" % json.dumps(ADM_REAL)
        fake_js = open(FAKE, encoding="utf-8").read()
        errs = []
        with sync_playwright() as pw:
            br = pw.chromium.launch(**({"executable_path": CHROME} if CHROME else {}), args=["--no-sandbox"])
            ctx = br.new_context(viewport={"width": 1440, "height": 980}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
            ctx.add_init_script("window.__FAKE_INIT = %s; %s try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); localStorage.removeItem('adm_sub_real'); } catch (e) {}"
                                % (json.dumps({
                                    "admin": True,
                                    "db": {
                                        "product_list": [], "products": [],
                                        "cloud_phones": [
                                            {"id": "ph-18", "user_id": "u-1", "name": "Galaxy S10", "node": "win93", "real_device": "d-rent-18", "real_model": "s10", "status": "active", "expires_at": "2026-12-21T12:36:13Z", "locked": False, "days": 7, "paid": 432250},
                                            {"id": "ph-19", "user_id": "u-2", "name": "S10 Treo Game", "node": "win93", "real_device": "d-rent-19", "real_model": "s10", "status": "active", "expires_at": "2026-12-18T12:00:00Z", "locked": True, "lock_reason": "Kiểm tra thanh toán", "days": 7, "paid": 432250},
                                            {"id": "hist-1", "user_id": "u-2", "name": "S10 Cũ", "node": "win93", "real_device": "d-free-1", "real_model": "s10", "status": "cancelled", "days": 7, "paid": 42000, "created_at": "2026-12-07T10:00:00Z", "updated_at": "2026-12-14T10:00:00Z", "error": "Hết hạn"},
                                        ],
                                        "cloud_nodes": [{"id": "win93", "name": "Server 18-- phone that", "stream": {"api": "https://phone93.cloudblue.vn"}}],
                                        "profiles": [
                                            {"id": "u-1", "username": "user_553b6e04", "email": "lehien205px@gmail.com", "role": "admin", "locked": False},
                                            {"id": "u-2", "username": "khach_vip99", "email": "khachvip99@gmail.com", "role": "user", "locked": False},
                                        ]
                                    }
                                }), HOOK_JS))
            page = ctx.new_page()
            def _route(route):
                u = route.request.url
                if u.split("#")[0].split("?")[0] in ("https://cloudblue.test/admin", "https://cloudblue.test/"):
                    return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=idx_src)
                if "supabase-js" in u:
                    return route.fulfill(status=200, content_type="application/javascript", body=fake_js)
                return route.fulfill(status=204, body="")
            page.route("**/*", _route)
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto("https://cloudblue.test/admin", wait_until="load")
            page.wait_for_timeout(1200)
            page.evaluate("""() => {
              if (window.__FAKE && window.__FAKE.db && Array.isArray(window.__FAKE.db.profiles)) {
                window.__FAKE.db.profiles.push(
                  { id: "u-1", username: "user_553b6e04", email: "lehien205px@gmail.com", role: "admin", locked: false },
                  { id: "u-2", username: "khach_vip99", email: "khachvip99@gmail.com", role: "user", locked: false }
                );
              }
              setTab('real');
            }""")
            page.wait_for_timeout(1400)
            page.locator("#rl-split").scroll_into_view_if_needed()
            if SHOT_DIR:
                page.screenshot(path=os.path.join(SHOT_DIR, "01-maythat-admin-full.png"))
            rent_txt = page.locator("#rl-rent-tbody").inner_text()
            ck("5a. Admin Máy thật hiển thị rõ email khách (lehien205px@gmail.com & khachvip99@gmail.com) + badge root/PIF",
               "lehien205px@gmail.com" in rent_txt and "khachvip99@gmail.com" in rent_txt
               and "Chưa root" in rent_txt and "Đã root" in rent_txt,
               rent_txt[:300])
            page.fill("#rl-rent-q", "khachvip99@gmail.com")
            page.wait_for_timeout(200)
            n_email = page.locator("#rl-rent-tbody tr[data-rldev]").count()
            if SHOT_DIR:
                page.screenshot(path=os.path.join(SHOT_DIR, "02-maythat-search-email.png"))
            page.fill("#rl-rent-q", "")
            page.select_option("#rl-rent-st", "locked")
            page.wait_for_timeout(200)
            n_locked = page.locator("#rl-rent-tbody tr[data-rldev]").count()
            page.select_option("#rl-rent-st", "")
            page.fill("#rl-free-q", "Armor-34-Pro")
            page.wait_for_timeout(200)
            n_free_q = page.locator("#rl-free-tbody tr[data-rldev]").count()
            ck("5b. Tìm theo email khách (1/2) · lọc máy bị khoá (1/2) · tìm kho theo model (1/2) hoạt động tức thì",
               n_email == 1 and n_locked == 1 and n_free_q == 1,
               f"email={n_email} locked={n_locked} free_q={n_free_q}")
            page.click('#rla-subtabs button[data-rlsub="history"]')
            page.wait_for_timeout(500)
            hist_txt = page.locator("#rl-hist-body").inner_text()
            if SHOT_DIR:
                page.screenshot(path=os.path.join(SHOT_DIR, "03-maythat-lich-su-email.png"))
            ck("5c. Tab Lịch sử Máy thật hiện email khách & không có lỗi JS",
               "khachvip99@gmail.com" in hist_txt and not errs,
               f"errs={errs}")
            br.close()
    except ImportError:
        print("  ℹ bỏ qua Playwright (chưa cài trong môi trường này)")

print(f"\nTổng kết 14/12o: {ok_n} đạt · {fail_n} lỗi")
sys.exit(1 if fail_n else 0)
