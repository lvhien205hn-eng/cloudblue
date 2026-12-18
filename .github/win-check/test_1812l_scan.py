# -*- coding: utf-8 -*-
"""18/12 · #303 · 🔎 Dò bo mất tích: gọi `romtool.py --usb-scan`, liệt kê bo bất thường (Download mode / ADB tắt /
unauthorized) không cần cắm màn — chạy THẬT với ROM Tool giả (không thiết bị)."""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import threading
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
fails = 0


def ck(name, cond):
    global fails
    print(("OK " if cond else "XX ") + name)
    if not cond:
        fails += 1


with open(os.path.join(ROOT, "windows", "cai-may-that.pyw"), encoding="utf-8") as f:
    CM = f.read()
TREE = ast.parse(CM)


def meth(fn):
    for n in ast.walk(TREE):
        if isinstance(n, ast.FunctionDef) and n.name == fn:
            return ast.get_source_segment(CM, n) or ""
    return ""


ck("nút 🔎 Dò bo mất tích", "🔎 Dò bo mất tích" in CM and "def act_usb_scan" in CM)
ck("gọi romtool --usb-scan", '"--usb-scan"' in meth("_run_usb_scan") and "_run_usb_scan(" in meth("act_usb_scan"))
ck("cb-gen >= 2026121812", int(re.search(r"# cb-gen: (\d+)", CM).group(1)) >= 2026121812)

d = tempfile.mkdtemp()
rows = [{"serial": "AAA", "why": "bình thường (ADB device)"},
        {"serial": "5&2A3B&0&3", "why": "DOWNLOAD MODE — đang chờ nạp / khởi động lỗi sau nạp"},
        {"serial": "R58X", "why": "Android nhưng ADB TẮT (overlay / Magisk chưa chạy)"}]
with open(os.path.join(d, "romtool.py"), "w", encoding="utf-8") as f:
    f.write("import json\nprint('log line')\nprint(json.dumps({'ok': True, 'rows': %r}, ensure_ascii=False))\n" % rows)

env = {"os": os, "json": json, "subprocess": subprocess, "threading": threading, "PY": sys.executable, "NOWIN": 0,
       "svc_env": lambda: dict(os.environ), "find_romtool_dir": lambda c: "", "ensure_romtool_latest": lambda *a, **k: {}}
exec("class FakeApp:\n" + textwrap.indent(textwrap.dedent(meth("act_usb_scan")), "    ") + "\n"
     + textwrap.indent(textwrap.dedent(meth("_run_usb_scan")), "    ") + "\n", env)
app = env["FakeApp"]()
app.romtool_dir = d
app.c = {}
msgs, boxes = [], []
app.say = msgs.append
PUSHED = []
app._push_usb_scan = lambda lab="", data=None: PUSHED.append((lab, data))


class R:
    def after(self, ms, fn):
        fn()


class MB:
    def showinfo(self, title, msg):
        boxes.append(msg)

    def showerror(self, title, msg):
        boxes.append("ERR " + msg)


app.r = R()
app.mb = MB()
app.act_usb_scan()
for _ in range(100):
    if boxes:
        break
    time.sleep(0.1)
ck("hiện hộp kết quả", bool(boxes))
ck("liệt kê 2 bo bất thường, bỏ qua bo bình thường",
   boxes and "DOWNLOAD MODE" in boxes[0] and "ADB TẮT" in boxes[0] and "AAA" not in boxes[0])
ck("#321: gửi kết quả dò về kho", PUSHED and PUSHED[0][0] == "bấm 🔎" and len(PUSHED[0][1]["rows"]) == 3)
ck("ghi nhật ký số bo cần xem", any("2 bo cần xem" in m for m in msgs))

print("\nOK - 0 loi" if not fails else f"\nXX - {fails} loi")
raise SystemExit(1 if fails else 0)
