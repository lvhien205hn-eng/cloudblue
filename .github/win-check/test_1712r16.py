# -*- coding: utf-8 -*-
"""17/12r16 — #245/#247/#253/#256/#258 Tự làm mới CH Play sau khi admin tick Đã đăng ký mã GSF:
  T1. real_gfix_stage: chưa tới +2 phút -> 0; +3 phút -> 1; vừa chạy lượt 1 cách 5 phút -> 0;
      +65 phút -> 2; trễ 7 giờ khi n=0 -> chạy 1 lần rồi n nhảy 3; gsf đổi / reg_at đổi -> làm lại từ 1.
  T2. real_merge_info_gfix: giữ khoá khác, nhận chuỗi JSON và dict, trả chuỗi JSON.
  T3. _real_gfix_run với real_adb giả: lệnh đúng chuỗi; KHÔNG có reboot / pm clear GMS / pm clear GSF;
      rented + CH Play đang mở -> bỏ qua, không tăng n; rented + app khác -> chạy và cập nhật n.
  T4. _real_gsfreg_map: đệm 300s, lỗi mạng trả map cũ / {} không ném lỗi.
  T5. Máy đang thuê không sinh real_job mới (chỉ chạy trong rblock, giữ kiểm 15/12a 5c);
      máy rảnh tới lượt sinh job 'rgfix'.
  T6. real_gsf_clean_one(force=True) bỏ chặn thuê (200), mặc định vẫn 409.
  T7. sua-may-that.py VER == "17/12r16", cb-gen >= 2026121730, mọi FILES mark & MUST khớp 100%.
  T8. (Claude nghiệm thu) Ghi info định kỳ (2 phút) dựng info từ đầu → PHẢI giữ khoá gfix; _real_gfix_due_for
      ưu tiên tiến độ trong bộ nhớ + cách ≥ 600 s → info bị ghi đè mất gfix vẫn KHÔNG làm mới lặp lại.
"""
import ast
import datetime
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
from unittest import mock

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DAEMON_P = os.path.join(ROOT, "realphone", "real_daemon.py")
API_P = os.path.join(ROOT, "realphone", "real_api.py")
SUA_P = os.path.join(ROOT, "realphone", "sua-may-that.py")

DAEMON_SRC = open(DAEMON_P, encoding="utf-8").read()
API_SRC = open(API_P, encoding="utf-8").read()
SUA_SRC = open(SUA_P, encoding="utf-8").read()

EXPECT_CMD = "pm clear com.android.vending; am force-stop com.google.android.gms; am force-stop com.google.android.gsf"


def _gen_of(src):
    m = re.search(r"cb-gen:\s*(\d{8,12})", src)
    return int(m.group(1)) if m else 0


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_daemon_fns(*names):
    ns = {
        "re": re,
        "os": os,
        "json": json,
        "time": time,
        "datetime": datetime,
        "urllib": __import__("urllib.parse"),
        "_rl": {},
        "now": lambda: datetime.datetime(2026, 12, 17, 15, 0, 0, tzinfo=datetime.timezone.utc),
    }
    tree = ast.parse(DAEMON_SRC, DAEMON_P)
    wanted = set(names)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id in ("REAL_GFIX_STAGES_S", "REAL_GSFREG_POLL_S", "REAL_GFIX_MIN_GAP_S"):
                    exec(compile(ast.Module(body=[node], type_ignores=[]), DAEMON_P, "exec"), ns)
        elif isinstance(node, ast.FunctionDef) and node.name in wanted:
            exec(compile(ast.Module(body=[node], type_ignores=[]), DAEMON_P, "exec"), ns)
    missing = [n for n in names if n not in ns]
    assert not missing, f"real_daemon.py thiếu: {missing}"
    return ns


def _load_api_fn(name):
    ns = {
        "re": re,
        "json": json,
        "time": time,
        "_real_is_rented": lambda s: False,
        "_real_dev_by_serial": lambda s: None,
        "_real_parse_info": lambda s: json.loads(s) if isinstance(s, str) and s.strip() else (s if isinstance(s, dict) else {}),
        "_rinfo_set": lambda s, v: None,
        "sb_patch": lambda *a, **k: None,
    }
    tree = ast.parse(API_SRC, API_P)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            exec(compile(ast.Module(body=[node], type_ignores=[]), API_P, "exec"), ns)
            return ns[name]
    raise AssertionError(f"real_api.py thiếu hàm {name}")


