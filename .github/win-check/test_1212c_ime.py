# -*- coding: utf-8 -*-
"""12/12c · #112 (video chủ shop thử trên iPhone 13:39): khách chạm vào ô nhập chữ trong máy → web / app TỰ BẬT bàn phím.
   1. ime_parse: đọc `dumpsys input_method` Android 9 / 12 (mCurrentTextBoxAttribute + mServedInputConnectionWrapper)
      và 13–15 (mCurrentEditorInfo + mServedInputConnection) — mẫu Android 15 lấy thật trên MuMu (WebView: chọn ô / chạm chỗ trống)
      · bật chỉ khi app đang XIN HIỆN bàn phím (mInputShown=true) — game giữ ô ẩn đã cụp bàn phím → tắt
      · ime_sig: dấu lần xin hiện bàn phím gần nhất (mSoftInputShowHideHistory, Android 11+) — khách chạm lại ô → dấu đổi
   2. Phiên: chỉ đọc khi app khách xin ("imewatch"); chạm liên tục → đọc 1 lần sau cú CUỐI; chưa thấy ô → đọc lại 1 lần;
      gửi S_IME {"ime","it","n","sq"}; Back / Home / Enter cũng đọc; STREAM_IME=0 tắt hẳn
   3. Kiểm tĩnh: S_IME = 0x8C không trùng mã khác · WELCOME báo "ime" · sua-tat-ca VER 12/12c · cb-gen · MUST có ime_parse (sua + guard)
   4. (tuỳ chọn) MuMu thật ở 127.0.0.1:16384: ime_probe trả bật / tắt đúng — không có máy thì bỏ qua
   Chạy: python3 .github/win-check/test_1212c_ime.py"""
import importlib.util, io, json, os, re, sys, threading, time, types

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


def load_mod(mod_name, *rel):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    _o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = _o
    return m


bs = load_mod("bluestream_1212c", "windows", "bluestream.py")
BSS = rd("windows", "bluestream.py")

