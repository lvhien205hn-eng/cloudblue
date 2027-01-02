# -*- coding: utf-8 -*-
"""17/12r13 — #235 Số khe Box P30 lấy theo VỊ TRÍ THẬT của cổng USB trong box:
  T1. usb_path_key sort đúng: USB(2) < USB(10) (so số, không so chuỗi); path rỗng/sai -> ().
  T2. Cây 5 hub × 4 cổng (…#USB(3)#USB(h)#USB(p)) với 20 serial xáo trộn -> khe 1..20 đúng thứ tự (h, p).
  T3. Chuỗi hub nối tiếp kiểu daisy chain (…#USB(1), …#USB(4)#USB(1)…) -> thứ tự DFS đúng.
  T4. Thiết bị non-present không có LocationPaths -> usb_build_path dựng từ cha + Port_#0004 -> ra …#USB(4).
  T5. Serial phân biệt hoa/thường (AA11BB22CC33DD trong InstanceId) vẫn khớp aa11bb22cc33dd qua run_ps; lọc ip:port; chống injection qua CB_SRS.
  T6. Một điện thoại cắm trực tiếp cổng host khác bị loại (host_prefix đa số).
  T7. Bo bị thay (serial mới cùng path) -> merge_usb_topo gán path cho serial mới, serial cũ mất path; save/load nguyên tử.
  T8. resolve_box_slots có usb_topo -> bo có label=serial ra đúng khe theo cổng (khe 12), không phải khe 20; map admin vẫn thắng usb_topo; không có usb_topo -> hành vi cũ (#N).
  T9. rev=True đảo thứ tự khe.
  T10. n_paths > n_slots -> không gán theo usb (why='too_many').
  T11. relabel_plan(items, labels) chọn tiền tố phổ biến nhất, tạo tên mới, bỏ qua label tuỳ ý; real_box_relabel 409 khi chưa complete, dry & thật có sao lưu + PATCH.
  T12. Các marker MUST/FILES trong sua-may-that.py, cb-gen 2026121713, VER 17/12r13, và UI index.html có mặt đúng trong file nguồn.
"""
import ast
import importlib.util
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REALLAN_P = os.path.join(ROOT, "windows", "reallan.py")
DAEMON_P = os.path.join(ROOT, "realphone", "real_daemon.py")
API_P = os.path.join(ROOT, "realphone", "real_api.py")
SUA_P = os.path.join(ROOT, "realphone", "sua-may-that.py")
INDEX_P = os.path.join(ROOT, "blueroblox-site", "index.html")

REALLAN_SRC = open(REALLAN_P, encoding="utf-8").read()
DAEMON_SRC = open(DAEMON_P, encoding="utf-8").read()
API_SRC = open(API_P, encoding="utf-8").read()
SUA_SRC = open(SUA_P, encoding="utf-8").read()
INDEX_SRC = open(INDEX_P, encoding="utf-8").read()


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


reallan = _load_mod("reallan_r13", REALLAN_P)


def _gen_of(src):
    m = re.search(r"cb-gen:\s*(\d{8,12})", src)
    return int(m.group(1)) if m else 0


def _load_api_fns(*names):
    ns = {
        "re": re,
        "os": os,
        "json": json,
        "time": __import__("time"),
        "urllib": __import__("urllib.parse"),
    }
    tree = ast.parse(API_SRC, API_P)
    wanted = set(names)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == "_RELABEL_PAT":
                    exec(compile(ast.Module(body=[node], type_ignores=[]), API_P, "exec"), ns)
        elif isinstance(node, ast.FunctionDef) and node.name in wanted:
            exec(compile(ast.Module(body=[node], type_ignores=[]), API_P, "exec"), ns)
    missing = [n for n in names if n not in ns]
    assert not missing, f"real_api.py thiếu hàm: {missing}"
    return [ns[n] for n in names]


