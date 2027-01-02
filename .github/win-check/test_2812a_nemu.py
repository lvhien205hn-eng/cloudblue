# -*- coding: utf-8 -*-
"""28/12a · #114 — CLOUD PHONE MƯỢT NHƯ MÁY THẬT trên máy chủ Windows 10 1511 (không có WGC).
   Đo thật 28/12 (« Máy 6GB » win38): lướt chỉ ra 12–20 khung/giây vì scrcpy nén PHẦN MỀM trong máy ảo; máy thật cùng thao tác 60.
   Nay lấy hình THẲNG từ bộ vẽ của MuMu (external_renderer_ipc.dll · nemu_capture_display) + nén NVENC như quay cửa sổ.
   Bài này chạy ĐÚNG mã của bluestream với thư viện MuMu GIẢ (không cần MuMu / card):
   1. video_mode: chỉ chọn "nemu" khi Windows không có WGC + máy chủ MuMu + thư viện dùng được · STREAM_NEMU=0 / EMU=ld / có WGC → như cũ ·
      CAPTURE=nemu ép dùng · thư viện lỗi → scrcpy.
   2. NemuSource: mở → đúng cỡ · ra khung theo set_rate · khung RGBA + lật dọc cho bộ nén · xoay máy → resized() · lỗi liền → closed + bỏ số nối.
   3. Số nối dùng chung theo máy (thư viện trả cùng số, ngắt 1 lần mất cho mọi bên): 2 phiên cùng máy → 1 lần nối, tắt 1 phiên không ngắt.
   4. Máy tắt / đang khởi động lại → CapGone (báo khách chờ, không đánh dấu lỗi 30 phút) · thiếu số máy → CaptureBlocked (về scrcpy).
   5. Encoder: nguồn bộ vẽ MuMu → -pix_fmt rgba + vflip · nguồn cửa sổ → bgra, không lật.
   6. Phiên: set_rate theo số khung bộ nén · canh "ngừng ra hình 5 giây" gồm NemuSource · ô xem trước vẫn scrcpy.
   7. MUST · guard · số đời · VER 28/12a.
   8. 28/12b: máy chủ MuMu cài sẵn CAPTURE=scrcpy (setup.ps1 / may-moi.ps1) vẫn dùng bộ vẽ MuMu · thử card trừ thời gian bật ffmpeg ·
      admin thấy cách lấy hình (vm / nemu) · sua-tat-ca in dòng « cách lấy hình ».
   9. 28/12c: máy chủ driver NVIDIA 466.77 (NVENC API 11.0) — FFmpeg 6.1.1 cần API 12.1 → NVENC chưa từng chạy. Driver báo cũ → tải FFmpeg 4.4
      (API 11.0) CHỈ cho bộ nén NVENC · lỗi khác (không có card) → không tải · phiên khách không bao giờ chờ thử / tải · GeForce driver cũ 3 phiên.
   Chạy: python .github/win-check/test_2812a_nemu.py"""
import ctypes, importlib.util, io, os, re, sys, tempfile, threading, time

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
        FAIL += 1; print("  ✗", name, "→", str(extra)[:600])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def load():
    os.environ["CB_HOME"] = tempfile.mkdtemp(prefix="cb2812a-")
    sp = importlib.util.spec_from_file_location("m2812a_bs", os.path.join(ROOT, "windows", "bluestream.py"))
    m = importlib.util.module_from_spec(sp); o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = o
    m.LOGS = []; m.log = lambda *a: m.LOGS.append(" ".join(str(x) for x in a))
    return m


class FakeNemu:
    """Thư viện MuMu giả: nemu_connect trả CÙNG số cho cùng máy (như thật), ngắt 1 lần là số đó chết với mọi bên."""
    def __init__(s, w=720, h=1280):
        s.w, s.h = w, h; s.live = {}; s.next = 1; s.conn = 0; s.disc = 0; s.fail = False; s.off = set(); s.calls = 0; s.static = False
        s.lock = threading.Lock()

    def nemu_connect(s, root, idx):
        with s.lock:
            if idx in s.off: return 0
            for h, i in s.live.items():
                if i == idx: return h
            h = s.next; s.next += 1; s.live[h] = idx; s.conn += 1; return h

    def nemu_disconnect(s, h):
        with s.lock: s.live.pop(h, None); s.disc += 1

    def nemu_capture_display(s, h, disp, size, pw, ph, ptr):
        s.calls += 1
        if h not in s.live or s.fail: return 2
        pw._obj.value, ph._obj.value = s.w, s.h
        if not size or ptr is None: return 0
        need = s.w * s.h * 4
        if size < need: return 3
        ctypes.memset(ptr, 0x55 if s.static else 0x40 + (s.calls % 64), need)      # khung không đen, đổi theo lần gọi (static: màn đứng yên)
        return 0


print("28/12a · #114 cloud phone lấy hình thẳng từ bộ vẽ MuMu + NVENC")
m = load()
BS = rd("windows", "bluestream.py")


def vmode(conf, wgc, lib_ok, win=True):
    m._VMODE["v"] = None; m.C.clear(); m.C.update(conf); m.WIN = win
    m.wgc_ok = lambda: wgc
    m.nemu_lib = (lambda: object()) if lib_ok else (lambda: None)
    m.NEMU_ON = str(conf.get("STREAM_NEMU", "1")).strip().lower() not in ("0", "off", "false", "no")
    try: return m.video_mode()
    finally: m._VMODE["v"] = None


