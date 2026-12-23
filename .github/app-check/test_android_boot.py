# -*- coding: utf-8 -*-
"""23/12 · app Android: mở app thấy ngay nội dung thật (Boot cache mã hoá phong bì + Api.loadMain song song + prefetch).
   Kiểm tĩnh mã nguồn.  Chạy:  python .github/app-check/test_android_boot.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
J = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
rd = lambda f: open(os.path.join(J, f), encoding="utf-8").read().replace("\r\n", "\n")

BOOT = rd("Boot.java")
API = rd("Api.java")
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


print("1. Boot.java — mã hoá phong bì AES-GCM + kiểm hợp lệ + xoá sạch")
ck("Boot là final class package-private", "final class Boot" in BOOT and "public final class Boot" not in BOOT)
ck("dùng AES/GCM/NoPadding + SecureRandom + iv 12 byte + tag 128 bit",
   '"AES/GCM/NoPadding"' in BOOT and "SecureRandom" in BOOT and "new byte[12]" in BOOT and "GCMParameterSpec(128" in BOOT)
ck("AAD chứa uid (updateAAD + cb-boot-1| + uid)",
   "updateAAD(" in BOOT and '"cb-boot-1|" + uid' in BOOT)
ck("kiểm v == 1, uid khớp, app == Api.version, hạn 7 ngày và từ chối tương lai",
   'o.optInt("v"' in BOOT and 'o.optString("uid"' in BOOT and 'o.optString("app"' in BOOT
   and "7L * 24" in BOOT and "at > now" in BOOT and "now - at >" in BOOT)
ck("Api.seal trả rỗng → không ghi gì (không bao giờ ghi chữ trần)",
   "Api.seal(" in BOOT and re.search(r"if\s*\([^)]*sealedKey[^)]*isEmpty\(\)\)\s*return;", BOOT) is not None)
ck("ghi qua boot.tmp rồi renameTo thành boot.bin",
   '"boot.tmp"' in BOOT and '"boot.bin"' in BOOT and ".renameTo(" in BOOT)
wd = body(BOOT, "private static void writeDisk(")
ck("writeDisk kiểm uid.equals(Api.uid) cả trước và sau khi ghi",
   wd.count("uid.equals(Api.uid)") >= 2, wd)
cl = body(BOOT, "static void clear(")
ck("clear xoá mem + xoá tệp ngay + xếp xoá trên luồng nền",
   "mem = null" in cl and "deleteFiles(" in cl and "IO.execute(" in cl, cl)

print("2. Api.java — bể FAST, tách phones, loadMain song song, prefetch, logout, seal/open")
ck("giữ nguyên POOL = Executors.newFixedThreadPool(4)",
   "private static final ExecutorService POOL = Executors.newFixedThreadPool(4);" in API)
ck("giữ nguyên public static synchronized String token()",
   "public static synchronized String token()" in API)
ck("có bể FAST riêng (BRS-fast) và bgFast chạy trên FAST",
   '"BRS-fast"' in API and "FAST.execute(" in body(API, "public static <T> void bgFast("))
sl = body(API, "static String seal(")
op = body(API, "static String open(")
ck("seal / open bọc encTok / decTok và kiểm ENC_PREFIX",
   "encTok(" in sl and "ENC_PREFIX" in sl and "decTok(" in op and "ENC_PREFIX" in op)

lo = body(API, "public static void logout()")
ck("logout() đặt pre = null (trong PRE_LOCK) và gọi Boot.clear",
   "PRE_LOCK" in lo and "pre = null;" in lo and "Boot.clear(" in lo, lo)

ph = body(API, "public static JSONArray phones()")
ck("phones() vẫn = phonesOwn + phonesShared",
   "phonesOwn()" in ph and "phonesShared()" in ph and "static JSONArray phonesOwn()" in API and "static JSONArray phonesShared()" in API, ph)

lm = body(API, "public static Object[] loadMain()")
ck("loadMain() gọi token() TRƯỚC các FAST.submit",
   "token();" in lm and "FAST.submit(" in lm and lm.index("token();") < lm.index("FAST.submit("), lm)
ck("loadMain() nộp đủ 6 việc lá (siteOnce, profile, pricing, status, phonesOwn, phonesShared)",
   all(x in lm for x in ("siteOnce()", "Api::profile", "Api::pricing", "Api::status", "Api::phonesOwn", "Api::phonesShared")), lm)
ck("loadMain() chờ theo thứ tự bằng await() và ghi log CloudBlueBoot",
   "await(" in lm and '"CloudBlueBoot"' in lm, lm)

pf = body(API, "public static void prefetch()")
tp = body(API, "static Object[] takePrefetch()")
ck("prefetch / takePrefetch dùng PRE_LOCK, không synchronized trên Api.class",
   "synchronized (PRE_LOCK)" in pf and "synchronized (PRE_LOCK)" in tp
   and "synchronized void prefetch" not in API and "synchronized Object[] takePrefetch" not in API)
ck("prefetch / takePrefetch có hạn 8000 ms, dùng 1 lần (pre = null), await ngoài khoá",
   "8000" in pf and "8000" in tp and "pre = null;" in tp
   and tp.rfind("await(") > tp.find("synchronized (PRE_LOCK)"), tp)

ss = body(API, "static void siteSeed(")
ck("siteSeed không đặt siteOk và không đụng minAndroid",
   "siteOk" in ss and "siteOk =" not in ss and "minAndroid" not in ss, ss)

print("3. LoginActivity.java — gọi Api.prefetch() đúng chỗ")
lon = body(LOGIN, "protected void onCreate(")
lsub = body(LOGIN, "private void submit()")
ck("LoginActivity.onCreate gọi Api.prefetch() khi Api.loggedIn()",
   re.search(r"if\s*\(Api\.loggedIn\(\)\)\s*\{\s*Api\.prefetch\(\);\s*openMain\(\);\s*return;\s*\}", lon) is not None, lon[:300])
ck("LoginActivity.submit() gọi Api.prefetch() sau Api.login và sau Api.signup khi loggedIn",
   "Api.login(e, p); Api.prefetch();" in lsub and "Api.signup(" in lsub and "if (Api.loggedIn()) Api.prefetch();" in lsub, lsub)

print("4. MainActivity.java — bootRestore, bootSave, refresh nhanh, chống gọi đúp onResume")
mon = body(MA, "protected void onCreate(")
ck("bootRestore() nằm TRƯỚC show(getIntent() trong onCreate",
   "bootRestore();" in mon and "show(getIntent()" in mon and mon.index("bootRestore();") < mon.index("show(getIntent()"))

br = body(MA, "private void bootRestore()")
ck("bootRestore() gỡ maint / maint_msg và gọi Api.siteSeed",
   'remove("maint")' in br and 'remove("maint_msg")' in br and "Api.siteSeed(" in br, br)
ck("bootRestore() KHÔNG đặt loaded = true, KHÔNG đụng At = / .at =, KHÔNG gán lastProfile",
   "loaded = true" not in br and "At =" not in br and ".at =" not in br and "lastProfile" not in br, br)
ck("bootRestore() KHÔNG gọi ExpiryAlarm / adminMfaCheck / pendingGo / vpsAuto",
   all(x not in br for x in ("ExpiryAlarm", "adminMfaCheck", "pendingGo", "vpsAuto")), br)

rf = body(MA, "void refresh()")
ck("refresh() dùng bgFast + takePrefetch + loadMain, không còn chuỗi nối đuôi cũ",
   "bgFast(" in rf and "Api.takePrefetch()" in rf and "Api.loadMain()" in rf
   and "Api.siteOnce()" not in rf and "Api.profile()" not in rf and "Api.phones()" not in rf, rf[:500])
ck("refresh() lưu bootSave() lần đầu khi thành công",
   "bootSaved" in rf and "bootSave();" in rf)

mres = body(MA, "@Override protected void onResume()")
mpau = body(MA, "@Override protected void onPause()")
ck("onResume có ngưỡng 1500 ms chống gọi đúp refresh()",
   "SystemClock.elapsedRealtime() - refreshAt > 1500" in mres, mres)
ck("onPause gọi bootSave() khi loaded",
   "if (loaded) bootSave();" in mpau, mpau)

bs = body(MA, "private void bootSave()")
ck("bootSave() kiểm loaded && Api.loggedIn() và gọi Boot.write",
   "loaded" in bs and "Api.loggedIn()" in bs and "Boot.write(" in bs, bs)

print(f"\n{PASS} đạt / {FAIL} trượt")
sys.exit(0 if FAIL == 0 else 1)
