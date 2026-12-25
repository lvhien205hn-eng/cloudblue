# -*- coding: utf-8 -*-
"""25/12 — Kiểm tĩnh SQL v118: quà máy dùng thử CH Play bắt buộc đủ các bước (play_testers.status = 'joined').
   Chạy:  python .github/app-check/test_play_trial_steps_sql.py [thư mục gốc repo]"""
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
SQL_PATH = os.path.join(SUPA, "cloudblue-v118-qua-dung-thu-can-du-buoc.sql")
TEST_PATH = os.path.join(SUPA, "cloudblue-v118-kiem-thu.sql")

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


def code_only(sql):
    """Bỏ chú thích « -- … » (chuỗi trong SQL v118 không chứa « -- »)."""
    return "\n".join(re.sub(r"--[^\n]*", "", line) for line in sql.splitlines())


def extract_fn(sql_code, fname):
    m = re.search(
        r"create\s+or\s+replace\s+function\s+public\."
        + re.escape(fname)
        + r"\s*\(\s*\)(.*?)\$function\$(.*?)\$function\$",
        sql_code,
        re.I | re.S,
    )
    return (m.group(1), m.group(2)) if m else ("", "")


b_v111 = raw(SQL_V111_PATH)
b_sql = raw(SQL_PATH)
b_test = raw(TEST_PATH)

v111 = b_v111.decode("utf-8", "replace").replace("\r\n", "\n")
sql = b_sql.decode("utf-8", "replace").replace("\r\n", "\n")
test = b_test.decode("utf-8", "replace").replace("\r\n", "\n")

v111_code = code_only(v111)
code = code_only(sql)
low = code.lower()
tcode = code_only(test)
tlow = tcode.lower()

print("1. Tệp & định dạng")
ck("Có cloudblue-v118-qua-dung-thu-can-du-buoc.sql", bool(b_sql), SQL_PATH)
ck("Có cloudblue-v118-kiem-thu.sql", bool(b_test), TEST_PATH)
for nm, b in (("v118", b_sql), ("v118 kiểm thử", b_test)):
    ck(nm + ": UTF-8 không BOM", bool(b) and not b.startswith(b"\xef\xbb\xbf"))
    bare_lf = len(re.findall(rb"(?<!\r)\n", b))
    ck(nm + ": CRLF, không có LF trần", bool(b) and bare_lf == 0, f"bare_lf={bare_lf}")

print("2. Giao dịch & nạp lại schema")
ck("Có begin; … commit;",
   bool(re.search(r"^\s*begin\s*;", code, re.I | re.M))
   and bool(re.search(r"^\s*commit\s*;", code, re.I | re.M)))
ck("Có notify pgrst, 'reload schema';",
   bool(re.search(r"notify\s+pgrst\s*,\s*'reload schema'\s*;", code, re.I)))

print("3. 3 hàm mới: security definer + search_path + revoke")
new_fns = (
    "_play_trial_need_joined",
    "_play_trial_steps_guard",
    "_play_trial_unlock_on_joined",
)
fn_parts = {}
for fn in new_fns:
    hdr, body = extract_fn(code, fn)
    fn_parts[fn] = (hdr, body)
    ck(f"Có hàm public.{fn}()", bool(hdr and body))
    ck(f"{fn}: security definer", bool(re.search(r"\bsecurity\s+definer\b", hdr, re.I)), hdr)
    ck(f"{fn}: set search_path = public, pg_temp",
       bool(re.search(r"set\s+search_path\s*=\s*public\s*,\s*pg_temp\b", hdr, re.I)), hdr)
    ck(f"{fn}: revoke all from public, anon, authenticated",
       bool(re.search(
           r"revoke\s+all\s+on\s+function\s+public\." + re.escape(fn)
           + r"\s*\(\s*\)\s+from\s+public\s*,\s*anon\s*,\s*authenticated\s*;",
           code, re.I)))

print("4. Chi tiết _play_trial_need_joined & _play_trial_steps_guard")
nj_hdr, nj_body = fn_parts["_play_trial_need_joined"]
ck("_play_trial_need_joined: returns boolean + language sql stable",
   bool(re.search(r"returns\s+boolean", nj_hdr, re.I))
   and bool(re.search(r"language\s+sql", nj_hdr, re.I))
   and bool(re.search(r"\bstable\b", nj_hdr, re.I)))
