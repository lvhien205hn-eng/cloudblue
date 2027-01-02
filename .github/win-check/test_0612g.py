# -*- coding: utf-8 -*-
"""06/12g — 4G MƯỢT: bộ nén scrcpy nhận lệnh TẠI CHỖ (scrcpy-server-cbsec + CbCmd)
   Trước: đổi bitrate theo mạng khách / xin khung khoá (mất gói, đường UDP báo PLI) = TẮT rồi BẬT lại scrcpy → đứng hình 0,3–1 giây mỗi lần.
   Nay: 'K' → khung IDR ngay (MuMu 15 đo thật: 15–19 ms) · 'B'+int32 → đổi bitrate tại chỗ (4 Mbps → 600 kbps → 3 Mbps, không khung nào trễ > 62 ms).
   1. Mã nguồn Java (CbCmd + 2 chỗ vá SurfaceEncoder / DesktopConnection) · sec-check dựng kèm
   2. windows/scrcpy-server-cbsec đúng md5 ghim · có lớp CbCmd + dòng "CBCMD on"
   3. ScrcpyVideo: _srvlog nhận "CBCMD on" · request_key / set_rate (socket giả) · chọn jar (cmd_jar / cmd_mark_bad) · dòng lệnh
   4. Session: _kcmd · _rate_live (chỉ đổi bitrate → tại chỗ; đổi cỡ hình / số khung / khai khung / bộ nén cũ → bật lại như cũ)
   5. Vòng chính: restart_req "quality" + "mạng ổn → tăng" thử tại chỗ trước · PLI / chờ khung khoá dùng K · cbsec không ra hình → scrcpy gốc
   6. Phát hành: BS_SUB 06/12g · sua-tat-ca VER / FILES / MUST / MARK_RUN · guard · cb-gen
   7. Đường UDP: SPS khai "không xếp lại khung" (bộ giải mã Android xuất khung ngay) · S_STATS có "la" (khung cuối gửi cách đây bao lâu)
      → app PC / web / Android chỉ báo "đứng hình UDP" khi máy chủ gửi khung SAU khung cuối nó nhận (S10 màn đứng yên: về TCP oan sau 3–55 giây)
"""
import ast, hashlib, importlib.util, io, os, re, struct, sys, types, zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


BSS = rd("windows", "bluestream.py")
BSM = ast.parse(BSS)


