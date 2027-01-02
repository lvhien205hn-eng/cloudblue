# -*- coding: utf-8 -*-
"""01/01r3 · #152–#157 (chỉ máy thật, KHÔNG đụng Cloud Phone):
Kiểm phần realphone.py (ram_on_mode, parse_guard_status, _install_guard, restore_lite, remove_guard),
real_daemon.py (REAL_RAM, real_ram_plan, real_ram_for, real_ram_changed, real_guard_job, vòng canh, banner)
và sua-may-that.py (VER 01/01r3, cb-gen, FILES, MUST, nhật ký).
"""
import ast
import base64
import importlib.util
import os
import re
import sys
import time
import types

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

T0 = time.monotonic()
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")]

import realphone as rp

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


def load_mod(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel_path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def extract_funcs(src, names):
    """Trích mã nguồn các hàm theo tên bằng AST (không chạy cả dịch vụ real_daemon)."""
    tree = ast.parse(src)
    lines = src.splitlines(True)
    wanted = set(names)
    out = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            out.append("".join(lines[node.lineno - 1 : node.end_lineno]))
    return "\n\n".join(out)


def is_clean_eol(raw: bytes) -> bool:
    return (not raw.startswith(b"\xef\xbb\xbf")) and raw.count(b"\n") > 0 and raw.count(b"\r\n") in (0, raw.count(b"\n"))


D_BYTES = rd_bytes("realphone", "real_daemon.py")
RP_BYTES = rd_bytes("windows", "realphone.py")
SUA_BYTES = rd_bytes("realphone", "sua-may-that.py")
D_SRC = D_BYTES.decode("utf-8")
SUA_SRC = SUA_BYTES.decode("utf-8")

# ============================================================================
# 1. rp.ram_on_mode & rp.parse_guard_status
# ============================================================================
print("1. realphone.py — ram_on_mode & parse_guard_status", flush=True)

orig_ram_on = rp.RAM_ON
try:
    rp.RAM_ON = True
    m_on_ok = (
        rp.ram_on_mode(None) == 1
        and rp.ram_on_mode(True) == 1
        and rp.ram_on_mode(False) == 0
        and rp.ram_on_mode(0) == 0
        and rp.ram_on_mode(1) == 1
        and rp.ram_on_mode(2) == 1
        and rp.ram_on_mode(-3) == 0
        and rp.ram_on_mode("abc") == 1
        and rp.ram_on_mode("0") == 0
        and rp.ram_on_mode("1") == 1
    )
    rp.RAM_ON = False
    m_off_ok = (
        rp.ram_on_mode(None) == 0
        and rp.ram_on_mode("abc") == 0
        and rp.ram_on_mode(False) == 0
        and rp.ram_on_mode(True) == 1
        and rp.ram_on_mode(0) == 0
        and rp.ram_on_mode(1) == 1
        and rp.ram_on_mode(2) == 1
    )
finally:
    rp.RAM_ON = orig_ram_on

ck("1a. rp.ram_on_mode: None/True/False/0/1/2/'abc' (cả RAM_ON=True lẫn RAM_ON=False)", m_on_ok and m_off_ok, (m_on_ok, m_off_ok))

st_with = rp.parse_guard_status(
    f'GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=1\nBAT=1\nAOM=0\nAOP=""\nRAMM=1\nRKP="a.b c.d "\nRAO=6\nGUARD_ST\n'
)
st_zero = rp.parse_guard_status(
    f'GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=1\nBAT=1\nRAMM=0\nRKP=""\nRAO=0\nGUARD_ST\n'
)
st_without = rp.parse_guard_status("GUARD_OK\ncbguard 01.01r2\nPCT=85\nNBP=60\nPG=1\nBAT=1\nGUARD_ST\n")
ck(
    "1b. rp.parse_guard_status: có dòng RAMM=/RKP='a.b c.d '/RAO=6 → ram=1, rkp='a.b c.d', rao=6; RAMM=0/RAO=0 → 0; không có → không thêm khoá",
    st_with.get("ram") == 1
    and st_with.get("rkp") == "a.b c.d"
    and st_with.get("rao") == 6
    and st_zero.get("ram") == 0
    and st_zero.get("rkp") == ""
    and st_zero.get("rao") == 0
    and "ram" not in st_without
    and "rkp" not in st_without
    and "rao" not in st_without,
    (st_with, st_zero, st_without),
)

# ============================================================================
# 2. Dev._install_guard với sh giả
# ============================================================================
print("2. realphone.py — Dev._install_guard (RAMM/RKP, RAM_ON=False, lệnh dừng)", flush=True)


def sim_install(cur_ram, cur_rkp, dev_ram, dev_keep=(), cur_ver=None, cur_rao=4, dev_gb=None):
    cmds = []
    chunks = {}
    written_body = [""]
    cur = [cur_ram, cur_rkp, cur_ver or rp.GUARD_VER, cur_rao]

    def extract_b64(cmd):
        m1 = re.search(r"echo ([A-Za-z0-9+/=]+) \| base64 -d", cmd)
        if m1:
            return base64.b64decode(m1.group(1)).decode("utf-8")
        m2 = re.search(r"\{ cat ([^;]+); rm -f [^}]+\} \| base64 -d", cmd)
        if m2:
            return base64.b64decode(chunks.get(m2.group(1), "")).decode("utf-8")
        return ""

    def sh(cmd, timeout=30):
        cmds.append(cmd)
        if "su -c id" in cmd:
            return 0, "uid=0(root)"
        m_up = re.search(r"printf %s ([A-Za-z0-9+/=]+) (>>|>) (\S+) && echo UP_OK", cmd)
        if m_up:
            data, op, path = m_up.group(1), m_up.group(2), m_up.group(3)
            chunks[path] = (chunks.get(path, "") + data) if op == ">>" else data
            return 0, "UP_OK\n"
        if "GUARD_ST" in cmd:
            return 0, (
                f"GUARD_OK\ncbguard {cur[2]}\nPCT=85\nNBP=60\nPG=1\nBAT=1\n"
                f'AOM=0\nAOP=""\nRAMM={cur[0]}\nRKP="{cur[1]}"\nRAO={cur[3]}\nGUARD_ST\n'
            )
        if "GW_OK" in cmd:
            body = extract_b64(cmd)
            written_body[0] = body
            mr = re.search(r"^RAMM=(\d+)$", body, re.M)
            mk = re.search(r'^RKP="([^"]*)"$', body, re.M)
            mo = re.search(r"^RAO=(\d+)$", body, re.M)
            cur[0] = int(mr.group(1)) if mr else 0
            cur[1] = mk.group(1) if mk else ""
            cur[2] = rp.GUARD_VER
            cur[3] = int(mo.group(1)) if mo else 0
            return 0, "GW_OK\n"
        return 0, ""

    dev = rp.Dev(sh, model="SM-G965F", log=lambda *a: None)
    dev._root = True
    dev.ram_on = dev_ram
    dev.ram_keep = dev_keep
    dev.ram_gb = dev_gb
    ok = dev._install_guard(85, "SM-G965F", 60, True, 1)
    return ok, written_body[0], cmds


ok_same, wb_same, cmds_same = sim_install(1, "com.keep.a", 1, ("com.keep.a",))
gs_cmd = next((c for c in cmds_same if "GUARD_ST" in c), "")
ck(
    "2a. Đúng bản + đúng RAMM/RKP/RAO → không cài lại; guard_status có grep ^RAMM=, ^RKP= và ^RAO=",
    ok_same
    and wb_same == ""
    and ('grep -m1 \\"^RAMM=\\"' in gs_cmd or 'grep -m1 "^RAMM="' in gs_cmd)
    and ('grep -m1 \\"^RKP=\\"' in gs_cmd or 'grep -m1 "^RKP="' in gs_cmd)
    and ('grep -m1 \\"^RAO=\\"' in gs_cmd or 'grep -m1 "^RAO="' in gs_cmd),
    (ok_same, bool(wb_same), gs_cmd),
)

ok_off, wb_off, cmds_off = sim_install(1, "", 0, ())
stop_cmd = next((c for c in cmds_off if "setsid sh" in c and rp.GUARD_DEV in c), "")
ck(
    "2b. ram_on=0 trong khi máy đang RAMM=1 → cài lại, nội dung giải mã base64 có RAMM=0; lệnh dừng bản cũ có cbguard.rpid và không kill -9",
    ok_off
    and wb_off != ""
    and re.search(r"^RAMM=0$", wb_off, re.M) is not None
    and rp.GUARD_RPID in stop_cmd
    and "kill -9" not in stop_cmd,
    (ok_off, bool(wb_off), stop_cmd),
)

ok_rkp, wb_rkp, _ = sim_install(1, "com.old.pkg", 1, ("com.keep.a", "com.keep.b", "bad;rm"))
ck(
    "2c. ram_keep đổi → cài lại có RKP mới (đã lọc tên bẩn)",
    ok_rkp
    and wb_rkp != ""
    and re.search(r"^RAMM=1$", wb_rkp, re.M) is not None
    and re.search(r'^RKP="com\.keep\.a com\.keep\.b"$', wb_rkp, re.M) is not None,
    (ok_rkp, re.findall(r"^(?:RAMM|RKP)=.*$", wb_rkp, re.M)),
)

ok_none_same, wb_none_same, _ = sim_install(0, "com.keep.old", None, ("com.ignored.new",), cur_rao=0)
ok_none_upg, wb_none_upg, _ = sim_install(0, "com.keep.old", None, ("com.ignored.new",), cur_ver="01.01r2", cur_rao=0)
ok_rao_chg, wb_rao_chg, _ = sim_install(1, "", 1, (), cur_rao=4, dev_gb=6)
ck(
    "2d. ram_on=None → giữ nguyên RAMM/RKP đang có (đúng bản không cài lại; nâng bản vẫn giữ nguyên RAMM/RKP cũ); ram_gb đổi → cài lại RAO mới",
    ok_none_same
    and wb_none_same == ""
    and ok_none_upg
    and wb_none_upg != ""
    and re.search(r"^RAMM=0$", wb_none_upg, re.M) is not None
    and re.search(r'^RKP="com\.keep\.old"$', wb_none_upg, re.M) is not None
    and ok_rao_chg
    and wb_rao_chg != ""
    and re.search(r"^RAO=6$", wb_rao_chg, re.M) is not None,
    (ok_none_same, bool(wb_none_same), ok_none_upg, re.findall(r"^(?:RAMM|RKP|RAO)=.*$", wb_rao_chg, re.M)),
)

try:
    rp.RAM_ON = False
    ok_glob_off, wb_glob_off, _ = sim_install(1, "", 1, ())
finally:
    rp.RAM_ON = orig_ram_on
ck(
    "2e. rp.RAM_ON=False → luôn cài với RAMM=0 kể cả khi dev.ram_on=1",
    ok_glob_off and wb_glob_off != "" and re.search(r"^RAMM=0$", wb_glob_off, re.M) is not None,
    (ok_glob_off, re.findall(r"^RAMM=.*$", wb_glob_off, re.M)),
)

# ============================================================================
# 3. Dev.restore_lite & Dev.remove_guard
# ============================================================================
print("3. realphone.py — Dev.restore_lite & Dev.remove_guard", flush=True)

d_pkgs = [f"com.fake.dis{i}" for i in range(30)]
u_pkgs = [f"com.fake.uni{i}" for i in range(3)]
dirty_lines = ["d:bad;rm -rf", "x:abc", "u:$(id)", "d:nodot", "d:com.ok.a;reboot", ""]
lite_blob = "\n".join([f"d:{p}" for p in d_pkgs] + [f"u:{p}" for p in u_pkgs] + dirty_lines) + "\n"


def run_restore_lite(cat_out, fail_batch_idx=None):
    cmds = []
    batch_n = [0]

    def sh(cmd, timeout=40):
        cmds.append(cmd)
        if f"cat {rp.GUARD_LITE}" in cmd:
            return 0, cat_out
        if "RL_OK" in cmd:
            idx = batch_n[0]
            batch_n[0] += 1
            if fail_batch_idx is not None and idx == fail_batch_idx:
                return 1, "ERR\n"
            return 0, "RL_OK\n"
        return 0, ""

    dv = rp.Dev(sh, model="SM-G965F", log=lambda *a: None)
    dv._root = True
    n = dv.restore_lite()
    return n, cmds


n_ok_rl, cmds_ok_rl = run_restore_lite(lite_blob)
batch_cmds = [c for c in cmds_ok_rl if "RL_OK" in c]
d_batches = [c for c in batch_cmds if "pm enable --user 0" in c]
u_batches = [c for c in batch_cmds if "cmd package install-existing --user 0" in c]
rm_lite_cmds = [c for c in cmds_ok_rl if "rm -f" in c and rp.GUARD_LITE in c]


def extract_for_pkgs(cmd):
    m = re.search(r"for p in ([^;]+);", cmd)
    return m.group(1).split() if m else []


d_sent = [p for c in d_batches for p in extract_for_pkgs(c)]
u_sent = [p for c in u_batches for p in extract_for_pkgs(c)]
max_batch_sz = max((len(extract_for_pkgs(c)) for c in batch_cmds), default=0)
all_batch_str = "\n".join(batch_cmds)
no_dirty = not any(tok in all_batch_str for tok in ("bad", "rm -rf", "x:abc", "abc", "$(id)", "nodot", "reboot"))

ck(
    "3a. restore_lite: 30 d: + 3 u: + dòng bẩn → chia đúng nhóm ≤ 12 (3 nhóm d:, 1 nhóm u:), không lọt gói bẩn, trả 33, xoá sổ khi mọi nhóm RL_OK",
    n_ok_rl == 33
    and len(d_batches) == 3
    and len(u_batches) == 1
    and max_batch_sz <= 12
    and d_sent == d_pkgs
    and u_sent == u_pkgs
    and no_dirty
    and len(rm_lite_cmds) == 1,
    (n_ok_rl, len(d_batches), len(u_batches), max_batch_sz, no_dirty, len(rm_lite_cmds)),
)

n_fail_rl, cmds_fail_rl = run_restore_lite(lite_blob, fail_batch_idx=1)
rm_when_fail = [c for c in cmds_fail_rl if "rm -f" in c and rp.GUARD_LITE in c]
ck(
    "3b. restore_lite: 1 nhóm hỏng (thiếu RL_OK) → không xoá sổ GUARD_LITE",
    len(rm_when_fail) == 0,
    rm_when_fail,
)

n_empty_rl, cmds_empty_rl = run_restore_lite("")
ck(
    "3c. restore_lite: không có sổ → trả 0 và chỉ gọi đúng 1 lệnh (cat)",
    n_empty_rl == 0 and len(cmds_empty_rl) == 1,
    (n_empty_rl, cmds_empty_rl),
)

# 3d: remove_guard gọi restore_lite và dùng kịch bản RAMM=0
rm_cmds = []
rm_chunks = {}
rl_called = [0]


def sh_rm(cmd, timeout=30):
    rm_cmds.append(cmd)
    if "su -c id" in cmd:
        return 0, "uid=0(root)"
    m_up = re.search(r"printf %s ([A-Za-z0-9+/=]+) (>>|>) (\S+) && echo UP_OK", cmd)
    if m_up:
        data, op, path = m_up.group(1), m_up.group(2), m_up.group(3)
        rm_chunks[path] = (rm_chunks.get(path, "") + data) if op == ">>" else data
        return 0, "UP_OK\n"
    if "GR_OK" in cmd:
        return 0, "GR_OK\n"
    if "KR_OK" in cmd:
        return 0, "KR_OK\n"
    if f"cat {rp.GUARD_LITE}" in cmd:
        return 0, ""
    return 0, ""


dv_rm = rp.Dev(sh_rm, model="SM-G965F", log=lambda *a: None)
dv_rm._root = True
orig_restore = dv_rm.restore_lite


def spy_restore():
    rl_called[0] += 1
    return orig_restore()


dv_rm.restore_lite = spy_restore
ok_rm = dv_rm.remove_guard()
rm_line = next((c for c in rm_cmds if "GR_OK" in c), "")
m1 = re.search(r"echo ([A-Za-z0-9+/=]+) \| base64 -d", rm_line)
m2 = re.search(r"\{ cat ([^;]+); rm -f [^}]+\} \| base64 -d", rm_line)
rm_body = (
    base64.b64decode(m1.group(1)).decode("utf-8")
    if m1
    else base64.b64decode(rm_chunks.get(m2.group(1), "")).decode("utf-8") if m2 else ""
)
ck(
    "3d. remove_guard: gọi restore_lite, dùng kịch bản RAMM=0, dừng GUARD_RPID (không kill -9), trả cbguard.sq & xoá tệp dấu RAM",
    ok_rm
    and rl_called[0] == 1
    and re.search(r"^RAMM=0$", rm_body, re.M) is not None
    and rp.GUARD_RPID in rm_line
    and rp.GUARD_RAMBOOT in rm_line
    and f"swapoff {rp.GUARD_RAMSW}" in rm_line
    and rp.GUARD_RAMSW in rm_line
    and "cbguard.sw" in rm_line
    and "cbguard.sq" in rm_line
    and "cbguard.rv" in rm_line
    and "cbguard.rc" in rm_line
    and "cbguard.rs" in rm_line
    and "cbguard.rb" in rm_line
    and "kill -9" not in rm_line,
    (ok_rm, rl_called[0], re.findall(r"^RAMM=.*$", rm_body, re.M), rm_line[:240]),
)

# ============================================================================
# 4. real_daemon.py — REAL_RAM, real_ram_plan, real_ram_for, real_ram_changed, real_guard_job
# ============================================================================
print("4. real_daemon.py — REAL_RAM, real_ram_plan/for/changed & real_guard_job", flush=True)

cfg_seg = D_SRC[D_SRC.index("REAL_PERF_PCT = ") : D_SRC.index("AUTO_ROOT = ")]


def eval_ram_cfg(auto=True, ram_val=None):
    fake_rp = types.SimpleNamespace(
        GUARD_ON=False, PERF_PCT=0, NOBAT_PCT=0, PAGE_LOCK=False, BAT_FULL=0, MUTE_ON=False, RAM_ON=False
    )
    ns = {
        "_f": lambda k, d: ram_val if (k == "REAL_RAM" and ram_val is not None) else d,
        "REAL_ON": True,
        "REAL_AUTO": auto,
        "REAL_GUARD": True,
        "CFG": {},
        "realphone": fake_rp,
    }
    exec(cfg_seg, ns)
    return ns["REAL_RAM"], fake_rp.RAM_ON


ck(
    "4a. REAL_RAM mặc định True (gán realphone.RAM_ON=True); REAL_RAM=0 hoặc REAL_AUTO=False → False",
    eval_ram_cfg() == (True, True)
    and eval_ram_cfg(ram_val=0) == (False, False)
    and eval_ram_cfg(auto=False) == (False, False),
    (eval_ram_cfg(), eval_ram_cfg(ram_val=0), eval_ram_cfg(auto=False)),
)

RAM_CODE = extract_funcs(D_SRC, ("real_ram_plan", "real_ram_for", "real_ram_changed"))


def make_ram_env(settings_data=None, rp_mod=None, ram_on=True, rl=None):
    ns = {
        "realphone": rp if rp_mod is None else rp_mod,
        "REAL_RAM": ram_on,
        "_rl": {} if rl is None else rl,
        "_real_settings_data": lambda force=False: settings_data,
    }
    exec(RAM_CODE, ns)
    return ns


G_ram = make_ram_env(settings_data={"ok": 1})
rplan = G_ram["real_ram_plan"]

ck(
    "4b. real_ram_plan: bộ 3 (mode, keep, gb) — mặc định/raw sai kiểu, on=False, off, mode 0/1/2/bool, keep, swap_gb thiếu/0/6/99/'x'",
    rplan(None, "dev-1", True) == (1, "", 4)
    and rplan({}, "dev-1", True) == (1, "", 4)
    and rplan("chuoi-la", "dev-1", True) == (1, "", 4)
    and rplan(["list-la"], "dev-1", True) == (1, "", 4)
    and rplan({"mode": 1, "keep": ["com.a.one"]}, "dev-1", False) == (0, "", 0)
    and rplan(None, "dev-1", False) == (0, "", 0)
    and rplan({"mode": 1, "off": ["dev-1"]}, "dev-1", True) == (0, "", 0)
    and rplan({"mode": 1, "off": [42]}, "42", True) == (0, "", 0)
    and rplan({"mode": 0, "keep": ["com.a.one"], "swap_gb": 6}, "dev-1", True) == (0, "", 0)
    and rplan({"mode": -2}, "dev-1", True) == (0, "", 0)
    and rplan({"mode": False}, "dev-1", True) == (0, "", 0)
    and rplan({"mode": True, "keep": ("com.a.one",)}, "dev-1", True) == (1, "com.a.one", 4)
    and rplan({"mode": 2, "keep": ["com.a.one", "bad;rm", "com.a.one", "com.b.two"]}, "dev-1", True)
    == (1, "com.a.one com.b.two", 4)
    and rplan({"mode": "sai-kieu", "keep": ["com.ok.pkg"]}, "dev-1", True) == (1, "com.ok.pkg", 4)
    and rplan({"mode": 1, "keep": "com.str.ignored"}, "dev-1", True) == (1, "", 4)
    and rplan({"mode": 1, "swap_gb": 0}, "dev-1", True) == (1, "", 0)
    and rplan({"mode": 1, "swap_gb": 6}, "dev-1", True) == (1, "", 6)
    and rplan({"mode": 1, "swap_gb": 99}, "dev-1", True) == (1, "", 8)
    and rplan({"mode": 1, "swap_gb": "x"}, "dev-1", True) == (1, "", 4)
    and make_ram_env(rp_mod=types.SimpleNamespace(adb_off_pkgs=rp.adb_off_pkgs))["real_ram_plan"]({"mode": 1, "swap_gb": 6}, "dev-1", True) == (1, "", 4),
    (
        rplan(None, "dev-1", True),
        rplan({"mode": 1, "off": [42]}, "42", True),
        rplan({"mode": 2, "keep": ["com.a.one", "bad;rm", "com.b.two"]}, "dev-1", True),
        rplan({"mode": 1, "swap_gb": 0}, "dev-1", True),
        rplan({"mode": 1, "swap_gb": 6}, "dev-1", True),
        rplan({"mode": 1, "swap_gb": 99}, "dev-1", True),
        rplan({"mode": 1, "swap_gb": "x"}, "dev-1", True),
    ),
)

ck(
    "4c. real_ram_for: chưa đọc được settings ({} / None / list) → None; đọc được → đúng bộ 3 theo id máy & swap_gb",
    make_ram_env(settings_data={})["real_ram_for"]({"id": "d1"}) is None
    and make_ram_env(settings_data=None)["real_ram_for"]({"id": "d1"}) is None
    and make_ram_env(settings_data=["bad"])["real_ram_for"]({"id": "d1"}) is None
    and make_ram_env(settings_data={"real_ram": {"mode": 1, "keep": ["com.a.b"], "off": ["d2"], "swap_gb": 6}})["real_ram_for"](
        {"id": "d1"}
    )
    == (1, "com.a.b", 6)
    and make_ram_env(settings_data={"real_ram": {"mode": 1, "keep": ["com.a.b"], "off": ["d2"]}})["real_ram_for"](
        {"id": "d2"}
    )
    == (0, "", 0),
)

st_box = {"data": {"real_ram": {"mode": 1, "keep": ["com.k.one"]}}}
G_rchg = make_ram_env(rl={"ram_done": {"SR1": (1, "com.k.one", 4)}})
G_rchg["_real_settings_data"] = lambda force=False: st_box["data"]
rc_same = G_rchg["real_ram_changed"]({"id": "d1"}, "SR1")
rc_unseen = G_rchg["real_ram_changed"]({"id": "d1"}, "SR_NEW")
st_box["data"] = {"real_ram": {"mode": 1, "keep": ["com.k.one"], "swap_gb": 6}}
rc_gb_diff = G_rchg["real_ram_changed"]({"id": "d1"}, "SR1")
st_box["data"] = {"real_ram": {"mode": 0}}
rc_diff = G_rchg["real_ram_changed"]({"id": "d1"}, "SR1")
st_box["data"] = {}
rc_empty = G_rchg["real_ram_changed"]({"id": "d1"}, "SR1")
G_rchg["_real_settings_data"] = lambda force=False: (_ for _ in ()).throw(RuntimeError("boom"))
rc_err = G_rchg["real_ram_changed"]({"id": "d1"}, "SR1")
ck(
    "4d. real_ram_changed: không đổi → False · chưa kiểm → False · đổi swap_gb/mode → True · web rỗng → False · lỗi → False",
    rc_same is False and rc_unseen is False and rc_gb_diff is True and rc_diff is True and rc_empty is False and rc_err is False,
    (rc_same, rc_unseen, rc_gb_diff, rc_diff, rc_empty, rc_err),
)

GUARD_JOB_CODE = extract_funcs(D_SRC, ("real_guard_job",))


def run_guard_job(ram_fn, install_ok=True):
    seen_before = []

    class FakeDev:
        def __init__(self):
            self.adb_off = None
            self.adb_off_pkgs = ""
            self.ram_on = None
            self.ram_keep = ""
            self.ram_gb = None
            self.last_guard = None

        def install_guard(self):
            seen_before.append((self.ram_on, self.ram_keep, self.ram_gb))
            return install_ok

    dv = FakeDev()
    rl = {}
    ns = {
        "_rl": rl,
        "real_devobj": lambda sr: dv,
        "real_adb_off_for": lambda d: None,
        "real_ram_for": ram_fn,
        "real_win_heal": lambda d, sr: None,
        "real_clone_heal": lambda d, sr: None,
        "real_short": lambda sr: sr[-4:],
        "_real_power_publish": lambda d, sr, st: None,
        "print": lambda *a, **k: None,
    }
    exec(GUARD_JOB_CODE, ns)
    ok = ns["real_guard_job"]({"id": "d1"}, "SR_RAM_1")
    return ok, dv, rl, seen_before


j_ok, j_dv, j_rl, j_bef = run_guard_job(lambda d: (1, "com.keep.x", 6), install_ok=True)
j_fail, _, j_rl_f, j_bef_f = run_guard_job(lambda d: (0, "", 0), install_ok=False)
j_err, _, j_rl_e, j_bef_e = run_guard_job(lambda d: (_ for _ in ()).throw(ValueError("bad")), install_ok=True)
ck(
    "4e. real_guard_job: đặt dv.ram_on / dv.ram_keep / dv.ram_gb TRƯỚC install_guard, ghi _rl['ram_done'] khi ok, không ghi khi lỗi / ném ngoại lệ",
    j_ok is True
    and j_bef == [(1, "com.keep.x", 6)]
    and j_rl.get("ram_done", {}).get("SR_RAM_1") == (1, "com.keep.x", 6)
    and j_fail is False
    and j_bef_f == [(0, "", 0)]
    and "SR_RAM_1" not in (j_rl_f.get("ram_done") or {})
    and j_err is True
    and j_bef_e == [(None, "", None)]
    and "SR_RAM_1" not in (j_rl_e.get("ram_done") or {}),
    (j_ok, j_bef, j_rl, j_fail, j_rl_f, j_err, j_bef_e),
)

ck(
    "4f. Vòng canh cbguard có real_ram_changed(d, sr) và banner khởi động có REAL_RAM=1 / REAL_RAM=0",
    "(60 if (real_adb_off_changed(d, sr) or real_ram_changed(d, sr)) else 600)" in D_SRC
    and "giữ RAM trống: BẬT (S9/S9+, REAL_RAM=1)" in D_SRC
    and "giữ RAM trống: TẮT (REAL_RAM=0)" in D_SRC,
)

# ============================================================================
# 5. sua-may-that.py: VER, cb-gen, FILES, MUST, nhật ký & chuẩn EOL/UTF-8
# ============================================================================
print("5. sua-may-that.py — VER, cb-gen, FILES, MUST & chuẩn tệp", flush=True)

sua = load_mod("sua_may_that_0101r3", "realphone/sua-may-that.py")
sua_gen = sua.gen_of(SUA_BYTES)
rp_gen = sua.gen_of(RP_BYTES)
rp_files_entry = next((x for x in sua.FILES if x[0] == "windows/realphone.py"), None)

ck(
    "5a. sua-may-that.py: VER == '01/01r3', cb-gen ≥ 2027010103, FILES có 'GUARD_VER = \"01.01r3\"', MUST có ram_on_mode / restore_lite / real_ram_plan",
    sua.VER in ("01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "02/01r3", "03/01r1")
    and sua_gen >= 2027010103
    and rp_gen >= 2027010103
    and rp_files_entry is not None
    and rp_files_entry[2] in ('GUARD_VER = "01.01r3"', 'GUARD_VER = "01.01r4"', 'GUARD_VER = "02.01r1"')
    and "ram_ao() {" in sua.MUST["realphone.py"]
    and "def ram_on_mode(" in sua.MUST["realphone.py"]
    and "def restore_lite(" in sua.MUST["realphone.py"]
    and "ram_squeeze() {" in sua.MUST["realphone.py"]
    and "def real_ram_plan(" in sua.MUST["cloudphoned.py"]
    and "#        01/01r3 — " in SUA_SRC
    and "#        01/01r2 — " in SUA_SRC
    and SUA_SRC.index("#        01/01r3 — ") < SUA_SRC.index("#        01/01r2 — "),
    (sua.VER, sua_gen, rp_gen, rp_files_entry),
)

self_b = rd_bytes(".github", "win-check", "test_0101r3_ram_daemon.py")
ram_t_b = rd_bytes(".github", "win-check", "test_0101r3_ram.py")
ck(
    "5b. UTF-8 không BOM, xuống dòng LF sạch cho 2 file kiểm mới và không lẫn lộn EOL cho realphone / real_daemon / sua-may-that",
    not self_b.startswith(b"\xef\xbb\xbf")
    and b"\r\n" not in self_b
    and not ram_t_b.startswith(b"\xef\xbb\xbf")
    and b"\r\n" not in ram_t_b
    and is_clean_eol(RP_BYTES)
    and is_clean_eol(D_BYTES)
    and is_clean_eol(SUA_BYTES),
)

dt = time.monotonic() - T0
print(f"\nKẾT QUẢ test_0101r3_ram_daemon: {OK}/{OK + FAIL} ĐẠT ({FAIL} LỖI) · {dt:.2f}s", flush=True)
sys.exit(1 if FAIL else 0)
