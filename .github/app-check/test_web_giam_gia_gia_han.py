# -*- coding: utf-8 -*-
"""#172 — Kiểm thử web (Playwright chạy ẩn, mạng giả) cho tính năng giảm giá gia hạn / nâng cấp / mua thêm / gói test trên blueroblox-site/index.html.
Kiểm các hộp thật: VPS (renewdlg), ĐT đám mây (cprendlg), máy thật (rlrdlg), VPS GPU (pcsdlg),
VPS NVMe (gia hạn + nâng cấp p_dry), proxy (pxdlg), nâng cấp ĐT đám mây (cpupdlg), bộ nhớ (cpdiskdlg), gói test (cporderdlg + rldlg).
Chạy:
  python .github/app-check/test_web_giam_gia_gia_han.py
  python .github/app-check/test_web_giam_gia_gia_han.py --shots E:/tmp/cb172/anh
"""
import argparse
import functools
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import tempfile
import threading
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SITE_DIR = os.path.join(ROOT, "blueroblox-site")

OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:500])


# ---------------------------------------------------------------------------
# Máy chủ HTTP cục bộ phục vụ blueroblox-site (hỗ trợ ghi đè index.html = bản HEAD để chụp ảnh "trước")
# ---------------------------------------------------------------------------
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_server(directory):
    handler = functools.partial(QuietHandler, directory=directory)
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


# ---------------------------------------------------------------------------
# Supabase JS giả lập nhẹ: định tuyến bảng / RPC vào window.__MOCK_STATE để kiểm toàn bộ trang thật không cần mạng ngoài
# ---------------------------------------------------------------------------
FAKE_SUPABASE_JS = r"""
(function () {
  function deepClone(x) { return x === undefined ? undefined : JSON.parse(JSON.stringify(x)); }
  function getState() { return window.__MOCK || {}; }

  function makeBuilder(table) {
    const q = { table, filters: [], head: false, singleMode: null };
    const api = {
      select(cols, opts) { if (opts && opts.head) q.head = true; return api; },
      eq(col, val) { q.filters.push({ op: "eq", col, val }); return api; },
      neq(col, val) { q.filters.push({ op: "neq", col, val }); return api; },
      in(col, vals) { q.filters.push({ op: "in", col, val: vals }); return api; },
      not() { return api; },
      or() { return api; },
      ilike() { return api; },
      gte() { return api; },
      lte() { return api; },
      gt() { return api; },
      lt() { return api; },
      order() { return api; },
      limit() { return api; },
      range() { return api; },
      insert(v) { return Promise.resolve({ data: v, error: null }); },
      update(v) { return api; },
      upsert(v) { return Promise.resolve({ data: v, error: null }); },
      delete() { return api; },
      single() { q.singleMode = "single"; return exec(); },
      maybeSingle() { q.singleMode = "maybe"; return exec(); },
      then(resolve, reject) { return exec().then(resolve, reject); },
      catch(reject) { return exec().catch(reject); },
    };
    function exec() {
      const st = getState();
      const tbl = (st.tables && st.tables[table]) || [];
      let rows = Array.isArray(tbl) ? deepClone(tbl) : deepClone(tbl);
      if (Array.isArray(rows)) {
        for (const f of q.filters) {
          if (f.op === "eq") rows = rows.filter(r => String(r[f.col]) === String(f.val));
          else if (f.op === "neq") rows = rows.filter(r => String(r[f.col]) !== String(f.val));
          else if (f.op === "in") rows = rows.filter(r => Array.isArray(f.val) && f.val.map(String).includes(String(r[f.col])));
        }
      }
      if (q.head) return Promise.resolve({ data: null, count: Array.isArray(rows) ? rows.length : 0, error: null });
      if (q.singleMode) {
        const one = Array.isArray(rows) ? (rows[0] || null) : rows;
        return Promise.resolve({ data: one, error: null });
      }
      return Promise.resolve({ data: rows, count: Array.isArray(rows) ? rows.length : 0, error: null });
    }
    return api;
  }

  window.__RPC_LOG = [];
  window.supabase = {
    createClient() {
      const listeners = [];
      const auth = {
        getSession() {
          const s = getState().session || null;
          return Promise.resolve({ data: { session: deepClone(s) }, error: null });
        },
        getUser() {
          const s = getState().session || null;
          return Promise.resolve({ data: { user: s ? deepClone(s.user) : null }, error: null });
        },
        onAuthStateChange(cb) {
          listeners.push(cb);
          setTimeout(() => {
            try { cb("INITIAL_SESSION", deepClone(getState().session || null)); } catch (e) {}
          }, 0);
          return { data: { subscription: { unsubscribe() {} } } };
        },
        refreshSession() { return auth.getSession(); },
        signOut() { return Promise.resolve({ error: null }); },
        mfa: {
          getAuthenticatorAssuranceLevel() { return Promise.resolve({ data: { currentLevel: "aal1", nextLevel: "aal1" }, error: null }); },
          listFactors() { return Promise.resolve({ data: { all: [], totp: [] }, error: null }); },
        },
      };
      return {
        auth,
        from(table) { return makeBuilder(table); },
        rpc(fn, params) {
          window.__RPC_LOG.push({ fn, params: deepClone(params || {}) });
          const st = getState();
          if (st.rpc && typeof st.rpc[fn] === "function") {
            try { return Promise.resolve(st.rpc[fn](params || {})); } catch (e) { return Promise.resolve({ data: null, error: { message: String(e) } }); }
          }
          if (st.rpcData && Object.prototype.hasOwnProperty.call(st.rpcData, fn)) {
            const v = st.rpcData[fn];
            if (v && v.__custom === "vm_my_upgrade") {
              if (params && params.p_dry) return Promise.resolve({ data: deepClone(v.dry), error: null });
              return Promise.resolve({ data: deepClone(v.go), error: null });
            }
            if (v && v.__custom === "promo") {
              return Promise.resolve({ data: deepClone(v.res), error: null });
            }
            return Promise.resolve({ data: deepClone(v), error: null });
          }
          return Promise.resolve({ data: { ok: true }, error: null });
        },
        channel() {
          const ch = { on() { return ch; }, subscribe() { return ch; }, unsubscribe() {} };
          return ch;
        },
        removeChannel() {},
      };
    },
  };
})();
"""

