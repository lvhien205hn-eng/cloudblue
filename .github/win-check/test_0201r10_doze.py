# -*- coding: utf-8 -*-
"""02/01r10 · #185 — Kiểm thử luồng canh riêng 3 giây gỡ ép ngủ sâu (force-idle) cho máy thật trống đang có người mở xem.
Chạy ngoại tuyến (Windows & Linux, không cần mạng, không gọi adb thật):
    python -X utf8 .github/win-check/test_0201r10_doze.py
"""
import ast
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

OK = [0, 0]
BAD = []


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        BAD.append(name)
        print("  ✗", name, "→", str(extra)[:500], flush=True)


def extract_funcs(src, names):
    tree = ast.parse(src)
    wanted = set(names)
    out = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            seg = ast.get_source_segment(src, node)
            if seg:
                out.append(seg)
    return "\n\n".join(out)


def load_mod(name, relpath):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, relpath))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def make_env(daemon_src, view_f):
    code = extract_funcs(daemon_src, ("_real_sleep", "_real_undoze", "real_undoze_tick", "_real_undoze_loop"))
    state = {
        "adb_calls": [],
        "adb_out": "F=false\n",
        "busy": set(),
        "viewed": set(),
        "slept_calls": [],
        "undoze_override": None,
    }

    class FakeDev:
        def __init__(self, sr):
            self.sr = sr

        def sleep(self):
            state["slept_calls"].append(self.sr)

    def fake_adb(sr, *args, timeout=20):
        state["adb_calls"].append((sr, args, timeout))
        out = state["adb_out"](sr, args) if callable(state["adb_out"]) else state["adb_out"]
        return (0, out, "")

    ns = {
        "json": json,
        "time": time,
        "threading": threading,
        "REAL_VIEW_F": view_f,
        "_rl": {"slept": set(), "rong": set()},
        "_ng": {"park": False},
        "real_adb": fake_adb,
        "_real_ext_busy": lambda sr: "rom" if sr in state["busy"] else "",
        "_real_viewed": lambda sr, grace=300, path=None: sr in state["viewed"],
        "real_devobj": lambda sr: FakeDev(sr),
    }
    exec(compile(code, "real_daemon_0201r10", "exec"), ns)
    return ns, state


def write_viewers(path, data):
    with open(path, "w", encoding="utf-8") as f:
        if isinstance(data, str):
            f.write(data)
        else:
            json.dump(data, f)