def pick(names, g):
    """chép các hàm / lớp / gán cấp trên cùng của bluestream có tên trong names vào g."""
    body = [n for n in BSM.body if (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names)
            or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
    exec(compile(ast.Module(body=body, type_ignores=[]), "bluestream.py", "exec"), g)
    return g


# ========================================================================= 1
print("1. Mã nguồn Java (CbCmd)")
J = lambda f: rd(".github", "sec-check", "scrcpy", f)
CB, SE, DC = J("CbCmd.java"), J("SurfaceEncoder.java"), J("DesktopConnection.java")
ck("CbCmd: 'K' → PARAMETER_KEY_REQUEST_SYNC_FRAME · 'B' + readInt → PARAMETER_KEY_VIDEO_BITRATE · kẹp 100 kbps … 60 Mbps",
   "c == 'K'" in CB and "requestKey()" in CB and "c == 'B'" in CB and "in.readInt()" in CB
   and "PARAMETER_KEY_REQUEST_SYNC_FRAME" in CB and "PARAMETER_KEY_VIDEO_BITRATE" in CB and "MIN_BPS = 100_000" in CB and "MAX_BPS = 60_000_000" in CB)
ck("CbCmd: báo 'CBCMD on' (Ln.w — máy chủ chạy log_level=warn) · luồng nền daemon · 1 luồng / tiến trình · lỗi không làm sập scrcpy",
   'Ln.w("CBCMD on K B")' in CB and "t.setDaemon(true)" in CB and "if (started || socket == null)" in CB and CB.count("catch (Throwable e)") >= 3)
ck("CbCmd: lệnh B tới lúc bộ nén đang bật lại → nhớ, áp khi attach + khi cấu hình lại (bitRate(def))",
   "public static void attach(MediaCodec c)" in CB and "if (b > 0) {\n            setBitRate(c, b);" in CB and "public static int bitRate(int def)" in CB)
ck("SurfaceEncoder: CHỈ thêm KEY_BIT_RATE = CbCmd.bitRate(videoBitRate) · attach sau start() · detach trong finally quanh encode()",
   "format.setInteger(MediaFormat.KEY_BIT_RATE, CbCmd.bitRate(videoBitRate));" in SE and "mediaCodec.start();\n                    CbCmd.attach(mediaCodec);" in SE
   and "alive = encode(mediaCodec, streamer);\n                    } finally {\n                        CbCmd.detach(mediaCodec);" in SE and SE.count("CloudBlue") == 4)
ck("DesktopConnection: CHỈ thêm CbCmd.listen(videoSocket) trong hàm dựng", "CbCmd.listen(videoSocket); // CloudBlue 06/12g" in DC and DC.count("CbCmd.listen(") == 1)
WF = rd(".github", "workflows", "sec-check.yml")
ck("sec-check dựng scrcpy 2.4 kèm CbCmd / SurfaceEncoder / DesktopConnection",
   ".github/sec-check/scrcpy/CbCmd.java .github/sec-check/scrcpy/SurfaceEncoder.java .github/sec-check/scrcpy/DesktopConnection.java" in WF)

# ========================================================================= 2
print("2. windows/scrcpy-server-cbsec")
jar = open(os.path.join(ROOT, "windows", "scrcpy-server-cbsec"), "rb").read()
pin = re.search(r'SEC_FILE = \("scrcpy-server-cbsec", "([0-9a-f]{32})"\)', BSS)
ck("md5 file phát hành == md5 ghim SEC_FILE", pin and hashlib.md5(jar).hexdigest() == pin.group(1), (hashlib.md5(jar).hexdigest(), pin and pin.group(1)))
dex = zipfile.ZipFile(io.BytesIO(jar)).read("classes.dex")
ck("jar có lớp CbCmd + CbSec + dòng 'CBCMD on K B'", b"Lcom/genymobile/scrcpy/CbCmd;" in dex and b"Lcom/genymobile/scrcpy/CbSec;" in dex and b"CBCMD on K B" in dex)

# ========================================================================= 3
print("3. ScrcpyVideo · cmd_jar")
LOG = []
CLK = [1.8e9]
g = {"time": types.SimpleNamespace(time=lambda: CLK[0], monotonic=lambda: CLK[0]), "struct": struct, "os": os, "log": lambda *a: LOG.append(" ".join(str(x) for x in a)),
     "RTC": "R", "SEC_FILE": ("scrcpy-server-cbsec", "77e883ba"), "SEC_DEV": "/data/local/tmp/x.jar", "STREAM_CMD": True, "CMD_BAD_S": 6 * 3600,
     "AdbGone": type("AdbGone", (Exception,), {}), "_sec_mark": lambda *a: None, "_sec_say": lambda *a: None, "sec_bad": lambda *a: None,
     "_cbv_stat": lambda t: None, "threading": __import__("threading"),
     "KEY_DIP": 0.4, "KEY_DIP_MAX_S": 0.4, "OVER_ON": True, "OVER_WIN": 0.5, "OVER_MIN_K": 250, "OVER_PK": 6, "OVER_LO": 0.35, "OVER_LO0": 0.6}   # 22/12f
pick({"ScrcpyVideo", "cmd_jar", "cmd_mark_bad", "_CMD_BAD", "_CMD_JAR", "_CMD_SAID"}, g)
SV = g["ScrcpyVideo"]


class Sock:
    def __init__(self, fail=False): self.out = b""; self.fail = fail
    def sendall(self, b):
        if self.fail: raise OSError("đứt")
        self.out += b


class Proc:
    def __init__(self, alive=True, lines=()): self.alive = alive; self.stdout = io.BytesIO(b"".join(lines))
    def poll(self): return None if self.alive else 1


def mkv(kind="scrcpy", cmd_ok=False, sock=None, proc=None):
    v = SV.__new__(SV)
    v.kind, v.cmd_ok, v.sock, v.proc, v.stopped, v.kbps, v.serial, v.sec = kind, cmd_ok, sock, proc, False, 4000, "127.0.0.1:16384", None
    v.ov, v._cmd_lk, v._over, v._dip_t, v.frames_in, v._ov_w, v._ov_skip = False, __import__("threading").Lock(), 1.0, 0.0, 0, None, 0.0   # 22/12f: phiên Wi-Fi (không bù)
    return v


v = mkv(proc=Proc(lines=[b"[server] WARN: CBCMD on K B\n", b"[server] WARN: thu\n"]))
v._srvlog(v.proc)
ck("_srvlog: dòng 'CBCMD on' → cmd_ok = True · ghi nhật ký 1 lần / 6 giờ · dòng khác vẫn ghi như cũ",
   v.cmd_ok and sum("nhận lệnh tại chỗ" in x for x in LOG) == 1 and any("thu" in x for x in LOG), LOG)
v2 = mkv(proc=Proc(lines=[b"[server] WARN: CBCMD on K B\n"])); v2._srvlog(v2.proc)
ck("_srvlog: máy đó báo lần 2 trong 6 giờ → không ghi lại", v2.cmd_ok and sum("nhận lệnh tại chỗ" in x for x in LOG) == 1)
s = Sock(); v = mkv(sock=s, proc=Proc())
ck("request_key: scrcpy gốc (chưa CBCMD) → False, không gửi gì", v.request_key() is False and s.out == b"")
v.cmd_ok = True
v.t_cmd = 0.0
ck("request_key: scrcpy cbsec → gửi 'K' + ghi t_cmd", v.request_key() is True and s.out == b"K" and v.t_cmd == CLK[0])
vk = mkv("cbv", False, Sock(), Proc()); vk.t_cmd = 0.0
ck("request_key: cbvideo → gửi 'K', KHÔNG ghi t_cmd (chốt 5 giây chỉ cho bản cbsec)", vk.request_key() is True and vk.sock.out == b"K" and vk.t_cmd == 0.0)
s = Sock(); v = mkv(cmd_ok=True, sock=s, proc=Proc())
ok1 = v.set_rate(600)
ck("set_rate(600): gửi 'B' + int32 BE 600000 · ghi kbps + lúc gửi lệnh (t_cmd)", ok1 and s.out == b"B" + struct.pack(">i", 600000) and v.kbps == 600 and v.t_cmd == CLK[0], s.out)
s.out = b""; v.set_rate(50); v.set_rate(99999)
ck("set_rate kẹp 100 … 60000 kbps", s.out == b"B" + struct.pack(">i", 100000) + b"B" + struct.pack(">i", 60000000), s.out)
ck("set_rate: chưa CBCMD / cbvideo / tiến trình đã thoát / không socket / socket lỗi / đã dừng → False",
   mkv(sock=Sock(), proc=Proc()).set_rate(500) is False
   and (mkv("cbv", True, Sock(), Proc()).set_rate(500) is False or "06/12i: cbvideo (Android 9) bản mới cũng báo" in BSS)   # 06/12i: cbvideo mới nhận B
   and mkv(cmd_ok=True, sock=Sock(), proc=Proc(False)).set_rate(500) is False and mkv(cmd_ok=True, sock=None, proc=Proc()).set_rate(500) is False
   and mkv(cmd_ok=True, sock=Sock(True), proc=Proc()).set_rate(500) is False)
vs = mkv(cmd_ok=True, sock=Sock(), proc=Proc()); vs.stopped = True
ck("set_rate: phiên đã dừng → False", vs.set_rate(500) is False)

PUSH = []
g["ensure_cmd_file"] = lambda wait=True: True
g["_push_pinned"] = lambda serial, fp, dev, what: PUSH.append((serial, dev, what))
cj = g["cmd_jar"]
ck("cmd_jar: lần đầu chép bản cbsec (đúng đường dẫn có md5) rồi nhớ · bật lại nhanh (push=False) dùng lại",
   cj("A") is True and PUSH == [("A", "/data/local/tmp/x.jar", "scrcpy-cbsec")] and cj("A", push=False) is True and len(PUSH) == 1)
ck("cmd_jar: máy chưa chép + bật lại nhanh → False (không hỏi adb)", cj("B", push=False) is False and len(PUSH) == 1)
g["ensure_cmd_file"] = lambda wait=True: False
ck("cmd_jar: máy chủ chưa tải xong file cbsec → False (scrcpy gốc)", cj("C") is False)
# ensure_cmd_file: chỉ cần file jar, KHÔNG phụ thuộc STREAM_SECURE (win90 máy thật đặt STREAM_SECURE=0 → 06/12g bản đầu không dùng được lệnh)
import tempfile
TD = tempfile.mkdtemp(prefix="cb0612g_")
gf = {"os": os, "time": types.SimpleNamespace(time=lambda: CLK[0]), "threading": __import__("threading"), "hashlib": hashlib, "log": g["log"],
      "RTC": TD, "SEC_FILE": ("scrcpy-server-cbsec", hashlib.md5(b"jar-thu").hexdigest()), "SEC_ON": False,
      "CBV_API": "http://127.0.0.1:9/x/", "CBV_RAW": "http://127.0.0.1:9/y/", "urllib": __import__("urllib.request")}
pick({"ensure_cmd_file", "_CMDF", "_md5_file"}, gf)
ck("ensure_cmd_file: chưa có file + tải lỗi → False + ghi nhật ký · 10 phút sau mới thử lại", gf["ensure_cmd_file"](True) is False
   and any("chưa tải được scrcpy-server-cbsec" in x for x in LOG) and gf["ensure_cmd_file"](True) is False)
open(os.path.join(TD, "scrcpy-server-cbsec"), "wb").write(b"jar-thu")
ck("ensure_cmd_file: file đúng md5 → True dù SEC_ON=False (STREAM_SECURE=0) · không cần file cpsu", gf["ensure_cmd_file"](False) is True)
open(os.path.join(TD, "scrcpy-server-cbsec"), "wb").write(b"jar-cu"); gf["_CMDF"]["ok"] = False
ck("ensure_cmd_file(wait=False): file sai md5 → False ngay (tải ở luồng nền, khách không phải chờ)", gf["ensure_cmd_file"](False) is False)
ck("cmd_jar dùng ensure_cmd_file (không dùng ensure_sec_files) · lúc khởi động tải sẵn khi STREAM_CMD",
   "if not push or not ensure_cmd_file(wait=False): return False" in BSS and "if STREAM_CMD and not SELFTEST: ensure_cmd_file(wait=False)" in BSS)
g["ensure_cmd_file"] = lambda wait=True: True
def bad_push(*a): raise RuntimeError("push lỗi")
g["_push_pinned"] = bad_push
ck("cmd_jar: chép lỗi → False + ghi nhật ký (scrcpy gốc)", cj("D") is False and any("chép scrcpy-cbsec lỗi" in x for x in LOG))
def gone_push(*a): raise g["AdbGone"]("mất adb")
g["_push_pinned"] = gone_push
try: cj("E"); ck("cmd_jar: AdbGone ném tiếp (máy tắt → nơi gọi xử lý như cũ)", False)
except g["AdbGone"]: ck("cmd_jar: AdbGone ném tiếp (máy tắt → nơi gọi xử lý như cũ)", True)
g["cmd_mark_bad"]("A", "dừng khi chưa ra khung")
ck("cmd_mark_bad: máy đó về scrcpy gốc 6 giờ (cmd_jar → False, xoá nhớ đã chép) · hết hạn → thử lại",
   cj("A", push=False) is False and g["_CMD_BAD"]["A"] == CLK[0] + 6 * 3600 and "A" not in g["_CMD_JAR"])
g["cmd_mark_bad"]("F", "không bật được", 1800)
ck("cmd_mark_bad(secs=1800): lỗi lúc bật → 30 phút", g["_CMD_BAD"]["F"] == CLK[0] + 1800 and any("30 phút" in x for x in LOG))
g["STREAM_CMD"] = False
g["_push_pinned"] = lambda *a: PUSH.append(a)
ck("STREAM_CMD=0 → không dùng bản cbsec", cj("G") is False)
g["STREAM_CMD"] = True

src_sv = ast.get_source_segment(BSS, [n for n in BSM.body if isinstance(n, ast.ClassDef) and n.name == "ScrcpyVideo"][0])
ck("start(): cmdjar cho scrcpy (máy ảo + ĐIỆN THOẠI THẬT) · không màn ảo bảo mật · bật lại nhanh không chép",
   'self.cmdjar = (self.kind == "scrcpy" and self.sec is None\n                       and cmd_jar(self.serial, push=not self.quick))' in src_sv)
ck("_launch: CLASSPATH bản cbsec khi màn ảo bảo mật HOẶC cmdjar · điện thoại thật: lệnh rút gọn cũng chạy bản cbsec khi cmdjar",
   'CLASSPATH={SEC_DEV if (self.sec is not None or self.cmdjar) else JAR_DEV}' in src_sv and "cmd = scrcpy_short_cmd(SEC_DEV if self.cmdjar else JAR_DEV," in src_sv)
_ns = {}
exec(compile(ast.Module(body=[n for n in BSM.body if isinstance(n, (ast.FunctionDef, ast.Assign)) and getattr(n, "name", None) == "scrcpy_short_cmd"
                              or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SCRCPY_ARGS_MAX" for t in n.targets))], type_ignores=[]), "bluestream.py", "exec"), _ns)
_c = _ns["scrcpy_short_cmd"]("/data/local/tmp/scrcpy-server-cbsec-77e883ba28065b40.jar", 0x7FFFFFFF, 1600, 60, 60000, 0.33, 60)
ck("lệnh rút gọn với đường dẫn bản cbsec dài: phần đối số sau CLASSPATH vẫn ≤ SCRCPY_ARGS_MAX (S10 Android 12 sập khi dài)",
   len(_c.split(" ", 1)[1]) <= _ns["SCRCPY_ARGS_MAX"] and _c.startswith("CLASSPATH=/data/local/tmp/scrcpy-server-cbsec-"), (len(_c.split(" ", 1)[1]), _c))
ck("start(): bản cbsec không bật được → cmd_mark_bad 30 phút + chạy lại NGAY bằng scrcpy gốc (trước nhánh màn ảo bảo mật)",
   'if self.cmdjar and not self.stopped:' in src_sv and 'cmd_mark_bad(self.serial, f"không bật được' in src_sv
   and src_sv.index("if self.cmdjar and not self.stopped:") < src_sv.index("if self.sec is None or self.stopped: raise"))

# ========================================================================= 4
print("4. Session · _kcmd · _rate_live")
g4 = dict(g)
g4.update({"PRESETS": {}, "_scr_max": lambda cw, ch, m: m - (m % 16), "DIMS_LAG_S": 20.0,
           "DIMS_UP_LAG_S": 15.0, "RTC_EV": True, "rtc_mob": lambda s: False})     # 22/12c: hoãn đổi cỡ khi TĂNG chỉ cho 4G/5G đi UDP (thử ở test_2212d)
SESS = [n for n in BSM.body if isinstance(n, ast.ClassDef) and n.name == "Session"][0]
meth = [n for n in SESS.body if isinstance(n, ast.FunctionDef) and n.name in ("_cbv", "_kcmd", "_rate_live", "_dims_check", "_cbv_key", "_kbps_start", "_unpark", "_rate_save", "_rate_key", "_mem_ok", "_rtc_idle_key")]
cls = ast.ClassDef(name="S", bases=[], keywords=[], body=meth, decorator_list=[])
exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])), "bluestream.py", "exec"), g4)
S = g4["S"]; g4["CBV_KEY_GAP"] = 0.25
SS = ast.get_source_segment(BSS, SESS)


