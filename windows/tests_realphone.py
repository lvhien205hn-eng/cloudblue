# -*- coding: utf-8 -*-
"""
tests_realphone.py — Unit test cho windows/realphone.py (KHÔNG gọi adb thật).
Chạy: python windows/tests_realphone.py -v
"""

import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import realphone as rp  # noqa: E402


# ---------------------------------------------------------------------------
# Mẫu output chuẩn Samsung Android 12 / AOSP
# ---------------------------------------------------------------------------

SAMPLE_PM_LIST_ALL = """\
package:android
package:com.android.chrome
package:com.android.vending
package:com.android.settings
package:com.android.systemui
package:com.android.shell
package:com.android.phone
package:com.android.server.telecom
package:com.android.permissioncontroller
package:com.google.android.packageinstaller
package:com.android.providers.settings
package:com.android.providers.media.module
package:com.samsung.android.providers.media
package:com.google.android.gms
package:com.google.android.gsf
package:com.google.android.webview
package:com.google.android.trichromelibrary_567213533
package:com.samsung.android.honeyboard
package:com.sec.imsservice
package:com.samsung.android.wifi.resources
package:com.android.bluetooth
package:com.android.nfc
package:com.android.telephony.ims
package:com.topjohnwu.magisk
package:vn.cloudblue.launcher
package:vn.cloudblue.realguard
package:com.sec.android.app.launcher
package:com.sec.android.app.sbrowser
package:com.sec.android.app.samsungapps
package:com.samsung.android.bixby.agent
package:com.samsung.android.game.gamehome
package:com.samsung.android.arzone
package:com.sec.android.app.shealth
package:com.samsung.android.voc
package:com.samsung.android.oneconnect
package:com.samsung.android.app.spage
package:com.microsoft.skydrive
package:com.facebook.katana
package:com.wssyncmldm
package:com.sec.android.soagent
package:com.sec.android.gallery3d
package:com.sec.android.app.camera
"""

SAMPLE_QUERY_LAUNCHER = """\
Activity #0:
  priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
  com.android.chrome/com.google.android.apps.chrome.Main
Activity #1:
  priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
  com.android.vending/.AssetBrowserActivity
Activity #2:
  priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
  com.android.settings/.Settings
Activity #3:
  priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
  com.sec.android.app.sbrowser/.SBrowserMainActivity
Activity #4:
  priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
  com.sec.android.gallery3d/.app.GalleryActivity
Activity #5:
  priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
  com.sec.android.app.camera/.Camera
Activity #6:
  priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
  com.topjohnwu.magisk/.ui.MainActivity
"""

SAMPLE_DUMPSYS_ACCOUNT_2 = """\
User UserInfo{0:Owner:c13}:
  Accounts: 2
    Account {name=khach01@gmail.com, type=com.google}
    Account {name=0912345678, type=com.osp.app.signin}
  AccountId, Action_Type, timestamp, UID, TableName, Key
  Accounts History
  1, action_account_add, 2026-12-01 10:15:00, 10123, accounts, 1

  Active Sessions:

  RegisteredServicesCache: 10 services
    ServiceInfo: AuthenticatorDescription {type=com.google}, ComponentInfo{com.google.android.gms/.auth.GetToken}, uid 10055

  Account visibility:
    Account {name=khach01@gmail.com, type=com.google}
      com.android.chrome:1
      com.android.vending:1
    Account {name=0912345678, type=com.osp.app.signin}
      com.sec.android.app.samsungapps:1
"""

SAMPLE_DUMPSYS_ACCOUNT_0 = """\
User UserInfo{0:Owner:c13}:
  Accounts: 0
  AccountId, Action_Type, timestamp, UID, TableName, Key
  Accounts History

  Active Sessions:
"""

SAMPLE_KEYGUARD_NOT_SECURE = """\
  KeyguardServiceDelegate
    showing=false
    showingAndNotOccluded=false
    inputRestricted=false
    occluded=false
    secure=false
    dreaming=false
    systemIsReady=true
    deviceHasKeyguard=true
"""

SAMPLE_KEYGUARD_SECURE = """\
  KeyguardServiceDelegate
    showing=true
    showingAndNotOccluded=true
    inputRestricted=true
    occluded=false
    secure=true
    dreaming=false
    systemIsReady=true
    deviceHasKeyguard=true
"""

SAMPLE_WIFI_LIST = """\
Network Id      SSID                         Security type
0               CloudBlue_Shop_5G            wpa2-psk
1               Khach Home WiFi              wpa2-psk
2               Coffee Free                  open
3               "Quoted Cafe"                wpa3-sae
"""

SAMPLE_WIFI_STATUS_CONNECTED = """\
Wifi is enabled
Wifi is connected to "CloudBlue_Shop_5G"
WifiInfo: SSID: "CloudBlue_Shop_5G", BSSID: aa:bb:cc:dd:ee:ff, MAC: 02:00:00:00:00:00
"""

SAMPLE_RESOLVE_HOME_CB = """\
priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
vn.cloudblue.launcher/.Home
"""

SAMPLE_RESOLVE_HOME_SAMSUNG = """\
priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true
com.sec.android.app.launcher/.activities.LauncherActivity
"""

SAMPLE_PS_WITH_MAGISK = """\
USER           PID  PPID     VSZ    RSS WCHAN            ADDR S NAME
root             1     0   38420   4120 do_epoll_wait       0 S init
system         900     1 4200100 210000 do_epoll_wait       0 S system_server
root           512     1   28100   3892 do_epoll_wait       0 S magiskd
u0_a101       3420   800 1842312 112400 do_epoll_wait       0 S vn.cloudblue.launcher
"""

SAMPLE_PS_NO_MAGISK = """\
USER           PID  PPID     VSZ    RSS WCHAN            ADDR S NAME
root             1     0   38420   4120 do_epoll_wait       0 S init
system         900     1 4200100 210000 do_epoll_wait       0 S system_server
u0_a101       3420   800 1842312 112400 do_epoll_wait       0 S vn.cloudblue.launcher
"""


# ---------------------------------------------------------------------------
# Giả lập thiết bị có kịch bản (ghi lại mọi lệnh sh đã phát)
# ---------------------------------------------------------------------------

