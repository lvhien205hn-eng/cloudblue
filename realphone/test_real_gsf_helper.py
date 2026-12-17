# -*- coding: utf-8 -*-
"""Unit tests cho #245/#247 bổ sung: app trợ giúp đọc mã GSF (vn.cloudblue.gsfid), read_gsf,
chọn cặp cbgsfid.apk/cbgsfid.json khớp sha256, cài/nâng cấp trong prep/fix_issues, danh sách bảo vệ và act gfix.
Chạy: python realphone/test_real_gsf_helper.py
"""
import hashlib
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


def _load_daemon_gsfid_fns():
    with open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8") as fh:
        src = fh.read()
    ns = {
        "os": os,
        "re": re,
        "json": json,
        "hashlib": hashlib,
        "GSFID_PKG_REAL": "vn.cloudblue.gsfid",
    }
    for name in ("_lch_rank", "gsfid_meta_ok", "gsfid_pick", "gsfid_fetch"):
        m = re.search(rf"def {name}\(.*?(?=\n(?:def |[A-Z_][A-Z0-9_]*\s*=)|\Z)", src, re.S)
        assert m is not None, f"Không thấy hàm {name} trong real_daemon.py"
        exec(m.group(0), ns)
    return ns, src


class TestReadGsf(unittest.TestCase):
    def test_broadcast_has_code_skips_content_query(self):
        cmds = []

        def fake_sh(cmd, timeout=20):
            cmds.append(cmd)
            if "vn.cloudblue.gsfid.GET" in cmd:
                return (
                    0,
                    'Broadcasting: Intent { act=vn.cloudblue.gsfid.GET flg=0x400000 cmp=vn.cloudblue.gsfid/.Gsf }\n'
                    'Broadcast completed: result=1, data="3829104756182930471"\n',
                )
            return 0, ""

        self.assertEqual(rp.read_gsf(fake_sh), "3829104756182930471")
        self.assertEqual(len(cmds), 1)
        self.assertIn("am broadcast -f 0x10000020 -a vn.cloudblue.gsfid.GET -n vn.cloudblue.gsfid/.Gsf", cmds[0])

    def test_broadcast_empty_falls_back_to_content_query(self):
        cmds = []

        def fake_sh(cmd, timeout=20):
            cmds.append(cmd)
            if "vn.cloudblue.gsfid.GET" in cmd:
                return 0, 'Broadcast completed: result=0, data=""\n'
            if "com.google.android.gsf.gservices" in cmd:
                return 0, "Row: 0 name=android_id, value=4111222333444555666\n"
            return 0, ""

        self.assertEqual(rp.read_gsf(fake_sh), "4111222333444555666")
        self.assertEqual(len(cmds), 2)
        self.assertIn("vn.cloudblue.gsfid.GET", cmds[0])
        self.assertIn("com.google.android.gsf.gservices", cmds[1])

    def test_both_empty_returns_empty_string(self):
        cmds = []

        def fake_sh(cmd):
            cmds.append(cmd)
            if "vn.cloudblue.gsfid.GET" in cmd:
                return 'Broadcast completed: result=0, data=""'
            return "No result found."

        self.assertEqual(rp.read_gsf(fake_sh), "")
        self.assertEqual(len(cmds), 2)


