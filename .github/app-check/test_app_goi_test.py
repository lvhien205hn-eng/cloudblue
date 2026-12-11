# -*- coding: utf-8 -*-
"""11/12d · 🧪 Gói test Cloud Phone (#88 · SQL v94) + ngừng bán 32 nhân ĐT đám mây (#89 · trần 16 nhân).
   Kiểm logic PC (bluepc + bluepc_en, không mở cửa sổ), kiểm tĩnh Android (CpTest / MainActivity / Api / SwitchAndroid) và web (index.html).
   Chạy:  python .github/app-check/test_app_goi_test.py [thư mục gốc repo]"""
import inspect, os, re, shutil, sys, tempfile
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WEB = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
JD = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
CT_J = open(os.path.join(JD, "CpTest.java"), encoding="utf-8").read()
MA_J = open(os.path.join(JD, "MainActivity.java"), encoding="utf-8").read()
AP_J = open(os.path.join(JD, "Api.java"), encoding="utf-8").read()
SW_J = open(os.path.join(JD, "SwitchAndroid.java"), encoding="utf-8").read()

OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])


# Import bluepc không mở cửa sổ (y kiểu test_qty_disc.py)
sys.path.insert(0, os.path.join(ROOT, "pc-client"))
_tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
import bluepc as B
import bluepc_en as EN

print("1. PC — cp_test_live / price / name / sum / note")
BASE = {"on": True, "name": "Test 3 ngày", "days": 3, "ram": 4, "cpu": 4, "price": 15000, "note": "Ghi chú VI", "note_en": "Note EN"}
def mk(v=94, **kw):
    c = dict(BASE); c.update(kw)
    return {"cp_test": c} if v is None else {"cp_test_v": v, "cp_test": c}

# on: True / False / "true"
ck("on=True bật · on=False tắt · on='true' tắt",
   B.cp_test_live(mk(94, on=True)) is True
   and B.cp_test_live(mk(94, on=False)) is False
   and B.cp_test_live(mk(94, on="true")) is False)

# cp_test_v: thiếu / 93 / 94 / "94" / True
ck("cp_test_v: thiếu/93/True tắt · 94/'94' bật",
   B.cp_test_live(mk(None)) is False
   and B.cp_test_live(mk(93)) is False
   and B.cp_test_live(mk(True)) is False
   and B.cp_test_live(mk(94)) is True
   and B.cp_test_live(mk("94")) is True)

# days: 0 / 1 / 365 / 366
ck("days: 0/366 sai · 1/365 đúng",
   B.cp_test_live(mk(94, days=0)) is False
   and B.cp_test_live(mk(94, days=1)) is True
   and B.cp_test_live(mk(94, days=365)) is True
   and B.cp_test_live(mk(94, days=366)) is False)

# ram, cpu: 0 / 1 / bool
ck("ram / cpu: 0/bool sai · 1 đúng",
   B.cp_test_live(mk(94, ram=0)) is False
   and B.cp_test_live(mk(94, cpu=0)) is False
   and B.cp_test_live(mk(94, ram=True)) is False
   and B.cp_test_live(mk(94, cpu=True)) is False
   and B.cp_test_live(mk(94, ram=1, cpu=1)) is True)

# price: "" / None / -1 / bool / 0 / 15000.7 (→ 15000)
ck("price: ''/None/-1/True sai · 0/15000.7 đúng · floor(15000.7)==15000",
   B.cp_test_live(mk(94, price="")) is False
   and B.cp_test_live(mk(94, price=None)) is False
   and B.cp_test_live(mk(94, price=-1)) is False
   and B.cp_test_live(mk(94, price=True)) is False
   and B.cp_test_live(mk(94, price=0)) is True
   and B.cp_test_live(mk(94, price=15000.7)) is True
   and B.cp_test_price(mk(94, price=0)) == 0
   and B.cp_test_price(mk(94, price=15000.7)) == 15000)

# name / sum / note
ck("name rỗng → 'Gói test' · name có chữ thì trim · sum đúng dạng",
   B.cp_test_name(mk(94, name="")) == "Gói test"
   and B.cp_test_name(mk(94, name="   ")) == "Gói test"
   and B.cp_test_name(mk(94, name="  Gói thử  ")) == "Gói thử"
   and B.cp_test_sum(mk(94, days=3, ram=4, cpu=4)) == "3 ngày · 4GB RAM · 4 nhân")

prev_en = B.EN_UI
B.EN_UI = False
n_vi = B.cp_test_note(mk(94, note="Ghi chú VI", note_en="Note EN"))
B.EN_UI = True
n_en = B.cp_test_note(mk(94, note="Ghi chú VI", note_en="Note EN"))
n_fb = B.cp_test_note(mk(94, note="Ghi chú VI", note_en=""))
B.EN_UI = prev_en
ck("cp_test_note: VI lấy note · EN lấy note_en (thiếu thì fallback note)",
   n_vi == "Ghi chú VI" and n_en == "Note EN" and n_fb == "Ghi chú VI", (n_vi, n_en, n_fb))

