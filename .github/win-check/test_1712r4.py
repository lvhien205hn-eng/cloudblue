# -*- coding: utf-8 -*-
"""17/12r4 · #214/#216/#217 — Máy thật: CHẶN APP CẤM TỨC THÌ + KHỞI ĐỘNG LẠI AN TOÀN CHO BO CHỈ CÓ LAN.
  T1. real_block.parse_top_pkg: mẫu dumpsys Android 10 / 12 / 14 + mCurrentFocus dự phòng + rỗng.
  T2. real_block.guard_decide: Shopee bị chặn (kể cả có trong baseline) · app thường / launcher CloudBlue / CH Play / GMS
      KHÔNG chặn · mode=pick không có máy này KHÔNG chặn · cấu hình tắt KHÔNG chặn.
  T3. real_block.diff_new_pkgs + block_pkg_now (force-stop + về màn chính + pm suspend, ghi sổ).
  T4. real_api.real_reboot_run (adb giả):
      - bo LAN giữ được cổng (persist ok) → reboot thật, vòng `adb connect` chạy mỗi lượt chờ, lên lại → xong.
      - bo LAN giữ được cổng nhưng không lên lại → báo cần rút/cắm lại (Box · khe); máy chưa thuê → status=maint;
        máy đang thuê → KHÔNG đổi status, chỉ info.need_replug.
      - #217: bo LAN KHÔNG giữ được cổng → KHÔNG gửi lệnh reboot, chỉ LÀM MỚI máy; admin ép (force_hard) → reboot thật.
  T5. realtools.real_lan_persist_diag chỉ đọc · reallan.try_persist_lan_adb đọc lại đúng.
  T6. Daemon: luồng canh real_block_guard + tự đặt persist 1 lần cho bo LAN; handler reboot truyền force_hard.
  T7. Số bản 17/12r4, cb-gen ≥ 2026121704.
  T8. KHÔNG có diff ở phần Cloud Phone (chỉ kiểm trên chính nhánh gói này).
"""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))
sys.path.insert(0, os.path.join(ROOT, "realphone"))

import real_block as rb  # noqa: E402
import realtools as rt  # noqa: E402
import reallan  # noqa: E402

DAEMON_P = os.path.join(ROOT, "realphone", "real_daemon.py")
API_P = os.path.join(ROOT, "realphone", "real_api.py")
SUA_P = os.path.join(ROOT, "realphone", "sua-may-that.py")
DAEMON_SRC = open(DAEMON_P, encoding="utf-8").read()
API_SRC = open(API_P, encoding="utf-8").read()
SUA_SRC = open(SUA_P, encoding="utf-8").read()
SRCS = {
    "realphone/sua-may-that.py": SUA_SRC,
    "realphone/real_daemon.py": DAEMON_SRC,
    "realphone/real_api.py": API_SRC,
    "realphone/real_block.py": open(os.path.join(ROOT, "realphone", "real_block.py"), encoding="utf-8").read(),
    "windows/realtools.py": open(os.path.join(ROOT, "windows", "realtools.py"), encoding="utf-8").read(),
    "windows/reallan.py": open(os.path.join(ROOT, "windows", "reallan.py"), encoding="utf-8").read(),
}


def _gen_of(src):
    m = re.search(r"cb-gen:\s*(\d{8,12})", src)
    return int(m.group(1)) if m else 0


def _pick(src, names, ns, fname):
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


# ---------------------------------------------------------------- T1
def test_t1_parse_top_pkg_android_10_12_14():
    a10 = "    mResumedActivity: ActivityRecord{4f1c2a u0 com.shopee.vn/com.shopee.app.ui.home.HomeActivity_ t812}"
    a12 = "  topResumedActivity=ActivityRecord{9a3b1d1 u0 com.shopee.vn/com.shopee.app.ui.home.HomeActivity_ t95}"
    a14 = ("    topResumedActivity=ActivityRecord{c0ffee u0 com.lazada.android/com.lazada.activities.EnterActivity t12}\n"
           "    ResumedActivity: ActivityRecord{c0ffee u0 com.lazada.android/com.lazada.activities.EnterActivity t12}")
    focus = "  mCurrentFocus=Window{1a2b u0 com.zing.zalo/com.zing.zalo.ui.ZaloLauncherActivity}"
    assert rb.parse_top_pkg(a10) == "com.shopee.vn"
    assert rb.parse_top_pkg(a12) == "com.shopee.vn"
    assert rb.parse_top_pkg(a14) == "com.lazada.android"
    assert rb.parse_top_pkg(focus) == "com.zing.zalo"
    assert rb.parse_top_pkg("") == ""
    assert rb.parse_top_pkg("topResumedActivity=null") == ""


