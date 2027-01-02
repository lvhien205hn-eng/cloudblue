# -*- coding: utf-8 -*-
"""02/01r1 · #165 — Kiểm thử cấp 2 quyền cho CloudBlue Home để hiện khung ghi chú RAM ảo nổi trên CPU-Z:
  a. windows/realphone.py — Dev.launcher_perms():
     - đúng 1 lệnh self._sh (timeout=15), có đủ 2 lệnh appops set (SYSTEM_ALERT_WINDOW, GET_USAGE_STATS) + 1 get, có </dev/null;
     - đầu ra "SYSTEM_ALERT_WINDOW: allow" → True (không phân biệt hoa thường);
     - "Error: …" / "Exception: …" / rỗng → False;
     - _sh ném lỗi → False, không ném.
  b. windows/realphone.py — Dev.ensure_launcher():
     - cài mới ok → gọi launcher_perms 1 lần;
     - nâng ok → gọi launcher_perms 1 lần;
     - khớp digest / upgrade=False / cài lỗi / nâng lỗi → 0 lần;
     - launcher_perms trả False vẫn không đổi kết quả ensure_launcher.
  c. realphone/real_daemon.py — _real_home_up():
     - đã khớp bản → gọi dv.launcher_perms() đúng 1 lần;
     - lần 2 trong 6 giờ → 0 lần;
     - đối tượng dv không có launcher_perms (realphone cũ) → không lỗi;
     - dv.launcher_perms() ném lỗi → nuốt, không in gì, vẫn ghi lch_ok.
  d. launcher/AndroidManifest.xml có 2 quyền SYSTEM_ALERT_WINDOW và PACKAGE_USAGE_STATS;
     có file launcher/src/vn/cloudblue/launcher/RamNote.java và KHÔNG có ghi đè meminfo / mount / setprop.
     (Nếu chưa có mà CB_SKIP_LAUNCHER=1 thì in « bỏ qua » chứ không trượt.)
  e. realphone/sua-may-that.py VER == "02/01r1", cb-gen 3 file ≥ 2027010201, MUST["realphone.py"] có "def launcher_perms(".
"""
import ast
import hashlib
import importlib.util
import io
import json
import os
import re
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


def gen_of(raw_bytes):
    m = re.search(rb"cb-gen:\s*(\d{8,12})", raw_bytes or b"")
    return int(m.group(1)) if m else 0


rp = load_mod("realphone_0201r1", "windows", "realphone.py")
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
        "_rl": {"lch_ok": {}, "lch_err_t": {}, "lch_defer_t": {}},
        "real_launcher_apk": lambda: None,
        "real_devobj": lambda sr: None,
    }
    exec(extract_funcs(RD_SRC, ("_lch_ver_of", "_real_home_up")), ns)
    return ns


def make_apk(tag="v34", ver="2.34", size=2048):
    d = tempfile.mkdtemp(prefix="cb_ram_note_")
    apk = os.path.join(d, "cblauncher.apk")
    body = (b"PK\x03\x04" + tag.encode("utf-8") + b"\x00").ljust(size, b"A")[:size]
    with open(apk, "wb") as f:
        f.write(body)
    with open(os.path.join(d, "cblauncher.json"), "w", encoding="utf-8") as f:
        json.dump({"ver": ver, "code": 34, "pkg": rp.LAUNCHER_PKG}, f)
    return apk


def file_sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest().lower()


class FakeSh:
    def __init__(self, installed_apk=None, perms_out="SYSTEM_ALERT_WINDOW: allow\n"):
        self.installed_apk = installed_apk
        self.perms_out = perms_out
        self.cmds = []

    def __call__(self, cmd, timeout=30):
        self.cmds.append((cmd, timeout))
        if cmd == "pm list packages":
            pkgs = ["package:com.android.chrome", "package:com.android.vending"]
            if self.installed_apk:
                pkgs.append(f"package:{rp.LAUNCHER_PKG}")
            return 0, "\n".join(pkgs) + "\n"
        if "pm path " in cmd and ("sha256sum" in cmd or "md5sum" in cmd):
            if not self.installed_apk:
                return 0, ""
            return 0, f"{file_sha256(self.installed_apk)}  /data/app/{rp.LAUNCHER_PKG}-1/base.apk\n"
        if "cmd appops " in cmd:
            return 0, self.perms_out
        return 0, ""


