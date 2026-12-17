# -*- coding: utf-8 -*-
"""17/12 · #246 (SQL v107) — Giá theo Mốc ngày + nút số ngày tuỳ chỉnh Máy thật (BlueReal):
   Kiểm tra đầy đủ Web (Admin + Trang chủ + Hộp thuê + Hộp gia hạn qua Chrome/Playwright thật),
   App PC (bluepc.py), App Android (RealPhone.java), SQL v107 và tương thích ngược v104.
   Chạy: python winpc/tests/web/test_web_real_day_price.py [blueroblox-site/index.html]"""
import datetime, json, os, re, shutil, sys, tempfile
from playwright.sync_api import sync_playwright

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FAKE = os.path.join(HERE, "fake_supabase.js")
HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "blueroblox-site", "index.html")
ORIGIN = "https://cloudblue.test"
SHOTS = os.environ.get("SHOTS") or os.path.join(tempfile.gettempdir(), "shots-real-day-price")
ME = "00000000-0000-4000-8000-000000000001"
OK = FAIL = 0


def iso(sec): return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=sec)).isoformat()


def chrome_exe():
    env_c = os.environ.get("CHROME")
    if env_c and os.path.exists(env_c):
        return env_c
    for p in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
    ):
        if os.path.exists(p): return p
    return None


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