# ---------------------------------------------------------------- T1
def test_t1_usb_path_key_numeric_sort():
    p2 = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)#USB(2)"
    p10 = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)#USB(10)"
    k2 = reallan.usb_path_key(p2)
    k10 = reallan.usb_path_key(p10)
    assert k2 and k10, (k2, k10)
    assert k2 < k10, f"USB(2) phải nhỏ hơn USB(10): {k2!r} vs {k10!r}"
    # PCI hex sort: PCI(0A00) < PCI(1400)
    assert reallan.usb_path_key("PCIROOT(0)#PCI(0A00)#USBROOT(0)#USB(1)") < reallan.usb_path_key("PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(1)")
    assert reallan.usb_path_key("") == ()
    assert reallan.usb_path_key(None) == ()
    assert reallan.usb_path_key("invalid_no_parens") == ()
    assert reallan.usb_host_prefix(p10) == "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)"
    assert reallan.usb_host_prefix("PCIROOT(0)#PCI(1400)") == ""


# ---------------------------------------------------------------- T2
def test_t2_5hubs_x_4ports_20_boards():
    host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)"
    expected = {}
    fresh = {}
    idx = 0
    for h in range(1, 6):
        for p in range(1, 5):
            idx += 1
            sr = f"board_{(idx * 7) % 20 + 1:02d}xx"
            path = f"{host}#USB({h})#USB({p})"
            expected[sr] = idx
            fresh[sr] = {"path": path, "present": True, "arr": "", "id": f"USB\\VID_04E8&PID_6860\\{sr}"}
    # Xáo trộn thứ tự serial đầu vào
    shuffled = sorted(expected.keys(), reverse=True)
    topo = reallan.merge_usb_topo({}, fresh, now=1700000000)
    res = reallan.usb_slot_order(topo, shuffled, n_slots=20)
    assert res["complete"] is True, res
    assert res["n_paths"] == 20, res
    assert res["host"] == host, res
    assert res["by_sr"] == expected, f"Sai thứ tự khe: {res['by_sr']} != {expected}"


# ---------------------------------------------------------------- T3
def test_t3_daisy_chain_dfs_order():
    host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(5)"
    chain = [
        ("dc01", f"{host}#USB(1)"),
        ("dc02", f"{host}#USB(2)"),
        ("dc03", f"{host}#USB(3)"),
        ("dc04", f"{host}#USB(4)#USB(1)"),
        ("dc05", f"{host}#USB(4)#USB(2)"),
        ("dc06", f"{host}#USB(4)#USB(3)"),
        ("dc07", f"{host}#USB(4)#USB(4)#USB(1)"),
        ("dc08", f"{host}#USB(4)#USB(4)#USB(2)"),
    ]
    fresh = {sr: {"path": p} for sr, p in reversed(chain)}
    topo = reallan.merge_usb_topo({}, fresh, now=1700000001)
    res = reallan.usb_slot_order(topo, [sr for sr, _ in reversed(chain)], n_slots=8)
    assert res["complete"] is True, res
    want = {sr: i + 1 for i, (sr, _) in enumerate(chain)}
    assert res["by_sr"] == want, f"Daisy chain DFS sai: {res['by_sr']} != {want}"


# ---------------------------------------------------------------- T4
def test_t4_non_present_usb_build_path():
    hub1_id = r"USB\VID_1A40&PID_0101\5&1111111&0&3"
    hub2_id = r"USB\VID_1A40&PID_0101\6&2222222&0&2"
    parents = {
        hub1_id: {
            "LocationPaths": ["PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)"],
            "LocationInfo": "Port_#0003.Hub_#0001",
            "Parent": "",
            "LastKnownParent": "",
        },
        hub2_id: {
            "lp": None,
            "li": "Port_#0002.Hub_#0003",
            "parent": "",
            "lkp": hub1_id,
        },
    }
    dev_props = {
        "lp": None,
        "li": "Port_#0004.Hub_#0007",
        "parent": "",
        "lkp": hub2_id,
    }
    built = reallan.usb_build_path(dev_props, parents)
    assert built == "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)#USB(2)#USB(4)", f"Sai path dựng: {built!r}"


