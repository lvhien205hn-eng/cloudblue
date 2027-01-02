# -*- coding: utf-8 -*-
"""14/12j · #158 #159 #161 #162 · Kiểm tra toàn diện:
  1. #158/#161: realtools._real_discover_devices đọc đúng dict từ reallan.list_unified · _real_rented_serials cột node ·
     reallan.parse_phone_net / ensure_phone_lan (eth0/eth1/usb0/wlan0/none, kích hoạt eth0/Wi-Fi, bật ADB LAN 5555) ·
     panel.py có nút 🌐 Box P30 LAN (real_lan_az) · remake.is_real_phone_row tách máy thật.
  2. #159: Copy chữ từ trong máy ra máy chính (bluestream parse_adb_clipboard + get_clip COPY_KEY_NONE → COPY_KEY_COPY → ADB ·
     play.html web-3.63 · ControlActivity.java · pc-client/bluepc.py nút Copy ra + Ctrl+Shift+C · winpc pcremote getclip).
  3. #162: Thu hồi tự làm trắng máy hoàn toàn (realphone parse_account_list + parse_ui_nodes + _remove_accounts_ui +
     _root_mode direct/su_c/su_0 + soft_wipe tự xoá tài khoản không cần root · realtools REAL_REQ_ACTS gồm wipe ·
     cpapi/cloudphoned xử lý wipe & tự làm trắng máy maint mới hết thuê · index.html nút 🧹 Làm trắng máy & bulk thu hồi).
"""
import importlib
import os
import py_compile
import re
import sys
import tempfile
import time
import types

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "windows"))
sys.path.insert(0, ROOT)

F = []
def ck(name, cond, detail=""):
    if cond:
        print(f"  ✓ {name}")
    else:
        print(f"  ✗ {name}" + (f" — {detail}" if detail else ""))
        F.append(name)


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


print("=== 14/12j · #158 #159 #161 #162 ===")

# ------------------------------------------------------------------ 0. Cú pháp Python toàn bộ file sửa
py_files = [
    "realphone/real_daemon.py", "realphone/real_api.py", "realphone/real_stream.py", "realphone/real_panel.py",
    "windows/reallan.py", "windows/realphone.py", "windows/realtools.py",
    "windows/remake.py", "realphone/sua-may-that.py", "pc-client/bluepc.py",
    "winpc/agent/pcremote.py",
]
bad_py = []
for rel in py_files:
    try:
        py_compile.compile(os.path.join(ROOT, rel), doraise=True)
    except Exception as e:
        bad_py.append(f"{rel}: {e}")
ck("Cú pháp Python 11 file sửa sạch 100%", not bad_py, "; ".join(bad_py))

# ------------------------------------------------------------------ 1. #158 / #161: Box P30 LAN + realtools._real_discover_devices
import reallan
import realtools

# 1a. Regression 14/12i: list_unified trả dict {serial: {...}} phải được đọc ra list đủ máy (trước đây trả [])
fake_rl = types.SimpleNamespace(
    lan_cfg=lambda cfg: {"on": True, "ports": [5555], "auto_tcpip": True},
    scan_and_connect=lambda **kw: {"connected": [], "open": []},
    list_unified=lambda **kw: {
        "29b95621a1d1c9": {"state": "device", "model": "Armor-Pad-3-Pro", "via": "usb", "target": "29b95621a1d1c9", "ip": ""},
        "31ea9e2ba03f32": {"state": "device", "model": "Power-Armor-13", "via": "lan", "target": "192.168.1.55:5555", "ip": "192.168.1.55"},
    },
    ensure_phone_lan=reallan.ensure_phone_lan,
    probe_phone_net=reallan.probe_phone_net,
)
logs = []
devs = realtools._real_discover_devices(ROOT, "adb", {}, logs.append, scan_lan=False, _reallan=fake_rl)
ck("#158/#161 _real_discover_devices đọc đúng dict từ reallan.list_unified (2 máy)",
   len(devs) == 2 and {d["serial"] for d in devs} == {"29b95621a1d1c9", "31ea9e2ba03f32"},
   f"got={devs}")