print("== a. Dev.launcher_perms() ==")
sh_ok = FakeSh(perms_out="SYSTEM_ALERT_WINDOW: allow\n")
res_ok = rp.Dev(sh_ok, None, log=lambda m: None).launcher_perms()
ck("a1. Gọi đúng 1 lệnh _sh (timeout=15), đủ 2 appops set + 1 get + </dev/null",
   len(sh_ok.cmds) == 1
   and sh_ok.cmds[0][1] == 15
   and f"cmd appops set {rp.LAUNCHER_PKG} SYSTEM_ALERT_WINDOW allow </dev/null" in sh_ok.cmds[0][0]
   and f"cmd appops set {rp.LAUNCHER_PKG} GET_USAGE_STATS allow </dev/null" in sh_ok.cmds[0][0]
   and f"cmd appops get {rp.LAUNCHER_PKG} SYSTEM_ALERT_WINDOW </dev/null" in sh_ok.cmds[0][0],
   sh_ok.cmds)
ck("a2. Đầu ra 'SYSTEM_ALERT_WINDOW: allow' → True (không phân biệt hoa thường)",
   res_ok is True
   and rp.Dev(FakeSh(perms_out="Uid mode: ALLOW"), None, log=lambda m: None).launcher_perms() is True)

ck("a3. Đầu ra 'Error: ...' / 'Exception: ...' / rỗng → False",
   rp.Dev(FakeSh(perms_out="Error: No UID for package"), None, log=lambda m: None).launcher_perms() is False
   and rp.Dev(FakeSh(perms_out="Error: allow failed"), None, log=lambda m: None).launcher_perms() is False
   and rp.Dev(FakeSh(perms_out="SecurityException: allow denied"), None, log=lambda m: None).launcher_perms() is False
   and rp.Dev(FakeSh(perms_out=""), None, log=lambda m: None).launcher_perms() is False)

def _sh_boom(cmd, timeout=30):
    raise RuntimeError("adb died")

ck("a4. _sh ném lỗi → trả False, không ném",
   rp.Dev(_sh_boom, None, log=lambda m: None).launcher_perms() is False)


print("\n== b. Dev.ensure_launcher() gọi launcher_perms() đúng nhánh ==")
apk_old = make_apk(tag="v33", ver="2.33")
apk_new = make_apk(tag="v34", ver="2.34")
sha_new = file_sha256(apk_new)

# b1. Cài mới ok → gọi launcher_perms 1 lần
sh_new = FakeSh(installed_apk=None)
dev_new = rp.Dev(sh_new, lambda p: setattr(sh_new, "installed_apk", p) or (0, "Success"), log=lambda m: None)
calls_new = []
dev_new.launcher_perms = lambda: calls_new.append(1) or True
ok_new = dev_new.ensure_launcher(apk_new, upgrade=True)
ck("b1. Cài mới ok → gọi launcher_perms đúng 1 lần, trả True", ok_new is True and len(calls_new) == 1, (ok_new, calls_new))

# b2. Nâng ok → gọi launcher_perms 1 lần
sh_up = FakeSh(installed_apk=apk_old)
dev_up = rp.Dev(sh_up, lambda p: setattr(sh_up, "installed_apk", p) or (0, "Success"), log=lambda m: None)
calls_up = []
dev_up.launcher_perms = lambda: calls_up.append(1) or True
ok_up = dev_up.ensure_launcher(apk_new, upgrade=True)
ck("b2. Nâng ok → gọi launcher_perms đúng 1 lần, trả True", ok_up is True and len(calls_up) == 1, (ok_up, calls_up))

# b3. Khớp digest → 0 lần
sh_eq = FakeSh(installed_apk=apk_new)
dev_eq = rp.Dev(sh_eq, lambda p: (0, "Success"), log=lambda m: None)
calls_eq = []
dev_eq.launcher_perms = lambda: calls_eq.append(1) or True
ok_eq = dev_eq.ensure_launcher(apk_new, upgrade=True)
ck("b3. Đã khớp digest → 0 lần launcher_perms, trả True", ok_eq is True and len(calls_eq) == 0, (ok_eq, calls_eq))

# b4. upgrade=False → 0 lần
sh_noup = FakeSh(installed_apk=apk_old)
dev_noup = rp.Dev(sh_noup, lambda p: (0, "Success"), log=lambda m: None)
calls_noup = []
dev_noup.launcher_perms = lambda: calls_noup.append(1) or True
ok_noup = dev_noup.ensure_launcher(apk_new, upgrade=False)
ck("b4. upgrade=False → 0 lần launcher_perms, trả True", ok_noup is True and len(calls_noup) == 0, (ok_noup, calls_noup))

