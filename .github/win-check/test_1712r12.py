# -*- coding: utf-8 -*-
"""17/12r12 — #234 sửa chữ hướng dẫn nút trên Box P30 (chỉ có 1 nút nguồn):
  (a) real_daemon.py, real_api.py, index.html không còn "KHÔNG bấm nút nguồn", "bấm nhầm nút nguồn", "nút nguồn/OTG".
  (b) real_daemon.py có "bấm ĐÚP thật nhanh nút nguồn" trong 3 tin (✅, mất cả box, khe thiếu).
  (c) _box_text_fix (nạp bằng ast) đổi "bấm ĐÚP nút nguồn/OTG" → chuỗi chứa "bấm ĐÚP thật nhanh" và "KHÔNG giữ lâu".
  (d) index.html: rlGuideHtml chứa "Bấm ĐÚP thật nhanh nút nguồn" và "Bấm 1 lần hoặc giữ lâu nút nguồn".
  (e) VER sua-may-that == "17/12r12", cb-gen 3 file == 2026121712.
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
    spec = importlib.util.spec_from_file_location("sua_may_that_r12", SUA_P)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- (a)
def test_a_no_forbidden_button_phrases():
    forbidden = ("KHÔNG bấm nút nguồn", "bấm nhầm nút nguồn", "nút nguồn/OTG")
    files = (
        ("realphone/real_daemon.py", DAEMON_SRC),
        ("realphone/real_api.py", API_SRC),
        ("blueroblox-site/index.html", INDEX_SRC),
    )
    for fname, src in files:
        for bad in forbidden:
            assert bad not in src, f"{fname} vẫn còn chuỗi cấm {bad!r}"


# ---------------------------------------------------------------- (b)
def test_b_daemon_three_notify_messages():
    tree = ast.parse(DAEMON_SRC, DAEMON_P)
    fn_node = next(
        (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_box_auto_report"),
        None,
    )
    assert fn_node is not None, "Không tìm thấy hàm _box_auto_report trong real_daemon.py"

    msgs = []
    for node in ast.walk(fn_node):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "notify" and node.args:
            arg = node.args[0]
            if isinstance(arg, ast.JoinedStr):
                txt = "".join(
                    v.value for v in arg.values if isinstance(v, ast.Constant) and isinstance(v.value, str)
                )
            elif isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                txt = arg.value
            else:
                txt = ast.get_source_segment(DAEMON_SRC, arg) or ""
            msgs.append(txt)

    ready_msgs = [m for m in msgs if "đã mở LAN xong" in m]
    lost_msgs = [m for m in msgs if "mất cùng lúc" in m]
    miss_msgs = [m for m in msgs if "không thấy trên LAN" in m]

    assert ready_msgs, f"Không tìm thấy tin ✅ (đã mở LAN xong) trong _box_auto_report: {msgs!r}"
    assert lost_msgs, f"Không tìm thấy tin mất cả box (mất cùng lúc) trong _box_auto_report: {msgs!r}"
    assert miss_msgs, f"Không tìm thấy tin khe thiếu (không thấy trên LAN) trong _box_auto_report: {msgs!r}"

    for label, group in (("tin ✅", ready_msgs), ("tin mất cả box", lost_msgs), ("tin khe thiếu", miss_msgs)):
        assert any("bấm ĐÚP thật nhanh nút nguồn" in m for m in group), (
            f"{label} thiếu 'bấm ĐÚP thật nhanh nút nguồn': {group!r}"
        )


# ---------------------------------------------------------------- (c)
def test_c_box_text_fix_output():
    (_box_text_fix,) = _load_fns(API_SRC, API_P, "_box_text_fix")
    out = _box_text_fix("bấm ĐÚP nút nguồn/OTG")
    assert "nút nguồn/OTG" not in out, f"_box_text_fix chưa thay chuỗi cũ: {out!r}"
    assert "bấm ĐÚP thật nhanh" in out, f"_box_text_fix thiếu 'bấm ĐÚP thật nhanh': {out!r}"
    assert "KHÔNG giữ lâu" in out, f"_box_text_fix thiếu 'KHÔNG giữ lâu': {out!r}"

    # Kiểm đệ quy trên dict/list/tuple vẫn nguyên vẹn
    nested = _box_text_fix({"a": ["bấm ĐÚP nút nguồn/OTG"], "b": ("nút nguồn/OTG", 1)})
    assert "bấm ĐÚP thật nhanh" in nested["a"][0] and "KHÔNG giữ lâu" in nested["a"][0]
    assert "bấm ĐÚP thật nhanh" in nested["b"][0] and nested["b"][1] == 1


# ---------------------------------------------------------------- (d)
def test_d_index_guide_html():
    m_gd = re.search(r"function\s+rlGuideHtml\s*\(\)\s*\{[\s\S]+?\n  \}", INDEX_SRC)
    assert m_gd, "Không tìm thấy function rlGuideHtml() trong blueroblox-site/index.html"
    gd = m_gd.group(0)
    assert "Bấm ĐÚP thật nhanh nút nguồn" in gd, "rlGuideHtml thiếu 'Bấm ĐÚP thật nhanh nút nguồn'"
    assert "Bấm 1 lần hoặc giữ lâu nút nguồn" in gd, (
        "rlGuideHtml thiếu cảnh báo 'Bấm 1 lần hoặc giữ lâu nút nguồn'"
    )


# ---------------------------------------------------------------- (e)
def test_e_versions_and_cb_gen():
    sua = _load_sua()
    assert sua.VER in ("17/12r12", "17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), f"sua-may-that.py VER phải là '17/12r12'..'17/12r16', got {sua.VER!r}"
    assert _gen_of(DAEMON_SRC) >= 2026121712, f"real_daemon.py cb-gen phải >= 2026121712, got {_gen_of(DAEMON_SRC)}"
    assert _gen_of(API_SRC) >= 2026121712, f"real_api.py cb-gen phải >= 2026121712, got {_gen_of(API_SRC)}"
    assert _gen_of(SUA_SRC) >= 2026121712, f"sua-may-that.py cb-gen phải >= 2026121712, got {_gen_of(SUA_SRC)}"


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
    print(f"\nTổng kết 17/12r12: {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
