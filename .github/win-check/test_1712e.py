# -*- coding: utf-8 -*-
"""17/12e · #198 — Kiểm thử Gói E (Cloud Phone: bộ cài phần mềm có sẵn + tự kiểm công cụ admin/cp-selftest):
  E1. KHO_APPS & KHO_GROUPS: mọi app có id/name/pkg/grp/src/home https, không trùng id, không domain mirror, bộ cơ bản đủ 5 app,
      _kho_resolve khớp asset thật, store GET trả groups + grp + basic, POST {basic:true} cài tuần tự.
  E2. admin/cp-selftest: chặn máy đang có khách thuê trừ khi force:true (và cấm deep:true khi có khách), hạn giờ từng mục ≤ 20s,
      lỗi 1 mục không dừng cả lượt, root/rootcfg chưa root trả ok=None (không tính fail), rotate tự hoàn tác, reboot CHỈ chạy khi deep:true,
      lưu tối đa 50 lượt vào logs/cp-selftest.json, GET admin/cp-selftest trả tổng hợp {ok, fail, na}.
  E3. play.html (web-3.72 + tìm bỏ dấu + nhóm + nút ⚡ Cài bộ cơ bản) · index.html (admin Cloud Phone 🧪 Kiểm công cụ + hỏi xác nhận khách đang thuê) ·
      KHÔNG đụng realphone/ hay windows/realtools.py.
"""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import types
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CPAPI_P = os.path.join(ROOT, "cpapi.py")
PLAY_P = os.path.join(ROOT, "blueroblox-site", "play.html")
INDEX_P = os.path.join(ROOT, "blueroblox-site", "index.html")
SUA_P = os.path.join(ROOT, "windows", "sua-tat-ca.py")

CPAPI_SRC = open(CPAPI_P, encoding="utf-8").read()
PLAY_SRC = open(PLAY_P, encoding="utf-8").read()
INDEX_SRC = open(INDEX_P, encoding="utf-8").read()
SUA_SRC = open(SUA_P, encoding="utf-8").read()

MIRROR_DOMAINS = (
    "apkpure", "apkmirror", "uptodown", "aptoide", "apkcombo",
    "apkmonk", "apkpure.net", "apkmirror.com", "malavida", "softonic", "en.uptodown",
)


def _pick(src, names, ns, fname="cpapi.py"):
    tree = ast.parse(src, filename=fname)
    want = set(names)
    body = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name in want:
            body.append(node)
        elif isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in want for t in targets):
                body.append(node)
    mod = ast.Module(body=body, type_ignores=[])
    ast.fix_missing_locations(mod)
    exec(compile(mod, fname, "exec"), ns)
    return ns


def _load_kho_ns():
    ns = {"re": re, "json": json, "urllib": urllib, "threading": threading}
    return _pick(CPAPI_SRC, {"KHO_GROUPS", "KHO_APPS", "KHO_ABI_ALIAS", "_kho_resolve"}, ns)


def _load_selftest_ns(td):
    ns = {
        "os": os, "re": re, "json": json, "time": time, "threading": threading,
        "subprocess": subprocess, "urllib": urllib,
        "HOME": td, "NODE_ID": "win-test-e", "CPAPI_VER": "10/12j", "PCTL_LONG": 60,
        "out": lambda r: (r.stdout.decode("utf-8", "replace") if isinstance(getattr(r, "stdout", None), (bytes, bytearray)) else str(getattr(r, "stdout", r) or "")),
        "shell": lambda port, cmd, t=20: types.SimpleNamespace(returncode=0, stdout=b""),
        "adb": lambda port, args, t=20: types.SimpleNamespace(returncode=0, stdout=b""),
        "clone_cap": lambda port: 4,
        "wait_ready": lambda cont, port: True,
        "sb_get": lambda path: [],
    }
    _pick(CPAPI_SRC, {
        "KHO_APPS", "CP_SELFTEST_F", "CP_SELFTEST_MAX", "CP_SELFTEST_ITEM_T",
        "_CP_SELFTEST_LOCK", "_cp_parse_iso_ts", "_cp_selftest_rented",
        "_cp_selftest_owner_admin", "_cp_selftest_summary", "_cp_selftest_load",
        "_cp_selftest_save", "cp_selftest_run",
    }, ns)
    ns["CP_SELFTEST_F"] = os.path.join(td, "logs", "cp-selftest.json")
    return ns