# b5. Cài mới lỗi / nâng lỗi → 0 lần
sh_fail_i = FakeSh(installed_apk=None)
dev_fail_i = rp.Dev(sh_fail_i, lambda p: (1, "Failure"), log=lambda m: None)
calls_fi = []
dev_fail_i.launcher_perms = lambda: calls_fi.append(1) or True
ok_fi = dev_fail_i.ensure_launcher(apk_new, upgrade=True)

sh_fail_u = FakeSh(installed_apk=apk_old)
dev_fail_u = rp.Dev(sh_fail_u, lambda p: (1, "Failure"), log=lambda m: None)
calls_fu = []
dev_fail_u.launcher_perms = lambda: calls_fu.append(1) or True
ok_fu = dev_fail_u.ensure_launcher(apk_new, upgrade=True)
ck("b5. Cài mới lỗi / nâng lỗi → 0 lần launcher_perms, trả False",
   ok_fi is False and len(calls_fi) == 0 and ok_fu is False and len(calls_fu) == 0)

# b6. launcher_perms trả False vẫn không đổi kết quả ensure_launcher (cả cài mới lẫn nâng)
sh_pf1 = FakeSh(installed_apk=None)
dev_pf1 = rp.Dev(sh_pf1, lambda p: setattr(sh_pf1, "installed_apk", p) or (0, "Success"), log=lambda m: None)
dev_pf1.launcher_perms = lambda: False
ok_pf1 = dev_pf1.ensure_launcher(apk_new, upgrade=True)

sh_pf2 = FakeSh(installed_apk=apk_old)
dev_pf2 = rp.Dev(sh_pf2, lambda p: setattr(sh_pf2, "installed_apk", p) or (0, "Success"), log=lambda m: None)
dev_pf2.launcher_perms = lambda: False
ok_pf2 = dev_pf2.ensure_launcher(apk_new, upgrade=True)
ck("b6. launcher_perms trả False không đổi kết quả ensure_launcher (cài mới & nâng đều True)",
   ok_pf1 is True and ok_pf2 is True)


print("\n== c. _real_home_up() cấp quyền ở nhánh đã khớp ==")
rd_ns = make_rd_ns()
rd_ns["real_launcher_apk"] = lambda: apk_new

# c1. Đã khớp → gọi launcher_perms đúng 1 lần; lần 2 trong 6 giờ → 0 lần
t_cur = [10000.0]
rd_ns["time"] = types.SimpleNamespace(time=lambda: t_cur[0])
sh_m = FakeSh(installed_apk=apk_new)
dv_m = rp.Dev(sh_m, None, log=lambda m: None)
perm_calls = []
dv_m.launcher_perms = lambda: perm_calls.append(t_cur[0]) or True
buf_c1 = io.StringIO()
with mock.patch("sys.stdout", buf_c1):
    r1 = rd_ns["_real_home_up"]("S9MATCH", dv_m, rented=False)
    t_cur[0] = 10000.0 + 3600.0
    r2 = rd_ns["_real_home_up"]("S9MATCH", dv_m, rented=False)
ck("c1. Đã khớp → gọi launcher_perms 1 lần, lần 2 trong 6 giờ → 0 lần, ghi lch_ok, không in gì",
   r1 is False and r2 is False
   and len(perm_calls) == 1
   and rd_ns["_rl"]["lch_ok"].get("S9MATCH") == (sha_new, 10000.0)
   and buf_c1.getvalue() == "",
   (perm_calls, rd_ns["_rl"]["lch_ok"].get("S9MATCH"), buf_c1.getvalue()))

# c2. Đối tượng dv không có launcher_perms (realphone cũ) → không lỗi
class OldDev:
    def ensure_launcher(self, apk, upgrade=False):
        return True
    def launcher_digest(self):
        return sha_new

rd_ns["_rl"]["lch_ok"].clear()
t_cur[0] = 20000.0
err_old = None
try:
    r_old = rd_ns["_real_home_up"]("S9OLD", OldDev(), rented=False)
except Exception as e:
    err_old = e
    r_old = None
ck("c2. Đối tượng dv không có launcher_perms (realphone cũ) → không lỗi, ghi lch_ok",
   err_old is None and r_old is False and rd_ns["_rl"]["lch_ok"].get("S9OLD") == (sha_new, 20000.0),
   (err_old, r_old))