class TestGsfidApkPick(unittest.TestCase):
    def test_pick_matching_sha_pair_and_reject_bad_pairs(self):
        ns, _ = _load_daemon_gsfid_fns()
        gsfid_pick = ns["gsfid_pick"]
        gsfid_meta_ok = ns["gsfid_meta_ok"]

        apk_v2 = b"PK\x03\x04" + b"A" * 200
        sha_v2 = hashlib.sha256(apk_v2).hexdigest()
        meta_v2 = {"ver": "1.2", "code": 2, "sha256": sha_v2, "size": len(apk_v2), "pkg": "vn.cloudblue.gsfid"}

        apk_v5 = b"PK\x03\x04" + b"B" * 220
        sha_v5 = hashlib.sha256(apk_v5).hexdigest()
        meta_v5 = {"ver": "1.5", "code": 5, "sha256": sha_v5, "size": len(apk_v5), "pkg": "vn.cloudblue.gsfid"}

        self.assertTrue(gsfid_meta_ok(apk_v2, meta_v2))
        self.assertFalse(gsfid_meta_ok(apk_v2, dict(meta_v2, sha256="0" * 64)))
        self.assertFalse(gsfid_meta_ok(apk_v2, dict(meta_v2, pkg="com.other.pkg")))
        self.assertFalse(gsfid_meta_ok(b"tiny", dict(meta_v2, sha256=hashlib.sha256(b"tiny").hexdigest())))

        with tempfile.TemporaryDirectory() as td:
            d_bad_sha = os.path.join(td, "d1_bad_sha")
            d_no_json = os.path.join(td, "d2_no_json")
            d_v2 = os.path.join(td, "d3_v2")
            d_v5 = os.path.join(td, "d4_v5")
            for d in (d_bad_sha, d_no_json, d_v2, d_v5):
                os.makedirs(d, exist_ok=True)

            # Lệch sha → bị bỏ qua
            with open(os.path.join(d_bad_sha, "cbgsfid.apk"), "wb") as f:
                f.write(apk_v5 + b"corrupt")
            with open(os.path.join(d_bad_sha, "cbgsfid.json"), "w", encoding="utf-8") as f:
                json.dump(meta_v5, f)

            # Thiếu json → bị bỏ qua
            with open(os.path.join(d_no_json, "cbgsfid.apk"), "wb") as f:
                f.write(apk_v5)

            # Hai thư mục khớp sha (v2 và v5) → chọn v5
            with open(os.path.join(d_v2, "cbgsfid.apk"), "wb") as f:
                f.write(apk_v2)
            with open(os.path.join(d_v2, "cbgsfid.json"), "w", encoding="utf-8") as f:
                json.dump(meta_v2, f)

            with open(os.path.join(d_v5, "cbgsfid.apk"), "wb") as f:
                f.write(apk_v5)
            with open(os.path.join(d_v5, "cbgsfid.json"), "w", encoding="utf-8") as f:
                json.dump(meta_v5, f)

            self.assertIsNone(gsfid_pick([d_bad_sha, d_no_json]))
            self.assertEqual(gsfid_pick([d_bad_sha, d_no_json, d_v2]), os.path.join(d_v2, "cbgsfid.apk"))
            self.assertEqual(gsfid_pick([d_bad_sha, d_v2, d_v5]), os.path.join(d_v5, "cbgsfid.apk"))

    def test_gsfid_fetch_checks_sha(self):
        ns, _ = _load_daemon_gsfid_fns()
        gsfid_fetch = ns["gsfid_fetch"]

        apk = b"PK\x03\x04" + b"Z" * 240
        sha = hashlib.sha256(apk).hexdigest()
        meta_raw = json.dumps({"ver": "1.3", "code": 3, "sha256": sha, "size": len(apk), "pkg": "vn.cloudblue.gsfid"}).encode("utf-8")

        with tempfile.TemporaryDirectory() as td:
            d1 = os.path.join(td, "redroid")
            # Lệch sha từ nguồn tải → không ghi file
            ok_bad, _, wrote_bad, _ = gsfid_fetch(
                [d1],
                get=lambda fn: meta_raw if fn == "cbgsfid.json" else (apk + b"bad"),
            )
            self.assertFalse(ok_bad)
            self.assertEqual(wrote_bad, [])
            self.assertFalse(os.path.exists(os.path.join(d1, "cbgsfid.apk")))

            # Khớp sha → ghi cặp file thành công
            ok_good, ver, wrote_good, _ = gsfid_fetch(
                [d1],
                get=lambda fn: meta_raw if fn == "cbgsfid.json" else apk,
            )
            self.assertTrue(ok_good)
            self.assertEqual(ver, "1.3")
            self.assertEqual(wrote_good, [d1])
            self.assertTrue(os.path.isfile(os.path.join(d1, "cbgsfid.apk")))
            self.assertTrue(os.path.isfile(os.path.join(d1, "cbgsfid.json")))


