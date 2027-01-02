# -*- coding: utf-8 -*-
# 21/12r9 · #52 #53: bo trong Box không có pin (battery/temp <= -100) → trần mặc định NOBAT_PCT (60%),
# tự học hạ 5% (tối thiểu 45%) khi sụt áp SP* và hồi 5% sau 3 ngày ổn định; giữ trần CPU liên tục 0,5s không nâng lên.
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "windows"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import realphone as rp

bad = []


def ck(name, ok, more=""):
    print(("ĐẠT " if ok else "LỖI ") + name, more)
    if not ok:
        bad.append(name)


SH = shutil.which("sh") or shutil.which("bash") or r"C:\Program Files\Git\bin\sh.exe"

P0_AVAIL = "1794000 1690000 1586000 1456000 1248000 1053000 949000 832000 715000 598000"
P4_AVAIL = "2704000 2314000 2106000 1924000 1794000 1690000 1586000 1469000 1261000 1170000 962000"
GPU_AVAIL = "572 546 455 338 299 260"


def make_env(
    temp=-200,
    reason="SPON",
    boot_id="boot-aaa-111",
    nb_content=None,
    pct=85,
    nobat_pct=60,
    fake_now=None,
    p0_cur=1794000,
    p4_cur=2704000,
    gpu_cur=572,
    cmdline=None,
):
    """Dựng cây /sys + /proc + /data/adb giả để chạy THẬT cbguard.sh bằng sh (CBG_ONCE=1)."""
    d = tempfile.mkdtemp(prefix="cbg_nb_")

    def w(rel, val):
        f = os.path.join(d, *rel.split("/"))
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w", encoding="utf-8", newline="\n") as fp:
            fp.write(str(val) + "\n")
        return f

    w("sys/devices/system/cpu/cpufreq/policy0/cpuinfo_max_freq", 1794000)
    w("sys/devices/system/cpu/cpufreq/policy0/scaling_available_frequencies", P0_AVAIL)
    w("sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq", p0_cur)
    w("sys/devices/system/cpu/cpufreq/policy4/cpuinfo_max_freq", 2704000)
    w("sys/devices/system/cpu/cpufreq/policy4/scaling_available_frequencies", P4_AVAIL)
    w("sys/devices/system/cpu/cpufreq/policy4/scaling_max_freq", p4_cur)
    w("sys/kernel/gpu/gpu_available_frequencies", GPU_AVAIL)
    w("sys/kernel/gpu/gpu_max_clock", gpu_cur)
    if temp is not None:
        w("sys/class/power_supply/battery/temp", temp)
    if reason is not None:
        w("proc/reset_reason", reason)
    if cmdline is not None:
        w("proc/cmdline", cmdline)
    if boot_id is not None:
        w("proc/sys/kernel/random/boot_id", boot_id)

    os.makedirs(os.path.join(d, "data", "adb"), exist_ok=True)
    if nb_content is not None:
        w("data/adb/cbguard.nb", nb_content)

    b = os.path.join(d, "bin")
    os.makedirs(b, exist_ok=True)
    for n in ("getprop", "setprop", "settings", "device_config", "pm", "stop", "start"):
        p = os.path.join(b, n)
        with open(p, "w", encoding="utf-8", newline="\n") as fp:
            fp.write("#!/bin/sh\nexit 0\n")
        os.chmod(p, 0o755)

    s = os.path.join(d, "cbguard.sh")
    with open(s, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(rp.guard_script(pct, "SM-G965F", nobat_pct))
    return d, s, b, fake_now


def run_once(d, s, b, fake_now=None):
    env = dict(
        os.environ,
        CBG_ROOT=d.replace("\\", "/"),
        CBG_ONCE="1",
        PATH=b + os.pathsep + os.path.dirname(SH) + os.pathsep + os.environ.get("PATH", ""),
    )
    t0 = int(time.time())
    if fake_now is not None:
        cmd = [
            SH,
            "-c",
            f'date() {{ [ "$1" = "+%s" ] && echo {int(fake_now)} || echo "21/12 21:55:00"; }}; . "$1"',
            "_",
            s.replace("\\", "/"),
        ]
    else:
        cmd = [SH, s.replace("\\", "/")]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=50, stdin=subprocess.DEVNULL)
    t1 = int(time.time())

    def rd(rel):
        f = os.path.join(d, *rel.split("/"))
        return open(f, encoding="utf-8").read().strip() if os.path.exists(f) else None

    return {
        "rc": r.returncode,
        "err": r.stderr.strip(),
        "t0": t0,
        "t1": t1,
        "p0": rd("sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq"),
        "p4": rd("sys/devices/system/cpu/cpufreq/policy4/scaling_max_freq"),
        "gpu": rd("sys/kernel/gpu/gpu_max_clock"),
        "nb": rd("data/adb/cbguard.nb"),
        "log": rd("data/adb/cbguard.log") or "",
    }


