# -*- coding: utf-8 -*-
"""08/12 — MÁY THẬT CẮM LÀ TỰ LÀM (ISO / máy chính):
  1. realphone.lock_home: khoá màn chính CloudBlue (tắt màn chính gốc Samsung, không cần root) · an toàn khi thiếu CloudBlue Home
  2. realphone.model_bootloader_locked / root_supported: bản Mỹ/Canada (U / U1 / W) không root · F / N / K root được
  3. cloudphoned.real_auto_tick: máy ✅ chưa root mà root được → kéo về 🆕 tự root · pin < 50 % chờ sạc · khoá màn chính 1 phút / lần
     (cả máy đang thuê) · máy 🚫 Tắt → trả màn chính gốc · S7 tự thêm kho
  4. Công cụ "Nhận diện & Cài máy" (windows/cai-may-that.pyw) có trong bộ cài (setup.ps1) + nút trên bảng máy thật
Chạy: python3 .github/win-check/test_0812_maythat.py — KHÔNG chạy adb / ROM Tool / mạng thật."""
import ast
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from unittest import mock

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WIN = os.path.join(ROOT, "windows")
sys.path.insert(0, WIN)
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:600])


def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8-sig") as f:
        return f.read()


import realphone  # noqa: E402

# ============================================================== 1. lock_home
print("1. realphone.lock_home — khoá màn chính CloudBlue")


class FakePhone:
    """adb shell giả: giữ danh sách gói, gói tắt, màn chính."""
    def __init__(self, pkgs, disabled=(), home="com.sec.android.app.launcher/.activities.LauncherActivity", home_sticks=True):
        self.pkgs = set(pkgs); self.dis = set(disabled); self.home = home; self.cmds = []; self.home_sticks = home_sticks

    def sh(self, cmd, timeout=30):
        self.cmds.append(cmd)
        if cmd == "pm list packages":
            return 0, "\n".join("package:" + p for p in sorted(self.pkgs))
        if cmd == "pm list packages -d":
            return 0, "\n".join("package:" + p for p in sorted(self.dis))
        if cmd.startswith("cmd package resolve-activity"):
            h = self.home
            if h.split("/")[0] in self.dis:
                en = [p for p in ("vn.cloudblue.launcher",) if p in self.pkgs and p not in self.dis]
                h = (en[0] + "/.Home") if en else "com.android.settings/.FallbackHome"
            return 0, "priority=0 preferredOrder=0\n" + h
        if cmd.startswith("cmd package set-home-activity"):
            if self.home_sticks:
                self.home = cmd.split()[-1]
            return 0, "Success"
        if cmd.startswith("pm disable-user --user 0 "):
            p = cmd.split()[-1]; self.dis.add(p); return 0, f"Package {p} new state: disabled-user"
        if cmd.startswith("pm enable "):
            p = cmd.split()[-1]; self.dis.discard(p); return 0, f"Package {p} new state: enabled"
        return 0, ""


SAMS = {"vn.cloudblue.launcher", "com.sec.android.app.launcher", "com.sec.android.emergencylauncher", "com.android.chrome"}
ph = FakePhone(SAMS, disabled={"com.sec.android.emergencylauncher"})
dev = realphone.Dev(ph.sh, install=None, model="SM-G930K", log=lambda *a: None)
r1 = dev.lock_home()
ck("máy S7 còn màn chính Samsung → đặt CloudBlue Home + tắt com.sec.android.app.launcher",
   r1["ok"] and "com.sec.android.app.launcher" in ph.dis and r1["home"].startswith("vn.cloudblue.launcher/")
   and "-com.sec.android.app.launcher" in r1["changed"] and "home" in r1["changed"], (r1, ph.dis))
n_before = len(ph.cmds)
r2 = dev.lock_home()
ck("chạy lại khi đã khoá đúng → không đổi gì, chỉ 3 lệnh đọc", r2["ok"] and r2["changed"] == [] and len(ph.cmds) - n_before == 3,
   (r2, ph.cmds[n_before:]))
ph.dis.discard("com.sec.android.app.launcher"); ph.home = "com.sec.android.app.launcher/.activities.LauncherActivity"
r3 = dev.lock_home()
ck("khách / ai đó bật lại màn chính Samsung + đổi mặc định → lượt sau tự khoá lại",
   r3["ok"] and "com.sec.android.app.launcher" in ph.dis and ph.home.startswith("vn.cloudblue.launcher/"), r3)
