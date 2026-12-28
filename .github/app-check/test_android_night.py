# -*- coding: utf-8 -*-
"""23/12g (#15) · Kiểm tĩnh giao diện Tối « Đêm xanh » trong app Android (Ui.java).
   Chạy:  python .github/app-check/test_android_night.py [thư mục gốc repo]"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
JAVA = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
rd = lambda f: open(os.path.join(JAVA, f), encoding="utf-8").read().replace("\r\n", "\n")

UI = rd("Ui.java")
LOGIN = rd("LoginActivity.java")
MAIN = rd("MainActivity.java")

OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:400])


def block(src, sig):
    i = src.find(sig)
    if i < 0:
        return ""
    j = src.find("{", i)
    if j < 0:
        return ""
    d, k, n = 0, j, len(src)
    while k < n:
        ch = src[k]
        if ch == "/" and src.startswith("//", k):
            k = src.find("\n", k)
            if k < 0:
                break
            continue
        if ch == "/" and src.startswith("/*", k):
            k = src.find("*/", k + 2)
            if k < 0:
                break
            k += 2
            continue
        if ch in "\"'":
            q = ch
            k += 1
            while k < n and src[k] != q:
                k += 2 if src[k] == "\\" else 1
        elif ch == "{":
            d += 1
        elif ch == "}":
            d -= 1
            if d == 0:
                return src[i:k + 1]
        k += 1
    return ""


def braces_balanced(src):
    d, k, n = 0, 0, len(src)
    while k < n:
        ch = src[k]
        if ch == "/" and src.startswith("//", k):
            k = src.find("\n", k)
            if k < 0:
                break
            continue
        if ch == "/" and src.startswith("/*", k):
            k = src.find("*/", k + 2)
            if k < 0:
                break
            k += 2
            continue
        if ch in "\"'":
            q = ch
            k += 1
            while k < n and src[k] != q:
                k += 2 if src[k] == "\\" else 1
        elif ch == "{":
            d += 1
        elif ch == "}":
            d -= 1
            if d < 0:
                return False
        k += 1
    return d == 0


print("1. Ui.bubbles() & bỏ nền bảng bong bóng cũ")
bub = block(UI, "public static Drawable bubbles(Context c)")
ck("có static final class Night extends CachedBg (28/12 #116: CachedBg extends Drawable, vẽ sẵn vào ảnh)", "static final class Night extends CachedBg" in UI and "abstract static class CachedBg extends Drawable" in UI)
ck("bubbles(Context c) trả LIGHT ? new Sky() : new Night()",
   bool(bub) and "LIGHT ? new Sky() : new Night()" in bub, bub)
ck("không còn setTileModeXY và không còn biến bubbles kiểu BitmapDrawable",
   "setTileModeXY" not in UI and "BitmapDrawable bubbles" not in UI and "import android.graphics.drawable.BitmapDrawable;" not in UI)

print("2. Ui.Night — số chuẩn khớp bản vẽ mẫu ve_thu_night.py")
night = block(UI, "static final class Night extends CachedBg")
ck("Night có đủ 3 màu nền #06102A / #0B1C44 / #0A193C",
   all(s in night for s in ("Color.rgb(6, 16, 42)", "Color.rgb(11, 28, 68)", "Color.rgb(10, 25, 60)")), night[:300])
ck("Night dùng LCG hạt giống 2027, hằng 1103515245, 56 sao, KHÔNG Math.random / new Random(",
   "2027" in night and "1103515245" in night and "i < 56" in night
   and "Math.random" not in night and "new Random(" not in night)
ck("Night có 3 màu sao (#FFFFFF, #DFE9FF, #CFE0FF) và vùng 0.78f",
   all(s in night for s in ("Color.rgb(255, 255, 255)", "Color.rgb(223, 233, 255)", "Color.rgb(207, 224, 255)", "0.78f")))
ck("Night có trăng (#E9EEFF, r 13) + quầng RadialGradient (r 46, argb(77, 190, 210, 255))",
   "RadialGradient" in night and "Color.argb(77, 190, 210, 255)" in night and "Color.rgb(233, 238, 255)" in night
   and "46f * u" in night and "13f * u" in night)
ck("Night có 3 đám mây màu #B9C8EE (185, 200, 238) với alpha 40 / 32 / 26",
   all(s in night for s in ("Color.argb(40, 185, 200, 238)", "Color.argb(32, 185, 200, 238)", "Color.argb(26, 185, 200, 238)")))
ck("Night có 3 lớp sóng xanh đêm đúng màu và vị trí",
   all(s in night for s in ("Color.argb(120, 27, 90, 122)", "Color.rgb(19, 74, 102)", "Color.rgb(14, 58, 82)",
                            "h - u * 150", "h - u * 118", "h - u * 82")))
cbg = block(UI, "abstract static class CachedBg extends Drawable")
ck("nền trả PixelFormat.OPAQUE (lớp CachedBg dùng chung)", "PixelFormat.OPAQUE" in cbg)
ck("28/12 #116: CachedBg vẽ 1 lần vào Bitmap (theo cỡ + kiểu), mỗi khung chỉ drawBitmap · thiếu bộ nhớ → vẽ thẳng",
   "Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)" in cbg and "cv.drawBitmap(m, b.left, b.top, null)" in cbg and "else paint(cv, b)" in cbg
   and "OutOfMemoryError" in cbg and "bk == d.getClass()" in cbg and "recycle()" not in cbg, cbg[:400])

print("3. Giữ nguyên Sky (Sáng) · chỗ gọi · cú pháp cân ngoặc")
sky = block(UI, "static final class Sky extends CachedBg")
ck("Sky giữ nguyên 3 màu nền trời và 3 màu sóng biển cũ",
   all(s in sky for s in ("Color.rgb(191, 228, 255)", "Color.rgb(216, 238, 255)", "Color.rgb(230, 244, 255)",
                          "Color.argb(140, 143, 216, 223)", "Color.rgb(159, 223, 230)", "Color.rgb(105, 191, 204)")))
ck("LoginActivity và MainActivity vẫn gọi Ui.bubbles(this)",
   "Ui.bubbles(this)" in LOGIN and "Ui.bubbles(this)" in MAIN)
ck("Ngoặc nhọn {} của Ui.java cân bằng", braces_balanced(UI))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
