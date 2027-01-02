# -*- coding: utf-8 -*-
"""17/12r7 — Module dùng chung bật lại cả cpapi + mở sẵn ADB LAN 5555 qua USB nhanh hơn (tối đa 4 bo/lượt, gồm cả bo đang thuê):
  T1. sua-may-that.py SHARED_SVCS & svcs_for_file(local, svc):
      - reallan.py / realtools.py / real_block.py / realphone.py → ("cloudphoned", "cpapi")
      - cloudphoned.py → ("cloudphoned",); cpapi.py → ("cpapi",)
      - update_files() dùng svcs_for_file(local, svc) và không thêm trùng vào changed
      - restart_services() chỉ bật lại cpapi khi máy chủ có file cpapi.py
  T2. Tĩnh: VER == "17/12r7", cb-gen == 2026121707 (sua-may-that.py & real_daemon.py),
      giữ nguyên dòng khởi động "cloudphoned bản 10/12z", mọi FILES mark & MUST khớp.
  T3. real_daemon.py _tcpip_arm_pick(seen, rented_srs, busy_fn, tt, now_t, cap=4):
      - 6 bo USB → đúng 4;
      - bo thuê via "usb" → có;
      - bo thuê via "usb+lan" (và "lan") → không;
      - bo vừa mở OK cách 100 giây → bỏ;
      - bo thất bại cách 70 giây → lấy lại (thất bại cách 30 giây → bỏ);
      - bo bận → bỏ.
  T4. reallan.py enable_phone_lan_adb(): với run_fn giả trả service.adb.tcp.port=5555 → KHÔNG gọi lệnh `tcpip`.
  T5. Tĩnh: khối arm trong real_daemon.py không còn `break  # tối đa 1 máy`, có log cho bo đang thuê.
"""
import ast
import importlib.util
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))

import reallan  # noqa: E402

SUA_P = os.path.join(ROOT, "realphone", "sua-may-that.py")
DAEMON_P = os.path.join(ROOT, "realphone", "real_daemon.py")

SUA_SRC = open(SUA_P, encoding="utf-8").read()
DAEMON_SRC = open(DAEMON_P, encoding="utf-8").read()


def _load_sua():
    spec = importlib.util.spec_from_file_location("sua_may_that_r7", SUA_P)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _gen_of(src):
    m = re.search(r"cb-gen:\s*(\d{8,12})", src)
    return int(m.group(1)) if m else 0


def _load_tcpip_arm_pick():
    ns = {}
    tree = ast.parse(DAEMON_SRC, DAEMON_P)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "_tcpip_arm_pick":
            exec(compile(ast.Module(body=[node], type_ignores=[]), DAEMON_P, "exec"), ns)
            return ns["_tcpip_arm_pick"]
    raise AssertionError("real_daemon.py thiếu hàm def _tcpip_arm_pick(")


# ---------------------------------------------------------------- T1
def test_t1_svcs_for_file_and_shared_svcs():
    sua = _load_sua()
    assert hasattr(sua, "SHARED_SVCS"), "sua-may-that.py thiếu hằng SHARED_SVCS"
    assert hasattr(sua, "svcs_for_file"), "sua-may-that.py thiếu hàm svcs_for_file"

    assert sua.svcs_for_file("reallan.py", "cloudphoned") == ("cloudphoned", "cpapi")
    assert sua.svcs_for_file("realtools.py", "cpapi") == ("cloudphoned", "cpapi")
    assert sua.svcs_for_file("real_block.py", "cloudphoned") == ("cloudphoned", "cpapi")
    assert sua.svcs_for_file("realphone.py", "cloudphoned") == ("cloudphoned", "cpapi")
    assert sua.svcs_for_file("cloudphoned.py", "cloudphoned") == ("cloudphoned",)
    assert sua.svcs_for_file("cpapi.py", "cpapi") == ("cpapi",)
    assert sua.svcs_for_file("vnrelay.py", None) == ("vnrelay.py",)

    assert "for s in svcs_for_file(local, svc):" in SUA_SRC, "update_files() phải dùng svcs_for_file(local, svc)"
    assert 'fp = os.path.join(B, SVC_FILE[svc])' in SUA_SRC and "if not os.path.isfile(fp): continue" in SUA_SRC, \
        "restart_services() phải kiểm tồn tại file (cpapi.py) trước khi bật lại"


