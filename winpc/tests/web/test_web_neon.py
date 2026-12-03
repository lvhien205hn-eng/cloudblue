# -*- coding: utf-8 -*-
"""Thử ĐÈN NEON trên trang chủ bằng Chrome thật (Playwright) + Supabase giả.
   python3 test_web_neon.py <index đã gắn> [thư mục ảnh chụp]
   · 27/11n: 💡 Neon chạy LUÔN BẬT cho mọi khách — bỏ nút ⚡ Neon cạnh Sáng / Tối + nút cuối trang; khách từng tắt (br_neon = 0) cũng bật.
     2 vệt sáng chạy đuổi nhau quanh viền thẻ sản phẩm / thẻ máy / video / mục menu đang chọn; hộp thoại chỉ phát sáng (không chạy).
   · máy tắt hoạt ảnh / chế độ nhẹ → viền vẫn sáng, vệt sáng đứng yên. Mọi yêu cầu mạng trả lời tại chỗ."""
import json, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "test_web_shop.py"), encoding="utf-8").read()
ns = {"__file__": os.path.join(HERE, "test_web_shop.py")}
exec(src[:src.index("class Site:")], ns)                          # dùng chung dữ liệu giả (sản phẩm, VPS của khách) với bộ thử bán VPS
NEW_HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "..", "web", "index.html")
SHOTS = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(NEW_HTML)), "shots")
os.makedirs(SHOTS, exist_ok=True)
ORIGIN, HTML = ns["ORIGIN"], open(NEW_HTML, encoding="utf-8").read()
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:600])


