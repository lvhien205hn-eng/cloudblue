# -*- coding: utf-8 -*-
"""Kiểm thử #86 (PHẦN WEB) — Admin › 📱 Máy thật › 📦 Kiểm box + banner #rl-box-auto-banner khi cắm Box mới qua USB:
  1. 3 box cấu hình [box1 'Box 3', box2 'Box 2', box3 'Box 3'] + real-box-auto 27/12r1 có boxes:
     - Banner: hiện riêng từng box USB (Box 2: Đã mở LAN xong 17/17 · nút nguồn của Box 2) + thanh 'Các box khác chạy LAN 20 máy' (và thanh thiếu khe khi có missing).
     - Kiểm box: Box 2 hiện 17 ô 🔌 với nhãn bo (không còn 'missing' ở 17 ô đó), viền/nền vàng cam, ST_WHY.usb_only mới, tóm tắt '🔌 17 bo đang cắm qua USB (chưa có mạng) — đã mở LAN xong… · 3 khe trống'.
     - Cảnh báo trùng tên: '⚠ Có 2 box cùng tên « Box 3 »'.
  2. Như ca 1 nhưng box2 ready_to_switch=False, armed_n=5 → banner 'đang tự mở LAN 5/17 bo (thường 10–20 giây)… chưa cần bấm gì' + tóm tắt 'đang mở LAN 5/17…'.
  3. Máy chủ cũ (không có boxes): mixed usb_n=17 → banner 'Có 17 bo đang cắm qua USB'; mixed usb_n=2 → giữ hành vi cũ (onLan: 'Box chạy LAN đủ 20 máy', không báo 'Có 2 bo đang cắm qua USB').
  4. chkBox: RL_BOXCHK[node] từ 🔄 Quét lại có box1 tên 'Box 3' mang 20 bo → box3 (cùng tên 'Box 3', khác id) KHÔNG lấy nhầm 20 bo đó.
  5. Không còn chuỗi 'nút nguồn/OTG' trong index.html; escape XSS khi name / label chứa '<img src=x onerror=window.__xss=1>'.
  Chỉ dùng serial giả, IP tài liệu (192.0.2.x / 198.51.100.x / 203.0.113.x), tên máy chủ giả; không gọi ra ngoài.
  python winpc/tests/web/test_web_box_moi_86.py [blueroblox-site/index.html]
"""
import json
import os
import re
import sys
import types
from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
_VM = os.path.join(HERE, "test_web_vm.py")
_src = open(_VM, encoding="utf-8").read()
T = types.ModuleType("test_web_vm_lib")
T.__file__ = _VM
exec(compile(_src[:_src.index("\ndef main():")], _VM, "exec"), T.__dict__)

HTML = sys.argv[1] if len(sys.argv) > 1 else T.HTML
NODE_ID = "real-demo-01"
NODE_NAME = "MayChu-Demo-01"
NODE_BASE = "https://real-demo-01.cloudblue.vn"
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


def make_lan_devices(count=20, box_id="box1", prefix="S10-B1"):
    devs = []
    for i in range(1, count + 1):
        devs.append({
            "id": f"dev-b1-{i:02d}",
            "model_id": "s10",
            "label": f"{prefix} #{i:02d}",
            "node": NODE_ID,
            "serial": f"FAKEB1SR{i:02d}",
            "status": "ready",
            "phone_id": None,
            "online": True,
            "last_seen": T.iso(-10),
            "battery": 88,
            "info": json.dumps({
                "box": box_id,
                "slot": i,
                "slot_state": "ok",
                "slot_src": "usb",
                "lan_ip": f"192.0.2.{10 + i}",
            }),
        })
    return devs


def make_live_slots(count, prefix_sr, prefix_lbl, st="usb_only", via="usb"):
    out = {}
    for i in range(1, count + 1):
        out[str(i)] = {
            "sr": f"{prefix_sr}{i:02d}",
            "label": f"{prefix_lbl} #{i:02d}",
            "st": st,
            "via": via,
        }
    return out


def make_real_adm(devices):
    return {
        "name": "BlueReal",
        "on": True,
        "max_days": 90,
        "models": [
            {
                "id": "s10", "name": "Galaxy S10 Demo", "android": "12",
                "ram": 8, "cpu": 8, "res": "1080x2280",
                "price_day": 8000, "active": True, "sort": 1,
                "stock": len(devices), "devices": len(devices),
            },
        ],
        "devices": devices,
        "seen": [],
    }