FAKE_QRCODE_JS = "window.qrcode = function(){ return { addData(){}, make(){}, createDataURL(){ return ''; } }; };"


# ---------------------------------------------------------------------------
# Dữ liệu giả mặc định cho toàn bộ shop & máy của khách
# ---------------------------------------------------------------------------
def build_mock_state(
    *,
    xmas_sale=True,
    xmas_sale_pct=20,
    xmas_sale_v=91,
    xmas_sale_renew_v=128,
    xmas_sale_by="tet",
    xmas_sale_until="",
    balance=10_000_000,
    ctv_pct=0,
    promo_price=None,
    promo_discount=None,
    vm_up_dry=None,
):
    future_iso = "2027-02-15T12:00:00.000Z"
    site_data = {
        "xmas_sale": xmas_sale,
        "xmas_sale_pct": xmas_sale_pct,
        "xmas_sale_v": xmas_sale_v,
        "xmas_sale_by": xmas_sale_by,
        "xmas_sale_until": xmas_sale_until,
        "cp_test_v": 94,
        "cp_test": {
            "on": True,
            "name": "Gói test 1 ngày",
            "days": 1,
            "price": 20000,
            "ram": 4,
            "cpu": 2,
            "android": "12",
            "per_user": 1,
            "note": "Test thử mượt mà",
            "note_en": "Smooth trial",
        },
        "minTop": 10000,
        "rate": 25000,
    }
    if xmas_sale_renew_v is not None:
        site_data["xmas_sale_renew_v"] = xmas_sale_renew_v

    prof = {
        "id": "u-test-1",
        "username": "khach172",
        "email": "khach172@test.local",
        "role": "user",
        "balance": balance,
        "ctv_status": "approved" if ctv_pct > 0 else "none",
        "ctv_discount": ctv_pct,
        "locked": False,
    }

    gpu_plans = [
        {"days": 1, "price": 150000},
        {"days": 3, "price": 460000},
        {"days": 7, "price": 800000},
        {"days": 15, "price": 1750000},
        {"days": 30, "price": 3880000},
        {"days": 60, "price": 4350000},
    ]
    vps_plans = [
        {"days": 1, "price": 50000},
        {"days": 7, "price": 300000},
        {"days": 30, "price": 1000000},
    ]
    products = [
        {
            "id": "prod-gpu",
            "name": "VPS GPU RTX 3060",
            "cat": "vps",
            "price": 150000,
            "plans": gpu_plans,
            "stock": 5,
            "sort": 1,
            "active": True,
        },
        {
            "id": "prod-vps",
            "name": "VPS Treo Game",
            "cat": "vps",
            "price": 50000,
            "plans": vps_plans,
            "stock": 10,
            "sort": 2,
            "active": True,
        },
    ]

    vps_machines = [
        {
            "id": "vps-1",
            "user_id": "u-test-1",
            "product_id": "prod-vps",
            "product_name": "VPS Treo Game",
            "machine_name": "VPS-01",
            "plan_days": 7,
            "expires_at": future_iso,
            "status": "active",
            "plans": vps_plans,
        }
    ]

    cloud_phones = [
        {
            "id": "cp-1",
            "user_id": "u-test-1",
            "name": "CloudPhone-01",
            "ram": 4,
            "cpu": 2,
            "disk_gb": 32,
            "disk_extra": 0,
            "android": "12",
            "status": "active",
            "is_free": False,
            "real_device": False,
            "expires_at": future_iso,
            "created_at": "2027-01-01T00:00:00.000Z",
        },
        {
            "id": "rl-1",
            "user_id": "u-test-1",
            "name": "RealPhone-S21",
            "ram": 8,
            "cpu": 8,
            "android": "12",
            "status": "active",
            "is_free": False,
            "real_device": True,
            "real_model": "m-s21",
            "expires_at": future_iso,
            "created_at": "2027-01-01T00:00:00.000Z",
        },
    ]

    cp_pricing = {
        "id": 1,
        "price_ram_gb_day": 2500,
        "price_cpu_day": 2000,
        "android_versions": "9,12,15",
        "min_ram": 2,
        "max_ram": 16,
        "min_cpu": 2,
        "max_cpu": 16,
        "min_days": 1,
        "max_days": 90,
        "min_fps": 10,
        "max_fps": 60,
        "disk_shop_on": True,
        "disk_max_gb": 128,
        "disk_pkgs": [
            {"gb": 16, "price": 50000},
            {"gb": 32, "price": 90000},
        ],
    }

    pc_mine = {
        "product": "prod-gpu",
        "items": [
            {
                "pc": {"id": "pc-gpu-1", "name": "GPU-RTX-01", "online": True},
                "rental": True,
                "state": "active",
                "until": future_iso,
                "label": "GPU-RTX-01",
            }
        ],
    }
    pc_info = {"on": True, "product": "prod-gpu", "avail": 3}

    vm_mine = {
        "upgrade": True,
        "maint": False,
        "custom": {
            "unit_cpu": 40000,
            "unit_ram": 20000,
            "unit_disk": 1000,
            "max_cores": 16,
            "max_ram_gb": 32,
            "max_disk_gb": 200,
        },
        "items": [
            {
                "id": 101,
                "name": "NVMe-01",
                "label": "NVMe-01",
                "plan_name": "NVMe 4C",
                "cores": 4,
                "ram_mb": 8192,
                "disk_gb": 60,
                "free_gb": 60,
                "image_name": "Windows 10",
                "status": "running",
                "online": True,
                "expired": False,
                "until": future_iso,
                "left": 3,
                "pc": "vm-pc-101",
                "prices": [
                    {"days": 7, "price": 150000},
                    {"days": 30, "price": 500000},
                ],
            }
        ],
    }

    px_mine = {
        "v": 65,
        "items": [
            {
                "id": 201,
                "label": "Proxy-VN-01",
                "host": "1.2.3.4",
                "port": 8080,
                "user": "u1",
                "pass": "p1",
                "kind": "isp",
                "share": 1,
                "online": True,
                "expired": False,
                "locked": False,
                "until": future_iso,
                "prices": {"7": 25000, "30": 80000},
            }
        ],
    }

    real_cat = {
        "on": True,
        "maint": False,
        "max_days": 90,
        "models": [
            {
                "id": "m-s21",
                "name": "Samsung S21",
                "ram": 8,
                "price_day": 30000,
                "avail": 3,
                "free": 3,
                "stock": 3,
                "android": "10",
                "total": 5,
            }
        ],
        "test": {
            "on": True,
            "hours": 2,
            "price": 25000,
            "per_user": 1,
            "min_topup": 0,
            "me": {"ok": True, "used": 0, "need": 0},
        },
    }

    if vm_up_dry is None:
        vm_up_dry = {
            "price": 80000,
            "list_price": 100000,
            "sale_pct": 20 if (xmas_sale and xmas_sale_renew_v and xmas_sale_renew_v >= 128) else 0,
            "days_left": 15,
            "restart": True,
        }

    rpc_data = {
        "pc_shop_info": pc_info,
        "pc_my_vps": pc_mine,
        "vm_my": vm_mine,
        "vm_shop_info": {"on": False},
        "px_my": px_mine,
        "px_shop_info": {"on": False},
        "realphone_catalog": real_cat,
        "cloudphone_status": {
            "online": True,
            "free_ram": 64,
            "free_cpu": 32,
            "android": {v: {"online": True, "free_ram": 64, "free_cpu": 32, "rooms": [[64, 32]]} for v in ("9", "12", "15")},
        },
        "cloudphone_servers": {
            "stop": 95,
            "servers": [{"id": "n1", "name": "Node 1", "online": True, "androids": ["12"], "pct": 20, "stop": False, "full": False, "free_ram": 64, "free_cpu": 32}],
            "names": {"n1": "Node 1"},
        },
        "cp_shared_with_me": [],
        "blue_info": {"on": False, "balance": 0},
        "renew_vps": {"ok": True},
        "cloudphone_renew": {"ok": True},
        "realphone_renew": {"ok": True},
        "pc_my_renew": {"ok": True, "was_off": False},
        "vm_my_renew": {"ok": True, "until": "2027-03-17T12:00:00.000Z"},
        "vm_my_upgrade": {"__custom": "vm_my_upgrade", "dry": vm_up_dry, "go": {"ok": True, "restart": True}},
        "px_my_renew": {"ok": True},
        "cloudphone_upgrade": {"ok": True},
        "cloudphone_disk_buy": {"ok": True},
        "cloudphone_order_test": {"ok": True},
        "realphone_order_test": {"ok": True},
    }

    if promo_price is not None:
        p_res = {
            "ok": True,
            "kind": "discount",
            "use_promo": True,
            "price": promo_price,
            "discount": promo_discount if promo_discount is not None else 10000,
        }
        rpc_data["promo_check"] = {"__custom": "promo", "res": p_res}
        rpc_data["realphone_promo_check"] = {"__custom": "promo", "res": p_res}

    return {
        "session": {
            "user": {"id": "u-test-1", "email": "khach172@test.local"},
            "access_token": "fake-token",
        },
        "tables": {
            "settings": [{"id": 1, "data": site_data}],
            "product_list": products,
            "profiles": [prof],
            "vps_machines": vps_machines,
            "cloud_phones": cloud_phones,
            "cloudphone_pricing": [cp_pricing],
            "cloudphone_servers": [{"id": "n1", "name": "Node 1", "online": True, "active": True, "free_slots": 5}],
            "orders": [],
            "topups": [],
        },
        "rpcData": rpc_data,
    }