def mks(enc, dims=(720, 1280, 30, 900), decl=30):
    o = S.__new__(S)
    o.enc, o.closed, o.kbps, o.name, o.rtc_on, o.wait_key, o._kq_t, o.n_kreq = enc, False, 1500, "Máy thử", False, False, 0.0, 0
    o.src = types.SimpleNamespace(cw=720, ch=1280); o._dims_due = 0.0; o.restart_req = None
    o._dims = lambda: dims; o._decl = lambda fps, now=None: decl; o.t_rate0 = 0.0
    return o


def venc(cmd_ok=True, msz=1280, fps=30, decl=30):
    e = mkv(cmd_ok=cmd_ok, sock=Sock(), proc=Proc()); e.max_size, e.fps, e.decl, e.enc = msz, fps, decl, "scrcpy"; return e


e = venc(); o = mks(e)
ck("_kcmd: scrcpy cbsec (cmd_ok) → True · scrcpy gốc → False · cbvideo → True",
   o._kcmd() is True and mks(venc(False))._kcmd() is False and mks(types.SimpleNamespace(enc="cbvideo"))._kcmd() is True)
LOG.clear()
ck("_rate_live: chỉ đổi bitrate (cỡ 1280 / 30 khung / khai 30 giữ nguyên) → gửi 'B' 900 kbps, KHÔNG bật lại · ghi nhật ký",
   o._rate_live() is True and e.sock.out == b"B" + struct.pack(">i", 900000) and o.kbps == 900 and o.t_rate0 == CLK[0]
   and any("đổi bitrate tại chỗ 1500 → 900 kbps" in x for x in LOG), (e.sock.out, LOG))
