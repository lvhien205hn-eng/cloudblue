# -*- coding: utf-8 -*-
"""THỬ bằng TRÌNH DUYỆT THẬT: web-3.58 · #130 — Tăng FPS của máy (30 thường · 60 tối đa) trong play.html.
   · Công cụ có nút "Tăng FPS" (nhóm Màn hình, trạng thái "30 FPS") + hàng "Khung hình / giây của máy (FPS)" [30 FPS] [60 FPS] ở Chất lượng
   · bấm 60 → hỏi 1 bước (confirm) → cloudphone_set_fps {p_id, p_fps: 60} → máy cần khởi động lại → TỰ khởi động lại (fixReboot), đóng ngăn kéo
   · không cần khởi động lại → nối lại ngay (retryNow) · lỗi FPS_WAIT → báo dễ hiểu, không khởi động lại · bấm Huỷ → không gọi gì
   · máy đang 45 → có đủ 30 · 45 · 60 · máy được chia sẻ (không phải chủ) / máy thật / máy PC → không có hàng này, không có nút
   · KHÔNG gọi máy chủ thật (sb giả, mạng ngoài bị chặn). Ảnh: iPhone 390×844 (Sáng) + máy tính 1440×900 (Tối).
   Chạy:  python3 winpc/tests/web/test_play_fps.py [play.html] [thư mục ảnh]"""
import http.server, os, re, sys, tempfile, threading, urllib.parse
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
SHOTS = sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp(prefix="cbfps-shots-")
os.makedirs(SHOTS, exist_ok=True)
PID = "00000000-0000-4000-8000-000000000002"
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:600], flush=True)


ALLOW = ("localhost", "127.0.0.1", "fonts.googleapis.com", "fonts.gstatic.com", "cdn.jsdelivr.net")
BLOCKED = []


def guard(route):
    if (urllib.parse.urlsplit(route.request.url).hostname or "") in ALLOW: return route.continue_()
    BLOCKED.append(route.request.url); return route.abort()


SRC = open(PLAY, encoding="utf-8").read()
print("— mã nguồn")
mi = SRC.index('<div class="sheet" id="menu" hidden>')
menu_src = SRC[mi:mi + 60000]
ck('ngăn kéo có nút data-a="fps" "Tăng FPS" (ph-only) + hàng #mf-line', 'data-a="fps"' in menu_src and ">Tăng FPS</button>" in menu_src and 'id="mf-line"' in menu_src)
ck("bộ biểu tượng có fps", re.search(r'^\s*fps: \["#', SRC, re.M) is not None)
ck('const VER = "web-3.58" trở lên', re.search(r'^const VER = "web-3\.(5[89]|[6-9]\d|\d{3,})";', SRC, re.M) is not None)
ck("gọi đúng RPC cloudphone_set_fps { p_id, p_fps }", 'sb.rpc("cloudphone_set_fps", { p_id: id, p_fps: v })' in SRC)
ck("máy thật ẩn nút + hàng FPS (CSS body.realm)", 'body.realm #menu [data-a="fps"],body.realm #mf-line{display:none!important}' in SRC)

site = tempfile.mkdtemp(prefix="cbsite-")
open(os.path.join(site, "play.html"), "w", encoding="utf-8").write(SRC)


class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=site, **k)
    def log_message(self, *a): pass


hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q); threading.Thread(target=hs.serve_forever, daemon=True).start()
URL = f"http://localhost:{hs.server_address[1]}/play.html?test=1&id={PID}&ids={PID}&ws=ws://127.0.0.1:9/v2/stream&api=http://127.0.0.1:9&name=M%C3%A1y%2002"

