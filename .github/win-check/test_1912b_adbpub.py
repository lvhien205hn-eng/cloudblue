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
import datetime, time
c = src.index("REAL_TAKE_S = 180"); d = src.index("def real_auto_tick(", c)
ns["time"] = time; ns["parse_dt"] = lambda x: datetime.datetime.fromisoformat(x)
exec(src[c:d], ns)
T = 1_800_000_000
iso = lambda ago: datetime.datetime.fromtimestamp(T - ago, datetime.timezone.utc).isoformat()
ok = lambda **k: ns["real_take_ok"](dict({"node": "win90", "status": "ready", "phone_id": None, "last_seen": iso(600)}, **k), "win93", T)
ck("#385 box rút khỏi máy cũ 10 phút → nhận về", ok() is True)
ck("#385 máy cũ còn thấy bo → không giành", ok(last_seen=iso(20)) is False)
ck("#385 đang có khách thuê / đang tắt → không đụng", ok(phone_id="x") is False and ok(status="rented") is False and ok(status="off") is False)
ck("#385 đã là của mình → thôi", ok(node="win93") is False)
import tempfile, json as _j
a = src.index("REAL_VIEW_F = os.path.join"); b = src.index("def _romtool_ok(", a)
ns.update(os=os, json=_j, HOME=tempfile.gettempdir()); slept = []
class _D:
    def sleep(self): slept.append(1)
ns["_rl"] = {"slept": set()}; ns["real_devobj"] = lambda sr: _D()
exec(src[a:b], ns)
vf = os.path.join(tempfile.mkdtemp(), "v.json"); ns["REAL_VIEW_F"] = vf
_j.dump({"real": {"AA": time.time() - 20, "BB": time.time() - 900}}, open(vf, "w"))
ck("#386 đang có người xem → không cho ngủ", ns["_real_sleep"]("AA") is False and not slept and "AA" not in ns["_rl"]["slept"])
ck("#386 hết người xem > 5 phút / chưa ai xem → cho ngủ", ns["_real_sleep"]("BB") is True and ns["_real_sleep"]("CC") is True and len(slept) == 2)
ck("#386 không còn chỗ nào cho ngủ thẳng", src.count(".sleep(); _rl") == 1 and "real_devobj(sr).sleep())" not in src)
st = open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "realphone", "real_stream.py"), encoding="utf-8").read()
import textwrap
i = st.index("    def _awake_due("); k = st.index("    async def run(self):", i)
cmds = []; nt = {"adb": lambda *x, **kw: (cmds.append(x[-1]) or (0, "mWakefulness=Dozing", "")), "log": lambda *x: None}
exec(textwrap.dedent(st[i:k]), nt)
class S: phone = {"real": True}; closed = False; n_in = 0; serial = "x"; name = "n"
z = S()
r1 = nt["_awake_due"](z, 100); r2 = nt["_awake_due"](z, 107); z.n_in = 200; r3 = nt["_awake_due"](z, 114)
ck("#386 hình đứng → kiểm màn; hình chạy đều → không gửi lệnh", (r1, r2, r3) == (False, True, False))
nt["_awake_keep"](z); ck("#386 màn bị tắt lúc đang xem → bật lại", any("keyevent 224" in c for c in cmds))
print("Tổng kết 19/12r1:", "ĐẠT HẾT" if not n else f"{n} LỖI"); sys.exit(bool(n))
