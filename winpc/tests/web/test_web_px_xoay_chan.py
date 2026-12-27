# -*- coding: utf-8 -*-
"""Thử phần Proxy xoay IP + rửa IP + chặn cờ bạc / lừa đảo trên web (SQL v123):
   - Khách: thẻ proxy riêng IPv6 (3 lựa chọn xoay IP) · proxy riêng IPv4 (2 lựa chọn, không có 'Mỗi kết nối') ·
     lưu px_my_rot đúng tham số · nút '🧼 Kiểm IP sạch' · proxy dùng chung (share 2) hiện ghi chú không xoay được ·
     proxy bị khoá hiện 🔒 + lý do + ẩn nút + bỏ qua khi 'Chép tất cả' · ghi chú trong hộp mua · tương thích SQL cũ.
   - Admin: khối '🚫 Chặn cờ bạc / lừa đảo' lưu đúng patch px_admin_block · bảng 'Vi phạm' (che email, trạng thái, XSS) ·
     nhãn 🔒 trong danh sách proxy · nút Khoá / Mở khoá gọi px_admin_lock · ẩn khối khi px_admin_abuse trả 404/PGRST202.
   Chrome thật (Playwright) + Supabase giả (fake_supabase.js); chỉ dùng IP / tên miền tài liệu, không gọi ra ngoài.
   python winpc/tests/web/test_web_px_xoay_chan.py [blueroblox-site/index.html]"""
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
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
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
    "note": "", "fb4": False, "grace_h": 24, "v": 65,
    "stock": {"v6": {"1": 5, "2": 8, "3": 0, "4": 0, "5": 0}, "v4": {"1": 3, "2": 6, "3": 0, "4": 0, "5": 0}},
}


def make_my():
    return {
        "sell": True, "grace_h": 24, "v": 65,
        "items": [
            {
                "id": 101, "kind": "v6", "share": 1, "host": "203.0.113.50", "port": 18899,
                "user": "pxv6priv01", "pass": "passv6priv000001", "ip": "2001:db8:5:77::a1",
                "label": "Proxy V6 Riêng", "until": iso(10 * 86400), "expired": False, "delete_at": iso(11 * 86400),
                "rot": "http://203.0.113.50:18899/rotate?key=rk101",
                "iplink": "http://203.0.113.50:18899/ip?key=rk101",
                "chk": "http://203.0.113.50:18899/check?key=rk101",
                "rot_mode": "keep", "rot_min": None, "rot_clean": True,
                "locked": False, "lock_reason": None,
                "online": True, "prices": {"1": 5000, "7": 25000, "30": 80000}, "created_at": iso(-86400),
            },
            {
                "id": 102, "kind": "v4", "share": 1, "host": "203.0.113.50", "port": 18899,
                "user": "pxv4priv02", "pass": "passv4priv000002", "ip": "203.0.113.12",
                "label": "Proxy V4 Riêng", "until": iso(8 * 86400), "expired": False, "delete_at": iso(9 * 86400),
                "rot": "http://203.0.113.50:18899/rotate?key=rk102",
                "iplink": "http://203.0.113.50:18899/ip?key=rk102",
                "chk": "http://203.0.113.50:18899/check?key=rk102",
                "rot_mode": "auto", "rot_min": 45, "rot_clean": False,
                "locked": False, "lock_reason": None,
                "online": True, "prices": {"7": 50000, "30": 150000}, "created_at": iso(-86400),
            },
            {
                "id": 103, "kind": "v4", "share": 2, "host": "203.0.113.50", "port": 18899,
                "user": "pxv4shar03", "pass": "passv4shar000003", "ip": "203.0.113.13",
                "label": "Proxy Share 2", "until": iso(6 * 86400), "expired": False, "delete_at": iso(7 * 86400),
                "rot": None, "iplink": None, "chk": None,
                "rot_mode": "keep", "rot_min": None, "rot_clean": True,
                "locked": False, "lock_reason": None,
                "online": True, "prices": {"7": 30000, "30": 90000}, "created_at": iso(-86400),
            },
            {
                "id": 104, "kind": "v6", "share": 1, "host": "203.0.113.50", "port": 18899,
                "user": "pxlocked04", "pass": "passlocked000004", "ip": "2001:db8:5:77::a4",
                "label": "Proxy Bị Khoá", "until": iso(12 * 86400), "expired": False, "delete_at": iso(13 * 86400),
                "rot": None, "iplink": None, "chk": None,
                "rot_mode": "keep", "rot_min": None, "rot_clean": True,
                "locked": True, "lock_reason": "Tự khoá: vào trang cờ bạc <img src=x onerror=window.__xss=1>bet.example nhiều lần",
                "online": True, "prices": {"30": 80000}, "created_at": iso(-86400),
            },
        ],
    }


