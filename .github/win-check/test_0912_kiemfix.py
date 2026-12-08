# -*- coding: utf-8 -*-
"""09/12 (chủ 04:37 + 04:39): « Kiểm & Sẵn sàng » chưa đạt phải kèm CÁCH SỬA + tự sửa được;
« Tự làm hết » khoá màn chính phải tự cài CloudBlue Home (S7 Android 8 bị Play Protect treo lệnh cài).
Chạy: python3 .github/win-check/test_0912_kiemfix.py"""
import os, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "windows"))
import realphone as rp  # noqa: E402

OK = FAIL = 0


def ck(name, cond):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name)


print("1. parse_lock: Android 8 không có « locksettings get-disabled »")
kg = "KeyguardServiceDelegate\n  showing=true\n  secure=false\n  dreaming=true\n"
ck("Unknown command + secure=false → swipe (đạt)", rp.parse_lock("Unknown command: get-disabled", kg) == "swipe")
ck("secure=true vẫn → secure", rp.parse_lock("Unknown command: get-disabled", kg.replace("secure=false", "secure=true")) == "secure")
ck("get-disabled true → none", rp.parse_lock("true", "") == "none")
ck("không có gì → unknown", rp.parse_lock("", "") == "unknown")

print("\n2. /sdcard: thư mục hệ thống Samsung không tính là file khách")
left = rp.parse_sdcard_ls(".face\nPlaylists\nSamsung\nAndroid\nDCIM\nkhach.txt\n", "")
ck("chỉ còn khach.txt", left == ["khach.txt"])

print("\n3. issue_fix: mỗi lỗi có cách sửa")
cases = {
    "không xác định được trạng thái khoá màn hình (unknown)": True,
    "/sdcard còn 1 file/thư mục khách: khach.txt": True,
    "màn chính không phải CloudBlue (com.sec.android.app.launcher/.activities.LauncherActivity)": True,
    "Magisk root_access=None (phải là 2 = chỉ ADB)": True,
    "Magisk su_auto_response=None (phải là 1 = tự từ chối)": True,
    "màn hình vẫn còn override kích thước (wm size)": True,
    "mật độ hiển thị chưa trả về mặc định (wm density)": True,
    "còn 2 tài khoản trên máy": False,
    "máy vẫn còn khoá bảo mật (PIN/mật khẩu/hình vẽ)": False,
    "không có lệnh magisk để kiểm tra bảo mật root": False,
}
for t, auto in cases.items():
    f = rp.issue_fix(t)
    ck(f"{t[:48]}… → auto={auto}", f["auto"] is auto and len(f["how"]) > 10)
ck("lỗi lạ → có cách sửa chung", "Chuẩn bị máy" in rp.issue_fix("abc xyz")["how"])


class FakeSh:
    def __init__(self, has_launcher=False):
        self.cmds, self.has = [], has_launcher

    def __call__(self, cmd, timeout=30):
        self.cmds.append(cmd)
        if cmd == "pm list packages":
            pk = ["com.sec.android.app.launcher", "com.android.chrome"] + (["vn.cloudblue.launcher"] if self.has else [])
            return 0, "\n".join("package:" + p for p in pk)
        if cmd == "pm list packages -d":
            return 0, ""
        if cmd.startswith("cmd package resolve-activity"):
            return 0, ("vn.cloudblue.launcher/.Home" if self.has and any("set-home-activity" in c for c in self.cmds)
                       else "com.sec.android.app.launcher/.activities.LauncherActivity")
        if cmd.startswith("su ") or "command -v su" in cmd or cmd.startswith("which su"):
            return 1, ""
        return 0, ""


print("\n4. ensure_launcher / lock_home(launcher_apk): tự cài CloudBlue Home")
apk = os.path.join(tempfile.mkdtemp(), "cblauncher.apk")
open(apk, "wb").write(b"PK")
sh = FakeSh(False)
inst = []
def fake_install(p):
    inst.append(p); sh.has = True
    return 0, "Success"
d = rp.Dev(sh, fake_install, model="SM-G930K", log=lambda m: None)
r = d.lock_home(launcher_apk=apk)
ck("tắt xác minh app qua USB TRƯỚC khi cài", "settings put global verifier_verify_adb_installs 0" in sh.cmds
   and sh.cmds.index("settings put global verifier_verify_adb_installs 0") < len(sh.cmds) and inst == [apk])
ck("cài xong → khoá màn chính CloudBlue ok", r.get("ok") is True)
sh2 = FakeSh(False)
r2 = rp.Dev(sh2, None, log=lambda m: None).lock_home()
ck("không có apk → vẫn báo chưa cài (không đổi hành vi cũ)", r2.get("ok") is False and "chưa cài" in r2.get("why", ""))
sh3 = FakeSh(True); inst3 = []
rp.Dev(sh3, lambda p: inst3.append(p) or (0, ""), log=lambda m: None).ensure_launcher(apk)
ck("đã có CloudBlue Home → không cài lại", inst3 == [])

