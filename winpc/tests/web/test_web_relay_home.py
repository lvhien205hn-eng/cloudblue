# -*- coding: utf-8 -*-
"""web-3.50 · 11/12j (#98/#106): bảng Các trung chuyển (VPS + nhà) trong tab 🛰 VPS trung chuyển, hướng dẫn 📖,
   ô Tình trạng dòng nhà (frps/HTTPS/TURN/UDP/DNS/LAN, cert_days, ip_changed_t, boot_t, nat_warn, stale),
   không còn chữ 'win90', nút 🧪 Thử 1 máy chủ, nút ✅ Bật cho tất cả (bấm 2 lần, hạn 6s), ô .rl-en và dòng TCP/UDP.
   Chrome thật (Playwright) + Supabase giả.
   python3 winpc/tests/web/test_web_relay_home.py [blueroblox-site/index.html]"""
import datetime, json, os, sys, time
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
ORIGIN = "https://cloudblue.test"
OK = FAIL = 0
FAKE = open(os.path.join(HERE, "fake_supabase.js"), encoding="utf-8").read()


def iso(sec):
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=sec)).isoformat()


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:900])


NOW = int(time.time())
BASEM = {"cpu_over": 1.8, "cpu_busy_pct": 85, "cpu_busy": False, "ram_over": 1, "ram_busy_pct": 98, "ram_busy": False,
         "disk_busy": False, "disk_busy_pct": 90, "gpu_busy_pct": 85, "vram_busy_pct": 90, "vram_busy": False, "full_pct": 100,
         "cpu_pct": 12, "ram_pct": 30, "ram_used": 32, "running": 2, "cap_ram_full": 112, "cap_cpu_full": 100, "fill_pct": 25,
         "base": "https://s1.cloudblue.vn"}

NODES = [
    {"id": "srv23", "name": "Server 23", "enabled": True, "updated_at": iso(-20), "created_at": iso(-9e5),
     "alloc_cpu": 20, "alloc_ram": 24, "cap_cpu": 100, "cap_ram": 112, "cpu_total": 72, "ram_total": 128, "limit_pct": 90, "phones": 4,
     "metrics": dict(BASEM, relay={"st": "on", "rid": 1, "n": 23, "seen": {"2": {"ok": True, "t": NOW - 60, "u": True, "same": False}}})},
    {"id": "srv54", "name": "Server 54", "enabled": True, "updated_at": iso(-25), "created_at": iso(-8e5),
     "alloc_cpu": 18, "alloc_ram": 20, "cap_cpu": 100, "cap_ram": 112, "cpu_total": 72, "ram_total": 128, "limit_pct": 90, "phones": 3,
     "metrics": dict(BASEM, relay={"st": "on", "rid": 1, "n": 54, "seen": {"2": {"ok": False, "t": NOW - 120, "u": False, "same": False}}})},
    {"id": "srv61", "name": "Server 61", "enabled": True, "updated_at": iso(-18), "created_at": iso(-7.5e5),
     "alloc_cpu": 14, "alloc_ram": 16, "cap_cpu": 100, "cap_ram": 112, "cpu_total": 72, "ram_total": 128, "limit_pct": 90, "phones": 2,
     "metrics": dict(BASEM, relay={"st": "on", "rid": 1, "n": 61, "seen": {"2": {"ok": False, "t": NOW - 50, "u": False, "same": True}}})},
    {"id": "srv60", "name": "Server 60", "enabled": True, "updated_at": iso(-15), "created_at": iso(-7e5),
     "alloc_cpu": 16, "alloc_ram": 18, "cap_cpu": 100, "cap_ram": 112, "cpu_total": 72, "ram_total": 128, "limit_pct": 90, "phones": 2,
     "metrics": dict(BASEM, relay={"st": "on", "rid": 1, "n": 60, "seen": {"2": {"ok": True, "t": NOW - 5 * 3600, "u": True}}})},
    {"id": "srv82", "name": "Server 82", "enabled": True, "updated_at": iso(-30), "created_at": iso(-6e5),
     "alloc_cpu": 10, "alloc_ram": 12, "cap_cpu": 100, "cap_ram": 112, "cpu_total": 72, "ram_total": 128, "limit_pct": 90, "phones": 1,
     "metrics": dict(BASEM, relay={"st": "on", "rid": 1, "n": 82})},
]

