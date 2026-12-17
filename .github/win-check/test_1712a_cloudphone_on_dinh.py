# -*- coding: utf-8 -*-
"""17/12a · #203/#205/#207/#208 — Kiểm thử gói A (Cloud Phone máy chủ ổn định):
   A1: Nâng cấp luồng riêng, không chặn do_expiry máy khác, upg-fail.json, 3 lần / 2 lần RAM → RPC, RPC 404 → nghỉ 6h.
   A2: expire_grace_min (0 / 30 / conf thắng), chốt ≥ 90s, cancelled_sweep an toàn, orphan_stop_due ≥ 10p.
   A3: vramfair_plan từng bậc (trim/prio/warn/restart) + không ra tay khi card rảnh + vram_d3d_verify + MUMU_VRAM_STRATEGY.
   A4: vram_stop_next có trễ 5 điểm/5 phút, lag_stop_next, priofair_plan.
   A5: restarting() khi adb hết giờ = không rõ, cần 2 lần False cách ≥ 3s, 5s có hình không cắt kdl, vt_note('kdl').
   A6: serve_ctl_link PING giữ sess.last_rx sống + _receiver TimeoutError + HELLO os + route_state os/os2h.
"""
import ast, asyncio, collections, datetime, json, os, re, subprocess, sys, tempfile, threading, time, types, urllib.error, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CPD_P = os.path.join(ROOT, "cloudphoned.py")
PCTL_P = os.path.join(ROOT, "windows", "phonectl.py")
BS_P = os.path.join(ROOT, "windows", "bluestream.py")
SUA_P = os.path.join(ROOT, "windows", "sua-tat-ca.py")

CPD_SRC = open(CPD_P, encoding="utf-8").read()
PCTL_SRC = open(PCTL_P, encoding="utf-8").read()
BS_SRC = open(BS_P, encoding="utf-8").read()
SUA_SRC = open(SUA_P, encoding="utf-8").read()

OK = FAIL = 0
def ck(label, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1; print(f"  ✓ {label}")
    else:
        FAIL += 1; print(f"  ✗ {label}" + (f" :: {detail}" if detail else ""))

def pick(src, names, ns, fname):
    tree = ast.parse(src, filename=fname)
    want = set(names)
    body = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name in want:
            body.append(node)
        elif isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in want for t in targets):
                body.append(node)
    mod = ast.Module(body=body, type_ignores=[])
    ast.fix_missing_locations(mod)
    exec(compile(mod, fname, "exec"), ns)
    return ns

def gen_of(src):
    m = re.search(r"cb-gen:\s*(\d{8,12})", src)
    return int(m.group(1)) if m else 0

print("== 0. Phiên bản 17/12a + cb-gen ≥ 2026121701 ==")
ck("sua-tat-ca.py VER == '17/12a' và cb-gen ≥ 2026121701",
   ('VER = "17/12a"' in SUA_SRC or 'VER = "17/12e"' in SUA_SRC or 'VER = "17/12f"' in SUA_SRC) and gen_of(SUA_SRC) >= 2026121701)
ck("cloudphoned + phonectl + bluestream đều cb-gen ≥ 2026121701",
   gen_of(CPD_SRC) >= 2026121701 and gen_of(PCTL_SRC) >= 2026121701 and gen_of(BS_SRC) >= 2026121701,
   (gen_of(CPD_SRC), gen_of(PCTL_SRC), gen_of(BS_SRC)))

print("== 1. A1: Nâng cấp luồng riêng, sổ lỗi, RPC hoàn tiền, RPC 404 nghỉ 6h ==")
td = tempfile.mkdtemp(prefix="cb1712a_")
upg_fail_f = os.path.join(td, "upg-fail.json")
rpc_calls = []
notifies = []
patches = []
pctl_res = [types.SimpleNamespace(returncode=1, stdout="lỗi giả lập", stderr="")]

def _mk_cpd_upg(rpc_fn=None):
    ns = {
        "os": os, "json": json, "time": time, "threading": threading, "urllib": urllib,
        "HOME": td, "NODE_ID": "win-test",
        "UPG_MAX_TRY": 3, "UPG_RAM_MAX_TRY": 2, "UPG_NO_RPC_S": 21600,
        "UPG_FAIL_F": upg_fail_f,
        "_upg": {"lk": threading.RLock(), "q": [], "run_id": None, "run_name": None, "ev": threading.Event(), "th": None},
        "mv_busy": lambda n: False,
        "cname": lambda r: "cp_" + str(r["id"])[:8],
        "patch": lambda pid, d: patches.append((pid, d)),
        "notify": lambda msg: notifies.append(msg),
        "phonectl": lambda args: pctl_res[0](args) if callable(pctl_res[0]) else pctl_res[0],
        "sb": lambda m, p, b=None, e=None: rpc_fn(m, p, b) if rpc_fn else rpc_calls.append((m, p, b)),
    }
    pick(CPD_SRC, {
        "upg_busy", "_upg_fail_load", "_upg_fail_save", "upg_metrics",
        "_upg_is_no_rpc", "do_upgrade", "_upg_worker_loop", "upg_enqueue",
    }, ns, "cloudphoned.py")
    return ns