def open_real_box(br, html, real_boxes, devices, auto_payload, chk_payload=None, prompt_reply=None):
    """Mở Admin › 📱 Máy thật › 📦 Box & kết nối với dữ liệu giả, không gọi mạng thật."""
    adm_real = make_real_adm(devices)
    state = {
        "auto": auto_payload,
        "chk": chk_payload,
        "auto_hits": 0,
        "chk_hits": 0,
        "dialogs": [],
    }
    ctx = br.new_context(
        viewport={"width": 1600, "height": 1000},
        locale="vi-VN",
        timezone_id="Asia/Ho_Chi_Minh",
    )
    init = {
        "admin": True,
        "db": {
            "settings": [{"id": 1, "data": {"real_boxes": real_boxes}}],
            "product_list": [],
            "products": [],
            "cloud_phones": [],
            "pc_machines": [],
            "cloud_nodes": [
                {
                    "id": NODE_ID,
                    "name": NODE_NAME,
                    "engine": "none",
                    "metrics": {"base": NODE_BASE, "lan_ip": "198.51.100.10"},
                }
            ],
        },
    }
    hook = """(() => {
      const _origNow = Date.now.bind(Date);
      window.__nowShift = 0;
      Date.now = () => _origNow() + (window.__nowShift || 0);
      window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
        realphone_catalog: () => ({ name: 'BlueReal', on: true, max_days: 90, models: [] }),
        admin_real_state: () => JSON.parse(JSON.stringify(%s)),
        admin_real_revenue: () => ({ today: 0, today_orders: 0, month: 0, month_orders: 0, prev: 0, total: 0, paid_orders: 0, by_model: [], by_device: [], recent: [] }),
        admin_real_gsf_list: () => [],
      });
    })();""" % json.dumps(adm_real)
    ctx.add_init_script(
        "window.__FAKE_INIT = %s; window.__VM = %s; %s %s "
        "try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); localStorage.setItem('adm_sub_real', 'box'); } catch (e) {}"
        % (json.dumps(init), json.dumps(T.vm_data()), T.HOOK, hook)
    )
    page = ctx.new_page()
    fake_js = open(T.FAKE, encoding="utf-8").read()
    errors = []
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e).splitlines()[0][:300]))
    page.on("console", lambda m: errors.append("console: " + m.text[:300]) if m.type == "error" and "Failed to load resource" not in m.text else None)
    if prompt_reply is None:
        page.on("dialog", lambda d: (errors.append("DIALOG: " + d.message), d.dismiss()))
    else:
        page.on("dialog", lambda d: (state["dialogs"].append(d.message), d.accept(prompt_reply)))

    def on_route(route):
        u = route.request.url
        if u in (T.ORIGIN + "/admin", T.ORIGIN + "/"):
            return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        if "supabase-js" in u:
            return route.fulfill(status=200, content_type="application/javascript", body=fake_js)
        if "/cpapi/admin/real-box-auto" in u:
            state["auto_hits"] += 1
            return route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(state["auto"]),
            )
        if "/cpapi/admin/real-box-check" in u:
            state["chk_hits"] += 1
            body = state["chk"] if state["chk"] is not None else {"ok": True, "summary": "xong", "boxes": []}
            return route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(body),
            )
        return route.fulfill(status=204, body="")

    page.route("**/*", on_route)
    page.goto(T.ORIGIN + "/admin", wait_until="load")
    page.wait_for_timeout(1600)

    # Cài spy cho toast để đếm số lần thông báo chuyển LAN
    page.evaluate("""() => {
      window.__toasts = [];
      if (typeof toast === 'function' && !toast.__spied) {
        const _orig = toast;
        window.toast = function(t, err) {
          window.__toasts.push({ text: String(t || ''), err: !!err });
          return _orig.apply(this, arguments);
        };
        window.toast.__spied = true;
        toast = window.toast;
      }
    }""")

    # Mở tab Máy thật (admLoad sẽ gọi rlAutoPollOnce -> GET real-box-auto)
    page.evaluate("""() => {
      const b = document.querySelector('#adm-tabs button[data-tab="real"]');
      if (b) b.click();
    }""")
    page.wait_for_timeout(900)

    # Nạp lại admLoad 1 lần sau khi RL_AUTO.byNode đã nhận phản hồi để boxHtml vẽ theo dữ liệu sống
    page.evaluate("""() => {
      const b = document.querySelector('#adm-tabs button[data-tab="real"]');
      if (b) b.click();
    }""")
    page.wait_for_timeout(800)

    # Đảm bảo đang ở subtab 📦 Box & kết nối
    page.evaluate("""() => {
      const b = document.querySelector('#rla-subtabs button[data-rlsub="box"]');
      if (b) b.click();
    }""")
    page.wait_for_timeout(400)
    return ctx, page, state, errors


def trigger_auto_poll(page, shift_ms=0):
    """Đổi subtab price -> box để kích rlAutoPollOnce() ngay lập tức (có thể tua Date.now)."""
    if shift_ms:
        page.evaluate(f"() => {{ window.__nowShift = (window.__nowShift || 0) + {int(shift_ms)}; }}")
    page.evaluate("""() => {
      const p = document.querySelector('#rla-subtabs button[data-rlsub="price"]');
      if (p) p.click();
    }""")
    page.wait_for_timeout(120)
    page.evaluate("""() => {
      const b = document.querySelector('#rla-subtabs button[data-rlsub="box"]');
      if (b) b.click();
    }""")
    page.wait_for_timeout(700)


def inspect_box_ui(page):
    return page.evaluate("""() => {
      const ban = document.querySelector('#rl-box-auto-banner');
      const panel = document.querySelector('#rl-box-panel');
      const bars = ban ? [...ban.querySelectorAll('.rl-auto-bar')].map(el => ({
        cls: el.className,
        text: el.innerText.replace(/\\s+/g, ' ').trim(),
        noi18n: el.hasAttribute('data-noi18n')
      })) : [];
      const dupHints = panel ? [...panel.querySelectorAll(':scope > .hint')].map(el => el.innerText.replace(/\\s+/g, ' ').trim()) : [];
      const cards = panel ? [...panel.querySelectorAll(':scope > div[style*="border-radius:10px"]')].map(card => {
        const hdr = card.querySelector(':scope > div');
        const grid = card.querySelector('div[style*="display:grid"]');
        const cells = grid ? [...grid.children].map(c => ({
          text: c.innerText.replace(/\\s+/g, ' ').trim(),
          title: c.getAttribute('title') || '',
          style: c.getAttribute('style') || ''
        })) : [];
        return {
          header: hdr ? hdr.innerText.replace(/\\s+/g, ' ').trim() : '',
          cells
        };
      }) : [];
      return {
        bannerText: ban ? ban.innerText.replace(/\\s+/g, ' ').trim() : '',
        bars,
        dupHints,
        cards,
        bannerImgs: ban ? ban.querySelectorAll('img').length : 0,
        panelImgs: panel ? panel.querySelectorAll('img').length : 0,
        xss: !!window.__xss
      };
    }""")


