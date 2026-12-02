# -*- coding: utf-8 -*-
"""03/12 · web-3.16 — SHOP QUÁ 1.000 KHÁCH: Supabase trả tối đa 1.000 dòng / lần hỏi → trang quản trị cũ chỉ biết 1.000 khách mới nhất.
   Thử trên Chrome thật (Playwright) + Supabase giả có 2.350 khách, giới hạn 1.000 dòng / lần hỏi:
     · ô tìm ra khách CŨ (hỏi máy chủ admin_cust_search — cả theo mã khách), kể cả khi chưa tải xong khách cũ
     · 3 ô số liệu lấy số đếm trên máy chủ · mở thẻ 👥 thì tự tải dần khách cũ hơn
     · lệnh nạp / đơn của khách cũ hiện đúng tên (không còn "?") · khách cũ xin làm CTV vẫn hiện
     · cộng tiền cho khách cũ → bảng hiện số mới · Supabase chưa có hàm tìm (SQL v80) → vẫn tìm được bằng cách hỏi thẳng bảng
   python3 winpc/tests/web/test_web_khach1000.py [blueroblox-site/index.html]"""
import json, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
FAKE = os.path.join(HERE, "fake_supabase.js")
HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
ORIGIN = "https://cloudblue.test"
SHOTS = os.environ.get("SHOTS") or "/tmp/shots-khach1000"
N = 2350
OK = FAIL = 0


def uid(i): return "00000000-0000-4000-8000-%012d" % (100000 + i)


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


SEED = """(() => {
  const F = window.__FAKE; F.maxRows = 1000; F.strict = true;
  const t0 = Date.parse('2026-12-01T00:00:00Z');
  for (let i = 1; i <= %d; i++) F.db.profiles.push({ id: '00000000-0000-4000-8000-' + String(100000 + i).padStart(12, '0'), username: 'khach' + String(i).padStart(4, '0'),
    email: 'k' + i + '@thu.test', role: 'user', locked: false, balance: i === 2300 ? 77000 : 1000, ctv_status: i === 2200 ? 'pending' : null, ctv_note: i === 2200 ? 'xin lam ctv' : null,
    created_at: new Date(t0 - i * 60000).toISOString() });
  F.db.profiles[0].created_at = new Date(t0 + 60000).toISOString();
  window.__SRV = { search: 0, mode: 'ok' };
  window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
    admin_cust_summary: () => { const c = F.db.profiles.filter(p => p.role !== 'admin'); return { users: c.length, balance: c.reduce((s, p) => s + (+p.balance || 0), 0) }; },
    admin_cust_search: (a) => { if (window.__SRV.mode === 'none') return { data: null, error: { code: 'PGRST202', message: 'Could not find the function public.admin_cust_search' } };
      window.__SRV.search++; const q = String(a.p_q || '').toLowerCase();
      return F.db.profiles.filter(p => String(p.username || '').toLowerCase().includes(q) || String(p.email || '').toLowerCase().includes(q) || p.id === q).slice(a.p_offset || 0, (a.p_offset || 0) + (a.p_limit || 50)); },
    admin_adjust_balance: (a) => { const p = F.db.profiles.find(x => x.id === a.p_user); if (p) p.balance = (+p.balance || 0) + a.p_delta; return null; },
  });
})();""" % N


class Site:
    def __init__(self, browser, html):
        self.errors = []
        self.ctx = browser.new_context(viewport={"width": 1500, "height": 1000}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        init = {"admin": True, "db": {"product_list": [], "products": [], "cloud_phones": [], "pc_machines": [],
                                      "topups": [{"id": 9, "user_id": uid(2300), "amount": 50000, "status": "done", "memo": "NAPCU", "created_at": "2026-12-02T03:00:00Z"},
                                                 {"id": 8, "user_id": uid(5), "amount": 20000, "status": "done", "memo": "NAPMOI", "created_at": "2026-12-02T02:00:00Z"}],
                                      "orders": [{"id": 7, "user_id": uid(2250), "product_id": "p1", "product_name": "Hang thu", "qty": 1, "total": 10000, "status": "done",
                                                  "created_at": "2026-12-02T01:00:00Z"}]}}
        self.ctx.add_init_script("window.__FAKE_INIT = %s; try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); } catch (e) {}" % json.dumps(init))
        self.page = self.ctx.new_page(); self.html = html; self.fake = open(FAKE, encoding="utf-8").read() + "\n" + SEED
        self.page.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append("pageerror: " + str(e).splitlines()[0][:300]))
        self.page.on("dialog", lambda d: (self.errors.append("DIALOG: " + d.message[:200]), d.dismiss()))
        self.page.goto(ORIGIN + "/admin", wait_until="load")
        self.page.wait_for_timeout(2500)

    def route(self, route):
        u = route.request.url
        if u.split("#")[0] in (ORIGIN + "/admin", ORIGIN + "/"): return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        if "supabase-js" in u: return route.fulfill(status=200, content_type="application/javascript", body=self.fake)
        return route.fulfill(status=204, body="")

    def js(self, expr, arg=None): return self.page.evaluate(expr, arg)
    def txt(self, sel): return self.js("q => { const e = document.querySelector(q); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; }", sel)
    def shot(self, name): os.makedirs(SHOTS, exist_ok=True); self.page.screenshot(path=os.path.join(SHOTS, name))
    def tab(self, t, wait=500): self.js("t => document.querySelector('#adm-tabs button[data-tab=\"' + t + '\"]').click()", t); self.page.wait_for_timeout(wait)
    def rows(self, sel): return self.js("q => [...document.querySelectorAll(q + ' tr')].map(r => r.innerText.replace(/\\s+/g, ' ').trim())", sel)
    def find(self, q, wait=900):
        self.page.fill("#cq", q); self.page.wait_for_timeout(wait)


