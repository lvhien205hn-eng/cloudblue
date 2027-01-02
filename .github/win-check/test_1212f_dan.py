# -*- coding: utf-8 -*-
"""12/12f · #119 (video khách 19:25): gõ CÓ DẤU vào ô chat của game WEB mở trong Chrome của máy → chữ có dấu mất, chữ không dấu vẫn vào.
   Chữ ngoài ASCII đi đường dán (bộ nhớ copy + phím PASTE) — Chrome / WebView / Firefox bỏ qua phím PASTE.
   1. paste_how: Termux → Ctrl+Alt+V · ô đang nhận chữ là trang web (kết nối org.chromium… / org.mozilla… / WebView) → Ctrl+V
      · ô thường (EditText) → phím PASTE như cũ · không đọc được ô → theo gói app (trình duyệt → Ctrl+V) · tắt được PASTE_CTRL_V=0
   2. Luồng gửi thật (_writer): Chrome → đặt bộ nhớ copy KHÔNG kèm dán, rồi Ctrl+V (V + META_CTRL) · Zalo → bộ nhớ copy + dán (phím PASTE)
      · Termux → Ctrl+Alt+V · thứ tự với phím xoá (DEL) trước / sau giữ nguyên · gom chữ gõ liền trong 40 ms thành 1 lần dán
   3. _fg_pkg đọc gói app + dòng kết nối nhập chữ trong CÙNG 1 lệnh adb, nhớ 2 giây
   4. Kiểm tĩnh: sua-tat-ca VER 12/12f · cb-gen ≥ 2026121206 · MUST có paste_how (sua + guard) · dòng khởi động · không IP mới
   Chạy: python3 .github/win-check/test_1212f_dan.py"""
import importlib.util, io, os, queue, re, struct, sys, threading, time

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


bs = load_mod("bluestream_1212f", "windows", "bluestream.py")
BSS = rd("windows", "bluestream.py")

# dòng kết nối nhập chữ thật (Android 15 MuMu — WebView) và mẫu Android 12 (EditText thường)
IC_WEB15 = ("RemoteInputConnectionImpl{connection=org.chromium.content.browser.input.ThreadedInputConnection@84e7c5c mDeactivateRequested=false "
            "mServedView=android.webkit.WebView{6132acf V")
IC_CHROME12 = ("android.view.inputmethod.InputMethodManager$ControlledInputConnectionWrapper@a1{connection=org.chromium.content.browser.input."
               "ThreadedInputConnection@3f finished=false mParentInputMethodManager.mActive=true mServedView=org.chromium.chrome.browser.compositor.CompositorViewHolder")
IC_EDIT12 = ("android.view.inputmethod.InputMethodManager$ControlledInputConnectionWrapper@a1b2c3{connection=com.android.internal.widget."
             "EditableInputConnection@d4e5 finished=false mParentInputMethodManager.mActive=true mServedView=android.widget.EditText")
IC_GECKO = "RemoteInputConnectionImpl{connection=org.mozilla.geckoview.GeckoInputConnection@11 mDeactivateRequested=false mServedView=org.mozilla.geckoview.GeckoView{1"
IC_DEAD9 = "android.view.inputmethod.InputMethodManager$ControlledInputConnectionWrapper@1{connection=null finished=true mParentInputMethodManager.mActive=false mServedView=null}"

print("1. paste_how — chọn cách dán")
ph = bs.paste_how
ck("game web trong Chrome (máy khách #119, Android 15) → Ctrl+V", ph("com.android.chrome", IC_WEB15) == "cv")
ck("Chrome Android 12 (ThreadedInputConnection) → Ctrl+V", ph("com.android.chrome", IC_CHROME12) == "cv")
ck("app bất kỳ nhúng trang web (WebView: Facebook, game H5…) → Ctrl+V", ph("com.facebook.katana", IC_WEB15) == "cv" and ph("vn.game.h5", IC_WEB15) == "cv")
ck("Firefox (GeckoView) → Ctrl+V", ph("org.mozilla.firefox", IC_GECKO) == "cv")
ck("Zalo / app thường (EditText) → phím PASTE như cũ", ph("com.zing.zalo", IC_EDIT12) == "key")
ck("thanh địa chỉ Chrome (EditText thường) → phím PASTE (vẫn dán được)", ph("com.android.chrome", IC_EDIT12) == "key")
ck("không đọc được ô · gói trình duyệt (Chrome, Chrome Beta, Cốc Cốc, Edge, Samsung, Brave, Opera, Firefox, tên có 'browser') → Ctrl+V",
   all(ph(p, "") == "cv" for p in ("com.android.chrome", "com.chrome.beta", "com.coccoc.trinhduyet", "com.microsoft.emmx",
                                    "com.sec.android.app.sbrowser", "com.brave.browser", "com.opera.browser", "org.mozilla.firefox",
                                    "com.example.minibrowser")), [(p, ph(p, "")) for p in ("com.android.chrome", "com.coccoc.trinhduyet")])
