# -*- coding: utf-8 -*-
"""17/12r14 — Hiệu chỉnh số khe Box P30 theo box thật (bỏ xếp khe DFS):
  T1. resolve_box_slots có topo nhưng KHÔNG có calib -> không còn src='usb'; khe theo '#N'/IP như trước r13; usb.complete=False.
  T2. calib đủ 20 suffix -> mọi bo src='usb' đúng khe, usb.complete=True; bo cổng USB(1)#USB(1) ra đúng khe 12 khi calib ghi 12.
  T3. usb_suffix đúng / host khác -> "".
  T4. usb_calib_infer:
      - nhóm 4 cổng biết 2 điểm (cổng1->12, cổng2->11) -> đoán cổng3->10, cổng4->9;
      - nhóm 1 điểm dùng slope chung khi mọi nhóm đã khớp đều cùng s;
      - điểm mâu thuẫn -> không đoán;
      - dự đoán trùng khe đã dùng hoặc trùng nhau -> bỏ.
  T5. calib đè theo suffix: bo thay serial mới cùng cổng vẫn ra đúng khe; save/load nguyên tử.
  T6. real_locate_run với sh giả: lệnh cuối chứa 'svc power stayon false' và 'keyevent 223'; real_blink_run cũng kết thúc bằng 'svc power stayon false' và 'keyevent 223'.
  T7. calib_validate(map, n_slots): trùng khe -> lỗi, ngoài 1..n -> lỗi; real_box_calib GET/POST (save + backup + skipped + duplicate 400 + clear) và real_box_locate (rented 409, screen 200, reboot non-USB 409, reboot USB 200).
  T8. Marker MUST/FILES/VER/cb-gen 2026121714 và UI index.html đúng.
"""
import ast
import importlib.util
import json
import os
import re
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REALLAN_P = os.path.join(ROOT, "windows", "reallan.py")
REALTOOLS_P = os.path.join(ROOT, "windows", "realtools.py")
DAEMON_P = os.path.join(ROOT, "realphone", "real_daemon.py")
API_P = os.path.join(ROOT, "realphone", "real_api.py")
SUA_P = os.path.join(ROOT, "realphone", "sua-may-that.py")
INDEX_P = os.path.join(ROOT, "blueroblox-site", "index.html")

REALLAN_SRC = open(REALLAN_P, encoding="utf-8").read()
REALTOOLS_SRC = open(REALTOOLS_P, encoding="utf-8").read()
DAEMON_SRC = open(DAEMON_P, encoding="utf-8").read()
API_SRC = open(API_P, encoding="utf-8").read()
SUA_SRC = open(SUA_P, encoding="utf-8").read()
INDEX_SRC = open(INDEX_P, encoding="utf-8").read()


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


reallan = _load_mod("reallan_r14", REALLAN_P)
realtools = _load_mod("realtools_r14", REALTOOLS_P)


def _gen_of(src):
    m = re.search(r"cb-gen:\s*(\d{8,12})", src)
    return int(m.group(1)) if m else 0


def _load_api_fns(*names):
    ns = {
        "re": re,
        "os": os,
        "json": json,
        "time": time,
        "threading": threading,
        "urllib": __import__("urllib.parse"),
    }
    tree = ast.parse(API_SRC, API_P)
    wanted = set(names)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id in ("_RELABEL_PAT", "_LOCATE_LOCK", "_LOCATE_BUSY"):
                    exec(compile(ast.Module(body=[node], type_ignores=[]), API_P, "exec"), ns)
        elif isinstance(node, ast.FunctionDef) and node.name in wanted:
            exec(compile(ast.Module(body=[node], type_ignores=[]), API_P, "exec"), ns)
    missing = [n for n in names if n not in ns]
    assert not missing, f"real_api.py thiếu hàm: {missing}"
    return [ns[n] for n in names]