# 1b. parse_phone_net: eth0, eth1, wlan0, none + eth_if + wifi_on
p_lan = reallan.parse_phone_net(
    "@@eth=2: eth0    inet 192.168.1.77/24 brd 192.168.1.255 scope global eth0\n"
    "@@eth1=\n@@usb=\n@@rndis=\n@@wlan=\n@@ethlink=2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP>;\n@@wifi_on=0\n"
    "@@route=8.8.8.8 via 192.168.1.1 dev eth0 src 192.168.1.77\n"
)
ck("#158 parse_phone_net nhận đúng dây LAN eth0",
   p_lan["net_via"] == "lan" and p_lan["eth0"] == "192.168.1.77" and p_lan["eth_if"] == "eth0",
   str(p_lan))

p_wifi = reallan.parse_phone_net(
    "@@eth=\n@@eth1=\n@@usb=\n@@rndis=\n@@wlan=18: wlan0   inet 192.168.1.88/24\n@@ethlink=\n@@wifi_on=1\n"
    "@@route=8.8.8.8 via 192.168.1.1 dev wlan0 src 192.168.1.88\n"
)
ck("#158 parse_phone_net nhận đúng chỉ Wi-Fi",
   p_wifi["net_via"] == "wifi" and p_wifi["wlan0"] == "192.168.1.88" and p_wifi["eth_if"] == "",
   str(p_wifi))

p_none = reallan.parse_phone_net(
    "@@eth=\n@@eth1=\n@@usb=\n@@rndis=\n@@wlan=\n@@ethlink=2: eth0: <BROADCAST,MULTICAST>;\n@@wifi_on=0\n@@route=\n"
)
ck("#161 parse_phone_net phát hiện mất mạng + thấy card eth0 chưa lên + wifi_on=False",
   p_none["net_via"] == "none" and p_none["eth_if"] == "eth0" and p_none["wifi_on"] is False,
   str(p_none))

# 1c. ensure_phone_lan: khi eth0 chưa có IP -> kích hoạt eth0 + bật ADB LAN 5555 (trên máy USB rảnh)
calls = []
def fake_adb_lan(args, timeout=15):
    calls.append(list(args))
    joined = " ".join(str(x) for x in args)
    if "@@eth=" in joined:
        if any("ip link set eth0 up" in " ".join(str(x) for x in c) for c in calls):
            return 0, "@@eth=2: eth0 inet 192.168.1.90/24\n@@eth1=\n@@usb=\n@@rndis=\n@@wlan=\n@@ethlink=2: eth0: <UP>;\n@@wifi_on=0\n@@route=8.8.8.8 dev eth0\n"
        return 0, "@@eth=\n@@eth1=\n@@usb=\n@@rndis=\n@@wlan=\n@@ethlink=2: eth0: <DOWN>;\n@@wifi_on=0\n@@route=\n"
    if "tcpip" in args:
        return 0, "restarting in TCP mode port: 5555"
    if "su -c id" in joined:
        return 0, ""
    return 0, ""

ens = reallan.ensure_phone_lan("29b95621a1d1c9", port=5555, allow_tcpip=True, run_fn=fake_adb_lan)
ck("#161 ensure_phone_lan tự kéo eth0 UP nhận IP + bật ADB LAN 5555",
   ens["net_via"] == "lan" and ens["eth0"] == "192.168.1.90" and ens["tcpip_ok"] is True,
   str(ens))

# 1d. real_az_all chạy với 2 máy USB chưa root mất mạng → in rõ hướng dẫn Box P30 LAN + tcpip_ok
az_logs = []
def fake_adb_noroot(args, timeout=15):
    joined = " ".join(str(x) for x in args)
    if "@@eth=" in joined:
        return 0, "@@eth=\n@@eth1=\n@@usb=\n@@rndis=\n@@wlan=\n@@ethlink=\n@@wifi_on=1\n@@route=\n"
    if "tcpip" in args:
        return 0, "restarting in TCP mode port: 5555"
    return 0, ""

az_res = realtools.real_az_all(
    ROOT, adb="adb", cfg={}, log=az_logs.append, include_pif=False,
    reboot_idle=False, scan_lan=False, rented_serials=set(),
    _adb_run=fake_adb_noroot, _reallan=fake_rl,
)
ck("#158/#161 real_az_all thấy đủ 2 máy online + thống kê LAN/mất mạng + in hướng dẫn Box P30 LAN",
   az_res["total"] == 2 and az_res["lan_summary"]["no_net"] == 2 and az_res["lan_summary"]["tcpip_ok"] >= 1
   and any("Hướng dẫn Box P30 LAN" in ln for ln in az_logs),
   f"res={az_res.get('lan_summary')} logs={az_logs[-3:]}")

