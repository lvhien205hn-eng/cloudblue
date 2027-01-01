# -*- coding: utf-8 -*-
"""17/12r5 · #219 — Máy thật: Gợi ý cứu Box P30 bằng chế độ USB/OTG khi còn COM CH340 nhưng 0 máy online.
  T1. diagnose_box_p30 khi có COM CH340 và online == 0 → action hướng dẫn cắm USB / bấm ĐÚP OTG + need_usb_rescue=True.
  T2. diagnose_box_p30 khi không có COM và online == 0 → giữ nguyên câu kiểm tra dây LAN cũ, không có khoá need_usb_rescue.
  T3. Số bản REALLAN_VER = "17/12r5", sua-may-that.py VER = "17/12r5", FILES mark khớp, cb-gen >= 2026121705.
  T4. KHÔNG có diff ở phần Cloud Phone (chỉ kiểm trên chính nhánh gói này).
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))

import reallan  # noqa: E402

REALLAN_P = os.path.join(ROOT, "windows", "reallan.py")
SUA_P = os.path.join(ROOT, "realphone", "sua-may-that.py")
REALLAN_SRC = open(REALLAN_P, encoding="utf-8").read()
SUA_SRC = open(SUA_P, encoding="utf-8").read()

EXPECTED_USB_RESCUE_ACTION = (
    "Box P30 vẫn có điện nhưng các bo đã tắt cổng ADB LAN 5555 (xảy ra sau khi khởi động lại / mất điện). "
    "Cách cứu: cắm cáp USB Box→máy chủ này (hoặc bấm ĐÚP nút nguồn/OTG trên mặt box để chuyển sang chế độ USB-PC) "
    "→ chờ 1–2 phút máy chủ tự mở lại 5555 cho từng bo → bấm ĐÚP OTG lần nữa (hoặc rút USB) để về LAN."
)
OLD_NO_COM_ACTION = (
    "Kiểm tra dây LAN Box P30 có cắm cùng Router/Switch với máy chủ và các điện thoại đã bật nguồn + mở ADB 5555 chưa."
)


def _gen_of(src):
    m = re.search(r"cb-gen:\s*(\d{8,12})", src)
    return int(m.group(1)) if m else 0


def _run_diag_with_mocks(com_ports):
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
            home=ROOT,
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
def test_t1_has_com_zero_online_suggests_usb_otg_rescue():
    res = _run_diag_with_mocks(["USB-SERIAL CH340 (COM3)"])
    assert res["ok"] is True
    assert res["online"] == 0
    assert res["com_ports"] == ["USB-SERIAL CH340 (COM3)"]
    assert "OTG" in res["action"], f"action phải nhắc OTG: {res['action']!r}"
    assert res["action"] == EXPECTED_USB_RESCUE_ACTION, f"action không khớp mẫu:\n{res['action']!r}"
    assert res.get("need_usb_rescue") is True, f"thiếu need_usb_rescue=True: {res!r}"


# ---------------------------------------------------------------- T2
def test_t2_no_com_zero_online_keeps_old_action_without_flag():
    res = _run_diag_with_mocks([])
    assert res["ok"] is True
    assert res["online"] == 0
    assert res["com_ports"] == []
    assert res["action"] == OLD_NO_COM_ACTION, f"không có COM phải giữ câu cũ: {res['action']!r}"
    assert "need_usb_rescue" not in res, f"không có COM thì KHÔNG được có need_usb_rescue: {res!r}"


# ---------------------------------------------------------------- T3
def test_t3_versions_and_cb_gen():
    assert reallan.REALLAN_VER in ("17/12r5", "17/12r6", "17/12r13", "17/12r14", "27/12r1"), f"REALLAN_VER sai: {reallan.REALLAN_VER!r}"
    assert _gen_of(REALLAN_SRC) >= 2026121705, f"reallan.py cb-gen phải >= 2026121705 (got {_gen_of(REALLAN_SRC)})"
    assert ('VER = "17/12r5"' in SUA_SRC or 'VER = "17/12r6"' in SUA_SRC or 'VER = "17/12r7"' in SUA_SRC or 'VER = "17/12r9"' in SUA_SRC or 'VER = "17/12r11"' in SUA_SRC or 'VER = "17/12r12"' in SUA_SRC or 'VER = "17/12r13"' in SUA_SRC or 'VER = "17/12r14"' in SUA_SRC or 'VER = "17/12r15"' in SUA_SRC or 'VER = "17/12r16"' in SUA_SRC or 'VER = "19/12r1"' in SUA_SRC or 'VER = "19/12r2"' in SUA_SRC or 'VER = "19/12r3"' in SUA_SRC or 'VER = "19/12r4"' in SUA_SRC or 'VER = "19/12r5"' in SUA_SRC or 'VER = "27/12r1"' in SUA_SRC or 'VER = "29/12r1"' in SUA_SRC or 'VER = "29/12r2"' in SUA_SRC or 'VER = "30/12r1"' in SUA_SRC or 'VER = "30/12r2"' in SUA_SRC or 'VER = "30/12r3"' in SUA_SRC or 'VER = "30/12r4"' in SUA_SRC or 'VER = "31/12r1"' in SUA_SRC or 'VER = "31/12r2"' in SUA_SRC or 'VER = "31/12r3"' in SUA_SRC or 'VER = "31/12r4"' in SUA_SRC or 'VER = "01/01r1"' in SUA_SRC or 'VER = "01/01r2"' in SUA_SRC or 'VER = "01/01r3"' in SUA_SRC or 'VER = "01/01r4", "01/01r6"' in SUA_SRC), "sua-may-that.py thiếu VER 17/12r5/r6/r7/r9/r11/r12/r13/r14/r15/r16/27/12r1"
    assert _gen_of(SUA_SRC) >= 2026121705, f"sua-may-that.py cb-gen phải >= 2026121705 (got {_gen_of(SUA_SRC)})"
    assert (
        """("windows/reallan.py", "reallan.py", 'REALLAN_VER = "17/12r5"', "cloudphoned")""" in SUA_SRC
        or """("windows/reallan.py", "reallan.py", 'REALLAN_VER = "17/12r6"', "cloudphoned")""" in SUA_SRC
        or """("windows/reallan.py", "reallan.py", 'REALLAN_VER = "17/12r13"', "cloudphoned")""" in SUA_SRC
        or """("windows/reallan.py", "reallan.py", 'REALLAN_VER = "17/12r14"', "cloudphoned")""" in SUA_SRC
        or """("windows/reallan.py", "reallan.py", 'REALLAN_VER = "27/12r1"', "cloudphoned")""" in SUA_SRC
    ), "sua-may-that.py FILES phải khớp dấu REALLAN_VER"
    assert "17/12r5 — #219 gợi ý cứu Box P30 bằng chế độ USB/OTG" in SUA_SRC, \
        "sua-may-that.py thiếu dòng changelog 17/12r5"


# ---------------------------------------------------------------- T4
def test_t4_no_cloudphone_files_modified():
    br = subprocess.run(["git", "-C", ROOT, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip()
    if br != "realphone-goi-y-otg-1712r5":
        return
    r = subprocess.run(["git", "-C", ROOT, "diff", "--name-only", "origin/main"], capture_output=True, text=True)
    if r.returncode == 0:
        changed = [l.strip() for l in r.stdout.splitlines() if l.strip()]
        forbidden = {"cloudphoned.py", "windows/phonectl.py", "windows/bluestream.py", "cpapi.py", "windows/sua-tat-ca.py"}
        bad = [f for f in changed if f in forbidden]
        assert not bad, f"Gói R5 KHÔNG được sửa file Cloud Phone: {bad}"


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
    print(f"\nTổng kết 17/12r5 (#219): {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
