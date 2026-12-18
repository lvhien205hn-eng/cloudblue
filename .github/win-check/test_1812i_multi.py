# -*- coding: utf-8 -*-
"""18/12 · #299 · 🚀 Làm nhiều bo cùng lúc: chạy song song nhiều `romtool.py --auto-headless` (Odin vẫn nạp lần lượt
trong ROM Tool), bo root xong xếp hàng « Tự làm hết » làm nốt; chạy THẬT vòng điều phối với ROM Tool giả (không thiết bị)."""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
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


def top(fn):
    for n in TREE.body:
        if isinstance(n, ast.FunctionDef) and n.name == fn:
            return ast.get_source_segment(CM, n) or ""
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == fn for t in n.targets):
            return ast.get_source_segment(CM, n) or ""
    return ""


def meth(fn):
    for n in ast.walk(TREE):
        if isinstance(n, ast.FunctionDef) and n.name == fn:
            return ast.get_source_segment(CM, n) or ""
    return ""


import textwrap  # noqa: E402

env = {"re": re, "os": os, "time": time, "json": json, "subprocess": subprocess, "threading": threading}
for fn in ("load_json_dict", "box_target_model", "is_box_spoofed", "multi_candidates", "root_parallel",
           "HEADLESS_EXIT_VI", "romtool_status_text", "multi_phase_label", "multi_phase_kind"):
    s = top(fn)
    ck(f"có {fn}", bool(s))
    exec(s, env)

SF = {"model": "SM-G965F", "csc_goi_y": "XXV"}
devs = {
    "A1": {"usb_state": "device", "model": "Armor 8", "stock_fw": SF, "db": {"status": "ready"}},
    "B2": {"usb_state": "device", "model": "Power Armor 13", "stock_fw": SF, "db": {"status": "rented", "phone_id": 9}},
    "C3": {"usb_state": "device", "model": "Armor 27T Pro", "stock_fw": SF, "db": {}, "busy": True},
    "D4": {"usb_state": "device", "model": "SM-G965F", "stock_fw": SF, "rooted": True},
    "E5": {"usb_state": "device", "model": "Note-10", "stock_fw": SF, "via": "lan"},
    "F6": {"usb_state": "device", "model": "Armor 17 Pro", "stock_fw": SF},
}
ck("chọn đúng bo rảnh (bỏ bo thuê / bận / đã root / LAN)", env["multi_candidates"](devs) == ["A1", "F6"])
ck("ROOT_PARALLEL mặc định 4, kẹp 1–8", env["root_parallel"]({}) == 4 and env["root_parallel"]({"ROOT_PARALLEL": "20"}) == 8
   and env["root_parallel"]({"ROOT_PARALLEL": "x"}) == 4)

# ---- chạy thật vòng điều phối với ROM Tool giả ----
d = tempfile.mkdtemp()
rt = os.path.join(d, "rt")
logs = os.path.join(d, "logs")
os.makedirs(rt)
os.makedirs(logs)
with open(os.path.join(rt, "romtool.py"), "w", encoding="utf-8") as f:
    f.write('''import sys, json, time, os
a = sys.argv; ser = a[a.index("--auto-headless") + 1]; st = a[a.index("--status") + 1]
mark = os.path.join(os.path.dirname(st), "run-" + ser)
(open(mark, "w").write(str(time.time())) if not os.path.exists(mark) else None)
time.sleep(1.5)
ok = ser != "BAD"
json.dump({"serial": ser, "phase": "done" if ok else "err", "step_i": 5 if ok else 2, "msg": "ok" if ok else "loi",
           "done": True, "ok": ok, "exit": 0 if ok else 1, "new_serial": "NEW" + ser if ser == "SPOOF" else ""},
          open(st, "w"))
sys.exit(0 if ok else 1)
''')

BUSY_LOG = []
ns_env = dict(env)
ns_env.update({"PY": sys.executable, "NOWIN": 0, "LOGS": logs, "BUSY_F": os.path.join(d, "busy.json"), "OK": "ok",
               "WARN": "w", "svc_env": lambda: dict(os.environ), "find_romtool_dir": lambda c: "",
               "ensure_romtool_latest": lambda rt_dir, log=None: {}, "suggest_stock_firmware": None,
               "real_busy_set": lambda p, sr, what="", ttl=0: BUSY_LOG.append((sr, what)), "real_busy_clear": lambda *a, **k: None,
               "vn_iso_now": lambda: "now", "romtool_lock_holder": lambda rt_dir: {}})
src = "class FakeApp:\n"
for m in ("_multi_loop", "_multi_start_one", "_multi_finish_one", "_free_stuck_holder_once", "_multi_stop"):
    s = meth(m)
    ck(f"có {m}", bool(s))
    src += textwrap.indent(textwrap.dedent(s), "    ") + "\n"
exec(src, ns_env)


class Db:
    def __init__(self):
        self.moves = []

    def move_serial(self, a, b):
        self.moves.append((a, b))
        return True


class R:
    def after(self, ms, fn):
        pass


