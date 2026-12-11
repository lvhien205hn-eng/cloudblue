# -*- coding: utf-8 -*-
"""11/12k · #97 (chủ shop 16:56): "mặc định app mobi hay pc hay wed thì mặc định chọn là adr 12 trước còn 9 hoặc 15 khách chọn thì mới qua …
   khách cứ nhầm vào adr9 lắm lúc app của adr9 nó k chạy đc". Bảng thuê điện thoại đám mây trên web nay CHỌN SẴN Android 12 (thứ tự ô vẫn theo
   admin); 12 hết chỗ / bảo trì / không bán → bản đầu tiên còn chỗ. Chrome thật (Playwright) + Supabase giả.
   python3 winpc/tests/web/test_web_and12.py [blueroblox-site/index.html]"""
import json, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_web_bluereal as R

HTML = sys.argv[1] if len(sys.argv) > 1 else R.HTML
OK = FAIL = 0
PR = {"android_versions": "9,12,15", "min_ram": 1, "min_cpu": 1, "max_ram": 16, "max_cpu": 16, "android_limits": {"9": {"ram": 8, "cpu": 8}, "12": {"ram": 16, "cpu": 16}, "15": {"ram": 16, "cpu": 16}}}
ROOM = {"online": True, "free_ram": 100, "free_cpu": 100, "rooms": [[60, 60], [40, 40]]}
FULL = {"online": True, "free_ram": 0, "free_cpu": 0, "rooms": [[0, 0]]}
OFF = {"online": False, "free_ram": 0, "free_cpu": 0, "rooms": []}


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


SETUP = """async ([pr, st]) => {
  Object.assign(window.__FAKE.db.cloudphone_pricing[0], pr);
  window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, { cloudphone_status: () => st });
  CPpricing = null; CPstatus = null; await cpLoadPricing(); await cpLoadStatus();
}"""
OPEN = """async () => { await openCpOrder(); await new Promise(r => setTimeout(r, 300));
  const on = [...document.querySelectorAll('#cp-and [data-and]')].filter(b => b.classList.contains('on')).map(b => b.dataset.and);
  const chips = [...document.querySelectorAll('#cp-and [data-and]')].map(b => b.dataset.and + '|' + b.innerText.replace(/\\s+/g, ' ').trim());
  const sub = document.getElementById('cp-and-sub');
  return { sel: cpSel.android, on, chips, sub: sub ? sub.textContent : null }; }"""


def st(**v): return {"online": True, "android": v}


