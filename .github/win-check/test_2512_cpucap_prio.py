#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""25/12 · Trần CPU dự phòng (chế độ prio cho Windows 10 1511 khi Job báo lỗi 50) + chẩn đoán np/nopid/nohl + dự phòng QueryFullProcessImageNameW.
  1. Kiểm tra tĩnh windows/phonectl.py: _cc_prio_vm, _cc_is_headless, cb-gen >= 2026122505, PCTL_SUB nguyên vẹn, _cc_cfg 8 phần tử.
  2. Giả lập lỗi 50 → chuyển chế độ prio (err=0), vòng sau bỏ qua đường job, vào thẳng prio.
  3. Ngưỡng hạ/giữ/trả: used > cap → BELOW_NORMAL (lưu orig lần đầu); 0.8*cap <= used <= cap → giữ; used < 0.8*cap → trả lớp gốc, xoá orig.
  4. Δt < 20 hoặc > 600 → không đổi gì; pid đã chết bỏ khỏi cpu/orig; off=True trả lại mọi máy đang bị hạ; lỗi WinAPI chỉ ghi err, luôn CloseHandle.
  5. Chẩn đoán np/nopid/nohl + dự phòng QueryFullProcessImageNameW khi hl rỗng/thiếu + kiểm _cc_cfg.
  6. Test thật trên Windows: tạo tiến trình con python, hạ BELOW_NORMAL (0x4000) rồi trả lại NORMAL (0x20).
