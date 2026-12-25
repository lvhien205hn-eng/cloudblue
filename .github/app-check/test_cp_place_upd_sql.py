# -*- coding: utf-8 -*-
"""25/12 — Kiểm tĩnh SQL v121: đơn ĐỔI ANDROID (node wait-old → null) cũng tự gán máy chủ ít khách như v119.
   Chạy:  python .github/app-check/test_cp_place_upd_sql.py [thư mục gốc repo]"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SUPA = os.path.join(ROOT, "blueroblox-site", "supabase")
SQL_PATH = os.path.join(SUPA, "cloudblue-v121-xep-may-chu-doi-android.sql")
TEST_PATH = os.path.join(SUPA, "cloudblue-v121-kiem-thu.sql")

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

sql = b_sql.decode("utf-8", "replace").replace("\r\n", "\n")
test = b_test.decode("utf-8", "replace").replace("\r\n", "\n")

code = code_only(sql)
low = code.lower()
tcode = code_only(test)
tlow = tcode.lower()

print("1. Tệp & định dạng CRLF")
ck("Có cloudblue-v121-xep-may-chu-doi-android.sql", bool(b_sql), SQL_PATH)
ck("Có cloudblue-v121-kiem-thu.sql", bool(b_test), TEST_PATH)
for nm, b in (("v121", b_sql), ("v121 kiểm thử", b_test)):
    ck(nm + ": UTF-8 không BOM", bool(b) and not b.startswith(b"\xef\xbb\xbf"))
    bare_lf = len(re.findall(rb"(?<!\r)\n", b))
    has_crlf = b"\r\n" in b
    ck(nm + ": dùng CRLF, không có LF trần", bool(b) and has_crlf and bare_lf == 0, f"bare_lf={bare_lf}")

print("2. Chú thích đầu file, giao dịch & reload schema")
hdr_txt = "\n".join(sql.splitlines()[:35])
ck("Chú thích đầu file ghi cách tắt cp_place_off và cách gỡ (drop trigger + cp_place_v về 119)",
   "cp_place_off" in hdr_txt
   and "drop trigger" in hdr_txt.lower()
   and "zz_cp_place_upd" in hdr_txt
   and "119" in hdr_txt)
ck("Có begin; … commit;",
   bool(re.search(r"^\s*begin\s*;", code, re.I | re.M))
   and bool(re.search(r"^\s*commit\s*;", code, re.I | re.M)))
ck("Có notify pgrst, 'reload schema';",
   bool(re.search(r"notify\s+pgrst\s*,\s*'reload schema'\s*;", code, re.I)))

print("3. Hàm _cp_place_upd & trigger zz_cp_place_upd")
up_args, up_hdr, up_body = extract_fn(code, "_cp_place_upd")
up_low = up_body.lower()
ck("Có hàm public._cp_place_upd() returns trigger + language plpgsql",
   bool(up_hdr and up_body)
   and not up_args.strip()
   and bool(re.search(r"returns\s+trigger\b", up_hdr, re.I))
   and bool(re.search(r"language\s+plpgsql\b", up_hdr, re.I)))
ck("_cp_place_upd: security definer + set search_path = public, pg_temp",
   bool(re.search(r"\bsecurity\s+definer\b", up_hdr, re.I))
   and bool(re.search(r"set\s+search_path\s*=\s*public\s*,\s*pg_temp\b", up_hdr, re.I)))
ck("_cp_place_upd: revoke all from public, anon, authenticated",
   bool(re.search(
       r"revoke\s+all\s+on\s+function\s+public\._cp_place_upd\s*\(\s*\)\s+from\s+public\s*,\s*anon\s*,\s*authenticated\s*;",
       code, re.I)))
ck("_cp_place_upd: chỉ chạy khi new.status = 'pending' và new.real_device is null",
   "new.status = 'pending'" in up_low
   and "new.real_device is null" in up_low)
ck("_cp_place_upd: kiểm công tắc cp_place_off ('true', '1')",
   "'cp_place_off'" in up_body
   and "'true'" in up_low and "'1'" in up_low)
ck("_cp_place_upd: gọi public._cp_place_pick(new.android, new.ram, new.cpu, new.avoid_node, new.id)",
   bool(re.search(
       r"new\.node\s*:=\s*public\._cp_place_pick\s*\(\s*new\.android\s*,\s*new\.ram\s*,\s*new\.cpu\s*,\s*new\.avoid_node\s*,\s*new\.id\s*\)",
       up_low)))
ck("_cp_place_upd: bọc exception when others then return new;",
   bool(re.search(r"exception\s+when\s+others\s+then\s+return\s+new\s*;", up_low)))
ck("Trigger zz_cp_place_upd BEFORE UPDATE OF node ON public.cloud_phones WHEN (old.node = 'wait-old' and new.node is null)",
   bool(re.search(r"drop\s+trigger\s+if\s+exists\s+zz_cp_place_upd\s+on\s+public\.cloud_phones\s*;", code, re.I))
   and bool(re.search(
       r"create\s+trigger\s+zz_cp_place_upd\s+before\s+update\s+of\s+node\s+on\s+public\.cloud_phones\s+for\s+each\s+row\s+when\s*\(\s*old\.node\s*=\s*'wait-old'\s+and\s+new\.node\s+is\s+null\s*\)\s+execute\s+function\s+public\._cp_place_upd\s*\(\s*\)\s*;",
       code, re.I | re.S)))
ck("Ghi dấu phiên bản cp_place_v = 121 vào settings (id = 1)",
   bool(re.search(r"update\s+(?:public\.)?settings\b[^;]*'cp_place_v'\s*,\s*121\b[^;]*where\s+id\s*=\s*1\s*;", code, re.I | re.S)))

print("4. Giới hạn phạm vi & an toàn repo công khai")
declared_fns = re.findall(r"create\s+or\s+replace\s+function\s+public\.([a-z0-9_]+)\s*\(", low)
ck("Chỉ create or replace đúng 1 hàm mới (_cp_place_upd)",
   declared_fns == ["_cp_place_upd"], declared_fns)
for forbidden in ("_cp_place_pick", "_cp_place_ins", "_cp_rooms", "_cp_fit_ok", "_cp_fit_ins"):
    ck(f"KHÔNG create or replace function public.{forbidden}",
       not re.search(r"create\s+or\s+replace\s+function\s+(?:public\.)?" + re.escape(forbidden) + r"\b", low))
ck("KHÔNG đụng trigger zz_cp_place của v119",
   not re.search(r"\bzz_cp_place\b(?!_upd)", low))
ck("KHÔNG có drop function / alter table / drop table / delete from trong v121",
   not re.search(r"\bdrop\s+function\b|\balter\s+table\b|\bdrop\s+table\b|\bdelete\s+from\b", low))

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
PATH_RE = re.compile(r"(?i)[A-Z]:\\(?:Users|tmp|du lieu)")
ck("2 file SQL KHÔNG lộ email / IPv4 / đường dẫn máy thật",
   not EMAIL_RE.search(sql) and not IPV4_RE.search(sql) and not PATH_RE.search(sql)
   and not EMAIL_RE.search(test) and not IPV4_RE.search(test) and not PATH_RE.search(test))

print("5. Bài kiểm cloudblue-v121-kiem-thu.sql")
ck("Bài kiểm là khối do $$ … $$; không có commit;",
   bool(re.search(r"\bdo\s+\$\$", tlow)) and not re.search(r"\bcommit\s*;", tlow))
ck("Bài kiểm kết thúc bằng raise exception 'KETQUA %', r;",
   bool(re.search(r"raise\s+exception\s+'KETQUA %'\s*,\s*r\s*;", tcode, re.I)))
ck("Bài kiểm chỉ chọn user thường (role <> 'admin')",
   bool(re.search(r"role[^=<>]*<>\s*'admin'", tlow)))
for k in ("trigger_co", "v", "a_doi_android", "b_may_that", "c_tat", "d_node_khac", "e_khac_pending"):
    ck("Bài kiểm có ca " + k, ("'" + k + "'" in tcode) or ('"' + k + '"' in tcode))
ck("Bài kiểm thử đủ wait-old, real_device, cp_place_off, 'x', 'a' và status khác pending",
   "'wait-old'" in tlow and "real_device" in tlow and "cp_place_off" in tlow
   and "'x'" in tlow and "'a'" in tlow and "'creating'" in tlow)

print()
print(f"{PASS}/{PASS + FAIL} đạt")
sys.exit(1 if FAIL else 0)