# ---------------------------------------------------------------- T1
def test_t1_real_gfix_stage_schedule_and_reset():
    ns = _load_daemon_fns("real_gfix_stage")
    stage = ns["real_gfix_stage"]
    assert ns["REAL_GFIX_STAGES_S"] == (120, 3600, 21600)
    assert ns["REAL_GSFREG_POLL_S"] == 300

    reg_dt = datetime.datetime(2026, 12, 17, 10, 0, 0, tzinfo=datetime.timezone.utc)
    reg_iso = "2026-12-17T10:00:00Z"
    t0 = reg_dt.timestamp()
    gsf = "3829104756182930471"

    # Chưa tới +2 phút -> 0
    assert stage({"gsf": gsf}, reg_iso, t0 + 90) == 0
    # +3 phút -> 1
    assert stage({"gsf": gsf}, reg_iso, t0 + 180) == 1

    # Vừa chạy lượt 1 cách 5 phút (cả khi chưa tới +1h lẫn khi đã qua +1h nhưng chưa đủ 600s kể từ gfix.at) -> 0
    at1_early = (reg_dt + datetime.timedelta(minutes=3)).isoformat()
    inf_n1_early = {"gsf": gsf, "gfix": {"gsf": gsf, "reg_at": reg_iso, "n": 1, "at": at1_early}}
    assert stage(inf_n1_early, reg_iso, t0 + 8 * 60) == 0

    at1_late = (reg_dt + datetime.timedelta(minutes=58)).isoformat()
    inf_n1_late = {"gsf": gsf, "gfix": {"gsf": gsf, "reg_at": reg_iso, "n": 1, "at": at1_late}}
    assert stage(inf_n1_late, reg_iso, t0 + 63 * 60) == 0

    # +65 phút (lượt 1 chạy lúc +3 phút, đã qua > 600s) -> 2
    assert stage(inf_n1_early, reg_iso, t0 + 65 * 60) == 2

    # Trễ 7 giờ khi n=0 -> trả 3 (chạy 1 lần rồi n nhảy 3, lần sau trả 0)
    assert stage({"gsf": gsf}, reg_iso, t0 + 7 * 3600) == 3
    at3 = (reg_dt + datetime.timedelta(hours=7)).isoformat()
    assert stage({"gsf": gsf, "gfix": {"gsf": gsf, "reg_at": reg_iso, "n": 3, "at": at3}}, reg_iso, t0 + 10 * 3600) == 0

    # GSF đổi -> làm lại từ 1
    inf_gsf_changed = {"gsf": "4918273645019283746", "gfix": {"gsf": gsf, "reg_at": reg_iso, "n": 3, "at": at1_early}}
    assert stage(inf_gsf_changed, reg_iso, t0 + 180) == 1

    # reg_at đổi (admin bỏ tick rồi tick lại) -> làm lại từ 1
    reg2_dt = datetime.datetime(2026, 12, 17, 12, 0, 0, tzinfo=datetime.timezone.utc)
    reg2_iso = "2026-12-17T12:00:00Z"
    inf_reg_changed = {"gsf": gsf, "gfix": {"gsf": gsf, "reg_at": reg_iso, "n": 3, "at": at1_early}}
    assert stage(inf_reg_changed, reg2_iso, reg2_dt.timestamp() + 180) == 1

    # Nhận cả chuỗi JSON
    assert stage(json.dumps({"gsf": gsf}), reg_iso, t0 + 180) == 1


# ---------------------------------------------------------------- T2
def test_t2_real_merge_info_gfix():
    ns = _load_daemon_fns("real_merge_info_gfix")
    merge = ns["real_merge_info_gfix"]

    old_s = json.dumps({"box": "Box 1", "slot": 4, "gsf": "1234567890", "cert": {"ok": True}})
    out_s = merge(old_s, "1234567890", "2026-12-17T10:00:00Z", 2, "2026-12-17T11:05:00Z")
    assert isinstance(out_s, str)
    obj = json.loads(out_s)
    assert obj["box"] == "Box 1" and obj["slot"] == 4 and obj["gsf"] == "1234567890" and obj["cert"] == {"ok": True}
    assert obj["gfix"] == {"gsf": "1234567890", "reg_at": "2026-12-17T10:00:00Z", "n": 2, "at": "2026-12-17T11:05:00Z"}

    # Nhận dict cũng giữ nguyên khoá khác
    out_d = json.loads(merge({"model": "SM-G973F", "gsf": "9876543210"}, "9876543210", "2026-12-17T10:00:00Z", 1, "2026-12-17T10:03:00Z"))
    assert out_d["model"] == "SM-G973F" and out_d["gfix"]["n"] == 1