# OrderDlg logic: need(), price_raw(), price(), check() khi chọn gói test
B._QD.update({"t": 9e9, "q": {"cp": [{"q": 2, "p": 20}]}, "v": 86, "xs": {"on": True, "p": 30, "u": "", "v": 91}})
od = object.__new__(B.OrderDlg)
od.site = mk(94, days=1, ram=4, cpu=4, price=15000.9, android="12")
od.pr = dict(B.CP_DEF, android_versions="9,12,15", min_days=7, max_days=90)
od.prof = {"balance": 50000, "ctv_status": "approved", "ctv_discount": 20}
od.st = {"maint": False, "online": True, "android": {"9": {"online": True, "free_ram": 32, "free_cpu": 32}, "12": {"online": True, "free_ram": 32, "free_cpu": 32}}}
od.left = 0
od.picked = False
od.tl = [{"name": "Gói A"}]
od.s = {"ram": 4, "cpu": 4, "days": 1, "res": "720x1280", "fps": 30, "qty": 1, "android": "12", "free": False, "test": True}
ck("OrderDlg gói test: need()=False · giá cố định 15000 (không CTV/giảm SL/Noel) · check() bỏ kiểm min_days & left",
   od.need() is False and od.price_raw() == 15000 and od.price() == 15000 and od.check() == "",
   (od.need(), od.price_raw(), od.price(), od.check()))
od.s["android"] = "9"
ck("OrderDlg gói test: sai bản Android bị khoá → báo 'Gói test chỉ dùng Android 12'",
   od.check() == "Gói test chỉ dùng Android 12", od.check())

print("2. PC — kiểm tĩnh OrderDlg / ERRORS / bluepc_en")
buy_src = inspect.getsource(B.OrderDlg._buy)
m_test = re.search(r"if s\.get\(\"test\"\):.*?\n            return\n", buy_src, re.S)
ck("OrderDlg._buy có nhánh gói test gọi cloudphone_order_test", bool(m_test) and '"cloudphone_order_test"' in m_test.group(0))
if m_test:
    blk = m_test.group(0)
    m_args = re.search(r"args\s*=\s*\{([^}]+)\}", blk)
    keys = set(re.findall(r'"(p_[a-z_]+)"', m_args.group(1))) if m_args else set()
    ck("OrderDlg._buy gói test gửi ĐÚNG 4 khoá p_android/p_res/p_fps/p_name (không p_promo/p_blue/auto_renew_set)",
       keys == {"p_android", "p_res", "p_fps", "p_name"} and "p_promo" not in blk and "p_blue" not in blk and "auto_renew_set" not in blk, keys)
else:
    ck("OrderDlg._buy gói test gửi ĐÚNG 4 khoá", False, "không tách được nhánh test")

ck("ERRORS có đủ TEST_OFF / TEST_USED / TEST_BAD",
   all(k in B.ERRORS for k in ("TEST_OFF", "TEST_USED", "TEST_BAD")))

en_samples = [
    ("Gói test", "Test plan"),
    ("Thuê gói test", "Rent test plan"),
    ("Gói test đã tắt.", "The test plan is no longer available."),
    ("Bạn đã dùng hết lượt mua gói test.", "You have used up your test plan purchases."),
    ("Gói test chưa cài đặt đúng — vui lòng báo admin.", "The test plan isn't set up correctly — please contact support."),
    ("Gói test chưa sẵn sàng — vui lòng thử lại sau.", "The test plan isn't ready yet — try again later."),
    ("Đã tạo đơn gói test! Máy đang khởi tạo (khoảng 2–3 phút).", "Test plan ordered! Creating your phone (about 2–3 minutes)."),
    ("  🧪 Gói test: 3 ngày · 4GB RAM · 4 nhân — 15.000đ", "  🧪 Test plan: 3 day(s) · 4GB RAM · 4 cores — 15.000đ"),
    ("🧪 3 ngày · 4GB RAM · 4 nhân", "🧪 3 day(s) · 4GB RAM · 4 cores"),
    ("🧪 Gói test · 3 ngày · 4GB RAM · 4 nhân · giá cố định cả gói", "🧪 Test plan · 3 day(s) · 4GB RAM · 4 cores · fixed price for the whole plan"),
    ("Gói test chỉ dùng Android 12", "The test plan only uses Android 12"),
    ("🧪 Gói test · Android 12 · 4GB · 4 nhân · 3 ngày · 720x1280 · 30 FPS\n\nGiá cố định: 15.000đ",
     "🧪 Test plan · Android 12 · 4GB · 4 cores · 3 day(s) · 720x1280 · 30 FPS\n\nFixed price: 15.000đ"),
]
bad_tr = [(vi, exp, EN.tr(vi)) for vi, exp in en_samples if EN.tr(vi) != exp]
ck("bluepc_en dịch chuẩn mọi câu mới của gói test", not bad_tr, bad_tr)

