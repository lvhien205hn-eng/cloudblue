# -*- coding: utf-8 -*-
"""THỬ bằng TRÌNH DUYỆT THẬT — 12/12c · #112 / #113 (web-3.49): khách chạm vào ô nhập chữ trong máy → bàn phím TỰ HIỆN, gõ thẳng vào ô.
   Máy chủ (bluestream 12/12c) báo WELCOME.ime → web xin {"cmd":"imewatch"}; mỗi cú chạm web giữ sẵn ô gõ (inputmode=none, chưa hiện gì);
   máy báo S_IME 0x8C {ime, it, n, sq} → đổi inputmode theo ô của máy → bàn phím lên; máy báo tắt → bàn phím cụp.
   · iPhone (nhân WebKit): thanh gõ nhìn thấy, 0,9 s không thấy bàn phím → nháy "⌨ Chạm vào đây để gõ" (bỏ hộp "Gõ chữ vào máy" + OK của 3.48)
   · Android (nhân Chromium): ô ẩn 2 px + navigator.virtualKeyboard.show() · vuốt / Back cụp bàn phím = khách tự cụp
   · khách tự cụp → chạm chỗ khác KHÔNG bật lại; chạm lại hàng ô chữ / máy xin hiện lần mới (sq đổi) → bật lại
   · ⋯ "Chạm ô chữ là hiện bàn phím" tắt / bật · hộp Gõ chữ: chữ không dấu gõ như phím thật (không qua bộ nhớ copy)
   · máy chủ cũ (WELCOME không có ime) → không xin, không giữ ô gõ (như cũ)
   Cần:  python -m playwright install chromium webkit
   Chạy:  python winpc/tests/web/test_play_ime_auto.py [play.html]"""
import http.server, json, os, sys, tempfile, threading
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
site = tempfile.mkdtemp(prefix="ime-")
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
    if c: OK[0] += 1; print("  ✓", n, flush=True)
    else: print("  ✗", n, "→", json.dumps(x, ensure_ascii=False, default=str)[:700], flush=True)


HOOK = """(kind) => {
  window.__sent = []; P.kind = kind; document.body.dataset.view = "v-play";
  document.getElementById("menu").hidden = true; document.getElementById("dlg").hidden = true;
  send = (t, b) => { window.__sent.push([t, Array.from(b || [])]); return true; };
  window.__vk = { show: 0, hide: 0 };
  if (navigator.virtualKeyboard) { navigator.virtualKeyboard.show = () => { window.__vk.show++; }; navigator.virtualKeyboard.hide = () => { window.__vk.hide++; }; }
  window.__msg = (t, o) => { const b = new TextEncoder().encode(JSON.stringify(o)), u = new Uint8Array(b.length + 1); u[0] = t; u.set(b, 1); onMsg(u.buffer); };
  try { localStorage.removeItem("cb_kbauto"); localStorage.removeItem("cb_kbarm_bad"); localStorage.setItem("cb_fs", "0"); } catch (e) {}   // web-3.53: tắt tự toàn màn hình (bài này đổi cỡ cửa sổ)
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
}"""
SENT = """() => window.__sent.map(([t, b]) => { const d = new TextDecoder();
  if (t === T.CMD) return ["cmd", JSON.parse(d.decode(new Uint8Array(b)))];
  if (t === T.TEXT) return ["text", d.decode(new Uint8Array(b))];
  if (t === T.KEY) return ["key", b[0], (b[1] << 24 | b[2] << 16 | b[3] << 8 | b[4]) >>> 0];
  if (t === T.CLIP) return ["clip", d.decode(new Uint8Array(b.slice(1)))];
  if (t === T.TOUCH) return ["touch", b[0]];
  return [t]; })"""
ST = """() => { const k = document.getElementById("kb"), h = document.getElementById("kbh"), bc = document.body.classList;
  return { act: document.activeElement && document.activeElement.id, im: k.getAttribute("inputmode"), kbv: bc.contains("kbv"), arm: bc.contains("kbarm"),
    btn: document.getElementById("kb-btn").classList.contains("on"), hint: !h.hidden, hintTxt: h.textContent, imeOn: IME.on, auto: IME.auto, dis: IME.dis,
    disN: IME.disN, disAt: IME.disAt, disHint: IME.disHint, toast: (document.getElementById("toast-t") || {}).textContent || "",
    vkp: k.virtualKeyboardPolicy || null, row: !document.getElementById("m-kbauto-row").hidden, vk: window.__vk, dlg: !document.getElementById("dlg").hidden,
    w: Math.round(k.getBoundingClientRect().width), op: getComputedStyle(k).opacity, bad: localStorage.getItem("cb_kbarm_bad") }; }"""