DB = {
    "product_list": [], "products": [], "settings": [{"id": 1, "data": {}}],
    "topups": [], "orders": [], "vps_machines": [], "pc_machines": [],
    "cloud_phones": [], "cloud_nodes": NODES,
    "cloudphone_pricing": [{"id": 1, "android_versions": "12", "min_ram": 2, "min_cpu": 2, "max_ram": 16, "max_cpu": 32,
                            "price_ram_gb_day": 300, "price_cpu_day": 350, "min_days": 1, "max_days": 90}],
}

# ip_changed_t = 2026-12-11 08:05 UTC = 15:05 11/12 VN (UTC+7)
IP_CHG_T = int(datetime.datetime(2026, 12, 11, 8, 5, 0, tzinfo=datetime.timezone.utc).timestamp())

RELAYS_INIT = [
    {"id": 1, "label": "VPS #1", "kind": "vps", "host": "r1.cloudblue.vn", "enabled": True, "prio": 100, "nodes": "",
     "https_port": 443, "stat": {"t": NOW - 120, "ok": True, "gb_day": 42.5}, "updated_at": iso(-60)},
    {"id": 2, "label": "h1", "kind": "home", "host": "h1.cloudblue.vn", "enabled": False, "prio": 10, "nodes": "",
     "https_port": 443, "check_req": None,
     "stat": {"t": NOW - 60, "ok": True, "frps": True, "caddy": True, "turn": False,
              "cert_days": 10, "ip_changed_t": IP_CHG_T, "boot_t": NOW - 3600,
              "gb_day": 12.3, "nat_warn": True, "ver": "11/12j",
              "host": "RELAY-TEST-01", "lan": "192.168.1.50", "lan_want": "192.168.1.50", "lan_ok": True, "dns_ok": True,
              "upnp": {"on": True, "igd": True, "ok": True, "n": 228, "want": 228, "conflict": 0, "err": "", "t": NOW - 60}},
     "updated_at": iso(-30)},
]

INIT = """
window.__FAKE_INIT = %s;
window.__RL_GET = { set: true, enabled: true, host: 'r1.cloudblue.vn', port: 7000, has_token: true, has_addr: true, frp_ver: '0.61.1',
                    nodes: [{ id: 'srv23', via: true, relay: { st: 'on', rid: 1, n: 23 } }] };
window.__RL_LIST = %s;
window.__RL_LIST_FAIL = %s;
window.__FAKE_HOOK = {
  admin_stats: () => ({ generated_at: '10:30 11/12/2026', revenue_total: 1, customers: 1, top_products: [] }),
  admin_relay_get: () => window.__RL_GET,
  admin_relay_list: () => window.__RL_LIST_FAIL
    ? { data: null, error: { message: 'Could not find the function public.admin_relay_list' } }
    : JSON.parse(JSON.stringify(window.__RL_LIST)),
  admin_relay_set2: a => {
    const id = Number(a.p_id), p = a.p || {};
    const row = window.__RL_LIST.find(x => Number(x.id) === id);
    if (!row) return { data: null, error: { message: 'RELAY_NOT_FOUND' } };
    if (p.enabled != null) row.enabled = !!p.enabled;
    if (p.prio != null) row.prio = Number(p.prio);
    if (p.nodes != null) row.nodes = String(p.nodes);
    if (p.label != null) row.label = String(p.label);
    return JSON.parse(JSON.stringify(window.__RL_LIST));
  }
};
try { localStorage.setItem('br_lang', 'vi'); } catch (e) {}
"""


