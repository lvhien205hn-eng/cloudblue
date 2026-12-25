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
else:
    print("  (bỏ qua kiểm 4 UA bằng node: không thấy node trong PATH)")

print("7. Tích hợp vào .github/workflows/app-check.yml")
yml = rd(YML_PATH)
ck("app-check.yml tồn tại và có dòng gọi test_iab_download.py",
   bool(yml) and "test_iab_download.py" in yml)

print(f"\n{PASS} đạt / {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)
