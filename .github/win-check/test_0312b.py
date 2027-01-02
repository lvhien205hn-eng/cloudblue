#!/usr/bin/env python3
"""03/12b–c · 🏠 CLOUDBLUE HOME (màn hình chính riêng trong máy khách) + 🔎 quét nhãn giả lập — thử bằng máy giả:
   1. phonectl: file app phải khớp sha256 mới dùng; tự tải bản mới; cài + đặt làm màn hình chính; khách đổi lại / gỡ → tự đặt lại (khoá);
      đang mở app của khách thì không bị kéo về màn chính; gỡ thì trả đúng màn hình chính cũ; chỉnh cỡ hiển thị hộ khách
   2. phonectl brandscan: chỉ đọc thông tin hệ thống, che địa chỉ IP, mỗi bản Android 1 máy
   3. cloudphoned: công tắc web (true / "remove" / còn lại), MẶC ĐỊNH TẮT, canh ~2 phút, báo kết quả quét có hạn + cắt gọn
   4. 🔒 tách ổ chung của giả lập: mỗi máy chỉ thấy Tải xuống / Ảnh… của chính mình; ổ riêng từng máy và ổ của trình cài để nguyên
   5. dấu bản / số đời / lớp bảo vệ của bản 03/12d
"""
import ast, hashlib, io, json, os, re, sys, tempfile, time, types, contextlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:1200], flush=True)


def rd(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def pick(src, names, g, fname="x.py"):
    for node in ast.parse(src).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Assign)) and (getattr(node, "name", None) in names or
                (isinstance(node, ast.Assign) and any(getattr(t, "id", "") in names for t in node.targets))):
            exec(compile(ast.Module(body=[node], type_ignores=[]), fname, "exec"), g)
    return g


CPD, SUA, PCS, CHK = rd("cloudphoned.py"), rd("windows", "sua-tat-ca.py"), rd("windows", "phonectl.py"), rd(".github", "guard", "check.py")
PKG = "vn.cloudblue.launcher"; STOCK = "com.mumu.launcher/.Launcher"; FILESP = "com.android.externalstorage"
home = tempfile.mkdtemp(prefix="cb0312b_")
os.makedirs(os.path.join(home, "redroid")); os.makedirs(os.path.join(home, "logs"))


def _brand_on(D, c):
    """10/12z: đếm app giả lập còn bật theo ĐÚNG danh sách trong lệnh hỏi trạng thái (grep -c -E '^package:(...)$') như máy thật."""
    m = re.search(r"grep -c -E '\^package:\(([^)]*)\)\$'", c)
    lst = {x.replace("[.]", ".") for x in m.group(1).split("|")} if m else set(D.brand)
    return len([p for p in D.brand if p in lst])


class Dev:
    def __init__(s, sdk="32"):
        s.pkgs = set(); s.files = {}; s.home = STOCK; s.top = "com.mumu.launcher"; s.log = []; s.keys = 0; s.am = []; s.fail = []; s.sdk = sdk; s.booted = True
        s.mounts = ["/dev/block/vda /data ext4 rw 0 0"]; s.root = True; s.bad = set(); s.fixable = True
        s.vols = ["private mounted null", "emulated;0 mounted null"]; s.sm_ok = True; s.roots = ["Internal storage"]; s.brand = set(); s.cmds = []; s.disabled = set(); s.can_off = True; s.uptime = 500000; s.adbroot = False; s.root_sticks = True; s.hidden_share = False; s.vol_sticky = False; s.can_off_root = True; s.fix_root = True; s.wm = "Physical size: 720x1280\nPhysical density: 320\n"


DEVS = {16384: Dev()}
NET = {"n": 0, "json": None, "apk": None}


def adb(*a, timeout=None):
    a = list(a); out = ""
    D = DEVS[int(a[1].split(":")[1])] if a[:1] == ["-s"] else None
    if D is None: return types.SimpleNamespace(stdout="", stderr="", returncode=0)
    a = a[2:]; D.log.append(a)
    if a[0] == "install":
        if D.fail: out = D.fail.pop(0)
        else: D.pkgs.add(PKG); out = "Performing Streamed Install\nSuccess"
    elif a[0] == "uninstall":
        D.pkgs.discard(PKG); out = "Success"
        if D.home.startswith(PKG): D.home = ""                      # Android: app mặc định bị gỡ → chưa có mặc định
    elif a[0] == "shell":
        c = a[1]
        if c.startswith("echo M="):
            out = "M=%s\nP=%s\nH=%s\nE=%d\n" % (D.files.get(".cb_home", ""), "package:/data/app/~~x/base.apk" if PKG in D.pkgs else "", D.home or "No activity found", _brand_on(D, c)) + "U=%d\n" % D.uptime
        elif re.match(r"echo \w+ > /data/local/tmp/\.cb_home$", c): D.files[".cb_home"] = c.split()[1]
        elif ".cb_home_old ] || echo" in c:
            if not D.files.get(".cb_home_old"): D.files[".cb_home_old"] = re.search(r"echo '([^']+)'", c).group(1)
        elif c.startswith("cmd package set-home-activity"):
            comp = c.split()[3]
            if comp.split("/")[0] in D.pkgs | {"com.mumu.launcher"}: D.home = comp; out = "Success"
            else: out = "Error: Package not found"
        elif "ResumedActivity" in c: out = "  ResumedActivity: ActivityRecord{1a2b u0 %s/.Main t12}" % D.top
        elif c == "input keyevent 3": D.keys += 1; D.top = D.home.split("/")[0]
        elif c.startswith("cat /data/local/tmp/.cb_home_old"): out = D.files.get(".cb_home_old", "")
        elif "query-activities" in c and "category.HOME" in c: out = "2 activities found:\n  %s/.Home\n  %s\n" % (PKG, STOCK)
        elif c.startswith("rm -f /data/local/tmp/.cb_home"): D.files.clear()
        elif c.startswith("am start -n"): D.am.append(c)
        elif c.startswith("cat /proc/mounts; echo '#VOLS#'"):
            is_mp = D.hidden_share or any(m.split()[1] == "/mnt/shared/MuMuShared" for m in D.mounts)       # stat: số thiết bị khác thư mục cha = là điểm gắn
            out = "\n".join(D.mounts) + "\n#VOLS#\n" + "\n".join(D.vols) + "\n#DEV#\n" + ("10 77 " if is_mp else "10 10 ")
        elif c.startswith("grep -q -x " + FILESP + " /data/local/tmp/.cb_hidden"):                      # files_root_hide: kiểm lại sau khi tắt bằng root
            if FILESP not in D.files.get(".cb_hidden", ""): D.files[".cb_hidden"] = D.files.get(".cb_hidden", "") + FILESP + "\n"
            out = "OFF=%d\n" % (1 if FILESP in D.disabled else 0)
        elif c.startswith(("umount -l ", "sm unmount ")):
            D.cmds.append(c)
            if D.root:
                gone = set(re.findall(r"(?:^|; )umount -l '([^']+)'", c))
                D.mounts = [m for m in D.mounts if m.split()[1] not in gone]
            if D.sm_ok:
                gv = set(re.findall(r"(?:^|; )sm unmount '([^']+)'", c))
                D.vols = [v for v in D.vols if v.split()[0] not in gv]
        elif c.startswith(("su -c \"rmdir ", "for p in com.android.externalstorage")): D.cmds.append(c)
        elif c.startswith("content query --uri content://com.android.externalstorage.documents/root --projection title"):   # quyền thường của adb (Android 15)
            gone15 = D.sdk == "35" and not any(v.startswith("MuMuShared mounted") for v in D.vols)
            out = ("Could not find provider: com.android.externalstorage.documents" if FILESP in D.disabled
                   else "".join("Row: %d title=%s\n" % (i, t) for i, t in enumerate(D.roots) if not (gone15 and "Shared" in t)))
        elif c.startswith("su -c 'content query"):
            out = ("Could not find provider: com.android.externalstorage.documents" if FILESP in D.disabled
                   else "".join("Row: %d title=%s\n" % (i, t) for i, t in enumerate(D.roots)) if D.root else "/system/bin/sh: su: inaccessible or not found")
        elif c.startswith("(pm disable-user --user 0 " + FILESP):
            D.cmds.append(c)
            if D.can_off: D.disabled.add(FILESP)
            if FILESP not in D.files.get(".cb_hidden", ""): D.files[".cb_hidden"] = D.files.get(".cb_hidden", "") + FILESP + "\n"
            out = "OFF=%d\n" % (1 if FILESP in D.disabled else 0)
        elif c.startswith("for p in ") and "pm disable-user" in c:     # 10/12z: chỉ tắt đúng BRAND_APPS có trong lệnh (com.mumu.store được GIỮ)
            lst = c[len("for p in "):].split(";")[0].split()
            for p in sorted(D.brand):
                if p in lst: out += "HID=%s\n" % p; D.files[".cb_hidden"] = (D.files.get(".cb_hidden", "") + p + "\n")
            D.brand = {p for p in D.brand if p not in lst}
        elif c.startswith("cat /data/local/tmp/.cb_hidden"): out = D.files.get(".cb_hidden", "")
        elif c.startswith("pm enable "):
            for p in re.findall(r"pm enable ([\w.]+)", c):
                if p == FILESP: D.disabled.discard(p)
                else: D.brand.add(p)
        elif c.startswith("for d in Download"): out = "".join("BAD=%s\n" % d for d in sorted(D.bad)) + "W_END\n"
        elif c.startswith("sh -c 'ref=/data/media/0/Documents"):
            if D.fixable: D.bad.clear()
        elif c == "wm size; wm density": out = D.wm
        elif c.startswith("settings put global cb_dpi_default"): D.cmds.append(c)
        elif c == "getprop ro.build.version.sdk": out = D.sdk
        elif c.startswith("getprop |"): out = "[ro.product.manufacturer]: [Netease]\n[nemud.player_ip]: [192.0.2.44]\n[ro.build.display.id]: [MuMu 12]"
        elif c.startswith("pm list packages -s"): out = "com.mumu.launcher\ncom.mumu.store\ncom.netease.mumu.cloner"
        elif c.startswith("dumpsys mount"): out = "VolumeInfo{public:8,1}:\n  fsLabel=MuMu Shared Folder\n  path=/storage/0000-0000 internalPath=/mnt/media_rw/0000-0000"
        elif c.startswith("sm list-volumes"): out = "private mounted null\npublic:8,1 mounted 0000-0000"
    return types.SimpleNamespace(stdout=out, stderr="", returncode=0)


def phones(): return {"phones": [{"name": "cp_%d" % p, "port": p} for p in sorted(DEVS)]}