app = ns_env["FakeApp"]()
app.romtool_dir = rt
app.c = {}
app.devices = {"S1": {}, "BAD": {}, "SPOOF": {}}
app.db = Db()
app.r = R()
app.auto_queue = []
app._update_detail = lambda: None
PUSHED = []
ORPH = []
app._push_usb_scan = lambda *a, **k: None          # #321
app._stop_orphan_jobs = lambda serials, rt_dir="": ORPH.append(list(serials)) or 0
app._push_romtool_report = lambda sr, st, lg, lab="": PUSHED.append((sr, lab))
msgs = []
app.say = lambda m: msgs.append(m)
app.set_progress = lambda m, c=None: None
app._set_board_led = lambda s, st: msgs.append(f"LED {s} {st}")
app._blink_slot = lambda s, secs, why: msgs.append(f"BLINK {s}")
app.multi = {"pending": ["S1", "BAD", "SPOOF"], "running": {}, "done": [], "fail": [], "par": 2,
             "t0": time.time(), "stop": False}
t0 = time.time()
app._multi_loop()
dt = time.time() - t0
starts = sorted(float(open(os.path.join(logs, "run-" + s)).read()) for s in ("S1", "BAD", "SPOOF"))
ck(f"chạy SONG SONG (2 bo đầu bắt đầu cách nhau {starts[1] - starts[0]:.2f}s)", starts[1] - starts[0] < 1.0)
ck(f"bo thứ 3 chỉ chạy khi có chỗ (song song tối đa 2) — xong cả 3 trong {dt:.1f}s", starts[2] - starts[0] >= 1.0)
ck("bo lỗi → thử lại 1 lần ở cuối hàng rồi mới báo đèn 🔴 + nháy khe", any("thử lại bo này" in str(m) for m in msgs) and "LED BAD error" in msgs and "BLINK BAD" in msgs)
ck("bo đổi serial → chuyển dòng kho", app.db.moves == [("SPOOF", "NEWSPOOF")])
ck("bo root xong xếp hàng làm nốt (serial mới)", sorted(app.auto_queue) == ["NEWSPOOF", "S1"])
ck("xong thì gỡ trạng thái nhiều bo", app.multi is None)
ck("#309: cột Tự làm gì ghi đúng bước từng bo (không còn « đang root » chung)",
   any(w.startswith("khởi động ROM Tool") for _, w in BUSY_LOG) and not any(w == "root" for _, w in BUSY_LOG))
L = env["multi_phase_label"]
ck("#309: bo giữ lượt → ⚡ nạp ROM qua Odin", L({"phase": "flash", "step_i": 2}, "AAA111", "AAA111", 7) == "⚡ nạp ROM qua Odin · 7'")
ck("#309: bo khác đang nạp → ⏸ chờ lượt Odin", L({"phase": "flash"}, "B", "R58ABC123456", 3).startswith("⏸ chờ lượt Odin (bo …123456"))
ck("#309: sau nạp → 🔄 chờ bo lên lại + cài Magisk", L({"phase": "post", "step_i": 3}, "B", "", 20).startswith("🔄 chờ bo lên lại"))
ck("#309: bước 4 → cài chế độ không màn hình", L({"phase": "post", "step_i": 4}, "B", "", 1).startswith("cài chế độ không màn hình"))
ck("#309: tải ROM / vá AP", L({"phase": "download"}, "B").startswith("tải ROM") and L({"phase": "prepare_ap"}, "B").startswith("vá AP"))
K = env["multi_phase_kind"]
ck("#309: đếm nhóm bước", K("⚡ x") == "odin" and K("⏸ x") == "turn" and K("🔄 x") == "up" and K("cài chế độ x") == "up" and K("tải") == "other")

# ---- nguồn ----
ck("nút 🚀 Làm nhiều bo cùng lúc", "🚀 Làm nhiều bo cùng lúc" in CM and "def act_multi" in CM)
ck("Huỷ dừng được cả nhiều bo", "_multi_stop()" in meth("act_cancel"))
ck("hàng đợi làm nốt chạy trong tick", "_auto_queue_next()" in meth("tick"))
ck("làm nốt theo hàng đợi không bật hộp thoại", '.get("quiet")' in meth("_auto_stop"))
ck("Root 1 bo không còn xếp hàng cả việc (ROM Tool tự chờ lượt Odin)",
   "_wait_romtool_turn(" not in meth("_run_romtool_autoroot") and "_free_stuck_holder_once(" in meth("_run_romtool_autoroot"))
ck("cb-gen >= 2026121810", int(re.search(r"# cb-gen: (\d+)", CM).group(1)) >= 2026121810)

ck("#310: gửi tình trạng từng bo về kho (đang chạy + kết thúc)",
   any(sr == "S1" and lab.startswith("kết thúc") for sr, lab in PUSHED) and any(not lab.startswith("kết thúc") for _, lab in PUSHED))
ck("#314: trước đợt mới dừng việc ROM Tool cũ trên đúng các bo đã chọn", ORPH and sorted(ORPH[0]) == ["BAD", "S1", "SPOOF"])
ck("#314: _stop_orphan_jobs gửi .cancel, chờ 90 s rồi tắt, chừa bo đang nạp Odin", all(x in meth("_stop_orphan_jobs") for x in (".cancel", "90", "taskkill", "holder_flash")))
print("\nOK - 0 loi" if not fails else f"\nXX - {fails} loi")
raise SystemExit(1 if fails else 0)