ph.dis.add("vn.cloudblue.launcher")
r3b = dev.lock_home()
ck("CloudBlue Home bị tắt → bật lại CloudBlue Home", r3b["ok"] and "vn.cloudblue.launcher" not in ph.dis, r3b)

ph2 = FakePhone(SAMS - {"vn.cloudblue.launcher"}, disabled={"com.sec.android.app.launcher"})
r4 = realphone.Dev(ph2.sh, install=None, model="SM-G930K", log=lambda *a: None).lock_home()
ck("chưa cài CloudBlue Home → KHÔNG khoá, bật lại màn chính Samsung (máy không bao giờ mất màn chính)",
   not r4["ok"] and "com.sec.android.app.launcher" not in ph2.dis and not any(c.startswith("pm disable-user") for c in ph2.cmds), (r4, ph2.cmds))

ph3 = FakePhone(SAMS, home_sticks=False)
ph3.sh_orig = ph3.sh
def sh3(cmd, timeout=30):                                  # màn chính luôn trả về Samsung (máy lạ không cho đặt) → phải trả lại
    if cmd.startswith("cmd package resolve-activity"):
        ph3.cmds.append(cmd); return 0, "com.sec.android.app.launcher/.activities.LauncherActivity"
    return ph3.sh_orig(cmd, timeout)
r5 = realphone.Dev(sh3, install=None, model="SM-G930K", log=lambda *a: None).lock_home()
ck("tắt màn chính gốc mà màn chính không về CloudBlue → bật lại ngay (an toàn, không đen màn)",
   not r5["ok"] and "com.sec.android.app.launcher" not in ph3.dis, (r5, ph3.dis))

ph4 = FakePhone(SAMS, disabled={"com.sec.android.app.launcher", "com.sec.android.emergencylauncher"})
realphone.Dev(ph4.sh, install=None, model="", log=lambda *a: None).unlock_home()
ck("unlock_home (máy 🚫 Tắt hẳn) → bật lại màn chính Samsung, không đụng chế độ khẩn cấp",
   "com.sec.android.app.launcher" not in ph4.dis and "com.sec.android.emergencylauncher" in ph4.dis, ph4.dis)

RP = rd("windows/realphone.py")
pi = RP.find("def prep(self")
ck("prep() gọi lock_home ngay sau khi đặt màn chính", pi > 0 and "self.lock_home()" in RP[pi:pi + 4000])
ck("màn chính gốc vẫn trong NEVER_TOUCH (plan_disable không tự tắt — chỉ lock_home tắt có kiểm tra)",
   "com.sec.android.app.launcher" in realphone.NEVER_TOUCH)

# ============================================================== 2. root được / không
print("\n2. Bản nào root được")
cases = {"SM-G960U": False, "SM-G960U1": False, "SM-G965W": False, "SM-G973U": False, "G960U": False,
         "SM-G960F": True, "SM-G960F/DS": True, "SM-G960N": True, "SM-G930K": True, "SM-G935F": True, "SM-G973F": True, "SM-A505F": False}
bad = {m: realphone.root_supported(m) for m, want in cases.items() if realphone.root_supported(m) != want}
ck("root_supported: U / U1 / W = không · F / N / K / F-DS = được · máy ngoài S7/S9/S10 = không", not bad, bad)
ck("model_bootloader_locked đúng bản Mỹ/Canada", realphone.model_bootloader_locked("SM_G960U") and not realphone.model_bootloader_locked("SM-G960F"))

# ============================================================== 3. cloudphoned
print("\n3. cloudphoned.real_auto_tick")


