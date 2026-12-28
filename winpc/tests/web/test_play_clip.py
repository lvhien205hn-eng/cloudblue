# -*- coding: utf-8 -*-
"""THỬ bằng TRÌNH DUYỆT THẬT — 28/12 · #101 (web-3.89): copy / dán dễ 2 chiều.
   · (a) focus → gửi khung CLIP byte0 = 0 đúng chữ UTF-8 có dấu « xin chào Đà Nẵng 123 »
   · (b) focus lần 2 cùng chữ → không gửi lại
   · (c) nhận S_CLIP « abc » từ máy rồi focus với bộ nhớ = « abc » → không gửi
   · (d) tắt công tắc m-clipsync → focus không gửi; bật lại → gửi
   · (e) quyền "prompt" / "denied" → không tự đọc
   · (f) bấm nút Dán (data-a="paste") khi bộ nhớ có chữ → gửi CLIP byte0 = 1, #dlg vẫn ẩn; rỗng → #dlg hiện
   · (g) UA iPhone (IS_IOS): focus không gọi readText; nhận S_CLIP → CS.pend có chữ, chạm màn → writeText đúng chữ & CS.pend = null
   · (h) Ctrl+V vẫn gửi byte0 = 1 (và Ctrl+Shift+V máy PC gửi byte0 = 2)
   · (i) VER = web-3.89
   Chạy:  python winpc/tests/web/test_play_clip.py [play.html]"""
import http.server, json, os, re, sys, tempfile, threading
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SRC = open(PLAY, encoding="utf-8").read()
site = tempfile.mkdtemp(prefix="clip-")
open(os.path.join(site, "play.html"), "w", encoding="utf-8").write(SRC)


class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=site, **k)
    def log_message(self, *a): pass


hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q)
threading.Thread(target=hs.serve_forever, daemon=True).start()
URL = f"http://localhost:{hs.server_address[1]}/play.html?test=1&id=00000000-0000-4000-8000-000000000001&ws=ws://127.0.0.1:9/v2/stream"
IOS = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
DESK = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
WEL = 0x81
SCLIP = 0x84
OK = [0, 0]


def ck(n, c, x=""):
    OK[1] += 1
    if c:
        OK[0] += 1
        print("  ✓", n, flush=True)
    else:
        print("  ✗", n, "→", json.dumps(x, ensure_ascii=False, default=str)[:700], flush=True)


# Bộ giả clipboard / permissions tùy chọn (dùng khi cần đổi quyền prompt/denied hoặc đếm lệnh gọi trên iOS)
MOCK_INIT = """(cfg) => {
  window.__clipMock = { text: cfg.text || "", perm: cfg.perm || "granted", reads: 0, writes: [], failWrite: !!cfg.failWrite };
  const clip = {
    readText: async () => { window.__clipMock.reads++; return window.__clipMock.text; },
    writeText: async (s) => {
      window.__clipMock.writes.push(String(s));
      if (window.__clipMock.failWrite) throw new DOMException("denied", "NotAllowedError");
      window.__clipMock.text = String(s);
    },
  };
  try { Object.defineProperty(navigator, "clipboard", { configurable: true, get: () => clip }); } catch (e) {}
  const origQ = navigator.permissions && navigator.permissions.query ? navigator.permissions.query.bind(navigator.permissions) : null;
  if (navigator.permissions) {
    try {
      navigator.permissions.query = async (desc) => {
        if (desc && desc.name === "clipboard-read") return { state: window.__clipMock.perm };
        return origQ ? origQ(desc) : { state: "granted" };
      };
    } catch (e) {}
  } else {
    try {
      Object.defineProperty(navigator, "permissions", {
        configurable: true,
        get: () => ({ query: async (desc) => ({ state: desc && desc.name === "clipboard-read" ? window.__clipMock.perm : "granted" }) }),
      });
    } catch (e) {}
  }
}"""