print("1. ime_parse — Android 9 / 12 / 15")
A15_ON = """      mInputShown=true
      mLastImeTargetWindow=android.os.BinderProxy@9f14364
--
  mCurrentEditorInfo:
    inputType=0xc0a1 imeOptions=0x12000005 privateImeOptions=null
--
  mServedInputConnection=RemoteInputConnectionImpl{connection=org.chromium.content.browser.input.ThreadedInputConnection@84e7c5c mDeactivateRequested=false mServedView=android.webkit.WebView{6132acf V
  mServedInputConnectionHandler=Handler (android.os.Handler) {e772b65}
"""
A15_OFF = """      mInputShown=false
      mLastImeTargetWindow=android.os.BinderProxy@9f14364
--
  mCurrentEditorInfo:
    inputType=0x0 imeOptions=0x12000000 privateImeOptions=null
--
  mServedInputConnection=null
  mServedInputConnectionHandler=null
"""
A15_NULL_ED = """      mInputShown=false
--
  mCurrentEditorInfo: null
--
  mServedInputConnection=null
"""
A12_ON = """  mShowRequested=true mShowExplicitlyRequested=false mShowForced=false mInputShown=true
--
  mCurrentTextBoxAttribute:
    inputType=0x1 imeOptions=0x6 privateImeOptions=null
--
  mServedInputConnectionWrapper=android.view.inputmethod.InputMethodManager$ControlledInputConnectionWrapper@a1b2c3{connection=com.android.internal.widget.EditableInputConnection@d4e5 finished=false mParentInputMethodManager.mActive=true mServedView=android.widget.EditText{...}}
"""
A12_OFF = """  mShowRequested=false mShowExplicitlyRequested=false mShowForced=false mInputShown=false
--
  mCurrentTextBoxAttribute: null
--
  mServedInputConnectionWrapper=null
"""
A9_FINISHED = """  mInputShown=false
--
  mCurrentTextBoxAttribute:
    inputType=0x81 imeOptions=0x6 privateImeOptions=null
--
  mServedInputConnectionWrapper=android.view.inputmethod.InputMethodManager$ControlledInputConnectionWrapper@1{connection=null finished=true mParentInputMethodManager.mActive=false mServedView=null}
"""
A9_PW = A12_ON.replace("inputType=0x1 ", "inputType=0x81 ")
A12_HIDDEN = A12_ON.replace("mShowRequested=true", "mShowRequested=false").replace("mInputShown=true", "mInputShown=false")
A15_HIST = A15_ON + """--
    SoftInputShowHide[0] #0:
      time=2026-12-12 15:28:54.598 (timestamp=145047)
      reason=SHOW_SOFT_INPUT inFullscreenMode=false
      requestClient=ClientState{1171ef2 mUid=10019 mPid=1920 mSelfReportedDisplayId=0}
--
    SoftInputShowHide[0] #1:
      time=2026-12-12 15:28:56.423 (timestamp=146873)
      reason=SHOW_SOFT_INPUT inFullscreenMode=false
      requestClient=ClientState{1171ef2 mUid=10019 mPid=1920 mSelfReportedDisplayId=0}
--
    SoftInputShowHide[0] #2:
      time=2026-12-12 15:29:03.100 (timestamp=153550)
      reason=HIDE_SOFT_INPUT inFullscreenMode=false
"""
ck("Android 15 (MuMu thật) · WebView chọn ô → bật, inputType 0xc0a1", bs.ime_parse(A15_ON) == (True, 0xc0a1), bs.ime_parse(A15_ON))
ck("Android 15 · chạm chỗ trống trong trang → tắt (inputType 0, không kết nối)", bs.ime_parse(A15_OFF) == (False, 0), bs.ime_parse(A15_OFF))
ck("Android 15 · mCurrentEditorInfo: null → tắt", bs.ime_parse(A15_NULL_ED)[0] is False)
ck("Android 12 · EditText chọn + app xin hiện bàn phím (mInputShown=true) → bật", bs.ime_parse(A12_ON) == (True, 1), bs.ime_parse(A12_ON))
ck("Android 12 · ô vẫn chọn nhưng app đã cụp bàn phím (game giữ ô ẩn, mInputShown=false) → tắt", bs.ime_parse(A12_HIDDEN) == (False, 1), bs.ime_parse(A12_HIDDEN))
ck("Android 12 · không ô nào → tắt", bs.ime_parse(A12_OFF) == (False, 0), bs.ime_parse(A12_OFF))
ck("Android 9 · kết nối cũ đã đóng (finished=true) → tắt", bs.ime_parse(A9_FINISHED)[0] is False, bs.ime_parse(A9_FINISHED))
ck("ô mật khẩu giữ inputType 0x81 (web đổi kiểu bàn phím)", bs.ime_parse(A9_PW) == (True, 0x81), bs.ime_parse(A9_PW))
ck("bản Android lạ (không có phần app) → theo mInputShown", bs.ime_parse("  mInputShown=true\n") == (True, 1) and bs.ime_parse("  mInputShown=false\n") == (False, 0))
ck("chữ rỗng / None → tắt, không lỗi", bs.ime_parse("") == (False, 0) and bs.ime_parse(None) == (False, 0))
ck("ime_sig: dấu = lần XIN HIỆN mới nhất (bỏ qua HIDE), chỉ chữ số", bs.ime_sig(A15_HIST) == "20261212152856423", bs.ime_sig(A15_HIST))
ck("ime_sig: Android cũ / không có lịch sử → \"\"", bs.ime_sig(A12_ON) == "" and bs.ime_sig("") == "" and bs.ime_sig(None) == "")
ck("ime_sig: chạm lại ô (thêm 1 lần xin hiện) → dấu đổi",
   bs.ime_sig(A15_HIST + "--\n      time=2026-12-12 15:29:10.002 (timestamp=160452)\n      reason=SHOW_SOFT_INPUT inFullscreenMode=false\n") == "20261212152910002")