ck("_rate_live: KHÔNG xin khung khoá kèm theo (IDR là khung to nhất — trên 4G dễ giật)", b"K" not in e.sock.out)
e2 = venc(); ck("_rate_live: mức mới đổi cỡ hình (AUTO_TIERS hạ độ nét) → False (bật lại như cũ)", mks(e2, dims=(480, 848, 30, 500))._rate_live() is False and e2.sock.out == b"")
e3 = venc(); ck("_rate_live: mức mới đổi số khung (< 700 kbps → 20 khung) → False", mks(e3, dims=(720, 1280, 20, 600))._rate_live() is False and e3.sock.out == b"")
e4 = venc(); ck("_rate_live: khai khung đổi → False", mks(e4, decl=20)._rate_live() is False and e4.sock.out == b"")
ck("_rate_live: scrcpy gốc / cbvideo / WGC (Encoder) / phiên đóng → False",
   mks(venc(False))._rate_live() is False and mks(types.SimpleNamespace(enc="cbvideo", cmd_ok=True))._rate_live() is False
   and mks(None)._rate_live() is False and (lambda x: (setattr(x, "closed", True), x._rate_live())[1])(mks(venc())) is False)
e5 = venc(); e5.proc = Proc(False)
ck("_rate_live: tiến trình scrcpy vừa thoát → False (bật lại)", mks(e5)._rate_live() is False)
def boom(): raise RuntimeError("x")
o6 = mks(venc()); o6._dims = boom
ck("_rate_live: tính mức lỗi → False (bật lại như cũ, không sập vòng chính)", o6._rate_live() is False)
# --- hạ vì nghẽn mà mức mới phải đổi cỡ hình: hạ bitrate tại chỗ NGAY, giữ cỡ, 20 giây sau mạng vẫn yếu mới bật lại
LOG.clear(); ed = venc(); od = mks(ed, dims=(480, 848, 20, 500)); od.kbps = 4000
ck("_rate_live(defer=True): HẠ mà đổi cỡ hình → gửi 'B' 500 kbps ngay, giữ cỡ · hẹn đổi cỡ sau 20 giây · ghi nhật ký",
   od._rate_live(defer=True) is True and ed.sock.out == b"B" + struct.pack(">i", 500000) and od.kbps == 500 and od._dims_due == CLK[0] + 20.0
   and any("hạ bitrate tại chỗ 4000 → 500 kbps, giữ cỡ hình" in x for x in LOG), (ed.sock.out, od._dims_due, LOG))
eu = venc(); eu.kbps = 500; ou = mks(eu, dims=(1080, 1920, 30, 3000)); ou.kbps = 500
ck("_rate_live(defer=True): TĂNG mà đổi cỡ → False (bật lại như cũ — mạng khoẻ)", ou._rate_live(defer=True) is False and eu.sock.out == b"")
g4["DIMS_LAG_S"] = 0.0; e0 = venc(); o0 = mks(e0, dims=(480, 848, 20, 500)); o0.kbps = 4000
ck("STREAM_DIMS_LAG_S=0 → hạ mà đổi cỡ thì bật lại ngay như trước", o0._rate_live(defer=True) is False and e0.sock.out == b"")
g4["DIMS_LAG_S"] = 20.0
od.restart_req = None; CLK[0] += 10
ck("_dims_check: chưa tới hạn → không làm gì", od._dims_check(CLK[0]) is False and od.restart_req is None and od._dims_due > 0)
CLK[0] += 11
ck("_dims_check: tới hạn, mạng vẫn cần cỡ nhỏ → restart_req 'dims' (22/12c: bật lại thẳng 1 lần ở cỡ mới) · xoá hẹn",
   od._dims_check(CLK[0]) is True and od.restart_req == "dims" and od._dims_due == 0.0)
er = venc(); orr = mks(er, dims=(720, 1280, 30, 1500)); orr._dims_due = CLK[0] - 1
ck("_dims_check: tới hạn mà mạng đã khoẻ lại (mức hiện tại về đúng cỡ đang chạy) → chỉ đổi bitrate tại chỗ, KHÔNG bật lại",
   orr._dims_check(CLK[0]) is False and orr.restart_req is None and orr._dims_due == 0.0 and er.sock.out == b"B" + struct.pack(">i", 1500000))
