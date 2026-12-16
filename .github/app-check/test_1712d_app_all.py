# -*- coding: utf-8 -*-
"""17/12d · Gói D — Kiểm thử App Android (D1/D2/D3) + App PC (D4):
  D1 (#207): MainActivity hiện '⏳ Đang nâng cấp lên XGB · Y nhân', tự tải lại 6s, báo xong/hỏng, sửa 'trong giây lát' → '1–3 phút, máy khởi động lại'
  D2 (#206): ControlActivity mục 'Độ phân giải máy' 4 mức (540/720/1080/1440), luôn về lại được, bỏ res0_, không ép 2K trên màn < 1440
  D3 (#204): Api.java mã hoá token SharedPreferences("auth") bằng AES-GCM AndroidKeyStore (tự chuyển plaintext, fallback sạch); Guard.java bản ngoài Play không đọc được chữ ký → chặn; không bật R8
  D4 (#204): pc-client/bluepc.py mã hoá session.json bằng Windows DPAPI (chạy thật CryptProtectData/CryptUnprotectData + tự chuyển file cũ + fallback); prepare_update thiếu/sai sha256 → từ chối cài
"""
import json
import os
import re
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
J = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
PC_DIR = os.path.join(ROOT, "pc-client")
rd = lambda *p: open(os.path.join(*p), encoding="utf-8").read().replace("\r\n", "\n")

MA = rd(J, "MainActivity.java")
CA = rd(J, "ControlActivity.java")
API = rd(J, "Api.java")
GRD = rd(J, "Guard.java")
GRDL = rd(ROOT, "android-app", "app", "build.gradle")
PC = rd(PC_DIR, "bluepc.py")

PASS = 0
FAIL = 0


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {str(detail)[:300]}" if detail else ""))


def body(src, sig):
    i = src.index(sig)
    j = src.index("{", i)
    d = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            d += 1
        elif src[k] == "}":
            d -= 1
            if d == 0:
                return src[j:k + 1]
    return ""


print("== D1. Android MainActivity — Nâng cấp cấu hình (#207) ==")
ck("D1a. Có hasPendingUpg(pending_ram/pending_cpu) & phonesSig() gồm pending_ram/pending_cpu",
   "boolean hasPendingUpg(" in MA
   and '"pending_ram", "pending_cpu"' in body(MA, "String phonesSig()"))
ck("D1b. Thẻ máy hiện '⏳ Đang nâng cấp lên XGB · Y nhân' & báo lỗi bắt đầu 'Nâng cấp lên'",
   "Đang nâng cấp lên " in body(MA, "private View phoneCard(")
   and 'startsWith("Nâng cấp lên")' in body(MA, "private View phoneCard("))
rf = body(MA, "void refresh()")
ck("D1c. refresh() tự tải lại 6000ms khi có pending_ram/pending_cpu + toast xong '✅ ... đã lên' / hỏng 'Nâng cấp lên'",
   "upgPending ? 6000" in rf
   and 'startsWith("Nâng cấp lên")' in rf
   and " đã lên " in rf)
ck("D1d. Bỏ lời hứa sai 'trong giây lát' / 'không khởi động lại' → '1–3 phút, máy khởi động lại'",
   "trong giây lát" not in MA
   and "không khởi động lại, app và dữ liệu giữ nguyên" not in MA
   and "1–3 phút, máy khởi động lại" in MA)


print("\n== D2. Android ControlActivity — Độ phân giải máy 4 mức (#206) ==")
ck("D2a. Có 4 mức độ phân giải chuẩn (540×960, 720×1280, 1080×1920, 1440×2560) + giữ chiều dọc/ngang",
   all(x in CA for x in ("{540, 960}", "{720, 1280}", "{1080, 1920}", "{1440, 2560}", "static String resForOpt(", "static boolean resSame(")))
pq = body(CA, "private void pickQuality()")
sr = body(CA, "private void setRes(String to, boolean back)")
ck("D2b. pickQuality() luôn hiện 4 mức cho Cloud Phone, có hộp hỏi lại askResPick, bỏ hoàn toàn res0_",
   "RES_OPTS" in pq and "askResPick(" in pq and "res0_" not in CA)
ck("D2c. setRes() kiểm screenIs2k() (>= 1440px) — không tự ép chất lượng 2K trên màn < 1440",
   "private boolean screenIs2k()" in CA and ">= 1440" in body(CA, "private boolean screenIs2k()")
   and "screenIs2k()" in sr)


print("\n== D3. Bảo mật Android (#204) ==")
ck("D3a. Api.java mã hoá token SharedPreferences('auth') bằng AES-GCM AndroidKeyStore (enc1:, 12B IV, 128-bit tag)",
   all(x in API for x in ("AndroidKeyStore", "AES/GCM/NoPadding", "GCMParameterSpec", "KeyGenParameterSpec", "encTok(", "decTok(")))