def attach_routes(page, state_holder):
    def handle_route(route):
        url = route.request.url
        if url.startswith("http://127.0.0.1:") or url.startswith("http://localhost:"):
            if route.request.method == "POST":          # /api/… (báo đơn cho admin): máy chủ tĩnh không có → trả rỗng
                route.fulfill(status=200, content_type="application/json", body="{}")
                return
            route.continue_()
            return
        if "supabase.js" in url:
            route.fulfill(status=200, content_type="application/javascript", body=FAKE_SUPABASE_JS)
            return
        if "qrcode" in url:
            route.fulfill(status=200, content_type="application/javascript", body=FAKE_QRCODE_JS)
            return
        if "fonts.googleapis.com" in url:
            route.fulfill(status=200, content_type="text/css", body="")
            return
        if "supabase.co/rest/v1/settings" in url:
            body = json.dumps(state_holder["state"]["tables"]["settings"])
            route.fulfill(status=200, content_type="application/json", body=body)
            return
        if "supabase.co/rest/v1/product_list" in url:
            body = json.dumps(state_holder["state"]["tables"]["product_list"])
            route.fulfill(status=200, content_type="application/json", body=body)
            return
        route.fulfill(status=204, body="")

    page.route("**/*", handle_route)


def load_page(page, url, state_holder, state):
    state_holder["state"] = state
    page.add_init_script(f"try{{localStorage.setItem('br_lang','vi');}}catch(e){{}} window.__MOCK = {json.dumps(state)};")
    page.goto(url, wait_until="domcontentloaded")
    # Đợi trang khởi tạo xong SITE, profile, P và tải danh sách máy của các shop
    page.wait_for_function("() => typeof SITE === 'object' && SITE && typeof profile === 'object' && profile && Array.isArray(P) && P.length > 0", timeout=15000)
    page.evaluate("""async () => {
        const vmRes = await sb.from('vps_machines').select('*').eq('user_id', profile.id);
        myMachines = vmRes.data || [];
        if (typeof cpLoadPricing === 'function') await cpLoadPricing();
        const cpRes = await sb.from('cloud_phones').select('*').eq('user_id', profile.id);
        myCloud = cpRes.data || [];
        if (window.REALSHOP && typeof REALSHOP.load === 'function') await REALSHOP.load(true);
        if (window.VMSHOP && typeof VMSHOP.mineLoad === 'function') await VMSHOP.mineLoad(true);
        if (window.PXSHOP && typeof PXSHOP.mineLoad === 'function') await PXSHOP.mineLoad(true);
        if (typeof renderUser === 'function') renderUser();
    }""")
    page.wait_for_selector('[data-pcsrenew="pc-gpu-1"]', timeout=10000)
    page.wait_for_timeout(150)