# 1e. panel.py có nút 🌐 Box P30 LAN + remake.py tách máy thật
PAN = read("realphone/real_panel.py")
ck("#158/#161 panel.py có nút 🌐 Box P30 LAN + hàm real_lan_az",
   'btn("🌐 Box P30 LAN", self.real_lan_az' in PAN and "def real_lan_az(self):" in PAN)

RMK = read("windows/remake.py")
_rmk_ns = {}
_m_fn = re.search(r"(def is_real_phone_row\(r\):[\s\S]*?return [^\n]+)", RMK)
if _m_fn:
    exec(_m_fn.group(1), _rmk_ns)
_is_real = _rmk_ns.get("is_real_phone_row")
ck("#158 remake.is_real_phone_row phân tách máy thật khỏi giả lập",
   callable(_is_real)
   and _is_real({"container": "real_be4f7238"}) is True
   and _is_real({"real_device": "uuid-1", "container": "x"}) is True
   and _is_real({"container": "cp_123456"}) is False)

# ------------------------------------------------------------------ 2. #159: Copy chữ từ trong máy ra máy chính
os.environ["BLUESTREAM_SELFTEST"] = "1"
import importlib.util as _ilu_1412j
_bs_sp_1412j = _ilu_1412j.spec_from_file_location("bluestream", os.path.join(ROOT, "realphone", "real_stream.py"))
bluestream = _ilu_1412j.module_from_spec(_bs_sp_1412j)
_bs_sp_1412j.loader.exec_module(bluestream)

ck("#159 bluestream parse_adb_clipboard đọc chữ thuần",
   bluestream.Control.parse_adb_clipboard("hello cloudblue\n") == "hello cloudblue")
ck("#159 bluestream parse_adb_clipboard bỏ thông báo lỗi shell",
   bluestream.Control.parse_adb_clipboard("Can't find service: clipboard") == ""
   and bluestream.Control.parse_adb_clipboard("Unknown command: get-text") == "")
ck("#159 bluestream parse_adb_clipboard đọc dumpsys clipboard Android 9–14",
   bluestream.Control.parse_adb_clipboard("Current clipboard:\n  ClipData { text/plain {T:OTP 998877} }\n") == "OTP 998877"
   and bluestream.Control.parse_adb_clipboard("mPrimaryClip=ClipData { text/plain \"\" {T(6):abc123} }") == "abc123")

# Kiểm tra get_clip(copy=False) gửi TYPE_GET_CLIPBOARD với COPY_KEY_NONE (0) trước
sent_pkts = []
ctl = bluestream.Control("fake_serial", lambda s: None)
ctl.mode = "scrcpy"
ctl._send = lambda b: sent_pkts.append(b)
ctl._clip_seq = 1
ctl.get_clip(copy=False)
ctl.dead = True  # dừng watcher ngay
ck("#159 bluestream get_clip(copy=False) gửi COPY_KEY_NONE (bytes([8, 0])) lấy chữ đã copy sẵn",
   sent_pkts and sent_pkts[0] == bytes([8, 0]), f"sent={sent_pkts}")

PLAY = read("blueroblox-site/play.html")
CTRL_JAVA = read("android-app/app/src/main/java/shop/blueroblox/app/ControlActivity.java")
BLUEPC = read("pc-client/bluepc.py")
PCREM = read("winpc/agent/pcremote.py")

ck("#159 Web play.html bản web-3.63+ + hộp Copy từ máy ra ngoài + nút Lấy lại từ máy",
   re.search(r'const VER = "web-3\.(6[3-9]|[7-9]\d|\d{3,})"', PLAY) is not None and "Chép ra máy chính" in PLAY and "Lấy lại từ máy" in PLAY)
ck("#159 App Android ControlActivity.java có copyFromPhone gửi getclip + hộp xem/chép",
   'client.cmd("getclip")' in CTRL_JAVA and "clipOutBox" in CTRL_JAVA)
