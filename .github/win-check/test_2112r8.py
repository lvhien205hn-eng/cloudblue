# -*- coding: utf-8 -*-
"""21/12r8 · #48 + #49 (chỉ máy thật, KHÔNG đụng Cloud Phone):
Kiểm nối realweb vào real_daemon.py, realtools.py, sua-may-that.py bằng module giả `realweb` theo chữ ký PLAN.md:
  1. real_daemon.py: REAL_WEB, wb_gate, wb_note, real_web_due, real_web_fix, _wb_publish (kho, nâng cấp, khách đang xem/mở app,
     không lấy gói từ máy khách, thử 1 bo / tối đa 4 bo / 2 bo hỏng → dừng + notify, mất kết nối/có khách ≠ hỏng, không ném lỗi).
  2. real_daemon.py: vòng canh ngay sau vsync, act "web" (+ force + giữ yêu cầu khi bận), bỏ due sau real_do_wipe, _real_publish_check giữ info.web.
  3. windows/realtools.py: "web" trong REAL_REQ_ACTS; real_selftest_run(deep=True) thêm mục webview (deep=False giữ 22 mục).
  4. realphone/sua-may-that.py: VER '21/12r8', cb-gen 2026122108, FILES / MUST / NEW_WITH, cô lập Cloud Phone.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))
sys.path.insert(0, os.path.join(ROOT, "realphone"))

OK = 0
FAIL = 0


def ck(name, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ✓ {name}", flush=True)
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {detail!r}" if detail != "" else ""), flush=True)


def rd(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def load_mod(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel_path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


D_SRC = rd("realphone", "real_daemon.py")
RT_SRC = rd("windows", "realtools.py")
SUA_SRC = rd("realphone", "sua-may-that.py")

# ============================================================================
# 1. real_daemon.py — wb_gate, wb_note, real_web_fix, _wb_publish (dùng fake realweb)
# ============================================================================
print("1. real_daemon.py — wb_gate, wb_note, real_web_fix, _wb_publish")

CODE_BLOCK = D_SRC[D_SRC.index("REAL_VSYNC_F = os.path.join("):D_SRC.index("_REAL_ADM = {}")]

WV_PKG = "com.google.android.webview"
CH_PKG = "com.android.chrome"


def make_fake_realweb(state):
    """Module giả `realweb` đúng chữ ký trong PLAN.md Phần 1."""
    M = types.ModuleType("realweb")
    M.REALWEB_VER = state.get("ver", "21.12v1")
    M.PKGS = (WV_PKG, CH_PKG)
    M.BUILD_BAD = 5615
    M.BUILD_GAP = 300

    def build_of(vc):
        return int(vc or 0) // 100000

    def installed(sh):
        sr = state["cur_sr"]
        state["calls"].append(("installed", sr))
        if sr in state.get("raise_on", ()):
            raise RuntimeError("boom-installed")
        fn = state.get("installed_fn")
        if callable(fn):
            return fn(sr, sh)
        return state["inst"][sr]

    def store_get(root, sdk, abi):
        state["calls"].append(("store_get", root, sdk, abi))
        return dict(state["store"].get((sdk, abi)) or {})

    def harvest(sh, pull, root, inst, log=None):
        sr = state["cur_sr"]
        state["calls"].append(("harvest", sr))
        res = {}
        sdk, abi = inst["sdk"], inst["abi"]
        st = state["store"].setdefault((sdk, abi), {})
        for p in M.PKGS:
            info = (inst.get("pk") or {}).get(p)
            if not info:
                continue
            b = int(info.get("build") or 0)
            sb = int((st.get(p) or {}).get("build") or 0)
            if b >= M.BUILD_BAD and (p not in st or b >= sb + M.BUILD_GAP):
                rc, _out = pull(f"/data/app/{p}-1==/base.apk", os.path.join(root, f"{p}.apk"))
                if rc == 0:
                    st[p] = {
                        "pkg": p, "vc": info["vc"], "build": b,
                        "ver": info.get("ver") or f"159.0.{b}.107",
                        "files": [{"name": "base.apk", "size": 100, "sha256": "abc"}],
                        "lib": [],
                    }
                    res[p] = "da_lay"
                else:
                    res[p] = "loi: pull"
            else:
                res[p] = "khong_moi"
        return res

    def need(inst, store, rented=False):
        pk = (inst or {}).get("pk") or {}
        out = []
        for p in M.PKGS:
            if p not in pk or p not in (store or {}):
                continue
            b_dev = int((pk[p] or {}).get("build") or 0)
            b_st = int((store[p] or {}).get("build") or 0)
            if b_st < M.BUILD_BAD or b_st <= b_dev:
                continue
            if rented:
                if b_dev < M.BUILD_BAD:
                    out.append(p)
            else:
                if b_dev < M.BUILD_BAD or (b_st - b_dev) >= M.BUILD_GAP:
                    out.append(p)
        return out

    def idle_ok(sh):
        sr = state["cur_sr"]
        state["calls"].append(("idle_ok", sr))
        return bool(state.get("idle", {}).get(sr, True))

    def apply(sh, install, root, inst, pkgs, live=None, log=None, sleep=time.sleep):
        sr = state["cur_sr"]
        state["calls"].append(("apply", sr, list(pkgs)))
        if sr in state.get("apply_raise", ()):
            raise RuntimeError("boom-apply")
        if callable(live) and not live():
            return {"ok": False, "state": "co_khach", "done": [], "ver": {}, "why": "co_khach"}
        fn = state.get("apply_fn")
        if callable(fn):
            return fn(sr, sh, install, root, inst, pkgs, live)
        # Mặc định: WebView 1 apk, Chrome 2 apk (để kiểm install vs install-multiple)
        done, vers = [], {}
        st = state["store"].get((inst["sdk"], inst["abi"])) or {}
        for p in pkgs:
            if callable(live) and not live():
                return {"ok": False, "state": "co_khach", "done": done, "ver": vers, "why": "co_khach"}
            files = [os.path.join(root, f"{p}_base.apk")]
            if p == CH_PKG:
                files.append(os.path.join(root, f"{p}_split.apk"))
            rc, out = install(files, 600)
            if rc != 0:
                return {"ok": False, "state": "loi_cai", "done": done, "ver": vers, "why": out or "INSTALL_FAILED"}
            done.append(p)
            vers[p] = (st.get(p) or {}).get("ver") or "159.0.8154.107"
        return {"ok": True, "state": "da_nang", "done": done, "ver": vers, "why": ""}

    M.build_of = build_of
    M.installed = installed
    M.store_get = store_get
    M.harvest = harvest
    M.need = need
    M.idle_ok = idle_ok
    M.apply = apply
    return M


def make_env(state):
    home = tempfile.mkdtemp(prefix="cbwb_r8_")
    os.makedirs(os.path.join(home, "logs"), exist_ok=True)
    G = dict(
        os=os, json=json, time=time, threading=threading, urllib=types.SimpleNamespace(parse=urllib.parse),
        HOME=home, REAL_VSYNC=True, REAL_ADBWD=True, REAL_WEB=True, NODE_ID="winT",
        _rl={}, adb=[], pub_writes=[], notices=[],
    )
    G["now"] = lambda: types.SimpleNamespace(isoformat=lambda: "2026-12-21T14:00:00")
    G["notify"] = lambda m: G["notices"].append(m)
    G["print"] = lambda *a, **k: None

    def fake_adb(sr, *args, timeout=20):
        G["adb"].append((sr, args, timeout))
        return 0, "Success", ""

    G["real_adb"] = fake_adb
    G["_real_viewed"] = lambda sr, grace=300, path=None: (
        G.setdefault("viewed_calls", []).append((sr, grace)) or bool(state.get("viewed", {}).get(sr, False))
    )
    G["_real_admin_rent"] = lambda d: bool(state.get("admin_rent", {}).get(d.get("serial") or d.get("id"), False))

    def fake_sb(me, q, *a):
        if q.endswith("select=info"):
            return [{"info": json.dumps(state.get("cur_info", {"gsf": "keep-gsf"}))}]
        did = q.split("id=eq.")[1].split("&")[0]
        is_r = did in state.get("web_rented", set())
        return [{"status": "rented" if is_r else "ready", "phone_id": 99 if is_r else None}]

    G["sb"] = fake_sb
    G["_real_set"] = lambda i, body, *a: G["pub_writes"].append((i, body))
    exec(CODE_BLOCK, G)
    return G, home


def run_fix(G, state, sr, status="ready", phone_id=None, force=False):
    state["cur_sr"] = sr
    old = sys.modules.get("realweb")
    sys.modules["realweb"] = make_fake_realweb(state)
    try:
        return G["real_web_fix"]({"id": sr, "serial": sr, "status": status, "phone_id": phone_id}, sr, force=force)
    finally:
        if old is None:
            sys.modules.pop("realweb", None)
        else:
            sys.modules["realweb"] = old


def inst_old(sdk=29, abi="arm64-v8a"):
    return {
        "read": True, "sdk": sdk, "abi": abi,
        "pk": {
            WV_PKG: {"vc": 404413833, "build": 4044, "ver": "81.0.4044.138", "disabled": False},
            CH_PKG: {"vc": 404413833, "build": 4044, "ver": "81.0.4044.138", "disabled": False},
        },
    }


def inst_new(sdk=29, abi="arm64-v8a", build=8154):
    return {
        "read": True, "sdk": sdk, "abi": abi,
        "pk": {
            WV_PKG: {"vc": build * 100000 + 10733, "build": build, "ver": f"159.0.{build}.107", "disabled": False},
            CH_PKG: {"vc": build * 100000 + 10733, "build": build, "ver": f"159.0.{build}.107", "disabled": False},
        },
    }


# 1.0 Pure gate + note
st_base = {"inst": {}, "store": {}, "calls": []}
G0, H0 = make_env(st_base)
try:
    j0 = {"ver": "21.12v1:8154:8154", "ok": {}, "bad": {}}
    ck("1a. wb_gate: chưa có bo đạt → chỉ 1 bo được đi, bo thứ 2 chờ",
       G0["wb_gate"](j0, set(), "b1", 1000) == "di"
       and G0["wb_gate"](j0, {"b1"}, "b2", 1000) == "cho")
    j1 = G0["wb_note"](j0, "b1", {"ok": True, "state": "da_nang"}, 1000)
    ck("1b. wb_gate: có 1 bo đạt → mở tối đa 4 bo cùng lúc, bo thứ 5 chờ",
       "b1" in j1["ok"]
       and G0["wb_gate"](j1, {"b2", "b3", "b4"}, "b5", 1000) == "di"
       and G0["wb_gate"](j1, {"b2", "b3", "b4", "b5"}, "b6", 1000) == "cho")
    j_nc = G0["wb_note"](j0, "b1", {"ok": False, "state": "mat_ket_noi"}, 1000)
    j_nc = G0["wb_note"](j_nc, "b2", {"ok": False, "state": "co_khach"}, 1000)
    ck("1c. wb_note: mat_ket_noi và co_khach KHÔNG tính là hỏng",
       not j_nc["bad"] and not j_nc["ok"])
    j_b1 = G0["wb_note"](j0, "b1", {"ok": False, "state": "loi_cai"}, 1000)
    ck("1d. wb_gate: bo hỏng 1 lần → nghỉ 6 giờ (hong), sau 6 giờ thử lại được; hỏng 3 lần → nghỉ hẳn",
       G0["wb_gate"](j_b1, set(), "b1", 1000 + 3600) == "hong"
       and G0["wb_gate"](j_b1, set(), "b1", 1000 + 6 * 3600 + 1) == "di"
       and G0["wb_gate"]({"ver": "v", "ok": {"ok1": 1}, "bad": {"b1": {"n": 3, "ts": 1000}}}, set(), "b1", 1000 + 999999) == "hong")
    j_b2 = G0["wb_note"](j_b1, "b2", {"ok": False, "state": "webview_hong"}, 1100)
    ck("1e. wb_gate: 2 bo khác nhau hỏng mà chưa bo nào đạt → dung",
       G0["wb_gate"](j_b2, set(), "b3", 1200) == "dung")
finally:
    shutil.rmtree(H0, ignore_errors=True)

# 1.1 Empty old -> chua_co_goi -> harvest from empty/admin -> reset due -> upgrade empty old
st1 = {"inst": {"b_old": inst_old(), "b_seed": inst_new(), "b_other": inst_old()}, "store": {}, "calls": []}
G1, H1 = make_env(st1)
try:
    r_no_pkg = run_fix(G1, st1, "b_old")
    ck("1f. Máy trống bản cũ khi kho rỗng → chua_co_goi, hẹn 5 phút, ghi info.web giữ khoá cũ",
       r_no_pkg["state"] == "chua_co_goi"
       and 250 < G1["_wb"]["due"]["b_old"] - time.time() <= 305
       and len(G1["pub_writes"]) == 1
       and json.loads(G1["pub_writes"][0][1]["info"])["gsf"] == "keep-gsf"
       and json.loads(G1["pub_writes"][0][1]["info"])["web"]["state"] == "chua_co_goi")

    # Gọi lại không đổi → không ghi lại lên web
    G1["pub_writes"].clear()
    run_fix(G1, st1, "b_old")
    ck("1g. _wb_publish: kết quả không đổi → không ghi trùng lên web", len(G1["pub_writes"]) == 0)

    # Đặt due của b_other xa ra để kiểm harvest đặt lại due mọi bo về 0
    G1["_wb"]["due"]["b_other"] = time.time() + 9999
    r_seed = run_fix(G1, st1, "b_seed")
    ck("1h. Máy trống bản mới → harvest vào kho + đặt lại due mọi bo về 0 + trả moi_san (1 giờ)",
       any(c[0] == "harvest" and c[1] == "b_seed" for c in st1["calls"])
       and any(a[1][0] == "pull" for a in G1["adb"])
       and G1["_wb"]["due"]["b_old"] == 0 and G1["_wb"]["due"]["b_other"] == 0
       and r_seed["state"] == "moi_san"
       and 3500 < G1["_wb"]["due"]["b_seed"] - time.time() <= 3605)

    # Giờ b_old nâng cấp thành công
    G1["adb"].clear(); G1["pub_writes"].clear()
    r_up = run_fix(G1, st1, "b_old")
    inst_cmds = [a[1] for a in G1["adb"] if a[1] and a[1][0] in ("install", "install-multiple")]
    ledger = json.load(open(G1["REAL_WEB_F"], encoding="utf-8"))
    pub_web = json.loads(G1["pub_writes"][-1][1]["info"])["web"]
    ck("1i. Máy trống cũ → nâng cấp da_nang (install -r cho 1 tệp, install-multiple -r cho nhiều tệp, không -g/-d)",
       r_up["ok"] and r_up["state"] == "da_nang"
       and any(c[0] == "install" and c[1] == "-r" for c in inst_cmds)
       and any(c[0] == "install-multiple" and c[1] == "-r" for c in inst_cmds)
       and all("-g" not in c and "-d" not in c for c in inst_cmds)
       and "b_old" in ledger["ok"]
       and pub_web["state"] == "da_nang" and pub_web["build"] == 8154
       and pub_web["ver"]["webview"] == "159.0.8154.107" and pub_web["ver"]["chrome"] == "159.0.8154.107"
       and G1["_rl"]["web_mem"]["b_old"]["state"] == "da_nang")
finally:
    shutil.rmtree(H1, ignore_errors=True)

# 1.2 Customer rented safety: viewed, foreground app, force, no harvest from customer, admin harvest
st2 = {
    "inst": {
        "c_view": inst_old(),
        "c_app": inst_old(),
        "c_idle": inst_old(),
        "c_new": inst_new(build=8200),
        "adm_seed": inst_new(build=8154),
        "c_busy_empty": inst_old(),
    },
    "store": {(29, "arm64-v8a"): {
        WV_PKG: {"pkg": WV_PKG, "vc": 815410733, "build": 8154, "ver": "159.0.8154.107", "files": [], "lib": []},
    }},
    "viewed": {"c_view": True},
    "idle": {"c_app": False, "c_idle": True},
    "admin_rent": {"adm_seed": True},
    "web_rented": {"c_busy_empty"},
    "calls": [],
}
G2, H2 = make_env(st2)
try:
    # Khách đang xem -> KHÔNG gửi lệnh nào, force cũng không vượt qua
    r_v1 = run_fix(G2, st2, "c_view", status="rented", phone_id=11, force=False)
    r_v2 = run_fix(G2, st2, "c_view", status="rented", phone_id=11, force=True)
    ck("1j. Khách đang xem (kể cả force=True) → cho_khach_roi, KHÔNG gửi lệnh adb nào",
       r_v1["state"] == "cho_khach_roi" and r_v2["state"] == "cho_khach_roi"
       and not G2["adb"] and not st2["calls"])

    # Khách thuê, không xem, app đang mở -> cho_khach_roi
    r_app = run_fix(G2, st2, "c_app", status="rented", phone_id=12, force=False)
    ck("1k. Khách thuê app đang mở ở màn trước → cho_khach_roi, KHÔNG gọi apply",
       r_app["state"] == "cho_khach_roi"
       and not any(c[0] == "apply" and c[1] == "c_app" for c in st2["calls"]))

    # Khách thuê, không xem, app đang mở, force=True -> bỏ qua idle_ok và nâng (vẫn kiểm live viewer grace=60)
    G2["viewed_calls"] = []
    r_app_f = run_fix(G2, st2, "c_app", status="rented", phone_id=12, force=True)
    ck("1l. Khách thuê không ai xem + force=True → nâng được, live kiểm _real_viewed(grace=60)",
       r_app_f["ok"] and r_app_f["state"] == "da_nang"
       and any(g == 60 for sr_v, g in G2["viewed_calls"] if sr_v == "c_app"))

    # Khách thuê, rảnh (idle_ok=True) -> nâng WebView cũ
    r_idle = run_fix(G2, st2, "c_idle", status="rented", phone_id=13, force=False)
    ck("1m. Khách thuê lúc rảnh (idle_ok=True, không ai xem) → nâng được WebView cũ",
       r_idle["ok"] and r_idle["state"] == "da_nang")

    # KHÔNG BAO GIỜ lấy gói từ máy khách đang thuê (kể cả máy khách có bản rất mới)
    st2["calls"].clear()
    r_cnew = run_fix(G2, st2, "c_new", status="rented", phone_id=14, force=False)
    ck("1n. KHÔNG BAO GIỜ gọi harvest trên máy khách đang thuê",
       r_cnew["state"] == "moi_san"
       and not any(c[0] == "harvest" for c in st2["calls"]))

    # Máy admin thuê (chủ shop): kho chưa có → lấy ngay cả khi đang xem; kho có rồi → chỉ lấy khi không ai xem
    st2["store"].clear()
    st2["viewed"]["adm_seed"] = True
    st2["calls"].clear()
    run_fix(G2, st2, "adm_seed", status="rented", phone_id=15, force=False)
    harvested_when_empty = any(c[0] == "harvest" and c[1] == "adm_seed" for c in st2["calls"])
    # Đã có trong kho, giờ máy admin có bản mới hơn +GAP nhưng đang xem → KHÔNG lấy
    st2["inst"]["adm_seed"] = inst_new(build=8600)
    st2["calls"].clear()
    run_fix(G2, st2, "adm_seed", status="rented", phone_id=15, force=False)
    skipped_when_viewed = not any(c[0] == "harvest" for c in st2["calls"])
    # Hết người xem → lấy bản mới hơn
    st2["viewed"]["adm_seed"] = False
    run_fix(G2, st2, "adm_seed", status="rented", phone_id=15, force=False)
    harvested_when_unviewed = any(c[0] == "harvest" and c[1] == "adm_seed" for c in st2["calls"])
    ck("1o. Máy admin thuê: kho rỗng → lấy ngay; kho có rồi → chỉ lấy khi không có người xem",
       harvested_when_empty and skipped_when_viewed and harvested_when_unviewed,
       (harvested_when_empty, skipped_when_viewed, harvested_when_unviewed))

    # Máy trống nhưng web vừa báo có khách (_vs_free=False) → co_khach, không tính hỏng
    r_co = run_fix(G2, st2, "c_busy_empty", status="ready", phone_id=None)
    ck("1p. Máy trống nhưng vừa có khách trên web → co_khach, không gọi apply",
       r_co["state"] == "co_khach"
       and not any(c[0] == "apply" and c[1] == "c_busy_empty" for c in st2["calls"]))
finally:
    shutil.rmtree(H2, ignore_errors=True)

# 1.3 Canary 2 bo thử hỏng -> dừng + notify; mất kết nối không tính hỏng; ngoại lệ không văng
st3 = {
    "inst": {"f1": inst_old(), "f2": inst_old(), "f3": inst_old(), "f_net": inst_old(), "f_err": inst_old()},
    "store": {(29, "arm64-v8a"): {
        WV_PKG: {"pkg": WV_PKG, "vc": 815410733, "build": 8154, "ver": "159.0.8154.107", "files": [], "lib": []},
    }},
    "calls": [],
    "apply_raise": {"f_err"},
}


def fail_apply(sr, sh, install, root, inst, pkgs, live):
    if sr == "f_net":
        return {"ok": False, "state": "mat_ket_noi", "done": [], "ver": {}, "why": "offline"}
    if sr == "f1":
        return {"ok": False, "state": "loi_cai", "done": [], "ver": {}, "why": "INSTALL_FAILED_TEST"}
    return {"ok": False, "state": "webview_hong", "done": [], "ver": {}, "why": "webview rollback"}


st3["apply_fn"] = fail_apply
G3, H3 = make_env(st3)
try:
    # Mất kết nối khi apply → không tăng bad
    r_net = run_fix(G3, st3, "f_net")
    l_net = json.load(open(G3["REAL_WEB_F"], encoding="utf-8"))
    ck("1q. apply trả mat_ket_noi → không ghi bad, không kích hoạt cầu dao",
       r_net["state"] == "mat_ket_noi" and not l_net["bad"] and not G3["notices"])

    # Ngoại lệ trong realweb → không bao giờ ném lỗi, nhả slot live
    r_err = run_fix(G3, st3, "f_err")
    ck("1r. Ngoại lệ trong realweb → real_web_fix trả None, không văng lỗi, nhả live",
       r_err is None and not G3["_wb"]["live"])

    # 2 bo khác nhau hỏng khi chưa bo nào đạt → dừng + notify đúng 1 lần; bo thứ 3 bị chặn (dung)
    r_f1 = run_fix(G3, st3, "f1")
    r_f2 = run_fix(G3, st3, "f2")
    st3["calls"].clear()
    r_f3 = run_fix(G3, st3, "f3")
    ck("1s. 2 bo thử khác nhau hỏng (0 đạt) → notify 1 lần, bo thứ 3 dừng (dung) không gọi apply",
       r_f1["state"] == "loi_cai" and r_f2["state"] == "webview_hong"
       and len(G3["notices"]) == 1
       and r_f3["state"] == "dung"
       and not any(c[0] == "apply" and c[1] == "f3" for c in st3["calls"]),
       (r_f1, r_f2, r_f3, G3["notices"]))

    # REAL_WEB=False hoặc status='off' → None, không đụng máy
    G3["REAL_WEB"] = False
    r_off1 = run_fix(G3, st3, "f3")
    G3["REAL_WEB"] = True
    r_off2 = run_fix(G3, st3, "f3", status="off")
    ck("1t. REAL_WEB=False hoặc status='off' → trả None", r_off1 is None and r_off2 is None)
finally:
    shutil.rmtree(H3, ignore_errors=True)


# ============================================================================
# 2. real_daemon.py — vòng canh, act "web", real_do_wipe, _real_publish_check
# ============================================================================
print("2. real_daemon.py — vòng canh · act web · real_do_wipe · _real_publish_check")

ck("2a. Khai báo cờ REAL_WEB cạnh REAL_ADBWD",
   'REAL_WEB = REAL_AUTO and _f("REAL_WEB", 1) > 0' in D_SRC)

idx_vs = D_SRC.index('real_job(sr, "vsync",')
idx_wb = D_SRC.index('real_job(sr, "web", lambda d=d, sr=sr: real_web_fix(d, sr))')
wb_loop_seg = D_SRC[idx_vs:idx_wb + 200]
ck("2b. Vòng canh đặt khối web ngay SAU khối vsync, kiểm _real_viewed(sr) trước real_job cho máy thuê (dời 2 phút, KHÔNG continue)",
   0 < idx_vs < idx_wb and (idx_wb - idx_vs) < 550
   and 'st in ("new", "ready", "maint", "rented")' in wb_loop_seg
   and 'b.get("baseline")' in wb_loop_seg
   and 'real_web_due(sr)' in wb_loop_seg
   and '_real_viewed(sr)' in wb_loop_seg
   and '_wb["due"][sr] = time.time() + 120' in wb_loop_seg
   and 'elif real_job(sr, "web", lambda d=d, sr=sr: real_web_fix(d, sr)):' in wb_loop_seg)

wipe_seg = D_SRC[D_SRC.index("def real_do_wipe(d):"):D_SRC.index("def real_root_decide(")]
ck("2c. real_do_wipe bỏ due của bo (_wb[\"due\"].pop(sr, None)) để kiểm lại trước khi giao khách mới",
   '_wb["due"].pop(sr, None)' in wipe_seg)

# Kiểm runtime _real_take_reqs cho act="web" (cả lúc rảnh + force lẫn lúc job bận -> real_req_add lại)
req_seg = D_SRC[D_SRC.index("def _real_take_reqs(devs):"):D_SRC.index("def real_bg_due(")]
import realtools as rt

tmp_req = tempfile.mkdtemp(prefix="cbreq_r8_")
try:
    req_f = os.path.join(tmp_req, "real-req.json")
    rt.real_req_add(req_f, "SERWEB1", "web", force=True)
    rt.real_req_add(req_f, "SERWEB2", "web", force=False)

    got_jobs = []
    fix_calls = []
    busy_set = {"SERWEB2"}

    RG = {
        "os": os, "time": time, "REAL_REQ_F": req_f, "_rl": {},
        "_wb": {"due": {"SERWEB1": 9999999999, "SERWEB2": 9999999999}},
        "print": lambda *a, **k: None,
        "real_web_fix": lambda d, sr, force=False: fix_calls.append((sr, force)),
        "real_job": lambda sr, what, fn: (
            False if sr in busy_set else (got_jobs.append((sr, what)) or fn() or True)
        ),
    }
    exec(req_seg, RG)
    RG["_real_take_reqs"]({
        "1": {"id": "d1", "serial": "SERWEB1", "status": "rented", "phone_id": 5},
        "2": {"id": "d2", "serial": "SERWEB2", "status": "ready", "phone_id": None},
    })
    requeued = rt.real_req_take_ex(req_f)
    ck("2d. _real_take_reqs act 'web': đặt due=0, gọi real_web_fix(force=is_force), máy bận → giữ yêu cầu (real_req_add lại)",
       RG["_wb"]["due"]["SERWEB1"] == 0 and RG["_wb"]["due"]["SERWEB2"] == 0
       and got_jobs == [("SERWEB1", "web")]
       and fix_calls == [("SERWEB1", True)]
       and "SERWEB2" in requeued and "web" in requeued["SERWEB2"]["acts"],
       (RG["_wb"]["due"], got_jobs, fix_calls, requeued))
finally:
    shutil.rmtree(tmp_req, ignore_errors=True)

# Kiểm _real_publish_check giữ nguyên info.web (từ web_mem và từ _prev_info_obj)
pub_seg = D_SRC[D_SRC.index("def _real_publish_check(d, sr):"):D_SRC.index("def _real_set(") if "def _real_set(" in D_SRC[D_SRC.index("def _real_publish_check(d, sr):"):] else D_SRC.index("\n\ndef ", D_SRC.index("def _real_publish_check(d, sr):"))]
ck("2e. _real_publish_check giữ khoá info.web từ _rl['web_mem'] / _prev_info_obj['web']",
   '_wbm = (_rl.get("web_mem") or {}).get(sr) or _prev_info_obj.get("web")' in pub_seg
   and 'if isinstance(_wbm, dict): info["web"] = dict(_wbm)' in pub_seg)

# Chạy thực tế logic ghép info trong _real_publish_check (cả từ _rl["web_mem"] lẫn _prev_info_obj)
p_lines = D_SRC[D_SRC.index('    _vsm = (_rl.get("vsync_mem")'):D_SRC.index('    if isinstance(_prev_info_obj.get("romtool")')]
p_lines = "\n".join(ln[4:] if ln.startswith("    ") else ln for ln in p_lines.splitlines())
NS1 = {"_rl": {"web_mem": {"S1": {"state": "da_nang", "build": 8154}}}, "_prev_info_obj": {}, "sr": "S1", "info": {}}
exec(p_lines, NS1)
NS2 = {"_rl": {}, "_prev_info_obj": {"web": {"state": "moi_san", "build": 8154}}, "sr": "S2", "info": {}}
exec(p_lines, NS2)
ck("2f. info.web không bị mất sau _real_publish_check (cả web_mem lẫn _prev_info_obj)",
   NS1["info"].get("web") == {"state": "da_nang", "build": 8154}
   and NS2["info"].get("web") == {"state": "moi_san", "build": 8154})


# ============================================================================
# 3. windows/realtools.py — REAL_REQ_ACTS & real_selftest_run(deep=True) webview
# ============================================================================
print("3. windows/realtools.py — REAL_REQ_ACTS & selftest deep webview")

ck("3a. 'web' có trong REAL_REQ_ACTS", "web" in rt.REAL_REQ_ACTS, rt.REAL_REQ_ACTS)


def make_st_sh(wv_out):
    rot = ["0"]
    sz = ["Physical size: 1080x2220"]

    def sh(cmd, t=25):
        if "getprop sys.boot_completed" in cmd: return "1"
        if "getprop ro.build.version.sdk" in cmd: return "30"
        if "NET_IP=" in cmd: return "NET_IP=1 NET_DNS=1\r\n"
        if "android.intent.category.HOME" in cmd: return "priority=0\r\nvn.cloudblue.launcher/.Home\r\n"
        if "cmd package query-activities" in cmd:
            return "  com.android.vending/.A\r\n  com.android.chrome/.M\r\n  vn.cloudblue.launcher/.Home\r\n"
        if cmd.startswith("pm list packages -3 -f"):
            return "package:/data/app/vn.cloudblue.launcher-1/base.apk=vn.cloudblue.launcher\r\n"
        if cmd.startswith("pm list packages -3"): return "package:vn.cloudblue.launcher\r\n"
        if cmd.startswith("pm list packages -d"): return ""
        if cmd.startswith("pm list packages"):
            return "package:com.android.vending\npackage:com.android.chrome\npackage:vn.cloudblue.launcher\n"
        if "dumpsys webviewupdate" in cmd: return wv_out
        if "user_rotation 1" in cmd: rot[0] = "1"; return ""
        if "user_rotation 0" in cmd: rot[0] = "0"; return ""
        if "settings get system user_rotation" in cmd: return rot[0]
        if "wm density 420" in cmd: return ""
        if "wm density" in cmd: return "Physical density: 420"
        if "wm size 720x1280" in cmd: sz[0] = "Physical size: 1080x2220\nOverride size: 720x1280"; return ""
        if "wm size reset" in cmd: sz[0] = "Physical size: 1080x2220"; return ""
        if "wm size" in cmd: return sz[0]
        if "pm list users" in cmd: return "Users:\n\tUserInfo{0:Owner:13} running"
        if "logcat" in cmd: return "12-21 line1\n"
        if "dumpsys window displays" in cmd: return "WINDOW MANAGER"
        for tok in ("URL_OK", "L_OK", "CLEAR_OK", "UP_OK", "MAC_OK", "TXT_OK"):
            if tok in cmd: return tok
        return ""

    def adb(args, t=20):
        if args and args[0] == "get-state": return "device"
        if args and args[0] == "exec-out": return b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
        return ""

    return sh, adb


sh_def, adb_def = make_st_sh("Current WebView package (name, version): (com.google.android.webview, 159.0.8154.107)\r\n")
r_def = rt.real_selftest_run(sh_def, adb_def, serial="W0")
ck("3b. real_selftest_run(deep=False) giữ đúng 22 mục (không có webview)",
   r_def["total"] == 22 and r_def["passed"] == 22 and all(x["tool"] != "webview" for x in r_def["results"]),
   (r_def["passed"], r_def["total"]))

r_d_ok = rt.real_selftest_run(sh_def, adb_def, serial="W1", deep=True)
by_ok = {x["tool"]: x for x in r_d_ok["results"]}
ck("3c. real_selftest_run(deep=True) có mục webview (26/26 đạt với WebView 159)",
   r_d_ok["total"] == 26 and r_d_ok["passed"] == 26 and by_ok["webview"]["ok"] and "159.0.8154.107" in by_ok["webview"]["msg"],
   (r_d_ok["passed"], r_d_ok["total"], by_ok.get("webview")))

sh_112, adb_112 = make_st_sh("Current WebView package (name, version): (com.google.android.webview, 112.0.5615.135)\r\n")
r_112 = {x["tool"]: x for x in rt.real_selftest_run(sh_112, adb_112, serial="W112", deep=True)["results"]}
ck("3d. real_selftest_run(deep=True) đạt ở biên WebView 112", r_112["webview"]["ok"], r_112["webview"])

sh_old, adb_old = make_st_sh("Current WebView package (name, version): (com.google.android.webview, 81.0.4044.138)\r\n")
r_old = {x["tool"]: x for x in rt.real_selftest_run(sh_old, adb_old, serial="W81", deep=True)["results"]}
ck("3e. real_selftest_run(deep=True) báo hỏng với WebView 81 đúng thông điệp",
   not r_old["webview"]["ok"]
   and "WebView quá cũ (81.0.4044.138): game chạy web sẽ đứng / đen màn" in r_old["webview"]["msg"],
   r_old["webview"])

sh_emp, adb_emp = make_st_sh("")
r_emp = {x["tool"]: x for x in rt.real_selftest_run(sh_emp, adb_emp, serial="W00", deep=True)["results"]}
ck("3f. real_selftest_run(deep=True) báo hỏng gọn khi không đọc được dumpsys webviewupdate",
   not r_emp["webview"]["ok"], r_emp["webview"])


# ============================================================================
# 4. realphone/sua-may-that.py — VER / FILES / MUST / NEW_WITH & cô lập Cloud Phone
# ============================================================================
print("4. realphone/sua-may-that.py — VER · FILES · MUST · NEW_WITH · cô lập Cloud Phone")

sua = load_mod("sua_may_that_r8", "realphone/sua-may-that.py")
ck("4a. sua-may-that.py VER in ('21/12r8','21/12r9'), cb-gen>=2026122108, có dòng nhật ký 21/12r8",
   sua.VER in ("21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1") and sua.gen_of(SUA_SRC.encode()) >= 2026122108 and "#        21/12r8 — " in SUA_SRC,
   (sua.VER, sua.gen_of(SUA_SRC.encode())))

ck("4b. FILES, MUST, NEW_WITH cho realweb.py (REALWEB_VER = '21.12v1') và MUST['cloudphoned.py'] có def real_web_fix(",
   ("realphone/realweb.py", "realweb.py", 'REALWEB_VER = "21.12v1"', "cloudphoned") in sua.FILES
   and sua.NEW_WITH.get("realweb.py") == "realphone.py"
   and "realweb.py" in sua.MUST
   and all(k in sua.MUST["realweb.py"] for k in ("def installed(", "def store_get(", "def harvest(", "def need(", "def idle_ok(", "def apply("))
   and "def real_web_fix(" in sua.MUST["cloudphoned.py"]
   and all(mk in D_SRC for mk in sua.MUST["cloudphoned.py"])
   and all(mk in RT_SRC for mk in sua.MUST["realtools.py"]))

ck("4c. cb-gen >= 2026122108 ở các tệp đã sửa (real_daemon.py, realtools.py, sua-may-that.py)",
   all(sua.gen_of(open(os.path.join(ROOT, rel), "rb").read()) >= 2026122108
       for rel in ("realphone/real_daemon.py", "windows/realtools.py", "realphone/sua-may-that.py")))

FORBIDDEN_CP = (
    "windows/bluestream.py", "windows/cloudphoned.py", "windows/cpapi.py",
    "windows/phonectl.py", "windows/vnrelay.py", "windows/sua-tat-ca.py",
)
diff_cp = subprocess.run(
    ["git", "-C", ROOT, "diff", "--name-only", "--", *FORBIDDEN_CP],
    capture_output=True, text=True,
)
cp_changed = [ln.strip() for ln in (diff_cp.stdout or "").splitlines() if ln.strip()]
ck("4d. Cô lập Cloud Phone: không tệp cloud phone nào bị sửa và không dính realweb",
   not cp_changed
   and "realweb" not in rd("windows", "sua-tat-ca.py")
   and "real_web_fix" not in rd("windows", "cloudphoned.py"),
   cp_changed)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
