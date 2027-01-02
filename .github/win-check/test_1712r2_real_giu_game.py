# -*- coding: utf-8 -*-
"""17/12r2 · #210 — Kiểm thử giữ game cài sẵn của shop trên MÁY THẬT:
  1. windows/realphone.py: plan_disable & hide_extra_apps & prep KHÔNG BAO GIỜ tắt app bên thứ ba (`pm list packages -3`).
  2. Giữ game chủ shop cài qua các lượt thuê: merge_baseline_user_pkgs + plan_uninstall không gỡ app đã gộp + real_keep_idle_ok.
  3. Tự sửa 1 lần (`fix_ver="17.12r2"`): bật lại đúng app `-3` đang bị tắt (dữ liệu thật 29b95621a1d1c9), bỏ qua gói trong sổ chặn & nhóm chặn đang bật.
  4. cpapi `admin/real-keep-apps`: từ chối máy đang thuê (409), bật lại & gộp baseline trên máy chưa thuê, hỗ trợ `all:true`.
  5. windows/realtools.py `real_probe_run`: trả `why` + `enabled_state` đúng cho `enabled=3`, `suspended=true`, và không có màn hình khởi động.
  6. Web admin `blueroblox-site/index.html`: nút 📌 Giữ app hiện có làm app cài sẵn (bật lại game bị tắt) theo từng máy & tất cả máy chưa thuê + cú pháp JS.
  7. VER="17/12r2", cb-gen >= 2026121702, sua-may-that.py & guard/check.py MUST khớp 100%.
"""

import ast
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))
sys.path.insert(0, os.path.join(ROOT, "realphone"))

import real_block as rb
import realphone as rp
import realtools as rt

PASS = 0
FAIL = 0


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {detail}" if detail else ""))


REAL_SR = "29b95621a1d1c9"
REAL_GAMES = [
    "app.realmoflegends.game",
    "com.garena.game.kgvn",
    "com.mu8xteam.lucdianoria",
    "vn.nghichthientienlo.app",
]

print("== 1. windows/realphone.py: plan_disable / hide_extra_apps / prep KHÔNG tắt app -3 ==")
launcher_pkgs = REAL_GAMES + [
    "com.shopee.vn",
    "com.facebook.katana",
    "com.sec.android.app.camera",
    "com.sec.android.app.sbrowser",
    "com.android.chrome",
    "com.android.vending",
    "vn.cloudblue.launcher",
]
all_pkgs = launcher_pkgs + [
    "com.samsung.android.bixby.agent",
    "com.wssyncmldm",
    "com.sec.android.soagent",
]
third_pkgs = REAL_GAMES + ["com.shopee.vn", "com.facebook.katana"]
plan = rp.plan_disable(launcher_pkgs, all_pkgs, already_disabled=[], third_pkgs=third_pkgs)
ck("1a. plan_disable loại trừ toàn bộ app -3 (kể cả game chủ shop cài & app trùng SAMSUNG_BLOAT)",
   all(p not in plan for p in third_pkgs)
   and "com.sec.android.app.camera" in plan
   and "com.sec.android.app.sbrowser" in plan
   and "com.samsung.android.bixby.agent" in plan
   and "com.wssyncmldm" in plan,
   plan)

# Dev.extra_visible_apps & Dev.hide_extra_apps & Dev.prep pass third_pkgs from `pm list packages -3`
disabled_cmds = []
def _fake_dev_sh(cmd, timeout=30):
    if cmd.startswith("pm disable-user"):
        disabled_cmds.append(cmd)
        return 0, "new state: disabled-user"
    if cmd == "pm list packages -3":
        return 0, "\n".join(f"package:{p}" for p in REAL_GAMES + ["vn.cloudblue.launcher"])
    if cmd == "pm list packages":
        return 0, "\n".join(f"package:{p}" for p in all_pkgs)
    if cmd == "pm list packages -d":
        return 0, ""
    if "query-activities" in cmd:
        return 0, "\n".join(f"{p}/.MainActivity" for p in launcher_pkgs)
    if "resolve-activity" in cmd:
        return 0, rp.LAUNCHER_HOME
    if "ro.build.version.sdk" in cmd:
        return 0, "31"
    return 0, ""

dev = rp.Dev(_fake_dev_sh, model="SM-G960F", log=lambda *a: None)
extra = dev.extra_visible_apps()
ck("1b. Dev.extra_visible_apps truyền third_pkgs từ pm list packages -3 → không chứa game chủ shop",
   all(g not in extra for g in REAL_GAMES) and "com.sec.android.app.camera" in extra,
   extra)

