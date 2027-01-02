# -*- coding: utf-8 -*-
"""17/12f · #248 — Bàn phím Termux (Cloud Phone):
  1. bluestream.ime_parse:
     - inputType=0x0 (TYPE_NULL, Termux) + mServedInputConnection còn sống + mInputShown=true -> (True, 0).
     - Cùng mẫu nhưng mInputShown=false -> (False, 0).
     - Kết nối null hoặc finished=true -> (False, 0).
     - Các ca cũ (EditText, WebView, mInputShown=false, null) vẫn đúng.
  2. Kiểm tĩnh:
     - bluestream.py cb-gen >= 2026121724.
     - sua-tat-ca.py VER == '17/12f' + cb-gen >= 2026121724 + dòng nhật ký #248.
     - ControlActivity.java: kbManual + kbToggleManual + phoneIme/kbPoll không tự cụp khi kbManual + sinkType(0) dùng VISIBLE_PASSWORD | NO_SUGGESTIONS + onApplyWindowInsetsListener + onPause.
     - play.html: VER == 'web-3.74' + chú thích #248 + IME.manual + imeApplyType(0).
Chạy: python .github/win-check/test_1712kb248.py"""
import importlib.util
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:600])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def load_mod(mod_name, *rel):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    _o = sys.stdout
    sys.stdout = io.StringIO()
    try:
        sp.loader.exec_module(m)
    finally:
        sys.stdout = _o
    return m


bs = load_mod("bluestream_1712kb248", "windows", "bluestream.py")
sua = load_mod("sua_1712kb248", "windows", "sua-tat-ca.py")
BSS = rd("windows", "bluestream.py")
SUA = rd("windows", "sua-tat-ca.py")
JAVA = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "ControlActivity.java")
PLAY = rd("blueroblox-site", "play.html")

print("1. bluestream.ime_parse — Termux TYPE_NULL (inputType=0x0)")

TERMUX_ON = """      mInputShown=true
      mLastImeTargetWindow=android.os.BinderProxy@3c19a21
--
  mCurrentEditorInfo:
    inputType=0x0 imeOptions=0x0 privateImeOptions=null
--
  mServedInputConnection=RemoteInputConnectionImpl{connection=com.termux.view.TerminalView$1@91a2b3c mDeactivateRequested=false mServedView=com.termux.view.TerminalView{54f0a1 V
"""

TERMUX_HIDDEN = TERMUX_ON.replace("mInputShown=true", "mInputShown=false")

TERMUX_NULL_CONN = """      mInputShown=true
      mLastImeTargetWindow=android.os.BinderProxy@3c19a21
--
  mCurrentEditorInfo:
    inputType=0x0 imeOptions=0x0 privateImeOptions=null
--
  mServedInputConnection=null
"""

TERMUX_A12_ON = """  mShowRequested=true mShowExplicitlyRequested=true mShowForced=false mInputShown=true
--
  mCurrentTextBoxAttribute:
    inputType=0x0 imeOptions=0x0 privateImeOptions=null
--
  mServedInputConnectionWrapper=android.view.inputmethod.InputMethodManager$ControlledInputConnectionWrapper@a1b2{connection=com.termux.view.TerminalView$1@d4e5 finished=false mParentInputMethodManager.mActive=true}
"""

TERMUX_A12_FINISHED = TERMUX_A12_ON.replace("finished=false", "finished=true")

A15_EDIT_ON = """      mInputShown=true
--
  mCurrentEditorInfo:
    inputType=0xc0a1 imeOptions=0x12000005 privateImeOptions=null
--
  mServedInputConnection=RemoteInputConnectionImpl{connection=org.chromium.content.browser.input.ThreadedInputConnection@84e7c5c mDeactivateRequested=false}
"""

A12_GAME_HIDDEN = """  mShowRequested=false mInputShown=false
--
  mCurrentTextBoxAttribute:
    inputType=0x1 imeOptions=0x6 privateImeOptions=null
--
  mServedInputConnectionWrapper=android.view.inputmethod.InputMethodManager$ControlledInputConnectionWrapper@1{connection=EditableInputConnection@2 finished=false}
"""

ck("Termux A15: inputType=0x0 + mServedInputConnection sống + mInputShown=true → (True, 0)",
   bs.ime_parse(TERMUX_ON) == (True, 0), bs.ime_parse(TERMUX_ON))
