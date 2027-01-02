# -*- coding: utf-8 -*-
"""01/01r1 · #151 (chỉ máy thật, KHÔNG đụng Cloud Phone):
Kiểm phần real_daemon.py và sua-may-that.py cho chế độ tắt thật Gỡ lỗi USB khi có game cấm ADB:
  1. REAL_ADB_OFF / REAL_ADB_OFF_PKGS trong real_daemon.py.
  2. real_adb_off_plan: mặc định, mode 0/1/2, on/off (off thắng on), pkgs thêm + lọc tên xấu,
     on=False, raw sai kiểu (chuỗi/None/list), pkgs là chuỗi thì bỏ qua, mode biên & bool.
  3. real_adb_off_for: trả None khi cấu hình web rỗng / không phải dict / realphone bản cũ thiếu adb_off_pkgs.
  4. real_adb_off_changed: phát hiện đổi cấu hình web so với lần kiểm trước (ao_done) + bọc lỗi trả False.
  5. real_guard_job: đặt dv.adb_off & dv.adb_off_pkgs TRƯỚC khi gọi install_guard, ghi ao_done chỉ khi ok,
     ghi ao_on theo last_guard, hàm real_adb_off_for ném lỗi vẫn chạy bình thường.
  6. _real_publish_check: dự phòng adb_tcp_port khi nối LAN và gắn info["adb_off"] = True theo ao_on.
  7. Kiểm nguồn: đúng 4 lần dv.install_guard(), vòng canh (60 if real_adb_off_changed(d, sr) else 600),
     banner, cb-gen ≥ 2027010101, sua-may-that.py VER == "01/01r1", FILES GUARD_VER "01.01r1", MUST, CRLF.
"""
import ast
import importlib.util
import os
import re
import sys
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


def rd_bytes(*parts):
    with open(os.path.join(ROOT, *parts), "rb") as f:
        return f.read()


def rd(*parts):
    return rd_bytes(*parts).decode("utf-8")


