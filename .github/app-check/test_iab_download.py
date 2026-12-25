# -*- coding: utf-8 -*-
"""Kiểm tĩnh + kiểm chạy khối hướng dẫn « Mở bằng Chrome » khi tải APK trong trình duyệt trong app (IAB) ở blueroblox-site/index.html.
   Chạy:  python .github/app-check/test_iab_download.py [thư mục gốc repo]"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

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


print("1. Vị trí thẻ <script id=\"cb-iab\"> trong blueroblox-site/index.html")
ck("Tồn tại blueroblox-site/index.html", os.path.isfile(IDX_PATH), IDX_PATH)
idx = rd(IDX_PATH)

tag_matches = list(re.finditer(r'<script\s+id="cb-iab"[^>]*>', idx, re.I))
ck('Có đúng 1 thẻ <script id="cb-iab">', len(tag_matches) == 1, len(tag_matches))

m_iab = re.search(r'<script\s+id="cb-iab"[^>]*>(.*?)</script>\s*</body>', idx, re.S | re.I)
js_blk = m_iab.group(1) if m_iab else ""
ck('Thẻ <script id="cb-iab"> nằm ngay trước </body>', bool(js_blk))

if tag_matches:
    after_tag = idx[tag_matches[0].end():]
    ck('Không có thẻ <script khác đứng sau <script id="cb-iab">',
       re.search(r"<script\b", after_tag, re.I) is None)
else:
    ck('Không có thẻ <script khác đứng sau <script id="cb-iab">', False, "thiếu thẻ cb-iab")

print("2. Kiểm CRLF toàn tệp index.html")
raw_idx = open(IDX_PATH, "rb").read() if os.path.isfile(IDX_PATH) else b""
bare_lf = raw_idx.count(b"\n") - raw_idx.count(b"\r\n")
ck(f"blueroblox-site/index.html giữ nguyên CRLF toàn tệp (LF trần = {bare_lf})",
   bool(raw_idx) and bare_lf == 0, bare_lf)

print("3. Nội dung bắt buộc trong khối <script id=\"cb-iab\">")
ck("Regex IAB có Zalo và FB_IAB",
   "Zalo" in js_blk and "FB_IAB" in js_blk and re.search(r"/(?:\\/|[^/\n])*Zalo(?:\\/|[^/\n])*FB_IAB(?:\\/|[^/\n])*/i", js_blk) is not None)
ck("Không dùng mẫu '; wv)' chung chung", "; wv)" not in js_blk)
ck("Có điều kiện thoát BlueRobloxApp", "BlueRobloxApp" in js_blk)
ck('Có addEventListener("click", ..., true) ở pha capture',
   re.search(r'addEventListener\(\s*["\']click["\']\s*,\s*[^,]+,\s*true\s*\)', js_blk) is not None)
ck("Có regex đường dẫn /download/ kết thúc .apk",
   re.search(r"/\^\\/download\\/[^/\n]*\\\.apk\$/i", js_blk) is not None)
ck("Có package=com.android.chrome", "package=com.android.chrome" in js_blk)
ck("Có S.browser_fallback_url=", "S.browser_fallback_url=" in js_blk)
for needle in (
    "Mở bằng Chrome",
    "Chép link tải",
    "Định dạng tập tin không được hỗ trợ",
    "window.CBIAB",
    "go=thu-chplay",
    "cb-iab-bar",
    "App not available",
    "market://details?id=vn.cloudblue.app",
    r"apps\/testing",
    "v: 2",
):
    ck(f'Có chuỗi "{needle}"', needle in js_blk)

print("4. An toàn DOM (không nội suy innerHTML)")
ck("Không có innerHTML ghép biến (+ hoặc ${)",
   re.search(r"innerHTML\s*\+?=\s*[^\n;]*(?:\+|\$\{)", js_blk) is None)

print("5. Kiểm cú pháp JS bằng node --check")
node_bin = shutil.which("node")
if node_bin and js_blk:
    tf = tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False)
    try:
        tf.write(js_blk)
        tf.close()
        proc = subprocess.run([node_bin, "--check", tf.name], capture_output=True, text=True, encoding="utf-8", errors="replace")
        ck("node --check khối cb-iab hợp lệ (exit 0)", proc.returncode == 0, proc.stderr or proc.stdout)
    finally:
        try:
            os.unlink(tf.name)
        except Exception:
            pass
else:
    print("  (bỏ qua node --check: không thấy node trong PATH)")

print("6. Chạy thử logic nhận diện IAB bằng node với 4 User-Agent")
if node_bin and js_blk:
    cases = [
        (
            "zalo_android",
            "Mozilla/5.0 (Linux; Android 13; SM-A536E) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36 Zalo android/12100667 ZaloTheme/light ZaloLanguage/vi",
        ),
        (
            "chrome_android",
            "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.6099.144 Mobile Safari/537.36",
        ),
        (
            "blueroblox_app",
            "Mozilla/5.0 (Linux; Android 13; SM-A536E) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36 Zalo android/12100667 BlueRobloxApp/1.244",
        ),
        (
            "facebook_android",
            "Mozilla/5.0 (Linux; Android 13; SM-A536E) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/450.0.0.44.111;]",
        ),
    ]
    harness = r"""