def make_adm():
    return {
        "v": 65, "active": 4, "revenue_month": 350000, "stock": SHOP["stock"],
        "settings": {
            "sell": True, "maint": False, "maint_msg": None, "pub_port": 18899, "pub_host": None,
            "prices": PRICES, "bw_kbps": 20000, "fb4": False, "sale4": True, "v6_units": 200,
            "max_qty": 20, "max_conns": 64, "grace_h": 24, "note": "",
        },
        "hosts": [{
            "id": H1, "name": "host-test-01", "status": "ready", "online": True, "px": True,
            "v6": "2001:db8:5:77::/64", "sess": [1, 2], "pk": None, "ppp_gen": 0, "ppp_ok": 0,
            "ppp_wait": False, "ppp_err": None, "ep": "203.0.113.50", "lan": "192.168.77.10",
            "acct": False, "disc": None, "used6": 2, "used4": 2, "n": 4, "ver": "27/12b",
        }],
        "proxies": [
            {"id": 101, "user": "khach1", "email": "alice@example.test", "host": "host-test-01", "kind": "v6", "unit": "s001", "share": 1,
             "username": "pxv6priv01", "ip": "2001:db8:5:77::a1", "until": iso(10 * 86400), "status": "active", "expired": False, "price": 80000, "created_at": iso(-86400), "label": ""},
            {"id": 104, "user": "khachLock", "email": "violator@example.test", "host": "host-test-01", "kind": "v6", "unit": "s004", "share": 1,
             "username": "pxlocked04", "ip": "2001:db8:5:77::a4", "until": iso(12 * 86400), "status": "active", "expired": False, "price": 80000, "created_at": iso(-86400), "label": ""},
        ],
    }


def make_abuse():
    return {
        "block": {"on": True, "lock": 5, "d": ["bet.example"], "w": ["nhacai"], "a": ["safe.example"]},
        "items": [
            {
                "id": 104, "user": "khachLock", "email": "violator@example.test", "host": "host-test-01",
                "kind": "v6", "unit": "s004", "username": "pxlocked04", "hits": 7,
                "last": "bet.example", "at": iso(-300), "locked": True, "locked_at": iso(-240),
                "reason": "Tự khoá: vào trang cờ bạc <img src=x onerror=window.__xss2=1>bet.example nhiều lần", "status": "active",
            },
            {
                "id": 101, "user": "khachWatch", "email": "watch@example.test", "host": "host-test-01",
                "kind": "v4", "unit": "2", "username": "pxwatch101", "hits": 2,
                "last": "scam.example", "at": iso(-600), "locked": False, "locked_at": None,
                "reason": "", "status": "active",
            },
        ],
    }


HOOK = """(() => { const V = window.__PX; const c = v => JSON.parse(JSON.stringify(v));
  const raise = (m, code) => ({ data: null, error: { code: code || 'P0001', message: m } });
  window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
    vm_shop_info: () => ({ sell: false, plans: [], images: [] }),
    px_shop_info: () => c(V.shop),
    px_my: () => c(V.my),
    px_my_rot: a => {
      if (V.rotErr) return raise(V.rotErr, V.rotErrCode);
      const it = (V.my.items || []).find(x => x.id === a.p_id);
      if (it) { it.rot_mode = a.p_mode; it.rot_min = a.p_mode === 'auto' ? a.p_min : null; it.rot_clean = a.p_clean; }
      return { ok: true, rot_mode: a.p_mode, rot_min: a.p_mode === 'auto' ? a.p_min : null, rot_clean: a.p_clean };
    },
    px_admin_state: () => c(V.adm),
    px_admin_abuse: () => V.abuseErr ? raise(V.abuseErr, 'PGRST202') : c(V.abuse),
    px_admin_block: a => {
      if (V.blockErr) return raise(V.blockErr);
      V.abuse.block = Object.assign({}, V.abuse.block, a.p_patch);
      return c(V.abuse.block);
    },
    px_admin_lock: a => {
      const it = (V.abuse.items || []).find(x => x.id === a.p_id);
      if (it) { it.locked = !!a.p_lock; if (!a.p_lock) { it.reason = ''; it.hits = 0; } else { it.reason = a.p_reason || 'Admin khoá'; } }
      return { ok: true, id: a.p_id, locked: !!a.p_lock };
    }
  }); })();"""


