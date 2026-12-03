# -*- coding: utf-8 -*-
"""web-3.31 · gọi máy chủ điện thoại (cpapi) luôn bằng MÃ ĐĂNG NHẬP CÒN HẠN.
   03/12: trang admin trên điện thoại để nền hơn 1 giờ, bấm ⬆ Cập nhật máy chủ → cả 12 máy chủ trả 401 "Phiên đăng nhập hết hạn" ("0/12 máy chủ xong")
   vì trang gửi mã cũ đang giữ trong biến session. Giờ cpapiCall: mã sắp / đã hết hạn → xin mã mới trước; máy chủ vẫn trả 401 → xin mã mới, gọi lại 1 lần.
   Chrome thật (Playwright) + Supabase giả + máy chủ điện thoại giả.   python3 winpc/tests/web/test_web_token.py [blueroblox-site/index.html]"""
import json, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
ORIGIN = "https://cloudblue.test"
NODE = "https://s1.cloudblue.vn"
FAKE = open(os.path.join(HERE, "fake_supabase.js"), encoding="utf-8").read()
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


DB = {"product_list": [], "products": [], "settings": [{"id": 1, "data": {}}], "topups": [], "orders": [], "vps_machines": [], "cloud_phones": [], "cloud_nodes": [], "pc_machines": []}
INIT = "window.__FAKE_INIT = %s; try { localStorage.setItem('br_lang', 'vi'); } catch (e) {}"
# đặt tình huống: mã đang giữ + hạn của nó · getSession / refreshSession trả gì · đếm số lần hỏi
SETUP = """a => { window.__N = { get: 0, ref: 0 };
  session = a.cur ? { access_token: a.cur, expires_at: a.exp == null ? undefined : Math.floor(Date.now() / 1000) + a.exp, user: { id: 'u1' } } : null;
  const mk = t => t ? { access_token: t, expires_at: Math.floor(Date.now() / 1000) + 3600, user: { id: 'u1' } } : null;
  sb.auth.getSession = async () => { window.__N.get++; return { data: { session: a.get === 'same' ? session : mk(a.get) }, error: null }; };
  sb.auth.refreshSession = async () => { window.__N.ref++; if (a.ref === 'throw') throw new Error('mat mang'); return { data: { session: mk(a.ref) }, error: a.ref ? null : { message: 'refresh_token_not_found' } }; }; }"""
CALL = """async () => { try { const j = await cpapiCall('admin/node', { base: '%s' }); return { ok: true, j, n: window.__N, tok: session && session.access_token }; }
  catch (e) { return { ok: false, msg: String(e.message), st: e.status || 0, n: window.__N, tok: session && session.access_token }; } }""" % NODE


