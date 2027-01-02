#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""06/12d — ⚖️ CÂN CPU GIỮA 2 CPU (máy chủ 2 CPU: Windows đặt mỗi máy ảo vào 1 nhóm CPU lúc bật, không chia lại → máy dồn về 1 CPU).
Chạy trên Linux CI (Windows API giả):
  1. cpufair_plan (hàm thuần): rảnh / đều → không dời · lệch → dời máy vừa khít phần lệch · tối đa CPU_FAIR_MAX · nghỉ sau khi dời ·
     máy bị chặn · nhóm to / nhỏ khác nhau (64 + 8) · ưu tiên trả máy về nhóm gốc · không đảo chiều
  2. cmd_cpufair (kernel32 giả): đo % từng nhóm + CPU từng máy → dời đúng luồng · ghim + dời nốt luồng mới · máy khởi động lại bỏ ghim ·
     giả lập chặn quyền → deny 6 giờ · --dry không đổi gì · --reset trả về nhóm gốc · 1 nhóm / CPU_FAIR=0 → báo, không làm gì
  3. cloudphoned: _cf_loop đọc CPUFAIR / CPUFAIR_ACT · công tắc web (settings.cpu_fair) → --reset 1 lần · cf_metric (metrics.cpu_fair)
  4. Web admin (web-3.33): cpuFair / cfOn / nút ⚖️ Cân CPU · node --check
  5. Phát hành: phonectl PCTL_SUB 06/12d · cloudphoned 06/12d · sua-tat-ca VER / FILES / MARK_RUN / MUST · guard
