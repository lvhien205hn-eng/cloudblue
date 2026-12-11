# -*- coding: utf-8 -*-
"""web-3.50 · 11/12j (#106): hàm thuần rlHomeAlerts(row, nodes, nowMs), gắn vào renderAlerts() (#adm-alert),
   nút 🔎 Kiểm tra lại (admin_relay_check + polling admin_relay_list + song song tối đa 6 máy chủ gọi
   nodeApiJob relaycheck đọc CBPROBE, xử lý chưa có SQL v97, 400 chưa lên 11/12j, 409 đang bận, quá 90s).
   Chrome thật (Playwright) + Supabase giả + cpapi giả.
   python3 winpc/tests/web/test_web_relay_check.py [blueroblox-site/index.html]"""
import datetime, json, os, re, sys, time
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
         "cpu_pct": 10, "ram_pct": 25, "ram_used": 28, "running": 1, "cap_ram_full": 112, "cap_cpu_full": 100, "fill_pct": 20}


def mk_node(num, age_s=-20, base=True, seen=None):
    m = dict(BASEM, relay={"st": "on", "rid": 1, "n": num})
    if base:
        m["base"] = f"https://s{num}.cloudblue.vn"
    if seen is not None:
        m["relay"]["seen"] = seen
    return {
        "id": f"srv{num}", "name": f"Server {num}", "enabled": True,
        "updated_at": iso(age_s), "created_at": iso(-9e5 + num * 100),
        "alloc_cpu": 10, "alloc_ram": 12, "cap_cpu": 100, "cap_ram": 112,
        "cpu_total": 72, "ram_total": 128, "limit_pct": 90, "phones": 1, "metrics": m,
    }


NODES = [
    mk_node(1), mk_node(2), mk_node(3), mk_node(4),
    mk_node(5), mk_node(6), mk_node(7), mk_node(8),
    mk_node(9, age_s=-600),       # mất kết nối > 3p → không gọi
    mk_node(10, base=False),      # không có base → không gọi
]

DB = {
    "product_list": [], "products": [], "settings": [{"id": 1, "data": {}}],
    "topups": [], "orders": [], "vps_machines": [], "pc_machines": [],
    "cloud_phones": [], "cloud_nodes": NODES,
    "cloudphone_pricing": [{"id": 1, "android_versions": "12", "min_ram": 2, "min_cpu": 2, "max_ram": 16, "max_cpu": 32,
                            "price_ram_gb_day": 300, "price_cpu_day": 350, "min_days": 1, "max_days": 90}],
}

CHK_ITEMS_OK = [
    {"k": "svc", "ok": True, "msg": "frps · HTTPS · TURN đang chạy"},
    {"k": "cert", "ok": True, "msg": "còn 88 ngày"},
    {"k": "ip", "ok": True, "msg": "IP công khai ổn định"},
    {"k": "nat", "ok": True, "msg": "không NAT 2 lớp"},
    {"k": "dns", "ok": True, "msg": "DNS khớp IP công khai"},
    {"k": "upnp", "ok": True, "msg": "228/228 cổng UDP"},
    {"k": "lan", "ok": True, "msg": "IP LAN đúng 192.168.1.50"},
    {"k": "dup", "ok": True, "msg": "không trùng máy"},
    {"k": "ver", "ok": True, "msg": "11/12j"},
]

RELAYS_INIT = [
    {"id": 1, "label": "VPS #1", "kind": "vps", "host": "r1.cloudblue.vn", "enabled": True, "prio": 100, "nodes": "",
     "https_port": 443, "stat": {"t": NOW - 60, "ok": True, "gb_day": 10.0}, "updated_at": iso(-60)},
    {"id": 2, "label": "h1", "kind": "home", "host": "h1.cloudblue.vn", "enabled": False, "prio": 10, "nodes": "",
     "https_port": 443, "check_req": None,
     "stat": {"t": NOW - 30, "ok": True, "frps": True, "caddy": True, "turn": True, "cert_days": 88,
              "gb_day": 1.2, "nat_warn": False, "ver": "11/12j", "host": "RELAY-TEST-01",
              "lan": "192.168.1.50", "lan_want": "192.168.1.50", "lan_ok": True, "dns_ok": True,
              "upnp": {"on": True, "igd": True, "ok": True, "n": 228, "want": 228, "conflict": 0, "err": "", "t": NOW - 30}},
     "updated_at": iso(-30)},
]

