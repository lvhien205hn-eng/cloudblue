# -*- coding: utf-8 -*-
"""Gói S2 · Kiểm tĩnh SQL v113 (người thử CH Play: đăng ký Gmail, báo cáo, tiến độ) + tệp kiểm thử + app-check.yml.
   Chạy:  python .github/app-check/test_play_tester_sql.py [thư mục gốc repo]"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SUPA = os.path.join(ROOT, "blueroblox-site", "supabase")

SQL_V113_PATH = os.path.join(SUPA, "cloudblue-v113-nguoi-thu-ch-play.sql")
TEST_V113_PATH = os.path.join(SUPA, "cloudblue-v113-kiem-thu.sql")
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


print("1. Tệp SQL v113 và tệp kiểm thử tồn tại")
ck("Có cloudblue-v113-nguoi-thu-ch-play.sql", os.path.isfile(SQL_V113_PATH), SQL_V113_PATH)
ck("Có cloudblue-v113-kiem-thu.sql", os.path.isfile(TEST_V113_PATH), TEST_V113_PATH)

sql_raw = rd(SQL_V113_PATH)
sql = strip_sql_comments(sql_raw)
sql_lo = sql.lower()

print("2. Cấu trúc giao dịch & nguyên tắc CHỈ THÊM MỚI")
m_begin = re.search(r"\bbegin\s*;", sql_lo)
m_commit = re.search(r"\bcommit\s*;", sql_lo)
m_notify = re.search(r"\bnotify\s+pgrst\s*,\s*'reload schema'\s*;", sql_lo)
ck("Có begin; ... commit; rồi notify pgrst, 'reload schema';",
   m_begin is not None and m_commit is not None and m_notify is not None
   and m_begin.start() < m_commit.start() < m_notify.start())
ck("KHÔNG có lệnh drop sau khi bỏ chú thích",
   re.search(r"\bdrop\s+", sql_lo) is None)
ck("KHÔNG có create trigger",
   re.search(r"\bcreate\s+trigger\b", sql_lo) is None)
ck("KHÔNG có create policy",
   re.search(r"\bcreate\s+policy\b", sql_lo) is None)
ck("KHÔNG có security invoker",
   re.search(r"\bsecurity\s+invoker\b", sql_lo) is None)

alter_stmts = re.findall(r"alter\s+table\s+[^;]+;", sql_lo)
allowed_alters = {
    "alter table public.play_testers enable row level security;",
    "alter table public.play_tester_reports enable row level security;",
}
norm_alters = {" ".join(s.split()) for s in alter_stmts}
ck("Chỉ có đúng 2 lệnh alter table (bật RLS cho play_testers và play_tester_reports)",
   len(alter_stmts) == 2 and norm_alters == allowed_alters,
   alter_stmts)

print("3. 2 bảng, ràng buộc CHECK, chỉ mục, RLS & phân quyền bảng/sequence")
ck("Có create table if not exists public.play_testers",
   re.search(r"create\s+table\s+if\s+not\s+exists\s+public\.play_testers\b", sql_lo) is not None)
ck("Bảng play_testers có check status in ('pending','added','joined','removed')",
   re.search(
       r"check\s*\(\s*status\s+in\s*\(\s*'pending'\s*,\s*'added'\s*,\s*'joined'\s*,\s*'removed'\s*\)\s*\)",
       sql_lo,
   ) is not None)
ck("Có unique index play_testers_gmail_uq trên (lower(gmail))",
   re.search(
       r"create\s+unique\s+index\s+if\s+not\s+exists\s+play_testers_gmail_uq\s+on\s+public\.play_testers\s*\(\s*lower\s*\(\s*gmail\s*\)\s*\)",
       sql_lo,
   ) is not None)
ck("Có index trên cột status của public.play_testers",
   re.search(
       r"create\s+index\s+if\s+not\s+exists\s+\w+\s+on\s+public\.play_testers\s*\(\s*status\s*\)",
       sql_lo,
   ) is not None)
ck("Thu hồi quyền bảng + sequence public.play_testers khỏi public, anon, authenticated",
   re.search(r"revoke\s+all\s+on\s+table\s+public\.play_testers\s+from\s+[^;]*\bpublic\b[^;]*\banon\b[^;]*\bauthenticated\b", sql_lo) is not None
   and re.search(r"revoke\s+all\s+on\s+sequence\s+public\.play_testers_id_seq\s+from\s+[^;]*\bpublic\b[^;]*\banon\b[^;]*\bauthenticated\b", sql_lo) is not None)
ck("Cấp select, update trên public.play_testers cho service_role",
   re.search(r"grant\s+select\s*,\s*update\s+on\s+(?:table\s+)?public\.play_testers\s+to\s+service_role\s*;", sql_lo) is not None)

ck("Có create table if not exists public.play_tester_reports",
   re.search(r"create\s+table\s+if\s+not\s+exists\s+public\.play_tester_reports\b", sql_lo) is not None)
ck("Bảng play_tester_reports có check kind in ('bug','idea','other')",
   re.search(
       r"check\s*\(\s*kind\s+in\s*\(\s*'bug'\s*,\s*'idea'\s*,\s*'other'\s*\)\s*\)",
       sql_lo,
   ) is not None)
ck("Bảng play_tester_reports có check status in ('new','seen','done')",
   re.search(
       r"check\s*\(\s*status\s+in\s*\(\s*'new'\s*,\s*'seen'\s*,\s*'done'\s*\)\s*\)",
       sql_lo,
   ) is not None)
ck("Có index (user_id, created_at desc) trên public.play_tester_reports",
   re.search(
       r"create\s+index\s+if\s+not\s+exists\s+\w+\s+on\s+public\.play_tester_reports\s*\(\s*user_id\s*,\s*created_at\s+desc\s*\)",
       sql_lo,
   ) is not None)
ck("Thu hồi quyền bảng + sequence public.play_tester_reports khỏi public, anon, authenticated",
   re.search(r"revoke\s+all\s+on\s+table\s+public\.play_tester_reports\s+from\s+[^;]*\bpublic\b[^;]*\banon\b[^;]*\bauthenticated\b", sql_lo) is not None
   and re.search(r"revoke\s+all\s+on\s+sequence\s+public\.play_tester_reports_id_seq\s+from\s+[^;]*\bpublic\b[^;]*\banon\b[^;]*\bauthenticated\b", sql_lo) is not None)

print("4. Đủ 11 hàm: security definer, set search_path và phân quyền execute")
all_funcs = (
    ("_play_tester_cfg", r"_play_tester_cfg\s*\(\s*\)"),
    ("_play_tester_progress", r"_play_tester_progress\s*\(\s*\)"),
    ("_play_tester_gift", r"_play_tester_gift\s*\(\s*\)"),
    ("play_tester_me", r"play_tester_me\s*\(\s*\)"),
    ("play_tester_join", r"play_tester_join\s*\(\s*text\s*\)"),
    ("play_tester_joined", r"play_tester_joined\s*\(\s*\)"),
    ("play_tester_report", r"play_tester_report\s*\(\s*text\s*,\s*text\s*\)"),
    ("admin_play_tester_list", r"admin_play_tester_list\s*\(\s*\)"),
    ("admin_play_tester_set", r"admin_play_tester_set\s*\(\s*bigint\s*,\s*text\s*\)"),
    ("admin_play_tester_report_set", r"admin_play_tester_report_set\s*\(\s*bigint\s*,\s*text\s*,\s*text\s*\)"),
    ("admin_play_tester_cfg", r"admin_play_tester_cfg\s*\(\s*jsonb\s*\)"),
)
func_bodies = {}
for fname, _ in all_funcs:
    hdr, body = func_block(sql, fname)
    func_bodies[fname] = body
    hdr_lo = hdr.lower()
    ck(f"Hàm public.{fname} có security definer + set search_path",
       bool(hdr)
       and re.search(r"\bsecurity\s+definer\b", hdr_lo) is not None
       and re.search(r"\bset\s+search_path\b", hdr_lo) is not None,
       hdr)

ck("play_tester_me thu hồi public và cấp execute cho anon, authenticated",
   re.search(r"revoke\s+all\s+on\s+function\s+public\.play_tester_me\s*\(\s*\)\s+from\s+public\s*;", sql_lo) is not None
   and re.search(r"grant\s+execute\s+on\s+function\s+public\.play_tester_me\s*\(\s*\)\s+to\s+anon\s*,\s*authenticated\s*;", sql_lo) is not None)

for fname, sig in all_funcs:
    if fname == "play_tester_me":
        continue
    ck(f"Hàm public.{fname} thu hồi quyền khỏi public và anon",
       re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\bpublic\b[^;]*;", sql_lo) is not None
       and re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\banon\b[^;]*;", sql_lo) is not None)

for fname, sig in all_funcs[:3]:
    ck(f"Hàm nội bộ public.{fname} thu hồi quyền khỏi authenticated và không grant",
       re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\bauthenticated\b[^;]*;", sql_lo) is not None
       and re.search(r"grant\s+execute\s+on\s+function\s+public\." + sig, sql_lo) is None)

for fname, sig in all_funcs[4:]:
    ck(f"RPC public.{fname} cấp execute cho authenticated",
       re.search(r"grant\s+execute\s+on\s+function\s+public\." + sig + r"\s+to\s+authenticated\s*;", sql_lo) is not None)

print("5. Bảo mật admin, mã lỗi, giới hạn, liên kết, cấu hình mặc định")
for fname in (
    "admin_play_tester_list",
    "admin_play_tester_set",
    "admin_play_tester_report_set",
    "admin_play_tester_cfg",
):
    body = func_bodies.get(fname, "")
    ck(f"Hàm {fname} kiểm public.is_admin() và báo 'FORBIDDEN'",
       re.search(r"\bis_admin\s*\(\s*\)", body, re.IGNORECASE) is not None and "'FORBIDDEN'" in body)

for code in (
    "AUTH", "PT_OFF", "PT_FULL", "PT_BAD_EMAIL", "PT_EMAIL_TAKEN",
    "PT_SLOW", "PT_NONE", "PT_NOT_ADDED", "PT_REMOVED", "PT_BAD",
):
    ck(f"Có mã lỗi '{code}'", f"'{code}'" in sql)

join_body = func_bodies.get("play_tester_join", "")
ck("play_tester_join có regex email hợp lệ",
   "^[a-z0-9._%+-]+@[a-z0-9.-]+\\.[a-z]{2,}$" in join_body)
ck("play_tester_join có chống đổi nhanh interval '30 seconds'",
   re.search(r"interval\s*'30\s+seconds'", join_body, re.IGNORECASE) is not None)

rep_body = func_bodies.get("play_tester_report", "")
ck("play_tester_report giới hạn 10 báo cáo / 24 giờ",
   re.search(r"interval\s*'24\s+hours'", rep_body, re.IGNORECASE) is not None
   and re.search(r">=\s*10\b", rep_body) is not None)

me_body = func_bodies.get("play_tester_me", "")
lst_body = func_bodies.get("admin_play_tester_list", "")
links = (
    "https://play.google.com/apps/testing/vn.cloudblue.app",
    "https://play.google.com/store/apps/details?id=vn.cloudblue.app",
    "https://cloudblue.vn/#thu-chplay",
)
ck("play_tester_me có đủ 3 liên kết CH Play / web đúng", all(u in me_body for u in links))
ck("admin_play_tester_list có đủ 3 liên kết CH Play / web đúng", all(u in lst_body for u in links))
ck("play_tester_me và admin_play_tester_list đều trả 'v', 113",
   re.search(r"'v'\s*,\s*113\b", me_body) is not None
   and re.search(r"'v'\s*,\s*113\b", lst_body) is not None)
ck("play_tester_me lọc play_tester_reports theo auth.uid()",
   re.search(r"from\s+public\.play_tester_reports\b[^;]*\buser_id\s*=\s*auth\.uid\s*\(\s*\)", me_body, re.IGNORECASE | re.DOTALL) is not None)
ck("admin_play_tester_cfg ghi settings.data bằng jsonb_set(..., '{play_tester}', ...)",
   re.search(r"jsonb_set\s*\([^;]*'\{play_tester\}'", func_bodies.get("admin_play_tester_cfg", ""), re.IGNORECASE) is not None)
ck('Có mốc "play_tester_v": 113',
   re.search(r'"play_tester_v"\s*:\s*113\b', sql_lo) is not None)
ck('Mặc định {"on": true, "cap": 100} chỉ đặt khi play_tester chưa là object',
   re.search(r"jsonb_typeof\s*\([^)]*->\s*'play_tester'\s*\)\s*=\s*'object'", sql_lo) is not None
   and re.search(r'"on"\s*:\s*true\s*,\s*"cap"\s*:\s*100\b', sql_lo) is not None)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
ck("SQL v113 không lộ email thật hay địa chỉ IP",
   not EMAIL_RE.findall(sql_raw) and not IPV4_RE.findall(sql_raw),
   (EMAIL_RE.findall(sql_raw), IPV4_RE.findall(sql_raw)))

print("6. Tệp kiểm thử SQL v113 (cloudblue-v113-kiem-thu.sql)")
tsql_raw = rd(TEST_V113_PATH)
tsql = strip_sql_comments(tsql_raw)
tsql_lo = tsql.lower()
ck("Tệp kiểm v113 có begin;, kết thúc bằng rollback; và KHÔNG có commit;",
   re.search(r"\bbegin\s*;", tsql_lo) is not None
   and re.search(r"\brollback\s*;\s*$", tsql_lo) is not None
   and re.search(r"\bcommit\s*;", tsql_lo) is None)
ck("Tệp kiểm v113 có 'aal', 'aal2' cho phiên admin",
   re.search(r"'aal'\s*,\s*'aal2'", tsql_lo) is not None)
ck("Tệp kiểm v113 có câu TAT CA CAC CA DEU DAT",
   "TAT CA CAC CA DEU DAT" in tsql)
ck("Tệp kiểm v113 chỉ dùng email giả @example.com (không lộ email thật)",
   all(em.lower().endswith("@example.com") for em in EMAIL_RE.findall(tsql_raw)),
   EMAIL_RE.findall(tsql_raw))

print("7. Workflow .github/workflows/app-check.yml")
wf = rd(WF_CHK_PATH)
ck("app-check.yml có dòng chạy test_play_tester_sql.py",
   re.search(
       r"python \.\.\\\.github\\app-check\\test_play_tester_sql\.py \.\.\s*\n\s*if \(\$LASTEXITCODE -ne 0\) \{ exit 1 \}",
       wf,
   ) is not None)
ck("app-check.yml có dòng chạy test_play_tester_web.py",
   "if (Test-Path ..\\.github\\app-check\\test_play_tester_web.py) { python ..\\.github\\app-check\\test_play_tester_web.py ..; if ($LASTEXITCODE -ne 0) { exit 1 } }" in wf)

print(f"\n{PASS} đạt / {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)
