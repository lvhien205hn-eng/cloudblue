# -*- coding: utf-8 -*-
"""13/12b · #137 — 🧪 Bán thử nghiệm MÁY THẬT (BlueReal · SQL v99):
   1) Kiểm tĩnh blueroblox-site/index.html (RPC realphone_order_test, 6 mã REAL_TEST_*, admin rla-t-*,
      saveSettings({ real_test: ... }), ẩn nút gia hạn máy thử, giữ nguyên cp_test, parse JS bằng node --check).
   2) Kiểm trình duyệt thật (Playwright + fake_supabase.js) nếu có Chrome/Chromium.
   Chạy: python winpc/tests/web/test_web_real_test.py [blueroblox-site/index.html]"""
import datetime, json, os, re, shutil, subprocess, sys, tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
FAKE = os.path.join(HERE, "fake_supabase.js")
HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html"))
ORIGIN = "https://cloudblue.test"
ME = "00000000-0000-4000-8000-000000000001"
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:500])


def iso(sec):
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=sec)).isoformat()


def check_static(html):
    print("1. Kiểm tĩnh blueroblox-site/index.html")
    ck("có gọi RPC realphone_order_test (p_model, p_name)",
       'sb.rpc("realphone_order_test"' in html and re.search(r'sb\.rpc\("realphone_order_test",\s*\{\s*p_model:', html) is not None)
    ck("không gửi p_price / p_hours lên RPC realphone_order_test",
       not re.search(r'realphone_order_test",\s*\{[^}]*p_(price|hours)', html))
    ck("khi test.on false/thiếu thì testOf() trả null và không render nút thử",
       "t && t.on === true ? t : null" in html and 'const t = testOf(); if (!t) return "";' in html)
    ck("nút thử trên thẻ sản phẩm gắn data-realbuy + data-realtest='1'",
       'data-realbuy="1" data-realtest="1"' in html and "${testBtnHtml(0)}" in html and "${testBtnHtml(1)}" in html)

    codes = ["REAL_TEST_OFF", "REAL_TEST_TOPUP", "REAL_TEST_USED", "REAL_TEST_MODEL", "REAL_TEST_BAD", "REAL_TEST_NO_RENEW"]
    miss_c = [c for c in codes if c not in html]
    ck("có xử lý đủ 6 mã lỗi REAL_TEST_* (Việt + Anh)", not miss_c and all(re.search(r'\["' + c + r'",\s*"[^"]+",\s*"[^"]+"\]', html) for c in codes), miss_c)
    ck("có fallback 'Tính năng đang cập nhật' khi SQL chưa chạy (schema cache / Could not find)",
       re.search(r'/realphone_order_test\|schema cache\|Could not find/i', html) is not None)

    adm_ids = ["rla-t-on", "rla-t-hours", "rla-t-price", "rla-t-model", "rla-t-min", "rla-t-per", "rla-t-note", "rla-t-save", "rla-t-reset", "rla-t-pv", "rla-t-warn", "rla-t-cnt"]
    miss_id = [i for i in adm_ids if f'id="{i}"' not in html]
    ck("admin có đủ id rla-t-*", not miss_id, miss_id)
    ck("admin lưu bằng saveSettings({ real_test: ... })", "saveSettings({ real_test:" in html)
    ck("admin công tắc rla-t-on gạt là lưu ngay với đúng thông báo toast",
       "Đã BẬT bán thử — khách thấy ngay" in html and "Đã TẮT bán thử — khách chỉ thuê giá thật" in html)
    ck("admin nút làm mới lượt thử đặt since và có confirm()",
       'rla-t-reset' in html and 'since: new Date().toISOString()' in html and 'if (!confirm("Làm mới lượt thuê thử' in html)
    ck("admin cảnh báo vàng khi SITE.real_test_v < 99",
       "SITE.real_test_v" in html and ">= 99" in html and "Cần chạy SQL v99 trước — khách chưa thấy" in html)

    ck("máy thử ẩn nút Gia hạn ở cả renderCloud và m3MineCard",
       html.count("const rlTrial = !!") >= 1 and "rlTrial = !!(p.real_device && (p.real_test || +p.trial_hours > 0))" in html
       and html.count("!rlTrial") >= 2 and "if (isTrial(p)) return toast(" in html)

    ck("không động vào cp_test (cpTestCfg / cpTestReady / cpTestPrice / cloudphone_order_test còn nguyên)",
       all(k in html for k in ("function cpTestCfg()", "function cpTestReady()", "function cpTestPrice()", "function cpTestBadge(", 'sb.rpc("cloudphone_order_test"')))

    node = shutil.which("node")
    if node:
        scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S | re.I)
        bad = []
        for idx_i, code in enumerate(scripts):
            if not code.strip():
                continue
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
                tf.write(code)
                path = tf.name
            try:
                r = subprocess.run([node, "--check", path], capture_output=True, text=True, timeout=20)
                if r.returncode != 0:
                    bad.append(f"script#{idx_i}: {(r.stderr or r.stdout).strip()[:200]}")
            finally:
                try:
                    os.unlink(path)
                except OSError:
                    pass
        ck(f"parse JS của index.html qua node --check ({len(scripts)} khối <script>)", not bad, bad)
    else:
        print("  (bỏ qua node --check: không tìm thấy node trong PATH)")