ck("kết nối đã đóng (connection=null) / 'null' → theo gói app", ph("com.android.chrome", IC_DEAD9) == "cv" and ph("com.android.chrome", "null") == "cv"
   and ph("com.zing.zalo", IC_DEAD9) == "key")
ck("không đọc được gì / game thường → phím PASTE như cũ", ph("", "") == "key" and ph(None, None) == "key" and ph("com.supercell.clashofclans", "") == "key")
ck("gói lạ chỉ GIỐNG tiền tố (com.android.chromex, com.chromeless) → không nhận nhầm", ph("com.android.chromex", "") == "key" and ph("com.chromeless", "") == "key")
ck("Termux (và gói con) → Ctrl+Alt+V như 17/11e, kể cả đang mở ô web", ph("com.termux", "") == "cav" and ph("com.termux.x11", IC_WEB15) == "cav")
_cv, _tm = bs.PASTE_CV, bs.PASTE_TERMUX
try:
    bs.PASTE_CV = False
    ck("PASTE_CTRL_V=0 → luôn phím PASTE (trừ Termux)", ph("com.android.chrome", IC_WEB15) == "key" and ph("com.termux", "") == "cav")
    bs.PASTE_CV = True; bs.PASTE_TERMUX = False
    ck("PASTE_TERMUX=0 → Termux không Ctrl+Alt+V", ph("com.termux", "") == "key")
finally:
    bs.PASTE_CV, bs.PASTE_TERMUX = _cv, _tm
ck("cấu hình PASTE_CTRL_V mặc định BẬT", bs.PASTE_CV is True and 'C.get("PASTE_CTRL_V", "1")' in BSS)

print("2. Luồng gửi thật (_writer)")


def run_writer(pkg, ic, items):
    c = object.__new__(bs.Control)
    c.q = queue.Queue(); c.ready = threading.Event(); c.ready.set(); c.dead = False; c.seq = 0
    c.serial = "test-1212f"; c.fg = pkg; c.fg_ic = ic; c.fg_t = time.time() + 999          # nhớ sẵn → không gọi adb
    out = []
    c._raw = lambda b: out.append(bytes(b))
    for it in items: c.q.put(it)
    c.q.put(("raw", b"")); c.q.put(None)                 # gói rỗng cuối: dấu dừng None không bị gom chung với lần dán (ngoài thật stop() đặt dead trước)
    th = threading.Thread(target=c._writer, daemon=True); th.start(); th.join(10)
    return out, th.is_alive()


def parse(out):
    """Gói scrcpy → danh sách gọn: ("clip", paste, text) · ("key", action, code, meta) · ("raw", bytes)."""
    res = []
    for b in out:
        if not b: continue
        while b:
            t = b[0]
            if t == 9:
                _, seq, paste, n = struct.unpack(">BqBI", b[:14]); res.append(("clip", paste, b[14:14 + n].decode("utf-8"))); b = b[14 + n:]
            elif t == 0:
                _, a, code, rep, meta = struct.unpack(">BBiii", b[:14]); res.append(("key", a, code, meta)); b = b[14:]
            else:
                res.append(("raw", b)); b = b""
    return res


DEL = struct.pack(">BBiii", 0, 0, 67, 0, 0) + struct.pack(">BBiii", 0, 1, 67, 0, 0)
items = [("raw", DEL), ("paste", "à"), ("raw", b"\x01\x00\x00\x00\x01n")]
out, alive = run_writer("com.android.chrome", IC_WEB15, items)
got = parse(out)
want = [("key", 0, 67, 0), ("key", 1, 67, 0), ("clip", 0, "à"), ("key", 0, 50, 0x3000), ("key", 1, 50, 0x3000), ("raw", b"\x01\x00\x00\x00\x01n")]
ck("Chrome: xoá 'a' → bộ nhớ copy 'à' (KHÔNG dán bằng phím PASTE) → Ctrl+V → chữ sau, đúng thứ tự", got == want and not alive, got)
out, alive = run_writer("com.zing.zalo", IC_EDIT12, [("paste", "Xin chào")])
ck("Zalo (EditText): bộ nhớ copy + dán bằng phím PASTE như cũ, không Ctrl+V", parse(out) == [("clip", 1, "Xin chào")] and not alive, parse(out))
out, alive = run_writer("com.termux", "", [("paste", "ls ~/tài-liệu")])
g = parse(out)
ck("Termux: bộ nhớ copy + Ctrl+Alt+V như cũ", not alive and g[:1] == [("clip", 0, "ls ~/tài-liệu")] and [x[2] for x in g[1:]] == [50, 50]
   and all(x[3] == 0x1000 | 0x2000 | 0x02 | 0x10 for x in g[1:]), g)
