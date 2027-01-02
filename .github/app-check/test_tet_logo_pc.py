# -*- coding: utf-8 -*-
"""26/12 · #79 — Logo Tết cho app PC (pc-client/bluepc.py) đi theo công tắc Tết trên web, ưu tiên hơn Noel.
   Chạy không cần tkinter hay kết nối mạng.
   Chạy:  python .github/app-check/test_tet_logo_pc.py [thư mục gốc repo]"""
import ast
import ctypes
import datetime
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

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
classes = {}
assigns = {}
WANT_FUNCS = (
    "noel_logo_on", "app_icon_path", "noel_fetch",
    "_lnk_norm", "shortcut_dirs", "shortcut_want", "shortcut_icon_sync", "shortcut_selftest",
)
if tree is not None:
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in WANT_FUNCS:
            seg = ast.get_source_segment(src, node)
            if seg:
                funcs[node.name] = seg
        elif isinstance(node, ast.ClassDef) and node.name == "ShellLnk":
            seg = ast.get_source_segment(src, node)
            if seg:
                classes[node.name] = seg
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "LOGO_DIR":
                    seg = ast.get_source_segment(src, node)
                    if seg:
                        assigns[t.id] = seg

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

# 5. Kiểm tĩnh #150 (đóng gói .ico, gọi shortcut_icon_sync đúng 2 chỗ luồng nền, không chạy khi chưa FROZEN)
print("5. Kiểm tĩnh #150 (tạo/đóng gói .ico và 2 chỗ gọi shortcut_icon_sync ở luồng nền)")
check("tìm thấy hằng LOGO_DIR trong bluepc.py", "LOGO_DIR" in assigns)
check("tìm thấy lớp ShellLnk trong bluepc.py", "ShellLnk" in classes)
for fn_name in ("_lnk_norm", "shortcut_dirs", "shortcut_want", "shortcut_icon_sync", "shortcut_selftest"):
    check(f"tìm thấy hàm {fn_name} trong bluepc.py", fn_name in funcs)

check("pc-client.yml tạo icon_tet.ico bằng Pillow", "save('icon_tet.ico'" in wf_pc or 'save("icon_tet.ico"' in wf_pc)
check("pc-client.yml đóng gói icon_tet.ico (--add-data)", '"icon_tet.ico;."' in wf_pc)
check("pc-client.yml tạo icon_noel.ico bằng Pillow", "save('icon_noel.ico'" in wf_pc or 'save("icon_noel.ico"' in wf_pc)
check("pc-client.yml đóng gói icon_noel.ico (--add-data)", '"icon_noel.ico;."' in wf_pc)

ico_noel_lines = [ln for ln in wf_pc.splitlines() if "save('icon_noel.ico'" in ln or 'save("icon_noel.ico"' in ln]
ico_tet_lines = [ln for ln in wf_pc.splitlines() if "save('icon_tet.ico'" in ln or 'save("icon_tet.ico"' in ln]
has_bmp_fmt = lambda lines: bool(lines) and all(re.search(r"""bitmap_format\s*=\s*['"]bmp['"]""", ln) for ln in lines)
check(
    "pc-client.yml tạo icon_noel.ico và icon_tet.ico đều có bitmap_format='bmp'",
    has_bmp_fmt(ico_noel_lines) and has_bmp_fmt(ico_tet_lines),
)

try:
    from PIL import Image as _PilImage
except ImportError:
    _PilImage = None

if _PilImage is None:
    print("  - bỏ qua kiểm khung BMP trong .ico (máy chưa cài Pillow)")