disabled_cmds.clear()
hres = dev.hide_extra_apps()
ck("1c. Dev.hide_extra_apps KHÔNG BAO GIỜ chạy pm disable-user lên app -3",
   all(g not in hres["disabled"] for g in REAL_GAMES)
   and not any(any(g in c for g in REAL_GAMES) for c in disabled_cmds)
   and "com.sec.android.app.camera" in hres["disabled"],
   (hres["disabled"], disabled_cmds))

disabled_cmds.clear()
pres = dev.prep()
ck("1d. Dev.prep bước 3 KHÔNG tắt app -3 nhưng vẫn tắt bloat hệ thống",
   all(g not in pres["disabled"] for g in REAL_GAMES)
   and not any(any(g in c for g in REAL_GAMES) for c in disabled_cmds)
   and "com.sec.android.app.camera" in pres["disabled"],
   (pres["disabled"], disabled_cmds))


print("\n== 2. Giữ game cài sẵn của shop qua các lượt thuê (merge baseline + plan_uninstall + real_keep_idle_ok) ==")
orig_base = {"user_pkgs": ["vn.cloudblue.launcher"], "home": rp.LAUNCHER_HOME, "wifi_ssid": "ShopWiFi"}
merged_base, added = rb.merge_baseline_user_pkgs(orig_base, REAL_GAMES + ["vn.cloudblue.launcher"])
ck("2a. merge_baseline_user_pkgs gộp đủ 4 game mới và giữ nguyên home/wifi_ssid",
   added == sorted(REAL_GAMES)
   and set(REAL_GAMES).issubset(set(merged_base["user_pkgs"]))
   and merged_base["home"] == rp.LAUNCHER_HOME
   and merged_base["wifi_ssid"] == "ShopWiFi",
   (added, merged_base))

now_after_rent = REAL_GAMES + ["vn.cloudblue.launcher", "com.khach.app1", "com.khach.game2"]
to_rm = rp.plan_uninstall(now_after_rent, merged_base["user_pkgs"])
ck("2b. plan_uninstall KHÔNG gỡ game đã gộp vào baseline, chỉ gỡ app khách tự cài",
   to_rm == ["com.khach.app1", "com.khach.game2"]
   and all(g not in to_rm for g in REAL_GAMES),
   to_rm)

# Test real_keep_idle_ok from real_daemon.py via AST pick
rd_src = open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8").read()
tree_rd = ast.parse(rd_src)
ns_rd = {}
for node in tree_rd.body:
    if isinstance(node, ast.FunctionDef) and node.name == "real_keep_idle_ok":
        exec(compile(ast.Module(body=[node], type_ignores=[]), "real_daemon.py", "exec"), ns_rd)
idle_ok = ns_rd["real_keep_idle_ok"]
ck("2c. real_keep_idle_ok: cho phép new/ready/maint rảnh; từ chối rented, có phone_id, đang wipe, maint chưa wipe sau khi trả",
   idle_ok({"status": "ready", "phone_id": None}, {}) is True
   and idle_ok({"status": "new", "phone_id": None}, {}) is True
   and idle_ok({"status": "maint", "phone_id": None, "ended_at": "2026-12-16"}, {"wiped_ended_at": "2026-12-16"}) is True
   and idle_ok({"status": "rented", "phone_id": "p1"}, {}) is False
   and idle_ok({"status": "ready", "phone_id": "p1"}, {}) is False
   and idle_ok({"status": "maint", "phone_id": None}, {"wipe_pending": True}) is False
   and idle_ok({"status": "maint", "phone_id": None}, {}, need_auto_wipe=True) is False
   and idle_ok({"status": "maint", "phone_id": None, "note": "⏳ Đang tự làm trắng máy…"}, {}) is False
   and idle_ok({"status": "maint", "phone_id": None, "ended_at": "2026-12-17"}, {"wiped_ended_at": "2026-12-16"}) is False
   and idle_ok({"status": "off", "phone_id": None}, {}) is False)

ck("2d. real_daemon.py có vòng gộp định kỳ ≥ 10 phút (REAL_KEEP_SYNC_S) và tự sửa 1 lần (fix_ver='17.12r2')",
   'REAL_KEEP_FIX_VER = "17.12r2"' in rd_src
   and "REAL_KEEP_SYNC_S = max(600.0" in rd_src
   and 'b.get("fix_ver") != REAL_KEEP_FIX_VER' in rd_src
   and "fix_ver=REAL_KEEP_FIX_VER" in rd_src
   and "enable_disabled=False" in rd_src)


