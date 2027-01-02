# -*- coding: utf-8 -*-
"""03/01r1 — Kiểm thử máy chủ thử trước tự bắt đầu (first_step / first_pick) tách biệt giữa Cloud Phone và máy chủ điện thoại thật.
Chạy ngoại tuyến (Linux & Windows, không mạng):
    python -X utf8 .github/win-check/test_0301r1_tu_bat_dau.py
"""
import datetime
import importlib.util
import os
import re
import shutil
import sys
import tempfile
import time

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _d in (os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")):
    if _d not in sys.path:
        sys.path.insert(0, _d)

OK = [0, 0]
BAD = []


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        BAD.append(name)
        print("  ✗", name, "→", str(extra)[:900], flush=True)


def load_mod(name, relpath):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, relpath))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def make_home(prefix, node_id, extra_conf=""):
    h = tempfile.mkdtemp(prefix=prefix)
    os.makedirs(os.path.join(h, "logs"), exist_ok=True)
    with open(os.path.join(h, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write(
            "SUPABASE_URL=http://127.0.0.1:9\n"
            "SUPABASE_SERVICE_KEY=x\n"
            "PUBLIC_BASE=https://phone.test\n"
            f"NODE_ID={node_id}\n"
            + extra_conf
        )
    return h


def main():
    home_cp = make_home("cb_0301r1_cp_", "cp-1")
    home_real = make_home("cb_0301r1_real_", "real-1", "EMU=none\n")
    try:
        os.environ["HOME"] = home_cp
        os.environ["USERPROFILE"] = home_cp
        os.environ["CB_HOME"] = home_cp
        cpd = load_mod("cpd_0301r1", "cloudphoned.py")
        cpd.notify = lambda *a, **k: None

        os.environ["HOME"] = home_real
        os.environ["USERPROFILE"] = home_real
        os.environ["CB_HOME"] = home_real
        rdm = load_mod("rdm_0301r1", "realphone/real_daemon.py")
        rdm.notify = lambda *a, **k: None

        sua_cp_src = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), "rb").read()
        sua_mt_src = open(os.path.join(ROOT, "realphone", "sua-may-that.py"), "rb").read()
        ver_cp = re.search(rb'^VER = "([^"]+)"', sua_cp_src, re.M).group(1).decode()
        ver_mt = re.search(rb'^VER = "([^"]+)"', sua_mt_src, re.M).group(1).decode()

        t0 = time.time()
        iso = lambda ago=20: (datetime.datetime.now().astimezone() - datetime.timedelta(seconds=ago)).isoformat()

        def cp_row(nid, ver, phones, last=None, run=False, first=True):
            sw = {"ver": ver, "at": t0 - 3600, "upd": True, "run": run, "follow": True, "win": True, "first": first}
            if last is not None:
                sw["last"] = last
            return {"id": nid, "engine": "mumu", "phones": phones, "updated_at": iso(), "metrics": {"sw": sw}}

        def real_row(nid, ver, phones, last=None, run=False, real_first=True):
            sw = {
                "ver": ver, "at": t0 - 3600, "upd": True, "run": run, "follow": True,
                "win": True, "real_first": real_first, "channel": "real",
            }
            if last is not None:
                sw["last"] = last
            return {"id": nid, "engine": "none", "phones": phones, "updated_at": iso(), "metrics": {"sw": sw}}

        def reset_mod(mod):
            mod._first["t"] = 0.0
            for fp in (mod.SW_TRIES_F, mod.SUA_FILE):
                try:
                    os.remove(fp)
                except OSError:
                    pass

        # ============================================================== 1. Cloud Phone (cloudphoned.py)
        print("1. cloudphoned.py · first_pick / first_step (đám mây)", flush=True)
        get_cp = lambda url, h: sua_cp_src

        # a) máy thật đã chạy bản mới, chưa máy đám mây nào chạy → trả "first <bản>" (gọi spawn giả 1 lần)
        reset_mod(cpd)
        sp_a = []
        rows_a = [
            cp_row("cp-1", "02/01r9", 2),
            cp_row("cp-2", "02/01r9", 8),
            real_row("real-1", ver_cp, 0),
        ]
        ck("a0. đám mây first_pick bỏ qua máy thật và chọn máy đám mây ít khách nhất (cp-1)",
           cpd.first_pick(rows_a) == "cp-1", cpd.first_pick(rows_a))
        res_a = cpd.first_step(t0, "02/01r9", rows_a, get=get_cp, spawn=sp_a.append)
        ck(f'a. đám mây: máy thật đã chạy {ver_cp}, chưa máy đám mây nào chạy → "first {ver_cp}" (spawn 1 lần)',
           res_a == f"first {ver_cp}" and len(sp_a) == 1, (res_a, sp_a))

        # b) 1 máy đám mây khác đã chạy bản mới → "none"
        reset_mod(cpd)
        sp_b = []
        rows_b = [
            cp_row("cp-1", "02/01r9", 2),
            cp_row("cp-2", ver_cp, 8),
        ]
        res_b = cpd.first_step(t0, "02/01r9", rows_b, get=get_cp, spawn=sp_b.append)
        ck('b. đám mây: 1 máy đám mây khác đã chạy bản mới → "none"',
           res_b == "none" and not sp_b, (res_b, sp_b))

        # c) 1 máy đám mây khác đã thử (sw.last.ver) → "none"
        reset_mod(cpd)
        sp_c = []
        rows_c = [
            cp_row("cp-1", "02/01r9", 2),
            cp_row("cp-2", "02/01r9", 8, last={"ver": ver_cp, "upd": False, "at": t0 - 60}),
        ]
        res_c = cpd.first_step(t0, "02/01r9", rows_c, get=get_cp, spawn=sp_c.append)
        ck('c. đám mây: 1 máy đám mây khác đã thử (sw.last.ver) → "none"',
           res_c == "none" and not sp_c, (res_c, sp_c))

        # f1) đám mây: không phải máy được chọn → "none"
        reset_mod(cpd)
        sp_f1 = []
        rows_f1 = [
            cp_row("cp-1", "02/01r9", 10),
            cp_row("cp-2", "02/01r9", 1),
        ]
        res_f1 = cpd.first_step(t0, "02/01r9", rows_f1, get=get_cp, spawn=sp_f1.append)
        ck('f1. đám mây: không phải máy được chọn → "none"',
           cpd.first_pick(rows_f1) == "cp-2" and res_f1 == "none" and not sp_f1, (res_f1, sp_f1))

        # ============================================================== 2. Máy thật (realphone/real_daemon.py)
        print("2. realphone/real_daemon.py · first_pick / first_step (máy thật)", flush=True)
        get_mt = lambda url, h: sua_mt_src

        # d) máy đám mây đã chạy bản mới, máy thật chưa → "first <bản>"
        reset_mod(rdm)
        sp_d = []
        rows_d = [
            real_row("real-1", "02/01r10", 3),
            real_row("real-2", "02/01r10", 9),
            cp_row("cp-1", ver_mt, 0),
        ]
        ck("d0. máy thật first_pick bỏ qua máy đám mây và chọn máy thật ít khách nhất (real-1)",
           rdm.first_pick(rows_d) == "real-1", rdm.first_pick(rows_d))
        res_d = rdm.first_step(t0, "02/01r10", rows_d, get=get_mt, spawn=sp_d.append)
        ck(f'd. máy thật: máy đám mây đã chạy {ver_mt}, máy thật chưa → "first {ver_mt}" (spawn 1 lần)',
           res_d == f"first {ver_mt}" and len(sp_d) == 1, (res_d, sp_d))

        # e) máy thật khác đã chạy → "none"
        reset_mod(rdm)
        sp_e = []
        rows_e = [
            real_row("real-1", "02/01r10", 3),
            real_row("real-2", ver_mt, 9),
        ]
        res_e = rdm.first_step(t0, "02/01r10", rows_e, get=get_mt, spawn=sp_e.append)
        ck('e. máy thật: máy thật khác đã chạy → "none"',
           res_e == "none" and not sp_e, (res_e, sp_e))

        # f2) máy thật: không phải máy được chọn → "none"
        reset_mod(rdm)
        sp_f2 = []
        rows_f2 = [
            real_row("real-1", "02/01r10", 12),
            real_row("real-2", "02/01r10", 1),
        ]
        res_f2 = rdm.first_step(t0, "02/01r10", rows_f2, get=get_mt, spawn=sp_f2.append)
        ck('f2. máy thật: không phải máy được chọn → "none"',
           rdm.first_pick(rows_f2) == "real-2" and res_f2 == "none" and not sp_f2, (res_f2, sp_f2))

    finally:
        shutil.rmtree(home_cp, ignore_errors=True)
        shutil.rmtree(home_real, ignore_errors=True)

    print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt", flush=True)
    if BAD:
        print("LỖI:", BAD, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