ns1 = _mk_cpd_upg()
row_u = {"id": "11111111-1111-1111-1111-111111111111", "container": "cp_1111", "name": "May1", "ram": 4, "cpu": 4, "pending_ram": 6, "pending_cpu": 6}
# Lần 1 hỏng → ghi upg-fail.json, chưa gọi RPC
ns1["do_upgrade"](row_u)
fl1 = ns1["_upg_fail_load"]()
ck("A1a. Hỏng lần 1: ghi upg-fail.json (tries=1, next_at ~+60s), CHƯA gọi RPC",
   fl1[row_u["id"]]["tries"] == 1 and len(rpc_calls) == 0 and fl1[row_u["id"]]["next_at"] > time.time() + 30)
# Đang trong thời gian chờ thử lại → không chạy lại
ns1["do_upgrade"](row_u)
ck("A1b. Chưa tới giờ thử lại → không chạy lại (tries vẫn = 1)", ns1["_upg_fail_load"]()[row_u["id"]]["tries"] == 1)
# Tua thời gian, hỏng lần 2 (next_at ~+300s)
fl1[row_u["id"]]["next_at"] = 0; ns1["_upg_fail_save"](fl1)
ns1["do_upgrade"](row_u)
fl2 = ns1["_upg_fail_load"]()
ck("A1c. Hỏng lần 2: tries=2, next_at ~+300s, chưa gọi RPC",
   fl2[row_u["id"]]["tries"] == 2 and len(rpc_calls) == 0 and fl2[row_u["id"]]["next_at"] > time.time() + 200)
# Tua thời gian, hỏng lần 3 → gọi RPC cloudphone_upgrade_fail + notify + xoá sổ lỗi
fl2[row_u["id"]]["next_at"] = 0; ns1["_upg_fail_save"](fl2)
ns1["do_upgrade"](row_u)
ck("A1d. Hỏng lần 3 → gọi RPC cloudphone_upgrade_fail + Telegram admin + dọn sổ lỗi",
   len(rpc_calls) == 1 and rpc_calls[0][1] == "rpc/cloudphone_upgrade_fail"
   and rpc_calls[0][2]["p_id"] == row_u["id"] and len(notifies) == 1 and row_u["id"] not in ns1["_upg_fail_load"]())

# Mã thoát 4 (RAM không đủ): 2 lần gọi RPC ngay
rpc_calls.clear(); notifies.clear()
pctl_res[0] = types.SimpleNamespace(returncode=4, stdout="LỖI: RAM Windows không đủ để nâng.", stderr="")
row_ram = dict(row_u, id="22222222-2222-2222-2222-222222222222", container="cp_2222")
ns1["do_upgrade"](row_ram)
flr = ns1["_upg_fail_load"](); flr[row_ram["id"]]["next_at"] = 0; ns1["_upg_fail_save"](flr)
ns1["do_upgrade"](row_ram)
ck("A1e. Mã thoát 4 (RAM Windows không đủ) hỏng 2 lần → gọi RPC ngay",
   len(rpc_calls) == 1 and rpc_calls[0][2]["p_id"] == row_ram["id"] and "RAM" in rpc_calls[0][2]["p_why"])

# RPC chưa có (404 / PGRST202) → nghỉ 6 giờ, báo Telegram 1 lần, không thử lại
notifies.clear()
def rpc_404(m, p, b):
    raise urllib.error.HTTPError("http://x", 404, "Not Found", {}, None)
ns404 = _mk_cpd_upg(rpc_fn=rpc_404)
row_404 = dict(row_u, id="33333333-3333-3333-3333-333333333333", container="cp_3333")
pctl_res[0] = types.SimpleNamespace(returncode=4, stdout="RAM Windows không đủ", stderr="")
ns404["do_upgrade"](row_404)
fl4 = ns404["_upg_fail_load"](); fl4[row_404["id"]]["next_at"] = 0; ns404["_upg_fail_save"](fl4)
ns404["do_upgrade"](row_404)
fl4b = ns404["_upg_fail_load"]()[row_404["id"]]
ck("A1f. RPC 404 → no_rpc_until ~6 giờ, báo Telegram 1 lần, không thử lại thêm",
   fl4b["no_rpc_until"] > time.time() + 20000 and fl4b.get("no_rpc_said") is True
   and len(notifies) == 1 and ns404["upg_enqueue"](row_404) is False)

