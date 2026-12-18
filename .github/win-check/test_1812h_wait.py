# -*- coding: utf-8 -*-
"""18/12 · #298 · Không chờ 3 giờ nữa: việc cũ đang ở bước sau nạp mà serial cũ không còn nối ADB (bo đã đổi serial)
→ coi là kẹt và tự gỡ; ROM Tool chờ tối đa 1 giờ; Tự làm hết dừng sau 2 giờ."""
import ast
import os
import re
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


env = {"time": time}
for fn in ("_BOX_HUMAN_CODES", "RESCUE_STUCK_S", "FLASH_STUCK_S", "romtool_holder_stuck"):
    exec(top(fn), env)
stuck = env["romtool_holder_stuck"]
now = 1_000_000.0
h = {"pid": 7020, "serial": "1f8ba9eb06baf5", "t": now - 47 * 60}
st = {"phase": "post", "step_i": 3, "serial": "1f8ba9eb06baf5", "started": now - 47 * 60, "t": now - 2,
      "blockers": [], "msg": "Đang chờ máy lên lại (tối đa 3 giờ)"}
live = {"29b95621a1d1c9", "7a946bf0935130"}

ck("ảnh 16:56: post 47 phút, serial cũ biến mất → kẹt", stuck(h, st, now, live_serials=live)[0])
ck("serial cũ vẫn nối ADB → chưa kẹt", not stuck(h, st, now, live_serials=live | {"1f8ba9eb06baf5"})[0])
ck("mới nạp 10 phút (đang khởi động lại) → chưa kẹt",
   not stuck(dict(h), dict(st, started=now - 600), now, live_serials=live)[0])
ck("không truyền danh sách máy → giữ cách cũ (chưa kẹt)", not stuck(h, st, now)[0])
ck("đang nạp Odin 10 phút → chưa kẹt", not stuck(dict(h, t=now - 600), dict(st, phase="flash"), now, live_serials=live)[0])
# #314 (19:23 nhật ký thật): bo 3eb31d45ae2534 giữ lượt Odin ở « cứu máy » từ 17:2x → chặn mọi bo
h04 = {"pid": 13160, "serial": "3eb31d45ae2534", "t": now - 120 * 60}
st04 = {"phase": "rescue", "step_i": 2, "started": now - 125 * 60, "t": now - 20, "blockers": [],
        "msg": "Odin FAIL/treo — đang tự cứu máy bằng ROM gốc rồi thử lại (vòng 1/2)…"}
r04 = stuck(h04, st04, now, live_serials=live)
ck("#314: cứu máy giữ lượt 2 giờ → kẹt + được tắt cả Odin (⛔)", r04[0] and r04[1].startswith("⛔"))
ck("#314: cứu máy mới 5 phút → chưa kẹt", not stuck(dict(h04, t=now - 300), st04, now, live_serials=live)[0])
ck("#314: nạp Odin giữ lượt 45 phút → Odin treo (⛔)", stuck(dict(h04, t=now - 45 * 60), dict(st04, phase="flash"), now)[1].startswith("⛔"))
ck("#314: lý do ⛔ cho phép tắt dù Odin đang chạy", 'startswith("⛔")' in meth("_free_romtool_holder") and "force or not _odin_running()" in meth("_free_romtool_holder"))
ck("#314: Làm nhiều bo kiểm việc kẹt giữ lượt mỗi 60 giây", "_free_stuck_holder_once(rt_dir" in meth("_multi_loop") and ">= 60" in meth("_multi_loop"))

ck("_wait_romtool_turn truyền danh sách máy đang cắm", "live_serials=set(self.devices.keys())" in meth("_wait_romtool_turn"))
ck("ROM Tool chạy với --max-wait-s 3600 (1 giờ)", '"--max-wait-s", "3600"' in meth("_run_romtool_autoroot"))
ck("Tự làm hết dừng sau 2 giờ (không 3 giờ)", "2 * 3600" in meth("_auto_step") and "3 * 3600" not in meth("_auto_step"))
ck("cb-gen >= 2026121809", int(re.search(r"# cb-gen: (\d+)", CM).group(1)) >= 2026121809)

print("\nOK - 0 loi" if not fails else f"\nXX - {fails} loi")
raise SystemExit(1 if fails else 0)