class FakePhone:
    def __init__(
        self,
        *,
        model="SM-G973F",
        android="12",
        rooted=True,
        magiskd=True,
        all_pkgs=None,
        user_pkgs=None,
        disabled_pkgs=None,
        launcher_out=SAMPLE_QUERY_LAUNCHER,
        home=rp.LAUNCHER_HOME,
        accounts_out=SAMPLE_DUMPSYS_ACCOUNT_0,
        lock_disabled="true",
        keyguard_out=SAMPLE_KEYGUARD_NOT_SECURE,
        wifi_on="1",
        wifi_status=SAMPLE_WIFI_STATUS_CONNECTED,
        wifi_list=SAMPLE_WIFI_LIST,
        sdcard_top=None,
        sdcard_sub="",
        device_admin_pkgs=(),
    ):
        self.model = model
        self.android = android
        self.rooted = rooted
        self.magiskd = magiskd
        self.all_pkgs = list(all_pkgs if all_pkgs is not None else rp.parse_pkgs(SAMPLE_PM_LIST_ALL))
        self.user_pkgs = list(user_pkgs if user_pkgs is not None else ["vn.cloudblue.launcher"])
        self.disabled_pkgs = list(disabled_pkgs or [])
        self.launcher_out = launcher_out
        self.home = home
        self.accounts_out = accounts_out
        self.lock_disabled = lock_disabled
        self.keyguard_out = keyguard_out
        self.wifi_on = wifi_on
        self.wifi_status = wifi_status
        self.wifi_list = wifi_list
        self.sdcard_top = list(
            sdcard_top if sdcard_top is not None else (["Android"] + list(rp.STANDARD_SDCARD_DIRS))
        )
        self.sdcard_sub = sdcard_sub
        self.device_admin_pkgs = set(device_admin_pkgs)
        self.cmds = []
        self.installs = []
        self.hidden_icons = []
        self.adb_ok = True        # 05/12: False = adb chập chờn (máy offline / đang khởi động)
        self.booting = False      # 05/12: True = Android chưa lên hẳn (chưa có system_server)
        # 05/12 · B0 + B2: trạng thái mặc định sạch cho Magisk và các công cụ máy thật
        self.has_magisk_cmd = True
        self.magisk_root_access = 2
        self.magisk_auto_response = 1
        self.magisk_app_uids = []
        self.magisk_prefs_auto_allow = False
        self.wm_size_out = "Physical size: 1440x3040"
        self.wm_density_out = "Physical density: 560"
        self.cb_dpi_default = "null"
        self.accel_rot = "0"
        self.user_rot = "0"
        self.xoay_running = False
        self.gps_mock_loc = ""
        self.gps_mock_appop = "mock_location: default"
        self.http_proxy = "null"
        self.cbproxy_running = False
        self.cbproxy_leftover_chk = ""
        self.users = [0]
        self.freeform = "0"
        self.guard = True         # 05/12 15:01: cbguard đang chạy đúng bản
        self.guard_pct = rp.PERF_PCT
        self.b64_chunks = {}      # 01/01r1: _b64_in gửi từng khúc khi cbguard.sh vượt B64_ONE_MAX
        self.b64_bodies = {}      # cmd -> nội dung đã giải lúc thực thi (tránh tệp tạm bị cbkeep ghi đè)

    def decode_b64_cmd(self, c):
        m = re.search(r"echo ([A-Za-z0-9+/=]+) \| base64 -d", c)
        if m:
            return base64.b64decode(m.group(1)).decode()
        m2 = re.search(r"\{ cat ([^;]+); rm -f [^}]+\} \| base64 -d", c)
        if m2:
            return base64.b64decode(self.b64_chunks.get(m2.group(1), "")).decode()
        return ""

    def install(self, apk_path):
        self.installs.append(apk_path)
        if rp.LAUNCHER_PKG not in self.all_pkgs:
            self.all_pkgs.append(rp.LAUNCHER_PKG)
        if rp.LAUNCHER_PKG not in self.user_pkgs:
            self.user_pkgs.append(rp.LAUNCHER_PKG)
        return 0, "Success"

    def sh(self, cmd, timeout=30):
        self.cmds.append(cmd)
        c = cmd.strip()

        # 05/12 15:01 · cbguard
        m_up = re.search(r"printf %s ([A-Za-z0-9+/=]+) (>>|>) (\S+) && echo UP_OK", c)
        if m_up:
            data, op, path = m_up.group(1), m_up.group(2), m_up.group(3)
            self.b64_chunks[path] = (self.b64_chunks.get(path, "") + data) if op == ">>" else data
            return 0, "UP_OK"
        if "GUARD_ST" in c:
            if not self.rooted:
                return 1, "sh: su: not found"
            return 0, ("GUARD_OK\n" if self.guard else "") + f"cbguard {rp.GUARD_VER}\nPCT={self.guard_pct}\nNBP={rp.NOBAT_PCT}\nPG={1 if rp.PAGE_LOCK else 0}\nBAT={rp.BAT_FULL}\nGUARD_ST"
        if "GW_OK" in c:
            body = self.decode_b64_cmd(c)
            self.b64_bodies[cmd] = body
            pm = re.search(r"^PCT=(\d+)", body, re.M)
            self.guard_pct = int(pm.group(1)) if pm else 0
            return 0, "GW_OK"
        if "setsid sh /data/adb/service.d/cbguard.sh" in c:
            self.guard = True
            return 0, ""
        if "GR_OK" in c:
            self.b64_bodies[cmd] = self.decode_b64_cmd(c)
            self.guard = False
            return 0, "GR_OK"

        if "CUR_OK" in c:
            if not self.rooted:
                return 1, "sh: su: not found"
            return 0, ("CUR_OK" if self.guard else "")
        if "CBINT_OK" in c:
            return (0, "CBINT_OK") if self.rooted else (1, "sh: su: not found")

        if c == "su -c id":
            return (0, "uid=0(root) gid=0(root) groups=0(root)") if self.rooted else (127, "sh: su: not found")

        if c == "echo cbok":
            return (0, "cbok") if self.adb_ok else (1, "error: device offline")

        if c == "ps -A":
            if self.booting:
                return 0, "USER PID PPID VSZ RSS WCHAN ADDR S NAME\nroot 1 0 1 1 0 0 S init\n"
            out_ps = SAMPLE_PS_WITH_MAGISK if self.magiskd else SAMPLE_PS_NO_MAGISK
            if self.xoay_running:
                out_ps += "u0_a120 4100 800 1000 500 0 0 S vn.cloudblue.xoay\n"
            if self.cbproxy_running:
                out_ps += "root 4200 1 1000 500 0 0 S cbproxy\n"
            return 0, out_ps

        if c == "getprop ro.product.model":
            return 0, self.model

        if c == "getprop ro.build.version.release":
            return 0, self.android

        if c == "pm list packages":
            return 0, "\n".join(f"package:{p}" for p in self.all_pkgs)

        if c == "pm list packages -3":
            return 0, "\n".join(f"package:{p}" for p in self.user_pkgs)

        if c == "pm list packages -U -3":
            return 0, "\n".join(f"package:{p} uid:{10100 + i}" for i, p in enumerate(self.user_pkgs))

        if c == "pm list packages -U":
            lines = ["package:android uid:1000", "package:com.android.chrome uid:10050", "package:com.topjohnwu.magisk uid:10099"]
            for i, p in enumerate(self.user_pkgs):
                lines.append(f"package:{p} uid:{10100 + i}")
            return 0, "\n".join(lines)

        if c == "pm list packages -d":
            return 0, "\n".join(f"package:{p}" for p in self.disabled_pkgs)

        if c.startswith("pm path "):
            pkg = c.split("pm path ", 1)[1].strip()
            if pkg in self.all_pkgs:
                return 0, f"package:/data/app/{pkg}/base.apk"
            return 1, ""

        if c.startswith("cmd package query-activities"):
            # 09/12: như máy thật — app đã tắt (disable-user) / biểu tượng đã ẩn (pm disable comp) không còn trong danh sách
            keep = []
            for ln in (self.launcher_out or "").splitlines():
                s = ln.strip()
                pkg = s.split("/", 1)[0]
                if s and (pkg in self.disabled_pkgs or s in self.hidden_icons):
                    continue
                keep.append(ln)
            return 0, "\n".join(keep) + "\n"

        if c.startswith("cmd package resolve-activity"):
            return 0, f"priority=0 preferredOrder=0 match=0x108000\n{self.home}\n"

        if c.startswith("cmd package set-home-activity "):
            self.home = c.split("set-home-activity ", 1)[1].strip()
            return 0, "Success"

        if c.startswith("su -c 'pm enable ") and c.endswith("'"):
            if not self.rooted:
                return 127, "sh: su: not found"
            comp = c[len("su -c 'pm enable "):-1]
            if comp in self.hidden_icons:
                self.hidden_icons.remove(comp)
            return 0, "Component {" + comp + "} new state: enabled"

        if c.startswith("su -c 'pm disable ") and c.endswith("'"):
            if not self.rooted:
                return 127, "sh: su: not found"
            comp = c[len("su -c 'pm disable "):-1]
            if comp not in self.hidden_icons:
                self.hidden_icons.append(comp)
            return 0, "Component {" + comp + "} new state: disabled"

        if c.startswith("pm disable-user --user 0 "):
            pkg = c.rsplit(None, 1)[1]
            if pkg not in self.disabled_pkgs:
                self.disabled_pkgs.append(pkg)
            return 0, f"Package {pkg} new state: disabled-user"

        if c.startswith("pm uninstall --user 0 ") or c.startswith("pm uninstall "):
            pkg = c.rsplit(None, 1)[1]
            if pkg in self.device_admin_pkgs:
                return 1, "Failure [DELETE_FAILED_DEVICE_POLICY_MANAGER]"
            if pkg in self.user_pkgs:
                self.user_pkgs.remove(pkg)
                if pkg in self.all_pkgs:
                    self.all_pkgs.remove(pkg)
                return 0, "Success"
            return 1, "Failure [DELETE_FAILED_INTERNAL_ERROR]"

        if c.startswith("pm clear "):
            return 0, "Success"

        if c == "dumpsys account":
            return 0, self.accounts_out

        if c == "locksettings get-disabled":
            return 0, self.lock_disabled

        if c.startswith("locksettings set-disabled "):
            self.lock_disabled = c.rsplit(None, 1)[1]
            return 0, ""

        if c.startswith("dumpsys window"):
            return 0, self.keyguard_out

        if c == "settings get global wifi_on":
            return 0, self.wifi_on

        if c == "svc wifi disable":
            self.wifi_on = "0"
            self.wifi_status = "Wifi is disabled"
            return 0, ""

        if c == "svc wifi enable":
            self.wifi_on = "1"
            self.wifi_status = SAMPLE_WIFI_STATUS_CONNECTED
            return 0, ""

        if c == "cmd wifi status":
            return 0, self.wifi_status

        if c == "cmd wifi list-networks":
            return 0, self.wifi_list

        if c.startswith("cmd wifi forget-network "):
            return 0, "Forget successful"

        if c == "ls -A /sdcard":
            return 0, "\n".join(self.sdcard_top)

        if c.startswith("ls -A /sdcard/"):
            return 0, self.sdcard_sub

        # 05/12 · B0 + B2: giả lập Magisk, wm size/density, xoay, GPS, proxy/cbproxy, clone user, freeform
        if c == "su -c 'command -v magisk'":
            if not self.rooted:
                return 127, "sh: su: not found"
            return (0, "/system/bin/magisk") if self.has_magisk_cmd else (127, "magisk: not found")

        if "com.topjohnwu.magisk_preferences.xml" in c:
            if not self.rooted:
                return 127, "sh: su: not found"
            if "AUTO_ALLOW" in c:
                return (0, "AUTO_ALLOW") if self.magisk_prefs_auto_allow else (1, "")
            if "su_auto_response" in c and ">2<" in c:
                self.magisk_prefs_auto_allow = True
                return 0, ""
            if "grep -v" in c and "su_auto_response" in c:
                self.magisk_prefs_auto_allow = False
                return 0, ""
            return 0, ""

        if "magisk --sqlite" in c:
            if not self.rooted:
                return 127, "sh: su: not found"
            if not self.has_magisk_cmd:
                return 127, "magisk: not found"
            if "DELETE FROM policies" in c:
                self.magisk_app_uids = []
                return 0, ""
            if "INTO policies" in c:
                m = re.search(r"VALUES\((\d+),", c)
                if m:
                    u = int(m.group(1))
                    if u not in self.magisk_app_uids:
                        self.magisk_app_uids.append(u)
                return 0, ""
            if "VALUES('root_access'," in c:
                m = re.search(r"VALUES\('root_access',(\d+)\)", c)
                if m:
                    self.magisk_root_access = int(m.group(1))
                return 0, ""
            if "VALUES('su_auto_response'," in c:
                m = re.search(r"VALUES\('su_auto_response',(\d+)\)", c)
                if m:
                    self.magisk_auto_response = int(m.group(1))
                return 0, ""
            if "SELECT value FROM settings WHERE key='root_access'" in c:
                return 0, f"value={self.magisk_root_access}"
            if "SELECT value FROM settings WHERE key='su_auto_response'" in c:
                return 0, f"value={self.magisk_auto_response}"
            if "SELECT uid FROM policies" in c:
                return 0, "\n".join(f"uid={u}" for u in self.magisk_app_uids)
            return 0, ""

        if c == "wm size":
            return 0, self.wm_size_out
        if c == "wm size reset":
            self.wm_size_out = "Physical size: 1440x3040"
            return 0, ""
        if c == "wm density":
            return 0, self.wm_density_out
        if c == "wm density reset":
            self.wm_density_out = "Physical density: 560"
            return 0, ""
        if c.startswith("wm density "):
            self.wm_density_out = f"Physical density: 560\nOverride density: {c.rsplit(None, 1)[1]}"
            return 0, ""
        if c == "settings get global cb_dpi_default":
            return 0, self.cb_dpi_default
        if c == "settings get system accelerometer_rotation":
            return 0, self.accel_rot
        if c.startswith("settings put system accelerometer_rotation "):
            self.accel_rot = c.rsplit(None, 1)[1]
            return 0, ""
        if c == "settings get system user_rotation":
            return 0, self.user_rot
        if c.startswith("settings put system user_rotation "):
            self.user_rot = c.rsplit(None, 1)[1]
            return 0, ""
        if c.startswith("am force-stop vn.cloudblue.xoay"):
            self.xoay_running = False
            return 0, ""
        if "remove-test-provider" in c:
            self.gps_mock_loc = ""
            return 0, ""
        if c == "appops set com.android.shell android:mock_location default":
            self.gps_mock_appop = "mock_location: default"
            return 0, ""
        if c.startswith("dumpsys location"):
            return 0, self.gps_mock_loc
        if c == "appops get com.android.shell android:mock_location":
            return 0, self.gps_mock_appop
        if c == "settings get global http_proxy":
            return 0, self.http_proxy
        if c == "settings delete global http_proxy":
            self.http_proxy = "null"
            return 0, ""
        if "cbproxy down" in c and "iptables" in c:
            self.cbproxy_running = False
            self.cbproxy_leftover_chk = ""
            return 0, ""
        if "[ -d /data/adb/cbproxy ]" in c:
            return 0, self.cbproxy_leftover_chk
        if c == "pm list users":
            lines = ["Users:"] + [f"  UserInfo{{{u}:{'Owner' if u == 0 else 'CloneTab'}:c13}} running" for u in self.users]
            return 0, "\n".join(lines)
        if c.startswith("pm remove-user ") or c.startswith("su -c 'pm remove-user "):
            m = re.search(r"pm remove-user (\d+)", c)
            if m:
                uid = int(m.group(1))
                if uid in self.users:
                    self.users.remove(uid)
            return 0, "Success: removed user"
        if c == "settings get global enable_freeform_support":
            return 0, self.freeform
        if c.startswith("settings put global enable_freeform_support "):
            self.freeform = c.rsplit(None, 1)[1]
            return 0, ""

        return 0, ""


def assert_safe_commands(testcase: unittest.TestCase, cmds, *, allow_reboot=False):
    """Đảm bảo KHÔNG BAO GIỜ phát lệnh khôi phục cài đặt gốc / wipe / MASTER_CLEAR (và reboot khi không cần)."""
    for cmd in cmds:
        low = cmd.lower()
        testcase.assertNotIn("wipe_data", low, f"Cấm lệnh wipe_data: {cmd}")
        testcase.assertNotIn("master_clear", low, f"Cấm lệnh MASTER_CLEAR: {cmd}")
        testcase.assertIsNone(re.search(r"\bwipe\b", low), f"Cấm lệnh wipe: {cmd}")
        if not allow_reboot:
            testcase.assertIsNone(re.search(r"\breboot\b", low), f"Không được reboot khi không cần: {cmd}")


# ---------------------------------------------------------------------------
# Test hàm thuần
# ---------------------------------------------------------------------------