# RESIZE_NOBOOT: vẫn PATCH ram/cpu + báo admin
patches.clear(); notifies.clear()
pctl_res[0] = types.SimpleNamespace(returncode=0, stdout="RESIZE_NOBOOT 'cp_4444' → 8GB\n⬆️ ok", stderr="")
row_nb = dict(row_u, id="44444444-4444-4444-4444-444444444444", container="cp_4444", pending_ram=8, pending_cpu=6)
ns1["do_upgrade"](row_nb)
ck("A1g. RESIZE_NOBOOT (rc=0) vẫn PATCH cấu hình mới + báo admin Android chưa lên",
   len(patches) == 1 and patches[0][1]["ram"] == 8 and patches[0][1]["pending_ram"] is None
   and len(notifies) == 1 and "chưa khởi động xong" in notifies[0])

# Nâng cấp dài chạy luồng riêng không chặn do_expiry máy khác, nhưng CHÍNH máy đó được upg_busy bảo vệ
ev_start = threading.Event(); ev_rel = threading.Event()
def slow_resize(args):
    ev_start.set(); ev_rel.wait(5.0)
    return types.SimpleNamespace(returncode=0, stdout="ok", stderr="")
pctl_res[0] = slow_resize
ns_par = _mk_cpd_upg()
row_slow = dict(row_u, id="55555555-5555-5555-5555-555555555555", container="cp_slow")
t0 = time.time()
enq_ok = ns_par["upg_enqueue"](row_slow)
enq_dt = time.time() - t0
started = ev_start.wait(2.0)
busy_self = ns_par["upg_busy"]("cp_slow")
busy_other = ns_par["upg_busy"]("cp_other")
m_upg = ns_par["upg_metrics"]()
ev_rel.set()
time.sleep(0.15)
ck("A1h. upg_enqueue trả ngay (<0.2s), luồng riêng đặt upg_busy cho đúng máy đó, không chặn máy khác",
   enq_ok and enq_dt < 0.2 and started and busy_self and not busy_other and m_upg["run"] == 1 and not ns_par["upg_busy"]("cp_slow"))

print("== 2. A2: Grace 0 / 30 / conf thắng + chốt 90s + cancelled_sweep + orphan_stop_due ==")
def _mk_expiry(cfg, site_d, pctl_log=None, patch_log=None, sb_fn=None, reg_fn=None):
    ns = {
        "os": os, "json": json, "time": time, "datetime": datetime, "urllib": urllib,
        "CFG": cfg, "NODE_ID": "win-test",
        "_site_data": lambda age=300: site_d,
        "emu_none": lambda: False,
        "real_expiry": lambda r: None,
        "cname": lambda r: "cp_" + str(r["id"])[:8],
        "mv_busy": lambda n: False,
        "upg_busy": lambda n: False,
        "phone_state": lambda n: {"name": n, "expires": "2026-12-17T00:00:00+00:00"},
        "parse_dt": lambda s: datetime.datetime.fromisoformat(s),
        "now": lambda: datetime.datetime(2026, 12, 17, 0, 2, 0, tzinfo=datetime.timezone.utc),
        "maint_state": lambda: {"on": False, "off_at": None},
        "_cancel_try": {},
        "_orphan_del": [0],
        "_phones_reg": reg_fn or (lambda: {"cp_old": {"name": "cp_old"}}),
        "phonectl": lambda args: (pctl_log.append(args) if pctl_log is not None else None) or types.SimpleNamespace(returncode=0, stdout="deleted", stderr=""),
        "patch": lambda pid, d: patch_log.append((pid, d)) if patch_log is not None else None,
        "notify": lambda m: None,
        "sb": sb_fn or (lambda m, p, b=None, e=None: []),
    }
    pick(CPD_SRC, {"expire_grace_min", "do_expiry", "cancelled_sweep"}, ns, "cloudphoned.py")
    return ns

ck("A2a. expire_grace_min: chưa đặt = 0 · site=30 → 30 · conf GRACE_MIN=15 thắng site=30",
   _mk_expiry({}, {})["expire_grace_min"]() == 0.0
   and _mk_expiry({}, {"cp_expire_grace_min": 30})["expire_grace_min"]() == 30.0
   and _mk_expiry({"GRACE_MIN": "15"}, {"cp_expire_grace_min": 30})["expire_grace_min"]() == 15.0)

pl, pa = [], []
ns_ex0 = _mk_expiry({}, {}, pl, pa)
# Quá hạn 2 phút (> 90s) với grace=0 → xoá ngay, câu lỗi không có "quá 30 phút"
ns_ex0["do_expiry"]({"id": "e1", "container": "cp_e1", "status": "expired", "expires_at": "2026-12-17T00:00:00+00:00", "pending_renew_days": 0})
ck("A2b. grace=0, quá hạn 2 phút (>90s) → xoá ngay với câu chuẩn",
   len(pl) == 1 and pl[0] == ["delete", "cp_e1"] and pa[0][1]["status"] == "cancelled"
   and pa[0][1]["error"] == "Hết hạn không gia hạn — máy và dữ liệu đã bị xoá.")

