# -*- coding: utf-8 -*-
"""01/01r6 · #164 — Kiểm thử tự NÂNG CloudBlue Home trên điện thoại thật theo mã tệp (digest):
  1. windows/realphone.py:
     - launcher_digests(apk): trả {sha256, md5} hex thường, nhớ đệm theo (path, mtime_ns, size); thiếu / < 1000 byte → set().
     - parse_digest(out): lấy từ đầu tiên là hex đúng 64 hoặc 32 ký tự, chữ thường; không có → ''.
     - Dev.launcher_digest() / parse_foreground_pkg / Dev.foreground_pkg / Dev.is_screen_on.
     - Bỏ launcher_code_of.
     - Dev.ensure_launcher(apk, upgrade=False / True):
       * máy thiếu app → cài như cũ (+ launcher_cfg);
       * bằng sha256 hoặc bằng md5 (máy không có sha256sum) → không cài, trả True, _launcher_upgraded=False;
       * khác → tắt xác minh USB, self.install(apk) đúng 1 lần, trả package_verifier_enable=1, đọc lại digest;
         KHÔNG uninstall, KHÔNG keyevent, KHÔNG set-home-activity / add-role-holder, KHÔNG launcher_cfg;
       * cài xong digest vẫn khác → trả False;
       * không đọc được digest trên máy → không cài, trả False;
       * file máy chủ hỏng (< 1000 byte) / thiếu → không cài, trả False.
  2. realphone/real_daemon.py:
     - _real_home_lock / _real_home_up:
       * ghi _rl['lch_ok'][sr] = (sha256, ts), KHÔNG ghi _rbase 'lch_code';
       * lần 2 trong 6 giờ → không gọi adb;
       * quá 6 giờ → kiểm lại bằng 1 lệnh đọc, không cài;
       * máy nạp lại ROM (digest lại khác) → được nâng lại sau khi quá 6 giờ;
       * máy chủ đổi APK mới → tự nâng tiếp không cần khởi động lại;
       * cài xong vẫn khác / lỗi → 30 phút sau mới thử lại;
       * máy đang thuê (rented=True): kiểm digest trước (đúng rồi → ghi lch_ok, không xét hoãn; không đọc được → lch_err_t);
         01/01r7 · #164: chỉ khi khác mới xét _real_viewed(sr, grace=120): không ai xem → nâng ngay không gọi foreground_pkg/is_screen_on;
         có người xem (hoặc thiếu _real_viewed) + Home ở màn trước + sáng → hoãn tối đa 1 giờ; mở game hoặc màn tắt → nâng ngay;
       * công tắc REAL_HOME_UP=0 → không nâng.
  3. Giữ nguyên CRLF của windows/realphone.py & realphone/real_daemon.py.
"""
import ast
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import time
import types
from unittest import mock

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")]

OK = 0
FAIL = 0