# ---------------------------------------------------------------- T1
def test_t1_topo_without_calib_falls_back_to_label_and_ip():
    host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(5)"
    srs = [f"sr{i:02d}r14" for i in range(1, 21)]
    srs[0] = "aa11bb22cc33dd"  # ở cổng USB(1)#USB(1), nhưng label = serial (không có #N)

    db_devs = []
    seen_devs = {}
    fresh_topo = {}
    lbl_n = 0
    for idx, sr in enumerate(srs, start=1):
        h = (idx - 1) // 4 + 1
        p = (idx - 1) % 4 + 1
        fresh_topo[sr] = {"path": f"{host}#USB({h})#USB({p})"}
        if sr == "aa11bb22cc33dd":
            lb = sr
        else:
            lbl_n += 1
            lb = f"S10 #{lbl_n:02d}"
        db_devs.append({"id": f"d{idx}", "serial": sr, "label": lb, "status": "ready"})
        seen_devs[sr] = {"state": "device", "via": "lan", "ip": f"192.0.2.{10 + idx}", "net_via": "lan"}

    topo = reallan.merge_usb_topo({}, fresh_topo, now=1700001000)
    res = reallan.resolve_box_slots(boxes_cfg=[], seen_devs=seen_devs, db_devs=db_devs, node_id="n1", usb_topo=topo)
    bx = res["boxes"][0]
    assert all(it["src"] != "usb" for it in bx["items"]), "Có topo nhưng không có calib -> không được gán src='usb'"
    assert res["by_serial"]["aa11bb22cc33dd"]["slot"] == 20, res["by_serial"]["aa11bb22cc33dd"]
    assert res["by_serial"]["aa11bb22cc33dd"]["src"] == "ip"
    assert res["by_serial"][srs[1]]["src"] == "label"
    assert bx["usb"]["complete"] is False, bx["usb"]
    assert bx["usb"]["calib"] == 0 and bx["usb"]["infer"] == 0, bx["usb"]
    assert bx["src_usb"] == 0


# ---------------------------------------------------------------- T2
def test_t2_full_20_calib_usb1_usb1_maps_to_slot_12():
    host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(5)"
    # Xáo trộn hoàn toàn thứ tự khe thật vs thứ tự cổng DFS: USB(1)#USB(1) -> khe 12!
    perm = [12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 16, 15, 14, 13, 20, 19, 18, 17]
    fresh_topo = {}
    by_suffix = {}
    db_devs = []
    seen_devs = {}
    sr_slot12 = "bo_khe12_real"

    idx = 0
    for h in range(1, 6):
        for p in range(1, 5):
            real_slot = perm[idx]
            sr = sr_slot12 if idx == 0 else f"bo{idx + 1:02d}_fake"
            suf = f"USB({h})#USB({p})"
            fresh_topo[sr] = {"path": f"{host}#{suf}"}
            by_suffix[suf] = real_slot
            # Label cố tình sai hết
            db_devs.append({"id": f"id_{idx}", "serial": sr, "label": sr if idx == 0 else f"S10 #{20 - idx:02d}", "status": "ready"})
            seen_devs[sr] = {"state": "device", "via": "lan", "ip": f"192.0.2.{50 + idx}", "net_via": "lan"}
            idx += 1

    topo = reallan.merge_usb_topo({}, fresh_topo, now=1700001100)
    calib = {"v": 1, "boxes": {"box1": {"by_suffix": by_suffix, "t": 1700001105}}}
    res = reallan.resolve_box_slots(boxes_cfg=[], seen_devs=seen_devs, db_devs=db_devs, node_id="n1", usb_topo=topo, usb_calib=calib)
    bx = res["boxes"][0]
    assert res["by_serial"][sr_slot12]["slot"] == 12, res["by_serial"][sr_slot12]
    assert res["by_serial"][sr_slot12]["src"] == "usb"
    assert all(it["src"] == "usb" for it in bx["items"]), [it["src"] for it in bx["items"]]
    assert bx["usb"]["complete"] is True, bx["usb"]
    assert bx["usb"]["calib"] == 20 and bx["usb"]["infer"] == 0, bx["usb"]
    assert bx["src_usb"] == 20


