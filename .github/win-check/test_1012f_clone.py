# -*- coding: utf-8 -*-
"""10/12f — khách (web play.html, máy MuMu Android 12) bấm ▶ Mở bản clone → toast "Chưa mở được bản clone: onTransact(ActivityManagerService.java:2534)
   … android.os.Binder.execTransactInternal(Binder.j…" (cpapi cắt đuôi 160 ký tự của stack trace Java đưa thẳng cho khách). Thử bằng đồ giả:
   1. am_err: rút đúng 1 dòng lý do (SecurityException / Error: … / AndroidException …), không bao giờ để lọt "\tat" / Binder / onTransact
   2. am_err_vi: câu tiếng Việt ngắn theo lý do, kèm "(lý do)"
   3. nhánh open: chờ hồ sơ (am start-user -w), thử lần lượt nhiều kiểu am start, câu lỗi vẫn khớp regex cũ "Chưa mở được bản clone: .*"
   4. gps / clone tạo không còn cắt đuôi stack · phát hành 10/12f
   Chạy: python3 .github/win-check/test_1012f_clone.py"""
import importlib.util, os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:1500], flush=True)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


home = tempfile.mkdtemp(prefix="cb_1012f_")
open(os.path.join(home, "cloudphone.conf"), "w").write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\n")
os.environ["HOME"] = home; os.environ["CB_HOME"] = home; os.environ["USERPROFILE"] = home   # Windows: expanduser đọc USERPROFILE
os.makedirs(os.path.join(home, "logs"), exist_ok=True)
cp = load("cpapi_1012f", "cpapi.py")
SRC = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read()
BAD = ("\tat", "onTransact", "Binder", "Exception occurred")

# ============================================================== 1. am_err
print("1. am_err — 1 dòng lý do, không stack")
A12 = ("Starting: Intent { act=android.intent.action.MAIN cat=[android.intent.category.LAUNCHER] flg=0x10200000 cmp=com.roblox.client/.startup.ActivitySplash }\n\n"
       "Exception occurred while executing 'start':\n"
       "java.lang.SecurityException: Permission Denial: starting Intent { flg=0x10200000 cmp=com.roblox.client/.startup.ActivitySplash } "
       "from null (pid=1, uid=2000) not allowed\n"
       "\tat com.android.server.wm.ActivityTaskSupervisor.checkStartAnyActivityPermission(ActivityTaskSupervisor.java:1092)\n"
       "\tat com.android.server.wm.ActivityStarter.executeRequest(ActivityStarter.java:1071)\n"
       "\tat com.android.server.am.ActivityManagerService.onTransact(ActivityManagerService.java:2534)\n"
       "\tat android.os.Binder.execTransactInternal(Binder.java:1179)\n"
       "\tat android.os.Binder.execTransact(Binder.java:1143)")
r = cp.am_err(A12)
ck("stack Android 12 → bắt đầu 'SecurityException: Permission Denial', bỏ tiền tố java.lang.", r.startswith("SecurityException: Permission Denial"), r)
ck("stack Android 12 → không còn onTransact / Binder / \\tat", r and not any(b in r for b in BAD), r)
ck("cắt ≤ 140 ký tự (mặc định) · n=40 → ≤ 40", len(r) <= 140 and len(cp.am_err(A12, 40)) <= 40, len(r))
e3 = cp.am_err("Error type 3\nError: Activity class {a/b} does not exist.")
ck("'Error type 3' + 'Error: … does not exist.' → lấy dòng rõ hơn (does not exist)", "does not exist" in e3, e3)
ck("chỉ 'Error type 3' → vẫn trả 'Error type 3'", cp.am_err("Starting: Intent { cmp=a/b }\nError type 3") == "Error type 3", cp.am_err("Error type 3"))
ck("'Starting: Intent { … }' (mở được) → ''", cp.am_err("Starting: Intent { act=android.intent.action.MAIN cmp=a/.B }") == "", cp.am_err("Starting: Intent { … }"))
ck("chuỗi rỗng / None → ''", cp.am_err("") == "" and cp.am_err(None) == "")
ae = cp.am_err("Exception occurred while executing 'start-user':\nandroid.util.AndroidException: User 10 is not running\n\tat android.os.Binder.execTransact(Binder.java:1)")
ck("android.util.AndroidException → 'AndroidException: User 10 is not running'", ae == "AndroidException: User 10 is not running", ae)
ise = cp.am_err("java.lang.IllegalStateException: Profile is locked\r\n\tat x.y(Z.java:1)")
ck("IllegalStateException (CRLF) → 'IllegalStateException: Profile is locked'", ise == "IllegalStateException: Profile is locked", ise)
ck("chỉ toàn dòng stack → '' (không lọt '\\tat')", cp.am_err("\tat android.os.Binder.execTransact(Binder.java:1143)\n\tat a.b(C.java:1)") == "")
ck("dòng lý do có Binder.java (lạ) → '' chứ không đưa stack cho khách",
   cp.am_err("java.lang.RuntimeException: at android.os.Binder.onTransact(Binder.java:945)") == "")
ck("am_short: không có dòng lý do → dòng cuối không phải stack", cp.am_short("abc\nxyz\n\tat a.b(Binder.java:1)") == "xyz", cp.am_short("abc\nxyz"))
ck("am_short: có lý do → như am_err", cp.am_short(A12) == r)

