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
for fn in ("_BOX_HUMAN_CODES", "romtool_holder_stuck"):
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
ck("đang nạp Odin → không bao giờ kẹt", not stuck(h, dict(st, phase="flash"), now, live_serials=live)[0])

ck("_wait_romtool_turn truyền danh sách máy đang cắm", "live_serials=set(self.devices.keys())" in meth("_wait_romtool_turn"))
ck("ROM Tool chạy với --max-wait-s 3600 (1 giờ)", '"--max-wait-s", "3600"' in meth("_run_romtool_autoroot"))
ck("Tự làm hết dừng sau 2 giờ (không 3 giờ)", "2 * 3600" in meth("_auto_step") and "3 * 3600" not in meth("_auto_step"))
ck("cb-gen >= 2026121809", int(re.search(r"# cb-gen: (\d+)", CM).group(1)) >= 2026121809)

print("\nOK - 0 loi" if not fails else f"\nXX - {fails} loi")
raise SystemExit(1 if fails else 0)
