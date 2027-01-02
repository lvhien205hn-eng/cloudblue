# -*- coding: utf-8 -*-
"""02/01 · #179 — Kiểm thử tự động mục Phần mềm quản lý máy (blueroblox-site/index.html) & vercel.json.
Chạy: python -X utf8 .github/app-check/test_web_phanmem.py
"""
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import tempfile
import threading
import urllib.parse
from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SITE_DIR = os.path.join(ROOT, "blueroblox-site")
VERCEL_PATH = os.path.join(SITE_DIR, "vercel.json")
INDEX_PATH = os.path.join(SITE_DIR, "index.html")
SHOT_DIR = os.environ.get("CB_SHOT_DIR") or os.path.join(tempfile.gettempdir(), "cb179_shots")

PASS = 0
FAIL = 0
FAILS = []

VI_DIACRITIC_RE = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)

FAKE_PC_JSON = json.dumps({
    "version": "1.999",
    "size": 75497472,
    "date": "2027-01-02T09:49:57Z",
    "setup": "CloudBluePC-Setup.exe",
    "setup_size": 54525952,
})
FAKE_APP_JSON = json.dumps({
    "version": "1.888. CẢNH BÁO DÀI KHÔNG ĐƯỢC HIỆN",
    "ver": "1.888",
    "size": 2411724,
    "date": "2027-01-02T09:48:09Z",
})

UA_WIN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
UA_AND = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
UA_IOS = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"


def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        msg = f"{name} -> {str(extra)[:300]}"
        FAILS.append(msg)
        print(f"  ✗ {msg}")


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class ThreadedServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_server():
    handler = functools.partial(QuietHandler, directory=SITE_DIR)
    srv = ThreadedServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, port


INDEX_BYTES = open(INDEX_PATH, "rb").read()


def setup_routes(page, port, pc_resp=(200, FAKE_PC_JSON), app_resp=(200, FAKE_APP_JSON)):
    def handle(route):
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        if parsed.hostname == "127.0.0.1" and parsed.port == port:
            p = parsed.path
            if p in ("/phan-mem", "/phan-mem/", "/quy-dinh", "/quy-dinh/"):
                route.fulfill(status=200, content_type="text/html; charset=utf-8", body=INDEX_BYTES)
                return
            if p == "/download/pc.json":
                st, body = pc_resp
                route.fulfill(status=st, content_type="application/json", body=body)
                return
            if p == "/download/app.json":
                st, body = app_resp
                route.fulfill(status=st, content_type="application/json", body=body)
                return
            route.continue_()
            return
        # Chặn mọi request ra ngoài 127.0.0.1
        route.abort()

    page.route("**/*", handle)


SUPABASE_STUB = """
window.supabase = {
  createClient: function () {
    const empty = Promise.resolve({ data: [], error: null });
    const q = {
      select: () => q, eq: () => q, neq: () => q, in: () => q, order: () => q, limit: () => q,
      single: () => Promise.resolve({ data: null, error: null }),
      maybeSingle: () => Promise.resolve({ data: null, error: null }),
      then: (res, rej) => empty.then(res, rej),
      catch: (rej) => empty.catch(rej),
    };
    return {
      from: () => q,
      rpc: () => Promise.resolve({ data: null, error: null }),
      auth: {
        getSession: () => Promise.resolve({ data: { session: null }, error: null }),
        getUser: () => Promise.resolve({ data: { user: null }, error: null }),
        onAuthStateChange: () => ({ data: { subscription: { unsubscribe: () => {} } } }),
      },
      channel: () => ({ on: function () { return this; }, subscribe: function () { return this; } }),
    };
  }
};
"""


