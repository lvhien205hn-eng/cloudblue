# -*- coding: utf-8 -*-
"""18/12 · #288 · Tự cập nhật ROM Tool từ GitHub release + truyền --model/--csc + báo cần phần cứng.
Kiểm bằng đọc mã nguồn + nạp 3 hàm bằng exec (không mở Tk, không thiết bị)."""
import ast
import hashlib
import io
import os
import sys
import tempfile
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
fails = 0


def ck(name, cond):
    global fails
    print(("OK " if cond else "XX ") + name)
    if not cond:
        fails += 1


def src(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def func_src(text, cls_name, fn_name):
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == cls_name:
            for it in node.body:
                if isinstance(it, ast.FunctionDef) and it.name == fn_name:
                    return ast.get_source_segment(text, it) or ""
    return ""


def top_func_src(text, fn_name):
    tree = ast.parse(text)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == fn_name:
            return ast.get_source_segment(text, node) or ""
    return ""


import re as _re0
CM = src("windows/cai-may-that.pyw")

# cb-gen bump
ck("cb-gen >= 2026121804", int((_re0.search(r"# cb-gen: (\d+)", CM) or [0, "0"])[1]) >= 2026121804)

# Nạp 3 hàm độc lập vào một môi trường giả (không import cả file .pyw)
import datetime as _dt
import re as _re
import urllib.request as _ur
env = {
    "re": _re, "os": os, "urllib": type("U", (), {"request": _ur}),
    "datetime": _dt.datetime, "ADB": r"C:\\khong-co\\adb.exe", "print": print,
}
for fn in ("parse_romtool_ver", "ensure_romtool_latest", "_romtool_fetch"):
    body = top_func_src(CM, fn)
    if not body:
        ck("tìm thấy hàm %s" % fn, False)
    exec(compile(body, fn, "exec"), env)
exec("ROMTOOL_SKIP_PREFIXES = ('odin/', 'platform-tools/', 'kho-rom/', 'cache/', 'logs/', '_bak/')", env)
exec("ROMTOOL_REL = 'https://example/'", env)
parse_romtool_ver = env["parse_romtool_ver"]
ensure_romtool_latest = env["ensure_romtool_latest"]

# parse_romtool_ver
ck("parse_romtool_ver đọc ver + sha256",
   parse_romtool_ver("ver=2026121802\nsha256=abc123") == {"ver": 2026121802, "sha256": "abc123"})
ck("parse_romtool_ver lỗi → ver 0", parse_romtool_ver(None) == {"ver": 0, "sha256": ""})


def _make_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


class FakeResp:
    def __init__(self, data):
        self._d = data

    def read(self):
        return self._d

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def run_update(ver_txt, zip_bytes, rt_dir):
    def fake_open(req, timeout=30):
        url = req.full_url if hasattr(req, "full_url") else req
        if url.endswith("romtool-version.txt"):
            return FakeResp(ver_txt.encode("utf-8"))
        return FakeResp(zip_bytes)
    old = _ur.urlopen
    _ur.urlopen = fake_open
    try:
        logs = []
        res = ensure_romtool_latest(rt_dir, log=logs.append)
        return res, logs
    finally:
        _ur.urlopen = old


# 1. Cập nhật đúng, bỏ odin/ và ../evil.py
z = _make_zip({
    "romtool.py": b"print('new')\n",
    "pylib/x.py": b"x=1\n",
    "odin/Odin3.exe": b"BINARY",
    "../evil.py": b"HACK",
})
sha = hashlib.sha256(z).hexdigest()
tmp = tempfile.mkdtemp(prefix="rtsync-")
res, logs = run_update("ver=2026121805\nsha256=%s" % sha, z, tmp)
ck("cập nhật thành công (updated=True)", res["ok"] and res["updated"] and res["ver"] == 2026121805)
ck("đã ghi romtool.py + pylib/x.py", os.path.isfile(os.path.join(tmp, "romtool.py")) and os.path.isfile(os.path.join(tmp, "pylib", "x.py")))
ck("KHÔNG giải nén odin/", not os.path.isfile(os.path.join(tmp, "odin", "Odin3.exe")))
ck("KHÔNG thoát thư mục qua ../evil.py", not os.path.isfile(os.path.join(os.path.dirname(tmp), "evil.py")))
ck("ghi ROMTOOL_VERSION.txt", os.path.isfile(os.path.join(tmp, "ROMTOOL_VERSION.txt")))

# 2. sha256 sai → không ghi gì
tmp2 = tempfile.mkdtemp(prefix="rtsync-bad-")
res2, _ = run_update("ver=2026121806\nsha256=deadbeef", z, tmp2)
ck("sha256 sai → không cập nhật", (not res2["ok"]) and (not res2["updated"]))
ck("sha256 sai → không ghi file nào", not os.path.isfile(os.path.join(tmp2, "romtool.py")))

# 3. bản cũ hơn → không làm gì
res3, _ = run_update("ver=2026121800\nsha256=%s" % sha, z, tmp)
ck("bản cũ hơn → không cập nhật", res3["ok"] and not res3["updated"])

# 3b. cập nhật lần 2 (ghi đè file có sẵn) → tạo _bak sao lưu bản cũ
z2 = _make_zip({"romtool.py": b"print('newer')\n", "pylib/x.py": b"x=2\n"})
sha2 = hashlib.sha256(z2).hexdigest()
res3b, _ = run_update("ver=2026121807\nsha256=%s" % sha2, z2, tmp)
ck("cập nhật đè bản cũ (updated=True)", res3b["ok"] and res3b["updated"])
ck("có thư mục _bak sao lưu bản cũ", os.path.isdir(os.path.join(tmp, "_bak")))

# 3c. #326: tệp pylib/*.pyd đang bị khoá → đổi tên rồi ghi, romtool.py vẫn được cập nhật; tệp giống hệt bỏ qua
import builtins as _bi
_real_open = _bi.open
_lock_state = {"pyd": 1, "core": 0}
def _locking_open(path, mode="r", *a, **k):
    if "w" in mode and str(path).endswith("y.pyd") and _lock_state["pyd"] > 0:
        _lock_state["pyd"] -= 1
        raise PermissionError(13, "locked", str(path))
    if "w" in mode and str(path).endswith("romtool.py") and _lock_state["core"] > 0:
        raise PermissionError(13, "locked", str(path))
    return _real_open(path, mode, *a, **k)
env["open"] = _locking_open
tmp4 = tempfile.mkdtemp(prefix="rtsync-lock-")
os.makedirs(os.path.join(tmp4, "pylib"))
with _real_open(os.path.join(tmp4, "pylib", "y.pyd"), "wb") as f:
    f.write(b"OLD")
with _real_open(os.path.join(tmp4, "pylib", "same.pyd"), "wb") as f:
    f.write(b"SAME")
z4 = _make_zip({"pylib/y.pyd": b"NEW", "pylib/same.pyd": b"SAME", "romtool.py": b"print('v21')\n"})
sha4 = hashlib.sha256(z4).hexdigest()
res4, logs4 = run_update("ver=2026121821\nsha256=%s" % sha4, z4, tmp4)
ck("#326 pyd bị khoá → vẫn cập nhật", res4["ok"] and res4["updated"] and res4["ver"] == 2026121821)
ck("#326 romtool.py đã là bản mới", _real_open(os.path.join(tmp4, "romtool.py"), "rb").read() == b"print('v21')\n")
ck("#326 pyd khoá được thay bằng tệp mới", _real_open(os.path.join(tmp4, "pylib", "y.pyd"), "rb").read() == b"NEW")
ck("#326 tệp cũ bị khoá được đổi tên .old-*", any(n.startswith("y.pyd.old-") for n in os.listdir(os.path.join(tmp4, "pylib"))))
ck("#326 tệp giống hệt không sao lưu/ghi lại",
   not os.path.isfile(os.path.join(tmp4, "_bak", "0-" + "x", "pylib", "same.pyd")) and
   not any(os.path.isfile(os.path.join(r, "same.pyd")) for r, _d, _f in os.walk(os.path.join(tmp4, "_bak"))))
# romtool.py khoá cả khi đổi tên không được → báo lỗi rõ, KHÔNG ghi ROMTOOL_VERSION.txt
_lock_state.update(pyd=0, core=1)
_real_replace = os.replace
def _no_replace(a, b):
    if str(a).endswith("romtool.py"):
        raise PermissionError(13, "locked", str(a))
    return _real_replace(a, b)
os.replace = _no_replace
try:
    z5 = _make_zip({"romtool.py": b"print('v22')\n"})
    res5, logs5 = run_update("ver=2026121822\nsha256=%s" % hashlib.sha256(z5).hexdigest(), z5, tmp4)
finally:
    os.replace = _real_replace
    env["open"] = _real_open
ck("#326 romtool.py không ghi được → ok=False + lý do", (not res5["ok"]) and "romtool.py" in res5["msg"])
ck("#326 không ghi số bản mới khi mã chưa cập nhật",
   "2026121822" not in _real_open(os.path.join(tmp4, "ROMTOOL_VERSION.txt"), encoding="utf-8").read())

# 4. romtool_status_text need_hardware (nạp riêng hàm top-level)
st_env = {"json": __import__("json")}
exec(compile(top_func_src(CM, "romtool_status_text"), "rst", "exec"), st_env)
txt = st_env["romtool_status_text"]({"phase": "err", "msg": "khoa that", "need_hardware": True})
ck("romtool_status_text need_hardware có CAN PHAN CUNG", "CAN PHAN CUNG" in txt)

# 5. _run_romtool_autoroot truyền --model/--csc + gọi ensure_romtool_latest
ar = func_src(CM, "App", "_run_romtool_autoroot")
ck("_run_romtool_autoroot gọi ensure_romtool_latest", "ensure_romtool_latest(" in ar)
ck("_run_romtool_autoroot truyền --model/--csc", '"--model"' in ar and '"--csc"' in ar and "suggest_stock_firmware" in ar)
ck("_run_romtool_autoroot báo cần phần cứng khi need_hardware", "need_hardware" in ar)

print("\n%s - %d loi" % ("OK" if not fails else "LOI", fails))
sys.exit(1 if fails else 0)
