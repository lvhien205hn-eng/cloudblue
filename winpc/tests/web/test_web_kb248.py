# -*- coding: utf-8 -*-
"""#248 (web-3.74) — Kiểm thử trình duyệt thật (Playwright + Chrome): bàn phím Termux (TYPE_NULL it=0) và cờ mở tay.
   (a) {ime:1, it:0} sau cú chạm → ô gõ có focus + inputmode="text", không ghép (autocapitalize/autocomplete/autocorrect=off, spellcheck=false).
   (b) khách bấm ⌨ rồi máy gửi {ime:0} → bàn phím (ô gõ) vẫn giữ focus; bấm ⌨ lần nữa hoặc tự blur → cụp đúng.
   (c) không mở tay, máy gửi {ime:0} → cụp như cũ (inputmode="none", tắt nút ⌨).
   (d) không lỗi JS.
Chạy: python winpc/tests/web/test_web_kb248.py [play.html]"""
import http.server
import json
import os
import sys
import tempfile
import threading
from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")

site = tempfile.mkdtemp(prefix="kb248-")
open(os.path.join(site, "play.html"), "w", encoding="utf-8").write(open(PLAY, encoding="utf-8").read())


class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=site, **k)

    def log_message(self, *a):
        pass


hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q)
threading.Thread(target=hs.serve_forever, daemon=True).start()
URL = f"http://localhost:{hs.server_address[1]}/play.html?test=1&id=00000000-0000-4000-8000-000000000001&ws=ws://127.0.0.1:9/v2/stream"
AND = "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36"

OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", json.dumps(extra, ensure_ascii=False, default=str)[:700], flush=True)


def find_chrome():
    env_c = os.environ.get("CHROME", "").strip()
    if env_c and os.path.exists(env_c):
        return env_c
    for p in (
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ):
        if os.path.exists(p):
            return p
    return None


HOOK = """() => {
  window.__sent = [];
  P.kind = "phone";
  P.real = false;
  document.body.dataset.view = "v-play";
  document.getElementById("menu").hidden = true;
  document.getElementById("dlg").hidden = true;
  send = (t, b) => { window.__sent.push([t, Array.from(b || [])]); return true; };
  window.__vk = { show: 0, hide: 0 };
  if (navigator.virtualKeyboard) {
    navigator.virtualKeyboard.show = () => { window.__vk.show++; };
    navigator.virtualKeyboard.hide = () => { window.__vk.hide++; };
  }
  window.__msg = (t, o) => {
    const b = new TextEncoder().encode(JSON.stringify(o));
    const u = new Uint8Array(b.length + 1);
    u[0] = t;
    u.set(b, 1);
    onMsg(u.buffer);
  };
  try {
    localStorage.removeItem("cb_kbauto");
    localStorage.removeItem("cb_kbarm_bad");
    localStorage.setItem("cb_fs", "0");
  } catch (e) {}
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
}"""

ST = """() => {
  const k = document.getElementById("kb");
  return {
    act: document.activeElement && document.activeElement.id,
    im: k.getAttribute("inputmode"),
    cap: k.getAttribute("autocapitalize"),
    comp: k.getAttribute("autocomplete"),
    corr: k.getAttribute("autocorrect"),
    spellAttr: k.getAttribute("spellcheck"),
    spellProp: k.spellcheck,
    btn: document.getElementById("kb-btn").classList.contains("on"),
    imeOn: IME.on,
    auto: IME.auto,
    manual: IME.manual,
    vk: window.__vk,
  };
}"""

WEL = 0x81
SIME = 0x8C


