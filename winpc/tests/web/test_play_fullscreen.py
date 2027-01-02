# -*- coding: utf-8 -*-
"""THỬ bằng TRÌNH DUYỆT THẬT — 12/12g · #120 (web-3.53): toàn màn hình như app.
   · điện thoại chạm màn máy / thanh dưới → TỰ vào toàn màn hình (dải trên giữ như cũ), lần đầu nhắc cách thoát / tắt
   · Công cụ → Toàn màn hình lúc đang toàn màn hình → thoát + thôi tự vào (cb_fs=0) · bấm lại → vào + tự vào lại · máy tính: nút ⛶
   · lỡ vuốt thoát (trình duyệt tự thoát) → lần chạm sau tự vào lại · máy tính bấm chuột → KHÔNG tự vào
   · play.webmanifest: display_override fullscreen (app web cài từ Chrome mở toàn màn hình), display standalone giữ cho iPhone
   Cần:  python -m playwright install chromium
   Chạy:  python winpc/tests/web/test_play_fullscreen.py [play.html]"""
import http.server, json, os, re, shutil, sys, tempfile, threading
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
MANI = os.path.join(os.path.dirname(os.path.abspath(PLAY)), "play.webmanifest")
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
site = tempfile.mkdtemp(prefix="fs-")
open(os.path.join(site, "play.html"), "w", encoding="utf-8").write(open(PLAY, encoding="utf-8").read())
if os.path.isfile(MANI): shutil.copy(MANI, os.path.join(site, "play.webmanifest"))


class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=site, **k)
    def log_message(self, *a): pass


hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q); threading.Thread(target=hs.serve_forever, daemon=True).start()
URL = f"http://localhost:{hs.server_address[1]}/play.html?test=1&id=00000000-0000-4000-8000-000000000001&ws=ws://127.0.0.1:9/v2/stream"
AND = "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36"
OK = [0, 0]


def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n, flush=True)
    else: print("  ✗", n, "→", json.dumps(x, ensure_ascii=False, default=str)[:700], flush=True)


HOOK = """() => { window.__sent = []; P.kind = "phone"; document.body.dataset.view = "v-play";
  document.getElementById("menu").hidden = true; document.getElementById("dlg").hidden = true;
  send = (t, b) => { window.__sent.push([t]); return true; }; try { localStorage.removeItem("cb_fs"); localStorage.setItem("cb_tbar", "1"); } catch (e) {} }"""
ST = """() => { const b = document.getElementById("fs-btn");
  return { fs: !!document.fullscreenElement, hid: b.hidden, inV: document.getElementById("fs-ic-in").style.display !== "none",
    outV: document.getElementById("fs-ic-out").style.display !== "none", title: b.title, pref: localStorage.getItem("cb_fs"),
    tbar: !document.getElementById("tbar").hidden }; }"""


def start(br, mobile=True):
    ctx = br.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1280, "height": 800}, has_touch=mobile,
                         is_mobile=False, user_agent=AND if mobile else None, locale="vi-VN")
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.goto(URL); pg.wait_for_timeout(1500); pg.add_style_tag(content="#ovl{display:none!important}"); pg.evaluate(HOOK)
    pg.evaluate("() => { document.getElementById('tbar').hidden = false; }")
    return ctx, pg, errs


def tap_cv(pg, fx=0.5, fy=0.5):
    r = pg.evaluate("() => { const r = cv.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    pg.touchscreen.tap(r[0] + r[2] * fx, r[1] + r[3] * fy); pg.wait_for_timeout(350)


def tap_btn(pg, sel):
    r = pg.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }", sel)
    pg.touchscreen.tap(r[0], r[1]); pg.wait_for_timeout(350)


