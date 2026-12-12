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
  {id:'a2',cat:'clone',name:'Account Roblox',description:'Giao ngay',stock:30000,price:500,sort:2}];
  P[0].plans = [1, 3, 7, 15, 30].map((d, i) => ({days: d, price: [150000, 200000, 330000, 650000, 1500000][i]})); P[0].features = ['DUAL 2686V4', 'RAM 128GB', 'VGA 1080-8GB', 'NVME 512GB', 'NETWORK 1000 MBPS'];
  SITE.home = {tier: {a1: 'main', a2: 'main'}, order: []}; renderGrid(); }"""
ROWS = """() => [...document.querySelectorAll('#grid .m3-row')].map(r => { const b = r.getBoundingClientRect(), th = r.querySelector('.thumb').getBoundingClientRect(),
  bt = r.querySelector('.btn.main'), bb = bt.getBoundingClientRect(), h3 = r.querySelector('h3').getBoundingClientRect(), pr = r.querySelector('.m3p').getBoundingClientRect();
  const hit = document.elementFromPoint(bb.left + bb.width / 2, bb.top + bb.height / 2), cs = getComputedStyle(r), bf = getComputedStyle(r, '::before');
  return { cls: r.className, x: Math.round(b.left), y: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height), thumbTop: th.top, nameTop: h3.top, priceTop: pr.top, btnTop: bb.top, btnH: Math.round(bb.height),
           hit: hit === bt || bt.contains(hit), anim: cs.animationName, bal: bf.backgroundImage.slice(0, 24), balH: bf.height, strAnim: getComputedStyle(r, '::after').animationName, strMask: getComputedStyle(r, '::after').webkitMaskImage, strH: getComputedStyle(r, '::after').height, nameColor: getComputedStyle(r.querySelector('h3')).color,
           btnBg: getComputedStyle(bt).backgroundColor }; })"""


def classic(s):
    """12/12a VTX2 (#109): khách đã đăng nhập mặc định dùng giao diện mới — trang Thuê máy chia MỖI SẢN PHẨM 1 MỤC (có đầu mục), nên các thẻ
       không còn đứng chung 1 hàng. Các ý 'thẻ đứng cạnh nhau / thẳng hàng / 2 cột' là bố cục của giao diện cũ → đo ở cb_ui=classic (giao diện cũ
       Y NGUYÊN như trước). Giao diện mới kiểm ở test_web_vtx2.py (vẫn thẻ khinh khí cầu, ảnh → tên → giá → nút, nút mua bấm được)."""
    s.page.evaluate("() => { try { localStorage.setItem('cb_ui', 'classic'); } catch (e) {} }"); s.page.reload(wait_until="load"); s.page.wait_for_timeout(2400)


def main():
    html = open(HTML, encoding="utf-8").read()
    ck("có khối kiểu mới", 'id="skycss"' in html and "web-3.26" in html)
    ck("không đổi hàm vẽ sản phẩm", "function m3RowCloud()" in html and "function renderGrid()" in html and html.count('id="grid"') == 1)
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        print("1. máy tính")
        s = R.Site(br, html); classic(s); s.page.evaluate(FILL); s.page.wait_for_timeout(500)
        s.page.evaluate("() => document.getElementById('shop').scrollIntoView()"); s.page.wait_for_timeout(300)
        rows = s.page.evaluate(ROWS)
        ck("vẽ đủ các thẻ chính", len(rows) >= 3, rows)
        ck("các thẻ đứng cạnh nhau thành cột", len({r["x"] for r in rows}) == len(rows) and all(r["w"] <= 341 for r in rows), rows)
        ck("trong thẻ: ảnh → tên → giá → nút, từ trên xuống", all(r["thumbTop"] < r["nameTop"] < r["priceTop"] < r["btnTop"] for r in rows), rows)
        ck("nút mua không bị hình trang trí che, bấm được", all(r["hit"] for r in rows), rows)
        ck("nút cao vừa phải", all(36 <= r["btnH"] <= 64 for r in rows), rows)
        ck("mỗi thẻ có khinh khí cầu (thẻ Nổi bật quả to hơn)", all(r["bal"].startswith('url("data:image/svg') and r["balH"] == ("139px" if "feat" in r["cls"] else "108px") for r in rows), rows)
        ck("dây khinh khí cầu hiện rõ (không bị lớp neon cũ che / chạy đè)", all(r["strAnim"] == "none" and r["strMask"] == "none" and r["strH"] == ("40px" if "feat" in r["cls"] else "36px") for r in rows), rows)
        nf = [r for r in rows if "feat" not in r["cls"]]; ft = [r for r in rows if "feat" in r["cls"]]
        ck("web-3.27: các thẻ thường thẳng hàng trên và cao bằng nhau; đúng 1 thẻ Nổi bật, cao hơn và nhô lên trên như bản thiết kế",
           len({r["y"] for r in nf}) == 1 and len({r["h"] for r in nf}) == 1 and len(ft) == 1 and ft[0]["y"] < nf[0]["y"] and ft[0]["h"] > nf[0]["h"], [(r["cls"], r["y"], r["h"]) for r in rows])
        pl = s.page.evaluate("""() => ({ plans: [...document.querySelectorAll('#grid .m3-row .m3-plans')].map(e => getComputedStyle(e).display), n: document.querySelectorAll('#grid .m3-plan').length,
            feats: [...document.querySelectorAll('#grid .m3-row')].map(r => [...r.querySelectorAll('.feats span')].filter(e => e.getBoundingClientRect().height > 0).length),
            desc: [...document.querySelectorAll('#grid .m3-row .pdesc')].filter(e => e.getBoundingClientRect().height > 0).length })""")
        ck("web-3.27: thẻ gọn — ô gói và mô tả dài không hiện trong thẻ (gói vẫn còn để chọn trong hộp mua), tối đa 4 dòng tính năng",
           pl["n"] == 5 and all(d == "none" for d in pl["plans"]) and max(pl["feats"]) == 4 and pl["desc"] == 0, pl)
        ck("mỗi loại sản phẩm một màu nút", len({r["btnBg"] for r in rows}) == len(rows), rows)
        ck("khách đã tắt hiệu ứng → không chuyển động", all(r["anim"] == "none" for r in rows), rows)
        st = s.page.evaluate("""() => ({ scene: !!document.querySelector('#shop .sk-scene'), sea: !!document.querySelector('footer .sk-sea svg.sk-whale'),
            intro: [...document.querySelectorAll('#gioi-thieu .sk-ic h3')].map(e => e.textContent), after: document.getElementById('shop').nextElementSibling.id,
            pe: getComputedStyle(document.querySelector('.sk-scene')).pointerEvents + getComputedStyle(document.querySelector('.sk-sea')).pointerEvents })""")
        ck("có cảnh trời và biển, không chặn chuột", st["scene"] and st["sea"] and st["pe"] == "nonenone", st)
        ck("mục giới thiệu ngay dưới Sản phẩm, đủ 4 loại, không có tài khoản game",
           st["after"] == "gioi-thieu" and len(st["intro"]) == 4 and all(k in " ".join(st["intro"]) for k in ("Cloud Phone", "VPS GPU", "BlueReal", "VPS NVMe")) and "Roblox" not in " ".join(st["intro"]), st)
        s.page.evaluate("() => { document.documentElement.classList.remove('lite', 'lite-man'); }"); s.page.wait_for_timeout(200)
        ck("bật hiệu ứng → thẻ trôi + viền neon chạy quanh thẻ + quầng sáng nhịp", all(r["anim"] == "sk-float2, nrun2, nglow" for r in s.page.evaluate(ROWS)), [r["anim"] for r in s.page.evaluate(ROWS)])
        hv = s.page.evaluate("() => { const r = document.querySelector('#grid .m3-row:not(.feat)'); r.scrollIntoView({block: 'center'}); const b = r.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
        s.page.mouse.move(hv[0], hv[1]); s.page.wait_for_timeout(500)
        z1 = s.page.evaluate("() => getComputedStyle(document.querySelector('#grid .m3-row:not(.feat)')).scale"); s.page.mouse.move(5, 5); s.page.wait_for_timeout(1000)
        z2 = s.page.evaluate("() => getComputedStyle(document.querySelector('#grid .m3-row:not(.feat)')).scale")
        ck("web-3.28: rê chuột vào thẻ sản phẩm → thẻ phóng to; rời chuột → về như cũ", z1 == "1.06" and (z2 == "none" or abs(float(z2) - 1) < .01), (z1, z2))
        s.page.emulate_media(reduced_motion="reduce"); s.page.wait_for_timeout(200)
        ck("web-3.30: máy bật 'giảm chuyển động' (Windows tắt Animation effects) → thẻ VẪN bay + neon vẫn chạy (shop muốn luôn bật; tắt bằng nút ✨ Hiệu ứng)",
           all("sk-float2" in r["anim"] and "nrun2" in r["anim"] for r in s.page.evaluate(ROWS)), s.page.evaluate(ROWS)[:1])
        s.page.emulate_media(reduced_motion="no-preference")
        s.page.evaluate("() => { document.documentElement.dataset.theme = 'dark'; }"); s.page.wait_for_timeout(200)
        ck("chế độ tối: chữ trên thẻ vẫn màu đậm", all(r["nameColor"] == "rgb(23, 51, 92)" for r in s.page.evaluate(ROWS)), s.page.evaluate(ROWS)[:1])
        s.page.evaluate("() => setLang('en')"); s.page.wait_for_timeout(400)
        en = s.page.evaluate("() => [document.querySelector('#gioi-thieu h2').textContent, document.querySelector('#gioi-thieu .sk-ic h3').textContent]")
        ck("tiếng Anh: mục giới thiệu đổi theo", en == ["What can you rent at CloudBlue?", "What is a Cloud Phone?"], en)
        s.page.evaluate("() => document.querySelector('#grid .m3-row.cloud .btn.main').click()"); s.page.wait_for_timeout(600)
        ck("bấm Thuê ngay không báo lỗi trang", not s.errors, s.errors)
        s.ctx.close()
        print("1b. web-3.27: cả trang cùng chủ đề trời + biển")
        s2 = R.Site(br, html); s2.page.evaluate("() => { try { localStorage.setItem('br_theme', 'dark'); } catch (e) {} }"); s2.page.reload(wait_until="load"); s2.page.wait_for_timeout(2400)
        th = s2.page.evaluate("""() => { const cs = e => getComputedStyle(e), q = s => document.querySelector(s);
          return { theme: document.documentElement.dataset.theme, seg: cs(q('#theme-seg')).display !== 'none', body: cs(document.body).backgroundImage.slice(-90), title: cs(q('#cat-title')).color, pay: cs(q('#pay')).backgroundColor,
                   modal: cs(q('#modal')).backgroundColor, h1: cs(q('#h-title')).color }; }""")
        ck("web-3.28: khách đã chọn chế độ Tối → giữ Tối; nút Sáng/Tối hiện lại", th["theme"] == "dark" and th["seg"], th)
        ck("chế độ Tối = bầu trời đêm: nền xanh đêm, chữ 'Sản phẩm' sáng, các mục là kính tối, hộp thoại nền tối",
           "rgb(8, 20, 51)" in th["body"] and th["title"] == "rgb(234, 242, 255)" and th["pay"] == "rgba(14, 32, 76, 0.6)" and "168, 212, 246" not in th["modal"], th)
        s2.page.evaluate(FILL); s2.page.wait_for_timeout(300)
        rs = s2.page.evaluate("""() => { const r = document.querySelector('#grid .m3-row'), d = document.createElement('div'); d.className = 'restock'; d.innerHTML = 'Hàng mới về sau <b>1 ngày 09:41:38</b>'; r.querySelector('.info').appendChild(d);
          const cs = getComputedStyle, lum = c => { const m = c.match(/[\\d.]+/g).map(Number); return (0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]) / 255; };
          return { t: lum(cs(d).color), b: lum(cs(d.querySelector('b')).color), price: lum(cs(document.querySelector('#grid .m3-row .price')).color), goldhi: cs(document.getElementById('shop')).getPropertyValue('--gold-hi').trim() !== cs(document.documentElement).getPropertyValue('--gold-hi').trim() }; }""")
        ck("web-3.29: chế độ Tối — chữ trong thẻ sản phẩm (ô hẹn giờ về hàng, giá) vẫn đậm, đọc được trên nền trắng", rs["t"] < .45 and rs["b"] < .3 and rs["price"] < .3 and rs["goldhi"], rs)
        s2.page.click('#theme-seg button[data-t="light"]'); s2.page.wait_for_timeout(300)
        th2 = s2.page.evaluate("() => [document.documentElement.dataset.theme, localStorage.getItem('br_theme')]")
        ck("bấm nút Sáng → về nền trời xanh, nhớ lựa chọn", th2 == ["light", "light"], th2)
        s2.page.evaluate(FILL); s2.page.wait_for_timeout(400)
        pg = s2.page.evaluate("""() => { const q = s => document.querySelector(s), cs = e => getComputedStyle(e);
          return { body: cs(document.body).backgroundImage.slice(0, 40), video: !!q('#m3-bgv') || !!q('.m3h-win video'), racks: document.querySelectorAll('.m3h-win svg.hsc .rk rect').length,
                   seaFooter: !!q('footer > .sk-sea svg.sk-whale'), seaShop: !!q('#shop .sk-sea'), deco: document.querySelectorAll('.dz > .dk-deco').length,
                   decoPe: [...document.querySelectorAll('.dk-deco')].every(d => cs(d).pointerEvents === 'none'), pay: cs(q('#pay')).backgroundColor, feat: [...document.querySelectorAll('#grid > .m3-row.feat')].map(r => [...r.classList].filter(c => !/^nr-(off|scroll)$/.test(c)).join(' ')) }; }   /* 12/12 nr-off = cờ tạm (thẻ ngoài màn) → bỏ qua */""")
        ck("nền cả trang là trời xanh", pg["body"].startswith("linear-gradient(rgb(191, 228, 255)"), pg["body"])
        ck("đầu trang: cảnh máy chủ trên mây (SVG), không còn video nền", not pg["video"] and pg["racks"] >= 4, pg)
        ck("biển nằm ở chân trang (không còn trong mục Sản phẩm)", pg["seaFooter"] and not pg["seaShop"], pg)
        ck("5 mục có mây / khinh khí cầu trang trí, không chặn chuột", pg["deco"] == 5 and pg["decoPe"], pg)
        ck("các mục là tấm kính trắng", pg["pay"] == "rgba(255, 255, 255, 0.6)", pg["pay"])
        ck("thẻ Nổi bật mặc định = Điện thoại đám mây", pg["feat"] == ["m3-row cloud feat"], pg["feat"])
        tabs = s2.page.evaluate("""() => { scrollTo(0, document.getElementById('shop').getBoundingClientRect().top + scrollY - 20);
          return [...document.querySelectorAll('#cats > *')].map(b => { const r = b.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return h === b || b.contains(h); }); }""")
        ck("khinh khí cầu (kể cả quả to của thẻ Nổi bật) không che ô lọc loại sản phẩm", len(tabs) >= 2 and all(tabs), tabs)
        f2 = s2.page.evaluate("() => { SITE.home.feat = 'a1'; renderGrid(); const a = [...document.querySelectorAll('#grid > .m3-row.feat')].map(r => r.className); SITE.home.feat = ''; renderGrid(); return [a, document.querySelectorAll('#grid > .m3-row.feat').length]; }")
        ck("admin chọn sản phẩm khác làm Nổi bật → thẻ đó to; bỏ chọn → không thẻ nào to", f2 == [["m3-row vps feat"], 0], f2)
        s2.page.evaluate("() => openBuy('a1', 30)"); s2.page.wait_for_timeout(500)
        dl = s2.page.evaluate("""() => { const m = document.getElementById('modal'), d = m.querySelector('.dlg'), cs = getComputedStyle, lite = cs(m).backgroundColor; document.documentElement.classList.remove('lite', 'lite-man');
          return { lite, bg: cs(m).backgroundColor, rad: cs(d).borderTopLeftRadius, desc: cs(document.getElementById('m-desc')).color, plans: document.querySelectorAll('#m-plans button').length }; }""")
        ck("hộp mua: nền trời mờ, khung bo tròn, chữ mô tả đọc được, chọn gói ngày ngay trong hộp",
           dl["lite"] == "rgba(196, 228, 250, 0.9)" and dl["bg"] == "rgba(168, 212, 246, 0.62)" and dl["rad"] == "26px" and max(int(x) for x in dl["desc"][4:-1].split(",")[:3]) < 170 and dl["plans"] == 5, dl)
        ck("không lỗi trang", not s2.errors, s2.errors); s2.ctx.close()
        print("1c. admin: nút ⭐ Nổi bật (lưu trong SITE.home.feat)")
        _d = R.json.dumps
        def _seed(o, *a, **k):
            if isinstance(o, dict) and "db" in o and "admin" in o: o["db"]["settings"] = [{"id": 1, "data": {}}]
            return _d(o, *a, **k)
        R.json.dumps = _seed
        try: s3 = R.Site(br, html, admin=True)
        finally: R.json.dumps = _d
        s3.page.evaluate("() => { openAdmin(); }"); s3.page.wait_for_timeout(1200); s3.page.evaluate("() => { setTab('prod'); hmLoad(true); }"); s3.page.wait_for_timeout(600)
        a0 = s3.page.evaluate("() => ({ids: HM.map(h => h.id), feat: HM.feat, on: document.querySelectorAll('#hm-list .hm-ft.on').length, n: document.querySelectorAll('#hm-list .hm-ft').length})")
        ck("mỗi dòng có nút ⭐ Nổi bật; mặc định đang chọn Điện thoại đám mây", a0["n"] == len(a0["ids"]) >= 1 and a0["feat"] == "cloudphone" and a0["on"] == 1, a0)
        i = a0["ids"].index("cloudphone"); s3.page.click('#hm-list [data-hmf="%d"]' % i); s3.page.wait_for_timeout(150)
        a1 = s3.page.evaluate("() => ({feat: HM.feat, dirty: hmDirty()})")
        ck("bấm lần nữa → bỏ Nổi bật (đang sửa dở)", a1 == {"feat": "", "dirty": True}, a1)
        s3.page.click("#hm-save"); s3.page.wait_for_timeout(1500)
        a2 = s3.page.evaluate("() => ({site: SITE.home && SITE.home.feat, cls: document.getElementById('hm-msg').className, msg: document.getElementById('hm-msg').textContent.slice(0, 90), feat: document.querySelectorAll('#grid > .m3-row.feat').length, dirty: hmDirty()})")
        ck("Lưu → máy chủ nhận, trang chủ không còn thẻ to", a2["site"] == "" and "ok" in a2["cls"] and a2["feat"] == 0 and not a2["dirty"], a2)
        i = s3.page.evaluate("() => HM.findIndex(h => h.id === 'cloudphone')"); s3.page.click('#hm-list [data-hmf="%d"]' % i); s3.page.wait_for_timeout(120)
        b1 = s3.page.evaluate("() => HM.feat"); s3.page.click('#hm-list [data-hmt="%d"][data-t="sub"]' % i); s3.page.wait_for_timeout(120)
        b2 = s3.page.evaluate("() => [HM.feat, HM.find(h => h.id === 'cloudphone').tier]")
        ck("chọn ⭐ rồi chuyển sang Phụ → tự bỏ Nổi bật (dòng Phụ không có thẻ to)", b1 == "cloudphone" and b2 == ["", "sub"], (b1, b2))
        ck("không lỗi trang (admin)", not s3.errors, s3.errors); s3.ctx.close()
        print("2. điện thoại")
        s = R.Site(br, html); classic(s); s.page.set_viewport_size({"width": 390, "height": 844}); s.page.evaluate(FILL); s.page.wait_for_timeout(600)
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