def new_page(browser, port, width=1366, height=860, theme="light", lang="vi", ua=UA_WIN,
             pc_resp=(200, FAKE_PC_JSON), app_resp=(200, FAKE_APP_JSON), tet_key=None):
    ctx = browser.new_context(viewport={"width": width, "height": height}, user_agent=ua)
    tet_js = f"sessionStorage.setItem('cb_tet_try', '{tet_key}'); sessionStorage.setItem('cb_tet_petals', '0');" if tet_key else ""
    ctx.add_init_script(f"localStorage.setItem('br_lang', '{lang}'); localStorage.setItem('br_theme', '{theme}'); localStorage.setItem('br_appnews', '1'); {tet_js}\n{SUPABASE_STUB}")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    setup_routes(page, port, pc_resp=pc_resp, app_resp=app_resp)
    return ctx, page, errors


def test_vercel():
    print("\n[1] vercel.json")
    raw = open(VERCEL_PATH, "rb").read()
    try:
        data = json.loads(raw.decode("utf-8"))
        ck("vercel.json hợp lệ JSON", True)
    except Exception as e:
        ck("vercel.json hợp lệ JSON", False, e)
        return
    pairs = [(r.get("source"), r.get("destination")) for r in data.get("rewrites", [])]
    ck("rewrite /phan-mem -> /index.html", ("/phan-mem", "/index.html") in pairs, pairs)
    ck("rewrite /quy-dinh -> /index.html", ("/quy-dinh", "/index.html") in pairs, pairs)
    ck("không chặn /huong-dan/ bài viết", all(s not in ("/huong-dan", "/huong-dan/") for s, _ in pairs), pairs)


def test_menu_and_modal(browser, port):
    print("\n[2] Menu, mở/đóng khung, 3 thẻ & phím mũi tên")
    ctx, page, errors = new_page(browser, port, 1366, 860, "light", "vi")
    page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
    page.wait_for_timeout(300)

    pos_info = page.evaluate("""() => {
        const nav = document.querySelector('header.top nav');
        const links = Array.from(nav.querySelectorAll('a'));
        const iCloud = links.findIndex(a => a.id === 'nav-cloud');
        const iSw = links.findIndex(a => a.id === 'nav-sw');
        const iPol = links.findIndex(a => a.getAttribute('href') === '#policy');
        const sw = document.getElementById('nav-sw');
        const r = sw ? sw.getBoundingClientRect() : null;
        return { iCloud, iSw, iPol, hidden: sw ? sw.hidden : true, vis: r && r.width > 0 && r.height > 0, txt: sw ? sw.innerText.trim() : '' };
    }""")
    ck("nav-sw nằm ngay sau nav-cloud và trước #policy",
       pos_info["iCloud"] >= 0 and pos_info["iSw"] == pos_info["iCloud"] + 1 and pos_info["iPol"] == pos_info["iSw"] + 1,
       pos_info)
    ck("nav-sw luôn hiện khi chưa đăng nhập", not pos_info["hidden"] and pos_info["vis"] and pos_info["txt"] == "Phần mềm quản lý máy", pos_info)

    # Bấm menu mở khung
    page.locator("#nav-sw").click()
    page.wait_for_timeout(200)
    ck("bấm nav-sw mở #swbox", page.locator("#swbox").is_visible())
    ck("nav-sw có class .on khi mở", "on" in (page.locator("#nav-sw").get_attribute("class") or ""))

    # 3 thẻ + phím mũi tên
    tabs = page.locator("#swm-tabs [role='tab']")
    ck("có đủ 3 thẻ tab", tabs.count() == 3, tabs.count())
    ck("thẻ 1 đang chọn", tabs.nth(0).get_attribute("aria-selected") == "true")

    tabs.nth(0).focus()
    page.keyboard.press("ArrowRight")
    ck("ArrowRight chuyển sang thẻ 2", page.locator("#swtab-guide").get_attribute("aria-selected") == "true")
    page.keyboard.press("ArrowRight")
    ck("ArrowRight chuyển sang thẻ 3", page.locator("#swtab-rules").get_attribute("aria-selected") == "true")
    page.keyboard.press("ArrowLeft")
    ck("ArrowLeft quay lại thẻ 2", page.locator("#swtab-guide").get_attribute("aria-selected") == "true")

    # Kiểm accordion thẻ 2: mở 1 mục thì mục khác tự đóng
    gds = page.locator("#swm-body details.swm-gd")
    ck("thẻ Hướng dẫn có 9 mục", gds.count() == 9, gds.count())
    gds.nth(0).locator("summary").click()
    gds.nth(1).locator("summary").click()
    open_cnt = page.locator("#swm-body details.swm-gd[open]").count()
    ck("mở mục khác thì mục cũ tự đóng", open_cnt == 1 and gds.nth(1).get_attribute("open") is not None, open_cnt)

    # Đóng bằng nút Đóng
    page.locator("#swm-close").click()
    ck("đóng bằng nút Đóng", not page.locator("#swbox").is_visible())
    ck("đóng xong bỏ .on trên nav-sw", "on" not in (page.locator("#nav-sw").get_attribute("class") or ""))

    # Đóng bằng bấm ra ngoài (backdrop)
    page.locator("#nav-sw").click()
    page.locator("#swbox").click(position={"x": 5, "y": 5})
    ck("đóng bằng bấm ngoài khung", not page.locator("#swbox").is_visible())

    # Đóng bằng phím Escape
    page.locator("#nav-sw").click()
    page.keyboard.press("Escape")
    ck("đóng bằng phím Escape", not page.locator("#swbox").is_visible())
    ck("không lỗi pageerror ở test menu/modal", not errors, errors)
    ctx.close()