orig_nemu_lib = m.nemu_lib
SELF = m.SELFTEST
m.SELFTEST = False
ck("1a. Windows 1511 (không WGC) + MuMu + thư viện được → nemu", vmode({"EMU": "mumu"}, False, True) == "nemu")
ck("1b. có WGC (22H2) → giữ quay cửa sổ", vmode({"EMU": "mumu"}, True, True) == "wgc")
ck("1c. STREAM_NEMU=0 → scrcpy như cũ", vmode({"EMU": "mumu", "STREAM_NEMU": "0"}, False, True) == "scrcpy")
ck("1d. LDPlayer / MEmu / máy thật (EMU=none) → không dùng", vmode({"EMU": "ld"}, False, True) == "scrcpy" and vmode({"EMU": "memu"}, False, True) == "scrcpy"
   and vmode({"EMU": "none"}, False, True) == "scrcpy")
ck("1e. thư viện không dùng được → scrcpy · CAPTURE=scrcpy + EMU=memu ép scrcpy", vmode({"EMU": "mumu"}, False, False) == "scrcpy" and vmode({"EMU": "memu", "CAPTURE": "scrcpy"}, False, True) == "scrcpy")
ck("1f. CAPTURE=nemu ép dùng cả khi có WGC · lỗi → wgc", vmode({"CAPTURE": "nemu"}, True, True) == "nemu" and vmode({"CAPTURE": "nemu"}, True, False) == "wgc")
ck("1g. 28/12b: EMU=mumu + CAPTURE=scrcpy (setup.ps1 ghi sẵn) → nemu, cả máy chủ có WGC", vmode({"EMU": "mumu", "CAPTURE": "scrcpy"}, False, True) == "nemu"
   and vmode({"EMU": "mumu", "CAPTURE": "scrcpy"}, True, True) == "nemu" and vmode({"EMU": " MuMu ", "CAPTURE": "Scrcpy"}, False, True) == "nemu")
ck("1h. … STREAM_NEMU=0 / thư viện lỗi / EMU=ld / EMU=memu / CAPTURE=gdi → giữ như cũ",
   vmode({"EMU": "mumu", "CAPTURE": "scrcpy", "STREAM_NEMU": "0"}, False, True) == "scrcpy" and vmode({"EMU": "mumu", "CAPTURE": "scrcpy"}, True, False) == "scrcpy"
   and vmode({"EMU": "ld", "CAPTURE": "scrcpy"}, False, True) == "scrcpy" and vmode({"EMU": "memu", "CAPTURE": "scrcpy"}, False, True) == "scrcpy"
   and vmode({"EMU": "mumu", "CAPTURE": "gdi"}, False, True) == "gdi" and vmode({"EMU": "none", "CAPTURE": "scrcpy"}, False, True) == "scrcpy")
# 12. 28/12g/h — conf không ghi EMU (phonectl tự dò MuMu) → tự nhận MuMu an toàn (28/12h: nới cho win82)
_B0, _PL0 = m.B, m.phones_local
_td = tempfile.mkdtemp(); os.makedirs(os.path.join(_td, "redroid"), exist_ok=True); m.B = _td
_MUMU_PH = {"cp_a": {"idx": 0, "port": 16384}, "cp_b": {"idx": 2, "port": 16384 + 64}}
def emu_case(conf, mumu_txt, phones):
    f = os.path.join(_td, "redroid", "mumu_dir.txt")
    if mumu_txt: open(f, "w").write(r"D:\Program Files\Netease\MuMuPlayer")
    elif os.path.exists(f): os.remove(f)
    m.phones_local = lambda: phones
    m.C.clear(); m.C.update(conf)
    return m._emu_is_mumu()
_MEMU_PH = {"cp_m": {"idx": 1, "port": 21503}}
ck("12a. không ghi EMU + mọi máy cổng kiểu MuMu → là MuMu", emu_case({}, True, _MUMU_PH) is True)
ck("12b. 28/12h (win82): thiếu mumu_dir.txt / chưa có máy / phones.json chưa đọc được / máy chưa ghi cổng / cổng 0 / cổng hỏng → VẪN là MuMu",
   emu_case({}, False, _MUMU_PH) is True and emu_case({}, True, {}) is True and emu_case({}, False, None) is True
   and emu_case({}, False, dict(_MUMU_PH, cp_q={}, cp_r={"idx": 7}, cp_s={"port": 0}, cp_t={"port": None}, cp_z={"port": "abc"})) is True)
ck("12c. có 1 máy cổng kiểu MEmu (21503) / LDPlayer (5555) / lệch nhịp 32 → KHÔNG (máy chủ MEmu cài sót MuMu không lấy nhầm hình)",
   emu_case({}, True, dict(_MUMU_PH, **_MEMU_PH)) is False and emu_case({}, True, {"cp_l": {"port": 5555}}) is False
   and emu_case({}, True, {"cp_y": {"port": 16384 + 5}}) is False and emu_case({}, False, {"cp_l": {"port": "5555"}}) is False)
