# -*- coding: utf-8 -*-
"""THỬ bằng TRÌNH DUYỆT THẬT: công cụ 🎲 Đổi thông tin máy + 🔍 Kiểm tra thông tin máy trong play.html (web-3.82).
   cpapi giả (GET/POST /cpapi/<pid>/device + /cpapi/job) chạy ở cổng khác (có CORS như máy chủ thật).
   Chạy:  python winpc/tests/web/test_play_device.py [play.html]"""
import http.server, json, os, sys, tempfile, threading, time
from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
PID = "00000000-0000-4000-8000-000000000009"
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", str(extra)[:600], flush=True)


# ---------------- cpapi giả ----------------
MODELS = [
    {"id": "samsung-galaxy-s25-ultra", "brand": "Samsung", "model": "Galaxy S25 Ultra", "miit": "SM-S9380", "full": True},
    {"id": "samsung-galaxy-s24", "brand": "Samsung", "model": "Galaxy S24", "miit": "SM-S9210", "full": False},
    {"id": "xiaomi-15-pro", "brand": "Xiaomi", "model": "15 Pro", "miit": "24101PNB7C", "full": True},
    {"id": "google-pixel-9-pro", "brand": "Google", "model": "Pixel 9 Pro", "miit": "GR83Y", "full": False},
]

INIT_CUR = {
    "brand": "Samsung",
    "model": "Galaxy S25 Ultra",
    "miit": "SM-S9380",
    "imei": "356938035643809",
    "number": "",
    "android_id": "",
    "mac": "",
}

S = {
    "get": 0,
    "posts": [],
    "jobs": {},
    "job_polls": {},
    "get_code": 200,
    "post_code": 200,
    "post_err": "",
    "job_fail": "",
    "use_new_srv": True,
    "can": True,
    "why": "",
    "changed": True,
    "fields": ["model", "imei", "number", "android_id", "mac"],
    "cur": dict(INIT_CUR),
}


class Api(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def cors(self):
        self.send_header("Access-Control-Allow-Origin", self.headers.get("Origin") or "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def js(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if self.path.startswith("/cpapi/job"):
            jid = self.path.split("id=", 1)[1].split("&", 1)[0]
            steps = S["jobs"].get(jid)
            if not steps:
                return self.js(200, {"state": "error", "msg": "Không có việc này."})
            idx = S["job_polls"].get(jid, 0)
            S["job_polls"][jid] = idx + 1
            cur_step = steps[min(idx, len(steps) - 1)]
            return self.js(200, cur_step)
        if self.path == f"/cpapi/{PID}/device":
            S["get"] += 1
            if S["get_code"] != 200:
                return self.js(S["get_code"], {"error": "Chưa đọc được thông tin máy — thử lại sau ít phút."})
            if not S["can"]:
                return self.js(200, {"ok": True, "can": False, "why": S["why"]})
            return self.js(200, {
                "ok": True,
                "can": True,
                "cur": dict(S["cur"]),
                "models": MODELS,
                "fields": list(S["fields"]),
                "changed": S["changed"],
            })
        self.js(404, {"error": "Không có chức năng này."})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        b = json.loads(self.rfile.read(n) or b"{}")
        if self.path == f"/cpapi/{PID}/device":
            if S["post_code"] != 200:
                return self.js(S["post_code"], {"error": S["post_err"] or f"Lỗi {S['post_code']}"})
            S["posts"].append(b)
            jid = "dj%d" % len(S["posts"])
            if S["job_fail"]:
                S["jobs"][jid] = [
                    {"state": "running", "msg": "Đang tắt máy để đổi thông tin máy…"},
                    {"state": "error", "msg": S["job_fail"]},
                ]
                S["job_polls"][jid] = 0
                return self.js(200, {"job": jid})
            if b.get("reset"):
                done_msg = "Đã trả máy về thông tin gốc. Máy đã bật lại."
            elif b.get("id") == "xiaomi-15-pro":
                done_msg = "Đã đổi sang Xiaomi 15 Pro (24101PNB7C). Máy đã bật lại — mở lại app / game để nhận thông tin mới."
            else:
                S["cur"] = {
                    "brand": "Google",
                    "model": "Pixel 9 Pro",
                    "miit": "GR83Y",
                    "imei": "356938035643809",
                    "number": "",
                    "android_id": "a1b2c3d4e5f60718",
                    "mac": "aa:bb:cc:dd:ee:01",
                }
                if S["use_new_srv"]:
                    done_msg = "Đã đổi sang Google Pixel 9 Pro (GR83Y). Máy đã bật lại — mở lại app / game để nhận thông tin mới."
                else:
                    done_msg = "Đã đổi sang Google Pixel 9 Pro (GR83Y). Máy đã bật lại — mở lại app để nhận thiết bị mới."
            S["jobs"][jid] = [
                {"state": "running", "msg": "Đang tắt máy để đổi thông tin máy…" if S["use_new_srv"] else "Đang tắt máy để đổi thiết bị…"},
                {"state": "running", "msg": "Đang ghi thông tin máy mới…" if S["use_new_srv"] else "Đang ghi thông tin thiết bị mới…"},
                {"state": "done", "msg": done_msg},
            ]
            S["job_polls"][jid] = 0
            return self.js(200, {"job": jid})
        self.js(404, {"error": "Không có chức năng này."})


api = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Api)
threading.Thread(target=api.serve_forever, daemon=True).start()
API = f"http://127.0.0.1:{api.server_address[1]}"
site = tempfile.mkdtemp(prefix="cbdevsite-")
open(os.path.join(site, "play.html"), "w", encoding="utf-8").write(open(PLAY, encoding="utf-8").read())


class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=site, **k)

    def log_message(self, *a):
        pass


hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q)
threading.Thread(target=hs.serve_forever, daemon=True).start()
URL = f"http://localhost:{hs.server_address[1]}/play.html?test=1&id={PID}&api={API}&ws=ws://127.0.0.1:9/v2/stream&name=M%C3%A1y%20%E1%BA%A3o"


def wait(fn, t=10.0):
    end = time.time() + t
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.1)
    return fn()


with sync_playwright() as pw:
    br = pw.chromium.launch()
    for lang in ("vi", "en"):
        print(f"— {'Tiếng Việt' if lang == 'vi' else 'English'}")
        ctx = br.new_context(viewport={"width": 420, "height": 860}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(f"""
          try {{ localStorage.setItem('br_lang', '{lang}'); }} catch (e) {{}}
          window.__copied = [];
          try {{
            Object.defineProperty(navigator, 'clipboard', {{
              configurable: true,
              value: {{
                writeText: s => {{ window.__copied.push(String(s)); return Promise.resolve(); }},
                readText: () => Promise.resolve(window.__copied[window.__copied.length - 1] || '')
              }}
            }});
          }} catch (e) {{}}
        """)
        page = ctx.new_page()
        errs = []
        dialogs = []
        page.on("pageerror", lambda e: errs.append(str(e)[:300]))
        page.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))

        S.update(
            get=0, posts=[], jobs={}, job_polls={},
            get_code=200, post_code=200, post_err="", job_fail="", use_new_srv=True,
            can=True, why="", changed=True,
            fields=["model", "imei", "number", "android_id", "mac"],
            cur=dict(INIT_CUR),
        )
        page.goto(URL)
        page.wait_for_timeout(800)
        T = (lambda vi, en: vi if lang == "vi" else en)

        def open_dev():
            g0 = S["get"]
            page.evaluate("document.getElementById('tooldlg').hidden = true")
            page.evaluate("document.getElementById('menu').hidden = false")
            page.click('#menu [data-a="device"]')
            wait(lambda: S["get"] > g0 and page.is_visible("#tooldlg") and "Đang tải" not in page.inner_text("#tl-body") and "Loading" not in page.inner_text("#tl-body"))

        # 1. Nút trong ngăn Công cụ (#11 đổi tên) + ẩn với máy thật (body.realm) & máy PC (body.pcm)
        page.evaluate("document.getElementById('menu').hidden = false")
        dev_btns = page.eval_on_selector_all('#menu [data-g="dev"] .grid button', "bs => bs.map(b => b.dataset.a)")
        ck("ngăn Công cụ nhóm Máy có nút device ngay sau reboot", "device" in dev_btns and dev_btns.index("device") == dev_btns.index("reboot") + 1, dev_btns)
        menu_txt = page.inner_text('#menu [data-a="device"]').strip()
        menu_kw = page.get_attribute('#menu [data-a="device"]', "data-kw") or ""
        ck("nút menu đổi tên sang Đổi thông tin máy / Change device info + đủ từ khoá tìm",
           menu_txt == T("Đổi thông tin máy", "Change device info")
           and all(w in menu_kw for w in ("thong tin may", "kiem tra", "check")), (menu_txt, menu_kw))
        ck("máy đám mây ảo: nút device hiển thị", page.eval_on_selector('#menu [data-a="device"]', "b => getComputedStyle(b).display") != "none")
        page.evaluate("document.body.classList.add('realm')")
        ck("máy thật (body.realm): nút device bị ẩn", page.eval_on_selector('#menu [data-a="device"]', "b => getComputedStyle(b).display") == "none")
        page.evaluate("document.body.classList.remove('realm'); document.body.classList.add('pcm')")
        ck("máy PC (body.pcm): nút device bị ẩn", page.eval_on_selector('#menu [data-a="device"]', "b => getComputedStyle(b).display") == "none")
        page.evaluate("document.body.classList.remove('pcm')")

        # 2. Mở ra thấy tiêu đề mới + mục 🔍 Kiểm tra thông tin máy đủ 7 dòng đúng thứ tự + nhãn mặc định + chép
        open_dev()
        ck("tiêu đề hộp là Đổi thông tin máy / Change device info + dòng phụ mới",
           page.inner_text("#tl-t").strip() == T("🎲 Đổi thông tin máy", "🎲 Change device info")
           and page.inner_text("#tl-sub").strip() == T("Xem và đổi thông tin máy mà app / game nhìn thấy", "View and change the device info seen by apps / games"),
           (page.inner_text("#tl-t"), page.inner_text("#tl-sub")))
        ck("thẻ #dv-cur có data-dv='info' và tiêu đề 🔍 Kiểm tra thông tin máy",
           page.get_attribute("#dv-cur", "data-dv") == "info"
           and T("🔍 Kiểm tra thông tin máy", "🔍 Check device info") in page.inner_text("#dv-cur"),
           page.inner_text("#dv-cur"))
        row_keys = page.eval_on_selector_all('#dv-cur div[data-dv-row]', "rs => rs.map(r => r.dataset.dvRow)")
        ck("đủ 7 dòng đúng thứ tự: brand / model / miit / imei / number / android_id / mac",
           row_keys == ["brand", "model", "miit", "imei", "number", "android_id", "mac"], row_keys)
        vals = {k: page.inner_text(f'[data-dv-row="{k}"] span[data-dv-val]').strip() for k in row_keys}
        ck("giá trị đúng & nhãn mặc định: SĐT chưa đặt, Android ID / MAC mặc định của máy",
           vals["brand"] == "Samsung" and vals["model"] == "Galaxy S25 Ultra" and vals["miit"] == "SM-S9380"
           and vals["imei"] == "356938035643809"
           and vals["number"] == T("chưa đặt", "not set")
           and vals["android_id"] == T("mặc định của máy", "device default")
           and vals["mac"] == T("mặc định của máy", "device default"), vals)
        ck("nút chép từng dòng hiện khi có giá trị, ẩn khi rỗng",
           page.is_visible('[data-dv-copy="imei"]') and page.is_visible('[data-dv-copy="brand"]')
           and page.locator('[data-dv-copy="number"]').count() == 0
           and page.locator('[data-dv-copy="android_id"]').count() == 0
           and page.locator('[data-dv-copy="mac"]').count() == 0)
        ck("hiện gợi ý khi Android ID hoặc MAC đang mặc định",
           T("Android ID / MAC đang là số gốc của máy — bấm 🎲 Đổi ngẫu nhiên để máy có số riêng.",
             "Android ID / MAC are the phone's defaults — tap 🎲 Randomize to get unique ones.") in page.inner_text("#dv-cur"))

        # 2b. Chép từng dòng & Sao chép tất cả
        page.evaluate("window.__copied = []")
        page.click('[data-dv-copy="imei"]')
        ck("bấm nút chép dòng IMEI chép đúng số IMEI",
           wait(lambda: page.evaluate("window.__copied.length") >= 1) and page.evaluate("window.__copied[0]") == "356938035643809",
           page.evaluate("window.__copied"))
        page.evaluate("window.__copied = []")
        page.click('[data-dv="copyall"]')
        exp_all = "\n".join([
            f"{T('Hãng', 'Brand')}: Samsung",
            f"{T('Tên máy', 'Model name')}: Galaxy S25 Ultra",
            f"{T('Mã model', 'Model code')}: SM-S9380",
            "IMEI: 356938035643809",
            f"{T('Số điện thoại', 'Phone number')}: {T('chưa đặt', 'not set')}",
            f"Android ID: {T('mặc định của máy', 'device default')}",
            f"{T('MAC Wi-Fi', 'Wi-Fi MAC')}: {T('mặc định của máy', 'device default')}",
        ])
        ck("bấm 📋 Sao chép tất cả chép đủ 7 dòng dạng Nhãn: giá trị",
           wait(lambda: page.evaluate("window.__copied.length") >= 1) and page.evaluate("window.__copied[0]") == exp_all,
           page.evaluate("window.__copied"))

        # 2c. Kiểm tra lại gọi lại GET và vẽ lại giá trị mới
        g_before = S["get"]
        S["cur"]["number"] = "+84901234567"
        page.click('[data-dv="recheck"]')
        ck("bấm 🔄 Kiểm tra lại gọi lại GET và cập nhật hiển thị",
           wait(lambda: S["get"] > g_before and page.inner_text('[data-dv-row="number"] span[data-dv-val]').strip() == "+84901234567"),
           (S["get"], page.inner_text('[data-dv-row="number"] span[data-dv-val]')))
        S["cur"]["number"] = ""
        page.click('[data-dv="recheck"]')
        wait(lambda: page.inner_text('[data-dv-row="number"] span[data-dv-val]').strip() == T("chưa đặt", "not set"))

        brands = page.eval_on_selector_all('[data-dv="brand"] option', "os => os.map(o => o.value)")
        ck("danh sách hãng giữ đúng thứ tự máy chủ trả", brands == ["Samsung", "Xiaomi", "Google"], brands)
        sam_models = page.eval_on_selector_all('[data-dv="model"] option', "os => os.map(o => [o.value, o.textContent])")
        ck("mẫu full=true có dấu ★ cạnh tên + dòng chú thích ★ tên mã máy",
           sam_models == [["samsung-galaxy-s25-ultra", "Galaxy S25 Ultra (SM-S9380) ★"], ["samsung-galaxy-s24", "Galaxy S24 (SM-S9210)"]]
           and T("★ = đổi đủ cả tên mã máy", "★ = also changes device codename") in page.inner_text("#tooldlg"), sam_models)
        ck("changed=true → hiện nút Về mặc định", page.is_visible('[data-dv="reset"]'))
        ck("Tuỳ chỉnh nâng cao gập sẵn", not page.evaluate("document.querySelector('[data-dv=\"adv\"]').open"))

        # 3. Bấm Đổi ngẫu nhiên → xác nhận → POST {"random": true} → đóng hộp → job xong → TỰ MỞ LẠI có #dv-done + dv-new + [data-dv-old]
        page.evaluate("""() => {
          window.__toasts = [];
          const el = document.getElementById('toast-t');
          new MutationObserver(() => { const t = el.textContent.trim(); if (t) window.__toasts.push(t); }).observe(el, { childList: true, characterData: true, subtree: true });
        }""")
        dialogs.clear()
        page.click('[data-dv="random"]')
        ck("hỏi xác nhận trước khi gửi với đúng nội dung",
           wait(lambda: len(dialogs) >= 1) and T("Máy sẽ tắt rồi bật lại 1–3 phút, app đang mở bị đóng", "The phone will shut down and restart in 1–3 minutes") in dialogs[-1], dialogs)
        ck("bấm Đổi ngẫu nhiên → POST đúng {\"random\": true}", wait(lambda: len(S["posts"]) == 1) and S["posts"][0] == {"random": True}, S["posts"])
        ck("gửi xong đóng hộp", wait(lambda: page.is_hidden("#tooldlg")))
        got_done = wait(lambda: any(("Pixel 9 Pro" in x and ("xong" in x or "done" in x)) for x in page.evaluate("window.__toasts")), 12.0)
        toasts_seen = page.evaluate("window.__toasts")
        ck("job chạy → hiện tiến độ → hiện kết quả (câu mới)",
           got_done
           and any(T("Đang tắt máy để đổi thông tin máy", "Shutting down the phone to change device info") in x for x in toasts_seen)
           and any(T("Đã đổi sang Google Pixel 9 Pro", "Changed to Google Pixel 9 Pro") in x for x in toasts_seen),
           toasts_seen)
        ck("việc xong → hộp tự mở lại có băng #dv-done",
           wait(lambda: page.is_visible("#tooldlg") and page.is_visible("#dv-done"), 6.0)
           and T("✅ Đã đổi xong — kiểm tra thông tin máy bên dưới.", "✅ Done — check the device info below.") in page.inner_text("#dv-done"),
           page.is_visible("#tooldlg"))
        new_rows = page.eval_on_selector_all('#dv-cur div[data-dv-row].dv-new', "rs => rs.map(r => r.dataset.dvRow)")
        ck("các dòng đổi có class dv-new, nhãn MỚI/NEW, và [data-dv-old] đúng giá trị cũ; dòng không đổi không có dv-new",
           new_rows == ["brand", "model", "miit", "android_id", "mac"]
           and page.inner_text('[data-dv-row="brand"] [data-dv-old]').strip() == T("trước: Samsung", "was: Samsung")
           and page.inner_text('[data-dv-row="android_id"] [data-dv-old]').strip() == T("trước: mặc định của máy", "was: device default")
           and T("MỚI", "NEW") in page.inner_text('[data-dv-row="brand"]')
           and page.locator('[data-dv-row="imei"].dv-new').count() == 0
           and page.locator('[data-dv-row="number"].dv-new').count() == 0,
           (new_rows, page.inner_text('#dv-cur')))
        ck("Android ID & MAC đã có số riêng → ẩn dòng gợi ý mặc định",
           page.locator('[data-dv="hint"]').count() == 0)
        ck("rbMark đã được xoá sau khi việc xong",
           wait(lambda: page.evaluate(f"localStorage.getItem('cp_rb_{PID}')") is None, 3.0))
        # Bấm Kiểm tra lại trong chế độ đã đổi xong → giữ trạng thái so sánh (#dv-done & dv-new)
        g_cmp = S["get"]
        page.click('[data-dv="recheck"]')
        ck("Kiểm tra lại giữ nguyên băng #dv-done và trạng thái so sánh dv-new",
           wait(lambda: S["get"] > g_cmp and page.is_visible("#dv-done") and page.locator('[data-dv-row="brand"].dv-new').count() == 1))

        # 3b. Việc lỗi (state === "error") → chỉ toast, KHÔNG tự mở lại hộp + vẫn xoá rbMark
        S["cur"] = dict(INIT_CUR)
        S["job_fail"] = "Chưa đổi được thông tin máy: không ghi được. Máy đã được bật lại như cũ."
        open_dev()
        page.evaluate("window.__toasts = []")
        page.click('[data-dv="random"]')
        ck("việc lỗi → hiện toast lỗi, KHÔNG tự mở lại hộp, vẫn xoá rbMark",
           wait(lambda: any(("lỗi" in x or "failed" in x) for x in page.evaluate("window.__toasts")), 10.0)
           and page.wait_for_timeout(400) is None
           and page.is_hidden("#tooldlg")
           and page.evaluate(f"localStorage.getItem('cp_rb_{PID}')") is None,
           (page.evaluate("window.__toasts"), page.is_visible("#tooldlg")))
        S["job_fail"] = ""

        # 4. Chọn mẫu máy → POST {"id": "xiaomi-15-pro"}
        open_dev()
        page.select_option('[data-dv="brand"]', "Xiaomi")
        xi_models = page.eval_on_selector_all('[data-dv="model"] option', "os => os.map(o => [o.value, o.textContent])")
        ck("chọn hãng Xiaomi → cập nhật ô chọn mẫu sang Xiaomi", xi_models == [["xiaomi-15-pro", "15 Pro (24101PNB7C) ★"]], xi_models)
        n0 = len(S["posts"])
        page.click('[data-dv="pick"]')
        ck("bấm Đổi sang mẫu này → POST đúng {\"id\": \"xiaomi-15-pro\"}",
           wait(lambda: len(S["posts"]) == n0 + 1) and S["posts"][-1] == {"id": "xiaomi-15-pro"}, S["posts"])

        # 5. Tuỳ chỉnh nâng cao: IMEI sai Luhn bị chặn ở client; nút 🎲 gửi "new"
        open_dev()
        page.click('[data-dv="adv"] summary')
        ck("mở Tuỳ chỉnh nâng cao → thấy các ô nhập", page.is_visible('[data-dv-in="imei"]'))
        n0 = len(S["posts"])
        page.fill('[data-dv-in="imei"]', "356938035643800")  # sai chữ số Luhn cuối
        page.click('[data-dv="apply"]')
        page.wait_for_timeout(250)
        ck("IMEI sai Luhn bị chặn ở client (không gửi POST)",
           len(S["posts"]) == n0 and "Luhn" in page.inner_text("#toast-t"), (S["posts"], page.inner_text("#toast-t")))
        page.click('[data-dv-new="imei"]')
        page.click('[data-dv-new="android_id"]')
        page.click('[data-dv="apply"]')
        ck("nút 🎲 gửi \"new\" và chỉ gửi các khoá khách đã đổi",
           wait(lambda: len(S["posts"]) == n0 + 1) and S["posts"][-1] == {"imei": "new", "android_id": "new"}, S["posts"])

        # 6. Về mặc định: chỉ hiện khi changed=true; bấm → POST {"reset": true}
        S["changed"] = False
        open_dev()
        ck("changed=false → ẩn nút Về mặc định", page.locator('[data-dv="reset"]').count() == 0)
        S["changed"] = True
        open_dev()
        n0 = len(S["posts"])
        page.click('[data-dv="reset"]')
        ck("bấm Về mặc định → POST {\"reset\": true}",
           wait(lambda: len(S["posts"]) == n0 + 1) and S["posts"][-1] == {"reset": True}, S["posts"])

        # 7. Ẩn các mục không có trong fields (phần nâng cao), vẫn hiện đủ 7 dòng ở phần kiểm tra
        S["fields"] = ["model", "imei"]
        open_dev()
        page.click('[data-dv="adv"] summary')
        ck("mục không có trong fields (number / android_id / mac) bị ẩn ở Tuỳ chỉnh nâng cao",
           page.locator('[data-dv-in="imei"]').count() == 1
           and page.locator('[data-dv-in="number"]').count() == 0
           and page.locator('[data-dv-in="android_id"]').count() == 0
           and page.locator('[data-dv-in="mac"]').count() == 0
           and page.locator('#dv-cur div[data-dv-row]').count() == 7)
        S["fields"] = ["model", "imei", "number", "android_id", "mac"]

        # 8. can=false → chỉ hiện câu why (dịch đúng tiếng Anh cho cả câu mới và câu cũ)
        S["can"] = False
        S["why"] = "Máy chủ này chạy giả lập khác — chưa đổi được thông tin máy."
        open_dev()
        ck("can=false → chỉ hiện câu why (dịch đúng ở EN), không hiện nút đổi",
           T("Máy chủ này chạy giả lập khác — chưa đổi được thông tin máy.",
             "This server runs a different emulator — device info can't be changed here.") in page.inner_text("#tl-body")
           and page.locator('[data-dv="random"]').count() == 0
           and page.locator('[data-dv="reset"]').count() == 0,
           page.inner_text("#tl-body"))
        S["can"] = True

        # 9. Lỗi HTTP 409 & 429 → hiện câu error (429 dịch đúng tiếng Anh)
        for code, msg, en_exp in (
            (409, "Máy đang bận việc khác, thử lại sau.", "Máy đang bận việc khác, thử lại sau."),
            (429, "Máy vừa đổi thông tin xong — đợi 45 giây nữa rồi thử lại.", "Device info was just changed — wait 45 more seconds, then try again."),
        ):
            S["post_code"] = code
            S["post_err"] = msg
            open_dev()
            page.evaluate("window.__toasts = []")
            page.click('[data-dv="random"]')
            exp = msg if lang == "vi" else en_exp
            ck(f"HTTP {code} → hiện câu error đúng ngôn ngữ",
               wait(lambda m=exp: any(m in x for x in page.evaluate("window.__toasts"))), page.evaluate("window.__toasts"))
        S["post_code"] = 200
        S["post_err"] = ""

        # 10. Kiểm tra dịch tiếng Anh cho CẢ câu cũ lẫn câu mới của máy chủ (S1–S15) + I18X
        if lang == "en":
            cases = [
                # (input_vi, job_flag, expected_en)
                ("Đang tắt máy để đổi thiết bị…", True, "Shutting down the phone to change device info…"),
                ("Đang tắt máy để đổi thông tin máy…", True, "Shutting down the phone to change device info…"),
                ("Đang ghi thông tin thiết bị mới…", True, "Writing new device info…"),
                ("Đang ghi thông tin máy mới…", True, "Writing new device info…"),
                ("Chỉ chủ máy mới xem / đổi được thông tin thiết bị của máy này.", False, "Only the phone's owner can view or change this phone's device info."),
                ("Chỉ chủ máy mới xem / đổi được thông tin của máy này.", False, "Only the phone's owner can view or change this phone's device info."),
                ("Máy chủ chưa cập nhật bản có Đổi thiết bị — báo hỗ trợ để cập nhật.", False, "This server hasn't been updated with Change device info yet — please contact support."),
                ("Máy chủ chưa cập nhật bản có Đổi thông tin máy — báo hỗ trợ để cập nhật.", False, "This server hasn't been updated with Change device info yet — please contact support."),
                ("Chưa đọc được thông tin thiết bị của máy — thử lại sau ít phút.", False, "Couldn't read the device info — try again in a few minutes."),
                ("Chưa đọc được thông tin máy — thử lại sau ít phút.", False, "Couldn't read the device info — try again in a few minutes."),
                ("Máy vừa đổi thiết bị xong — đợi 30 giây nữa rồi thử lại.", False, "Device info was just changed — wait 30 more seconds, then try again."),
                ("Máy vừa đổi thông tin xong — đợi 30 giây nữa rồi thử lại.", False, "Device info was just changed — wait 30 more seconds, then try again."),
                ("Máy chưa đổi được thiết bị lúc này.", False, "Couldn't change device info right now."),
                ("Máy chưa đổi được thông tin lúc này.", False, "Couldn't change device info right now."),
                ("Chưa đổi được thiết bị: máy chủ không trả lời — đợi 1–2 phút rồi mở lại công cụ để xem máy đã đổi chưa.", False, "Couldn't change device info: the server didn't respond — wait 1–2 minutes, then reopen this tool to see if it applied."),
                ("Chưa đổi được thông tin máy: máy chủ không trả lời — đợi 1–2 phút rồi mở lại công cụ để xem máy đã đổi chưa.", False, "Couldn't change device info: the server didn't respond — wait 1–2 minutes, then reopen this tool to see if it applied."),
                ("Chưa đổi được thiết bị: lỗi lạ. Máy đã được bật lại như cũ.", False, "Couldn't change device info: lỗi lạ. The phone was started back up as before."),
                ("Chưa đổi được thông tin máy: lỗi lạ. Máy đã được bật lại như cũ.", False, "Couldn't change device info: lỗi lạ. The phone was started back up as before."),
                ("Đã đổi sang IMEI / Android ID mới. Máy đã bật lại — mở lại app / game để nhận thông tin mới.", True, "New device IDs applied. The phone is back on — reopen your apps / games to pick up the new info."),
                ("Đã đổi sang IMEI / MAC mới. Máy đã bật lại — mở lại app để nhận thiết bị mới.", True, "New device IDs applied. The phone is back on — reopen apps to see the new device."),
                ("Đã đổi sang thông tin máy mới. Máy đã bật lại — mở lại app / game để nhận thông tin mới.", True, "Device info changed. The phone is back on — reopen your apps / games to pick up the new info."),
                ("Đã đổi sang thông tin máy mới. Máy đang bật lại, đợi thêm 1–2 phút rồi mở lại app.", True, "Device info changed. The phone is starting back up — wait 1–2 more minutes, then reopen apps."),
                ("Đã đổi sang thiết bị mới. Máy đã bật lại — mở lại app để nhận thiết bị mới.", True, "Changed to a new device. The phone is back on — reopen apps to see the new device."),
                ("Đã đổi sang Xiaomi 15 Pro. Máy đã bật lại — mở lại app / game để nhận thông tin mới.", True, "Changed to Xiaomi 15 Pro. The phone is back on — reopen your apps / games to pick up the new info."),
                ("Đã đổi sang Xiaomi 15 Pro. Máy đã bật lại — mở lại app để nhận thiết bị mới.", True, "Changed to Xiaomi 15 Pro. The phone is back on — reopen apps to see the new device."),
                ("Máy chủ này chạy giả lập khác — chưa đổi được thông tin thiết bị.", False, "This server runs a different emulator — device info can't be changed here."),
                ("Máy chủ này chạy giả lập khác — chưa đổi được thông tin máy.", False, "This server runs a different emulator — device info can't be changed here."),
                ("Giả lập trên máy chủ này là bản cũ, chưa có mục đổi thiết bị — báo hỗ trợ để cập nhật.", False, "The emulator on this server is an older version without Change device info — please contact support."),
                ("Giả lập trên máy chủ này là bản cũ, chưa có mục đổi thông tin máy — báo hỗ trợ để cập nhật.", False, "The emulator on this server is an older version without Change device info — please contact support."),
                ("Máy đang tạm dừng — bật máy lên rồi mới đổi thiết bị.", False, "The phone is paused — start it first before changing device info."),
                ("Máy đang tạm dừng — bật máy lên rồi mới đổi thông tin máy.", False, "The phone is paused — start it first before changing device info."),
            ]
            bad_tr = []
            for vi_s, jf, exp_en in cases:
                got = page.evaluate("([s, j]) => srvEn(s, j, null)", [vi_s, jf])
                if got != exp_en:
                    bad_tr.append((vi_s, got, exp_en))
            ck("SRV_R dịch đúng CẢ câu cũ lẫn câu mới của máy chủ S1–S15 (riêng trước chung)", not bad_tr, bad_tr)
            i18x_ok = page.evaluate("() => I18X['Đổi thiết bị'] === 'Change device' && I18X['Đổi thông tin máy'] === 'Change device info'")
            ck("I18X giữ khoá cũ 'Đổi thiết bị' và có khoá mới 'Đổi thông tin máy'", i18x_ok)

        ck("không có lỗi JavaScript", not errs, errs)
        ctx.close()
    br.close()

api.shutdown()
hs.shutdown()
print(f"\nplay.html 🎲 Đổi thông tin máy: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