# ---------------------------------------------------------------- T3
def test_t3_real_gfix_run_commands_and_rented_skip():
    ns = _load_daemon_fns("real_merge_info_gfix", "_real_gfix_run")
    run_fn = ns["_real_gfix_run"]

    # Case 1: Máy rảnh -> chạy đúng 1 lệnh, KHÔNG reboot / pm clear GMS / pm clear GSF
    adb_cmds = []
    saved = []
    ns["real_adb"] = lambda sr, *args, timeout=20: (adb_cmds.append((sr, args, timeout)), (0, "Success", ""))[1]
    ns["sb"] = lambda m, path: [{"info": json.dumps({"box": "Box 1", "gsf": "3829104756182930471"})}]
    ns["_real_set"] = lambda did, body: saved.append((did, body))

    dev = {"id": "dev-r1", "label": "S10 #1", "info": json.dumps({"gsf": "3829104756182930471"})}
    ok = run_fn(dev, "SR_IDLE_1", 1, "2026-12-17T10:00:00Z", rented=False)
    assert ok is True
    assert len(adb_cmds) == 1
    assert adb_cmds[0][1] == ("shell", EXPECT_CMD)
    assert adb_cmds[0][2] == 40
    all_cmd_text = " ".join(str(x[1]) for x in adb_cmds)
    assert "reboot" not in all_cmd_text
    assert "pm clear com.google.android.gms" not in all_cmd_text
    assert "pm clear com.google.android.gsf" not in all_cmd_text
    assert len(saved) == 1 and saved[0][0] == "dev-r1"
    merged_obj = json.loads(saved[0][1]["info"])
    assert merged_obj["box"] == "Box 1"
    assert merged_obj["gfix"]["n"] == 1 and merged_obj["gfix"]["gsf"] == "3829104756182930471"

    # Case 2: Máy đang thuê + khách đang mở CH Play -> BỎ QUA, không chạy pm clear, không tăng n
    adb_cmds2 = []
    saved2 = []

    def fake_adb_vending(sr, *args, timeout=20):
        adb_cmds2.append((sr, args, timeout))
        if len(args) >= 2 and "dumpsys window" in args[1]:
            return (0, "  mCurrentFocus=Window{abc u0 com.android.vending/com.android.vending.AssetBrowserActivity}\n", "")
        return (0, "Success", "")

    ns["real_adb"] = fake_adb_vending
    ns["_real_set"] = lambda did, body: saved2.append((did, body))
    dev_r = {"id": "dev-r2", "label": "S10 #2", "info": json.dumps({"gsf": "3829104756182930471"})}
    ok2 = run_fn(dev_r, "SR_RENT_2", 1, "2026-12-17T10:00:00Z", rented=True)
    assert ok2 is False
    assert len(adb_cmds2) == 1 and "dumpsys window" in adb_cmds2[0][1][1]
    assert not any("pm clear" in str(x[1]) for x in adb_cmds2)
    assert saved2 == []
    assert "gfix" not in json.loads(dev_r["info"])

    # Case 3: Máy đang thuê + khách mở game khác -> chạy đúng lệnh và tăng n
    adb_cmds3 = []
    saved3 = []

    def fake_adb_game(sr, *args, timeout=20):
        adb_cmds3.append((sr, args, timeout))
        if len(args) >= 2 and "dumpsys window" in args[1]:
            return (0, "  mCurrentFocus=Window{abc u0 com.example.game/com.example.game.Main}\n", "")
        return (0, "Success", "")

    ns["real_adb"] = fake_adb_game
    ns["_real_set"] = lambda did, body: saved3.append((did, body))
    ok3 = run_fn(dev_r, "SR_RENT_2", 2, "2026-12-17T10:00:00Z", rented=True)
    assert ok3 is True
    assert len(adb_cmds3) == 2
    assert adb_cmds3[1][1] == ("shell", EXPECT_CMD)
    assert len(saved3) == 1 and json.loads(saved3[0][1]["info"])["gfix"]["n"] == 2