def ts_recent(val, res):
    return val.isdigit() and (res["t0"] - 2) <= int(val) <= (res["t1"] + 2)


def run_case(**kw):
    d, s, b, fn = make_env(**kw)
    try:
        return run_once(d, s, b, fn)
    finally:
        shutil.rmtree(d, ignore_errors=True)


NOW = int(time.time())

# 1. pin 310 → trần CPU/GPU theo 85 %, không có tệp nb
r1 = run_case(temp=310, reason="SPON", boot_id="boot-bat-1", pct=85, nobat_pct=60)
ck(
    "1. pin 310 → trần 85%, không tạo cbguard.nb",
    r1["rc"] == 0 and r1["p0"] == "1456000" and r1["p4"] == "2106000" and r1["gpu"] == "455" and r1["nb"] is None,
    f"got={r1['p0']},{r1['p4']},{r1['gpu']},nb={r1['nb']}",
)

# 2. pin -200, chưa có nb, reason SPON → trần theo 60 %, nb ghi "60 <boot> <ts> 0"
r2 = run_case(temp=-200, reason="SPON", boot_id="boot-init-1", nb_content=None, pct=85, nobat_pct=60)
nb2 = (r2["nb"] or "").split()
ck(
    "2. pin -200 chưa có nb + SPON → trần 60%, nb='60 <boot> <ts> 0'",
    r2["rc"] == 0
    and r2["p0"] == "1053000"
    and r2["p4"] == "1586000"
    and r2["gpu"] == "338"
    and len(nb2) == 4
    and nb2[0] == "60"
    and nb2[1] == "boot-init-1"
    and ts_recent(nb2[2], r2)
    and nb2[3] == "0"
    and "NBP=60" in r2["log"]
    and "E=60" in r2["log"],
    f"got={r2['p0']},{r2['p4']},{r2['gpu']},nb={r2['nb']}",
)

# 3. nb có boot cũ + SPON → 55, n=1; chạy lần nữa cùng boot → vẫn 55, n=1
d3, s3, b3, fn3 = make_env(
    temp=-200,
    reason="SPON",
    boot_id="boot-new-2",
    nb_content=f"60 boot-old-1 {NOW - 1000} 0",
    pct=85,
    nobat_pct=60,
)
try:
    r3a = run_once(d3, s3, b3, fn3)
    r3b = run_once(d3, s3, b3, fn3)
finally:
    shutil.rmtree(d3, ignore_errors=True)
nb3a = (r3a["nb"] or "").split()
nb3b = (r3b["nb"] or "").split()
ck(
    "3. nb boot cũ + SPON → 55 (n=1), chạy lại cùng boot giữ nguyên",
    r3a["rc"] == 0
    and r3a["p0"] == "949000"
    and r3a["p4"] == "1469000"
    and r3a["gpu"] == "299"
    and len(nb3a) == 4
    and nb3a[0] == "55"
    and nb3a[1] == "boot-new-2"
    and ts_recent(nb3a[2], r3a)
    and nb3a[3] == "1"
    and "bo khong pin SUT AP (SPON) -> tran CPU/GPU con 55%" in r3a["log"]
    and r3b["rc"] == 0
    and nb3b == nb3a,
    f"r3a={r3a['nb']}, r3b={r3b['nb']}",
)