else:
    with tempfile.TemporaryDirectory(prefix="cb_ico150_") as _ico_tmp:
        _out_ico = os.path.join(_ico_tmp, "icon_tet.ico")
        _ico_sizes = [(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)]
        with _PilImage.open(ICON_TET) as _im:
            _im.convert("RGBA").save(_out_ico, bitmap_format="bmp", sizes=_ico_sizes)
        with open(_out_ico, "rb") as _f:
            _raw = _f.read()
        _ok = False
        _detail = ""
        if len(_raw) >= 6:
            _res, _typ, _cnt = struct.unpack_from("<HHH", _raw, 0)
            if _res == 0 and _typ == 1 and _cnt == 10 and len(_raw) >= 6 + _cnt * 16:
                _png_frames = []
                _bad_off = []
                for _i in range(_cnt):
                    _w, _h, _cc, _r, _pl, _bc, _sz, _off = struct.unpack_from("<BBBBHHII", _raw, 6 + _i * 16)
                    if _off + 4 > len(_raw):
                        _bad_off.append(_i)
                    elif _raw[_off:_off + 4] == b"\x89PNG":
                        _png_frames.append((_i, _w or 256, _h or 256))
                _ok = not _png_frames and not _bad_off
                if not _ok:
                    _detail = f"png_frames={_png_frames}, bad_off={_bad_off}"
            else:
                _detail = f"header=({_res}, {_typ}, {_cnt}), len={len(_raw)}"
        else:
            _detail = f"len={len(_raw)}"
        check(
            "tạo .ico từ pc-client/icon_tet.png bằng Pillow (bitmap_format='bmp'): đủ 10 khung, không khung nào là PNG",
            _ok,
            _detail,
        )

# Tìm mọi lời gọi shortcut_icon_sync() trong AST của bluepc.py (trừ trong shortcut_selftest)
bg_calls = []
other_calls = []
if tree is not None:
    def _walk_calls(node, in_thread=False, owner=""):
        if isinstance(node, ast.FunctionDef):
            owner = f"{owner}.{node.name}" if owner else node.name
        elif isinstance(node, ast.ClassDef):
            owner = node.name
        is_thr = False
        if isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Attribute) and fn.attr == "Thread":
                is_thr = True
            elif isinstance(fn, ast.Name) and fn.id == "shortcut_icon_sync":
                if owner.endswith("shortcut_selftest"):
                    return
                if in_thread:
                    bg_calls.append(owner)
                else:
                    other_calls.append(owner)
        for ch in ast.iter_child_nodes(node):
            _walk_calls(ch, in_thread or is_thr, owner)
    _walk_calls(tree)

check(
    "bluepc.py gọi shortcut_icon_sync() đúng 2 chỗ trong luồng nền (Launcher.__init__ + _noel_icon_sync)",
    len(bg_calls) == 2 and len(other_calls) == 0
    and any(x.endswith(".__init__") for x in bg_calls)
    and any(x.endswith("._noel_icon_sync") for x in bg_calls),
    f"bg={bg_calls}, other={other_calls}",
)

