# -*- coding: utf-8 -*-
"""18/12 · #310: gửi tình trạng việc ROM Tool (trạng thái + đuôi nhật ký) về real_devices.info.romtool để xem từ xa."""
import ast, json, os, re, sys, tempfile, time, urllib.parse

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
fails = 0


def ck(name, cond):
    global fails
    print(("OK " if cond else "XX ") + name)
    if not cond:
        fails += 1


CM = open(os.path.join(ROOT, "windows", "cai-may-that.pyw"), encoding="utf-8").read()
TREE = ast.parse(CM)


def seg(name):
    for n in ast.walk(TREE):
        if isinstance(n, ast.FunctionDef) and n.name == name:
            return ast.get_source_segment(CM, n)
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == name for t in n.targets):
            return ast.get_source_segment(CM, n)
    return ""


import textwrap  # noqa: E402
env = {"re": re, "os": os, "time": time, "json": json, "urllib": urllib, "vn_iso_now": lambda: "NOW"}
for fn in ("load_json_dict", "ROMTOOL_KEY_RE", "romtool_job_report"):
    s = seg(fn)
    ck(f"có {fn}", bool(s))
    exec(s, env)

d = tempfile.mkdtemp()
st = os.path.join(d, "autoroot-AB12.json")
lg = os.path.join(d, "autoroot-AB12.log")
json.dump({"phase": "post", "step_i": 3, "msg": "Đang chờ máy lên lại", "done": False}, open(st, "w", encoding="utf-8"))
with open(lg, "w", encoding="utf-8") as f:
    for i in range(80):
        f.write(f"dong {i}\n")
    f.write("<ID:0/003> FAIL! (Auth)\n🔎 Chẩn đoán bo không lên lại: 1 bo ở DOWNLOAD MODE\n")
r = env["romtool_job_report"](st, lg, "🔄 chờ bo lên lại · 12'")
ck("báo cáo có bước + lời nhắn", r["phase"] == "post" and r["step_i"] == 3 and "chờ máy" in r["msg"])
ck("đuôi nhật ký 30 dòng cuối", len(r["tail"]) == 30 and r["tail"][-1].startswith("🔎"))
ck("dòng quan trọng (Odin FAIL + chẩn đoán)", any("FAIL" in k for k in r["key"]) and any("Chẩn đoán" in k for k in r["key"]))
ck("thiếu file vẫn không lỗi", env["romtool_job_report"](os.path.join(d, "x.json"), os.path.join(d, "x.log"))["tail"] == [])
ck("JSON hoá được", bool(json.dumps(r, ensure_ascii=False)))

# Db.merge_info_serial giữ khoá cũ
src = "class Db:\n" + textwrap.indent(textwrap.dedent(seg("merge_info_serial")), "    ")
exec(src, env)
calls = []


class FakeDb(env["Db"]):
    def ok(self):
        return True

    def req(self, m, path, body=None, extra=None):
        calls.append((m, path, body))
        if m == "GET":
            return [{"id": "u1", "info": json.dumps({"model": "Armor", "cert": {"a": 1}})}] if "AB12" in path else []
        return None


db = FakeDb()
ck("gộp vào dòng có serial", db.merge_info_serial("AB12", "romtool", r) is True)
pb = json.loads(calls[-1][2]["info"])
ck("giữ khoá cũ + thêm romtool", pb.get("model") == "Armor" and pb.get("cert") == {"a": 1} and pb["romtool"]["phase"] == "post")
ck("PATCH theo id", calls[-1][0] == "PATCH" and "id=eq.u1" in calls[-1][1])
ck("serial không có dòng → False, không PATCH", db.merge_info_serial("ZZ", "romtool", r) is False and calls[-1][0] == "GET")
ck("lúc mở công cụ quét nhật ký 12 giờ qua", "_push_recent_romtool_logs" in seg("__init__") or "_push_recent_romtool_logs" in CM)
ck("chạy 1 bo cũng gửi về kho", "_push_romtool_report(serial" in seg("_run_romtool_autoroot"))
ck("Làm nhiều bo gửi khi kết thúc", "_push_romtool_report(sr" in seg("_multi_finish_one"))

print("\nOK - 0 loi" if not fails else f"\nXX - {fails} loi")
raise SystemExit(1 if fails else 0)
