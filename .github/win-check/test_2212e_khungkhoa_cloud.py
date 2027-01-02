# -*- coding: utf-8 -*-
"""22/12d · #6 4G/5G đứng hình UDP — cloud phone (windows/bluestream.py): khung khoá thưa THẬT SỰ trên đường UDP (chuyển phần lõi 21/12r10 của máy thật).
Đo web PC 22/12 trên "Máy fix 4gb": 13 khung khoá / 40 giây dù trình duyệt không xin lần nào (ScrcpyVideo kẹp ≤ 5 giây, khai 18 khung máy ra 30).
Chạy THẬT các hàm trong tệp với socket + đồng hồ giả.   python .github/win-check/test_2212e_khungkhoa_cloud.py"""
import ast, os, re, struct, sys, threading, types
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = open(os.path.join(ROOT, "windows", "bluestream.py"), encoding="utf-8").read().replace("\r\n", "\n")
TREE = ast.parse(SRC); bad = []; OK = [0]
def ck(n, ok, more=""):
    print(("  ✓ " if ok else "  ✗ ") + n, ("→ " + str(more)[:400]) if not ok else "")
    if ok: OK[0] += 1
    else: bad.append(n)
class Clk:
    T = 1000.0
    monotonic = staticmethod(lambda: Clk.T)
    time = staticmethod(lambda: 1.8e9 + Clk.T)
NS = {"C": {}, "time": Clk, "threading": threading, "struct": struct, "log": lambda *a: None, "_CMD_SAID": {}, "_CMD_BAD": {}, "_CMD_JAR": {}, "STREAM_CMD": True,
      "SEC_FILE": ("x.jar", "m" * 32), "SCR_IFRAME": 1.0, "SCR_IFRAME_A9": 5.0, "RTC_HUB": types.SimpleNamespace(ready=True), "FILE_OK": [False],
      "_float_conf": lambda k, d: float(NS["C"].get(k, d)), "_int_conf": lambda k, d: int(NS["C"].get(k, d))}
NS["ensure_cmd_file"] = lambda wait=True: NS["FILE_OK"][0]
WANT = {"SCR_KEY_S", "LOW_KEY_KBPS", "RTC_KEY_S", "RTC_KEY_S_PC", "TCP_KEY_S", "RTC_PLI_GAP", "CBV_KEY_GAP", "CBV_KEY_MAX_S", "SCRCPY_ARGS_MAX",
        # 22/12f — ScrcpyVideo.__init__ đọc thêm bộ bù vượt mức
        "OVER_ON", "OVER_WIN", "OVER_MIN_K", "OVER_PK", "OVER_LO", "OVER_LO0", "OVER_MEM_S", "KEY_DIP", "KEY_DIP_MAX_S", "_OVER_MEM"}
for n in TREE.body:
    nm = getattr(n, "name", "")
    if isinstance(n, ast.Assign):
        t = n.targets[0]; ids = [e.id for e in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(e, ast.Name)]
        if ids and all(i in WANT for i in ids): exec(ast.get_source_segment(SRC, n), NS)
    elif nm in ("scrcpy_short_cmd", "key_base_s", "key_every", "cmd_jar_ok", "over_get", "over_put", "over_next"): exec(ast.get_source_segment(SRC, n), NS)
SV = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "ScrcpyVideo")
SVS = ast.get_source_segment(SRC, SV)
SES = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "Session")
SESS = ast.get_source_segment(SRC, SES)
ms = [ast.get_source_segment(SRC, m) for m in SES.body if getattr(m, "name", "") in ("_ask_key", "_cbv_key", "_rtc_pli", "_iframe")]
exec("class S:\n" + "\n".join("    " + x for x in ms) + "\n    def _kcmd(self): return bool(self.enc.cmd_ok)\n", NS)
init = next(m for m in SV.body if getattr(m, "name", "") == "__init__")
exec("class V:\n    " + ast.get_source_segment(SRC, init).replace("\n", "\n    ") + "\n"
     "    def request_key(self):\n        self.sock.sendall(b'K'); return True\n", NS)

class Sock:
    def __init__(s): s.out = []
    def sendall(s, b): s.out.append(bytes(b))
def vid(iframe=15.0, ok=True):
    v = NS["V"]("127.0.0.1:16384", 1280, 60, 3000, lambda *a: None, iframe=iframe)
    v.cmd_ok = ok; v.sock = Sock(); v.proc = types.SimpleNamespace(poll=lambda: None); return v