WEL = 0x81
SIME = 0x8C


def cvpt(pg, fx, fy):
    r = pg.evaluate("() => { const r = cv.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    return r[0] + r[2] * fx, r[1] + r[3] * fy


def tap(pg, fx=0.5, fy=0.5, wait=120):
    x, y = cvpt(pg, fx, fy); pg.touchscreen.tap(x, y); pg.wait_for_timeout(wait)


def sent(pg, kind=None):
    s = pg.evaluate(SENT)
    return [x for x in s if kind is None or x[0] == kind]


def ime(pg, on, it=1, sq="", wait=120):
    pg.evaluate("([t, o]) => window.__msg(t, o)", [SIME, {"ime": 1 if on else 0, "it": it, "n": 1, "sq": sq}]); pg.wait_for_timeout(wait)


def start(br, ua, kind="phone", welcome=None):
    ctx = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=False, user_agent=ua, locale="vi-VN")
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.goto(URL); pg.wait_for_timeout(1500); pg.add_style_tag(content="#ovl{display:none!important}"); pg.evaluate(HOOK, kind)   # đã có hình: lớp phủ chờ ẩn
    if welcome is not None:
        pg.evaluate("([t, o]) => window.__msg(t, o)", [WEL, welcome]); pg.evaluate("() => { document.body.dataset.view = 'v-play'; }")
        pg.wait_for_timeout(150)
    return ctx, pg, errs


