# -*- coding: utf-8 -*-
"""20/12r1 — máy thật chỉ hiện CH Play + Chrome (chủ shop 20/12 05:00). Dữ liệu lấy từ bo SM-G965N thật (fixtures/s9n_rommod_2012.txt)."""
import os, re, sys
sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")]
import realphone as rp, realtools as rt, real_block as rb

n = bad = 0
def ck(name, ok, detail=""):
    global n, bad
    n += 1; bad += (not ok)
    print(("  ✓ " if ok else "  ✗ ") + name + ("" if ok else f" :: {detail}"))

sec, cur = {}, None
for ln in open(os.path.join(HERE, "fixtures", "s9n_rommod_2012.txt"), encoding="utf-8"):
    if ln.startswith("## "): cur = ln[3:].strip(); sec[cur] = []
    else: sec[cur].append(ln.rstrip("\n"))
LAUNCH, THIRD_F, OFF = ("\n".join(sec[k]) for k in ("LAUNCH", "THIRD_F", "OFF"))
GAME = "app.realmoflegends.game"
third_all = sorted(re.findall(r"=([\w.]+)$", THIRD_F, re.M))


class Bo:
    """Bo giả trả lời như bo thật; nhớ app đã tắt / biểu tượng đã ẩn / sổ."""
    def __init__(self, rooted=True, settings_ok=True, third_rc=0, extra_launch=(), extra_third=()):
        self.cmds, self.off, self.ic, self.so = [], set(rp.parse_pkgs(OFF)), set(), []
        self.rooted, self.settings_ok, self.third_rc = rooted, settings_ok, third_rc
        self.launch = [l.strip() for l in LAUNCH.splitlines() if "/" in l] + list(extra_launch)
        self.third_f = THIRD_F + "".join("\n" + x for x in extra_third)
        self.third = sorted(re.findall(r"=([\w.]+)$", self.third_f, re.M))
        self.all = sorted(set(c.split("/")[0] for c in self.launch) | set(self.third) | self.off)
    def visible(self): return [c for c in self.launch if c.split("/")[0] not in self.off and c not in self.ic]
    def __call__(self, c, timeout=30):
        self.cmds.append(c)
        if c == "su -c id": return (0, "uid=0(root)") if self.rooted else (1, "su: not found")
        if c.startswith("cmd package query-activities"): return 0, "\n".join("    " + x for x in self.visible())
        if c == "cmd package resolve-activity --brief -a android.settings.SETTINGS":
            hid = any(x.startswith("com.android.settings/") for x in self.ic)
            return 0, "com.android.settings/.homepage.SettingsHomepageActivity" if self.settings_ok or not hid else "No activity found"
        if c.startswith("pm list packages -3 -f"): return 0, self.third_f
        if c.startswith("pm list packages -3"): return self.third_rc, "" if self.third_rc else "\n".join("package:" + p for p in self.third)
        if c.startswith("pm list packages -d"): return 0, "\n".join("package:" + p for p in sorted(self.off))
        if c == "pm list packages": return 0, "\n".join("package:" + p for p in self.all)
        m = re.match(r"pm disable-user --user 0 (\S+)$", c)
        if m: self.off.add(m.group(1)); return 0, "new state: disabled-user"
        m = re.match(r"su -c 'pm (disable|enable) (\S+)'$", c)
        if m:
            x = m.group(2).replace("\\$", "$")
            (self.ic.add if m.group(1) == "disable" else self.ic.discard)(x)
            return 0, f"Component {{{x}}} new state: {m.group(1)}d"
        m = re.match(r"su -c 'for c in (.+); do echo \$c >> /data/adb/cb_icons_off; done'$", c)
        if m: self.so += m.group(1).replace("\\$", "$").split(); return 0, ""
        if "cat /data/adb/cb_icons_off" in c: return 0, "\n".join(self.so)
        m = re.match(r"pm enable (?:--user 0 )?(\S+)", c)
        if m: self.off.discard(m.group(1)); return 0, "new state: enabled"
        return 0, ""
dev = lambda b: rp.Dev(b, model="SM-G965N", log=lambda *a: None)

print("1. Nhận ra app nhà máy cài kèm")
pre = rp.parse_preload_pkgs(THIRD_F)
ck("đủ app Samsung cài kèm", {"com.microsoft.office.excel", "com.microsoft.skydrive", "com.facebook.katana", "com.samsung.android.spay",
   "com.sec.android.app.sbrowser", "com.google.android.apps.photos", "com.sec.android.app.popupcalculator"} <= set(pre), pre)
ck("game khách tải từ CH Play + app shop cài qua adb KHÔNG bị tính", not {GAME, "com.topjohnwu.magisk", "com.aefyr.sai", "vn.cloudblue.launcher", "vn.cloudblue.gsfid"} & set(pre), pre)
ck("Android 11+ (~~mã==) và Android 7 (gói-1) là app cài sau", rp.parse_preload_pkgs(
   "package:/data/app/~~a1b2==/com.roblox.client-x9==/base.apk=com.roblox.client\npackage:/data/app/com.zing.zalo-1/base.apk=com.zing.zalo\npackage:/data/app/com.x.y-1/com.x.y-1.apk=com.x.y") == [])
