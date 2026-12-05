# -*- coding: utf-8 -*-
"""Bộ kiểm thử thuần cho tính năng tự root máy thật mới (cloudphoned.py + windows/realphone.py).
Chạy: python3 .github/win-check/test_autoroot.py
KHÔNG chạy adb / ROM Tool / Odin / mạng thật — chỉ nạp mô-đun với conf tạm + mock Popen."""
import importlib.util
import json
import os
import re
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
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:500])


def load_cloudphoned(home_dir, extra_conf=""):
    path = os.path.join(ROOT, "cloudphoned.py")
    os.makedirs(os.path.join(home_dir, "redroid"), exist_ok=True)
    os.makedirs(os.path.join(home_dir, "logs"), exist_ok=True)
    conf_text = (
        "SUPABASE_URL=https://x.supabase.co\n"
        "SUPABASE_SERVICE_KEY=sb_secret_" + "b" * 35 + "\n"
        "PUBLIC_BASE=https://phone99.cloudblue.vn\n"
        "NODE_ID=win99\n"
        "EMU=none\n"
        "REAL=1\n"
        "REAL_AUTO=1\n"
        + extra_conf
    )
    with open(os.path.join(home_dir, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write(conf_text)

    spec = importlib.util.spec_from_file_location("cb_test_cpd_autoroot", path)
    mod = importlib.util.module_from_spec(spec)
    orig_eu = os.path.expanduser

    def fake_eu(p):
        s = os.fspath(p)
        if s == "~":
            return home_dir
        if s.startswith("~/") or s.startswith("~\\"):
            return os.path.join(home_dir, s[2:])
        return orig_eu(p)

    with mock.patch.object(os.path, "expanduser", side_effect=fake_eu), \
         mock.patch.object(subprocess, "run", side_effect=AssertionError("không được gọi subprocess.run lúc import")), \
         mock.patch.object(subprocess, "Popen", side_effect=AssertionError("không được gọi subprocess.Popen lúc import")):
        spec.loader.exec_module(mod)
    return mod


def _fresh_rl():
    return {
        "busy": {},
        "lock": threading.Lock(),
        "slept": set(),
        "prep_try": {},
        "add_try": {},
        "rooting": None,
        "root_try": {},
        "root_chk": {},
        "root_warned": set(),
    }


def _make_fake_popen(script_fn, capture_box):
    """Tạo Popen giả chạy script_fn(cmd, env, status_path, cancel_path) -> exit_code trong luồng nền."""
    class FakeProc:
        def __init__(self, cmd, cwd=None, env=None, stdout=None, stderr=None):
            self.cmd = list(cmd)
            self.cwd = cwd
            self.env = dict(env or {})
            self.returncode = None
            self.killed = False
            capture_box["cmd"] = self.cmd
            capture_box["cwd"] = cwd
            capture_box["env"] = self.env
            capture_box["proc"] = self

            st_idx = self.cmd.index("--status")
            self.status_path = self.cmd[st_idx + 1]
            self.cancel_path = self.status_path + ".cancel"
            self._th = threading.Thread(target=self._run, daemon=True)
            self._th.start()

        def _run(self):
            try:
                rc = script_fn(self.cmd, self.env, self.status_path, self.cancel_path, self)
                if self.returncode is None:
                    self.returncode = int(rc)
            except Exception:
                if self.returncode is None:
                    self.returncode = 1

        def poll(self):
            return self.returncode

        def kill(self):
            self.killed = True
            if self.returncode is None:
                self.returncode = -9

        def wait(self, timeout=None):
            self._th.join(timeout=timeout or 2.0)
            return self.returncode

    return FakeProc


with tempfile.TemporaryDirectory(prefix="cb_ar_test_") as td:
    rt_dir = os.path.join(td, "romtool")
    os.makedirs(rt_dir, exist_ok=True)
    with open(os.path.join(rt_dir, "romtool.py"), "w", encoding="utf-8") as f:
        f.write("# fake romtool\n")
    repo_dir = os.path.join(td, "kho-rom")
    os.makedirs(repo_dir, exist_ok=True)

    cpd = load_cloudphoned(td, f"ROM_REPO={repo_dir}\nAUTO_ROOT_WAIT_H=3\n")

    # ===================================================================== 1. Cấu hình & cb-gen
    print("== 1. Cấu hình AUTO_ROOT, ROMTOOL_DIR, cb-gen, banner")
    src = open(os.path.join(ROOT, "cloudphoned.py"), encoding="utf-8").read()
    m_gen = re.search(r"# cb-gen:\s*(\d+)", src)
    ck("cb-gen của cloudphoned.py >= 2026120504",
       bool(m_gen) and int(m_gen.group(1)) >= 2026120504, m_gen and m_gen.group(1))
    ck("tự dò ROMTOOL_DIR ở HOME/romtool, đọc ROM_REPO và AUTO_ROOT_WAIT_H",
       cpd.AUTO_ROOT is True and cpd.ROMTOOL_DIR == rt_dir and cpd.ROM_REPO == repo_dir and cpd.AUTO_ROOT_WAIT_H == 3.0,
       (cpd.AUTO_ROOT, cpd.ROMTOOL_DIR, cpd.ROM_REPO, cpd.AUTO_ROOT_WAIT_H))
    ck("_rl có đủ khoá rooting / root_try / root_chk / root_warned",
       all(k in cpd._rl for k in ("rooting", "root_try", "root_chk", "root_warned")), list(cpd._rl.keys()))
    ck("dòng khởi động BẬT in đúng ROM Tool",
       "máy thật: tự root máy mới = BẬT" in cpd.real_root_banner() and rt_dir in cpd.real_root_banner(),
       cpd.real_root_banner())

    # ===================================================================== 2. Bảng quyết định real_root_decide
    print("\n== 2. Bảng quyết định real_root_decide()")
    t_now = 1_765_000_000.0
    d_new = {"id": "dev-1", "serial": "SER_NEW_S10", "status": "new", "phone_id": None, "label": "Galaxy S10 · S10"}
    sv_s10 = {"state": "device", "model": "SM_G973F"}
    sv_s9 = {"state": "device", "model": "SM-G960F"}
    sv_s7 = {"state": "device", "model": "g930fd"}
    sv_s20 = {"state": "device", "model": "SM-G980F"}

    rl = _fresh_rl()
    ck("máy mới chưa root (S10) đủ điều kiện → 'root'",
       cpd.real_root_decide(d_new, sv_s10, "none", t_now, rl, True, True) == "root")
    ck("máy mới chưa root (S9 / S7) → 'root'",
       cpd.real_root_decide(d_new, sv_s9, "none", t_now, rl, True, True) == "root"
       and cpd.real_root_decide(d_new, sv_s7, "none", t_now, rl, True, True) == "root")

    # S10 đã root (như R58M24VYL5W) KHÔNG BAO GIỜ bị root lại
    d_s10_rooted = {"id": "dev-s10", "serial": "R58M24VYL5W", "status": "new", "phone_id": None}
    ck("máy S10 đã root (root_state='root') → 'prep' (KHÔNG root lại)",
       cpd.real_root_decide(d_s10_rooted, sv_s10, "root", t_now, rl, True, True) == "prep")
    ck("máy có Magisk nhưng chưa su (root_state='magisk_no_root') → 'prep'",
       cpd.real_root_decide(d_new, sv_s10, "magisk_no_root", t_now, rl, True, True) == "prep")
    ck("mẫu không hỗ trợ (S20 / Pixel / rỗng) → 'prep'",
       cpd.real_root_decide(d_new, sv_s20, "none", t_now, rl, True, True) == "prep"
       and cpd.real_root_decide(d_new, {"model": "Pixel 6"}, "none", t_now, rl, True, True) == "prep"
       and cpd.real_root_decide(d_new, {}, "none", t_now, rl, True, True) == "prep")

    # Trạng thái ready / rented / maint / off / có phone_id / có ảnh gốc
    ck("máy status='ready' → 'prep' (KHÔNG tự root)",
       cpd.real_root_decide({**d_new, "status": "ready"}, sv_s10, "none", t_now, rl, True, True) == "prep")
    ck("máy status='rented' → 'wait' (KHÔNG đụng)",
       cpd.real_root_decide({**d_new, "status": "rented"}, sv_s10, "none", t_now, rl, True, True) == "wait")
    ck("máy có phone_id → 'wait' (KHÔNG đụng)",
       cpd.real_root_decide({**d_new, "phone_id": "order-1"}, sv_s10, "none", t_now, rl, True, True) == "wait")
    ck("máy đã có ảnh gốc (baseline) → 'wait' (KHÔNG root lại)",
       cpd.real_root_decide({**d_new, "baseline": {"model": "SM-G973F"}}, sv_s10, "none", t_now, rl, True, True) == "wait")
    ck("máy status='off' hoặc 'maint' → 'wait' (KHÔNG đụng)",
       cpd.real_root_decide({**d_new, "status": "off"}, sv_s10, "none", t_now, rl, True, True) == "wait"
       and cpd.real_root_decide({**d_new, "status": "maint"}, sv_s10, "none", t_now, rl, True, True) == "wait")

    # AUTO_ROOT=0 / thiếu ROM Tool / đang root máy khác / chờ 6 giờ
    ck("auto_root=False → 'prep'",
       cpd.real_root_decide(d_new, sv_s10, "none", t_now, rl, False, True) == "prep")
    ck("không có ROM Tool: lần đầu → 'warn_no_tool', đã báo → 'prep' (hàm thuần không tự sửa rl)",
       cpd.real_root_decide(d_new, sv_s10, "none", t_now, rl, True, False) == "warn_no_tool"
       and d_new["serial"] not in rl["root_warned"])
    rl["root_warned"].add(d_new["serial"])
    ck("không có ROM Tool: sau khi đã báo → 'prep'",
       cpd.real_root_decide(d_new, sv_s10, "none", t_now, rl, True, False) == "prep")

    rl2 = _fresh_rl()
    rl2["rooting"] = "OTHER_PHONE"
    ck("đang root máy khác (rl['rooting'] != None) → 'wait'",
       cpd.real_root_decide(d_new, sv_s10, "none", t_now, rl2, True, True) == "wait")

    rl3 = _fresh_rl()
    rl3["root_try"][d_new["serial"]] = t_now - (5 * 3600 + 59 * 60)
    ck("lần thử trước chưa đủ 6 giờ → 'wait' (không thử lại)",
       cpd.real_root_decide(d_new, sv_s10, "none", t_now, rl3, True, True) == "wait")
    rl3["root_try"][d_new["serial"]] = t_now - (6 * 3600 + 1)
    ck("lần thử trước đã quá 6 giờ → 'root'",
       cpd.real_root_decide(d_new, sv_s10, "none", t_now, rl3, True, True) == "root")

    # ===================================================================== 3. real_do_root: mã 0 → gọi real_do_prep + env CB_ADB
    print("\n== 3. real_do_root(): mã 0, mã 4, blocker human=True, admin huỷ (.cancel), CB_ADB")
    cpd.AUTO_ROOT_POLL_S = 0.02
    cpd.AUTO_ROOT_DEV_POLL_S = 0.05

    def _run_case_ok():
        notes = []
        notifs = []
        preps = []
        cap = {}

        def script_ok(cmd, env, st_path, cancel_path, proc):
            with open(st_path, "w", encoding="utf-8") as sf:
                json.dump({
                    "serial": "SER_OK", "pid": 1234, "phase": "prepare_ap", "step_i": 1,
                    "msg": "Đang vá AP_magisk…", "blockers": [], "done": False, "ok": None, "exit": None,
                }, sf, ensure_ascii=False)
            time.sleep(0.06)
            with open(st_path, "w", encoding="utf-8") as sf:
                json.dump({
                    "serial": "SER_OK", "pid": 1234, "phase": "done", "step_i": 5,
                    "msg": "✅ XONG — root OK (Magisk 31.1).", "blockers": [], "done": True, "ok": True, "exit": 0,
                }, sf, ensure_ascii=False)
            return 0

        d = {"id": "id-ok", "serial": "SER_OK", "status": "new", "phone_id": None, "label": "Galaxy S10 · OK"}
        with mock.patch.object(subprocess, "Popen", side_effect=_make_fake_popen(script_ok, cap)), \
             mock.patch.object(cpd, "_real_set", side_effect=lambda did, body, cond="": notes.append((did, body, cond))), \
             mock.patch.object(cpd, "notify", side_effect=lambda m: notifs.append(m)), \
             mock.patch.object(cpd, "real_do_prep", side_effect=lambda dd, s: preps.append((dd["id"], s))), \
             mock.patch.object(cpd, "real_devs", return_value={"id-ok": d}), \
             mock.patch.object(cpd.shutil, "which", return_value="/usr/bin/adb-test"):
            cpd.real_do_root(d, "SER_OK")

        ck("mã 0: gọi real_do_prep đúng máy và giải phóng _rl['rooting']",
           preps == [("id-ok", "SER_OK")] and cpd._rl["rooting"] is None, (preps, cpd._rl["rooting"]))
        ck("mã 0: cập nhật note tiến độ và note hoàn tất '✅ Đã tự root (Magisk) — đang chuẩn bị máy'",
           any("🔓 Tự root 1/5:" in n[1].get("note", "") for n in notes)
           and any(n[1].get("note") == "✅ Đã tự root (Magisk) — đang chuẩn bị máy" and n[2] == "&status=eq.new" for n in notes),
           notes)
        ck("mã 0: có gửi notify thành công",
           any("đã tự root" in m.lower() for m in notifs), notifs)
        ck("env truyền CB_ADB + PYTHONIOENCODING=utf-8 và lệnh có --auto-headless, --repo, --max-wait-s",
           cap["env"].get("CB_ADB") == "/usr/bin/adb-test"
           and cap["env"].get("PYTHONIOENCODING") == "utf-8"
           and "--auto-headless" in cap["cmd"]
           and "--repo" in cap["cmd"] and repo_dir in cap["cmd"]
           and "--max-wait-s" in cap["cmd"] and "10800" in cap["cmd"],
           (cap["cmd"], cap["env"].get("CB_ADB")))

    _run_case_ok()

    def _run_case_exit4_and_blockers():
        notes = []
        notifs = []
        preps = []
        cap = {}

        def script_fail4(cmd, env, st_path, cancel_path, proc):
            # Ghi JSON hỏng 1 lượt để kiểm chứng bỏ qua an toàn
            with open(st_path, "w", encoding="utf-8") as sf:
                sf.write("{broken json")
            time.sleep(0.03)
            # Ghi blocker locked lặp lại 2 lần + thêm blocker non-human + blocker rom
            for _ in range(2):
                with open(st_path, "w", encoding="utf-8") as sf:
                    json.dump({
                        "serial": "SER_WAIT4", "pid": 2222, "phase": "wait", "step_i": 0,
                        "msg": "Đang chờ mở khoá bootloader…",
                        "blockers": [
                            {"code": "locked", "msg": "Hãy mở khoá bootloader trên máy", "human": True},
                            {"code": "internal_info", "msg": "Không báo Telegram", "human": False},
                        ],
                        "done": False, "ok": None, "exit": None,
                    }, sf, ensure_ascii=False)
                time.sleep(0.04)
            with open(st_path, "w", encoding="utf-8") as sf:
                json.dump({
                    "serial": "SER_WAIT4", "pid": 2222, "phase": "err", "step_i": 0,
                    "msg": "Hết thời gian chờ tự động — máy vẫn chưa đủ điều kiện để nạp.",
                    "blockers": [
                        {"code": "locked", "msg": "Hãy mở khoá bootloader trên máy", "human": True},
                        {"code": "rom", "msg": "Thiếu ROM gốc trong kho", "human": True},
                    ],
                    "done": True, "ok": False, "exit": 4,
                }, sf, ensure_ascii=False)
            return 4

        d = {"id": "id-4", "serial": "SER_WAIT4", "status": "new", "phone_id": None, "label": "Galaxy S10 · W4"}
        cpd._rl["root_try"].pop("SER_WAIT4", None)
        with mock.patch.object(subprocess, "Popen", side_effect=_make_fake_popen(script_fail4, cap)), \
             mock.patch.object(cpd, "_real_set", side_effect=lambda did, body, cond="": notes.append((did, body, cond))), \
             mock.patch.object(cpd, "notify", side_effect=lambda m: notifs.append(m)), \
             mock.patch.object(cpd, "real_do_prep", side_effect=lambda dd, s: preps.append(s)), \
             mock.patch.object(cpd, "real_devs", return_value={"id-4": d}):
            cpd.real_do_root(d, "SER_WAIT4")

        locked_notifs = [m for m in notifs if "cần bạn: Hãy mở khoá bootloader" in m]
        rom_notifs = [m for m in notifs if "cần bạn: Thiếu ROM gốc" in m]
        non_human_notifs = [m for m in notifs if "Không báo Telegram" in m]
        ck("blocker human=True: notify ĐÚNG 1 lần cho mỗi code, không báo blocker human=False",
           len(locked_notifs) == 1 and len(rom_notifs) == 1 and len(non_human_notifs) == 0, notifs)
        ck("mã 4: ghi note lỗi '⚠ Tự root chưa xong:', lưu _rl['root_try'], KHÔNG gọi real_do_prep, giải phóng rooting",
           any(n[1].get("note", "").startswith("⚠ Tự root chưa xong:") and "Hết thời gian chờ" in n[1]["note"] for n in notes)
           and "SER_WAIT4" in cpd._rl["root_try"]
           and preps == []
           and cpd._rl["rooting"] is None,
           (notes, cpd._rl["root_try"], preps))

    _run_case_exit4_and_blockers()

    def _run_case_admin_cancel():
        notes = []
        notifs = []
        cap = {}
        seen_cancel = {"ok": False}

        def script_wait_cancel(cmd, env, st_path, cancel_path, proc):
            t0 = time.time()
            while time.time() - t0 < 2.0:
                if os.path.exists(cancel_path):
                    seen_cancel["ok"] = True
                    with open(st_path, "w", encoding="utf-8") as sf:
                        json.dump({
                            "serial": "SER_CANC", "pid": 3333, "phase": "cancelled", "step_i": 0,
                            "msg": "Đã huỷ chế độ tự động theo yêu cầu.",
                            "blockers": [], "done": True, "ok": False, "exit": 3,
                        }, sf, ensure_ascii=False)
                    return 3
                time.sleep(0.02)
            return 1

        d_start = {"id": "id-c", "serial": "SER_CANC", "status": "new", "phone_id": None, "label": "Galaxy S9 · CANC"}
        d_off = {**d_start, "status": "off"}
        with mock.patch.object(subprocess, "Popen", side_effect=_make_fake_popen(script_wait_cancel, cap)), \
             mock.patch.object(cpd, "_real_set", side_effect=lambda did, body, cond="": notes.append((did, body, cond))), \
             mock.patch.object(cpd, "notify", side_effect=lambda m: notifs.append(m)), \
             mock.patch.object(cpd, "real_devs", return_value={"id-c": d_off}), \
             mock.patch.object(cpd, "real_list", return_value={}):
            cpd.real_do_root(d_start, "SER_CANC")

        ck("admin đổi trạng thái sang 'off' → tạo file .cancel và ROM Tool thoát mã 3",
           seen_cancel["ok"] is True and cpd._rl["rooting"] is None, seen_cancel)

    _run_case_admin_cancel()

    def _run_case_no_cancel_when_adb_missing():
        """Máy vào Download mode (adb không thấy) tuyệt đối KHÔNG được tạo file .cancel."""
        cap = {}
        saw_cancel = {"flag": False}

        def script_dl_mode(cmd, env, st_path, cancel_path, proc):
            for _ in range(6):
                if os.path.exists(cancel_path):
                    saw_cancel["flag"] = True
                time.sleep(0.02)
            with open(st_path, "w", encoding="utf-8") as sf:
                json.dump({
                    "serial": "SER_DL", "pid": 4444, "phase": "done", "step_i": 5,
                    "msg": "OK", "blockers": [], "done": True, "ok": True, "exit": 0,
                }, sf, ensure_ascii=False)
            return 0

        d = {"id": "id-dl", "serial": "SER_DL", "status": "new", "phone_id": None, "label": "Galaxy S10 · DL"}
        with mock.patch.object(subprocess, "Popen", side_effect=_make_fake_popen(script_dl_mode, cap)), \
             mock.patch.object(cpd, "_real_set"), \
             mock.patch.object(cpd, "notify"), \
             mock.patch.object(cpd, "real_do_prep"), \
             mock.patch.object(cpd, "real_devs", return_value={"id-dl": d}), \
             mock.patch.object(cpd, "real_list", return_value={}):
            cpd.real_do_root(d, "SER_DL")
        ck("máy ở Download mode (adb không thấy) KHÔNG tạo file .cancel", saw_cancel["flag"] is False)

    _run_case_no_cancel_when_adb_missing()

    # ---- 05/12 (Claude, nghiệm thu): 3 ca bổ sung
    ck("root_state='unknown' (adb chập chờn) → 'wait' (KHÔNG đem đi root)",
       cpd.real_root_decide({"id": "u1", "serial": "SER_U", "status": "new", "phone_id": None}, {"state": "device", "model": "SM-G973F"},
                            "unknown", 1_765_000_000.0, _fresh_rl(), True, True) == "wait")

    def _run_case_no_cancel_when_web_empty():
        cap = {}; saw = {"flag": False}
        def script_web_empty(cmd, env, st_path, cancel_path, proc):
            for _ in range(15):
                if os.path.exists(cancel_path): saw["flag"] = True
                time.sleep(0.02)
            with open(st_path, "w", encoding="utf-8") as sf:
                json.dump({"serial": "SER_WEB", "pid": 5555, "phase": "done", "step_i": 5, "msg": "OK", "blockers": [],
                           "done": True, "ok": True, "exit": 0}, sf, ensure_ascii=False)
            return 0
        d = {"id": "id-web", "serial": "SER_WEB", "status": "new", "phone_id": None, "label": "Galaxy S10 · WEB"}
        with mock.patch.object(subprocess, "Popen", side_effect=_make_fake_popen(script_web_empty, cap)), \
             mock.patch.object(cpd, "_real_set"), mock.patch.object(cpd, "notify"), mock.patch.object(cpd, "real_do_prep"), \
             mock.patch.object(cpd, "real_devs", return_value={}), mock.patch.object(cpd, "real_list", return_value={}):
            cpd.real_do_root(d, "SER_WEB")
        ck("web lỗi / kho đọc ra rỗng giữa chừng → KHÔNG tạo file .cancel (không huỷ nhầm lúc đang nạp)", saw["flag"] is False)

    _run_case_no_cancel_when_web_empty()

    def _run_case_exit5_retry_soon():
        notes = []; cap = {}
        def script_busy(cmd, env, st_path, cancel_path, proc):
            with open(st_path, "w", encoding="utf-8") as sf:
                json.dump({"serial": "SER_B5", "pid": 6666, "phase": "err", "step_i": 0, "msg": "Máy SER_B5 đang được tiến trình khác (PID 1) tự root.",
                           "blockers": [], "done": True, "ok": False, "exit": 5}, sf, ensure_ascii=False)
            return 5
        d = {"id": "id-b5", "serial": "SER_B5", "status": "new", "phone_id": None, "label": "Galaxy S10 · B5"}
        cpd._rl["root_try"].pop("SER_B5", None)
        t_before = time.time()
        with mock.patch.object(subprocess, "Popen", side_effect=_make_fake_popen(script_busy, cap)), \
             mock.patch.object(cpd, "_real_set", side_effect=lambda did, body, cond="": notes.append((did, body, cond))), \
             mock.patch.object(cpd, "notify"), mock.patch.object(cpd, "real_do_prep"), \
             mock.patch.object(cpd, "real_devs", return_value={"id-b5": d}):
            cpd.real_do_root(d, "SER_B5")
        tr = cpd._rl["root_try"].get("SER_B5", 0)
        nxt = tr + 6 * 3600 - t_before
        ck("mã 5 (tiến trình ROM Tool khác đang root máy này) → ghi '🔓 Chờ lượt tự root', ~10 phút sau xem lại (không chờ 6 giờ)",
           any(n[1].get("note", "").startswith("🔓 Chờ lượt tự root") for n in notes) and 500 <= nxt <= 700, (notes, nxt))

    _run_case_exit5_retry_soon()

    # ===================================================================== 4. real_tick & real_auto_tick bảo vệ máy đang root
    print("\n== 4. real_tick() & real_auto_tick(): bảo vệ máy đang root + warn_no_tool 1 lần")
    d_rooting = {"id": "id-rt", "serial": "SER_BUSY_ROOT", "status": "rented", "phone_id": "p-x", "label": "S10 · RT"}
    rt_notifs = []
    rt_adb = []
    cpd._rl["busy"]["SER_BUSY_ROOT"] = "root"
    try:
        with mock.patch.object(cpd, "real_list", return_value={}), \
             mock.patch.object(cpd, "real_devs", return_value={"id-rt": d_rooting}), \
             mock.patch.object(cpd, "real_adb", side_effect=lambda *a, **kw: rt_adb.append(a) or (0, "", "")), \
             mock.patch.object(cpd, "notify", side_effect=lambda m: rt_notifs.append(m)), \
             mock.patch.object(cpd, "sb", return_value=[]):
            cpd.real_tick()
        ck("real_tick() bỏ qua máy đang busy=='root' (không gọi adb, không báo mất kết nối)",
           rt_notifs == [] and rt_adb == [], (rt_notifs, rt_adb))
    finally:
        cpd._rl["busy"].pop("SER_BUSY_ROOT", None)

    # warn_no_tool trong real_auto_tick: báo 1 lần rồi chạy prep như cũ
    d_nt = {"id": "id-nt", "serial": "SER_NOTOOL", "status": "new", "phone_id": None, "label": "Galaxy S10 · NT"}
    nt_jobs = []
    nt_notes = []
    nt_notifs = []
    cpd._rl["root_chk"]["SER_NOTOOL"] = ("none", time.time())
    cpd._rl["root_warned"].discard("SER_NOTOOL")
    cpd._rl["prep_try"].pop("SER_NOTOOL", None)
    with mock.patch.object(cpd, "_romtool_ok", return_value=False), \
         mock.patch.object(cpd, "_rbase_get", return_value={}), \
         mock.patch.object(cpd, "_real_set", side_effect=lambda did, body, cond="": nt_notes.append(body)), \
         mock.patch.object(cpd, "notify", side_effect=lambda m: nt_notifs.append(m)), \
         mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: nt_jobs.append((sr, what)) or True):
        cpd.real_auto_tick({"SER_NOTOOL": {"state": "device", "model": "SM_G973F"}}, {"id-nt": d_nt})
        # Lượt 2: đã cảnh báo rồi → không báo lại nữa
        cpd._rl["prep_try"].pop("SER_NOTOOL", None)
        cpd.real_auto_tick({"SER_NOTOOL": {"state": "device", "model": "SM_G973F"}}, {"id-nt": d_nt})
    ck("thiếu ROM Tool trong real_auto_tick: báo 1 lần + vẫn chạy prep như cũ",
       len(nt_notifs) == 1 and len(nt_notes) == 1 and "ROMTOOL_DIR" in nt_notes[0].get("note", "")
       and nt_jobs == [("SER_NOTOOL", "prep"), ("SER_NOTOOL", "prep")],
       (nt_notifs, nt_notes, nt_jobs))

    # ---- 05/12 15:01 (Claude): cbguard — chặn tắt nguồn · CPU/GPU ≤ 85% · gỡ khi admin đặt 🚫 Tắt
    ck("cbguard mặc định BẬT, REAL_PERF_PCT=85 và đã truyền sang realphone",
       cpd.REAL_GUARD is True and cpd.REAL_PERF_PCT == 85 and cpd.realphone.GUARD_ON is True and cpd.realphone.PERF_PCT == 85)
    g_jobs = []
    d_rent = {"id": "id-g1", "serial": "SER_G1", "status": "rented", "phone_id": "ph-1", "label": "S10 · G1"}
    d_off = {"id": "id-g2", "serial": "SER_G2", "status": "off", "phone_id": None, "label": "S10 · G2"}
    seen_g = {"SER_G1": {"state": "device", "model": "SM-G973F"}, "SER_G2": {"state": "device", "model": "SM-G973F"}}
    with mock.patch.object(cpd, "_rbase_get", return_value={"baseline": {"model": "SM-G973F"}}), \
         mock.patch.object(cpd, "_site_data", return_value={}), \
         mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: g_jobs.append((sr, what)) or True):
        cpd._rl["guard_t"].clear(); cpd._rl["guard_off"].clear()
        cpd.real_auto_tick(seen_g, {"id-g1": d_rent, "id-g2": d_off})
        n1 = list(g_jobs)
        cpd.real_auto_tick(seen_g, {"id-g1": d_rent, "id-g2": d_off})     # lượt 2 ngay sau: không kiểm lại (10 phút / lần), không gỡ lại
    ck("cbguard: máy ĐANG THUÊ vẫn được kiểm / cài (10 phút 1 lần) · máy 🚫 Tắt → gỡ cbguard 1 lần",
       ("SER_G1", "guard") in n1 and ("SER_G2", "guard_off") in n1
       and g_jobs.count(("SER_G1", "guard")) == 1 and g_jobs.count(("SER_G2", "guard_off")) == 1, g_jobs)

    import realtools as _rt
    pxf = os.path.join(cpd.HOME, "logs", "real-proxy.json")
    _rt.real_px_store_set(pxf, "SER_PX", {"kind": "socks5", "host": "1.2.3.4", "port": 1080, "user": "u", "pass": "p"})
    _rt.real_px_store_set(pxf, "SER_KEEP", {"kind": "http", "host": "5.6.7.8", "port": 8080, "user": "", "pass": ""})
    class _DevW:
        def soft_wipe(self, *a, **k): raise RuntimeError("dừng sau bước xoá proxy")
    with mock.patch.object(cpd, "real_devobj", return_value=_DevW()), mock.patch.object(cpd, "_rbase_get", return_value={"baseline": {}}), \
         mock.patch.object(cpd, "_real_root", return_value=True):
        try: cpd.real_do_wipe({"id": "id-px", "serial": "SER_PX", "label": "S10 · PX"})
        except RuntimeError: pass
    ck("dọn máy sau lượt thuê → xoá proxy (có mật khẩu) đã lưu của khách trước, không đụng máy khác",
       _rt.real_px_store_get(pxf, "SER_PX") is None and (_rt.real_px_store_get(pxf, "SER_KEEP") or {}).get("host") == "5.6.7.8")

    # ---- 05/12 15:15 (Claude): % hiệu năng chỉnh trên web (settings.real_perf_pct) → realphone.PERF_PCT + kiểm lại cbguard mọi máy ngay
    def _pp(site, before_t=True):
        cpd.realphone.PERF_PCT = 85; cpd._rl["guard_t"].clear()
        if before_t: cpd._rl["guard_t"]["SER_G1"] = time.time()
        with mock.patch.object(cpd, "_site_data", return_value=site):
            cpd._real_perf_sync()
        return cpd.realphone.PERF_PCT, dict(cpd._rl["guard_t"])
    p70, gt70 = _pp({"real_perf_pct": 70})
    p_str, _ = _pp({"real_perf_pct": "90"})
    p_lo, _ = _pp({"real_perf_pct": 20})
    p_hi, _ = _pp({"real_perf_pct": 150})
    p_bad, gt_bad = _pp({"real_perf_pct": "abc"})
    p_none, _ = _pp({})
    ck("web đặt 70% → máy chủ áp 70% và kiểm lại cbguard mọi máy ngay (không đợi 10 phút)", p70 == 70 and gt70 == {}, (p70, gt70))
    ck("web: '90' → 90 · 20 → 50 (thấp nhất) · 150 → 100 · hỏng / chưa đặt → 85 của cloudphone.conf, không cài lại vô cớ",
       (p_str, p_lo, p_hi, p_bad, p_none) == (90, 50, 100, 85, 85) and "SER_G1" in gt_bad, (p_str, p_lo, p_hi, p_bad, p_none, gt_bad))
    j_sd = []
    with mock.patch.object(cpd, "sb", side_effect=lambda *a, **k: j_sd.append(a[1]) or [{"data": {"real_perf_pct": 75}}]):
        cpd._clean["site_t"] = time.time() - 61
        v75 = cpd.real_perf_pct()
    ck("máy chủ đọc % từ bảng settings (id=1) tối đa 1 phút / lần", v75 == 75 and any("settings?id=eq.1" in x for x in j_sd), (v75, j_sd))
    cpd.realphone.PERF_PCT = 85; cpd._clean["site_t"] = 0.0; cpd._clean["site"] = {}

    # Kiểm tài liệu hướng dẫn có mục Tự root máy mới
    guide_txt = open(os.path.join(ROOT, "windows", "HUONG-DAN-MAY-CHU-MAY-THAT.md"), encoding="utf-8").read()
    ck("HUONG-DAN-MAY-CHU-MAY-THAT.md có mục Tự root máy mới đủ cấu hình & chốt an toàn",
       all(tok in guide_txt for tok in (
           "Tự root máy mới", "AUTO_ROOT=0", "ROMTOOL_DIR", "ROM_REPO", "AUTO_ROOT_WAIT_H",
           "Mở khoá OEM", "Knox 0x1", "FRP", "kho ROM",
       )))

print(f"\nKẾT QUẢ test_autoroot: {OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
