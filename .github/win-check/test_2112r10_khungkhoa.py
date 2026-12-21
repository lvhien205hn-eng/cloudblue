# -*- coding: utf-8 -*-
"""21/12r10 · #54 — « đi trong game bị khựt khựt »: khung khoá 280–330 KB mỗi 1–5 giây → thưa ra 30 giây, xin tại chỗ, nhỏ lại (realphone/real_stream.py).
Chạy THẬT các hàm trong tệp với socket + đồng hồ giả.   python .github/win-check/test_2112r10_khungkhoa.py"""
import ast, os, struct, sys, threading, types
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = open(os.path.join(ROOT, "realphone", "real_stream.py"), encoding="utf-8").read().replace("\r\n", "\n")
TREE = ast.parse(SRC); bad = []
def ck(n, ok, more=""):
    print(("ĐẠT " if ok else "LỖI ") + n, more if not ok else "")
    if not ok: bad.append(n)
class Clk:
    T = 1000.0
    monotonic = staticmethod(lambda: Clk.T)
    time = staticmethod(lambda: 1.8e9 + Clk.T)
NS = {"C": {}, "time": Clk, "threading": threading, "struct": struct, "log": lambda *a: None, "_CMD_SAID": {}, "_CMD_BAD": {}, "_CMD_JAR": {}, "STREAM_CMD": True,
      "SEC_FILE": ("x.jar", "m" * 32), "SCR_IFRAME": 1.0, "SCR_IFRAME_A9": 5.0, "RTC_HUB": types.SimpleNamespace(ready=True), "FILE_OK": [False],
      "_float_conf": lambda k, d: float(NS["C"].get(k, d)), "_int_conf": lambda k, d: int(NS["C"].get(k, d))}
NS["ensure_cmd_file"] = lambda wait=True: NS["FILE_OK"][0]
WANT = {"SCR_KEY_S", "LOW_KEY_KBPS", "RTC_KEY_S", "RTC_KEY_S_PC", "TCP_KEY_S", "KEY_DIP", "KEY_DIP_MAX_S", "RTC_PLI_GAP", "CBV_KEY_GAP", "CBV_KEY_MAX_S", "SCRCPY_ARGS_MAX", "PRESETS"}
for n in TREE.body:
    nm = getattr(n, "name", "")
    if isinstance(n, ast.Assign):
        t = n.targets[0]; ids = [e.id for e in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(e, ast.Name)]
        if ids and all(i in WANT or i.startswith(("OVER_", "_OVER_")) for i in ids): exec(ast.get_source_segment(SRC, n), NS)
    elif nm in ("over_get", "over_put", "over_next", "scrcpy_short_cmd", "ScrcpyVideo", "key_base_s", "key_every", "cmd_jar_ok"): exec(ast.get_source_segment(SRC, n), NS)
SES = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and any(getattr(m, "name", "") == "_ask_key" for m in n.body))
ms = [ast.get_source_segment(SRC, m) for m in SES.body if getattr(m, "name", "") in ("_ask_key", "_cbv_key", "_rtc_pli", "_iframe")]
exec("class S:\n" + "\n".join("    " + x for x in ms) + "\n    def _kcmd(self): return bool(self.enc.cmd_ok)\n", NS)

class Sock:
    def __init__(s): s.out = []
    def sendall(s, b): s.out.append(bytes(b))
def vid(real=True, iframe=30, kbps=4000, ok=True):
    v = NS["ScrcpyVideo"]("22aa7ece", 1280, 60, kbps, lambda *a: None, iframe=iframe, real=real)
    v.cmd_ok = ok; v.sock = Sock(); v.proc = types.SimpleNamespace(poll=lambda: None); v.frames_in = 100; return v
def ses(**k):
    s = NS["S"](); s.serial = "22aa7ece"; s.is_preview = s.a9 = s.kf_legacy = False; s.want_rtc = True; s.hello = {"client": "web"}; s.enc = vid()
    s._kq_t = 0.0; s.n_kreq = 0; s.last_key_sent = Clk.time(); s.last_restart = 0.0; s.restart_req = None; s.rtc_on = True
    for a, b in k.items(): setattr(s, a, b)
    return s
B = lambda b: struct.unpack(">i", b[1:])[0] // 1000

# 1. lịch khung khoá
ck("1a. ScrcpyVideo máy thật giữ khoảng khung khoá 30 giây (trước kẹp 5)", vid().iframe == 30 and vid(real=False).iframe == 5.0)
ck("1b. máy chủ vừa bật lại (chưa thấy CBCMD), chưa có bản cbsec → 1 giây như cũ", ses()._iframe(60, 4000) == 1.0)
NS["FILE_OK"][0] = True
ck("1c. … đã có bản cbsec → 30 giây NGAY từ phiên đầu · PC 10 · TCP 10", ses()._iframe(60, 4000) == 30.0 and ses(hello={"client": "pc"})._iframe(60, 4000) == 10.0
   and ses(want_rtc=False)._iframe(60, 4000) == 10.0, (ses()._iframe(60, 4000), ses(want_rtc=False)._iframe(60, 4000)))