const fs = require("fs");
const vm = require("vm");
const payload = JSON.parse(fs.readFileSync(0, "utf8"));
const out = {};
for (const [name, ua] of payload.cases) {
  const listeners = [];
  const doc = {
    addEventListener(type, fn, opts) {
      listeners.push({ type, capture: opts === true || !!(opts && opts.capture) });
    },
    removeEventListener() {},
    getElementById() { return null; },
  };
  const ctx = {
    navigator: { userAgent: ua },
    location: { href: "https://cloudblue.vn/", origin: "https://cloudblue.vn", host: "cloudblue.vn" },
    document: doc,
    URL,
  };
  ctx.window = ctx;
  ctx.globalThis = ctx;
  vm.runInNewContext(payload.code, ctx);
  out[name] = {
    cbiab: ctx.window.CBIAB || null,
    clicks: listeners.filter((x) => x.type === "click"),
  };
}
process.stdout.write(JSON.stringify(out));
"""
    proc = subprocess.run(
        [node_bin, "-e", harness],
        input=json.dumps({"code": js_blk, "cases": cases}),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    ck("Chạy node kiểm 4 UA không lỗi (exit 0)", proc.returncode == 0, proc.stderr or proc.stdout)
    res = {}
    if proc.returncode == 0:
        try:
            res = json.loads(proc.stdout)
        except Exception as exc:
            ck("Đọc JSON kết quả từ node", False, exc)

    zalo = res.get("zalo_android") or {}
    ck('(a) UA Zalo Android → window.CBIAB.app === "Zalo" và gắn 1 click (capture)',
       isinstance(zalo.get("cbiab"), dict)
       and zalo["cbiab"].get("iab") is True
       and zalo["cbiab"].get("app") == "Zalo"
       and len(zalo.get("clicks") or []) == 1
       and zalo["clicks"][0].get("capture") is True,
       zalo)

    chrome = res.get("chrome_android") or {}
    ck("(b) UA Chrome Android thường → không có window.CBIAB và không gắn click",
       chrome.get("cbiab") is None and len(chrome.get("clicks") or []) == 0,
       chrome)

    app = res.get("blueroblox_app") or {}
    ck("(c) UA BlueRobloxApp/1.244 (kèm Zalo) → không có window.CBIAB và không gắn click",
       app.get("cbiab") is None and len(app.get("clicks") or []) == 0,
       app)

    fb = res.get("facebook_android") or {}
    ck('(d) UA Facebook [FB_IAB/FB4A;FBAV/...] → window.CBIAB.app === "Facebook" và gắn 1 click (capture)',
       isinstance(fb.get("cbiab"), dict)
       and fb["cbiab"].get("iab") is True
       and fb["cbiab"].get("app") == "Facebook"
       and len(fb.get("clicks") or []) == 1
       and fb["clicks"][0].get("capture") is True,
       fb)

    sim_harness = r"""
const fs = require("fs");
const vm = require("vm");
const payload = JSON.parse(fs.readFileSync(0, "utf8"));

function makeEl(tag) {
  const el = {
    tagName: String(tag || "").toUpperCase(),
    id: "",
    textContent: "",
    href: "",
    type: "",
    value: "",
    readOnly: false,
    style: { cssText: "" },
    attrs: {},
    children: [],
    parentNode: null,
    listeners: {},
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(child) {
      child.parentNode = this;
      this.children.push(child);
      return child;
    },
    removeChild(child) {
      const i = this.children.indexOf(child);
      if (i >= 0) this.children.splice(i, 1);
      child.parentNode = null;
      return child;
    },
    addEventListener(type, fn) {
      (this.listeners[type] = this.listeners[type] || []).push(fn);
    },
    closest(sel) { return this; },
  };
  return el;
}

function runSim(opts) {
  const body = makeEl("body");
  const docListeners = [];
  const winListeners = [];
  const replaceCalls = [];
  const byId = (root, id) => {
    if (root.id === id) return root;
    for (const c of root.children) {
      const hit = byId(c, id);
      if (hit) return hit;
    }
    return null;
  };
  const doc = {
    body,
    documentElement: body,
    createElement: makeEl,
    getElementById(id) { return byId(body, id); },
    addEventListener(type, fn, cap) {
      docListeners.push({ type, fn, capture: cap === true || !!(cap && cap.capture) });
    },
    removeEventListener() {},
  };
  const loc = Object.assign({
    href: "https://cloudblue.vn/",
    origin: "https://cloudblue.vn",
    host: "cloudblue.vn",
    pathname: "/",
    search: "",
    hash: "",
  }, opts.location || {});
  const ctx = {
    navigator: { userAgent: opts.ua },
    location: loc,
    history: {
      replaceState(st, title, url) {
        replaceCalls.push(String(url));
        const hIdx = String(url).indexOf("#");
        if (hIdx >= 0) loc.hash = String(url).slice(hIdx);
      },
    },
    sessionStorage: {},
    document: doc,
    URL,
    encodeURIComponent,
    addEventListener(type, fn) { winListeners.push({ type, fn }); },
    removeEventListener() {},
  };
  ctx.window = ctx;
  ctx.globalThis = ctx;
  vm.runInNewContext(payload.code, ctx);
  return { ctx, body, docListeners, replaceCalls };
}