def main():
    html = open(HTML, encoding="utf-8").read()
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        s = Site(br, html)
        print("1. Vừa mở quản trị (chưa mở thẻ 👥): mới có 1.000 khách mới nhất, nhưng số liệu + tên khách cũ đã đúng")
        ck("Supabase giả chỉ trả 1.000 dòng / lần hỏi (như thật)", s.js("async () => (await sb.from('profiles').select('*').order('created_at', { ascending: false }).limit(5000)).data.length") == 1000)
        n0 = s.js("() => ADM.users.length")
        ck("chưa mở thẻ 👥 → chưa tải hết khách (không tốn công khi admin chỉ xem Tổng quan)", 1000 <= n0 < 1100 and s.js("() => CUSTX.allDone") is False, n0)
        s.tab("tx")
        rows = s.rows("#ttbl")
        ck("lệnh nạp của khách CŨ (ngoài 1.000 khách mới nhất) hiện đúng tên khách2300 — không còn '?'", any("NAPCU" in r and "khach2300" in r for r in rows) and not any("NAPCU" in r and "?" in r.split("NAPCU")[0] for r in rows), rows[:4])
        s.tab("ord")
        rows = s.rows("#otbl")
        ck("đơn của khách cũ cũng hiện đúng tên khach2250", any("khach2250" in r for r in rows), rows[:3])
        ck("không lỗi trang", not s.errors, s.errors)

        print("2. Mở thẻ 👥 Khách")
        s.js("() => { window.__FAKE.delay = 400; }")                      # mạng chậm: để kịp thử lúc khách cũ CHƯA tải xong
        s.tab("cust", 300)
        ck("ô 'Khách đã đăng ký' = 2.350 (đếm trên máy chủ, không tính admin) — không còn đứng ở 1.000", s.txt("#k-users") == "2.350", s.txt("#k-users"))
        ck("ô 'Tổng số dư' tính đủ mọi khách (2.349 × 1.000đ + 77.000đ = 2.426.000đ)", "2.426.000" in (s.txt("#k-bal") or ""), s.txt("#k-bal"))
        ck("khách cũ xin làm CTV (khach2200) vẫn hiện ở ô chờ duyệt", "khach2200" in (s.txt("#ctv-req") or ""), s.txt("#ctv-req"))
        s.find("khach2345", 1300)
        rows = s.rows("#ctbl")
        ck("gõ tên khách CŨ lúc khách cũ chưa tải xong → máy chủ tìm trong TẤT CẢ khách, ra đúng khach2345",
           any("khach2345" in r for r in rows) and s.js("() => window.__SRV.search") >= 1 and "TẤT CẢ" in (s.txt("#cust-note") or ""), (rows[:2], s.txt("#cust-note")))
        s.shot("1-tim-khach-cu.png")
        s.js("() => { window.__FAKE.delay = 0; }"); s.page.wait_for_timeout(2500)
        ck("nền tự tải dần khách cũ hơn: đủ 2.351 hồ sơ (2.350 khách + admin), không lặp", s.js("() => [ADM.users.length, new Set(ADM.users.map(u => u.id)).size, CUSTX.allDone]") == [N + 1, N + 1, True],
           s.js("() => [ADM.users.length, CUSTX.allDone]"))
        s.find("")
        rows = s.rows("#ctbl")
        ck("xoá ô tìm → bảng về danh sách mới nhất trước (khach0001 đầu bảng), có nút 'Hiện thêm khách · đang hiện 200/2351'", "khach0001" in rows[1] or "khach0001" in rows[0]
           and any("đang hiện 200/2351" in r for r in rows), rows[:2] + rows[-2:])
        s.find("k2301@thu.test")
        ck("tìm theo email của khách cũ", any("khach2301" in r for r in s.rows("#ctbl")))
        s.find(uid(2222))
        ck("tìm theo MÃ KHÁCH (dán nguyên mã) — chỉ máy chủ tìm được kiểu này", any("khach2222" in r for r in s.rows("#ctbl")), s.rows("#ctbl")[:2])
        s.find("khongcoaihet")
        ck("không ai khớp → ghi rõ 'Không có khách nào khớp … (đã tìm trong tất cả khách)'", "Không có khách nào khớp" in (s.txt("#cust-note") or "") and "đã tìm trong tất cả khách" in (s.txt("#cust-note") or ""), s.txt("#cust-note"))
        ck("không lỗi trang", not s.errors, s.errors)

        print("3. Thao tác trên khách cũ")
        s.find("khach2300")
        s.js("id => { document.getElementById('adj-' + id).value = '5000'; document.querySelector('[data-adj=\"' + id + '\"]').click(); }", uid(2300))
        s.page.wait_for_timeout(1800)
        row = next((r for r in s.rows("#ctbl") if "khach2300" in r), "")
        ck("cộng 5.000đ cho khách cũ → bảng hiện số dư mới 82.000đ (hồ sơ khách cũ được lấy lại sau thao tác)", "82.000" in row, row)
        ck("… ô tổng số dư cũng tăng theo (2.431.000đ)", "2.431.000" in (s.txt("#k-bal") or ""), s.txt("#k-bal"))
        s.find("khach23")
        n_before = len(s.rows("#ctbl"))
        s.js("id => { document.getElementById('adj-' + id).value = '123'; }", uid(2301))
        s.js("async () => { custMerge([{ id: '00000000-0000-4000-8000-999999999999', username: 'khach23moi', email: 'm@thu.test', role: 'user', balance: 0, created_at: new Date().toISOString() }]); custSoft(); }")
        ck("admin đang gõ số tiền trong bảng mà nền tải thêm khách → KHÔNG vẽ đè (số đang gõ còn nguyên), vẽ lại ở lần sau",
           s.js("id => document.getElementById('adj-' + id).value", uid(2301)) == "123" and len(s.rows("#ctbl")) == n_before and s.js("() => CUSTX.dirty") is True)
        s.js("id => { document.getElementById('adj-' + id).value = ''; }", uid(2301)); s.find("khach2300")
        s.js("id => document.querySelector('[data-cust=\"' + id + '\"]').click()", uid(2300)); s.page.wait_for_timeout(500)
        ck("mở 'Chi tiết' khách cũ được", s.js("() => { const d = document.getElementById('custdlg') || document.querySelector('dialog[open], .dlg:not([hidden])'); return !!d && !d.hidden && /khach2300/.test(d.innerText); }"),
           s.js("() => [...document.querySelectorAll('[id$=dlg]')].filter(x => !x.hidden).map(x => x.id)"))
        s.page.keyboard.press("Escape")
        ck("không lỗi trang", not s.errors, s.errors)
        s.ctx.close()

        print("4. Supabase chưa có hàm tìm (chưa chạy SQL v80) → hỏi thẳng bảng")
        s = Site(br, html)
        s.js("() => { window.__SRV.mode = 'none'; window.__FAKE.delay = 500; window.__FAKE_HOOK.admin_cust_summary = () => ({ data: null, error: { code: 'PGRST202', message: 'no fn' } }); CUSTX.sum = null; }")
        s.js("async () => { await loadAdmin(); }")
        s.tab("cust", 200)
        ck("chưa có số đếm của máy chủ + chưa tải hết → ô khách ghi '1.000+' (không khẳng định sai)", (s.txt("#k-users") or "").endswith("+"), s.txt("#k-users"))
        s.find("khach2340", 2200)
        ck("vẫn tìm ra khách cũ (hỏi thẳng bảng profiles: tên / email chứa chữ đó)", any("khach2340" in r for r in s.rows("#ctbl")), s.rows("#ctbl")[:2])
        s.js("() => { window.__FAKE.delay = 0; }"); s.page.wait_for_timeout(3000)
        ck("tải xong khách cũ → ô khách = 2.350 (đếm số đã tải)", s.txt("#k-users") == "2.350", s.txt("#k-users"))
        ck("không lỗi trang", not s.errors, s.errors)
        s.shot("2-chua-co-ham-tim.png")
        br.close()
    print(f"\n{OK}/{OK + FAIL} đạt · ảnh: {SHOTS}")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
