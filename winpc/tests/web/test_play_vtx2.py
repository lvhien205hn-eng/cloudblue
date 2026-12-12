# -*- coding: utf-8 -*-
"""THỬ bằng TRÌNH DUYỆT THẬT: VTX2 G2 (12/12a · #107–#111) — trang điều khiển máy play.html giao diện "Ví Thẻ Xếp v2":
   · thanh dưới 6 nút đúng thứ tự (Quay lại · Màn chính · Đa nhiệm · Bàn phím · Dán chữ · Công cụ nổi bật), 390×844 không tràn, chữ không cụt;
     máy PC: Esc / Win+D / Win+Tab (+ Kiểu chạm thứ 7 khi PC cảm ứng) vẫn không tràn
   · dải trên ở 390px (có thanh chuyển máy) đủ "tên · ping · FPS"; 360px chật → tự giấu nút Thu nhỏ tab (vẫn có trong ngăn kéo), rộng lại → hiện lại
   · font chuẩn: Be Vietnam Pro (không mono) + số thẳng cột (tabular-nums) ở số dư / ping / Thông số
   · ngăn kéo Công cụ mở / đóng bằng transform (điện thoại ~82% + nền mờ) · máy tính 1440×900: cột phải 300px, khung hình thu lại (không bị che), bấm lại = gập
   · ô "Tìm công cụ…" so bỏ dấu ("xoay" → "Xoay màn"), KHÔNG tự focus · "Hay dùng" đổi sau khi bấm · đủ mọi data-a cũ trong ngăn kéo · 8 nhóm có nhãn
   · dải trên: số dư đọc profiles.balance (sb giả), ping · FPS, KHÔNG chữ UDP / TCP, đỏ khi còn ≤ 24 giờ (đếm từng giây), vàng ≤ 48 giờ,
     Nạp → /#topup và Gia hạn → /#renew=<id> mở TAB MỚI, nhắc 1 lần mỗi mốc + tiêu đề "(!)"
   · KHÔNG gửi phím xuống máy khi ngăn kéo đang mở (cả cú nhả Esc) · đổi máy đóng cả hộp công cụ (tooldlg)
   Ảnh: iPhone 390×844 + máy tính 1440×900 (Sáng · Tối).
   Chạy:  python3 winpc/tests/web/test_play_vtx2.py [play.html] [thư mục ảnh]"""
import http.server, os, re, sys, tempfile, threading, urllib.parse
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
SHOTS = sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp(prefix="cbvtx2-shots-")
os.makedirs(SHOTS, exist_ok=True)
PID = "00000000-0000-4000-8000-000000000002"
PID2 = "00000000-0000-4000-8000-000000000003"
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:600], flush=True)


# chỉ cho đi: trang thử trên máy này + font / thư viện công khai. Mọi máy chủ khác (cpapi, Supabase…) bị chặn và ghi lại → bài thử không gọi máy chủ thật
ALLOW = ("localhost", "127.0.0.1", "fonts.googleapis.com", "fonts.gstatic.com", "cdn.jsdelivr.net")
BLOCKED = []


def guard(route):
    if (urllib.parse.urlsplit(route.request.url).hostname or "") in ALLOW: return route.continue_()
    BLOCKED.append(route.request.url); return route.abort()


SRC = open(PLAY, encoding="utf-8").read()
# data-a của ⋯ cũ (main eee61ab, trước VTX2) — ngăn kéo mới phải có ĐỦ
OLD_MENU = ("close voldown volup rotate notif power paste copyin stats full kb typetx shot reload quality landflip winmini wintile winfull winrefit wingrow "
            "winshrink winwide winnarrow dpibig dpismall dpireset swidth macro web apps clone gps apkfile apklink store root termux rootall proxy reboot multi "
            "swphone android list").split()
GROUPS_VI = ["Màn hình", "Âm thanh", "Bàn phím & chữ", "Tệp & ứng dụng", "Cửa sổ / Tab", "Máy", "Kết nối", "Tự động (macro)"]
GROUPS_EN = ["Screen", "Audio", "Keyboard & text", "Files & apps", "Windows / Tabs", "Phone", "Connection", "Automation (macro)"]