ck("#159 App PC bluepc.py có nút Copy ra + Ctrl+Shift+C + toast khi nhận clip",
   '("copy", "Copy ra")' in BLUEPC and 'c.cmd("getclip")' in BLUEPC and "Đã copy từ máy ra máy tính" in BLUEPC)
ck("#159 Agent PC winpc/agent/pcremote.py hỗ trợ lệnh getclip",
   'if c == "getclip":' in PCREM)

# ------------------------------------------------------------------ 3. #162: Thu hồi tự làm trắng máy hoàn toàn
import realphone

acc_sample = (
    "User UserInfo{0:Owner:c13}:\n"
    "  Accounts: 2\n"
    "    Account {name=khach1@gmail.com, type=com.google}\n"
    "    Account {name=khach2@gmail.com, type=com.google}\n\n"
    "Active Sessions:\n"
)
ck("#162 realphone parse_account_list & parse_accounts đọc đủ tài khoản",
   realphone.parse_account_list(acc_sample) == [("khach1@gmail.com", "com.google"), ("khach2@gmail.com", "com.google")]
   and realphone.parse_accounts(acc_sample) == 2)

xml_sample = (
    '<hierarchy><node text="khach1@gmail.com" resource-id="android:id/title" clickable="true" bounds="[40,300][1000,420]" />'
    '<node text="Xoá tài khoản" resource-id="com.android.settings:id/button_remove" clickable="true" bounds="[200,1800][880,1920]" /></hierarchy>'
)
nodes = realphone.parse_ui_nodes(xml_sample)
ck("#162 realphone parse_ui_nodes tính đúng tâm toạ độ (cx, cy)",
   len(nodes) == 2 and nodes[0]["cx"] == 520 and nodes[0]["cy"] == 360 and nodes[1]["text"] == "Xoá tài khoản",
   str(nodes))

# Giả lập máy CHƯA root còn 1 tài khoản Google → soft_wipe tự mở SYNC_SETTINGS & bấm Xoá tài khoản → sạch 0 issues!
ui_stage = {"accounts": ["khach1@gmail.com"], "screen": "home"}
taps = []
def fake_sh_noroot(cmd, timeout=30):
    if cmd == "su -c id" or cmd == "id" or cmd == "su 0 id":
        return 0, "uid=2000(shell)"
    if cmd == "dumpsys account":
        lines = [f"    Account {{name={a}, type=com.google}}" for a in ui_stage["accounts"]]
        return 0, "User UserInfo{0:Owner:c13}:\n  Accounts: " + str(len(lines)) + "\n" + "\n".join(lines) + "\n\n"
    if "android.settings.SYNC_SETTINGS" in cmd:
        ui_stage["screen"] = "list"
        return 0, "Starting: Intent"
    if "uiautomator dump" in cmd:
        if ui_stage["screen"] == "list":
            return 0, '<hierarchy><node text="khach1@gmail.com" clickable="true" bounds="[40,300][1000,420]" /></hierarchy>'
        if ui_stage["screen"] == "detail":
            return 0, '<hierarchy><node text="Xoá tài khoản" resource-id="com.android.settings:id/remove_account" clickable="true" bounds="[200,1700][880,1820]" /></hierarchy>'
        if ui_stage["screen"] == "confirm":
            return 0, '<hierarchy><node text="Xoá tài khoản" resource-id="android:id/button1" clickable="true" bounds="[600,1200][950,1320]" /></hierarchy>'
        return 0, "<hierarchy></hierarchy>"
    if cmd.startswith("input tap "):
        taps.append(cmd)
        if ui_stage["screen"] == "list":
            ui_stage["screen"] = "detail"
        elif ui_stage["screen"] == "detail":
            ui_stage["screen"] = "confirm"
        elif ui_stage["screen"] == "confirm":
            ui_stage["accounts"] = []
            ui_stage["screen"] = "list"
        return 0, ""
    if cmd == "pm list packages -3":
        return 0, "package:com.roblox.client\npackage:vn.cloudblue.launcher\n"
    if cmd.startswith("pm uninstall"):
        return 0, "Success"
    if cmd == "pm list packages":
        return 0, "package:com.android.chrome\npackage:com.google.android.gms\npackage:vn.cloudblue.launcher\n"
    if cmd == "ls -A /sdcard":
        return 0, "Android\nDownload\n"
    if cmd == "locksettings get-disabled":
        return 0, "true"
    if cmd == "pm list users":
        return 0, "Users:\n\tUserInfo{0:Owner:c13} running\n"
    return 0, ""