def test_e1_kho_apps_valid_and_no_mirrors():
    ns = _load_kho_ns()
    apps = ns["KHO_APPS"]
    groups = ns["KHO_GROUPS"]
    assert len(apps) >= 8, f"KHO_APPS phải mở rộng (hiện có {len(apps)})"
    grp_ids = {g["id"] for g in groups}
    assert grp_ids == {"tool", "util", "net", "browser"}, grp_ids
    for g in groups:
        assert g.get("name") and g.get("name_en"), g

    seen_ids = set()
    seen_pkgs = set()
    for a in apps:
        for req in ("id", "name", "pkg", "grp", "src", "home", "desc", "desc_en", "icon"):
            assert a.get(req), f"App thiếu trường {req}: {a}"
        assert a["id"] not in seen_ids, f"Trùng id: {a['id']}"
        seen_ids.add(a["id"])
        assert a["pkg"] not in seen_pkgs, f"Trùng pkg: {a['pkg']}"
        seen_pkgs.add(a["pkg"])
        assert a["grp"] in grp_ids, f"Nhóm không hợp lệ: {a['grp']}"
        assert a["home"].startswith("https://"), f"home phải là https: {a['home']}"
        assert a["src"] in ("github", "page"), f"src lạ: {a['src']}"
        urls_to_check = [a["home"], a.get("page") or "", a.get("link") or "", a.get("repo") or ""]
        for u in urls_to_check:
            low = u.lower()
            for bad in MIRROR_DOMAINS:
                assert bad not in low, f"Cấm domain mirror {bad} trong {a['id']}: {u}"
        if a["src"] == "page":
            assert a["page"].startswith("https://"), f"page phải là https: {a['page']}"

    basic_ids = {a["id"] for a in apps if a.get("basic")}
    for must_basic in ("termux", "mt", "zarchiver", "sai", "materialfiles"):
        assert must_basic in basic_ids, f"Thiếu {must_basic} trong bộ cơ bản: {basic_ids}"


def test_e1_kho_resolve_matches_real_assets():
    ns = _load_kho_ns()
    fake_gh = {
        "termux/termux-app": {"tag_name": "v0.118.1", "assets": [
            {"name": "termux-app_v0.118.1+github-debug_x86_64.apk", "browser_download_url": "https://github.com/t/1.apk", "digest": "sha256:abc"},
        ]},
        "termux/termux-api": {"tag_name": "v0.54.1", "assets": [
            {"name": "termux-api-app_v0.54.1+github.debug.apk", "browser_download_url": "https://github.com/t/api.apk"},
        ]},
        "MuntashirAkon/AppManager": {"tag_name": "v4.1.1", "assets": [
            {"name": "AppManager_v4.1.1.apk", "browser_download_url": "https://github.com/t/am.apk"},
        ]},
        "zhanghai/MaterialFiles": {"tag_name": "v1.7.5", "assets": [
            {"name": "app-release-universal.apk", "browser_download_url": "https://github.com/t/mf.apk"},
        ]},
        "Aefyr/SAI": {"tag_name": "4.5", "assets": [
            {"name": "SAI-4.5.apk", "browser_download_url": "https://github.com/t/sai.apk"},
        ]},
        "localsend/localsend": {"tag_name": "v1.19.1", "assets": [
            {"name": "LocalSend-1.19.1-android-x64.apk", "browser_download_url": "https://github.com/t/ls-x64.apk"},
            {"name": "LocalSend-1.19.1-android-arm64v8.apk", "browser_download_url": "https://github.com/t/ls-arm64.apk"},
        ]},
        "2dust/v2rayNG": {"tag_name": "2.3.15", "assets": [
            {"name": "v2rayNG_2.3.15_x86_64.apk", "browser_download_url": "https://github.com/t/v2-x64.apk"},
        ]},
        "brave/brave-browser": {"tag_name": "v1.101.66", "assets": [
            {"name": "BraveMonox64.apk", "browser_download_url": "https://github.com/t/brave-x64.apk"},
        ]},
    }
    fake_pages = {
        "https://mt.cc/download/": '<a href="https://pan.mt2.cn/apk/21604">MT</a>',
        "https://zdevs.ru/en/za/apk.html": '<a href="/files/za/ZArchiver_1_0_10_x86_64_release.apk">ZA</a>',
        "https://f-droid.org/en/": '<a href="https://f-droid.org/F-Droid.apk">F-Droid</a>',
    }

    def fake_get(url, accept=None, limit=4 * 1024 * 1024):
        for repo, payload in fake_gh.items():
            if f"/repos/{repo}/releases/latest" in url:
                return json.dumps(payload).encode()
        if url in fake_pages:
            return fake_pages[url].encode()
        raise RuntimeError("unexpected url " + url)

    ns["_kho_get"] = fake_get
    for a in ns["KHO_APPS"]:
        ver, url, sha, abi = ns["_kho_resolve"](a, ["x86_64", "arm64-v8a", "universal"])
        assert ver and url.startswith("https://"), (a["id"], ver, url, abi)


