# -*- coding: utf-8 -*-
"""26/12 · #79 — Logo Tết cho app PC (pc-client/bluepc.py) đi theo công tắc Tết trên web, ưu tiên hơn Noel.
   Chạy không cần tkinter hay kết nối mạng.
   Chạy:  python .github/app-check/test_tet_logo_pc.py [thư mục gốc repo]"""
import ast
import datetime
import os
import re
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BLUEPC = os.path.join(ROOT, "pc-client", "bluepc.py")
WF_PC = os.path.join(ROOT, ".github", "workflows", "pc-client.yml")
WF_CHK = os.path.join(ROOT, ".github", "workflows", "app-check.yml")
ICON_TET = os.path.join(ROOT, "pc-client", "icon_tet.png")

PASSED = 0
FAILED = 0


def check(name, cond, detail=""):
    """Ghi nhận và in kết quả 1 ca kiểm."""
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"  ✔ {name}")
    else:
        FAILED += 1
        suffix = f" → {str(detail)[:300]}" if detail else ""
        print(f"  ✘ {name}{suffix}")


def rd(path):
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


src = rd(BLUEPC)
tree = ast.parse(src, filename=BLUEPC) if src else None
funcs = {}
if tree is not None:
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in ("noel_logo_on", "app_icon_path", "noel_fetch"):
            seg = ast.get_source_segment(src, node)
            if seg:
                funcs[node.name] = seg

print("1. Trích hàm noel_logo_on và app_icon_path từ bluepc.py bằng ast")
check("tìm thấy định nghĩa hàm noel_logo_on trong bluepc.py", "noel_logo_on" in funcs)
check("tìm thấy định nghĩa hàm app_icon_path trong bluepc.py", "app_icon_path" in funcs)

with tempfile.TemporaryDirectory() as tmpdir:
    ns = {
        "re": re,
        "datetime": datetime,
        "os": os,
        "sys": sys,
        "HERE": tmpdir,
        "NOEL_ICON": {"on": False, "tet": False, "t": 0.0},
    }
    if "noel_logo_on" in funcs:
        exec(compile(funcs["noel_logo_on"], BLUEPC, "exec"), ns)
    if "app_icon_path" in funcs:
        exec(compile(funcs["app_icon_path"], BLUEPC, "exec"), ns)

    noel_logo_on = ns.get("noel_logo_on")
    app_icon_path = ns.get("app_icon_path")

    # 2. Kiểm logic noel_logo_on (dùng chung cho Noel và Tết)
    print("2. Logic noel_logo_on (tắt / bật / logo=false / until quá hạn / sai định dạng / hôm nay giờ VN)")
    vn_tz = datetime.timezone(datetime.timedelta(hours=7))
    vn_today = datetime.datetime.now(vn_tz).date()
    today_str = vn_today.strftime("%Y-%m-%d")
    yesterday_str = (vn_today - datetime.timedelta(days=1)).strftime("%Y-%m-%d")

    check("tắt (on='false') → False", callable(noel_logo_on) and noel_logo_on({"on": "false"}) is False)
    check("tắt (dict rỗng / None) → False", callable(noel_logo_on) and noel_logo_on({}) is False and noel_logo_on(None) is False)
    check("bật (on='true', không until, không logo) → True", callable(noel_logo_on) and noel_logo_on({"on": "true"}) is True)
    check("bật nhưng logo='false' → False", callable(noel_logo_on) and noel_logo_on({"on": "true", "logo": "false"}) is False)
    check("until đã qua (2020-01-01 và hôm qua giờ VN) → False",
          callable(noel_logo_on)
          and noel_logo_on({"on": "true", "until": "2020-01-01"}) is False
          and noel_logo_on({"on": "true", "until": yesterday_str}) is False)
    check("until sai định dạng ('2026/12/31', '2026-02-30', 'abc') → False",
          callable(noel_logo_on)
          and noel_logo_on({"on": "true", "until": "2026/12/31"}) is False
          and noel_logo_on({"on": "true", "until": "2026-02-30"}) is False
          and noel_logo_on({"on": "true", "until": "abc"}) is False)
    check(f"until hôm nay theo giờ VN ({today_str}) → True (vẫn bật)",
          callable(noel_logo_on) and noel_logo_on({"on": "true", "until": today_str}) is True)

    # 3. Kiểm app_icon_path (Tết ưu tiên hơn Noel, rơi về file có sẵn)
    print("3. Ưu tiên chọn tệp logo trong app_icon_path")
    p_base = os.path.join(tmpdir, "icon.png")
    p_noel = os.path.join(tmpdir, "icon_noel.png")
    p_tet = os.path.join(tmpdir, "icon_tet.png")
    for p in (p_base, p_noel, p_tet):
        with open(p, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n")

    ns["NOEL_ICON"] = {"on": True, "tet": True, "t": 0.0}
    check("tet=True + noel=True (đủ tệp) → icon_tet.png", callable(app_icon_path) and app_icon_path() == p_tet)

    ns["NOEL_ICON"] = {"on": True, "tet": False, "t": 0.0}
    check("chỉ noel=True → icon_noel.png", callable(app_icon_path) and app_icon_path() == p_noel)

    ns["NOEL_ICON"] = {"on": False, "tet": False, "t": 0.0}
    check("tet=False + noel=False → icon.png", callable(app_icon_path) and app_icon_path() == p_base)

    os.remove(p_tet)
    ns["NOEL_ICON"] = {"on": True, "tet": True, "t": 0.0}
    check("tet=True + noel=True nhưng thiếu icon_tet.png → rơi về icon_noel.png",
          callable(app_icon_path) and app_icon_path() == p_noel)

    ns["NOEL_ICON"] = {"on": False, "tet": True, "t": 0.0}
    check("tet=True + noel=False và thiếu icon_tet.png → rơi về icon.png",
          callable(app_icon_path) and app_icon_path() == p_base)

# 4. Kiểm tĩnh bluepc.py, pc-client.yml, app-check.yml và icon_tet.png
print("4. Kiểm tĩnh select trong bluepc.py và cấu hình đóng gói / CI")
fetch_src = funcs.get("noel_fetch", "")
for tok in ("tet_on", "tet_until", "tet_logo"):
    check(f'noel_fetch trong bluepc.py có chuỗi "{tok}"', tok in fetch_src)

wf_pc = rd(WF_PC)
check("pc-client.yml có đóng gói icon_tet.png", "icon_tet.png" in wf_pc)
check("pc-client/icon_tet.png tồn tại", os.path.isfile(ICON_TET))

wf_chk = rd(WF_CHK)
check(
    "app-check.yml có dòng chạy test_tet_logo_pc.py",
    re.search(r"(?m)^\s*python\s+\.\.\\\.github\\app-check\\test_tet_logo_pc\.py\s+\.\.\s*$", wf_chk) is not None,
)

print(f"\n{PASSED} đạt / {FAILED} lỗi")
sys.exit(1 if FAILED else 0)