# ---------------------------------------------------------------- T2
def test_t2_guard_decide_rules():
    cfg = rb.normalize_cfg(None)
    blk, cat, _ = rb.guard_decide("com.shopee.vn", cfg, baseline=None, serial="S1")
    assert blk and cat == "shop", "Shopee phải bị chặn tức thì"
    # Shopee có trong baseline (chủ shop cài sẵn) vẫn bị chặn — nhóm mua sắm khớp chính xác
    blk_b, _, _ = rb.guard_decide("com.shopee.vn", cfg, baseline={"com.shopee.vn"}, serial="S1")
    assert blk_b, "Shopee nằm trong baseline vẫn phải bị chặn"
    for pk in ("com.vng.pubgmobile", "vn.cloudblue.launcher", "com.android.vending", "com.google.android.gms"):
        b, _, why = rb.guard_decide(pk, cfg, baseline=None, serial="S1")
        assert not b, f"{pk} KHÔNG được chặn ({why})"
    pick = rb.normalize_cfg({"on": True, "mode": "pick", "devices": ["OTHER"]})
    assert rb.guard_decide("com.shopee.vn", pick, serial="S1")[0] is False, "mode=pick không có máy này → không chặn"
    assert rb.guard_decide("com.shopee.vn", pick, serial="OTHER")[0] is True
    off = rb.normalize_cfg({"on": False})
    assert rb.guard_decide("com.shopee.vn", off, serial="S1")[0] is False
    allow = rb.normalize_cfg({"allow": ["com.shopee.vn"]})
    assert rb.guard_decide("com.shopee.vn", allow, serial="S1")[0] is False, "admin cho phép → không chặn"


# ---------------------------------------------------------------- T3
def test_t3_diff_new_pkgs_and_block_pkg_now():
    prev = "package:com.a.b\npackage:com.vng.pubgmobile\n"
    cur = "package:com.a.b\npackage:com.vng.pubgmobile\npackage:com.shopee.vn\n"
    assert rb.diff_new_pkgs(prev, cur) == ["com.shopee.vn"]
    assert rb.diff_new_pkgs(cur, prev) == []
    assert rb.diff_new_pkgs(None, ["com.x.y"]) == ["com.x.y"]

    cmds = []

    def sh(c, t=15):
        cmds.append(c)
        if c.startswith("pm suspend"):
            return 0, "Package com.shopee.vn new suspended state: true"
        return 0, ""

    with tempfile.TemporaryDirectory() as td:
        st_p = os.path.join(td, "real-block-state.json")
        lg_p = os.path.join(td, "real-block.jsonl")
        item = rb.block_pkg_now(sh, "com.shopee.vn", "shop", serial="S1", label="Máy 1", state_path=st_p, log_path=lg_p)
        assert item and item["action"] == "suspend" and item["pkg"] == "com.shopee.vn"
        assert any("am force-stop com.shopee.vn" in c and "keyevent 3" in c for c in cmds), "phải đẩy app ra màn chính"
        assert any(c.startswith("pm suspend") and "com.shopee.vn" in c for c in cmds)
        st = json.load(open(st_p, encoding="utf-8"))
        assert "com.shopee.vn" in st["S1"]
        assert os.path.getsize(lg_p) > 0
    assert rb.block_pkg_now(sh, "bad;rm -rf /", "shop") == {}, "tên gói bẩn → không chạy lệnh"


# ---------------------------------------------------------------- T4
API_NAMES = ("real_reboot_run", "_real_parse_info", "_real_box_slot_str", "REAL_SOFT_RESTART_SH",
             "REAL_SOFT_RESTART_MSG", "REAL_REBOOT_WAIT", "REAL_REBOOT_POLL")


def _api_ns():
    ns = {"json": json, "re": re, "time": time, "JOBS": {}, "_rinfo_cache": {}, "reallan": reallan,
          "_rinfo_set": lambda sr, s: None, "log": lambda *a: None, "out": lambda r: str(r)}
    return _pick(API_SRC, API_NAMES, ns, API_P)