def test_e1_store_get_and_post_basic_present():
    assert '"groups": groups' in CPAPI_SRC, "store GET phải trả trường groups"
    assert '"grp": a.get("grp")' in CPAPI_SRC and '"basic": bool(a.get("basic"))' in CPAPI_SRC
    assert 'sbody.get("basic") is True' in CPAPI_SRC, "store POST phải có nhánh {basic: true}"
    assert "Đang cài {idx}/{total}:" in CPAPI_SRC, "POST {basic:true} phải báo tiến độ từng app"
    assert "realtools.install_pkg_direct" in CPAPI_SRC, "Giữ nguyên đường cài máy thật gọi realtools.install_pkg_direct"


def test_e2_selftest_rented_guard():
    td = tempfile.mkdtemp(prefix="cb1712e_")
    ns = _load_selftest_ns(td)
    rented_fn = ns["_cp_selftest_rented"]
    now = 1_800_000_000.0
    future_iso = "2099-01-01T00:00:00Z"
    past_iso = "2020-01-01T00:00:00Z"

    # Active customer machine → rented=True
    assert rented_fn({"status": "active", "user_id": "cust-1", "expires_at": future_iso}, admin_uid="adm-1", now=now) is True
    # Expired → rented=False
    assert rented_fn({"status": "active", "user_id": "cust-1", "expires_at": past_iso}, admin_uid="adm-1", now=now) is False
    # Status expired → rented=False
    assert rented_fn({"status": "expired", "user_id": "cust-1", "expires_at": future_iso}, admin_uid="adm-1", now=now) is False
    # Admin's own machine → rented=False
    assert rented_fn({"status": "active", "user_id": "adm-1", "expires_at": future_iso}, admin_uid="adm-1", now=now) is False
    # Owner is another admin → rented=False
    assert rented_fn({"status": "active", "user_id": "adm-2", "expires_at": future_iso}, admin_uid="adm-1", is_owner_admin=True, now=now) is False
    # Test machine → rented=False
    assert rented_fn({"status": "active", "user_id": "cust-1", "test_pkg": True, "expires_at": future_iso}, admin_uid="adm-1", now=now) is False


