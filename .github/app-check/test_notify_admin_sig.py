# -*- coding: utf-8 -*-
"""Kiểm xác thực chữ ký HMAC-SHA256 trong blueroblox-site/api/notify-admin.js.
   Chạy:  python .github/app-check/test_notify_admin_sig.py [thư mục gốc repo]"""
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
API_PATH = os.path.join(ROOT, "blueroblox-site", "api", "notify-admin.js")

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


print("1. Kiểm tĩnh blueroblox-site/api/notify-admin.js")
ck("Tệp notify-admin.js tồn tại", os.path.isfile(API_PATH), API_PATH)
src = rd(API_PATH)

ck("Có header x-notify-ts", "x-notify-ts" in src)
ck("Có header x-notify-sig", "x-notify-sig" in src)
ck('Có createHmac("sha256"', 'createHmac("sha256"' in src)
ck("Dùng biến môi trường SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SERVICE_ROLE_KEY" in src)
ck("Có thư dự phòng mailAdmin chỉ cho tin có chữ ký (bySig)", "mailAdmin(" in src and "bySig" in src)
ck("Có khoá ký dự phòng từ bảng notify_secret (SQL v116)", "notify_secret" in src and "notifySecret()" in src)
ck("Có cửa sổ lệch thời gian 300 giây", re.search(r"\b300\b", src) is not None)
ck("So chữ ký bằng hàm same(", "same(" in src)
ck("Giữ nguyên nhánh NOTIFY_KEY", "NOTIFY_KEY" in src)
ck("Giữ nguyên nhánh serverIps", "serverIps" in src)

pos_hmac = src.find('createHmac("sha256"')
pos_ips = src.find("await serverIps()")
ck("Kiểm chữ ký HMAC chạy TRƯỚC kiểm serverIps()", 0 <= pos_hmac < pos_ips, (pos_hmac, pos_ips))
ck("Không gọi console.log trong notify-admin.js", "console.log" not in src)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
ck("Không lộ email hay địa chỉ IP trong notify-admin.js",
   not EMAIL_RE.findall(src) and not IPV4_RE.findall(src))

