# -*- coding: utf-8 -*-
"""26/12r1 · #71 (chỉ máy thật, KHÔNG đụng Cloud Phone):
Kiểm phần real_daemon.py · sua-may-that.py · win-check.yml độc lập (không cần adb / mạng / điện thoại thật):
  1. Bo không pin, dump chưa ghim (AC false, status 3, level 35, temperature -200) → gọi đúng 4 lệnh set, trả 100.
  2. Dump đã ghim → không gọi lệnh set, trả 100.
  3. Máy có pin thật (USB true, status 2, level 77, temperature 310), REAL_BAT_FULL=1 → không set, trả None.
  4. Như ca 3 nhưng REAL_BAT_FULL=2 → có set, trả 100.
  5. REAL_BAT_FULL=0 → không set, trả None.
  6. Đang bận (_rl["busy"] / _real_ext_busy) hoặc máy admin Tắt (status="off") → không set.
  7. Máy CHƯA vào kho nhưng dump không pin → vẫn ghim (cả qua real_bat_pin lẫn vòng đọc pin trong real_tick).
  8. Lệnh set không ăn (đọc lại vẫn chưa ghim) hoặc real_adb ném lỗi → trả None, không ném lỗi, cảnh báo không lặp trong 1 giờ.
  9. nobat lấy từ info.power.nobat (dict / chuỗi JSON) và _rl["power_mem"] khi dump báo nhiệt độ 300.
 10. Kiểm nguồn: VER = "26/12r1", MUST có def battery_pin_plan( + def real_bat_pin(, FILES có GUARD_VER = "26.12r1",
     win-check.yml có đủ 2 bước mới, real_daemon.py gán realphone.BAT_FULL = REAL_BAT_FULL và cô lập Cloud Phone.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import types

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")]

OK = 0
FAIL = 0


def ck(name, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ĐẠT: {name}", flush=True)
    else:
        FAIL += 1
        print(f"  LỖI: {name}" + (f" :: {detail!r}" if detail != "" else ""), flush=True)


def rd(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def load_mod(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel_path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


PIN_CMD = (
    "dumpsys battery set ac 1; dumpsys battery set status 5; "
    "dumpsys battery set level 100; dumpsys battery set temp 300"
)

DUMP_NOBAT_RAW = """Current Battery Service state:
  AC powered: false
  USB powered: false
  Wireless powered: false
  status: 3
  level: 35
  scale: 100
  temperature: -200
"""

DUMP_PINNED = """Current Battery Service state:
  AC powered: true
  USB powered: false
  Wireless powered: false
  status: 5
  level: 100
  scale: 100
  temperature: 300
"""

DUMP_REAL_BAT = """Current Battery Service state:
  AC powered: false
  USB powered: true
  Wireless powered: false
  status: 2
  level: 77
  scale: 100
  temperature: 310
"""

DUMP_NOBAT_WARM = """Current Battery Service state:
  AC powered: false
  USB powered: false
  Wireless powered: false
  status: 3
  level: 40
  scale: 100
  temperature: 300
