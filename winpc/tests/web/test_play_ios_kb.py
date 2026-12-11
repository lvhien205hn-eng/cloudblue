# -*- coding: utf-8 -*-
"""THỬ bằng NHÂN WEBKIT (nhân trình duyệt của iPhone / iPad) — 11/12g · #92 bàn phím iPhone trong play.html.
   Giả iPhone (UA + chạm): bấm ⌨ → thôi xoay ngang TRƯỚC khi ô gõ nhận tiêu điểm, hiện thanh gõ thật ngay trên thanh công cụ, gõ được,
   nhấn ⌨ lần 2 = tắt, rời ô → ẩn thanh + tự xoay lại · Android: vẫn ô ẩn 2 px như cũ.
   Cần:  python -m playwright install webkit
   Chạy:  python winpc/tests/web/test_play_ios_kb.py [play.html]"""
import http.server, os, sys, tempfile, threading, json
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
site = tempfile.mkdtemp(prefix="wkv-")
open(os.path.join(site, "play.html"), "w", encoding="utf-8").write(open(PLAY, encoding="utf-8").read())
class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=site, **k)
    def log_message(self, *a): pass
hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q); threading.Thread(target=hs.serve_forever, daemon=True).start()
URL = f"http://localhost:{hs.server_address[1]}/play.html?test=1&id=00000000-0000-4000-8000-000000000001&ws=ws://127.0.0.1:9/v2/stream"
IOS = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
AND = "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36"
OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", json.dumps(x, ensure_ascii=False)[:500])
SETUP = """() => { document.body.dataset.view = 'v-play'; window.__inp = 0; window.__rotAtFocus = null;
  const k = document.getElementById('kb'); k.addEventListener('input', () => window.__inp++);
  k.addEventListener('focus', () => { window.__rotAtFocus = document.body.classList.contains('rot'); window.__kbvAtFocus = document.body.classList.contains('kbv'); }); }"""
STATE = """() => { const k = document.getElementById('kb'), r = k.getBoundingClientRect(), b = document.querySelector('#v-play > .bar').getBoundingClientRect(), cs = getComputedStyle(k);
  return { kbv: document.body.classList.contains('kbv'), rot: document.body.classList.contains('rot'), active: document.activeElement && document.activeElement.id,
    on: document.getElementById('kb-btn').classList.contains('on'), x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height),
    barTop: Math.round(b.top), op: cs.opacity, z: cs.zIndex, val: k.value.replace(/\u200b/g, ''), inp: window.__inp, rotAtFocus: window.__rotAtFocus, kbvAtFocus: window.__kbvAtFocus,
    inl: k.getAttribute('style') || '', vw: innerWidth, vh: innerHeight }; }"""
with sync_playwright() as pw:
    br = pw.webkit.launch()
    # ---- iPhone, máy cloud DỌC (không xoay)
    ctx = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, user_agent=IOS)
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL); pg.wait_for_timeout(2000); pg.evaluate(SETUP)
    ck("iPhone: html.ios + KBV bật", pg.evaluate("() => document.documentElement.classList.contains('ios') && KBV === true"))
    pg.tap("#kb-btn"); pg.wait_for_timeout(250); s = pg.evaluate(STATE)
    ck("bấm ⌨ → hiện thanh gõ (body.kbv), ô gõ nhận tiêu điểm, nút sáng", s["kbv"] and s["active"] == "kb" and s["on"], s)
    ck("thanh gõ nhìn thấy được: rộng ≥ 140, cao ≈ 42, đục, nổi trên cùng", s["w"] >= 140 and 38 <= s["h"] <= 46 and s["op"] == "1" and s["z"] == "40", s)
    ck("thanh gõ nằm ngay trên thanh công cụ, trong màn hình", 0 <= s["x"] and s["x"] + s["w"] <= s["vw"] and s["y"] + s["h"] <= s["barTop"] and s["y"] >= s["barTop"] - 60, s)
    pg.keyboard.type("xin chao", delay=20); pg.wait_for_timeout(200); s = pg.evaluate(STATE)
    ck("gõ chữ vào thanh → sự kiện input chạy (gửi xuống máy) + thấy chữ vừa gõ", s["inp"] >= 8 and s["val"] == "xin chao", s)
    pg.evaluate("() => document.getElementById('kb').blur()"); pg.wait_for_timeout(200); s = pg.evaluate(STATE)
    ck("rời ô gõ → ẩn thanh, xoá vị trí đặt tay, nút hết sáng", not s["kbv"] and not s["on"] and s["inl"] == "", s)
    pg.tap("#kb-btn"); pg.wait_for_timeout(150); pg.tap("#kb-btn"); pg.wait_for_timeout(150); s = pg.evaluate(STATE)
    ck("bấm ⌨ lần 2 → tắt (ẩn thanh, bỏ tiêu điểm)", not s["kbv"] and s["active"] != "kb" and not s["on"], s)
    # ---- iPhone, máy cloud NGANG + cầm dọc → đang xoay; bấm ⌨ phải thôi xoay TRƯỚC khi focus
    pg.evaluate("() => { document.getElementById('kb').blur(); PHONE = true; LAND = true; P.vw = 1280; P.vh = 720; window.__rotAtFocus = null; fitApp(); }"); pg.wait_for_timeout(250)
    ck("máy ngang + điện thoại dọc → màn đang xoay (body.rot)", pg.evaluate("() => document.body.classList.contains('rot')"))
    pg.evaluate("() => { const b = document.getElementById('kb-btn'); b.click(); }"); pg.wait_for_timeout(200); s = pg.evaluate(STATE)
    ck("bấm ⌨ lúc đang xoay → lúc ô gõ nhận tiêu điểm thì màn ĐÃ thôi xoay + thanh đã hiện", s["rotAtFocus"] is False and s["kbvAtFocus"] is True, s)
    ck("đang gõ: màn dọc thường, thanh gõ trên thanh công cụ", not s["rot"] and s["kbv"] and s["y"] + s["h"] <= s["barTop"], s)
    pg.evaluate("() => { window.dispatchEvent(new Event('resize')); }"); pg.wait_for_timeout(150); s = pg.evaluate(STATE)
    ck("khung đổi cỡ lúc đang gõ (bàn phím hiện) → vẫn không xoay, thanh vẫn đúng chỗ", not s["rot"] and s["kbv"] and s["y"] + s["h"] <= s["barTop"], s)
    pg.evaluate("() => document.getElementById('kb').blur()"); pg.wait_for_timeout(300); s = pg.evaluate(STATE)
    ck("gõ xong (rời ô) → ẩn thanh + tự xoay ngang lại như cũ", not s["kbv"] and s["rot"], s)
    ck("không lỗi JavaScript (trừ cổng WebSocket giả)", not [e for e in errs if "WebSocket" not in e], errs)
    ctx.close()
    # ---- Android: giữ ô ẩn như cũ
    ctx = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, user_agent=AND)
    pg = ctx.new_page(); pg.goto(URL); pg.wait_for_timeout(2000); pg.evaluate(SETUP)
    pg.tap("#kb-btn"); pg.wait_for_timeout(200); s = pg.evaluate(STATE)
    ck("Android: bấm ⌨ vẫn dùng ô ẩn 2 px như cũ (không hiện thanh)", not s["kbv"] and s["active"] == "kb" and s["w"] <= 2 and s["op"] == "0", s)
    ctx.close(); br.close()
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)
