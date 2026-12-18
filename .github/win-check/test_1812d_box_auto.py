# -*- coding: utf-8 -*-
"""18/12 · #289/#290 · Bo Box ROM giả tự A→Z (Tự làm hết) + hàng đợi Odin / gỡ việc cũ bị kẹt.
Kiểm bằng đọc mã nguồn + nạp các hàm thuần bằng exec (không mở Tk, không thiết bị)."""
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
        if isinstance(n, (ast.FunctionDef, ast.Assign)):
            if isinstance(n, ast.FunctionDef) and n.name == fn:
                return ast.get_source_segment(CM, n)
            if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == fn for t in n.targets):
                return ast.get_source_segment(CM, n)
    return ""


def meth(fn):
    for n in ast.walk(TREE):
        if isinstance(n, ast.FunctionDef) and n.name == fn:
            return ast.get_source_segment(CM, n) or ""
    return ""


env = {"re": re, "os": os, "time": time}
for fn in ("_BOX_HUMAN_CODES", "box_target_model", "is_box_spoofed", "box_auto_next", "RESCUE_STUCK_S", "FLASH_STUCK_S", "romtool_holder_stuck"):
    s = top(fn)
    ck(f"có {fn}", bool(s))
    exec(s, env)

SF = {"model": "SM-G965F", "csc_goi_y": "XXV", "source": "board:star2lte"}
box = {"serial": "29b95621a1d1c9", "model": "Armor Pad 3 Pro", "usb_state": "device", "rooted": False,
       "stock_fw": SF, "db": {"id": 1, "status": "ready"}}
real_s9 = dict(box, model="SM-G965F")

ck("mã máy thật = SM-G965F", env["box_target_model"](box) == "SM-G965F")
ck("bo 'Armor Pad 3 Pro' là ROM giả", env["is_box_spoofed"](box))
ck("S9+ thật (SM-G965F) không phải ROM giả", not env["is_box_spoofed"](real_s9))
ck("không có gợi ý ROM → không đoán bừa", not env["is_box_spoofed"](dict(box, stock_fw={})))
ck("spoofed_rom=True từ ROM Tool → ROM giả", env["is_box_spoofed"](dict(real_s9, spoofed_rom=True)))

nx = env["box_auto_next"]
ck("chưa có ROM → rom", (nx(box, False) or ("",))[0] == "rom")
ck("#335 có ROM → nạp ROM gốc TRƯỚC (stock, KHÔNG Magisk), root sau", (nx(box, True) or ("",))[0] == "stock")
ck("đã root → luồng thường", nx(dict(box, rooted=True), True) is None)
ck("S9+ thật → luồng thường", nx(real_s9, True) is None)
ck("đang thuê → manual", (nx(dict(box, db={"status": "rented"}), True) or ("",))[0] == "manual")
ck("nối LAN → manual (về USB)", (nx(dict(box, via="lan"), True) or ("",))[0] == "manual")
ck("không ở trạng thái device → None", nx(dict(box, usb_state="unauthorized"), True) is None)

stuck = env["romtool_holder_stuck"]
now = 1_000_000.0
h = {"pid": 7020, "serial": "eba9f524ce4477", "t": now - 40 * 60}
st_wait = {"phase": "wait", "step_i": 0, "blockers": [{"code": "locked"}, {"code": "rom"}], "started": now - 40 * 60, "t": now - 2}
ck("chờ mở khoá 40 phút → kẹt", stuck(h, st_wait, now)[0])
ck("chờ mở khoá mới 3 phút → chưa kẹt", not stuck(h, dict(st_wait, started=now - 180), now)[0])
ck("đang tải ROM (rom_dl) → không kẹt (xếp hàng)",
   not stuck(h, dict(st_wait, blockers=[{"code": "rom_dl"}]), now)[0])
