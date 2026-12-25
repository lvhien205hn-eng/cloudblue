# -*- coding: utf-8 -*-
"""25/12 — Kiểm tĩnh SQL v120 (#67): cấm người thử CH Play (bảng play_tester_bans + 2 trigger + web PT_BANNED).
   Chạy:  python .github/app-check/test_play_ban_sql.py [thư mục gốc repo]"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SUPA = os.path.join(ROOT, "blueroblox-site", "supabase")
SQL_PATH = os.path.join(SUPA, "cloudblue-v120-cam-nguoi-thu.sql")
TEST_PATH = os.path.join(SUPA, "cloudblue-v120-kiem-thu.sql")
IDX_PATH = os.path.join(ROOT, "blueroblox-site", "index.html")

PASS = 0
FAIL = 0


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  OK ", name)
    else:
        FAIL += 1
        print("  LỖI", name, "→", str(detail)[:300])


def raw(path):
    if not os.path.isfile(path):
        return b""
    with open(path, "rb") as f:
        return f.read()


def code_only(sql_txt):
    """Bỏ chú thích « -- … » để chỉ kiểm phần lệnh SQL hoạt động."""
    return "\n".join(re.sub(r"--[^\n]*", "", line) for line in sql_txt.splitlines())


def extract_fn(sql_code, fname):
    m = re.search(
        r"create\s+or\s+replace\s+function\s+public\."
        + re.escape(fname)
        + r"\s*\(([^)]*)\)(.*?)\$function\$(.*?)\$function\$",
        sql_code,
        re.I | re.S,
    )
    return (m.group(1), m.group(2), m.group(3)) if m else ("", "", "")


b_sql = raw(SQL_PATH)
b_test = raw(TEST_PATH)
b_idx = raw(IDX_PATH)

sql = b_sql.decode("utf-8", "replace").replace("\r\n", "\n")
test = b_test.decode("utf-8", "replace").replace("\r\n", "\n")
idx = b_idx.decode("utf-8", "replace").replace("\r\n", "\n")

code = code_only(sql)
low = code.lower()
tcode = code_only(test)
tlow = tcode.lower()

print("1. Tệp & định dạng CRLF")
ck("Có cloudblue-v120-cam-nguoi-thu.sql", bool(b_sql), SQL_PATH)
ck("Có cloudblue-v120-kiem-thu.sql", bool(b_test), TEST_PATH)
for nm, b in (("v120", b_sql), ("v120 kiểm thử", b_test)):
    ck(nm + ": UTF-8 không BOM", bool(b) and not b.startswith(b"\xef\xbb\xbf"))
    bare_lf = len(re.findall(rb"(?<!\r)\n", b))
    has_crlf = b"\r\n" in b
    ck(nm + ": dùng CRLF, không có LF trần", bool(b) and has_crlf and bare_lf == 0, f"bare_lf={bare_lf}")

print("2. Chú thích đầu file, giao dịch & reload schema")
hdr_txt = "\n".join(sql.splitlines()[:45])
ck("Chú thích đầu file ghi đủ Mục đích, Kiểm sau khi chạy, Gỡ hẳn",
   "Mục đích" in hdr_txt and "Kiểm sau khi chạy" in hdr_txt and "Gỡ" in hdr_txt)
ck("Có begin; … commit;",
   bool(re.search(r"^\s*begin\s*;", code, re.I | re.M))
   and bool(re.search(r"^\s*commit\s*;", code, re.I | re.M)))
ck("Có notify pgrst, 'reload schema';",
   bool(re.search(r"notify\s+pgrst\s*,\s*'reload schema'\s*;", code, re.I)))

print("3. Bảng public.play_tester_bans, RLS & phân quyền")
ck("Tạo bảng public.play_tester_bans(user_id uuid primary key, note text not null default '', at timestamptz not null default now())",
   bool(re.search(
       r"create\s+table\s+if\s+not\s+exists\s+public\.play_tester_bans\s*\("
       r"[^;]*user_id\s+uuid\s+primary\s+key"
       r"[^;]*note\s+text\s+not\s+null\s+default\s+''"
       r"[^;]*at\s+timestamptz\s+not\s+null\s+default\s+now\s*\(\s*\)",
       code, re.I | re.S)))
ck("Bật RLS trên public.play_tester_bans và KHÔNG tạo policy nào",
   bool(re.search(r"alter\s+table\s+public\.play_tester_bans\s+enable\s+row\s+level\s+security\s*;", code, re.I))
   and not re.search(r"\bcreate\s+policy\b", low))
ck("Thu hồi toàn bộ quyền bảng play_tester_bans khỏi public, anon, authenticated",
   bool(re.search(
       r"revoke\s+all\s+on\s+table\s+public\.play_tester_bans\s+from\s+public\s*,\s*anon\s*,\s*authenticated\s*;",
       code, re.I)))

print("4. Hàm _play_tester_ban_guard & trigger zz_play_tester_ban")
g1_args, g1_hdr, g1_body = extract_fn(code, "_play_tester_ban_guard")
g1_low = g1_body.lower()
ck("Có public._play_tester_ban_guard() returns trigger language plpgsql",
   bool(g1_hdr and g1_body) and not g1_args.strip()
   and bool(re.search(r"returns\s+trigger\b", g1_hdr, re.I))
   and bool(re.search(r"language\s+plpgsql\b", g1_hdr, re.I)))
ck("_play_tester_ban_guard: security definer + set search_path = public, pg_temp + revoke",
   bool(re.search(r"\bsecurity\s+definer\b", g1_hdr, re.I))
   and bool(re.search(r"set\s+search_path\s*=\s*public\s*,\s*pg_temp\b", g1_hdr, re.I))
   and bool(re.search(
       r"revoke\s+all\s+on\s+function\s+public\._play_tester_ban_guard\s*\(\s*\)\s+from\s+public\s*,\s*anon\s*,\s*authenticated\s*;",
       code, re.I)))
ck("_play_tester_ban_guard: kiểm new.status is distinct from 'removed' + play_tester_bans → PT_BANNED",
   "new.status is distinct from 'removed'" in g1_low
   and "public.play_tester_bans" in g1_low
   and "'PT_BANNED'" in g1_body)
ck("Trigger zz_play_tester_ban BEFORE INSERT OR UPDATE ON public.play_testers",
   bool(re.search(r"drop\s+trigger\s+if\s+exists\s+zz_play_tester_ban\s+on\s+public\.play_testers\s*;", code, re.I))
   and bool(re.search(
       r"create\s+trigger\s+zz_play_tester_ban\s+before\s+insert\s+or\s+update\s+on\s+public\.play_testers\s+for\s+each\s+row\s+execute\s+function\s+public\._play_tester_ban_guard\s*\(\s*\)\s*;",
       code, re.I)))

print("5. Hàm _play_trial_ban_guard & trigger zz_play_trial_ban")
g2_args, g2_hdr, g2_body = extract_fn(code, "_play_trial_ban_guard")
g2_low = g2_body.lower()
ck("Có public._play_trial_ban_guard() returns trigger language plpgsql",
   bool(g2_hdr and g2_body) and not g2_args.strip()
   and bool(re.search(r"returns\s+trigger\b", g2_hdr, re.I))
   and bool(re.search(r"language\s+plpgsql\b", g2_hdr, re.I)))
ck("_play_trial_ban_guard: security definer + set search_path = public, pg_temp + revoke",
   bool(re.search(r"\bsecurity\s+definer\b", g2_hdr, re.I))
   and bool(re.search(r"set\s+search_path\s*=\s*public\s*,\s*pg_temp\b", g2_hdr, re.I))
   and bool(re.search(
       r"revoke\s+all\s+on\s+function\s+public\._play_trial_ban_guard\s*\(\s*\)\s+from\s+public\s*,\s*anon\s*,\s*authenticated\s*;",
       code, re.I)))
ck("_play_trial_ban_guard: kiểm play_tester_bans → TRIAL_USED",
   "public.play_tester_bans" in g2_low and "'TRIAL_USED'" in g2_body)
ck("Trigger zz_play_trial_ban BEFORE INSERT ON public.play_trials (chạy trước zz_play_trial_steps)",
   "zz_play_trial_ban" < "zz_play_trial_steps"
   and bool(re.search(r"drop\s+trigger\s+if\s+exists\s+zz_play_trial_ban\s+on\s+public\.play_trials\s*;", code, re.I))
   and bool(re.search(
       r"create\s+trigger\s+zz_play_trial_ban\s+before\s+insert\s+on\s+public\.play_trials\s+for\s+each\s+row\s+execute\s+function\s+public\._play_trial_ban_guard\s*\(\s*\)\s*;",
       code, re.I)))

print("6. Dấu phiên bản, phạm vi & an toàn repo công khai")
ck("Ghi dấu phiên bản play_ban_v = 120 vào public.settings (id = 1)",
   bool(re.search(r"update\s+public\.settings\b[^;]*'play_ban_v'\s*,\s*120\b[^;]*where\s+id\s*=\s*1\s*;", code, re.I | re.S)))
declared_fns = re.findall(r"create\s+or\s+replace\s+function\s+public\.([a-z0-9_]+)\s*\(", low)
ck("Chỉ create or replace đúng 2 hàm mới (_play_tester_ban_guard, _play_trial_ban_guard)",
   len(declared_fns) == 2 and set(declared_fns) == {"_play_tester_ban_guard", "_play_trial_ban_guard"},
   declared_fns)
ck("KHÔNG có drop function / drop table / delete from trong v120",
   not re.search(r"\bdrop\s+function\b|\bdrop\s+table\b|\bdelete\s+from\b", low))

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
PATH_RE = re.compile(r"(?i)[A-Z]:\\(?:Users|tmp|du lieu)")
bad_test_emails = [e for e in EMAIL_RE.findall(test) if not e.lower().endswith("@example.com")]
ck("2 file SQL KHÔNG lộ email thật / IPv4 / đường dẫn máy thật",
   not EMAIL_RE.search(sql) and not IPV4_RE.search(sql) and not PATH_RE.search(sql)
   and not bad_test_emails and not IPV4_RE.search(test) and not PATH_RE.search(test))

print("7. Bài kiểm cloudblue-v120-kiem-thu.sql")
ck("Bài kiểm là khối do $$ … $$; không có commit;",
   bool(re.search(r"\bdo\s+\$\$", tlow)) and not re.search(r"\bcommit\s*;", tlow))
ck("Bài kiểm hoàn tác từng ca bằng P9999 và kết thúc bằng raise exception 'KETQUA %', r;",
   "P9999" in tcode and bool(re.search(r"raise\s+exception\s+'KETQUA %'\s*,\s*r\s*;", tcode, re.I)))
ck("Bài kiểm chỉ chọn user thường (role <> 'admin')",
   bool(re.search(r"role[^=<>]*<>\s*'admin'", tlow)))
for k in (
    "v",
    "trigger_tester",
    "trigger_trial",
    "a_ban_insert_review",
    "b_ban_update_pending",
    "c_ban_doi_gmail_removed",
    "d_khong_ban_insert_review",
    "e_ban_play_trials",
):
    ck("Bài kiểm có ca " + k, ("'" + k + "'" in tcode) or ('"' + k + '"' in tcode))

print("8. Web blueroblox-site/index.html (khối CBPT)")
m_ec = re.search(r"const\s+ERR_CODES\s*=\s*\[([^\]]+)\]", idx)
ck('ERR_CODES trong index.html có "PT_BANNED"', bool(m_ec and '"PT_BANNED"' in m_ec.group(1)))
ck("errText trong index.html có thông báo PT_BANNED (VI + EN)",
   'PT_BANNED: L("Tài khoản này không được tham gia thử CH Play.", "This account cannot join the CH Play test.")' in idx)
bare_lf_idx = len(re.findall(rb"(?<!\r)\n", b_idx))
ck("index.html giữ nguyên CRLF", bool(b_idx) and bare_lf_idx == 0, f"bare_lf={bare_lf_idx}")

print()
print(f"{PASS}/{PASS + FAIL} đạt")
sys.exit(1 if FAIL else 0)
