# -*- coding: utf-8 -*-
"""27/12r1 · #86 — Máy thật cắm Box mới qua USB:
  1. _box_auto_boxes + _box_auto_state: 20 bo LAN (box1) + 17 bo USB (box2) + box3 trống → máy chủ mixed/False, box2 usb/True, bver 27/12r1, ver 17/12r11.
  2. 5 bo USB chưa mở LAN → box2 ready False, need 5 nhãn, armed_n 12.
  3. Box chỉ 2 bo USB → ready False (usb_n < 3).
  4. boxes_cfg=None → suy boxes từ box_by_sr đúng thứ tự xuất hiện.
  5. Dữ liệu rác (info không phải dict, slot "abc", sr rỗng) → không ném lỗi.
  6. Bo đang thuê chưa từng LAN (rented, không lan_known) ở USB → không tính want/need.
  7. Tương thích ngược đầu vào T4 của test_1712r11 → các khoá cũ y hệt.
  8. real_net_hold_plan: đủ bảng hold / release / "".
  9. Kiểm nguồn real_daemon.py: Việc C trước # 05/12d, real_net_hold_plan trước key = json.dumps(info, REAL_NET_HOLD, NET_HOLD_NOTE, boxes_cfg=.
 10. sua-may-that.py: VER == "27/12r1", MUST["cloudphoned.py"] có 2 dấu mới, cb-gen >= 2026122701.
"""
import ast
import importlib.util
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DAEMON_P = os.path.join(ROOT, "realphone", "real_daemon.py")
SUA_P = os.path.join(ROOT, "realphone", "sua-may-that.py")
REALLAN_P = os.path.join(ROOT, "windows", "reallan.py")

DAEMON_SRC = open(DAEMON_P, encoding="utf-8").read()
SUA_SRC = open(SUA_P, encoding="utf-8").read()
REALLAN_SRC = open(REALLAN_P, encoding="utf-8").read()

NET_HOLD_MARK = "🔌 Chưa có mạng"
NET_HOLD_NOTE = "🔌 Chưa có mạng (Box đang ở chế độ USB) — tạm ngừng bán, có mạng là tự mở bán lại"


def _gen_of(src):
    m = re.search(r"cb-gen:\s*(\d{8,12})", src)
    return int(m.group(1)) if m else 0


def _load_fns(src, path, *names, extra_ns=None):
    ns = {"re": re}
    if extra_ns:
        ns.update(extra_ns)
    tree = ast.parse(src, path)
    wanted = set(names)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            exec(compile(ast.Module(body=[node], type_ignores=[]), path, "exec"), ns)
    missing = [n for n in names if n not in ns]
    assert not missing, f"{os.path.basename(path)} thiếu hàm: {missing}"
    return [ns[n] for n in names]


def _load_sua():
    spec = importlib.util.spec_from_file_location("sua_may_that_2712r1", SUA_P)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_reallan():
    spec = importlib.util.spec_from_file_location("reallan_2712r1", REALLAN_P)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_scenario_base(now_t=80000.0):
    seen = {}
    devs = {}
    box_by_sr = {}
    for i in range(1, 21):
        sr = f"SERIALA{i:02d}"
        seen[sr] = {"state": "device", "via": "lan", "target": f"192.0.2.{i}:5555"}
        devs[f"ida{i}"] = {"id": f"ida{i}", "serial": sr, "label": f"S10-A #{i:02d}"}
        box_by_sr[sr] = {"box": "box1", "slot": i, "slot_state": "ok"}
    for i in range(1, 18):
        sr = f"SERIALB{i:02d}"
        seen[sr] = {"state": "device", "via": "usb", "target": sr}
        devs[f"idb{i}"] = {"id": f"idb{i}", "serial": sr, "label": f"S10-B #{i:02d}"}
        box_by_sr[sr] = {"box": "box2", "slot": i, "slot_state": "usb_only"}
    tt = {sr: {"t": now_t - 10, "ok": True} for sr in seen}
    boxes_cfg = [
        {"id": "box1", "name": "Box 3", "slots": 20},
        {"id": "box2", "name": "Box 2", "slots": 20},
        {"id": "box3", "name": "Box 3", "slots": 20},
    ]
    return seen, devs, box_by_sr, tt, boxes_cfg