def open_relay_tab(pw, html, relays, fail_list=False):
    br = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None, args=["--no-sandbox"])
    ctx = br.new_context(viewport={"width": 1500, "height": 1000}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
    ctx.add_init_script(INIT % (json.dumps({"admin": True, "db": DB}), json.dumps(relays), "true" if fail_list else "false"))
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e).splitlines()[0][:300]))

    def route(r):
        u = r.request.url
        if u.split("#")[0].split("?")[0] in (ORIGIN + "/admin", ORIGIN + "/"):
            return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        if "supabase-js" in u:
            return r.fulfill(status=200, content_type="application/javascript", body=FAKE)
        return r.fulfill(status=204, body="")

    page.route("**/*", route)
    page.goto(ORIGIN + "/admin", wait_until="load")
    page.wait_for_timeout(2200)
    page.evaluate("""() => { const b = document.querySelector("#adm-tabs button[data-tab='cloud']"); if (b && !b.offsetParent) for (const g of document.querySelectorAll('#adm-grp button[data-grp]')) { g.click(); if (b.offsetParent) break; } }""")
    page.click("#adm-tabs button[data-tab='cloud']")
    page.wait_for_timeout(1200)
    page.click('#pane-cloud .subtabs button[data-sub="relay"]')
    page.wait_for_timeout(1000)
    return br, page, errors