def test_routes_and_hash(browser, port):
    print("\n[3] Đường dẫn thẳng #phan-mem, #huong-dan, #quy-dinh, hashchange, /phan-mem, /quy-dinh")
    for h, tab_id in [("#phan-mem", "swtab-apps"), ("#huong-dan", "swtab-guide"), ("#QUY-DINH", "swtab-rules")]:
        ctx, page, errors = new_page(browser, port)
        page.goto(f"http://127.0.0.1:{port}/{h}", wait_until="domcontentloaded")
        page.wait_for_timeout(200)
        ok = page.locator("#swbox").is_visible() and page.locator(f"#{tab_id}").get_attribute("aria-selected") == "true"
        ck(f"tải trang {h} mở đúng thẻ {tab_id}", ok)
        page.keyboard.press("Escape")
        url_after = page.evaluate("() => location.pathname + location.hash")
        ck(f"đóng khung sau {h} bỏ dấu #", url_after == "/", url_after)
        ck(f"không lỗi pageerror ({h})", not errors, errors)
        ctx.close()

    # hashchange
    ctx, page, errors = new_page(browser, port)
    page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
    page.wait_for_timeout(200)
    page.evaluate("() => { location.hash = '#quy-dinh'; }")
    page.wait_for_timeout(150)
    ck("hashchange #quy-dinh mở thẻ 3", page.locator("#swbox").is_visible() and page.locator("#swtab-rules").get_attribute("aria-selected") == "true")
    page.evaluate("() => { location.hash = '#huong-dan'; }")
    page.wait_for_timeout(150)
    ck("hashchange #huong-dan mở thẻ 2", page.locator("#swtab-guide").get_attribute("aria-selected") == "true")
    ctx.close()

    # /phan-mem và /quy-dinh
    for path, tab_id in [("/phan-mem", "swtab-apps"), ("/quy-dinh", "swtab-rules")]:
        ctx, page, errors = new_page(browser, port)
        page.goto(f"http://127.0.0.1:{port}{path}", wait_until="domcontentloaded")
        page.wait_for_timeout(200)
        ok = page.locator("#swbox").is_visible() and page.locator(f"#{tab_id}").get_attribute("aria-selected") == "true"
        ck(f"đường dẫn {path} mở đúng thẻ {tab_id}", ok)
        page.locator("#swm-close").click()
        url_after = page.evaluate("() => location.pathname + location.hash")
        ck(f"đóng khung từ {path} đổi địa chỉ về /", url_after == "/", url_after)
        ctx.close()


