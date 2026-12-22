# -*- coding: utf-8 -*-
"""23/12a · gia hạn máy khách KHÔNG còn phụ thuộc giả lập (windows/phonectl.py cmd_renew + renew_boot):
  1. MuMu treo (IDX / listvms ném lỗi hoặc không trả lời) → hạn mới VẪN được ghi vào phones.json + in RENEW_OK, lệnh không treo trước khi ghi.
  2. Hạn trong máy chủ đã gồm lần gia hạn này (so với --base = hạn web) → KHÔNG cộng lần 2 (2 bản cloudphoned cùng gia hạn 1 máy).
  3. Không có --base → cộng như cũ; hạn web muộn hơn → cộng từ hạn web; máy đã hết hạn → cộng từ bây giờ.
  4. 2 tiến trình renew chạy CÙNG LÚC cho 1 máy → chỉ cộng 1 lần (khoá renew_<tên>).
  5. renew_boot: máy ngủ → để ngủ; đang chạy → không bật; tắt → bật + chờ lên; bật lỗi / giả lập không trả lời → gỡ hold (lượt tự bật bật lại).
  6. Đọc mã nguồn: cmd_renew không gọi _need() / IDX() trước khi ghi; RENEW_OK in TRƯỚC renew_boot; cb-gen ≥ 2026122300.
"""
import contextlib
import datetime
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = 0
FAIL = 0


