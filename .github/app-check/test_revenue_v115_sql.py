# -*- coding: utf-8 -*-
"""Kiểm tĩnh SQL v115 (doanh thu chuẩn #50: rev_exclude, _nadm_refresh, _stats, admin_rev_exclude_*) + tệp kiểm thử + app-check.yml.
   Chạy:  python .github/app-check/test_revenue_v115_sql.py [thư mục gốc repo]"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SUPA = os.path.join(ROOT, "blueroblox-site", "supabase")

SQL_V115_PATH = os.path.join(SUPA, "cloudblue-v115-doanh-thu-chuan.sql")
TEST_V115_PATH = os.path.join(SUPA, "cloudblue-v115-kiem-thu.sql")
WF_CHK_PATH = os.path.join(ROOT, ".github", "workflows", "app-check.yml")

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


def rd(path):
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def strip_sql_comments(sql):
    no_block = re.sub(r"/\*.*?\*/", "", sql, flags=re.DOTALL)
    return "\n".join(re.sub(r"--[^\n]*", "", line) for line in no_block.splitlines())


def func_block(sql_clean, fname):
    m = re.search(
        r"create\s+or\s+replace\s+function\s+public\." + re.escape(fname) + r"\s*\([^)]*\)(.*?)\$function\$",
        sql_clean,
        re.IGNORECASE | re.DOTALL,
    )
    if not m:
        return "", ""
    hdr = m.group(1)
    rest = sql_clean[m.end():]
    body_m = re.search(r"(.*?)\$function\$", rest, re.DOTALL)
    return hdr, (body_m.group(1) if body_m else "")


print("1. Tệp SQL v115 và tệp kiểm thử tồn tại")
ck("Có cloudblue-v115-doanh-thu-chuan.sql", os.path.isfile(SQL_V115_PATH), SQL_V115_PATH)
ck("Có cloudblue-v115-kiem-thu.sql", os.path.isfile(TEST_V115_PATH), TEST_V115_PATH)

sql_raw = rd(SQL_V115_PATH)
sql = strip_sql_comments(sql_raw)
sql_lo = sql.lower()

print("2. Cấu trúc giao dịch & an toàn migration")
m_begin = re.search(r"\bbegin\s*;", sql_lo)
m_commit = re.search(r"\bcommit\s*;", sql_lo)
m_notify = re.search(r"\bnotify\s+pgrst\s*,\s*'reload schema'\s*;", sql_lo)
ck("Có begin; ... commit; rồi notify pgrst, 'reload schema';",
   m_begin is not None and m_commit is not None and m_notify is not None
   and m_begin.start() < m_commit.start() < m_notify.start())
ck("KHÔNG có lệnh drop table",
   re.search(r"\bdrop\s+table\b", sql_lo) is None)
ck("KHÔNG có create policy",
   re.search(r"\bcreate\s+policy\b", sql_lo) is None)
ck("KHÔNG có security invoker",
   re.search(r"\bsecurity\s+invoker\b", sql_lo) is None)
ck("KHÔNG grant bảng cho anon/authenticated",
   re.search(r"\bgrant\s+[^;]*\bon\s+table\s+[^;]*\bto\s+[^;]*\b(anon|authenticated)\b", sql_lo) is None)

print("3. Bảng public.rev_exclude & trigger tự động loại @example.com")
ck("Có create table if not exists public.rev_exclude + FK profiles(id) on delete cascade",
   re.search(r"create\s+table\s+if\s+not\s+exists\s+public\.rev_exclude\b", sql_lo) is not None
   and re.search(r"references\s+public\.profiles\s*\(\s*id\s*\)\s+on\s+delete\s+cascade", sql_lo) is not None)
ck("Bảng public.rev_exclude bật RLS và thu hồi quyền public/anon/authenticated",
   re.search(r"alter\s+table\s+public\.rev_exclude\s+enable\s+row\s+level\s+security\s*;", sql_lo) is not None
   and re.search(r"revoke\s+all\s+on\s+table\s+public\.rev_exclude\s+from\s+[^;]*\bpublic\b[^;]*\banon\b[^;]*\bauthenticated\b", sql_lo) is not None)
ck("Tự động seed các tài khoản %@example.com với on conflict do nothing",
   re.search(r"insert\s+into\s+public\.rev_exclude\b[^;]*email\s+ilike\s+'%@example\.com'[^;]*on\s+conflict\s*\(\s*user_id\s*\)\s+do\s+nothing", sql_lo, re.DOTALL) is not None)
ck("Có trigger trg_rev_exclude_auto trên public.profiles (after insert or update of email)",
   re.search(r"drop\s+trigger\s+if\s+exists\s+trg_rev_exclude_auto\s+on\s+public\.profiles\s*;", sql_lo) is not None
   and re.search(r"create\s+trigger\s+trg_rev_exclude_auto\s+after\s+insert\s+or\s+update\s+of\s+email\s+on\s+public\.profiles\b", sql_lo) is not None)

print("4. Đủ 6 hàm v115: security definer, set search_path và phân quyền execute")
all_funcs = (
    ("_rev_excluded", r"_rev_excluded\s*\(\s*uuid\s*\)", "internal"),
    ("_rev_exclude_auto_trg", r"_rev_exclude_auto_trg\s*\(\s*\)", "internal"),
    ("_nadm_refresh", r"_nadm_refresh\s*\(\s*\)", "internal"),
    ("_stats", r"_stats\s*\(\s*\)", "stats"),
    ("admin_rev_exclude_list", r"admin_rev_exclude_list\s*\(\s*\)", "admin_rpc"),
    ("admin_rev_exclude_set", r"admin_rev_exclude_set\s*\(\s*text\s*,\s*boolean\s*,\s*text\s*\)", "admin_rpc"),
)
func_bodies = {}
for fname, sig, kind in all_funcs:
    hdr, body = func_block(sql, fname)
    func_bodies[fname] = body
    hdr_lo = hdr.lower()
    ck(f"Hàm public.{fname} có security definer + set search_path",
       bool(hdr)
       and re.search(r"\bsecurity\s+definer\b", hdr_lo) is not None
       and re.search(r"\bset\s+search_path\b", hdr_lo) is not None,
       hdr)
    if kind == "stats":
        ck("_stats() có set search_path to 'nadm', 'public'",
           re.search(r"set\s+search_path\s+(?:to|=)\s*'?nadm'?\s*,\s*'?public'?", hdr_lo) is not None,
           hdr)
    if kind in ("internal", "stats"):
        ck(f"Hàm nội bộ {fname} thu hồi quyền public/anon/authenticated và không grant",
           re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\bpublic\b", sql_lo) is not None
           and re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\banon\b[^;]*\bauthenticated\b", sql_lo) is not None
           and re.search(r"grant\s+execute\s+on\s+function\s+public\." + sig, sql_lo) is None)
    elif kind == "admin_rpc":
        ck(f"RPC {fname} thu hồi public/anon và cấp execute cho authenticated",
           re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\bpublic\b", sql_lo) is not None
           and re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\banon\b", sql_lo) is not None
           and re.search(r"grant\s+execute\s+on\s+function\s+public\." + sig + r"\s+to\s+authenticated\s*;", sql_lo) is not None)

print("5. Chi tiết nghiệp vụ #50")
trg_body = func_bodies.get("_rev_exclude_auto_trg", "")
ck("_rev_exclude_auto_trg bắt lỗi exception when others để không hỏng đăng ký",
   re.search(r"exception\s+when\s+others\s+then", trg_body, re.IGNORECASE) is not None
   and re.search(r"\breturn\s+new\s*;", trg_body, re.IGNORECASE) is not None)

nadm_body = func_bodies.get("_nadm_refresh", "")
ck("_nadm_refresh lọc cả role='admin' lẫn public.rev_exclude và đặt balance=0 cho rev_exclude",
   "public.rev_exclude" in nadm_body
   and "pa.role" in nadm_body
   and re.search(r"p\.role\s*=\s*%L\s+or\s+exists\s*\(\s*select\s+1\s+from\s+public\.rev_exclude", nadm_body, re.IGNORECASE) is not None)
ck("Migration gọi select public._nadm_refresh(); trước commit;",
   re.search(r"select\s+public\._nadm_refresh\s*\(\s*\)\s*;", sql_lo) is not None)

stats_body = func_bodies.get("_stats", "")
old_keys = (
    "generated_at", "revenue_total", "revenue_today", "revenue_month", "orders_done",
    "clone_qty", "clone_revenue", "vps_orders", "vps_revenue", "topup_total",
    "customers", "balance_total", "vps_active", "vps_expiring", "vps_expired",
    "cp_revenue_total", "cp_revenue_today", "cp_revenue_month", "cp_new", "cp_renews",
    "cp_upgrades", "cp_switches", "cp_free", "cp_active", "cp_expiring",
    "ref_paid_total", "top_products",
)
missing_old = [k for k in old_keys if f"'{k}'" not in stats_body]
ck("_stats() giữ đủ 27 khoá cũ", not missing_old, missing_old)

new_keys = ("rev_v", "excluded_n", "cash", "bank_in", "admin_credit", "days")
missing_new = [k for k in new_keys if f"'{k}'" not in stats_body]
ck("_stats() có đủ 6 khoá mới (rev_v, excluded_n, cash, bank_in, admin_credit, days)", not missing_new, missing_new)

ck("_stats() đặt rev_v = 115, lọc ref_paid_total và admin_credit bằng _rev_excluded",
   re.search(r"'rev_v'\s*,\s*115\b", stats_body) is not None
   and "_rev_excluded(referrer_id)" in stats_body
   and "_rev_excluded(referee_id)" in stats_body
   and "_rev_excluded(user_id)" in stats_body)
ck("_stats() có đủ 4 kỳ cash (today/month/prev/all) và 4 kênh (sepay/crypto/play/manual)",
   all(tok in stats_body for tok in ("'today'", "'month'", "'prev'", "'all'", "'sepay'", "'crypto'", "'play'", "'manual'")))
ck("_stats() có bank_in (sum, unmatched, n_unmatched) từ public.bank_in và days 14 ngày",
   all(tok in stats_body for tok in ("public.bank_in", "'unmatched'", "'n_unmatched'", "generate_series(0, 13)", "YYYY-MM-DD", "'admin_credit'")))

for fname in ("admin_rev_exclude_list", "admin_rev_exclude_set"):
    body = func_bodies.get(fname, "")
    ck(f"Hàm {fname} kiểm public.is_admin() và báo 'NOT_ADMIN'",
       re.search(r"\bis_admin\s*\(\s*\)", body, re.IGNORECASE) is not None and "'NOT_ADMIN'" in body)

list_body = func_bodies.get("admin_rev_exclude_list", "")
ck("admin_rev_exclude_list trả rows, suggest (limit 30, 3 via admin, không có topups done), n",
   all(tok in list_body for tok in (
       "'rows'", "'suggest'", "'n'", "'spent_month'", "'credited'",
       "admin_adjust_balance", "admin_set_balance", "admin_users_bulk", "limit 30",
   )))

set_body = func_bodies.get("admin_rev_exclude_set", "")
ck("admin_rev_exclude_set có đủ mã lỗi RX_BAD, RX_NOT_FOUND, RX_ADMIN và tìm theo uuid/email/username",
   all(tok in set_body for tok in ("'RX_BAD'", "'RX_NOT_FOUND'", "'RX_ADMIN'", "lower(email)", "lower(username)", "::uuid")))

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
HOST_LEAK_RE = re.compile(r"\b(win90|win91|h1)\b", re.IGNORECASE)
ck("SQL v115 không lộ email thật, IP hay tên máy thật",
   all(em.lower().endswith("@example.com") for em in EMAIL_RE.findall(sql_raw))
   and not IPV4_RE.findall(sql_raw)
   and not HOST_LEAK_RE.findall(sql_raw),
   (EMAIL_RE.findall(sql_raw), IPV4_RE.findall(sql_raw), HOST_LEAK_RE.findall(sql_raw)))

print("6. Tệp kiểm thử SQL v115 (cloudblue-v115-kiem-thu.sql)")
tsql_raw = rd(TEST_V115_PATH)
tsql = strip_sql_comments(tsql_raw)
tsql_lo = tsql.lower()
ck("Tệp kiểm v115 có begin;, kết thúc bằng rollback; và KHÔNG có commit;",
   re.search(r"\bbegin\s*;", tsql_lo) is not None
   and re.search(r"\brollback\s*;\s*$", tsql_lo) is not None
   and re.search(r"\bcommit\s*;", tsql_lo) is None)
ck("Tệp kiểm v115 có 'aal', 'aal2' cho phiên admin",
   re.search(r"'aal'\s*,\s*'aal2'", tsql_lo) is not None)
ck("Tệp kiểm v115 có câu TAT CA CAC CA DEU DAT",
   "TAT CA CAC CA DEU DAT" in tsql)
ck("Tệp kiểm v115 phủ đủ các ca chính (NOT_ADMIN, RX_BAD, RX_NOT_FOUND, RX_ADMIN, trigger, admin_stats, bank_in, suggest, nadm.profiles)",
   all(tok in tsql for tok in (
       "NOT_ADMIN", "RX_BAD", "RX_NOT_FOUND", "RX_ADMIN",
       "trg_rev_exclude_auto", "admin_stats", "bank_in", "admin_credit",
       "admin_rev_exclude_list", "admin_rev_exclude_set", "nadm.profiles",
   )))
ck("Tệp kiểm v115 chỉ dùng email giả @example.com và không lộ IP/tên máy thật",
   all(em.lower().endswith("@example.com") for em in EMAIL_RE.findall(tsql_raw))
   and not IPV4_RE.findall(tsql_raw)
   and not HOST_LEAK_RE.findall(tsql_raw),
   (EMAIL_RE.findall(tsql_raw), IPV4_RE.findall(tsql_raw), HOST_LEAK_RE.findall(tsql_raw)))

print("7. Workflow .github/workflows/app-check.yml")
wf = rd(WF_CHK_PATH)
ck("app-check.yml có dòng chạy test_revenue_v115_sql.py",
   "test_revenue_v115_sql.py" in wf)

print(f"\n{PASS} đạt / {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)
