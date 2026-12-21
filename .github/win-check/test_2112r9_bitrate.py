# -*- coding: utf-8 -*-
"""21/12r9 · #52 #53 — bộ nén phần cứng của điện thoại thật phát vượt mức đặt → ScrcpyVideo tự bù (realphone/real_stream.py).
Chạy THẬT các hàm trong tệp (cắt bằng ast) với bộ nén mô phỏng + đồng hồ giả.   python .github/win-check/test_2112r9_bitrate.py"""
import ast, os, struct, sys, threading, time, types
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = open(os.path.join(ROOT, "realphone", "real_stream.py"), encoding="utf-8").read().replace("\r\n", "\n")
bad = []
def ck(n, ok, more=""):
    print(("ĐẠT " if ok else "LỖI ") + n, more if not ok else "")
    if not ok: bad.append(n)

TREE = ast.parse(SRC)
class Clk:                                                     # đồng hồ giả: time.monotonic / time.time đi theo T
    T = 1000.0
    monotonic = staticmethod(lambda: Clk.T)
    time = staticmethod(lambda: 1.8e9 + Clk.T)
LOGS = []
def load(over="1"):
    ns = {"C": {"STREAM_REAL_OVER": over}, "time": Clk, "threading": threading, "struct": struct, "log": lambda *a: LOGS.append(a[0])}
    for n in TREE.body:
        nm = getattr(n, "name", "")
        if isinstance(n, ast.Assign):
            t = n.targets[0]; ids = [e.id for e in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(e, ast.Name)]
            if ids and all(i.startswith(("OVER_", "_OVER_")) or i == "SCRCPY_ARGS_MAX" for i in ids): exec(ast.get_source_segment(SRC, n), ns)
        elif nm in ("over_get", "over_put", "over_next", "scrcpy_short_cmd", "ScrcpyVideo"): exec(ast.get_source_segment(SRC, n), ns)
    return types.SimpleNamespace(**ns), ns

class Sock:
    def __init__(s): s.out = []; s.err = False
    def sendall(s, b):
        if s.err: raise OSError("đứt")
        s.out.append((Clk.T, bytes(b)))
    def rate(s): return struct.unpack(">i", [b for _, b in s.out if b[:1] == b"B"][-1][1:])[0] // 1000 if any(b[:1] == b"B" for _, b in s.out) else None
class Proc:
    def poll(s): return None
def mk(M, kbps, real=True, kind="scrcpy", ok=True, serial="22aa7ece"):
    v = M.ScrcpyVideo(serial, 1280, 60, kbps, lambda *a: None, real=real, kind=kind)
    v.cmd_ok = ok; v.sock = Sock(); v.proc = Proc(); v.cmdjar = True; v.enc_k = v._kout(kbps)
    return v
def run(v, secs, gain=1.35, fps=60, fixed=None):
    """Bộ nén giả: mỗi khung = mức đang nhận × gain / fps. → danh sách kbps thật mỗi 0,5 giây."""
    res = []; n = 0; acc = 0; t0 = Clk.T
    for i in range(int(secs * fps)):
        Clk.T += 1.0 / fps
        k = v.sock.rate() or v.enc_k
        b = int(fixed if fixed is not None else k * gain * 1000 / 8 / fps); acc += b
        v._over_tick(b)
        if Clk.T - t0 >= 0.5: res.append(acc * 8 / 1000 / (Clk.T - t0)); acc = 0; t0 = Clk.T
    return res

M, NS = load()
v = mk(M, 3000); tc = v.t_cmd; r = run(v, 12)
ck("vượt 35 % → về 0.9–1.15 mức xin, đứng yên không dao động", all(2700 <= x <= 3450 for x in r[4:]) and len(v.sock.out) <= 2, (r[:6], r[-3:], len(v.sock.out)))
ck("mức danh nghĩa giữ nguyên 3000 · lệnh bù không đụng t_cmd", v.kbps == 3000 and v.t_cmd == tc)
ck("chỉ gửi lệnh B đúng khuôn, trong kẹp", all(len(b) == 5 and b[:1] == b"B" for _, b in v.sock.out))
ck("có ghi nhật ký 1 dòng", len(LOGS) == 1 and "chỉ xin 3000" in LOGS[0], LOGS)

M, NS = load(); v = mk(M, 4000)
for _ in range(2): Clk.T += 1.0; v._over_tick(900)
r = run(v, 5, gain=3.0)
ck("vọt 3 lần sau 2 giây đứng yên → 1,5 giây sau còn ≤ 1,6 lần mức xin", max(r[3:]) <= 4000 * 1.6, r)