def ses(**k):
    s = NS["S"](); s.serial = "127.0.0.1:16384"; s.is_preview = s.a9 = s.kf_legacy = False; s.want_rtc = True; s.hello = {"client": "web"}; s.enc = vid()
    s._kq_t = 0.0; s.n_kreq = 0; s.last_key_sent = Clk.time(); s.last_restart = 0.0; s.restart_req = None; s.rtc_on = True
    for a, b in k.items(): setattr(s, a, b)
    return s

print("1. lịch khung khoá")
ck("1a. ScrcpyVideo cloud phone giữ khoảng khung khoá 15 / 30 giây (trước kẹp 5 → lịch thưa đường UDP không có tác dụng)",
   vid(15.0).iframe == 15.0 and vid(30.0).iframe == 30.0 and vid(99.0).iframe == 30.0 and vid(0.01).iframe == 0.1, (vid(15.0).iframe, vid(99.0).iframe))
ck("1b. máy chủ vừa bật lại (chưa thấy CBCMD), chưa có bản cbsec → 1 giây như cũ", ses()._iframe(60, 3000, 30) == 1.0)
NS["FILE_OK"][0] = True
ck("1c. … đã có bản cbsec → web UDP 15 giây NGAY từ phiên đầu · app PC 4 · TCP 3 (giữ như 10/12aa)",
   ses()._iframe(60, 3000, 30) == 15.0 and ses(hello={"client": "pc"})._iframe(60, 3000, 30) == 4.0 and ses(want_rtc=False)._iframe(60, 3000, 30) == 3.0,
   (ses()._iframe(60, 3000, 30), ses(hello={"client": "pc"})._iframe(60, 3000, 30), ses(want_rtc=False)._iframe(60, 3000, 30)))
ck("1d. bitrate rất thấp (× 2) → 30 giây (trần 30)", ses()._iframe(60, 300, 30) == 30.0)
NS["_CMD_BAD"]["127.0.0.1:16384"] = Clk.time() + 99
ck("1e. bản cbsec bị gạt ở máy này → 1 giây", ses()._iframe(60, 3000, 30) == 1.0); NS["_CMD_BAD"].clear()
NS["STREAM_CMD"] = False
ck("1f. STREAM_CMD=0 → 1 giây", ses()._iframe(60, 3000, 30) == 1.0); NS["STREAM_CMD"] = True
ck("1g. ô xem trước 1 giây · Android 9 giữ 5 · kiểu cũ (kf_legacy) 1",
   ses(is_preview=True)._iframe(8, 400) == 1.0 and ses(a9=True)._iframe(60, 3000) == 5.0 and ses(kf_legacy=True)._iframe(60, 3000, 30) == 1.0)
NS["_CMD_JAR"]["127.0.0.1:16384"] = NS["SEC_FILE"][1]; NS["FILE_OK"][0] = False
ck("1h. đã chép bản cbsec vào máy (dù file máy chủ đang tải lại) → tin ngay", ses()._iframe(60, 3000, 30) == 15.0); NS["_CMD_JAR"].clear()
c = NS["scrcpy_short_cmd"]("/data/local/tmp/scrcpy-server-cbsec-77e883ba28065b40.jar", 0x7fffffff, 1600, 60, 60000, 15.0, 60)
ck("1i. lệnh rút gọn ghi i-frame-interval=15 (số nguyên) + frame-rate, đối số ≤ SCRCPY_ARGS_MAX",
   "video_codec_options=i-frame-interval=15,frame-rate=60" in c and len(c.split(" ", 1)[1]) <= NS["SCRCPY_ARGS_MAX"], (len(c.split(" ", 1)[1]), c))
ck("1j. số lẻ vẫn dùng float · 1 giây như cũ", NS["scrcpy_short_cmd"]("/x", 1, 1280, 60, 3000, 7.5).endswith("i-frame-interval:float=7.5")
   and NS["scrcpy_short_cmd"]("/x", 1, 1280, 60, 3000, 0.33).endswith(":float=0.33") and NS["scrcpy_short_cmd"]("/x", 1, 1280, 60, 3000, 1.0).endswith("i-frame-interval=1"))