class TestEnsureGsfidAndProtection(unittest.TestCase):
    def test_ensure_gsfid_installs_when_missing_or_outdated_skips_when_current(self):
        with tempfile.TemporaryDirectory() as td:
            apk_p = os.path.join(td, "cbgsfid.apk")
            with open(apk_p, "wb") as f:
                f.write(b"PK\x03\x04" + b"X" * 120)
            with open(os.path.join(td, "cbgsfid.json"), "w", encoding="utf-8") as f:
                json.dump({"ver": "1.5", "code": 5, "sha256": "a" * 64, "size": 124, "pkg": "vn.cloudblue.gsfid"}, f)

            # 1) Chưa cài → gọi install
            state = {"installed": False, "vc": 0, "installs": []}

            def sh(cmd, timeout=30):
                if cmd == "pm list packages":
                    return 0, ("package:vn.cloudblue.gsfid\n" if state["installed"] else "package:com.android.chrome\n")
                if cmd == "dumpsys package vn.cloudblue.gsfid":
                    return 0, f"    versionCode={state['vc']} minSdk=24 targetSdk=33\n"
                return 0, ""

            def inst(path):
                state["installs"].append(path)
                state["installed"] = True
                state["vc"] = 5
                return 0, "Success"

            dev = rp.Dev(sh, install=inst, log=lambda *a: None)
            self.assertTrue(dev.ensure_gsfid(gsfid_apk=apk_p))
            self.assertEqual(state["installs"], [apk_p])

            # 2) Đã cài bản 5 (=5) → KHÔNG cài lại
            self.assertTrue(dev.ensure_gsfid(gsfid_apk=apk_p))
            self.assertEqual(len(state["installs"]), 1)

            # 3) Đã cài bản 2 (<5) → cài đè (adb install -r)
            state["vc"] = 2
            self.assertTrue(dev.ensure_gsfid(gsfid_apk=apk_p))
            self.assertEqual(len(state["installs"]), 2)

    def test_protection_lists_include_gsfid(self):
        pkg = "vn.cloudblue.gsfid"
        self.assertIn(pkg, rb.CORE_PROTECTED_PKGS)
        blk, _, _ = rb.check_package(pkg, {"on": True, "cats": {"shop": True, "social": True, "gamble": True}, "extra": [pkg]})
        self.assertFalse(blk)
        self.assertIn(pkg, rp.NEVER_TOUCH)
        self.assertTrue(rp.is_never_touch(pkg))
        self.assertNotIn(pkg, rp.plan_disable([pkg], [pkg]))
        self.assertNotIn(pkg, rp.plan_uninstall([pkg, "com.khach.app"], []))
        _, daemon_src = _load_daemon_gsfid_fns()
        self.assertIn('GSFID_PKG_REAL = "vn.cloudblue.gsfid"', daemon_src)
        self.assertIn("REAL_KEEP = {GSFID_PKG_REAL}", daemon_src)