def main():
    daemon_path = os.path.join(ROOT, "realphone", "real_daemon.py")
    daemon_raw = open(daemon_path, "rb").read()
    daemon_src = daemon_raw.decode("utf-8")

    tmp = tempfile.mkdtemp(prefix="cb_0201r10_doze_")
    try:
        vf = os.path.join(tmp, "viewers.json")

        # ------------------------------------------------------------------
        # 1. _real_undoze(sr)
        # ------------------------------------------------------------------
        print("== 1) _real_undoze(sr) ==", flush=True)
        ns, st = make_env(daemon_src, vf)

        st["adb_out"] = "F=false\n"
        r_ok = ns["_real_undoze"]("SR_A")
        joined = " ".join(str(a) for _, args, _ in st["adb_calls"] for a in args)
        ck(
            "1a. _real_undoze gọi đúng lệnh (deviceidle unforce + deviceidle disable) và trả True khi máy in F=false",
            r_ok is True
            and len(st["adb_calls"]) == 1
            and st["adb_calls"][0][0] == "SR_A"
            and "deviceidle unforce" in joined
            and "deviceidle disable" in joined
            and "force-idle" not in joined,
            (r_ok, st["adb_calls"]),
        )

        st["adb_out"] = "F=true\n"
        r_true = ns["_real_undoze"]("SR_A")
        st["adb_out"] = ""
        r_empty = ns["_real_undoze"]("SR_A")
        ck(
            "1b. _real_undoze trả False khi máy in F=true hoặc chữ rỗng",
            r_true is False and r_empty is False,
            (r_true, r_empty),
        )

        # ------------------------------------------------------------------
        # 2. real_undoze_tick: máy trống đang xem
        # ------------------------------------------------------------------
        print("== 2) real_undoze_tick: máy trống đang xem ==", flush=True)
        ns, st = make_env(daemon_src, vf)
        ns["_rl"]["rong"] = {"SR_EMPTY"}
        ns["_rl"]["slept"] = {"SR_EMPTY"}
        write_viewers(vf, {"real": {"SR_EMPTY": 990.0}})
        ran = []
        sent1 = ns["real_undoze_tick"](now_t=1000.0, view_f=vf, spawn=lambda fn: (ran.append(1), fn()))
        sent2 = ns["real_undoze_tick"](now_t=1020.0, view_f=vf, spawn=lambda fn: (ran.append(2), fn()))
        ck(
            "2a. Máy trống đang xem → giao gỡ đúng 1 lần, lần sau không giao nữa, bỏ tên khỏi slept",
            sent1 == ["SR_EMPTY"]
            and sent2 == []
            and len(ran) == 1
            and "SR_EMPTY" not in ns["_rl"]["slept"]
            and "SR_EMPTY" in ns["_rl"]["undoze"],
            (sent1, sent2, ran, ns["_rl"]),
        )

        # ------------------------------------------------------------------
        # 3. Các trường hợp bỏ qua: >= 45s, máy thuê (ngoài rong), công cụ ROM bận
        # ------------------------------------------------------------------
        print("== 3) real_undoze_tick: điều kiện bỏ qua ==", flush=True)
        ns, st = make_env(daemon_src, vf)
        ns["_rl"]["rong"] = {"SR_OLD", "SR_EXACT45", "SR_BUSY"}
        st["busy"].add("SR_BUSY")
        write_viewers(vf, {
            "real": {
                "SR_OLD": 900.0,        # 100s trước
                "SR_EXACT45": 955.0,    # đúng 45s trước
                "SR_RENTED": 999.0,     # đang thuê (không có trong rong)
                "SR_BUSY": 999.0,       # công cụ ROM đang bận
            }
        })
        ran = []
        sent = ns["real_undoze_tick"](now_t=1000.0, view_f=vf, spawn=lambda fn: (ran.append(1), fn()))
        ck(
            "3a. Không ai xem ≥ 45s / máy ngoài 'rong' (khách thuê) / công cụ ROM bận → không giao",
            sent == [] and ran == [] and not st["adb_calls"],
            (sent, ran, st["adb_calls"]),
        )

        # ------------------------------------------------------------------
        # 4. Gỡ hỏng (trả False / ném lỗi) → 15 giây sau mới thử lại
        # ------------------------------------------------------------------
        print("== 4) real_undoze_tick: gỡ hỏng & giãn 15 giây ==", flush=True)
        ns, st = make_env(daemon_src, vf)
        ns["_rl"]["rong"] = {"SR_FAIL", "SR_ERR"}
        write_viewers(vf, {"real": {"SR_FAIL": 1000.0, "SR_ERR": 1000.0}})

        orig_undoze = ns["_real_undoze"]
        mode = {"fail": "false", "err": "raise", "calls": []}

        def fake_undoze(sr):
            mode["calls"].append(sr)
            if sr == "SR_FAIL":
                return mode["fail"] == "ok"
            if mode["err"] == "raise":
                raise RuntimeError("adb timeout")
            return True

        ns["_real_undoze"] = fake_undoze
        s_t0 = ns["real_undoze_tick"](now_t=1000.0, view_f=vf, spawn=lambda fn: fn())
        s_t5 = ns["real_undoze_tick"](now_t=1005.0, view_f=vf, spawn=lambda fn: fn())
        s_t14 = ns["real_undoze_tick"](now_t=1014.9, view_f=vf, spawn=lambda fn: fn())
        mode["fail"] = "ok"
        mode["err"] = "ok"
        s_t15 = ns["real_undoze_tick"](now_t=1015.0, view_f=vf, spawn=lambda fn: fn())
        s_t40 = ns["real_undoze_tick"](now_t=1040.0, view_f=vf, spawn=lambda fn: fn())
        ns["_real_undoze"] = orig_undoze
        ck(
            "4a. Gỡ hỏng (False / ném lỗi) → nuốt lỗi, trước 15s không thử lại, đủ 15s thử lại và dừng khi đạt",
            set(s_t0) == {"SR_FAIL", "SR_ERR"}
            and s_t5 == []
            and s_t14 == []
            and set(s_t15) == {"SR_FAIL", "SR_ERR"}
            and s_t40 == []
            and {"SR_FAIL", "SR_ERR"}.issubset(ns["_rl"]["undoze"]),
            (s_t0, s_t5, s_t14, s_t15, s_t40, ns["_rl"]["undoze"]),
        )

        # ------------------------------------------------------------------
        # 5. _real_sleep tương tác với dấu undoze
        # ------------------------------------------------------------------
        print("== 5) _real_sleep và lần xem sau ==", flush=True)
        ns, st = make_env(daemon_src, vf)
        ns["_rl"]["rong"] = {"SR_S"}
        ns["_rl"]["slept"] = {"SR_S"}
        write_viewers(vf, {"real": {"SR_S": 1000.0}})
        ns["real_undoze_tick"](now_t=1000.0, view_f=vf, spawn=lambda fn: fn())

        # 5a. Đang có người xem → _real_sleep không ngủ, không bỏ dấu undoze
        st["viewed"].add("SR_S")
        r_slp_view = ns["_real_sleep"]("SR_S")
        ck(
            "5a. _real_sleep khi đang có người xem → không ngủ, không bỏ dấu undoze",
            r_slp_view is False
            and st["slept_calls"] == []
            and "SR_S" in ns["_rl"]["undoze"],
            (r_slp_view, st["slept_calls"], ns["_rl"]),
        )

        # 5b. Hết người xem → _real_sleep ngủ thật, bỏ dấu undoze → lần xem sau giao gỡ lại
        st["viewed"].discard("SR_S")
        r_slp_ok = ns["_real_sleep"]("SR_S")
        write_viewers(vf, {"real": {"SR_S": 1020.0}})
        sent_again = ns["real_undoze_tick"](now_t=1025.0, view_f=vf, spawn=lambda fn: fn())
        ck(
            "5b. _real_sleep xong → gọi .sleep(), bỏ dấu undoze → lần xem sau giao gỡ lại",
            r_slp_ok is True
            and st["slept_calls"] == ["SR_S"]
            and sent_again == ["SR_S"]
            and "SR_S" not in ns["_rl"]["slept"]
            and "SR_S" in ns["_rl"]["undoze"],
            (r_slp_ok, st["slept_calls"], sent_again, ns["_rl"]),
        )

        # ------------------------------------------------------------------
        # 6. viewers.json thiếu / hỏng / mốc là chữ
        # ------------------------------------------------------------------
        print("== 6) viewers.json thiếu / hỏng / mốc là chữ ==", flush=True)
        ns, st = make_env(daemon_src, vf)
        ns["_rl"]["rong"] = {"SR_BAD", "SR_OK"}

        missing_f = os.path.join(tmp, "khong_ton_tai.json")
        r_miss = ns["real_undoze_tick"](now_t=1000.0, view_f=missing_f, spawn=lambda fn: fn())

        write_viewers(vf, "{json_hong")
        r_badjson = ns["real_undoze_tick"](now_t=1000.0, view_f=vf, spawn=lambda fn: fn())

        write_viewers(vf, {"real": "khong-phai-dict"})
        r_badtype = ns["real_undoze_tick"](now_t=1000.0, view_f=vf, spawn=lambda fn: fn())

        write_viewers(vf, {"real": {"SR_BAD": "khong_phai_so", "SR_OK": 995.0}})
        r_mixed = ns["real_undoze_tick"](now_t=1000.0, view_f=vf, spawn=lambda fn: fn())
        ck(
            "6a. viewers.json thiếu / hỏng / sai kiểu trả []; mốc là chữ bỏ qua không ném lỗi",
            r_miss == []
            and r_badjson == []
            and r_badtype == []
            and r_mixed == ["SR_OK"],
            (r_miss, r_badjson, r_badtype, r_mixed),
        )

        # ------------------------------------------------------------------
        # 7. Kiểm tra mã nguồn real_daemon.py & CRLF
        # ------------------------------------------------------------------
        print("== 7) Mã nguồn real_daemon.py và kiểu xuống dòng ==", flush=True)
        auto_src = extract_funcs(daemon_src, ("real_auto_tick",))
        loop_starts = re.findall(r"threading\.Thread\(\s*target\s*=\s*_real_undoze_loop\b", daemon_src)
        crlf_n = daemon_raw.count(b"\r\n")
        lf_n = daemon_raw.count(b"\n")
        m_gen_d = re.search(rb"cb-gen:\s*(\d{8,12})", daemon_raw)
        gen_d = int(m_gen_d.group(1)) if m_gen_d else 0

        ck(
            '7a. real_auto_tick có ghi _rl["rong"]',
            '_rl["rong"] =' in auto_src,
            auto_src[:200],
        )
        ck(
            "7b. Luồng _real_undoze_loop được khởi động đúng 1 lần",
            len(loop_starts) == 1,
            loop_starts,
        )
        ck(
            "7c. Không còn biến _udz của r9 trong real_daemon.py",
            "_udz" not in daemon_src,
        )
        ck(
            "7d. real_daemon.py dùng CRLF toàn bộ và cb-gen ≥ 2027010210",
            lf_n > 0 and crlf_n == lf_n and gen_d >= 2027010210,
            (crlf_n, lf_n, gen_d),
        )

        # ------------------------------------------------------------------
        # 8. sua-may-that.py
        # ------------------------------------------------------------------
        print("== 8) realphone/sua-may-that.py ==", flush=True)
        sua = load_mod("sua_may_that_0201r10", "realphone/sua-may-that.py")
        sua_raw = open(os.path.join(ROOT, "realphone", "sua-may-that.py"), "rb").read()
        m_gen_s = re.search(rb"cb-gen:\s*(\d{8,12})", sua_raw)
        gen_s = int(m_gen_s.group(1)) if m_gen_s else 0
        must_d = sua.MUST.get("cloudphoned.py", ())
        ck(
            '8a. sua-may-that.py VER in ("02/01r10", "03/01r1"), cb-gen ≥ 2027010210, MUST có "def real_undoze_tick("',
            sua.VER in ("02/01r10", "03/01r1")
            and gen_s >= 2027010210
            and "def real_undoze_tick(" in must_d
            and all(mk in daemon_src for mk in must_d),
            (sua.VER, gen_s, must_d[:3]),
        )

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt", flush=True)
    if BAD:
        print("LỖI:", BAD, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