# ---------------------------------------------------------------- T3
def test_t3_usb_suffix():
    host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(5)"
    other = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(8)"
    assert reallan.usb_suffix(f"{host}#USB(1)#USB(3)", host) == "USB(1)#USB(3)"
    assert reallan.usb_suffix(f"{host}#USB(1)", host) == "USB(1)"
    assert reallan.usb_suffix(f"{other}#USB(1)#USB(3)", host) == ""
    assert reallan.usb_suffix(host, host) == ""
    assert reallan.usb_suffix("", host) == ""
    assert reallan.usb_suffix(None, host) == ""


# ---------------------------------------------------------------- T4
def test_t4_usb_calib_infer():
    host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(5)"
    # 4a. Nhóm 4 cổng biết 2 điểm: cổng1->12, cổng2->11 -> đoán cổng3->10, cổng4->9
    #     Thêm nhóm thứ 2 có 1 điểm (cổng1->8) -> dùng slope chung s=-1 -> đoán cổng2->7, cổng3->6, cổng4->5
    fresh = {
        "h1p1": {"path": f"{host}#USB(1)#USB(1)"},
        "h1p2": {"path": f"{host}#USB(1)#USB(2)"},
        "h1p3": {"path": f"{host}#USB(1)#USB(3)"},
        "h1p4": {"path": f"{host}#USB(1)#USB(4)"},
        "h2p1": {"path": f"{host}#USB(2)#USB(1)"},
        "h2p2": {"path": f"{host}#USB(2)#USB(2)"},
        "h2p3": {"path": f"{host}#USB(2)#USB(3)"},
        "h2p4": {"path": f"{host}#USB(2)#USB(4)"},
    }
    topo = reallan.merge_usb_topo({}, fresh, now=1700001200)
    known = {"h1p1": 12, "h1p2": 11, "h2p1": 8}
    inf = reallan.usb_calib_infer(topo, known, list(fresh.keys()), n_slots=20)
    assert inf == {"h1p3": 10, "h1p4": 9, "h2p2": 7, "h2p3": 6, "h2p4": 5}, f"Suy luận sai: {inf}"

    # 4b. Điểm mâu thuẫn -> không đoán cho nhóm mâu thuẫn
    bad_known = {"h1p1": 12, "h1p2": 11, "h1p3": 15}
    inf_bad = reallan.usb_calib_infer(topo, bad_known, ["h1p1", "h1p2", "h1p3", "h1p4"], n_slots=20)
    assert inf_bad == {}, f"Điểm mâu thuẫn phải không đoán: {inf_bad}"

    # 4c. Dự đoán trùng khe đã dùng -> bỏ khe trùng, vẫn giữ khe hợp lệ
    used_known = {"h1p1": 12, "h1p2": 11, "h2p1": 10}  # khe 10 đã bị h2p1 dùng!
    inf_col = reallan.usb_calib_infer(topo, used_known, ["h1p1", "h1p2", "h1p3", "h1p4", "h2p1"], n_slots=20)
    assert "h1p3" not in inf_col, f"h1p3 đoán khe 10 trùng đã dùng phải bị bỏ: {inf_col}"
    assert inf_col.get("h1p4") == 9, f"h1p4 vẫn phải đoán khe 9: {inf_col}"

    # 4d. Tích hợp vào resolve_box_slots: src='infer', usb.complete=False, usb.calib=2, usb.infer=2
    res_inf = reallan.resolve_box_slots(
        boxes_cfg=[{"id": "box1", "name": "Box 1", "node": "n1", "slots": 20, "map": {}}],
        seen_devs={sr: {"state": "device", "via": "lan", "ip": f"192.0.2.{i + 1}", "net_via": "lan"} for i, sr in enumerate(["h1p1", "h1p2", "h1p3", "h1p4"])},
        db_devs=[{"id": sr, "serial": sr, "label": sr, "status": "ready"} for sr in ["h1p1", "h1p2", "h1p3", "h1p4"]],
        node_id="n1",
        usb_topo=topo,
        usb_calib={"v": 1, "boxes": {"box1": {"by_suffix": {"USB(1)#USB(1)": 12, "USB(1)#USB(2)": 11}, "t": 1700001201}}},
    )
    assert res_inf["by_serial"]["h1p1"]["src"] == "usb" and res_inf["by_serial"]["h1p1"]["slot"] == 12
    assert res_inf["by_serial"]["h1p3"]["src"] == "infer" and res_inf["by_serial"]["h1p3"]["slot"] == 10
    assert res_inf["by_serial"]["h1p4"]["src"] == "infer" and res_inf["by_serial"]["h1p4"]["slot"] == 9
    assert res_inf["boxes"][0]["usb"]["complete"] is False
    assert res_inf["boxes"][0]["usb"]["calib"] == 2 and res_inf["boxes"][0]["usb"]["infer"] == 2