def test_e2_selftest_run_readonly_and_deep_and_persistence():
    td = tempfile.mkdtemp(prefix="cb1712e_")
    ns = _load_selftest_ns(td)
    rot_writes = []
    restarted = []

    def fake_sh(cmd, t=18):
        assert t <= 20, f"Hạn giờ từng mục vượt 20s: {t} ({cmd})"
        if cmd == "echo ok": return "ok\n"
        if cmd == "settings get system user_rotation": return "1\n"
        if cmd.startswith("settings put system user_rotation "):
            rot_writes.append(cmd.split()[-1])
            return ""
        if "wm density" in cmd: return "Physical density: 320\nPhysical size: 720x1280\n"
        if cmd == "wm size": return "Physical size: 720x1280\n"
        if "com.google.android.gsf.gservices" in cmd: return "Row: 0 _id=1, name=android_id, value=3912345678901234567\n"
        if cmd == "pm list packages": return "package:com.android.vending\npackage:com.google.android.gms\npackage:com.termux\n"
        if "ro.build.version.sdk" in cmd: return "32\n"
        if "cmd location help" in cmd: return "Location manager (location) commands:\n"
        if cmd == "pm list users": return "Users:\n\tUserInfo{0:Owner:c13} running\n"
        if cmd == "pm get-max-users": return "Maximum supported users: 4\n"
        if "enable_freeform_support" in cmd: return "1\n"
        if "su -c id" in cmd: return "su: not found\n"
        if "http_proxy" in cmd: return "null\n"
        if "dumpsys display" in cmd: return "mDefaultPeakRefreshRate=60.0\n"
        if "dumpsys input_method" in cmd: return "mInputShown=false mShowRequested=false\n"
        return ""

    def fake_adb(args, t=18):
        assert t <= 20, f"Hạn giờ adb vượt 20s: {t}"
        if args == ["exec-out", "screencap", "-p"]:
            return types.SimpleNamespace(returncode=0, stdout=b"\x89PNG\r\n\x1a\n" + b"\x00" * 2048)
        return types.SimpleNamespace(returncode=0, stdout=b"")

    p = {"id": "11111111-1111-1111-1111-111111111111", "name": "CP-Test", "port": 16384, "container": "cp_test1", "fps": 60}
    rec = ns["cp_selftest_run"](
        p, deep=False, sh_fn=fake_sh, adb_fn=fake_adb,
        head_fn=lambda u, t=15: (200, u),
        small_fn=lambda u, t=15: b"Keep it logically awesome.",
        restart_fn=lambda c: (restarted.append(c), types.SimpleNamespace(returncode=0, stdout=b""))[1],
        wait_fn=lambda c, pt: True,
    )
    by_tool = {x["tool"]: x for x in rec["items"]}
    # Every non-deep tool present and reboot NOT executed
    for must_tool in ("adb", "shot", "rotate", "density", "display", "gsf", "gfix", "pif", "store", "fromurl", "gps", "clone", "win", "root", "rootcfg", "proxy", "fps", "ime"):
        assert must_tool in by_tool, f"Thiếu mục kiểm {must_tool}"
    assert "reboot" not in by_tool and not restarted, "reboot KHÔNG được chạy khi deep=False"
    # rotate restored exact old value "1"
    assert rot_writes == ["1"], f"rotate phải hoàn tác đúng giá trị cũ '1': {rot_writes}"
    # unrooted machine: root & rootcfg ok=None ("máy chưa root"), NOT counted as fail
    assert by_tool["root"]["ok"] is None and by_tool["root"]["why"] == "máy chưa root"
    assert by_tool["rootcfg"]["ok"] is None and by_tool["rootcfg"]["why"] == "máy chưa root"
    assert rec["summary"]["fail"] == 0, rec["items"]
    assert rec["summary"]["na"] == 2 and rec["summary"]["ok"] == 16, rec["summary"]

    # Error in 1 item does NOT abort remaining checks
    def flaky_sh(cmd, t=18):
        if "wm density" in cmd:
            raise subprocess.TimeoutExpired(cmd="adb", timeout=t)
        return fake_sh(cmd, t)
    rec_err = ns["cp_selftest_run"](
        p, deep=False, sh_fn=flaky_sh, adb_fn=fake_adb,
        head_fn=lambda u, t=15: (200, u), small_fn=lambda u, t=15: b"ok",
    )
    bt_err = {x["tool"]: x for x in rec_err["items"]}
    assert bt_err["density"]["ok"] is False and "Hết giờ" in bt_err["density"]["why"]
    assert bt_err["display"]["ok"] is True and bt_err["ime"]["ok"] is True, "Lỗi 1 mục không được dừng cả lượt"

    # deep=True executes reboot
    rec_deep = ns["cp_selftest_run"](
        p, deep=True, sh_fn=fake_sh, adb_fn=fake_adb,
        head_fn=lambda u, t=15: (200, u), small_fn=lambda u, t=15: b"ok",
        restart_fn=lambda c: (restarted.append(c), types.SimpleNamespace(returncode=0, stdout=b""))[1],
        wait_fn=lambda c, pt: True,
    )
    assert restarted == ["cp_test1"]
    assert any(x["tool"] == "reboot" and x["ok"] is True for x in rec_deep["items"])

    # Persistence trims to 50 most recent runs
    fp = os.path.join(td, "logs", "cp-selftest.json")
    for i in range(55):
        ns["_cp_selftest_save"]({"t": 1000 + i, "phone_id": p["id"], "node": "n", "ver": "10/12j", "items": []}, path=fp)
    saved = ns["_cp_selftest_load"](path=fp)
    assert len(saved) == 50 and saved[0]["t"] == 1005 and saved[-1]["t"] == 1054


