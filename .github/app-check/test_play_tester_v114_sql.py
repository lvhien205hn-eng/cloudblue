# -*- coding: utf-8 -*-
"""Kiểm tĩnh SQL v114 (duyệt người thử CH Play #48 + máy theo dõi đa máy #49) + tệp kiểm thử + app-check.yml.
   Chạy:  python .github/app-check/test_play_tester_v114_sql.py [thư mục gốc repo]"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SUPA = os.path.join(ROOT, "blueroblox-site", "supabase")

SQL_V114_PATH = os.path.join(SUPA, "cloudblue-v114-duyet-nguoi-thu.sql")
TEST_V114_PATH = os.path.join(SUPA, "cloudblue-v114-kiem-thu.sql")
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


print("1. Tệp SQL v114 và tệp kiểm thử tồn tại")
ck("Có cloudblue-v114-duyet-nguoi-thu.sql", os.path.isfile(SQL_V114_PATH), SQL_V114_PATH)
ck("Có cloudblue-v114-kiem-thu.sql", os.path.isfile(TEST_V114_PATH), TEST_V114_PATH)

sql_raw = rd(SQL_V114_PATH)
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

print("3. Ràng buộc play_testers & 2 bảng mới (#49)")
ck("Cập nhật ràng buộc play_testers_status_check thêm 'review'",
   re.search(r"alter\s+table\s+public\.play_testers\s+drop\s+constraint\s+if\s+exists\s+play_testers_status_check\s*;", sql_lo) is not None
   and re.search(
       r"alter\s+table\s+public\.play_testers\s+add\s+constraint\s+play_testers_status_check\s+check\s*\(\s*status\s+in\s*\(\s*'review'\s*,\s*'pending'\s*,\s*'added'\s*,\s*'joined'\s*,\s*'removed'\s*\)\s*\)",
       sql_lo,
   ) is not None)

for tbl in ("play_track_hosts", "play_track_notes"):
    ck(f"Có create table if not exists public.{tbl} + bật RLS",
       re.search(rf"create\s+table\s+if\s+not\s+exists\s+public\.{tbl}\b", sql_lo) is not None
       and re.search(rf"alter\s+table\s+public\.{tbl}\s+enable\s+row\s+level\s+security\s*;", sql_lo) is not None)
    ck(f"Bảng public.{tbl} thu hồi quyền public/anon/authenticated và cấp service_role",
       re.search(rf"revoke\s+all\s+on\s+table\s+public\.{tbl}\s+from\s+[^;]*\bpublic\b[^;]*\banon\b[^;]*\bauthenticated\b", sql_lo) is not None
       and re.search(rf"grant\s+all\s+on\s+table\s+public\.{tbl}\s+to\s+service_role\s*;", sql_lo) is not None)

m_hosts = re.search(r"create\s+table\s+if\s+not\s+exists\s+public\.play_track_hosts\b", sql_lo)
m_list = re.search(r"create\s+or\s+replace\s+function\s+public\.admin_play_tester_list\s*\(", sql_lo)
ck("Bảng play_track_hosts được tạo TRƯỚC hàm admin_play_tester_list()",
   m_hosts is not None and m_list is not None and m_hosts.start() < m_list.start())

print("4. Đủ 10 hàm v114: security definer, set search_path và phân quyền execute")
all_funcs = (
    ("_play_tester_topup", r"_play_tester_topup\s*\(\s*uuid\s*\)", "internal"),
    ("_play_tester_cfg", r"_play_tester_cfg\s*\(\s*\)", "internal"),
    ("play_tester_me", r"play_tester_me\s*\(\s*\)", "public_rpc"),
    ("play_tester_join", r"play_tester_join\s*\(\s*text\s*\)", "auth_rpc"),
    ("admin_play_tester_list", r"admin_play_tester_list\s*\(\s*\)", "admin_rpc"),
    ("admin_play_tester_approve", r"admin_play_tester_approve\s*\(\s*bigint\[\]\s*\)", "admin_rpc"),
    ("admin_play_tester_set", r"admin_play_tester_set\s*\(\s*bigint\s*,\s*text\s*\)", "admin_rpc"),
    ("admin_play_tester_cfg", r"admin_play_tester_cfg\s*\(\s*jsonb\s*\)", "admin_rpc"),
    ("play_track_note_once", r"play_track_note_once\s*\(\s*text\s*\)", "service_rpc"),
    ("play_track_runner_set", r"play_track_runner_set\s*\(\s*text\s*,\s*text\s*,\s*text\s*\)", "service_rpc"),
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
    if kind == "internal":
        ck(f"Hàm nội bộ {fname} thu hồi quyền public/anon/authenticated và không grant",
           re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\bpublic\b", sql_lo) is not None
           and re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\banon\b[^;]*\bauthenticated\b", sql_lo) is not None
           and re.search(r"grant\s+execute\s+on\s+function\s+public\." + sig, sql_lo) is None)
    elif kind == "public_rpc":
        ck(f"RPC {fname} thu hồi public và cấp execute cho anon, authenticated",
           re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+public\s*;", sql_lo) is not None
           and re.search(r"grant\s+execute\s+on\s+function\s+public\." + sig + r"\s+to\s+anon\s*,\s*authenticated\s*;", sql_lo) is not None)
    elif kind in ("auth_rpc", "admin_rpc"):
        ck(f"RPC {fname} thu hồi public/anon và cấp execute cho authenticated",
           re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\bpublic\b", sql_lo) is not None
           and re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\banon\b", sql_lo) is not None
           and re.search(r"grant\s+execute\s+on\s+function\s+public\." + sig + r"\s+to\s+authenticated\s*;", sql_lo) is not None)
    elif kind == "service_rpc":
        ck(f"Hàm {fname} thu hồi public/anon/authenticated và chỉ cấp service_role",
           re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\bpublic\b", sql_lo) is not None
           and re.search(r"revoke\s+all\s+on\s+function\s+public\." + sig + r"\s+from\s+[^;]*\banon\b[^;]*\bauthenticated\b", sql_lo) is not None
           and re.search(r"grant\s+execute\s+on\s+function\s+public\." + sig + r"\s+to\s+service_role\s*;", sql_lo) is not None)

for untouched in (
    "play_tester_joined",
    "play_tester_report",
    "admin_play_tester_report_set",
    "_play_tester_progress",
    "_play_tester_gift",
):
    ck(f"Không đụng hàm v113 public.{untouched}",
       re.search(rf"create\s+or\s+replace\s+function\s+public\.{untouched}\s*\(", sql_lo) is None)

print("5. Chi tiết nghiệp vụ #48 + #49")
for fname in (
    "admin_play_tester_list",
    "admin_play_tester_approve",
    "admin_play_tester_set",
    "admin_play_tester_cfg",
):
    body = func_bodies.get(fname, "")
    ck(f"Hàm {fname} kiểm public.is_admin() và báo 'FORBIDDEN'",
       re.search(r"\bis_admin\s*\(\s*\)", body, re.IGNORECASE) is not None and "'FORBIDDEN'" in body)

me_body = func_bodies.get("play_tester_me", "")
ck("play_tester_me trả v=114, approve, min_topup, my_topup",
   re.search(r"'v'\s*,\s*114\b", me_body) is not None
   and "'approve'" in me_body
   and "'min_topup'" in me_body
   and "'my_topup'" in me_body)

join_body = func_bodies.get("play_tester_join", "")
p_bad = join_body.find("'PT_BAD_EMAIL'")
p_low = join_body.find("'PT_LOW_TOPUP'")
p_taken = join_body.find("'PT_EMAIL_TAKEN'")
ck("play_tester_join kiểm PT_LOW_TOPUP sau PT_BAD_EMAIL và trước PT_EMAIL_TAKEN",
   p_bad >= 0 and p_low > p_bad and p_taken > p_low)
ck("play_tester_join gán trạng thái review khi approve=true, pending khi false",
   "'review'" in join_body and "'pending'" in join_body)

lst_body = func_bodies.get("admin_play_tester_list", "")
ck("admin_play_tester_list trả v=114, topup, counts.review, added_n, hosts và xếp review lên đầu",
   re.search(r"'v'\s*,\s*114\b", lst_body) is not None
   and "'topup'" in lst_body
   and "'review'" in lst_body
   and "'added_n'" in lst_body
   and "'hosts'" in lst_body
   and len(re.findall(r"case\s+when\s+[tx]\.status\s*=\s*'review'\s+then\s+0\s+else\s+1\s+end", lst_body, re.IGNORECASE)) >= 4)

app_body = func_bodies.get("admin_play_tester_approve", "")
ck("admin_play_tester_approve kiểm 1..500 -> PT_BAD và cập nhật status='pending' where status='review'",
   "500" in app_body and "'PT_BAD'" in app_body
   and re.search(r"status\s*=\s*'pending'", app_body, re.IGNORECASE) is not None
   and re.search(r"status\s*=\s*'review'", app_body, re.IGNORECASE) is not None
   and "'approved'" in app_body)

set_body = func_bodies.get("admin_play_tester_set", "")
ck("admin_play_tester_set chấp nhận 'review'",
   "'review'" in set_body and "'PT_BAD'" in set_body)

cfg_body = func_bodies.get("admin_play_tester_cfg", "")
ck("admin_play_tester_cfg kiểm approve, min_topup (10000000), runner, next_runner, handover_after (50)",
   all(k in cfg_body for k in ("'approve'", "'min_topup'", "'runner'", "'next_runner'", "'handover_after'", "10000000", "50")))
ck("admin_play_tester_cfg đẩy dòng review sang pending khi tắt approve",
   re.search(r"update\s+public\.play_testers\b[^;]*status\s*=\s*'pending'[^;]*where\s+status\s*=\s*'review'", cfg_body, re.IGNORECASE | re.DOTALL) is not None)

note_body = func_bodies.get("play_track_note_once", "")
ck("play_track_note_once dọn khoá ngoài m:% quá 30 ngày và on conflict do nothing",
   "m:%" in note_body and "30 days" in note_body.lower()
   and re.search(r"on\s+conflict\s*\(\s*k\s*\)\s+do\s+nothing", note_body, re.IGNORECASE) is not None)

run_body = func_bodies.get("play_track_runner_set", "")
ck("play_track_runner_set khoá dòng settings (for update) và kiểm is distinct from",
   re.search(r"\bfor\s+update\b", run_body, re.IGNORECASE) is not None
   and re.search(r"\bis\s+distinct\s+from\b", run_body, re.IGNORECASE) is not None
   and "'switched_at'" in run_body)

ck("Settings đặt play_tester_v = 114 và dùng toán tử || giữ khoá đã có",
   re.search(r"'play_tester_v'\s*,\s*114\b", sql_lo) is not None
   and "'handover_after'" in sql_lo)
ck("Chuyển dòng pending -> review ở cuối tệp có điều kiện approve = true",
   re.search(r"update\s+public\.play_testers\b[^;]*status\s*=\s*'review'[^;]*where\s+status\s*=\s*'pending'[^;]*approve", sql_lo, re.DOTALL) is not None)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
HOST_LEAK_RE = re.compile(r"\b(win90|win91|h1)\b", re.IGNORECASE)
ck("SQL v114 không lộ email thật, IP hay tên máy thật",
   not EMAIL_RE.findall(sql_raw) and not IPV4_RE.findall(sql_raw) and not HOST_LEAK_RE.findall(sql_raw),
   (EMAIL_RE.findall(sql_raw), IPV4_RE.findall(sql_raw), HOST_LEAK_RE.findall(sql_raw)))

print("6. Tệp kiểm thử SQL v114 (cloudblue-v114-kiem-thu.sql)")
tsql_raw = rd(TEST_V114_PATH)
tsql = strip_sql_comments(tsql_raw)
tsql_lo = tsql.lower()
ck("Tệp kiểm v114 có begin;, kết thúc bằng rollback; và KHÔNG có commit;",
   re.search(r"\bbegin\s*;", tsql_lo) is not None
   and re.search(r"\brollback\s*;\s*$", tsql_lo) is not None
   and re.search(r"\bcommit\s*;", tsql_lo) is None)
ck("Tệp kiểm v114 có 'aal', 'aal2' cho phiên admin",
   re.search(r"'aal'\s*,\s*'aal2'", tsql_lo) is not None)
ck("Tệp kiểm v114 có câu TAT CA CAC CA DEU DAT",
   "TAT CA CAC CA DEU DAT" in tsql)
ck("Tệp kiểm v114 phủ các ca chính (PT_LOW_TOPUP, approve, check_violation, note_once, runner_set)",
   all(tok in tsql for tok in (
       "PT_LOW_TOPUP", "admin_play_tester_approve", "check_violation",
       "play_track_note_once", "play_track_runner_set", "FORBIDDEN", "PT_BAD",
   )))
ck("Tệp kiểm v114 chỉ dùng email giả @example.com và không lộ IP/tên máy thật",
   all(em.lower().endswith("@example.com") for em in EMAIL_RE.findall(tsql_raw))
   and not IPV4_RE.findall(tsql_raw)
   and not HOST_LEAK_RE.findall(tsql_raw),
   (EMAIL_RE.findall(tsql_raw), IPV4_RE.findall(tsql_raw), HOST_LEAK_RE.findall(tsql_raw)))

print("7. Workflow .github/workflows/app-check.yml")
wf = rd(WF_CHK_PATH)
ck("app-check.yml có dòng chạy test_play_tester_v114_sql.py",
   "test_play_tester_v114_sql.py" in wf)

print(f"\n{PASS} đạt / {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)
