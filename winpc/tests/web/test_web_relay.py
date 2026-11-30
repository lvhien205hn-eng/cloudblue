# -*- coding: utf-8 -*-
"""30/11a · 🛰 VPS TRUNG CHUYỂN TRONG NƯỚC trên web admin: thẻ máy chủ hiện trạng thái máy chủ tự báo · hộp 🛠 Quản lý bật / tắt + đổi mã FRP
   (SQL v73: web chỉ nhận trạng thái, không bao giờ nhận lại mã). Chrome thật (Playwright) + Supabase giả.
   python3 winpc/tests/web/test_web_relay.py [blueroblox-site/index.html]"""
import datetime, json, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
ORIGIN = "https://cloudblue.test"
OK = FAIL = 0
FAKE = open(os.path.join(HERE, "fake_supabase.js"), encoding="utf-8").read()


def iso(sec): return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=sec)).isoformat()


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


STUCK = {"name": "NVIDIA GeForce GTX 1080", "util": 95, "eff": 100, "clk": 139, "clk_max": 1974, "pwr": 10, "pwr_max": 180, "mem_used": 3324, "mem_total": 8192, "temp": 35, "stuck": True}
GOOD = {"name": "NVIDIA GeForce GTX 1070", "util": 15, "clk": 1700, "clk_max": 1987, "pwr": 60, "pwr_max": 230, "mem_used": 4907, "mem_total": 8192, "temp": 56}
BASEM = {"cpu_over": 1.8, "cpu_busy_pct": 85, "cpu_busy": False, "ram_over": 1, "ram_busy_pct": 98, "ram_busy": False, "disk_busy": False, "disk_busy_pct": 90,
         "gpu_busy_pct": 85, "vram_busy_pct": 90, "vram_busy": False, "full_pct": 100}
NEW = dict(BASEM, cpu_pct=6.7, cpu_avg5=7.6, ram_pct=33.4, ram_used=42.7, gpus=[STUCK], gpu_avg5=100, vram_avg5=40.6, gpu_busy=True, disk_data={"used": 101.9, "total": 466.7},
           running=9, cap_ram_full=112, cap_cpu_full=100, fill_pct=36.6, stop=["gpu_stuck"], cpu_threads=72, cpu_sockets=2, cpu_cores=36, cpu_groups=2,
           cpu_name="Intel(R) Xeon(R) CPU E5-2686 v4 @ 2.30GHz", cpu_rule=[100, 2, 4], cpu_sock_pct=[5.1, 8.4], swap_used=0.5, swap_total=24, base="https://s1.cloudblue.vn")
OLD = dict(BASEM, cpu_pct=43.6, cpu_avg5=42, ram_pct=27, ram_used=30.3, gpus=[GOOD], gpu_avg5=14.5, vram_avg5=59.6, gpu_busy=False, disk_data={"used": 58.4, "total": 466.7},
           running=4, cap_ram_full=112, cap_cpu_full=108, fill_pct=46.3, base="https://s2.cloudblue.vn")
ONE = dict(NEW, cpu_pct=51.0, cpu_avg5=50.2, cpu_busy=False, gpus=[GOOD], gpu_avg5=14, gpu_busy=False, stop=["cpu1"], cpu_sock_pct=[97.4, 4.6], cpu_hot5=97.4,
           cpu_hot_pct=95, base="https://s4.cloudblue.vn")
HOT = dict(NEW, cpu_pct=93.0, cpu_avg5=91.0, cpu_busy=True, gpus=[GOOD], gpu_avg5=14, gpu_busy=False, stop=["cpu"], cpu_sock_pct=[95.2, 90.1], swap_used=1.2,
           base="https://s3.cloudblue.vn")
NODES = [
    {"id": "win55", "name": "Server 8", "enabled": True, "updated_at": iso(-20), "created_at": iso(-9e5), "alloc_cpu": 31, "alloc_ram": 41, "cap_cpu": 31, "cap_ram": 41,
     "cpu_total": 72, "ram_total": 127.9, "limit_pct": 90, "phones": 9, "metrics": NEW},
    {"id": "win82", "name": "Server 9", "enabled": True, "updated_at": iso(-30), "created_at": iso(-8e5), "alloc_cpu": 50, "alloc_ram": 34, "cap_cpu": 108, "cap_ram": 112,
     "cpu_total": 56, "ram_total": 127.9, "limit_pct": 90, "phones": 5, "metrics": OLD},
    {"id": "win60", "name": "Server 10", "enabled": True, "updated_at": iso(-15), "created_at": iso(-7e5), "alloc_cpu": 60, "alloc_ram": 70, "cap_cpu": 60, "cap_ram": 112,
     "cpu_total": 72, "ram_total": 127.9, "limit_pct": 90, "phones": 14, "metrics": HOT},
    {"id": "win61", "name": "Server 11", "enabled": True, "updated_at": iso(-15), "created_at": iso(-6e5), "alloc_cpu": 48, "alloc_ram": 60, "cap_cpu": 48, "cap_ram": 112,
     "cpu_total": 72, "ram_total": 127.9, "limit_pct": 90, "phones": 12, "metrics": ONE},
]
DB = {"product_list": [], "products": [], "settings": [{"id": 1, "data": {}}], "topups": [], "orders": [], "vps_machines": [], "pc_machines": [],
      "cloud_phones": [], "cloud_nodes": NODES,
      "cloudphone_pricing": [{"id": 1, "android_versions": "12", "min_ram": 2, "min_cpu": 2, "max_ram": 16, "max_cpu": 32, "price_ram_gb_day": 300, "price_cpu_day": 350, "min_days": 1, "max_days": 90}]}