print("— mã nguồn")
mi = SRC.index('<div class="sheet" id="menu" hidden>'); mj = SRC.index("<!-- ⚡ TỰ ĐỘNG CLICK", mi)
menu_src = SRC[mi:mj]
miss = [a for a in OLD_MENU if f'data-a="{a}"' not in menu_src]
ck(f"ngăn kéo (#menu tĩnh) có đủ {len(OLD_MENU)} data-a cũ + Gia hạn máy này + Thông tin máy", not miss and 'data-a="renew"' in menu_src and 'data-a="minfo"' in menu_src, miss)
ck("nhãn nhóm KHÔNG mang data-a", not re.search(r'class="mgt"[^>]*data-a=', menu_src))
m = re.search(r'for \(const sid of \[([^\]]*)\]\) \{ const se = \$\(sid\); if \(se\) se\.hidden = true; \}', SRC)
ck("đổi máy (swGo) đóng cả ngăn kéo lẫn hộp công cụ tooldlg", m and '"menu"' in m.group(1) and '"tooldlg"' in m.group(1), m and m.group(1))
ck('const VER = "web-3.51" trở lên (3.52 #119 · 3.53 #120)', re.search(r'^const VER = "web-3\.5[1-9]";', SRC, re.M) is not None)
ck("có preconnect fonts.gstatic.com + Be Vietnam Pro 400–800",
   'rel="preconnect" href="https://fonts.gstatic.com" crossorigin' in SRC and re.search(r"Be\+Vietnam\+Pro:wght@400;500;600;700;800", SRC) is not None)
ck("không đè --font bằng chữ hệ thống trên iOS", not re.search(r"html\.ios\{--font:", SRC))

site = tempfile.mkdtemp(prefix="cbsite-")
open(os.path.join(site, "play.html"), "w", encoding="utf-8").write(SRC)


class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=site, **k)
    def log_message(self, *a): pass


hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q); threading.Thread(target=hs.serve_forever, daemon=True).start()
# api= trỏ về cổng đóng trên máy này → mọi lệnh cpapi (vd homeSync khi mở ngăn kéo) hỏng ngay tại chỗ, KHÔNG gọi máy chủ thật
URL = f"http://localhost:{hs.server_address[1]}/play.html?test=1&id={PID}&ids={PID},{PID2}&ws=ws://127.0.0.1:9/v2/stream&api=http://127.0.0.1:9&name=M%C3%A1y%2002"

HOOK = """() => {
  window.__sent = []; send = (t, b) => window.__sent.push([t, Array.from(b || [])]);
}"""
KEYS = "() => window.__sent.filter(([t]) => t === T.KEY || t === T.TEXT).length"
# số dư giả: ghi lại bảng / cột / điều kiện được hỏi
FAKE_SB = """(bal) => { window.__q = [];
  sb = { from: t => ({ select: c => ({ eq: (k, v) => ({ maybeSingle: async () => { window.__q.push([t, c, k, v]); return { data: { balance: bal }, error: null }; } }) }) }) };
  TOPB.balTry = 0; return balLoad(true); }"""
# giả máy đang chạy: dừng vòng tự nối lại (cổng thử ws://127.0.0.1:9 không có gì → nó sẽ hiện lại lớp "Đang nối lại…"),
# bỏ lớp "đang mở máy", vẽ 1 màn hình chính mẫu lên khung (chỉ để chụp ảnh — không có máy thật trong bài thử)
LIVE = """(dark) => {
  clearTimeout(P.timer); P.cseq++; connect = async () => {}; overlay = () => {};
  P.first = true; P.fps = 60; P.rtt = 18; RT.on = true; RT.rtt = 12; $("ovl").hidden = true;
  const c = $("cv"), g = c.getContext("2d"); if (!g) return;
  const W = c.width, H = c.height, gr = g.createLinearGradient(0, 0, W, H);
  gr.addColorStop(0, "#0b5fff"); gr.addColorStop(.55, "#1b7fd6"); gr.addColorStop(1, "#0a1a3a"); g.fillStyle = gr; g.fillRect(0, 0, W, H);
  g.fillStyle = "rgba(255,255,255,.95)"; g.textAlign = "center"; g.font = "700 96px sans-serif"; g.fillText("21:40", W / 2, H * .24);
  g.font = "500 30px sans-serif"; g.fillText("CloudBlue", W / 2, H * .24 + 52);
  const cols = ["#ff9f0a", "#30d158", "#64d2ff", "#bf5af2", "#ff375f", "#ffd60a", "#0a84ff", "#5e5ce6"];
  for (let i = 0; i < 8; i++) { const x = 70 + (i % 4) * 110, y = H * .62 + Math.floor(i / 4) * 120; g.fillStyle = cols[i];
    g.beginPath(); if (g.roundRect) g.roundRect(x, y, 80, 80, 20); else g.rect(x, y, 80, 80); g.fill(); }
  g.fillStyle = "rgba(255,255,255,.25)"; g.fillRect(W * .3, H - 40, W * .4, 8);
}"""
UNTIL = """(h) => { const u = new Date(Date.now() + h * 3600e3).toISOString();
  window.swList = () => [{ id: P.id, kind: "", name: P.name, until: u }, { id: "%s", kind: "", name: "Máy 03", until: "" }]; topPaint(); return u; }""" % PID2
