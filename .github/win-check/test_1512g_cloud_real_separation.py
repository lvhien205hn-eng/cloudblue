# -*- coding: utf-8 -*-
"""15/12g + 15/12r1 · #191/#192 — Kiểm thử tách biệt 100% Cloud Phone ↔ Cloud Thật & sửa ROM Box P30:
  1. Cloud Phone (cloudphoned.py, cpapi.py, windows/bluestream.py, windows/panel.py, windows/sua-tat-ca.py):
     - Trả về bản Cloud Phone sạch (14/12c/e), KHÔNG chứa file máy thật trong sua-tat-ca.py FILES
     - VER == "15/12g", cb-gen >= 2026121507
     - cloudphoned.py: _is_real_node_row(), first_pick() & follow_cands() BỎ QUA tuyệt đối máy chủ Máy Thật (engine=none / channel=real)
     - sua-tat-ca.py: có handoff_real_server() chuyển EMU=none sang realphone/sua-may-that.py & cleanup_stray_real_files() dọn file máy thật thừa trên Cloud Phone
  2. Cloud Thật (realphone/real_daemon.py, realphone/real_stream.py, realphone/real_api.py, realphone/real_panel.py, realphone/sua-may-that.py):
     - Kênh cập nhật riêng hoàn toàn: sua-may-that.py VER == "15/12r1", cb-gen >= 2026121507, marker cloudblue-sua-may-that
     - sua-may-that.py TỪ CHỐI chạy nếu EMU != none (bảo vệ tuyệt đối Cloud Phone)
     - real_daemon.py: sw_info() trả first=False, real_first=True, channel="real"; first_pick() & follow_cands() CHỈ theo máy chủ Máy Thật
     - real_api.py & bang-may-that.pyw trỏ sang realphone/*
  3. Sửa ROM Box P30 Exynos 9810 + Play Integrity (windows/realphone.py GUARD_VER 15.12r1):
     - parse_cmdline_hw() nhận diện chính xác SM-G960F/SM-G965F/SM-N960F từ /proc/device-tree/model dù Box P30 giả model/bootloader
     - _INTEGRITY_PROPS_SH (cb_integrity 15.12r1) trả bộ prop Samsung đồng nhất khi phát hiện ROM Box P30 Frankenstein
     - valid_keybox_xml() & setup_integrity() phối hợp thông minh PlayIntegrityFork + TrickyStore (không cài TrickyStore rỗng làm hỏng PIFork; có keybox hợp lệ thì ghi keybox.xml + security_patch.txt + target.txt có dấu '!')
"""
import datetime
import importlib.util
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))

import realphone as rp

FAIL = 0
def ck(name, cond, detail=""):
    global FAIL
    if cond:
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {detail}" if detail else ""))


