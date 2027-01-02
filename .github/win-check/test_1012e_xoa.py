# -*- coding: utf-8 -*-
"""10/12e — chủ shop 10/12 11:42: "nền mới áp dụng cho máy mới hoặc đổi Android, máy cũ tự chuyển dần, không cần động đến — cho đỡ lỗi"
   + "máy nào đã không chạy quá 7 ngày xoá sạch cho gọn, xoá sâu vào bên trong, lắm tab lỗi không xoá được". Thử bằng đồ giả:
   1. stale_due: máy sót (không phải máy khách) tắt ≥ 7 ngày → xoá; máy khách / máy mẫu / máy gốc / web còn thuê / vừa chạy → không
   2. _deep_rm: dời thư mục máy ảo → giả lập hết thấy → xoá hẳn; giả lập VẪN thấy → trả lại như cũ; thư mục bị giữ → không đụng
   3. _kill_named: lệnh xoá của giả lập không ăn 3 lần → xoá sâu (chỉ máy đang tắt)
   4. _kill_idx: máy sót thuộc máy khách (trùng ô / cổng / tên) → không xoá
   5. máy cũ đang chạy: lượt canh không cập nhật CloudBlue Home, không gửi nền · cloudphoned tắt lượt đặt nền mọi máy
   6. phát hành 10/12e
   Chạy: python3 .github/win-check/test_1012e_xoa.py"""
import ast, contextlib, io, os, re, shutil, sys, tempfile, time as _tm, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:1500], flush=True)


def quiet(f, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): r = f(*a, **k)
    return r, buf.getvalue()


PCS = open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read()
CPD = open(os.path.join(ROOT, "cloudphoned.py"), encoding="utf-8").read()
SUA = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
GRD = open(os.path.join(ROOT, ".github", "guard", "check.py"), encoding="utf-8").read()
PCM = ast.parse(PCS)


def pick(names, g):
    for node in PCM.body:
        if isinstance(node, (ast.FunctionDef, ast.Assign)) and (getattr(node, "name", None) in names or
                                                               (isinstance(node, ast.Assign) and any(getattr(t, "id", "") in names for t in node.targets))):
            exec(compile(ast.Module(body=[node], type_ignores=[]), "phonectl.py", "exec"), g)
    return g


def port_of(i): return 16384 + 32 * int(i)
def is_tpl(n): return str(n or "").startswith("tpl_")

# ============================================================== 1. stale_due
print("1. máy sót tắt ≥ 7 ngày")
G = {"STALE_DAYS": 7.0, "_is_tpl_name": is_tpl, "port_of": port_of}
pick({"stale_due"}, G)
D = 86400; T = 100 * D
V = {0: {"name": "MuMu", "running": False}, 1: {"name": "cp_aaa", "running": False}, 2: {"name": "tpl_a12", "running": False},
     3: {"name": "spare_1", "running": False}, 4: {"name": "test1", "running": False}, 5: {"name": "", "running": False},
     6: {"name": "cp_bbb", "running": False}, 7: {"name": "old2", "running": True}, 8: {"name": "cp_ccc", "running": False},
     9: {"name": "Android Device-9", "running": False}, 10: {"name": "x10", "running": False}}
PH = [{"name": "cp_aaa", "idx": 1, "port": port_of(1)}, {"name": "cp_zzz", "idx": 99, "port": port_of(10)}]
LU = {i: T - 9 * D for i in V}; LU[6] = T - 2 * D; LU[4] = None
out = G["stale_due"](V, PH, {"cp_ccc", f"port:{port_of(9)}"}, LU, T)
got = sorted(i for i, _ in out)
ck("chỉ máy sót tắt ≥ 7 ngày: #5 (MuMu đọc hỏng — không tên) → xoá", got == [5], out)
ck("… không bao giờ: máy gốc #0 · máy khách #1 · máy mẫu tpl_ · máy dựng sẵn spare_ · đang chạy", not {0, 1, 2, 3, 7} & set(got))
ck("… không đụng: chưa đủ 7 ngày (#6) · không đọc được ổ đĩa (#4) · web còn thuê theo tên (#8) / theo cổng (#9) · trùng cổng máy khách (#10)",
   not {4, 6, 8, 9, 10} & set(got))
