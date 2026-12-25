# -*- coding: utf-8 -*-
"""Kiểm tĩnh + kiểm chạy xử lý mất kết nối máy chủ điện thoại trong cpapiCall ở blueroblox-site/index.html.
   Chạy:  python .github/app-check/test_cpapi_offline.py [thư mục gốc repo]"""
import json
import os
import re
import shutil
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
IDX_PATH = os.path.join(ROOT, "blueroblox-site", "index.html")
YML_PATH = os.path.join(ROOT, ".github", "workflows", "app-check.yml")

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


print("1. Hằng số CP_DOWN trong blueroblox-site/index.html")
ck("Tồn tại blueroblox-site/index.html", os.path.isfile(IDX_PATH), IDX_PATH)
idx = rd(IDX_PATH)

cp_down_lines = re.findall(r"^[ \t]*const CP_DOWN = \[.*$", idx, re.M)
ck("Có đúng 1 dòng const CP_DOWN = [", len(cp_down_lines) == 1, len(cp_down_lines))
cp_down_line = cp_down_lines[0] if cp_down_lines else ""
m_arr = re.search(r"\[([^\]]*)\]", cp_down_line)
arr_nums = {int(x) for x in re.findall(r"\d+", m_arr.group(1))} if m_arr else set()
ck("CP_DOWN chứa các mã 530, 522 và 502",
   {530, 522, 502}.issubset(arr_nums), sorted(arr_nums))

m_cpapi = re.search(r"^[ \t]*const CPAPI = .*$", idx, re.M)
cpapi_line = m_cpapi.group(0) if m_cpapi else ""
ck("Tìm thấy dòng const CPAPI =", bool(cpapi_line))

print("2. Kiểm CRLF toàn tệp index.html")
raw_idx = open(IDX_PATH, "rb").read() if os.path.isfile(IDX_PATH) else b""
bare_lf = raw_idx.count(b"\n") - raw_idx.count(b"\r\n")
ck(f"blueroblox-site/index.html giữ nguyên CRLF toàn tệp (LF trần = {bare_lf})",
   bool(raw_idx) and bare_lf == 0, bare_lf)

print("3. Trích và kiểm tĩnh thân hàm cpapiCall")
m_fn = re.search(r"^[ \t]*async function cpapiCall\(", idx, re.M)
fn_body = ""
if m_fn:
    tail = idx[m_fn.start():]
    m_next = re.search(r"\n(?:async\s+)?function\s+", tail[1:])
    chunk = tail[:m_next.start() + 1] if m_next else tail
    end_brace = chunk.rfind("}")
    if end_brace != -1:
        fn_body = chunk[:end_brace + 1]

ck("Trích được thân async function cpapiCall(...)",
   fn_body.startswith("async function cpapiCall(") and fn_body.endswith("}"),
   fn_body[:120])
ck("Trong cpapiCall có CP_DOWN.includes(r.status)", "CP_DOWN.includes(r.status)" in fn_body)
ck("Trong cpapiCall có chuỗi 'tạm mất kết nối'", "tạm mất kết nối" in fn_body)
ck("Trong cpapiCall có err.offline = true", "err.offline = true" in fn_body)
ck("Trong cpapiCall giữ câu 404 cũ",
   "Máy chủ chưa có chức năng này — chạy: cloudphone update" in fn_body)
ck('Trong cpapiCall giữ \'"Lỗi " + r.status\'', '"Lỗi " + r.status' in fn_body)