node_bin = shutil.which("node")
if node_bin:
    print("2. Kiểm động bằng Node (mock _lib)")
    node_script = r"""
const Module = require("module");
const crypto = require("crypto");
const path = require("path");

const apiPath = path.resolve(process.argv[1]);
const DB_SECRET = "db-notify-secret-0123456789abcdef0123456789abcdef";
const sent = [];
const mails = [];

const mockLib = {
  body: req => typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {}),
  tgTo: async (chat, text, extra) => { sent.push({ chat, text, extra }); return { ok: true }; },
  mail: async (to, subject, html) => { mails.push({ to, subject, html }); return { id: "m1" }; },
  rateLimit: async () => true,
  rateLimitKey: async () => true,
  whoAmI: async () => null,
  clientIp: () => "unknown",
  sb: async p => (String(p).includes("notify_secret") ? [{ secret: DB_SECRET }] : []),
  esc: s => String(s ?? "").replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c])),
  same: (a, b) => {
    const x = Buffer.from(String(a ?? "")), y = Buffer.from(String(b ?? ""));
    return x.length > 0 && x.length === y.length && crypto.timingSafeEqual(x, y);
  },
};

const origLoad = Module._load;
Module._load = function (request, parent, isMain) {
  if (request === "./_lib") return mockLib;
  return origLoad.apply(this, arguments);
};

process.env.SUPABASE_SERVICE_ROLE_KEY = "unit-test-hmac-secret-value";
process.env.TELEGRAM_BOT_TOKEN = "unit-test-bot-token";
process.env.TELEGRAM_CHAT_ID = "999001";
delete process.env.NOTIFY_KEY;

const handler = require(apiPath);

function makeRes() {
  const out = { status: 0, body: null };
  const res = {
    status(code) { out.status = code; return res; },
    json(data) { out.body = data; return res; },
  };
  return { res, out };
}

function sign(ts, text) {
  return crypto.createHmac("sha256", process.env.SUPABASE_SERVICE_ROLE_KEY)
    .update(String(ts) + "." + String(text), "utf8")
    .digest("hex");
}

(async () => {
  const now = Math.floor(Date.now() / 1000);
  const results = {};

  // (a) Chữ ký đúng với x-notify-ts hiện tại -> HTTP 200 và gửi Telegram đúng raw
  sent.length = 0;
  {
    const text = "Thong bao kiem thu HMAC <b>ok</b>";
    const ts = String(now);
    const { res, out } = makeRes();
    await handler({
      method: "POST",
      headers: { "x-notify-ts": ts, "x-notify-sig": sign(ts, text) },
      body: { text },
    }, res);
    results.valid = { status: out.status, ok: !!(out.body && out.body.ok), sentCount: sent.length, sentText: sent[0] ? sent[0].text : "" };
  }

  // (a2) Tin dài > 1500 ký tự ký trên toàn văn body.text -> HTTP 200 và gửi bản cắt 1500
  sent.length = 0;
  {
    const longText = "A".repeat(1600);
    const ts = String(now);
    const { res, out } = makeRes();
    await handler({
      method: "POST",
      headers: { "x-notify-ts": ts, "x-notify-sig": sign(ts, longText) },
      body: { text: longText },
    }, res);
    results.longValid = { status: out.status, ok: !!(out.body && out.body.ok), sentLen: sent[0] ? sent[0].text.length : 0 };
  }

  // (a3) Ký bằng mã bí mật trong bảng notify_secret (máy theo dõi chỉ có khoá dịch vụ kiểu mới) -> HTTP 200
  sent.length = 0;
  {
    const text = "Thong bao ky bang ma DB";
    const ts = String(now);
    const sigDb = crypto.createHmac("sha256", DB_SECRET).update(ts + "." + text, "utf8").digest("hex");
    const { res, out } = makeRes();
    await handler({
      method: "POST",
      headers: { "x-notify-ts": ts, "x-notify-sig": sigDb },
      body: { text },
    }, res);
    results.dbValid = { status: out.status, ok: !!(out.body && out.body.ok), sentCount: sent.length };
  }

  // (a4) Ký bằng khoá lạ (không phải khoá web, không phải mã DB) -> HTTP 401
  sent.length = 0;
  {
    const text = "Thong bao khoa la";
    const ts = String(now);
    const sigX = crypto.createHmac("sha256", "khoa-la-khong-dung").update(ts + "." + text, "utf8").digest("hex");
    const { res, out } = makeRes();
    await handler({
      method: "POST",
      headers: { "x-notify-ts": ts, "x-notify-sig": sigX },
      body: { text },
    }, res);
    results.otherKey = { status: out.status, sentCount: sent.length };
  }

  // (a5) Chưa cài Telegram + tin ký đúng → gửi thư về ADMIN_EMAIL (via: "mail")
  sent.length = 0; mails.length = 0;
  {
    const saveTok = process.env.TELEGRAM_BOT_TOKEN;
    delete process.env.TELEGRAM_BOT_TOKEN;
    process.env.ADMIN_EMAIL = "admin-test@example.com";
    process.env.RESEND_API_KEY = "unit-test-resend";
    const text = "📲 CH Play · may-a: Gmail <b>moi</b> cho duyet";
    const ts = String(now);
    const { res, out } = makeRes();
    await handler({ method: "POST", headers: { "x-notify-ts": ts, "x-notify-sig": sign(ts, text) }, body: { text } }, res);
    results.mailFallback = { status: out.status, ok: !!(out.body && out.body.ok), via: out.body && out.body.via, mails: mails.length, tg: sent.length,
      subjectPlain: mails[0] ? !/[<>]/.test(mails[0].subject) : false, htmlEsc: mails[0] ? !mails[0].html.includes("<b>moi</b>") : false };

    // (a6) Không có chữ ký (máy trong cloud_nodes / NOTIFY_KEY) → KHÔNG gửi thư dự phòng (tránh dồn thư)
    mails.length = 0;
    process.env.NOTIFY_KEY = "unit-notify-key";
    const r2 = makeRes();
    await handler({ method: "POST", headers: { "x-notify-key": "unit-notify-key" }, body: { text: "tin may chu" } }, r2.res);
    results.noSigNoMail = { status: r2.out.status, ok: !!(r2.out.body && r2.out.body.ok), mails: mails.length };
    delete process.env.NOTIFY_KEY;
    delete process.env.ADMIN_EMAIL; delete process.env.RESEND_API_KEY;
    process.env.TELEGRAM_BOT_TOKEN = saveTok;
  }

  // (b) Sai chữ ký -> HTTP 401
  sent.length = 0;
  {
    const text = "Thong bao sai chu ky";
    const ts = String(now);
    const badSig = "0".repeat(64);
    const { res, out } = makeRes();
    await handler({
      method: "POST",
      headers: { "x-notify-ts": ts, "x-notify-sig": badSig },
      body: { text },
    }, res);
    results.badSig = { status: out.status, sentCount: sent.length };
  }

  // (c) Lệch 301 giây -> HTTP 401
  sent.length = 0;
  {
    const text = "Thong bao lech thoi gian";
    const tsOld = String(now - 301);
    const { res, out } = makeRes();
    await handler({
      method: "POST",
      headers: { "x-notify-ts": tsOld, "x-notify-sig": sign(tsOld, text) },
      body: { text },
    }, res);
    results.skewOld = { status: out.status, sentCount: sent.length };
  }

  // (c2) Lệch tương lai +301 giây -> HTTP 401
  sent.length = 0;
  {
    const text = "Thong bao tuong lai";
    const tsFuture = String(now + 301);
    const { res, out } = makeRes();
    await handler({
      method: "POST",
      headers: { "x-notify-ts": tsFuture, "x-notify-sig": sign(tsFuture, text) },
      body: { text },
    }, res);
    results.skewFuture = { status: out.status, sentCount: sent.length };
  }

  // (d) x-notify-ts không phải số nguyên -> HTTP 401
  sent.length = 0;
  {
    const text = "Thong bao ts sai";
    const tsBad = String(now) + "x";
    const { res, out } = makeRes();
    await handler({
      method: "POST",
      headers: { "x-notify-ts": tsBad, "x-notify-sig": sign(tsBad, text) },
      body: { text },
    }, res);
    results.badTs = { status: out.status, sentCount: sent.length };
  }

  process.stdout.write(JSON.stringify(results));
})().catch(e => {
  process.stderr.write(String(e && e.stack || e));
  process.exit(2);
});
"""
    proc = subprocess.run(
        [node_bin, "-e", node_script, API_PATH],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    ck("Chạy kiểm động Node thành công", proc.returncode == 0, proc.stderr)
    if proc.returncode == 0:
        data = json.loads(proc.stdout)
        v = data["valid"]
        ck("(a) Chữ ký đúng → HTTP 200 và gọi Telegram đúng nội dung raw",
           v["status"] == 200 and v["ok"] and v["sentCount"] == 1
           and v["sentText"] == "Thong bao kiem thu HMAC <b>ok</b>", v)
        lv = data["longValid"]
        ck("(a2) Tin > 1500 ký tự ký trên toàn văn → HTTP 200 và gửi 1500 ký tự",
           lv["status"] == 200 and lv["ok"] and lv["sentLen"] == 1500, lv)
        dv = data["dbValid"]
        ck("(a3) Ký bằng mã bí mật bảng notify_secret → HTTP 200 và gửi Telegram",
           dv["status"] == 200 and dv["ok"] and dv["sentCount"] == 1, dv)
        ok_ = data["otherKey"]
        ck("(a4) Ký bằng khoá lạ → HTTP 401 và không gửi Telegram",
           ok_["status"] == 401 and ok_["sentCount"] == 0, ok_)
        mf = data["mailFallback"]
        ck("(a5) Chưa cài Telegram + chữ ký đúng → gửi 1 thư về admin (via mail), chủ đề không có thẻ HTML, nội dung đã esc",
           mf["status"] == 200 and mf["ok"] and mf["via"] == "mail" and mf["mails"] == 1 and mf["tg"] == 0
           and mf["subjectPlain"] and mf["htmlEsc"], mf)
        nm = data["noSigNoMail"]
        ck("(a6) Tin máy chủ không ký (NOTIFY_KEY / IP) → không gửi thư dự phòng",
           nm["status"] == 200 and (not nm["ok"]) and nm["mails"] == 0, nm)
        bs = data["badSig"]
        ck("(b) Sai chữ ký → HTTP 401 và không gửi Telegram",
           bs["status"] == 401 and bs["sentCount"] == 0, bs)
        so = data["skewOld"]
        ck("(c) Lệch quá khứ 301 giây → HTTP 401 và không gửi Telegram",
           so["status"] == 401 and so["sentCount"] == 0, so)
        sf = data["skewFuture"]
        ck("(c2) Lệch tương lai 301 giây → HTTP 401 và không gửi Telegram",
           sf["status"] == 401 and sf["sentCount"] == 0, sf)
        bt = data["badTs"]
        ck("(d) x-notify-ts không phải số nguyên → HTTP 401",
           bt["status"] == 401 and bt["sentCount"] == 0, bt)
else:
    print("2. Bỏ qua kiểm động (máy không có node)")

print(f"\n{PASS} đạt / {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)
