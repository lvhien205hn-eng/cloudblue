# -*- coding: utf-8 -*-
"""17/12r3 · #212 — Kiểm thử tương thích game yêu cầu ROM chứng nhận Google trên MÁY THẬT:
  R1. windows/realtools.py `real_cert_state(sh)`:
      - 3 bộ prop giả: Ulefone spoofed trên Exynos 9810 → cert="no", spoofed_rom=True;
        Samsung SM-G960F release-keys + verifiedbootstate=green → cert="ok", spoofed_rom=False;
        thiếu/rỗng → cert="unk", spoofed_rom=False.
      - Tuyệt đối CHỈ ĐỌC (không chạy lệnh ghi).
  R2. realphone/real_daemon.py `real_merge_info_cert` & `_real_cert_due`:
      - Gộp `info.cert` giữ nguyên mọi khoá khác (box/slot/via/root/blocked...).
      - Chu kỳ ≥ 6 giờ, chạy lúc máy mới cắm, tôn trọng cửa sổ yên lặng / máy đang thuê.
  R3. Danh sách game cần chứng nhận `REAL_GAME_COMPAT_DEFAULT` / `real_game_compat_list`:
      - Mặc định chứa `app.realmoflegends.game` (Realm of Legends).
      - Admin [máy thật] có ô sửa & lưu `settings.data.real_game_compat`.
  R4. Admin [máy thật] trong index.html có huy hiệu ✅ ROM chứng nhận / ⚠️ ROM chưa chứng nhận / ?.
  R5. Khách (play.html): thông báo 1 lần / máy / app (nhớ localStorage) CHỈ trong nhánh máy thật (`P.real`), KHÔNG chặn khách.
  R6. realphone/sua-may-that.py VER == "17/12r3", cb-gen >= 2026121703.
  R7. KHÔNG có diff ở phần Cloud Phone (`cloudphoned.py`, `windows/phonectl.py`, `windows/bluestream.py`, `cpapi.py`).
"""
import ast
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))

import realtools as rt

DAEMON_P = os.path.join(ROOT, "realphone", "real_daemon.py")
API_P = os.path.join(ROOT, "realphone", "real_api.py")
SUA_P = os.path.join(ROOT, "realphone", "sua-may-that.py")
RT_P = os.path.join(ROOT, "windows", "realtools.py")
INDEX_P = os.path.join(ROOT, "blueroblox-site", "index.html")
PLAY_P = os.path.join(ROOT, "blueroblox-site", "play.html")

DAEMON_SRC = open(DAEMON_P, encoding="utf-8").read()
API_SRC = open(API_P, encoding="utf-8").read()
SUA_SRC = open(SUA_P, encoding="utf-8").read()
RT_SRC = open(RT_P, encoding="utf-8").read()
INDEX_SRC = open(INDEX_P, encoding="utf-8").read()
PLAY_SRC = open(PLAY_P, encoding="utf-8").read()


def _gen_of(src):
    m = re.search(r"cb-gen:\s*(\d{8,12})", src)
    return int(m.group(1)) if m else 0


def _pick(src, names, ns, fname):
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


