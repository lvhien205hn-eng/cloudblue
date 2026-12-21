# -*- coding: utf-8 -*-
"""15/12r2 · #193 — Kiểm thử Auto-Click 24/7 chạy ngầm & full chức năng Cloud Thật như Cloud Phone (KHÔNG đụng Cloud Phone):
  1. Web (blueroblox-site/play.html web-3.70 & index.html):
     - apiAt() nằm ở scope ngoài TRƯỚC macroApi() (hết ReferenceError khiến Auto-Click 24/7 & Canh hình 24/7 rơi về chạy cục bộ / dừng khi thoát app)
     - Admin mở trực tiếp máy thật (?rd=) bỏ qua bảng chọn cloud_phones khi bấm chạy Auto-Click & Canh hình
     - Mở lại Tăng FPS (30/60 FPS đổi nóng qua /display) và Clone tab cho máy thật
     - index.html: thẻ máy thật hiện đủ nút 🔓 Root & 🌐 Proxy kể cả khi stream_url còn trống
  2. Máy chủ Cloud Thật (realphone/real_api.py, realphone/real_daemon.py, realphone/sua-may-that.py):
     - _real_adb_target() có dự phòng LAN IP từ real_devices.info khi file map chưa có
     - _macro_screen_wh() trên RealSerial ưu tiên dumpsys window displays (nhanh, chuẩn Samsung 1080x2220/2220x1080, không lỗi SIGPIPE/FLAG_SECURE)
     - _macro_alive() hỗ trợ cả đơn cloud_phones lẫn Admin trực tiếp rd_<uuid>
     - _macro_wake_real() + _macro_input() (fallback su -c) + _macro_grab_raw() (fallback screencap -p)
     - /display đổi FPS nóng không đè wm size & bỏ sb_patch với admin_direct; /gps dùng cmd appops; /clone mở fw.max_users; /rotate áp wm user-rotation; push_obb đẩy thẳng
     - real_daemon.py: ghi stream_url=BASE khi giao/gia hạn máy thật & không cho máy đang bận macro ngủ
     - sua-may-that.py: VER == '15/12r2', state_begin() nhận bàn giao PID từ tiến trình cha sua-tat-ca.py (os.getppid())
  3. App Android (ControlActivity.java, MacroTool.java, RealPhone.java):
     - fpsCan()/setFps() hỗ trợ đổi FPS nóng cho máy thật; MacroTool báo rõ khi phải chạy tạm cục bộ
"""
import ast
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FAIL = 0
def ck(name, cond, detail=""):
    global FAIL
    if cond:
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {detail}" if detail else ""))


print("== 1. Kiểm thử Web play.html (web-3.70) & index.html ==")
play_src = open(os.path.join(ROOT, "blueroblox-site", "play.html"), encoding="utf-8").read()
idx_src = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()

pos_apiAt = play_src.find("async function apiAt(")
pos_macroApi = play_src.find("async function macroApi(")
pos_mc = play_src.find("const MC = (() => {")
ck("1a. play.html VER == 'web-3.70'", ('const VER = "web-3.70";' in play_src or 'const VER = "web-3.71";' in play_src or 'const VER = "web-3.72";' in play_src or 'const VER = "web-3.73";' in play_src or 'const VER = "web-3.74";' in play_src or 'const VER = "web-3.75";' in play_src or 'const VER = "web-3.76";' in play_src or 'const VER = "web-3.77";' in play_src or 'const VER = "web-3.78";' in play_src or 'const VER = "web-3.79";' in play_src))
ck("1b. apiAt() khai báo ở scope ngoài TRƯỚC macroApi() và TRƯỚC const MC (hết ReferenceError)",
   0 < pos_apiAt < pos_macroApi < pos_mc,
   f"apiAt={pos_apiAt}, macroApi={pos_macroApi}, MC={pos_mc}")
ck("1c. Không còn apiAt() trùng bên trong IIFE MC",
   play_src.count("async function apiAt(") == 1,
   f"count={play_src.count('async function apiAt(')}")
ck("1d. Admin ?rd= không bị bảng chọn cloud_phones che ở playStart & imgToggle",
   'P.kind !== "pc" && P.kind !== "rd" && sb' in play_src and 'if (sb && P.kind !== "rd")' in play_src)
ck("1e. Mở khoá Clone tab & Tăng FPS (30/60) cho máy thật trên play.html",
   'body.realm #menu [data-a="clone"]' not in play_src
   and 'body.realm #menu [data-a="fps"]' not in play_src
   and 'api(id + "/display", { json: { fps: v } })' in play_src)
ck("1f. index.html: thẻ máy thật luôn hiện nút Root & Proxy kể cả khi stream_url=null",
   'const lk = run && (!!p.stream_url || rl);' in idx_src)