def test_metadata_and_ua(browser, port):
    print("\n[4] Số liệu pc.json / app.json (có & 404) và thứ tự thẻ theo UA")
    # 1. Có số liệu giả (VI: dấu phẩy '2,3 MB'; kiểm nút thẻ iOS & Web; kiểm câu mới thẻ Android)
    ctx, page, errors = new_page(browser, port, ua=UA_WIN, lang="vi")
    page.goto(f"http://127.0.0.1:{port}/#phan-mem", wait_until="domcontentloaded")
    page.wait_for_timeout(300)
    txt = page.locator("#swm-body").inner_text()
    win_href = page.locator('[data-swcard="win"] a.btn').get_attribute("href")
    and_txt = page.locator('[data-swcard="android"]').inner_text()
    ios_btns = page.locator('[data-swcard="ios"] .swm-ca > *')
    web_btns = page.locator('[data-swcard="web"] .swm-ca > *')
    ck("pc.json hiển thị phiên bản 1.999 & ngày 02/01/2027", "1.999" in txt and "02/01/2027" in txt, txt[:220])
    ck("pc.json link tới CloudBluePC-Setup.exe & MB", win_href == "/download/CloudBluePC-Setup.exe" and "52 MB" in txt, f"{win_href}")
    ck("app.json dùng trường ver (1.888), KHÔNG hiện câu cảnh báo version", "1.888" in txt and "CẢNH BÁO" not in txt, txt[:300])
    ck("VI số MB dùng dấu phẩy (2,3 MB)", "2,3 MB" in and_txt and "2.3 MB" not in and_txt, and_txt)
    ck("VI thẻ Android có câu mô tả công cụ", "nhiều máy, đổi IP, gửi tệp, cài APK" in and_txt, and_txt)
    ck("thẻ iOS chỉ giữ 1 nút Xem cách cài -> /ios",
       ios_btns.count() == 1 and ios_btns.first.get_attribute("href") == "/ios" and "Xem cách cài" in ios_btns.first.inner_text(),
       ios_btns.count())
    ck("thẻ Web chỉ còn 2 nút Mở bản web & Nhiều máy cùng lúc",
       web_btns.count() == 2
       and web_btns.nth(0).get_attribute("href") == "/play.html"
       and web_btns.nth(1).get_attribute("href") == "/play.html?multi=1"
       and "Cách cài" not in page.locator('[data-swcard="web"]').inner_text(),
       web_btns.count())
    ctx.close()

    # 1b. Tiếng Anh giữ dấu chấm '2.3 MB' & câu Android EN
    ctx, page, errors = new_page(browser, port, ua=UA_WIN, lang="en")
    page.goto(f"http://127.0.0.1:{port}/#phan-mem", wait_until="domcontentloaded")
    page.wait_for_timeout(300)
    and_txt_en = page.locator('[data-swcard="android"]').inner_text()
    ck("EN số MB giữ dấu chấm (2.3 MB)", "2.3 MB" in and_txt_en and "2,3 MB" not in and_txt_en, and_txt_en)
    ck("EN thẻ Android có câu mô tả công cụ", "several machines, change IP, send files, install APKs" in and_txt_en, and_txt_en)
    ctx.close()

    # 2. Cả 2 file 404
    ctx, page, errors = new_page(browser, port, ua=UA_WIN, pc_resp=(404, "not found"), app_resp=(404, "not found"))
    page.goto(f"http://127.0.0.1:{port}/#phan-mem", wait_until="domcontentloaded")
    page.wait_for_timeout(300)
    win_btn = page.locator('[data-swcard="win"] a.btn')
    and_btn = page.locator('[data-swcard="android"] a.btn')
    ck("404 pc.json: nút Windows vẫn bấm được về .zip", win_btn.get_attribute("href") == "/download/CloudBluePC.zip" and "MB" not in win_btn.inner_text())
    ck("404 app.json: nút Android vẫn bấm được về .apk", and_btn.get_attribute("href") == "/download/blueroblox-cloud.apk" and and_btn.get_attribute("download") == "CloudBlue.apk")
    ck("404 không gây pageerror", not errors, errors)
    ctx.close()

    # 3. Thứ tự thẻ theo UA
    for name, ua, first_id in [("Android", UA_AND, "android"), ("iPhone", UA_IOS, "ios"), ("Windows", UA_WIN, "win")]:
        ctx, page, _ = new_page(browser, port, ua=ua)
        page.goto(f"http://127.0.0.1:{port}/#phan-mem", wait_until="domcontentloaded")
        page.wait_for_timeout(200)
        got_first = page.locator("#swm-body .swm-card").first.get_attribute("data-swcard")
        has_badge = page.locator("#swm-body .swm-card").first.locator(".swm-rec").count() == 1
        ck(f"UA {name}: thẻ đầu là {first_id} và có nhãn Hợp với máy bạn", got_first == first_id and has_badge, f"got={got_first}, badge={has_badge}")
        ctx.close()


