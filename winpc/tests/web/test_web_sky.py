# -*- coding: utf-8 -*-
"""web-3.26 (03/12) — giao diện mới của mục Sản phẩm: trời + biển, mỗi sản phẩm một cột được khinh khí cầu nâng, chuyển động nhẹ,
   mục giới thiệu "… là gì?". Chỉ là CSS + hình trang trí nên phải chắc: thẻ xếp dọc, nút mua vẫn bấm được, điện thoại không tràn ngang,
   tắt chuyển động khi khách tắt hiệu ứng / máy bật "giảm chuyển động", chế độ tối vẫn đọc được. Chrome thật (Playwright) + Supabase giả.
   python3 winpc/tests/web/test_web_sky.py [blueroblox-site/index.html]"""
import os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_web_bluereal as R

HTML = sys.argv[1] if len(sys.argv) > 1 else R.HTML
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


FILL = """() => { P = [{id:'a1',cat:'vps',name:'VPS GPU BLUE',description:'Máy chủ riêng có card đồ hoạ',stock:286,price:42778,sort:1,hot:true},
  {id:'a2',cat:'clone',name:'Account Roblox',description:'Giao ngay',stock:30000,price:500,sort:2}]; renderGrid(); }"""
ROWS = """() => [...document.querySelectorAll('#grid .m3-row')].map(r => { const b = r.getBoundingClientRect(), th = r.querySelector('.thumb').getBoundingClientRect(),
  bt = r.querySelector('.btn.main'), bb = bt.getBoundingClientRect(), h3 = r.querySelector('h3').getBoundingClientRect(), pr = r.querySelector('.m3p').getBoundingClientRect();
  const hit = document.elementFromPoint(bb.left + bb.width / 2, bb.top + bb.height / 2), cs = getComputedStyle(r), bf = getComputedStyle(r, '::before');
  return { cls: r.className, x: Math.round(b.left), y: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height), thumbTop: th.top, nameTop: h3.top, priceTop: pr.top, btnTop: bb.top, btnH: Math.round(bb.height),
           hit: hit === bt || bt.contains(hit), anim: cs.animationName, bal: bf.backgroundImage.slice(0, 24), balH: bf.height, strAnim: getComputedStyle(r, '::after').animationName, strMask: getComputedStyle(r, '::after').webkitMaskImage, strH: getComputedStyle(r, '::after').height, nameColor: getComputedStyle(r.querySelector('h3')).color,
           btnBg: getComputedStyle(bt).backgroundColor }; })"""