print("\n== 3. Tự sửa 1 lần (17.12r2) trên dữ liệu thật 29b95621a1d1c9 ==")
with tempfile.TemporaryDirectory() as td:
    st_f = os.path.join(td, "real-block-state.json")
    base_f = os.path.join(td, "real-baseline.json")
    rb.save_block_state(st_f, {
        REAL_SR: {
            "com.custom.instate": {"pkg": "com.custom.instate", "cat": "custom", "action": "disable", "at": 1700000000},
        }
    })
    en_cmds = []
    def _sh_real_fix(cmd, timeout=25):
        if "pm list packages -3" in cmd:
            return 0, "\n".join(f"package:{p}" for p in REAL_GAMES + ["com.shopee.vn", "com.custom.instate"])
        if "pm list packages -d" in cmd:
            return 0, "\n".join(f"package:{p}" for p in REAL_GAMES + ["com.shopee.vn", "com.custom.instate", "com.sec.android.app.camera"])
        if "pm enable --user 0" in cmd:
            en_cmds.append(cmd)
            return 0, "Package new state: enabled"
        return 0, ""

    cfg_shop_on = rb.normalize_cfg({"on": True, "mode": "all", "cats": {"shop": True, "social": True, "gamble": True}})
    fres = rb.keep_and_reenable_apps(
        _sh_real_fix,
        serial=REAL_SR,
        baseline_obj={"user_pkgs": ["vn.cloudblue.launcher"]},
        state_path=st_f,
        cfg=cfg_shop_on,
        enable_disabled=True,
    )
    skipped_map = {x["pkg"]: x["reason"] for x in fres["skipped_blocked"]}
    ck("3a. Tự sửa bật lại ĐÚNG 4 game bị tắt (realmoflegends/kgvn/lucdianoria/nghichthientienlo), bỏ qua com.shopee.vn (nhóm chặn) & com.custom.instate (sổ chặn) & app hệ thống",
       fres["ok"] is True
       and sorted(fres["enabled"]) == sorted(REAL_GAMES)
       and skipped_map.get("com.shopee.vn") == "block_cat:shop"
       and skipped_map.get("com.custom.instate") == "block_state"
       and all("com.shopee.vn" not in c and "com.custom.instate" not in c and "camera" not in c for c in en_cmds)
       and all(any(f"pm enable --user 0 {g}" in c for c in en_cmds) for g in REAL_GAMES),
       (fres["enabled"], skipped_map, en_cmds))

    rb.update_baseline_file(base_f, REAL_SR, baseline=fres["baseline"], fix_ver=rb.REAL_KEEP_FIX_VER)
    saved_rec = rb.read_baseline_record(base_f, REAL_SR)
    ck("3b. Ghi fix_ver='17.12r2' & gộp baseline.user_pkgs vào real-baseline.json thành công",
       saved_rec.get("fix_ver") == "17.12r2"
       and set(REAL_GAMES).issubset(set((saved_rec.get("baseline") or {}).get("user_pkgs") or [])),
       saved_rec)


print("\n== 4. cpapi admin/real-keep-apps: từ chối máy đang thuê & hoạt động trên máy chưa thuê ==")
ra_src = open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8").read()
tree_ra = ast.parse(ra_src)
ns_ra = {"re": re, "real_block": rb, "REAL_BASE_F": "", "REAL_BLOCK_STATE_F": "", "real_block_cfg": lambda: rb.normalize_cfg(None)}
for node in tree_ra.body:
    if isinstance(node, ast.FunctionDef) and node.name == "real_keep_apps_one":
        exec(compile(ast.Module(body=[node], type_ignores=[]), "real_api.py", "exec"), ns_ra)
keep_one = ns_ra["real_keep_apps_one"]