ck("ime_parse vẫn đúng khi có thêm dòng lịch sử (grep -B1 -A1)", bs.ime_parse(A15_HIST) == (True, 0xc0a1), bs.ime_parse(A15_HIST))

_calls = []
_real_adb = bs.adb
bs.adb = lambda serial, *a, timeout=20: (_calls.append((serial, a, timeout)) or (0, A15_ON, ""))
ck("ime_probe: 1 lệnh adb shell, quá giờ 4 giây, lọc bằng grep trong máy (cả dòng lịch sử xin hiện) → (bật, inputType, dấu)",
   bs.ime_probe("127.0.0.1:16416") == (True, 0xc0a1, "")
   and _calls[-1][1][0] == "shell" and _calls[-1][2] == 4 and "dumpsys input_method | grep -E -B1 -A1" in _calls[-1][1][1]
   and "reason=SHOW_" in _calls[-1][1][1], _calls[-1:])
bs.adb = lambda serial, *a, timeout=20: (0, A15_HIST, "")
ck("ime_probe: có lịch sử → trả dấu lần xin hiện", bs.ime_probe("x") == (True, 0xc0a1, "20261212152856423"), bs.ime_probe("x"))
bs.adb = lambda serial, *a, timeout=20: (1, "", "")
ck("ime_probe: grep không thấy dòng (rc 1) → tắt", bs.ime_probe("x") == (False, 0, ""))
bs.adb = lambda serial, *a, timeout=20: (-1, "", "timeout")
ck("ime_probe: adb quá giờ → None (không báo sai cho khách)", bs.ime_probe("x") is None)
bs.adb = _real_adb

print("2. Phiên: chỉ đọc khi app xin · dồn cú chạm · đọc lại 1 lần · gửi S_IME")


class FakeCtl:
    def __init__(self): self.ev = []
    def touch(self, *a): self.ev.append(("t",) + a)
    def key(self, *a): self.ev.append(("k",) + a)
    def press(self, *a): self.ev.append(("p",) + a)
    def text(self, *a): pass
    def scroll(self, *a): pass
    def rotate(self, *a): pass
    def notif(self): pass
    def clip_set(self, *a): pass


class FakeLink:
    def __init__(self): self.out = []
    def send_nowait(self, t, b): self.out.append((t, json.loads(b.decode())))


class FakeLoop:
    def call_soon_threadsafe(self, f, *a): f(*a)


def mk_sess():
    s = bs.Session.__new__(bs.Session)
    s.ime_w = False; s.ime_n = 0; s.ime_rep = 0; s.ime_due = 0.0; s.ime_th = None; s.ime_ev = threading.Event()
    s.closed = False; s.serial = "127.0.0.1:16416"; s.name = "thử"; s.ctl = FakeCtl(); s.link = FakeLink(); s.loop = FakeLoop()
    return s


def touch(s, a, x=1000, y=2000):
    s._input(bs.C_TOUCH, bytes([a, 0]) + x.to_bytes(2, "big") + y.to_bytes(2, "big"))


def wait_for(pred, t=3.0):
    end = time.time() + t
    while time.time() < end:
        if pred(): return True
        time.sleep(0.02)
    return pred()


probes = []
seq = []
def fake_probe(serial):
    probes.append(time.time()); return seq.pop(0) if seq else (False, 0)
bs.ime_probe = fake_probe

s = mk_sess()
touch(s, 0); touch(s, 1); time.sleep(0.6)
ck("app cũ (không xin imewatch) → chạm KHÔNG đọc gì", not probes and not s.link.out and s.ime_th is None)