ck("STALE_DAYS = 0 → tắt hẳn", G["stale_due"](V, PH, set(), LU, T, days=0) == [])
LU2 = dict(LU); LU2[4] = T - 8 * D
ck("máy thử admin tạo tay (#4) tắt 8 ngày, web không có → xoá", 4 in [i for i, _ in G["stale_due"](V, PH, set(), LU2, T)])

# ============================================================== 2. _deep_rm
print("\n2. xoá sâu (dời thư mục → kiểm → xoá / trả lại)")
TMP = tempfile.mkdtemp(); VMS = os.path.join(TMP, "vms")
def mkvm(i):
    d = os.path.join(VMS, f"MuMuPlayer-12.0-{i}"); os.makedirs(os.path.join(d, "configs"), exist_ok=True)
    open(os.path.join(d, "configs", "vm_config.json"), "w").write("{}"); return d
STATE = {"v": {}, "see_dir": True}
def vms_sure():
    out = {}
    for i, x in STATE["v"].items():
        if STATE["see_dir"] and not os.path.isdir(os.path.join(VMS, f"MuMuPlayer-12.0-{i}")): continue
        out[i] = dict(x)
    return out
G2 = {"EMU": "mumu", "MUMU": TMP, "DEEP_RM": True, "TRASH_PFX": ".cbxoa_", "EMU_NAME": "MuMu", "os": os, "re": re, "time": types.SimpleNamespace(time=_tm.time, sleep=lambda s: None),
      "shutil": shutil, "vms_sure": vms_sure, "_is_tpl_name": is_tpl, "_vmdata_rm_if_gone": lambda n: None, "port_of": port_of}
pick({"_vm_dir", "_vm_root", "_deep_rm", "_trash_sweep"}, G2)
d5 = mkvm(5); mkvm(15); STATE["v"] = {0: {"name": "MuMu", "running": False}, 5: {"name": "cp_x", "running": False}, 15: {"name": "cp_y", "running": False}}
r, out = quiet(G2["_deep_rm"], 5, "cp_x")
ck("giả lập hết thấy máy sau khi dời thư mục → xoá hẳn thư mục, máy #15 (số gần giống) còn nguyên",
   r is True and not os.path.exists(d5) and os.path.isdir(os.path.join(VMS, "MuMuPlayer-12.0-15")) and not [x for x in os.listdir(VMS) if x.startswith(".cbxoa_")], (r, out, os.listdir(VMS)))
d5 = mkvm(5); STATE["v"][5] = {"name": "cp_x", "running": False}; STATE["see_dir"] = False
r, out = quiet(G2["_deep_rm"], 5, "cp_x")
ck("giả lập VẪN thấy máy (danh sách không theo thư mục) → trả tên thư mục về như cũ, không mất gì", r is False and os.path.isfile(os.path.join(d5, "configs", "vm_config.json")) and "trả lại" in out, out)
STATE["see_dir"] = True; STATE["v"][5]["running"] = True
r, _ = quiet(G2["_deep_rm"], 5, "cp_x")
ck("máy đang chạy → không đụng", r is False and os.path.isdir(d5))
STATE["v"][5]["running"] = False
ck("máy gốc #0 / máy mẫu tpl_ → không bao giờ", quiet(G2["_deep_rm"], 0, "MuMu")[0] is False and quiet(G2["_deep_rm"], 5, "tpl_a12")[0] is False)
STATE["v"][5]["name"] = "cp_khac"
ck("tên không khớp lúc kiểm lại (máy đã đổi) → không đụng", quiet(G2["_deep_rm"], 5, "cp_x")[0] is False and os.path.isdir(d5))
STATE["v"][5]["name"] = "cp_x"
_ren = os.rename
def ren_locked(a, b): raise PermissionError("in use")
G2["os"] = types.SimpleNamespace(path=os.path, listdir=os.listdir, rename=ren_locked, makedirs=os.makedirs)
r, out = quiet(G2["_deep_rm"], 5, "cp_x")
ck("thư mục đang bị giữ (máy chạy ngầm) → không đụng, báo", r is False and os.path.isdir(d5) and "đang bị giữ" in out, out)
G2["os"] = os
G2["DEEP_RM"] = False
ck("DEEP_RM=0 → tắt", quiet(G2["_deep_rm"], 5, "cp_x")[0] is False and os.path.isdir(d5))
G2["DEEP_RM"] = True
os.makedirs(os.path.join(VMS, ".cbxoa_MuMuPlayer-12.0-3_1"))
ck("_trash_sweep dọn thư mục .cbxoa_ còn sót (lần trước bị ngắt)", G2["_trash_sweep"]() == 1 and not [x for x in os.listdir(VMS) if x.startswith(".cbxoa_")])
shutil.rmtree(TMP, ignore_errors=True)