CAT_BASE = {"name": "BlueReal", "on": True, "max_days": 90, "models": [
    {"id": "s9", "name": "Galaxy S9", "android": "10", "ram": 4, "cpu": 8, "res": "1440x2960", "price_day": 6500, "note": "Samsung Galaxy S9", "stock": 1, "total": 1},
    {"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "cpu": 8, "res": "1440x3040", "price_day": 7500, "note": "Samsung Galaxy S10 · 8GB", "stock": 3, "total": 4}]}
ADM_BASE = {"name": "BlueReal", "on": True, "max_days": 90,
            "models": [dict(CAT_BASE["models"][0], active=True, sort=1, devices=1), dict(CAT_BASE["models"][1], active=True, sort=2, devices=4)],
            "devices": [{"id": "d1", "model_id": "s10", "label": "S10 #1", "node": "win93", "serial": "R58M10AAA", "status": "rented", "phone_id": "p-r", "online": True,
                         "last_seen": iso(-20), "battery": 88, "ended_at": None, "note": None,
                         "phone": {"id": "p-r", "name": "Máy thật S10", "status": "active", "expires_at": iso(86400 * 6), "user": "khach1"}}],
            "seen": []}
PH_REAL = {"id": "p-r", "name": "Máy thật S10", "user_id": ME, "status": "active", "android": "12", "ram": 8, "cpu": 8, "res": "1440x3040", "fps": 60,
           "node": "win93", "container": "real_d1", "expires_at": iso(6 * 86400), "created_at": iso(-3600), "is_free": False, "stream_url": "x",
           "real_device": "d1", "real_model": "s10"}

# Cấu hình prod cũ v104 (trước khi chuyển)
PROD_V104 = {
    "on": True, "price_1": 6500, "price_1_model": "", "def_on": True, "min_days": 15,
    "rules": [{"days": 1, "model": "", "price": 20000}, {"days": 3, "model": "", "price": 40000}],
    "tiers": [
        {"days": 15, "pct": 2}, {"days": 20, "pct": 3}, {"days": 30, "pct": 5}, {"days": 60, "pct": 5},
        {"days": 80, "pct": 6}, {"days": 90, "pct": 7}, {"days": 120, "pct": 10}, {"days": 160, "pct": 13},
    ],
}

# Cấu hình prod sau khi chuyển sang v107
PROD_V107 = {
    "on": True, "split_days": 15, "price_short": 0, "price_long": 6500, "model_prices": {},
    "rules": [{"days": 1, "model": "", "price": 20000}, {"days": 3, "model": "", "price": 40000}],
    "tiers": PROD_V104["tiers"],
    "chips": [1, 3, 7, 15, 30, 60, 90],
    "custom": True,
}

# Cấu hình thử 2 (mục 3)
CFG_SPLIT10 = {
    "on": True, "split_days": 10, "price_short": 9000, "price_long": 6000, "model_prices": {},
    "rules": [], "tiers": [{"days": 30, "pct": 10}],
    "chips": [2, 5, 15, 45], "custom": False,
}

# Cấu hình thử 3: thêm model_prices riêng s10
CFG_SPLIT10_MP = dict(CFG_SPLIT10, model_prices={"s10": {"short": 10000, "long": 8000}})

# Cấu hình v104 cũ (không split_days) để kiểm tương thích ngược
LEGACY_V104_B = {
    "on": True, "price_1": 6500, "price_1_model": "", "def_on": True, "min_days": 10,
    "rules": [
        {"model": "", "days": 1, "price": 25000}, {"model": "", "days": 3, "price": 40000},
        {"model": "", "days": 7, "price": 55000}, {"model": "", "days": 15, "price": 100000},
        {"model": "", "days": 30, "price": 170000}, {"model": "", "days": 60, "price": 300000},
        {"model": "", "days": 90, "price": 432000},
    ],
    "tiers": [{"days": 10, "pct": 10}, {"days": 30, "pct": 30}],
}


def make_hook(cat, adm):
    return """(() => {
      window.__RL = { cat: %s, adm: %s, orders: [], renews: [], pchecks: [] };
      window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
        realphone_catalog: () => JSON.parse(JSON.stringify(window.__RL.cat)),
        realphone_order: (a) => { window.__RL.orders.push(a); return { id: 'p-new', status: 'pending', real_device: 'd2', real_model: a.p_model }; },
        realphone_renew: (a) => { window.__RL.renews.push(a); return { id: a.p_id, pending_renew_days: a.p_days }; },
        realphone_promo_check: (a) => { window.__RL.pchecks.push(a); return { ok: false, err: 'PROMO_INVALID' }; },
        admin_real_state: () => JSON.parse(JSON.stringify(window.__RL.adm)),
        admin_real_revenue: () => ({ today: 0, today_orders: 0, month: 0, month_orders: 0, prev: 0, total: 0, paid_orders: 0, by_model: [], by_device: [], recent: [] }),
        cloudphone_status: () => ({ maint: false, online: true, free_ram: 80, free_cpu: 80, android: { '12': { free_ram: 40, free_cpu: 40, online: true } } }),
      });
    })();""" % (json.dumps(cat), json.dumps(adm))


class Site:
    def __init__(self, browser, html, admin=False, path="/", settings_data=None, cat=None, phones=None, vp=(1366, 960)):
        self.errors = []
        self.ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        st = dict(settings_data or {})
        init = {"admin": admin, "db": {
            "settings": [{"id": 1, "data": st}],
            "product_list": [], "products": [], "cloud_phones": phones or [], "pc_machines": [],
            "cloudphone_pricing": [{"id": 1, "android_versions": "12", "min_ram": 2, "min_cpu": 2, "max_ram": 16, "max_cpu": 32,
                                    "price_ram_gb_day": 300, "price_cpu_day": 350, "min_days": 1, "max_days": 90}],
        }}
        self.ctx.add_init_script("window.__FAKE_INIT = %s; %s try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); } catch (e) {}"
                                 % (json.dumps(init), make_hook(cat or CAT_BASE, ADM_BASE)))
        self.page = self.ctx.new_page()
        self.html = html
        self.fake = open(FAKE, encoding="utf-8").read()
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append("pageerror: " + str(e).splitlines()[0][:300]))
        self.page.on("dialog", lambda d: (self.errors.append("DIALOG: " + d.message[:200]), d.dismiss()))
        self.page.goto(ORIGIN + path, wait_until="load")
        self.page.wait_for_timeout(1800)

    def route(self, route):
        u = route.request.url
        if "/api/notify-admin" in u: return route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
        if u.split("#")[0].split("?")[0] in (ORIGIN + "/admin", ORIGIN + "/"):
            return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        if "supabase-js" in u: return route.fulfill(status=200, content_type="application/javascript", body=self.fake)
        return route.fulfill(status=204, body="")

    def js(self, expr, arg=None): return self.page.evaluate(expr, arg)
    def txt(self, sel): return self.js("q => { const e = document.querySelector(q); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; }", sel)
    def shot(self, name, sel=None):
        os.makedirs(SHOTS, exist_ok=True)
        p = os.path.join(SHOTS, name)
        if sel: self.page.locator(sel).first.screenshot(path=p)
        else: self.page.screenshot(path=p)
    def rich(self, n=2000000):
        self.js("async (n) => { window.__FAKE.db.profiles[0].balance = n; await loadProfile(); }", n)
        self.page.wait_for_timeout(150)


def main():
    html = open(HTML, encoding="utf-8").read()
    exe = chrome_exe()
    with sync_playwright() as pw:
        br = pw.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox"])

        # ==================== 1. Admin khung mới v107 ====================
        print("1. Admin v107: tự điền sẵn từ cấu hình prod v104 → đổi Mốc → bảng xem trước → Lưu JSON (giữ khoá khác) + chụp ảnh desktop & 390px")
        cat_adm_old = dict(CAT_BASE, day_price=PROD_V104)
        sa = Site(br, html, admin=True, path="/admin",
                  settings_data={"real_test_v": 99, "real_day_price_v": 104, "real_day_price": PROD_V104, "real_keep_other": "giu-nguyen-123"},
                  cat=cat_adm_old)
        sa.js("() => setTab('real')")
        sa.page.wait_for_timeout(800)
        if sa.page.locator('[data-rlsub="price"]').count():
            sa.page.click('[data-rlsub="price"]')
            sa.page.wait_for_timeout(250)

        ck("Admin: hiện khung #rla-dp-box mới (Mốc ngày, dưới mốc, từ mốc, nút số ngày, công tắc tự nhập)",
           sa.js("""() => !!document.querySelector('#rla-dp-on') && !!document.querySelector('#rla-dp-split')
             && !!document.querySelector('#rla-dp-short') && !!document.querySelector('#rla-dp-long')
             && !!document.querySelector('#rla-dp-chips') && !!document.querySelector('#rla-dp-custom')
             && !document.querySelector('#rla-dp-defon') && !document.querySelector('#rla-dp-mindays')"""))
        ck("Admin: chưa có real_day_price_v=107 → hiện cảnh báo SQL v107",
           "v107" in (sa.txt("#rla-dp-warn") or ""), sa.txt("#rla-dp-warn"))
        ck("Admin: mở với cấu hình v104 → tự điền sẵn split=15, long=6500, chips=1,3,7,15,30,60,90, custom=true",
           sa.js("""() => ({
             split: document.querySelector('#rla-dp-split').value,
             short: document.querySelector('#rla-dp-short').value,
             long: document.querySelector('#rla-dp-long').value,
             chips: document.querySelector('#rla-dp-chips').value,
             custom: document.querySelector('#rla-dp-custom').checked,
             tiers: document.querySelectorAll('#rla-dp-tiers [data-dptier]').length,
             rules: document.querySelectorAll('#rla-dp-rules [data-dprow]').length,
           })""") == {"split": "15", "short": "", "long": "6500", "chips": "1, 3, 7, 15, 30, 60, 90", "custom": True, "tiers": 8, "rules": 2})

        pv_init = sa.txt("#rla-dp-pv") or ""
        ck("Admin: bảng xem trước cấu hình prod đúng đủ số (20.000 · 40.000 · 45.500 · 95.500 · 185.200 · 370.500 · 544.000 · chỉ từ 6.000)",
           all(s in pv_init for s in ("20.000", "40.000", "45.500", "95.500", "185.200", "370.500", "544.000", "chỉ từ 6.000")), pv_init[:600])

        # Chụp ảnh Admin khung mới (desktop + 390px) với trạng thái đã sẵn sàng SQL v107
        sa.js("() => { window.__FAKE.db.settings[0].data.real_day_price_v = 107; SITE.real_day_price_v = 107; }")
        sa.js("async () => { await REALSHOP.admLoad(); }")
        sa.page.wait_for_timeout(450)
        ck("Admin: sau khi chạy SQL v107, admLoad() tự tắt cảnh báo #rla-dp-warn",
           sa.txt("#rla-dp-warn") is None, sa.txt("#rla-dp-warn"))

        sa.page.set_viewport_size({"width": 1366, "height": 2600})
        sa.js("() => { const t = document.querySelector('#toast, .toast'); if (t) t.style.display = 'none'; const b = document.querySelector('#rla-dp-box'); if (b) b.scrollIntoView({block:'start'}); }")
        sa.page.wait_for_timeout(200)
        sa.shot("1-admin-khung-moi-desktop.png", "#rla-dp-box")

        sa.page.set_viewport_size({"width": 390, "height": 3600})
        sa.page.wait_for_timeout(250)
        box_w = sa.js("() => Math.round(document.querySelector('#rla-dp-box').getBoundingClientRect().width)")
        hs_adm = sa.js("() => document.documentElement.scrollWidth > window.innerWidth")
        ck("Admin khung mới điện thoại 390px không tràn ngang (box <= 390px)", (not hs_adm) and box_w <= 390, (hs_adm, box_w))
        sa.shot("2-admin-khung-moi-390px.png", "#rla-dp-box")
        sa.page.set_viewport_size({"width": 1366, "height": 960})
        sa.page.wait_for_timeout(150)

        # Đổi Mốc ngày → nhãn tự đổi + nhập giá short/long + model_prices + chips + custom=false → Lưu JSON
        sa.page.fill("#rla-dp-split", "10")
        sa.page.wait_for_timeout(120)
        lbls10 = sa.js("() => [...document.querySelectorAll('#rla-dp-box [data-dp-split-lbl]')].map(e => e.textContent.trim())")
        ck("Admin: đổi Mốc thành 10 → tất cả nhãn 'dưới X ngày / từ X ngày' đổi thành 10",
           len(lbls10) >= 4 and all(x == "10" for x in lbls10), lbls10)

        sa.page.fill("#rla-dp-short", "9000")
        sa.page.fill("#rla-dp-long", "6000")
        sa.js("() => { const det = document.querySelector('#rla-dp-mp-det'); if (det) det.open = true; }")
        sa.page.fill('#rla-dp-mp-body [data-dpmp="s10"] [data-dpmpk="short"]', "10000")
        sa.page.fill('#rla-dp-mp-body [data-dpmp="s10"] [data-dpmpk="long"]', "8000")
        # Xoá gói cố định + giữ 1 bậc giảm 30->10%
        sa.js("""() => {
          document.querySelectorAll('#rla-dp-rules [data-dprow]').forEach(r => r.remove());
          const ts = [...document.querySelectorAll('#rla-dp-tiers [data-dptier]')];
          ts.forEach((r, i) => { if (i > 0) r.remove(); });
        }""")
        sa.page.fill('#rla-dp-tiers [data-dptier] [data-dptk="days"]', "30")
        sa.page.fill('#rla-dp-tiers [data-dptier] [data-dptk="pct"]', "10")
        sa.page.fill("#rla-dp-chips", "2, 5, 15, 45")
        sa.page.locator("#rla-dp-custom").evaluate("el => { el.checked = false; el.dispatchEvent(new Event('change', { bubbles: true })); }")
        sa.page.wait_for_timeout(150)
        pv_new = sa.txt("#rla-dp-pv") or ""
        ck("Admin: bảng xem trước sau khi sửa khớp đúng s9 (5n=45.000, 15n=90.000, chỉ từ 5.400) & s10 (5n=50.000, chỉ từ 7.200)",
           all(s in pv_new for s in ("45.000", "90.000", "50.000", "5.400", "7.200")), pv_new[:600])

        sa.page.click("#rla-dp-save")
        sa.page.wait_for_timeout(450)
        st_saved = sa.js("() => window.__FAKE.db.settings[0].data")
        sv = st_saved.get("real_day_price")
        ck("Admin: Lưu ra đúng JSON v107 (không còn def_on/min_days/price_1) và GIỮ khoá khác của settings",
           sv == {
               "on": True, "split_days": 10, "price_short": 9000, "price_long": 6000,
               "model_prices": {"s10": {"short": 10000, "long": 8000}},
               "tiers": [{"days": 30, "pct": 10}], "rules": [],
               "chips": [2, 5, 15, 45], "custom": False,
           } and st_saved.get("real_keep_other") == "giu-nguyen-123" and st_saved.get("real_test_v") == 99, st_saved)
        ck("Admin v107 không có lỗi JS", not sa.errors, sa.errors)
        sa.ctx.close()

        # ==================== 2. Web khách hàng: cấu hình prod sau chuyển v107 ====================
        print("2. Web khách hàng: cấu hình prod sau khi chuyển sang v107 (REALSHOP._dp + màn chính + hộp thuê 7/15/30 ngày + gia hạn)")
        cat_prod107 = dict(CAT_BASE, day_price=PROD_V107,
                           models=[dict(CAT_BASE["models"][0], from_day=6000), dict(CAT_BASE["models"][1], from_day=6000)])
        sp = Site(br, html, admin=False, path="/",
                  settings_data={"real_day_price_v": 107, "real_day_price": PROD_V107},
                  cat=cat_prod107, phones=[PH_REAL])
        sp.rich()
        sp.js("async () => { await REALSHOP.load(true); renderGrid(); }")
        sp.page.wait_for_timeout(400)

        w_prod = sp.js("""() => {
          const ms = REALSHOP.cat.models;
          const s9 = ms.find(x => x.id === 's9'), s10 = ms.find(x => x.id === 's10');
          const c = REALSHOP._dp.active();
          const pr = (m, d) => REALSHOP._dp.price(m, d, c);
          return {
            s9: [1, 3, 7, 14, 15, 30, 60, 90].map(d => pr(s9, d).total),
            s9_kinds: [1, 3, 7, 15, 30].map(d => pr(s9, d).kind),
            s9_errs: [1, 3, 7, 14, 15, 30, 60, 90].map(d => pr(s9, d).err),
            s10: [1, 3, 7, 14, 15, 30, 60, 90].map(d => pr(s10, d).total),
            fd9: REALSHOP._dp.fromDay(s9, c, 90),
            fd10: REALSHOP._dp.fromDay(s10, c, 90),
          };
        }""")
        ck("Web REALSHOP._dp cấu hình prod v107: s9 (20k/40k/45.5k/91k/95.5k/185.2k/370.5k/544k, from_day=6000) & s10 khớp 100%, không còn lỗi REAL_MIN_DAYS",
           w_prod["s9"] == [20000, 40000, 45500, 91000, 95500, 185200, 370500, 544000]
           and w_prod["s9_kinds"] == ["pkg", "pkg", "short", "long", "long"]
           and all(e == "" for e in w_prod["s9_errs"])
           and w_prod["s10"] == [20000, 40000, 52500, 105000, 95500, 185200, 370500, 544000]
           and w_prod["fd9"] == 6000 and w_prod["fd10"] == 6000, w_prod)

        # Thẻ màn chính
        row_txt = sp.txt("#grid .m3-row.real") or ""
        ck("Thẻ màn chính hiện 'chỉ từ 6.000' + 'Thuê dưới 15 ngày: 6.500' + 'từ 15 ngày: 6.500'",
           "chỉ từ" in row_txt and "6.000" in row_txt and "Thuê dưới 15 ngày" in row_txt and "từ 15 ngày" in row_txt, row_txt)
        sp.shot("6-man-chinh-the-may-that.png", "#grid .m3-row.real")

        # Mở hộp thuê (viewport đủ cao để chụp trọn vẹn cả nút Thuê ngay khi có khung gợi ý)
        sp.page.set_viewport_size({"width": 1366, "height": 1160})
        sp.page.click('#grid .m3-row.real button[data-realbuy]')
        sp.page.wait_for_timeout(500)
        chip_days = sp.js("() => [...document.querySelectorAll('#rldlg [data-rld]')].map(b => +b.dataset.rld)")
        ck("Hộp thuê hiện đúng chips prod [1, 3, 7, 15, 30, 60, 90] và có ô tự nhập",
           chip_days == [1, 3, 7, 15, 30, 60, 90] and sp.js("() => !!document.querySelector('#rl-days')"), chip_days)
        mod_txt = sp.txt("#rl-mods") or ""
        ck("Thẻ mẫu trong hộp thuê hiện 'chỉ từ' + 'Thuê dưới 15 ngày: … · từ 15 ngày: …' (không còn '1n:')",
           "chỉ từ" in mod_txt and "Thuê dưới 15 ngày" in mod_txt and "1n:" not in mod_txt, mod_txt)
        chip1_txt = sp.txt('#rldlg [data-rld="1"]') or ""
        chip30_txt = sp.txt('#rldlg [data-rld="30"]') or ""
        ck("Nhãn trên nút chip: 1 ngày hiện 'gói' · 30 ngày hiện '−5%'",
           "gói" in chip1_txt and "20.000" in chip1_txt and "−5%" in chip30_txt and "185.200" in chip30_txt, (chip1_txt, chip30_txt))

        # Chọn 7 ngày → 45.500đ, cách tính "7 ngày × 6.500đ (thuê dưới 15 ngày)", nút KHÔNG khoá
        sp.page.click('#rldlg [data-rld="7"]')
        sp.page.wait_for_timeout(200)
        c7, t7, d7 = sp.txt("#rl-calc") or "", sp.txt("#rl-total") or "", sp.js("() => document.querySelector('#rl-go').disabled")
        ck("Hộp thuê chọn 7 ngày: 45.500đ · '7 ngày × 6.500đ (thuê dưới 15 ngày)' · không khoá nút",
           "45.500" in t7 and "7 ngày × 6.500" in c7 and "thuê dưới 15 ngày" in c7 and d7 is False, (c7, t7, d7))
        sp.shot("3-hop-thue-7-ngay.png", "#rldlg .dlg")

        # Chọn 15 ngày → 95.500đ, cách tính "15 ngày × 6.500đ − 2% (thuê từ 15 ngày)"
        sp.page.click('#rldlg [data-rld="15"]')
        sp.page.wait_for_timeout(200)
        c15, t15 = sp.txt("#rl-calc") or "", sp.txt("#rl-total") or ""
        ck("Hộp thuê chọn 15 ngày: 95.500đ · '15 ngày × 6.500đ − 2% (thuê từ 15 ngày)'",
           "95.500" in t15 and "15 ngày × 6.500" in c15 and "− 2%" in c15 and "thuê từ 15 ngày" in c15, (c15, t15))
        sp.shot("4-hop-thue-15-ngay.png", "#rldlg .dlg")

        # Chọn 30 ngày → 185.200đ, cách tính "30 ngày × 6.500đ − 5% (thuê từ 30 ngày)"
        sp.page.click('#rldlg [data-rld="30"]')
        sp.page.wait_for_timeout(200)
        c30, t30 = sp.txt("#rl-calc") or "", sp.txt("#rl-total") or ""
        ck("Hộp thuê chọn 30 ngày: 185.200đ · '30 ngày × 6.500đ − 5% (thuê từ 30 ngày)'",
           "185.200" in t30 and "30 ngày × 6.500" in c30 and "− 5%" in c30 and "thuê từ 30 ngày" in c30, (c30, t30))
        sp.shot("5-hop-thue-30-ngay.png", "#rldlg .dlg")

        # Chọn 3 ngày → 40.000đ, "Gói 3 ngày"
        sp.page.click('#rldlg [data-rld="3"]')
        sp.page.wait_for_timeout(150)
        ck("Hộp thuê chọn 3 ngày: 40.000đ · 'Gói 3 ngày'",
           "40.000" in (sp.txt("#rl-total") or "") and "Gói 3 ngày" in (sp.txt("#rl-calc") or ""), (sp.txt("#rl-calc"), sp.txt("#rl-total")))

        # Gợi ý rẻ hơn: S10 nhập 14 ngày (105.000đ) → gợi ý chọn 15 ngày (95.500đ)
        sp.page.click('#rldlg [data-rlm="s10"]')
        sp.page.wait_for_timeout(200)
        sp.page.fill("#rl-days", "14")
        sp.page.wait_for_timeout(200)
        h14 = sp.txt("#rl-dp-hint") or ""
        ck("Gợi ý rẻ hơn: S10 nhập 14 ngày (105.000đ) → gợi ý chọn 15 ngày (95.500đ)",
           "15 ngày" in h14 and "95.500" in h14, h14)

        # Đặt đơn 7 ngày trên S10
        sp.page.click('#rldlg [data-rld="7"]')
        sp.page.wait_for_timeout(150)
        sp.page.click("#rl-go")
        sp.page.wait_for_timeout(400)
        ords = sp.js("() => window.__RL.orders")
        ck("Gửi RPC realphone_order đúng (p_model=s10, p_days=7)",
           len(ords) == 1 and ords[0].get("p_model") == "s10" and ords[0].get("p_days") == 7, ords)

        # Hộp gia hạn v107
        sp.js("async () => { myCloud = [%s]; await REALSHOP.renew('p-r'); }" % json.dumps(PH_REAL))
        sp.page.wait_for_timeout(450)
        sp.page.click('#rlrdlg [data-rld="15"]')
        sp.page.wait_for_timeout(150)
        ck("Hộp gia hạn v107 S10 · 15 ngày = 95.500đ · '15 ngày × 6.500đ − 2%'",
           "95.500" in (sp.txt("#rlr-total") or "") and "15 ngày × 6.500" in (sp.txt("#rlr-unit") or ""),
           (sp.txt("#rlr-unit"), sp.txt("#rlr-total")))
        sp.page.click("#rlr-go")
        sp.page.wait_for_timeout(400)
        rens = sp.js("() => window.__RL.renews")
        ck("Gửi RPC realphone_renew đúng (p_id=p-r, p_days=15)",
           len(rens) == 1 and rens[0].get("p_id") == "p-r" and rens[0].get("p_days") == 15, rens)

        # Mobile 390px màn chính không tràn ngang
        sp.page.set_viewport_size({"width": 390, "height": 844})
        sp.page.wait_for_timeout(250)
        ck("Điện thoại 390px thẻ màn chính không tràn ngang",
           not sp.js("() => document.documentElement.scrollWidth > window.innerWidth"))
        ck("Web prod v107 không có lỗi JS", not sp.errors, sp.errors)
        sp.ctx.close()

        # ==================== 3. Web: chips tuỳ chỉnh [2,5,15,45] + custom=false + cấu hình thử 2 & 3 & on=false ====================
        print("3. Web: chips [2,5,15,45] + tắt custom (ẩn ô nhập) + cấu hình thử 2 & 3 (model_prices) + on=false")
        cat_c3 = dict(CAT_BASE, day_price=CFG_SPLIT10_MP,
                      models=[dict(CAT_BASE["models"][0], from_day=5400), dict(CAT_BASE["models"][1], from_day=7200)])
        s3 = Site(br, html, admin=False, path="/",
                  settings_data={"real_day_price_v": 107, "real_day_price": CFG_SPLIT10_MP},
                  cat=cat_c3, phones=[PH_REAL])
        s3.rich()
        s3.js("async () => { await REALSHOP.load(true); renderGrid(); }")
        s3.page.wait_for_timeout(350)

        w_c23 = s3.js("""(arg) => {
          const ms = REALSHOP.cat.models;
          const s9 = ms.find(x => x.id === 's9'), s10 = ms.find(x => x.id === 's10');
          const n2 = REALSHOP._dp.norm(arg.c2, 90), n3 = REALSHOP._dp.norm(arg.c3, 90), noff = REALSHOP._dp.norm({on: false}, 90);
          return {
            c2_s9_5: REALSHOP._dp.price(s9, 5, n2).total,
            c2_s9_10: REALSHOP._dp.price(s9, 10, n2).total,
            c2_s9_30: REALSHOP._dp.price(s9, 30, n2).total,
            c2_s9_fd: REALSHOP._dp.fromDay(s9, n2, 90),
            c3_s10_5: REALSHOP._dp.price(s10, 5, n3).total,
            c3_s10_10: REALSHOP._dp.price(s10, 10, n3).total,
            c3_s10_fd: REALSHOP._dp.fromDay(s10, n3, 90),
            off_s9_10: REALSHOP._dp.price(s9, 10, noff).total,
            off_s10_10: REALSHOP._dp.price(s10, 10, noff).total,
          };
        }""", {"c2": CFG_SPLIT10, "c3": CFG_SPLIT10_MP})
        ck("Web REALSHOP._dp cấu hình thử 2 & 3 & on=false khớp đủ bộ số mục 3",
           w_c23 == {
               "c2_s9_5": 45000, "c2_s9_10": 60000, "c2_s9_30": 162000, "c2_s9_fd": 5400,
               "c3_s10_5": 50000, "c3_s10_10": 80000, "c3_s10_fd": 7200,
               "off_s9_10": 65000, "off_s10_10": 75000,
           }, w_c23)

        # Mở hộp thuê → kiểm đúng chips [2, 5, 15, 45], giá từng chip s9 (18k / 45k / 90k / 243k), KHÔNG có ô #rl-days
        s3.page.click('#grid .m3-row.real button[data-realbuy]')
        s3.page.wait_for_timeout(450)
        chips_ui = s3.js("() => [...document.querySelectorAll('#rldlg [data-rld]')].map(b => [+b.dataset.rld, b.innerText.replace(/\\s+/g, ' ').trim()])")
        has_inp = s3.js("() => !!document.querySelector('#rl-days')")
        ck("Hộp thuê hiện đúng chips [2, 5, 15, 45] và giá từng chip (18.000 / 45.000 / 90.000 / 243.000)",
           [x[0] for x in chips_ui] == [2, 5, 15, 45]
           and "18.000" in chips_ui[0][1] and "45.000" in chips_ui[1][1]
           and "90.000" in chips_ui[2][1] and "243.000" in chips_ui[3][1] and "−10%" in chips_ui[3][1], chips_ui)
        ck("Tắt custom → hộp thuê KHÔNG hiện ô tự nhập #rl-days", has_inp is False, has_inp)

        # Hộp gia hạn cũng ẩn #rlr-x và hiện đúng chips [2, 5, 15, 45] (s10: 20k / 50k / 120k / 324k)
        s3.js("async () => { myCloud = [%s]; await REALSHOP.renew('p-r'); }" % json.dumps(PH_REAL))
        s3.page.wait_for_timeout(450)
        rchips_ui = s3.js("() => [...document.querySelectorAll('#rlrdlg [data-rld]')].map(b => [+b.dataset.rld, b.innerText.replace(/\\s+/g, ' ').trim()])")
        has_rinp = s3.js("() => !!document.querySelector('#rlr-x')")
        ck("Hộp gia hạn: đúng chips [2, 5, 15, 45] giá s10 (20.000 / 50.000 / 120.000 / 324.000) và ẩn ô #rlr-x",
           [x[0] for x in rchips_ui] == [2, 5, 15, 45] and has_rinp is False
           and "20.000" in rchips_ui[0][1] and "50.000" in rchips_ui[1][1]
           and "120.000" in rchips_ui[2][1] and "324.000" in rchips_ui[3][1], (rchips_ui, has_rinp))
        ck("Web custom=false không có lỗi JS", not s3.errors, s3.errors)
        s3.ctx.close()

        # ==================== 4. Tương thích ngược v104 (không có split_days) ====================
        print("4. Tương thích ngược: cấu hình v104 cũ (không split_days) vẫn tính y như cũ")
        cat_leg = dict(CAT_BASE, day_price=LEGACY_V104_B,
                       models=[dict(CAT_BASE["models"][0], from_day=4500), dict(CAT_BASE["models"][1], from_day=4500)])
        sl = Site(br, html, admin=False, path="/",
                  settings_data={"real_day_price_v": 107, "real_day_price": LEGACY_V104_B}, cat=cat_leg)
        sl.js("async () => { await REALSHOP.load(true); }")
        sl.page.wait_for_timeout(300)
        leg_res = sl.js("""() => {
          const s9 = REALSHOP.cat.models.find(x => x.id === 's9');
          return {
            d1: REALSHOP._dp.price(s9, 1).total,
            d5_err: REALSHOP._dp.price(s9, 5).err,
            d10: REALSHOP._dp.price(s9, 10).total,
            d30: REALSHOP._dp.price(s9, 30).total,
            d90: REALSHOP._dp.price(s9, 90).total,
            fd9: REALSHOP._dp.fromDay(s9, REALSHOP._dp.active(), 90),
          };
        }""")
        ck("Web cấu hình v104 cũ (không split_days): 1d=25000 · 5d=REAL_MIN_DAYS:10 · 10d=58500 · 30d=136500 · 90d=409500 · from_day=4500",
           leg_res == {"d1": 25000, "d5_err": "REAL_MIN_DAYS:10", "d10": 58500, "d30": 136500, "d90": 409500, "fd9": 4500}, leg_res)
        sl.ctx.close()
        br.close()

    # ==================== 5. App PC (bluepc.py) + App Android (RealPhone.java) + SQL v107 ====================
    print("5. App PC (bluepc.py) + App Android (RealPhone.java) + SQL v107")
    sys.path.insert(0, os.path.join(ROOT, "pc-client"))
    td = tempfile.mkdtemp(); os.environ["APPDATA"] = td; os.environ["HOME"] = td
    os.makedirs(os.path.join(td, "BlueRobloxPC"), exist_ok=True)
    import bluepc as B
    m9 = {"id": "s9", "price_day": 6500}
    m10 = {"id": "s10", "price_day": 7500}
    cat_pc_prod = dict(CAT_BASE, day_price=PROD_V107)
    cat_pc_c2 = dict(CAT_BASE, day_price=CFG_SPLIT10)
    cat_pc_c3 = dict(CAT_BASE, day_price=CFG_SPLIT10_MP)
    cat_pc_off = dict(CAT_BASE, day_price={"on": False})
    cat_pc_leg = dict(CAT_BASE, day_price=LEGACY_V104_B)

    ck("PC prod v107 s9: 1/3/7/14/15/30/60/90 ngày + from_day=6000 khớp 100% Web & SQL",
       [B.real_price(m9, d, cat_pc_prod)["total"] for d in (1, 3, 7, 14, 15, 30, 60, 90)]
       == [20000.0, 40000.0, 45500.0, 91000.0, 95500.0, 185200.0, 370500.0, 544000.0]
       and B.real_from_day(m9, cat_pc_prod) == 6000
       and B.vt_from("real", {"real": cat_pc_prod}, {"balance": 0}) == 6000)
    ck("PC prod v107 s10: 1/3/7/14/15/30/60/90 ngày + from_day=6000 khớp 100% Web & SQL",
       [B.real_price(m10, d, cat_pc_prod)["total"] for d in (1, 3, 7, 14, 15, 30, 60, 90)]
       == [20000.0, 40000.0, 52500.0, 105000.0, 95500.0, 185200.0, 370500.0, 544000.0]
       and B.real_from_day(m10, cat_pc_prod) == 6000)
    ck("PC cấu hình thử 2 & 3 (model_prices) + on=false khớp đủ bộ số mục 3",
       B.real_price(m9, 5, cat_pc_c2)["total"] == 45000.0
       and B.real_price(m9, 10, cat_pc_c2)["total"] == 60000.0
       and B.real_price(m9, 30, cat_pc_c2)["total"] == 162000.0
       and B.real_from_day(m9, cat_pc_c2) == 5400
       and B.real_price(m10, 5, cat_pc_c3)["total"] == 50000.0
       and B.real_price(m10, 10, cat_pc_c3)["total"] == 80000.0
       and B.real_from_day(m10, cat_pc_c3) == 7200
       and B.real_price(m9, 10, cat_pc_off)["total"] == 65000.0
       and B.real_price(m10, 10, cat_pc_off)["total"] == 75000.0)
    ck("PC chips [2,5,15,45] & custom=False & real_day_summary đúng chế độ mới",
       B.real_days_list("s9", (1, 3, 7, 15, 30), 90, cat_pc_c2) == [2, 5, 15, 45]
       and B.real_custom_days_on(cat_pc_c2) is False
       and B.real_custom_days_on(cat_pc_prod) is True
       and "Thuê dưới 15 ngày" in B.real_day_summary(cat_pc_prod, {"balance": 0}, "s9"))
    ck("PC tương thích ngược v104 (không split_days): 5d=REAL_MIN_DAYS:10 · 10d=58500 · 30d=136500 · from_day=4500",
       B.real_price(m9, 5, cat_pc_leg)["err"] == "REAL_MIN_DAYS:10"
       and B.real_price(m9, 10, cat_pc_leg)["total"] == 58500.0
       and B.real_price(m9, 30, cat_pc_leg)["total"] == 136500.0
       and B.real_from_day(m9, cat_pc_leg) == 4500)
    shutil.rmtree(td, ignore_errors=True)

    rp_java = open(os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "RealPhone.java"), encoding="utf-8").read()
    ck("Android RealPhone.java có đủ công thức v107 (splitDays · customDaysOn · shortDay · longDay · model_prices · chips · custom · cách tính mới · giữ tương thích v104)",
       all(k in rp_java for k in (
           "splitDays(", "customDaysOn(", "shortDay(", "longDay(", "model_prices",
           "price_short", "price_long", '"chips"', '"custom"', '"short"', '"long"',
           "thuê dưới ", "thuê từ ", "Gói ", "REAL_MIN_DAYS:", "fromDay(", "dayOptions(",
       )))

    sql7 = open(os.path.join(ROOT, "blueroblox-site", "supabase", "cloudblue-v107-may-that-gia-moc-ngay.sql"), encoding="utf-8").read()
    sql7_t = open(os.path.join(ROOT, "blueroblox-site", "supabase", "cloudblue-v107-kiem-thu.sql"), encoding="utf-8").read()
    ck("SQL v107 có đủ _real_day_price_cfg · _real_unit_total · _real_from_day · realphone_catalog · chuyển prod khi thiếu split_days · real_day_price_v = 107",
       all(k in sql7 for k in (
           "_real_day_price_cfg", "_real_unit_total", "_real_from_day", "realphone_catalog",
           "'split_days'", "'price_short'", "'price_long'", "'model_prices'", "'chips'", "'custom'",
           '"real_day_price_v": 107', "reload schema",
       )))
    ck("SQL kiểm thử v107 chạy trong BEGIN ... ROLLBACK và đủ mọi ca kiểm mục 3",
       "begin;" in sql7_t.lower() and "rollback;" in sql7_t.lower()
       and all(k in sql7_t for k in ("20000", "40000", "45500", "91000", "95500", "185200", "544000", "6000", "45000", "60000", "162000", "5400", "50000", "80000", "65000")))

    print(f"\n=== KẾT QUẢ: {OK} đạt · {FAIL} lỗi ===\nẢnh chụp tại: {SHOTS}")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