ck("1k. không có lệnh K (scrcpy gốc lúc bật · bản cbsec bật hỏng · màn ảo bảo mật hỏng về cách cũ) → ScrcpyVideo tự về 1 giây",
   SVS.count("self.iframe = min(self.iframe, 1.0)") == 3
   and re.search(r"cmd_jar\(self\.serial, push=not self\.quick\)\)[^\n]*\n\s+if self\.kind == \"scrcpy\" and self\.sec is None and not self\.cmdjar: self\.iframe = min\(self\.iframe, 1\.0\)", SVS)
   and "self.cmdjar = False; self.iframe = min(self.iframe, 1.0)" in SVS)

print("2. app / web xin khung khoá")
s = ses(last_key_sent=Clk.time() - 20); s._ask_key()
ck("2a. app xin khung khoá (TCP) → lệnh K tại chỗ, KHÔNG bật lại bộ nén", s.restart_req is None and s.enc.sock.out[-1] == b"K" and s.n_kreq == 1, (s.restart_req, s.enc.sock.out))
Clk.T += 1; s._ask_key(); ck("2b. xin lại sau 1 giây → vẫn K", s.restart_req is None and s.n_kreq == 2)
Clk.T += 2; s._ask_key(); ck("2c. 3 giây vẫn không có khung khoá → bật lại bộ nén như cũ", s.restart_req == "key")
s = ses(last_key_sent=Clk.time() - 20); s._ask_key(); Clk.T += 0.1; s.last_key_sent = Clk.time(); Clk.T += 5; s._ask_key()
ck("2d. lần trước đã có khung khoá → lần xin mới tính lại từ đầu", s.restart_req is None and s.n_kreq == 2)
s = ses(last_key_sent=Clk.time() - 20); s.enc.cmd_ok = False; s._ask_key()
ck("2e. bộ nén không hiểu K → bật lại như cũ (> 1,5 giây chưa có khung khoá)", s.restart_req == "key")
s = ses(last_key_sent=Clk.time() - 0.5); s.enc.cmd_ok = False; s._ask_key()
ck("2f. … vừa có khung khoá → không bật lại", s.restart_req is None)
s = ses(); s._rtc_pli(); Clk.T += 0.2; s._rtc_pli(); Clk.T += 0.2; s._rtc_pli(); n1 = s.n_kreq; Clk.T += 0.4; s._rtc_pli()
ck("2g. PLI dồn dập trong 0,6 giây → chỉ 1 khung khoá, sau đó xin tiếp được", n1 == 1 and s.n_kreq == 2, (n1, s.n_kreq))
s = ses(last_key_sent=Clk.time() - 5, last_restart=Clk.time() - 5); s.enc.cmd_ok = False; s._rtc_pli()
ck("2h. PLI mà bộ nén không hiểu K, > 2,5 giây chưa có khung khoá → bật lại như cũ", s.restart_req == "key")
PRV = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "Preview")
ck("2i. cả 2 chỗ nhận C_KEYFRAME (phiên điều khiển + ô xem trước — Preview kế thừa Session) đều qua _ask_key, không còn bật lại bộ nén thẳng",
   SESS.count("self._ask_key()") == 1 and ast.get_source_segment(SRC, PRV).count("self._ask_key()") == 1 and PRV.bases[0].id == "Session"
   and 'self.last_key_sent > 1.5 and time.time() - self.last_restart > 1.5: self.restart_req = "key"' not in SRC)

print("3. phát hành")
gb = int(re.search(r"cb-gen:\s*(\d+)", SRC).group(1))
SUA = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
GUARD = open(os.path.join(ROOT, ".github", "guard", "check.py"), encoding="utf-8").read()
ck("3a. bluestream cb-gen ≥ 2026122204 · sua-tat-ca 22/12d · MUST (sua-tat-ca + guard) có cmd_jar_ok + _ask_key",
   gb >= 2026122204 and re.search(r'VER = "(?:22/12[d-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"', SUA) and SUA.count('"def cmd_jar_ok(", "def _ask_key("') >= 1 and GUARD.count('"def cmd_jar_ok(", "def _ask_key("') >= 1, gb)
ck("3b. máy thật (real_stream) giữ nguyên cách 21/12r10 (không đụng)",
   "min(30.0 if self.real else 5.0, float(iframe))" in open(os.path.join(ROOT, "realphone", "real_stream.py"), encoding="utf-8").read())

print(f"\n{OK[0]} đạt · {len(bad)} lỗi"); sys.exit(1 if bad else 0)