ck("need_joined đọc qua jsonb_typeof trong CASE",
   bool(re.search(r"case\s+when\s+jsonb_typeof\([^)]*'need_joined'\s*\)\s*=\s*'boolean'", nj_body, re.I)),
   nj_body)
ck("Không ép kiểu boolean ngoài CASE trong _play_trial_need_joined",
   nj_body.lower().count("::boolean") == 1, nj_body)

sg_hdr, sg_body = fn_parts["_play_trial_steps_guard"]
ck("_play_trial_steps_guard: returns trigger + language plpgsql",
   bool(re.search(r"returns\s+trigger", sg_hdr, re.I))
   and bool(re.search(r"language\s+plpgsql", sg_hdr, re.I)))
ck("_play_trial_steps_guard: kiểm _play_trial_need_joined() + is_admin() + play_testers 'joined'",
   "_play_trial_need_joined()" in sg_body
   and "is_admin()" in sg_body
   and bool(re.search(r"public\.play_testers\s+\w+\s+where\s+\w+\.user_id\s*=\s*new\.user_id\s+and\s+\w+\.status\s*=\s*'joined'", sg_body, re.I)))
rm = re.search(r"raise\s+exception\s+using\s+errcode\s*=\s*'P0001'\s*,\s*message\s*=\s*'([^']*)'", sg_body, re.I)
ck("Câu lỗi P0001 có (PT_NEED_STEPS)", bool(rm and "(PT_NEED_STEPS)" in rm.group(1)), rm.group(1) if rm else "")
ck("Câu lỗi KHÔNG chứa TRIAL_ hay cp_share",
   bool(rm and "TRIAL_" not in rm.group(1) and "cp_share" not in rm.group(1)),
   rm.group(1) if rm else "")

print("5. 2 trigger đúng bảng / thời điểm")
ck("drop + create trigger zz_play_trial_steps before insert on public.play_trials",
   bool(re.search(r"drop\s+trigger\s+if\s+exists\s+zz_play_trial_steps\s+on\s+public\.play_trials\s*;", code, re.I))
   and bool(re.search(
       r"create\s+trigger\s+zz_play_trial_steps\s+before\s+insert\s+on\s+public\.play_trials\s+for\s+each\s+row\s+execute\s+function\s+public\._play_trial_steps_guard\(\)\s*;",
       code, re.I)))
ck("drop + create trigger zz_play_trial_unlock after update of status on public.play_testers with WHEN",
   bool(re.search(r"drop\s+trigger\s+if\s+exists\s+zz_play_trial_unlock\s+on\s+public\.play_testers\s*;", code, re.I))
   and bool(re.search(
       r"create\s+trigger\s+zz_play_trial_unlock\s+after\s+update\s+of\s+status\s+on\s+public\.play_testers\s+for\s+each\s+row\s+when\s*\(\s*new\.status\s*=\s*'joined'\s+and\s+old\.status\s+is\s+distinct\s+from\s+'joined'\s*\)\s*execute\s+function\s+public\._play_trial_unlock_on_joined\(\)\s*;",
       code, re.I)))

print("6. play_trial_status() giữ nguyên v111 + thêm steps_ok & v=118")
st111_hdr, st111_body = extract_fn(v111_code, "play_trial_status")
st118_hdr, st118_body = extract_fn(code, "play_trial_status")
ck("Có play_trial_status() trong v111 và v118", bool(st111_body and st118_body))
ck("play_trial_status() giữ đúng header stable security definer set search_path = public",
   bool(re.search(r"returns\s+jsonb", st118_hdr, re.I))
   and bool(re.search(r"\bstable\b", st118_hdr, re.I))
   and bool(re.search(r"security\s+definer", st118_hdr, re.I))
   and bool(re.search(r"set\s+search_path\s*=\s*public\b", st118_hdr, re.I)))

v_ok_formula = "v_ok := v_on and v_left > 0 and v_uid is not null and not v_claimed and not v_dev_claimed and v_topup_ok;"
ck("play_trial_status() giữ nguyên công thức v_ok", v_ok_formula in st118_body)

lines_111 = [ln.strip() for ln in st111_body.splitlines() if ln.strip() and ln.strip() != "'v', 111,"]
lines_118_set = {ln.strip() for ln in st118_body.splitlines() if ln.strip()}
missing_lines = [ln for ln in lines_111 if ln not in lines_118_set]
ck("play_trial_status() giữ mọi dòng không rỗng của thân v111 (trừ 'v', 111,)",
   not missing_lines, f"thiếu {len(missing_lines)} dòng: {missing_lines[:5]}")

