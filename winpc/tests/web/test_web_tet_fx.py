# -*- coding: utf-8 -*-
"""Kiểm thử bộ máy pháo hoa dùng chung tet/fx.js + thiệp chúc Tết 2027 + lời chào đầu phiên (#13 #28).
   3 mẫu (t02 = Tết Dương lịch quốc tế, t03 = Tết Dương lịch Việt Nam, t01 = Tết Âm lịch), TET_VER = "11".
   Playwright + Supabase giả (mượn test_web_bluereal); không gọi ra ngoài.
   python winpc/tests/web/test_web_tet_fx.py [blueroblox-site/index.html]"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_web_bluereal as R  # noqa: E402

HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
SITE_DIR = os.path.dirname(os.path.abspath(HTML))
TET_DIR = os.path.join(SITE_DIR, "tet")
ORIGIN = R.ORIGIN
OK = FAIL = 0

THEMES = ("t01", "t03")

RAF_FX_WRAP_JS = """(() => {
  const _origRaf = window.requestAnimationFrame.bind(window);
  window.__FX_RAF = 0;
  window.__TT_RAF = 0;
  window.requestAnimationFrame = function (cb) {
    const nm = cb && cb.name ? cb.name : '';
    if (/^tetFx/.test(nm)) window.__FX_RAF++;
    if (/^tt\\d+/.test(nm)) window.__TT_RAF++;
    return _origRaf(cb);
  };
})();"""


def find_chrome():
    cands = [
        os.environ.get("CHROME") or "",
        "/usr/bin/google-chrome",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for p in cands:
        if p and os.path.isfile(p):
            return p
    return None


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:500])


class FxSite:
    def __init__(self, br, html, vp=(1366, 768), path="/", settings=None, lang="vi",
                 lite=False, reduced_motion=False, fail_fx=False, wait=1800, extra_init_js=""):
        self.errors = []
        self.tet_reqs = []
        self.tet_full_urls = []
        self.fail_fx = fail_fx
        ctx_kw = {
            "viewport": {"width": vp[0], "height": vp[1]},
            "locale": "en-US" if lang == "en" else "vi-VN",
            "timezone_id": "Asia/Ho_Chi_Minh",
        }
        if reduced_motion:
            ctx_kw["reduced_motion"] = "reduce"
        self.ctx = br.new_context(**ctx_kw)
        db = {
            "settings": [{"id": 1, "data": settings or {}}],
            "product_list": [
                {"id": "p-gpu", "cat": "vps", "name": "VPS GPU BLUE", "price": 360000,
                 "plans": [{"days": 7, "price": 360000}], "features": ["GTX 1080"], "hot": True, "sort": 1, "manual": True, "stock": 5}
            ],
            "products": [],
        }
        ls = {"br_lang": lang, "br_theme": "light", "cb_rules_ok": "1"}
        if lite:
            ls["br_lite"] = "1"
        init_cfg = {"admin": False, "db": db}
        script = (
            f"{extra_init_js};"
            f"window.__FAKE_INIT = {json.dumps(init_cfg)};"
            f"try {{ const o = {json.dumps(ls)}; for (const k in o) localStorage.setItem(k, o[k]); }} catch(e) {{}}"
        )
        self.ctx.add_init_script(script)
        self.page = self.ctx.new_page()
        self.html = html
        self.fake = open(R.FAKE, encoding="utf-8").read()
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append(str(e).splitlines()[0][:240]))
        self.page.goto(ORIGIN + path, wait_until="load")
        self.page.wait_for_timeout(wait)

    def route(self, route):
        u = route.request.url
        base = u.split("#")[0].split("?")[0]
        if base in (ORIGIN + "/", ORIGIN + "/index.html", ORIGIN + "/admin"):
            return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        if "supabase-js" in u:
            return route.fulfill(status=200, content_type="application/javascript", body=self.fake)
        if base.startswith(ORIGIN + "/tet/"):
            self.tet_reqs.append(base)
            self.tet_full_urls.append(u)
            if self.fail_fx and base.endswith("/tet/fx.js"):
                return route.fulfill(status=500, body="simulated fx error")
            rel = base[len(ORIGIN + "/tet/"):]
            fp = os.path.join(TET_DIR, rel.replace("/", os.sep))
            if os.path.isfile(fp):
                ct = "text/css; charset=utf-8" if fp.endswith(".css") else (
                    "application/javascript; charset=utf-8" if fp.endswith(".js") else (
                        "application/json; charset=utf-8" if fp.endswith(".json") else (
                            "image/svg+xml" if fp.endswith(".svg") else "image/webp"
                        )
                    )
                )
                return route.fulfill(status=200, content_type=ct, body=open(fp, "rb").read())
            return route.fulfill(status=404, body="not found")
        return route.fulfill(status=204, body="")

    def js(self, expr, arg=None):
        return self.page.evaluate(expr, arg)

    def close(self):
        self.ctx.close()


def main():
    html = open(HTML, encoding="utf-8").read()
    chrome = find_chrome()

    print("0. Kiểm tĩnh: tệp tet/fx.js tồn tại, TET_VER = '11', nhãn admin #tet-fx đã cập nhật, không prefers-reduced-motion")
    fx_path = os.path.join(TET_DIR, "fx.js")
    ck("Tệp blueroblox-site/tet/fx.js tồn tại", os.path.isfile(fx_path), fx_path)
    ck("index.html đặt TET_VER = \"11\"", 'TET_VER = "11"' in html)
    ck("Nhãn admin #tet-fx khớp nghĩa mới (Pháo hoa & thiệp chúc Tết)", "Pháo hoa &amp; thiệp chúc Tết" in html)
    fx_txt = open(fx_path, encoding="utf-8").read()
    tet_js_s = html.find("/* ---------- 🧧 Giao diện Tết 2027 (TET-V1)")
    tet_js_e = html.find('SUB_HOOK["site:tet"]', tet_js_s)
    tet_js_blk = html[tet_js_s:tet_js_e + 40] if tet_js_s >= 0 and tet_js_e >= 0 else ""
    ck("fx.js và khối Tết trong index.html không chứa prefers-reduced-motion",
       "prefers-reduced-motion" not in fx_txt and "prefers-reduced-motion" not in tet_js_blk)

    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=chrome, args=["--no-sandbox"])

        print("1. Tết TẮT → 0 yêu cầu /tet/, 0 phần tử #tet-*, không tải fx.js")
        s = FxSite(br, html, settings={"tet_on": False})
        st = s.js("""() => ({
            tetIds: [...document.querySelectorAll('[id^="tet-"]')].filter(e => !e.closest('#admin') && !e.closest('[data-sub="tet"]')).map(e => e.id),
            hasFx: !!window.TetFx,
            amb: document.querySelectorAll('[data-tet-fx]').length
        })""")
        ck("Tết tắt: 0 yêu cầu /tet/, 0 phần tử #tet-*, không window.TetFx, 0 lỗi",
           len(s.tet_reqs) == 0 and not st["tetIds"] and not st["hasFx"] and st["amb"] == 0 and not s.errors,
           (s.tet_reqs, st, s.errors))
        s.close()

        print("2. Tết BẬT (t01) → tải fx.js 1 lần kèm ?v=11, bảng 3 mẫu & ≥10 kiểu, chế độ trang trí chạy, lời chào đầu phiên 1 lần/phiên")
        # 23/12f: lời chào đợi trang yên ≈ 2 giây (không đè lên hộp Nội quy / tin app) → chờ 3,6 giây rồi mới đọc
        s = FxSite(br, html, settings={"tet_on": True, "tet_theme": "t01"}, wait=3600, extra_init_js=RAF_FX_WRAP_JS)
        st = s.js("""() => {
            const amb = document.querySelector('.m3h-win canvas.tt01-amb[data-tet-fx="ambient"]');
            const greet = document.getElementById('tet-greet-banner');
            const styles = window.TetFx ? window.TetFx.STYLES : [];
            const themes = window.TetFx ? window.TetFx.THEMES : {};
            const themeKeys = Object.keys(themes).sort();
            return {
              hasFx: !!window.TetFx,
              styles,
              themeCount: themeKeys.length,
              themeKeys,
              ambOk: !!amb && amb.getAttribute('aria-hidden') === 'true' && getComputedStyle(amb).pointerEvents === 'none',
              fxRaf: window.__FX_RAF,
              greetTxt: greet ? greet.innerText : '',
              greetedFlag: sessionStorage.getItem('cb_tet_greeted')
            };
        }""")
        fx_urls = [u for u in s.tet_full_urls if "/tet/fx.js" in u]
        code_urls = [u for u in s.tet_full_urls if "/tet/img/" not in u]
        ck("fx.js chỉ tải 1 lần và mọi yêu cầu /tet/ (css/js/fx.js) đều mang ?v=11",
           len(fx_urls) == 1 and bool(code_urls) and all("?v=11" in u for u in code_urls), code_urls)
        ck("TetFx có ≥ 10 kiểu (8 kiểu pháo hoa + firecracker + confetti) và đúng 3 mẫu {t01, t02, t03}",
           st["hasFx"] and len(st["styles"]) >= 10 and "firecracker" in st["styles"] and "confetti" in st["styles"]
           and "crossette" in st["styles"] and "heart" in st["styles"] and "palm" in st["styles"] and "strobe" in st["styles"]
           and st["themeCount"] == 3 and set(st["themeKeys"]) == {"t01", "t02", "t03"}, st)
        ck("Chế độ trang trí chạy trong .m3h-win (class tt01-amb, rAF > 0)", st["ambOk"] and st["fxRaf"] > 0, st)
        ck("Lời chào đầu phiên hiện đúng câu « Chúc mừng năm mới 2027 · An khang thịnh vượng »",
           "Chúc mừng năm mới 2027" in st["greetTxt"] and "An khang thịnh vượng" in st["greetTxt"] and st["greetedFlag"] == "1", st)

        # Lái trực tiếp firecracker + confetti qua TetFx.playShow (dù bảng THEMES chỉ còn t01/t03)
        direct_ok = s.js("""() => {
            const ok = window.TetFx.playShow({ durationMs: 2200, id: 'tet-direct-cv', styles: ['firecracker', 'confetti'], firecracker: true, confetti: true });
            const cv = document.getElementById('tet-direct-cv');
            window.TetFx.stopShow();
            return ok && !!cv;
        }""")
        ck("Lái trực tiếp TetFx.playShow với styles=['firecracker','confetti'] hoạt động bình thường", direct_ok and not s.errors, (direct_ok, s.errors))

        # Reload in same session -> greeting MUST NOT appear a second time
        s.page.reload(wait_until="load")
        s.page.wait_for_timeout(3600)
        greet2 = s.js("() => !!document.getElementById('tet-greet-banner')")
        ck("Tải lại trang trong cùng phiên → lời chào đầu phiên không hiện lại", not greet2, greet2)
        s.close()

        print("2b. Khách mới gặp hộp Nội quy → lời chào + pháo hoa KHÔNG đè lên hộp; đồng ý xong mới chào")
        s = FxSite(br, html, settings={"tet_on": True, "tet_theme": "t01", "rules_on": True, "rules_body": "Nội quy thử", "notice_ver": 7}, wait=4200)
        w1 = s.js("""() => ({
            dlg: !document.getElementById('noticedlg').hidden,
            greet: !!document.getElementById('tet-greet-banner'),
            cv: !!document.getElementById('tet-greet-cv'),
            flag: sessionStorage.getItem('cb_tet_greeted'),
            amb: document.querySelectorAll('[data-tet-fx="ambient"]').length
        })""")
        ck("Hộp Nội quy đang mở: chưa có lời chào, chưa có pháo hoa chào, chưa ghi cb_tet_greeted (pháo hoa trang trí vẫn chạy)",
           w1["dlg"] and not w1["greet"] and not w1["cv"] and w1["flag"] is None and w1["amb"] == 1, w1)
        s.js("() => { const c = document.getElementById('nt-agree'); c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true })); document.getElementById('nt-ok').click(); }")
        s.page.wait_for_timeout(1000)
        w2 = s.js("() => ({ dlg: !document.getElementById('noticedlg').hidden, greet: !!document.getElementById('tet-greet-banner') })")
        s.page.wait_for_timeout(1900)
        w3 = s.js("""() => ({
            greet: (document.getElementById('tet-greet-banner') || {}).innerText || '',
            flag: sessionStorage.getItem('cb_tet_greeted')
        })""")
        ck("Đồng ý xong: 1 giây đầu chưa chào (đợi trang yên), ≤ 3 giây sau thì lời chào hiện + ghi cb_tet_greeted",
           not w2["dlg"] and not w2["greet"] and "Chúc mừng năm mới 2027" in w3["greet"] and w3["flag"] == "1" and not s.errors, (w2, w3, s.errors))
        s.close()

        print("3. tetCelebrate('buy') → thiệp chúc đầy đủ, câu chúc thuộc danh sách ≥16 câu, gọi 2 lần không trùng, đóng ngay khi bấm ✕ / chạm, tự đóng ~8s")
        s = FxSite(br, html, path="/?tet_try=t01&petals=0", wait=1400)
        s.js("() => tetCelebrate('buy')")
        s.page.wait_for_timeout(250)
        b1 = s.js("""() => {
            const el = document.getElementById('tet-cel-banner');
            const wish = el ? (el.querySelector('.tet-cel-wish') || {}).innerText || '' : '';
            const allVi = (window.TET_WISHES || []).map(x => x[0]);
            return {
              role: el ? el.getAttribute('role') : '',
              txt: el ? el.innerText : '',
              wish,
              inList: allVi.includes(wish),
              listLen: allVi.length,
              cv: !!document.getElementById('tet-cel-cv')
            };
        }""")
        ck("tetCelebrate('buy') hiện thiệp role=status, tiêu đề + cảm ơn + câu chúc thuộc danh sách ≥16 câu + pháo hoa",
           b1["role"] == "status" and "Chúc mừng năm mới 2027" in b1["txt"]
           and "Cảm ơn bạn đã mua hàng tại CloudBlue" in b1["txt"]
           and b1["listLen"] >= 16 and b1["inList"] and b1["cv"], b1)

        s.js("() => tetCelebrate('buy')")
        s.page.wait_for_timeout(200)
        b2_wish = s.js("() => (document.querySelector('#tet-cel-banner .tet-cel-wish') || {}).innerText || ''")
        ck("Gọi tetCelebrate('buy') 2 lần liền → câu chúc không trùng nhau", bool(b2_wish) and b2_wish != b1["wish"], (b1["wish"], b2_wish))

        # Close via X button
        s.page.click("#tet-cel-x")
        s.page.wait_for_timeout(150)
        closed_x = s.js("() => !document.getElementById('tet-cel-banner') && !document.getElementById('tet-cel-cv')")
        ck("Bấm nút ✕ đóng ngay cả thiệp và pháo hoa", closed_x)

        # Close via tap anywhere
        s.js("() => tetCelebrate('buy')")
        s.page.wait_for_timeout(220)
        s.page.mouse.click(20, 20)
        s.page.wait_for_timeout(150)
        closed_tap = s.js("() => !document.getElementById('tet-cel-banner')")
        ck("Chạm bất kỳ ngoài thiệp đóng ngay không chặn thao tác", closed_tap)

        # Auto-close after ~8s
        s.js("() => tetCelebrate('buy')")
        s.page.wait_for_timeout(250)
        still_on = s.js("() => !!document.getElementById('tet-cel-banner') && !!document.getElementById('tet-cel-cv')")
        s.page.wait_for_timeout(8200)
        auto_off = s.js("() => !document.getElementById('tet-cel-banner') && !document.getElementById('tet-cel-cv')")
        ck("Thiệp và pháo hoa tự đóng sau ~8 giây", still_on and auto_off, (still_on, auto_off))
        s.close()

        print("4. tetCelebrate('topup', 250000) → hiện đúng số tiền +250.000đ + câu chúc")
        s = FxSite(br, html, path="/?tet_try=t01&petals=0", wait=1200)
        s.js("() => tetCelebrate('topup', 250000)")
        s.page.wait_for_timeout(250)
        t1 = s.js("() => ({ txt: (document.getElementById('tet-cel-banner') || {}).innerText || '', cv: !!document.getElementById('tet-cel-cv') })")
        ck("topup hiện 'Nạp thành công +250.000đ' + tiêu đề + canvas",
           "Chúc mừng năm mới 2027" in t1["txt"] and "Nạp thành công +250.000đ" in t1["txt"] and t1["cv"], t1)
        s.close()

        print("5. html.lite → không canvas động, 0 rAF, thiệp chúc hiện tĩnh · máy tắt hoạt ảnh Windows (prefers-reduced-motion) → T01 & T03 pháo hoa + hoa rơi VẪN chạy")
        s = FxSite(br, html, path="/?tet_try=t01&petals=0", lite=True, wait=1400, extra_init_js=RAF_FX_WRAP_JS)
        s.js("() => tetCelebrate('buy')")
        s.page.wait_for_timeout(300)
        l1 = s.js("""() => ({
            amb: document.querySelectorAll('[data-tet-fx="ambient"]').length,
            celCv: !!document.getElementById('tet-cel-cv'),
            bn: !!document.getElementById('tet-cel-banner'),
            anim: getComputedStyle(document.getElementById('tet-cel-banner')).animationName,
            fxRaf: window.__FX_RAF
        })""")
        ck("html.lite: không canvas trang trí, không canvas pháo hoa, 0 fx rAF, thiệp chúc hiện tĩnh",
           l1["amb"] == 0 and not l1["celCv"] and l1["bn"] and l1["anim"] == "none" and l1["fxRaf"] == 0, l1)
        s.close()

        rm_bad = []
        for k in THEMES:
            s = FxSite(br, html, path=f"/?tet_try={k}&petals=1", reduced_motion=True, wait=1400, extra_init_js=RAF_FX_WRAP_JS)
            s.js("() => tetCelebrate('buy')")
            s.page.wait_for_timeout(300)
            r1 = s.js("""() => ({
                amb: document.querySelectorAll('[data-tet-fx="ambient"]').length,
                petal: !!document.getElementById('tet-petalfall'),
                celCv: !!document.getElementById('tet-cel-cv'),
                bn: !!document.getElementById('tet-cel-banner'),
                fxRaf: window.__FX_RAF
            })""")
            if not (r1["amb"] == 1 and r1["petal"] and r1["celCv"] and r1["bn"] and r1["fxRaf"] > 0):
                rm_bad.append((k, r1))
            s.close()
        # 23/12k (#16): máy chủ shop tắt « hoạt ảnh Windows » → Chrome báo reduce → trước đây KHÔNG có pháo hoa nào.
        ck("prefers-reduced-motion (cả T01 và T03): pháo hoa trang trí + pháo hoa mừng + hoa rơi VẪN chạy, thiệp chúc hiện",
           not rm_bad, rm_bad)

        print("6. Đổi mẫu (t01 → t03) và tắt Tết → canvas bị gỡ sạch, 0 requestAnimationFrame chạy mồ côi")
        s = FxSite(br, html, path="/?tet_try=t01&petals=0", wait=1400, extra_init_js=RAF_FX_WRAP_JS)
        # Switch theme t01 -> t03
        s.js("() => { TET.preview = 't03'; tetApply(); }")
        s.page.wait_for_timeout(1200)
        sw = s.js("""() => ({
            oldAmb: document.querySelectorAll('canvas.tt01-amb').length,
            newAmb: document.querySelectorAll('canvas.tt03-amb').length,
            totalAmb: document.querySelectorAll('[data-tet-fx="ambient"]').length
        })""")
        ck("Đổi mẫu t01 → t03: gỡ canvas cũ, chỉ còn đúng 1 canvas trang trí mới (tt03-amb)",
           sw["oldAmb"] == 0 and sw["newAmb"] == 1 and sw["totalAmb"] == 1, sw)

        # Turn off preview
        s.page.click("#tet-trybar button")
        s.page.wait_for_timeout(200)
        s.js("() => { window.__FX_RAF = 0; window.__TT_RAF = 0; }")
        s.page.wait_for_timeout(1200)
        off = s.js("""() => ({
            amb: document.querySelectorAll('[data-tet-fx]').length,
            tetIds: [...document.querySelectorAll('[id^="tet-"]')].filter(e => !e.closest('#admin') && !e.closest('[data-sub="tet"]')).map(e => e.id),
            fxRaf: window.__FX_RAF,
            ttRaf: window.__TT_RAF
        })""")
        ck("Tắt xem thử: gỡ sạch mọi canvas / #tet-*, 0 rAF trong 1,2 giây sau đó",
           off["amb"] == 0 and not off["tetIds"] and off["fxRaf"] == 0 and off["ttRaf"] == 0, off)
        s.close()

        print("7. Bản tiếng Anh (br_lang='en') → thiệp chúc + lời chào + câu chúc tiếng Anh")
        s = FxSite(br, html, settings={"tet_on": True, "tet_theme": "t01"}, lang="en", wait=3600)
        greet_en = s.js("() => (document.getElementById('tet-greet-banner') || {}).innerText || ''")
        s.js("() => tetCelebrate('buy')")
        s.page.wait_for_timeout(220)
        buy_en = s.js("""() => {
            const el = document.getElementById('tet-cel-banner');
            const wish = el ? (el.querySelector('.tet-cel-wish') || {}).innerText || '' : '';
            const allEn = (window.TET_WISHES || []).map(x => x[1]);
            return { txt: el ? el.innerText : '', wish, inEn: allEn.includes(wish) };
        }""")
        s.js("() => tetCelebrate('topup', 150000)")
        s.page.wait_for_timeout(200)
        top_en = s.js("() => (document.getElementById('tet-cel-banner') || {}).innerText || ''")
        ck("Tiếng Anh: lời chào + thiệp mua hàng + thiệp nạp tiền + câu chúc đều đúng tiếng Anh",
           "Happy New Year 2027" in greet_en and "Happy New Year 2027" in buy_en["txt"]
           and "Thank you for shopping at CloudBlue" in buy_en["txt"] and buy_en["inEn"]
           and "Top-up successful +150.000đ" in top_en, (greet_en, buy_en, top_en))
        s.close()

        print("8. SITE.tet_fx = false → không pháo hoa trang trí, không lời chào, không thiệp chúc")
        s = FxSite(br, html, settings={"tet_on": True, "tet_theme": "t01", "tet_fx": False}, wait=3400, extra_init_js=RAF_FX_WRAP_JS)
        s.js("() => { tetCelebrate('buy'); tetCelebrate('topup', 100000); }")
        s.page.wait_for_timeout(250)
        fx_off = s.js("""() => ({
            amb: document.querySelectorAll('[data-tet-fx]').length,
            greet: !!document.getElementById('tet-greet-banner'),
            cel: !!document.getElementById('tet-cel-banner'),
            cv: !!document.getElementById('tet-cel-cv'),
            fxRaf: window.__FX_RAF
        })""")
        ck("tet_fx=false: không gì hiện, 0 fx rAF",
           fx_off["amb"] == 0 and not fx_off["greet"] and not fx_off["cel"] and not fx_off["cv"] and fx_off["fxRaf"] == 0, fx_off)
        s.close()

        print("9. fx.js tải lỗi (500) → im lặng, không lỗi trang, tetCelebrate rơi về cách hiện cũ")
        s = FxSite(br, html, settings={"tet_on": True, "tet_theme": "t01"}, fail_fx=True, wait=1400)
        s.js("() => tetCelebrate('buy')")
        s.page.wait_for_timeout(250)
        fb = s.js("() => ({ hasFx: !!window.TetFx, bn: !!document.getElementById('tet-cel-banner'), cv: !!document.getElementById('tet-cel-cv') })")
        ck("fx.js lỗi 500: 0 pageerror, trang bình thường, tetCelebrate vẫn hiện thiệp + canvas dự phòng",
           not s.errors and not fb["hasFx"] and fb["bn"] and fb["cv"], (fb, s.errors))
        s.close()

        print("10. Pháo hoa góc toàn trang (PAGE engine)")
        p10_errors = []
        PAGE_RAF_WRAP = RAF_FX_WRAP_JS + """
