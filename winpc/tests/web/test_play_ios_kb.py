# -*- coding: utf-8 -*-
"""THỬ bằng NHÂN WEBKIT (nhân trình duyệt của iPhone / iPad) — 11/12g · #92 bàn phím iPhone trong play.html.
   Giả iPhone (UA + chạm): bấm ⌨ → thôi xoay ngang TRƯỚC khi ô gõ nhận tiêu điểm, hiện thanh gõ thật ngay trên thanh công cụ, gõ được,
   nhấn ⌨ lần 2 = tắt, rời ô → ẩn thanh + tự xoay lại · Android: vẫn ô ẩn 2 px như cũ.
   11/12j · #96 (web-3.48): iPhone thật focus bằng mã KHÔNG bật bàn phím → sau KBDLG_MS khung nhìn không thấp đi thì tự mở hộp "Gõ chữ vào máy"
   KHÔNG focus sẵn (khách chạm vào ô = iOS bật bàn phím), màn thôi xoay, nhớ cb_kbdlg 3 ngày → ⌨ lần sau mở thẳng hộp; đóng hộp → xoay lại.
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
SETUP = """() => { document.body.dataset.view = 'v-play'; window.__inp = 0; window.__rotAtFocus = null; KBDLG_MS = 1e9;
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
    # ---- 11/12j · #96: iPhone bấm ⌨ mà bàn phím không lên → tự chuyển sang hộp gõ chữ chạm tay
    ctx = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, user_agent=IOS, locale="vi-VN")
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL); pg.wait_for_timeout(2000); pg.evaluate(SETUP)
    DLG = """() => { const d = document.getElementById('dlg'), ta = document.getElementById('d-ta');
      return { open: !d.hidden, active: document.activeElement && document.activeElement.id, kbdlg: document.body.classList.contains('kbdlg'),
        kbv: document.body.classList.contains('kbv'), rot: document.body.classList.contains('rot'), title: document.getElementById('d-t').textContent,
        hint: document.getElementById('d-h').textContent, taHidden: ta.hidden, val: ta.value, flag: localStorage.getItem('cb_kbdlg') }; }"""
    pg.evaluate("() => { KBDLG_MS = 300; PHONE = true; LAND = true; P.vw = 1280; P.vh = 720; fitApp(); }"); pg.wait_for_timeout(250)
    ck("#96: máy ngang + điện thoại dọc → đang xoay, chưa có cờ cb_kbdlg", pg.evaluate("() => document.body.classList.contains('rot') && !localStorage.getItem('cb_kbdlg')"))
    pg.evaluate("() => document.getElementById('kb-btn').click()"); pg.wait_for_timeout(120); d = pg.evaluate(DLG)
    ck("#96: bấm ⌨ → trước hết vẫn thử thanh gõ (kbv, ô gõ nhận tiêu điểm), chưa mở hộp", d["kbv"] and d["active"] == "kb" and not d["open"], d)
    pg.wait_for_timeout(600); d = pg.evaluate(DLG)
    ck("#96: quá KBDLG_MS khung nhìn không thấp đi (bàn phím không lên) → mở hộp 'Gõ chữ vào máy', thanh gõ tắt",
       d["open"] and d["title"] == "Gõ chữ vào máy" and not d["kbv"] and not d["taHidden"], d)
    ck("#96: hộp KHÔNG focus sẵn ô chữ (để cú chạm của khách bật bàn phím iOS) + câu 'Chạm vào ô bên dưới để hiện bàn phím'",
       d["active"] not in ("d-ta", "kb") and "Chạm vào ô bên dưới để hiện bàn phím" in d["hint"], d)
    ck("#96: hộp đang mở → màn thôi xoay (ô gõ đúng chiều), body.kbdlg", d["kbdlg"] and not d["rot"], d)
    ck("#96: nhớ máy này cần hộp (cb_kbdlg = mốc giờ)", d["flag"] and d["flag"].isdigit() and int(d["flag"]) > 1.7e12, d)
    pg.tap("#d-ta"); pg.wait_for_timeout(150); pg.keyboard.type("xin chao", delay=20); pg.wait_for_timeout(150); d = pg.evaluate(DLG)
    ck("#96: khách chạm vào ô → ô nhận tiêu điểm, gõ được", d["active"] == "d-ta" and d["val"] == "xin chao", d)
    pg.tap("#dlg [data-a=dno]"); pg.wait_for_timeout(300); d = pg.evaluate(DLG)
    ck("#96: bấm Huỷ → đóng hộp, bỏ kbdlg, màn tự xoay ngang lại như cũ", not d["open"] and not d["kbdlg"] and d["rot"], d)
    pg.evaluate("() => document.getElementById('kb-btn').click()"); pg.wait_for_timeout(200); d = pg.evaluate(DLG)
    ck("#96: lần sau bấm ⌨ (đã có cờ) → mở THẲNG hộp chạm tay, không thử thanh gõ nữa", d["open"] and d["kbdlg"] and not d["kbv"] and d["active"] not in ("d-ta", "kb") and not d["rot"], d)
    pg.tap("#dlg [data-a=dno]"); pg.wait_for_timeout(250)
    pg.evaluate("() => localStorage.setItem('cb_kbdlg', String(Date.now() - 4 * 864e5))")
    pg.evaluate("() => document.getElementById('kb-btn').click()"); pg.wait_for_timeout(120); d = pg.evaluate(DLG)
    ck("#96: cờ quá 3 ngày → thử lại thanh gõ như thường", d["kbv"] and not d["open"], d)
    pg.evaluate("() => { KBDLG_MS = 1e9; document.getElementById('kb').blur(); }"); pg.wait_for_timeout(250)
    pg.set_viewport_size({"width": 390, "height": 844}); pg.evaluate("() => { KBDLG_MS = 400; localStorage.removeItem('cb_kbdlg'); LAND = false; P.vw = 720; P.vh = 1280; fitApp(); }"); pg.wait_for_timeout(200)
    pg.tap("#kb-btn"); pg.wait_for_timeout(60); pg.set_viewport_size({"width": 390, "height": 480}); pg.wait_for_timeout(700); d = pg.evaluate(DLG)
    ck("#96: bàn phím lên được (khung nhìn thấp đi > 120 px) → KHÔNG mở hộp, cờ = '0'", not d["open"] and d["flag"] == "0", d)
    pg.set_viewport_size({"width": 390, "height": 844}); pg.wait_for_timeout(200)
    ck("#96: không lỗi JavaScript (trừ cổng WebSocket giả)", not [e for e in errs if "WebSocket" not in e], errs)
    ctx.close()
    # ---- Android: giữ ô ẩn như cũ
    ctx = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, user_agent=AND)
    pg = ctx.new_page(); pg.goto(URL); pg.wait_for_timeout(2000); pg.evaluate(SETUP)
    pg.tap("#kb-btn"); pg.wait_for_timeout(200); s = pg.evaluate(STATE)
    ck("Android: bấm ⌨ vẫn dùng ô ẩn 2 px như cũ (không hiện thanh)", not s["kbv"] and s["active"] == "kb" and s["w"] <= 2 and s["op"] == "0", s)
    pg.evaluate("() => { KBDLG_MS = 200; }"); pg.wait_for_timeout(500)
    ck("Android: không bao giờ tự mở hộp gõ chữ (chỉ iPhone)", pg.evaluate("() => document.getElementById('dlg').hidden && !localStorage.getItem('cb_kbdlg')"))
    ctx.close(); br.close()
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)
