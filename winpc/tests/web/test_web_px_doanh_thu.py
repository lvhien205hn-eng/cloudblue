# -*- coding: utf-8 -*-
"""Thử phần Proxy tự biến mất sau giờ giữ + Doanh thu proxy (SQL v126) + Chi phí điện/lãi ròng + dòng Proxy ở Tổng quan.
   Chrome thật (Playwright) + Supabase giả (fake_supabase.js); chỉ dùng IP / tên miền tài liệu, không gọi ra ngoài.
   python winpc/tests/web/test_web_px_doanh_thu.py [blueroblox-site/index.html]"""
import datetime
import json
import os
import sys
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
FAKE = os.path.join(HERE, "fake_supabase.js")
HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
ORIGIN = "https://cloudblue.test"
H1 = "11111111-1111-4111-8111-111111111111"
H2 = "22222222-2222-4222-8222-222222222222"
OK = FAIL = 0


def find_chrome():
    cands = [
        os.environ.get("CHROME_PATH") or "",
        os.environ.get("CHROME") or "",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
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
        print("  ✗", name, "→", str(extra)[:900])


def iso(sec):
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=sec)).isoformat()


PRICES = {
    "v6": {"1": {"1": 5000, "7": 25000, "30": 80000}, "2": {"30": 45000}},
    "v4": {"1": {"7": 50000, "30": 150000}, "2": {"7": 30000, "30": 90000}},
}
SHOP = {
    "sell": True, "admin": False, "prices": PRICES, "port": 18899, "max_qty": 20,
    "note": "", "fb4": False, "grace_h": 5, "v": 65,
    "stock": {"v6": {"1": 5, "2": 8, "3": 0, "4": 0, "5": 0}, "v4": {"1": 3, "2": 6, "3": 0, "4": 0, "5": 0}},
}


def px_item(pid, user, until_s, expired, delete_s, kind="v6", share=1):
    return {
        "id": pid, "kind": kind, "share": share, "host": "203.0.113.50", "port": 18899,
        "user": user, "pass": "pass00000000%04d" % pid,
        "ip": "2001:db8:5:77::%x" % pid if kind == "v6" else "203.0.113.%d" % (pid % 200 + 10),
        "label": "Proxy %d" % pid, "until": iso(until_s), "expired": expired,
        "delete_at": iso(delete_s), "rot": None, "iplink": None, "chk": None,
        "rot_mode": "keep", "rot_min": None, "rot_clean": True,
        "locked": False, "lock_reason": None,
        "online": True, "prices": {"7": 25000, "30": 80000}, "created_at": iso(-86400 * 10),
    }


def make_adm():
    return {
        "v": 65, "active": 3, "revenue_month": 500000, "stock": SHOP["stock"],
        "settings": {
            "sell": True, "maint": False, "maint_msg": None, "pub_port": 18899, "pub_host": None,
            "prices": PRICES, "bw_kbps": 20000, "fb4": False, "sale4": True, "v6_units": 200,
            "max_qty": 20, "max_conns": 64, "grace_h": 5, "note": "",
        },
        "hosts": [
            {
                "id": H1, "name": "host-test-01", "status": "ready", "online": True, "px": True,
                "v6": "2001:db8:5:77::/64", "sess": [1, 2], "pk": None, "ppp_gen": 0, "ppp_ok": 0,
                "ppp_wait": False, "ppp_err": None, "ep": "203.0.113.50", "lan": "192.168.77.10",
                "acct": False, "disc": None, "used6": 2, "used4": 1, "n": 3, "ver": "27/12b",
            },
            {
                "id": H2, "name": "host-test-02", "status": "ready", "online": False, "px": True,
                "v6": "2001:db8:5:78::/64", "sess": [], "pk": None, "ppp_gen": 0, "ppp_ok": 0,
                "ppp_wait": False, "ppp_err": None, "ep": "203.0.113.51", "lan": "192.168.77.11",
                "acct": False, "disc": None, "used6": 0, "used4": 0, "n": 0, "ver": "27/12b",
            },
        ],
        "proxies": [
            {"id": 301, "user": "khach1", "email": "alice@example.test", "host": "host-test-01", "kind": "v6", "unit": "s001", "share": 1,
             "username": "pxactive01", "ip": "2001:db8:5:77::12d", "until": iso(5 * 86400), "status": "active", "expired": False, "price": 80000, "created_at": iso(-86400), "label": ""},
        ],
    }