# ---------------------------------------------------------------- T5
def test_t5_calib_by_suffix_survives_board_replacement_and_atomic_io():
    host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(5)"
    p1 = f"{host}#USB(1)#USB(1)"
    p2 = f"{host}#USB(1)#USB(2)"
    topo0 = reallan.merge_usb_topo({}, {"old_bo": {"path": p1}, "keep_bo": {"path": p2}}, now=100)
    calib = {"v": 1, "boxes": {"box1": {"by_suffix": {"USB(1)#USB(1)": 12, "USB(1)#USB(2)": 11}, "t": 101}}}

    # Thay bo mới vào đúng cổng USB(1)#USB(1)
    topo1 = reallan.merge_usb_topo(topo0, {"new_bo": {"path": p1}}, now=200)
    res = reallan.resolve_box_slots(
        boxes_cfg=[{"id": "box1", "name": "Box 1", "node": "n1", "slots": 20, "map": {}}],
        seen_devs={},
        db_devs=[{"id": "1", "serial": "new_bo", "label": "new_bo"}, {"id": "2", "serial": "keep_bo", "label": "keep_bo"}],
        node_id="n1",
        usb_topo=topo1,
        usb_calib=calib,
    )
    assert res["by_serial"]["new_bo"]["slot"] == 12 and res["by_serial"]["new_bo"]["src"] == "usb", res["by_serial"]
    assert res["by_serial"]["keep_bo"]["slot"] == 11 and res["by_serial"]["keep_bo"]["src"] == "usb"
    assert res["boxes"][0]["usb"]["complete"] is True

    with tempfile.TemporaryDirectory() as td:
        cp = reallan.default_usb_calib_path(td)
        assert cp.endswith(os.path.join("logs", "real-usb-calib.json"))
        assert reallan.save_usb_calib(cp, calib) is True
        loaded = reallan.load_usb_calib(cp)
        assert loaded == calib, (loaded, calib)


# ---------------------------------------------------------------- T6
def test_t6_real_locate_run_and_blink_run_restore_sleep():
    loc_cmds = []
    loc_sleeps = []
    res_loc = realtools.real_locate_run(lambda c, t=10: loc_cmds.append(c), secs=10, sleep_fn=lambda s: loc_sleeps.append(s))
    assert res_loc == {"ok": True, "secs": 10}, res_loc
    assert any("input keyevent 224" in c for c in loc_cmds), loc_cmds
    assert any("input keyevent 223" in c for c in loc_cmds[:-1]), loc_cmds
    assert "svc power stayon false" in loc_cmds[-1] and "keyevent 223" in loc_cmds[-1], f"Lệnh cuối real_locate_run sai: {loc_cmds[-1]!r}"
    assert loc_sleeps and all(s == 2 for s in loc_sleeps), loc_sleeps

    bl_cmds = []
    res_bl = realtools.real_blink_run(lambda c, t=10: bl_cmds.append(c), slot_label="#12", secs=5, sleep_fn=lambda _s: None)
    assert res_bl["ok"] is True
    assert "svc power stayon false" in bl_cmds[-1] and "keyevent 223" in bl_cmds[-1], f"Lệnh cuối real_blink_run sai: {bl_cmds[-1]!r}"