with tempfile.TemporaryDirectory() as td:
    base_f = os.path.join(td, "real-baseline.json")
    st_f = os.path.join(td, "real-block-state.json")
    rb.save_block_state(st_f, {
        REAL_SR: {
            "com.custom.instate": {"pkg": "com.custom.instate", "cat": "custom", "action": "disable", "at": 1700000000},
        }
    })
    # Rented device -> must return 409 and NOT touch device
    called_rent = []
    code_rent, body_rent = keep_one(
        REAL_SR,
        is_rented_fn=lambda sr: True,
        sh_fn=lambda c, t=25: (called_rent.append(c) or (0, "")),
        baseline_path=base_f,
        state_path=st_f,
        cfg=rb.normalize_cfg(None),
    )
    ck("4a. real-keep-apps TỪ CHỐI máy đang thuê (HTTP 409, không chạy lệnh ADB)",
       code_rent == 409 and body_rent.get("ok") is False and "thuê" in str(body_rent.get("error") or "").lower()
       and called_rent == [],
       (code_rent, body_rent, called_rent))

    # Free device -> succeeds, enables 4 games, skips shopee, writes baseline + fix_ver
    code_ok, body_ok = keep_one(
        REAL_SR,
        is_rented_fn=lambda sr: False,
        sh_fn=_sh_real_fix,
        baseline_path=base_f,
        state_path=st_f,
        cfg=rb.normalize_cfg(None),
    )
    rec_api = rb.read_baseline_record(base_f, REAL_SR)
    ck("4b. real-keep-apps trên máy chưa thuê trả 200, danh sách đã giữ / đã bật lại, lưu baseline + fix_ver",
       code_ok == 200 and body_ok.get("ok") is True
       and sorted(body_ok.get("enabled") or []) == sorted(REAL_GAMES)
       and set(REAL_GAMES).issubset(set(body_ok.get("kept") or []))
       and rec_api.get("fix_ver") == "17.12r2",
       (code_ok, body_ok, rec_api))

ck("4c. real_api.py có route POST admin/real-keep-apps hỗ trợ {serial} và {all:true}, bỏ qua máy đang thuê",
   'if act == "real-keep-apps" and self.command == "POST":' in ra_src
   and 'if b.get("all"):' in ra_src
   and "skipped_rented" in ra_src)


print("\n== 5. windows/realtools.py real_probe_run: chẩn đoán enabled=3, suspended, không có màn hình khởi động ==")
def _make_probe_sh(launch_resp, dump_pkg_resp):
    def _sh(cmd, timeout=25):
        if cmd.startswith("pm path "):
            return "package:/data/app/app.realmoflegends.game/base.apk\n"
        if "monkey -p" in cmd:
            return launch_resp
        if cmd.startswith("dumpsys package "):
            return dump_pkg_resp
        if cmd.startswith("pidof "):
            return ""
        if "dumpsys activity activities" in cmd:
            return "mResumedActivity: ActivityRecord{abc u0 vn.cloudblue.launcher/.Home t1}"
        if "dumpsys activity exit-info" in cmd:
            return ""
        if "logcat -d" in cmd:
            return ""
        return ""
    return _sh

dump_disabled3 = (
    "Packages:\n"
    "  Package [app.realmoflegends.game] (abc123):\n"
    "    User 0: ceDataInode=100 installed=true hidden=false suspended=false stopped=true enabled=3 instant=false\n"
    "      lastDisabledCaller: shell\n"
)
pr_dis = rt.real_probe_run(
    _make_probe_sh("** No activities found to run, monkey aborted.\n__CB_MONKEY_RC=252\n", dump_disabled3),
    lambda a, t=20: b"",
    "app.realmoflegends.game",
    secs=3,
    sleep_fn=lambda s: None,
)
ck("5a. real_probe_run trả why='app đang bị tắt (enabled=3)', enabled_state=3, last_disabled_caller='shell', exit_code=-4",
   pr_dis["ok"] is True
   and pr_dis["alive"] is False
   and pr_dis["why"] == "app đang bị tắt (enabled=3)"
   and pr_dis["enabled_state"] == 3
   and pr_dis["last_disabled_caller"] == "shell"
   and pr_dis["exit_code"] == -4,
   pr_dis)

dump_susp = (
    "  Package [com.shopee.vn] (def456):\n"
    "    User 0: ceDataInode=101 installed=true hidden=false suspended=true stopped=true enabled=0 instant=false\n"
)
pr_susp = rt.real_probe_run(
    _make_probe_sh((-4, "** No activities found to run, monkey aborted."), dump_susp),
    lambda a, t=20: b"",
    "com.shopee.vn",
    secs=3,
    sleep_fn=lambda s: None,
)
ck("5b. real_probe_run trả why='app đang bị tạm khoá (suspended)', enabled_state=0, suspended=True",
   pr_susp["ok"] is True
   and pr_susp["why"] == "app đang bị tạm khoá (suspended)"
   and pr_susp["enabled_state"] == 0
   and pr_susp["suspended"] is True,
   pr_susp)

