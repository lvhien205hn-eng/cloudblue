# -*- coding: utf-8 -*-
"""31/12r4 · #144 (chỉ máy thật) — Điện thoại đang dùng riêng (có SIM hoặc đặt khoá màn hình)
cắm vào máy chủ thì KHÔNG tự thêm vào kho cho thuê.
Chạy: python3 .github/win-check/test_3112r4_may_rieng.py — không gọi adb / mạng thật."""
import ast
import datetime
import os
import re
import sys
import time
import urllib.parse

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
rd = lambda p: open(os.path.join(R, p), encoding="utf-8").read()
bad = []


def ck(name, ok, extra=""):
    print(("✓ " if ok else "✗ ") + name + ("" if ok or not extra else f" → {extra}"))
    if not ok:
        bad.append(name)


DAEMON = rd("realphone/real_daemon.py")
SUA = rd("realphone/sua-may-that.py")


def slice_block(src, start_mark):
    i = src.index(start_mark)
    m = re.search(r"\n(?=\S)", src[i:])
    return src[i:i + m.start()] if m else src[i:]


MODEL_MAP_SRC = next(ln for ln in DAEMON.splitlines() if ln.startswith("REAL_MODEL_MAP = "))
SHORT_SRC = slice_block(DAEMON, "def real_short(")
MODEL_ID_SRC = slice_block(DAEMON, "def _real_model_id(")
SIM_ON_SRC = next(ln for ln in DAEMON.splitlines() if ln.startswith("REAL_SIM_ON = "))
OWN_REASON_SRC = slice_block(DAEMON, "def real_own_reason(")
OWN_SRC = slice_block(DAEMON, "def _real_own(")
_ti = DAEMON.index("def real_auto_tick(")
_tj = DAEMON.index("    # b) máy trong kho", _ti)
TICK_SRC = DAEMON[_ti:_tj]


def make_env(sim_map=None, lock_map=None, adb_code_map=None, old_map=None, take_ok=True, mutate_if_why=False):
    sim_map = dict(sim_map or {})
    lock_map = dict(lock_map or {})
    adb_code_map = dict(adb_code_map or {})
    old_map = dict(old_map or {})
    posts, patches, notes, adb_calls = [], [], [], []

    def fake_sb(method, path, body=None, headers=None):
        if method == "GET" and path.startswith("real_devices?serial=eq."):
            sr = urllib.parse.unquote(path.split("serial=eq.", 1)[1].split("&", 1)[0])
            return list(old_map.get(sr) or [])
        if method == "POST" and path == "real_devices":
            posts.append(dict(body or {}))
            return [body]
        if method == "PATCH":
            patches.append((path, dict(body or {})))
            return [body]
        return []

    def fake_adb(sr, *args, timeout=10):
        adb_calls.append((sr, args))
        code = adb_code_map.get(sr, 0)
        return code, sim_map.get(sr, "ABSENT"), ""

    class _FakeDev:
        def __init__(self, sr):
            self._sr = sr

        def _get_lock(self):
            return lock_map.get(self._sr, "none")

    ns = {
        "re": re,
        "time": time,
        "urllib": urllib,
        "NODE_ID": "test-node",
        "REAL_AUTO_ADD": True,
        "_rl": {"busy": {}, "add_try": {}},
        "_is_lan_addr": lambda sr: ":" in str(sr or ""),
        "_real_perf_sync": lambda: None,
        "_real_take_reqs": lambda devs: None,
        "real_devs": lambda force=False: {},
        "real_take_ok": lambda row, me: take_ok,
        "_rbase_set": lambda sr, **kw: None,
        "now": lambda: datetime.datetime.now(datetime.timezone.utc),
        "sb": fake_sb,
        "notify": lambda msg: notes.append(msg),
        "real_adb": fake_adb,
        "real_devobj": lambda sr: _FakeDev(sr),
        "print": lambda *a, **kw: None,
    }
    tick_code = TICK_SRC.replace("if why:", "if False:", 1) if mutate_if_why else TICK_SRC
    for chunk in (MODEL_MAP_SRC, SHORT_SRC, MODEL_ID_SRC, SIM_ON_SRC, OWN_REASON_SRC, OWN_SRC, tick_code):
        exec(chunk, ns)
    return ns, posts, patches, notes, adb_calls, sim_map, lock_map