# sb giả: cloud_phones trả fps / chủ máy theo window.__row · rpc ghi lại + trả theo window.__rpc · mọi bảng khác trả rỗng
FAKE = """(o) => {
  window.__row = o.row; window.__rpc = o.rpc; window.__calls = []; window.__conf = []; window.__rb = 0; window.__retry = 0;
  const one = (t, c) => ({ maybeSingle: async () => { window.__calls.push(["sel", t, c]); return t === "cloud_phones" ? { data: window.__row, error: null } : { data: null, error: null }; } });
  sb = { from: t => ({ select: c => ({ eq: () => one(t, c) }) }),
         rpc: async (fn, args) => { window.__calls.push(["rpc", fn, args]); return window.__rpc; },
         auth: { getSession: async () => ({ data: { session: { user: { id: "test" } } } }) } };
  window.confirm = m => { window.__conf.push(String(m)); return o.yes !== false; };
  fixReboot = () => { window.__rb++; };
  clearTimeout(P.timer); P.cseq++; connect = async () => { window.__retry++; }; overlay = () => {};   // retryNow (const) → connect()
  P.first = true; P.fps = 30; P.rtt = 18; $("ovl").hidden = true;
  MF.c = {}; MF.busy = false; P.real = false; P.kind = ""; document.body.classList.remove("realm");
}"""
ST = """() => { const b = document.getElementById('m-fps'), x = document.getElementById('mf-line');
  return { btn: !!(b && !b.hidden && b.getClientRects().length), stt: b && b.getAttribute('data-stt'), line: !!(x && !x.hidden && x.getClientRects().length),
           opts: Array.from(document.querySelectorAll('#mf-seg [data-mf]')).map(e => [+e.dataset.mf, e.classList.contains('on')]),
           t: (document.getElementById('mf-t') || {}).textContent, d: (document.getElementById('mf-d') || {}).textContent,
           menu: !document.getElementById('menu').hidden, hl: !!(x && x.classList.contains('hl')),
           calls: window.__calls, conf: window.__conf, rb: window.__rb, retry: window.__retry, cache: MF.c[P.id] || null }; }"""


def setup(page, row, rpc=None, yes=True):
    page.evaluate(FAKE, {"row": row, "rpc": rpc or {"data": {"ok": True, "reboot": True}, "error": None}, "yes": yes})


def open_menu(page):
    page.evaluate("() => { $('menu').hidden = true; }"); page.wait_for_timeout(120)
    page.click('.bar [data-a="menu"]'); page.wait_for_timeout(450)


def toasts(page):
    return page.evaluate("() => Array.from(document.querySelectorAll('.toast, #toast, .tst')).map(e => e.textContent).join(' | ')")


