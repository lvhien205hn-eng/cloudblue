# -*- coding: utf-8 -*-
"""THỬ bằng TRÌNH DUYỆT THẬT: 12/12h (web-3.54) · #121 #122 — khách: "Bỏ 2 cái ở 2 góc này… vướng quá" · chủ shop: ẩn 2 thanh (khách bật
   mới hiện / hiện trong Công cụ) + tràn màn hình như app + thêm Siêu nét (bấm Nét vẫn mờ).
   · DẢI TRÊN mặc định ẩn · Công cụ → "Dải số dư · ping" bật / tắt (cb_tbar, trạng thái Bật / Tắt) · ô thông tin đầu ngăn Công cụ: số dư + Nạp
     (tab mới) · ping · FPS · hạn ≤ 24 giờ đỏ + Gia hạn
   · TRÀN MÀN HÌNH Tự động: iPhone 390×844 + máy cloud NGANG → xoay ngang + ẩn thanh dưới + dải trên, hình kín CẢ màn (kể cả tai thỏ),
     nút tròn nổi hiện; chạm nút tròn → thanh nút nhỏ (Quay lại gửi lệnh, thanh vẫn mở) · kéo nút tròn (màn đang xoay) dời đúng hướng + nhớ
     cb_ball · Hiện thanh → thanh dưới về, nút tròn ẩn · máy về dọc → thôi tràn; ngang lại → tự tràn lại · Luôn bật (cả máy dọc) · Tắt
   · máy tính 1280×800: Tự động KHÔNG tràn (máy ngang) · Luôn bật → tràn, bấm chuột nút tròn mở / gập thanh nút nhỏ
   · SIÊU NÉT có cho điện thoại: gửi {q:"hd", uhd:1} (máy chủ cũ hiểu là Nét) · máy PC vẫn {q:"uhd"} · HELLO kèm rs=1 sau khi đổi độ phân giải
   · Nâng máy lên Full HD: resFhd (720x1280 → 1080x1920 …) · dòng "Độ phân giải máy" trong Chất lượng · bấm → cpapi /display {res} → nối lại
     (P.rs = 1) · trả về cỡ cũ · chọn Nét trên máy 720x1280 → mời Nâng lên Full HD · máy thật / máy PC: không mời
   Ảnh: iPhone ngang tràn màn hình (thanh nút nhỏ mở) · iPhone dọc (không dải trên) · ngăn Công cụ (ô thông tin + Tràn màn hình + Siêu nét).
   Chạy:  python3 winpc/tests/web/test_play_tran.py [play.html] [thư mục ảnh]"""
import http.server, json, os, re, sys, tempfile, threading, urllib.parse
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
SHOTS = sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp(prefix="cbtran-shots-")
os.makedirs(SHOTS, exist_ok=True)
PID = "00000000-0000-4000-8000-000000000002"
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", json.dumps(extra, ensure_ascii=False, default=str)[:700], flush=True)


ALLOW = ("localhost", "127.0.0.1", "fonts.googleapis.com", "fonts.gstatic.com", "cdn.jsdelivr.net")
BLOCKED = []


def guard(route):
    if (urllib.parse.urlsplit(route.request.url).hostname or "") in ALLOW: return route.continue_()
    BLOCKED.append(route.request.url); return route.abort()


SRC = open(PLAY, encoding="utf-8").read()
print("— mã nguồn")
ck('const VER = "web-3.54" trở lên', re.search(r'^const VER = "web-3\.(5[4-9]|[6-9]\d|\d{3,})";', SRC, re.M) is not None)
ck("nút Siêu nét KHÔNG còn chỉ máy PC (class pc-only)", '<button type="button" data-q="uhd">Siêu nét</button>' in SRC and 'data-q="uhd" class="pc-only"' not in SRC)
ck("HELLO dùng qWire (Siêu nét điện thoại = {q:'hd', uhd:1}) + rs=1 sau khi đổi độ phân giải · WELCOME xoá cờ rs",
   "...(PREVIEW ? { q: \"eco\" } : qWire(P.q))" in SRC and "P.rs ? { rs: 1 } : {}" in SRC and "if (t === T.WELCOME) { P.rs = 0;" in SRC)
ck("nút tròn + thanh nút nhỏ nằm trong khung hình (#stage), thanh nút nhỏ có đủ 9 nút",
   SRC.index('id="ball"') > SRC.index('id="stage"') and SRC.index('id="ball"') < SRC.index('<nav class="bar"')
   and all(f'data-a="{a}"' in SRC[SRC.index('id="mini"'):SRC.index('<nav class="bar"')] for a in ("back", "home", "recents", "kb", "paste", "pcin", "winmini", "menu", "bars")))

site = tempfile.mkdtemp(prefix="cbsite-")
open(os.path.join(site, "play.html"), "w", encoding="utf-8").write(SRC)


class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=site, **k)
    def log_message(self, *a): pass


hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q); threading.Thread(target=hs.serve_forever, daemon=True).start()
URL = f"http://localhost:{hs.server_address[1]}/play.html?test=1&id={PID}&ws=ws://127.0.0.1:9/v2/stream&api=http://127.0.0.1:9&name=M%C3%A1y%2002"

HOOK = """() => {
  window.__sent = []; const dec = new TextDecoder();
  send = (t, b) => { let j = null; try { j = JSON.parse(dec.decode(new Uint8Array(b || []))); } catch (e) {} window.__sent.push([t, j]); return true; };
  window.__api = []; window.__conn = 0;
  api = async (path, opt) => { window.__api.push([path, opt && opt.json ? opt.json : null]); return { job: "j1" }; };
  watchJob = async () => ({ state: "done", msg: "Đã đổi" });
  window.confirm = () => true;
  sb = { from: t => ({ select: c => ({ eq: (k, v) => ({ maybeSingle: async () => (c === "res" ? { data: { res: window.__res || "720x1280" }, error: null }
                                                                                   : { data: { balance: 11534 }, error: null }) }) }) }) };
  TOPB.balTry = 0; balLoad(true);
}"""
# giả máy đang chạy (không có máy thật trong bài thử): dừng vòng tự nối, bỏ lớp "đang mở máy", vẽ màn mẫu đúng cỡ máy
LIVE = """([w, h]) => {
  clearTimeout(P.timer); P.cseq++; connect = async () => { window.__conn++; }; overlay = () => {};
  P.first = true; P.fps = 60; P.rtt = 18; RT.on = true; RT.rtt = 16; $("ovl").hidden = true;
  const c = $("cv"); c.width = w; c.height = h; P.vw = w; P.vh = h;
  const g = c.getContext("2d"), gr = g.createLinearGradient(0, 0, w, h);
  gr.addColorStop(0, "#0b5fff"); gr.addColorStop(.55, "#1b7fd6"); gr.addColorStop(1, "#0a1a3a"); g.fillStyle = gr; g.fillRect(0, 0, w, h);
  g.fillStyle = "rgba(255,255,255,.95)"; g.textAlign = "center"; g.font = "700 72px sans-serif"; g.fillText(w > h ? "GAME NGANG" : "21:40", w / 2, h * .3);
  g.fillStyle = "#ffd60a"; g.fillRect(16, h - 96, 80, 80); g.fillRect(w - 96, h - 96, 80, 80); g.fillRect(16, 16, 80, 80); g.fillRect(w - 96, 16, 80, 80);
  fitApp(); topPaint();
}"""
STATE = """() => { const vis = el => !!el && !el.hidden && getComputedStyle(el).display !== 'none' && el.getClientRects().length > 0;
  const bar = document.querySelector('#v-play > .bar'), c = cv.getBoundingClientRect(), b = document.getElementById('ball');
  return { bleed: document.body.classList.contains('bleed'), rot: document.body.classList.contains('rot'), tbar: vis(document.getElementById('tbar')),
    bar: vis(bar), ball: vis(b), mini: vis(document.getElementById('mini')), cv: [Math.round(c.left), Math.round(c.top), Math.round(c.width), Math.round(c.height)],
    vp: [innerWidth, innerHeight], bl: b.offsetLeft, bt: b.offsetTop, tmp: BLEED.tmp, mode: BLEED.mode }; }"""