# 1. real_own_reason (hàm thuần)
env0, *_ = make_env()
ror = env0["real_own_reason"]
ck('real_own_reason("ABSENT", "none") → ""', ror("ABSENT", "none") == "", repr(ror("ABSENT", "none")))
ck('real_own_reason("NOT_READY,ABSENT", "swipe") → ""', ror("NOT_READY,ABSENT", "swipe") == "", repr(ror("NOT_READY,ABSENT", "swipe")))
ck('real_own_reason("UNKNOWN", "unknown") → ""', ror("UNKNOWN", "unknown") == "", repr(ror("UNKNOWN", "unknown")))
ck('real_own_reason("", "none") → ""', ror("", "none") == "", repr(ror("", "none")))
ck('real_own_reason(None, None) → ""', ror(None, None) == "", repr(ror(None, None)))
ck('real_own_reason("LOADED,ABSENT", "none") có chữ SIM', "SIM" in ror("LOADED,ABSENT", "none"), repr(ror("LOADED,ABSENT", "none")))
ck('real_own_reason("ABSENT, READY", "none") có chữ SIM', "SIM" in ror("ABSENT, READY", "none"), repr(ror("ABSENT, READY", "none")))
ck('real_own_reason("PIN_REQUIRED", "none") có chữ SIM', "SIM" in ror("PIN_REQUIRED", "none"), repr(ror("PIN_REQUIRED", "none")))
ck('real_own_reason("ABSENT", "secure") có chữ khoá màn hình', "khoá màn hình" in ror("ABSENT", "secure"), repr(ror("ABSENT", "secure")))

# 2. Cắm S10 trống (SM_G973F và SM-G973N) + S9+ trống (SM_G965F)
for model, exp_mid, exp_pref in (
    ("SM_G973F", "s10", "Galaxy S10"),
    ("SM-G973N", "s10", "Galaxy S10"),
    ("SM_G965F", "s9", "Galaxy S9"),
):
    env, posts, _, _, _, _, _ = make_env()
    env["real_auto_tick"]({"TESTDEV01": {"state": "device", "model": model}}, {})
    ok = (
        len(posts) == 1
        and posts[0].get("model_id") == exp_mid
        and str(posts[0].get("label") or "").startswith(exp_pref)
        and posts[0].get("status") == "new"
    )
    ck(f"cắm máy trống {model} → 1 POST real_devices ({exp_mid}, {exp_pref}, new)", ok, posts)

# 3. S10 có SIM: tick 3 lần (mỗi lần xoá add_try) → 0 POST, notify đúng 1 lần, có "➕ Thêm"
env, posts, _, notes, _, _, _ = make_env(sim_map={"TESTSIM01": "LOADED,ABSENT"}, lock_map={"TESTSIM01": "none"})
seen_sim = {"TESTSIM01": {"state": "device", "model": "SM-G973F"}}
for _ in range(3):
    env["_rl"]["add_try"].clear()
    env["real_auto_tick"](seen_sim, {})
ck('S10 có SIM: tick 3 lần → 0 POST, notify đúng 1 lần, tin có "➕ Thêm"',
   len(posts) == 0 and len(notes) == 1 and "➕ Thêm" in notes[0],
   (len(posts), notes))

# 4. S10 đặt khoá màn hình → 0 POST; rút SIM / bỏ khoá rồi tick lại → 1 POST
env, posts, _, notes, _, sim_map, lock_map = make_env(
    sim_map={"TESTLOCK1": "ABSENT", "TESTSIM02": "READY"},
    lock_map={"TESTLOCK1": "secure", "TESTSIM02": "none"},
)
env["real_auto_tick"]({"TESTLOCK1": {"state": "device", "model": "SM-G973F"}}, {})
ck("S10 đặt khoá màn hình → 0 POST", len(posts) == 0, posts)
lock_map["TESTLOCK1"] = "none"
env["_rl"]["add_try"].clear()
env["real_auto_tick"]({"TESTLOCK1": {"state": "device", "model": "SM-G973F"}}, {})
ck("bỏ khoá màn hình rồi tick lại → 1 POST", len(posts) == 1 and posts[0].get("serial") == "TESTLOCK1", posts)

