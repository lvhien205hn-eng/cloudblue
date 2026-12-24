# -*- coding: utf-8 -*-
"""Gói Q2 · #42 · Kiểm tĩnh SQL v111 (chỉ thêm mới) + trang quản lý riêng chplay.html + web đang chạy không bị đụng.
   Chạy:  python .github/app-check/test_play_trial_sql.py [thư mục gốc repo]"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SUPA = os.path.join(ROOT, "blueroblox-site", "supabase")

SQL_V111_PATH = os.path.join(SUPA, "cloudblue-v111-dung-thu-ch-play.sql")
TEST_V111_PATH = os.path.join(SUPA, "cloudblue-v111-kiem-thu.sql")
SQL_V110_PATH = os.path.join(SUPA, "cloudblue-v110-dung-thu-ch-play.sql")
TEST_V110_PATH = os.path.join(SUPA, "cloudblue-v110-kiem-thu.sql")
CHPLAY_PATH = os.path.join(ROOT, "blueroblox-site", "chplay.html")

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
    return "\n".join(re.sub(r"--[^\n]*", "", line) for line in sql.splitlines())


def func_header(sql_clean, fname):
    m = re.search(
        r"create\s+or\s+replace\s+function\s+public\." + re.escape(fname) + r"\s*\([^)]*\)(.*?)\$function\$",
        sql_clean,
        re.IGNORECASE | re.DOTALL,
    )
    return m.group(1) if m else ""


print("1. Tệp SQL v111 tồn tại và không còn 2 tệp v110")
ck("Có cloudblue-v111-dung-thu-ch-play.sql", os.path.isfile(SQL_V111_PATH), SQL_V111_PATH)
ck("Có cloudblue-v111-kiem-thu.sql", os.path.isfile(TEST_V111_PATH), TEST_V111_PATH)
ck("KHÔNG còn cloudblue-v110-dung-thu-ch-play.sql", not os.path.exists(SQL_V110_PATH), SQL_V110_PATH)
ck("KHÔNG còn cloudblue-v110-kiem-thu.sql", not os.path.exists(TEST_V110_PATH), TEST_V110_PATH)

sql_raw = rd(SQL_V111_PATH)
sql = strip_sql_comments(sql_raw)
sql_lo = sql.lower()

print("2. SQL v111 — bảng play_trials, RLS, không sửa bảng có sẵn")
ck("Có create table if not exists public.play_trials",
   re.search(r"create\s+table\s+if\s+not\s+exists\s+public\.play_trials\b", sql_lo) is not None)
ck("Có alter table public.play_trials enable row level security",
   re.search(r"alter\s+table\s+public\.play_trials\s+enable\s+row\s+level\s+security\b", sql_lo) is not None)
ck("KHÔNG có create policy",
   re.search(r"\bcreate\s+policy\b", sql_lo) is None)
ck("Thu hồi quyền bảng public.play_trials khỏi anon, authenticated",
   re.search(r"revoke\s+all\s+on\s+table\s+public\.play_trials\s+from\s+[^;]*\banon\b[^;]*\bauthenticated\b", sql_lo) is not None)
ck("Thu hồi quyền sequence public.play_trials_id_seq khỏi anon, authenticated",
   re.search(r"revoke\s+all\s+on\s+sequence\s+public\.play_trials_id_seq\s+from\s+[^;]*\banon\b[^;]*\bauthenticated\b", sql_lo) is not None)
ck("KHÔNG có alter table public.cloud_phones",
   re.search(r"alter\s+table\s+(public\.)?cloud_phones\b", sql_lo) is None)

alter_stmts = re.findall(r"alter\s+table\s+[^;]+;", sql_lo)
ck("Chỉ có đúng 1 lệnh alter table (bật RLS cho public.play_trials)",
   len(alter_stmts) == 1 and "public.play_trials" in alter_stmts[0] and "enable row level security" in alter_stmts[0],
   alter_stmts)

ins_m = re.search(r"insert\s+into\s+(?:public\.)?cloud_phones\s*\(([^)]+)\)", sql_lo, re.DOTALL)
ck("Câu insert into cloud_phones(...) tồn tại và KHÔNG chứa cột play_trial",
   ins_m is not None and "play_trial" not in ins_m.group(1),
   ins_m.group(1) if ins_m else "không thấy insert into cloud_phones")

print("3. SQL v111 — khoá xếp hàng, mã lỗi, header, không trừ tiền")
ck("Có pg_advisory_xact_lock", "pg_advisory_xact_lock" in sql_lo)
for code in ("TRIAL_OFF", "TRIAL_USED", "TRIAL_DEVICE_USED", "TRIAL_FULL",
             "TRIAL_PLAY_ONLY", "TRIAL_NO_DEVICE", "TRIAL_TOPUP", "TRIAL_BAD", "FORBIDDEN"):
    ck(f"Có mã lỗi '{code}'", f"'{code}'" in sql)
ck("Có kiểm header x-cb-pkg, vn.cloudblue.app, x-cb-dev",
   all(x in sql for x in ("x-cb-pkg", "vn.cloudblue.app", "x-cb-dev")))
ck("KHÔNG có update profiles set balance",
   re.search(r"update\s+(?:public\.)?profiles\s+set\s+[^;]*\bbalance\b", sql_lo) is None)

print("4. SQL v111 — đủ 6 hàm security definer, phân quyền, cấu hình & giao dịch")
all_funcs = (
    "_play_trial_cfg",
    "_play_trial_hdr",
    "play_trial_status",
    "cloudphone_play_trial",
    "admin_play_trial_list",
    "admin_play_trial_set",
)
for fn in all_funcs:
    hdr = func_header(sql, fn)
    ck(f"Hàm public.{fn} tồn tại và có security definer",
       bool(hdr) and re.search(r"\bsecurity\s+definer\b", hdr, re.IGNORECASE) is not None,
       hdr)

grant_stmts = re.findall(r"\bgrant\b[^;]*;", sql_lo)
ck("KHÔNG câu grant nào cấp quyền cho anon",
   len(grant_stmts) > 0 and all(re.search(r"\banon\b", g) is None for g in grant_stmts),
   grant_stmts)

pub_rpcs = (
    ("play_trial_status", r"play_trial_status\s*\(\s*\)"),
    ("cloudphone_play_trial", r"cloudphone_play_trial\s*\(\s*text\s*\)"),
    ("admin_play_trial_list", r"admin_play_trial_list\s*\(\s*\)"),
    ("admin_play_trial_set", r"admin_play_trial_set\s*\(\s*jsonb\s*\)"),
)
for label, sig in pub_rpcs:
    ck(f"Grant execute public.{label} cho authenticated",
       re.search(r"grant\s+execute\s+on\s+function\s+public\." + sig + r"\s+to\s+authenticated\s*;", sql_lo) is not None)

ck('Mặc định cấu hình có "on": false', re.search(r'"on"\s*:\s*false', sql_lo) is not None)
ck("Có play_trial_v đi với 111", re.search(r'"play_trial_v"\s*:\s*111\b', sql_lo) is not None)
ck("KHÔNG còn chuỗi 110 trong SQL (đã bỏ chú thích)", "110" not in sql)
ck("Có jsonb_set( với {play_trial}",
   re.search(r"jsonb_set\s*\([^;]*'\{play_trial\}'", sql_lo) is not None)
ck("Có begin; + commit; + notify pgrst",
   re.search(r"\bbegin\s*;", sql_lo) is not None
   and re.search(r"\bcommit\s*;", sql_lo) is not None
   and re.search(r"\bnotify\s+pgrst\b", sql_lo) is not None)

print("5. Tệp kiểm thử SQL v111 (cloudblue-v111-kiem-thu.sql)")
tsql_raw = rd(TEST_V111_PATH)
tsql = strip_sql_comments(tsql_raw)
tsql_lo = tsql.lower()
ck("Tệp kiểm v111 có begin; và rollback;, KHÔNG có commit;",
   re.search(r"\bbegin\s*;", tsql_lo) is not None
   and re.search(r"\brollback\s*;", tsql_lo) is not None
   and re.search(r"\bcommit\s*;", tsql_lo) is None)
ck("Tệp kiểm v111 có đủ các mã lỗi và admin_play_trial_set",
   all(x in tsql for x in (
       "TRIAL_OFF", "TRIAL_USED", "TRIAL_DEVICE_USED", "TRIAL_FULL",
       "TRIAL_PLAY_ONLY", "TRIAL_NO_DEVICE", "FORBIDDEN", "admin_play_trial_set"
   )))
ck("Tệp kiểm v111 KHÔNG còn chuỗi 110", "110" not in tsql)

print("6. Web đang chạy không bị đụng")
forbidden_web = ("ptr-box", "play_trial", "admin_play_trial", "cloudphone_play_trial")
live_pages = (
    "blueroblox-site/index.html",
    "blueroblox-site/play.html",
    "index.html",
    "windows/index.html",
)
for rel in live_pages:
    p = os.path.join(ROOT, *rel.split("/"))
    txt = rd(p)
    hits = [tok for tok in forbidden_web if tok in txt]
    ck(f"{rel} tồn tại và KHÔNG chứa mã play_trial",
       os.path.isfile(p) and not hits,
       f"missing={not os.path.isfile(p)} hits={hits}")

print("7. Trang quản lý riêng blueroblox-site/chplay.html")
chp = rd(CHPLAY_PATH)
ck("blueroblox-site/chplay.html tồn tại", os.path.isfile(CHPLAY_PATH), CHPLAY_PATH)
ck("chplay.html có meta noindex", "noindex" in chp.lower())

bad_chp = (
    "<script src",
    '<link rel="stylesheet"',
    "refresh_token",
    "setItem",
    "removeItem",
    "innerHTML",
    "insertAdjacentHTML",
    "document.write",
    "eval(",
)
bad_hits = [tok for tok in bad_chp if tok.lower() in chp.lower()]
ck("chplay.html KHÔNG chứa thẻ ngoài / refresh_token / ghi storage / sink HTML nguy hiểm",
   not bad_hits, bad_hits)

req_chp = (
    "sb-nprftgodswlpzomcttal-auth-token",
    "admin_play_trial_list",
    "admin_play_trial_set",
    "p_cfg",
    "textContent",
    "expires_at",
)
missing_chp = [tok for tok in req_chp if tok not in chp]
ck("chplay.html có đủ khoá phiên, 2 RPC admin, p_cfg, textContent, expires_at",
   not missing_chp, missing_chp)

emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", chp)
ips = re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", chp)
ck("chplay.html KHÔNG chứa chuỗi dạng email hay địa chỉ IP",
   not emails and not ips, f"emails={emails} ips={ips}")

TOTAL = PASS + FAIL
print(f"\n{PASS}/{TOTAL} đạt")
sys.exit(0 if FAIL == 0 else 1)