ob = mks(venc(), dims=(480, 848, 20, 500)); ob._dims_due = CLK[0] - 1; ob.restart_req = "key"
ck("_dims_check: đang có yêu cầu bật lại khác → để vòng chính xử lý, không đè", ob._dims_check(CLK[0]) is False and ob.restart_req == "key")
# --- mức bắt đầu: app báo tốc độ thấp (Android 4G sóng yếu hay báo 400–500 kbps) → không bắt đầu dưới START_MIN_KBPS
g4.update({"MIN_KBPS": 180, "START_MIN_KBPS": 700, "DL_HINT_MAX": 2500, "AUTO_CELL_KBPS": 1500, "WS_START_KBPS": 1500})
def ks(q="auto", net="", dl=0, kind="direct"):
    o = S.__new__(S); o.q, o.net, o.dl, o.link = q, net, dl, types.SimpleNamespace(kind=kind); return o._kbps_start()
ck("_kbps_start: 4G + app báo 450 kbps → bắt đầu 700 (trước: 300 = 480p 15 khung, mờ + giật)", ks(net="c", dl=450) == 700, ks(net="c", dl=450))
ck("_kbps_start: báo 2000 kbps → 1200 (60%) · 4G không báo → 1500 · wifi không báo → None (trần) · chọn tay → None",
   ks(dl=2000) == 1200 and ks(net="c") == 1500 and ks(net="w") is None and ks(q="hd", net="c", dl=450) is None, (ks(dl=2000), ks(net="c"), ks(net="w")))
ck("START_MIN_KBPS: cloudphone.conf STREAM_START_MIN_KBPS (mặc định 700, không dưới MIN_KBPS + 120)",
   'START_MIN_KBPS = max(MIN_KBPS + 120, _int_conf("STREAM_START_MIN_KBPS", 700))' in BSS
   and "k = min(k or 10 ** 9, max(START_MIN_KBPS, int(self.dl * 0.6)))" in BSS and BSS.index("START_MIN_KBPS = ") > BSS.index("MIN_KBPS = max("))
# --- hết ĐẬU phiên (app vuốt quay lại máy: limit(0, 0)) → về mức trước khi đậu, không kẹt 300 kbps
def up(pre, cur, q="auto", req=0):
    o = S.__new__(S); o.q, o.kbps_req, o.kbps_cur, o.name, o._kbps_pre = q, req, cur, "Máy thử", pre; return o
LOG.clear(); u1 = up((2400,), 300)
ck("_unpark: đậu lúc 2400 kbps, máy chủ đang kẹt 300 → về 2400 + ghi nhật ký · xoá mức nhớ đậu",
   u1._unpark(300) is True and u1.kbps_cur == 2400 and u1._kbps_pre is None and any("hết đậu phiên → về 2400 kbps" in x for x in LOG), (u1.kbps_cur, LOG))
u2 = up((None,), 300); u2._unpark(300)
ck("_unpark: đậu lúc đang ở trần (None) → về trần", u2.kbps_cur is None)
u3 = up((900,), 1500); u3._unpark(300)
ck("_unpark: mức hiện tại cao hơn mức trước khi đậu → giữ mức cao hơn", u3.kbps_cur == 1500)
LOG.clear(); u4 = up((3000,), None); u4._unpark(300)
ck("_unpark: hiện đang ở trần (None — wifi, không nhớ mức yếu) → giữ trần, không hạ về mức trước khi đậu · không ghi nhật ký",
   u4.kbps_cur is None and not any("hết đậu phiên" in x for x in LOG), (u4.kbps_cur, LOG))
ck("_unpark: chưa từng đậu / vẫn đang đậu / chất lượng chọn tay → không đổi",
   up(None, 300)._unpark(300) is False and up((2400,), 300, req=300)._unpark(300) is False and up((2400,), 300)._unpark(0) is False
   and up((2400,), 300, q="hd")._unpark(300) is False)
g4["_RATE_MEM"] = {}; g4["RATE_MEM_S"] = 900.0; g4["RATE_MEM_LONG_S"] = 21600.0
rs = S.__new__(S); rs.q, rs.kbps_cur, rs.kbps_req, rs.rtc_on, rs.net, rs.pid = "auto", 300, 300, False, "c", "p1"
rs.me = {"uid": "u1"}; rs.link = types.SimpleNamespace(kind="direct"); rs.hold_until = rs.hold_s = rs.last_cong = 0.0
rs.ceil_kbps = 0; rs.ceil_until = rs.ceil_s = 0.0
rs._rate_save(1)
ck("_rate_save: app đang tự giới hạn (đậu phiên 300 kbps) → KHÔNG nhớ thành 'mạng yếu' (lần mở sau không bắt đầu 300)", g4["_RATE_MEM"] == {})
rs.kbps_req = 0; rs._rate_save(1)
ck("_rate_save: hết giới hạn → nhớ như cũ", g4["_RATE_MEM"].get(("u1", "p1", "direct:c"), {}).get("k") == 300)
ck("C_QUALITY: kbps 0 → >0 nhớ mức đang chạy (_kbps_pre) TRƯỚC khi tính lại · sau _rate_load gọi _unpark(prev_req)",
   'old_q = self.q; prev_req = self.kbps_req' in SS and 'if self.kbps_req and not prev_req: self._kbps_pre = (self.kbps_cur,)' in SS
   and SS.index("self._kbps_pre = (self.kbps_cur,)") < SS.index("self.kbps_cur = self._kbps_start(); self.restart_req = \"quality\"")
   and "self.ceil_kbps = 0; self._rate_load()    # app tự xin 30 khung (máy khách giải mã không kịp) → giữ mức đã dò\n                    self._unpark(prev_req)" in SS)
# --- đường UDP + màn đứng yên (S10 đo thật 0,25–2,5 khung/giây) → > 1 giây chưa có khung thì xin 1 khung khoá (app không báo "UDP đứng" oan)
g4["RTC_IDLE_KEY_S"] = 1.0
def ik(rtc=True, cmd=True, t_au=0.0, prev=False):
    e = venc(cmd_ok=cmd); o = mks(e); o.rtc_on, o.rtc_on_t, o.t_au, o.is_preview, o._kq_t = rtc, CLK[0] - 30, t_au, prev, 0.0; return o, e
oi, ei = ik(t_au=CLK[0] - 1.2)
ck("_rtc_idle_key: UDP + bản cbsec + 1,2 giây chưa có khung → gửi 'K' · lần kế ≥ 1 giây sau",
   oi._rtc_idle_key(CLK[0]) is True and ei.sock.out == b"K" and oi._rtc_idle_key(CLK[0] + 0.5) is False and oi._rtc_idle_key(CLK[0] + 1.1) is True
   and ei.sock.out == b"KK", ei.sock.out)