# Dựng namespace đầy đủ cho các hàm #150 (không cần tkinter)
with tempfile.TemporaryDirectory(prefix="cb_tet150_") as tmpdir:
    tmpdir = os.path.realpath(tmpdir)   # máy GitHub: TEMP là tên rút gọn RUNNER~1, còn shortcut luôn trả tên đầy đủ
    app_here = os.path.join(tmpdir, "app")
    data_dir = os.path.join(tmpdir, "data")
    os.makedirs(app_here, exist_ok=True)
    os.makedirs(data_dir, exist_ok=True)
    logs = []
    ns2 = {
        "re": re,
        "datetime": datetime,
        "os": os,
        "sys": sys,
        "HERE": app_here,
        "DATA": data_dir,
        "FROZEN": False,
        "NOEL_ICON": {"on": False, "tet": False, "t": 0.0},
        "log": lambda *a: logs.append(" ".join(str(x) for x in a)),
    }
    if "LOGO_DIR" in assigns:
        exec(compile(assigns["LOGO_DIR"], BLUEPC, "exec"), ns2)
    if "ShellLnk" in classes:
        exec(compile(classes["ShellLnk"], BLUEPC, "exec"), ns2)
    for fn_name in WANT_FUNCS:
        if fn_name in funcs:
            exec(compile(funcs[fn_name], BLUEPC, "exec"), ns2)

    shortcut_want = ns2.get("shortcut_want")
    shortcut_icon_sync = ns2.get("shortcut_icon_sync")
    ShellLnk = ns2.get("ShellLnk")
    logo_dir = ns2.get("LOGO_DIR", os.path.join(data_dir, "logo"))

    check(
        "shortcut_icon_sync() không tham số trả 0 khi FROZEN=False",
        callable(shortcut_icon_sync) and shortcut_icon_sync() == 0,
    )

    # 6. Kiểm shortcut_want()
    print("6. Kiểm shortcut_want() (chép sang DATA\\logo theo crc32, giữ mtime, đổi nội dung → đổi tên)")
    p_base = os.path.join(app_here, "icon.png")
    p_noel = os.path.join(app_here, "icon_noel.png")
    p_tet = os.path.join(app_here, "icon_tet.png")
    p_tet_ico = os.path.join(app_here, "icon_tet.ico")
    p_noel_ico = os.path.join(app_here, "icon_noel.ico")
    for p in (p_base, p_noel, p_tet):
        with open(p, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n")
    ico_v1 = b"\x00\x00\x01\x00\x01\x00" + b"TET_ICO_V1_DATA"
    ico_v2 = b"\x00\x00\x01\x00\x01\x00" + b"TET_ICO_V2_DIFFERENT_BYTES"
    ico_noel_b = b"\x00\x00\x01\x00\x01\x00" + b"NOEL_ICO_DATA"
    with open(p_tet_ico, "wb") as f:
        f.write(ico_v1)
    with open(p_noel_ico, "wb") as f:
        f.write(ico_noel_b)

    ns2["NOEL_ICON"] = {"on": False, "tet": False, "t": 0.0}
    check("chưa bật Tết/Noel → shortcut_want() trả ''", callable(shortcut_want) and shortcut_want() == "")

    ns2["NOEL_ICON"] = {"on": False, "tet": True, "t": 0.0}
    w1 = shortcut_want() if callable(shortcut_want) else ""
    crc1 = f"{zlib.crc32(ico_v1) & 0xFFFFFFFF:08x}"
    check(
        "Tết bật + có icon_tet.ico → tệp chép nằm trong DATA\\logo với tên icon_tet-<crc32>.ico",
        bool(w1)
        and os.path.normcase(os.path.dirname(w1)) == os.path.normcase(logo_dir)
        and os.path.basename(w1) == f"icon_tet-{crc1}.ico"
        and os.path.isfile(w1),
        w1,
    )
    check(
        "nội dung bản chép trong DATA\\logo y hệt icon_tet.ico",
        os.path.isfile(w1) and open(w1, "rb").read() == ico_v1,
    )
    if os.path.isfile(w1):
        os.utime(w1, (1700000000, 1700000000))
    w1_again = shortcut_want() if callable(shortcut_want) else ""
    check(
        "gọi shortcut_want() lần 2 không ghi lại (mtime giữ nguyên)",
        w1_again == w1 and os.path.isfile(w1) and int(os.path.getmtime(w1)) == 1700000000,
    )

    with open(p_tet_ico, "wb") as f:
        f.write(ico_v2)
    w2 = shortcut_want() if callable(shortcut_want) else ""
    crc2 = f"{zlib.crc32(ico_v2) & 0xFFFFFFFF:08x}"
    check(
        "nội dung .ico đổi → tên tệp đổi theo crc32 mới, giữ nguyên tệp cũ",
        bool(w2) and w2 != w1
        and os.path.basename(w2) == f"icon_tet-{crc2}.ico"
        and os.path.isfile(w2) and open(w2, "rb").read() == ico_v2
        and os.path.isfile(w1),
        f"w1={w1}, w2={w2}",
    )

    os.remove(p_tet_ico)
    check("thiếu icon_tet.ico → shortcut_want() trả ''", callable(shortcut_want) and shortcut_want() == "")

    ns2["NOEL_ICON"] = {"on": True, "tet": False, "t": 0.0}
    wn = shortcut_want() if callable(shortcut_want) else ""
    crcn = f"{zlib.crc32(ico_noel_b) & 0xFFFFFFFF:08x}"
    check(
        "Noel bật + có icon_noel.ico → chép sang DATA\\logo/icon_noel-<crc32>.ico",
        bool(wn) and os.path.basename(wn) == f"icon_noel-{crcn}.ico" and open(wn, "rb").read() == ico_noel_b,
        wn,
    )

    # 7. Kiểm thật COM trên Windows trong thư mục tạm (tên có dấu tiếng Việt + khoảng trắng) + kiểm chéo bằng WScript.Shell
    if os.name == "nt":
        print("7. Kiểm COM IShellLinkW trên thư mục tạm tiếng Việt + kiểm chéo bằng PowerShell WScript.Shell")

        def ps_wscript(action, payload):
            # WScript.Shell (wshom.ocx) dùng đường dẫn ANSI cho tên file .lnk, nên khi file nằm trong thư mục
            # có dấu ngoài cp1252 (vd "Màn hình nền") ta tạo/đọc qua bản sao tạm ASCII trong cùng tmpdir,
            # còn ShellLnk (IShellLinkW) thao tác TRỰC TIẾP trên đường dẫn tiếng Việt.
            in_p = os.path.join(tmpdir, "_ps_in.json")
            out_p = os.path.join(tmpdir, "_ps_out.json")
            stage_dir = os.path.join(tmpdir, "_wsh")
            os.makedirs(stage_dir, exist_ok=True)
            if action == "create":
                staged = []
                moves = []
                for idx, it in enumerate(payload):
                    sp = os.path.join(stage_dir, f"mk_{idx}.lnk")
                    if os.path.exists(sp):
                        os.remove(sp)
                    staged.append(dict(it, lnk=sp))
                    moves.append((sp, it["lnk"]))
                with open(in_p, "w", encoding="utf-8") as f:
                    json.dump(staged, f, ensure_ascii=False)
                ps = (
                    "$d = [System.IO.File]::ReadAllText($env:CB_PS_IN, [System.Text.Encoding]::UTF8) | ConvertFrom-Json;"
                    "$ws = New-Object -ComObject WScript.Shell;"
                    "foreach ($it in $d) {"
                    "  $sc = $ws.CreateShortcut($it.lnk);"
                    "  $sc.TargetPath = $it.target;"
                    "  if ($it.workdir) { $sc.WorkingDirectory = $it.workdir };"
                    "  if ($it.args) { $sc.Arguments = $it.args };"
                    "  if ($it.icon) { $sc.IconLocation = $it.icon };"
                    "  $sc.Save()"
                    "}"
                )
                env = dict(os.environ, CB_PS_IN=in_p, CB_PS_OUT=out_p)
                r = subprocess.run(
                    ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps],
                    env=env, capture_output=True, text=True, timeout=30,
                )
                if r.returncode != 0:
                    raise RuntimeError(f"PowerShell lỗi ({r.returncode}): {r.stderr or r.stdout}")
                for sp, dst in moves:
                    shutil.move(sp, dst)
                return None
            else:
                cp = os.path.join(stage_dir, "chk.lnk")
                shutil.copyfile(payload["lnk"], cp)
                with open(in_p, "w", encoding="utf-8") as f:
                    json.dump({"lnk": cp}, f, ensure_ascii=False)
                ps = (
                    "$d = [System.IO.File]::ReadAllText($env:CB_PS_IN, [System.Text.Encoding]::UTF8) | ConvertFrom-Json;"
                    "$ws = New-Object -ComObject WScript.Shell;"
                    "$sc = $ws.CreateShortcut($d.lnk);"
                    "$res = [ordered]@{ TargetPath=$sc.TargetPath; WorkingDirectory=$sc.WorkingDirectory; Arguments=$sc.Arguments; IconLocation=$sc.IconLocation };"
                    "[System.IO.File]::WriteAllText($env:CB_PS_OUT, ($res | ConvertTo-Json -Compress), [System.Text.Encoding]::UTF8)"
                )
                env = dict(os.environ, CB_PS_IN=in_p, CB_PS_OUT=out_p)
                r = subprocess.run(
                    ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps],
                    env=env, capture_output=True, text=True, timeout=30,
                )
                if r.returncode != 0:
                    raise RuntimeError(f"PowerShell lỗi ({r.returncode}): {r.stderr or r.stdout}")
                with open(out_p, encoding="utf-8-sig") as f:
                    return json.load(f)

        def norm_p(p):
            return os.path.normcase(os.path.normpath(os.path.expandvars((p or "").strip()))) if p else ""

        def parse_icon_loc(s):
            if not s or "," not in s:
                return norm_p(s), 0
            p, i = s.rsplit(",", 1)
            return norm_p(p), int(i.strip() or "0")

        desk = os.path.join(tmpdir, "Màn hình nền")
        bin_dir = os.path.join(tmpdir, "CloudBlue PC App")
        custom_dir = os.path.join(tmpdir, "Custom Icons")
        os.makedirs(desk, exist_ok=True)
        os.makedirs(bin_dir, exist_ok=True)
        os.makedirs(custom_dir, exist_ok=True)

        fake_exe = os.path.join(bin_dir, "CloudBluePC.exe")
        other_exe = os.path.join(bin_dir, "OtherApp.exe")
        custom_ico = os.path.join(custom_dir, "khach.ico")
        open(fake_exe, "wb").close()
        open(other_exe, "wb").close()
        with open(custom_ico, "wb") as f:
            f.write(b"\x00\x00\x01\x00CUSTOM")

        lnk_a = os.path.join(desk, "CloudBlue PC.lnk")
        lnk_b = os.path.join(desk, "Ứng dụng khác.lnk")
        lnk_c = os.path.join(desk, "CloudBlue riêng.lnk")
        lnk_d = os.path.join(desk, "Hỏng.lnk")

        expect_args = '--profile "demo 2027" --flag'
        ps_wscript("create", [
            {"lnk": lnk_a, "target": fake_exe, "workdir": bin_dir, "args": expect_args, "icon": ""},
            {"lnk": lnk_b, "target": other_exe, "workdir": "", "args": "", "icon": ""},
            {"lnk": lnk_c, "target": fake_exe, "workdir": bin_dir, "args": "", "icon": f"{custom_ico},0"},
        ])
        with open(lnk_d, "wb") as f:
            f.write(b"NOT_A_VALID_LNK_GARBAGE_\x00\xff\xfe\xab\xcd")

        raw_b = open(lnk_b, "rb").read()
        raw_c = open(lnk_c, "rb").read()
        raw_d = open(lnk_d, "rb").read()

        # Bật Tết với w1 (nằm trong DATA\logo)
        n1 = shortcut_icon_sync(dirs=[desk], exe=fake_exe, want=w1)
        check("bật Tết: shortcut_icon_sync trả 1 (chỉ đổi shortcut a)", n1 == 1, f"n1={n1}")
        check(
            "bật Tết: shortcut (b)(c)(d) giữ nguyên từng byte",
            open(lnk_b, "rb").read() == raw_b
            and open(lnk_c, "rb").read() == raw_c
            and open(lnk_d, "rb").read() == raw_d,
        )
        info_a1 = ps_wscript("read", {"lnk": lnk_a})
        ico_p1, ico_i1 = parse_icon_loc(info_a1.get("IconLocation", ""))
        check(
            "kiểm chéo WScript.Shell: (a) đã trỏ đúng w1 trong DATA\\logo, giữ nguyên đích / thư mục làm việc / tham số",
            ico_p1 == norm_p(w1) and ico_i1 == 0
            and norm_p(info_a1.get("TargetPath")) == norm_p(fake_exe)
            and norm_p(info_a1.get("WorkingDirectory")) == norm_p(bin_dir)
            and info_a1.get("Arguments") == expect_args,
            repr(info_a1),
        )

        # Gọi lần nữa cùng want → 0
        n1_dup = shortcut_icon_sync(dirs=[desk], exe=fake_exe, want=w1)
        check("gọi lại cùng want → trả 0 (không ghi thừa)", n1_dup == 0, f"n1_dup={n1_dup}")

        # Đổi want sang .ico khác trong DATA\logo (w2) → (a) đổi theo
        n2 = shortcut_icon_sync(dirs=[desk], exe=fake_exe, want=w2)
        info_a2 = ps_wscript("read", {"lnk": lnk_a})
        ico_p2, ico_i2 = parse_icon_loc(info_a2.get("IconLocation", ""))
        check(
            "đổi sang .ico khác trong DATA\\logo (w2): trả 1 và (a) đổi theo (kiểm chéo WScript.Shell)",
            n2 == 1 and ico_p2 == norm_p(w2) and ico_i2 == 0
            and open(lnk_b, "rb").read() == raw_b
            and open(lnk_c, "rb").read() == raw_c
            and open(lnk_d, "rb").read() == raw_d,
            f"n2={n2}, info={info_a2}",
        )

        # Tắt (want == "") → (a) về đúng exe, đích / thư mục làm việc / tham số còn nguyên
        n3 = shortcut_icon_sync(dirs=[desk], exe=fake_exe, want="")
        info_a3 = ps_wscript("read", {"lnk": lnk_a})
        ico_p3, ico_i3 = parse_icon_loc(info_a3.get("IconLocation", ""))
        check(
            "tắt (want=''): trả 1, (a) về đúng exe và giữ nguyên TargetPath / WorkingDirectory / Arguments",
            n3 == 1 and ico_p3 == norm_p(fake_exe) and ico_i3 == 0
            and norm_p(info_a3.get("TargetPath")) == norm_p(fake_exe)
            and norm_p(info_a3.get("WorkingDirectory")) == norm_p(bin_dir)
            and info_a3.get("Arguments") == expect_args,
            f"n3={n3}, info={info_a3}",
        )
        check(
            "tắt (want=''): shortcut (b)(c)(d) vẫn giữ nguyên từng byte",
            open(lnk_b, "rb").read() == raw_b
            and open(lnk_c, "rb").read() == raw_c
            and open(lnk_d, "rb").read() == raw_d,
        )
        n3_dup = shortcut_icon_sync(dirs=[desk], exe=fake_exe, want="")
        check("tắt gọi lại lần 2 → trả 0", n3_dup == 0, f"n3_dup={n3_dup}")

        # 8. Stress 200 lần liên tiếp, kiểm không lỗi và không rò handle rõ rệt
        print("8. Chạy shortcut_icon_sync 200 lần liên tiếp (không lỗi, không rò handle/con trỏ)")
        k32 = ctypes.WinDLL("kernel32")
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.GetProcessHandleCount.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        k32.GetProcessHandleCount.restype = ctypes.c_int

        def handle_count():
            cnt = ctypes.c_ulong(0)
            ok = k32.GetProcessHandleCount(k32.GetCurrentProcess(), ctypes.byref(cnt))
            return cnt.value if ok else -1

        stress_dir = os.path.join(tmpdir, "stress")
        os.makedirs(stress_dir, exist_ok=True)
        stress_lnk = os.path.join(stress_dir, "Stress.lnk")
        with ShellLnk() as lnk:
            lnk.set_path(fake_exe)
            lnk.save(stress_lnk)

        # Khởi động ấm 5 lần trước khi đo handle
        for i in range(5):
            shortcut_icon_sync(dirs=[stress_dir], exe=fake_exe, want=w1 if i % 2 == 0 else w2)
        logs.clear()
        h_before = handle_count()
        total_changed = 0
        for i in range(200):
            total_changed += shortcut_icon_sync(dirs=[stress_dir], exe=fake_exe, want=w2 if i % 2 == 0 else w1)
        h_after = handle_count()
        h_delta = h_after - h_before if (h_before >= 0 and h_after >= 0) else 0
        check(
            f"200 lần liên tiếp thành công không lỗi (đổi {total_changed}/200, log lỗi={len(logs)})",
            total_changed == 200 and len(logs) == 0,
            f"changed={total_changed}, logs={logs[:3]}",
        )
        check(
            f"không rò handle rõ rệt sau 200 lần COM (handle trước={h_before}, sau={h_after}, chênh={h_delta})",
            h_before > 0 and h_after > 0 and h_delta < 50,
            f"before={h_before}, after={h_after}, delta={h_delta}",
        )

print(f"\n{PASSED} đạt / {FAILED} lỗi")
sys.exit(1 if FAILED else 0)
