# -*- coding: utf-8 -*-
"""14/12d · #149 TÍCH HỢP LAN CHO BOX P30 (CloudBlue Máy Thật):
  1. windows/reallan.py:
     - lọc sạch giả lập cục bộ (127.0.0.1 / localhost / emulator-* / qemu=1) · nhận đủ Box P30 LAN (a.b.c.d:5555)
     - parse_ipconfig / parse_arp / parse_range_spec / expand_targets (CIDR, range, single IP, bỏ IP chính mình & adapter ảo)
     - list_unified: ánh xạ bền vững Serial phần cứng (ro.serialno) ↔ IP:5555 · đổi IP DHCP giữ nguyên 1 serial ·
       gộp trùng khi máy nối cả USB + LAN · tách riêng khi ROM box trùng serial giả (dùng MAC eth0) · dọn LAN offline
     - resolve_target đọc logs/real-lan-map.json · enable_phone_lan_adb bật tcpip 5555 + cờ /data/adb/cb_lan_adb · save_lan_conf
  2. windows/realphone.py (cbguard 14.12d):
     - keep_lan_adb tự mở cổng ADB TCP 5555 khi có eth0/usb0 hoặc /data/adb/cb_lan_adb (chạy thật bằng sh)
     - usb_fix bỏ qua không reset USB khi đang ở chế độ Box P30 OTG/LAN (không làm rớt mạng dây OTG)
  3. Tích hợp vào cloudphoned.py, cpapi.py, windows/bluestream.py, windows/maythat.py, windows/cai-may-that.pyw,
     windows/bang-may-that.pyw, windows/sua-tat-ca.py, windows/setup.ps1, .github/guard/check.py.
Chạy: python3 .github/win-check/test_1412d_p30lan.py — KHÔNG chạm mạng / điện thoại thật."""
import ast
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WIN = os.path.join(ROOT, "windows")
sys.path.insert(0, WIN)
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:500])


