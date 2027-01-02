# -*- coding: utf-8 -*-
"""02/01 · #168 — Kiểm thử tự động trang hướng dẫn cài iOS (blueroblox-site/ios.html) & vercel.json.
Chạy: python -X utf8 .github/app-check/test_web_ios_cai.py
"""
import functools
import http.server
import json
import os
import re
import socketserver
import sys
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
IOS_HTML_PATH = os.path.join(SITE_DIR, "ios.html")
SHOT_DIR = os.environ.get("CB_SHOT_DIR", r"E:\tmp\cb168\anh")

PASS = 0
FAIL = 0
FAILS = []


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


# 1x1 PNG hợp lệ (dùng giả lập ảnh bước webp/png trong bài thử d)
FAKE_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


def make_svg_img(w=400, h=240):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f'<rect width="{w}" height="{h}" fill="#dbeafe"/>'
        f'<rect x="20" y="20" width="{w-40}" height="{h-40}" rx="16" fill="#ffffff" stroke="#93c5fd" stroke-width="2"/>'
        f'</svg>'
    ).encode("utf-8")


def srgb_to_lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rel_lum(rgb):
    r, g, b = rgb
    return 0.2126 * srgb_to_lin(r) + 0.7152 * srgb_to_lin(g) + 0.0722 * srgb_to_lin(b)


def contrast_ratio(c1, c2):
    l1 = rel_lum(c1)
    l2 = rel_lum(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def parse_rgb(css_color):
    m = re.match(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([0-9.]+))?\s*\)", css_color or "")
    if not m:
        return None
    a = float(m.group(4)) if m.group(4) is not None else 1.0
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), a)


def blend(fg, bg):
    a = fg[3]
    return (
        round(fg[0] * a + bg[0] * (1 - a)),
        round(fg[1] * a + bg[1] * (1 - a)),
        round(fg[2] * a + bg[2] * (1 - a)),
    )


def parse_gradient_colors(bg_image):
    colors = []
    for m in re.finditer(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([0-9.]+))?\s*\)", bg_image or ""):
        a = float(m.group(4)) if m.group(4) is not None else 1.0
        colors.append((int(m.group(1)), int(m.group(2)), int(m.group(3)), a))
    return colors


def setup_routes(context, port, supabase_payload="[]", fake_ios_img=None):
    def handle(route):
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        if parsed.hostname == "127.0.0.1" and parsed.port == port:
            if fake_ios_img and parsed.path.startswith("/ios-hinh/"):
                res = fake_ios_img(parsed.path)
                if res is not None:
                    status, ctype, body = res
                    route.fulfill(status=status, content_type=ctype, body=body)
                    return
            route.continue_()
            return
        if "supabase.co/rest/v1/settings" in url:
            route.fulfill(status=200, content_type="application/json", body=supabase_payload)
            return
        if "fonts.googleapis.com" in url:
            route.fulfill(status=200, content_type="text/css", body="/* mocked font */")
            return
        # Chặn mọi yêu cầu ra ngoài khác
        route.abort()

    context.route("**/*", handle)


def thu_url(port, cfg):
    q = urllib.parse.quote(json.dumps(cfg, separators=(",", ":")))
    return f"http://127.0.0.1:{port}/ios.html?thu={q}"


def test_g_vercel():
    print("\n[g] vercel.json")
    raw = open(VERCEL_PATH, "rb").read()
    try:
        data = json.loads(raw.decode("utf-8"))
        ck("vercel.json hợp lệ JSON", True)
    except Exception as e:
        ck("vercel.json hợp lệ JSON", False, e)
        return
    rewrites = data.get("rewrites", [])
    pairs = [(r.get("source"), r.get("destination")) for r in rewrites]
    for src in ("/ios", "/iphone", "/ipad"):
        ck(f"rewrite {src} -> /ios.html", (src, "/ios.html") in pairs, pairs)
    # Kiểm không có dấu gạch ngang dài — trong chữ hiển thị ios.html
    html = open(IOS_HTML_PATH, "r", encoding="utf-8").read()
    # Bỏ chú thích HTML/JS trước khi kiểm em-dash trong chuỗi chữ
    no_comments = re.sub(r"/\*[\s\S]*?\*/", "", html)
    no_comments = re.sub(r"<!--[\s\S]*?-->", "", no_comments)
    ck("ios.html không dùng dấu '—' trong chữ cho khách", "—" not in no_comments)