class FakePhone:
    def __init__(self, persist_ok, comes_back, rented=False):
        self.persist_ok = persist_ok
        self.comes_back = comes_back
        self.rented = rented
        self.rebooted = False
        self.connects = 0
        self.cmds = []
        self.patches = []
        self.logs = []

    def dev(self, sr):
        info = {"via": "lan", "lan_ip": "10.0.0.20", "adb_tcp_port": 5555, "box": "box1", "slot": 20}
        return {"id": "rid-1", "label": "Máy thử", "info": json.dumps(info),
                "status": "rented" if self.rented else "ready", "phone_id": "p1" if self.rented else None}

    def sh(self, port, cmd, t=10):
        self.cmds.append(cmd)
        if "persist.adb.tcp.port" in cmd and "@@p=" in cmd:
            return (0, "@@p=5555\n@@f=" if self.persist_ok else "@@p=\n@@f=")
        if cmd == "getprop ro.product.model":
            return (0, "Armor-8")
        if cmd == "getprop sys.boot_completed":
            return (0, "1")
        return (0, "")

    def adb(self, port, args, timeout=30):
        if args and args[0] == "reboot":
            self.rebooted = True
            return (0, "")
        if args == ["get-state"]:
            return (0, "device" if (self.comes_back and self.connects >= 2) else "error: device not found")
        return (0, "")

    def conn(self, tgt):
        self.connects += 1

    def run(self, ns, force_hard=False):
        return ns["real_reboot_run"](
            "SERIAL1", jid="j1", jobs_map={"j1": {}}, adb_fn=self.adb, shell_fn=self.sh, connect_fn=self.conn,
            dev_get_fn=self.dev, sb_patch_fn=lambda path, body: self.patches.append((path, body)),
            sleep_fn=lambda s: None, target_fn=lambda p: "10.0.0.20:5555", log_fn=lambda *a: self.logs.append(" ".join(map(str, a))),
            wait_s=0.05, poll_s=0, force_hard=force_hard)


def test_t4a_persist_ok_reboots_and_reconnects():
    ns = _api_ns()
    ph = FakePhone(persist_ok=True, comes_back=True)
    msg = ph.run(ns)
    assert ph.rebooted, "giữ được cổng → khởi động lại thật"
    assert ph.connects >= 2, "phải gọi adb connect trong lúc chờ"
    assert "xong" in msg
    assert any('"adb_persist": "ok"' in (b.get("info") or "") for _, b in ph.patches)


def test_t4b_persist_ok_but_not_back_marks_replug():
    ns = _api_ns()
    ph = FakePhone(persist_ok=True, comes_back=False)
    msg = ph.run(ns)
    assert ph.rebooted
    assert "rút/cắm lại bo" in msg and "Box 1 · khe 20" in msg, msg
    last = ph.patches[-1][1]
    assert last.get("status") == "maint", "máy chưa thuê → bảo trì"
    assert '"need_replug": true' in last["info"]
    assert any("CẢNH BÁO ADMIN" in l for l in ph.logs)

    ph2 = FakePhone(persist_ok=True, comes_back=False, rented=True)
    ph2.run(ns)
    last2 = ph2.patches[-1][1]
    assert "status" not in last2, "máy đang thuê → KHÔNG đổi status"
    assert '"need_replug": true' in last2["info"]


def test_t4c_no_persist_soft_restart_instead_of_reboot():
    ns = _api_ns()
    ph = FakePhone(persist_ok=False, comes_back=False)
    msg = ph.run(ns)
    assert not ph.rebooted, "#217: bo LAN không giữ cổng → TUYỆT ĐỐI không tắt nguồn"
    assert msg == ns["REAL_SOFT_RESTART_MSG"]
    assert ns["REAL_SOFT_RESTART_SH"] in ph.cmds
    assert "vn.cloudblue." in ns["REAL_SOFT_RESTART_SH"], "không đóng launcher CloudBlue"
    assert not re.search(r"\b(reboot|pm\s+clear|rm\s|wipe)\b", ns["REAL_SOFT_RESTART_SH"]), "làm mới không được xoá dữ liệu"
    ph2 = FakePhone(persist_ok=False, comes_back=True)
    ph2.run(ns, force_hard=True)
    assert ph2.rebooted, "admin ép khởi động lại → tắt nguồn thật"