# ---------------------------------------------------------------- T7
def test_t7_calib_validate_and_endpoints():
    calib_validate, real_box_calib, real_box_locate = _load_api_fns("calib_validate", "real_box_calib", "real_box_locate")

    # Hàm thuần calib_validate
    ok1, m1, err1 = calib_validate({"sr1": 1, "sr2": 20}, 20)
    assert ok1 is True and m1 == {"sr1": 1, "sr2": 20} and err1 == "", (ok1, m1, err1)

    ok_dup, _, err_dup = calib_validate({"sr1": 12, "sr2": 12}, 20)
    assert ok_dup is False and "12" in err_dup, (ok_dup, err_dup)

    ok_lo, _, _ = calib_validate({"sr1": 0}, 20)
    ok_hi, _, _ = calib_validate({"sr1": 21}, 20)
    ok_bool, _, _ = calib_validate({"sr1": True}, 20)
    assert not ok_lo and not ok_hi and not ok_bool

    # Kiểm real_box_calib GET/POST (save + backup + skipped + duplicate 400 + clear)
    with tempfile.TemporaryDirectory() as td:
        host = "PCIROOT(0)#PCI(1400)#USBROOT(0)#USB(5)"
        tp = reallan.merge_usb_topo({}, {
            "sr_a": {"path": f"{host}#USB(1)#USB(1)"},
            "sr_b": {"path": f"{host}#USB(1)#USB(2)"},
            "sr_c": {"path": f"{host}#USB(1)#USB(3)"},
        }, now=1700001500)
        reallan.save_usb_topo(reallan.default_usb_topo_path(td), tp)

        db_rows = [
            {"id": "1", "serial": "sr_a", "label": "S10 #01", "status": "ready", "phone_id": None},
            {"id": "2", "serial": "sr_b", "label": "S10 #02", "status": "rented", "phone_id": "p1"},
            {"id": "3", "serial": "sr_c", "label": "S10 #03", "status": "ready", "phone_id": None},
            {"id": "4", "serial": "sr_nopath", "label": "S10 #04", "status": "ready", "phone_id": None},
        ]
        boxes_cfg = [{"id": "box1", "name": "Box 1", "node": "n1", "slots": 20, "map": {}}]
        fake_get = lambda path: ([{"data": {"real_boxes": boxes_cfg}}] if "settings" in path else db_rows)
        seen_fake = {
            "sr_a": {"state": "device", "via": "usb"},
            "sr_b": {"state": "device", "via": "lan"},
            "sr_c": {"state": "offline", "via": "lan"},
        }

        # POST lưu 2 điểm + 1 serial không có path -> skipped
        st_p, res_p = real_box_calib(
            "POST",
            body={"box": "box1", "map": {"sr_a": 12, "sr_b": 11, "sr_nopath": 5}},
            reallan_mod=reallan, sb_get_fn=fake_get, home=td, node_id="n1", collect_topo=False,
        )
        assert st_p == 200 and res_p["ok"] is True and res_p["saved"] == 2 and res_p["skipped"] == ["sr_nopath"], (st_p, res_p)

        # GET đọc lại: sr_a=12 (calib), sr_b=11 (calib), sr_c=10 (infer!), sắp đúng thứ tự path
        st_g, res_g = real_box_calib(
            "GET",
            query={"box": "box1"},
            reallan_mod=reallan, sb_get_fn=fake_get, home=td, node_id="n1", seen_devs=seen_fake, collect_topo=False,
        )
        assert st_g == 200 and res_g["ok"] is True and res_g["host"] == host, (st_g, res_g)
        pos_by_sr = {p["serial"]: p for p in res_g["positions"]}
        assert [p["serial"] for p in res_g["positions"][:3]] == ["sr_a", "sr_b", "sr_c"]
        assert pos_by_sr["sr_a"]["slot_calib"] == 12 and pos_by_sr["sr_a"]["usb"] is True
        assert pos_by_sr["sr_b"]["slot_calib"] == 11 and pos_by_sr["sr_b"]["rented"] is True
        assert pos_by_sr["sr_c"]["slot_calib"] is None and pos_by_sr["sr_c"]["slot_infer"] == 10

        # POST trùng khe NGAY TRONG 1 lần gửi (sr_a và sr_c cùng 12) -> 400 nêu rõ khe 12
        st_dup, res_dup = real_box_calib(
            "POST",
            body={"box": "box1", "map": {"sr_a": 12, "sr_c": 12}},
            reallan_mod=reallan, sb_get_fn=fake_get, home=td, node_id="n1", collect_topo=False,
        )
        assert st_dup == 400 and "12" in res_dup.get("error", ""), (st_dup, res_dup)

        # POST cập nhật hợp lệ -> phải sao lưu file calib cũ sang logs/real-usb-calib-<ts>.json
        st_p2, res_p2 = real_box_calib(
            "POST",
            body={"box": "box1", "map": {"sr_c": 10}},
            reallan_mod=reallan, sb_get_fn=fake_get, home=td, node_id="n1", collect_topo=False,
        )
        assert st_p2 == 200 and res_p2["saved"] == 3, (st_p2, res_p2)
        baks = [f for f in os.listdir(os.path.join(td, "logs")) if f.startswith("real-usb-calib-") and f.endswith(".json")]
        assert baks, "Phải sao lưu file calib cũ trước khi ghi đè"

        # review r14: gõ lại 1 khe đã có (sr_c -> 12, sr_a đang giữ 12) -> số mới thắng, sr_a bỏ số cũ (không báo trùng)
        st_re, res_re = real_box_calib(
            "POST",
            body={"box": "box1", "map": {"sr_c": 12}},
            reallan_mod=reallan, sb_get_fn=fake_get, home=td, node_id="n1", collect_topo=False,
        )
        assert st_re == 200 and res_re["saved"] == 2, (st_re, res_re)
        cal_re = reallan.load_usb_calib(reallan.default_usb_calib_path(td))["boxes"]["box1"]["by_suffix"]
        assert sorted(cal_re.values()) == [11, 12], cal_re

        # POST clear:true
        st_cl, res_cl = real_box_calib(
            "POST",
            body={"box": "box1", "clear": True},
            reallan_mod=reallan, sb_get_fn=fake_get, home=td, node_id="n1", collect_topo=False,
        )
        assert st_cl == 200 and res_cl["saved"] == 0
        assert reallan.load_usb_calib(reallan.default_usb_calib_path(td))["boxes"] == {}

    # Kiểm real_box_locate
    st_r, res_r = real_box_locate({"serial": "sr_b", "mode": "screen"}, is_rented_fn=lambda _s: True, realtools_mod=realtools)
    assert st_r == 409 and "Máy đang có khách thuê" in res_r.get("error", ""), (st_r, res_r)

    done_ev = threading.Event()
    called_sh = []

    class _FastRT:
        @staticmethod
        def real_locate_run(sh, secs=20, sleep_fn=None):
            res = realtools.real_locate_run(sh, secs=secs, sleep_fn=lambda _s: None)
            done_ev.set()
            return res

    st_sc, res_sc = real_box_locate(
        {"serial": "aa11bb22cc33dd", "mode": "screen", "secs": 20},
        is_rented_fn=lambda _s: False,
        shell_fn=lambda c, t=10: called_sh.append(c),
        realtools_mod=_FastRT,
    )
    assert st_sc == 200 and res_sc["ok"] is True and "cc33dd" in res_sc["msg"] and "20" in res_sc["msg"], (st_sc, res_sc)
    assert done_ev.wait(timeout=3.0), "Thread real_locate_run không chạy"
    assert called_sh and "svc power stayon false" in called_sh[-1]

    # mode='reboot' khi KHÔNG phải USB -> 409
    st_rb_no, res_rb_no = real_box_locate(
        {"serial": "aa11bb22cc33dd", "mode": "reboot"},
        is_rented_fn=lambda _s: False,
        usb_check_fn=lambda _s: False,
    )
    assert st_rb_no == 409 and "chế độ USB" in res_rb_no.get("error", ""), (st_rb_no, res_rb_no)

    # mode='reboot' khi đang ở USB -> 200 gọi adb -s <sr> reboot
    adb_calls = []
    st_rb_ok, res_rb_ok = real_box_locate(
        {"serial": "aa11bb22cc33dd", "mode": "reboot"},
        is_rented_fn=lambda _s: False,
        usb_check_fn=lambda _s: True,
        adb_fn=lambda args, t=15: adb_calls.append(args),
    )
    assert st_rb_ok == 200 and res_rb_ok["ok"] is True and adb_calls == [["-s", "aa11bb22cc33dd", "reboot"]], (st_rb_ok, adb_calls)


