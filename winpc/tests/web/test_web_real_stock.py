# -*- coding: utf-8 -*-
"""#273 — Web test (Playwright + fake_supabase.js) cho Admin › 📱 Máy thật › 💿 ROM gốc.
Chạy:
  $env:CHROME="C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"
  python winpc/tests/web/test_web_real_stock.py
"""
import datetime
import json
import os
import sys
import urllib.parse
from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FAKE = os.path.join(HERE, "fake_supabase.js")
HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "blueroblox-site", "index.html")
ORIGIN = "https://cloudblue.test"
OK = FAIL = 0


def iso(sec):
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=sec)).isoformat()


def chrome_exe():
    env_c = os.environ.get("CHROME") or ""
    if env_c and os.path.exists(env_c):
        return env_c
    for p in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
    ):
        if os.path.exists(p):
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


def build_adm_data():
    return {
        "name": "BlueReal",
        "on": True,
        "max_days": 90,
        "models": [
            {"id": "s9", "name": "Galaxy S9", "android": "10", "ram": 4, "cpu": 8, "res": "1440x2960", "price_day": 6500, "active": True, "sort": 1, "stock": 3, "devices": 4},
        ],
        "devices": [
            {
                "id": "d1", "model_id": "s9", "label": "S9 #1", "node": "real01", "serial": "R28K90AAA",
                "status": "ready", "phone_id": None, "online": True, "last_seen": iso(-20), "battery": 95,
                "info": json.dumps({"box": "Box 1", "slot": 1, "model": "SM-G960F", "hw_board": "starlte"}),
            },
            {
                "id": "d2", "model_id": "s9", "label": "S9+ #2", "node": "real01", "serial": "R28K90BBB",
                "status": "ready", "phone_id": None, "online": True, "last_seen": iso(-15), "battery": 91,
                "info": json.dumps({"box": "Box 1", "slot": 2, "model": "SM-G965N", "hw_board": "star2lte"}),
            },
            {
                "id": "d3", "model_id": "s9", "label": "Note9 #3", "node": "real01", "serial": "R28K90CCC",
                "status": "rented", "phone_id": "p-rent-3", "online": True, "last_seen": iso(-10), "battery": 80,
                "phone": {"id": "p-rent-3", "name": "Máy khách 3", "status": "active", "expires_at": iso(86400 * 5), "user": "khach_demo"},
                "info": json.dumps({"box": "Box 1", "slot": 3, "model": "SM-N960F", "hw_board": "crownlte"}),
            },
            {
                "id": "d4", "model_id": "s9", "label": "S9 #4", "node": "real01", "serial": "R28K90DDD",
                "status": "ready", "phone_id": None, "online": True, "last_seen": iso(-12), "battery": 88,
                "info": json.dumps({"box": "Box 1", "slot": 4, "model": "SM-G960F", "hw_board": "starlte"}),
            },
        ],
        "seen": [],
    }


def make_hook(adm):
    return """(() => {
      window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
        realphone_catalog: () => ({ name: 'BlueReal', on: true, max_days: 90, models: [] }),
        admin_real_state: () => JSON.parse(JSON.stringify(%s)),
        admin_real_revenue: () => ({ today: 0, today_orders: 0, month: 0, month_orders: 0, prev: 0, total: 0, paid_orders: 0, by_model: [], by_device: [], recent: [] }),
        admin_real_gsf_list: () => [],
      });
    })();""" % json.dumps(adm)


