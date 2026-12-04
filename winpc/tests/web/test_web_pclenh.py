# -*- coding: utf-8 -*-
"""Thử sửa lỗi lệnh chờ khi máy PC offline (admin + khách) bằng Chrome thật (Playwright) + Supabase giả.
   py -3.12 test_web_pclenh.py ../../../blueroblox-site/index.html <thư mục ảnh>
   Mọi yêu cầu mạng trả lời tại chỗ — không gọi ra ngoài."""
import datetime, json, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
NEW_HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
SHOTS = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(NEW_HTML)), "shots-pclenh")
os.makedirs(SHOTS, exist_ok=True)
ORIGIN = "https://cloudblue.test"
OK = FAIL = 0
PROD = "48fa9b2d-cfc6-4394-851e-26715651fa8e"
PC1, PC2, PC3, PC4, PC5, PC6 = ["00000000-0000-4000-8000-00000000010%d" % i for i in range(1, 7)]


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:600])


def iso(sec_from_now):
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=sec_from_now)).isoformat()


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


PRODUCTS = [{"id": PROD, "cat": "vps", "name": "VPS GPU BLUE", "price": 360000,
             "plans": [{"days": 7, "price": 360000}, {"days": 15, "price": 750000}],
             "features": ["2686V4", "RAM 128GB"], "hot": True, "sort": 1, "manual": True, "stock": 10, "manual_stock": 10}]
INFO_ON = {"on": True, "product": PROD, "ready": True, "reinstall_max": 2,
           "os": [{"id": "22h2", "name": "Windows 10 Pro 22H2", "fast": True},
                  {"id": "1511", "name": "Windows 10 Pro 1511", "fast": False}]}

HOOK = """window.__FAKE_HOOK = {
  pc_shop_info: () => window.__SHOP.info,
  pc_my_vps: () => window.__SHOP.mine,
  pc_my_reinstall: a => ({ ok: true, left: 1, os: a.p_os }),
  pc_admin_rentals: () => ({ product: null, os: [], free: [], rentals: [] })
};"""


class Site:
    def __init__(self, browser, html, admin, db, shop, path="/"):
        self.errors, self.dialogs, self.accept = [], [], True
        self.ctx = browser.new_context(viewport={"width": 1360, "height": 900}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        init = {"admin": admin, "db": dict({"product_list": PRODUCTS, "products": PRODUCTS}, **db)}
        self.ctx.add_init_script(
            "window.__FAKE_INIT = %s; window.__SHOP = %s; %s try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); } catch (e) {}"
            % (json.dumps(init), json.dumps(shop), HOOK)
        )
        self.page = self.ctx.new_page()
        self.html = html
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append("pageerror: " + str(e).splitlines()[0][:300]))
        self.page.on("console", lambda m: self.errors.append("console: " + m.text[:300]) if m.type == "error" else None)
        self.page.on("dialog", lambda d: (self.dialogs.append(d.message), d.accept() if self.accept else d.dismiss()))
        self.page.goto(ORIGIN + path, wait_until="load")
        self.page.wait_for_timeout(2400)

    def route(self, route):
        u = route.request.url
        if u in (ORIGIN + "/admin", ORIGIN + "/"):
            return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        if "supabase-js" in u:
            return route.fulfill(status=200, content_type="application/javascript", body=read(os.path.join(HERE, "fake_supabase.js")))
        return route.fulfill(status=204, body="")

    def js(self, expr, arg=None):
        return self.page.evaluate(expr, arg)

    def calls(self, name):
        return self.js("n => window.__FAKE.calls.filter(c => c.kind === 'rpc' && c.name === n).map(c => c.args)", name)

    def close(self):
        self.ctx.close()