# ---------------------------------------------------------------- T5
def test_t5_lan_persist_diag_readonly_and_try_persist():
    seen = []

    def sh_ro(c, t=15):
        seen.append(c)
        return (0, "@@persist=\n@@service=5555\n@@usb=adb\n@@flag=")

    d = rt.real_lan_persist_diag(sh_ro)
    assert d["persist"] is False and d["service_port"] == "5555"
    assert not any(re.search(r"\bsetprop\b|>\s*/", c) for c in (x.replace("2>/dev/null", "") for x in seen)), "chẩn đoán phải CHỈ ĐỌC"
    d2 = rt.real_lan_persist_diag(lambda c, t=15: (0, "@@persist=5555\n@@service=5555\n@@usb=adb\n@@flag="))
    assert d2["persist"] is True

    ok = reallan.try_persist_lan_adb(lambda c, t=12: (0, "@@p=5555\n@@f="), port=5555)
    assert ok["persist"] and ok["status"] == "ok"
    no = reallan.try_persist_lan_adb(lambda c, t=12: (0, "@@p=\n@@f="), port=5555)
    assert not no["persist"] and no["status"] == "no"


# ---------------------------------------------------------------- T6
def test_t6_daemon_and_handler_wiring():
    assert "def real_block_guard(" in DAEMON_SRC and "def _real_block_guard_sync(" in DAEMON_SRC
    assert "_real_block_guard_sync(" in DAEMON_SRC.split("def _real_block_guard_sync(")[0] or \
        DAEMON_SRC.count("_real_block_guard_sync(") >= 2, "vòng máy thật phải gọi _real_block_guard_sync"
    assert "topResumedActivity|mResumedActivity" in DAEMON_SRC
    assert "try_persist_lan_adb(_lp_sh" in DAEMON_SRC, "#217: daemon phải tự đặt persist cổng ADB LAN 1 lần"
    assert "real_reboot_run(port, jid=j, jobs_map=JOBS, force_hard=force)" in API_SRC


# ---------------------------------------------------------------- T7
def test_t7_versions_and_cb_gen():
    assert 'VER = "17/12r4"' in SUA_SRC or 'VER = "17/12r5"' in SUA_SRC or 'VER = "17/12r6"' in SUA_SRC or 'VER = "17/12r7"' in SUA_SRC or 'VER = "17/12r9"' in SUA_SRC or 'VER = "17/12r11"' in SUA_SRC or 'VER = "17/12r12"' in SUA_SRC or 'VER = "17/12r13"' in SUA_SRC or 'VER = "17/12r14"' in SUA_SRC or 'VER = "02/01r3"' in SUA_SRC or 'VER = "02/01r5"' in SUA_SRC or 'VER = "02/01r6"' in SUA_SRC or 'VER = "02/01r7"' in SUA_SRC or 'VER = "02/01r8"' in SUA_SRC or 'VER = "02/01r9"' in SUA_SRC or 'VER = "03/01r1"' in SUA_SRC
    assert 'REALLAN_VER = "17/12r4"' in SRCS["windows/reallan.py"] or 'REALLAN_VER = "17/12r5"' in SRCS["windows/reallan.py"] or 'REALLAN_VER = "17/12r6"' in SRCS["windows/reallan.py"] or 'REALLAN_VER = "17/12r13"' in SRCS["windows/reallan.py"] or 'REALLAN_VER = "17/12r14"' in SRCS["windows/reallan.py"] or 'REALLAN_VER = "27/12r1"' in SRCS["windows/reallan.py"]
    assert 'REAL_BLOCK_VER = "17/12r4"' in SRCS["realphone/real_block.py"]
    for name, src in SRCS.items():
        assert _gen_of(src) >= 2026121704, f"{name} cb-gen phải >= 2026121704 (got {_gen_of(src)})"


# ---------------------------------------------------------------- T8
def test_t8_no_cloudphone_files_modified():
    br = subprocess.run(["git", "-C", ROOT, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip()
    if br != "realphone-chan-tuc-thi-1712r4":
        return
    r = subprocess.run(["git", "-C", ROOT, "diff", "--name-only", "origin/main"], capture_output=True, text=True)
    if r.returncode == 0:
        changed = [l.strip() for l in r.stdout.splitlines() if l.strip()]
        forbidden = {"cloudphoned.py", "windows/phonectl.py", "windows/bluestream.py", "cpapi.py", "windows/sua-tat-ca.py"}
        bad = [f for f in changed if f in forbidden]
        assert not bad, f"Gói R4 KHÔNG được sửa file Cloud Phone: {bad}"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    ok = fail = 0
    for fn in tests:
        try:
            fn()
            ok += 1
            print(f"  ✓ {fn.__name__}")
        except Exception as e:
            fail += 1
            print(f"  ✗ {fn.__name__} :: {e!r}")
    print(f"\nTổng kết 17/12r4 (#214/#216/#217): {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