class Site:
    def __init__(self, browser, html, admin, px, path="/", vp=(1360, 900), lang="vi"):
        self.errors = []
        self.ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        init = {"admin": admin, "db": {"product_list": [], "products": [], "cloud_phones": [], "pc_machines": []}}
        self.ctx.add_init_script(
            "window.__FAKE_INIT = %s; window.__PX = %s; %s try { localStorage.setItem('br_lang', %s); localStorage.setItem('br_lite', '1'); } catch (e) {}"
            % (json.dumps(init), json.dumps(px), HOOK, json.dumps(lang))
        )
        self.ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=ORIGIN)
        self.page = self.ctx.new_page()
        self.html = html
        self.fake = open(FAKE, encoding="utf-8").read()
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append("pageerror: " + str(e).splitlines()[0][:300]))
        self.page.on("console", lambda m: self.errors.append("console: " + m.text[:300]) if m.type == "error" and "Failed to load resource" not in m.text else None)
        self.page.on("dialog", lambda d: (self.errors.append("DIALOG: " + d.message), d.dismiss()))
        self.page.goto(ORIGIN + path, wait_until="load")
        self.page.wait_for_timeout(2000)
        self.js("() => { navigator.clipboard.writeText = v => { window.__cp = v; return Promise.resolve(); }; }")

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
    def clip(self): return self.js("() => window.__cp")
    def close(self): self.ctx.close()


