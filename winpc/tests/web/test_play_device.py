# -*- coding: utf-8 -*-
"""THỬ bằng TRÌNH DUYỆT THẬT: công cụ 🎲 Đổi thiết bị trong play.html (web-3.81).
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

S = {
    "get": 0,
    "posts": [],
    "jobs": {},
    "job_polls": {},
    "get_code": 200,
    "post_code": 200,
    "post_err": "",
    "can": True,
    "why": "",
    "changed": True,
    "fields": ["model", "imei", "number", "android_id", "mac"],
    "cur": {
        "brand": "Samsung",
        "model": "Galaxy S25 Ultra",
        "miit": "SM-S9380",
        "imei": "356938035643809",
        "number": "",
        "android_id": "",
        "mac": "",
    },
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
                return self.js(S["get_code"], {"error": "Không đọc được thông tin thiết bị."})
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
            if b.get("reset"):
                done_msg = "Đã trả máy về thông tin gốc. Máy đã bật lại."
            elif b.get("id") == "xiaomi-15-pro":
                done_msg = "Đã đổi sang Xiaomi 15 Pro (24101PNB7C). Máy đã bật lại — mở lại app để nhận thiết bị mới."
            else:
                done_msg = "Đã đổi sang Google Pixel 9 Pro (GR83Y). Máy đã bật lại — mở lại app để nhận thiết bị mới."
            S["jobs"][jid] = [
                {"state": "running", "msg": "Đang tắt máy để đổi thiết bị…"},
                {"state": "running", "msg": "Đang ghi thông tin thiết bị mới…"},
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
        ctx.add_init_script(f"try {{ localStorage.setItem('br_lang', '{lang}'); }} catch (e) {{}}")
        page = ctx.new_page()
        errs = []
        dialogs = []
        page.on("pageerror", lambda e: errs.append(str(e)[:300]))
        page.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))

        S.update(
            get=0, posts=[], jobs={}, job_polls={},
            get_code=200, post_code=200, post_err="",
            can=True, why="", changed=True,
            fields=["model", "imei", "number", "android_id", "mac"],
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

        # 1. Nút trong ngăn Công cụ + ẩn với máy thật (body.realm) & máy PC (body.pcm)
        page.evaluate("document.getElementById('menu').hidden = false")
        dev_btns = page.eval_on_selector_all('#menu [data-g="dev"] .grid button', "bs => bs.map(b => b.dataset.a)")
        ck("ngăn Công cụ nhóm Máy có nút device ngay sau reboot", "device" in dev_btns and dev_btns.index("device") == dev_btns.index("reboot") + 1, dev_btns)
        ck("máy đám mây ảo: nút device hiển thị", page.eval_on_selector('#menu [data-a="device"]', "b => getComputedStyle(b).display") != "none")
        page.evaluate("document.body.classList.add('realm')")
        ck("máy thật (body.realm): nút device bị ẩn", page.eval_on_selector('#menu [data-a="device"]', "b => getComputedStyle(b).display") == "none")
        page.evaluate("document.body.classList.remove('realm'); document.body.classList.add('pcm')")
        ck("máy PC (body.pcm): nút device bị ẩn", page.eval_on_selector('#menu [data-a="device"]', "b => getComputedStyle(b).display") == "none")
        page.evaluate("document.body.classList.remove('pcm')")

        # 2. Mở ra thấy Đang dùng + danh sách hãng / mẫu + nút Về mặc định (changed=true)
        open_dev()
        cur_txt = page.inner_text("#dv-cur")
        ck("hiện Đang dùng với hãng · tên máy · mã model · IMEI · mặc định của máy cho Android ID / MAC rỗng",
           "Samsung Galaxy S25 Ultra (SM-S9380)" in cur_txt and "356938035643809" in cur_txt and T("mặc định của máy", "device default") in cur_txt, cur_txt)
        brands = page.eval_on_selector_all('[data-dv="brand"] option', "os => os.map(o => o.value)")
        ck("danh sách hãng giữ đúng thứ tự máy chủ trả", brands == ["Samsung", "Xiaomi", "Google"], brands)
        sam_models = page.eval_on_selector_all('[data-dv="model"] option', "os => os.map(o => [o.value, o.textContent])")
        ck("mẫu full=true có dấu ★ cạnh tên + dòng chú thích ★",
           sam_models == [["samsung-galaxy-s25-ultra", "Galaxy S25 Ultra (SM-S9380) ★"], ["samsung-galaxy-s24", "Galaxy S24 (SM-S9210)"]]
           and T("★ = đổi đủ cả tên mã thiết bị", "★ = also changes device codename") in page.inner_text("#tooldlg"), sam_models)
        ck("changed=true → hiện nút Về mặc định", page.is_visible('[data-dv="reset"]'))
        ck("Tuỳ chỉnh nâng cao gập sẵn", not page.evaluate("document.querySelector('[data-dv=\"adv\"]').open"))

        # 3. Bấm Đổi ngẫu nhiên → xác nhận → POST {"random": true} → đóng hộp → theo dõi job (tiến độ → kết quả)
        toasts_seen = []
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
        ck("job chạy → hiện tiến độ → hiện kết quả",
           got_done
           and any(T("Đang tắt máy để đổi thiết bị", "Shutting down the phone to change device info") in x for x in toasts_seen)
           and any(T("Đã đổi sang Google Pixel 9 Pro", "Changed to Google Pixel 9 Pro") in x for x in toasts_seen),
           toasts_seen)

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

        # 7. Ẩn các mục không có trong fields
        S["fields"] = ["model", "imei"]
        open_dev()
        page.click('[data-dv="adv"] summary')
        ck("mục không có trong fields (number / android_id / mac) bị ẩn",
           page.locator('[data-dv-in="imei"]').count() == 1
           and page.locator('[data-dv-in="number"]').count() == 0
           and page.locator('[data-dv-in="android_id"]').count() == 0
           and page.locator('[data-dv-in="mac"]').count() == 0)
        S["fields"] = ["model", "imei", "number", "android_id", "mac"]

        # 8. can=false → chỉ hiện câu why
        S["can"] = False
        S["why"] = "Máy chủ này chưa hỗ trợ đổi thiết bị."
        open_dev()
        ck("can=false → chỉ hiện câu why, không hiện nút đổi",
           "Máy chủ này chưa hỗ trợ đổi thiết bị." in page.inner_text("#tl-body")
           and page.locator('[data-dv="random"]').count() == 0
           and page.locator('[data-dv="reset"]').count() == 0,
           page.inner_text("#tl-body"))
        S["can"] = True

        # 9. Lỗi HTTP 409 & 429 → hiện câu error
        for code, msg in ((409, "Máy đang bận việc khác, thử lại sau."), (429, "Vừa đổi thiết bị xong, đợi 45 giây.")):
            S["post_code"] = code
            S["post_err"] = msg
            open_dev()
            page.evaluate("window.__toasts = []")
            page.click('[data-dv="random"]')
            ck(f"HTTP {code} → hiện câu error",
               wait(lambda m=msg: any(m in x for x in page.evaluate("window.__toasts"))), page.evaluate("window.__toasts"))
        S["post_code"] = 200
        S["post_err"] = ""

        ck("không có lỗi JavaScript", not errs, errs)
        ctx.close()
    br.close()

api.shutdown()
hs.shutdown()
print(f"\nplay.html 🎲 Đổi thiết bị: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