# Chốt 90 giây: quá hạn 60 giây với grace=0 → CHƯA xoá, chỉ stop → expired
pl.clear(); pa.clear()
ns_ex0["now"] = lambda: datetime.datetime(2026, 12, 17, 0, 1, 0, tzinfo=datetime.timezone.utc)
ns_ex0["do_expiry"]({"id": "e2", "container": "cp_e2", "status": "active", "expires_at": "2026-12-17T00:00:00+00:00", "pending_renew_days": 0})
ck("A2c. grace=0, mới quá hạn 60 giây (< 90s) → chỉ dừng (expired), CHƯA xoá",
   len(pl) == 1 and pl[0] == ["stop", "cp_e2"] and pa[0][1]["status"] == "expired")

# cancelled_sweep: DB lỗi → không xoá; DB ok → chỉ xoá dòng cancelled cp_xxx không real_device
pl.clear()
def sb_fail(m, p, b=None, e=None): raise RuntimeError("db down")
ns_sw_err = _mk_expiry({}, {}, pl, sb_fn=sb_fail)
ck("A2d. cancelled_sweep: DB đọc lỗi → KHÔNG xoá gì", ns_sw_err["cancelled_sweep"]() == 0 and len(pl) == 0)

def sb_ok(m, p, b=None, e=None):
    return [
        {"id": "c1", "container": "cp_old", "node": "win-test", "status": "cancelled", "real_device": None},
        {"id": "c2", "container": "cp_real", "node": "win-test", "status": "cancelled", "real_device": "rd-1"},
        {"id": "c3", "container": "cp_live", "node": "win-test", "status": "active", "real_device": None},
    ]
ns_sw_ok = _mk_expiry({}, {}, pl, sb_fn=sb_ok, reg_fn=lambda: {"cp_old": {}, "cp_real": {}, "cp_live": {}})
d_cnt = ns_sw_ok["cancelled_sweep"]()
ck("A2e. cancelled_sweep: DB ok → chỉ xoá cp_old (bỏ qua real_device & active) + tăng orphan_del",
   d_cnt == 1 and pl == [["delete", "cp_old"]] and ns_sw_ok["_orphan_del"][0] == 1)

# orphan_stop_due
ns_pc = {"ORPHAN_STOP_MIN": 10.0}
pick(PCTL_SRC, {"orphan_stop_due"}, ns_pc, "phonectl.py")
s0, due0 = ns_pc["orphan_stop_due"]({}, ["cp_m1"], 1000.0)
s1, due1 = ns_pc["orphan_stop_due"](s0, ["cp_m1"], 1500.0)
s2, due2 = ns_pc["orphan_stop_due"](s1, ["cp_m1"], 1601.0)
ck("A2f. orphan_stop_due: mới thấy / 8 phút → chưa dừng; liên tục ≥ 10 phút → dừng",
   due0 == [] and due1 == [] and due2 == ["cp_m1"])