class TestPureFunctions(unittest.TestCase):
    def test_parse_pkgs(self):
        out = "package:com.android.chrome\r\npackage:com.zalo.app  \n\nnot_a_pkg\npackage:com.android.chrome\n"
        self.assertEqual(rp.parse_pkgs(out), ["com.android.chrome", "com.zalo.app"])
        self.assertEqual(rp.parse_pkgs(""), [])
        self.assertEqual(rp.parse_pkgs(None), [])

    def test_parse_launcher_pkgs(self):
        pkgs = rp.parse_launcher_pkgs(SAMPLE_QUERY_LAUNCHER)
        self.assertEqual(
            pkgs,
            [
                "com.android.chrome",
                "com.android.settings",
                "com.android.vending",
                "com.sec.android.app.camera",
                "com.sec.android.app.sbrowser",
                "com.sec.android.gallery3d",
                "com.topjohnwu.magisk",
            ],
        )
        self.assertEqual(rp.parse_launcher_pkgs("No activities found\n"), [])

    def test_parse_home_activity(self):
        self.assertEqual(rp.parse_home_activity(SAMPLE_RESOLVE_HOME_CB), "vn.cloudblue.launcher/.Home")
        self.assertEqual(
            rp.parse_home_activity(SAMPLE_RESOLVE_HOME_SAMSUNG),
            "com.sec.android.app.launcher/.activities.LauncherActivity",
        )
        self.assertEqual(rp.parse_home_activity(""), "")

    def test_plan_disable_includes_bloat_and_ota_and_excludes_disabled(self):
        launcher = rp.parse_launcher_pkgs(SAMPLE_QUERY_LAUNCHER)
        all_pkgs = rp.parse_pkgs(SAMPLE_PM_LIST_ALL)
        already = ["com.sec.android.app.shealth", "com.sec.android.gallery3d"]
        plan = rp.plan_disable(launcher, all_pkgs, already)

        # Có app có icon không thuộc NEVER_TOUCH
        self.assertIn("com.sec.android.app.camera", plan)
        self.assertIn("com.sec.android.app.sbrowser", plan)
        # Có Samsung bloat + 2 gói OTA dù không có icon màn chính
        self.assertIn("com.wssyncmldm", plan)
        self.assertIn("com.sec.android.soagent", plan)
        self.assertIn("com.samsung.android.bixby.agent", plan)
        self.assertIn("com.sec.android.app.samsungapps", plan)
        self.assertIn("com.facebook.katana", plan)
        self.assertIn("com.microsoft.skydrive", plan)
        # Bỏ qua gói đã tắt
        self.assertNotIn("com.sec.android.app.shealth", plan)
        self.assertNotIn("com.sec.android.gallery3d", plan)
        # Sắp xếp ổn định
        self.assertEqual(plan, sorted(plan))

    def test_plan_disable_never_returns_never_touch(self):
        wildcard_protected = [
            "com.google.android.trichromelibrary_567213533",
            "com.android.providers.settings",
            "com.android.providers.downloads",
            "com.samsung.android.providers.media",
            "com.sec.imsservice",
            "com.android.telephony.ims",
            "com.samsung.android.wifi.resources",
            "com.android.bluetooth",
            "com.android.nfc",
            "com.samsung.android.nfc.agent",
        ]
        all_protected = sorted(rp.NEVER_TOUCH | set(wildcard_protected))
        plan = rp.plan_disable(all_protected, all_protected, [])
        self.assertEqual(plan, [])

    def test_plan_uninstall(self):
        now = [
            "vn.cloudblue.launcher",
            "com.topjohnwu.magisk",
            "com.android.chrome",
            "com.shop.pinned",
            "com.khach.game",
            "com.khach.tiktok",
            "com.example.wifihelper",
        ]
        baseline = ["vn.cloudblue.launcher"]
        res = rp.plan_uninstall(now, baseline, keep=["com.shop.pinned"])
        self.assertEqual(res, ["com.khach.game", "com.khach.tiktok"])

    def test_parse_accounts(self):
        # Không đếm trùng phần Account visibility
        self.assertEqual(rp.parse_accounts(SAMPLE_DUMPSYS_ACCOUNT_2), 2)
        self.assertEqual(rp.parse_accounts(SAMPLE_DUMPSYS_ACCOUNT_0), 0)
        self.assertEqual(rp.parse_accounts(""), 0)

        multi_user = (
            "User UserInfo{0:Owner:c13}:\n"
            "  Accounts: 1\n"
            "    Account {name=a@gmail.com, type=com.google}\n"
            "  Active Sessions:\n"
            "User UserInfo{10:Work:30}:\n"
            "  Accounts: 1\n"
            "    Account {name=work@corp.com, type=com.google}\n"
            "  Account visibility:\n"
            "    Account {name=work@corp.com, type=com.google}\n"
        )
        self.assertEqual(rp.parse_accounts(multi_user), 2)

    def test_parse_lock(self):
        self.assertEqual(rp.parse_lock("true\n", SAMPLE_KEYGUARD_NOT_SECURE), "none")
        self.assertEqual(rp.parse_lock("false\n", SAMPLE_KEYGUARD_NOT_SECURE), "swipe")
        self.assertEqual(rp.parse_lock("false\n", SAMPLE_KEYGUARD_SECURE), "secure")
        self.assertEqual(rp.parse_lock("true\n", SAMPLE_KEYGUARD_SECURE), "secure")
        self.assertEqual(rp.parse_lock("", "mIsSecure=true"), "secure")
        self.assertEqual(rp.parse_lock("false", "User 0:\n  CredentialType: PIN"), "secure")
        self.assertEqual(rp.parse_lock("false", "User 0:\n  CredentialType: NONE"), "swipe")
        self.assertEqual(rp.parse_lock("false", "User 0:\n  Quality: 0x20000"), "secure")
        self.assertEqual(rp.parse_lock("false", ""), "unknown")
        self.assertEqual(rp.parse_lock("", ""), "unknown")

    def test_parse_wifi_networks(self):
        self.assertEqual(
            rp.parse_wifi_networks(SAMPLE_WIFI_LIST),
            [
                (0, "CloudBlue_Shop_5G"),
                (1, "Khach Home WiFi"),
                (2, "Coffee Free"),
                (3, "Quoted Cafe"),
            ],
        )
        self.assertEqual(rp.parse_wifi_networks("No networks\n"), [])
        long_ssid = "Network Id      SSID                         Security type\n4               VeryLongCustomerWifiNetworkName32 wpa2-psk\n"
        self.assertEqual(rp.parse_wifi_networks(long_ssid), [(4, "VeryLongCustomerWifiNetworkName32")])

    def test_model_root_via_recovery(self):
        for m in ("SM-G970F", "SM-G973F", "SM-G975N", "SM-G977B", "G973U", "sm-g973f/ds"):
            self.assertTrue(rp.model_root_via_recovery(m), f"Phải True cho {m}")
        for m in ("SM-G960F", "SM-G980F", "SM-G971F", "SM-S908B", "Pixel 6", "", None):
            self.assertFalse(rp.model_root_via_recovery(m), f"Phải False cho {m}")

    def test_root_supported(self):
        self.assertEqual(
            rp.ROOT_MODELS,
            ("SM-G930", "SM-G935", "SM-G960", "SM-G965", "SM-G970", "SM-G973", "SM-G975", "SM-G977"),
        )
        for m in (
            "SM-G930F", "SM-G930FD", "SM-G935F",
            "SM-G960F", "SM-G965N",
            "SM-G970F", "SM-G973F", "SM-G975F", "SM-G977B",
            "SM_G973F", "g973f", "G960N", "g930fd", " sm_g965f ",
        ):
            self.assertTrue(rp.root_supported(m), f"Phải hỗ trợ tự root cho {m}")
        for m in ("SM-G950F", "SM-G980F", "SM-G971F", "SM-S908B", "Pixel 6", "Redmi Note 10", "", None):
            self.assertFalse(rp.root_supported(m), f"KHÔNG được hỗ trợ tự root cho {m}")

    def test_parse_sdcard_ls(self):
        top_clean = "\n".join(["Android"] + list(rp.STANDARD_SDCARD_DIRS))
        sub_clean = "\n\n".join(f"/sdcard/{d}:" for d in rp.STANDARD_SDCARD_DIRS)
        self.assertEqual(rp.parse_sdcard_ls(top_clean, sub_clean), [])

        top_dirty = top_clean + "\nbackup_khach.zip\n"
        sub_dirty = "/sdcard/DCIM:\n\n/sdcard/Download:\nhoadon.pdf\n"
        self.assertEqual(
            rp.parse_sdcard_ls(top_dirty, sub_dirty),
            ["backup_khach.zip", "/sdcard/Download/hoadon.pdf"],
        )

        # 05/12 — mẫu thật S10 Android 12: Audiobooks / Recordings là thư mục chuẩn, .thumbnails / .pending-* do hệ thống tạo
        top_s10 = "Alarms\nAndroid\nAudiobooks\nDCIM\nDocuments\nDownload\nMovies\nMusic\nNotifications\nPictures\nPodcasts\nRecordings\nRingtones\n"
        sub_s10 = ("/sdcard/Movies:\n.thumbnails\n\n/sdcard/Music:\n.thumbnails\n\n"
                   "/sdcard/Pictures:\n.pending-1733400000-anh.jpg\n.trashed-1733400000-cu.jpg\n")
        self.assertEqual(rp.parse_sdcard_ls(top_s10, sub_s10), [])
        self.assertEqual(rp.parse_sdcard_ls(top_s10, "/sdcard/Music:\n.thumbnails\nbai-hat-khach.mp3\n"),
                         ["/sdcard/Music/bai-hat-khach.mp3"])

    def test_verify_report_pass_and_fail(self):
        ok_state = {
            "extra_pkgs": [],
            "accounts": 0,
            "lock": "none",
            "sdcard_files": [],
            "home": "vn.cloudblue.launcher/.Home",
        }
        r = rp.verify_report(ok_state)
        self.assertTrue(r["ok"])
        self.assertEqual(r["issues"], [])

        # Khoá kiểu vuốt vẫn không phải khoá bảo mật -> đạt
        r_swipe = rp.verify_report(dict(ok_state, lock="swipe"))
        self.assertTrue(r_swipe["ok"])

        # Đủ 5 lỗi
        bad_state = {
            "extra_pkgs": ["com.khach.app"],
            "accounts": 2,
            "lock": "secure",
            "sdcard_files": ["/sdcard/Download/a.jpg"],
            "home": "com.sec.android.app.launcher/.activities.LauncherActivity",
        }
        rb = rp.verify_report(bad_state)
        self.assertFalse(rb["ok"])
        self.assertEqual(len(rb["issues"]), 5)
        joined = " | ".join(rb["issues"])
        self.assertIn("app lạ", joined)
        self.assertIn("2 tài khoản", joined)
        self.assertIn("khoá bảo mật", joined)
        self.assertIn("/sdcard", joined)
        self.assertIn("CloudBlue", joined)

        # sdcard_files dạng số nguyên > 0 & lock unknown
        r_int = rp.verify_report(dict(ok_state, sdcard_files=3, lock="unknown"))
        self.assertFalse(r_int["ok"])
        self.assertEqual(len(r_int["issues"]), 2)


# ---------------------------------------------------------------------------
# Test lớp Dev với sh giả
# ---------------------------------------------------------------------------