print("\n5. fix_issues: tự sửa đúng lệnh")
sh4 = FakeSh(True)
d4 = rp.Dev(sh4, None, log=lambda m: None)
d4.has_root = lambda: False
done = d4.fix_issues(["màn hình vẫn còn override kích thước (wm size)", "mật độ hiển thị chưa trả về mặc định (wm density)",
                      "không xác định được trạng thái khoá màn hình (unknown)", "còn 2 tài khoản trên máy"], None)
ck("wm size reset", "wm size reset" in sh4.cmds)
ck("wm density", any(c.startswith("wm density") for c in sh4.cmds))
ck("tắt khoá màn hình", "locksettings set-disabled true" in sh4.cmds)
ck("KHÔNG đụng tài khoản (không có lệnh remove account)", not any("account" in c for c in sh4.cmds))

print("\n5b. chỉ giữ Chrome + CH Play · ảnh nền CloudBlue (chủ 04:48 + 04:49)")
rep = rp.verify_report({"extra_visible": ["com.google.android.apps.photos", "com.google.android.googlequicksearchbox"], "magisk_icon": True,
                        "home": "vn.cloudblue.launcher/.Home", "lock": "swipe"})
ck("verify báo app thừa + biểu tượng Magisk", any("app hiện ngoài Chrome + CH Play" in x for x in rep["issues"])
   and any("biểu tượng Magisk" in x for x in rep["issues"]))
ck("09/12c: giữ biểu tượng Magisk (không ẩn, bật lại nếu bị ẩn)", rp.HIDE_ICON == () and "com.topjohnwu.magisk/.ui.MainActivity" in rp.SHOW_ICON
   and "com.topjohnwu.magisk" in rp.NEVER_TOUCH)
_qa = "    com.android.chrome/com.google.android.apps.chrome.Main\n    com.android.settings/.Settings\n    com.kt.wificm/.tab.FragmentTabs\n    com.topjohnwu.magisk/.ui.MainActivity\n    com.sec.android.app.wifi.dummy/.X\n"
_cs = rp.parse_launcher_comps(_qa)
ck("09/12d: đọc đủ 5 biểu tượng", len(_cs) == 5)
ck("09/12d: chỉ ẩn biểu tượng app mạng (KT WiFi), không đụng Cài đặt/Magisk/Chrome",
   rp.plan_icon_hide(_cs) == ["com.kt.wificm/.tab.FragmentTabs", "com.sec.android.app.wifi.dummy/.X"])
ck("cách sửa: tự ẩn app", rp.issue_fix("còn 2 app hiện ngoài Chrome + CH Play: a, b")["auto"] is True)


class FakeSh2(FakeSh):
    def __call__(self, cmd, timeout=30):
        if cmd.startswith("cmd package query-activities"):
            self.cmds.append(cmd)
            return 0, ("com.android.chrome/com.google.android.apps.chrome.Main\ncom.android.vending/.AssetBrowserActivity\n"
                       "com.android.settings/.Settings\ncom.google.android.apps.photos/.home.HomeActivity\n"
                       "com.sec.android.app.camera/.Camera\nvn.cloudblue.launcher/.Home\n")
        if cmd == "pm list packages":
            self.cmds.append(cmd)
            return 0, "\n".join("package:" + p for p in ("com.android.chrome", "com.android.vending", "com.android.settings",
                                                           "com.google.android.apps.photos", "com.sec.android.app.camera",
                                                           "vn.cloudblue.launcher"))
        return super().__call__(cmd, timeout)


sh5 = FakeSh2(True)
d5 = rp.Dev(sh5, None, log=lambda m: None)
d5.has_root = lambda: False
h = d5.hide_extra_apps()
ck("tắt Ảnh + Camera, giữ Chrome / CH Play / Cài đặt / CloudBlue Home",
   sorted(h["disabled"]) == ["com.google.android.apps.photos", "com.sec.android.app.camera"])
ck("không gỡ app (chỉ disable-user)", not any("uninstall" in c for c in sh5.cmds))
sh6 = FakeSh(False); inst6 = []
def fi6(p):
    inst6.append(p); sh6.has = True
    return 0, "Success"
rp.Dev(sh6, fi6, log=lambda m: None).ensure_launcher(apk)
ck("cài CloudBlue Home xong → đặt ảnh nền CloudBlue (cb_bg 0)", any("vn.cloudblue.launcher.CFG" in c and "cb_bg 0" in c for c in sh6.cmds))

print("\n6. công cụ cai-may-that 09/12a dùng cách sửa")
cm = open(os.path.join(ROOT, "windows", "cai-may-that.pyw"), encoding="utf-8").read()
ck('VER = "09/12a"', 'VER = "09/12a"' in cm)
ck("hộp chưa đạt có cách sửa + hỏi tự sửa", "issue_fix(x)" in cm and "_fix_then_verify" in cm and "TỰ SỬA" in cm)
ck("bước Tự làm hết khoá màn chính truyền launcher_apk", cm.count("lock_home(launcher_apk=apk)") >= 2)

print(f"\n{OK}/{OK + FAIL} pass ({FAIL} lỗi)")
sys.exit(1 if FAIL else 0)
