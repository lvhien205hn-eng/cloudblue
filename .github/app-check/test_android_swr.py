# -*- coding: utf-8 -*-
"""Kiểm tĩnh tính năng dải vuốt chuyển máy trên app Android (ControlActivity.java + MacroTool.java).
   Chạy:  python test_android_swr.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
JAVA_DIR = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
CTRL_PATH = os.path.join(JAVA_DIR, "ControlActivity.java")
MACRO_PATH = os.path.join(JAVA_DIR, "MacroTool.java")

OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:400])

ctrl = open(CTRL_PATH, encoding="utf-8").read()
macro = open(MACRO_PATH, encoding="utf-8").read()

def extract_method(src, sig):
    i = src.find(sig)
    if i < 0: return ""
    j = src.find("{", i)
    if j < 0: return ""
    depth = 0
    for k in range(j, len(src)):
        ch = src[k]
        if ch == "{": depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    return ""

print("1. MacroTool.java — localBusy() và giữ nguyên stopAll")
lb = extract_method(macro, "String localBusy()")
ck("MacroTool có hàm String localBusy()", bool(lb))
ck("localBusy kiểm tra rec / play / img (!srvPlay) / pick",
   '"rec".equals(mode)' in lb and '"play".equals(mode)' in lb and '"img".equals(mode)' in lb and "!srvPlay" in lb and '"pick".equals(mode)' in lb, lb)
sa = extract_method(macro, "void stopAll(boolean silent)")
ck("stopAll giữ nguyên điều kiện if (srvPlay && !silent) (im lặng không gửi stop)", "if (srvPlay && !silent)" in sa)

print("2. ControlActivity.java — dải vuốt, exclusion rects (API 29+), bố cục")
for imp in ("android.graphics.Rect", "android.graphics.Canvas", "android.graphics.Paint",
            "java.util.ArrayList", "java.util.Collections", "java.util.List"):
    ck(f"có import {imp}", f"import {imp};" in ctrl)
ck("có setSystemGestureExclusionRects bọc trong Build.VERSION.SDK_INT >= 29 (tối đa 200dp)",
   "setSystemGestureExclusionRects" in ctrl and "Build.VERSION.SDK_INT >= 29" in ctrl and "Ui.dp(200)" in ctrl)
excl_idx = ctrl.find("setSystemGestureExclusionRects")
guard_idx = ctrl.rfind("Build.VERSION.SDK_INT >= 29", 0, excl_idx)
ck("Build.VERSION.SDK_INT >= 29 đứng ngay trước setSystemGestureExclusionRects", guard_idx >= 0 and excl_idx - guard_idx < 350)
ck("dải swr rộng 30dp ở mép trái (Gravity.START), chỉnh leftMargin của screen",
   "SWR_W_DP = 30" in ctrl and "Gravity.START" in ctrl and "lp.leftMargin" in ctrl and "screen.requestLayout()" in ctrl)
ck("14/12h: hiện dải cho cả Cloud Phone và máy thật (chỉ ẩn khi dưới 2 máy hoặc pref swr_on = false)",
   "swrOn && swrList.size() >= 2" in ctrl and "swrOn && !real" not in ctrl and 'pref.getBoolean("swr_on", true)' in ctrl and 'putBoolean("swr_on"' in ctrl)

print("3. ControlActivity.java — cử chỉ, ngưỡng, khoá 700ms, nhãn 1,6s")
ck("ngưỡng vuốt 56dp · vuốt nhanh 24dp + vận tốc 0,5dp/ms · lực cản 40%",
   "SWR_DIST_DP = 56f" in ctrl and "SWR_FAST_DP = 24f" in ctrl and "SWR_VEL_DP_MS = 0.5f" in ctrl and "0.4f" in ctrl)
ck("khoá chống bấm liên tục 700ms · nhãn 1,6s (1600ms) · làm mới 60s",
   "SWR_LOCK_MS = 700L" in ctrl and "1600L" in ctrl and "60000L" in ctrl)
swr_touch = extract_method(ctrl, "private final class SwrTouch")
ck("SwrTouch OnTouchListener luôn return true (không trả false lọt chạm)",
   bool(swr_touch) and "return false" not in swr_touch and "return true;" in swr_touch)

print("4. ControlActivity.java — đường chuyển máy goPhone / doGoPhone")
go_fn = extract_method(ctrl, "private boolean goPhone(")
do_go_fn = extract_method(ctrl, "private void doGoPhone(")
sw_step = extract_method(ctrl, "private boolean swrStep(")
sw_pick = extract_method(ctrl, "private void switchPhone()")
stop_st = extract_method(ctrl, "private void stopStream()")
ck("có goPhone và doGoPhone tách riêng", bool(go_fn) and bool(do_go_fn))
ck("goPhone kiểm tra macro.localBusy() trước khi chuyển", "macro.localBusy()" in go_fn)
ck("doGoPhone cập nhật Intent extra id mới (putExtra) + tên mới",
   'getIntent().putExtra(pc ? "pc" : "id", nid).putExtra("name", name)' in do_go_fn)
ck("doGoPhone có hiệu ứng trượt screen theo trục Y + đặt lại translationY = 0f",
   "screen.animate().translationY(" in do_go_fn and "screen.setTranslationY(0f)" in do_go_fn)
ck("stopStream gọi macro.stopAll(true) (im lặng)", "macro.stopAll(true)" in stop_st)
switch_code = go_fn + "\n" + do_go_fn + "\n" + sw_step + "\n" + sw_pick
ck('TUYỆT ĐỐI không gửi "stop" trong toàn bộ đường chuyển máy', '"stop"' not in switch_code)

print("5. Nhãn tên máy kế tiếp (3.21b) — VLabel, swrSync, xoay -90°, SwrTouch")
swr_sync = extract_method(ctrl, "private void swrSync()")
ck("ControlActivity có lớp tĩnh class VLabel extends View", "class VLabel extends View" in ctrl)
ck("có import android.text.TextPaint và android.text.TextUtils",
   "import android.text.TextPaint;" in ctrl and "import android.text.TextUtils;" in ctrl)
ck("VLabel dùng canvas.rotate(-90 và TextUtils.ellipsize",
   ("canvas.rotate(-90" in ctrl or "rotate(-90f" in ctrl) and "TextUtils.ellipsize(" in ctrl)
ck("swrSync có swrNx.setText( để cập nhật/xoá tên máy kế tiếp", "swrNx.setText(" in swr_sync, swr_sync)
ck("SwrTouch bật/tắt sáng nhãn swrNx.setHot(true/false)",
   "swrNx.setHot(true)" in swr_touch and "swrNx.setHot(false)" in swr_touch)

print("5b. Nút / chữ nổi không đè lên dải vuốt (3.21c — thấy trên MuMu: vòng ms nằm đè dải khi màn ngang)")
ck("có swrLeft() + swrClampX(View, float)", "private int swrLeft()" in ctrl and "private float swrClampX(View v, float x)" in ctrl)
ck("restorePos / restoreBall đặt X qua swrClampX",
   "v.setX(swrClampX(v, W *" in extract_method(ctrl, "private void restorePos(") and "ball.setX(swrClampX(ball," in extract_method(ctrl, "private void restoreBall()"))
ck("FreeDrag và BallDrag kéo X qua swrClampX (2 chỗ), không còn kẹp mép 0 kiểu cũ",
   ctrl.count("v.setX(swrClampX(v, ox + dx));") == 2 and "v.setX(Math.max(0, Math.min(Math.max(0, stage.getWidth() - v.getWidth()), ox + dx)));" not in ctrl)
ck("swrSync đổi lề dải → h.post(this::restoreFloats)", "h.post(this::restoreFloats);" in swr_sync)
ck("restoreFloats đặt lại đủ ball / kbfab / stats / netchip",
   all(x in extract_method(ctrl, "private void restoreFloats()") for x in ("restoreBall()", '"kbfab"', '"stats"', '"netchip"')))

print("6. Danh sách máy (ĐT + VPS) và cân bằng ngoặc cơ bản")
swr_ref = extract_method(ctrl, "private void swrRefresh(")
ck("ĐT (cả Cloud Phone và máy thật) dùng Api.phones() lọc active + !MainActivity.locked(p); PC dùng pc_my_vps",
   "Api.phones()" in swr_ref and "MainActivity.locked(p)" in swr_ref and '"pc_my_vps"' in swr_ref and "if (real)" not in swr_ref)
ck("máy thật mở nút Thu nhỏ tab (winTop / winMini) + Menu tab cửa sổ (winmenu) như Cloud Phone",
   "winTop.setVisibility(View.VISIBLE)" in ctrl and "winMini.setVisibility(View.VISIBLE)" in ctrl and 'if (pc && "winmenu".equals(k)) return false;' in ctrl)
def brace_balance(src):
    # bỏ chuỗi / comment đúng thứ tự một lượt để kiểm cân bằng { }
    tok = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', re.S)
    s = tok.sub("", src)
    return s.count("{") - s.count("}")
ck("ControlActivity.java cân bằng ngoặc nhọn { }", brace_balance(ctrl) == 0, brace_balance(ctrl))
ck("MacroTool.java cân bằng ngoặc nhọn { }", brace_balance(macro) == 0, brace_balance(macro))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