HOOK = """(kind) => {
  clearTimeout(P.timer); P.cseq++; connect = async () => {};
  window.__sent = []; P.kind = kind || ""; P.stopped = false;
  P.ws = { readyState: 1, send() {}, close() {} };
  document.body.dataset.view = "v-play";
  document.getElementById("menu").hidden = true;
  document.getElementById("dlg").hidden = true;
  document.getElementById("ovl").hidden = true;
  send = (t, b) => { window.__sent.push([t, Array.from(b || [])]); return true; };
  window.__msg = (t, o) => {
    const b = typeof o === "string" ? new TextEncoder().encode(o) : new TextEncoder().encode(JSON.stringify(o));
    const u = new Uint8Array(b.length + 1); u[0] = t; u.set(b, 1); onMsg(u.buffer);
  };
  try { localStorage.removeItem("cb_clipsync"); localStorage.setItem("cb_clipsync_hint", "1"); localStorage.setItem("cb_fs", "0"); } catch (e) {}
}"""

CLIPS = """() => window.__sent.filter(([t]) => t === T.CLIP).map(([, b]) => [b[0], new TextDecoder().decode(new Uint8Array(b.slice(1)))])"""


def start(br, ua=DESK, kind="", mock=None, grant=True, is_mobile=False, has_touch=False, vp=(1024, 720)):
    ctx = br.new_context(viewport={"width": vp[0], "height": vp[1]}, user_agent=ua, locale="vi-VN",
                         is_mobile=is_mobile, has_touch=has_touch)
    if grant:
        try:
            ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=f"http://localhost:{hs.server_address[1]}")
        except Exception:
            pass
    if mock is not None:
        ctx.add_init_script(f"({MOCK_INIT})({json.dumps(mock)})")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.goto(URL)
    pg.wait_for_timeout(1200)
    pg.add_style_tag(content="#ovl{display:none!important}")
    pg.evaluate(HOOK, kind)
    pg.evaluate("([t, o]) => window.__msg(t, o)", [WEL, {"w": 720, "h": 1280, "name": "Máy thử", "android": "15"}])
    pg.wait_for_timeout(120)
    return ctx, pg, errs


def clips(pg):
    return pg.evaluate(CLIPS)


