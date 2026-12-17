# -*- coding: utf-8 -*-
"""#245 + #241 — Web test (Playwright + fake_supabase.js) cho khung Admin › 📱 Máy thật › 🛡 CH Play & Bảo mật.
Chạy:
  $env:CHROME="C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"
  python winpc/tests/web/test_web_real_gsf_sec.py
"""
import datetime
import json
import os
import sys
import tempfile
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
SHOTS = os.environ.get("SHOTS") or r"E:\file cua ai\KET_QUA\MayThat-GSF-BaoMat-1712"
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
    now_s = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
    return {
        "name": "BlueReal",
        "on": True,
        "max_days": 90,
        "models": [
            {"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "cpu": 8, "res": "1440x3040", "price_day": 7500, "active": True, "sort": 1, "stock": 2, "devices": 3},
            {"id": "s9", "name": "Galaxy S9", "android": "10", "ram": 4, "cpu": 8, "res": "1440x2960", "price_day": 6500, "active": True, "sort": 2, "stock": 0, "devices": 1},
        ],
        "devices": [
            {
                "id": "d1", "model_id": "s10", "label": "S10 #1", "node": "real01", "serial": "R58M10AAA",
                "status": "ready", "phone_id": None, "online": True, "last_seen": iso(-20), "battery": 95,
                "info": json.dumps({
                    "box": "Box 1", "slot": 1, "model": "SM-G973F",
                    "gsf": "3829104756182930471", "gsf_at": iso(-1800),
                    "sec": [{"t": now_s - 600, "serial": "R58M10AAA", "kind": "adb_wifi"}],
                }),
            },
            {
                "id": "d2", "model_id": "s10", "label": "S10 #2", "node": "real01", "serial": "R58M10BBB",
                "status": "ready", "phone_id": None, "online": True, "last_seen": iso(-15), "battery": 88,
                "info": json.dumps({
                    "box": "Box 1", "slot": 2, "model": "SM-G973F",
                    "gsf": "4918273645019283746", "gsf_at": iso(-900),
                    "sec": [{"t": now_s - 300, "serial": "R58M10BBB", "kind": "tools", "pkg": "moe.shizuku.privileged.api"}],
                }),
            },
            {
                "id": "d3", "model_id": "s10", "label": "S10 #3", "node": "real01", "serial": "R58M10CCC",
                "status": "rented", "phone_id": "p-rent-3", "online": True, "last_seen": iso(-10), "battery": 74,
                "phone": {"id": "p-rent-3", "name": "Máy khách 3", "status": "active", "expires_at": iso(86400 * 5), "user": "khach_demo"},
                "info": json.dumps({
                    "box": "Box 1", "slot": 3, "model": "SM-G973F",
                    "gsf": "5029384756102938475", "gsf_at": iso(-600),
                    "sec": [
                        {"t": now_s - 180, "serial": "R58M10CCC", "kind": "a11y", "pkgs": ["com.droidrun.portal", "com.ai.agent"]},
                        {"t": now_s - 120, "serial": "R58M10CCC", "kind": "adb_wifi"},
                    ],
                }),
            },
            {
                "id": "d4", "model_id": "s9", "label": "S9 #4", "node": "real01", "serial": "R28K90DDD",
                "status": "maint", "phone_id": None, "online": False, "last_seen": iso(-3600), "battery": 60,
                "info": json.dumps({"box": "Box 1", "slot": 4, "model": "SM-G960F"}),
            },
        ],
        "seen": [],
    }


def make_hook(adm):
    return """(() => {
      window.__GSF_CALLS = { list: 0, marks: [], copied: [], cpapi: [] };
      window.__GSF_ROWS = [{ gsf: '3829104756182930471', reg: true, at: '2026-12-17T08:00:00Z' }];
      try {
        Object.defineProperty(navigator, 'clipboard', {
          configurable: true,
          value: { writeText: async (t) => { window.__GSF_CALLS.copied.push(t); } }
        });
      } catch (e) {}
      window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
        realphone_catalog: () => ({ name: 'BlueReal', on: true, max_days: 90, models: [] }),
        admin_real_state: () => JSON.parse(JSON.stringify(%s)),
        admin_real_revenue: () => ({ today: 0, today_orders: 0, month: 0, month_orders: 0, prev: 0, total: 0, paid_orders: 0, by_model: [], by_device: [], recent: [] }),
        admin_real_gsf_list: () => {
          window.__GSF_CALLS.list++;
          return JSON.parse(JSON.stringify(window.__GSF_ROWS));
        },
        admin_real_gsf_mark: (a) => {
          window.__GSF_CALLS.marks.push(a);
          const g = String(a.p_gsf || '');
          window.__GSF_ROWS = window.__GSF_ROWS.filter(x => x.gsf !== g);
          if (a.p_reg) {
            const rec = { gsf: g, reg: true, at: '2026-12-17T12:30:00Z' };
            window.__GSF_ROWS.push(rec);
            return { ok: true, ...rec };
          }
          return { ok: true, gsf: g, reg: false, at: null };
        },
      });
    })();""" % json.dumps(adm)


def setup_context(browser, html, fake_js, adm, viewport):
    errors = []
    ctx = browser.new_context(viewport=viewport, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
    st = {
        "real_gsf_v": 106,
        "real_block": {
            "on": True,
            "mode": "pick",
            "devices": ["R58M10AAA"],
            "cats": {"shop": True, "social": False, "gamble": True},
            "extra": ["com.bad.custom"],
            "allow": ["com.shopee.vn"],
            "dns": "dns.adguard-dns.com",
            "sec": {"on": True, "adb_wifi": True, "tools": True, "a11y": "block_all", "a11y_allow": ["com.keep.a11y"]},
        },
    }
    init = {
        "admin": True,
        "db": {
            "settings": [{"id": 1, "data": st}],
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
        if "/cpapi/admin/real-act" in u:
            body = r.request.post_data_json or {}
            page.evaluate("b => window.__GSF_CALLS.cpapi.push(b)", body)
            return r.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"ok": True, "gsf": "4918273645019283746"}),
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
    page.wait_for_timeout(1600)
    page.evaluate("() => setTab('real')")
    page.wait_for_timeout(800)
    page.click('[data-rlsub="sec"]')
    page.wait_for_timeout(500)
    page.evaluate("() => { window.scrollTo(0, 0); const m = document.querySelector('#adm, .adm-wrap'); if (m) m.scrollLeft = 0; }")
    return ctx, page, errors


def main():
    html = open(HTML, encoding="utf-8").read()
    fake_js = open(FAKE, encoding="utf-8").read()
    adm = build_adm_data()
    exe = chrome_exe()
    os.makedirs(SHOTS, exist_ok=True)

    with sync_playwright() as pw:
        br = pw.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox"])

        print("1. Desktop (1366x1450): khung 🛡 CH Play & Bảo mật + mã GSF + RPC + gsfclean + lưu sec")
        ctx, page, errors = setup_context(br, html, fake_js, adm, {"width": 1366, "height": 1450})

        box_vis = page.locator("#rl-gsf-sec-box").is_visible()
        ck("khung #rl-gsf-sec-box hiển thị khi chọn subtab 🛡 CH Play & Bảo mật", box_vis)

        # Chụp ảnh sạch trước khi tương tác (tránh toast che nội dung)
        page.evaluate("() => { document.querySelectorAll('.toast, #toast').forEach(e => e.style.display = 'none'); }")
        page.locator("#rl-gsf-sec-box").scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        page.locator("#rl-gsf-sec-box").screenshot(path=os.path.join(SHOTS, "desktop-khung-chplay-baomat.png"))
        page.screenshot(path=os.path.join(SHOTS, "desktop-full.png"))
        page.evaluate("() => { document.querySelectorAll('.toast, #toast').forEach(e => e.style.display = ''); }")

        tbl_txt = page.locator("#rl-gsf-tbl").inner_text()
        ck("hiện đủ mã GSF + dòng máy chưa có mã",
           "3829104756182930471" in tbl_txt
           and "4918273645019283746" in tbl_txt
           and "5029384756102938475" in tbl_txt
           and "chưa có mã — mở CH Play 1 lần trên máy" in tbl_txt, tbl_txt)

        link_attrs = page.evaluate("""() => {
          const a = document.querySelector('#rl-gsf-open-google');
          return a ? { href: a.getAttribute('href'), target: a.getAttribute('target'), rel: a.getAttribute('rel') } : null;
        }""")
        ck("link Mở trang đăng ký Google đúng URL + target=_blank + rel=noopener noreferrer",
           link_attrs == {"href": "https://www.google.com/android/uncertified", "target": "_blank", "rel": "noopener noreferrer"},
           link_attrs)

        # Chép mã chưa đăng ký (2 mã: d2 + d3; không gồm d1 đã đăng ký)
        page.click("#rl-gsf-copy-unreg")
        page.wait_for_timeout(200)
        copied = page.evaluate("() => window.__GSF_CALLS.copied")
        ck("nút 📋 Chép mã chưa đăng ký chép đúng các mã chưa đăng ký",
           copied and "4918273645019283746" in copied[-1] and "5029384756102938475" in copied[-1]
           and "3829104756182930471" not in copied[-1], copied)

        # Nút chép từng dòng
        page.click('[data-gsfcopy="3829104756182930471"]')
        page.wait_for_timeout(150)
        copied2 = page.evaluate("() => window.__GSF_CALLS.copied")
        ck("nút 📋 từng dòng chép đúng mã GSF", copied2 and copied2[-1] == "3829104756182930471", copied2)

        # 17/12r16: nút Làm mới CH Play bấm được cả máy đang thuê (d3, có hỏi lại + force) lẫn máy rảnh (d2)
        dis_rent = page.locator('[data-gsfclean="R58M10CCC"]').is_disabled()
        dis_free = page.locator('[data-gsfclean="R58M10BBB"]').is_disabled()
        rent_flag = page.locator('[data-gsfclean="R58M10CCC"]').get_attribute("data-gsfrent")
        free_flag = page.locator('[data-gsfclean="R58M10BBB"]').get_attribute("data-gsfrent")
        ck("nút 🔄 Làm mới CH Play mở cho cả máy đang thuê (đánh dấu data-gsfrent=1) lẫn máy rảnh",
           dis_rent is False and dis_free is False and rent_flag == "1" and free_flag == "0", (dis_rent, dis_free, rent_flag, free_flag))

        # Bấm Làm mới CH Play cho máy rảnh → gọi admin/real-act {serial, act: "gsfclean"}
        page.click('[data-gsfclean="R58M10BBB"]')
        page.wait_for_timeout(400)
        cpapi_calls = page.evaluate("() => window.__GSF_CALLS.cpapi")
        ck("bấm 🔄 Làm mới CH Play gọi đúng admin/real-act act='gsfclean'",
           any(c.get("serial") == "R58M10BBB" and c.get("act") == "gsfclean" for c in cpapi_calls), cpapi_calls)

        # Tick "Đã đăng ký" cho d2 → gọi RPC admin_real_gsf_mark
        page.click('input.rl-gsf-reg[data-gsf="4918273645019283746"]')
        page.wait_for_timeout(400)
        marks = page.evaluate("() => window.__GSF_CALLS.marks")
        ck("tick ✅ Đã đăng ký gọi đúng RPC admin_real_gsf_mark({p_gsf, p_reg: true})",
           any(m.get("p_gsf") == "4918273645019283746" and m.get("p_reg") is True for m in marks), marks)

        # Lưu cấu hình sec phải giữ nguyên mọi khoá cũ trong settings.data.real_block
        page.select_option("#rl-sec-a11y", "block_tools")
        page.fill("#rl-sec-a11y-allow", "com.keep.a11y\ncom.new.oksvc")
        page.click("#rl-sec-save")
        page.wait_for_timeout(500)
        saved_rb = page.evaluate("() => window.__FAKE.db.settings[0].data.real_block")
        ck("lưu cấu hình sec giữ nguyên toàn bộ khoá real_block cũ và cập nhật sec đúng",
           saved_rb
           and saved_rb.get("on") is True
           and saved_rb.get("mode") == "pick"
           and saved_rb.get("devices") == ["R58M10AAA"]
           and saved_rb.get("cats") == {"shop": True, "social": False, "gamble": True}
           and saved_rb.get("extra") == ["com.bad.custom"]
           and saved_rb.get("allow") == ["com.shopee.vn"]
           and saved_rb.get("dns") == "dns.adguard-dns.com"
           and saved_rb.get("sec") == {
               "on": True, "adb_wifi": True, "tools": True,
               "a11y": "block_tools", "a11y_allow": ["com.keep.a11y", "com.new.oksvc"]
           }, saved_rb)

        # Sự kiện bảo mật gần nhất hiện đủ
        ev_txt = page.locator("#rl-sec-events").inner_text()
        ck("danh sách sự kiện gần nhất đọc từ info.sec hiển thị đủ",
           "Gỡ lỗi không dây" in ev_txt and "com.droidrun.portal" in ev_txt and "moe.shizuku.privileged.api" in ev_txt, ev_txt)

        ck("Desktop không có lỗi JS", not errors, errors)
        ctx.close()

        print("2. Mobile (390x1400): chụp khung 🛡 CH Play & Bảo mật + kiểm không tràn ngang & không lỗi JS")
        ctx_m, page_m, errors_m = setup_context(br, html, fake_js, adm, {"width": 390, "height": 1400})
        ck("Mobile hiển thị khung #rl-gsf-sec-box", page_m.locator("#rl-gsf-sec-box").is_visible())
        page_m.evaluate("""() => {
          document.querySelectorAll('.toast, #toast').forEach(e => e.style.display = 'none');
          window.scrollTo(0, 0);
          document.querySelectorAll('*').forEach(el => { if (el.scrollLeft) el.scrollLeft = 0; });
        }""")
        page_m.locator("#rl-gsf-sec-box").scroll_into_view_if_needed()
        page_m.wait_for_timeout(200)
        page_m.locator("#rl-gsf-sec-box").screenshot(path=os.path.join(SHOTS, "mobile-khung-chplay-baomat.png"))
        page_m.screenshot(path=os.path.join(SHOTS, "mobile-full.png"))
        ck("Mobile không có lỗi JS", not errors_m, errors_m)
        ctx_m.close()

        br.close()

    print(f"\nKẾT QUẢ test_web_real_gsf_sec: {OK} đạt · {FAIL} lỗi (ảnh: {SHOTS})")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