class TestDevLifecycle(unittest.TestCase):
    def test_has_root_and_magisk_up(self):
        p_yes = FakePhone(rooted=True, magiskd=True)
        dev_yes = rp.Dev(p_yes.sh, model="SM-G973F", log=lambda *a: None)
        self.assertTrue(dev_yes.has_root())
        self.assertTrue(dev_yes.magisk_up())

        p_no = FakePhone(rooted=False, magiskd=False)
        dev_no = rp.Dev(p_no.sh, model="SM-G973F", log=lambda *a: None)
        self.assertFalse(dev_no.has_root())
        self.assertFalse(dev_no.magisk_up())

    def test_snapshot(self):
        phone = FakePhone(
            model="SM-G973F",
            android="12",
            user_pkgs=["vn.cloudblue.launcher"],
            disabled_pkgs=["com.wssyncmldm"],
            home=rp.LAUNCHER_HOME,
        )
        dev = rp.Dev(phone.sh, log=lambda *a: None)
        snap = dev.snapshot()
        self.assertEqual(snap["user_pkgs"], ["vn.cloudblue.launcher"])
        self.assertEqual(snap["disabled"], ["com.wssyncmldm"])
        self.assertEqual(snap["home"], rp.LAUNCHER_HOME)
        self.assertEqual(snap["wifi_ssid"], "CloudBlue_Shop_5G")
        self.assertEqual(snap["android"], "12")
        self.assertEqual(snap["model"], "SM-G973F")
        assert_safe_commands(self, phone.cmds, allow_reboot=False)

    def test_prep_installs_launcher_and_idempotent(self):
        pkgs_no_launcher = [p for p in rp.parse_pkgs(SAMPLE_PM_LIST_ALL) if p != rp.LAUNCHER_PKG]
        phone = FakePhone(
            all_pkgs=pkgs_no_launcher,
            user_pkgs=[],
            home="com.sec.android.app.launcher/.activities.LauncherActivity",
            lock_disabled="false",
            keyguard_out=SAMPLE_KEYGUARD_NOT_SECURE,
        )
        dev = rp.Dev(phone.sh, install=phone.install, model="SM-G973F", log=lambda *a: None)

        res1 = dev.prep(launcher_apk=r"C:\blue\cblauncher.apk")
        self.assertEqual(phone.installs, [r"C:\blue\cblauncher.apk"])
        self.assertEqual(res1["home"], rp.LAUNCHER_HOME)
        self.assertIn("com.wssyncmldm", res1["disabled"])
        self.assertIn("com.sec.android.soagent", res1["disabled"])
        self.assertIn("com.sec.android.app.sbrowser", res1["disabled"])
        self.assertNotIn("com.android.chrome", res1["disabled"])
        self.assertNotIn("com.android.vending", res1["disabled"])
        self.assertIn("settings put global adb_allowed_connection_time 0", phone.cmds)
        self.assertIn("locksettings set-disabled true", phone.cmds)
        self.assertIn("settings put global ota_disable_automatic_update 1", phone.cmds)
        self.assertIn("settings put system screen_off_timeout 60000", phone.cmds)
        self.assertIn("settings put global stay_on_while_plugged_in 0", phone.cmds)
        self.assertIn(f"cmd package set-home-activity {rp.LAUNCHER_HOME}", phone.cmds)
        self.assertEqual(res1["baseline"]["model"], "SM-G973F")

        # Chạy lại lần 2 -> không cài lại APK, không tắt thêm app nào
        res2 = dev.prep(launcher_apk=r"C:\blue\cblauncher.apk")
        self.assertEqual(len(phone.installs), 1)
        self.assertEqual(res2["disabled"], [])
        assert_safe_commands(self, phone.cmds, allow_reboot=False)

    def test_prep_hides_magisk_icon(self):
        # 20/12r1: chủ muốn chỉ còn CH Play + Chrome, root ở mục Công cụ → ẩn biểu tượng Magisk, gói vẫn bật (cần root)
        pkgs = sorted(set(rp.parse_pkgs(SAMPLE_PM_LIST_ALL)) | {"com.topjohnwu.magisk"})
        phone = FakePhone(all_pkgs=pkgs, launcher_out=SAMPLE_QUERY_LAUNCHER + "\ncom.topjohnwu.magisk/.ui.MainActivity\n")
        dev = rp.Dev(phone.sh, model="SM-G973F", log=lambda *a: None)
        res = dev.prep()
        self.assertIn("com.topjohnwu.magisk/.ui.MainActivity", res["hidden_icons"])
        self.assertIn("com.topjohnwu.magisk/.ui.MainActivity", phone.hidden_icons)
        self.assertNotIn("com.topjohnwu.magisk", res["disabled"])
        self.assertFalse(any(c.startswith("pm disable-user --user 0 com.topjohnwu.magisk") for c in phone.cmds))
        assert_safe_commands(self, phone.cmds, allow_reboot=False)

        # không root → không gọi su, prep vẫn chạy xong
        phone2 = FakePhone(all_pkgs=pkgs, rooted=False)
        res2 = rp.Dev(phone2.sh, model="SM-G973F", log=lambda *a: None).prep()
        self.assertEqual(res2["hidden_icons"], [])
        self.assertFalse(any("su -c 'pm " in c for c in phone2.cmds))

    def test_prep_skips_locksettings_when_secure(self):
        phone = FakePhone(lock_disabled="false", keyguard_out=SAMPLE_KEYGUARD_SECURE)
        dev = rp.Dev(phone.sh, model="SM-G973F", log=lambda *a: None)
        dev.prep()
        self.assertNotIn("locksettings set-disabled true", phone.cmds)
        assert_safe_commands(self, phone.cmds, allow_reboot=False)

    def test_sleep_and_wake_commands(self):
        phone = FakePhone(wifi_on="1")
        dev = rp.Dev(phone.sh, model="SM-G973F", log=lambda *a: None)

        # sleep mặc định (wifi_off=False)
        self.assertTrue(dev.sleep())
        self.assertIn("svc power stayon false", phone.cmds)
        self.assertIn("settings put system screen_off_timeout 15000", phone.cmds)
        self.assertIn("input keyevent 223", phone.cmds)
        self.assertNotIn("svc wifi disable", phone.cmds)

        # sleep(wifi_off=True)
        phone.cmds.clear()
        self.assertTrue(dev.sleep(wifi_off=True))
        self.assertIn("svc wifi disable", phone.cmds)
        self.assertEqual(phone.wifi_on, "0")

        # wake(stay=True) khi wifi đang tắt -> phải bật wifi + stayon usb
        phone.cmds.clear()
        self.assertTrue(dev.wake(stay=True))
        self.assertIn("svc wifi enable", phone.cmds)
        self.assertIn("input keyevent 224", phone.cmds)
        self.assertIn("wm dismiss-keyguard", phone.cmds)
        self.assertIn("svc power stayon usb", phone.cmds)
        self.assertIn("settings put system screen_off_timeout 600000", phone.cmds)

        # wake(stay=False) khi wifi đã bật -> không bật lại wifi, không stayon usb
        phone.cmds.clear()
        self.assertTrue(dev.wake(stay=False))
        self.assertNotIn("svc wifi enable", phone.cmds)
        self.assertNotIn("svc power stayon usb", phone.cmds)
        self.assertIn("input keyevent 224", phone.cmds)
        self.assertIn("wm dismiss-keyguard", phone.cmds)
        assert_safe_commands(self, phone.cmds, allow_reboot=False)

    def test_soft_wipe_rooted_s10_reboots_recovery(self):
        base_pkgs = rp.parse_pkgs(SAMPLE_PM_LIST_ALL)
        phone = FakePhone(
            model="SM-G973F",
            rooted=True,
            all_pkgs=base_pkgs + ["com.khach.game", "com.khach.chat", "com.shop.keep"],
            user_pkgs=["vn.cloudblue.launcher", "com.khach.game", "com.khach.chat", "com.shop.keep"],
            accounts_out=SAMPLE_DUMPSYS_ACCOUNT_2,
        )
        dev = rp.Dev(phone.sh, model="SM-G973F", log=lambda *a: None)
        baseline = {"user_pkgs": ["vn.cloudblue.launcher"], "model": "SM-G973F"}

        rep = dev.soft_wipe(baseline, keep=["com.shop.keep"], shop_ssid="CloudBlue_Shop_5G")

        self.assertEqual(rep["removed"], ["com.khach.chat", "com.khach.game"])
        self.assertTrue(rep["need_reboot"])
        self.assertEqual(rep["issues"], [])

        # Kiểm tra lệnh quan trọng
        self.assertIn("am force-stop com.khach.game", phone.cmds)
        self.assertIn("pm uninstall --user 0 com.khach.game", phone.cmds)
        self.assertIn("pm uninstall com.khach.game", phone.cmds)
        self.assertNotIn("pm uninstall --user 0 com.shop.keep", phone.cmds)

        for pkg in rp.CLEAR_PKGS:
            self.assertIn(f"pm clear {pkg}", phone.cmds)

        self.assertTrue(
            any("rm -f /data/system_ce/0/accounts_ce.db*" in c and c.startswith("su -c") for c in phone.cmds)
        )
        self.assertTrue(
            any(
                "find /data/media/0 -mindepth 1 -maxdepth 1 ! -name Android -exec rm -rf {} +" in c
                and c.startswith("su -c")
                for c in phone.cmds
            )
        )
        self.assertTrue(any(c.startswith("mkdir -p /sdcard/DCIM") and "/sdcard/Podcasts" in c for c in phone.cmds))

        # Wi-Fi: quên mạng khác shop_ssid, KHÔNG quên shop_ssid (id 0)
        self.assertNotIn("cmd wifi forget-network 0", phone.cmds)
        self.assertIn("cmd wifi forget-network 1", phone.cmds)
        self.assertIn("cmd wifi forget-network 2", phone.cmds)
        self.assertIn("cmd wifi forget-network 3", phone.cmds)

        # S10 -> reboot recovery (không phải reboot thường)
        self.assertIn("reboot recovery", phone.cmds)
        self.assertNotIn("reboot", phone.cmds)
        assert_safe_commands(self, phone.cmds, allow_reboot=True)

    def test_soft_wipe_rooted_non_s10_reboots_normal(self):
        phone = FakePhone(model="SM-G960F", rooted=True)
        dev = rp.Dev(phone.sh, model="SM-G960F", log=lambda *a: None)
        rep = dev.soft_wipe({"user_pkgs": ["vn.cloudblue.launcher"], "model": "SM-G960F"})

        self.assertTrue(rep["need_reboot"])
        self.assertIn("reboot", phone.cmds)
        self.assertNotIn("reboot recovery", phone.cmds)
        # shop_ssid=None -> không quên wifi nào
        self.assertFalse(any("forget-network" in c for c in phone.cmds))
        assert_safe_commands(self, phone.cmds, allow_reboot=True)

    def test_soft_wipe_non_root_no_su_no_reboot_and_reports_issues(self):
        phone = FakePhone(
            model="SM-G973F",
            rooted=False,
            magiskd=False,
            all_pkgs=rp.parse_pkgs(SAMPLE_PM_LIST_ALL) + ["com.khach.app", "com.khach.admin"],
            user_pkgs=["vn.cloudblue.launcher", "com.khach.app", "com.khach.admin"],
            accounts_out=SAMPLE_DUMPSYS_ACCOUNT_2,
            lock_disabled="false",
            keyguard_out=SAMPLE_KEYGUARD_SECURE,
            sdcard_top=["Android", "DCIM", "Download", "My Folder (1)", "note.txt"],
            device_admin_pkgs={"com.khach.admin"},
        )
        dev = rp.Dev(phone.sh, model="SM-G973F", log=lambda *a: None)
        rep = dev.soft_wipe({"user_pkgs": ["vn.cloudblue.launcher"]})

        self.assertEqual(rep["removed"], ["com.khach.app"])
        self.assertFalse(rep["need_reboot"])

        # Không có bất kỳ lệnh su nào ngoài bước kiểm tra has_root() (`su -c id`, `su 0 id`, dò SUPATH)
        non_probe_su = [
            c for c in phone.cmds
            if c not in ("su -c id", "su 0 id") and "SUPATH=" not in c and re.search(r"\bsu\b", c)
        ]
        self.assertEqual(non_probe_su, [], f"Không root nhưng vẫn phát lệnh su: {non_probe_su}")

        # Không reboot vì need_reboot=False, không cố phá khoá
        assert_safe_commands(self, phone.cmds, allow_reboot=False)
        self.assertNotIn("locksettings set-disabled true", phone.cmds)

        # Xoá từng mục trong /sdcard trừ Android, có quote tên chứa khoảng trắng
        self.assertIn("rm -rf '/sdcard/My Folder (1)'", phone.cmds)
        self.assertIn("rm -rf /sdcard/note.txt", phone.cmds)
        self.assertFalse(any("/sdcard/Android" in c and "rm -rf" in c for c in phone.cmds))

        # Có đủ 3 issue: device admin, tài khoản, khoá màn hình
        joined = " | ".join(rep["issues"])
        self.assertIn("device admin", joined)
        self.assertIn("còn tài khoản — cần admin xoá tay", joined)
        self.assertIn("khách đặt mã khoá màn hình — cần admin xử lý", joined)

    def test_verify_clean_and_dirty(self):
        clean_phone = FakePhone(
            user_pkgs=["vn.cloudblue.launcher"],
            accounts_out=SAMPLE_DUMPSYS_ACCOUNT_0,
            lock_disabled="true",
            keyguard_out=SAMPLE_KEYGUARD_NOT_SECURE,
            home=rp.LAUNCHER_HOME,
        )
        dev_ok = rp.Dev(clean_phone.sh, model="SM-G973F", log=lambda *a: None)
        dev_ok.hide_extra_apps()                       # 09/12: máy sạch = đã ẩn mọi app trừ Chrome + CH Play
        r_ok = dev_ok.verify({"user_pkgs": ["vn.cloudblue.launcher"]})
        self.assertTrue(r_ok["ok"])
        self.assertEqual(r_ok["issues"], [])

        dirty_phone = FakePhone(
            user_pkgs=["vn.cloudblue.launcher", "com.khach.leftover"],
            accounts_out=SAMPLE_DUMPSYS_ACCOUNT_2,
            lock_disabled="false",
            keyguard_out=SAMPLE_KEYGUARD_SECURE,
            sdcard_sub="/sdcard/Download:\nsecret.pdf\n",
            home="com.sec.android.app.launcher/.activities.LauncherActivity",
        )
        dev_bad = rp.Dev(dirty_phone.sh, model="SM-G973F", log=lambda *a: None)
        r_bad = dev_bad.verify({"user_pkgs": ["vn.cloudblue.launcher"]})
        self.assertFalse(r_bad["ok"])
        self.assertEqual(len(r_bad["issues"]), 7)          # 09/12: + app thừa ngoài Chrome/CH Play · 20/12r1: + còn biểu tượng Magisk

    def test_ensure_root(self):
        # 1. Đã có magiskd -> True, không reboot
        p1 = FakePhone(model="SM-G973F", magiskd=True)
        d1 = rp.Dev(p1.sh, model="SM-G973F", log=lambda *a: None)
        self.assertIs(d1.ensure_root("SM-G973F"), True)
        assert_safe_commands(self, p1.cmds, allow_reboot=False)

        # 2. S10 chưa có magiskd -> reboot recovery -> "rebooting"
        p2 = FakePhone(model="SM-G973F", magiskd=False)
        d2 = rp.Dev(p2.sh, model="SM-G973F", log=lambda *a: None)
        self.assertEqual(d2.ensure_root("SM-G973F"), "rebooting")
        self.assertIn("reboot recovery", p2.cmds)
        assert_safe_commands(self, p2.cmds, allow_reboot=True)

        # 3. Máy khác chưa có magiskd -> False, không reboot
        p3 = FakePhone(model="SM-G960F", magiskd=False)
        d3 = rp.Dev(p3.sh, model="SM-G960F", log=lambda *a: None)
        self.assertIs(d3.ensure_root("SM-G960F"), False)
        assert_safe_commands(self, p3.cmds, allow_reboot=False)

    def test_root_state(self):
        no_magisk_pkgs = [p for p in rp.parse_pkgs(SAMPLE_PM_LIST_ALL) if p != "com.topjohnwu.magisk"]

        # 1. Đã có root -> "root"
        p_root = FakePhone(rooted=True, magiskd=True)
        self.assertEqual(rp.Dev(p_root.sh, log=lambda *a: None).root_state(), "root")
        assert_safe_commands(self, p_root.cmds, allow_reboot=False)

        # 2. Chưa có su nhưng đã cài Magisk app -> "magisk_no_root"
        p_apk = FakePhone(rooted=False, magiskd=False)
        self.assertEqual(rp.Dev(p_apk.sh, log=lambda *a: None).root_state(), "magisk_no_root")

        # 3. Chưa có su, không thấy Magisk app, nhưng magiskd đang chạy -> "magisk_no_root"
        p_daemon = FakePhone(rooted=False, magiskd=True, all_pkgs=no_magisk_pkgs)
        self.assertEqual(rp.Dev(p_daemon.sh, log=lambda *a: None).root_state(), "magisk_no_root")

        # 4. Không root, không Magisk app, không magiskd -> "none"
        p_none = FakePhone(rooted=False, magiskd=False, all_pkgs=no_magisk_pkgs)
        self.assertEqual(rp.Dev(p_none.sh, log=lambda *a: None).root_state(), "none")
        assert_safe_commands(self, p_none.cmds, allow_reboot=False)

        # 5. 05/12: adb chập chờn -> "unknown" (KHÔNG coi là chưa root, không chạy su)
        p_off = FakePhone(rooted=True, magiskd=True)
        p_off.adb_ok = False
        self.assertEqual(rp.Dev(p_off.sh, log=lambda *a: None).root_state(), "unknown")
        self.assertNotIn("su -c id", p_off.cmds)

        # 6. 05/12: Android chưa lên hẳn (chưa có system_server) + chưa đọc được Magisk -> "unknown"
        p_boot = FakePhone(rooted=False, magiskd=False, all_pkgs=no_magisk_pkgs)
        p_boot.booting = True
        self.assertEqual(rp.Dev(p_boot.sh, log=lambda *a: None).root_state(), "unknown")

    def test_b0_magisk_lockdown_in_prep_and_verify(self):
        # 05/12 · B0: prep() đặt root_access=2 + su_auto_response=1 + xoá policies app
        phone = FakePhone(rooted=True)
        phone.magisk_root_access = 3
        phone.magisk_auto_response = 0
        phone.magisk_app_uids = [10123, 10200]
        dev = rp.Dev(phone.sh, model="SM-G973F", log=lambda *a: None)
        res = dev.prep()
        self.assertTrue(res["magisk_locked"])
        self.assertEqual(phone.magisk_root_access, 2)
        self.assertEqual(phone.magisk_auto_response, 1)
        self.assertEqual(phone.magisk_app_uids, [])
        self.assertTrue(any("VALUES('root_access',2)" in c for c in phone.cmds))
        self.assertTrue(any("VALUES('su_auto_response',1)" in c for c in phone.cmds))
        self.assertTrue(dev.verify({"user_pkgs": ["vn.cloudblue.launcher"]})["ok"])

        # verify() bắt lỗi khi root_access / su_auto_response / policies sai
        phone.magisk_root_access = 3
        phone.magisk_auto_response = 0
        phone.magisk_app_uids = [10199]
        v_bad = dev.verify({"user_pkgs": ["vn.cloudblue.launcher"]})
        self.assertFalse(v_bad["ok"])
        joined = " | ".join(v_bad["issues"])
        self.assertIn("root_access=3", joined)
        self.assertIn("su_auto_response=0", joined)
        self.assertIn("10199", joined)

        # Không có lệnh magisk → bỏ qua, không crash, verify ghi issue
        phone_nm = FakePhone(rooted=True)
        phone_nm.has_magisk_cmd = False
        dev_nm = rp.Dev(phone_nm.sh, model="SM-G973F", log=lambda *a: None)
        res_nm = dev_nm.prep()
        self.assertFalse(res_nm["magisk_locked"])
        v_nm = dev_nm.verify({"user_pkgs": ["vn.cloudblue.launcher"]})
        self.assertFalse(v_nm["ok"])
        self.assertIn("không có lệnh magisk", " | ".join(v_nm["issues"]))

    def test_b2_soft_wipe_resets_all_customer_tools_and_verify_catches_leftovers(self):
        # 05/12 · B2: máy bẩn đủ mọi mục khách đổi (kích thước, DPI, xoay, GPS, http_proxy, cbproxy, clone user, freeform, Magisk)
        phone = FakePhone(model="SM-G973F", rooted=True)
        phone.wm_size_out = "Physical size: 1440x3040\nOverride size: 720x1520"
        phone.wm_density_out = "Physical density: 560\nOverride density: 320"
        phone.accel_rot = "1"
        phone.user_rot = "1"
        phone.xoay_running = True
        phone.gps_mock_loc = "TestProvider gps enabled=true"
        phone.gps_mock_appop = "mock_location: allow"
        phone.http_proxy = "1.2.3.4:8080"
        phone.cbproxy_running = True
        phone.cbproxy_leftover_chk = "DIR\n-N CBPX"
        phone.users = [0, 10, 11]
        phone.freeform = "1"
        phone.magisk_root_access = 3
        phone.magisk_auto_response = 0
        phone.magisk_app_uids = [10123]

        dev = rp.Dev(phone.sh, model="SM-G973F", log=lambda *a: None)
        # Trước khi xoá sạch → verify phải bắt đủ hết mọi mục sót
        v_before = dev.verify({"user_pkgs": ["vn.cloudblue.launcher"]})
        self.assertFalse(v_before["ok"])
        j_before = " | ".join(v_before["issues"])
        for kw in (
            "wm size", "wm density", "xoay màn hình", "GPS mock",
            "http_proxy", "cbproxy", "người dùng clone", "freeform",
            "root_access=3", "su_auto_response=0", "10123",
        ):
            self.assertIn(kw, j_before, f"verify() bỏ sót mục: {kw}")

        # Chạy soft_wipe → trả sạch mọi mục
        rep = dev.soft_wipe({"user_pkgs": ["vn.cloudblue.launcher"], "model": "SM-G973F"})
        self.assertEqual(rep["issues"], [])
        self.assertIn("wm size reset", phone.cmds)
        self.assertIn("wm density reset", phone.cmds)
        self.assertIn("pm remove-user 10", phone.cmds)
        self.assertIn("pm remove-user 11", phone.cmds)
        self.assertIn("settings delete global http_proxy", phone.cmds)
        self.assertIn("settings put global enable_freeform_support 0", phone.cmds)
        self.assertIn("appops set com.android.shell android:mock_location default", phone.cmds)
        self.assertEqual(phone.users, [0])

        # Sau soft_wipe → verify đạt 100%
        v_after = dev.verify({"user_pkgs": ["vn.cloudblue.launcher"]})
        self.assertTrue(v_after["ok"], v_after)

        # Kiểm trường hợp có cb_dpi_default → trả về đúng mức đó thay vì reset
        phone2 = FakePhone(model="SM-G960F", rooted=True)
        phone2.cb_dpi_default = "450"
        phone2.wm_density_out = "Physical density: 560\nOverride density: 320"
        dev2 = rp.Dev(phone2.sh, model="SM-G960F", log=lambda *a: None)
        dev2.soft_wipe({"user_pkgs": ["vn.cloudblue.launcher"], "model": "SM-G960F"})
        self.assertIn("wm density 450", phone2.cmds)
        self.assertTrue(dev2.verify({"user_pkgs": ["vn.cloudblue.launcher"]})["ok"])

    def test_e_termux_root_revoked_on_soft_wipe(self):
        # 05/12 · E: khách cài Termux + bật root (realtools.real_rootcfg_set) → hết thuê soft_wipe thu hồi hoàn toàn (policies uid>=10000 + root_access=2)
        import realtools as rt
        phone = FakePhone(
            model="SM-G973F",
            rooted=True,
            all_pkgs=rp.parse_pkgs(SAMPLE_PM_LIST_ALL) + ["com.termux"],
            user_pkgs=["vn.cloudblue.launcher", "com.termux"],
        )
        ok_s, _ = rt.real_rootcfg_set(lambda cmd, timeout=20: phone.sh(cmd, timeout)[1], True, ["com.termux"])
        self.assertTrue(ok_s)
        self.assertEqual(phone.magisk_root_access, 3)
        self.assertEqual(phone.magisk_app_uids, [10101])

        dev = rp.Dev(phone.sh, model="SM-G973F", log=lambda *a: None)
        rep = dev.soft_wipe({"user_pkgs": ["vn.cloudblue.launcher"], "model": "SM-G973F"})
        self.assertIn("com.termux", rep["removed"])
        self.assertEqual(phone.magisk_app_uids, [])
        self.assertEqual(phone.magisk_root_access, 2)
        self.assertEqual(phone.magisk_auto_response, 1)
        self.assertTrue(any("DELETE FROM policies WHERE uid >= 10000" in c for c in phone.cmds))
        self.assertTrue(any("VALUES('root_access',2)" in c for c in phone.cmds))
        self.assertTrue(dev.verify({"user_pkgs": ["vn.cloudblue.launcher"]})["ok"])