def main():
    html = open(HTML, encoding="utf-8").read()
    ck("có khối kiểu mới", 'id="skycss"' in html and "web-3.26" in html)
    ck("không đổi hàm vẽ sản phẩm", "function m3RowCloud()" in html and "function renderGrid()" in html and html.count('id="grid"') == 1)
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        print("1. máy tính")
        s = R.Site(br, html); s.page.evaluate(FILL); s.page.wait_for_timeout(500)
        s.page.evaluate("() => document.getElementById('shop').scrollIntoView()"); s.page.wait_for_timeout(300)
        rows = s.page.evaluate(ROWS)
        ck("vẽ đủ các thẻ chính", len(rows) >= 3, rows)
        ck("các thẻ đứng cạnh nhau thành cột", len({r["x"] for r in rows}) == len(rows) and all(r["w"] < 330 for r in rows), rows)
        ck("trong thẻ: ảnh → tên → giá → nút, từ trên xuống", all(r["thumbTop"] < r["nameTop"] < r["priceTop"] < r["btnTop"] for r in rows), rows)
        ck("nút mua không bị hình trang trí che, bấm được", all(r["hit"] for r in rows), rows)
        ck("nút cao vừa phải", all(36 <= r["btnH"] <= 64 for r in rows), rows)
        ck("mỗi thẻ có khinh khí cầu", all(r["bal"].startswith('url("data:image/svg') and r["balH"] == "108px" for r in rows), rows)
        ck("dây khinh khí cầu hiện rõ (không bị lớp neon cũ che / chạy đè)", all(r["strAnim"] == "none" and r["strMask"] == "none" and r["strH"] == "36px" for r in rows), rows)
        ck("mỗi loại sản phẩm một màu nút", len({r["btnBg"] for r in rows}) == len(rows), rows)
        ck("khách đã tắt hiệu ứng → không chuyển động", all(r["anim"] == "none" for r in rows), rows)
        st = s.page.evaluate("""() => ({ scene: !!document.querySelector('#shop .sk-scene'), sea: !!document.querySelector('#shop .sk-sea svg.sk-whale'),
            intro: [...document.querySelectorAll('#gioi-thieu .sk-ic h3')].map(e => e.textContent), after: document.getElementById('shop').nextElementSibling.id,
            pe: getComputedStyle(document.querySelector('.sk-scene')).pointerEvents + getComputedStyle(document.querySelector('.sk-sea')).pointerEvents })""")
        ck("có cảnh trời và biển, không chặn chuột", st["scene"] and st["sea"] and st["pe"] == "nonenone", st)
        ck("mục giới thiệu ngay dưới Sản phẩm, đủ 4 loại, không có tài khoản game",
           st["after"] == "gioi-thieu" and len(st["intro"]) == 4 and all(k in " ".join(st["intro"]) for k in ("Cloud Phone", "VPS GPU", "BlueReal", "VPS NVMe")) and "Roblox" not in " ".join(st["intro"]), st)
        s.page.evaluate("() => { document.documentElement.classList.remove('lite', 'lite-man'); }"); s.page.wait_for_timeout(200)
        ck("bật hiệu ứng → thẻ trôi nhẹ", all(r["anim"] == "sk-float" for r in s.page.evaluate(ROWS)))
        s.page.emulate_media(reduced_motion="reduce"); s.page.wait_for_timeout(200)
        ck("máy bật 'giảm chuyển động' → đứng yên", all(r["anim"] == "none" for r in s.page.evaluate(ROWS)))
        s.page.emulate_media(reduced_motion="no-preference")
        s.page.evaluate("() => { document.documentElement.dataset.theme = 'dark'; }"); s.page.wait_for_timeout(200)
        ck("chế độ tối: chữ trên thẻ vẫn màu đậm", all(r["nameColor"] == "rgb(23, 51, 92)" for r in s.page.evaluate(ROWS)), s.page.evaluate(ROWS)[:1])
        s.page.evaluate("() => setLang('en')"); s.page.wait_for_timeout(400)
        en = s.page.evaluate("() => [document.querySelector('#gioi-thieu h2').textContent, document.querySelector('#gioi-thieu .sk-ic h3').textContent]")
        ck("tiếng Anh: mục giới thiệu đổi theo", en == ["What can you rent at CloudBlue?", "What is a Cloud Phone?"], en)
        s.page.evaluate("() => document.querySelector('#grid .m3-row.cloud .btn.main').click()"); s.page.wait_for_timeout(600)
        ck("bấm Thuê ngay không báo lỗi trang", not s.errors, s.errors)
        s.ctx.close()
        print("2. điện thoại")
        s = R.Site(br, html); s.page.set_viewport_size({"width": 390, "height": 844}); s.page.evaluate(FILL); s.page.wait_for_timeout(600)
        s.page.evaluate("() => document.getElementById('grid').scrollIntoView()"); s.page.wait_for_timeout(300)
        rows = s.page.evaluate(ROWS); ov = s.page.evaluate("() => [document.documentElement.scrollWidth, innerWidth]")
        ck("không tràn ngang", ov[0] <= ov[1] + 1, ov)
        ck("2 cột trên điện thoại", len(rows) >= 3 and rows[0]["y"] and len({r["x"] for r in rows}) == 2 and all(r["w"] < 200 for r in rows), rows)
        ck("nút không bị kéo cao", all(36 <= r["btnH"] <= 64 for r in rows) and all(r["h"] < 620 for r in rows), rows)
        ck("khinh khí cầu thu nhỏ", all(r["balH"] == "79px" for r in rows), rows)
        s.page.set_viewport_size({"width": 340, "height": 700}); s.page.wait_for_timeout(300)
        ck("máy rất hẹp → 1 cột", len({r["x"] for r in s.page.evaluate(ROWS)}) == 1)
        ck("không lỗi trang", not s.errors, s.errors)
        s.ctx.close(); br.close()
    print("\n%d/%d đạt" % (OK, OK + FAIL)); sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