G = {"os": os, "re": re, "json": json, "time": time, "hashlib": hashlib, "HOME": home, "CONF": {}, "adb": adb, "_HOME_CACHE": {},
     "HOMES": {PKG, "com.mumu.launcher", "com.android.launcher3"}, "CPSU_API": "https://api.invalid/", "CPSU_RAW": "https://raw.invalid/",
     "vms": lambda: {}, "load": phones, "is_running": lambda n, p=None, v=None: True, "booted": lambda port: DEVS[port].booted,
     "CONF": {"HOME_BG": "0"}, "adb_connect": lambda port: None, "EMU": "mumu", "PCTL_SUB": "03/12l", "android_ready": lambda *a: True,
     "BOOT_WAIT": 300, "IDX": lambda p: None, "_op_busy": lambda i: False, "_restart_write": lambda n: None}   # 04/12e: home_heal (máy kẹt khởi động)
pick(PCS, {"LCH_DIR", "LCH_APK", "LCH_JSON", "LCH_FLAG", "LCH_PKG", "LCH_HOME", "LCH_SYNC_S", "_CMP_RX", "launcher_on", "launcher_file", "_lch_get", "launcher_sync",
           "_lch_state", "LCH_VER_F", "lch_gen", "lch_may_upgrade", "lch_srv_ver", "launcher_ver", "_lch_dev_ver", "set_launcher", "unset_launcher", "cmd_launcher", "BRAND_F", "BRAND_RX", "brand_scan", "cmd_brandscan", "HOME_ST_F",
           "SHARE_LOCK", "SHARE_FS", "SHARE_SRC_RX", "SHARE_SKIP_F", "SHARE_SKIP_S", "SHARE_DIRS", "share_mps", "_share_skip", "share_lock",
           "share_vols", "SHARE_LBL_F", "SHARE_LBL_RX", "_share_lbl", "share_labels", "BRAND_APPS", "brand_hide", "brand_unhide", "_LCH_E", "_LCH_B", "HOME_BG", "HOME_BG_MARK", "HOME_BG_SH", "home_bg",
           "FILES_ROOT_HIDE", "FILES_PROV", "files_root_hide", "_LCH_U", "HOME_SW", "home_dpi_plan", "home_dpi", "SHARE_ROOT_F", "_share_tries", "SHARE_TOP", "LOOK_CMD", "_SHARE_WHY",
           "HEAL_S", "HEAL_GAP", "HEAL_F", "HOME_NUDGE_S", "_heal_load", "_heal_put", "heal_hold", "heal_need", "home_heal", "_home_old"}, G, "phonectl.py")
def _dg_root_fake(port, script, timeout=900):
    """Giả _dg_root của phonectl: máy cho "adb root" (D.adbroot) → chạy script bằng root; không → None."""
    D = DEVS[port]; D.cmds.append("ROOT: " + script)
    if not D.adbroot: return None
    if script.startswith("pm disable-user --user 0 " + FILESP):
        if D.can_off_root: D.disabled.add(FILESP)
        return "ok DG_END"
    if script.startswith("ref=/data/media/0/Documents"):
        if D.fix_root: D.bad.clear()
        return "ok DG_END"
    if D.root_sticks:
        gone = set(re.findall(r"umount -l (\S+?);", script)); D.mounts = [m for m in D.mounts if m.split()[1] not in gone]
        if "/mnt/shared/MuMuShared" in gone: D.hidden_share = False
        if not D.vol_sticky:
            gv = set(re.findall(r"sm unmount (\S+?);", script)); D.vols = [v for v in D.vols if v.split()[0] not in gv]
    return "ok DG_END"
G["_dg_root"] = _dg_root_fake


def fake_get(fn):
    NET["n"] += 1
    return NET["json"] if fn.endswith(".json") else NET["apk"]


G["_lch_get"] = fake_get


def publish(seed, ver, pkg=PKG, bad=False):
    apk = (b"PK" + bytes([seed]) * 40000)
    NET["apk"] = apk + (b"x" if bad else b"")
    NET["json"] = json.dumps({"ver": ver, "sha256": hashlib.sha256(apk).hexdigest(), "pkg": pkg, "home": PKG + "/.Home"}).encode()
    return hashlib.sha256(apk).hexdigest()[:12]


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): r = fn(*a, **k)
    return r, buf.getvalue()


A = lambda **k: types.SimpleNamespace(**dict(dict(name="", all=False, force=False, off=False, guard=False, size=None, flagged=False, since=0), **k))

# ------------------------------------------------------------------ 1. file app + tự tải
print("1. phonectl · file CloudBlue Home trên máy chủ: phải khớp sha256 mới dùng, tự tải bản mới")
ck("MẶC ĐỊNH TẮT: chưa có công tắc + chưa có file → launcher_on() sai, launcher_file() rỗng", G["launcher_on"]() is False and G["launcher_file"]() == (None, ""))
v1 = publish(1, "1.6")
(r, out) = quiet(G["launcher_sync"])
ck("GitHub có bản 1.6 → tải về, đối chiếu sha256, dùng được", r == (G["LCH_APK"], v1) and "1.6" in out and NET["n"] == 2, (r, out))
n0 = NET["n"]; (r, _) = quiet(G["launcher_sync"])
ck("gọi lại trong 20 phút → không hỏi GitHub nữa (đỡ tốn mạng), vẫn trả file đang có", NET["n"] == n0 and r[1] == v1)
publish(2, "1.7", bad=True)
(r, out) = quiet(G["launcher_sync"], force=True)
ck("bản mới tải về KHÔNG khớp sha256 (tải dở / bị thay) → không thay file, vẫn dùng bản cũ", r[1] == v1 and G["launcher_file"]()[1] == v1, (r, out))
publish(3, "9.9", pkg="com.evil.app")
(r, _) = quiet(G["launcher_sync"], force=True)
ck("cblauncher.json ghi gói khác vn.cloudblue.launcher → không nhận", r[1] == v1)
open(G["LCH_APK"], "ab").write(b"!")
ck("file APK trên máy chủ bị sửa sau khi tải → launcher_file() từ chối (không bao giờ cài file lạ vào máy khách)", G["launcher_file"]() == (None, ""))
v1 = publish(1, "1.6"); quiet(G["launcher_sync"], force=True)
ck("… lượt hỏi sau tự tải lại bản đúng", G["launcher_file"]()[1] == v1)
G["CONF"]["LAUNCHER"] = "1"; a1 = G["launcher_on"](); G["CONF"]["LAUNCHER"] = "0"; open(G["LCH_FLAG"], "w").write("1"); a2 = G["launcher_on"]()
G["CONF"].pop("LAUNCHER"); a3 = G["launcher_on"](); open(G["LCH_FLAG"], "w").write("*"); a4 = G["launcher_on"]("cp_x")
open(G["LCH_FLAG"], "w").write("cp_a\ncp_b"); a5 = (G["launcher_on"]("cp_a"), G["launcher_on"]("cp_b"), G["launcher_on"]("cp_c"), G["launcher_on"]()); os.remove(G["LCH_FLAG"])
ck("công tắc: LAUNCHER=1 trong conf → bật · LAUNCHER=0 thắng công tắc web · launcher.on = \"*\" → mọi máy", a1 and not a2 and a3 and a4, (a1, a2, a3, a4))
ck("chế độ THỬ: launcher.on ghi tên máy → chỉ đúng các máy đó được cài lúc bật, máy khác không", a5 == (True, True, False, False), a5)

# ------------------------------------------------------------------ 2. cài + khoá
print("2. phonectl · cài + đặt làm màn hình chính, khách đổi lại / gỡ thì tự đặt lại")
D = DEVS[16384]
(r, out) = quiet(G["set_launcher"], "cp_16384", 16384)
ck("máy mới (đang đứng ở màn hình chính của giả lập) → cài, ghi dấu bản, nhớ màn hình chính cũ, đặt mặc định, bấm Home 1 lần",
   r is True and PKG in D.pkgs and D.files.get(".cb_home") == v1 and D.files.get(".cb_home_old") == STOCK and D.home == PKG + "/.Home" and D.keys == 1 and "🏠" in out, (r, D.__dict__, out))
ck("màn hình chính gốc của giả lập KHÔNG bị gỡ / tắt (nút đa nhiệm còn chạy nhờ nó)", not any("disable" in " ".join(x) or "pm hide" in " ".join(x) or (x[0] == "uninstall" and PKG not in x) for x in D.log), D.log)
D.log.clear(); (r, out) = quiet(G["set_launcher"], "cp_16384", 16384)
ck("lượt canh sau, máy đã đúng → không làm gì, chỉ tốn 1 lệnh adb, không in gì", r is False and len(D.log) == 1 and out == "", (r, D.log, out))
D.home = STOCK; D.top = "com.roblox.client"; D.keys = 0; D.log.clear()
(r, out) = quiet(G["set_launcher"], "cp_16384", 16384, quiet=True)
ck("KHOÁ: khách đổi lại màn hình chính cũ → tự đặt lại CloudBlue; khách đang mở app thì KHÔNG bị kéo về màn chính; không cài lại",
   r is True and D.home == PKG + "/.Home" and D.keys == 0 and not any(x[0] == "install" for x in D.log) and "bị đổi sang com.mumu.launcher" in out, (r, D.log, out))
ck("… dấu màn hình chính cũ vẫn là của giả lập (không bị ghi đè bằng CloudBlue)", D.files.get(".cb_home_old") == STOCK)
D.pkgs.discard(PKG); D.home = STOCK; D.top = "com.mumu.launcher"; D.log.clear()
(r, out) = quiet(G["set_launcher"], "cp_16384", 16384, quiet=True)
ck("KHOÁ: khách gỡ app → cài lại + đặt lại, đang ở màn hình chính cũ thì đưa về màn mới", r is True and PKG in D.pkgs and D.home == PKG + "/.Home" and D.keys == 1 and "khách đã gỡ" in out, (r, out))
v2 = publish(4, "1.7"); quiet(G["launcher_sync"], force=True); D.keys = 0; D.top = PKG; D.log.clear()
(r, out) = quiet(G["set_launcher"], "cp_16384", 16384, quiet=True)
ck("ra bản app mới → cài đè (giữ cách xếp biểu tượng của khách), không đặt lại mặc định, không bấm Home",
   r is True and D.files[".cb_home"] == v2 and ["install", "-r", G["LCH_APK"]] in D.log and not any("set-home-activity" in " ".join(x) for x in D.log) and D.keys == 0, (r, D.log))
D.files[".cb_home"] = "cu"; D.fail = ["Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: signatures do not match]"]; D.log.clear()
(r, out) = quiet(G["set_launcher"], "cp_16384", 16384, quiet=True)
ck("máy đang có bản thử ký khoá khác → gỡ bản thử rồi cài bản chính, đặt lại mặc định", r is True and ["uninstall", PKG] in D.log and D.home == PKG + "/.Home" and D.files[".cb_home"] == v2, (r, D.log, out))
D.files[".cb_home"] = "cu"; D.fail = ["Failure [INSTALL_FAILED_INSUFFICIENT_STORAGE]"]; D.log.clear()
(r, out) = quiet(G["set_launcher"], "cp_16384", 16384, quiet=True)
ck("máy hết chỗ, cài không được → báo ⚠, trả None, không ghi dấu bản mới (lượt sau thử lại)", r is None and "⚠" in out and D.files[".cb_home"] == "cu", (r, out))
quiet(G["set_launcher"], "cp_16384", 16384, quiet=True)
os.remove(G["LCH_APK"]); D.log.clear(); (r, out) = quiet(G["set_launcher"], "cp_16384", 16384, quiet=True)
ck("máy chủ chưa có file app hợp lệ → không đụng vào máy khách (0 lệnh adb)", r is None and D.log == [], (r, D.log))
quiet(G["launcher_sync"], force=True)