ck("12d. conf ghi EMU thì theo conf: mumu → có · memu / ld / none → không (kể cả có mumu_dir.txt)",
   emu_case({"EMU": "mumu"}, False, {}) is True and emu_case({"EMU": "memu"}, True, _MUMU_PH) is False and emu_case({"EMU": "ld"}, True, _MUMU_PH) is False
   and emu_case({"EMU": "none"}, True, _MUMU_PH) is False)
emu_case({}, False, _MUMU_PH)
g1 = vmode({"CAPTURE": "scrcpy"}, False, True); emu_case({}, False, _MUMU_PH); g2 = vmode({}, False, True); emu_case({}, False, _MUMU_PH); g3 = vmode({"CAPTURE": "scrcpy"}, True, True)
emu_case({}, True, _MUMU_PH); g4 = vmode({"CAPTURE": "scrcpy", "STREAM_NEMU": "0"}, False, True); emu_case({}, True, _MEMU_PH); g5 = vmode({"CAPTURE": "scrcpy"}, False, True)
emu_case({}, True, _MUMU_PH); g6 = vmode({"CAPTURE": "scrcpy"}, False, False)
ck("12e. video_mode: CAPTURE=scrcpy không ghi EMU (win54 / win83) → nemu · CAPTURE trống không WGC → nemu · có WGC + CAPTURE=scrcpy → nemu",
   (g1, g2, g3) == ("nemu", "nemu", "nemu"), (g1, g2, g3))
ck("12f. … STREAM_NEMU=0 / có máy cổng MEmu / thư viện lỗi → giữ scrcpy", (g4, g5, g6) == ("scrcpy", "scrcpy", "scrcpy"), (g4, g5, g6))
emu_case({}, False, dict(_MUMU_PH, **_MEMU_PH, cp_q={})); g7 = vmode({}, False, True)
emu_case({}, False, dict(_MUMU_PH, cp_q={})); g8 = vmode({}, False, True); g9 = vmode({"EMU": "memu"}, False, True)
ck("12g. 28/12h: CAPTURE trống (win82) giữ điều kiện cũ: không ghi EMU → nemu kể cả có dòng máy lạ / chưa có cổng · EMU=memu → scrcpy",
   (g7, g8, g9) == ("nemu", "nemu", "scrcpy"), (g7, g8, g9))
m.phones_local = lambda: {"cp_m": {"idx": 1, "port": 21503}, "cp_n": {"idx": 2}, "cp_o": {"idx": 4, "port": "abc"}, "cp_p": {"port": 16384 + 32 * 6},
                          "cp_l": {"idx": 0, "port": 5555}, "cp_k": {"idx": 3, "port": 16384 + 96}}
ck("12h. 28/12h: từng máy — cổng MEmu / LDPlayer → không đoán số máy MuMu (máy đó dùng scrcpy) · thiếu / hỏng cổng → theo idx · cổng MuMu → như cũ",
   (m.nemu_idx("cp_m"), m.nemu_idx("cp_l"), m.nemu_idx("cp_n"), m.nemu_idx("cp_o"), m.nemu_idx("cp_p"), m.nemu_idx("cp_k")) == (None, None, 2, 4, 6, 3),
   [m.nemu_idx(k) for k in ("cp_m", "cp_l", "cp_n", "cp_o", "cp_p", "cp_k")])
m.B, m.phones_local = _B0, _PL0
m.nemu_lib = orig_nemu_lib; m.C.clear(); m.WIN = True