# ---------------------------------------------------------------- T4
def test_t4_real_gsfreg_map_cache_and_error():
    ns = _load_daemon_fns("_real_gsfreg_map")
    get_map = ns["_real_gsfreg_map"]
    calls = []

    def sb_ok(m, path):
        calls.append((m, path))
        return [{"gsf": "111222333444", "reg": True, "at": "2026-12-17T10:00:00Z"}]

    ns["sb"] = sb_ok
    m1 = get_map(now_ts=1000.0)
    assert m1 == {"111222333444": "2026-12-17T10:00:00Z"}
    assert len(calls) == 1
    assert calls[0] == ("GET", "real_gsf_reg?select=gsf,reg,at&reg=eq.true")

    # Trong vòng 300s -> dùng cache, không gọi sb
    m2 = get_map(now_ts=1200.0)
    assert m2 == m1 and len(calls) == 1

    # Quá 300s nhưng mạng lỗi -> trả map cũ, không ném lỗi
    ns["sb"] = lambda m, path: (_ for _ in ()).throw(RuntimeError("network down"))
    m3 = get_map(now_ts=1400.0)
    assert m3 == m1


# ---------------------------------------------------------------- T5
def test_t5_rented_no_new_job_idle_queues_rgfix():
    with tempfile.TemporaryDirectory(prefix="cb_cpd_1712r16_") as td:
        os.makedirs(os.path.join(td, "redroid"), exist_ok=True)
        os.makedirs(os.path.join(td, "logs"), exist_ok=True)
        with open(os.path.join(td, "cloudphone.conf"), "w", encoding="utf-8") as fh:
            fh.write(
                "SUPABASE_URL=https://x.supabase.co\n"
                "SUPABASE_SERVICE_KEY=sb_secret_" + "c" * 35 + "\n"
                "PUBLIC_BASE=https://phone99.cloudblue.vn\n"
                "NODE_ID=win99\nEMU=none\nREAL=1\nREAL_AUTO=1\nREAL_GUARD=0\nREAL_VSYNC=0\nREAL_ADBWD=0\nREAL_WEB=0\nAUTO_ROOT=0\n"
            )
        sp = importlib.util.spec_from_file_location("cpd_1712r16", DAEMON_P)
        cpd = importlib.util.module_from_spec(sp)
        orig_eu = os.path.expanduser

        def _fake_eu(p):
            s = os.fspath(p)
            if s == "~":
                return td
            if s.startswith("~/") or s.startswith("~\\"):
                return os.path.join(td, s[2:])
            return orig_eu(p)

        with mock.patch.object(os.path, "expanduser", side_effect=_fake_eu), \
             mock.patch.object(subprocess, "run", side_effect=AssertionError("no subprocess")), \
             mock.patch.object(subprocess, "Popen", side_effect=AssertionError("no Popen")):
            sp.loader.exec_module(cpd)

        now_t = time.time()
        reg_iso = datetime.datetime.fromtimestamp(now_t - 300, tz=datetime.timezone.utc).isoformat()
        gsf_code = "3829104756182930471"
        inf_s = json.dumps({"gsf": gsf_code, "gsf_at": reg_iso})

        # 5a. Máy đang thuê (đã áp stab_ver, trong cửa sổ yên 200s) dù đã quá hạn gfix -> 0 job ADB mới!
        _sv = getattr(cpd.realphone, "REAL_GAME_STAB_VER", "15.12a") if cpd.realphone else "15.12a"
        jobs_rent = []
        cpd._rl["mute_t"]["SR_R"] = now_t - 200
        cpd._rl["home_t"]["SR_R"] = now_t - 200
        cpd._rl.setdefault("chk_t", {})["SR_R"] = now_t - 200
        cpd._rl.setdefault("blk_t", {})["SR_R"] = now_t - 200
        cpd._rl.setdefault("cert_t", {})["SR_R"] = now_t - 200
        cpd._rl["gsfreg"] = {"t": now_t, "map": {gsf_code: reg_iso}}
        seen_r = {"SR_R": {"state": "device", "model": "SM-G973F", "via": "usb"}}
        devs_r = {"1": {"id": "1", "serial": "SR_R", "status": "rented", "phone_id": "p1", "info": inf_s}}
        with mock.patch.object(cpd, "_rbase_get", return_value={"baseline": {"model": "SM-G973F"}, "stab_ver": _sv}), \
             mock.patch.object(cpd, "_site_data", return_value={}), \
             mock.patch.object(cpd, "_real_ext_busy", return_value=False), \
             mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: jobs_rent.append((sr, what)) or True):
            cpd.real_auto_tick(seen_r, devs_r)
        assert jobs_rent == [], f"Máy đang thuê không được tạo job ADB mới: {jobs_rent}"

        # 5b. Khi tới nhịp rblock (≥ 900s), máy đang thuê chỉ chạy job rblock và bên trong gọi _real_gfix_run(..., rented=True)
        jobs_rblk = []
        gfix_calls = []
        cpd._rl["blk_t"]["SR_R"] = now_t - 1000
        with mock.patch.object(cpd, "_rbase_get", return_value={"baseline": {"model": "SM-G973F"}, "stab_ver": _sv}), \
             mock.patch.object(cpd, "_site_data", return_value={}), \
             mock.patch.object(cpd, "_real_ext_busy", return_value=False), \
             mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: jobs_rblk.append((sr, what, fn)) or True):
            cpd.real_auto_tick(seen_r, devs_r)
        assert len(jobs_rblk) == 1 and jobs_rblk[0][:2] == ("SR_R", "rblock"), f"Phải chạy rblock: {[(x[0], x[1]) for x in jobs_rblk]}"
        with mock.patch.object(cpd, "real_block_cfg", return_value={"on": False}), \
             mock.patch.object(cpd.real_block, "scan_and_remove", return_value={}), \
             mock.patch.object(cpd.real_block, "applies_to_device", return_value=False), \
             mock.patch.object(cpd, "_real_run_sec", return_value=None), \
             mock.patch.object(cpd, "_real_gsf_due", return_value=False), \
             mock.patch.object(cpd, "_real_gfix_run", side_effect=lambda d, sr, st, ra, rented=False: gfix_calls.append((sr, st, ra, rented)) or True):
            jobs_rblk[0][2]()
        assert gfix_calls == [("SR_R", 1, reg_iso, True)], f"rblock phải gọi _real_gfix_run(..., rented=True): {gfix_calls}"

        # 5c. Máy rảnh (đã ngủ, đã đọc GSF gần đây, đã quét sec/chk/keep gần đây) -> lên lịch job 'rgfix'
        jobs_idle = []
        cpd._rl["slept"].add("SR_I")
        cpd._rl.setdefault("sec_t", {})["SR_I"] = now_t - 10
        cpd._rl.setdefault("gsf_t", {})["SR_I"] = now_t - 10
        cpd._rl.setdefault("cert_t", {})["SR_I"] = now_t - 10
        cpd._rl.setdefault("chk_t", {})["SR_I"] = now_t - 10
        cpd._rl.setdefault("keep_t", {})["SR_I"] = now_t - 10
        cpd._rl["mute_t"]["SR_I"] = now_t - 10
        cpd._rl["home_t"]["SR_I"] = now_t - 10
        seen_i = {"SR_I": {"state": "device", "model": "SM-G973F", "via": "usb"}}
        devs_i = {"2": {"id": "2", "serial": "SR_I", "status": "ready", "phone_id": None, "info": inf_s}}
        with mock.patch.object(cpd, "_rbase_get", return_value={"baseline": {"model": "SM-G973F"}, "wipe_ver": "15.12f", "fix_ver": cpd.REAL_KEEP_FIX_VER}), \
             mock.patch.object(cpd, "_site_data", return_value={}), \
             mock.patch.object(cpd, "_real_ext_busy", return_value=False), \
             mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: jobs_idle.append((sr, what)) or True):
            cpd.real_auto_tick(seen_i, devs_i)
        assert jobs_idle == [("SR_I", "rgfix")], f"Máy rảnh tới lượt phải tạo job rgfix, got {jobs_idle}"