print("3. phonectl · lệnh launcher: canh cả máy chủ, chỉnh cỡ hộ khách, gỡ")
DEVS[16416] = Dev(); DEVS[16448] = Dev(); DEVS[16448].booted = False
(_, out) = quiet(G["cmd_launcher"], A(all=True, guard=True))
ck("launcher --all --guard: máy chưa có → cài; máy ĐANG KHỞI ĐỘNG bỏ qua (wait_boot lo); in tổng kết vì có thay đổi",
   PKG in DEVS[16416].pkgs and PKG not in DEVS[16448].pkgs and "LAUNCHER_KQ may=2 xong=2 doi=1 loi=0 o_chung_loi=0" in out, out)
st = json.load(open(G["HOME_ST_F"], encoding="utf-8"))
ck("… ghi logs/home-status.json cho web admin (số máy, bản app, tình trạng ổ chung)", st["n"] == 2 and st["ok"] == 2 and st["all"] is True and st["ver"] == v2 and st["sh_ok"] == 2 and st["sh_bad"] == 0, st)
(_, out) = quiet(G["cmd_launcher"], A(all=True, guard=True))
ck("… lượt canh sau không có gì đổi → không in gì (nhật ký máy chủ không bị rác)", out == "", out)
open(G["LCH_FLAG"], "w").write("cp_16448"); DEVS[16448].booted = True
(_, out) = quiet(G["cmd_launcher"], A(all=True, flagged=True, guard=True)); os.remove(G["LCH_FLAG"])
ck("03/12d launcher --all --flagged: CHỈ máy có tên trong launcher.on được cài (máy mới / máy thử) — tổng kết đếm đúng 1 máy",
   PKG in DEVS[16448].pkgs and "LAUNCHER_KQ may=1 xong=1 doi=1" in out, out)
quiet(G["unset_launcher"], "cp_16448", 16448); DEVS[16448].booted = False; DEVS[16448].log.clear(); DEVS[16448].files.clear()
# --- 03/12f: cỡ hiển thị mặc định của máy dùng giao diện CloudBlue (450 dp)
hp = G["home_dpi_plan"]
ck("03/12f home_dpi_plan: máy 720×1280 mật độ gốc 320 (360 dp) → mặc định mới 256 (450 dp), có đặt; máy 1080×1920 gốc 480 → 384",
   hp("Physical size: 720x1280\nPhysical density: 320\n") == (256, True) and hp("Physical size: 1080x1920\nPhysical density: 480\n") == (384, True))
ck("… khách ĐÃ tự chỉnh cỡ (mật độ đang dùng khác mức gốc) → KHÔNG đổi cỡ của khách, chỉ ghi mốc mặc định; máy đổi độ phân giải (mức gốc tính theo cỡ mới) chưa chỉnh → đặt",
   hp("Physical size: 720x1280\nPhysical density: 320\nOverride density: 280\n") == (256, False)
   and hp("Physical size: 720x1280\nOverride size: 1080x1920\nPhysical density: 320\nOverride density: 480\n") == (384, True))
ck("… không đọc được màn / HOME_SW=0 → không làm gì", hp("") is None and hp("Physical size: 720x1280\nPhysical density: 320\n", sw=0) is None)
DP = DEVS[16810] = Dev()
(r, out) = quiet(G["set_launcher"], "cp_16810", 16810)
ck("máy LẦN ĐẦU dùng giao diện CloudBlue → đặt cỡ mặc định mới + ghi cb_dpi_default (nút Cỡ mặc định trả về mức này)",
   r is True and DP.cmds == ["settings put global cb_dpi_default 256; wm density 256"] and "📐" in out, (DP.cmds, out))
DP.cmds.clear(); v3 = publish(9, "1.30"); quiet(G["launcher_sync"], force=True); quiet(G["set_launcher"], "cp_16810", 16810)
ck("… lần sau app chỉ CẬP NHẬT bản mới → không đụng cỡ khách đang dùng", DP.cmds == [] and DP.files[".cb_home"] == v3, DP.cmds)
quiet(G["unset_launcher"], "cp_16810", 16810); del DEVS[16810]
# --- 03/12f: chế độ "máy mới + máy khởi động lại"
OLD = DEVS[16800] = Dev(); OLD.uptime = 90000                       # máy cũ: bật từ hơn 1 ngày trước, chưa từng có giao diện mới
NEWB = DEVS[16801] = Dev(); NEWB.uptime = 120                       # máy vừa khởi động lại 2 phút trước
cut = int(time.time()) - 3600                                        # admin bật chế độ này 1 giờ trước
(_, out) = quiet(G["cmd_launcher"], A(all=True, guard=True, since=cut))
ck("03/12f launcher --since: máy cũ ĐANG CHẠY từ trước mốc → không đụng (chỉ 1 lệnh hỏi); máy vừa khởi động lại sau mốc → cài + đặt giao diện mới",
   PKG not in OLD.pkgs and len(OLD.log) == 1 and PKG in NEWB.pkgs and NEWB.home == PKG + "/.Home", (OLD.log, NEWB.pkgs, out))
NEWB.uptime = 400000; NEWB.home = STOCK; NEWB.top = "com.roblox.client"
(_, out) = quiet(G["cmd_launcher"], A(all=True, guard=True, since=cut))
ck("… máy ĐÃ dùng giao diện mới thì luôn được canh (khách đổi lại màn hình chính cũ → đặt lại) dù bật từ lâu", NEWB.home == PKG + "/.Home" and PKG not in OLD.pkgs, (NEWB.home, out))
OLD.uptime = 30
(_, out) = quiet(G["cmd_launcher"], A(all=True, guard=True, since=cut))
ck("… máy cũ vừa được khách khởi động lại → lượt canh kế tiếp đổi sang giao diện mới", PKG in OLD.pkgs and OLD.home == PKG + "/.Home", out)
for p_ in (16800, 16801): quiet(G["unset_launcher"], "cp_%d" % p_, p_); del DEVS[p_]
(_, out) = quiet(G["cmd_launcher"], A(name="cp_16416", size=7))
ck("launcher TÊN --size: gửi cỡ hiển thị cho đúng máy đó, số ngoài khoảng bị kẹp về 0..3", DEVS[16416].am == ["am start -n %s/.Home --ei cb_scale 3" % PKG] and DEVS[16384].am == [], DEVS[16416].am)
(_, out) = quiet(G["cmd_launcher"], A())
ck("launcher (không tham số) → báo file + công tắc, không đụng máy nào", "file hợp lệ" in out and "công tắc: tắt" in out, out)
DEVS[16448].booted = True; D2 = DEVS[16448]; D2.log.clear()
(_, out) = quiet(G["cmd_launcher"], A(all=True, off=True, guard=True))
ck("launcher --all --off: gỡ app, trả ĐÚNG màn hình chính cũ đã nhớ, xoá dấu; máy không có app → không đụng",
   all(PKG not in DEVS[p].pkgs for p in DEVS) and DEVS[16384].home == STOCK and DEVS[16384].files == {} and not any(x[0] == "uninstall" for x in D2.log) and "doi=2" in out, (out, D2.log))

# ------------------------------------------------------------------ 3b. ổ chung
print("3b. phonectl · 🔒 tách máy khỏi ổ chung của giả lập (mỗi máy chỉ thấy dữ liệu của mình)")
MNT = ["/dev/block/vda /data ext4 rw 0 0", "/dev/fuse /mnt/user/0/emulated fuse rw 0 0",
       "MuMuShared /mnt/shared/MuMuShared mumuvmmsf rw,nodev,relatime 0 0", "MuMuShared /data/media/0/Download mumuvmmsf rw,nodev,relatime 0 0",
       "MuMuShared /mnt/pass_through/0/emulated/0/Download mumuvmmsf rw 0 0", "MuMuShared /data/media/0/Pictures mumuvmmsf rw 0 0",
       "private_shared /mnt/shared/private_shared mumuvmmsf rw 0 0", "install_apk /mnt/shared/install_apk mumuvmmsf rw 0 0",
       "keymap_config /mnt/shared/keymap_config mumuvmmsf rw 0 0", "products /mnt/shared/products mumuvmmsf rw 0 0",
       "MuMuShared /mnt/x'; reboot; ' mumuvmmsf rw 0 0"]
mp = G["share_mps"]("\n".join(MNT))
ck("share_mps: chỉ lấy điểm gắn Ổ CHUNG (4 điểm), dài trước; ổ riêng từng máy + ổ của trình cài (install_apk, keymap_config, products) để nguyên; đường dẫn có ký tự lạ bị bỏ",
   mp == ["/mnt/pass_through/0/emulated/0/Download", "/data/media/0/Download", "/data/media/0/Pictures", "/mnt/shared/MuMuShared"], mp)
ck("… /proc/mounts rỗng / không có ổ chia sẻ → không có gì để gỡ", G["share_mps"]("") == [] and G["share_mps"]("/dev/block/vda /data ext4 rw 0 0\ntmpfs /mnt tmpfs rw 0 0") == [])
S = DEVS[16500] = Dev(); S.mounts = list(MNT[:10])
(r, out) = quiet(G["share_lock"], "cp_16500", 16500)
keep = [m.split()[0] for m in S.mounts if "mumuvmmsf" in m]
ck("máy còn gắn ổ chung + adb có quyền root → gỡ cả 4 điểm, thư mục riêng ghi được → 🔒; private_shared / install_apk / keymap_config / products còn nguyên",
   r is True and "🔒" in out and keep == ["private_shared", "install_apk", "keymap_config", "products"], (r, out, keep))
