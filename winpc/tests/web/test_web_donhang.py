# -*- coding: utf-8 -*-
"""30/11a · 📦 "Đơn hàng" của khách KHÔNG tải nội dung hàng đã giao trong danh sách (hàng clone kèm cookie nặng tới hàng chục MB / khách —
   mỗi lần mở là máy dữ liệu gom cả trăm MB, treo 30/11 09:12). Nội dung chỉ tải khi bấm Tải .txt / Copy / Xem, mỗi đơn 1 lần.
   + bảng doanh thu theo dịch vụ ở Tổng quan: đọc lại tối đa 3 phút / lần, ⟳ Tải lại mới đọc ngay.
   Chrome thật (Playwright) + Supabase giả. python3 winpc/tests/web/test_web_donhang.py [blueroblox-site/index.html]"""
import datetime, json, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
ORIGIN = "https://cloudblue.test"
OK = FAIL = 0
FAKE = open(os.path.join(HERE, "fake_supabase.js"), encoding="utf-8").read()
ME = "00000000-0000-4000-8000-000000000001"


def iso(sec): return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=sec)).isoformat()


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


SMALL = "\n".join(f"user{i}:pass{i}:cookie{i}" for i in range(1, 6))
BIG = "\n".join(f"acc{i}:pw{i}:" + "c" * 60 for i in range(1, 4001))                # ~290.000 ký tự · 4.000 dòng
ORDERS = [
    {"id": "o-big", "user_id": ME, "product_id": "p1", "product_name": "Clone VIP", "qty": 4000, "total": 400000, "status": "done", "days": 0, "created_at": iso(-600), "items": BIG},
    {"id": "o-small", "user_id": ME, "product_id": "p1", "product_name": "Clone thường", "qty": 5, "total": 5000, "status": "done", "days": 0, "created_at": iso(-900), "items": SMALL},
    {"id": "o-wait", "user_id": ME, "product_id": "p1", "product_name": "Clone chờ", "qty": 2, "total": 2000, "status": "pending", "days": 0, "created_at": iso(-300), "items": "Đang chờ shop giao hàng"},
    {"id": "o-other", "user_id": "khac", "product_id": "p1", "product_name": "Của người khác", "qty": 1, "total": 1, "status": "done", "days": 0, "created_at": iso(-100), "items": "BIMAT"},
]
DB = {"product_list": [], "products": [], "settings": [{"id": 1, "data": {}}], "topups": [], "orders": ORDERS, "vps_machines": [], "pc_machines": [], "cloud_phones": [], "cloud_nodes": []}
INIT = """
window.__FAKE_INIT = %s;
window.__FAKE_HOOK = { admin_stats: () => ({ generated_at: '10:00 30/11/2026', revenue_total: 1, customers: 1, top_products: [] }),
  admin_rev_services: () => ({ ok: true, rows: [{ p: 'month', svc: 'cp', kind: 'new', n: 2, amt: 50000 }], at: new Date().toISOString() }),
  admin_rev_list: () => ([]) };
try { localStorage.setItem('br_lang', 'vi'); } catch (e) {}
"""