# 4. nb p=45 + SPON → vẫn 45
r4 = run_case(
    temp=-200,
    reason="SPON",
    boot_id="boot-low-2",
    nb_content=f"45 boot-low-1 {NOW - 1000} 3",
    pct=85,
    nobat_pct=60,
)
nb4 = (r4["nb"] or "").split()
ck(
    "4. nb p=45 + SPON → giữ sàn 45%",
    r4["rc"] == 0
    and r4["p0"] == "715000"
    and r4["p4"] == "1170000"
    and r4["gpu"] == "260"
    and len(nb4) == 4
    and nb4[0] == "45"
    and nb4[1] == "boot-low-2"
    and ts_recent(nb4[2], r4)
    and nb4[3] == "4",
    f"got={r4['p0']},{r4['p4']},{r4['gpu']},nb={r4['nb']}",
)

# 5. NPON boot mới → p giữ nguyên, boot cập nhật
r5 = run_case(
    temp=-200,
    reason="NPON",
    boot_id="boot-npon-2",
    nb_content=f"55 boot-npon-1 {NOW - 3600} 1",
    pct=85,
    nobat_pct=60,
)
ck(
    "5. NPON boot mới → p giữ 55%, boot cập nhật, n giữ 1",
    r5["rc"] == 0 and (r5["nb"] or "").split() == ["55", "boot-npon-2", str(NOW - 3600), "1"],
    f"nb={r5['nb']}",
)

# 6. p=55, ts 4 ngày trước → hồi lên 60
r6 = run_case(
    temp=-200,
    reason="NPON",
    boot_id="boot-rec-1",
    nb_content=f"55 boot-rec-1 {NOW - 4 * 86400} 1",
    pct=85,
    nobat_pct=60,
)
nb6 = (r6["nb"] or "").split()
ck(
    "6. p=55, ts 4 ngày trước → hồi lên 60%",
    r6["rc"] == 0
    and r6["p0"] == "1053000"
    and r6["gpu"] == "338"
    and len(nb6) == 4
    and nb6[0] == "60"
    and nb6[1] == "boot-rec-1"
    and ts_recent(nb6[2], r6)
    and nb6[3] == "1",
    f"nb={r6['nb']}",
)

# 7. ts 1 ngày trước → vẫn 55
r7 = run_case(
    temp=-200,
    reason="NPON",
    boot_id="boot-wait-1",
    nb_content=f"55 boot-wait-1 {NOW - 86400} 1",
    pct=85,
    nobat_pct=60,
)
ck(
    "7. ts 1 ngày trước → chưa hồi, vẫn 55%",
    r7["rc"] == 0 and (r7["nb"] or "").split() == ["55", "boot-wait-1", str(NOW - 86400), "1"],
    f"nb={r7['nb']}",
)

# 7b. Đồng hồ chưa đúng (now < 1767225600) → không hồi, không ghi ts mới; ts cũ < 1767225600 khi now đúng → đặt lại ts, không hồi
r7_badclk = run_case(
    temp=-200,
    reason="NPON",
    boot_id="boot-clk-1",
    nb_content="55 boot-clk-1 1700000000 1",
    pct=85,
    nobat_pct=60,
    fake_now=1700400000,
)
r7_fixts = run_case(
    temp=-200,
    reason="NPON",
    boot_id="boot-clk-1",
    nb_content="55 boot-clk-1 1700000000 1",
    pct=85,
    nobat_pct=60,
)
nb7_fix = (r7_fixts["nb"] or "").split()
ck(
    "7b. đồng hồ sai không hồi / ts cũ reset về now không hồi",
    (r7_badclk["nb"] or "").split() == ["55", "boot-clk-1", "1700000000", "1"]
    and len(nb7_fix) == 4
    and nb7_fix[0] == "55"
    and nb7_fix[1] == "boot-clk-1"
    and ts_recent(nb7_fix[2], r7_fixts)
    and nb7_fix[3] == "1",
    f"badclk={r7_badclk['nb']}, fixts={r7_fixts['nb']}",
)

