# -*- coding: utf-8 -*-
"""18/12 · #294/#296 · Bo ROM giả đổi serial sau khi nạp ROM gốc (chuyển dòng kho + làm nốt sau nạp),
bỏ tự cài ẩn root trong Tự làm hết, nháy đèn khe Box P30. Kiểm bằng đọc nguồn + exec hàm thuần (không Tk, không thiết bị)."""
import ast
import json
import os
import re
import tempfile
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
    return ""


def meth(fn):
    for n in ast.walk(TREE):
        if isinstance(n, ast.FunctionDef) and n.name == fn:
            return ast.get_source_segment(CM, n) or ""
    return ""


env = {"re": re, "os": os, "time": time, "json": json}
for fn in ("load_json_dict", "find_orphan_flashed"):
    s = top(fn)
    ck(f"có {fn}", bool(s))
    exec(s, env)
fo = env["find_orphan_flashed"]

d = tempfile.mkdtemp()
now = time.time()


def put(serial, **kw):
    with open(os.path.join(d, f"autoroot-{serial}.json"), "w", encoding="utf-8") as f:
        json.dump(kw, f)


put("OLD", phase="post", step_i=3, t=now - 60)
put("KEEP", phase="post", step_i=3, t=now - 60)
ck("bo vừa nạp mất kết nối → nhận OLD", fo({"KEEP", "NEW"}, {"OLD": {}, "KEEP": {}}, d, now=now) == "OLD")
put("OLD2", phase="cancelled", step_i=3, t=now - 120)
ck("hai ứng viên → không đoán", fo({"NEW"}, {"OLD": {}, "OLD2": {}}, d, now=now) == "")
put("EARLY", phase="err", step_i=2, t=now - 60)
ck("chưa qua bước nạp (step 2) → bỏ", fo({"NEW"}, {"EARLY": {}}, d, now=now) == "")
put("STALE", phase="post", step_i=3, t=now - 4 * 3600)
ck("quá 4 giờ → bỏ", fo({"NEW"}, {"STALE": {}}, d, now=now) == "")
ck("không có tệp trạng thái → bỏ", fo({"NEW"}, {"NOFILE": {}}, d, now=now) == "")
put("WAIT", phase="wait", step_i=0, t=now)
ck("đang chờ (chưa nạp) → bỏ", fo({"NEW"}, {"WAIT": {}}, d, now=now) == "")

ar = meth("_run_romtool_autoroot")
ck("autoroot đọc new_serial + chuyển dòng kho", "new_serial" in ar and "move_serial" in ar)
ck("Db.move_serial không tạo trùng (GET trước PATCH)",
   meth("move_serial").index('"GET"') < meth("move_serial").index('"PATCH"'))
rp = meth("_run_romtool_post")
ck("_run_romtool_post gọi --post-headless + chờ lượt Odin", "--post-headless" in rp and "_free_stuck_holder_once" in rp)
au = meth("_auto_step")
ck("_auto_step tự ghép bo đổi serial + làm nốt sau nạp", "find_orphan_flashed" in au and "need_post" in au
   and "_run_romtool_post(sr)" in au)
ck("_auto_step báo việc cũ dừng (.cancel)", ".json.cancel" in au)
ck("Tự làm hết KHÔNG tự cài ẩn root / Play Integrity", "act_integrity(ask=False)" not in au)
ck("nút 💡 Nháy đèn khe", "💡 Nháy đèn khe" in CM and "def act_blink" in CM)
st = meth("_auto_stop")
ck("xong / dừng → tự nháy đèn khe", "_blink_slot(" in st)
bs = meth("_blink_slot")
ck("không nháy bo đang thuê", "phone_id" in bs and "rented" in bs)
ck("cb-gen >= 2026121807", int(re.search(r"# cb-gen: (\d+)", CM).group(1)) >= 2026121807)

print("\nOK - 0 loi" if not fails else f"\nXX - {fails} loi")
raise SystemExit(1 if fails else 0)
