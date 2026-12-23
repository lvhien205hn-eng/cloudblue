# -*- coding: utf-8 -*-
"""23/12g (#15) · Kiểm trình duyệt thật: play.html giao diện Tối « Đêm xanh » (nền trời đêm có sao trên .page).
   Chạy:  python winpc/tests/web/test_play_night.py [blueroblox-site/play.html] [thư mục ảnh]"""
import http.server
import os
import re
import sys
import tempfile
import threading
import urllib.parse

from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
SHOTS = sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp(prefix="cbnight-shots-")
os.makedirs(SHOTS, exist_ok=True)
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", str(extra)[:500], flush=True)


def find_chrome():
    for p in (
        os.environ.get("CHROME") or "",
        "/usr/bin/google-chrome",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ):
        if p and os.path.isfile(p):
            return p
    return None


SRC = open(PLAY, encoding="utf-8").read()
site = tempfile.mkdtemp(prefix="cbnight-site-")
open(os.path.join(site, "play.html"), "w", encoding="utf-8").write(SRC)


class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=site, **k)

    def log_message(self, *a):
        pass


hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q)
threading.Thread(target=hs.serve_forever, daemon=True).start()
URL = f"http://localhost:{hs.server_address[1]}/play.html"

ALLOW = ("localhost", "127.0.0.1")


def guard(route):
    if (urllib.parse.urlsplit(route.request.url).hostname or "") in ALLOW:
        return route.continue_()
    return route.fulfill(status=204, body="")


print("1. Kiểm tĩnh play.html")
ck('VER = "web-3.83"', 'const VER = "web-3.83";' in SRC)
ck("Có luật html[data-theme=dark] .page", "html[data-theme=dark] .page{" in SRC)

with sync_playwright() as pw:
    chrome = find_chrome()
    kw = {"args": ["--no-sandbox"]}
    if chrome:
        kw["executable_path"] = chrome
    br = pw.chromium.launch(**kw)

    print("2. Giao diện Tối (br_theme=dark) — 390×844")
    ctx = br.new_context(viewport={"width": 390, "height": 844}, locale="vi-VN")
    ctx.add_init_script("try { localStorage.setItem('br_theme', 'dark'); localStorage.setItem('br_lang', 'vi'); } catch(e) {}")
    pg = ctx.new_page()
    errs_dark = []
    pg.on("pageerror", lambda e: errs_dark.append(str(e)))
    pg.route("**/*", guard)
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_timeout(400)
    st_dark = pg.evaluate("""() => {
        const p = document.querySelector('.page');
        const bg = p ? getComputedStyle(p).backgroundImage : '';
        return {
          theme: document.documentElement.getAttribute('data-theme'),
          bg,
          sw: document.documentElement.scrollWidth,
          iw: innerWidth
        };
    }""")
    n_rad_dark = len(re.findall(r"radial-gradient\(", st_dark["bg"]))
    ck("br_theme=dark: .page có linear-gradient + ≥ 8 radial-gradient + rgb(8, 20, 51)",
       st_dark["theme"] == "dark" and "linear-gradient(" in st_dark["bg"]
       and n_rad_dark >= 8 and "rgb(8, 20, 51)" in st_dark["bg"], (n_rad_dark, st_dark["bg"][:300]))
    ck("br_theme=dark (390×844): không tràn ngang, 0 lỗi JS",
       st_dark["sw"] <= st_dark["iw"] and not errs_dark, (st_dark["sw"], st_dark["iw"], errs_dark))
    pg.screenshot(path=os.path.join(SHOTS, "play-dark-390.png"))
    ctx.close()

    print("3. Giao diện Sáng (br_theme=light) — 390×844")
    ctx = br.new_context(viewport={"width": 390, "height": 844}, locale="vi-VN")
    ctx.add_init_script("try { localStorage.setItem('br_theme', 'light'); localStorage.setItem('br_lang', 'vi'); } catch(e) {}")
    pg = ctx.new_page()
    errs_light = []
    pg.on("pageerror", lambda e: errs_light.append(str(e)))
    pg.route("**/*", guard)
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_timeout(400)
    st_light = pg.evaluate("""() => {
        const p = document.querySelector('.page');
        const bg = p ? getComputedStyle(p).backgroundImage : '';
        return {
          theme: document.documentElement.getAttribute('data-theme'),
          bg,
          sw: document.documentElement.scrollWidth,
          iw: innerWidth
        };
    }""")
    n_rad_light = len(re.findall(r"radial-gradient\(", st_light["bg"]))
    ck("br_theme=light: .page giữ nguyên 2 radial-gradient, không linear-gradient",
       st_light["theme"] == "light" and n_rad_light == 2 and "linear-gradient(" not in st_light["bg"],
       (n_rad_light, st_light["bg"][:300]))
    ck("br_theme=light (390×844): không tràn ngang, 0 lỗi JS",
       st_light["sw"] <= st_light["iw"] and not errs_light, (st_light["sw"], st_light["iw"], errs_light))
    pg.screenshot(path=os.path.join(SHOTS, "play-light-390.png"))
    ctx.close()

    br.close()

hs.shutdown()
print(f"\n{OK[0]}/{OK[1]} đạt · ảnh: {SHOTS}")
sys.exit(0 if OK[0] == OK[1] else 1)