def test_r1_real_cert_state_three_prop_sets_and_readonly():
    seen_cmds = []

    def mk_sh(prop_lines):
        def _sh(cmd, timeout=20):
            seen_cmds.append(cmd)
            assert not re.search(r"\b(setprop|settings\s+put|pm|rm|mv|dd|reboot|su)\b", cmd), f"real_cert_state KHÔNG được chạy lệnh ghi: {cmd}"
            return prop_lines
        return _sh

    # 1. Ulefone spoofed ROM trên phần cứng Samsung Exynos 9810 → no, spoofed_rom=True
    ulefone_props = "\n".join([
        "ro.build.fingerprint=Ulefone/Armor_Pad_3_Pro/Armor_Pad_3_Pro:12/SP1A.210812.016/12345:user/release-keys",
        "ro.build.tags=release-keys",
        "ro.boot.verifiedbootstate=orange",
        "ro.product.model=Armor Pad 3 Pro",
        "ro.product.brand=Ulefone",
        "ro.product.manufacturer=Ulefone",
        "ro.product.board=exynos9810",
        "ro.board.platform=mt6789",
        "ro.hardware=exynos9810",
        "ro.bootloader=G960FXXUHFVG4",
        "ro.build.version.release=12",
        "CMDLINE=androidboot.hardware=samsungexynos9810",
        "DT_MODEL=Samsung STARLTE EUR OPEN rev26",
    ])
    r_spoof = rt.real_cert_state(mk_sh(ulefone_props))
    assert r_spoof["cert"] == "no", r_spoof
    assert r_spoof["spoofed_rom"] is True, r_spoof
    assert "Ulefone/" in r_spoof["fp"] and r_spoof["why"], r_spoof

    # 2. Samsung SM-G960F release-keys + verifiedbootstate=green → ok, spoofed_rom=False
    samsung_props = "\n".join([
        "ro.build.fingerprint=samsung/starltexx/starlte:10/QP1A.190711.020/G960FXXUHFVG4:user/release-keys",
        "ro.build.tags=release-keys",
        "ro.boot.verifiedbootstate=green",
        "ro.product.model=SM-G960F",
        "ro.product.brand=samsung",
        "ro.product.manufacturer=samsung",
        "ro.product.board=exynos9810",
        "ro.board.platform=exynos9810",
        "ro.hardware=samsungexynos9810",
        "ro.bootloader=G960FXXUHFVG4",
        "ro.build.version.release=10",
        "CMDLINE=androidboot.verifiedbootstate=green",
        "DT_MODEL=Samsung STARLTE EUR OPEN rev26",
    ])
    r_ok = rt.real_cert_state(mk_sh(samsung_props))
    assert r_ok["cert"] == "ok", r_ok
    assert r_ok["spoofed_rom"] is False, r_ok
    assert r_ok["fp"].startswith("samsung/starltexx/"), r_ok

    # 3. Thiếu / rỗng props → unk, spoofed_rom=False
    r_unk = rt.real_cert_state(mk_sh(""))
    assert r_unk["cert"] == "unk", r_unk
    assert r_unk["spoofed_rom"] is False, r_unk
    assert r_unk["fp"] == "" and r_unk["why"], r_unk
    assert len(seen_cmds) == 3


def test_r2_daemon_merges_info_cert_and_respects_6h_and_quiet():
    import datetime, time
    ns = {
        "json": json, "time": time,
        "now": lambda: datetime.datetime(2026, 12, 17, 8, 0, 0, tzinfo=datetime.timezone.utc),
        "_rl": {},
    }
    _pick(DAEMON_SRC, {"REAL_CERT_GAP_S", "real_merge_info_cert", "_real_cert_due"}, ns, "real_daemon.py")
    assert ns["REAL_CERT_GAP_S"] >= 6 * 3600

    # Merge preserves every existing key in real_devices.info
    old_info = json.dumps({
        "v": 1, "node": "win93", "box": "box1", "slot": 5, "via": "lan",
        "lan_ip": "192.168.1.55", "root": "none", "blocked": [{"pkg": "com.shopee.vn"}],
    })
    cert_obj = {"cert": "no", "why": "ROM giả model", "fp": "Ulefone/...", "spoofed_rom": True}
    merged_s = ns["real_merge_info_cert"](old_info, cert_obj, now_iso="2026-12-17T08:00:00Z")
    merged = json.loads(merged_s)
    assert merged["box"] == "box1" and merged["slot"] == 5 and merged["via"] == "lan"
    assert merged["lan_ip"] == "192.168.1.55" and merged["blocked"] == [{"pkg": "com.shopee.vn"}]
    assert merged["cert"]["cert"] == "no" and merged["cert"]["spoofed_rom"] is True
    assert merged["cert"]["at"] == "2026-12-17T08:00:00Z"

    # Due logic: new plug → True; <6h → False; ≥6h → True; rented in quiet window → False; busy → False
    sr = "SER_TEST_1"
    d = {"id": "dev-1", "info": old_info}
    assert ns["_real_cert_due"](sr, d, is_rented=False, quiet_ok=True, busy=False, now_ts=1000.0) is True
    assert ns["_real_cert_due"](sr, d, is_rented=True, quiet_ok=False, busy=False, now_ts=1000.0) is False
    assert ns["_real_cert_due"](sr, d, is_rented=False, quiet_ok=True, busy=True, now_ts=1000.0) is False
    ns["_rl"]["cert_t"][sr] = 1000.0
    assert ns["_real_cert_due"](sr, d, is_rented=False, quiet_ok=True, busy=False, now_ts=1000.0 + 3600) is False
    assert ns["_real_cert_due"](sr, d, is_rented=False, quiet_ok=True, busy=False, now_ts=1000.0 + 6 * 3600 + 1) is True