class TestRealGfixAndManifest(unittest.TestCase):
    def test_gfix_real_does_not_call_real_integrity_apply(self):
        with open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8") as fh:
            api_src = fh.read()

        # Kiểm khối act == "gfix" trong real_api.py
        m_gfix = re.search(r'if act == "gfix" and self\.command == "POST":.*?(?=\n\s*if act == "pif":)', api_src, re.S)
        self.assertIsNotNone(m_gfix, "Không thấy nhánh act == 'gfix' trong real_api.py")
        gfix_block = m_gfix.group(0)
        self.assertNotIn("real_integrity_apply", gfix_block)
        self.assertNotIn("install_pif", gfix_block)
        self.assertIn("real_gfix_one", gfix_block)
        # Nhánh Cloud Phone vẫn giữ nguyên
        self.assertIn("pm clear com.android.vending; pm clear com.google.android.gms", gfix_block)

        # Kiểm thực thi real_gfix_one
        m_fn = re.search(r"def real_gfix_one\(.*?\n(?=\n_rinfo_cache|def |\Z)", api_src, re.S)
        self.assertIsNotNone(m_fn)
        ns = {}
        exec(m_fn.group(0), ns)
        cmds = []
        res = ns["real_gfix_one"](lambda c, t=40: (cmds.append(c), "Success")[1])
        self.assertTrue(res["ok"])
        self.assertEqual(
            cmds,
            ["pm clear com.android.vending; am force-stop com.google.android.gms; am force-stop com.google.android.gsf"],
        )
        self.assertFalse(any("pm clear com.google.android.gsf" in c or "pm clear com.google.android.gms" in c for c in cmds))

        # Kiểm act == "gsf" dùng _real_read_gsf cho máy thật
        m_gsf = re.search(r'if act == "gsf":.*?(?=\n\s*if act == "gsfclean":)', api_src, re.S)
        self.assertIsNotNone(m_gsf)
        self.assertIn("_real_read_gsf", m_gsf.group(0))

    def test_gsfid_app_manifest_and_java_rules(self):
        with open(os.path.join(ROOT, "gsfid", "AndroidManifest.xml"), encoding="utf-8") as fh:
            mf = fh.read()
        self.assertIn('package="vn.cloudblue.gsfid"', mf)
        self.assertIn('android:minSdkVersion="24"', mf)
        self.assertIn('android:targetSdkVersion="33"', mf)
        self.assertIn("com.google.android.providers.gsf.permission.READ_GSERVICES", mf)
        self.assertIn('android:permission="android.permission.DUMP"', mf)
        self.assertIn('android:exported="true"', mf)
        self.assertIn("vn.cloudblue.gsfid.GET", mf)
        self.assertNotIn("<activity", mf)

        with open(os.path.join(ROOT, "gsfid", "src", "vn", "cloudblue", "gsfid", "Gsf.java"), encoding="utf-8") as fh:
            java = fh.read()
        self.assertIn("content://com.google.android.gsf.gservices", java)
        self.assertIn("content://com.google.android.gsf.gservices/prefix", java)
        self.assertIn("setResultCode(1)", java)
        self.assertIn("setResultCode(0)", java)
        self.assertNotIn("android.util.Log", java)
        self.assertNotIn("Log.", java)

    def test_cb_gen_bumped_to_2026121721(self):
        for rel in ("windows/realphone.py", "realphone/real_block.py", "realphone/real_daemon.py", "realphone/real_api.py"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                src = fh.read()
            m = re.search(r"cb-gen:\s*(\d{8,12})", src)
            self.assertIsNotNone(m, f"Thiếu cb-gen ở {rel}")
            self.assertGreaterEqual(int(m.group(1)), 2026121721, f"cb-gen ở {rel} phải >= 2026121721")


class TestGsfUpdateAutoInstall(unittest.TestCase):
    """#247: máy đang thuê chưa có app trợ giúp → _real_gsf_update tự cài; đọc hụt → thử lại sau 15 phút (không đợi 6 giờ)."""

    def _ns(self, read_val, ensure_log):
        with open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8") as fh:
            src = fh.read()
        import time as _t
        ns = {"re": re, "json": json, "time": _t, "urllib": __import__("urllib.parse"), "REAL_GSF_GAP_S": 6 * 3600, "_rl": {},
              "_GSF_BCAST_CMD": "", "_GSF_BCAST_RX": re.compile("x^"), "_GSF_Q_CMD": "", "_GSF_VAL_RX": re.compile("x^"),
              "real_adb": lambda *a, **k: (0, "", ""), "sb": lambda *a, **k: [], "_real_set": lambda *a, **k: None,
              "now": __import__("datetime").datetime.now,
              "realphone": type("RP", (), {"read_gsf": staticmethod(lambda sh: read_val)})}
        for name in ("real_merge_info_gsf", "_real_gsfid_ensure", "_real_gsf_update"):
            m = re.search(rf"def {name}\(.*?(?=\n(?:def |[A-Z_][A-Z0-9_]*\s*=)|\Z)", src, re.S)
            self.assertIsNotNone(m, name)
            exec(m.group(0), ns)
        m = re.search(r"^REAL_GSF_RETRY_S\s*=\s*(\d+)", src, re.M)
        self.assertIsNotNone(m)
        ns["REAL_GSF_RETRY_S"] = int(m.group(1))
        ns["real_gsfid_apk"] = lambda: "/x/cbgsfid.apk"
        class Dv:
            def ensure_gsfid(self, gsfid_apk=None):
                ensure_log.append(gsfid_apk)
                return True
        ns["real_devobj"] = lambda sr: Dv()
        return ns

    def test_missing_read_installs_helper_and_retries_soon(self):
        log = []
        ns = self._ns("", log)
        import time as _t
        t0 = _t.time()
        self.assertEqual(ns["_real_gsf_update"]({"id": "x", "info": "{}"}, "SR1"), "")
        self.assertEqual(log, ["/x/cbgsfid.apk"])
        due_in = ns["_rl"]["gsf_t"]["SR1"] + ns["REAL_GSF_GAP_S"] - t0
        self.assertLessEqual(due_in, ns["REAL_GSF_RETRY_S"] + 5)
        self.assertLessEqual(ns["REAL_GSF_RETRY_S"], 1800)

    def test_good_read_waits_full_gap(self):
        log = []
        ns = self._ns("3829104756182930471", log)
        self.assertEqual(ns["_real_gsf_update"]({"id": "x", "info": "{}"}, "SR2"), "3829104756182930471")
        self.assertEqual(ns["_rl"]["gsf_cache"]["SR2"][0], "3829104756182930471")
        import time as _t
        self.assertGreater(ns["_rl"]["gsf_t"]["SR2"], _t.time() - 5)

    def test_hint_skips_install(self):
        log = []
        ns = self._ns("", log)
        self.assertEqual(ns["_real_gsf_update"]({"id": "x", "info": "{}"}, "SR3", gsf_hint="1234567890"), "1234567890")
        self.assertEqual(log, [])

    def test_mkgsfid_replaces_manifest_version(self):
        with open(os.path.join(ROOT, ".github", "gsfid", "mkgsfid.sh"), encoding="utf-8") as fh:
            sh = fh.read()
        self.assertIn("--replace-version", sh)


class TestRealGfixAuto(unittest.TestCase):
    """#245/#253/#258 (17/12r16): real_gfix_stage và real_merge_info_gfix."""

    def _ns(self):
        import ast
        import datetime
        with open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8") as fh:
            src = fh.read()
        ns = {
            "json": json,
            "datetime": datetime,
            "now": lambda: datetime.datetime(2026, 12, 17, 15, 0, 0, tzinfo=datetime.timezone.utc),
        }
        tree = ast.parse(src)
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name) and tgt.id == "REAL_GFIX_STAGES_S":
                        exec(compile(ast.Module(body=[node], type_ignores=[]), "real_daemon.py", "exec"), ns)
            elif isinstance(node, ast.FunctionDef) and node.name in ("real_gfix_stage", "real_merge_info_gfix"):
                exec(compile(ast.Module(body=[node], type_ignores=[]), "real_daemon.py", "exec"), ns)
        return ns

    def test_real_gfix_stage_cases(self):
        import datetime
        ns = self._ns()
        st = ns["real_gfix_stage"]
        reg_iso = "2026-12-17T10:00:00Z"
        t0 = datetime.datetime(2026, 12, 17, 10, 0, 0, tzinfo=datetime.timezone.utc).timestamp()
        gsf = "3829104756182930471"

        self.assertEqual(st({"gsf": gsf}, reg_iso, t0 + 119), 0)
        self.assertEqual(st({"gsf": gsf}, reg_iso, t0 + 180), 1)
        # Vừa chạy lượt 1 cách 5 phút → 0
        self.assertEqual(
            st({"gsf": gsf, "gfix": {"gsf": gsf, "reg_at": reg_iso, "n": 1, "at": "2026-12-17T10:58:00Z"}}, reg_iso, t0 + 63 * 60),
            0,
        )
        # +65 phút sau khi lượt 1 chạy lúc +3 phút → 2
        self.assertEqual(
            st({"gsf": gsf, "gfix": {"gsf": gsf, "reg_at": reg_iso, "n": 1, "at": "2026-12-17T10:03:00Z"}}, reg_iso, t0 + 65 * 60),
            2,
        )
        # Trễ 7 giờ khi n=0 → nhảy thẳng 3
        self.assertEqual(st({"gsf": gsf}, reg_iso, t0 + 7 * 3600), 3)
        # Đã xong 3/3 → 0
        self.assertEqual(
            st({"gsf": gsf, "gfix": {"gsf": gsf, "reg_at": reg_iso, "n": 3, "at": "2026-12-17T17:00:00Z"}}, reg_iso, t0 + 8 * 3600),
            0,
        )
        # GSF đổi / reg_at đổi → chạy lại từ 1
        self.assertEqual(
            st({"gsf": "4918273645019283746", "gfix": {"gsf": gsf, "reg_at": reg_iso, "n": 3, "at": "2026-12-17T10:03:00Z"}}, reg_iso, t0 + 180),
            1,
        )
        self.assertEqual(
            st({"gsf": gsf, "gfix": {"gsf": gsf, "reg_at": "2026-12-17T08:00:00Z", "n": 3, "at": "2026-12-17T08:03:00Z"}}, reg_iso, t0 + 180),
            1,
        )

    def test_real_merge_info_gfix_preserves_other_keys(self):
        ns = self._ns()
        merge = ns["real_merge_info_gfix"]
        raw = json.dumps({"box": "Box 2", "slot": 7, "gsf": "3829104756182930471"})
        res = json.loads(merge(raw, "3829104756182930471", "2026-12-17T10:00:00Z", 2, "2026-12-17T11:05:00Z"))
        self.assertEqual(res["box"], "Box 2")
        self.assertEqual(res["slot"], 7)
        self.assertEqual(res["gsf"], "3829104756182930471")
        self.assertEqual(res["gfix"], {"gsf": "3829104756182930471", "reg_at": "2026-12-17T10:00:00Z", "n": 2, "at": "2026-12-17T11:05:00Z"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