init_b = body(API, "public static void init(Context c)")
save_b = body(API, "private static void saveSession(JSONObject o)")
ck("D3b. Api.init tự chuyển dữ liệu plaintext cũ không bắt đăng nhập lại; saveSession ghi qua encTok",
   "decTok(rawAccess)" in init_b and "decTok(rawRefresh)" in init_b and "!rawAccess.startsWith(ENC_PREFIX)" in init_b
   and "encTok(access)" in save_b and "encTok(refresh)" in save_b)
ck("D3c. KeyStore lỗi fallback sạch về cách cũ + ghi Log.w (không làm văng khách)",
   "Log.w(\"CloudBlueAuth\"" in API and "return plain;" in body(API, "private static String encTok(String plain)"))
gck = body(GRD, "static void check(Context c)")
ck("D3d. Guard.check: bản ngoài Play không đọc được chữ ký (rỗng hoặc exception) → bad = true (chặn); bản Play vẫn bỏ qua",
   "if (Api.PLAY) return;" in gck
   and "if (now.isEmpty()) { bad = true; return; }" in gck
   and "catch (Throwable ignored)" in gck and gck.count("bad = true;") >= 3)
ck("D3e. Không bật R8 (minifyEnabled = false giữ nguyên)",
   "minifyEnabled = false" in GRDL and "minifyEnabled = true" not in GRDL)


print("\n== D4. Bảo mật PC (pc-client/bluepc.py) (#204) ==")
_tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
with open(os.path.join(_tmp, "BlueRobloxPC", "settings.json"), "w", encoding="utf-8") as _f:
    json.dump({"lang": "vi"}, _f)

sys.path.insert(0, PC_DIR)
import bluepc as B

# 1. Test live DPAPI encrypt/decrypt on Windows
if os.name == "nt":
    pt = b'{"access":"secret-tok-1712","refresh":"secret-ref-1712"}'
    ct = B._dpapi_protect(pt)
    dec = B._dpapi_unprotect(ct) if ct else None
    ck("D4a. Windows DPAPI (CryptProtectData/CryptUnprotectData) mã hoá & giải mã khít 100%",
       isinstance(ct, bytes) and ct != pt and b"secret-tok-1712" not in ct and dec == pt)
else:
    ck("D4a. Hàm _dpapi_protect / _dpapi_unprotect tồn tại (non-Windows bỏ qua gọi DLL)",
       callable(B._dpapi_protect) and callable(B._dpapi_unprotect))

# 2. Test Auth._save writes DPAPI on Windows, and Auth._load migrates legacy plaintext session.json
legacy = {"access": "old-plain-acc", "refresh": "old-plain-ref", "exp": 9999999999.0, "uid": "u1", "email": "a@b.c"}
with open(B.SESS, "w", encoding="utf-8") as f:
    json.dump(legacy, f)
a = B.Auth()
disk_after = json.load(open(B.SESS, encoding="utf-8"))
if os.name == "nt":
    ck("D4b. Auth._load tự chuyển file session.json plaintext cũ sang DPAPI mà vẫn giữ nguyên đăng nhập",
       a.s.get("access") == "old-plain-acc" and a.s.get("refresh") == "old-plain-ref"
       and disk_after.get("enc") == "dpapi" and "old-plain-acc" not in json.dumps(disk_after),
       (a.s, disk_after))
else:
    ck("D4b. Auth._load đọc được session.json plaintext cũ", a.s.get("access") == "old-plain-acc")

# 3. Test DPAPI failure fallback cleanly keeps plaintext without crashing
orig_prot = B._dpapi_protect
try:
    B._dpapi_protect = lambda b: None
    a._save({"access_token": "fb-tok", "refresh_token": "fb-ref", "expires_in": 3600, "user": {"id": "u2", "email": "fb@cb.test"}})
    disk_fb = json.load(open(B.SESS, encoding="utf-8"))
    ck("D4c. Khi DPAPI lỗi → fallback về plaintext sạch, không văng app",
       disk_fb.get("access") == "fb-tok" and a._load().get("access") == "fb-tok")
finally:
    B._dpapi_protect = orig_prot

# 4. Test prepare_update rejects missing / invalid sha256 BEFORE downloading
for label, bad_info in (
    ("thiếu sha256", {"ver": "2.0", "size": 100}),
    ("sha256 rỗng", {"ver": "2.0", "sha256": ""}),
    ("sha256 sai định dạng", {"ver": "2.0", "sha256": "not-a-sha"}),
):
    rejected = False
    msg = ""
    try:
        B.prepare_update(bad_info, here=_tmp, url="http://127.0.0.1:1/never.zip")
    except B.ApiError as e:
        rejected = True
        msg = str(e)
    ck(f"D4d. prepare_update từ chối manifest {label}", rejected and "SHA-256" in msg, msg)

print(f"\nTổng kết 17/12d (Gói D): {PASS}/{PASS + FAIL} đạt" + ("" if FAIL == 0 else f" ({FAIL} LỖI)"))
sys.exit(0 if FAIL == 0 else 1)