def test_rules_emdash_and_i18n(browser, port):
    print("\n[5] Nội dung Quy định, không dấu '—', tiếng Anh sạch tiếng Việt")
    for lang in ("vi", "en"):
        ctx, page, errors = new_page(browser, port, lang=lang)
        page.goto(f"http://127.0.0.1:{port}/#phan-mem", wait_until="domcontentloaded")
        page.wait_for_timeout(250)
        for tab_id in ("swtab-apps", "swtab-guide", "swtab-rules"):
            page.locator(f"#{tab_id}").click()
            page.wait_for_timeout(80)
            full_txt = page.locator("#swbox").inner_text()
            ck(f"{lang} {tab_id}: không có dấu gạch dài '—'", "—" not in full_txt)
            # Không dùng emoji mới hơn Unicode 11 (khối U+1FA70..U+1FAFF trở lên, trong đó có 🪪 U+1FAAA)
            newer_em = [ch for ch in full_txt if ord(ch) >= 0x1FA70]
            ck(f"{lang} {tab_id}: không dùng emoji mới hơn Unicode 11", not newer_em and "🪪" not in full_txt, [hex(ord(c)) for c in newer_em])
            if lang == "en":
                m = VI_DIACRITIC_RE.search(full_txt)
                ck(f"en {tab_id}: không còn chữ tiếng Việt", m is None, m.group(0) if m else "")
            if tab_id == "swtab-rules":
                cards = page.locator("#swm-body .swm-lcard").count()
                links = page.locator("#swm-body .swm-links a")
                ok_links = links.count() == 4 and all(
                    links.nth(i).get_attribute("target") == "_blank"
                    and "noopener" in (links.nth(i).get_attribute("rel") or "")
                    and "noreferrer" in (links.nth(i).get_attribute("rel") or "")
                    for i in range(links.count())
                )
                ck(f"{lang} rules: đủ 6 khối luật + 4 link gốc + 02/01/2027 + icon 🔒",
                   cards == 6 and ok_links and "02/01/2027" in full_txt and "🔒" in full_txt,
                   f"cards={cards}, links={links.count()}")
        ck(f"{lang}: không pageerror", not errors, errors)
        ctx.close()


def test_layout_overflow(browser, port):
    print("\n[6] Không tràn ngang ở 360, 390, 768, 1366 px (sáng + tối)")
    for theme in ("light", "dark"):
        for w in (360, 390, 768, 1366):
            ctx, page, errors = new_page(browser, port, width=w, height=844, theme=theme, lang="vi")
            page.goto(f"http://127.0.0.1:{port}/#phan-mem", wait_until="domcontentloaded")
            page.wait_for_timeout(200)
            bad = []
            for tab_id in ("swtab-apps", "swtab-guide", "swtab-rules"):
                page.locator(f"#{tab_id}").click()
                page.wait_for_timeout(60)
                ov = page.evaluate("""() => {
                    const docOv = document.documentElement.scrollWidth > document.documentElement.clientWidth + 1;
                    const dlg = document.querySelector('#swbox .swm-dlg');
                    const body = document.getElementById('swm-body');
                    const dlgOv = dlg ? dlg.scrollWidth > dlg.clientWidth + 1 : false;
                    const bodyOv = body ? body.scrollWidth > body.clientWidth + 1 : false;
                    return { docOv, dlgOv, bodyOv, dsw: document.documentElement.scrollWidth, dcw: document.documentElement.clientWidth, bsw: body ? body.scrollWidth : 0, bcw: body ? body.clientWidth : 0 };
                }""")
                if ov["docOv"] or ov["dlgOv"] or ov["bodyOv"]:
                    bad.append((tab_id, ov))
            ck(f"width {w}px ({theme}): không tràn ngang", not bad and not errors, f"bad={bad}, errs={errors}")
            ctx.close()