with sync_playwright() as pw:
    br = pw.chromium.launch()
    print("1. Điện thoại Android (Chrome)")
    ctx, pg, errs = start(br)
    s = pg.evaluate(ST)
    ck("dải trên điện thoại GIỮ NHƯ CŨ (không thêm nút ⛶ — nút Thu nhỏ tab khách hay dùng vẫn ở đó)", s["tbar"] and s["hid"]
       and pg.evaluate("() => !document.getElementById('win-btn').hidden"), s)
    ck("ngăn Công cụ có mục 'Toàn màn hình'", pg.evaluate("() => !document.getElementById('m-full').hidden"))
    tap_cv(pg)
    s = pg.evaluate(ST)
    ck("chạm màn máy lần đầu → TỰ vào toàn màn hình (ẩn thanh địa chỉ + thanh trạng thái)", s["fs"], s)
    ck("lần đầu nhắc cách thoát / tắt", "Tắt tự vào: Công cụ → Toàn màn hình" in pg.inner_text("#toast-t"), pg.inner_text("#toast-t"))
    ck("cú chạm vẫn tới máy (không bị nuốt)", pg.evaluate("() => window.__sent.length") > 0, pg.evaluate("() => window.__sent"))
    def menu_full():
        pg.evaluate("() => { document.getElementById('menu').hidden = false; }"); pg.wait_for_timeout(150)
        tap_btn(pg, "#m-full"); pg.evaluate("() => { document.getElementById('menu').hidden = true; }"); pg.wait_for_timeout(150)
    menu_full()
    s = pg.evaluate(ST)
    ck("Công cụ → Toàn màn hình lúc đang toàn màn hình → thoát + thôi tự vào (cb_fs=0)", not s["fs"] and s["pref"] == "0", s)
    tap_cv(pg, 0.3, 0.6)
    ck("đã tắt → chạm màn máy KHÔNG tự vào lại", not pg.evaluate(ST)["fs"], pg.evaluate(ST))
    menu_full()
    s = pg.evaluate(ST)
    ck("bấm lại → vào toàn màn hình + bật lại tự vào (cb_fs=1)", s["fs"] and s["pref"] == "1", s)
    pg.evaluate("() => document.exitFullscreen()"); pg.wait_for_timeout(300)
    pg.evaluate("() => { document.getElementById('toast-t').textContent = ''; }")
    tap_cv(pg, 0.6, 0.4)
    ck("lỡ vuốt thoát → lần chạm màn máy sau tự vào lại (như app), không nhắc lại", pg.evaluate(ST)["fs"] and "Tắt tự vào" not in pg.inner_text("#toast-t"), pg.evaluate(ST))
    pg.evaluate("() => document.exitFullscreen()"); pg.wait_for_timeout(300)
    tap_btn(pg, "nav.bar button[data-a='home']")
    ck("chạm thanh dưới (Màn chính) cũng tự vào", pg.evaluate(ST)["fs"], pg.evaluate(ST))
    pg.evaluate("() => document.exitFullscreen()"); pg.wait_for_timeout(300)
    pg.evaluate("() => { document.getElementById('dlg').hidden = false; }")
    tap_cv(pg)
    ck("đang mở hộp thoại → không tự vào", not pg.evaluate(ST)["fs"], pg.evaluate(ST))
    pg.evaluate("() => { document.getElementById('dlg').hidden = true; document.body.dataset.view = 'v-list'; }")
    tap_cv(pg)
    ck("không ở màn điều khiển máy (danh sách) → không tự vào", not pg.evaluate(ST)["fs"], pg.evaluate(ST))
    pg.evaluate("() => { document.body.dataset.view = 'v-play'; }")
    ck("bản web-3.53 trở lên", bool(re.match(r"^web-3\.(5[3-9]|[6-9]\d|\d{3,})$", pg.evaluate("() => typeof fsBtn === 'function' && VER") or "")))
    ck("không lỗi JavaScript", not [e for e in errs if "WebSocket" not in e], errs)
    ctx.close()

    print("2. Máy tính (chuột)")
    ctx, pg, errs = start(br, mobile=False)
    r = pg.evaluate("() => { const r = cv.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
    pg.mouse.click(r[0], r[1]); pg.wait_for_timeout(350)
    s = pg.evaluate(ST)
    ck("máy tính: nút ⛶ trên dải trên · bấm chuột vào màn máy KHÔNG tự vào toàn màn hình", not s["fs"] and not s["hid"] and s["inV"], s)
    pg.click("#fs-btn"); pg.wait_for_timeout(350)
    s = pg.evaluate(ST)
    ck("bấm ⛶ → vào toàn màn hình, biểu tượng 'thoát' + chữ 'Thoát toàn màn hình'", s["fs"] and s["outV"] and s["title"] == "Thoát toàn màn hình", s)
    pg.click("#fs-btn"); pg.wait_for_timeout(350)
    s = pg.evaluate(ST)
    ck("bấm ⛶ lần nữa → thoát, biểu tượng về 'vào'", not s["fs"] and s["inV"], s)
    ck("không lỗi JavaScript", not [e for e in errs if "WebSocket" not in e], errs)
    ctx.close(); br.close()

print("3. play.webmanifest")
m = json.load(open(MANI, encoding="utf-8"))
ck("display_override fullscreen (app web Android mở toàn màn hình) · display standalone (iPhone)", m.get("display_override", [None])[0] == "fullscreen" and m.get("display") == "standalone", m)
src = open(PLAY, encoding="utf-8").read()
ck("iPhone (Safari không cho toàn màn hình): mục Toàn màn hình vẫn hiện, chỉ cách Thêm vào MH chính", "Thêm vào MH chính, rồi mở CloudBlue từ biểu tượng" in src
   and '$("m-full").hidden = FS_PWA || (!FS_OK && !IS_IOS);' in src)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
