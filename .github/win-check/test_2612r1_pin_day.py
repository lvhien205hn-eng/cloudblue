# -*- coding: utf-8 -*-
# 26/12r1 · #71: bo trong Box KHÔNG có pin, ăn điện thẳng → Android vẫn tưởng đang xả pin (AC false, % tụt, cảnh báo pin yếu, 0 % tự tắt).
# cbguard 26.12r1 ghim BatteryService: ac 1 · status 5 · level 100 · temp 300 (keep_bat), mốc /data/adb/cbguard.bat;
# BAT=0 / bo có pin (BAT=1) → dumpsys battery reset. Kiểm bằng cách chạy THẬT cbguard.sh (sh, CBG_ONCE=1) trên cây /sys /proc giả.
#   a) bo không pin (temp -200) chưa ghim → đúng 4 lệnh set theo thứ tự + mốc + 1 dòng nhật ký
#   b) đã ghim sẵn → không set lại, giữ mốc            c) bo có pin thật (temp 310, lcdtype thật) BAT=1 → không đụng
#   d) temp 300 nhưng lcdtype=-1 (không màn hình) → ghim  e) BAT=0 + mốc → reset 1 lần, xoá mốc; không mốc → không làm gì
#   f) BAT=2 + bo có pin → vẫn ghim                    g) chưa khởi động xong → không gọi dumpsys
#   h) dumpsys không có dòng level → không set          i) không có lệnh dumpsys → vẫn chạy hết vòng (rc 0)
#   j) battery_pin_plan (hàm thuần cho real_daemon)     k) sh -n, không sót __BAT__, giữ nguyên dòng vòng 30 giây, GUARD_VER, API Python
import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "windows"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import realphone as rp

bad = []
n_ok = [0]


def ck(name, ok, more=""):
    print(("ĐẠT " if ok else "LỖI ") + name, "" if ok else more)
    if ok:
        n_ok[0] += 1
    else:
        bad.append(name)


SH = shutil.which("sh") or shutil.which("bash") or r"C:\Program Files\Git\bin\sh.exe"

DUMP_RAW = """Current Battery Service state:
  AC powered: false
  USB powered: false
  Wireless powered: false
  Max charging current: 0
  Max charging voltage: 0
  Charge counter: 1159353
  status: 3
  health: 2
  present: true
  level: 35
  scale: 100
  voltage: 4413
  temperature: -200
  technology: Li-ion
  LED Charging: false
  LED Low Battery: false
  current now: -163
"""
DUMP_PINNED = (DUMP_RAW.replace("Current Battery Service state:\n", "Current Battery Service state:\n  (UPDATES STOPPED -- use 'reset' to restart)\n")
               .replace("AC powered: false", "AC powered: true").replace("status: 3", "status: 5")
               .replace("level: 35", "level: 100").replace("temperature: -200", "temperature: 300"))
DUMP_REAL = DUMP_RAW.replace("temperature: -200", "temperature: 310").replace("level: 35", "level: 64")
SET4 = ["battery set ac 1", "battery set status 5", "battery set level 100", "battery set temp 300"]