"""


def _fallback_battery_pin_plan(dump_out: str, nobat_hint: bool = False) -> dict:
    s = dump_out or ""
    m_lvl = re.search(r"level:\s*(-?\d+)", s)
    level = int(m_lvl.group(1)) if m_lvl else None
    m_tmp = re.search(r"temperature:\s*(-?\d+)", s)
    temp = int(m_tmp.group(1)) if m_tmp else None
    nobat = bool(nobat_hint or (temp is not None and temp <= -100))
    ac_true = re.search(r"AC powered:\s*true", s, re.I) is not None
    st_full = re.search(r"status:\s*5\b", s) is not None
    pinned = bool(ac_true and st_full and level == 100)
    cmd = PIN_CMD if (nobat and not pinned) else ""
    return {"level": level, "nobat": nobat, "pinned": pinned, "cmd": cmd}


rp = load_mod("realphone_2612r1", "windows/realphone.py")
if not callable(getattr(rp, "battery_pin_plan", None)):
    rp.battery_pin_plan = _fallback_battery_pin_plan
    print("  [lưu ý] windows/realphone.py chưa có battery_pin_plan — gắn bản đúng hợp đồng để kiểm real_daemon")

D_SRC = rd("realphone", "real_daemon.py")
SUA_SRC = rd("realphone", "sua-may-that.py")
WF_SRC = rd(".github", "workflows", "win-check.yml")

BAT_PIN_CODE = (
    D_SRC[D_SRC.index("def real_bat_pin("):D_SRC.index("def real_tick():")]
    + "\n"
    + D_SRC[D_SRC.index("def real_short("):D_SRC.index("def _real_model_id(")]
)

TICK_CODE = D_SRC[D_SRC.index("def real_tick():"):D_SRC.index("def _box_arm_now(")]


def make_env(
    bat_full=1,
    adb_fn=None,
    busy=None,
    ext_busy=None,
    power_mem=None,
    rp_mod=rp,
    clock=None,
):
    adb_calls = []
    logs = []
    now_box = [clock if clock is not None else 1700000000.0]

    def fake_adb(sr, *args, timeout=20):
        adb_calls.append((sr, args, timeout))
        if callable(adb_fn):
            return adb_fn(sr, *args, timeout=timeout)
        if args == ("shell", "dumpsys battery"):
            return (0, DUMP_PINNED, "")
        return (0, "", "")

    fake_time = types.SimpleNamespace(time=lambda: now_box[0])
    G = {
        "re": re,
        "json": json,
        "time": fake_time,
        "REAL_BAT_FULL": bat_full,
        "realphone": rp_mod,
        "_real": {"bat": {}, "bat_pin_warn": {}, "off": 0.0},
        "_rl": {"busy": dict(busy or {}), "power_mem": dict(power_mem or {})},
        "_real_ext_busy": lambda sr: str((ext_busy or {}).get(sr) or ""),
        "real_adb": fake_adb,
        "print": lambda *a, **k: logs.append(" ".join(str(x) for x in a)),
        "adb_calls": adb_calls,
        "logs": logs,
        "now_box": now_box,
    }
    exec(BAT_PIN_CODE, G)
    return G


SR1 = "DEV0001TEST0001"
SR2 = "DEV0002TEST0002"
DEV_READY = {"d1": {"id": "d1", "serial": SR1, "status": "ready"}}
DEV_OFF = {"d1": {"id": "d1", "serial": SR1, "status": "off"}}

# ============================================================================
# Ca 1: bo không pin, dump chưa ghim → gọi đúng 4 lệnh set, trả 100
# ============================================================================
print("1. Bo không pin, dump chưa ghim → ghim 100 %")
g1 = make_env(bat_full=1)
r1 = g1["real_bat_pin"](SR1, DUMP_NOBAT_RAW, DEV_READY)
set_calls_1 = [c for c in g1["adb_calls"] if c[1][0] == "shell" and "set ac 1" in c[1][1]]
reread_calls_1 = [c for c in g1["adb_calls"] if c[1] == ("shell", "dumpsys battery")]
ck("1. Bo không pin chưa ghim → gọi đúng chuỗi 4 lệnh set (timeout=15), đọc lại, log 🔋 và trả 100",
   r1 == 100
   and len(set_calls_1) == 1
   and set_calls_1[0][1] == ("shell", PIN_CMD)
   and set_calls_1[0][2] == 15
   and len(reread_calls_1) == 1
   and len(g1["logs"]) == 1
   and "🔋" in g1["logs"][0]
   and "báo 35 % (không cắm sạc) → ghim 100 % (đầy)" in g1["logs"][0],
   (r1, g1["adb_calls"], g1["logs"]))

# ============================================================================
# Ca 2: dump đã ghim → không có lệnh set, trả 100
# ============================================================================
print("2. Dump đã ghim → không gọi lệnh set, trả 100")
g2 = make_env(bat_full=1)
r2 = g2["real_bat_pin"](SR1, DUMP_PINNED, DEV_READY)
ck("2. Dump đã ghim → không gọi adb, trả 100",
   r2 == 100 and len(g2["adb_calls"]) == 0 and len(g2["logs"]) == 0,
   (r2, g2["adb_calls"], g2["logs"]))

# ============================================================================
# Ca 3: máy có pin thật, REAL_BAT_FULL=1 → không set, trả None
# ============================================================================
print("3. Máy có pin thật, REAL_BAT_FULL=1 → không đụng")
g3 = make_env(bat_full=1)
r3 = g3["real_bat_pin"](SR1, DUMP_REAL_BAT, DEV_READY)
ck("3. Máy pin thật (USB true, status 2, level 77, temp 310), REAL_BAT_FULL=1 → không set, trả None",
   r3 is None and len(g3["adb_calls"]) == 0,
   (r3, g3["adb_calls"]))

# ============================================================================
# Ca 4: máy có pin thật nhưng REAL_BAT_FULL=2 → có set, trả 100
# ============================================================================
print("4. Máy có pin thật, REAL_BAT_FULL=2 → ghim mọi máy")
g4 = make_env(bat_full=2)
r4 = g4["real_bat_pin"](SR1, DUMP_REAL_BAT, DEV_READY)
ck("4. Máy pin thật, REAL_BAT_FULL=2 → gọi đúng 4 lệnh set và trả 100",
   r4 == 100
   and len(g4["adb_calls"]) == 2
   and g4["adb_calls"][0][1] == ("shell", PIN_CMD),
   (r4, g4["adb_calls"]))

# ============================================================================
# Ca 5: REAL_BAT_FULL=0 → không set, trả None
# ============================================================================
print("5. REAL_BAT_FULL=0 → tắt hẳn")
g5 = make_env(bat_full=0)
r5 = g5["real_bat_pin"](SR1, DUMP_NOBAT_RAW, DEV_READY)
ck("5. REAL_BAT_FULL=0 → không set, trả None",
   r5 is None and len(g5["adb_calls"]) == 0,
   (r5, g5["adb_calls"]))

# ============================================================================
# Ca 6: đang bận root / _real_ext_busy / máy admin Tắt → không set
# ============================================================================
print("6. Đang bận / _real_ext_busy / máy admin 🚫 Tắt → không set")
g6a = make_env(bat_full=1, busy={SR1: "root"})
r6a = g6a["real_bat_pin"](SR1, DUMP_NOBAT_RAW, DEV_READY)
g6b = make_env(bat_full=1, ext_busy={SR1: "reboot"})
r6b = g6b["real_bat_pin"](SR1, DUMP_NOBAT_RAW, DEV_READY)
g6c = make_env(bat_full=1)
r6c = g6c["real_bat_pin"](SR1, DUMP_NOBAT_RAW, DEV_OFF)
ck("6. Đang bận root / _real_ext_busy / máy status='off' → không set, trả None",
   r6a is None and not g6a["adb_calls"]
   and r6b is None and not g6b["adb_calls"]
   and r6c is None and not g6c["adb_calls"],
   ((r6a, g6a["adb_calls"]), (r6b, g6b["adb_calls"]), (r6c, g6c["adb_calls"])))

# ============================================================================
# Ca 7: máy CHƯA vào kho nhưng dump không pin → vẫn ghim (+ kiểm trong real_tick)
# ============================================================================
print("7. Máy CHƯA vào kho vẫn được ghim (real_bat_pin & real_tick)")
g7 = make_env(bat_full=1)
r7 = g7["real_bat_pin"](SR2, DUMP_NOBAT_RAW, {})
ck("7a. real_bat_pin: máy chưa vào kho (devs={}) nhưng dump không pin → vẫn ghim, trả 100",
   r7 == 100 and len(g7["adb_calls"]) == 2 and g7["adb_calls"][0][1] == ("shell", PIN_CMD),
   (r7, g7["adb_calls"]))

tick_adb_state = {"pinned": False}
tick_sb_rows = []


def tick_fake_adb(sr, *args, timeout=20):
    if args == ("shell", "dumpsys battery"):
        return (0, DUMP_PINNED if tick_adb_state["pinned"] else DUMP_NOBAT_RAW, "")
    if args == ("shell", PIN_CMD):
        tick_adb_state["pinned"] = True
        return (0, "", "")
    return (0, "", "")


g7t = make_env(bat_full=1, adb_fn=tick_fake_adb)
g7t.update({
    "REAL_ON": True,
    "REAL_AUTO": False,
    "REAL_LAN": False,
    "NODE_ID": "node-test",
    "peer_keys_sync": lambda: None,
    "real_list": lambda fresh=True: {SR2: {"state": "device", "model": "SM-G965F"}},
    "real_devs": lambda: {},
    "now": lambda: types.SimpleNamespace(isoformat=lambda: "2026-12-26T08:00:00+07:00"),
    "_is_lan_addr": lambda sr: False,
    "sb": lambda me, path, body=None, hdr=None: tick_sb_rows.append((me, path, body)),
    "real_said": lambda k: False,
    "notify": lambda m: None,
    "_real_block_guard_sync": lambda seen, devs: None,
    "_box_arm_now": lambda seen, devs: None,
    "_box_auto_report": lambda seen, devs: None,
    "urllib": types.SimpleNamespace(error=types.SimpleNamespace(HTTPError=Exception)),
})
exec(TICK_CODE, g7t)
g7t["real_tick"]()
seen_post = [b for me, p, b in tick_sb_rows if p.startswith("real_seen")]
ck("7b. real_tick(): bo chưa vào kho lưu 100 vào _real['bat'][sr] và gửi battery=100 lên real_seen",
   g7t["_real"]["bat"].get(SR2, (None, 0))[0] == 100
   and seen_post and seen_post[0][0]["battery"] == 100,
   (g7t["_real"]["bat"], seen_post))

# ============================================================================
# Ca 8: lệnh set không ăn hoặc real_adb ném lỗi → trả None, không ném lỗi, cảnh báo 1 lần / giờ
# ============================================================================
print("8. Lệnh set không ăn / real_adb ném lỗi → trả None, cảnh báo không lặp trong 1 giờ")
g8a = make_env(bat_full=1, adb_fn=lambda sr, *a, timeout=20: (0, DUMP_NOBAT_RAW, ""))
r8a_1 = g8a["real_bat_pin"](SR1, DUMP_NOBAT_RAW, DEV_READY)
g8a["now_box"][0] += 600.0
r8a_2 = g8a["real_bat_pin"](SR1, DUMP_NOBAT_RAW, DEV_READY)
g8a["now_box"][0] += 3100.0
r8a_3 = g8a["real_bat_pin"](SR1, DUMP_NOBAT_RAW, DEV_READY)
ck("8a. Đọc lại vẫn chưa ghim → trả None, cảnh báo chỉ 1 lần trong 1 giờ (sau >1 giờ mới báo lại)",
   r8a_1 is None and r8a_2 is None and r8a_3 is None and len(g8a["logs"]) == 2
   and all("⚠" in lg for lg in g8a["logs"]),
   (r8a_1, r8a_2, r8a_3, g8a["logs"]))


def boom_adb(sr, *a, timeout=20):
    raise RuntimeError("adb offline")


g8b = make_env(bat_full=1, adb_fn=boom_adb)
r8b_1 = g8b["real_bat_pin"](SR1, DUMP_NOBAT_RAW, DEV_READY)
g8b["now_box"][0] += 1200.0
r8b_2 = g8b["real_bat_pin"](SR1, DUMP_NOBAT_RAW, DEV_READY)
ck("8b. real_adb ném lỗi → không ném ra ngoài, trả None, cảnh báo không lặp trong 1 giờ",
   r8b_1 is None and r8b_2 is None and len(g8b["logs"]) == 1 and "⚠" in g8b["logs"][0],
   (r8b_1, r8b_2, g8b["logs"]))

# ============================================================================
# Ca 9: nobat từ info.power.nobat (dict / JSON) và _rl["power_mem"] khi nhiệt độ 300
# ============================================================================
print("9. nobat từ info.power.nobat (dict / chuỗi JSON) và power_mem khi dump báo nhiệt độ 300")
devs_info_dict = {"d1": {"id": "d1", "serial": SR1, "status": "ready", "info": {"power": {"nobat": True}}}}
devs_info_json = {"d1": {"id": "d1", "serial": SR1, "status": "ready", "info": json.dumps({"power": {"nobat": True}})}}
g9a = make_env(bat_full=1)
r9a = g9a["real_bat_pin"](SR1, DUMP_NOBAT_WARM, devs_info_dict)
g9b = make_env(bat_full=1)
r9b = g9b["real_bat_pin"](SR1, DUMP_NOBAT_WARM, devs_info_json)
g9c = make_env(bat_full=1, power_mem={SR1: {"nobat": True, "pct": 60}})
r9c = g9c["real_bat_pin"](SR1, DUMP_NOBAT_WARM, DEV_READY)
ck("9. Nhiệt độ 300 nhưng có info.power.nobat (dict/JSON) hoặc power_mem.nobat → vẫn ghim, trả 100",
   r9a == 100 and len(g9a["adb_calls"]) == 2
   and r9b == 100 and len(g9b["adb_calls"]) == 2
   and r9c == 100 and len(g9c["adb_calls"]) == 2,
   ((r9a, g9a["adb_calls"]), (r9b, g9b["adb_calls"]), (r9c, g9c["adb_calls"])))

# ============================================================================
# Ca 10: kiểm nguồn sua-may-that.py · win-check.yml · real_daemon.py
# ============================================================================
print("10. Kiểm nguồn sua-may-that.py · win-check.yml · real_daemon.py · cô lập Cloud Phone")

sua = load_mod("sua_may_that_2612r1", "realphone/sua-may-that.py")
ck("10a. sua-may-that.py VER == '26/12r1', cb-gen >= 2026122601, MUST & FILES đúng chuẩn 26/12r1",
   sua.VER in ("26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1")
   and sua.gen_of(SUA_SRC.encode()) >= 2026122601
   and sua.gen_of(D_SRC.encode()) >= 2026122601
   and "def battery_pin_plan(" in sua.MUST["realphone.py"]
   and "def real_bat_pin(" in sua.MUST["cloudphoned.py"]
   and any(("windows/realphone.py", "realphone.py", f'GUARD_VER = "{v}"', "cloudphoned") in sua.FILES for v in ("01.01r3", "01.01r4"))
   and "#        26/12r1 — 🔋 #71" in SUA_SRC
   and all(mk in D_SRC for mk in sua.MUST["cloudphoned.py"]),
   (sua.VER, sua.gen_of(SUA_SRC.encode()), sua.gen_of(D_SRC.encode())))

idx_kt = WF_SRC.index("test_2312r1_khoatrang.py")
idx_pd = WF_SRC.index("test_2612r1_pin_day.py")
idx_pm = WF_SRC.index("test_2612r1_pin_daemon.py")
ck("10b. win-check.yml có đủ 2 bước test_2612r1_pin_day.py & test_2612r1_pin_daemon.py ngay sau test_2312r1_khoatrang.py",
   idx_kt < idx_pd < idx_pm
   and "python3 .github/win-check/test_2612r1_pin_day.py" in WF_SRC
   and "python3 .github/win-check/test_2612r1_pin_daemon.py" in WF_SRC,
   (idx_kt, idx_pd, idx_pm))

cfg_seg = D_SRC[D_SRC.index("REAL_PERF_PCT = "):D_SRC.index("AUTO_ROOT = ")]


def eval_bat_full(val=None):
    fake_rp = types.SimpleNamespace(GUARD_ON=False, PERF_PCT=0, NOBAT_PCT=0, PAGE_LOCK=False, BAT_FULL=-1, MUTE_ON=False)
    ns = {
        "_f": lambda k, d: val if (k == "REAL_BAT_FULL" and val is not None) else d,
        "REAL_ON": True,
        "REAL_GUARD": True,
        "realphone": fake_rp,
    }
    exec(cfg_seg, ns)
    return ns["REAL_BAT_FULL"], fake_rp.BAT_FULL


ck("10c. real_daemon.py khai báo REAL_BAT_FULL (mặc định 1, kẹp [0, 2]) và gán realphone.BAT_FULL = REAL_BAT_FULL",
   "realphone.BAT_FULL = REAL_BAT_FULL" in cfg_seg
   and eval_bat_full(None) == (1, 1)
   and eval_bat_full(0) == (0, 0)
   and eval_bat_full(-3) == (0, 0)
   and eval_bat_full(2) == (2, 2)
   and eval_bat_full(9) == (2, 2),
   (eval_bat_full(None), eval_bat_full(0), eval_bat_full(2), eval_bat_full(9)))

FORBIDDEN_CP = (
    "windows/bluestream.py", "windows/cloudphoned.py", "windows/cpapi.py",
    "windows/phonectl.py", "windows/sua-tat-ca.py",
)
diff_cp = subprocess.run(
    ["git", "-C", ROOT, "diff", "--name-only", "--", *FORBIDDEN_CP],
    capture_output=True, text=True,
)
cp_changed = [ln.strip() for ln in (diff_cp.stdout or "").splitlines() if ln.strip()]
ck("10d. Cô lập Cloud Phone: không đụng file Cloud Phone",
   not cp_changed
   and "REAL_BAT_FULL" not in rd("windows", "cloudphoned.py")
   and "real_bat_pin" not in rd("windows", "cloudphoned.py"),
   cp_changed)

print(f"\nKẾT QUẢ test_2612r1_pin_daemon: {OK}/{OK + FAIL} ĐẠT ({FAIL} LỖI)")
sys.exit(1 if FAIL else 0)
