# -*- coding: utf-8 -*-
"""17/12r9 — Máy thật tự sửa box (mở LAN hàng loạt + báo Telegram), chặn dòng ảo ip:port, bố cục tab Máy thật + Hướng dẫn + Tự kiểm số máy (#226 #227 #220):
  T1. real_daemon.py _is_lan_addr(sr): ip:port → True; serial thường / emulator-5554 / rỗng → False.
  T2. real_daemon.py _box_arm_cap(seen): 3 bo usb → 24; 2 bo usb → 4; bo lan → 4.
  T3. real_daemon.py _box_auto_state(...):
      (a) 20 bo usb, chưa mở → mode usb, need 20, ready False.
      (b) cả 20 có tt ok mới → ready True.
      (c) tt ok nhưng quá 1800 s → vẫn need.
      (d) bo thuê không có trong lan_known không tính vào want_n.
      (e) toàn lan + box_by_sr có 2 khe missing → mode lan, missing đúng slot, sắp xếp.
      (f) không có gì → mode none.
  T4. Tĩnh real_daemon.py / real_api.py / sua-may-that.py / index.html + cb-gen == 2026121709.
"""
import ast
import importlib.util
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DAEMON_P = os.path.join(ROOT, "realphone", "real_daemon.py")
API_P = os.path.join(ROOT, "realphone", "real_api.py")
SUA_P = os.path.join(ROOT, "realphone", "sua-may-that.py")
INDEX_P = os.path.join(ROOT, "blueroblox-site", "index.html")

DAEMON_SRC = open(DAEMON_P, encoding="utf-8").read()
API_SRC = open(API_P, encoding="utf-8").read()
SUA_SRC = open(SUA_P, encoding="utf-8").read()
INDEX_SRC = open(INDEX_P, encoding="utf-8").read()


def _gen_of(src):
    m = re.search(r"cb-gen:\s*(\d{8,12})", src)
    return int(m.group(1)) if m else 0


def _load_daemon_fns(*names):
    ns = {"re": re}
    tree = ast.parse(DAEMON_SRC, DAEMON_P)
    wanted = set(names)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            exec(compile(ast.Module(body=[node], type_ignores=[]), DAEMON_P, "exec"), ns)
    missing = [n for n in names if n not in ns]
    assert not missing, f"real_daemon.py thiếu hàm: {missing}"
    return [ns[n] for n in names]


def _load_sua():
    spec = importlib.util.spec_from_file_location("sua_may_that_r9", SUA_P)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- T1
def test_t1_is_lan_addr():
    (_is_lan_addr,) = _load_daemon_fns("_is_lan_addr")
    assert _is_lan_addr("192.0.2.10:5555") is True
    assert _is_lan_addr("198.51.100.25:5555") is True
    assert _is_lan_addr("203.0.113.1:5555") is True
    assert _is_lan_addr("BOXDEV001") is False
    assert _is_lan_addr("emulator-5554") is False
    assert _is_lan_addr("") is False
    assert _is_lan_addr(None) is False
    assert _is_lan_addr("192.0.2.10") is False


# ---------------------------------------------------------------- T2
def test_t2_box_arm_cap():
    (_box_arm_cap,) = _load_daemon_fns("_box_arm_cap")
    seen3 = {f"BOX0{i}": {"state": "device", "via": "usb"} for i in range(1, 4)}
    assert _box_arm_cap(seen3) == 24, f"3 bo usb phải trả 24, got {_box_arm_cap(seen3)}"

    seen2 = {f"BOX0{i}": {"state": "device", "via": "usb"} for i in range(1, 3)}
    assert _box_arm_cap(seen2) == 4, f"2 bo usb phải trả 4, got {_box_arm_cap(seen2)}"

    seen_lan = {f"BOX{i:02d}": {"state": "device", "via": "lan"} for i in range(1, 10)}
    assert _box_arm_cap(seen_lan) == 4, f"bo lan phải trả 4, got {_box_arm_cap(seen_lan)}"

    assert _box_arm_cap({}) == 4


