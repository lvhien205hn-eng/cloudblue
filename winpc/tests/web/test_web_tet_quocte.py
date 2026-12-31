# -*- coding: utf-8 -*-
"""Kiểm thử mẫu T02 « Tết Dương lịch quốc tế — Happy New Year 2027 » (#146/#147/#149):
   A. Bố cục T02 (1440×900 Tối/Sáng, 390×844, 320×640, 1024×768), đồng hồ 2027, không còn dải Thế giới đón năm mới, nắp & vật treo thẻ sản phẩm.
   B. Đồng hồ giả (page.clock): 23:59:30 → tt02-live; 23:59:55 → tt02-ten; qua 00:00:01 → window.tetMidnight gọi đúng 1 lần, tt02-done, gỡ tt02-ten & hiện lại .tt02-hny-y.
   C. Ngôn ngữ: setLang("en") rồi setLang("vi") không lỗi JS, .tt02-layer đúng 1, .tt02-hny-t có chữ, không xuất hiện .tt02-world.
   D. Dọn khoá cũ: đặt localStorage cb_tt02_world="0" → sau khi giao diện chạy khoá bị xoá (null) và không lỗi JS.
   E. Chế độ nhẹ (lite=True → 0 rAF tt02*, opacity 1) và reduced_motion=True (canvas vẫn chạy rAF).
   F. Tắt xem thử (#tet-trybar button → 0 lớp /^tt02-/, 0 data-tt02*, 0 rAF & 0 lỗi trong 1,5s) + favicon cả t02 và t03 đều đổi logo Tết.
   G. Xáo trộn giao diện (7 lần tải liên tiếp không trùng liền kề + đủ 3 mẫu; renderSite()×3 giữ nguyên; tet_mix:false; tet_on:false; ?tet_try=mix&keys=t02,t01).
   H. Admin #tet-mix / #tet-mixbox / #tet-on / chặn <2 mẫu / lưu đúng 2 mẫu / bỏ #tet-on tự bỏ #tet-mix / bố cục #tet-mix-keys ở 1440.
   I. Giảm giá Năm mới (#ts-on 20%, #xs-on Noel, nhãn khách, giá hộp mua VPS GPU khớp Noel 20%, tắt Noel không tắt Năm mới, bật Noel 25%, tắt hết).
   J. Hộp mua #modal & #topup với T02 (Tối & Sáng), #lwheel có viền vàng, menu trái a.on tím hoàng gia + gradient (không đỏ), 390×844 mở #modal không tràn ngang.
   K. Điện thoại 390×844: thanh lời chào #tet-greet-banner 1 dòng gọn trong màn, đỉnh vật treo thẻ hàng đầu không chui dưới #shop .bar.
   L. Bảng màu #149 (1440×900 Tối & Sáng, PRODS_5): thẻ vps có nút .btn.main nền vàng + chữ tím đậm, .tt02-flap cao 104px không dùng flap.svg, #tet-page-cv z-index -1.
   M. Ô nhập mã #cp-code trong #cpdlg (M.1 Tối, M.2 Sáng), nút #lw-go disabled trong #lwheel (M.3), nút .btn.sm disabled trong #cpdlg .dlg (M.4).
   python winpc/tests/web/test_web_tet_quocte.py [blueroblox-site/index.html]"""
import json
import os
import sys
import time

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_web_tet as T  # noqa: E402
from test_web_tet import Site, ck, find_chrome  # noqa: E402

HTML = sys.argv[1] if len(sys.argv) > 1 else T.HTML

PRODS_5 = [
    {"id": "p-1", "cat": "vps", "name": "VPS GPU 1", "price": 360000,
     "plans": [{"days": 7, "price": 360000}, {"days": 30, "price": 1200000}], "features": ["GTX 1080"], "hot": True, "sort": 1, "manual": True, "stock": 5},
    {"id": "p-2", "cat": "vps", "name": "VPS GPU 2", "price": 240000,
     "plans": [{"days": 7, "price": 240000}], "features": ["GTX 1060"], "hot": False, "sort": 2, "manual": True, "stock": 5},
    {"id": "p-3", "cat": "vps", "name": "VPS CPU 3", "price": 180000,
     "plans": [{"days": 30, "price": 180000}], "features": ["4 vCPU"], "hot": False, "sort": 3, "manual": True, "stock": 5},
    {"id": "p-4", "cat": "vps", "name": "VPS CPU 4", "price": 150000,
     "plans": [{"days": 30, "price": 150000}], "features": ["2 vCPU"], "hot": False, "sort": 4, "manual": True, "stock": 5},
    {"id": "p-5", "cat": "vps", "name": "VPS CPU 5", "price": 120000,
     "plans": [{"days": 30, "price": 120000}], "features": ["2 vCPU"], "hot": False, "sort": 5, "manual": True, "stock": 5},
]
PRODS_2 = PRODS_5[:2]

RAF_TT02_JS = """(() => {
  const _orig = window.requestAnimationFrame.bind(window);
  window.__TT02_RAF = 0;
  window.requestAnimationFrame = function (cb) {
    const nm = cb && cb.name ? cb.name : '';
    if (/^tt02/.test(nm)) window.__TT02_RAF++;
    return _orig(cb);
  };
})();"""

MIDNIGHT_WRAP_JS = """(() => {
  window.__TET_MIDNIGHT_CALLS = 0;
  let _fn = null;
  Object.defineProperty(window, 'tetMidnight', {
    configurable: true,
    get() { return _fn; },
    set(v) {
      if (typeof v === 'function') {
        _fn = function () {
          window.__TET_MIDNIGHT_CALLS++;
          return v.apply(this, arguments);
        };
      } else {
        _fn = v;
      }
    }
  });
})();"""

ADM_RPC = """window.__FAKE_HOOK = {
  admin_tet_lixi_get: () => ({
    cfg: { on: false, season: '2027', starts_at: null, ends_at: null, days: 7, max_vnd: 0, scopes: [], need_topup: 0, prizes: [] },
    stats: { total: 0, won: 0, lost: 0, used: 0, by_pct: [] },
    recent: []
  })
}"""


class ClockSite(Site):
    """Lớp con của Site: cài page.clock trước khi goto và hỗ trợ tự đồng ý dialog."""

    def __init__(self, br, html, vp=(1320, 820), path="/", settings=None, admin=False, guest=False,
                 rpc_js="", lite=False, reduced_motion=False, wait=1400, extra_init_js="",
                 product_list=None, theme="light", clock_time=None, accept_dialogs=False):
        self.errors = []
        self.tet_reqs = []
        self.tet_full_urls = []
        ctx_kw = {
            "viewport": {"width": vp[0], "height": vp[1]},
            "locale": "vi-VN",
            "timezone_id": "Asia/Ho_Chi_Minh",
        }
        if reduced_motion:
            ctx_kw["reduced_motion"] = "reduce"
        self.ctx = br.new_context(**ctx_kw)
        prods = product_list if product_list is not None else [PRODS_5[0]]
        db = {
            "settings": [{"id": 1, "data": settings if settings is not None else {}}],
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
        self.fake = open(T.R.FAKE, encoding="utf-8").read()
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append(str(e).splitlines()[0][:240]))
        if accept_dialogs:
            self.page.on("dialog", lambda d: d.accept())
        if clock_time is not None:
            self.page.clock.install(time=clock_time)
        self.page.goto(T.ORIGIN + path, wait_until="load")
        if wait:
            self.page.wait_for_timeout(wait)