for _n, _r in (("win55", {"st": "on", "n": 55, "t": 1, "ver": "30/11a", "msg": "đang đi r1.example.net (n55)"}),
               ("win60", {"st": "err", "n": 60, "msg": "n60: đường qua VPS chưa thông — mã FRP không khớp với VPS <b>x</b>"}),
               ("win61", {"st": "err", "n": 61, "parked": 1, "msg": "n61: đường qua VPS không thông 2 lượt liền → TẠM quay về đường cũ"})):
    next(x for x in NODES if x["id"] == _n)["metrics"] = dict(next(x for x in NODES if x["id"] == _n)["metrics"], relay=_r)
INIT = """
window.__FAKE_INIT = %s;
window.__RL = { set: true, enabled: true, host: 'r1.example.net', port: 7000, has_token: true, has_addr: true, frp_ver: '0.61.1',
                nodes: [{ id: 'win55', via: true, relay: { st: 'on', n: 55 } }, { id: 'win60', via: false, relay: { st: 'err' } }, { id: 'win61', via: false }, { id: 'win82', via: false }] };
window.__RL_FAIL = %s;
window.__FAKE_HOOK = { admin_stats: () => ({ generated_at: '10:30 30/11/2026', revenue_total: 1, customers: 1, top_products: [] }),
  admin_relay_get: () => window.__RL_FAIL ? { data: null, error: { message: 'Could not find the function public.admin_relay_get' } } : window.__RL,
  admin_relay_set: a => { const p = a.p || {};
    if (p.token != null && String(p.token).length < 8) return { data: null, error: { message: 'RELAY_BAD_TOKEN' } };
    if (p.enabled != null) window.__RL.enabled = !!p.enabled;
    return window.__RL; } };
try { localStorage.setItem('br_lang', 'vi'); } catch (e) {}
"""
SECRET = "mã-frp-MỚI-rất-bí-mật"