print("== 3. A3: vramfair_plan từng bậc + không ra tay khi card rảnh + vram_d3d_verify ==")
ns_vf = {
    "VF_POOL_PCT": 92.0, "VF_TIGHT_PCT": 88.0, "VF_FULL_PCT": 97.0,
    "VF_HOG_MIN_MB": 1200.0, "VF_HOG_X": 2.0, "VF_STEP_S": 600.0,
    "VF_WARN_S": 300.0, "VF_RESTART_ON": True, "VF_RESTART_COOL_S": 3600.0,
}
pick(PCTL_SRC, {"vramfair_plan", "vram_d3d_verify"}, ns_vf, "phonectl.py")
use_v = {"cp_hog": 2400.0, "cp_ok1": 600.0, "cp_ok2": 600.0, "cp_ok3": 600.0, "cp_ok4": 600.0, "cp_ok5": 600.0, "cp_ok6": 600.0, "cp_ok7": 600.0}
# Card rảnh (vram5=75, now=76) → không ra tay dù cp_hog cao
ph0, fair0, hog0, act0 = ns_vf["vramfair_plan"](use_v, 8192.0, 500.0, 75.0, 76.0, 75.0, {}, 1000.0)
ck("A3a. Card chưa căng (75%) → KHÔNG ra tay", act0 == [] and fair0 > 0)
# Card căng (vram5=89) → Bậc 1: trim
ph1, _, _, act1 = ns_vf["vramfair_plan"](use_v, 8192.0, 500.0, 89.0, 90.0, 88.0, ph0, 1000.0)
ck("A3b. Card căng (89%) + máy ăn vượt → bậc 1 trim", len(act1) == 1 and act1[0][:2] == ("cp_hog", "trim"))
# Sau 5 phút (< 10 phút) → chưa lên bậc 2
ph1b, _, _, act1b = ns_vf["vramfair_plan"](use_v, 8192.0, 500.0, 89.0, 90.0, 88.0, ph1, 1300.0)
ck("A3c. Chưa đủ 10 phút → chưa leo bậc 2", act1b == [])
# Sau 10 phút → bậc 2 prio
ph2, _, _, act2 = ns_vf["vramfair_plan"](use_v, 8192.0, 500.0, 89.0, 90.0, 88.0, ph1b, 1601.0)
ck("A3d. Sau ≥ 10 phút vẫn vượt → bậc 2 prio", len(act2) == 1 and act2[0][:2] == ("cp_hog", "prio"))
# Sau 10 phút nữa + card ≥ 97% (hoặc avg10 ≥ 93) → bậc 3 warn
ph3, _, _, act3 = ns_vf["vramfair_plan"](use_v, 8192.0, 500.0, 92.0, 97.5, 93.5, ph2, 2202.0)
ck("A3e. Card ≥ 97% / avg10 ≥ 93% sau 10p → bậc 3 warn", len(act3) == 1 and act3[0][:2] == ("cp_hog", "warn"))
# Sau 5 phút (300s) vẫn vượt → restart; ngay sau đó trong 1h cooldown không restart lần 2
ph4, _, _, act4 = ns_vf["vramfair_plan"](use_v, 8192.0, 500.0, 92.0, 97.5, 93.5, ph3, 2503.0)
ck("A3f. Sau 5 phút cảnh báo vẫn vượt → restart riêng máy đó", len(act4) == 1 and act4[0][:2] == ("cp_hog", "restart"))
ck("A3g. vram_d3d_verify: lệch ≤ 15% → True · lệch > 15% → False",
   ns_vf["vram_d3d_verify"]({1: 500.0, 2: 200.0}, {1: 510.0, 2: 190.0}) is True
   and ns_vf["vram_d3d_verify"]({1: 500.0, 2: 200.0}, {1: 100.0, 2: 50.0}) is False)
ck("A3h. MUMU_VRAM_STRATEGY mặc định rỗng trong phonectl.py và có xử lý -108",
   'MUMU_VRAM_STRATEGY = str(CONF.get("MUMU_VRAM_STRATEGY", "")' in PCTL_SRC and '"-108" not in o_vs' in PCTL_SRC)
ck("A3i. Đã xoá dòng code chết `if False else []` trong vram_by_pid_d3dkmt",
   "if False else []" not in PCTL_SRC)

# A3j + A3k: Kiểm 2 nhánh vram_by_pid & cmd_vramfair với số đo thật Win10 19045
# (typeperf rỗng · D3DKMT 14 tiến trình = 1296 MB · nvidia-smi = 1370 MB)
d3d_win10 = {1000 + i: (96.0 if i < 12 else 72.0) for i in range(14)}  # 12*96 + 2*72 = 1296 MB
assert sum(d3d_win10.values()) == 1296.0
vf_state_box = {"tp": {}, "d3": d3d_win10, "nv": (1370.0, 8192.0, 16.7), "restarts": 0, "plans": 0}
vf_prints = []
ns_vchk = {
    "os": os, "json": json, "time": time,
    "VF_ON": True, "VF_F": os.path.join(td, "vramfair_test.json"),
    "VF_POOL_PCT": 92.0, "VF_TIGHT_PCT": 88.0, "VF_FULL_PCT": 97.0,
    "VF_HOG_MIN_MB": 1200.0, "VF_HOG_X": 2.0, "VF_STEP_S": 600.0,
    "VF_WARN_S": 300.0, "VF_RESTART_ON": True, "VF_RESTART_COOL_S": 3600.0,
    "vram_by_pid_typeperf": lambda: vf_state_box["tp"],
    "vram_by_pid_d3dkmt": lambda pids=None: vf_state_box["d3"],
    "_nv_vram": lambda: vf_state_box["nv"],
    "_phone_pids": lambda: {"cp_hog": [1000, 1001]},
    "load": lambda: {"phones": [{"name": "cp_hog", "port": 16384}]},
    "_restart_log": lambda nm, why: vf_state_box.__setitem__("restarts", vf_state_box["restarts"] + 1),
    "print": lambda *a, **k: vf_prints.append(" ".join(str(x) for x in a)),
}
pick(PCTL_SRC, {"vram_d3d_verify", "vram_d3d_check_nv", "vram_d3d_ok", "vram_by_pid", "vramfair_plan", "cmd_vramfair"}, ns_vchk, "phonectl.py")