"""
import contextlib, ctypes, io, json, os, re, runpy, shutil, subprocess, sys, tempfile, time

if hasattr(sys.stdout, "reconfigure"):
    try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PHC = os.path.join(ROOT, "windows", "phonectl.py")
PCS = open(PHC, encoding="utf-8").read()
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", str(extra)[:1200], flush=True)


# ========================================================================= 1. Kiểm tra tĩnh
print("1. Kiểm tra tĩnh windows/phonectl.py")
ck("có _cc_prio_vm, _cc_is_headless, hằng lỗi 50 & ưu tiên 0x4000 / 0x20",
   all(x in PCS for x in ("def _cc_prio_vm(", "def _cc_is_headless(", "CC_ERR_NOTSUP = 50",
                          "0x4000", "0x20", "GetProcessTimes", "GetPriorityClass",
                          "SetPriorityClass", "QueryFullProcessImageNameW")))
m_gen = re.search(r"#\s*cb-gen:\s*(\d{8,12})", PCS[:400])
gen_val = int(m_gen.group(1)) if m_gen else 0
ck("cb-gen >= 2026122505 và PCTL_SUB nguyên vẹn",
   gen_val >= 2026122505 and 'PCTL_SUB = "10/12j"' in PCS, gen_val)


# ========================================================================= 2. Nạp phonectl & giả lập kernel32
print("2. Giả lập lỗi 50, ngưỡng prio, Δt, off, chẩn đoán & QueryFullProcessImageNameW")
HOME = tempfile.mkdtemp(prefix="t2512_cpucap_prio_")
try:
    os.makedirs(os.path.join(HOME, "redroid"), exist_ok=True)
    with open(os.path.join(HOME, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write("EMU=mumu\nNODE_ID=win-test\n")
    old_bh = os.environ.get("BLUE_HOME")
    os.environ["BLUE_HOME"] = HOME
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            g = runpy.run_path(PHC, run_name="t2512_cpucap_prio")
    finally:
        if old_bh is None: os.environ.pop("BLUE_HOME", None)
        else: os.environ["BLUE_HOME"] = old_bh

    G = g["_cpucap_apply"].__globals__
    _le_box = [0]
    def _set_le(v):
        _le_box[0] = v
        if hasattr(ctypes, "set_last_error"): ctypes.set_last_error(v)

    class FakePrioK:
        def __init__(self, lp=72):
            self.lp = lp
            self.jobs = {}
            self.handles = {}
            self.open_h = set()
            self.seq = 100
            self.calls = []
            self.fail_assign = {}   # pid -> win32 err
            self.fail_open = {}     # pid -> win32 err
            self.fail_set_prio = set()
            self.dead = set()
            self.times = {}         # pid -> (kt_100ns, ut_100ns)
            self.prio = {}          # pid -> priority class
            self.img = {}           # pid -> full image path

        def _mk(self, kind, val):
            self.seq += 1
            h = self.seq
            self.handles[h] = (kind, val)
            self.open_h.add(h)
            return h

        def GetCurrentProcess(self):
            return 0xFFFFFFFF

        def GetActiveProcessorCount(self, gnum):
            return self.lp if gnum == 0xFFFF else 0

        def OpenJobObjectW(self, access, inherit, name):
            self.calls.append(("open_job", name))
            if name in self.jobs:
                return self._mk("job", name)
            _set_le(2)
            return 0

        def CreateJobObjectW(self, sa, name):
            self.calls.append(("create_job", name))
            existed = name in self.jobs
            self.jobs.setdefault(name, {"flags": 0, "rate": 0, "pids": set()})
            _set_le(183 if existed else 0)
            return self._mk("job", name)

        def DuplicateHandle(self, hsrc_p, hsrc, hdst_p, out_ptr, access, inh, opts):
            _, name = self.handles[hsrc]
            _, pid = self.handles[hdst_p]
            self.calls.append(("dup", name, pid))
            self.seq += 1
            ctypes.cast(out_ptr, ctypes.POINTER(ctypes.c_void_p)).contents.value = self.seq
            return 1

        def SetInformationJobObject(self, hjob, cls, ptr, sz):
            _, name = self.handles[hjob]
            info = ctypes.cast(ptr, ctypes.POINTER(G["JOBOBJECT_CPU_RATE_CONTROL_INFORMATION"])).contents
            self.calls.append(("set_info", name, int(info.ControlFlags), int(info.CpuRate)))
            self.jobs[name]["flags"] = int(info.ControlFlags)
            self.jobs[name]["rate"] = int(info.CpuRate)
            return 1

        def OpenProcess(self, access, inherit, pid):
            pid = int(pid)
            self.calls.append(("open_proc", pid, access))
            if pid in self.dead:
                _set_le(87)
                return 0
            if pid in self.fail_open:
                _set_le(self.fail_open[pid])
                return 0
            return self._mk("proc", pid)

        def IsProcessInJob(self, hproc, hjob, res_ptr):
            _, pid = self.handles[hproc]
            if hjob:
                _, name = self.handles[hjob]
                val = 1 if pid in self.jobs[name]["pids"] else 0
            else:
                val = 1 if any(pid in j["pids"] for j in self.jobs.values()) else 0
            ctypes.cast(res_ptr, ctypes.POINTER(ctypes.c_int)).contents.value = val
            return 1

        def AssignProcessToJobObject(self, hjob, hproc):
            _, name = self.handles[hjob]
            _, pid = self.handles[hproc]
            self.calls.append(("assign", name, pid))
            if pid in self.fail_assign:
                _set_le(self.fail_assign[pid])
                return 0
            self.jobs[name]["pids"].add(pid)
            return 1

        def GetProcessTimes(self, hproc, p_ct, p_et, p_kt, p_ut):
            _, pid = self.handles[hproc]
            kt, ut = self.times.get(pid, (0, 0))
            ctypes.cast(p_kt, ctypes.POINTER(ctypes.c_ulonglong)).contents.value = int(kt)
            ctypes.cast(p_ut, ctypes.POINTER(ctypes.c_ulonglong)).contents.value = int(ut)
            return 1

        def GetPriorityClass(self, hproc):
            _, pid = self.handles[hproc]
            self.calls.append(("get_prio", pid))
            return int(self.prio.get(pid, 0x20))

        def SetPriorityClass(self, hproc, cls):
            _, pid = self.handles[hproc]
            self.calls.append(("set_prio", pid, int(cls)))
            if pid in self.fail_set_prio:
                _set_le(5)
                return 0
            self.prio[pid] = int(cls)
            return 1

        def QueryFullProcessImageNameW(self, hproc, flags, buf, sz_ptr):
            _, pid = self.handles[hproc]
            self.calls.append(("query_img", pid))
            p = self.img.get(pid)
            if not p:
                _set_le(5)
                return 0
            buf.value = p
            ctypes.cast(sz_ptr, ctypes.POINTER(ctypes.c_ulong)).contents.value = len(p)
            return 1

        def CloseHandle(self, h):
            self.open_h.discard(h)
            return 1

    fk = FakePrioK(72)
    orig = {k: G[k] for k in ("_WIN", "EMU", "_cc_k", "load", "_phone_pids", "_img_pids", "time")}
    had_gle = hasattr(ctypes, "get_last_error")
    if not had_gle: ctypes.get_last_error = lambda: _le_box[0]

    class FakeTime:
        def __init__(self, t0=1000.0):
            self.now = t0
        def time(self):
            return self.now

    ft = FakeTime(1000.0)
    try:
        G["_WIN"] = True; G["EMU"] = "mumu"; G["_cc_k"] = lambda: fk
        G["time"] = ft
        G["load"] = lambda: {"phones": [
            {"name": "cp_a", "cpu": 3},   # cap_cores = max(2, 3*1.25 + 0.5) = 4.25
            {"name": "cp_b", "cpu": 1},   # cap_cores = max(2, 1*1.25 + 0.5) = 2.0
        ]}
        G["_phone_pids"] = lambda: {"cp_a": [201, 205], "cp_b": [302]}
        G["_img_pids"] = lambda imgs: {201: "MuMuVMMHeadless.exe", 205: "MuMuVMMHeadless.exe", 302: "MuMuVMMHeadless.exe"}

        # 2a. Lỗi 50 trên cp_a → chuyển prio, err=0, đóng handle job, không dup; cp_b vẫn job bình thường
        fk.fail_assign = {201: 50}
        fk.times = {201: (1000, 2000), 205: (3000, 4000)}
        fk.prio = {201: 0x20, 205: 0x8000}   # 205 là ABOVE_NORMAL để kiểm lưu/trả đúng lớp gốc
        r1 = G["_cpucap_apply"]()
        st1 = json.load(open(G["CC_F"], encoding="utf-8"))
        ck("lỗi 50 → cp_a chuyển mode='prio', err=0, pm=1, đóng hết handle, không dup cho cp_a",
           r1["ok"] and r1["err"] == 0 and r1["pm"] == 1 and r1["low"] == 0 and r1["n"] == 2 and r1["dup"] == 1
           and st1["pm"] == 1 and st1["low"] == 0 and st1["np"] == 2 and st1["nopid"] == 0 and st1["nohl"] == 0
           and st1["vms"]["cp_a"]["mode"] == "prio" and st1["vms"]["cp_a"]["err"] == ""
           and st1["vms"]["cp_a"]["low"] is False
           and st1["vms"]["cp_a"]["cpu"] == {"201": [3000, 1000.0], "205": [7000, 1000.0]}
           and st1["vms"]["cp_b"]["mode"] == "job"
           and not fk.open_h
           and not any(c[0] == "dup" and c[2] in (201, 205) for c in fk.calls),
           (r1, st1, fk.open_h, fk.calls))

        # 2b. Vòng sau (Δt = 60s): cp_a vào thẳng prio, KHÔNG gọi open_job / create_job / assign cho cp_a;
        #     used = (2.5 + 2.5) = 5.0 > 4.25 → hạ BELOW_NORMAL (0x4000), lưu orig {201: 0x20, 205: 0x8000}
        fk.calls.clear()
        ft.now = 1060.0
        fk.times = {
            201: (1000 + int(2.5 * 1e7 * 60), 2000),
            205: (3000, 4000 + int(2.5 * 1e7 * 60)),
        }
        r2 = G["_cpucap_apply"]()
        st2 = json.load(open(G["CC_F"], encoding="utf-8"))
        ck("vòng 2: cp_a bỏ qua đường job, used=5.0 > 4.25 → hạ BELOW_NORMAL 0x4000 và lưu orig lần đầu",
           r2["pm"] == 1 and r2["low"] == 1 and r2["err"] == 0
           and not any(c[0] in ("open_job", "create_job", "assign") and "cp_a" in str(c[1]) for c in fk.calls)
           and st2["vms"]["cp_a"]["low"] is True and st2["vms"]["cp_a"]["used"] == 5.0
           and st2["vms"]["cp_a"]["orig"] == {"201": 0x20, "205": 0x8000}
           and fk.prio[201] == 0x4000 and fk.prio[205] == 0x4000
           and not fk.open_h,
           (r2, st2, fk.prio, fk.calls))

        # 2c. Ngưỡng giữ nguyên: 0.8 * 4.25 = 3.4 <= used (3.8) <= 4.25 → giữ nguyên low=True, không gọi SetPriorityClass
        fk.calls.clear()
        ft.now = 1120.0
        fk.times = {
            201: (fk.times[201][0] + int(1.9 * 1e7 * 60), fk.times[201][1]),
            205: (fk.times[205][0], fk.times[205][1] + int(1.9 * 1e7 * 60)),
        }
        r3 = G["_cpucap_apply"]()
        st3 = json.load(open(G["CC_F"], encoding="utf-8"))
        ck("vùng trễ 0.8×cap (3.4) ≤ used (3.8) ≤ cap (4.25): giữ nguyên low=True, không đổi ưu tiên",
           r3["low"] == 1 and st3["vms"]["cp_a"]["low"] is True and st3["vms"]["cp_a"]["used"] == 3.8
           and st3["vms"]["cp_a"]["orig"] == {"201": 0x20, "205": 0x8000}
           and not any(c[0] == "set_prio" for c in fk.calls)
           and fk.prio[201] == 0x4000 and fk.prio[205] == 0x4000,
           (r3, st3, fk.calls))

        # 2d. Ngưỡng trả: used = 3.0 < 0.8 * 4.25 (3.4) → trả lớp gốc (0x20 và 0x8000), xoá orig
        fk.calls.clear()
        ft.now = 1180.0
        fk.times = {
            201: (fk.times[201][0] + int(1.5 * 1e7 * 60), fk.times[201][1]),
            205: (fk.times[205][0], fk.times[205][1] + int(1.5 * 1e7 * 60)),
        }
        r4 = G["_cpucap_apply"]()
        st4 = json.load(open(G["CC_F"], encoding="utf-8"))
        ck("used (3.0) < 0.8×cap (3.4): trả lại lớp gốc (0x20, 0x8000), xoá orig, low=False",
           r4["low"] == 0 and st4["vms"]["cp_a"]["low"] is False and st4["vms"]["cp_a"]["used"] == 3.0
           and st4["vms"]["cp_a"]["orig"] == {}
           and fk.prio[201] == 0x20 and fk.prio[205] == 0x8000
           and not fk.open_h,
           (r4, st4, fk.prio))

        # 2e. Δt < 20 và Δt > 600 → không đổi gì (kể cả khi đang low hoặc khi CPU cao)
        fk.calls.clear()
        old_hi = {"mode": "prio", "low": False, "cpu": {"201": [0, 2000.0]}, "orig": {}}
        fk.times[201] = (int(10.0 * 1e7 * 10), 0)   # 10 nhân trong 10s (Δt=10 < 20)
        p_short = G["_cc_prio_vm"](fk, "cp_a", [201], 4.25, False, old_hi, 2010.0)
        fk.times[201] = (int(10.0 * 1e7 * 700), 0)  # 10 nhân trong 700s (Δt=700 > 600)
        p_long = G["_cc_prio_vm"](fk, "cp_a", [201], 4.25, False, old_hi, 2700.0)
        old_low = {"mode": "prio", "low": True, "cpu": {"201": [0, 2000.0]}, "orig": {"201": 0x20}}
        fk.prio[201] = 0x4000
        fk.times[201] = (0, 0)                      # 0 nhân trong 10s (Δt=10 < 20) → KHÔNG trả lại
        p_low_short = G["_cc_prio_vm"](fk, "cp_a", [201], 4.25, False, old_low, 2010.0)
        ck("Δt < 20 hoặc Δt > 600 → không đổi ưu tiên, giữ trạng thái cũ",
           p_short["low"] is False and p_long["low"] is False
           and p_low_short["low"] is True and p_low_short["orig"] == {"201": 0x20}
           and not any(c[0] == "set_prio" for c in fk.calls) and not fk.open_h,
           (p_short, p_long, p_low_short, fk.calls))

        # 2f. pid đã chết bị bỏ khỏi cpu/orig; không có orig khi trả → mặc định NORMAL 0x20
        fk.dead = {205}
        fk.prio[201] = 0x4000
        fk.times[201] = (int(0.5 * 1e7 * 60), 0)
        old_dead = {"mode": "prio", "low": True, "cpu": {"201": [0, 3000.0], "205": [0, 3000.0]}, "orig": {"205": 0x8000}}
        p_dead = G["_cc_prio_vm"](fk, "cp_a", [201, 205], 4.25, False, old_dead, 3060.0)
        fk.dead.clear()
        ck("pid đã chết (205) bỏ khỏi cpu/orig · không có orig cho 201 thì trả NORMAL 0x20",
           "205" not in p_dead["cpu"] and "205" not in p_dead["orig"]
           and p_dead["low"] is False and fk.prio[201] == 0x20 and not p_dead["err"],
           (p_dead, fk.prio))

        # 2g. off=True trả lại mọi máy đang bị hạ (kể cả qua _cpucap_apply(off=True))
        fk.prio = {201: 0x4000, 205: 0x4000}
        # Ghi cpucap.json với cp_a đang low=True
        G["_cc_save"]({"t": 4000, "on": True, "total_lp": 72, "vms": {
            "cp_a": {"mode": "prio", "low": True, "orig": {"201": 0x20, "205": 0x8000},
                     "cpu": {"201": [0, 4000.0], "205": [0, 4000.0]}},
            "cp_b": {"mode": "job", "rate": 278, "pids": [302], "err": "", "keep": "open"},
        }})
        ft.now = 4010.0
        fk.calls.clear()
        r_off = G["_cpucap_apply"](off=True)
        st_off = json.load(open(G["CC_F"], encoding="utf-8"))
        ck("off=True trả lại mọi máy prio đang bị hạ (201→0x20, 205→0x8000), xoá orig, low=0",
           r_off["ok"] and r_off["err"] == 0 and r_off["pm"] == 1 and r_off["low"] == 0
           and st_off["vms"]["cp_a"]["low"] is False and st_off["vms"]["cp_a"]["orig"] == {}
           and fk.prio[201] == 0x20 and fk.prio[205] == 0x8000 and not fk.open_h,
           (r_off, st_off, fk.prio))

        # 2h. Lỗi WinAPI trong _cc_prio_vm chỉ ghi err, không ném, luôn CloseHandle
        fk.fail_open = {201: 5}
        fk.fail_set_prio = {205}
        fk.times[205] = (int(6.0 * 1e7 * 60), 0)
        p_err = G["_cc_prio_vm"](fk, "cp_a", [201, 205], 4.25, False,
                                 {"mode": "prio", "low": False, "cpu": {"205": [0, 5000.0]}, "orig": {}}, 5060.0)
        fk.fail_open.clear(); fk.fail_set_prio.clear()
        ck("lỗi WinAPI chỉ ghi err, không ném, luôn đóng hết handle",
           "open_pid_201:5" in p_err["err"] and "set_prio_205:5" in p_err["err"] and not fk.open_h,
           (p_err, fk.open_h))

        # 2i. Chẩn đoán np, nopid, nohl + dự phòng QueryFullProcessImageNameW khi hl rỗng/thiếu
        if os.path.exists(G["CC_F"]): os.remove(G["CC_F"])
        fk.jobs.clear(); fk.fail_assign.clear(); fk.calls.clear()
        G["load"] = lambda: {"phones": [
            {"name": "cp_ok", "cpu": 2},       # có pid, tìm được nhờ QueryFullProcessImageNameW
            {"name": "cp_nopid", "cpu": 2},    # không có pid trong raw_pids
            {"name": "cp_nohl", "cpu": 2},     # có pid nhưng không phải mumuvmmheadless.exe
            {"name": "cp_zero", "cpu": 0},     # không hợp lệ → không tính vào np
        ]}
        G["_phone_pids"] = lambda: {
            "cp_ok": [601, 602],
            "cp_nopid": [],
            "cp_nohl": [701],
        }
        G["_img_pids"] = lambda imgs: {}       # hl rỗng!
        fk.img = {
            601: r"C:\Program Files\Netease\MuMu\vmonitor\bin\MuMuVMMHeadless.exe",
            602: r"C:\Program Files\Netease\MuMu\nx_main\MuMuNxDevice.exe",
            701: r"C:\Program Files\Netease\MuMu\nx_main\MuMuNxDevice.exe",
        }
        r_diag = G["_cpucap_apply"]()
        st_diag = json.load(open(G["CC_F"], encoding="utf-8"))
        ck("chẩn đoán np=3, nopid=1, nohl=1 và dự phòng QueryFullProcessImageNameW tìm đúng pid 601 (bỏ 602, 701)",
           r_diag["ok"] and r_diag["np"] == 3 and r_diag["nopid"] == 1 and r_diag["nohl"] == 1
           and r_diag["n"] == 1 and r_diag["err"] == 0
           and st_diag["np"] == 3 and st_diag["nopid"] == 1 and st_diag["nohl"] == 1
           and list(st_diag["vms"]) == ["cp_ok"] and st_diag["vms"]["cp_ok"]["pids"] == [601]
           and ("query_img", 601) in fk.calls and not fk.open_h,
           (r_diag, st_diag, fk.calls))

        # 2j. _cc_cfg trả [n, err, dup, pm, low, np, nopid, nohl] (+ e1 nếu có)
        cfg_no_e = G["_cc_cfg"]({"ok": True, "n": 5, "err": 0, "dup": 2, "pm": 3, "low": 1, "np": 6, "nopid": 1, "nohl": 0})
        cfg_e = G["_cc_cfg"]({"ok": True, "n": 4, "err": 1, "dup": 0, "pm": 2, "low": 1, "np": 6, "nopid": 0, "nohl": 1, "e1": "open_pid_9:5"})
        ck("_cc_cfg trả đúng 8 số [n, err, dup, pm, low, np, nopid, nohl] và thêm e1 ở cuối nếu có",
           cfg_no_e == [5, 0, 2, 3, 1, 6, 1, 0]
           and cfg_e == [4, 1, 0, 2, 1, 6, 0, 1, "open_pid_9:5"]
           and G["_cc_cfg"]({"ok": False}) == [],
           (cfg_no_e, cfg_e))
    finally:
        if not had_gle: delattr(ctypes, "get_last_error")
        G.update(orig)

    # ===================================================================== 3. Test thật trên Windows
    if os.name == "nt":
        print("3. Chạy thật trên Windows — hạ BELOW_NORMAL rồi trả lại NORMAL cho tiến trình con python")
        k = G["_cc_k"]()
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        hp = None
        try:
            time.sleep(0.2)
            hp = k.OpenProcess(G["CC_PRIO_ACCESS"], 0, proc.pid)
            orig_cls = int(k.GetPriorityClass(hp) or 0)
            ck("mở tiến trình con và đọc lớp ưu tiên gốc != 0", bool(hp) and orig_cls != 0, (hp, orig_cls))

            # Giả lập mẫu cũ ở t0=1000 với cpu=0 để lần gọi ở t1=1060 có Δt=60 hợp lệ;
            # đọc cpu thật của tiến trình con trước, rồi trừ đi để ép used > cap_cores
            ct, et, kt, ut = (ctypes.c_ulonglong(), ctypes.c_ulonglong(), ctypes.c_ulonglong(), ctypes.c_ulonglong())
            k.GetProcessTimes(hp, ctypes.byref(ct), ctypes.byref(et), ctypes.byref(kt), ctypes.byref(ut))
            cur_c100 = int(kt.value) + int(ut.value)
            # Ép prev_c100 nhỏ hơn (cần >= 0 nên dùng cap_cores rất nhỏ với tiến trình tự đốt 1 chút CPU)
            proc2 = subprocess.Popen([sys.executable, "-c", "x=0\nfor i in range(4000000): x+=i\nimport time; time.sleep(30)"])
            try:
                time.sleep(0.6)
                old_vm = {"mode": "prio", "low": False, "cpu": {str(proc2.pid): [0, 1000.0]}, "orig": {}}
                r_low = G["_cc_prio_vm"](k, "cp_real", [proc2.pid], 0.0001, False, old_vm, 1030.0)
                hp2 = k.OpenProcess(G["CC_QUERY_ACCESS"], 0, proc2.pid)
                cls_low = int(k.GetPriorityClass(hp2) or 0) if hp2 else 0
                if hp2: k.CloseHandle(hp2)
                ck("hạ tiến trình con xuống BELOW_NORMAL (0x4000) thành công",
                   r_low["low"] is True and not r_low["err"] and cls_low == 0x4000
                   and str(proc2.pid) in r_low["orig"],
                   (r_low, hex(cls_low)))

                # Trả lại lớp gốc bằng off=True (hoặc used < 0.8 * cap)
                r_rst = G["_cc_prio_vm"](k, "cp_real", [proc2.pid], 0.0001, True, r_low, 1060.0)
                hp3 = k.OpenProcess(G["CC_QUERY_ACCESS"], 0, proc2.pid)
                cls_rst = int(k.GetPriorityClass(hp3) or 0) if hp3 else 0
                if hp3: k.CloseHandle(hp3)
                ck("trả tiến trình con về lớp gốc (NORMAL 0x20) thành công, xoá orig",
                   r_rst["low"] is False and not r_rst["err"] and r_rst["orig"] == {}
                   and cls_rst == r_low["orig"][str(proc2.pid)],
                   (r_rst, hex(cls_rst)))

                # Kiểm _cc_is_headless trên tiến trình python thật → False (không phải mumuvmmheadless.exe)
                ck("_cc_is_headless trên python.exe trả False không lỗi",
                   G["_cc_is_headless"](k, proc2.pid) is False)
            finally:
                try: proc2.kill()
                except Exception: pass
                try: proc2.wait(timeout=5)
                except Exception: pass
        finally:
            if hp: k.CloseHandle(hp)
            try: proc.kill()
            except Exception: pass
            try: proc.wait(timeout=5)
            except Exception: pass
    else:
        print("3. Bỏ qua test thật (không phải Windows)")
finally:
    shutil.rmtree(HOME, ignore_errors=True)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
