# -*- coding: utf-8 -*-
"""12/12a (#107–#111) · VTX2 G1 — giao diện "Ví Thẻ Xếp v2" cho khách ĐÃ ĐĂNG NHẬP trên web (blueroblox-site/index.html):
   thẻ ví đứng đầu → thanh cảnh báo hết hạn (đỏ ≤ 24 giờ · vàng ≤ 48 giờ) + nhắc theo mốc → chồng thẻ máy (thứ tự, ghim đỏ, ⋯ ĐỦ hành động cũ như renderCloud) ·
   cột "Thuê thêm máy" 4 tab · trang Thuê máy 4 mục + "Dịch vụ khác" · thanh menu dưới + sheet Tài khoản (điện thoại) ·
   đường dẫn nhanh #topup / #renew=<máy> / #renew=vps:<máy> / #rent=cp|gpu|vm|real · cb_ui=classic trả về giao diện cũ ·
   font Be Vietnam Pro (nét 700 / 800 tải được) · không lỗi console · ảnh Sáng / Tối 1320×820 và 390×844.
   Chrome thật (Playwright) + Supabase giả (fake_supabase.js, mượn HOOK / dữ liệu của test_web_bluereal.py); chỉ dữ liệu giả, không gọi ra ngoài.
   python3 winpc/tests/web/test_web_vtx2.py [blueroblox-site/index.html]
   SHOTS=<thư mục ảnh> · VTX_FONTS=<thư mục có BeVietnamPro-Medium/Bold/ExtraBold.ttf> (không có → chỉ kiểm font-family, bỏ phần tải nét chữ thật)"""
import json, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_web_bluereal as R                                       # noqa: E402  (HOOK máy thật, ME, iso, FAKE)

HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
ICON = os.path.join(os.path.dirname(os.path.abspath(HTML)), "icon-512.png")
ORIGIN = R.ORIGIN
SHOTS = os.environ.get("SHOTS") or "/tmp/shots-vtx2"
FONT_DIR = os.environ.get("VTX_FONTS") or ""
FONT_BASE = "https://fonts.gstatic.com/vtx2-test/"
FMAP = {400: "BeVietnamPro-Medium.ttf", 500: "BeVietnamPro-Medium.ttf", 600: "BeVietnamPro-Bold.ttf", 700: "BeVietnamPro-Bold.ttf", 800: "BeVietnamPro-ExtraBold.ttf"}
FONT_OK = bool(FONT_DIR) and all(os.path.isfile(os.path.join(FONT_DIR, f)) for f in set(FMAP.values()))
FONT_CSS = "".join("@font-face{font-family:'Be Vietnam Pro';font-style:normal;font-weight:%d;font-display:swap;src:url(%s%s) format('truetype')}\n" % (w, FONT_BASE, f)
                   for w, f in FMAP.items()) if FONT_OK else ""
D = 86400
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def pid(i): return "20000000-0000-4000-8000-%012d" % i


def ph(i, name, exp, status="active", **kw):
    r = {"id": pid(i), "name": name, "user_id": R.ME, "status": status, "android": "12", "ram": 8, "cpu": 8, "res": "720x1280", "fps": 30, "node": "n1",
         "container": "c%d" % i, "expires_at": R.iso(exp), "created_at": R.iso(-i * 3600), "is_free": False, "stream_url": "x"}
    r.update(kw); return r


P1, P2, P3, P4, P5, P6, P7 = (pid(i) for i in range(1, 8))
PHONES = [ph(1, "Máy 01", 12 * D + 3600), ph(2, "Máy 02", 18 * 3600), ph(3, "Máy 03", 40 * 3600, android="9", ram=2, cpu=2, pending_ram=4),
          ph(4, "Máy 04", -600, status="expired"),
          ph(5, "Máy farm thật", 6 * D, real_device="d1", real_model="s10", res="1440x3040", node="box1", container="real_d1"),
          ph(6, "Máy 06", 9 * D, status="error", replaces=pid(99), error="Đổi Android: máy chủ đầy, thử lại sau")]
SHARE_ID = "50000000-0000-4000-8000-000000000001"
SHARED = [ph(7, "Máy 07 được chia sẻ", 5 * D, shared=True, share_id=SHARE_ID, owner_name="banA", user_id="00000000-0000-4000-8000-000000000009")]
ORDER = ["Máy 04", "Máy 02", "Máy 03", "Máy 01", "Máy farm thật", "Máy 07 được chia sẻ", "Máy 06"]     # đỏ (sớm nhất trước) → vàng → đang chạy → còn lại
VPS_ID = "30000000-0000-4000-8000-000000000001"
VPS = [{"id": VPS_ID, "user_id": R.ME, "machine_name": "VPS-A1", "product_name": "VPS GPU BLUE", "product_id": "p-gpu", "status": "active",
        "expires_at": R.iso(2 * D), "plan_days": 7, "created_at": R.iso(-3 * D)}]
PRODUCTS = [{"id": "p-gpu", "cat": "vps", "name": "VPS GPU BLUE", "price": 360000, "plans": [{"days": 7, "price": 360000}, {"days": 30, "price": 1500000}],
             "features": ["GTX 1080", "RAM 32GB"], "hot": True, "sort": 1, "manual": True, "stock": 5, "manual_stock": 5},
            {"id": "p-vm", "cat": "vm", "name": "VPS ảo hoá · VPS 2-4", "price": 240000, "plans": [{"days": 30, "price": 240000}], "features": [], "hot": False, "sort": 901,
             "manual": True, "stock": 100000}]
PRICING = [{"id": 1, "android_versions": "9,12,15", "min_ram": 2, "min_cpu": 2, "max_ram": 16, "max_cpu": 16, "price_ram_gb_day": 300, "price_cpu_day": 350, "min_days": 1, "max_days": 90}]
VM_SHOP = {"sell": True, "admin": False, "reinstall_max": 3, "grace_days": 3,
           "plans": [{"id": "vps2-4", "name": "VPS 2-4", "cores": 2, "ram_mb": 4096, "disk_gb": 20, "note": "", "prices": [{"days": 30, "price": 240000}], "free": True}],
           "images": [{"id": "win10ltsc", "name": "Windows 10 LTSC 2021 (nhẹ)", "min_disk": 20, "min_ram": 2048, "ready": True}]}
PX_SHOP = {"sell": True, "admin": False, "prices": {"v6": {"1": {"30": 80000}}, "v4": {"2": {"30": 90000}}}, "port": 18899, "max_qty": 20, "note": "", "fb4": False,
           "grace_h": 24, "v": 63, "stock": {"v6": {"1": 3}, "v4": {"2": 4}}}
HOOK = """(() => { const V = window.__VTXT, c = v => JSON.parse(JSON.stringify(v));
  window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
    cp_shared_with_me: () => c(V.shared),
    vm_shop_info: () => c(V.vm), vm_my: () => ({ items: [], images: [] }),
    px_shop_info: () => c(V.px), px_my: () => ({ sell: true, grace_h: 24, v: 63, items: [] }),
  }); })();"""
NOTIF = """try { window.__NREQ = 0; window.__NPERM = 'default';
  Object.defineProperty(Notification, 'permission', { configurable: true, get: () => window.__NPERM });
  Notification.requestPermission = function (cb) { window.__NREQ++; window.__NPERM = 'granted'; if (typeof cb === 'function') cb('granted'); return Promise.resolve('granted'); };
} catch (e) {}"""
REC_NAMES = ["cpOpenApp", "cpRenew", "cpRename", "cpCancel", "cpUpgrade", "cpDisk", "cpSwitch", "cpFps", "cpShareOpen", "cpShareRevoke",
             "openTopup", "openOffers", "openOrders", "openCloud", "openCpOrder", "openBuy", "openBlue"]
REC = """(names) => { window.__CALLS = []; for (const n of names) { window[n] = function () { window.__CALLS.push([n].concat([].slice.call(arguments).map(a => a === undefined ? null : a))); }; } }"""
CARDS = """() => [...document.querySelectorAll('#vtx-list .vcard')].map(c => ({ id: c.dataset.vid, nm: c.querySelector('.vc-nm').innerText.trim(), cls: c.className, hid: c.hidden,
           cd: ((c.querySelector('.vc-head [data-cd]') || {}).innerText || '').trim(), right: (c.querySelector('.vc-r') || {}).innerText || '' }))"""
