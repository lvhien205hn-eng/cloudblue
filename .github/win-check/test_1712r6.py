# -*- coding: utf-8 -*-
"""17/12r6 — Chống máy chủ Máy Thật bị bản Cloud Phone đè + gợi ý cứu Box P30 khi mất cả COM nhưng map đã có máy:
  T1. sua-may-that.py sync_sua_tat_ca_handoff(): bỏ qua bản sua-tat-ca thiếu handoff_real_server / lỗi cú pháp / lỗi mạng;
      chỉ ghi đè khi compile được VÀ có def handoff_real_server( (qua .tmp + os.replace) và in dòng xác nhận.
  T2. sua-may-that.py is_cloudphone_cpapi() + guard_cpapi_not_cloudphone(): phát hiện cpapi.py Cloud Phone qua chuỗi dấu
      (thiếu def real_reboot_run( hoặc có act == "cp-selftest") → tự chép lại realphone/real_api.py và đưa giải thích vào probs.
  T3. real_daemon.py check_real_cpapi_on_startup(): nếu HOME/cpapi.py thiếu def real_reboot_run( → in cảnh báo và gọi
      sua-may-that.py --tu-dong tách rời, giới hạn tối đa 1 lần/giờ (ghi dấu thời gian vào logs/).
  T4. reallan.py diagnose_box_p30(): khi online == 0 và coms rỗng nhưng logs/real-lan-map.json có >= 1 máy đã biết
      → đặt need_usb_rescue=True và thêm câu đầu báo mất cáp USB điều khiển box (COM CH340).
  T5. reallan.py diagnose_box_p30(): khi online == 0, coms rỗng và logs/real-lan-map.json rỗng → giữ nguyên câu cũ, không đặt need_usb_rescue.
  T6. Số bản 17/12r6, cb-gen 2026121706, FILES mark khớp, KHÔNG sửa file Cloud Phone.
"""
import ast
import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))

import reallan  # noqa: E402

SUA_P = os.path.join(ROOT, "realphone", "sua-may-that.py")
DAEMON_P = os.path.join(ROOT, "realphone", "real_daemon.py")
REAL_API_P = os.path.join(ROOT, "realphone", "real_api.py")
REALLAN_P = os.path.join(ROOT, "windows", "reallan.py")

SUA_SRC = open(SUA_P, encoding="utf-8").read()
DAEMON_SRC = open(DAEMON_P, encoding="utf-8").read()
REAL_API_BYTES = open(REAL_API_P, "rb").read()
REALLAN_SRC = open(REALLAN_P, encoding="utf-8").read()

EXPECTED_USB_RESCUE_ACTION = (
    "Box P30 vẫn có điện nhưng các bo đã tắt cổng ADB LAN 5555 (xảy ra sau khi khởi động lại / mất điện). "
    "Cách cứu: cắm cáp USB Box→máy chủ này (hoặc bấm ĐÚP nút nguồn/OTG trên mặt box để chuyển sang chế độ USB-PC) "
    "→ chờ 1–2 phút máy chủ tự mở lại 5555 cho từng bo → bấm ĐÚP OTG lần nữa (hoặc rút USB) để về LAN."
)
EXPECTED_NO_COM_PREFIX = (
    "Máy chủ không còn thấy cáp USB điều khiển box (COM CH340) — cắm lại cáp USB của box vào đúng máy chủ này."
)
OLD_NO_COM_ACTION = (
    "Kiểm tra dây LAN Box P30 có cắm cùng Router/Switch với máy chủ và các điện thoại đã bật nguồn + mở ADB 5555 chưa."
)


def _load_sua():
    spec = importlib.util.spec_from_file_location("sua_may_that_r6", SUA_P)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _gen_of(src):
    m = re.search(r"cb-gen:\s*(\d{8,12})", src)
    return int(m.group(1)) if m else 0