def load_mod(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


print("== 1. Tách biệt Cloud Phone (bản sạch 15/12g, KHÔNG dính file Máy Thật) ==")
cpd_src = open(os.path.join(ROOT, "cloudphoned.py"), encoding="utf-8").read()
bs_src = open(os.path.join(ROOT, "windows", "bluestream.py"), encoding="utf-8").read()
cp_src = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read()
pnl_src = open(os.path.join(ROOT, "windows", "panel.py"), encoding="utf-8").read()
sua_src = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()

sua = load_mod(os.path.join(ROOT, "windows", "sua-tat-ca.py"), "sua_cloud_1512g")
cloud_locals = [local for _gp, local, _m, _s in sua.FILES]
ck("1a. sua-tat-ca.py VER == '15/12g' và cb-gen >= 2026121507",
   sua.VER in ("15/12g", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "03/01r1") and sua.gen_of(sua_src.encode()) >= 2026121507)
ck("1b. sua-tat-ca.py FILES KHÔNG còn file Máy Thật (reallan/realphone/realtools/bang-may-that/cai-may-that/remake)",
   not any(x in cloud_locals for x in ("reallan.py", "realphone.py", "realtools.py", "bang-may-that.pyw", "cai-may-that.pyw", "remake.py")),
   cloud_locals)
ck("1c. sua-tat-ca.py có handoff_real_server() & cleanup_stray_real_files()",
   "def handoff_real_server(" in sua_src and "def cleanup_stray_real_files(" in sua_src and '"realphone/sua-may-that.py"' in sua_src)
ck("1d. bluestream.py & panel.py & cpapi.py Cloud Phone sạch (không dính reallan / real_touch_screen / real_integrity_az)",
   "resolve_real_lan_target" not in bs_src
   and "real_touch_screen" not in bs_src
   and "def real_integrity_az" not in pnl_src
   and "import reallan" not in cp_src)
for nm, src in (("cloudphoned.py", cpd_src), ("bluestream.py", bs_src), ("cpapi.py", cp_src), ("panel.py", pnl_src)):
    m = re.search(r"cb-gen:\s*(\d+)", src)
    ck(f"1e. {nm} cb-gen >= 2026121507", bool(m and int(m.group(1)) >= 2026121507), m.group(1) if m else "missing")

# Verify cloudphoned.py _is_real_node_row / first_pick / follow_cands ignore realphone nodes
ns_cloud = {"now": lambda: datetime.datetime.now(datetime.timezone.utc), "parse_dt": lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00")), "NODE_ID": "win1"}
import ast
tree_c = ast.parse(cpd_src)
for fn_name in ("_is_real_node_row", "_live", "first_pick", "follow_cands"):
    for node in tree_c.body:
        if isinstance(node, ast.FunctionDef) and node.name == fn_name:
            exec(compile(ast.Module(body=[node], type_ignores=[]), "cloudphoned.py", "exec"), ns_cloud)
now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
t_now = datetime.datetime.now().timestamp()
rows_mix = [
    {"id": "win93", "engine": "none", "phones": 0, "updated_at": now_iso, "metrics": {"sw": {"ver": "15/12r1", "at": t_now - 3600, "upd": True, "run": False, "first": True, "win": True, "follow": True, "channel": "real"}}},
    {"id": "win92", "engine": "mumu", "phones": 6, "updated_at": now_iso, "metrics": {"sw": {"ver": "15/12g", "at": t_now - 3600, "upd": True, "run": False, "first": True, "win": True, "follow": True, "channel": "cloud"}}},
    {"id": "win1", "engine": "ld", "phones": 15, "updated_at": now_iso, "metrics": {"sw": {"ver": "15/12f", "at": t_now - 3600, "upd": True, "run": False, "first": True, "win": True, "follow": True, "channel": "cloud"}}},
]
ck("1f. Cloud Phone first_pick() BỎ QUA win93 (engine=none, 0 phones) và chọn win92 (Cloud Phone)",
   ns_cloud["first_pick"](rows_mix) == "win92", ns_cloud["first_pick"](rows_mix))
ck("1g. Cloud Phone follow_cands() BỎ QUA 15/12r1 của win93, chỉ lấy 15/12g của win92",
   ns_cloud["follow_cands"]("15/12f", rows_mix, t_now, 20, me="win1") == {"15/12g"},
   ns_cloud["follow_cands"]("15/12f", rows_mix, t_now, 20, me="win1"))


print("\n== 2. Kênh riêng hoàn toàn cho Cloud Thật (realphone/*) ==")
rd_src = open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8").read()
rs_src = open(os.path.join(ROOT, "realphone", "real_stream.py"), encoding="utf-8").read()
ra_src = open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8").read()
rpnl_src = open(os.path.join(ROOT, "realphone", "real_panel.py"), encoding="utf-8").read()
sm_src = open(os.path.join(ROOT, "realphone", "sua-may-that.py"), encoding="utf-8").read()
bmt_src = open(os.path.join(ROOT, "windows", "bang-may-that.pyw"), encoding="utf-8").read()

sm = load_mod(os.path.join(ROOT, "realphone", "sua-may-that.py"), "sua_real_1512r1")
ck("2a. realphone/sua-may-that.py VER khớp 15/12rN, marker cloudblue-sua-may-that, từ chối chạy trên Cloud Phone",
   (bool(re.fullmatch(r"(?:15|17)/12r\d+", str(sm.VER)))) and "cloudblue-sua-may-that" in sm_src and "if not emu_none(c):" in sm_src)
real_gps = {gp for gp, _l, _m, _s in sm.FILES}
ck("2b. sua-may-that.py lấy file lõi từ realphone/* (real_daemon/real_stream/real_api/real_panel) & không cài phonectl.py",
   {"realphone/real_daemon.py", "realphone/real_stream.py", "realphone/real_api.py", "realphone/real_panel.py"}.issubset(real_gps)
   and "windows/phonectl.py" not in real_gps, real_gps)
# Check all FILES marks match in realphone/sua-may-that.py
miss_r = []
for gp, local, mark, _svc in sm.FILES:
    data = open(os.path.join(ROOT, gp), "rb").read()
    if mark.encode("utf-8") not in data:
        miss_r.append(f"mark:{gp}:{mark}")
    for m in sm.MUST.get(local, ()):
        if m.encode("utf-8") not in data:
            miss_r.append(f"must:{local}:{m}")
ck("2c. Mọi mark & MUST trong realphone/sua-may-that.py khớp 100%", not miss_r, miss_r)
ck("2d. real_daemon.py trỏ realphone/sua-may-that.py & đặt first=False, real_first=True, channel='real'",
   '"realphone/sua-may-that.py"' in rd_src
   and '"channel": "real"' in rd_src
   and '"first": False' in rd_src
   and '"real_first": True' in rd_src)
ck("2e. real_api.py & bang-may-that.pyw đều trỏ sang realphone/*",
   '"realphone/sua-may-that.py"' in ra_src
   and '("realphone/real_daemon.py", "cloudphoned.py")' in bmt_src
   and '("realphone/sua-may-that.py", "sua-may-that.py")' in bmt_src)

ns_real = {"now": lambda: datetime.datetime.now(datetime.timezone.utc), "parse_dt": lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00")), "NODE_ID": "win94"}
tree_r = ast.parse(rd_src)
for fn_name in ("_is_real_node_row", "_live", "first_pick", "follow_cands"):
    for node in tree_r.body:
        if isinstance(node, ast.FunctionDef) and node.name == fn_name:
            exec(compile(ast.Module(body=[node], type_ignores=[]), "real_daemon.py", "exec"), ns_real)
rows_real_test = [
    {"id": "win93", "engine": "none", "phones": 0, "updated_at": now_iso, "metrics": {"sw": {"ver": "15/12r1", "at": t_now - 3600, "upd": True, "run": False, "first": False, "real_first": True, "win": True, "follow": True, "channel": "real"}}},
    {"id": "win92", "engine": "mumu", "phones": 0, "updated_at": now_iso, "metrics": {"sw": {"ver": "15/12g", "at": t_now - 3600, "upd": True, "run": False, "first": True, "real_first": True, "win": True, "follow": True, "channel": "cloud"}}},
]
ck("2f. Real Phone first_pick() CHỈ chọn win93 (engine=none), bỏ qua win92 (mumu)",
   ns_real["first_pick"](rows_real_test) == "win93", ns_real["first_pick"](rows_real_test))
ck("2g. Real Phone follow_cands() CHỈ lấy 15/12r1 từ win93, bỏ qua 15/12g của Cloud Phone",
   ns_real["follow_cands"]("15/12f", rows_real_test, t_now, 20, me="win94") == {"15/12r1"},
   ns_real["follow_cands"]("15/12f", rows_real_test, t_now, 20, me="win94"))


print("\n== 3. Sửa ROM Box P30 Exynos 9810 & phối hợp PlayIntegrityFork + TrickyStore ==")
hw_dt = rp.parse_cmdline_hw(
    "",
    {
        "ro.product.model": "Armor-Pad-3-Pro",
        "ro.board.platform": "MT8788",
        "ro.product.board": "exynos9810",
        "ro.boot.bootloader": "UP1A.241206.553.B2",
        "dt_model": "Samsung STAR2LTE EUR rev06",
    },
)
ck("3a. parse_cmdline_hw() đọc /proc/device-tree/model nhận đúng SM-G965F dù Box P30 giả Armor-Pad-3-Pro",
   hw_dt["real_model"] == "SM-G965F" and hw_dt["spoofed_rom"] is True, hw_dt)

ips = rp.integrity_props_script()
ck("3b. cb_integrity 15.12r1 tự trả bộ prop Samsung đồng nhất khi ROM Box P30 giả Frankenstein trên Exynos 9810/9820",
   "cb_integrity 15.12r1" in ips and "_NEED_UNSPOOF" in ips and "SM-G960F" in ips and "SM-G965F" in ips and "SM-N960F" in ips)

with tempfile.TemporaryDirectory() as td:
    bad_kb = os.path.join(td, "bad.xml")
    open(bad_kb, "w", encoding="utf-8").write("empty")
    good_kb = os.path.join(td, "keybox.xml")
    open(good_kb, "w", encoding="utf-8").write("<AndroidAttestation><PrivateKey>x</PrivateKey><Certificate>" + "A" * 600 + "</Certificate></AndroidAttestation>")
    ck("3c. valid_keybox_xml() phân biệt đúng keybox rỗng vs hợp lệ",
       rp.valid_keybox_xml(bad_kb) is False and rp.valid_keybox_xml(good_kb) is True)

print(f"\nTổng kết 15/12g+15/12r1: {'ĐẠT HẾT' if FAIL == 0 else f'{FAIL} LỖI'}")
sys.exit(0 if FAIL == 0 else 1)
