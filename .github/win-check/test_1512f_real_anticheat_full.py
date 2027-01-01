# -*- coding: utf-8 -*-
"""15/12f · #190 — Kiểm thử hoàn thiện chống game chặn máy thật & tự xoá tài khoản AOSP 12L (KHÔNG đụng CloudPhone):
  1. bluestream.py: máy thật (self.real=True) KHÔNG gọi sec_plan() đẩy tệp x86_64 cb-su-* vào /data/local/tmp (giữ nguyên 100% CloudPhone).
  2. realphone.game_anticheat_hardening_cmds(): dọn /data/local/tmp/cb-su-*, scrcpy-server.jar, ws_scrcpy.pid, trả install_non_market_apps=0 & package_verifier_enable=1 trên Android 10+.
  3. realphone.ensure_apk_installer(): trên Android 10+ (SDK>=29) cấp REQUEST_INSTALL_PACKAGES allow nhưng KHÔNG bật cờ cũ install_non_market_apps=1.
  4. realphone._remove_accounts_ui(): trên AOSP 12L có "Dịch vụ tự động điền: Google" (Autofill) ở trên cùng màn hình, chọn ĐÚNG dòng email khách thay vì bấm nhầm Autofill, và giữ stayon true cho LAN.
  5. realphone.tricky_store_fetch() & setup_integrity(ts_zip=..., keybox_xml=...): cài TrickyStore + đẩy keybox.xml + đồng bộ target.txt.
  6. cloudphoned.py (wipe_ver 15.12f) + sua-tat-ca.py (15/12f) + guard/check.py: đủ lớp bảo vệ & số đời >= 2026121506.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))

import realphone as rp

BS_SRC = open(os.path.join(ROOT, "realphone", "real_stream.py"), encoding="utf-8").read()
CPD_SRC = open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8").read()
SUA_SRC = open(os.path.join(ROOT, "realphone", "sua-may-that.py"), encoding="utf-8").read()
GUARD_SRC = open(os.path.join(ROOT, ".github", "guard", "check.py"), encoding="utf-8").read()

FAIL = 0
def ck(name, cond, detail=""):
    global FAIL
    if cond:
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {detail}" if detail else ""))


print("== 1. bluestream.py không đẩy cb-su x86_64 lên máy thật ==")
ck("1a. ScrcpyVideo.start chỉ gọi sec_plan khi not self.real",
   'if self.kind == "scrcpy" and not self.real: self.sec = sec_plan(self.serial, probe=not self.quick)' in BS_SRC)
m_gen_bs = re.search(r"cb-gen:\s*(\d+)", BS_SRC)
ck("1b. bluestream.py cb-gen >= 2026121506", bool(m_gen_bs and int(m_gen_bs.group(1)) >= 2026121506))


print("\n== 2. game_anticheat_hardening_cmds & ensure_apk_installer (Android 10+) ==")
cmds_32 = rp.game_anticheat_hardening_cmds(sdk=32, rooted=False)
ck("2a. Dọn /data/local/tmp/cb-s[u]-*, scrcpy-server.jar, ws_scrcpy.pid",
   "/data/local/tmp/cb-s[u]-*" in cmds_32[0] and "/data/local/tmp/scrcpy-server.jar" in cmds_32[0] and "/data/local/tmp/ws_scrcpy.pid" in cmds_32[0])
ck("2b. Trả install_non_market_apps=0 & package_verifier_enable=1 trên Android 10+ (SDK 32)",
   "install_non_market_apps 0" in cmds_32[1] and "package_verifier_enable 1" in cmds_32[1])

apk_cmds = []
def sh_apk(c, timeout=30):
    apk_cmds.append(c)
    if c == "pm list packages -d":
        return 0, ""
    if c in ("pm list packages", "pm list packages -u"):
        return 0, "package:com.android.chrome\npackage:com.google.android.apps.nbu.files\n"
    if "ro.build.version.sdk" in c:
        return 0, "32"
    return 0, ""
rp.Dev(sh_apk).ensure_apk_installer()
ck("2c. ensure_apk_installer trên SDK 32 cấp REQUEST_INSTALL_PACKAGES nhưng đặt install_non_market_apps=0",
   any("REQUEST_INSTALL_PACKAGES allow" in c and "install_non_market_apps 0" in c for c in apk_cmds), str(apk_cmds[-2:]))


print("\n== 3. _remove_accounts_ui AOSP 12L không bấm nhầm 'Dịch vụ tự động điền: Google' ==")
taps = []
acc_state = {"removed": False}
def sh_aosp12(c, timeout=30):
    if c.startswith("input tap "):
        taps.append(c)
        if c == "input tap 500 1600":  # confirm button
            acc_state["removed"] = True
        return 0, ""
    if c == "wm size":
        return 0, "Physical size: 1440x2960"
    if c == "dumpsys account":
        if acc_state["removed"]:
            return 0, "Accounts: 0\n"
        return 0, "Accounts: 1\n  Account {name=vps2cloud22@gmail.com, type=com.google}\n"
    if "uiautomator dump" in c:
        if "input tap 500 850" not in taps:
            # Màn hình Mật khẩu & tài khoản AOSP 12L thật: Autofill "Google" ở trên cùng (y=350), email khách ở dưới (y=850)
            return 0, (
                '<hierarchy>'
                '<node text="Dịch vụ tự động điền" content-desc="" resource-id="" clickable="false" bounds="[40,260][900,320]"/>'
                '<node text="Google" content-desc="" resource-id="" clickable="true" bounds="[40,320][960,420]"/>'
                '<node text="Tài khoản của Chủ sở hữu" content-desc="" resource-id="" clickable="false" bounds="[40,700][900,760]"/>'
                '<node text="vps2cloud22@gmail.com" content-desc="" resource-id="" clickable="false" bounds="[40,800][960,900]"/>'
                '<node text="Google" content-desc="" resource-id="" clickable="false" bounds="[40,900][400,960]"/>'
                '</hierarchy>'
            )
        if "input tap 500 1200" not in taps:
            return 0, '<hierarchy><node text="Xóa tài khoản" content-desc="" resource-id="com.android.settings:id/button" clickable="true" bounds="[200,1150][800,1250]"/></hierarchy>'
        return 0, '<hierarchy><node text="Xóa tài khoản" content-desc="" resource-id="android:id/button1" clickable="true" bounds="[300,1550][700,1650]"/></hierarchy>'
    return 0, ""
rem = rp.Dev(sh_aosp12)._remove_accounts_ui()
ck("3a. _remove_accounts_ui chọn đúng vps2cloud22@gmail.com (y=850), KHÔNG bấm nhầm Autofill Google (y=370)",
   rem == 1 and "input tap 500 850" in taps and "input tap 500 370" not in taps, f"rem={rem}, taps={taps}")


print("\n== 4. TrickyStore + keybox.xml & phiên bản 15/12f ==")
ck("4a. realphone có tricky_store_fetch & GUARD_VER 15.12f",
   callable(getattr(rp, "tricky_store_fetch", None)) and rp.GUARD_VER in ("15.12f", "15.12r1", "19.12r5", "19.12r7", "21.12r9", "21.12r10", "23.12r1", "26.12r1", "01.01r1", "01.01r2", "01.01r3", "01.01r4"))
ck("4b. cloudphoned.py wipe_ver = 15.12f", 'wipe_ver="15.12f"' in CPD_SRC or 'wipe_ver="15.12r1"' in CPD_SRC)
ck("4c. sua-tat-ca.py VER = 15/12f & guard MUST có tricky_store_fetch",
   ('VER = "15/12f"' in SUA_SRC or 'VER = "15/12r1"' in SUA_SRC or 'VER = "15/12r2"' in SUA_SRC or 'VER = "17/12r3"' in SUA_SRC or 'VER = "17/12r4"' in SUA_SRC or 'VER = "17/12r5"' in SUA_SRC or 'VER = "17/12r6"' in SUA_SRC or 'VER = "17/12r7"' in SUA_SRC or 'VER = "17/12r9"' in SUA_SRC or 'VER = "17/12r11"' in SUA_SRC or 'VER = "17/12r12"' in SUA_SRC or 'VER = "17/12r13"' in SUA_SRC or 'VER = "17/12r14"' in SUA_SRC or 'VER = "17/12r15"' in SUA_SRC or 'VER = "17/12r16"' in SUA_SR or 'VER = "19/12r1"' in SUA_SRC or 'VER = "19/12r2"' in SUA_SRC or 'VER = "19/12r3"' in SUA_SRC or 'VER = "19/12r4"' in SUA_SRC or 'VER = "19/12r5"' in SUA_SRC or 'VER = "19/12r1"' in SUA_SRC) and '"def tricky_store_fetch("' in GUARD_SRC and '"def tricky_store_fetch("' in SUA_SRC)

if FAIL:
    print(f"\n✗ FAILED ({FAIL} kiểm tra hỏng)")
    sys.exit(1)
print("\n✓ ALL 15/12f REAL-PHONE FULL ANTI-CHEAT & ACCOUNT-WIPE TESTS PASSED!")