def test_r3_r4_game_compat_default_and_admin_ui():
    # Default list contains app.realmoflegends.game
    def_list = rt.real_game_compat_list(None)
    assert any(x["pkg"] == "app.realmoflegends.game" and x["need"] == "integrity" for x in def_list), def_list
    assert rt.real_game_compat_list({}) == def_list
    custom = rt.real_game_compat_list({"real_game_compat": [{"pkg": "com.test.game", "name": "Test Game", "need": "integrity"}]})
    assert len(custom) == 1 and custom[0]["pkg"] == "com.test.game"

    # Admin [máy thật] in index.html has badges and editor
    assert "✅ ROM chứng nhận" in INDEX_SRC
    assert "⚠️ ROM chưa chứng nhận — game kiểm máy" in INDEX_SRC
    assert "real_game_compat" in INDEX_SRC
    assert 'id="rl-compat-box"' in INDEX_SRC and 'id="rl-compat-save"' in INDEX_SRC
    assert "app.realmoflegends.game" in INDEX_SRC


def test_r5_play_html_notice_only_in_real_branch():
    msg = "Game này chỉ chạy trên điện thoại được Google chứng nhận. Máy này chưa đạt — vui lòng liên hệ shop để đổi sang máy phù hợp."
    assert msg in PLAY_SRC
    assert "REAL_COMPAT_DEF" in PLAY_SRC and "app.realmoflegends.game" in PLAY_SRC
    assert "cb_rcert_warn_" in PLAY_SRC and "localStorage" in PLAY_SRC
    # Verify realCompatWarnNow / realCompatCheckPkg / realCompatStart all guard with `if (!P.real`
    for fn_name in ("realCompatWarnNow", "realCompatCheckPkg", "realCompatStart"):
        m = re.search(rf"function {fn_name}\([^)]*\)\s*\{{([\s\S]{{0,160}})", PLAY_SRC)
        assert m and "if (!P.real" in m.group(1), f"{fn_name} phải kiểm tra !P.real đầu hàm"
    # Verify launch hook is gated by P.real and does NOT block launch (called AFTER api(.../launch))
    m_launch = re.search(r'api\(P\.id \+ "/launch"[^\n]+', PLAY_SRC)
    assert m_launch and "if (P.real" in m_launch.group(0) and "realCompatCheckPkg(pkg)" in m_launch.group(0)
    # real_api.py returns cert & top_pkg only for real_device
    assert 'info_out["cert"] = _rinfo_cert(port)' in API_SRC
    assert 'info_out["top_pkg"] = _real_top_pkg(port)' in API_SRC


def test_r6_versions_and_cb_gen():
    assert 'VER = "17/12r3"' in SUA_SRC or 'VER = "17/12r4"' in SUA_SRC or 'VER = "17/12r5"' in SUA_SRC or 'VER = "17/12r6"' in SUA_SRC or 'VER = "17/12r7"' in SUA_SRC or 'VER = "17/12r9"' in SUA_SRC or 'VER = "17/12r11"' in SUA_SRC or 'VER = "17/12r12"' in SUA_SRC or 'VER = "17/12r13"' in SUA_SRC or 'VER = "17/12r14"' in SUA_SRC
    for name, src in (
        ("realphone/sua-may-that.py", SUA_SRC),
        ("realphone/real_daemon.py", DAEMON_SRC),
        ("realphone/real_api.py", API_SRC),
        ("windows/realtools.py", RT_SRC),
    ):
        assert _gen_of(src) >= 2026121703, f"{name} cb-gen phải >= 2026121703 (got {_gen_of(src)})"


def test_r7_no_cloudphone_files_modified():
    # chỉ kiểm khi đang ở chính nhánh gói R3 (sau khi gộp, main có thay đổi Cloud Phone hợp lệ của gói khác)
    br = subprocess.run(["git", "-C", ROOT, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip()
    if br != "realphone-game-tuong-thich-1712r3":
        return
    r = subprocess.run(["git", "-C", ROOT, "diff", "--name-only", "origin/main"], capture_output=True, text=True)
    if r.returncode == 0:
        changed = [l.strip() for l in r.stdout.splitlines() if l.strip()]
        forbidden = {"cloudphoned.py", "windows/phonectl.py", "windows/bluestream.py", "cpapi.py", "windows/sua-tat-ca.py"}
        bad = [f for f in changed if f in forbidden]
        assert not bad, f"Gói R3 KHÔNG được sửa file Cloud Phone: {bad}"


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
    print(f"\nTổng kết 17/12r3 (Gói R3 · #212): {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