# ---------------------------------------------------------------- T3
def test_t3_box_auto_state():
    (_box_auto_state,) = _load_daemon_fns("_box_auto_state")
    now_t = 50000.0

    # (a) 20 bo usb, chưa mở -> mode usb, need 20, ready False
    seen20 = {f"DEV{i:02d}ABCDEF": {"state": "device", "via": "usb"} for i in range(1, 21)}
    devs20 = {f"id{i}": {"id": f"id{i}", "serial": f"DEV{i:02d}ABCDEF", "label": f"S10 #{i:02d}"} for i in range(1, 21)}
    st_a = _box_auto_state(seen20, devs20, {}, {}, set(), set(), now_t)
    assert st_a["mode"] == "usb", st_a
    assert st_a["usb_n"] == 20 and st_a["lan_n"] == 0, st_a
    assert st_a["want_n"] == 20 and st_a["armed_n"] == 0, st_a
    assert len(st_a["need"]) == 20, st_a
    assert st_a["ready_to_switch"] is False, st_a
    assert st_a["ver"] in ("17/12r9", "17/12r11") and st_a["t"] == now_t, st_a

    # (b) cả 20 có tt ok mới -> ready True
    tt_all_ok = {sr: {"t": now_t - 120, "ok": True} for sr in seen20}
    st_b = _box_auto_state(seen20, devs20, {}, tt_all_ok, set(), set(), now_t)
    assert st_b["mode"] == "usb" and st_b["ready_to_switch"] is True, st_b
    assert st_b["armed_n"] == 20 and st_b["want_n"] == 20 and st_b["need"] == [], st_b

    # (c) tt ok nhưng quá 1800s -> vẫn need
    tt_stale = dict(tt_all_ok)
    tt_stale["DEV01ABCDEF"] = {"t": now_t - 1801, "ok": True}
    st_c = _box_auto_state(seen20, devs20, {}, tt_stale, set(), set(), now_t)
    assert st_c["ready_to_switch"] is False, st_c
    assert st_c["armed_n"] == 19 and st_c["need"] == ["S10 #01"], st_c

    # (d) bo thuê không có trong lan_known không tính vào want_n
    rented = {"DEV01ABCDEF", "DEV02ABCDEF"}
    lan_known = {"DEV02ABCDEF"}  # DEV01 là máy thuê cắm USB trực tiếp -> bỏ qua; DEV02 từng chạy LAN -> vẫn tính
    st_d = _box_auto_state(seen20, devs20, {}, {}, rented, lan_known, now_t)
    assert st_d["usb_n"] == 20, st_d
    assert st_d["want_n"] == 19, f"Bo thuê chưa từng LAN không được tính vào want_n: {st_d}"
    assert "S10 #01" not in st_d["need"] and "S10 #02" in st_d["need"], st_d

    # (e) toàn lan + box_by_sr có 2 khe missing -> mode lan, missing đúng slot, sắp xếp
    seen_lan = {
        "DEV01ABCDEF": {"state": "device", "via": "lan"},
        "DEV02ABCDEF": {"state": "device", "via": "lan"},
    }
    box_by_sr = {
        "DEV01ABCDEF": {"box": "box1", "slot": 1, "slot_state": "ok"},
        "DEV02ABCDEF": {"box": "box1", "slot": 2, "slot_state": "ok"},
        "DEV14ABCDEF": {"box": "box1", "slot": 14, "slot_state": "missing"},
        "DEV03ABCDEF": {"box": "box1", "slot": 3, "slot_state": "missing"},
    }
    st_e = _box_auto_state(seen_lan, devs20, box_by_sr, {}, set(), set(), now_t)
    assert st_e["mode"] == "lan" and st_e["lan_n"] == 2 and st_e["usb_n"] == 0, st_e
    assert st_e["missing"] == [
        {"slot": 3, "label": "S10 #03"},
        {"slot": 14, "label": "S10 #14"},
    ], f"missing phải sắp theo slot và lấy đúng label: {st_e['missing']!r}"

    # (f) không có gì -> mode none
    st_f = _box_auto_state({}, {}, {}, {}, set(), set(), now_t)
    assert st_f["mode"] == "none" and st_f["usb_n"] == 0 and st_f["lan_n"] == 0, st_f
    assert st_f["ready_to_switch"] is False and st_f["missing"] == [], st_f