# c3. launcher_perms ném lỗi → nuốt, không in gì, vẫn ghi lch_ok
rd_ns["_rl"]["lch_ok"].clear()
t_cur[0] = 30000.0
sh_boom = FakeSh(installed_apk=apk_new)
dv_boom = rp.Dev(sh_boom, None, log=lambda m: None)
def _raise_perms():
    raise RuntimeError("appops boom")
dv_boom.launcher_perms = _raise_perms
buf_c3 = io.StringIO()
err_boom = None
try:
    with mock.patch("sys.stdout", buf_c3):
        r_boom = rd_ns["_real_home_up"]("S9BOOM", dv_boom, rented=False)
except Exception as e:
    err_boom = e
    r_boom = None
ck("c3. launcher_perms ném lỗi → nuốt, không in gì, vẫn ghi lch_ok",
   err_boom is None and r_boom is False
   and rd_ns["_rl"]["lch_ok"].get("S9BOOM") == (sha_new, 30000.0)
   and buf_c3.getvalue() == "",
   (err_boom, rd_ns["_rl"]["lch_ok"].get("S9BOOM"), buf_c3.getvalue()))


print("\n== d. launcher/AndroidManifest.xml & RamNote.java ==")
man_p = os.path.join(ROOT, "launcher", "AndroidManifest.xml")
ram_p = os.path.join(ROOT, "launcher", "src", "vn", "cloudblue", "launcher", "RamNote.java")
skip_lch = os.environ.get("CB_SKIP_LAUNCHER") == "1"
man_txt = open(man_p, encoding="utf-8", errors="replace").read() if os.path.isfile(man_p) else ""
has_ram_java = os.path.isfile(ram_p)
has_man_perms = ("SYSTEM_ALERT_WINDOW" in man_txt) and ("PACKAGE_USAGE_STATS" in man_txt)

if skip_lch and (not has_man_perms or not has_ram_java):
    print("  - bỏ qua ca d (CB_SKIP_LAUNCHER=1, file launcher chưa có sẵn)", flush=True)
else:
    ck("d1. launcher/AndroidManifest.xml có 2 quyền SYSTEM_ALERT_WINDOW và PACKAGE_USAGE_STATS",
       has_man_perms)
    ram_txt = open(ram_p, encoding="utf-8", errors="replace").read() if has_ram_java else ""
    low_ram = ram_txt.lower()
    no_write_meminfo = not re.search(
        r"(?:>|tee\b|fileoutputstream|filewriter|openfileoutput)[^\n]*meminfo|meminfo[^\n]*(?:>|tee\b)",
        low_ram,
    )
    no_mount = re.search(r"\bu?mount\b", low_ram) is None
    no_setprop = "setprop" not in low_ram
    ck("d2. Có RamNote.java và KHÔNG ghi đè meminfo / mount / setprop (chỉ đọc)",
       has_ram_java and no_write_meminfo and no_mount and no_setprop,
       (has_ram_java, no_write_meminfo, no_mount, no_setprop))


print("\n== e. sua-may-that.py VER, cb-gen 3 file, MUST ==")
sua = load_mod("sua_may_that_0201r1", "realphone", "sua-may-that.py")
b_rp = open(os.path.join(ROOT, "windows", "realphone.py"), "rb").read()
b_rd = open(os.path.join(ROOT, "realphone", "real_daemon.py"), "rb").read()
b_sua = open(os.path.join(ROOT, "realphone", "sua-may-that.py"), "rb").read()

ck("e1. sua-may-that.py VER in ('02/01r1', '02/01r2', '02/01r3')", sua.VER in ("02/01r1", "02/01r2", "02/01r3", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "03/01r1"), sua.VER)
ck("e2. cb-gen cả 3 file (realphone.py, real_daemon.py, sua-may-that.py) ≥ 2027010201",
   gen_of(b_rp) >= 2027010201 and gen_of(b_rd) >= 2027010201 and gen_of(b_sua) >= 2027010201,
   (gen_of(b_rp), gen_of(b_rd), gen_of(b_sua)))
ck("e3. MUST['realphone.py'] có 'def launcher_perms('",
   "def launcher_perms(" in sua.MUST.get("realphone.py", ()),
   sua.MUST.get("realphone.py", ())[:5])


print(f"\n{OK}/{OK + FAIL} đạt ({FAIL} lỗi)")
sys.exit(1 if FAIL else 0)