# ============================================================== 3. _kill_named → xoá sâu
print("\n3. lệnh xoá của giả lập không ăn → xoá sâu")
K = {"v": {0: {"name": "MuMu", "running": False}, 4: {"name": "cp_bad", "running": False}}, "deep": []}
G3 = {"vms_sure": lambda: {i: dict(x) for i, x in K["v"].items()}, "memuc": lambda *a, **k: types.SimpleNamespace(stdout="errcode -1", stderr=""),
      "time": types.SimpleNamespace(sleep=lambda s: None), "_vmdata_rm_if_gone": lambda n: None,
      "_deep_rm": lambda i, n: (K["deep"].append((i, n)), K["v"].pop(i, None), True)[-1]}
pick({"_kill_named"}, G3)
r, out = quiet(G3["_kill_named"], "cp_bad")
ck("remove lỗi 3 lần, máy tắt → _deep_rm(4, 'cp_bad') → True", r is True and K["deep"] == [(4, "cp_bad")], (r, K["deep"], out))
K["v"][4] = {"name": "cp_run", "running": True}; K["deep"].clear()
G3["memuc"] = lambda *a, **k: types.SimpleNamespace(stdout="", stderr="")
r, _ = quiet(G3["_kill_named"], "cp_run")
ck("máy vẫn chạy (tắt không được) → không xoá sâu", r is False and not K["deep"])

# ============================================================== 4. _kill_idx
print("\n4. xoá máy sót theo số máy")
class _L:
    def __init__(self, *a, **k): pass
    def __enter__(self): return self
    def __exit__(self, *a): return False
KI = {"v": {0: {"name": "MuMu", "running": False}, 7: {"name": "", "running": False}}, "rm": [], "phones": []}
def memuc4(*a, **k):
    KI["rm"].append(a); KI["v"].pop(int(a[2]), None); return types.SimpleNamespace(stdout="", stderr="")
G4 = {"_Lock": _L, "_long_busy": lambda: False, "vms_sure": lambda: {i: dict(x) for i, x in KI["v"].items()}, "_is_tpl_name": is_tpl,
      "load": lambda: {"phones": KI["phones"]}, "port_of": port_of, "memuc": memuc4, "_vmdata_rm_if_gone": lambda n: None,
      "time": types.SimpleNamespace(sleep=lambda s: None), "_deep_rm": lambda i, n: False}
pick({"_kill_idx"}, G4)
ck("máy không tên #7 (MuMu đọc hỏng) → remove -i 7 → mất", G4["_kill_idx"](7, "") is True and KI["rm"] == [("remove", "-i", 7)], KI["rm"])
KI["v"][7] = {"name": "x", "running": False}; KI["rm"].clear(); KI["phones"] = [{"name": "cp_k", "idx": 9, "port": port_of(7)}]
ck("ô / cổng đang ghi cho máy khách → không xoá", G4["_kill_idx"](7, "x") is False and not KI["rm"])
KI["phones"] = []; KI["v"][7]["running"] = True
ck("đang chạy → không xoá", G4["_kill_idx"](7, "x") is False and not KI["rm"])