print("4. Chạy thử logic cpapiCall bằng node")
node_bin = shutil.which("node")
if node_bin and fn_body and cp_down_line and cpapi_line:
    harness = r"""
const fs = require("fs");
const vm = require("vm");
const payload = JSON.parse(fs.readFileSync(0, "utf8"));

const state = {
  admin: false,
  tokenFn: async () => "tk",
  fetchFn: async () => ({ status: 200, ok: true, json: async () => ({}) }),
};

const ctx = {
  L: (v, e) => v,
  isAdmin: () => state.admin,
  cpapiToken: (force) => state.tokenFn(force),
  fetch: (url, opts) => state.fetchFn(url, opts),
};
ctx.window = ctx;
ctx.globalThis = ctx;

const src = [
  payload.cpapiLine,
  payload.cpDownLine,
  payload.fnBody,
  "globalThis.__cpapiCall = cpapiCall;",
].join("\n");

vm.runInNewContext(src, ctx);
const cpapiCall = ctx.__cpapiCall;

async function runErr(fn) {
  try {
    const val = await fn();
    return { threw: false, val };
  } catch (err) {
    return {
      threw: true,
      message: err && err.message,
      offline: err && err.offline,
      status: err && err.status,
      data: err && err.data,
    };
  }
}

(async () => {
  const out = {};

  // (a) 530, khách
  state.admin = false;
  state.tokenFn = async () => "tk";
  state.fetchFn = async () => ({ status: 530, ok: false, json: async () => { throw new Error("not json"); } });
  out.a = await runErr(() => cpapiCall("ping"));

  // (b) 530, admin
  state.admin = true;
  out.b = await runErr(() => cpapiCall("ping"));

  // (c) 522, khách
  state.admin = false;
  state.fetchFn = async () => ({ status: 522, ok: false, json: async () => { throw new Error("not json"); } });
  out.c = await runErr(() => cpapiCall("ping"));

  // (d) 404, khách
  state.admin = false;
  state.fetchFn = async () => ({ status: 404, ok: false, json: async () => { throw new Error("not json"); } });
  out.d = await runErr(() => cpapiCall("ping"));

  // (e) 500, khách
  state.admin = false;
  state.fetchFn = async () => ({ status: 500, ok: false, json: async () => { throw new Error("not json"); } });
  out.e = await runErr(() => cpapiCall("ping"));

  // (f) 530 nhưng JSON có error: "x"
  state.admin = false;
  state.fetchFn = async () => ({ status: 530, ok: false, json: async () => ({ error: "x" }) });
  out.f = await runErr(() => cpapiCall("ping"));

  // (g) fetch ném lỗi: khách và admin
  state.fetchFn = async () => { throw new TypeError("Failed to fetch"); };
  state.admin = false;
  out.g_guest = await runErr(() => cpapiCall("ping"));
  state.admin = true;
  out.g_admin = await runErr(() => cpapiCall("ping"));

  // (h) 200 trả về JSON
  state.admin = false;
  state.fetchFn = async () => ({ status: 200, ok: true, json: async () => ({ ok: true, n: 7 }) });
  out.h = await runErr(() => cpapiCall("ping"));

  // (i) 401 rồi 200: thử lại với token mới từ cpapiToken(true)
  state.admin = false;
  const tokCalls = [];
  const auths = [];
  state.tokenFn = async (force) => {
    tokCalls.push(!!force);
    return force ? "tk2" : "tk1";
  };
  let attempt = 0;
  state.fetchFn = async (url, opts) => {
    auths.push(opts && opts.headers && opts.headers.Authorization);
    attempt++;
    if (attempt === 1) {
      return { status: 401, ok: false, json: async () => ({ error: "expired" }) };
    }
    return { status: 200, ok: true, json: async () => ({ ok: true, retried: true }) };
  };
  out.i = await runErr(() => cpapiCall("ping"));
  out.i.tokCalls = tokCalls;
  out.i.auths = auths;

  process.stdout.write(JSON.stringify(out));
})().catch((err) => {
  process.stderr.write(String(err && err.stack || err));
  process.exit(1);
});
"""
    proc = subprocess.run(
        [node_bin, "-e", harness],
        input=json.dumps({
            "cpapiLine": cpapi_line,
            "cpDownLine": cp_down_line,
            "fnBody": fn_body,
        }),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    ck("Chạy node kiểm các ca (a)-(i) không lỗi (exit 0)", proc.returncode == 0, proc.stderr or proc.stdout)
    res = {}
    if proc.returncode == 0:
        try:
            res = json.loads(proc.stdout)
        except Exception as exc:
            ck("Đọc JSON kết quả từ node", False, exc)

    a = res.get("a") or {}
    ck("(a) 530, khách → có 'tạm mất kết nối', không có '530', offline=true, status=530",
       a.get("threw") is True
       and "tạm mất kết nối" in str(a.get("message") or "")
       and "530" not in str(a.get("message") or "")
       and a.get("offline") is True
       and a.get("status") == 530,
       a)

    b = res.get("b") or {}
    ck("(b) 530, admin → có 'tạm mất kết nối' và '(mã 530)', offline=true, status=530",
       b.get("threw") is True
       and "tạm mất kết nối" in str(b.get("message") or "")
       and "(mã 530)" in str(b.get("message") or "")
       and b.get("offline") is True
       and b.get("status") == 530,
       b)

    c = res.get("c") or {}
    ck("(c) 522, khách → câu mất kết nối, offline=true, status=522",
       c.get("threw") is True
       and "tạm mất kết nối" in str(c.get("message") or "")
       and "522" not in str(c.get("message") or "")
       and c.get("offline") is True
       and c.get("status") == 522,
       c)

    d = res.get("d") or {}
    ck("(d) 404 → câu 'Máy chủ chưa có chức năng này', status=404",
       d.get("threw") is True
       and "Máy chủ chưa có chức năng này" in str(d.get("message") or "")
       and d.get("status") == 404
       and not d.get("offline"),
       d)

    e = res.get("e") or {}
    ck("(e) 500 → 'Lỗi 500', status=500",
       e.get("threw") is True
       and e.get("message") == "Lỗi 500"
       and e.get("status") == 500
       and not e.get("offline"),
       e)

    f = res.get("f") or {}
    ck('(f) 530 nhưng JSON có error: "x" → thông báo "x", status=530',
       f.get("threw") is True
       and f.get("message") == "x"
       and f.get("status") == 530
       and f.get("data") == {"error": "x"}
       and not f.get("offline"),
       f)

    gg = res.get("g_guest") or {}
    ck("(g1) fetch ném lỗi, khách → có 'tạm mất kết nối', không chứa 'cpapi.py', offline=true",
       gg.get("threw") is True
       and "tạm mất kết nối" in str(gg.get("message") or "")
       and "cpapi.py" not in str(gg.get("message") or "")
       and gg.get("offline") is True,
       gg)

    ga = res.get("g_admin") or {}
    ck("(g2) fetch ném lỗi, admin → giữ câu cũ có 'cpapi.py', offline=true",
       ga.get("threw") is True
       and "cpapi.py" in str(ga.get("message") or "")
       and ga.get("offline") is True,
       ga)

    h = res.get("h") or {}
    ck("(h) 200 → trả về JSON",
       h.get("threw") is False and h.get("val") == {"ok": True, "n": 7},
       h)

    i = res.get("i") or {}
    ck("(i) 401 rồi 200 → thử lại bằng cpapiToken(true) và trả về JSON",
       i.get("threw") is False
       and i.get("val") == {"ok": True, "retried": True}
       and i.get("tokCalls") == [False, True]
       and i.get("auths") == ["Bearer tk1", "Bearer tk2"],
       i)
else:
    print("  (bỏ qua kiểm chạy bằng node: không thấy node trong PATH hoặc thiếu mã nguồn)")

print("5. Tích hợp vào .github/workflows/app-check.yml")
yml = rd(YML_PATH)
ck("app-check.yml tồn tại và có dòng gọi test_cpapi_offline.py",
   bool(yml) and "test_cpapi_offline.py" in yml)

print(f"\n{PASS} đạt / {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)