# ---------------------------------------------------------------- 1
def test_01_real_scenario_lan_plus_new_usb_box():
    (_box_auto_boxes, _box_auto_state) = _load_fns(DAEMON_SRC, DAEMON_P, "_box_auto_boxes", "_box_auto_state")
    now_t = 80000.0
    seen, devs, box_by_sr, tt, boxes_cfg = _make_scenario_base(now_t)
    st = _box_auto_state(seen, devs, box_by_sr, tt, set(), set(), now_t, boxes_cfg=boxes_cfg)

    assert st["mode"] == "mixed", st
    assert st["ready_to_switch"] is False, st
    assert st["usb_n"] == 17 and st["lan_n"] == 20, st
    assert st["ver"] == "17/12r11" and st["bver"] == "27/12r1", st
    assert st["fast"] is True and st["t"] == now_t, st

    boxes = st["boxes"]
    assert len(boxes) == 3, boxes

    b0 = boxes[0]
    assert b0["id"] == "box1" and b0["name"] == "Box 3" and b0["slots_n"] == 20, b0
    assert b0["mode"] == "lan" and b0["lan_n"] == 20 and b0["usb_n"] == 0 and b0["off_n"] == 0, b0
    assert b0["ready_to_switch"] is False and len(b0["slots"]) == 20, b0

    b1 = boxes[1]
    assert b1["id"] == "box2" and b1["name"] == "Box 2" and b1["slots_n"] == 20, b1
    assert b1["mode"] == "usb" and b1["usb_n"] == 17 and b1["lan_n"] == 0 and b1["off_n"] == 0, b1
    assert b1["armed_n"] == 17 and b1["want_n"] == 17 and b1["need"] == [], b1
    assert b1["ready_to_switch"] is True, b1
    assert len(b1["slots"]) == 17, b1["slots"]
    assert b1["slots"]["1"] == {"sr": "SERIALB01", "label": "S10-B #01", "st": "usb_only", "via": "usb"}, b1["slots"]["1"]

    b2 = boxes[2]
    assert b2["id"] == "box3" and b2["name"] == "Box 3" and b2["slots_n"] == 20, b2
    assert b2["mode"] == "none" and b2["usb_n"] == 0 and b2["lan_n"] == 0 and b2["slots"] == {}, b2
    assert b2["ready_to_switch"] is False, b2


# ---------------------------------------------------------------- 2
def test_02_five_usb_not_armed():
    (_box_auto_boxes, _box_auto_state) = _load_fns(DAEMON_SRC, DAEMON_P, "_box_auto_boxes", "_box_auto_state")
    now_t = 80000.0
    seen, devs, box_by_sr, tt, boxes_cfg = _make_scenario_base(now_t)
    for i in range(13, 18):
        tt.pop(f"SERIALB{i:02d}", None)
    st = _box_auto_state(seen, devs, box_by_sr, tt, set(), set(), now_t, boxes_cfg=boxes_cfg)
    b1 = st["boxes"][1]
    assert b1["id"] == "box2" and b1["mode"] == "usb", b1
    assert b1["ready_to_switch"] is False, b1
    assert b1["armed_n"] == 12 and b1["want_n"] == 17, b1
    assert b1["need"] == [f"S10-B #{i:02d}" for i in range(13, 18)], b1["need"]