def main():
    html = open(HTML, encoding="utf-8").read()
    with sync_playwright() as pw:
        br, page, errors = open_relay_tab(pw, html, RELAYS_INIT, fail_list=False)
        rpc = lambda name: page.evaluate("n => window.__FAKE.calls.filter(c => c.kind === 'rpc' && c.name === n).map(c => c.args)", name)
        clear_rpc = lambda: page.evaluate("() => { window.__FAKE.calls = window.__FAKE.calls.filter(c => c.name !== 'admin_relay_set2'); }")

        print("1. vị trí bảng + dòng nhắc trong hộp 🛠")
        loc = page.evaluate("""() => {
            const tb = document.getElementById('rl-tbody');
            const sub = document.querySelector('.subpane[data-sub="relay"]');
            const dlg = document.getElementById('nmgdlg');
            const card = document.getElementById('rl-card');
            return {
                inRelay: !!(tb && sub && sub.contains(tb)),
                inDlg: !!(tb && dlg && dlg.contains(tb)),
                cardVis: !!(card && !card.hidden),
                dlgText: dlg ? dlg.textContent : '',
                cardText: card ? card.textContent : ''
            };
        }""")
        ck("#rl-tbody nằm trong [data-sub='relay'], không nằm trong #nmgdlg",
           loc["inRelay"] and not loc["inDlg"] and loc["cardVis"], loc)
        ck("hộp 🛠 có dòng nhắc đã dời sang 📱 ĐT đám mây › 🛰 VPS trung chuyển",
           "Bảng Các trung chuyển đã dời sang 📱 ĐT đám mây › 🛰 VPS trung chuyển" in loc["dlgText"], loc["dlgText"][:300])
        ck("không còn chữ 'win90' trong khối trạm nhà (#rl-card)",
           "win90" not in loc["cardText"].lower(), loc["cardText"][:300])

        print("3. ô tình trạng dòng nhà (chip v2 + reach TCP/UDP + bỏ qua same) + dòng VPS")
        st_info = page.evaluate("""() => {
            const r1 = document.querySelector('#rl-tbody tr[data-rlid="1"] td:nth-child(5)');
            const r2 = document.querySelector('#rl-tbody tr[data-rlid="2"] td:nth-child(5)');
            return {
                vTxt: r1 ? r1.innerText.replace(/\\s+/g, ' ').trim() : '',
                vHtml: r1 ? r1.innerHTML : '',
                hTxt: r2 ? r2.innerText.replace(/\\s+/g, ' ').trim() : '',
                hHtml: r2 ? r2.innerHTML : '',
                certWarn: !!(r2 && [...r2.querySelectorAll('.rl-st-warn')].some(e => e.textContent.includes('chứng chỉ còn 10 ngày')))
            };
        }""")
        ck("dòng nhà hiện đủ 6 chip: frps ✓ HTTPS ✓ TURN ✗ UDP 228/228 ✓ DNS ✓ LAN ✓",
           all(k in st_info["hTxt"] for k in ("frps ✓", "HTTPS ✓", "TURN ✗", "UDP 228/228 ✓", "DNS ✓", "LAN ✓")), st_info["hTxt"])
        ck("dòng nhà hiện tên máy trạm RELAY-TEST-01 + khởi động lại lúc",
           "máy trạm RELAY-TEST-01" in st_info["hTxt"] and "khởi động lại lúc" in st_info["hTxt"], st_info["hTxt"])
        ck("cert_days 10 → tô vàng rl-st-warn", st_info["certWarn"], st_info["hHtml"])
        ck("ip_changed_t → hiện giờ 'IP nhà đổi 15:05 11/12'",
           "IP nhà đổi 15:05 11/12" in st_info["hTxt"], st_info["hTxt"])
        ck("nat_warn true → hiện cảnh báo NAT 2 lớp / CGNAT kèm Sửa:",
           "NAT 2 lớp / CGNAT" in st_info["hTxt"] and "xem 📖" in st_info["hTxt"] and "Sửa:" in st_info["hTxt"], st_info["hTxt"])
        ck("dòng tới được: TCP 1/2 · UDP 1/2 máy chủ + bỏ qua same (Server 61), bỏ qua cũ 5g (Server 60), liệt kê Server 54",
           "TCP 1/2" in st_info["hTxt"] and "UDP 1/2 máy chủ" in st_info["hTxt"]
           and "máy cùng mạng trạm: bỏ qua" in st_info["hTxt"]
           and "Server 54" in st_info["hTxt"]
           and "Server 23" not in st_info["hTxt"] and "Server 60" not in st_info["hTxt"] and "Server 61" not in st_info["hTxt"],
           st_info["hTxt"])
        ck("ô tình trạng dòng VPS giữ nguyên (OK + tuổi + GB/ngày)",
           "OK" in st_info["vTxt"] and "2p trước" in st_info["vTxt"] and "42.5 GB/ngày" in st_info["vTxt"]
           and "rl-st-ok" in st_info["vHtml"], st_info["vTxt"])

        # Kiểm tra stat.t cũ 20 phút → "Máy trạm RELAY-TEST-01 không báo 20 phút" + làm mờ chip ✓
        stale_info = page.evaluate("""(nowSec) => {
            window.__RL_LIST[1].stat = Object.assign({}, window.__RL_LIST[1].stat, { t: nowSec - 20 * 60 });
            if (typeof rlListLoad === 'function') return rlListLoad().then(() => {
                const r2 = document.querySelector('#rl-tbody tr[data-rlid="2"] td:nth-child(5)');
                return { txt: r2 ? r2.innerText.replace(/\\s+/g, ' ').trim() : '', staleCls: !!(r2 && r2.querySelector('.rl-stale')) };
            });
            return { txt: '', staleCls: false };
        }""", NOW)
        ck("stat.t cũ 20 phút → 'Máy trạm RELAY-TEST-01 không báo 20 phút' + chip ✓ làm mờ (không có win90)",
           "Máy trạm RELAY-TEST-01 không báo 20 phút" in stale_info["txt"] and stale_info["staleCls"]
           and "win90" not in stale_info["txt"].lower(), stale_info)

        # Kiểm tra không có stat → "máy trạm chưa báo"
        nostat_txt = page.evaluate("""() => {
            window.__RL_LIST[1].stat = null;
            if (typeof rlListLoad === 'function') return rlListLoad().then(() => {
                const r2 = document.querySelector('#rl-tbody tr[data-rlid="2"] td:nth-child(5)');
                return r2 ? r2.innerText.replace(/\\s+/g, ' ').trim() : '';
            });
            return '';
        }""")
        ck("không có stat → 'máy trạm chưa báo (chưa chạy homerelay setup?)' (không có win90)",
           "máy trạm chưa báo (chưa chạy homerelay setup?)" in nostat_txt and "win90" not in nostat_txt.lower(), nostat_txt)

        # Khôi phục stat tươi cho các bài bấm nút
        page.evaluate("""(nowSec) => {
            window.__RL_LIST[1].stat = { t: nowSec - 60, ok: true, frps: true, caddy: true, turn: true, cert_days: 60, gb_day: 5, nat_warn: false, host: 'RELAY-TEST-01', lan_ok: true, dns_ok: true, upnp: { on: true, igd: true, ok: true, n: 228, want: 228 } };
            window.__RL_LIST[1].enabled = false;
            window.__RL_LIST[1].nodes = '';
            if (typeof rlListLoad === 'function') return rlListLoad();
        }""", NOW)
        page.wait_for_timeout(200)

        print("4. nút 🧪 Thử 1 máy chủ")
        has_test1 = page.locator('#rl-tbody tr[data-rlid="2"] .rl-test1').count() > 0
        if has_test1:
            clear_rpc()
            page.fill('#rl-tbody tr[data-rlid="2"] .rl-nodes', "")
            page.click('#rl-tbody tr[data-rlid="2"] .rl-test1')
            page.wait_for_timeout(250)
            ck("nút 🧪 với nodes '' → toast lỗi, không RPC",
               rpc("admin_relay_set2") == [] and "Nhập 1 số máy chủ" in page.inner_text("#toast"),
               (rpc("admin_relay_set2"), page.inner_text("#toast")))

            page.fill('#rl-tbody tr[data-rlid="2"] .rl-nodes', "23,54")
            page.click('#rl-tbody tr[data-rlid="2"] .rl-test1')
            page.wait_for_timeout(250)
            ck("nút 🧪 với nodes '23,54' → toast lỗi, không RPC",
               rpc("admin_relay_set2") == [] and "Nhập 1 số máy chủ" in page.inner_text("#toast"),
               (rpc("admin_relay_set2"), page.inner_text("#toast")))

            page.fill('#rl-tbody tr[data-rlid="2"] .rl-nodes', "23")
            page.click('#rl-tbody tr[data-rlid="2"] .rl-test1')
            page.wait_for_timeout(350)
            c4 = rpc("admin_relay_set2")
            ck("nút 🧪 với nodes '23' → RPC admin_relay_set2(2, {enabled:true, prio:10, nodes:'23'})",
               len(c4) == 1 and c4[0] == {"p_id": 2, "p": {"enabled": True, "prio": 10, "nodes": "23"}}
               and "riêng máy chủ số 23" in page.inner_text("#toast"), c4)
        else:
            ck("nút 🧪 với nodes '' → toast lỗi, không RPC", False, "không thấy .rl-test1")
            ck("nút 🧪 với nodes '23,54' → toast lỗi, không RPC", False, "không thấy .rl-test1")
            ck("nút 🧪 với nodes '23' → RPC admin_relay_set2(2, {enabled:true, prio:10, nodes:'23'})", False, "không thấy .rl-test1")

        print("5. nút ✅ Bật cho tất cả (bấm 2 lần, hạn 6 giây)")
        has_all = page.locator('#rl-tbody tr[data-rlid="2"] .rl-all').count() > 0
        if has_all:
            clear_rpc()
            page.click('#rl-tbody tr[data-rlid="2"] .rl-all')
            page.wait_for_timeout(250)
            btxt1 = page.inner_text('#rl-tbody tr[data-rlid="2"] .rl-all')
            ck("nút ✅ lần 1: không RPC, chữ đổi 'Bấm lần nữa…' + 'mới 1/2 máy chủ nối được'",
               rpc("admin_relay_set2") == [] and "Bấm lần nữa để bật cho TẤT CẢ máy chủ" in btxt1
               and "mới 1/2 máy chủ nối được" in btxt1, btxt1)

            page.click('#rl-tbody tr[data-rlid="2"] .rl-all')
            page.wait_for_timeout(350)
            c5 = rpc("admin_relay_set2")
            ck("nút ✅ lần 2 trong 6s: RPC {enabled:true, prio:10, nodes:''}",
               len(c5) == 1 and c5[0] == {"p_id": 2, "p": {"enabled": True, "prio": 10, "nodes": ""}}, c5)

            clear_rpc()
            page.click('#rl-tbody tr[data-rlid="2"] .rl-all')
            page.wait_for_timeout(200)
            armed_txt = page.inner_text('#rl-tbody tr[data-rlid="2"] .rl-all')
            page.wait_for_timeout(6300)
            reset_txt = page.inner_text('#rl-tbody tr[data-rlid="2"] .rl-all')
            ck("nút ✅ quá 6 giây không bấm lại → trở về như cũ, không RPC",
               "Bấm lần nữa" in armed_txt and reset_txt.strip() == "✅ Bật cho tất cả" and rpc("admin_relay_set2") == [],
               (armed_txt, reset_txt, rpc("admin_relay_set2")))
        else:
            ck("nút ✅ lần 1: không RPC, chữ đổi 'Bấm lần nữa…'", False, "không thấy .rl-all")
            ck("nút ✅ lần 2 trong 6s: RPC {enabled:true, prio:10, nodes:''}", False, "không thấy .rl-all")
            ck("nút ✅ quá 6 giây không bấm lại → trở về như cũ", False, "không thấy .rl-all")

        print("6. ô bật .rl-en (VPS + nhà nodes trống bấm 2 lần)")
        if page.locator('#rl-tbody tr[data-rlid="1"] .rl-en').count() > 0:
            clear_rpc()
            page.click('#rl-tbody tr[data-rlid="1"] .rl-en')
            page.wait_for_timeout(350)
            c6v = rpc("admin_relay_set2")
            ck("ô .rl-en dòng VPS → RPC có {enabled:false, prio:100, nodes:''}",
               len(c6v) == 1 and c6v[0] == {"p_id": 1, "p": {"enabled": False, "prio": 100, "nodes": ""}}, c6v)

            page.evaluate("""() => {
                window.__RL_LIST[1].enabled = false;
                window.__RL_LIST[1].nodes = '';
                if (typeof rlListLoad === 'function') return rlListLoad();
            }""")
            page.wait_for_timeout(250)
            clear_rpc()
            page.click('#rl-tbody tr[data-rlid="2"] .rl-en')
            page.wait_for_timeout(250)
            chk1 = page.is_checked('#rl-tbody tr[data-rlid="2"] .rl-en')
            toast1 = page.inner_text("#toast")
            ck("ô .rl-en dòng nhà nodes '' lần 1 → không RPC, trả ô về chưa tích + cảnh báo",
               rpc("admin_relay_set2") == [] and not chk1 and "Bấm lần nữa để bật cho TẤT CẢ" in toast1,
               (rpc("admin_relay_set2"), chk1, toast1))

            page.click('#rl-tbody tr[data-rlid="2"] .rl-en')
            page.wait_for_timeout(350)
            c6h = rpc("admin_relay_set2")
            ck("ô .rl-en dòng nhà nodes '' lần 2 trong 6s → RPC {enabled:true, prio:10, nodes:''}",
               len(c6h) == 1 and c6h[0] == {"p_id": 2, "p": {"enabled": True, "prio": 10, "nodes": ""}}, c6h)
        else:
            ck("ô .rl-en dòng VPS → RPC có {enabled, prio, nodes:''}", False, "không thấy .rl-en")
            ck("ô .rl-en dòng nhà nodes '' lần 1 → không RPC", False, "không thấy .rl-en")
            ck("ô .rl-en dòng nhà nodes '' lần 2 → có RPC", False, "không thấy .rl-en")

        print("8. khối hướng dẫn 📖 (#rl-guide)")
        g = page.evaluate("""() => {
            const d = document.getElementById('rl-guide');
            return d ? { closed: !d.open, txt: d.textContent } : null;
        }""")
        ck("khối 📖 đóng sẵn, đủ máy trạm nhà, CloudBlueRelay, UPnP, DHCP reservation, Restore on AC power loss, Thay máy trạm (lệnh stop), bảng cổng · KHÔNG có win90 / tên máy thật / lệnh off",
           bool(g) and g["closed"]
           and all(k in g["txt"] for k in ("máy trạm nhà", "C:\\CloudBlueRelay\\homerelay.py", "C:\\CloudBlueRelay\\homerelay.py stop", "UPnP",
                                           "DHCP reservation", "Restore on AC power loss = Power On", "Thay máy trạm",
                                           "7000", "19001", "3478", "40000", "KHÔNG mở", "18001"))
           and "win90" not in g["txt"].lower() and "homerelay.py off" not in g["txt"], g)

        ck("không lỗi JavaScript", not errors, errors)
        br.close()

        print("2. admin_relay_list lỗi → #rl-card ẩn")
        br, page, errors = open_relay_tab(pw, html, RELAYS_INIT, fail_list=True)
        card_state = page.evaluate("""() => {
            const c = document.getElementById('rl-card');
            return { exists: !!c, hidden: c ? !!c.hidden : null };
        }""")
        ck("admin_relay_list lỗi → #rl-card tồn tại và ẩn, không lỗi JS",
           card_state["exists"] and card_state["hidden"] is True and not errors, (card_state, errors))
        br.close()

    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
