# -*- coding: utf-8 -*-
"""11/12m (#95): web hiện giá VPS NVMe / VPS GPU khớp app (Android 1.214 · PC 1.201) và máy chủ.
   - VPS NVMe: trừ CTV như máy chủ (vm_buy → buy_product trừ CTV); thẻ gói + gói ngày hiện giá đã trừ 🎄 Noel (SQL v91).
   - VPS GPU (hộp mua chung): gói ngày hiện giá đã trừ Noel, gạch giá trước giảm; hàng khác (không phải VPS GPU) giữ như cũ.
   Chrome thật (Playwright) + Supabase giả của kho (dùng lại Site / vm_data của test_web_vm.py); không gọi ra ngoài.
   python3 winpc/tests/web/test_web_vm_ctv_noel.py [blueroblox-site/index.html]"""
import os, sys, types
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
# Dùng lại Site / vm_data / dữ liệu giả của test_web_vm.py. File đó gọi main() ngay ở cuối (không có if __name__) → chỉ nạp phần trước "def main():".
_VM = os.path.join(HERE, "test_web_vm.py")
_src = open(_VM, encoding="utf-8").read()
T = types.ModuleType("test_web_vm_lib"); T.__file__ = _VM
exec(compile(_src[:_src.index("\ndef main():")], _VM, "exec"), T.__dict__)

OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


PRODS = [{"id": "p-vm", "cat": "vm", "name": "VPS ảo hoá · VPS 1-1", "price": 100000, "plans": [{"days": 30, "price": 100000}], "features": [], "hot": False,
          "sort": 901, "manual": True, "stock": 100000},
         {"id": "p-gpu", "cat": "vps", "name": "VPS GPU 1080", "price": 70000, "plans": [{"days": 7, "price": 70000}, {"days": 30, "price": 250000}], "features": [],
          "hot": False, "sort": 5, "manual": True, "stock": 5},
         {"id": "p-acc", "cat": "acc", "name": "Tài khoản thuê", "price": 20000, "plans": [{"days": 7, "price": 20000}, {"days": 30, "price": 60000}], "features": [],
          "hot": False, "sort": 6, "manual": True, "stock": 9}]


def setup(s, ctv=0, xs=0, bal=5000000):
    """ctv = % CTV (0 = khách thường) · xs = % Noel (0 = tắt) · bal = số dư."""
    s.js("""a => { const [ctv, xs, bal] = a, f = window.__FAKE.db.profiles[0];
      for (const o of [f, profile]) { o.balance = bal; if (ctv) { o.ctv_status = 'approved'; o.ctv_discount = ctv; } else { delete o.ctv_status; delete o.ctv_discount; } }
      SITE.xmas_sale = xs > 0; SITE.xmas_sale_v = 91; SITE.xmas_sale_pct = xs; SITE.xmas_sale_until = ''; renderUser(); }""", [ctv, xs, bal])
    s.page.wait_for_timeout(250)


def vm_open(s):
    s.js("() => document.querySelector('#grid .m3-row.vm').scrollIntoView({block: 'center'})"); s.page.wait_for_timeout(150)
    s.page.click('#grid .m3-row.vm .m3-box button[data-vmbuy]'); s.page.wait_for_timeout(400)
    tile = s.js("() => { const b = document.querySelector('#vms-plan [data-vmplan=\"vps1-1\"]'); return b ? b.innerText.replace(/\\s+/g, ' ').trim() : ''; }")
    days = s.js("() => [...document.querySelectorAll('#vms-days [data-vmdays]')].map(b => b.innerText.replace(/\\s+/g, ' ').trim())")
    return tile, days, s.txt("#vms-sum") or ""


def gpu_plans(s, pid):
    s.js("id => { try { closeBuy(); } catch (e) {} openBuy(id); }", pid); s.page.wait_for_timeout(400)
    return s.js("() => [...document.querySelectorAll('#m-plans button')].map(b => [(b.querySelector('b') || {}).innerText || '', (b.querySelector('s') || {}).innerText || '', (b.querySelector('small') || {}).innerText || ''])")