NS["_CMD_BAD"]["22aa7ece"] = Clk.time() + 99
ck("1d. bản cbsec bị gạt ở máy này → 1 giây", ses()._iframe(60, 4000) == 1.0); NS["_CMD_BAD"].clear()
ck("1e. ô xem trước giữ 1 giây", ses(is_preview=True)._iframe(8, 400) == 1.0)
c = NS["scrcpy_short_cmd"]("/data/local/tmp/br-scrcpy-cbsec.jar", 0x7fffffff, 3200, 120, 20000, 30.0, 0)
ck("1f. lệnh ghi i-frame-interval=30 (số nguyên), đối số ≤ 255 byte", c.endswith("i-frame-interval=30") and len(c.split(" ", 1)[1]) <= 255, (len(c.split(" ", 1)[1]), c))
ck("1g. số lẻ vẫn dùng float", NS["scrcpy_short_cmd"]("/x", 1, 1280, 60, 3000, 7.5).endswith("i-frame-interval:float=7.5") and NS["scrcpy_short_cmd"]("/x", 1, 1280, 60, 3000, 0.5).endswith(":float=0.5"))
ck("1h. thiếu bản cbsec lúc bật / bật hỏng → ScrcpyVideo tự về 1 giây", SRC.count("self.iframe = min(self.iframe, 1.0)") == 2)

# 2. hạ mức lúc xin khung khoá rồi trả lại
v = vid(); v.request_key()
ck("2a. K kèm hạ mức còn 40 %: B(1600) rồi K", [x[:1] for x in v.sock.out] == [b"B", b"K"] and B(v.sock.out[0]) == 1600, v.sock.out)
Clk.T += 0.016; v._key_seen(False, 8000)
ck("2b. khung thường chưa trả mức", len(v.sock.out) == 2)
Clk.T += 0.016; v._key_seen(True, 120 * 1024)
ck("2c. khung khoá ra → trả lại 4000 ngay, ghi cỡ 120 KB", len(v.sock.out) == 3 and B(v.sock.out[2]) == 4000 and v.kf_dip == 120 and v.kf_kb == 0 and v._dip_t == 0)
v._key_seen(True, 300 * 1024); ck("2d. khung khoá tự có → ghi riêng, không gửi lệnh", v.kf_kb == 300 and len(v.sock.out) == 3)
v.request_key(); Clk.T += 0.5; v._key_seen(False, 8000)
ck("2e. quá 0,4 giây không có khung khoá → vẫn trả lại mức", B(v.sock.out[-1]) == 4000 and v._dip_t == 0)
v.request_key(); n0 = len(v.sock.out)
for _ in range(20): Clk.T += 0.016; v._over_tick(8000)
ck("2f. đang hạ mức thì bộ bù bitrate không đo", len(v.sock.out) == n0 and v._over == 1.0)
v = vid(kbps=400); v.request_key(); ck("2g. mức thấp < 1000 → chỉ K", v.sock.out == [b"K"])
v = vid(real=False); v.request_key(); ck("2h. không phải máy thật → chỉ K", v.sock.out == [b"K"])
v = vid(); v._over = 0.7; v.request_key(); Clk.T += 0.02; v._key_seen(True, 9000)
ck("2i. giữ đúng hệ số bù khi hạ / trả (4000×0.7)", B(v.sock.out[0]) == 1120 and B(v.sock.out[-1]) == 2800)

# 3. web / app xin khung khoá
s = ses(last_key_sent=Clk.time() - 20); s._ask_key()
ck("3a. xin khung khoá → lệnh K tại chỗ, KHÔNG bật lại bộ nén", s.restart_req is None and s.enc.sock.out[-1] == b"K" and s.n_kreq == 1)
Clk.T += 1; s._ask_key(); ck("3b. xin lại sau 1 giây → vẫn K", s.restart_req is None and s.n_kreq == 2)
Clk.T += 2; s._ask_key(); ck("3c. 3 giây vẫn không có khung khoá → bật lại bộ nén", s.restart_req == "key")
s = ses(last_key_sent=Clk.time() - 20); s._ask_key(); Clk.T += 0.1; s.last_key_sent = Clk.time(); Clk.T += 5; s._ask_key()
ck("3d. lần trước đã có khung khoá → lần xin mới tính lại từ đầu", s.restart_req is None and s.n_kreq == 2)
s = ses(last_key_sent=Clk.time() - 20); s.enc.cmd_ok = False; s._ask_key()
ck("3e. bộ nén không hiểu K → bật lại như cũ", s.restart_req == "key")
s = ses(); s._rtc_pli(); Clk.T += 0.2; s._rtc_pli(); Clk.T += 0.2; s._rtc_pli(); n1 = s.n_kreq; Clk.T += 0.4; s._rtc_pli()
ck("3f. PLI dồn dập trong 0,6 giây → chỉ 1 khung khoá, sau đó xin tiếp được", n1 == 1 and s.n_kreq == 2, (n1, s.n_kreq))
ck("3g. không còn chỗ nào bật lại bộ nén thẳng khi khách xin khung khoá", SRC.count("self._ask_key()") == 2)
ck("4. mức Cân bằng 4200 kbps", NS["PRESETS"]["bal"] == (1280, 120, 4200))
print("Tổng kết 21/12r10 khung khoá:", "ĐẠT HẾT" if not bad else f"{len(bad)} LỖI"); sys.exit(1 if bad else 0)
