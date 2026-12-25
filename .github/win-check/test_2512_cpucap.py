#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""25/12 · #66 · 🛡️ TRẦN CPU CỨNG TỪNG MÁY ẢO MuMu (Windows Job Object):
  1. Kiểm tra tĩnh windows/phonectl.py: _cpucap_apply, _cpucap_rate, lệnh cpucap, hằng Job Object (0x1 / 0x4 / lớp 15),
     API kernel32 riêng, chỉ đụng mumuvmmheadless.exe, cmd_cpufair gọi _cpucap_apply trong try, cb-gen > 2026122304,
     PCTL_SUB giữ nguyên "10/12j", không có hàm huỷ tiến trình trong khối cpucap.
  2. Hàm thuần _cpucap_rate + kiểm tra logic _cpucap_apply / cmd_cpufair bằng kernel32 giả (chạy được cả Linux CI & Windows).
  3. Chạy thật trên Windows (bỏ qua nếu không phải Windows): đo tiến trình đốt 1 nhân CPU → gắn job trần 0,25 nhân →
     đo ≤ 0,4 nhân → gỡ trần (ControlFlags 0) → đo ≥ 0,7 nhân.
"""
import argparse, ast, contextlib, ctypes, io, json, os, random, re, runpy, shutil, subprocess, sys, tempfile, time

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
ck("có def _cpucap_apply và def _cpucap_rate",
   "def _cpucap_apply(" in PCS and "def _cpucap_rate(" in PCS)
ck("có lệnh cpucap [--off] [--dry] trong argparse",
   's.add_parser("cpucap")' in PCS and '"--off"' in PCS and '"--dry"' in PCS and "cmd_cpucap" in PCS)
ck("có hằng Job Object: ENABLE 0x1 · HARD_CAP 0x4 · lớp thông tin 15 · JOB_OBJECT_ALL_ACCESS 0x1F001F",
   "0x1" in PCS and "0x4" in PCS and "CC_INFO_CLASS = 15" in PCS and "0x1F001F" in PCS
   and "JOBOBJECT_CPU_RATE_CONTROL_INFORMATION" in PCS)
ck("có API kernel32 Job Object: CreateJobObjectW · OpenJobObjectW · SetInformationJobObject · AssignProcessToJobObject · IsProcessInJob · GetActiveProcessorCount · DuplicateHandle · GetCurrentProcess",
   all(x in PCS for x in ("CreateJobObjectW", "OpenJobObjectW", "SetInformationJobObject",
                          "AssignProcessToJobObject", "IsProcessInJob", "GetActiveProcessorCount",
                          "DuplicateHandle", "GetCurrentProcess")))
ck("có _cc_keep_name · _cc_apply_vm · hằng CC_DUP_ACCESS / CC_DUP_SAME / CC_ERR_EXISTS",
   all(x in PCS for x in ("def _cc_keep_name(", "def _cc_apply_vm(", "CC_DUP_ACCESS", "CC_DUP_SAME", "CC_ERR_EXISTS")))
ck("chỉ lọc tiến trình mumuvmmheadless.exe và có hằng cấu hình CPU_CAP / CPU_CAP_X / CPU_CAP_ADD / CPU_CAP_MIN",
   "mumuvmmheadless.exe" in PCS and all(x in PCS for x in ('"CPU_CAP"', '"CPU_CAP_X"', '"CPU_CAP_ADD"', '"CPU_CAP_MIN"', "cpucap.json")))

# Kiểm tra AST: cmd_cpufair gọi _cpucap_apply bên trong try
tree = ast.parse(PCS)
cf_fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "cmd_cpufair"), None)
in_try = False
if cf_fn is not None:
    for node in ast.walk(cf_fn):
        if isinstance(node, ast.Try):
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "_cpucap_apply":
                    in_try = True
                    break
ck("cmd_cpufair gọi _cpucap_apply bên trong khối try/except", in_try)

m_gen = re.search(r"#\s*cb-gen:\s*(\d{8,12})", PCS[:400])
gen_val = int(m_gen.group(1)) if m_gen else 0
ck("số đời cb-gen >= 2026122502", gen_val >= 2026122502, gen_val)
ck('PCTL_SUB = "10/12j" còn nguyên', 'PCTL_SUB = "10/12j"' in PCS)

i_cc0 = PCS.index("CC_F = os.path.join")
i_cc1 = PCS.index("def _cf_threads(") if "def _cf_threads(" in PCS[i_cc0:] else PCS.index("def cpufair_plan(")
cc_block = PCS[i_cc0:i_cc1]
ck("không có lệnh huỷ tiến trình mới (TerminateProcess / taskkill) trong khối cpucap",
   "TerminateProcess" not in cc_block and "taskkill" not in cc_block.lower(),
   "tìm thấy từ cấm trong khối cpucap")


# ========================================================================= 2. Nạp phonectl + kiểm tra thuần & giả lập
print("2. Hàm thuần _cpucap_rate & _cpucap_apply (kernel32 giả)")
HOME = tempfile.mkdtemp(prefix="t2512_cpucap_")
try:
    os.makedirs(os.path.join(HOME, "redroid"), exist_ok=True)
    with open(os.path.join(HOME, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write("EMU=mumu\nNODE_ID=win-test\n")
    old_bh = os.environ.get("BLUE_HOME")
    os.environ["BLUE_HOME"] = HOME
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            g = runpy.run_path(PHC, run_name="t2512_cpucap")
    finally:
        if old_bh is None: os.environ.pop("BLUE_HOME", None)
        else: os.environ["BLUE_HOME"] = old_bh

    G = g["_cpucap_apply"].__globals__
    rate_fn = G["_cpucap_rate"]

    ck("mặc định cấu hình: CC_ON=True · CC_X=1.25 · CC_ADD=0.5 · CC_MIN=2",
       G["CC_ON"] is True and G["CC_X"] == 1.25 and G["CC_ADD"] == 0.5 and G["CC_MIN"] == 2.0,
       (G["CC_ON"], G["CC_X"], G["CC_ADD"], G["CC_MIN"]))
    ck("_cpucap_rate(3, 72) == round(4.25/72*10000) (=590)",
       rate_fn(3, 72) == round(4.25 / 72 * 10000) == 590, rate_fn(3, 72))
    ck("_cpucap_rate(1, 72) == round(2/72*10000) (=278)",
       rate_fn(1, 72) == round(2 / 72 * 10000) == 278, rate_fn(1, 72))
    ck("_cpucap_rate(200, 8) == 10000 (kẹp trần)",
       rate_fn(200, 8) == 10000, rate_fn(200, 8))
    ck("_cpucap_rate(3, 0) is None", rate_fn(3, 0) is None, rate_fn(3, 0))
    ck("_cpucap_rate(0, 72) is None", rate_fn(0, 72) is None, rate_fn(0, 72))
    ck("_cpucap_rate: giá trị không hợp lệ (âm / chữ / None / bool / NaN / inf) → None · mức rất nhỏ kẹp về 1",
       all(rate_fn(x, 72) is None for x in (-1, "abc", None, True, False, float("nan"), float("inf")))
       and rate_fn(3, -8) is None and rate_fn(1, 1000000, x=1.0, add=0.0, mn=0.001) == 1)

    # Kiểm tra _cpucap_apply bằng kernel32 giả (chạy được cả Linux lẫn Windows)
    _le_box = [0]
    def _set_le(v):
        _le_box[0] = v
        if hasattr(ctypes, "set_last_error"): ctypes.set_last_error(v)

    class FakeCCK:
        def __init__(self, lp=72):
            self.lp = lp
            self.jobs = {}        # name -> {"flags": int, "rate": int, "pids": set()}
            self.handles = {}     # h -> ("job", name) | ("proc", pid)
            self.open_h = set()
            self.seq = 100
            self.calls = []
            self.fail_assign = set()
            self.fail_dup = set()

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
            self.calls.append(("dup", name, pid, opts))
            if pid in self.fail_dup:
                _set_le(5)
                return 0
            self.seq += 1
            ctypes.cast(out_ptr, ctypes.POINTER(ctypes.c_void_p)).contents.value = self.seq
            return 1

        def SetInformationJobObject(self, hjob, cls, ptr, sz):
            _, name = self.handles[hjob]
            info = ctypes.cast(ptr, ctypes.POINTER(G["JOBOBJECT_CPU_RATE_CONTROL_INFORMATION"])).contents
            self.calls.append(("set_info", name, cls, int(info.ControlFlags), int(info.CpuRate), sz))
            self.jobs[name]["flags"] = int(info.ControlFlags)
            self.jobs[name]["rate"] = int(info.CpuRate)
            return 1

        def OpenProcess(self, access, inherit, pid):
            self.calls.append(("open_proc", int(pid), access))
            return self._mk("proc", int(pid))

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
                _set_le(5)
                return 0
            self.jobs[name]["pids"].add(pid)
            return 1

        def CloseHandle(self, h):
            self.open_h.discard(h)
            return 1

    fk = FakeCCK(72)
    orig = {k: G[k] for k in ("_WIN", "EMU", "_cc_k", "load", "_phone_pids", "_img_pids")}
    had_gle = hasattr(ctypes, "get_last_error")
    if not had_gle: ctypes.get_last_error = lambda: _le_box[0]
    try:
        G["_WIN"] = False
        ck("_cpucap_apply ngoài Windows → ok=False", G["_cpucap_apply"]()["ok"] is False)
        G["_WIN"] = True; G["EMU"] = "ld"
        ck("_cpucap_apply không phải MuMu → ok=False", G["_cpucap_apply"]()["ok"] is False)

        G["EMU"] = "mumu"
        G["_cc_k"] = lambda: fk
        G["load"] = lambda: {"phones": [
            {"name": "cp_a", "cpu": 3},
            {"name": "cp_b", "cpu": 1},
            {"name": "cp_bad", "cpu": 0},
            {"name": "tpl_a12", "cpu": 4},
        ]}
        G["_phone_pids"] = lambda: {
            "cp_a": [205, 201, 9001],   # 9001 = cửa sổ MuMuNxDevice (KHÔNG phải headless)
            "cp_b": [302, 9002],
            "cp_bad": [401],
            "tpl_a12": [501],
        }
        G["_img_pids"] = lambda imgs: {201: "MuMuVMMHeadless.exe", 205: "MuMuVMMHeadless.exe",
                                       302: "MuMuVMMHeadless.exe", 401: "MuMuVMMHeadless.exe",
                                       501: "MuMuVMMHeadless.exe"}

        # --dry: không gọi API ghi, không tạo CC_F
        r_dry = G["_cpucap_apply"](dry=True)
        ck("--dry: tính đúng 2 máy cp_, KHÔNG gọi API ghi, KHÔNG tạo cpucap.json",
           r_dry == {"ok": True, "n": 2, "lp": 72, "x": 1.25, "err": 0, "dup": 0, "pm": 0, "low": 0, "np": 2, "nopid": 0, "nohl": 0}
           and not fk.calls and not os.path.exists(G["CC_F"]), (r_dry, fk.calls))

        # Áp thật trên kernel32 giả
        r_on = G["_cpucap_apply"]()
        st_cc = json.load(open(G["CC_F"], encoding="utf-8"))
        ck("áp trần: đúng tên job cbcap_<tên>_<pid nhỏ nhất>, chỉ đụng mumuvmmheadless.exe, duplicate giữ tên, đóng hết handle, lưu cpucap.json",
           r_on == {"ok": True, "n": 2, "lp": 72, "x": 1.25, "err": 0, "dup": 2, "pm": 0, "low": 0, "np": 2, "nopid": 0, "nohl": 0}
           and set(fk.jobs) == {"cbcap_cp_a_201", "cbcap_cp_b_302"}
           and fk.jobs["cbcap_cp_a_201"] == {"flags": 0x5, "rate": 590, "pids": {201, 205}}
           and fk.jobs["cbcap_cp_b_302"] == {"flags": 0x5, "rate": 278, "pids": {302}}
           and ("dup", "cbcap_cp_a_201", 201, 2) in fk.calls
           and ("dup", "cbcap_cp_b_302", 302, 2) in fk.calls
           and not fk.open_h and st_cc["on"] is True and st_cc["total_lp"] == 72
           and st_cc["vms"]["cp_a"]["rate"] == 590 and st_cc["vms"]["cp_a"]["pids"] == [201, 205]
           and st_cc["vms"]["cp_a"]["keep"] == "dup" and st_cc["vms"]["cp_b"]["keep"] == "dup"
           and "tpl_a12" not in st_cc["vms"] and "cp_bad" not in st_cc["vms"],
           (r_on, fk.jobs, fk.open_h, st_cc, fk.calls))

        # Lượt 2: OpenJobObjectW mở được → keep="open", KHÔNG duplicate, KHÔNG tạo job mới, bỏ qua AssignProcessToJobObject
        fk.calls.clear()
        r_on2 = G["_cpucap_apply"]()
        st_cc2 = json.load(open(G["CC_F"], encoding="utf-8"))
        ck("lượt 2: mở được job có sẵn → keep=open, dup=0, bỏ qua AssignProcessToJobObject và DuplicateHandle",
           r_on2["ok"] and r_on2["n"] == 2 and r_on2["dup"] == 0
           and st_cc2["vms"]["cp_a"]["keep"] == "open" and st_cc2["vms"]["cp_b"]["keep"] == "open"
           and not any(c[0] in ("assign", "create_job", "dup") for c in fk.calls),
           (r_on2, st_cc2, fk.calls))

        # dup_fail: chỉ ghi vào keep, KHÔNG tính vào err
        fk.jobs.clear(); fk.calls.clear(); fk.fail_dup = {201}
        r_df = G["_cpucap_apply"]()
        st_df = json.load(open(G["CC_F"], encoding="utf-8"))
        ck("dup_fail ghi vào keep='dup_fail:5', KHÔNG tính vào err",
           r_df["ok"] and r_df["n"] == 2 and r_df["err"] == 0 and r_df["dup"] == 1
           and st_df["vms"]["cp_a"]["keep"] == "dup_fail:5" and st_df["vms"]["cp_a"]["err"] == ""
           and st_df["vms"]["cp_b"]["keep"] == "dup",
           (r_df, st_df))
        fk.fail_dup.clear()

        # Lỗi 1 máy không dừng cả lượt
        fk.jobs.clear(); fk.calls.clear(); fk.fail_assign = {205}
        r_err = G["_cpucap_apply"]()
        st_err = json.load(open(G["CC_F"], encoding="utf-8"))
        ck("lỗi 1 máy ghi vào err và KHÔNG dừng máy còn lại",
           r_err["ok"] and r_err["n"] == 1 and r_err["err"] == 1
           and "assign_pid_205" in st_err["vms"]["cp_a"]["err"]
           and st_err["vms"]["cp_b"]["err"] == "" and 302 in fk.jobs["cbcap_cp_b_302"]["pids"],
           (r_err, st_err))
        fk.fail_assign.clear()

        # --off: chỉ mở job đã có, đặt ControlFlags=0, KHÔNG tạo job mới; job đã mất (lỗi 2) → keep="gone", err=0
        fk.jobs.pop("cbcap_cp_a_201", None)
        fk.calls.clear()
        r_off = G["_cpucap_apply"](off=True)
        st_off = json.load(open(G["CC_F"], encoding="utf-8"))
        ck("--off: mở job đã có đặt ControlFlags=0, KHÔNG tạo job mới; job mất (lỗi 2) → keep=gone, err=0",
           r_off["ok"] and r_off["err"] == 0 and r_off["dup"] == 0
           and not any(c[0] == "create_job" for c in fk.calls)
           and fk.jobs["cbcap_cp_b_302"]["flags"] == 0 and st_off["vms"]["cp_a"]["keep"] == "gone"
           and not fk.open_h,
           (r_off, fk.calls, fk.jobs, st_off))

        # cmd_cpufair khi CF_ON=False vẫn chạy _cpucap_apply và in CPUCAP
        old_cf_on = G["CF_ON"]
        G["CF_ON"] = False
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                G["cmd_cpufair"](argparse.Namespace(dry=True, reset=False))
        finally:
            G["CF_ON"] = old_cf_on
        out_cf = buf.getvalue()
        ck("cmd_cpufair khi CF_ON=False vẫn chạy _cpucap_apply và in CPUCAP trước khi return sớm",
           "CPUCAP " in out_cf and 'CPUFAIR {"ok": false, "why": "off"}' in out_cf, out_cf)

        # cmd_cpufair --reset (ok=True) có khoá "cap" trong dict CPUFAIR
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            G["cmd_cpufair"](argparse.Namespace(dry=True, reset=True))
        out_rst = buf2.getvalue()
        ln_cf = [x for x in out_rst.splitlines() if x.startswith("CPUFAIR ")]
        d_rst = json.loads(ln_cf[-1][8:]) if ln_cf else {}
        ck('cmd_cpufair khi ok=True có khoá "cap" trong JSON CPUFAIR',
           d_rst.get("ok") is True and isinstance(d_rst.get("cap"), dict) and d_rst["cap"].get("ok") is True, (d_rst, out_rst))
    finally:
        if not had_gle: delattr(ctypes, "get_last_error")
        G.update(orig)

    # ===================================================================== 3. Chạy thật trên Windows
    if os.name == "nt":
        print("3. Chạy thật trên Windows — Job Object giới hạn CPU tiến trình con & giữ tên Job")
        k = G["_cc_k"]()
        k_pt = G["_cf_k"]()
        k_hc = ctypes.WinDLL("kernel32", use_last_error=True)
        k_hc.GetProcessHandleCount.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        k_hc.GetProcessHandleCount.restype = ctypes.c_int
        total_lp = int(k.GetActiveProcessorCount(0xFFFF) or 0)
        ck("GetActiveProcessorCount(0xFFFF) > 0", total_lp > 0, total_lp)

        def measure_cores(hp, sec=3.0):
            c, e, kt0, ut0 = [ctypes.c_ulonglong() for _ in range(4)]
            k_pt.GetProcessTimes(hp, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt0), ctypes.byref(ut0))
            t0 = time.monotonic()
            time.sleep(sec)
            kt1, ut1 = ctypes.c_ulonglong(), ctypes.c_ulonglong()
            k_pt.GetProcessTimes(hp, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt1), ctypes.byref(ut1))
            dt = max(0.1, time.monotonic() - t0)
            return ((kt1.value - kt0.value) + (ut1.value - ut0.value)) / 1e7 / dt

        def handle_count(hp):
            cnt = ctypes.c_ulong(0)
            ok_hc = k_hc.GetProcessHandleCount(hp, ctypes.byref(cnt))
            return int(cnt.value) if ok_hc else -1

        proc = subprocess.Popen([sys.executable, "-c", "while True: pass"])
        hp = None
        try:
            hp = k.OpenProcess(G["CC_PROC_ACCESS"], 0, proc.pid)
            time.sleep(0.3)
            u_free = measure_cores(hp, 3.0)
            ck("trước khi gắn trần: tiến trình đốt CPU ≈ 1 nhân (%.2f nhân)" % u_free,
               0.65 <= u_free <= 1.35, u_free)

            nm = "cp_t%d" % random.randint(100000, 999999)
            jname = "cbcap_%s_%d" % (nm, proc.pid)
            rate_25 = max(1, min(10000, int(round(0.25 / total_lp * 10000.0))))
            r1 = G["_cc_apply_vm"](k, nm, [proc.pid], rate_25, False, {})
            time.sleep(0.3)
            u_25 = measure_cores(hp, 3.0)
            ck("_cc_apply_vm %s rate 0,25 nhân (rate=%d): applied, keep='dup', con ≤ 0,4 nhân (%.2f nhân)" % (nm, rate_25, u_25),
               r1["applied"] and not r1["err"] and r1["keep"] == "dup" and u_25 <= 0.4, (r1, u_25))

            # Test đóng hết handle của mình → OpenJobObjectW(tên) vẫn mở được (nhờ handle đã dup sang con)
            hj_chk = k.OpenJobObjectW(G["CC_JOB_ACCESS"], 0, jname)
            le_chk = ctypes.get_last_error()
            if hj_chk: k.CloseHandle(hj_chk)
            ck("đóng hết handle của test → OpenJobObjectW(%s) vẫn mở được" % jname, bool(hj_chk), (hj_chk, le_chk))

            hc1 = handle_count(hp)
            rate_50 = max(1, min(10000, int(round(0.50 / total_lp * 10000.0))))
            r2 = G["_cc_apply_vm"](k, nm, [proc.pid], rate_50, False, {})
            hc2 = handle_count(hp)
            time.sleep(0.3)
            u_50 = measure_cores(hp, 3.0)
            ck("lần 2 rate 0,5 nhân (rate=%d): keep='open', handle con không tăng (%d→%d), con ≈ 0,5 nhân (%.2f nhân)"
               % (rate_50, hc1, hc2, u_50),
               r2["applied"] and not r2["err"] and r2["keep"] == "open"
               and hc1 > 0 and hc2 <= hc1 and 0.35 <= u_50 <= 0.70,
               (r2, hc1, hc2, u_50))

            r3 = G["_cc_apply_vm"](k, nm, [proc.pid], 0, True, {})
            time.sleep(0.3)
            u_off = measure_cores(hp, 3.0)
            ck("off qua _cc_apply_vm: gỡ trần thành công, con ≥ 0,7 nhân (%.2f nhân)" % u_off,
               r3["applied"] and not r3["err"] and u_off >= 0.7, (r3, u_off))

            if hp:
                k.CloseHandle(hp)
                hp = None
            proc.kill()
            proc.wait(timeout=5)
            time.sleep(0.2)
            hj_dead = k.OpenJobObjectW(G["CC_JOB_ACCESS"], 0, jname)
            le_dead = ctypes.get_last_error()
            if hj_dead: k.CloseHandle(hj_dead)
            ck("tắt con → OpenJobObjectW(%s) báo lỗi 2 (handle dup tự mất theo con)" % jname,
               not hj_dead and le_dead == 2, (hj_dead, le_dead))
        finally:
            if hp: k.CloseHandle(hp)
            try: proc.kill()
            except Exception: pass
            try: proc.wait(timeout=5)
            except Exception: pass
    else:
        print("3. Bỏ qua kiểm tra Job Object thật (không phải Windows)")
finally:
    shutil.rmtree(HOME, ignore_errors=True)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