def update_state(page, state_holder, state):
    """Cập nhật nhanh SITE / profile / mock RPC mà không cần reload cả trang."""
    state_holder["state"] = state
    page.evaluate("""(st) => {
        window.__MOCK = st;
        window.__RPC_LOG = [];
        const sd = st.tables.settings[0].data;
        Object.keys(SITE).forEach(k => { if (/^(xmas_sale|noel_sale|tet_sale|cp_test)/.test(k)) delete SITE[k]; });
        Object.assign(SITE, sd);
        Object.assign(profile, st.tables.profiles[0]);
    }""", state)


def close_all_modals(page):
    page.evaluate("""() => {
        document.querySelectorAll('.modal').forEach(m => { m.hidden = true; });
    }""")


def norm_txt(s):
    return re.sub(r"\s+", " ", (s or "").strip())


# ---------------------------------------------------------------------------
# Chụp 4 ảnh hộp Gia hạn VPS GPU (trước = HEAD, sau = hiện tại)
# ---------------------------------------------------------------------------
def capture_screenshots(browser, shots_dir):
    os.makedirs(shots_dir, exist_ok=True)
    head_html = subprocess.check_output(
        ["git", "show", "HEAD:blueroblox-site/index.html"],
        cwd=ROOT,
    )
    tmp_dir = tempfile.mkdtemp(prefix="cb172_head_")
    with open(os.path.join(tmp_dir, "index.html"), "wb") as f:
        f.write(head_html)

    srv_cur, port_cur = start_server(SITE_DIR)
    srv_old, port_old = start_server(tmp_dir)
    try:
        state = build_mock_state(
            xmas_sale=True,
            xmas_sale_pct=20,
            xmas_sale_v=91,
            xmas_sale_renew_v=128,
            xmas_sale_by="tet",
            balance=2_000_000,
        )
        plans = [
            ("truoc-dt.png", f"http://127.0.0.1:{port_old}/index.html", {"width": 390, "height": 844}),
            ("sau-dt.png", f"http://127.0.0.1:{port_cur}/index.html", {"width": 390, "height": 844}),
            ("truoc-mt.png", f"http://127.0.0.1:{port_old}/index.html", {"width": 1280, "height": 800}),
            ("sau-mt.png", f"http://127.0.0.1:{port_cur}/index.html", {"width": 1280, "height": 800}),
        ]
        for fname, url, vp in plans:
            ctx = browser.new_context(viewport=vp, locale="vi-VN")
            pg = ctx.new_page()
            holder = {"state": state}
            attach_routes(pg, holder)
            load_page(pg, url, holder, state)
            # Mở hộp Gia hạn VPS GPU
            pg.evaluate("""() => {
                const btn = document.querySelector('[data-pcsrenew="pc-gpu-1"]');
                if (btn) btn.click();
            }""")
            pg.wait_for_selector("#pcsdlg:not([hidden])", timeout=5000)
            pg.wait_for_timeout(150)
            out_path = os.path.join(shots_dir, fname)
            pg.screenshot(path=out_path)
            ctx.close()
            print("  📸 Đã chụp", out_path)
    finally:
        srv_cur.shutdown()
        srv_old.shutdown()
        try:
            os.remove(os.path.join(tmp_dir, "index.html"))
            os.rmdir(tmp_dir)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Bộ kiểm thử chính