def test_a_nhan(page, port):
    print("\n[a] nhan() với 24 UA thật")
    page.goto(f"http://127.0.0.1:{port}/ios.html", wait_until="domcontentloaded")
    cases = [
        # (name, input, expected)
        ("iPhone Safari iOS 15", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.6 Mobile/15E148 Safari/604.1", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 15, "br": "safari", "app": False, "installed": False}),
        ("iPhone Safari iOS 16", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Mobile/15E148 Safari/604.1", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 16, "br": "safari", "app": False, "installed": False}),
        ("iPhone Safari iOS 17", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 17, "br": "safari", "app": False, "installed": False}),
        ("iPhone Safari iOS 18", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 18, "br": "safari", "app": False, "installed": False}),
        ("iPhone Safari iOS 26 (OS 18_6 đông băng)", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 26, "br": "safari", "app": False, "installed": False}),
        ("iPhone Safari iOS 27", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/27.1 Mobile/15E148 Safari/604.1", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 27, "br": "safari", "app": False, "installed": False}),
        ("iPod Safari", {"ua": "Mozilla/5.0 (iPod touch; CPU iPhone OS 15_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.0 Mobile/15E148 Safari/604.1", "platform": "iPod", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 15, "br": "safari", "app": False, "installed": False}),
        ("iPad UA cổ", {"ua": "Mozilla/5.0 (iPad; CPU OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1", "platform": "iPad", "touch": 5, "standalone": False}, {"os": "ipad", "ver": 17, "br": "safari", "app": False, "installed": False}),
        ("iPad kiểu MacIntel + touch>1 (iOS 26)", {"ua": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15", "platform": "MacIntel", "touch": 5, "standalone": False}, {"os": "ipad", "ver": 26, "br": "safari", "app": False, "installed": False}),
        ("iPhone Chrome CriOS", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/131.0.6778.73 Mobile/15E148 Safari/604.1", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 18, "br": "chrome", "app": False, "installed": False}),
        ("iPhone Edge EdgiOS", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 EdgiOS/130.0.2849.80 Mobile/15E148 Safari/605.1.15", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 18, "br": "edge", "app": False, "installed": False}),
        ("iPhone Firefox FxiOS", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) FxiOS/132.0 Mobile/15E148 Safari/605.1.15", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 17, "br": "firefox", "app": False, "installed": False}),
        ("iPhone Opera OPT", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) OPT/4.2.1 Mobile/15E148 Safari/604.1", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 17, "br": "opera", "app": False, "installed": False}),
        ("iPhone Cốc Cốc", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) coc_coc_browser/120.0 Mobile/15E148 Safari/604.1", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 18, "br": "coccoc", "app": False, "installed": False}),
        ("iPhone Zalo", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Zalo iOS/24.10.01", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 18, "br": "zalo", "app": True, "installed": False}),
        ("iPhone Facebook FBAN", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/22B83 [FBAN/FBIOS;FBAV/488.0.0.45.107]", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 18, "br": "facebook", "app": True, "installed": False}),
        ("iPhone Messenger", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/22B83 [FBAN/MessengerForiOS;FBAV/482.0]", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 18, "br": "messenger", "app": True, "installed": False}),
        ("iPhone Instagram", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/22C152 Instagram 357.0.0.35.90", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 18, "br": "instagram", "app": True, "installed": False}),
        ("iPhone TikTok", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/21G80 BytedanceWebview/d8a21c6", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 17, "br": "tiktok", "app": True, "installed": False}),
        ("iPhone LINE", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Safari Line/14.18.0", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 18, "br": "line", "app": True, "installed": False}),
        ("iPhone Google GSA", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) GSA/345.0.698788712 Mobile/15E148 Safari/604.1", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 18, "br": "google", "app": True, "installed": False}),
        ("iPhone WKWebView trơn", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148", "platform": "iPhone", "touch": 5, "standalone": False}, {"os": "iphone", "ver": 18, "br": "inapp", "app": True, "installed": False}),
        ("Android Chrome", {"ua": "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36", "platform": "Linux armv8l", "touch": 5, "standalone": False}, {"os": "android", "ver": 0, "br": "chrome", "app": False, "installed": False}),
        ("Windows Chrome", {"ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36", "platform": "Win32", "touch": 0, "standalone": False}, {"os": "pc", "ver": 0, "br": "chrome", "app": False, "installed": False}),
        ("Mac Safari (touch=0)", {"ua": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15", "platform": "MacIntel", "touch": 0, "standalone": False}, {"os": "mac", "ver": 18, "br": "safari", "app": False, "installed": False}),
        ("iPhone standalone installed", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1", "platform": "iPhone", "touch": 5, "standalone": True}, {"os": "iphone", "ver": 26, "br": "safari", "app": False, "installed": True}),
    ]
    for name, inp, exp in cases:
        got = page.evaluate("e => window.__ios.nhan(e)", inp)
        ck(f"nhan: {name}", got == exp, f"got={got}, exp={exp}")


def test_b_cases(browser, port):
    print("\n[b] Tình huống A..H × (vi, en)")
    envs = {
        "A": ({"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1", "standalone": True}, "Đã cài xong", "Installed", 0, "/play.html"),
        "B": ({"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1"}, "Làm theo 4 bước", "Follow these 4 steps", 4, None),
        "C": ({"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.6 Mobile/15E148 Safari/604.1"}, "Làm theo 4 bước", "Follow these 4 steps", 4, None),
        "D": ({"ua": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15", "platform": "MacIntel", "touch": 5}, "Làm theo 4 bước", "Follow these 4 steps", 4, None),
        "E": ({"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Zalo iOS/24.10"}, "Bạn đang xem trong Zalo", "You're viewing this in Zalo", 0, "x-safari-https://cloudblue.vn/ios"),
        "F": ({"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 CriOS/131.0 Mobile/15E148 Safari/604.1"}, "Bạn đang dùng Chrome", "You're using Chrome", 4, "x-safari-https://cloudblue.vn/ios"),
        "G": ({"ua": "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36"}, "Máy này là Android", "This is an Android device", 0, "/"),
        "H": ({"ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36", "platform": "Win32"}, "Mở trang này trên iPhone", "Open this page on your iPhone", 0, None),
    }
    for lang in ("vi", "en"):
        ctx = browser.new_context(viewport={"width": 390, "height": 844})
        setup_routes(ctx, port)
        ctx.add_init_script(f"localStorage.setItem('br_lang', '{lang}'); localStorage.setItem('br_theme', 'light');")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)

        for code, (thu, h2_vi, h2_en, n_steps, href) in envs.items():
            errors.clear()
            page.goto(thu_url(port, thu), wait_until="networkidle")
            exp_h2 = h2_vi if lang == "vi" else h2_en
            got_h2 = page.locator("#cai h2").first.inner_text().strip()
            got_steps = page.locator("#cai .step").count()
            ok_href = True
            got_href = None
            if href is not None:
                a = page.locator("#cai a.btn").first
                got_href = a.get_attribute("href") if a.count() else None
                ok_href = (got_href == href)
            ck(
                f"case {code} ({lang}): h2, {n_steps} steps, href, no console err",
                got_h2 == exp_h2 and got_steps == n_steps and ok_href and not errors,
                f"h2={got_h2!r} (exp {exp_h2!r}), steps={got_steps}, href={got_href!r}, errs={errors}",
            )
            if code == "C":
                note = page.locator("#cai .note").inner_text()
                ck(f"case C iOS 15 ({lang}): có cảnh báo iOS cũ", "iOS 15" in note, note)
            if code == "H":
                page.locator("#btn-prev").click()
                prev_steps = page.locator("#cai .prev-wrap .step").count()
                ck(f"case H ({lang}): nút Xem trước bung 4 bước", prev_steps == 4, prev_steps)
        ctx.close()


def test_c_layout(browser, port):
    print("\n[c] Bố cục không tràn ngang, nút >= 44px, chữ không bị cắt")
    widths = [320, 375, 430, 768, 1024, 1440]
    thu_b = {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1"}
    thu_e = {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Zalo iOS/24.10"}

    ctx = browser.new_context()
    setup_routes(ctx, port)
    ctx.add_init_script("localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_theme', 'light');")
    page = ctx.new_page()

    for w in widths:
        page.set_viewport_size({"width": w, "height": 844})
        for tag, thu in (("B", thu_b), ("E", thu_e)):
            page.goto(thu_url(port, thu), wait_until="networkidle")
            res = page.evaluate("""() => {
                const overflowX = document.documentElement.scrollWidth > document.documentElement.clientWidth;
                const badBtns = [];
                document.querySelectorAll('button, a.btn, summary').forEach(el => {
                    if (el.offsetParent === null) return;
                    const r = el.getBoundingClientRect();
                    if (r.height < 44) badBtns.push({txt: el.innerText.trim().slice(0,30), h: r.height});
                });
                const clipped = [];
                document.querySelectorAll('h1,h2,h3,p,a,button,summary,li').forEach(el => {
                    if (el.offsetParent === null) return;
                    if (el.scrollWidth > el.clientWidth + 1) {
                        clipped.push({tag: el.tagName, txt: el.innerText.trim().slice(0,30), sw: el.scrollWidth, cw: el.clientWidth});
                    }
                });
                return {overflowX, badBtns, clipped};
            }""")
            ck(
                f"width {w}px case {tag}: no overflow, btns>=44, no clip",
                (not res["overflowX"]) and (not res["badBtns"]) and (not res["clipped"]),
                res,
            )
    ctx.close()


def test_d_hinh(browser, port):
    print("\n[d] Ảnh bước HINH + vòng khoanh % + ảnh lỗi ẩn figure")
    svg_ok = make_svg_img(400, 240)

    def fake_img(path):
        if path == "/ios-hinh/26-1-vi.webp":
            return (200, "image/svg+xml", svg_ok)
        if path == "/ios-hinh/26-2-vi.webp":
            return (404, "text/plain", b"not found")
        return None

    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    setup_routes(ctx, port, fake_ios_img=fake_img)
    ctx.add_init_script("""
        localStorage.setItem('br_lang', 'vi');
        localStorage.setItem('br_theme', 'light');
        window.HINH = {
            "26-1": { vi: { w: 400, h: 240, v: [10, 20, 30, 25] } },
            "26-2": { vi: { w: 400, h: 240, v: [50, 50, 20, 20] } }
        };
    """)
    page = ctx.new_page()
    thu_b = {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1"}
    page.goto(thu_url(port, thu_b), wait_until="networkidle")
    page.wait_for_timeout(300)

    res = page.evaluate("""() => {
        const figs = Array.from(document.querySelectorAll('#cai figure.pic'));
        if (figs.length !== 2) return {count: figs.length};
        const img0 = figs[0].querySelector('img');
        const v0 = figs[0].querySelector('.vong');
        const ir = img0.getBoundingClientRect();
        const vr = v0.getBoundingClientRect();
        const pct = {
            left: (vr.left - ir.left) / ir.width * 100,
            top: (vr.top - ir.top) / ir.height * 100,
            w: vr.width / ir.width * 100,
            h: vr.height / ir.height * 100
        };
        return {
            count: figs.length,
            fig0Visible: !figs[0].hidden && ir.width > 0 && ir.height > 0,
            fig1Hidden: figs[1].hidden === true,
            pct
        };
    }""")
    ok_pct = (
        res.get("count") == 2
        and res.get("fig0Visible")
        and abs(res["pct"]["left"] - 10) < 1.5
        and abs(res["pct"]["top"] - 20) < 1.5
        and abs(res["pct"]["w"] - 30) < 1.5
        and abs(res["pct"]["h"] - 25) < 1.5
    )
    ck("HINH ảnh hợp lệ + khung khoanh đúng %", ok_pct, res)
    ck("HINH ảnh lỗi -> figure ẩn", res.get("fig1Hidden") is True, res)
    ctx.close()


def test_e_official_links(browser, port):
    print("\n[e] Link TestFlight / App Store & chặn link lạ")
    thu_b = {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1"}
    scenarios = [
        ("TestFlight hợp lệ", '[{"ios":"https://testflight.apple.com/join/AbCd1234"}]', True, "Cài qua TestFlight"),
        ("App Store hợp lệ", '[{"ios":"https://apps.apple.com/vn/app/cloudblue/id123456789"}]', True, "Tải trên App Store"),
        ("Link javascript: bị chặn", '[{"ios":"javascript:alert(1)"}]', False, ""),
        ("Link tên miền lạ bị chặn", '[{"ios":"https://evil.example.com/app"}]', False, ""),
    ]
    for name, payload, expect_show, btn_txt in scenarios:
        ctx = browser.new_context(viewport={"width": 390, "height": 844})
        setup_routes(ctx, port, supabase_payload=payload)
        ctx.add_init_script("localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_theme', 'light');")
        page = ctx.new_page()
        page.goto(thu_url(port, thu_b), wait_until="networkidle")
        page.wait_for_timeout(200)
        link_visible = page.locator("#link").is_visible()
        has_details = page.locator("#cai > details.alt-cai").count() == 1
        tro_hidden = not page.locator("#tro").is_visible()
        if expect_show:
            got_txt = page.locator("#link a.btn").inner_text().strip()
            ck(name, link_visible and has_details and tro_hidden and got_txt == btn_txt, f"vis={link_visible}, det={has_details}, tro_hid={tro_hidden}, txt={got_txt!r}")
        else:
            ck(name, (not link_visible) and (not has_details), f"vis={link_visible}, det={has_details}")
        ctx.close()


def test_f_contrast(browser, port):
    print("\n[f] Tương phản Sáng + Tối >= 4.5")
    thu_e = {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Zalo iOS/24.10"}
    thu_b = {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1"}
    for theme in ("light", "dark"):
        ctx = browser.new_context(viewport={"width": 390, "height": 844})
        setup_routes(ctx, port)
        ctx.add_init_script(f"localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_theme', '{theme}');")
        page = ctx.new_page()
        worst_text = (99.0, "")
        worst_btn = (99.0, "")
        for thu in (thu_b, thu_e):
            page.goto(thu_url(port, thu), wait_until="networkidle")
            items = page.evaluate("""() => {
                function effBg(el) {
                    let cur = el;
                    while (cur) {
                        const cs = getComputedStyle(cur);
                        if (cs.backgroundImage && cs.backgroundImage.includes('gradient')) {
                            return {grad: cs.backgroundImage, bg: cs.backgroundColor};
                        }
                        const bg = cs.backgroundColor;
                        if (bg && bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent') {
                            return {grad: '', bg};
                        }
                        cur = cur.parentElement;
                    }
                    return {grad: '', bg: 'rgb(255, 255, 255)'};
                }
                const out = [];
                document.querySelectorAll('h1,h2,h3,p,a,button,summary,li,#tro,.num,.chip').forEach(el => {
                    if (el.offsetParent === null) return;
                    const txt = el.innerText.trim();
                    if (!txt) return;
                    const cs = getComputedStyle(el);
                    const b = effBg(el);
                    const isBtn = el.matches('a.btn, button.btn, #tro, .num');
                    out.push({txt: txt.slice(0, 32), color: cs.color, bg: b.bg, grad: b.grad, isBtn});
                });
                return out;
            }""")
            base_bg = (230, 243, 255) if theme == "light" else (7, 18, 38)
            for it in items:
                fg = parse_rgb(it["color"])
                if not fg:
                    continue
                if it["grad"] and it["isBtn"]:
                    stops = parse_gradient_colors(it["grad"])
                    if stops:
                        # Tính theo đầu nhạt nhất (độ sáng lớn nhất cho chữ trắng)
                        ratios = [contrast_ratio(fg[:3], blend(s, base_bg)) for s in stops]
                        ratio = min(ratios)
                    else:
                        continue
                else:
                    bg = parse_rgb(it["bg"])
                    if not bg:
                        continue
                    eff_bg = blend(bg, base_bg)
                    eff_fg = blend(fg, eff_bg)
                    ratio = contrast_ratio(eff_fg, eff_bg)
                if it["isBtn"]:
                    if ratio < worst_btn[0]:
                        worst_btn = (ratio, f"{it['txt']} ({ratio:.2f})")
                else:
                    if ratio < worst_text[0]:
                        worst_text = (ratio, f"{it['txt']} ({ratio:.2f})")
        ck(f"theme {theme}: chữ thường tương phản >= 4.5 (min={worst_text[0]:.2f})", worst_text[0] >= 4.5, worst_text[1])
        ck(f"theme {theme}: chữ trên nút tương phản >= 4.5 (min={worst_btn[0]:.2f})", worst_btn[0] >= 4.5, worst_btn[1])
        ctx.close()


def capture_screenshots(browser, port):
    print("\n[ảnh] Chụp ảnh kiểm tra trực quan")
    os.makedirs(SHOT_DIR, exist_ok=True)
    shots = [
        ("de1-B.png", 390, 844, "light", "vi", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1"}),
        ("de1-C.png", 390, 844, "light", "vi", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1"}),
        ("de1-E.png", 390, 844, "light", "vi", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Zalo iOS/24.10"}),
        ("de1-G.png", 390, 844, "light", "vi", {"ua": "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36"}),
        ("de1-D.png", 820, 1180, "light", "vi", {"ua": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15", "platform": "MacIntel", "touch": 5}),
        ("de1-H.png", 1280, 900, "light", "vi", {"ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36", "platform": "Win32"}),
        ("de1-B-dark.png", 390, 844, "dark", "vi", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1"}),
        ("de1-B-en.png", 390, 844, "light", "en", {"ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1"}),
    ]
    for fname, w, h, theme, lang, thu in shots:
        ctx = browser.new_context(viewport={"width": w, "height": h})
        setup_routes(ctx, port)
        ctx.add_init_script(f"localStorage.setItem('br_lang', '{lang}'); localStorage.setItem('br_theme', '{theme}');")
        page = ctx.new_page()
        page.goto(thu_url(port, thu), wait_until="networkidle")
        page.wait_for_timeout(150)
        out = os.path.join(SHOT_DIR, fname)
        page.screenshot(path=out, full_page=True)
        ck(f"chụp {fname} ({w}×{h})", os.path.isfile(out) and os.path.getsize(out) > 1000)
        ctx.close()


def main():
    srv, port = start_server()
    try:
        test_g_vercel()
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                ctx = browser.new_context()
                setup_routes(ctx, port)
                page = ctx.new_page()
                test_a_nhan(page, port)
                ctx.close()

                test_b_cases(browser, port)
                test_c_layout(browser, port)
                test_d_hinh(browser, port)
                test_e_official_links(browser, port)
                test_f_contrast(browser, port)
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