def setup_context(browser, html, fake_js, adm, viewport, api_log):
    errors = []
    ctx = browser.new_context(viewport=viewport, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
    init = {
        "admin": True,
        "db": {
            "settings": [{"id": 1, "data": {}}],
            "product_list": [],
            "products": [],
            "cloud_phones": [],
            "pc_machines": [],
            "cloud_nodes": [
                {"id": "real01", "name": "Máy chủ Box 1", "engine": "none", "metrics": {"base": "https://real01.cloudblue.vn"}}
            ],
            "cloudphone_pricing": [
                {"id": 1, "android_versions": "12", "min_ram": 2, "min_cpu": 2, "max_ram": 16, "max_cpu": 32, "price_ram_gb_day": 300, "price_cpu_day": 350, "min_days": 1, "max_days": 90}
            ],
        },
    }
    ctx.add_init_script(
        "window.__FAKE_INIT = %s; %s try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); } catch (e) {}"
        % (json.dumps(init), make_hook(adm))
    )
    page = ctx.new_page()

    suggest_items = [
        {
            "ok": True, "serial": "R28K90AAA", "label": "S9 #1", "status": "ready", "rented": False,
            "suggest": {"board": "starlte", "model": "SM-G960F", "csc_goi_y": "XXV", "display": "SM-G960F · CSC XXV · <img src=x onerror=window.__XSS=1>"},
        },
        {
            "ok": True, "serial": "R28K90BBB", "label": "S9+ #2", "status": "ready", "rented": False,
            "suggest": {"board": "star2lte", "model": "SM-G965N", "csc_goi_y": "KOO", "display": "SM-G965N · CSC KOO"},
        },
        {
            "ok": True, "serial": "R28K90CCC", "label": "Note9 #3", "status": "rented", "rented": True,
            "suggest": {"board": "crownlte", "model": "SM-N960F", "csc_goi_y": "XXV", "display": "SM-N960F · CSC XXV"},
        },
        {
            "ok": True, "serial": "R28K90DDD", "label": "S9 #4", "status": "ready", "rented": False,
            "suggest": {"board": "starlte", "model": "SM-G960F", "csc_goi_y": "XXV", "display": "SM-G960F · CSC XXV"},
        },
    ]

    def route(r):
        u = r.request.url
        if "/api/notify-admin" in u:
            return r.fulfill(status=200, content_type="application/json", body='{"ok":true}')
        if "/cpapi/admin/real-stock-suggest" in u:
            parsed = urllib.parse.urlparse(u)
            body = r.request.post_data_json if r.request.method == "POST" else None
            api_log.append({"ep": "suggest", "method": r.request.method, "url": u, "query": parsed.query, "body": body})
            if r.request.method == "GET":
                return r.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({"ok": True, "node": "real01", "items": suggest_items}),
                )
            sr = (body or {}).get("serial", "")
            return r.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({
                    "ok": True, "serial": sr, "label": "S9+ #2", "status": "ready", "rented": False,
                    "bootloader_relocked": True,
                    "suggest": {"board": "star2lte", "model": "SM-G965N", "csc_goi_y": "KOO", "display": "SM-G965N · CSC KOO"},
                }),
            )
        if "/cpapi/admin/real-stock-restore" in u:
            parsed = urllib.parse.urlparse(u)
            body = r.request.post_data_json or {}
            api_log.append({"ep": "restore", "method": r.request.method, "url": u, "query": parsed.query, "body": body})
            sr = body.get("serial")
            if sr == "R28K90BBB":
                return r.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "ok": False,
                        "status": "chưa khoá — chưa qua Integrity",
                        "error": "chưa khoá — chưa qua Integrity",
                        "bootloader_relocked": False,
                    }),
                )
            if sr == "R28K90DDD":
                if body.get("dry_run"):
                    return r.fulfill(
                        status=409,
                        content_type="application/json",
                        body=json.dumps({
                            "ok": False,
                            "relocked": False,
                            "status": "chưa khoá — chưa qua Integrity",
                            "error": "chưa khoá — chưa qua Integrity",
                            "flash": {"bootloader_relocked": False},
                        }),
                    )
                return r.fulfill(
                    status=409,
                    content_type="application/json",
                    body=json.dumps({"ok": False, "error": "Máy đang có khách thuê — từ chối Khôi phục ROM gốc."}),
                )
            return r.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({
                    "ok": True,
                    "status": "ok",
                    "bootloader_relocked": True,
                    "msg": "Chạy thử đạt" if body.get("dry_run") else "Đã khôi phục ROM gốc SM-G960F + khoá bootloader (KHÔNG root).",
                }),
            )
        if "/cpapi/" in u:
            return r.fulfill(status=200, content_type="application/json", body='{"ok":true}')
        if u.split("#")[0].split("?")[0] in (ORIGIN + "/admin", ORIGIN + "/"):
            return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        if "supabase-js" in u:
            return r.fulfill(status=200, content_type="application/javascript", body=fake_js)
        return r.fulfill(status=204, body="")

    page.route("**/*", route)
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e).splitlines()[0][:300]))
    page.on("dialog", lambda d: (errors.append("DIALOG: " + d.message[:200]), d.dismiss()))
    page.goto(ORIGIN + "/admin", wait_until="load")
    page.wait_for_timeout(1400)
    page.evaluate("() => setTab('real')")
    page.wait_for_timeout(600)
    return ctx, page, errors