# ---------------------------------------------------------------- 3
def test_03_only_two_usb_not_ready():
    (_box_auto_boxes, _box_auto_state) = _load_fns(DAEMON_SRC, DAEMON_P, "_box_auto_boxes", "_box_auto_state")
    now_t = 80000.0
    seen = {
        "SERIALC01": {"state": "device", "via": "usb"},
        "SERIALC02": {"state": "device", "via": "usb"},
    }
    devs = {
        "c1": {"id": "c1", "serial": "SERIALC01", "label": "S10-C #01"},
        "c2": {"id": "c2", "serial": "SERIALC02", "label": "S10-C #02"},
    }
    box_by_sr = {
        "SERIALC01": {"box": "box2", "slot": 1, "slot_state": "usb_only"},
        "SERIALC02": {"box": "box2", "slot": 2, "slot_state": "usb_only"},
    }
    tt = {sr: {"t": now_t - 5, "ok": True} for sr in seen}
    st = _box_auto_state(seen, devs, box_by_sr, tt, set(), set(), now_t, boxes_cfg=[{"id": "box2", "name": "Box 2", "slots": 20}])
    b = st["boxes"][0]
    assert b["mode"] == "usb" and b["usb_n"] == 2 and b["armed_n"] == 2 and b["want_n"] == 2, b
    assert b["ready_to_switch"] is False, b


# ---------------------------------------------------------------- 4
def test_04_boxes_cfg_none_uses_box_by_sr_order():
    (_box_auto_boxes, _box_auto_state) = _load_fns(DAEMON_SRC, DAEMON_P, "_box_auto_boxes", "_box_auto_state")
    now_t = 80000.0
    seen, devs, box_by_sr, tt, _ = _make_scenario_base(now_t)
    st = _box_auto_state(seen, devs, box_by_sr, tt, set(), set(), now_t, boxes_cfg=None)
    assert [b["id"] for b in st["boxes"]] == ["box1", "box2"], st["boxes"]
    assert st["boxes"][0]["name"] == "box1" and st["boxes"][0]["slots_n"] == 20
    assert st["boxes"][1]["name"] == "box2" and st["boxes"][1]["slots_n"] == 20
    assert st["boxes"][1]["ready_to_switch"] is True


# ---------------------------------------------------------------- 5
def test_05_garbage_data_no_error():
    (_box_auto_boxes, _box_auto_state) = _load_fns(DAEMON_SRC, DAEMON_P, "_box_auto_boxes", "_box_auto_state")
    now_t = 80000.0
    seen = {
        "SERIALG01": {"state": "device", "via": "usb"},
        "SERIALG02": "corrupted",
        "SERIALG03": {"state": "offline", "via": "usb"},
    }
    box_by_sr = {
        "": {"box": "box1", "slot": 1, "slot_state": "ok"},
        "SERIALBAD1": None,
        "SERIALBAD2": "not-a-dict",
        "SERIALBAD3": {"box": "box1", "slot": "abc", "slot_state": "ok"},
        "SERIALBAD4": {"box": "box1", "slot": 0, "slot_state": "ok"},
        "SERIALBAD5": {"box": "box1", "slot": -3, "slot_state": "ok"},
        "SERIALG01": {"box": "box1", "slot": "5", "slot_state": "usb_only"},
        "SERIALG02": {"box": "box1", "slot": 6, "slot_state": "missing"},
        "SERIALG03": {"box": "box1", "slot": 7, "slot_state": "offline"},
    }
    boxes_cfg = [None, "junk", 123, {"id": "", "name": "", "slots": "bad"}]
    res = _box_auto_boxes(seen, box_by_sr, {"SERIALG01": {"t": "oops", "ok": True}}, None, None, now_t, boxes_cfg=boxes_cfg, label_by_sr={"SERIALG01": "G1"})
    assert isinstance(res, list) and len(res) == 2, res
    # Phần tử đầu từ boxes_cfg ở index 3 → id="box4", name="box4", slots_n=20
    assert res[0]["id"] == "box4" and res[0]["name"] == "box4" and res[0]["slots_n"] == 20, res[0]
    b1 = res[1]
    assert b1["id"] == "box1" and "5" in b1["slots"] and "0" not in b1["slots"] and "abc" not in b1["slots"], b1
    assert b1["slots"]["5"]["via"] == "usb" and b1["slots"]["6"]["via"] == "" and b1["slots"]["7"]["via"] == "", b1


