# -*- coding: utf-8 -*-
"""25/12 — Kiểm tĩnh SQL v119 (#65): tự gán đơn máy ảo mới vào máy chủ ít người nhất còn khoẻ + còn chỗ.
   Chạy:  python .github/app-check/test_cp_place_sql.py [thư mục gốc repo]"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SUPA = os.path.join(ROOT, "blueroblox-site", "supabase")
SQL_PATH = os.path.join(SUPA, "cloudblue-v119-xep-may-chu-it-nguoi.sql")
TEST_PATH = os.path.join(SUPA, "cloudblue-v119-kiem-thu.sql")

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
ck("Có cloudblue-v119-xep-may-chu-it-nguoi.sql", bool(b_sql), SQL_PATH)
ck("Có cloudblue-v119-kiem-thu.sql", bool(b_test), TEST_PATH)
for nm, b in (("v119", b_sql), ("v119 kiểm thử", b_test)):
    ck(nm + ": UTF-8 không BOM", bool(b) and not b.startswith(b"\xef\xbb\xbf"))
    bare_lf = len(re.findall(rb"(?<!\r)\n", b))
    has_crlf = b"\r\n" in b
    ck(nm + ": dùng CRLF, không có LF trần", bool(b) and has_crlf and bare_lf == 0, f"bare_lf={bare_lf}")

print("2. Chú thích đầu file, giao dịch & reload schema")
hdr_txt = "\n".join(sql.splitlines()[:40])
ck("Chú thích đầu file ghi cách tắt cp_place_off và chỉnh ngưỡng cp_place",
   "cp_place_off" in hdr_txt
   and "cp_place" in hdr_txt
   and "cpu_max" in hdr_txt
   and "lag_max" in hdr_txt)
ck("Có begin; … commit;",
   bool(re.search(r"^\s*begin\s*;", code, re.I | re.M))
   and bool(re.search(r"^\s*commit\s*;", code, re.I | re.M)))
ck("Có notify pgrst, 'reload schema';",
   bool(re.search(r"notify\s+pgrst\s*,\s*'reload schema'\s*;", code, re.I)))

print("3. Hàm _cp_place_pick: chữ ký, bảo mật, ngưỡng & phân quyền")
pk_args, pk_hdr, pk_body = extract_fn(code, "_cp_place_pick")
pk_low = pk_body.lower()
ck("Có hàm public._cp_place_pick(p_android, p_ram, p_cpu, p_avoid, p_self)",
   bool(pk_hdr and pk_body)
   and bool(re.search(r"p_android\s+text", pk_args, re.I))
   and bool(re.search(r"p_ram\s+numeric", pk_args, re.I))
   and bool(re.search(r"p_cpu\s+numeric", pk_args, re.I))
   and bool(re.search(r"p_avoid\s+text\s+default\s+null", pk_args, re.I))
   and bool(re.search(r"p_self\s+uuid\s+default\s+null", pk_args, re.I)),
   pk_args)
ck("_cp_place_pick: returns text + language plpgsql + stable",
   bool(re.search(r"returns\s+text\b", pk_hdr, re.I))
   and bool(re.search(r"language\s+plpgsql\b", pk_hdr, re.I))
   and bool(re.search(r"\bstable\b", pk_hdr, re.I)),
   pk_hdr)
ck("_cp_place_pick: security definer + set search_path = public, pg_temp",
   bool(re.search(r"\bsecurity\s+definer\b", pk_hdr, re.I))
   and bool(re.search(r"set\s+search_path\s*=\s*public\s*,\s*pg_temp\b", pk_hdr, re.I)),
   pk_hdr)
ck("_cp_place_pick: revoke all from public, anon, authenticated",
   bool(re.search(
       r"revoke\s+all\s+on\s+function\s+public\._cp_place_pick\s*\(\s*text\s*,\s*numeric\s*,\s*numeric\s*,\s*text\s*,\s*uuid\s*\)\s+from\s+public\s*,\s*anon\s*,\s*authenticated\s*;",
       code, re.I)))
ck("_cp_place_pick: đọc settings.data.cp_place với cpu_max mặc định 70 (kẹp 30..95) và lag_max mặc định 30 (kẹp 0..40)",
   "'cp_place'" in pk_body
   and "'cpu_max'" in pk_body
   and "'lag_max'" in pk_body
   and bool(re.search(r":=\s*70\b", pk_body))
   and bool(re.search(r":=\s*30\b", pk_body))
   and "95" in pk_body and "30" in pk_body and "40" in pk_body
   and r"^[0-9]+(\.[0-9]+)?$" in pk_body)

print("4. Điều kiện lọc ứng viên trong _cp_place_pick")
ck("Dùng public._cp_rooms(p_android, p_self) join public.cloud_nodes",
   bool(re.search(r"public\._cp_rooms\s*\(\s*p_android\s*,\s*p_self\s*\)", pk_body, re.I))
   and bool(re.search(r"join\s+public\.cloud_nodes\b", pk_body, re.I)))
ck("Kiểm đủ chỗ room_ram >= coalesce(p_ram, 0) và room_cpu >= coalesce(p_cpu, 0)",
   bool(re.search(r"room_ram\s*>=\s*coalesce\s*\(\s*p_ram\s*,\s*0\s*\)", pk_low))
   and bool(re.search(r"room_cpu\s*>=\s*coalesce\s*\(\s*p_cpu\s*,\s*0\s*\)", pk_low)))
ck("Loại máy chủ đang tạm dừng (paused_at is null)",
   bool(re.search(r"\bpaused_at\s+is\s+null\b", pk_low)))
ck("Loại máy chủ cần tránh p_avoid (p_avoid is null or n.id <> p_avoid)",
   bool(re.search(r"p_avoid\s+is\s+null\s+or\s+\w+\.id\s*<>\s*p_avoid", pk_low)))
ck("Lọc cpu_avg5 < cpu_max, cpu_hot5 < 98, lag_pen <= lag_max (đọc số an toàn)",
   "'cpu_avg5'" in pk_body
   and "'cpu_hot5'" in pk_body
   and "'lag_pen'" in pk_body
   and bool(re.search(r"cpu_avg5\s*<\s*v_cpu_max", pk_low))
   and bool(re.search(r"cpu_hot5\s*<\s*98\b", pk_low))
   and bool(re.search(r"lag_pen\s*<=\s*v_lag_max", pk_low)))
ck("Loại cpu_busy, ram_busy và autopause->hold = 'true'",
   bool(re.search(r"metrics->>'cpu_busy'", pk_low))
   and bool(re.search(r"metrics->>'ram_busy'", pk_low))
   and bool(re.search(r"metrics->'autopause'->>'hold'", pk_low))
   and pk_low.count("<> 'true'") >= 3)

print("5. Thứ tự xếp hạng trong _cp_place_pick")
m_ord = re.search(r"\border\s+by\b(.*?)\blimit\s+1\b", pk_low, re.S)
ord_txt = m_ord.group(1) if m_ord else ""
ck("Có mệnh đề ORDER BY … LIMIT 1", bool(ord_txt))
pos_users = ord_txt.find("count(distinct")
pos_pct = ord_txt.find("greatest(")
pos_lag = ord_txt.find("lag_pen")
pos_id = ord_txt.rfind(".id")
ck("Đếm số NGƯỜI dùng count(distinct p.user_id) trên cloud_phones (pending/creating/active, real_device is null, id is distinct from p_self)",
   bool(re.search(r"count\s*\(\s*distinct\s+p\.user_id\s*\)", ord_txt))
   and "public.cloud_phones" in ord_txt
   and "'pending'" in ord_txt and "'creating'" in ord_txt and "'active'" in ord_txt
   and "real_device is null" in ord_txt
   and "id is distinct from p_self" in ord_txt)
ck("Tính % đã cấp = 100 * greatest(alloc_ram/cap_ram, alloc_cpu/cap_cpu) và cap <= 0/null → 100",
   "alloc_ram" in ord_txt and "cap_ram" in ord_txt
   and "alloc_cpu" in ord_txt and "cap_cpu" in ord_txt
   and "100" in ord_txt and "greatest(" in ord_txt
   and bool(re.search(r"cap_ram\s*,\s*0\s*\)\s*<=\s*0\s+or\s+coalesce\s*\([^)]*cap_cpu\s*,\s*0\s*\)\s*<=\s*0", ord_txt)))
ck("Thứ tự xếp đúng: (1) ít người → (2) % đã cấp → (3) lag_pen → (4) id",
   0 <= pos_users < pos_pct < pos_lag < pos_id,
   f"users={pos_users}, pct={pos_pct}, lag={pos_lag}, id={pos_id}")

print("6. Hàm _cp_place_ins & trigger zz_cp_place")
in_args, in_hdr, in_body = extract_fn(code, "_cp_place_ins")
in_low = in_body.lower()
ck("Có hàm public._cp_place_ins() returns trigger + language plpgsql",
   bool(in_hdr and in_body)
   and not in_args.strip()
   and bool(re.search(r"returns\s+trigger\b", in_hdr, re.I))
   and bool(re.search(r"language\s+plpgsql\b", in_hdr, re.I)))
ck("_cp_place_ins: security definer + set search_path = public, pg_temp",
   bool(re.search(r"\bsecurity\s+definer\b", in_hdr, re.I))
   and bool(re.search(r"set\s+search_path\s*=\s*public\s*,\s*pg_temp\b", in_hdr, re.I)))
ck("_cp_place_ins: revoke all from public, anon, authenticated",
   bool(re.search(
       r"revoke\s+all\s+on\s+function\s+public\._cp_place_ins\s*\(\s*\)\s+from\s+public\s*,\s*anon\s*,\s*authenticated\s*;",
       code, re.I)))
ck("_cp_place_ins: chỉ chạy khi new.status = 'pending' and new.node is null and new.real_device is null",
   "new.status = 'pending'" in in_low
   and "new.node is null" in in_low
   and "new.real_device is null" in in_low)
ck("_cp_place_ins: kiểm công tắc cp_place_off ('true', '1')",
   "'cp_place_off'" in in_body
   and "'true'" in in_low and "'1'" in in_low)
ck("_cp_place_ins: gọi public._cp_place_pick(new.android, new.ram, new.cpu, new.avoid_node, new.id)",
   bool(re.search(
       r"new\.node\s*:=\s*public\._cp_place_pick\s*\(\s*new\.android\s*,\s*new\.ram\s*,\s*new\.cpu\s*,\s*new\.avoid_node\s*,\s*new\.id\s*\)",
       in_low)))
ck("_cp_place_ins: bọc exception when others then return new;",
   bool(re.search(r"exception\s+when\s+others\s+then\s+return\s+new\s*;", in_low)))
ck("Trigger zz_cp_place BEFORE INSERT ON public.cloud_phones (tên đứng sau zz_cp_fit)",
   "zz_cp_place" > "zz_cp_fit"
   and bool(re.search(r"drop\s+trigger\s+if\s+exists\s+zz_cp_place\s+on\s+public\.cloud_phones\s*;", code, re.I))
   and bool(re.search(
       r"create\s+trigger\s+zz_cp_place\s+before\s+insert\s+on\s+public\.cloud_phones\s+for\s+each\s+row\s+execute\s+function\s+public\._cp_place_ins\s*\(\s*\)\s*;",
       code, re.I)))
ck("Ghi dấu phiên bản cp_place_v = 119 vào public.settings (id = 1)",
   bool(re.search(r"update\s+public\.settings\b[^;]*'cp_place_v'\s*,\s*119\b[^;]*where\s+id\s*=\s*1\s*;", code, re.I | re.S)))

print("7. Giới hạn phạm vi & an toàn repo công khai")
declared_fns = re.findall(r"create\s+or\s+replace\s+function\s+public\.([a-z0-9_]+)\s*\(", low)
ck("Chỉ create or replace đúng 2 hàm mới (_cp_place_pick, _cp_place_ins)",
   len(declared_fns) == 2 and set(declared_fns) == {"_cp_place_pick", "_cp_place_ins"},
   declared_fns)
for forbidden in ("_cp_rooms", "_cp_fit_ok", "_cp_fit_ins"):
    ck(f"KHÔNG create or replace function public.{forbidden}",
       not re.search(r"create\s+or\s+replace\s+function\s+(?:public\.)?" + re.escape(forbidden) + r"\b", low))
ck("KHÔNG có drop function trong lệnh SQL",
   not re.search(r"\bdrop\s+function\b", low))
ck("KHÔNG có alter table / drop table / delete from trong v119",
   not re.search(r"\balter\s+table\b|\bdrop\s+table\b|\bdelete\s+from\b", low))

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
PATH_RE = re.compile(r"(?i)[A-Z]:\\(?:Users|tmp|du lieu)")
ck("2 file SQL KHÔNG lộ email / IPv4 / đường dẫn máy thật",
   not EMAIL_RE.search(sql) and not IPV4_RE.search(sql) and not PATH_RE.search(sql)
   and not EMAIL_RE.search(test) and not IPV4_RE.search(test) and not PATH_RE.search(test))

print("8. Bài kiểm cloudblue-v119-kiem-thu.sql")
ck("Bài kiểm là khối do $$ … $$; không có commit;",
   bool(re.search(r"\bdo\s+\$\$", tlow)) and not re.search(r"\bcommit\s*;", tlow))
ck("Bài kiểm kết thúc bằng raise exception 'KETQUA %', r;",
   bool(re.search(r"raise\s+exception\s+'KETQUA %'\s*,\s*r\s*;", tcode, re.I)))
ck("Bài kiểm chỉ chọn user thường (role <> 'admin')",
   bool(re.search(r"role[^=<>]*<>\s*'admin'", tlow)))
for k in ("trigger_co", "v", "a_chon", "b_tranh", "c_nong", "d_trigger", "e_tat", "f_co_san"):
    ck("Bài kiểm có ca " + k, ("'" + k + "'" in tcode) or ('"' + k + '"' in tcode))
ck("Bài kiểm có thử cpu_avg5 = 99 và công tắc cp_place_off",
   "'{cpu_avg5}'" in tcode and "'99'" in tcode and "cp_place_off" in tcode)

print()
print(f"{PASS}/{PASS + FAIL} đạt")
sys.exit(1 if FAIL else 0)
