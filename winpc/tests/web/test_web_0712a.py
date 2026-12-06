# -*- coding: utf-8 -*-
"""web-3.40 · 07/12a — 4 phần trên web (Chrome thật / Playwright + Supabase giả):
   1. ô 🔑 "Nhập mã nhận máy" LUÔN hiện ở trang chủ (cả khi chưa đăng nhập) · đăng nhập xong tự nhận mã đang chờ · nhận đủ 3 loại mã
   2. giá sản phẩm nhập được số lẻ (350đ — trước ô giá bước 100 chặn) · giá gói thời gian cũng vậy
   3. 💻 Máy PC: dòng ⚖️ cân CPU từng máy (agent 07.12a — info.cpu_fair) + nút ⚖️ Cân CPU BẬT / TẮT (bản kê agent.cpu_fair) + công bố bản mới giữ công tắc
   4. 🧩 VPS ảo hoá: dòng 🌐 Google Chrome từng VPS (agent 07.12a — info.chrome)
   python3 winpc/tests/web/test_web_0712a.py [blueroblox-site/index.html]"""
import json, os, re, sys
_VMT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_web_vm.py")
_src = open(_VMT, encoding="utf-8").read(); _B = {"__name__": "test_web_vm_base", "__file__": _VMT}
exec(compile(_src[:_src.index("def main():")], _VMT, "exec"), _B)          # dùng lại bộ dựng của bài thử VPS ảo hoá (dữ liệu VPS, hook máy chủ, mở tab admin)
ck, iso, vm_data, admin_open = _B["ck"], _B["iso"], _B["vm_data"], _B["admin_open"]
VPC1, VPC2, HOOK, HTML, FAKE, ORIGIN = _B["VPC1"], _B["VPC2"], _B["HOOK"], _B["HTML"], _B["FAKE"], _B["ORIGIN"]
from playwright.sync_api import sync_playwright

WINPC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
MANIFEST = json.load(open(os.path.join(WINPC, "manifest.json"), encoding="utf-8"))
REPO = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/"
SHA = "0123456789abcdef0123456789abcdef01234567"
CHROME = "/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None


class Pg:
    """Trang riêng: bơm __FAKE_INIT + hook + mã chạy trước (extra) rồi mới mở trang."""
    def __init__(self, br, html, init, path="/", extra="", vp=(1360, 900)):
        self.errors, self.dialogs, self.html = [], [], html
        self.ctx = br.new_context(viewport={"width": vp[0], "height": vp[1]}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        self.ctx.add_init_script("window.__FAKE_INIT = %s; %s try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); } catch (e) {}"
                                 % (json.dumps(init), extra))
        self.page = self.ctx.new_page(); self.fake = open(FAKE, encoding="utf-8").read()
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append("pageerror: " + str(e).splitlines()[0][:300]))
        self.page.on("dialog", lambda d: (self.dialogs.append(d.message), d.accept()))
        self.page.goto(ORIGIN + path, wait_until="load"); self.page.wait_for_timeout(2400)

    def route(self, r):
        u = r.request.url; cors = {"access-control-allow-origin": "*"}
        if u.split("#")[0].split("?")[0] in (ORIGIN + "/admin", ORIGIN + "/"): return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        if "supabase-js" in u: return r.fulfill(status=200, content_type="application/javascript", body=self.fake)
        if u.startswith(REPO + "main/winpc/manifest.json"):
            return r.fulfill(status=200, content_type="text/plain; charset=utf-8", body=json.dumps(MANIFEST), headers=cors)
        if u.startswith("https://api.github.com/repos/lvhien205hn-eng/cloudblue/commits/main"):
            return r.fulfill(status=200, content_type="application/json", body=json.dumps({"sha": SHA, "commit": {}}), headers=cors)
        m = re.match(re.escape(REPO) + r"([0-9a-f]{40}|main)/winpc/((?:agent|lib|os|pe|linux)/[A-Za-z0-9_.-]+)$", u)
        if m:
            p = os.path.join(WINPC, *m.group(2).split("/"))
            if not os.path.isfile(p): return r.fulfill(status=404, content_type="text/plain", body="404: Not Found", headers=cors)
            return r.fulfill(status=200, content_type="text/plain; charset=utf-8", body=open(p, "rb").read().replace(b"\r\n", b"\n") if not p.endswith((".cmd", ".ini")) else open(p, "rb").read(), headers=cors)
        return r.fulfill(status=204, body="")

    def js(self, expr, arg=None): return self.page.evaluate(expr, arg)
    def calls(self, name): return self.js("n => window.__FAKE.calls.filter(c => c.kind === 'rpc' && c.name === n).map(c => c.args)", name)
    def txt(self, sel): return self.js("q => { const e = document.querySelector(q); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; }", sel)
    def vis(self, sel): return self.js("q => { const e = document.querySelector(q); if (!e) return false; const r = e.getBoundingClientRect(); return !e.closest('[hidden]') && r.width > 0 && r.height > 0; }", sel)
    def toast(self): return self.txt("#toast") or ""
    def close(self): self.ctx.close()


