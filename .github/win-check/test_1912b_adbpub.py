# -*- coding: utf-8 -*-
"""19/12r1 · #381 #384: máy chủ máy thật báo khoá ADB công khai; chỉ nhận khoá đúng dạng của máy chủ MÁY THẬT khác."""
import base64, os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8").read()
a = src.index("PEER_KEYS_F = os.path.join"); b = src.index("def sw_info():", a)
ns = {"os": os, "re": re, "HOME": tempfile.mkdtemp(), "NODE_ID": "win90", "print": print}
exec("import time\n" + src[a:b], ns)
K = base64.b64encode(bytes(range(256)) * 2 + b"\0" * 12).decode()
n = 0


def ck(name, ok):
    global n
    print(("✓ " if ok else "✗ ") + name); n += not ok


ck("khoá mẫu đúng dạng", bool(ns["_ADB_PUB_RX"].fullmatch(K)))
f = os.path.join(ns["HOME"], "adbkey.pub")
open(f, "w").write(K + " TEN-NGUOI@MAY\n")
ck("báo khoá, bỏ tên máy đi kèm", ns["adb_pubs"]([f, f, "khong-co"]) == [K])
open(f, "w").write("-----BEGIN PRIVATE KEY-----\n")
ck("không bao giờ báo khoá bí mật", ns["adb_pubs"]([f]) == [])
rows = [{"id": "win93", "engine": "none", "sw": {"adb_pub": [K, "x; rm -rf /", 5]}},
        {"id": "win90", "engine": "none", "sw": {"adb_pub": [K]}},
        {"id": "win5", "engine": "mumu", "sw": {"adb_pub": [K]}}, {"id": "win7", "engine": "none", "sw": None}, None]
ck("chỉ lấy khoá của máy chủ máy thật khác", ns["peer_keys_text"](rows, "win90") == f"{K} cloudblue@win93\n")
ck("sw_info có báo khoá", '"adb_pub": adb_pubs()' in src)
print("Tổng kết 19/12r1:", "ĐẠT HẾT" if not n else f"{n} LỖI"); sys.exit(bool(n))