# ---------------------------------------------------------------------------
def run_tests(shots_dir=None):
    t0 = time.time()
    srv, port = start_server(SITE_DIR)
    url = f"http://127.0.0.1:{port}/index.html"
    js_errors = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="vi-VN")
            page = ctx.new_page()
            page.on("pageerror", lambda err: js_errors.append(f"pageerror: {err}"))
            page.on("console", lambda msg: js_errors.append(f"console.error: {msg.text}") if msg.type == "error" else None)

            holder = {"state": None}
            attach_routes(page, holder)

            # ===============================================================
            # CA 1: Bật giảm 20% (Năm mới) + cờ 128 — kiểm cả 9+ hộp
            # ===============================================================
            print("1. Bật giảm 20% (Năm mới) + cờ xmas_sale_renew_v = 128")
            st_on = build_mock_state(xmas_sale=True, xmas_sale_pct=20, xmas_sale_v=91, xmas_sale_renew_v=128, xmas_sale_by="tet", balance=10_000_000)
            load_page(page, url, holder, st_on)

            # 1a. VPS (renewdlg)
            page.evaluate("() => openRenew('vps-1')")
            page.wait_for_selector("#renewdlg:not([hidden])")
            rn_plans_html = page.locator("#rn-plans").inner_html()
            rn_tot_html = page.locator("#rn-total").inner_html()
            rn_note = norm_txt(page.locator("#rn-xsnote").inner_text())
            ck("VPS renewdlg: nút ngày gạch giá cũ + hiện giá giảm 20% (50k→40k, 300k→240k, 1M→800k)",
               "oldp" in rn_plans_html and "40.000" in rn_plans_html and "240.000" in rn_plans_html and "800.000" in rn_plans_html, rn_plans_html)
            ck("VPS renewdlg: tổng gạch 300.000đ và hiện 240.000đ + dòng ghi chú",
               "oldp" in rn_tot_html and "300.000" in rn_tot_html and "240.000" in rn_tot_html and "20%" in rn_note, (rn_tot_html, rn_note))
            close_all_modals(page)

            # 1b. ĐT đám mây (cprendlg) — ram=4, cpu=2 -> per = 4*2500 + 2*2000 = 14000; 30 ngày = 420.000 → 336.000
            page.evaluate("() => cpRenew('cp-1')")
            page.wait_for_selector("#cprendlg:not([hidden])")
            cp_html = page.locator("#cprendlg").inner_html()
            cp_tot = page.locator("#crn-total").inner_html()
            ck("ĐT đám mây cprendlg: đơn giá/ngày gạch 14.000đ → 11.200đ + tổng 420.000đ → 336.000đ",
               "oldp" in cp_html and "14.000" in cp_html and "11.200" in cp_html and "420.000" in cp_tot and "336.000" in cp_tot and "áp dụng cả khi gia hạn" in cp_html, cp_tot)
            close_all_modals(page)

            # 1c. Máy thật (rlrdlg) — 30.000/ngày, mặc định 7 ngày = 210.000 → 168.000
            page.evaluate("() => REALSHOP.renew('rl-1')")
            page.wait_for_selector("#rlrdlg:not([hidden])")
            rl_html = page.locator("#rlrdlg").inner_html()
            rl_tot = page.locator("#rlr-total").inner_html()
            rl_go = norm_txt(page.locator("#rlr-go").inner_text())
            ck("Máy thật rlrdlg: tổng gạch 210.000đ → 168.000đ + nút gia hạn hiện giá mới + dòng ghi chú",
               "oldp" in rl_tot and "210.000" in rl_tot and "168.000" in rl_tot and "168.000" in rl_go and "áp dụng cả khi gia hạn" in rl_html, (rl_tot, rl_go))
            close_all_modals(page)

            # 1d. VPS GPU (pcsdlg) — giá thật 150k / 460k / 800k / 1.75M / 3.88M / 4.35M → 120k / 368k / 640k / 1.4M / 3.104M / 3.48M
            page.evaluate("() => document.querySelector('[data-pcsrenew=\"pc-gpu-1\"]').click()")
            page.wait_for_selector("#pcsdlg:not([hidden])")
            pcs_html = page.locator("#pcsdlg").inner_html()
            pcs_sum = page.locator("#pcs-rn-sum").inner_html()
            gpu_expected = ["120.000", "368.000", "640.000", "1.400.000", "3.104.000", "3.480.000"]
            gpu_old = ["150.000", "460.000", "800.000", "1.750.000", "3.880.000", "4.350.000"]
            ck("VPS GPU pcsdlg: đủ 6 mức giá thật sau giảm 20% + gạch giá cũ",
               all(x in pcs_html for x in gpu_expected) and all(x in pcs_html for x in gpu_old) and pcs_html.count('class="oldp"') >= 6, pcs_html[:500])
            ck("VPS GPU pcsdlg: dòng tổng hiện 120.000đ (gạch 150.000đ) + ghi chú gia hạn",
               "oldp" in pcs_sum and "150.000" in pcs_sum and "120.000" in pcs_sum and "áp dụng cả khi gia hạn" in pcs_html, pcs_sum)
            close_all_modals(page)

            # 1e. VPS NVMe gia hạn (vzdlg) — 7d: 150k→120k, 30d: 500k→400k
            page.evaluate("() => document.querySelector('[data-vmrenew=\"101\"]').click()")
            page.wait_for_selector("#vzdlg:not([hidden])")
            vm_days = page.locator("#vms-rn-days").inner_html()
            vm_sum = page.locator("#vms-rn-sum").inner_html()
            vm_xs = norm_txt(page.locator("#vms-rn-xs").inner_text())
            ck("VPS NVMe gia hạn: nút ngày 150k→120k, 500k→400k + tổng 400.000đ + ghi chú",
               "oldp" in vm_days and "120.000" in vm_days and "400.000" in vm_days and "400.000" in vm_sum and "500.000" in vm_sum and "20%" in vm_xs, (vm_days, vm_sum))
            close_all_modals(page)

            # 1f. VPS NVMe nâng cấp (vmsdlg với p_dry: list_price=100k, price=80k, sale_pct=20 — KHÔNG tự giảm lần 2 thành 64k)
            page.evaluate("""() => {
                // Mở bảng quản lý để có nút data-vmup="101"
                const m = document.querySelector('[data-vmmgr="101"]');
                if (m) m.click();
            }""")
            page.wait_for_selector('[data-vmup="101"]', timeout=5000)
            page.evaluate("() => document.querySelector('[data-vmup=\"101\"]').click()")
            page.wait_for_selector("#vms-up-sum", timeout=5000)
            page.evaluate("() => document.querySelector('#vms-up [data-vmstep=\"ucores\"][data-d=\"1\"]').click()")
            page.wait_for_function("() => { const el = document.getElementById('vms-up-sum'); return !!(el && el.innerHTML.includes('80.000')); }", timeout=5000)
            vmu_sum = page.locator("#vms-up-sum").inner_html()
            ck("VPS NVMe nâng cấp p_dry: gạch list_price 100.000đ → hiện 80.000đ (không tự giảm lần 2 thành 64k)",
               "oldp" in vmu_sum and "100.000" in vmu_sum and "80.000" in vmu_sum and "64.000" not in vmu_sum, vmu_sum)
            close_all_modals(page)

            # 1g. Proxy (pxdlg) — 7d: 25k→20k, 30d: 80k→64k
            page.evaluate("() => document.querySelector('[data-pxrenew=\"201\"]').click()")
            page.wait_for_selector("#pxdlg:not([hidden])")
            px_d = page.locator("#pxr-d").inner_html()
            px_s = page.locator("#pxr-sum").inner_html()
            ck("Proxy pxdlg: nút ngày 25k→20k, 80k→64k + tổng 80.000đ → 64.000đ",
               "oldp" in px_d and "20.000" in px_d and "64.000" in px_d and "oldp" in px_s and "80.000" in px_s and "64.000" in px_s, (px_d, px_s))
            close_all_modals(page)

            # 1h. Nâng cấp ĐT đám mây (cpupdlg)
            page.evaluate("() => cpUpgrade('cp-1')")
            page.wait_for_selector("#cpupdlg:not([hidden])")
            page.evaluate("() => { const b = document.querySelector('#cpupdlg [data-upr=\"8\"]'); if (b) b.click(); }")
            up_cost_html = page.locator("#up-cost").inner_html()
            up_html = page.locator("#cpupdlg").inner_html()
            ck("Nâng cấp ĐT đám mây cpupdlg: hiện giá cũ gạch ngang + giá giảm 20% + dòng ghi chú",
               "oldp" in up_cost_html and "áp dụng cả khi gia hạn" in up_html, up_cost_html)
            close_all_modals(page)

            # 1i. Mua thêm bộ nhớ (cpdiskdlg) — 16GB: 50k→40k, 32GB: 90k→72k
            page.evaluate("() => cpDisk('cp-1')")
            page.wait_for_selector("#cpdiskdlg:not([hidden])")
            dk_html = page.locator("#cpdiskdlg").inner_html()
            ck("Bộ nhớ cpdiskdlg: nút gói 50k→40k, 90k→72k + tổng 40.000đ + ghi chú",
               "oldp" in dk_html and "40.000" in dk_html and "72.000" in dk_html and "50.000" in dk_html and "90.000" in dk_html and "áp dụng cả khi gia hạn" in dk_html, dk_html[:500])
            close_all_modals(page)

            # 1j. Gói test ĐT đám mây (cporderdlg) — 20k → 16k
            page.evaluate("() => openCpOrder(false, true)")
            page.wait_for_selector("#cporderdlg:not([hidden])")
            cpt_box = page.locator("#cp-test").inner_html()
            cpt_tot = page.locator("#cp-total").inner_html()
            ck("Gói test ĐT đám mây cporderdlg: hộp gói test & tổng gạch 20.000đ → 16.000đ",
               "oldp" in cpt_box and "20.000" in cpt_box and "16.000" in cpt_box and "oldp" in cpt_tot and "16.000" in cpt_tot, (cpt_box, cpt_tot))
            close_all_modals(page)

            # 1k. Gói thử máy thật (rldlg) — 25k → 20k
            page.evaluate("() => REALSHOP.buy(null, true)")
            page.wait_for_selector("#rldlg:not([hidden])")
            rlt_box = page.locator("#rl-test").inner_html()
            rlt_tot = page.locator("#rl-total").inner_html()
            ck("Gói thử máy thật rldlg: hộp thử & tổng gạch 25.000đ → 20.000đ",
               "oldp" in rlt_box and "25.000" in rlt_box and "20.000" in rlt_box and "oldp" in rlt_tot and "20.000" in rlt_tot, (rlt_box, rlt_tot))
            close_all_modals(page)

            # ===============================================================
            # CA 2: Số dư VỪA ĐỦ giá đã giảm → gọi đúng RPC, KHÔNG mở hộp nạp tiền
            # ===============================================================
            print("2. Số dư vừa đủ giá đã giảm → gọi đúng RPC (không mở hộp nạp tiền)")
            def check_exact_pay(label, bal, open_js, pay_js, expected_rpc):
                st = build_mock_state(xmas_sale=True, xmas_sale_pct=20, xmas_sale_v=91, xmas_sale_renew_v=128, xmas_sale_by="tet", balance=bal)
                update_state(page, holder, st)
                page.evaluate(open_js)
                page.wait_for_timeout(120)
                page.evaluate(pay_js)
                page.wait_for_timeout(180)
                rpcs = page.evaluate("() => window.__RPC_LOG.map(x => x.fn)")
                topup_open = page.evaluate("() => { const el = document.getElementById('topup'); return !!(el && !el.hidden); }")
                ck(f"{label} (số dư {bal:,}đ) → gọi {expected_rpc}, không mở nạp tiền",
                   expected_rpc in rpcs and not topup_open, f"rpcs={rpcs}, topup_open={topup_open}")
                close_all_modals(page)

            check_exact_pay("VPS renew", 240_000, "() => openRenew('vps-1')", "() => document.getElementById('rn-ok').click()", "renew_vps")
            check_exact_pay("ĐT đám mây renew", 336_000, "() => cpRenew('cp-1')", "() => document.getElementById('crn-go').click()", "cloudphone_renew")
            check_exact_pay("Máy thật renew", 168_000, "() => REALSHOP.renew('rl-1')", "() => document.getElementById('rlr-go').click()", "realphone_renew")
            check_exact_pay("VPS GPU renew", 120_000, "() => document.querySelector('[data-pcsrenew=\"pc-gpu-1\"]').click()", "() => document.querySelector('#pcsdlg [data-pcsrnew]').click()", "pc_my_renew")
            check_exact_pay("VPS NVMe renew", 400_000, "() => document.querySelector('[data-vmrenew=\"101\"]').click()", "() => document.getElementById('vms-rn-go').click()", "vm_my_renew")
            check_exact_pay("Proxy renew", 64_000, "() => document.querySelector('[data-pxrenew=\"201\"]').click()", "() => document.getElementById('pxr-go').click()", "px_my_renew")
            check_exact_pay("Bộ nhớ disk", 40_000, "() => cpDisk('cp-1')", "() => document.getElementById('dk-go').click()", "cloudphone_disk_buy")
            check_exact_pay("Gói test ĐT đám mây", 16_000, "() => openCpOrder(false, true)", "() => document.getElementById('cp-obuy').click()", "cloudphone_order_test")
            check_exact_pay("Gói thử máy thật", 20_000, "() => REALSHOP.buy(null, true)", "() => document.getElementById('rl-go').click()", "realphone_order_test")

            # VPS NVMe upgrade exact pay (80k)
            st_vmu = build_mock_state(xmas_sale=True, xmas_sale_pct=20, xmas_sale_v=91, xmas_sale_renew_v=128, balance=80_000)
            update_state(page, holder, st_vmu)
            page.evaluate("() => { const m = document.querySelector('[data-vmmgr=\"101\"]'); if (m) m.click(); }")
            page.wait_for_selector('[data-vmup="101"]')
            page.evaluate("() => document.querySelector('[data-vmup=\"101\"]').click()")
            page.wait_for_selector("#vms-up-sum")
            page.evaluate("() => document.querySelector('#vms-up [data-vmstep=\"ucores\"][data-d=\"1\"]').click()")
            page.wait_for_function("() => { const b = document.getElementById('vms-up-go'); return !!(b && !b.disabled); }", timeout=5000)
            page.evaluate("() => { window.__RPC_LOG = []; document.getElementById('vms-up-go').click(); }")
            page.wait_for_timeout(180)
            vmu_rpcs = page.evaluate("() => window.__RPC_LOG")
            topup_open = page.evaluate("() => { const el = document.getElementById('topup'); return !!(el && !el.hidden); }")
            ck("VPS NVMe upgrade (số dư 80,000đ) → gọi vm_my_upgrade (không p_dry), không mở nạp tiền",
               any(r["fn"] == "vm_my_upgrade" and not r["params"].get("p_dry") for r in vmu_rpcs) and not topup_open, vmu_rpcs)
            close_all_modals(page)

            # ===============================================================
            # CA 3, 4, 5: Không cờ 128 · Tắt giảm · Quá ngày → mọi hộp hiện giá gốc
            # ===============================================================
            print("3. Không cờ 128 / Tắt giảm / Quá ngày → hiện nguyên giá cũ, không gạch ngang")
            off_cases = [
                ("Không có cờ 128", build_mock_state(xmas_sale=True, xmas_sale_pct=20, xmas_sale_v=91, xmas_sale_renew_v=None)),
                ("Tắt giảm giá (xmas_sale=false)", build_mock_state(xmas_sale=False, xmas_sale_pct=20, xmas_sale_v=91, xmas_sale_renew_v=128)),
                ("Quá ngày tự tắt (2020-01-01)", build_mock_state(xmas_sale=True, xmas_sale_pct=20, xmas_sale_v=91, xmas_sale_renew_v=128, xmas_sale_until="2020-01-01")),
            ]
            for label, st_off in off_cases:
                update_state(page, holder, st_off)
                checks = []
                # VPS
                page.evaluate("() => openRenew('vps-1')")
                h = page.locator("#rn-total").inner_html()
                checks.append(("oldp" not in h and "300.000" in h, "vps:" + h))
                close_all_modals(page)
                # ĐT đám mây
                page.evaluate("() => cpRenew('cp-1')")
                h = page.locator("#crn-total").inner_html()
                checks.append(("oldp" not in h and "420.000" in h, "cp:" + h))
                close_all_modals(page)
                # Máy thật
                page.evaluate("() => REALSHOP.renew('rl-1')")
                h = page.locator("#rlr-total").inner_html()
                checks.append(("oldp" not in h and "210.000" in h, "real:" + h))
                close_all_modals(page)
                # VPS GPU
                page.evaluate("() => document.querySelector('[data-pcsrenew=\"pc-gpu-1\"]').click()")
                h = page.locator("#pcs-rn-sum").inner_html()
                checks.append(("oldp" not in h and "150.000" in h, "gpu:" + h))
                close_all_modals(page)
                # VPS NVMe
                page.evaluate("() => document.querySelector('[data-vmrenew=\"101\"]').click()")
                h = page.locator("#vms-rn-sum").inner_html()
                checks.append(("oldp" not in h and "500.000" in h, "vm:" + h))
                close_all_modals(page)
                # Proxy
                page.evaluate("() => document.querySelector('[data-pxrenew=\"201\"]').click()")
                h = page.locator("#pxr-sum").inner_html()
                checks.append(("oldp" not in h and "80.000" in h, "px:" + h))
                close_all_modals(page)
                # Bộ nhớ
                page.evaluate("() => cpDisk('cp-1')")
                h = page.locator("#cpdiskdlg").inner_html()
                checks.append(("oldp" not in h and "50.000" in h, "disk"))
                close_all_modals(page)
                # Gói test
                page.evaluate("() => openCpOrder(false, true)")
                h = page.locator("#cp-total").inner_html()
                checks.append(("oldp" not in h and "20.000" in h, "test:" + h))
                close_all_modals(page)

                bad = [msg for ok_i, msg in checks if not ok_i]
                ck(f"{label}: cả 8 hộp đều hiện giá gốc, không gạch ngang", not bad, bad)

            # ===============================================================
            # CA 6: Khách CTV 10% + giảm 20% → floor(round(giá × 0.9) × 0.8)
            # ===============================================================
            print("4. Khách CTV 10% + giảm 20% → floor(round(giá × 0.9) × 0.8)")
            st_ctv = build_mock_state(xmas_sale=True, xmas_sale_pct=20, xmas_sale_v=91, xmas_sale_renew_v=128, ctv_pct=10)
            update_state(page, holder, st_ctv)

            # Kiểm công thức lẻ trên hàm thực của trang: 12345 -> round(11110.5)=11111 -> floor(11111*0.8)=8888
            odd_val = page.evaluate("() => xsRn(cv(12345), 'cp')")
            ck("Công thức CTV 10% + giảm 20% trên số lẻ 12.345đ = floor(round(12345×0.9)×0.8) = 8.888đ", odd_val == 8888, odd_val)

            # VPS GPU 150.000 → CTV 135.000 → giảm 20% = 108.000
            page.evaluate("() => document.querySelector('[data-pcsrenew=\"pc-gpu-1\"]').click()")
            h = page.locator("#pcs-rn-sum").inner_html()
            ck("VPS GPU (CTV 10%): gạch 135.000đ → 108.000đ", "135.000" in h and "108.000" in h, h)
            close_all_modals(page)

            # VPS 300.000 → CTV 270.000 → giảm 20% = 216.000
            page.evaluate("() => openRenew('vps-1')")
            h = page.locator("#rn-total").inner_html()
            ck("VPS (CTV 10%): gạch 270.000đ → 216.000đ", "270.000" in h and "216.000" in h, h)
            close_all_modals(page)

            # Proxy 80.000 → CTV 72.000 → giảm 20% = 57.600
            page.evaluate("() => document.querySelector('[data-pxrenew=\"201\"]').click()")
            h = page.locator("#pxr-sum").inner_html()
            ck("Proxy (CTV 10%): gạch 72.000đ → 57.600đ", "72.000" in h and "57.600" in h, h)
            close_all_modals(page)

            # VPS NVMe 500.000 → CTV 450.000 → giảm 20% = 360.000
            page.evaluate("() => document.querySelector('[data-vmrenew=\"101\"]').click()")
            h = page.locator("#vms-rn-sum").inner_html()
            ck("VPS NVMe (CTV 10%): gạch 450.000đ → 360.000đ", "450.000" in h and "360.000" in h, h)
            close_all_modals(page)

            # Bộ nhớ 50.000 → CTV 45.000 → giảm 20% = 36.000
            page.evaluate("() => cpDisk('cp-1')")
            h = page.locator("#cpdiskdlg").inner_html()
            ck("Bộ nhớ (CTV 10%): gạch 45.000đ → 36.000đ", "45.000" in h and "36.000" in h, h[:400])
            close_all_modals(page)

            # ===============================================================
            # CA 7: Mã giảm giá đang áp → hiện đúng 'price' máy chủ trả về
            # ===============================================================
            print("5. Mã giảm giá đang áp → hiện đúng 'price' máy chủ trả về")
            st_prm = build_mock_state(xmas_sale=True, xmas_sale_pct=20, xmas_sale_v=91, xmas_sale_renew_v=128, promo_price=200_000, promo_discount=40_000)
            update_state(page, holder, st_prm)

            # VPS renewdlg + mã SALE40
            page.evaluate("() => openRenew('vps-1')")
            page.fill("#rn-promo", "SALE40")
            page.click('[data-papply="vren"]')
            page.wait_for_function("() => document.getElementById('rn-total').innerHTML.includes('200.000')", timeout=5000)
            h = page.locator("#rn-total").inner_html()
            ck("VPS renewdlg + mã giảm giá: hiện đúng 200.000đ máy chủ trả (gạch 300.000đ)", "oldp" in h and "300.000" in h and "200.000" in h, h)
            close_all_modals(page)

            # ĐT đám mây cprendlg + mã SALE40 (server trả 300.000đ)
            st_prm_cp = build_mock_state(xmas_sale=True, xmas_sale_pct=20, xmas_sale_v=91, xmas_sale_renew_v=128, promo_price=300_000, promo_discount=36_000)
            update_state(page, holder, st_prm_cp)
            page.evaluate("() => cpRenew('cp-1')")
            page.fill("#cprendlg [data-promo='cren']", "SALE40")
            page.click("#cprendlg [data-papply='cren']")
            page.wait_for_function("() => document.getElementById('crn-total').innerHTML.includes('300.000')", timeout=5000)
            h = page.locator("#crn-total").inner_html()
            ck("ĐT đám mây cprendlg + mã giảm giá: hiện đúng 300.000đ máy chủ trả (gạch 420.000đ)", "oldp" in h and "420.000" in h and "300.000" in h, h)
            close_all_modals(page)

            # Máy thật rlrdlg + mã SALE40 (server trả 150.000đ)
            st_prm_rl = build_mock_state(xmas_sale=True, xmas_sale_pct=20, xmas_sale_v=91, xmas_sale_renew_v=128, promo_price=150_000, promo_discount=18_000)
            update_state(page, holder, st_prm_rl)
            page.evaluate("() => REALSHOP.renew('rl-1')")
            page.fill("#rlrdlg [data-promo='rlr']", "SALE40")
            page.click("#rlrdlg [data-papply='rlr']")
            page.wait_for_function("() => document.getElementById('rlr-total').innerHTML.includes('150.000')", timeout=5000)
            h = page.locator("#rlr-total").inner_html()
            ck("Máy thật rlrdlg + mã giảm giá: hiện đúng 150.000đ máy chủ trả (gạch 210.000đ)", "oldp" in h and "210.000" in h and "150.000" in h, h)
            close_all_modals(page)

            # ===============================================================
            # CA 8: Tiếng Anh (LANG = "en")
            # ===============================================================
            print("6. Giao diện tiếng Anh (LANG = 'en')")
            st_en = build_mock_state(xmas_sale=True, xmas_sale_pct=20, xmas_sale_v=91, xmas_sale_renew_v=128, xmas_sale_by="tet")
            update_state(page, holder, st_en)
            page.evaluate("() => setLang('en')")

            page.evaluate("() => document.querySelector('[data-pcsrenew=\"pc-gpu-1\"]').click()")
            en_pcs = norm_txt(page.locator("#pcsdlg").inner_text())
            ck("Tiếng Anh — VPS GPU pcsdlg: hiện 'New Year sale 20% off — applies to renewals too' + giá giảm",
               "New Year sale 20% off" in en_pcs and "applies to renewals too" in en_pcs and "Renew GPU VPS" in en_pcs, en_pcs)
            close_all_modals(page)

            page.evaluate("() => cpRenew('cp-1')")
            en_cp = norm_txt(page.locator("#cprendlg").inner_text())
            ck("Tiếng Anh — ĐT đám mây cprendlg: hiện 'applies to renewals too'",
               "applies to renewals too" in en_cp, en_cp)
            close_all_modals(page)

            page.evaluate("() => openRenew('vps-1')")
            en_rn = norm_txt(page.locator("#rn-xsnote").inner_text())
            ck("Tiếng Anh — VPS renewdlg: hiện 'New Year sale 20% off — applies to renewals too'",
               "New Year sale 20% off" in en_rn and "applies to renewals too" in en_rn, en_rn)
            close_all_modals(page)

            # ===============================================================
            # CA 9: Không có lỗi JS trong console suốt phiên chạy
            # ===============================================================
            print("7. Kiểm tra lỗi JS trong console")
            ck("Không có lỗi JS (pageerror / console.error) suốt phiên kiểm thử", len(js_errors) == 0, js_errors)

            ctx.close()

            if shots_dir:
                print("8. Chụp 4 ảnh so sánh hộp Gia hạn VPS GPU (trước = HEAD, sau = hiện tại)")
                capture_screenshots(browser, shots_dir)

            browser.close()
    finally:
        srv.shutdown()

    elapsed = time.time() - t0
    print(f"\n== {OK[0]}/{OK[1]} đạt ({elapsed:.1f}s)")
    return 0 if OK[0] == OK[1] else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", help="Thư mục lưu 4 ảnh truoc-dt/sau-dt/truoc-mt/sau-mt.png")
    args = ap.parse_args()
    sys.exit(run_tests(shots_dir=args.shots))
