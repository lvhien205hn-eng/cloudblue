# -*- coding: utf-8 -*-
"""#276 — Web test (Playwright + fake_supabase.js) cho Admin › 📱 Máy thật › 💿 ROM gốc (CHỈ THÔNG BÁO, KHÔNG nạp từ xa).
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


def build_adm_data(all_clean=False):
    if all_clean:
        return {
            "name": "BlueReal",
            "on": True,
            "max_days": 90,
            "models": [
                {"id": "s9", "name": "Galaxy S9", "android": "10", "ram": 4, "cpu": 8, "res": "1440x2960", "price_day": 6500, "active": True, "sort": 1, "stock": 1, "devices": 1},
            ],
            "devices": [
                {
                    "id": "d1", "model_id": "s9", "label": "S9 #1", "node": "real01", "serial": "R28K90CLEAN",
                    "status": "ready", "phone_id": None, "online": True, "last_seen": iso(-20), "battery": 95,
                    "info": json.dumps({
                        "box": "Box 1", "slot": 1, "model": "SM-G960F", "hw_board": "starlte",
                        "cert": {"cert": "ok", "why": "ROM chứng nhận", "spoofed_rom": False},
                    }),
                },
            ],
            "seen": [],
        }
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
                "info": json.dumps({
                    "box": "Box 1", "slot": 1, "model": "SM-G960F", "hw_board": "starlte",
                    "cert": {"cert": "no", "why": "ROM sửa giả model Ulefone", "spoofed_rom": True},
                }),
            },
            {
                "id": "d2", "model_id": "s9", "label": "S9+ #2", "node": "real01", "serial": "R28K90BBB",
                "status": "ready", "phone_id": None, "online": True, "last_seen": iso(-15), "battery": 91,
                "info": json.dumps({
                    "box": "Box 1", "slot": 2, "model": "SM-G965N", "hw_board": "star2lte",
                    "cert": {"cert": "no", "why": "Bootloader đã mở khoá (verifiedbootstate=orange)", "spoofed_rom": False},
                }),
            },
            {
                "id": "d3", "model_id": "s9", "label": "Note9 #3", "node": "real01", "serial": "R28K90CCC",
                "status": "rented", "phone_id": "p-rent-3", "online": True, "last_seen": iso(-10), "battery": 80,
                "phone": {"id": "p-rent-3", "name": "Máy khách 3", "status": "active", "expires_at": iso(86400 * 5), "user": "khach_demo"},
                "info": json.dumps({
                    "box": "Box 1", "slot": 3, "model": "SM-N960F", "hw_board": "crownlte",
                    "cert": {"cert": "ok", "why": "ROM chứng nhận", "spoofed_rom": False},
                }),
            },
            {
                "id": "d4", "model_id": "s9", "label": "S9 #4", "node": "real01", "serial": "R28K90DDD",
                "status": "ready", "phone_id": None, "online": True, "last_seen": iso(-12), "battery": 88,
                "info": json.dumps({
                    "box": "Box 1", "slot": 4, "model": "SM-G960F", "hw_board": "starlte",
                    "cert": {"cert": "ok", "why": "ROM chứng nhận", "spoofed_rom": False},
                }),
            },
            {
                "id": "d5", "model_id": "s9", "label": "S9 #5", "node": "real01", "serial": "R28K90EEE",
                "status": "ready", "phone_id": None, "online": True, "last_seen": iso(-11), "battery": 84,
                "info": json.dumps({
                    "box": "Box 1", "slot": 5, "model": "SM-G960F", "hw_board": "starlte",
                    # Chế độ "Chỉ lên web": đã nạp ROM gốc sạch, chưa khoá bootloader, KHÔNG root
                    "cert": {"cert": "no", "why": "Chưa khoá bootloader (chế độ chỉ lên web)", "spoofed_rom": False, "online_only": True, "game_ok": False},
                }),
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


def setup_context(browser, html, fake_js, adm, viewport, api_log, suggest_items):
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

    def route(r):
        u = r.request.url
        if "/api/notify-admin" in u:
            return r.fulfill(status=200, content_type="application/json", body='{"ok":true}')
        if "/cpapi/admin/real-stock-restore" in u:
            parsed = urllib.parse.urlparse(u)
            body = r.request.post_data_json if r.request.method == "POST" else None
            api_log.append({"ep": "restore", "method": r.request.method, "url": u, "query": parsed.query, "body": body})
            errors.append("FORBIDDEN: web called admin/real-stock-restore")
            return r.fulfill(status=500, content_type="application/json", body='{"ok":false,"error":"FORBIDDEN"}')
        if "/cpapi/admin/real-stock-suggest" in u:
            parsed = urllib.parse.urlparse(u)
            body = r.request.post_data_json if r.request.method == "POST" else None
            api_log.append({"ep": "suggest", "method": r.request.method, "url": u, "query": parsed.query, "body": body})
            return r.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"ok": True, "node": "real01", "items": suggest_items}),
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
    exe = chrome_exe()

    # Kiểm tra tĩnh trong mã nguồn index.html: không còn hàm/endpoint khôi phục từ xa
    for forbidden in ("real-stock-restore", "rlRomRunRestore", "rlRomOpenConfirm", "rlRomRecheck", "rlromdlg", "download_fus"):
        ck(f"index.html không còn chứa '{forbidden}'", forbidden not in html, forbidden)

    suggest_items = [
        {
            "ok": True, "serial": "R28K90AAA", "label": "S9 #1", "status": "ready", "rented": False,
            "suggest": {"board": "starlte", "model": "SM-G960F", "csc_goi_y": "XXV", "display": "SM-G960F · CSC XXV · <img src=x onerror=window.__XSS=1>"},
        },
        {
            "ok": True, "serial": "R28K90BBB", "label": "S9+ #2", "status": "ready", "rented": False,
            "bootloader_relocked": False,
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
        {
            "ok": True, "serial": "R28K90EEE", "label": "S9 #5", "status": "ready", "rented": False,
            "online_only": True, "game_ok": False,
            "cert": {"cert": "no", "online_only": True, "game_ok": False, "why": "Chưa khoá bootloader (chế độ chỉ lên web)"},
            "suggest": {"board": "starlte", "model": "SM-G960F", "csc_goi_y": "XXV", "display": "SM-G960F · CSC XXV"},
        },
    ]

    with sync_playwright() as pw:
        br = pw.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox"])

        print("1. Desktop (1366x1200): subtab 💿 ROM gốc — CHỈ THÔNG BÁO (chỉ đọc), không có nút chạy khôi phục")
        api_log = []
        ctx, page, errors = setup_context(br, html, fake_js, build_adm_data(False), {"width": 1366, "height": 1200}, api_log, suggest_items)

        # (1) Có subtab 💿 ROM gốc ngay sau 🛡 CH Play & Bảo mật, bấm vào hiện bảng
        sub_order = page.evaluate("""() => Array.from(document.querySelectorAll('#rla-subtabs button[data-rlsub]')).map(b => b.dataset.rlsub)""")
        ck("subtab 'rom' đứng ngay sau 'sec' trong #rla-subtabs",
           "sec" in sub_order and "rom" in sub_order and sub_order.index("rom") == sub_order.index("sec") + 1,
           sub_order)

        rom_tab = page.locator('#rla-subtabs button[data-rlsub="rom"]')
        ck("nút subtab có chữ '💿 ROM gốc'", "💿 ROM gốc" in rom_tab.inner_text(), rom_tab.inner_text())
        rom_tab.click()
        page.wait_for_timeout(300)
        ck("bấm subtab 💿 ROM gốc hiện được khung #rl-rom-box và bảng #rl-rom-tbl",
           page.locator("#rl-rom-box").is_visible() and page.locator("#rl-rom-tbl").is_visible())

        # (5a) Banner đếm đúng số bo cần nạp ngay khi mở subtab (2 bo: R28K90AAA cert=no/spoof + R28K90BBB bootloader mở)
        ban_before = page.locator("#rl-rom-banner").inner_text()
        ck("banner đầu subtab đếm đúng '⚠ 2 bo cần nạp lại ROM gốc' + nhắc vào máy chủ & web không nạp từ xa",
           "⚠ 2 bo cần nạp lại ROM gốc" in ban_before
           and "Bảng máy thật" in ban_before
           and "Web chỉ thông báo, không nạp từ xa" in ban_before,
           ban_before)

        intro_txt = page.locator("#rl-rom-box").inner_text()
        ck("có khung giải thích + cảnh báo cố định 'Không nạp chéo bản F ↔ N'",
           "Nạp ROM Samsung chính chủ + KHOÁ bootloader + KHÔNG root" in intro_txt
           and "Tăng âm lượng" in intro_txt
           and "Không nạp chéo bản F ↔ N" in intro_txt,
           intro_txt)

        # (2) Bấm 💿 Xem ROM gốc cần nạp → gọi GET admin/real-stock-suggest và hiện đúng Model/CSC + thoát XSS
        page.click("#rl-rom-suggest")
        page.wait_for_timeout(400)
        tbl_txt = page.locator("#rl-rom-tbl").inner_text()
        ck("bảng gợi ý hiện đúng Model/CSC/Board từ mock (SM-G960F/XXV, SM-G965N/KOO, SM-N960F/XXV)",
           "SM-G960F" in tbl_txt and "XXV" in tbl_txt and "starlte" in tbl_txt
           and "SM-G965N" in tbl_txt and "KOO" in tbl_txt and "star2lte" in tbl_txt
           and "SM-N960F" in tbl_txt and "crownlte" in tbl_txt,
           tbl_txt)
        xss_ran = page.evaluate("() => !!window.__XSS")
        ck("mọi chuỗi HTML qua esc() (không thực thi XSS)", not xss_ran, xss_ran)

        # (3) KHÔNG còn nút "♻ Khôi phục" trên web và KHÔNG có lời gọi real-stock-restore nào
        rom_buttons = page.evaluate("""() => Array.from(document.querySelectorAll('#rl-rom-box button')).map(b => ({id: b.id, text: b.innerText.trim()}))""")
        ck("trong #rl-rom-box chỉ có đúng 1 nút đọc '💿 Xem ROM gốc cần nạp', KHÔNG có nút '♻ Khôi phục'",
           len(rom_buttons) == 1
           and rom_buttons[0]["id"] == "rl-rom-suggest"
           and all("khôi phục" not in b["text"].lower() for b in rom_buttons),
           rom_buttons)
        any_restore_btn = page.evaluate("""() => Array.from(document.querySelectorAll('button')).filter(b => /khôi phục rom/i.test(b.innerText || '')).length""")
        ck("toàn trang web KHÔNG có bất kỳ nút '♻ Khôi phục ROM' nào", any_restore_btn == 0, any_restore_btn)
        restore_calls = [c for c in api_log if c["ep"] == "restore"]
        ck("KHÔNG có bất kỳ lời gọi real-stock-restore nào", len(restore_calls) == 0, restore_calls)
        suggest_calls = [c for c in api_log if c["ep"] == "suggest"]
        ck("chỉ gọi GET admin/real-stock-suggest (không gọi POST)",
           len(suggest_calls) == 1 and suggest_calls[0]["method"] == "GET",
           suggest_calls)

        # (4) Kiểm cột trạng thái chỉ đọc cho từng bo
        row_a = page.locator('#rl-rom-tbl tr.rlchk[data-rlser="R28K90AAA"]')
        ck("bo cần nạp (R28K90AAA) hiện cảnh báo 'Cần nạp lại ROM gốc — vào máy chủ để nạp' và không có nút bấm",
           "Cần nạp lại ROM gốc — vào máy chủ để nạp" in row_a.inner_text()
           and row_a.locator("button").count() == 0,
           row_a.inner_text())

        row_b = page.locator('#rl-rom-tbl tr.rlchk[data-rlser="R28K90BBB"]')
        ck("bo bootloader chưa khoá (R28K90BBB) hiện nhãn '⚠ CHỜ KHOÁ BOOTLOADER' + 'Cần nạp lại ROM gốc' và không có nút bấm",
           "CHỜ KHOÁ BOOTLOADER" in row_b.inner_text()
           and "Cần nạp lại ROM gốc" in row_b.inner_text()
           and row_b.locator("button").count() == 0,
           row_b.inner_text())

        row_c = page.locator('#rl-rom-tbl tr.rlchk[data-rlser="R28K90CCC"]')
        ck("bo đang thuê (R28K90CCC) hiện '👤 Đang thuê (chờ trả máy)' và không có nút bấm",
           "Đang thuê (chờ trả máy)" in row_c.inner_text()
           and row_c.locator("button").count() == 0,
           row_c.inner_text())

        row_d = page.locator('#rl-rom-tbl tr.rlchk[data-rlser="R28K90DDD"]')
        ck("bo ROM đạt (R28K90DDD) hiện '✅ ROM gốc đã đạt' và không bị báo cần nạp",
           "ROM gốc đã đạt" in row_d.inner_text()
           and "Cần nạp lại ROM gốc" not in row_d.inner_text(),
           row_d.inner_text())

        row_e = page.locator('#rl-rom-tbl tr.rlchk[data-rlser="R28K90EEE"]')
        ck("bo chế độ chỉ-lên-web (R28K90EEE, online_only) hiện '🌐 Trên web (chưa qua game)', KHÔNG báo 'CHỜ KHOÁ BOOTLOADER'/'Cần nạp lại ROM gốc', không có nút bấm",
           "Trên web (chưa qua game)" in row_e.inner_text()
           and "CHỜ KHOÁ BOOTLOADER" not in row_e.inner_text()
           and "Cần nạp lại ROM gốc" not in row_e.inner_text()
           and row_e.locator("button").count() == 0,
           row_e.inner_text())

        # (5b) Banner sau khi tải suggest vẫn đếm đúng 2 bo
        ban_after = page.locator("#rl-rom-banner").inner_text()
        ck("sau khi bấm Xem ROM gốc cần nạp, banner vẫn đếm đúng '⚠ 2 bo cần nạp lại ROM gốc'",
           "⚠ 2 bo cần nạp lại ROM gốc" in ban_after,
           ban_after)

        # (6) Không có chữ "bỏ qua khoá", không có ô tích/nút root/Magisk/bypass trong subtab ROM
        rom_html_low = page.evaluate("""() => {
          const a = document.querySelector('#rl-rom-box');
          return a ? a.innerHTML.toLowerCase() : '';
        }""")
        ck("subtab 💿 ROM gốc không có chữ 'bỏ qua khoá', 'skip relock', 'magisk', 'bypass' và không có checkbox/input",
           all(bad not in rom_html_low for bad in ("bỏ qua khoá", "bo qua khoa", "skip relock", "skip_relock", "no_relock", "magisk", "bypass"))
           and page.locator("#rl-rom-box input").count() == 0,
           rom_html_low[:500])

        # Kiểm không có token hay serial trong URL query của mọi request
        bad_qs = [c for c in api_log if c["query"] or "R28K90" in c["url"] or "token" in c["url"].lower()]
        ck("không đưa token hay serial vào URL query", len(bad_qs) == 0, bad_qs)

        # Kiểm mục 10 trong subtab 📘 Hướng dẫn khớp hành vi chỉ thông báo
        page.click('#rla-subtabs button[data-rlsub="guide"]')
        page.wait_for_timeout(200)
        guide_txt = page.locator("#rl-sec-guide").inner_text()
        ck("subtab 📘 Hướng dẫn mục 10 ghi rõ web chỉ xem/thông báo & nạp làm ở công cụ máy chủ",
           "10." in guide_txt and "Bảng máy thật" in guide_txt and "không nạp rom từ xa" in guide_txt.lower(),
           guide_txt)

        ck("Desktop không có lỗi JS, không gọi window.confirm/alert/prompt, không gọi real-stock-restore", not errors, errors)
        ctx.close()

        # (5c) Trường hợp 0 bo cần nạp → banner hiện "✅ Chưa phát hiện bo nào cần nạp lại ROM"
        print("2. Desktop (0 bo cần nạp): kiểm banner trạng thái sạch")
        api_log_0 = []
        clean_suggest = [{
            "ok": True, "serial": "R28K90CLEAN", "label": "S9 #1", "status": "ready", "rented": False,
            "suggest": {"board": "starlte", "model": "SM-G960F", "csc_goi_y": "XXV", "display": "SM-G960F · CSC XXV"},
        }]
        ctx0, page0, errors0 = setup_context(br, html, fake_js, build_adm_data(True), {"width": 1366, "height": 1200}, api_log_0, clean_suggest)
        page0.click('#rla-subtabs button[data-rlsub="rom"]')
        page0.wait_for_timeout(300)
        page0.click("#rl-rom-suggest")
        page0.wait_for_timeout(400)
        ban0 = page0.locator("#rl-rom-banner").inner_text()
        ck("khi 0 bo cần nạp, banner hiện '✅ Chưa phát hiện bo nào cần nạp lại ROM'",
           "✅ Chưa phát hiện bo nào cần nạp lại ROM" in ban0,
           ban0)
        ck("case 0 bo không có lỗi JS và không gọi real-stock-restore",
           not errors0 and not [c for c in api_log_0 if c["ep"] == "restore"],
           (errors0, api_log_0))
        ctx0.close()

        print("3. Mobile (390x1200): kiểm subtab 💿 ROM gốc chỉ đọc không lỗi JS")
        api_log_m = []
        ctx_m, page_m, errors_m = setup_context(br, html, fake_js, build_adm_data(False), {"width": 390, "height": 1200}, api_log_m, suggest_items)
        page_m.click('#rla-subtabs button[data-rlsub="rom"]')
        page_m.wait_for_timeout(300)
        ck("Mobile hiển thị khung #rl-rom-box và banner đếm bo",
           page_m.locator("#rl-rom-box").is_visible() and "⚠ 2 bo cần nạp lại ROM gốc" in page_m.locator("#rl-rom-banner").inner_text())
        page_m.click("#rl-rom-suggest")
        page_m.wait_for_timeout(400)
        ck("Mobile hiện bảng gợi ý ROM gốc chỉ đọc",
           "SM-G960F" in page_m.locator("#rl-rom-tbl").inner_text()
           and page_m.locator("#rl-rom-tbl button").count() == 0)
        ck("Mobile không có lỗi JS và không gọi real-stock-restore",
           not errors_m and not [c for c in api_log_m if c["ep"] == "restore"],
           (errors_m, api_log_m))
        ctx_m.close()

        br.close()

    print(f"\nKẾT QUẢ test_web_real_stock: {OK} đạt · {FAIL} lỗi")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