def ck(name, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ✓ {name}", flush=True)
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {detail!r}" if detail != "" else ""), flush=True)


def rd(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


PC_PATH = os.path.join(ROOT, "windows", "phonectl.py")
PC_SRC = rd("windows", "phonectl.py")

_tmp_home = tempfile.mkdtemp(prefix="cb_2312a_home_")
_orig_blue = os.environ.get("BLUE_HOME")
os.environ["BLUE_HOME"] = _tmp_home


def load_pc(tag):
    spec = importlib.util.spec_from_file_location("phonectl_2312a_" + tag, PC_PATH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def iso(dt):
    return dt.isoformat()


def write_state(pc, phones):
    os.makedirs(os.path.dirname(pc.STATE), exist_ok=True)
    with open(pc.STATE, "w", encoding="utf-8") as f:
        json.dump({"phones": phones}, f, ensure_ascii=False)


def read_state(pc):
    with open(pc.STATE, encoding="utf-8") as f:
        return json.load(f)


def run_renew(pc, name, days, base=""):
    a = types.SimpleNamespace(name=name, days=days, base=base)
    buf = io.StringIO(); code = 0
    with contextlib.redirect_stdout(buf):
        try:
            pc.cmd_renew(a)
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
    return code, buf.getvalue()


try:
    pc = load_pc("a")
    NOW = pc.now()
    calls = []

    def mumu_hung(*a, **k):
        calls.append("IDX"); raise RuntimeError("đợi khoá quá lâu")

    # ============================================================== 1. MuMu treo → vẫn ghi hạn
    print("1. MuMu treo (IDX ném lỗi) → hạn mới vẫn ghi + RENEW_OK")
    E0 = NOW + datetime.timedelta(hours=6)
    write_state(pc, [{"name": "cp_x1", "idx": 3, "port": 16448, "expires": iso(E0), "ram": 4, "cpu": 4},
                     {"name": "cp_khac", "idx": 4, "port": 16480, "expires": iso(E0), "ram": 4, "cpu": 4}])
    pc.IDX = mumu_hung
    pc.vms = lambda: (_ for _ in ()).throw(AssertionError("vms() không được gọi trước khi ghi hạn"))
    pc.is_running = lambda *a, **k: (_ for _ in ()).throw(AssertionError("is_running không được gọi khi IDX lỗi"))
    pc.start_phone = lambda *a, **k: (_ for _ in ()).throw(AssertionError("start_phone không được gọi khi IDX lỗi"))
    code, out = run_renew(pc, "cp_x1", 3, iso(E0))
    st = read_state(pc); x1 = next(p for p in st["phones"] if p["name"] == "cp_x1")
    want = E0 + datetime.timedelta(days=3)
    ck("mã thoát 0", code == 0, (code, out))
    ck("phones.json: hạn = hạn cũ + 3 ngày", pc.parse_dt(x1["expires"]) == want, x1["expires"])
    ck("in RENEW_OK <hạn mới>", ("RENEW_OK " + want.isoformat()) in out, out)
    ck("báo 'hạn mới ĐÃ ghi' khi giả lập lỗi", "hạn mới ĐÃ ghi" in out, out)
    ck("RENEW_OK in TRƯỚC dòng báo giả lập lỗi", out.find("RENEW_OK") < out.find("hạn mới ĐÃ ghi"), out)
    ck("máy khác không bị đổi", next(p for p in st["phones"] if p["name"] == "cp_khac")["expires"] == iso(E0))
    ck("IDX chỉ được gọi SAU khi ghi (1 lần, ở renew_boot)", calls == ["IDX"], calls)
    ck("không còn khoá renew_ sót lại", not [f for f in os.listdir(os.path.dirname(pc.STATE)) if f.startswith("renew_")],
       os.listdir(os.path.dirname(pc.STATE)))

    # ============================================================== 2. đã cộng rồi → không cộng lần 2
    print("\n2. Hạn trong máy chủ đã gồm lần gia hạn này → không cộng lần 2")
    calls.clear()
    code, out = run_renew(pc, "cp_x1", 3, iso(E0))             # cùng --base (hạn web chưa đổi) như lần 1
    x1b = next(p for p in read_state(pc)["phones"] if p["name"] == "cp_x1")
    ck("mã thoát 0", code == 0, (code, out))
    ck("hạn GIỮ NGUYÊN (không +3 lần 2)", pc.parse_dt(x1b["expires"]) == want, x1b["expires"])
    ck("RENEW_OK báo hạn đang có", ("RENEW_OK " + want.isoformat()) in out, out)
    ck("ghi rõ 'không cộng lần 2'", "không cộng lần 2" in out, out)

    # ============================================================== 3. các cách cộng như cũ
    print("\n3. Cộng như cũ: không --base / hạn web muộn hơn / máy đã hết hạn")
    pc.IDX = lambda p, _v=None: 3
    pc.is_running = lambda *a, **k: True
    write_state(pc, [{"name": "cp_x2", "idx": 3, "port": 16448, "expires": iso(E0), "ram": 4, "cpu": 4}])
    code, out = run_renew(pc, "cp_x2", 2)
    e = pc.parse_dt(read_state(pc)["phones"][0]["expires"])
    ck("không --base → hạn cũ + 2 ngày", e == E0 + datetime.timedelta(days=2), (e, out))
    code, out = run_renew(pc, "cp_x2", 2)
    e2 = pc.parse_dt(read_state(pc)["phones"][0]["expires"])
    ck("không --base, chạy lại → cộng tiếp (giữ cách cũ của lệnh tay)", e2 == E0 + datetime.timedelta(days=4), e2)
    WEB = NOW + datetime.timedelta(days=10)
    write_state(pc, [{"name": "cp_x3", "idx": 3, "port": 16448, "expires": iso(E0), "ram": 4, "cpu": 4}])
    code, out = run_renew(pc, "cp_x3", 3, iso(WEB))
    e3 = pc.parse_dt(read_state(pc)["phones"][0]["expires"])
    ck("hạn web muộn hơn → cộng từ hạn web", e3 == WEB + datetime.timedelta(days=3), e3)
    OLD = NOW - datetime.timedelta(days=2)
    write_state(pc, [{"name": "cp_x4", "idx": 3, "port": 16448, "expires": iso(OLD), "ram": 4, "cpu": 4}])
    t0 = pc.now(); code, out = run_renew(pc, "cp_x4", 1, iso(OLD)); t1 = pc.now()
    e4 = pc.parse_dt(read_state(pc)["phones"][0]["expires"])
    ck("máy đã hết hạn → cộng từ bây giờ", t0 + datetime.timedelta(days=1) <= e4 <= t1 + datetime.timedelta(days=1), e4)
    code, out = run_renew(pc, "cp_khong_co", 1, iso(OLD))
    ck("máy không có → 'Không có máy tên này.' mã 1", code == 1 and "Không có máy tên này." in out, (code, out))
    write_state(pc, [{"name": "cp_x5", "idx": 3, "port": 16448, "expires": iso(E0), "ram": 4, "cpu": 4}])
    code, out = run_renew(pc, "cp_x5", 1, "khong-phai-ngay")
    e5 = pc.parse_dt(read_state(pc)["phones"][0]["expires"])
    ck("--base hỏng → bỏ qua, hạn = hạn máy chủ + 1 ngày", e5 == E0 + datetime.timedelta(days=1), (e5, out))

    # ============================================================== 4. 2 tiến trình cùng lúc
    print("\n4. 2 tiến trình renew CÙNG LÚC cho 1 máy → chỉ cộng 1 lần")
    E6 = NOW + datetime.timedelta(hours=3)
    write_state(pc, [{"name": "cp_x6", "idx": 3, "port": 16448, "expires": iso(E6), "ram": 4, "cpu": 4}])
    drv = os.path.join(_tmp_home, "drv_2312a.py")
    with open(drv, "w", encoding="utf-8") as f:
        f.write(
            "import importlib.util, sys, time, types\n"
            "spec = importlib.util.spec_from_file_location('pcx', sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
            "_load = m.load\n"
            "def slow_load():\n"
            "    d = _load(); time.sleep(0.6); return d\n"
            "m.load = slow_load\n"
            "def hung(*a, **k): raise RuntimeError('giả lập treo')\n"
            "m.IDX = hung\n"
            "m.cmd_renew(types.SimpleNamespace(name='cp_x6', days=3, base=sys.argv[2]))\n")
    env = dict(os.environ, BLUE_HOME=_tmp_home, PYTHONIOENCODING="utf-8")
    ps = [subprocess.Popen([sys.executable, drv, PC_PATH, iso(E6)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
          for _ in range(2)]
    outs = [p.communicate(timeout=120) for p in ps]
    e6 = pc.parse_dt(read_state(pc)["phones"][0]["expires"])
    ck("cả 2 tiến trình thoát 0", all(p.returncode == 0 for p in ps), [(p.returncode, o[1].decode("utf-8", "replace")[-300:]) for p, o in zip(ps, outs)])
    ck("hạn = hạn cũ + 3 ngày (KHÔNG +6)", e6 == E6 + datetime.timedelta(days=3), e6)
    txt = "".join(o[0].decode("utf-8", "replace") for o in outs)
    ck("1 tiến trình cộng, tiến trình kia báo 'không cộng lần 2'", txt.count("không cộng lần 2") == 1, txt)
    ck("cả 2 in RENEW_OK cùng 1 hạn", txt.count("RENEW_OK " + (E6 + datetime.timedelta(days=3)).isoformat()) == 2, txt)

    # ============================================================== 5. renew_boot
    print("\n5. renew_boot: ngủ / đang chạy / tắt / bật lỗi / giả lập không thấy máy")
    seen = []
    pc.set_hold = lambda name, on, sleep=False: seen.append(("hold", name, on))
    pc.wait_boot = lambda name, port, apps=True: seen.append(("wait_boot", name, port, apps))
    pc.IDX = lambda p, _v=None: (_ for _ in ()).throw(AssertionError("máy ngủ: không hỏi giả lập"))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = pc.renew_boot("cp_n", {"name": "cp_n", "port": 1, "sleep": 123, "hold": True})
    ck("máy đang NGỦ → 'ngu', không hỏi giả lập, không gỡ hold", r == "ngu" and not seen, (r, seen))
    pc.IDX = lambda p, _v=None: 2
    pc.is_running = lambda name, p=None, _v=None: True
    with contextlib.redirect_stdout(io.StringIO()):
        r = pc.renew_boot("cp_r", {"name": "cp_r", "port": 2})
    ck("đang chạy → 'dangchay', không bật", r == "dangchay" and not seen, (r, seen))
    pc.is_running = lambda name, p=None, _v=None: False
    pc.start_phone = lambda p, guard=None, par=None: (seen.append(("start", p["name"])), subprocess.CompletedProcess([], 0, "ok", ""))[1]
    with contextlib.redirect_stdout(io.StringIO()):
        r = pc.renew_boot("cp_t", {"name": "cp_t", "port": 16512, "hold": True})
    ck("tắt (tạm dừng lúc hết hạn) → bật + chờ lên → 'dabat'", r == "dabat" and seen == [("start", "cp_t"), ("wait_boot", "cp_t", 16512, False)], (r, seen))
    seen.clear()
    pc.start_phone = lambda p, guard=None, par=None: subprocess.CompletedProcess([], 1, "", "start vm failed")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = pc.renew_boot("cp_f", {"name": "cp_f", "port": 3, "hold": True})
    ck("bật lỗi + hold → gỡ hold (lượt tự bật bật lại) → 'loi'", r == "loi" and seen == [("hold", "cp_f", False)], (r, seen))
    ck("  báo lý do giả lập", "start vm failed" in buf.getvalue() and "hạn mới ĐÃ ghi" in buf.getvalue(), buf.getvalue())
    seen.clear()
    pc.IDX = lambda p, _v=None: None
    with contextlib.redirect_stdout(io.StringIO()):
        r = pc.renew_boot("cp_g", {"name": "cp_g", "port": 4})
    ck("giả lập không thấy máy, không hold → 'loi', không gỡ hold", r == "loi" and not seen, (r, seen))
    pc.IDX = lambda p, _v=None: (_ for _ in ()).throw(RuntimeError("đợi khoá quá lâu"))
    with contextlib.redirect_stdout(io.StringIO()):
        r = pc.renew_boot("cp_h", {"name": "cp_h", "port": 5, "hold": True})
    ck("giả lập treo (ném lỗi) + hold → gỡ hold → 'loi'", r == "loi" and seen == [("hold", "cp_h", False)], (r, seen))
    q = {"name": "cp_i", "port": 6, "idx": 1}
    pc.IDX = lambda p, _v=None: (p.update(idx=9, port=99), 9)[1]
    pc.is_running = lambda name, p=None, _v=None: True
    with contextlib.redirect_stdout(io.StringIO()):
        pc.renew_boot("cp_i", q)
    ck("renew_boot dùng bản sao p: dict q của người gọi giữ idx/port cũ", q == {"name": "cp_i", "port": 6, "idx": 1}, q)

    # ============================================================== 6. mã nguồn
    print("\n6. Mã nguồn")
    i = PC_SRC.index("def cmd_renew(a):"); j = PC_SRC.index("def renew_boot(", i); k = PC_SRC.index("\ndef ", j + 5)
    body = PC_SRC[i:j]; boot = PC_SRC[j:k]
    code_only = "\n".join(ln.split("#", 1)[0] for ln in body.splitlines())      # bỏ lời chú thích (có nhắc _need() / IDX() của bản cũ)
    ck("cmd_renew KHÔNG gọi _need()", "_need(" not in code_only)
    ck("cmd_renew KHÔNG gọi IDX / is_running / start_phone / vms trực tiếp",
       not re.search(r"\b(IDX|is_running|start_phone|vms|memuc)\(", code_only), re.findall(r"\b(IDX|is_running|start_phone|vms|memuc)\(", code_only))
    ck("RENEW_OK in (flush) trước renew_boot", body.find('print("RENEW_OK "') < body.find("renew_boot(a.name, q)") and "flush=True" in body[body.find('print("RENEW_OK "'):])
    ck("khoá renew_<tên> chỉ bao phần đọc / ghi (nhả trước RENEW_OK)", body.find("finally: lk.__exit__()") < body.find('print("RENEW_OK "'))
    ck("renew_boot gỡ hold khi lỗi", "set_hold(name, False)" in boot)
    m = re.search(r"cb-gen:\s*(\d+)", PC_SRC)
    ck("phonectl cb-gen ≥ 2026122300", m and int(m.group(1)) >= 2026122300, m and m.group(1))
    ck("có def renew_boot( (gọi từ cmd_renew)", PC_SRC.count("def renew_boot(") == 1 and "renew_boot(a.name, q)" in body)
    cp = rd("cloudphoned.py")
    ck("cloudphoned do_renew vẫn đo bằng hạn trong file + gửi --base (không đổi)",
       "new < floor + gap" in cp and '["--base", db_old.isoformat()]' in cp and "old >= db_old + gap" in cp)
finally:
    if _orig_blue is None:
        os.environ.pop("BLUE_HOME", None)
    else:
        os.environ["BLUE_HOME"] = _orig_blue
    shutil.rmtree(_tmp_home, ignore_errors=True)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