const chromeUa = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.6099.144 Mobile Safari/537.36";
const zaloUa = "Mozilla/5.0 (Linux; Android 13; SM-A536E) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36 Zalo android/12100667";

const e1 = runSim({
  ua: chromeUa,
  location: { href: "https://cloudblue.vn/?go=thu-chplay", pathname: "/", search: "?go=thu-chplay", hash: "" },
});

const e2 = runSim({
  ua: zaloUa,
  location: { href: "https://cloudblue.vn/#thu-chplay", pathname: "/", search: "", hash: "#thu-chplay" },
});
const barEl = e2.body.children.find((c) => c.id === "cb-iab-bar") || null;

const e3 = runSim({
  ua: zaloUa,
  location: { href: "https://cloudblue.vn/#thu-chplay", pathname: "/", search: "", hash: "#thu-chplay" },
});
const clickHandler = (e3.docListeners.find((x) => x.type === "click") || {}).fn;
function dispatchFakeLink(href) {
  let prevented = false;
  let stopped = false;
  const fakeA = {
    closest(sel) { return sel === "a[href]" ? this : null; },
    getAttribute(k) { return k === "href" ? href : null; },
  };
  if (typeof clickHandler === "function") {
    clickHandler({
      target: fakeA,
      preventDefault() { prevented = true; },
      stopPropagation() { stopped = true; },
      stopImmediatePropagation() { stopped = true; },
    });
  }
  return { prevented, stopped };
}
const clickPlay = dispatchFakeLink("https://play.google.com/apps/testing/vn.cloudblue.app");
const clickOther = dispatchFakeLink("https://example.com/x");

process.stdout.write(JSON.stringify({
  e1: {
    replaceCalls: e1.replaceCalls,
    clicks: e1.docListeners.filter((x) => x.type === "click").length,
    cbiab: e1.ctx.window.CBIAB || null,
  },
  e2: {
    hasBar: !!barEl,
    barId: barEl ? barEl.id : null,
    cbiab: e2.ctx.window.CBIAB || null,
  },
  e3: {
    hasClick: typeof clickHandler === "function",
    playPrevented: clickPlay.prevented,
    otherPrevented: clickOther.prevented,
  },
}));
"""
    proc_sim = subprocess.run(
        [node_bin, "-e", sim_harness],
        input=json.dumps({"code": js_blk}),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    ck("Chạy node mô phỏng e1/e2/e3 không lỗi (exit 0)", proc_sim.returncode == 0, proc_sim.stderr or proc_sim.stdout)
    sim = {}
    if proc_sim.returncode == 0:
        try:
            sim = json.loads(proc_sim.stdout)
        except Exception as exc:
            ck("Đọc JSON kết quả mô phỏng e1/e2/e3", False, exc)

    e1 = sim.get("e1") or {}
    ck("(e1) Chrome thường + ?go=thu-chplay → gọi history.replaceState kết thúc #thu-chplay, không gắn click",
       len(e1.get("replaceCalls") or []) == 1
       and str(e1["replaceCalls"][0]).endswith("#thu-chplay")
       and e1.get("clicks") == 0
       and e1.get("cbiab") is None,
       e1)

    e2 = sim.get("e2") or {}
    ck("(e2) Zalo + #thu-chplay → tạo #cb-iab-bar gắn vào body và window.CBIAB.v === 2",
       e2.get("hasBar") is True
       and e2.get("barId") == "cb-iab-bar"
       and isinstance(e2.get("cbiab"), dict)
       and e2["cbiab"].get("v") == 2,
       e2)

    e3 = sim.get("e3") or {}
    ck("(e3) Zalo click link CH Play testing → gọi preventDefault; link example.com → không gọi",
       e3.get("hasClick") is True
       and e3.get("playPrevented") is True
       and e3.get("otherPrevented") is False,
       e3)
else:
    print("  (bỏ qua kiểm 4 UA bằng node: không thấy node trong PATH)")

print("7. Tích hợp vào .github/workflows/app-check.yml")
yml = rd(YML_PATH)
ck("app-check.yml tồn tại và có dòng gọi test_iab_download.py",
   bool(yml) and "test_iab_download.py" in yml)

print(f"\n{PASS} đạt / {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)
