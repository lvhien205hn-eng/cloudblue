# -*- coding: utf-8 -*-
"""17/12r11 — Box P30 máy thật: mở LAN nhanh 2s (_box_fast_loop) + báo ✅ tức thì + báo mất cả box + sửa chữ nút nguồn/OTG + admin không hiện ✅ cũ (#220 #230 #232 #233):
  T1. _box_fast_usb_list(out): lọc đúng USB; bỏ ip:port, emulator, 127.0.0.1, localhost, [::1]; giữ unauthorized/offline.
  T2. _box_arm_order + _tcpip_arm_pick: máy đang thuê (rented + lan_known) đứng đầu thứ tự pick; máy thuê chưa từng LAN vẫn bỏ qua.
  T3. _box_lost_all(prev, cur, total_slots): lan 15 → none + 20 thiếu = True; lan 15 → lan + 3 thiếu = False; prev usb → False.
  T4. _box_auto_state: ver == "17/12r11", fast == True; hành vi r9 giữ nguyên.
  T5. real_api._box_text_fix đệ quy: không còn "nút nguồn/OTG"; có "bấm ĐÚP thật nhanh".
  T6. Nguồn real_daemon.py: có _box_fast_loop, _real["kick"], _real["box_lock"], chỉ khởi động khi REAL_LAN, không gọi real_list(fresh=True) trong _box_fast_loop.
  T7. sua-may-that.py: VER thuộc ("17/12r11", "17/12r12"); MUST có 2 dấu mới; cb-gen 3 file >= 2026121711; toàn bộ FILES mark & MUST khớp.
  T8. blueroblox-site/index.html: có case r.mode === "none", (thường 10–20 giây), dùng RL_AUTO.byNode[bx.node] trong boxHtml, không còn "nút nguồn/OTG".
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


def _load_fns(src, path, *names):
    ns = {"re": re}
    tree = ast.parse(src, path)
    wanted = set(names)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            exec(compile(ast.Module(body=[node], type_ignores=[]), path, "exec"), ns)
    missing = [n for n in names if n not in ns]
    assert not missing, f"{os.path.basename(path)} thiếu hàm: {missing}"
    return [ns[n] for n in names]


def _load_sua():
    spec = importlib.util.spec_from_file_location("sua_may_that_r11", SUA_P)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- T1
def test_t1_box_fast_usb_list():
    (_is_lan_addr, _box_fast_usb_list) = _load_fns(DAEMON_SRC, DAEMON_P, "_is_lan_addr", "_box_fast_usb_list")
    sample = "\n".join([
        "* daemon not running; starting now at tcp:5037",
        "* daemon started successfully",
        "List of devices attached",
        "SERIALA01              device product:box model:SM_G970N transport_id:1",
        "SERIALA02              unauthorized usb:1-2 transport_id:2",
        "SERIALA03              offline usb:1-3 transport_id:3",
        "192.0.2.10:5555        device product:box model:SM_G970N transport_id:4",
        "198.51.100.20:5555     offline transport_id:5",
        "emulator-5554          device product:sdk model:emu transport_id:6",
        "127.0.0.1:5555         device transport_id:7",
        "localhost:16384        device transport_id:8",
        "[::1]:5555             device transport_id:9",
        "",
    ])
    got = _box_fast_usb_list(sample)
    assert got == {
        "SERIALA01": "device",
        "SERIALA02": "unauthorized",
        "SERIALA03": "offline",
    }, f"_box_fast_usb_list sai: {got!r}"
    assert _box_fast_usb_list("") == {}
    assert _box_fast_usb_list(None) == {}


# ---------------------------------------------------------------- T2
def test_t2_box_arm_priority_rented():
    (_box_arm_order, _tcpip_arm_pick) = _load_fns(DAEMON_SRC, DAEMON_P, "_box_arm_order", "_tcpip_arm_pick")
    now_t = 60000.0
    seen = {
        "SERIALA01": {"state": "device", "via": "usb", "target": "SERIALA01"},
        "SERIALA02": {"state": "device", "via": "usb", "target": "SERIALA02"},
        "SERIALA03": {"state": "device", "via": "usb", "target": "SERIALA03"},
        "SERIALA04": {"state": "device", "via": "usb", "target": "SERIALA04"},
        "SERIALA05": {"state": "device", "via": "usb", "target": "SERIALA05"},
    }
    rented = {"SERIALA04", "SERIALA05"}
    # SERIALA04 từng chạy LAN (lan_known) -> phải đứng đầu; SERIALA05 thuê cắm USB trực tiếp -> bỏ qua
    lan_known = {"SERIALA04"}
    ordered = _box_arm_order(seen, rented)
    assert list(ordered.keys())[:2] == ["SERIALA04", "SERIALA05"], f"Thứ tự ưu tiên sai: {list(ordered.keys())!r}"

    picks = _tcpip_arm_pick(ordered, rented, lambda _sr: False, {}, now_t, cap=2, lan_known=lan_known)
    assert picks == ["SERIALA04", "SERIALA01"], f"Máy thuê có lan_known phải được chọn đầu tiên: {picks!r}"

    # Gọi lại không có máy thuê -> giữ nguyên thứ tự gốc
    picks_plain = _tcpip_arm_pick(_box_arm_order(seen, set()), set(), lambda _sr: False, {}, now_t, cap=2)
    assert picks_plain == ["SERIALA01", "SERIALA02"], picks_plain


# ---------------------------------------------------------------- T3
def test_t3_box_lost_all():
    (_box_lost_all,) = _load_fns(DAEMON_SRC, DAEMON_P, "_box_lost_all")
    miss20 = [{"slot": i, "label": f"S10 #{i:02d}"} for i in range(1, 21)]
    miss3 = [{"slot": i, "label": f"S10 #{i:02d}"} for i in range(1, 4)]

    # lan 15 -> none + 20 thiếu = True
    assert _box_lost_all({"mode": "lan", "lan_n": 15}, {"mode": "none", "missing": miss20}, 20) is True
    # mixed 8 -> none + 16 thiếu (80% của 20) = True
    assert _box_lost_all({"mode": "mixed", "lan_n": 8}, {"mode": "none", "missing": miss20[:16]}, 20) is True
    # lan 15 -> lan + 3 thiếu = False
    assert _box_lost_all({"mode": "lan", "lan_n": 15}, {"mode": "lan", "missing": miss3}, 20) is False
    # prev usb -> False
    assert _box_lost_all({"mode": "usb", "lan_n": 0}, {"mode": "none", "missing": miss20}, 20) is False
    assert _box_lost_all({"mode": "usb", "lan_n": 15}, {"mode": "none", "missing": miss20}, 20) is False
    # prev lan < 5 -> False
    assert _box_lost_all({"mode": "lan", "lan_n": 4}, {"mode": "none", "missing": miss20}, 20) is False
    # cur mode == "usb" -> False (đang chủ động chuyển sang USB)
    assert _box_lost_all({"mode": "lan", "lan_n": 15}, {"mode": "usb", "missing": miss20}, 20) is False
    # prev None -> False
    assert _box_lost_all(None, {"mode": "none", "missing": miss20}, 20) is False


# ---------------------------------------------------------------- T4
def test_t4_box_auto_state_r11():
    (_box_auto_state,) = _load_fns(DAEMON_SRC, DAEMON_P, "_box_auto_state")
    now_t = 70000.0
    seen20 = {f"SERIALA{i:02d}": {"state": "device", "via": "usb"} for i in range(1, 21)}
    devs20 = {f"id{i}": {"id": f"id{i}", "serial": f"SERIALA{i:02d}", "label": f"S10 #{i:02d}"} for i in range(1, 21)}

    st_a = _box_auto_state(seen20, devs20, {}, {}, set(), set(), now_t)
    assert st_a["ver"] == "17/12r11", f"ver phải là 17/12r11: {st_a!r}"
    assert st_a["fast"] is True, f"fast phải là True: {st_a!r}"
    assert st_a["mode"] == "usb" and st_a["usb_n"] == 20 and st_a["ready_to_switch"] is False, st_a

    tt_ok = {sr: {"t": now_t - 10, "ok": True} for sr in seen20}
    st_b = _box_auto_state(seen20, devs20, {}, tt_ok, set(), set(), now_t)
    assert st_b["ready_to_switch"] is True and st_b["armed_n"] == 20 and st_b["want_n"] == 20, st_b

    box_by_sr = {f"SERIALA{i:02d}": {"box": "box1", "slot": i, "slot_state": "missing"} for i in range(1, 21)}
    st_none = _box_auto_state({}, devs20, box_by_sr, {}, set(), set(), now_t)
    assert st_none["mode"] == "none" and len(st_none["missing"]) == 20 and st_none["ver"] == "17/12r11", st_none


# ---------------------------------------------------------------- T5
def test_t5_box_text_fix_recursive():
    (_box_text_fix,) = _load_fns(API_SRC, API_P, "_box_text_fix")
    sample = {
        "ok": True,
        "count": 20,
        "none_val": None,
        "action": "Bấm đúp nút nguồn/OTG để chuyển sang USB",
        "summary": "Thiếu 20 khe — bấm nút nguồn/OTG",
        "by_serial": {
            "SERIALA01": {"slot": 1, "fix": "Cắm cáp rồi bấm nút nguồn/OTG"},
        },
        "items": [
            {"slot": 1, "fix": "Dùng nút nguồn/OTG trên mặt box", "battery": 95},
        ],
        "boxes": [
            {
                "id": "box1",
                "summary": "Box 1: bấm nút nguồn/OTG",
                "items": [
                    {"slot": 2, "fix": "Bấm nút nguồn/OTG → chờ ✅"},
                ],
            }
        ],
    }
    fixed = _box_text_fix(sample)
    flat = repr(fixed)
    assert "nút nguồn/OTG" not in flat, f"Vẫn còn 'nút nguồn/OTG' sau _box_text_fix: {flat}"
    assert "bấm ĐÚP thật nhanh" in fixed["action"], fixed["action"]
    assert "bấm ĐÚP thật nhanh" in fixed["summary"], fixed["summary"]
    assert "bấm ĐÚP thật nhanh" in fixed["by_serial"]["SERIALA01"]["fix"], fixed["by_serial"]
    assert "bấm ĐÚP thật nhanh" in fixed["items"][0]["fix"], fixed["items"]
    assert "bấm ĐÚP thật nhanh" in fixed["boxes"][0]["items"][0]["fix"], fixed["boxes"]
    assert fixed["count"] == 20 and fixed["ok"] is True and fixed["none_val"] is None
    assert fixed["items"][0]["battery"] == 95
    assert _box_text_fix("không liên quan") == "không liên quan"
    assert '"real-box-check"' in API_SRC and "_box_text_fix(res_bx)" in API_SRC


# ---------------------------------------------------------------- T6
def test_t6_daemon_fast_loop_and_kick():
    assert "def _box_fast_loop(" in DAEMON_SRC, "real_daemon.py thiếu def _box_fast_loop("
    assert "def _box_arm_now(" in DAEMON_SRC, "real_daemon.py thiếu def _box_arm_now("
    assert "def _box_auto_report(" in DAEMON_SRC, "real_daemon.py thiếu def _box_auto_report("
    assert '"box_lock": threading.Lock()' in DAEMON_SRC, "real_daemon.py thiếu _real['box_lock']"
    assert '"kick": threading.Event()' in DAEMON_SRC, "real_daemon.py thiếu _real['kick']"

    # _real_loop dùng _real["kick"].wait(30)
    m_rl = re.search(r"def _real_loop\(\):[\s\S]+?\ndef _box_fast_loop", DAEMON_SRC)
    assert m_rl, "Không tìm thấy def _real_loop() trước _box_fast_loop"
    assert '_real["kick"].wait(30)' in m_rl.group(0) and '_real["kick"].clear()' in m_rl.group(0), \
        "_real_loop phải dùng _real['kick'].wait(30) và clear()"

    # _box_fast_loop không được gọi real_list(fresh=True)
    m_fl = re.search(r"def _box_fast_loop\(\):[\s\S]+?\ndef real_prepare", DAEMON_SRC)
    assert m_fl, "Không tìm thấy thân hàm _box_fast_loop()"
    fl_src = m_fl.group(0)
    assert "real_list(fresh=True)" not in fl_src, "_box_fast_loop tuyệt đối không được gọi real_list(fresh=True)"
    assert "_box_fast_usb_list(" in fl_src and "_box_arm_now(" in fl_src and "_box_auto_report(" in fl_src
    assert '_real["kick"].set()' in fl_src, "_box_fast_loop phải gọi _real['kick'].set() khi USB tụt về 0"

    # Khởi động luồng _box_fast_loop ngay sau _real_loop và chỉ khi REAL_LAN bật
    m_start = re.search(
        r"threading\.Thread\(target=_real_loop,\s*daemon=True\)\.start\(\)[^\n]*\n\s*if\s+REAL_LAN:\s*\n\s*threading\.Thread\(target=_box_fast_loop,\s*daemon=True\)\.start\(\)",
        DAEMON_SRC,
    )
    assert m_start, "_box_fast_loop phải khởi động ngay sau _real_loop và chỉ khi REAL_LAN bật"

    # Các câu báo mới trong _box_auto_report
    assert "Box đã sang chế độ USB" in DAEMON_SRC and "(khoảng 10–20 giây)" in DAEMON_SRC
    assert "bấm ĐÚP thật nhanh" in DAEMON_SRC
    assert 'real_said("boxlost", every=1800)' in DAEMON_SRC


# ---------------------------------------------------------------- T7
def test_t7_sua_may_that_ver_must_cbgen():
    assert _gen_of(DAEMON_SRC) >= 2026121711, f"real_daemon.py cb-gen sai: {_gen_of(DAEMON_SRC)}"
    assert _gen_of(API_SRC) >= 2026121711, f"real_api.py cb-gen sai: {_gen_of(API_SRC)}"
    assert _gen_of(SUA_SRC) >= 2026121711, f"sua-may-that.py cb-gen sai: {_gen_of(SUA_SRC)}"

    sua = _load_sua()
    assert sua.VER in ("17/12r11", "17/12r12", "17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), f"sua-may-that.py VER sai: {sua.VER!r}"
    assert "def _box_fast_loop(" in sua.MUST.get("cloudphoned.py", ()), "MUST['cloudphoned.py'] thiếu def _box_fast_loop("
    assert "def _box_text_fix(" in sua.MUST.get("cpapi.py", ()), "MUST['cpapi.py'] thiếu def _box_text_fix("

    miss = []
    for gp, local, mark, _svc in sua.FILES:
        data = open(os.path.join(ROOT, gp), "rb").read()
        if mark.encode("utf-8") not in data:
            miss.append(f"mark:{local}")
        for m in sua.MUST.get(local, ()):
            if m.encode("utf-8") not in data:
                miss.append(f"must:{local}:{m}")
    assert not miss, f"FILES mark / MUST không khớp: {miss}"


# ---------------------------------------------------------------- T8
def test_t8_index_html_none_banner_and_live_box():
    assert "nút nguồn/OTG" not in INDEX_SRC, "index.html không được còn chữ 'nút nguồn/OTG'"

    # D1: rlAutoBannerDraw có case r.mode === "none" và (thường 10–20 giây) và giữ 17/12r9
    m_ban = re.search(r"function\s+rlAutoBannerDraw\s*\(\)\s*\{[\s\S]+?\n  \}", INDEX_SRC)
    assert m_ban, "Không tìm thấy function rlAutoBannerDraw()"
    ban = m_ban.group(0)
    assert 'r.mode === "none"' in ban, 'rlAutoBannerDraw thiếu case r.mode === "none"'
    assert "Máy chủ không thấy bo nào" in ban, "Case mode=none thiếu thông báo mất cả box"
    assert "(thường 10–20 giây)" in ban, "Case USB thiếu '(thường 10–20 giây)'"
    assert "chưa có bản 17/12r9" in ban, "Phải giữ chữ 'chưa có bản 17/12r9'"
    assert "data-noi18n" in ban, "Banner mới phải có data-noi18n"

    # D2: boxHtml dùng dữ liệu sống RL_AUTO.byNode[bx.node]
    m_box = re.search(r"const\s+boxHtml\s*=\s*boxes\.map\([\s\S]+?\}\)\.join\(\"\"\);", INDEX_SRC)
    assert m_box, "Không tìm thấy khối boxHtml trong index.html"
    bh = m_box.group(0)
    assert "RL_AUTO.byNode[bx.node]" in bh, "boxHtml phải đọc RL_AUTO.byNode[bx.node]"
    assert "!(N(live.age) > 120)" in bh, "boxHtml chỉ dùng live khi !(N(live.age) > 120)"
    assert 'live.mode === "none"' in bh, 'boxHtml phải đánh dấu missing khi live.mode === "none"'
    assert "theo máy chủ ${N(live.age)}s trước" in bh, "boxHtml thiếu ghi chú 'theo máy chủ ${N(live.age)}s trước'"
    assert "data-noi18n" in bh, "Chữ mới trong boxHtml phải đặt data-noi18n"


def test_t9_review_session_reset_and_lost_gate():
    """Review 17/12r11: mỗi lượt box sang USB phải xoá bản ghi 'đã mở' cũ (bo khởi động lại → 5555 đóng mà tt còn ok < 30 phút),
    luồng nhanh chỉ đếm bo trong box, và không báo 'mất cả box' khi vừa thấy box sang USB (bấm OTG có chủ đích)."""
    m_fl = re.search(r"def _box_fast_loop\(\):[\s\S]+?\ndef real_prepare", DAEMON_SRC)
    assert m_fl, "Không tìm thấy thân hàm _box_fast_loop()"
    fl = m_fl.group(0)
    assert "sess" in fl and "_tt.pop(sr, None)" in fl, "_box_fast_loop phải xoá tcpip_t cũ của bo mới thấy trong lượt USB"
    assert "sess.clear()" in fl, "_box_fast_loop phải xoá danh sách lượt khi box về LAN"
    assert "zero_n >= 2" in fl, "Chỉ tính về LAN sau 2 lượt liền không thấy USB (adbd khởi động lại 1–2 s)"
    assert "(sr in box_by_sr) if box_by_sr else (sr in dev_srs)" in fl, "Luồng nhanh chỉ đếm bo trong box"
    assert '_real["usb_seen_t"] = time.time()' in fl, "Luồng nhanh phải ghi lần cuối thấy USB"
    m_rep = re.search(r"def _box_auto_report\([\s\S]+?\ndef _real_loop", DAEMON_SRC)
    assert m_rep, "Không tìm thấy _box_auto_report"
    assert 'usb_seen_t' in m_rep.group(0) and "> 20" in m_rep.group(0), "Báo mất cả box phải bỏ qua khi vừa thấy USB < 20 s"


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
    print(f"\nTổng kết 17/12r11: {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