def rd(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8-sig") as f:
        return f.read()


import reallan as rl  # noqa: E402
import realphone as rp  # noqa: E402

# ============================================================== 1. Phân loại ID & cấu hình LAN
print("1. reallan — lọc giả lập / nhận diện Box P30 LAN / mở rộng dải IP")
ck("lọc tuyệt đối giả lập cục bộ (127.0.0.1 / localhost / [::1] / emulator-)",
   all(rl.is_emu_id(x) and not rl.is_real_adb_id(x) for x in ("127.0.0.1:16384", "localhost:5555", "[::1]:5555", "emulator-5554", "0.0.0.0:5555")))
ck("nhận cả USB serial và Box P30 LAN IP:port",
   rl.is_real_adb_id("R58M24VYL5W") and not rl.is_lan_target("R58M24VYL5W")
   and rl.is_real_adb_id("192.168.1.50:5555") and rl.is_lan_target("192.168.1.50:5555")
   and rl.is_lan_target("10.0.5.20:5556") and not rl.is_lan_target("127.0.0.1:5555"))
ck("safe_filename_id đổi dấu ':' thành '_' (không lỗi trên Windows)",
   rl.safe_filename_id("192.168.1.50:5555") == "192.168.1.50_5555")
ck("is_valid_hw_serial loại serial giả (0123456789ABCDEF / unknown / toàn 0)",
   rl.is_valid_hw_serial("R58M24VYL5W") and not rl.is_valid_hw_serial("0123456789ABCDEF")
   and not rl.is_valid_hw_serial("unknown") and not rl.is_valid_hw_serial("00000000"))

IPCFG = """
Ethernet adapter vEthernet (WSL):
   IPv4 Address. . . . . . . . . . . : 172.25.16.1
   Subnet Mask . . . . . . . . . . . : 255.255.240.0

Ethernet adapter Ethernet 2:
   IPv4 Address. . . . . . . . . . . : 192.168.1.195
   Subnet Mask . . . . . . . . . . . : 255.255.255.0
   Default Gateway . . . . . . . . . : 192.168.1.1

Ethernet adapter Bluetooth Network Connection:
   IPv4 Address. . . . . . . . . . . : 192.168.99.2
   Subnet Mask . . . . . . . . . . . : 255.255.255.0
"""
ads = rl.parse_ipconfig(IPCFG)
ck("parse_ipconfig giữ Ethernet LAN thật, bỏ WSL/Bluetooth",
   len(ads) == 1 and ads[0]["ip"] == "192.168.1.195" and ads[0]["cidr"] == "192.168.1.0/24", ads)

ARP = """
Interface: 192.168.1.195 --- 0x6
  Internet Address      Physical Address      Type
  192.168.1.1           aa-bb-cc-dd-ee-01     dynamic
  192.168.1.50          aa-bb-cc-dd-ee-50     dynamic
  192.168.1.255         ff-ff-ff-ff-ff-ff     static
  224.0.0.22            01-00-5e-00-00-16     static
  169.254.10.5          11-22-33-44-55-66     dynamic
"""
ck("parse_arp giữ IP nội bộ thật, bỏ broadcast / multicast / link-local",
   rl.parse_arp(ARP) == ["192.168.1.1", "192.168.1.50"], rl.parse_arp(ARP))

tgs = rl.expand_targets(
    {"REAL_LAN_SUBNETS": "192.168.1.50-53", "REAL_LAN_HOSTS": "192.168.1.100:5556", "REAL_LAN_PORTS": "5555"},
    own_ips={"192.168.1.51"},
)
ck("expand_targets mở rộng range + host cổng riêng, bỏ IP chính mình",
   ("192.168.1.50", 5555) in tgs and ("192.168.1.51", 5555) not in tgs
   and ("192.168.1.53", 5555) in tgs and ("192.168.1.100", 5556) in tgs, tgs)

# ============================================================== 2. Ánh xạ Serial ↔ IP DHCP + gộp USB/LAN
print("\n2. reallan.list_unified — ánh xạ Serial gốc ↔ IP LAN · đổi IP DHCP · gộp trùng USB+LAN · trùng serial box")
tmp = tempfile.mkdtemp(prefix="p30lan_")
map_f = os.path.join(tmp, "logs", "real-lan-map.json")


class FakeBoxP30:
    def __init__(self):
        self.adb_lines = []
        self.props = {}      # target -> probe text
        self.calls = []

    def run(self, args, timeout=15):
        self.calls.append(list(args))
        if args[:2] == ["devices", "-l"]:
            return 0, "List of devices attached\n" + "\n".join(self.adb_lines) + "\n"
        if args[0] == "-s" and len(args) >= 4 and args[2] == "shell":
            t = args[1]
            if "@@sr=" in args[3]:
                return 0, self.props.get(t, "")
            if "su -c id" in args[3]:
                return 0, "uid=0(root)\n"
            if "cb_lan_adb" in args[3]:
                return 0, "OK\n"
            if "ip -o -4 addr" in args[3]:
                return 0, "5: eth0    inet 192.168.1.50/24 brd 192.168.1.255 scope global eth0\n"
            return 0, ""
        if args[0] == "-s" and args[2] == "tcpip":
            return 0, f"restarting in TCP mode port: {args[3]}\n"
        if args[0] == "connect":
            return 0, f"connected to {args[1]}\n"
        if args[0] == "disconnect":
            return 0, f"disconnected {args[1]}\n"
        return 0, ""


box = FakeBoxP30()
box.adb_lines = [
    "127.0.0.1:16384 device product:mumu model:MuMu transport_id:1",
    "emulator-5554 device transport_id:2",
    "192.168.1.50:5555 device product:beyond1 model:SM_G973F transport_id:10",
    "192.168.1.51:5555 device product:starlte model:SM_G960F transport_id:11",
    "192.168.1.52:5555 device product:emu model:Android_SDK transport_id:12",
]
box.props = {
    "192.168.1.50:5555": "@@sr=R58M24VYL5W\n@@bsr=R58M24VYL5W\n@@model=SM-G973F\n@@qemu=0\n@@eth=5: eth0 inet 192.168.1.50/24\n@@mac=aa:bb:cc:dd:ee:01\n",
    "192.168.1.51:5555": "@@sr=R38M99AAAA1\n@@bsr=R38M99AAAA1\n@@model=SM-G960F\n@@qemu=0\n@@eth=5: eth0 inet 192.168.1.51/24\n@@mac=aa:bb:cc:dd:ee:02\n",
    "192.168.1.52:5555": "@@sr=EMU12345\n@@bsr=EMU12345\n@@model=SDK\n@@qemu=1\n@@eth=\n@@mac=\n",
}
rl._META_CACHE.clear()
u1 = rl.list_unified(home=tmp, map_path=map_f, run_fn=box.run)
ck("ánh xạ 2 máy Box P30 LAN về serial phần cứng gốc & loại bỏ máy ảo LAN (qemu=1)",
   set(u1.keys()) == {"R58M24VYL5W", "R38M99AAAA1"}
   and u1["R58M24VYL5W"]["via"] == "lan" and u1["R58M24VYL5W"]["target"] == "192.168.1.50:5555"
   and rl.resolve_target("R58M24VYL5W", map_f) == "192.168.1.50:5555", u1)

# Đổi IP DHCP: R58M24VYL5W nhảy từ 192.168.1.50 -> 192.168.1.88
box.adb_lines = ["192.168.1.88:5555 device product:beyond1 model:SM_G973F transport_id:20"]
box.props["192.168.1.88:5555"] = "@@sr=R58M24VYL5W\n@@bsr=R58M24VYL5W\n@@model=SM-G973F\n@@qemu=0\n@@eth=5: eth0 inet 192.168.1.88/24\n@@mac=aa:bb:cc:dd:ee:01\n"
u2 = rl.list_unified(home=tmp, map_path=map_f, run_fn=box.run)
ck("đổi IP DHCP (.50 → .88) → GIỮ NGUYÊN serial R58M24VYL5W và resolve_target tự sang 192.168.1.88:5555",
   list(u2.keys()) == ["R58M24VYL5W"] and rl.resolve_target("R58M24VYL5W", map_f) == "192.168.1.88:5555", u2)

# Nối song song cả USB + LAN cùng 1 máy -> gộp 1 dòng, không trùng máy trong kho
box.adb_lines = [
    "R58M24VYL5W device usb:1-1 product:beyond1 model:SM_G973F transport_id:30",
    "192.168.1.88:5555 device product:beyond1 model:SM_G973F transport_id:31",
]
u3 = rl.list_unified(home=tmp, map_path=map_f, run_fn=box.run, cfg={"REAL_LAN_PREFER": "0"})
u3_pref = rl.list_unified(home=tmp, map_path=map_f, run_fn=box.run, cfg={"REAL_LAN_PREFER": "1"})
ck("cùng máy nối cả USB + LAN → gộp đúng 1 máy (via='usb+lan'), chọn đường theo REAL_LAN_PREFER",
   list(u3.keys()) == ["R58M24VYL5W"] and u3["R58M24VYL5W"]["via"] == "usb+lan"
   and u3["R58M24VYL5W"]["target"] == "R58M24VYL5W"
   and u3_pref["R58M24VYL5W"]["target"] == "192.168.1.88:5555", (u3, u3_pref))

# Hai máy trong box có cùng serial mẫu trùng nhau -> tự tách theo MAC eth0
box.adb_lines = [
    "192.168.1.60:5555 device model:SM_G930F transport_id:40",
    "192.168.1.61:5555 device model:SM_G930F transport_id:41",
]
box.props["192.168.1.60:5555"] = "@@sr=CLONEDBOX1\n@@bsr=CLONEDBOX1\n@@model=SM-G930F\n@@qemu=0\n@@eth=5: eth0 inet 192.168.1.60/24\n@@mac=10:20:30:40:50:60\n"
box.props["192.168.1.61:5555"] = "@@sr=CLONEDBOX1\n@@bsr=CLONEDBOX1\n@@model=SM-G930F\n@@qemu=0\n@@eth=5: eth0 inet 192.168.1.61/24\n@@mac=10:20:30:40:50:61\n"
rl._META_CACHE.clear()
u4 = rl.list_unified(home=tmp, map_path=map_f, run_fn=box.run)
ck("ROM box trùng serial giữa 2 máy → tự tách bằng MAC eth0 (lan-<mac>), không đè nhau",
   set(u4.keys()) == {"lan-102030405060", "lan-102030405061"}, u4)

# scan_and_connect với probe giả
box.adb_lines = []
sc = rl.scan_and_connect(
    cfg={"REAL_LAN_SUBNETS": "192.168.1.50-52", "REAL_LAN_PORTS": "5555"},
    home=tmp, full=True, run_fn=box.run,
    probe_fn=lambda ip, p: ip in ("192.168.1.50", "192.168.1.52") and p == 5555,
)
ck("scan_and_connect chỉ gọi adb connect tới IP mở cổng 5555",
   sc["open"] == ["192.168.1.50:5555", "192.168.1.52:5555"]
   and sc["connected"] == ["192.168.1.50:5555", "192.168.1.52:5555"], sc)

# enable_phone_lan_adb + save_lan_conf
en = rl.enable_phone_lan_adb("R58M24VYL5W", port=5555, home=tmp, run_fn=box.run)
ck("enable_phone_lan_adb bật tcpip 5555 + ghi cờ /data/adb/cb_lan_adb (bền vững qua reboot) + đọc IP eth0",
   en["ok"] and en["persistent_root"] and en["ip"] == "192.168.1.50" and en["iface"] == "eth0", en)

cf_p = os.path.join(tmp, "cloudphone.conf")
open(cf_p, "w", encoding="utf-8").write("NODE_ID=win90\nSUPABASE_SERVICE_KEY=secret123\nREAL_LAN=0\n")
rl.save_lan_conf(cf_p, {"REAL_LAN": "1", "REAL_LAN_SUBNETS": "192.168.1.0/24", "REAL_LAN_PORTS": "5555"})
cf_txt = open(cf_p, encoding="utf-8").read()
ck("save_lan_conf cập nhật REAL_LAN* và giữ nguyên tuyệt đối các khoá cũ",
   "SUPABASE_SERVICE_KEY=secret123" in cf_txt and "REAL_LAN=1" in cf_txt and "REAL_LAN_SUBNETS=192.168.1.0/24" in cf_txt, cf_txt)

# ============================================================== 3. cbguard 14.12d thật qua sh (Box P30 OTG/LAN)
print("\n3. cbguard 14.12d — keep_lan_adb mở cổng 5555 + usb_fix KHÔNG reset USB khi đang OTG/LAN")
sh_bin = shutil.which("sh") or next((p for p in (r"C:\Program Files\Git\usr\bin\sh.exe", r"C:\Program Files\Git\bin\sh.exe") if os.path.isfile(p)), "")
if sh_bin:
    groot = tempfile.mkdtemp(prefix="cbg1412d_")
    gbin = os.path.join(groot, "bin")
    os.makedirs(gbin, exist_ok=True)
    os.makedirs(os.path.join(groot, "data", "adb"), exist_ok=True)
    os.makedirs(os.path.join(groot, "sys", "class", "power_supply", "usb"), exist_ok=True)
    os.makedirs(os.path.join(groot, "sys", "class", "udc", "dwc3"), exist_ok=True)
    os.makedirs(os.path.join(groot, "sys", "class", "net", "eth0"), exist_ok=True)
    open(os.path.join(groot, "sys", "class", "power_supply", "usb", "online"), "w", newline="\n").write("1\n")
    open(os.path.join(groot, "sys", "class", "udc", "dwc3", "state"), "w", newline="\n").write("not attached\n")
    open(os.path.join(groot, "sys", "class", "udc", "dwc3", "soft_connect"), "w", newline="\n").write("")
    open(os.path.join(groot, "sys", "class", "net", "eth0", "carrier"), "w", newline="\n").write("1\n")
    open(os.path.join(groot, "sys", "class", "net", "eth0", "operstate"), "w", newline="\n").write("up\n")
    open(os.path.join(groot, "data", "adb", "cbguard.usb"), "w", newline="\n").write("1000 0\n")
    for name, body in (
        ("getprop", '#!/bin/sh\ncase "$1" in sys.usb.config) echo adb;; service.adb.tcp.port) echo "";; esac\n'),
        ("setprop", '#!/bin/sh\necho "$1=$2" >> "$CBG_ROOT/setprop.log"\n'),
        ("settings", '#!/bin/sh\necho 1\n'),
        ("stop", '#!/bin/sh\necho "stop $1" >> "$CBG_ROOT/svc.log"\n'),
        ("start", '#!/bin/sh\necho "start $1" >> "$CBG_ROOT/svc.log"\n'),
    ):
        fp = os.path.join(gbin, name)
        open(fp, "w", newline="\n").write(body)
        os.chmod(fp, 0o755)
    sc_path = os.path.join(groot, "cbguard.sh")
    open(sc_path, "w", newline="\n").write(rp.guard_script(85, "SM-G973F"))
    sh_dir = os.path.dirname(sh_bin)
    env = dict(os.environ, CBG_ROOT=groot.replace("\\", "/"), CBG_ONCE="1", PATH=gbin + os.pathsep + sh_dir + os.pathsep + os.environ.get("PATH", ""))
    r_sh = subprocess.run([sh_bin, sc_path], env=env, capture_output=True, text=True, timeout=20)
    sp_log = open(os.path.join(groot, "setprop.log")).read() if os.path.isfile(os.path.join(groot, "setprop.log")) else ""
    svc_log = open(os.path.join(groot, "svc.log")).read() if os.path.isfile(os.path.join(groot, "svc.log")) else ""
    soft_c = open(os.path.join(groot, "sys", "class", "udc", "dwc3", "soft_connect")).read()
    ck("cbguard 14.12d thấy eth0 up → tự đặt service.adb.tcp.port=5555 + khởi động lại adbd",
       r_sh.returncode == 0 and "service.adb.tcp.port=5555" in sp_log and "start adbd" in svc_log, (r_sh.returncode, sp_log, svc_log))
    ck("cbguard 14.12d đang ở chế độ Box P30 OTG/LAN → usb_fix KHÔNG chạm soft_connect (không ngắt mạng OTG)",
       soft_c == "", repr(soft_c))
else:
    print("  (bỏ qua bài sh: không thấy sh)")

# ============================================================== 4. Kiểm tra tích hợp toàn hệ thống
print("\n4. Kiểm tra tích hợp vào cloudphoned / cpapi / bluestream / bang-may-that / cai-may-that / sua-tat-ca / guard / setup")
for rel in ("realphone/real_daemon.py", "realphone/real_api.py", "realphone/real_stream.py", "windows/maythat.py",
            "windows/reallan.py", "windows/realphone.py", "windows/realtools.py",
            "windows/bang-may-that.pyw", "windows/cai-may-that.pyw", "realphone/sua-may-that.py"):
    src = rd(rel)
    ast.parse(src)
ck("tất cả 10 file Python/pyw hợp cú pháp (ast.parse OK)", True)

bm = rd("windows/bang-may-that.pyw")
cm = rd("windows/cai-may-that.pyw")
cpd = rd("realphone/real_daemon.py")
cpa = rd("realphone/real_api.py")
bs = rd("realphone/real_stream.py")
sua = rd("realphone/sua-may-that.py")
sp = rd("windows/setup.ps1")

ck("bang-may-that.pyw không còn chặn ':' trong adb_devices, có tab 🌐 Box P30 LAN + nút 🔄 Cập nhật",
   '":" not in q[0]' not in bm and "🌐 Box P30 LAN" in bm and "def _build_lan_tab(" in bm and "def act_update_software(" in bm)
ck("cai-may-that.pyw không còn chặn ':' trong adb_devices, dịch target qua _resolve_adb_serial",
   '":" not in q[0]' not in cm and "def _resolve_adb_serial(" in cm and "_resolve_adb_serial(a[1])" in cm)
ck("cloudphoned.py tích hợp reallan (scan_if_due + list_unified + resolve_target + tên file autoroot an toàn)",
   "reallan" in cpd and "scan_if_due" in cpd and "resolve_target" in cpd and "safe_sr" in cpd)
ck("cpapi.py dịch serial LAN qua _real_adb_target + tự adb connect khi LAN offline",
   "def _real_adb_target(" in cpa and '(not real or ":" in serial)' in cpa)
ck("bluestream.py dịch serial LAN qua reallan.resolve_target khi authorize",
   "reallan.resolve_target" in bs or "_reallan.resolve_target" in bs)
ck("sua-tat-ca.py & setup.ps1 bao gồm trọn bộ file máy thật + reallan.py",
   '"windows/reallan.py"' in sua and '"windows/realphone.py"' in sua and '"windows/bang-may-that.pyw"' in sua
   and '"reallan.py"' in sp)

total = OK + FAIL
print(f"\n{OK}/{total} pass ({FAIL} lỗi)")
sys.exit(1 if FAIL else 0)
