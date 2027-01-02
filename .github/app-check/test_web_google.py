# -*- coding: utf-8 -*-
"""#169 + #178 — « Tiếp tục với Google » (Playwright chạy ẩn; Google giả + Supabase giả, supabase-js THẬT 2.45.4).
  python .github/app-check/test_web_google.py [--shots <thư mục>]
Kiểm: nút ở hộp Đăng nhập / Đăng ký (trang chủ + trang máy) · state + nonce · không lộ mã · chặn quay về trang lạ · mọi câu lỗi ·
mail đã có tài khoản (gõ mật khẩu / đặt mật khẩu mới) · liên kết trong Bảo mật · trao phiên cho app · trình duyệt trong app · CSP."""
import argparse, base64, functools, hashlib, http.server, json, os, re, socketserver, sys, tempfile, threading, time, urllib.parse, urllib.request
from playwright.sync_api import sync_playwright
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SITE = os.path.join(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")), "blueroblox-site")
SBJS = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.js"
LUU = "sb-nprftgodswlpzomcttal-auth-token"; CID = "358719362498-plm7des1it5j93iigv8urte8dn7akg9l.apps.googleusercontent.com"
OK = [0, 0]


def ck(ten, dat, them=""):
    OK[1] += 1; OK[0] += bool(dat); print("  ✓" if dat else "  ✗", ten, "" if dat else "→ " + str(them)[:400], flush=True)


def jwt(**k):
    b = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()
    return b({"alg": "HS256", "typ": "JWT"}) + "." + b(dict({"exp": int(time.time()) + 3600, "sub": "11111111-1111-4111-8111-111111111111", "role": "authenticated", "session_id": "22222222-2222-4222-8222-222222222222"}, **k)) + ".c2ln"


VJ = json.load(open(os.path.join(SITE, "vercel.json"), encoding="utf-8"))
DAU = {x["key"]: x["value"] for x in next(h for h in VJ["headers"] if h["source"].startswith("/google"))["headers"]}
IDP = {"loi": "", "goi": []}


class May(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == "/__idp":                                       # Google giả: chọn Gmail xong là quay về ngay
            IDP["goi"].append(q); d = {"state": q.get("state", "")}
            d.update({"error": IDP["loi"]} if IDP["loi"] else {"id_token": jwt(iss="https://accounts.google.com", nonce=q.get("nonce"), email="khach.thu@gmail.com")})
            self.send_response(302); self.send_header("Location", q.get("redirect_uri", "/") + "#" + urllib.parse.urlencode(d)); self.end_headers(); return
        if u.path == "/config.js": self.send_error(404); return        # trên web thật tệp này không có
        if u.path in ("/google", "/play"): self.path = u.path + ".html" + ("?" + u.query if u.query else "")
        self._gg = u.path == "/google"; super().do_GET()
    def end_headers(self):
        if getattr(self, "_gg", False):
            for k, v in DAU.items(): self.send_header(k, v.replace("script-src 'self'", "script-src 'self'") if k == "Content-Security-Policy" else v)
        super().end_headers()


class Gia:
    """Supabase giả: trả lời theo self.rpc / self.token; ghi lại mọi lượt gọi."""
    def __init__(s, **k):
        s.goi = []; s.site = dict({"signup_v": 127}, **k.pop("site", {})); s.after = dict({"ten": "Hien4821", "email": "khach.thu@gmail.com", "khoa": False, "gg": True, "gg_mail": "khach.thu@gmail.com", "can_hoi": False, "moi": True, "co_mk": False}, **k.pop("after", {}))
        s.token = k.pop("token", None); s.mk = k.pop("mk", "DungMatKhau1"); s.check = k.pop("check", "ok"); s.signup = k.pop("signup", None); s.put = k.pop("put", (200, {})); s.hong = k.pop("hong", False)
    def phien(s, ten, mail="khach.thu@gmail.com"):
        return {"access_token": jwt(email=mail, amr=[{"method": ten, "timestamp": int(time.time())}]), "token_type": "bearer", "expires_in": 3600, "expires_at": int(time.time()) + 3600, "refresh_token": "rt-" + ten, "user": {"id": "11111111-1111-4111-8111-111111111111", "aud": "authenticated", "role": "authenticated", "email": mail, "app_metadata": {"provider": "google"}, "user_metadata": {}}}
    def tra(s, route):
        rq = route.request; u = urllib.parse.urlparse(rq.url); q = dict(urllib.parse.parse_qsl(u.query)); p = u.path
        try: b = json.loads(rq.post_data or "null")
        except Exception: b = rq.post_data
        cors = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
        if rq.method == "OPTIONS": return route.fulfill(status=204, headers=cors)
        s.goi.append({"m": rq.method, "p": p, "q": q, "b": b, "a": rq.headers.get("authorization", "")})
        tl = lambda ma, o: route.fulfill(status=ma, headers=cors, content_type="application/json", body=json.dumps(o))
        if p == "/auth/v1/token":
            g = q.get("grant_type")
            if g == "id_token":
                if s.hong: return route.abort()
                return tl(*s.token) if s.token else tl(200, s.phien("oauth"))
            if g == "password": return tl(200, s.phien("password", b["email"])) if b.get("password") == s.mk else tl(400, {"code": 400, "error_code": "invalid_credentials", "msg": "Invalid login credentials"})
            return tl(200, s.phien("refresh"))
        if p == "/auth/v1/user": return tl(*s.put) if rq.method == "PUT" else tl(200, s.phien("x")["user"])
        if p == "/auth/v1/signup": return tl(*(s.signup or (200, s.phien("password"))))
        if p.startswith("/auth/v1/"): return tl(200, {})
        if p.startswith("/rest/v1/rpc/"):
            f = p.rsplit("/", 1)[1]
            r = {"google_after": s.after, "google_xong": True, "google_lienket": True, "app_vao_gui": "ab" * 32, "signup_check": s.check, "my_session_ok": True, "my_sessions": [], "username_available": True}.get(f)
            return tl(200, r if f in ("google_after", "google_xong", "google_lienket", "app_vao_gui", "signup_check", "my_session_ok", "my_sessions", "username_available") else None)
        if p == "/rest/v1/settings": return tl(200, {"v": s.site.get("signup_v"), "g": s.site.get("google_login")} if "signup_v" in q.get("select", "") else ({"data": s.site} if "object" in rq.headers.get("accept", "") else [{"data": s.site}]))
        if p == "/rest/v1/profiles": o = {"id": "11111111-1111-4111-8111-111111111111", "username": s.after["ten"], "email": "khach.thu@gmail.com", "balance": 0, "role": "user", "locked": False, "blue": 0}; return tl(200, o if "object" in rq.headers.get("accept", "") else [o])
        return tl(200, [])
    def co(s, p): return [x for x in s.goi if x["p"].endswith(p)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--shots"); ap.add_argument("--chi", default=""); a = ap.parse_args()
    f = os.path.join(tempfile.gettempdir(), "cb-supabase-2.45.4.js")
    if not os.path.exists(f): open(f, "wb").write(urllib.request.urlopen(SBJS, timeout=30).read())
    lib = open(f, encoding="utf-8").read()
    class S(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True
    sv = S(("127.0.0.1", 0), functools.partial(May, directory=SITE)); threading.Thread(target=sv.serve_forever, daemon=True).start()
    G = "http://localhost:%d" % sv.server_address[1]
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        def mo(g, duong="/", lang="vi", ua=None, vp=(1180, 860), phien=None, mobile=False, tet=False):
            c = br.new_context(viewport={"width": vp[0], "height": vp[1]}, locale="vi-VN" if lang == "vi" else "en-US", user_agent=ua, has_touch=mobile, is_mobile=mobile, service_workers="block", reduced_motion="reduce")
            c.add_init_script("if(!localStorage.getItem('br_lang'))localStorage.setItem('br_lang','%s');window.CB_IDP='%s/__idp';addEventListener('DOMContentLoaded',()=>{const c=document.createElement('style');c.textContent='#appnews,#notice,#newsdlg,#cbofr,#cbdropdlg{display:none!important}';if(!location.pathname.startsWith('/google'))document.head.appendChild(c)});" % (lang, G) + ("if(!sessionStorage.getItem('da')){sessionStorage.setItem('da','1');localStorage.setItem('%s',%s);}" % (LUU, json.dumps(json.dumps(phien))) if phien else ""))
            p = c.new_page(); p.loi = []; p.on("console", lambda m: p.loi.append(m.text) if "Content Security Policy" in m.text else None); p.ngoai = []
            def duong_(route):
                u = route.request.url
                if u.startswith(G): return route.continue_()
                if u.startswith("https://nprftgodswlpzomcttal.supabase.co/"): return g.tra(route)
                if u == SBJS: return route.fulfill(content_type="application/javascript", body=lib)
                if route.request.is_navigation_request(): p.ngoai.append(u); return route.fulfill(content_type="text/html", body="<title>ngoai</title>")
                return route.abort()
            c.route("**/*", duong_); IDP.update(loi="", goi=[]); p.goto(G + duong, wait_until="domcontentloaded"); return p
        def chup(p, ten, sel=None):
            if a.shots:
                os.makedirs(a.shots, exist_ok=True); (p.locator(sel) if sel else p).screenshot(path=os.path.join(a.shots, ten + ".png"))
        chu = lambda p: p.locator("main").inner_text()
        cho_chu = lambda p, s: p.wait_for_function("s => document.querySelector('main') && document.querySelector('main').innerText.includes(s)", arg=s, timeout=8000)
        luu = lambda p: p.evaluate("() => localStorage.getItem('%s')" % LUU)
        con = lambda p: p.evaluate("() => Object.keys(localStorage).filter(k => k.startsWith('cbgg:')).length")

        print("1. Trang chủ: bấm Google ở hộp Đăng ký → có tài khoản, vào luôn")
        g = Gia(); p = mo(g); p.wait_for_function("() => window.__siteLoaded"); p.evaluate("() => document.getElementById('btn-reg').click()")
        ck("nút Google hiện ở Đăng ký, đúng chữ", p.locator("#gg-box").is_visible() and p.locator("#gg-btn").inner_text().strip() == "Tiếp tục với Google" and "tạo luôn" in p.locator("#gg-box").inner_text())
        ck("nút cao ≥ 44 px, nền trắng, nằm trên ô Tên đăng nhập", p.evaluate("() => { const b = document.getElementById('gg-btn').getBoundingClientRect(), u = document.getElementById('rg-u').getBoundingClientRect(); return b.height >= 44 && b.bottom < u.top && getComputedStyle(document.getElementById('gg-btn')).backgroundColor === 'rgb(255, 255, 255)'; }"))
        chup(p, "01-dang-ky", "#auth .dlg"); p.click("#at-login"); ck("nút Google hiện cả ở Đăng nhập", p.locator("#gg-box").is_visible()); chup(p, "02-dang-nhap", "#auth .dlg")
        p.click("#go-forgot"); ck("màn Quên mật khẩu không có nút Google", not p.locator("#gg-box").is_visible()); p.click("#fg-back")
        p.click("#gg-btn"); p.wait_for_function("() => location.pathname === '/' && document.body.innerText.includes('Hien4821')", timeout=9000)
        r = IDP["goi"][-1]; t = g.co("/token")[0]
        ck("gửi Google đúng thông số", r["client_id"] == CID and r["response_type"] == "id_token" and r["scope"] == "openid email profile" and r["prompt"] == "select_account" and r["redirect_uri"] == G + "/google" and r["hl"] == "vi" and re.fullmatch(r"[0-9a-f]{32}", r["state"]), r)
        ck("nonce: Google nhận bản băm, máy chủ nhận bản gốc", hashlib.sha256(t["b"]["nonce"].encode()).hexdigest() == r["nonce"] and t["b"]["provider"] == "google" and "link_identity" not in t["b"], t)
        ck("phiên lưu đúng kiểu supabase-js, trang đã vào tài khoản", json.loads(luu(p))["refresh_token"] == "rt-oauth" and p.evaluate("() => !!session && profile.username") == "Hien4821")
        ck("lời chào tài khoản mới", "Tạo tài khoản thành công. Chào Hien4821!" in p.locator("#toast, .toast").first.inner_text(), p.locator("#toast, .toast").first.inner_text())
        ck("không sót mã trên địa chỉ / bộ nhớ", "id_token" not in p.url and con(p) == 0 and p.evaluate("() => sessionStorage.getItem('cb_gg')") is None)
        p.go_back(); p.wait_for_timeout(500); ck("bấm Quay lại không gọi đổi mã lần nữa", len([x for x in g.co("/token") if x["q"].get("grant_type") == "id_token"]) == 1); p.context.close()

        print("2. Chống giả mạo")
        g = Gia(); p = mo(g, "/google#id_token=" + jwt(nonce="x") + "&state=" + "a" * 32); cho_chu(p, "hết hạn")
        ck("link chứa mã của kẻ khác → không đổi lấy phiên", not g.co("/token") and luu(p) is None and "id_token" not in p.url); chup(p, "03-het-han", "main")
        p.evaluate("() => localStorage.setItem('cbgg:' + 'b'.repeat(32), JSON.stringify({t: Date.now() - 16*60000, n: 'x', ve: '/'}))"); p.goto("about:blank"); p.goto(G + "/google#id_token=x&state=" + "b" * 32); cho_chu(p, "hết hạn")
        ck("lượt quá 15 phút → bỏ, xoá dấu", not g.co("/token") and con(p) == 0); p.context.close()
        for v in ("https://evil.example/x", "//evil.example", "/\\evil.example", "javascript:alert(1)", "/google?ve=/", "https:/\\/evil.example"):
            g = Gia(); p = mo(g, "/google?ve=" + urllib.parse.quote(v, safe="")); p.wait_for_function("() => location.pathname === '/'", timeout=9000)
            ck("quay về « %s » → về trang chủ của mình" % v, p.url.startswith(G + "/") and not p.ngoai, (p.url, p.ngoai)); p.context.close()
        g = Gia(); p = mo(g, "/google?ve=" + urllib.parse.quote("/?sec=1#x")); p.wait_for_function("() => location.pathname === '/' && location.search === '?sec=1'", timeout=9000); ck("quay về đúng trang cũ (giữ tham số)", p.url.endswith("/?sec=1#x"), p.url); p.context.close()

        print("3. Câu lỗi")
        E = lambda m: (403, {"code": 403, "error_code": "hook_payload_invalid", "msg": m})
        for ten, tk, can in [("hộp thư đã có tài khoản", E("… [MAIL_TRUNG:k.hach@gmail.com]"), "k.hach@gmail.com"), ("mạng tạo nhiều", E("… [QUA_NHIEU]"), "1 giờ"), ("đang chặn", E("… [DANG_CHAN]"), "hàng loạt"), ("tạm dừng", E("… [TAM_DUNG]"), "tạm dừng"),
                             ("tên shop", E("… [TEN_CAM]"), "giống tên của shop"), ("máy chủ 500", (500, {"msg": "Database error"}), "Liên kết Google"), ("429", (429, {"msg": "x"}), "Đợi vài phút"), ("Google tắt", (400, {"msg": "Provider google is not enabled"}), "tạm tắt"),
                             ("Gmail của tài khoản khác", (422, {"error_code": "identity_already_exists", "msg": "Identity is already linked to another user"}), "tài khoản khác")]:
            g = Gia(token=tk); p = mo(g, "/google?ve=/play.html"); cho_chu(p, can); ck(ten, luu(p) is None and p.locator("#nut button").count() >= 1, chu(p))
            if ten == "hộp thư đã có tài khoản": chup(p, "04-hop-thu-da-co", "main")
            p.context.close()
        g = Gia(hong=True); p = mo(g, "/google"); cho_chu(p, "chập chờn"); ck("rớt mạng → có nút Thử lại", p.locator("#nut button").first.inner_text() == "Thử lại"); g.hong = False; p.locator("#nut button").first.click(); p.wait_for_function("() => location.pathname === '/'", timeout=9000); ck("bấm Thử lại → vào được", luu(p) is not None); p.context.close()
        g = Gia(token=E("x [MAIL_TRUNG:<img src=x onerror=document.title='hong'>]")); p = mo(g, "/google"); cho_chu(p, "<img"); ck("chữ lạ không chạy thành mã", p.locator("main p img").count() == 0 and "hong" not in p.title()); p.context.close()
        g = Gia(after={"khoa": True}); p = mo(g, "/google"); cho_chu(p, "bị khoá"); ck("tài khoản bị khoá → không vào, phiên bị huỷ", luu(p) is None and g.co("/logout")); p.context.close()
        g = Gia(); p = mo(g, "/"); IDP["loi"] = "access_denied"; p.goto(G + "/google?ve=/play.html"); p.wait_for_function("() => location.pathname === '/play.html'", timeout=9000); ck("bấm Huỷ ở Google → về trang cũ, không báo lỗi", not g.co("/token")); p.context.close()

        print("4. Mail đã có tài khoản có mật khẩu: xác nhận 1 lần")
        g = Gia(after={"can_hoi": True, "co_mk": True, "moi": False}); p = mo(g, "/google?ve=/"); cho_chu(p, "đã có tài khoản CloudBlue"); ck("chưa xác nhận → chưa lưu phiên", luu(p) is None); chup(p, "05-nhap-mat-khau", "main")
        p.fill("#f-p1", "sai"); p.click("#f-ok"); cho_chu(p, "Mật khẩu không đúng"); ck("sai mật khẩu → ở lại", luu(p) is None and not g.co("/google_xong"))
        p.fill("#f-p1", "DungMatKhau1"); p.click("#f-ok"); p.wait_for_function("() => location.pathname === '/'", timeout=9000); x = g.co("/google_xong")[0]
        ck("đúng mật khẩu → nối + vào bằng phiên mật khẩu, huỷ phiên Google", x["b"] == {"p_cach": "mk"} and json.loads(luu(p))["refresh_token"] == "rt-password" and g.co("/logout")); p.context.close()
        g = Gia(after={"can_hoi": True, "co_mk": True, "moi": False}); p = mo(g, "/google?ve=/"); cho_chu(p, "đã có tài khoản"); p.click("#f-doi"); cho_chu(p, "Đặt mật khẩu mới"); chup(p, "06-dat-mat-khau-moi", "main")
        p.fill("#f-p1", "MatKhauMoi9"); p.fill("#f-p2", "khac12345"); p.click("#f-ok"); cho_chu(p, "không khớp"); ck("hai mật khẩu khác nhau → không gửi", not [x for x in g.goi if x["m"] == "PUT"])
        g.put = (422, {"error_code": "same_password", "msg": "x"}); p.fill("#f-p2", "MatKhauMoi9"); p.click("#f-ok"); cho_chu(p, "chính là mật khẩu đang dùng"); ck("trùng mật khẩu cũ → chỉ cách", not g.co("/google_xong"))
        g.put = (200, {}); p.click("#f-ok"); p.wait_for_function("() => location.pathname === '/'", timeout=9000); pu = [x for x in g.goi if x["m"] == "PUT"][-1]
        ck("đặt mật khẩu mới → nối + vào", pu["b"] == {"password": "MatKhauMoi9"} and g.co("/google_xong")[0]["b"] == {"p_cach": "moi"} and json.loads(luu(p))["refresh_token"] == "rt-oauth"); p.context.close()

        print("5. Liên kết trong Bảo mật + tài khoản chưa có mật khẩu")
        ph = Gia().phien("password"); g = Gia(after={"gg": False, "gg_mail": None, "co_mk": True, "moi": False}); p = mo(g, "/?sec=1", phien=ph); p.wait_for_selector("#sec-gbtn", timeout=9000); chup(p, "07-bao-mat-lien-ket", "#secdlg .dlg")
        p.fill("#sec-gp", "sai"); p.click("#sec-gbtn"); p.wait_for_function("() => document.getElementById('sec-gerr').textContent", timeout=6000); ck("liên kết: sai mật khẩu → dừng", "không đúng" in p.inner_text("#sec-gerr") and not g.co("/google_lienket"))
        p.fill("#sec-gp", "DungMatKhau1"); p.click("#sec-gbtn"); p.wait_for_function("() => sessionStorage.getItem('cb_gg') === null && location.search === '?sec=1' && document.body.innerText.includes('Đã liên kết Google')", timeout=12000)
        t = [x for x in g.co("/token") if x["q"].get("grant_type") == "id_token"][0]; ck("liên kết: gửi kèm phiên + link_identity", t["b"].get("link_identity") is True and t["a"].startswith("Bearer ") and g.co("/google_lienket"), t); p.context.close()
        g = Gia(after={"moi": False}); p = mo(g, "/?sec=1", phien=ph); p.wait_for_function("() => document.getElementById('sec-gg') && !document.getElementById('sec-gg').hidden", timeout=9000)
        ck("tài khoản Google: hiện Đặt mật khẩu, không hỏi mật khẩu cũ", not p.locator("#sec-cur").is_visible() and p.inner_text("#sec-pw") == "Đặt mật khẩu" and "khach.thu@gmail.com" in p.inner_text("#sec-gg")); chup(p, "08-bao-mat-tk-google", "#secdlg .dlg")
        p.fill("#sec-n1", "MatKhauMoi9"); p.fill("#sec-n2", "MatKhauMoi9"); p.click("#sec-pw"); p.wait_for_function("() => document.body.innerText.includes('Đã đổi mật khẩu')", timeout=8000); ck("đặt mật khẩu xong, không gọi kiểm mật khẩu cũ", not [x for x in g.co("/token") if x["q"].get("grant_type") == "password"] and [x for x in g.goi if x["m"] == "PUT"]); p.context.close()

        print("6. App Android / máy tính")
        c43 = base64.urlsafe_b64encode(hashlib.sha256(b"goc").digest()).rstrip(b"=").decode(); g = Gia(); p = mo(g, "/google?app=pc&p=51234&c=%s&s=abcd1234efgh" % c43); p.wait_for_function("() => location.hostname === '127.0.0.1' || document.title === 'ngoai'", timeout=9000)
        ck("PC: trả mã về đúng cổng trên máy", p.ngoai and p.ngoai[0] == "http://127.0.0.1:51234/cb?code=" + "ab" * 32 + "&s=abcd1234efgh" and g.co("/app_vao_gui")[0]["b"] == {"p_khoa": c43, "p_rt": "rt-oauth", "p_app": "pc"}, p.ngoai); p.context.close()
        g = Gia(); p = mo(g, "/google?app=android&c=%s&s=abcd1234efgh" % c43, mobile=True, vp=(390, 800)); cho_chu(p, "Mở app CloudBlue"); ck("Android: có nút mở app, web không giữ phiên", luu(p) is None); chup(p, "09-mo-app"); p.context.close()
        for xau in ("app=pc&p=80&c=%s&s=abcd1234" % c43, "app=pc&p=51234&c=ngan&s=abcd1234", "app=la&c=%s&s=abcd1234" % c43, "app=android&c=%s&s=a%%22b" % c43):
            g = Gia(); p = mo(g, "/google?" + xau); cho_chu(p, "không đúng"); ck("đường dẫn app sai → dừng (%s…)" % xau[:16], not IDP["goi"]); p.context.close()

        print("7. Trình duyệt trong Facebook / Zalo")
        for ten, ua, nut, dau in [("Zalo Android", "Mozilla/5.0 (Linux; Android 13; SM-G960F; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/120.0 Mobile Safari/537.36 Zalo android/12", "Mở bằng Chrome", "intent://"),
                                  ("Facebook iPhone", "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 [FBAN/FBIOS;FBAV/450]", "Mở bằng Safari", "x-safari-")]:
            g = Gia(); p = mo(g, "/google?ve=/play.html", ua=ua, mobile=True, vp=(390, 800)); cho_chu(p, nut); ck(ten + ": không sang Google, chỉ cách mở", not IDP["goi"] and p.locator("#nut button").count() == 3); chup(p, "10-" + ten.replace(" ", "-")); p.context.close()

        print("8. Trang máy (play.html) + lúc ẩn nút + tiếng Anh")
        g = Gia(); p = mo(g, "/play.html", mobile=True, vp=(390, 800)); p.wait_for_selector("#gg-btn", timeout=9000); ck("trang máy có nút Google, không bật bàn phím", p.evaluate("() => document.activeElement.id") != "le"); chup(p, "11-trang-may")
        p.click("#gg-btn"); p.wait_for_function("() => location.pathname === '/play.html' && !document.getElementById('v-list').hidden", timeout=12000); ck("bấm → vào thẳng danh sách máy", json.loads(luu(p))["refresh_token"] == "rt-oauth"); p.context.close()
        IOS = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1 CBiOS/1.0"
        for ten, kw, ua in [("công tắc google_login tắt", {"site": {"google_login": False}}, None), ("máy chủ chưa có v127", {"site": {"signup_v": None}}, None), ("trong app iOS", {}, IOS)]:
            g = Gia(**kw); p = mo(g, "/play.html", ua=ua); p.wait_for_selector("#v-login:not([hidden])"); p.wait_for_timeout(700); a1 = p.locator("#gg-box").is_visible(); p.goto(G + "/"); p.wait_for_function("() => window.__siteLoaded"); p.evaluate("() => openAuth('reg')"); ck("ẩn nút khi " + ten, not a1 and not p.locator("#gg-box").is_visible()); p.context.close()
        g = Gia(check="mail_sai:abc@gmail.com"); p = mo(g, "/", lang="en"); p.wait_for_function("() => window.__siteLoaded"); p.evaluate("() => openAuth('reg')"); ck("tiếng Anh", p.inner_text("#gg-btn").strip() == "Continue with Google" and "or use email" in p.inner_text("#gg-box")); chup(p, "12-sign-up-en", "#auth .dlg")
        def dien(mail="abc@gmai.com"): p.fill("#rg-u", "khachthu1"); p.fill("#rg-e", mail); p.fill("#rg-p", "MatKhau99"); p.fill("#rg-p2", "MatKhau99"); p.click("#rg-btn")
        dien(); p.wait_for_function("() => document.getElementById('rg-err').textContent", timeout=6000); ck("gõ nhầm mail → gợi ý", "Did you mean abc@gmail.com?" in p.inner_text("#rg-err") and not g.co("/signup"), p.inner_text("#rg-err"))
        g.check = "mail_rac"; dien("a@mailinator.com"); p.wait_for_function("() => /Disposable/.test(document.getElementById('rg-err').textContent)", timeout=6000); ck("mail rác → báo ngay", not g.co("/signup"))
        g.check = "ok"; g.signup = E("Mạng của bạn… [QUA_NHIEU]"); dien("abc@gmail.com"); p.wait_for_function("() => /Several accounts/.test(document.getElementById('rg-err').textContent)", timeout=6000); ck("máy chủ từ chối → câu dễ hiểu, không lộ mã", "[" not in p.inner_text("#rg-err")); p.context.close()

        print("9. CSP"); g = Gia(); p = mo(g, "/google"); p.wait_for_function("() => location.pathname === '/'", timeout=9000); ck("trang /google không bị CSP chặn gì", not [x for x in p.loi if "/google" in x], p.loi[:2]); p.context.close(); br.close()
    print("== %d/%d" % tuple(OK)); sys.exit(0 if OK[0] == OK[1] else 1)


if __name__ == "__main__": main()