def main():
    html = open(T.HTML, encoding="utf-8").read()
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])

        print("1. VPS NVMe · CTV 10% + 🎄 Noel 5%: 100.000đ → CTV 90.000đ → Noel 85.500đ (khớp app + máy chủ)")
        s = T.Site(br, html, False, T.vm_data(), products=PRODS)
        setup(s, ctv=10, xs=5)
        tile, days, sm = vm_open(s)
        ck("thẻ gói VPS 1-1 hiện 85.500đ/tháng (trước web hiện 100.000đ: chưa trừ CTV, chưa trừ Noel)", "85.500đ/tháng" in tile and "100.000đ" not in tile, tile)
        ck("gói 30 ngày hiện 85.500đ", len(days) == 1 and "85.500đ" in days[0] and "100.000đ" not in days[0], days)
        ck("tổng: gạch 90.000đ (giá CTV) → 85.500đ · dòng 'Giảm giá Noel 5%: −4.500đ' · ghi 'CTV −10%' như app",
           "90.000đ" in sm and "85.500đ" in sm and "Giảm giá Noel 5%: −4.500đ" in sm and "CTV −10%" in sm, sm)
        ck("không báo lỗi trang", not s.errors, s.errors)
        s.close()

        print("2. Bấm Thanh toán với số dư 86.000đ: đủ cho giá CTV + Noel (85.500đ) → gọi vm_buy, không đòi nạp (bản cũ đòi 95.000đ)")
        s = T.Site(br, html, False, T.vm_data(), products=PRODS)
        setup(s, ctv=10, xs=5, bal=86000)
        vm_open(s)
        s.page.click("#vms-pay"); s.page.wait_for_timeout(900)
        calls = s.calls("vm_buy")
        ck("vm_buy {vps1-1, 30 ngày} được gọi đúng 1 lần", len(calls) == 1 and calls[0].get("p_plan") == "vps1-1" and calls[0].get("p_days") == 30, (calls, s.txt("#toast")))
        s.close()

        print("3. VPS NVMe · khách thường + Noel 5%: 100.000đ → 95.000đ, không có chữ CTV")
        s = T.Site(br, html, False, T.vm_data(), products=PRODS)
        setup(s, ctv=0, xs=5)
        tile, days, sm = vm_open(s)
        ck("thẻ gói 95.000đ/tháng · gói 30 ngày 95.000đ", "95.000đ/tháng" in tile and days and "95.000đ" in days[0], (tile, days))
        ck("tổng: gạch 100.000đ → 95.000đ · 'Giảm giá Noel 5%: −5.000đ' · không có 'CTV'", "100.000đ" in sm and "95.000đ" in sm and "−5.000đ" in sm and "CTV" not in sm, sm)
        s.close()

        print("4. VPS NVMe · khách thường + Noel TẮT: y như cũ (100.000đ, không gạch, không Noel)")
        s = T.Site(br, html, False, T.vm_data(), products=PRODS)
        setup(s, ctv=0, xs=0)
        tile, days, sm = vm_open(s)
        ck("thẻ gói 100.000đ/tháng · gói 30 ngày 100.000đ · tổng 100.000đ, không chữ Noel / CTV",
           "100.000đ/tháng" in tile and days and "100.000đ" in days[0] and "100.000đ" in sm and "Noel" not in sm and "CTV" not in sm, (tile, days, sm))
        s.close()

        print("5. VPS NVMe · CTV 10% + Noel TẮT: 90.000đ (máy chủ trừ CTV — trước web hiện 100.000đ)")
        s = T.Site(br, html, False, T.vm_data(), products=PRODS)
        setup(s, ctv=10, xs=0)
        tile, days, sm = vm_open(s)
        ck("thẻ gói 90.000đ/tháng · gói 30 ngày 90.000đ · tổng 90.000đ + 'CTV −10%', không Noel",
           "90.000đ/tháng" in tile and days and "90.000đ" in days[0] and "90.000đ" in sm and "CTV −10%" in sm and "Noel" not in sm, (tile, days, sm))
        s.close()

        print("6. VPS GPU (hộp mua): gói ngày trừ Noel như app, gạch giá trước giảm · hàng khác giữ như cũ")
        s = T.Site(br, html, False, T.vm_data(), products=PRODS)
        setup(s, ctv=0, xs=5)
        g = gpu_plans(s, "p-gpu")
        ck("VPS GPU · Noel 5%: 7 ngày gạch 70.000đ → 66.500đ · 30 ngày gạch 250.000đ → 237.500đ",
           len(g) == 2 and g[0][1] == "70.000đ" and "66.500đ" in g[0][2] and g[1][1] == "250.000đ" and "237.500đ" in g[1][2], g)
        a = gpu_plans(s, "p-acc")
        ck("hàng khác (tài khoản thuê): gói ngày không gạch, giữ giá như cũ (20.000đ · 60.000đ)",
           len(a) == 2 and a[0][1] == "" and a[0][2] == "20.000đ" and a[1][2] == "60.000đ", a)
        setup(s, ctv=10, xs=5)
        g = gpu_plans(s, "p-gpu")
        ck("VPS GPU · CTV 10% + Noel 5%: 7 ngày gạch 63.000đ → 59.850đ (CTV trước, Noel sau — như máy chủ)",
           len(g) == 2 and g[0][1] == "63.000đ" and "59.850đ" in g[0][2], g)
        setup(s, ctv=0, xs=0)
        g = gpu_plans(s, "p-gpu")
        ck("VPS GPU · Noel TẮT: y như cũ (70.000đ, không gạch)", len(g) == 2 and g[0][1] == "" and g[0][2] == "70.000đ", g)
        ck("không báo lỗi trang", not s.errors, s.errors)
        s.close()
        br.close()
    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