def adm_tab(s, tab):
    s.js("t => { const b = document.querySelector(`#adm-tabs button[data-tab='${t}']`); if (b && !b.offsetParent) for (const g of document.querySelectorAll('#adm-grp button[data-grp]')) { g.click(); if (b.offsetParent) break; } }", tab)
    s.page.click("#adm-tabs button[data-tab='%s']" % tab)


CLAIM_HOOK = """window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
  promo_redeem_gift: a => a.p_code === 'GIFTCODE1234' ? { ok: true, android: '12', ram: 4, cpu: 2, days: 3 } : { ok: false, err: 'PROMO_INVALID' },
  cp_share_claim: a => a.p_code === 'ABCD2345' ? { kind: 'share', name: 'Máy farm 9' } : { data: null, error: { code: 'P0001', message: 'BAD_CODE' } },
  pc_share_claim: a => a.p_code === 'VGOODSHAR' ? { ok: true, kind: 'share', type: 'vm', pc: 'x', name: 'VPS-77' } : { ok: false, err: 'BAD_CODE' },
  pc_share_state: () => ({ v: 74, reinstall_lock_h: 24, shared: [] }) });"""
BASEDB = {"product_list": [], "products": [], "settings": [{"id": 1, "data": {}}], "topups": [], "orders": [], "vps_machines": [], "cloud_phones": [], "cloud_nodes": []}