# Kiểm cú pháp JS trong play.html bằng node nếu có
try:
    scripts = re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", play_src, re.S | re.I)
    main_js = max(scripts, key=len)
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
        tf.write(main_js)
        tmp_js = tf.name
    try:
        r_node = subprocess.run(["node", "--check", tmp_js], capture_output=True, text=True, timeout=15)
        ck("1g. Cú pháp JavaScript trong play.html hợp lệ (node --check)",
           r_node.returncode == 0, (r_node.stderr or "")[:300])
    finally:
        os.unlink(tmp_js)
except FileNotFoundError:
    print("  (bỏ qua node --check vì môi trường không có node)")


print("\n== 2. Kiểm thử máy chủ Cloud Thật (real_api.py / real_daemon.py / sua-may-that.py) ==")
ra_src = open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8").read()
rd_src = open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8").read()
sm_src = open(os.path.join(ROOT, "realphone", "sua-may-that.py"), encoding="utf-8").read()

ck("2a. cb-gen của real_api / real_daemon / sua-may-that >= 2026121508",
   all(int(re.search(r"cb-gen:\s*(\d+)", s).group(1)) >= 2026121508 for s in (ra_src, rd_src, sm_src)))

# Thực thi trực tiếp các hàm thuần & logic từ real_api.py qua AST
tree = ast.parse(ra_src)
ns = {
    "re": re, "os": os, "json": json, "shlex": __import__("shlex"), "struct": __import__("struct"),
    "time": __import__("time"), "HOME": tempfile.gettempdir(), "NODE_ID": "win93",
    "REAL_BUSY_F": os.path.join(tempfile.gettempdir(), "cb_test_busy.json"),
    "reallan": None, "realtools": None, "_MACRO_LOCK": __import__("threading").Lock(), "_MACRO_JOBS": {},
}
for fn_name in ("RealSerial", "_rinfo_set", "_real_adb_target", "_macro_screen_wh", "_macro_alive", "_macro_input", "_macro_wake_real", "_macro_clear_busy_real"):
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == fn_name:
            exec(compile(ast.Module(body=[node], type_ignores=[]), "real_api.py", "exec"), ns)
ns["_rinfo_cache"] = {}

# 2b. _real_adb_target LAN IP fallback từ real_devices.info
ns["_rinfo_set"]("29b95621a1d1c9", {"via": "lan", "lan_ip": "192.168.1.142", "adb_tcp_port": 5555})
tgt_lan = ns["_real_adb_target"](ns["RealSerial"]("29b95621a1d1c9"))
ck("2b. _real_adb_target() tự ánh xạ sang 192.168.1.142:5555 từ real_devices.info khi thiếu file map",
   tgt_lan == "192.168.1.142:5555", tgt_lan)

# 2c. _macro_screen_wh() trên RealSerial ưu tiên dumpsys window displays (dọc & ngang Samsung Exynos 9810)
calls_wh = []
def fake_shell(port, cmd, timeout=10):
    calls_wh.append(cmd)
    if "dumpsys window displays" in cmd:
        return types.SimpleNamespace(returncode=0, stdout=b"    cur=2220x1080 app=2220x1080\n    mCurrentRotation=ROTATION_90\nPhysical size: 1080x2220\n", stderr=b"")
    return types.SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
ns["shell"] = fake_shell
ns["out"] = lambda r: ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace").strip()
ns["adb"] = lambda port, args, t=6: types.SimpleNamespace(returncode=1, stdout=b"", stderr=b"")
wh_land = ns["_macro_screen_wh"](ns["RealSerial"]("29b95621a1d1c9"))
ck("2c. _macro_screen_wh() trên máy thật đọc đúng 2220x1080 ngang từ dumpsys window displays (không dùng screencap|head)",
   wh_land == (2220, 1080) and any("dumpsys window displays" in c for c in calls_wh), (wh_land, calls_wh))

# 2d. _macro_alive() hỗ trợ Admin trực tiếp rd_<uuid>
rid_ok = "be4f7238-68e9-4f5e-9d43-c556a26c752e"
ns["sb_get"] = lambda path: [{"id": rid_ok, "node": "win93", "serial": "29b95621a1d1c9"}] if rid_ok in path else []
ns["on_node"] = lambda p: p.get("node") == "win93"
ns["is_locked"] = lambda p: False
ns["real_serial"] = lambda p: ns["RealSerial"]("29b95621a1d1c9")
ns["local_row"] = lambda p: None
ck("2d. _macro_alive() xác nhận đúng Admin trực tiếp rd_<uuid> trên cùng node & serial",
   ns["_macro_alive"]("rd_" + rid_ok, ns["RealSerial"]("29b95621a1d1c9")) is True
   and ns["_macro_alive"]("rd_" + rid_ok, ns["RealSerial"]("wrong_serial")) is False)