def _load_daemon_startup_fn(home_dir):
    ns = {
        "os": os,
        "sys": sys,
        "time": __import__("time"),
        "subprocess": subprocess,
        "WIN": False,
        "HOME": home_dir,
        "CPAPI_REPAIR_MIN_S": 3600,
    }
    tree = ast.parse(DAEMON_SRC, DAEMON_P)
    found = False
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "check_real_cpapi_on_startup":
            exec(compile(ast.Module(body=[node], type_ignores=[]), DAEMON_P, "exec"), ns)
            found = True
            break
    assert found, "real_daemon.py thiếu def check_real_cpapi_on_startup"
    return ns["check_real_cpapi_on_startup"]


def _run_diag_with_mocks(home_dir, com_ports):
    orig_com = reallan.detect_p30_serial_ports
    orig_ads = reallan.detect_local_adapters
    orig_scan = reallan.scan_and_connect
    orig_list = reallan.list_unified
    try:
        reallan.detect_p30_serial_ports = lambda: list(com_ports)
        reallan.detect_local_adapters = lambda: [{"name": "Ethernet", "ip": "192.168.1.10", "cidr": "192.168.1.0/24"}]
        reallan.scan_and_connect = lambda **kw: {
            "scanned": 254, "arp_count": 3, "open": [], "connected": [],
            "already": [], "unauth": [], "failed": [], "adapters": [],
        }
        reallan.list_unified = lambda **kw: {}
        return reallan.diagnose_box_p30(
            home=home_dir,
            cfg={"EMU": "none", "REAL_LAN": "1"},
            adb_exe="adb",
            run_fn=lambda *a, **kw: (0, ""),
        )
    finally:
        reallan.detect_p30_serial_ports = orig_com
        reallan.detect_local_adapters = orig_ads
        reallan.scan_and_connect = orig_scan
        reallan.list_unified = orig_list


# ---------------------------------------------------------------- T1
def test_t1_sync_sua_tat_ca_skips_bad_and_writes_handoff():
    sua = _load_sua()
    with tempfile.TemporaryDirectory() as td:
        dst = os.path.join(td, "sua-tat-ca.py")
        orig_bytes = b"# local old sua-tat-ca\n"
        open(dst, "wb").write(orig_bytes)

        # 1a. Thiếu def handoff_real_server( -> bỏ qua, giữ nguyên file cũ
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok1 = sua.sync_sua_tat_ca_handoff(
                get_fn=lambda p: b"VER = '17/12e'\ndef main():\n    pass\n",
                base_dir=td,
            )
        assert ok1 is False, "Bản thiếu handoff_real_server phải trả False"
        assert open(dst, "rb").read() == orig_bytes, "Không được ghi đè khi thiếu handoff_real_server"

        # 1b. Có chuỗi handoff_real_server nhưng lỗi cú pháp -> bỏ qua
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok2 = sua.sync_sua_tat_ca_handoff(
                get_fn=lambda p: b"def handoff_real_server(c):\n    if True\n",
                base_dir=td,
            )
        assert ok2 is False, "File lỗi cú pháp phải trả False"
        assert open(dst, "rb").read() == orig_bytes, "Không được ghi đè khi không compile được"

        # 1c. Lỗi mạng -> chỉ cảnh báo, không ném exception
        def _boom(_p):
            raise RuntimeError("network down")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok3 = sua.sync_sua_tat_ca_handoff(get_fn=_boom, base_dir=td)
        assert ok3 is False
        assert open(dst, "rb").read() == orig_bytes

        # 1d. Hợp lệ + có def handoff_real_server( -> ghi đè qua .tmp rồi os.replace + in xác nhận
        good_bytes = b"# ok\ndef handoff_real_server(c):\n    return True\n"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok4 = sua.sync_sua_tat_ca_handoff(get_fn=lambda p: good_bytes, base_dir=td)
        assert ok4 is True
        assert open(dst, "rb").read() == good_bytes
        assert not os.path.exists(dst + ".tmp"), "Phải dọn file .tmp bằng os.replace"
        assert "✓ sua-tat-ca.py trên máy chủ máy thật đã là bản có chuyển kênh" in buf.getvalue(), buf.getvalue()