QSENT = "() => window.__sent.filter(([t]) => t === T.QUALITY).map(([, j]) => j)"


def tap(page, sel):
    r = page.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }", sel)
    page.touchscreen.tap(r[0], r[1]); page.wait_for_timeout(250)


with sync_playwright() as pw:
    br = pw.chromium.launch()

    # ===================== iPhone 390×844 =====================
    print("— iPhone 390×844 (cảm ứng)")
    ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True, locale="vi-VN"); ctx.route("**/*", guard)
    ctx.add_init_script("try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_theme', 'dark'); localStorage.setItem('cb_fs', '0'); } catch (e) {}")
    page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    page.goto(URL); page.wait_for_timeout(900)
    page.evaluate(HOOK); page.evaluate(LIVE, [720, 1280]); page.wait_for_timeout(1300)
    s = page.evaluate(STATE)
    ck("máy dọc · mặc định: KHÔNG có dải trên (2 viên ở 2 góc), thanh dưới vẫn có, không tràn", not s["tbar"] and s["bar"] and not s["bleed"] and not s["ball"], s)
    page.screenshot(path=os.path.join(SHOTS, "1-iphone-doc-khong-dai-tren.png"))

    print("— ngăn Công cụ: ô thông tin + Dải số dư · ping")
    page.click('.bar [data-a="menu"]'); page.wait_for_timeout(450)
    info = page.evaluate("""() => ({ vis: !!document.getElementById('drw-info').getClientRects().length, bal: document.getElementById('di-bal').textContent,
      ping: document.getElementById('di-ping').textContent, fps: document.getElementById('di-fps').textContent,
      nap: [document.getElementById('di-nap').getAttribute('href'), document.getElementById('di-nap').getAttribute('target')],
      stt: document.querySelector('#menu [data-a="tbar"]').getAttribute('data-stt'), q: Array.from(document.querySelectorAll('#q-seg button')).filter(b => b.getClientRects().length).map(b => b.dataset.q) })""")
    ck("đầu ngăn Công cụ: số dư 11.534đ · Nạp → /#topup tab mới · ping · FPS", info["vis"] and info["bal"] == "11.534đ" and info["nap"] == ["/#topup", "_blank"]
       and info["ping"] == "16 ms" and info["fps"] == "60 FPS", info)
    ck("mục 'Dải số dư · ping' trạng thái Tắt", info["stt"] == "Tắt", info)
    ck("Chất lượng hình của ĐIỆN THOẠI có đủ mức gồm Siêu nét (web-3.55: + 2K)", info["q"] in (["auto", "eco", "bal", "hd", "uhd"], ["auto", "eco", "bal", "hd", "uhd", "2k"]), info["q"])
    page.evaluate("() => { window.__res = '720x1280'; }")
    page.wait_for_timeout(300)
    rl = page.evaluate("() => ({ vis: !document.getElementById('res-line').hidden, t: document.getElementById('res-line').textContent })")
    ck("dòng 'Độ phân giải máy: 720×1280 · ⬆ Nâng lên Full HD'", rl["vis"] and "720×1280" in rl["t"] and "Nâng lên Full HD" in rl["t"], rl)
    page.screenshot(path=os.path.join(SHOTS, "2-iphone-cong-cu.png"))
    page.evaluate("() => { const x = document.querySelector('#q-seg'); x.scrollIntoView({ block: 'center' }); }"); page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(SHOTS, "3-iphone-cong-cu-sieu-net.png"))
    page.click('#menu [data-a="tbar"]'); page.wait_for_timeout(1200)
    s = page.evaluate(STATE)
    ck("bật 'Dải số dư · ping' → dải trên hiện, nhớ cb_tbar=1", s["tbar"] and page.evaluate("localStorage.getItem('cb_tbar')") == "1", s)
    page.click('.bar [data-a="menu"]'); page.wait_for_timeout(400)
    ck("… trạng thái Bật", page.get_attribute('#menu [data-a="tbar"]', "data-stt") == "Bật")
    page.click('#menu [data-a="tbar"]'); page.wait_for_timeout(1200)
    ck("tắt lại → dải trên ẩn", not page.evaluate(STATE)["tbar"] and page.evaluate("localStorage.getItem('cb_tbar')") == "0")
    u = page.evaluate("""() => { const u = new Date(Date.now() + 5 * 3600e3).toISOString(); window.swList = () => [{ id: P.id, kind: "", name: P.name, until: u }]; topPaint();
      return { exp: !document.getElementById('di-exp').hidden, cls: document.getElementById('drw-info').className, t: document.getElementById('di-exp-t').textContent,
               href: document.getElementById('di-renew').getAttribute('href'), ball: document.getElementById('ball').className }; }""")
    ck("còn 5 giờ → ô thông tin ĐỎ 'Hết hạn sau 05:00:00' (đếm lùi) + Gia hạn → /#renew=<máy>", u["exp"] and "bad" in u["cls"]
       and re.match(r"^Hết hạn sau (05:00:00|04:59:[0-5]\d)$", u["t"]) and u["href"] == "/#renew=" + PID, u)
    page.evaluate("() => { window.swList = () => []; topPaint(); }")

    print("— Siêu nét (điện thoại)")
    page.evaluate("() => { window.__sent = []; try { localStorage.removeItem('cb_res_nt_' + P.id); } catch (e) {} }")
    page.evaluate("() => setQ('uhd', true)"); page.wait_for_timeout(2300)
    qs = page.evaluate(QSENT)
    ck("chọn Siêu nét → gửi {q:'hd', uhd:1} (máy chủ cũ hiểu là Nét) · nhớ cb_q=uhd", qs and qs[-1].get("q") == "hd" and qs[-1].get("uhd") == 1
       and page.evaluate("localStorage.getItem('cb_q')") == "uhd" and page.evaluate("P.q") == "uhd", qs)
    tt = page.evaluate("() => ({ vis: !document.getElementById('toast').hidden, t: document.getElementById('toast-t').textContent, b: Array.from(document.querySelectorAll('#toast .btn')).map(b => b.textContent) })")
    ck("máy 720x1280 → mời 'Nâng lên Full HD' (máy Full HD 1080×1920)", tt["vis"] and "1080×1920" in tt["t"] and tt["b"] == ["Nâng lên Full HD"], tt)
    ck("qWire: điện thoại uhd → {q:'hd',uhd:1} · Nét → {q:'hd'} · máy PC uhd → {q:'uhd'}", page.evaluate("""() => { const a = JSON.stringify(qWire('uhd')), b = JSON.stringify(qWire('hd'));
      P.kind = 'pc'; const c = JSON.stringify(qWire('uhd')); P.kind = 'phone'; return [a, b, c]; }""") == ['{"q":"hd","uhd":1}', '{"q":"hd"}', '{"q":"uhd"}'])
    ck("resFhd: 720x1280 → 1080x1920 · 720x1600 → 1080x2400 · 540x960 → 1080x1920 · 1080x1920 / sai → null",
       page.evaluate("() => [resFhd('720x1280'), resFhd('720x1600'), resFhd('540x960'), resFhd('1080x1920'), resFhd('abc')]") == [[1080, 1920], [1080, 2400], [1080, 1920], None, None])
    page.evaluate("() => { window.__api = []; window.__conn = 0; P.rs = 0; }")
    page.evaluate("() => resUp()"); page.wait_for_timeout(600)
    r = page.evaluate("() => ({ api: window.__api, old: localStorage.getItem('cb_res0_' + P.id), rs: P.rs, conn: window.__conn, res: RESC[P.id] })")
    ck("Nâng lên Full HD → cpapi <máy>/display {res:'1080x1920'} · nhớ cỡ cũ · nối lại (rs=1)", r["api"] == [[PID + "/display", {"res": "1080x1920"}]] and r["old"] == "720x1280"
       and r["rs"] == 1 and r["conn"] >= 1 and r["res"] == "1080x1920", r)
    page.evaluate("() => resPaint()"); page.wait_for_timeout(300)
    ck("dòng độ phân giải → 'Độ phân giải máy: 1080×1920 (Full HD) · ↩ Trả về 720×1280'",
       "1080×1920 (Full HD)" in page.inner_text("#res-line") and "Trả về 720×1280" in page.inner_text("#res-line"), page.inner_text("#res-line"))
    page.evaluate("() => { window.__api = []; }"); page.evaluate("() => resUp()"); page.wait_for_timeout(600)
    r = page.evaluate("() => ({ api: window.__api, old: localStorage.getItem('cb_res0_' + P.id), res: RESC[P.id] })")
    ck("Trả về → /display {res:'720x1280'} · bỏ nhớ cỡ cũ", r["api"] == [[PID + "/display", {"res": "720x1280"}]] and r["old"] is None and r["res"] == "720x1280", r)
    ck("máy thật / máy PC / Android 9 → không mời Nâng lên Full HD", page.evaluate("""() => { const a = []; P.real = true; a.push(resCan()); P.real = false;
      P.kind = 'pc'; a.push(resCan()); P.kind = 'phone'; P.android = '9'; a.push(resCan()); P.android = '12'; a.push(resCan()); return a; }""") == [False, False, False, True])
    page.evaluate("() => setQ('auto', false)")

    print("— Nét 2K (điện thoại) · web-3.55 · #124")
    page.evaluate("() => { window.__sent = []; window.__api = []; window.__conn = 0; P.rs = 0; RESC[P.id] = '720x1280'; try { localStorage.removeItem('cb_res0_' + P.id); } catch (e) {} document.getElementById('toast').hidden = true; }")
    mh0 = page.evaluate("maxhWant()")
    page.evaluate("() => setQ('2k', true)"); page.wait_for_timeout(1700)
    qs = page.evaluate(QSENT); mh = page.evaluate("maxhWant()")
    ck("chọn 2K → gửi {q:'hd', uhd:2} (máy chủ 12/12h hiểu là Siêu nét) · nhớ cb_q=2k", qs and qs[-1].get("q") == "hd" and qs[-1].get("uhd") == 2
       and page.evaluate("localStorage.getItem('cb_q')") == "2k" and page.evaluate("P.q") == "2k", qs)
    ck(f"… kèm maxh theo màn khách, trần 3200 (iPhone 390×844 @3 → 2532; mức khác trần 1920: {mh0})", qs and qs[-1].get("maxh") == mh == 2532 and mh0 == 1920, [qs[-1] if qs else None, mh, mh0])
    tt = page.evaluate("() => ({ vis: !document.getElementById('toast').hidden, t: document.getElementById('toast-t').textContent, b: Array.from(document.querySelectorAll('#toast .btn')).map(b => b.textContent) })")
    ck("máy 720x1280 → mời 'Nâng lên 2K' (1440×2560)", tt["vis"] and "1440×2560" in tt["t"] and tt["b"] == ["Nâng lên 2K"], tt)
    ck("res2k: 720x1280 / 1080x1920 / 540x960 → 1440x2560 · 1080x2400 / 720x1600 → 1152x2560 · 1280x720 → 2560x1440 · đã 2K / sai → null",
       page.evaluate("() => [res2k('720x1280'), res2k('1080x1920'), res2k('540x960'), res2k('1080x2400'), res2k('720x1600'), res2k('1280x720'), res2k('1440x2560'), res2k('1152x2560'), res2k('x')]")
       == [[1440, 2560], [1440, 2560], [1440, 2560], [1152, 2560], [1152, 2560], [2560, 1440], None, None, None])
    ck("resFhd giữ như cũ (720x1600 → 1080x2400, không bị trần 2560)", page.evaluate("() => [resFhd('720x1280'), resFhd('720x1600'), resFhd('1080x1920')]") == [[1080, 1920], [1080, 2400], None])
    page.evaluate("() => { document.getElementById('toast').hidden = true; document.getElementById('menu').hidden = false; }")
    page.evaluate("() => resPaint()"); page.wait_for_timeout(300)
    rl = page.evaluate("() => ({ t: document.getElementById('res-line').textContent, b: !document.getElementById('res-b').hidden, b2: !document.getElementById('res-b2').hidden, t2: document.getElementById('res-b2').textContent })")
    ck("dòng độ phân giải: '720×1280 · ⬆ Nâng lên Full HD · ⬆ 2K'", "720×1280" in rl["t"] and "Nâng lên Full HD" in rl["t"] and rl["b"] and rl["b2"] and rl["t2"] == "⬆ 2K", rl)
    page.evaluate("() => { window.__api = []; window.__conn = 0; P.rs = 0; setQ('auto', false); }")
    page.click("#res-b2"); page.wait_for_timeout(700)
    r = page.evaluate("() => ({ api: window.__api, old: localStorage.getItem('cb_res0_' + P.id), rs: P.rs, conn: window.__conn, res: RESC[P.id], q: P.q })")
    ck("bấm ⬆ 2K → cpapi <máy>/display {res:'1440x2560'} · nhớ cỡ gốc 720x1280 · nối lại rs=1 · tự chuyển chất lượng 2K",
       r["api"] == [[PID + "/display", {"res": "1440x2560"}]] and r["old"] == "720x1280" and r["rs"] == 1 and r["conn"] >= 1 and r["res"] == "1440x2560" and r["q"] == "2k", r)
    page.evaluate("() => resPaint()"); page.wait_for_timeout(300)
    rl = page.evaluate("() => ({ t: document.getElementById('res-line').textContent, b2: !document.getElementById('res-b2').hidden })")
    ck("dòng độ phân giải → '1440×2560 (2K) · ↩ Trả về 720×1280' (hết nút ⬆ 2K)", "1440×2560 (2K)" in rl["t"] and "Trả về 720×1280" in rl["t"] and not rl["b2"], rl)
    page.evaluate("() => { document.getElementById('toast').hidden = true; window.__sent = []; }")
    page.evaluate("() => setQ('2k', true)"); page.wait_for_timeout(1700)
    tt = page.evaluate("() => ({ vis: !document.getElementById('toast').hidden, t: document.getElementById('toast-t').textContent, b: document.querySelectorAll('#toast .btn').length })")
    ck("máy đã 2K + chọn 2K → không mời nâng, nói rõ 'ít khung hơn (khoảng 15–30 khung/giây)'", tt["vis"] and "15–30 khung" in tt["t"] and tt["b"] == 0, tt)
    page.evaluate("() => { window.__api = []; RESC[P.id] = '1080x1920'; localStorage.setItem('cb_res0_' + P.id, '720x1280'); }")
    page.evaluate("() => resPaint()"); page.wait_for_timeout(300)
    rl = page.evaluate("() => ({ t: document.getElementById('res-line').textContent, t2: document.getElementById('res-b2').textContent })")
    ck("đã Full HD (nâng từ 720x1280) → '1080×1920 (Full HD) · ↩ Trả về 720×1280 · ⬆ Nâng lên 2K — nét nhất'",
       "1080×1920 (Full HD)" in rl["t"] and "Trả về 720×1280" in rl["t"] and rl["t2"].startswith("⬆ Nâng lên 2K"), rl)
    page.evaluate("() => resUp('2k')"); page.wait_for_timeout(700)
    r = page.evaluate("() => ({ api: window.__api, old: localStorage.getItem('cb_res0_' + P.id) })")
    ck("Full HD → 2K: /display {res:'1440x2560'} · VẪN nhớ cỡ GỐC 720x1280 (Trả về 1 lần)", r["api"] == [[PID + "/display", {"res": "1440x2560"}]] and r["old"] == "720x1280", r)
    page.evaluate("() => { window.__api = []; }"); page.evaluate("() => resUp()"); page.wait_for_timeout(700)
    r = page.evaluate("() => ({ api: window.__api, old: localStorage.getItem('cb_res0_' + P.id), res: RESC[P.id] })")
    ck("Trả về → /display {res:'720x1280'} · bỏ nhớ cỡ gốc", r["api"] == [[PID + "/display", {"res": "720x1280"}]] and r["old"] is None and r["res"] == "720x1280", r)
    ck("qWire: điện thoại 2k → {q:'hd',uhd:2} · máy PC 2k → {q:'uhd'} · setQ('2k') ở máy PC → Siêu nét", page.evaluate("""() => { const a = JSON.stringify(qWire('2k'));
      P.kind = 'pc'; const b = JSON.stringify(qWire('2k')); setQ('2k', false); const c = P.q; P.kind = 'phone'; setQ('auto', false); return [a, b, c]; }""")
       == ['{"q":"hd","uhd":2}', '{"q":"uhd"}', 'uhd'])
    ck("máy PC (body.pcm): nút 2K ẩn · điện thoại: hiện", page.evaluate("""() => { const b = document.querySelector('#q-seg [data-q="2k"]'), v = () => b.getClientRects().length > 0;
      const ph = v(); document.body.classList.add('pcm'); const pc = v(); document.body.classList.remove('pcm'); return [ph, pc]; }""") == [True, False])
    page.evaluate("() => { document.getElementById('toast').hidden = true; P.real = true; window.__api = []; }")
    page.evaluate("() => setQ('2k', true)"); page.wait_for_timeout(1600)
    tt = page.evaluate("() => ({ t: document.getElementById('toast').hidden ? '' : document.getElementById('toast-t').textContent, api: window.__api.length })")
    ck("máy thật chọn 2K → không mời nâng (máy chủ phát đủ cỡ gốc tới 3200)", "Nâng" not in tt["t"] and tt["api"] == 0, tt)
    page.evaluate("() => { P.real = false; setQ('auto', false); document.getElementById('menu').hidden = true; document.getElementById('toast').hidden = true; RESC[P.id] = '720x1280'; }")

    print("— Tràn màn hình (Tự động) · máy cloud NGANG")
    page.evaluate("() => { document.getElementById('menu').hidden = true; document.getElementById('toast').hidden = true; }")
    page.evaluate(LIVE, [1280, 720]); page.wait_for_timeout(700)
    s = page.evaluate(STATE)
    ck("máy ngang → xoay ngang + TRÀN: thanh dưới ẩn, dải trên ẩn, nút tròn hiện", s["rot"] and s["bleed"] and not s["bar"] and not s["tbar"] and s["ball"], s)
    ck("hình kín CẢ màn điện thoại (390×844, kể cả phần tai thỏ / thanh vuốt)", abs(s["cv"][2] - 390) <= 1 and abs(s["cv"][3] - 844) <= 1 and s["cv"][0] <= 1 and s["cv"][1] <= 1, s)
    page.screenshot(path=os.path.join(SHOTS, "4-iphone-tran-man-hinh.png"))
    tap(page, "#ball")
    s = page.evaluate(STATE)
    ck("chạm nút tròn → thanh nút nhỏ hiện", s["mini"], s)
    page.screenshot(path=os.path.join(SHOTS, "5-iphone-tran-nut-nho.png"))
    page.evaluate("() => { window.__sent = []; }")
    tap(page, '#mini [data-a="back"]')
    sent = page.evaluate("() => window.__sent.filter(([t]) => t === T.CMD).length")
    ck("Quay lại trong thanh nút nhỏ → gửi lệnh xuống máy, thanh vẫn mở (bấm liên tiếp được)", sent >= 1 and page.evaluate(STATE)["mini"], sent)
    page.wait_for_timeout(5300)
    ck("5 giây không bấm → thanh nút nhỏ tự ẩn", not page.evaluate(STATE)["mini"])
    b0 = page.evaluate(STATE)
    page.evaluate("""() => { const b = document.getElementById('ball'), r = b.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
      const ev = (t, X, Y) => b.dispatchEvent(new PointerEvent(t, { pointerId: 7, pointerType: 'touch', isPrimary: true, clientX: X, clientY: Y, bubbles: true, cancelable: true }));
      ev('pointerdown', x, y); ev('pointermove', x, y + 60); ev('pointermove', x, y + 120); ev('pointerup', x, y + 120); }""")
    page.wait_for_timeout(200)
    b1 = page.evaluate(STATE)
    ck("kéo nút tròn xuống 120px trên màn đang xoay → nút dời 120px theo chiều ngang của khung (đúng hướng), không mở thanh nút nhỏ",
       abs((b1["bl"] - b0["bl"]) - 120) <= 2 and abs(b1["bt"] - b0["bt"]) <= 2 and not b1["mini"], [b0, b1])
    ck("… nhớ chỗ (cb_ball)", bool(re.match(r"^\d\.\d{3},\d\.\d{3}$", page.evaluate("localStorage.getItem('cb_ball') || ''"))), page.evaluate("localStorage.getItem('cb_ball')"))
    tap(page, "#ball"); tap(page, '#mini [data-a="bars"]'); page.wait_for_timeout(300)
    s = page.evaluate(STATE)
    ck("Hiện thanh → thanh dưới về, nút tròn ẩn (tạm, BLEED.tmp)", s["bar"] and not s["ball"] and not s["bleed"] and s["tmp"], s)
    page.evaluate(LIVE, [720, 1280]); page.wait_for_timeout(400)
    s = page.evaluate(STATE)
    ck("máy về dọc → thôi tràn, bỏ cờ tạm", not s["bleed"] and not s["tmp"] and s["bar"], s)
    page.evaluate(LIVE, [1280, 720]); page.wait_for_timeout(400)
    ck("máy ngang lại → TỰ tràn lại", page.evaluate(STATE)["bleed"])

    print("— Công cụ → Tràn màn hình: Tắt · Luôn bật · Tự động")
    tap(page, "#ball"); tap(page, '#mini [data-a="menu"]'); page.wait_for_timeout(450)
    ck("nút tròn → Công cụ mở ngăn kéo (thanh nút nhỏ thu lại)", page.is_visible("#menu .in") and not page.evaluate(STATE)["mini"])
    page.click('#bleed-seg [data-bleed="off"]'); page.wait_for_timeout(400)
    s = page.evaluate(STATE)
    ck("Tắt → máy ngang vẫn hiện thanh, nhớ cb_bleed=off", not s["bleed"] and s["bar"] and page.evaluate("localStorage.getItem('cb_bleed')") == "off", s)
    page.evaluate("() => { document.getElementById('menu').hidden = true; }"); page.evaluate(LIVE, [720, 1280]); page.wait_for_timeout(300)
    page.click('.bar [data-a="menu"]'); page.wait_for_timeout(400)
    page.click('#bleed-seg [data-bleed="on"]'); page.wait_for_timeout(300)
    page.evaluate("() => { document.getElementById('menu').hidden = true; }"); page.wait_for_timeout(300)
    s = page.evaluate(STATE)
    ck("Luôn bật → máy DỌC cũng tràn (thanh dưới ẩn, nút tròn)", s["bleed"] and not s["bar"] and s["ball"] and not s["rot"], s)
    ck("… hình kín màn dọc 390×844", abs(s["cv"][2] - 390) <= 1 and abs(s["cv"][3] - 844) <= 1, s)
    page.screenshot(path=os.path.join(SHOTS, "6-iphone-doc-luon-tran.png"))
    tap(page, "#ball"); tap(page, '#mini [data-a="menu"]'); page.wait_for_timeout(400)
    page.click('#bleed-seg [data-bleed="auto"]'); page.wait_for_timeout(400)
    s = page.evaluate(STATE)
    ck("Tự động → máy dọc thôi tràn", not s["bleed"] and s["bar"] and s["mode"] == "auto", s)
    ck("không lỗi trang", not errs, errs)
    ctx.close()

    # ===================== iPhone 15 Pro thật: Dynamic Island · #125 =====================
    # web-3.56 · 12/12j: khách iPhone khoá xoay + mở từ MH chính → màn xoay CSS; mép trái hình = dải thanh trạng thái 59 px (Dynamic Island) mà iOS
    # không đưa cú chạm xuống trang · đảo chiều: mép đó là thanh vuốt 34 px. Giả khoảng chừa thật bằng CDP Emulation.setSafeAreaInsetsOverride.
    UA_IP = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
    GEO = """() => { const R = id => { const e = document.getElementById(id); if (!e || e.hidden || !e.getClientRects().length) return null; const r = e.getBoundingClientRect();
        return [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]; };
      return { ios: document.documentElement.classList.contains('ios'), rot: document.body.classList.contains('rot'), bleed: document.body.classList.contains('bleed'),
        ball: R('ball'), mini: R('mini'), cv: R('cv'), bg: getComputedStyle(document.getElementById('v-play')).backgroundColor }; }"""
    DEAD = lambda r, top=59, bot=852 - 34: bool(r) and r[1] >= top and r[3] <= bot and r[0] >= 0 and r[2] <= 393   # khung (toạ độ màn dọc thật) nằm ngoài dải chết

    def ip_page(ua, ccw=False, ball=None, w=1280, h=720):
        c = br.new_context(viewport={"width": 393, "height": 852}, device_scale_factor=3, is_mobile=True, has_touch=True, locale="vi-VN", **({"user_agent": ua} if ua else {}))
        c.route("**/*", guard)
        c.add_init_script("try { localStorage.setItem('br_lang','vi'); localStorage.setItem('cb_fs','0'); localStorage.setItem('cb_a2hs_off','1');"
                          + (" localStorage.setItem('cb_land_ccw','1');" if ccw else "") + (f" localStorage.setItem('cb_ball','{ball}');" if ball else "") + " } catch (e) {}")
        p = c.new_page(); er = []; p.on("pageerror", lambda e: er.append(str(e)[:300]))
        c.new_cdp_session(p).send("Emulation.setSafeAreaInsetsOverride", {"insets": {"top": 59, "bottom": 34, "left": 0, "right": 0}})
        p.goto(URL); p.wait_for_timeout(900); p.evaluate(HOOK); p.evaluate(LIVE, [w, h]); p.wait_for_timeout(900)
        return c, p, er

    print("— iPhone 15 Pro (Dynamic Island · thanh trạng thái 59 px · thanh vuốt 34 px) khoá xoay · #125")
    ctx, page, errs = ip_page(UA_IP)
    g = page.evaluate(GEO)
    ck("iPhone + máy ngang → xoay ngang + tràn màn hình", g["ios"] and g["rot"] and g["bleed"], g)
    ck("nút tròn KHÔNG nằm ở dải Dynamic Island / thanh trạng thái (trên 59 px) hay thanh vuốt (dưới 34 px)", DEAD(g["ball"]), g)
    ck("hình chừa đúng dải chết: kín phần chạm được (y 59 → 818), vẫn hết bề ngang", g["cv"] == [0, 59, 393, 818], g)
    ck("dải chừa màu đen (thanh trạng thái chữ trắng đọc được, như game toàn màn)", g["bg"] == "rgb(0, 0, 0)", g)
    page.screenshot(path=os.path.join(SHOTS, "7-iphone15pro-tran-tranh-dynamic-island.png"))
    tap(page, "#ball"); g = page.evaluate(GEO)
    ck("chạm nút tròn → thanh nút nhỏ hiện, cũng nằm trọn trong vùng chạm được", g["mini"] is not None and DEAD(g["mini"]), g)
    page.screenshot(path=os.path.join(SHOTS, "8-iphone15pro-nut-nho.png"))
    page.evaluate("() => { window.__sent = []; }"); tap(page, '#mini [data-a="home"]')
    ck("… bấm Màn chính → gửi lệnh xuống máy (hết kẹt, về được màn chính)", page.evaluate("() => window.__sent.filter(([t]) => t === T.CMD).length") >= 1)
    page.wait_for_timeout(5300)
    page.evaluate("""() => { const b = document.getElementById('ball'), r = b.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
      const ev = (t, X, Y) => b.dispatchEvent(new PointerEvent(t, { pointerId: 9, pointerType: 'touch', isPrimary: true, clientX: X, clientY: Y, bubbles: true, cancelable: true }));
      ev('pointerdown', x, y); ev('pointermove', x, y - 60); ev('pointermove', x - 300, y - 400); ev('pointerup', x - 300, y - 400); }""")
    page.wait_for_timeout(200); g = page.evaluate(GEO)
    ck("kéo nút tròn hết cỡ về phía Dynamic Island → dừng ở mép vùng chạm được (không chui vào dải chết)", DEAD(g["ball"]) and g["ball"][1] <= 59 + 6, g)
    ck("không lỗi trang", not errs, errs)
    ctx.close()
    for cb in ("0.000,0.300", "0,0", "1,1", "0.000,1.000"):
        ctx, page, errs = ip_page(UA_IP, ball=cb); g = page.evaluate(GEO)
        ck(f"chỗ đã nhớ cũ cb_ball={cb} (nằm ở dải chết trước web-3.56) → tự kéo vào vùng chạm được", DEAD(g["ball"]) and not errs, [g, errs])
        ctx.close()
    ctx, page, errs = ip_page(UA_IP, ccw=True); g = page.evaluate(GEO)
    ck("đảo chiều xoay (thanh vuốt về MH chính ở mép trái hình) → nút tròn + hình vẫn tránh dải chết", DEAD(g["ball"]) and g["cv"] == [0, 59, 393, 818] and not errs, [g, errs])
    tap(page, "#ball"); g = page.evaluate(GEO)
    ck("… thanh nút nhỏ trong vùng chạm được", g["mini"] is not None and DEAD(g["mini"]), g)
    ctx.close()
    ctx, page, errs = ip_page(None); g = page.evaluate(GEO)
    ck("Android (cùng khoảng chừa): tràn kín cả màn như cũ (cú chạm quanh tai thỏ vẫn tới) · nút tròn vẫn trong vùng an toàn",
       not g["ios"] and g["cv"] == [0, 0, 393, 852] and DEAD(g["ball"]) and not errs, [g, errs])
    ctx.close()
    # iPhone MỞ khoá xoay, cầm ngang thật (không xoay CSS): Dynamic Island ở mép trái → khoảng chừa trái / phải 59 px, thanh vuốt dưới 21 px
    ctx = br.new_context(viewport={"width": 852, "height": 393}, device_scale_factor=3, is_mobile=True, has_touch=True, locale="vi-VN", user_agent=UA_IP); ctx.route("**/*", guard)
    ctx.add_init_script("try { localStorage.setItem('br_lang','vi'); localStorage.setItem('cb_fs','0'); localStorage.setItem('cb_a2hs_off','1'); localStorage.setItem('cb_ball','0,0.5'); } catch (e) {}")
    page = ctx.new_page(); errs = []; page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    ctx.new_cdp_session(page).send("Emulation.setSafeAreaInsetsOverride", {"insets": {"top": 0, "bottom": 21, "left": 59, "right": 59}})
    page.goto(URL); page.wait_for_timeout(900); page.evaluate(HOOK); page.evaluate(LIVE, [1280, 720]); page.wait_for_timeout(900)
    g = page.evaluate(GEO)
    ck("iPhone cầm ngang thật (mở khoá xoay): tràn, không xoay CSS · hình + nút tròn tránh Dynamic Island (trái 59) / mép phải 59 / thanh vuốt 21",
       g["bleed"] and not g["rot"] and g["cv"] and g["cv"][0] >= 59 and g["cv"][2] <= 852 - 59 and g["cv"][3] <= 393 - 21
       and g["ball"] and g["ball"][0] >= 59 and g["ball"][2] <= 852 - 59 and g["ball"][3] <= 393 - 21 and not errs, [g, errs])
    page.screenshot(path=os.path.join(SHOTS, "9-iphone-ngang-that.png"))
    ctx.close()

    # ===================== iPhone DỌC · web-3.73 · #229 =====================
    print("— iPhone 15 Pro + máy cloud DỌC (Tự động tràn màn hình) · web-3.73 · #229")
    ctx, page, errs = ip_page(UA_IP, w=720, h=1280)
    g = page.evaluate(GEO); s = page.evaluate(STATE)
    ck("iPhone + Tự động + máy dọc → html.ios, body.bleed, nút tròn hiện, thanh dưới ẩn, không rot",
       g["ios"] and g["bleed"] and not g["rot"] and s["ball"] and not s["bar"] and s["mode"] == "auto", [g, s])
    ck("iPhone dọc tràn màn hình: canvas và nút tròn nằm trong vùng an toàn (top >= 59, bottom <= 818)",
       DEAD(g["cv"]) and DEAD(g["ball"]), g)
    page.screenshot(path=os.path.join(SHOTS, "10-iphone15pro-doc-tran-man-hinh.png"))
    tap(page, "#ball"); tap(page, '#mini [data-a="bars"]'); page.wait_for_timeout(300)
    s = page.evaluate(STATE)
    ck("iPhone dọc bấm 'Hiện thanh' → thanh dưới hiện (BLEED.tmp)", s["bar"] and not s["bleed"] and not s["ball"] and s["tmp"], s)
    page.evaluate("fitApp()"); page.wait_for_timeout(300)
    s = page.evaluate(STATE)
    ck("… sau fitApp() + 300ms vẫn còn thanh (BLEED.tmp không bị xoá trên iPhone dọc)", s["bar"] and not s["bleed"] and s["tmp"], s)
    page.evaluate("() => { BLEED.tmp = false; fitApp(); }"); page.wait_for_timeout(300)
    ck("iPhone: mục Công cụ → Toàn màn hình (#m-full) KHÔNG ẩn", not page.evaluate("document.getElementById('m-full').hidden"))
    page.evaluate("fsBtn()"); page.wait_for_timeout(300)
    s = page.evaluate(STATE)
    ck("fsBtn() trên iPhone khi đang tràn → tắt: thanh dưới hiện, cb_bleed='off'",
       not s["bleed"] and s["bar"] and page.evaluate("localStorage.getItem('cb_bleed')") == "off", s)
    page.evaluate("fsBtn()"); page.wait_for_timeout(300)
    s = page.evaluate(STATE)
    ck("fsBtn() trên iPhone gọi lại → bật: tràn màn hình, nút tròn hiện, cb_bleed='on'",
       s["bleed"] and not s["bar"] and s["ball"] and page.evaluate("localStorage.getItem('cb_bleed')") == "on", s)
    ck("không lỗi trang (iPhone dọc)", not errs, errs)
    ctx.close()

    # ===================== iPhone mở từ MH chính (standalone) + env=0 · web-3.88 · #99 =====================
    print("— iPhone standalone (iOS 18, env=0, viewport 393×793 / screen 393×852) · web-3.88 · #99")
    UA_IP18 = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
    UA_AND = "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
    IOS_STAT = """() => {
      const st = getComputedStyle(document.getElementById('stage'));
      const c = document.getElementById('cv').getBoundingClientRect();
      const b = document.getElementById('ball').getBoundingClientRect();
      const dbg = document.getElementById('iosdbg');
      return {
        ver: VER,
        ios: document.documentElement.classList.contains('ios'),
        rot: document.body.classList.contains('rot'),
        ccw: document.body.classList.contains('ccw'),
        bleed: document.body.classList.contains('bleed'),
        iosTop: getComputedStyle(document.documentElement).getPropertyValue('--ios-top').trim(),
        padL: parseFloat(st.paddingLeft) || 0,
        padR: parseFloat(st.paddingRight) || 0,
        cv: [Math.round(c.left), Math.round(c.top), Math.round(c.right), Math.round(c.bottom)],
        ball: [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)],
        dbgVis: !!dbg && !dbg.hidden && dbg.getClientRects().length > 0,
        dbgFont: dbg ? getComputedStyle(dbg).fontSize : '',
        dbgTxt: dbg ? dbg.textContent : ''
      };
    }"""

    # (a) iPhone standalone=true, viewport 393×793, screen 393×852, máy cloud ngang (cw)
    ctx = br.new_context(viewport={"width": 393, "height": 793}, screen={"width": 393, "height": 852},
                         device_scale_factor=3, is_mobile=True, has_touch=True, locale="vi-VN", user_agent=UA_IP18)
    ctx.route("**/*", guard)
    ctx.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true}); try { localStorage.setItem('br_lang','vi'); localStorage.setItem('cb_fs','0'); localStorage.setItem('cb_a2hs_off','1'); } catch (e) {}")
    page = ctx.new_page(); errs = []; page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    page.goto(URL); page.wait_for_timeout(900); page.evaluate(HOOK); page.evaluate(LIVE, [1280, 720]); page.wait_for_timeout(600)
    st = page.evaluate(IOS_STAT)
    ck("(a) iPhone standalone: body.rot bật", st["ios"] and st["rot"] and not st["ccw"], st)
    ck("(a) iPhone standalone (screen 852, env=0): --ios-top = 59px", st["iosTop"] == "59px", st)
    ck("(a) khoảng chừa trên vật lý (padding-left #stage khi cw) >= 59", st["padL"] >= 59, st)
    ck("(a) hình (#cv) có top vật lý >= 59 và nằm trọn trong [0, 852]", st["cv"][1] >= 59 and st["cv"][1] >= 0 and st["cv"][3] <= 852, st)
    ck("(a) nút tròn nổi nằm dưới thanh trạng thái (top >= 59) · không hiện #iosdbg khi thiếu tham số", st["ball"][1] >= 59 and not st["dbgVis"], st)
    page.screenshot(path=os.path.join(SHOTS, "after-a.png"))
    # đảo chiều ccw trên cùng cấu hình (a)
    page.evaluate("() => { LCCW = true; fitApp(); }"); page.wait_for_timeout(300)
    st_ccw = page.evaluate(IOS_STAT)
    ck("(a) đảo chiều ccw: padding-right #stage >= 59, hình vẫn nằm trong [59, 852]", st_ccw["ccw"] and st_ccw["padR"] >= 59 and st_ccw["cv"][1] >= 59 and st_ccw["cv"][3] <= 852, st_ccw)
    # nếu iOS báo env(safe-area-inset-top)=59 thật → --ios-top trở về 0px (không đè)
    ctx.new_cdp_session(page).send("Emulation.setSafeAreaInsetsOverride", {"insets": {"top": 59, "bottom": 34, "left": 0, "right": 0}})
    page.evaluate("() => { LCCW = false; fitApp(); }"); page.wait_for_timeout(300)
    st_env = page.evaluate(IOS_STAT)
    ck("(a) iPhone standalone nhưng env(safe-area-inset-top)=59 thật → --ios-top = 0px, hình vẫn tránh 59 px", st_env["iosTop"] == "0px" and st_env["padL"] >= 59 and st_env["cv"][1] >= 59, st_env)
    ck("(a) không lỗi trang", not errs, errs)
    ctx.close()

    # (b) Cùng iPhone nhưng standalone=false (Safari): --ios-top = 0px, bố cục như cũ
    ctx = br.new_context(viewport={"width": 393, "height": 793}, screen={"width": 393, "height": 852},
                         device_scale_factor=3, is_mobile=True, has_touch=True, locale="vi-VN", user_agent=UA_IP18)
    ctx.route("**/*", guard)
    ctx.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>false}); try { localStorage.setItem('br_lang','vi'); localStorage.setItem('cb_fs','0'); localStorage.setItem('cb_a2hs_off','1'); } catch (e) {}")
    page = ctx.new_page(); errs = []; page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    page.goto(URL); page.wait_for_timeout(900); page.evaluate(HOOK); page.evaluate(LIVE, [1280, 720]); page.wait_for_timeout(600)
    st = page.evaluate(IOS_STAT)
    ck("(b) iPhone Safari (standalone=false): --ios-top = 0px, bố cục như cũ (padding-left 0, hình từ y=0)",
       st["ios"] and st["rot"] and st["iosTop"] == "0px" and st["padL"] == 0 and st["cv"] == [0, 0, 393, 793] and not errs, [st, errs])
    ctx.close()

    # (c) Android 412×915: không đổi gì so với trước (--ios-top 0, padding như cũ)
    ctx = br.new_context(viewport={"width": 412, "height": 915}, screen={"width": 412, "height": 915},
                         device_scale_factor=3, is_mobile=True, has_touch=True, locale="vi-VN", user_agent=UA_AND)
    ctx.route("**/*", guard)
    ctx.add_init_script("try { localStorage.setItem('br_lang','vi'); localStorage.setItem('cb_fs','0'); } catch (e) {}")
    page = ctx.new_page(); errs = []; page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    page.goto(URL); page.wait_for_timeout(900); page.evaluate(HOOK); page.evaluate(LIVE, [1280, 720]); page.wait_for_timeout(600)
    st = page.evaluate(IOS_STAT)
    ck("(c) Android 412×915: không đổi (--ios-top 0px, padding 0, hình kín 412×915)",
       not st["ios"] and st["rot"] and st["iosTop"] == "0px" and st["padL"] == 0 and st["cv"] == [0, 0, 412, 915] and not errs, [st, errs])
    ctx.close()

    # (d) ?iosdbg=1 hiện hộp số đo, có chữ VER, chạm vào để ẩn
    ctx = br.new_context(viewport={"width": 393, "height": 793}, screen={"width": 393, "height": 852},
                         device_scale_factor=3, is_mobile=True, has_touch=True, locale="vi-VN", user_agent=UA_IP18)
    ctx.route("**/*", guard)
    ctx.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true}); try { localStorage.setItem('br_lang','vi'); localStorage.setItem('cb_fs','0'); localStorage.setItem('cb_a2hs_off','1'); } catch (e) {}")
    page = ctx.new_page(); errs = []; page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    page.goto(URL + "&iosdbg=1"); page.wait_for_timeout(900); page.evaluate(HOOK); page.evaluate(LIVE, [1280, 720]); page.wait_for_timeout(600)
    st = page.evaluate(IOS_STAT)
    ck("(d) ?iosdbg=1 hiện hộp số đo chữ 11px, có VER + số đo màn / env / --ios-top / rot",
       st["dbgVis"] and st["dbgFont"] == "11px" and st["ver"] in st["dbgTxt"] and "sa=1" in st["dbgTxt"]
       and "scr=393x852" in st["dbgTxt"] and "lvh=" in st["dbgTxt"] and "--ios-top=59px" in st["dbgTxt"] and "rot=1" in st["dbgTxt"], st)
    page.screenshot(path=os.path.join(SHOTS, "after-a-iosdbg.png"))
    tap(page, "#iosdbg")
    page.evaluate("() => fitApp()"); page.wait_for_timeout(200)
    ck("(d) chạm hộp ?iosdbg=1 → ẩn và giữ ẩn sau fitApp()", not page.evaluate(IOS_STAT)["dbgVis"] and not errs, errs)
    ctx.close()

    # ===================== máy tính 1280×800 =====================
    print("— máy tính 1280×800 (chuột)")
    ctx = br.new_context(viewport={"width": 1280, "height": 800}, locale="vi-VN"); ctx.route("**/*", guard)
    ctx.add_init_script("try { localStorage.setItem('br_lang', 'vi'); localStorage.removeItem('cb_bleed'); } catch (e) {}")
    page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    page.goto(URL); page.wait_for_timeout(900)
    page.evaluate(HOOK); page.evaluate(LIVE, [1280, 720]); page.wait_for_timeout(600)
    s = page.evaluate(STATE)
    ck("máy tính + máy ngang + Tự động → KHÔNG tràn (thanh dưới, không dải trên)", not s["bleed"] and s["bar"] and not s["tbar"], s)
    page.evaluate("() => { BLEED.mode = 'on'; fitApp(); }"); page.wait_for_timeout(400)
    s = page.evaluate(STATE)
    ck("Luôn bật → tràn trên máy tính, nút tròn hiện", s["bleed"] and s["ball"] and not s["bar"], s)
    page.click("#ball"); page.wait_for_timeout(250)
    m = page.evaluate("""() => { const m = document.getElementById('mini').getBoundingClientRect(), st = document.getElementById('stage').getBoundingClientRect();
      return { vis: !document.getElementById('mini').hidden, inside: m.left >= st.left - 1 && m.right <= st.right + 1 && m.top >= st.top - 1 && m.bottom <= st.bottom + 1 }; }""")
    ck("bấm chuột nút tròn → thanh nút nhỏ mở, nằm gọn trong khung", m["vis"] and m["inside"], m)
    page.click("#ball"); page.wait_for_timeout(250)
    ck("bấm lần nữa → gập", not page.evaluate(STATE)["mini"])
    ck("không lỗi trang", not errs, errs)
    ctx.close()

    # ===================== tiếng Anh =====================
    ctx = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="en-US"); ctx.route("**/*", guard)
    ctx.add_init_script("try { localStorage.setItem('br_lang', 'en'); localStorage.setItem('cb_fs', '0'); } catch (e) {}")
    page = ctx.new_page(); page.goto(URL); page.wait_for_timeout(900); page.evaluate(HOOK); page.evaluate(LIVE, [720, 1280]); page.wait_for_timeout(300)
    page.click('.bar [data-a="menu"]'); page.wait_for_timeout(450)
    en = page.evaluate("""() => ({ tb: document.querySelector('#menu [data-a="tbar"]').textContent.trim(), bt: document.getElementById('m-bleed-t').textContent,
      seg: Array.from(document.querySelectorAll('#bleed-seg button')).map(b => b.textContent), nap: document.getElementById('di-nap').textContent })""")
    ck("tiếng Anh: Top info bar · Edge-to-edge (Auto · Always · Off) · Top up", en == {"tb": "Top info bar", "bt": "Edge-to-edge", "seg": ["Auto", "Always", "Off"], "nap": "Top up"}, en)
    ctx.close()
    br.close()

ck("bài thử không gọi máy chủ thật", not [u for u in BLOCKED if "127.0.0.1:9" not in u], BLOCKED[:5])
print(f"\n== {OK[0]}/{OK[1]} đạt · ảnh: {SHOTS} ==")
sys.exit(0 if OK[0] == OK[1] else 1)