def make_rev():
    recent = [
        {"at": iso(-120), "user": 'khach<img src=x onerror="window.__revXss=1">', "kind": "new", "item": "Proxy dân cư IPv6 · riêng · 30 ngày", "days": 30, "amt": 80000},
        {"at": iso(-600), "user": "khachB", "kind": "renew", "item": "Proxy dân cư IPv4 · share 2 · 7 ngày", "days": 7, "amt": 30000},
    ]
    for i in range(14):
        recent.append({"at": iso(-1200 - i * 300), "user": "khach%d" % (i + 3), "kind": "new", "item": "Proxy dân cư IPv6 · share 2 · 30 ngày", "days": 30, "amt": 45000})
    return {
        "ok": True, "v": 126, "at": iso(0),
        "today": 45000, "today_n": 1,
        "month": 500000, "month_n": 6,
        "prev": 320000, "prev_n": 4,
        "total": 1250000, "total_n": 15,
        "new_amt": 900000, "new_n": 10,
        "renew_amt": 350000, "renew_n": 5,
        "px_sold": 14, "gift_n": 3, "skip_n": 2, "skip_amt": 160000,
        "by_type": [
            {"kind": "v6", "share": 1, "n": 9, "px": 10, "month": 320000, "total": 800000},
            {"kind": "v4", "share": 2, "n": 6, "px": 4, "month": 180000, "total": 450000},
        ],
        "months": [
            {"month": "2026-12", "closed": False, "amt": 500000, "n": 6, "new_amt": 350000, "renew_amt": 150000},
            {"month": "2026-11", "closed": True, "amt": 320000, "n": 4, "new_amt": 200000, "renew_amt": 120000},
        ],
        "recent": recent,
    }


HOOK = """(() => { const V = window.__PX; const c = v => JSON.parse(JSON.stringify(v));
  const raise = (m, code) => ({ data: null, error: { code: code || 'P0001', message: m } });
  window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
    vm_shop_info: () => ({ sell: false, plans: [], images: [] }),
    px_shop_info: () => c(V.shop),
    px_my: () => V.myErr ? raise(V.myErr, 'FETCH_ERR') : c(V.my),
    px_admin_state: () => c(V.adm),
    px_admin_abuse: () => ({ block: { on: true, lock: 5, d: [], w: [], a: [] }, items: [] }),
    px_admin_settings: a => { Object.assign(V.adm.settings, a.p_patch); return c(V.adm.settings); },
    px_admin_revenue: () => V.revErr ? raise(V.revErr, V.revErrCode || 'PGRST202') : c(V.rev),
    admin_stats: () => ({ generated_at: '10:00 29/12/2026', revenue_total: 1000000, revenue_today: 45000, revenue_month: 500000,
      topup_total: 2000000, balance_total: 100000, customers: 10, orders_done: 5, top_products: [] }),
    admin_rev_months: () => ({ year: 2026, cur: '2026-12', years: [2026], elec_price: 3000, watt_total: 0, months: [], total: { rev: 0, kwh: 0, elec_cost: 0, other_cost: 0, profit: 0 } }),
    admin_rev_services: () => c(V.rsv || { ok: true, at: new Date().toISOString(), rows: [] }),
    admin_rev_list: () => [],
  }); })();"""