def main():
    html = open(HTML, encoding="utf-8").read()
    with sync_playwright() as pw:
        chrome = "/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None
        br = pw.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        print("1. khách mở bảng thuê điện thoại đám mây")
        s = R.Site(br, html); s.rich()
        s.js(SETUP, [PR, st(**{"9": ROOM, "12": ROOM, "15": ROOM})]); s.page.wait_for_timeout(200)
        ck("hằng số CP_AND_DEF = '12'", s.js("() => CP_AND_DEF") == "12")
        r = s.js(OPEN)
        ck("đủ chỗ cả 3 bản (admin xếp 9,12,15) → CHỌN SẴN Android 12, ô Android 12 sáng · thứ tự ô vẫn 9 · 12 · 15",
           r["sel"] == "12" and r["on"] == ["12"] and [c.split("|")[0] for c in r["chips"]] == ["9", "12", "15"], r)
        ck("chữ dưới ô Android 12 'Khuyên dùng', Android 9 'Bản cũ' (thôi ghi 'Ổn định · phổ biến')",
           any(c.startswith("12|") and "Khuyên dùng" in c for c in r["chips"]) and any(c.startswith("9|") and "Bản cũ" in c for c in r["chips"])
           and not any("Ổn định" in c for c in r["chips"]), r["chips"])
        ck("dòng gợi ý: 'Chưa chắc thì cứ để Android 12 (đã chọn sẵn)…' (thôi khuyên Android 9)",
           r["sub"] and "Chưa chắc thì cứ để Android 12 (đã chọn sẵn)" in r["sub"] and "Android 9" not in r["sub"], r["sub"])
        r2 = s.js("() => { document.querySelector('#cp-and [data-and=\"9\"]').click(); return cpSel.android; }")
        ck("khách tự bấm Android 9 → đổi sang 9 (không bị kéo về 12 khi vẽ lại)", r2 == "9" and s.js("() => { cpAndChips(); cpOrderUpd(); return cpSel.android; }") == "9", r2)
        ck("đơn gửi khi lỡ trống bản Android → p_android = Android 12 (cpBuy + cpBuyTest, trước gửi '9')",
           html.count("p_android: cpSel.android || CP_AND_DEF") == 2 and 'p_android: cpSel.android || "9"' not in html)

        s.js(SETUP, [PR, st(**{"9": ROOM, "12": FULL, "15": ROOM})]); s.page.wait_for_timeout(200)
        r = s.js(OPEN)
        ck("Android 12 hết chỗ → chọn bản đầu tiên còn chỗ theo thứ tự admin (9), ô 12 ghi 'Hết chỗ'",
           r["sel"] == "9" and any(c.startswith("12|") and "Hết chỗ" in c for c in r["chips"]), r)
        s.js(SETUP, [PR, st(**{"9": ROOM, "12": OFF, "15": ROOM})]); s.page.wait_for_timeout(200)
        ck("Android 12 bảo trì (máy chủ tắt) → bản còn chỗ đầu tiên", s.js(OPEN)["sel"] == "9")
        s.js(SETUP, [dict(PR, android_versions="15,12,9"), st(**{"9": ROOM, "12": ROOM, "15": ROOM})]); s.page.wait_for_timeout(200)
        r = s.js(OPEN)
        ck("admin xếp 15,12,9 → vẫn chọn sẵn 12 (không lấy ô đầu)", r["sel"] == "12" and r["on"] == ["12"], r)
        s.js(SETUP, [dict(PR, android_versions="9,15"), st(**{"9": ROOM, "15": ROOM})]); s.page.wait_for_timeout(200)
        r = s.js(OPEN)
        ck("admin không bán Android 12 (9,15) → ô đầu còn chỗ (9), dòng gợi ý trung tính", r["sel"] == "9" and r["sub"] == "Bấm để chọn bản Android cho máy.", r)
        s.js(SETUP, [PR, None]); s.page.wait_for_timeout(200)
        ck("máy chủ chưa báo chỗ theo từng bản (status trống) → vẫn chọn sẵn 12", s.js("() => cpAndPick()") == "12")

        print("2. bấm gói 16GB khi đang để Android 9 (9 tối đa 8GB)")
        s.js(SETUP, [dict(PR, android_versions="9,15,12"), st(**{"9": ROOM, "12": ROOM, "15": ROOM})]); s.page.wait_for_timeout(200)
        s.js(OPEN)
        r = s.js("""() => { SITE.cp_tiers = [{ id: 'g16', name: 'G16', ram: 16, cpu: 16, fps: 30, on: true }]; cpSel.android = '9';
                    cpTierPick('g16'); return [cpSel.android, cpSel.ram, cpSel.cpu]; }""")
        ck("gói chạy được trên 15 và 12 (admin xếp 15 trước) → chuyển sang Android 12, RAM 16 · 16 nhân", r == ["12", 16, 16], r)
        s.js(SETUP, [dict(PR, android_versions="9,15,12"), st(**{"9": ROOM, "12": FULL, "15": ROOM})]); s.page.wait_for_timeout(200)
        s.js(OPEN)
        r = s.js("() => { SITE.cp_tiers = [{ id: 'g16', name: 'G16', ram: 16, cpu: 16, fps: 30, on: true }]; cpSel.android = '9'; cpTierPick('g16'); return cpSel.android; }")
        ck("Android 12 hết chỗ cho gói đó → bản còn chỗ (15)", r == "15", r)

        print("3. máy miễn phí khoá 1 bản vẫn đúng")
        s.js(SETUP, [dict(PR, free_on=True, free_days=1, free_android="9"), st(**{"9": ROOM, "12": ROOM, "15": ROOM})]); s.page.wait_for_timeout(200)
        r = s.js("() => { cpSel.free = false; cpSel.android = '12'; cpSetFree(true); return [cpSel.android, cpFreeAnd(), cpAndPick()]; }")
        ck("admin đặt máy miễn phí = Android 9 → bật miễn phí vẫn về 9 (khoá cũ không đổi)", r == ["9", "9", "9"], r)
        ck("không lỗi trang (khách)", not s.errors, s.errors[:3]); s.ctx.close()

        print("4. admin · quà khuyến mãi")
        s = R.Site(br, html, admin=True, path="/admin"); s.js(SETUP, [PR, st(**{"9": ROOM, "12": ROOM, "15": ROOM})]); s.page.wait_for_timeout(300)
        r = s.js("() => { const a = document.getElementById('pg-and'); if (!a) return 'no-pg-and'; a.innerHTML = ''; prGiftOpts(); return a.value; }")
        ck("form quà máy (pg-and) mặc định Android 12", r == "12", r)
        ck("không lỗi trang (admin)", not s.errors, s.errors[:3]); s.ctx.close(); br.close()
    print("\n%d/%d đạt" % (OK, OK + FAIL)); sys.exit(1 if FAIL else 0)


if __name__ == "__main__": main()