def main():
    html = open(HTML, encoding="utf-8").read()
    chrome = find_chrome()
    launch_kw = {"args": ["--no-sandbox"]}
    if chrome:
        launch_kw["executable_path"] = chrome

    print("1. Kiểm tĩnh index.html (Ca 5a + các chuỗi giữ tương thích)")
    ck("Không còn chuỗi 'nút nguồn/OTG' trong blueroblox-site/index.html",
       "nút nguồn/OTG" not in html)
    ck("Giữ r.mode === 'none' và '(thường 10–20 giây)' và fallback '🔄 Box đang chuyển chế độ'",
       'r.mode === "none"' in html
       and "(thường 10–20 giây)" in html
       and "🔄 Box đang chuyển chế độ" in html)

    boxes_cfg = [
        {"id": "box1", "name": "Box 3", "node": NODE_ID, "slots": 20, "map": {}},
        {"id": "box2", "name": "Box 2", "node": NODE_ID, "slots": 20, "map": {}},
        {"id": "box3", "name": "Box 3", "node": NODE_ID, "slots": 20, "map": {}},
    ]
    devs_b1 = make_lan_devices(20, box_id="box1", prefix="S10-B1")
    slots_b1 = make_live_slots(20, "FAKEB1SR", "S10-B1", st="ok", via="lan")
    slots_b2 = make_live_slots(17, "FAKEB2SR", "S10-B2", st="usb_only", via="usb")

    with sync_playwright() as pw:
        br = pw.chromium.launch(**launch_kw)

        # ---------------- Ca 1: 3 box (trùng tên Box 3), box2 USB ready_to_switch=True + box1 LAN 20
        print("2. Ca 1: Box 2 USB ready_to_switch=true + Box 1 LAN 20 + 2 box cùng tên 'Box 3'")
        auto_c1 = {
            "bver": "27/12r1",
            "mode": "mixed",
            "usb_n": 17,
            "lan_n": 20,
            "armed_n": 17,
            "want_n": 17,
            "ready_to_switch": False,
            "missing": [],
            "age": 2,
            "boxes": [
                {
                    "id": "box1", "name": "Box 3", "slots_n": 20,
                    "usb_n": 0, "lan_n": 20, "off_n": 0,
                    "want_n": 20, "armed_n": 20, "need": [],
                    "mode": "lan", "ready_to_switch": False,
                    "slots": slots_b1,
                },
                {
                    "id": "box2", "name": "Box 2", "slots_n": 20,
                    "usb_n": 17, "lan_n": 0, "off_n": 0,
                    "want_n": 17, "armed_n": 17, "need": [],
                    "mode": "usb", "ready_to_switch": True,
                    "slots": slots_b2,
                },
                {
                    "id": "box3", "name": "Box 3", "slots_n": 20,
                    "usb_n": 0, "lan_n": 0, "off_n": 0,
                    "want_n": 0, "armed_n": 0, "need": [],
                    "mode": "none", "ready_to_switch": False,
                    "slots": {},
                },
            ],
        }
        ctx, page, st1, errs1 = open_real_box(br, html, boxes_cfg, devs_b1, auto_c1)
        ui1 = inspect_box_ui(page)

        ck("Ca 1a: Banner có 2 thanh: Box 2 (ok, Đã mở LAN xong 17/17, nút nguồn của Box 2) + 'Các box khác chạy LAN 20 máy'",
           len(ui1["bars"]) == 2
           and "ok" in ui1["bars"][0]["cls"] and ui1["bars"][0]["noi18n"]
           and "Box 2" in ui1["bars"][0]["text"]
           and "Đã mở LAN xong 17/17 bo" in ui1["bars"][0]["text"]
           and "cắm dây LAN vào Box 2" in ui1["bars"][0]["text"]
           and "nút nguồn của Box 2" in ui1["bars"][0]["text"]
           and "Bo chưa có mạng đang tạm ngừng bán, có mạng là tự mở bán lại" in ui1["bars"][0]["text"]
           and "ok" in ui1["bars"][1]["cls"]
           and "Các box khác chạy LAN 20 máy" in ui1["bars"][1]["text"],
           ui1["bars"])

        ck("Ca 1b: Cảnh báo trùng tên '⚠ Có 2 box cùng tên « Box 3 »' hiển thị trước danh sách box",
           any("⚠ Có 2 box cùng tên « Box 3 »" in h and "✏️ Sửa box / gán khe" in h for h in ui1["dupHints"]),
           ui1["dupHints"])

        b2 = ui1["cards"][1] if len(ui1["cards"]) >= 2 else None
        usb_cells = b2["cells"][:17] if b2 else []
        empty_cells = b2["cells"][17:] if b2 else []
        ck("Ca 1c: Box 2 trong Kiểm box: 17 ô có 🔌, nhãn bo, màu vàng cam, ST_WHY.usb_only mới, KHÔNG còn 'missing'",
           b2 is not None and len(b2["cells"]) == 20
           and all("🔌" in c["text"] and "S10-B2 #" in c["text"] and "missing" not in c["text"].lower()
                   and "rgba(217,119,6,.45)" in c["style"] and "rgba(217,119,6,.10)" in c["style"]
                   and "Box đang ở chế độ USB — chưa có mạng: cắm dây LAN vào box rồi bấm ĐÚP thật nhanh nút nguồn box (2 lần liền)" in c["title"]
                   for c in usb_cells)
           and all("⚠" in c["text"] and "missing" in c["text"].lower() for c in empty_cells),
           (usb_cells[:2], empty_cells[:1]))

        ck("Ca 1d: Tóm tắt Box 2 có '🔌 17 bo đang cắm qua USB (chưa có mạng)', 'đã mở LAN xong', '3 khe trống', 'theo máy chủ 2s trước'",
           b2 is not None
           and "🔌 17 bo đang cắm qua USB (chưa có mạng)" in b2["header"]
           and "đã mở LAN xong, cắm dây LAN rồi bấm ĐÚP nút nguồn box để về LAN" in b2["header"]
           and "3 khe trống" in b2["header"]
           and "theo máy chủ 2s trước" in b2["header"],
           b2["header"] if b2 else None)

        # Sub-case: LAN có khe thiếu song song với Box 2 đang USB
        auto_c1_miss = json.loads(json.dumps(auto_c1))
        auto_c1_miss["missing"] = [{"slot": 4}, {"slot": 9}]
        auto_c1_miss["boxes"][0]["slots"]["4"]["st"] = "missing"
        auto_c1_miss["boxes"][0]["slots"]["9"]["st"] = "missing"
        st1["auto"] = auto_c1_miss
        page.evaluate("""() => {
          const b = document.querySelector('#adm-tabs button[data-tab="real"]');
          if (b) b.click();
        }""")
        page.wait_for_timeout(600)
        # Buộc rlAutoPollOnce lấy lại dữ liệu mới bằng cách đổi subtab → all rồi box hoặc gọi reload: dùng mở context gọn
        ctx.close()
        ctx_m, page_m, _, errs_m = open_real_box(br, html, boxes_cfg, devs_b1, auto_c1_miss)
        ui1m = inspect_box_ui(page_m)
        ck("Ca 1e: Box 2 USB + Box 3 (LAN) thiếu khe 4, 9 → thanh thứ 2 báo '⚠️ Box 3: khe 4, 9 không thấy trên LAN … nút nguồn của Box 3'",
           len(ui1m["bars"]) == 2
           and "Box 2" in ui1m["bars"][0]["text"]
           and "bad" in ui1m["bars"][1]["cls"]
           and "⚠️ Box 3: khe 4, 9 không thấy trên LAN" in ui1m["bars"][1]["text"]
           and "nút nguồn của Box 3" in ui1m["bars"][1]["text"],
           ui1m["bars"])
        ck("Ca 1: không lỗi JS", not errs1 and not errs_m, (errs1, errs_m))
        ctx_m.close()

        # ---------------- Ca 2: Box 2 USB chưa ready (armed_n=5/17)
        print("3. Ca 2: Box 2 USB ready_to_switch=false, armed_n=5/17")
        auto_c2 = json.loads(json.dumps(auto_c1))
        auto_c2["armed_n"] = 5
        auto_c2["boxes"][1]["ready_to_switch"] = False
        auto_c2["boxes"][1]["armed_n"] = 5
        ctx2, page2, _, errs2 = open_real_box(br, html, boxes_cfg, devs_b1, auto_c2)
        ui2 = inspect_box_ui(page2)
        b2_2 = ui2["cards"][1] if len(ui2["cards"]) >= 2 else None
        ck("Ca 2a: Banner Box 2 là warn với 'đang tự mở LAN 5/17 bo (thường 10–20 giây)… chưa cần bấm gì'",
           len(ui2["bars"]) == 2
           and "warn" in ui2["bars"][0]["cls"] and ui2["bars"][0]["noi18n"]
           and "Box 2" in ui2["bars"][0]["text"]
           and "Thấy 17 bo cắm qua USB (chưa có mạng)" in ui2["bars"][0]["text"]
           and "đang tự mở LAN 5/17 bo (thường 10–20 giây)… chưa cần bấm gì" in ui2["bars"][0]["text"],
           ui2["bars"])
        ck("Ca 2b: Tóm tắt Box 2 có 'đang mở LAN 5/17…' và '3 khe trống'",
           b2_2 is not None
           and "🔌 17 bo đang cắm qua USB (chưa có mạng) — đang mở LAN 5/17… · 3 khe trống" in b2_2["header"],
           b2_2["header"] if b2_2 else None)
        ck("Ca 2: không lỗi JS", not errs2, errs2)
        ctx2.close()

        # ---------------- Ca 3: Máy chủ cũ (không có boxes), mixed usb_n=17 và mixed usb_n=2
        print("4. Ca 3: Máy chủ cũ (không có boxes), mixed usb_n=17 và mixed usb_n=2")
        auto_old_17 = {
            "mode": "mixed", "usb_n": 17, "lan_n": 20,
            "armed_n": 9, "want_n": 17, "ready_to_switch": False,
            "missing": [], "age": 3,
        }
        ctx3a, page3a, _, errs3a = open_real_box(br, html, boxes_cfg, devs_b1, auto_old_17)
        ui3a = inspect_box_ui(page3a)
        ck("Ca 3a: Máy chủ cũ mixed usb_n=17 → thanh warn 'Có 17 bo đang cắm qua USB… LAN: 20 — đang tự mở LAN 9/17'",
           len(ui3a["bars"]) == 1 and "warn" in ui3a["bars"][0]["cls"]
           and "Có 17 bo đang cắm qua USB (box mới cắm hoặc đang chuyển chế độ) · LAN: 20 — đang tự mở LAN 9/17; mở đủ thì bấm ĐÚP thật nhanh nút nguồn của box đó để về LAN" in ui3a["bars"][0]["text"],
           ui3a["bars"])
        ctx3a.close()

        auto_old_2 = {
            "mode": "mixed", "usb_n": 2, "lan_n": 20,
            "armed_n": 0, "want_n": 0, "ready_to_switch": False,
            "missing": [], "age": 3,
        }
        ctx3b, page3b, _, errs3b = open_real_box(br, html, boxes_cfg, devs_b1, auto_old_2)
        ui3b = inspect_box_ui(page3b)
        ck("Ca 3b: Máy chủ cũ mixed usb_n=2 (<3) → giữ hành vi onLan cũ ('✅ Box chạy LAN đủ 20 máy.'), KHÔNG hiện câu 'Có 2 bo đang cắm qua USB'",
           len(ui3b["bars"]) == 1 and "ok" in ui3b["bars"][0]["cls"]
           and "Box chạy LAN đủ 20 máy" in ui3b["bars"][0]["text"]
           and "đang cắm qua USB" not in ui3b["bars"][0]["text"],
           ui3b["bars"])
        ck("Ca 3: không lỗi JS", not errs3a and not errs3b, (errs3a, errs3b))
        ctx3b.close()

        # ---------------- Ca 4: chkBox khi 2 box cùng tên 'Box 3' (box1 có 20 bo, box3 rỗng)
        print("5. Ca 4: chkBox (🔄 Quét lại) — 2 box cùng tên 'Box 3', box3 KHÔNG lấy nhầm 20 bo của box1")
        chk_payload = {
            "ok": True,
            "summary": "Quét xong 1 box",
            "boxes": [
                {
                    "id": "box1",
                    "name": "Box 3",
                    "items": [
                        {
                            "slot": i,
                            "serial": f"FAKECHK1SR{i:02d}",
                            "label": f"ChkBox1 #{i:02d}",
                            "slot_state": "ok",
                            "src": "usb",
                        }
                        for i in range(1, 21)
                    ],
                }
            ],
            "phantom": [],
        }
        auto_lan_only = {
            "bver": "27/12r1", "mode": "lan", "usb_n": 0, "lan_n": 20,
            "armed_n": 0, "want_n": 0, "ready_to_switch": False, "missing": [], "age": 2,
            "boxes": [],
        }
        ctx4, page4, st4, errs4 = open_real_box(br, html, boxes_cfg, [], auto_lan_only, chk_payload=chk_payload)
        # Bấm nút 🔄 Quét lại của box đầu tiên để nạp RL_BOXCHK[NODE_ID]
        page4.click('#rl-box-panel [data-boxscan]')
        page4.wait_for_timeout(900)
        ui4 = inspect_box_ui(page4)
        c_b1 = ui4["cards"][0] if len(ui4["cards"]) >= 3 else None
        c_b3 = ui4["cards"][2] if len(ui4["cards"]) >= 3 else None
        ck("Ca 4a: Đã gọi admin/real-box-check và box1 nhận đủ 20 bo ChkBox1 #01..#20",
           st4["chk_hits"] >= 1 and c_b1 is not None
           and "✅ Đủ 20/20 khe" in c_b1["header"]
           and all("ChkBox1 #" in c["text"] and "✅" in c["text"] for c in c_b1["cells"]),
           (st4["chk_hits"], c_b1["header"] if c_b1 else None))
        ck("Ca 4b: box3 (cùng tên 'Box 3', id='box3') KHÔNG hiện 20 bo của box1",
           c_b3 is not None
           and "⚠ Thiếu/lỗi 20/20 khe" in c_b3["header"]
           and all("ChkBox1 #" not in c["text"] and "missing" in c["text"].lower() for c in c_b3["cells"]),
           (c_b3["header"] if c_b3 else None, c_b3["cells"][:2] if c_b3 else None))
        ck("Ca 4: không lỗi JS", not errs4, errs4)
        ctx4.close()

        # ---------------- Ca 5b: Chống XSS khi name / label / sr chứa <img onerror>
        print("6. Ca 5: Escape XSS trong tên box (banner + cảnh báo trùng tên + thẻ box) và nhãn bo")
        xss_name = '<img src=x onerror=window.__xss=1>BoxX'
        xss_lbl = '<img src=x onerror=window.__xss=2>BoXSS'
        boxes_xss = [
            {"id": "bx_a", "name": xss_name, "node": NODE_ID, "slots": 4, "map": {}},
            {"id": "bx_b", "name": xss_name, "node": NODE_ID, "slots": 4, "map": {}},
        ]
        auto_xss = {
            "bver": "27/12r1",
            "mode": "mixed", "usb_n": 2, "lan_n": 4,
            "armed_n": 2, "want_n": 2, "ready_to_switch": False,
            "missing": [], "age": 1,
            "boxes": [
                {
                    "id": "bx_a", "name": xss_name, "slots_n": 4,
                    "usb_n": 2, "lan_n": 0, "off_n": 0,
                    "want_n": 2, "armed_n": 2, "need": [],
                    "mode": "usb", "ready_to_switch": True,
                    "slots": {
                        "1": {"sr": "FAKEXSS01", "label": xss_lbl, "st": "usb_only", "via": "usb"},
                        "2": {"sr": "FAKEXSS02", "label": "Bo Thuong", "st": "usb_only", "via": "usb"},
                    },
                },
            ],
        }
        ctx5, page5, _, errs5 = open_real_box(br, html, boxes_xss, [], auto_xss)
        ui5 = inspect_box_ui(page5)
        ck("Ca 5b: XSS trong name / label bị escape, không có thẻ <img>, không chạy mã window.__xss",
           not ui5["xss"] and ui5["bannerImgs"] == 0 and ui5["panelImgs"] == 0
           and xss_name in ui5["bannerText"]
           and any(xss_name in h for h in ui5["dupHints"])
           and len(ui5["cards"]) == 2
           and xss_lbl in ui5["cards"][0]["cells"][0]["text"],
           (ui5["xss"], ui5["bannerImgs"], ui5["panelImgs"], ui5["bannerText"][:180], ui5["dupHints"]))
        ck("Ca 5: không lỗi JS", not errs5, errs5)
        ctx5.close()

        # ---------------- Ca 6: Tự tạo box từ _new (17 bo -> Box 4) + vòng sau thêm 3 bo nối vào box vừa tạo
        print("7. Ca 6: Tự tạo box từ _new (17 bo) + vòng sau nối thêm 3 bo, không tạo box thứ 4")
        boxes_2 = [
            {"id": "box1", "name": "Box 3", "node": NODE_ID, "slots": 20, "map": {}},
            {"id": "box2", "name": "Box 2", "node": NODE_ID, "slots": 20, "map": {}},
        ]
        hint17 = [f"FAKENEW{i:02d}" for i in range(1, 18)]
        auto_new17 = {
            "bver": "27/12r1",
            "mode": "mixed", "usb_n": 17, "lan_n": 20,
            "armed_n": 17, "want_n": 17, "ready_to_switch": False,
            "missing": [], "age": 1,
            "boxes": [
                {
                    "id": "box1", "name": "Box 3", "slots_n": 20,
                    "usb_n": 0, "lan_n": 20, "off_n": 0,
                    "want_n": 20, "armed_n": 20, "need": [],
                    "mode": "lan", "ready_to_switch": False,
                    "slots": slots_b1,
                },
                {
                    "id": "_new", "name": "Box mới", "auto": True, "slots_n": 20,
                    "members_hint": hint17,
                    "usb_n": 17, "lan_n": 0, "off_n": 0,
                    "want_n": 17, "armed_n": 17, "need": [],
                    "mode": "usb", "ready_to_switch": True,
                    "slots": make_live_slots(17, "FAKENEW", "NewBo", st="usb_only", via="usb"),
                },
            ],
        }
        ctx6, page6, st6, errs6 = open_real_box(br, html, boxes_2, devs_b1, auto_new17)
        saved6a = page6.evaluate("""() => {
          const ups = window.__FAKE.calls.filter(c => c.kind === 'from' && c.table === 'settings' && c.op === 'update');
          return { n: ups.length, boxes: (SITE && SITE.real_boxes) || [] };
        }""")
        ck("Ca 6a: Sau 1 vòng poll gọi saveSettings tạo box thứ 3 tên 'Box 4' có 17 members và auto_t",
           saved6a["n"] == 1 and len(saved6a["boxes"]) == 3
           and saved6a["boxes"][2]["id"] == "box3"
           and saved6a["boxes"][2]["name"] == "Box 4"
           and saved6a["boxes"][2]["node"] == NODE_ID
           and saved6a["boxes"][2]["members"] == hint17
           and isinstance(saved6a["boxes"][2].get("auto_t"), (int, float)) and saved6a["boxes"][2]["auto_t"] > 0,
           saved6a)

        # Vòng sau (tua > 30s) _new có thêm 3 bo mới -> nối vào box vừa tạo (box3), KHÔNG tạo box thứ 4
        hint3 = ["FAKENEW18", "FAKENEW19", "FAKENEW20"]
        auto_new3 = json.loads(json.dumps(auto_new17))
        auto_new3["boxes"][1]["members_hint"] = hint3
        auto_new3["boxes"][1]["usb_n"] = 3
        auto_new3["boxes"][1]["slots"] = {
            "1": {"sr": "FAKENEW18", "label": "NewBo #18", "st": "usb_only", "via": "usb"},
            "2": {"sr": "FAKENEW19", "label": "NewBo #19", "st": "usb_only", "via": "usb"},
            "3": {"sr": "FAKENEW20", "label": "NewBo #20", "st": "usb_only", "via": "usb"},
        }
        st6["auto"] = auto_new3
        trigger_auto_poll(page6, shift_ms=35000)
        saved6b = page6.evaluate("""() => {
          const ups = window.__FAKE.calls.filter(c => c.kind === 'from' && c.table === 'settings' && c.op === 'update');
          return { n: ups.length, boxes: (SITE && SITE.real_boxes) || [] };
        }""")
        ck("Ca 6b: Vòng sau thêm 3 bo nối vào box3 (đủ 20 members), KHÔNG tạo box thứ 4",
           saved6b["n"] == 2 and len(saved6b["boxes"]) == 3
           and len(saved6b["boxes"][2]["members"]) == 20
           and saved6b["boxes"][2]["members"][-3:] == hint3,
           saved6b)
        ck("Ca 6: không lỗi JS", not errs6, errs6)
        ctx6.close()

        # ---------------- Ca 7: _new chỉ có 2 bo -> không tự tạo, hiện nút ➕ Thêm vào box… + bấm thêm vào Box 2
        print("8. Ca 7: _new chỉ có 2 bo -> không tự tạo, có nút '➕ Thêm vào box…'")
        auto_new2 = {
            "bver": "27/12r1",
            "mode": "mixed", "usb_n": 2, "lan_n": 20,
            "armed_n": 2, "want_n": 2, "ready_to_switch": False,
            "missing": [], "age": 1,
            "boxes": [
                {
                    "id": "box1", "name": "Box 3", "slots_n": 20,
                    "usb_n": 0, "lan_n": 20, "off_n": 0,
                    "want_n": 20, "armed_n": 20, "need": [],
                    "mode": "lan", "ready_to_switch": False,
                    "slots": slots_b1,
                },
                {
                    "id": "_new", "name": "Box mới", "auto": True, "slots_n": 20,
                    "members_hint": ["FAKE2SR01", "FAKE2SR02"],
                    "usb_n": 2, "lan_n": 0, "off_n": 0,
                    "want_n": 2, "armed_n": 2, "need": [],
                    "mode": "usb", "ready_to_switch": False,
                    "slots": {
                        "1": {"sr": "FAKE2SR01", "label": "Le #01", "st": "usb_only", "via": "usb"},
                        "2": {"sr": "FAKE2SR02", "label": "Le #02", "st": "usb_only", "via": "usb"},
                    },
                },
            ],
        }
        ctx7, page7, st7, errs7 = open_real_box(br, html, boxes_2, devs_b1, auto_new2, prompt_reply="Box 2")
        st7_chk = page7.evaluate("""() => {
          const ups = window.__FAKE.calls.filter(c => c.kind === 'from' && c.table === 'settings' && c.op === 'update');
          const card = document.querySelector('#rl-box-panel [data-newbox-card]');
          const btn = document.querySelector('#rl-box-panel [data-newboxadd]');
          return {
            ups: ups.length,
            nBoxes: (SITE && SITE.real_boxes || []).length,
            cardText: card ? card.innerText.replace(/\\s+/g, ' ').trim() : '',
            btnText: btn ? btn.innerText.trim() : '',
          };
        }""")
        ck("Ca 7a: _new 2 bo KHÔNG tự tạo box, hiện thẻ '📦 Box mới (chưa thuộc box nào) · 2 bo' và nút '➕ Thêm vào box…'",
           st7_chk["ups"] == 0 and st7_chk["nBoxes"] == 2
           and "📦 Box mới (chưa thuộc box nào) · 2 bo" in st7_chk["cardText"]
           and "➕ Thêm vào box…" in st7_chk["btnText"],
           st7_chk)
        page7.click('#rl-box-panel [data-newboxadd]')
        page7.wait_for_timeout(500)
        st7_after = page7.evaluate("() => (SITE && SITE.real_boxes) || []")
        ck("Ca 7b: Bấm '➕ Thêm vào box…' nhập 'Box 2' nối 2 serial vào members của Box 2",
           len(st7_after) == 2 and st7_after[1].get("members") == ["FAKE2SR01", "FAKE2SR02"],
           st7_after)
        ck("Ca 7: không lỗi JS", not errs7, errs7)
        ctx7.close()

        # ---------------- Ca 8: ready_to_switch đổi false -> true gọi toast đúng 1 lần + Box trống
        print("9. Ca 8: ready_to_switch false→true toast đúng 1 lần + Box trống hiện '📭 Chưa có bo nào'")
        auto_rdy0 = json.loads(json.dumps(auto_c1))
        auto_rdy0["boxes"][1]["ready_to_switch"] = False
        auto_rdy0["boxes"][1]["armed_n"] = 10
        ctx8, page8, st8, errs8 = open_real_box(br, html, boxes_cfg, devs_b1, auto_rdy0)
        ui8 = inspect_box_ui(page8)
        b3_empty = ui8["cards"][2] if len(ui8["cards"]) >= 3 else None
        ck("Ca 8a: Box trống (mode='none', off_n=0, không slot, không members) hiện '📭 Chưa có bo nào (box trống)' và ô màu xám không đỏ",
           b3_empty is not None
           and "📭 Chưa có bo nào (box trống)" in b3_empty["header"]
           and "Thiếu/lỗi" not in b3_empty["header"]
           and len(b3_empty["cells"]) == 20
           and all("rgba(220,38,38" not in c["style"] and "rgba(148,163,184" in c["style"] for c in b3_empty["cells"]),
           (b3_empty["header"] if b3_empty else None, b3_empty["cells"][:1] if b3_empty else None))

        page8.evaluate("() => { window.__toasts = []; }")
        # Poll 2: đổi ready_to_switch false -> true
        auto_rdy1 = json.loads(json.dumps(auto_c1))
        auto_rdy1["boxes"][1]["ready_to_switch"] = True
        st8["auto"] = auto_rdy1
        trigger_auto_poll(page8)
        t_after_1 = page8.evaluate("() => window.__toasts.map(x => x.text)")
        # Poll 3: giữ nguyên ready_to_switch = true -> không gọi toast lại
        trigger_auto_poll(page8)
        t_after_2 = page8.evaluate("() => window.__toasts.map(x => x.text)")
        want_toast = "✅ Box 2: đã mở LAN xong — giờ có thể cắm dây LAN vào Box 2 rồi bấm ĐÚP thật nhanh nút nguồn box (2 lần liền) để chuyển sang LAN."
        ck("Ca 8b: Box 2 đổi ready_to_switch false→true gọi toast đúng 1 lần (vòng sau vẫn true không báo lại)",
           t_after_1.count(want_toast) == 1 and t_after_2.count(want_toast) == 1,
           (t_after_1, t_after_2))
        ck("Ca 8: không lỗi JS", not errs8, errs8)
        ctx8.close()

        # ---------------- Ca 9 (27/12r1b): bảng Kiểm box tự vẽ lại khi số liệu sống đổi + bo 🔌 không tính là lỗi
        print("10. Ca 9: Kiểm box tự vẽ lại theo vòng hỏi 10 s (không bấm gì) + tóm tắt dự phòng không đếm bo 🔌 là lỗi")
        ctx9, page9, st9, errs9 = open_real_box(br, html, boxes_cfg, devs_b1, auto_rdy0)
        h0 = (inspect_box_ui(page9)["cards"] or [{}, {}])[1].get("header", "")
        st9["auto"] = json.loads(json.dumps(auto_c1))
        page9.wait_for_timeout(11000)          # chờ đúng vòng hỏi setInterval 10 s, KHÔNG bấm tab
        h1 = (inspect_box_ui(page9)["cards"] or [{}, {}])[1].get("header", "")
        ck("Ca 9a: Box 2 đổi 'đang mở LAN 10/17…' → 'đã mở LAN xong' ngay sau vòng hỏi, không cần tải lại trang",
           "đang mở LAN 10/17" in h0 and "đã mở LAN xong" in h1, (h0, h1))
        n_draw = page9.evaluate("""() => { window.__drawN = 0; const p = document.getElementById('rl-box-panel'); if (p) new MutationObserver(() => { window.__drawN++; }).observe(p, { childList: true }); return 1; }""")
        page9.wait_for_timeout(10500)          # số liệu y nguyên → không vẽ lại thừa
        n_draw = page9.evaluate("() => window.__drawN")
        ck("Ca 9b: Số liệu không đổi thì KHÔNG vẽ lại bảng (tránh nháy / mất chỗ đang xem)", n_draw == 0, n_draw)
        ck("Ca 9: không lỗi JS", not errs9, errs9)
        ctx9.close()

        # Ca 9c: máy chủ cũ (không có boxes) + kết quả Quét lại có 17 bo usb_only → tóm tắt không ghi 'Thiếu/lỗi 20/20'
        chk_usb = {
            "ok": True, "summary": "Quét xong", "phantom": [],
            "boxes": [
                {"id": "box2", "name": "Box 2", "items": [
                    {"slot": i, "serial": f"FAKEUSB2SR{i:02d}", "label": f"UsbBox2 #{i:02d}", "slot_state": "usb_only", "src": "ip"}
                    for i in range(1, 18)
                ]},
            ],
        }
        auto_old = {"mode": "mixed", "usb_n": 17, "lan_n": 20, "armed_n": 17, "want_n": 17,
                    "ready_to_switch": False, "missing": [], "age": 2}
        ctx9c, page9c, st9c, errs9c = open_real_box(br, html, boxes_cfg, devs_b1, auto_old, chk_payload=chk_usb)
        page9c.click('#rl-box-panel [data-boxscan]')
        page9c.wait_for_timeout(900)
        cards9c = inspect_box_ui(page9c)["cards"]
        h9c = cards9c[1]["header"] if len(cards9c) >= 2 else ""
        ck("Ca 9c: Tóm tắt dự phòng Box 2 ghi '🔌 17 bo đang cắm qua USB (chưa có mạng)' + 'Thiếu/lỗi 3/20' (chỉ 3 khe trống), không còn 'Thiếu/lỗi 20/20'",
           "🔌 17 bo đang cắm qua USB (chưa có mạng)" in h9c and "Thiếu/lỗi 3/20" in h9c and "20/20" not in h9c, h9c)
        ck("Ca 9c: không lỗi JS", not errs9c, errs9c)
        ctx9c.close()

        # ---------------- Ca 10 (27/12r1c): danh sách thiếu chung cả máy chủ KHÔNG được tô sang box LAN khác
        print("11. Ca 10: bo tắt/chưa cho phép gỡ lỗi của Box 2 (USB) ở khe 18 không làm Box 3 (LAN) báo thiếu khe 18")
        auto_p = json.loads(json.dumps(auto_c1))
        auto_p["missing"] = [{"slot": 18, "label": "FAKEOFF18"}]
        auto_p["boxes"][1]["off_n"] = 1
        auto_p["boxes"][1]["slots"]["18"] = {"sr": "FAKEOFF18", "label": "", "st": "missing", "via": ""}
        ctx10, page10, st10, errs10 = open_real_box(br, html, boxes_cfg, devs_b1, auto_p)
        ui10 = inspect_box_ui(page10)
        bars10 = [b["text"] for b in ui10["bars"]]
        h10 = ui10["cards"][0]["header"] if ui10["cards"] else ""
        ck("Ca 10a: Banner vẫn '✅ Các box khác chạy LAN 20 máy', KHÔNG có 'Khe 18 không thấy trên LAN'",
           len(bars10) == 2 and "✅ Các box khác chạy LAN 20 máy" in bars10[1] and "18" not in bars10[1], bars10)
        ck("Ca 10b: Kiểm box › Box 3 vẫn '✅ Đủ 20/20 khe' (không bị tô thiếu khe 18)", "✅ Đủ 20/20 khe" in h10, h10)
        ck("Ca 10: không lỗi JS", not errs10, errs10)
        ctx10.close()

        # Ca 10c: máy chủ cũ (không có boxes) chạy LAN, thiếu khe 3 → giữ câu cũ '⚠️ Khe 3 không thấy trên LAN'
        auto_old_lan = {"mode": "lan", "usb_n": 0, "lan_n": 19, "armed_n": 0, "want_n": 0,
                        "ready_to_switch": False, "missing": [{"slot": 3}], "age": 2}
        ctx10c, page10c, _, errs10c = open_real_box(br, html, boxes_cfg, devs_b1, auto_old_lan)
        bars10c = [b["text"] for b in inspect_box_ui(page10c)["bars"]]
        ck("Ca 10c: Máy chủ cũ thiếu khe 3 → '⚠️ Khe 3 không thấy trên LAN → bấm ĐÚP thật nhanh nút nguồn trên box'",
           any("⚠️ Khe 3 không thấy trên LAN → bấm ĐÚP thật nhanh nút nguồn trên box" in t for t in bars10c), bars10c)
        ck("Ca 10c: không lỗi JS", not errs10c, errs10c)
        ctx10c.close()

        br.close()

    print(f"\nTổng kết #86 web: {OK}/{OK + FAIL} đạt" + ("" if not FAIL else f" ({FAIL} lỗi)"))
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
