# -*- coding: utf-8 -*-
"""18/12 · #321: kết quả 🔎 Dò bo mất tích tự gửi về kho (info.usb_scan của bo mất kết nối > 10 phút) — xem từ xa."""
import ast, datetime, json, os, re, sys, textwrap, time, urllib.parse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
fails = 0


def ck(name, cond):
    global fails
    print(("OK " if cond else "XX ") + name)
    if not cond:
        fails += 1


CM = open(os.path.join(ROOT, "windows", "cai-may-that.pyw"), encoding="utf-8").read()
TREE = ast.parse(CM)


def seg(name):
    for n in ast.walk(TREE):
        if isinstance(n, ast.FunctionDef) and n.name == name:
            return ast.get_source_segment(CM, n)
    return ""


env = {"re": re, "os": os, "time": time, "json": json, "urllib": urllib, "datetime": datetime,
       "vn_iso_now": lambda: "NOW"}
exec(seg("usb_scan_summary"), env)
data = {"rows": [
    {"serial": "7&CD89A80&0&4", "pid": "685D", "mode": "download", "adb": "", "why": "DOWNLOAD MODE"},
    {"serial": "855fd2c1edb640", "pid": "685D", "mode": "android", "adb": "device", "why": "bình thường (ADB device)"},
    {"serial": "R38K10ABCDE", "pid": "6860", "mode": "android", "adb": "unauthorized", "why": "ADB 'unauthorized'"},
    {"serial": "R38K10XYZ", "pid": "6860", "mode": "android", "adb": "", "why": "Android nhưng ADB TẮT"},
    {"serial": "192.168.1.50:5555", "pid": None, "mode": "", "adb": "device", "why": "bình thường (ADB device)"},
]}
s = env["usb_scan_summary"](data, ["855FD2C1EDB640", "d4072321f4739f"])
c = s["count"]
ck("đếm Download / ADB tốt / chưa cho phép / ADB tắt",
   c["download"] == 1 and c["adb_ok"] == 2 and c["unauthorized"] == 1 and c["adb_off"] == 1)
ck("serial mới (không có trong kho) = 2, không tính IP LAN và Download", c["new_serial"] == 2)
ck("bo đã biết không bị gắn « new »", [r["new"] for r in s["rows"] if r["serial"] == "855fd2c1edb640"] == [False])
ck("rỗng vẫn chạy", env["usb_scan_summary"]({}, [])["count"]["download"] == 0)
ck("JSON hoá được", bool(json.dumps(s, ensure_ascii=False)))

# _push_usb_scan: chỉ gắn vào bo mất kết nối ≥ 10 phút
src = "class App:\n" + textwrap.indent(textwrap.dedent(seg("_push_usb_scan")), "    ")
exec(src, env)
now = datetime.datetime.now(datetime.timezone.utc)
merged = []


class FakeDb:
    node = "win93"

    def ok(self):
        return True

    def req(self, m, path, *a):
        assert "node=eq.win93" in path
        return [{"serial": "lost1", "last_seen": (now - datetime.timedelta(minutes=95)).isoformat()},
                {"serial": "live1", "last_seen": (now - datetime.timedelta(seconds=40)).isoformat()},
                {"serial": "noseen", "last_seen": None}]

    def merge_info_serial(self, sr, key, obj):
        merged.append((sr, key, obj))
        return True


class A(env["App"]):
    def __init__(self):
        self.db = FakeDb()
        self.said = []

    def say(self, m):
        self.said.append(m)


a = A()
out = a._push_usb_scan("thử", data=data)
ck("gửi cho bo mất tích, KHÔNG đụng bo đang chạy", [m[0] for m in merged] == ["lost1", "noseen"])
ck("khoá info.usb_scan + nhãn", merged and merged[0][1] == "usb_scan" and merged[0][2]["lab"] == "thử")
ck("có dòng nhật ký", any("Gửi về kho kết quả dò USB" in x for x in a.said))

# Nối dây: lúc mở công cụ / bấm 🔎 / làm nhiều bo
ck("mở công cụ tự dò + gửi", "_push_usb_scan(\"lúc mở công cụ\")" in CM)
ck("bấm 🔎 gửi về kho", "_push_usb_scan(\"bấm 🔎\", data=data)" in CM)
ml = seg("_multi_loop")
ck("làm nhiều bo dò mỗi 10 phút + lúc xong", "_scan_bg" in ml and ">= 600" in ml and "xong nhiều bo" in ml)
ck("import datetime", re.search(r"(?m)^import datetime$", CM) is not None)

print("FAILS", fails)
sys.exit(1 if fails else 0)
