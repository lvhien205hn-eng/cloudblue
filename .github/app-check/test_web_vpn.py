# -*- coding: utf-8 -*-
"""02/01r5 · #173 — Kiểm giao diện công cụ « Thay đổi IP máy » trong blueroblox-site/play.html.
   Dùng Playwright + máy chủ tĩnh cục bộ + cpapi giả (không cần mạng thật).
   Chạy:  python .github/app-check/test_web_vpn.py [thư mục gốc repo] [thư mục lưu ảnh chụp]"""
import http.server
import json
import mimetypes
import os
import re
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlparse, parse_qs

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SHOT_DIR = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("VPN_SHOT_DIR", "")
SITE_DIR = os.path.join(ROOT, "blueroblox-site")
PLAY_PATH = os.path.join(SITE_DIR, "play.html")

PASS = 0
FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:400])


# ---- Kiểm cú pháp toàn bộ thẻ <script> trong play.html bằng node --check ----
print("1. Kiểm tĩnh tệp & cú pháp JS")
ck("Tồn tại blueroblox-site/co-nuoc.webp ≤ 90 KB",
   os.path.isfile(os.path.join(SITE_DIR, "co-nuoc.webp"))
   and os.path.getsize(os.path.join(SITE_DIR, "co-nuoc.webp")) <= 90 * 1024,
   os.path.isfile(os.path.join(SITE_DIR, "co-nuoc.webp")) and os.path.getsize(os.path.join(SITE_DIR, "co-nuoc.webp")))
ck("Tồn tại blueroblox-site/GIAY-PHEP-CO.txt có giấy phép MIT",
   os.path.isfile(os.path.join(SITE_DIR, "GIAY-PHEP-CO.txt"))
   and "MIT" in open(os.path.join(SITE_DIR, "GIAY-PHEP-CO.txt"), encoding="utf-8").read())