"""
import argparse, ast, contextlib, importlib.util, io, json, os, re, runpy, shutil, subprocess, sys, tempfile, types

if hasattr(sys.stdout, "reconfigure"):
    try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PHC = os.path.join(ROOT, "windows", "phonectl.py")
CPD = open(os.path.join(ROOT, "cloudphoned.py"), encoding="utf-8").read()
PCS = open(PHC, encoding="utf-8").read()
SUA = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
WEB = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
CPM = ast.parse(CPD)

OK = FAIL = 0
def ck(name, cond, info=""):
    global OK, FAIL
    if cond: OK += 1; print(f"  ✓ {name}")
    else: FAIL += 1; print(f"  ✗ {name}" + (f" — {str(info)[:1500]}" if info != "" else ""))

def pick(mod, names, ns, fname="cloudphoned.py"):
    want = set(names)
    for node in mod.body:
        nm = None
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)): nm = node.name
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name): nm = node.targets[0].id
        if nm in want: exec(compile(ast.Module(body=[node], type_ignores=[]), fname, "exec"), ns)
    return ns

def load_mod(name, rel):
    td = tempfile.mkdtemp(prefix=f"t0612d_{name}_")
    os.environ["CB_HOME"] = td
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(m)
    shutil.rmtree(td, ignore_errors=True)
    return m

HOME = tempfile.mkdtemp(prefix="t0612d_"); os.makedirs(os.path.join(HOME, "redroid"))
open(os.path.join(HOME, "cloudphone.conf"), "w").write("EMU=mumu\nNODE_ID=win3\n")
os.environ["BLUE_HOME"] = HOME
with contextlib.redirect_stdout(io.StringIO()): g = runpy.run_path(PHC, run_name="t0612d")
G = g["cmd_cpufair"].__globals__
plan = G["cpufair_plan"]
T = 1_796_530_000.0

# ========================================================================= 1. cpufair_plan
print("1. cpufair_plan — chọn máy dời")
ck("mặc định: nhóm nóng ≥ 35% · lệch ≥ 15 điểm · tối đa 2 máy / lượt · nghỉ 900 giây · chặn 6 giờ",
   G["CF_MIN"] == 35 and G["CF_DIFF"] == 15 and G["CF_MAX"] == 2 and G["CF_COOL_S"] == 900 and G["CF_DENY_S"] == 6 * 3600 and G["CF_ON"] is True)
G36 = lambda a, b: [{"n": 36, "pct": a}, {"n": 36, "pct": b}]
mv, inf = plan(G36(30, 5), {"a": {"g": 0, "use": 3}}, {}, T)
ck("máy chủ rảnh (nhóm nóng 30% < 35%) → không dời dù lệch 25 điểm", mv == [] and inf.get("why") == "ranh", (mv, inf))
mv, inf = plan(G36(50, 40), {"a": {"g": 0, "use": 2}}, {}, T)
ck("lệch 10 điểm (< 15) → không dời", mv == [] and inf.get("why") == "deu", (mv, inf))
mv, inf = plan([{"n": 72, "pct": 80}], {"a": {"g": 0, "use": 2}}, {}, T)
ck("1 nhóm CPU → không dời", mv == [] and inf.get("why") == "1nhom", (mv, inf))
# Server 9 đo 06/12: 53% · 19% → bận 19.08 / 6.84 luồng → cần chuyển (19.08 − 12.96) = 6.12 luồng
vms = {"a": {"g": 0, "use": 6.0}, "b": {"g": 0, "use": 3.0}, "c": {"g": 0, "use": 1.0}, "d": {"g": 1, "use": 4.0}, "e": {"g": 0, "use": 12.0}}
mv, inf = plan(G36(53, 19), vms, {}, T)
ck("53% · 19% (36 + 36 luồng): cần chuyển ~6.1 luồng → dời máy 6.0 luồng (vừa khít nhất), KHÔNG dời máy 12 luồng (đảo chiều), không đụng máy ở nhóm nguội",
   abs(inf["need"] - 6.12) < 0.01 and mv == [("a", 0, 1, 6.0)] and inf["hot"] == 0 and inf["cold"] == 1 and inf["diff"] == 34.0, (mv, inf))
vms = {"a": {"g": 1, "use": 2.0}, "b": {"g": 1, "use": 2.2}, "c": {"g": 1, "use": 1.9}, "d": {"g": 1, "use": 2.1}}
mv, inf = plan(G36(10, 70), vms, {}, T)
ck("nhóm 2 nóng (10% · 70%, cần ~10.8 luồng) → dời TỐI ĐA 2 máy / lượt sang nhóm 1", len(mv) == 2 and all(x[1] == 1 and x[2] == 0 for x in mv), (mv, inf))
mv, _ = plan(G36(10, 70), vms, {"b": {"t": T - 100}, "d": {"t": T - 899}}, T)
ck("máy vừa dời (< 900 giây) KHÔNG dời lại (không đảo qua đảo lại)", sorted(x[0] for x in mv) == ["a", "c"], mv)
mv, _ = plan(G36(10, 70), vms, {"a": {"deny": T + 60}, "b": {"deny": T - 1}}, T)
ck("máy đang bị giả lập chặn (deny còn hạn) bỏ qua · hết hạn thì thử lại", "a" not in [x[0] for x in mv] and "b" in [x[0] for x in mv], mv)
mv, _ = plan(G36(70, 10), {"x": {"g": 0, "use": 0.01}, "y": {"g": None, "use": 3}}, {}, T)
ck("máy gần như không dùng CPU / chưa rõ nhóm → không dời", mv == [], mv)
# máy 64 + 8 luồng (BIOS tắt NUMA): nhóm 8 luồng 100% · nhóm 64 luồng 10%
mv, inf = plan([{"n": 64, "pct": 10}, {"n": 8, "pct": 100}], {"a": {"g": 1, "use": 3.0}, "b": {"g": 1, "use": 3.0}, "c": {"g": 1, "use": 1.5}}, {}, T)
ck("nhóm to / nhỏ khác nhau (64 + 8 luồng): nhóm 8 luồng đầy (8 + 6.4 luồng bận → mỗi nhóm 20%) → cần 6.4 luồng → dời 2 máy sang nhóm 64 luồng",
   abs(inf["need"] - 6.4) < 0.01 and [x[0] for x in mv] == ["a", "b"] and all(x[2] == 0 for x in mv), (mv, inf))
mv, _ = plan(G36(60, 20), {"p": {"g": 0, "use": 3.0}, "q": {"g": 0, "use": 3.0}}, {"q": {"home": 1}}, T)
ck("2 máy vừa khít như nhau → ưu tiên máy VỐN ở nhóm nguội (trả về nhà, RAM gần CPU)", mv and mv[0][0] == "q", mv)
mv, inf = plan(G36(60, 44), {"a": {"g": 0, "use": 5.0}}, {}, T)
ck("cần ~2.9 luồng, máy duy nhất dùng 5 luồng (> 1.5 × cần) → KHÔNG dời (dời xong lệch ngược)", mv == [] and inf["why"] == "khongkhop", (mv, inf))

# ========================================================================= 2. cmd_cpufair với kernel32 giả
print("2. cmd_cpufair — đo, dời luồng, ghim, chặn, --dry, --reset (Windows giả)")
class FK:
    """kernel32 giả: luồng {tid: [pid, nhóm]}, giờ CPU tiến trình, quyền chặn theo pid."""
    def __init__(self):
        self.th = {}; self.cpu = {}; self.deny = set(); self.groups = [36, 36]; self.sets = []; self.err = 0
    def GetActiveProcessorGroupCount(self): return len(self.groups)
    def GetActiveProcessorCount(self, g): return self.groups[g] if 0 <= g < len(self.groups) else 0
FKX = FK()
CPU = {"seq": []}
def fake_threads(pids): return {p: [t for t, v in sorted(FKX.th.items()) if v[0] == p] for p in pids if any(v[0] == p for v in FKX.th.values())}
def fake_ptimes(pids): return {p: FKX.cpu.get(p, 0) for p in pids if p in FKX.cpu}
def fake_tgroups(tids): return {t: FKX.th[t][1] for t in tids if t in FKX.th}
def fake_move(tids, grp):
    ok = den = bad = 0
    for t in tids:
        if t not in FKX.th: bad += 1; continue
        if FKX.th[t][1] == grp: ok += 1; continue
        if FKX.th[t][0] in FKX.deny: den += 1; continue
        FKX.th[t][1] = grp; ok += 1; FKX.sets.append((t, grp))
    return ok, den, bad
def fake_groups():
    v = CPU["seq"].pop(0)
    return v
def busy_snap(base, pcts, ns=(36, 36)):
    """_cpu_groups giả: {(nhóm, luồng): (bận, tổng)} — tổng mỗi luồng 3e7 (3 giây × 1e7) sau lần đầu."""
    a = {(g_, i): (0, 0) for g_, n in enumerate(ns) for i in range(n)}
    b = {(g_, i): (int(3e7 * pcts[g_] / 100), int(3e7)) for g_, n in enumerate(ns) for i in range(n)}
    return [a, b]
NOW = [T]
class FTime:
    @staticmethod
    def time(): return NOW[0]
    @staticmethod
    def sleep(s): NOW[0] += s; [FKX.cpu.__setitem__(p, FKX.cpu[p] + int(s * 1e7 * CPU["use"].get(p, 0))) for p in FKX.cpu]
G.update(_cf_k=lambda: FKX, _cf_threads=fake_threads, _cf_ptimes=fake_ptimes, _cf_tgroups=fake_tgroups, _cf_move=fake_move,
         _cpu_groups=fake_groups, time=FTime, _WIN=True)
PIDS = {}
G["_phone_pids"] = lambda: {k: list(v) for k, v in PIDS.items()}
G["load"] = lambda: {"phones": [{"name": n} for n in PIDS if n.startswith("cp_")]}
def run(dry=False, reset=False):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): G["cmd_cpufair"](argparse.Namespace(dry=dry, reset=reset))
    out = buf.getvalue(); line = [x for x in out.splitlines() if x.startswith("CPUFAIR ")]
    return out, (json.loads(line[-1][8:]) if line else None)
def state(): return json.load(open(os.path.join(HOME, "redroid", "cpufair.json"), encoding="utf-8"))

# 4 máy ở nhóm 0 (mỗi máy 2 tiến trình MuMuVMMHeadless, 3 luồng / tiến trình), 1 máy ở nhóm 1 · máy không phải cp_ (máy mẫu) bỏ qua
tid = 1000
for i, nm in enumerate(["cp_a", "cp_b", "cp_c", "cp_d", "cp_e", "tpl_x"]):
    gp = 1 if nm == "cp_e" else 0
    PIDS[nm] = [100 + 10 * i, 101 + 10 * i]
    for p in PIDS[nm]:
        FKX.cpu[p] = 0
        for _ in range(3): FKX.th[tid] = [p, gp]; tid += 1
CPU["use"] = {100: 2.0, 101: 0.5, 110: 1.5, 111: 0.5, 120: 4.0, 121: 1.0, 130: 0.2, 131: 0.1, 140: 1.0, 141: 0.0, 150: 9.0, 151: 9.0}
CPU["seq"] = busy_snap(None, [55, 15])
out, r = run()
st = state()
ck("đo đúng % từng nhóm (55% · 15%) + CPU từng máy (cp_a 2.5 luồng) + 5 máy cp_ (máy mẫu bỏ qua)",
   r and r["ok"] and [x["pct"] for x in r["grp"]] == [55.0, 15.0] and [x["n"] for x in r["grp"]] == [36, 36] and r["n"] == 5, (r, out))
# bận 19.8 / 5.4 → cần 7.2 luồng: cp_c 5.0 (|2.2|) → còn 2.2 → cp_b 2.0 (|0.2|) khít hơn cp_a 2.5 (|0.3|)
ck("cần ~7.2 luồng → dời cp_c (5 luồng) rồi cp_b (2.0 luồng — khít phần còn lại hơn cp_a 2.5) sang nhóm 2 — mọi luồng của CẢ 2 tiến trình",
   [m["n"] for m in r["moved"]] == ["cp_c", "cp_b"] and all(FKX.th[t][1] == 1 for t in FKX.th if FKX.th[t][0] in (110, 111, 120, 121))
   and all(FKX.th[t][1] == 0 for t in FKX.th if FKX.th[t][0] in (100, 101, 130, 131)), (r, out))
ck("báo CPUFAIR_ACT từng máy (nhóm đếm từ 1, kèm % 2 nhóm)", "CPUFAIR_ACT cp_c: dời sang nhóm CPU 2" in out and "nhóm 1: 55% · nhóm 2: 15%" in out, out)
ck("sổ cpufair.json: ghim (pin 1) + nhà (home 0) + giờ dời + pid · kết quả có số máy mỗi nhóm sau khi dời",
   st["phones"]["cp_c"]["pin"] == 1 and st["phones"]["cp_c"]["home"] == 0 and st["phones"]["cp_c"]["t"] == T
   and st["phones"]["cp_c"]["pids"] == [120, 121] and r["vm"] == [2, 3] and r["pinned"] == 2 and "tpl_x" not in st["phones"], (st, r))
# luồng mới sinh ở nhóm cũ → lượt sau dời nốt
FKX.th[5000] = [120, 0]; FKX.sets.clear()
CPU["seq"] = busy_snap(None, [40, 35]); NOW[0] += 60
out, r = run()
ck("lượt sau: 2 nhóm đều (40% · 35%) → không dời thêm · luồng MỚI SINH của máy đã ghim được dời nốt sang nhóm 2",
   r["moved"] == [] and r["why"] == "deu" and FKX.th[5000][1] == 1 and (5000, 1) in FKX.sets and r["rep"] == 1, (r, FKX.sets))
# máy khởi động lại (đổi pid) → bỏ ghim
PIDS["cp_b"] = [900, 901]; FKX.cpu.update({900: 0, 901: 0}); CPU["use"].update({900: 1.0, 901: 1.0})
for p in (900, 901): FKX.th[tid] = [p, 0]; tid += 1
CPU["seq"] = busy_snap(None, [40, 35]); NOW[0] += 60
out, r = run(); st = state()
ck("máy đã ghim khởi động lại (PID mới) → bỏ ghim + bỏ giờ nghỉ, nhà = nhóm Windows mới chia (0) · máy khác giữ ghim",
   "pin" not in st["phones"]["cp_b"] and "t" not in st["phones"]["cp_b"] and st["phones"]["cp_b"]["home"] == 0
   and st["phones"]["cp_b"]["pids"] == [900, 901] and st["phones"]["cp_c"]["pin"] == 1, st)
# giả lập chặn quyền đổi luồng
FKX.deny = {100, 101, 130, 131, 900, 901}
CPU["seq"] = busy_snap(None, [70, 10]); NOW[0] += 1000; t0 = NOW[0]
out, r = run(); st = state()
ck("giả lập CHẶN đổi luồng → ghi deny 6 giờ + báo 'KHÔNG dời được', máy không bị coi là đã dời",
   r["deny"] == 2 and out.count("KHÔNG dời được — giả lập chặn đổi luồng") == 2 and sorted(n for n in st["phones"] if st["phones"][n].get("deny")) == ["cp_a", "cp_b"]
   and all(float(st["phones"][n]["deny"]) == t0 + 6 * 3600 for n in ("cp_a", "cp_b"))
   and r["moved"] == [] and not any(st["phones"][n].get("pin") is not None for n in ("cp_b", "cp_d", "cp_a")), (r, out))
FKX.deny = set()
# --dry: không đổi luồng, không ghi sổ
before = {k: list(v) for k, v in FKX.th.items()}; st0 = state(); FKX.sets.clear()
CPU["seq"] = busy_snap(None, [15, 75]); NOW[0] += 1000
out, r = run(dry=True)
ck("--dry: chỉ báo máy sẽ dời (dry), KHÔNG đổi luồng, KHÔNG ghi sổ", r["moved"] and all(m.get("dry") for m in r["moved"]) and FKX.th == before and state() == st0 and not FKX.sets, (r, FKX.sets))
# làm mượt: TB với lần đo trước (≤ 3 phút, chưa dời máy nào)
CPU["seq"] = busy_snap(None, [30, 25]); NOW[0] += 1000
out, r1 = run()
CPU["seq"] = busy_snap(None, [45, 25]); NOW[0] += 60
out, r2 = run()
ck("làm mượt: lần trước 30% · 25%, lần này 45% · 25% (lệch 20) → TB 37.5% · 25% (lệch 12.5) → KHÔNG dời (CPU vọt lên chốc lát)",
   r1["moved"] == [] and [x["pct"] for x in r2["grp"]] == [37.5, 25.0] and r2["moved"] == [] and r2["why"] == "deu", (r1, r2))
CPU["seq"] = busy_snap(None, [45, 25]); NOW[0] += 600
out, r3 = run()
ck("… lần đo trước cũ quá 3 phút → dùng số đo mới (45% · 25%)", [x["pct"] for x in r3["grp"]] == [45.0, 25.0], r3)
ck("vừa dời máy → bỏ số TB cũ (lần sau đo mới hẳn, không dời quá tay)", G["_cf_save"] and "\"ema\": {} if moved else" in PCS)
# --reset: trả về nhóm gốc
out, r = run(reset=True); st = state()
ck("… lần đo mới lệch thật (45% · 25%) → dời cp_d (máy duy nhất không bị chặn / không đang nghỉ ở nhóm nóng)", [m["n"] for m in r3["moved"]] == ["cp_d"], r3)
ck("--reset (admin tắt trên web): máy đã dời (cp_c, cp_d) trả về nhóm gốc 1 · sổ xoá",
   r["ok"] and r["reset"] == 2 and all(FKX.th[t][1] == 0 for t in FKX.th if FKX.th[t][0] in (120, 121, 130, 131)) and st["phones"] == {}
   and "cp_c: trả về nhóm CPU 1" in out and "cp_d: trả về nhóm CPU 1" in out, (r, out))
FKX.groups = [72]
out, r = run()
ck("máy 1 nhóm CPU → báo '1 nhom CPU', không đo, không dời", r == {"ok": False, "why": "1 nhom CPU"}, r)
FKX.groups = [36, 36]; G["CF_ON"] = False
out, r = run()
ck("CPU_FAIR=0 → báo off", r == {"ok": False, "why": "off"}, r)
G["CF_ON"] = True
ck("lệnh 'phonectl cpufair [--dry] [--reset]' có trong bảng lệnh", 'cf = s.add_parser("cpufair"); cf.add_argument("--dry", action="store_true"); cf.add_argument("--reset", action="store_true"); cf.set_defaults(f=cmd_cpufair)' in PCS)
ck("kernel32 RIÊNG (use_last_error) — không đổi argtypes của ctypes.windll.kernel32 dùng chung · SetThreadGroupAffinity / Toolhelp32 / GetProcessTimes",
   'ctypes.WinDLL("kernel32", use_last_error=True)' in PCS and "k.SetThreadGroupAffinity(h, ctypes.byref(ga), None)" in PCS
   and "k.CreateToolhelp32Snapshot(4, 0)" in PCS and "k.OpenThread(0x0020 | 0x0040, 0, int(tid))" in PCS and "k.OpenProcess(0x1000, 0, int(pid))" in PCS)
mv_src = PCS[PCS.index("def _cf_move("):PCS.index("def _cf_save(")]
ck("_cf_move: luồng đã ở nhóm đích để nguyên · lỗi 5 = bị chặn · mặt nạ = mọi luồng của nhóm", "int(cur.Group) == int(g): ok += 1; continue" in mv_src
   and "ctypes.get_last_error() == 5" in mv_src and "ga.Mask = (1 << n) - 1" in mv_src)

# ========================================================================= 3. cloudphoned
print("3. cloudphoned — vòng cân CPU, công tắc web, metrics.cpu_fair")
class R:
    def __init__(self, out, rc=0): self.stdout, self.stderr, self.returncode = out, "", rc
CALLS = []
SITE = {"v": {}}
class StopLoop(Exception): pass
SL = {"n": 0, "max": 1}
def fsleep(s):
    if s == 90: return
    SL["n"] += 1
    if SL["n"] >= SL["max"]: raise StopLoop()
RUNOUT = {"o": ""}
def frun(args, **kw): CALLS.append(list(args)); return R(RUNOUT["o"])
C = {"json": json, "WIN": True, "EMU_NONE": False, "_f": lambda k, d: d, "PHONECTL": "phonectl.py", "_site_data": lambda age=300: SITE["v"],
     "subprocess": types.SimpleNamespace(run=frun), "time": types.SimpleNamespace(time=lambda: NOW[0], sleep=fsleep)}
pick(CPM, ("CF_ON", "_cfair", "cf_site_on", "_cf_loop", "cf_metric"), C)
ck("CF_ON: Windows + có giả lập + CPU_FAIR khác 0", C["CF_ON"] is True and pick(CPM, ("CF_ON",), dict(C, _f=lambda k, d: 0 if k == "CPU_FAIR" else d))["CF_ON"] is False
   and pick(CPM, ("CF_ON",), dict(C, EMU_NONE=True))["CF_ON"] is False)
ck("công tắc web: chưa đặt / true → BẬT · false / 0 / 'off' → TẮT",
   all((SITE.update(v=v) or C["cf_site_on"]()) == want for v, want in (({}, True), ({"cpu_fair": True}, True), ({"cpu_fair": False}, False), ({"cpu_fair": "0"}, False), ({"cpu_fair": "off"}, False))))
SITE["v"] = {}
RUNOUT["o"] = 'CPUFAIR_ACT cp_c: dời sang nhóm CPU 2 (máy dùng 5.0 luồng)\nCPUFAIR {"ok": true, "t": 1796530003, "grp": [{"n": 36, "pct": 55.0}, {"n": 36, "pct": 15.0}], "vm": [3, 2], "use": [8.0, 7.5], "n": 5, "unk": 0, "diff": 40.0, "need": 7.2, "why": "", "moved": [{"n": "cp_c", "f": 0, "to": 1, "u": 5.0}], "pinned": 1, "deny": 0, "rep": 0, "cfg": [35.0, 15.0, 2, 900]}\n'
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    try: C["_cf_loop"]()
    except StopLoop: pass
m = C["cf_metric"]()
ck("_cf_loop gọi 'python3 phonectl.py cpufair' · in [cân CPU] · lưu kết quả + sổ dời 24 giờ",
   CALLS[-1] == ["python3", "phonectl.py", "cpufair"] and "[cân CPU] cp_c: dời sang nhóm CPU 2" in buf.getvalue() and C["_cfair"]["res"]["pinned"] == 1
   and len(C["_cfair"]["log"]) == 1, (CALLS, buf.getvalue()))
ck("cf_metric: % + số luồng từng nhóm · số máy / luồng máy mỗi nhóm · đã dời 24 giờ · dời gần đây · ngưỡng",
   m == {"t": 1796530003, "g": [55.0, 15.0], "n": [36, 36], "vm": [3, 2], "use": [8.0, 7.5], "pin": 1, "deny": 0, "unk": 0, "why": "",
         "mv24": 1, "last": [{"n": "cp_c", "to": 1, "t": int(NOW[0])}], "cfg": [35.0, 15.0, 2, 900]}, m)
NOW[0] += 301
ck("kết quả cũ hơn 5 phút → không báo (máy chủ ngừng đo thì web không hiện số cũ)", C["cf_metric"]() is None)
SITE["v"] = {"cpu_fair": False}; RUNOUT["o"] = 'CPUFAIR_ACT cp_c: trả về nhóm CPU 1 (7 luồng)\nCPUFAIR {"ok": true, "reset": 1, "t": 1796531000}\n'
SL.update(n=0, max=3); n0 = len(CALLS)
with contextlib.redirect_stdout(io.StringIO()):
    try: C["_cf_loop"]()
    except StopLoop: pass
ck("admin TẮT trên web → gọi 'cpufair --reset' ĐÚNG 1 lần (các vòng sau không gọi) · web thấy 'đang tắt'",
   CALLS[n0:] == [["python3", "phonectl.py", "cpufair", "--reset"]] and C["_cfair"]["off"] is True and C["cf_metric"]() == {"off": True, "t": 1796531000}
   and (NOW.__setitem__(0, NOW[0] + 900) or C["cf_metric"]() == {"off": True, "t": 1796531000}), CALLS[n0:])
SITE["v"] = {}; RUNOUT["o"] = 'CPUFAIR {"ok": false, "why": "1 nhom CPU"}\n'; SL.update(n=0, max=1)
with contextlib.redirect_stdout(io.StringIO()):
    try: C["_cf_loop"]()
    except StopLoop: pass
ck("bật lại → gọi 'cpufair' thường", CALLS[-1] == ["python3", "phonectl.py", "cpufair"])
ck("cloudphoned: chạy luồng _cf_loop khi khởi động · metrics.cpu_fair trong heartbeat · dòng khởi động nhắc cân CPU",
   "if CF_ON and not emu_none(): threading.Thread(target=_cf_loop, daemon=True).start()" in CPD and 'if cf_: metrics["cpu_fair"] = cf_' in CPD
   and '" Cân CPU giữa 2 CPU (dời máy ảo từ CPU nóng sang CPU nguội)." if CF_ON else ""' in CPD)

# ========================================================================= 4. Web
print("4. Web admin (web-3.33)")
i0 = WEB.index("function cfOn() {"); i1 = WEB.index("function cpuTip(m) {")
js = ("const esc = s => String(s).replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'})[c]);\n"
      "let SITE = {}; const $ = () => null;\n" + WEB[i0:i1] +
      "\nconst out = {};\n"
      "out.on0 = cfOn(); SITE = {cpu_fair: false}; out.off1 = cfOn(); SITE = {cpu_fair: 'off'}; out.off2 = cfOn(); SITE = {cpu_fair: true}; out.on1 = cfOn();\n"
      "out.none = cpuFair({});\n"
      "out.off = cpuFair({cpu_fair: {off: true, t: 1}});\n"
      "out.a = cpuFair({cpu_fair: {t: 1, g: [55, 15], n: [36, 36], vm: [3, 2], use: [8, 7.5], pin: 1, deny: 0, why: '', mv24: 4, last: [{n: 'cp_c', to: 1, t: 1}], cfg: [35, 15, 2, 900]}});\n"
      "out.b = cpuFair({cpu_fair: {t: 1, g: [10, 100], n: [64, 8], vm: [9, 1], pin: 0, deny: 2, why: 'deu', mv24: 0, cfg: [35, 15, 2, 900]}});\n"
      "console.log(JSON.stringify(out));\n")
tf = os.path.join(HOME, "web.js"); open(tf, "w", encoding="utf-8").write(js)
try:
    r = subprocess.run(["node", tf], capture_output=True, text=True, encoding="utf-8", timeout=60); W = json.loads(r.stdout or "{}") if r.returncode == 0 else {"err": r.stderr[:800]}
except Exception as e: W = {"err": repr(e)}
ck("cfOn: chưa đặt / true → BẬT · false / 'off' → TẮT", W.get("on0") is True and W.get("off1") is False and W.get("off2") is False and W.get("on1") is True, W)
ck("cpuFair: máy chủ cũ (không có cpu_fair) → không hiện · admin tắt → 'đang tắt'", W.get("none") == "" and "đang tắt" in (W.get("off") or ""), W)
ck("cpuFair 36 + 36: 'CPU 1: 3 máy · CPU 2: 2 máy · đã dời 4 lượt/24h · 1 máy đang chạy ở CPU mới' + giải thích (% từng CPU, dời gần đây)",
   "CPU 1: 3 máy · CPU 2: 2 máy · đã dời 4 lượt/24h · 1 máy đang chạy ở CPU mới" in (W.get("a") or "") and "CPU 1 55% (36 luồng) · CPU 2 15% (36 luồng)" in (W.get("a") or "")
   and "cp_c → CPU 2" in (W.get("a") or ""), W.get("a"))
ck("cpuFair 64 + 8: gọi 'Nhóm' (không phải CPU) · '2 CPU đang đều' · máy bị chặn tô đỏ",
   "Nhóm 1: 9 máy · Nhóm 2: 1 máy · 2 CPU đang đều" in (W.get("b") or "") and "2 máy giả lập chặn dời" in (W.get("b") or ""), W.get("b"))
ck("thẻ máy chủ hiện dòng ⚖️ dưới % từng CPU · nút ⚖️ Cân CPU đầu danh sách (lưu settings.cpu_fair, hỏi lại khi tắt) · renderNodes cập nhật nút",
   re.search(r"\$\{cpuEach\(m\)\}\r?\n        \$\{cpuFair\(m\)\}", WEB) and 'id="cpa-cpufair"' in WEB and "saveSettings({ cpu_fair: !on }" in WEB
   and 'confirm("Tắt tự cân CPU cho MỌI máy chủ?' in WEB and "nodeBulkBar(); cfBtn();" in WEB)
bad = []
for i, b in enumerate(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", WEB, re.S)):
    if not b.strip(): continue
    p = os.path.join(HOME, f"blk{i}.js"); open(p, "w", encoding="utf-8").write(b)
    r = subprocess.run(["node", "--check", p], capture_output=True, text=True, encoding="utf-8")
    if r.returncode: bad.append((i, r.stderr[:300]))
ck("index.html: mọi khối <script> qua node --check", not bad, bad)

# ========================================================================= 5. Phát hành
print("5. Phát hành 06/12d")
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
sua = load_mod("sua_0612d", os.path.join("windows", "sua-tat-ca.py"))
grd = load_mod("grd_0612d", os.path.join(".github", "guard", "check.py"))
ck("phonectl PCTL_SUB 06/12d · cb-gen ≥ 2026120604", re.search(r'^PCTL_SUB = "10/12[efj]"', PCS, re.M) and gen(PCS) >= 2026120604)
ck("cloudphoned CPD_VER 06/12d · cb-gen ≥ 2026120604 · dòng khởi động 06/12d",
   'CPD_VER = "10/12z"' in CPD and gen(CPD) >= 2026120604 and 'print(f"cloudphoned bản 10/12z chạy' in CPD)
ck("sua-tat-ca VER 06/12d · cb-gen ≥ 2026120604 · FILES (cloudphoned + phonectl) · MARK_RUN · lịch sử · MUST khớp guard",
   sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120604
   and ("cloudphoned.py", "cloudphoned.py", "cloudphoned bản 10/12z", "cloudphoned") in sua.FILES
   and ("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "10/12j"', None) in sua.FILES
   and sua.MARK_RUN["cloudphoned"] == "cloudphoned bản 10/12z" and "#        06/12d — ⚖️ CÂN CPU GIỮA 2 CPU" in SUA
   and "def _cf_loop(" in sua.MUST["cloudphoned.py"] and "def cpufair_plan(" in sua.MUST["phonectl.py"]
   and tuple(sua.MUST["cloudphoned.py"]) == tuple(grd.MUST["cloudphoned.py"]) and tuple(sua.MUST["phonectl.py"]) == tuple(grd.MUST["windows/phonectl.py"]))
ck("MỌI dấu bản / lớp bảo vệ trong FILES + MUST có thật trong file", all(mark in open(os.path.join(ROOT, gp), encoding="utf-8").read() for gp, _l, mark, _s in sua.FILES)
   and all(x in CPD for x in sua.MUST["cloudphoned.py"]) and all(x in PCS for x in sua.MUST["phonectl.py"]))

shutil.rmtree(HOME, ignore_errors=True)
print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