ck("ĐANG NẠP ODIN → KHÔNG BAO GIỜ kẹt", not stuck(h, {"phase": "flash", "t": now - 3600, "need_hardware": True}, now)[0])
ck("cứu máy (rescue) mới giữ lượt 10 phút → không kẹt", not stuck(dict(h, t=now - 600), {"phase": "rescue", "t": now - 3600}, now)[0])
ck("#314: cứu máy giữ lượt 40 phút → kẹt (⛔)", stuck(h, {"phase": "rescue", "t": now - 30}, now)[1].startswith("⛔"))
ck("need_hardware → kẹt", stuck(h, {"phase": "err", "need_hardware": True, "t": now}, now)[0])
ck("trạng thái không cập nhật 15 phút → kẹt", stuck(h, {"phase": "prepare_ap", "t": now - 900, "started": now - 950}, now)[0])
ck("không có tệp trạng thái, khoá 40 phút → kẹt", stuck(h, {}, now)[0])
ck("không có tệp trạng thái, khoá 5 phút → chưa", not stuck(dict(h, t=now - 300), {}, now)[0])

au = meth("_auto_step")
ck("#335 _auto_step: act stock → _box_stock_auto (allow_box, KHÔNG Magisk), chỉ 1 lần",
   'if act == "stock":' in au and "self._box_stock_auto(sr, info, box_tm)" in au and 'a["stock_tried"] = True' in au)
_bs = CM[CM.index("    def _box_stock_auto("):]
_bs = _bs[:_bs.index("\n    def ", 10)]
ck("#335 _box_stock_auto nạp 4 tệp gốc trong kho: allow_box=True, require_relock=False, không gọi ROM Tool root",
   "allow_box=True" in _bs and "require_relock=False" in _bs and "_run_romtool_autoroot" not in _bs and "--auto-headless" not in _bs)
ck("_auto_step ưu tiên box_auto_next", "box_auto_next(info, rom_ok)" in au and "bx if bx else auto_next_step" in au)
ck("_auto_step root bo ROM giả gọi thẳng ROM Tool", "self._run_romtool_autoroot(sr, info)" in au)
ck("_auto_step rom dùng mã máy thật", 'model = box_tm or info.get("model")' in au)
ck("act_auto hỏi xác nhận 1 lần cho bo ROM giả", "is_box_spoofed(_inf0)" in meth("act_auto"))
ck("_sel_model trả mã máy thật", "box_target_model(info)" in meth("_sel_model"))

rr = meth("_run_romtool_autoroot")
ck("chờ lượt Odin trước khi chạy ROM Tool", rr.index("_free_stuck_holder_once") < rr.rindex("\"--auto-headless\""))
ck("truyền --repo khi có ROM_REPO", '"--repo", rr' in rr)
wt = meth("_wait_romtool_turn")
ck("đợi lượt: huỷ được khi đang chờ", "os.path.exists(cancel_path)" in wt)
ck("đợi lượt: gỡ việc kẹt", "_free_romtool_holder" in wt)
fr = meth("_free_romtool_holder")
ck("gỡ việc kẹt: tạo .cancel trước", ".cancel" in fr and fr.index(".cancel") < fr.index("taskkill"))
ck("gỡ việc kẹt: chỉ tắt python; Odin đang chạy thì chỉ tắt khi kẹt ⛔ (cứu máy / Odin treo)", 'img.startswith("python") and (force or not _odin_running())' in fr)
ck("cb-gen >= 2026121806", int(re.search(r"# cb-gen: (\d+)", CM).group(1)) >= 2026121806)
fd = meth("_fus_download")
ck("_fus_download gọi fus.py download --serial --repo, kiểm rom_present, dừng được (kill)",
   all(x in fd for x in ('"fus.py"', '"download"', '"--serial"', '"--repo"', "rom_present", "kill")))
ck("_auto_step thử FUS 1 lần (fus_tried) trước khi chờ zip", "fus_tried" in au and "_fus_download(" in au
   and au.index("_fus_download(") < au.index("_rom_import_now("))

print("\nOK - 0 loi" if not fails else f"\nXX - {fails} loi")
raise SystemExit(1 if fails else 0)