# ---------------------------------------------------------------- T5
def test_t5_case_insensitive_serial_via_run_ps():
    seen_env = {}

    def fake_ps(script, env):
        seen_env.update(env)
        assert "aa11bb22cc33dd" not in script, "Serial không được chèn trực tiếp vào chuỗi lệnh PowerShell"
        assert "$env:CB_SRS" in script, "Script phải đọc serial từ $env:CB_SRS"
        return json.dumps({
            "devs": [
                # Interface con &MI_ phải bị bỏ qua
                {
                    "id": r"USB\VID_04E8&PID_6860&MI_01\AA11BB22CC33DD",
                    "sr": "AA11BB22CC33DD",
                    "present": True,
                    "lp": ["PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(9)#USB(9)"],
                    "li": "",
                    "parent": "",
                    "lkp": "",
                    "arr": "2026-12-17T08:00:00Z",
                },
                # Bản cũ non-present
                {
                    "id": r"USB\VID_04E8&PID_6860\AA11BB22CC33DD",
                    "sr": "AA11BB22CC33DD",
                    "present": False,
                    "lp": ["PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)#USB(1)#USB(1)"],
                    "li": "",
                    "parent": "",
                    "lkp": "",
                    "arr": "2026-12-10T01:00:00Z",
                },
                # Bản mới hơn (arr mới hơn)
                {
                    "id": r"USB\VID_04E8&PID_6861\AA11BB22CC33DD",
                    "sr": "AA11BB22CC33DD",
                    "present": False,
                    "lp": ["PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)#USB(3)#USB(4)"],
                    "li": "",
                    "parent": "",
                    "lkp": "",
                    "arr": "2026-12-17T05:00:00Z",
                },
            ],
            "parents": {},
        })

    out = reallan.collect_usb_topo(["aa11bb22cc33dd", "192.0.2.10:5555", "bad;rm -rf"], run_ps=fake_ps)
    assert seen_env.get("CB_SRS") == "aa11bb22cc33dd", f"CB_SRS phải lọc ip:port và ký tự xấu: {seen_env.get('CB_SRS')!r}"
    assert "aa11bb22cc33dd" in out, out
    assert out["aa11bb22cc33dd"]["path"] == "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)#USB(3)#USB(4)", out


# ---------------------------------------------------------------- T6
def test_t6_other_host_port_excluded():
    box_host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)"
    other_host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(8)"
    fresh = {f"bx{i:02d}": {"path": f"{box_host}#USB(1)#USB({i})"} for i in range(1, 5)}
    fresh["stray01"] = {"path": f"{other_host}#USB(1)"}
    topo = reallan.merge_usb_topo({}, fresh, now=1700000010)
    res = reallan.usb_slot_order(topo, list(fresh.keys()), n_slots=4)
    assert res["host"] == box_host, res
    assert "stray01" not in res["by_sr"], f"Máy cắm cổng host khác phải bị loại: {res}"
    assert res["complete"] is False, "Còn 1 serial trong box không có slot -> complete phải là False"
    assert res["by_sr"] == {"bx01": 1, "bx02": 2, "bx03": 3, "bx04": 4}, res