# ---------------------------------------------------------------- 6
def test_06_rented_not_lan_known_excluded_from_want_need():
    (_box_auto_boxes, _box_auto_state) = _load_fns(DAEMON_SRC, DAEMON_P, "_box_auto_boxes", "_box_auto_state")
    now_t = 80000.0
    seen = {f"SERIALR{i:02d}": {"state": "device", "via": "usb"} for i in range(1, 5)}
    devs = {f"r{i}": {"id": f"r{i}", "serial": f"SERIALR{i:02d}", "label": f"R #{i:02d}"} for i in range(1, 5)}
    box_by_sr = {f"SERIALR{i:02d}": {"box": "box2", "slot": i, "slot_state": "usb_only"} for i in range(1, 5)}
    # SERIALR01: đang thuê, KHÔNG có trong lan_known → bỏ qua want/need
    # SERIALR02: đang thuê, CÓ trong lan_known → tính want/need
    rented = {"SERIALR01", "SERIALR02"}
    lan_known = {"SERIALR02"}
    tt = {
        "SERIALR02": {"t": now_t - 5, "ok": True},
        "SERIALR03": {"t": now_t - 5, "ok": True},
        "SERIALR04": {"t": now_t - 5, "ok": True},
    }
    st = _box_auto_state(seen, devs, box_by_sr, tt, rented, lan_known, now_t, boxes_cfg=[{"id": "box2", "name": "Box 2", "slots": 20}])
    b = st["boxes"][0]
    assert b["usb_n"] == 4 and b["want_n"] == 3 and b["armed_n"] == 3 and b["need"] == [], b
    assert b["ready_to_switch"] is True, b

    # Nếu SERIALR02 chưa mở LAN → vẫn vào need
    tt2 = {"SERIALR03": {"t": now_t - 5, "ok": True}, "SERIALR04": {"t": now_t - 5, "ok": True}}
    st2 = _box_auto_state(seen, devs, box_by_sr, tt2, rented, lan_known, now_t, boxes_cfg=[{"id": "box2", "name": "Box 2", "slots": 20}])
    b2 = st2["boxes"][0]
    assert b2["want_n"] == 3 and b2["armed_n"] == 2 and b2["need"] == ["R #02"] and b2["ready_to_switch"] is False, b2


# ---------------------------------------------------------------- 7
def test_07_compat_t4_of_test_1712r11():
    (_box_auto_boxes, _box_auto_state) = _load_fns(DAEMON_SRC, DAEMON_P, "_box_auto_boxes", "_box_auto_state")
    now_t = 70000.0
    seen20 = {f"SERIALA{i:02d}": {"state": "device", "via": "usb"} for i in range(1, 21)}
    devs20 = {f"id{i}": {"id": f"id{i}", "serial": f"SERIALA{i:02d}", "label": f"S10 #{i:02d}"} for i in range(1, 21)}

    st_a = _box_auto_state(seen20, devs20, {}, {}, set(), set(), now_t)
    assert st_a["ver"] == "17/12r11" and st_a["fast"] is True and st_a["t"] == now_t
    assert st_a["mode"] == "usb" and st_a["usb_n"] == 20 and st_a["lan_n"] == 0
    assert st_a["want_n"] == 20 and st_a["armed_n"] == 0 and len(st_a["need"]) == 20
    assert st_a["ready_to_switch"] is False and st_a["missing"] == []
    assert st_a["bver"] == "27/12r1" and len(st_a["boxes"]) == 1 and st_a["boxes"][0]["id"] == "_new", st_a["boxes"]
    assert len(st_a["boxes"][0]["members_hint"]) == 20 and st_a["boxes"][0]["mode"] == "usb", st_a["boxes"][0]

    tt_ok = {sr: {"t": now_t - 10, "ok": True} for sr in seen20}
    st_b = _box_auto_state(seen20, devs20, {}, tt_ok, set(), set(), now_t)
    assert st_b["ready_to_switch"] is True and st_b["armed_n"] == 20 and st_b["want_n"] == 20 and st_b["need"] == []

    box_by_sr = {f"SERIALA{i:02d}": {"box": "box1", "slot": i, "slot_state": "missing"} for i in range(1, 21)}
    st_none = _box_auto_state({}, devs20, box_by_sr, {}, set(), set(), now_t)
    assert st_none["mode"] == "none" and len(st_none["missing"]) == 20 and st_none["ver"] == "17/12r11"