# ---------------------------------------------------------------- T8
def test_t8_markers_versions_and_ui():
    assert reallan.REALLAN_VER in ("17/12r14", "27/12r1"), f"REALLAN_VER sai: {reallan.REALLAN_VER!r}"
    assert _gen_of(REALLAN_SRC) >= 2026121714, f"reallan.py cb-gen sai: {_gen_of(REALLAN_SRC)}"
    assert _gen_of(REALTOOLS_SRC) >= 2026121714, f"realtools.py cb-gen sai: {_gen_of(REALTOOLS_SRC)}"
    assert _gen_of(DAEMON_SRC) >= 2026121714, f"real_daemon.py cb-gen sai: {_gen_of(DAEMON_SRC)}"
    assert _gen_of(API_SRC) >= 2026121714, f"real_api.py cb-gen sai: {_gen_of(API_SRC)}"
    assert _gen_of(SUA_SRC) >= 2026121714, f"sua-may-that.py cb-gen sai: {_gen_of(SUA_SRC)}"

    sua = _load_mod("sua_may_that_r14", SUA_P)
    assert sua.VER in ("17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), f"sua-may-that.py VER sai: {sua.VER!r}"
    assert "def real_box_calib(" in sua.MUST.get("cpapi.py", ())
    assert "def real_box_locate(" in sua.MUST.get("cpapi.py", ())
    assert "def real_locate_run(" in sua.MUST.get("realtools.py", ())
    assert (
        """("windows/reallan.py", "reallan.py", 'REALLAN_VER = "17/12r14"', "cloudphoned")""" in SUA_SRC
        or """("windows/reallan.py", "reallan.py", 'REALLAN_VER = "27/12r1"', "cloudphoned")""" in SUA_SRC
    )

    miss = []
    for gp, local, mark, _svc in sua.FILES:
        data = open(os.path.join(ROOT, gp), "rb").read()
        if mark.encode("utf-8") not in data:
            miss.append(f"mark:{local}")
        for m in sua.MUST.get(local, ()):
            if m.encode("utf-8") not in data:
                miss.append(f"must:{local}:{m}")
    assert not miss, f"FILES mark / MUST không khớp: {miss}"

    # real_daemon.py nạp usb_calib
    assert "load_usb_calib" in DAEMON_SRC and "usb_calib=usb_calib" in DAEMON_SRC

    # real_api.py có đủ 2 route mới
    assert 'act == "real-box-locate"' in API_SRC
    assert 'act == "real-box-calib"' in API_SRC

    # index.html Kiểm box + rlGuideHtml mục 9
    assert "data-boxcalib=" in INDEX_SRC
    assert "admin/real-box-calib" in INDEX_SRC
    assert "admin/real-box-locate" in INDEX_SRC
    assert "Số khe đã hiệu chỉnh theo box thật" in INDEX_SRC
    assert "Dò số khe bằng đèn" in INDEX_SRC
    assert "đoán theo quy luật hub — nháy để chắc" in INDEX_SRC
    assert "Số khe lấy theo bảng hiệu chỉnh" in INDEX_SRC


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
    print(f"\nTổng kết 17/12r14: {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