seq[:] = [(False, 0), (False, 0)]
s._input(bs.C_CMD, json.dumps({"cmd": "imewatch", "on": 1}).encode())
ck("xin imewatch → bật theo dõi + đọc ngay (≤ 0,2 giây)", s.ime_w and wait_for(lambda: len(probes) >= 1, 1.0), (s.ime_w, len(probes)))
ck("đọc chưa thấy ô → tự đọc lại đúng 1 lần sau ~0,7 giây",
   wait_for(lambda: len(probes) >= 2, 1.5) and 0.55 <= probes[1] - probes[0] <= 1.2 and (time.sleep(1.0) or len(probes) == 2), [round(p - probes[0], 2) for p in probes])
ck("mỗi lần đọc gửi S_IME {ime, it, n, sq}", len(s.link.out) == 2 and all(t == bs.S_IME and set(j) == {"ime", "it", "n", "sq"} for t, j in s.link.out), s.link.out)

probes.clear(); s.link.out.clear(); seq[:] = [(True, 0xc0a1, "20261212152856423")]
t0 = time.time()
for i in range(6):                                   # game: 6 cú chạm liên tục cách nhau 0,1 giây
    touch(s, 0); touch(s, 1); t_last = time.time(); time.sleep(0.1)
ck("chạm liên tục 6 lần → chỉ đọc 1 lần, ~0,3 giây sau cú CUỐI", wait_for(lambda: len(probes) >= 1, 1.5) and (time.sleep(0.5) or len(probes) == 1)
   and 0.25 <= probes[0] - t_last <= 0.6, [round(p - t_last, 2) for p in probes])
ck("thấy ô chữ → gửi ime 1 · it 0xc0a1 · n = số lượt chạm mới nhất · sq = dấu xin hiện", s.link.out and s.link.out[-1][1]["ime"] == 1
   and s.link.out[-1][1]["it"] == 0xc0a1 and s.link.out[-1][1]["n"] == s.ime_n and s.link.out[-1][1]["sq"] == "20261212152856423", s.link.out)
ck("thấy ô rồi thì KHÔNG đọc lại thêm", len(probes) == 1)

probes.clear(); s.link.out.clear(); seq[:] = [(False, 0), (False, 0)]
s._input(bs.C_KEY, bytes([0]) + (66).to_bytes(4, "big") + (0).to_bytes(4, "big"))
time.sleep(0.6)
ck("Enter lúc nhấn xuống chưa đọc (chờ nhả phím)", not probes, probes)
s._input(bs.C_KEY, bytes([1]) + (66).to_bytes(4, "big") + (0).to_bytes(4, "big"))
ck("nhả Enter → đọc lại (gửi biểu mẫu thường làm ô mất chọn)", wait_for(lambda: len(probes) >= 1, 1.5))
time.sleep(1.0); probes.clear(); s.link.out.clear(); seq[:] = [(False, 0)]
s._input(bs.C_KEY, bytes([1]) + (29).to_bytes(4, "big") + (0).to_bytes(4, "big"))
time.sleep(0.6)
ck("phím chữ thường (A) không làm đọc", not probes, probes)
s._input(bs.C_CMD, json.dumps({"cmd": "back"}).encode())
ck("lệnh Back → bấm phím + đọc lại sau ~0,6 giây", ("p", bs.KEYCODE["back"]) in s.ctl.ev and wait_for(lambda: len(probes) >= 1, 1.5))

time.sleep(1.0); probes.clear(); s.link.out.clear()
s._input(bs.C_CMD, json.dumps({"cmd": "imewatch", "on": 0}).encode())
touch(s, 0); touch(s, 1); time.sleep(0.7)
ck("app tắt theo dõi (on 0) → chạm không đọc nữa", not s.ime_w and not probes, probes)

s2 = mk_sess(); s2.closed = True
s2._input(bs.C_CMD, json.dumps({"cmd": "imewatch", "on": 1}).encode())
time.sleep(0.3)
ck("phiên đã đóng → không đọc, không gửi", not s2.link.out)