S.log.clear(); (r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("lượt canh sau: máy đã riêng → 1 lệnh adb, không in gì", r is False and len(S.log) == 1 and out == "", (r, S.log))
S.mounts = list(MNT[:10]); S.root = False
(r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("adb của máy không có quyền root → báo ⚠ chưa tách được, không ghi sổ bỏ qua (lượt sau thử lại)", r is None and "chưa tách được" in out and not G["_share_skip"]("cp_16500"), (r, out))
S.root = True; S.bad = {"Download"}; S.fixable = True
(r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("gỡ xong mà Tải xuống riêng chưa ghi được (thư mục do giả lập tạo bằng root) → tự cho đúng chủ / quyền rồi kiểm lại → 🔒", r is True and S.bad == set() and "🔒" in out, (r, out))
S.mounts = list(MNT[:10]); S.bad = {"Download", "Pictures"}; S.fixable = False
(r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("sửa quyền không được → ⚠ nói rõ thư mục nào, ghi sổ: 7 ngày không đụng máy đó nữa (khởi động lại máy là về như cũ)",
   r is None and "Download, Pictures" in out and G["_share_skip"]("cp_16500") is True, (r, out))
S.mounts = list(MNT[:10]); S.log.clear(); (r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("… máy đang trong sổ bỏ qua → không gửi lệnh nào vào máy", r is False and S.log == [], (r, S.log))
json.dump({"cp_16500": int(time.time()) - 8 * 86400}, open(G["SHARE_SKIP_F"], "w")); S.bad = set()
(r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("… quá 7 ngày → thử lại", r is True, (r, out))
# --- 03/12d: theo kết quả quét máy thật
ck("03/12d share_vols: chỉ lấy Ổ ẢO / ổ rời đang gắn (MuMuShared, stub:…), không bao giờ lấy bộ nhớ trong; ổ chưa gắn bỏ qua",
   G["share_vols"]("private mounted null\nemulated;0 mounted null\nMuMuShared mounted 4121-aa\npublic:8,1 unmounted x\nstub:7 mounted y\nla;x mounted z") == ["MuMuShared", "stub:7"])
ck("… Android 12 máy thật: gỡ xong thì bỏ thư mục gắn /mnt/shared/MuMuShared (không đụng private_shared…) + cho app Files đọc lại danh sách ổ",
   any("rmdir '/mnt/shared/MuMuShared'" in c and "private_shared" not in c and "am force-stop $p" in c for c in S.cmds), S.cmds[-2:])
S.mounts = list(MNT[:10]); S.roots = ["Internal storage", "MuMu Shared Folder"]; G["FILES_ROOT_HIDE"] = False
(r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("gỡ xong mà app Files VẪN còn mục mang tên giả lập → nói rõ tên mục + ghi sổ cho web admin (để biết phải xử lý tiếp)",
   r is True and "app Files vẫn còn mục: MuMu Shared Folder" in out and G["_share_lbl"]().get("cp_16500") == ["MuMu Shared Folder"], (r, out))
# --- 03/12e: máy thật Android 12 — mục đó do app hệ thống của giả lập tự thêm, gỡ ổ chung xong vẫn còn
G["FILES_ROOT_HIDE"] = True; S.can_off = False; S.log.clear()
(r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("03/12e lượt canh sau, máy còn nợ mục đó nhưng không tắt được app → ⚠, vẫn ghi sổ (lượt sau thử lại)", r is False and "chưa ẩn được" in out and G["_share_lbl"]().get("cp_16500") == ["MuMu Shared Folder"], (r, out))
S.can_off = True
(r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("03/12e … tắt được app hệ thống đã thêm mục (com.android.externalstorage của giả lập — không sửa file của giả lập) → app Files hết mục mang tên giả lập; sổ sạch; ghi để launcher --off bật lại",
   r is True and FILESP in S.disabled and "🙈" in out and "cp_16500" not in G["_share_lbl"]() and FILESP in S.files.get(".cb_hidden", ""), (r, out, S.disabled))
S.log.clear(); (r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("… lượt sau nữa không còn gì để làm (1 lệnh adb, không in gì)", r is False and len(S.log) == 1 and out == "", (r, S.log))
G["brand_unhide"]("127.0.0.1:16500")
ck("… launcher --off bật lại app đó (app Files có lại mục duyệt cả bộ nhớ máy)", FILESP not in S.disabled and ".cb_hidden" not in S.files or FILESP not in S.disabled, (S.disabled, S.files))
S.mounts = list(MNT[:10]); S.roots = ["Internal storage", "MuMu Shared Folder"]; S.files.pop(".cb_hidden", None)
(r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("… máy mới: gỡ ổ chung + ẩn mục ngay trong CÙNG lượt", r is True and FILESP in S.disabled and "cp_16500" not in G["_share_lbl"]() and "🔒" in out and "🙈" in out, (r, out))
S.disabled.clear()
S.mounts = list(MNT[:10]); S.roots = ["Internal storage"]; (r, out) = quiet(G["share_lock"], "cp_16500", 16500)
ck("… lần sau app Files đã sạch → xoá khỏi sổ", r is True and "vẫn còn mục" not in out and "cp_16500" not in G["_share_lbl"](), out)
A15 = DEVS[16600] = Dev(sdk="35"); A15.root = False; A15.vols = A15.vols + ["MuMuShared mounted 41217664-9172"]; A15.roots = ["SM-A156E", "MuMu Shared Files"]
(r, out) = quiet(G["share_lock"], "cp_16600", 16600)
ck("máy chỉ còn BẢN GHI ổ ảo MuMuShared (không điểm gắn) mà bản giả lập đó cho gỡ bằng lệnh của Android: sm unmount (không root) → mục ổ chung biến khỏi app Files, không phải tắt app hệ thống",
   r is True and not any("MuMuShared" in v for v in A15.vols) and any(c.startswith("sm unmount 'MuMuShared'") for c in A15.cmds) and FILESP not in A15.disabled
   and "0 điểm gắn, 1 ổ ảo" in out and not [c for c in A15.cmds if c.startswith("ROOT: ")], (r, out, A15.cmds))
A15.vols.append("MuMuShared mounted 41217664-9172"); A15.sm_ok = False
(r, out) = quiet(G["share_lock"], "cp_16600", 16600)
ck("… bản giả lập KHÔNG cho gỡ bản ghi ổ ảo (Android 15 máy thật) → không báo 'còn gắn', không dùng root để gỡ nó; ẩn mục trong Files bằng cách tắt app hệ thống hiện mục đó → 🙈",
   r is True and FILESP in A15.disabled and "🙈" in out and "ổ ảo —" not in out and not [c for c in A15.cmds if "umount" in c and c.startswith("ROOT: ")], (r, out))
A15.roots = ["SM-A156E"]; A15.disabled.clear(); A15.log.clear(); (r, out) = quiet(G["share_lock"], "cp_16600", 16600)
ck("… máy không có mục nào mang tên giả lập trong Files → không làm gì (2 lệnh hỏi, không lệnh sửa)", r is False and out == "" and len(A15.log) <= 3, (r, A15.log))
del DEVS[16600]
B = DEVS[16700] = Dev(); B.brand = {"com.mumu.store", "com.netease.mumu.cloner"}
(r, out) = quiet(G["set_launcher"], "cp_16700", 16700)
ck("máy vừa dùng CloudBlue Home → TẮT (không gỡ) app nhân bản của giả lập, ghi sổ để bật lại được · 10/12z: GIỮ com.mumu.store (MuMu cài APK qua app này)",
   r is True and B.brand == {"com.mumu.store"} and "com.netease.mumu.cloner" in B.files.get(".cb_hidden", "")
   and "com.mumu.store" not in B.files.get(".cb_hidden", "") and "🙈" in out and not any(x[0] == "uninstall" for x in B.log), (r, out))
B.log.clear(); (r, out) = quiet(G["set_launcher"], "cp_16700", 16700)
ck("… lượt canh sau: không còn app nào để tắt → vẫn chỉ 1 lệnh adb", r is False and len(B.log) == 1, B.log)
(r, out) = quiet(G["unset_launcher"], "cp_16700", 16700)
ck("launcher --off: bật lại đúng các app đã tắt + trả màn hình chính cũ", B.brand == {"com.mumu.store", "com.netease.mumu.cloner"} and B.home == STOCK and PKG not in B.pkgs, (B.brand, B.home))
del DEVS[16700]
G["EMU"] = "ld"; S.mounts = list(MNT[:10]); S.log.clear(); r1 = G["share_lock"]("cp_16500", 16500); G["EMU"] = "mumu"
G["SHARE_LOCK"] = False; r2 = G["share_lock"]("cp_16500", 16500); G["SHARE_LOCK"] = True
ck("giả lập khác MuMu (đã có thư mục riêng từng máy) / SHARE_LOCK=0 → không đụng", r1 is False and r2 is False and S.log == [], (r1, r2, S.log))
cmds = " ¦ ".join(" ".join(x) for x in S.log)
del DEVS[16500]

# ------------------------------------------------------------------ 4. quét nhãn
print("4. phonectl brandscan · chỉ đọc thông tin hệ thống")
DEVS[16416].sdk = "35"; DEVS[16448].sdk = "32"
for d in DEVS.values(): d.log.clear()
(_, out) = quiet(G["cmd_brandscan"], types.SimpleNamespace(quiet=True))
j = json.load(open(G["BRAND_F"], encoding="utf-8"))
ck("mỗi bản Android quét 1 máy (2 bản → 2 lượt), ghi logs/brand-scan.json kèm bản phonectl", "BRAND_KQ ban_android=2" in out and [x["sdk"] for x in j["scans"]] == ["32", "35"] and j["pctl"] == "03/12l" and DEVS[16448].log == [["shell", "getprop ro.build.version.sdk"]], (out, j.get("scans"), DEVS[16448].log))
ck("thấy đúng chỗ còn tên giả lập (nhãn ổ đĩa trong app Files, app hệ thống)", "MuMu Shared Folder" in j["scans"][0]["mount"] and "com.mumu.store" in j["scans"][0]["pkgs"], j["scans"][0])
ck("địa chỉ IP trong kết quả bị che", "192.0.2.44" not in json.dumps(j) and "x.x.x.x" in j["scans"][0]["props"], j["scans"][0]["props"])
cmds = " ¦ ".join(" ".join(x) for d in DEVS.values() for x in d.log)
ck("KHÔNG đọc app / file / tài khoản của khách, không ghi gì vào máy", not re.search(r"packages -3|dumpsys account|/data/data|content://(sms|contacts|media)|settings put|pm (disable|uninstall|hide)|\brm\b|setprop", cmds)
   and not any(x[0] in ("install", "uninstall", "push") for d in DEVS.values() for x in d.log), cmds[:600])

# ------------------------------------------------------------------ 5. cloudphoned
print("5. cloudphoned · công tắc web + canh + báo kết quả quét")
RUNS = []; SITE = {"data": {}}
fsub = types.SimpleNamespace(run=lambda a, **k: (RUNS.append(a[2:]), types.SimpleNamespace(stdout="BRAND_KQ ban_android=2\n", stderr=""))[1])
pctl_f = os.path.join(home, "phonectl.py"); open(pctl_f, "w", encoding="utf-8").write('PCTL_SUB = "03/12l"\n')
DB = {"profiles": [{"id": "u-admin"}], "phones": [{"container": "cp_ad1", "user_id": "u-admin"}, {"container": "cp_kh1", "user_id": "u-khach"},
                                                  {"container": "cp_ad2", "user_id": "u-admin"}, {"container": "x; rm", "user_id": "u-admin"}, {"container": None, "user_id": "u-admin"}]}
ASK = []
def fsb(m, path, *a, **k):
    ASK.append(path)
    if "created_at=gte." in path: return DB["new"]
    return [dict(SITE)] if path.startswith("settings") else DB["profiles"] if path.startswith("profiles") else DB["phones"]
C = {"os": os, "json": json, "re": re, "time": time, "subprocess": fsub, "HOME": home, "CFG": {}, "PHONECTL": pctl_f, "sb": fsb}
C.update({"urllib": __import__("urllib.parse").parse and __import__("urllib"), "NODE_ID": "win-a"})
C["parse_dt"] = lambda s_: __import__("datetime").datetime.fromisoformat(s_.replace("Z", "+00:00"))
pick(CPD, {"LCH_FLAG", "BRAND_F", "HOME_ST_F", "_lch", "launcher_mode", "_SINCE_RX", "launcher_since", "_home_names", "_home_flag", "_home_run", "_bg_home", "brand_info", "home_info"}, C, "cloudphoned.py")
lm = C["launcher_mode"]
ck("launcher_mode: chỉ true (kiểu bool) = bật · \"admin\" = thử · \"new\" = chỉ máy mới · \"remove\" = gỡ · thiếu / false / \"true\" (chữ) / 1 → không đụng",
   lm({"launcher_on": True}) == "on" and lm({"launcher_on": "remove"}) == "remove" and lm({"launcher_on": "admin"}) == "admin" and lm({"launcher_on": "new"}) == "new"
   and [lm(x) for x in ({}, None, {"launcher_on": False}, {"launcher_on": "true"}, {"launcher_on": 1})] == [""] * 5)
quiet(C["_bg_home"])
ck("MẶC ĐỊNH (web chưa bật): không gọi phonectl launcher, không tạo launcher.on; kết quả quét của bản này đã có → không quét lại",
   RUNS == [] and not os.path.isfile(C["LCH_FLAG"]), RUNS)
SITE["data"] = {"launcher_on": True}; (_, out) = quiet(C["_bg_home"])
ck("web bật → ghi launcher.on = \"*\" (phonectl cài lúc máy bật) + gọi launcher --all --guard", open(C["LCH_FLAG"]).read() == "*" and RUNS == [["launcher", "--all", "--guard"]] and "BẬT" in out, (RUNS, out))
SITE["data"] = {"launcher_on": "admin"}; RUNS.clear(); ASK.clear(); (_, out) = quiet(C["_bg_home"])
ck("web chọn THỬ → chỉ máy của tài khoản admin trên máy chủ này (tên lạ bị bỏ): launcher.on ghi 2 tên, gọi launcher TÊN --guard từng máy; máy của khách không bị gọi",
   open(C["LCH_FLAG"]).read() == "cp_ad1\ncp_ad2" and RUNS == [["launcher", "--all", "--flagged", "--guard"]] and "THỬ" in out
   and any(p.startswith("cloud_phones?node=eq.win-a&status=eq.active") for p in ASK), (RUNS, out, ASK))
DB["new"] = [{"container": "cp_moi1"}, {"container": "cp_moi2"}, {"container": "x y"}]
SITE["data"] = {"launcher_on": "new", "launcher_since": "2026-12-03T01:30:00.000Z"}; RUNS.clear(); ASK.clear(); (_, out) = quiet(C["_bg_home"])
ck("03/12d web chọn CHỈ MÁY MỚI → hỏi đúng máy tạo từ mốc launcher_since trên máy chủ này; launcher.on ghi tên máy mới; gọi 1 lượt --flagged; máy cũ không có tên",
   open(C["LCH_FLAG"]).read() == "cp_moi1\ncp_moi2" and RUNS == [["launcher", "--all", "--flagged", "--guard"]] and "CHỈ MÁY MỚI" in out
   and any("node=eq.win-a&status=eq.active&created_at=gte.2026-12-03T01%3A30%3A00.000Z" in p for p in ASK), (RUNS, out, ASK))
ls = C["launcher_since"]
ck("… mốc thiếu / sai dạng / có ký tự lạ → không máy nào được tính là mới (không gọi gì, không để lại launcher.on)",
   [ls({"launcher_since": x}) for x in (None, "", "hôm nay", "2026-12-03", "2026-12-03T01:30:00Z&or=(id.gt.0)", 5)] == [""] * 6 and ls({"launcher_since": "2026-12-03T08:30:00+07:00"}) != "")
SITE["data"] = {"launcher_on": "boot", "launcher_since": "2026-12-03T01:35:37.798Z"}; RUNS.clear(); (_, out) = quiet(C["_bg_home"])
ck("03/12f web chọn MÁY MỚI + MÁY KHỞI ĐỘNG LẠI → launcher.on = \"*\" (máy nào bật lên cũng đổi) + lượt canh --since đúng mốc (giây epoch)",
   open(C["LCH_FLAG"]).read() == "*" and RUNS == [["launcher", "--all", "--guard", "--since", "1796261737"]] and "KHỞI ĐỘNG LẠI" in out, (RUNS, out))
SITE["data"] = {"launcher_on": "boot"}; RUNS.clear(); quiet(C["_bg_home"])
ck("… chưa có mốc → không canh máy đang chạy (chỉ đổi lúc máy bật)", RUNS == [] and open(C["LCH_FLAG"]).read() == "*", RUNS)
SITE["data"] = {"launcher_on": "new"}; RUNS.clear(); quiet(C["_bg_home"])
ck("… chọn Chỉ máy mới mà chưa có mốc → không đụng máy nào", RUNS == [] and not os.path.isfile(C["LCH_FLAG"]), RUNS)
SITE["data"] = {"launcher_on": "admin"}
DB["phones"] = [DB["phones"][1]]; RUNS.clear(); quiet(C["_bg_home"])
ck("… máy chủ không có máy nào của admin → không gọi gì, không để lại launcher.on", RUNS == [] and not os.path.isfile(C["LCH_FLAG"]), RUNS)
SITE["data"] = {"launcher_on": True}; quiet(C["_bg_home"])
RUNS.clear(); C["CFG"]["LAUNCHER"] = "0"; quiet(C["_bg_home"])
ck("LAUNCHER=0 trong cloudphone.conf → máy chủ này không canh / không cài dù web đang bật", RUNS == [], RUNS)
C["CFG"].pop("LAUNCHER"); SITE["data"] = {"launcher_on": "remove"}; RUNS.clear(); (_, out) = quiet(C["_bg_home"])
ck("web chọn gỡ → xoá launcher.on + gọi launcher --all --off --guard", not os.path.isfile(C["LCH_FLAG"]) and RUNS == [["launcher", "--all", "--off", "--guard"]] and "GỠ" in out, (RUNS, out))
SITE["data"] = {}; RUNS.clear(); quiet(C["_bg_home"])
ck("web tắt (không gỡ) → thôi canh, máy đã cài giữ nguyên", RUNS == [], RUNS)
os.remove(C["BRAND_F"]); C["_lch"]["scan"] = 0.0; RUNS.clear(); quiet(C["_bg_home"]); quiet(C["_bg_home"])
ck("chưa có kết quả quét của bản phonectl này → tự quét 1 lần (6 giờ mới hỏi lại)", RUNS == [["brandscan", "--quiet"]], RUNS)
json.dump({"at": int(time.time()), "pctl": "03/12l", "scans": [{"sdk": "32", "mount": "fsLabel=MuMu Shared Folder " * 400, "props": "p" * 5000, "pkgs": "com.mumu.store", "ime": ""},
                                                                {"sdk": "35", "mount": "m" * 9000, "props": "q" * 9000}]}, open(C["BRAND_F"], "w", encoding="utf-8"))
b = C["brand_info"]()
ck("brand_info: báo lên web gọn (≤ ~9 KB), giữ đủ từng bản Android, bỏ mục rỗng", b and len(json.dumps(b, ensure_ascii=False)) < 9600 and [x["sdk"] for x in b["scans"]] == ["32", "35"]
   and "ime" not in b["scans"][0] and b["scans"][0]["pkgs"] == "com.mumu.store", len(json.dumps(b or {})))
ck("… quá 3 ngày thì thôi báo (không để mãi trên web)", C["brand_info"](now=time.time() + 260000) is None and C["brand_info"](now=time.time() + 250000) is not None)
open(C["BRAND_F"], "w").write("{hỏng"); ck("… file hỏng → None, không văng lỗi", C["brand_info"]() is None)

# ------------------------------------------------------------------ 6. dấu bản
print("5b. cpapi /home · web báo ngôn ngữ của khách + nút giao diện to / nhỏ hơn")
CPA = rd("cpapi.py"); H = pick(CPA, {"HOME_PKG", "home_cmd"}, {}, "cpapi.py")
ck("ngôn ngữ đi bằng broadcast tới đúng app (không kéo màn chính lên trước), chỉ nhận vi / en",
   H["home_cmd"]("lang", "vi") == "am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --es cb_lang vi >/dev/null 2>&1"
   and H["home_cmd"]("lang", "en").endswith("--es cb_lang en >/dev/null 2>&1") and H["home_cmd"]("lang", "en; reboot") is None and H["home_cmd"]("lang", "") is None)
ck("to / nhỏ hơn = đúng 1 nấc, mở màn chính cho khách thấy; việc lạ → từ chối", H["home_cmd"]("bigger") == "am start -n vn.cloudblue.launcher/.Home --ei cb_scale_step 1 >/dev/null 2>&1"
   and "--ei cb_scale_step -1 " in H["home_cmd"]("smaller") and H["home_cmd"]("rm -rf") is None and H["home_cmd"]("") is None)
ck("máy chưa có giao diện CloudBlue (máy cũ) → trả home:false, không gửi lệnh nào vào máy; cpapi bản 10/12j",
   'if act == "home":' in CPA and 'return self.send_json(200, {"home": False})' in CPA and 'CPAPI_VER = "10/12j"' in CPA and "cpapi bản 10/12j chạy" in CPA)

ck("03/12f cpapi /density: máy có cb_dpi_default → 'Cỡ mặc định' trả về mức đó; giá trị lạ / không có → như cũ",
   pick(CPA, {"dens_default"}, {"re": re}, "cpapi.py")["dens_default"]("Physical density: 320\nCBD=256\n") == 256
   and [pick(CPA, {"dens_default"}, {"re": re}, "cpapi.py")["dens_default"](x) for x in ("CBD=null", "CBD=", "CBD=9999", "CBD=50", "")] == [0] * 5 and "if cbd: dd = cbd" in CPA)

print("3c. 03/12i — Android 15 của giả lập: lệnh thường không gỡ được ổ chung → root qua adb root")
A15_M = ["/dev/block/vda /data ext4 rw 0 0", "MuMuShared /mnt/shared/MuMuShared mumuvmmsf rw,nodev,relatime 0 0", "install_apk /mnt/shared/install_apk mumuvmmsf rw 0 0"]
A15_V = ["private mounted null", "emulated;0 mounted null", "MuMuShared mounted 41217664-9172-527a-b3d5-edabb50a7d69"]
def a15(**o):
    d = DEVS[16700] = Dev("35"); d.root = False; d.sm_ok = False; d.mounts = list(A15_M); d.vols = list(A15_V); d.roots = ["SM-A156E", "MuMu Shared Files"]; d.adbroot = True
    for k, v in o.items(): setattr(d, k, v)
    for f in (G["SHARE_SKIP_F"], G["SHARE_ROOT_F"], G["SHARE_LBL_F"]):
        if os.path.isfile(f): os.remove(f)
    return d
A = a15()
(r, out) = quiet(G["share_lock"], "cp_16700", 16700)
rs = [c for c in A.cmds if c.startswith("ROOT: ")]
ck("máy Android 15 (đúng số đo máy thật: ổ STUB MuMuShared 'MuMu Shared Files', adb không có su): lệnh thường bị từ chối → dùng root 1 lệnh, gỡ cả ổ ảo lẫn điểm gắn → 🔒",
   r is True and "🔒" in out and rs == ["ROOT: sm unmount MuMuShared; umount -l /mnt/shared/MuMuShared; echo DG_END"]
   and not any(v.startswith("MuMuShared") for v in A.vols) and [m.split()[1] for m in A.mounts if "mumuvmmsf" in m] == ["/mnt/shared/install_apk"], (r, out, rs))
ck("… app Files của máy Android 15 hết mục mang tên giả lập (đọc bằng quyền thường của adb), không phải tắt app hệ thống; sổ nhãn sạch; không vào sổ bỏ qua",
   G["share_labels"]("127.0.0.1:16700") == [] and FILESP not in A.disabled and "cp_16700" not in G["_share_lbl"]() and not G["_share_skip"]("cp_16700"), (A.disabled, G["_share_lbl"]()))
A.log.clear(); (r, out) = quiet(G["share_lock"], "cp_16700", 16700)
ck("… lượt canh sau: đã riêng → 1 lệnh hỏi, KHÔNG gọi root nữa (không làm khựng máy khách)", r is False and len(A.log) == 1 and len([c for c in A.cmds if c.startswith("ROOT: ")]) == 1, A.log)
A = a15(adbroot=False)
(r, out) = quiet(G["share_lock"], "cp_16700", 16700)
ck("máy không cho adb root → ⚠ chưa tách được, không ghi sổ bỏ qua (như cũ)", r is None and "chưa tách được" in out and not G["_share_skip"]("cp_16700"), (r, out))
A = a15(root_sticks=False)
(r, out) = quiet(G["share_lock"], "cp_16700", 16700)
ck("root rồi mà ổ vẫn còn gắn → ⚠ + ghi sổ 7 ngày không đụng (không lặp adb root 2 phút / lần trên máy khách)",
   r is None and "vẫn còn gắn" in out and G["_share_skip"]("cp_16700") is True, (r, out))
A.cmds.clear(); (r, out) = quiet(G["share_lock"], "cp_16700", 16700)
ck("… lượt sau: máy trong sổ bỏ qua → không gọi root", r is False and not [c for c in A.cmds if c.startswith("ROOT: ")], A.cmds)
A = a15(); outs = []
for _ in range(4):
    A.mounts = list(A15_M); A.vols = list(A15_V); outs.append(quiet(G["share_lock"], "cp_16700", 16700))
ck("ổ chung tự gắn lại liên tục: 3 lần đầu tách bình thường, lần thứ 4 trong 1 giờ vẫn tách nhưng ghi sổ 7 ngày không đụng nữa (chặn vòng lặp)",
   [o[0] for o in outs] == [True] * 4 and "tự gắn lại nhiều lần" in outs[3][1] and "tự gắn lại" not in outs[2][1] and G["_share_skip"]("cp_16700") is True, [o[1][-120:] for o in outs])
A = a15(); A.roots = ["SM-A156E", "MuMu Shared Files", "Shared Files (giả lập còn bám)"]
A2 = DEVS[16700]; A2.sdk = "34"                                   # danh sách ổ vẫn còn mục mang tên giả lập sau khi gỡ
(r, out) = quiet(G["share_lock"], "cp_16700", 16700)
ck("gỡ bằng root xong mà app Files vẫn còn mục mang tên giả lập → tắt app hệ thống đã thêm mục (như Android 12) → hết", r is True and FILESP in A2.disabled and "🙈" in out, (r, out))
A = a15(); A.offline = 0
_adb0 = G["adb"]
def _adb_flaky(*a, timeout=None):                                  # sau adb root / unroot, adb im lặng (không trả lời) mọi lần hỏi
    if a[:1] == ("-s",) and a[2] == "shell" and a[3].startswith("cat /proc/mounts") and any(c.startswith("ROOT: ") for c in A.cmds):
        A.offline += 1; return types.SimpleNamespace(stdout="", stderr="error: device offline", returncode=1)
    return _adb0(*a, timeout=timeout)
_sl0 = time.sleep; G["adb"] = _adb_flaky; time.sleep = lambda s: None
try: (r, out) = quiet(G["share_lock"], "cp_16700", 16700)
finally: G["adb"] = _adb0; time.sleep = _sl0
ck("vừa adb root xong mà máy không trả lời → KHÔNG coi là 'đã gỡ hết' (không báo 🔒 sai), hỏi lại 4 lần rồi để lượt sau; không ghi sổ bỏ qua",
   r is None and "🔒" not in out and "chưa trả lời lại" in out and A.offline == 4 and not G["_share_skip"]("cp_16700"), (r, out, A.offline))
del DEVS[16700]

print("3d. 03/12j — Android 15 theo SỐ ĐO MÁY THẬT: kiểu ổ khác, bản ghi ổ ảo không gỡ được, mục trong Files phải ẩn bằng root")
ck("share_mps nhận ổ chung với MỌI kiểu ổ (Android 15 không dùng mumuvmmsf): theo tên nguồn MuMuShared + theo điểm gắn /mnt/shared/MuMuShared; ổ riêng / ổ thường / tmpfs không đụng",
   G["share_mps"]("MuMuShared /mnt/shared/MuMuShared mumufs9 rw 0 0\nMuMuShared /data/media/0/Download mumufs9 rw 0 0\nnone /mnt/shared/MuMuShared weirdfs rw 0 0\n"
                  "private_shared /mnt/shared/private_shared mumufs9 rw 0 0\ninstall_apk /mnt/shared/install_apk mumufs9 rw 0 0\ntmpfs /mnt/shared tmpfs rw 0 0\n"
                  "/dev/block/vda /data ext4 rw 0 0\n/dev/fuse /storage/emulated fuse rw 0 0\n") == ["/data/media/0/Download", "/mnt/shared/MuMuShared"])
R15_M = ["/dev/block/vda /data ext4 rw 0 0", "MuMuShared /mnt/shared/MuMuShared mumufs9 rw,relatime 0 0", "private_shared /mnt/shared/private_shared mumufs9 rw 0 0"]
def r15(**o):
    kw = dict(mounts=list(R15_M), vol_sticky=True, can_off=False); kw.update(o)
    d = a15(**kw); d.roots = ["SM-A156E", "Tệp chia sẻ MuMu"]; G["_SHARE_WHY"].clear(); return d
A = r15()
(r, out) = quiet(G["share_lock"], "cp_16700", 16700)
rs = [c for c in A.cmds if c.startswith("ROOT: ")]
ck("máy Android 15 THẬT (kiểu ổ lạ, 'sm unmount' vô tác dụng kể cả bằng root, 'pm disable' thường bị từ chối): gỡ ĐIỂM GẮN bằng root → dữ liệu riêng → 🔒; bản ghi ổ ảo còn lại KHÔNG tính là còn gắn, không vào sổ bỏ qua",
   r is True and "🔒" in out and "vẫn còn gắn" not in out and [m.split()[1] for m in A.mounts if "mumufs9" in m] == ["/mnt/shared/private_shared"]
   and any(v.startswith("MuMuShared mounted") for v in A.vols) and not G["_share_skip"]("cp_16700"), (r, out, rs))
ck("… mục mang tên giả lập trong app Files (kể cả tên tiếng Việt 'Tệp chia sẻ MuMu') → tắt app hệ thống hiện mục đó BẰNG ROOT khi lệnh thường bị từ chối → 🙈, ghi sổ để launcher --off bật lại; không còn lý do treo",
   FILESP in A.disabled and "🙈" in out and any(c.startswith("ROOT: pm disable-user --user 0 " + FILESP) for c in rs) and FILESP in A.files.get(".cb_hidden", "")
   and "cp_16700" not in G["_share_lbl"]() and "cp_16700" not in G["_SHARE_WHY"], (rs, G["_SHARE_WHY"]))
n_root = len(rs); A.log.clear(); (r, out) = quiet(G["share_lock"], "cp_16700", 16700)
ck("… lượt canh sau: không còn điểm gắn (bản ghi ổ ảo vẫn 'mounted') → KHÔNG gọi root lần nào nữa, không báo gì (không khựng máy khách 2 phút / lần)",
   r is False and out == "" and len([c for c in A.cmds if c.startswith("ROOT: ")]) == n_root, (r, out, A.log))
A = r15(mounts=["/dev/block/vda /data ext4 rw 0 0"], hidden_share=True)
(r, out) = quiet(G["share_lock"], "cp_16700", 16700)
ck("/proc/mounts không kể tên ổ chung nhưng /mnt/shared/MuMuShared LÀ điểm gắn (số thiết bị khác thư mục cha) → vẫn nhận ra và gỡ bằng root",
   r is True and A.hidden_share is False and any("umount -l /mnt/shared/MuMuShared" in c for c in A.cmds if c.startswith("ROOT: ")), (r, out))
A = r15(can_off_root=False)
(r, out) = quiet(G["share_lock"], "cp_16700", 16700)
ck("gỡ được điểm gắn nhưng KHÔNG tắt được app hiện mục (cả lệnh thường lẫn root) → vẫn 🔒 (dữ liệu đã riêng), nói rõ còn mục nào + ghi lý do 'chua-an-nhan' cho web admin",
   r is True and "app Files vẫn còn mục: Tệp chia sẻ MuMu" in out and G["_SHARE_WHY"].get("cp_16700") == "chua-an-nhan" and G["_share_lbl"]().get("cp_16700") == ["Tệp chia sẻ MuMu"], (r, out, G["_SHARE_WHY"]))
A = r15(root_sticks=False)
(r, out) = quiet(G["share_lock"], "cp_16700", 16700)
ck("root rồi mà ĐIỂM GẮN vẫn còn → ⚠ + sổ bỏ qua 7 ngày + lý do 'root-con-gan:1+0'; vẫn cố ẩn mục mang tên giả lập trong Files",
   r is None and G["_share_skip"]("cp_16700") is True and G["_SHARE_WHY"].get("cp_16700") == "root-con-gan:1+0" and FILESP in A.disabled, (r, out, G["_SHARE_WHY"]))
(r, out) = quiet(G["share_lock"], "cp_16700", 16700)
ck("… lượt sau: máy trong sổ bỏ qua → lý do 'bo-qua-7-ngay' (web admin thấy, không còn bị đếm là 'đã riêng')", r is False and G["_SHARE_WHY"].get("cp_16700") == "bo-qua-7-ngay")
A = r15(); A.bad = {"Download"}; A.fixable = False
(r, out) = quiet(G["share_lock"], "cp_16700", 16700)
ck("gỡ xong mà Tải xuống riêng chưa ghi được, máy không có su → sửa chủ / quyền thư mục BẰNG ROOT → 🔒", r is True and A.bad == set() and any(c.startswith("ROOT: ref=/data/media/0/Documents") for c in A.cmds), (r, out))
A = r15(can_off_root=False, mounts=["/dev/block/vda /data ext4 rw 0 0"])
for _ in range(5): quiet(G["share_lock"], "cp_16700", 16700)
ck("không ẩn được mục (root cũng bị từ chối): root để ẩn chỉ thử tối đa 2 lần / giờ / máy — không khởi động lại adbd 2 phút / lần trên máy khách",
   len([c for c in A.cmds if c.startswith("ROOT: pm disable-user")]) == 2 and G["_SHARE_WHY"].get("cp_16700") == "chua-an-nhan", [c[:40] for c in A.cmds if c.startswith("ROOT")])
ck("sổ bỏ qua đổi tên file (share-skip2.json) → máy bản 03/12i lỡ đưa vào sổ được thử lại; lượt canh ghi 'why' vào sổ trạng thái, máy trong sổ bỏ qua không đếm là đã riêng",
   G["SHARE_SKIP_F"].endswith("share-skip2.json") and '"why": dict(list(_SHARE_WHY.items())[:6])' in PCS and 'elif not _share_skip(p["name"]): sh_ok += 1' in PCS
   and '"lbl_bad", "lbl", "why")' in CPD and '"mnts": q("grep -E' in PCS)
del DEVS[16700]

print("5b. 03/12h — VRAM 'đầy' cho chuẩn · tự bật đủ chức năng · chạy thử phonectl vừa thay")
def GW(**o):
    g = {"GPU_BUSY": 85, "VRAM_BUSY": 90, "VRAM_GPU": 60, "VRAM_FULL": 97}; g.update(o)
    return pick(CPD, {"gpu_why"}, g, "cloudphoned.py")["gpu_why"]
gw = GW()
ck("VRAM 93% mà card chỉ bận 16% (máy chủ 8 máy, đo thật 03/12) → VẪN NHẬN máy; VRAM 90% + card 55% → vẫn nhận",
   gw(15.6, 92.8) == "" and gw(55.1, 90.2) == "" and gw(None, 92.0) == "")
ck("VRAM ≥ 90% VÀ card bận ≥ 60% → ngừng (vừa chật vừa đang làm nhiều); VRAM ≥ 97% → ngừng dù card rảnh; card ≥ 85% → ngừng như cũ",
   gw(82.1, 90.0) == "vram" and gw(60.0, 90.0) == "vram" and gw(10.0, 97.0) == "vram" and gw(None, 98.0) == "vram" and gw(85.0, 50.0) == "gpu" and gw(84.9, 89.9) == "")
ck("… VRAM_GPU_PCT=0 = luật cũ (VRAM ≥ 90% là ngừng) · VRAM_BUSY_PCT=0 = không xét VRAM · chưa đo được → vẫn nhận",
   GW(VRAM_GPU=0)(10.0, 90.0) == "vram" and GW(VRAM_BUSY=0)(10.0, 99.9) == "" and gw(None, None) == "" and GW(VRAM_FULL=0)(10.0, 99.0) == "")
ck("cloudphoned: thêm khoá mới KHÔNG làm mất các khoá cùng dòng (disk_data / disk_root vẫn được gửi lên web)",
   re.search(r'"vram_tight": [^\n#]*\), "disk_data": disk\(DATA_ROOT\), "disk_root": disk\("/"\),', CPD) is not None)
ck("cloudphoned: gpu_busy() dùng gpu_why · báo web ngưỡng mới + vram_tight (VRAM qua ngưỡng mà vẫn nhận) + metrics.sw.feat",
   "return gpu_why(u, v)" in CPD and '"vram_gpu_pct": VRAM_GPU, "vram_full_pct": VRAM_FULL, "vram_tight":' in CPD and '"feat": (_small(st.get("feat"), 700)' in CPD
   and 'VRAM_GPU = _busy_pct("VRAM_GPU_PCT", 60, 10, 100)' in CPD and 'VRAM_FULL = _busy_pct("VRAM_FULL_PCT", 97, 60, 100)' in CPD)
SF = pick(SUA, {"FEATS", "FEAT_OFF", "FEAT_NUM", "feat_plan", "smoke_bad"}, {"time": time}, "sua-tat-ca.py")
conf_txt = "\ufeffNODE_ID=win9\r\nSUPABASE_KEY=bi-mat\r\nGPU_FAIR=0\r\n# WAKE_ON_OPEN=0\r\nWAKE_ON_OPEN = \"off\"\r\nRELAY_AUTO=1\r\nMOVE=0\r\nGIU_TAT=move\r\nSICK_MIN=0\r\nVRAM_BUSY_PCT=92\r\nLAUNCHER=0\r\nPRIMARY=0\r\n"
(ln, on, kept, zero) = SF["feat_plan"](conf_txt, "03/12 11:00")
ck("cloudphone.conf có chức năng bị tắt tay (KHOÁ=0 / off) → đổi thành dòng ghi chú (về mặc định BẬT); dòng khác + khoá bí mật giữ nguyên từng chữ",
   on == ["GPU_FAIR", "WAKE_ON_OPEN", "LAUNCHER"] and "# [tự bật lại 03/12 11:00] GPU_FAIR=0" in ln and '# [tự bật lại 03/12 11:00] WAKE_ON_OPEN = "off"' in ln
   and "SUPABASE_KEY=bi-mat" in ln and "RELAY_AUTO=1" in ln and "# WAKE_ON_OPEN=0" in ln and "PRIMARY=0" in ln and len(ln) == len(conf_txt.splitlines()), (on, ln))
ck("… GIU_TAT=KHOÁ → admin cố ý giữ tắt, không đụng; NGƯỠNG = 0 chỉ báo, không tự đổi; ngưỡng khác 0 không báo",
   kept == ["MOVE"] and "MOVE=0" in ln and zero == ["SICK_MIN"] and "SICK_MIN=0" in ln and "VRAM_BUSY_PCT=92" in ln, (kept, zero))
ck("… máy chủ không có dòng tắt nào → không đổi gì (file giữ nguyên)", SF["feat_plan"]("NODE_ID=a\nGPU_FAIR=1\nTU_CAP_NHAT=\n", "x")[1:] == ([], [], []))
ck("mọi khoá trong FEATS là công tắc có thật trong code máy chủ (mặc định BẬT, '0' = tắt)",
   all(('"%s"' % k) in (CPD + PCS + rd("windows/bluestream.py")) for k in SF["FEATS"]), [k for k in SF["FEATS"] if ('"%s"' % k) not in (CPD + PCS + rd("windows/bluestream.py"))])
ck("sua-tat-ca: tự bật chức năng chạy TRƯỚC khi bật lại dịch vụ (dịch vụ nhận cài đặt mới) + ghi sổ cho web; không in giá trị dòng nào",
   SUA.index("if feat_fix():") < SUA.index("p = restart_services(changed") and 'if RUN.get("feat"): d["feat"] = RUN["feat"]' in SUA)
sb_ = SF["smoke_bad"]
ck("chạy thử phonectl vừa thay: thoát 0 → ổn; mã lỗi / có Traceback (lỗi lúc nạp như bản 03/12f) → KHÔNG ổn; quá giờ vì máy bận → không coi là hỏng (không trả lại bản cũ oan)",
   sb_(0, "usage: phonectl ...") is False and sb_(1, "") is True and sb_(-1, "quá giờ") is False and sb_(2, "lỗi") is True and sb_(0, "Traceback (most recent call last):\nNameError: name '_cf' is not defined") is True)
ck("sua-tat-ca: giữ bản vừa chạy (.truoc) mỗi lượt thay file · chạy thử ngay sau khi thay, hỏng → trả lại bản trước + tính là lượt cập nhật CHƯA xong",
   'open(lp + ".truoc", "wb")' in SUA and "p = list(p) + pctl_smoke(changed)" in SUA and SUA.index("pctl_smoke(changed)") < SUA.index("p = restart_services(changed")
   and 'open(PHONECTL + ".hong", "wb")' in SUA and "put_file(PHONECTL, a.read())" in SUA)

# --- chạy THẬT 2 bước mới của sua-tat-ca trong thư mục tạm (file thật, lệnh thật)
import importlib.util as _iu
_old_home = os.environ.get("CB_HOME"); os.environ["CB_HOME"] = sh = tempfile.mkdtemp(prefix="sua0312h-")
_sp_ = _iu.spec_from_file_location("sua_h", os.path.join(ROOT, "windows", "sua-tat-ca.py")); sua_h = _iu.module_from_spec(_sp_)
with contextlib.redirect_stdout(io.StringIO()): _sp_.loader.exec_module(sua_h)
if _old_home is None: os.environ.pop("CB_HOME", None)
else: os.environ["CB_HOME"] = _old_home
cf = os.path.join(sh, "cloudphone.conf"); open(cf, "wb").write(conf_txt.encode("utf-8"))
buf = io.StringIO()
with contextlib.redirect_stdout(buf): did = sua_h.feat_fix(cf)
new_cf = open(cf, "rb").read().decode("utf-8"); baks = [f for f in os.listdir(sh) if f.startswith("cloudphone.conf.truoc-bat-")]
ck("feat_fix chạy thật: ghi file mới (giữ kiểu xuống dòng CRLF, không BOM), giữ bản cũ, trả đúng khoá vừa bật, ghi sổ cho web; KHÔNG in giá trị khoá bí mật",
   did == ["GPU_FAIR", "WAKE_ON_OPEN", "LAUNCHER"] and "# [tự bật lại" in new_cf and "\r\nSUPABASE_KEY=bi-mat\r\n" in new_cf and not new_cf.startswith("\ufeff") and len(baks) == 1
   and open(os.path.join(sh, baks[0]), "rb").read() == conf_txt.encode("utf-8") and sua_h.RUN["feat"]["on"] == did and sua_h.RUN["feat"]["keep"] == ["MOVE"]
   and sua_h.RUN["feat"]["zero"] == ["SICK_MIN"] and "bi-mat" not in buf.getvalue() and "ĐÃ BẬT LẠI 3 chức năng" in buf.getvalue(), (did, buf.getvalue()[-300:]))
buf = io.StringIO()
with contextlib.redirect_stdout(buf): did2 = sua_h.feat_fix(cf)
ck("… chạy lại lần 2 → không đổi gì nữa (không tạo thêm bản lưu), báo đủ", did2 == [] and len([f for f in os.listdir(sh) if f.startswith("cloudphone.conf.truoc-bat-")]) == 1
   and "công tắc đều đang BẬT" in buf.getvalue() and sua_h.RUN["feat"]["on"] == [], buf.getvalue()[-300:])
pf = os.path.join(sh, "phonectl.py"); sua_h.PHONECTL = pf
open(pf + ".truoc", "w", encoding="utf-8").write("import sys\nprint('usage: ban cu chay tot')\n")
open(pf, "w", encoding="utf-8").write("X = int(_cf('HOME_SW', 450))\n")                      # đúng kiểu lỗi của bản 03/12f
buf = io.StringIO()
with contextlib.redirect_stdout(buf): pr = sua_h.pctl_smoke(["phonectl.py", "cloudphoned"])
ck("pctl_smoke chạy thật: phonectl mới lỗi lúc nạp (NameError như 03/12f) → TRẢ LẠI bản trước (chạy được), giữ bản hỏng .hong, báo lỗi cho lượt cập nhật",
   len(pr) == 1 and "đã trả lại bản trước" in pr[0] and "ban cu chay tot" in open(pf, encoding="utf-8").read() and os.path.isfile(pf + ".hong") and "ĐÃ TRẢ LẠI bản trước" in buf.getvalue(), (pr, buf.getvalue()[-300:]))
buf = io.StringIO()
with contextlib.redirect_stdout(buf): pr2 = sua_h.pctl_smoke(["phonectl.py"]); pr3 = sua_h.pctl_smoke(["cloudphoned"])
ck("… phonectl mới chạy được → không báo gì; lượt không thay phonectl → không chạy thử", pr2 == [] and pr3 == [] and buf.getvalue().count("chạy thử được") == 1, buf.getvalue())

# --- 03/12i: Windows từ chối đổi tên đè lên file đang có chương trình khác mở đọc ("không ghi được phonectl.py" trên Server 5-156, 3 lượt liền)
tf = os.path.join(sh, "phonectl.py"); open(tf, "wb").write(b"ban cu\n"); _rep = os.replace; calls = {"n": 0, "fail": 3}
def _rep_busy(a, b):
    if b == tf:
        calls["n"] += 1
        if calls["n"] <= calls["fail"]: raise PermissionError(13, "The process cannot access the file because it is being used by another process")
    return _rep(a, b)
sua_h.os.replace = _rep_busy
try:
    how1 = sua_h.put_file(tf, b"ban moi 1\n", wait=0)
    ok1 = open(tf, "rb").read() == b"ban moi 1\n" and not os.path.exists(tf + ".new")
    calls.update(n=0, fail=999); how2 = sua_h.put_file(tf, b"ban moi 2\n", wait=0)
    ok2 = open(tf, "rb").read() == b"ban moi 2\n" and not os.path.exists(tf + ".new")
finally: sua_h.os.replace = _rep
ck("put_file: file đích đang bị mở → đổi tên bị từ chối vài lần rồi được (thử lại) → 'replace'; bị từ chối MÃI → ghi đè tại chỗ → 'inplace'; cả 2 đều ra đúng nội dung mới, không để lại file .new",
   how1 == "replace" and ok1 and how2 == "inplace" and ok2 and calls["n"] == sua_h.PUT_TRIES, (how1, how2, calls))
ck("update_files dùng put_file cho mọi file (không còn os.replace trần → hết cảnh 'không ghi được phonectl.py' vì file đang bận)",
   "how = put_file(lp, data)" in SUA and SUA.count('os.replace(lp + ".new", lp)') == 1)

adv = ("001e# service=git-upload-pack\n0000015a" + "a" * 40 + " HEAD\x00multi_ack side-band-64k agent=git/github\n003d" + "b" * 40 + " refs/heads/boot-0312\n0038"
       + "c" * 40 + " refs/heads/main\n003f" + "d" * 40 + " refs/heads/main-old\n003e" + "e" * 40 + " refs/pull/1/head\n0000")
ck("03/12h tải đúng bản mới nhất: đọc mã SHA của nhánh main từ trả lời máy chủ git (không lấy nhầm nhánh main-old / HEAD); trả lời lạ → '' (dùng cách cũ)",
   sua_h.sha_of(adv) == "c" * 40 and sua_h.sha_of("") == "" and sua_h.sha_of("x" * 40 + " refs/heads/main") == "" and sua_h.sha_of("d" * 40 + " refs/heads/main-old\n") == "")
_got = []
class _R:
    def __init__(s, d): s.d = d
    def read(s, n=-1): return s.d
    def __enter__(s): return s
    def __exit__(s, *a): return False
def _open(req, timeout=0):
    _got.append(req.full_url)
    if "info/refs" in req.full_url: return _R(adv.encode("latin-1"))
    if ("/" + "c" * 40 + "/") in req.full_url: return _R(b"# ban theo ma SHA\n" + b"x" * 3000)
    raise OSError("không được gọi tới đây")
_uo = sua_h.urllib.request.urlopen; sua_h.urllib.request.urlopen = _open; sua_h._SHA["v"] = None
try: d1 = sua_h.gh_get("windows/phonectl.py"); d2 = sua_h.gh_get("cpapi.py")
finally: sua_h.urllib.request.urlopen = _uo
ck("gh_get: hỏi mã SHA 1 lần cho cả lượt rồi tải TỪNG file theo mã đó trước tiên (không đụng API bị giới hạn lượt, không dính bộ đệm 5 phút của raw)",
   d1.startswith(b"# ban theo ma SHA") and d2 == d1 and len([u for u in _got if "info/refs" in u]) == 1 and not any("api.github.com" in u for u in _got)
   and _got[1].endswith("/" + "c" * 40 + "/windows/phonectl.py") and _got[2].endswith("/" + "c" * 40 + "/cpapi.py"), _got)

print("6. dấu bản 03/12j · số đời · lớp bảo vệ")
import subprocess as _sp, tempfile as _tf
_r = _sp.run([sys.executable, os.path.abspath(os.path.join(ROOT, "windows", "phonectl.py")), "--help"], capture_output=True, text=True, timeout=60, cwd=_tf.gettempdir())
ck("03/12g KHÓI: chạy THẬT 'phonectl.py --help' (mọi dòng cấp module đều chạy) → thoát 0, không Traceback — bản 03/12f hỏng ở đây (HOME_SW gọi _cf chưa định nghĩa)",
   _r.returncode == 0 and "Traceback" not in (_r.stdout + _r.stderr) and "launcher" in _r.stdout, (_r.returncode, (_r.stderr or _r.stdout)[-300:]))
ck("… HOME_SW đọc thẳng CONF (không gọi hàm định nghĩa phía sau); mặc định 450, giá trị lạ → 450, 0 = tắt",
   '_cf("HOME_SW"' not in PCS and G["HOME_SW"] == 450
   and [pick(PCS, {"HOME_SW"}, {"re": re, "CONF": {"HOME_SW": x}}, "phonectl.py")["HOME_SW"] for x in ("0", "400", "abc", "", "-5")] == [0, 400, 450, 450, 450])
GEN = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("3 file đổi trong bản này tăng số đời (cb-gen 2026120304) → máy chủ nhận, bản 03/12a tải đè lên sẽ bị từ chối", GEN(PCS) >= 2026120313 and GEN(CPD) >= 2026120313 and GEN(SUA) >= 2026120313 and GEN(CPA) >= 2026120312)
ck("sua-tat-ca VER 03/12d · dấu bản phonectl + cloudphoned khớp file thật", re.search(r'^VER = "(06/12[ghijk]|09/12n|10/12[a-j]|12/12[cfhij]|13/12[ab]|14/12[a-z]|15/12[a-z]|17/12[a-z]|19/12[a-z]|20/12[a-z]|22/12[a-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"$', SUA, re.M) and 'PCTL_SUB = "10/12j"' in PCS and 'CPD_VER = "10/12z"' in CPD
   and "cloudphoned bản 10/12z chạy" in CPD and '''("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "10/12j"', None)''' in SUA and '"cloudphoned bản 10/12z", "cloudphoned")' in SUA)
ck("lớp bảo vệ mới (def set_launcher / def share_lock / def _bg_home) nằm trong MUST của CẢ sua-tat-ca lẫn guard", all(SUA.count(x) >= 1 and CHK.count(x) >= 1 for x in ('"def set_launcher("', '"def share_lock("', '"def _bg_home("')))
ck("máy bật lên: chỉ cài khi công tắc bật, đặt sau bước ảnh nền, lỗi không làm hỏng lượt bật máy",
   re.search(r"set_wallpaper\(name, port\)\n\s+except Exception as e: print\(\"   \(ảnh nền lỗi:\", e, \"\)\"\)\n\s+if launcher_on\(name\):.*\n\s+try:\n\s+launcher_sync\(\); android_ready\(port, 60\); set_launcher\(name, port, quiet=True\)\n\s+except Exception.*\n\s+try: share_lock\(name, port, quiet=True\)\n\s+except Exception", PCS) is not None)
ck("công cụ cũ vẫn hiểu 'đang ở màn hình chính' với giao diện mới (máy rảnh vẫn được cho ngủ): HOMES có vn.cloudblue.launcher + app.lawnchair (màn hình chính gốc trên máy thật)", 'HOMES = {"vn.cloudblue.launcher", "app.lawnchair", "com.mumu.launcher"' in PCS)
ck("KHÔNG tắt / gỡ màn hình chính gốc app.lawnchair (nút đa nhiệm của Android 12 + 15 chạy trong nó — theo kết quả quét)", "app.lawnchair" not in " ".join(G["BRAND_APPS"]) and not re.search(r"pm (disable|disable-user|hide|uninstall)[^\n]*lawnchair", PCS))
ck("vòng chính cloudphoned gọi canh ~2 phút / lần ở luồng nền + báo metrics.sw.home / brand", 'bg_job("home", _bg_home)' in CPD and '"brand": brand_info()' in CPD and '"home": home_info()' in CPD)
json.dump({"at": int(time.time()), "all": True, "n": 9, "ok": 9, "ver": "abc", "sh_ok": 8, "sh_bad": 1, "skip": 1, "la": "x", "lbl_bad": 2, "lbl": ["MuMu Shared Folder"]}, open(C["HOME_ST_F"], "w"))
hi = C["home_info"]()
ck("home_info: chế độ + kết quả lượt canh gần nhất (không quá 15 phút), chỉ các mục đã biết (03/12d: + máy nào app Files còn tên giả lập)", hi.get("n") == 9 and hi.get("sh_bad") == 1 and "la" not in hi and "mode" in hi
   and hi.get("lbl_bad") == 2 and hi.get("lbl") == ["MuMu Shared Folder"]
   and "n" not in C["home_info"](now=time.time() + 1000), hi)
ck("lệnh mới có trong phonectl: launcher (--all --force --off --guard --size --flagged) + brandscan", all(x in PCS for x in ('s.add_parser("launcher")', '"--guard"', '"--size"', '"--flagged"', 's.add_parser("brandscan")')))

print("\n%d/%d đạt" % (OK[0], OK[1]))
sys.exit(0 if OK[0] == OK[1] else 1)
