# -*- coding: utf-8 -*-
"""15/12c · #188/#189 — Kiểm thử máy thật Box P30 LAN kết nối phát hình khi đã rút USB (KHÔNG đụng CloudPhone):
  1. windows/bluestream.py KHÔNG còn tham chiếu biến HOME chưa định nghĩa (AST check).
  2. resolve_real_lan_target(): đọc đúng logs/real-lan-map.json theo thư mục B/home → dịch serial thật sang ip:5555.
  3. resolve_real_lan_target(): dự phòng đọc lan_ip/eth0 từ real_devices.info khi file map chưa có bản ghi.
  4. resolve_real_lan_target(): giữ nguyên serial USB nếu map ghi via=usb hoặc info không phải LAN; giữ nguyên ip:port.
  5. _wake_real_admin_bg(): dùng ADB/B (không dùng HOME / shutil chưa import), tự adb connect nếu là LAN ip:port.
  6. authorize(): cả luồng rd_<uuid> (Admin) lẫn real_device (khách thuê) đều gọi resolve_real_lan_target & lưu real_serial.
  7. _first_video() & _reserial(): tự đọc lại map LAN/USB cho máy thật nếu đổi IP DHCP / chuyển USB↔LAN.
  8. blueroblox-site/play.html (web-3.69): Admin mở ?rd=<id> đọc qua RPC admin_real_state (tránh lỗi 403 SELECT real_devices).
  9. sua-tat-ca.py (15/12c) + guard/check.py: số đời ≥ 2026121503 & MUST có resolve_real_lan_target.
"""
import ast
import importlib.util
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BS_PATH = os.path.join(ROOT, "realphone", "real_stream.py")
PLAY_PATH = os.path.join(ROOT, "blueroblox-site", "play.html")
SUA_PATH = os.path.join(ROOT, "realphone", "sua-may-that.py")
GUARD_PATH = os.path.join(ROOT, ".github", "guard", "check.py")

bs_src = open(BS_PATH, encoding="utf-8").read()
play_src = open(PLAY_PATH, encoding="utf-8").read()
sua_src = open(SUA_PATH, encoding="utf-8").read()
guard_src = open(GUARD_PATH, encoding="utf-8").read()

FAIL = 0
def ck(name, cond, detail=""):
    global FAIL
    if cond:
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {detail}" if detail else ""))


print("== 1. AST & nguồn windows/bluestream.py (không còn NameError HOME) ==")
tree = ast.parse(bs_src)
home_loads = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "HOME" and isinstance(n.ctx, ast.Load)]
ck("1a. bluestream.py KHÔNG còn bất kỳ tham chiếu biến HOME chưa định nghĩa nào", not home_loads, f"HOME loads at {home_loads}")

shutil_loads = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "shutil" and isinstance(n.ctx, ast.Load)]
ck("1b. bluestream.py KHÔNG còn gọi shutil chưa import", not shutil_loads, f"shutil loads at {shutil_loads}")

m_gen_bs = re.search(r"cb-gen:\s*(\d+)", bs_src)
ck("1c. bluestream.py cb-gen >= 2026121503", bool(m_gen_bs and int(m_gen_bs.group(1)) >= 2026121503), m_gen_bs.group(0) if m_gen_bs else "missing")

ck("1d. authorize() cả 2 nhánh rd_<uuid> và real_device đều gọi resolve_real_lan_target & lưu real_serial",
   bs_src.count("resolve_real_lan_target(d[\"serial\"], d.get(\"info\"))") >= 2
   and '"real_serial": d["serial"]' in bs_src
   and 'p["real_serial"] = d["serial"]' in bs_src)

ck("1e. _first_video() & _reserial() tự đọc lại map LAN/USB cho máy thật",
   "resolve_real_lan_target(rsr)" in bs_src
   and "máy thật đổi địa chỉ ADB" in bs_src)

ck("1f. _wake_real_admin_bg() hỗ trợ nối ADB LAN trước khi gửi lệnh đánh thức",
   'if ":" in tgt:' in bs_src and '[adb_exe, "connect", tgt]' in bs_src)


print("\n== 2. Thực thi trực tiếp resolve_real_lan_target() với real-lan-map.json & info ==")
# Nạp hàm resolve_real_lan_target từ bluestream.py (chỉ lấy hàm để không khởi tạo môi trường server)
ns = {"os": os, "sys": sys, "re": re, "json": json, "B": os.path.join(ROOT, "windows")}
fn_node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "resolve_real_lan_target")
mod_ast = ast.Module(body=[fn_node], type_ignores=[])
exec(compile(mod_ast, BS_PATH, "exec"), ns)
# Cho phép import reallan từ windows/
ns["__file__"] = BS_PATH
resolve_fn = ns["resolve_real_lan_target"]