def main():
    html = open(HTML, encoding="utf-8").read()
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None, args=["--no-sandbox"])
        ctx = br.new_context(viewport={"width": 1300, "height": 900}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        ctx.add_init_script(INIT % json.dumps({"admin": True, "db": DB}))
        page = ctx.new_page(); errors = []; seen = []; good = {"moi"}
        page.on("pageerror", lambda e: errors.append(str(e).splitlines()[0][:300]))
        cors = {"access-control-allow-origin": ORIGIN, "access-control-allow-headers": "authorization, content-type", "access-control-allow-methods": "GET, POST, OPTIONS"}

        def route(r):
            u = r.request.url
            if u.split("#")[0].split("?")[0] in (ORIGIN + "/", ORIGIN + "/admin"): return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
            if "supabase-js" in u: return r.fulfill(status=200, content_type="application/javascript", body=FAKE)
            if u.startswith(NODE + "/cpapi/"):
                if r.request.method == "OPTIONS": return r.fulfill(status=204, headers=cors, body="")
                tok = (r.request.headers.get("authorization") or "").replace("Bearer ", "")
                seen.append(tok)
                if tok in good: return r.fulfill(status=200, content_type="application/json", headers=cors, body=json.dumps({"ok": True, "ver": "03/12m"}))
                return r.fulfill(status=401, content_type="application/json", headers=cors, body=json.dumps({"error": "Phiên đăng nhập hết hạn — tải lại trang và đăng nhập lại."}))
            return r.fulfill(status=204, body="")
        page.route("**/*", route)
        page.goto(ORIGIN + "/", wait_until="load"); page.wait_for_timeout(2500)

        def run(**a):
            seen.clear(); page.evaluate(SETUP, a); return page.evaluate(CALL)

        print("1. mã đã hết hạn (tab để nền hơn 1 giờ)")
        r = run(cur="cu", exp=-600, get="same", ref="moi")
        ck("mã đang giữ đã quá hạn → hỏi lại phiên, vẫn mã cũ → XIN MÃ MỚI rồi mới gọi máy chủ: chỉ 1 lượt gọi, bằng mã mới, thành công",
           r["ok"] and seen == ["moi"] and r["n"] == {"get": 1, "ref": 1} and r["tok"] == "moi", (r, seen))
        r = run(cur="cu", exp=40, get="moi", ref="khong-dung")
        ck("mã còn dưới 90 giây → hỏi lại phiên; thư viện đã tự có mã mới → dùng luôn, không xin thêm", r["ok"] and seen == ["moi"] and r["n"] == {"get": 1, "ref": 0}, (r, seen))

        print("2. mã còn hạn theo đồng hồ nhưng máy chủ từ chối (401)")
        r = run(cur="cu2", exp=3000, get="same", ref="moi")
        ck("máy chủ trả 401 → xin mã mới → gọi lại ĐÚNG 1 lần bằng mã mới → thành công (admin không phải tải lại trang)",
           r["ok"] and seen == ["cu2", "moi"] and r["n"] == {"get": 0, "ref": 1} and r["tok"] == "moi", (r, seen))
        r = run(cur="cu3", exp=3000, get="same", ref="cung-sai")
        ck("mã mới vẫn bị từ chối → dừng sau 2 lượt, báo đúng lời máy chủ (không lặp vô hạn)",
           (not r["ok"]) and seen == ["cu3", "cung-sai"] and r["st"] == 401 and "Phiên đăng nhập hết hạn" in r["msg"], (r, seen))
        r = run(cur="cu4", exp=3000, get="same", ref=None)
        ck("không xin được mã mới (phiên đã mất hẳn) → 1 lượt gọi, báo hết hạn, giữ nguyên mã đang có", (not r["ok"]) and seen == ["cu4"] and r["st"] == 401 and r["tok"] == "cu4", (r, seen))
        r = run(cur="cu5", exp=3000, get="same", ref="throw")
        ck("xin mã mới bị lỗi mạng → không văng lỗi lạ, báo như máy chủ trả", (not r["ok"]) and seen == ["cu5"] and r["st"] == 401, (r, seen))

        print("3. bình thường")
        good.add("tot")
        r = run(cur="tot", exp=3000, get="khong-dung", ref="khong-dung")
        ck("mã còn hạn + máy chủ nhận → gọi thẳng 1 lượt, KHÔNG hỏi lại phiên (không chậm thêm)", r["ok"] and seen == ["tot"] and r["n"] == {"get": 0, "ref": 0} and r["j"].get("ver") == "03/12m", (r, seen))
        r = run(cur="tot", exp=None, get="khong-dung", ref="khong-dung")
        ck("phiên không ghi hạn (thư viện cũ) → coi là còn hạn, gọi thẳng", r["ok"] and seen == ["tot"] and r["n"] == {"get": 0, "ref": 0}, (r, seen))
        r = run(cur=None, exp=None, get=None, ref=None)
        ck("chưa đăng nhập → không gọi máy chủ, báo 'Phiên đăng nhập hết hạn, tải lại trang.'", (not r["ok"]) and seen == [] and "Phiên đăng nhập hết hạn" in r["msg"], (r, seen))
        ck("không lỗi JavaScript", not errors, errors)
        br.close()
    print(f"\n{OK} đạt · {FAIL} hỏng")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