# ---------------------------------------------------------------- T6
def test_t6_real_gsf_clean_one_force():
    clean_one = _load_api_fn("real_gsf_clean_one")
    cmds = []

    def fake_sh(c, t=30):
        cmds.append(c)
        if "vn.cloudblue.gsfid.GET" in c:
            return 'Broadcast completed: result=1, data="3829104756182930471"\n'
        return "Success"

    # Mặc định (force=False): máy đang thuê bị chặn 409
    st409, p409 = clean_one("SR_RENT_1", is_rented_fn=lambda s: True, sh_fn=fake_sh)
    assert st409 == 409 and p409["ok"] is False
    assert cmds == []

    # force=True: bỏ kiểm chk_rent -> 200
    st200, p200 = clean_one("SR_RENT_1", is_rented_fn=lambda s: True, sh_fn=fake_sh, force=True)
    assert st200 == 200 and p200["ok"] is True and p200["gsf"] == "3829104756182930471"
    assert cmds[0] == EXPECT_CMD
    assert 'real_gsf_clean_one(sr, force=bool(b.get("force")))' in API_SRC


# ---------------------------------------------------------------- T7
def test_t7_sua_ver_cbgen_and_must():
    assert _gen_of(DAEMON_SRC) >= 2026121730, f"real_daemon.py cb-gen phải >= 2026121730, got {_gen_of(DAEMON_SRC)}"
    assert _gen_of(API_SRC) >= 2026121730, f"real_api.py cb-gen phải >= 2026121730, got {_gen_of(API_SRC)}"
    assert _gen_of(SUA_SRC) >= 2026121730, f"sua-may-that.py cb-gen phải >= 2026121730, got {_gen_of(SUA_SRC)}"

    sua = _load_mod("sua_may_that_r16", SUA_P)
    assert sua.VER in ("17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), f"sua-may-that.py VER sai: {sua.VER!r}"
    assert "def real_gfix_stage(" in sua.MUST.get("cloudphoned.py", ())
    assert "def _real_gfix_run(" in sua.MUST.get("cloudphoned.py", ())
    assert 'force=bool(b.get("force"))' in sua.MUST.get("cpapi.py", ())

    miss = []
    for gp, local, mark, _svc in sua.FILES:
        data = open(os.path.join(ROOT, gp), "rb").read()
        if mark.encode("utf-8") not in data:
            miss.append(f"mark:{local}")
        for m in sua.MUST.get(local, ()):
            if m.encode("utf-8") not in data:
                miss.append(f"must:{local}:{m}")
    assert not miss, f"FILES mark / MUST không khớp: {miss}"


# ---------------------------------------------------------------- T8
def test_t8_gfix_progress_survives_info_rewrite():
    # 1) phần ghi info định kỳ (dựng info từ đầu) phải mang theo gfix
    assert 'info["gfix"] = dict(_gfix_m)' in DAEMON_SRC, "ghi info định kỳ không giữ gfix trong bộ nhớ"
    assert 'info["gfix"] = dict(_prev_info_obj["gfix"])' in DAEMON_SRC, "ghi info định kỳ không giữ gfix cũ"
    # 2) _real_gfix_due_for: info mất gfix vẫn không chạy lại lượt đã làm
    ns = _load_daemon_fns("_real_gsfreg_map", "real_gfix_stage", "_real_gfix_due_for")
    reg_at = "2026-12-17T15:00:00+00:00"
    reg_ts = datetime.datetime.fromisoformat(reg_at).timestamp()
    ns["sb"] = lambda method, path, *a, **k: [{"gsf": "1234567890123456789", "reg": True, "at": reg_at}]
    d = {"id": "x", "info": json.dumps({"gsf": "1234567890123456789", "box": "B1"})}
    st, ra = ns["_real_gfix_due_for"](d, "SR1", reg_ts + 180)
    assert (st, ra) == (1, reg_at), (st, ra)
    # giả lập đã chạy lượt 1 lúc +3 phút (bộ nhớ), info trên DB bị ghi đè KHÔNG còn gfix
    ns["_rl"]["gfix_mem"] = {"SR1": {"gsf": "1234567890123456789", "reg_at": reg_at, "n": 1, "at": "2026-12-17T15:03:00+00:00"}}
    ns["_rl"]["gfix_t"] = {"SR1": reg_ts + 180}
    assert ns["_real_gfix_due_for"](d, "SR1", reg_ts + 300)[0] == 0, "chạy lại trong 600 s"
    assert ns["_real_gfix_due_for"](d, "SR1", reg_ts + 1500)[0] == 0, "info mất gfix → chạy lại lượt 1"
    assert ns["_real_gfix_due_for"](d, "SR1", reg_ts + 3900)[0] == 2
    # mã chưa tick → không chạy
    d2 = {"id": "y", "info": json.dumps({"gsf": "1111111111111111111"})}
    assert ns["_real_gfix_due_for"](d2, "SR2", reg_ts + 3900) == (0, "")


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
            print(f"  ✗ {fn.__name__} :: {e!r}")
    print(f"\nTổng kết 17/12r16: {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)
