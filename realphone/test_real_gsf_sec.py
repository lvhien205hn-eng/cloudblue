# -*- coding: utf-8 -*-
"""Unit tests cho #245 (giữ mã GSF + gsfclean) và #241/#242 (bảo mật adb_wifi / adbtools / a11y / dedup).
Chạy: python realphone/test_real_gsf_sec.py
"""
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (HERE, os.path.join(ROOT, "windows")):
    if p not in sys.path:
        sys.path.insert(0, p)

import realphone as rp
import real_block as rb


class FakeShell:
    def __init__(self, responses=None):
        self.cmds = []
        self.responses = responses or {}

    def __call__(self, cmd, timeout=30):
        self.cmds.append(cmd)
        if callable(self.responses):
            return self.responses(cmd, timeout)
        for pat, val in self.responses.items():
            if pat in cmd:
                return val(cmd) if callable(val) else val
        return 0, ""


class TestGSFPreservation(unittest.TestCase):
    def test_clear_pkgs_no_gsf(self):
        self.assertNotIn("com.google.android.gsf", rp.CLEAR_PKGS)
        self.assertIn("com.android.chrome", rp.CLEAR_PKGS)
        self.assertIn("com.android.vending", rp.CLEAR_PKGS)
        self.assertIn("com.google.android.gms", rp.CLEAR_PKGS)
        self.assertIn("com.sec.android.app.sbrowser", rp.CLEAR_PKGS)

    def test_parse_gsf_id(self):
        out_ok = "Row: 0 name=android_id, value=3829104756182930471\n"
        self.assertEqual(rp.parse_gsf_id(out_ok), "3829104756182930471")
        self.assertEqual(rp.parse_gsf_id("No result found."), "")
        self.assertEqual(rp.parse_gsf_id(""), "")
        self.assertEqual(rp.parse_gsf_id("value=12345"), "")  # quá ngắn (< 6 số)

    def test_soft_wipe_never_clears_gsf_and_detects_change(self):
        gsf_calls = {"n": 0}

        def responder(cmd, timeout=30):
            if "com.google.android.gsf.gservices" in cmd:
                gsf_calls["n"] += 1
                # Giữ nguyên ở lượt test 1
                return 0, "Row: 0 name=android_id, value=4111222333444555666"
            if cmd == "su -c id":
                return 1, "not found"
            if cmd == "pm list packages -3":
                return 0, "package:vn.cloudblue.launcher\npackage:com.khach.app\n"
            if cmd == "pm list packages":
                return 0, (
                    "package:com.android.chrome\npackage:com.android.vending\n"
                    "package:com.google.android.gms\npackage:com.google.android.gsf\n"
                    "package:com.sec.android.app.sbrowser\npackage:vn.cloudblue.launcher\n"
                )
            if cmd == "dumpsys account":
                return 0, "Accounts: 0\n"
            if cmd == "pm list users":
                return 0, "Users:\n  UserInfo{0:Owner:13} running\n"
            if "locksettings get-disabled" in cmd:
                return 0, "true"
            return 0, "Success"

        sh = FakeShell(responder)
        dev = rp.Dev(sh, model="SM-G973F", log=lambda *a: None)
        rep = dev.soft_wipe({"user_pkgs": ["vn.cloudblue.launcher"]}, allow_reboot=False)

        self.assertGreaterEqual(gsf_calls["n"], 2)
        self.assertFalse(
            any("com.google.android.gsf" in c and "pm clear" in c for c in sh.cmds),
            f"soft_wipe không được pm clear GSF: {sh.cmds}",
        )
        self.assertEqual(rep["gsf"], "4111222333444555666")
        self.assertNotIn("mã GSF đổi — cần đăng ký lại", rep["issues"])

        # Ca 2: GSF đổi trong lúc soft_wipe → phải báo trong issues
        gsf_calls2 = {"n": 0}

        def responder_changed(cmd, timeout=30):
            if "com.google.android.gsf.gservices" in cmd:
                gsf_calls2["n"] += 1
                val = "4111222333444555666" if gsf_calls2["n"] == 1 else "9999888877776666555"
                return 0, f"Row: 0 name=android_id, value={val}"
            return responder(cmd, timeout)

        sh2 = FakeShell(responder_changed)
        dev2 = rp.Dev(sh2, model="SM-G973F", log=lambda *a: None)
        rep2 = dev2.soft_wipe({"user_pkgs": ["vn.cloudblue.launcher"]}, allow_reboot=False)
        self.assertIn("mã GSF đổi — cần đăng ký lại", rep2["issues"])
        self.assertEqual(rep2["gsf"], "9999888877776666555")

    def test_gsfclean_and_merge_info(self):
        # Đọc hàm real_gsf_clean_one từ realphone/real_api.py (tránh side-effect khi import toàn file)
        with open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8") as fh:
            api_src = fh.read()
        self.assertIn('"gsfclean"', api_src)
        m = re.search(r"def real_gsf_clean_one\(.*?\n(?=def |\n_rinfo_cache|\Z)", api_src, re.S)
        self.assertIsNotNone(m, "real_gsf_clean_one phải tồn tại trong real_api.py")
        patched = {}
        ns = {
            "re": re, "json": json, "time": __import__("time"),
            "_real_is_rented": lambda s: False,
            "_real_dev_by_serial": lambda s: {"id": "dev-1", "info": json.dumps({"box": "Box 1", "slot": 2})},
            "_real_parse_info": lambda s: json.loads(s) if isinstance(s, str) else (s or {}),
            "_rinfo_set": lambda s, v: None,
            "sb_patch": lambda path, body: patched.update({"path": path, "body": body}),
        }
        exec(m.group(0), ns)
        fn = ns["real_gsf_clean_one"]

        # Máy đang thuê → 409
        st_r, body_r = fn("SER01", is_rented_fn=lambda s: True)
        self.assertEqual(st_r, 409)
        self.assertFalse(body_r["ok"])
        self.assertIn("thuê", body_r["error"].lower())

        # Máy rảnh → chạy đúng lệnh, KHÔNG pm clear GMS/GSF, trả {ok, gsf}, gộp info cũ
        cmds = []

        def fake_sh(c, t=30):
            cmds.append(c)
            if "com.google.android.gsf.gservices" in c:
                return "Row: 0 name=android_id, value=3912345678901234567"
            return "Success"

        st_ok, body_ok = fn("SER01", is_rented_fn=lambda s: False, sh_fn=fake_sh)
        self.assertEqual(st_ok, 200)
        self.assertEqual(body_ok, {"ok": True, "gsf": "3912345678901234567"})
        self.assertTrue(any(
            "pm clear com.android.vending" in c
            and "am force-stop com.google.android.gms" in c
            and "am force-stop com.google.android.gsf" in c
            for c in cmds
        ), cmds)
        self.assertFalse(any("pm clear com.google.android.gms" in c or "pm clear com.google.android.gsf" in c for c in cmds))
        info_saved = json.loads(patched["body"]["info"])
        self.assertEqual(info_saved["box"], "Box 1")
        self.assertEqual(info_saved["slot"], 2)
        self.assertEqual(info_saved["gsf"], "3912345678901234567")
        self.assertTrue(info_saved.get("gsf_at"))