# ---------------------------------------------------------------- T7
def test_t7_merge_board_replacement_and_atomic_save():
    p1 = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)#USB(1)#USB(1)"
    p2 = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)#USB(1)#USB(2)"
    t0 = reallan.merge_usb_topo({}, {"old_sr": {"path": p1}, "stay_sr": {"path": p2}}, now=1000)
    assert t0["by_sr"]["old_sr"] == p1
    # Thay bo mới vào đúng khe p1
    t1 = reallan.merge_usb_topo(t0, {"new_sr": {"path": p1}}, now=2000)
    assert t1["by_path"][p1] == {"sr": "new_sr", "t": 2000}, t1
    assert t1["by_sr"]["new_sr"] == p1
    assert "old_sr" not in t1["by_sr"], f"Serial cũ phải mất path khi khe bị thay: {t1}"
    assert t1["by_sr"]["stay_sr"] == p2

    # Di chuyển stay_sr sang path khác -> xoá path cũ
    p3 = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)#USB(1)#USB(3)"
    t2 = reallan.merge_usb_topo(t1, {"stay_sr": {"path": p3}}, now=3000)
    assert p2 not in t2["by_path"], t2
    assert t2["by_sr"]["stay_sr"] == p3

    with tempfile.TemporaryDirectory() as td:
        tp = reallan.default_usb_topo_path(td)
        assert tp.endswith(os.path.join("logs", "real-usb-topo.json"))
        assert reallan.save_usb_topo(tp, t2) is True
        loaded = reallan.load_usb_topo(tp)
        assert loaded == t2, (loaded, t2)


# ---------------------------------------------------------------- T8
def test_t8_resolve_box_slots_with_and_without_usb_topo():
    host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)"
    # Tạo 20 bo: bo thứ 12 thật có serial aa11bb22cc33dd và label = chính serial (không có #N)
    # 19 bo còn lại đặt nhãn ngược thứ tự thật (#01..#19)
    real_order = [f"sr{i:02d}test" for i in range(1, 21)]
    real_order[11] = "aa11bb22cc33dd"  # vị trí thật = khe 12

    db_devs = []
    seen_devs = {}
    fresh_topo = {}
    lbl_idx = 0
    for idx, sr in enumerate(real_order, start=1):
        h = (idx - 1) // 4 + 1
        p = (idx - 1) % 4 + 1
        fresh_topo[sr] = {"path": f"{host}#USB({h})#USB({p})"}
        if sr == "aa11bb22cc33dd":
            lb = sr
        else:
            lbl_idx += 1
            lb = f"Galaxy S10 #{lbl_idx:02d}"
        db_devs.append({"id": f"id_{idx}", "serial": sr, "label": lb, "status": "ready"})
        seen_devs[sr] = {"state": "device", "via": "lan", "ip": f"192.0.2.{100 + idx}", "net_via": "lan"}

    topo = reallan.merge_usb_topo({}, fresh_topo, now=1700000100)

    # 8a. Không có usb_topo -> hành vi cũ: bo label=serial rơi vào khe 20
    res_old = reallan.resolve_box_slots(boxes_cfg=[], seen_devs=seen_devs, db_devs=db_devs, node_id="n1")
    assert res_old["by_serial"]["aa11bb22cc33dd"]["slot"] == 20, res_old["by_serial"]["aa11bb22cc33dd"]
    assert res_old["by_serial"]["aa11bb22cc33dd"]["src"] == "ip"
    assert res_old["by_serial"][real_order[0]]["src"] == "label"

    # 8b. Có usb_topo nhưng KHÔNG có usb_calib (17/12r14: bỏ xếp khe DFS) -> không gán src='usb', rơi về #N/IP như cũ
    res_topo_only = reallan.resolve_box_slots(boxes_cfg=[], seen_devs=seen_devs, db_devs=db_devs, node_id="n1", usb_topo=topo)
    assert res_topo_only["by_serial"]["aa11bb22cc33dd"]["slot"] == 20, res_topo_only["by_serial"]["aa11bb22cc33dd"]
    assert res_topo_only["by_serial"]["aa11bb22cc33dd"]["src"] == "ip"
    bx_t = res_topo_only["boxes"][0]
    assert bx_t["usb"]["complete"] is False and bx_t["usb"]["n_paths"] == 20 and bx_t["usb"]["t"] == 1700000100, bx_t["usb"]
    assert bx_t["src_usb"] == 0, bx_t["src_usb"]

    # 8c. Có usb_topo + usb_calib đủ 20 suffix -> bo aa11bb22cc33dd vào đúng khe 12, src='usb', usb.complete=True
    by_suf = {}
    for idx, sr in enumerate(real_order, start=1):
        h = (idx - 1) // 4 + 1
        p = (idx - 1) % 4 + 1
        by_suf[f"USB({h})#USB({p})"] = idx
    calib = {"v": 1, "boxes": {"box1": {"by_suffix": by_suf, "t": 1700000105}}}
    res_usb = reallan.resolve_box_slots(boxes_cfg=[], seen_devs=seen_devs, db_devs=db_devs, node_id="n1", usb_topo=topo, usb_calib=calib)
    assert res_usb["by_serial"]["aa11bb22cc33dd"]["slot"] == 12, res_usb["by_serial"]["aa11bb22cc33dd"]
    assert res_usb["by_serial"]["aa11bb22cc33dd"]["src"] == "usb"
    bx0 = res_usb["boxes"][0]
    assert bx0["usb"]["complete"] is True and bx0["usb"]["n_paths"] == 20 and bx0["usb"]["t"] == 1700000100, bx0["usb"]
    assert bx0["src_usb"] == 20, bx0["src_usb"]
    assert all(it["src"] == "usb" for it in bx0["items"])

    # 8d. Map admin vẫn thắng usb_topo + usb_calib
    boxes_map = [{"id": "box1", "name": "Box 1", "node": "n1", "slots": 20, "map": {"5": "aa11bb22cc33dd"}}]
    res_map = reallan.resolve_box_slots(boxes_cfg=boxes_map, seen_devs=seen_devs, db_devs=db_devs, node_id="n1", usb_topo=topo, usb_calib=calib)
    assert res_map["by_serial"]["aa11bb22cc33dd"]["slot"] == 5
    assert res_map["by_serial"]["aa11bb22cc33dd"]["src"] == "map"
    assert res_map["boxes"][0]["src_usb"] == 0


