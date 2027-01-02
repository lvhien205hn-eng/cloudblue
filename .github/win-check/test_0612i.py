# -*- coding: utf-8 -*-
"""06/12i — Android 9 (LDPlayer · cbvideo) đổi bitrate TẠI CHỖ bằng lệnh B, như scrcpy-cbsec 06/12g.
   Trước: cbvideo chỉ hiểu 'K' → mạng 4G/5G yếu đi / khoẻ lên mà phải đổi bitrate thì bluestream tắt / bật cbvideo (đứng hình ~1 giây,
   khung khoá to giữa lúc mạng yếu). Máy chủ 2 · 8-58 (LDPlayer 9) bị ảnh hưởng.
   1. A9Video.java: 'B' + int32 (bit/giây) → setRate: openh264 nBitrate trên CHÍNH luồng nén · MediaCodec PARAMETER_KEY_VIDEO_BITRATE;
      báo "CBCMD on K B" để bluestream biết (jar cũ không báo → không bao giờ nhận B)
   2. bluestream: set_rate không còn chặn cbvideo · _srvlog bật cmd_ok khi thấy CBCMD (trừ máy đã thôi B) · cbv_b_strike
   3. windows/cbvideo.jar = đúng bản dựng từ A9Video.java mới (md5 ghim CBV_FILE · có chuỗi CBCMD on K B)
   4. Phát hành: sua-tat-ca VER 06/12i · cb-gen · MUST + guard có cbv_b_strike
"""
import ast, hashlib, importlib.util, io, os, re, struct, sys, time, types, zipfile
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
    body = [n for n in BSM.body if (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names)
            or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
    exec(compile(ast.Module(body=body, type_ignores=[]), "bluestream.py", "exec"), g)
    return g
def method(cls, name):
    c = next(n for n in BSM.body if isinstance(n, ast.ClassDef) and n.name == cls)
    f = next(n for n in c.body if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.get_source_segment(BSS, f)

# ========================================================================= 1
print("1. A9Video.java (cbvideo · Android 9): lệnh B")
AV = rd(".github", "a9-check", "A9Video.java")
CE = rd(".github", "a9-check", "cbenc.c")
ck("luồng lệnh: 'B' đọc đủ 4 byte big-endian (thiếu byte = socket đóng → thoát) · kẹp 100 kbps … 60 Mbps rồi setRate",
   "} else if (c == 'B') {" in AV and "int b0 = in.read(), b1 = in.read(), b2 = in.read(), b3 = in.read();" in AV
   and "if ((b0 | b1 | b2 | b3) < 0) break;" in AV and "int bps = (b0 << 24) | (b1 << 16) | (b2 << 8) | b3;" in AV
   and "setRate(Math.max(MIN_BPS, Math.min(MAX_BPS, bps)));" in AV and "MIN_BPS = 100_000, MAX_BPS = 60_000_000" in AV)
ck("bitRate volatile (luồng lệnh ghi · bộ nén bật lại vì xoay màn đọc mức mới)", "static volatile int bitRate = 3000000;" in AV)
i = AV.index("static void setRate(int bps)"); SR = AV[i:i + 600]
ck("setRate: openh264 đang chạy → ncur.setBitrate · không thì MediaCodec PARAMETER_KEY_VIDEO_BITRATE (lỗi khi đang bật lại → bỏ qua)",
   "bitRate = bps;" in SR and "if (nc != null) { nc.setBitrate(bps); return; }" in SR
   and "b.putInt(MediaCodec.PARAMETER_KEY_VIDEO_BITRATE, bps);" in SR and "try { m.setParameters(b); } catch (Exception e)" in SR)
i = AV.index("void setBitrate(final int bps)"); SB = AV[i:i + 400]
ck("NCap.setBitrate: đẩy sang luồng nén (h.post) — openh264 KHÔNG an toàn khi 2 luồng gọi cùng lúc · bỏ qua khi đã dừng",
   "h.post(new Runnable()" in SB and "if (!stopped && hd != 0) nBitrate(hd, bps);" in SB)
ck("nBitrate có trong libcbenc (ENCODER_OPTION_BITRATE, mọi lớp) · trần bitrate không đặt (nâng lên không bị kẹp)",
   "Java_com_cloudblue_A9Video_nBitrate" in CE and "ENCODER_OPTION_BITRATE" in CE and "bi.iLayer = SPATIAL_LAYER_ALL;" in CE
   and "p.iMaxBitrate = UNSPECIFIED_BIT_RATE;" in CE and "static native void nBitrate(long hd, int bps);" in AV)
ck("báo \"CBCMD on K B\" SAU khi luồng lệnh đã chạy (bluestream thấy dòng này mới gửi B)",
   AV.index('System.err.println("cbvideo: CBCMD on K B");') > AV.index("cmd.start();") > AV.index("} else if (c == 'B') {"))

# ========================================================================= 2
print("2. bluestream: gửi B cho cbvideo bản mới")
SRS = method("ScrcpyVideo", "set_rate")
ck("set_rate không còn chặn kind != scrcpy (chỉ đòi cmd_ok — cbvideo cũ không báo CBCMD nên vẫn không nhận B)",
   "if not self.cmd_ok or self.stopped: return False" in SRS and 'self.kind != "scrcpy"' not in SRS)
ns = {"struct": struct, "time": time, "OVER_WIN": 0.5, "OVER_MIN_K": 250}   # 22/12f: set_rate gửi qua _send_b(_kout(kbps))
SRC_V = "\n".join(m_ for m_ in (SRS, method("ScrcpyVideo", "_send_b"), method("ScrcpyVideo", "_kout")))
exec("class V:\n" + "\n".join("    " + x[4:] if x.startswith("    ") else "    " + x for x in SRC_V.split("\n")), ns)
class Sock:
    def __init__(self): self.d = []
    def sendall(self, b): self.d.append(bytes(b))
class Proc:
    def __init__(self, rc=None): self.rc = rc
    def poll(self): return self.rc
def mkv(kind="cbv", cmd_ok=True, stopped=False, rc=None):
    v = ns["V"](); v.kind = kind; v.cmd_ok = cmd_ok; v.stopped = stopped; v.proc = Proc(rc); v.sock = Sock(); v.kbps = 3000; v.t_cmd = 0.0
    v._over = 1.0; v._cmd_lk = __import__("threading").Lock(); return v                       # 22/12f
v = mkv()
r = v.set_rate(1500)
ck("cbvideo báo CBCMD: gửi b'B' + int32 big-endian 1 500 000 · nhớ kbps + lúc gửi (để biết 'dừng ngay sau lệnh')",
   r is True and v.sock.d == [b"B" + struct.pack(">i", 1500000)] and v.kbps == 1500 and time.time() - v.t_cmd < 5, (r, v.sock.d))
v = mkv(cmd_ok=False)
ck("cbvideo CŨ (không báo CBCMD) → False, KHÔNG gửi gì (phiên bật lại như trước)", v.set_rate(1500) is False and v.sock.d == [])
ck("bộ nén đã dừng / tiến trình đã thoát → False", mkv(stopped=True).set_rate(1500) is False and mkv(rc=0).set_rate(1500) is False)
v = mkv(); v.set_rate(10)
ck("kẹp mức: 10 kbps → 100 kbps", v.sock.d == [b"B" + struct.pack(">i", 100000)], v.sock.d)

SL = method("ScrcpyVideo", "_srvlog")
ck("_srvlog: cbvideo máy đã thôi B (_CBV_NOB còn hạn) → bỏ qua CBCMD (cmd_ok giữ False)",
   'if self.kind == "cbv" and _CBV_NOB.get(self.serial, 0.0) > time.time(): continue' in SL
   and SL.index("_CBV_NOB.get(self.serial") < SL.index("self.cmd_ok = True"))
logs = []
g = {"time": time, "log": logs.append, "_CMD_SAID": {}, "_CBV_NOB": {}, "sec_bad": lambda *a: None, "_cbv_stat": lambda t: None}
exec("class L:\n" + "\n".join("    " + x[4:] if x.startswith("    ") else "    " + x for x in SL.split("\n")), g)
class Out:
    def __init__(self, lines): self.l = [x.encode() + b"\n" for x in lines] + [b""]
    def readline(self): return self.l.pop(0)
def run_log(kind, serial, lines):
    o = g["L"](); o.kind = kind; o.serial = serial; o.cmd_ok = False; o.stopped = False; o.sec = None
    o._srvlog(types.SimpleNamespace(stdout=Out(lines))); return o
ck("cbvideo bản mới báo 'cbvideo: CBCMD on K B' → cmd_ok = True (bluestream gửi B)",
   run_log("cbv", "emulator-5554", ["cbvideo: 720x1280 enc openh264", "cbvideo: CBCMD on K B"]).cmd_ok is True)
g["_CBV_NOB"]["emulator-5556"] = time.time() + 3600
ck("máy đã thôi B → cmd_ok vẫn False (K vẫn gửi được: request_key của cbvideo không đòi cmd_ok)",
   run_log("cbv", "emulator-5556", ["cbvideo: CBCMD on K B"]).cmd_ok is False
   and 'if self.kind != "cbv" and not self.cmd_ok: return False' in method("ScrcpyVideo", "request_key"))
ck("scrcpy-cbsec KHÔNG bị _CBV_NOB ảnh hưởng (dấu này chỉ cho cbvideo)", run_log("scrcpy", "emulator-5556", ["CBCMD on"]).cmd_ok is True)

logs.clear()
g2 = {"time": time, "log": logs.append, "CMD_BAD_S": 6 * 3600, "CMD_STRIKE_S": 1800, "_CMD_STRIKE": {}}
pick({"_CBV_NOB", "cbv_b_strike"}, g2)
r1 = g2["cbv_b_strike"]("emulator-5554")
ck("cbv_b_strike lần 1: chưa thôi B (bật lại, vẫn nhận B) · ghi nhật ký", r1 is False and "emulator-5554" not in g2["_CBV_NOB"] and any("lần 1" in x for x in logs), logs)
r2 = g2["cbv_b_strike"]("emulator-5554")
ck("lần 2 trong 30 phút → thôi gửi B 6 giờ · xoá đếm", r2 is True and g2["_CBV_NOB"]["emulator-5554"] > time.time() + 6 * 3600 - 60
   and "cbv:emulator-5554" not in g2["_CMD_STRIKE"], (g2["_CBV_NOB"], logs[-1:]))
g2["_CMD_STRIKE"]["cbv:emulator-5560"] = (1, time.time() - 1900)
ck("lần trước quá 30 phút → tính lại từ lần 1", g2["cbv_b_strike"]("emulator-5560") is False and "emulator-5560" not in g2["_CBV_NOB"])
ck("đếm cbvideo tách khỏi đếm scrcpy-cbsec (khoá 'cbv:' + serial, không gạt máy về scrcpy gốc)",
   '"cbv:" + str(serial)' in BSS and "_CMD_BAD" not in ast.get_source_segment(BSS, next(n for n in BSM.body if isinstance(n, ast.FunctionDef) and n.name == "cbv_b_strike")))
i = BSS.index("and not getattr(self.enc, \"stopped\", False)):   # 06/12h"); MB = BSS[i:i + 2600]
ck("_monitor: cbvideo có lệnh chết < CMD_DIE_S giây sau lệnh → cbv_b_strike + bật lại · SAU nhánh 'chưa ra hình' (cái đó vẫn về scrcpy 30 phút)",
   'if self._cbv() and getattr(self.enc, "cmd_ok", False) and time.time() - float(getattr(self.enc, "t_cmd", 0.0) or 0.0) < CMD_DIE_S:\n'
   '                        cbv_b_strike(self.serial)' in MB
   and MB.index("_CBV_BAD[self.serial] = time.time() + CBV_BAD_S") < MB.index("cbv_b_strike(self.serial)"))
RL = method("Session", "_rate_live")
ck("_rate_live: cbvideo đi chung đường (ScrcpyVideo + cmd_ok) · cbvideo khai khung = 0 khớp _decl của máy Android 9",
   "if not isinstance(e, ScrcpyVideo) or not e.cmd_ok or self.closed: return False" in RL
   and 'dc = self._decl(fps) if kd != "cbv" else 0' in BSS and "self.is_preview or self.a9 or" in method("Session", "_decl"))

# ========================================================================= 3
print("3. windows/cbvideo.jar = bản có lệnh B (dựng trong CI a9-check từ A9Video.java)")
m = re.search(r'CBV_FILE = \("cbvideo\.jar", "([0-9a-f]{32})"\)', BSS)
jp = os.path.join(ROOT, "windows", "cbvideo.jar")
jb = open(jp, "rb").read() if os.path.isfile(jp) else b""
ck("md5 windows/cbvideo.jar == md5 ghim CBV_FILE (máy chủ tải đúng file này từ GitHub)", m and hashlib.md5(jb).hexdigest() == m.group(1),
   (m and m.group(1), hashlib.md5(jb).hexdigest()))
try:
    dex = zipfile.ZipFile(io.BytesIO(jb)).read("classes.dex")
except Exception as ex:
    dex = b""
ck("classes.dex có chuỗi 'cbvideo: CBCMD on K B' + setRate + setBitrate (đúng bản 06/12i, không phải jar cũ)",
   b"cbvideo: CBCMD on K B" in dex and b"setRate" in dex and b"setBitrate" in dex, len(dex))
A9W = rd(".github", "workflows", "a9-check.yml"); A9S = rd(".github", "a9-check", "test_a9stream.py")
ck("CI Android 9: đo lệnh B (100→6000→100) · jar chỉ được lưu khi B đạt (còn chạy · 6000 tăng hẳn · 100 giảm hẳn · giải mã sạch)",
   "rates=[(3.0, 6000), (6.0, 100)]" in A9S and "ok = ok and okB" in A9S and 'ph[1]["kbps"] > 1.6 * ph[0]["kbps"] and ph[2]["kbps"] < 0.6 * ph[1]["kbps"]' in A9S
   and "hashFiles('cbvideo-ok.txt')" in A9W)

# ========================================================================= 4
print("4. Phát hành")
def load_mod(name, rel):
    sp = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel)); mm = importlib.util.module_from_spec(sp)
    _o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(mm)
    finally: sys.stdout = _o
    return mm
gen = lambda s: int(re.search(r"cb-gen: (\d+)", s).group(1))
sua = load_mod("sua_0612i", os.path.join("windows", "sua-tat-ca.py"))
grd = load_mod("grd_0612i", os.path.join(".github", "guard", "check.py"))
SUA = rd("windows", "sua-tat-ca.py")
ck("sua-tat-ca VER 06/12i · cb-gen ≥ 2026120608 · lịch sử 06/12i", sua.VER in ("06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120608 and "#        06/12i —" in SUA)
ck("bluestream cb-gen ≥ 2026120608 · dấu FILES (BS_SUB 06/12g) + MARK_RUN khớp",
   gen(BSS) >= 2026120608 and ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES
   and 'log("' + sua.MARK_RUN["bluestream"] in BSS)
ck("MUST bluestream có cbv_b_strike + cmd_strike · sua-tat-ca và guard GIỐNG HỆT · mọi dấu có trong file",
   "def cbv_b_strike(" in sua.MUST["bluestream.py"] and "def cmd_strike(" in sua.MUST["bluestream.py"]
   and tuple(sua.MUST["bluestream.py"]) == tuple(grd.MUST["windows/bluestream.py"]) and all(x in BSS for x in sua.MUST["bluestream.py"]))

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)