class TestRealSec(unittest.TestCase):
    def test_normalize_sec_defaults(self):
        cfg = rb.normalize_cfg(None)
        self.assertEqual(
            cfg["sec"],
            {"on": True, "adb_wifi": True, "tools": True, "a11y": "block_all", "a11y_allow": []},
        )
        cfg2 = rb.normalize_cfg({"on": False, "sec": {"a11y": "block_tools", "a11y_allow": ["com.ok.One", "com.ok.one"]}})
        self.assertEqual(cfg2["sec"]["a11y"], "block_tools")
        self.assertEqual(cfg2["sec"]["a11y_allow"], ["com.ok.one"])

    def test_adb_wifi_on_and_off(self):
        dedup = {}
        # adb_wifi_enabled = 1 → tắt + ghi sự kiện + gửi thông báo khi đang thuê
        sh1 = FakeShell({
            "settings get global adb_wifi_enabled": (0, "1\n"),
            "pm list packages -e": (0, "package:com.android.chrome\n"),
            "enabled_accessibility_services": (0, "null\n"),
        })
        r1 = rb.scan_sec(sh1, serial="SR1", rented=True, now_ts=1000.0, dedup=dedup)
        self.assertTrue(r1["adb_wifi_off"])
        self.assertIn("settings put global adb_wifi_enabled 0", sh1.cmds)
        self.assertFalse(any(
            x in c for c in sh1.cmds for x in ("adb_enabled", "development_settings_enabled", "service.adb.tcp.port")
        ))
        self.assertEqual(len(r1["events"]), 1)
        self.assertEqual(r1["events"][0], {"t": 1000, "serial": "SR1", "kind": "adb_wifi"})
        self.assertTrue(any("cmd notification post" in c and "Gỡ lỗi không dây" in c for c in sh1.cmds))

        # adb_wifi_enabled = 0 → không làm gì
        sh0 = FakeShell({
            "settings get global adb_wifi_enabled": (0, "0\n"),
            "pm list packages -e": (0, "package:com.android.chrome\n"),
            "enabled_accessibility_services": (0, "\n"),
        })
        r0 = rb.scan_sec(sh0, serial="SR2", rented=False, now_ts=1000.0, dedup={})
        self.assertFalse(r0["adb_wifi_off"])
        self.assertFalse(any("adb_wifi_enabled 0" in c for c in sh0.cmds))
        self.assertEqual(r0["events"], [])

    def test_a11y_block_all_keeps_system_cloudblue_allow(self):
        svcs = ":".join([
            "com.android.systempkg/.SysSvc",
            "vn.cloudblue.realguard/.GuardSvc",
            "shop.blueroblox.app/.HelperSvc",
            "com.android.settings/.SettingsA11y",
            "com.trusted.mya11y/.Svc",
            "com.evil.aiagent/.AgentSvc",
            "com.droidrun.portal/.PortalSvc",
        ])
        sh = FakeShell({
            "settings get global adb_wifi_enabled": (0, "0\n"),
            "pm list packages -e": (0, "package:com.android.chrome\n"),
            "settings get secure enabled_accessibility_services": (0, svcs + "\n"),
            "pm list packages -s": (0, "package:com.android.systempkg\npackage:com.android.settings\n"),
        })
        cfg = {"sec": {"on": True, "adb_wifi": True, "tools": False, "a11y": "block_all", "a11y_allow": ["com.trusted.mya11y"]}}
        res = rb.scan_sec(sh, cfg=cfg, serial="SR_A1", rented=True, now_ts=2000.0, dedup={})
        self.assertEqual(res["a11y_removed"], ["com.evil.aiagent", "com.droidrun.portal"])
        put_cmds = [c for c in sh.cmds if "settings put secure enabled_accessibility_services" in c]
        self.assertEqual(len(put_cmds), 1)
        self.assertIn("com.android.systempkg/.SysSvc", put_cmds[0])
        self.assertIn("vn.cloudblue.realguard/.GuardSvc", put_cmds[0])
        self.assertIn("shop.blueroblox.app/.HelperSvc", put_cmds[0])
        self.assertIn("com.trusted.mya11y/.Svc", put_cmds[0])
        self.assertNotIn("com.evil.aiagent", put_cmds[0])
        self.assertNotIn("com.droidrun.portal", put_cmds[0])
        self.assertFalse(any("accessibility_enabled 0" in c for c in sh.cmds))
        self.assertEqual(res["events"], [{"t": 2000, "serial": "SR_A1", "kind": "a11y", "pkgs": ["com.evil.aiagent", "com.droidrun.portal"]}])
        self.assertTrue(any("cmd notification post" in c and "com.evil.aiagent" in c for c in sh.cmds))

        # Khi bỏ hết → phải đặt accessibility_enabled 0
        sh_empty = FakeShell({
            "settings get global adb_wifi_enabled": (0, "0\n"),
            "settings get secure enabled_accessibility_services": (0, "com.evil.aiagent/.AgentSvc\n"),
            "pm list packages -s": (0, "package:com.android.settings\n"),
        })
        rb.scan_sec(sh_empty, cfg=cfg, serial="SR_A2", rented=False, now_ts=2000.0, dedup={})
        self.assertIn('settings put secure enabled_accessibility_services ""', sh_empty.cmds)
        self.assertIn("settings put secure accessibility_enabled 0", sh_empty.cmds)

    def test_a11y_block_tools_and_off(self):
        svcs = "com.random.userapp/.Svc:com.droidrun.portal/.PortalSvc:moe.shizuku.privileged.api/.S"
        sh_t = FakeShell({
            "settings get global adb_wifi_enabled": (0, "0\n"),
            "settings get secure enabled_accessibility_services": (0, svcs + "\n"),
        })
        cfg_t = {"sec": {"on": True, "adb_wifi": False, "tools": False, "a11y": "block_tools", "a11y_allow": []}}
        res_t = rb.scan_sec(sh_t, cfg=cfg_t, serial="SR_T", now_ts=3000.0, dedup={})
        self.assertEqual(res_t["a11y_removed"], ["com.droidrun.portal", "moe.shizuku.privileged.api"])
        put_cmds = [c for c in sh_t.cmds if "settings put secure enabled_accessibility_services" in c]
        self.assertEqual(put_cmds, ['settings put secure enabled_accessibility_services "com.random.userapp/.Svc"'])

        # mode "off" → không đụng gì tới accessibility
        sh_off = FakeShell({"settings get secure enabled_accessibility_services": (0, svcs + "\n")})
        cfg_off = {"sec": {"on": True, "adb_wifi": False, "tools": False, "a11y": "off", "a11y_allow": []}}
        res_off = rb.scan_sec(sh_off, cfg=cfg_off, serial="SR_OFF", now_ts=3000.0, dedup={})
        self.assertEqual(res_off["a11y_removed"], [])
        self.assertFalse(any("accessibility" in c for c in sh_off.cmds))

    def test_adbtools_suspended_even_when_cats_off_and_allow_wins(self):
        cfg_cats_off = {
            "on": False,
            "cats": {"shop": False, "social": False, "gamble": False},
            "allow": ["com.draco.ladb"],
            "sec": {"on": True, "adb_wifi": False, "tools": True, "a11y": "off", "a11y_allow": []},
        }
        # check_package: adbtools bị chặn kể cả khi on=False & cats tắt; allow thắng
        b1, cat1, msg1 = rb.check_package("moe.shizuku.privileged.api", cfg_cats_off)
        self.assertTrue(b1)
        self.assertEqual(cat1, "adbtools")
        self.assertEqual(msg1, rb.ADBTOOLS_DIALOG_MSG)
        b_allow, _, _ = rb.check_package("com.draco.ladb", cfg_cats_off)
        self.assertFalse(b_allow)

        with tempfile.TemporaryDirectory() as td:
            st_f = os.path.join(td, "state.json")
            sec_f = os.path.join(td, "real-sec.jsonl")
            sh = FakeShell({
                "pm list packages -e": (0, "package:moe.shizuku.privileged.api\npackage:com.draco.ladb\npackage:com.droidrun.portal\n"),
                "pm suspend": (0, "Package suspended"),
            })
            res = rb.scan_sec(sh, cfg=cfg_cats_off, serial="SR_TB", state_path=st_f, sec_log_path=sec_f, now_ts=4000.0, dedup={})
            blocked_pkgs = [x["pkg"] for x in res["tools_blocked"]]
            self.assertEqual(blocked_pkgs, ["moe.shizuku.privileged.api", "com.droidrun.portal"])
            self.assertNotIn("com.draco.ladb", blocked_pkgs)
            self.assertTrue(any("appops set moe.shizuku.privileged.api PROJECT_MEDIA ignore" in c for c in sh.cmds))
            self.assertTrue(any("appops set com.droidrun.portal PROJECT_MEDIA ignore" in c for c in sh.cmds))
            self.assertTrue(any(rb.ADBTOOLS_DIALOG_MSG in c for c in sh.cmds))
            self.assertTrue(os.path.isfile(sec_f))

    def test_dedup_1_hour_and_merge_info_sec(self):
        dedup = {}
        with tempfile.TemporaryDirectory() as td:
            sec_f = os.path.join(td, "real-sec.jsonl")
            sh = FakeShell({
                "settings get global adb_wifi_enabled": (0, "1\n"),
            })
            cfg = {"sec": {"on": True, "adb_wifi": True, "tools": False, "a11y": "off"}}
            # Lần 1 tại t=1000 → ghi sự kiện
            r1 = rb.scan_sec(sh, cfg=cfg, serial="SR_DD", sec_log_path=sec_f, now_ts=1000.0, dedup=dedup)
            self.assertEqual(len(r1["events"]), 1)
            # Lần 2 tại t=2000 (< 3600s) → vẫn tắt adb_wifi nhưng KHÔNG ghi sự kiện trùng
            r2 = rb.scan_sec(sh, cfg=cfg, serial="SR_DD", sec_log_path=sec_f, now_ts=2000.0, dedup=dedup)
            self.assertTrue(r2["adb_wifi_off"])
            self.assertEqual(r2["events"], [])
            # Lần 3 tại t=4601 (> 3600s) → ghi sự kiện mới
            r3 = rb.scan_sec(sh, cfg=cfg, serial="SR_DD", sec_log_path=sec_f, now_ts=4601.0, dedup=dedup)
            self.assertEqual(len(r3["events"]), 1)
            with open(sec_f, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            self.assertEqual(len(lines), 2)

        # merge_info_sec: giữ khoá cũ và giữ tối đa 10 sự kiện gần nhất
        old = json.dumps({"box": "Box 1", "slot": 5, "gsf": "1234567890", "sec": [{"t": i, "serial": "S", "kind": "adb_wifi"} for i in range(9)]})
        merged = json.loads(rb.merge_info_sec(old, [{"t": 99, "serial": "S", "kind": "adb_wifi"}, {"t": 100, "serial": "S", "kind": "a11y", "pkgs": ["x.y"]}], limit=10))
        self.assertEqual(merged["box"], "Box 1")
        self.assertEqual(merged["gsf"], "1234567890")
        self.assertEqual(len(merged["sec"]), 10)
        self.assertEqual(merged["sec"][-1]["t"], 100)

    def test_cb_gen_bumped(self):
        for rel in ("windows/realphone.py", "realphone/real_block.py", "realphone/real_daemon.py", "realphone/real_api.py"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                src = fh.read()
            m = re.search(r"cb-gen:\s*(\d{8,12})", src)
            self.assertIsNotNone(m, f"Thiếu cb-gen ở {rel}")
            self.assertGreaterEqual(int(m.group(1)), 2026121720, f"cb-gen ở {rel} phải >= 2026121720")


if __name__ == "__main__":
    unittest.main(verbosity=2)
