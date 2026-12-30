# -*- coding: utf-8 -*-
"""22/12c · cbkeep — Tự mở lại app/game đang mở khi bị văng (sập hoặc bị giết ngầm), KHÔNG mở lại khi khách tự đóng.
Kiểm:
  (a) phonectl.CBKEEP_SH == realphone.CBKEEP_SH == nội dung windows/cbkeep.sh
  (b) Chạy thật sh windows/cbkeep.sh (CBKEEP_TEST=1) với 11 tình huống sự kiện Android 9–15 (+ pause, clone user)
  (c) cpapi.py và realphone/real_api.py hết `am kill-all` trong nhánh mở clone; REAL_SOFT_RESTART_SH vẫn còn; cdiag có ---KEEP
  (d) phonectl TUNE có set_sync_disabled_for_tests + max_phantom_processes + settings_enable_monitor_phantom_procs + KEEP_UP_SH;
      đường cmd_perms (grant_perms -> PERM_SH) có KEEP_UP_SH; realphone install_keep / remove_keep hoạt động
  (e) Đủ chuỗi MUST của phonectl.py và cpapi.py trong windows/sua-tat-ca.py + cb-gen >= 2026122201
Chạy: python .github/win-check/test_2212c_keepalive.py"""
import ast
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", str(extra)[:1500], flush=True)


def rd(*parts):
    return open(os.path.join(ROOT, *parts), encoding="utf-8").read()


def load_mod(name, *parts):
    path = os.path.join(ROOT, *parts)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def find_sh():
    sh = shutil.which("sh")
    if sh:
        return sh
    for cand in (r"C:\Program Files\Git\bin\sh.exe", r"C:\Program Files (x86)\Git\bin\sh.exe"):
        if os.path.isfile(cand):
            return cand
    return None


# Dùng HOME tạm sạch (không có CBKEEP=0) để nạp phonectl ổn định
_tmp_home = tempfile.mkdtemp(prefix="cb_2212c_home_")
_orig_blue = os.environ.get("BLUE_HOME")
os.environ["BLUE_HOME"] = _tmp_home

