# -*- coding: utf-8 -*-
"""Kiểm thử giao diện Tết 2027 V2 (#236 + #238 + #28): công tắc Tết, ưu tiên hơn Noel, hoa rơi, tetCelebrate,
   2 mẫu t03 (Tết Dương lịch) & t01 (Tết Âm lịch) (số 2027 to, cờ 3:2, pháo hoa, dừng rAF khi tắt/lite,
   reduced_motion vẫn chạy, lọc câu chúc Đinh Mùi, chặn mã cũ/đã xoá, cỡ tệp, không tràn ngang 390px),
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

THEMES = ("t01", "t03")
EXP_LIST = {
    "t02": "Tết Dương lịch quốc tế — Happy New Year 2027",
    "t03": "Tết Dương lịch Việt Nam — Giao Thừa Hồ Gươm",
    "t01": "Tết Âm lịch — Mai Vàng Pháo Hoa",
}
FLAG_THEMES = {"t01"}
FW_THEMES = {"t01", "t03"}
# 23/12 (nghiệm thu): trên điện thoại khung gần như bị logo che kín (dải trên chỉ 34 px) → 2 mẫu pháo hoa (t01, t03)
# vẽ canvas ở lớp TRÊN logo (.m3h-stage > canvas.ttNN-fx.ttNN-fxtop, không nhận chuột).
FW_TOP_THEMES = {"t01", "t03"}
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
                 rpc_js="", lite=False, reduced_motion=False, wait=1800, extra_init_js="", product_list=None, theme="light"):
        self.errors = []
        self.tet_reqs = []
        self.tet_full_urls = []
        ctx_kw = {"viewport": {"width": vp[0], "height": vp[1]}, "locale": "vi-VN", "timezone_id": "Asia/Ho_Chi_Minh"}
        if reduced_motion:
            ctx_kw["reduced_motion"] = "reduce"
        self.ctx = br.new_context(**ctx_kw)
        prods = product_list if product_list is not None else [
            {"id": "p-gpu", "cat": "vps", "name": "VPS GPU BLUE", "price": 360000,
             "plans": [{"days": 7, "price": 360000}], "features": ["GTX 1080"], "hot": True, "sort": 1, "manual": True, "stock": 5}
        ]
        db = {
            "settings": [{"id": 1, "data": settings or {}}],
            "product_list": prods,
            "products": [],
        }
        ls = {"br_lang": "vi", "br_theme": theme, "cb_rules_ok": "1"}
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
            self.tet_full_urls.append(u)
            rel = base[len(ORIGIN + "/tet/"):]
            fp = os.path.join(TET_DIR, rel.replace("/", os.sep))
            if os.path.isfile(fp):
                ct = "text/css; charset=utf-8" if fp.endswith(".css") else (
                    "application/javascript; charset=utf-8" if fp.endswith(".js") else (
                        "application/json; charset=utf-8" if fp.endswith(".json") else (
                            "image/svg+xml" if fp.endswith(".svg") else (
                                "image/png" if fp.endswith(".png") else "image/webp"
                            )
                        )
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

    print("0. Kiểm tệp tĩnh: list.json đúng 3 khoá [t02, t03, t01], TET_VER = '13', thư mục tet/ & img/ sạch, cỡ tệp, không prefers-reduced-motion")
    list_path = os.path.join(TET_DIR, "list.json")
    list_data = json.load(open(list_path, encoding="utf-8"))
    ck("list.json đúng 3 khoá ['t02', 't03', 't01'] đúng thứ tự và đúng tên hiển thị",
       list(list_data.keys()) == ["t02", "t03", "t01"] and list_data == EXP_LIST,
       (list(list_data.keys()), list_data))
    ck('index.html đặt TET_VER = "13"', 'TET_VER = "13"' in html)
    size_bad = []
    for k in THEMES:
        jsp = os.path.join(TET_DIR, k + ".js")
        csp = os.path.join(TET_DIR, k + ".css")
        if not os.path.isfile(jsp) or os.path.getsize(jsp) > 26 * 1024:
            size_bad.append((k + ".js", os.path.getsize(jsp) if os.path.isfile(jsp) else -1))
        if not os.path.isfile(csp) or os.path.getsize(csp) > 32 * 1024:   # #99 hộp mua hàng
            size_bad.append((k + ".css", os.path.getsize(csp) if os.path.isfile(csp) else -1))
    t02_js_p = os.path.join(TET_DIR, "t02.js")
    t02_cs_p = os.path.join(TET_DIR, "t02.css")
    if not os.path.isfile(t02_js_p) or os.path.getsize(t02_js_p) > 24 * 1024:
        size_bad.append(("t02.js", os.path.getsize(t02_js_p) if os.path.isfile(t02_js_p) else -1))
    if not os.path.isfile(t02_cs_p) or os.path.getsize(t02_cs_p) > 50 * 1024:
        size_bad.append(("t02.css", os.path.getsize(t02_cs_p) if os.path.isfile(t02_cs_p) else -1))
    ck("Cỡ tệp: t01/t03 (.js ≤ 26 KB, .css ≤ 32 KB) và t02 (.js ≤ 24 KB, .css ≤ 50 KB)", not size_bad, size_bad)
    tet_files = sorted(f for f in os.listdir(TET_DIR) if os.path.isfile(os.path.join(TET_DIR, f)))
    extra_tnn = [f for f in tet_files if re.match(r"^t\d+\.(css|js)$", f) and f not in ("t01.css", "t01.js", "t02.css", "t02.js", "t03.css", "t03.js")]
    img_dir = os.path.join(TET_DIR, "img")
    img_files = sorted(os.listdir(img_dir)) if os.path.isdir(img_dir) else []
    img_refs = set()
    for src_p in (HTML, os.path.join(TET_DIR, "t01.css"), os.path.join(TET_DIR, "t01.js"),
                  os.path.join(TET_DIR, "t03.css"), os.path.join(TET_DIR, "t03.js")):
        txt = open(src_p, encoding="utf-8").read()
        for m in re.findall(r"tet/img/([a-zA-Z0-9_.-]+\.webp)", txt):
            img_refs.add(m)
    missing_imgs = sorted(im for im in img_refs if not os.path.isfile(os.path.join(img_dir, im)))
    ny_dir = os.path.join(img_dir, "ny")
    ny_entries = sorted(os.listdir(ny_dir)) if os.path.isdir(ny_dir) else []
    ny_all_svg = bool(ny_entries) and all(f.endswith(".svg") and os.path.isfile(os.path.join(ny_dir, f)) for f in ny_entries)
    t02_has_both = os.path.isfile(t02_js_p) and os.path.isfile(t02_cs_p)
    ny_missing, ny_unused = [], []
    if t02_has_both:
        t02_js_txt = open(t02_js_p, encoding="utf-8").read()
        t02_cs_txt = open(t02_cs_p, encoding="utf-8").read()
        t02_both_txt = t02_cs_txt + "\n" + t02_js_txt
        lit_svgs = set(re.findall(r"([a-zA-Z0-9_.-]+\.svg)", t02_both_txt))
        ny_set = set(ny_entries)
        ny_missing = sorted(s for s in lit_svgs if s not in ny_set)
        for fn in ny_entries:
            stem = fn[:-4]
            if fn in lit_svgs:
                continue
            if fn.startswith("c-") and "c-" in t02_js_txt and re.search(r"['\"|]" + re.escape(stem[2:]) + r"['\"|]", t02_js_txt):
                continue
            if re.search(r"['\"/]" + re.escape(stem) + r"['\".]", t02_both_txt):
                continue
            ny_unused.append(fn)
    ck("tet/ chỉ gồm t01/t02/t03; img/ gồm lixi1.webp, mai.webp và ny/ (toàn .svg, khớp 2 chiều với t02.css/t02.js); mọi .webp được nhắc đều tồn tại",
       not extra_tnn and img_files == ["lixi1.webp", "mai.webp", "ny"] and os.path.isdir(ny_dir)
       and bool(img_refs) and not missing_imgs and ny_all_svg and t02_has_both and not ny_missing and not ny_unused,
       {"extra_tnn": extra_tnn, "img_files": img_files, "missing_webp": missing_imgs,
        "ny_all_svg": ny_all_svg, "t02_has_both": t02_has_both, "ny_missing": ny_missing, "ny_unused": ny_unused})
    tet_js_s = html.find("/* ---------- 🧧 Giao diện Tết 2027 (TET-V1)")
    tet_js_e = html.find('SUB_HOOK["site:tet"]', tet_js_s)
    tet_css_s = html.find("#noel-trybar,#tet-trybar")
    tet_css_e = html.find("html.lite #tet-cel-banner", tet_css_s)
    tet_css_blk = html[tet_css_s:html.find("\n", tet_css_e) + 1] if tet_css_s >= 0 and tet_css_e >= 0 else ""
    tet_js_blk = html[tet_js_s:tet_js_e + 40] if tet_js_s >= 0 and tet_js_e >= 0 else ""
    prm_hits = []
    if "prefers-reduced-motion" in tet_css_blk or "prefers-reduced-motion" in tet_js_blk:
        prm_hits.append("index.html(tet)")
    for fn in ("fx.js", "t01.css", "t01.js", "t02.css", "t02.js", "t03.css", "t03.js"):
        fp = os.path.join(TET_DIR, fn)
        if os.path.isfile(fp) and "prefers-reduced-motion" in open(fp, encoding="utf-8").read():
            prm_hits.append(fn)
    ck("Không tệp Tết nào (khối Tết của index.html, fx.js, t01, t02, t03) chứa prefers-reduced-motion",
       tet_js_s >= 0 and tet_js_e > tet_js_s and not prm_hits, (tet_js_s, tet_js_e, prm_hits))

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

        print("4. Admin: subtab 🧧 Tết có đúng 3 mẫu [t02, t03, t01] với nhãn mới, mặc định chọn t02 + báo khi mẫu đã lưu không còn + mục Lì xì")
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
        adm = s.js("""() => {
            const sel = document.getElementById('tet-theme');
            return {
              tab: !!document.querySelector('#pane-site .subtabs button[data-sub="tet"]'),
              opts: [...document.querySelectorAll('#tet-theme option')].map(o => o.value),
              labels: [...document.querySelectorAll('#tet-theme option')].map(o => o.textContent),
              val: sel ? sel.value : '',
              prizes: document.querySelectorAll('#tlxa-prizes tr').length,
              sum: (document.getElementById('tlxa-sum') || {}).innerText || '',
              recent: document.querySelectorAll('#tlxa-recent tr').length
            };
        }""")
        exp_labels = [
            "T02 · Tết Dương lịch quốc tế — Happy New Year 2027",
            "T03 · Tết Dương lịch Việt Nam — Giao Thừa Hồ Gươm",
            "T01 · Tết Âm lịch — Mai Vàng Pháo Hoa",
        ]
        list_ver = [u for u in s.tet_full_urls if "/tet/list.json" in u]
        ck("Admin có subtab 🧧 Tết, #tet-theme đúng 3 mẫu [t02, t03, t01] đúng nhãn, mặc định chọn t02, tải list.json?v=13 và bảng giải Lì xì",
           adm["tab"] and adm["opts"] == ["t02", "t03", "t01"] and adm["labels"] == exp_labels and adm["val"] == "t02"
           and len(list_ver) >= 1 and all("?v=13" in u for u in list_ver)
           and adm["prizes"] == 5 and "75%" in adm["sum"], (adm, list_ver))
        s.close()

        s = Site(br, html, path="/admin", admin=True, settings={"tet_on": True, "tet_theme": "t12"}, rpc_js=adm_rpc, wait=2200)
        s.js("() => { const b = document.querySelector('#adm-tabs button[data-tab=\"site\"]'); if (b) b.click(); }")
        s.page.wait_for_timeout(400)
        s.js("() => { const b = document.querySelector('#pane-site .subtabs button[data-sub=\"tet\"]'); if (b) b.click(); }")
        s.page.wait_for_timeout(900)
        stale_adm = s.js("() => ({ live: tetLive(), state: (document.getElementById('tet-state') || {}).textContent || '' })")
        ck("Admin khi SITE = {tet_on: true, tet_theme: 't12'}: tetLive() === null và #tet-state báo « Mẫu đã lưu không còn nữa — chọn 1 trong 3 mẫu »",
           stale_adm["live"] is None and "Mẫu đã lưu không còn nữa" in stale_adm["state"]
           and "chọn 1 trong 3 mẫu" in stale_adm["state"], stale_adm)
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

        print("7. Cả 2 mẫu t01 & t03 (1440×900 & 390×844): chữ 2027 to, cờ 3:2 (t01), pháo hoa 1 canvas, mọi /tet/ mang ?v=13, không giao header/lì xì/logo, không tràn ngang")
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
        bad2_pc, bad2_dt = [], []
        bad_flag, bad_fw, bad_ver = [], [], []
        for k in THEMES:
            cls = f"t{k}"
            need_flag = k in FLAG_THEMES
            need_fw = k in FW_THEMES
            for vp, min_y_fs, bucket in (((1440, 900), 60, bad2_pc), ((390, 844), 22, bad2_dt)):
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
                code_reqs = [u for u in s.tet_full_urls if "/tet/img/" not in u]
                if not code_reqs or any("?v=13" not in u for u in code_reqs):
                    bad_ver.append((k, vp, code_reqs))
                s.close()
        ck("2/2 mẫu (t01, t03) trên PC 1440×900: Chúc Mừng Năm Mới 2027 (số ≥60px, ≥1.8× chữ), không giao header/lì xì/logo, không lỗi", not bad2_pc, bad2_pc)
        ck("2/2 mẫu (t01, t03) trên ĐT 390×844: Chúc Mừng Năm Mới 2027 (số ≥22px, ≥1.8× chữ), không giao header/lì xì/logo, không tràn ngang", not bad2_dt, bad2_dt)
        ck("t01 (2 cỡ màn): có .tt01-flag hiện rõ, vải cờ tỉ lệ 3:2 (sai số ≤8%), không bị phần tử tt01-/logo đè lên", not bad_flag, bad_flag)
        ck("2/2 mẫu có pháo hoa (t01, t03 · 2 cỡ màn): đúng 1 canvas.ttNN-fx — PC trong .ttNN-layer (sau logo); ĐT ở lớp trên logo "
           "(.m3h-stage > .ttNN-fxtop, trùng khung, không nhận chuột)", not bad_fw, bad_fw)
        ck("Mọi yêu cầu /tet/*.css|js|fx.js của t01 và t03 đều mang ?v=13", not bad_ver, bad_ver)

        print("8. Chặn mã đã xoá (?tet_try=t12/petals/t04 & SITE.tet_theme='t12') + chế độ lite (t03) đứng yên, hiện rõ chữ + số, 0 rAF")
        bad_inv = []
        for bad_q in ("t12", "petals", "t04"):
            pre_ss = f"try{{sessionStorage.setItem('cb_tet_try',{json.dumps(bad_q)});}}catch(e){{}}"
            s = Site(br, html, vp=(1440, 900), path=f"/?tet_try={bad_q}&petals=1", wait=1200, extra_init_js=pre_ss)
            ist = s.js("""() => ({
                cls: [...document.documentElement.classList].filter(c => /^tt\\d+$/.test(c)),
                ss: sessionStorage.getItem('cb_tet_try'),
                bar: !!document.getElementById('tet-trybar'),
                petal: !!document.getElementById('tet-petalfall'),
                fx: document.querySelectorAll('[data-tet-fx]').length
            })""")
            bad_req = [u for u in s.tet_reqs if f"/tet/{bad_q}." in u]
            if ist["cls"] or ist["ss"] is not None or ist["bar"] or ist["petal"] or ist["fx"] or bad_req or s.tet_reqs:
                bad_inv.append((bad_q, ist, s.tet_reqs))
            s.close()
        ck("?tet_try=t12 / petals / t04 → không class ttNN, không gọi /tet/<mã>., sessionStorage.cb_tet_try bị gỡ",
           not bad_inv, bad_inv)

        s = Site(br, html, vp=(1440, 900), settings={"tet_on": True, "tet_theme": "t12"}, wait=1400)
        s.js("() => tetCelebrate('buy')")
        s.page.wait_for_timeout(200)
        stale_st = s.js("""() => ({
            live: tetLive(),
            cls: [...document.documentElement.classList].filter(c => /^tt\\d+$/.test(c)),
            petal: !!document.getElementById('tet-petalfall'),
            fx: document.querySelectorAll('[data-tet-fx]').length,
            cel: !!document.getElementById('tet-cel-banner')
        })""")
        ck("SITE = {tet_on: true, tet_theme: 't12'} → tetLive() === null, không trang trí / pháo hoa / thiệp, 0 gọi /tet/",
           stale_st["live"] is None and not stale_st["cls"] and not stale_st["petal"]
           and stale_st["fx"] == 0 and not stale_st["cel"] and len(s.tet_reqs) == 0, (stale_st, s.tet_reqs))
        s.close()

        s = Site(br, html, vp=(1440, 900), path="/?tet_try=t03&petals=0", lite=True, wait=1600, extra_init_js=RAF_WRAP_JS)
        l_st = s.js("""() => {
            const el = document.querySelector('.tt03-hny');
            const tEl = document.querySelector('.tt03-hny-t');
            const yEl = document.querySelector('.tt03-hny-y');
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
                hasCv: !!document.querySelector('.tt03-layer > canvas.tt03-fx')
            };
        }""")
        ck("html.lite / html.tet-calm (t03): chữ và số 2027 hiện (opacity > 0), animation none/paused, canvas 0 rAF",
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

        print("10. Cỡ màn lỡ cỡ (laptop 1024×768 · điện thoại 320×640): số 2027 không chạm logo, cờ (t01) không bị logo che, không đè chữ")
        mid_js = """(cls) => {
            const q = s => document.querySelector(s), R = e => e.getBoundingClientRect();
            const hit = (a, b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
            const hny = R(q('.' + cls + '-hny')), logo = R(q('.m3h-logo .cbl-in')), cl = q('.' + cls + '-flag-cloth'), cr = cl ? R(cl) : null;
            return { gap: Math.round(logo.top - hny.bottom), hasFlag: !!cr, flagLogo: cr ? hit(cr, logo) : false, flagText: cr ? hit(cr, hny) : false,
                     ratio: cr ? +(cr.width / cr.height).toFixed(2) : 0, ov: document.documentElement.scrollWidth > window.innerWidth };
        }"""
        bad_mid = []
        for k in THEMES:
            for vp in ((1024, 768), (320, 640)):
                s = Site(br, html, vp=vp, path=f"/?tet_try={k}&petals=0", wait=1500)
                m = s.js(mid_js, "t" + k)
                flag_err = (k in FLAG_THEMES) and (not m["hasFlag"] or m["flagLogo"] or m["flagText"] or abs(m["ratio"] - 1.5) > 0.12)
                if m["gap"] < 2 or flag_err or m["ov"] or s.errors:
                    bad_mid.append((k, vp, m, s.errors[:1]))
                s.close()
        ck("t01 + t03 ở 1024×768 và 320×640: chữ cách logo ≥ 2 px, cờ 3:2 (t01) không bị logo che, không đè chữ, không tràn ngang", not bad_mid, bad_mid)

        print("11. Câu chúc T03 bỏ Đinh Mùi · T01 đủ 2 câu Đinh Mùi · reduced_motion='reduce' cả T01 và T03 vẫn chạy pháo hoa + hoa rơi")
        s = Site(br, html, path="/?tet_try=t03&petals=0", wait=1400)
        w_t03 = s.js("() => { const out = []; for (let i = 0; i < 60; i++) out.push(tetPickWish()); return out; }")
        ck("T03 (Tết Dương lịch): gọi tetPickWish() 60 lần không lần nào có chữ « Đinh Mùi »",
           len(w_t03) == 60 and all("Đinh Mùi" not in w for w in w_t03), [w for w in w_t03 if "Đinh Mùi" in w])
        s.close()
        s = Site(br, html, path="/?tet_try=t01&petals=0", wait=1400)
        w_t01 = s.js("() => { const out = []; for (let i = 0; i < 20; i++) out.push(tetPickWish()); return out; }")
        dm_t01 = sorted(set(w for w in w_t01 if "Đinh Mùi" in w))
        ck("T01 (Tết Âm lịch): gọi tetPickWish() 20 lần liên tiếp ra đủ cả 2 câu « Đinh Mùi »",
           len(w_t01) == 20 and len(dm_t01) == 2, dm_t01)
        s.close()

        bad_rm = []
        for k in THEMES:
            s = Site(br, html, path=f"/?tet_try={k}&petals=1", reduced_motion=True, wait=1800, extra_init_js=RAF_WRAP_JS)
            rm = s.js("""() => ({
                petal: !!document.getElementById('tet-petalfall'),
                amb: document.querySelectorAll('[data-tet-fx="ambient"]').length,
                page: document.querySelectorAll('[data-tet-fx="page"]').length,
                ttRaf: window.__TT_RAF
            })""")
            if not (rm["petal"] and rm["amb"] == 1 and rm["page"] == 1 and rm["ttRaf"] > 0 and not s.errors):
                bad_rm.append((k, rm, s.errors[:2]))
            s.close()
        ck("reduced_motion='reduce': cả T01 và T03 vẫn chạy pháo hoa + hoa rơi", not bad_rm, bad_rm)

        print("12. Cảnh Hồ Gươm mới của T03 (#31): tĩnh t03.js · 5 cỡ màn · tắt xem thử · html.lite")
        t03_js_txt = open(os.path.join(TET_DIR, "t03.js"), encoding="utf-8").read()
        lake_m = re.search(r"""layer\.appendChild\(el\('div',P\+'-lake',"([^\r\n]*)"\)\);""", t03_js_txt)
        lake_svg = lake_m.group(1) if lake_m else ""
        tt03g_ids = re.findall(r"""\bid\s*=\s*['"](tt03g-[^'"]+)['"]""", t03_js_txt)
        ck("t03.js (cảnh hồ) có 'xMidYMax meet', không còn 'slice', đủ 11 id bắt đầu bằng 'tt03g-' và không trùng",
           bool(lake_svg) and "xMidYMax meet" in lake_svg and "slice" not in lake_svg
           and "xMidYMax slice" not in t03_js_txt
           and len(tt03g_ids) == 11 and len(set(tt03g_ids)) == 11,
           {"found": bool(lake_svg), "has_meet": "xMidYMax meet" in lake_svg,
            "has_slice_svg": "slice" in lake_svg, "ids": tt03g_ids})

        lake_vp_js = """(arg) => {
            const isMob = !!arg.isMob;
            const win = document.querySelector('.m3h-win');
            const logo = document.querySelector('.m3h-logo .cbl-in');
            const svgD = document.querySelector('.tt03-lake svg.tt03g-d');
            const svgM = document.querySelector('.tt03-lake svg.tt03g-m');
            if (!win || !logo || !svgD || !svgM) return { ok: false, missing: { win: !!win, logo: !!logo, svgD: !!svgD, svgM: !!svgM } };
            const isVis = (el) => {
                const cs = getComputedStyle(el);
                const r = el.getBoundingClientRect();
                return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0 && r.width > 0 && r.height > 0;
            };
            const visD = isVis(svgD), visM = isVis(svgM);
            const modeOk = isMob ? (visM && !visD) : (visD && !visM);
            const active = isMob ? svgM : svgD;
            const wr = win.getBoundingClientRect();
            const lr = logo.getBoundingClientRect();
            const parts = {};
            let boxOk = true;
            for (const key of ['thap', 'cau', 'ngoc']) {
                const u = active.querySelector('use[href="#tt03g-' + key + '"]');
                if (!u) { parts[key] = null; boxOk = false; continue; }
                const r = u.getBoundingClientRect();
                const inBox = r.width > 0 && r.height > 0
                    && r.top >= wr.top - 2 && r.left >= wr.left - 2
                    && r.right <= wr.right + 2 && r.bottom <= wr.bottom + 12;
                if (!inBox) boxOk = false;
                parts[key] = {
                    l: +r.left.toFixed(1), t: +r.top.toFixed(1), r: +r.right.toFixed(1), b: +r.bottom.toFixed(1),
                    w: +r.width.toFixed(1), h: +r.height.toFixed(1), inBox
                };
            }
            const th = parts.thap;
            const thapClearLogo = !!th && (th.t >= lr.bottom - 2 || th.r <= lr.left + 2 || th.l >= lr.right - 2);
            const minThapH = isMob ? 22 : 40;
            const thapHeightOk = !!th && th.h >= minThapH;
            return {
                ok: modeOk && boxOk && thapClearLogo && thapHeightOk,
                visD, visM, modeOk, boxOk, thapClearLogo, thapHeightOk,
                win: { l: +wr.left.toFixed(1), t: +wr.top.toFixed(1), r: +wr.right.toFixed(1), b: +wr.bottom.toFixed(1), w: +wr.width.toFixed(1), h: +wr.height.toFixed(1) },
                logo: { l: +lr.left.toFixed(1), t: +lr.top.toFixed(1), r: +lr.right.toFixed(1), b: +lr.bottom.toFixed(1) },
                parts
            };
        }"""
        bad_lake_vp = []
        for vp in ((1920, 1080), (1440, 900), (1024, 768), (390, 844), (320, 640)):
            s = Site(br, html, vp=vp, path="/?tet_try=t03&petals=0", wait=1600)
            res = s.js(lake_vp_js, {"isMob": vp[0] < 430})
            if not res.get("ok") or s.errors:
                bad_lake_vp.append((vp, res, s.errors[:2]))
            s.close()
        ck("T03 cảnh Hồ Gươm ở 5 cỡ màn (1920×1080, 1440×900, 1024×768, 390×844, 320×640): đúng bản -d/-m, thap/cau/ngoc gọn trong khung, đỉnh Tháp Rùa không bị logo che, chiều cao đạt",
           not bad_lake_vp, bad_lake_vp)

        s = Site(br, html, vp=(1440, 900), path="/?tet_try=t03&petals=0", wait=1600)
        lk_on = s.js('''() => ({ lake: document.querySelectorAll('.tt03-lake').length, ids: document.querySelectorAll('[id^="tt03g-"]').length })''')
        s.page.click("#tet-trybar button")
        s.page.wait_for_timeout(500)
        lk_off = s.js('''() => ({ lake: document.querySelectorAll('.tt03-lake').length, ids: document.querySelectorAll('[id^="tt03g-"]').length })''')
        ck("T03 tắt xem thử → gỡ sạch .tt03-lake và mọi phần tử [id^='tt03g-']",
           lk_on["lake"] == 1 and lk_on["ids"] == 11 and lk_off["lake"] == 0 and lk_off["ids"] == 0, (lk_on, lk_off))
        s.close()

        s = Site(br, html, vp=(1440, 900), path="/?tet_try=t03&petals=0", lite=True, wait=1600)
        lk_lite = s.js("""() => {
            const lk = document.querySelector('.tt03-lake');
            const sd = document.querySelector('.tt03-lake svg.tt03g-d');
            if (!lk || !sd) return { found: false };
            const cs = getComputedStyle(lk), scs = getComputedStyle(sd);
            const r = lk.getBoundingClientRect();
            return {
                found: true,
                lite: document.documentElement.classList.contains('lite'),
                op: parseFloat(cs.opacity),
                disp: cs.display,
                svgDisp: scs.display,
                h: +r.height.toFixed(1)
            };
        }""")
        ck("T03 chế độ html.lite: cảnh Hồ Gươm vẫn hiện (opacity = 1)",
           lk_lite.get("found") and lk_lite.get("lite") and lk_lite.get("op") == 1
           and lk_lite.get("disp") != "none" and lk_lite.get("svgDisp") != "none" and lk_lite.get("h", 0) > 0, lk_lite)
        s.close()

        print("13. Thẻ sản phẩm Phong Bao Lì Xì (#97/#98) & menu trái lì xì ở 1440×900: cả T01 và T03 đều có nắp phong bao + không trùng id + menu đang chọn nền gradient đỏ; tắt Tết không phải đỏ")
        multi_prods = [
            {"id": "p-gpu", "cat": "vps", "name": "VPS GPU BLUE", "price": 360000,
             "plans": [{"days": 7, "price": 360000}], "features": ["GTX 1080"], "hot": True, "sort": 1, "manual": True, "stock": 5},
            {"id": "p-clone", "cat": "clone", "name": "Clone VIP", "price": 15000,
             "plans": [], "features": ["Bao check"], "hot": False, "sort": 2, "manual": True, "stock": 10},
            {"id": "p-vps2", "cat": "vps", "name": "VPS CPU PRO", "price": 180000,
             "plans": [{"days": 30, "price": 180000}], "features": ["4 vCPU"], "hot": False, "sort": 3, "manual": True, "stock": 8},
        ]
        flap_check_js = """(cls) => {
            const cards = [...document.querySelectorAll('#grid > article')];
            const perCard = cards.map(card => {
                const flaps = [...card.querySelectorAll('.' + cls + '-flap')];
                const f = flaps[0] || null;
                const fcs = f ? getComputedStyle(f) : null;
                const fr = f ? f.getBoundingClientRect() : null;
                const visIc = [...card.querySelectorAll('.' + cls + '-card-ic')].filter(ic => getComputedStyle(ic).display !== 'none').length;
                const svgIds = f ? [...f.querySelectorAll('svg [id]')].map(n => n.id) : [];
                const refIds = f ? [...f.querySelectorAll('svg [fill^="url(#"], svg [stroke^="url(#"]')].map(n => {
                    const v = n.getAttribute('fill') && n.getAttribute('fill').startsWith('url(#')
                        ? n.getAttribute('fill') : n.getAttribute('stroke');
                    const m = /url\\(#([^)]+)\\)/.exec(v || '');
                    return m ? m[1] : '';
                }) : [];
                const refsOk = refIds.length > 0 && refIds.every(id => svgIds.includes(id));
                return {
                    flaps: flaps.length,
                    aria: f ? f.getAttribute('aria-hidden') === 'true' : false,
                    peNone: fcs ? fcs.pointerEvents === 'none' : false,
                    vis: !!(fcs && fr && fcs.display !== 'none' && fr.height > 0),
                    visIc,
                    svgIds,
                    refsOk
                };
            });
            const allIds = perCard.flatMap(c => c.svgIds);
            return {
                cardCount: cards.length,
                perCard,
                allIdsCount: allIds.length,
                uniqueIdsCount: new Set(allIds).size
            };
        }"""
        nav_on_js = """() => {
            const a = document.querySelector('header.top nav a.on');
            if (!a) return { found: false };
            const cs = getComputedStyle(a);
            const bgImg = cs.backgroundImage || '';
            const bgCol = cs.backgroundColor || '';
            const isRedRgb = (s) => {
                const ms = [...(s || '').matchAll(/rgba?\\(\\s*(\\d+)\\s*,\\s*(\\d+)\\s*,\\s*(\\d+)/g)];
                return ms.some(m => {
                    const r = +m[1], g = +m[2], b = +m[3];
                    return r >= 130 && r > g * 2 && r > b * 2;
                });
            };
            return {
                found: true,
                bgImg,
                bgCol,
                hasGrad: bgImg.includes('gradient'),
                isRedCol: isRedRgb(bgCol),
                isRedImg: isRedRgb(bgImg),
                isRed: isRedRgb(bgCol) || isRedRgb(bgImg)
            };
        }"""
        for k in THEMES:
            cls = "t" + k
            lbl = k.upper()
            s = Site(br, html, vp=(1440, 900), path=f"/?tet_try={k}&petals=0", product_list=multi_prods, wait=1800)
            flap_st = s.js(flap_check_js, cls)
            nav_st = s.js(nav_on_js)
            ck(f"{lbl} (1440×900): mỗi #grid > article có đúng 1 .{cls}-flap (aria-hidden, pointer-events:none) và không còn .{cls}-card-ic hiện ra",
               flap_st["cardCount"] >= 3
               and all(c["flaps"] == 1 and c["aria"] and c["peNone"] and c["vis"] and c["visIc"] == 0 for c in flap_st["perCard"])
               and not s.errors, (flap_st, s.errors[:2]))
            ck(f"{lbl} (1440×900): mỗi thẻ có các id SVG riêng không trùng nhau và mọi url(#…) khớp id trong thẻ",
               flap_st["cardCount"] >= 3
               and all(len(c["svgIds"]) == 3 and c["refsOk"] for c in flap_st["perCard"])
               and flap_st["allIdsCount"] == flap_st["uniqueIdsCount"]
               and flap_st["uniqueIdsCount"] == flap_st["cardCount"] * 3, flap_st)
            ck(f"{lbl} (1440×900): header.top nav a.on có background-image chứa 'gradient' và màu nền đỏ",
               nav_st.get("found") and nav_st.get("hasGrad") and nav_st.get("isRedCol") and nav_st.get("isRedImg")
               and not s.errors, (nav_st, s.errors[:2]))
            s.close()

        s = Site(br, html, vp=(1440, 900), settings={"tet_on": False}, product_list=multi_prods, wait=1600)
        nav_off = s.js(nav_on_js)
        ck("Không bật Tết (1440×900): header.top nav a.on KHÔNG phải màu đỏ",
           nav_off.get("found") and not nav_off.get("isRed") and not s.errors, (nav_off, s.errors[:2]))
        s.close()

        print("14. Hộp thoại Phong Bao Lì Xì (#99): t01 & t03 mở #modal và #topup có viền vàng / nền đỏ (Tối & Sáng), nắp ::before, không tràn ngang 390px, trừ #lwheel; tắt Tết giữ nền gốc")
        dlg_probe_js = """(ids) => {
            const parseRgb = (s) => {
                const m = /rgba?\\(\\s*(\\d+)\\s*,\\s*(\\d+)\\s*,\\s*(\\d+)/.exec(s || '');
                return m ? [+m[1], +m[2], +m[3]] : null;
            };
            const isGold = (s) => {
                const c = parseRgb(s);
                return !!c && c[0] >= 170 && c[1] >= 115 && c[2] <= 95 && c[0] > c[2] * 2;
            };
            const isRed = (s) => {
                const c = parseRgb(s);
                return !!c && c[0] >= 65 && c[0] > c[1] * 2 && c[0] > c[2] * 1.6;
            };
            const out = {};
            for (const id of ids) {
                const m = document.getElementById(id);
                const d = m && m.querySelector('.dlg');
                if (!m || !d) { out[id] = { found: false }; continue; }
                m.hidden = false;
                const cs = getComputedStyle(d);
                const bf = getComputedStyle(d, '::before');
                const ov = document.documentElement.scrollWidth > window.innerWidth;
                out[id] = {
                    found: true,
                    bg: cs.backgroundColor,
                    bgImg: cs.backgroundImage,
                    bd: cs.borderTopColor,
                    isGoldBd: isGold(cs.borderTopColor),
                    isRedBg: isRed(cs.backgroundColor),
                    bfContent: bf.content,
                    bfH: parseFloat(bf.height) || 0,
                    bfPe: bf.pointerEvents,
                    ov
                };
                m.hidden = true;
            }
            return out;
        }"""
        base_dlg = {}
        for th in ("dark", "light"):
            s = Site(br, html, vp=(1440, 900), settings={"tet_on": False}, theme=th, wait=1400)
            base_dlg[th] = s.js(dlg_probe_js, ["modal", "topup", "lwheel"])
            s.close()

        for k in THEMES:
            lbl = k.upper()
            s_dk = Site(br, html, vp=(1440, 900), path=f"/?tet_try={k}&petals=0", theme="dark", wait=1600)
            dk = s_dk.js(dlg_probe_js, ["modal", "topup", "lwheel"])
            dk_ok = all(
                dk[mid].get("found")
                and dk[mid]["isRedBg"] and dk[mid]["isGoldBd"]
                and dk[mid]["bg"] != base_dlg["dark"][mid]["bg"]
                and dk[mid]["bgImg"] != base_dlg["dark"][mid]["bgImg"]
                and dk[mid]["bfContent"] not in ("none", "") and dk[mid]["bfH"] >= 24 and dk[mid]["bfPe"] == "none"
                for mid in ("modal", "topup")
            ) and not dk["lwheel"]["isRedBg"] and not dk["lwheel"]["isGoldBd"] and not s_dk.errors
            ck(f"{lbl} bản Tối (1440×900): #modal & #topup có nền đỏ + viền vàng khác bản gốc, nắp ::before tồn tại; #lwheel giữ nguyên", dk_ok, (dk, s_dk.errors[:2]))
            s_dk.close()

            s_lt = Site(br, html, vp=(1440, 900), path=f"/?tet_try={k}&petals=0", theme="light", wait=1600)
            lt = s_lt.js(dlg_probe_js, ["modal", "topup"])
            lt_ok = all(
                lt[mid].get("found")
                and lt[mid]["isGoldBd"]
                and lt[mid]["bgImg"] != base_dlg["light"][mid]["bgImg"]
                and lt[mid]["bd"] != base_dlg["light"][mid]["bd"]
                and lt[mid]["bfContent"] not in ("none", "") and lt[mid]["bfH"] >= 24 and lt[mid]["bfPe"] == "none"
                for mid in ("modal", "topup")
            ) and not s_lt.errors
            ck(f"{lbl} bản Sáng (1440×900): #modal & #topup có nền phong bao + viền vàng khác bản gốc, nắp ::before tồn tại", lt_ok, (lt, s_lt.errors[:2]))
            s_lt.close()

            s_mb = Site(br, html, vp=(390, 844), path=f"/?tet_try={k}&petals=0", theme="dark", wait=1600)
            mb = s_mb.js(dlg_probe_js, ["modal", "topup"])
            mb_ok = all(
                mb[mid].get("found") and mb[mid]["isRedBg"] and mb[mid]["isGoldBd"]
                and mb[mid]["bfH"] >= 20 and not mb[mid]["ov"]
                for mid in ("modal", "topup")
            ) and not s_mb.errors
            ck(f"{lbl} ĐT 390×844: mở #modal & #topup không tràn ngang, nắp ::before tồn tại", mb_ok, (mb, s_mb.errors[:2]))
            s_mb.close()

        off_ok = all(
            not base_dlg[th][mid]["isRedBg"] and not base_dlg[th][mid]["isGoldBd"]
            for th in ("dark", "light") for mid in ("modal", "topup")
        )
        ck("Tết TẮT (Tối & Sáng): #modal & #topup giữ đúng nền gốc (không đỏ, không viền vàng)", off_ok, base_dlg)

        br.close()
    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