def load_mod(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel_path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def extract_funcs(src, names):
    """Trích mã nguồn các hàm theo tên bằng AST (độc lập thứ tự trong file)."""
    tree = ast.parse(src)
    lines = src.splitlines(True)
    wanted = set(names)
    out = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            out.append("".join(lines[node.lineno - 1:node.end_lineno]))
    return "\n\n".join(out)


def _fake_adb_off_pkgs(v):
    """Bản giả realphone.adb_off_pkgs dùng khi windows/realphone.py chưa có hàm thật."""
    rx = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+")
    if isinstance(v, str):
        items = re.split(r"[\s,;]+", v)
    elif isinstance(v, (list, tuple, set)):
        items = v
    else:
        return ""
    out, seen = [], set()
    for it in items:
        if not isinstance(it, str):
            continue
        p = it.strip()
        if not p or len(p) > 120 or p in seen or not rx.fullmatch(p):
            continue
        seen.add(p)
        out.append(p)
        if len(out) >= 40:
            break
    return " ".join(out)


def get_rp_for_ns():
    """Dùng hàm thật realphone.adb_off_pkgs nếu đã có, chưa có thì dùng bản giả."""
    try:
        rp = load_mod("realphone_ao_test", "windows/realphone.py")
        if callable(getattr(rp, "adb_off_pkgs", None)):
            return rp
    except Exception:
        pass
    return types.SimpleNamespace(adb_off_pkgs=_fake_adb_off_pkgs)


D_BYTES = rd_bytes("realphone", "real_daemon.py")
SUA_BYTES = rd_bytes("realphone", "sua-may-that.py")
SELF_BYTES = rd_bytes(".github", "win-check", "test_0101r1_adb_off_daemon.py")
D_SRC = D_BYTES.decode("utf-8")
SUA_SRC = SUA_BYTES.decode("utf-8")
RP_MOD = get_rp_for_ns()

# ============================================================================
# 1. Hằng REAL_ADB_OFF & REAL_ADB_OFF_PKGS
# ============================================================================
print("1. real_daemon.py — REAL_ADB_OFF & REAL_ADB_OFF_PKGS")

cfg_seg = D_SRC[D_SRC.index("REAL_PERF_PCT = "):D_SRC.index("AUTO_ROOT = ")]


def eval_adb_off_cfg(auto=True, ao_val=None, pkgs_val=""):
    fake_rp = types.SimpleNamespace(GUARD_ON=False, PERF_PCT=0, NOBAT_PCT=0, PAGE_LOCK=False, BAT_FULL=0, MUTE_ON=False)
    ns = {
        "_f": lambda k, d: ao_val if (k == "REAL_ADB_OFF" and ao_val is not None) else d,
        "REAL_ON": True,
        "REAL_AUTO": auto,
        "REAL_GUARD": True,
        "CFG": {"REAL_ADB_OFF_PKGS": pkgs_val} if pkgs_val is not None else {},
        "realphone": fake_rp,
    }
    exec(cfg_seg, ns)
    return ns["REAL_ADB_OFF"], ns["REAL_ADB_OFF_PKGS"]


ck("1a. Mặc định REAL_ADB_OFF=True, REAL_ADB_OFF_PKGS có com.shaiyaeternity.game",
   eval_adb_off_cfg() == (True, ("com.shaiyaeternity.game",)),
   eval_adb_off_cfg())

ck("1b. REAL_ADB_OFF=0 hoặc REAL_AUTO=False → tắt; thêm gói từ cloudphone.conf (phẩy / khoảng trắng)",
   eval_adb_off_cfg(ao_val=0)[0] is False
   and eval_adb_off_cfg(auto=False)[0] is False
   and eval_adb_off_cfg(pkgs_val="com.a.one, com.b.two com.c.three")[1]
   == ("com.shaiyaeternity.game", "com.a.one", "com.b.two", "com.c.three"),
   (eval_adb_off_cfg(ao_val=0), eval_adb_off_cfg(auto=False), eval_adb_off_cfg(pkgs_val="com.a.one, com.b.two com.c.three")))

# ============================================================================
# 2. real_adb_off_plan
# ============================================================================
print("2. real_daemon.py — real_adb_off_plan")

AO_CODE = extract_funcs(D_SRC, ("real_adb_off_plan", "real_adb_off_for", "real_adb_off_changed"))
BASE_PKGS = ("com.shaiyaeternity.game",)


def make_ao_env(settings_data=None, rp=None, ao_on=True, base_pkgs=BASE_PKGS, rl=None):
    ns = {
        "realphone": RP_MOD if rp is None else rp,
        "REAL_ADB_OFF": ao_on,
        "REAL_ADB_OFF_PKGS": base_pkgs,
        "_rl": {} if rl is None else rl,
        "_real_settings_data": lambda force=False: settings_data,
    }
    exec(AO_CODE, ns)
    return ns


G_ao = make_ao_env(settings_data={"ok": 1})
plan = G_ao["real_adb_off_plan"]

ck("2a. Chưa đặt (None / {}) → (1, 'com.shaiyaeternity.game')",
   plan(None, "dev-1", True, BASE_PKGS) == (1, "com.shaiyaeternity.game")
   and plan({}, "dev-1", True, BASE_PKGS) == (1, "com.shaiyaeternity.game"),
   (plan(None, "dev-1", True, BASE_PKGS), plan({}, "dev-1", True, BASE_PKGS)))

ck("2b. mode=0 → (0, ''), mode=2 → (2, ''), mode biên/sai kiểu/bool xử lý đúng",
   plan({"mode": 0}, "dev-1", True, BASE_PKGS) == (0, "")
   and plan({"mode": 2}, "dev-1", True, BASE_PKGS) == (2, "")
   and plan({"mode": 9}, "dev-1", True, BASE_PKGS) == (2, "")
   and plan({"mode": -5}, "dev-1", True, BASE_PKGS) == (0, "")
   and plan({"mode": False}, "dev-1", True, BASE_PKGS) == (0, "")
   and plan({"mode": True}, "dev-1", True, BASE_PKGS) == (1, "com.shaiyaeternity.game")
   and plan({"mode": "sai"}, "dev-1", True, BASE_PKGS) == (1, "com.shaiyaeternity.game"),
   (plan({"mode": 0}, "dev-1", True, BASE_PKGS), plan({"mode": 2}, "dev-1", True, BASE_PKGS)))

ck("2c. on / off theo id máy (so bằng str) và off thắng on",
   plan({"mode": 0, "on": ["dev-1", 42]}, "dev-1", True, BASE_PKGS) == (2, "")
   and plan({"mode": 0, "on": [42]}, "42", True, BASE_PKGS) == (2, "")
   and plan({"mode": 2, "off": ["dev-1"]}, "dev-1", True, BASE_PKGS) == (0, "")
   and plan({"mode": 1, "on": ["dev-1"], "off": ["dev-1"]}, "dev-1", True, BASE_PKGS) == (0, ""),
   (plan({"mode": 0, "on": ["dev-1"]}, "dev-1", True, BASE_PKGS),
    plan({"mode": 1, "on": ["dev-1"], "off": ["dev-1"]}, "dev-1", True, BASE_PKGS)))

ck("2d. pkgs thêm từ web + lọc tên gói xấu / trùng + bỏ qua pkgs nếu là chuỗi",
   plan({"mode": 1, "pkgs": ["com.game.new", "bad;rm -rf", "com.shaiyaeternity.game", "../evil", "com.ok.two"]},
        "dev-1", True, BASE_PKGS) == (1, "com.shaiyaeternity.game com.game.new com.ok.two")
   and plan({"mode": 1, "pkgs": "com.str.ignored"}, "dev-1", True, BASE_PKGS) == (1, "com.shaiyaeternity.game"),
   (plan({"mode": 1, "pkgs": ["com.game.new", "bad;rm -rf", "com.ok.two"]}, "dev-1", True, BASE_PKGS),
    plan({"mode": 1, "pkgs": "com.str.ignored"}, "dev-1", True, BASE_PKGS)))

ck("2e. on=False → luôn (0, '') kể cả khi dev nằm trong 'on' hoặc mode=2",
   plan({"mode": 2, "on": ["dev-1"]}, "dev-1", False, BASE_PKGS) == (0, "")
   and plan(None, "dev-1", False, BASE_PKGS) == (0, ""))

ck("2f. raw là chuỗi / None / list → coi như {}; mode 1 nhưng danh sách gói rỗng → (0, '')",
   plan("chuoi-la", "dev-1", True, BASE_PKGS) == (1, "com.shaiyaeternity.game")
   and plan(["list-la"], "dev-1", True, BASE_PKGS) == (1, "com.shaiyaeternity.game")
   and plan(None, "dev-1", True, ()) == (0, "")
   and plan({"mode": 1, "pkgs": ["khong_hop_le", "123.abc"]}, "dev-1", True, ()) == (0, ""))

# ============================================================================
# 3. real_adb_off_for & real_adb_off_changed
# ============================================================================
print("3. real_daemon.py — real_adb_off_for & real_adb_off_changed")

ck("3a. real_adb_off_for: cấu hình rỗng / không phải dict / realphone cũ thiếu adb_off_pkgs → None",
   make_ao_env(settings_data={})["real_adb_off_for"]({"id": "d1"}) is None
   and make_ao_env(settings_data=None)["real_adb_off_for"]({"id": "d1"}) is None
   and make_ao_env(settings_data=["bad"])["real_adb_off_for"]({"id": "d1"}) is None
   and make_ao_env(settings_data={"k": 1}, rp=types.SimpleNamespace())["real_adb_off_for"]({"id": "d1"}) is None)

G_for = make_ao_env(settings_data={"real_adb_off": {"mode": 1, "pkgs": ["com.extra.game"], "on": ["d2"]}})
ck("3b. real_adb_off_for đọc đúng settings.data.real_adb_off theo id máy",
   G_for["real_adb_off_for"]({"id": "d1"}) == (1, "com.shaiyaeternity.game com.extra.game")
   and G_for["real_adb_off_for"]({"id": "d2"}) == (2, ""),
   (G_for["real_adb_off_for"]({"id": "d1"}), G_for["real_adb_off_for"]({"id": "d2"})))

st_box = {"data": {"real_adb_off": {"mode": 1}}}
G_chg = make_ao_env(rl={"ao_done": {"SR1": (1, "com.shaiyaeternity.game")}})
G_chg["_real_settings_data"] = lambda force=False: st_box["data"]
c_same = G_chg["real_adb_off_changed"]({"id": "d1"}, "SR1")
c_unseen = G_chg["real_adb_off_changed"]({"id": "d1"}, "SR_NEW")
st_box["data"] = {"real_adb_off": {"mode": 0}}
c_diff = G_chg["real_adb_off_changed"]({"id": "d1"}, "SR1")
st_box["data"] = {}
c_empty = G_chg["real_adb_off_changed"]({"id": "d1"}, "SR1")
G_chg["_real_settings_data"] = lambda force=False: (_ for _ in ()).throw(RuntimeError("boom"))
c_err = G_chg["real_adb_off_changed"]({"id": "d1"}, "SR1")
ck("3c. real_adb_off_changed: giống → False · chưa kiểm → False · đổi → True · web rỗng → False · lỗi → False",
   c_same is False and c_unseen is False and c_diff is True and c_empty is False and c_err is False,
   (c_same, c_unseen, c_diff, c_empty, c_err))

# ============================================================================
# 4. real_guard_job
# ============================================================================
print("4. real_daemon.py — real_guard_job")

GUARD_JOB_CODE = extract_funcs(D_SRC, ("real_guard_job",))


def run_guard_job(ao_fn, install_ok=True, last_guard=None):
    seen_before = []

    class FakeDev:
        def __init__(self):
            self.adb_off = None
            self.adb_off_pkgs = ""
            self.last_guard = None

        def install_guard(self):
            seen_before.append((self.adb_off, self.adb_off_pkgs))
            self.last_guard = last_guard
            return install_ok

    dv = FakeDev()
    rl = {}
    ns = {
        "_rl": rl,
        "real_devobj": lambda sr: dv,
        "real_adb_off_for": ao_fn,
        "real_win_heal": lambda d, sr: None,
        "real_clone_heal": lambda d, sr: None,
        "real_short": lambda sr: sr[-4:],
        "_real_power_publish": lambda d, sr, st: None,
        "print": lambda *a, **k: None,
    }
    exec(GUARD_JOB_CODE, ns)
    ok = ns["real_guard_job"]({"id": "d1"}, "SR_TEST_1")
    return ok, dv, rl, seen_before


ok1, dv1, rl1, bef1 = run_guard_job(lambda d: (1, "com.shaiyaeternity.game"), install_ok=True, last_guard={"ao_on": True})
ck("4a. real_guard_job đặt dv.adb_off & dv.adb_off_pkgs TRƯỚC install_guard, ghi ao_done & ao_on khi ok",
   ok1 is True
   and bef1 == [(1, "com.shaiyaeternity.game")]
   and rl1.get("ao_done", {}).get("SR_TEST_1") == (1, "com.shaiyaeternity.game")
   and rl1.get("ao_on", {}).get("SR_TEST_1") is True,
   (ok1, bef1, rl1))

ok2, dv2, rl2, bef2 = run_guard_job(lambda d: (2, ""), install_ok=False, last_guard={"ao_on": False})
ck("4b. real_guard_job không ghi ao_done khi install_guard thất bại, vẫn cập nhật ao_on theo last_guard",
   ok2 is False
   and bef2 == [(2, "")]
   and "SR_TEST_1" not in (rl2.get("ao_done") or {})
   and rl2.get("ao_on", {}).get("SR_TEST_1") is False,
   (ok2, bef2, rl2))

ok3, dv3, rl3, bef3 = run_guard_job(lambda d: (_ for _ in ()).throw(ValueError("bad cfg")), install_ok=True, last_guard={"ver": "01.01r1"})
ck("4c. real_adb_off_for ném lỗi → vẫn chạy install_guard bình thường, giữ dv.adb_off=None, không ghi ao_done",
   ok3 is True
   and bef3 == [(None, "")]
   and "SR_TEST_1" not in (rl3.get("ao_done") or {})
   and "SR_TEST_1" not in (rl3.get("ao_on") or {}),
   (ok3, bef3, rl3))

# ============================================================================
# 5. _real_publish_check: adb_tcp_port dự phòng LAN + info["adb_off"]
# ============================================================================
print("5. real_daemon.py — info.adb_tcp_port (LAN) & info.adb_off")

port_expr_ok = (
    '"adb_tcp_port": int(net_info.get("adb_tcp_port") or 0) or '
    '(int(seen_one.get("port") or 5555) if adb_via in ("lan", "usb+lan") else 0)'
) in D_SRC
adb_off_info_ok = (
    'if (_rl.get("ao_on") or {}).get(sr):\n' in D_SRC.replace("\r\n", "\n")
    and 'info["adb_off"] = True' in D_SRC
)
ck("5a. _real_publish_check dự phòng adb_tcp_port theo seen_one.port/5555 khi via là lan/usb+lan và gắn info['adb_off']=True",
   port_expr_ok and adb_off_info_ok,
   (port_expr_ok, adb_off_info_ok))

# Kiểm logic biểu thức dự phòng adb_tcp_port
def _port_calc(net_port, seen_port, adb_via):
    net_info = {"adb_tcp_port": net_port}
    seen_one = {"port": seen_port}
    return int(net_info.get("adb_tcp_port") or 0) or (int(seen_one.get("port") or 5555) if adb_via in ("lan", "usb+lan") else 0)

ck("5b. Tính adb_tcp_port: LAN cổng 0 → lấy seen_one.port (hoặc 5555), USB cổng 0 → 0, có cổng sẵn → giữ nguyên",
   _port_calc(0, 5556, "lan") == 5556
   and _port_calc(0, 0, "usb+lan") == 5555
   and _port_calc(0, 5555, "usb") == 0
   and _port_calc(5555, 5556, "lan") == 5555)

# ============================================================================
# 6. Kiểm nguồn real_daemon.py, sua-may-that.py, CRLF & cô lập Cloud Phone
# ============================================================================
print("6. Kiểm nguồn, vòng canh, banner, VER, cb-gen, FILES, MUST & CRLF")

ck("6a. real_daemon.py còn đúng 4 lần 'dv.install_guard()'",
   D_SRC.count("dv.install_guard()") == 4,
   D_SRC.count("dv.install_guard()"))

ck("6b. Vòng canh cbguard dùng (60 if (real_adb_off_changed(d, sr) or real_ram_changed(d, sr)) else 600) và giữ nguyên dòng real_job",
   'time.time() - _rl["guard_t"].get(sr, 0) >= (60 if (real_adb_off_changed(d, sr) or real_ram_changed(d, sr)) else 600):' in D_SRC
   and 'real_job(sr, "guard", lambda d=d, sr=sr: real_guard_job(d, sr)); continue' in D_SRC)

ck("6c. Banner máy thật có đoạn REAL_ADB_OFF=1 / REAL_ADB_OFF=0 ngay sau đoạn ghim pin",
   '(" · game cấm ADB: tự tắt thật Gỡ lỗi USB (REAL_ADB_OFF=1)" if REAL_ADB_OFF else " · game cấm ADB: TẮT (REAL_ADB_OFF=0)")' in D_SRC)

sua = load_mod("sua_may_that_0101r1", "realphone/sua-may-that.py")
d_gen = sua.gen_of(D_BYTES)
s_gen = sua.gen_of(SUA_BYTES)
ck("6d. cb-gen ≥ 2027010101/03 · sua-may-that.py VER == '01/01r3' · FILES có GUARD_VER '01.01r3' · MUST đủ 2 hàm mới",
   d_gen >= 2027010101
   and s_gen >= 2027010103
   and sua.VER in ("01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "02/01r3", "03/01r1")
   and any(("windows/realphone.py", "realphone.py", f'GUARD_VER = "{v}"', "cloudphoned") in sua.FILES for v in ("01.01r3", "01.01r4", "02.01r1"))
   and "def adb_off_pkgs(" in sua.MUST["realphone.py"]
   and "def real_adb_off_plan(" in sua.MUST["cloudphoned.py"]
   and all(mk in D_SRC for mk in sua.MUST["cloudphoned.py"])
   and "#        01/01r2 — " in SUA_SRC
   and "#        01/01r1 — 🎮 #151" in SUA_SRC
   and SUA_SRC.index("#        01/01r2 — ") < SUA_SRC.index("#        01/01r1 — ")
   and SUA_SRC.index("#        01/01r1 — ") < SUA_SRC.index("#        31/12r4 — "),
   (d_gen, s_gen, sua.VER))


def is_clean_eol(raw):
    return (not raw.startswith(b"\xef\xbb\xbf")) and raw.count(b"\n") > 0 and raw.count(b"\r\n") in (0, raw.count(b"\n"))


ck("6e. Không lẫn lộn CRLF/LF + UTF-8 không BOM cho real_daemon.py, sua-may-that.py và test mới",
   is_clean_eol(D_BYTES) and is_clean_eol(SUA_BYTES) and is_clean_eol(SELF_BYTES),
   ((D_BYTES.count(b"\n"), D_BYTES.count(b"\r\n")),
    (SUA_BYTES.count(b"\n"), SUA_BYTES.count(b"\r\n")),
    (SELF_BYTES.count(b"\n"), SELF_BYTES.count(b"\r\n"))))

ck("6f. Cô lập Cloud Phone: windows/cloudphoned.py không có real_adb_off_plan",
   "real_adb_off_plan" not in rd("windows", "cloudphoned.py"))

print(f"\nKẾT QUẢ test_0101r1_adb_off_daemon: {OK}/{OK + FAIL} ĐẠT ({FAIL} LỖI)")
sys.exit(1 if FAIL else 0)