# ---------------------------------------------------------------- 8
def test_08_real_net_hold_plan_table():
    (real_net_hold_plan,) = _load_fns(DAEMON_SRC, DAEMON_P, "real_net_hold_plan", extra_ns={"NET_HOLD_MARK": NET_HOLD_MARK})
    # ready + usb + none + streak 2 → hold
    assert real_net_hold_plan("ready", None, "", "none", "usb", 2) == "hold"
    # streak 1 → ""
    assert real_net_hold_plan("ready", None, "", "none", "usb", 1) == ""
    # có phone_id → ""
    assert real_net_hold_plan("ready", "ph-123", "", "none", "usb", 3) == ""
    # via "lan" → ""
    assert real_net_hold_plan("ready", None, "", "none", "lan", 3) == ""
    # net_via "wlan" → ""
    assert real_net_hold_plan("ready", None, "", "wlan", "usb", 3) == ""
    # ended_at có mà wiped khác → ""
    assert real_net_hold_plan("ready", None, "", "none", "usb", 2, ended_at="2026-12-27T01:00:00Z", wiped_ended_at="", wipe_ok=True) == ""
    assert real_net_hold_plan("ready", None, "", "none", "usb", 2, ended_at="2026-12-27T01:00:00Z", wiped_ended_at="2026-12-26T01:00:00Z", wipe_ok=True) == ""
    # ended == wiped & wipe_ok True → hold
    assert real_net_hold_plan("ready", None, "", "none", "usb", 2, ended_at="2026-12-27T01:00:00Z", wiped_ended_at="2026-12-27T01:00:00Z", wipe_ok=True) == "hold"
    # ended == wiped & wipe_ok False → ""
    assert real_net_hold_plan("ready", None, "", "none", "usb", 2, ended_at="2026-12-27T01:00:00Z", wiped_ended_at="2026-12-27T01:00:00Z", wipe_ok=False) == ""
    # maint + note bắt đầu NET_HOLD_MARK + net "lan" → release
    assert real_net_hold_plan("maint", None, NET_HOLD_NOTE, "lan", "lan", 0) == "release"
    # maint + có phone_id → ""
    assert real_net_hold_plan("maint", "ph-123", NET_HOLD_NOTE, "lan", "lan", 0) == ""
    # maint + note khác + net → ""
    assert real_net_hold_plan("maint", None, "🛠 Admin bảo trì tay", "lan", "lan", 0) == ""
    # maint + mark + net "none" → ""
    assert real_net_hold_plan("maint", None, NET_HOLD_NOTE, "none", "usb", 2) == ""
    # status "rented" → ""
    assert real_net_hold_plan("rented", None, "", "none", "usb", 5) == ""


