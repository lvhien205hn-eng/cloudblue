# -*- coding: utf-8 -*-
"""web-3.30 · ⬆ CÔNG BỐ BẢN AGENT không còn công bố được bản kê lệch file.
   03/12: bản kê 28.11g giữ mã kiểm của pcremote.py cũ (file tải đè lên GitHub ngày 01/12 mà không tạo lại manifest.json) → máy chưa lên bản đó tải về
   báo "sai mã kiểm", kẹt ở bản cũ nhiều ngày (máy ảo bản 23.11c để 1920×1080 là giật). Nút công bố giờ:
     · tải TỪNG file agent (+ linux) rồi tự tính SHA-256 so với bản kê — lệch 1 file là KHÔNG công bố, nói rõ file nào;
     · ghim bản kê theo commit đang đứng đầu nhánh main (base = …/cloudblue/<commit>/winpc) — file tải đè lên main về sau không làm hỏng bản đã công bố.
   Chrome thật (Playwright) + Supabase giả + GitHub giả (trả đúng file trong kho mã).
   python3 winpc/tests/web/test_web_pubagent.py [blueroblox-site/index.html]"""
import json, os, re, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
WINPC = os.path.join(HERE, "..", "..")
HTML = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "index.html")
ORIGIN = "https://cloudblue.test"
FAKE = open(os.path.join(HERE, "fake_supabase.js"), encoding="utf-8").read()
MANIFEST = json.load(open(os.path.join(WINPC, "manifest.json"), encoding="utf-8"))
SHA = "0123456789abcdef0123456789abcdef01234567"                       # commit giả đang đứng đầu nhánh main
REPO = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/"
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


OLD = {"ver": "28.11g", "base": REPO + "main/winpc", "files": {"agent/pcagent.py": "a" * 64}}
DB = {"product_list": [], "products": [], "settings": [{"id": 1, "data": {}}], "topups": [], "orders": [], "vps_machines": [], "cloud_phones": [], "cloud_nodes": [],
      "pc_machines": [], "pc_orders": [], "pc_settings": [{"id": 1, "enroll_hash": None, "enroll_made_at": None, "auto_approve": False, "agent": OLD, "poll_s": 30}]}
INIT = """
window.__FAKE_INIT = %s;
window.__FAKE_HOOK = { admin_stats: () => ({ generated_at: '10:30 03/12/2026', revenue_total: 1, customers: 1, top_products: [] }),
  pc_admin_settings: a => { const row = window.__FAKE.db.pc_settings[0]; Object.assign(row, (a && a.p_patch) || {}); return { data: true, error: null }; } };
try { localStorage.setItem('br_lang', 'vi'); } catch (e) {}
"""