# ---------------------------------------------------------------- T9
def test_t9_rev_order():
    host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(2)"
    fresh = {f"rv{i:02d}": {"path": f"{host}#USB(1)#USB({i})"} for i in range(1, 5)}
    topo = reallan.merge_usb_topo({}, fresh, now=1700000200)
    res = reallan.usb_slot_order(topo, list(fresh.keys()), n_slots=4, rev=True)
    assert res["complete"] is True
    assert res["by_sr"] == {"rv01": 4, "rv02": 3, "rv03": 2, "rv04": 1}, res


# ---------------------------------------------------------------- T10
def test_t10_too_many_paths_ignored():
    host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(2)"
    fresh = {f"tm{i:02d}": {"path": f"{host}#USB(1)#USB({i})"} for i in range(1, 7)}
    topo = reallan.merge_usb_topo({}, fresh, now=1700000300)
    res = reallan.usb_slot_order(topo, ["tm01", "tm02", "tm03", "tm04"], n_slots=4)
    assert res["by_sr"] == {} and res["complete"] is False and res.get("why") == "too_many", res


# ---------------------------------------------------------------- T11
def test_t11_relabel_plan_and_endpoint():
    relabel_plan, real_box_relabel = _load_api_fns("relabel_plan", "real_box_relabel")
    items = [
        {"slot": 1, "serial": "sr01aaa", "label": "Galaxy S10 #05", "src": "usb"},
        {"slot": 2, "serial": "sr02bbb", "label": "Galaxy S10 #02", "src": "usb"},
        {"slot": 3, "serial": "sr03ccc", "label": "sr03ccc", "src": "usb"},
        {"slot": 4, "serial": "sr04ddd", "label": "", "src": "usb"},
        {"slot": 5, "serial": "sr05eee", "label": "VIP Rieng", "src": "usb"},
        {"slot": 6, "serial": "sr06fff", "label": "S9 #10", "src": "usb"},
    ]
    plan = relabel_plan(items)
    assert plan["prefix"] == "Galaxy S10", plan
    ch_by_sr = {c["serial"]: c for c in plan["changes"]}
    assert ch_by_sr["sr01aaa"]["new"] == "Galaxy S10 #01"
    assert "sr02bbb" not in ch_by_sr  # đã đúng tên -> không cần đổi
    assert ch_by_sr["sr03ccc"]["new"] == "Galaxy S10 #03"
    assert ch_by_sr["sr04ddd"]["new"] == "Galaxy S10 #04"
    assert ch_by_sr["sr06fff"]["new"] == "Galaxy S10 #06"
    assert len(plan["skipped"]) == 1 and plan["skipped"][0]["serial"] == "sr05eee", plan["skipped"]

    # Không có label mẫu nào -> tiền tố mặc định "Máy"
    plan_def = relabel_plan([{"slot": 1, "serial": "s1x", "label": ""}, {"slot": 2, "serial": "s2x", "label": "s2x"}])
    assert plan_def["prefix"] == "Máy" and plan_def["changes"][0]["new"] == "Máy #01"

    # Kiểm real_box_relabel: chưa complete -> 409; complete -> dry & chạy thật (sao lưu + PATCH)
    with tempfile.TemporaryDirectory() as td:
        host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(3)"
        db_rows = [
            {"id": "d1", "serial": "sr01aaa", "label": "Galaxy S10 #02", "status": "ready"},
            {"id": "d2", "serial": "sr02bbb", "label": "sr02bbb", "status": "ready"},
            {"id": "d3", "serial": "sr03ccc", "label": "Khach VIP", "status": "ready"},
        ]
        boxes_cfg = [{"id": "box1", "name": "Box 1", "node": "n1", "slots": 3, "map": {}}]
        fake_get = lambda path: ([{"data": {"real_boxes": boxes_cfg}}] if "settings" in path else db_rows)
        patched = []
        fake_patch = lambda path, body: patched.append((path, body))

        # Dùng wrapper giả lập để không gọi PowerShell thật khi chạy test trên Windows
        class _FakeReallan:
            default_usb_topo_path = staticmethod(reallan.default_usb_topo_path)
            load_usb_topo = staticmethod(reallan.load_usb_topo)
            save_usb_topo = staticmethod(reallan.save_usb_topo)
            merge_usb_topo = staticmethod(reallan.merge_usb_topo)
            default_usb_calib_path = staticmethod(reallan.default_usb_calib_path)
            load_usb_calib = staticmethod(reallan.load_usb_calib)
            save_usb_calib = staticmethod(reallan.save_usb_calib)
            resolve_box_slots = staticmethod(reallan.resolve_box_slots)
            collect_usb_topo = staticmethod(lambda _srs: {})

        # Chưa có topo / calib -> 409
        st409, body409 = real_box_relabel({"box": "box1", "dry": True}, reallan_mod=_FakeReallan, sb_get_fn=fake_get, sb_patch_fn=fake_patch, home=td, node_id="n1")
        assert st409 == 409 and "vị trí thật qua cổng USB" in body409.get("error", ""), (st409, body409)

        # Lưu đủ topo 3/3 + calib 3/3 (17/12r14)
        tp = reallan.merge_usb_topo({}, {
            "sr01aaa": {"path": f"{host}#USB(1)#USB(1)"},
            "sr02bbb": {"path": f"{host}#USB(1)#USB(2)"},
            "sr03ccc": {"path": f"{host}#USB(1)#USB(3)"},
        }, now=1700000500)
        reallan.save_usb_topo(reallan.default_usb_topo_path(td), tp)
        reallan.save_usb_calib(reallan.default_usb_calib_path(td), {
            "v": 1,
            "boxes": {"box1": {"by_suffix": {"USB(1)#USB(1)": 1, "USB(1)#USB(2)": 2, "USB(1)#USB(3)": 3}, "t": 1700000501}},
        })

        # dry=True
        st_dry, body_dry = real_box_relabel({"box": "box1", "dry": True}, reallan_mod=_FakeReallan, sb_get_fn=fake_get, sb_patch_fn=fake_patch, home=td, node_id="n1")
        assert st_dry == 200 and len(body_dry["changes"]) == 2 and len(body_dry["skipped"]) == 1, (st_dry, body_dry)
        assert not patched

        # dry=False -> tạo sao lưu + PATCH
        st_go, body_go = real_box_relabel({"box": "box1", "dry": False}, reallan_mod=_FakeReallan, sb_get_fn=fake_get, sb_patch_fn=fake_patch, home=td, node_id="n1")
        assert st_go == 200 and body_go["ok"] is True and len(body_go["changed"]) == 2, (st_go, body_go)
        assert body_go["backup"].startswith("real-relabel-") and body_go["backup"].endswith(".json")
        bak_full = os.path.join(td, "logs", body_go["backup"])
        assert os.path.isfile(bak_full), f"Thiếu file sao lưu {bak_full}"
        assert len(patched) == 2 and patched[0] == ("/rest/v1/real_devices?id=eq.d1", {"label": "Galaxy S10 #01"}), patched