VIS_TOOLS = """() => Array.from(document.querySelectorAll('#menu .mg .grid > button')).filter(b => b.getClientRects().length).map(b => b.textContent.replace(/\\s+/g, ' ').trim())"""


def tx(page):           # transform đang tính của khung ngăn kéo (dịch ngang, px)
    return page.evaluate("""() => { const t = getComputedStyle(document.querySelector('#menu .in')).transform;
      if (!t || t === 'none') return 0; const m = t.match(/matrix\\(([^)]+)\\)/); return m ? parseFloat(m[1].split(',')[4]) : NaN; }""")


with sync_playwright() as pw:
    br = pw.chromium.launch()

    # ===================== iPhone 390×844 (Sáng) =====================
    print("— iPhone 390×844 · Sáng · Tiếng Việt")
    ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True, locale="vi-VN"); ctx.route("**/*", guard)
    ctx.add_init_script("try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_theme', 'light'); localStorage.removeItem('cb_tool_recent'); localStorage.setItem('cb_tbar', '1'); } catch (e) {}")
    page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    page.goto(URL); page.wait_for_timeout(900)
    page.evaluate(HOOK)
    ck("trang theo chế độ Sáng của web (br_theme)", page.evaluate("document.documentElement.dataset.theme") == "light")

    bar = page.evaluate("""() => { const b = document.querySelector('#v-play > .bar'), r = b.getBoundingClientRect();
      const bs = Array.from(b.querySelectorAll(':scope > button')).filter(x => x.getClientRects().length);
      return { a: bs.map(x => x.dataset.a), t: bs.map(x => x.querySelector('.bl').textContent.trim()), w: r.width, sw: b.scrollWidth, cw: b.clientWidth,
               out: bs.filter(x => { const q = x.getBoundingClientRect(); return q.left < r.left - 1 || q.right > r.right + 1 || q.right > innerWidth; }).length,
               cut: bs.filter(x => { const l = x.querySelector('.bl'); return l.scrollWidth > l.clientWidth; }).map(x => x.dataset.a),
               cta: getComputedStyle(b.querySelector('[data-a=menu]')).backgroundImage }; }""")
    ck("thanh dưới 6 nút đúng thứ tự: back · home · recents · kb · paste · menu", bar["a"] == ["back", "home", "recents", "kb", "paste", "menu"], bar["a"])
    ck("chữ dưới biểu tượng: Quay lại · Màn chính · Đa nhiệm · Bàn phím · Dán chữ · Công cụ",
       bar["t"] == ["Quay lại", "Màn chính", "Đa nhiệm", "Bàn phím", "Dán chữ", "Công cụ"], bar["t"])
    ck("thanh không tràn ở 390px, chữ dưới biểu tượng không bị cắt '…'", bar["sw"] <= bar["cw"] + 1 and bar["out"] == 0 and bar["cut"] == [], bar)
    ck("nút Công cụ nổi bật (nền chuyển màu xanh)", "gradient" in bar["cta"], bar["cta"])
    page.click('.bar [data-a="paste"]'); page.wait_for_timeout(200)
    ck("nút Dán chữ (mới) mở hộp dán chữ", page.is_visible("#dlg"))
    page.evaluate("document.getElementById('dlg').hidden = true")

    # dải trên
    page.evaluate(FAKE_SB, 1250000); page.wait_for_timeout(300)
    ck("dải trên hiện số dư từ profiles.balance của chính khách (1.250.000đ)",
       page.inner_text("#tb-bal") == "1.250.000đ" and page.evaluate("window.__q") == [["profiles", "balance", "id", "test"]], (page.inner_text("#tb-bal"), page.evaluate("window.__q")))
    ck("dải trên: ‹ về danh sách · nút Nạp (tab mới) · tên máy", page.is_visible('#tbar [data-a="list"]') and page.get_attribute("#tb-nap", "target") == "_blank"
       and page.get_attribute("#tb-nap", "href") == "/#topup" and page.inner_text("#tb-nm") == "Máy 02", page.inner_text("#tbar"))
    page.evaluate(LIVE, False); page.evaluate("topPaint()")
    t = page.inner_text("#tbar")
    ck("ping (RT.on ? RT.rtt : P.rtt) + FPS, KHÔNG có chữ UDP / TCP", "12 ms" in t and "60 FPS" in t and not re.search(r"UDP|TCP", t, re.I), t)
    ff = page.evaluate("""() => ['#tb-nm', '#tb-bal', '#tb-ping', '#tb-nap', '.bar [data-a=menu] .bl', '#stats', '#menu .mgt'].map(s => {
      const e = document.querySelector(s), c = e && getComputedStyle(e); return [s, c ? c.fontFamily : '?', c ? c.fontVariantNumeric : '?']; })""")
    ck("font chuẩn: dải trên · thanh dưới · Thông số · nhãn nhóm dùng Be Vietnam Pro (không mono); số dư / ping / Thông số thẳng cột (tabular-nums)",
       all(f.startswith('"Be Vietnam Pro"') for _s, f, _n in ff) and all("tabular-nums" in n for s, _f, n in ff if s in ("#tb-bal", "#tb-ping", "#stats")), ff)
    FIT = """() => { const n = document.querySelector('#tbar .tb-net'), w = document.getElementById('win-btn');
      return { cut: n.scrollWidth > n.clientWidth, tight: document.getElementById('tbar').classList.contains('tight'), win: !!w.getClientRects().length, t: n.textContent }; }"""
    page.evaluate("document.getElementById('aud-btn').hidden = false; topPaint()"); f1 = page.evaluate(FIT)
    page.set_viewport_size({"width": 360, "height": 780}); page.wait_for_timeout(1300); f2 = page.evaluate(FIT)
    page.set_viewport_size({"width": 390, "height": 844}); page.wait_for_timeout(1300); f3 = page.evaluate(FIT)
    ck("390px (có thanh chuyển máy + nút âm thanh): đủ 'tên · ping · FPS' không bị cắt, vẫn có nút Thu nhỏ tab", not f1["cut"] and f1["win"] and not f1["tight"], f1)
    ck("360px chật → giấu nút Thu nhỏ tab (vẫn có trong ngăn kéo) để ping · FPS không bị cắt; rộng lại → hiện lại",
       not f2["cut"] and f2["tight"] and not f2["win"] and not f3["tight"] and f3["win"] and not f3["cut"], (f2, f3))
    with ctx.expect_page() as pi: page.click("#tb-nap")
    np = pi.value; np.wait_for_load_state()
    ck("Nạp mở /#topup ở TAB MỚI, trang điều khiển vẫn ở nguyên", np.url.endswith("/#topup") and "play.html" in page.url, (np.url, page.url))
    np.close()
    ck("còn hạn xa (> 48 giờ) → dải bình thường, không dòng nhắc", page.evaluate(UNTIL, 100) and not page.evaluate("document.getElementById('tbar').className.match(/warn|bad/)")
       and page.is_hidden("#tb-exp"))
    page.evaluate(UNTIL, 40); page.wait_for_timeout(100)
    ck("còn ≤ 48 giờ → dải VÀNG + đếm ngược", page.evaluate("document.getElementById('tbar').classList.contains('warn')") and page.is_visible("#tb-exp"), page.inner_text("#tbar"))
    page.evaluate("document.getElementById('toast').hidden = true")
    page.evaluate(UNTIL, 18.7); page.wait_for_timeout(100)
    # đồng hồ 1 giây chạy lệch pha với lúc đặt hạn → số giây đổi sau 1–2 giây: chờ 2,2 giây cho chắc
    e1 = page.inner_text("#tb-exp-t"); page.wait_for_timeout(2200); e2 = page.inner_text("#tb-exp-t")
    col = page.evaluate("getComputedStyle(document.querySelector('#tbar .tb-pill')).borderTopColor")
    ck("còn ≤ 24 giờ → dải ĐỎ 'Hết hạn sau HH:MM:SS' đếm từng giây", page.evaluate("document.getElementById('tbar').classList.contains('bad')")
       and re.fullmatch(r"Hết hạn sau 18:4\d:\d\d", e1) and e1 != e2 and col == "rgb(224, 53, 79)", (e1, e2, col))
    ck("nút Gia hạn → /#renew=<máy> ở tab mới", page.get_attribute("#tb-renew", "href") == "/#renew=" + PID and page.get_attribute("#tb-renew", "target") == "_blank")
    tt = page.inner_text("#toast-t")
    ck("tới mốc → hộp nhắc có nút Gia hạn + tiêu đề tab '(!) Máy sắp hết hạn'", "hết hạn sau" in tt and page.is_visible("#toast .btn")
       and page.title().startswith("(!) Máy sắp hết hạn"), (tt, page.title()))
    page.evaluate("document.getElementById('toast').hidden = true; topPaint()"); page.wait_for_timeout(100)
    ck("cùng mốc không nhắc lại lần 2", page.is_hidden("#toast"))
    with ctx.expect_page() as pi: page.click("#tb-renew")
    np = pi.value; np.wait_for_load_state()
    ck("bấm Gia hạn trên dải → tab mới /#renew=<máy>", np.url.endswith("/#renew=" + PID), np.url)
    np.close()
    page.screenshot(path=os.path.join(SHOTS, "iphone-390-1-dai-tren-do-sang.png"))

    # ngăn kéo
    d0 = page.evaluate("getComputedStyle(document.getElementById('menu')).display")
    ck("ngăn kéo đóng hẳn: không dựng (như tấm cũ)", page.is_hidden("#menu") and d0 == "none", d0)
    page.click('.bar [data-a="menu"]'); page.wait_for_timeout(70)
    x1 = tx(page); page.wait_for_timeout(450); x2 = tx(page)
    info = page.evaluate("""() => { const m = document.getElementById('menu'), r = m.querySelector('.in').getBoundingClientRect(), cs = getComputedStyle(m.querySelector('.in'));
      return { w: r.width, right: r.right, an: cs.animationName, bd: getComputedStyle(m, '::before').opacity, ae: document.activeElement && document.activeElement.id,
               g: Array.from(m.querySelectorAll('.mg > .mgt')).map(x => x.textContent.trim()) }; }""")
    ck("bấm Công cụ → ngăn kéo trượt từ phải bằng transform (translateX giảm về 0), ~82% bề rộng, nền mờ", page.is_visible("#menu") and 0 < x1 < info["w"] and x2 == 0
       and info["an"] == "drw-in" and 0.78 * 390 <= info["w"] <= 0.86 * 390 and abs(info["right"] - 390) < 1 and info["bd"] == "1", (x1, x2, info))
    ck("ô Tìm công cụ KHÔNG tự focus", info["ae"] != "drw-q" and page.get_attribute("#drw-q", "placeholder") == "Tìm công cụ…", info["ae"])
    ck("8 nhóm có nhãn đúng thứ tự", info["g"] == GROUPS_VI, info["g"])
    ck("đủ mọi data-a cũ có trong ngăn kéo đang mở", page.evaluate("(a) => a.filter(x => !document.querySelector('#menu [data-a=\"' + x + '\"]'))", OLD_MENU) == [])
    ck("'Hay dùng' chưa có gì → ẩn", page.is_hidden("#drw-rec"))
    page.screenshot(path=os.path.join(SHOTS, "iphone-390-2-ngan-keo-sang.png"))

    # không gửi phím khi ngăn kéo mở
    page.evaluate("window.__sent = []")
    for k in ("a", "Enter", "ArrowLeft", "Backspace"): page.keyboard.press(k)
    n_open = page.evaluate(KEYS)
    page.keyboard.press("Escape"); page.wait_for_timeout(70)
    x3 = tx(page); hid = page.is_hidden("#menu"); page.wait_for_timeout(300)
    n_esc = page.evaluate(KEYS)
    ck("ngăn kéo mở → KHÔNG gửi phím xuống máy; Esc đóng ngăn kéo (không gửi cả cú nhả Esc)", n_open == 0 and n_esc == 0 and page.is_hidden("#menu"), (n_open, n_esc))
    ck("đóng → ẩn ngay, khung trượt ra bằng transform rồi thôi dựng", hid and x3 > 0 and page.evaluate("getComputedStyle(document.getElementById('menu')).display") == "none", (hid, x3))
    page.keyboard.press("a"); page.wait_for_timeout(100)
    ck("ngăn kéo đóng → gõ lại vào máy bình thường", page.evaluate(KEYS) >= 1, page.evaluate("window.__sent"))

    # tìm bỏ dấu
    page.click('.bar [data-a="menu"]'); page.wait_for_timeout(350)
    page.fill("#drw-q", "xoay"); page.wait_for_timeout(150)
    v = page.evaluate(VIS_TOOLS)
    ck("tìm 'xoay' (không dấu) → ra 'Xoay màn', ẩn công cụ khác + nhóm trống", "Xoay màn" in v and "Thông số" not in v and len(v) <= 3
       and page.evaluate("document.querySelector('#menu .mg[data-g=aud]').getClientRects().length") == 0, v)
    page.screenshot(path=os.path.join(SHOTS, "iphone-390-3-tim-xoay.png"))
    page.fill("#drw-q", "THONG SO"); page.wait_for_timeout(100)
    ck("tìm 'THONG SO' → 'Thông số'", page.evaluate(VIS_TOOLS) == ["Thông số"], page.evaluate(VIS_TOOLS))
    page.fill("#drw-q", "gia hạn"); page.wait_for_timeout(100)
    ck("tìm 'gia hạn' (có dấu) → 'Gia hạn máy này'", "Gia hạn máy này" in page.evaluate(VIS_TOOLS), page.evaluate(VIS_TOOLS))
    page.fill("#drw-q", "zzzz"); page.wait_for_timeout(100)
    ck("không khớp gì → câu 'Không thấy công cụ nào khớp'", page.is_visible("#drw-none") and "Không thấy công cụ" in page.inner_text("#drw-none"))
    page.fill("#drw-q", ""); page.wait_for_timeout(100)
    ck("xoá chữ tìm → hiện lại đủ 8 nhóm", page.evaluate("Array.from(document.querySelectorAll('#menu .mg')).filter(g => g.getClientRects().length).length") == 8)

    # Hay dùng
    page.click('#menu [data-a="stats"]'); page.wait_for_timeout(300)
    ck("bấm công cụ (Thông số) → ngăn kéo đóng, công cụ chạy", page.is_hidden("#menu") and page.is_visible("#stats"))
    page.click('.bar [data-a="menu"]'); page.wait_for_timeout(350)
    page.click('#menu [data-a="copyin"]'); page.wait_for_timeout(250)
    page.evaluate("document.getElementById('dlg').hidden = true")
    page.click('.bar [data-a="menu"]'); page.wait_for_timeout(350)
    rec = page.evaluate("() => Array.from(document.querySelectorAll('#drw-chips [data-ra]')).map(c => [c.dataset.ra, c.textContent.trim()])")
    st = page.get_attribute('#menu [data-a="stats"]', "data-stt")
    ck("'Hay dùng' cập nhật sau khi bấm (mới nhất trước) + trạng thái Bật của Thông số", page.is_visible("#drw-rec") and rec == [["copyin", "Copy từ máy"], ["stats", "Thông số"]] and st == "Bật", (rec, st))
    page.screenshot(path=os.path.join(SHOTS, "iphone-390-4-hay-dung.png"))
    page.click('#drw-chips [data-ra="stats"]'); page.wait_for_timeout(300)
    ck("bấm chip 'Hay dùng' = bấm đúng công cụ (Thông số tắt, ngăn kéo đóng)", page.is_hidden("#stats") and page.is_hidden("#menu"))
    page.click('.bar [data-a="menu"]'); page.wait_for_timeout(350)
    page.evaluate("P.fps = 60")          # bật / tắt Thông số ở trên chạy tick() → FPS tính lại từ khung thật (bài thử không có khung nào = 0)
    page.click('#menu [data-a="minfo"]'); page.wait_for_timeout(250)
    mt = page.inner_text("#tooldlg")
    ck("Thông tin máy: tên · loại · HĐH · cấu hình · còn hạn · ping / FPS (không UDP / TCP)", page.is_visible("#tooldlg") and all(k in mt for k in ("Máy 02", "Điện thoại đám mây", "Android", "Còn hạn", "60 FPS"))
       and not re.search(r"UDP|TCP", mt), mt)
    with ctx.expect_page() as pi: page.click("#tl-body .btn")
    np = pi.value; np.wait_for_load_state()
    ck("Thông tin máy → Gia hạn máy này mở /#renew=<máy> tab mới", np.url.endswith("/#renew=" + PID), np.url)
    np.close()
    page.screenshot(path=os.path.join(SHOTS, "iphone-390-5-thong-tin-may.png"))
    page.evaluate("document.getElementById('menu').hidden = false"); page.wait_for_timeout(100)
    ok_go = page.evaluate(f"swGo('{PID2}', 1)"); page.wait_for_timeout(300)
    ck("đổi máy (swGo) đóng ngăn kéo + hộp công cụ", ok_go and page.is_hidden("#menu") and page.is_hidden("#tooldlg"), ok_go)
    page.wait_for_timeout(600)

    # máy PC trên điện thoại cảm ứng: 7 nút vẫn không tràn
    pc = page.evaluate("""() => { P.kind = 'pc'; pcMode(true); pcinPaint(); const b = document.querySelector('#v-play > .bar'), bs = Array.from(b.querySelectorAll(':scope > button')).filter(x => x.getClientRects().length);
      const r = { a: bs.map(x => x.dataset.a), t: bs.map(x => x.querySelector('.bl').textContent.trim()), sw: b.scrollWidth, cw: b.clientWidth, win: getComputedStyle(document.getElementById('win-btn')).display,
                  cut: bs.filter(x => { const l = x.querySelector('.bl'); return l.scrollWidth > l.clientWidth; }).map(x => x.dataset.a) };
      P.kind = ''; pcMode(false); pcinPaint(); return r; }""")
    ck("máy PC: 3 nút đầu Esc / Win+D / Win+Tab, Kiểu chạm là nút thứ 7, vẫn không tràn (chữ không cụt), ẩn nút Thu nhỏ tab", pc["t"][:3] == ["Esc", "Win+D", "Win+Tab"] and pc["a"][-1] == "pcin"
       and len(pc["a"]) == 7 and pc["sw"] <= pc["cw"] + 1 and pc["cut"] == [] and pc["win"] == "none", pc)
    ck("không lỗi JavaScript (iPhone)", not errs, errs)
    ctx.close()

    # ===================== iPhone 390×844 (Tối · English) =====================
    print("— iPhone 390×844 · Tối · English")
    ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True); ctx.route("**/*", guard)
    ctx.add_init_script("try { localStorage.setItem('br_lang', 'en'); localStorage.setItem('br_theme', 'dark'); localStorage.setItem('cb_tbar', '1'); } catch (e) {}")
    page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    page.goto(URL); page.wait_for_timeout(900)
    page.evaluate(HOOK); page.evaluate(FAKE_SB, 86000); page.evaluate(LIVE, True); page.evaluate(UNTIL, 30); page.wait_for_timeout(300)
    page.evaluate("document.getElementById('toast').hidden = true")
    lb = page.evaluate("() => Array.from(document.querySelectorAll('#v-play > .bar > button')).filter(x => x.getClientRects().length).map(x => x.querySelector('.bl').textContent.trim())")
    ck("Tối theo web (br_theme=dark) · tiếng Anh: thanh dưới Back · Home · Recents · Keyboard · Paste · Tools", page.evaluate("document.documentElement.dataset.theme") == "dark"
       and lb == ["Back", "Home", "Recents", "Keyboard", "Paste", "Tools"], lb)
    ck("tiếng Anh: dải trên 'Top up' · 'Expires in HH:MM:SS' · 'Renew'", page.inner_text("#tb-nap") == "Top up" and page.inner_text("#tb-exp-t").startswith("Expires in ")
       and page.inner_text("#tb-renew") == "Renew", page.inner_text("#tbar"))
    page.screenshot(path=os.path.join(SHOTS, "iphone-390-6-dai-tren-vang-toi.png"))
    page.click('.bar [data-a="menu"]'); page.wait_for_timeout(400)
    g = page.evaluate("() => Array.from(document.querySelectorAll('#menu .mg > .mgt')).map(x => x.textContent.trim())")
    ck("tiếng Anh: nhóm + ô tìm đã dịch", g == GROUPS_EN and page.get_attribute("#drw-q", "placeholder") == "Find a tool…", g)
    page.fill("#drw-q", "rotate"); page.wait_for_timeout(150)
    ck("tiếng Anh: tìm 'rotate' → 'Rotate screen'", "Rotate screen" in page.evaluate(VIS_TOOLS), page.evaluate(VIS_TOOLS))
    page.fill("#drw-q", ""); page.wait_for_timeout(100)
    page.screenshot(path=os.path.join(SHOTS, "iphone-390-7-ngan-keo-toi.png"))
    ck("không lỗi JavaScript (iPhone tối)", not errs, errs)
    ctx.close()

    # ===================== máy tính 1440×900 =====================
    for theme in ("light", "dark"):
        print(f"— máy tính 1440×900 · {'Sáng' if theme == 'light' else 'Tối'}")
        ctx = br.new_context(viewport={"width": 1440, "height": 900}, locale="vi-VN"); ctx.route("**/*", guard)
        ctx.add_init_script(f"try {{ localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_theme', '{theme}'); localStorage.setItem('cb_tbar', '1'); }} catch (e) {{}}")
        page = ctx.new_page(); errs = []
        page.on("pageerror", lambda e: errs.append(str(e)[:300]))
        page.goto(URL); page.wait_for_timeout(900)
        page.evaluate(HOOK); page.evaluate(FAKE_SB, 1250000); page.evaluate(LIVE, theme == "dark"); page.evaluate(UNTIL, 18.7); page.wait_for_timeout(300)
        page.evaluate("document.getElementById('toast').hidden = true")
        page.click('.bar [data-a="menu"]'); page.wait_for_timeout(450)
        d = page.evaluate("""() => { const m = document.getElementById('menu'), r = m.querySelector('.in').getBoundingClientRect(), v = document.getElementById('v-play').getBoundingClientRect(),
            c = document.getElementById('cv').getBoundingClientRect(), p = document.querySelector('[data-a=paste][data-kbd]');
          return { dock: document.documentElement.classList.contains('dock'), w: Math.round(r.width), l: Math.round(r.left), vr: Math.round(v.right), cr: Math.round(c.right),
                   bd: getComputedStyle(m, '::before').display, kbd: getComputedStyle(p, '::after').content }; }""")
        ck("máy tính ≥ 1024px: ngăn kéo là cột phải 300px, khung hình thu lại không bị che, không nền mờ", d["dock"] and d["w"] == 300 and d["l"] == 1140
           and d["vr"] == 1140 and d["cr"] <= 1140 and d["bd"] == "none", d)
        ck("máy tính: dòng công cụ có phím tắt (Ctrl+V)", d["kbd"] == '"Ctrl+V"', d["kbd"])
        if theme == "light":
            page.evaluate("window.__sent = []"); page.keyboard.press("a"); page.wait_for_timeout(100)
            n1 = page.evaluate(KEYS)
            page.mouse.click(560, 450); page.wait_for_timeout(150)
            page.evaluate("window.__sent = []"); page.keyboard.press("a"); page.wait_for_timeout(100)
            n2 = page.evaluate(KEYS)
            ck("cột phải mở: chưa bấm vào hình → không gửi phím; bấm vào hình máy → gõ vào máy được (cột vẫn mở)", n1 == 0 and n2 >= 1 and page.is_visible("#menu"), (n1, n2))
            page.click("#drw-q"); page.evaluate("window.__sent = []"); page.keyboard.type("xoay"); page.wait_for_timeout(150)
            ck("gõ vào ô tìm của cột → chữ vào ô tìm, KHÔNG gửi xuống máy", page.evaluate(KEYS) == 0 and page.input_value("#drw-q") == "xoay" and "Xoay màn" in page.evaluate(VIS_TOOLS))
            page.fill("#drw-q", ""); page.wait_for_timeout(100)
        page.screenshot(path=os.path.join(SHOTS, f"may-tinh-1440-{'1-sang' if theme == 'light' else '2-toi'}-cot-cong-cu.png"))
        page.click('.bar [data-a="menu"]'); page.wait_for_timeout(450)
        g = page.evaluate("() => ({ h: document.getElementById('menu').hidden, vr: Math.round(document.getElementById('v-play').getBoundingClientRect().right) })")
        ck("bấm Công cụ lần nữa → gập cột, khung hình nở lại hết bề rộng", g["h"] and g["vr"] == 1440, g)
        if theme == "light":
            page.screenshot(path=os.path.join(SHOTS, "may-tinh-1440-3-sang-gap-cot.png"))
        ck("không lỗi JavaScript (máy tính)", not errs, errs)
        ctx.close()
    br.close()
hs.shutdown()
ck("không gọi máy chủ thật nào (chỉ trang thử trên máy này + font / thư viện công khai)", not BLOCKED, BLOCKED[:5])
print(f"\nplay.html VTX2 G2: {OK[0]}/{OK[1]} đạt · ảnh: {SHOTS}")
sys.exit(0 if OK[0] == OK[1] else 1)