class Rig:
    def __init__(self, pw, html):
        self.sha, self.bad, self.gone, self.got, self.manifest = SHA, set(), set(), [], MANIFEST
        self.dialogs, self.accept, self.errors = [], True, []
        self.br = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None, args=["--no-sandbox"])
        ctx = self.br.new_context(viewport={"width": 1500, "height": 1000}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        ctx.add_init_script(INIT % json.dumps({"admin": True, "db": DB}))
        self.page = ctx.new_page(); self.html = html
        self.page.on("pageerror", lambda e: self.errors.append(str(e).splitlines()[0][:300]))
        self.page.on("dialog", self.on_dialog)
        self.page.route("**/*", self.route)
        self.page.goto(ORIGIN + "/admin", wait_until="load"); self.page.wait_for_timeout(2500)
        self.page.evaluate("""() => { const b = document.querySelector("#adm-tabs button[data-tab='pc']"); if (b && !b.offsetParent) for (const g of document.querySelectorAll('#adm-grp button[data-grp]')) { g.click(); if (b.offsetParent) break; } }""")
        self.page.click("#adm-tabs button[data-tab='pc']"); self.page.wait_for_timeout(1800)

    def on_dialog(self, d):
        self.dialogs.append(d.message)
        d.accept() if self.accept else d.dismiss()

    def route(self, r):
        u = r.request.url; cors = {"access-control-allow-origin": "*"}
        if u.split("#")[0].split("?")[0] in (ORIGIN + "/admin", ORIGIN + "/"): return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.html)
        if "supabase-js" in u: return r.fulfill(status=200, content_type="application/javascript", body=FAKE)
        if u.startswith(REPO + "main/winpc/manifest.json"):
            return r.fulfill(status=200, content_type="text/plain; charset=utf-8", body=json.dumps(self.manifest), headers=cors)
        if u.startswith("https://api.github.com/repos/lvhien205hn-eng/cloudblue/commits/main"):
            if not self.sha: return r.fulfill(status=403, content_type="application/json", body='{"message":"API rate limit exceeded"}', headers=cors)
            return r.fulfill(status=200, content_type="application/json", body=json.dumps({"sha": self.sha, "commit": {}}), headers=cors)
        m = re.match(re.escape(REPO) + r"([0-9a-f]{40}|main)/winpc/((?:agent|lib|os|pe|linux)/[A-Za-z0-9_.-]+)$", u)
        if m:
            self.got.append((m.group(1), m.group(2)))
            p = os.path.join(WINPC, *m.group(2).split("/"))
            if m.group(2) in self.gone or not os.path.isfile(p): return r.fulfill(status=404, content_type="text/plain", body="404: Not Found", headers=cors)
            return r.fulfill(status=200, content_type="text/plain; charset=utf-8", body=open(p, "rb").read() + (b"\n# tai de len ma khong tao lai ban ke" if m.group(2) in self.bad else b""), headers=cors)
        return r.fulfill(status=204, body="")

    def press(self):
        self.dialogs.clear(); self.got.clear()
        self.page.click("#pca-pub")
        self.page.wait_for_function("() => !document.getElementById('pca-pub').disabled", timeout=20000)
        self.page.wait_for_timeout(600)

    def saved(self):
        return self.page.evaluate("() => window.__FAKE.calls.filter(c => c.kind === 'rpc' && c.name === 'pc_admin_settings').map(c => c.args)")

    def toast(self): return self.page.inner_text("#toast")
    def label(self): return self.page.inner_text("#pca-pub").strip()