posts.clear()
env["real_auto_tick"]({"TESTSIM02": {"state": "device", "model": "SM-G973F"}}, {})
ok_before = len(posts) == 0
sim_map["TESTSIM02"] = "ABSENT"
env["_rl"]["add_try"].clear()
env["real_auto_tick"]({"TESTSIM02": {"state": "device", "model": "SM-G973F"}}, {})
ck("rút SIM rồi tick lại → 1 POST", ok_before and len(posts) == 1 and posts[0].get("serial") == "TESTSIM02", posts)

# 5. adb lỗi (mã 1) → 0 POST, 0 notify, add_try lùi ~480s (2 phút nữa thử lại)
env, posts, _, notes, _, _, _ = make_env(adb_code_map={"TESTERR01": 1})
env["real_auto_tick"]({"TESTERR01": {"state": "device", "model": "SM-G973F"}}, {})
dt = time.time() - env["_rl"]["add_try"].get("TESTERR01", 0)
ck("adb lỗi (mã 1) → 0 POST, 0 notify, time.time() - add_try trong 470..490",
   len(posts) == 0 and len(notes) == 0 and 470 <= dt <= 490,
   (len(posts), len(notes), round(dt, 2)))

# 6. Máy đã có trong kho ở máy chủ khác → KHÔNG gọi _real_own (real_adb = 0)
old_row = [{"id": "d-old-1", "node": "other-node", "status": "ready", "phone_id": None, "last_seen": None, "label": "Galaxy S10 · OLD01"}]
env, posts, patches, _, adb_calls, _, _ = make_env(old_map={"TESTOLD01": old_row}, take_ok=True)
env["real_auto_tick"]({"TESTOLD01": {"state": "device", "model": "SM-G973F"}}, {})
ck("máy đã có trong kho ở máy chủ khác → KHÔNG gọi _real_own (real_adb = 0)",
   len(adb_calls) == 0 and len(posts) == 0 and len(patches) == 1,
   (len(adb_calls), len(posts), len(patches)))

# 7. Kiểm VER, cb-gen, MUST
m_ver = re.search(r'(?m)^VER = "([^"]+)"$', SUA)
m_gen = re.search(r"cb-gen:\s*(\d+)", DAEMON)
m_must = re.search(r'(?s)"cloudphoned\.py":\s*\((.*?)\)', SUA)
must_items = ast.literal_eval("(" + m_must.group(1) + ")") if m_must else ()
ck('VER == "31/12r4" · cb-gen real_daemon.py ≥ 2026123104 · "def real_own_reason(" trong MUST["cloudphoned.py"]',
   bool(m_ver and m_ver.group(1) in ("31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"))
   and bool(m_gen and int(m_gen.group(1)) >= 2026123104)
   and "def real_own_reason(" in must_items,
   (m_ver and m_ver.group(1), m_gen and m_gen.group(1), must_items[:3]))

# 8. Đột biến: thay "if why:" bằng "if False:" thì kiểm "S10 có SIM → 0 POST" phải SAI
ck('mã cắt có câu "if why:" để thử đột biến', "if why:" in TICK_SRC)
env_m, posts_m, _, _, _, _, _ = make_env(
    sim_map={"TESTSIM01": "LOADED,ABSENT"},
    lock_map={"TESTSIM01": "none"},
    mutate_if_why=True,
)
env_m["real_auto_tick"](seen_sim, {})
mut_caught = not (len(posts_m) == 0)
ck('đột biến ("if why:" → "if False:") bị bài kiểm bắt lỗi (S10 có SIM bị POST)', mut_caught, posts_m)

print("Tổng kết 31/12r4:", "ĐẠT HẾT" if not bad else f"{len(bad)} LỖI")
sys.exit(1 if bad else 0)
