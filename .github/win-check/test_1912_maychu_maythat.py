# -*- coding: utf-8 -*-
"""19/12 · #351 + #352:
  A. Admin: máy chủ cài phone thật (engine=none / sw.channel=real) nằm ở tab Máy thật › 🖥️ Máy chủ, KHÔNG nằm trong tab ĐT đám mây;
     tổng + thanh làm hàng loạt của ĐT đám mây không tính máy chủ phone thật; nút trên thẻ vẫn chạy ở cả 2 khung.
  B. bang-may-that.pyw: bo cắm USB mà chưa bật Gỡ lỗi USB / đang ở Download mode → ghi đúng, không còn « không thấy »."""
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FAIL = 0


def ck(name, cond, detail=""):
    global FAIL
    FAIL += 0 if cond else 1
    print(f"  {'✓' if cond else '✗'} {name}" + (f" :: {detail}" if detail and not cond else ""))


src = open(os.path.join(ROOT, "windows", "bang-may-that.pyw"), encoding="utf-8").read()
a, b = src.index("def parse_usb_samsung("), src.index("def usb_samsung(")
c, d = src.index("def no_adb_text("), src.index("def fetch_github_file(")
ns = {"re": re}
exec(src[a:b] + src[c:d], ns)
m = ns["parse_usb_samsung"]([r"USB\VID_04E8&PID_6860\219CC0EF|OK", r"USB\VID_04E8&PID_685D\7&35&0&3|OK",
                             r"USB\VID_04E8&PID_685D\855FD2|OK", r"USB\VID_04E8&PID_6860&MI_00\8&1&0|OK", r"USB\VID_1A86&PID_7523\5|OK"])
ck("B1 đọc đúng bo Android / Download / ROM Box", m == {"219cc0ef": "android", "7&35&0&3": "download", "855fd2": "android"}, m)
ck("B2 câu hiển thị", "chưa bật Gỡ lỗi USB" in ns["no_adb_text"]("219CC0EF", m) and "Download" in ns["no_adb_text"]("7&35&0&3", m)
   and ns["no_adb_text"]("khac", m) == "✗ chưa cắm")

cm = open(os.path.join(ROOT, "windows", "cai-may-that.pyw"), encoding="utf-8").read()
fn = re.search(r"\ndef (\w+)\(info[^\n]*\n(?:(?!\ndef ).)*?bl_locked_now.*?(?=\n\n\ndef )", cm, re.S)
env = {"home_text": lambda i: "✅ CloudBlue", "_bat_pct": lambda i: 90, "ROOT_MIN_BAT": 30}
exec(fn.group(0), env)
todo = lambda **k: env[fn.group(1)](dict({"usb_state": "device", "model_id": "s9", "db": {"status": "ready"}, "has_baseline": True, "root_supported": True}, **k), True)   # noqa: E731
ck("C1 #350: máy chưa mở khoá → báo rõ + chỉ nút Root", "CÒN KHOÁ" in todo(bl_locked_now=True) and "Root + Magisk" in todo(bl_locked_now=True))
ck("C2 máy đã mở khoá → vẫn tự root; máy đã root → xong", "tự root" in todo() and "đủ root" in todo(rooted=True, has_magisk=True, bl_locked_now=True))

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None
    print("  (bỏ qua phần A: máy này không có Playwright)")