# thư viện giả + số máy
fk = FakeNemu()
m._NEMU.update(ok=True, why="", dll=fk, root=r"X:\MuMu", path="fake"); m._NEMU["h"].clear()
m.phones_local = lambda: {"cp_a": {"idx": 3, "port": 16480}, "cp_b": {"port": 16384 + 32 * 5}, "cp_x": {}, "cp_off": {"idx": 9}}
ck("2a. số máy: idx · thiếu thì suy từ cổng 16384 + 32N · không rõ → None", m.nemu_idx("cp_a") == 3 and m.nemu_idx("cp_b") == 5 and m.nemu_idx("cp_x") is None and m.nemu_idx("zz") is None)
m._VMODE["v"] = "nemu"
s1 = m.make_source("cp_a", 60)
ck("2b. make_source ở chế độ nemu → NemuSource (pix_fmt rgba · vflip)", type(s1).__name__ == "NemuSource" and s1.pix_fmt == "rgba" and s1.vflip is True)
w, h = s1.open()
ck("2c. mở → đúng cỡ màn Android 720×1280 · có khung", (w, h) == (720, 1280) and s1.latest is not None and s1.latest.shape == (1280, 720, 4))
s1.set_rate(20); n0 = s1.n; time.sleep(1.0); r20 = s1.n - n0
s1.set_rate(200); ck("2d. set_rate 20 → bộ nén 20 · 28/12d lấy khung gấp đôi ~40 (±10) · trần = FPS máy (60), lấy khung ≤ 60", 30 <= r20 <= 50 and s1.rate == 60 and s1.cap_rate() == 60, (r20, s1.rate, s1.cap_rate()))
s1.set_rate(30); c30 = s1.cap_rate(); m.NEMU_OVER = 1.0; c30o = s1.cap_rate(); m.NEMU_OVER = 2.0; s1.set_rate(60)
ck("2d2. 28/12d: máy 30 FPS → lấy 60 lần/giây (khung đưa đi mới hơn) · STREAM_NEMU_OVER=1 → 30 như 28/12c", c30 == 60 and c30o == 30, (c30, c30o))
s2 = m.make_source("cp_a", 30); s2.open()
ck("3a. 2 phiên cùng máy → 1 lần nối, đếm 2 người dùng", fk.conn == 1 and m._NEMU["h"].get(3, [0, 0])[1] == 2, (fk.conn, m._NEMU["h"]))
s1.stop(); time.sleep(0.3)
n1 = s2.n; time.sleep(0.4)
ck("3b. tắt phiên 1 → KHÔNG ngắt (phiên 2 vẫn ra khung)", fk.disc == 0 and s2.n > n1 and not s2.closed and m._NEMU["h"].get(3, [0, 0])[1] == 1, (fk.disc, s2.n - n1))
fk.w, fk.h = 1280, 720; time.sleep(0.3)
ck("2e. xoay máy (720×1280 → 1280×720) → resized() · chưa đóng", s2.resized() and not s2.closed, (s2.size_change, s2.closed))
fk.w, fk.h = 720, 1280; time.sleep(0.3)
ck("2f. xoay lại → hết resized()", not s2.resized())
s2.stop(); time.sleep(0.3)
fk.w, fk.h = 1440, 2560; sb = m.make_source("cp_b", 60); sb.open()
ck("2h. máy 1440×2560 (khung ~15 MB) → lấy tối đa 30 khung/giây", sb.fps == 30 and sb.rate == 30 and (sb.cw, sb.ch) == (1440, 2560), (sb.fps, sb.rate))
sb.set_rate(60); ck("2i. … set_rate(60) vẫn ≤ 30 · khung lớn KHÔNG lấy gấp đôi (cap_rate 30)", sb.rate == 30 and sb.cap_rate() == 30, (sb.rate, sb.cap_rate()))
sb.stop(); fk.w, fk.h = 720, 1280; time.sleep(0.3)
ck("3c. tắt phiên cuối → ngắt đúng 1 lần / máy (máy 3 + máy 5 của bài 2h), bảng số nối trống", fk.disc == 2 and not m._NEMU["h"], (fk.disc, m._NEMU["h"]))
s3 = m.make_source("cp_a", 60); s3.open(); fk.fail = True
t0 = time.time()
while not s3.closed and time.time() - t0 < 3: time.sleep(0.05)
ck("2g. lỗi liền (máy khởi động lại giữa chừng) → closed ≤ 1,5 giây + bỏ số nối (lần sau nối mới)", s3.closed and time.time() - t0 < 1.5 and 3 not in m._NEMU["h"], (s3.closed, m._NEMU["h"]))
fk.fail = False; s3.stop()
fk.off.add(9)
try: m.make_source("cp_off", 60).open(); e1 = None
except Exception as e: e1 = e
ck("4a. máy đang tắt (nối không được) → CapGone OFFLINE", type(e1).__name__ == "CapGone" and getattr(e1, "code", "") == "OFFLINE", repr(e1))
fk.off.clear(); fk.w = 0
try: m.make_source("cp_a", 60).open(); e2 = None
except Exception as e: e2 = e
ck("4b. bộ vẽ chưa trả cỡ hình (đang khởi động: mã 1, 0×0) → CapGone, không giữ số nối", type(e2).__name__ == "CapGone" and 3 not in m._NEMU["h"], (repr(e2), m._NEMU["h"]))
fk.w = 720
try: m.make_source("cp_x", 60).open(); e3 = None
except Exception as e: e3 = e
ck("4c. không rõ số máy MuMu → CaptureBlocked (phiên về scrcpy)", type(e3).__name__ == "CaptureBlocked", repr(e3))
m._NEMU.update(ok=False, why="thử", dll=None)
try: m.NemuSource("cp_a", 60).open(); e4 = None
except Exception as e: e4 = e
ck("4d. thư viện không dùng được → CaptureBlocked", type(e4).__name__ == "CaptureBlocked", repr(e4))

# 5. Encoder
class Src:
    cw, ch = 720, 1280
class NSrc(Src):
    pix_fmt = "rgba"; vflip = True
m.FF = "ffmpeg"
c1 = m.Encoder(NSrc(), 720, 1280, 60, 3000, lambda *a: None)._cmd(5000)
c2 = m.Encoder(Src(), 720, 1280, 60, 3000, lambda *a: None)._cmd(5000)
c3 = m.Encoder(NSrc(), 540, 960, 30, 1500, lambda *a: None)._cmd(5000)
vf = lambda c: c[c.index("-vf") + 1] if "-vf" in c else ""
ck("5a. bộ vẽ MuMu → -pix_fmt rgba + -vf vflip · NVENC", c1[c1.index("-pix_fmt") + 1] == "rgba" and vf(c1) == "vflip" and "h264_nvenc" in c1, c1)
ck("5b. nguồn cửa sổ → bgra, không lật (như cũ)", c2[c2.index("-pix_fmt") + 1] == "bgra" and "vflip" not in vf(c2), c2)
ck("5c. thu nhỏ hình: lật trước rồi mới thu (vflip,scale=…)", vf(c3).startswith("vflip,scale=540:960"), vf(c3))
cx = m.Encoder(NSrc(), 720, 1280, 60, 3000, lambda *a: None, cpu=True)._cmd(5000)
ck("5d. nén CPU (x264) cũng lật + đổi yuv420p", vf(cx).startswith("vflip") and "format=yuv420p" in vf(cx), vf(cx))