PAIRS = """root => { const A = ['cpopen','cprenew','cprename','cpcancel','cpup','cpdisk','cpswitch','cpfps','cpshare','shleave','cbswretry'], out = [];
  for (const e of root.querySelectorAll('*')) { for (const a of A) if (e.hasAttribute('data-' + a)) out.push(a + '=' + e.getAttribute('data-' + a));
    if (e.tagName === 'A' && /^\\/play\\.html/.test(e.getAttribute('href') || '')) out.push('href=' + e.getAttribute('href')); }
  return out; }"""
VN = "/[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]/i"


class Site:
    def __init__(self, browser, html, vp=(1320, 820), theme="light", classic=False, phones=None, shared=None, path="/", lite=True, wait=2600, lang="vi"):
        self.errors = []; self.console = []; self.answer = None
        self.ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        db = {"product_list": PRODUCTS, "products": PRODUCTS, "cloud_phones": PHONES if phones is None else phones, "pc_machines": [], "vps_machines": VPS,
              "cloudphone_pricing": PRICING}
        ls = {"br_lang": lang, "br_theme": theme}
        if lite: ls["br_lite"] = "1"
        if classic: ls["cb_ui"] = "classic"
        data = {"shared": SHARED if shared is None else shared, "vm": VM_SHOP, "px": PX_SHOP}
        self.ctx.add_init_script("window.__FAKE_INIT = %s; %s window.__VTXT = %s; %s %s try { const o = %s; for (const k in o) localStorage.setItem(k, o[k]); } catch (e) {}"
                                 % (json.dumps({"admin": False, "db": db}), R.HOOK, json.dumps(data), HOOK, NOTIF, json.dumps(ls)))
        self.page = self.ctx.new_page(); self.html = html; self.fake = open(R.FAKE, encoding="utf-8").read()
        self.icon = open(ICON, "rb").read() if os.path.isfile(ICON) else None
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append("pageerror: " + str(e).splitlines()[0][:300]))
        self.page.on("console", lambda m: self.console.append(m.text[:300]) if m.type == "error" else None)
        self.page.on("dialog", self.on_dialog)
        self.page.goto(ORIGIN + path, wait_until="load")
        self.page.wait_for_timeout(wait)

    def on_dialog(self, d):
        if self.answer is not None: d.accept(self.answer if d.type == "prompt" else None); return
        self.errors.append("DIALOG: " + d.message[:200]); d.dismiss()

    def route(self, route):
        u = route.request.url; base = u.split("#")[0].split("?")[0]
        if base == ORIGIN + "/": return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        if "supabase-js" in u: return route.fulfill(status=200, content_type="application/javascript", body=self.fake)
        if base == ORIGIN + "/icon-512.png" and self.icon: return route.fulfill(status=200, content_type="image/png", body=self.icon)
        if u.startswith("https://fonts.googleapis.com/css2") and FONT_CSS:
            return route.fulfill(status=200, content_type="text/css; charset=utf-8", body=FONT_CSS, headers={"Access-Control-Allow-Origin": "*"})
        if u.startswith(FONT_BASE) and FONT_OK:
            f = os.path.join(FONT_DIR, os.path.basename(base))
            if os.path.isfile(f): return route.fulfill(status=200, content_type="font/ttf", body=open(f, "rb").read(), headers={"Access-Control-Allow-Origin": "*"})
        return route.fulfill(status=204, body="")

    def js(self, expr, arg=None): return self.page.evaluate(expr, arg)
    def txt(self, sel): return self.js("q => { const e = document.querySelector(q); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; }", sel)
    def vis(self, sel): return self.js("q => { const e = document.querySelector(q); if (!e) return false; const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; }", sel)
    def shot(self, name, full=False): os.makedirs(SHOTS, exist_ok=True); self.page.screenshot(path=os.path.join(SHOTS, name), full_page=full)
    def rich(self, n=1250000):
        self.js("async (n) => { window.__FAKE.db.profiles[0].balance = n; await loadProfile(); renderUser(); }", n); self.page.wait_for_timeout(300)
    def ready(self, n=7, t=9000):
        try: self.page.wait_for_function("n => document.querySelectorAll('#vtx-list .vcard').length === n", arg=n, timeout=t)
        except Exception: pass
    def rec(self): self.js(REC, REC_NAMES)
    def last(self): return self.js("() => (window.__CALLS || []).slice(-1)[0] || null")
    def calls(self, name): return self.js("n => (window.__FAKE.calls || []).filter(c => c.kind === 'rpc' && c.name === n).map(c => c.args)", name)
    def card_open(self, i):
        self.js("id => { const c = document.querySelector('#vtx-list .vcard[data-vid=\"' + id + '\"]'); if (c && !c.classList.contains('open')) c.querySelector('.vc-head').click(); }", i)
        self.page.wait_for_timeout(350)
    def menu_click(self, i, sel):
        self.card_open(i)
        self.page.click('#vtx-list .vcard[data-vid="%s"] [data-vtx="more"]' % i); self.page.wait_for_timeout(250)
        self.page.click('#vtx-list .vcard[data-vid="%s"] .vc-menu %s' % (i, sel)); self.page.wait_for_timeout(300)
    def close(self): self.ctx.close()


SHOPCARDS = """async () => { const out = [], fr = () => new Promise(f => requestAnimationFrame(() => requestAnimationFrame(f)));
  for (const r of document.querySelectorAll('#grid > .m3-row')) { const bt = r.querySelector('.btn.main'); if (!bt) continue;
    r.scrollIntoView({ block: 'center', behavior: 'instant' }); await fr();
    const bb = bt.getBoundingClientRect(), h = document.elementFromPoint(bb.left + bb.width / 2, bb.top + bb.height / 2);
    const th = r.querySelector('.thumb'), h3 = r.querySelector('h3'), pr = r.querySelector('.m3p'), T = e => e.getBoundingClientRect().top;
    out.push([r.className, h === bt || bt.contains(h), th && h3 && pr ? T(th) < T(h3) && T(h3) < T(pr) && T(pr) < bb.top : null]); }
  return out; }"""


def fonts_ok(s):
    return s.js("""async () => { try { await document.fonts.ready; } catch (e) {}
      return { c700: document.fonts.check('700 16px "Be Vietnam Pro"'), c800: document.fonts.check('800 16px "Be Vietnam Pro"'),
               faces: [...document.fonts].filter(f => /Be Vietnam Pro/.test(f.family)).map(f => f.weight + ':' + f.status) }; }""")


def font_scan(s, root="body"):
    return s.js("""(root) => { const VN = %s, bad = [], seen = new Set(); let n = 0;
      const w = document.createTreeWalker(document.querySelector(root) || document.body, NodeFilter.SHOW_TEXT);
      while (w.nextNode()) { const t = w.currentNode; if (!VN.test(t.nodeValue)) continue; const el = t.parentElement; if (!el || seen.has(el)) continue; seen.add(el);
        if (el.closest('script,style,noscript,svg,title')) continue;
        const r = el.getBoundingClientRect(), cs = getComputedStyle(el); if (!r.width || !r.height || cs.visibility === 'hidden' || +cs.opacity === 0) continue;
        n++; const ff = cs.fontFamily.replace(/["']/g, '').trim();
        if (!/^Be Vietnam Pro/.test(ff)) bad.push((el.id ? '#' + el.id : el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\\s+/)[0] : '')) + ' [' + ff.slice(0, 32) + '] ' + t.nodeValue.trim().slice(0, 24)); }
      return { n, bad: bad.slice(0, 25), nb: bad.length }; }""" % VN, root)