ck("_rtc_idle_key: khung vừa đi < 1 giây · TCP · scrcpy gốc · xem trước · vừa lên UDP < 1 giây → không gửi",
   ik(t_au=CLK[0] - 0.5)[0]._rtc_idle_key(CLK[0]) is False and ik(rtc=False, t_au=0)[0]._rtc_idle_key(CLK[0]) is False
   and ik(cmd=False)[0]._rtc_idle_key(CLK[0]) is False and ik(prev=True)[0]._rtc_idle_key(CLK[0]) is False
   and (lambda o: (setattr(o, "rtc_on_t", CLK[0] - 0.3), o._rtc_idle_key(CLK[0]))[1])(ik()[0]) is False)
g4["RTC_IDLE_KEY_S"] = 0.0
ck("STREAM_RTC_IDLE_KEY_S=0 → tắt", ik()[0]._rtc_idle_key(CLK[0]) is False)
g4["RTC_IDLE_KEY_S"] = 1.0
ck("vòng chính gọi _rtc_idle_key mỗi nhịp · _send_au đường UDP ghi t_au · hằng RTC_IDLE_KEY_S trong conf",
   "self._dims_check(time.time()); self._rtc_idle_key(time.time())" in SS and re.search(r"self\.sent \+= 1; self\.bytes \+= len\(data\); self\.t_au = (time\.time\(\)|now_)$", SS, re.M)
   and 'RTC_IDLE_KEY_S = max(0.0, _float_conf("STREAM_RTC_IDLE_KEY_S", 0.0))' in BSS)   # mặc định TẮT (S10 thật: K lúc màn đứng yên → lần chạm sau thành khung khoá to)
e7 = venc(); o7 = mks(e7)
ck("_cbv_key: scrcpy cbsec → gửi 'K' (xin IDR ngay, khỏi bật lại)", o7._cbv_key(force=True) is True and e7.sock.out == b"K")

# ========================================================================= 5
print("5. Vòng chính / PLI / chờ khung khoá")
SS = ast.get_source_segment(BSS, SESS)
ck("restart_req 'quality' → thử đổi tại chỗ trước (HẠ: được giữ cỡ hình), không được mới bật lại · lý do khác (key / size…) bật lại như cũ · mỗi nhịp xem hạn đổi cỡ",
   'rq = self.restart_req; self.restart_req = None\n                    down = rq == "quality" and self.kbps_cur is not None and int(self.kbps_cur) < int(self.kbps or 0)\n'
   '                    if not (rq == "quality" and self._rate_live(defer=down)): await self.restart_video()' in SS
   and "\n                self._dims_check(time.time()); self._rtc_idle_key(time.time())\n" in SS)
ck("restart_video xoá hẹn đổi cỡ · Session khởi tạo _dims_due", "self.n_restart += 1; self._dims_due = 0.0" in SS and "        self._dims_due = 0.0  " in SS)
ck("bản cbsec: bộ nén dừng trong CMD_DIE_S (5 giây) sau lệnh K / B → máy đó về scrcpy gốc 6 giờ (bộ nén Samsung / máy lạ không chịu lệnh)",
   'if getattr(self.enc, "cmdjar", False) and time.time() - float(getattr(self.enc, "t_cmd", 0.0) or 0.0) < CMD_DIE_S:' in SS
   and ('cmd_mark_bad(self.serial, "bộ nén dừng ngay sau lệnh đổi bitrate / khung khoá")' in SS            # 06/12h: qua cmd_strike (2 lần / 30 phút)
        or 'cmd_strike(self.serial, "bộ nén dừng ngay sau lệnh đổi bitrate / khung khoá")' in SS) and re.search(r"^CMD_DIE_S = 5\.0 ", BSS, re.M)
   and re.search(r'^DIMS_LAG_S = max\(0\.0, _float_conf\("STREAM_DIMS_LAG_S", 20\.0\)\)', BSS, re.M))
ck("'mạng ổn → tăng' → tại chỗ trước", 'log(f"  {self.name}: mạng ổn → tăng lên {self.kbps_cur} kbps")\n                    if not self._rate_live(): await self.restart_video()' in SS)
ck("PLI đường UDP · về TCP · bỏ khung · chờ khung khoá: dùng _kcmd (cbvideo + scrcpy cbsec) — không còn chỗ nào chỉ riêng cbvideo",
   "if now - float(self._kq_t or 0.0) >= RTC_PLI_GAP: self._cbv_key(force=True)" in SS and "if self._kcmd(): self._cbv_key()                      # 27/11f" in SS
   and "elif self._kcmd():" in SS and "return self.a9 and not self._kcmd()" in SS and "if not self._kcmd() or (not force" in SS
   and "if self._cbv(): self._cbv_key(" not in SS)
ck("bản cbsec dừng khi chưa ra khung → cmd_mark_bad + bật lại (scrcpy gốc) TRƯỚC các cách xử lý khác",
   ('getattr(self.enc, "cmdjar", False):\n                        cmd_mark_bad(self.serial, "dừng khi chưa ra khung")' in SS
    or 'getattr(self.enc, "cmdjar", False):\n                        cmd_strike(self.serial, "dừng khi chưa ra khung")' in SS)        # 06/12h: cmd_strike
   and SS.index('(self.serial, "dừng khi chưa ra khung")') < SS.index("# 05/12b: khai frame-rate mà scrcpy dừng khi chưa ra khung"))
ck("STREAM_CMD đọc từ cloudphone.conf (mặc định BẬT)", 'STREAM_CMD = (C.get("STREAM_CMD") or "1").strip().lower() not in ("0", "off", "false", "no")' in BSS)

# ========================================================================= 6
print("7. Đường UDP: SPS khai 'không xếp lại khung' · số la (khung cuối gửi) · quy tắc đứng hình app PC / web")
g7 = pick({"_Bits", "_BitW", "_rbsp", "_ebsp", "_sps_vui_scan", "_rbsp_tail_ok", "_sps_low_delay", "_sps_dims", "_au_low_delay", "_VUI_CACHE"}, {"re": re})
low, scan, au, dims = g7["_sps_low_delay"], g7["_sps_vui_scan"], g7["_au_low_delay"], g7["_sps_dims"]
SC4 = bytes([0, 0, 0, 1])


def cut(h, at):
    """SPS mẫu → bỏ VUI (at = pos_vui) hoặc bỏ phần khai xếp khung (at = pos_br) — giả bộ nén điện thoại không khai."""
    n = bytes.fromhex(h); rb = g7["_rbsp"](n[1:]); d = scan(rb); r = g7["_Bits"](rb); w = g7["_BitW"]()
    for _ in range(d[at]): w.bit(r.u(1))
    w.bit(0); w.bit(1)
    return n[:1] + g7["_ebsp"](bytes(w.b))