def load_cloudphoned(home_dir):
    path = os.path.join(ROOT, "cloudphoned.py")
    for sub in ("redroid", "logs"):
        os.makedirs(os.path.join(home_dir, sub), exist_ok=True)
    with open(os.path.join(home_dir, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write("SUPABASE_URL=https://x.supabase.co\nSUPABASE_SERVICE_KEY=sb_secret_" + "b" * 35 +
                "\nPUBLIC_BASE=https://phone99.cloudblue.vn\nNODE_ID=win99\nEMU=none\nREAL=1\nREAL_AUTO=1\n")
    spec = importlib.util.spec_from_file_location("cb_test_cpd_0812", path)
    mod = importlib.util.module_from_spec(spec)
    orig = os.path.expanduser

    def fake_eu(p):
        s = os.fspath(p)
        if s == "~":
            return home_dir
        if s.startswith(("~/", "~\\")):
            return os.path.join(home_dir, s[2:])
        return orig(p)
    with mock.patch.object(os.path, "expanduser", side_effect=fake_eu), \
         mock.patch.object(subprocess, "run", side_effect=AssertionError("run lúc import")), \
         mock.patch.object(subprocess, "Popen", side_effect=AssertionError("Popen lúc import")):
        spec.loader.exec_module(mod)
    return mod


tmp = tempfile.mkdtemp(prefix="cb0812_")
cpd = load_cloudphoned(tmp)
CPD = rd("cloudphoned.py")
ck("S7 (SM-G93x) tự thêm kho → real_models 's7' · nhãn Galaxy S7",
   cpd._real_model_id("SM-G930K") == "s7" and '"s7": "Galaxy S7"' in CPD, cpd._real_model_id("SM-G930K"))
ck("mặc định: khoá màn chính BẬT · 60 giây · pin tối thiểu để tự root 50 %",
   cpd.REAL_HOME_LOCK and cpd.REAL_HOME_LOCK_S == 60 and cpd.REAL_ROOT_MIN_BAT == 50)


def fresh():
    cpd._rl.clear()
    cpd._rl.update({"busy": {}, "lock": threading.Lock(), "slept": set(), "prep_try": {}, "add_try": {}, "rooting": None,
                    "root_try": {}, "root_chk": {}, "root_warned": set(), "guard_t": {}, "guard_off": set(),
                    "rootall_t": {}, "mute_t": {}})
    now_t = time.time()
    for sr in ("S7", "S9U", "RENT", "OFFD", "LOWBAT"):
        cpd._rl["guard_t"][sr] = now_t; cpd._rl["mute_t"][sr] = now_t   # cbguard / im loa vừa làm → không chen lượt


def tick(seen, devs, base=True, romtool=True, bat=None):
    jobs, sets = [], []
    cpd._real["bat"].clear()
    for sr, b in (bat or {}).items():
        cpd._real["bat"][sr] = (b, time.time())
    with mock.patch.object(cpd, "_romtool_ok", return_value=romtool), \
         mock.patch.object(cpd, "_rbase_get", return_value=({"baseline": {"home": "x"}} if base else {})), \
         mock.patch.object(cpd, "_real_set", side_effect=lambda did, body, cond="": sets.append((did, body, cond))), \
         mock.patch.object(cpd, "notify"), mock.patch.object(cpd, "_real_perf_sync"), \
         mock.patch.object(cpd, "real_devs", return_value=devs), \
         mock.patch.object(cpd, "_real_admin_rent", side_effect=lambda d: d.get("phone_id") == ADMIN_PID),          mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: jobs.append((sr, what)) or True):
        cpd.real_auto_tick(seen, devs)
    return jobs, sets


ADMIN_PID = "p-admin-test"


fresh()
d7 = {"id": "i7", "serial": "S7", "status": "ready", "phone_id": None, "label": "Galaxy S7 · e1e03"}
seen7 = {"S7": {"state": "device", "model": "SM-G930K"}}
j, s = tick(seen7, {"i7": d7}, bat={"S7": 80})
ck("máy ✅ đã chuẩn bị: lượt đầu đọc trạng thái root", j == [("S7", "rchk")], j)
cpd._rl["root_chk"]["S7"] = ("none", time.time())
j, s = tick(seen7, {"i7": d7}, bat={"S7": 80})
ck("✅ S7 root được nhưng chưa root + có ROM Tool → kéo về 🆕 (chỉ khi chưa thuê) rồi tự root ngay",
   j == [("S7", "root")] and s and s[0][1].get("status") == "new" and "status=eq.ready" in s[0][2] and "phone_id=is.null" in s[0][2], (j, s))

fresh(); cpd._rl["root_chk"]["S7"] = ("none", time.time())
j, s = tick(seen7, {"i7": d7}, romtool=False, bat={"S7": 80})
ck("không có ROM Tool → không kéo máy ✅ về 🆕, vẫn khoá màn chính", ("S7", "root") not in j and not any(x[1].get("status") == "new" for x in s)
   and ("S7", "home") in j, (j, s))

fresh(); cpd._rl["root_chk"]["LOWBAT"] = ("none", time.time())
dl = {"id": "il", "serial": "LOWBAT", "status": "new", "phone_id": None, "label": "Galaxy S9 · LB"}
j, s = tick({"LOWBAT": {"state": "device", "model": "SM-G960F"}}, {"il": dl}, bat={"LOWBAT": 33})
ck("pin 33 % < 50 % → KHÔNG flash, ghi '🔋 Chờ pin' 1 lần, vẫn khoá màn chính",
   ("LOWBAT", "root") not in j and ("LOWBAT", "home") in j and sum("Chờ pin" in (x[1].get("note") or "") for x in s) == 1, (j, s))
cpd._rl["home_t"]["LOWBAT"] = time.time()
j, s = tick({"LOWBAT": {"state": "device", "model": "SM-G960F"}}, {"il": dl}, bat={"LOWBAT": 34})
ck("lượt sau pin vẫn thấp → không báo lại", not any("Chờ pin" in (x[1].get("note") or "") for x in s), s)
j, s = tick({"LOWBAT": {"state": "device", "model": "SM-G960F"}}, {"il": dl}, bat={"LOWBAT": 60})
ck("sạc lên 60 % → tự root", ("LOWBAT", "root") in j, j)

fresh(); cpd._rl["root_chk"]["S9U"] = ("none", time.time())
du = {"id": "iu", "serial": "S9U", "status": "ready", "phone_id": None, "label": "Galaxy S9 · U"}
j, s = tick({"S9U": {"state": "device", "model": "SM-G960U"}}, {"iu": du}, bat={"S9U": 90})
ck("S9 bản Mỹ G960U (khoá bootloader) → không root, không kéo về 🆕, chỉ khoá màn chính",
   j == [("S9U", "home")] and not s, (j, s))

fresh()
dr = {"id": "ir", "serial": "RENT", "status": "rented", "phone_id": "p1", "label": "Galaxy S10 · R"}
j, s = tick({"RENT": {"state": "device", "model": "SM-G973F"}}, {"ir": dr}, bat={"RENT": 90})
ck("máy ĐANG THUÊ: chỉ khoá màn chính (không root, không đổi trạng thái)", j == [("RENT", "home")] and not s, (j, s))
cpd._rl["home_t"]["RENT"] = time.time()
j, s = tick({"RENT": {"state": "device", "model": "SM-G973F"}}, {"ir": dr})
ck("khoá màn chính tối đa 1 lần / 60 giây", ("RENT", "home") not in j, j)

fresh(); cpd._rl["root_chk"]["S7"] = ("none", time.time())
da = dict(d7, status="rented", phone_id=ADMIN_PID)
j, s = tick(seen7, {"i7": da}, bat={"S7": 80})
ck("08/12 máy ADMIN đang thuê thử, root được, chưa root → vẫn tự root (không đổi trạng thái đơn)",
   j == [("S7", "root")] and not any(x[1].get("status") for x in s), (j, s))
fresh(); cpd._rl["root_chk"]["S7"] = ("none", time.time())
j, s = tick(seen7, {"i7": da}, bat={"S7": 30})
ck("máy admin thuê thử nhưng pin 30 % → chưa root, chỉ khoá màn chính", ("S7", "root") not in j and ("S7", "home") in j, j)
fresh(); cpd._rl["root_chk"]["S7"] = ("none", time.time())
j, s = tick(seen7, {"i7": dict(d7, status="rented", phone_id="p-khach-that")}, bat={"S7": 90})
ck("máy KHÁCH THẬT đang thuê → tuyệt đối không root", ("S7", "root") not in j, j)
CPD0 = rd("cloudphoned.py")
ck("tự root huỷ khi trạng thái / người thuê đổi SO VỚI LÚC BẮT ĐẦU (máy mới y như cũ)",
   'cur.get("status") != (d.get("status") or "new") or cur.get("phone_id") != d.get("phone_id")' in CPD0)

fresh(); cpd._rl["rooting"] = "S7"
d7n = dict(d7, status="new")
j, s = tick(seen7, {"i7": d7n}, bat={"S7": 90})
ck("máy đang tự root → không chen khoá màn chính", ("S7", "home") not in j, j)

fresh()
do = {"id": "io", "serial": "OFFD", "status": "off", "phone_id": None, "label": "Galaxy S10 · O"}
j, s = tick({"OFFD": {"state": "device", "model": "SM-G973F"}}, {"io": do})
gi = CPD.find("def _off(sr=sr):")
ck("máy 🚫 Tắt hẳn → gỡ cbguard + trả lại màn chính gốc (unlock_home)", ("OFFD", "guard_off") in j and gi > 0
   and "unlock_home()" in CPD[gi:gi + 300], j)
ck("realphone.py cũ chưa có lock_home → cloudphoned vẫn chạy (chỉ đặt lại màn chính)",
   'hasattr(dv, "lock_home")' in CPD and 'hasattr(dv, "unlock_home")' in CPD)

# ============================================================== 4. công cụ + bộ cài
print("\n4. Công cụ Nhận diện & Cài máy trong bộ cài")
CM = rd("windows/cai-may-that.pyw")
ast.parse(CM)
ck("windows/cai-may-that.pyw có · bản 08/12e · dùng realphone (không tự viết lại luật root)",
   'VER = "08/12e"' in CM and "model_bootloader_locked" in CM and "root_supported" in CM)
spec = importlib.util.spec_from_file_location("cb_caimay", os.path.join(WIN, "cai-may-that.pyw"),
                                              loader=importlib.machinery.SourceFileLoader("cb_caimay", os.path.join(WIN, "cai-may-that.pyw")))
cm = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(cm)
    c7 = cm.classify_model("SM_G930K"); c9u = cm.classify_model("SM-G960U")
    ck("nhận diện: SM_G930K → Galaxy S7 / s7 root được · SM-G960U → S9 không root",
       c7.get("model_id") == "s7" and c7.get("root_supported") and c9u.get("model_id") == "s9" and not c9u.get("root_supported"), (c7, c9u))
    di = {"usb_state": "device", "root_supported": True, "rooted": False, "oem_unlock": "1", "model_id": "s7",
          "db": {"status": "new", "phone_id": None}, "has_baseline": True}
    a_ok = cm.can_enable_actions(di, db_ok=True); a_off = cm.can_enable_actions(di, db_ok=False)
    a_rent = cm.can_enable_actions(dict(di, db={"status": "rented", "phone_id": "p1"}), db_ok=True)
    ck("nút Root / Chuẩn bị: bật khi đọc được kho · mất kết nối web hoặc máy đang thuê → khoá",
       a_ok["root"] and a_ok["prep"] and not a_off["root"] and not a_off["prep"] and not any(a_rent.values()), (a_ok, a_off, a_rent))
    base = {"usb_state": "device", "model_id": "s7", "db": {"status": "ready"}, "has_baseline": True,
            "home": "vn.cloudblue.launcher/.Home", "root_supported": True, "battery": "80%"}
    ck("08/12b cột 'Hệ thống tự làm': đủ root+Magisk / tự root / chờ pin / đang thuê / bản Mỹ / máy mới / chưa cho phép USB",
       cm.auto_plan(dict(base, rooted=True, has_magisk=True)) == "✅ đủ root + Magisk"
       and cm.auto_plan(base) == "🔓 tự root + cài Magisk"
       and "chờ pin" in cm.auto_plan(dict(base, battery="32%"))
       and "đang thuê" in cm.auto_plan(dict(base, db={"status": "rented", "phone_id": "x"}))
       and "không root được" in cm.auto_plan(dict(base, root_supported=False, bootloader_locked=True))
       and cm.auto_plan(dict(base, db=None, has_baseline=False)).startswith("🆕 tự thêm kho · 🧹 tự chuẩn bị")
       and "Gỡ lỗi USB" in cm.auto_plan(dict(base, usb_state="unauthorized"))
       and "ROM Tool" in cm.auto_plan(base, False))
    sam = dict(base, home="com.sec.android.app.launcher/.activities.LauncherActivity")
    ck("08/12b cột 'Màn chính' + công cụ tự khoá màn chính khi máy đã chuẩn bị mà đang ở màn Samsung (không đụng máy 🚫 Tắt / chưa chuẩn bị)",
       cm.home_text(base) == "✅ CloudBlue" and cm.home_text(sam).startswith("❌") and cm.need_home_lock(sam)
       and not cm.need_home_lock(base) and not cm.need_home_lock(dict(sam, has_baseline=False))
       and not cm.need_home_lock(dict(sam, db={"status": "off"})) and not cm.need_home_lock(dict(sam, busy="root"))
       and "dv.lock_home()" in CM and "self.home_lock_t" in CM)
except Exception as e:
    ck("nạp cai-may-that.pyw (không mở cửa sổ khi import)", False, repr(e))
SP = rd("windows/setup.ps1")
ck("setup.ps1 (ISO + cài tay) tải cai-may-that.pyw cùng realphone.py / bang-may-that.pyw",
   '"realphone.py"' in SP and '"bang-may-that.pyw", "cai-may-that.pyw")' in SP)
BM = rd("windows/bang-may-that.pyw")
ck("bảng máy thật có nút 🧰 Nhận diện & Cài máy", "🧰 Nhận diện & Cài máy" in BM and "cai-may-that.pyw" in BM)
ISO = rd("winpc/maychu/may-chu-iso.ps1")
ck("ISO chế độ máy thật đặt ROMTOOL_DIR = C:\\blue\\romtool (tự root khi cắm)", "Set-KV $confPath 'ROMTOOL_DIR' 'C:\\blue\\romtool'" in ISO)

# ============================================================== 5. còn thiếu gì + cách làm + điều khiển từ web (08/12 #6)
print("\n5. Còn thiếu gì + cách làm (web admin + công cụ) · nút điều khiển từ web")
B7 = dict(usb_state="device", model="SM_G930K", in_kho=True, has_baseline=True, home="vn.cloudblue.launcher/.Home", battery=80,
          oem_unlock="1", romtool_ok=True, rom_ok=True, rented_by=None)
c = realphone.device_checklist(B7)
ck("đủ điều kiện, chưa root → 1 việc: hệ thống tự root (không phải việc tay)", len(c["miss"]) == 1 and "tự root" in c["miss"][0]["t"] and "Màn chính CloudBlue" in c["ok"], c)
c = realphone.device_checklist(dict(B7, rom_ok=False, rom_dir=r"C:\blue\romtool\kho-rom"))
ck("thiếu ROM gốc → nói rõ mã máy + chỗ chép file", "Thiếu ROM gốc SM-G930K" in c["miss"][0]["t"] and r"C:\blue\romtool\kho-rom\SM-G930K" in c["miss"][0]["how"], c)
c = realphone.device_checklist(dict(B7, oem_unlock="0"))
ck("OEM unlock tắt → hướng dẫn bật trong Tùy chọn nhà phát triển", "Mở khoá OEM" in c["miss"][0]["t"] and "Tùy chọn nhà phát triển" in c["miss"][0]["how"], c)
c = realphone.device_checklist(dict(B7, battery=30))
ck("pin thấp → cắm sạc", "Pin 30%" in c["miss"][0]["t"], c)
c = realphone.device_checklist(dict(B7, romtool_ok=False))
ck("thiếu ROM Tool → chép vào C:\\blue\\romtool / ROMTOOL_DIR", "ROM Tool" in c["miss"][0]["t"] and "ROMTOOL_DIR" in c["miss"][0]["how"], c)
c = realphone.device_checklist(dict(B7, model="SM-G960U"))
ck("bản Mỹ → báo không root được + nên đổi bản nào", "KHÔNG root" in c["miss"][0]["t"] and "F-DS" in c["miss"][0]["how"], c)
c = realphone.device_checklist(dict(B7, rented_by="customer"))
ck("khách thật đang thuê → root sau khi trả", "khách thuê" in c["miss"][0]["t"], c)
c = realphone.device_checklist(dict(B7, home="com.sec.android.app.launcher/.X"))
ck("màn chính chưa CloudBlue → báo + nút Khoá màn chính", any("Màn chính chưa phải CloudBlue" in m["t"] for m in c["miss"]), c)
c = realphone.device_checklist(dict(B7, rooted=True, magisk=True))
ck("đủ root + Magisk + màn chính → done", c["done"] and "Đã root + Magisk" in c["ok"], c)
c = realphone.device_checklist({"usb_state": "unauthorized"})
ck("chưa cho phép USB → chỉ 1 việc: bấm Cho phép", len(c["miss"]) == 1 and "Cho phép" in c["miss"][0]["how"], c)
tdr = tempfile.mkdtemp(prefix="cbrom_")
os.makedirs(os.path.join(tdr, "kho-rom", "SM-G930K")); open(os.path.join(tdr, "kho-rom", "SM-G930K", "AP_G930KKKU3ETD2.tar.md5"), "w").close()
ck("rom_present: thấy AP_*.tar.md5 trong <ROM Tool>/kho-rom/<MODEL>/ (cả mã SM_G930K / G930K)",
   realphone.rom_present([tdr], "SM_G930K") and realphone.rom_present([os.path.join(tdr, "kho-rom")], "G930K") and not realphone.rom_present([tdr], "SM-G960F"))
import realtools
rq = os.path.join(tempfile.mkdtemp(prefix="cbreq_"), "logs", "real-req.json")
ck("real_req_add: chỉ nhận lock / root / prep / check + serial đúng dạng",
   realtools.real_req_add(rq, "ce0716077c864e1e03", "lock") and realtools.real_req_add(rq, "SER2", "root")
   and not realtools.real_req_add(rq, "SER2", "rm -rf") and not realtools.real_req_add(rq, "bad serial!", "lock"))
got = realtools.real_req_take(rq)
ck("real_req_take: lấy hết rồi xoá file", got == {"ce0716077c864e1e03": "lock", "SER2": "root"} and not os.path.exists(rq), got)
CPA = rd("cpapi.py")
ck("cpapi admin/real-act (chỉ admin) → realtools.real_req_add", 'act == "real-act"' in CPA and "real_req_add" in CPA
   and CPA.index('if not me["admin"]: return self.send_json(403') < CPA.index('act == "real-act"'))
fresh()
dq = {"i7": dict(d7, status="ready"), "ic": dict(d7, id="ic", serial="CUST", status="rented", phone_id="p-khach-that")}
cpd._rl["root_try"]["S7"] = time.time(); cpd._rl.setdefault("home_t", {})["S7"] = time.time()
jobs = []
with mock.patch("realtools.real_req_take", return_value={"S7": "root", "CUST": "prep"}), \
     mock.patch.object(cpd, "_real_admin_rent", side_effect=lambda d: d.get("phone_id") == ADMIN_PID), \
     mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: jobs.append((sr, what)) or True):
    cpd._real_take_reqs(dq)