def test_tet_and_logged_in_menu(browser, port):
    print("\n[6b] Giao diện Tết (t01, t02) & menu khi đã đăng nhập")
    os.makedirs(SHOT_DIR, exist_ok=True)
    # 1. Giao diện Tết: kiểm tra t01 (light + dark) và t02 (dark)
    for tet_key, theme in [("t01", "dark"), ("t01", "light"), ("t02", "dark")]:
        ctx, page, errors = new_page(browser, port, width=1366, height=860, theme=theme, lang="vi", tet_key=tet_key)
        page.goto(f"http://127.0.0.1:{port}/#phan-mem", wait_until="domcontentloaded")
        page.wait_for_timeout(500)
        has_cls = page.evaluate(f"() => document.documentElement.classList.contains('t{tet_key}')")
        ov = page.evaluate("""() => {
            const dlg = document.querySelector('#swbox .swm-dlg');
            const body = document.getElementById('swm-body');
            return (dlg && dlg.scrollWidth > dlg.clientWidth + 1) || (body && body.scrollWidth > body.clientWidth + 1);
        }""")
        ck(f"Tết {tet_key} ({theme}): kích hoạt thành công & không tràn ngang", has_cls and not ov and not errors, f"cls={has_cls}, ov={ov}, errs={errors}")
        out_apps = os.path.join(SHOT_DIR, f"swm-tet-{tet_key}-{theme}-apps.png")
        page.screenshot(path=out_apps)
        ck(f"chụp swm-tet-{tet_key}-{theme}-apps.png", os.path.isfile(out_apps) and os.path.getsize(out_apps) > 1000)
        page.locator("#swtab-rules").click()
        page.wait_for_timeout(100)
        out_rules = os.path.join(SHOT_DIR, f"swm-tet-{tet_key}-{theme}-rules.png")
        page.screenshot(path=out_rules)
        ck(f"chụp swm-tet-{tet_key}-{theme}-rules.png", os.path.isfile(out_rules) and os.path.getsize(out_rules) > 1000)
        ctx.close()

    # 2. Menu khi khách đã đăng nhập (bỏ hidden của nav-vps, nav-vm, nav-px, nav-cloud) ở 1366x860, 1366x680 và 390x844
    unhide_js = """() => {
        for (const id of ['nav-vps', 'nav-vm', 'nav-px', 'nav-cloud']) {
            const el = document.getElementById(id);
            if (el) el.hidden = false;
        }
    }"""
    for w, h, label, clip in [
        (1366, 860, "1366x860", {"x": 0, "y": 0, "width": 300, "height": 860}),
        (1366, 680, "1366x680", {"x": 0, "y": 0, "width": 300, "height": 680}),
        (390, 844, "390x844", {"x": 0, "y": 0, "width": 390, "height": 240}),
    ]:
        for theme in ("light", "dark"):
            ctx, page, errors = new_page(browser, port, width=w, height=h, theme=theme, lang="vi")
            page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
            page.wait_for_timeout(250)
            page.evaluate(unhide_js)
            if w <= 640:
                page.evaluate("() => { const el = document.getElementById('nav-sw'); if (el) el.scrollIntoView({ inline: 'center', block: 'nearest' }); }")
            page.wait_for_timeout(100)
            nav_ok = page.evaluate("""() => {
                const sw = document.getElementById('nav-sw');
                const pol = document.querySelector('header.top nav a[href="#policy"]');
                if (!sw || !pol) return { ok: false };
                const rSw = sw.getBoundingClientRect();
                const rPol = pol.getBoundingClientRect();
                return { ok: rSw.width > 0 && rSw.height > 0 && rPol.width > 0, swBottom: Math.round(rSw.bottom), polBottom: Math.round(rPol.bottom), vh: window.innerHeight };
            }""")
            out = os.path.join(SHOT_DIR, f"menu-loggedin-{label}-{theme}.png")
            page.screenshot(path=out, clip=clip)
            ck(f"menu đã đăng nhập {label} ({theme}): hiện đủ mục & chụp ảnh",
               nav_ok["ok"] and not errors and os.path.isfile(out) and os.path.getsize(out) > 1000,
               nav_ok)
            ctx.close()