INIT = """
window.__FAKE_INIT = %s;
window.__RL_LIST = %s;
window.__CHK_MODE = 'ok';      // 'ok' | 'nosql' | 'timeout'
window.__CHK_POLLS = 0;
window.__CHK_REQ_SEC = 0;
window.__CHK_ITEMS = %s;
window.__FAKE_HOOK = {
  admin_stats: () => ({ generated_at: '10:30 11/12/2026', revenue_total: 1, customers: 1, top_products: [] }),
  admin_relay_get: () => ({ set: true, enabled: true, host: 'r1.cloudblue.vn', port: 7000, has_token: true, has_addr: true, frp_ver: '0.72.0', nodes: [] }),
  admin_relay_check: a => {
    if (window.__CHK_MODE === 'nosql') {
      return { data: null, error: { code: 'PGRST202', message: 'Could not find the function public.admin_relay_check(p_id) in the schema cache' } };
    }
    const nowIso = new Date().toISOString();
    window.__CHK_REQ_SEC = Math.floor(Date.parse(nowIso) / 1000);
    window.__CHK_POLLS = 0;
    const row = window.__RL_LIST.find(x => Number(x.id) === Number(a.p_id));
    if (row) row.check_req = nowIso;
    return { id: Number(a.p_id), check_req: nowIso };
  },
  admin_relay_list: () => {
    window.__CHK_POLLS++;
    const row = window.__RL_LIST.find(x => Number(x.id) === 2);
    if (row && window.__CHK_REQ_SEC > 0 && window.__CHK_MODE === 'ok' && window.__CHK_POLLS >= 2) {
      row.stat = Object.assign({}, row.stat, {
        t: Math.floor(Date.now() / 1000),
        chk: { req: window.__CHK_REQ_SEC, t: window.__CHK_REQ_SEC + 2, ok: window.__CHK_ITEMS.every(x => x.ok !== false), items: window.__CHK_ITEMS }
      });
    }
    return JSON.parse(JSON.stringify(window.__RL_LIST));
  }
};
try { localStorage.setItem('br_lang', 'vi'); } catch (e) {}
"""