def ck(name, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ✓ {name}", flush=True)
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {detail!r}" if detail != "" else ""), flush=True)


def load_mod(name, *rel):
    p = os.path.join(ROOT, *rel)
    sp = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(sp)
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        sp.loader.exec_module(m)
    finally:
        sys.stdout = old
    return m


def extract_funcs(src, names):
    tree = ast.parse(src)
    lines = src.splitlines(True)
    wanted = set(names)
    out = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            out.append("".join(lines[node.lineno - 1:node.end_lineno]))
    return "\n\n".join(out)


rp = load_mod("realphone_0101r6", "windows", "realphone.py")

RD_SRC = open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8").read().replace("\r\n", "\n")


def make_rd_ns():
    ns = {
        "os": os,
        "json": json,
        "time": types.SimpleNamespace(time=time.time),
        "realphone": rp,
        "LCH_PKG_REAL": rp.LAUNCHER_PKG,
        "REAL_HOME_UP": True,
        "REAL_HOME_UP_ERR_S": 1800.0,
        "REAL_HOME_UP_DEFER_S": 3600.0,
        "REAL_HOME_UP_CHK_S": 21600.0,
        "REAL_ICONS_S": 1800,
        "_rl": {"lch_ok": {}, "lch_err_t": {}, "lch_defer_t": {}, "bg_t": {}, "icons_t": {}},
        "real_launcher_apk": lambda: None,
        "real_devobj": lambda sr: None,
        "real_adb": lambda *a, **kw: (0, "", ""),
        "_rbase_get": lambda sr: {},
        "_rbase_set": lambda sr, **kw: None,
        "real_bg_due": lambda sr: False,
        "real_bg_once_due": lambda sr: False,
        "real_bg_once_mark": lambda sr: None,
    }
    exec(extract_funcs(RD_SRC, ("_lch_ver_of", "_real_home_up", "_real_home_lock")), ns)
    return ns


def make_apk(tag="v32", ver="2.32", size=2048, write_json=True):
    d = tempfile.mkdtemp(prefix="cb_lch_")
    apk = os.path.join(d, "cblauncher.apk")
    body = (b"PK\x03\x04" + tag.encode("utf-8") + b"\x00").ljust(size, b"A")[:size]
    with open(apk, "wb") as f:
        f.write(body)
    if write_json:
        jp = os.path.join(d, "cblauncher.json")
        with open(jp, "w", encoding="utf-8") as f:
            json.dump({"ver": ver, "code": 32, "pkg": rp.LAUNCHER_PKG}, f)
    return apk


def file_hashes(path):
    raw = open(path, "rb").read()
    return hashlib.sha256(raw).hexdigest().lower(), hashlib.md5(raw).hexdigest().lower()


class FakeSh:
    """Máy giả trả digest (sha256 hoặc md5 nếu has_sha256=False) theo file APK 'đang cài'."""

    def __init__(self, installed_apk=None, has_sha256=True, unreadable_digest=False,
                 fg_pkg="com.roblox.client", wake="Awake"):
        self.installed_apk = installed_apk
        self.has_sha256 = has_sha256
        self.unreadable_digest = unreadable_digest
        self.fg_pkg = fg_pkg
        self.wake = wake
        self.cmds = []

    def __call__(self, cmd, timeout=30):
        self.cmds.append(cmd)
        if cmd == "pm list packages":
            pkgs = ["package:com.android.chrome", "package:com.android.vending"]
            if self.installed_apk:
                pkgs.append(f"package:{rp.LAUNCHER_PKG}")
            return 0, "\n".join(pkgs) + "\n"
        if cmd == "pm list packages -d":
            return 0, ""
        if "pm path " in cmd and ("sha256sum" in cmd or "md5sum" in cmd):
            if not self.installed_apk or self.unreadable_digest:
                return 0, ""
            sha, md5 = file_hashes(self.installed_apk)
            if self.has_sha256:
                return 0, f"{sha}  /data/app/{rp.LAUNCHER_PKG}-1/base.apk\n"
            return 0, f"{md5}  /data/app/{rp.LAUNCHER_PKG}-1/base.apk\n"
        if "mCurrentFocus" in cmd:
            if not self.fg_pkg:
                return 0, "  mCurrentFocus=null\n"
            return 0, f"  mCurrentFocus=Window{{1234 u0 {self.fg_pkg}/{self.fg_pkg}.Main}}\n"
        if "mWakefulness=" in cmd:
            return 0, f"  mWakefulness={self.wake}\n"
        if "get-home-activity" in cmd or "resolve-activity" in cmd:
            return 0, f"{rp.LAUNCHER_HOME}\n"
        return 0, ""


print("== 1. launcher_digests / parse_digest / foreground_pkg / is_screen_on ==")
apk_old = make_apk(tag="v25", ver="2.25")
apk_new = make_apk(tag="v32", ver="2.32")
apk_v33 = make_apk(tag="v33", ver="2.33")
apk_small = make_apk(tag="tiny", size=500)
sha_new, md5_new = file_hashes(apk_new)

ck("1.0 Đã bỏ launcher_code_of khỏi windows/realphone.py", not hasattr(rp, "launcher_code_of"))
d_new = rp.launcher_digests(apk_new)
ck("1a. launcher_digests trả đúng {sha256, md5} chữ thường",
   d_new == {sha_new, md5_new}, d_new)
ck("1b. launcher_digests file < 1000 byte / thiếu / None → set()",
   rp.launcher_digests(apk_small) == set()
   and rp.launcher_digests(apk_new + ".missing") == set()
   and rp.launcher_digests(None) == set())

# Nhớ đệm theo (path, mtime_ns, size)
with mock.patch("builtins.open", side_effect=AssertionError("should hit cache")):
    ck("1c. launcher_digests dùng đệm khi (path, mtime_ns, size) không đổi",
       rp.launcher_digests(apk_new) == {sha_new, md5_new})

ck("1d. parse_digest lấy sha256 (64 hex, chữ thường)",
   rp.parse_digest(f"  {sha_new.upper()}  /data/app/base.apk\n") == sha_new)
ck("1e. parse_digest lấy md5 (32 hex, chữ thường) bỏ qua từ rác phía trước",
   rp.parse_digest(f"warn: no sha256sum\n{md5_new.upper()} /data/app/base.apk") == md5_new)
ck("1f. parse_digest chuỗi rỗng / không hợp lệ → ''",
   rp.parse_digest("") == ""
   and rp.parse_digest("abcdef123456 /data/app/base.apk") == ""
   and rp.parse_digest("z" * 64 + " " + "g" * 32) == "")

ck("1g. parse_foreground_pkg từ mCurrentFocus",
   rp.parse_foreground_pkg("  mCurrentFocus=Window{abc u0 vn.cloudblue.launcher/.Home}") == "vn.cloudblue.launcher")
ck("1h. parse_foreground_pkg từ topResumedActivity khi mCurrentFocus=null",
   rp.parse_foreground_pkg("  mCurrentFocus=null\n  topResumedActivity=ActivityRecord{1 u0 com.roblox.client/.Main t9}")
   == "com.roblox.client")

sh_fg = FakeSh(installed_apk=apk_new, fg_pkg=rp.LAUNCHER_PKG, wake="Asleep")
dev_fg = rp.Dev(sh_fg, None, log=lambda m: None)
ck("1i. Dev.launcher_digest() trả sha256", dev_fg.launcher_digest() == sha_new)
sh_fg.has_sha256 = False
ck("1j. Dev.launcher_digest() lùi sang md5 khi thiếu sha256sum", dev_fg.launcher_digest() == md5_new)
ck("1k. Dev.foreground_pkg() & is_screen_on()",
   dev_fg.foreground_pkg() == rp.LAUNCHER_PKG and dev_fg.is_screen_on() is False)
sh_fg.wake = "Awake"
ck("1l. Dev.is_screen_on() trả True khi Awake", dev_fg.is_screen_on() is True)


print("\n== 2. Dev.ensure_launcher(apk, upgrade=False / True) ==")
# 2a. Máy thiếu app → cài như cũ (+ launcher_cfg)
sh_miss = FakeSh(installed_apk=None)
inst_miss = []
def _inst_miss(p):
    inst_miss.append(p)
    sh_miss.installed_apk = p
    return 0, "Success"

ok_miss = rp.Dev(sh_miss, _inst_miss, log=lambda m: None).ensure_launcher(apk_new, upgrade=True)
ck("2a. Máy thiếu app (upgrade=True) → cài như cũ + gọi launcher_cfg",
   ok_miss is True and inst_miss == [apk_new]
   and any("vn.cloudblue.launcher.CFG" in c for c in sh_miss.cmds)
   and any("package_verifier_enable 1" in c for c in sh_miss.cmds))

# 2b. Máy có bản cũ + upgrade=False → giữ hành vi cũ, không cài
sh_old0 = FakeSh(installed_apk=apk_old)
inst_old0 = []
ok_old0 = rp.Dev(sh_old0, lambda p: inst_old0.append(p) or (0, "Success"), log=lambda m: None).ensure_launcher(apk_new, upgrade=False)
ck("2b. Máy có bản cũ + upgrade=False → không cài (giữ hành vi cũ)", ok_old0 is True and inst_old0 == [])

# 2c. Bằng sha256 → không cài
sh_eq_sha = FakeSh(installed_apk=apk_new, has_sha256=True)
inst_eq_sha = []
dev_eq_sha = rp.Dev(sh_eq_sha, lambda p: inst_eq_sha.append(p) or (0, "Success"), log=lambda m: None)
ok_eq_sha = dev_eq_sha.ensure_launcher(apk_new, upgrade=True)
ck("2c. Bằng sha256 → không cài, trả True, _launcher_upgraded=False",
   ok_eq_sha is True and inst_eq_sha == [] and dev_eq_sha._launcher_upgraded is False)

# 2d. Bằng md5 (máy không có sha256sum) → không cài
sh_eq_md5 = FakeSh(installed_apk=apk_new, has_sha256=False)
inst_eq_md5 = []
dev_eq_md5 = rp.Dev(sh_eq_md5, lambda p: inst_eq_md5.append(p) or (0, "Success"), log=lambda m: None)
ok_eq_md5 = dev_eq_md5.ensure_launcher(apk_new, upgrade=True)
ck("2d. Bằng md5 (thiếu sha256sum) → không cài, trả True, _launcher_upgraded=False",
   ok_eq_md5 is True and inst_eq_md5 == [] and dev_eq_md5._launcher_upgraded is False)

# 2e. Khác → cài -r đúng 1 lần rồi bằng
sh_up = FakeSh(installed_apk=apk_old)
inst_up = []
logs_up = []
def _inst_up(p):
    inst_up.append(p)
    sh_up.installed_apk = p
    return 0, "Success"

dev_up = rp.Dev(sh_up, _inst_up, log=logs_up.append)
ok_up = dev_up.ensure_launcher(apk_new, upgrade=True)
ck("2e. Digest khác → cài đúng 1 lần rồi khớp, trả True, _launcher_upgraded=True",
   ok_up is True and inst_up == [apk_new] and dev_up._launcher_upgraded is True
   and any("[realphone] nâng CloudBlue Home: xong" in m for m in logs_up), logs_up)
ck("2f. Tắt verifier trước khi cài & trả lại package_verifier_enable=1 sau khi cài",
   "settings put global verifier_verify_adb_installs 0" in sh_up.cmds
   and "settings put global package_verifier_enable 0" in sh_up.cmds
   and any("settings put global package_verifier_enable 1" in c for c in sh_up.cmds))
ck("2g. KHÔNG gỡ app, KHÔNG keyevent, KHÔNG set-home, KHÔNG đụng cài đặt khách (CFG)",
   not any("uninstall" in c for c in sh_up.cmds)
   and not any("keyevent" in c for c in sh_up.cmds)
   and not any("set-home-activity" in c or "add-role-holder" in c for c in sh_up.cmds)
   and not any("vn.cloudblue.launcher.CFG" in c for c in sh_up.cmds),
   sh_up.cmds)

# 2h. Cài xong vẫn khác → trả False
sh_stuck = FakeSh(installed_apk=apk_old)
inst_stuck = []
logs_stuck = []
dev_stuck = rp.Dev(sh_stuck, lambda p: inst_stuck.append(p) or (0, "Success"), log=logs_stuck.append)
ok_stuck = dev_stuck.ensure_launcher(apk_new, upgrade=True)
ck("2h. Cài xong digest vẫn khác → trả False, _launcher_upgraded=False",
   ok_stuck is False and inst_stuck == [apk_new] and dev_stuck._launcher_upgraded is False
   and any("[realphone] nâng CloudBlue Home: lỗi" in m for m in logs_stuck), logs_stuck)

# 2i. Không đọc được digest trên máy → không cài, trả False
sh_unr = FakeSh(installed_apk=apk_old, unreadable_digest=True)
inst_unr = []
ok_unr = rp.Dev(sh_unr, lambda p: inst_unr.append(p) or (0, "Success"), log=lambda m: None).ensure_launcher(apk_new, upgrade=True)
ck("2i. Không đọc được digest trên máy → không cài, trả False", ok_unr is False and inst_unr == [])

# 2j. File máy chủ hỏng (<1000B) / thiếu → không cài, trả False
sh_bad = FakeSh(installed_apk=apk_old)
inst_bad = []
dev_bad = rp.Dev(sh_bad, lambda p: inst_bad.append(p) or (0, "Success"), log=lambda m: None)
ok_small = dev_bad.ensure_launcher(apk_small, upgrade=True)
ok_none = dev_bad.ensure_launcher(apk_new + ".missing", upgrade=True)
ck("2j. File máy chủ hỏng/thiếu → không cài, trả False",
   ok_small is False and ok_none is False and inst_bad == [])


print("\n== 3. real_daemon: _real_home_lock / _real_home_up ==")
ck("3.0 Nguồn real_daemon.py có REAL_HOME_UP_CHK_S, REAL_HOME_UP_DEFER_S=3600, _rl['lch_ok'], không còn 'lch_code'",
   'REAL_HOME_UP = REAL_AUTO and _f("REAL_HOME_UP", 1) > 0' in RD_SRC
   and 'REAL_HOME_UP_DEFER_S = 3600.0' in RD_SRC
   and 'REAL_HOME_UP_CHK_S = 21600.0' in RD_SRC
   and '"lch_ok": {}' in RD_SRC
   and '"lch_code"' not in RD_SRC
   and '_real_home_up(sr, dv, rented=rented)' in RD_SRC)

rd_ns = make_rd_ns()


def reset_rl():
    rd_ns["_rl"]["lch_ok"] = {}
    rd_ns["_rl"]["lch_err_t"] = {}
    rd_ns["_rl"]["lch_defer_t"] = {}
    rd_ns["_rl"]["bg_t"] = {}
    rd_ns["_rl"]["icons_t"] = {}


rbase_store = {}
def fake_rbase_get(sr):
    return dict(rbase_store.get(sr, {}))
def fake_rbase_set(sr, **kw):
    rbase_store.setdefault(sr, {}).update(kw)


rd_ns["_rbase_get"] = fake_rbase_get
rd_ns["_rbase_set"] = fake_rbase_set


# 3a. Máy trong kho → nâng ngay, ghi lch_ok=(sha256, ts), không ghi _rbase lch_code;
#     lần 2 trong 6 giờ KHÔNG gọi adb; quá 6 giờ kiểm lại bằng 1 lệnh đọc, không cài;
#     máy nạp lại ROM (digest khác) → nâng lại sau khi quá 6 giờ!
reset_rl()
rbase_store.clear()
rbase_store["S9IDLE"] = {"port_ver": "14.12m"}
sh_idle = FakeSh(installed_apk=apk_old, fg_pkg=rp.LAUNCHER_PKG, wake="Awake")
inst_idle = []
def _inst_idle(p):
    inst_idle.append(p)
    sh_idle.installed_apk = p
    return 0, "Success"
dv_idle = rp.Dev(sh_idle, _inst_idle, log=lambda m: None)
dv_idle.lock_home = lambda go_home=True: {"ok": True, "changed": [], "home": rp.LAUNCHER_HOME, "why": ""}

t_idle = [10000.0]
buf = io.StringIO()
rd_ns["REAL_HOME_UP"] = True
rd_ns["real_devobj"] = lambda sr: dv_idle
rd_ns["real_launcher_apk"] = lambda: apk_new
rd_ns["time"] = types.SimpleNamespace(time=lambda: t_idle[0])
with mock.patch("sys.stdout", buf):
    rd_ns["_real_home_lock"]("S9IDLE", bg=True, rented=False)

out_idle = buf.getvalue()
ck("3a. Máy trong kho nâng ngay (cài 1 lần), ghi lch_ok=(sha256, ts), không ghi _rbase lch_code",
   inst_idle == [apk_new]
   and rd_ns["_rl"]["lch_ok"].get("S9IDLE") == (sha_new, 10000.0)
   and "lch_code" not in rbase_store.get("S9IDLE", {}))
ck("3b. In đúng log 1 dòng « [máy thật] 🏠 S9IDLE: nâng CloudBlue Home → bản 2.32 »",
   "[máy thật] 🏠 S9IDLE: nâng CloudBlue Home → bản 2.32" in out_idle, out_idle)

# Lần 2 trong 6 giờ → KHÔNG gọi adb
sh_idle.cmds.clear()
t_idle[0] = 10000.0 + 3600.0
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_up"]("S9IDLE", dv_idle, rented=False)
ck("3c. Lần 2 trong 6 giờ → không gọi adb, không cài",
   sh_idle.cmds == [] and inst_idle == [apk_new], sh_idle.cmds)

# Quá 6 giờ → kiểm lại bằng 1 lệnh đọc digest + 1 lệnh appops cấp/kiểm quyền, không cài
sh_idle.cmds.clear()
t_idle[0] = 10000.0 + 21601.0
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_up"]("S9IDLE", dv_idle, rented=False)
ck("3d. Quá 6 giờ → kiểm lại bằng 1 lệnh đọc + 1 lệnh appops, không cài, làm mới lch_ok",
   len(sh_idle.cmds) == 2 and "pm path " in sh_idle.cmds[0] and "cmd appops set" in sh_idle.cmds[1]
   and inst_idle == [apk_new]
   and rd_ns["_rl"]["lch_ok"].get("S9IDLE") == (sha_new, 31601.0),
   sh_idle.cmds)

# Máy nạp lại ROM (APK trên máy quay về bản cũ) → quá 6 giờ sẽ nâng lại
sh_idle.installed_apk = apk_old
sh_idle.cmds.clear()
t_idle[0] = 31601.0 + 21601.0
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_lock"]("S9IDLE", bg=True, rented=False)
ck("3e. Máy nạp lại ROM (digest lại khác) → quá 6 giờ được nâng lại",
   inst_idle == [apk_new, apk_new]
   and sh_idle.installed_apk == apk_new
   and rd_ns["_rl"]["lch_ok"].get("S9IDLE") == (sha_new, 53202.0))

# Máy chủ có APK mới (v33) → nâng ngay không cần chờ 6 giờ hay khởi động lại
sha_v33, _ = file_hashes(apk_v33)
rd_ns["real_launcher_apk"] = lambda: apk_v33
t_idle[0] = 53202.0 + 60.0
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_lock"]("S9IDLE", bg=True, rented=False)
ck("3f. Máy chủ đổi APK mới → tự nâng tiếp ngay không cần khởi động lại",
   inst_idle == [apk_new, apk_new, apk_v33]
   and rd_ns["_rl"]["lch_ok"].get("S9IDLE") == (sha_v33, 53262.0))

# 3g. Máy ĐANG THUÊ lần đầu (chưa có lch_ok) mà ĐÃ ĐÚNG bản → ghi lch_ok, không xét hoãn, không cài
reset_rl()
rbase_store.clear()
sh_rent_ok = FakeSh(installed_apk=apk_new, fg_pkg=rp.LAUNCHER_PKG, wake="Awake")
inst_rent_ok = []
dv_rent_ok = rp.Dev(sh_rent_ok, lambda p: inst_rent_ok.append(p) or (0, "Success"), log=lambda m: None)
dv_rent_ok.lock_home = lambda go_home=True: {"ok": True, "changed": [], "home": rp.LAUNCHER_HOME, "why": ""}
rd_ns["real_devobj"] = lambda sr: dv_rent_ok
rd_ns["real_launcher_apk"] = lambda: apk_new
rd_ns["time"] = types.SimpleNamespace(time=lambda: 20000.0)
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_lock"]("S9ROK", bg=False, rented=True)
ck("3g. Máy thuê lần đầu đã đúng bản → 1 lệnh đọc + 1 lệnh appops, ghi lch_ok, không xét hoãn, không cài",
   len(sh_rent_ok.cmds) == 2 and "pm path " in sh_rent_ok.cmds[0] and "cmd appops set" in sh_rent_ok.cmds[1]
   and inst_rent_ok == []
   and rd_ns["_rl"]["lch_ok"].get("S9ROK") == (sha_new, 20000.0)
   and "S9ROK" not in rd_ns["_rl"]["lch_defer_t"],
   sh_rent_ok.cmds)

# 3h. Máy ĐANG THUÊ lần đầu không đọc được digest → ghi lch_err_t, thoát, không cài, không hoãn
reset_rl()
sh_rent_unr = FakeSh(installed_apk=apk_old, unreadable_digest=True, fg_pkg=rp.LAUNCHER_PKG, wake="Awake")
inst_rent_unr = []
dv_rent_unr = rp.Dev(sh_rent_unr, lambda p: inst_rent_unr.append(p) or (0, "Success"), log=lambda m: None)
dv_rent_unr.lock_home = lambda go_home=True: {"ok": True, "changed": [], "home": rp.LAUNCHER_HOME, "why": ""}
rd_ns["real_devobj"] = lambda sr: dv_rent_unr
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_lock"]("S9RUNR", bg=False, rented=True)
ck("3h. Máy thuê không đọc được digest → ghi lch_err_t, không cài, không hoãn",
   inst_rent_unr == []
   and rd_ns["_rl"]["lch_err_t"].get("S9RUNR") == 20000.0
   and "S9RUNR" not in rd_ns["_rl"]["lch_defer_t"])

# 3i. 01/01r7 · #164: Máy ĐANG THUÊ khác bản + CÓ NGƯỜI XEM + Home ở màn trước + màn sáng → hoãn; quá 1 giờ → nâng
reset_rl()
sh_rent = FakeSh(installed_apk=apk_old, fg_pkg=rp.LAUNCHER_PKG, wake="Awake")
inst_rent = []
def _inst_rent(p):
    inst_rent.append(p)
    sh_rent.installed_apk = p
    return 0, "Success"
dv_rent = rp.Dev(sh_rent, _inst_rent, log=lambda m: None)
dv_rent.lock_home = lambda go_home=True: {"ok": True, "changed": [], "home": rp.LAUNCHER_HOME, "why": ""}

viewed_calls = []
t_now = [10000.0]
rd_ns["REAL_HOME_UP"] = True
rd_ns["_real_viewed"] = lambda sr, grace=120: viewed_calls.append((sr, grace)) or True
rd_ns["real_devobj"] = lambda sr: dv_rent
rd_ns["real_launcher_apk"] = lambda: apk_new
rd_ns["time"] = types.SimpleNamespace(time=lambda: t_now[0])
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_lock"]("S9RENT", bg=False, rented=True)
    ck("3i. Máy thuê có người xem + Home ở màn trước (t=0) → hoãn, chưa cài (gọi _real_viewed grace=120)",
       inst_rent == [] and viewed_calls == [("S9RENT", 120)], viewed_calls)
    t_now[0] = 10000.0 + 3000.0
    rd_ns["_real_home_lock"]("S9RENT", bg=False, rented=True)
    ck("3j. Máy thuê có người xem + Home ở màn trước (sau 50 phút) → vẫn hoãn", inst_rent == [])
    t_now[0] = 10000.0 + 3601.0
    rd_ns["_real_home_lock"]("S9RENT", bg=False, rented=True)
    ck("3k. Máy thuê có người xem + Home ở màn trước (quá 1 giờ) → vẫn nâng",
       inst_rent == [apk_new] and rd_ns["_rl"]["lch_ok"].get("S9RENT") == (sha_new, 13601.0))

# 3k2. 01/01r7 · #164: Máy ĐANG THUÊ khác bản + KHÔNG AI XEM + Home ở màn trước + màn sáng → nâng ngay, KHÔNG gọi foreground_pkg / is_screen_on
reset_rl()
sh_noview = FakeSh(installed_apk=apk_old, fg_pkg=rp.LAUNCHER_PKG, wake="Awake")
inst_noview = []
def _inst_noview(p):
    inst_noview.append(p)
    sh_noview.installed_apk = p
    return 0, "Success"
dv_noview = rp.Dev(sh_noview, _inst_noview, log=lambda m: None)
dv_noview.lock_home = lambda go_home=True: {"ok": True, "changed": [], "home": rp.LAUNCHER_HOME, "why": ""}
called_ui = []
dv_noview.foreground_pkg = lambda: called_ui.append("fg") or rp.LAUNCHER_PKG
dv_noview.is_screen_on = lambda: called_ui.append("scr") or True
nv_calls = []
rd_ns["_real_viewed"] = lambda sr, grace=120: nv_calls.append((sr, grace)) or False
rd_ns["real_devobj"] = lambda sr: dv_noview
rd_ns["time"] = types.SimpleNamespace(time=lambda: 25000.0)
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_lock"]("S9NOVIEW", bg=False, rented=True)
ck("3k2. Máy thuê không ai xem + Home ở màn trước → nâng ngay, không gọi foreground_pkg / is_screen_on",
   inst_noview == [apk_new] and called_ui == [] and nv_calls == [("S9NOVIEW", 120)]
   and not any("mCurrentFocus" in c or "mWakefulness=" in c for c in sh_noview.cmds),
   (inst_noview, called_ui, nv_calls))

# 3k3. 01/01r7 · #164: Thiếu _real_viewed trong không gian tên → coi như có người xem (an toàn) → hoãn
reset_rl()
sh_nofn = FakeSh(installed_apk=apk_old, fg_pkg=rp.LAUNCHER_PKG, wake="Awake")
inst_nofn = []
dv_nofn = rp.Dev(sh_nofn, lambda p: inst_nofn.append(p) or (0, "Success"), log=lambda m: None)
dv_nofn.lock_home = lambda go_home=True: {"ok": True, "changed": [], "home": rp.LAUNCHER_HOME, "why": ""}
rd_ns.pop("_real_viewed", None)
rd_ns["real_devobj"] = lambda sr: dv_nofn
rd_ns["time"] = types.SimpleNamespace(time=lambda: 26000.0)
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_lock"]("S9NOFN", bg=False, rented=True)
ck("3k3. Thiếu _real_viewed trong namespace → coi như có người xem (an toàn), hoãn",
   inst_nofn == [] and rd_ns["_rl"]["lch_defer_t"].get("S9NOFN") == 26000.0)

# 3l. 01/01r7 · #164: Máy ĐANG THUÊ khác bản + CÓ NGƯỜI XEM + đang chơi game (Home không ở trước) → nâng ngay
reset_rl()
sh_game = FakeSh(installed_apk=apk_old, fg_pkg="com.roblox.client", wake="Awake")
inst_game = []
def _inst_game(p):
    inst_game.append(p)
    sh_game.installed_apk = p
    return 0, "Success"
dv_game = rp.Dev(sh_game, _inst_game, log=lambda m: None)
dv_game.lock_home = lambda go_home=True: {"ok": True, "changed": [], "home": rp.LAUNCHER_HOME, "why": ""}
rd_ns["_real_viewed"] = lambda sr, grace=120: True
rd_ns["real_devobj"] = lambda sr: dv_game
rd_ns["time"] = types.SimpleNamespace(time=time.time)
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_lock"]("S9GAME", bg=False, rented=True)
ck("3l. Máy thuê có người xem + đang chơi game (Home không ở màn trước) → nâng ngay", inst_game == [apk_new])

# 3m. Máy ĐANG THUÊ khác bản + CÓ NGƯỜI XEM: màn hình đang tắt dù Home ở trước → nâng ngay
reset_rl()
sh_off = FakeSh(installed_apk=apk_old, fg_pkg=rp.LAUNCHER_PKG, wake="Asleep")
inst_off = []
def _inst_off(p):
    inst_off.append(p)
    sh_off.installed_apk = p
    return 0, "Success"
dv_off = rp.Dev(sh_off, _inst_off, log=lambda m: None)
dv_off.lock_home = lambda go_home=True: {"ok": True, "changed": [], "home": rp.LAUNCHER_HOME, "why": ""}
rd_ns["_real_viewed"] = lambda sr, grace=120: True
rd_ns["real_devobj"] = lambda sr: dv_off
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_lock"]("S9OFF", bg=False, rented=True)
ck("3m. Máy thuê có người xem + màn hình đang tắt (Asleep) → nâng ngay", inst_off == [apk_new])

# 3n. Cài xong vẫn khác → False và 30 phút (1800s) sau mới thử lại
reset_rl()
sh_err = FakeSh(installed_apk=apk_old, fg_pkg="com.roblox.client", wake="Awake")
inst_err = []
def _inst_err(p):
    inst_err.append(p)
    return 0, "Success"  # cài trả Success nhưng APK trên máy vẫn là bản cũ!
dv_err = rp.Dev(sh_err, _inst_err, log=lambda m: None)
dv_err.lock_home = lambda go_home=True: {"ok": True, "changed": [], "home": rp.LAUNCHER_HOME, "why": ""}
t_err = [50000.0]
rd_ns["real_devobj"] = lambda sr: dv_err
rd_ns["time"] = types.SimpleNamespace(time=lambda: t_err[0])
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_lock"]("S9ERR", bg=True, rented=False)
    t_err[0] = 50000.0 + 900.0   # 15 phút → chưa thử lại
    rd_ns["_real_home_lock"]("S9ERR", bg=True, rented=False)
    ck("3n. Cài xong vẫn khác → trong vòng 30 phút không thử lại", len(inst_err) == 1, len(inst_err))
    t_err[0] = 50000.0 + 1801.0  # quá 30 phút → thử lại
    rd_ns["_real_home_lock"]("S9ERR", bg=True, rented=False)
    ck("3o. Cài xong vẫn khác → sau 30 phút thử lại", len(inst_err) == 2, len(inst_err))

# 3p. REAL_HOME_UP=0 → không nâng
reset_rl()
sh_dis = FakeSh(installed_apk=apk_old)
inst_dis = []
dv_dis = rp.Dev(sh_dis, lambda p: inst_dis.append(p) or (0, "Success"), log=lambda m: None)
dv_dis.lock_home = lambda go_home=True: {"ok": True, "changed": [], "home": rp.LAUNCHER_HOME, "why": ""}
rd_ns["REAL_HOME_UP"] = False
rd_ns["real_devobj"] = lambda sr: dv_dis
rd_ns["time"] = types.SimpleNamespace(time=time.time)
with mock.patch("sys.stdout", io.StringIO()):
    rd_ns["_real_home_lock"]("S9DIS", bg=True, rented=False)
ck("3p. REAL_HOME_UP=0 → không nâng", inst_dis == [])


print("\n== 4. Giữ nguyên CRLF ==")
for rel in (("windows", "realphone.py"), ("realphone", "real_daemon.py")):
    raw = open(os.path.join(ROOT, *rel), "rb").read()
    lf_only = raw.count(b"\n") - raw.count(b"\r\n")
    ck(f"4. {'/'.join(rel)} giữ nguyên CRLF (không lẫn LF)", lf_only == 0, f"lf_only={lf_only}")


print(f"\n{OK}/{OK + FAIL} pass ({FAIL} lỗi)")
sys.exit(1 if FAIL else 0)