# ---------------------------------------------------------------- 9
def test_09_real_daemon_source_structure():
    # Việc C nằm TRƯỚC chú thích # 05/12d: máy thật im tuyệt đối
    idx_c = DAEMON_SRC.find('sr not in _rl.setdefault("chk_t", {})')
    idx_mute = DAEMON_SRC.find("# 05/12d: máy thật im tuyệt đối")
    assert idx_c != -1 and idx_mute != -1 and idx_c < idx_mute, f"Việc C phải đứng trước # 05/12d ({idx_c} vs {idx_mute})"

    # Trong thân _real_publish_check, real_net_hold_plan( đứng trước key = json.dumps(info
    m_chk = re.search(r"def _real_publish_check\(d, sr\):[\s\S]+?\ndef real_merge_info_cert", DAEMON_SRC)
    assert m_chk, "Không tìm thấy thân hàm _real_publish_check"
    chk_src = m_chk.group(0)
    idx_plan = chk_src.find("real_net_hold_plan(")
    idx_key = chk_src.find("key = json.dumps(info")
    assert idx_plan != -1 and idx_key != -1 and idx_plan < idx_key, \
        f"real_net_hold_plan( phải đứng trước key = json.dumps(info ({idx_plan} vs {idx_key})"

    # Hằng số cấu hình & chuỗi ghi chú chính xác
    assert 'REAL_NET_HOLD = _f("REAL_NET_HOLD", 1) > 0' in DAEMON_SRC, "Thiếu REAL_NET_HOLD = _f('REAL_NET_HOLD', 1) > 0"
    assert f'NET_HOLD_NOTE = "{NET_HOLD_NOTE}"' in DAEMON_SRC, "NET_HOLD_NOTE không khớp chính xác"

    # _box_auto_report truyền boxes_cfg= và có báo Telegram theo box + lưu bprev
    m_rep = re.search(r"def _box_auto_report\(seen, devs\):[\s\S]+?\ndef real_mute_boot", DAEMON_SRC)
    assert m_rep, "Không tìm thấy thân hàm _box_auto_report"
    rep_src = m_rep.group(0)
    assert "boxes_cfg=" in rep_src, "_box_auto_report phải truyền boxes_cfg="
    assert '"bprev"' in rep_src, "_box_auto_report phải lưu bprev vào box_auto_prev"
    assert 'real_said("boxusb:"' in rep_src and 'real_said("boxready:"' in rep_src, \
        "_box_auto_report phải dùng real_said('boxusb:'...) và real_said('boxready:'...)"