try:
    SH_FILE = os.path.join(ROOT, "windows", "cbkeep.sh")
    SH_SRC = rd("windows", "cbkeep.sh")
    pc = load_mod("phonectl_2212c", "windows", "phonectl.py")
    rp = load_mod("realphone_2212c", "windows", "realphone.py")
    CP_SRC = rd("cpapi.py")
    RA_SRC = rd("realphone", "real_api.py")
    PC_SRC = rd("windows", "phonectl.py")
    RP_SRC = rd("windows", "realphone.py")
    SUA_SRC = rd("windows", "sua-tat-ca.py")

    # ============================================================== (a) Đồng nhất CBKEEP_SH
    print("a. Đồng nhất windows/cbkeep.sh · phonectl.CBKEEP_SH · realphone.CBKEEP_SH")
    ck("windows/cbkeep.sh tồn tại và có CBKEEP_V=5 (30/12 · #132)", os.path.isfile(SH_FILE) and "\nCBKEEP_V=5\n" in SH_SRC)
    ck("phonectl.CBKEEP_V == realphone.KEEP_V == '5' (máy cloud + máy thật tự cài bản mới)", pc.CBKEEP_V == "5" and rp.KEEP_V == "5",
       (pc.CBKEEP_V, rp.KEEP_V))
    ck("windows/cbkeep.sh dùng kết thúc dòng LF (không CRLF)", b"\r\n" not in open(SH_FILE, "rb").read())
    ck("phonectl.CBKEEP_SH == nội dung windows/cbkeep.sh", pc.CBKEEP_SH == SH_SRC,
       (len(pc.CBKEEP_SH), len(SH_SRC)))
    ck("realphone.CBKEEP_SH == nội dung windows/cbkeep.sh", rp.CBKEEP_SH == SH_SRC,
       (len(rp.CBKEEP_SH), len(SH_SRC)))
    ck("cbkeep.sh thuần POSIX (không [[ ]], không local)",
       "[[" not in SH_SRC and not re.search(r"(?m)^\s*local\s+", SH_SRC))

    # ============================================================== (b) Chạy thật sh windows/cbkeep.sh
    print("\nb. Chạy thật sh windows/cbkeep.sh (CBKEEP_TEST=1)")
    SH = find_sh()
    if not SH:
        print("  BỎ QUA — máy không có sh / Git Bash")
    else:
        def run_case(events, pre_files=None, procs=None, sdk=None):
            d = tempfile.mkdtemp(prefix="cbkeep_t_")
            try:
                if pre_files:
                    for fn, content in pre_files.items():
                        open(os.path.join(d, fn), "w", encoding="utf-8", newline="\n").write(content)
                for pid_, cmd_ in (procs or {}).items():          # 22/12g: /proc giả (CBKEEP_PROC mặc định $D/proc khi thử)
                    adj_ = None
                    pst_ = None
                    if isinstance(cmd_, tuple): cmd_, adj_, pst_ = (cmd_ + (None,))[:3]     # 28/12 v3: (tên, oomAdj) → oom_score_adj giả; v5: thêm procState giả
                    os.makedirs(os.path.join(d, "proc", str(pid_)), exist_ok=True)
                    open(os.path.join(d, "proc", str(pid_), "cmdline"), "wb").write(cmd_.encode("utf-8") + b"\0")
                    if adj_ is not None:
                        open(os.path.join(d, "proc", str(pid_), "oom_score_adj"), "w", newline="\n").write(f"{adj_}\n")
                    if pst_ is not None:
                        open(os.path.join(d, "proc", str(pid_), "cb_pst"), "w", newline="\n").write(f"{pst_}\n")
                env = dict(os.environ, CBKEEP_TEST="1", CBKEEP_DIR=d.replace("\\", "/"))
                if sdk: env["CBKEEP_SDK"] = str(sdk)      # 30/12 v5: bản Android giả (đổi số TOP_SLEEPING)
                r = subprocess.run(
                    [SH, SH_FILE.replace("\\", "/")],
                    input="\n".join(events) + "\n",
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=env,
                    timeout=30,
                )
                log_p = os.path.join(d, "cbkeep.log")
                log_txt = open(log_p, encoding="utf-8").read() if os.path.isfile(log_p) else ""
                return r.returncode, r.stdout.strip().splitlines(), r.stderr.strip(), log_txt
            finally:
                shutil.rmtree(d, ignore_errors=True)

        # Kiểm cú pháp sh cho cbkeep.sh, TUNE, PERM_SH, KEEP_UP_SH, KEEP_OFF_SH, _KEEP_BOOT_SH
        for lbl, script in (
            ("windows/cbkeep.sh", SH_SRC),
            ("phonectl.KEEP_UP_SH", pc.KEEP_UP_SH),
            ("phonectl.KEEP_OFF_SH", pc.KEEP_OFF_SH),
            ("phonectl.TUNE", pc.TUNE),
            ("phonectl.PERM_SH", pc.PERM_SH),
            ("realphone._KEEP_BOOT_SH", rp._KEEP_BOOT_SH),
        ):
            chk = subprocess.run([SH, "-n"], input=script, capture_output=True, text=True, encoding="utf-8", timeout=20)
            ck(f"cú pháp POSIX sh hợp lệ: {lbl}", chk.returncode == 0, chk.stderr)

        # 1. Màn game + am_crash + proc_died adj 0 -> RELAUNCH (lý do sap)
        rc, out, err, lg = run_case([
            "1766402530.100  1483  2304 I wm_set_resumed_activity: [0,vn.skw.s09/.Main,resumeTopActivity]",
            "1766402531.300  1483  2304 I am_crash: [0,14312,vn.skw.s09,550026820,java.lang.RuntimeException,boom,Foo.java,12,0]",
            "1766402531.369  1483  2304 I am_proc_died: [0,14312,vn.skw.s09,0,2]",
        ])
        ck("1. màn game + am_crash + proc_died adj 0 → RELAUNCH (sap)",
           rc == 0 and out == ["RELAUNCH vn.skw.s09 0"] and "RELAUNCH vn.skw.s09 0 sap" in lg, (rc, out, err, lg))

        # 2. Màn game + proc_died adj 0, không crash/kill/finish -> RELAUNCH (lý do chet-ngam)
        rc, out, err, lg = run_case([
            "1766402530.100  1483  2304 I wm_set_resumed_activity: [0,com.x.game/.Main,resumeTopActivity]",
            "1766402532.000  1483  2304 I am_proc_died: [0,22222,com.x.game,0,2]",
        ])
        ck("2. màn game + proc_died adj 0 (không crash/kill/finish) → RELAUNCH (chet-ngam)",
           rc == 0 and out == ["RELAUNCH com.x.game 0"] and "RELAUNCH com.x.game 0 chet-ngam" in lg, (rc, out, err, lg))

        # 3. am_kill "remove task" + proc_died adj 905 -> SKIP
        rc, out, err, lg = run_case([
            "1766402531.300  1483  1319 I am_kill : [0,32362,com.rongkhoinguyen.game,905,remove task]",
            "1766402531.500  1483  1319 I am_proc_died: [0,32362,com.rongkhoinguyen.game,905,19]",
        ])
        ck("3. am_kill 'remove task' + proc_died adj 905 → SKIP",
           rc == 0 and len(out) == 1 and out[0].startswith("SKIP com.rongkhoinguyen.game "), (rc, out, err))

        # 4. Màn game + am_kill "stop com.x.game due to from pid 123" + proc_died adj 0 -> SKIP
        rc, out, err, lg = run_case([
            "1766402530.100  1483  1319 I wm_set_resumed_activity: [0,com.x.game/.Main,resumeTopActivity]",
            "1766402531.300  1483  1319 I am_kill : [0,11111,com.x.game,0,stop com.x.game due to from pid 123]",
            "1766402531.400  1483  1319 I am_proc_died: [0,11111,com.x.game,0,2]",
        ])
        ck("4. màn game + am_kill 'stop ... from pid 123' + proc_died adj 0 → SKIP kill:...",
           rc == 0 and out == ["SKIP com.x.game kill:stop com.x.game due to from pid 123"], (rc, out, err))

        # 5. wm_finish_activity app-request + proc_died adj 0 -> SKIP tu-thoat
        rc, out, err, lg = run_case([
            "1766402530.100  1483  1319 I wm_set_resumed_activity: [0,com.x.game/.Main,resumeTopActivity]",
            "1766402531.300  1483  1319 I wm_finish_activity: [0,229874515,79,com.x.game/.Main,app-request]",
            "1766402531.500  1483  1319 I am_proc_died: [0,11111,com.x.game,0,2]",
        ])
        ck("5. wm_finish_activity app-request + proc_died adj 0 → SKIP tu-thoat",
           rc == 0 and out == ["SKIP com.x.game tu-thoat"], (rc, out, err))

        # 6. proc_died adj 905 không phải màn trên cùng -> SKIP nen
        rc, out, err, lg = run_case([
            "1766402530.100  1483  1319 I wm_set_resumed_activity: [0,com.other.app/.Main,resumeTopActivity]",
            "1766402531.500  1483  1319 I am_proc_died: [0,44444,com.x.game,905,19]",
        ])
        ck("6. proc_died adj 905 không phải màn trên cùng → SKIP nen",
           rc == 0 and out == ["SKIP com.x.game nen"], (rc, out, err))

        # 7. Lần văng thứ 4 trong 600 s -> SKIP lap
        rc, out, err, lg = run_case([
            "1766402500.000  1483  1319 I wm_set_resumed_activity: [0,com.x.game/.Main,resumeTopActivity]",
            "1766402510.000  1483  1319 I am_proc_died: [0,1001,com.x.game,0,2]",
            "1766402610.000  1483  1319 I am_proc_died: [0,1002,com.x.game,0,2]",
            "1766402710.000  1483  1319 I am_proc_died: [0,1003,com.x.game,0,2]",
            "1766402810.000  1483  1319 I am_proc_died: [0,1004,com.x.game,0,2]",
        ])
        ck("7. lần văng thứ 4 trong 600 s → SKIP lap",
           rc == 0 and out == [
               "RELAUNCH com.x.game 0",
               "RELAUNCH com.x.game 0",
               "RELAUNCH com.x.game 0",
               "SKIP com.x.game lap",
           ], (rc, out, err))

        # 8. Tiến trình phụ com.x.game:remote -> không RELAUNCH
        rc, out, err, lg = run_case([
            "1766402530.100  1483  1319 I wm_set_resumed_activity: [0,com.x.game/.Main,resumeTopActivity]",
            "1766402531.500  1483  1319 I am_proc_died: [0,55555,com.x.game:remote,0,2]",
        ])
        ck("8. tiến trình phụ com.x.game:remote → không RELAUNCH",
           rc == 0 and not any(x.startswith("RELAUNCH") for x in out), (rc, out, err))

        # 9. com.android.systemui adj 0 -> không RELAUNCH
        rc, out, err, lg = run_case([
            "1766402531.500  1483  1319 I am_proc_died: [0,999,com.android.systemui,0,0]",
        ])
        ck("9. com.android.systemui adj 0 → không RELAUNCH",
           rc == 0 and not any(x.startswith("RELAUNCH") for x in out), (rc, out, err))

        # 10. Có .cbkeep_off -> không RELAUNCH
        rc, out, err, lg = run_case([
            "1766402530.100  1483  1319 I wm_set_resumed_activity: [0,com.x.game/.Main,resumeTopActivity]",
            "1766402531.500  1483  1319 I am_proc_died: [0,66666,com.x.game,0,2]",
        ], pre_files={".cbkeep_off": "1\n"})
        ck("10. có .cbkeep_off → không RELAUNCH",
           rc == 0 and not any(x.startswith("RELAUNCH") for x in out), (rc, out, err))

        # 11. Dạng Android 9 (3 trường) + đúng gói màn trên cùng -> RELAUNCH
        rc, out, err, lg = run_case([
            "1766402530.100  1483  1319 I am_set_resumed_activity: [0,com.old.game/.Main,resumeTopActivity]",
            "1766402531.500  1483  1319 I am_proc_died: [0,77777,com.old.game]",
        ])
        ck("11. Android 9 (3 trường) + đúng gói màn trên cùng → RELAUNCH",
           rc == 0 and out == ["RELAUNCH com.old.game 0"], (rc, out, err))

        # Thêm: .cbkeep_pause trong 120 s -> SKIP pause · clone user 10 -> RELAUNCH user 10
        rc, out, err, lg = run_case([
            "1766402531.500  1483  1319 I am_proc_died: [0,88888,com.x.game,0,2]",
        ], pre_files={".cbkeep_pause": "1766402500\n"})
        ck("bổ sung: .cbkeep_pause < 120 s → SKIP pause",
           rc == 0 and out == ["SKIP com.x.game pause"], (rc, out, err))

        rc, out, err, lg = run_case([
            "1766402530.100  1483  1319 I wm_set_resumed_activity: [10,com.x.game/.Main,resumeTopActivity]",
            "1766402531.500  1483  1319 I am_proc_died: [10,99999,com.x.game,0,2]",
        ])
        ck("bổ sung: hồ sơ clone user 10 → RELAUNCH com.x.game 10",
           rc == 0 and out == ["RELAUNCH com.x.game 10"], (rc, out, err))

        # 22/12 Tech Lead: văng Java — Android đã đưa màn chính lên + đẩy oomAdj lên 900 trước khi tiến trình chết hẳn → vẫn mở lại
        rc, out, err, lg = run_case([
            "1766402530.000  1483  1319 I wm_set_resumed_activity: [0,com.x.game/.Main,resumeTopActivity]",
            "1766402531.300  1483  2304 I am_crash: [0,14312,com.x.game,550026820,java.lang.NullPointerException,npe,Foo.java,12,0]",
            "1766402531.320  1483  1319 I wm_finish_activity: [0,1234,55,com.x.game/.Main,crashed]",
            "1766402531.350  1483  1319 I wm_set_resumed_activity: [0,app.lawnchair/.LawnchairLauncher,finish-top]",
            "1766402531.900  1483  1319 I am_proc_died: [0,14312,com.x.game,900,16]",
        ])
        ck("22/12: sập lúc đang mở (am_crash khi game ở màn trên cùng) dù proc_died adj 900 → RELAUNCH (sap)",
           rc == 0 and out == ["RELAUNCH com.x.game 0"] and "RELAUNCH com.x.game 0 sap" in lg, (rc, out, err, lg))
        # sập NGẦM (game không ở màn trên cùng, vd Roblox WorkManager chạy nền) → không mở lại
        rc, out, err, lg = run_case([
            "1766402530.000  1483  1319 I wm_set_resumed_activity: [0,app.lawnchair/.LawnchairLauncher,resumeTopActivity]",
            "1766402531.300  1483  2304 I am_crash: [0,14312,com.roblox.client,550026820,native crash,SIGSEGV,unknown,0,0]",
            "1766402531.900  1483  1319 I am_proc_died: [0,14312,com.roblox.client,905,19]",
        ])
        ck("22/12: sập ngầm (không ở màn trên cùng) + adj 905 → SKIP nen",
           rc == 0 and out == ["SKIP com.roblox.client nen"], (rc, out, err))
        # adj âm = tiến trình hệ thống thường trú (Android tự bật lại) → không mở lại, kể cả gói lạ
        rc, out, err, lg = run_case([
            "1766402531.500  1483  1319 I am_proc_died: [0,1500,com.vendor.persist,-800,0]",
            "1766402531.600  1483  1319 I am_proc_died: [0,1501,com.samsung.android.providers.context,0,2]",
        ])
        ck("22/12: adj âm (hệ thống thường trú) + gói com.samsung.* → không RELAUNCH",
           rc == 0 and not any(x.startswith("RELAUNCH") for x in out), (rc, out, err))
        # adj 905 nhưng sự kiện màn trên cùng (RES_PKG) vẫn là game (mất sự kiện về màn chính) → tin oomAdj, không mở lại
        rc, out, err, lg = run_case([
            "1766402530.000  1483  1319 I wm_set_resumed_activity: [0,com.x.game/.Main,resumeTopActivity]",
            "1766402531.900  1483  1319 I am_proc_died: [0,14312,com.x.game,905,19]",
        ])
        ck("22/12: có oomAdj 905 → tin oomAdj (chạy nền) dù RES_PKG = game → SKIP nen",
           rc == 0 and out == ["SKIP com.x.game nen"], (rc, out, err))

        # ---------- 22/12g · cbkeep v2: am_crash thật ghi [PID, user, gói] + hộp « đã dừng » giữ tiến trình (crash_hold)
        RS = "1766402530.000  1483  1319 I wm_set_resumed_activity: [0,com.x.game/.Main,resumeTopActivity]"
        CR_REAL = "1766402531.300  1483  2304 I am_crash: [14312,0,com.x.game,550026820,java.lang.NullPointerException,npe,Foo.java,12,0]"
        rc, out, err, lg = run_case([RS, CR_REAL,
            "1766402531.350  1483  1319 I wm_set_resumed_activity: [0,app.lawnchair/.LawnchairLauncher,finish-top]",
            "1766402531.900  1483  1319 I am_proc_died: [0,14312,com.x.game,900,16]"])
        ck("22/12g: dạng THẬT [PID,user,gói] sập lúc đang mở + proc_died adj 900 → RELAUNCH (sap) (v1 so nhầm PID với user → SKIP nen)",
           rc == 0 and out == ["RELAUNCH com.x.game 0"] and "RELAUNCH com.x.game 0 sap" in lg, (rc, out, err, lg))
        rc, out, err, lg = run_case([RS, CR_REAL, "1766402531.369  1483  2304 I am_proc_died: [0,14312,com.x.game,0,2]"])
        ck("22/12g: sập lần đầu (tiến trình chết ngay, /proc không còn) → chỉ 1 RELAUNCH (sap), crash_hold không làm gì",
           rc == 0 and out == ["RELAUNCH com.x.game 0"] and lg.count("RELAUNCH") == 1, (rc, out, err, lg))
        rc, out, err, lg = run_case([RS, CR_REAL], procs={14312: "com.x.game"})
        ck("22/12g: hộp « đã dừng » GIỮ tiến trình (đúng PID + gói, không có proc_died) → dừng gói + RELAUNCH (sap-hop)",
           rc == 0 and out == ["HOLD com.x.game 0", "RELAUNCH com.x.game 0"] and "RELAUNCH com.x.game 0 sap-hop" in lg, (rc, out, err, lg))
        rc, out, err, lg = run_case([RS, CR_REAL,
            "1766402534.500  1483  1319 I am_kill : [0,14312,com.x.game,0,stop com.x.game due to from pid 999]",
            "1766402534.600  1483  1319 I am_proc_died: [0,14312,com.x.game,0,2]"], procs={14312: "com.x.game"})
        ck("22/12g: sau khi crash_hold dừng gói (am_kill stop CỦA cbkeep + proc_died) → app mới đã chạy → SKIP da-chay, không mở lần 2",
           rc == 0 and out == ["HOLD com.x.game 0", "RELAUNCH com.x.game 0", "SKIP com.x.game da-chay"], (rc, out, err, lg))
        # đo thật MuMu A15 22/12 22:57: sập lại 5 s sau khi crash_hold mở lại → v2 đầu tiên SKIP « kill:stop … » (nhầm am_kill của chính cbkeep là khách đóng)
        EV_OWN = [RS, "1766402533.000  1483  1319 I am_kill : [0,14312,com.x.game,900,stop com.x.game due to from pid 4779,193428]",
                  "1766402536.000  1483  2304 I am_crash: [14400,0,com.x.game,550026820,java.lang.NullPointerException,npe,Foo.java,12,0]",
                  "1766402536.050  1483  1319 I am_proc_died: [0,14400,com.x.game,0,2]"]
        rc, out, err, lg = run_case(EV_OWN, pre_files={".cbk_fs": "com.x.game 1766402531\n"})
        ck("22/12g: am_kill « stop <gói> » do CHÍNH cbkeep (dấu .cbk_fs ≤ 10 s) → sập ngay sau đó vẫn mở lại (sap)",
           rc == 0 and out == ["RELAUNCH com.x.game 0"] and "RELAUNCH com.x.game 0 sap" in lg, (rc, out, err, lg))
        rc, out, err, lg = run_case(EV_OWN, pre_files={".cbk_fs": "com.other.app 1766402531\n"})
        ck("22/12g: dấu .cbk_fs của gói KHÁC → am_kill stop vẫn là khách đóng → SKIP kill",
           rc == 0 and len(out) == 1 and out[0].startswith("SKIP com.x.game kill:stop com.x.game"), (rc, out, err))
        rc, out, err, lg = run_case(EV_OWN, pre_files={".cbk_fs": "com.x.game 1766402400\n"})
        ck("22/12g: dấu .cbk_fs cũ (> 10 s) → am_kill stop là khách đóng → SKIP kill",
           rc == 0 and len(out) == 1 and out[0].startswith("SKIP com.x.game kill:stop com.x.game"), (rc, out, err))
        rc, out, err, lg = run_case([RS, CR_REAL], procs={14312: "com.other.app"})
        ck("22/12g: PID đã thuộc tiến trình khác → không dừng / không mở", rc == 0 and out == [], (rc, out, err))
        rc, out, err, lg = run_case([RS, CR_REAL], procs={14312: "com.x.game"}, pre_files={".cbkeep_pause": "1766402520\n"})
        ck("22/12g: crash_hold theo .cbkeep_pause < 120 s → SKIP pause", rc == 0 and out == ["SKIP com.x.game pause"], (rc, out, err))
        rc, out, err, lg = run_case([RS, CR_REAL], procs={14312: "com.x.game"},
                                    pre_files={".cbk_hist": "1766402100 com.x.game\n1766402200 com.x.game\n1766402300 com.x.game\n"})
        ck("22/12g: crash_hold đã mở lại 3 lần / 600 s → SKIP lap", rc == 0 and out == ["SKIP com.x.game lap"], (rc, out, err))
        rc, out, err, lg = run_case([
            "1766402530.000  1483  1319 I wm_set_resumed_activity: [0,app.lawnchair/.LawnchairLauncher,resumeTopActivity]",
            "1766402531.300  1483  2304 I am_crash: [14312,0,com.x.game,550026820,native crash,SIGSEGV,unknown,0,0]"], procs={14312: "com.x.game"})
        ck("22/12g: app NGẦM sập (không ở màn trên cùng) dù tiến trình còn → không đụng", rc == 0 and out == [], (rc, out, err))
        rc, out, err, lg = run_case([
            "1766402530.000  1483  1319 I wm_set_resumed_activity: [10,com.x.game/.Main,resumeTopActivity]",
            "1766402531.300  1483  2304 I am_crash: [14312,10,com.x.game,550026820,java.lang.RuntimeException,boom,Foo.java,12,0]"], procs={14312: "com.x.game"})
        ck("22/12g: hồ sơ clone user 10 → HOLD + RELAUNCH com.x.game 10", rc == 0 and out == ["HOLD com.x.game 10", "RELAUNCH com.x.game 10"], (rc, out, err))
        rc, out, err, lg = run_case([RS, "1766402531.300  1483  2304 I am_crash: [0,14312,com.x.game,550026820,java.lang.RuntimeException,boom,Foo.java,12,0]"],
                                    procs={14312: "com.x.game"})
        ck("22/12g: dạng cũ [user,PID,gói] vẫn nhận → HOLD + RELAUNCH", rc == 0 and out == ["HOLD com.x.game 0", "RELAUNCH com.x.game 0"], (rc, out, err))
        ck("22/12g: chạy thật — crash_hold dừng gói bằng am force-stop --user rồi mở bằng start_pkg (chung với nhánh am_proc_died), chạy nền </dev/null",
           'am force-stop --user "$3" "$2"' in SH_SRC and SH_SRC.count("start_pkg \"") == 2
           and 'crash_hold "$_cpid" "$_c" "$CRASH_USR" "$now" </dev/null >/dev/null 2>&1 &' in SH_SRC
           and "hide_error_dialogs" not in SH_SRC)

        # ---------- 28/12 · cbkeep v3 (#99/#100): Roblox / bản nhân App Cloner chạy nhiều tab cửa sổ nhỏ
        RZ = "1766402500.000  1483  1319 I wm_set_resumed_activity: [{u},{p}/com.roblox.client.ActivityNativeMain,resumeTopActivity]"
        RES_A = RZ.format(u=0, p="free.nokaA")
        RES_B = RZ.format(u=0, p="free.nokaB")
        RES_C10 = RZ.format(u=10, p="free.nokaC")
        WIN_A = "  Window #2 Window{1a2b3c u0 free.nokaA/com.roblox.client.ActivityNativeMain}:\n"
        WIN_B = "  Window #3 Window{4d5e6f u0 free.nokaB/com.roblox.client.ActivityNativeMain}:\n"
        # 1. tab B đang hiện (đã lên màn), tab A đang được chọn → B chết vis+2 (adj 102) → mở lại (v2: SKIP nen)
        rc, out, err, lg = run_case([RES_B, RES_A, "1766402531.500  1483  1319 I am_proc_died: [0,21001,free.nokaB,102,2]"])
        ck("v3: tab cửa sổ nhỏ ĐANG HIỆN chết ở oomAdj 102 (vis+2) → RELAUNCH (v2 bỏ qua « nen »)",
           rc == 0 and out == ["RELAUNCH free.nokaB 0"] and "RELAUNCH free.nokaB 0 chet-ngam" in lg, (rc, out, err, lg))
        # 2. adj 150 nhưng gói CHƯA từng lên màn (VD bàn phím / dịch vụ được app khác giữ) → vẫn SKIP nen
        rc, out, err, lg = run_case([RES_A, "1766402531.500  1483  1319 I am_proc_died: [0,21002,com.vendor.keyboard,150,4]"])
        ck("v3: adj 150 của gói chưa từng lên màn (bàn phím / dịch vụ) → SKIP nen",
           rc == 0 and out == ["SKIP com.vendor.keyboard nen"], (rc, out, err))
        # 3. tiến trình được App Cloner dựng lại (pidof thấy) nhưng KHÔNG còn cửa sổ → vẫn mở lại
        rc, out, err, lg = run_case([RES_B, RES_A, "1766402531.500  1483  1319 I am_proc_died: [0,21003,free.nokaB,103,2]"],
                                    pre_files={"wins": WIN_A}, procs={21050: "free.nokaB"})
        ck("v3: App Cloner tự dựng lại tiến trình (pidof còn) mà mất cửa sổ → RELAUNCH (v2: SKIP da-chay)",
           rc == 0 and out == ["RELAUNCH free.nokaB 0"], (rc, out, err, lg))
        # 4. còn cửa sổ của đúng gói + user → da-chay
        rc, out, err, lg = run_case([RES_B, RES_A, "1766402531.500  1483  1319 I am_proc_died: [0,21004,free.nokaB,103,2]"],
                                    pre_files={"wins": WIN_A + WIN_B}, procs={21051: "free.nokaB"})
        ck("v3: tiến trình mới + CÒN cửa sổ đúng gói / user → SKIP da-chay",
           rc == 0 and out == ["SKIP free.nokaB da-chay"], (rc, out, err))
        # 5. cửa sổ là của user KHÁC (bản chính u0 còn, bản clone u10 chết) → mở lại bản clone u10
        rc, out, err, lg = run_case([RES_C10, "1766402530.000  1483  1319 I wm_set_resumed_activity: [0,free.nokaC/com.roblox.client.ActivityNativeMain,resumeTopActivity]",
                                     "1766402531.500  1483  1319 I am_proc_died: [10,21005,free.nokaC,102,2]"],
                                    pre_files={"wins": "  Window #1 Window{777 u0 free.nokaC/com.roblox.client.ActivityNativeMain}:\n"},
                                    procs={21052: "free.nokaC"})
        ck("v3: bản chính u0 còn cửa sổ, bản clone u10 (đang hiện) chết → RELAUNCH free.nokaC 10",
           rc == 0 and out == ["RELAUNCH free.nokaC 10"], (rc, out, err))
        # 6. khách đóng cửa sổ nhỏ bằng nút X / vuốt ở Đa nhiệm (am_kill remove task) → KHÔNG mở lại
        rc, out, err, lg = run_case([RES_B, RES_A,
                                     "1766402531.300  1483  1319 I am_kill : [0,21006,free.nokaB,102,remove task]",
                                     "1766402531.400  1483  1319 I am_proc_died: [0,21006,free.nokaB,102,2]"])
        ck("v3: khách đóng tab cửa sổ nhỏ (am_kill « remove task ») → SKIP kill:remove task",
           rc == 0 and out == ["SKIP free.nokaB kill:remove task"], (rc, out, err))
        # 7. tab đã bị khách đóng (am_kill) rồi tiến trình dịch vụ nền chết sau đó ở adj 150 → không mở lại (đã bỏ khỏi SEEN)
        rc, out, err, lg = run_case([RES_B, RES_A,
                                     "1766402531.300  1483  1319 I am_kill : [0,21007,free.nokaB,905,remove task]",
                                     "1766402600.000  1483  1319 I am_proc_died: [0,21070,free.nokaB,150,4]"])
        ck("v3: khách đã đóng tab, về sau dịch vụ nền của gói chết ở adj 150 → SKIP nen",
           rc == 0 and out[-1:] == ["SKIP free.nokaB nen"], (rc, out, err))
        # 8. trần 3 lần / 600 s tính RIÊNG từng user: u0 đã 3 lần (sổ cũ « lúc gói ») → u10 vẫn mở lại; u0 lần 4 → lap
        old_hist = "1766402400 free.nokaC\n1766402410 free.nokaC\n1766402420 free.nokaC\n"
        rc, out, err, lg = run_case([RES_C10, "1766402530.000  1483  1319 I wm_set_resumed_activity: [0,free.nokaC/com.roblox.client.ActivityNativeMain,resumeTopActivity]",
                                     "1766402531.500  1483  1319 I am_proc_died: [10,21008,free.nokaC,0,2]",
                                     "1766402541.500  1483  1319 I am_proc_died: [0,21009,free.nokaC,0,2]"],
                                    pre_files={".cbk_hist": old_hist})
        ck("v3: sổ mở lại theo gói + user, đọc sổ cũ « lúc gói » = user 0 → u10 RELAUNCH, u0 (đã 3 lần) SKIP lap",
           rc == 0 and out == ["RELAUNCH free.nokaC 10", "SKIP free.nokaC lap"], (rc, out, err))
        # 9. lúc cbkeep khởi động: tab đang có cửa sổ (khách mở trước khi cbkeep chạy) = đã lên màn
        rc, out, err, lg = run_case(["1766402531.500  1483  1319 I am_proc_died: [0,21010,free.nokaB,101,2]"],
                                    pre_files={"wins": WIN_A + WIN_B})
        ck("v3: tab có cửa sổ từ trước khi cbkeep chạy (đọc dumpsys window lúc khởi động) chết adj 101 → RELAUNCH",
           rc == 0 and out == ["RELAUNCH free.nokaB 0"], (rc, out, err))
        # 10. tab đang hiện (không phải app được chọn) sập lần 2 → hộp « đã dừng » giữ tiến trình → crash_hold (oomAdj lúc sập 102)
        rc, out, err, lg = run_case([RES_B, RES_A,
                                     "1766402531.300  1483  2304 I am_crash: [21011,0,free.nokaB,550026820,native crash,SIGSEGV,unknown,0,0]"],
                                    procs={21011: ("free.nokaB", 102)})
        ck("v3: tab đang hiện (không được chọn) sập + hộp « đã dừng » giữ tiến trình → HOLD + RELAUNCH (sap-hop)",
           rc == 0 and out == ["HOLD free.nokaB 0", "RELAUNCH free.nokaB 0"] and "RELAUNCH free.nokaB 0 sap-hop" in lg, (rc, out, err, lg))
        # 11. app đã lên màn trước đó nhưng giờ chạy NỀN (oomAdj 905 lúc sập) → không crash_hold, proc_died 905 → SKIP nen
        rc, out, err, lg = run_case([RES_B, RES_A,
                                     "1766402531.300  1483  2304 I am_crash: [21012,0,free.nokaB,550026820,native crash,SIGSEGV,unknown,0,0]",
                                     "1766402531.900  1483  1319 I am_proc_died: [0,21012,free.nokaB,905,19]"],
                                    procs={21012: ("free.nokaB", 905)})
        ck("v3: gói từng lên màn nhưng sập lúc chạy NỀN (adj 905) → không HOLD, SKIP nen",
           rc == 0 and out == ["SKIP free.nokaB nen"], (rc, out, err))
        # 12. tab đang hiện sập (adj lúc sập 102) — crash_hold lo (khi thử tiến trình vẫn còn lúc kiểm) → proc_died adj 900 sau đó KHÔNG mở lần 2
        rc, out, err, lg = run_case([RES_B, RES_A,
                                     "1766402531.300  1483  2304 I am_crash: [21013,0,free.nokaB,550026820,java.lang.IllegalStateException,x,Foo.java,1,0]",
                                     "1766402531.900  1483  1319 I am_proc_died: [0,21013,free.nokaB,900,16]"],
                                    procs={21013: ("free.nokaB", 102)})
        ck("v3: tab đang hiện sập → 1 lần HOLD + RELAUNCH, proc_died adj 900 ngay sau (đã có app mới) → SKIP da-chay, không mở lần 2",
           rc == 0 and out == ["HOLD free.nokaB 0", "RELAUNCH free.nokaB 0", "SKIP free.nokaB da-chay"] and lg.count("RELAUNCH") == 1, (rc, out, err, lg))
        # 12b. tab đang hiện sập, tiến trình chết ngay (không bị giữ) → Android đẩy adj 900 trước khi chết hẳn → vẫn mở lại (sap)
        rc, out, err, lg = run_case([RES_B, RES_A,
                                     "1766402531.300  1483  2304 I am_crash: [21014,0,free.nokaB,550026820,java.lang.IllegalStateException,x,Foo.java,1,0]",
                                     "1766402531.900  1483  1319 I am_proc_died: [0,21014,free.nokaB,900,16]"],
                                    procs={21014: ("free.nokaZ", 102)})
        ck("v3: tab đang hiện sập (adj lúc sập 102) rồi Android đẩy adj 900 trước khi chết → RELAUNCH (sap)",
           rc == 0 and out == ["RELAUNCH free.nokaB 0"] and "RELAUNCH free.nokaB 0 sap" in lg, (rc, out, err, lg))
        # 13. cú pháp: sổ mở lại ghi 3 cột « lúc gói user »
        ck("v3: sổ .cbk_hist ghi « lúc gói user »", "printf '%s %s %s\\n' \"$now\" \"$_proc\" \"$_usr\" >> \"$HISTF\"" in SH_SRC)

        # ---------- 29/12 · cbkeep v4 (#131/#132): dạng sự kiện Samsung + « Đóng tất cả » + khoá Google Play. Dòng lấy từ máy thật S9+ / S10.
        M10 = "{t}  4472  6494 I am_set_resumed_activity: [0,{c},minimalResumeActivityLocked]"
        def m10(t, c): return M10.format(t=t, c=c)
        # 1. S9+ (Android 10): 8 ô, ô 4 là số lạ 3..7, ô 5 mới là oomAdj → app chạy nền chết KHÔNG bật lên
        rc, out, err, lg = run_case([
            m10("1798562040.000", "com.vng.vltkm/com.xgsdk.client.api.splash.XGSplashActivity"),
            "1798562075.750  4472  6493 I am_proc_died: [0,32398,com.taptap.global,4,900,11,398,1268]",
            "1798562193.694  4472  6349 I am_proc_died: [0,841,com.riotgames.league.wildriftvn,4,915,20,250,1184]"])
        ck("v4: Samsung A10 (8 ô) app nền chết oomAdj 900 / 915 → SKIP nen (v1–v3 đọc ô 4 = 4 → bật app lên đè màn khách)",
           rc == 0 and out == ["SKIP com.taptap.global nen", "SKIP com.riotgames.league.wildriftvn nen"], (rc, out, err))
        # 2. S9+: game ĐANG MỞ chết (oomAdj 0) → vẫn mở lại
        rc, out, err, lg = run_case([
            m10("1798562040.000", "com.vng.vltkm/.Main"),
            "1798562100.000  4472  6349 I am_proc_died: [0,30425,com.vng.vltkm,3,0,2,505,981]"])
        ck("v4: Samsung A10 (8 ô) game đang mở chết oomAdj 0 → RELAUNCH", rc == 0 and out == ["RELAUNCH com.vng.vltkm 0"], (rc, out, err))
        # 3. S9+: tiến trình Samsung khởi động sẵn (App Booster, oomAdj 250) tự thoát → KHÔNG bật game lên
        rc, out, err, lg = run_case(["1798562523.383  4472  6494 I am_proc_died: [0,9860,com.HoYoverse.Planet,4,250,9,144,1358]"])
        ck("v4: Samsung khởi động sẵn game (oomAdj 250) rồi tiến trình thoát → SKIP nen", rc == 0 and out == ["SKIP com.HoYoverse.Planet nen"], (rc, out, err))
        # 4. S10 (Android 12): 7 ô, oomAdj vẫn ô 4
        rc, out, err, lg = run_case([
            "1798562600.000  5719 12295 I wm_set_resumed_activity: [0,com.x.game/.Main,resumeTopActivity]",
            "1798562649.451  5719 12295 I am_proc_died: [0,13008,com.y.app,999,19,280,3949]",
            "1798562650.451  5719 12295 I am_proc_died: [0,13009,com.x.game,0,2,280,3949]"])
        ck("v4: Samsung A12 (7 ô) → oomAdj ô 4: nền 999 → SKIP nen · đang mở 0 → RELAUNCH",
           rc == 0 and out == ["SKIP com.y.app nen", "RELAUNCH com.x.game 0"], (rc, out, err))
        # 5. « Đóng tất cả »: nhiều am_kill liền nhau rồi mới tới các proc_died → không app nào tự mở lại
        ten = ["com.taptap.global", "com.riotgames.league.wildriftvn", "com.miHoYo.GenshinImpact.vn", "com.vng.playtogether", "com.vng.vltkm"]
        ev = [m10("1798560980.%03d" % (i * 100), g + "/.Main") for i, g in enumerate(ten)]
        ev += ["1798560990.%03d  4472  5401 I am_kill : [0,%d,%s,%d,remove task]" % (100 + i, 9000 + i, g, 0 if i == 4 else 100) for i, g in enumerate(ten)]
        ev += ["1798560990.%03d  4472  5401 I am_proc_died: [0,%d,%s,4,%d,2,300,900]" % (500 + i * 50, 9000 + i, g, 0 if i == 4 else 100) for i, g in enumerate(ten)]
        rc, out, err, lg = run_case(ev)
        ck("v4: « Đóng tất cả » 5 app (am_kill ×5 rồi proc_died ×5) → cả 5 SKIP kill:remove task (v3 chỉ nhớ app cuối, mở lại 4 app)",
           rc == 0 and out == [f"SKIP {g} kill:remove task" for g in ten], (rc, out, err))
        # 5b. cùng việc trên dạng 5 ô (cloud phone MuMu), 3 tab cửa sổ nhỏ đang hiện
        ev = [RES_A, RES_B, "1766402531.300  1483  1319 I am_kill : [0,31001,free.nokaA,0,remove task]",
              "1766402531.310  1483  1319 I am_kill : [0,31002,free.nokaB,100,remove task]",
              "1766402531.400  1483  1319 I am_proc_died: [0,31001,free.nokaA,0,2]",
              "1766402531.450  1483  1319 I am_proc_died: [0,31002,free.nokaB,100,2]"]
        rc, out, err, lg = run_case(ev)
        ck("v4: cloud phone đóng 2 tab cùng lúc → không tab nào tự mở lại",
           rc == 0 and out == ["SKIP free.nokaA kill:remove task", "SKIP free.nokaB kill:remove task"], (rc, out, err))
        # 5c. nhớ đúng user: đóng bản clone u10 không làm bản chính u0 bị coi là khách đóng
        rc, out, err, lg = run_case([RES_A, "1766402531.300  1483  1319 I am_kill : [10,31003,free.nokaA,0,remove task]",
                                     "1766402531.400  1483  1319 I am_proc_died: [0,31004,free.nokaA,0,2]"])
        ck("v4: đóng bản clone u10, bản chính u0 văng → RELAUNCH bản chính", rc == 0 and out == ["RELAUNCH free.nokaA 0"], (rc, out, err))
        # 5d. đúng PID: nhả bộ nhớ lâu (12 s) vẫn là khách đóng; PID khác sau 12 s = lần mở mới bị văng → mở lại
        KILL_A = "1766402531.300  1483  1319 I am_kill : [0,31005,free.nokaA,0,remove task]"
        rc, out, err, lg = run_case([RES_A, KILL_A, "1766402543.400  1483  1319 I am_proc_died: [0,31005,free.nokaA,0,2]"])
        rc2, out2, err2, lg2 = run_case([RES_A, KILL_A, RES_A.replace("1766402500", "1766402538"), "1766402543.400  1483  1319 I am_proc_died: [0,31099,free.nokaA,0,2]"])
        ck("v4: đúng PID bị đóng chết sau 12 s → SKIP kill · mở lại rồi văng (PID khác, > 5 s) → RELAUNCH",
           out == ["SKIP free.nokaA kill:remove task"] and out2 == ["RELAUNCH free.nokaA 0"], (out, out2, err, err2))
        # 6. Game có khoá Google Play, bản cài không từ Play (nhật ký thật 23:42 trên S9+): hộp báo rồi tự thoát → KHÔNG mở lại
        PV = "com.HoYoverse.PlanetVn"; LICA = PV + "/com.pairip.licensecheck.LicenseActivity"; GAME = PV + "/com.mihoyo.combosdk.ComboSDKActivity"
        rc, out, err, lg = run_case([
            m10("1798562585.180", GAME), m10("1798562587.641", LICA),
            m10("1798562588.863", "com.android.vending/com.google.android.finsky.activities.MainActivityPrivate"),
            "1798562588.873  4472  5289 I am_finish_activity: [0,145718664,72," + GAME + ",finish-and-remove-task]",
            "1798562588.875  4472  5289 I am_finish_activity: [0,95425891,72," + LICA + ",finish-and-remove-task]",
            "1798562588.963  4472  6519 I am_proc_died: [0,11122," + PV + ",6,0,2,509,996]"])
        ck("v4: hộp « Tải ứng dụng này xuống từ Play » rồi game tự đóng (finish-and-remove-task) → SKIP tu-thoat (v3 mở lại 3 lần)",
           rc == 0 and out == [f"SKIP {PV} tu-thoat"], (rc, out, err))
        rc, out, err, lg = run_case([m10("1798562620.409", GAME), m10("1798562622.052", LICA),
                                     "1798562623.668  4472  6349 I am_proc_died: [0,12952," + PV + ",5,199,2,523,981]"])
        ck("v4: màn kiểm quyền com.pairip.* rồi tiến trình thoát, không có dòng finish → SKIP play",
           rc == 0 and out == [f"SKIP {PV} play"], (rc, out, err))
        rc, out, err, lg = run_case(["1766402520.000  1483  1319 I wm_set_resumed_activity: [0," + LICA + ",resumeTopActivity]",
                                     "1766402531.400  1483  1319 I am_proc_died: [0,501," + PV + ",0,2]"])
        ck("v4: cùng việc trên cloud phone (wm_*, 5 ô) → SKIP play", rc == 0 and out == [f"SKIP {PV} play"], (rc, out, err))
        rc, out, err, lg = run_case([m10("1798562620.409", GAME), m10("1798562622.052", LICA), m10("1798562624.000", GAME),
                                     "1798562700.000  4472  6349 I am_proc_died: [0,12953," + PV + ",5,0,2,523,981]"])
        ck("v4: được cấp quyền (vào lại màn game) rồi văng thật → vẫn RELAUNCH", rc == 0 and out == [f"RELAUNCH {PV} 0"], (rc, out, err))
        rc, out, err, lg = run_case([m10("1798562620.409", GAME), m10("1798562622.052", LICA), m10("1798562630.000", "com.x.game/.Main"),
                                     "1798562640.000  4472  6349 I am_proc_died: [0,12954,com.x.game,5,0,2,523,981]"])
        ck("v4: màn kiểm quyền của game khác không ảnh hưởng app đang mở → RELAUNCH com.x.game", rc == 0 and out == ["RELAUNCH com.x.game 0"], (rc, out, err))
        # 7. app khách đang mở bị văng ngay sau khi app KHÁC bị đóng → vẫn mở lại
        rc, out, err, lg = run_case([RS, "1766402531.000  1483  1319 I am_kill : [0,601,com.other.app,905,remove task]",
                                     "1766402531.100  1483  1319 I am_proc_died: [0,601,com.other.app,905,19]",
                                     "1766402532.000  1483  1319 I am_proc_died: [0,602,com.x.game,0,2]"])
        ck("v4: đóng app khác, game đang mở văng ngay sau → SKIP app khác + RELAUNCH game",
           rc == 0 and out == ["SKIP com.other.app kill:remove task", "RELAUNCH com.x.game 0"], (rc, out, err))

        # ---------- 30/12 · cbkeep v5 (#132): Android bật ngầm tiến trình app (việc nền / nhận tin) → oomAdj 0 nhưng KHÔNG phải app đang mở.
        PG = "com.HoYoverse.Planet"
        # 1. nhật ký thật S9+ 00:30:11: JobScheduler bật game, game tự tắt → v4 mở game lên, hộp Google Play đè màn khách
        rc, out, err, lg = run_case([
            m10("1798562040.000", "app.lawnchair/.LawnchairLauncher"),
            "1798565411.864  4472  5097 I am_proc_died: [0,17245," + PG + ",26,0,11,428,2377]"])
        ck("v5: S9+ game bị bật ngầm chạy việc nền (oomAdj 0, procState 11) rồi tự tắt → SKIP nen (v4 mở lên đè màn khách)",
           rc == 0 and out == [f"SKIP {PG} nen"], (rc, out, err))
        # 2. app từng mở rồi về màn chính, chết lúc chạy việc nền / nhận tin → cũng không bật lên (đủ 3 dạng ô)
        XR = "com.x.game/.Main"; HM = "app.lawnchair/.LawnchairLauncher"
        for ten_, sdk_, ra_, dong in (
            ("S9+ Android 10 nhận tin (12)", 29, m10, "1798562200.000  4472  6349 I am_proc_died: [0,30425,com.x.game,3,0,12,505,981]"),
            ("S10 Android 12 việc nền (10)", 31, None, "1798562200.000  5719 12295 I am_proc_died: [0,13009,com.x.game,0,10,280,3949]"),
            ("MuMu Android 12 nhận tin (11)", 32, None, "1798562200.000  1483  1319 I am_proc_died: [0,13009,com.x.game,0,11]"),
            ("MuMu Android 9 việc nền (9)", 28, m10, "1798562200.000  1483  1319 I am_proc_died: [0,13009,com.x.game,0,9]"),
            ("dịch vụ nổi vừa rời màn (oomAdj 50, procState 4)", 32, None, "1798562200.000  1483  1319 I am_proc_died: [0,13009,com.x.game,50,4]"),
            ("tiến trình app khác đang gọi nhờ (oomAdj 100, procState 3)", 32, None, "1798562200.000  1483  1319 I am_proc_died: [0,13009,com.x.game,100,3]")):
            mr = ra_ or (lambda t, c: "%s  1483  1319 I wm_set_resumed_activity: [0,%s,resumeTopActivity]" % (t, c))
            rc, out, err, lg = run_case([mr("1798562040.000", XR), mr("1798562100.000", HM), dong], sdk=sdk_)
            ck(f"v5: đã về màn chính, app chết lúc chạy ngầm — {ten_} → SKIP nen", rc == 0 and out == ["SKIP com.x.game nen"], (rc, out, err))
        # 3. app ĐANG MỞ chết → vẫn mở lại trên cả 3 dạng ô; màn đang tắt (TOP_SLEEPING, số khác nhau theo Android) cũng vậy
        for ten_, sdk_, dong in (
            ("S9+ màn tắt (13)", 29, "1798562200.000  4472  6349 I am_proc_died: [0,30425,com.x.game,3,0,13,505,981]"),
            ("S10 màn tắt (12)", 31, "1798562200.000  5719 12295 I am_proc_died: [0,13009,com.x.game,0,12,280,3949]"),
            ("MuMu Android 9 màn tắt (11)", 28, "1798562200.000  1483  1319 I am_proc_died: [0,13009,com.x.game,0,11]"),
            ("MuMu Android 15 (2)", 35, "1798562200.000  1483  1319 I am_proc_died: [0,13009,com.x.game,0,2]"),
            ("Android cũ không ghi procState", 28, "1798562200.000  1483  1319 I am_proc_died: [0,13009,com.x.game,0]")):
            rc, out, err, lg = run_case([m10("1798562040.000", XR), dong], sdk=sdk_)
            ck(f"v5: game đang mở bị văng — {ten_} → RELAUNCH", rc == 0 and out == ["RELAUNCH com.x.game 0"], (rc, out, err))
        # 4. sập (am_crash) trong lúc chạy ngầm, khách đang ở app khác → không bật lên; sập lúc đang mở → vẫn mở lại dù Android đã hạ trạng thái
        CR0 = "1798562199.900  1483  1319 I am_crash: [13009,0,com.x.game,0,java.lang.NullPointerException,null,A.java,1]"
        rc, out, err, lg = run_case([m10("1798562040.000", XR), m10("1798562100.000", HM), CR0,
                                     "1798562200.000  1483  1319 I am_proc_died: [0,13009,com.x.game,0,10]"],
                                    procs={13009: ("com.x.game", 0, 10)}, sdk=32)
        rc2, out2, err2, lg2 = run_case([m10("1798562040.000", XR), CR0, "1798562200.000  1483  1319 I am_proc_died: [0,13009,com.x.game,0,10]"], sdk=32)
        rc3, out3, err3, lg3 = run_case([m10("1798562040.000", XR), CR0, "1798562200.000  1483  1319 I am_proc_died: [0,13009,com.x.game,500,10]"], sdk=32)
        ck("v5: sập lúc chạy ngầm (đang ở màn chính) → SKIP nen · sập lúc đang mở → RELAUNCH dù procState đã đổi (2 kiểu)",
           out == ["SKIP com.x.game nen"] and out2 == ["RELAUNCH com.x.game 0"] and out3 == ["RELAUNCH com.x.game 0"], (out, out2, out3, err, err2, err3))
        # 5. tab cửa sổ nhỏ đang hiện sập lần 2 (hộp « đã dừng » giữ tiến trình) → vẫn được dừng + mở lại (procState 2)
        rc, out, err, lg = run_case([m10("1798562040.000", XR), m10("1798562100.000", "com.y.game/.Main"), CR0],
                                    procs={13009: ("com.x.game", 102, 2)}, sdk=32)
        ck("v5: tab nhỏ đang hiện (procState 2) sập lần 2 → HOLD + RELAUNCH như v3", rc == 0 and out == ["HOLD com.x.game 0", "RELAUNCH com.x.game 0"], (rc, out, err))
        ck("v5: đọc procState bằng dumpsys activity processes, có đường lùi khi không đọc được",
           "dumpsys activity processes \"$2\"" in SH_SRC and "on_screen \"$_ps\" || continue" in SH_SRC and "on_screen \"$_pst\" || _on=0" in SH_SRC)

    # ============================================================== (c) cpapi.py & real_api.py
    print("\nc. cpapi.py & realphone/real_api.py — bỏ am kill-all mở clone + giữ REAL_SOFT_RESTART_SH + cdiag ---KEEP")
    for label, src in (("cpapi.py", CP_SRC), ("realphone/real_api.py", RA_SRC)):
        i0 = src.find('if act == "clone":')
        i1 = src.find('if act == "home":', i0)
        cl = src[i0:i1]
        o0 = cl.find('if b.get("open"):')
        o1 = cl.find("memu_cap = None", o0)
        op = cl[o0:o1]
        ck(f"{label}: nhánh mở clone KHÔNG còn am kill-all",
           len(op) > 800 and "am kill-all" not in op and "need_close" in op and "close_main" in op)
        c0 = src.find('if act == "cdiag"')
        c1 = src.find('if act == "clog"', c0)
        cd = src[c0:c1]
        ck(f"{label}: cdiag có ---KEEP (cbkeep.log + .cbkeep.pid) trước ---LOG",
           "echo ---KEEP; tail -n 40 /data/local/tmp/cbkeep.log" in cd
           and ".cbkeep.pid" in cd
           and cd.find("echo ---KEEP;") < cd.find("echo ---LOG;"))

    # 29/12 · #131: mở trang app trên Google Play phải chỉ đích danh CH Play (máy có TapTap / kho khác cũng nhận link market://)
    for label, src in (("cpapi.py", CP_SRC), ("realphone/real_api.py", RA_SRC)):
        i0 = src.find('if act == "play" and self.command == "POST":')
        pl = src[i0:src.find('if act == "gps"', i0)]
        if "_play_open(port, pkg)" in pl:                      # 31/12r1 · #142: máy thật dời lệnh sang hàm dùng chung với Kho app
            j0 = src.find("def _play_open(port, pkg):"); pl = src[j0:src.find("\ndef ", j0 + 5)] if j0 >= 0 else ""
        ck(f"{label}: lệnh mở CH Play có -p com.android.vending, lỗi thì mở như cũ",
           "am start $D -p com.android.vending $V" in pl and "am start $D $V ;; esac" in pl and "market://details?id=" in pl)
        if SH:
            node = next((n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.BinOp) and "am start $D -p com.android.vending" in ast.dump(n)
                         and isinstance(n.left, ast.BinOp)), None)
            cau = eval(compile(ast.Expression(node), "play", "eval"), {"MAIN_SH": "D=; ", "pkg": "com.x.game"}) if node else ""
            for tra, muon in (("Starting: Intent", 1), ("Error: Activity not started, unable to resolve Intent", 2)):
                gia = "am() { echo \"GOI $*\" >> \"$G\"; echo \"" + tra + "\"; }; "
                gf = os.path.join(_tmp_home, f"play_{label.replace('/', '_')}_{muon}.txt")
                subprocess.run([SH, "-c", gia + cau], env=dict(os.environ, G=gf.replace("\\", "/")), capture_output=True, timeout=20)
                goi = open(gf, encoding="utf-8").read().splitlines() if os.path.isfile(gf) else []
                ck(f"{label}: chạy thử lệnh mở CH Play — am trả « {tra[:14]}… » → gọi {muon} lần",
                   len(goi) == muon and goi[0] == "GOI start -p com.android.vending -a android.intent.action.VIEW -d market://details?id=com.x.game"
                   and (muon == 1 or goi[1] == "GOI start -a android.intent.action.VIEW -d market://details?id=com.x.game"), goi)

    sr0 = RA_SRC.find("REAL_SOFT_RESTART_SH = (")
    sr1 = RA_SRC.find("\n)", sr0)
    ck("realphone/real_api.py: REAL_SOFT_RESTART_SH vẫn còn am kill-all",
       sr0 > 0 and sr1 > sr0 and "am kill-all" in RA_SRC[sr0:sr1])

    # ============================================================== (d) phonectl TUNE / cmd_perms + realphone install_keep
    print("\nd. phonectl TUNE + cmd_perms + realphone install_keep / remove_keep")
    ck("phonectl.TUNE có set_sync_disabled_for_tests persistent + max_phantom_processes 2147483647 + settings_enable_monitor_phantom_procs false",
       "device_config set_sync_disabled_for_tests persistent" in pc.TUNE
       and "device_config put activity_manager max_phantom_processes 2147483647" in pc.TUNE
       and "settings put global settings_enable_monitor_phantom_procs false" in pc.TUNE)
    ck("phonectl.TUNE chứa KEEP_UP_SH ở cuối", pc.KEEP_UP_SH in pc.TUNE and pc.TUNE.endswith(pc.KEEP_UP_SH))
    ck("phonectl.PERM_SH chứa KEEP_UP_SH ở cuối", pc.KEEP_UP_SH in pc.PERM_SH and pc.PERM_SH.endswith(pc.KEEP_UP_SH))
    p0 = PC_SRC.find("def cmd_perms(")
    p1 = PC_SRC.find("\ndef ", p0 + 10)
    g0 = PC_SRC.find("def grant_perms(")
    g1 = PC_SRC.find("\ndef ", g0 + 10)
    ck("đường cmd_perms → grant_perms dùng PERM_SH",
       "grant_perms(" in PC_SRC[p0:p1] and "PERM_SH" in PC_SRC[g0:g1])
    ck("CBKEEP=0 hỗ trợ tắt toàn máy chủ (KEEP_OFF_SH có touch .cbkeep_off + kill)",
       'CONF.get("CBKEEP"' in PC_SRC and ".cbkeep_off" in pc.KEEP_OFF_SH and "kill " in pc.KEEP_OFF_SH)
    ck("22/12: CBKEEP=0 ghi dấu 'srv' (đặt tay thì giữ) · bật lại CBKEEP=1 gỡ dấu 'srv' TRƯỚC khi kiểm .cbkeep_off",
       "|| echo srv > /data/local/tmp/.cbkeep_off" in pc.KEEP_OFF_SH
       and '= srv ] && rm -f /data/local/tmp/.cbkeep_off' in pc.KEEP_UP_SH
       and pc.KEEP_UP_SH.index("= srv ]") < pc.KEEP_UP_SH.index("if [ ! -f /data/local/tmp/.cbkeep_off ]"))

    # Kiểm realphone.Dev.install_keep & remove_keep trên thiết bị giả
    cmds = []
    def fake_sh(cmd, timeout=30):
        cmds.append(cmd)
        if "id -u" in cmd or "su -c id" in cmd:
            return 0, "uid=0(root)"
        if "echo KW_OK" in cmd:
            return 0, "KW_OK"
        if "echo UP_OK" in cmd:                      # 30/12r3: bản dài gửi từng khúc
            return 0, "UP_OK"
        if "echo KR_OK" in cmd:
            return 0, "KR_OK"
        return 0, ""

    dev = rp.Dev(fake_sh, install=None, model="SM-G973F", log=lambda *a: None)
    ok_ik = dev.install_keep()
    ok_rk = dev.remove_keep()
    ck("realphone.install_keep ghi /data/local/tmp/cbkeep.sh + /data/adb/service.d/cbkeep.sh và bật bằng setsid",
       ok_ik is True
       and any("/data/local/tmp/cbkeep.sh.new" in c and "/data/adb/service.d/cbkeep.sh.new" in c for c in cmds)
       and any("setsid sh /data/local/tmp/cbkeep.sh" in c for c in cmds), cmds)
    ck("realphone.remove_keep dừng tiến trình + xoá script và service.d",
       ok_rk is True and any("rm -f /data/local/tmp/.cbkeep.pid /data/local/tmp/cbkeep.sh /data/adb/service.d/cbkeep.sh" in c for c in cmds))
    ck("realphone gọi install_keep cùng các chỗ gọi install_guard",
       RP_SRC.count("self.install_keep()") >= 2)
    # 22/12 Tech Lead: dừng CẢ NHÓM tiến trình (setsid → pgid = pid): sh + logcat + vòng đọc — không để vòng đọc cũ mồ côi mở app 2 lần
    ck("dừng cbkeep cũ bằng kill cả nhóm (kill -15 -pid) ở keep_put / KEEP_OFF_SH / install_keep / remove_keep",
       'kill -15 -\"$_kp\"' in pc.keep_put_cmds()[-1] and 'kill -15 -\"$_kp\"' in pc.KEEP_OFF_SH
       and sum('kill -15 -\"$p\"' in c for c in cmds) == 2, cmds)
    # install_guard (vòng canh 10 phút của cloudphoned / real_daemon / realtools) kèm install_keep; remove_guard kèm remove_keep
    seq = []
    class _D(rp.Dev):
        def _install_guard(self, *a, **k): seq.append("guard"); return True
        def install_keep(self): seq.append("keep"); return True
        def remove_keep(self): seq.append("rmkeep"); return True
    d2 = _D(fake_sh, install=None, model="SM-G973F", log=lambda *a: None)
    ok_g = d2.install_guard()
    d2.remove_guard()
    ck("install_guard → cbguard rồi cbkeep; remove_guard → gỡ cbkeep trước",
       ok_g is True and seq[:2] == ["guard", "keep"] and "rmkeep" in seq, seq)

    # ============================================================== (e) MUST & cb-gen
    print("\ne. Chuỗi MUST (windows/sua-tat-ca.py) & cb-gen")
    must_ns = {}
    for node in ast.parse(SUA_SRC).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "MUST" for t in node.targets):
            exec(compile(ast.Module(body=[node], type_ignores=[]), "sua-tat-ca.py", "exec"), must_ns)
            break
    MUST = must_ns["MUST"]
    miss_pc = [m for m in MUST["phonectl.py"] if m not in PC_SRC]
    miss_cp = [m for m in MUST["cpapi.py"] if m not in CP_SRC]
    ck("đủ mọi chuỗi MUST của phonectl.py", not miss_pc, miss_pc)
    ck("đủ mọi chuỗi MUST của cpapi.py", not miss_cp, miss_cp)

    gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
    ck("cb-gen >= 2026122201 cho cả 4 file Python",
       all(gen(s) >= 2026122201 for s in (PC_SRC, CP_SRC, RA_SRC, RP_SRC)),
       [gen(s) for s in (PC_SRC, CP_SRC, RA_SRC, RP_SRC)])

finally:
    if _orig_blue is None:
        os.environ.pop("BLUE_HOME", None)
    else:
        os.environ["BLUE_HOME"] = _orig_blue
    shutil.rmtree(_tmp_home, ignore_errors=True)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