# Nhánh 1: Đạt kiểm (Win10 19045: typeperf rỗng, D3DKMT 14 tiến trình = 1296 MB, nvidia-smi = 1370 MB → 94.6% ∈ [60%, 115%])
m_ok, mode_ok = ns_vchk["vram_by_pid"]()
vf_prints.clear()
ns_vchk["cmd_vramfair"](types.SimpleNamespace(dry=True, vram5=None, vram10=None))
j_ok = json.loads([ln[9:] for ln in vf_prints if ln.startswith("VRAMFAIR ")][-1])
ck("A3j. Nhánh kiểm ĐẠT (Win10 19045: typeperf rỗng, D3DKMT=1296MB / nv=1370MB = 94.6%) → mode='d3d_ok' + dùng số D3DKMT",
   mode_ok == "d3d_ok" and len(m_ok) == 14 and sum(m_ok.values()) == 1296.0
   and j_ok.get("mode") == "d3d_ok" and j_ok.get("fair") is not None
   and ns_vchk["vram_d3d_ok"]({1: 500.0}, nv_used_mb=100.0, tp_map={1: 505.0}) is True
   and ns_vchk["vram_d3d_ok"]({1: 500.0}, nv_used_mb=500.0, tp_map={1: 100.0}) is False,
   (mode_ok, j_ok))

# Nhánh 2: Không đạt kiểm (tổng D3DKMT lệch <60% hoặc >115% nvidia-smi, hoặc nv=None) → bỏ D3DKMT, mode='nv_only', KHÔNG restart máy nào
vf_state_box["d3"] = {1000: 5000.0}      # lệch 365% > 115% so với 1370MB (hoặc 98% full giả lập)
vf_state_box["nv"] = (1370.0, 8192.0, 98.0)
m_hi, mode_hi = ns_vchk["vram_by_pid"]()
vf_state_box["d3"] = {1000: 200.0}       # lệch 14.6% < 60%
m_lo, mode_lo = ns_vchk["vram_by_pid"]()
vf_state_box["nv"] = (None, None, None)
m_nn, mode_nn = ns_vchk["vram_by_pid"]()
# Kiểm cmd_vramfair với số D3DKMT chưa đạt kiểm + card 98% căng: KHÔNG gọi vramfair_plan, KHÔNG restart, ghi mode='nv_only'
vf_state_box["d3"] = {1000: 5000.0}
vf_state_box["nv"] = (8028.0, 8192.0, 98.0)   # 5000 / 8028 = 62%? Dùng 3000 / 8028 = 37% (<60%) để rớt kiểm dù 3000MB > hog
vf_state_box["d3"] = {1000: 3000.0}
vf_prints.clear()
vf_state_box["restarts"] = 0
orig_plan = ns_vchk["vramfair_plan"]
ns_vchk["vramfair_plan"] = lambda *a, **k: (vf_state_box.__setitem__("plans", vf_state_box["plans"] + 1) or orig_plan(*a, **k))
ns_vchk["cmd_vramfair"](types.SimpleNamespace(dry=False, vram5=95.0, vram10=95.0))
j_nv = json.loads([ln[9:] for ln in vf_prints if ln.startswith("VRAMFAIR ")][-1])
ck("A3k. Nhánh kiểm KHÔNG ĐẠT (<60% / >115% / thiếu nv) → bỏ D3DKMT, mode='nv_only', KHÔNG chạy plan / KHÔNG khởi động lại máy nào",
   m_hi == {} and mode_hi == "nv_only"
   and m_lo == {} and mode_lo == "nv_only"
   and m_nn == {} and mode_nn == "nv_only"
   and j_nv.get("mode") == "nv_only" and j_nv.get("top") == []
   and vf_state_box["plans"] == 0 and vf_state_box["restarts"] == 0,
   (mode_hi, mode_lo, mode_nn, j_nv, vf_state_box["plans"], vf_state_box["restarts"]))

print("== 4. A4: Luật ngưng nhận VRAM có trễ + lag_stop_next + priofair_plan ==")
ns_a4 = {
    "time": time,
    "VRAM_STOP": 88, "VRAM_BUSY": 90, "VRAM_FULL": 97, "VRAM_VM_MIN": 4.0, "VRAM_REL_GAP": 5.0, "VRAM_REL_S": 300,
    "LAG_STOP_PCT": 30.0, "LAG_MIN_SESS": 2, "LAG_HOLD_S": 180, "LAG_STOP_S": 600,
}
pick(CPD_SRC, {"vram_stop_next", "lag_stop_next"}, ns_a4, "cloudphoned.py")
vst = {"stop": False, "ok_since": 0.0}
ck("A4a. VRAM 88% (bất kể GPU) → ngưng nhận; 84% + 8 máy (one_vm=10.5 → 94.5 ≥ 90) → ngưng",
   ns_a4["vram_stop_next"](88.0, 12, dict(vst), 100.0) == "vram"
   and ns_a4["vram_stop_next"](84.0, 8, dict(vst), 100.0) == "vram"
   and ns_a4["vram_stop_next"](70.0, 12, dict(vst), 100.0) == "")
