# -*- coding: utf-8 -*-
"""25/12 · #61 — Kiểm tĩnh SQL v117: chặn chia sẻ / chuyển nhượng máy dùng thử CH Play (chỉ THÊM hàm + trigger).
   Chạy:  python .github/app-check/test_play_share_sql.py [thư mục gốc repo]"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SUPA = os.path.join(ROOT, "blueroblox-site", "supabase")
SQL_PATH = os.path.join(SUPA, "cloudblue-v117-chan-chia-se-dung-thu-ch-play.sql")
TEST_PATH = os.path.join(SUPA, "cloudblue-v117-kiem-thu.sql")
API_PATH = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "Api.java")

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


def raw(path):
    if not os.path.isfile(path):
        return b""
    with open(path, "rb") as f:
        return f.read()


def code_only(sql):
    """Bỏ chú thích « -- … » (chuỗi trong SQL v117 không chứa « -- »)."""
    return "\n".join(re.sub(r"--[^\n]*", "", line) for line in sql.splitlines())


b_sql, b_test = raw(SQL_PATH), raw(TEST_PATH)
sql = b_sql.decode("utf-8", "replace").replace("\r\n", "\n")
test = b_test.decode("utf-8", "replace").replace("\r\n", "\n")
code = code_only(sql)
low = code.lower()
tcode = code_only(test)
tlow = tcode.lower()

print("1. Tệp")
ck("Có cloudblue-v117-chan-chia-se-dung-thu-ch-play.sql", bool(b_sql), SQL_PATH)
ck("Có cloudblue-v117-kiem-thu.sql", bool(b_test), TEST_PATH)
for nm, b in (("v117", b_sql), ("v117 kiểm thử", b_test)):
    ck(nm + ": UTF-8 không BOM", not b.startswith(b"\xef\xbb\xbf"))
    ck(nm + ": CRLF, không có LF trần", b and len(re.findall(rb"(?<!\r)\n", b)) == 0, len(re.findall(rb"(?<!\r)\n", b)))

print("2. Hàm trigger _play_share_guard")
m = re.search(r"create\s+or\s+replace\s+function\s+public\._play_share_guard\s*\(\s*\)(.*?)\$function\$(.*?)\$function\$", code, re.I | re.S)
hdr, body = (m.group(1), m.group(2)) if m else ("", "")
ck("Có create or replace function public._play_share_guard()", bool(m))
ck("returns trigger", re.search(r"returns\s+trigger", hdr, re.I))
ck("security definer", re.search(r"security\s+definer", hdr, re.I))
ck("set search_path = public, pg_temp", re.search(r"set\s+search_path\s*=\s*public\s*,\s*pg_temp", hdr, re.I))
ck("Công tắc đọc settings.data 'play_share'", "'play_share'" in body and "public.settings" in body)
ck("Công tắc chỉ nhận boolean thật (jsonb_typeof trong CASE)", re.search(r"case\s+when\s+jsonb_typeof\(\s*s\.data->'play_share'\s*\)\s*=\s*'boolean'", body, re.I))
ck("Không ép kiểu boolean ngoài CASE (tránh lỗi khi là chuỗi)", body.count("::boolean") == 1)
ck("Đi ngược chuỗi đổi máy cloud_phones.replaces (recursive)", re.search(r"with\s+recursive", body, re.I) and "replaces" in body)
ck("Giới hạn độ sâu 20 + chống vòng lặp", re.search(r"depth\s*<\s*20", body) and re.search(r"=\s*any\s*\(\s*ch\.path\s*\)", body, re.I))
ck("Khớp play_trials.phone_id", re.search(r"public\.play_trials\s+t\s+where\s+t\.phone_id", body, re.I))
rm = re.search(r"raise\s+exception\s+using\s+errcode\s*=\s*'P0001'\s*,\s*message\s*=\s*'([^']*)'", body, re.I)
ck("raise P0001 có mã PLAY_FREE_NO_SHARE", rm and "(PLAY_FREE_NO_SHARE)" in rm.group(1), rm.group(1) if rm else "")
ck("Câu lỗi KHÔNG chứa cp_share (web/app hiểu nhầm là chưa bật)", rm and "cp_share" not in rm.group(1))
ck("Không chứa chuỗi TRIAL_ (quy tắc #42 cho src/main dùng mã PLAY_FREE_NO_SHARE)", "TRIAL_NO_SHARE" not in sql)
ck("Mã lỗi khớp app (Api.java có PLAY_FREE_NO_SHARE)", "PLAY_FREE_NO_SHARE" in raw(API_PATH).decode("utf-8", "replace"))

print("3. Trigger + quyền + dấu phiên bản")
ck("begin; … commit;", re.search(r"^\s*begin;", code, re.M) and re.search(r"^\s*commit;", code, re.M))
ck("revoke all on function _play_share_guard from public, anon, authenticated",
   re.search(r"revoke\s+all\s+on\s+function\s+public\._play_share_guard\(\)\s+from\s+public\s*,\s*anon\s*,\s*authenticated", code, re.I))
ck("drop trigger if exists zz_play_share_guard", re.search(r"drop\s+trigger\s+if\s+exists\s+zz_play_share_guard\s+on\s+public\.cloud_phone_shares", code, re.I))
ck("before insert on public.cloud_phone_shares for each row",
   re.search(r"create\s+trigger\s+zz_play_share_guard\s+before\s+insert\s+on\s+public\.cloud_phone_shares\s+for\s+each\s+row\s+execute\s+function\s+public\._play_share_guard\(\)", code, re.I))
ck("Ghi play_share_v = 117", re.search(r"'play_share_v'\s*,\s*117", code))
ck("notify pgrst reload", "notify pgrst, 'reload schema'" in code)

print("4. Chỉ THÊM mới, không đụng hàm / bảng đang chạy")
ck("Không create or replace hàm cp_share / pc_share / cloudphone_",
   not re.search(r"create\s+or\s+replace\s+function\s+public\.(cp_share|pc_share|cloudphone_|play_trial)", low))
ck("Chỉ đúng 1 hàm được tạo", len(re.findall(r"create\s+or\s+replace\s+function", low)) == 1)
ck("Không alter table / drop table / drop function / delete", not re.search(r"\balter\s+table\b|\bdrop\s+table\b|\bdrop\s+function\b|\bdelete\s+from\b", low))
ck("Không bật công tắc play_share ngoài chú thích", not re.search(r'"play_share"\s*:\s*true', code))
ck("Không có email / IPv4", not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+|\b\d{1,3}(?:\.\d{1,3}){3}\b", sql))

print("5. Bài kiểm v117 tự hoàn tác")
ck("Kết thúc bằng raise exception 'KETQUA", re.search(r"raise\s+exception\s+'KETQUA %'\s*,\s*r\s*;", tcode, re.I))
ck("Không có commit;", not re.search(r"\bcommit\s*;", tlow))
ck("Không insert / update / delete cloud_phones", not re.search(r"(insert\s+into|update|delete\s+from)\s+public\.cloud_phones\b", tlow))
for k in ("a_share", "a_transfer", "b_thuong", "c_doi_may", "e_chuoi_true", "f_false", "d_bat"):
    ck("Bài kiểm có ca " + k, ("'" + k + "'" in tcode) or ('"' + k + '"' in tcode))

print()
print(f"{PASS}/{PASS + FAIL} đạt")
sys.exit(1 if FAIL else 0)