if sync_playwright:
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    def node(i, name, **x):
        n = dict(id=i, name=name, enabled=True, engine="mumu", ram_total=64, cpu_total=32, cap_ram=60, cap_cpu=60, alloc_ram=20, alloc_cpu=16,
                 phones=5, limit_pct=85, updated_at=now, last_seen=now, seen_at=now, created_at=now,
                 metrics={"cpu_pct": 20, "ram_used": 10, "sw": {"ver": "a", "upd": 1, "at": 1}})
        n.update(x)
        return n
    dev = lambda i, node_, phone: {"id": i, "model_id": "s10", "label": i, "node": node_, "serial": i, "status": "rented" if phone else "ready",   # noqa: E731
                                   "phone_id": phone, "online": True, "last_seen": now, "info": "{}", "phone": None}
    real = {"name": "BlueReal", "on": True, "max_days": 90, "seen": [], "devices": [dev("d1", "win93", "p1"), dev("d2", "win93", None)],
            "models": [{"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "cpu": 8, "price_day": 6000, "active": True, "sort": 1}]}
    init = {"admin": True, "db": {"product_list": [], "products": [], "profiles": [], "cloud_phones": [], "cloud_nodes": [
        node("win1", "Server 1"), node("win93", "Server 18", engine="none", phones=0),
        node("win90", "Server thu", engine="", phones=0, metrics={"cpu_pct": 5, "ram_used": 8, "sw": {"ver": "b", "upd": 2, "at": 2, "channel": "real"}})]}}
    html = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
    fake = open(os.path.join(ROOT, "winpc", "tests", "web", "fake_supabase.js"), encoding="utf-8").read()

    def route(r):
        u = r.request.url
        if u.split("#")[0].split("?")[0] == "https://cloudblue.test/admin":
            return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        if "supabase-js" in u:
            return r.fulfill(status=200, content_type="application/javascript", body=fake)
        return r.fulfill(status=204, body="")

    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 1440, "height": 1000}, locale="vi-VN")
        ctx.add_init_script("window.__FAKE_INIT = %s; window.__FAKE_HOOK = { admin_real_state: () => (%s) }; try { localStorage.setItem('br_lang','vi'); "
                            "localStorage.setItem('br_lite','1'); } catch (e) {}" % (json.dumps(init), json.dumps(real)))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("**/*", route)
        pg.goto("https://cloudblue.test/admin", wait_until="load")
        pg.wait_for_function("typeof window.rlNodeCnt === 'function'", timeout=15000)
        pg.wait_for_timeout(1200)
        ids = lambda s: pg.eval_on_selector_all(s + " .node", "a => a.map(x => x.dataset.node)")   # noqa: E731
        pg.evaluate("() => setTab('cloud')")
        pg.evaluate("() => refreshNodes()")
        pg.wait_for_timeout(500)
        tot = pg.text_content("#cpa-nodesum") or ""
        ck("A1 ĐT đám mây chỉ còn máy chủ giả lập", ids("#cpa-nodes") == ["win1"], ids("#cpa-nodes"))
        ck("A2 tổng ĐT đám mây không tính máy chủ phone thật", tot.startswith("1 server") and "2 máy chủ phone thật" in tot, tot)
        ck("A3 thẻ máy chủ giả lập giữ nguyên (ô tick + phần đã cấp)", pg.locator("#cpa-nodes [data-nsel]").count() == 1
           and "Đã" in (pg.text_content("#cpa-nodes .nc.ram") or ""))
        pg.evaluate("() => setTab('real')")
        pg.wait_for_selector('#rla-subtabs button[data-rlsub="servers"]', timeout=8000)
        pg.wait_for_timeout(500)
        ck("A4 chưa bấm 🖥️ Máy chủ thì không chen vào tab khác", not pg.is_visible("#rl-srv"))
        pg.click('#rla-subtabs button[data-rlsub="servers"]')
        pg.wait_for_timeout(700)
        ck("A5 máy chủ phone thật ở tab Máy thật › 🖥️ Máy chủ", pg.is_visible("#rl-nodes") and ids("#rl-nodes") == ["win93", "win90"], ids("#rl-nodes"))
        card = pg.text_content('#rl-nodes [data-node="win93"]') or ""
        ck("A6 ghi số máy thật + đang có khách, bỏ phần bán RAM/nhân", "2 máy thật · 1 đang có khách" in card and "Đã cấp" not in card
           and "Đã bán cho khách" not in card, card[:300])
        pg.click('#rl-nodes [data-nset="win93"]')
        ck("A7 nút ⚙ Cài đặt chạy trong tab Máy thật, không có ô làm hàng loạt", pg.is_visible("#nact-win93")
           and pg.locator("#rl-nodes [data-nsel]").count() == 0)
        if os.environ.get("CB_SHOT"):
            pg.screenshot(path=os.environ["CB_SHOT"])
        pg.click('#rla-subtabs button[data-rlsub="all"]')
        ck("A8 sang tab khác thì ẩn", not pg.is_visible("#rl-srv"))
        ck("A9 không lỗi script", not [e for e in errs if "odes" in e or "rlSrv" in e or "nodeIsReal" in e], errs[:3])
        br.close()

print("KẾT QUẢ:", "ĐẠT" if not FAIL else f"{FAIL} lỗi")
sys.exit(1 if FAIL else 0)