ck("dữ liệu rỗng / lạ không nổ", rp.parse_preload_pkgs("") == [] and rp.parse_preload_pkgs("Error: closed") == [] and rp.parse_preload_pkgs(None) == [])

print("2. Dọn xong chỉ còn CH Play + Chrome + game của khách")
b = Bo(); h = dev(b).hide_extra_apps(); left = sorted(c.split("/")[0] for c in b.visible())
ck("còn đúng 3 biểu tượng (+ CloudBlue Home)", left == sorted(["com.android.chrome", "com.android.vending", GAME, "vn.cloudblue.launcher"]), left)
ck("game KHÔNG bị tắt / ẩn", GAME not in b.off and not any(GAME in c for c in b.cmds))
ck("Cài đặt, Files, SAI, Magisk chỉ ẩn biểu tượng, KHÔNG tắt gói", not {"com.android.settings", "com.sec.android.app.myfiles", "com.aefyr.sai", "com.topjohnwu.magisk"} & b.off
   and {"com.android.settings/.Settings", "com.topjohnwu.magisk/.ui.MainActivity"} <= b.ic, b.ic)
ck("không gỡ app nào, không khởi động lại", not any(re.search(r"uninstall|reboot|pm clear", c) for c in b.cmds))
ck("chạy lại lần 2 không làm thêm gì", (lambda x: not x["disabled"] and not x["hidden_icons"])(dev(b).hide_extra_apps()))
ck("🚫 Tắt hẳn máy → hiện lại đủ biểu tượng đã ẩn", dev(b).unlock_home() and not b.ic, b.ic)

print("3. Trường hợp dễ hỏng")
b = Bo(settings_ok=False); dev(b).hide_extra_apps()
ck("đời máy ẩn Cài đặt là mất lối vào → tự bật lại, không ghi sổ", "com.android.settings/.Settings" not in b.ic and not any("settings" in x for x in b.so))
b = Bo(rooted=False); h = dev(b).hide_extra_apps()
ck("bo chưa root: vẫn tắt app thừa, không gọi su pm", h["disabled"] and not any("su -c 'pm" in c for c in b.cmds))
b = Bo(third_rc=1); off0 = set(b.off); h = dev(b).hide_extra_apps()
ck("adb chập chờn (không đọc được danh sách app khách) → KHÔNG tắt gì", b.off == off0 and not b.ic and not h["disabled"], b.off - off0)
b = Bo(extra_launch=["com.ea.gp.simsmobile/.Main", "com.kt.wificm/.tab.FragmentTabs"], extra_third=["package:/data/app/com.ea.gp.simsmobile-Zz==/base.apk=com.ea.gp.simsmobile"]); dev(b).hide_extra_apps()
ck("game có chữ « ims » trong tên vẫn hiện · KT WiFi hệ thống thì ẩn", "com.ea.gp.simsmobile/.Main" in b.visible() and "com.kt.wificm/.tab.FragmentTabs" in b.ic)

print("4. Bộ chặn app không bật lại đồ đã ẩn")
b = Bo(); dev(b).hide_extra_apps(); b.off.add(GAME)
r = rb.keep_and_reenable_apps(b, serial="x", baseline_obj={"user_pkgs": []}, state_path="", cfg={"on": False}, enable_disabled=True)
ck("chỉ bật lại game bị tắt nhầm, giữ ẩn Excel / OneDrive…", r["enabled"] == [GAME], r["enabled"])

print("5. Công cụ › 🔓 Root nối thẳng Magisk")
def su(cmd, t=20):
    if cmd == "su -c id": return "uid=0(root)"
    if cmd.startswith("pm list packages -U -3"): return "\n".join(f"package:{p} uid:{10100 + i}" for i, p in enumerate(third_all))
    if cmd.startswith("pm list packages -3 -d"): return "\n".join("package:" + p for p in pre)
    return ""
ck("danh sách chọn app root chỉ có app của khách", rt.real_rootcfg_get(su)["installed"] == [GAME], rt.real_rootcfg_get(su)["installed"])
got = []
ok, msg = rt.real_rootcfg_set(lambda c, t=20: (got.append(c), su(c, t))[1], True, [GAME])
uid = 10100 + third_all.index(GAME)
ck("bật root cho app → ghi quyền vào Magisk, không cần mở app Magisk", ok and any("root_access" in c and "3)" in c for c in got) and any(f"VALUES({uid},2," in c for c in got)
   and not any("am start" in c for c in got), msg)

print("6. Không còn gọi thẳng biểu tượng Cài đặt đã ẩn")
for f in (r"realphone/real_api.py", r"windows/realtools.py", r"realphone/real_daemon.py", r"realphone/real_stream.py"):
    ck(f, "com.android.settings/.Settings" not in open(os.path.join(ROOT, f), encoding="utf-8").read())
src = open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8").read()
ck("chỉ soát máy trong kho, không đụng máy đang thuê", "if bg and hasattr(dv, \"hide_icons\")" in src)
print(f"\n{n - bad}/{n} đạt"); sys.exit(1 if bad else 0)
