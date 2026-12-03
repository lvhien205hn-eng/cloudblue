# -*- coding: utf-8 -*-
"""web-3.25 (03/12) · SQL v82 — máy MIỄN PHÍ / dùng thử chỉ có 1 bản Android do admin đặt (cloudphone_pricing.free_android):
   khách đang nhận máy miễn phí bị khoá ở bản đó, chữ giới thiệu ghi rõ, admin có ô để tự chỉnh. Chrome thật (Playwright) + Supabase giả.
   python3 winpc/tests/web/test_web_freeand.py [blueroblox-site/index.html]"""
import json, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_web_bluereal as R

HTML = sys.argv[1] if len(sys.argv) > 1 else R.HTML
OK = FAIL = 0
PR = {"android_versions": "9,12,15", "free_on": True, "free_days": 1, "free_hours": 1, "free_need_topup": 60000, "free_max_ram": 6, "free_max_cpu": 5, "free_android": "12"}


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


SETUP = """async (pr) => { Object.assign(window.__FAKE.db.cloudphone_pricing[0], pr); CPpricing = null; await cpLoadPricing(); }"""


def main():
    html = open(HTML, encoding="utf-8").read()
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        print("1. khách nhận máy miễn phí")
        s = R.Site(br, html); s.js(SETUP, PR); s.page.wait_for_timeout(300)
        ck("giá đọc từ web có free_android = 12; chưa chọn miễn phí → không khoá bản nào",
           s.js("() => [String(CPpricing.free_android), (cpSel.free = false, cpFreeAnd()), cpAndWhy('15') === 'free']") == ["12", "", False])
        r = s.js("() => { cpSel.android = '15'; cpSel.ram = 8; cpSel.cpu = 8; cpSetFree(true); return [cpSel.android, cpSel.ram <= 6, cpSel.cpu <= 5, cpFreeAnd(), cpAndWhy('15'), cpAndWhy('9'), cpAndWhy('12') === 'free']; }")
        ck("bật 'nhận máy miễn phí' khi đang chọn Android 15 → tự chuyển sang Android 12, RAM ≤ 6, CPU ≤ 5; Android 9 / 15 bị khoá với lý do 'free'",
           r == ["12", True, True, "12", "free", "free", False], r)
        chips = s.js("() => { cpAndChips(); return [...document.querySelectorAll('#cp-and [data-and]')].map(b => b.dataset.and + '|' + b.disabled + '|' + (b.title || '') + '|' + b.innerText.replace(/\\s+/g, ' ')); }")
        ck("ô chọn hệ điều hành: Android 9 và 15 mờ + không bấm được, ghi 'Không có ở máy miễn phí'; Android 12 đang chọn, bấm được",
           len(chips) == 3 and all(("|true|" in c and "Máy miễn phí chỉ có Android 12" in c and "Không có ở máy miễn phí" in c) for c in chips if not c.startswith("12|"))
           and any(c.startswith("12|false|") for c in chips), chips)
        ck("lỡ gửi bản khác (sửa tay) → web chặn: 'Máy miễn phí chỉ có Android 12.'", s.js("() => { cpSel.android = '15'; const m = cpCheck(); cpSel.android = '12'; return m; }") == "Máy miễn phí chỉ có Android 12.")
        t = s.js("() => [cbTrialLim(CPpricing), cbTrialSmall(CPpricing), cbFreeText(CPpricing)]")
        ck("chữ giới thiệu ghi đủ mức mới: tối đa 6GB RAM · 5 nhân · Android 12 · 1 giờ · tài khoản đã nạp từ 60.000",
           all("6GB RAM · 5 nhân · Android 12" in x for x in t) and "1 giờ" in t[0] and "60.000" in t[1] and "60.000" in t[2], t)
        ck("tắt chọn miễn phí (thuê trả tiền) → mọi bản Android mở lại", s.js("() => { cpSetFree(false); return [cpFreeAnd(), cpAndWhy('15') === 'free', cpAndWhy('9') === 'free']; }") == ["", False, False])
        s.js(SETUP, {"free_android": None}); s.page.wait_for_timeout(200)
        ck("admin để trống ô Android → khách tự chọn như cũ, chữ không ghi bản Android",
           s.js("() => { cpSel.android = '15'; cpSetFree(true); return [cpSel.android, cpFreeAnd(), cbTrialLim(CPpricing).includes('Android')]; }") == ["15", "", False])
        s.js(SETUP, {"free_android": "7"}); s.page.wait_for_timeout(200)
        ck("admin đặt bản không còn bán (7) → không khoá khách vào bản không tồn tại", s.js("() => { cpSel.android = '15'; cpSetFree(true); return [cpSel.android, cpFreeAnd()]; }") == ["15", ""])
        ck("không lỗi trang (khách)", not s.errors, s.errors[:3]); s.ctx.close()

        print("2. admin")
        s = R.Site(br, html, admin=True, path="/admin"); s.js(SETUP, PR); s.page.wait_for_timeout(300)
        ck("admin nhận máy miễn phí để thử: KHÔNG bị khoá bản Android", s.js("() => { cpSel.android = '15'; cpSel.free = true; return [cpFreeAnd(), cpAndWhy('15') === 'free']; }") == ["", False])
        s.js("() => { window.__FAKE_HOOK.cloudphone_free_set = () => ({ ok: true }); }")
        upd = lambda: s.js("() => window.__FAKE.calls.filter(c => c.kind === 'from' && c.table === 'cloudphone_pricing' && c.op === 'update').map(c => c.val)")
        ck("form Miễn phí có ô '🤖 Bản Android của máy miễn phí'", s.js("() => !!document.getElementById('fr-android') && document.getElementById('fr-android').closest('label').innerText.includes('Bản Android của máy miễn phí')"))
        n0 = len(upd())
        s.js("() => { const g = (i, v) => { const e = document.getElementById(i); e.disabled = false; e.value = v; }; g('fr-days', 1); g('fr-hours', 1); g('fr-need', 60000); g('fr-ram', 6); g('fr-cpu', 5); g('fr-android', '7'); document.getElementById('fr-on').click(); }")
        s.page.wait_for_timeout(700)
        ck("nhập bản Android không có trong danh sách đang bán (7) → báo lỗi, KHÔNG lưu gì", len(upd()) == n0, upd()[n0:])
        s.js("() => { document.getElementById('fr-android').value = '12'; document.getElementById('fr-on').click(); }"); s.page.wait_for_timeout(1200)
        u = upd()[n0:]; rp = s.js("() => window.__FAKE.calls.filter(c => c.kind === 'rpc' && c.name === 'cloudphone_free_set').map(c => c.args).pop()")
        ck("nhập 12 → Lưu: RAM 6 / CPU 5 qua cloudphone_free_set; 1 giờ + mức nạp 60.000 + free_android = '12' ghi vào bảng giá",
           rp and rp.get("p_max_ram") == 6 and rp.get("p_max_cpu") == 5 and any(x.get("free_hours") == 1 and x.get("free_need_topup") == 60000 for x in u)
           and any(x.get("free_android") == "12" for x in u), (rp, u))
        n1 = len(upd())
        s.js("() => { document.getElementById('fr-android').value = ''; document.getElementById('fr-on').click(); }"); s.page.wait_for_timeout(1200)
        ck("xoá trống ô Android → lưu free_android = null (khách tự chọn lại)", any("free_android" in x and x["free_android"] is None for x in upd()[n1:]), upd()[n1:])
        n2 = len(upd())
        s.js("() => { const e = document.getElementById('fr-android'); e.disabled = true; e.value = '15'; document.getElementById('fr-on').click(); }"); s.page.wait_for_timeout(1200)
        ck("web chưa có cột (chưa chạy SQL v82, ô bị khoá) → bấm Lưu không đụng tới free_android", not any("free_android" in x for x in upd()[n2:]), upd()[n2:])
        ck("không lỗi trang (admin)", not s.errors, s.errors[:3]); s.ctx.close(); br.close()
    print("\n%d/%d đạt" % (OK, OK + FAIL)); sys.exit(1 if FAIL else 0)


if __name__ == "__main__": main()