# ---------------------------------------------------------------- 10
def test_10_sua_may_that_and_cbgen():
    assert _gen_of(DAEMON_SRC) >= 2026122701, f"real_daemon.py cb-gen < 2026122701: {_gen_of(DAEMON_SRC)}"
    assert _gen_of(SUA_SRC) >= 2026122701, f"sua-may-that.py cb-gen < 2026122701: {_gen_of(SUA_SRC)}"

    sua = _load_sua()
    assert sua.VER in ("27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), f"sua-may-that.py VER phải là '27/12r1', got {sua.VER!r}"
    must_cd = sua.MUST.get("cloudphoned.py", ())
    assert "def real_net_hold_plan(" in must_cd, "MUST['cloudphoned.py'] thiếu def real_net_hold_plan("
    assert "def _box_auto_boxes(" in must_cd, "MUST['cloudphoned.py'] thiếu def _box_auto_boxes("
    assert "#        27/12r1 — 📦 #86" in SUA_SRC, "sua-may-that.py thiếu dòng nhật ký 27/12r1"

    miss = []
    for gp, local, mark, _svc in sua.FILES:
        data = open(os.path.join(ROOT, gp), "rb").read()
        if mark.encode("utf-8") not in data:
            miss.append(f"mark:{local}")
        for m in sua.MUST.get(local, ()):
            if m.encode("utf-8") not in data:
                miss.append(f"must:{local}:{m}")
    assert not miss, f"FILES mark / MUST không khớp: {miss}"


# ---------------------------------------------------------------- 11
def test_11_reallan_members_and_compat():
    rl = _load_reallan()
    assert rl.REALLAN_VER == "27/12r1", f"REALLAN_VER sai: {rl.REALLAN_VER!r}"

    # 11a. 2 box có members, IP xen kẽ nhau: mỗi bo đúng box của nó, khe theo thứ tự members
    seen = {
        "SRA2": {"state": "device", "via": "lan", "ip": "192.0.2.10", "model": "S10"},
        "SRB1": {"state": "device", "via": "lan", "ip": "192.0.2.11", "model": "S10"},
        "SRA1": {"state": "device", "via": "lan", "ip": "192.0.2.12", "model": "S10"},
        "SRB2": {"state": "device", "via": "lan", "ip": "192.0.2.13", "model": "S10"},
    }
    boxes_cfg = [
        {"id": "box1", "name": "Box 1", "slots": 4, "map": {}, "members": ["SRA1", "SRA2"]},
        {"id": "box2", "name": "Box 2", "slots": 4, "map": {}, "members": ["SRB2", "SRB1"]},
    ]
    res = rl.resolve_box_slots(boxes_cfg=boxes_cfg, seen_devs=seen, db_devs=[])
    bs = res["by_serial"]
    assert bs["SRA1"]["box"] == "box1" and bs["SRA1"]["slot"] == 1, bs["SRA1"]
    assert bs["SRA2"]["box"] == "box1" and bs["SRA2"]["slot"] == 2, bs["SRA2"]
    assert bs["SRB2"]["box"] == "box2" and bs["SRB2"]["slot"] == 1, bs["SRB2"]
    assert bs["SRB1"]["box"] == "box2" and bs["SRB1"]["slot"] == 2, bs["SRB1"]
    assert res["boxes"][0]["members_n"] == 2 and res["boxes"][1]["members_n"] == 2, res["boxes"]

    # Đổi sang USB (không còn IP) → khe vẫn giữ nguyên theo thứ tự members
    seen_usb = {k: {"state": "device", "via": "usb", "ip": "", "model": "S10"} for k in seen}
    res_usb = rl.resolve_box_slots(boxes_cfg=boxes_cfg, seen_devs=seen_usb, db_devs=[])
    assert res_usb["by_serial"]["SRA1"]["slot"] == 1 and res_usb["by_serial"]["SRA2"]["slot"] == 2
    assert res_usb["by_serial"]["SRB2"]["slot"] == 1 and res_usb["by_serial"]["SRB1"]["slot"] == 2

    # 11b. Serial lạ: vào box không có members; nếu box nào cũng có members thì không vào box nào
    seen_extra = dict(seen)
    seen_extra["SRSTRANGER"] = {"state": "device", "via": "usb", "ip": "", "model": "S10"}
    res_all_mem = rl.resolve_box_slots(boxes_cfg=boxes_cfg, seen_devs=seen_extra, db_devs=[])
    assert "SRSTRANGER" not in res_all_mem["by_serial"], res_all_mem["by_serial"]

    boxes_with_open = boxes_cfg + [{"id": "box3", "name": "Box 3", "slots": 4, "map": {}}]
    res_open = rl.resolve_box_slots(boxes_cfg=boxes_with_open, seen_devs=seen_extra, db_devs=[])
    assert res_open["by_serial"]["SRSTRANGER"]["box"] == "box3", res_open["by_serial"]["SRSTRANGER"]
    assert res_open["boxes"][2]["members_n"] == 0

    # 11c. Member đang offline nhưng có trong db: hiện ở đúng box với trạng thái missing
    seen_part = {"SRA1": {"state": "device", "via": "lan", "ip": "192.0.2.12", "model": "S10"}}
    db_devs = [
        {"serial": "SRA1", "label": "S10 A1"},
        {"serial": "SRA2", "label": "S10 A2"},
    ]
    res_off = rl.resolve_box_slots(boxes_cfg=[boxes_cfg[0]], seen_devs=seen_part, db_devs=db_devs)
    assert res_off["by_serial"]["SRA2"]["box"] == "box1", res_off["by_serial"]
    assert res_off["by_serial"]["SRA2"]["slot"] == 2, res_off["by_serial"]
    assert res_off["by_serial"]["SRA2"]["slot_state"] == "missing", res_off["by_serial"]

    # 11d. Không box nào có members (hoặc members không phải list): kết quả giống bản cũ (xếp theo IP tăng dần)
    boxes_plain = [
        {"id": "box1", "name": "Box 1", "slots": 4, "map": {}, "members": "not-a-list"},
    ]
    res_plain = rl.resolve_box_slots(boxes_cfg=boxes_plain, seen_devs=seen, db_devs=[])
    assert res_plain["boxes"][0]["members_n"] == 0
    order_srs = [it["serial"] for it in res_plain["boxes"][0]["items"]]
    assert order_srs == ["SRA2", "SRB1", "SRA1", "SRB2"], order_srs


# ---------------------------------------------------------------- 12
def test_12_box_auto_new_group_and_prep_net_hold():
    (_box_auto_boxes,) = _load_fns(DAEMON_SRC, DAEMON_P, "_box_auto_boxes")
    now_t = 90000.0
    # 12a. Có 3 bo device không thuộc box nào → có _new với members_hint đủ 3, mode usb
    seen = {
        "NEW03": {"state": "device", "via": "usb"},
        "NEW01": {"state": "device", "via": "usb"},
        "NEW02": {"state": "device", "via": "usb"},
        "KNOWN01": {"state": "device", "via": "lan"},
    }
    box_by_sr = {"KNOWN01": {"box": "box1", "slot": 1, "slot_state": "ok"}}
    tt = {sr: {"t": now_t - 5, "ok": True} for sr in ("NEW01", "NEW02", "NEW03")}
    out = _box_auto_boxes(
        seen, box_by_sr, tt, set(), set(), now_t,
        boxes_cfg=[{"id": "box1", "name": "Box 1", "slots": 20}],
        label_by_sr={"NEW01": "Moi 1"},
    )
    nb = [b for b in out if b["id"] == "_new"]
    assert len(nb) == 1, out
    nb0 = nb[0]
    assert nb0["name"] == "Box mới" and nb0["auto"] is True, nb0
    assert nb0["members_hint"] == ["NEW01", "NEW02", "NEW03"], nb0
    assert nb0["mode"] == "usb" and nb0["usb_n"] == 3 and nb0["lan_n"] == 0 and nb0["off_n"] == 0, nb0
    assert nb0["want_n"] == 3 and nb0["armed_n"] == 3 and nb0["need"] == [] and nb0["ready_to_switch"] is True, nb0
    assert nb0["slots_n"] == 20, nb0
    assert nb0["slots"]["1"] == {"sr": "NEW01", "label": "Moi 1", "st": "usb_only", "via": "usb"}, nb0["slots"]
    assert nb0["slots"]["2"]["sr"] == "NEW02" and nb0["slots"]["3"]["sr"] == "NEW03", nb0["slots"]

    # 12b. Không có bo lạ → không có _new
    out_none = _box_auto_boxes(
        {"KNOWN01": {"state": "device", "via": "lan"}},
        box_by_sr, {}, set(), set(), now_t,
        boxes_cfg=[{"id": "box1", "name": "Box 1", "slots": 20}],
    )
    assert all(b["id"] != "_new" for b in out_none), out_none

    # 12c. Serial dạng ip:port bị loại; unauthorized & lan phân loại st đúng
    seen_ip = {
        "192.0.2.55:5555": {"state": "device", "via": "lan"},
        "NEWLAN1": {"state": "device", "via": "lan"},
        "NEWUNAUTH1": {"state": "unauthorized", "via": "usb"},
    }
    out_ip = _box_auto_boxes(seen_ip, {}, {}, set(), set(), now_t, boxes_cfg=[])
    assert len(out_ip) == 1 and out_ip[0]["id"] == "_new", out_ip
    assert out_ip[0]["members_hint"] == ["NEWLAN1", "NEWUNAUTH1"], out_ip[0]
    assert out_ip[0]["slots"]["1"]["st"] == "ok" and out_ip[0]["slots"]["2"]["st"] == "unauthorized", out_ip[0]["slots"]

    # 12d. Kiểm mã nguồn real_do_prep: nhánh NET_HOLD_NOTE đứng trước dòng "status": "ready"
    m_prep = re.search(r"def real_do_prep\(d, sr\):[\s\S]+?\ndef real_do_pif", DAEMON_SRC)
    assert m_prep, "Không tìm thấy thân hàm real_do_prep"
    prep_src = m_prep.group(0)
    idx_nh = prep_src.find("NET_HOLD_NOTE")
    idx_rdy = prep_src.find('"status": "ready"')
    assert idx_nh != -1 and idx_rdy != -1 and idx_nh < idx_rdy, \
        f"real_do_prep phải có nhánh NET_HOLD_NOTE trước '\"status\": \"ready\"' ({idx_nh} vs {idx_rdy})"
    assert "tự kiểm đạt nhưng chưa có mạng" in prep_src, "real_do_prep thiếu log chờ mạng"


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
    print(f"\nTổng kết 27/12r1 (#86): {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