# ============================================================== 2. am_err_vi
print("2. am_err_vi — câu tiếng Việt cho khách")
vs = {
    "AndroidException: User 10 is not running": "chưa chạy xong",
    "IllegalStateException: Profile is locked": "chưa chạy xong",
    "Error: user 10 not unlocked": "chưa chạy xong",
    "Error: User is stopped": "chưa chạy xong",
    r: "Android chặn mở bản clone",
    e3: "chưa sẵn sàng",
    "Error: Unable to resolve Intent": "chưa sẵn sàng",
    "No activity found": "chưa sẵn sàng",
    "NullPointerException: boom": "Android báo lỗi",
}
for k, want in vs.items():
    v = cp.am_err_vi(k)
    ck(f"{k[:50]!r} → …{want}… (kèm lý do, ≤ 200)", want in v and f"({k})" in v and len(v) <= 200 and not any(b in v for b in BAD), v)
ck("lý do rỗng → 'Android báo lỗi' không kèm ngoặc", cp.am_err_vi("") == "Android báo lỗi", cp.am_err_vi(""))
full = "Chưa mở được bản clone: (bản 2) " + cp.am_err_vi(cp.am_err(A12)) + ". Bấm Khởi động lại máy rồi mở lại; vẫn lỗi thì Bỏ bản clone và Clone lại."
ck("câu báo cho khách khớp regex cũ của app Android / PC / web 'Chưa mở được bản clone: .*'", re.fullmatch(r"Chưa mở được bản clone: .*", full), full)

# ============================================================== 3. nguồn cpapi.py
print("3. nguồn cpapi.py")
i0 = SRC.find('if b.get("open"):'); i1 = SRC.find("memu_cap = None", i0)
OPEN = SRC[i0:i1] if 0 < i0 < i1 else ""
ck("tìm thấy nhánh open", len(OPEN) > 200, (i0, i1))
ck("chờ hồ sơ chạy: am start-user -w {u} … || am start-user {u} (Android 9 không có -w)",
   "am start-user -w {u} >/dev/null 2>&1 || am start-user {u} >/dev/null 2>&1" in OPEN)
starts = set(re.findall(r"am start (?:\$W )?--user \{u\}[^\"]*", OPEN))
ck("≥ 3 kiểu lệnh 'am start --user' khác nhau trong nhánh open", len(starts) >= 3, starts)
ck("kiểu đầu vẫn là mở TOÀN MÀN ($W + AS_ICON)", "{FULLSCREEN_SH}am start $W --user {u} {AS_ICON} -n {qc}" in OPEN)
ck("C truyền bằng shlex.quote", "qc = shlex.quote(C)" in OPEN)
ck("C rỗng / không có '/' → 404 'Chưa mở được bản clone: (bản i) … chưa sẵn sàng'",
   '"/" not in C' in OPEN and "send_json(404, {\"error\": f\"Chưa mở được bản clone: (bản {i}) app trong bản clone chưa sẵn sàng" in OPEN)
ck("hỏng hết → log đủ + 500 dùng am_err_vi(am_err(o))", 'log("clone open lỗi"' in OPEN and "am_err_vi(am_err(o))" in OPEN
   and 'f"Chưa mở được bản clone: (bản {i}) "' in OPEN)
ck("thành công giữ câu cũ 'Đã mở bản clone {i} của {pkg}.'", 'f"Đã mở bản clone {i} của {pkg}."' in OPEN)
ck("không còn cắt đuôi stack: 'Chưa mở được bản clone: \" + o[-160:]'", '"Chưa mở được bản clone: " + o[-160:]' not in SRC)
ck("gps không còn o[-160:] · clone tạo không còn o[-150:]", '"Chưa đặt được vị trí: " + o[-160:]' not in SRC and '"Chưa clone được: " + o[-150:]' not in SRC
   and '"Chưa đặt được vị trí: " + am_short(o)' in SRC and 'log("gps lỗi"' in SRC and 'log("clone tạo lỗi"' in SRC)
ck("am_err / am_err_vi là hàm cấp module", re.search(r"^def am_err\(o, n=140\):", SRC, re.M) and re.search(r"^def am_err_vi\(reason\):", SRC, re.M))

# ============================================================== 4. phát hành 10/12f
print("4. phát hành 10/12f")
ck('CPAPI_VER = "10/12j" + chú thích lịch sử 10/12f còn', re.search(r'^CPAPI_VER = "10/12j"\n(?:# 10/12[hj]: .*\n)*# 10/12f: mở bản clone thử nhiều kiểu', SRC, re.M) and cp.CPAPI_VER == "10/12j", cp.CPAPI_VER)
ck("dòng khởi động 'cpapi bản 10/12j chạy ở' (lệnh A dò dấu này)", "cpapi bản 10/12j chạy ở" in SRC and "cpapi bản 04/12c chạy ở" not in SRC)
ck("cb-gen ≥ 2026121006", int(re.match(r"# cb-gen: (\d+)", SRC.splitlines()[1]).group(1)) >= 2026121006, SRC.splitlines()[1][:40])
ck("MUST cpapi còn đủ", all(SRC.count(m) == 1 for m in ("def local_row(", "def port_owners(", "def _macro_alive(", "def _macro_rule(")))
ck("không lộ khoá bí mật / IP trong mã mới", not re.search(r"sb_secret_[A-Za-z0-9]{20,}|sbp_[A-Za-z0-9]{20,}", SRC[SRC.find("# 10/12f ·"):SRC.find("def am_err_vi(") + 900]))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