def find_browser_exe():
    cands = [
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for p in cands:
        if os.path.exists(p):
            return p
    return None


CAT_BASE = {
    "name": "BlueReal", "on": True, "max_days": 90,
    "models": [
        {"id": "s9", "name": "Galaxy S9", "android": "10", "ram": 4, "cpu": 8, "res": "1440x2960", "price_day": 5000, "note": "Samsung Galaxy S9", "stock": 1, "total": 1},
        {"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "cpu": 8, "res": "1440x3040", "price_day": 6000, "note": "Samsung Galaxy S10", "stock": 2, "total": 3},
    ],
}
ADM_STATE = {
    "name": "BlueReal", "on": True, "max_days": 90,
    "models": [dict(CAT_BASE["models"][0], active=True, sort=1, devices=1), dict(CAT_BASE["models"][1], active=True, sort=2, devices=3)],
    "devices": [], "seen": [],
}


def make_hook(cat, adm):
    return """(() => {
      window.__RT = { cat: %s, adm: %s, orders: [], orderErr: null, renewErr: null };
      window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
        realphone_catalog: () => JSON.parse(JSON.stringify(window.__RT.cat)),
        realphone_order_test: (a) => {
          window.__RT.orders.push(a);
          if (window.__RT.orderErr) return { data: null, error: window.__RT.orderErr };
          return { id: 'p-trial-new', status: 'pending', real_device: 'd9', real_model: a.p_model, real_test: true, trial_hours: 2 };
        },
        realphone_renew: (a) => {
          if (window.__RT.renewErr) return { data: null, error: window.__RT.renewErr };
          return { id: a.p_id, pending_renew_days: a.p_days };
        },
        admin_real_state: () => JSON.parse(JSON.stringify(window.__RT.adm)),
        cloudphone_status: () => ({ maint: false, online: true, free_ram: 80, free_cpu: 80, android: { '12': { free_ram: 40, free_cpu: 40, online: true } } }),
      });
    })();""" % (json.dumps(cat), json.dumps(adm))


class Site:
    def __init__(self, browser, html, cat, admin=False, path="/", phones=None, settings_data=None, accept_confirm=False):
        self.errors = []
        self.dialogs = []
        self.ctx = browser.new_context(viewport={"width": 1400, "height": 1000}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        db = {
            "product_list": [], "products": [], "cloud_phones": phones or [], "pc_machines": [],
            "settings": [{"id": 1, "data": settings_data or {}}],
            "cloudphone_pricing": [{"id": 1, "android_versions": "12", "min_ram": 2, "min_cpu": 2, "max_ram": 16, "max_cpu": 32,
                                    "price_ram_gb_day": 300, "price_cpu_day": 350, "min_days": 1, "max_days": 90}],
        }
        init = {"admin": admin, "db": db}
        self.ctx.add_init_script(
            "window.__FAKE_INIT = %s; %s try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); } catch (e) {}"
            % (json.dumps(init), make_hook(cat, ADM_STATE))
        )
        self.page = self.ctx.new_page()
        self.html = html
        self.fake = open(FAKE, encoding="utf-8").read()
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append("pageerror: " + str(e).splitlines()[0][:300]))
        self.page.on("dialog", lambda d: (self.dialogs.append(d.message), d.accept() if accept_confirm else d.dismiss()))
        self.page.goto(ORIGIN + path, wait_until="load")
        self.page.wait_for_timeout(1800)

    def route(self, route):
        u = route.request.url
        if "/api/notify-admin" in u:
            return route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
        if u.split("#")[0].split("?")[0] in (ORIGIN + "/admin", ORIGIN + "/"):
            return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        if "supabase-js" in u:
            return route.fulfill(status=200, content_type="application/javascript", body=self.fake)
        return route.fulfill(status=204, body="")

    def js(self, expr, arg=None):
        return self.page.evaluate(expr, arg)

    def txt(self, sel):
        return self.js("q => { const e = document.querySelector(q); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; }", sel)

    def close(self):
        self.ctx.close()


def check_browser(html):
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print(f"\n(Bỏ qua kiểm trình duyệt: chưa cài playwright — {e})")
        return

    exe = find_browser_exe()
    with sync_playwright() as pw:
        try:
            br = pw.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else pw.chromium.launch(args=["--no-sandbox"])
        except Exception as e:
            print(f"\n(Bỏ qua kiểm trình duyệt: không mở được Chrome/Chromium — {e})")
            return

        print("\n2. Kiểm trình duyệt — Khách (tắt / bật / điều kiện / đặt thử / danh sách máy)")
        # 2a. test.on = false -> no trial button
        cat_off = dict(CAT_BASE, test={"on": False})
        s = Site(br, html, cat_off)
        s.js("async () => { await REALSHOP.load(true); renderGrid(); }")
        s.page.wait_for_timeout(300)
        ck("test.on=false → trang chủ KHÔNG hiện nút thử [data-realtest]",
           s.js("() => !document.querySelector('#grid [data-realtest]')") and not s.errors, s.errors)
        s.close()

        # 2b. test.on = true, eligible user, locked model s10
        cat_on = dict(CAT_BASE, test={
            "on": True, "hours": 2, "price": 0, "model": "s10", "min_topup": 100000, "per_user": 1,
            "note": "Trải nghiệm nhanh", "note_en": "Quick try",
            "me": {"topup": 200000, "used": 0, "ok": True, "need": 0},
        })
        s = Site(br, html, cat_on)
        s.js("async () => { await REALSHOP.load(true); renderGrid(); }")
        s.page.wait_for_timeout(300)
        tbtn = s.txt("#grid .m3-row.real [data-realtest='1']") or ""
        ck("test.on=true → thẻ máy thật hiện nút '🧪 Thuê thử 2 giờ · Miễn phí'",
           "Thuê thử 2 giờ" in tbtn and "Miễn phí" in tbtn, tbtn)
        s.page.click("#grid .m3-row.real [data-realtest='1']")
        s.page.wait_for_timeout(500)
        ck("mở bảng thuê ở chế độ thử: hộp #rl-test bật, ẩn số ngày / số máy / mã giảm giá / Blue",
           s.js("""() => {
             const sw = document.getElementById('rl-test-sw');
             const daysF = document.getElementById('rl-days')?.closest('.cpf');
             const qtyF = document.getElementById('rl-qty')?.closest('.cpf');
             const promo = document.getElementById('rl-promo');
             const blue = document.getElementById('rl-bluebox');
             return !!(sw && sw.checked && daysF && daysF.hidden && qtyF && qtyF.hidden && !promo && blue && blue.hidden);
           }"""))
        ck("test.model='s10' → chỉ chọn được Galaxy S10, Galaxy S9 bị tắt + làm mờ",
           s.js("() => document.querySelector('#rldlg [data-rlm=\"s10\"]').classList.contains('on') && document.querySelector('#rldlg [data-rlm=\"s9\"]').disabled"))
        ck("hiện điều kiện (1 máy · nạp tổng từ 100.000đ · không gia hạn) & tổng = Miễn phí",
           "Mỗi tài khoản 1 máy" in (s.txt("#rl-test") or "") and "100.000" in (s.txt("#rl-test") or "")
           and "Miễn phí" in (s.txt("#rl-total") or ""), (s.txt("#rl-test"), s.txt("#rl-total")))
        s.page.fill("#rl-name", "Máy thử của tôi")
        s.page.click("#rl-go")
        s.page.wait_for_timeout(600)
        ck("bấm Thuê thử → gọi RPC realphone_order_test({p_model:'s10', p_name:'Máy thử của tôi'}) & đóng bảng",
           s.js("() => window.__RT.orders") == [{"p_model": "s10", "p_name": "Máy thử của tôi"}]
           and s.js("() => document.getElementById('rldlg').hidden") is True, s.js("() => window.__RT.orders"))
        ck("không pageerror", not s.errors, s.errors)
        s.close()

        # 2c. me.ok = false, need > 0 -> button says Nạp thêm ... and opens topup
        cat_need = dict(CAT_BASE, test={
            "on": True, "hours": 2, "price": 0, "model": "", "min_topup": 100000, "per_user": 1,
            "note": "", "note_en": "", "me": {"topup": 40000, "used": 0, "ok": False, "need": 60000},
        })
        s = Site(br, html, cat_need)
        s.js("async () => { await REALSHOP.load(true); renderGrid(); }")
        s.page.wait_for_timeout(300)
        s.page.click("#grid .m3-row.real [data-realtest='1']")
        s.page.wait_for_timeout(500)
        go_txt = s.txt("#rl-go") or ""
        ck("me.need=60000 → nút chính là 'Nạp thêm 60.000đ để thuê thử'",
           "Nạp thêm" in go_txt and "60.000" in go_txt, go_txt)
        s.page.click("#rl-go")
        s.page.wait_for_timeout(400)
        ck("bấm nút Nạp thêm → mở hộp nạp tiền (#topup)", s.js("() => !document.getElementById('topup').hidden"))
        s.close()

        # 2d. me.used >= per_user -> error message & disabled button; admin bypass still works
        cat_used = dict(CAT_BASE, test={
            "on": True, "hours": 2, "price": 0, "model": "", "min_topup": 100000, "per_user": 1,
            "note": "", "note_en": "", "me": {"topup": 200000, "used": 1, "ok": False, "need": 0},
        })
        s = Site(br, html, cat_used, admin=False)
        s.js("async () => { await REALSHOP.load(true); renderGrid(); }")
        s.page.wait_for_timeout(300)
        s.page.click("#grid .m3-row.real [data-realtest='1']")
        s.page.wait_for_timeout(500)
        ck("khách đã dùng lượt → báo 'Bạn đã dùng lượt thuê thử' và nút chính bị tắt",
           "Bạn đã dùng lượt thuê thử" in (s.txt("#rl-err") or "") and s.js("() => document.getElementById('rl-go').disabled"),
           s.txt("#rl-err"))
        s.close()

        s = Site(br, html, cat_used, admin=True)
        s.js("async () => { await REALSHOP.load(true); renderGrid(); }")
        s.page.wait_for_timeout(300)
        s.page.click("#grid .m3-row.real [data-realtest='1']")
        s.page.wait_for_timeout(500)
        ck("admin với me.ok=false → nút chính VẪN bật và ghi chú '(admin thử)'",
           not s.js("() => document.getElementById('rl-go').disabled") and "(admin thử)" in (s.txt("#rl-go") or ""),
           s.txt("#rl-go"))
        s.close()

        # 2e. Server errors REAL_TEST_USED and schema cache
        s = Site(br, html, cat_on)
        s.js("async () => { window.__RT.orderErr = { code: 'P0001', message: 'REAL_TEST_USED: used' }; await REALSHOP.load(true); REALSHOP.buy('', true); }")
        s.page.wait_for_timeout(500)
        s.page.click("#rl-go")
        s.page.wait_for_timeout(500)
        ck("lỗi REAL_TEST_USED từ RPC → hiện câu báo lỗi rõ và giữ bảng mở",
           "hết lượt thuê thử" in (s.txt("#rl-err") or "") and not s.js("() => document.getElementById('rldlg').hidden"),
           s.txt("#rl-err"))
        s.js("() => { window.__RT.orderErr = { code: 'PGRST202', message: 'Could not find the function public.realphone_order_test in the schema cache' }; }")
        s.page.click("#rl-go")
        s.page.wait_for_timeout(500)
        ck("lỗi schema cache → hiện 'Tính năng đang cập nhật'",
           "Tính năng đang cập nhật" in (s.txt("#rl-err") or ""), s.txt("#rl-err"))
        s.close()

        # 2f. My Phones list: trial phone hides Renew & shows trial tag, normal phone keeps Renew
        phones = [
            {"id": "p-tr", "name": "Máy thử S10", "user_id": ME, "status": "active", "android": "12", "ram": 8, "cpu": 8,
             "res": "1440x3040", "fps": 30, "node": "box1", "container": "real_d1", "expires_at": iso(5400),
             "created_at": iso(-600), "is_free": False, "stream_url": "x", "real_device": "d1", "real_model": "s10",
             "real_test": True, "trial_hours": 2, "trial_end": iso(5400)},
            {"id": "p-ok", "name": "Máy thường S10", "user_id": ME, "status": "active", "android": "12", "ram": 8, "cpu": 8,
             "res": "1440x3040", "fps": 30, "node": "box1", "container": "real_d2", "expires_at": iso(86400 * 5),
             "created_at": iso(-3600), "is_free": False, "stream_url": "x", "real_device": "d2", "real_model": "s10"},
        ]
        s = Site(br, html, cat_on, phones=phones)
        s.js("async () => { await REALSHOP.load(true); await openCloud(); }")
        s.page.wait_for_timeout(700)
        cards = s.js("""() => [...document.querySelectorAll('#cp-list .vmi')].map(el => ({
          txt: el.innerText.replace(/\\s+/g, ' ').trim(),
          renew: !!el.querySelector('[data-cprenew]')
        }))""")
        ck("máy thật thử hiện '🧪 Thử 2 giờ' + 'còn ...' và ẨN nút Gia hạn",
           len(cards) == 2 and "Thử 2 giờ" in cards[0]["txt"] and "còn " in cards[0]["txt"] and not cards[0]["renew"], cards)
        ck("máy thật thường vẫn có nút Gia hạn bình thường", len(cards) == 2 and cards[1]["renew"], cards)
        s.close()

        print("\n3. Kiểm trình duyệt — Admin › 📱 Máy thật › 🧪 Bán thử nghiệm")
        s = Site(br, html, cat_off, admin=True, path="/admin", settings_data={"real_test_v": 98}, accept_confirm=True)
        s.js("() => document.querySelector('#adm-tabs button[data-tab=\"real\"]').click()")
        s.page.wait_for_timeout(800)
        ck("real_test_v < 99 → hiện cảnh báo vàng 'Cần chạy SQL v99 trước — khách chưa thấy'",
           "Cần chạy SQL v99 trước" in (s.txt("#rla-t-warn") or ""), s.txt("#rla-t-warn"))
        ck("mặc định 2 giờ · 0đ · nạp tối thiểu 100000 · 1 máy/tài khoản · xem trước 'Thuê thử 2 giờ · Miễn phí'",
           s.js("() => [document.getElementById('rla-t-hours').value, document.getElementById('rla-t-price').value, document.getElementById('rla-t-min').value, document.getElementById('rla-t-per').value]") == ["2", "0", "100000", "1"]
           and "Thuê thử 2 giờ" in (s.txt("#rla-t-pv") or "") and "Miễn phí" in (s.txt("#rla-t-pv") or ""), s.txt("#rla-t-pv"))

        # Validation rejects invalid hours (99)
        before_u = s.js("() => window.__FAKE.calls.filter(c => c.table === 'settings' && c.op === 'update').length")
        s.page.fill("#rla-t-hours", "99")
        s.page.click("#rla-t-save")
        s.page.wait_for_timeout(300)
        after_u = s.js("() => window.__FAKE.calls.filter(c => c.table === 'settings' && c.op === 'update').length")
        ck("nhập giờ = 99 (ngoài 1–72) → không lưu settings", before_u == after_u, (before_u, after_u))

        # Valid save stores numbers properly
        s.page.fill("#rla-t-hours", "4")
        s.page.fill("#rla-t-price", "5000")
        s.page.select_option("#rla-t-model", "s10")
        s.page.fill("#rla-t-min", "50000")
        s.page.fill("#rla-t-per", "2")
        s.page.fill("#rla-t-note", "Ghi chú thử")
        s.page.click("#rla-t-save")
        s.page.wait_for_timeout(400)
        saved = s.js("() => window.__FAKE.db.settings[0].data.real_test")
        ck("bấm Lưu → lưu settings.data.real_test với số đúng kiểu number",
           saved and saved["hours"] == 4 and saved["price"] == 5000 and saved["model"] == "s10"
           and saved["min_topup"] == 50000 and saved["per_user"] == 2 and saved["note"] == "Ghi chú thử"
           and isinstance(saved["hours"], int) and isinstance(saved["price"], int), saved)

        # Toggle instant save
        s.page.click("#rla-t-on", force=True)
        s.page.wait_for_timeout(400)
        ck("gạt công tắc rla-t-on → lưu ngay on=true",
           s.js("() => window.__FAKE.db.settings[0].data.real_test.on") is True)

        # Reset button with confirm() sets since
        s.page.click("#rla-t-reset")
        s.page.wait_for_timeout(400)
        since = s.js("() => window.__FAKE.db.settings[0].data.real_test.since")
        ck("bấm 🔄 Làm mới lượt thử → gọi confirm() và đặt since dạng ISO",
           bool(s.dialogs) and isinstance(since, str) and "T" in since, (s.dialogs, since))
        ck("admin không pageerror", not s.errors, s.errors)
        s.close()
        br.close()


def main():
    html = open(HTML, encoding="utf-8").read()
    check_static(html)
    check_browser(html)
    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