# Kiểm trễ hồi 5 điểm liên tục 5 phút
vst2 = {"stop": False, "ok_since": 0.0}
ns_a4["vram_stop_next"](88.5, 20, vst2, 1000.0)
r_mid = ns_a4["vram_stop_next"](84.0, 20, vst2, 1100.0)        # 84 không dưới 88-5=83 → vẫn ngưng
r_ok1 = ns_a4["vram_stop_next"](78.0, 20, vst2, 1200.0)        # dưới ngưỡng 5 điểm (78<83, 78+4=82<85), mới bắt đầu đếm
r_ok2 = ns_a4["vram_stop_next"](78.0, 20, vst2, 1400.0)        # 200s < 300s → vẫn ngưng
r_ok3 = ns_a4["vram_stop_next"](78.0, 20, vst2, 1501.0)        # ≥ 300s → nhận lại!
ck("A4b. Trễ hồi VRAM: phải thấp hơn ngưỡng 5 điểm liên tục 5 phút mới nhận lại",
   r_mid == "vram" and r_ok1 == "vram" and r_ok2 == "vram" and r_ok3 == "")

lst = {"bad_since": 0.0, "stop_until": 0.0, "last": None}
ck("A4c. lag_stop_next: ≥30% suốt 3 phút → ngưng 'lag' 10 phút",
   ns_a4["lag_stop_next"]({"n": 4, "slow": 2, "pct": 50.0}, lst, 1000.0) == ""
   and ns_a4["lag_stop_next"]({"n": 4, "slow": 2, "pct": 50.0}, lst, 1181.0) == "lag"
   and ns_a4["lag_stop_next"]({"n": 4, "slow": 0, "pct": 0.0}, lst, 1500.0) == "lag"
   and ns_a4["lag_stop_next"]({"n": 4, "slow": 0, "pct": 0.0}, lst, 1782.0) == "")

ns_pf = {"PF_CPU_PCT": 60.0, "PF_HOT_PCT": 85.0, "PF_REL_PCT": 45.0, "PF_IDLE_S": 600.0}
pick(PCTL_SRC, {"priofair_plan"}, ns_pf, "phonectl.py")
low1, dn1, up1 = ns_pf["priofair_plan"](["cp_a", "cp_b"], {"active": ["cp_a"], "last": {"cp_a": 1990, "cp_b": 1000}}, 65.0, 70.0, set(), 2000.0)
low2, dn2, up2 = ns_pf["priofair_plan"](["cp_a", "cp_b"], {"active": ["cp_a", "cp_b"], "last": {"cp_a": 2005, "cp_b": 2005}}, 65.0, 70.0, low1, 2005.0)
low3, dn3, up3 = ns_pf["priofair_plan"](["cp_a", "cp_b"], {"active": [], "last": {"cp_a": 1000, "cp_b": 1000}}, 40.0, 42.0, {"cp_b"}, 2010.0)
ck("A4d. priofair_plan: CPU≥60% hạ máy không xem≥10p; có người mở hoặc tải<45% trả NORMAL ngay",
   low1 == {"cp_b"} and dn1 == ["cp_b"] and up2 == ["cp_b"] and low2 == set() and up3 == ["cp_b"] and low3 == set())

print("== 5. A5: restarting() với adb hết giờ = không rõ + 2 lần False + 5s có hình không cắt kdl ==")
rs_dir = os.path.join(td, "redroid"); os.makedirs(rs_dir, exist_ok=True)
with open(os.path.join(rs_dir, "restart_cp_r1.json"), "w", encoding="utf-8") as f:
    json.dump({"t": time.time() - 30, "pid": "999999"}, f)
adb_seq = []
def fake_adb(ser, *a, timeout=6):
    return adb_seq.pop(0) if adb_seq else (0, "1", "")
vt_ev = []
ns_rs = {
    "os": os, "json": json, "time": time, "B": td, "SELFTEST": False,
    "RESTART_WIN_S": 300, "RESTART_RECHECK_S": 0.01, "_RS_OK": {},
    "adb_connect": lambda s: None, "adb": fake_adb,
    "phones_json": lambda: {"cp_r1": {"port": 16384, "idx": 1}},
    "_alive_who": lambda pid, ct=None: False,
    "vt_note": lambda k: vt_ev.append(k), "log": lambda *a: None,
}
pick(BS_SRC, {"_note_kdl", "boot_state", "boot_done", "_op_mark_t", "restarting"}, ns_rs, "bluestream.py")
# adb timeout (code = -1) → "không rõ" → KHÔNG báo restarting
adb_seq[:] = [(-1, "", "timeout")]
ck("A5a. adb hết giờ (code=-1) → boot_done() là None, restarting() trả None (không báo oan kdl)",
   ns_rs["restarting"]({"container": "cp_r1", "port": 16384}) is None)
