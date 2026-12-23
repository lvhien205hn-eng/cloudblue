# -*- coding: utf-8 -*-
"""Kiểm thử bộ máy pháo hoa dùng chung tet/fx.js + thiệp chúc Tết 2027 + lời chào đầu phiên (#13).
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

DAY_THEMES = {"t08", "t10", "t13", "t14", "t15", "t18", "t21", "t22", "t23", "t24"}
NIGHT_ONLY_STYLES = {"peony", "chrys", "willow", "ring", "heart", "palm", "crossette"}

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
                        "application/json; charset=utf-8" if fp.endswith(".json") else "image/webp"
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

    print("0. Kiểm tĩnh: tệp tet/fx.js tồn tại, TET_VER = '4', nhãn admin #tet-fx đã cập nhật")
    fx_path = os.path.join(TET_DIR, "fx.js")
    ck("Tệp blueroblox-site/tet/fx.js tồn tại", os.path.isfile(fx_path), fx_path)
    ck("index.html đặt TET_VER = \"4\"", 'TET_VER = "4"' in html)
    ck("Nhãn admin #tet-fx khớp nghĩa mới (Pháo hoa & thiệp chúc Tết)", "Pháo hoa &amp; thiệp chúc Tết" in html)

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

        print("2. Tết BẬT (t05) → tải fx.js 1 lần kèm ?v=4, bảng 26 mẫu & ≥10 kiểu, chế độ trang trí chạy, lời chào đầu phiên 1 lần/phiên")
        # 23/12f: lời chào đợi trang yên ≈ 2 giây (không đè lên hộp Nội quy / tin app) → chờ 3,6 giây rồi mới đọc
        s = FxSite(br, html, settings={"tet_on": True, "tet_theme": "t05"}, wait=3600, extra_init_js=RAF_FX_WRAP_JS)
        st = s.js("""() => {
            const amb = document.querySelector('.m3h-win canvas.tt05-amb[data-tet-fx="ambient"]');
            const greet = document.getElementById('tet-greet-banner');
            const styles = window.TetFx ? window.TetFx.STYLES : [];
            const themes = window.TetFx ? window.TetFx.THEMES : {};
            const dayBad = [];
            const dayKeys = ['t08','t10','t13','t14','t15','t18','t21','t22','t23','t24'];
            const nightOnly = ['peony','chrys','willow','ring','heart','palm','crossette'];
            dayKeys.forEach(k => {
              const cfg = themes[k];
              if (!cfg || cfg.styles.some(x => nightOnly.includes(x))) dayBad.push([k, cfg]);
            });
            return {
              hasFx: !!window.TetFx,
              styles,
              themeCount: Object.keys(themes).length,
              dayBad,
              ambOk: !!amb && amb.getAttribute('aria-hidden') === 'true' && getComputedStyle(amb).pointerEvents === 'none',
              fxRaf: window.__FX_RAF,
              greetTxt: greet ? greet.innerText : '',
              greetedFlag: sessionStorage.getItem('cb_tet_greeted')
            };
        }""")
        fx_urls = [u for u in s.tet_full_urls if "/tet/fx.js" in u]
        ck("fx.js chỉ tải 1 lần kèm ?v=4", len(fx_urls) == 1 and "?v=4" in fx_urls[0], fx_urls)
        ck("TetFx có ≥ 10 kiểu (8 kiểu pháo hoa + firecracker + confetti) và đủ 26 mẫu, mẫu ban ngày không bắn pháo hoa đêm",
           st["hasFx"] and len(st["styles"]) >= 10 and "firecracker" in st["styles"] and "confetti" in st["styles"]
           and "crossette" in st["styles"] and "heart" in st["styles"] and "palm" in st["styles"] and "strobe" in st["styles"]
           and st["themeCount"] == 26 and not st["dayBad"], st)
        ck("Chế độ trang trí chạy trong .m3h-win (class tt05-amb, rAF > 0)", st["ambOk"] and st["fxRaf"] > 0, st)
        ck("Lời chào đầu phiên hiện đúng câu « Chúc mừng năm mới 2027 · An khang thịnh vượng »",
           "Chúc mừng năm mới 2027" in st["greetTxt"] and "An khang thịnh vượng" in st["greetTxt"] and st["greetedFlag"] == "1", st)

        # Reload in same session -> greeting MUST NOT appear a second time
        s.page.reload(wait_until="load")
        s.page.wait_for_timeout(3600)
        greet2 = s.js("() => !!document.getElementById('tet-greet-banner')")
        ck("Tải lại trang trong cùng phiên → lời chào đầu phiên không hiện lại", not greet2, greet2)
        s.close()

        print("2b. Khách mới gặp hộp Nội quy → lời chào + pháo hoa KHÔNG đè lên hộp; đồng ý xong mới chào")
        s = FxSite(br, html, settings={"tet_on": True, "tet_theme": "t05", "rules_on": True, "rules_body": "Nội quy thử", "notice_ver": 7}, wait=4200)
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

        print("5. html.lite → không canvas động, 0 rAF, thiệp chúc hiện tĩnh · máy tắt hoạt ảnh Windows (prefers-reduced-motion) → pháo hoa VẪN chạy")
        s = FxSite(br, html, path="/?tet_try=t05&petals=0", lite=True, wait=1400, extra_init_js=RAF_FX_WRAP_JS)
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

        s = FxSite(br, html, path="/?tet_try=t05&petals=0", reduced_motion=True, wait=1400, extra_init_js=RAF_FX_WRAP_JS)
        s.js("() => tetCelebrate('buy')")
        s.page.wait_for_timeout(300)
        r1 = s.js("""() => ({
            amb: document.querySelectorAll('[data-tet-fx="ambient"]').length,
            celCv: !!document.getElementById('tet-cel-cv'),
            bn: !!document.getElementById('tet-cel-banner'),
            fxRaf: window.__FX_RAF
        })""")
        # 23/12k (#16): máy chủ shop tắt « hoạt ảnh Windows » → Chrome báo reduce → trước đây KHÔNG có pháo hoa nào.
        ck("prefers-reduced-motion: pháo hoa trang trí + pháo hoa mừng VẪN chạy, thiệp chúc hiện",
           r1["amb"] == 1 and r1["celCv"] and r1["bn"] and r1["fxRaf"] > 0, r1)
        s.close()

        print("6. Đổi mẫu và tắt Tết → canvas bị gỡ sạch, 0 requestAnimationFrame chạy mồ côi")
        s = FxSite(br, html, path="/?tet_try=t05&petals=0", wait=1400, extra_init_js=RAF_FX_WRAP_JS)
        # Switch theme t05 -> t14
        s.js("() => { TET.preview = 't14'; tetApply(); }")
        s.page.wait_for_timeout(1200)
        sw = s.js("""() => ({
            oldAmb: document.querySelectorAll('canvas.tt05-amb').length,
            newAmb: document.querySelectorAll('canvas.tt14-amb').length,
            totalAmb: document.querySelectorAll('[data-tet-fx="ambient"]').length
        })""")
        ck("Đổi mẫu t05 → t14: gỡ canvas cũ, chỉ còn đúng 1 canvas trang trí mới (tt14-amb)",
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
        s = FxSite(br, html, settings={"tet_on": True, "tet_theme": "t05"}, lang="en", wait=3600)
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
        s = FxSite(br, html, settings={"tet_on": True, "tet_theme": "t05", "tet_fx": False}, wait=3400, extra_init_js=RAF_FX_WRAP_JS)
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
        s = FxSite(br, html, settings={"tet_on": True, "tet_theme": "t05"}, fail_fx=True, wait=1400)
        s.js("() => tetCelebrate('buy')")
        s.page.wait_for_timeout(250)
        fb = s.js("() => ({ hasFx: !!window.TetFx, bn: !!document.getElementById('tet-cel-banner'), cv: !!document.getElementById('tet-cel-cv') })")
        ck("fx.js lỗi 500: 0 pageerror, trang bình thường, tetCelebrate vẫn hiện thiệp + canvas dự phòng",
           not s.errors and not fb["hasFx"] and fb["bn"] and fb["cv"], (fb, s.errors))
        s.close()

        br.close()

    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