# ---------------------------------------------------------------- T2
def test_t2_versions_cb_gen_and_marks():
    sua = _load_sua()
    assert sua.VER in ("17/12r7", "17/12r9", "17/12r11", "17/12r12", "17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), f"sua-may-that.py VER sai: {sua.VER!r}"
    assert _gen_of(SUA_SRC) >= 2026121707, f"sua-may-that.py cb-gen sai: {_gen_of(SUA_SRC)}"
    assert _gen_of(DAEMON_SRC) >= 2026121707, f"real_daemon.py cb-gen sai: {_gen_of(DAEMON_SRC)}"
    assert "cloudphoned bản 10/12z" in DAEMON_SRC, "Không được đổi dòng khởi động MARK_RUN 'cloudphoned bản 10/12z'"

    miss = []
    for gp, local, mark, _svc in sua.FILES:
        data = open(os.path.join(ROOT, gp), "rb").read()
        if mark.encode("utf-8") not in data:
            miss.append(f"mark:{local}")
        for m in sua.MUST.get(local, ()):
            if m.encode("utf-8") not in data:
                miss.append(f"must:{local}:{m}")
    assert not miss, f"FILES mark / MUST không khớp: {miss}"


# ---------------------------------------------------------------- T3
def test_t3_tcpip_arm_pick_cases():
    pick = _load_tcpip_arm_pick()
    now_t = 10000.0

    # 3a. 6 bo USB -> đúng 4 bo
    seen6 = {f"BOX0{i}": {"state": "device", "via": "usb", "target": f"BOX0{i}"} for i in range(1, 7)}
    res6 = pick(seen6, set(), lambda _sr: False, {}, now_t, cap=4)
    assert len(res6) == 4, f"6 bo USB phải chọn đúng 4, thực tế: {res6!r}"
    assert res6 == ["BOX01", "BOX02", "BOX03", "BOX04"], res6

    # 3b. Bo đang thuê via "usb" -> CÓ; bo đang thuê via "usb+lan" hoặc "lan" -> KHÔNG
    seen_rent = {
        "BOX07": {"state": "device", "via": "usb", "target": "BOX07"},
        "BOX08": {"state": "device", "via": "usb+lan", "target": "BOX08", "lan_target": "192.0.2.8:5555"},
        "BOX09": {"state": "device", "via": "lan", "target": "192.0.2.9:5555"},
        "BOX10": {"state": "offline", "via": "usb", "target": "BOX10"},
    }
    res_rent = pick(seen_rent, {"BOX07", "BOX08", "BOX09"}, lambda _sr: False, {}, now_t, cap=4,
                    lan_known={"BOX07", "BOX08", "BOX09"})
    assert res_rent == ["BOX07"], f"Chỉ lấy bo đang thuê via usb (bỏ usb+lan/lan/offline), got: {res_rent!r}"

    # 3b2. Máy thuê cắm USB trực tiếp (chưa từng chạy LAN, vd S10) -> KHÔNG (15/12a · #184); máy không thuê chưa từng LAN -> vẫn lấy
    seen_direct = {
        "PHN01": {"state": "device", "via": "usb", "target": "PHN01"},
        "PHN02": {"state": "device", "via": "usb", "target": "PHN02"},
    }
    res_direct = pick(seen_direct, {"PHN01"}, lambda _sr: False, {}, now_t, cap=4, lan_known=set())
    assert res_direct == ["PHN02"], f"Máy thuê cắm USB trực tiếp không được tcpip giữa trận, got: {res_direct!r}"
    assert pick(seen_direct, {"PHN01"}, lambda _sr: False, {}, now_t, cap=4) == ["PHN02"], "lan_known=None phải coi như rỗng"

    # 3c. Bo vừa mở OK cách 100 giây -> bỏ; mở OK cách 1801 giây -> lấy lại
    seen_ok = {
        "BOX11": {"state": "device", "via": "usb", "target": "BOX11"},
        "BOX12": {"state": "device", "via": "usb", "target": "BOX12"},
    }
    tt_ok = {
        "BOX11": {"t": now_t - 100, "ok": True},
        "BOX12": {"t": now_t - 1801, "ok": True},
    }
    res_ok = pick(seen_ok, set(), lambda _sr: False, tt_ok, now_t, cap=4)
    assert res_ok == ["BOX12"], f"Bo vừa mở OK 100s phải bỏ, got: {res_ok!r}"

    # 3d. Bo thất bại cách 70 giây -> lấy lại; thất bại cách 30 giây -> bỏ
    seen_fail = {
        "BOX13": {"state": "device", "via": "usb", "target": "BOX13"},
        "BOX14": {"state": "device", "via": "usb", "target": "BOX14"},
    }
    tt_fail = {
        "BOX13": {"t": now_t - 70, "ok": False},
        "BOX14": {"t": now_t - 30, "ok": False},
    }
    res_fail = pick(seen_fail, set(), lambda _sr: False, tt_fail, now_t, cap=4)
    assert res_fail == ["BOX13"], f"Bo thất bại 70s phải lấy lại (30s bỏ), got: {res_fail!r}"

    # 3e. Bo bận -> bỏ
    seen_busy = {
        "BOX15": {"state": "device", "via": "usb", "target": "BOX15"},
        "BOX16": {"state": "device", "via": "usb", "target": "BOX16"},
    }
    res_busy = pick(seen_busy, set(), lambda sr: sr == "BOX15", {}, now_t, cap=4)
    assert res_busy == ["BOX16"], f"Bo bận phải bỏ qua, got: {res_busy!r}"


# ---------------------------------------------------------------- T4
def test_t4_enable_phone_lan_adb_skips_tcpip_when_port_already_5555():
    calls = []

    def fake_run(args, timeout=12):
        calls.append(list(args))
        joined = " ".join(str(x) for x in args)
        if "service.adb.tcp.port" in joined:
            return 0, "@@tcp=5555\n2: eth0    inet 192.0.2.20/24 brd 192.0.2.255 scope global eth0\n"
        if "su -c id" in joined:
            return 0, "uid=2000(shell)"
        return 0, ""

    res = reallan.enable_phone_lan_adb("BOX01", port=5555, run_fn=fake_run)
    assert res["ok"] is True, res
    assert res["already_open"] is True, res
    assert not any("tcpip" in [str(x) for x in c] for c in calls), f"Cổng đã là 5555 thì KHÔNG được gọi adb tcpip: {calls!r}"
    assert any("service.adb.tcp.port" in " ".join(str(x) for x in c) for c in calls), "Phải đọc getprop service.adb.tcp.port trước"


# ---------------------------------------------------------------- T5
def test_t5_daemon_static_arm_block():
    assert "break  # tối đa 1 máy" not in DAEMON_SRC, "Khối arm trong real_daemon.py không được còn `break  # tối đa 1 máy`"
    assert "_tcpip_arm_pick(" in DAEMON_SRC, "real_daemon.py phải gọi _tcpip_arm_pick("
    assert (
        "[máy thật] 🔌 {sr}: box đang ở chế độ USB-PC → mở sẵn ADB LAN 5555 cho máy đang thuê để khi box về LAN khách nối lại được"
        in DAEMON_SRC
    ), "Thiếu dòng log mở sẵn ADB LAN 5555 cho máy đang thuê"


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
    print(f"\nTổng kết 17/12r7: {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
