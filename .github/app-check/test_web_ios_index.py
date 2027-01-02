# -*- coding: utf-8 -*-
"""02/01 · #168 — Kiểm thử Playwright Chromium cho 3 chỗ sửa hướng dẫn cài iPhone ở blueroblox-site/index.html:
   1. Hộp #iosguide (VI + EN): bỏ 4 bước chữ cũ, 2 nút Để sau / Xem cách cài → /ios.
   2. appPromo nhánh IS_IOS: #ft-app và .appbox đi thẳng tới /ios (không download, không onclick mở hộp).
   3. cpAppDlCard(null) cho 4 trường hợp (iPhone, iPhone đã cài, Mac, Windows), cả VI và EN.
   4. Không lỗi JS mới so với bản gốc (git show HEAD:blueroblox-site/index.html).
   5. Giữ nguyên CRLF toàn tệp và git diff nhỏ trên blueroblox-site/index.html.
   Chạy:  python -X utf8 .github/app-check/test_web_ios_index.py [thư mục gốc repo] [--shots thư_mục_ảnh]"""
import functools
import http.server
import os
import re
import socketserver
import subprocess
import sys
import threading

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

args = sys.argv[1:]
SHOTS_DIR = None
pos_args = []
i = 0
while i < len(args):
    if args[i] == "--shots" and i + 1 < len(args):
        SHOTS_DIR = args[i + 1]
        i += 2
    else:
        pos_args.append(args[i])
        i += 1

ROOT = os.path.abspath(pos_args[0] if pos_args else os.path.join(os.path.dirname(__file__), "..", ".."))
SITE_DIR = os.path.join(ROOT, "blueroblox-site")
INDEX_PATH = os.path.join(SITE_DIR, "index.html")

PASS = 0
FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:320])


UA_IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1"
)
UA_MAC = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Safari/605.1.15"
)
UA_WIN = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# 02/01 · #168: Supabase giả vừa đủ để index.html dựng xong không lỗi mạng ngoài
FAKE_SUPABASE_INIT = r"""
(() => {
  function mkQuery(table) {
    const q = {
      select() { return q; },
      eq() { return q; },
      neq() { return q; },
      in() { return q; },
      not() { return q; },
      gte() { return q; },
      lte() { return q; },
      gt() { return q; },
      lt() { return q; },
      is() { return q; },
      or() { return q; },
      order() { return q; },
      limit() { return q; },
      range() { return q; },
      single() { return q.maybeSingle(); },
      maybeSingle() {
        if (table === "settings") {
          return Promise.resolve({
            data: { data: { notice_on: false, maint_on: false, brand: "CloudBlue" } },
            error: null
          });
        }
        if (table === "cloudphone_pricing") {
          return Promise.resolve({ data: { id: 1, android_versions: "12,9" }, error: null });
        }
        return Promise.resolve({ data: null, error: null });
      },
      then(res, rej) {
        let data = [];
        if (table === "settings") {
          data = [{ key: "site", data: { notice_on: false, maint_on: false, brand: "CloudBlue" } }];
        }
        return Promise.resolve({ data, error: null, count: data.length }).then(res, rej);
      }
    };
    return q;
  }
  const fakeClient = {
    auth: {
      getSession() { return Promise.resolve({ data: { session: null }, error: null }); },
      getUser() { return Promise.resolve({ data: { user: null }, error: null }); },
      onAuthStateChange() { return { data: { subscription: { unsubscribe() {} } } }; },
      signOut() { return Promise.resolve({ error: null }); }
    },
    from(t) { return mkQuery(t); },
    rpc() { return Promise.resolve({ data: null, error: null }); },
    channel() {
      const ch = { on() { return ch; }, subscribe() { return ch; }, unsubscribe() {} };
      return ch;
    },
    removeChannel() {}
  };
  window.supabase = { createClient() { return fakeClient; } };
})();
"""


