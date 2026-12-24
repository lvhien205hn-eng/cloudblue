# -*- coding: utf-8 -*-
"""Gói T1 · Kiểm tĩnh SQL v112 (theo dõi tiến độ CH Play) + khối tiến độ trong chplay.html + app-check.yml.
   Chạy:  python .github/app-check/test_play_track.py [thư mục gốc repo]"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SUPA = os.path.join(ROOT, "blueroblox-site", "supabase")

SQL_V112_PATH = os.path.join(SUPA, "cloudblue-v112-theo-doi-ch-play.sql")
TEST_V112_PATH = os.path.join(SUPA, "cloudblue-v112-kiem-thu.sql")
CHPLAY_PATH = os.path.join(ROOT, "blueroblox-site", "chplay.html")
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


print("1. Tệp SQL v112 và tệp kiểm thử SQL tồn tại")
ck("Có cloudblue-v112-theo-doi-ch-play.sql", os.path.isfile(SQL_V112_PATH), SQL_V112_PATH)
ck("Có cloudblue-v112-kiem-thu.sql", os.path.isfile(TEST_V112_PATH), TEST_V112_PATH)

sql_raw = rd(SQL_V112_PATH)
sql = strip_sql_comments(sql_raw)
sql_lo = sql.lower()

print("2. SQL v112 — bảng play_track, RLS, phân quyền, không sửa bảng/hàm cũ")
ck("Có create table if not exists public.play_track",
   re.search(r"create\s+table\s+if\s+not\s+exists\s+public\.play_track\b", sql_lo) is not None)
ck("Bảng play_track có ràng buộc check (id = 1)",
   re.search(r"check\s*\(\s*id\s*=\s*1\s*\)", sql_lo) is not None)
ck("Bật RLS trên public.play_track",
   re.search(r"alter\s+table\s+public\.play_track\s+enable\s+row\s+level\s+security\b", sql_lo) is not None)
ck("Thu hồi quyền bảng public.play_track khỏi public, anon, authenticated",
   re.search(
       r"revoke\s+all\s+on\s+table\s+public\.play_track\s+from\s+[^;]*\bpublic\b[^;]*\banon\b[^;]*\bauthenticated\b",
       sql_lo,
   ) is not None)
ck("Cấp select, insert, update bảng public.play_track cho service_role",
   re.search(
       r"grant\s+select\s*,\s*insert\s*,\s*update\s+on\s+table\s+public\.play_track\s+to\s+service_role\s*;",
       sql_lo,
   ) is not None)
ck("Khởi tạo dòng id = 1 an toàn (on conflict)",
   re.search(r"insert\s+into\s+public\.play_track\s*\(\s*id\s*\)\s+values\s*\(\s*1\s*\)\s+on\s+conflict", sql_lo) is not None)

fn_hdr, fn_body = func_block(sql, "admin_play_track")
fn_hdr_lo = fn_hdr.lower()
fn_body_lo = fn_body.lower()
ck("Có hàm public.admin_play_track() với security definer",
   bool(fn_hdr) and re.search(r"\bsecurity\s+definer\b", fn_hdr_lo) is not None, fn_hdr)
ck("Hàm admin_play_track kiểm public.is_admin() và báo 'FORBIDDEN'",
   re.search(r"\bis_admin\s*\(\s*\)", fn_body_lo) is not None and "'FORBIDDEN'" in fn_body)
ck("Hàm admin_play_track trả khoá 'v', 112",
   re.search(r"'v'\s*,\s*112\b", fn_body_lo) is not None)
ck("Thu hồi quyền hàm admin_play_track khỏi public và anon",
   re.search(r"revoke\s+all\s+on\s+function\s+public\.admin_play_track\s*\(\s*\)\s+from\s+public\s*;", sql_lo) is not None
   and re.search(r"revoke\s+all\s+on\s+function\s+public\.admin_play_track\s*\(\s*\)\s+from\s+anon\s*;", sql_lo) is not None)
ck("Cấp execute hàm admin_play_track cho authenticated",
   re.search(r"grant\s+execute\s+on\s+function\s+public\.admin_play_track\s*\(\s*\)\s+to\s+authenticated\s*;", sql_lo) is not None)

alter_stmts = re.findall(r"alter\s+table\s+[^;]+;", sql_lo)
ck("Chỉ có đúng 1 lệnh alter table (lên public.play_track để bật RLS)",
   len(alter_stmts) == 1 and "public.play_track" in alter_stmts[0] and "enable row level security" in alter_stmts[0],
   alter_stmts)
ck("Sau bỏ chú thích KHÔNG có drop ",
   re.search(r"\bdrop\s+", sql_lo) is None)
ck("Sau bỏ chú thích KHÔNG có settings, create policy, cloud_phones",
   re.search(r"\bsettings\b", sql_lo) is None
   and re.search(r"\bcreate\s+policy\b", sql_lo) is None
   and re.search(r"\bcloud_phones\b", sql_lo) is None)

m_begin = re.search(r"\bbegin\s*;", sql_lo)
m_commit = re.search(r"\bcommit\s*;", sql_lo)
m_notify = re.search(r"\bnotify\s+pgrst\b", sql_lo)
ck("Có begin; ... commit; và notify pgrst",
   m_begin is not None and m_commit is not None and m_notify is not None and m_begin.start() < m_commit.start() < m_notify.start())

print("3. Tệp kiểm thử SQL v112 (cloudblue-v112-kiem-thu.sql)")
tsql_raw = rd(TEST_V112_PATH)
tsql = strip_sql_comments(tsql_raw)
tsql_lo = tsql.lower()
ck("Tệp kiểm v112 có begin; và rollback;, KHÔNG có commit;",
   re.search(r"\bbegin\s*;", tsql_lo) is not None
   and re.search(r"\brollback\s*;", tsql_lo) is not None
   and re.search(r"\bcommit\s*;", tsql_lo) is None)
ck("Tệp kiểm v112 kiểm FORBIDDEN, admin_play_track và kết thúc v112 OK",
   "FORBIDDEN" in tsql and "admin_play_track" in tsql and "v112 OK" in tsql)

print("4. Trang blueroblox-site/chplay.html")
chp = rd(CHPLAY_PATH)
ck("blueroblox-site/chplay.html tồn tại", os.path.isfile(CHPLAY_PATH), CHPLAY_PATH)

req_ids = (
    "trk-card",
    "trk-head",
    "trk-eta",
    "trk-alert",
    "trk-steps",
    "trk-meta",
    "trk-google",
    "trk-log",
    "trk-reload",
)
missing_ids = [i for i in req_ids if f'id="{i}"' not in chp]
ck("Có đủ 9 id tiến độ (trk-card .. trk-reload)", not missing_ids, missing_ids)

pos_panel = chp.find('id="panel"')
pos_trk = chp.find('id="trk-card"')
pos_cfg = chp.find('id="cfg-form"')
ck("Khối trk-card nằm trong panel và đứng TRƯỚC phần quà dùng thử",
   0 <= pos_panel < pos_trk < pos_cfg, (pos_panel, pos_trk, pos_cfg))

req_new = (
    "admin_play_track",
    "window.CBTrack",
    "trackSteps",
    "trackEta",
    "Chưa chạy SQL v112",
)
missing_new = [tok for tok in req_new if tok not in chp]
ck("chplay.html gọi admin_play_track, có window.CBTrack / trackSteps / trackEta và chuỗi Chưa chạy SQL v112",
   not missing_new, missing_new)

bad_chp = (
    "innerHTML",
    "insertAdjacentHTML",
    "document.write",
    "localStorage.setItem",
    "refresh_token",
    "<script src=",
)
bad_hits = [tok for tok in bad_chp if tok.lower() in chp.lower()]
ck("chplay.html KHÔNG chứa innerHTML / insertAdjacentHTML / document.write / localStorage.setItem / refresh_token / <script src=",
   not bad_hits, bad_hits)

req_old = (
    "admin_play_trial_list",
    "admin_play_trial_set",
    "cfg-form",
    "rows-tb",
    "Chưa chạy SQL v111",
)
missing_old = [tok for tok in req_old if tok not in chp]
ck("Phần quà dùng thử v111 cũ còn nguyên trong chplay.html", not missing_old, missing_old)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
leaks = []
for fp in (SQL_V112_PATH, TEST_V112_PATH, CHPLAY_PATH, os.path.abspath(__file__)):
    txt = rd(fp)
    em = EMAIL_RE.findall(txt)
    ip = IPV4_RE.findall(txt)
    if em or ip:
        leaks.append((os.path.basename(fp), em, ip))
ck("Không có chuỗi giống email hoặc địa chỉ IP trong các tệp v112", not leaks, leaks)

print("5. Workflow .github/workflows/app-check.yml")
wf = rd(WF_CHK_PATH)
ck("app-check.yml có dòng chạy test_play_track.py",
   re.search(
       r"python \.\.\\\.github\\app-check\\test_play_track\.py \.\.\s*\n\s*if \(\$LASTEXITCODE -ne 0\) \{ exit 1 \}",
       wf,
   ) is not None)

print(f"\n{PASS} đạt / {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)