# 6. phiên
sv = BS[BS.index("    def _start_video(self, cpu=False):"):]; sv = sv[:sv.index("\n    async def restart_video(")]
ck("6a. _start_video: set_rate theo số khung bộ nén (sau _dims, trước Encoder)", 0 < sv.find("self.src.set_rate(fps)") < sv.find("enc = Encoder(self.src"))
ck("6b. canh 'ngừng ra hình 5 giây' + đo tụt khung gồm NemuSource", "isinstance(self.src, (WindowSource, NemuSource))" in BS and 'isinstance(getattr(self, "src", None), (WindowSource, NemuSource))' in BS)
pv = BS[BS.index("class Preview(Session):"):]; pv = pv[:pv.index("\n    def _congested(")]
ck("6c. ô xem trước vẫn lấy hình scrcpy (không chiếm phiên nén NVENC)", "return self._start_video_scrcpy()" in pv)
mk = BS[BS.index("def make_source(name, fps=60):"):]; mk = mk[:mk.index("\nclass FakeSource")]
ck("6d. make_source: nemu trước WGC / PrintWindow · chạy thử vẫn hình giả", mk.find("if SELFTEST or not WIN: return FakeSource(name)") < mk.find('if video_mode() == "nemu": return NemuSource(name, fps)') < mk.find("return WindowSource(name)"))
bn = BS[BS.index("def _nemu_bench():"):]; bn = bn[:bn.index("\ndef nemu_lib(")]
ck("6e. thử card trước khi dùng: 720×1280 rgba+vflip qua h264_nvenc 30 rồi 150 khung, < NEMU_BENCH_FPS (60) → không dùng",
   all(x in bn for x in ('"testsrc2=s=720x1280:r=60"', "run(30)", "run(150)", '"format=rgba,vflip"', '"h264_nvenc"', "fps < NEMU_BENCH_FPS", "ensure_ffmpeg()"))
   and m.NEMU_BENCH_FPS == 60.0 and 0 < bn.find("pre = nvenc_preset()") < bn.find("t0 = time.perf_counter()"))
import types
class _R:
    def __init__(s, rc): s.returncode, s.stderr = rc, b"No NVENC capable devices found"
def bench(start, per, rc=0, cpu=False):
    def run(cmd, **k):
        n = int(cmd[cmd.index("-frames:v") + 1]); time.sleep(start + n * per); return _R(rc)
    osp, ocpu, oen, opre = m.subprocess, m.ALWAYS_CPU, m.ensure_ffmpeg, m.nvenc_preset
    m.subprocess = types.SimpleNamespace(run=run); m.ALWAYS_CPU = cpu; m.ensure_ffmpeg = lambda: None; m.nvenc_preset = lambda: "p1"
    try: return m._nemu_bench()
    finally: m.subprocess, m.ALWAYS_CPU, m.ensure_ffmpeg, m.nvenc_preset = osp, ocpu, oen, opre
b1 = bench(0.6, 0.002)
ck("6f. Windows bật ffmpeg chậm (0,6 giây/lần) mà card nén nhanh (500 khung/giây) → ĐẠT (28/12a tính cả lúc bật → có thể trượt oan)", b1 == "", b1)
b2 = bench(0.1, 0.025)
ck("6g. card kẹt xung (~40 khung/giây) → không dùng, ghi rõ lý do", b2.startswith("card nén chậm (") and "cần ≥ 60" in b2, b2)
b3 = bench(0.0, 0.0, rc=1); b4 = bench(0.0, 0.0, cpu=True)
ck("6h. ffmpeg báo lỗi → « card không nén được » · STREAM_CPU=1 → không dùng", b3.startswith("card không nén được") and "NVENC" in b3 and b4.startswith("STREAM_CPU=1"), (b3, b4))

# 7. MUST · guard · số đời · VER
SUA, GUARD = rd("windows", "sua-tat-ca.py"), rd(".github", "guard", "check.py")
gb = int(re.search(r"cb-gen: (\d+)", BS).group(1)); gs = int(re.search(r"cb-gen: (\d+)", SUA).group(1))
ck("7a. số đời bluestream + sua-tat-ca ≥ 2026122806", gb >= 2026122806 and gs >= 2026122806, (gb, gs))
ck("7b. VER ≥ 28/12b + nhật ký 28/12a + 28/12b", re.search(r'VER = "(?:28/12[f-z]|29/12[a-z]|3[01]/12[a-z]|0[1-9]/01r\d+)"', SUA) is not None and "#        28/12a — 🎞 #114" in SUA
   and "#        28/12b — 🎞 #114 lượt 2" in SUA and "#        28/12c — 🎞 #114 lượt 3" in SUA and "#        28/12d — 🎞 #114 lượt 4" in SUA and "#        28/12e — 🎞 #114 lượt 5" in SUA and "#        28/12f — 🎞 #114 lượt 6" in SUA)
