# -*- coding: utf-8 -*-
"""13/12a · #131 — Bảo mật tài khoản trên app Android: đổi mật khẩu, xem / đăng xuất thiết bị,
   tự văng khi phiên mất (trừ admin), đăng xuất báo máy chủ (scope=local), admin nhập mã 2 bước (MFA).
   Kiểm tĩnh. Chạy:  python .github/app-check/test_android_sec.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
J = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
rd = lambda *p: open(os.path.join(*p), encoding="utf-8").read().replace("\r\n", "\n")
API = rd(J, "Api.java")
UI = rd(J, "Ui.java")
MA = rd(J, "MainActivity.java")
CA = rd(J, "ControlActivity.java")
OK = [0, 0]


def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])


def body(src, sig):
    i = src.index(sig); j = src.index("{", i); d = 0
    for k in range(j, len(src)):
        d += src[k] == "{"; d -= src[k] == "}"
        if d == 0: return src[j:k + 1]
    return ""


print("1. Api.java — đủ hàm bảo mật + chuỗi API")
for fn in ("public static int sessionOk()", "public static void changePassword(", "public static void logoutOthers()",
           "public static String accessNow()", "public static void logoutServer(", "public static JSONArray sessions()",
           "public static boolean revokeSession(", "public static boolean isAdminNow()",
           "public static String mfaFactor()", "public static void mfaVerify("):
    ck(f"Api có {fn}", fn in API)

so = body(API, "public static int sessionOk()")
ck('sessionOk gọi rpc("my_session_ok", ...) + nghỉ 30 phút (secOffUntil) khi 404/thiếu hàm',
   'rpc("my_session_ok"' in so and "secOffUntil" in so and "SESSION_EXPIRED" in so, so)

cp = body(API, "public static void changePassword(")
ck("changePassword: xác minh grant_type=password → huỷ phiên tạm logout?scope=local → PUT /auth/v1/user → logout?scope=others → pw_changed",
   all(x in cp for x in ("/auth/v1/token?grant_type=password", "/auth/v1/logout?scope=local", 'http("PUT", SB + "/auth/v1/user"',
                         "/auth/v1/logout?scope=others", 'rpc("pw_changed"')), cp)

lo = body(API, "public static void logoutOthers()")
ck("logoutOthers gọi POST /auth/v1/logout?scope=others", "/auth/v1/logout?scope=others" in lo, lo)

ls = body(API, "public static void logoutServer(")
ck("logoutServer gọi POST /auth/v1/logout?scope=local với timeout 4000 ms",
   "/auth/v1/logout?scope=local" in ls and "4000" in ls, ls)

mv = body(API, "public static void mfaVerify(")
ck("mfaVerify gọi /factors/ + /challenge + /verify và lưu saveSession",
   all(x in mv for x in ("/auth/v1/factors/", "/challenge", "/verify", "saveSession(")), mv)

print("2. Api.java — bảng mã lỗi mới")
for code in ("WRONG_PASSWORD", "PW_TOO_MANY", "SAME_PASSWORD", "WEAK_PASSWORD", "REAUTH_NEEDED",
             "NO_EMAIL", "ADMIN_PROTECTED", "THIS_DEVICE", "MFA_BAD_CODE", "SIGNED_OUT_ELSEWHERE"):
    ck(f"bảng mã lỗi có {code}", f'"{code}"' in API)

print("3. MainActivity.java — secCard, bảo vệ admin, tự văng, đăng xuất, MFA")
ra = body(MA, "void renderAccount()")
ck("renderAccount đặt secCard() ngay trước lookCard()",
   "body.addView(secCard(), Ui.fill());" in ra and ra.index("secCard()") < ra.index("lookCard()"))
ck("nút Đăng xuất gọi Api.logoutServer(tok) trên luồng nền", "Api.accessNow()" in ra and "Api.logoutServer(tok)" in ra)

sc = body(MA, "LinearLayout secCard()")
adm_end = sc.index("return sc;")
adm_blk, usr_blk = sc[:adm_end], sc[adm_end:]
ck("secCard: nhánh admin có 🛡 bảo vệ + showSessions(true), KHÔNG có nút đổi mật khẩu hay đăng xuất khác",
   "isAdmin()" in adm_blk and "🛡" in adm_blk and "showSessions(true)" in adm_blk
   and "changePwDialog" not in adm_blk and "logoutOthers" not in adm_blk, adm_blk)
ck("secCard: nhánh khách có changePwDialog, showSessions(false), logoutOthers",
   all(x in usr_blk for x in ("changePwDialog()", "showSessions(false)", "Api.logoutOthers()")), usr_blk)

sg = body(MA, "void secGuard(")
ck("secGuard bỏ qua admin bằng isAdmin() và gọi Api.sessionOk()",
   "isAdmin()" in sg and "Api.sessionOk()" in sg and "StreamPool.closeAll()" in sg and "Api.logout()" in sg, sg)

res = body(MA, "@Override protected void onResume()")
pau = body(MA, "@Override protected void onPause()")
ck("onResume lên lịch secTick (60000 ms), onPause gỡ h.removeCallbacks(secTick)",
   "h.removeCallbacks(secTick)" in res and "h.postDelayed(secTick, 60000)" in res and "h.removeCallbacks(secTick)" in pau)

ck("refresh() gọi adminMfaCheck(false)", "adminMfaCheck(false);" in body(MA, "void refresh()"))
ck("askMfa gọi Api.mfaVerify", "Api.mfaVerify(" in body(MA, "void askMfa()"))

print("4. ControlActivity.java & Ui.java")
ss = body(CA, "private void streamStopped(")
ck('ControlActivity: AUTH có "đổi mật khẩu" / "đăng xuất khỏi mọi thiết bị" → đóng luồng, logout, toLogin (trước showVeil)',
   "đổi mật khẩu" in ss and "đăng xuất khỏi mọi thiết bị" in ss
   and ss.index("đổi mật khẩu") < ss.index('if ("AUTH".equals(code)) {'), ss)

ck("Ui.uaLabel xử lý BlueRobloxApp/ và BlueRobloxPC/",
   "public static String uaLabel(" in UI and "BlueRobloxApp/" in UI and "BlueRobloxPC/" in UI)

print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
