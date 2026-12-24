# -*- coding: utf-8 -*-
"""24/12 · #38 · app Android: ô mật khẩu bị setSingleLine(true) làm hiện chữ trần → che lại + nút 👁 hiện / ẩn.
   Kiểm tĩnh mã nguồn + kiểm lại bitmask kiểu nhập Android.  Chạy:  python .github/app-check/test_android_pass.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
J = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
rd = lambda f: open(os.path.join(J, f), encoding="utf-8").read().replace("\r\n", "\n")

UI = rd("Ui.java")
LOGIN = rd("LoginActivity.java")
MA = rd("MainActivity.java")

PASS = 0
FAIL = 0


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(detail)[:300])


def body(src, sig):
    i = src.find(sig)
    if i < 0:
        return ""
    j = src.find("{", i)
    if j < 0:
        return ""
    d = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            d += 1
        elif src[k] == "}":
            d -= 1
            if d == 0:
                return src[j:k + 1]
    return ""


print("1. Ui.java — input() che mật khẩu sau setSingleLine() + đặt lại phông")
inp = body(UI, "public static EditText input(")
sl_pos = inp.find("setSingleLine(")
after_sl = inp[sl_pos:] if sl_pos >= 0 else ""
ck("Ui.input có setSingleLine(", sl_pos >= 0, inp)
ck("Ui.input gọi isPassword(type) và PasswordTransformationMethod.getInstance() SAU setSingleLine(",
   "isPassword(type)" in after_sl and "PasswordTransformationMethod.getInstance()" in after_sl, after_sl)
ck("Ui.input gọi setTypeface(font(W400)) SAU setSingleLine(",
   "setTypeface(font(W400))" in after_sl, after_sl)

print("2. Ui.java — isPassword() và kiểm bitmask hằng Android thật")
isp = body(UI, "public static boolean isPassword(")
ck("isPassword có đủ TYPE_MASK_CLASS, TYPE_MASK_VARIATION, PASSWORD, WEB_PASSWORD, NUMBER_PASSWORD",
   all(x in isp for x in (
       "TYPE_MASK_CLASS",
       "TYPE_MASK_VARIATION",
       "TYPE_TEXT_VARIATION_PASSWORD",
       "TYPE_TEXT_VARIATION_WEB_PASSWORD",
       "TYPE_NUMBER_VARIATION_PASSWORD",
   )), isp)
ck("isPassword KHÔNG chứa VISIBLE_PASSWORD", "VISIBLE_PASSWORD" not in isp, isp)

TYPE_CLASS_TEXT = 0x1
TYPE_CLASS_NUMBER = 0x2
TYPE_MASK_CLASS = 0xF
TYPE_MASK_VARIATION = 0xFF0
TEXT_PASSWORD = 0x80
TEXT_VISIBLE_PASSWORD = 0x90
TEXT_WEB_PASSWORD = 0xE0
TEXT_EMAIL_ADDRESS = 0x20
NUMBER_PASSWORD = 0x10
TEXT_FLAG_MULTI_LINE = 0x20000


def is_password(t):
    cls = t & TYPE_MASK_CLASS
    v = t & TYPE_MASK_VARIATION
    return (cls == TYPE_CLASS_TEXT and v in (TEXT_PASSWORD, TEXT_WEB_PASSWORD)) or (
        cls == TYPE_CLASS_NUMBER and v == NUMBER_PASSWORD
    )


cases = [
    ("TEXT | PASSWORD → True", TYPE_CLASS_TEXT | TEXT_PASSWORD, True),
    ("TEXT | WEB_PASSWORD → True", TYPE_CLASS_TEXT | TEXT_WEB_PASSWORD, True),
    ("NUMBER | NUMBER_PASSWORD → True", TYPE_CLASS_NUMBER | NUMBER_PASSWORD, True),
    ("TEXT | VISIBLE_PASSWORD → False", TYPE_CLASS_TEXT | TEXT_VISIBLE_PASSWORD, False),
    ("TEXT | EMAIL_ADDRESS → False", TYPE_CLASS_TEXT | TEXT_EMAIL_ADDRESS, False),
    ("TEXT → False", TYPE_CLASS_TEXT, False),
    ("TEXT | MULTI_LINE → False", TYPE_CLASS_TEXT | TEXT_FLAG_MULTI_LINE, False),
]
for label, val, want in cases:
    got = is_password(val)
    ck(f"bitmask {label}", got is want, f"got={got} want={want} val=0x{val:x}")

print("3. Ui.java — passField() bọc ô mật khẩu + nút 👁 hiện / ẩn")
pf = body(UI, "public static FrameLayout passField(")
ck("passField có HideReturnsTransformationMethod và PasswordTransformationMethod",
   "HideReturnsTransformationMethod" in pf and "PasswordTransformationMethod" in pf, pf)
ck("passField có setContentDescription, setSelection và vùng chạm dp(48)",
   "setContentDescription" in pf and "setSelection" in pf and "dp(48)" in pf, pf)

print("4. LoginActivity.java — bọc pass / pass2 bằng Ui.passField, giữ nguyên user")
ck("LoginActivity gọi Ui.passField(this, pass) và Ui.passField(this, pass2)",
   "Ui.passField(this, pass)" in LOGIN and "Ui.passField(this, pass2)" in LOGIN)
ck("LoginActivity KHÔNG còn pass.setVisibility( hay pass2.setVisibility(",
   "pass.setVisibility(" not in LOGIN and "pass2.setVisibility(" not in LOGIN)
ck("LoginActivity ô user vẫn dùng TYPE_TEXT_VARIATION_VISIBLE_PASSWORD",
   re.search(r"user\s*=\s*Ui\.input\([^\n]*TYPE_TEXT_VARIATION_VISIBLE_PASSWORD", LOGIN) is not None)

print("5. MainActivity.java — hộp đổi mật khẩu bọc eCur, eN1, eN2 bằng Ui.passField")
ck("MainActivity gọi Ui.passField(this, eCur), eN1, eN2",
   "Ui.passField(this, eCur)" in MA and "Ui.passField(this, eN1)" in MA and "Ui.passField(this, eN2)" in MA)
ck("MainActivity KHÔNG còn box.addView(eCur,", "box.addView(eCur," not in MA)

print(f"\n{PASS} đạt / {FAIL} trượt")
sys.exit(0 if FAIL == 0 else 1)