ADD = '"class NemuSource", "def nemu_lib(", "def nemu_acquire("'
ck("7c. MUST sua-tat-ca + guard có NemuSource / nemu_lib / nemu_acquire (và các mục cũ)", all(x.count(ADD) == 1 and x.count('"def over_next(", "self._over_tick(n, key, bool(fm))"') == 1 for x in (SUA, GUARD)))
ck("7d. giữ #205 + MUST cũ", all(x in BS for x in ("sess.last_rx = time.time()", "if time.time() - self.last_rx <= 15:", "def cmd_jar_ok(", "RTC_RS_CUT = ", "def _ask_key(", "def over_next(")))
ck("7e. tắt được: STREAM_NEMU=0", 'NEMU_ON = str(C.get("STREAM_NEMU", "1")).strip().lower() not in ("0", "off", "false", "no")' in BS)
st = BS[BS.index("                if self._adm():                                        # 28/11a"):]; st = st[:st.index("self.link.send_nowait(S_STATS")]
ck("8a. thông số phiên (CHỈ admin): vm = cách lấy hình (/adb = máy này lùi về scrcpy) · nemu = lý do không dùng", 'st["vm"] = _VMODE["v"]' in st and 'st["nemu"] = str(_NEMU["why"])[:80]' in st)
lr = SUA[SUA.index("def log_report():"):]; lr = lr[:lr.index("\ndef disk_line(")]
ck("8b. sua-tat-ca in dòng « cách lấy hình » / « bộ vẽ MuMu » mới nhất", '"cách lấy hình:" in x or "bộ vẽ MuMu" in x' in lr)
vm = BS[BS.index("def video_mode():"):]; vm = vm[:vm.index("\ndef make_source(")]
ck("8c. nhánh CAPTURE=scrcpy của MuMu đứng TRƯỚC nhánh « ép scrcpy / gdi »", 0 < vm.find('elif c == "scrcpy" and NEMU_ON and _emu_is_mumu()') < vm.find('elif c in ("scrcpy", "gdi"): v = c'))
# 9. 28/12c — FFmpeg cho NVENC
class _RR:
    def __init__(s, rc, err=b""): s.returncode, s.stderr = rc, err
DRV = (b"[h264_nvenc @ 0000] Driver does not support the required nvenc API version. Required: 12.1 Found: 11.0\n"
       b"[h264_nvenc @ 0000] The minimum required Nvidia driver for nvenc is 531.61 or newer\n[out#0/null @ 0000] Nothing was written into output file")
def ffnv(beh, ff44_ok=True, on=True):
    """beh: {đường_ffmpeg: (mã, stderr)} — chạy nvenc_ff() với ffmpeg giả."""
    calls, dl = [], []
    def run(cmd, **k):
        calls.append(cmd[0]); rc, err = beh.get(cmd[0], (0, b"")); return _RR(rc, err)
    sv = (m.subprocess, m.ensure_ffmpeg, m.ensure_ff44, m.FF44_ON, m.WIN, m.ALWAYS_CPU)
    m.subprocess = types.SimpleNamespace(run=run); m.ensure_ffmpeg = lambda: None
    m.ensure_ff44 = lambda: (dl.append(1), ff44_ok)[1]; m.FF44_ON = on; m.WIN = True; m.ALWAYS_CPU = False
    m._FFNV.update(v=None, legacy=False, why="", retry=0.0)
    try: return m.nvenc_ff(), dict(m._FFNV), calls, dl
    finally: m.subprocess, m.ensure_ffmpeg, m.ensure_ff44, m.FF44_ON, m.WIN, m.ALWAYS_CPU = sv
m.FF = "FF61"; m.FF44 = "FF44"
v, st9, calls, dl = ffnv({"FF61": (1, DRV)})
ck("9a. driver cũ (FFmpeg 6.1 báo API version / minimum driver) → tải + thử FFmpeg 4.4 → dùng 4.4 cho NVENC (legacy)", v == "FF44" and st9["legacy"] and dl == [1]
   and calls == ["FF61", "FF44"] and st9["retry"] == 0.0, (v, st9, calls))
