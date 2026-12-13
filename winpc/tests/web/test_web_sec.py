# -*- coding: utf-8 -*-
"""13/12a · #131 — Thử phần BẢO MẬT TÀI KHOẢN trên web trang chủ (blueroblox-site/index.html) bằng Chrome thật (Playwright) + Supabase giả.
   python winpc/tests/web/test_web_sec.py [index.html] [thư mục ảnh chụp]
   Mọi yêu cầu mạng trả lời tại chỗ — không gọi ra ngoài."""
import json, os, sys, tempfile
from playwright.sync_api import sync_playwright

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
NEW_HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
SHOTS = sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp(prefix="cbsec-shots-")
os.makedirs(SHOTS, exist_ok=True)
ORIGIN = "https://cloudblue.test"
OK = FAIL = 0

SESS_SAMPLE = [
    {"id": "11111111-1111-4111-8111-111111111111", "created_at": "2026-12-13T03:00:00Z", "last_at": "2026-12-13T04:29:00Z",
     "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36",
     "ip": "198.51.100.10", "aal": "aal2", "is_current": True},
    {"id": "22222222-2222-4222-8222-222222222222", "created_at": "2026-12-12T10:00:00Z", "last_at": "2026-12-13T01:00:00Z",
     "user_agent": "BlueRobloxApp/2.8", "ip": "198.51.100.20", "aal": "aal1", "is_current": False},
    {"id": "33333333-3333-4333-8333-333333333333", "created_at": "2026-12-11T08:00:00Z", "last_at": "2026-12-12T08:00:00Z",
     "user_agent": "BlueRobloxPC/1.9", "ip": "198.51.100.30", "aal": "aal1", "is_current": False},
    {"id": "44444444-4444-4444-8444-444444444444", "created_at": "2026-12-10T08:00:00Z", "last_at": "2026-12-11T08:00:00Z",
     "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1",
     "ip": "198.51.100.40", "aal": "aal1", "is_current": False},
]


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name, flush=True)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:600], flush=True)


def read(p):
    with open(p, encoding="utf-8") as f: return f.read()


class Site:
    def __init__(self, browser, html, admin=False, path="/", vp=(1440, 900), pw_ok="MatKhauCu123"):
        self.errors = []
        self.auth_hits = []
        self.pw_ok = pw_ok
        self.ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        init = {"admin": admin, "db": {}}
        self.ctx.add_init_script(
            "window.__FAKE_INIT = %s; window.__FAKE_SESS = %s; window.__CONF = [];"
            "window.confirm = m => { window.__CONF.push(String(m)); return true; };"
            "window.__FAKE_HOOK = {"
            "  my_sessions: () => ({ data: window.__FAKE_SESS, error: null }),"
            "  my_session_revoke: (a) => ({ data: true, error: null }),"
            "  my_session_ok: () => window.__SESS_OK !== undefined ? window.__SESS_OK : { data: true, error: null },"
            "  pw_changed: () => ({ data: { ok: true }, error: null })"
            "};"
            "try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); } catch (e) {}"
            % (json.dumps(init), json.dumps(SESS_SAMPLE))
        )
        self.page = self.ctx.new_page(); self.html = html
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append("pageerror: " + str(e).splitlines()[0][:300]))
        self.page.on("console", lambda m: self.errors.append("console: " + m.text[:300]) if m.type == "error" and "status of 400" not in m.text else None)
        self.page.goto(ORIGIN + path, wait_until="load")
        self.page.wait_for_timeout(1200)

    def route(self, route):
        req = route.request; u = req.url
        if u.startswith(ORIGIN + "/") and not u.startswith(ORIGIN + "/api/"):
            return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        if "supabase-js" in u:
            return route.fulfill(status=200, content_type="application/javascript", body=read(os.path.join(HERE, "fake_supabase.js")))
        if "/auth/v1/token?grant_type=password" in u:
            body = json.loads(req.post_data or "{}")
            self.auth_hits.append(("token", body))
            if body.get("password") == self.pw_ok:
                return route.fulfill(status=200, content_type="application/json", body=json.dumps({"access_token": "tmp-tok-123"}))
            return route.fulfill(status=400, content_type="application/json", body=json.dumps({"error_description": "Invalid login credentials"}))
        if "/auth/v1/logout" in u:
            self.auth_hits.append(("logout", u, req.headers.get("authorization", "")))
            return route.fulfill(status=204, body="")
        return route.fulfill(status=204, body="")

    def js(self, expr, arg=None): return self.page.evaluate(expr, arg)
    def vis(self, id_): return self.js("id => { const e = document.getElementById(id); return !!e && !e.hidden && getComputedStyle(e).display !== 'none'; }", id_)
    def calls(self, kind=None): return self.js("k => window.__FAKE.calls.filter(c => !k || c.kind === k)", kind)
    def toast(self): return self.js("() => [...document.querySelectorAll('.toast, #toast')].map(x => x.innerText).join(' | ')")
    def close(self): self.ctx.close()