def test_e2_cpapi_route_and_ui_present():
    assert 'if act == "cp-selftest" and self.command == "GET":' in CPAPI_SRC
    assert 'if act == "cp-selftest" and self.command == "POST":' in CPAPI_SRC
    assert "_cp_selftest_rented(" in CPAPI_SRC and "CP_SELFTEST_ITEM_T" in CPAPI_SRC
    assert 'VER = "17/12e"' in SUA_SRC or 'VER = "17/12f"' in SUA_SRC

    # play.html checks
    assert 'const VER = "web-3.72";' in PLAY_SRC or 'const VER = "web-3.73";' in PLAY_SRC or 'const VER = "web-3.74";' in PLAY_SRC
    assert "web-3.72 · 17/12e · #198" in PLAY_SRC
    assert "⚡ Cài bộ cơ bản" in PLAY_SRC
    assert 'id="s-q"' in PLAY_SRC and 'id="s-grps"' in PLAY_SRC
    assert "{ basic: true }" in PLAY_SRC

    # index.html admin Cloud Phone checks (without touching customer homepage)
    assert "🧪 Kiểm công cụ" in INDEX_SRC
    assert 'cpapiCall("admin/cp-selftest"' in INDEX_SRC
    assert "Máy đang có khách, chỉ kiểm chỉ đọc?" in INDEX_SRC
    assert "force: true" in INDEX_SRC


def test_e3_no_realphone_files_modified():
    # chỉ kiểm khi đang ở chính nhánh gói E (sau khi gộp, main có thay đổi máy thật hợp lệ của gói khác)
    br = subprocess.run(["git", "-C", ROOT, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip()
    if br != "cloudphone-bo-cai-selftest-1712e":
        return
    r = subprocess.run(["git", "-C", ROOT, "diff", "--name-only", "origin/main"], capture_output=True, text=True)
    if r.returncode == 0:
        changed = [l.strip() for l in r.stdout.splitlines() if l.strip()]
        bad = [f for f in changed if f.startswith("realphone/") or f == "windows/realtools.py"]
        assert not bad, f"Gói E KHÔNG được sửa file máy thật: {bad}"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    ok = fail = 0
    for fn in tests:
        try:
            fn()
            ok += 1
            print(f"  ✓ {fn.__name__}")
        except Exception as e:
            fail += 1
            print(f"  ✗ {fn.__name__} :: {e}")
    print(f"\nTổng kết 17/12e (Gói E · #198): {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
