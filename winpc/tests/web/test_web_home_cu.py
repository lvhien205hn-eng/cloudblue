# -*- coding: utf-8 -*-
"""12/12e (#115 #117 #118) · Trang chủ web (blueroblox-site/index.html) GIỮ Y NGUYÊN GIAO DIỆN CŨ cho khách đã đăng nhập
   (chủ shop 19:09–19:15: "trang chủ bên ngoài giao diện cũ sao thì giữ nguyên k đc thay đổi"; chỉ trang điều khiển máy play.html giữ bản mới).
   Kiểm: không còn giao diện Ví Thẻ Xếp (không #vtx-home / #vtx-hub / đầu mục / thanh menu dưới / nhắc nổi), khung "Máy đám mây của bạn" cũ đủ máy,
   menu 'Sản phẩm'; đường dẫn nhanh play.html + thư nhắc hạn dùng vẫn chạy (#topup · #renew=<máy> · #renew=<máy thật> · #renew=vps:<máy> · #rent=<sp>).
   Chrome thật (Playwright) + Supabase giả (fake_supabase.js, mượn HOOK / dữ liệu của test_web_bluereal.py); chỉ dữ liệu giả, không gọi ra ngoài.
   python3 winpc/tests/web/test_web_home_cu.py [blueroblox-site/index.html]   (CHROME=<đường dẫn chrome> nếu không ở /usr/bin/google-chrome)"""
import json, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_web_bluereal as R                                       # noqa: E402  (HOOK máy thật, ME, iso, FAKE)

HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
ICON = os.path.join(os.path.dirname(os.path.abspath(HTML)), "icon-512.png")
ORIGIN = R.ORIGIN
SHOTS = os.environ.get("SHOTS") or "/tmp/shots-home-cu"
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
        br = pw.chromium.launch(executable_path=os.environ.get("CHROME") or "/usr/bin/google-chrome", args=["--no-sandbox"])

        print("1. Đã đăng nhập → trang chủ GIAO DIỆN CŨ y nguyên (máy tính 1320×820 · điện thoại 390×844, Sáng / Tối)")
        OLD = """() => ({ vtx: typeof window.VTX !== 'undefined', home: !!document.getElementById('vtx-home'),
            cls: ['vtx-on', 'vtx-mine'].filter(c => document.body.classList.contains(c)), hub: !!document.getElementById('vtx-hub') || !!document.getElementById('vtx-hubtabs'),
            sec: document.querySelectorAll('#grid > .vh-sec').length, bar: !!document.getElementById('vtx-bbar'), rem: !!document.getElementById('vtx-remind'),
            link: !!document.getElementById('vtx-uilink'), old: getComputedStyle(document.getElementById('m3-mine')).display,
            cards: document.querySelectorAll('#m3-mine-list .m3m-card').length, nav: (document.querySelector('header.top nav a[href="#shop"] span') || {}).innerText,
            hs: document.documentElement.scrollWidth > innerWidth })"""
        for theme in ("light", "dark"):
            for (w, h) in ((1320, 820), (390, 844)):
                s = Site(br, html, vp=(w, h), theme=theme, wait=3400)
                st = s.js(OLD); tag = "%s-%dx%d" % ("sang" if theme == "light" else "toi", w, h)
                ck("%s: không còn giao diện Ví Thẻ Xếp (không VTX / #vtx-home / thanh tab / đầu mục / thanh menu dưới / nhắc nổi / lối 'Dùng giao diện mới')" % tag,
                   not st["vtx"] and not st["home"] and not st["cls"] and not st["hub"] and st["sec"] == 0 and not st["bar"] and not st["rem"] and not st["link"], st)
                ck("%s: khung 'Máy đám mây của bạn' cũ hiện đủ máy, menu vẫn 'Sản phẩm', không tràn ngang" % tag,
                   st["old"] != "none" and st["cards"] >= 6 and (w < 700 or st["nav"] == "Sản phẩm") and not st["hs"], st)
                s.shot("trang-chu-cu-%s.png" % tag)
                errs += s.errors + ["console: " + x for x in s.console]
                s.close()

        print("2. Đường dẫn nhanh (play.html + thư nhắc hạn dùng): #topup · #renew=<máy> · #renew=<máy thật> · #renew=vps:<máy> · #rent=<sp> — xong thì xoá hash")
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
        ck("/#renew=vps:<máy> → openVmach() chờ bảng vps_machines rồi openRenew → hộp gia hạn VPS-A1; hash đã xoá",
           s.vis("#renewdlg") and "VPS-A1" in (s.txt("#rn-name") or "") and s.js("() => location.hash") == "", (s.txt("#rn-name"), s.js("() => location.href")))
        s.close()
        s = Site(br, html, path="/#renew=vps:30000000-0000-4000-8000-000000000999", wait=3600)
        ck("/#renew=vps:<máy không có> → chỉ mở danh sách VPS, không mở hộp gia hạn", s.vis("#vmach") and not s.vis("#renewdlg"))
        s.close()
        for k, cls in (("real", "real"), ("gpu", "vps")):
            s = Site(br, html, path="/#rent=" + k, wait=4200)
            rp = s.js("c => { const r = document.querySelector('#grid > .m3-row.' + c); return { top: r ? Math.round(r.getBoundingClientRect().top) : null, h: location.hash }; }", cls)
            ck("/#rent=%s → cuộn tới dòng sản phẩm đó trong mục Sản phẩm cũ; hash đã xoá" % k, rp["top"] is not None and -5 <= rp["top"] <= 300 and rp["h"] == "", rp)
            errs += s.errors + ["console: " + x for x in s.console]
            s.close()

        print("3. Không lỗi JS / console")
        ck("không có lỗi trang / lỗi console / hộp thoại ngoài ý muốn ở mọi bước", not errs, errs[:12])
        br.close()
    print("\n%d/%d đạt" % (OK, OK + FAIL) + (" · ảnh: " + SHOTS))
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