def main():
    html = read(NEW_HTML)
    with sync_playwright() as pw:
        br = pw.chromium.launch()

        print("1. Khách bấm 🔐 → mở hộp, 3 ô mật khẩu, hợp lệ hoá đủ 4 câu, sai / đúng mật khẩu")
        s = Site(br, html, admin=False, vp=(1440, 900))
        ck("nút 🔐 (#btn-sec) hiện cạnh #btn-logout", s.vis("btn-sec") and s.vis("btn-logout"))
        s.page.click("#btn-sec"); s.page.wait_for_timeout(400)
        ck("mở hộp #secdlg có đủ 3 ô sec-cur / sec-n1 / sec-n2",
           s.vis("secdlg") and s.js("() => ['sec-cur','sec-n1','sec-n2'].every(i => !!document.getElementById(i))"))
        s.page.screenshot(path=os.path.join(SHOTS, "131-web-khach-desktop.png"))

        # Hợp lệ hoá 4 câu
        s.page.click("#sec-pw"); s.page.wait_for_timeout(150)
        e1 = s.js("() => document.getElementById('sec-err').textContent")
        s.page.fill("#sec-cur", "MatKhauCu123"); s.page.fill("#sec-n1", "12345"); s.page.fill("#sec-n2", "12345")
        s.page.click("#sec-pw"); s.page.wait_for_timeout(150)
        e2 = s.js("() => document.getElementById('sec-err').textContent")
        s.page.fill("#sec-n1", "MatKhauMoi1"); s.page.fill("#sec-n2", "MatKhauMoi2")
        s.page.click("#sec-pw"); s.page.wait_for_timeout(150)
        e3 = s.js("() => document.getElementById('sec-err').textContent")
        s.page.fill("#sec-n1", "MatKhauCu123"); s.page.fill("#sec-n2", "MatKhauCu123")
        s.page.click("#sec-pw"); s.page.wait_for_timeout(150)
        e4 = s.js("() => document.getElementById('sec-err').textContent")
        ck("hợp lệ hoá đủ 4 câu (rỗng · <8 ký tự · không khớp · trùng cũ)",
           "Nhập mật khẩu hiện tại." in e1 and "ít nhất 8 ký tự" in e2 and "không khớp" in e3 and "phải khác" in e4, (e1, e2, e3, e4))

        # Sai mật khẩu hiện tại (400)
        s.page.fill("#sec-cur", "SaiMatKhau"); s.page.fill("#sec-n1", "MatKhauMoi123"); s.page.fill("#sec-n2", "MatKhauMoi123")
        s.page.click("#sec-pw"); s.page.wait_for_timeout(400)
        e5 = s.js("() => document.getElementById('sec-err').textContent")
        ck("sai mật khẩu hiện tại (400) → câu đúng, KHÔNG gọi updateUser",
           "Mật khẩu hiện tại không đúng." in e5 and not s.calls("updateUser"), (e5, s.calls("updateUser")))

        # Đúng mật khẩu hiện tại
        s.page.fill("#sec-cur", "MatKhauCu123"); s.page.fill("#sec-n1", "MatKhauMoi123"); s.page.fill("#sec-n2", "MatKhauMoi123")
        s.page.click("#sec-pw"); s.page.wait_for_timeout(500)
        up = s.calls("updateUser")
        so = s.calls("signOut")
        rp = [c for c in s.calls("rpc") if c["name"] == "pw_changed"]
        ck("đúng mật khẩu → huỷ phiên tạm + updateUser {password} + signOut({scope:'others'}) + pw_changed + toast",
           up == [{"kind": "updateUser", "args": {"password": "MatKhauMoi123"}}]
           and any(c["args"].get("scope") == "others" for c in so)
           and len(rp) >= 1
           and any(h[0] == "logout" and "scope=local" in h[1] and "tmp-tok-123" in h[2] for h in s.auth_hits)
           and "Đã đổi mật khẩu" in s.toast(), (up, so, rp, s.auth_hits, s.toast()))

        print("2. Danh sách thiết bị, uaLabel, đăng xuất 1 dòng, đăng xuất tất cả khác, nút Thoát")
        txt = s.js("() => document.getElementById('sec-list').innerText")
        ck("danh sách hiện 'Thiết bị này' + đủ nhãn uaLabel (App Android, App PC, Chrome Windows, Safari iPhone)",
           "Thiết bị này" in txt and "App Android 2.8" in txt and "App máy tính 1.9" in txt
           and "Chrome · Windows" in txt and "Safari · iPhone" in txt, txt)

        s.page.click('#sec-list [data-rev="22222222-2222-4222-8222-222222222222"]'); s.page.wait_for_timeout(400)
        revs = [c for c in s.calls("rpc") if c["name"] == "my_session_revoke"]
        ck("bấm Đăng xuất 1 dòng → gọi my_session_revoke đúng p_id",
           revs == [{"kind": "rpc", "name": "my_session_revoke", "args": {"p_id": "22222222-2222-4222-8222-222222222222"}}], revs)

        s.js("() => { window.__FAKE.calls = []; }")
        s.page.click("#sec-others"); s.page.wait_for_timeout(400)
        ck("bấm 'Đăng xuất tất cả thiết bị khác' → signOut({scope:'others'})",
           any(c["kind"] == "signOut" and c["args"].get("scope") == "others" for c in s.calls()), s.calls())

        s.page.click("#sec-x"); s.page.wait_for_timeout(200)
        s.js("() => { window.__FAKE.calls = []; }")
        s.page.click("#btn-logout"); s.page.wait_for_timeout(400)
        ck("bấm nút Thoát → signOut({scope:'local'})",
           any(c["kind"] == "signOut" and c["args"].get("scope") == "local" for c in s.calls()), s.calls())
        ck("1-2: không lỗi JS", not s.errors, s.errors)
        s.close()

        print("3. Tự văng (my_session_ok = false) & không văng khi thiếu hàm (PGRST202)")
        s = Site(br, html, admin=False)
        s.js("() => { window.__SESS_OK = { data: null, error: { code: 'PGRST202', message: 'Could not find the function public.my_session_ok' } }; window.__FAKE.calls = []; }")
        s.js("() => secCheck(true)")
        s.page.wait_for_timeout(400)
        ck("my_session_ok lỗi PGRST202 → KHÔNG văng, đặt SEC.off nghỉ 30 phút",
           s.js("() => !!profile && SEC.off > Date.now() + 1700000") and not s.calls("signOut"))
        s.js("() => { SEC.off = 0; window.__SESS_OK = { data: false, error: null }; window.__FAKE.calls = []; }")
        s.js("() => secCheck(true)")
        s.page.wait_for_timeout(500)
        ck("my_session_ok = false → văng (signOut local + toast SEC_GONE)",
           s.js("() => profile === null")
           and any(c["args"].get("scope") == "local" for c in s.calls("signOut"))
           and "đổi mật khẩu" in s.toast(), (s.calls("signOut"), s.toast()))
        s.close()

        print("4. ADMIN: chỉ khối 🛡, không có ô mật khẩu, không có nút đăng xuất, secCheck không gọi my_session_ok")
        s = Site(br, html, admin=True, vp=(1440, 900))
        s.js("() => { window.__FAKE.calls = []; }")
        s.page.click("#btn-sec"); s.page.wait_for_timeout(400)
        adm_st = s.js("() => ({ txt: document.getElementById('secdlg').innerText, hasCur: !!document.getElementById('sec-cur'), hasOthers: !!document.getElementById('sec-others'), hasRev: !!document.querySelector('#secdlg [data-rev]') })")
        ck("admin: hộp có khối 🛡 + trạng thái mã 2 bước, KHÔNG có ô mật khẩu / nút đăng xuất",
           "Tài khoản quản trị được bảo vệ" in adm_st["txt"] and "đã nhập mã 2 bước" in adm_st["txt"]
           and not adm_st["hasCur"] and not adm_st["hasOthers"] and not adm_st["hasRev"], adm_st)
        s.page.screenshot(path=os.path.join(SHOTS, "131-web-admin-desktop.png"))
        s.js("() => { window.__FAKE.calls = []; }")
        s.js("() => secCheck(true)")
        s.page.wait_for_timeout(300)
        ck("admin: secCheck KHÔNG gọi my_session_ok",
           not [c for c in s.calls("rpc") if c["name"] == "my_session_ok"], s.calls("rpc"))
        ck("4: không lỗi JS", not s.errors, s.errors)
        s.close()

        print("5. /#bao-mat tự mở hộp + ảnh điện thoại 390×844 (khách & admin)")
        s = Site(br, html, admin=False, path="/#bao-mat", vp=(390, 844))
        ck("/#bao-mat tự mở hộp #secdlg trên điện thoại 390×844", s.vis("secdlg"))
        s.page.screenshot(path=os.path.join(SHOTS, "131-web-khach-mobile.png"))
        s.close()

        s = Site(br, html, admin=True, path="/#bao-mat", vp=(390, 844))
        ck("admin /#bao-mat tự mở hộp trên điện thoại 390×844", s.vis("secdlg") and "Tài khoản quản trị được bảo vệ" in s.js("() => document.getElementById('secdlg').innerText"))
        s.page.screenshot(path=os.path.join(SHOTS, "131-web-admin-mobile.png"))
        s.close()

        br.close()

    print(f"\nKẾT QUẢ: {OK}/{OK + FAIL} đạt · ảnh: {SHOTS}")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