def make_env(temp=-200, cmdline="console=ram lcdtype=8388690 androidboot.x=1", dump=DUMP_RAW, bat=1, boot="1",
             marker=False, with_dumpsys=True):
    d = tempfile.mkdtemp(prefix="cbg_bat_")

    def w(rel, val):
        f = os.path.join(d, *rel.split("/"))
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w", encoding="utf-8", newline="\n") as fp:
            fp.write(str(val) + ("" if str(val).endswith("\n") else "\n"))
        return f

    if temp is not None:
        w("sys/class/power_supply/battery/temp", temp)
    if cmdline is not None:
        w("proc/cmdline", cmdline)
    os.makedirs(os.path.join(d, "data", "adb"), exist_ok=True)
    if marker:
        w("data/adb/cbguard.bat", "")
    w("dump.txt", dump)
    w("boot_completed", boot)

    b = os.path.join(d, "bin")
    os.makedirs(b, exist_ok=True)

    def stub(name, body):
        p = os.path.join(b, name)
        with open(p, "w", encoding="utf-8", newline="\n") as fp:
            fp.write("#!/bin/sh\n" + body + "\n")
        os.chmod(p, 0o755)

    for n in ("setprop", "settings", "device_config", "pm", "stop", "start"):
        stub(n, "exit 0")
    stub("getprop", 'case "$1" in sys.boot_completed) cat "$CBG_ROOT/boot_completed" 2>/dev/null ;; esac\nexit 0')
    if with_dumpsys:
        stub("dumpsys", 'echo "$*" >> "$CBG_ROOT/dumpsys.log"\n'
                        'if [ "$1" = battery ] && [ $# -eq 1 ]; then cat "$CBG_ROOT/dump.txt"; fi\nexit 0')
    s = os.path.join(d, "cbguard.sh")
    with open(s, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(rp.guard_script(85, "SM-G965F", 60, True, bat))
    return d, s, b


def run_case(**kw):
    d, s, b = make_env(**kw)
    try:
        env = dict(os.environ, CBG_ROOT=d.replace("\\", "/"), CBG_ONCE="1",
                   PATH=b + os.pathsep + os.path.dirname(SH) + os.pathsep + os.environ.get("PATH", ""))
        r = subprocess.run([SH, s.replace("\\", "/")], env=env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)

        def rd(rel):
            f = os.path.join(d, *rel.split("/"))
            return open(f, encoding="utf-8").read() if os.path.exists(f) else None

        calls = [ln.strip() for ln in (rd("dumpsys.log") or "").splitlines() if ln.strip().startswith("battery")]
        return {"rc": r.returncode, "err": r.stderr.strip()[-300:], "calls": calls,
                "marker": os.path.exists(os.path.join(d, "data", "adb", "cbguard.bat")),
                "log": rd("data/adb/cbguard.log") or ""}
    finally:
        shutil.rmtree(d, ignore_errors=True)


print(f"cbguard {rp.GUARD_VER} · BAT_FULL={rp.BAT_FULL} · sh={SH}")

# a) bo không pin chưa ghim
a = run_case()
ck("a. Bo không pin (temp -200) chưa ghim → đúng 4 lệnh set (ac 1 → status 5 → level 100 → temp 300) + tạo mốc + ghi nhật ký",
   a["rc"] == 0 and a["calls"] == ["battery"] + SET4 and a["marker"]
   and "bo khong pin: pin bao 35% -> ghim 100% (day, cam sac)" in a["log"],
   a)
ck("a2. Nhật ký mở đầu ghi BAT=1", "BAT=1 canh=" in a["log"], a["log"][-300:])

# b) đã ghim sẵn
b_ = run_case(dump=DUMP_PINNED)
ck("b. Đã ghim sẵn (AC true · status 5 · level 100) → không set lại, tạo mốc, không ghi thêm dòng ghim",
   b_["rc"] == 0 and b_["calls"] == ["battery"] and b_["marker"] and "ghim 100%" not in b_["log"], b_)

# c) bo có pin thật, BAT=1
c = run_case(temp=310, dump=DUMP_REAL)
ck("c. Bo có pin thật (temp 310, lcdtype thật) với BAT=1 → không gọi set, không mốc", c["rc"] == 0 and c["calls"] == [] and not c["marker"], c)
c2 = run_case(temp=310, dump=DUMP_REAL, marker=True)
ck("c2. Bo có pin thật mà còn mốc cũ → reset 1 lần, xoá mốc", c2["calls"] == ["battery reset"] and not c2["marker"], c2)

# d) không màn hình (lcdtype=-1) dù temp 300
d_ = run_case(temp=300, cmdline="console=ram lcdtype=-1 androidboot.x=1", dump=DUMP_REAL)
ck("d. temp 300 nhưng lcdtype=-1 (bo không màn hình / không pin) → vẫn ghim", d_["calls"] == ["battery"] + SET4 and d_["marker"], d_)
d2 = run_case(temp=300, cmdline="console=ram lcdtype=0 androidboot.x=1", dump=DUMP_REAL)
ck("d2. lcdtype=0 → ghim", d2["calls"] == ["battery"] + SET4, d2)

# e) BAT=0
e1 = run_case(bat=0, marker=True)
ck("e. BAT=0 + mốc → dumpsys battery reset đúng 1 lần, xoá mốc, ghi nhật ký", e1["calls"] == ["battery reset"] and not e1["marker"] and "tra ve so that" in e1["log"], e1)
e2 = run_case(bat=0)
ck("e2. BAT=0 không mốc → không gọi dumpsys battery", e2["calls"] == [] and not e2["marker"], e2)

# f) BAT=2 ghim mọi máy
f = run_case(bat=2, temp=310, dump=DUMP_REAL)
ck("f. BAT=2 + bo có pin thật → vẫn ghim 100%", f["calls"] == ["battery"] + SET4 and f["marker"] and "pin bao 64%" in f["log"], f)

# g) chưa khởi động xong
g = run_case(boot="0")
ck("g. sys.boot_completed chưa = 1 → không gọi dumpsys battery", g["rc"] == 0 and g["calls"] == [] and not g["marker"], g)

# h) không có dòng level
h = run_case(dump="Current Battery Service state:\n  AC powered: false\n  status: 3\n  temperature: -200\n")
ck("h. dumpsys không có dòng level → không set", h["calls"] == ["battery"] and not h["marker"], h)

# i) không có dumpsys
i = run_case(with_dumpsys=False)
ck("i. Không có lệnh dumpsys → keep_bat bỏ qua, vòng vẫn chạy hết (rc 0)", i["rc"] == 0 and not i["marker"] and "chay ban " in i["log"], i)

# j) battery_pin_plan
P = rp.battery_pin_plan
p1 = P(DUMP_RAW)
ck("j1. plan: dump Samsung bo không pin → cần ghim, mức 35", p1 == {"level": 35, "nobat": True, "pinned": False, "cmd": rp.BAT_PIN_CMD}, p1)
p2 = P(DUMP_RAW.replace("\n", "\r\n"))
ck("j2. plan: chịu được \\r\\n (adb Windows)", p2 == p1, p2)
p3 = P(DUMP_PINNED)
ck("j3. plan: đã ghim → pinned, không lệnh", p3["pinned"] and p3["level"] == 100 and p3["cmd"] == "", p3)
p4 = P(DUMP_REAL)
ck("j4. plan: bo có pin thật → không ghim", p4 == {"level": 64, "nobat": False, "pinned": False, "cmd": ""}, p4)
p5 = P(DUMP_REAL, True)
ck("j5. plan: nobat_hint=True → ghim dù nhiệt độ thật", p5["nobat"] and p5["cmd"] == rp.BAT_PIN_CMD, p5)
p6, p7 = P(""), P(None)
ck("j6. plan: rỗng / None → không lỗi, không lệnh", p6 == p7 == {"level": None, "nobat": False, "pinned": False, "cmd": ""}, (p6, p7))
p8 = P(DUMP_PINNED.replace("temperature: 300", "temperature: -200").replace("level: 100", "level: 99"))
ck("j7. plan: AC true nhưng level 99 → chưa ghim đủ → ghim lại", not p8["pinned"] and p8["cmd"] == rp.BAT_PIN_CMD, p8)
ck("j8. BAT_PIN_CMD đúng thứ tự 4 lệnh", rp.BAT_PIN_CMD == "dumpsys battery set ac 1; dumpsys battery set status 5; dumpsys battery set level 100; dumpsys battery set temp 300")

# k) tĩnh + API Python
body = rp.guard_script(85, "SM-G965F", 60)
syn = subprocess.run([SH, "-n"], input=body, capture_output=True, text=True)
ck("k1. sh -n cbguard.sh OK", syn.returncode == 0, syn.stderr)
ck("k2. Không sót __BAT__ / __PG__, có BAT= và keep_bat trong vòng 30 giây (dòng cũ giữ nguyên)",
   "__BAT__" not in body and "__PG__" not in body and re.search(r"^BAT=1$", body, re.M)
   and "    cap; keep_adb; keep_lan_adb; usb_fix; keep_net\n    keep_bat\n" in body)
ck("k3. GUARD_VER = 01.01r3, BAT_FULL mặc định 1", rp.GUARD_VER in ("01.01r3", "01.01r4", "02.01r1") and rp.BAT_FULL == 1)
ck("k4. guard_script kẹp bat_full: None→BAT_FULL · True→1 · False→0 · 9→2 · -3→0 · 'x'→1",
   all(re.search(rf"^BAT={v}$", rp.guard_script(85, "", bat_full=a_), re.M) for a_, v in ((None, 1), (True, 1), (False, 0), (9, 2), (-3, 0), ("x", 1))))
ck("k5. Không đụng eff_pct / cold_cap / sd(): chuỗi gốc còn nguyên",
   'case "$1" in\n    0*thermal*|0*battery*) ;;' in body and "cold_cap() {" in body and "[ $((n % 10)) -eq 0 ] && cold_cap" in body)

st1 = rp.parse_guard_status(f"GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=1\nBAT=2\nGUARD_ST\n")
st0 = rp.parse_guard_status(f"GUARD_OK\ncbguard 23.12r1\nPCT=85\nNBP=60\nPG=1\nGUARD_ST\n")
ck("k6. parse_guard_status đọc BAT (bản cũ không có dòng → không có khoá bat)", st1.get("bat") == 2 and "bat" not in st0, (st1, st0))


def _up_chunk(up, cmd):
    m = re.search(r"printf %s ([A-Za-z0-9+/=]+) (>>|>) (\S+) && echo UP_OK", cmd)
    if m:
        up[m.group(3)] = (up.get(m.group(3), "") if m.group(2) == ">>" else "") + m.group(1)


def _snap_body(up, bodies, cmd):
    m = re.search(r"\{ cat (\S+); rm -f \S+; \} \| base64 -d", cmd)
    if m and m.group(1) in up:
        bodies[cmd] = base64.b64decode(up.pop(m.group(1))).decode("utf-8")


def sim_install(cur_bat, want_bat):
    cmds, up, bodies = [], {}, {}
    written = [False]

    def sh(cmd, timeout=30):
        cmds.append(cmd)
        if "su -c id" in cmd:
            return 0, "uid=0(root)"
        if "GUARD_ST" in cmd:
            bv = want_bat if written[0] else cur_bat
            return 0, f"GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=1\nBAT={bv}\nGUARD_ST\n"
        if "UP_OK" in cmd:
            _up_chunk(up, cmd)
            return 0, "UP_OK\n"
        if "GW_OK" in cmd:
            written[0] = True
            _snap_body(up, bodies, cmd)
            return 0, "GW_OK\n"
        return 0, ""

    dev = rp.Dev(sh, model="SM-G965F", log=lambda *a: None)
    dev._root = True
    ok = dev.install_guard(85, "SM-G965F", 60, True, want_bat)
    return ok, written[0], cmds, bodies


ok1, wr1, c1, _ = sim_install(1, 1)
ok2, wr2, c2, bodies2 = sim_install(1, 0)
body2 = ""
for c_ in c2:
    m = re.search(r"echo ([A-Za-z0-9+/=]+) \| base64 -d > " + re.escape(rp.GUARD_DEV), c_)
    if m and not body2:
        body2 = base64.b64decode(m.group(1)).decode("utf-8")
    elif not body2 and c_ in bodies2 and re.search(r"\{ cat (\S+); rm -f \S+; \} \| base64 -d > " + re.escape(rp.GUARD_DEV), c_):
        body2 = bodies2[c_]
ck("k7. install_guard bỏ qua khi BAT khớp, cài lại khi BAT đổi (script mới có BAT=0)",
   ok1 and not wr1 and ok2 and wr2 and re.search(r"^BAT=0$", body2, re.M) is not None, (ok1, wr1, ok2, wr2))
ck("k8. guard_status đọc thêm dòng ^BAT=", any('grep -m1 \\"^BAT=\\"' in c_ or 'grep -m1 "^BAT="' in c_ for c_ in c1), [c_[:200] for c_ in c1 if "GUARD_ST" in c_][:1])

rm_cmds, rm_up, rm_bodies = [], {}, {}


def sh_rm(cmd, timeout=30):
    rm_cmds.append(cmd)
    if "su -c id" in cmd:
        return 0, "uid=0(root)"
    if "UP_OK" in cmd:
        _up_chunk(rm_up, cmd)
        return 0, "UP_OK\n"
    if "GR_OK" in cmd:
        _snap_body(rm_up, rm_bodies, cmd)
        return 0, "GR_OK"
    return 0, ""


dv = rp.Dev(sh_rm, model="SM-G965F", log=lambda *a: None)
dv._root = True
ok_rm = dv.remove_guard()
rm_line = next((c_ for c_ in rm_cmds if "GR_OK" in c_), "")
m = re.search(r"echo ([A-Za-z0-9+/=]+) \| base64 -d", rm_line)
rm_body = base64.b64decode(m.group(1)).decode("utf-8") if m else rm_bodies.get(rm_line, "")
ck("k9. remove_guard: vòng CBG_ONCE chạy BAT=0 (trả số pin thật), reset khi còn mốc, xoá mốc cbguard.bat",
   ok_rm and re.search(r"^BAT=0$", rm_body, re.M) is not None and re.search(r"^PCT=100$", rm_body, re.M) is not None
   and f"[ -f {rp.GUARD_BAT} ] && dumpsys battery reset" in rm_line and f" {rp.GUARD_BAT} " in rm_line, rm_line[:200])

src = open(os.path.join(R, "windows", "realphone.py"), "rb").read()
ck("k10. realphone.py giữ CRLF (không có LF trần) + cb-gen ≥ 2026122601",
   src.count(b"\n") == src.count(b"\r\n") and int(re.search(rb"# cb-gen: (\d+)", src).group(1)) >= 2026122601)

print(f"\nKẾT QUẢ test_2612r1_pin_day: {n_ok[0]}/{n_ok[0] + len(bad)} ĐẠT ({len(bad)} LỖI)")
sys.exit(1 if bad else 0)