def open_admin(pw, html, fail):
    br = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None, args=["--no-sandbox"])
    ctx = br.new_context(viewport={"width": 1500, "height": 1000}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
    ctx.add_init_script(INIT % (json.dumps({"admin": True, "db": DB}), "true" if fail else "false"))
    page = ctx.new_page(); errors = []
    page.on("pageerror", lambda e: errors.append(str(e).splitlines()[0][:300]))

    def route(r):
        u = r.request.url
        if u.split("#")[0].split("?")[0] in (ORIGIN + "/admin", ORIGIN + "/"): return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        if "supabase-js" in u: return r.fulfill(status=200, content_type="application/javascript", body=FAKE)
        return r.fulfill(status=204, body="")
    page.route("**/*", route)
    page.goto(ORIGIN + "/admin", wait_until="load"); page.wait_for_timeout(2500)
    page.evaluate("""() => { const b = document.querySelector("#adm-tabs button[data-tab='cloud']"); if (b && !b.offsetParent) for (const g of document.querySelectorAll('#adm-grp button[data-grp]')) { g.click(); if (b.offsetParent) break; } }""")
    page.click("#adm-tabs button[data-tab='cloud']"); page.wait_for_timeout(1500)
    page.click('#pane-cloud .subtabs button[data-sub="servers"]'); page.wait_for_timeout(800)
    return br, page, errors


def main():
    html = open(HTML, encoding="utf-8").read()
    with sync_playwright() as pw:
        br, page, errors = open_admin(pw, html, False)
        card = lambda i: page.evaluate("""id => { const c = document.querySelector(`#cpa-nodes .node[data-node="${id}"]`); if (!c) return null;
            return { t: c.innerText.replace(/\\s+/g, ' '), tips: [...c.querySelectorAll('[title]')].map(x => x.getAttribute('title')).join(' | '), html: c.innerHTML }; }""", i)
        rpc = lambda name: page.evaluate("n => window.__FAKE.calls.filter(c => c.kind === 'rpc' && c.name === n).map(c => c.args)", name)

        print("1. thẻ máy chủ")
        a, b, c, d = card("win55"), card("win60"), card("win61"), card("win82")
        ck("máy chủ đang đi VPS: dòng '🛰 VPS trong nước … đang đi · n55'", a and "🛰 VPS trong nước" in a["t"] and "đang đi · n55" in a["t"], a and a["t"][:500])
        ck("máy chủ chưa thông: dòng cảnh báo kèm lý do máy chủ báo", b and "🛰 VPS trong nước chưa thông — n60: đường qua VPS chưa thông — mã FRP không khớp" in b["t"], b and b["t"][:700])
        ck("lời máy chủ báo được thoát ký tự (không chèn được thẻ HTML)", b and "<b>x</b>" not in b["html"] and "&lt;b&gt;x&lt;/b&gt;" in b["html"])
        ck("VPS hỏng nhiều lượt: 'tạm về đường cũ'", c and "🛰 VPS trong nước tạm về đường cũ" in c["t"], c and c["t"][:700])
        ck("máy chủ bản cũ (chưa báo) → không có dòng VPS", d and "VPS trong nước" not in d["t"])

        print("2. hộp 🛠 Quản lý: xem · tắt / bật · đổi mã FRP")
        page.evaluate("""() => document.querySelector('#cpa-nodes .node[data-node="win55"] [data-nmanage]').click()"""); page.wait_for_timeout(900)
        st = page.inner_text("#rl-st")
        ck("mở hộp → hỏi admin_relay_get 1 lần, hiện 'đang bật · tên miền · 1/4 máy chủ đang đi VPS · chưa thông: win60'",
           len(rpc("admin_relay_get")) == 1 and page.is_visible("#nmg-rl") and "đang bật · r1.example.net · 1/4 máy chủ đang đi VPS" in st and "chưa thông: win60" in st
           and page.is_checked("#rl-on"), st)
        ck("ô mã FRP là ô mật khẩu, để trống (web không bao giờ nhận lại mã cũ)", page.get_attribute("#rl-tok", "type") == "password" and page.input_value("#rl-tok") == "")
        page.click("#rl-save"); page.wait_for_timeout(300)
        ck("chưa nhập mã mà bấm Lưu → nhắc, KHÔNG gọi web", rpc("admin_relay_set") == [] and "Nhập mã FRP mới" in page.inner_text("#toast"))
        page.fill("#rl-tok", "ngắn"); page.click("#rl-save"); page.wait_for_timeout(400)
        ck("mã quá ngắn → web từ chối, báo rõ, ô giữ nguyên để sửa", "8–200 ký tự" in page.inner_text("#toast") and page.input_value("#rl-tok") == "ngắn")
        page.fill("#rl-tok", SECRET); page.click("#rl-save"); page.wait_for_timeout(400)
        calls = rpc("admin_relay_set")
        ck("nhập mã mới + Lưu → admin_relay_set({token}) · xoá ô · báo máy chủ tự đổi theo", calls and calls[-1] == {"p": {"token": SECRET}} and page.input_value("#rl-tok") == ""
           and "tự đổi theo" in page.inner_text("#toast"), calls)
        ck("mã FRP không nằm lại ở đâu trên trang", SECRET not in page.content())
        page.click("#rl-on"); page.wait_for_timeout(400)
        calls = rpc("admin_relay_set")
        ck("bỏ tích → admin_relay_set({enabled:false}) · hiện 'ĐANG TẮT — mọi máy chủ đi đường cũ'", calls[-1] == {"p": {"enabled": False}} and "ĐANG TẮT" in page.inner_text("#rl-st")
           and not page.is_checked("#rl-on"), (calls[-1], page.inner_text("#rl-st")))
        page.click("#rl-on"); page.wait_for_timeout(400)
        ck("tích lại → admin_relay_set({enabled:true}) · về 'đang bật'", rpc("admin_relay_set")[-1] == {"p": {"enabled": True}} and "đang bật" in page.inner_text("#rl-st"))
        ck("không lỗi JavaScript", not errors, errors)
        br.close()

        print("3. web chưa chạy SQL v73")
        br, page, errors = open_admin(pw, html, True)
        page.evaluate("""() => document.querySelector('#cpa-nodes .node[data-node="win55"] [data-nmanage]').click()"""); page.wait_for_timeout(900)
        ck("hàm chưa có → ẩn cả khối VPS trung chuyển, hộp Quản lý vẫn dùng bình thường, không lỗi", not page.is_visible("#nmg-rl") and page.is_visible("#nmg-auto") and not errors, errors)
        br.close()
    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