with sync_playwright() as pw:
    # (i) Kiểm mã nguồn & VER
    print("— (i) VER & công tắc trong mã nguồn")
    ck("(i) VER = web-3.89 và có ghi chú #101",
       re.search(r'^const VER = "web-3\.89";.*#101', SRC, re.M) is not None)
    ck("có công tắc m-clipsync trong ngăn ⋯",
       'id="m-clipsync-row"' in SRC and 'id="m-clipsync"' in SRC and 'Tự chuyển chữ đã copy' in SRC)

    # ======================= Chromium (real clipboard API) =======================
    br = pw.chromium.launch()
    print("— Chromium · clipboard thật (grant_permissions)")
    ctx, pg, errs = start(br, DESK, grant=True)
    # Kiểm tra headless Chromium có cho đọc/ghi clipboard thật không; nếu không thì tự lùi sang mock cho các bước sau
    real_ok = pg.evaluate("""async () => {
      try {
        await navigator.clipboard.writeText("probe-123");
        const r = await navigator.clipboard.readText();
        const p = await navigator.permissions.query({ name: "clipboard-read" });
        return r === "probe-123" && p && p.state === "granted";
      } catch (e) { return false; }
    }""")
    if not real_ok:
        ctx.close()
        ctx, pg, errs = start(br, DESK, mock={"text": "", "perm": "granted"}, grant=False)

    def set_clip_text(page, text):
        if real_ok:
            page.evaluate("async (t) => { await navigator.clipboard.writeText(t); }", text)
        else:
            page.evaluate("(t) => { window.__clipMock.text = t; }", text)

    # (a) focus → gửi CLIP byte0 = 0 đúng chữ UTF-8 có dấu
    print("— (a) focus → tự gửi chữ UTF-8 byte0 = 0")
    utf8_s = "xin chào Đà Nẵng 123"
    pg.evaluate("() => { window.__sent = []; CS.last = ''; CS.t = 0; CLIP_IN.s = ''; OWN_CLIP.clear(); }")
    set_clip_text(pg, utf8_s)
    pg.evaluate("() => window.dispatchEvent(new Event('focus'))")
    pg.wait_for_timeout(350)
    c = clips(pg)
    toast_txt = pg.evaluate("() => document.getElementById('toast-t').textContent")
    ck("(a) focus → gửi khung CLIP byte0=0 đúng UTF-8 « xin chào Đà Nẵng 123 »",
       c == [[0, utf8_s]] and "xin chào Đà Nẵng 123" in toast_txt and "giữ tay vào ô nhập" in toast_txt,
       {"clips": c, "toast": toast_txt})

    # (b) focus lần 2 cùng chữ → không gửi lại (kể cả sau khi qua 1.2 s)
    print("— (b) focus lần 2 cùng chữ → không gửi lại")
    pg.evaluate("() => { window.__sent = []; CS.t = 0; }")
    pg.evaluate("() => window.dispatchEvent(new Event('focus'))")
    pg.wait_for_timeout(350)
    c = clips(pg)
    ck("(b) focus lần 2 cùng chữ → không gửi lại", c == [], c)

    # (c) nhận S_CLIP « abc » từ máy rồi focus với bộ nhớ = « abc » → không gửi
    print("— (c) nhận S_CLIP « abc » rồi focus cùng chữ → không gửi")
    pg.evaluate("() => { window.__sent = []; CS.last = ''; CS.t = 0; CLIP_IN.s = ''; OWN_CLIP.clear(); }")
    pg.evaluate("([t, s]) => window.__msg(t, s)", [SCLIP, "abc"])
    pg.wait_for_timeout(150)
    set_clip_text(pg, "abc")
    pg.evaluate("() => { window.__sent = []; CS.last = ''; CS.t = 0; }")
    pg.evaluate("() => window.dispatchEvent(new Event('focus'))")
    pg.wait_for_timeout(350)
    c = clips(pg)
    ck("(c) nhận S_CLIP « abc » rồi focus với bộ nhớ = « abc » → không gửi ngược lên máy",
       c == [] and pg.evaluate("() => CLIP_IN.s") == "abc",
       {"clips": c, "clip_in": pg.evaluate("() => CLIP_IN.s")})

    # (d) tắt công tắc m-clipsync → focus không gửi; bật lại → gửi
    print("— (d) công tắc m-clipsync tắt / bật lại")
    pg.evaluate("() => { const sw = document.getElementById('m-clipsync'); sw.checked = false; sw.dispatchEvent(new Event('change')); }")
    pg.wait_for_timeout(100)
    off_state = pg.evaluate("() => [CS.on, localStorage.getItem('cb_clipsync')]")
    pg.evaluate("() => { window.__sent = []; CS.t = 0; OWN_CLIP.clear(); }")
    set_clip_text(pg, "chữ mới khi tắt")
    pg.evaluate("() => window.dispatchEvent(new Event('focus'))")
    pg.wait_for_timeout(350)
    c_off = clips(pg)
    ck("(d1) tắt m-clipsync → CS.on=false, cb_clipsync='0', focus không gửi",
       off_state == [False, "0"] and c_off == [], {"state": off_state, "clips": c_off})

    pg.evaluate("() => { const sw = document.getElementById('m-clipsync'); sw.checked = true; sw.dispatchEvent(new Event('change')); }")
    pg.wait_for_timeout(100)
    on_state = pg.evaluate("() => [CS.on, localStorage.getItem('cb_clipsync')]")
    pg.evaluate("() => { window.__sent = []; CS.t = 0; }")
    pg.evaluate("() => window.dispatchEvent(new Event('focus'))")
    pg.wait_for_timeout(350)
    c_on = clips(pg)
    ck("(d2) bật lại m-clipsync → CS.on=true, cb_clipsync='1', focus gửi byte0=0",
       on_state == [True, "1"] and c_on == [[0, "chữ mới khi tắt"]], {"state": on_state, "clips": c_on})

    # (f) bấm nút Dán (data-a="paste") khi bộ nhớ có chữ → byte0=1, #dlg ẩn; bộ nhớ rỗng → #dlg hiện
    print("— (f) nút Dán 1 chạm (data-a='paste')")
    pg.evaluate("() => { window.__sent = []; document.getElementById('dlg').hidden = true; document.getElementById('toast-t').textContent = ''; }")
    set_clip_text(pg, "dán một chạm\r\ndòng 2")
    pg.click('.bar [data-a="paste"]')
    pg.wait_for_timeout(200)
    c_paste = clips(pg)
    dlg_vis1 = pg.evaluate("() => !document.getElementById('dlg').hidden")
    toast_p = pg.evaluate("() => document.getElementById('toast-t').textContent")
    ck("(f1) bấm Dán khi bộ nhớ có chữ → gửi CLIP byte0=1 (chuẩn \\n), #dlg vẫn ẩn, toast Đã dán",
       c_paste == [[1, "dán một chạm\ndòng 2"]] and not dlg_vis1 and "Đã dán:" in toast_p,
       {"clips": c_paste, "dlg": dlg_vis1, "toast": toast_p})

    pg.evaluate("() => { window.__sent = []; document.getElementById('dlg').hidden = true; }")
    set_clip_text(pg, "")
    pg.click('.bar [data-a="paste"]')
    pg.wait_for_timeout(200)
    c_empty = clips(pg)
    dlg_vis2 = pg.evaluate("() => !document.getElementById('dlg').hidden && DLG.kind === 'paste'")
    ck("(f2) bấm Dán khi bộ nhớ rỗng → không gửi, #dlg (paste) hiện",
       c_empty == [] and dlg_vis2, {"clips": c_empty, "dlg": dlg_vis2})
    pg.evaluate("() => { document.getElementById('dlg').hidden = true; }")

    # (h) Ctrl+V vẫn gửi byte0 = 1 (và PC Ctrl+Shift+V gửi byte0 = 2)
    print("— (h) Ctrl+V giữ nguyên đường cũ (byte0 = 1 / PC byte0 = 2)")
    pg.evaluate("""() => {
      window.__sent = [];
      const k = document.getElementById('kb');
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'v', ctrlKey: true, bubbles: true }));
      const dt = new DataTransfer(); dt.setData('text/plain', 'qua ctrl-v');
      const ev = new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true });
      k.dispatchEvent(ev);
    }""")
    pg.wait_for_timeout(150)
    c_cv = clips(pg)
    ck("(h1) Ctrl+V → gửi CLIP byte0 = 1 đúng chữ « qua ctrl-v »", c_cv == [[1, "qua ctrl-v"]], c_cv)

    pg.evaluate("""() => {
      window.__sent = []; P.kind = 'pc';
      const k = document.getElementById('kb');
      PASTE.pm = 2; PASTE.at = Date.now(); PASTE.kb = false;
      const dt = new DataTransfer(); dt.setData('text/plain', 'pc shift v');
      const ev = new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true });
      k.dispatchEvent(ev);
      P.kind = '';
    }""")
    pg.wait_for_timeout(150)
    c_pcv = clips(pg)
    ck("(h2) máy PC Ctrl+Shift+V (PASTE.pm=2) → gửi CLIP byte0 = 2", c_pcv == [[2, "pc shift v"]], c_pcv)

    ck("Chromium (a-d, f, h): không lỗi JavaScript", not [e for e in errs if "WebSocket" not in e], errs)
    ctx.close()

    # (e) quyền "prompt" / "denied" → không tự đọc
    print("— (e) quyền clipboard-read = 'prompt' / 'denied' → không tự đọc")
    ctx, pg, errs = start(br, DESK, mock={"text": "bí mật", "perm": "prompt"}, grant=False)
    pg.evaluate("() => { window.__sent = []; window.__clipMock.reads = 0; CS.t = 0; }")
    pg.evaluate("() => window.dispatchEvent(new Event('focus'))")
    pg.wait_for_timeout(350)
    r_prompt = pg.evaluate("() => [window.__clipMock.reads, window.__sent.filter(([t]) => t === T.CLIP).length]")
    ck("(e1) quyền 'prompt' → focus không gọi readText và không gửi CLIP", r_prompt == [0, 0], r_prompt)

    pg.evaluate("() => { window.__clipMock.perm = 'denied'; window.__clipMock.reads = 0; window.__sent = []; CS.t = 0; }")
    pg.evaluate("() => window.dispatchEvent(new Event('focus'))")
    pg.wait_for_timeout(350)
    r_denied = pg.evaluate("() => [window.__clipMock.reads, window.__sent.filter(([t]) => t === T.CLIP).length]")
    ck("(e2) quyền 'denied' → focus không gọi readText và không gửi CLIP", r_denied == [0, 0], r_denied)
    ck("Chromium (e): không lỗi JavaScript", not [e for e in errs if "WebSocket" not in e], errs)
    ctx.close()

    # (g) UA iPhone (IS_IOS): focus không gọi readText; S_CLIP → CS.pend → chạm màn → writeText & CS.pend = null
    print("— (g) iPhone (IS_IOS): không tự đọc + chép pend ở cú chạm kế tiếp")
    ctx, pg, errs = start(br, IOS, mock={"text": "chữ iphone", "perm": "granted"}, grant=False,
                          is_mobile=True, has_touch=True, vp=(390, 844))
    is_ios = pg.evaluate("() => IS_IOS")
    pg.evaluate("() => { window.__sent = []; window.__clipMock.reads = 0; CS.t = 0; }")
    pg.evaluate("() => window.dispatchEvent(new Event('focus'))")
    pg.wait_for_timeout(350)
    ios_r = pg.evaluate("() => [window.__clipMock.reads, window.__sent.filter(([t]) => t === T.CLIP).length]")
    ck("(g1) iPhone (IS_IOS=true): focus không gọi readText và không gửi CLIP",
       is_ios is True and ios_r == [0, 0], {"IS_IOS": is_ios, "res": ios_r})

    pg.evaluate("() => { window.__clipMock.writes = []; CS.pend = null; OWN_CLIP.clear(); }")
    pg.evaluate("([t, s]) => window.__msg(t, s)", [SCLIP, "mã OTP 987654"])
    pg.wait_for_timeout(120)
    p1 = pg.evaluate("() => ({ pend: CS.pend, writes: window.__clipMock.writes, toast: document.getElementById('toast-t').textContent })")
    ck("(g2) iPhone nhận S_CLIP → chưa writeText, CS.pend có chữ, toast nhắc chạm màn hình",
       p1["pend"] is not None and p1["pend"].get("s") == "mã OTP 987654" and p1["writes"] == [] and "chạm vào màn hình" in p1["toast"], p1)

    pg.touchscreen.tap(195, 350)
    pg.wait_for_timeout(200)
    p2 = pg.evaluate("() => ({ pend: CS.pend, writes: window.__clipMock.writes, last: CS.last, toast: document.getElementById('toast-t').textContent })")
    ck("(g3) iPhone chạm màn → writeText được gọi đúng « mã OTP 987654 », CS.pend = null, toast xác nhận",
       p2["pend"] is None and p2["writes"] == ["mã OTP 987654"] and p2["last"] == "mã OTP 987654" and "Đã chép từ máy ra máy bạn" in p2["toast"], p2)

    # Kiểm tra thêm: nút Copy từ máy khi CLIP_IN.s có chữ → chép ngay + gọi getclip
    pg.evaluate("() => { window.__sent = []; window.__clipMock.writes = []; CLIP_IN.s = 'từ máy 1 chạm'; }")
    pg.evaluate("() => { document.getElementById('menu').hidden = false; }")
    pg.click('#menu [data-a="copyin"]')
    pg.wait_for_timeout(150)
    ci = pg.evaluate("""() => ({
      writes: window.__clipMock.writes,
      dlg: !document.getElementById('dlg').hidden,
      toast: document.getElementById('toast-t').textContent,
      cmds: window.__sent.filter(([t]) => t === T.CMD).map(([, b]) => JSON.parse(new TextDecoder().decode(new Uint8Array(b))))
    })""")
    ck("nút Copy từ máy khi CLIP_IN.s có chữ → writeText ngay, #dlg ẩn, vẫn gửi getclip",
       ci["writes"] == ["từ máy 1 chạm"] and not ci["dlg"] and "Đã chép từ máy" in ci["toast"]
       and any(x.get("cmd") == "getclip" for x in ci["cmds"]), ci)

    ck("iPhone (g): không lỗi JavaScript", not [e for e in errs if "WebSocket" not in e], errs)
    ctx.close()
    br.close()

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