# ---------------------------------------------------------------- T12
def test_t12_markers_versions_and_ui():
    assert reallan.REALLAN_VER in ("17/12r13", "17/12r14", "27/12r1"), f"REALLAN_VER sai: {reallan.REALLAN_VER!r}"
    assert _gen_of(REALLAN_SRC) >= 2026121713, f"reallan.py cb-gen sai: {_gen_of(REALLAN_SRC)}"
    assert _gen_of(DAEMON_SRC) >= 2026121713, f"real_daemon.py cb-gen sai: {_gen_of(DAEMON_SRC)}"
    assert _gen_of(API_SRC) >= 2026121713, f"real_api.py cb-gen sai: {_gen_of(API_SRC)}"
    assert _gen_of(SUA_SRC) >= 2026121713, f"sua-may-that.py cb-gen sai: {_gen_of(SUA_SRC)}"

    sua = _load_mod("sua_may_that_r13", SUA_P)
    assert sua.VER in ("17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), f"sua-may-that.py VER sai: {sua.VER!r}"
    assert "def usb_slot_order(" in sua.MUST.get("reallan.py", ())
    assert "def collect_usb_topo(" in sua.MUST.get("reallan.py", ())
    assert "def _usb_topo_refresh(" in sua.MUST.get("cloudphoned.py", ())
    assert "def real_box_relabel(" in sua.MUST.get("cpapi.py", ())

    miss = []
    for gp, local, mark, _svc in sua.FILES:
        data = open(os.path.join(ROOT, gp), "rb").read()
        if mark.encode("utf-8") not in data:
            miss.append(f"mark:{local}")
        for m in sua.MUST.get(local, ()):
            if m.encode("utf-8") not in data:
                miss.append(f"must:{local}:{m}")
    assert not miss, f"FILES mark / MUST không khớp: {miss}"

    # Kiểm real_daemon.py gọi load_usb_topo và _usb_topo_refresh
    assert "def _usb_topo_refresh(" in DAEMON_SRC
    assert "usb_topo=usb_topo" in DAEMON_SRC
    assert '"topo_busy": False' in DAEMON_SRC

    # Kiểm real_api.py có endpoint real-box-relabel
    assert 'act == "real-box-relabel"' in API_SRC

    # Kiểm index.html (Admin › Máy thật)
    assert "RL_BOXCHK" in INDEX_SRC
    assert "data-boxrelabel=" in INDEX_SRC
    assert "admin/real-box-relabel" in INDEX_SRC
    assert ("Số khe theo cổng USB thật của box" in INDEX_SRC or "Số khe đã hiệu chỉnh theo box thật" in INDEX_SRC)
    assert ("Số khe trên web lấy theo cổng USB thật của box" in INDEX_SRC or "Số khe lấy theo bảng hiệu chỉnh" in INDEX_SRC)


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
    print(f"\nTổng kết 17/12r13: {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