ck("9b. … nhật ký ghi dòng lỗi CÓ ÍCH (driver), không phải « Nothing was written »", any("driver NVIDIA cũ" in x and "nvenc API version" in x for x in m.LOGS), m.LOGS[-3:])
v, st9, calls, dl = ffnv({"FF61": (1, b"[h264_nvenc @ 0] Cannot load nvEncodeAPI64.dll\n[out#0/null @ 0] Nothing was written into output file")})
ck("9c. máy không có card NVIDIA (lỗi khác) → KHÔNG tải 4.4, giữ 6.1, 10 phút sau thử lại", v == "FF61" and dl == [] and not st9["legacy"] and st9["retry"] > time.time() + 500, (v, st9, dl))
v, st9, calls, dl = ffnv({"FF61": (0, b"")})
ck("9d. card + driver mới chạy được 6.1 → giữ 6.1, không tải", v == "FF61" and dl == [] and calls == ["FF61"] and not st9["legacy"], (v, st9, calls))
v, st9, calls, dl = ffnv({"FF61": (1, DRV)}, on=False)
ck("9e. STREAM_FF44=0 → không tải 4.4", v == "FF61" and dl == [], (v, dl))
v, st9, calls, dl = ffnv({"FF61": (1, DRV), "FF44": (1, b"[h264_nvenc @ 0] OpenEncodeSessionEx failed: out of memory (10)")})
ck("9f. 4.4 cũng không chạy → giữ 6.1 (bộ nén tự lùi x264), 10 phút sau thử lại, lý do ghi cả 2", v == "FF61" and not st9["legacy"] and "FFmpeg 4.4:" in st9["why"] and st9["retry"] > 0, st9)
# không chờ: khoá đang giữ (luồng nền đang tải) → trả bản đang có ngay
m._FFNV.update(v=None, legacy=False, retry=0.0); m.WIN = True
m._FFNV["lock"].acquire(); t0 = time.time()
try: r9 = m.nvenc_ff(wait=False); pre9 = m.nvenc_preset()
finally: m._FFNV["lock"].release()
ck("9g. phiên khách lúc luồng nền đang thử / tải: nvenc_ff(wait=False) trả FFmpeg 6.1 ngay · preset p1 (chưa nhớ)", r9 == "FF61" and pre9 == "p1" and time.time() - t0 < 0.2 and m._NV_PRE["v"] is None, (r9, pre9, m._NV_PRE))
m._FFNV.update(v="FF44", legacy=True, retry=0.0); m._NV_PRE.update(v="p4", retry=0.0)
ce = m.Encoder(NSrc(), 720, 1280, 60, 3000, lambda *a: None)._cmd(5000)
cx2 = m.Encoder(NSrc(), 720, 1280, 60, 3000, lambda *a: None, cpu=True)._cmd(5000)
ck("9h. bộ nén NVENC chạy FFmpeg 4.4 · bộ nén x264 vẫn 6.1", ce[0] == "FF44" and "h264_nvenc" in ce and cx2[0] == "FF61" and "libx264" in cx2, (ce[0], cx2[0]))
sl = m._NvencSlots(); m.C.pop("NVENC_MAX", None)
got = [sl.take() for _ in range(5)]
ck("9i. driver cũ (GeForce chỉ 3 phiên NVENC) → tối đa 3 bộ nén NVENC, phiên thứ 4 dùng x264", got == [True, True, True, False, False], got)
m.C["NVENC_MAX"] = "5"; sl2 = m._NvencSlots(); got2 = [sl2.take() for _ in range(5)]; m.C.pop("NVENC_MAX", None)
ck("9j. … ghi NVENC_MAX trong cloudphone.conf thì theo đó", got2 == [True] * 5, got2)
m._FFNV.update(v=None, legacy=False, why="", retry=0.0); m._NV_PRE.update(v=None, retry=0.0)
# video_mode lúc đang thử nền
m._VMODE["v"] = None; m.C.clear(); m.C.update({"EMU": "mumu", "CAPTURE": "scrcpy"}); m.WIN = True; m.SELFTEST = False
m._NEMU.update(ok=None); m._NEMU["lock"].acquire()
try: vp = m.video_mode(); cached = m._VMODE["v"]
finally: m._NEMU["lock"].release()
ck("9k. phiên mở lúc luồng nền đang thử card / tải 4.4 → scrcpy, KHÔNG nhớ (phiên sau hỏi lại)", vp == "scrcpy" and cached is None, (vp, cached))
m.C.clear()
bt = BS[BS.index("        await asyncio.to_thread(ensure_ffmpeg)\n"):][:400]
ck("9l. lúc bật dịch vụ: tải FFmpeg 6.1 xong mới chạy nền _boot_probe (không còn gọi video_mode() chặn vòng chính)",
   'threading.Thread(target=_boot_probe, daemon=True, name="vmode").start()' in bt and "{_VMODE['v'] or 'đang thử (chạy nền)'}" in BS
   and "        video_mode()                                     # ghi nhật ký" not in BS)
bp = BS[BS.index("def _boot_probe():"):]; bp = bp[:bp.index("\ndef make_source(")]
ck("9m. _boot_probe giữ khoá bộ vẽ MuMu suốt lúc thử NVENC rồi mới chọn cách lấy hình", bp.find('with _NEMU["lock"]:') < bp.find("nvenc_ff()") < bp.find("video_mode()"))
ck("9n. FFmpeg 4.4 = bản chính thức Gyan 4.4 (NVENC API 11.0, driver ≥ 456.71) · tắt STREAM_FF44=0",
   'FF44_URL = "https://github.com/GyanD/codexffmpeg/releases/download/4.4/ffmpeg-4.4-essentials_build.zip"' in BS
   and 'FF44_ON = str(C.get("STREAM_FF44", "1"))' in BS)
rn = BS[BS.index("    def _run(self):\n        lib, np = _NEMU[\"dll\"], self.np"):]; rn = rn[:rn.index("    def resized(self):")]
ck("9o. 28/12d: vòng lấy khung nhịp theo cap_rate() (không còn theo rate) · tắt STREAM_NEMU_OVER", "d = 1.0 / max(self.cap_rate(), 1)" in rn and "1.0 / max(self.rate, 1)" not in rn
   and 'NEMU_OVER = max(1.0, min(_float_conf("STREAM_NEMU_OVER", 2.0), 4.0))' in BS)