M, NS = load(); v = mk(M, 3000)
for i in range(40): Clk.T += 0.1; v._over_tick(400000 if i == 15 else 300)
ck("1 khung khoá to lúc màn gần đứng yên → không coi là vượt", v._over == 1.0 and not v.sock.out, (v._over, v.sock.out))
for i in range(300): Clk.T += 1 / 60; v._over_tick(150000 if i == 100 else 6000)
ck("khung khoá giữa lúc phát đúng mức → không đổi", v._over == 1.0 and not v.sock.out, (v._over, v.sock.out))

M, NS = load(); v = mk(M, 5000); r = run(v, 8, gain=1.0)
ck("bộ nén phát đúng mức → không gửi lệnh nào", not v.sock.out)
v._over = 0.6; v.enc_k = 3000; run(v, 12, gain=0.8)
ck("cảnh nhẹ dần → nhả về đúng 1.0, không vượt", v._over == 1.0 and v.sock.rate() == 5000, (v._over, v.sock.rate()))
v._over = 0.6; v._ov_w = None; n0 = len(v.sock.out)
for _ in range(20): Clk.T += 0.4; v._over_tick(500)
ck("màn đứng yên → giữ hệ số đã học", v._over == 0.6 and len(v.sock.out) == n0)

M, NS = load(); v = mk(M, 3000); run(v, 5); o = v._over
ck("set_rate giữa chừng: danh nghĩa 6000, gửi 6000 × hệ số", v.set_rate(6000) and v.kbps == 6000 and abs(v.sock.rate() - 6000 * o) < 2 and v.t_cmd == Clk.time(), (o, v.sock.rate()))
r = run(v, 4); ck("đổi mức xong vẫn khớp", 5400 <= r[-1] <= 6900, r)
v2 = mk(M, 3000)
ck("lần bật sau nhớ hệ số (≥ 0.6)", 0.6 <= v2._over < 0.9 and v2._kout(3000) < 2700 and v2.kbps == 3000, v2._over)
ck("máy khác không dính", mk(M, 3000, serial="khac")._over == 1.0)
Clk.T += 7 * 3600; ck("quá 6 giờ → quên", mk(M, 3000)._over == 1.0)

for nm, kw, ov in (("không phải máy thật", {"real": False}, "1"), ("bộ nén không nhận lệnh", {"ok": False}, "1"), ("cbvideo", {"kind": "cbv"}, "1"), ("tắt STREAM_REAL_OVER=0", {}, "0")):
    M, NS = load(ov); NS["over_put"]("22aa7ece", 0.6); v = mk(M, 3000, **kw); run(v, 4, gain=2.0)
    q = v.sock.out[:]; s = v.set_rate(4321)
    ck(f"{nm} → không bù, set_rate y như cũ", not q and ((s is False and not v.sock.out) if kw.get("ok") is False else v._over == 1.0 and v.sock.out[-1][1] == b"B" + struct.pack(">i", 4321000)), (q, v.sock.out))
M, NS = load(); v = mk(M, 300); run(v, 3, gain=3); ck("mức < 500 kbps (chế độ nhẹ) → không bù", not v.sock.out)
v = mk(M, 3000); v.sock.err = True; run(v, 3)
ck("socket lỗi → không ném, hệ số giữ nguyên", v._over == 1.0 and v.set_rate(2000) is False and v.kbps == 3000)
v.sock = None; run_ok = True
try: [v._over_tick(9000) for _ in range(200) if not setattr(Clk, "T", Clk.T + 0.02)]
except Exception as e: run_ok = e
ck("mất socket → không ném", run_ok is True, run_ok)
c = M.scrcpy_short_cmd("/data/local/tmp/x.jar", 0x7FFFFFFF, 2560, 60, v._kout(60000), 15.0, 60)
ck("lệnh khởi động ≤ 255 byte", len(c.split(" ", 1)[1]) <= M.SCRCPY_ARGS_MAX, len(c))
ck("đường gọi đúng chỗ: _launch dùng _kout, _reader gọi _over_tick trước nhánh cấu hình",
   "self._kout(self.kbps), self.iframe, self.decl)" in SRC and SRC.index("self._over_tick(n)") < SRC.index("if pf & (1 << 63):"))
print("Tổng kết 21/12r9 bitrate:", "ĐẠT HẾT" if not bad else f"{len(bad)} LỖI"); sys.exit(1 if bad else 0)
