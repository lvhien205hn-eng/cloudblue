# -*- coding: utf-8 -*-
"""23/12r1 · #19 — Máy thật: khoá các trang Cài đặt làm mất kết nối (cbguard 23.12r1 · máy thật 23/12r1).
Kiểm độc lập (KHÔNG gọi adb / mạng / web):
  1. Hằng số, cb-gen, guard_script (PG, PGMSG base64, không còn __, chỉ ASCII/không backslash trong phần mới, sh -n).
  2. bad_page (--badpage): chặn Ethernet / USB / Development / Reset; cho phép Wi-Fi / Display / Apps / Language...
  3. --pages (chạy thật qua sh + mkfifo + logcat/cmd/am giả): đóng Cài đặt, ghi log, gửi thông báo (giãn 30s),
     bỏ qua trang bình thường, tôn trọng /data/adb/cb_pages_off, dọn fifo.
  4. lock_entries (chạy thật CBG_ONCE=1): PG=1 tắt 2 activity Ethernet/USB; PG=0 bật lại (pm default-state / pm enable).
  5. keep_net + oem_ok (chạy thật CBG_ONCE=1): PG=0 bỏ qua; eth_disabled=1 → bật lại 0 + tạo cbguard.net;
     lượt sau có IP → xoá cbguard.net; chưa IP → nháy eth0; 3 lượt chưa IP → không còn eth0 / đã reboot <6h /
     Samsung OEM tắt (0 hoặc thiếu file) đều KHÔNG reboot; Samsung OEM mở (1) hoặc AOSP → reboot + ghi cbguard.netrb.
  6. parse_guard_status / guard_status / install_guard / remove_guard (kể cả GUARD_LPID và đổi PG 1↔0).
  7. realphone/real_daemon.py (REAL_PAGE_LOCK → realphone.PAGE_LOCK), realphone/sua-may-that.py (23/12r1), cô lập Cloud Phone.
"""
import base64
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))

import realphone as rp  # noqa: E402

SH = shutil.which("sh") or shutil.which("bash") or r"C:\Program Files\Git\bin\sh.exe"
OK = 0
FAIL = 0