def main():
    html = open(HTML, encoding="utf-8").read()
    errs = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])

        print("1. Trang chủ (máy tính 1320×820): thẻ ví ĐẦU TIÊN → thanh cảnh báo → chồng thẻ máy · cột phải Thuê thêm máy")
        s = Site(br, html); s.ready(); s.rich()
        st = s.js("""() => { const t = q => { const e = document.querySelector(q); return e ? Math.round(e.getBoundingClientRect().top) : null; };
          const main = document.querySelector('#vtx-home .vtx-main');
          return { on: document.body.classList.contains('vtx-on'), first: main && main.firstElementChild ? main.firstElementChild.id : null,
                   w: t('#vtx-wallet'), a: t('#vtx-alert'), s: t('#vtx-stack'), r: t('#vtx-rent'), old: getComputedStyle(document.getElementById('m3-mine')).display,
                   homeTop: t('#vtx-home'), hdr: Math.round(document.querySelector('header.top').getBoundingClientRect().bottom),
                   rentL: Math.round(document.getElementById('vtx-rent').getBoundingClientRect().left), stackL: Math.round(document.getElementById('vtx-stack').getBoundingClientRect().left) }; }""")
        ck("đã đăng nhập → bật giao diện mới (body.vtx-on), khung 'Máy của bạn' cũ (#m3-mine) ẩn", st["on"] and st["old"] == "none", st)
        ck("thẻ ví là khối ĐẦU TIÊN, ngay dưới thanh đầu trang; ví → cảnh báo → chồng thẻ từ trên xuống",
           st["first"] == "vtx-wallet" and st["w"] is not None and st["w"] < st["a"] < st["s"] and st["w"] - st["hdr"] < 80, st)
        ck("máy tính: 'Thuê thêm máy' là cột bên phải chồng thẻ", st["rentL"] > st["stackL"] + 300, st)
        wl = s.txt("#vtx-wallet") or ""
        ck("thẻ ví: tên khách + số dư 1.250.000đ + Nạp tiền · Mã giảm giá · Đơn hàng", "chushop" in wl and "1.250.000" in wl and all(x in wl for x in ("Nạp tiền", "Mã giảm giá", "Đơn hàng")), wl)
        bal = s.js("() => { const e = document.getElementById('vtx-bal'); const c = getComputedStyle(e); return [c.fontVariantNumeric, c.fontWeight, c.fontFamily]; }")
        ck("số dư dùng số đều (tabular-nums), nét đậm 800, font Be Vietnam Pro", "tabular-nums" in bal[0] and bal[1] == "800" and bal[2].replace('"', "").startswith("Be Vietnam Pro"), bal)
        ver = "web-3.51 · 12/12a (#107–#111): giao diện Ví Thẻ Xếp v2 · Thuê máy 4 sản phẩm · font chuẩn · nhắc hạn" in html
        ck("ghi chú phiên bản web-3.51 · 12/12a (#107–#111) có trong mã", ver)
        s.shot("vtx2-1-trangchu.png")

        print("2. Thanh cảnh báo hết hạn (đỏ ≤ 24 giờ · vàng ≤ 48 giờ) + hộp nhắc theo mốc + tiêu đề tab · thông báo trình duyệt CHỈ khi khách bấm")
        al = s.js("""() => { const b = document.getElementById('vtx-alert');
          return { hid: b.hidden, warn: b.classList.contains('warn'), head: (b.querySelector('.va-head b') || {}).innerText,
                   rows: [...b.querySelectorAll('.va-row')].map(r => [r.dataset.vid, r.classList.contains('warn'), (r.querySelector('[data-cprenew]') || {}).innerText, r.innerText.replace(/\\s+/g, ' ')]) }; }""")
        ck("thanh cảnh báo ĐỎ: '2 máy sắp hết hạn trong 24 giờ'", not al["hid"] and not al["warn"] and al["head"] == "2 máy sắp hết hạn trong 24 giờ", al)
        ck("đủ máy đỏ trước (Máy 04 đã tạm dừng, Máy 02), rồi máy vàng (Máy 03); mỗi dòng có nút 'Gia hạn ngay'",
           [r[0] for r in al["rows"]] == [P4, P2, P3] and [r[1] for r in al["rows"]] == [False, False, True] and all(r[2] == "Gia hạn ngay" for r in al["rows"]), al["rows"])
        ck("máy hết hạn 10 phút trước (còn 30 phút giữ máy): 'Máy 04 đã tạm dừng — còn 00:19:xx để gia hạn giữ máy'",
           "Máy 04 đã tạm dừng — còn 00:19:" in al["rows"][0][3] and "để gia hạn giữ máy" in al["rows"][0][3] if al["rows"] else False, al["rows"][:1])
        rm = s.js("() => { const b = document.getElementById('vtx-remind'); return b ? { hid: b.hidden, t: b.innerText.replace(/\\s+/g, ' '), title: document.title, req: window.__NREQ } : { title: document.title, req: window.__NREQ }; }")
        ck("tới mốc nhắc (Máy 02 qua mốc 18 giờ, Máy 03 qua mốc 48 giờ) → hộp nhắc 'Máy sắp hết hạn' có nút Gia hạn + tiêu đề tab '(!) Máy sắp hết hạn'",
           rm.get("hid") is False and "Máy 02" in rm.get("t", "") and "Máy 03" in rm.get("t", "") and rm["title"].startswith("(!) Máy sắp hết hạn"), rm)
        ck("KHÔNG tự xin quyền thông báo khi mở trang (Notification.requestPermission chưa gọi)", rm["req"] == 0, rm["req"])
        ck("thanh cảnh báo có nút 'Bật nhắc trên trình duyệt'", "Bật nhắc trên trình duyệt" in (s.txt("#vtx-alert") or ""))
        s.page.click('#vtx-alert [data-vtx="notif"]'); s.page.wait_for_timeout(300)
        ck("bấm 'Bật nhắc trên trình duyệt' → mới xin quyền (1 lần), xong thì nút ẩn", s.js("() => window.__NREQ") == 1 and "Bật nhắc trên trình duyệt" not in (s.txt("#vtx-alert") or ""))
        s.page.click('#vtx-alert [data-vtx="amin"]'); s.page.wait_for_timeout(200)
        mn = s.txt("#vtx-alert") or ""
        ck("Thu gọn → 1 dòng (máy gấp nhất Máy 04 + Gia hạn ngay + Mở rộng)", "Máy 04" in mn and "Mở rộng" in mn and "Máy 03" not in mn, mn)
        s.page.click('#vtx-alert [data-vtx="amax"]'); s.page.wait_for_timeout(200)
        s.page.click('#vtx-remind [data-vrm]'); s.page.wait_for_timeout(300)
        ck("đóng hộp nhắc → tiêu đề tab trở lại bình thường", s.js("() => document.getElementById('vtx-remind').hidden") and not s.js("() => document.title").startswith("(!)"), s.js("() => document.title"))

        print("3. Chồng thẻ máy: thứ tự đỏ → vàng → đang chạy → còn lại · thẻ đầu bung sẵn · chip lọc · ô tìm (> 6 máy) · đếm ngược")
        cs = s.js(CARDS)
        ck("thứ tự: " + " → ".join(ORDER), [c["nm"] for c in cs] == ORDER, [c["nm"] for c in cs])
        lv = {c["nm"]: ("lv-red" in c["cls"], "lv-warn" in c["cls"]) for c in cs}
        ck("máy ≤ 24 giờ (và máy hết hạn còn giữ) = ĐỎ, ghim đầu; máy ≤ 48 giờ = VÀNG; máy khác không màu",
           lv.get("Máy 04") == (True, False) and lv.get("Máy 02") == (True, False) and lv.get("Máy 03") == (False, True) and lv.get("Máy 01") == (False, False), lv)
        ck("thẻ đỏ đếm ngược giờ:phút:giây ngay trên đầu thẻ ('Còn 17:59:xx')", cs[1]["cd"].count(":") == 2 and cs[1]["cd"].startswith("17:5"), cs[1])
        a1 = s.txt('#vtx-list .vcard[data-vid="%s"] .vc-head [data-cd]' % P2); s.page.wait_for_timeout(1300)
        a2 = s.txt('#vtx-list .vcard[data-vid="%s"] .vc-head [data-cd]' % P2)
        ck("đồng hồ đếm ngược chạy từng giây", a1 != a2, (a1, a2))
        ck("mặc định bung thẻ gấp nhất (Máy 04), các thẻ khác gập", [c["nm"] for c in cs if "open" in c["cls"].split()] == ["Máy 04"], [c["cls"] for c in cs])
        ch = s.js("() => [...document.querySelectorAll('#vtx-chips [data-vf]')].map(b => b.innerText.replace(/\\s+/g, ' ').trim())")
        ck("chip lọc: [Tất cả 7] [Đang chạy 5] [Sắp hết hạn 3] [Đang tắt 2]", ch == ["Tất cả 7", "Đang chạy 5", "Sắp hết hạn 3", "Đang tắt 2"], ch)
        vis = lambda: [c["nm"] for c in s.js(CARDS) if not c["hid"]]
        s.page.click('#vtx-chips [data-vf="soon"]'); s.page.wait_for_timeout(200); v1 = vis()
        s.page.click('#vtx-chips [data-vf="off"]'); s.page.wait_for_timeout(200); v2 = vis()
        s.page.click('#vtx-chips [data-vf="run"]'); s.page.wait_for_timeout(200); v3 = vis()
        s.page.click('#vtx-chips [data-vf="all"]'); s.page.wait_for_timeout(200)
        ck("lọc Sắp hết hạn / Đang tắt / Đang chạy đúng máy", v1 == ["Máy 04", "Máy 02", "Máy 03"] and v2 == ["Máy 04", "Máy 06"]
           and v3 == ["Máy 02", "Máy 03", "Máy 01", "Máy farm thật", "Máy 07 được chia sẻ"], (v1, v2, v3))
        ck("hơn 6 máy → hiện ô tìm máy", s.vis("#vtx-q"))
        s.page.fill("#vtx-q", "farm"); s.page.wait_for_timeout(200); v4 = vis(); s.page.fill("#vtx-q", ""); s.page.wait_for_timeout(200)
        ck("tìm 'farm' → chỉ còn 'Máy farm thật'", v4 == ["Máy farm thật"], v4)
        s.page.click('#vtx-list .vcard[data-vid="%s"] .vc-head' % P1); s.page.wait_for_timeout(450)
        op = [c["nm"] for c in s.js(CARDS) if "open" in c["cls"].split()]
        ck("bấm đầu thẻ Máy 01 → bung Máy 01, gập Máy 04 (mỗi lúc 1 thẻ), nhớ vào localStorage cb_vtx_open", op == ["Máy 01"] and s.js("() => localStorage.getItem('cb_vtx_open')") == P1, op)
        body = s.txt('#vtx-list .vcard[data-vid="%s"] .vc-body' % P1) or ""
        ck("thẻ bung: Hệ điều hành · Cấu hình · Trạng thái · Thời hạn + Mở máy · Gia hạn · ⋯", all(x in body for x in ("Hệ điều hành", "Android 12", "Cấu hình", "8GB · 8 nhân", "Trạng thái", "Đang chạy", "Thời hạn", "Mở máy", "Gia hạn")), body)
        qr = s.js("""id => { const q = [...document.querySelectorAll('#vtx-list .vcard[data-vid="' + id + '"] [data-vtxrn]')].map(b => [b.dataset.d, b.innerText.replace(/\\s+/g, ' ').trim()]);
                            const per = cv(cpPerDay(8, 8)); return { q, want: [['7', '+7 ngày ' + fmt(per * 7)], ['30', '+30 ngày ' + fmt(per * 30)]] }; }""", P1)
        ck("Gia hạn nhanh '+7 ngày X đ · +30 ngày Y đ' đúng giá hộp gia hạn (cv(cpPerDay) × ngày)", qr["q"] == qr["want"], qr)
        s.page.reload(wait_until="load"); s.page.wait_for_timeout(2600); s.ready()
        op = [c["nm"] for c in s.js(CARDS) if "open" in c["cls"].split()]
        ck("tải lại trang → vẫn bung đúng thẻ đã chọn (Máy 01); hộp nhắc mốc cũ KHÔNG hiện lại", op == ["Máy 01"] and not s.vis("#vtx-remind"), op)
        errs += s.errors + ["console: " + x for x in s.console]
        s.close()

        print("4. Nút gọi ĐÚNG hàm cũ (thay hàm bằng hàm ghi lượt gọi) · menu ⋯ ĐỦ hành động như danh sách cũ renderCloud")
        s = Site(br, html); s.ready()
        s.js("() => openCloud()"); s.page.wait_for_timeout(1200)
        old = sorted(s.js("() => (" + PAIRS + ")(document.getElementById('cp-list'))"))
        olddis = s.js("() => [...document.querySelectorAll('#cp-list button[disabled]')].map(b => b.innerText.trim())")
        s.js("() => show('cpdlg', false)"); s.page.wait_for_timeout(200)
        new = s.js("""async () => { const pairs = %s, sl = ms => new Promise(r => setTimeout(r, ms)), out = [], dis = {};
          for (const c of document.querySelectorAll('#vtx-list .vcard')) { const m = c.querySelector('[data-vtx="more"]'); m.click(); await sl(40);
            out.push(...pairs(c)); dis[c.dataset.vid] = [...c.querySelectorAll('.vc-menu button[disabled]')].map(b => b.innerText.trim()); m.click(); await sl(280); }
          return { out: out.sort(), dis, left: document.querySelectorAll('#vtx-list .vc-menu [data-cpswitch]').length }; }""" % PAIRS)
        ck("mọi nút / link hành động của 7 máy trong thẻ mới + menu ⋯ TRÙNG KHỚP danh sách cũ renderCloud (đủ, đúng điều kiện hiện / ẩn)",
           new["out"] == old and len(old) > 30, {"thiếu": sorted(set(old) - set(new["out"])), "thừa": sorted(set(new["out"]) - set(old)), "n": len(old)})
        ck("máy đang nâng RAM (pending_ram): menu ⋯ có mục khoá 'Đang nâng cấp…' như cũ", "Đang nâng cấp…" in new["dis"].get(P3, []) and any("Đang nâng cấp" in x for x in olddis), (new["dis"].get(P3), olddis))
        ck("menu ⋯ chỉ có trong trang khi đang mở (gập xong không còn nút data-cp* ẩn trùng với danh sách cũ)", new["left"] == 0, new["left"])
        s.rec()
        for sel, fn, arg in (('#vtx-wallet [data-vtx="topup"]', "openTopup", None), ('#vtx-wallet .vw-acts [data-vtx="offers"]', "openOffers", None),
                             ('#vtx-wallet [data-vtx="orders"]', "openOrders", None), ('#vtx-stack [data-vtx="manage"]', "openCloud", None),
                             ('#vtx-alert [data-cprenew="%s"]' % P2, "cpRenew", P2)):
            s.js("() => { window.__CALLS = []; }"); s.page.click(sel); s.page.wait_for_timeout(200)
            ck("bấm %s → %s(%s)" % (sel, fn, arg or ""), s.last() == ([fn, arg] if arg else [fn]), s.last())
        s.card_open(P1)
        s.js("() => { window.__CALLS = []; }"); s.page.click('#vtx-list .vcard[data-vid="%s"] .vc-acts > [data-cpopen]' % P1); s.page.wait_for_timeout(200)
        ck("thẻ Máy 01: Mở máy → cpOpenApp(Máy 01) (máy tính / Android; iPhone/Mac là link /play.html)", s.last() == ["cpOpenApp", P1], s.last())
        s.js("() => { window.__CALLS = []; }"); s.page.click('#vtx-list .vcard[data-vid="%s"] .vc-acts > [data-cprenew]' % P1); s.page.wait_for_timeout(200)
        ck("thẻ Máy 01: Gia hạn → cpRenew(Máy 01)", s.last() == ["cpRenew", P1], s.last())
        s.js("() => { window.__CALLS = []; }"); s.page.click('#vtx-list .vcard[data-vid="%s"] [data-vtxrn][data-d="7"]' % P1); s.page.wait_for_timeout(300)
        ck("Gia hạn nhanh +7 ngày → mở hộp gia hạn cũ cpRenew(Máy 01)", s.last() == ["cpRenew", P1], s.last())
        items = s.js("""id => { const c = document.querySelector('#vtx-list .vcard[data-vid="' + id + '"]'); c.querySelector('[data-vtx="more"]').click();
          const r = [...c.querySelectorAll('.vc-menu > *')].map(x => x.innerText.trim()); c.querySelector('[data-vtx="more"]').click(); return r; }""", P1)
        ck("menu ⋯ Máy 01: Mở trên web · Nâng RAM/CPU · Đổi Android / máy chủ · Đổi FPS · Root · Proxy · Chia sẻ · Đổi tên · Huỷ máy · Sao chép mã máy",
           items == ["Mở trên web", "Nâng RAM/CPU", "Đổi Android / máy chủ", "Đổi FPS", "Root", "Proxy", "Chia sẻ", "Đổi tên", "Huỷ máy", "Sao chép mã máy"], items)
        s.page.wait_for_timeout(300)
        for sel, fn in (("[data-cpup]", "cpUpgrade"), ("[data-cpswitch]", "cpSwitch"), ("[data-cpfps]", "cpFps"), ("[data-cpshare]", "cpShareOpen"),
                        ("[data-cprename]", "cpRename"), ("[data-cpcancel]", "cpCancel")):
            s.js("() => { window.__CALLS = []; }"); s.menu_click(P1, sel)
            ck("⋯ %s → %s(Máy 01), menu tự đóng" % (sel, fn), s.last() == [fn, P1] and not s.js("() => !!document.querySelector('#vtx-list .vc-menu.on')"), s.last())
        hrefs = s.js("""id => { const c = document.querySelector('#vtx-list .vcard[data-vid="' + id + '"]'); c.querySelector('[data-vtx="more"]').click();
          const r = [...c.querySelectorAll('.vc-menu a')].map(a => a.getAttribute('href')); c.querySelector('[data-vtx="more"]').click(); return r; }""", P1)
        ck("⋯ link: Mở trên web /play.html?id=… · Root …&root=1 · Proxy …&proxy=1", hrefs == ["/play.html?id=" + P1, "/play.html?id=" + P1 + "&root=1", "/play.html?id=" + P1 + "&proxy=1"], hrefs)
        s.page.wait_for_timeout(300)
        s.js("() => { navigator.clipboard.writeText = v => { window.__cp = v; return Promise.resolve(); }; }")
        s.menu_click(P1, '[data-vtx="copy"]')
        ck("⋯ Sao chép mã máy → chép đúng mã + báo 'Đã sao chép mã máy'", s.js("() => window.__cp") == P1 and "Đã sao chép mã máy" in (s.txt("#toast") or ""), (s.js("() => window.__cp"), s.txt("#toast")))
        s.answer = True; s.js("() => { window.__CALLS = []; }"); s.menu_click(P7, "[data-shleave]"); s.answer = None
        ck("máy được chia sẻ: ⋯ Rời máy → hỏi xác nhận như cũ → cpShareRevoke(mã chia sẻ, true)", s.last() == ["cpShareRevoke", SHARE_ID, True], s.last())
        s.menu_click(P6, "[data-cbswretry]"); s.page.wait_for_timeout(400)
        ck("máy đổi Android lỗi: ⋯ Thử lại → cloudphone_switch_retry(Máy 06) qua bộ bắt bấm cũ", s.calls("cloudphone_switch_retry") == [{"p_id": P6}], s.calls("cloudphone_switch_retry"))
        errs += s.errors + ["console: " + x for x in s.console]
        s.close()

        print("5. Cột 'Thuê thêm máy': 4 tab đúng thứ tự / tên, nút mở ĐÚNG hộp thuê cũ")
        s = Site(br, html); s.ready()
        tabs = s.js("() => [...document.querySelectorAll('#vtx-rent [data-vrt]')].map(b => [b.dataset.vrt, b.innerText.trim()])")
        ck("4 tab: Cloud Phone · VPS GPU · VPS ảo hoá · Cloud thật", tabs == [["cp", "Cloud Phone"], ["gpu", "VPS GPU"], ["vm", "VPS ảo hoá"], ["real", "Cloud thật"]], tabs)
        cp = s.txt("#vtx-rent-body") or ""
        ck("tab Cloud Phone: chọn Android · gói · số ngày · Tạm tính + Thuê ngay", all(x in cp for x in ("Android", "Tạm tính", "Thuê ngay")), cp[:300])
        s.rec(); s.page.click('#vtx-rent [data-vtx="cpgo"]'); s.page.wait_for_timeout(400)
        ck("Cloud Phone › Thuê ngay → openCpOrder() (hộp đặt máy cũ)", (s.js("() => window.__CALLS") or [[None]])[0] == ["openCpOrder"], s.js("() => window.__CALLS"))
        s.page.click('#vtx-rent [data-vrt="gpu"]'); s.page.wait_for_timeout(250)
        ck("tab VPS GPU: có gói VPS GPU BLUE", "VPS GPU BLUE" in (s.txt("#vtx-rent-body") or ""), s.txt("#vtx-rent-body"))
        s.js("() => { window.__CALLS = []; }"); s.page.click('#vtx-rent [data-vtxbuy="p-gpu"]'); s.page.wait_for_timeout(250)
        ck("VPS GPU › Thuê ngay → openBuy('p-gpu')", s.last() == ["openBuy", "p-gpu"], s.last())
        s.close(); s = Site(br, html); s.ready()
        s.page.click('#vtx-rent [data-vrt="vm"]'); s.page.wait_for_timeout(300)
        s.page.click('#vtx-rent [data-vmbuy]'); s.page.wait_for_timeout(500)
        ck("VPS ảo hoá › Thuê ngay → hộp thuê VPS ảo hoá cũ (VMSHOP, có nút Thanh toán)", s.vis("#vms-pay"), s.txt("#vtx-rent-body"))
        s.page.keyboard.press("Escape"); s.js("() => document.querySelectorAll('.modal').forEach(m => { m.hidden = true; })"); s.page.wait_for_timeout(200)
        s.page.click('#vtx-rent [data-vrt="real"]'); s.page.wait_for_timeout(300)
        s.page.click('#vtx-rent [data-realbuy="s10"]'); s.page.wait_for_timeout(600)
        ck("Cloud thật › Thuê ngay Galaxy S10 → hộp thuê máy thật cũ (REALSHOP), chọn sẵn S10",
           s.vis("#rldlg") and s.js("() => !!document.querySelector('#rldlg [data-rlm=\"s10\"].on')"), s.txt("#vtx-rent-body"))
        errs += s.errors + ["console: " + x for x in s.console]
        s.close()

        print("6. Trang Thuê máy (#shop): 4 sản phẩm + thanh tab dính + 4 mục đúng thứ tự + 'Dịch vụ khác'; menu 'Sản phẩm' → 'Thuê máy'")
        s = Site(br, html); s.ready()
        try: s.page.wait_for_function("() => document.getElementById('vtx-sec-other') && document.getElementById('vtx-sec-vm') && document.getElementById('vtx-sec-real')", timeout=8000)
        except Exception: pass
        hub = s.js("""() => { const h = document.getElementById('vtx-hub'); if (!h) return null;
          return { h2: (h.querySelector('h2') || {}).innerText, p: (h.querySelector('.vh-hd p') || {}).innerText,
                   cards: [...h.querySelectorAll('.vh-card')].map(c => [c.dataset.vhk, c.querySelector('.vh-nm').innerText.trim(), c.querySelector('.vh-pr').innerText.replace(/\\s+/g, ' ').trim(), c.querySelector('.vh-stk').innerText.trim(), !!c.querySelector('[data-vhgo]')]),
                   tabs: [...document.querySelectorAll('#vtx-hubtabs [data-vhgo]')].map(b => b.innerText.trim()), sticky: getComputedStyle(document.getElementById('vtx-hubtabs')).position,
                   tabsInShop: (document.getElementById('vtx-hubtabs') || {}).parentNode === document.getElementById('shop'),
                   secs: [...document.querySelectorAll('#grid > .vh-sec')].map(x => x.id),
                   after: (() => { const o = document.getElementById('vtx-sec-other'); const r = []; let e = o && o.nextElementSibling; while (e && !e.classList.contains('vh-sec') && r.length < 6) { r.push(e.className); e = e.nextElementSibling; } return r; })(),
                   nav: (document.querySelector('header.top nav a[href="#shop"] span') || {}).innerText,
                   inShop: !!h.closest('#shop') }; }""")
        ck("đầu trang Thuê máy: 'Thuê máy' + '4 dịch vụ CloudBlue — chọn đúng loại bạn cần' (nằm trong #shop)",
           hub and hub["h2"] == "Thuê máy" and hub["p"] == "4 dịch vụ CloudBlue — chọn đúng loại bạn cần" and hub["inShop"], hub)
        ck("4 thẻ sản phẩm đúng thứ tự: Cloud Phone · VPS GPU · VPS ảo hoá · Cloud thật, mỗi thẻ có giá 'từ … /ngày' + tình trạng + [Xem gói]",
           hub and [c[0] for c in hub["cards"]] == ["cp", "gpu", "vm", "real"] and [c[1] for c in hub["cards"]] == ["Cloud Phone", "VPS GPU", "VPS ảo hoá", "Cloud thật"]
           and all(c[2].startswith("từ ") and c[2].endswith("/ngày") for c in hub["cards"]) and all(c[3] in ("Còn hàng", "Hết hàng", "Bảo trì") for c in hub["cards"]) and all(c[4] for c in hub["cards"]),
           hub and hub["cards"])
        frm = s.js("() => [fmt(cv(m3From())), fmt(5000)]")
        ck("giá 'từ': Cloud Phone = giá thấp nhất 1 máy (m3From, chưa tính giảm theo số lượng) · Cloud thật = 5.000đ/ngày (Galaxy S9)",
           hub and hub["cards"][0][2] == "từ %s/ngày" % frm[0] and hub["cards"][3][2] == "từ %s/ngày" % frm[1], (hub and hub["cards"], frm))
        ck("Cloud thật: còn máy S10 → 'Còn hàng'", hub and hub["cards"][3][3] == "Còn hàng", hub and hub["cards"][3])
        ck("thanh tab dính (sticky) 4 tab đúng tên, là con trực tiếp của #shop (sticky dính suốt danh sách, không kẹt trong khối đầu trang)",
           hub and hub["sticky"] == "sticky" and hub["tabsInShop"] and hub["tabs"] == ["Cloud Phone", "VPS GPU", "VPS ảo hoá", "Cloud thật"], hub and (hub["sticky"], hub["tabsInShop"], hub["tabs"]))
        ck("danh sách sản phẩm chia 4 mục đúng thứ tự + 'Dịch vụ khác' cuối (Proxy nằm trong đó)",
           hub and hub["secs"] == ["vtx-sec-cp", "vtx-sec-gpu", "vtx-sec-vm", "vtx-sec-real", "vtx-sec-other"] and any("m3-row px" in x for x in hub["after"]), hub and (hub["secs"], hub["after"]))
        ck("'Dịch vụ khác' có tiêu đề rõ", "Dịch vụ khác" in (s.txt("#vtx-sec-other") or ""), s.txt("#vtx-sec-other"))
        ck("menu đầu trang 'Sản phẩm' đổi nhãn thành 'Thuê máy' (chỉ giao diện mới)", hub and hub["nav"] == "Thuê máy", hub and hub["nav"])
        s.page.click('#vtx-hub .vh-card[data-vhk="real"] [data-vhgo]'); s.page.wait_for_timeout(1300)
        pos = s.js("() => { const t = document.getElementById('vtx-hubtabs').getBoundingClientRect(); return { top: Math.round(document.getElementById('vtx-sec-real').getBoundingClientRect().top), k: VTX.hubK, on: (document.querySelector('#vtx-hubtabs .on') || {}).innerText, tt: Math.round(t.top), tb: Math.round(t.bottom), y: Math.round(scrollY) }; }")
        ck("bấm [Xem gói] Cloud thật → cuộn tới mục Cloud thật (ngay dưới thanh tab dính), tab Cloud thật sáng", 0 <= pos["top"] <= 260 and pos["k"] == "real" and pos["on"] == "Cloud thật", pos)
        ck("cuộn xuống giữa danh sách: thanh tab VẪN dính ở mép trên màn (không trôi mất), đầu mục nằm ngay dưới thanh", pos["y"] > 400 and 0 <= pos["tt"] <= 2 and pos["tb"] <= pos["top"] <= pos["tb"] + 40, pos)
        s.page.click('#vtx-hubtabs [data-vhgo="gpu"]'); s.page.wait_for_timeout(1300)
        pos = s.js("() => ({ top: Math.round(document.getElementById('vtx-sec-gpu').getBoundingClientRect().top), k: VTX.hubK })")
        ck("bấm tab VPS GPU trên thanh dính → cuộn tới mục VPS GPU", 0 <= pos["top"] <= 260 and pos["k"] == "gpu", pos)
        s.rec(); s.js("() => { window.__CALLS = []; }")
        s.page.click('#grid .m3-row.vps .m3-box [data-buy]'); s.page.wait_for_timeout(300)
        ck("dòng VPS GPU trong mục vẫn bấm qua bộ định tuyến cũ (#grid) → openBuy", (s.last() or [None])[0] == "openBuy", s.last())
        s.shot("vtx2-6-thuemay.png")
        errs += s.errors + ["console: " + x for x in s.console]
        s.close()

        print("7. Điện thoại 390×844: thanh menu dưới 5 mục + sheet Tài khoản · toast / vòng quay nổi trên thanh · 'Dùng giao diện cũ' ↔ 'Dùng giao diện mới'")
        s = Site(br, html, vp=(390, 844)); s.ready()
        bb = s.js("""() => { const b = document.getElementById('vtx-bbar'); if (!b) return null; const r = b.getBoundingClientRect();
          return { vis: r.height > 0 && getComputedStyle(b).display !== 'none', bottom: Math.round(r.bottom), top: Math.round(r.top), ih: innerHeight,
                   items: [...b.querySelectorAll('[data-vbb]')].map(x => [x.dataset.vbb, x.innerText.trim()]), nav: getComputedStyle(document.querySelector('header.top nav')).display,
                   over: document.documentElement.scrollWidth - innerWidth }; }""")
        ck("thanh menu dưới dính đáy màn: Trang chủ · Máy của tôi · Thuê máy · Nạp tiền · Tài khoản", bb and bb["vis"] and bb["bottom"] == bb["ih"]
           and [x[1] for x in bb["items"]] == ["Trang chủ", "Máy của tôi", "Thuê máy", "Nạp tiền", "Tài khoản"], bb)
        ck("điện thoại: menu đầu trang cũ ẩn (đã có thanh dưới), trang không tràn ngang", bb and bb["nav"] == "none" and bb["over"] <= 0, bb)
        s.js("() => { toast('Kiểm tra toast'); const f = document.getElementById('lw-fab'); if (f) f.hidden = false; }"); s.page.wait_for_timeout(300)
        lift = s.js("""() => { const bt = document.getElementById('vtx-bbar').getBoundingClientRect().top, t = document.getElementById('toast').getBoundingClientRect(), f = document.getElementById('lw-fab').getBoundingClientRect();
          return { bar: Math.round(bt), toast: Math.round(t.bottom), fab: Math.round(f.bottom), fabH: Math.round(f.height) }; }""")
        ck("toast + nút vòng quay (#lw-fab) nổi LÊN TRÊN thanh menu dưới, không đè nhau", lift["toast"] <= lift["bar"] and lift["fab"] <= lift["bar"] and lift["fabH"] > 0, lift)
        s.js("() => { const f = document.getElementById('lw-fab'); if (f) f.hidden = true; document.getElementById('toast').hidden = true; }")
        s.rec()
        s.js("() => { window.__CALLS = []; }"); s.page.click('#vtx-bbar [data-vbb="mine"]'); s.page.wait_for_timeout(200)
        ck("Máy của tôi → openCloud()", s.last() == ["openCloud"], s.last())
        s.js("() => { window.__CALLS = []; }"); s.page.click('#vtx-bbar [data-vbb="topup"]'); s.page.wait_for_timeout(200)
        ck("Nạp tiền → openTopup()", s.last() == ["openTopup"], s.last())
        s.page.click('#vtx-bbar [data-vbb="rent"]'); s.page.wait_for_timeout(1400)
        rt = s.js("() => ({ sec: Math.round(document.getElementById('vtx-sec-cp').getBoundingClientRect().top), on: (document.querySelector('#vtx-bbar .on') || {}).dataset })")
        ck("Thuê máy → cuộn tới trang Thuê máy (mục Cloud Phone), mục 'Thuê máy' sáng", 0 <= rt["sec"] <= 330 and (rt["on"] or {}).get("vbb") == "rent", rt)
        s.page.click('#vtx-bbar [data-vbb="home"]'); s.page.wait_for_timeout(1000)
        ck("Trang chủ → về đầu trang", s.js("() => scrollY") < 5, s.js("() => scrollY"))
        s.page.click('#vtx-bbar [data-vbb="acct"]'); s.page.wait_for_timeout(500)
        sh = s.txt("#vtx-sheet .vsh-pan") or ""
        ck("sheet Tài khoản: tên + email + Đơn hàng · Mã giảm giá · Ngôn ngữ · Sáng/Tối · Dùng giao diện cũ · Đăng xuất",
           s.vis("#vtx-sheet .vsh-pan") and all(x in sh for x in ("chushop", "admin@cb.test", "Đơn hàng", "Mã giảm giá", "Ngôn ngữ", "Màu giao diện", "Dùng giao diện cũ", "Đăng xuất")), sh)
        s.shot("vtx2-7-taikhoan.png")
        s.page.click('#vtx-sheet [data-vsa="lang"][data-v="en"]'); s.page.wait_for_timeout(500)
        en = s.js("() => [...document.querySelectorAll('#vtx-bbar [data-vbb]')].map(x => x.innerText.trim())")
        ck("sheet › English → setLang('en'): thanh dưới đổi chữ tiếng Anh", en == ["Home", "My machines", "Rent", "Top up", "Account"], en)
        s.page.click('#vtx-sheet [data-vsa="lang"][data-v="vi"]'); s.page.wait_for_timeout(500)
        s.page.click('#vtx-sheet [data-vsa="theme"][data-v="dark"]'); s.page.wait_for_timeout(300)
        ck("sheet › Tối → BRsetTheme('dark')", s.js("() => document.documentElement.dataset.theme") == "dark")
        s.page.click('#vtx-sheet [data-vsa="theme"][data-v="light"]'); s.page.wait_for_timeout(300)
        s.js("() => { document.getElementById('btn-logout').addEventListener('click', e => { window.__LO = (window.__LO || 0) + 1; e.stopImmediatePropagation(); e.preventDefault(); }, true); }")
        s.page.click('#vtx-sheet [data-vsa="logout"]'); s.page.wait_for_timeout(400)
        ck("sheet › Đăng xuất → bấm đúng nút Thoát cũ (#btn-logout), sheet đóng", s.js("() => window.__LO") == 1 and not s.vis("#vtx-sheet .vsh-pan"), s.js("() => window.__LO"))
        s.page.click('#vtx-bbar [data-vbb="acct"]'); s.page.wait_for_timeout(500)
        s.page.click('#vtx-sheet [data-vsa="classic"]'); s.page.wait_for_timeout(700)
        cl = s.js("""() => ({ on: document.body.classList.contains('vtx-on'), ls: localStorage.getItem('cb_ui'), bar: !!document.getElementById('vtx-bbar'),
                    old: getComputedStyle(document.getElementById('m3-mine')).display, home: (document.getElementById('vtx-home') || {}).childElementCount || 0,
                    link: (document.getElementById('vtx-uilink') || {}).innerText, nav: getComputedStyle(document.querySelector('header.top nav')).display })""")
        ck("'Dùng giao diện cũ' → về giao diện cũ ngay (cb_ui=classic, không thanh dưới, hiện lại khung #m3-mine + menu đầu trang)",
           not cl["on"] and cl["ls"] == "classic" and not cl["bar"] and cl["old"] != "none" and cl["home"] == 0 and cl["nav"] != "none", cl)
        ck("giao diện cũ có lối 'Dùng giao diện mới' ở chân trang", cl["link"] == "Dùng giao diện mới", cl["link"])
        s.page.click("#vtx-uilink"); s.page.wait_for_timeout(700)
        ck("bấm 'Dùng giao diện mới' → bật lại giao diện mới (xoá cb_ui, có thanh dưới)",
           s.js("() => document.body.classList.contains('vtx-on') && localStorage.getItem('cb_ui') === null && !!document.getElementById('vtx-bbar')"))
        errs += s.errors + ["console: " + x for x in s.console]
        s.close()

        print("8. Đường dẫn nhanh: #topup · #renew=<máy> · #renew=<máy thật> · #renew=vps:<máy> · #rent=<sản phẩm> — xong thì xoá hash")
        s = Site(br, html, path="/#topup", wait=3200)
        ck("/#topup → mở hộp Nạp tiền; hash đã xoá", s.vis("#topup") and s.js("() => location.hash") == "", (s.vis("#topup"), s.js("() => location.href")))
        s.close()
        s = Site(br, html, path="/#renew=" + P2, wait=3600)
        ck("/#renew=<Máy 02> → chờ myCloud tải xong rồi mở hộp gia hạn Máy 02 (cpRenew); hash đã xoá",
           s.vis("#cprendlg") and "Máy 02" in (s.txt("#cprendlg") or "") and s.js("() => location.hash") == "", (s.txt("#cprendlg"), s.js("() => location.href")))
        s.close()
        s = Site(br, html, path="/#renew=" + P5, wait=3600)
        ck("/#renew=<máy thật> → hộp gia hạn máy thật của REALSHOP", s.vis("#rlrdlg") and not s.vis("#cprendlg"), s.txt("#rlrdlg"))
        s.close()
        s = Site(br, html, path="/#renew=" + pid(999), wait=3600)
        ck("/#renew=<máy không có> → chỉ mở danh sách Máy của tôi", s.vis("#cpdlg") and not s.vis("#cprendlg") and s.js("() => location.hash") == "")
        s.close()
        s = Site(br, html, path="/#renew=vps:" + VPS_ID, wait=3600)
        ck("/#renew=vps:<máy> → openVmach() CHỜ bảng vps_machines tải xong rồi openRenew → hộp gia hạn VPS-A1; hash đã xoá",
           s.vis("#renewdlg") and "VPS-A1" in (s.txt("#rn-name") or "") and s.js("() => location.hash") == "", (s.txt("#rn-name"), s.js("() => location.href")))
        s.close()
        s = Site(br, html, path="/#renew=vps:30000000-0000-4000-8000-000000000999", wait=3600)
        ck("/#renew=vps:<máy không có> → chỉ mở danh sách VPS, không mở hộp gia hạn", s.vis("#vmach") and not s.vis("#renewdlg"))
        s.close()
        s = Site(br, html, path="/#rent=vm", wait=4200)
        rp = s.js("() => ({ top: document.getElementById('vtx-sec-vm') ? Math.round(document.getElementById('vtx-sec-vm').getBoundingClientRect().top) : null, h: location.hash, k: window.VTX && VTX.hubK })")
        ck("/#rent=vm → cuộn tới mục VPS ảo hoá trên trang Thuê máy; hash đã xoá", rp["top"] is not None and 0 <= rp["top"] <= 260 and rp["h"] == "" and rp["k"] == "vm", rp)
        errs += s.errors + ["console: " + x for x in s.console]
        s.close()
        s = Site(br, html, path="/#rent=real", classic=True, wait=4200)
        rp = s.js("() => { const r = document.querySelector('#grid > .m3-row.real'); return { top: r ? Math.round(r.getBoundingClientRect().top) : null, h: location.hash }; }")
        ck("giao diện cũ: /#rent=real → cuộn tới dòng Cloud thật", rp["top"] is not None and -5 <= rp["top"] <= 300 and rp["h"] == "", rp)
        s.close()

        print("9. cb_ui=classic → giao diện cũ Y NGUYÊN")
        s = Site(br, html, classic=True)
        cl = s.js("""() => ({ on: document.body.classList.contains('vtx-on'), home: (document.getElementById('vtx-home') || {}).childElementCount || 0, hub: !!document.getElementById('vtx-hub'),
                    sec: document.querySelectorAll('#grid > .vh-sec').length, old: getComputedStyle(document.getElementById('m3-mine')).display,
                    nav: (document.querySelector('header.top nav a[href="#shop"] span') || {}).innerText, bar: !!document.getElementById('vtx-bbar'),
                    link: (document.getElementById('vtx-uilink') || {}).innerText, cards: document.querySelectorAll('#m3-mine-list .m3m-card').length })""")
        ck("không có giao diện mới (không #vtx-home / #vtx-hub / đầu mục / thanh dưới), khung #m3-mine cũ hiện đủ máy, menu vẫn 'Sản phẩm'",
           not cl["on"] and cl["home"] == 0 and not cl["hub"] and cl["sec"] == 0 and cl["old"] != "none" and cl["cards"] >= 6 and cl["nav"] == "Sản phẩm" and not cl["bar"], cl)
        ck("chân trang có 'Dùng giao diện mới'", cl["link"] == "Dùng giao diện mới", cl["link"])
        s.shot("vtx2-9-giaodiencu.png")
        errs += s.errors + ["console: " + x for x in s.console]
        s.close()
        s = Site(br, html, phones=[], shared=[])
        em = s.txt("#vtx-empty") or ""
        ck("khách chưa có máy: 'Bạn chưa có máy nào — chọn 1 trong 4 dịch vụ' + 4 nút sản phẩm", "Bạn chưa có máy nào — chọn 1 trong 4 dịch vụ" in em
           and s.js("() => [...document.querySelectorAll('#vtx-empty [data-vtx=\"rent\"]')].map(b => b.dataset.k)") == ["cp", "gpu", "vm", "real"], em)
        ck("chưa có máy → không hiện thanh cảnh báo, không chip lọc", s.js("() => document.getElementById('vtx-alert').hidden && document.getElementById('vtx-chips').hidden"))
        errs += s.errors + ["console: " + x for x in s.console]
        s.close()

        print("10. Font: mọi chữ Việt đang hiện dùng Be Vietnam Pro · nét 700 / 800 tải được")
        s = Site(br, html, lite=False, wait=3200); s.ready(); s.rich()
        fs = font_scan(s)
        ck("trang chủ mới: mọi phần tử chữ Việt đang hiện có font-family bắt đầu bằng 'Be Vietnam Pro' (%d phần tử)" % fs["n"], fs["n"] > 40 and fs["nb"] == 0, fs)
        s.js("() => document.getElementById('shop').scrollIntoView()"); s.page.wait_for_timeout(600)
        fs2 = font_scan(s, "#shop")
        ck("trang Thuê máy: mọi chữ Việt đang hiện dùng Be Vietnam Pro (%d phần tử)" % fs2["n"], fs2["n"] > 20 and fs2["nb"] == 0, fs2)
        if FONT_OK:
            fo = fonts_ok(s)
            ck("document.fonts.check('700 16px \"Be Vietnam Pro\"') và ('800 …') đều true (font tải thật từ bản cục bộ)", fo["c700"] and fo["c800"] and any(x.startswith("800:loaded") for x in fo["faces"]), fo)
        else:
            print("  · (bỏ qua phần tải nét 700 / 800: chưa đặt VTX_FONTS=<thư mục BeVietnamPro-*.ttf>)")
        errs += s.errors + ["console: " + x for x in s.console]
        s.close()

        print("11. Ảnh Sáng / Tối · 1320×820 và 390×844 → " + SHOTS)
        for theme in ("light", "dark"):
            for (w, h) in ((1320, 820), (390, 844)):
                s = Site(br, html, vp=(w, h), theme=theme, lite=False, wait=3000); s.ready(); s.rich()
                s.js("() => { const r = document.getElementById('vtx-remind'); if (r) r.hidden = true; }"); s.page.wait_for_timeout(500)
                tag = "%s-%dx%d" % ("sang" if theme == "light" else "toi", w, h)
                s.shot("vtx2-trangchu-%s.png" % tag)
                s.js("() => { const h = document.getElementById('vtx-hub'); if (h) scrollTo(0, h.getBoundingClientRect().top + scrollY - 8); }"); s.page.wait_for_timeout(700)
                s.shot("vtx2-thuemay-dau-%s.png" % tag)
                s.js("() => VTX.hubGo('cp')"); s.page.wait_for_timeout(1200)
                s.shot("vtx2-thuemay-%s.png" % tag)
                cards = s.page.evaluate(SHOPCARDS)
                ck("ảnh %s: trang Thuê máy vẫn là thẻ khinh khí cầu cũ (ảnh → tên → giá → nút), nút mua của MỌI thẻ bấm được (không bị thanh tab dính / hình trang trí che)" % tag,
                   len(cards) >= 4 and all(c[1] and c[2] is not False for c in cards), cards)
                s.js("() => VTX.hubGo('real')"); s.page.wait_for_timeout(1200)
                s.shot("vtx2-thuemay-cuoi-%s.png" % tag)
                if w < 700:
                    s.js("() => scrollTo({ top: 0, behavior: 'instant' })"); s.page.wait_for_timeout(300); s.page.click('#vtx-bbar [data-vbb="acct"]'); s.page.wait_for_timeout(600)
                    s.shot("vtx2-taikhoan-%s.png" % tag)
                ck("ảnh %s: không tràn ngang, không lỗi trang" % tag, s.js("() => document.documentElement.scrollWidth <= innerWidth") and not s.errors, s.errors)
                errs += s.errors + ["console: " + x for x in s.console]
                s.close()

        print("11b. Dải chữ chạy dài (như web thật ~7000 px) không kéo rộng cột phải / không cắt khung Thuê thêm máy")
        FB = """() => { const fb = document.getElementById('freebar'), tr = document.getElementById('fb-track'); if (!fb || !tr) return 'thiếu #freebar';
          tr.innerHTML = ('<span>💰 Nạp 1 lần: 300.000đ → giảm 30% · 400.000đ → giảm 35% · 1.000.000đ → giảm 40% — điện thoại đám mây ai nhanh tay thì được trước!</span>').repeat(10);
          fb.hidden = false; return 'ok'; }"""
        MEAS = """() => { const q = s => document.querySelector(s), r = e => e ? e.getBoundingClientRect() : null, g = r(q('.vtx-grid')), sd = r(q('.vtx-side')),
            rent = r(q('#vtx-rent')), slot = r(q('#vtx-fbslot')), tr = q('#fb-track'), vw = document.documentElement.clientWidth;
          return { vw, grid: g && Math.round(g.right), side: sd && [Math.round(sd.left), Math.round(sd.right), Math.round(sd.width)], rent: rent && Math.round(rent.width),
            slot: slot && Math.round(slot.width), track: tr ? Math.round(tr.getBoundingClientRect().width) : 0, inSlot: !!(tr && q('#vtx-fbslot') && q('#vtx-fbslot').contains(tr)),
            hs: document.documentElement.scrollWidth > innerWidth }; }"""
        for (w, h) in ((1366, 860), (1280, 800), (390, 844)):
            s = Site(br, html, vp=(w, h)); s.ready(); r0 = s.js(FB); s.page.wait_for_timeout(500); m = s.js(MEAS)
            ck("%dpx: dải chữ dài nằm trong cột phải (#vtx-fbslot); cột phải, khung Thuê thêm máy và khe dải chữ KHÔNG rộng quá lưới / màn" % w,
               r0 == "ok" and m["inSlot"] and m["track"] > 3000 and bool(m["side"]) and m["side"][1] <= min(m["grid"], m["vw"]) + 1
               and m["rent"] <= m["side"][2] + 1 and m["slot"] <= m["side"][2] + 1 and not m["hs"], (r0, m))
            if w == 1366: s.shot("vtx2-dai-chu-chay-1366.png")
            errs += s.errors + ["console: " + x for x in s.console]
            s.close()

        print("12. Không lỗi JS / console")
        ck("không có lỗi trang / lỗi console / hộp thoại ngoài ý muốn ở mọi bước", not errs, errs[:12])
        br.close()
    print("\n%d/%d đạt" % (OK, OK + FAIL) + (" · ảnh: " + SHOTS))
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