def main():
    html = open(HTML, encoding="utf-8").read()
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None, args=["--no-sandbox"])
        ctx = br.new_context(viewport={"width": 1500, "height": 1000}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        ctx.add_init_script(INIT % (json.dumps({"admin": True, "db": DB}), json.dumps(RELAYS_INIT), json.dumps(CHK_ITEMS_OK)))
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e).splitlines()[0][:300]))

        cpapi_state = {"mode": "mixed", "active": 0, "max_active": 0, "called": []}

        def route(r):
            u = r.request.url
            if u.split("#")[0].split("?")[0] in (ORIGIN + "/admin", ORIGIN + "/"):
                return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
            if "supabase-js" in u:
                return r.fulfill(status=200, content_type="application/javascript", body=FAKE)
            m = re.match(r"https://s(\d+)\.cloudblue\.vn/cpapi/(.*)", u)
            if m:
                snum = int(m.group(1))
                path = m.group(2)
                if path == "admin/node":
                    body = json.loads(r.request.post_data or "{}")
                    cpapi_state["called"].append((snum, body))
                    cpapi_state["active"] += 1
                    cpapi_state["max_active"] = max(cpapi_state["max_active"], cpapi_state["active"])
                    if cpapi_state["mode"] == "mixed" and snum == 7:
                        cpapi_state["active"] -= 1
                        return r.fulfill(status=400, content_type="application/json", body=json.dumps({"error": "Việc này không làm được"}))
                    if cpapi_state["mode"] == "mixed" and snum == 8:
                        cpapi_state["active"] -= 1
                        return r.fulfill(status=409, content_type="application/json", body=json.dumps({"error": "Máy chủ đang bận"}))
                    return r.fulfill(status=200, content_type="application/json", body=json.dumps({"job": f"rc-{snum}"}))
                if path.startswith("job?id=rc-"):
                    cpapi_state["active"] = max(0, cpapi_state["active"] - 1)
                    if cpapi_state["mode"] == "mixed" and snum == 5:
                        p = {"2": {"tcp": False, "https": False, "udp": False, "fwd": "unknown", "ms": None, "same": True}}
                    elif cpapi_state["mode"] == "mixed" and snum == 6:
                        p = {"2": {"tcp": True, "https": True, "udp": True, "fwd": "closed", "ms": 8.1, "same": False}}
                    else:
                        p = {"2": {"tcp": True, "https": True, "udp": True, "fwd": "open", "ms": 7.2, "same": False}}
                    out = f"Dò h1...\nCBPROBE {json.dumps(p)}"
                    return r.fulfill(status=200, content_type="application/json", body=json.dumps({"state": "done", "out": out}))
            return r.fulfill(status=204, body="")

        page.route("**/*", route)
        page.goto(ORIGIN + "/admin", wait_until="load")
        page.wait_for_timeout(2000)

        print("1. hàm thuần rlHomeAlerts(row, nodes, nowMs) — đủ mọi điều kiện C1")
        unit = page.evaluate("""() => {
            const nowMs = 1797007000 * 1000, now = 1797007000;
            const okStat = {
                t: now - 60, ok: true, frps: true, caddy: true, turn: true, cert_days: 60,
                gb_day: 0.4, nat_warn: false, ver: '11/12j', host: 'RELAY-TEST-01',
                boot_t: now - 3600, lan: '192.168.1.50', lan_want: '192.168.1.50', lan_ok: true, dns_ok: true,
                upnp: { on: true, igd: true, ok: true, n: 228, want: 228, conflict: 0, err: '', t: now - 60 }
            };
            const mkRow = (stPatch, rowPatch) => Object.assign({
                id: 2, kind: 'home', label: 'h1', host: 'h1.cloudblue.vn', enabled: true, check_req: null,
                stat: stPatch === null ? null : Object.assign({}, okStat, stPatch || {})
            }, rowPatch || {});
            const mkN = (id, ok, u, same, ageS) => ({
                id, name: id, metrics: { relay: { seen: { '2': { ok, u, same: !!same, t: now - (ageS || 60) } } } }
            });
            const goodNodes = [mkN('s1', true, true), mkN('s2', true, true), mkN('s3', true, true)];
            const aClean = rlHomeAlerts(mkRow(), goodNodes, nowMs);
            const aNoStat = rlHomeAlerts(mkRow(null), goodNodes, nowMs);
            const aStale = rlHomeAlerts(mkRow({ t: now - 15 * 60 }), goodNodes, nowMs);
            const aFresh9 = rlHomeAlerts(mkRow({ t: now - 9 * 60 }), goodNodes, nowMs);
            const aSvc = rlHomeAlerts(mkRow({ frps: false, turn: false }), goodNodes, nowMs);
            const aUpnpY = rlHomeAlerts(mkRow({ upnp: { on: true, igd: false, ok: false, n: 0, want: 228 } }), goodNodes, nowMs);
            const badUdpNodes = [mkN('s1', true, false), mkN('s2', true, false), mkN('s3', true, true)];
            const aUpnpR = rlHomeAlerts(mkRow({ upnp: { on: true, igd: true, ok: false, n: 100, want: 228 } }), badUdpNodes, nowMs);
            const aUpnpC = rlHomeAlerts(mkRow({ upnp: { on: true, igd: true, ok: false, n: 227, want: 228, conflict: 1, err: '' } }), goodNodes, nowMs);
            const aCertY = rlHomeAlerts(mkRow({ cert_days: 10 }), goodNodes, nowMs);
            const aCertR = rlHomeAlerts(mkRow({ cert_days: 2 }), goodNodes, nowMs);
            const aLan = rlHomeAlerts(mkRow({ lan_ok: false, lan_want: '192.168.1.50', lan: '192.168.1.99' }), goodNodes, nowMs);
            const aMovedY = rlHomeAlerts(mkRow({ moved: { t: now - 120, from: 'RELAY-OLD' } }, { check_req: null }), goodNodes, nowMs);
            const aMovedAck = rlHomeAlerts(mkRow({ moved: { t: now - 120, from: 'RELAY-OLD' } }, { check_req: new Date((now - 60) * 1000).toISOString() }), goodNodes, nowMs);
            const aDup = rlHomeAlerts(mkRow({ dup: { t: now - 30, other: 'RELAY-DUP' } }), goodNodes, nowMs);
            const aNat = rlHomeAlerts(mkRow({ nat_warn: true }), goodNodes, nowMs);
            const aDns = rlHomeAlerts(mkRow({ dns_ok: false }), goodNodes, nowMs);
            const badTcpNodes = [mkN('s1', false, true), mkN('s2', false, true), mkN('s3', true, true), mkN('s4', false, false, true)];
            const aTcp = rlHomeAlerts(mkRow(), badTcpNodes, nowMs);
            const only2Bad = [mkN('s1', false, false), mkN('s2', false, false), mkN('s3', false, false, true)];
            const aOnly2 = rlHomeAlerts(mkRow(), only2Bad, nowMs);
            const aXss = rlHomeAlerts(mkRow({ t: now - 15 * 60, host: '<b>bad</b>' }), goodNodes, nowMs);
            const allNonEmpty = [aNoStat, aStale, aSvc, aUpnpY, aUpnpR, aUpnpC, aCertY, aCertR, aLan, aMovedY, aDup, aNat, aDns, aTcp];
            const everyHasFix = allNonEmpty.every(arr => arr.length > 0 && arr.every(x => (x[0] === 'r' || x[0] === 'y') && x[1].includes('Sửa:') && !!x[2]));
            return { aClean, aNoStat, aStale, aFresh9, aSvc, aUpnpY, aUpnpR, aUpnpC, aCertY, aCertR, aLan, aMovedY, aMovedAck, aDup, aNat, aDns, aTcp, aOnly2, aXss, everyHasFix };
        }""")

        ck("trạm khoẻ (có boot_t trong 24h) → 0 cảnh báo", unit["aClean"] == [], unit["aClean"])
        ck("mọi dòng cảnh báo đều có mức r/y, có 'Sửa:' và có key", unit["everyHasFix"], unit["everyHasFix"])
        ck("không có stat → r/stale", unit["aNoStat"][0][0] == "r" and unit["aNoStat"][0][2] == "stale", unit["aNoStat"])
        ck("stat.t cũ 15p (>10p) → r/stale kèm 'không báo 15 phút' và 'Khách tự đi VPS #1'; 9p → không báo",
           unit["aStale"][0][0] == "r" and "không báo 15 phút" in unit["aStale"][0][1] and "Khách tự đi VPS #1" in unit["aStale"][0][1]
           and unit["aFresh9"] == [], (unit["aStale"], unit["aFresh9"]))
        ck("frps/turn false → r/svc", unit["aSvc"][0][0] == "r" and unit["aSvc"][0][2] == "svc" and "frps" in unit["aSvc"][0][1] and "TURN" in unit["aSvc"][0][1], unit["aSvc"])
        ck("upnp lỗi: UDP ≥ 50% → y; UDP < 50% → r; đủ hướng dẫn Modem 192.168.1.1 › Access › UPnP › Enable › Save",
           unit["aUpnpY"][0][0] == "y" and unit["aUpnpY"][0][2] == "upnp"
           and "Modem 192.168.1.1 › Access › UPnP › Enable › Save rồi bấm Kiểm tra lại" in unit["aUpnpY"][0][1]
           and any(x[0] == "r" and x[2] == "upnp" for x in unit["aUpnpR"]), (unit["aUpnpY"], unit["aUpnpR"]))
        ck("upnp bị thiết bị khác giữ cổng (conflict) → y/upnp '1 cổng bị thiết bị khác giữ' + Sửa: xem thiết bị nào đang giữ cổng (không bảo bật UPnP đang bật sẵn)",
           unit["aUpnpC"][0][0] == "y" and unit["aUpnpC"][0][2] == "upnp" and "227/228" in unit["aUpnpC"][0][1]
           and "1 cổng bị thiết bị khác giữ" in unit["aUpnpC"][0][1] and "xem thiết bị nào đang giữ cổng" in unit["aUpnpC"][0][1]
           and "Enable › Save" not in unit["aUpnpC"][0][1], unit["aUpnpC"])
        ck("cert_days <14 → y; <3 → r",
           unit["aCertY"][0][0] == "y" and unit["aCertY"][0][2] == "cert"
           and unit["aCertR"][0][0] == "r" and unit["aCertR"][0][2] == "cert", (unit["aCertY"], unit["aCertR"]))
        ck("lan_ok false → r/lan 'IP LAN đổi 192.168.1.50 → 192.168.1.99'",
           unit["aLan"][0][0] == "r" and unit["aLan"][0][2] == "lan" and "IP LAN đổi 192.168.1.50 → 192.168.1.99" in unit["aLan"][0][1], unit["aLan"])
        ck("moved khi check_req < moved.t → y/moved; khi check_req >= moved.t → tắt cảnh báo",
           unit["aMovedY"][0][0] == "y" and unit["aMovedY"][0][2] == "moved"
           and "RELAY-OLD" in unit["aMovedY"][0][1] and "RELAY-TEST-01" in unit["aMovedY"][0][1]
           and unit["aMovedAck"] == [], (unit["aMovedY"], unit["aMovedAck"]))
        ck("dup → r/dup '2 máy cùng chạy trạm' + lệnh 'homerelay.py stop' (KHÔNG bảo chạy off — off tắt trạm cho mọi máy chủ)",
           unit["aDup"][0][0] == "r" and unit["aDup"][0][2] == "dup"
           and "2 máy cùng chạy trạm" in unit["aDup"][0][1] and "homerelay.py stop" in unit["aDup"][0][1]
           and "homerelay.py off" not in unit["aDup"][0][1] and "KHÔNG dùng <code>off</code>" in unit["aDup"][0][1], unit["aDup"])
        ck("nat_warn → r/nat · dns_ok false → y/dns",
           unit["aNat"][0][0] == "r" and unit["aNat"][0][2] == "nat"
           and unit["aDns"][0][0] == "y" and unit["aDns"][0][2] == "dns", (unit["aNat"], unit["aDns"]))
        ck("≥3 máy chủ ngoài mạng: TCP <50% → r/reach_tcp; UDP <50% → r/reach_udp; chỉ 2 máy chủ ngoài (+1 same) → không báo",
           any(x[0] == "r" and x[2] == "reach_tcp" for x in unit["aTcp"])
           and any(x[0] == "r" and x[2] == "reach_udp" for x in unit["aUpnpR"])
           and unit["aOnly2"] == [], (unit["aTcp"], unit["aUpnpR"], unit["aOnly2"]))
        ck("host lạ được thoát ký tự HTML (chống XSS)",
           "<b>bad</b>" not in unit["aXss"][0][1] and "&lt;b&gt;bad&lt;/b&gt;" in unit["aXss"][0][1], unit["aXss"])

        print("2. nối vào renderAlerts() (#adm-alert): chỉ dòng home đang BẬT mới lên #adm-alert")
        adm_res = page.evaluate("""() => {
            window.__RL_LIST[1].stat.lan_ok = false;
            window.__RL_LIST[1].stat.lan = '192.168.1.99';
            window.__RL_LIST[1].enabled = false;
            return rlListLoad().then(() => {
                const offTxt = document.getElementById('adm-alert').innerText;
                window.__RL_LIST[1].enabled = true;
                return rlListLoad().then(() => ({
                    offHas: offTxt.includes('IP LAN đổi'),
                    onHas: document.getElementById('adm-alert').innerText.includes('IP LAN đổi'),
                    badgeOn: !document.getElementById('cp-adm-badge').hidden
                }));
            });
        }""")
        ck("dòng home đang TẮT → không lên #adm-alert; đang BẬT → lên #adm-alert + bật chấm đỏ",
           not adm_res["offHas"] and adm_res["onHas"] and adm_res["badgeOn"], adm_res)

        # Khôi phục stat sạch và mở tab 🛰
        page.evaluate("""() => {
            window.__RL_LIST[1].stat.lan_ok = true;
            window.__RL_LIST[1].stat.lan = '192.168.1.50';
            window.__RL_LIST[1].enabled = false;
            RL_CHK_POLL_MS = 200;
            const b = document.querySelector("#adm-tabs button[data-tab='cloud']");
            if (b && !b.offsetParent) for (const g of document.querySelectorAll('#adm-grp button[data-grp]')) { g.click(); if (b.offsetParent) break; }
        }""")
        page.click("#adm-tabs button[data-tab='cloud']")
        page.wait_for_timeout(800)
        page.click('#pane-cloud .subtabs button[data-sub="relay"]')
        page.wait_for_timeout(800)

        print("3. nút 🔎 Kiểm tra lại — kịch bản hỗn hợp (8 sống + 1 chết + 1 không base · same · fwd=closed · 400 · 409)")
        wait_chk_done = lambda: page.wait_for_function(
            """() => { const b = document.querySelector('#rl-tbody tr[data-rlid="2"] .rl-chk'); return !!b && !b.disabled; }""",
            timeout=12000
        )
        page.click('#rl-tbody tr[data-rlid="2"] .rl-chk')
        page.wait_for_timeout(80)
        dis_while = page.is_disabled('#rl-tbody tr[data-rlid="2"] .rl-chk')
        wait_chk_done()
        dis_after = page.is_disabled('#rl-tbody tr[data-rlid="2"] .rl-chk')
        box_txt = page.inner_text('#rl-tbody tr.rl-chk-row[data-rlchk="2"]')
        called_nums = sorted(x[0] for x in cpapi_state["called"])
        called_dos = set(x[1].get("do") for x in cpapi_state["called"])
        rpc_chk = page.evaluate("() => window.__FAKE.calls.filter(c => c.kind === 'rpc' && c.name === 'admin_relay_check').map(c => c.args)")

        ck("khoá nút trong lúc chạy, mở lại sau khi xong", dis_while and not dis_after, (dis_while, dis_after))
        ck("gọi RPC admin_relay_check({p_id: 2})", rpc_chk == [{"p_id": 2}], rpc_chk)
        ck("chỉ gọi 8 máy chủ đang sống có base (bỏ máy chết #9 và không base #10), do='relaycheck', song song ≤ 6",
           called_nums == [1, 2, 3, 4, 5, 6, 7, 8] and called_dos == {"relaycheck"} and cpapi_state["max_active"] <= 6,
           (called_nums, called_dos, cpapi_state["max_active"]))
        ck("hộp kết quả đủ 3 phần: Máy trạm (9 mục), Máy chủ dò từ ngoài (5/5 TCP/HTTPS/UDP, bỏ qua same, fwd=closed, 400, 409), kết luận Còn 1 việc",
           all(k in box_txt for k in (
               "Máy trạm", "228/228 cổng UDP", "11/12j",
               "Máy chủ dò từ ngoài", "TCP 5/5 · HTTPS 5/5 · UDP 5/5", "1 máy cùng mạng trạm: bỏ qua",
               "Server 6", "modem chưa mở UDP cổng 19006",
               "Server 7", "chưa lên bản 11/12j",
               "Server 8", "đang bận",
               "❌ Còn 1 việc"
           )), box_txt)

        print("4. nút 🔎 Kiểm tra lại — tất cả đều ổn → ✅ Đã ổn")
        cpapi_state["mode"] = "allok"
        cpapi_state["called"].clear()
        page.click('#rl-tbody tr[data-rlid="2"] .rl-chk')
        page.wait_for_timeout(80)
        wait_chk_done()
        ok_txt = page.inner_text('#rl-tbody tr.rl-chk-row[data-rlchk="2"]')
        ck("tất cả ổn → hiện '✅ Đã ổn' và TCP 8/8 · HTTPS 8/8 · UDP 8/8",
           "✅ Đã ổn" in ok_txt and "TCP 8/8 · HTTPS 8/8 · UDP 8/8" in ok_txt, ok_txt)

        print("5. chưa chạy SQL v97 → báo 'cần chạy SQL v97', vẫn dò được máy chủ")
        page.evaluate("() => { window.__CHK_MODE = 'nosql'; }")
        page.click('#rl-tbody tr[data-rlid="2"] .rl-chk')
        page.wait_for_timeout(80)
        wait_chk_done()
        nosql_txt = page.inner_text('#rl-tbody tr.rl-chk-row[data-rlchk="2"]')
        ck("thiếu RPC admin_relay_check → báo 'cần chạy SQL v97' và máy chủ vẫn dò xong",
           "cần chạy SQL v97" in nosql_txt and "TCP 8/8" in nosql_txt and "❌ Còn 1 việc" in nosql_txt, nosql_txt)

        print("6. quá hạn chờ (thật 150 s) máy trạm không trả lời → báo lỗi đúng mẫu + mở khoá nút")
        page.evaluate("() => { window.__CHK_MODE = 'timeout'; RL_CHK_POLL_MS = 60; RL_CHK_MAX_MS = 220; }")
        page.click('#rl-tbody tr[data-rlid="2"] .rl-chk')
        page.wait_for_timeout(80)
        wait_chk_done()
        to_txt = page.inner_text('#rl-tbody tr.rl-chk-row[data-rlchk="2"]')
        to_unlocked = not page.is_disabled('#rl-tbody tr[data-rlid="2"] .rl-chk')
        ck("quá hạn chờ → '❌ Máy trạm <tên máy trên web> không trả lời — kiểm tra điện / mạng / tác vụ CloudBlue-HomeRelay' + mở khoá nút",
           "❌ Máy trạm" in to_txt and "không trả lời — kiểm tra điện / mạng / tác vụ CloudBlue-HomeRelay trên máy trạm" in to_txt
           and to_unlocked, (to_txt, to_unlocked))

        ck("không lỗi JavaScript", not errors, errors)
        br.close()

    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