(() => {
  const _orig2 = window.requestAnimationFrame.bind(window);
  window.__PAGE_RAF = 0;
  window.requestAnimationFrame = function (cb) {
    if (cb && cb.name === 'tetFxPageTick') window.__PAGE_RAF++;
    return _orig2(cb);
  };
})();"""

        # 10.1 - 10.5: /?tet_try=t03 at 1366x768
        s = FxSite(br, html, vp=(1366, 768), path="/?tet_try=t03", wait=1200, extra_init_js=PAGE_RAF_WRAP)
        p1 = s.js("""() => {
            const cvs = [...document.querySelectorAll('canvas#tet-page-cv[data-tet-fx="page"]')];
            const cv = cvs[0];
            const cs = cv ? getComputedStyle(cv) : null;
            const pts = [[4, 4], [innerWidth - 5, 4], [4, innerHeight - 5], [innerWidth - 5, innerHeight - 5]];
            const hits = pts.map(([x, y]) => document.elementFromPoint(x, y) === cv);
            return {
              cnt: cvs.length,
              pos: cs ? cs.position : '',
              pe: cs ? cs.pointerEvents : '',
              zi: cs ? cs.zIndex : '',
              anyHit: hits.some(Boolean)
            };
        }""")
        ck("10.1 /?tet_try=t03 (1366×768): đúng 1 canvas#tet-page-cv[data-tet-fx=page], fixed, pointer-events:none, z-index:39, 4 góc không trúng canvas",
           p1["cnt"] == 1 and p1["pos"] == "fixed" and p1["pe"] == "none" and p1["zi"] == "39" and not p1["anyHit"], p1)

        # Sample up to 5s (total ~6.2s) for opening + both halves painted + light luminance
        both_halves = False
        lum_samples = []
        last_info = None
        for _ in range(20):
            st = s.js("""() => {
                const info = window.TetFx && window.TetFx.pageInfo ? window.TetFx.pageInfo() : null;
                const cv = document.getElementById('tet-page-cv');
                let lPix = 0, rPix = 0, lumSum = 0, lumCnt = 0;
                if (cv && cv.width > 0 && cv.height > 0) {
                  const ctx = cv.getContext('2d');
                  const d = ctx.getImageData(0, 0, cv.width, cv.height).data;
                  const hw = cv.width >> 1;
                  for (let y = 0; y < cv.height; y += 2) {
                    const row = y * cv.width;
                    for (let x = 0; x < cv.width; x += 2) {
                      const idx = (row + x) * 4;
                      const a = d[idx + 3];
                      if (a > 24) {
                        if (x < hw) lPix++; else rPix++;
                        lumSum += (0.2126 * d[idx] + 0.7152 * d[idx + 1] + 0.0722 * d[idx + 2]) / 255;
                        lumCnt++;
                      }
                    }
                  }
                }
                return { info, lPix, rPix, avgLum: lumCnt ? lumSum / lumCnt : null, lumCnt };
            }""")
            last_info = st["info"]
            if st["lPix"] > 0 and st["rPix"] > 0:
                both_halves = True
            if st["lumCnt"] >= 20 and st["avgLum"] is not None:
                lum_samples.append(st["avgLum"])
            if both_halves and last_info and last_info.get("n", 0) >= 3 and len(lum_samples) >= 2:
                break
            s.page.wait_for_timeout(250)

        last_arr = (last_info or {}).get("last") or []
        w_cur = (last_info or {}).get("w") or 1366
        h_cur = (last_info or {}).get("h") or 768
        p2_ok = bool(last_arr) and all(
            (it["sx"] < 0 or it["sx"] > w_cur) and it["sy"] > h_cur
            and (it["tx"] <= w_cur * 0.32 or it["tx"] >= w_cur * 0.68)
            and it["ty"] <= h_cur * 0.52
            for it in last_arr
        )
        ck("10.2 Mở màn: pageInfo().last xuất phát ngoài góc dưới (sx<0 hoặc >w, sy>h), tx ≤32% hoặc ≥68%, ty ≤52%",
           p2_ok, (last_info, last_arr))

        ck("10.3 Trong 6 giây: pageInfo().n >= 3 và cả nửa trái + phải canvas có điểm ảnh không trong suốt",
           bool(last_info) and last_info.get("n", 0) >= 3 and both_halves, (last_info, both_halves))

        avg_lum = sum(lum_samples) / len(lum_samples) if lum_samples else 1.0
        day_light = bool(last_info and last_info.get("day") is True)
        s.js("() => document.documentElement.setAttribute('data-theme', 'dark')")
        s.page.wait_for_timeout(120)
        day_dark = s.js("() => window.TetFx.pageInfo().day")
        s.js("() => document.documentElement.setAttribute('data-theme', 'light')")
        ck("10.4 Giao diện Sáng: day===true & độ sáng trung bình điểm ảnh < 0.80; đổi sang Tối → day===false",
           day_light and avg_lum < 0.80 and day_dark is False, (day_light, round(avg_lum, 3), day_dark))

        # 10.5 Modal pause
        s.js("() => { if (window.TetFx) window.TetFx.stopShow(); const g = document.getElementById('tet-greet-banner'); if (g) g.remove(); const m = document.querySelector('.modal'); if (m) { m.hidden = false; window.__TEST_MODAL = m; } }")
        n_before = s.js("() => window.TetFx.pageInfo().n")
        s.page.wait_for_timeout(3600)
        s.js("() => { window.__PAGE_RAF = 0; }")
        s.page.wait_for_timeout(500)
        m_mid = s.js("""() => ({
            n: window.TetFx.pageInfo().n,
            parts: window.TetFx.pageInfo().parts,
            pageRaf: window.__PAGE_RAF,
            active: window.TetFx.activeCount(),
            hasAmb: !!document.querySelector('[data-tet-fx="ambient"]')
        })""")
        s.js("() => { if (window.__TEST_MODAL) window.__TEST_MODAL.hidden = true; }")
        resumed = False
        for _ in range(24):
            s.page.wait_for_timeout(250)
            if s.js("() => window.TetFx.pageInfo().n") > m_mid["n"]:
                resumed = True
                break
        n_after = s.js("() => window.TetFx.pageInfo().n")
        ck("10.5 Mở .modal → 4s liền n không tăng & vòng rAF lớp trang dừng; đóng lại → n tăng tiếp",
           m_mid["n"] == n_before and m_mid["pageRaf"] == 0 and m_mid["active"] <= (1 if m_mid["hasAmb"] else 0) and resumed,
           (n_before, m_mid, n_after, resumed))
        p10_errors += s.errors
        s.close()

        # 10.6 lite / tet_fx=false / admin / Tet off
        s_lite = FxSite(br, html, path="/?tet_try=t03", lite=True, wait=1400, extra_init_js=RAF_FX_WRAP_JS)
        c_lite = s_lite.js("() => ({ cv: document.querySelectorAll('[data-tet-fx=\"page\"]').length, raf: window.__FX_RAF })")
        p10_errors += s_lite.errors
        s_lite.close()

        s_nofx = FxSite(br, html, settings={"tet_on": True, "tet_theme": "t03", "tet_fx": False}, wait=1400)
        c_nofx = s_nofx.js("() => document.querySelectorAll('[data-tet-fx=\"page\"]').length")
        p10_errors += s_nofx.errors
        s_nofx.close()

        s_adm = FxSite(br, html, path="/admin", settings={"tet_on": True, "tet_theme": "t03"}, wait=1400)
        c_adm = s_adm.js("() => document.querySelectorAll('[data-tet-fx=\"page\"]').length")
        p10_errors += s_adm.errors
        s_adm.close()

        s_off = FxSite(br, html, settings={"tet_on": False}, wait=1200)
        c_off = (s_off.js("() => document.querySelectorAll('[data-tet-fx=\"page\"]').length"), len(s_off.tet_reqs))
        p10_errors += s_off.errors
        s_off.close()
        ck("10.6 html.lite (0 canvas, 0 __FX_RAF) · tet_fx=false · /admin · Tết tắt (0 canvas, 0 /tet/)",
           c_lite["cv"] == 0 and c_lite["raf"] == 0 and c_nofx == 0 and c_adm == 0 and c_off == (0, 0),
           (c_lite, c_nofx, c_adm, c_off))

        # 10.7 Switch theme t01 -> t03 & turn off preview
        s = FxSite(br, html, path="/?tet_try=t01&petals=0", wait=1400, extra_init_js=RAF_FX_WRAP_JS)
        s.js("() => { TET.preview = 't03'; tetApply(); }")
        s.page.wait_for_timeout(1200)
        sw_cnt = s.js("() => document.querySelectorAll('canvas#tet-page-cv[data-tet-fx=\"page\"]').length")
        s.page.click("#tet-trybar button")
        s.page.wait_for_timeout(200)
        s.js("() => { window.__FX_RAF = 0; }")
        s.page.wait_for_timeout(1200)
        sw_off = s.js("() => ({ cv: document.querySelectorAll('[data-tet-fx=\"page\"]').length, act: window.TetFx ? window.TetFx.activeCount() : -1, raf: window.__FX_RAF })")
        ck("10.7 Đổi mẫu t01→t03 còn đúng 1 canvas trang; tắt xem thử → gỡ sạch, activeCount===0, __FX_RAF không tăng",
           sw_cnt == 1 and sw_off["cv"] == 0 and sw_off["act"] == 0 and sw_off["raf"] == 0, (sw_cnt, sw_off))
        p10_errors += s.errors
        s.close()

        # 10.8 Mobile 390x844
        s = FxSite(br, html, vp=(390, 844), path="/?tet_try=t03", wait=1600)
        mob_max_parts = 0
        mob_last = []
        for _ in range(8):
            mi = s.js("() => ({ cv: document.querySelectorAll('canvas#tet-page-cv[data-tet-fx=\"page\"]').length, sw: document.documentElement.scrollWidth, iw: innerWidth, info: window.TetFx.pageInfo() })")
            if mi["info"]["parts"] > mob_max_parts:
                mob_max_parts = mi["info"]["parts"]
            if mi["info"]["last"]:
                mob_last = mi["info"]["last"]
            s.page.wait_for_timeout(250)
        mob_tx_ok = bool(mob_last) and all(
            (0.12 * 390 <= it["tx"] <= 0.26 * 390) or (0.74 * 390 <= it["tx"] <= 0.88 * 390)
            for it in mob_last
        )
        ck("10.8 Điện thoại 390×844: có canvas trang, không tràn ngang, parts ≤ 220, tx trong 12–26% hoặc 74–88%",
           mi["cv"] == 1 and mi["sw"] <= mi["iw"] and mob_max_parts <= 220 and mob_tx_ok,
           (mi["cv"], mi["sw"], mi["iw"], mob_max_parts, mob_last))
        p10_errors += s.errors
        s.close()

        # 10.9 reduced_motion="reduce" (both t01 and t03)
        rm_page_bad = []
        for k in THEMES:
            s = FxSite(br, html, path=f"/?tet_try={k}&petals=1", reduced_motion=True, wait=1600)
            rm_cv = s.js("() => document.querySelectorAll('canvas#tet-page-cv[data-tet-fx=\"page\"]').length")
            rm_pt = s.js("() => !!document.getElementById('tet-petalfall')")
            rm_n1 = s.js("() => window.TetFx.pageInfo().n")
            s.page.wait_for_timeout(1500)
            rm_n2 = s.js("() => window.TetFx.pageInfo().n")
            if not (rm_cv == 1 and rm_pt and rm_n1 >= 1 and rm_n2 > rm_n1):
                rm_page_bad.append((k, rm_cv, rm_pt, rm_n1, rm_n2))
            p10_errors += s.errors
            s.close()
        ck("10.9 reduced_motion='reduce' (T01 & T03) → canvas trang + hoa rơi VẪN chạy và n tăng",
           not rm_page_bad, rm_page_bad)

        # 10.10 Deleted/removed preview keys (petals, t12, t04) -> blocked, no page canvas, no /tet/ requests
        inv_page_bad = []
        for bad_q in ("petals", "t12", "t04"):
            s = FxSite(br, html, path=f"/?tet_try={bad_q}", wait=1200)
            pt_st = s.js("() => ({ pageCv: document.querySelectorAll('[data-tet-fx=\"page\"]').length, petal: !!document.getElementById('tet-petalfall'), ss: sessionStorage.getItem('cb_tet_try') })")
            if pt_st["pageCv"] != 0 or pt_st["petal"] or pt_st["ss"] is not None or s.tet_reqs:
                inv_page_bad.append((bad_q, pt_st, s.tet_reqs))
            p10_errors += s.errors
            s.close()
        ck("10.10 ?tet_try=petals / t12 / t04 → không canvas trang, không #tet-petalfall, 0 gọi /tet/, gỡ cb_tet_try",
           not inv_page_bad, inv_page_bad)

        # 10.11 0 pageerror throughout section 10
        ck("10.11 Suốt mục 10: 0 pageerror", len(p10_errors) == 0, p10_errors)

        br.close()

    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