with sync_playwright() as pw:
    def rot_case(pg, errs, who, android):
        rot = lambda: pg.evaluate("() => document.body.classList.contains('rot')")
        pg.evaluate("() => { PHONE = true; LAND = true; P.vw = 1280; P.vh = 720; fitApp(); }"); pg.wait_for_timeout(200)
        ck(f"#114 {who}: máy ngang + điện thoại dọc + Tự hiện màn ngang → đang xoay", rot())
        for i in range(3): tap(pg, 0.3 + 0.2 * i, 0.5)
        s = pg.evaluate(ST)
        ck(f"#114 {who}: chạm điều khiển game 3 lần → ô gõ giữ sẵn (inputmode=none) mà màn VẪN xoay ngang", s["act"] == "kb" and s["im"] == "none" and rot(), s)
        if android:
            tap(pg, 0.5, 0.4); ime(pg, True, 0x1, "g1"); pg.set_viewport_size({"width": 390, "height": 480}); pg.wait_for_timeout(300); s = pg.evaluate(ST)
            ck(f"#114 {who}: máy báo ô chữ (chat game) → bàn phím lên → tạm thôi xoay để gõ", s["im"] == "text" and not rot(), s)
            pg.set_viewport_size({"width": 390, "height": 844}); pg.wait_for_timeout(350); s = pg.evaluate(ST)
            ck(f"#114 {who}: khách cụp bàn phím (Back) → tự xoay ngang lại", s["im"] == "none" and rot(), s)
            tap(pg, 0.5, 0.6); ime(pg, True, 0x1, "g2"); pg.wait_for_timeout(100); ime(pg, False, 0, "g2"); pg.wait_for_timeout(150); s = pg.evaluate(ST)
            ck(f"#114 {who}: máy báo hết ô chữ → bàn phím cụp, màn vẫn / lại xoay ngang", s["im"] == "none" and rot(), s)
        else:
            ime(pg, True, 0x1, "g1"); s = pg.evaluate(ST)
            ck(f"#114 {who}: máy báo ô chữ → thôi xoay để gõ (thanh gõ đúng chiều)", s["im"] == "text" and not rot(), s)
            ime(pg, False, 0, "g1"); pg.wait_for_timeout(150)
            ck(f"#114 {who}: máy báo hết ô chữ → tự xoay ngang lại", rot(), pg.evaluate(ST))
        for i in range(2): tap(pg, 0.4 + 0.2 * i, 0.7)
        ck(f"#114 {who}: chạm tiếp → vẫn ngang", rot(), pg.evaluate(ST))
        pg.evaluate("() => { LAND = false; P.vw = 720; P.vh = 1280; fitApp(); }"); pg.wait_for_timeout(150)
        ck(f"#114 {who}: không lỗi JavaScript", not [e for e in errs if "WebSocket" not in e], errs)

    # ======================= iPhone (WebKit) =======================
    br = pw.webkit.launch()
    print("iPhone · máy chủ cũ (không báo ime)")
    ctx, pg, errs = start(br, IOS, welcome={"w": 720, "h": 1280, "name": "Máy thử", "android": "12"})
    ck("máy chủ cũ: không xin imewatch, không hiện công tắc trong ⋯", not [c for c in sent(pg, "cmd") if c[1].get("cmd") == "imewatch"] and not pg.evaluate(ST)["row"], sent(pg))
    tap(pg); s = pg.evaluate(ST)
    ck("máy chủ cũ: chạm màn máy KHÔNG giữ ô gõ (như 3.48)", s["act"] != "kb" and not s["arm"], s)
    ctx.close()

    print("iPhone · máy chủ 12/12c")
    ctx, pg, errs = start(br, IOS, welcome={"w": 720, "h": 1280, "name": "Máy thử", "android": "15", "ime": 1})
    ck("WELCOME.ime → xin {cmd: imewatch, on: 1}", ["cmd", {"cmd": "imewatch", "on": 1}] in sent(pg, "cmd"), sent(pg))
    ck("⋯ hiện công tắc 'Chạm ô chữ là hiện bàn phím' (mặc định bật)", pg.evaluate(ST)["row"] and pg.evaluate("() => document.getElementById('m-kbauto').checked"))
    pg.evaluate("() => { window.__sent = []; }")
    tap(pg, 0.5, 0.30); s = pg.evaluate(ST)
    ck("chạm màn máy → vẫn gửi cú chạm xuống máy (nhấn + nhả)", [x[1] for x in sent(pg, "touch")] == [0, 1], sent(pg))
    ck("chạm màn máy → ô gõ giữ sẵn tiêu điểm, inputmode=none (bàn phím CHƯA lên), ô vô hình", s["act"] == "kb" and s["im"] == "none" and s["arm"] and not s["kbv"] and s["op"] == "0", s)
    ime(pg, True, 0x1, "s1"); s = pg.evaluate(ST)
    ck("máy báo ô chữ (ime 1, it 0x1) → inputmode=text, thanh gõ hiện, nút ⌨ sáng, chưa nhắc", s["act"] == "kb" and s["im"] == "text" and s["kbv"] and s["btn"] and s["imeOn"] and s["auto"] and not s["hint"], s)
    pg.evaluate("() => { window.__sent = []; }")
    pg.keyboard.type("abc", delay=20); pg.wait_for_timeout(150)
    ck("gõ → chữ đi thẳng xuống máy (TEXT a, b, c)", "".join(x[1] for x in sent(pg, "text")) == "abc", sent(pg))
    ime(pg, True, 0x2, "s1"); ck("ô số (it 0x2) → inputmode=numeric", pg.evaluate(ST)["im"] == "numeric")
    ime(pg, True, 0x3, "s1"); ck("ô điện thoại (it 0x3) → inputmode=tel", pg.evaluate(ST)["im"] == "tel")
    ime(pg, True, 0x21, "s1"); ck("ô email (it 0x21) → inputmode=email", pg.evaluate(ST)["im"] == "email")
    ime(pg, True, 0x81, "s1"); ck("ô mật khẩu (it 0x81) → inputmode=text", pg.evaluate(ST)["im"] == "text")
    tap(pg, 0.5, 0.8); ime(pg, False, 0, "s1"); s = pg.evaluate(ST)
    ck("chạm ra ngoài, máy báo tắt → bàn phím cụp (inputmode=none), thanh ẩn, ô gõ vẫn chờ sẵn", s["im"] == "none" and not s["kbv"] and not s["btn"] and s["act"] == "kb" and not s["imeOn"], s)
    tap(pg, 0.5, 0.30); ime(pg, True, 0x1, "s2"); s = pg.evaluate(ST)
    ck("chạm lại ô chữ → bàn phím lên lại", s["im"] == "text" and s["kbv"] and s["imeOn"], s)
    pg.evaluate("() => { IME.hwAt = 0; }")                      # bước gõ 'abc' ở trên bằng phím máy tính = như iPad gắn bàn phím rời → bỏ mốc đó
    pg.wait_for_timeout(1100); s = pg.evaluate(ST)
    ck("0,9 s khung nhìn không thấp đi (iPhone chặn bật bằng mã) → nháy '⌨ Chạm vào đây để gõ', ô gõ bỏ tiêu điểm chờ cú chạm thật",
       s["hint"] and "Chạm vào đây để gõ" in s["hintTxt"] and s["kbv"] and s["act"] != "kb" and s["im"] == "text" and not s["dlg"], s)
    pg.tap("#kb"); pg.wait_for_timeout(150); s = pg.evaluate(ST)
    ck("khách chạm vào thanh → ô gõ nhận tiêu điểm (bàn phím iOS lên), thôi nhắc, nút sáng", s["act"] == "kb" and not s["hint"] and s["kbv"] and s["btn"], s)
    pg.evaluate("() => document.getElementById('kb').blur()"); pg.wait_for_timeout(120); s = pg.evaluate(ST)
    ck("khách bấm Xong (bỏ tiêu điểm) lúc máy vẫn chọn ô → nhớ 'khách tự cụp' (dis)", s["dis"] is not None and not s["kbv"], s)
    tap(pg, 0.5, 0.75); ime(pg, True, 0x1, "s2"); s = pg.evaluate(ST)
    ck("khách tự cụp rồi chạm CHỖ KHÁC (ô cũ vẫn chọn, máy không xin lại) → KHÔNG bật lại", s["im"] == "none" and not s["kbv"] and not s["hint"], s)
    tap(pg, 0.5, 0.31); ime(pg, True, 0x1, "s2"); s = pg.evaluate(ST)
    ck("chạm lại đúng hàng ô chữ → bật lại", s["im"] == "text" and s["kbv"] and s["dis"] is None, s)
    pg.evaluate("() => { IME.disN = 0; IME.disAt = 0; IME.disHint = false; }")
    pg.evaluate("() => document.getElementById('kb').blur()"); pg.wait_for_timeout(100)
    tap(pg, 0.5, 0.75); ime(pg, True, 0x1, "s3"); s = pg.evaluate(ST)
    ck("khách tự cụp, chạm chỗ khác nhưng máy XIN HIỆN bàn phím lần mới (sq đổi) → bật lại", s["im"] == "text" and s["kbv"], s)
    # #51 (web-3.86): khách tự cụp 2 lần trong 60 s → thôi tự bật 3 phút kể cả khi sq đổi hay chạm đúng hàng ô chữ
    pg.evaluate("() => { document.getElementById('toast-t').textContent = ''; }")
    pg.evaluate("() => document.getElementById('kb').blur()"); pg.wait_for_timeout(100); s = pg.evaluate(ST)
    ck("#51 iPhone: cụp bàn phím lần 2 trong 60 s → disN == 2", s["dis"] is not None and s["disN"] == 2 and s["disAt"] > 0, s)
    tap(pg, 0.5, 0.31); ime(pg, True, 0x1, "s3b"); s = pg.evaluate(ST)
    ck("#51 iPhone: cụp 2 lần → chạm lại đúng hàng ô chữ & đổi sq vẫn KHÔNG bật lại, hiện toast nhắc 1 lần",
       s["im"] == "none" and not s["kbv"] and s["disHint"] is True and "cụp 2 lần" in s["toast"], s)
    pg.evaluate("() => { document.getElementById('toast-t').textContent = ''; }")
    tap(pg, 0.5, 0.31); ime(pg, True, 0x1, "s3c"); s = pg.evaluate(ST)
    ck("#51 iPhone: chạm tiếp vẫn KHÔNG bật lại và KHÔNG hiện toast lần 2",
       s["im"] == "none" and not s["kbv"] and s["disHint"] is True and s["toast"] == "", s)
    pg.evaluate("() => kbShow()"); pg.wait_for_timeout(80); s = pg.evaluate(ST)
    ck("#51 iPhone: bấm ⌨ thủ công (kbShow) vẫn mở được, KHÔNG xoá disN",
       s["act"] == "kb" and s["im"] != "none" and s["btn"] and s["dis"] is None and s["disN"] == 2, s)
    pg.evaluate("([t, o]) => window.__msg(t, o)", [WEL, {"w": 720, "h": 1280, "name": "Máy khác", "android": "15", "ime": 1}]); pg.wait_for_timeout(120); s = pg.evaluate(ST)
    ck("#51 iPhone: đổi máy (WELCOME mới) đặt lại disN / disAt / disHint",
       s["disN"] == 0 and s["disAt"] == 0 and s["disHint"] is False, s)
    pg.evaluate("() => { kbHide(); document.getElementById('kb').setAttribute('inputmode', 'none'); }")
    ime(pg, False, 0, "s3"); pg.evaluate("() => { IME.tapAt = Date.now() - 4000; }"); ime(pg, True, 0x1, "s4"); s = pg.evaluate(ST)
    ck("máy báo ô chữ mà khách không chạm gì trong 3 s → KHÔNG tự bật", s["im"] == "none" and not s["kbv"], s)
    # công tắc ⋯
    pg.evaluate("() => { window.__sent = []; const c = document.getElementById('m-kbauto'); c.checked = false; c.dispatchEvent(new Event('change')); }"); pg.wait_for_timeout(100)
    ck("⋯ tắt công tắc → lưu cb_kbauto=0 + xin imewatch on 0", pg.evaluate("() => localStorage.getItem('cb_kbauto')") == "0" and ["cmd", {"cmd": "imewatch", "on": 0}] in sent(pg, "cmd"), sent(pg))
    pg.evaluate("() => { const k = document.getElementById('kb'); if (document.activeElement === k) k.blur(); }")
    tap(pg, 0.5, 0.3); ime(pg, True, 0x1, "s5"); s = pg.evaluate(ST)
    ck("công tắc tắt → chạm không giữ ô gõ, máy báo ô chữ cũng không bật", s["act"] != "kb" and not s["kbv"] and s["im"] != "text", s)
    pg.evaluate("() => { window.__sent = []; const c = document.getElementById('m-kbauto'); c.checked = true; c.dispatchEvent(new Event('change')); }"); pg.wait_for_timeout(100)
    ck("⋯ bật lại → xin imewatch on 1", ["cmd", {"cmd": "imewatch", "on": 1}] in sent(pg, "cmd"), sent(pg))
    # máy iPhone hiện thanh ˄˅ Xong cả khi inputmode=none → thôi giữ ô 7 ngày
    pg.evaluate("() => { const k = document.getElementById('kb'); if (document.activeElement === k) k.blur(); IME.on = false; }"); pg.wait_for_timeout(100)
    tap(pg, 0.5, 0.5, wait=40); pg.set_viewport_size({"width": 390, "height": 800}); pg.wait_for_timeout(600); s = pg.evaluate(ST)
    ck("giữ ô chờ mà khung nhìn thấp đi (thanh ˄˅ Xong của iPhone) → nhớ cb_kbarm_bad, bỏ tiêu điểm", s["bad"] and s["bad"].isdigit() and s["act"] != "kb", s)
    pg.set_viewport_size({"width": 390, "height": 844}); pg.wait_for_timeout(150)
    tap(pg, 0.5, 0.3); s = pg.evaluate(ST)
    ck("… các cú chạm sau KHÔNG giữ ô chờ nữa", s["act"] != "kb", s)
    ime(pg, True, 0x1, "s6"); s = pg.evaluate(ST)
    ck("… máy báo ô chữ → hiện ngay thanh '⌨ Chạm vào đây để gõ' (1 chạm là gõ)", s["hint"] and s["kbv"] and s["im"] == "text", s)
    pg.evaluate("() => { localStorage.removeItem('cb_kbarm_bad'); }")
    # hộp Gõ chữ: chữ không dấu đi như phím thật
    pg.evaluate("() => { const k = document.getElementById('kb'); if (document.activeElement === k) k.blur(); kbHint(false); window.__sent = []; openDlg('type'); document.getElementById('d-ta').value = 'hello' + String.fromCharCode(10) + 'world'; window.__ws0 = P.ws; P.ws = { readyState: 1, send() {}, close() {} }; }")
    pg.evaluate("() => document.getElementById('d-ok').click()"); pg.wait_for_timeout(150)
    ss = sent(pg)
    ck("hộp Gõ chữ: 'hello↵world' → TEXT hello · phím Enter · TEXT world, không qua bộ nhớ copy",
       [x for x in ss if x[0] in ("text", "clip")] == [["text", "hello"], ["text", "world"]] and ["key", 0, 66] in ss and not pg.evaluate(ST)["dlg"], ss)
    pg.evaluate("() => { window.__sent = []; openDlg('type'); document.getElementById('d-ta').value = 'xin chào'; }")
    pg.evaluate("() => document.getElementById('d-ok').click()"); pg.wait_for_timeout(150)
    ck("hộp Gõ chữ: chữ có dấu → vẫn dán qua bộ nhớ copy (giữ dấu)", [x for x in sent(pg) if x[0] in ("text", "clip")] == [["clip", "xin chào"]], sent(pg))
    pg.evaluate("() => { P.ws = window.__ws0; }")
    ck("iPhone: không lỗi JavaScript (trừ cổng WebSocket giả)", not [e for e in errs if "WebSocket" not in e], errs)
    ctx.close()

    print("iPhone · máy game ngang + Tự hiện màn ngang (#114)")
    ctx, pg, errs = start(br, IOS, welcome={"w": 1280, "h": 720, "name": "Máy game", "android": "12", "ime": 1})
    rot_case(pg, errs, "iPhone", False); ctx.close()

    br.close()

    # ======================= Android (Chromium) =======================
    br = pw.chromium.launch()
    print("Android · máy chủ 12/12c")
    ctx, pg, errs = start(br, AND, welcome={"w": 720, "h": 1280, "name": "Máy thử", "android": "15", "ime": 1})
    ck("Android: WELCOME.ime → xin imewatch", ["cmd", {"cmd": "imewatch", "on": 1}] in sent(pg, "cmd"), sent(pg))
    tap(pg, 0.5, 0.3); s = pg.evaluate(ST)
    ck("Android: chạm → ô ẩn 2 px giữ tiêu điểm, inputmode=none, virtualKeyboardPolicy=manual, không thanh",
       s["act"] == "kb" and s["im"] == "none" and s["vkp"] == "manual" and not s["arm"] and not s["kbv"] and s["w"] <= 2, s)
    ime(pg, True, 0x1, "a1"); s = pg.evaluate(ST)
    ck("Android: máy báo ô chữ → inputmode=text + virtualKeyboard.show(), ô vẫn ẩn, nút sáng", s["im"] == "text" and s["vk"]["show"] == 1 and not s["kbv"] and s["btn"], s)
    pg.set_viewport_size({"width": 390, "height": 480}); pg.wait_for_timeout(250)
    pg.set_viewport_size({"width": 390, "height": 844}); pg.wait_for_timeout(250); s = pg.evaluate(ST)
    ck("Android: bàn phím lên rồi cụp (vuốt / Back) mà ô vẫn tiêu điểm → coi là khách tự cụp: inputmode=none, nút tắt, dis",
       s["im"] == "none" and not s["btn"] and s["dis"] is not None and s["act"] == "kb", s)
    tap(pg, 0.5, 0.8); ime(pg, True, 0x1, "a1"); s = pg.evaluate(ST)
    ck("Android: chạm chỗ khác → không bật lại", s["im"] == "none" and s["vk"]["show"] == 1, s)
    tap(pg, 0.5, 0.29); ime(pg, True, 0x1, "a1"); s = pg.evaluate(ST)
    ck("Android: chạm lại hàng ô chữ → bật lại (show lần 2)", s["im"] == "text" and s["vk"]["show"] == 2, s)
    tap(pg, 0.5, 0.8); ime(pg, False, 0, "a1"); s = pg.evaluate(ST)
    ck("Android: máy báo tắt → inputmode=none + virtualKeyboard.hide()", s["im"] == "none" and s["vk"]["hide"] >= 1 and not s["btn"], s)
    pg.evaluate("() => document.getElementById('kb').blur()"); pg.evaluate("() => { IME.tapAt = Date.now(); }"); ime(pg, True, 0x1, "a2"); s = pg.evaluate(ST)
    ck("Android: chưa giữ được ô gõ → hiện thanh '⌨ Chạm vào đây để gõ' (virtualKeyboardPolicy=auto)", s["hint"] and s["kbv"] and s["vkp"] == "auto", s)
    pg.tap("#kb"); pg.wait_for_timeout(150); s = pg.evaluate(ST)
    ck("Android: chạm thanh → ô gõ nhận tiêu điểm, thôi nhắc", s["act"] == "kb" and not s["hint"], s)
    pg.evaluate("() => { window.__sent = []; }"); pg.keyboard.type("ok", delay=20); pg.wait_for_timeout(120)
    ck("Android: gõ → TEXT xuống máy", "".join(x[1] for x in sent(pg, "text")) == "ok", sent(pg))
    # #51 Android: cụp bàn phím 2 lần qua visualViewport (vuốt / Back) trong 60 s → tạm thôi tự bật 3 phút
    pg.evaluate("() => { kbHide(); IME.on = false; IME.dis = null; IME.disN = 0; IME.disAt = 0; IME.disHint = false; document.getElementById('toast-t').textContent = ''; }")
    tap(pg, 0.5, 0.30); ime(pg, True, 0x1, "a51a")
    pg.set_viewport_size({"width": 390, "height": 480}); pg.wait_for_timeout(220)
    pg.set_viewport_size({"width": 390, "height": 844}); pg.wait_for_timeout(220)
    tap(pg, 0.5, 0.30); ime(pg, True, 0x1, "a51b")
    pg.set_viewport_size({"width": 390, "height": 480}); pg.wait_for_timeout(220)
    pg.set_viewport_size({"width": 390, "height": 844}); pg.wait_for_timeout(220); s = pg.evaluate(ST)
    ck("#51 Android: cụp lần 2 (vuốt / Back) → disN == 2", s["dis"] is not None and s["disN"] == 2 and s["disAt"] > 0, s)
    vk_n = s["vk"]["show"]
    tap(pg, 0.5, 0.30); ime(pg, True, 0x1, "a51c"); s = pg.evaluate(ST)
    ck("#51 Android: cụp 2 lần → chạm đúng hàng ô chữ & đổi sq vẫn KHÔNG bật lại, hiện toast nhắc 1 lần",
       s["im"] == "none" and s["vk"]["show"] == vk_n and s["disHint"] is True and "cụp 2 lần" in s["toast"], s)
    pg.evaluate("() => kbShow()"); pg.wait_for_timeout(80); s = pg.evaluate(ST)
    ck("#51 Android: bấm ⌨ thủ công vẫn mở được, KHÔNG xoá disN",
       s["act"] == "kb" and s["im"] != "none" and s["btn"] and s["disN"] == 2, s)
    pg.evaluate("([t, o]) => window.__msg(t, o)", [WEL, {"w": 720, "h": 1280, "name": "Máy Android khác", "android": "15", "ime": 1}]); pg.wait_for_timeout(120); s = pg.evaluate(ST)
    ck("#51 Android: đổi máy đặt lại disN / disAt / disHint",
       s["disN"] == 0 and s["disAt"] == 0 and s["disHint"] is False, s)
    ck("Android: không lỗi JavaScript", not [e for e in errs if "WebSocket" not in e], errs)
    ctx.close()

    print("Android · máy game ngang + Tự hiện màn ngang (#114)")
    ctx, pg, errs = start(br, AND, welcome={"w": 1280, "h": 720, "name": "Máy game", "android": "12", "ime": 1})
    rot_case(pg, errs, "Android", True); ctx.close()

    print("Máy PC / VPS (S_STATS ime / pw) — web-3.80 · #8: mặc định KHÔNG tự bật bàn phím")
    ctx, pg, errs = start(br, AND, kind="pc", welcome={"w": 1280, "h": 720, "name": "PC thử"})
    STAT = "([t, o]) => { const b = new TextEncoder().encode(JSON.stringify(o)), u = new Uint8Array(b.length + 1); u[0] = t; u.set(b, 1); onMsg(u.buffer); }"

    def pcstat(o, wait=80):
        pg.evaluate(STAT, [0x87, o]); pg.wait_for_timeout(wait)

    def shown(s): return bool(s["hint"] or (s["act"] == "kb" and s["im"] != "none"))   # bàn phím đang mở / đang nhắc chạm thanh gõ
    ck("máy PC: không xin imewatch (app máy PC tự báo trong thông số)", not [c for c in sent(pg, "cmd") if c[1].get("cmd") == "imewatch"], sent(pg))
    pcstat({"ime": 0})
    s = pg.evaluate(ST); sw = pg.evaluate("() => document.getElementById('m-kbauto').checked")
    ck("máy PC: thông số có ime → hiện công tắc trong ⋯, mặc định TẮT", s["row"] and sw is False, (s, sw))
    tap(pg); pcstat({"ime": 1})
    s = pg.evaluate(ST)
    ck("máy PC mặc định: khách chạm + máy báo ô chữ → bàn phím KHÔNG tự bật, không giữ ô gõ", not shown(s) and s["act"] != "kb" and not s["arm"] and not s["kbv"], s)
    tap(pg, 0.3, 0.3); pcstat({"ime": 1}); tap(pg, 0.7, 0.6); pcstat({"ime": 0}); tap(pg); pcstat({"ime": 1, "pw": 1})
    s = pg.evaluate(ST)
    ck("máy PC mặc định: chạm nhiều lần, ô chữ đổi qua lại → vẫn KHÔNG bật", not shown(s) and s["act"] != "kb", s)
    pg.evaluate("() => kbShow()"); pg.wait_for_timeout(80); s = pg.evaluate(ST)
    ck("máy PC: bấm ⌨ → bàn phím hiện (khách tự bấm mới hiện)", s["act"] == "kb" and s["im"] != "none" and s["btn"], s)
    pcstat({"ime": 0}); s = pg.evaluate(ST)
    ck("máy PC: khách tự bấm ⌨, máy báo rời ô chữ → KHÔNG tự cụp", s["act"] == "kb" and s["im"] != "none", s)
    pg.evaluate("() => kbHide()"); pg.wait_for_timeout(60)
    pg.evaluate("() => { const sw = document.getElementById('m-kbauto'); sw.checked = true; sw.dispatchEvent(new Event('change')); }")
    keys = pg.evaluate("() => [localStorage.getItem('cb_kbauto_pc'), localStorage.getItem('cb_kbauto')]")
    ck("máy PC: bật công tắc → ghi khoá RIÊNG cb_kbauto_pc, không đụng cb_kbauto của điện thoại", keys == ["1", None], keys)
    pcstat({"ime": 0}); pg.evaluate("() => { IME.tapAt = Date.now() - 10000; }"); pcstat({"ime": 1, "pw": 1})
    s = pg.evaluate(ST)
    ck("máy PC đã bật: ô chữ tự hiện mà khách không chạm → KHÔNG bật", not shown(s), s)
    tap(pg); pcstat({"ime": 1, "pw": 1}); tap(pg, 0.3, 0.7); pcstat({"ime": 1})
    s = pg.evaluate(ST)
    ck("máy PC đã bật: ô chữ VẪN đang chọn, khách chạm chỗ khác → KHÔNG bật lại (lỗi cũ: cứ chạm là bật)", not shown(s), s)
    pcstat({"ime": 0}); pg.evaluate("() => { IME.tapAt = Date.now() - 2500; }"); pcstat({"ime": 1})
    s = pg.evaluate(ST)
    ck("máy PC đã bật: ô chữ được chọn 2,5 giây sau cú chạm (app tự mở) → KHÔNG bật", not shown(s), s)
    pcstat({"ime": 0}); tap(pg); pcstat({"ime": 1, "pw": 1})
    s = pg.evaluate(ST)
    ck("máy PC đã bật: chạm vào ô chữ (máy báo VỪA chọn ngay sau cú chạm) → bật, inputmode=text", shown(s) and s["im"] == "text", s)
    ck("máy PC: không lỗi JavaScript", not [e for e in errs if "WebSocket" not in e], errs)
    ctx.close(); br.close()
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)