# ---------------------------------------------------------------- T2
def test_t2_detect_cloudphone_cpapi_and_repair():
    sua = _load_sua()
    # Chuỗi dấu phát hiện bản Cloud Phone
    assert sua.is_cloudphone_cpapi(b"def other():\n    pass\n") is True
    assert sua.is_cloudphone_cpapi(b'def real_reboot_run(): pass\nif act == "cp-selftest": pass\n') is True
    assert sua.is_cloudphone_cpapi(REAL_API_BYTES) is False

    with tempfile.TemporaryDirectory() as td:
        cp_p = os.path.join(td, "cpapi.py")
        # Giả lập cpapi.py bị bản Cloud Phone đè
        open(cp_p, "wb").write(b'# cloudphone cpapi\ndef handle(act):\n    if act == "cp-selftest":\n        return 1\n')
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            repaired, probs = sua.guard_cpapi_not_cloudphone(
                get_fn=lambda gp: REAL_API_BYTES if gp == "realphone/real_api.py" else None,
                base_dir=td,
            )
        assert repaired is True, "Phải tự chép lại realphone/real_api.py"
        assert len(probs) == 1 and "cpapi.py" in probs[0], f"probs phải có dòng giải thích: {probs!r}"
        new_cp = open(cp_p, "rb").read()
        assert b"def real_reboot_run(" in new_cp
        assert b'act == "cp-selftest"' not in new_cp

        # Kiểm lại khi đã sạch -> không sửa, probs rỗng
        repaired2, probs2 = sua.guard_cpapi_not_cloudphone(
            get_fn=lambda gp: REAL_API_BYTES,
            base_dir=td,
        )
        assert repaired2 is False and probs2 == []


# ---------------------------------------------------------------- T3
def test_t3_real_daemon_startup_guard_rate_limited():
    assert "check_real_cpapi_on_startup()" in DAEMON_SRC, "real_daemon.py phải gọi check_real_cpapi_on_startup() lúc khởi động"
    with tempfile.TemporaryDirectory() as td:
        fn = _load_daemon_startup_fn(td)
        cp_p = os.path.join(td, "cpapi.py")

        # 3a. cpapi.py chuẩn máy thật -> ok, không spawn
        open(cp_p, "wb").write(b"def real_reboot_run(x):\n    return x\n")
        spawned = []
        r0 = fn(home=td, now_ts=10000, spawn=spawned.append)
        assert r0 == "ok" and not spawned

        # 3b. cpapi.py thiếu def real_reboot_run( -> in cảnh báo + gọi sua-may-that.py --tu-dong
        open(cp_p, "wb").write(b"# cloudphone cpapi\ndef foo(): pass\n")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            r1 = fn(home=td, now_ts=10000, spawn=spawned.append)
        assert r1 == "spawned", f"Lần đầu phải spawn (got {r1!r})"
        assert "⚠ cpapi.py đang là bản Cloud Phone" in buf.getvalue(), buf.getvalue()
        assert len(spawned) == 1
        assert spawned[0][-1] == "--tu-dong" and spawned[0][-2].endswith("sua-may-that.py"), spawned[0]
        assert os.path.isfile(os.path.join(td, "logs", "cpapi-real-repair.ts")), "Phải ghi dấu thời gian vào logs/"

        # 3c. Gọi lại trong vòng 1 giờ (sau 30 phút) -> bị giới hạn cooldown, không spawn thêm
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            r2 = fn(home=td, now_ts=10000 + 1800, spawn=spawned.append)
        assert r2 == "cooldown", f"Trong vòng 1 giờ phải cooldown (got {r2!r})"
        assert len(spawned) == 1, "Không được gọi sua-may-that.py quá 1 lần/giờ"

        # 3d. Sau > 1 giờ (3601 giây) -> được phép gọi lại
        r3 = fn(home=td, now_ts=10000 + 3601, spawn=spawned.append)
        assert r3 == "spawned", f"Sau > 1 giờ phải spawn lại (got {r3!r})"
        assert len(spawned) == 2