ck("Termux A15: cùng mẫu nhưng mInputShown=false → (False, 0)",
   bs.ime_parse(TERMUX_HIDDEN) == (False, 0), bs.ime_parse(TERMUX_HIDDEN))
ck("Termux A15: mServedInputConnection=null dù mInputShown=true → (False, 0)",
   bs.ime_parse(TERMUX_NULL_CONN) == (False, 0), bs.ime_parse(TERMUX_NULL_CONN))
ck("Termux A12: inputType=0x0 + Wrapper sống + mInputShown=true → (True, 0)",
   bs.ime_parse(TERMUX_A12_ON) == (True, 0), bs.ime_parse(TERMUX_A12_ON))
ck("Termux A12: finished=true dù mInputShown=true → (False, 0)",
   bs.ime_parse(TERMUX_A12_FINISHED) == (False, 0), bs.ime_parse(TERMUX_A12_FINISHED))
ck("Ca cũ: WebView inputType=0xc0a1 + sống + shown → (True, 0xc0a1)",
   bs.ime_parse(A15_EDIT_ON) == (True, 0xc0a1), bs.ime_parse(A15_EDIT_ON))
ck("Ca cũ: Game giữ ô ẩn mInputShown=false → (False, 1)",
   bs.ime_parse(A12_GAME_HIDDEN) == (False, 1), bs.ime_parse(A12_GAME_HIDDEN))

print("2. Phiên bản & kiểm tĩnh (#248)")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("bluestream.py cb-gen >= 2026121724", gen(BSS) >= 2026121724, gen(BSS))
ck("sua-tat-ca.py VER == '17/12f' + cb-gen >= 2026121724 + dòng nhật ký #248",
   sua.VER in ("17/12f", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026121724
   and "17/12f — ⌨ #248 Termux / ô TYPE_NULL tự hiện bàn phím + giữ bàn phím khách tự mở" in SUA,
   (sua.VER, gen(SUA)))

ck("ControlActivity.java có cờ kbManual + kbToggleManual cho kbFab/tools/vtxNav",
   "kbManual = false" in JAVA and "private void kbToggleManual()" in JAVA
   and "kbFab.setOnClickListener(v -> kbToggleManual())" in JAVA
   and "(Runnable) this::kbToggleManual" in JAVA)
ck("ControlActivity.java: phoneIme & kbPoll giữ bàn phím khi kbManual=true",
   "if (kbOpen && !kbManual) kbShow(false);" in JAVA
   and "if (kbOpen && !kbManual && ++kbOff >= 2) kbShow(false);" in JAVA)
ck("ControlActivity.java: setOnApplyWindowInsetsListener & onPause reset kbManual",
   "if (imeUp && !up) kbManual = false;" in JAVA
   and re.search(r"protected void onPause\(\)\s*\{[\s\S]{0,180}kbManual = false;", JAVA) is not None)
ck("ControlActivity.java: sinkType(0) dùng TYPE_TEXT_VARIATION_VISIBLE_PASSWORD | NO_SUGGESTIONS",
   "if (it == 0) t = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;" in JAVA)
ck("ControlActivity.java: giữ nguyên máy thật (if (real) return) và pcIme",
   "if (real) return;" in JAVA
   and re.search(r"private final Runnable pcImeOff = \(\) -> \{ if \(pc && !remoteIme && kbOpen(?: && !kbManual)? && pref\.getBoolean\(\"pc_autokb\", false\)\) kbShow\(false\); \};", JAVA) is not None)

ck("play.html: VER web-3.74 + chú thích #248 ở đầu chuỗi chú thích",
   bool(re.search(r'const VER = "web-3\.(7[4-9]|[89]\d|\d{3,})";', PLAY)) and "web-3.74 · 17/12f · #248" in PLAY)
ck("play.html: IME.manual + imeMsg không cụp bàn phím mở tay + imeApplyType(0)",
   "manual: false" in PLAY and "if (IME.manual) return;" in PLAY
   and "function imeApplyType(it)" in PLAY and 'kb.setAttribute("autocorrect", "off")' in PLAY)

print(f"\nTổng kết 17/12f (#248): {OK}/{OK + FAIL} đạt" + ("" if not FAIL else f" ({FAIL} lỗi)"))
sys.exit(1 if FAIL else 0)