def make_handler(directory, head_bytes):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=directory, **kw)

        def log_message(self, fmt, *a):
            pass

        def do_GET(self):
            try:
                if self.path.split("?", 1)[0] == "/__head_index.html" and head_bytes is not None:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(head_bytes)))
                    self.end_headers()
                    self.wfile.write(head_bytes)
                    return
                super().do_GET()
            except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                pass

    return Handler


def start_server(directory, head_bytes):
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), make_handler(directory, head_bytes))
    httpd.allow_reuse_address = True
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def attach_offline_routes(page, port):
    local_prefix = f"http://127.0.0.1:{port}"

    def on_route(route):
        url = route.request.url
        if url.startswith(local_prefix):
            route.continue_()
            return
        if "supabase" in url and url.endswith(".js"):
            route.fulfill(status=200, content_type="application/javascript", body="/* mocked supabase */")
            return
        if ".supabase.co" in url:
            route.fulfill(status=200, content_type="application/json", body="[]")
            return
        route.abort()

    page.route("**/*", on_route)


def open_ctx(browser, port, ua, viewport, standalone=False, path="/index.html"):
    ctx = browser.new_context(user_agent=ua, viewport=viewport)
    if standalone:
        ctx.add_init_script("Object.defineProperty(navigator, 'standalone', { value: true, configurable: true });")
    ctx.add_init_script(FAKE_SUPABASE_INIT)
    ctx.add_init_script("try { localStorage.setItem('br_iosnews', '1'); } catch (e) {}")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    attach_offline_routes(page, port)
    page.goto(f"http://127.0.0.1:{port}{path}", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_function("typeof cpAppDlCard === 'function' && typeof setLang === 'function'", timeout=15000)
    page.wait_for_timeout(400)
    return ctx, page, errors


def eval_cpcard(page, lang):
    return page.evaluate(
        """(lg) => {
          setLang(lg);
          const html = cpAppDlCard(null);
          const div = document.createElement('div');
          div.innerHTML = html;
          const btns = Array.from(div.querySelectorAll('.b a')).map(a => ({
            href: a.getAttribute('href'),
            cls: a.className,
            text: a.textContent.trim().replace(/\\s+/g, ' '),
            small: a.querySelector('small') ? a.querySelector('small').textContent.trim() : ''
          }));
          return {
            html,
            title: (div.querySelector('.t b') || {}).textContent || '',
            span: (div.querySelector('.t span') || {}).textContent || '',
            btns
          };
        }""",
        lang,
    )


def main():
    print("1. Kiểm tĩnh CRLF + git diff trên blueroblox-site/index.html")
    raw = open(INDEX_PATH, "rb").read()
    bare_lf = raw.count(b"\n") - raw.count(b"\r\n")
    ck("index.html UTF-8 không BOM", not raw.startswith(b"\xef\xbb\xbf"))
    ck(f"index.html giữ nguyên CRLF toàn tệp (LF trần = {bare_lf})", bare_lf == 0, bare_lf)
    txt = raw.decode("utf-8")
    ck("Không còn <ol class=\"ansteps iossteps\"> trong index.html", 'class="ansteps iossteps"' not in txt)
    ck("Đã bỏ khoá EN cũ ig_steps và got_it", '"ig_steps"' not in txt and '"got_it"' not in txt)

    head_bytes = None
    r_head = subprocess.run(
        ["git", "show", "HEAD:blueroblox-site/index.html"],
        cwd=ROOT,
        capture_output=True,
    )
    if r_head.returncode == 0 and r_head.stdout:
        head_bytes = r_head.stdout
    ck("Đọc được bản gốc HEAD:blueroblox-site/index.html", head_bytes is not None)

    r_stat = subprocess.run(
        ["git", "diff", "--stat", "--", "blueroblox-site/index.html"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    stat_out = (r_stat.stdout or "").strip()
    if stat_out:
        m = re.search(r"blueroblox-site/index\.html\s*\|\s*(\d+)", stat_out)
        n_changed = int(m.group(1)) if m else 999
        files_in_stat = [ln for ln in stat_out.splitlines() if "|" in ln]
        ck(f"git diff --stat chỉ 1 tệp index.html và đổi nhỏ ({n_changed} dòng)",
           len(files_in_stat) == 1 and n_changed <= 40, stat_out)
    else:
        ck("git diff --stat blueroblox-site/index.html sạch (đã commit)", True)

    from playwright.sync_api import sync_playwright

    httpd, port = start_server(SITE_DIR, head_bytes)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                print("2. Kiểm không phát sinh lỗi JS mới so với HEAD")
                for label, ua, vp in [
                    ("iPhone", UA_IPHONE, {"width": 390, "height": 844}),
                    ("Windows", UA_WIN, {"width": 1280, "height": 800}),
                ]:
                    c_old, _, err_old = open_ctx(browser, port, ua, vp, path="/__head_index.html")
                    c_old.close()
                    c_new, _, err_new = open_ctx(browser, port, ua, vp, path="/index.html")
                    c_new.close()
                    new_only = [e for e in err_new if e not in set(err_old)]
                    ck(f"Không có pageerror mới trên {label} (gốc={len(err_old)}, mới={len(err_new)})",
                       len(new_only) == 0, new_only)

                print("3. Kiểm hộp #iosguide + appPromo (#ft-app & .appbox) trên iPhone UA")
                ctx, page, _ = open_ctx(browser, port, UA_IPHONE, {"width": 390, "height": 844})
                try:
                    page.evaluate("setLang('vi'); openIosGuide();")
                    page.wait_for_timeout(150)

                    ig_vi = page.evaluate(
                        """() => {
                          const m = document.getElementById('iosguide');
                          const ok = document.getElementById('ig-ok');
                          const go = m.querySelector('.acts a');
                          const img = m.querySelector('img');
                          return {
                            hidden: m.hidden,
                            hasImg: !!(img && img.getAttribute('src')),
                            title: (m.querySelector('#ig-title') || {}).textContent || '',
                            bodyHtml: (m.querySelector('[data-i18n-html="ig_body"]') || {}).innerHTML || '',
                            olCount: m.querySelectorAll('ol.iossteps, ol').length,
                            hint: (m.querySelector('[data-i18n="ig_hint"]') || {}).textContent || '',
                            okText: ok ? ok.textContent.trim() : '',
                            okCls: ok ? ok.className : '',
                            goText: go ? go.textContent.trim() : '',
                            goHref: go ? go.getAttribute('href') : '',
                            goCls: go ? go.className : '',
                            actCount: m.querySelectorAll('.acts > *').length
                          };
                        }"""
                    )
                    ck("#iosguide mở được và giữ ảnh + tiêu đề VI",
                       not ig_vi["hidden"] and ig_vi["hasImg"] and ig_vi["title"] == "📱 Cài CloudBlue lên iPhone", ig_vi)
                    ck("#iosguide VI thân đúng chữ yêu cầu",
                       ig_vi["bodyHtml"] == "Cài ra màn hình chính để dùng như <b>app thật</b>: mở toàn màn hình, thuê, gia hạn và điều khiển điện thoại đám mây ngay trên iPhone. Miễn phí, không cần App Store.",
                       ig_vi["bodyHtml"])
                    ck("#iosguide không còn <ol class=\"iossteps\">", ig_vi["olCount"] == 0, ig_vi["olCount"])
                    ck("#iosguide VI hint đúng chữ",
                       ig_vi["hint"] == "Có hình chỉ từng nút, chưa tới 1 phút.", ig_vi["hint"])
                    ck("#iosguide VI có đúng 2 nút: Để sau (ghost) và Xem cách cài (chính → /ios)",
                       ig_vi["actCount"] == 2
                       and ig_vi["okText"] == "Để sau" and "ghost" in ig_vi["okCls"]
                       and ig_vi["goText"] == "Xem cách cài" and ig_vi["goHref"] == "/ios" and "ghost" not in ig_vi["goCls"],
                       ig_vi)

                    if SHOTS_DIR:
                        os.makedirs(SHOTS_DIR, exist_ok=True)
                        page.evaluate("document.documentElement.dataset.theme = 'light';")
                        page.wait_for_timeout(150)
                        page.screenshot(path=os.path.join(SHOTS_DIR, "de4-ios-modal-light.png"))
                        page.evaluate("document.documentElement.dataset.theme = 'dark';")
                        page.wait_for_timeout(150)
                        page.screenshot(path=os.path.join(SHOTS_DIR, "de4-ios-modal-dark.png"))
                        page.evaluate("document.documentElement.dataset.theme = 'light';")

                    # Bản tiếng Anh
                    page.evaluate("setLang('en');")
                    page.wait_for_timeout(150)
                    ig_en = page.evaluate(
                        """() => {
                          const m = document.getElementById('iosguide');
                          const ok = document.getElementById('ig-ok');
                          const go = m.querySelector('.acts a');
                          return {
                            title: (m.querySelector('#ig-title') || {}).textContent || '',
                            bodyHtml: (m.querySelector('[data-i18n-html="ig_body"]') || {}).innerHTML || '',
                            hint: (m.querySelector('[data-i18n="ig_hint"]') || {}).textContent || '',
                            okText: ok ? ok.textContent.trim() : '',
                            goText: go ? go.textContent.trim() : '',
                            goHref: go ? go.getAttribute('href') : ''
                          };
                        }"""
                    )
                    ck("#iosguide EN thân đúng chữ yêu cầu",
                       ig_en["bodyHtml"] == "Add it to your Home Screen and use it like a <b>real app</b>: full screen, rent, renew and control your cloud phones right on iPhone. Free, no App Store needed.",
                       ig_en["bodyHtml"])
                    ck("#iosguide EN hint đúng chữ",
                       ig_en["hint"] == "Pictures show every tap, under a minute.", ig_en["hint"])
                    ck("#iosguide EN 2 nút: Later & Show me how → /ios",
                       ig_en["okText"] == "Later" and ig_en["goText"] == "Show me how" and ig_en["goHref"] == "/ios",
                       ig_en)

                    if SHOTS_DIR:
                        page.screenshot(path=os.path.join(SHOTS_DIR, "de4-ios-modal-en.png"))

                    # Bấm nút Để sau đóng hộp
                    page.click("#ig-ok")
                    page.wait_for_timeout(100)
                    ck("Bấm #ig-ok đóng hộp #iosguide", page.evaluate("document.getElementById('iosguide').hidden === true"))

                    # Kiểm appPromo (#ft-app và .appbox)
                    promo = page.evaluate(
                        """() => {
                          const ftLi = document.getElementById('ft-app');
                          const ftA = ftLi ? ftLi.querySelector('a') : null;
                          const boxes = Array.from(document.querySelectorAll('.appbox')).map(b => {
                            const a = b.querySelector('a');
                            return {
                              hidden: b.hidden,
                              href: a ? a.getAttribute('href') : null,
                              hasDownload: a ? a.hasAttribute('download') : null,
                              hasOnclick: a ? typeof a.onclick === 'function' : null
                            };
                          });
                          return {
                            ftHidden: ftLi ? ftLi.hidden : null,
                            ftHref: ftA ? ftA.getAttribute('href') : null,
                            ftDownload: ftA ? ftA.hasAttribute('download') : null,
                            ftOnclick: ftA ? typeof ftA.onclick === 'function' : null,
                            boxes
                          };
                        }"""
                    )
                    ck("#ft-app trên iPhone hiện và trỏ thẳng /ios (không download, không onclick)",
                       promo["ftHidden"] is False and promo["ftHref"] == "/ios"
                       and promo["ftDownload"] is False and promo["ftOnclick"] is False, promo)
                    m_promo = re.search(r"if \(IS_IOS\) \{[\s\S]*?return;\r?\n  \}", txt)
                    promo_src = m_promo.group(0) if m_promo else ""
                    ck("appPromo nhánh IS_IOS cập nhật .appbox đi thẳng /ios (không download, không onclick)",
                       '.querySelectorAll(".appbox")' in promo_src
                       and 'a.removeAttribute("download"); a.href = "/ios"; a.onclick = null;' in promo_src
                       and "openIosGuide();" in promo_src,  # vẫn giữ hộp tự hiện lần đầu (br_iosnews)
                       promo_src[:300])

                    print("4. Kiểm cpAppDlCard(null) — 4 trường hợp (VI + EN)")
                    # 4a. iPhone (Safari, chưa cài)
                    c_iv = eval_cpcard(page, "vi")
                    c_ie = eval_cpcard(page, "en")
                    ck("cpAppDlCard iPhone VI: đúng câu mẹo + nút chính /ios đầu hàng + Mở trang điều khiển ghost",
                       "Cài ra màn hình chính để mở toàn màn hình như app." in c_iv["span"]
                       and len(c_iv["btns"]) >= 2
                       and c_iv["btns"][0]["href"] == "/ios"
                       and "ghost" not in c_iv["btns"][0]["cls"]
                       and "Cài lên iPhone, iPad" in c_iv["btns"][0]["text"]
                       and c_iv["btns"][1]["href"] == "/play.html"
                       and "ghost" in c_iv["btns"][1]["cls"],
                       c_iv)
                    ck("cpAppDlCard iPhone EN: đúng câu mẹo + nút chính /ios đầu hàng + Open the controller ghost",
                       "Install it on your Home Screen to open it full screen like an app." in c_ie["span"]
                       and len(c_ie["btns"]) >= 2
                       and c_ie["btns"][0]["href"] == "/ios"
                       and "ghost" not in c_ie["btns"][0]["cls"]
                       and "Install on iPhone, iPad" in c_ie["btns"][0]["text"]
                       and c_ie["btns"][1]["href"] == "/play.html"
                       and "ghost" in c_ie["btns"][1]["cls"],
                       c_ie)

                    if SHOTS_DIR:
                        page.evaluate(
                            """() => {
                              setLang('vi');
                              document.documentElement.dataset.theme = 'light';
                              let box = document.getElementById('__shot_cp');
                              if (!box) {
                                box = document.createElement('div');
                                box.id = '__shot_cp';
                                box.style.cssText = 'position:fixed;inset:0;z-index:9999;background:var(--bg,#f5f7fb);padding:16px;overflow:auto;';
                                document.body.appendChild(box);
                              }
                              box.innerHTML = '<div class="cpapphelp">' + cpAppDlCard(null) + '</div>';
                            }"""
                        )
                        page.wait_for_timeout(150)
                        page.locator("#__shot_cp .cpappdl").screenshot(path=os.path.join(SHOTS_DIR, "de4-cpappdl-iphone.png"))
                finally:
                    ctx.close()

                # 4b. iPhone đã cài (standalone)
                ctx, page, _ = open_ctx(browser, port, UA_IPHONE, {"width": 390, "height": 844}, standalone=True)
                try:
                    c_sv = eval_cpcard(page, "vi")
                    c_se = eval_cpcard(page, "en")
                    ck("cpAppDlCard iPhone đã cài VI: bỏ câu mẹo, không nút /ios, nút Mở trang điều khiển là chính",
                       "Cài ra màn hình chính" not in c_sv["span"] and "Mẹo trên iPhone" not in c_sv["span"]
                       and all(b["href"] != "/ios" for b in c_sv["btns"])
                       and c_sv["btns"][0]["href"] == "/play.html" and "ghost" not in c_sv["btns"][0]["cls"],
                       c_sv)
                    ck("cpAppDlCard iPhone đã cài EN: bỏ câu mẹo, không nút /ios, nút Open the controller là chính",
                       "Install it on your Home Screen" not in c_se["span"] and "Tip on iPhone" not in c_se["span"]
                       and all(b["href"] != "/ios" for b in c_se["btns"])
                       and c_se["btns"][0]["href"] == "/play.html" and "ghost" not in c_se["btns"][0]["cls"],
                       c_se)
                finally:
                    ctx.close()

                # 4c. Mac
                ctx, page, _ = open_ctx(browser, port, UA_MAC, {"width": 1280, "height": 800})
                try:
                    c_mv = eval_cpcard(page, "vi")
                    c_me = eval_cpcard(page, "en")
                    ck("cpAppDlCard Mac VI: bỏ câu mẹo, không nút /ios, nút Mở trang điều khiển là chính",
                       "Cài ra màn hình chính" not in c_mv["span"] and "Mẹo trên iPhone" not in c_mv["span"]
                       and all(b["href"] != "/ios" for b in c_mv["btns"])
                       and c_mv["btns"][0]["href"] == "/play.html" and "ghost" not in c_mv["btns"][0]["cls"],
                       c_mv)
                    ck("cpAppDlCard Mac EN: bỏ câu mẹo, không nút /ios, nút Open the controller là chính",
                       "Install it on your Home Screen" not in c_me["span"] and "Tip on iPhone" not in c_me["span"]
                       and all(b["href"] != "/ios" for b in c_me["btns"])
                       and c_me["btns"][0]["href"] == "/play.html" and "ghost" not in c_me["btns"][0]["cls"],
                       c_me)
                finally:
                    ctx.close()

                # 4d. Windows (PC)
                ctx, page, _ = open_ctx(browser, port, UA_WIN, {"width": 1280, "height": 800})
                try:
                    c_wv = eval_cpcard(page, "vi")
                    c_we = eval_cpcard(page, "en")
                    ios_v = next((b for b in c_wv["btns"] if b["href"] == "/ios"), None)
                    ios_e = next((b for b in c_we["btns"] if b["href"] == "/ios"), None)
                    ck("cpAppDlCard Windows VI: nút ios → /ios, chữ '🍎 iPhone · iPad cài từ Safari'",
                       ios_v is not None and "iPhone · iPad" in ios_v["text"] and "Mac" not in ios_v["text"]
                       and ios_v["small"] == "cài từ Safari",
                       c_wv["btns"])
                    ck("cpAppDlCard Windows EN: nút ios → /ios, chữ '🍎 iPhone · iPad install from Safari'",
                       ios_e is not None and "iPhone · iPad" in ios_e["text"] and "Mac" not in ios_e["text"]
                       and ios_e["small"] == "install from Safari",
                       c_we["btns"])

                    if SHOTS_DIR:
                        page.evaluate(
                            """() => {
                              setLang('vi');
                              document.documentElement.dataset.theme = 'light';
                              let box = document.getElementById('__shot_cp');
                              if (!box) {
                                box = document.createElement('div');
                                box.id = '__shot_cp';
                                box.style.cssText = 'position:fixed;inset:0;z-index:9999;background:var(--bg,#f5f7fb);padding:24px;overflow:auto;';
                                document.body.appendChild(box);
                              }
                              box.innerHTML = '<div style="max-width:960px;margin:0 auto" class="cpapphelp">' + cpAppDlCard(null) + '</div>';
                            }"""
                        )
                        page.wait_for_timeout(150)
                        page.locator("#__shot_cp .cpappdl").screenshot(path=os.path.join(SHOTS_DIR, "de4-cpappdl-pc.png"))
                finally:
                    ctx.close()
            finally:
                browser.close()
    finally:
        httpd.shutdown()

    total = PASS + FAIL
    print(f"\nKẾT QUẢ: {PASS}/{total} đạt" + (f" ({FAIL} lỗi)" if FAIL else " — TOÀN BỘ ĐẠT"))
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