def info(n):
    d = scan(g7["_rbsp"](n[1:])); return d["refs"], d["poc"], d["br"]


MUMU = "6742c020da02d0286c0440000003004000001e23c60ca8"            # bộ nén MuMu (Baseline, đã khai xếp khung — S10 cũng vậy)
HIGH = "6764001facb404c050d80880000003008000001e078c1950"          # x264 High, VUI có nhịp + khai xếp khung
HRD = "674d401fda02d0286c0440000003004000000f1810000b71b00016e36924801e306540"   # x264 Main, VUI có NAL HRD
BFR = "6764001facd940981ff965c044000003000400000300f03c60c658"      # x264 High có khung B (poc 0, 4 khung tham chiếu)
r0 = low(bytes.fromhex(MUMU))
ck("SPS đã khai sẵn (MuMu / S10) → giữ nguyên", r0[0] is None and "đã khai" in r0[1], r0)
n1 = cut(MUMU, "pos_vui"); r1 = low(n1)
ck("SPS thiếu VUI → thêm VUI chỉ có khai xếp khung (đúng từng bit: 6742c020da02d0286806d0442350) · cỡ hình giữ 720×1280",
   r1[0] is not None and r1[0].hex() == "6742c020da02d0286806d0442350" and dims(SC4 + r1[0]) == dims(SC4 + n1) == (720, 1280) and "thiếu VUI" in r1[1], (n1.hex(), r1))
for nm, h in (("High có nhịp", HIGH), ("Main có HRD", HRD)):
    n2 = cut(h, "pos_br"); r2 = low(n2); o = bytes.fromhex(h)
    ok2 = r2[0] is not None and info(r2[0])[2] is not None and info(r2[0])[2][5] == 0 and info(r2[0])[2][6] == max(1, info(o)[0])
    ck(f"SPS {nm} có VUI nhưng chưa khai xếp khung → thêm (reorder 0 · dec_buffering = số khung tham chiếu) · phần VUI trước giữ nguyên · cỡ hình giữ",
       ok2 and dims(SC4 + r2[0]) == dims(SC4 + o) and r2[0][:len(n2) - 2] == n2[:len(n2) - 2] and "chưa khai" in r2[1], (n2.hex(), r2))
    ck(f"SPS {nm} gốc (đã khai) → giữ nguyên", low(o)[0] is None)
rb = low(cut(BFR, "pos_br"))
ck("SPS có thể có khung B (poc 0, 4 khung tham chiếu) → KHÔNG khai bừa", rb[0] is None and "khung B" in rb[1], rb)
ck("SPS hỏng / không phải SPS → giữ nguyên, không ném lỗi", low(bytes.fromhex("6742"))[0] is None and low(bytes.fromhex("68ce3c80"))[0] is None
   and low(bytes([0x67]) + bytes(40))[0] is None)
# byte chống giả mã: giá trị ue lớn tạo chuỗi 00 00 0x
w = g7["_BitW"](); w.u(24, 0); w.u(8, 2); w.bit(1)
ck("_ebsp / _rbsp: 00 00 00 02 → 00 00 03 00 02 và đọc lại ra như cũ", g7["_ebsp"](bytes(w.b)) == bytes([0, 0, 3, 0, 2, 0x80]) and g7["_rbsp"](g7["_ebsp"](bytes(w.b))) == bytes(w.b),
   g7["_ebsp"](bytes(w.b)).hex())
PPS = bytes.fromhex("68ce3c80"); IDR = bytes([0x65, 0x88, 0x84]) + bytes(range(1, 200)); P = bytes([0x41, 0x9a, 0x02]) + bytes(range(1, 100))
k1 = SC4 + n1 + SC4 + PPS + SC4 + IDR; o1, nt1 = au(k1)
ck("_au_low_delay: khung khoá Annex-B (SPS thiếu VUI + PPS + IDR) → chỉ thay SPS, PPS / IDR giữ nguyên từng byte",
   o1 == SC4 + r1[0] + SC4 + PPS + SC4 + IDR and "thiếu VUI" in nt1, (o1[:40].hex(), nt1))
k3 = bytes([0, 0, 1]) + n1 + bytes([0, 0, 1]) + PPS + bytes([0, 0, 1]) + IDR
ck("_au_low_delay: mã bắt đầu 3 byte cũng thay đúng", au(k3)[0] == bytes([0, 0, 1]) + r1[0] + bytes([0, 0, 1]) + PPS + bytes([0, 0, 1]) + IDR)
kp = SC4 + P; ko = SC4 + bytes.fromhex(MUMU) + SC4 + PPS + SC4 + IDR
ck("_au_low_delay: khung thường / SPS đã khai → trả lại đúng đối tượng cũ (không chép)", au(kp)[0] is kp and au(ko)[0] is ko and au(b"")[0] == b"")
ck("_au_low_delay: nhớ theo SPS gốc (lần 2 lấy từ bộ nhớ)", n1 in g7["_VUI_CACHE"] and au(k1)[0] == o1)

g7s = dict(g7); g7s.update({"time": __import__("time"), "RTC_VUI": True})
logs7 = []; g7s["log"] = lambda m: logs7.append(m)
meth7 = [n for n in SESS.body if isinstance(n, ast.FunctionDef) and n.name in ("_rtc_vui", "_rtc_diag")]
exec(compile(ast.fix_missing_locations(ast.Module(body=[ast.ClassDef(name="S7", bases=[], keywords=[], body=meth7, decorator_list=[])], type_ignores=[])), "bluestream.py", "exec"), g7s)
s7 = g7s["S7"].__new__(g7s["S7"]); s7.name = "Máy thử"; s7._vui_said = False
ok7 = s7._rtc_vui(k1) == o1 and s7._rtc_vui(k1) == o1 and len(logs7) == 1 and "SPS hình UDP" in logs7[0]
ck("Session._rtc_vui: thay SPS + ghi nhật ký 1 lần / phiên", ok7, logs7)
s7.rtc_st = {"loss": 0.12, "bwe": 2400, "nack": 7, "pli": 2, "qdrop": 0}; s7.rtc_cst = {"fps": 0, "lost": 3, "pair": "host→relay"}; s7.t_au = g7s["time"].time() - 2.5
_t7 = g7s["time"].time(); s7.rtc_sth = __import__("collections").deque([{"_t": _t7 - 1, "kbps": 1800, "q": 0}, {"_t": _t7, "kbps": 0, "q": 2}], maxlen=6); s7.rtc_csth = __import__("collections").deque([{"_t": _t7 - 9, "fr": 9, "fd": 9}, {"_t": _t7 - 2, "fr": 2, "fd": 1}, {"_t": _t7 - 1, "fr": 1, "fd": 0, "pk": 40}, {"_t": _t7, "fps": 1}], maxlen=6)
dg = s7._rtc_diag()
ck("Session._rtc_diag: mất gói · ước lượng · gửi lại · xin khoá · app khung/giây · loại đường · khung cuối gửi bao lâu",
   all(x in dg for x in ("mất 12% gói", "ước lượng 2400 kbps", "gửi lại 7", "xin khoá 2", "app 0 khung/giây, mất 3 gói/giây", "host→relay", "khung cuối gửi 2.5 giây trước", "app (gói·)khung nhận/giải mã mỗi giây 2/1 40·1/0", "cbrtc gửi kbps/hàng mỗi giây 1800/0 0/2"))
   and "9/9" not in dg
   and "bỏ ở hàng chờ" not in dg, dg)