def expected_orns(n):
    yr = ["n2", "n0", "n2", "n7"]
    orn = ["star", "clock", "ball"]
    if n >= 4:
        return [yr[i] if i < 4 else orn[(i - 4) % 3] for i in range(n)]
    return [orn[i % 3] for i in range(n)]


def open_admin_sub(s, sub):
    s.js('() => { const b = document.querySelector("#adm-tabs button[data-tab=\\"site\\"]"); if (b) b.click(); }')
    s.page.wait_for_timeout(250)
    s.js('(sub) => { const b = document.querySelector("#pane-site .subtabs button[data-sub=\\"" + sub + "\\"]"); if (b) b.click(); }', sub)
    s.page.wait_for_timeout(700)


def wait_t02_ready(s, timeout=5000):
    s.page.wait_for_function(
        "() => document.documentElement.classList.contains('tt02') && !!document.querySelector('.tt02-layer')",
        timeout=timeout,
    )


def wait_tt_class(s, timeout=5000):
    s.page.wait_for_function(
        "() => [...document.documentElement.classList].some(c => /^tt\\d+$/.test(c))",
        timeout=timeout,
    )
    return s.js("() => [...document.documentElement.classList].filter(c => /^tt\\d+$/.test(c))")


def check_layout_a(s):
    """Kiểm đầy đủ bố cục T02 ở màn hiện tại."""
    wait_t02_ready(s)
    return s.js("""() => {
      const hit = (a, b) => !!a && !!b && a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
      const hny = document.querySelector('.tt02-hny');
      const hnyY = document.querySelector('.tt02-hny-y');
      const clkSvg = document.querySelector('.tt02-clk svg');
      const logo = document.querySelector('.m3h-logo .cbl-in');
      const hnyR = hny ? hny.getBoundingClientRect() : null;
      const yR = hnyY ? hnyY.getBoundingClientRect() : null;
      const yCs = hnyY ? getComputedStyle(hnyY) : null;
      const logoR = logo ? logo.getBoundingClientRect() : null;
      const cards = [...document.querySelectorAll('#grid > article')].map(c => ({
        flaps: c.querySelectorAll('.tt02-flap').length,
        o: c.dataset.tt02o || ''
      }));
      return {
        hasCls: document.documentElement.classList.contains('tt02'),
        layers: document.querySelectorAll('.tt02-layer').length,
        fx: document.querySelectorAll('canvas.tt02-fx').length,
        yVis: !!(hnyY && yCs && yCs.display !== 'none' && yCs.visibility !== 'hidden' && parseFloat(yCs.opacity) > 0 && yR.width > 0 && yR.height > 0),
        yDigits: hnyY ? (hnyY.textContent || '').replace(/\\s+/g, '') : '',
        hasClkSvg: !!clkSvg,
        hnyLogoHit: hit(hnyR, logoR),
        noWorld: !document.querySelector('.tt02-world,.tt02-wbox,.tt02-wc'),
        noText: !/Thế giới đón năm mới/.test(document.body.innerText),
        ov: document.documentElement.scrollWidth > window.innerWidth,
        sw: document.documentElement.scrollWidth,
        iw: window.innerWidth,
        gridCards: cards
      };
    }""")