# ---------------------------------------------------------------- T4
def test_t4_reallan_no_com_with_known_map_suggests_usb_rescue():
    with tempfile.TemporaryDirectory() as td:
        mp = os.path.join(td, "logs", "real-lan-map.json")
        os.makedirs(os.path.dirname(mp), exist_ok=True)
        with open(mp, "w", encoding="utf-8") as f:
            json.dump({
                "v": 1,
                "by_serial": {"R58M24VYL5W": {"target": "192.168.1.50:5555", "via": "lan"}},
                "by_target": {"192.168.1.50:5555": "R58M24VYL5W"},
            }, f)
        res = _run_diag_with_mocks(td, [])
        assert res["ok"] is True
        assert res["online"] == 0
        assert res["com_ports"] == []
        assert res.get("need_usb_rescue") is True, f"Mất COM nhưng map có máy phải đặt need_usb_rescue=True: {res!r}"
        assert res["action"].startswith(EXPECTED_NO_COM_PREFIX), f"Thiếu câu đầu báo mất COM: {res['action']!r}"
        assert EXPECTED_USB_RESCUE_ACTION in res["action"], f"Phải giữ câu cứu USB/OTG: {res['action']!r}"


# ---------------------------------------------------------------- T5
def test_t5_reallan_no_com_with_empty_map_keeps_old_action():
    with tempfile.TemporaryDirectory() as td:
        # Không có file map
        res1 = _run_diag_with_mocks(td, [])
        assert res1["action"] == OLD_NO_COM_ACTION, res1["action"]
        assert "need_usb_rescue" not in res1

        # File map tồn tại nhưng rỗng
        mp = os.path.join(td, "logs", "real-lan-map.json")
        os.makedirs(os.path.dirname(mp), exist_ok=True)
        with open(mp, "w", encoding="utf-8") as f:
            json.dump({"v": 1, "by_serial": {}, "by_target": {}}, f)
        res2 = _run_diag_with_mocks(td, [])
        assert res2["action"] == OLD_NO_COM_ACTION, res2["action"]
        assert "need_usb_rescue" not in res2


# ---------------------------------------------------------------- T6
def test_t6_versions_cb_gen_and_no_cloudphone_modified():
    sua = _load_sua()
    assert sua.VER in ("17/12r6", "17/12r7", "17/12r9", "17/12r11", "17/12r12", "17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), f"sua-may-that.py VER sai: {sua.VER!r}"
    assert reallan.REALLAN_VER in ("17/12r6", "17/12r13", "17/12r14", "27/12r1"), f"REALLAN_VER sai: {reallan.REALLAN_VER!r}"
    assert _gen_of(SUA_SRC) >= 2026121706, f"sua-may-that.py cb-gen sai: {_gen_of(SUA_SRC)}"
    assert _gen_of(DAEMON_SRC) >= 2026121706, f"real_daemon.py cb-gen sai: {_gen_of(DAEMON_SRC)}"
    assert _gen_of(REALLAN_SRC) >= 2026121706, f"reallan.py cb-gen sai: {_gen_of(REALLAN_SRC)}"
    assert (
        """("windows/reallan.py", "reallan.py", 'REALLAN_VER = "17/12r6"', "cloudphoned")""" in SUA_SRC
        or """("windows/reallan.py", "reallan.py", 'REALLAN_VER = "17/12r13"', "cloudphoned")""" in SUA_SRC
        or """("windows/reallan.py", "reallan.py", 'REALLAN_VER = "17/12r14"', "cloudphoned")""" in SUA_SRC
        or """("windows/reallan.py", "reallan.py", 'REALLAN_VER = "27/12r1"', "cloudphoned")""" in SUA_SRC
    )

    br = subprocess.run(["git", "-C", ROOT, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip()
    if br == "realphone-goi-y-otg-1712r5":
        r = subprocess.run(["git", "-C", ROOT, "diff", "--name-only", "origin/main"], capture_output=True, text=True)
        if r.returncode == 0:
            changed = [l.strip() for l in r.stdout.splitlines() if l.strip()]
            forbidden = {"cloudphoned.py", "windows/phonectl.py", "windows/bluestream.py", "cpapi.py", "windows/sua-tat-ca.py"}
            bad = [f for f in changed if f in forbidden]
            assert not bad, f"KHÔNG được sửa file Cloud Phone: {bad}"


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
    print(f"\nTổng kết 17/12r6: {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