ck("yêu cầu web « root » → bỏ chờ 6 giờ (lượt sau tự root) · « prep » máy KHÁCH THẬT đang thuê → từ chối",
   "S7" not in cpd._rl["root_try"] and ("CUST", "prep") not in jobs, (cpd._rl["root_try"], jobs))
jobs = []
with mock.patch("realtools.real_req_take", return_value={"S7": "prep"}), \
     mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: jobs.append((sr, what)) or True):
    cpd._real_take_reqs(dq)
ck("« prep » máy trong kho → chuẩn bị lại ngay", jobs == [("S7", "prep")], jobs)
pub = []
fake_dev = mock.Mock(); fake_dev.root_state.return_value = "none"; fake_dev._get_home.return_value = "vn.cloudblue.launcher/.Home"
cpd._rl.setdefault("chk_last", {}).clear()
with mock.patch.object(cpd, "real_devobj", return_value=fake_dev), mock.patch.object(cpd, "real_list", return_value={"S7": {"model": "SM-G930K", "state": "device"}}), \
     mock.patch.object(cpd, "real_adb", return_value=(0, "1\n", "")), mock.patch.object(cpd, "_romtool_ok", return_value=True), \
     mock.patch.object(cpd, "_rbase_get", return_value={"baseline": {"x": 1}}), \
     mock.patch.object(cpd, "_real_set", side_effect=lambda did, body, cond="": pub.append(body)):
    cpd._real_publish_check(dict(d7, status="ready"), "S7"); cpd._real_publish_check(dict(d7, status="ready"), "S7")
inf = json.loads(pub[0]["info"]) if pub else {}
ck("cloudphoned đăng real_devices.info (miss / ok / done / at) · không đổi thì không ghi lại",
   len(pub) == 1 and inf.get("v") == 1 and isinstance(inf.get("miss"), list) and inf.get("at") and inf.get("node") == "win99", pub)
ck("_real_set cắt note ≤ 300 ký tự (cột note ≤ 300 → 400 mất cả lần ghi)", 'body["note"][:299]' in CPD)
ck("công cụ: khung « Còn thiếu gì & cách làm » dùng chung realphone.device_checklist",
   "def tool_checklist(" in CM and "_rp.device_checklist(st)" in CM and "self.miss_txt" in CM)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