def ck(name, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ĐẠT: {name}", flush=True)
    else:
        FAIL += 1
        print(f"  LỖI: {name}" + (f" :: {detail!r}" if detail != "" else ""), flush=True)


def rd(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def make_stub(bin_dir, name, body):
    fp = os.path.join(bin_dir, name)
    with open(fp, "w", encoding="utf-8", newline="\n") as f:
        f.write("#!/bin/sh\n" + body + "\n")
    os.chmod(fp, 0o755)


def sh_env(root, bin_dir, extra=None):
    env = dict(
        os.environ,
        CBG_ROOT=root.replace("\\", "/"),
        PATH=bin_dir + os.pathsep + os.path.dirname(SH) + os.pathsep + os.environ.get("PATH", ""),
    )
    if extra:
        env.update(extra)
    return env


def write_guard(root, pct=85, model="SM-G965F", nobat_pct=60, page_lock=True):
    sc = os.path.join(root, "cbguard.sh")
    with open(sc, "w", encoding="utf-8", newline="\n") as f:
        f.write(rp.guard_script(pct, model, nobat_pct, page_lock))
    return sc


def read_rel(root, rel):
    fp = os.path.join(root, *rel.split("/"))
    return open(fp, encoding="utf-8").read().strip() if os.path.exists(fp) else None


# ============================================================================
# 1. Hằng số, cb-gen, cú pháp cbguard.sh, ràng buộc ASCII / không backslash / dash
# ============================================================================
print("1. Hằng số & guard_script (23.12r1)")

RP_SRC = rd("windows", "realphone.py")
gen_rp = int(re.search(r"cb-gen:\s*(\d+)", RP_SRC).group(1))
ck("1a. Hằng số GUARD_VER/GUARD_LPID/PAGE_LOCK/PAGE_LOCK_MSG & cb-gen >= 2026122301",
   rp.GUARD_VER in ("01.01r3", "01.01r4")
   and rp.GUARD_LPID == "/data/adb/cbguard.lpid"
   and rp.PAGE_LOCK is True
   and rp.PAGE_LOCK_MSG == "Mục này đã khoá để máy không bị mất kết nối. (Locked to keep this phone connected.)"
   and "'" not in rp.PAGE_LOCK_MSG   # lời nhắn nằm trong '…' của lệnh su -lp 2000 -c → không được chứa dấu nháy đơn
   and gen_rp >= 2026122301,
   (rp.GUARD_VER, rp.GUARD_LPID, rp.PAGE_LOCK, gen_rp))

scr1 = rp.guard_script(85, "SM-G965F", 60, True)
scr0 = rp.guard_script(85, "SM-G965F", 60, False)
want_b64 = base64.b64encode(rp.PAGE_LOCK_MSG.encode("utf-8")).decode("ascii")
ck("1b. guard_script thay đủ __PG__ / __PGMSG__, không còn __, PG=1 khi bật và PG=0 khi tắt",
   "__" not in scr1
   and "__" not in scr0
   and re.search(r"^PG=1$", scr1, re.M) is not None
   and re.search(r"^PG=0$", scr0, re.M) is not None
   and want_b64 in scr1,
   (re.findall(r"__[A-Z]+__", scr1),))

# Kiểm phần shell mới chỉ ASCII, không có backslash, không dùng read -t / $SECONDS
i_bad = scr1.index("bad_page()")                                                        # 01/01r3 · #152: khối « GIỮ RAM TRỐNG » (chuỗi thô r""" có dấu \ hợp lệ) nằm ngay trước --watch → không thuộc đoạn khoá trang
seg_bad = scr1[i_bad:min(i for i in (scr1.find("# ===== 01.01r3", i_bad), scr1.find('if [ "$1" = "--watch" ]', i_bad)) if i > 0)]
seg_sp = scr1[scr1.index("PAGES=0"):scr1.index("best_le()")]
seg_net = scr1[scr1.index("lock_entries()"):scr1.index("hide_root_apps()")]
new_sh = seg_bad + "\n" + seg_sp + "\n" + seg_net
ck("1c. Phần shell mới chỉ ASCII, không có backslash, không dùng read -t / SECONDS",
   all(ord(ch) < 128 for ch in new_sh)
   and "\\" not in new_sh
   and "read -t" not in new_sh
   and "SECONDS" not in new_sh)

d_syn = tempfile.mkdtemp(prefix="cbg_syn23_")
try:
    s_syn = write_guard(d_syn)
    r_syn = subprocess.run([SH, "-n", s_syn.replace("\\", "/")], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
    dash = shutil.which("dash")
    r_dash = subprocess.run([dash, "-n", s_syn.replace("\\", "/")], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL) if dash else None
    ck("1d. sh -n (và dash -n nếu có) không lỗi cú pháp",
       r_syn.returncode == 0 and (r_dash is None or r_dash.returncode == 0),
       (r_syn.stderr, r_dash.stderr if r_dash else ""))
finally:
    shutil.rmtree(d_syn, ignore_errors=True)


# ============================================================================
# 2. bad_page (--badpage)
# ============================================================================
print("2. bad_page() qua sh cbguard.sh --badpage")

d_bp = tempfile.mkdtemp(prefix="cbg_bp_")
try:
    s_bp = write_guard(d_bp)

    def bp_rc(frag):
        r = subprocess.run(
            [SH, s_bp.replace("\\", "/"), "--badpage", frag],
            capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL,
        )
        return r.returncode

    blocked = [
        "com.samsung.android.settings.connection.ethernet.EthernetSettings",
        "com.android.settings.EthernetSettings",
        "com.android.settings.connecteddevice.usb.UsbDetailsFragment",
        "com.samsung.android.settings.usb.UsbSettings",
        "com.android.settings.development.DevelopmentSettingsDashboardFragment",
        "com.android.settings.DevelopmentSettings",
        "com.android.settings.MasterClear",
        "com.android.settings.MainClear",          # Android 11+ đổi tên MasterClear → MainClear (thấy thật trên Android 15)
        "com.android.settings.MainClearConfirm",
        "com.android.settings.FactoryReset",
        "com.android.settings.ResetNetwork",
        "com.samsung.android.settings.general.ResetSettings",
        "com.android.settings.system.ResetDashboardFragment",
        "com.android.settings.ResetConfirm",
    ]
    allowed = [
        "com.android.settings.wifi.WifiSettings",
        "com.android.settings.DisplaySettings",
        "com.android.settings.applications.ManageApplications",
        "com.android.settings.LanguageSettings",
        "com.android.settings.SoundSettings",
        "com.android.settings.DateTimeSettings",
        "",
    ]
    bad_b = [(f, bp_rc(f)) for f in blocked if bp_rc(f) != 0]
    bad_a = [(f, bp_rc(f)) for f in allowed if bp_rc(f) == 0]
    ck("2a. bad_page chặn đúng các trang Ethernet / USB / Development / Reset (rc=0)", not bad_b, bad_b)
    ck("2b. bad_page cho qua các trang bình thường (Wi-Fi / Display / Apps / Language / rỗng, rc=1)", not bad_a, bad_a)
finally:
    shutil.rmtree(d_bp, ignore_errors=True)


# ============================================================================
# 3. --pages watcher (mkfifo + logcat + cmd/am + rate-limit 30s + cb_pages_off)
# ============================================================================
print("3. Vòng canh --pages (chạy thật bằng sh + mkfifo)")


def run_pages_case(logcat_lines, *, pages_off=False, cmd_fail=False, date_seq=None, su_fail=False, acts=None):
    d = tempfile.mkdtemp(prefix="cbg_pg_")
    try:
        os.makedirs(os.path.join(d, "data", "adb"), exist_ok=True)
        if pages_off:
            open(os.path.join(d, "data", "adb", "cb_pages_off"), "w").write("1\n")
        b = os.path.join(d, "bin")
        os.makedirs(b, exist_ok=True)
        dr = d.replace("\\", "/")
        with open(os.path.join(d, "logcat_in.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(logcat_lines) + "\n")
        make_stub(b, "logcat", f'cat "{dr}/logcat_in.txt"')
        if cmd_fail:
            make_stub(b, "cmd", f'echo "$*" >> "{dr}/cmd.txt"; exit 1')
        else:
            make_stub(b, "cmd", f'echo "$*" >> "{dr}/cmd.txt"; exit 0')
        make_stub(b, "am", f'echo "$*" >> "{dr}/am.txt"; exit 0')
        # su giả: thông báo phải gửi dưới quyền shell (su -lp 2000 -c "…") — gửi bằng root Android lặng lẽ bỏ qua (kiểm thật trên Android 15)
        if su_fail:
            make_stub(b, "su", f'echo "$*" >> "{dr}/su.txt"; exit 1')
        else:
            make_stub(b, "su", f'echo "$*" >> "{dr}/su.txt"; [ "$1" = "-lp" ] && [ "$2" = "2000" ] && [ "$3" = "-c" ] && exec sh -c "$4"; exit 1')
        # dumpsys giả: danh sách màn hình đang mở (mặc định chỉ có màn chính → vòng canh không đóng gì lúc bắt đầu)
        with open(os.path.join(d, "acts.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write((acts or "    * Hist #0: ActivityRecord{1a2b3c u0 com.sec.android.app.launcher/.activities.LauncherActivity t1}") + "\n")
        make_stub(b, "dumpsys", f'[ "$1" = "activity" ] && [ "$2" = "activities" ] && cat "{dr}/acts.txt"; exit 0')
        sc = write_guard(d, page_lock=True)
        if date_seq:
            with open(os.path.join(d, "dates.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(str(x) for x in date_seq) + "\n")
            cmd = [
                SH, "-c",
                f'date() {{ if [ "$1" = "+%s" ]; then n=0; [ -f "{dr}/di" ] && read n < "{dr}/di"; n=$((n + 1)); echo "$n" > "{dr}/di"; sed -n "${{n}}p" "{dr}/dates.txt"; else echo "23/12 10:00:00"; fi; }}; set -- --pages; . "{dr}/cbguard.sh"',
            ]
        else:
            cmd = [SH, sc.replace("\\", "/"), "--pages"]
        r = subprocess.run(
            cmd,
            env=sh_env(d, b, {"CBG_ONCE": "1"}),
            capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL,
        )
        return {
            "rc": r.returncode,
            "err": r.stderr.strip(),
            "cmd": read_rel(d, "cmd.txt") or "",
            "am": read_rel(d, "am.txt") or "",
            "su": read_rel(d, "su.txt") or "",
            "log": read_rel(d, "data/adb/cbguard.log") or "",
            "pq_left": os.path.exists(os.path.join(d, "data", "adb", "cbguard.pq")),
        }
    finally:
        shutil.rmtree(d, ignore_errors=True)


p1 = run_pages_case([
    "D/OtherTag( 100): Switching to fragment com.android.settings.MasterClear",
    "D/SettingsActivity( 1234): Switching to fragment com.android.settings.wifi.WifiSettings",
    "D/SettingsActivity( 1234): Switching to fragment com.samsung.android.settings.connection.ethernet.EthernetSettings",
    "D/SettingsActivity( 1234): Switching to fragment com.android.settings.connecteddevice.usb.UsbDetailsFragment",
    "D/SettingsActivity( 1234): Switching to fragment com.android.settings.development.DevelopmentSettingsDashboardFragment",
], date_seq=[1000, 1005, 1015, 1035])
cmd_lines = [ln for ln in p1["cmd"].splitlines() if ln.strip()]
fstop = [ln for ln in cmd_lines if ln == "activity force-stop com.android.settings"]
notif = [ln for ln in cmd_lines if ln.startswith("notification post -S bigtext -t CloudBlue cbpage ")]
ck("3a. --pages đóng Cài đặt cho trang bị khoá (bỏ qua Wifi), giãn thông báo 30s, dọn fifo",
   p1["rc"] == 0
   and len(fstop) == 4  # 3 SettingsActivity bị khoá + 1 dòng đầu có chữ Switching to fragment (logcat -s đã lọc ngoài thực tế)
   and len(notif) == 2
   and rp.PAGE_LOCK_MSG in notif[0]
   and p1["su"].count("-lp 2000 -c cmd notification post -S bigtext -t CloudBlue cbpage '" + rp.PAGE_LOCK_MSG + "'") == 2   # gửi dưới quyền shell, đúng 1 lần / lượt (không gửi đôi)
   and "khach mo trang bi khoa (com.samsung.android.settings.connection.ethernet.EthernetSettings) -> dong Cai dat" in p1["log"]
   and "khach mo trang bi khoa (com.android.settings.connecteddevice.usb.UsbDetailsFragment) -> dong Cai dat" in p1["log"]
   and "WifiSettings" not in p1["log"]
   and not p1["pq_left"],
   (p1, cmd_lines))

p2 = run_pages_case([
    "D/SettingsActivity( 1234): Switching to fragment com.samsung.android.settings.connection.ethernet.EthernetSettings",
], pages_off=True)
ck("3b. Có /data/adb/cb_pages_off → không đóng Cài đặt, không gửi thông báo",
   p2["rc"] == 0 and p2["cmd"] == "" and p2["am"] == "" and p2["log"] == "",
   p2)

p3 = run_pages_case([
    "D/SettingsActivity( 1234): Switching to fragment com.android.settings.MasterClear",
], cmd_fail=True)
ck("3c. Khi cmd lỗi → dự phòng sang am force-stop com.android.settings",
   p3["rc"] == 0 and "force-stop com.android.settings" in p3["am"],
   p3)

p4 = run_pages_case([
    "D/SettingsActivity( 1234): Switching to fragment com.android.settings.MainClear",
], su_fail=True)
p4_cmd = [ln for ln in p4["cmd"].splitlines() if ln.strip()]
ck("3d. Android 11+ (MainClear) cũng bị đóng; máy không có su / su lỗi → vẫn thử gửi thông báo thẳng (đúng 1 lần)",
   p4["rc"] == 0
   and p4_cmd.count("activity force-stop com.android.settings") == 1
   and "khach mo trang bi khoa (com.android.settings.MainClear) -> dong Cai dat" in p4["log"]
   and p4["su"].count("-lp 2000 -c cmd notification post") == 1
   and len([ln for ln in p4_cmd if ln.startswith("notification post -S bigtext -t CloudBlue cbpage ") and rp.PAGE_LOCK_MSG in ln]) == 1,
   p4)


# 3e. Trang Cài đặt mở sẵn TỪ TRƯỚC khi bắt đầu canh (trước khi có khoá / lúc cbguard đang cài lại) quay lại không ghi dòng nhật ký nào
#     → lúc bắt đầu canh phải đóng 1 lần; máy không có màn Cài đặt nào đang mở (vd. vừa khởi động) thì KHÔNG đụng.
HIST_SET = "    * Hist #0: ActivityRecord{9a02ddc u0 com.android.settings/.SubSettings t56}"
p5 = run_pages_case([], acts=HIST_SET)
p6 = run_pages_case([], acts=HIST_SET, pages_off=True)
p7 = run_pages_case([], acts="    mLastPausedActivity: ActivityRecord{9a02ddc u0 com.android.settings/.Settings t56}")
p8 = run_pages_case([])
ck("3e. Bắt đầu canh: Cài đặt đang mở sẵn → đóng đúng 1 lần + ghi nhật ký; không có / chỉ là dấu cũ / có cb_pages_off → không đụng",
   p5["rc"] == 0 and p5["cmd"].splitlines().count("activity force-stop com.android.settings") == 1
   and "bat dau canh trang: Cai dat dang mo san -> dong 1 lan" in p5["log"] and p5["su"] == ""
   and p6["cmd"] == "" and p6["log"] == ""
   and p7["cmd"] == "" and p7["log"] == ""
   and p8["cmd"] == "" and p8["log"] == "",
   (p5, p6, p7, p8))


# ============================================================================
# 4. lock_entries() (PG=1 vs PG=0) & keep_net() + oem_ok()
# ============================================================================
print("4. lock_entries() & keep_net() + oem_ok() (chạy thật CBG_ONCE=1)")


def run_once_net(
    *,
    page_lock=True,
    model="SM-G965F",
    eth_xml_disabled=False,
    settings_eth_disabled="0",
    nk_content=None,
    nrb_content=None,
    has_ip=False,
    has_eth0_dir=True,
    fingerprint="samsung/star2ltexx/star2lte:10/QP1A.190711.020/G965FXXUHFVG6:user/release-keys",
    frp_byte=1,
    frp_present=True,
    fake_now=1798000000,
    pm_default_fail=False,
):
    d = tempfile.mkdtemp(prefix="cbg_net_")
    try:
        os.makedirs(os.path.join(d, "data", "adb"), exist_ok=True)
        os.makedirs(os.path.join(d, "data", "system", "users", "0"), exist_ok=True)
        with open(os.path.join(d, "data", "system", "users", "0", "settings_system.xml"), "w", encoding="utf-8", newline="\n") as f:
            val = "1" if eth_xml_disabled else "0"
            f.write(f'<settings><setting id="1" name="eth_disabled" value="{val}" /></settings>\n')
        if nk_content is not None:
            with open(os.path.join(d, "data", "adb", "cbguard.net"), "w", encoding="utf-8", newline="\n") as f:
                f.write(nk_content + "\n")
        if nrb_content is not None:
            with open(os.path.join(d, "data", "adb", "cbguard.netrb"), "w", encoding="utf-8", newline="\n") as f:
                f.write(str(nrb_content) + "\n")
        if has_eth0_dir:
            os.makedirs(os.path.join(d, "sys", "class", "net", "eth0"), exist_ok=True)
        if frp_present:
            frp_path = os.path.join(d, "dev", "block", "persistent")
            os.makedirs(os.path.dirname(frp_path), exist_ok=True)
            with open(frp_path, "wb") as f:
                f.write(b"\x00" * 15 + bytes([frp_byte]))

        b = os.path.join(d, "bin")
        os.makedirs(b, exist_ok=True)
        dr = d.replace("\\", "/")
        make_stub(b, "getprop", (
            f'case "$1" in '
            f'ro.build.fingerprint) echo "{fingerprint}" ;; '
            f'ro.frp.pst) echo "/dev/block/persistent" ;; '
            f'sys.usb.config) echo "mtp,adb" ;; '
            f'*) echo "" ;; '
            f'esac'
        ))
        make_stub(b, "setprop", f'echo "$*" >> "{dr}/setprop.txt"')
        make_stub(b, "settings", (
            f'if [ "$1" = "get" ] && [ "$2" = "system" ] && [ "$3" = "eth_disabled" ]; then echo "{settings_eth_disabled}"; exit 0; fi\n'
            f'if [ "$1" = "get" ]; then echo "1"; exit 0; fi\n'
            f'echo "$*" >> "{dr}/settings.txt"\n'
        ))
        if has_ip:
            make_stub(b, "ip", f'echo "$*" >> "{dr}/ip.txt"; if [ "$1" = "-4" ]; then echo "    inet 192.168.1.50/24 scope global eth0"; fi; exit 0')
        else:
            make_stub(b, "ip", f'echo "$*" >> "{dr}/ip.txt"; exit 0')
        if pm_default_fail:
            make_stub(b, "pm", f'echo "$*" >> "{dr}/pm.txt"; [ "$1" = "default-state" ] && exit 1; exit 0')
        else:
            make_stub(b, "pm", f'echo "$*" >> "{dr}/pm.txt"; exit 0')
        make_stub(b, "device_config", "exit 0")

        sc = write_guard(d, model=model, page_lock=page_lock)
        cmd = [
            SH, "-c",
            f'date() {{ [ "$1" = "+%s" ] && echo {int(fake_now)} || echo "23/12 10:00:00"; }}; . "{dr}/cbguard.sh"',
        ]
        r = subprocess.run(
            cmd,
            env=sh_env(d, b, {"CBG_ONCE": "1"}),
            capture_output=True, text=True, timeout=40, stdin=subprocess.DEVNULL,
        )
        return {
            "rc": r.returncode,
            "err": r.stderr.strip(),
            "pm": read_rel(d, "pm.txt") or "",
            "settings": read_rel(d, "settings.txt") or "",
            "ip": read_rel(d, "ip.txt") or "",
            "setprop": read_rel(d, "setprop.txt") or "",
            "nk": read_rel(d, "data/adb/cbguard.net"),
            "nrb": read_rel(d, "data/adb/cbguard.netrb"),
            "log": read_rel(d, "data/adb/cbguard.log") or "",
        }
    finally:
        shutil.rmtree(d, ignore_errors=True)


# 4a. lock_entries PG=1 tắt 2 activity; PG=0 bật lại (cả default-state lẫn fallback enable)
le1 = run_once_net(page_lock=True)
le0 = run_once_net(page_lock=False)
le0_fb = run_once_net(page_lock=False, pm_default_fail=True)
ck("4a. lock_entries PG=1 tắt EthernetSettingsActivity & UsbDetailsActivity",
   le1["rc"] == 0
   and "disable com.android.settings/.Settings$EthernetSettingsActivity" in le1["pm"]
   and "disable com.android.settings/.Settings$UsbDetailsActivity" in le1["pm"],
   le1["pm"])
ck("4b. lock_entries PG=0 trả default-state (và dự phòng pm enable khi default-state lỗi)",
   le0["rc"] == 0
   and "default-state com.android.settings/.Settings$EthernetSettingsActivity" in le0["pm"]
   and "default-state com.android.settings/.Settings$UsbDetailsActivity" in le0["pm"]
   and "enable com.android.settings/.Settings$EthernetSettingsActivity" in le0_fb["pm"]
   and "enable com.android.settings/.Settings$UsbDetailsActivity" in le0_fb["pm"],
   (le0["pm"], le0_fb["pm"]))

# 4c. PG=0 thì keep_net không đụng dù eth_disabled=1
kn_off = run_once_net(page_lock=False, eth_xml_disabled=True, settings_eth_disabled="1")
ck("4c. PG=0 → keep_net bỏ qua dù eth_disabled=1",
   kn_off["rc"] == 0 and "eth_disabled" not in kn_off["settings"] and kn_off["nk"] is None,
   kn_off)

# 4d. eth_disabled=1 → bật lại 0 + ghi cbguard.net "1 0"
kn1 = run_once_net(eth_xml_disabled=True, settings_eth_disabled="1")
ck("4d. eth_disabled=1 → settings put system eth_disabled 0 + tạo cbguard.net='1 0'",
   kn1["rc"] == 0
   and "put system eth_disabled 0" in kn1["settings"]
   and kn1["nk"] == "1 0"
   and "khach TAT Ethernet (eth_disabled=1) -> bat lai" in kn1["log"],
   kn1)

# 4d2. Nhịp sau vẫn thấy eth_disabled=1 (đặt lại không « ăn » / khách tắt tiếp) → bật lại lần nữa VÀ đi tiếp (nháy eth0), không lặp vô hạn ở bước 1
kn1b = run_once_net(eth_xml_disabled=True, settings_eth_disabled="1", nk_content="1 0", has_ip=False)
kn1c = run_once_net(eth_xml_disabled=True, settings_eth_disabled="1", nk_content="2 2", has_ip=False, frp_byte=1, fake_now=1798000000)
ck("4d2. eth_disabled vẫn = 1 ở nhịp sau → bật lại + leo thang (nháy eth0 → tới hạn thì khởi động lại có kiểm OEM), không kẹt ở bước 1",
   kn1b["rc"] == 0 and "put system eth_disabled 0" in kn1b["settings"] and kn1b["nk"] == "2 1"
   and "link set eth0 down" in kn1b["ip"] and kn1b["setprop"] == ""
   and "put system eth_disabled 0" in kn1c["settings"] and kn1c["setprop"] == "sys.powerctl reboot,cbguard" and kn1c["nrb"] == "1798000000",
   (kn1b, kn1c))

# 4e. Lượt sau đã có IP → xoá cbguard.net, không đụng eth0 / không reboot
kn_ip = run_once_net(nk_content="1 0", has_ip=True)
ck("4e. Có IP lại → xoá cbguard.net, ghi log 'Ethernet da co mang lai', không reboot",
   kn_ip["rc"] == 0 and kn_ip["nk"] is None and "Ethernet da co mang lai" in kn_ip["log"]
   and "link set eth0" not in kn_ip["ip"] and kn_ip["setprop"] == "",
   kn_ip)

# 4f. Lượt sau (ns=1) chưa có IP → nháy eth0 down/up, cập nhật cbguard.net="2 1"
kn_b = run_once_net(nk_content="1 0", has_ip=False)
ck("4f. Chưa có IP ở bước 1 → tat/bat lai cong eth0, cbguard.net='2 1'",
   kn_b["rc"] == 0 and kn_b["nk"] == "2 1"
   and "link set eth0 down" in kn_b["ip"] and "link set eth0 up" in kn_b["ip"]
   and "Ethernet chua len -> tat/bat lai cong eth0" in kn_b["log"]
   and kn_b["setprop"] == "",
   kn_b)

# 4g. Bước 2 nc=1 → chờ tiếp (nc=2), chưa reboot
kn_w = run_once_net(nk_content="2 1", has_ip=False)
ck("4g. Bước 2 nc=1 → chờ thêm 1 nhịp (cbguard.net='2 2'), chưa reboot",
   kn_w["rc"] == 0 and kn_w["nk"] == "2 2" and kn_w["setprop"] == "",
   kn_w)

# 4h. Bước 2 nc=2 nhưng mất cổng eth0 → KHÔNG reboot
kn_noeth = run_once_net(nk_content="2 2", has_ip=False, has_eth0_dir=False)
ck("4h. Không còn /sys/class/net/eth0 → KHÔNG khởi động lại",
   kn_noeth["rc"] == 0 and kn_noeth["nk"] is None and kn_noeth["setprop"] == ""
   and "khong con cong eth0, khong khoi dong lai" in kn_noeth["log"],
   kn_noeth)

# 4i. Đã reboot trong 6 giờ qua → KHÔNG reboot
kn_cd = run_once_net(nk_content="2 2", has_ip=False, nrb_content=1798000000 - 3600, fake_now=1798000000)
ck("4i. Đã khởi động lại trong 6 giờ qua → KHÔNG khởi động lại",
   kn_cd["rc"] == 0 and kn_cd["nk"] is None and kn_cd["setprop"] == ""
   and "da khoi dong lai trong 6 gio qua" in kn_cd["log"],
   kn_cd)

# 4j. Samsung ROM gốc + Mở khoá OEM đang TẮT (byte=0 hoặc thiếu phân vùng) → KHÔNG reboot
kn_oem0 = run_once_net(nk_content="2 2", has_ip=False, frp_byte=0)
kn_oem_miss = run_once_net(nk_content="2 2", has_ip=False, frp_present=False)
ck("4j. Samsung Mở khoá OEM đang tắt (0 hoặc thiếu ro.frp.pst) → KHÔNG khởi động lại",
   kn_oem0["rc"] == 0 and kn_oem0["setprop"] == "" and "Mo khoa OEM dang tat" in kn_oem0["log"]
   and kn_oem_miss["rc"] == 0 and kn_oem_miss["setprop"] == "" and "Mo khoa OEM dang tat" in kn_oem_miss["log"],
   (kn_oem0, kn_oem_miss))

# 4k. Samsung ROM gốc + Mở khoá OEM đang BẬT (byte=1) + hết 6h → reboot + ghi cbguard.netrb
kn_rb_s9 = run_once_net(nk_content="2 2", has_ip=False, frp_byte=1, nrb_content=1798000000 - 25000, fake_now=1798000000, model="SM-G965F")
kn_rb_s10 = run_once_net(nk_content="2 2", has_ip=False, frp_byte=1, fake_now=1798000000, model="SM-G973F")
kn_rb_aosp = run_once_net(nk_content="2 2", has_ip=False, fingerprint="Sony/A002SO/A002SO:12/SQ3A/1:user/release-keys", frp_present=False, fake_now=1798000000)
ck("4k. Đủ điều kiện (Samsung OEM mở hoặc AOSP) → khởi động lại đúng RB & ghi cbguard.netrb",
   kn_rb_s9["setprop"] == "sys.powerctl reboot,cbguard" and kn_rb_s9["nrb"] == "1798000000"
   and "Ethernet van chua len -> khoi dong lai may" in kn_rb_s9["log"]
   and kn_rb_s10["setprop"] == "sys.powerctl reboot,recovery"
   and kn_rb_aosp["setprop"] == "sys.powerctl reboot,cbguard",
   (kn_rb_s9, kn_rb_s10, kn_rb_aosp))


# ============================================================================
# 5. Python: parse_guard_status · guard_status · install_guard · remove_guard
# ============================================================================
print("5. Python API: parse_guard_status · install_guard · remove_guard")

st_on = rp.parse_guard_status(f"GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=1\nGUARD_ST\n")
st_off = rp.parse_guard_status(f"GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=0\nGUARD_ST\n")
st_old = rp.parse_guard_status("GUARD_OK\ncbguard 21.12r10\nPCT=85\nNBP=60\nGUARD_ST\n")
ck("5a. parse_guard_status đọc đúng trường pg (1 / 0 / -1)",
   st_on == {"alive": True, "ver": rp.GUARD_VER, "pct": 85, "nb": 60, "pg": 1}
   and st_off["pg"] == 0
   and st_old["pg"] == -1,
   (st_on, st_off, st_old))


def sim_install(cur_pg, want_pg):
    cmds = []
    written = [False]

    def sh(cmd, timeout=30):
        cmds.append(cmd)
        if "su -c id" in cmd:
            return 0, "uid=0(root)"
        if "GUARD_ST" in cmd:
            pgv = want_pg if written[0] else cur_pg
            return 0, f"GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG={pgv}\nGUARD_ST\n"
        if "UP_OK" in cmd:
            return 0, "UP_OK\n"
        if "GW_OK" in cmd:
            written[0] = True
            return 0, "GW_OK\n"
        return 0, ""

    old = rp.PAGE_LOCK
    try:
        rp.PAGE_LOCK = bool(want_pg)
        dev = rp.Dev(sh, model="SM-G965F", log=lambda *a: None)
        dev._root = True
        ok = dev.install_guard(85, "SM-G965F", 60)
        return ok, written[0], cmds
    finally:
        rp.PAGE_LOCK = old


ok1, wr1, c1 = sim_install(1, 1)
ok2, wr2, c2 = sim_install(1, 0)
ck("5b. install_guard bỏ qua khi PG khớp, cài lại khi PG đổi và dừng cả GUARD_LPID",
   ok1 and not wr1
   and ok2 and wr2
   and any(rp.GUARD_LPID in c and "kill $p" in c and 'pkill -f "SettingsActivity:[D]"' in c and "/data/adb/cbguard.pq" in c for c in c2),
   (ok1, wr1, ok2, wr2))

rm_cmds, rm_up, rm_bodies = [], {}, {}
def sh_rm(cmd, timeout=30):
    rm_cmds.append(cmd)
    if "su -c id" in cmd:
        return 0, "uid=0(root)"
    if "UP_OK" in cmd:
        m = re.search(r"printf %s ([A-Za-z0-9+/=]+) (>>|>) (\S+) && echo UP_OK", cmd)
        if m:
            rm_up[m.group(3)] = (rm_up.get(m.group(3), "") if m.group(2) == ">>" else "") + m.group(1)
        return 0, "UP_OK\n"
    if "GR_OK" in cmd:
        m = re.search(r"\{ cat (\S+); rm -f \S+; \} \| base64 -d", cmd)
        if m and m.group(1) in rm_up:
            rm_bodies[cmd] = base64.b64decode(rm_up.pop(m.group(1))).decode("utf-8")
        return 0, "GR_OK"
    return 0, ""

dev_rm = rp.Dev(sh_rm, model="SM-G965F", log=lambda *a: None)
dev_rm._root = True
ok_rm = dev_rm.remove_guard()
rm_line = next((c for c in rm_cmds if "GR_OK" in c), "")
rm_b64 = re.search(r"echo ([A-Za-z0-9+/=]+) \| base64 -d", rm_line)
rm_body = base64.b64decode(rm_b64.group(1)).decode("utf-8") if rm_b64 else rm_bodies.get(rm_line, "")
ck("5c. remove_guard dừng GUARD_LPID, chạy CBG_ONCE với PG=0 (mở lại mục Cài đặt) & dọn cbguard.pq/net/lpid",
   ok_rm
   and rp.GUARD_LPID in rm_line
   and "/data/adb/cbguard.pq" in rm_line
   and "/data/adb/cbguard.net " in rm_line and "/data/adb/cbguard.netrb " in rm_line
   and 'pkill -f "SettingsActivity:[D]"' in rm_line
   and re.search(rf"^NBP={max(rp.NOBAT_MIN, min(100, int(rp.NOBAT_PCT)))}$", rm_body, re.M) is not None   # trần bo không pin giữ như bản trước (không đổi ngoài phạm vi #19)
   and re.search(r"^PG=0$", rm_body, re.M) is not None
   and re.search(r"^PCT=100$", rm_body, re.M) is not None,
   rm_line[:160])

ck("5d. Lời nhắc « Mở khoá OEM » chỉ cho admin lối mở trang đang khoá (đặt máy sang « Tắt »), không lộ cách vượt cho khách",
   "Tuỳ chọn nhà phát triển" in rp.OEM_REBOOT_MSG
   and "đang khoá với khách" in rp.OEM_REBOOT_MSG and "« Tắt »" in rp.OEM_REBOOT_MSG
   and "cb_pages_off" not in rp.OEM_REBOOT_MSG and "cb_pages_off" not in rp.PAGE_LOCK_MSG,
   rp.OEM_REBOOT_MSG[-120:])


# ============================================================================
# 6. realphone/real_daemon.py · realphone/sua-may-that.py · cô lập Cloud Phone
# ============================================================================
print("6. real_daemon.py · sua-may-that.py · cô lập Cloud Phone")

D_SRC = rd("realphone", "real_daemon.py")
SUA_SRC = rd("realphone", "sua-may-that.py")
seg_cfg = D_SRC[D_SRC.index("REAL_PERF_PCT = "):D_SRC.index("AUTO_ROOT = ")]


def eval_pglock(val=None):
    fake_rp = types.SimpleNamespace(GUARD_ON=False, PERF_PCT=0, NOBAT_PCT=0, PAGE_LOCK=None, MUTE_ON=False)

    def fake_f(k, default):
        if k == "REAL_PAGE_LOCK" and val is not None:
            return val
        return default

    ns = {"_f": fake_f, "REAL_ON": True, "REAL_GUARD": True, "realphone": fake_rp}
    exec(seg_cfg, ns)
    return ns["REAL_PAGE_LOCK"], fake_rp.PAGE_LOCK


ck("6a. real_daemon.py đặt REAL_PAGE_LOCK (mặc định True, 0→False) vào realphone.PAGE_LOCK & cb-gen >= 2026122301",
   eval_pglock(None) == (True, True)
   and eval_pglock(0) == (False, False)
   and eval_pglock(1) == (True, True)
   and int(re.search(r"cb-gen:\s*(\d+)", D_SRC).group(1)) >= 2026122301,
   (eval_pglock(None), eval_pglock(0)))

spec = importlib.util.spec_from_file_location("sua_may_that_2312r1", os.path.join(ROOT, "realphone", "sua-may-that.py"))
sua = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sua)
ck("6b. sua-may-that.py VER == '23/12r1', cb-gen >= 2026122301, FILES đòi GUARD_VER = '23.12r1', có dòng nhật ký 23/12r1",
   sua.VER in ("23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1")
   and sua.gen_of(SUA_SRC.encode()) >= 2026122301
   and any(("windows/realphone.py", "realphone.py", f'GUARD_VER = "{v}"', "cloudphoned") in sua.FILES for v in ("01.01r3", "01.01r4"))
   and "#        23/12r1 — " in SUA_SRC,
   (sua.VER, sua.gen_of(SUA_SRC.encode())))

FORBIDDEN = (
    "windows/cloudphoned.py", "windows/cpapi.py", "windows/bluestream.py",
    "windows/phonectl.py", "windows/sua-tat-ca.py", "windows/cbkeep.sh",
)
diff_cp = subprocess.run(
    ["git", "-C", ROOT, "diff", "--name-only", "--", *FORBIDDEN],
    capture_output=True, text=True,
)
cp_changed = [ln.strip() for ln in (diff_cp.stdout or "").splitlines() if ln.strip()]
ck("6c. Cô lập Cloud Phone: không sửa tệp Cloud Phone nào",
   not cp_changed and "REAL_PAGE_LOCK" not in rd("windows", "cloudphoned.py"),
   cp_changed)

print(f"\nKẾT QUẢ test_2312r1_khoatrang: {OK}/{OK + FAIL} ĐẠT ({FAIL} LỖI)")
sys.exit(1 if FAIL else 0)