class Site:
    def __init__(self, browser, html, admin, px, path="/", vp=(1360, 900), lang="vi", db_extra=None):
        self.errors = []
        self.ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        db = {"product_list": [], "products": [], "cloud_phones": [], "pc_machines": [], "settings": [{"id": 1, "data": {}}]}
        if db_extra:
            db.update(db_extra)
        init = {"admin": admin, "db": db}
        self.ctx.add_init_script(
            "window.__FAKE_INIT = %s; window.__PX = %s; %s try { localStorage.setItem('br_lang', %s); localStorage.setItem('br_lite', '1'); } catch (e) {}"
            % (json.dumps(init), json.dumps(px), HOOK, json.dumps(lang))
        )
        self.page = self.ctx.new_page()
        self.html = html
        self.fake = open(FAKE, encoding="utf-8").read()
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append("pageerror: " + str(e).splitlines()[0][:300]))
        self.page.on("console", lambda m: self.errors.append("console: " + m.text[:300]) if m.type == "error" and "Failed to load resource" not in m.text else None)
        self.page.on("dialog", lambda d: (self.errors.append("DIALOG: " + d.message), d.dismiss()))
        self.page.goto(ORIGIN + path, wait_until="load")
        self.page.wait_for_timeout(2000)

    def route(self, route):
        u = route.request.url
        if u in (ORIGIN + "/admin", ORIGIN + "/"):
            return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        if "supabase-js" in u:
            return route.fulfill(status=200, content_type="application/javascript", body=self.fake)
        return route.fulfill(status=204, body="")

    def js(self, expr, arg=None): return self.page.evaluate(expr, arg)
    def calls(self, name): return self.js("n => window.__FAKE.calls.filter(c => c.kind === 'rpc' && c.name === n).map(c => c.args)", name)
    def txt(self, sel): return self.js("q => { const e = document.querySelector(q); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; }", sel)
    def vis(self, sel): return self.js("q => { const e = document.querySelector(q); if (!e) return false; const r = e.getBoundingClientRect(); return !e.closest('[hidden]') && r.width > 0 && r.height > 0; }", sel)
    def close(self): self.ctx.close()


def data(**kw):
    d = {"shop": json.loads(json.dumps(SHOP)), "my": {"sell": True, "grace_h": 5, "v": 65, "items": []}, "adm": make_adm(), "rev": make_rev()}
    d.update(kw)
    return d


