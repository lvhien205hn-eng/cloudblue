# -*- coding: utf-8 -*-
"""Kiểm thử #79 phần 1 (WEB) — công tắc « Đổi luôn logo sang logo Tết » và favicon / apple-touch-icon Tết:
   tĩnh PNG IHDR & index.html, Tết tắt/bật, tet_logo false, quá hạn tet_until, ưu tiên Tết > Noel,
   Noel hoạt động bình thường (chống hỏng phần cũ), xem thử ?tet_try=, admin subtab 🧧 Tết & lưu tet_logo.
   Playwright + Supabase giả (mượn test_web_bluereal); không gọi ra ngoài.
   python winpc/tests/web/test_web_tet_logo.py [blueroblox-site/index.html]"""
import json
import os
import re
import struct
import sys

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_web_bluereal as R  # noqa: E402

HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
SITE_DIR = os.path.dirname(os.path.abspath(HTML))
TET_DIR = os.path.join(SITE_DIR, "tet")
NOEL_DIR = os.path.join(SITE_DIR, "noel")
ORIGIN = R.ORIGIN
OK = FAIL = 0

PNG_SIG = b"\x89PNG\r\n\x1a\n"


def find_chrome():
    cands = [
        os.environ.get("CHROME") or "",
        "/usr/bin/google-chrome",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for p in cands:
        if p and os.path.isfile(p):
            return p
    return None


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✔", name)
    else:
        FAIL += 1
        print("  ✘", name, "→", str(extra)[:500])


def read_png_size(path):
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        hdr = f.read(24)
    if len(hdr) < 24 or hdr[:8] != PNG_SIG or hdr[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", hdr[16:24])


def content_type(fp):
    if fp.endswith(".css"):
        return "text/css; charset=utf-8"
    if fp.endswith(".js"):
        return "application/javascript; charset=utf-8"
    if fp.endswith(".json"):
        return "application/json; charset=utf-8"
    if fp.endswith(".png"):
        return "image/png"
    return "image/webp"


class Site:
    def __init__(self, br, html, vp=(1320, 820), path="/", settings=None, admin=False,
                 rpc_js="", wait=1800, accept_dialogs=False):
        self.errors = []
        self.tet_reqs = []
        self.noel_reqs = []
        self.ctx = br.new_context(
            viewport={"width": vp[0], "height": vp[1]},
            locale="vi-VN",
            timezone_id="Asia/Ho_Chi_Minh",
        )
        db = {
            "settings": [{"id": 1, "data": settings if settings is not None else {}}],
            "product_list": [
                {"id": "p-gpu", "cat": "vps", "name": "VPS GPU BLUE", "price": 360000,
                 "plans": [{"days": 7, "price": 360000}], "features": ["GTX 1080"],
                 "hot": True, "sort": 1, "manual": True, "stock": 5}
            ],
            "products": [],
        }
        ls = {"br_lang": "vi", "br_theme": "light", "cb_rules_ok": "1"}
        init_cfg = {"admin": admin, "db": db}
        script = (
            f"window.__FAKE_INIT = {json.dumps(init_cfg)};"
            f"{rpc_js};"
            f"try {{ const o = {json.dumps(ls)}; for (const k in o) localStorage.setItem(k, o[k]); }} catch(e) {{}}"
        )
        self.ctx.add_init_script(script)
        self.page = self.ctx.new_page()
        self.html = html
        self.fake = open(R.FAKE, encoding="utf-8").read()
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append(str(e).splitlines()[0][:240]))
        if accept_dialogs:
            self.page.on("dialog", lambda d: d.accept())
        self.page.goto(ORIGIN + path, wait_until="load")
        self.page.wait_for_timeout(wait)

    def route(self, route):
        u = route.request.url
        base = u.split("#")[0].split("?")[0]
        if base in (ORIGIN + "/", ORIGIN + "/index.html", ORIGIN + "/admin"):
            return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        if "supabase-js" in u:
            return route.fulfill(status=200, content_type="application/javascript", body=self.fake)
        if base.startswith(ORIGIN + "/tet/"):
            self.tet_reqs.append(u)
            rel = base[len(ORIGIN + "/tet/"):]
            fp = os.path.join(TET_DIR, rel.replace("/", os.sep))
            if os.path.isfile(fp):
                return route.fulfill(status=200, content_type=content_type(fp), body=open(fp, "rb").read())
            return route.fulfill(status=404, body="not found")
        if base.startswith(ORIGIN + "/noel/"):
            self.noel_reqs.append(u)
            rel = base[len(ORIGIN + "/noel/"):]
            fp = os.path.join(NOEL_DIR, rel.replace("/", os.sep))
            if os.path.isfile(fp):
                return route.fulfill(status=200, content_type=content_type(fp), body=open(fp, "rb").read())
            return route.fulfill(status=404, body="not found")
        return route.fulfill(status=204, body="")

    def js(self, expr, arg=None):
        return self.page.evaluate(expr, arg)

    def close(self):
        self.ctx.close()


LOGO_STATE_JS = """() => {
  const tf = document.getElementById('tet-favicon');
  const nf = document.getElementById('noel-favicon');
  const at = document.querySelector('link[rel="apple-touch-icon"]');
  return {
    tetFav: tf ? tf.getAttribute('href') : null,
    noelFav: nf ? nf.getAttribute('href') : null,
    apple: at ? at.getAttribute('href') : null
  };
}"""


def open_admin_tet(s):
    s.js('() => { const b = document.querySelector("#adm-tabs button[data-tab=\\"site\\"]"); if (b) b.click(); }')
    s.page.wait_for_timeout(400)
    s.js('() => { const b = document.querySelector("#pane-site .subtabs button[data-sub=\\"tet\\"]"); if (b) b.click(); }')
    s.page.wait_for_timeout(800)


def main():
    html = open(HTML, encoding="utf-8").read()
    chrome = find_chrome()

    print("1. Tĩnh: PNG logo Tết (IHDR) và mã nguồn index.html")
    sz192 = read_png_size(os.path.join(TET_DIR, "logo-tet-192.png"))
    sz180 = read_png_size(os.path.join(TET_DIR, "logo-tet-180.png"))
    ck("tet/logo-tet-192.png là PNG 192×192", sz192 == (192, 192), sz192)
    ck("tet/logo-tet-180.png là PNG 180×180", sz180 == (180, 180), sz180)
    save_m = re.search(r'\$\("tet-save"\).*?saveSettings\(\{([^}]*)\}', html, re.S)
    save_obj = save_m.group(1) if save_m else ""
    ck('index.html có id="tet-logo", tet_logo: trong saveSettings của tet-save, function tetLogoOn và const TET_VER = "10"',
       'id="tet-logo"' in html
       and "tet_logo:" in save_obj
       and "function tetLogoOn" in html
       and 'const TET_VER = "10"' in html,
       {"has_id": 'id="tet-logo"' in html, "save_obj": save_obj[:200],
        "has_fn": "function tetLogoOn" in html, "has_ver": 'const TET_VER = "10"' in html})

    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=chrome, args=["--no-sandbox"])

        print("2. Tết TẮT, Noel TẮT → giữ nguyên logo mặc định")
        s = Site(br, html, settings={"tet_on": False, "xmas_on": False})
        st = s.js(LOGO_STATE_JS)
        ck("Không có #tet-favicon, không có #noel-favicon, apple-touch-icon = /apple-touch-icon.png",
           st["tetFav"] is None and st["noelFav"] is None and st["apple"] == "/apple-touch-icon.png" and not s.errors,
           (st, s.errors))
        s.close()

        print("3. Tết BẬT (t01), chưa có khoá tet_logo → mặc định BẬT logo Tết")
        s = Site(br, html, settings={"tet_on": True, "tet_theme": "t01"}, wait=2200)
        st = s.js(LOGO_STATE_JS)
        has_req_or_link = any("/tet/logo-tet-" in u for u in s.tet_reqs) or (st["tetFav"] is not None)
        ck("#tet-favicon chứa /tet/logo-tet-192.png, apple-touch chứa /tet/logo-tet-180.png, có request hoặc thẻ link",
           st["tetFav"] is not None and "/tet/logo-tet-192.png" in st["tetFav"]
           and st["apple"] is not None and "/tet/logo-tet-180.png" in st["apple"]
           and st["noelFav"] is None and has_req_or_link and not s.errors,
           (st, s.tet_reqs, s.errors))
        s.close()

        print("4. Tết BẬT (t01), tet_logo:false → không đổi logo Tết")
        s = Site(br, html, settings={"tet_on": True, "tet_theme": "t01", "tet_logo": False}, wait=2200)
        st = s.js(LOGO_STATE_JS)
        ck("tet_logo:false → không có #tet-favicon, apple-touch về /apple-touch-icon.png",
           st["tetFav"] is None and st["noelFav"] is None and st["apple"] == "/apple-touch-icon.png" and not s.errors,
           (st, s.errors))
        s.close()

        print("5. Tết BẬT nhưng đã quá ngày tet_until='2020-01-01' → không có logo Tết")
        s = Site(br, html, settings={"tet_on": True, "tet_theme": "t01", "tet_until": "2020-01-01"}, wait=2000)
        st = s.js(LOGO_STATE_JS)
        ck("tet_until quá hạn → không có #tet-favicon, apple-touch = /apple-touch-icon.png",
           st["tetFav"] is None and st["noelFav"] is None and st["apple"] == "/apple-touch-icon.png" and not s.errors,
           (st, s.errors))
        s.close()

        print("6. Tết + Noel cùng bật → logo Tết được ưu tiên")
        s = Site(br, html, settings={
            "tet_on": True, "tet_theme": "t01",
            "xmas_on": True, "xmas_theme": "n69", "xmas_logo": True,
        }, wait=2400)
        st = s.js(LOGO_STATE_JS)
        ck("Tết + Noel cùng bật → có #tet-favicon, KHÔNG có #noel-favicon, apple-touch là logo Tết",
           st["tetFav"] is not None and "/tet/logo-tet-192.png" in st["tetFav"]
           and st["noelFav"] is None
           and st["apple"] is not None and "/tet/logo-tet-180.png" in st["apple"]
           and not s.errors,
           (st, s.errors))
        s.close()

        print("7. Chỉ Noel bật (n69) → logo Noel vẫn hoạt động (chống hỏng phần cũ)")
        s = Site(br, html, settings={"xmas_on": True, "xmas_theme": "n69"}, wait=2400)
        st = s.js(LOGO_STATE_JS)
        ck("Chỉ Noel bật → #noel-favicon = /noel/logo-noel-192.png, apple-touch = /noel/logo-noel-180.png, không #tet-favicon",
           st["noelFav"] == "/noel/logo-noel-192.png"
           and st["apple"] == "/noel/logo-noel-180.png"
           and st["tetFav"] is None and not s.errors,
           (st, s.errors))
        s.close()

        print("8. Tết TẮT nhưng xem thử /?tet_try=t01 → có #tet-favicon; bấm tắt xem thử → gỡ logo Tết")
        s = Site(br, html, path="/?tet_try=t01", settings={"tet_on": False, "tet_logo": False}, wait=2200)
        st1 = s.js(LOGO_STATE_JS)
        ck("?tet_try=t01 (kể cả khi tet_on:false, tet_logo:false) → có #tet-favicon và apple-touch logo Tết",
           st1["tetFav"] is not None and "/tet/logo-tet-192.png" in st1["tetFav"]
           and st1["apple"] is not None and "/tet/logo-tet-180.png" in st1["apple"]
           and not s.errors,
           (st1, s.errors))
        s.page.click("#tet-trybar button")
        s.page.wait_for_timeout(500)
        st2 = s.js(LOGO_STATE_JS)
        ck("Bấm tắt xem thử → gỡ #tet-favicon, apple-touch trả về /apple-touch-icon.png",
           st2["tetFav"] is None and st2["apple"] == "/apple-touch-icon.png" and not s.errors,
           (st2, s.errors))
        s.close()

        print("9. Admin › Cài đặt › 🧧 Tết: ô #tet-logo, mặc định checked, tet_logo:false → unchecked, lưu gửi tet_logo:false")
        adm_rpc = """window.__FAKE_HOOK = {
          admin_tet_lixi_get: () => ({ cfg: { on: false, prizes: [] }, stats: { total: 0, won: 0, lost: 0, used: 0, by_pct: [] }, recent: [] })
        }"""
        s = Site(br, html, path="/admin", admin=True, settings={"tet_on": True, "tet_theme": "t01"},
                 rpc_js=adm_rpc, wait=2000, accept_dialogs=True)
        open_admin_tet(s)
        a1 = s.js("""() => {
          const el = document.getElementById('tet-logo');
          return {
            exists: !!el,
            checked: el ? el.checked : null,
            state: (document.getElementById('tet-state') || {}).textContent || '',
            tetFav: !!document.getElementById('tet-favicon')
          };
        }""")
        ck("Admin (chưa có tet_logo): #tet-logo tồn tại, checked=true, trạng thái có 'logo app Tết', admin không gắn #tet-favicon",
           a1["exists"] and a1["checked"] is True and "logo app Tết" in a1["state"] and not a1["tetFav"] and not s.errors,
           (a1, s.errors))
        # Bỏ tích #tet-logo rồi bấm #tet-save → kiểm payload update settings
        s.js("""() => {
          const el = document.getElementById('tet-logo');
          el.checked = false;
          el.dispatchEvent(new Event('change', { bubbles: true }));
        }""")
        s.page.click("#tet-save")
        s.page.wait_for_timeout(600)
        upd = s.js("""() => {
          const calls = (window.__FAKE && window.__FAKE.calls || []).filter(
            c => c.kind === 'from' && c.table === 'settings' && c.op === 'update'
          );
          const last = calls.length ? calls[calls.length - 1] : null;
          return {
            count: calls.length,
            tet_logo: last && last.val && last.val.data ? last.val.data.tet_logo : null,
            state: (document.getElementById('tet-state') || {}).textContent || ''
          };
        }""")
        ck("Admin: bỏ tích #tet-logo rồi bấm #tet-save → payload update settings có tet_logo:false",
           upd["count"] >= 1 and upd["tet_logo"] is False and "logo app Tết" not in upd["state"] and not s.errors,
           (upd, s.errors))
        s.close()

        s = Site(br, html, path="/admin", admin=True, settings={"tet_on": True, "tet_theme": "t01", "tet_logo": False},
                 rpc_js=adm_rpc, wait=2000)
        open_admin_tet(s)
        a2 = s.js("""() => {
          const el = document.getElementById('tet-logo');
          return {
            exists: !!el,
            checked: el ? el.checked : null,
            state: (document.getElementById('tet-state') || {}).textContent || ''
          };
        }""")
        ck("Admin (tet_logo:false): #tet-logo checked=false và trạng thái không ghi 'logo app Tết'",
           a2["exists"] and a2["checked"] is False and "logo app Tết" not in a2["state"] and not s.errors,
           (a2, s.errors))
        s.close()

        br.close()

    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