# 2e. _macro_input() tự thử lại qua su -c khi ROM chặn INJECT_EVENTS
inp_cmds = []
def fake_shell_sec(port, cmd, timeout=10):
    inp_cmds.append(cmd)
    if cmd.startswith("su -c"):
        return types.SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
    return types.SimpleNamespace(returncode=1, stdout=b"", stderr=b"java.lang.SecurityException: Injecting to another application requires INJECT_EVENTS permission")
ns["shell"] = fake_shell_sec
r_inp = ns["_macro_input"](ns["RealSerial"]("29b95621a1d1c9"), "input tap 500 800", 8)
ck("2e. _macro_input() tự fallback qua su -c khi shell bị SecurityException INJECT_EVENTS",
   r_inp.returncode == 0 and len(inp_cmds) == 2 and inp_cmds[1].startswith("su -c"), inp_cmds)

# 2f. Kiểm các cải tiến full chức năng máy thật trong real_api.py & real_daemon.py
ck("2f. real_api.py: /gps dùng cmd appops, /clone mở fw.max_users, /rotate áp wm user-rotation, /display bỏ wm size khi chỉ đổi FPS & bỏ sb_patch admin_direct, push_obb đẩy thẳng RealSerial",
   "cmd appops set com.android.shell android:mock_location allow" in ra_src
   and "setprop fw.max_users 10; setprop fw.show_multiuserui 1" in ra_src
   and "if p.get(\"real_device\") and realtools:" in ra_src
   and "if not p.get(\"admin_direct\"):" in ra_src
   and "if isinstance(port, RealSerial):\n                        r = push_sd(port, local_obb" in ra_src)
ck("2g. real_daemon.py: ghi stream_url=BASE khi giao/gia hạn máy thật & kiểm not _real_ext_busy(sr) trước khi dev.sleep()",
   '"stream_url": BASE' in rd_src and 'and not _real_ext_busy(sr):' in rd_src)

# 2h. sua-may-that.py: VER == 15/12r2 + state_begin() nhận bàn giao os.getppid()
spec = importlib.util.spec_from_file_location("sua_real_1512r2", os.path.join(ROOT, "realphone", "sua-may-that.py"))
sm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sm)
with tempfile.TemporaryDirectory() as td:
    sm.LOGS = td
    sm.STATE_F = os.path.join(td, "cap-nhat.json")
    sm.AUTO = True
    sm.NO_UPDATE = False
    sm.pid_alive = lambda pid: True
    # Giả lập sua-tat-ca.py (tiến trình cha os.getppid()) đang giữ khoá rồi gọi bàn giao sua-may-that.py
    sm.state_write({"running": {"ver": "15/12g", "start": int(__import__("time").time()), "auto": True, "pid": os.getppid()}})
    ok_ppid = sm.state_begin()
    # Tiến trình lạ khác (không phải pid hay ppid) vẫn bị chặn
    sm.state_write({"running": {"ver": "15/12r2", "start": int(__import__("time").time()), "auto": True, "pid": 99999991}})
    blk_other = sm.state_begin()
ck("2h. sua-may-that.py VER == '15/12r2' & state_begin() cho phép nhận bàn giao từ tiến trình cha (os.getppid) nhưng vẫn chặn tiến trình lạ",
   sm.VER == "15/12r2" and ok_ppid is True and blk_other is False, (sm.VER, ok_ppid, blk_other))


print("\n== 3. Kiểm thử đồng bộ App Android ==")
ca_src = open(os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "ControlActivity.java"), encoding="utf-8").read()
mt_src = open(os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "MacroTool.java"), encoding="utf-8").read()
rp_java = open(os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "RealPhone.java"), encoding="utf-8").read()
ck("3a. ControlActivity.java: mở fpsCan() cho máy thật & setFps() gọi /display cho máy thật",
   "private boolean fpsCan() { return !pc && id != null" in ca_src and 'pid + "/display"' in ca_src)
ck("3b. MacroTool.java: báo rõ cho người dùng khi server 24/7 lỗi phải chạy tạm cục bộ",
   "String lastErr = \"\";" in mt_src and "đang chạy tạm trên điện thoại (thoát app sẽ dừng)" in mt_src)
ck("3c. RealPhone.java: cập nhật limitsNote() phản ánh đúng full tính năng máy thật",
   "Auto-click 24/7, Root, Proxy, FPS" in rp_java)

print(f"\nTổng kết 15/12r2: {'ĐẠT HẾT' if FAIL == 0 else f'{FAIL} LỖI'}")
sys.exit(0 if FAIL == 0 else 1)