def tap_canvas(pg, fx=0.5, fy=0.4, wait=120):
    r = pg.evaluate("() => { const r = cv.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    pg.touchscreen.tap(r[0] + r[2] * fx, r[1] + r[3] * fy)
    pg.wait_for_timeout(wait)


def send_ime(pg, on, it=0, sq="", wait=120):
    pg.evaluate("([t, o]) => window.__msg(t, o)", [SIME, {"ime": 1 if on else 0, "it": it, "n": 1, "sq": sq}])
    pg.wait_for_timeout(wait)


with sync_playwright() as pw:
    exe = find_chrome()
    br = pw.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else pw.chromium.launch(args=["--no-sandbox"])
    ctx = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=False, user_agent=AND, locale="vi-VN")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.goto(URL)
    pg.wait_for_timeout(1500)
    pg.add_style_tag(content="#ovl{display:none!important}")
    pg.evaluate(HOOK)
    pg.evaluate("([t, o]) => window.__msg(t, o)", [WEL, {"w": 720, "h": 1280, "name": "Termux test", "android": "15", "ime": 1}])
    pg.evaluate("() => { document.body.dataset.view = 'v-play'; }")
    pg.wait_for_timeout(150)

    # (a) {ime:1, it:0} sau cú chạm -> ô gõ có focus + inputmode text, không ghép
    tap_canvas(pg, 0.5, 0.4)
    send_ime(pg, True, it=0, sq="tx1")
    s_a = pg.evaluate(ST)
    ck("(a) {ime:1, it:0} sau cú chạm → ô gõ giữ focus + inputmode=text + tắt ghép/gợi ý",
       s_a["act"] == "kb" and s_a["im"] == "text" and s_a["btn"] and s_a["imeOn"]
       and s_a["cap"] == "off" and s_a["comp"] == "off" and s_a["corr"] == "off"
       and s_a["spellAttr"] == "false" and s_a["spellProp"] is False,
       s_a)

    # (c) Không mở tay, máy gửi {ime:0} -> cụp như cũ
    send_ime(pg, False, it=0, sq="tx1")
    s_c = pg.evaluate(ST)
    ck("(c) không mở tay, máy gửi {ime:0} → bàn phím cụp như cũ (inputmode=none, nút ⌨ tắt)",
       s_c["im"] == "none" and not s_c["btn"] and not s_c["imeOn"] and not s_c["manual"],
       s_c)

    # (b) Khách bấm ⌨ rồi máy gửi {ime:0} -> ô gõ vẫn giữ focus (kể cả sau chuỗi ime:1 -> ime:0)
    pg.evaluate("() => document.getElementById('kb-btn').click()")
    pg.wait_for_timeout(120)
    s_b0 = pg.evaluate(ST)
    ck("(b1) khách bấm ⌨ → mở tay (manual=true, ô gõ có focus, inputmode=text)",
       s_b0["act"] == "kb" and s_b0["im"] == "text" and s_b0["btn"] and s_b0["manual"],
       s_b0)

    send_ime(pg, True, it=0, sq="tx2")
    send_ime(pg, False, it=0, sq="tx2")
    s_b1 = pg.evaluate(ST)
    ck("(b2) đang mở tay mà máy gửi {ime:1} rồi {ime:0} → bàn phím VẪN giữ focus (không tự cụp)",
       s_b1["act"] == "kb" and s_b1["im"] == "text" and s_b1["btn"] and s_b1["manual"] and not s_b1["imeOn"],
       s_b1)

    send_ime(pg, False, it=0, sq="tx2")
    s_b2 = pg.evaluate(ST)
    ck("(b3) máy gửi tiếp {ime:0} → bàn phím vẫn giữ focus",
       s_b2["act"] == "kb" and s_b2["im"] == "text" and s_b2["btn"] and s_b2["manual"],
       s_b2)

    # Khách bấm ⌨ lần nữa → cụp + tắt cờ mở tay
    pg.evaluate("() => document.getElementById('kb-btn').click()")
    pg.wait_for_timeout(120)
    s_b3 = pg.evaluate(ST)
    ck("(b4) khách bấm ⌨ lần nữa → cụp bàn phím và xoá cờ mở tay",
       s_b3["act"] != "kb" and not s_b3["btn"] and not s_b3["manual"],
       s_b3)

    # Khách mở tay rồi tự blur → xoá cờ mở tay
    pg.evaluate("() => document.getElementById('kb-btn').click()")
    pg.wait_for_timeout(120)
    pg.evaluate("() => document.getElementById('kb').blur()")
    pg.wait_for_timeout(120)
    s_b4 = pg.evaluate(ST)
    ck("(b5) khách tự blur ô gõ → cụp và xoá cờ mở tay",
       s_b4["act"] != "kb" and not s_b4["btn"] and not s_b4["manual"],
       s_b4)

    # (d) Không lỗi JS
    js_errs = [e for e in errs if "WebSocket" not in e]
    ck("(d) không lỗi JavaScript", not js_errs, js_errs)

    ctx.close()
    br.close()

print(f"\nTổng kết web #248: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