s7.rtc_st = {}; s7.rtc_cst = {}; s7.t_au = 0.0; s7.rtc_csth.clear(); s7.rtc_sth.clear()
ck("Session._rtc_diag: chưa có số liệu → chuỗi rỗng", s7._rtc_diag() == "")
ck("_send_au: chỉ khung đi UDP qua _rtc_vui (khung khoá / cấu hình, RTC_VUI) · đường TCP giữ SPS gốc",
   re.search(r"RTC_HUB\.au\(self\.rtc_sid, key, r?pts, self\._rtc_vui\(data\) if \(key or cfg\) and RTC_VUI else data\)", SS)   # 22/12b: rpts = nhãn đều nhịp (TsGrid)
   and "await self.link.send(S_VIDEO, struct.pack(\">BQ\", (1 if key else 0) | (2 if cfg else 0), pts) + data, timeout=10)" in SS
   and re.search(r'^RTC_VUI = _int_conf\("STREAM_RTC_VUI", 1\) != 0', BSS, re.M))
ck("S_STATS khi đi UDP có 'la' = giây từ khung cuối gửi qua UDP · nhật ký về TCP kèm _rtc_diag · t_au khởi tạo 0",
   'if self.t_au > 0: st["la"] = round(max(0.0, time.time() - self.t_au), 2)' in SS and 'hình về đường TCP ({why}){self._rtc_diag()}' in SS
   and "self.t_au = 0.0" in SS and "self.rtc_csth = collections.deque(maxlen=6)" in SS and "self.rtc_cst = j; self.rtc_csth.append(j)" in SS)

# app PC: quy tắc đứng hình mới (máy chủ có la) · máy chủ cũ giữ quy tắc fps ≥ 3
_sp = importlib.util.spec_from_file_location("rtclink_0612g", os.path.join(ROOT, "pc-client", "rtclink.py")); rl = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(rl)
R = rl.RtcLink.__new__(rl.RtcLink); R._srv_fps = 0.0; R._srv_stats_t = 0.0; R._srv_la = None; R._last_f = 0.0


def pc(now, last_f, st_t, la=None, fps=0.0):
    R._last_f, R._srv_stats_t, R._srv_la, R._srv_fps = last_f, st_t, la, fps; return R._srv_sending(now)


ck("app PC: màn đứng yên (khung cuối máy chủ gửi = khung cuối ta nhận, số liệu cũ báo fps 8) → KHÔNG đứng hình", not pc(103.0, 100.0, 102.6, la=2.55, fps=8))
ck("app PC: máy chủ gửi khung sau đó 1,5 giây mà không tới (đã 1,5 giây) → đứng hình", pc(103.0, 100.0, 102.6, la=1.1, fps=8))
ck("app PC: máy chủ vừa gửi (< 1 giây trước) → chưa tính", not pc(103.0, 100.0, 102.9, la=0.2, fps=8))
ck("app PC: số liệu cũ > 4,5 giây → không tính", not pc(108.0, 100.0, 103.0, la=0.1, fps=8))
ck("app PC: máy chủ cũ (không có la) → quy tắc fps ≥ 3 như trước", pc(103.0, 100.0, 102.6, fps=3.0) and not pc(103.0, 100.0, 102.6, fps=2.9))
R.note_server_stats({"fps": 5, "la": 1.25}); ok_n = R._srv_la == 1.25 and R._srv_fps == 5.0
R.note_server_stats({"fps": 5}); ok_n = ok_n and R._srv_la is None
R.note_server_stats({"fps": 5, "la": "x"})
ck("app PC: note_server_stats đọc la (thiếu / sai kiểu → None)", ok_n and R._srv_la is None)
PCS = rd("pc-client", "rtclink.py")
ck("app PC: vòng canh đứng hình gọi _srv_sending · SRV_AFTER / SRV_ARRIVE 1 giây", "sending = self._srv_sending(now)" in PCS and "_srv_fps >= 3.0)\n" not in PCS
   and re.search(r"^SRV_AFTER = 1\.0", PCS, re.M) and re.search(r"^SRV_ARRIVE = 1\.0", PCS, re.M))

print("6. Phát hành")


def load_mod(name, rel):
    sp = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel)); m = importlib.util.module_from_spec(sp)
    _o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = _o
    return m


gen = lambda s: int(re.search(r"cb-gen: (\d+)", s).group(1))
sua = load_mod("sua_0612g", os.path.join("windows", "sua-tat-ca.py"))
grd = load_mod("grd_0612g", os.path.join(".github", "guard", "check.py"))
SUA = rd("windows", "sua-tat-ca.py")
ck("bluestream BS_SUB 06/12g · cb-gen ≥ 2026120606 · dòng khởi động", re.search(r'^BS_SUB = "06/12g"', BSS, re.M) and gen(BSS) >= 2026120606
   and 'log("bản 06/12g: lệnh tại chỗ cho bộ nén — "' in BSS)
ck("sua-tat-ca VER 06/12g · cb-gen ≥ 2026120606 · FILES · MARK_RUN khớp dòng khởi động · lịch sử",
   sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120606 and ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES
   and sua.MARK_RUN["bluestream"] == "bản 06/12g: lệnh tại chỗ cho bộ nén" and 'log("' + sua.MARK_RUN["bluestream"] in BSS and "#        06/12g —" in SUA)
ck("MUST bluestream có set_rate + cmd_jar · sua-tat-ca và guard GIỐNG HỆT",
   "def set_rate(" in sua.MUST["bluestream.py"] and "def cmd_jar(" in sua.MUST["bluestream.py"]
   and tuple(sua.MUST["bluestream.py"]) == tuple(grd.MUST["windows/bluestream.py"]) and all(m in BSS for m in sua.MUST["bluestream.py"]))

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