print("3. Android — kiểm tĩnh CpTest / MainActivity / Api")
ck("CpTest.java có >= 94 và Boolean.TRUE.equals(…opt(\"on\"))",
   ">= 94" in CT_J and bool(re.search(r'Boolean\.TRUE\.equals\([^)]*opt\("on"\)', CT_J)))
ck("CpTest.java không đụng View và có đủ hàm cfg/ready/ok/live/name/note/sum/price/at",
   "android.view" not in CT_J and "android.widget" not in CT_J
   and all(fn in CT_J for fn in ("cfg(", "ready(", "ok(", "live(", "name(", "note(", "sum(", "price(", "long at")))

m_ord = re.search(r"if \(isTest\)\s*\{.*?cloudphone_order_test.*?\}", MA_J, re.S)
ck("MainActivity.order() gọi cloudphone_order_test với đủ p_android / p_res / p_fps / p_name (không p_promo/p_blue)",
   bool(m_ord)
   and all(k in m_ord.group(0) for k in ('"p_android"', '"p_res"', '"p_fps"', '"p_name"'))
   and '"p_promo"' not in m_ord.group(0) and '"p_blue"' not in m_ord.group(0))

m_rent = re.search(r"void renderRent\(\)\s*\{.*?\n    \}", MA_J, re.S)
ck("MainActivity.renderRent() có sTest và làm mới nền Api.site() khi CpTest.at > 60 giây",
   bool(m_rent) and "sTest" in m_rent.group(0) and "CpTest.at" in m_rent.group(0) and "Api.site()" in m_rent.group(0))

ck("Api.java có đủ TEST_OFF / TEST_USED / TEST_BAD",
   all(f'"{k}"' in AP_J for k in ("TEST_OFF", "TEST_USED", "TEST_BAD")))

print("4. #89 — Ngừng bán 32 nhân ĐT đám mây (web + PC + Android)")
# Web
m_hard = re.search(r"const CP_HARD\s*=\s*\{[^}]*cpu:\s*(\d+)", WEB)
m_and12 = re.search(r'CP_AND_LIM\s*=\s*\{[^\n]*"12":\s*\{\s*ram:\s*\d+,\s*cpu:\s*(\d+)\s*\}', WEB)
m_and15 = re.search(r'CP_AND_LIM\s*=\s*\{[^\n]*"15":\s*\{\s*ram:\s*\d+,\s*cpu:\s*(\d+)\s*\}', WEB)
m_cpu = re.search(r"CP_CPU\s*=\s*\[([^\]]+)\]", WEB)
m_def = re.search(r"const CP_DEF\s*=\s*\{[^}]*max_cpu:\s*(\d+)", WEB)
web_cpus = [int(x.strip()) for x in m_cpu.group(1).split(",") if x.strip().isdigit()] if m_cpu else []
ck("web: CP_HARD.cpu==16 · CP_AND_LIM 12/15 cpu==16 · max(CP_CPU)==16 · CP_DEF.max_cpu==16",
   bool(m_hard and int(m_hard.group(1)) == 16)
   and bool(m_and12 and int(m_and12.group(1)) == 16)
   and bool(m_and15 and int(m_and15.group(1)) == 16)
   and bool(web_cpus and max(web_cpus) == 16)
   and bool(m_def and int(m_def.group(1)) == 16),
   (m_hard and m_hard.group(1), m_and12 and m_and12.group(1), m_and15 and m_and15.group(1), web_cpus, m_def and m_def.group(1)))

# PC
ck("PC: CP_HARD['cpu']==16 · AND_LIM['12']==AND_LIM['15']==(16,16) · max(CP_CPU)==16 · CP_DEF['max_cpu']==16",
   B.CP_HARD["cpu"] == 16 and B.AND_LIM["12"] == (16, 16) and B.AND_LIM["15"] == (16, 16)
   and max(B.CP_CPU) == 16 and B.CP_DEF["max_cpu"] == 16,
   (B.CP_HARD, B.AND_LIM, B.CP_CPU, B.CP_DEF.get("max_cpu")))

# Android
m_jcpu = re.search(r"CPU\s*=\s*\{([^}]+)\}", MA_J)
j_cpus = [int(x.strip()) for x in m_jcpu.group(1).split(",") if x.strip().isdigit()] if m_jcpu else []
m_andlim = re.search(r"int\[\] andLim\(String v\)\s*\{.*?\n    \}", MA_J, re.S)
m_swlim = re.search(r"static int\[\] lim\(JSONObject price, String v\)\s*\{.*?\n    \}", SW_J, re.S)
ck("Android: CPU không còn 24/32 · andLim và SwitchAndroid.lim không còn trần 32",
   bool(j_cpus) and 24 not in j_cpus and 32 not in j_cpus and max(j_cpus) == 16
   and bool(m_andlim) and "32" not in m_andlim.group(0)
   and bool(m_swlim) and "32" not in m_swlim.group(0),
   (j_cpus, m_andlim and "32" in m_andlim.group(0), m_swlim and "32" in m_swlim.group(0)))

shutil.rmtree(_tmp, ignore_errors=True)
print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
