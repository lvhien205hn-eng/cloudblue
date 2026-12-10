# -*- coding: utf-8 -*-
"""10/12r · sua-tat-ca: lệnh khởi động lại máy khách TREO (≥ 10 phút) không còn chặn bật lại cpapi bản mới (win5 10/12)."""
import contextlib, importlib.util, io, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sp = importlib.util.spec_from_file_location("sua_1012r", os.path.join(ROOT, "windows", "sua-tat-ca.py"))
sua = importlib.util.module_from_spec(sp)
with contextlib.redirect_stdout(io.StringIO()): sp.loader.exec_module(sua)
OK = [0, 0]
def ck(n, c):
    OK[1] += 1; OK[0] += bool(c); print(("  ✓ " if c else "  ✗ ") + n)
class Clock:
    def __init__(s): s.t = 1000.0
    def time(s): return s.t
    def sleep(s, d): s.t += d
def run(seq):
    """seq(t_elapsed) → danh sách (pid, age) · trả (kết quả, câu đã nói)."""
    c = Clock(); t0 = c.t; said = []
    sua.time = type("T", (), {"time": staticmethod(c.time), "sleep": staticmethod(c.sleep)})
    sua.procs = lambda rx: seq(c.t - t0); sua.say = said.append
    return sua.wait_no_cycles(), said
ck("CYC_STUCK = 600", sua.CYC_STUCK == 600)
r, s = run(lambda e: [])
ck("không có lệnh nào → bật ngay", r is True and not s)
r, s = run(lambda e: [(11, 60 + int(e))] if e < 120 else [])
ck("lệnh khởi động lại bình thường xong sau 2 phút → chờ rồi bật", r is True and not any("treo" in x for x in s))
r, s = run(lambda e: [(11, 30 + int(e))])
ck("lệnh còn mới (< 10 phút) quá 5 phút → KHÔNG bật (như cũ)", r is False)
r, s = run(lambda e: [(11, 3000 + int(e))])
ck("lệnh treo ≥ 10 phút → vẫn bật lại cpapi + nói rõ pid", r is True and any("treo, pid 11" in x for x in s))
r, s = run(lambda e: [(11, 3000 + int(e)), (12, 100 + int(e))])
ck("1 lệnh treo + 1 lệnh mới → vẫn chờ (không bật)", r is False)
src = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
ck("kill() vẫn KHÔNG dùng /T (lệnh treo không bị tắt theo cpapi)", 'def kill(pid): return run(["taskkill", "/PID", str(pid), "/F"], 30)' in src)
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)