# Monkeypatch time.sleep trong realphone để test chạy tức thì
_orig_sleep = realphone.time.sleep
realphone.time.sleep = lambda s: None
try:
    dev_nr = realphone.Dev(fake_sh_noroot, model="SM-G973F")
    dev_nr.prep = lambda **kw: {"baseline": {}}
    sw = dev_nr.soft_wipe({"user_pkgs": []})
finally:
    realphone.time.sleep = _orig_sleep

ck("#162 soft_wipe máy CHƯA root tự gỡ app + tự xoá tài khoản Google qua UI → 0 issues (tự về Sẵn sàng)",
   not sw["issues"] and "com.roblox.client" in sw["removed"] and len(taps) == 3 and not ui_stage["accounts"],
   f"sw={sw} taps={taps}")

# Kiểm tra _root_mode hỗ trợ cả direct (uid=0) & su_0
dev_direct = realphone.Dev(lambda c, timeout=30: (0, "uid=0(root)") if c == "id" else (1, ""))
dev_su0 = realphone.Dev(lambda c, timeout=30: (0, "uid=0(root)") if c == "su 0 id" else (1, ""))
ck("#162 Dev._root_mode hỗ trợ direct (adbd uid=0) và su 0",
   dev_direct._root_mode() == "direct" and dev_direct.has_root()
   and dev_su0._root_mode() == "su_0" and dev_su0.has_root())

# Kiểm tra real_req_add nhận 'wipe' + cpapi/cloudphoned/index.html đầy đủ
with tempfile.TemporaryDirectory() as td:
    rf = os.path.join(td, "real-req.json")
    ok_w = realtools.real_req_add(rf, "29b95621a1d1c9", ["wipe", "check"])
    got_w = realtools.real_req_take(rf)
ck("#162 realtools.real_req_add / take hỗ trợ lệnh 'wipe'",
   ok_w and got_w.get("29b95621a1d1c9") == ["wipe", "check"], f"ok={ok_w} got={got_w}")

CPD = read("realphone/real_daemon.py")
CPA = read("realphone/real_api.py")
IDX = read("blueroblox-site/index.html")
ck("#162 cpapi + cloudphoned hỗ trợ act=='wipe' & tự làm trắng máy maint mới hết thuê",
   '"wipe":' in CPA and 'elif act == "wipe":' in CPD and "wiped_ended_at" in CPD)
ck("#162 index.html có nút 🧹 Làm trắng máy, bộ lọc Cần reset, bulk Thu hồi tự làm trắng + huy hiệu mất mạng",
   'btn("wipe", "🧹 Làm trắng máy"' in IDX and 'opt("wipe", "🧹 Làm trắng máy")' in IDX
   and 'data-rlpick="maint"' in IDX and "autoWipeMaint" in IDX and "Chưa có mạng" in IDX)

# ------------------------------------------------------------------ 4. sua-tat-ca.py 14/12j & cb-gen
import importlib.util
spec = importlib.util.spec_from_file_location("sua_tat_ca", os.path.join(ROOT, "realphone", "sua-may-that.py"))
sua = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sua)
ck("sua-tat-ca.py VER == '14/12j+' + cb-gen >= 2026121409 + remake.py trong FILES",
   sua.VER in ("14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e")
   and sua.gen_of(open(os.path.join(ROOT, "realphone", "sua-may-that.py"), "rb").read()) >= 2026121409
   and any(dst == "remake.py" for _, dst, _, _ in sua.FILES))

# Mọi file trong FILES đều pass MUST + mark
bad_must = []
for src, dst, mark, _ in sua.FILES:
    data = read(src)
    if mark and mark not in data:
        bad_must.append(f"{src}: thiếu mark {mark!r}")
    for m in sua.MUST.get(dst, ()):
        if m not in data:
            bad_must.append(f"{src}: thiếu MUST {m!r}")
ck("sua-tat-ca FILES mark & MUST khớp 100%", not bad_must, "; ".join(bad_must))

if F:
    print(f"\nTHẤT BẠI ({len(F)}):", ", ".join(F))
    sys.exit(1)
print("\nTẤT CẢ ĐẠT (14/12j)!")