ck("play_trial_status() có 'steps_ok', 'tester' và 'v', 118",
   "'steps_ok'" in st118_body
   and "'tester'" in st118_body
   and bool(re.search(r"'v'\s*,\s*118\b", st118_body)))
ck("play_trial_status() giữ nguyên 3 dòng phân quyền",
   bool(re.search(r"revoke\s+all\s+on\s+function\s+public\.play_trial_status\(\)\s+from\s+public\s*;", code, re.I))
   and bool(re.search(r"revoke\s+all\s+on\s+function\s+public\.play_trial_status\(\)\s+from\s+anon\s*;", code, re.I))
   and bool(re.search(r"grant\s+execute\s+on\s+function\s+public\.play_trial_status\(\)\s+to\s+authenticated\s*;", code, re.I)))

print("7. Khoá máy sớm, tự mở khoá & dấu phiên bản")
ul_hdr, ul_body = fn_parts["_play_trial_unlock_on_joined"]
ck("Câu khoá dùng dấu 'Quà dùng thử CH Play:'",
   "lock_reason = 'Quà dùng thử CH Play:" in code)
ck("Trigger mở khoá dùng like 'Quà dùng thử CH Play:%'",
   "like 'Quà dùng thử CH Play:%'" in ul_body
   and bool(re.search(r"locked\s*=\s*false", ul_body, re.I)))
ck("Dấu phiên bản play_trial_steps_v = 118",
   bool(re.search(r"'play_trial_steps_v'\s*,\s*118\b", code)))

print("8. Giới hạn phạm vi & an toàn dữ liệu công khai")
declared_fns = re.findall(r"create\s+or\s+replace\s+function\s+public\.([a-z0-9_]+)\s*\(", low)
want_fns = {
    "_play_trial_need_joined",
    "_play_trial_steps_guard",
    "play_trial_status",
    "_play_trial_unlock_on_joined",
}
ck("Chỉ create or replace đúng 4 hàm cho phép",
   len(declared_fns) == 4 and set(declared_fns) == want_fns, declared_fns)
ck("Không alter table / drop table / delete from",
   not re.search(r"\balter\s+table\b|\bdrop\s+table\b|\bdelete\s+from\b", low))

code_without_nj_fn = code.replace(nj_body, "")
ck("Không ghi khoá need_joined ngoài chú thích",
   not re.search(r"['\"]need_joined['\"]", code_without_nj_fn)
   and not re.search(
       r"jsonb_set\s*\([^;]*need_joined|jsonb_build_object\s*\([^;]*need_joined|update\s+public\.settings\b[^;]*need_joined",
       code,
       re.I | re.S,
   ))

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
ck("v118 KHÔNG có email / IPv4", not EMAIL_RE.search(sql) and not IPV4_RE.search(sql),
   (EMAIL_RE.findall(sql), IPV4_RE.findall(sql)))
bad_test_emails = [e for e in EMAIL_RE.findall(test) if not e.lower().endswith("@example.com")]
ck("v118 kiểm thử KHÔNG có IPv4 và không có email ngoài @example.com",
   not bad_test_emails and not IPV4_RE.search(test),
   (bad_test_emails, IPV4_RE.findall(test)))

print("9. Bài kiểm v118 tự hoàn tác")
ck("Kết thúc bằng raise exception 'KETQUA %', r;",
   bool(re.search(r"raise\s+exception\s+'KETQUA %'\s*,\s*r\s*;", tcode, re.I)))
ck("Không có commit;", not re.search(r"\bcommit\s*;", tlow))
ck("Không insert into public.cloud_phones",
   not re.search(r"insert\s+into\s+(?:public\.)?cloud_phones\b", tlow))
for k in (
    "a_khong_dang_ky",
    "b_added",
    "c_joined",
    "d_tat_dieu_kien",
    "e_status_note",
    "f_mo_khoa",
    "g_cfg_chuoi",
):
    ck("Bài kiểm có ca " + k, ("'" + k + "'" in tcode) or ('"' + k + '"' in tcode))

print()
print(f"{PASS}/{PASS + FAIL} đạt")
sys.exit(1 if FAIL else 0)