def capture_screenshots(browser, port):
    print(f"\n[7] Chụp ảnh kiểm tra vào {SHOT_DIR}")
    os.makedirs(SHOT_DIR, exist_ok=True)
    # 1. Ảnh thanh menu trái (1366x860 light & dark, vi & en) + mobile menu (390x844)
    for theme in ("light", "dark"):
        for lang in ("vi", "en"):
            ctx, page, _ = new_page(browser, port, 1366, 860, theme=theme, lang=lang)
            page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
            page.wait_for_timeout(250)
            out = os.path.join(SHOT_DIR, f"menu-left-{theme}-{lang}.png")
            page.screenshot(path=out, clip={"x": 0, "y": 0, "width": 300, "height": 540})
            ck(f"chụp menu-left-{theme}-{lang}.png", os.path.isfile(out) and os.path.getsize(out) > 1000)
            ctx.close()

    # 2. Ảnh từng thẻ ở 1366x860 và 390x844, light + dark, vi + en
    combos = [
        (1366, 860, "light", "vi"),
        (1366, 860, "dark", "vi"),
        (1366, 860, "light", "en"),
        (390, 844, "light", "vi"),
        (390, 844, "dark", "vi"),
        (390, 844, "dark", "en"),
    ]
    for w, h, theme, lang in combos:
        ctx, page, _ = new_page(browser, port, w, h, theme=theme, lang=lang)
        page.goto(f"http://127.0.0.1:{port}/#phan-mem", wait_until="domcontentloaded")
        page.wait_for_timeout(250)
        for tab_name, tab_id in [("apps", "swtab-apps"), ("guide", "swtab-guide"), ("rules", "swtab-rules")]:
            page.locator(f"#{tab_id}").click()
            page.wait_for_timeout(100)
            if tab_name == "guide":
                page.locator("#swm-body details.swm-gd").first.locator("summary").click()
                page.wait_for_timeout(60)
            fname = f"swm-{tab_name}-{w}x{h}-{theme}-{lang}.png"
            out = os.path.join(SHOT_DIR, fname)
            page.screenshot(path=out)
            ck(f"chụp {fname}", os.path.isfile(out) and os.path.getsize(out) > 1000)
        ctx.close()


def main():
    srv, port = start_server()
    try:
        test_vercel()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                test_menu_and_modal(browser, port)
                test_routes_and_hash(browser, port)
                test_metadata_and_ua(browser, port)
                test_rules_emdash_and_i18n(browser, port)
                test_layout_overflow(browser, port)
                test_tet_and_logged_in_menu(browser, port)
                capture_screenshots(browser, port)
            finally:
                browser.close()
    finally:
        srv.shutdown()

    total = PASS + FAIL
    print(f"\nTỔNG KẾT: {PASS}/{total} đạt, {FAIL} lỗi")
    if FAILS:
        print("Chi tiết lỗi:")
        for f in FAILS:
            print(" -", f)
        sys.exit(1)


if __name__ == "__main__":
    main()