class Page:
    def __init__(self, b, theme="dark", neon=None, lite="0", reduce=False, lang="vi", mobile=False):
        self.errors = []
        vp = {"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900}
        self.ctx = b.new_context(viewport=vp, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh", reduced_motion="reduce" if reduce else "no-preference")
        init = {"admin": False, "db": {"product_list": ns["PRODUCTS"], "products": ns["PRODUCTS"]}}
        shop = {"info": ns["INFO_ON"], "mine": ns["MINE"], "bought": [], "buyRes": None, "adm": ns["ADM"]}
        ls = {"br_lang": lang, "br_lite": lite, "br_theme": theme, "br_theme_v": "327"}      # web-3.27: bỏ qua lần chuyển về Sáng để thử được cả 2 chế độ
        if neon is not None: ls["br_neon"] = neon
        self.ctx.add_init_script("window.__FAKE_INIT = %s; window.__SHOP = %s; %s try { if (!sessionStorage.getItem('__t')) { sessionStorage.setItem('__t', '1'); const o = %s; for (const k in o) localStorage.setItem(k, o[k]); } } catch (e) {}"
                                 % (json.dumps(init), json.dumps(shop), ns["HOOK"], json.dumps(ls)))
        self.page = self.ctx.new_page()
        self.page.on("pageerror", lambda e: self.errors.append("pageerror: " + str(e).splitlines()[0][:300]))
        self.page.on("console", lambda m: self.errors.append("console: " + m.text[:300]) if m.type == "error" else None)
        self.page.route("**/*", self.route)
        self.page.goto(ORIGIN + "/", wait_until="load"); self.page.wait_for_timeout(2300)

    def route(self, r):
        u = r.request.url
        if u in (ORIGIN + "/", ORIGIN + "/admin"): return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=HTML)
        if "supabase-js" in u: return r.fulfill(status=200, content_type="application/javascript", body=open(os.path.join(HERE, "fake_supabase.js"), encoding="utf-8").read())
        return r.fulfill(status=204, body="")

    def js(self, expr, arg=None): return self.page.evaluate(expr, arg)

    def st(self):
        return self.js("""() => { const r = document.documentElement, b = document.getElementById('neon-btn'), f = document.getElementById('neon-foot');
            const row = document.querySelector('.m3-row'), card = document.querySelector('.m3m-card.run') || document.querySelector('.m3m-card'), dlg = document.querySelector('.dlg');
            const af = el => { if (!el) return null; const c = getComputedStyle(el, '::after'); return { content: c.content, anim: c.animationName, dur: c.animationDuration, pad: c.paddingTop }; };
            let ls = null; try { ls = localStorage.getItem('br_neon'); } catch (e) {}
            return { run: r.classList.contains('neonrun'), ls, btn: b ? { pressed: b.getAttribute('aria-pressed'), title: b.title, on: b.classList.contains('on') } : null,
                     foot: f ? { pressed: f.getAttribute('aria-pressed'), text: f.textContent } : null,
                     rowShadow: row ? getComputedStyle(row).boxShadow : '', cardShadow: card ? getComputedStyle(card).boxShadow : '', cardCls: card ? card.className : '',
                     dlgShadow: dlg ? getComputedStyle(dlg).boxShadow : '', rowAfter: af(row), cardAfter: af(card), btnAfter: af(b),
                     toast: (document.getElementById('toast') || {}).textContent || '' }; }""")

    def close(self): self.ctx.close()


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        print("1. Mặc định (khách mới): neon chạy LUÔN BẬT — không còn nút bật / tắt")
        s = Page(b); t = s.st()
        ck("có lớp neonrun ngay khi mở trang, không có nút ⚡ Neon ở đầu trang + nút 'Neon chạy' ở cuối trang", t["run"] and t["btn"] is None and t["foot"] is None, t)
        ck("không còn chữ 'Neon' nào trên thanh đầu trang / cuối trang", not s.js("() => /neon/i.test((document.querySelector('header.top .acct') || {}).innerText || '') || /neon/i.test((document.querySelector('.fxbar') || {}).innerText || '')"))
        ck("thẻ máy có vệt sáng chạy (hoạt ảnh nrun); web-3.26: thẻ SẢN PHẨM đổi sang kiểu khinh khí cầu nên không còn vệt neon",
           (t["cardAfter"] or {}).get("anim") == "nrun" and t["rowAfter"]["anim"] == "none" and t["rowAfter"]["pad"] == "0px", t)
        ck("web-3.26: thẻ sản phẩm dùng bóng đổ màu pastel theo loại (không còn quầng neon #00c2ff)", "rgba(0, 194, 255" not in t["rowShadow"] and "rgba(" in t["rowShadow"], t["rowShadow"])
        ck("thẻ máy đang chạy giữ màu trạng thái (xanh lá) cho neon", "rgba(60, 224, 176" in t["cardShadow"] and "run" in t["cardCls"], (t["cardCls"], t["cardShadow"]))
        ck("hộp thoại có quầng sáng (Tối: neon cũ · Sáng: màu trời), không chạy", "rgba(0, 194, 255" in t["dlgShadow"] or "rgba(42, 140, 244" in t["dlgShadow"], t["dlgShadow"])
        s.js("() => (document.querySelector('.m3m-card.run') || document.querySelector('.m3m-card')).scrollIntoView({ block: 'center' })"); s.page.wait_for_timeout(600)      # 28/11g: vệt neon chỉ chạy ở khung đang thấy trên màn hình
        a1 = s.js("() => getComputedStyle(document.querySelector('.m3m-card.run') || document.querySelector('.m3m-card'), '::after').getPropertyValue('--nr')"); s.page.wait_for_timeout(700)
        a2 = s.js("() => getComputedStyle(document.querySelector('.m3m-card.run') || document.querySelector('.m3m-card'), '::after').getPropertyValue('--nr')")
        ck("vệt sáng thật sự di chuyển trên thẻ máy (góc --nr đổi theo thời gian; web-3.26: thẻ sản phẩm không còn neon)", a1 != a2 and a1.endswith("deg"), (a1, a2))
        s.page.screenshot(path=os.path.join(SHOTS, "neon-1-luon-bat.png"))
        s.page.reload(wait_until="load"); s.page.wait_for_timeout(1500); t = s.st()
        ck("tải lại trang → vẫn bật", t["run"] and (t["cardAfter"] or {}).get("anim") == "nrun", t)
        ck("không có lỗi JS", not s.errors, s.errors); s.close()

        print("2. Khách từng TẮT neon ở bản cũ (br_neon = 0) → giờ vẫn bật, lựa chọn cũ được xoá")
        s = Page(b, neon="0"); t = s.st()
        ck("br_neon = 0 → vẫn có neonrun + vệt chạy; br_neon bị xoá khỏi máy", t["run"] and (t["cardAfter"] or {}).get("anim") == "nrun" and t["ls"] is None, t)
        ck("BRsetNeon(false) (mã cũ gọi) → vẫn bật", s.js("() => { window.BRsetNeon(false); return document.documentElement.classList.contains('neonrun'); }"))
        s.close()

        print("3. Máy tắt hoạt ảnh / chế độ nhẹ → viền sáng, vệt đứng yên")
        s = Page(b); Page_ref = s.st(); s.close()
        s = Page(b, reduce=True); t = s.st()
        ck("web-3.30: máy tắt hoạt ảnh (Windows tắt Animation effects) → vệt sáng VẪN chạy như máy thường", t["run"] and t["rowAfter"] == Page_ref["rowAfter"], (t["rowAfter"], Page_ref["rowAfter"]))
        s.close()
        s = Page(b, lite="1"); t = s.st()
        ck("chế độ nhẹ: neon bật, vệt đứng yên", t["run"] and t["rowAfter"]["anim"] == "none", t["rowAfter"])
        s.close()

        print("4. Sáng / tiếng Anh / điện thoại")
        s = Page(b, theme="light"); t = s.st()
        ck("chế độ sáng: vẫn bật lớp neonrun cho thẻ máy; web-3.26: thẻ sản phẩm không còn neon", t["run"] and "rgba(0, 150, 215" not in t["rowShadow"] and t["rowAfter"]["anim"] == "none", t["rowShadow"])
        s.page.screenshot(path=os.path.join(SHOTS, "neon-2-sang.png")); s.close()
        s = Page(b, lang="en"); t = s.st()
        ck("tiếng Anh: neon bật, không có chữ 'Running neon' nào", t["run"] and not s.js("() => document.body.innerText.includes('Running neon')"), t)
        s.close()
        s = Page(b, mobile=True); t = s.st()
        ow = s.js("() => [document.documentElement.scrollWidth, innerWidth]")
        ck("điện thoại: neon bật, thanh đầu trang không tràn ngang", t["run"] and ow[0] <= ow[1] + 1, ow)
        s.page.screenshot(path=os.path.join(SHOTS, "neon-3-dien-thoai.png"))
        ck("không có lỗi JS", not s.errors, s.errors); s.close()
        b.close()
    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(1 if FAIL else 0)

main()