# 8. nb hỏng chữ lung tung → coi như mới
r8 = run_case(
    temp=-200,
    reason="SPON",
    boot_id="boot-corrupt-1",
    nb_content="abc xyz ??? !!!",
    pct=85,
    nobat_pct=60,
)
nb8 = (r8["nb"] or "").split()
ck(
    "8. nb hỏng chữ lung tung → coi như mới (60, n=0)",
    r8["rc"] == 0
    and len(nb8) == 4
    and nb8[0] == "60"
    and nb8[1] == "boot-corrupt-1"
    and ts_recent(nb8[2], r8)
    and nb8[3] == "0",
    f"nb={r8['nb']}",
)

# 9. PCT web 50 thấp hơn NBP 60 → dùng 50
r9 = run_case(
    temp=-200,
    reason="NPON",
    boot_id="boot-pct50",
    nb_content=f"60 boot-pct50 {NOW - 100} 0",
    pct=50,
    nobat_pct=60,
)
ck(
    "9. PCT web 50 < NBP 60 → dùng trần 50%",
    r9["rc"] == 0 and r9["p0"] == "832000" and r9["p4"] == "1261000" and r9["gpu"] == "260",
    f"got={r9['p0']},{r9['p4']},{r9['gpu']}",
)

# 9b. Admin hạ NBP (nb đang 70, NBP=60) → kẹp về 60
r9b = run_case(
    temp=-200,
    reason="NPON",
    boot_id="boot-admin-1",
    nb_content=f"70 boot-admin-1 {NOW - 100} 0",
    pct=85,
    nobat_pct=60,
)
ck(
    "9b. admin hạ NBP (p=70 > NBP=60) → kẹp về 60%",
    r9b["rc"] == 0 and (r9b["nb"] or "").split() == ["60", "boot-admin-1", str(NOW - 100), "0"],
    f"nb={r9b['nb']}",
)