with sync_playwright() as pw:
    br = pw.chromium.launch()

    print("— iPhone 390×844 · Sáng · Tiếng Việt")
    ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True, locale="vi-VN"); ctx.route("**/*", guard)
    ctx.add_init_script("try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_theme', 'light'); localStorage.removeItem('cb_tool_recent'); } catch (e) {}")
    page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    page.goto(URL); page.wait_for_timeout(900)

    # 1) máy 30 FPS của chính khách
    setup(page, {"fps": 30, "user_id": "test", "status": "active"})
    open_menu(page); s = page.evaluate(ST)
    ck("mở Công cụ: nút 'Tăng FPS' hiện, trạng thái '30 FPS'", s["btn"] and s["stt"] == "30 FPS", s)
    ck("hàng 'Khung hình / giây của máy (FPS)' hiện: [30 FPS (đang chọn)] [60 FPS]", s["line"] and s["opts"] == [[30, True], [60, False]] and s["t"] == "Khung hình / giây của máy (FPS)", s)
    ck("lời nhắc: đang 30 FPS (thường) · 60 FPS mượt gấp đôi · miễn phí · khởi động lại 1 lần", "30 FPS (thường)" in s["d"] and "60 FPS" in s["d"] and "khởi động lại 1 lần" in s["d"], s["d"])
    ck("đọc cloud_phones cột fps,user_id,status đúng 1 lần (dòng độ phân giải đọc res riêng)", [c for c in s["calls"] if c[0] == "sel" and "fps" in c[2]] == [["sel", "cloud_phones", "fps,user_id,status"]], s["calls"])
    page.screenshot(path=os.path.join(SHOTS, "130-web-cong-cu-tang-fps-iphone.png"))

    # 2) bấm nút "Tăng FPS" → cuộn tới hàng FPS + nháy nền
    page.evaluate("() => { $('menu').hidden = true; }"); page.wait_for_timeout(150)
    page.evaluate("() => { $('menu').hidden = false; }"); page.wait_for_timeout(300)
    page.click('#m-fps'); page.wait_for_timeout(260); s = page.evaluate(ST)
    ck("bấm 'Tăng FPS': ngăn kéo mở, hàng FPS nháy nền xanh (hl)", s["menu"] and s["line"] and s["hl"], s)
    inview = page.evaluate("() => { const r = $('mf-line').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }")
    page.wait_for_timeout(500)
    inview = inview or page.evaluate("() => { const r = $('mf-line').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }")
    ck("hàng FPS nằm trong màn hình sau khi cuộn", inview)
    page.screenshot(path=os.path.join(SHOTS, "130-web-hang-fps-30-60-iphone.png"))

    # 3) bấm 60 → hỏi → lưu → tự khởi động lại
    page.click('#mf-seg [data-mf="60"]'); page.wait_for_timeout(400); s = page.evaluate(ST)
    rpcs = [c for c in s["calls"] if c[0] == "rpc"]
    ck("bấm 60 FPS: hỏi 1 bước 'Tăng máy lên 60 FPS?' có nói khởi động lại 1 lần + giữ dữ liệu",
       len(s["conf"]) == 1 and s["conf"][0].startswith("Tăng máy lên 60 FPS?") and "khởi động lại 1 lần" in s["conf"][0] and "giữ nguyên dữ liệu" in s["conf"][0], s["conf"])
    ck("gọi cloudphone_set_fps { p_id: máy này, p_fps: 60 } đúng 1 lần", rpcs == [["rpc", "cloudphone_set_fps", {"p_id": PID, "p_fps": 60}]], rpcs)
    ck("máy chủ báo cần khởi động lại → tự khởi động lại (fixReboot) + đóng ngăn kéo", s["rb"] == 1 and not s["menu"] and s["retry"] == 0, s)
    ck("nhớ máy giờ 60 FPS", (s["cache"] or {}).get("fps") == 60, s["cache"])
    t = toasts(page)
    ck("báo 'Đã lưu 60 FPS — đang khởi động lại máy…'", "Đã lưu 60 FPS" in t, t)
    open_menu(page); s = page.evaluate(ST)
    ck("mở lại Công cụ: 60 FPS đang chọn, nút ghi '60 FPS', lời nhắc 'mức tối đa'", s["opts"] == [[30, False], [60, True]] and s["stt"] == "60 FPS" and "tối đa" in s["d"], s)

    # 4) bấm Huỷ ở hộp hỏi → không gọi gì
    setup(page, {"fps": 30, "user_id": "test", "status": "active"}, yes=False)
    open_menu(page); page.click('#mf-seg [data-mf="60"]'); page.wait_for_timeout(300); s = page.evaluate(ST)
    ck("bấm Huỷ: không gọi RPC, không khởi động lại", len(s["conf"]) == 1 and not [c for c in s["calls"] if c[0] == "rpc"] and s["rb"] == 0, s)

    # 5) máy chủ không cần khởi động lại → nối lại ngay
    setup(page, {"fps": 30, "user_id": "test", "status": "active"}, rpc={"data": {"ok": True, "reboot": False}, "error": None})
    open_menu(page); page.click('#mf-seg [data-mf="60"]'); page.wait_for_timeout(300); s = page.evaluate(ST)
    ck("không cần khởi động lại → nối lại ngay (retryNow), không khởi động lại", s["retry"] == 1 and s["rb"] == 0, s)

    # 6) lỗi FPS_WAIT → báo dễ hiểu, không khởi động lại, vẫn 30
    setup(page, {"fps": 30, "user_id": "test", "status": "active"}, rpc={"data": None, "error": {"message": "FPS_WAIT"}})
    open_menu(page); page.click('#mf-seg [data-mf="60"]'); page.wait_for_timeout(300); s = page.evaluate(ST); t = toasts(page)
    ck("lỗi FPS_WAIT: báo 'đợi vài giây', không khởi động lại, máy vẫn 30", "đợi vài giây" in t and s["rb"] == 0 and s["retry"] == 0 and (s["cache"] or {}).get("fps") == 30, (t, s))

    # 7) hạ 60 → 30 cũng hỏi + khởi động lại
    setup(page, {"fps": 60, "user_id": "test", "status": "active"})
    open_menu(page); page.click('#mf-seg [data-mf="30"]'); page.wait_for_timeout(300); s = page.evaluate(ST)
    ck("máy 60 → chọn 30: hỏi 'Đổi máy về 30 FPS?' → lưu + khởi động lại",
       s["conf"] and s["conf"][0].startswith("Đổi máy về 30 FPS?") and [c for c in s["calls"] if c[0] == "rpc"] == [["rpc", "cloudphone_set_fps", {"p_id": PID, "p_fps": 30}]] and s["rb"] == 1, s)

    # 8) máy đang 45 → đủ 30 · 45 · 60 · bấm lại đúng số đang dùng → không làm gì
    setup(page, {"fps": 45, "user_id": "test", "status": "active"})
    open_menu(page); s = page.evaluate(ST)
    ck("máy đang 45 FPS: hàng có 30 · 45 (đang chọn) · 60", s["opts"] == [[30, False], [45, True], [60, False]], s["opts"])
    page.click('#mf-seg [data-mf="45"]'); page.wait_for_timeout(250); s = page.evaluate(ST)
    ck("bấm lại số đang dùng: không hỏi, không gọi RPC", not s["conf"] and not [c for c in s["calls"] if c[0] == "rpc"], s)

    # 9) máy được chia sẻ (không phải chủ) → không có
    setup(page, {"fps": 30, "user_id": "nguoi-khac", "status": "active"})
    open_menu(page); s = page.evaluate(ST)
    ck("máy người khác chia sẻ: không có nút Tăng FPS, không có hàng FPS", not s["btn"] and not s["line"], s)

    # 10) máy thật / máy PC → không có
    setup(page, {"fps": 30, "user_id": "test", "status": "active"})
    page.evaluate("() => { P.real = true; document.body.classList.add('realm'); }")
    open_menu(page); s = page.evaluate(ST)
    ck("máy thật: không có nút Tăng FPS, không có hàng FPS", not s["btn"] and not s["line"] and not [c for c in s["calls"] if c[0] == "sel" and c[1] == "cloud_phones"], s)
    page.evaluate("() => { P.real = false; document.body.classList.remove('realm'); P.kind = 'pc'; document.body.classList.add('pcm'); }")
    open_menu(page); s = page.evaluate(ST)
    ck("máy PC: không có nút Tăng FPS, không có hàng FPS", not s["btn"] and not s["line"], s)
    page.evaluate("() => { P.kind = ''; document.body.classList.remove('pcm'); }")

    ck("không lỗi JavaScript trên trang", not errs, errs)
    ctx.close()

    print("— máy tính 1440×900 · Tối · English")
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, locale="en-US"); ctx.route("**/*", guard)
    ctx.add_init_script("try { localStorage.setItem('br_lang', 'en'); localStorage.setItem('br_theme', 'dark'); } catch (e) {}")
    page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    page.goto(URL); page.wait_for_timeout(900)
    setup(page, {"fps": 30, "user_id": "test", "status": "active"})
    open_menu(page); page.click('#m-fps'); page.wait_for_timeout(700); s = page.evaluate(ST)
    ck("English: 'Phone frame rate (FPS)' + lời nhắc tiếng Anh", s["t"] == "Phone frame rate (FPS)" and "Pick 60 FPS" in s["d"], s)
    lbl = page.evaluate("() => document.getElementById('m-fps').textContent.replace(/\s+/g, ' ').trim()")
    ck("English: nút ghi 'Boost FPS' (không còn chữ Việt)", lbl == "Boost FPS", lbl)
    page.screenshot(path=os.path.join(SHOTS, "130-web-hang-fps-may-tinh-toi.png"))
    ck("không lỗi JavaScript trên trang (máy tính)", not errs, errs)
    ctx.close()
    br.close()

ck("không gọi máy chủ thật nào (mạng ngoài bị chặn hết)", not [u for u in BLOCKED if "supabase" in u or "cloudblue" in u], BLOCKED[:5])
print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt · ảnh: {SHOTS}")
sys.exit(0 if OK[0] == OK[1] else 1)
