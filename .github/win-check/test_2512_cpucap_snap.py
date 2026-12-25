#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""25/12 · Trần CPU: tìm tiến trình máy ảo bằng Toolhelp32 khi MuMu chỉ báo pid vỏ / tasklist thiếu; ghép theo số máy trong dòng lệnh (ntdll).
  1. Tĩnh: _cc_snap, Toolhelp32, cb-gen >= 2026122506, PCTL_SUB nguyên vẹn.
  2. Giả lập: pid vỏ MuMuNxDevice → gắn MuMuVMMHeadless CON / CHÁU theo pid cha; pid headless có trong snapshot mà tasklist thiếu;
     1 pid chỉ gắn 1 máy; máy không tìm ra → nohl + e1 "nohl:<tên exe>"; kernel không có Toolhelp32 → như cũ.
  3. Thật (Windows): _cc_snap thấy chính tiến trình này + tiến trình con với đúng pid cha.
"""
import contextlib, ctypes, io, json, os, re, runpy, shutil, subprocess, sys, tempfile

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


print("1. Kiểm tra tĩnh windows/phonectl.py")
ck("có _cc_snap + CreateToolhelp32Snapshot / Process32FirstW / Process32NextW",
   all(x in PCS for x in ("def _cc_snap(", "CreateToolhelp32Snapshot", "Process32FirstW", "Process32NextW", "class _CC_PE32W(")))
m_gen = re.search(r"#\s*cb-gen:\s*(\d{8,12})", PCS[:400])
ck("cb-gen >= 2026122510 và PCTL_SUB nguyên vẹn",
   m_gen and int(m_gen.group(1)) >= 2026122510 and 'PCTL_SUB = "10/12j"' in PCS, m_gen and m_gen.group(1))

print("2. Giả lập kernel32 có Toolhelp32")
HOME = tempfile.mkdtemp(prefix="t2512_cpucap_snap_")
try:
    os.makedirs(os.path.join(HOME, "redroid"), exist_ok=True)
    with open(os.path.join(HOME, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write("EMU=mumu\nNODE_ID=win-test\n")
    old_bh = os.environ.get("BLUE_HOME")
    os.environ["BLUE_HOME"] = HOME
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            g = runpy.run_path(PHC, run_name="t2512_cpucap_snap")
    finally:
        if old_bh is None: os.environ.pop("BLUE_HOME", None)
        else: os.environ["BLUE_HOME"] = old_bh
    G = g["_cpucap_apply"].__globals__
    keep = {k: G[k] for k in ("_WIN", "EMU", "_cc_k", "load", "_phone_pids", "_img_pids", "_mumu_info", "_cc_cmdline")}
    CL = {}                                                   # pid → dòng lệnh giả
    MI = {}                                                   # _mumu_info giả

    class FakeK:
        """Chỉ những hàm _cpucap_apply(dry=True) + _cc_snap + _cc_is_headless dùng."""
        def __init__(self, procs, toolhelp=True):
            self.procs = procs            # [(pid, exe, ppid)]
            self.closed = 0; self.snaps = 0
            if toolhelp:
                self.CreateToolhelp32Snapshot = self._snap
                self.Process32FirstW = self._first
                self.Process32NextW = self._next
        def GetActiveProcessorCount(self, g): return 72
        def OpenProcess(self, access, inh, pid): return 0          # QueryFullProcessImageNameW không mở được → phải nhờ Toolhelp32
        def QueryFullProcessImageNameW(self, *a): return 0
        def CloseHandle(self, h): self.closed += 1; return 1
        def _snap(self, flags, pid):
            self.snaps += 1; self._i = 0; return 4242
        def _fill(self, ref):
            e = ref._obj
            if self._i >= len(self.procs): return 0
            pid, exe, pp = self.procs[self._i]; self._i += 1
            e.th32ProcessID = pid; e.th32ParentProcessID = pp; e.szExeFile = exe
            return 1
        def _first(self, h, ref): return self._fill(ref)
        def _next(self, h, ref): return self._fill(ref)

    procs = [
        (801, "MuMuNxDevice.exe", 4),        # vỏ máy cp_a (MuMu chỉ báo pid này)
        (802, "MuMuVMMHeadless.exe", 801),   # con
        (803, "MuMuVMMHeadless.exe", 802),   # cháu
        (901, "MuMuNxDevice.exe", 4),        # vỏ máy cp_b — không có máy ảo con
        (1001, "MuMuVMMHeadless.exe", 7),    # cp_c: chính pid headless nhưng tasklist thiếu
        (1101, "MuMuNxDevice.exe", 4),       # cp_d: vỏ trỏ tới pid 1001 đã gắn cho cp_c? (không phải con) → nohl
    ]
    try:
        G["_WIN"] = True; G["EMU"] = "mumu"
        G["load"] = lambda: {"phones": [{"name": n, "cpu": 2} for n in ("cp_a", "cp_b", "cp_c", "cp_d")]}
        G["_phone_pids"] = lambda: {"cp_a": [801], "cp_b": [901], "cp_c": [1001], "cp_d": [1101]}
        G["_img_pids"] = lambda imgs: {}                    # tasklist hỏng / thiếu
        CLI = [0]
        def _no_cli(fresh=True):
            CLI[0] += 1; return {}
        G["_mumu_info"] = _no_cli                            # trần CPU KHÔNG được gọi mumu-cli — chỉ đọc bộ đệm
        G["_MUMU_INFO"].clear(); G["_MUMU_INFO"].update(t=__import__("time").time(), v=MI)
        G["_cc_cmdline"] = lambda k, pid: CL.get(pid, "")
        fk = FakeK(procs); G["_cc_k"] = lambda: fk
        r = G["_cpucap_apply"](dry=True)
        ck("cp_a gắn MuMuVMMHeadless con + cháu theo pid cha, cp_c tìm được qua Toolhelp32 → n=2",
           r["ok"] and r["n"] == 2 and r["np"] == 4 and r["nopid"] == 0 and r["nohl"] == 2, r)
        ck("máy không tìm ra → e1 = nohl:<tên exe chữ thường>;hs;ix;want", r.get("e1") == "nohl:mumunxdevice.exe;hs=3;ix=0;want=-1", r.get("e1"))
        ck("Toolhelp32 chỉ chụp 1 lần / lượt và đóng handle", fk.snaps == 1 and fk.closed >= 1, (fk.snaps, fk.closed))
        cfg = G["_cc_cfg"](r)
        ck("_cc_cfg: 8 số + e1 ở cuối", cfg[:8] == [2, 0, 0, 0, 0, 4, 0, 2] and cfg[8].startswith("nohl:mumunxdevice.exe"), cfg)

        # 1 pid chỉ gắn 1 máy: 2 máy cùng chỉ báo vỏ 801 → máy thứ 2 không lấy lại 802/803
        G["load"] = lambda: {"phones": [{"name": "cp_a", "cpu": 2}, {"name": "cp_a2", "cpu": 2}]}
        G["_phone_pids"] = lambda: {"cp_a": [801], "cp_a2": [801]}
        fk = FakeK(procs)
        r2 = G["_cpucap_apply"](dry=True)
        ck("pid máy ảo đã gắn cho máy trước không gắn lại cho máy sau", r2["n"] == 1 and r2["nohl"] == 1, r2)

        # Ghép theo SỐ MÁY: máy ảo là con của dịch vụ (không phải con vỏ), dòng lệnh có --comment MuMuPlayer-12.0-<số>
        procs_ix = [
            (1301, "MuMuNxDevice.exe", 4), (1401, "MuMuNxDevice.exe", 4), (1501, "MuMuNxDevice.exe", 4),
            (1201, "MuMuVMMHeadless.exe", 500), (1202, "MuMuVMMHeadless.exe", 1201),   # máy số 3 (vỏ + máy thật)
            (1203, "MuMuVMMHeadless.exe", 500),                                          # máy số 7
            (1204, "MuMuVMMHeadless.exe", 500),                                          # không đọc được dòng lệnh
        ]
        CL.clear(); CL.update({1201: '"C:\\MuMu\\MuMuVMMHeadless.exe" --comment MuMuPlayer-12.0-3 --startvm x',
                               1202: '"C:\\MuMu\\MuMuVMMHeadless.exe" --comment MuMuPlayer-12.0-3 --startvm x',
                               1203: '"C:\\MuMu\\MuMuVMMHeadless.exe" --comment "MuMuPlayer-12.0-7"'})
        MI.clear(); MI.update({3: {"name": "cp_e"}, 7: {"name": "cp_f"}, 9: {"name": "cp_g"}})
        G["load"] = lambda: {"phones": [{"name": n, "cpu": 2} for n in ("cp_e", "cp_f", "cp_g")]}
        G["_phone_pids"] = lambda: {"cp_e": [1301], "cp_f": [1401], "cp_g": [1501]}
        fk = FakeK(procs_ix)
        r4 = G["_cpucap_apply"](dry=True)
        st4 = G["_cpucap_apply"].__globals__
        ck("ghép theo số máy trong dòng lệnh: cp_e ← 1201+1202, cp_f ← 1203; cp_g (số 9) không có → nohl",
           r4["n"] == 2 and r4["nohl"] == 1 and r4.get("e1") == "nohl:mumunxdevice.exe;hs=4;ix=3;want=9", r4)
        rp = {}
        G["_cc_apply_vm"], _old_apply = (lambda k, nm, ps, rate, off, old: (rp.__setitem__(nm, ps), {"applied": True, "err": "", "keep": "dup", "mode": "job"})[1]), G["_cc_apply_vm"]
        try:
            G["_cpucap_apply"]()
        finally:
            G["_cc_apply_vm"] = _old_apply
        ck("pid gắn đúng máy: cp_e [1201, 1202] · cp_f [1203]", rp == {"cp_e": [1201, 1202], "cp_f": [1203]}, rp)
        ck("_cc_ix_of đọc đủ kiểu dòng lệnh",
           G["_cc_ix_of"]("x --comment MuMuPlayer-12.0-12 --y") == 12 and G["_cc_ix_of"]('x --comment "MuMuPlayer-12.0-0"') == 0
           and G["_cc_ix_of"]("") == -1 and G["_cc_ix_of"]("MuMuVMMHeadless.exe --startvm abc") == -1)
        # Máy Android 15: không có MuMuVMMHeadless, máy ảo là tiến trình MuMu khác tên → ghép theo số máy; tiến trình cửa sổ /
        # dịch vụ (CC_NOT_VM) không bao giờ bị gắn; MuMu lạ không có số máy chỉ hiện ở chẩn đoán x=
        procs15 = [
            (2101, "MuMuNxDevice.exe", 4),                      # cửa sổ máy số 5 (A15)
            (2201, "MuMuVMMHeadless.exe", 500),                 # máy số 3 (A12)
            (2301, "MuMuNewVM.exe", 500),                       # máy ảo A15 số 5 (tên giả định)
            (2302, "MuMuNxDevice.exe", 500),                    # cửa sổ khác có số 5 trong dòng lệnh → KHÔNG gắn
            (2401, "MuMuHelper.exe", 500),                      # MuMu lạ, không số máy
            (2501, "MuMuNxDevice.exe", 4),                      # cửa sổ máy số 8 — không có máy ảo
        ]
        CL.clear(); CL.update({2201: "x --comment MuMuPlayer-12.0-3", 2301: "x --comment MuMuPlayer-12.0-5 --a15",
                               2302: "x --comment MuMuPlayer-12.0-5"})
        MI.clear(); MI.update({3: {"name": "cp_e"}, 5: {"name": "cp_h"}, 8: {"name": "cp_i"}})
        G["load"] = lambda: {"phones": [{"name": n, "cpu": 2} for n in ("cp_h", "cp_i")]}
        G["_phone_pids"] = lambda: {"cp_h": [2101], "cp_i": [2501]}
        fk = FakeK(procs15)
        rp = {}
        G["_cc_apply_vm"], _old_apply = (lambda k, nm, ps, rate, off, old: (rp.__setitem__(nm, ps), {"applied": True, "err": "", "keep": "dup", "mode": "job"})[1]), G["_cc_apply_vm"]
        try:
            r5 = G["_cpucap_apply"]()
        finally:
            G["_cc_apply_vm"] = _old_apply
        ck("máy Android 15: gắn đúng tiến trình MuMu có số máy 5 (không gắn cửa sổ MuMuNxDevice)", rp == {"cp_h": [2301]}, rp)
        ck("máy không có máy ảo → nohl + chẩn đoán x= liệt kê tiến trình MuMu lạ",
           r5["n"] == 1 and r5["nohl"] == 1 and r5.get("e1") == "nohl:mumunxdevice.exe;hs=1;ix=1;want=8;x=mumuhelper.exe/mumunewvm.exe", r5)
        # Máy Android 15 chạy NGAY TRONG MuMuNxDevice (không tiến trình nào khác mang số máy) → trần lên MuMuNxDevice của nó;
        # máy Android 12 thiếu máy ảo (đang tắt / đang bật) → KHÔNG đụng MuMuNxDevice, vẫn báo nohl
        procs_nx = [
            (3101, "MuMuNxDevice.exe", 4),      # cp_j A15 số 4
            (3201, "MuMuNxDevice.exe", 4),      # cp_k A12 số 6, máy ảo chưa chạy
            (3301, "MuMuVMMHeadless.exe", 500), # máy khác (số 2)
            (3401, "MuMuNxSvc.exe", 500),
        ]
        CL.clear(); CL.update({3301: "x --comment MuMuPlayer-12.0-2"})
        MI.clear(); MI.update({4: {"name": "cp_j", "android_version": "15.0"}, 6: {"name": "cp_k", "android_version": "12.0"},
                               2: {"name": "cp_z", "android_version": "12.0"}})
        G["load"] = lambda: {"phones": [{"name": n, "cpu": 2} for n in ("cp_j", "cp_k")]}
        G["_phone_pids"] = lambda: {"cp_j": [3101], "cp_k": [3201]}
        fk = FakeK(procs_nx); rp = {}
        G["_cc_apply_vm"], _old_apply = (lambda k, nm, ps, rate, off, old: (rp.__setitem__(nm, ps), {"applied": True, "err": "", "keep": "dup", "mode": "job"})[1]), G["_cc_apply_vm"]
        try:
            r6 = G["_cpucap_apply"]()
        finally:
            G["_cc_apply_vm"] = _old_apply
        ck("máy Android 15 không có tiến trình máy ảo riêng → trần lên MuMuNxDevice của chính nó; máy A12 thiếu máy ảo không bị đụng",
           rp == {"cp_j": [3101]} and r6["n"] == 1 and r6["nohl"] == 1, (rp, r6))
        G["load"] = lambda: {"phones": [{"name": "cp_j", "cpu": 2}]}
        G["_phone_pids"] = lambda: {"cp_j": [3101]}
        fk = FakeK(procs_nx)
        r7 = G["_cpucap_apply"](dry=True)
        ck("không còn máy lệch → e1 = a15nx=<số máy Android 15 áp lên MuMuNxDevice>", r7.get("e1") == "a15nx=1" and r7["nohl"] == 0, r7)
        ck("trần CPU không gọi mumu-cli lần 2 trong lượt (chỉ đọc bộ đệm _MUMU_INFO)", CLI[0] == 0, CLI[0])
        G["_MUMU_INFO"].update(t=0, v={"4": {"name": "cp_j", "android_version": "15.0"}})
        G["load"] = lambda: {"phones": [{"name": "cp_j", "cpu": 2}]}
        G["_phone_pids"] = lambda: {"cp_j": [3101]}
        fk = FakeK(procs_nx)
        r8 = G["_cpucap_apply"](dry=True)
        ck("bộ đệm MuMu quá 15 phút → không ghép theo số máy, không gọi mumu-cli, báo nohl", r8["nohl"] == 1 and CLI[0] == 0, (r8, CLI[0]))
        G["_MUMU_INFO"].update(t=0, v={})
        CL.clear(); MI.clear()

        # Kernel không có Toolhelp32 (bản giả cũ) → như trước: nohl, e1 nohl:?
        G["load"] = lambda: {"phones": [{"name": "cp_a", "cpu": 2}]}
        G["_phone_pids"] = lambda: {"cp_a": [801]}
        fk = FakeK(procs, toolhelp=False)
        r3 = G["_cpucap_apply"](dry=True)
        ck("không có Toolhelp32 → không lỗi, nohl=1, e1 nohl:?", r3["ok"] and r3["n"] == 0 and r3["nohl"] == 1 and r3.get("e1") == "nohl:?", r3)

        # Đã có lỗi thật → e1 giữ lỗi thật (nohl không đè)
        ck("e1 chỉ báo nohl khi không có lỗi khác", "if not e1 and nohl_e: e1 = nohl_e" in PCS)
    finally:
        G.update(keep)

    if os.name == "nt":
        print("3. Chạy thật Toolhelp32 trên Windows")
        k = G["_cc_k"]()
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            snap = G["_cc_snap"](k)
            me = snap.get(os.getpid())
            ck("thấy chính tiến trình này (python*.exe) với đúng pid cha",
               me is not None and me[0].startswith("python") and me[0].endswith(".exe") and me[1] == os.getppid(), (me, os.getppid()))
            ck("thấy tiến trình con với pid cha = tiến trình này", (snap.get(child.pid) or ("", 0))[1] == os.getpid(), snap.get(child.pid))
            ck("snapshot có nhiều tiến trình (> 10)", len(snap) > 10, len(snap))
            cl = keep["_cc_cmdline"](k, child.pid)
            ck("đọc dòng lệnh tiến trình con bằng ntdll (không WMI)", "time.sleep(30)" in cl, cl[:200])
            ck("pid không tồn tại → dòng lệnh rỗng, không lỗi", keep["_cc_cmdline"](k, 4) in ("",) or isinstance(keep["_cc_cmdline"](k, 4), str))
        finally:
            child.kill(); child.wait(timeout=5)
    else:
        print("3. Bỏ qua test thật (không phải Windows)")
finally:
    shutil.rmtree(HOME, ignore_errors=True)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