# 10. 28/12e — màn đứng yên không nạp lại khung cũ
m._NEMU.update(ok=True, why="", dll=fk, root=r"X:\MuMu", path="fake"); m._NEMU["h"].clear(); fk.fail = False; fk.off.clear(); fk.w, fk.h = 720, 1280
m._VMODE["v"] = "nemu"; m.SELFTEST = False; m.WIN = True
fk.static = True
sx = m.make_source("cp_a", 30); sx.open(); sx.set_rate(30)
n0, s0 = sx.n, sx.n_same; time.sleep(1.0); rs, rsame = sx.n - n0, sx.n_same - s0
ck("10a. màn đứng yên → chỉ nhắc lại ~10 khung/giây (NEMU_KEEP_S 0,1), còn lại bỏ (n_same)", sx.sparse and 6 <= rs <= 13 and rsame >= 30, (rs, rsame))
fk.static = False; n0 = sx.n; time.sleep(1.0); rc = sx.n - n0
ck("10b. màn đổi liên tục → báo đủ nhịp lấy khung (~60/giây với máy 30 FPS)", 45 <= rc <= 66, rc)
sx.stop(); time.sleep(0.2)
okeep = m.NEMU_KEEP_S; m.NEMU_KEEP_S = 0.0; sy = m.NemuSource("cp_a", 30); m.NEMU_KEEP_S = okeep
ck("10c. STREAM_NEMU_KEEP_S=0 → không sparse (nạp đều như 28/12d)", sy.sparse is False)
ck("10d. so khung theo khối 8 byte: giống / khác / khác cỡ", m._frame_same(*(lambda a: (a, a.copy()))(__import__("numpy").full((8, 8, 4), 7, "uint8")))
   and not m._frame_same(__import__("numpy").zeros((8, 8, 4), "uint8"), __import__("numpy").ones((8, 8, 4), "uint8"))
   and not m._frame_same(__import__("numpy").zeros((8, 8, 4), "uint8"), __import__("numpy").zeros((8, 4, 4), "uint8")))
class _Pipe:
    def __init__(s): s.n = 0
    def write(s, mv): s.n += 1; return len(mv)
class _Proc:
    def __init__(s): s.stdin = _Pipe()
    def poll(s): return None
class _FSrc:
    def __init__(s, sparse):
        import numpy as np
        s.sparse = sparse; s.latest = np.zeros((4, 4, 4), np.uint8); s.n = 1; s.stopping = False; s.cond = threading.Condition(); s.cw, s.ch = 4, 4
def feed(sparse, bump):
    src = _FSrc(sparse); e = m.Encoder(src, 4, 4, 30, 500, lambda *a: None); e.proc = _Proc(); e.alive = True
    t = threading.Thread(target=e._feed, daemon=True); t.start()
    t0 = time.time()
    while time.time() - t0 < 1.0:
        time.sleep(0.1)
        if bump:
            with src.cond: src.n += 1; src.cond.notify_all()
    e.alive = False; src.stopping = True
    with src.cond: src.cond.notify_all()
    t.join(1); return e.proc.stdin.n
fs0, fs1, fw0 = feed(True, False), feed(True, True), feed(False, False)
ck("10e. bộ nạp: nguồn sparse không đổi → nạp 1 lần · đổi 10 lần/giây → ~10 · nguồn cửa sổ (không sparse) vẫn nạp lại đều như cũ (≥ 15)", fs0 == 1 and 8 <= fs1 <= 12 and fw0 >= 15, (fs0, fs1, fw0))
# 11. 28/12f — đo trong máy chủ
fk.static = False; m._NEMU["h"].clear()
sz = m.make_source("cp_a", 30); sz.open(); time.sleep(0.3)
fk.static = True; time.sleep(0.4)
sz.mark_touch(); time.sleep(0.15); fk.static = False; time.sleep(0.3)
dg = sz.diag(); sz.stop(); time.sleep(0.2)
ck("11a. chạm (DOWN) → khung ĐỔI đầu tiên: t2f ≈ 150 ms (±80) · uf = khung đổi / giây", dg["t2f"] is not None and 70 <= dg["t2f"] <= 260 and dg["uf"] > 0, dg)
ip = BS[BS.index("    def _input(self, t, p):"):][:900]
ck("11b. _input: lệnh chạm DOWN (a == 0) báo NemuSource.mark_touch · thông số admin gồm diag()", 'if a == 0 and isinstance(getattr(self, "src", None), NemuSource): self.src.mark_touch()' in ip
   and 'if isinstance(self.src, NemuSource): st.update(self.src.diag())' in BS)
fd = BS[BS.index("    def _feed(self):"):]; fd = fd[:fd.index("    def _rtp(self):")]
ck("10f. bộ nạp vừa nghỉ → nạp NGAY khung mới (không chờ / dồn nhịp cũ)", "if sparse and time.perf_counter() - nxt > step: nxt = time.perf_counter()" in fd)
m.SELFTEST = SELF

print(f"\n{OK} đạt · {FAIL} lỗi")
sys.exit(1 if FAIL else 0)