def main():
    html = open(HTML, encoding="utf-8").read()
    chrome = find_chrome()
    launch_kw = {"args": ["--no-sandbox"]}
    if chrome:
        launch_kw["executable_path"] = chrome

    with sync_playwright() as pw:
        br = pw.chromium.launch(**launch_kw)

        print("1. Khách: 3 proxy (đang chạy · hết hạn còn giờ giữ · hết hạn quá giờ giữ)")
        my1 = {
            "sell": True, "grace_h": 5, "v": 65,
            "items": [
                px_item(301, "pxactive01", 5 * 86400, False, 6 * 86400),
                px_item(302, "pxgrace02", -2 * 3600, True, 3 * 3600, kind="v4", share=2),
                px_item(303, "pxgone03", -6 * 3600, True, -3600),
            ],
        }
        s = Site(br, html, False, data(my=my1))
        c302 = s.txt('[data-px="302"]') or ""
        ck("hiện proxy đang chạy (#301) và proxy hết hạn còn giờ giữ (#302), ẨN proxy quá giờ giữ (#303)",
           s.vis("#px-mine")
           and s.js("() => !!document.querySelector('[data-px=\"301\"]')")
           and s.js("() => !!document.querySelector('[data-px=\"302\"]')")
           and not s.js("() => !!document.querySelector('[data-px=\"303\"]')"),
           s.txt("#px-mine"))
        ck("proxy hết hạn còn giờ giữ có câu 'quá giờ này proxy tự gỡ khỏi đây'",
           "quá giờ này proxy tự gỡ khỏi đây" in c302, c302)
        ck("tiêu đề ghi 2 proxy và số trên menu là 2",
           "2 proxy" in (s.txt("#px-mine-n") or "") and s.txt("#px-nav-badge") == "2",
           (s.txt("#px-mine-n"), s.txt("#px-nav-badge")))
        ck("không lỗi trang (1)", not s.errors, s.errors)
        s.close()

        print("2. Khách: chỉ có proxy quá giờ giữ → ẩn cả khung #px-mine")
        my2 = {"sell": True, "grace_h": 5, "v": 65, "items": [px_item(303, "pxgone03", -6 * 3600, True, -3600)]}
        s = Site(br, html, False, data(my=my2))
        ck("chỉ có proxy quá giờ giữ → khung #px-mine ẩn và badge menu ẩn",
           not s.vis("#px-mine") and s.js("() => document.getElementById('px-mine').hidden === true")
           and not s.vis("#px-nav-badge") and not s.errors, s.errors)
        s.close()

        print("3. Khách: giờ giữ trôi qua khi px_my trả lỗi mạng → tự biến mất khi gọi PXSHOP.mineLoad(true)")
        my3 = {"sell": True, "grace_h": 5, "v": 65, "items": [px_item(304, "pxexpire04", 60, False, 120)]}
        s = Site(br, html, False, data(my=my3))
        ck("ban đầu proxy #304 đang hiện", s.vis("#px-mine") and s.js("() => !!document.querySelector('[data-px=\"304\"]')"))
        n0 = len(s.calls("px_my"))
        orig_exp = s.js("""async () => {
          window.__PX.myErr = 'Network error';
          const origNow = Date.now;
          Date.now = () => origNow() + 600000;
          await window.PXSHOP.mineLoad(true);
          return window.PXSHOP.mine.items[0].expired;
        }""")
        s.page.wait_for_timeout(200)
        ck("sau khi giờ giữ trôi qua + px_my lỗi mạng → proxy tự biến mất, khung ẩn, không sửa bản gốc",
           len(s.calls("px_my")) > n0 and not s.vis("#px-mine")
           and not s.js("() => !!document.querySelector('[data-px=\"304\"]')")
           and orig_exp is False and not s.errors, (len(s.calls("px_my")), orig_exp, s.errors))
        s.close()

        print("4. Admin › 🌐 Proxy: khung doanh thu #pxa-rev · XSS · ⟳ Cập nhật · giữ details · gõ dở ô giá")
        s = Site(br, html, True, data(), path="/admin", vp=(1600, 1000))
        s.page.click('#adm-grp button[data-grp="mach"]')
        s.page.wait_for_timeout(250)
        s.page.click('#adm-tabs button[data-tab="px"]')
        s.page.wait_for_timeout(700)

        rev_txt = s.txt("#pxa-rev") or ""
        grace_lbl = s.js("() => { const el = document.getElementById('pxa-grace'); return el && el.closest('label') ? el.closest('label').innerText : ''; }")
        ck("nhãn ô giữ IP sau hết hạn ghi rõ quá giờ này proxy tự biến mất",
           "quá giờ này proxy tự biến mất ở trang khách" in grace_lbl, grace_lbl)
        ck("#pxa-rev nằm ngay sau #pxa-top và trước #pxa-set (kèm #pxa-elec)",
           s.js("""() => {
             const a = document.getElementById('pxa-top'), b = document.getElementById('pxa-rev'),
                   c = document.getElementById('pxa-elec'), d = document.getElementById('pxa-set');
             return !!(a && b && c && d && a.nextElementSibling === b && b.nextElementSibling === c && c.nextElementSibling === d);
           }"""))
        ck("4 ô tiền: Hôm nay (45.000 · 1 lượt) · Tháng này (500.000 · 6 lượt) · Tháng trước (320.000 · 4 lượt) · Từ trước tới nay (1.250.000 · 15 lượt)",
           "Doanh thu proxy" in rev_txt
           and "45.000" in rev_txt and "Hôm nay" in rev_txt and "1 lượt" in rev_txt
           and "500.000" in rev_txt and "Tháng này" in rev_txt and "6 lượt" in rev_txt
           and "320.000" in rev_txt and "Tháng trước" in rev_txt and "4 lượt" in rev_txt
           and "1.250.000" in rev_txt and "Từ trước tới nay" in rev_txt and "15 lượt" in rev_txt, rev_txt)
        ck("dòng tổng hợp: Thuê mới · Gia hạn · Tặng 0đ · Admin / tài khoản thử mua",
           "Thuê mới" in rev_txt and "900.000" in rev_txt and "10 lượt · 14 proxy" in rev_txt
           and "Gia hạn" in rev_txt and "350.000" in rev_txt and "5 lượt" in rev_txt
           and "Tặng 0đ: 3 proxy" in rev_txt
           and "Admin / tài khoản thử mua: 2 lượt" in rev_txt and "160.000" in rev_txt and "(không tính)" in rev_txt, rev_txt)

        s.page.click("#pxa-rev-det summary")
        s.page.wait_for_timeout(200)
        det_info = s.js("""() => {
          const det = document.getElementById('pxa-rev-det');
          const tbls = det ? [...det.querySelectorAll('table')] : [];
          return {
            open: !!(det && det.open),
            ntbl: tbls.length,
            t0: tbls[0] ? tbls[0].innerText.replace(/\\s+/g, ' ').trim() : '',
            t1: tbls[1] ? tbls[1].innerText.replace(/\\s+/g, ' ').trim() : '',
            t2: tbls[2] ? tbls[2].innerText.replace(/\\s+/g, ' ').trim() : '',
            t2rows: tbls[2] ? tbls[2].querySelectorAll('tbody tr').length : 0,
            xss: !!window.__revXss,
          };
        }""")
        ck("3 bảng trong #pxa-rev-det: theo tháng (T12/2026 đang tính) · theo loại · gần đây tối đa 15 dòng + thoát XSS",
           det_info["open"] and det_info["ntbl"] == 3
           and "T12/2026" in det_info["t0"] and "(đang tính)" in det_info["t0"] and "T11/2026" in det_info["t0"]
           and "IPv6" in det_info["t1"] and "Riêng" in det_info["t1"] and "IPv4" in det_info["t1"] and "Share 2 người" in det_info["t1"]
           and det_info["t2rows"] == 15 and "Thuê mới" in det_info["t2"] and "Gia hạn" in det_info["t2"]
           and "<img src=x onerror" in det_info["t2"] and not det_info["xss"], det_info)

        rc0 = len(s.calls("px_admin_revenue"))
        s.page.click("#pxa-rev-reload")
        s.page.wait_for_timeout(450)
        ck("bấm ⟳ Cập nhật gọi lại px_admin_revenue({p_months: 6}) và giữ #pxa-rev-det đang mở",
           len(s.calls("px_admin_revenue")) == rc0 + 1
           and s.calls("px_admin_revenue")[-1] == {"p_months": 6}
           and s.js("() => !!document.getElementById('pxa-rev-det').open"), s.calls("px_admin_revenue"))

        s.page.fill('[data-pxpr="v6|1|30"]', "777000")
        s.js("async () => { await window.PXSHOP.load(true); }")
        s.page.wait_for_timeout(400)
        ck("gõ dở ở ô giá thì admLoad không làm mất chữ và giữ #pxa-rev-det đang mở",
           s.js("() => document.querySelector('[data-pxpr=\"v6|1|30\"]').value") == "777000"
           and s.js("() => !!document.getElementById('pxa-rev-det').open"))

        print("6. Khung chi phí #pxa-elec: ghi chú · điền 200000 vào Chi phí khác · Lưu · lãi ròng")
        elec_txt = s.txt("#pxa-elec") or ""
        ck("khung #pxa-elec hiện đúng máy chủ online (1 / 2) + ghi chú 0 W + mặc định 0 W",
           s.vis("#pxa-elec") and "Proxy dân cư" in elec_txt
           and "1 / 2" in elec_txt and "Máy chủ proxy dùng chung với VPS ảo hoá" in elec_txt
           and s.js("() => document.getElementById('cbe-px-watt').value") == "0", elec_txt)
        s.page.fill("#cbe-px-extra", "200000")
        s.js("async () => { await window.PXSHOP.load(true); }")
        s.page.wait_for_timeout(350)
        ck("sửa ô Chi phí khác chưa lưu → admLoad không vẽ đè mất số",
           s.js("() => document.getElementById('cbe-px-extra').value") == "200000")
        s.page.click("#cbe-px-save")
        s.page.wait_for_timeout(500)
        saved = s.js("""() => {
          const ups = window.__FAKE.calls.filter(c => c.kind === 'from' && c.table === 'settings' && c.op === 'update');
          return ups.length ? ups[ups.length - 1].val : null;
        }""")
        ec = ((saved or {}).get("data") or {}).get("elec_cost") or {}
        net_txt = s.txt("#cbe-px-net") or ""
        ck("Lưu chi phí điện → settings gửi đi có elec_cost.px.extra = 200000, còn đủ pc/vm/real; lãi ròng = 300.000đ",
           ec.get("px", {}).get("extra") == 200000
           and all(k in ec for k in ("pc", "vm", "real", "px"))
           and "300.000" in net_txt, (ec, net_txt))
        ck("không lỗi trang (4 & 6)", not s.errors, s.errors)
        s.close()

        print("5. Admin: px_admin_revenue trả PGRST202 → hiện 'Chưa chạy SQL v126', phần khác vẫn đủ")
        s = Site(br, html, True, data(revErr="Could not find the function public.px_admin_revenue in the schema cache", revErrCode="PGRST202"), path="/admin", vp=(1600, 1000))
        s.page.click('#adm-grp button[data-grp="mach"]')
        s.page.wait_for_timeout(250)
        s.page.click('#adm-tabs button[data-tab="px"]')
        s.page.wait_for_timeout(700)
        ck("PGRST202 → khung #pxa-rev ghi 'Chưa chạy SQL v126' và các phần khác (#pxa-top, #pxa-set, #pxa-hosts, #pxa-list) vẫn đủ",
           "Chưa chạy SQL v126" in (s.txt("#pxa-rev") or "")
           and s.vis("#pxa-top") and s.vis("#pxa-set") and s.vis("#pxa-hosts") and s.vis("#pxa-list")
           and not s.errors, (s.txt("#pxa-rev"), s.errors))
        s.close()

        print("7. Tổng quan: dòng 🌐 Proxy luôn hiện · có số liệu thì đúng số · bấm gọi admin_rev_list(p_svc='px')")
        rsv_empty = {"ok": True, "at": iso(0), "rows": [{"p": "month", "svc": "cp", "kind": "new", "n": 2, "amt": 60000}]}
        s = Site(br, html, True, data(rsv=rsv_empty), path="/admin", vp=(1500, 1000))
        s.js("async () => { await loadStats(true); }")
        s.page.wait_for_timeout(700)
        row0 = s.js("() => { const r = document.querySelector('#rsv-tb tr[data-rsvsvc=\"px\"]'); return r ? r.innerText.replace(/\\s+/g, ' ').trim() : null; }")
        ck("chưa có doanh thu proxy → bảng Tổng quan vẫn hiện dòng '🌐 Proxy'",
           row0 is not None and "🌐 Proxy" in row0, row0)
        s.close()

        rsv_px = {
            "ok": True, "at": iso(0),
            "rows": [
                {"p": "month", "svc": "cp", "kind": "new", "n": 1, "amt": 50000},
                {"p": "month", "svc": "px", "kind": "new", "n": 2, "amt": 160000},
                {"p": "month", "svc": "px", "kind": "renew", "n": 1, "amt": 45000},
            ],
        }
        s = Site(br, html, True, data(rsv=rsv_px), path="/admin", vp=(1500, 1000))
        s.js("async () => { await loadStats(true); }")
        s.page.wait_for_timeout(700)
        cells = s.js("() => { const r = document.querySelector('#rsv-tb tr[data-rsvsvc=\"px\"]'); return r ? [...r.cells].map(c => c.innerText.replace(/\\s+/g, ' ').trim()) : null; }")
        ck("admin_rev_services có svc px → hiện đúng số (thuê mới 160.000 · gia hạn 45.000 · tổng 205.000)",
           cells and "🌐 Proxy" in cells[0] and "160.000" in cells[1] and "2 lượt" in cells[1]
           and "45.000" in cells[2] and "1 lượt" in cells[2] and "205.000" in cells[5], cells)
        s.page.click('#rsv-tb tr[data-rsvsvc="px"]')
        s.page.wait_for_timeout(500)
        l_calls = s.calls("admin_rev_list")
        ck("bấm dòng 🌐 Proxy → gọi admin_rev_list với p_svc = 'px'",
           bool(l_calls) and l_calls[-1].get("p_svc") == "px" and not s.errors, (l_calls[-1:], s.errors))
        s.close()

        print("9. Vẽ lại cả khung: lưu bảng giá xong bớt cột ngày · chi phí gõ dở vẫn còn, số khác vẫn cập nhật")
        s = Site(br, html, True, data(), path="/admin", vp=(1600, 1000))
        s.page.click('#adm-grp button[data-grp="mach"]')
        s.page.wait_for_timeout(250)
        s.page.click('#adm-tabs button[data-tab="px"]')
        s.page.wait_for_timeout(700)
        cols = "() => [...document.querySelectorAll('#pxa-set .pxa-tbl th')].map(x => x.innerText.trim())"
        c0 = s.js(cols)
        s.page.fill("#pxa-days", "7, 30")
        s.page.click("#pxa-save")
        s.page.wait_for_timeout(700)
        c1 = s.js(cols)
        ck("bỏ mức 1 ngày + bấm Lưu → bảng giá vẽ lại, hết cột 1 ngày (nút Lưu đang giữ con trỏ)",
           "1 ngày" in c0 and "1 ngày" not in c1 and "7 ngày" in c1 and "30 ngày" in c1, (c0, c1))
        s.page.fill("#cbe-px-extra", "123456")
        s.js("() => document.activeElement.blur()")
        s.js("async () => { window.__PX.adm.settings.v6_units = 222; window.__PX.adm.active = 77; await window.PXSHOP.load(true); }")
        s.page.wait_for_timeout(400)
        ck("gõ dở Chi phí khác rồi rời ô → số đang gõ còn nguyên, ô khác của thẻ vẫn cập nhật (v6_units 222)",
           s.js("() => document.getElementById('cbe-px-extra').value") == "123456"
           and s.js("() => document.getElementById('pxa-v6').value") == "222"
           and s.js("() => document.querySelectorAll('#pxa-elec').length") == 1 and not s.errors, s.errors)
        s.close()

        print("8. Khổ 360 px: thẻ Proxy của admin không làm trang cuộn ngang")
        s = Site(br, html, True, data(), path="/admin", vp=(360, 740))
        s.page.click('#adm-grp button[data-grp="mach"]')
        s.page.wait_for_timeout(250)
        s.page.click('#adm-tabs button[data-tab="px"]')
        s.page.wait_for_timeout(700)
        s.page.click("#pxa-rev-det summary")
        s.page.wait_for_timeout(250)
        ov = s.js("() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })")
        ck("khổ 360 px (kể cả khi mở chi tiết 3 bảng): không làm trang cuộn ngang",
           ov["sw"] <= ov["iw"] and not s.errors, (ov, s.errors))
        s.close()

        br.close()

    print("\n%d đạt / %d hỏng" % (OK, FAIL))
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