play_src = open(PLAY_PATH, encoding="utf-8").read()
scripts = [c for c in re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", play_src, re.S) if c.strip()]
node = shutil.which("node")
if node:
    bad_js = []
    for i, code in enumerate(scripts):
        fd, tmp = tempfile.mkstemp(suffix=".js", prefix="cb_vpn_")
        try:
            os.write(fd, code.encode("utf-8"))
            os.close(fd)
            r = subprocess.run([node, "--check", tmp], capture_output=True, text=True)
            if r.returncode != 0:
                bad_js.append((i, r.stderr.strip()))
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
    ck(f"node --check hợp lệ cho cả {len(scripts)} khối <script>", not bad_js, bad_js)


# ---- Máy chủ tĩnh + cpapi giả ----
COUNTRIES = [
    {"cc": "JP", "loai": "nhanh", "vpn": 23, "tor": 0, "ms": 85, "mbps": 42},
    {"cc": "KR", "loai": "nhanh", "vpn": 15, "tor": 0, "ms": 92, "mbps": 35},
    {"cc": "TH", "loai": "nhanh", "vpn": 6, "tor": 0, "ms": 64, "mbps": 28},
    {"cc": "US", "loai": "cham", "vpn": 0, "tor": 300, "ms": 0, "mbps": 0},
    {"cc": "DE", "loai": "cham", "vpn": 0, "tor": 180, "ms": 0, "mbps": 0},
    {"cc": "GB", "loai": "cham", "vpn": 0, "tor": 110, "ms": 0, "mbps": 0},
    {"cc": "FR", "loai": "cham", "vpn": 0, "tor": 95, "ms": 0, "mbps": 0},
    {"cc": "NL", "loai": "cham", "vpn": 0, "tor": 140, "ms": 0, "mbps": 0},
    {"cc": "SG", "loai": "cham", "vpn": 0, "tor": 45, "ms": 0, "mbps": 0},
    {"cc": "CA", "loai": "cham", "vpn": 0, "tor": 80, "ms": 0, "mbps": 0},
    {"cc": "AU", "loai": "cham", "vpn": 0, "tor": 52, "ms": 0, "mbps": 0},
    {"cc": "CH", "loai": "cham", "vpn": 0, "tor": 61, "ms": 0, "mbps": 0},
    {"cc": "SE", "loai": "cham", "vpn": 0, "tor": 54, "ms": 0, "mbps": 0},
    {"cc": "ZZ", "loai": "cham", "vpn": 0, "tor": 12, "ms": 0, "mbps": 0},  # mã không có cờ -> kiểm ô tròn dự phòng
]


class MockState:
    def __init__(self):
        self.reset()

    def reset(self):
        self.on = False
        self.cc = ""
        self.ip = ""
        self.loai = ""
        self.ms = 0
        self.trang = "tat"
        self.loi = ""
        self.ma = ""
        self.xoay = "giu"
        self.phut = 15
        self.ngat = False
        self.ke = 0
        self.bat = True
        self.dang_bat = False
        self.mode_409_old = False
        self.mode_403 = False
        self.fail_status = 0
        self.mode_ok_false = False
        self.next_het_may = False
        self.posts = []
        self.gets = []
        self.jobs = {}
        self.job_seq = 0
        self.ip_seq = 10
        self.flag_hits = 0

    def status_json(self, include_nuoc=True):
        d = {
            "ok": True,
            "on": self.on,
            "cc": self.cc,
            "ip": self.ip,
            "loai": self.loai,
            "ms": self.ms,
            "tu": int(time.time()) if self.on else 0,
            "trang": self.trang,
            "loi": self.loi,
            "ma": self.ma,
            "xoay": self.xoay,
            "phut": self.phut,
            "ngat": self.ngat,
            "ke": self.ke,
            "bat": self.bat,
            "dang_bat": self.dang_bat,
        }
        if include_nuoc:
            d["nuoc"] = COUNTRIES
        return d


STATE = MockState()


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, code, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, Accept-Language")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, Accept-Language")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        if u.path.startswith("/cpapi/"):
            sub = u.path[len("/cpapi/"):]
            if sub == "job":
                jid = (qs.get("id") or [""])[0]
                jb = STATE.jobs.get(jid, {"state": "done", "msg": "Xong."})
                return self._send_json(200, jb)
            if sub.endswith("/vpn"):
                STATE.gets.append(u.path + (("?" + u.query) if u.query else ""))
                if STATE.mode_403:
                    return self._send_json(403, {"error": "Chỉ chủ máy mới xem / đổi được IP của máy này."})
                if STATE.mode_409_old:
                    return self._send_json(409, {"error": "Máy chủ chưa cập nhật.", "old": True})
                if STATE.fail_status:
                    return self._send_json(STATE.fail_status, {"error": "Máy chủ đang khởi động lại."})
                if STATE.mode_ok_false:
                    return self._send_json(200, {"ok": False, "ma": "mang", "loi": "Lỗi tạm"})
                inc = (qs.get("nuoc") or ["1"])[0] != "0"
                return self._send_json(200, STATE.status_json(include_nuoc=inc))
            if sub.endswith("/proxy"):
                return self._send_json(200, {"set": False, "online": True, "vpn": STATE.on})
            return self._send_json(200, {"ok": True})

        # Tệp tĩnh trong blueroblox-site
        rel = u.path.lstrip("/") or "play.html"
        if rel == "co-nuoc.webp":
            STATE.flag_hits += 1
        fpath = os.path.normpath(os.path.join(SITE_DIR, rel))
        if not fpath.startswith(os.path.normpath(SITE_DIR)) or not os.path.isfile(fpath):
            self.send_response(404)
            self.end_headers()
            return
        ctype = mimetypes.guess_type(fpath)[0] or "application/octet-stream"
        if fpath.endswith(".webp"):
            ctype = "image/webp"
        elif fpath.endswith(".html"):
            ctype = "text/html; charset=utf-8"
        elif fpath.endswith(".js"):
            ctype = "application/javascript; charset=utf-8"
        data = open(fpath, "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n > 0 else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            body = {}
        if u.path.startswith("/cpapi/") and u.path.endswith("/vpn"):
            STATE.posts.append(body)
            if STATE.mode_409_old:
                return self._send_json(409, {"error": "Máy chủ chưa cập nhật.", "old": True})
            act = body.get("do")
            if act == "cai":
                if body.get("xoay") in ("giu", "phien", "phut"):
                    STATE.xoay = body["xoay"]
                if isinstance(body.get("phut"), int):
                    STATE.phut = body["phut"]
                if isinstance(body.get("ngat"), bool):
                    STATE.ngat = body["ngat"]
                STATE.ke = int(time.time()) + STATE.phut * 60 if (STATE.on and STATE.xoay == "phut") else 0
                return self._send_json(200, STATE.status_json(include_nuoc=False))
            STATE.job_seq += 1
            jid = f"j{STATE.job_seq}"
            if act == "dat":
                if STATE.next_het_may:
                    STATE.next_het_may = False
                    STATE.jobs[jid] = {"state": "error", "ma": "het_may", "msg": "Nước này hiện tạm hết máy trống."}
                else:
                    cc = str(body.get("cc") or "JP").upper()
                    cinfo = next((x for x in COUNTRIES if x["cc"] == cc), {"loai": "cham", "ms": 0})
                    STATE.on = True
                    STATE.cc = cc
                    STATE.ip_seq += 1
                    STATE.ip = f"203.0.113.{STATE.ip_seq}"
                    STATE.loai = "vpn" if cinfo["loai"] == "nhanh" else "tor"
                    STATE.ms = cinfo["ms"] or 140
                    STATE.trang = "dang"
                    STATE.loi = ""
                    STATE.xoay = body.get("xoay", STATE.xoay)
                    STATE.phut = int(body.get("phut", STATE.phut) or 15)
                    STATE.ngat = bool(body.get("ngat", STATE.ngat))
                    STATE.ke = int(time.time()) + STATE.phut * 60 if STATE.xoay == "phut" else 0
                    STATE.jobs[jid] = {"state": "done", "msg": f"Đã đổi IP sang {cc} ({STATE.ip})."}
                return self._send_json(200, {"job": jid})
            if act == "doi":
                STATE.ip_seq += 1
                STATE.ip = f"198.51.100.{STATE.ip_seq}"
                STATE.jobs[jid] = {"state": "done", "msg": f"Đã đổi sang IP mới {STATE.ip}."}
                return self._send_json(200, {"job": jid})
            if act == "tat":
                STATE.on = False
                STATE.cc = ""
                STATE.ip = ""
                STATE.trang = "tat"
                STATE.ke = 0
                STATE.jobs[jid] = {"state": "done", "msg": "Đã tắt, máy dùng IP thường."}
                return self._send_json(200, {"job": jid})
            return self._send_json(400, {"error": "Yêu cầu không hợp lệ."})
        return self._send_json(200, {"ok": True})


class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
PORT = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{PORT}"
UID = "00000000-0000-4000-8000-000000000001"

print(f"2. Chạy Playwright kiểm thực tế trên {BASE}")
from playwright.sync_api import sync_playwright

# Khởi tạo mock WebSocket trong trang để theo dõi kênh hình không bị đóng/mở lại
INIT_JS = """
window.__wsCount = 0;
window.__wsCloses = 0;
window.__pcVpn = {
  on: false, cc: "", ip: "", loai: "", ms: 0, mbps: 0, trang: "tat", loi: "", xoay: "giu", phut: 15, ngat: false, ke: 0,
  mode: "", calls: [], ipSeq: 20,
  nuoc: [
    { cc: "JP", loai: "nhanh", vpn: 23, tor: 0, ms: 85, mbps: 42 },
    { cc: "KR", loai: "nhanh", vpn: 15, tor: 0, ms: 92, mbps: 35 },
    { cc: "DE", loai: "cham", vpn: 0, tor: 180, ms: 0, mbps: 0 }
  ]
};
(() => {
  const OrigWS = window.WebSocket;
  window.WebSocket = function(url, proto) {
    if (String(url).includes('/v2/stream')) {
      window.__wsCount++;
      const fake = {
        url, readyState: 1, binaryType: 'arraybuffer', _tm: 0,
        send(data) {
          try {
            const b = data instanceof Uint8Array ? data : (data instanceof ArrayBuffer ? new Uint8Array(data) : null);
            if (!b || b[0] !== 0x1C) return;
            const req = JSON.parse(new TextDecoder().decode(b.slice(1)));
            if (req && req.do === "vpn") {
              const st = window.__pcVpn;
              st.calls.push(req);
              let res;
              if (st.mode === "unknown") {
                res = { ok: false, err: "UNKNOWN", _req: req._req };
              } else if (req.v === "get") {
                res = { ok: true, on: st.on, cc: st.cc, ip: st.ip, loai: st.loai, ms: st.ms, mbps: st.mbps, trang: st.trang, loi: st.loi, xoay: st.xoay, phut: st.phut, ngat: st.ngat, ke: st.ke, bat: true, _req: req._req };
                if (req.nuoc !== 0) res.nuoc = st.nuoc;
              } else if (req.v === "dat") {
                st.on = true; st.cc = String(req.cc || "JP").toUpperCase(); st.ipSeq++;
                st.ip = "203.0.113." + st.ipSeq; st.loai = st.cc === "JP" || st.cc === "KR" ? "vpn" : "tor";
                st.ms = 85; st.mbps = 42; st.trang = "dang"; st.xoay = req.xoay || "giu"; st.phut = req.phut || 15; st.ngat = !!req.ngat;
                res = { ok: true, on: true, cc: st.cc, ip: st.ip, loai: st.loai, ms: st.ms, mbps: st.mbps, trang: "dang", loi: "", xoay: st.xoay, phut: st.phut, ngat: st.ngat, ke: 0, bat: true, _req: req._req };
              } else if (req.v === "doi") {
                st.ipSeq++; st.ip = "198.51.100." + st.ipSeq;
                res = { ok: true, on: true, cc: st.cc, ip: st.ip, loai: st.loai, ms: st.ms, mbps: st.mbps, trang: "dang", loi: "", xoay: st.xoay, phut: st.phut, ngat: st.ngat, ke: 0, bat: true, _req: req._req };
              } else if (req.v === "cai") {
                st.xoay = req.xoay || st.xoay; st.phut = req.phut || st.phut; st.ngat = !!req.ngat;
                res = { ok: true, on: st.on, cc: st.cc, ip: st.ip, loai: st.loai, ms: st.ms, mbps: st.mbps, trang: st.trang, loi: "", xoay: st.xoay, phut: st.phut, ngat: st.ngat, ke: 0, bat: true, _req: req._req };
              } else if (req.v === "tat") {
                st.on = false; st.cc = ""; st.ip = ""; st.trang = "tat";
                res = { ok: true, on: false, cc: "", ip: "", loai: "", ms: 0, mbps: 0, trang: "tat", loi: "", xoay: st.xoay, phut: st.phut, ngat: st.ngat, ke: 0, bat: true, _req: req._req };
              }
              if (res) {
                const enc = new TextEncoder().encode(JSON.stringify(res));
                const out = new Uint8Array(1 + enc.length);
                out[0] = 0x88; out.set(enc, 1);
                setTimeout(() => { if (fake.readyState === 1 && fake.onmessage) fake.onmessage({ data: out.buffer }); }, 15);
              }
            }
          } catch {}
        },
        close() { clearInterval(this._tm); window.__wsCloses++; this.readyState = 3; if (this.onclose) this.onclose({}); },
        addEventListener() {}, removeEventListener() {}
      };
      window.__lastWs = fake;
      setTimeout(() => {
        if (fake.onopen) fake.onopen({});
        fake._tm = setInterval(() => {
          if (fake.readyState === 1 && fake.onmessage) {
            fake.onmessage({ data: new Uint8Array([0x85, 0, 0, 0, 0, 0, 0, 0, 0]).buffer });
          }
        }, 1500);
      }, 10);
      return fake;
    }
    return new OrigWS(url, proto);
  };
  window.WebSocket.OPEN = 1;
  window.WebSocket.CLOSED = 3;
})();
"""


def shot(page, name):
    if not SHOT_DIR:
        return
    os.makedirs(SHOT_DIR, exist_ok=True)
    page.screenshot(path=os.path.join(SHOT_DIR, name))


with sync_playwright() as p:
    browser = p.chromium.launch()

    def new_ctx(w=390, h=844, lang="vi"):
        ctx = browser.new_context(viewport={"width": w, "height": h}, locale="vi-VN" if lang == "vi" else "en-US")
        ctx.add_init_script(f"localStorage.setItem('br_lang', '{lang}'); localStorage.setItem('br_theme', 'dark');")
        ctx.add_init_script(INIT_JS)
        return ctx

    # --- A) Luồng chính trên điện thoại 390x844 ---
    STATE.reset()
    ctx = new_ctx(390, 844, "vi")
    page = ctx.new_page()
    page.goto(f"{BASE}/play.html?test=1&id={UID}&api={BASE}&ws=ws://127.0.0.1:1/v2/stream", wait_until="domcontentloaded")
    page.wait_for_timeout(400)

    ck("Không tải co-nuoc.webp trước khi mở hộp VPN", STATE.flag_hits == 0, STATE.flag_hits)

    # Mở ngăn công cụ
    page.click('.bar [data-a="menu"]')
    page.wait_for_timeout(200)
    net_btns = page.eval_on_selector_all('#menu [data-g="net"] .grid button', "els => els.map(e => e.dataset.a)")
    ck("Nút vpn nằm trong nhóm Kết nối ngay SAU nút proxy",
       "proxy" in net_btns and "vpn" in net_btns and net_btns.index("vpn") == net_btns.index("proxy") + 1, net_btns)
    vpn_btn = page.locator('#menu [data-a="vpn"]')
    ck("Nút hiển thị đúng chữ « Thay đổi IP máy »", "Thay đổi IP máy" in vpn_btn.inner_text())

    ws_before = page.evaluate("window.__wsCount")
    ws_close_before = page.evaluate("window.__wsCloses")

    # Mở hộp #vpdlg
    vpn_btn.click()
    page.wait_for_selector("#vpdlg:not([hidden])")
    page.wait_for_selector("#vp-lists .vp-ct")
    page.wait_for_timeout(250)

    ck("Tải co-nuoc.webp khi mở hộp VPN", STATE.flag_hits >= 1, STATE.flag_hits)
    ck("Tiêu đề đúng « 🌍 THAY ĐỔI IP MÁY »", page.locator("#vp-t").inner_text().strip() == "🌍 THAY ĐỔI IP MÁY")
    ck("Trạng thái tắt hiện « Máy đang dùng IP thường »", "Máy đang dùng IP thường" in page.locator("#vp-card").inner_text())
    gh = page.eval_on_selector_all("#vp-lists .vp-gh", "els => els.map(e => e.textContent.trim())")
    ck("Có đủ 2 nhóm nước (Nhanh & Thêm nhiều nước)", gh == ["⚡ Nhanh", "🌐 Thêm nhiều nước (chậm hơn)"], gh)
    ck("Nước không có cờ (ZZ) hiện ô tròn mã 2 chữ", page.locator('#vp-lists .vp-ct[data-cc="ZZ"] .vp-fb').inner_text().strip() == "ZZ")
    ck("Cờ TH / GB / SG đều dùng ảnh ghép (không bị rơi về ô tròn dự phòng)",
       all(page.locator(f'#vp-lists .vp-ct[data-cc="{cc}"] .vp-img').count() == 1 for cc in ("TH", "GB", "SG")))
    ck("Ô nước nhanh hiện « 23 IP · ~85 ms · 42 Mbps » (không còn chữ 'máy')",
       "23 IP" in page.locator('#vp-lists .vp-ct[data-cc="JP"] small').inner_text()
       and "máy" not in page.locator('#vp-lists .vp-ct[data-cc="JP"] small').inner_text(),
       page.locator('#vp-lists .vp-ct[data-cc="JP"] small').inner_text())
    # web-3.99: thấy trên máy thật — Thái Lan còn 2 máy VPN nhưng ghi « 0 IP », Romania ghi « ~3 ms » (số nguồn tự khai)
    nh = page.evaluate("""() => { const giu = VP.nuoc; VP.nuoc = [
      {cc:'RO',loai:'nhanh',vpn:1,tor:44,ms:3,mbps:50},{cc:'KR',loai:'nhanh',vpn:30,tor:0,ms:90,mbps:9},
      {cc:'TH',loai:'cham',vpn:2,tor:0,ms:90,mbps:0.1},{cc:'DE',loai:'cham',vpn:0,tor:382}];
      vpRenderList(); const o = {}; document.querySelectorAll('#vp-lists .vp-ct').forEach(e => o[e.dataset.cc] = e.querySelector('small').textContent);
      VP.nuoc = giu; vpRenderList(); return o; }""")
    ck("Ô nước ghi đúng số IP (TH 2 IP, không phải 0) và không ghi độ trễ tự khai dưới 30 ms",
       nh == {"RO": "1 IP", "KR": "30 IP · ~90 ms", "TH": "2 IP", "DE": "382 IP"}, nh)
    shot(page, "vpn-dt.png")
    shot(page, "vpn-dt2.png")

    # Kiểm tìm không dấu + tên Anh + mã nước
    page.fill("#vp-q", "nhat")
    jp_vis = page.eval_on_selector_all("#vp-lists .vp-ct", "els => els.map(e => e.dataset.cc)")
    ck("Tìm không dấu 'nhat' ra Nhật Bản (JP)", jp_vis == ["JP"], jp_vis)
    page.fill("#vp-q", "duc")
    de_vis = page.eval_on_selector_all("#vp-lists .vp-ct", "els => els.map(e => e.dataset.cc)")
    ck("Tìm không dấu 'duc' ra Đức (DE)", de_vis == ["DE"], de_vis)
    page.fill("#vp-q", "united")
    us_vis = page.eval_on_selector_all("#vp-lists .vp-ct", "els => els.map(e => e.dataset.cc)")
    ck("Tìm tên tiếng Anh 'united' ra US/GB", "US" in us_vis, us_vis)
    page.fill("#vp-q", "")

    # Kiểm poll ?nuoc=0 (5 giây) KHÔNG làm mất chữ tìm / vị trí cuộn
    page.fill("#vp-q", "a")
    page.evaluate("document.querySelector('#vpdlg .in').scrollTop = 120")
    gets_before = len(STATE.gets)
    page.wait_for_timeout(5600)
    gets_after = STATE.gets[gets_before:]
    ck("Hỏi lại định kỳ gọi ?nuoc=0", any("nuoc=0" in g for g in gets_after), gets_after)
    ck("Hỏi lại không làm mất chữ đang gõ trong ô tìm", page.input_value("#vp-q") == "a")
    st_scroll = page.evaluate("document.querySelector('#vpdlg .in').scrollTop")
    ck("Hỏi lại không làm mất vị trí cuộn", st_scroll >= 80, st_scroll)
    page.fill("#vp-q", "")

    # Chọn cài đặt trước khi bật (nhớ để gửi kèm lúc chọn nước) + bấm chọn Nhật Bản
    page.click('#vp-xoay [data-xoay="phut"]')
    page.wait_for_selector("#vp-mins:not([hidden])")
    ck("Nhãn phút « Đổi sau mỗi (phút) » và 5 nút phút đều nằm trên 1 dòng",
       "Đổi sau mỗi (phút)" in page.locator("#vp-mlbl").inner_text()
       and len(set(round(r["y"]) for r in page.eval_on_selector_all("#vp-mins button", "bs => bs.map(b => b.getBoundingClientRect())"))) == 1)
    page.click('#vp-mins [data-phut="10"]')
    page.click('#vp-lists .vp-ct[data-cc="JP"]')
    page.wait_for_timeout(2500)
    ck("Thông báo sau khi đổi hiện tên nước « Nhật Bản » (không phải mã JP)",
       "Nhật Bản" in page.locator("#toast-t").inner_text() and " JP " not in page.locator("#toast-t").inner_text(),
       page.locator("#toast-t").inner_text())

    dat_posts = [x for x in STATE.posts if x.get("do") == "dat"]
    ck("Bấm nước gửi đúng JSON do:'dat' kèm xoay/phut/ngat",
       len(dat_posts) == 1 and dat_posts[0] == {"do": "dat", "cc": "JP", "xoay": "phut", "phut": 10, "ngat": False},
       dat_posts)
    card_txt = page.locator("#vp-card").inner_text()
    ck("Thẻ trạng thái đổi sang Nhật Bản + IP + ms + Nhanh",
       "203.0.113." in card_txt and "85 ms" in card_txt and "Nhanh" in card_txt, card_txt)
    ck("Xoay theo phút hiện đếm lùi « Tự đổi IP sau »", "Tự đổi IP sau" in card_txt, card_txt)
    ck("Nước đang dùng có viền sáng (.on) + dấu ✓",
       page.locator('#vp-lists .vp-ct[data-cc="JP"].on .vp-ck').inner_text().strip() == "✓")
    page.evaluate("document.querySelector('#vpdlg .in').scrollTop = 0")
    shot(page, "vpn-dt-bat.png")
    shot(page, "vpn-dt-bat2.png")

    # Đổi IP ngay
    old_ip = STATE.ip
    page.click("#vp-doi")
    page.wait_for_timeout(2500)
    ck("Bấm « Đổi IP ngay » gửi do:'doi' và đổi sang IP mới",
       any(x.get("do") == "doi" for x in STATE.posts) and STATE.ip != old_ip and STATE.ip in page.locator("#vp-card").inner_text(),
       (old_ip, STATE.ip))

    # Đổi sang Mỗi lần mở máy & bật công tắc ngắt mạng (đang bật -> gửi do:'cai' ngay)
    page.click('#vp-xoay [data-xoay="phien"]')
    page.wait_for_timeout(200)
    page.click('label[for="vp-ngat"]')
    page.wait_for_timeout(200)
    cai_posts = [x for x in STATE.posts if x.get("do") == "cai"]
    ck("Đổi « Mỗi lần mở máy » và công tắc ngắt mạng lưu ngay bằng do:'cai'",
       any(x.get("xoay") == "phien" for x in cai_posts) and any(x.get("ngat") is True for x in cai_posts),
       cai_posts)

    # Kiểm chấm xanh + cờ nhỏ trên nút menu khi VPN đang bật (không gọi thêm GET vpn)
    page.click("#vp-close")
    page.wait_for_selector("#vpdlg[hidden]", state="attached")
    gets_menu_before = len(STATE.gets)
    page.click('.bar [data-a="menu"]')
    page.wait_for_timeout(250)
    ck("Mở menu khi VPN đang bật: hiện chấm xanh + cờ nhỏ, không gọi thêm API",
       page.locator("#vp-mbadge .vp-mdot").is_visible()
       and page.locator("#vp-mbadge .vp-fl").is_visible()
       and len(STATE.gets) == gets_menu_before)

    # Kiểm hộp Proxy khi GET proxy trả vpn:true
    page.click('#menu [data-a="proxy"]')
    page.wait_for_selector("#pxdlg:not([hidden])")
    page.wait_for_timeout(250)
    ck("Hộp Proxy hiện « Máy đang dùng Thay đổi IP máy » + nút mở hộp VPN",
       "Máy đang dùng Thay đổi IP máy" in page.locator("#px-vpn").inner_text())
    page.click('#px-vpn [data-a="pxgovpn"]')
    page.wait_for_selector("#vpdlg:not([hidden])")
    ck("Bấm nút trong hộp Proxy mở thẳng hộp Thay đổi IP máy", not page.locator("#vpdlg").is_hidden())

    # Kiểm lỗi het_may hiện câu dễ hiểu
    STATE.next_het_may = True
    page.click('#vp-lists .vp-ct[data-cc="TH"]')
    page.wait_for_timeout(2500)
    toast_txt = page.locator("#toast-t").inner_text()
    ck("Lỗi het_may hiện câu dễ hiểu", "hết máy" in toast_txt.lower(), toast_txt)

    # Tắt VPN
    page.click("#vp-tat")
    page.wait_for_timeout(2500)
    ck("Bấm « Tắt, dùng IP thường » gửi do:'tat' và quay về IP thường",
       any(x.get("do") == "tat" for x in STATE.posts) and "Máy đang dùng IP thường" in page.locator("#vp-card").inner_text())

    # Kiểm kênh hình (WebSocket) KHÔNG bị đóng / mở lại trong suốt quá trình
    ws_after = page.evaluate("window.__wsCount")
    ws_close_after = page.evaluate("window.__wsCloses")
    ck("Kênh hình không bị đóng hay mở lại trong suốt thao tác VPN",
       ws_after == ws_before and ws_close_after == ws_close_before,
       (ws_before, ws_after, ws_close_before, ws_close_after))

    # --- B) Kiểm dang_bat:true (hỏi lại mỗi 3 giây), bat:false, 409 old ---
    page.click("#vp-close")
    STATE.dang_bat = True
    page.click('.bar [data-a="menu"]')
    page.click('#menu [data-a="vpn"]')
    page.wait_for_timeout(300)
    ck("dang_bat:true hiện « Đang chuẩn bị công cụ lần đầu (~1 phút)… »",
       "Đang chuẩn bị công cụ lần đầu (~1 phút)…" in page.locator("#vp-card").inner_text())
    STATE.dang_bat = False
    page.wait_for_timeout(3400)
    ck("dang_bat:true tự hỏi lại sau ~3 giây và hiện danh sách nước khi xong",
       page.locator("#vp-lists .vp-ct").count() >= 10)
    page.click("#vp-close")

    STATE.bat = False
    page.click('.bar [data-a="menu"]')
    page.click('#menu [data-a="vpn"]')
    page.wait_for_timeout(300)
    ck("bat:false báo « Công cụ đang tạm tắt » và ẩn nút menu",
       "Công cụ đang tạm tắt" in page.locator("#vp-card").inner_text()
       and page.locator('#menu [data-a="vpn"]').is_hidden())
    page.click("#vp-close")
    STATE.bat = True

    STATE.mode_409_old = True
    page.evaluate("openVpn()")
    page.wait_for_timeout(300)
    ck("409 old hiện « Máy chủ này chưa cập nhật, thử lại sau ít phút »",
       "Máy chủ này chưa cập nhật, thử lại sau ít phút" in page.locator("#vp-card").inner_text())
    ck("409 old không phải lỗi tạm (tam=false) và dừng hỏi lại",
       page.evaluate("!!(VP.err && VP.err.tam === false && !VP.pollT)"))
    page.click("#vp-close")
    STATE.mode_409_old = False

    # --- B2) Chịu lỗi mạng tạm thời (502/408/429/mất mạng): 1-2 nhịp giữ màn hình, nhịp 3 hiện lỗi + tự đọc lại mỗi 10s; 403/ok:false dừng ---
    STATE.mode_403 = True
    page.evaluate("openVpn()")
    page.wait_for_timeout(250)
    ck("403 là lỗi cứng (tam=false) và không lên lịch hỏi lại",
       page.evaluate("!!(VP.err && VP.err.status === 403 && VP.err.tam === false && !VP.pollT)"))
    page.click("#vp-close")
    STATE.mode_403 = False

    STATE.mode_ok_false = True
    page.evaluate("openVpn()")
    page.wait_for_timeout(250)
    ck("ok:false là lỗi cứng (tam=false) và không lên lịch hỏi lại",
       page.evaluate("!!(VP.err && VP.err.tam === false && !VP.pollT)"))
    page.click("#vp-close")
    STATE.mode_ok_false = False

    # Đang mở hộp đã có dữ liệu → 502 2 nhịp giữ nguyên màn hình, nhịp 3 hiện lỗi tạm và vẫn lên lịch hỏi lại, hồi phục thì hiện lại đủ
    page.evaluate("openVpn()")
    page.wait_for_selector("#vp-lists .vp-ct")
    page.wait_for_timeout(150)
    STATE.fail_status = 502
    page.evaluate("vpLoad(true)")
    page.wait_for_timeout(200)
    s1 = page.evaluate("({loiN: VP.loiN, err: VP.err, poll: !!VP.pollT, bodyHid: $('vp-body').hidden, cardErr: $('vp-card').classList.contains('err')})")
    ck("Lỗi mạng tạm nhịp 1: giữ nguyên màn hình, loiN=1, vẫn lên lịch hỏi lại",
       s1["loiN"] == 1 and s1["err"] is None and s1["poll"] and not s1["bodyHid"] and not s1["cardErr"], s1)
    page.evaluate("vpLoad(true)")
    page.wait_for_timeout(200)
    s2 = page.evaluate("({loiN: VP.loiN, err: VP.err, poll: !!VP.pollT, bodyHid: $('vp-body').hidden, cardErr: $('vp-card').classList.contains('err')})")
    ck("Lỗi mạng tạm nhịp 2: vẫn giữ nguyên màn hình, loiN=2, vẫn lên lịch hỏi lại",
       s2["loiN"] == 2 and s2["err"] is None and s2["poll"] and not s2["bodyHid"] and not s2["cardErr"], s2)
    page.evaluate("vpLoad(true)")
    page.wait_for_timeout(200)
    s3 = page.evaluate("({loiN: VP.loiN, tam: VP.err && VP.err.tam, poll: !!VP.pollT, bodyHid: $('vp-body').hidden, cardErr: $('vp-card').classList.contains('err')})")
    ck("Lỗi mạng tạm nhịp 3: hiện lỗi với tam=true, ẩn thân, vẫn lên lịch hỏi lại",
       s3["loiN"] == 3 and s3["tam"] is True and s3["poll"] and s3["bodyHid"] and s3["cardErr"], s3)
    STATE.fail_status = 0
    page.evaluate("vpLoad(true)")
    page.wait_for_timeout(200)
    s4 = page.evaluate("({loiN: VP.loiN, err: VP.err, bodyHid: $('vp-body').hidden, cardErr: $('vp-card').classList.contains('err'), cnt: document.querySelectorAll('#vp-lists .vp-ct').length})")
    ck("Khi lỗi tự hết (đã có danh sách): reset loiN=0, bỏ ẩn thân, hiện đủ thẻ + danh sách nước",
       s4["loiN"] == 0 and s4["err"] is None and not s4["bodyHid"] and not s4["cardErr"] and s4["cnt"] >= 10, s4)
    page.click("#vp-close")

    # Mở hộp khi chưa có VP.st / VP.nuoc mà gặp 502 → hiện lỗi ngay (tam=true) và tự đọc lại sau ~10s để hiện đủ thẻ + danh sách nước
    STATE.fail_status = 502
    page.evaluate("VP.pid = ''; openVpn()")
    page.wait_for_timeout(250)
    s5 = page.evaluate("({loiN: VP.loiN, tam: VP.err && VP.err.tam, poll: !!VP.pollT, bodyHid: $('vp-body').hidden, cnt: document.querySelectorAll('#vp-lists .vp-ct').length})")
    ck("Mở hộp lần đầu gặp 502: hiện lỗi tạm ngay và lên lịch hỏi lại 10 giây",
       s5["loiN"] == 1 and s5["tam"] is True and s5["poll"] and s5["bodyHid"] and s5["cnt"] == 0, s5)
    STATE.fail_status = 0
    page.wait_for_timeout(10600)
    s6 = page.evaluate("({loiN: VP.loiN, err: VP.err, bodyHid: $('vp-body').hidden, cardErr: $('vp-card').classList.contains('err'), cnt: document.querySelectorAll('#vp-lists .vp-ct').length})")
    ck("Sau 10 giây máy chủ hết lỗi: tự hỏi lại (vpLoad(false)) và hiện đủ thẻ + danh sách nước",
       s6["loiN"] == 0 and s6["err"] is None and not s6["bodyHid"] and not s6["cardErr"] and s6["cnt"] >= 10, s6)
    page.click("#vp-close")
    ctx.close()

    # --- C) Kiểm máy PC (?pc=<uuid>): nút VPN hiện, giao tiếp qua WebSocket S_MACRO, hộp hỏi lần đầu ---
    ctx_pc = new_ctx(1280, 800, "vi")
    page_pc = ctx_pc.new_page()
    page_pc.goto(f"{BASE}/play.html?test=1&pc={UID}&api={BASE}&ws=ws://127.0.0.1:1/v2/stream", wait_until="domcontentloaded")
    page_pc.wait_for_timeout(350)
    page_pc.click('.bar [data-a="menu"]')
    page_pc.wait_for_timeout(150)
    ck("Chế độ máy PC (body.pcm) hiện nút VPN", page_pc.locator('#menu [data-a="vpn"]').is_visible())
    page_pc.click('#menu [data-a="vpn"]')
    page_pc.wait_for_selector("#vpdlg:not([hidden])")
    page_pc.wait_for_selector("#vp-lists .vp-ct")
    page_pc.wait_for_timeout(200)
    ck("Máy PC hiện đúng câu dưới tiêu đề",
       "Chọn nước, máy đổi IP ngay và không mất kết nối điều khiển" in page_pc.locator("#vp-sub").inner_text(),
       page_pc.locator("#vp-sub").inner_text())

    # Lần đầu bấm chọn nước trên máy PC -> hiện hộp hỏi nhỏ #dlg
    page_pc.click('#vp-lists .vp-ct[data-cc="JP"]')
    page_pc.wait_for_selector("#dlg:not([hidden])")
    dlg_txt = page_pc.locator("#dlg").inner_text()
    ck("Máy PC lần đầu hiện hộp xác nhận với nút « Đổi IP » / « Thôi »",
       "Mọi phần mềm trong máy sẽ ra mạng bằng IP nước ngoài" in dlg_txt
       and "Đổi IP" in page_pc.locator("#d-ok").inner_text()
       and "Thôi" in page_pc.locator('#dlg [data-a="dno"]').inner_text(), dlg_txt)
    page_pc.click('#dlg [data-a="dno"]')
    page_pc.wait_for_timeout(150)
    ck("Bấm « Thôi » không gửi lệnh dat",
       not any(c.get("v") == "dat" for c in page_pc.evaluate("window.__pcVpn.calls")))

    # Bấm lại -> chọn « Đổi IP » -> gửi C_MACRO do:"vpn", v:"dat"
    page_pc.click('#vp-lists .vp-ct[data-cc="JP"]')
    page_pc.wait_for_selector("#dlg:not([hidden])")
    page_pc.click("#d-ok")
    page_pc.wait_for_timeout(300)
    pc_calls = page_pc.evaluate("window.__pcVpn.calls")
    ck("Máy PC bấm « Đổi IP » gửi C_MACRO v:'dat' và đổi sang Nhật Bản",
       any(c.get("v") == "dat" and c.get("cc") == "JP" for c in pc_calls)
       and "Nhật Bản" in page_pc.locator("#vp-card").inner_text()
       and "Nhật Bản" in page_pc.locator("#toast-t").inner_text(),
       (pc_calls, page_pc.locator("#toast-t").inner_text()))
    shot(page_pc, "vpn-pc.png")

    # Tắt trên máy PC -> bật lại nước khác không hỏi lại hộp xác nhận (đã nhớ cho máy này)
    page_pc.click("#vp-tat")
    page_pc.wait_for_timeout(250)
    page_pc.click('#vp-lists .vp-ct[data-cc="KR"]')
    page_pc.wait_for_timeout(250)
    ck("Máy PC lần 2 không hiện lại hộp hỏi, đổi thẳng sang Hàn Quốc",
       page_pc.locator("#dlg").is_hidden() and "Hàn Quốc" in page_pc.locator("#vp-card").inner_text())

    # Lỗi UNKNOWN trên máy PC (máy chưa cập nhật / Ubuntu chưa từng có VP.st)
    page_pc.evaluate("window.__pcVpn.mode = 'unknown'; VP.st = null")
    page_pc.click("#vp-close")
    page_pc.evaluate("openVpn()")
    page_pc.wait_for_timeout(250)
    ck("Máy PC trả err:UNKNOWN hiện đúng câu chờ tự cập nhật / Ubuntu",
       "chờ tự cập nhật" in page_pc.locator("#vp-card").inner_text() and "Ubuntu" in page_pc.locator("#vp-card").inner_text(),
       page_pc.locator("#vp-card").inner_text())

    # Tắt toàn hệ thống (settings.data.vpn = {on:false}); máy thử trong "thu" vẫn thấy nút
    page_pc.click("#vp-close")
    page_pc.evaluate("VP.site = {on:false, thu:[String(P.id).slice(0,8)]}; vpBadgePaint();")
    ck("máy thử vẫn thấy nút khi đang tắt với khách", page_pc.evaluate("!document.querySelector('#menu [data-a=vpn]').hidden"))
    page_pc.evaluate("VP.site = {on:false, thu:['ffffffff','']}; vpBadgePaint();")
    page_pc.click('.bar [data-a="menu"]')
    page_pc.wait_for_timeout(150)
    ck("settings.data.vpn.on === false ẩn nút VPN ở máy PC", page_pc.locator('#menu [data-a="vpn"]').is_hidden())
    ctx_pc.close()

    # --- D) Kiểm tiếng Anh đầy đủ & chụp vpn-en.png ---
    STATE.reset()
    STATE.on = True; STATE.cc = "JP"; STATE.ip = "203.0.113.42"; STATE.loai = "vpn"; STATE.ms = 85; STATE.trang = "dang"; STATE.xoay = "phut"; STATE.phut = 15; STATE.ke = int(time.time()) + 272
    ctx_en = new_ctx(390, 844, "en")
    page_en = ctx_en.new_page()
    page_en.goto(f"{BASE}/play.html?test=1&id={UID}&api={BASE}&ws=ws://127.0.0.1:1/v2/stream&tool=vpn", wait_until="domcontentloaded")
    page_en.wait_for_selector("#vpdlg:not([hidden])")
    page_en.wait_for_selector("#vp-lists .vp-ct")
    page_en.wait_for_timeout(300)
    en_txt = page_en.locator("#vpdlg").inner_text()
    vn_accent = re.search(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", en_txt, re.I)
    ck("Tiếng Anh: tiêu đề « 🌍 CHANGE DEVICE IP » và không sót câu tiếng Việt trong #vpdlg",
       "🌍 CHANGE DEVICE IP" in en_txt and "Change IP now" in en_txt and "Auto IP change in" in en_txt and vn_accent is None,
       vn_accent and en_txt)
    shot(page_en, "vpn-en.png")
    ctx_en.close()

    # --- E) Kiểm không tràn ngang & cỡ nút ≥ 40px ở 4 kích thước màn hình + chụp vpn-mt.png ---
    STATE.reset()
    STATE.on = True; STATE.cc = "JP"; STATE.ip = "203.0.113.88"; STATE.loai = "vpn"; STATE.ms = 85; STATE.trang = "dang"; STATE.xoay = "phut"; STATE.phut = 15; STATE.ke = int(time.time()) + 272
    for vw, vh in [(360, 640), (390, 844), (844, 390), (1280, 800)]:
        c = new_ctx(vw, vh, "vi")
        pg = c.new_page()
        pg.goto(f"{BASE}/play.html?test=1&id={UID}&api={BASE}&ws=ws://127.0.0.1:1/v2/stream&tool=vpn", wait_until="domcontentloaded")
        pg.wait_for_selector("#vpdlg:not([hidden])")
        pg.wait_for_selector("#vp-lists .vp-ct")
        pg.wait_for_timeout(200)
        ov = pg.evaluate("(() => { const el = document.querySelector('#vpdlg .in'); return { sw: el.scrollWidth, cw: el.clientWidth, docSw: document.documentElement.scrollWidth, docCw: document.documentElement.clientWidth }; })()")
        ck(f"Không tràn ngang ở {vw}×{vh}", ov["sw"] <= ov["cw"] + 1 and ov["docSw"] <= ov["docCw"] + 1, ov)
        min_h = pg.evaluate("Math.min(...[...document.querySelectorAll('#vpdlg button')].filter(b => b.offsetParent).map(b => b.getBoundingClientRect().height))")
        ck(f"Mọi nút trong #vpdlg cao ≥ 40px ở {vw}×{vh}", min_h >= 39.5, min_h)
        if vw == 1280 and vh == 800:
            shot(pg, "vpn-mt.png")
        c.close()

    browser.close()

server.shutdown()
print(f"\n== {PASS} đạt · {FAIL} hỏng")
sys.exit(0 if FAIL == 0 else 1)