class TestRootAll(unittest.TestCase):
    """05/12 · F: chế độ root toàn máy trên máy thật (Magisk 31.1)."""

    def test_build_rootcfg_cmds_all_apps(self):
        import realtools as rt
        cmds_all = rt.build_rootcfg_cmds(True, [10050, 10123, 999, 10123], all_apps=True)
        joined = "\n".join(cmds_all)
        self.assertIn("DELETE FROM policies WHERE uid >= 10000", joined)
        self.assertIn(f"VALUES('root_access',{rt.MAGISK_ROOT_APPS_AND_ADB})", joined)
        self.assertIn(f"VALUES('su_auto_response',{rt.MAGISK_SU_AUTO_ALLOW})", joined)
        self.assertIn("VALUES(10050,2,0,1,0)", joined)
        self.assertIn("VALUES(10123,2,0,1,0)", joined)
        self.assertNotIn("VALUES(999,", joined)

        # Tắt (on=False) giữ nguyên như cũ kể cả khi truyền all_apps=True
        cmds_off = rt.build_rootcfg_cmds(False, [10123], all_apps=True)
        joined_off = "\n".join(cmds_off)
        self.assertIn(f"VALUES('root_access',{rt.MAGISK_ROOT_ADB_ONLY})", joined_off)
        self.assertIn(f"VALUES('su_auto_response',{rt.MAGISK_SU_AUTO_DENY})", joined_off)
        self.assertNotIn("INTO policies", joined_off)

    def test_build_magisk_autoresp_cmd_contents(self):
        import realtools as rt
        c_on = rt.build_magisk_autoresp_cmd(True)
        c_off = rt.build_magisk_autoresp_cmd(False)
        for c in (c_on, c_off):
            self.assertTrue(c.startswith("su -c '") and c.endswith("'"))
            self.assertIn(rt.MAGISK_PREFS, c)
            self.assertIn("chown", c)
            self.assertIn("chmod 660", c)
            self.assertIn("restorecon", c)
            self.assertIn("am force-stop com.topjohnwu.magisk", c)
        self.assertIn("su_auto_response", c_on)
        self.assertIn(">2<", c_on)
        self.assertIn("grep -v", c_off)

    def test_build_magisk_autoresp_cmd_runs_on_xml(self):
        import realtools as rt
        sh_bin = shutil.which("sh") or next(
            (p for p in (r"C:\Program Files\Git\bin\sh.exe", r"C:\Program Files\Git\usr\bin\sh.exe") if os.path.isfile(p)),
            None,
        )
        if not sh_bin:
            self.skipTest("cần sh để chạy thử lệnh sửa prefs XML")
        root = tempfile.mkdtemp(prefix="magisk_prefs_")
        try:
            prefs = os.path.join(root, "shared_prefs", "com.topjohnwu.magisk_preferences.xml")
            prefs_sh = prefs.replace("\\", "/")
            bin_dir = os.path.join(root, "bin")
            os.makedirs(bin_dir, exist_ok=True)
            for name in ("chown", "restorecon", "am"):
                fp = os.path.join(bin_dir, name)
                with open(fp, "w", newline="\n", encoding="utf-8") as f:
                    f.write("#!/bin/sh\nexit 0\n")
                os.chmod(fp, 0o755)
            env = dict(os.environ, PATH=bin_dir + os.pathsep + os.environ.get("PATH", ""))

            def run_inner(allow):
                cmd = rt.build_magisk_autoresp_cmd(allow, prefs_path=prefs_sh)
                inner = cmd[len("su -c '"):-1]
                r = subprocess.run([sh_bin, "-c", inner], env=env, capture_output=True, text=True, timeout=30)
                self.assertEqual(r.returncode, 0, r.stderr)
                with open(prefs, encoding="utf-8") as rf:
                    return rf.read()

            # 1. Tệp chưa có → tự tạo XML hợp lệ có su_auto_response=2
            xml1 = run_inner(True)
            self.assertIn('<?xml version="1.0" encoding="utf-8" standalone="yes" ?>', xml1)
            self.assertIn('<string name="su_auto_response">2</string>', xml1)
            self.assertIn("</map>", xml1)

            # 2. Tệp đã có nhưng CHƯA có khoá → chèn trước </map> và giữ khoá cũ
            with open(prefs, "w", newline="\n", encoding="utf-8") as f:
                f.write("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n    <boolean name=\"dark_theme\" value=\"true\" />\n</map>\n")
            xml2 = run_inner(True)
            self.assertIn('name="dark_theme"', xml2)
            self.assertIn('<string name="su_auto_response">2</string>', xml2)
            self.assertLess(xml2.index("su_auto_response"), xml2.index("</map>"))

            # 3. Tệp đã có khoá giá trị cũ (0) → thay thành 2, không nhân đôi dòng
            with open(prefs, "w", newline="\n", encoding="utf-8") as f:
                f.write("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n    <string name=\"su_auto_response\">0</string>\n</map>\n")
            xml3 = run_inner(True)
            self.assertEqual(xml3.count('name="su_auto_response"'), 1)
            self.assertIn('<string name="su_auto_response">2</string>', xml3)

            # 4. Tắt (allow=False) → su_auto_response = 1 (tự từ chối), giữ khoá khác, không nhân đôi
            with open(prefs, "w", newline="\n", encoding="utf-8") as f:
                f.write("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n    <boolean name=\"dark_theme\" value=\"true\" />\n    <string name=\"su_auto_response\">2</string>\n</map>\n")
            xml4 = run_inner(False)
            self.assertIn('name="dark_theme"', xml4)
            self.assertEqual(xml4.count('name="su_auto_response"'), 1)
            self.assertIn('<string name="su_auto_response">1</string>', xml4)

            # 5. Tệp rỗng dạng Android "<map />" (đúng như S10 thật) → ghi XML đầy đủ có khoá
            with open(prefs, "w", newline="\n", encoding="utf-8") as f:
                f.write("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map />\n")
            xml5 = run_inner(True)
            self.assertIn("<map>", xml5)
            self.assertIn('<string name="su_auto_response">2</string>', xml5)
            self.assertNotIn("<map />", xml5)

            # 6. Ghi ĐÈ TẠI CHỖ (giữ inode → giữ chủ / quyền / nhãn SELinux app), không để lại tệp tạm
            ino = os.stat(prefs).st_ino
            run_inner(False)
            if ino:
                self.assertEqual(os.stat(prefs).st_ino, ino)
            self.assertEqual([n for n in os.listdir(os.path.dirname(prefs)) if n != os.path.basename(prefs)], [])
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_real_all_uids_filters_magisk_and_launcher(self):
        import realtools as rt
        out = "\n".join([
            "package:android uid:1000",
            "package:com.android.shell uid:2000",
            "package:com.android.chrome uid:10050",
            "package:com.topjohnwu.magisk uid:10099",
            "package:vn.cloudblue.launcher uid:10100",
            "package:com.termux uid:10123",
            "package:com.roblox.client uid:10124",
            "package:com.shared.b uid:10124",
        ])
        uids = rt.real_all_uids(lambda cmd, t=25: out if cmd == "pm list packages -U" else "")
        self.assertEqual(uids, [10050, 10123, 10124])

    def test_real_rootall_get_set_and_corrupt_file(self):
        import realtools as rt
        d = tempfile.mkdtemp(prefix="ra_store_")
        try:
            fp = os.path.join(d, "logs", "real-rootall.json")
            self.assertFalse(rt.real_rootall_get(fp, "SER1"))
            rt.real_rootall_set(fp, "SER1", True)
            self.assertTrue(rt.real_rootall_get(fp, "SER1"))
            self.assertFalse(rt.real_rootall_get(fp, "SER2"))
            rt.real_rootall_set(fp, "SER1", False)
            self.assertFalse(rt.real_rootall_get(fp, "SER1"))
            # Tệp hỏng → False, không văng
            with open(fp, "w", encoding="utf-8") as f:
                f.write("{hỏng json")
            self.assertFalse(rt.real_rootall_get(fp, "SER1"))
            # Ghi lại sau khi hỏng vẫn hoạt động bình thường
            rt.real_rootall_set(fp, "SER2", True)
            self.assertTrue(rt.real_rootall_get(fp, "SER2"))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_real_rootall_sync_only_adds_missing_uids(self):
        import realtools as rt
        phone = FakePhone(
            model="SM-G973F",
            rooted=True,
            user_pkgs=["vn.cloudblue.launcher", "com.termux", "com.new.app"],
        )
        # Giả sử 10050 (chrome) và 10101 (termux) đã có policy, chỉ thiếu 10102 (com.new.app)
        phone.magisk_app_uids = [10050, 10101]
        sh_rt = lambda cmd, t=20: phone.sh(cmd, t)[1]
        added = rt.real_rootall_sync(sh_rt)
        self.assertEqual(added, 1)
        self.assertEqual(sorted(phone.magisk_app_uids), [10050, 10101, 10102])
        # Chỉ có đúng 1 lệnh REPLACE INTO policies cho 10102 (không ghi lại 10050 / 10101)
        ins = [c for c in phone.cmds if "INTO policies" in c]
        self.assertEqual(len(ins), 1)
        self.assertIn("VALUES(10102,2,0,1,0)", ins[0])
        # Chạy lần 2: không thêm gì nữa
        phone.cmds.clear()
        self.assertEqual(rt.real_rootall_sync(sh_rt), 0)
        self.assertFalse(any("INTO policies" in c for c in phone.cmds))

    def test_wipe_clears_rootall_flag_and_magisk_autoresp_and_verify_catches_leftover(self):
        import realtools as rt
        d = tempfile.mkdtemp(prefix="ra_wipe_")
        try:
            ra_fp = os.path.join(d, "real-rootall.json")
            phone = FakePhone(
                model="SM-G973F",
                rooted=True,
                all_pkgs=rp.parse_pkgs(SAMPLE_PM_LIST_ALL) + ["com.termux"],
                user_pkgs=["vn.cloudblue.launcher", "com.termux"],
            )
            sh_rt = lambda cmd, t=20: phone.sh(cmd, t)[1]
            ok, msg = rt.real_rootcfg_set(sh_rt, True, [], all_apps=True)
            self.assertTrue(ok)
            self.assertIn("root toàn máy", msg)
            rt.real_rootall_set(ra_fp, "R58M12ABCDE", True)
            self.assertTrue(phone.magisk_prefs_auto_allow)
            self.assertEqual(phone.magisk_auto_response, 2)
            self.assertIn(10050, phone.magisk_app_uids)
            self.assertIn(10101, phone.magisk_app_uids)
            self.assertNotIn(10099, phone.magisk_app_uids)   # bỏ Magisk
            self.assertNotIn(10100, phone.magisk_app_uids)   # bỏ launcher

            # Trước khi dọn: verify() bắt đủ lỗi (root_access=3, su_auto_response=2, policies, prefs auto allow)
            dev = rp.Dev(phone.sh, model="SM-G973F", log=lambda *a: None)
            v_before = dev.verify({"user_pkgs": ["vn.cloudblue.launcher"]})
            self.assertFalse(v_before["ok"])
            joined = " | ".join(v_before["issues"])
            self.assertIn("root_access=3", joined)
            self.assertIn("su_auto_response=2", joined)
            self.assertIn("Magisk prefs", joined)

            # Dọn máy: soft_wipe + xoá cờ
            rt.real_rootall_set(ra_fp, "R58M12ABCDE", False)
            rep = dev.soft_wipe({"user_pkgs": ["vn.cloudblue.launcher"], "model": "SM-G973F"})
            self.assertEqual(rep["issues"], [])
            self.assertFalse(rt.real_rootall_get(ra_fp, "R58M12ABCDE"))
            self.assertFalse(phone.magisk_prefs_auto_allow)
            self.assertEqual(phone.magisk_app_uids, [])
            self.assertEqual(phone.magisk_root_access, 2)
            self.assertEqual(phone.magisk_auto_response, 1)
            self.assertTrue(any("com.topjohnwu.magisk_preferences.xml" in c and "grep -v" in c for c in phone.cmds))
            self.assertTrue(dev.verify({"user_pkgs": ["vn.cloudblue.launcher"]})["ok"])
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestGuard(unittest.TestCase):
    """05/12 15:01 · cbguard: chặn tắt nguồn (→ khởi động lại) · CPU/GPU ≤ 85% · giữ Gỡ lỗi USB · chặn khôi phục gốc."""

    def test_guard_script_pure(self):
        s10 = rp.guard_script(85, "SM-G973F")
        self.assertIn("RB=reboot,recovery", s10)                 # S10: root qua recovery → khởi động lại vào recovery (giữ Magisk)
        s9 = rp.guard_script(85, "SM-G960F")
        self.assertIn("RB=reboot,cbguard", s9)
        self.assertIn("PCT=85", s9)
        self.assertIn("PCT=50", rp.guard_script(30, "SM-G960F"))   # kẹp 50–100
        self.assertIn("PCT=100", rp.guard_script(120, "SM-G960F"))
        self.assertIn("sys.shutdown.requested", s9)
        self.assertIn("0*thermal*|0*battery*) ;;", s9)          # tắt vì nóng / hết pin: KHÔNG đổi
        self.assertIn("settings put global adb_enabled 1", s9)
        self.assertEqual(rp.parse_guard_status("GUARD_OK\ncbguard 05.12a\nPCT=85\nGUARD_ST"), {"alive": True, "read": True, "ver": "05.12a", "pct": 85, "nb": 0, "pg": -1})   # bản cũ chưa có NBP / PG → 0 / -1 (sẽ cài lại)
        self.assertFalse(rp.parse_guard_status("cbguard 05.12a\nGUARD_ST")["alive"])
        self.assertEqual(rp.parse_guard_status("GUARD_OK\ncbguard 26.12r1\nPCT=85\nNBP=60\nPG=1\nBAT=1\nGUARD_ST")["bat"], 1)   # 26/12r1 · #71

    def test_battery_pin_plan(self):
        """26/12r1 · #71 · bo Box không pin (nhiệt độ pin -20 °C giả) → ghim pin 100 %; bo có pin thật thì để yên."""
        raw = "Current Battery Service state:\n  AC powered: false\n  status: 3\n  present: true\n  level: 35\n  scale: 100\n  temperature: -200\n"
        p = rp.battery_pin_plan(raw)
        self.assertEqual((p["level"], p["nobat"], p["pinned"], p["cmd"]), (35, True, False, rp.BAT_PIN_CMD))
        pinned = raw.replace("AC powered: false", "AC powered: true").replace("status: 3", "status: 5").replace("level: 35", "level: 100").replace("-200", "300")
        self.assertEqual(rp.battery_pin_plan(pinned)["cmd"], "")
        self.assertTrue(rp.battery_pin_plan(pinned.replace("\n", "\r\n"))["pinned"])
        self.assertEqual(rp.battery_pin_plan(raw.replace("-200", "310"))["cmd"], "")
        self.assertEqual(rp.battery_pin_plan(raw.replace("-200", "310"), True)["cmd"], rp.BAT_PIN_CMD)
        self.assertEqual(rp.battery_pin_plan(None)["cmd"], "")

    def test_guard_bat_mode(self):
        """26/12r1 · #71 · cbguard có BAT= theo REAL_BAT_FULL (0/1/2), keep_bat chạy trong vòng 30 giây, gỡ cbguard trả lại số pin thật."""
        s = rp.guard_script(85, "SM-G965F")
        self.assertIn(f"\nBAT={rp.BAT_FULL}\n", s)
        self.assertIn("    cap; keep_adb; keep_lan_adb; usb_fix; keep_net\n    keep_bat\n", s)
        self.assertIn("dumpsys battery set status 5", s)
        self.assertNotIn("__BAT__", s)
        self.assertIn("\nBAT=0\n", rp.guard_script(85, "SM-G965F", bat_full=0))
        self.assertIn("\nBAT=2\n", rp.guard_script(85, "SM-G965F", bat_full=5))

    def test_prep_installs_guard_when_missing(self):
        phone = FakePhone(model="SM-G973F", rooted=True)
        phone.guard = False
        dev = rp.Dev(phone.sh, model="SM-G973F", log=lambda *a: None)
        res = dev.prep()
        self.assertTrue(res["guard"])
        w = [c for c in phone.cmds if "base64 -d > /data/adb/service.d/cbguard.sh.new" in c]
        self.assertEqual(len(w), 1)
        body = phone.b64_bodies.get(w[0]) or phone.decode_b64_cmd(w[0])
        self.assertIn("RB=reboot,recovery", body)
        self.assertTrue(any("setsid sh /data/adb/service.d/cbguard.sh" in c for c in phone.cmds))
        self.assertIn("su -c 'pm set-user-restriction no_factory_reset 1'", phone.cmds)
        assert_safe_commands(self, phone.cmds, allow_reboot=False)   # lệnh khởi động lại chỉ nằm TRONG script (base64), không chạy ngay

    def test_prep_skips_guard_when_current(self):
        phone = FakePhone(model="SM-G960F", rooted=True)
        dev = rp.Dev(phone.sh, model="SM-G960F", log=lambda *a: None)
        self.assertTrue(dev.prep()["guard"])
        self.assertFalse(any("base64 -d > /data/adb/service.d/cbguard.sh.new" in c for c in phone.cmds))   # đúng bản + đúng PCT / NBP / PG + đang chạy → không ghi lại cbguard (cbkeep 22/12 ghi riêng, không tính)

    def test_prep_reinstalls_when_pct_changes(self):
        phone = FakePhone(model="SM-G960F", rooted=True)
        old = rp.PERF_PCT
        try:
            rp.PERF_PCT = 70
            rp.Dev(phone.sh, model="SM-G960F", log=lambda *a: None).prep()
        finally:
            rp.PERF_PCT = old
        self.assertTrue(any("base64 -d" in c for c in phone.cmds))

    def test_no_root_no_guard(self):
        phone = FakePhone(model="SM-G960F", rooted=False, magiskd=False)
        res = rp.Dev(phone.sh, model="SM-G960F", log=lambda *a: None).prep()
        self.assertFalse(res["guard"])
        self.assertFalse(any("cbguard" in c for c in phone.cmds))

    def test_verify_flags_dead_guard_and_remove(self):
        phone = FakePhone(model="SM-G960F", rooted=True)
        dev = rp.Dev(phone.sh, model="SM-G960F", log=lambda *a: None)
        dev.hide_extra_apps()                          # 09/12: máy sạch = đã ẩn mọi app trừ Chrome + CH Play
        self.assertTrue(dev.verify({"user_pkgs": ["vn.cloudblue.launcher"]})["ok"])
        self.assertTrue(dev.remove_guard())
        self.assertIn("su -c 'pm set-user-restriction no_factory_reset 0'", phone.cmds)
        rm = next(c for c in phone.cmds if "GR_OK" in c)                  # gỡ: tắt cbguard TRƯỚC rồi chạy 1 vòng bản 100% để trả xung về gốc
        b = phone.b64_bodies.get(rm) or phone.decode_b64_cmd(rm)
        self.assertIn("PCT=100", b)
        self.assertLess(rm.index("kill $p"), rm.index("CBG_ONCE=1 sh"))
        v = dev.verify({"user_pkgs": ["vn.cloudblue.launcher"]})
        self.assertFalse(v["ok"])
        self.assertTrue(any("cbguard" in i for i in v["issues"]))

    @unittest.skipUnless(shutil.which("sh"), "cần sh để chạy thử script")
    def test_guard_script_runs(self):
        """Chạy THẬT cbguard.sh 1 vòng (CBG_ONCE) với sysfs giả + getprop / setprop / settings giả."""
        def run(req, model="SM-G973F", pct=85, gtab="gpu_available_frequencies", capped=False):
            root = tempfile.mkdtemp(prefix="cbg_")
            try:
                for pol, mx, av in (("policy0", 1950000, "442000 1053000 1456000 1690000 1950000"),
                                    ("policy4", 2730000, "520000 1872000 2314000 2730000")):
                    d = os.path.join(root, "sys", "devices", "system", "cpu", "cpufreq", pol)
                    os.makedirs(d)
                    for n, v in (("cpuinfo_max_freq", mx), ("scaling_max_freq", 1053000 if capped else mx), ("scaling_available_frequencies", av)):
                        open(os.path.join(d, n), "w", newline="\n").write(f"{v}\n")
                g = os.path.join(root, "sys", "kernel", "gpu"); os.makedirs(g)
                open(os.path.join(g, gtab), "w", newline="\n").write("702000 650000 572000 455000\n")
                open(os.path.join(g, "gpu_max_clock"), "w", newline="\n").write("455000\n" if capped else "702000\n")
                os.makedirs(os.path.join(root, "data", "adb"))
                b = os.path.join(root, "bin"); os.makedirs(b)
                stubs = {"getprop": f'echo "{req}"', "setprop": f'echo "$*" >> "{root}/setprop.txt"',
                         "settings": f'[ "$1" = get ] && echo 0; [ "$1" = put ] && echo "$*" >> "{root}/settings.txt"; true'}
                for n, body in stubs.items():
                    fp = os.path.join(b, n)
                    open(fp, "w", newline="\n").write("#!/bin/sh\n" + body + "\n")
                    os.chmod(fp, 0o755)
                sc = os.path.join(root, "cbguard.sh")
                open(sc, "w", newline="\n").write(rp.guard_script(pct, model))
                env = dict(os.environ, CBG_ROOT=root.replace("\\", "/"), CBG_ONCE="1",
                           PATH=b + os.pathsep + os.environ.get("PATH", ""))
                r = subprocess.run([shutil.which("sh"), sc], env=env, capture_output=True, text=True, timeout=60)
                rd = lambda *p: (open(os.path.join(root, *p)).read().strip() if os.path.exists(os.path.join(root, *p)) else "")
                return r, rd
            finally:
                pass
        r, rd = run("0userrequested")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(rd("setprop.txt"), "sys.powerctl reboot,recovery")          # tắt nguồn → khởi động lại (S10 qua recovery)
        self.assertEqual(rd("sys", "devices", "system", "cpu", "cpufreq", "policy0", "scaling_max_freq"), "1456000")   # ≤ 85% × 1950000
        self.assertEqual(rd("sys", "devices", "system", "cpu", "cpufreq", "policy4", "scaling_max_freq"), "2314000")   # ≤ 85% × 2730000
        self.assertEqual(rd("sys", "kernel", "gpu", "gpu_max_clock"), "572000")                                       # ≤ 85% × 702000
        self.assertIn("put global adb_enabled 1", rd("settings.txt"))
        r, rd = run("", pct=100, capped=True, gtab="gpu_freq_table")               # admin đổi lên 100% trên web: TRẢ xung về gốc
        self.assertEqual(rd("sys", "devices", "system", "cpu", "cpufreq", "policy0", "scaling_max_freq"), "1950000")
        self.assertEqual(rd("sys", "devices", "system", "cpu", "cpufreq", "policy4", "scaling_max_freq"), "2730000")
        self.assertEqual(rd("sys", "kernel", "gpu", "gpu_max_clock"), "702000")
        r, rd = run("", pct=85, capped=True)                                       # 70% → 85%: nâng lên đúng mức mới
        self.assertEqual(rd("sys", "devices", "system", "cpu", "cpufreq", "policy0", "scaling_max_freq"), "1456000")
        r, rd = run("", gtab="gpu_freq_table")                                     # Exynos (S10 thật): bảng xung GPU tên gpu_freq_table
        self.assertEqual(rd("sys", "kernel", "gpu", "gpu_max_clock"), "572000")
        r, rd = run("0thermal-shutdown")
        self.assertEqual(rd("setprop.txt"), "")                                     # quá nóng: để máy tắt (bảo vệ phần cứng)
        r, rd = run("1reboot", model="SM-G960F")
        self.assertEqual(rd("setprop.txt"), "")                                     # đang khởi động lại sẵn: không đụng
        r, rd = run("", model="SM-G960F", pct=100)
        self.assertEqual(rd("sys", "devices", "system", "cpu", "cpufreq", "policy4", "scaling_max_freq"), "2730000")   # 100% = không giới hạn
        r, rd = run("0userrequested", model="SM-G960F")
        self.assertEqual(rd("setprop.txt"), "sys.powerctl reboot,cbguard")

    @unittest.skipUnless(shutil.which("sh"), "cần sh để chạy thử script")
    def test_guard_usb_reconnect(self):
        """06/12a + 14/12d · máy chủ sập / khởi động lại → cbguard tự rút-cắm mềm USB (nhưng bỏ qua khi Box P30 chạy OTG/LAN)."""
        self.assertIn(rp.GUARD_VER, ("14.12d", "14.12e", "14.12k", "14.12o", "15.12a", "15.12d", "15.12e", "15.12f", "15.12r1", "19.12r5", "19.12r7", "21.12r9", "21.12r10", "23.12r1", "26.12r1", "01.01r1", "01.01r2", "01.01r3", "01.01r4", "02.01r1"))
        self.assertIn("usb_fix", rp.guard_script(85, "SM-G973F"))
        self.assertIn("keep_lan_adb", rp.guard_script(85, "SM-G973F"))

        def run(online="1", state="not attached", soft=True, prev=None, android_usb=None):
            root = tempfile.mkdtemp(prefix="cbgu_")
            os.makedirs(os.path.join(root, "data", "adb"))
            ps = os.path.join(root, "sys", "class", "power_supply", "usb"); os.makedirs(ps)
            if online is not None:
                open(os.path.join(ps, "online"), "w", newline="\n").write(online + "\n")
            if state is not None:
                u = os.path.join(root, "sys", "class", "udc", "10c00000.dwc3"); os.makedirs(u)
                open(os.path.join(u, "state"), "w", newline="\n").write(state + "\n")
                if soft:
                    open(os.path.join(u, "soft_connect"), "w", newline="\n").write("")
            if android_usb is not None:
                a = os.path.join(root, "sys", "class", "android_usb", "android0"); os.makedirs(a)
                open(os.path.join(a, "state"), "w", newline="\n").write(android_usb + "\n")
            if prev is not None:                                   # (giây trước, số lần đã thử)
                open(os.path.join(root, "data", "adb", "cbguard.usb"), "w", newline="\n").write(f"{int(time.time()) - prev[0]} {prev[1]}\n")
            b = os.path.join(root, "bin"); os.makedirs(b)
            for n, body in {"getprop": 'echo ""', "setprop": f'echo "$*" >> "{root}/setprop.txt"',
                            "settings": '[ "$1" = get ] && echo 1; true'}.items():
                fp = os.path.join(b, n); open(fp, "w", newline="\n").write("#!/bin/sh\n" + body + "\n"); os.chmod(fp, 0o755)
            open(os.path.join(root, "data", "adb", "cbguard.log"), "w").write("")
            sc = os.path.join(root, "cbguard.sh"); open(sc, "w", newline="\n").write(rp.guard_script(85, "SM-G973F"))
            env = dict(os.environ, CBG_ROOT=root.replace("\\", "/"), CBG_ONCE="1", PATH=b + os.pathsep + os.environ.get("PATH", ""))
            r = subprocess.run([shutil.which("sh"), sc], env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            rd = lambda *p: (open(os.path.join(root, *p)).read().strip() if os.path.exists(os.path.join(root, *p)) else None)
            return rd

        rd = run()                                                 # vừa thấy lỗi: chỉ ghi mốc, CHƯA đụng cổng (chờ đủ 60 giây)
        self.assertEqual(rd("sys", "class", "udc", "10c00000.dwc3", "soft_connect"), "")
        self.assertTrue((rd("data", "adb", "cbguard.usb") or "").endswith(" 0"))
        rd = run(prev=(70, 0))                                     # có điện + chưa nối ≥ 60 giây → rút-cắm mềm
        self.assertEqual(rd("sys", "class", "udc", "10c00000.dwc3", "soft_connect"), "connect")
        self.assertTrue(rd("data", "adb", "cbguard.usb").endswith(" 1"))
        self.assertIn("rut-cam lai cong USB (lan 1)", rd("data", "adb", "cbguard.log"))
        self.assertIsNone(rd("setprop.txt"))
        rd = run(prev=(30, 0))                                     # chưa đủ 60 giây: chờ tiếp
        self.assertEqual(rd("sys", "class", "udc", "10c00000.dwc3", "soft_connect"), "")
        for st in ("configured", "suspended"):                     # đang nối / máy tính cho cổng ngủ: KHÔNG đụng + xoá mốc
            rd = run(state=st, prev=(500, 2))
            self.assertEqual(rd("sys", "class", "udc", "10c00000.dwc3", "soft_connect"), "", st)
            self.assertIsNone(rd("data", "adb", "cbguard.usb"), st)
        rd = run(online="0", prev=(500, 2))                        # rút cáp / không có điện từ máy tính: không đụng
        self.assertEqual(rd("sys", "class", "udc", "10c00000.dwc3", "soft_connect"), "")
        self.assertIsNone(rd("data", "adb", "cbguard.usb"))
        rd = run(prev=(120, 4))                                    # đã thử 4 lần: thưa ra 10 phút / lần
        self.assertEqual(rd("sys", "class", "udc", "10c00000.dwc3", "soft_connect"), "")
        rd = run(prev=(700, 4))
        self.assertEqual(rd("sys", "class", "udc", "10c00000.dwc3", "soft_connect"), "connect")
        rd = run(state=None, android_usb="DISCONNECTED", prev=(70, 0))   # máy cũ không có UDC soft_connect → tắt-bật sys.usb.config
        self.assertEqual(rd("setprop.txt").splitlines(), ["sys.usb.config none", "sys.usb.config mtp,adb"])
        rd = run(state=None, android_usb="CONFIGURED", prev=(70, 0))
        self.assertIsNone(rd("setprop.txt"))
        rd = run(online=None, prev=(70, 0))                        # không đọc được nguồn: không đụng
        self.assertEqual(rd("sys", "class", "udc", "10c00000.dwc3", "soft_connect"), "")

    @unittest.skipUnless(shutil.which("sh"), "cần sh để chạy thử script")
    def test_guard_holds_gpu_lock(self):
        """05/12 · S10 thật: dịch vụ epic của Samsung nhả khoá gpu_max_clock vài giây / lần → cbguard đặt lại trong ≤ 0,5 giây."""
        import time as _t
        root = tempfile.mkdtemp(prefix="cbg_")
        d = os.path.join(root, "sys", "devices", "system", "cpu", "cpufreq", "policy0"); os.makedirs(d)
        for n, v in (("cpuinfo_max_freq", 1950000), ("scaling_max_freq", 1950000), ("scaling_available_frequencies", "1456000 1950000")):
            open(os.path.join(d, n), "w", newline="\n").write(f"{v}\n")
        g = os.path.join(root, "sys", "kernel", "gpu"); os.makedirs(g)
        open(os.path.join(g, "gpu_freq_table"), "w", newline="\n").write("156000 260000 572000 650000 702000 \n")
        gmc = os.path.join(g, "gpu_max_clock")
        open(gmc, "w", newline="\n").write("702000\n")
        os.makedirs(os.path.join(root, "data", "adb"))
        b = os.path.join(root, "bin"); os.makedirs(b)
        for n, body in {"getprop": "echo", "setprop": "true", "settings": '[ "$1" = get ] && echo 1; true'}.items():
            fp = os.path.join(b, n); open(fp, "w", newline="\n").write("#!/bin/sh\n" + body + "\n"); os.chmod(fp, 0o755)
        sc = os.path.join(root, "cbguard.sh")
        open(sc, "w", newline="\n").write(rp.guard_script(85, "SM-G973F"))
        env = dict(os.environ, CBG_ROOT=root.replace("\\", "/"), PATH=b + os.pathsep + os.environ.get("PATH", ""))
        pr = subprocess.Popen([shutil.which("sh"), sc], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            rd = lambda: open(gmc).read().strip()
            t0 = _t.time()
            while rd() != "572000" and _t.time() - t0 < 15: _t.sleep(0.1)
            self.assertEqual(rd(), "572000")                                     # vòng đầu: kẹp GPU ≤ 85%
            open(gmc, "w", newline="\n").write("702000\n")                        # giả epic nhả khoá
            t0 = _t.time()
            while rd() != "572000" and _t.time() - t0 < 15: _t.sleep(0.1)
            self.assertEqual(rd(), "572000")                                     # cbguard đặt lại ngay (không đợi 30 giây)
            self.assertLess(_t.time() - t0, 10)
        finally:
            pr.kill(); pr.wait(timeout=10)


class TestLauncherFile1012j(unittest.TestCase):
    """10/12j · máy thật MỚI nhận CloudBlue Home mới nhất: chỉ dùng cặp apk + json khớp sha256; lệch → giữ file cũ."""

    def setUp(self):
        import hashlib, json
        self.h, self.j = hashlib, json
        self.d = tempfile.mkdtemp(prefix="rp_lch_")
        self.a, self.b = os.path.join(self.d, "redroid"), os.path.join(self.d, "home")
        os.makedirs(self.a); os.makedirs(self.b)
        self.apk1, self.apk2 = b"PK" + b"1" * 30000, b"PK" + b"2" * 40000

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def meta(self, apk, ver, code, gen=None):
        m = {"ver": ver, "code": code, "sha256": self.h.sha256(apk).hexdigest(), "pkg": rp.LAUNCHER_PKG}
        if gen: m["gen"] = gen
        return self.j.dumps(m).encode()

    def put(self, d, apk=None, js=None):
        if apk is not None: open(os.path.join(d, "cblauncher.apk"), "wb").write(apk)
        if js is not None: open(os.path.join(d, "cblauncher.json"), "wb").write(js)

    def test_meta_ok(self):
        m = self.j.loads(self.meta(self.apk1, "1.22", 22))
        self.assertTrue(rp.launcher_meta_ok(self.apk1, m))
        self.assertFalse(rp.launcher_meta_ok(self.apk2, m))                   # lệch sha
        self.assertFalse(rp.launcher_meta_ok(b"PK", dict(m, sha256=self.h.sha256(b"PK").hexdigest())))   # quá nhỏ
        self.assertFalse(rp.launcher_meta_ok(self.apk1, dict(m, pkg="x.y")))  # sai gói
        self.assertFalse(rp.launcher_meta_ok(self.apk1, None))

    def test_pick_highest_valid(self):
        self.put(self.a, self.apk1, self.meta(self.apk1, "1.22", 22))
        self.put(self.b, self.apk2, self.meta(self.apk2, "2.31", 31, 2))
        self.assertEqual(rp.launcher_pick([self.a, self.b]), os.path.join(self.b, "cblauncher.apk"))

    def test_pick_mismatch_keeps_old(self):
        self.put(self.a, self.apk1, self.meta(self.apk1, "1.22", 22))
        self.put(self.b, self.apk1, self.meta(self.apk2, "2.31", 31, 2))      # json mới, apk cũ → lệch
        self.assertEqual(rp.launcher_pick([self.a, self.b]), os.path.join(self.a, "cblauncher.apk"))

    def test_pick_loose_and_none(self):
        self.put(self.b, self.apk1)                                           # file cũ đặt tay, không json
        self.assertEqual(rp.launcher_pick([self.a, self.b]), os.path.join(self.b, "cblauncher.apk"))
        self.assertIsNone(rp.launcher_pick([self.a]))

    def test_fetch_writes_both_only_when_sha_ok(self):
        gh = {"cblauncher.json": self.meta(self.apk2, "2.31", 31, 2), "cblauncher.apk": self.apk2}
        r = rp.launcher_fetch([self.a, self.b], get=gh.get)
        self.assertTrue(r["ok"]); self.assertEqual(sorted(r["wrote"]), sorted([self.a, self.b]))
        self.assertEqual(rp.launcher_fetch([self.a, self.b], get=gh.get)["wrote"], [])          # đã là bản mới
        bad = {"cblauncher.json": self.meta(self.apk1, "2.40", 40, 2), "cblauncher.apk": self.apk2}
        r = rp.launcher_fetch([self.a, self.b], get=bad.get)
        self.assertFalse(r["ok"]); self.assertEqual(r["wrote"], [])
        self.assertEqual(open(os.path.join(self.a, "cblauncher.apk"), "rb").read(), self.apk2)  # giữ file cũ hợp lệ

    def test_due(self):
        jf = os.path.join(self.a, "cblauncher.json")
        self.assertTrue(rp.launcher_due(jf))
        self.put(self.a, js=b"{}")
        self.assertFalse(rp.launcher_due(jf))
        self.assertTrue(rp.launcher_due(jf, now=time.time() + rp.LAUNCHER_FETCH_S + 1))


if __name__ == "__main__":
    unittest.main()