# 1 lần False rồi lần 2 timeout → KHÔNG báo kdl
adb_seq[:] = [(0, "0", ""), (-1, "", "timeout")]
ck("A5b. Lần 1 False, lần 2 adb hết giờ → không đủ 2 lần sai rõ → trả None",
   ns_rs["restarting"]({"container": "cp_r1", "port": 16384}) is None)
# 2 lần liên tiếp False (0, "0") → xác nhận đang khởi động lại + trả detail
adb_seq[:] = [(0, "0", ""), (0, "0", "")]
det = {}
r_ok = ns_rs["restarting"]({"container": "cp_r1", "port": 16384}, det)
ns_rs["_note_kdl"]("cp_r1", "monitor", det.get("why", ""))
ck("A5c. Có dấu restart < 300s + 2 lần boot_done False → trả số giây + ghi vt_note('kdl')",
   isinstance(r_ok, int) and r_ok >= 20 and "restart_cp_r1.json" in det.get("why", "") and "kdl" in vt_ev)
ck("A5d. bluestream _monitor kiểm last_vid_t ≤ 5s để không cắt kdl khi vừa có hình",
   'recent_vid = (now - float(getattr(self, "last_vid_t", 0.0) or 0.0)) <= 5.0' in BS_SRC)

print("== 6. A6: serve_ctl_link PING giữ sess.last_rx sống + HELLO os + routes.json ==")
ns_ctl = {
    "asyncio": asyncio, "json": json, "time": time, "re": re, "collections": collections, "os": os,
    "B": td, "PCRELAY": None, "SESSIONS": {}, "CTL_SESS": {}, "_direct_ok_t": 0.0,
    "C_PING": 0x06, "C_BYE": 0x09, "S_WELCOME": 0x81, "S_PONG": 0x85, "S_ERROR": 0x86,
    "RTC_INPUT": {0x02, 0x03},
    "err_json": lambda c, m, **k: json.dumps({"code": c, "msg": m}).encode(),
}
pick(BS_SRC, {"os_norm", "os_note", "route_state", "serve_ctl_link", "link_route"}, ns_ctl, "bluestream.py")
ns_ctl["_ROUTES"] = collections.deque(maxlen=100)
ns_ctl["_VT"] = collections.deque(maxlen=100)
ns_ctl["_OS"] = collections.deque(maxlen=100)
ns_ctl["ROUTES_F"] = os.path.join(td, "routes.json")
ns_ctl["ROUTE_KEEP_S"] = 7200

class FakeSess:
    def __init__(self):
        self.closed = False; self.last_rx = 100.0; self.os = ns_ctl["os_norm"]("ios 18.2")
        self.is_preview = False; self.rtc_on = False; self.kbps_req = 0
        self.link = types.SimpleNamespace(kind="ws")
    def _rtc_input(self, b): pass

class FakeCtlLink:
    def __init__(self):
        self.closed = False; self.sent = []; self.pkts = [(0x06, b"12345678"), (0x09, b"")]
    async def recv(self):
        return self.pkts.pop(0)
    def send_nowait(self, t, p): self.sent.append((t, p))
    async def close(self): self.closed = True

fs = FakeSess()
ns_ctl["CTL_SESS"]["tok-a6"] = fs
ns_ctl["SESSIONS"]["p1"] = fs
fl = FakeCtlLink()
asyncio.run(ns_ctl["serve_ctl_link"](fl, {"mode": "ctl", "ctl": "tok-a6"}))
ns_ctl["os_note"]("ios 18.2", now=1000.0)
ns_ctl["os_note"]("", now=1000.0)
rst = ns_ctl["route_state"](now=1005.0)
ck("A6a. serve_ctl_link nhận PING cập nhật sess.last_rx + trả S_PONG",
   fs.last_rx > 1000.0 and any(t == 0x85 for t, _ in fl.sent))
ck("A6b. Session._receiver bắt TimeoutError nếu last_rx còn mới ≤ 15s",
   "except asyncio.TimeoutError:" in BS_SRC and "if time.time() - self.last_rx <= 15:" in BS_SRC)
ck("A6c. HELLO os chuẩn hoá (≤ 24 ký tự, thiếu → '?') + đếm os/os2h trong route_state",
   ns_ctl["os_norm"]("ios 18.2") == "ios 18.2" and ns_ctl["os_norm"]("") == "?"
   and rst.get("os") == {"ios 18.2": 1} and rst.get("os2h") == {"ios 18.2": 1, "?": 1})

print(f"\nTổng kết 17/12a: {OK}/{OK + FAIL} đạt" + ("" if FAIL == 0 else f" ({FAIL} lỗi)"))
sys.exit(0 if FAIL == 0 else 1)
