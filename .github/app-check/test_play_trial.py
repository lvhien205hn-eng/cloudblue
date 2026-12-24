# -*- coding: utf-8 -*-
"""24/12 · Gói Q (#41) — Quà người thử nghiệm CH Play (SQL v110 · Android · Web admin).
   Kiểm tĩnh toàn bộ thành phần: SQL v110, tệp kiểm thử SQL v110, Api.java, PlayTrial.java,
   MainActivity.java, blueroblox-site/index.html và không rò rỉ dữ liệu nhạy cảm.
   Chạy:  python .github/app-check/test_play_trial.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
JD = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
SB = os.path.join(ROOT, "blueroblox-site", "supabase")

def rd(path):
    if not os.path.exists(path):
        return ""
    return open(path, encoding="utf-8").read().replace("\r\n", "\n")

def fn_body(src, sig):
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

SQL_P = os.path.join(SB, "cloudblue-v110-dung-thu-ch-play.sql")
SQL_T_P = os.path.join(SB, "cloudblue-v110-kiem-thu.sql")
PT_P = os.path.join(JD, "PlayTrial.java")
API_P = os.path.join(JD, "Api.java")
MA_P = os.path.join(JD, "MainActivity.java")
IDX_P = os.path.join(ROOT, "blueroblox-site", "index.html")
WF_P = os.path.join(ROOT, ".github", "workflows", "app-check.yml")

SQL = rd(SQL_P)
SQL_T = rd(SQL_T_P)
PT = rd(PT_P)
API = rd(API_P)
MA = rd(MA_P)
IDX = rd(IDX_P)
WF = rd(WF_P)

OK = [0, 0]
def ck(name, cond, detail=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(detail)[:320])


print("1. SQL v110 — cloudblue-v110-dung-thu-ch-play.sql")
ck("Tệp SQL v110 tồn tại, bọc begin; ... commit; và có notify pgrst, 'reload schema';",
   bool(SQL) and re.search(r"(?m)^begin;\s*$", SQL) is not None
   and re.search(r"(?m)^commit;\s*$", SQL) is not None
   and "notify pgrst, 'reload schema';" in SQL)

ck("Thêm cột cloud_phones.play_trial boolean not null default false",
   "alter table public.cloud_phones add column if not exists play_trial boolean not null default false;" in SQL)

ck("Tạo bảng play_trials bật RLS, không tạo policy, thu hồi quyền bảng và sequence",
   "create table if not exists public.play_trials" in SQL
   and "alter table public.play_trials enable row level security;" in SQL
   and re.search(r"(?i)create\s+policy", SQL) is None
   and "revoke all on table public.play_trials from public, anon, authenticated;" in SQL
   and "revoke all on sequence public.play_trials_id_seq from public, anon, authenticated;" in SQL)

ck("Đủ 5 hàm security definer (_play_trial_cfg, _play_trial_hdr, play_trial_status, cloudphone_play_trial, admin_play_trial_list)",
   all(f"create or replace function public.{fn}(" in SQL for fn in (
       "_play_trial_cfg", "_play_trial_hdr", "play_trial_status", "cloudphone_play_trial", "admin_play_trial_list"
   )) and SQL.lower().count("security definer") >= 5)

ck("cloudphone_play_trial gọi _app_gate() và pg_advisory_xact_lock(hashtext('cb_play_trial'))",
   "perform _app_gate();" in SQL and "pg_advisory_xact_lock(hashtext('cb_play_trial'))" in SQL)

TRIAL_CODES = ("TRIAL_OFF", "TRIAL_PLAY_ONLY", "TRIAL_NO_DEVICE", "TRIAL_USED", "TRIAL_DEVICE_USED", "TRIAL_FULL", "TRIAL_TOPUP")
miss_codes = [c for c in TRIAL_CODES if f"'{c}'" not in SQL]
ck("Có đủ 7 mã lỗi TRIAL_* trong SQL v110", not miss_codes, miss_codes)

ck("Đặt cấu hình mặc định play_trial khi chưa có và luôn đặt play_trial_v = 110",
   '"play_trial_v": 110' in SQL and '"max_total": 25' in SQL and '"ram": 5' in SQL and '"cpu": 8' in SQL and '"days": 14' in SQL)

grant_lines = re.findall(r"(?im)^\s*grant\s+[^\n;]+", SQL)
ck("Cấp quyền execute cho authenticated cho 3 RPC và KHÔNG có câu grant nào 'to anon'",
   len(grant_lines) >= 3
   and all("to authenticated" in g.lower() for g in grant_lines)
   and all("to anon" not in g.lower() for g in grant_lines)
   and "revoke all on function public.cloudphone_play_trial(text) from anon;" in SQL
   and "revoke all on function public.play_trial_status() from anon;" in SQL
   and "revoke all on function public.admin_play_trial_list() from anon;" in SQL, grant_lines)

ck("KHÔNG trừ số dư profiles (không có update profiles set balance)",
   re.search(r"(?i)update\s+(?:public\.)?profiles\s+set\s+[^\n;]*balance", SQL) is None)

ck("Tạo dòng cloud_phones với is_free = false, paid = 0, play_trial = true và ghi play_trials",
   "insert into cloud_phones(" in SQL
   and "play_trial)" in SQL
   and ", 'pending', 0, 0, v_android, false, null, false, true)" in SQL
   and "insert into play_trials(user_id, dev, phone_id)" in SQL)

ck("admin_play_trial_list kiểm is_admin() (FORBIDDEN), cắt dev 6 ký tự cuối và limit 200",
   "raise exception 'FORBIDDEN';" in SQL and "right(x.dev, 6)" in SQL and "limit 200" in SQL)


print("2. Tệp kiểm thử SQL v110 — cloudblue-v110-kiem-thu.sql")
ck("Tệp kiểm thử v110 tồn tại, bọc begin; ... rollback; và có $test_v110$",
   bool(SQL_T) and re.search(r"(?m)^begin;\s*$", SQL_T) is not None
   and re.search(r"(?m)^rollback;\s*$", SQL_T) is not None
   and "$test_v110$" in SQL_T)

ck("Tệp kiểm thử v110 kiểm RLS, prosecdef, anon, play_trial_v = 110, đủ kịch bản (a)-(h) và reset role",
   all(k in SQL_T for k in (
       "relrowsecurity", "prosecdef", "has_function_privilege('anon'", "play_trial_v",
       "TRIAL_PLAY_ONLY", "TRIAL_NO_DEVICE", "TRIAL_USED", "TRIAL_DEVICE_USED",
       "TRIAL_FULL", "TRIAL_OFF", "play_trial_status()", "reset role;"
   )))


print("3. Android — Api.java")
http_fn = fn_body(API, "public static Res http(")
ck("Api.http gửi header x-cb-pkg = vn.cloudblue.app CHỈ khi PLAY và url.startsWith(SB)",
   re.search(r'if\s*\(\s*PLAY\s*&&\s*url\.startsWith\(SB\)\s*\)\s*c\.setRequestProperty\(\s*"x-cb-pkg"\s*,\s*"vn\.cloudblue\.app"\s*\)', http_fn) is not None,
   http_fn)

ERR_KEYS = (
    "TRIAL_DEVICE_USED", "TRIAL_USED", "TRIAL_FULL", "TRIAL_OFF",
    "TRIAL_PLAY_ONLY", "TRIAL_NO_DEVICE", "TRIAL_TOPUP", "cloudphone_play_trial",
)
friendly_fn = fn_body(API, "public static String friendly(")
bad_errs = []
for k in ERR_KEYS:
    m = re.search(r'\{\s*"' + re.escape(k) + r'"\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\}', friendly_fn)
    if not m or not m.group(1).strip() or not m.group(2).strip():
        bad_errs.append(k)
ck("Bảng lỗi Api.java có đủ 8 mục mới cả tiếng Việt và tiếng Anh", not bad_errs, bad_errs)

pos_trial = min((friendly_fn.find('{"' + k + '"') for k in ERR_KEYS if friendly_fn.find('{"' + k + '"') >= 0), default=-1)
pos_too = friendly_fn.find('{"TOO_MANY"')
pos_lock = friendly_fn.find('{"LOCKED"')
ck("Các mục lỗi TRIAL_* đặt TRƯỚC các mã chung (TOO_MANY / LOCKED)",
   0 <= pos_trial < pos_too and pos_trial < pos_lock, (pos_trial, pos_too, pos_lock))


print("4. Android — PlayTrial.java")
ck("PlayTrial.java tồn tại (final class) có play_trial_status, cloudphone_play_trial và Api.PLAY",
   "final class PlayTrial" in PT and '"play_trial_status"' in PT and '"cloudphone_play_trial"' in PT and "Api.PLAY" in PT)

ck("PlayTrial.java dùng Ui.card, Ui.sheet, Ui.L song ngữ, chống bấm 2 lần, tải lại MainActivity",
   all(k in PT for k in ("Ui.card(", "Ui.sheet(", "Ui.L(", "busy[0]", "st = null;", "at = 0;", "a.show(0);", "a.refresh();")))

ck("PlayTrial.java ẩn thẻ khi chưa có hàm trên máy chủ (Could not find the function)",
   "Could not find the function" in PT and "st = null;" in PT)


print("5. Android — MainActivity.java")
rent_fn = fn_body(MA, "void renderRent()")
ck("MainActivity.renderRent gọi PlayTrial.card và nạp lại PlayTrial.load khi cũ > 60 giây",
   "PlayTrial.live()" in rent_fn and "PlayTrial.card(this)" in rent_fn and "PlayTrial.load(" in rent_fn)

pos_promo = rent_fn.find("promo(body, false);")
pos_pt = rent_fn.find("PlayTrial.card(this)")
pos_shop = rent_fn.find("if (Api.SHOP)")
ck("PlayTrial.card trong renderRent nằm SAU promo(body, false) và TRƯỚC if (Api.SHOP)",
   0 <= pos_promo < pos_pt < pos_shop, (pos_promo, pos_pt, pos_shop))

phones_fn = fn_body(MA, "void renderPhones()")
home_fn = fn_body(MA, "void renderHome()")
ck("Màn trống Máy của tôi (renderPhones) và Trang chủ (renderHome) chèn PlayTrial.card khi PlayTrial.live()",
   "PlayTrial.card(this)" in phones_fn and "PlayTrial.card(this)" in home_fn)

resume_fn = fn_body(MA, "protected void onResume()")
ck("onResume (bản CH Play) gọi PlayTrial.load khi PlayTrial.at cũ > 60 giây",
   "Api.PLAY" in resume_fn and "PlayTrial.at" in resume_fn and "PlayTrial.load(" in resume_fn)

pcard_fn = fn_body(MA, "private View phoneCard(")
ck("Thẻ máy hiển thị viên nhỏ 🎁 Dùng thử / Trial khi play_trial = true",
   'optBoolean("play_trial", false)' in pcard_fn and '"Dùng thử"' in pcard_fn and '"Trial"' in pcard_fn)

ck("Đăng xuất xoá trạng thái PlayTrial (st = null; at = 0)",
   "PlayTrial.st = null; PlayTrial.at = 0;" in MA and "PlayTrial.st = null; PlayTrial.at = 0;" in API)


print("6. Web admin — blueroblox-site/index.html")
pane = re.search(r'<div class="subpane" data-sub="test" hidden>(.*?)<div class="subpane" data-sub="tools" hidden>', IDX, re.S)
pane_s = pane.group(1) if pane else ""
PTR_IDS = ("ptr-box", "ptr-state", "ptr-on", "ptr-days", "ptr-ram", "ptr-cpu", "ptr-android",
           "ptr-max", "ptr-topup", "ptr-note", "ptr-note-en", "ptr-save", "ptr-reload", "ptr-tb")
miss_ids = [i for i in PTR_IDS if f'id="{i}"' not in pane_s]
dup_ids = [i for i in PTR_IDS if IDX.count(f'id="{i}"') != 1]
ck("Khối #ptr-box nằm trong subpane data-sub='test' với đủ 14 id duy nhất",
   not miss_ids and not dup_ids and pane_s.find('id="cpk-box"') < pane_s.find('id="ptr-box"'), (miss_ids, dup_ids))

ck("index.html có admin_play_trial_list, play_trial_v, saveSettings({ play_trial và dùng esc()",
   "admin_play_trial_list" in IDX and "play_trial_v" in IDX
   and "saveSettings({ play_trial" in IDX
   and "esc(r.username" in IDX and "esc(r.phone_name" in IDX)

ck("SUB_HOOK['cloud:test'] bọc giữ hàm cũ + gọi ptrFill() và VIA_DO có cloudphone_play_trial",
   re.search(r'SUB_HOOK\["cloud:test"\]\s*=\s*\(f\s*=>\s*\(\)\s*=>\s*\{[^\n]*f\s*&&\s*f\(\)[^\n]*ptrFill\(\)', IDX) is not None
   and 'cloudphone_play_trial: "Nhận máy dùng thử CH Play"' in IDX)


print("7. Workflow & bảo mật kho công khai")
ck("app-check.yml chạy test_play_trial.py ngay sau test_android_pass.py",
   re.search(r'test_android_pass\.py\s+\.\.\s*\n\s*if \(\$LASTEXITCODE -ne 0\) \{ exit 1 \}\s*\n\s*python \.\.\\\.github\\app-check\\test_play_trial\.py \.\.\s*\n\s*if \(\$LASTEXITCODE -ne 0\) \{ exit 1 \}', WF) is not None)

# Không chứa chuỗi giống email hoặc IPv4 trong các tệp mới
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
leaks = []
for fp in (SQL_P, SQL_T_P, PT_P, os.path.abspath(__file__)):
    txt = rd(fp)
    em = EMAIL_RE.findall(txt)
    ip = IPV4_RE.findall(txt)
    if em or ip:
        leaks.append((os.path.basename(fp), em, ip))
ck("Không có chuỗi giống email hoặc IPv4 trong các tệp mới", not leaks, leaks)


print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