def main():
    html = read(NEW_HTML)
    sent_ts = iso(-90)
    old_created = iso(-7200)
    adm_pcs = [
        {"id": PC1, "name": "May-100", "code": "100", "note": "", "approved": True, "status": "rented", "os": "22h2", "os_ver": "19045",
         "info": {"rec": {"ok": True, "images": ["22h2", "1511"]}, "ram_gb": 64}, "lan_ip": "10.0.0.100", "pub_ip": "",
         "first_seen": iso(-86400), "last_seen": iso(-3600), "enrolled_at": iso(-86400), "reenroll_until": None, "created_at": iso(-86400)},
        {"id": PC2, "name": "May-101", "code": "101", "note": "", "approved": True, "status": "ready", "os": "22h2", "os_ver": "19045",
         "info": {"rec": {"ok": True, "images": ["22h2"]}, "ram_gb": 64}, "lan_ip": "10.0.0.101", "pub_ip": "",
         "first_seen": iso(-86400), "last_seen": None, "enrolled_at": iso(-86400), "reenroll_until": None, "created_at": iso(-86400)},
        {"id": PC3, "name": "May-102", "code": "102", "note": "", "approved": True, "status": "ready", "os": "22h2", "os_ver": "19045",
         "info": {"rec": {"ok": True, "images": ["22h2"]}, "ram_gb": 64}, "lan_ip": "10.0.0.102", "pub_ip": "",
         "first_seen": iso(-86400), "last_seen": iso(-10), "enrolled_at": iso(-86400), "reenroll_until": None, "created_at": iso(-86400)},
        {"id": PC4, "name": "May-103", "code": "103", "note": "", "approved": True, "status": "rented", "os": "22h2", "os_ver": "19045",
         "info": {"rec": {"ok": True, "images": ["22h2", "1511"]}, "ram_gb": 64}, "lan_ip": "10.0.0.103", "pub_ip": "",
         "first_seen": iso(-86400), "last_seen": iso(-10), "enrolled_at": iso(-86400), "reenroll_until": None, "created_at": iso(-86400)},
        {"id": PC5, "name": "May-104", "code": "104", "note": "", "approved": True, "status": "ready", "os": "22h2", "os_ver": "19045",
         "info": {"rec": {"ok": True, "images": ["22h2"]}, "ram_gb": 64}, "lan_ip": "10.0.0.104", "pub_ip": "",
         "first_seen": iso(-86400), "last_seen": iso(-1800), "enrolled_at": iso(-86400), "reenroll_until": None, "created_at": iso(-86400)},
    ]
    adm_orders = [
        {"id": 501, "pc_id": PC1, "cmd": "reinstall", "args": {"os": "22h2", "wipe": "system"}, "state": "queued", "result": None,
         "created_at": iso(-5400), "sent_at": None, "done_at": None},
        {"id": 502, "pc_id": PC2, "cmd": "reinstall", "args": {"os": "22h2", "wipe": "all"}, "state": "queued", "result": None,
         "created_at": iso(-600), "sent_at": None, "done_at": None},
        {"id": 503, "pc_id": PC3, "cmd": "reboot", "args": {}, "state": "queued", "result": None,
         "created_at": iso(-120), "sent_at": None, "done_at": None},
        {"id": 504, "pc_id": PC4, "cmd": "reinstall", "args": {"os": "1511", "wipe": "system"}, "state": "sent", "result": None,
         "created_at": old_created, "sent_at": sent_ts, "done_at": None},
    ]

    mine_data = {
        "product": PROD, "reinstall_max": 2, "os": INFO_ON["os"],
        "items": [
            {"rental": 81, "state": "active", "os": "22h2", "os_name": "Windows 10 Pro 22H2", "days": 7, "until": iso(5 * 86400), "left": 1, "used": 1,
             "pc": {"id": PC1, "name": "May-100", "code": "100", "os": "22h2", "online": False, "link": False, "remote": True, "off": False,
                    "job": {"state": "queued", "os": "22h2", "at": iso(-7200), "sent": None}, "last_job": None, "ram_gb": 64, "gpus": ["GTX 1080"]}},
            {"rental": 82, "state": "active", "os": "22h2", "os_name": "Windows 10 Pro 22H2", "days": 7, "until": iso(5 * 86400), "left": 1, "used": 1,
             "pc": {"id": PC2, "name": "May-101", "code": "101", "os": "22h2", "online": True, "link": True, "remote": True, "off": False,
                    "job": {"state": "queued", "os": "22h2", "at": iso(-30), "sent": None}, "last_job": None, "ram_gb": 64, "gpus": ["GTX 1080"]}},
            {"rental": 83, "state": "active", "os": "1511", "os_name": "Windows 10 Pro 1511", "days": 7, "until": iso(5 * 86400), "left": 1, "used": 1,
             "pc": {"id": PC3, "name": "May-102", "code": "102", "os": "22h2", "online": True, "link": False, "remote": True, "off": False,
                    "job": {"state": "sent", "os": "1511", "at": old_created, "sent": sent_ts}, "last_job": None, "ram_gb": 64, "gpus": ["GTX 1080"]}},
            {"rental": 84, "state": "active", "os": "1511", "os_name": "Windows 10 Pro 1511", "days": 7, "until": iso(5 * 86400), "left": 1, "used": 1,
             "pc": {"id": PC4, "name": "May-103", "code": "103", "os": "22h2", "online": True, "link": False, "remote": True, "off": False,
                    "job": {"state": "sent", "os": "1511", "at": iso(-120)}, "last_job": None, "ram_gb": 64, "gpus": ["GTX 1080"]}},
            {"rental": 85, "state": "active", "os": "22h2", "os_name": "Windows 10 Pro 22H2", "days": 7, "until": iso(5 * 86400), "left": 2, "used": 0,
             "pc": {"id": PC5, "name": "May-104", "code": "104", "os": "22h2", "online": False, "link": False, "remote": True, "off": False,
                    "job": None, "last_job": None, "ram_gb": 64, "gpus": ["GTX 1080"]}},
            {"rental": 86, "state": "active", "os": "22h2", "os_name": "Windows 10 Pro 22H2", "days": 7, "until": iso(5 * 86400), "left": 2, "used": 0,
             "pc": {"id": PC6, "name": "May-105", "code": "105", "os": "22h2", "link": True, "remote": True, "off": False,
                    "job": None, "last_job": None, "ram_gb": 64, "gpus": ["GTX 1080"]}},
        ],
    }

    with sync_playwright() as pw:
        br = pw.chromium.launch()

        print("1. Admin: bảng Máy PC (lệnh queued offline/online, sent, chặn Tắt máy / Khởi động lại khi offline)")
        s = Site(br, html, True, {"pc_machines": adm_pcs, "pc_orders": adm_orders}, {"info": INFO_ON, "mine": mine_data}, path="/admin")
        s.page.wait_for_function("() => !document.getElementById('drawer').hidden", timeout=15000)
        s.js("() => { document.querySelector('#adm-tabs button[data-tab=pc]').click(); }")
        s.page.wait_for_function("() => document.querySelectorAll('#pctbl tr[data-pc]').length === 5", timeout=10000)
        s.page.wait_for_timeout(1200)

        def row_info(pid):
            return s.js("""pid => {
                const tr = document.querySelector('#pctbl tr[data-pc="' + pid + '"]');
                if (!tr) return null;
                const td = tr.children[5];
                const prog = td.querySelector('.pcs-prog');
                return {
                    txt: td.innerText.replace(/\\s+/g, ' ').trim(),
                    hasProg: !!prog,
                    t0: prog ? prog.dataset.t0 : '',
                    ppt: prog ? (prog.querySelector('.pp-t') || {}).textContent || '' : '',
                    cancel: !!td.querySelector('[data-pca="cancel"]')
                };
            }""", pid)

        r1 = row_info(PC1)
        ck("admin · máy offline có reinstall queued: hiện 'máy đang offline' + 'CHƯA tới máy' + 'đã chờ', KHÔNG có .pcs-prog, còn nút Huỷ lệnh",
           r1 and "máy đang offline" in r1["txt"] and "CHƯA tới máy" in r1["txt"] and "đã chờ" in r1["txt"] and not r1["hasProg"] and r1["cancel"], r1)

        r2 = row_info(PC2)
        ck("admin · máy offline không có last_seen + queued: bỏ phần ngoặc trống, không có .pcs-prog",
           r2 and "⏸ máy đang offline — lệnh CHƯA tới máy" in r2["txt"] and "()" not in r2["txt"] and not r2["hasProg"] and r2["cancel"], r2)

        r3 = row_info(PC3)
        ck("admin · máy online + queued: hiện 'đang gửi tới máy…' + 'đã chờ', KHÔNG có .pcs-prog, còn nút Huỷ lệnh",
           r3 and "đang gửi tới máy…" in r3["txt"] and "đã chờ" in r3["txt"] and not r3["hasProg"] and r3["cancel"], r3)

        r4 = row_info(PC4)
        ck("admin · máy online + sent: có .pcs-prog, data-t0 lấy từ sent_at (không phải created_at)",
           r4 and r4["hasProg"] and r4["t0"] == sent_ts and "máy đang làm" in r4["txt"] and "1:" in r4["ppt"], r4)

        ck("admin · bộ đếm 'đang cài lại' (nBusy) vẫn đếm cả 3 máy có lệnh reinstall mở",
           s.js("() => document.getElementById('pk-busy').textContent") == "3",
           s.js("() => document.getElementById('pk-busy').textContent"))

        s.page.screenshot(path=os.path.join(SHOTS, "pclenh-1-admin.png"))

        n_ord0 = len(s.calls("pc_admin_order"))
        n_dlg0 = len(s.dialogs)
        s.page.click(f'#pctbl tr[data-pc="{PC5}"] [data-pca="shutdown"]')
        s.page.wait_for_timeout(400)
        d_shut = s.dialogs[n_dlg0:]
        ck("admin · bấm 'Tắt máy' ở máy offline → alert đúng chữ (không còn 'sẽ chạy khi máy online lại'), KHÔNG gọi RPC pc_admin_order",
           len(s.calls("pc_admin_order")) == n_ord0 and len(d_shut) == 1
           and "May-104" in d_shut[0] and "đang offline" in d_shut[0] and "không tới được máy" in d_shut[0]
           and "Bật nguồn máy tại chỗ" in d_shut[0] and "sẽ chạy khi máy online lại" not in d_shut[0],
           (s.calls("pc_admin_order"), d_shut))

        n_dlg1 = len(s.dialogs)
        s.page.click(f'#pctbl tr[data-pc="{PC5}"] [data-pca="reboot"]')
        s.page.wait_for_timeout(400)
        d_reb = s.dialogs[n_dlg1:]
        ck("admin · bấm 'Khởi động lại' ở máy offline → alert đúng chữ, KHÔNG gọi RPC pc_admin_order",
           len(s.calls("pc_admin_order")) == n_ord0 and len(d_reb) == 1 and "đang offline" in d_reb[0],
           (s.calls("pc_admin_order"), d_reb))

        # Thử lỗi OFFLINE trả về từ máy chủ (SQL v83) qua ERRS.OFFLINE
        s.js("() => { window.__FAKE.failRpc.pc_admin_order = 'OFFLINE'; }")
        s.page.click(f'#pctbl tr[data-pc="{PC3}"] [data-pca="shutdown"]')
        s.page.wait_for_timeout(500)
        toast_txt = s.js("() => [...document.querySelectorAll('.toast, #toast')].map(e => e.innerText).join(' ')")
        ck("admin · khi RPC trả lỗi OFFLINE → dịch sang câu tiếng Việt từ ERRS.OFFLINE (không hiện mã 'OFFLINE')",
           "Máy đang offline — lệnh không tới được máy" in toast_txt, toast_txt)

        ck("admin · không lỗi JS / console", not s.errors, s.errors)
        s.close()

        print("2. Khách: VPS GPU của bạn (queued offline/online, sent có/không có job.sent, mở hộp Cài lại khi offline)")
        s = Site(br, html, False, {}, {"info": INFO_ON, "mine": mine_data}, path="/")
        s.page.wait_for_function("() => document.querySelectorAll('#pcs-mine-list .pcs-card').length === 6", timeout=10000)
        s.page.wait_for_timeout(1200)

        cards = s.js("""() => [...document.querySelectorAll('#pcs-mine-list .pcs-card')].map(c => {
            const p = c.querySelector('.pcs-prog');
            const rep = c.querySelector('[data-pcsrep]');
            return {
                t: c.innerText.replace(/\\s+/g, ' ').trim(),
                hasProg: !!p,
                t0: p ? p.dataset.t0 : '',
                ppt: p ? (p.querySelector('.pp-t') || {}).textContent || '' : '',
                rep: rep ? rep.dataset.pcsrep : ''
            };
        })""")

        ck("khách · job queued + offline: hiện 'Máy đang tắt' + 'CHƯA nhận được lệnh cài lại', KHÔNG có .pcs-prog, có nút Báo admin ngay",
           "Máy đang tắt" in cards[0]["t"] and "CHƯA nhận được lệnh cài lại" in cards[0]["t"]
           and not cards[0]["hasProg"] and "%" not in cards[0]["t"] and cards[0]["rep"] == "81", cards[0])

        s.page.screenshot(path=os.path.join(SHOTS, "pclenh-2-cust-cards.png"))

        s.page.click('#pcs-mine-list [data-pcsrep="81"]')
        s.page.wait_for_timeout(300)
        rep_msg = s.js("() => (document.getElementById('pcs-repmsg') || {}).textContent || ''")
        ck("khách · bấm Báo admin ở máy queued + offline → nội dung ghi 'Máy đang tắt — lệnh cài lại chưa tới máy (đã chờ …)'",
           "Máy đang tắt — lệnh cài lại chưa tới máy (đã chờ " in rep_msg and "May-100" in rep_msg and "Lượt thuê: #81" in rep_msg, rep_msg)
        s.page.screenshot(path=os.path.join(SHOTS, "pclenh-3-cust-report.png"))
        s.page.click('#pcsdlg [data-pcsx]')
        s.page.wait_for_timeout(150)

        ck("khách · job queued + online: hiện 'Đang gửi lệnh tới máy…', KHÔNG có .pcs-prog và không có %",
           "Đang gửi lệnh tới máy…" in cards[1]["t"] and not cards[1]["hasProg"] and "%" not in cards[1]["t"], cards[1])

        ck("khách · job sent + online (SQL v83 có job.sent): có .pcs-prog, data-t0 lấy từ job.sent",
           cards[2]["hasProg"] and cards[2]["t0"] == sent_ts and "1:" in cards[2]["ppt"] and "%" in cards[2]["ppt"], cards[2])

        ck("khách · job sent + online (dữ liệu cũ KHÔNG có job.sent): vẫn chạy bình thường, có .pcs-prog với data-t0 = job.at",
           cards[3]["hasProg"] and bool(cards[3]["t0"]) and "%" in cards[3]["ppt"], cards[3])

        # Mở hộp Cài lại khi máy offline
        n_re0 = len(s.calls("pc_my_reinstall"))
        s.page.click(f'#pcs-mine-list [data-pcsre="{PC5}"]')
        s.page.wait_for_timeout(300)
        re_off = s.js("""() => ({
            open: !document.getElementById('pcsdlg').hidden,
            err: (document.getElementById('pcs-re-err') || {}).textContent || '',
            goDis: !!(document.querySelector('#pcsdlg [data-pcsgo2]') || {}).disabled,
            closeDis: !!(document.querySelector('#pcsdlg [data-pcsx]') || {}).disabled
        })""")
        ck("khách · mở hộp Cài lại lúc máy offline → hiện ngay ERR.OFFLINE, nút xác nhận bị tắt, vẫn cho đóng, KHÔNG gọi RPC",
           re_off["open"] and "Máy đang tắt" in re_off["err"] and re_off["goDis"] and not re_off["closeDis"]
           and len(s.calls("pc_my_reinstall")) == n_re0, re_off)
        s.page.screenshot(path=os.path.join(SHOTS, "pclenh-4-cust-reopen-off.png"))
        s.page.click('#pcsdlg [data-pcsx]')
        s.page.wait_for_timeout(150)
        ck("khách · đóng hộp Cài lại khi máy offline thành công", s.js("() => document.getElementById('pcsdlg').hidden"))

        # Mở hộp Cài lại khi dữ liệu không có trường online → giữ như cũ
        s.page.click(f'#pcs-mine-list [data-pcsre="{PC6}"]')
        s.page.wait_for_timeout(300)
        re_unk = s.js("""() => ({
            open: !document.getElementById('pcsdlg').hidden,
            err: (document.getElementById('pcs-re-err') || {}).textContent || '',
            goDis: !!(document.querySelector('#pcsdlg [data-pcsgo2]') || {}).disabled
        })""")
        ck("khách · dữ liệu không có trường online → hộp Cài lại giữ như cũ (không báo lỗi, nút xác nhận bật)",
           re_unk["open"] and re_unk["err"] == "" and not re_unk["goDis"], re_unk)
        s.page.click('#pcsdlg [data-pcsx]')
        s.page.wait_for_timeout(150)

        ck("khách · không lỗi JS / console (pageerror)", not s.errors, s.errors)
        s.close()
        br.close()

    print(f"\nTỔNG: {OK}/{OK + FAIL} đạt")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