def main():
    html = open(HTML, encoding="utf-8").read()
    fake_js = open(FAKE, encoding="utf-8").read()
    adm = build_adm_data()
    exe = chrome_exe()

    with sync_playwright() as pw:
        br = pw.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox"])

        print("1. Desktop (1366x1200): subtab 💿 ROM gốc — gợi ý, khoá bo đang thuê, dry_run, khôi phục thật, chờ khoá bootloader, 409, không skip relock")
        api_log = []
        ctx, page, errors = setup_context(br, html, fake_js, adm, {"width": 1366, "height": 1200}, api_log)

        # (1) Subtab 💿 ROM gốc nằm ngay sau 🛡 CH Play & Bảo mật và bấm vào hiện được
        sub_order = page.evaluate("""() => Array.from(document.querySelectorAll('#rla-subtabs button[data-rlsub]')).map(b => b.dataset.rlsub)""")
        ck("subtab 'rom' đứng ngay sau 'sec' trong #rla-subtabs",
           "sec" in sub_order and "rom" in sub_order and sub_order.index("rom") == sub_order.index("sec") + 1,
           sub_order)

        rom_tab = page.locator('#rla-subtabs button[data-rlsub="rom"]')
        ck("nút subtab có chữ '💿 ROM gốc'", "💿 ROM gốc" in rom_tab.inner_text(), rom_tab.inner_text())
        rom_tab.click()
        page.wait_for_timeout(300)
        ck("bấm subtab 💿 ROM gốc hiện được khung #rl-rom-box", page.locator("#rl-rom-box").is_visible())

        intro_txt = page.locator("#rl-rom-box").inner_text()
        ck("có khung giải thích + cảnh báo cố định 'Không nạp chéo bản F ↔ N'",
           "Nạp ROM Samsung chính chủ + KHOÁ bootloader + KHÔNG root" in intro_txt
           and "Tăng âm lượng" in intro_txt
           and "Không nạp chéo bản F ↔ N" in intro_txt,
           intro_txt)

        # (2) Bấm 💿 Xem ROM gốc cần nạp → hiện đúng model/CSC từ mock + thoát XSS
        page.click("#rl-rom-suggest")
        page.wait_for_timeout(400)
        tbl_txt = page.locator("#rl-rom-tbl").inner_text()
        ck("bảng gợi ý hiện đúng model/CSC/board từ mock (SM-G960F/XXV, SM-G965N/KOO, SM-N960F/XXV)",
           "SM-G960F" in tbl_txt and "XXV" in tbl_txt and "starlte" in tbl_txt
           and "SM-G965N" in tbl_txt and "KOO" in tbl_txt and "star2lte" in tbl_txt
           and "SM-N960F" in tbl_txt and "crownlte" in tbl_txt,
           tbl_txt)
        xss_ran = page.evaluate("() => !!window.__XSS")
        ck("mọi chuỗi HTML qua esc() (không thực thi XSS)", not xss_ran, xss_ran)

        # (3) Bo đang thuê thì nút bị khoá + chú thích "đang có khách thuê"
        row_rent = page.locator('#rl-rom-tbl tr.rlchk[data-rlser="R28K90CCC"]')
        btn_rent = row_rent.locator('[data-rlrom-open]')
        ck("bo đang thuê (R28K90CCC) bị khoá nút khôi phục + có chú thích 'đang có khách thuê'",
           btn_rent.is_disabled() and "đang có khách thuê" in row_rent.inner_text(),
           row_rent.inner_text())

        row_free = page.locator('#rl-rom-tbl tr.rlchk[data-rlser="R28K90AAA"]')
        btn_free = row_free.locator('[data-rlrom-open]')
        ck("bo đang rảnh (R28K90AAA) mở nút '♻ Khôi phục ROM gốc (KHÔNG root)'",
           not btn_free.is_disabled() and "Khôi phục ROM gốc (KHÔNG root)" in btn_free.inner_text(),
           btn_free.inner_text())

        # (4a) Mở hộp xác nhận của trang (không window.confirm) + kiểm tra nội dung + Chạy thử (dry_run)
        btn_free.click()
        page.wait_for_timeout(200)
        dlg_el = page.locator("#rlromdlg")
        ck("hộp xác nhận của trang #rlromdlg mở được và ghi rõ serial, model, CSC, xoá sạch dữ liệu, KHÔNG root",
           dlg_el.is_visible()
           and "R28K90AAA" in dlg_el.inner_text()
           and "SM-G960F" in dlg_el.inner_text()
           and "XXV" in dlg_el.inner_text()
           and "máy sẽ bị xoá sạch dữ liệu" in dlg_el.inner_text()
           and "KHÔNG root" in dlg_el.inner_text(),
           dlg_el.inner_text())

        # (6) Không có chữ "bỏ qua khoá" hay ô tích skip relock trong cả subtab lẫn hộp xác nhận
        rom_and_dlg_html = page.evaluate("""() => {
          const a = document.querySelector('#rl-rom-box');
          const b = document.querySelector('#rlromdlg');
          return ((a ? a.innerHTML : '') + ' ' + (b ? b.innerHTML : '')).toLowerCase();
        }""")
        ck("không có chữ 'bỏ qua khoá', 'skip relock', 'skip_relock', 'magisk', 'bypass' trong subtab & hộp xác nhận",
           all(bad not in rom_and_dlg_html for bad in ("bỏ qua khoá", "bo qua khoa", "skip relock", "skip_relock", "no_relock", "magisk", "bypass")),
           rom_and_dlg_html[:500])

        # Bấm Chạy thử (dry_run) -> gửi dry_run:true và KHÔNG gửi confirm:true
        page.click("#rl-rom-dry")
        page.wait_for_timeout(400)
        dry_calls = [c for c in api_log if c["ep"] == "restore" and c["body"].get("serial") == "R28K90AAA"]
        ck("Chạy thử (dry_run) gửi đúng {serial:'R28K90AAA', dry_run:true} và KHÔNG gửi confirm:true",
           len(dry_calls) == 1
           and dry_calls[0]["body"].get("dry_run") is True
           and not dry_calls[0]["body"].get("confirm")
           and isinstance(dry_calls[0]["body"].get("serial"), str)
           and "serials" not in dry_calls[0]["body"],
           dry_calls)

        # (4b) Bấm Khôi phục thật -> gửi đúng {serial:'R28K90AAA', confirm:true}, 1 serial duy nhất
        btn_free.click()
        page.wait_for_timeout(150)
        page.click("#rl-rom-go")
        page.wait_for_timeout(400)
        real_calls = [c for c in api_log if c["ep"] == "restore" and c["body"].get("serial") == "R28K90AAA" and c["body"].get("confirm") is True]
        ck("Khôi phục thật gửi đúng {serial:'R28K90AAA', confirm:true}, một serial duy nhất, không dry_run",
           len(real_calls) == 1
           and real_calls[0]["body"] == {"serial": "R28K90AAA", "confirm": True},
           real_calls)
        ck("dòng R28K90AAA hiện kết quả ✅ xong", "✅" in row_free.inner_text(), row_free.inner_text())

        # (5) bootloader_relocked:false → hiện nhãn đỏ "⚠ CHỜ KHOÁ BOOTLOADER — chưa qua kiểm tra của game" + nút Kiểm tra lại gọi POST suggest
        row_b = page.locator('#rl-rom-tbl tr.rlchk[data-rlser="R28K90BBB"]')
        row_b.locator('[data-rlrom-open]').click()
        page.wait_for_timeout(150)
        page.click("#rl-rom-go")
        page.wait_for_timeout(400)
        row_b_txt = row_b.inner_text()
        ck("bootloader_relocked:false hiện nhãn '⚠ CHỜ KHOÁ BOOTLOADER — chưa qua kiểm tra của game' + hướng dẫn Tăng âm lượng",
           "CHỜ KHOÁ BOOTLOADER" in row_b_txt
           and "chưa qua kiểm tra của game" in row_b_txt
           and "Tăng âm lượng" in row_b_txt
           and row_b.locator("[data-rlrom-recheck]").is_visible(),
           row_b_txt)

        # Bấm Kiểm tra lại -> gọi POST admin/real-stock-suggest với {serial:'R28K90BBB'} trong JSON body
        row_b.locator("[data-rlrom-recheck]").click()
        page.wait_for_timeout(400)
        rechk_calls = [c for c in api_log if c["ep"] == "suggest" and c["method"] == "POST"]
        ck("nút Kiểm tra lại gọi POST admin/real-stock-suggest với {serial:'R28K90BBB'} trong JSON body",
           len(rechk_calls) == 1 and rechk_calls[0]["body"] == {"serial": "R28K90BBB"},
           rechk_calls)
        ck("sau Kiểm tra lại (bootloader_relocked:true) dòng R28K90BBB chuyển sang ✅",
           "✅" in row_b.inner_text() and "CHỜ KHOÁ BOOTLOADER" not in row_b.inner_text(),
           row_b.inner_text())

        # (7) 409 rented → hiện thông báo "Bo đang có khách thuê — không khôi phục"; 409 relocked:false → vẫn hiện CHỜ KHOÁ BOOTLOADER
        row_d = page.locator('#rl-rom-tbl tr.rlchk[data-rlser="R28K90DDD"]')
        row_d.locator('[data-rlrom-open]').click()
        page.wait_for_timeout(150)
        page.click("#rl-rom-dry")
        page.wait_for_timeout(400)
        ck("HTTP 409 với relocked:false (chuẩn realtools.py) vẫn hiện nhãn 'CHỜ KHOÁ BOOTLOADER'",
           "CHỜ KHOÁ BOOTLOADER" in row_d.inner_text(),
           row_d.inner_text())

        row_d.locator('[data-rlrom-open]').click()
        page.wait_for_timeout(150)
        page.click("#rl-rom-go")
        page.wait_for_timeout(400)
        row_d_txt = row_d.inner_text()
        ck("HTTP 409 hiện đúng 'Bo đang có khách thuê — không khôi phục'",
           "Bo đang có khách thuê — không khôi phục" in row_d_txt,
           row_d_txt)

        # Kiểm không có token hay serial trong URL query của mọi request real-stock-*
        bad_qs = [c for c in api_log if c["query"] or "R28K90" in c["url"] or "token" in c["url"].lower()]
        ck("không đưa token hay serial vào URL query", len(bad_qs) == 0, bad_qs)

        # Kiểm mục mới trong subtab 📘 Hướng dẫn
        page.click('#rla-subtabs button[data-rlsub="guide"]')
        page.wait_for_timeout(200)
        guide_txt = page.locator("#rl-sec-guide").inner_text()
        ck("subtab 📘 Hướng dẫn có mục '♻ Khôi phục ROM gốc'", "♻ Khôi phục ROM gốc" in guide_txt, guide_txt)

        ck("Desktop không có lỗi JS và không gọi window.confirm/alert/prompt", not errors, errors)
        ctx.close()

        print("2. Mobile (390x1200): kiểm subtab 💿 ROM gốc không lỗi JS")
        api_log_m = []
        ctx_m, page_m, errors_m = setup_context(br, html, fake_js, adm, {"width": 390, "height": 1200}, api_log_m)
        page_m.click('#rla-subtabs button[data-rlsub="rom"]')
        page_m.wait_for_timeout(300)
        ck("Mobile hiển thị khung #rl-rom-box", page_m.locator("#rl-rom-box").is_visible())
        page_m.click("#rl-rom-suggest")
        page_m.wait_for_timeout(400)
        ck("Mobile hiện bảng gợi ý ROM gốc", "SM-G960F" in page_m.locator("#rl-rom-tbl").inner_text())
        ck("Mobile không có lỗi JS", not errors_m, errors_m)
        ctx_m.close()

        br.close()

    print(f"\nKẾT QUẢ test_web_real_stock: {OK} đạt · {FAIL} lỗi")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