def main():
    html = open(HTML, encoding="utf-8").read()
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])

        print("1. ô 🔑 nhập mã nhận máy — khách CHƯA đăng nhập")
        s = Pg(br, html, {"admin": None, "db": BASEDB}, extra=CLAIM_HOOK)
        order = s.js("() => { const a = document.getElementById('cc-box'), h = document.querySelector('section.hero'); return !!a && !!h && !!(a.compareDocumentPosition(h) & Node.DOCUMENT_POSITION_FOLLOWING); }")
        ck("ô hiện ngay đầu trang (trước khung giới thiệu) dù chưa đăng nhập, có chữ hướng dẫn + 3 loại mã", s.vis("#cc-box") and s.vis("#cc-code") and s.vis("#cc-go") and order
           and "Có mã máy được tặng" in s.txt("#cc-box") and "đăng nhập" in s.txt("#cc-sub").lower() and "chữ V + 8 ký tự" in s.txt("#cc-hint") and "12 ký tự" in s.txt("#cc-hint"), s.txt("#cc-box"))
        s.page.click("#cc-go"); s.page.wait_for_timeout(300)
        ck("bấm Nhận máy khi ô trống → nhắc dán mã, không mở đăng nhập", "Dán hoặc gõ mã" in s.toast() and s.js("() => document.getElementById('auth').hidden"), s.toast())
        s.page.fill("#cc-code", " giftcode1234 "); s.page.click("#cc-go"); s.page.wait_for_timeout(400)
        ck("có mã mà chưa đăng nhập → giữ mã (sessionStorage) + mở hộp đăng nhập + báo 'xong là máy tự về tài khoản', chưa gọi máy chủ",
           s.js("() => sessionStorage.getItem('cb_code_wait')") == "giftcode1234" and not s.js("() => document.getElementById('auth').hidden")
           and "tự về tài khoản" in s.toast() and s.calls("promo_redeem_gift") == [], (s.js("() => sessionStorage.getItem('cb_code_wait')"), s.toast()))
        ck("không lỗi trang", not s.errors, s.errors); s.close()

        print("2. khách ĐÃ đăng nhập (vừa đăng nhập xong, có mã đang chờ) + 3 loại mã")
        s = Pg(br, html, {"admin": False, "db": BASEDB}, extra=CLAIM_HOOK + " try { sessionStorage.setItem('cb_code_wait', 'giftcode1234'); } catch (e) {}")
        s.page.wait_for_timeout(900)
        ck("đăng nhập xong → tự nhận mã đang chờ ĐÚNG 1 lần (promo_redeem_gift GIFTCODE1234), xoá mã chờ, báo nhận máy tặng thành công",
           s.calls("promo_redeem_gift") == [{"p_code": "GIFTCODE1234"}] and s.js("() => sessionStorage.getItem('cb_code_wait')") is None and "Nhận máy tặng thành công" in s.toast()
           and s.js("() => document.getElementById('cc-code').value") == "", (s.calls("promo_redeem_gift"), s.toast()))
        ck("ô vẫn hiện khi đã đăng nhập, chữ đổi thành 'về tài khoản của bạn'", s.vis("#cc-box") and "về tài khoản của bạn" in s.txt("#cc-sub"), s.txt("#cc-sub"))
        s.js("() => { document.querySelectorAll('.modal').forEach(m => { m.hidden = true; }); }")
        s.page.fill("#cc-code", "abcd-2345"); s.page.press("#cc-code", "Enter"); s.page.wait_for_timeout(500)
        ck("mã 8 ký tự (Enter) → cp_share_claim ABCD2345 · báo đã thêm máy được chia sẻ", s.calls("cp_share_claim") == [{"p_code": "ABCD2345"}] and "Máy farm 9" in s.toast(), s.toast())
        s.js("() => { document.querySelectorAll('.modal').forEach(m => { m.hidden = true; }); }")
        s.page.fill("#cc-code", "v-good shar"); s.page.click("#cc-go"); s.page.wait_for_timeout(500)
        ck("mã VPS (V + 8) → pc_share_claim VGOODSHAR · báo đã thêm VPS · xoá ô", s.calls("pc_share_claim") == [{"p_code": "VGOODSHAR"}] and "VPS-77" in s.toast()
           and s.js("() => document.getElementById('cc-code').value") == "", s.toast())
        s.page.fill("#cc-code", "SAIMA999999"); s.page.click("#cc-go"); s.page.wait_for_timeout(400)
        ck("mã sai → báo lỗi, giữ mã trong ô", s.calls("promo_redeem_gift")[-1] == {"p_code": "SAIMA999999"} and s.js("() => document.getElementById('cc-code').value") == "SAIMA999999")
        ck("ô cũ trong bảng 'Điện thoại đám mây của tôi' vẫn dùng chung hàm nhận mã", s.js("() => typeof claimAnyCode === 'function' && /claimAnyCode\\(\\$\\(\"cp-code\"\\)\\.value\\)/.test(document.documentElement.innerHTML)"))
        ck("không lỗi trang", not s.errors, s.errors); s.close()
        s = Pg(br, html, {"admin": False, "db": BASEDB}, extra=CLAIM_HOOK, vp=(390, 820))
        w = s.js("() => { const r = document.getElementById('cc-box').getBoundingClientRect(), g = document.getElementById('cc-go').getBoundingClientRect(); return [r.width, g.right <= window.innerWidth + 1, document.documentElement.scrollWidth <= window.innerWidth + 1]; }")
        ck("điện thoại 390 px: ô nằm gọn, nút không tràn, trang không cuộn ngang", w[1] and w[2], w); s.close()

        print("3. giá sản phẩm nhập số lẻ (350đ)")
        s = Pg(br, html, {"admin": True, "db": BASEDB}, path="/admin", vp=(1500, 1000))
        adm_tab(s, "prod")
        s.page.wait_for_timeout(500); s.js("() => { document.getElementById('pf-details').open = true; }")
        v = s.js("() => { const i = document.getElementById('pf-vnd'); i.value = '350'; const a = i.checkValidity(); i.value = '1234567'; const b = i.checkValidity(); i.value = '-5'; const c = i.checkValidity(); return [a, b, c, i.step]; }")
        ck("ô Giá nhận 350 và 1.234.567 (trước: bước 100 chặn 350) · vẫn chặn số âm", v == [True, True, False, "1"], v)
        s.js("() => { document.getElementById('pf-c').value = 'vps'; syncPlanUI(); document.getElementById('pf-plan-add').click(); }"); s.page.wait_for_timeout(100)
        v2 = s.js("() => { const i = document.querySelector('#pf-plans .plan-row input[placeholder=\"Giá (VND)\"]'); i.value = '350'; return [i.checkValidity(), i.step]; }")
        ck("giá gói thời gian cũng nhận 350 (trước: bước 1000)", v2 == [True, "1"], v2)
        s.close()

        print("4. 💻 Máy PC: ⚖️ cân CPU từng máy + nút BẬT / TẮT + công bố giữ công tắc")
        AG = {"ver": "05.12a", "base": REPO + "main/winpc", "files": {"agent/pcagent.py": "a" * 64}}
        CF = {"t": 1796600000, "g": [70.2, 9.8], "n": [36, 36], "vm": [3, 1], "use": [20.1, 2.0], "pin": 1, "deny": 0, "why": "", "mv24": 2,
              "last": [{"n": "Ld9BoxHeadless.exe", "to": 1, "t": 1796600000}, {"n": "<img src=x onerror=window.__xss=1>", "to": 1, "t": 1796600000}], "cfg": [35, 15, 2, 900], "pc": 1}
        pcs = [{"id": "p1", "name": "May-01", "approved": True, "status": "ready", "os": "win10", "created_at": iso(-9e5), "last_seen": iso(-10),
                "info": {"agent": "07.12a", "cpu": "Intel(R) Xeon(R) CPU E5-2686 v4 @ 2.30GHz", "cores": 72, "cpu_fair": CF}},
               {"id": "p2", "name": "May-02", "approved": True, "status": "ready", "os": "win10", "created_at": iso(-8e5), "last_seen": iso(-10),
                "info": {"agent": "07.12a", "cpu": "Intel(R) Xeon(R) CPU E5-2686 v4 @ 2.30GHz", "cores": 72, "cpu_fair": {"g": [12, 3], "n": [36, 36], "why": "ranh", "mv24": 0}}},
               {"id": "p3", "name": "May-03", "approved": True, "status": "ready", "os": "win10", "created_at": iso(-7e5), "last_seen": iso(-10),
                "info": {"agent": "07.12a", "cpu": "Intel(R) Xeon(R) CPU E5-2686 v4 @ 2.30GHz", "cores": 72, "cpu_fair": {"off": True, "t": 1}}}]
        db = dict(BASEDB, pc_machines=pcs, pc_orders=[], pc_settings=[{"id": 1, "enroll_hash": None, "enroll_made_at": None, "auto_approve": False, "agent": AG, "poll_s": 30}])
        hk = """window.__FAKE_HOOK = { admin_stats: () => ({ generated_at: '05:00 07/12/2026', revenue_total: 1, customers: 1, top_products: [] }),
          pc_admin_settings: a => { const row = window.__FAKE.db.pc_settings[0]; Object.assign(row, JSON.parse(JSON.stringify((a && a.p_patch) || {}))); return { data: true, error: null }; } };"""
        s = Pg(br, html, {"admin": True, "db": db}, path="/admin", extra=hk, vp=(1600, 1000))
        adm_tab(s, "pc")
        s.page.wait_for_timeout(1500)
        t1 = s.txt("#pctbl tr[data-pc='p1']") or ""; t2 = s.txt("#pctbl tr[data-pc='p2']") or ""; t3 = s.txt("#pctbl tr[data-pc='p3']") or ""
        tip = s.js("() => { const e = [...document.querySelectorAll(\"#pctbl tr[data-pc='p1'] [title]\")].find(x => x.textContent.includes('⚖️')); return e ? e.getAttribute('title') : ''; }")
        ck("máy đang cân: '⚖️ CPU 1: 70% · CPU 2: 10% · đã dời 2 lượt/24h · 1 app đang chạy ở CPU mới' + ô gợi ý ghi app vừa dời",
           "⚖️ CPU 1: 70% · CPU 2: 10% · đã dời 2 lượt/24h · 1 app đang chạy ở CPU mới" in t1 and "Ld9BoxHeadless.exe → CPU 2" in tip, (t1, tip))
        ck("máy rảnh: 'máy còn rảnh — chưa cần cân' · máy đã tắt cân: 'Cân CPU: đang tắt'", "CPU 1: 12% · CPU 2: 3% · máy còn rảnh — chưa cần cân" in t2 and "Cân CPU: đang tắt" in t3, (t2, t3))
        ck("tên app lạ không chạy mã", s.js("() => window.__xss") is None and not s.js("() => !!document.querySelector('#pctbl img')"))
        ck("nút ⚖️ Cân CPU: BẬT (bản kê chưa có cpu_fair)", (s.txt("#pca-cpufair") or "") == "⚖️ Cân CPU: BẬT", s.txt("#pca-cpufair"))
        s.page.click("#pca-cpufair"); s.page.wait_for_timeout(700)
        sv = s.calls("pc_admin_settings")
        ck("bấm → hỏi lại → lưu bản kê y nguyên + cpu_fair: false → nút thành TẮT (đỏ)", s.dialogs and "TẮT cân CPU" in s.dialogs[-1] and sv
           and sv[-1]["p_patch"]["agent"] == dict(AG, cpu_fair=False) and (s.txt("#pca-cpufair") or "") == "⚖️ Cân CPU: TẮT", (s.dialogs, sv, s.txt("#pca-cpufair")))
        s.page.click("#pca-pub"); s.page.wait_for_function("() => !document.getElementById('pca-pub').disabled", timeout=20000); s.page.wait_for_timeout(700)
        sv = s.calls("pc_admin_settings")
        ck("công bố bản agent mới khi đang TẮT → bản kê mới vẫn giữ cpu_fair: false", sv and sv[-1]["p_patch"]["agent"].get("ver") == MANIFEST["ver"]
           and sv[-1]["p_patch"]["agent"].get("cpu_fair") is False and (s.txt("#pca-cpufair") or "") == "⚖️ Cân CPU: TẮT", (sv[-1] if sv else None, s.toast()))
        s.page.click("#pca-cpufair"); s.page.wait_for_timeout(700)
        sv = s.calls("pc_admin_settings")
        ck("bấm lại → BẬT: bỏ trường cpu_fair khỏi bản kê, giữ bản agent vừa công bố", "cpu_fair" not in sv[-1]["p_patch"]["agent"] and sv[-1]["p_patch"]["agent"]["ver"] == MANIFEST["ver"]
           and (s.txt("#pca-cpufair") or "") == "⚖️ Cân CPU: BẬT", sv[-1])
        ck("không lỗi trang", not s.errors, s.errors); s.close()

        print("5. 🧩 VPS ảo hoá: 🌐 Google Chrome từng VPS")
        vmd = vm_data()
        pcv = [{"id": VPC1, "vm": 12, "chrome": {"s": "present", "v": "131.0.6778.86"}},
               {"id": VPC2, "vm": 13, "chrome": {"s": "fail", "n": 2, "e": "URLError <img src=x onerror=window.__xss2=1>"}}]
        s = Pg(br, html, {"admin": True, "db": dict(BASEDB, pc_machines=pcv)}, path="/admin", vp=(1600, 1000),
               extra="window.__VM = %s; %s" % (json.dumps(vmd), HOOK))
        admin_open(s, "vps"); s.page.wait_for_timeout(600)
        r12 = s.txt('[data-vmv="12"]') or ""; r13 = s.txt('[data-vmv="13"]') or ""
        ck("VPS-12: '🌐 Google Chrome đã có 131.0.6778.86'", "Google Chrome đã có 131.0.6778.86" in r12, r12)
        ck("VPS-13: 'Chưa cài được Google Chrome (đã thử 2): URLError … — máy tự thử lại sau 2 giờ' · lỗi lạ không chạy mã",
           "Chưa cài được Google Chrome (đã thử 2)" in r13 and "tự thử lại sau 2 giờ" in r13 and s.js("() => window.__xss2") is None, r13)
        ck("đọc pc_machines 1 lần (id + info->chrome, chỉ máy ảo)", any(c.get("table") == "pc_machines" and "info->chrome" in (c.get("cols") or "")
           for c in s.js("() => window.__FAKE.calls.filter(c => c.kind === 'from')")))
        ck("không lỗi trang", not s.errors, s.errors); s.close()
        br.close()
    print("\nKẾT QUẢ: %d đạt, %d lỗi" % (_B["OK"], _B["FAIL"]))
    sys.exit(1 if _B["FAIL"] else 0)


if __name__ == "__main__":
    main()