dump_no_act = (
    "  Package [com.service.only] (ghi789):\n"
    "    User 0: ceDataInode=102 installed=true hidden=false suspended=false stopped=false enabled=0 instant=false\n"
)
pr_noa = rt.real_probe_run(
    _make_probe_sh("** No activities found to run, monkey aborted.\n", dump_no_act),
    lambda a, t=20: b"",
    "com.service.only",
    secs=3,
    sleep_fn=lambda s: None,
)
ck("5c. real_probe_run trả why='không có màn hình khởi động' khi enabled=0 & suspended=false",
   pr_noa["ok"] is True
   and pr_noa["why"] == "không có màn hình khởi động"
   and pr_noa["enabled_state"] == 0
   and pr_noa["suspended"] is False,
   pr_noa)


print("\n== 6. Web admin blueroblox-site/index.html ==")
idx_src = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
ck("6a. index.html tab Máy thật có nút 📌 Giữ app hiện có làm app cài sẵn (bật lại game bị tắt) cho từng máy & tất cả máy chưa thuê, gọi admin/real-keep-apps",
   "📌 Giữ app hiện có làm app cài sẵn (bật lại game bị tắt)" in idx_src
   and 'data-rlkeepapps="1"' in idx_src
   and 'id="rl-keep-all"' in idx_src
   and '"admin/real-keep-apps"' in idx_src
   and "r && r.why" in idx_src)

try:
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>", idx_src, re.I)
    js_errs = []
    for i, js in enumerate(scripts):
        if not js.strip():
            continue
        tf = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8")
        tf.write(js)
        tf.close()
        try:
            r_nd = subprocess.run(["node", "--check", tf.name], capture_output=True, text=True, timeout=20)
            if r_nd.returncode != 0:
                js_errs.append(f"block#{i}: {r_nd.stderr[:200]}")
        finally:
            os.unlink(tf.name)
    ck("6b. Cú pháp JS của blueroblox-site/index.html hợp lệ (node --check)", not js_errs, js_errs)
except FileNotFoundError:
    print("  (bỏ qua node --check vì máy không cài node)")


print("\n== 7. VER='17/12r2', cb-gen >= 2026121702, sua-may-that.py & guard/check.py ==")
spec = importlib.util.spec_from_file_location("sua_mt_1712r2", os.path.join(ROOT, "realphone", "sua-may-that.py"))
sm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sm)
ck("7a. realphone/sua-may-that.py VER == '17/12r2'", sm.VER in ("17/12r2", "17/12r3", "17/12r4", "17/12r5", "17/12r6", "17/12r7", "17/12r9", "17/12r11", "17/12r12", "17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), sm.VER)

for rel in (
    "windows/realphone.py",
    "windows/realtools.py",
    "realphone/real_block.py",
    "realphone/real_daemon.py",
    "realphone/real_api.py",
    "realphone/sua-may-that.py",
):
    g = sm.gen_of(open(os.path.join(ROOT, rel), "rb").read())
    ck(f"7b. {rel} cb-gen >= 2026121702 (got {g})", g >= 2026121702)

miss = []
for gp, local, mark, _svc in sm.FILES:
    data = open(os.path.join(ROOT, gp), "rb").read()
    if mark.encode("utf-8") not in data:
        miss.append(f"mark:{gp}:{mark}")
    for m in sm.MUST.get(local, ()):
        if m.encode("utf-8") not in data:
            miss.append(f"must:{local}:{m}")
ck("7c. Mọi mark & MUST trong realphone/sua-may-that.py khớp 100%", not miss, miss)

spec_g = importlib.util.spec_from_file_location("guard_1712r2", os.path.join(ROOT, ".github", "guard", "check.py"))
grd = importlib.util.module_from_spec(spec_g)
spec_g.loader.exec_module(grd)
lack_bad = {p: grd.lack_of(p, open(os.path.join(ROOT, p), "rb").read()) for p in grd.MUST}
lack_bad = {p: v for p, v in lack_bad.items() if v}
ck("7d. .github/guard/check.py MUST khớp 100% toàn bộ file", not lack_bad, lack_bad)

print(f"\nTổng kết 17/12r2 (#210 giữ game máy thật): {PASS}/{PASS + FAIL} đạt" + ("" if FAIL == 0 else f" ({FAIL} LỖI)"))
sys.exit(0 if FAIL == 0 else 1)
