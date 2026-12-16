# -*- coding: utf-8 -*-
"""16/12 · #199 (SQL v101) — Giá theo ngày & giá mặc định Máy thật (BlueReal):
   Kiểm tra đầy đủ Web (Admin + Trang chủ + Hộp thuê + Hộp gia hạn qua Chrome/Playwright thật),
   App PC (bluepc.py), App Android (RealPhone.java + Home.java) và SQL v101.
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
    def __init__(self, browser, html, admin=False, path="/", settings_data=None, cat=None, phones=None):
        self.errors = []
        self.ctx = browser.new_context(viewport={"width": 1366, "height": 960}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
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
        self.page.wait_for_timeout(2000)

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
    def rich(self, n=1000000):
        self.js("async (n) => { window.__FAKE.db.profiles[0].balance = n; await loadProfile(); }", n)
        self.page.wait_for_timeout(150)


def main():
    html = open(HTML, encoding="utf-8").read()
    exe = chrome_exe()
    with sync_playwright() as pw:
        br = pw.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox"])

        print("1. Admin: khung Giá theo ngày & Giá mặc định (chưa chạy v101 → cảnh báo + nhập 3 ô + lưu)")
        sa = Site(br, html, admin=True, path="/admin", settings_data={"real_test_v": 99})
        sa.js("() => setTab('real')")
        sa.page.wait_for_timeout(800)
        ck("hiện khung #rla-dp-box với đủ 3 ô: Số ngày · Giá 1 ngày · Giá mặc định",
           sa.js("() => !!document.querySelector('#rla-dp-days') && !!document.querySelector('#rla-dp-p1') && !!document.querySelector('#rla-dp-def')"))
        ck("chưa có real_day_price_v = 101 → hiện cảnh báo SQL v101",
           "v101" in (sa.txt("#rla-dp-warn") or ""), sa.txt("#rla-dp-warn"))

        sa.page.fill("#rla-dp-days", "30")
        sa.page.fill("#rla-dp-p1", "7000")
        sa.page.fill("#rla-dp-def", "150000")
        sa.page.wait_for_timeout(150)
        pv1 = sa.txt("#rla-dp-pv") or ""
        ck("xem trước tự tính: 1 ngày = 7.000đ · 7 ngày = 49.000đ · 30 ngày = 150.000đ (mặc định)",
           "7.000" in pv1 and "49.000" in pv1 and "150.000" in pv1 and "mặc định" in pv1, pv1)

        # Thêm mốc thứ 2 riêng cho Galaxy S10: 14 ngày = 80.000đ
        sa.page.click("#rla-dp-add")
        sa.page.wait_for_timeout(120)
        sa.page.select_option('#rla-dp-more [data-dprow] [data-dpk="model"]', "s10")
        sa.page.fill('#rla-dp-more [data-dprow] [data-dpk="days"]', "14")
        sa.page.fill('#rla-dp-more [data-dprow] [data-dpk="price"]', "80000")
        sa.page.wait_for_timeout(150)
        pv2 = sa.txt("#rla-dp-pv") or ""
        ck("mốc thêm riêng Galaxy S10 (14 ngày = 80.000đ) hiện đúng trong xem trước",
           "14 ngày: 80.000" in pv2 and "30 ngày: 150.000" in pv2, pv2)

        # Gạt bật Đang áp dụng → lưu ngay settings.data.real_day_price
        sa.page.locator("#rla-dp-on").evaluate("el => { el.checked = true; el.dispatchEvent(new Event('change', { bubbles: true })); }")
        sa.page.wait_for_timeout(500)
        saved = sa.js("() => window.__FAKE.db.settings[0].data.real_day_price")
        ck("gạt Đang áp dụng lưu đúng settings.data.real_day_price",
           saved and saved.get("on") is True and saved.get("price_1") == 7000
           and len(saved.get("rules") or []) == 2
           and saved["rules"][0] == {"model": "", "days": 30, "price": 150000}
           and saved["rules"][1] == {"model": "s10", "days": 14, "price": 80000}, saved)
        tbl = sa.txt("#rl-sec-cfg .tbl") or ""
        ck("bảng Mẫu máy hiện ghi chú xanh cho mốc ngày cố định đang bật",
           "30 ngày: 150.000" in tbl and "14 ngày: 80.000" in tbl, tbl[:400])
        # Giả lập SQL v101 vừa chạy xong trong DB khi tab Admin vẫn đang mở → admLoad() tự tắt cảnh báo v101 không cần F5
        sa.js("() => { window.__FAKE.db.settings[0].data.real_day_price_v = 101; }")
        sa.js("async () => { await REALSHOP.admLoad(); }")
        sa.page.wait_for_timeout(400)
        ck("sau khi SQL v101 chạy trên DB, admLoad() tự tắt cảnh báo #rla-dp-warn không cần F5",
           sa.txt("#rla-dp-warn") is None, sa.txt("#rla-dp-warn"))
        # Mốc 1 ngày không bị lặp đôi trong dòng Xem trước (#202)
        sa.page.fill("#rla-dp-days", "1")
        sa.page.fill("#rla-dp-def", "25000")
        sa.page.wait_for_timeout(150)
        pv3 = sa.txt("#rla-dp-pv") or ""
        ck("mốc 1 ngày cố định không lặp đôi '1 ngày:' trên cùng 1 mẫu trong xem trước",
           "1 ngày: 25.000" in pv3 and pv3.count("1 ngày:") <= 2, pv3)
        sa.shot("1-admin-gia-ngay-mac-dinh.png", "#rla-dp-box")
        ck("Admin không có lỗi JS", not sa.errors, sa.errors)
        sa.ctx.close()

        print("2. Khách hàng: SQL v101 ĐÃ CHẠY → trang chủ · hộp thuê · hộp gia hạn")
        dp_cfg = {"on": True, "price_1": 7000, "price_1_model": "",
                  "rules": [{"model": "", "days": 30, "price": 150000}, {"model": "s10", "days": 14, "price": 80000}]}
        cat_on = dict(CAT_BASE, day_price=dp_cfg)
        sc = Site(br, html, admin=False, path="/", settings_data={"real_day_price_v": 101, "real_day_price": dp_cfg}, cat=cat_on, phones=[PH_REAL])
        sc.rich()
        sc.js("async () => { await REALSHOP.load(true); renderGrid(); }")
        sc.page.wait_for_timeout(400)
        row = sc.txt("#grid .m3-row.real") or ""
        ck("trang chủ: giá/ngày cập nhật theo Giá 1 ngày (7.000đ) + hiện nhãn mốc ngày (14 ngày: 80.000đ · 30 ngày: 150.000đ)",
           "7.000" in row and "14 ngày: 80.000" in row and "30 ngày: 150.000" in row, row)
        sc.shot("2-trang-chu-may-that.png", "#grid .m3-row.real")

        # Mở hộp thuê
        sc.page.click('#grid .m3-row.real button[data-realbuy]')
        sc.page.wait_for_timeout(500)
        # Chọn Galaxy S10 (mặc định là s9 vì cả 2 đều có stock)
        sc.page.click('#rldlg [data-rlm="s10"]')
        sc.page.wait_for_timeout(250)
        ck("hộp thuê S10 · 7 ngày (không khớp mốc) = 7.000 × 7 = 49.000đ",
           "49.000" in (sc.txt("#rl-total") or "") and "7.000" in (sc.txt("#rl-calc") or ""),
           (sc.txt("#rl-calc"), sc.txt("#rl-total")))
        ck("nút chọn nhanh tự có 14 ngày (80.000đ) và 30 ngày (150.000đ)",
           sc.js("() => !!document.querySelector('#rldlg [data-rld=\"14\"]') && !!document.querySelector('#rldlg [data-rld=\"30\"]')")
           and "80.000" in (sc.txt('#rldlg [data-rld="14"]') or "")
           and "150.000" in (sc.txt('#rldlg [data-rld="30"]') or ""))

        # Bấm 30 ngày → mặc định tính 150.000đ (không phải 7.000 × 30 = 210.000đ)
        sc.page.click('#rldlg [data-rld="30"]')
        sc.page.wait_for_timeout(200)
        ck("bấm 30 ngày → tính đúng giá mặc định 150.000đ",
           "150.000" in (sc.txt("#rl-total") or "") and "giá mặc định 30 ngày" in (sc.txt("#rl-calc") or ""),
           (sc.txt("#rl-calc"), sc.txt("#rl-total")))
        sc.shot("3-hop-thue-30-ngay-mac-dinh.png", "#rldlg .dlg")

        # Chọn 2 máy × 30 ngày → 300.000đ
        sc.page.click('#rldlg [data-rlq="2"]')
        sc.page.wait_for_timeout(200)
        ck("2 máy × 30 ngày = 300.000đ (150.000 × 2)",
           "300.000" in (sc.txt("#rl-total") or "") and "× 2 máy" in (sc.txt("#rl-calc") or ""),
           (sc.txt("#rl-calc"), sc.txt("#rl-total")))

        # Tự nhập 14 vào ô số ngày → tự tính ngay 80.000đ × 2 = 160.000đ
        sc.page.fill("#rl-days", "14")
        sc.page.wait_for_timeout(150)
        ck("tự gõ 14 vào ô ngày → áp ngay giá mặc định 80.000đ × 2 = 160.000đ (oninput)",
           "160.000" in (sc.txt("#rl-total") or "") and "giá mặc định 14 ngày" in (sc.txt("#rl-calc") or ""),
           (sc.txt("#rl-calc"), sc.txt("#rl-total")))

        # Tự nhập 5 vào ô ngày → tính theo giá 1 ngày: 7.000 × 5 × 2 = 70.000đ
        sc.page.fill("#rl-days", "5")
        sc.page.wait_for_timeout(150)
        ck("tự gõ 5 vào ô ngày (không có mốc) → 7.000 × 5 × 2 = 70.000đ",
           "70.000" in (sc.txt("#rl-total") or "") and "7.000" in (sc.txt("#rl-calc") or ""),
           (sc.txt("#rl-calc"), sc.txt("#rl-total")))

        # Chuyển sang S9: không có mốc 14 ngày, nhưng có mốc chung 30 ngày = 150.000đ
        sc.page.click('#rldlg [data-rlm="s9"]')
        sc.page.wait_for_timeout(200)
        sc.page.fill("#rl-days", "14")
        sc.page.wait_for_timeout(150)
        ck("mẫu S9 không dính mốc riêng của S10 (14 ngày = 7.000 × 14 = 98.000đ)",
           "98.000" in (sc.txt("#rl-total") or ""), (sc.txt("#rl-calc"), sc.txt("#rl-total")))
        sc.page.click('#rldlg [data-rld="30"]')
        sc.page.wait_for_timeout(200)
        ck("mẫu S9 vẫn ăn mốc chung 30 ngày = 150.000đ",
           "150.000" in (sc.txt("#rl-total") or ""), (sc.txt("#rl-calc"), sc.txt("#rl-total")))

        # Đặt đơn 30 ngày
        sc.page.click("#rl-go")
        sc.page.wait_for_timeout(500)
        ords = sc.js("() => window.__RL.orders")
        ck("gửi RPC realphone_order đúng (p_model=s9, p_days=30)",
           len(ords) == 1 and ords[0].get("p_model") == "s9" and ords[0].get("p_days") == 30, ords)

        # Hộp gia hạn máy thật S10
        sc.js("async () => { myCloud = [%s]; await REALSHOP.renew('p-r'); }" % json.dumps(PH_REAL))
        sc.page.wait_for_timeout(500)
        ck("hộp gia hạn S10: 7 ngày = 49.000đ",
           "49.000" in (sc.txt("#rlr-total") or ""), sc.txt("#rlr-total"))
        sc.page.click('#rlrdlg [data-rld="30"]')
        sc.page.wait_for_timeout(200)
        ck("hộp gia hạn S10: bấm 30 ngày → giá mặc định 150.000đ",
           "150.000" in (sc.txt("#rlr-total") or "") and "giá mặc định 30 ngày" in (sc.txt("#rlr-unit") or ""),
           (sc.txt("#rlr-unit"), sc.txt("#rlr-total")))
        sc.shot("4-hop-gia-han-30-ngay-mac-dinh.png", "#rlrdlg .dlg")
        sc.page.fill("#rlr-x", "14")
        sc.page.wait_for_timeout(150)
        ck("hộp gia hạn S10: tự gõ 14 ngày → giá mặc định 80.000đ",
           "80.000" in (sc.txt("#rlr-total") or "") and "giá mặc định 14 ngày" in (sc.txt("#rlr-unit") or ""),
           (sc.txt("#rlr-unit"), sc.txt("#rlr-total")))
        sc.page.click("#rlr-go")
        sc.page.wait_for_timeout(400)
        rens = sc.js("() => window.__RL.renews")
        ck("gửi RPC realphone_renew đúng (p_id=p-r, p_days=14)",
           len(rens) == 1 and rens[0].get("p_id") == "p-r" and rens[0].get("p_days") == 14, rens)
        ck("Khách hàng không có lỗi JS", not sc.errors, sc.errors)
        sc.ctx.close()

        print("3. Tương thích ngược: chưa chạy SQL v101 → khách vẫn tính giá gốc (không lệch với máy chủ)")
        so = Site(br, html, admin=False, path="/", settings_data={"real_day_price": dp_cfg}, cat=CAT_BASE)
        so.rich()
        so.js("async () => { await REALSHOP.load(true); renderGrid(); }")
        so.page.wait_for_timeout(300)
        so.page.click('#grid .m3-row.real button[data-realbuy]')
        so.page.wait_for_timeout(400)
        so.page.click('#rldlg [data-rlm="s10"]')
        so.page.click('#rldlg [data-rld="30"]')
        so.page.wait_for_timeout(200)
        ck("chưa có v101: S10 30 ngày vẫn tính 7.500 × 30 = 225.000đ (khớp máy chủ)",
           "225.000" in (so.txt("#rl-total") or ""), so.txt("#rl-total"))
        so.ctx.close()
        br.close()

    print("4. App PC (bluepc.py) + App Android (RealPhone.java) + SQL v101")
    sys.path.insert(0, os.path.join(ROOT, "pc-client"))
    td = tempfile.mkdtemp(); os.environ["APPDATA"] = td; os.environ["HOME"] = td
    os.makedirs(os.path.join(td, "BlueRobloxPC"), exist_ok=True)
    import bluepc as B
    m10 = {"id": "s10", "price_day": 7500}
    m9 = {"id": "s9", "price_day": 6500}
    ck("PC: tắt day_price → 7.500 × 30 = 225.000", B.real_unit_total(m10, 30, CAT_BASE)[0] == 225000.0)
    ck("PC: bật day_price → S10 30 ngày = 150.000 (fixed=True)", B.real_unit_total(m10, 30, cat_on)[:2] == (150000.0, True))
    ck("PC: S10 14 ngày = 80.000 (rule riêng mẫu)", B.real_unit_total(m10, 14, cat_on)[:2] == (80000.0, True))
    ck("PC: S9 14 ngày = 7.000 × 14 = 98.000 (dùng price_1)", B.real_unit_total(m9, 14, cat_on)[:2] == (98000.0, False))
    ck("PC: day_options S10 gồm 14 và 30", 14 in B.real_days_list("s10", (1, 3, 7, 15, 30), 90, cat_on))
    pc_sum_all = B.real_day_summary(cat_on, {"balance": 0}, limit=2)
    pc_sum_s10 = B.real_day_summary(cat_on, {"balance": 0}, "s10", limit=3)
    ck("PC: real_day_summary hiện đúng mốc ngày cố định (khớp Web)",
       "14 ngày: 80.000" in pc_sum_all and "30 ngày: 150.000" in pc_sum_all and "14 ngày: 80.000" in pc_sum_s10, (pc_sum_all, pc_sum_s10))
    pc_rows = B.vt_rows("real", {"real": cat_on}, {"balance": 0})
    s10_row = next((r for r in pc_rows if r.get("id") == "s10"), None)
    ck("PC: vt_from & vt_rows áp Giá 1 ngày (7.000đ) và hiện mốc ngày cố định trên thẻ Máy thật",
       B.vt_from("real", {"real": cat_on}, {"balance": 0}) == 7000
       and s10_row is not None and s10_row.get("price") == 7000
       and "14 ngày: 80.000" in (s10_row.get("spec") or "") and "30 ngày: 150.000" in (s10_row.get("spec") or ""), s10_row)
    pc_src = open(os.path.join(ROOT, "pc-client", "bluepc.py"), encoding="utf-8").read()
    ck("PC: hộp Thuê & Gia hạn máy thật chia dòng chip (wrap=3 if has_fx else 5) + ô 'Số ngày khác:' xuống dòng riêng (không bị cắt)",
       pc_src.count("wrap=3 if has_fx else 5") >= 2
       and 'self.label(line, "Số ngày khác:", self.app.f_s, DIM).pack(side="left")' in pc_src
       and 'self.sum = self.label(ft, "", self.app.f_t, TXT, wraplength=470)' in pc_src)
    shutil.rmtree(td, ignore_errors=True)

    rp_java = open(os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "RealPhone.java"), encoding="utf-8").read()
    ck("Android RealPhone.java có đủ dayPriceCfg · dayRulePrice · effDay · unitTotal · dayOptions",
       all(k in rp_java for k in ("dayPriceCfg()", "dayRulePrice(", "effDay(", "unitTotal(", "dayOptions(")))

    sql = open(os.path.join(ROOT, "blueroblox-site", "supabase", "cloudblue-v101-may-that-gia-ngay-mac-dinh.sql"), encoding="utf-8").read()
    ck("SQL v101 có đủ _real_day_price_cfg · _real_unit_total · realphone_catalog · realphone_order · realphone_renew · realphone_promo_check · real_day_price_v = 101",
       all(k in sql for k in ("_real_day_price_cfg", "_real_unit_total", "realphone_catalog", "realphone_order", "realphone_renew", "realphone_promo_check", '"real_day_price_v": 101')))

    # Kiểm chứng regex vá trong SQL v101 khớp đúng hàm realphone_order / realphone_promo_check / realphone_renew thật
    sample_order = "  base := md.price_day * p_days * q;"
    sample_promo = "  base := md.price_day * least(p_days, 365) * greatest(1, least(coalesce(p_qty, 1), 10));"
    sample_renew = "  base := md.price_day * p_days;"
    o2 = re.sub(r"([a-z0-9_]+)\.price_day\s*\*\s*p_days\s*\*\s*([a-z0-9_]+)", r"public._real_unit_total(\1.id, \1.price_day, p_days) * \2 /* v101 */", sample_order, count=1)
    p2 = re.sub(r"([a-z0-9_]+)\.price_day\s*\*\s*least\(p_days,\s*365\)", r"public._real_unit_total(\1.id, \1.price_day, least(p_days, 365)) /* v101 */", sample_promo, count=1)
    r2 = re.sub(r"([a-z0-9_]+)\.price_day\s*\*\s*p_days", r"public._real_unit_total(\1.id, \1.price_day, p_days) /* v101 */", sample_renew, count=1)
    ck("SQL v101 regex vá khớp đúng cả 3 hàm (order / promo / renew)",
       "public._real_unit_total(md.id, md.price_day, p_days) * q /* v101 */" in o2
       and "public._real_unit_total(md.id, md.price_day, least(p_days, 365)) /* v101 */" in p2
       and "public._real_unit_total(md.id, md.price_day, p_days) /* v101 */" in r2, (o2, p2, r2))

    print(f"\n=== KẾT QUẢ: {OK} đạt · {FAIL} lỗi ===\nẢnh chụp tại: {SHOTS}")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