def data(**kw):
    d = {"shop": json.loads(json.dumps(SHOP)), "my": make_my(), "adm": make_adm(), "abuse": make_abuse()}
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

        print("1. Khách: thẻ proxy riêng v6 / v4 · hộp thoại xoay IP · lưu px_my_rot · Kiểm IP sạch")
        s = Site(br, html, False, data())
        c101 = s.txt('[data-px="101"]') or ""
        ck("thẻ proxy riêng v6 (#101) hiện dòng 'Xoay IP', nút 'Đổi cách xoay', nút 'Chép link đổi IP' và nút 'Kiểm IP sạch'",
           "Xoay IP" in c101 and "Giữ IP" in c101 and "Rửa IP" in c101 and "Đổi cách xoay" in c101
           and "Chép link đổi IP" in c101 and "Kiểm IP sạch" in c101, c101)

        # Kiểm tra nút 🧼 Kiểm IP sạch (data-pxchk2)
        s.page.click('[data-pxchk2="101"]')
        s.page.wait_for_timeout(150)
        ck("bấm '🧼 Kiểm IP sạch' → chép đúng link x.chk",
           s.clip() == "http://203.0.113.50:18899/check?key=rk101", s.clip())

        # Mở hộp thoại xoay IP trên v6 → có đủ 3 lựa chọn (keep, auto, conn)
        s.page.click('[data-pxrotcfg="101"]')
        s.page.wait_for_timeout(250)
        v6_radios = s.js("() => [...document.querySelectorAll('#pxdlg input[name=\"pxrt-m\"]')].map(i => i.value)")
        v6_dlg = s.txt("#pxdlg .dlg") or ""
        ck("hộp thoại xoay IP cho v6 có đủ 3 lựa chọn (keep / auto / conn) + ghi chú IPv6 + ô Rửa IP",
           v6_radios == ["keep", "auto", "conn"]
           and "Giữ IP" in v6_dlg and "Tự đổi IP mỗi" in v6_dlg
           and "Mỗi kết nối 1 IP mới" in v6_dlg and "tool chạy nhiều luồng" in v6_dlg
           and "Rửa IP" in v6_dlg, (v6_radios, v6_dlg))
        lay = s.js("() => [...document.querySelectorAll('#pxdlg .pxrt-opt, #pxdlg .pxrt-cl')].map(l => { const i = l.querySelector(':scope > input').getBoundingClientRect(); const t = l.querySelector(':scope > span').getBoundingClientRect(); return { w: Math.round(i.width), left: i.right <= t.left + 1, row: i.top < t.bottom && i.bottom > t.top }; })")
        ck("hộp thoại xoay IP: nút chọn / ô tích nằm CẠNH chữ (không bị .dlg label kéo thành dòng riêng, không giãn hết ngang)",
           len(lay) == 4 and all(x["w"] <= 30 and x["left"] and x["row"] for x in lay), lay)

        # Chọn auto + 15 phút + tắt Rửa IP → Lưu → gọi px_my_rot đúng tham số
        s.page.fill("#pxrt-min", "15")
        s.page.uncheck("#pxrt-clean")
        s.page.click("#pxrt-go")
        s.page.wait_for_timeout(450)
        cl = s.calls("px_my_rot")
        ck("Lưu xoay IP (auto, 15 phút, clean=false) → gửi đúng tham số px_my_rot và cập nhật thẻ",
           cl == [{"p_id": 101, "p_mode": "auto", "p_min": 15, "p_clean": False}]
           and not s.vis("#pxdlg .dlg")
           and "Tự đổi mỗi 15 phút" in (s.txt('[data-px="101"]') or ""), (cl, s.txt('[data-px="101"]')))

        # Lưu lại với mode=conn, clean=true → p_min phải là None
        s.page.click('[data-pxrotcfg="101"]')
        s.page.wait_for_timeout(200)
        s.page.click('#pxdlg input[name="pxrt-m"][value="conn"]')
        s.page.check("#pxrt-clean")
        s.page.click("#pxrt-go")
        s.page.wait_for_timeout(450)
        cl = s.calls("px_my_rot")
        ck("Lưu xoay IP (conn, clean=true) → gửi p_min=null, p_clean=true và cập nhật nhãn 'Mỗi kết nối 1 IP mới'",
           cl[-1] == {"p_id": 101, "p_mode": "conn", "p_min": None, "p_clean": True}
           and "Mỗi kết nối 1 IP mới" in (s.txt('[data-px="101"]') or ""), (cl[-1:], s.txt('[data-px="101"]')))

        # Mở hộp thoại xoay IP trên v4 (#102) → KHÔNG có 'Mỗi kết nối'
        s.page.click('[data-pxrotcfg="102"]')
        s.page.wait_for_timeout(250)
        v4_radios = s.js("() => [...document.querySelectorAll('#pxdlg input[name=\"pxrt-m\"]')].map(i => i.value)")
        v4_dlg = s.txt("#pxdlg .dlg") or ""
        ck("hộp thoại xoay IP cho v4 chỉ có 2 lựa chọn (keep / auto), KHÔNG có 'Mỗi kết nối'",
           v4_radios == ["keep", "auto"] and "Mỗi kết nối" not in v4_dlg, (v4_radios, v4_dlg))

        # Nhập số phút ngoài khoảng 5..1440 → báo lỗi BAD_MIN dễ hiểu
        s.page.fill("#pxrt-min", "2")
        s.page.click("#pxrt-go")
        s.page.wait_for_timeout(200)
        ck("nhập phút = 2 (ngoài 5–1440) → hiện thông báo lỗi dễ hiểu, không đóng hộp",
           "5 đến 1440" in (s.txt("#pxd-err") or "") and s.vis("#pxdlg .dlg"), s.txt("#pxd-err"))
        s.page.click("#pxdlg [data-pxx]")
        s.page.wait_for_timeout(150)

        print("2. Khách: proxy dùng chung (share 2) · proxy bị khoá · Chép tất cả · hộp mua")
        c103 = s.txt('[data-px="103"]') or ""
        ck("proxy share 2 (#103) hiện ghi chú không xoay được và KHÔNG có nút đổi cách xoay",
           "Proxy dùng chung không đổi IP được" in c103
           and not s.js("() => !!document.querySelector('[data-px=\"103\"] [data-pxrotcfg]')")
           and not s.js("() => !!document.querySelector('[data-px=\"103\"] [data-pxrot]')"), c103)

        c104 = s.txt('[data-px="104"]') or ""
        c104_btns = s.js("""() => {
          const el = document.querySelector('[data-px="104"]');
          return {
            cp: !!el.querySelector('[data-pxcp]'),
            chk: !!el.querySelector('[data-pxchk]'),
            renew: !!el.querySelector('[data-pxrenew]'),
            rot: !!el.querySelector('[data-pxrot]'),
            chk2: !!el.querySelector('[data-pxchk2]'),
            rotcfg: !!el.querySelector('[data-pxrotcfg]'),
            xss: !!window.__xss,
          };
        }""")
        ck("proxy bị khoá (#104) hiện pill '🔒 Đã khoá — vi phạm', lý do khoá (thoát XSS), lời nhắc hỗ trợ và ẩn hết các nút thao tác",
           "🔒 Đã khoá — vi phạm" in c104
           and "Tự khoá: vào trang cờ bạc" in c104
           and "<img src=x onerror" in c104
           and "Proxy bị khoá do truy cập trang cờ bạc / lừa đảo" in c104
           and not any(c104_btns.values()), (c104, c104_btns))

        # Chép tất cả phải bỏ qua proxy bị khoá (#104)
        s.page.click("#px-mine-all")
        s.page.wait_for_timeout(150)
        all_cp = s.clip() or ""
        ck("'Chép tất cả' chép 3 proxy bình thường và BỎ QUA proxy bị khoá (#104)",
           "pxv6priv01" in all_cp and "pxv4priv02" in all_cp and "pxv4shar03" in all_cp and "pxlocked04" not in all_cp, all_cp)

        # Hộp mua có ghi chú cấm cờ bạc / lừa đảo + xoay IP / rửa IP
        s.page.click("#grid .m3-row.px button[data-pxbuy]")
        s.page.wait_for_timeout(300)
        buy_txt = s.txt("#pxdlg .dlg") or ""
        ck("hộp mua có dòng ghi chú cấm cờ bạc, lừa đảo và giới thiệu xoay IP + rửa IP",
           "Cấm dùng cho cờ bạc, lừa đảo" in buy_txt and "xoay IP" in buy_txt and "rửa IP" in buy_txt, buy_txt)
        s.page.click("#pxdlg [data-pxx]")
        ck("không lỗi trang (khách)", not s.errors, s.errors)
        s.close()

        print("3. Khách: tương thích ngược SQL cũ (px_my thiếu trường mới · px_my_rot trả 404/PGRST202)")
        old_my = {
            "sell": True, "grace_h": 24, "v": 63,
            "items": [{
                "id": 201, "kind": "v6", "share": 1, "host": "203.0.113.50", "port": 18899,
                "user": "pxold00001", "pass": "passold000000001", "ip": "2001:db8::1", "label": "",
                "until": iso(5 * 86400), "expired": False, "delete_at": iso(6 * 86400),
                "rot": "http://203.0.113.50:18899/rotate?key=rk201", "iplink": None,
                "online": True, "prices": {"30": 80000}, "created_at": iso(-86400),
            }],
        }
        s = Site(br, html, False, data(my=old_my))
        ck("SQL cũ (px_my v63 không có rot_mode) → ẩn phần Xoay IP / Kiểm IP sạch, giữ nút đổi IP, không lỗi",
           not s.js("() => !!document.querySelector('[data-pxrotcfg]')")
           and not s.js("() => !!document.querySelector('[data-pxchk2]')")
           and s.js("() => !!document.querySelector('[data-pxrot=\"201\"]')")
           and not s.errors, s.errors)
        s.close()

        s = Site(br, html, False, data(rotErr="Could not find the function public.px_my_rot in the schema cache", rotErrCode="PGRST202"))
        s.page.click('[data-pxrotcfg="101"]')
        s.page.wait_for_timeout(200)
        s.page.click("#pxrt-go")
        s.page.wait_for_timeout(400)
        ck("px_my_rot trả PGRST202 → đóng hộp, ẩn phần xoay IP, không báo lỗi JS",
           not s.vis("#pxdlg .dlg") and not s.js("() => !!document.querySelector('[data-pxrotcfg]')") and not s.errors, s.errors)
        s.close()

        print("4. Admin: khối '🚫 Chặn cờ bạc / lừa đảo' · bảng 'Vi phạm' · Khoá / Mở khoá · nhãn 🔒")
        s = Site(br, html, True, data(), path="/admin", vp=(1600, 1000))
        s.page.click('#adm-grp button[data-grp="mach"]')
        s.page.wait_for_timeout(250)
        s.page.click('#adm-tabs button[data-tab="px"]')
        s.page.wait_for_timeout(700)

        blk_txt = s.txt("#pxa-blk") or ""
        ck("khối '🚫 Chặn cờ bạc / lừa đảo' hiện đủ công tắc, ô ngưỡng khoá, 3 ô văn bản và ghi chú ~300 nghìn tên miền",
           s.vis("#pxa-blk") and "Chặn cờ bạc / lừa đảo" in blk_txt and "300 nghìn tên miền" in blk_txt
           and s.js("() => document.getElementById('pxb-on').checked === true")
           and s.js("() => document.getElementById('pxb-lock').value === '5'")
           and s.js("() => document.getElementById('pxb-d').value === 'bet.example'"), blk_txt)

        # Sửa và lưu khối chặn → gọi px_admin_block với đúng patch
        s.page.uncheck("#pxb-on")
        s.page.fill("#pxb-lock", "8")
        s.page.fill("#pxb-d", "Bad1.Example\n\n  bad2.example ")
        s.page.fill("#pxb-w", "TaiXiu\ncado")
        s.page.fill("#pxb-a", "Good.Example")
        s.page.click("#pxb-save")
        s.page.wait_for_timeout(600)
        b_calls = s.calls("px_admin_block")
        ck("Lưu khối chặn → gửi đúng p_patch tới px_admin_block",
           b_calls and b_calls[-1] == {
               "p_patch": {
                   "on": False, "lock": 8,
                   "d": ["bad1.example", "bad2.example"],
                   "w": ["taixiu", "cado"],
                   "a": ["good.example"],
               }
           }, b_calls)

        # Bảng Vi phạm
        ab_txt = s.txt("#pxa-abuse") or ""
        ck("bảng Vi phạm hiện đủ: che email, 'proxy #id · kind · ô', số lần, tên miền gần nhất, trạng thái Đã khoá + lý do (thoát XSS) / Đang theo dõi",
           s.vis("#pxa-abuse")
           and "vi***@example.test" in ab_txt and "violator@example.test" not in ab_txt
           and "wa***@example.test" in ab_txt and "watch@example.test" not in ab_txt
           and "proxy #104 · IPv6 · s004" in ab_txt
           and "proxy #101 · IPv4 · 2" in ab_txt
           and "bet.example" in ab_txt and "scam.example" in ab_txt
           and "🔒 Đã khoá" in ab_txt and "⚠️ Đang theo dõi" in ab_txt
           and "<img src=x onerror" in ab_txt and not s.js("() => !!window.__xss2"), ab_txt)

        # Danh sách proxy admin: proxy bị khoá #104 có nhãn 🔒, proxy #101 không có
        lst_check = s.js("""() => {
          const rows = [...document.querySelectorAll('#pxa-list tbody tr')];
          const byId = {};
          for (const r of rows) { const td = r.querySelector('td'); if (td) byId[parseInt(td.innerText, 10)] = td.innerText; }
          return byId;
        }""")
        ck("danh sách proxy admin: proxy bị khoá #104 có thêm nhãn 🔒, proxy #101 không có",
           "🔒" in (lst_check.get("104") or "") and "🔒" not in (lst_check.get("101") or ""), lst_check)

        # Bấm nút Mở khoá cho #104 → gọi px_admin_lock(p_id=104, p_lock=False)
        s.page.click('#pxa-abuse [data-pxlock="0"][data-pxid="104"]')
        s.page.wait_for_timeout(600)
        l_calls = s.calls("px_admin_lock")
        ck("nút Mở khoá gọi px_admin_lock với p_id=104, p_lock=false và tải lại bảng",
           l_calls and l_calls[-1] == {"p_id": 104, "p_lock": False}
           and "🔓 Mở khoá" not in (s.txt("#pxa-abuse") or ""), (l_calls, s.txt("#pxa-abuse")))

        # Bấm nút Khoá cho #101 → gọi px_admin_lock(p_id=101, p_lock=True)
        s.page.click('#pxa-abuse [data-pxlock="1"][data-pxid="101"]')
        s.page.wait_for_timeout(600)
        l_calls = s.calls("px_admin_lock")
        ck("nút Khoá gọi px_admin_lock với p_id=101, p_lock=true",
           l_calls and l_calls[-1] == {"p_id": 101, "p_lock": True}, l_calls)
        ck("không lỗi trang (admin)", not s.errors, s.errors)
        s.close()

        print("5. Admin: px_admin_abuse trả 404 / PGRST202 → ẩn khối chặn & bảng vi phạm, không báo lỗi")
        s = Site(br, html, True, data(abuseErr="Could not find the function public.px_admin_abuse in the schema cache"), path="/admin", vp=(1600, 1000))
        s.page.click('#adm-grp button[data-grp="mach"]')
        s.page.wait_for_timeout(250)
        s.page.click('#adm-tabs button[data-tab="px"]')
        s.page.wait_for_timeout(700)
        ck("px_admin_abuse 404/PGRST202 → ẩn #pxa-blk và #pxa-abuse, không báo lỗi",
           not s.vis("#pxa-blk") and not s.vis("#pxa-abuse") and s.vis("#pxa-set") and not s.errors, s.errors)
        s.close()

        br.close()

    print("\nKẾT QUẢ: %d đạt, %d lỗi" % (OK, FAIL))
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