old = bs.IME_WATCH; bs.IME_WATCH = False
s3 = mk_sess(); probes.clear()
s3._input(bs.C_CMD, json.dumps({"cmd": "imewatch", "on": 1}).encode()); touch(s3, 1); time.sleep(0.6)
ck("STREAM_IME=0 → xin cũng không bật", not s3.ime_w and not probes)
bs.IME_WATCH = old
s.closed = True; s.ime_ev.set()

print("3. Kiểm tĩnh")
codes = {k: v for k, v in vars(bs).items() if re.fullmatch(r"S_[A-Z_]+", k) and isinstance(v, int)}
ck("S_IME = 0x8C, không trùng mã máy chủ khác", bs.S_IME == 0x8C and list(codes.values()).count(0x8C) == 1, codes)
ck("WELCOME báo ime 1 (trừ xem trước admin) · có thể tắt STREAM_IME",
   'if IME_WATCH and not self.is_preview' in BSS and 'wel["ime"] = 1' in BSS and 'C.get("STREAM_IME", "1")' in BSS)
ck("chạm nhả tay mới đọc (a == 1) · Back / Tab / Enter / Esc", "if a == 1 and self.ime_w: self._ime_kick(IME_DELAY)" in BSS
   and "code in (4, 61, 66, 111, 160)" in BSS)
ck("dòng khởi động có bản 12/12c", "bản 12/12c: chạm vào ô nhập chữ trong máy" in BSS)
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
SUA = rd("windows", "sua-tat-ca.py"); GRD = rd(".github", "guard", "check.py")
spec = importlib.util.spec_from_file_location("sua_1212c", os.path.join(ROOT, "windows", "sua-tat-ca.py"))
sua = importlib.util.module_from_spec(spec); _o = sys.stdout; sys.stdout = io.StringIO()
try: spec.loader.exec_module(sua)
finally: sys.stdout = _o
ck("sua-tat-ca VER 12/12c · cb-gen sua + bluestream ≥ 2026121203", sua.VER in ("12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026121203 and gen(BSS) >= 2026121203,
   (sua.VER, gen(SUA), gen(BSS)))
ck("MUST bluestream có def ime_parse( (sua-tat-ca + guard) và có thật trong file",
   "def ime_parse(" in sua.MUST["bluestream.py"] and '"def _rtc_fast(", "def ime_parse("' in GRD and all(m in BSS for m in sua.MUST["bluestream.py"]))
ck("dấu bản bluestream trong FILES / MARK_RUN còn khớp file", ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES
   and sua.MARK_RUN["bluestream"] in BSS)
ck("không có địa chỉ IP / khoá bí mật mới trong phần thêm", not re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", BSS[BSS.index("# 12/12c · #112"):BSS.index("def ime_probe(")]))

print("4. MuMu thật (tuỳ chọn)")
ADB_MUMU = r"D:\Program Files\Netease\MuMuPlayer\nx_main\adb.exe"
if os.name == "nt" and os.path.isfile(ADB_MUMU) and os.environ.get("CB_TEST_MUMU") == "1":
    bs.ADB = ADB_MUMU
    st = importlib.reload  # noqa (giữ tên)
    r = bs.adb("127.0.0.1:16384", "shell", "echo ok", timeout=5)
    if r[0] == 0:
        real = load_mod("bluestream_1212c_live", "windows", "bluestream.py"); real.ADB = ADB_MUMU
        got = real.ime_probe("127.0.0.1:16384")
        ck("ime_probe trên MuMu trả (bool, int, str)", isinstance(got, tuple) and len(got) == 3 and isinstance(got[0], bool) and isinstance(got[2], str), got)
    else:
        print("  (bỏ qua: MuMu chưa bật)")
else:
    print("  (bỏ qua: đặt CB_TEST_MUMU=1 trên máy có MuMu để thử thật)")

print(f"\n== {OK} đạt, {FAIL} lỗi ==")
sys.exit(1 if FAIL else 0)