out, alive = run_writer("com.android.chrome", IC_WEB15, [("paste", "你"), ("paste", "好"), ("paste", " สวัสดี")])
g = parse(out)
ck("chữ Trung / Thái gõ liền (≤ 40 ms) → gom 1 lần dán + 1 lần Ctrl+V", not alive and g == [("clip", 0, "你好 สวัสดี"), ("key", 0, 50, 0x3000), ("key", 1, 50, 0x3000)], g)

print("3. _fg_pkg: gói app + kết nối nhập chữ trong 1 lệnh adb")
calls = []
FAKE = ("  mCurrentFocus=Window{5d1 u0 com.android.chrome/org.chromium.chrome.browser.ChromeTabbedActivity}\n"
        "  mFocusedApp=ActivityRecord{2b u0 com.android.chrome/org.chromium.chrome.browser.ChromeTabbedActivity t12}\n"
        "  mServedInputConnection=" + IC_WEB15 + "\n")
_adb = bs.adb
try:
    bs.adb = lambda serial, *a, **k: (calls.append(a), (0, FAKE, ""))[1]
    c = object.__new__(bs.Control); c.serial = "test-1212f"; c.fg = ""; c.fg_t = 0.0; c.fg_ic = ""
    p1 = c._fg_pkg(); p2 = c._fg_pkg()
    ck("đọc đúng gói Chrome + dòng kết nối WebView", p1 == "com.android.chrome" and "org.chromium.content.browser.input.ThreadedInputConnection" in c.fg_ic, (p1, c.fg_ic))
    ck("1 lệnh adb gồm cả dumpsys window + dumpsys input_method · lần 2 trong 2 giây không gọi lại", len(calls) == 1
       and "dumpsys window" in calls[0][-1] and "dumpsys input_method" in calls[0][-1] and p2 == p1, calls)
    ck("paste_how theo kết quả đọc thật → Ctrl+V", bs.paste_how(c.fg, c.fg_ic) == "cv")
    bs.adb = lambda serial, *a, **k: (1, "", "error: device offline")
    c.fg_t = 0.0; p3 = c._fg_pkg()
    ck("adb lỗi → gói '' + kết nối '' (dán phím PASTE như cũ, không văng)", p3 == "" and c.fg_ic == "" and bs.paste_how(p3, c.fg_ic) == "key")
finally:
    bs.adb = _adb
ck("Control.__init__ khởi tạo fg_ic", 'self.fg = ""; self.fg_t = 0.0; self.fg_ic = ""' in BSS)

print("4. Kiểm tĩnh")
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
SUA = rd("windows", "sua-tat-ca.py"); GRD = rd(".github", "guard", "check.py")
sua = load_mod("sua_1212f", "windows", "sua-tat-ca.py")
ck("sua-tat-ca VER 12/12f · cb-gen sua + bluestream ≥ 2026121206", sua.VER in ("12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026121206 and gen(BSS) >= 2026121206,
   (sua.VER, gen(SUA), gen(BSS)))
ck("MUST bluestream có def paste_how( (sua-tat-ca + guard) và mọi MUST có thật trong file",
   "def paste_how(" in sua.MUST["bluestream.py"] and '"def ime_parse(", "def paste_how("' in GRD and all(m in BSS for m in sua.MUST["bluestream.py"]))
ck("dòng khởi động có bản 12/12f", "bản 12/12f: chữ có dấu / chữ nước ngoài vào ô trang web" in BSS)
blk = BSS[BSS.index("# 12/12f · #119"):BSS.index("# 12/12c · #112")]
ck("không có địa chỉ IP / khoá bí mật trong phần thêm", not re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", blk) and "token" not in blk.lower())

print(f"\n== {OK} đạt, {FAIL} lỗi ==")
sys.exit(1 if FAIL else 0)
