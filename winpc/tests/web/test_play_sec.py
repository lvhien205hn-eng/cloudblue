# -*- coding: utf-8 -*-
"""13/12a · #131 — Thử bảo mật tài khoản trong blueroblox-site/play.html (web-3.59) bằng Chrome thật (Playwright).
   Chạy:  python winpc/tests/web/test_play_sec.py [play.html]"""
import http.server, os, re, sys, tempfile, threading, urllib.parse
from playwright.sync_api import sync_playwright

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:600], flush=True)


SRC = open(PLAY, encoding="utf-8").read()
print("1. Kiểm tĩnh play.html")
ck('VER = "web-3.59"', 'const VER = "web-3.59";' in SRC)
ck("nút 🔐 Bảo mật (#secbtn) dẫn tới /#bao-mat", 'id="secbtn"' in SRC and 'location.href = "/#bao-mat"' in SRC)
ck("#logout gọi signOut({ scope: 'local' })", '$("logout").onclick' in SRC and 'sb.auth.signOut({ scope: "local" })' in SRC)
ck("I18X có câu mới (🔐 Bảo mật + SEC_GONE)",
   '"🔐 Bảo mật": "🔐 Security"' in SRC and "This account's password was changed or it was signed out of all devices" in SRC)

site = tempfile.mkdtemp(prefix="cbplaysec-")
# Để kiểm chạy thật phần secCheck + onErr mà không vướng flag TEST (TEST chỉ bật khi ?test=1),
# phục vụ play.html trên 127.0.0.1 KHÔNG có ?test=1 và chặn supabase-js thật bằng stub nhỏ.
open(os.path.join(site, "play.html"), "w", encoding="utf-8").write(SRC)
open(os.path.join(site, "index.html"), "w", encoding="utf-8").write("<!doctype html><title>Home</title>")

STUB_SB = """
window.__PS = { role: "user", ok: { data: true, error: null }, calls: [], signOuts: [], refreshes: 0 };
window.supabase = {
  createClient() {
    return {
      auth: {
        getSession: async () => ({ data: { session: { access_token: "t", user: { id: "u-1", email: "khach@cb.test" } } } }),
        signOut: async (o) => { window.__PS.signOuts.push(o || {}); return { error: null }; },
        refreshSession: async () => { window.__PS.refreshes++; return { data: { session: null }, error: null }; },
        onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }),
      },
      from(t) {
        return {
          select(c) {
            return {
              eq(k, v) {
                const res = async () => {
                  window.__PS.calls.push(["from", t, c, k, v]);
                  if (t === "profiles") return { data: { role: window.__PS.role }, error: null };
                  return { data: [], error: null };
                };
                return {
                  maybeSingle: res,
                  order: () => ({ then: (a, b) => res().then(a, b) }),
                  in: () => ({ order: () => ({ then: (a, b) => res().then(a, b) }) }),
                  then: (a, b) => res().then(a, b),
                };
              }
            };
          }
        };
      },
      rpc: async (fn, args) => {
        window.__PS.calls.push(["rpc", fn, args || {}]);
        if (fn === "my_session_ok") return window.__PS.ok;
        return { data: [], error: null };
      }
    };
  }
};
"""


class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=site, **k)
    def log_message(self, *a): pass


hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q)
threading.Thread(target=hs.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{hs.server_address[1]}"

with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1280, "height": 800}, locale="vi-VN")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:300]))

    def route(r):
        u = r.request.url
        if "supabase-js" in u:
            return r.fulfill(status=200, content_type="application/javascript", body=STUB_SB)
        if u.startswith(BASE):
            return r.continue_()
        return r.fulfill(status=204, body="")

    ctx.route("**/*", route)
    page.goto(BASE + "/play.html", wait_until="load")
    page.wait_for_timeout(800)

    print("2. Chạy thật trên trình duyệt")
    # Kiểm nút #logout → scope local
    page.evaluate("() => { window.__PS.signOuts = []; }")
    page.click("#logout"); page.wait_for_timeout(300)
    so = page.evaluate("() => window.__PS.signOuts")
    ck("bấm #logout → signOut({ scope: 'local' })", so == [{"scope": "local"}], so)

    # Kiểm my_session_ok = false → showLogin với SEC_GONE
    page.evaluate("() => { SEC.t = 0; SEC.off = 0; SEC.uid = ''; SEC.role = null; window.__PS.role = 'user'; window.__PS.signOuts = []; window.__PS.ok = { data: false, error: null }; }")
    page.evaluate("() => secCheck(true)"); page.wait_for_timeout(300)
    st = page.evaluate("() => ({ loginVis: !$('v-login').hidden, err: $('lerr').textContent, so: window.__PS.signOuts })")
    ck("my_session_ok = false → signOut local + showLogin với câu SEC_GONE",
       st["loginVis"] and "đổi mật khẩu" in st["err"] and st["so"] == [{"scope": "local"}], st)

    # Kiểm my_session_ok lỗi PGRST202 → không văng
    page.evaluate("() => { view('v-list'); SEC.t = 0; SEC.off = 0; SEC.uid = ''; SEC.role = null; window.__PS.signOuts = []; window.__PS.ok = { data: null, error: { code: 'PGRST202', message: 'Could not find the function public.my_session_ok' } }; }")
    page.evaluate("() => secCheck(true)"); page.wait_for_timeout(300)
    st2 = page.evaluate("() => ({ listVis: !$('v-list').hidden, off: SEC.off > Date.now() + 1700000, so: window.__PS.signOuts })")
    ck("my_session_ok lỗi PGRST202 → KHÔNG văng, nghỉ 30 phút", st2["listVis"] and st2["off"] and not st2["so"], st2)

    # Kiểm tài khoản admin → không gọi my_session_ok
    page.evaluate("() => { view('v-list'); SEC.t = 0; SEC.off = 0; SEC.uid = ''; SEC.role = null; window.__PS.role = 'admin'; window.__PS.calls = []; window.__PS.ok = { data: false, error: null }; }")
    page.evaluate("() => secCheck(true)"); page.wait_for_timeout(300)
    st3 = page.evaluate("() => ({ listVis: !$('v-list').hidden, rpcs: window.__PS.calls.filter(c => c[0] === 'rpc' && c[1] === 'my_session_ok') })")
    ck("tài khoản admin → KHÔNG hỏi my_session_ok và không văng", st3["listVis"] and not st3["rpcs"], st3)

    # Kiểm onErr AUTH có "đổi mật khẩu" → không gọi refreshSession, về đăng nhập
    page.evaluate("() => { view('v-play'); P.stopped = false; P.fatal = false; P.authRetry = false; window.__PS.refreshes = 0; window.__PS.signOuts = []; onErr({ code: 'AUTH', msg: 'Tài khoản vừa đổi mật khẩu — hãy đăng nhập lại.' }); }")
    page.wait_for_timeout(300)
    st4 = page.evaluate("() => ({ fatal: P.fatal, loginVis: !$('v-login').hidden, err: $('lerr').textContent, ref: window.__PS.refreshes, so: window.__PS.signOuts })")
    ck("onErr AUTH có 'đổi mật khẩu' → KHÔNG gọi refreshSession, signOut local, về đăng nhập",
       st4["fatal"] and st4["loginVis"] and "đổi mật khẩu" in st4["err"] and st4["ref"] == 0 and st4["so"] == [{"scope": "local"}], st4)

    # Kiểm nút 🔐 dẫn tới /#bao-mat
    page.evaluate("() => { view('v-list'); }")
    page.click("#secbtn"); page.wait_for_timeout(400)
    ck("bấm nút 🔐 (#secbtn) → chuyển tới /#bao-mat", page.url.endswith("/#bao-mat"), page.url)

    ck("không lỗi JS trên trang", not errs, errs)
    ctx.close(); br.close()

print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