# ---------------------------------------------------------------- T4
def test_t4_static_checks_and_cb_gen():
    # real_daemon.py: lọc _is_lan_addr trước POST real_seen & trong real_auto_tick & cap=_box_arm_cap(seen)
    tick_m = re.search(r"def real_tick\(\):[\s\S]+?\ndef real_mute_boot", DAEMON_SRC)
    assert tick_m, "Không tìm thấy hàm real_tick()"
    tick_src = tick_m.group(0)
    idx_filter = tick_src.find("if not _is_lan_addr(sr)")
    idx_post = tick_src.find('sb("POST", "real_seen?on_conflict=node,serial"')
    assert idx_filter != -1 and idx_post != -1 and idx_filter < idx_post, \
        "real_tick() phải lọc _is_lan_addr(sr) trước POST real_seen"
    assert "cap=_box_arm_cap(seen)" in tick_src, "real_tick() phải truyền cap=_box_arm_cap(seen)"
    assert "real-box-auto.json" in tick_src, "real_tick() phải ghi real-box-auto.json"

    auto_m = re.search(r"def real_auto_tick\(seen, devs\):[\s\S]+?# b\) máy trong kho", DAEMON_SRC)
    assert auto_m and "_is_lan_addr(sr)" in auto_m.group(0), \
        "real_auto_tick() mục a) tự thêm kho phải bỏ qua _is_lan_addr(sr)"

    # real_api.py
    assert '"real-box-auto"' in API_SRC, "real_api.py thiếu endpoint real-box-auto"
    assert '"phantom"' in API_SRC, "real_api.py thiếu khóa phantom trong real-box-check"

    # cb-gen >= 2026121709
    assert _gen_of(DAEMON_SRC) >= 2026121709, f"real_daemon.py cb-gen sai: {_gen_of(DAEMON_SRC)}"
    assert _gen_of(API_SRC) >= 2026121709, f"real_api.py cb-gen sai: {_gen_of(API_SRC)}"
    assert _gen_of(SUA_SRC) >= 2026121709, f"sua-may-that.py cb-gen sai: {_gen_of(SUA_SRC)}"

    # sua-may-that.py VER & MUST & FILES marks
    sua = _load_sua()
    assert sua.VER in ("17/12r9", "17/12r11", "17/12r12", "17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), f"sua-may-that.py VER sai: {sua.VER!r}"
    assert "def _box_auto_state(" in sua.MUST.get("cloudphoned.py", ()), "MUST['cloudphoned.py'] thiếu def _box_auto_state("
    assert "real-box-auto" in sua.MUST.get("cpapi.py", ()), "MUST['cpapi.py'] thiếu real-box-auto"
    miss = []
    for gp, local, mark, _svc in sua.FILES:
        data = open(os.path.join(ROOT, gp), "rb").read()
        if mark.encode("utf-8") not in data:
            miss.append(f"mark:{local}")
        for m in sua.MUST.get(local, ()):
            if m.encode("utf-8") not in data:
                miss.append(f"must:{local}:{m}")
    assert not miss, f"FILES mark / MUST không khớp: {miss}"

    # blueroblox-site/index.html
    for needle in (
        'data-rlsub="guide"',
        'data-rlsub="box"',
        'data-rlsub="cfg"',
        "Tự kiểm số máy",
        "admin/real-box-auto",
        "web-3.60 · 17/12r9",
    ):
        assert needle in INDEX_SRC, f"index.html thiếu: {needle}"

    # admin_real_device_delete trong khối dòng ảo
    ph_m = re.search(r'rl-phantom-del[\s\S]{0,900}admin_real_device_delete', INDEX_SRC)
    assert ph_m, "index.html thiếu admin_real_device_delete trong khối dòng ảo rl-phantom-del"

    # regex chặn IP ở handler thêm (if (ad))
    ad_m = re.search(r'if \(ad\)\s*\{[\s\S]{0,600}\\d\{1,3\}\(\\\.\\d\{1,3\}\)\{3\}:\\d\{1,5\}', INDEX_SRC)
    assert ad_m, "index.html thiếu regex chặn IP:port trong handler thêm (if (ad))"


def test_r9b_khe_offline_khong_bao_du():
    # 17/12r9b: bảng Kiểm box — máy mất kết nối mà real_devices.info còn slot_state "ok" cũ phải báo thiếu, không "✅ Đủ"
    assert '(rec.state && rec.state !== "ok" ? rec.state : "missing")' in INDEX_SRC, "Kiểm box vẫn coi khe offline (info cũ 'ok') là ✅ đủ"
    assert '(rec.state || "offline")) : "missing"' not in INDEX_SRC, "còn nhánh cũ trả rec.state='ok' cho máy offline"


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
    print(f"\nTổng kết 17/12r9: {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