def page_for(pw, admin):
    br = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None, args=["--no-sandbox"])
    ctx = br.new_context(viewport={"width": 1300, "height": 900}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
    ctx.add_init_script(INIT % json.dumps({"admin": admin, "db": DB}))
    page = ctx.new_page(); errors = []
    page.on("pageerror", lambda e: errors.append(str(e).splitlines()[0][:300]))
    html = open(HTML, encoding="utf-8").read()

    def route(r):
        u = r.request.url
        if u.split("#")[0].split("?")[0] in (ORIGIN + "/admin", ORIGIN + "/"): return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        if "supabase-js" in u: return r.fulfill(status=200, content_type="application/javascript", body=FAKE)
        return r.fulfill(status=204, body="")
    page.route("**/*", route)
    return br, page, errors


def main():
    with sync_playwright() as pw:
        print("1. khách mở Đơn hàng")
        br, page, errors = page_for(pw, False)
        page.goto(ORIGIN + "/", wait_until="load"); page.wait_for_timeout(2500)
        page.evaluate("() => { window.__dl = []; window.downloadTxt = (n, t) => window.__dl.push([n, t.length, t.split('\\n').length]); __FAKE.calls.length = 0; openOrders(); }")
        page.wait_for_timeout(900)
        calls = page.evaluate("() => __FAKE.calls.filter(c => c.kind === 'from' && c.table === 'orders').map(c => c.cols)")
        ck("danh sách đơn: xin đúng các cột cần, KHÔNG xin * và không có cột items", any("product_name" in c and "items" not in c and "*" not in c for c in calls) and "*" not in calls, calls)
        ck("ghi chú đơn chờ tải riêng (chỉ id, status, items của đơn chưa giao)", "id,status,items" in calls, calls)
        st = page.evaluate("""() => ({ pre: [...document.querySelectorAll('#or-list pre')].map(p => p.textContent.length), kept: myOrders.map(o => [o.id, typeof o.items]),
            t: document.getElementById('or-list').innerText.replace(/\\s+/g, ' ') })""")
        ck("chưa bấm gì: trang không giữ nội dung hàng (thẻ <pre> rỗng, myOrders không có items của đơn đã giao)",
           all(n == 0 for n in st["pre"]) and ["o-big", "undefined"] in st["kept"] and ["o-small", "undefined"] in st["kept"], st["kept"])
        ck("đơn đã giao ghi '✓ Đã giao' + đủ 3 nút · đơn chờ vẫn hiện ghi chú · không lẫn đơn người khác",
           "✓ Đã giao" in st["t"] and "Đang chờ shop giao hàng" in st["t"] and "BIMAT" not in st["t"] and "Của người khác" not in st["t"]
           and page.evaluate("() => ['dl', 'cp', 'view'].every(k => document.querySelector(`#or-list [data-${k}='o-small']`))"), st["t"][:500])

        print("2. bấm Xem / Tải .txt / Copy")
        page.evaluate("() => { __FAKE.calls.length = 0; document.querySelector(\"#or-list [data-view='o-small']\").click(); }"); page.wait_for_timeout(500)
        v = page.evaluate("""() => ({ pre: document.getElementById('opre-o-small').textContent, hid: document.getElementById('opre-o-small').hidden,
            okt: document.querySelector("#or-list [data-view='o-small']").closest('.oi').querySelector('.okt').textContent,
            btn: document.querySelector("#or-list [data-view='o-small']").textContent,
            calls: __FAKE.calls.filter(c => c.kind === 'from' && c.table === 'orders').map(c => [c.cols, JSON.stringify(c.eq)]) })""")
        ck("Xem: tải đúng 1 đơn đó (select items, id = o-small) → hiện đủ 5 dòng, nhãn '✓ 5 tài khoản', nút thành 'Ẩn'",
           v["pre"] == SMALL and v["hid"] is False and v["okt"] == "✓ 5 tài khoản" and "Ẩn" in v["btn"] and v["calls"] == [["items", '[["id","o-small"]]']], v)
        page.evaluate("() => { __FAKE.calls.length = 0; document.querySelector(\"#or-list [data-view='o-small']\").click(); document.querySelector(\"#or-list [data-dl='o-small']\").click(); }")
        page.wait_for_timeout(400)
        v2 = page.evaluate("() => ({ hid: document.getElementById('opre-o-small').hidden, dl: window.__dl.slice(), n: __FAKE.calls.filter(c => c.table === 'orders').length })")
        ck("bấm lại Xem = ẩn · Tải .txt lấy đủ nội dung · KHÔNG tải lại từ máy dữ liệu (đã nhớ)", v2["hid"] is True and len(v2["dl"]) == 1 and v2["dl"][0][1] == len(SMALL) and v2["n"] == 0, v2)
        page.evaluate("() => { window.__dl = []; __FAKE.calls.length = 0; document.querySelector(\"#or-list [data-dl='o-big']\").click(); }"); page.wait_for_timeout(700)
        v3 = page.evaluate("""() => ({ dl: window.__dl.slice(), n: __FAKE.calls.filter(c => c.table === 'orders').length, pre: document.getElementById('opre-o-big').textContent.length,
            tail: document.getElementById('opre-o-big').textContent.slice(-90), okt: document.querySelector("#or-list [data-dl='o-big']").closest('.oi').querySelector('.okt').textContent })""")
        ck("đơn nặng (4.000 dòng): Tải .txt lấy ĐỦ 4.000 dòng, 1 lần tải", len(v3["dl"]) == 1 and v3["dl"][0][1] == len(BIG) and v3["dl"][0][2] == 4000 and v3["n"] == 1 and v3["okt"] == "✓ 4000 tài khoản", v3["dl"])
        ck("phần xem trên trang chỉ giữ 200.000 ký tự + dòng báo còn nữa (không làm đứng trình duyệt)", 200000 < v3["pre"] < 200200 and "còn nữa" in v3["tail"] and "4000 dòng" in v3["tail"], (v3["pre"], v3["tail"]))
        page.evaluate("() => { window.__cp = null; navigator.clipboard.writeText = t => { window.__cp = t.length; return Promise.resolve(); }; document.querySelector(\"#or-list [data-cp='o-big']\").click(); }")
        page.wait_for_timeout(300)
        ck("Copy đơn nặng: chép đủ cả nội dung", page.evaluate("() => window.__cp") == len(BIG))
        page.evaluate("() => { __FAKE.db.orders.find(o => o.id === 'o-small').items = ''; openOrders(); }"); page.wait_for_timeout(700)
        page.evaluate("() => document.querySelector(\"#or-list [data-dl='o-small']\").click()"); page.wait_for_timeout(400)
        ck("đơn đã giao mà trống nội dung → báo rõ, không tải file rỗng", "không có nội dung" in page.evaluate("() => document.getElementById('toast').textContent") and page.evaluate("() => window.__dl.length") == 1)
        ck("không lỗi JavaScript (khách)", not errors, errors)
        br.close()

        print("3. quản trị: bảng doanh thu theo dịch vụ đọc lại tối đa 3 phút / lần")
        br, page, errors = page_for(pw, True)
        page.goto(ORIGIN + "/admin", wait_until="load"); page.wait_for_timeout(2500)
        n0 = page.evaluate("() => __FAKE.calls.filter(c => c.kind === 'rpc' && c.name === 'admin_rev_services').length")
        ck("mở trang quản trị: gọi admin_rev_services đúng 1 lần", n0 == 1, n0)
        page.evaluate("() => { setTab('prod'); setTab('stats'); setTab('cust'); setTab('stats'); }"); page.wait_for_timeout(900)
        n1 = page.evaluate("() => ({ n: __FAKE.calls.filter(c => c.kind === 'rpc' && c.name === 'admin_rev_services').length, l: __FAKE.calls.filter(c => c.kind === 'rpc' && c.name === 'admin_rev_list').length, rows: document.querySelectorAll('#rsv-tb tr').length })")
        ck("bấm qua lại thẻ Tổng quan 2 lần: KHÔNG gọi lại (vẫn 1 lần), bảng vẫn vẽ", n1["n"] == 1 and n1["l"] <= 1 and n1["rows"] >= 1, n1)
        page.evaluate("() => document.getElementById('st-reload').click()"); page.wait_for_timeout(700)
        n2 = page.evaluate("() => __FAKE.calls.filter(c => c.kind === 'rpc' && c.name === 'admin_rev_services').length")
        ck("bấm ⟳ Tải lại: đọc lại ngay (2 lần)", n2 == 2, n2)
        page.evaluate("() => { RSV_AT = Date.now() - 181000; setTab('stats'); }"); page.wait_for_timeout(700)
        n3 = page.evaluate("() => __FAKE.calls.filter(c => c.kind === 'rpc' && c.name === 'admin_rev_services').length")
        ck("quá 3 phút: mở lại Tổng quan thì đọc lại (3 lần)", n3 == 3, n3)
        page.evaluate("() => { RSV_AT = 0; __FAKE.delay = 300; rsvLoad(); rsvLoad(); rsvLoad(true); }"); page.wait_for_timeout(1200)
        n4 = page.evaluate("() => __FAKE.calls.filter(c => c.kind === 'rpc' && c.name === 'admin_rev_services').length")
        ck("3 lệnh gọi dồn cùng lúc → chỉ 1 truy vấn bay tới máy dữ liệu (4 lần)", n4 == 4, n4)
        ck("không lỗi JavaScript (quản trị)", not errors, errors)
        br.close()
    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(0 if FAIL == 0 else 1)


main()