# 10. giá trị scaling_max_freq đang thấp hơn trần không bị vòng giữ 0,5 giây nâng lên (kiểm tĩnh + tách đoạn chạy thử)
scr = rp.guard_script(85, "SM-G965F", 60)
cpu_loop_lines = [ln.strip() for ln in scr.splitlines() if "for x in $CP;" in ln]
d10 = tempfile.mkdtemp(prefix="cbg_cpu05_")
try:
    f_low = os.path.join(d10, "p0_max").replace("\\", "/")
    f_high = os.path.join(d10, "p4_max").replace("\\", "/")
    with open(f_low, "w", newline="\n") as fp:
        fp.write("715000\n")
    with open(f_high, "w", newline="\n") as fp:
        fp.write("2704000\n")
    snippet = f'CP="{f_low}=1053000 {f_high}=1586000"\n' + (cpu_loop_lines[0] if cpu_loop_lines else "exit 1") + "\n"
    r10 = subprocess.run([SH, "-c", snippet], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
    v_low = open(f_low).read().strip()
    v_high = open(f_high).read().strip()
finally:
    shutil.rmtree(d10, ignore_errors=True)
ck(
    "10. vòng giữ CPU 0,5s: không nâng khi thấp hơn trần, hạ khi vượt trần, không tạo tiến trình con",
    len(cpu_loop_lines) == 1
    and "${x%%=*}" in cpu_loop_lines[0]
    and "${x#*=}" in cpu_loop_lines[0]
    and "$(" not in cpu_loop_lines[0]
    and r10.returncode == 0
    and v_low == "715000"
    and v_high == "1586000",
    f"low={v_low}, high={v_high}",
)

# 11. parse_guard_status có nb; install_guard bằng Dev với sh giả: nb khác thì cài lại, giống hết thì không
st1 = rp.parse_guard_status(f"GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nGUARD_ST\n")
st2 = rp.parse_guard_status(f"GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nGUARD_ST\n")


def test_install_guard(cur_nb, want_nb):
    calls = []
    written = [False]

    def fake_sh(cmd, timeout=30):
        calls.append(cmd)
        if "id -u" in cmd or "su -c id" in cmd:
            return 0, "uid=0(root)"
        if "GUARD_ST" in cmd:
            nb_val = want_nb if written[0] else cur_nb
            return 0, f"GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP={nb_val}\nPG=1\nGUARD_ST\n"
        if "UP_OK" in cmd:
            return 0, "UP_OK\n"
        if "GW_OK" in cmd:
            written[0] = True
            return 0, "GW_OK\n"
        if "OEM_END" in cmd or "ro.boot.oem" in cmd or "sys.oem_unlock_allowed" in cmd:
            return 0, ""
        return 0, ""

    old_nb = rp.NOBAT_PCT
    try:
        rp.NOBAT_PCT = want_nb
        dev = rp.Dev(fake_sh, model="SM-G965F")
        dev._root = True
        ok = dev.install_guard(85, "SM-G965F")
        return ok, written[0]
    finally:
        rp.NOBAT_PCT = old_nb


ok_same, wr_same = test_install_guard(60, 60)
ok_diff, wr_diff = test_install_guard(55, 60)
ck(
    "11. parse_guard_status có nb + install_guard cài lại khi nb khác, bỏ qua khi khớp",
    st1["alive"] is True and st1["ver"] == rp.GUARD_VER and st1["pct"] == 85 and st1["nb"] == 60
    and st2["nb"] == 0
    and ok_same and not wr_same
    and ok_diff and wr_diff,
    f"st1={st1}, same={wr_same}, diff={wr_diff}",
)

# 12. parse_power_state các trường hợp (bo không pin SP, máy có pin, rỗng) + Dev.power_state()
ps_nobat_sp = rp.parse_power_state(
    "BT=-200\nRR=SPON\nNB=55 boot-x 1797000000 2\nPCT=85\nPW_END\n"
)
ps_nobat_pct50 = rp.parse_power_state(
    "BT=-200\nRR=NPON\nNB=60 boot-x 1797000000 0\nPCT=PCT=50\nPW_END\n"
)
ps_bat = rp.parse_power_state("BT=310\nRR=NPON\nNB=\nPCT=85\nPW_END\n")
ps_empty = rp.parse_power_state("")
ps_none = rp.parse_power_state(None)
ps_long = rp.parse_power_state("BT=-150\nRR=" + "SP" + "X" * 60 + "\nNB=\nPCT=85\nPW_END\n")
dev_pw = rp.Dev(lambda cmd, timeout=30: (0, "BT=-200\nRR=SPON\nNB=55 b1 1797000000 1\nPCT=85\nPW_END\n"))
dev_pw_noroot = rp.Dev(lambda cmd, timeout=30: (1, "su: not found"))
ck(
    "12. parse_power_state (bo không pin SP, máy có pin, rỗng, Dev.power_state)",
    ps_nobat_sp == {"read": True, "nobat": True, "temp": -200, "reason": "SPON", "sp": True, "pct": 55, "n": 2}
    and ps_nobat_pct50 == {"read": True, "nobat": True, "temp": -200, "reason": "NPON", "sp": False, "pct": 50, "n": 0}
    and ps_bat == {"read": True, "nobat": False, "temp": 310, "reason": "NPON", "sp": False, "pct": 85, "n": 0}
    and ps_empty == {"read": False, "nobat": False, "temp": None, "reason": "", "sp": False, "pct": 0, "n": 0}
    and ps_none["read"] is False
    and len(ps_long["reason"]) == 40 and ps_long["sp"] is True
    and dev_pw.power_state()["pct"] == 55
    and dev_pw_noroot.power_state()["read"] is False,
    f"sp={ps_nobat_sp}, bat={ps_bat}, empty={ps_empty}",
)

# 13. sh -n script không lỗi cú pháp, không còn chuỗi __ nào chưa thay
d13 = tempfile.mkdtemp(prefix="cbg_syn_")
try:
    s13 = os.path.join(d13, "cbguard.sh")
    with open(s13, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(scr)
    r13 = subprocess.run([SH, "-n", s13.replace("\\", "/")], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
finally:
    shutil.rmtree(d13, ignore_errors=True)
ck(
    "13. sh -n cbguard.sh không lỗi cú pháp, không còn chuỗi __ chưa thay",
    r13.returncode == 0
    and "__" not in scr
    and re.search(r"^PCT=85$", scr, re.M) is not None
    and re.search(r"^NBP=60$", scr, re.M) is not None
    and rp.GUARD_VER in ("21.12r10", "23.12r1", "26.12r1", "01.01r1", "01.01r2", "01.01r3", "01.01r4", "02.01r1"),
    f"rc={r13.returncode}, err={r13.stderr.strip()}",
)

# 14. 21/12r10: bo trong Box báo pin 30 độ NHƯ THẬT → nhận bằng "không có màn hình" (lcdtype=-1/0 trong /proc/cmdline); máy có màn hình thật giữ PCT
CL = "console=ram loglevel=4 androidboot.debug_level=0x4f4c {} androidboot.lcdtype=5 ess_setup=0x92200000"
r14a = run_case(temp=300, reason="NPON", boot_id="b14", pct=85, nobat_pct=60, cmdline=CL.format("lcdtype=-1"))
r14b = run_case(temp=300, reason="NPON", boot_id="b14", pct=85, nobat_pct=60, cmdline=CL.format("lcdtype=8388690"))
r14c = run_case(temp=310, reason="NPON", boot_id="b14", pct=85, nobat_pct=60, cmdline="console=ram loglevel=4")
r14d = run_case(temp=300, reason="NPON", boot_id="b14", pct=85, nobat_pct=60, cmdline="a=1 lcdtype=0")
ck(
    "14a. pin 30 độ + lcdtype=-1 / 0 → vẫn trần 60%",
    r14a["p0"] == r14d["p0"] == "1053000" and r14a["p4"] == "1586000" and r14a["gpu"] == "338" and (r14a["nb"] or "").startswith("60 b14 "),
    f"a={r14a['p0']},{r14a['nb']} d={r14d['p0']}",
)
ck(
    "14b. máy có màn hình (lcdtype=8388690) hoặc cmdline không ghi lcdtype + pin thật → giữ 85%, không tạo nb",
    r14b["p0"] == r14c["p0"] == "1456000" and r14b["nb"] is None and r14c["nb"] is None,
    f"b={r14b['p0']},{r14b['nb']} c={r14c['p0']},{r14c['nb']}",
)
ps = lambda lcd: rp.parse_power_state(f"BT=300\nLCD={lcd}\nRR=NPON\nNB=60 b 1797000000 0\nPCT=85\nPW_END\n")
ck(
    "14c. parse_power_state: LCD=lcdtype=-1/0/0x0 → nobat, máy có màn hình → không",
    all(ps(x)["nobat"] and ps(x)["pct"] == 60 for x in ("lcdtype=-1", "lcdtype=0", "lcdtype=0x0"))
    and not any(ps(x)["nobat"] for x in ("lcdtype=8388690", "", "lcdtype=5")),
)

print("Tổng kết 21/12r9:", "ĐẠT HẾT" if not bad else f"{len(bad)} LỖI")
sys.exit(1 if bad else 0)