def main():
    html = open(HTML, encoding="utf-8").read()
    names = set(MANIFEST["files"]) | set(MANIFEST.get("linux") or {}) | set(MANIFEST.get("media") or {})
    with sync_playwright() as pw:
        s = Rig(pw, html)
        ck("mở được thẻ 💻 Máy PC, thấy bản đang công bố (28.11g)", "28.11g" in s.page.inner_text("#pca-agent"), s.page.inner_text("#pca-agent")[:200])

        print("1. file trên GitHub khác mã trong bản kê")
        s.bad = {"agent/pcremote.py"}; s.press()
        t = s.toast()
        ck("1 file bị tải đè (pcremote.py khác mã) → KHÔNG hỏi, KHÔNG lưu, nói rõ file nào + cách sửa (tạo lại manifest.json)",
           s.dialogs == [] and s.saved() == [] and "KHÔNG công bố" in t and "agent/pcremote.py" in t and "manifest.json" in t, (s.dialogs, t))
        ck("trang tự tải ĐỦ từng file agent + linux ở đúng commit đứng đầu main để tính SHA-256", {k for c, k in s.got} == names and {c for c, k in s.got} == {SHA}, sorted(s.got)[:5])
        ck("nút mở lại, chữ nút về như cũ", s.label() == "⬆ Công bố bản agent", s.label())
        s.bad = set(); s.gone = {"lib/cbcore.py"}; s.press()
        ck("1 file không còn trên GitHub (404) → cũng không công bố, ghi rõ HTTP 404", s.dialogs == [] and s.saved() == [] and "lib/cbcore.py (HTTP 404)" in s.toast(), s.toast())
        s.gone = set()

        print("2. mọi file khớp → công bố, ghim theo commit")
        s.accept = False; s.press()
        ck("hỏi lại trước khi công bố (ghi rõ đã kiểm mã từng file); chọn Huỷ → không lưu",
           len(s.dialogs) == 1 and ("Công bố bản agent %s (%d file — đã kiểm mã từng file) thay cho bản 28.11g?" % (MANIFEST["ver"], len(MANIFEST["files"]))) in s.dialogs[0]
           and s.saved() == [], s.dialogs)
        s.accept = True; s.press()
        sv = s.saved()
        want = {"ver": MANIFEST["ver"], "base": REPO + SHA + "/winpc", "files": MANIFEST["files"]}
        if MANIFEST.get("linux"): want["linux"] = MANIFEST["linux"]
        if MANIFEST.get("media"): want["media"] = MANIFEST["media"]
        ck("OK → lưu ver + files (+ linux + media) và base GHIM theo commit: …/cloudblue/<commit>/winpc (không còn …/main/winpc)", sv == [{"p_patch": {"agent": want}}], sv)
        ck("base đã ghim vẫn nằm trong kho của shop (agent chỉ nhận nguồn bắt đầu bằng …/lvhien205hn-eng/cloudblue/)",
           want["base"].startswith(REPO) and re.search(r'UPDATE_BASE = "https://raw\.githubusercontent\.com/lvhien205hn-eng/cloudblue/"', open(os.path.join(WINPC, "agent", "pcagent.py"), encoding="utf-8").read()) is not None)
        ck("báo đã công bố + dòng trạng thái đổi theo", ("Đã công bố bản agent " + MANIFEST["ver"]) in s.toast() and MANIFEST["ver"] in s.page.inner_text("#pca-agent"), s.toast())
        s.press()
        ck("bấm lần nữa → báo đã công bố rồi, không tải lại file, không lưu lại", s.dialogs == [] and len(s.saved()) == 1 and s.got == [] and "đã được công bố rồi" in s.toast(), s.toast())

        print("3. GitHub API không trả lời")
        s.manifest = dict(MANIFEST, ver="20.12y"); s.sha = None; s.press()
        sv = s.saved()
        ck("không hỏi được commit (hết lượt hỏi GitHub) → vẫn kiểm mã từng file trên nhánh main rồi mới công bố; base giữ …/main/winpc",
           len(s.dialogs) == 1 and len(sv) == 2 and sv[-1]["p_patch"]["agent"]["ver"] == "20.12y" and sv[-1]["p_patch"]["agent"]["base"] == MANIFEST["base"]
           and {c for c, k in s.got} == {"main"} and {k for c, k in s.got} == names, (s.dialogs, sv[-1:] and sv[-1]["p_patch"]["agent"].get("base")))
        s.manifest = dict(MANIFEST, ver="20.12z"); s.bad = {"os/cb_provision.py"}; s.press()
        ck("… và file lệch trên main vẫn bị chặn", s.dialogs == [] and len(s.saved()) == 2 and "os/cb_provision.py" in s.toast(), s.toast())
        s.bad = {"os/wallpaper.jpg"}; s.press()
        ck("23.12a · pubCheck bắt ảnh nền sai mã (os/wallpaper.jpg) → không công bố", s.dialogs == [] and len(s.saved()) == 2 and "os/wallpaper.jpg" in s.toast(), s.toast())
        s.bad = set()
        s.manifest = dict(MANIFEST, ver="20.12w", media={"os/evil.exe": "a" * 64}); s.sha = SHA; s.press()
        sv = s.saved()
        ck("23.12a · media sai dạng (os/evil.exe) bị bỏ qua, không gửi trong p_patch.agent", len(sv) == 3 and "media" not in sv[-1]["p_patch"]["agent"], sv[-1:])
        ck("không lỗi JavaScript", not s.errors, s.errors)
        s.br.close()
    print(f"\n{OK} đạt · {FAIL} hỏng")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