def main():
    t0 = time.time()
    html = open(HTML, encoding="utf-8").read()
    chrome = find_chrome()

    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=chrome, args=["--no-sandbox"])

        # === A. Bố cục T02 ở 1440×900 Tối, 1440×900 Sáng, 390×844 + 320×640, 1024×768 + thẻ 5 món & 2 món ===
        print("A. T02 xem thử /?tet_try=t02&petals=1 ở 1440×900 (Tối & Sáng), 390×844, 320×640, 1024×768 + vật treo 5 món & 2 món")
        for label, vp, theme in (
            ("1440×900 bản Tối", (1440, 900), "dark"),
            ("1440×900 bản Sáng", (1440, 900), "light"),
            ("390×844 bản Tối", (390, 844), "dark"),
        ):
            s = Site(br, html, vp=vp, path="/?tet_try=t02&petals=1", product_list=PRODS_5, theme=theme, wait=500)
            st = check_layout_a(s)
            ok_core = (
                not s.errors
                and st["hasCls"] and st["layers"] == 1 and st["fx"] == 1
                and st["yVis"] and st["yDigits"] == "227" and st["hasClkSvg"]
                and not st["hnyLogoHit"]
                and st["noWorld"] and st["noText"]
                and not st["ov"]
            )
            ck(f"A ({label}): không lỗi JS, 1 layer, 1 canvas, 2027+đồng hồ không đè logo, không còn dải Thế giới đón năm mới, không tràn ngang",
               ok_core, (st, s.errors[:3]))
            n_cards = len(st["gridCards"])
            exp_o = expected_orns(n_cards)
            flaps_ok = n_cards == len(PRODS_5) + 1 and all(c["flaps"] == 1 for c in st["gridCards"])
            ords = [c["o"] for c in st["gridCards"]]
            ck(f"A ({label}): {n_cards} thẻ #grid > article (5 món + ĐT đám mây) mỗi thẻ 1 .tt02-flap và data-tt02o = {exp_o}",
               flaps_ok and ords == exp_o, st["gridCards"])
            s.close()

        # 2 món (+ 1 thẻ ĐT đám mây = 3 thẻ < 4): star, clock, ball
        s = Site(br, html, vp=(1440, 900), path="/?tet_try=t02&petals=0", product_list=PRODS_2, theme="dark", wait=500)
        wait_t02_ready(s)
        g2 = s.js("() => [...document.querySelectorAll('#grid > article')].map(c => ({ flaps: c.querySelectorAll('.tt02-flap').length, o: c.dataset.tt02o || '' }))")
        exp_g2 = expected_orns(len(g2))
        ck(f"A (2 món, tổng {len(g2)} thẻ < 4): mỗi thẻ 1 .tt02-flap và data-tt02o = {exp_g2}",
           not s.errors and len(g2) == len(PRODS_2) + 1 and len(g2) < 4
           and all(c["flaps"] == 1 for c in g2) and [c["o"] for c in g2] == exp_g2,
           (g2, s.errors[:2]))
        s.close()

        # Không tràn ngang thêm 320×640 và 1024×768
        ov_bad = []
        for vp in ((320, 640), (1024, 768)):
            s = Site(br, html, vp=vp, path="/?tet_try=t02&petals=1", product_list=PRODS_2, theme="dark", wait=500)
            wait_t02_ready(s)
            ov = s.js("() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth, layer: document.querySelectorAll('.tt02-layer').length })")
            if ov["sw"] > ov["iw"] or ov["layer"] != 1 or s.errors:
                ov_bad.append((vp, ov, s.errors[:2]))
            s.close()
        ck("A (320×640 & 1024×768): scrollWidth ≤ innerWidth, không lỗi JS", not ov_bad, ov_bad)

        # === B. Đồng hồ giả bằng page.clock ===
        print("B. Đồng hồ giả (page.clock): đếm ngược 23:59:30 → 23:59:55 → 00:00:01")
        s = ClockSite(br, html, vp=(1440, 900), path="/?tet_try=t02&petals=0",
                      clock_time="2026-12-31T23:59:30+07:00", extra_init_js=MIDNIGHT_WRAP_JS, wait=500)
        wait_t02_ready(s)
        pre_mid = s.js("""() => ({
          live: !!(document.querySelector('.tt02-drop') && document.querySelector('.tt02-drop').classList.contains('tt02-live')),
          ten: !!(document.querySelector('.tt02-hny') && document.querySelector('.tt02-hny').classList.contains('tt02-ten')),
          calls: window.__TET_MIDNIGHT_CALLS,
          now: Date.now()
        })""")
        ck("B (23:59:30+07:00): .tt02-drop có lớp tt02-live, chưa có tt02-ten, chưa gọi tetMidnight",
           not s.errors and pre_mid["live"] and not pre_mid["ten"] and pre_mid["calls"] == 0, (pre_mid, s.errors[:2]))
        # Nhảy tới 23:59:55 (5 giây trước nửa đêm): .tt02-hny có tt02-ten, ẩn .tt02-hny-y, chữ số 1..10, font-size ≥ 46px
        to_55 = s.js("() => Math.max(1000, Date.parse('2026-12-31T23:59:55+07:00') - Date.now())")
        s.page.clock.fast_forward(int(to_55))
        ten_st = s.js("""() => {
          const hny = document.querySelector('.tt02-hny');
          const y = document.querySelector('.tt02-hny-y');
          const t = document.querySelector('.tt02-hny-t');
          return {
            ten: !!(hny && hny.classList.contains('tt02-ten')),
            yDisp: y ? getComputedStyle(y).display : '',
            tTxt: t ? (t.textContent || '').trim() : '',
            tFs: t ? parseFloat(getComputedStyle(t).fontSize) : 0
          };
        }""")
        ck("B (23:59:55, 5s trước nửa đêm): .tt02-hny có tt02-ten, ẩn .tt02-hny-y, .tt02-hny-t là số 1..10 và font-size ≥ 46px",
           not s.errors and ten_st["ten"] and ten_st["yDisp"] == "none"
           and ten_st["tTxt"].isdigit() and 1 <= int(ten_st["tTxt"]) <= 10
           and ten_st["tFs"] >= 46, (ten_st, s.errors[:2]))
        # Nhảy tới 23:59:59 (vẫn > 0) để tt02Sec cập nhật trước giao thừa, rồi bước qua 00:00:01 và 00:00:03
        to_59 = s.js("() => Math.max(1000, Date.parse('2026-12-31T23:59:59+07:00') - Date.now())")
        s.page.clock.fast_forward(int(to_59))
        s.page.clock.fast_forward(2000)   # 00:00:01 ngày 1/1
        s.page.clock.fast_forward(2000)   # 00:00:03 ngày 1/1 (xác nhận không gọi lần 2)
        post_mid = s.js("""() => {
          const drop = document.querySelector('.tt02-drop');
          const hny = document.querySelector('.tt02-hny');
          const y = document.querySelector('.tt02-hny-y');
          return {
            calls: window.__TET_MIDNIGHT_CALLS,
            done: !!(drop && drop.classList.contains('tt02-done')),
            live: !!(drop && drop.classList.contains('tt02-live')),
            ten: !!(hny && hny.classList.contains('tt02-ten')),
            yDisp: y ? getComputedStyle(y).display : '',
            yH: y ? y.getBoundingClientRect().height : 0
          };
        }""")
        ck("B (qua 00:00:01 ngày 1/1): window.tetMidnight gọi đúng 1 lần, tt02-done, gỡ tt02-ten & hiện lại .tt02-hny-y",
           not s.errors and post_mid["calls"] == 1 and post_mid["done"] and not post_mid["live"]
           and not post_mid["ten"] and post_mid["yDisp"] != "none" and post_mid["yH"] > 0, (post_mid, s.errors[:2]))
        s.close()

        # === C. Ngôn ngữ ===
        print("C. Ngôn ngữ: setLang('en') ↔ setLang('vi')")
        s = Site(br, html, vp=(1440, 900), path="/?tet_try=t02&petals=0", wait=500)
        wait_t02_ready(s)
        lang_probe = """() => {
          const t = document.querySelector('.tt02-hny-t');
          return {
            layers: document.querySelectorAll('.tt02-layer').length,
            hnyTxt: t ? (t.textContent || '').trim() : '',
            noWorld: !document.querySelector('.tt02-world')
          };
        }"""
        s.js("() => setLang('en')")
        s.page.wait_for_timeout(200)
        en = s.js(lang_probe)
        s.js("() => setLang('vi')")
        s.page.wait_for_timeout(200)
        vi = s.js(lang_probe)
        ck("C: setLang('en') rồi setLang('vi') không lỗi JS, .tt02-layer đúng 1, .tt02-hny-t có chữ, không xuất hiện .tt02-world",
           not s.errors
           and en["layers"] == 1 and len(en["hnyTxt"]) > 0 and en["noWorld"]
           and vi["layers"] == 1 and len(vi["hnyTxt"]) > 0 and vi["noWorld"], (en, vi, s.errors[:2]))
        s.close()

        # === D. Dọn khoá cũ cb_tt02_world ===
        print("D. Dọn khoá cũ localStorage cb_tt02_world khi T02 chạy")
        seed_old_world_js = """(() => {
          try {
            if (!sessionStorage.getItem('__test_seed_w')) {
              sessionStorage.setItem('__test_seed_w', '1');
              localStorage.setItem('cb_tt02_world', '0');
            }
          } catch (e) {}
        })();"""
        s = Site(br, html, vp=(1440, 900), path="/?tet_try=t02&petals=0", wait=500, extra_init_js=seed_old_world_js)
        wait_t02_ready(s)
        d_ls = s.js("() => localStorage.getItem('cb_tt02_world')")
        ck("D: đặt sẵn localStorage cb_tt02_world='0' → sau khi T02 chạy khoá đã bị xoá (null) và không lỗi JS",
           not s.errors and d_ls is None, (d_ls, s.errors[:2]))
        s.close()

        # === E. Chế độ nhẹ (lite=True) & reduced_motion=True ===
        print("E. Chế độ nhẹ (lite=True) và reduced_motion=True")
        s = Site(br, html, vp=(1440, 900), path="/?tet_try=t02&petals=0", lite=True, wait=1400, extra_init_js=RAF_TT02_JS)
        wait_t02_ready(s)
        e_lite = s.js("""() => {
          const t = document.querySelector('.tt02-hny-t');
          const y = document.querySelector('.tt02-hny-y');
          const ds = [...document.querySelectorAll('.tt02-hny-y .tt02-d')];
          return {
            raf: window.__TT02_RAF,
            hasCv: !!document.querySelector('canvas.tt02-fx'),
            tOp: t ? parseFloat(getComputedStyle(t).opacity) : -1,
            yOp: y ? parseFloat(getComputedStyle(y).opacity) : -1,
            dOps: ds.map(d => parseFloat(getComputedStyle(d).opacity))
          };
        }""")
        ck("E (lite=True): canvas 0 rAF tên tt02*, chữ & số opacity 1",
           not s.errors and e_lite["hasCv"] and e_lite["raf"] == 0
           and e_lite["tOp"] == 1 and e_lite["yOp"] == 1
           and len(e_lite["dOps"]) >= 3 and all(o == 1 for o in e_lite["dOps"]), (e_lite, s.errors[:2]))
        s.close()

        s = Site(br, html, vp=(1440, 900), path="/?tet_try=t02&petals=0", reduced_motion=True, wait=1400, extra_init_js=RAF_TT02_JS)
        wait_t02_ready(s)
        e_rm = s.js("() => ({ raf: window.__TT02_RAF, hasCv: !!document.querySelector('canvas.tt02-fx') })")
        ck("E (reduced_motion=True, không lite): canvas vẫn chạy rAF tt02*",
           not s.errors and e_rm["hasCv"] and e_rm["raf"] > 0, (e_rm, s.errors[:2]))
        s.close()

        # === F. Tắt xem thử + biểu tượng tab ===
        print("F. Tắt xem thử (#tet-trybar button) sạch DOM/dataset/rAF/lỗi + favicon cả t02 và t03 đều đổi logo Tết")
        fav_probe = """() => ({
          icons: [...document.querySelectorAll('link[rel~="icon"]')].map(l => ({ id: l.id || '', href: l.getAttribute('href') || '' })),
          tetFav: document.getElementById('tet-favicon') ? document.getElementById('tet-favicon').getAttribute('href') : null,
          apple: (document.querySelector('link[rel="apple-touch-icon"]') || {}).getAttribute ? document.querySelector('link[rel="apple-touch-icon"]').getAttribute('href') : null
        })"""
        s_off = Site(br, html, vp=(1440, 900), settings={"tet_on": False}, wait=1000)
        fav_off = s_off.js(fav_probe)
        s_off.close()

        s = Site(br, html, vp=(1440, 900), path="/?tet_try=t02&petals=0", product_list=PRODS_5, wait=1400, extra_init_js=RAF_TT02_JS)
        wait_t02_ready(s)
        fav_t02 = s.js(fav_probe)
        raf_on = s.js("() => window.__TT02_RAF")
        s.page.click("#tet-trybar button")
        s.page.wait_for_timeout(200)
        s.js("() => { window.__TT02_RAF = 0; }")
        s.page.wait_for_timeout(1500)
        f_off = s.js("""() => {
          const all = [...document.querySelectorAll('*')];
          const clsLeft = all.filter(e => [...e.classList].some(c => /^tt02-/.test(c))).length;
          const dsLeft = all.filter(e => Object.keys(e.dataset || {}).some(k => /^tt02/.test(k))).length;
          return {
            htmlCls: document.documentElement.classList.contains('tt02'),
            clsLeft,
            dsLeft,
            raf: window.__TT02_RAF
          };
        }""")
        ck("F: tắt xem thử T02 → 0 lớp /^tt02-/, 0 data-tt02*, 0 rAF và 0 lỗi trong 1,5 giây",
           raf_on > 0 and not f_off["htmlCls"] and f_off["clsLeft"] == 0 and f_off["dsLeft"] == 0
           and f_off["raf"] == 0 and not s.errors, (raf_on, f_off, s.errors))
        s.close()

        s_t03 = Site(br, html, vp=(1440, 900), path="/?tet_try=t03&petals=0", wait=1200)
        fav_t03 = s_t03.js(fav_probe)
        s_t03.close()
        ck("F: biểu tượng tab khi xem thử cả t02 và t03 đều đổi sang logo Tết (lúc tắt vẫn giữ nguyên)",
           fav_off["tetFav"] is None and fav_off["apple"] == "/apple-touch-icon.png"
           and fav_t02["tetFav"] is not None and "/tet/logo-tet-192.png" in fav_t02["tetFav"]
           and fav_t02["apple"] is not None and "/tet/logo-tet-180.png" in fav_t02["apple"]
           and fav_t03["tetFav"] is not None and "/tet/logo-tet-192.png" in fav_t03["tetFav"]
           and fav_t03["apple"] is not None and "/tet/logo-tet-180.png" in fav_t03["apple"],
           {"off": fav_off, "t02": fav_t02, "t03": fav_t03})

        # === G. Xáo trộn ===
        print("G. Xáo trộn giao diện (settings + renderSite×3 + tet_mix:false + tet_on:false + ?tet_try=mix)")
        mix_settings = {"tet_on": True, "tet_theme": "t03", "tet_mix": True, "tet_mix_keys": ["t02", "t03", "t01"], "tet_petals": False}
        s = Site(br, html, vp=(1280, 800), settings=mix_settings, wait=800)
        seq = []
        for i in range(7):
            if i > 0:
                s.page.reload(wait_until="load")
            cls_list = wait_tt_class(s)
            seq.append(cls_list[0] if len(cls_list) == 1 else ",".join(cls_list))
        no_adj_dup = len(seq) == 7 and all(seq[i] != seq[i - 1] for i in range(1, len(seq)))
        all_3 = set(seq) == {"tt01", "tt02", "tt03"}
        # Trong 1 lần tải, gọi renderSite() 3 lần → mẫu giữ nguyên
        stay = []
        for _ in range(3):
            s.js("() => renderSite()")
            s.page.wait_for_timeout(150)
            stay.append(s.js("() => [...document.documentElement.classList].filter(c => /^tt\\d+$/.test(c))"))
        ck("G (xáo trộn 7 lần): không trùng lần ngay trước, đủ cả 3 mẫu {tt01, tt02, tt03}; gọi renderSite() 3 lần giữ nguyên mẫu",
           not s.errors and no_adj_dup and all_3 and all(x == [seq[-1]] for x in stay),
           {"seq": seq, "stay": stay, "err": s.errors[:2]})
        s.close()

        # tet_mix: false → luôn t03
        s = Site(br, html, vp=(1280, 800), settings={**mix_settings, "tet_mix": False}, wait=800)
        seq_nomix = []
        for i in range(3):
            if i > 0:
                s.page.reload(wait_until="load")
            seq_nomix.append(wait_tt_class(s))
        ck("G (tet_mix: false): luôn giữ đúng mẫu t03",
           not s.errors and all(x == ["tt03"] for x in seq_nomix), (seq_nomix, s.errors[:2]))
        s.close()

        # tet_on: false + tet_mix: true → không có mẫu nào
        s = Site(br, html, vp=(1280, 800), settings={**mix_settings, "tet_on": False}, wait=1000)
        off_mix = s.js("() => ({ cls: [...document.documentElement.classList].filter(c => /^tt\\d+$/.test(c)), live: tetLive() })")
        ck("G (tet_on: false + tet_mix: true): không có mẫu nào",
           not s.errors and not off_mix["cls"] and off_mix["live"] is None, (off_mix, s.errors[:2]))
        s.close()

        # Xem thử /?tet_try=mix&keys=t02,t01 tải lại 4 lần
        s = Site(br, html, vp=(1280, 800), path="/?tet_try=mix&keys=t02,t01&petals=0", settings={"tet_on": False}, wait=800)
        p_seq, bars = [], []
        for i in range(4):
            if i > 0:
                s.page.reload(wait_until="load")
            cls_list = wait_tt_class(s)
            p_seq.append(cls_list[0] if len(cls_list) == 1 else ",".join(cls_list))
            bars.append(s.js("() => (document.getElementById('tet-trybar') || {}).textContent || ''"))
        p_alt = len(p_seq) == 4 and set(p_seq) == {"tt02", "tt01"} and all(p_seq[i] != p_seq[i - 1] for i in range(1, len(p_seq)))
        ck("G (/?tet_try=mix&keys=t02,t01 × 4 lần): chỉ t02/t01 luân phiên, thanh xem thử có chữ « xáo trộn »",
           not s.errors and p_alt and all("xáo trộn" in b for b in bars),
           {"p_seq": p_seq, "bars": bars, "err": s.errors[:2]})
        s.close()

        # === H. Admin #tet-mix ===
        print("H. Admin subtab 🧧 Tết: #tet-mix, #tet-mixbox 3 ô, bố cục 1 dòng ở 1440, tự tích #tet-on, chặn <2 ô, lưu 2 ô, bỏ #tet-on tự bỏ #tet-mix")
        s = ClockSite(br, html, vp=(1440, 900), path="/admin", admin=True, settings={"tet_on": False},
                      rpc_js=ADM_RPC, wait=1500, accept_dialogs=True)
        open_admin_sub(s, "tet")
        # Tích #tet-mix
        s.js("""() => {
          const m = document.getElementById('tet-mix');
          m.checked = true;
          m.dispatchEvent(new Event('change', { bubbles: true }));
        }""")
        s.page.wait_for_timeout(150)
        h1 = s.js("""() => {
          const lbs = [...document.querySelectorAll('#tet-mix-keys label')].map(lb => {
            const inp = lb.querySelector('input');
            const lr = lb.getBoundingClientRect();
            const ir = inp ? inp.getBoundingClientRect() : null;
            const tn = [...lb.childNodes].find(n => n.nodeType === 3 && n.textContent.trim());
            let gap = -1;
            if (tn && ir) {
              const r = document.createRange();
              const idx = tn.textContent.search(/\\S/);
              r.setStart(tn, idx >= 0 ? idx : 0);
              r.setEnd(tn, tn.textContent.length);
              gap = Math.round((r.getBoundingClientRect().left - ir.right) * 10) / 10;
            }
            return { h: Math.round(lr.height * 10) / 10, gap };
          });
          return {
            hasMix: !!document.getElementById('tet-mix'),
            mixChecked: !!(document.getElementById('tet-mix') && document.getElementById('tet-mix').checked),
            boxHidden: !!(document.getElementById('tet-mixbox') && document.getElementById('tet-mixbox').hidden),
            boxes: [...document.querySelectorAll('#tet-mix-keys input[type="checkbox"]')].map(x => ({ v: x.value, c: x.checked })),
            onChecked: !!(document.getElementById('tet-on') && document.getElementById('tet-on').checked),
            lbs
          };
        }""")
        ck("H: tích #tet-mix → #tet-mixbox hiện đủ 3 ô và tự tích #tet-on",
           h1["hasMix"] and h1["mixChecked"] and not h1["boxHidden"]
           and [b["v"] for b in h1["boxes"]] == ["t02", "t03", "t01"]
           and h1["onChecked"], h1)
        ck("H (1440): mỗi label trong #tet-mix-keys cao ≤ 32px và ô tích cách chữ ≤ 14px",
           len(h1["lbs"]) == 3 and all(0 < x["h"] <= 32 and 0 <= x["gap"] <= 14 for x in h1["lbs"]), h1["lbs"])

        # Bỏ bớt còn 1 ô rồi bấm Lưu → báo lỗi, không lưu
        upd_before = s.js("""() => (window.__FAKE && window.__FAKE.calls || []).filter(
          c => c.kind === 'from' && c.table === 'settings' && c.op === 'update'
        ).length""")
        s.js("""() => {
          const ins = [...document.querySelectorAll('#tet-mix-keys input[type="checkbox"]')];
          ins.forEach((x, idx) => { x.checked = idx === 0; });
        }""")
        s.page.click("#tet-save")
        s.page.wait_for_timeout(350)
        h_err = s.js("""() => ({
          updCount: (window.__FAKE && window.__FAKE.calls || []).filter(
            c => c.kind === 'from' && c.table === 'settings' && c.op === 'update'
          ).length,
          toast: (document.getElementById('toast') || {}).textContent || ''
        })""")
        ck("H: chỉ chọn 1 ô rồi bấm Lưu → báo lỗi và KHÔNG lưu settings",
           h_err["updCount"] == upd_before and "ít nhất 2" in h_err["toast"], (upd_before, h_err))

        # Đủ 2 ô (t02, t01) → bấm Lưu (tự đồng ý confirm)
        s.js("""() => {
          const ins = [...document.querySelectorAll('#tet-mix-keys input[type="checkbox"]')];
          ins.forEach(x => { x.checked = (x.value === 't02' || x.value === 't01'); });
        }""")
        s.page.click("#tet-save")
        s.page.wait_for_timeout(500)
        h_ok = s.js("""() => {
          const calls = (window.__FAKE && window.__FAKE.calls || []).filter(
            c => c.kind === 'from' && c.table === 'settings' && c.op === 'update'
          );
          const last = calls.length ? calls[calls.length - 1] : null;
          return { count: calls.length, data: last && last.val ? last.val.data : null };
        }""")
        d_saved = h_ok["data"] or {}
        ck("H: đủ 2 ô → lưu đúng tet_mix: true, tet_mix_keys: ['t02', 't01'], tet_on: true",
           h_ok["count"] == upd_before + 1
           and d_saved.get("tet_mix") is True
           and d_saved.get("tet_mix_keys") == ["t02", "t01"]
           and d_saved.get("tet_on") is True, h_ok)

        # Bỏ tích #tet-on → #tet-mix tự bỏ
        s.js("""() => {
          const on = document.getElementById('tet-on');
          on.checked = false;
          on.dispatchEvent(new Event('change', { bubbles: true }));
        }""")
        s.page.wait_for_timeout(150)
        h_off = s.js("""() => ({
          onChecked: document.getElementById('tet-on').checked,
          mixChecked: document.getElementById('tet-mix').checked,
          boxHidden: document.getElementById('tet-mixbox').hidden
        })""")
        ck("H: bỏ tích #tet-on → #tet-mix tự bỏ và ẩn #tet-mixbox",
           not s.errors and not h_off["onChecked"] and not h_off["mixChecked"] and h_off["boxHidden"],
           (h_off, s.errors[:2]))
        s.close()

        # === I. Giảm giá Năm mới ===
        print("I. Giảm giá Năm mới (xmas_sale_v: 91): admin #ts-on / #xs-on, nhãn khách, giá VPS GPU khớp Noel 20%, bảo vệ tắt chéo")
        s = ClockSite(br, html, vp=(1320, 820), path="/admin", admin=True, settings={"xmas_sale_v": 91},
                      rpc_js=ADM_RPC, wait=1500, accept_dialogs=True)
        open_admin_sub(s, "tet")
        s.js("""() => {
          document.getElementById('ts-on').checked = true;
          document.getElementById('ts-pct').value = '20';
        }""")
        s.page.click("#ts-save")
        s.page.wait_for_timeout(500)
        i_save1 = s.js("""() => {
          const calls = (window.__FAKE && window.__FAKE.calls || []).filter(
            c => c.kind === 'from' && c.table === 'settings' && c.op === 'update'
          );
          const last = calls.length ? calls[calls.length - 1] : null;
          return last && last.val ? last.val.data : null;
        }""")
        ck("I (Admin): bật #ts-on 20% rồi Lưu → xmas_sale: true, xmas_sale_pct: 20, xmas_sale_by: 'tet'",
           bool(i_save1) and i_save1.get("xmas_sale") is True and i_save1.get("xmas_sale_pct") == 20
           and i_save1.get("xmas_sale_by") == "tet", i_save1)

        # Mở subtab Noel → #xs-on đọc là tắt và ghi chú nói giảm giá Năm mới đang chạy
        open_admin_sub(s, "noel")
        i_noel = s.js("""() => ({
          xsOn: document.getElementById('xs-on').checked,
          xsState: (document.getElementById('xs-state') || {}).textContent || ''
        })""")
        ck("I (Admin): mục Noel thấy #xs-on tắt và ghi chú báo giảm giá Năm mới đang chạy",
           i_noel["xsOn"] is False and "Năm mới" in i_noel["xsState"] and "đang chạy" in i_noel["xsState"], i_noel)

        # Tắt ở mục Noel khi Năm mới đang chạy KHÔNG làm tắt giảm giá Năm mới
        s.page.click("#xs-save")
        s.page.wait_for_timeout(500)
        i_keep = s.js("""() => ({
          sale: SITE.xmas_sale,
          pct: SITE.xmas_sale_pct,
          by: SITE.xmas_sale_by,
          tsOn: document.getElementById('ts-on').checked
        })""")
        ck("I (Admin): lưu tắt ở mục Noel khi Năm mới đang chạy KHÔNG làm tắt giảm giá Năm mới",
           i_keep["sale"] is True and i_keep["pct"] == 20 and i_keep["by"] == "tet" and i_keep["tsOn"] is True, i_keep)

        # Bật Noel 25% → xmas_sale_by: "noel"
        s.js("""() => {
          document.getElementById('xs-on').checked = true;
          document.getElementById('xs-pct').value = '25';
        }""")
        s.page.click("#xs-save")
        s.page.wait_for_timeout(500)
        i_save2 = s.js("""() => {
          const calls = (window.__FAKE && window.__FAKE.calls || []).filter(
            c => c.kind === 'from' && c.table === 'settings' && c.op === 'update'
          );
          const last = calls.length ? calls[calls.length - 1] : null;
          return last && last.val ? last.val.data : null;
        }""")
        ck("I (Admin): bật Noel 25% → xmas_sale: true, xmas_sale_pct: 25, xmas_sale_by: 'noel'",
           not s.errors and bool(i_save2) and i_save2.get("xmas_sale") is True
           and i_save2.get("xmas_sale_pct") == 25 and i_save2.get("xmas_sale_by") == "noel",
           (i_save2, s.errors[:2]))
        s.close()

        # Trang khách: so sánh Năm mới 20% vs Noel 20%, Noel 25%, và tắt
        def probe_customer_sale(settings):
            sc = Site(br, html, vp=(1320, 820), settings=settings, product_list=[PRODS_5[0]], wait=1100)
            card_info = sc.js("""() => {
              const card = document.querySelector('#grid > article');
              const tags = [...document.querySelectorAll('#grid .xs-tag')].map(e => (e.textContent || '').trim());
              return {
                cardTxt: card ? (card.textContent || '') : '',
                tags
              };
            }""")
            sc.js("() => openBuy('p-1')")
            sc.page.wait_for_timeout(300)
            buy_info = sc.js("""() => ({
              plans: [...document.querySelectorAll('#m-plans button')].map(b => [
                (b.querySelector('b') || {}).innerText || '',
                (b.querySelector('s') || {}).innerText || '',
                (b.querySelector('small') || {}).innerText || ''
              ]),
              total: (document.getElementById('m-total') || {}).innerText || '',
              qd: (document.getElementById('m-qd') || {}).innerText || ''
            })""")
            errs = list(sc.errors)
            sc.close()
            return card_info, buy_info, errs

        ny20_card, ny20_buy, ny20_err = probe_customer_sale(
            {"xmas_sale_v": 91, "xmas_sale": True, "xmas_sale_pct": 20, "xmas_sale_by": "tet"}
        )
        nl20_card, nl20_buy, nl20_err = probe_customer_sale(
            {"xmas_sale_v": 91, "xmas_sale": True, "xmas_sale_pct": 20, "xmas_sale_by": "noel"}
        )
        ck("I (Khách Năm mới 20%): thẻ sản phẩm có « Năm mới giảm 20% », không chữ « Noel »; hộp mua VPS GPU trừ đúng 20% (360k→288k, 1.2M→960k) và khớp giá Noel 20%",
           not ny20_err and not nl20_err
           and any("Năm mới giảm 20%" in t for t in ny20_card["tags"])
           and "Noel" not in ny20_card["cardTxt"]
           and "Noel" not in ny20_buy["qd"]
           and "960.000đ" in ny20_buy["total"]
           and len(ny20_buy["plans"]) == 2
           and ny20_buy["plans"][0][1] == "360.000đ" and "288.000đ" in ny20_buy["plans"][0][2]
           and ny20_buy["plans"][1][1] == "1.200.000đ" and "960.000đ" in ny20_buy["plans"][1][2]
           and ny20_buy["plans"] == nl20_buy["plans"]
           and ny20_buy["total"] == nl20_buy["total"],
           {"ny20_card": ny20_card, "ny20_buy": ny20_buy, "nl20_buy": nl20_buy, "err": ny20_err + nl20_err})

        nl25_card, _, nl25_err = probe_customer_sale(
            {"xmas_sale_v": 91, "xmas_sale": True, "xmas_sale_pct": 25, "xmas_sale_by": "noel"}
        )
        ck("I (Khách Noel 25%): nhãn trở lại « Noel giảm 25% »",
           not nl25_err and any("Noel giảm 25%" in t for t in nl25_card["tags"]), (nl25_card, nl25_err))

        off_card, _, off_err = probe_customer_sale({"xmas_sale_v": 91, "xmas_sale": False})
        ck("I (Khách không bật giảm giá): không có nhãn .xs-tag",
           not off_err and not off_card["tags"] and "Năm mới giảm" not in off_card["cardTxt"] and "Noel giảm" not in off_card["cardTxt"],
           (off_card, off_err))

        # === J. Hộp thoại #modal & #topup và menu trái a.on với T02 (Tối, Sáng, 390×844) ===
        print("J. Hộp mua #modal & #topup + menu trái a.on với T02 (Tối, Sáng, 390×844)")
        j_probe_js = """(ids) => {
          const parseRgb = (s) => {
            const m = /rgba?\\(\\s*(\\d+)\\s*,\\s*(\\d+)\\s*,\\s*(\\d+)/.exec(s || '');
            return m ? [+m[1], +m[2], +m[3]] : null;
          };
          const isNightBlue = (s) => {
            const c = parseRgb(s);
            return !!c && c[2] >= 40 && c[2] > c[0] && c[2] > c[1] && c[0] < 120;
          };
          const isWhiteBlue = (s) => {
            const c = parseRgb(s);
            return !!c && c[0] >= 220 && c[1] >= 225 && c[2] >= 240 && c[2] >= c[1] && c[2] >= c[0];
          };
          const isGold = (s) => {
            const c = parseRgb(s);
            return !!c && c[0] >= 170 && c[1] >= 115 && c[2] <= 130 && c[0] > c[2] * 1.8;
          };
          const isRed = (s) => {
            const c = parseRgb(s);
            return !!c && c[0] >= 65 && c[0] > c[1] * 2 && c[0] > c[2] * 1.6;
          };
          const out = { dlgs: {}, nav: null };
          for (const id of ids) {
            const m = document.getElementById(id);
            const d = m && m.querySelector('.dlg');
            if (!m || !d) { out.dlgs[id] = { found: false }; continue; }
            m.hidden = false;
            const cs = getComputedStyle(d);
            const bf = getComputedStyle(d, '::before');
            const ov = document.documentElement.scrollWidth > window.innerWidth;
            out.dlgs[id] = {
              found: true,
              bg: cs.backgroundColor,
              bgImg: cs.backgroundImage,
              bd: cs.borderTopColor,
              isNightBlueBg: isNightBlue(cs.backgroundColor),
              isWhiteBlueBg: isWhiteBlue(cs.backgroundColor),
              isGoldBd: isGold(cs.borderTopColor),
              bfContent: bf.content,
              bfH: parseFloat(bf.height) || 0,
              bfPe: bf.pointerEvents,
              ov
            };
            m.hidden = true;
          }
          const navOn = document.querySelector('header.top nav a.on');
          if (navOn) {
            const ncs = getComputedStyle(navOn);
            out.nav = {
              bg: ncs.backgroundColor,
              bgImg: ncs.backgroundImage,
              isNightBlue: isNightBlue(ncs.backgroundColor),
              isRed: isRed(ncs.backgroundColor),
              hasGrad: /gradient/i.test(ncs.backgroundImage || '')
            };
          }
          return out;
        }"""
        s_dk = Site(br, html, vp=(1440, 900), path="/?tet_try=t02&petals=0", theme="dark", wait=500)
        wait_t02_ready(s_dk)
        j_dk = s_dk.js(j_probe_js, ["modal", "topup", "lwheel"])
        ck("J (T02 bản Tối 1440): #modal & #topup nền tím hoàng gia + viền vàng + nắp ::before; #lwheel có viền vàng; menu trái a.on tím hoàng gia + gradient, không đỏ",
           not s_dk.errors
           and all(
               j_dk["dlgs"][mid].get("found")
               and j_dk["dlgs"][mid]["isNightBlueBg"] and j_dk["dlgs"][mid]["isGoldBd"]
               and j_dk["dlgs"][mid]["bfContent"] not in ("none", "")
               and j_dk["dlgs"][mid]["bfH"] >= 24 and j_dk["dlgs"][mid]["bfPe"] == "none"
               for mid in ("modal", "topup")
           )
           and j_dk["dlgs"]["lwheel"]["isGoldBd"]
           and bool(j_dk["nav"]) and j_dk["nav"]["isNightBlue"] and not j_dk["nav"]["isRed"] and j_dk["nav"]["hasGrad"],
           (j_dk, s_dk.errors[:2]))
        s_dk.close()

        s_lt = Site(br, html, vp=(1440, 900), path="/?tet_try=t02&petals=0", theme="light", wait=500)
        wait_t02_ready(s_lt)
        j_lt = s_lt.js(j_probe_js, ["modal", "topup"])
        ck("J (T02 bản Sáng 1440): #modal & #topup nền trắng xanh + viền vàng + nắp ::before; menu trái a.on tím hoàng gia + gradient, không đỏ",
           not s_lt.errors
           and all(
               j_lt["dlgs"][mid].get("found")
               and j_lt["dlgs"][mid]["isWhiteBlueBg"] and j_lt["dlgs"][mid]["isGoldBd"]
               and j_lt["dlgs"][mid]["bfContent"] not in ("none", "")
               and j_lt["dlgs"][mid]["bfH"] >= 24 and j_lt["dlgs"][mid]["bfPe"] == "none"
               for mid in ("modal", "topup")
           )
           and bool(j_lt["nav"]) and j_lt["nav"]["isNightBlue"] and not j_lt["nav"]["isRed"] and j_lt["nav"]["hasGrad"],
           (j_lt, s_lt.errors[:2]))
        s_lt.close()

        # === K. Điện thoại 390×844: #modal không tràn ngang, #tet-greet-banner 1 dòng, vật treo ≥ đáy .bar − 2px ===
        print("K. Điện thoại 390×844: #modal không tràn ngang, #tet-greet-banner 1 dòng, vật treo thẻ hàng đầu")
        s_m = Site(br, html, vp=(390, 844), path="/?tet_try=t02&petals=0", product_list=PRODS_5, theme="dark", wait=500)
        wait_t02_ready(s_m)
        j_mb = s_m.js(j_probe_js, ["modal"])
        ck("J (T02 ĐT 390×844): mở #modal không tràn ngang, nền tím hoàng gia, viền vàng, có nắp ::before",
           not s_m.errors and j_mb["dlgs"]["modal"].get("found")
           and not j_mb["dlgs"]["modal"]["ov"]
           and j_mb["dlgs"]["modal"]["isNightBlueBg"] and j_mb["dlgs"]["modal"]["isGoldBd"]
           and j_mb["dlgs"]["modal"]["bfH"] >= 20, (j_mb, s_m.errors[:2]))

        k_390 = s_m.js("""() => {
          if (typeof tetGreetShow === 'function') tetGreetShow(5000);
          const bn = document.getElementById('tet-greet-banner');
          const bnr = bn ? bn.getBoundingClientRect() : null;
          if (typeof tetGreetClear === 'function') tetGreetClear();
          const bar = document.querySelector('#shop .bar');
          const card = document.querySelector('#grid > article.m3-row');
          const barR = bar ? bar.getBoundingClientRect() : null;
          const cardR = card ? card.getBoundingClientRect() : null;
          const bfTop = card ? parseFloat(getComputedStyle(card, '::before').top) : NaN;
          return {
            iw: window.innerWidth,
            bn: bnr ? { left: bnr.left, right: bnr.right, h: Math.round(bnr.height * 10) / 10 } : null,
            ornTop: (cardR && !Number.isNaN(bfTop)) ? Math.round((cardR.top + bfTop) * 10) / 10 : null,
            barBot: barR ? Math.round(barR.bottom * 10) / 10 : null,
            bfTop
          };
        }""")
        ck("K (390×844): #tet-greet-banner 1 dòng (cao ≤ 48px) và nằm gọn trong màn",
           not s_m.errors and bool(k_390["bn"])
           and 0 < k_390["bn"]["h"] <= 48
           and k_390["bn"]["left"] >= 0 and k_390["bn"]["right"] <= k_390["iw"],
           (k_390, s_m.errors[:2]))
        ck("K (390×844): đỉnh vật treo thẻ hàng đầu (card.top + ::before.top) ≥ đáy #shop .bar − 2px",
           k_390["ornTop"] is not None and k_390["barBot"] is not None
           and k_390["ornTop"] >= k_390["barBot"] - 2, k_390)
        s_m.close()

        # === L. Bảng màu #149 (1440×900, Tối & Sáng, PRODS_5) ===
        print("L. Bảng màu #149 (1440×900 Tối & Sáng, PRODS_5): nút chính thẻ vps, nắp .tt02-flap, #tet-page-cv z-index -1")
        for label, theme in (("bản Tối", "dark"), ("bản Sáng", "light")):
            s_l = Site(br, html, vp=(1440, 900), path="/?tet_try=t02&petals=1", product_list=PRODS_5, theme=theme, wait=500)
            wait_t02_ready(s_l)
            try:
                s_l.page.wait_for_function("() => !!document.getElementById('tet-page-cv')", timeout=4000)
            except Exception:
                pass
            l_st = s_l.js("""() => {
              const vps = document.querySelector('#grid > article.m3-row.vps');
              const btn = vps ? vps.querySelector('.m3-box > .btn.main') : null;
              const flap = vps ? vps.querySelector('.tt02-flap') : document.querySelector('.tt02-flap');
              const cv = document.getElementById('tet-page-cv');
              const bcs = btn ? getComputedStyle(btn) : null;
              const fcs = flap ? getComputedStyle(flap) : null;
              const fr = flap ? flap.getBoundingClientRect() : null;
              const ccs = cv ? getComputedStyle(cv) : null;
              return {
                hasVps: !!vps,
                btnBgImg: bcs ? bcs.backgroundImage : '',
                btnCol: bcs ? bcs.color : '',
                hasFlap: !!flap,
                flapH: fr ? Math.round(fr.height) : 0,
                flapCssH: fcs ? fcs.height : '',
                flapBgImg: fcs ? fcs.backgroundImage : '',
                hasPageCv: !!cv,
                pageCvZi: ccs ? ccs.zIndex : null
              };
            }""")
            ck(f"L ({label} 1440×900): thẻ vps .m3-box>.btn.main nền vàng + chữ rgb(26, 20, 70), .tt02-flap cao 104px không chứa flap.svg, #tet-page-cv z-index -1",
               not s_l.errors
               and l_st["hasVps"]
               and "rgb(255, 217, 128)" in l_st["btnBgImg"]
               and l_st["btnCol"] == "rgb(26, 20, 70)"
               and l_st["hasFlap"] and l_st["flapH"] == 104 and l_st["flapCssH"] == "104px"
               and "flap.svg" not in l_st["flapBgImg"]
               and (not l_st["hasPageCv"] or l_st["pageCvZi"] == "-1"),
               (l_st, s_l.errors[:2]))
            s_l.close()

        # === M. Ô nhập mã .cpcode / #cp-code (Tối & Sáng) + nút disabled (#lw-go & .btn.sm trong #cpdlg .dlg) ===
        print("M. Ô nhập mã #cp-code (.cpcode) trên nền Tối/Sáng + nút disabled (#lw-go & #cpdlg .dlg .btn.sm)")
        cpcode_probe_js = """() => {
          const dlg = document.getElementById('cpdlg');
          const inp = document.getElementById('cp-code');
          const box = inp ? inp.closest('.cpcode') : null;
          if (!dlg || !inp || !box) return { found: false };
          dlg.hidden = false;
          const ics = getComputedStyle(inp);
          const bcs = getComputedStyle(box);
          const out = {
            found: true,
            inpBg: ics.backgroundColor,
            inpBdTop: ics.borderTopWidth,
            boxBdTop: parseFloat(bcs.borderTopWidth) || 0,
            boxBg: bcs.backgroundColor
          };
          dlg.hidden = true;
          return out;
        }"""
        for code, label, theme in (("M.1", "nền tối", "dark"), ("M.2", "nền sáng", "light")):
            s_m2 = Site(br, html, vp=(1440, 900), path="/?tet_try=t02&petals=0", theme=theme, wait=500)
            wait_t02_ready(s_m2)
            m_cp = s_m2.js(cpcode_probe_js)
            ck(f"{code} ({label}): #cp-code nền trong suốt rgba(0, 0, 0, 0) & borderTopWidth 0px; .cpcode viền ≥ 1px & nền khác rgba(0, 0, 0, 0)",
               not s_m2.errors and m_cp.get("found")
               and m_cp["inpBg"] == "rgba(0, 0, 0, 0)" and m_cp["inpBdTop"] == "0px"
               and m_cp["boxBdTop"] >= 1 and m_cp["boxBg"] != "rgba(0, 0, 0, 0)",
               (m_cp, s_m2.errors[:2]))
            if code == "M.1":
                m_lw = s_m2.js("""() => {
                  const lw = document.getElementById('lwheel');
                  const go = document.getElementById('lw-go');
                  if (!lw || !go) return { found: false };
                  lw.hidden = false;
                  const prev = go.disabled;
                  go.disabled = true;
                  const op = getComputedStyle(go).opacity;
                  go.disabled = prev;
                  lw.hidden = true;
                  return { found: true, opacity: op };
                }""")
                ck("M.3: #lwheel mở & #lw-go.disabled = true → opacity tính được là '1'",
                   not s_m2.errors and m_lw.get("found") and m_lw["opacity"] == "1",
                   (m_lw, s_m2.errors[:2]))

                m_btn = s_m2.js("""() => {
                  const cpdlg = document.getElementById('cpdlg');
                  const dlg = cpdlg ? cpdlg.querySelector('.dlg') : null;
                  if (!cpdlg || !dlg) return { found: false };
                  cpdlg.hidden = false;
                  const btn = document.createElement('button');
                  btn.className = 'btn sm';
                  btn.disabled = true;
                  btn.textContent = 'Chưa sẵn sàng';
                  dlg.appendChild(btn);
                  const op = parseFloat(getComputedStyle(btn).opacity);
                  btn.remove();
                  cpdlg.hidden = true;
                  return { found: true, opacity: op };
                }""")
                ck("M.4: nút <button class=\"btn sm\" disabled> tạm trong #cpdlg .dlg → opacity ≥ 0.85",
                   not s_m2.errors and m_btn.get("found") and m_btn["opacity"] >= 0.85,
                   (m_btn, s_m2.errors[:2]))
            s_m2.close()

        br.close()

    elapsed = time.time() - t0
    print(f"\nđạt {T.OK}/{T.OK + T.FAIL} ({elapsed:.1f}s)")
    sys.exit(0 if T.FAIL == 0 else 1)


if __name__ == "__main__":
    main()
