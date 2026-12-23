# -*- coding: utf-8 -*-
"""Kiểm thử giao diện Tết 2027 V2 (#236 + #238): công tắc Tết, ưu tiên hơn Noel, hoa rơi, tetCelebrate,
   26 mẫu t01–t26 (số 2027 to, cờ 3:2, pháo hoa, dừng rAF khi tắt/lite, cỡ tệp, không tràn ngang 390px),
   admin subtab 🧧 Tết và 🧧 Lì xì may mắn.
   Playwright + Supabase giả (mượn test_web_bluereal); không gọi ra ngoài.
   python winpc/tests/web/test_web_tet.py [blueroblox-site/index.html]"""
import json
import os
import re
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

FLAG_THEMES = {"t01", "t04", "t22"}
FW_THEMES = {"t01", "t02", "t03", "t04", "t12", "t17", "t19", "t20", "t24", "t25", "t26"}
# 23/12 (nghiệm thu): trên điện thoại khung gần như bị logo che kín (dải trên chỉ 34 px) → 9 mẫu pháo hoa vẽ canvas ở lớp TRÊN logo
# (.m3h-stage > canvas.ttNN-fx.ttNN-fxtop, không nhận chuột). t19 (dây pháo 2 bên) và t26 (pháo hoa trong ô cửa sổ) vẫn nằm sau logo.
FW_TOP_THEMES = {"t01", "t02", "t03", "t04", "t12", "t17", "t20", "t24", "t25"}
RAF_WRAP_JS = """(() => {
  const _origRaf = window.requestAnimationFrame.bind(window);
  window.__RAF_TOTAL = 0;
  window.__TT_RAF = 0;
  window.requestAnimationFrame = function (cb) {
    window.__RAF_TOTAL++;
    const nm = cb && cb.name ? cb.name : '';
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


class Site:
    def __init__(self, br, html, vp=(1320, 820), path="/", settings=None, admin=False, guest=False,
                 rpc_js="", lite=False, wait=1800, extra_init_js=""):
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
            f"{extra_init_js};"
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

    print("0. Kiểm tệp tĩnh: list.json đủ 27 khoá, tên không trùng, cỡ tệp ≤ 26 KB JS / ≤ 10 KB CSS, không còn t27–t36")
    list_path = os.path.join(TET_DIR, "list.json")
    list_data = json.load(open(list_path, encoding="utf-8"))
    exp_keys = ["petals"] + [f"t{i:02d}" for i in range(1, 27)]
    names = list(list_data.values())
    ck("list.json có đúng 27 khoá (petals + t01..t26), tên không trùng, t01 = Mai Vàng Pháo Hoa",
       list(list_data.keys()) == exp_keys and len(set(names)) == 27 and list_data.get("t01") == "Mai Vàng Pháo Hoa",
       (len(list_data), list_data.get("t01")))
    size_bad = []
    for i in range(1, 27):
        k = f"t{i:02d}"
        jsp = os.path.join(TET_DIR, k + ".js")
        csp = os.path.join(TET_DIR, k + ".css")
        if not os.path.isfile(jsp) or os.path.getsize(jsp) > 26 * 1024:
            size_bad.append((k + ".js", os.path.getsize(jsp) if os.path.isfile(jsp) else -1))
        if not os.path.isfile(csp) or os.path.getsize(csp) > 10 * 1024:
            size_bad.append((k + ".css", os.path.getsize(csp) if os.path.isfile(csp) else -1))
    ck("26/26 tệp tNN.js ≤ 26 KB và tNN.css ≤ 10 KB", not size_bad, size_bad)
    leftover = [f"t{i:02d}{ext}" for i in range(27, 37) for ext in (".js", ".css") if os.path.exists(os.path.join(TET_DIR, f"t{i:02d}{ext}"))]
    ck("Không còn tệp t27–t36 trong blueroblox-site/tet/", not leftover, leftover)
    han_re = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
    han_found = []
    for k in ("t08", "t15"):
        for ext in (".js", ".css"):
            txt = open(os.path.join(TET_DIR, k + ext), encoding="utf-8").read()
            if han_re.search(txt):
                han_found.append(k + ext)
    ck("t08 và t15 chỉ dùng chữ quốc ngữ (không có chữ Hán / Nôm)", not han_found, han_found)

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

        print("2. Xem thử ?tet_try=t01 → có tt01 + hoa rơi + thanh xem thử, bấm tắt → gỡ sạch + dừng hẳn rAF")
        s = Site(br, html, path="/?tet_try=t01&petals=1", wait=2200)
        st1 = s.js("""() => ({
            on: document.documentElement.classList.contains('tt01'),
            cv: !!document.getElementById('tet-petalfall'),
            bar: !!document.getElementById('tet-trybar'),
            deco: document.querySelectorAll('.tt01-layer').length
        })""")
        ck("?tet_try=t01: có class tt01, #tet-petalfall, #tet-trybar và trang trí", st1["on"] and st1["cv"] and st1["bar"] and st1["deco"] >= 1, st1)
        s.page.click("#tet-trybar button")
        s.page.wait_for_timeout(500)
        st2 = s.js("""() => ({
            cls: [...document.documentElement.classList].filter(c => /^tt\\d+$/.test(c)),
            cv: !!document.getElementById('tet-petalfall'),
            bar: !!document.getElementById('tet-trybar'),
            deco: document.querySelectorAll('[class^="tt01-"],[class*=" tt01-"]').length
        })""")
        ck("Bấm tắt xem thử → gỡ sạch class, canvas, thanh xem thử và phần tử trang trí", not st2["cls"] and not st2["cv"] and not st2["bar"] and st2["deco"] == 0, st2)
        s.close()

        # (d) Kiểm rAF sau khi tắt xem thử với petals=0
        s = Site(br, html, path="/?tet_try=t01&petals=0", wait=1800, extra_init_js=RAF_WRAP_JS)
        raf_before = s.js("() => window.__TT_RAF")
        s.page.click("#tet-trybar button")
        s.page.wait_for_timeout(200)
        s.js("() => { window.__TT_RAF = 0; }")
        s.page.wait_for_timeout(1500)
        raf_after = s.js("""() => ({
            ttRaf: window.__TT_RAF,
            deco: document.querySelectorAll('[class^="tt01-"],[class*=" tt01-"]').length
        })""")
        ck("Tắt xem thử (petals=0): mẫu chạy rAF lúc bật và gọi 0 lần rAF trong 1,5s sau khi tắt",
           raf_before > 0 and raf_after["ttRaf"] == 0 and raf_after["deco"] == 0, (raf_before, raf_after))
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

        print("4. Admin: subtab 🧧 Tết có đủ 27 mẫu (petals + t01..t26) + mục Lì xì")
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
        ck("Admin có subtab 🧧 Tết, #tet-theme đủ 27 mẫu (petals + t01..t26) và bảng giải Lì xì",
           adm["tab"] and len(adm["opts"]) == 27 and "petals" in adm["opts"] and "t26" in adm["opts"] and adm["prizes"] == 5 and "75%" in adm["sum"], adm)
        s.close()

        print("5. 🧧 Lì xì may mắn: LIXI_OFF / NEED_LOGIN / trúng / trượt / đã mở")
        s = Site(br, html, rpc_js="window.__FAKE_HOOK={tet_lixi_status:()=>({on:false,slots:6,lo:20,hi:40,opened:false,result:null})}", wait=1600)
        ck("LIXI_OFF → không hiện nút #tet-lixi-fab", not s.js("() => !!document.getElementById('tet-lixi-fab')"))
        s.close()
        s = Site(br, html, settings={"tet_lixi_v": 103, "tet_lixi_on": False}, rpc_js="window.__FAKE_HOOK={tet_lixi_status:()=>({on:true,slots:6,lo:20,hi:40,opened:false,result:null})}", wait=1600)
        ck("tet_lixi_on = false → web không hỏi tet_lixi_status, không hiện nút lì xì", not s.js("() => !!document.getElementById('tet-lixi-fab')"))
        s.close()

        s = Site(br, html, guest=True, settings={"tet_lixi_v": 103, "tet_lixi_on": True}, rpc_js="window.__FAKE_HOOK={tet_lixi_status:()=>({on:true,slots:6,lo:20,hi:40,opened:false,result:null})}", wait=1600)
        s.js("() => { const f = document.getElementById('tet-lixi-fab'); if (f) f.click(); }")
        s.page.wait_for_timeout(300)
        g_st = s.js("() => ({ fab: !!document.getElementById('tet-lixi-fab'), envs: document.querySelectorAll('#tetlixidlg .tlx-env').length, loginBtn: !!document.getElementById('tlx-login') })")
        ck("Khách chưa đăng nhập → hiện FAB, mở hộp đủ 6 bao + nút Đăng nhập để mở lì xì", g_st["fab"] and g_st["envs"] == 6 and g_st["loginBtn"], g_st)
        s.close()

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

        old_rpc = """window.__FAKE_HOOK={
          tet_lixi_status:()=>({on:true,slots:6,lo:20,hi:40,opened:true,result:{slot:1,pct:40,code:'TET40OLD8888',expires_at:'2027-02-25T12:00:00Z',used:false,none:false}})
        }"""
        s = Site(br, html, settings={"tet_lixi_v": 103, "tet_lixi_on": True}, rpc_js=old_rpc, wait=1600)
        s.js("() => { document.querySelectorAll('.modal').forEach(m => m.hidden = true); document.getElementById('tet-lixi-fab').click(); }")
        s.page.wait_for_timeout(300)
        o_st = s.js("() => ({ envs: document.querySelectorAll('#tetlixidlg .tlx-env').length, txt: document.getElementById('tetlixidlg').innerText })")
        ck("Đã mở lì xì rồi → hiện thẳng kết quả cũ (−40% · TET40OLD8888), không cho bốc lại", o_st["envs"] == 0 and "−40%" in o_st["txt"] and "TET40OLD8888" in o_st["txt"], o_st)
        s.close()

        print("6. 🎆 tetCelebrate('topup', 100000) hiện thiệp chúc + pháo hoa rồi tự gỡ sau ~8 giây")
        s = Site(br, html, path="/?tet_try=t01&petals=1", wait=1800)
        s.js("() => { tetCelebrate('topup', 100000); }")
        s.page.wait_for_timeout(350)
        c1 = s.js("() => ({ bn: (document.getElementById('tet-cel-banner') || {}).innerText || '', cv: !!document.getElementById('tet-cel-cv') })")
        s.page.wait_for_timeout(8200)
        c2 = s.js("() => ({ bn: !!document.getElementById('tet-cel-banner'), cv: !!document.getElementById('tet-cel-cv') })")
        ck("tetCelebrate('topup', 100000) hiện đúng thiệp chúc + canvas rồi tự gỡ", "Chúc mừng năm mới" in c1["bn"] and "100.000" in c1["bn"] and c1["cv"] and not c2["bn"] and not c2["cv"], (c1, c2))
        s.close()

        print("7. Cả 26 mẫu t01–t26 (1440×900 & 390×844): chữ 2027 to, cờ 3:2, pháo hoa 1 canvas, không giao header/lì xì/logo, không tràn ngang")
        lixi_on_rpc = "window.__FAKE_HOOK={tet_lixi_status:()=>({on:true,slots:6,lo:20,hi:40,opened:false,result:null})}"
        check_v2_js = """(arg) => {
            const cls = arg.cls, needFlag = arg.needFlag, needFw = arg.needFw, wantTop = !!arg.wantTop;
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
            const tEl = el.querySelector('.' + cls + '-hny-t');
            const yEl = el.querySelector('.' + cls + '-hny-y');
            const tFs = tEl ? (parseFloat(getComputedStyle(tEl).fontSize) || 0) : 0;
            const yFs = yEl ? (parseFloat(getComputedStyle(yEl).fontSize) || 0) : 0;
            const yTxt = yEl ? (yEl.textContent || '').trim() : '';
            const fxCount = document.querySelectorAll('canvas.' + cls + '-fx').length;
            const fxIn = document.querySelectorAll('.' + cls + '-layer > canvas.' + cls + '-fx').length;
            const fxTopEl = document.querySelector('.m3h-stage > canvas.' + cls + '-fx.' + cls + '-fxtop');
            let fxTopOk = false;
            if (fxTopEl) {
                const tcs = getComputedStyle(fxTopEl), lgEl = document.querySelector('.m3h-logo');
                const lz = lgEl ? (parseInt(getComputedStyle(lgEl).zIndex, 10) || 0) : 0;
                const tr = fxTopEl.getBoundingClientRect(), wr = document.querySelector('.m3h-win').getBoundingClientRect();
                fxTopOk = tcs.pointerEvents === 'none' && (parseInt(tcs.zIndex, 10) || 0) > lz && fxTopEl.getAttribute('aria-hidden') === 'true'
                    && Math.abs(tr.left - wr.left) < 1.5 && Math.abs(tr.top - wr.top) < 1.5 && Math.abs(tr.width - wr.width) < 1.5 && Math.abs(tr.height - wr.height) < 1.5;
            }
            let flagOk = true, flagInfo = null;
            if (needFlag) {
                const fl = document.querySelector('.' + cls + '-flag');
                const cloth = document.querySelector('.' + cls + '-flag-cloth');
                if (!fl || !cloth) {
                    flagOk = false; flagInfo = { missing: true };
                } else {
                    const fcs = getComputedStyle(fl);
                    const cr = cloth.getBoundingClientRect();
                    const ratio = cr.height > 0 ? cr.width / cr.height : 0;
                    const err = Math.abs(ratio - 1.5) / 1.5;
                    const fz = parseInt(fcs.zIndex, 10) || 0;
                    const others = [...document.querySelectorAll('[class^="' + cls + '-"],[class*=" ' + cls + '-"]')].filter(n => {
                        if (n === fl || fl.contains(n) || n.classList.contains(cls + '-layer') || n.tagName === 'CANVAS') return false;
                        const ncs = getComputedStyle(n);
                        if (ncs.display === 'none' || ncs.visibility === 'hidden' || parseFloat(ncs.opacity) === 0) return false;
                        const nz = parseInt(ncs.zIndex, 10) || 0;
                        return nz >= fz && hit(cr, n.getBoundingClientRect());
                    });
                    const flLogoHit = hit(cr, logo ? logo.getBoundingClientRect() : null);
                    flagOk = fcs.display !== 'none' && parseFloat(fcs.opacity) > 0 && cr.width > 12 && cr.height > 8 && err <= 0.08 && others.length === 0 && !flLogoHit;
                    flagInfo = { w: Math.round(cr.width), h: Math.round(cr.height), ratio: +ratio.toFixed(3), err: +err.toFixed(3), cover: others.length, flLogoHit };
                }
            }
            return {
                hasCls, ov, found: true, vis, inVp,
                ariaHidden: el.getAttribute('aria-hidden') === 'true',
                peNone: cs.pointerEvents === 'none',
                fs: parseFloat(cs.fontSize) || 0,
                tFs, yFs, yTxt,
                ratioY: tFs > 0 ? +(yFs / tFs).toFixed(2) : 0,
                fxCount, fxIn, fxTop: !!fxTopEl, fxTopOk,
                fwOk: !needFw || (fxCount === 1 && (wantTop ? fxTopOk : (fxIn === 1 && !fxTopEl))),
                flagOk, flagInfo,
                hasFab: !!fab, hdrHit, fabHit, logoHit,
                rect: { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) }
            };
        }"""
        bad26_pc, bad26_dt = [], []
        bad_flag, bad_fw = [], []
        for i in range(1, 27):
            k = f"t{i:02d}"
            cls = f"t{k}"
            need_flag = k in FLAG_THEMES
            need_fw = k in FW_THEMES
            for vp, min_y_fs, bucket in (((1440, 900), 60, bad26_pc), ((390, 844), 22, bad26_dt)):
                s = Site(br, html, vp=vp, path=f"/?tet_try={k}&petals=1",
                         settings={"tet_lixi_v": 103, "tet_lixi_on": True}, rpc_js=lixi_on_rpc, wait=1650)
                st = s.js(check_v2_js, {"cls": cls, "needFlag": need_flag, "needFw": need_fw, "wantTop": vp[0] < 430 and k in FW_TOP_THEMES})
                hny_ok = (
                    st.get("hasCls") and st.get("found") and st.get("vis") and st.get("inVp")
                    and st.get("ariaHidden") and st.get("peNone") and st.get("fs", 0) >= 12
                    and st.get("yTxt") == "2027" and st.get("yFs", 0) >= min_y_fs
                    and st.get("ratioY", 0) >= 1.8
                    and st.get("hasFab") and not st.get("hdrHit") and not st.get("fabHit")
                    and not st.get("logoHit") and not st.get("ov") and not s.errors
                )
                if not hny_ok:
                    bucket.append((k, st, s.errors[:2]))
                if need_flag and not st.get("flagOk"):
                    bad_flag.append((k, vp, st.get("flagInfo")))
                if need_fw and not st.get("fwOk"):
                    bad_fw.append((k, vp, st.get("fxCount"), st.get("fxIn"), st.get("fxTop"), st.get("fxTopOk")))
                s.close()
        ck("26/26 mẫu t01–t26 trên PC 1440×900: Chúc Mừng Năm Mới 2027 (số ≥60px, ≥1.8× chữ), không giao header/lì xì/logo, không lỗi", not bad26_pc, bad26_pc)
        ck("26/26 mẫu t01–t26 trên ĐT 390×844: Chúc Mừng Năm Mới 2027 (số ≥22px, ≥1.8× chữ), không giao header/lì xì/logo, không tràn ngang", not bad26_dt, bad26_dt)
        ck("t01, t04, t22 (2 cỡ màn): có .ttNN-flag hiện rõ, vải cờ tỉ lệ 3:2 (sai số ≤8%), không bị phần tử ttNN-/logo đè lên", not bad_flag, bad_flag)
        ck("11/11 mẫu có pháo hoa (2 cỡ màn): đúng 1 canvas.ttNN-fx — máy tính nằm trong .ttNN-layer (sau logo); điện thoại 9 mẫu vẽ ở lớp trên logo "
           "(.m3h-stage > .ttNN-fxtop, trùng khung, không nhận chuột), t19 / t26 vẫn trong lớp", not bad_fw, bad_fw)

        print("8. Chế độ petals (chỉ hoa rơi) giữ nguyên + chế độ lite (t12) đứng yên, hiện rõ chữ + số, canvas không gọi rAF")
        s = Site(br, html, vp=(1440, 900), path="/?tet_try=petals&petals=1", wait=1200)
        p_txt = s.js("() => (document.body.innerText || '').includes('Chúc Mừng Năm Mới 2027') || !!document.querySelector('[class$=\"-hny\"]')")
        ck("Chế độ petals không thêm chữ Chúc Mừng Năm Mới 2027", not p_txt, p_txt)
        s.close()
        s = Site(br, html, vp=(1440, 900), path="/?tet_try=t12&petals=0", lite=True, wait=1600, extra_init_js=RAF_WRAP_JS)
        l_st = s.js("""() => {
            const el = document.querySelector('.tt12-hny');
            const tEl = document.querySelector('.tt12-hny-t');
            const yEl = document.querySelector('.tt12-hny-y');
            if (!el || !tEl || !yEl) return { found: false };
            const cs = getComputedStyle(el), tcs = getComputedStyle(tEl), ycs = getComputedStyle(yEl);
            const r = el.getBoundingClientRect(), yr = yEl.getBoundingClientRect();
            return {
                found: true,
                vis: cs.display !== 'none' && parseFloat(cs.opacity) > 0 && parseFloat(tcs.opacity) > 0 && parseFloat(ycs.opacity) > 0 && r.width > 0 && yr.height > 0,
                calm: document.documentElement.classList.contains('tet-calm'),
                anim: cs.animationName,
                play: cs.animationPlayState,
                yAnim: ycs.animationName,
                yPlay: ycs.animationPlayState,
                ttRaf: window.__TT_RAF,
                hasCv: !!document.querySelector('.tt12-layer > canvas.tt12-fx')
            };
        }""")
        ck("html.lite / html.tet-calm (t12): chữ và số 2027 hiện (opacity > 0), animation none/paused, canvas 0 rAF",
           l_st.get("found") and l_st.get("vis") and l_st.get("calm")
           and (l_st.get("anim") == "none" or l_st.get("play") == "paused")
           and (l_st.get("yAnim") == "none" or l_st.get("yPlay") == "paused")
           and l_st.get("hasCv") and l_st.get("ttRaf") == 0, l_st)
        s.close()

        print("9. Điện thoại 390×844 (t01): pháo hoa ở lớp TRÊN logo không chặn chạm · tắt xem thử gỡ sạch + 0 rAF · lite thì canvas về sau logo, đứng yên")
        s = Site(br, html, vp=(390, 844), path="/?tet_try=t01&petals=0", wait=1800, extra_init_js=RAF_WRAP_JS)
        m1 = s.js("""() => {
            const c = document.querySelector('.m3h-stage > canvas.tt01-fx.tt01-fxtop');
            const l = document.querySelector('.m3h-logo .cbl-in').getBoundingClientRect();
            const e = document.elementFromPoint(l.left + l.width / 2, l.top + l.height / 2);
            return { top: !!c, raf: window.__TT_RAF, hitCanvas: !!(e && e.tagName === 'CANVAS'), all: document.querySelectorAll('canvas.tt01-fx').length,
                     ov: document.documentElement.scrollWidth > window.innerWidth };
        }""")
        ck("điện thoại: canvas pháo hoa t01 nằm trên logo (đúng 1 canvas), đang chạy rAF, điểm giữa logo KHÔNG trúng canvas, không tràn ngang",
           m1["top"] and m1["all"] == 1 and m1["raf"] > 0 and not m1["hitCanvas"] and not m1["ov"] and not s.errors, (m1, s.errors[:2]))
        s.page.click("#tet-trybar button")
        s.page.wait_for_timeout(200)
        s.js("() => { window.__TT_RAF = 0; }")
        s.page.wait_for_timeout(1500)
        m2 = s.js("""() => ({ ttRaf: window.__TT_RAF, deco: document.querySelectorAll('[class^="tt01-"],[class*=" tt01-"]').length,
            cv: document.querySelectorAll('.m3h-stage canvas').length, cls: document.documentElement.classList.contains('tt01') })""")
        ck("điện thoại: tắt xem thử → gỡ sạch cả canvas lớp trên logo, 0 lần rAF trong 1,5 giây", m2["ttRaf"] == 0 and m2["deco"] == 0 and m2["cv"] == 0 and not m2["cls"], m2)
        s.close()
        s = Site(br, html, vp=(390, 844), path="/?tet_try=t01&petals=0", lite=True, wait=1600, extra_init_js=RAF_WRAP_JS)
        m3 = s.js("""() => ({ top: !!document.querySelector('canvas.tt01-fxtop'), inLayer: document.querySelectorAll('.tt01-layer > canvas.tt01-fx').length,
            calm: document.documentElement.classList.contains('tet-calm'), ttRaf: window.__TT_RAF })""")
        ck("điện thoại + lite: canvas ở lại trong lớp (sau logo, khung tĩnh không che logo), 0 rAF", not m3["top"] and m3["inLayer"] == 1 and m3["calm"] and m3["ttRaf"] == 0, m3)
        s.close()

        print("10. Cỡ màn lỡ cỡ (laptop 1024×768 · điện thoại 320×640): số 2027 không chạm logo, cờ không bị logo che, không đè chữ")
        mid_js = """(cls) => {
            const q = s => document.querySelector(s), R = e => e.getBoundingClientRect();
            const hit = (a, b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
            const hny = R(q('.' + cls + '-hny')), logo = R(q('.m3h-logo .cbl-in')), cl = q('.' + cls + '-flag-cloth'), cr = cl ? R(cl) : null;
            return { gap: Math.round(logo.top - hny.bottom), flagLogo: cr ? hit(cr, logo) : false, flagText: cr ? hit(cr, hny) : false,
                     ratio: cr ? +(cr.width / cr.height).toFixed(2) : 0, ov: document.documentElement.scrollWidth > window.innerWidth };
        }"""
        bad_mid = []
        for k in ("t01", "t04"):
            for vp in ((1024, 768), (320, 640)):
                s = Site(br, html, vp=vp, path=f"/?tet_try={k}&petals=0", wait=1500)
                m = s.js(mid_js, "t" + k)
                if m["gap"] < 2 or m["flagLogo"] or m["flagText"] or abs(m["ratio"] - 1.5) > 0.12 or m["ov"] or s.errors:
                    bad_mid.append((k, vp, m, s.errors[:1]))
                s.close()
        ck("t01 + t04 ở 1024×768 và 320×640: chữ cách logo ≥ 2 px, cờ 3:2 không bị logo che, không đè chữ, không tràn ngang", not bad_mid, bad_mid)

        br.close()
    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