with tempfile.TemporaryDirectory() as tmp:
    os.makedirs(os.path.join(tmp, "logs"), exist_ok=True)
    map_f = os.path.join(tmp, "logs", "real-lan-map.json")
    with open(map_f, "w", encoding="utf-8") as f:
        json.dump({
            "v": 1,
            "by_serial": {
                "89da3f0f0305d5": {"target": "192.168.1.164:5555", "via": "lan", "ip": "192.168.1.164", "port": 5555},
                "USBONLY123456": {"target": "USBONLY123456", "via": "usb"},
            },
            "by_target": {"192.168.1.164:5555": "89da3f0f0305d5"},
        }, f)

    r1 = resolve_fn("89da3f0f0305d5", None, home=tmp)
    ck("2a. Dịch serial LAN từ real-lan-map.json -> 192.168.1.164:5555", r1 == "192.168.1.164:5555", f"got {r1!r}")

    r2 = resolve_fn("USBONLY123456", json.dumps({"via": "lan", "lan_ip": "192.168.1.99"}), home=tmp)
    ck("2b. Máy đang có bản ghi via=usb trong map -> giữ nguyên serial USB (không bị info cũ đè)", r2 == "USBONLY123456", f"got {r2!r}")

    r3 = resolve_fn("4ae950c3e703bc", json.dumps({"via": "lan", "lan_ip": "192.168.1.166", "adb_tcp_port": 5555}), home=tmp)
    ck("2c. Dự phòng đọc real_devices.info khi file map chưa có serial -> 192.168.1.166:5555", r3 == "192.168.1.166:5555", f"got {r3!r}")

    r4 = resolve_fn("4ae950c3e703bc", {"via": "usb", "lan_ip": ""}, home=tmp)
    ck("2d. Máy chưa có trong map & info via=usb -> giữ nguyên serial", r4 == "4ae950c3e703bc", f"got {r4!r}")

    r5 = resolve_fn("192.168.1.170:5555", None, home=tmp)
    ck("2e. Truyền sẵn ip:port -> giữ nguyên", r5 == "192.168.1.170:5555", f"got {r5!r}")


print("\n== 3. blueroblox-site/play.html (web-3.69) ==")
ck("3a. play.html có VER web-3.69+", 'const VER = "web-3.69"' in play_src or 'const VER = "web-3.70"' in play_src or 'const VER = "web-3.71"' in play_src or 'const VER = "web-3.72"' in play_src or 'const VER = "web-3.73"' in play_src or 'const VER = "web-3.74"' in play_src or 'const VER = "web-3.75"' in play_src or 'const VER = "web-3.76"' in play_src or 'const VER = "web-3.77"' in play_src or 'const VER = "web-3.78"' in play_src or 'const VER = "web-3.79"' in play_src)
ck("3b. play.html ?rd=<id> đọc qua RPC admin_real_state trước để tránh lỗi 403 SELECT real_devices",
   'sb.rpc("admin_real_state")' in play_src
   and 'stR.v.data.devices.find(' in play_src)


print("\n== 4. sua-tat-ca.py (15/12c) & guard/check.py ==")
m_gen_sua = re.search(r"cb-gen:\s*(\d+)", sua_src)
ck("4a. sua-tat-ca.py VER = 15/12c & cb-gen >= 2026121503 & MUST có resolve_real_lan_target",
   ('VER = "15/12c"' in sua_src or 'VER = "15/12d"' in sua_src or 'VER = "15/12e"' in sua_src or 'VER = "15/12f"' in sua_src or 'VER = "15/12r1"' in sua_src or 'VER = "15/12r2"' in sua_src or 'VER = "17/12r3"' in sua_src or 'VER = "17/12r4"' in sua_src or 'VER = "17/12r5"' in sua_src or 'VER = "17/12r6"' in sua_src or 'VER = "17/12r7"' in sua_src or 'VER = "17/12r9"' in sua_src or 'VER = "17/12r11"' in sua_src or 'VER = "17/12r12"' in sua_src or 'VER = "17/12r13"' in sua_src or 'VER = "17/12r14"' in sua_src or 'VER = "17/12r15"' in sua_src or 'VER = "17/12r16"' in sua_sr or 'VER = "19/12r1"' in sua_src or 'VER = "19/12r2"' in sua_src or 'VER = "19/12r3"' in sua_src or 'VER = "19/12r4"' in sua_src or 'VER = "19/12r5"' in sua_src or 'VER = "19/12r1"' in sua_src)
   and bool(m_gen_sua and int(m_gen_sua.group(1)) >= 2026121503)
   and '"def resolve_real_lan_target("' in sua_src)
ck("4b. guard/check.py MUST['windows/bluestream.py'] có resolve_real_lan_target",
   '"def resolve_real_lan_target("' in guard_src)


if FAIL:
    print(f"\n✗ FAILED ({FAIL} kiểm tra hỏng)")
    sys.exit(1)
print("\n✓ ALL 15/12c REAL-PHONE LAN STREAMING TESTS PASSED!")
