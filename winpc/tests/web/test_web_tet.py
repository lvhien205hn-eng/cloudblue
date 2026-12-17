# -*- coding: utf-8 -*-
"""Kiểm thử giao diện Tết 2027 (#236 + #238): công tắc Tết, ưu tiên hơn Noel, hoa rơi, tetCelebrate,
   36 mẫu t01–t36 (không lỗi, không tràn ngang 390px), admin subtab 🧧 Tết và 🧧 Lì xì may mắn.
   Playwright + Supabase giả (mượn test_web_bluereal); không gọi ra ngoài.
   python winpc/tests/web/test_web_tet.py [blueroblox-site/index.html]"""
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
NOEL_DIR = os.path.join(SITE_DIR, "noel")
ORIGIN = R.ORIGIN
OK = FAIL = 0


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


class Site:
    def __init__(self, br, html, vp=(1320, 820), path="/", settings=None, admin=False, guest=False, rpc_js="", lite=False, wait=1800):
        self.errors = []
        self.tet_reqs = []
        self.ctx = br.new_context(viewport={"width": vp[0], "height": vp[1]}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        db = {
            "settings": [{"id": 1, "data": settings or {}}],
            "product_list": [
                {"id": "p-gpu", "cat": "vps", "name": "VPS GPU BLUE", "price": 360000,
                 "plans": [{"days": 7, "price": 360000}], "features": ["GTX 1080"], "hot": True, "sort": 1, "manual": True, "stock": 5}
            ],
            "products": [],
        }
        ls = {"br_lang": "vi", "br_theme": "light", "cb_rules_ok": "1"}
        if lite:
            ls["br_lite"] = "1"
        init_cfg = {"admin": None if guest else admin, "db": db}
        script = (
            f"window.__FAKE_INIT = {json.dumps(init_cfg)};"
            f"{rpc_js};"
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
        if base.startswith(ORIGIN + "/noel/"):
            rel = base[len(ORIGIN + "/noel/"):]
            fp = os.path.join(NOEL_DIR, rel.replace("/", os.sep))
            if os.path.isfile(fp):
                ct = "text/css; charset=utf-8" if fp.endswith(".css") else (
                    "application/javascript; charset=utf-8" if fp.endswith(".js") else "application/json; charset=utf-8"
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
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=chrome, args=["--no-sandbox"])

        print("1. Tết TẮT → không class tt*, không #tet-petalfall, không tải /tet/")
        s = Site(br, html, settings={"tet_on": False})
        st = s.js("""() => ({
            cls: [...document.documentElement.classList].filter(c => /^tt\\d+$/.test(c)),
            cv: !!document.getElementById('tet-petalfall'),
            bar: !!document.getElementById('tet-trybar')
        })""")
        ck("Tết tắt: không tt*, không #tet-petalfall, không gọi /tet/", not st["cls"] and not st["cv"] and not st["bar"] and len(s.tet_reqs) == 0, (st, s.tet_reqs))
        ck("Tết tắt: không lỗi JS", not s.errors, s.errors)
        s.close()

        print("2. Xem thử ?tet_try=t05 → có tt05 + hoa rơi + thanh xem thử, bấm tắt → gỡ sạch")
        s = Site(br, html, path="/?tet_try=t05&petals=1", wait=2200)
        st1 = s.js("""() => ({
            on: document.documentElement.classList.contains('tt05'),
            cv: !!document.getElementById('tet-petalfall'),
            bar: !!document.getElementById('tet-trybar'),
            deco: document.querySelectorAll('.tt05-layer').length
        })""")
        ck("?tet_try=t05: có class tt05, #tet-petalfall, #tet-trybar và trang trí", st1["on"] and st1["cv"] and st1["bar"] and st1["deco"] >= 1, st1)
        s.page.click("#tet-trybar button")
        s.page.wait_for_timeout(500)
        st2 = s.js("""() => ({
            cls: [...document.documentElement.classList].filter(c => /^tt\\d+$/.test(c)),
            cv: !!document.getElementById('tet-petalfall'),
            bar: !!document.getElementById('tet-trybar'),
            deco: document.querySelectorAll('[class^="tt05-"],[class*=" tt05-"]').length
        })""")
        ck("Bấm tắt xem thử → gỡ sạch class, canvas, thanh xem thử và phần tử trang trí", not st2["cls"] and not st2["cv"] and not st2["bar"] and st2["deco"] == 0, st2)
        s.close()

        print("3. Tết ưu tiên hơn Noel (SITE.tet_on + xmas_on cùng bật)")
        s = Site(br, html, settings={"tet_on": True, "tet_theme": "t01", "xmas_on": True, "xmas_theme": "n69"}, wait=2400)
        st = s.js("""() => ({
            tt01: document.documentElement.classList.contains('tt01'),
            nn69: document.documentElement.classList.contains('nn69'),
            snow: !!document.getElementById('noel-snowfall'),
            petal: !!document.getElementById('tet-petalfall')
        })""")
        ck("Tết + Noel cùng bật → chỉ hiện Tết (tt01 + hoa rơi), ẩn Noel (không nn69, không tuyết)", st["tt01"] and st["petal"] and not st["nn69"] and not st["snow"], st)
        s.close()

        print("4. Admin: subtab 🧧 Tết có đủ 37 mẫu (petals + t01..t36) + mục Lì xì")
        adm_rpc = """window.__FAKE_HOOK = {
          admin_tet_lixi_get: () => ({
            cfg: { on: true, season: '2027', starts_at: null, ends_at: null, days: 7, max_vnd: 50000,
                   scopes: ['cp_new','cp_renew','cp_upgrade','vps_new','vps_renew'], need_topup: 0,
                   prizes: [{pct:40,rate:5},{pct:35,rate:10},{pct:30,rate:15},{pct:25,rate:20},{pct:20,rate:25}] },
            stats: { total: 12, won: 9, lost: 3, used: 4, by_pct: [{pct:30,won:4,used:2}] },
            recent: [{ username: 'khach01', slot: 2, pct: 30, code: 'TET30ABCD1234', used: true, created_at: new Date().toISOString() }]
          })
        }"""
        s = Site(br, html, path="/admin", admin=True, rpc_js=adm_rpc, wait=2200)
        s.js("() => { const b = document.querySelector('#adm-tabs button[data-tab=\"site\"]'); if (b) b.click(); }")
        s.page.wait_for_timeout(400)
        s.js("() => { const b = document.querySelector('#pane-site .subtabs button[data-sub=\"tet\"]'); if (b) b.click(); }")
        s.page.wait_for_timeout(900)
        adm = s.js("""() => ({
            tab: !!document.querySelector('#pane-site .subtabs button[data-sub="tet"]'),
            opts: [...document.querySelectorAll('#tet-theme option')].map(o => o.value),
            prizes: document.querySelectorAll('#tlxa-prizes tr').length,
            sum: (document.getElementById('tlxa-sum') || {}).innerText || '',
            recent: document.querySelectorAll('#tlxa-recent tr').length
        })""")
        ck("Admin có subtab 🧧 Tết, #tet-theme đủ 37 mẫu (petals + t01..t36) và bảng giải Lì xì",
           adm["tab"] and len(adm["opts"]) == 37 and "petals" in adm["opts"] and "t36" in adm["opts"] and adm["prizes"] == 5 and "75%" in adm["sum"], adm)
        s.close()

        print("5. 🧧 Lì xì may mắn: LIXI_OFF / NEED_LOGIN / trúng / trượt / đã mở")
        # 5a. LIXI_OFF
        s = Site(br, html, rpc_js="window.__FAKE_HOOK={tet_lixi_status:()=>({on:false,slots:6,lo:20,hi:40,opened:false,result:null})}", wait=1600)
        ck("LIXI_OFF → không hiện nút #tet-lixi-fab", not s.js("() => !!document.getElementById('tet-lixi-fab')"))
        s.close()
        s = Site(br, html, settings={"tet_lixi_v": 103, "tet_lixi_on": False}, rpc_js="window.__FAKE_HOOK={tet_lixi_status:()=>({on:true,slots:6,lo:20,hi:40,opened:false,result:null})}", wait=1600)
        ck("tet_lixi_on = false → web không hỏi tet_lixi_status, không hiện nút lì xì", not s.js("() => !!document.getElementById('tet-lixi-fab')"))
        s.close()

        # 5b. Guest (NEED_LOGIN)
        s = Site(br, html, guest=True, settings={"tet_lixi_v": 103, "tet_lixi_on": True}, rpc_js="window.__FAKE_HOOK={tet_lixi_status:()=>({on:true,slots:6,lo:20,hi:40,opened:false,result:null})}", wait=1600)
        s.js("() => { const f = document.getElementById('tet-lixi-fab'); if (f) f.click(); }")
        s.page.wait_for_timeout(300)
        g_st = s.js("() => ({ fab: !!document.getElementById('tet-lixi-fab'), envs: document.querySelectorAll('#tetlixidlg .tlx-env').length, loginBtn: !!document.getElementById('tlx-login') })")
        ck("Khách chưa đăng nhập → hiện FAB, mở hộp đủ 6 bao + nút Đăng nhập để mở lì xì", g_st["fab"] and g_st["envs"] == 6 and g_st["loginBtn"], g_st)
        s.close()

        # 5c. Trúng mã
        win_rpc = """window.__FAKE_HOOK={
          tet_lixi_status:()=>({on:true,slots:6,lo:20,hi:40,opened:false,result:null}),
          tet_lixi_open:(a)=>({ok:true,slot:a.p_slot,pct:35,code:'TET35LUCKY777',expires_at:'2027-02-20T12:00:00Z',none:false})
        }"""
        s = Site(br, html, settings={"tet_lixi_v": 103, "tet_lixi_on": True}, rpc_js=win_rpc, wait=1600)
        s.js("() => { document.querySelectorAll('.modal').forEach(m => m.hidden = true); document.getElementById('tet-lixi-fab').click(); }")
        s.page.wait_for_timeout(300)
        s.page.click('#tetlixidlg .tlx-env[data-slot="2"]')
        s.page.wait_for_timeout(1200)
        w_txt = s.js("() => (document.getElementById('tetlixidlg') || {}).innerText || ''")
        ck("Lì xì trúng → hiện −35%, mã TET35LUCKY777 và nút Sao chép", "−35%" in w_txt and "TET35LUCKY777" in w_txt and "Sao chép" in w_txt, w_txt)
        s.close()

        # 5d. Trượt (Chúc may mắn)
        lose_rpc = """window.__FAKE_HOOK={
          tet_lixi_status:()=>({on:true,slots:6,lo:20,hi:40,opened:false,result:null}),
          tet_lixi_open:(a)=>({ok:true,slot:4,pct:null,code:null,expires_at:null,none:true})
        }"""
        s = Site(br, html, settings={"tet_lixi_v": 103, "tet_lixi_on": True}, rpc_js=lose_rpc, wait=1600)
        s.js("() => { document.querySelectorAll('.modal').forEach(m => m.hidden = true); document.getElementById('tet-lixi-fab').click(); }")
        s.page.wait_for_timeout(300)
        s.page.click('#tetlixidlg .tlx-env[data-slot="4"]')
        s.page.wait_for_timeout(1200)
        l_txt = s.js("() => (document.getElementById('tetlixidlg') || {}).innerText || ''")
        ck("Lì xì trượt → hiện lời chúc An Khang Thịnh Vượng, không có mã", "An Khang Thịnh Vượng" in l_txt and "Sao chép" not in l_txt, l_txt)
        s.close()

        # 5e. Đã mở trước đó → hiện thẳng kết quả cũ
        old_rpc = """window.__FAKE_HOOK={
          tet_lixi_status:()=>({on:true,slots:6,lo:20,hi:40,opened:true,result:{slot:1,pct:40,code:'TET40OLD8888',expires_at:'2027-02-25T12:00:00Z',used:false,none:false}})
        }"""
        s = Site(br, html, settings={"tet_lixi_v": 103, "tet_lixi_on": True}, rpc_js=old_rpc, wait=1600)
        s.js("() => { document.querySelectorAll('.modal').forEach(m => m.hidden = true); document.getElementById('tet-lixi-fab').click(); }")
        s.page.wait_for_timeout(300)
        o_st = s.js("() => ({ envs: document.querySelectorAll('#tetlixidlg .tlx-env').length, txt: document.getElementById('tetlixidlg').innerText })")
        ck("Đã mở lì xì rồi → hiện thẳng kết quả cũ (−40% · TET40OLD8888), không cho bốc lại", o_st["envs"] == 0 and "−40%" in o_st["txt"] and "TET40OLD8888" in o_st["txt"], o_st)
        s.close()

        print("6. 🎆 tetCelebrate('topup', 100000) hiện băng rôn + pháo hoa rồi tự gỡ sau 4 giây")
        s = Site(br, html, path="/?tet_try=t01&petals=1", wait=1800)
        s.js("() => { tetCelebrate('topup', 100000); }")
        s.page.wait_for_timeout(350)
        c1 = s.js("() => ({ bn: (document.getElementById('tet-cel-banner') || {}).innerText || '', cv: !!document.getElementById('tet-cel-cv') })")
        s.page.wait_for_timeout(4100)
        c2 = s.js("() => ({ bn: !!document.getElementById('tet-cel-banner'), cv: !!document.getElementById('tet-cel-cv') })")
        ck("tetCelebrate('topup', 100000) hiện đúng băng rôn + canvas rồi tự gỡ", "Chúc mừng năm mới" in c1["bn"] and "100.000" in c1["bn"] and c1["cv"] and not c2["bn"] and not c2["cv"], (c1, c2))
        s.close()

        print("7. Cả 36 mẫu t01–t36 (1440×900 & 390×844): Chúc Mừng Năm Mới 2027 rõ, trong khung nhìn, không giao header/lì xì/logo, không tràn ngang")
        lixi_on_rpc = "window.__FAKE_HOOK={tet_lixi_status:()=>({on:true,slots:6,lo:20,hi:40,opened:false,result:null})}"
        check_hny_js = """(cls) => {
            const ov = document.documentElement.scrollWidth > window.innerWidth;
            const hasCls = document.documentElement.classList.contains(cls);
            const cands = [...document.querySelectorAll('.' + cls + '-layer, .' + cls + '-layer *')].filter(e =>
                (e.textContent || '').trim() === 'Chúc Mừng Năm Mới 2027' &&
                ![...e.children].some(ch => (ch.textContent || '').trim() === 'Chúc Mừng Năm Mới 2027')
            );
            const el = cands[0] || null;
            if (!el) return { hasCls, ov, found: false };
            const cs = getComputedStyle(el);
            const r = el.getBoundingClientRect();
            const vis = cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0 && r.width > 0 && r.height > 0;
            const inVp = r.left >= 0 && r.top >= 0 && r.right <= window.innerWidth && r.bottom <= window.innerHeight;
            const hit = (a, b) => !!b && a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
            const hdr = document.querySelector('header.top');
            const fab = document.getElementById('tet-lixi-fab');
            const logo = document.querySelector('.m3h-logo .cbl-in') || document.querySelector('.m3h-logo');
            const hdrHit = hit(r, hdr ? hdr.getBoundingClientRect() : null);
            const fabHit = hit(r, fab ? fab.getBoundingClientRect() : null);
            const logoHit = hit(r, logo ? logo.getBoundingClientRect() : null);
            return {
                hasCls, ov, found: true, vis, inVp,
                ariaHidden: el.getAttribute('aria-hidden') === 'true',
                peNone: cs.pointerEvents === 'none',
                fs: parseFloat(cs.fontSize) || 0,
                hasFab: !!fab, hdrHit, fabHit, logoHit,
                rect: { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) }
            };
        }"""
        bad36_pc, bad36_dt = [], []
        for i in range(1, 37):
            k = f"t{i:02d}"
            cls = f"t{k}"
            for vp, bucket in (((1440, 900), bad36_pc), ((390, 844), bad36_dt)):
                s = Site(br, html, vp=vp, path=f"/?tet_try={k}&petals=1",
                         settings={"tet_lixi_v": 103, "tet_lixi_on": True}, rpc_js=lixi_on_rpc, wait=1100)
                st = s.js(check_hny_js, cls)
                ok = (
                    st.get("hasCls") and st.get("found") and st.get("vis") and st.get("inVp")
                    and st.get("ariaHidden") and st.get("peNone") and st.get("fs", 0) >= 12
                    and st.get("hasFab") and not st.get("hdrHit") and not st.get("fabHit")
                    and not st.get("logoHit") and not st.get("ov") and not s.errors
                )
                if not ok:
                    bucket.append((k, st, s.errors[:2]))
                s.close()
        ck("36/36 mẫu t01–t36 trên PC 1440×900: Chúc Mừng Năm Mới 2027 hiển thị rõ, không giao header/lì xì/logo, không lỗi", not bad36_pc, bad36_pc)
        ck("36/36 mẫu t01–t36 trên ĐT 390×844: Chúc Mừng Năm Mới 2027 hiển thị rõ (≥12px), không giao header/lì xì/logo, không tràn ngang", not bad36_dt, bad36_dt)

        print("8. Chế độ petals (chỉ hoa rơi) giữ nguyên + chế độ lite đứng yên nhưng vẫn hiện chữ")
        s = Site(br, html, vp=(1440, 900), path="/?tet_try=petals&petals=1", wait=1200)
        p_txt = s.js("() => (document.body.innerText || '').includes('Chúc Mừng Năm Mới 2027') || !!document.querySelector('[class$=\"-hny\"]')")
        ck("Chế độ petals không thêm chữ Chúc Mừng Năm Mới 2027", not p_txt, p_txt)
        s.close()
        s = Site(br, html, vp=(1440, 900), path="/?tet_try=t30&petals=1", lite=True, wait=1200)
        l_st = s.js("""() => {
            const el = document.querySelector('.tt30-hny');
            if (!el) return { found: false };
            const cs = getComputedStyle(el);
            const r = el.getBoundingClientRect();
            return {
                found: true,
                vis: cs.display !== 'none' && parseFloat(cs.opacity) > 0 && r.width > 0 && r.height > 0,
                calm: document.documentElement.classList.contains('tet-calm'),
                anim: cs.animationName,
                play: cs.animationPlayState
            };
        }""")
        ck("html.lite / html.tet-calm: chữ Chúc Mừng Năm Mới 2027 vẫn hiện và không chạy hiệu ứng động",
           l_st.get("found") and l_st.get("vis") and l_st.get("calm") and (l_st.get("anim") == "none" or l_st.get("play") == "paused"), l_st)
        s.close()

        br.close()
    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