# ============================================================== 5. máy cũ đang chạy: không đụng
print("\n5. máy cũ đang chạy không bị cập nhật giao diện / đặt nền")
ck("set_launcher có upgrade=… · bản mới chỉ cài khi upgrade (máy chưa từng cài thì vẫn cài)",
   "def set_launcher(name, port, force=False, quiet=False, st=None, upgrade=True):" in PCS
   and "if force or not have or (mark != ver and (upgrade or not mark)" in PCS)
ck("máy từng kẹt khởi động vì bản cũ (đã tắt app) → vẫn cài bản mới dù đang canh", "upgrade = healed = True                                # 10/12e: máy từng kẹt" in PCS)
ck("lượt canh (--guard, không --force) gọi upgrade=False", 'set_launcher(p["name"], p["port"], force=a.force, quiet=a.guard, st=st, upgrade=a.force or not a.guard)' in PCS)
ck("gửi nền cho CloudBlue Home CHỈ lúc vừa cài (máy mới / bật lại / khách gỡ)", 'if "cài" in did and home_bg(name, s_, force=True): pass' in PCS
   and 'if home_bg(name, s_, force="cài" in did)' not in PCS)
ck("cloudphoned: lượt đặt nền cho MỌI máy đang chạy mặc định TẮT (WP_ALL_S=0)", 'WP_ALL_S = max(0.0, _f("WP_ALL_S", 0))' in CPD)
ck("dondep --mocoi: máy sót tắt ≥ STALE_DAYS + dọn .cbxoa_ + DONDEP có 'stale'",
   "stale_due(v, st[\"phones\"], live_, lu, time.time())" in PCS and "tr = _trash_sweep() if (a.xoa and mocoi) else 0" in PCS and '"stale": len(stale)' in PCS)
ck("máy mất tên đã có lượt riêng → không xoá 2 lần", "stale = [(i, nm) for i, nm in stale if i not in {l_[0] for l_ in lost}]" in PCS)

# ============================================================== 6. phát hành
print("\n6. phát hành 10/12e")
def gen(s):
    m = re.search(r"cb-gen:\s*(\d+)", s); return int(m.group(1)) if m else 0
ck("phonectl PCTL_SUB 10/12e · cb-gen ≥ 2026121005", re.search(r'^PCTL_SUB = "10/12[efj]"', PCS, re.M) and gen(PCS) >= 2026121005)
ck("cloudphoned CPD_VER 10/12e · cb-gen ≥ 2026121005 · dòng khởi động", 'CPD_VER = "10/12z"' in CPD and gen(CPD) >= 2026121005 and 'print(f"cloudphoned bản 10/12z chạy' in CPD)
ck("sua-tat-ca VER 10/12e · FILES + MARK_RUN · lịch sử", re.search(r'^VER = "(10/12[e-j]|12/12[cfhij]|13/12[ab]|14/12[a-z]|15/12[a-z]|17/12[a-z]|19/12[a-z]|20/12[a-z]|22/12[a-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"', SUA, re.M) and gen(SUA) >= 2026121005
   and '("cloudphoned.py", "cloudphoned.py", "cloudphoned bản 10/12z", "cloudphoned")' in SUA
   and """("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "10/12j"', None)""" in SUA and 'MARK_RUN = {"cloudphoned": "cloudphoned bản 10/12z"' in SUA
   and "#        10/12e — 🧨" in SUA)
ck("MUST (sua-tat-ca + guard): _deep_rm + stale_due", SUA.count('"def _deep_rm(", "def stale_due("') == 1 and GRD.count('"def _deep_rm(", "def stale_due("') == 1)
ck("không lộ khoá bí mật trong mã mới", not re.search(r"sb_secret_[A-Za-z0-9]{20,}|sbp_[A-Za-z0-9]{20,}", CPD + PCS))

print(f"\n== {OK[0]} đạt · {OK[1] - OK[0]} hỏng")
sys.exit(0 if OK[0] == OK[1] else 1)
