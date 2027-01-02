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
scripts = [c for c in re.findall(r"<script(?![^>]*\bsrc\b)(?:\s[^>]*)?>(.*?)</script>", play_src, re.S) if c.strip()]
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
    {"cc": "JP", "loai": "nhanh", "vpn": 23, "tor": 0, "ms": 85, "mbps": 42, "rbx": 1},
    {"cc": "KR", "loai": "nhanh", "vpn": 15, "tor": 0, "ms": 92, "mbps": 35, "rbx": 1},
    {"cc": "TH", "loai": "nhanh", "vpn": 6, "tor": 0, "ms": 64, "mbps": 28, "rbx": 1},
    {"cc": "US", "loai": "cham", "vpn": 0, "tor": 300, "ms": 0, "mbps": 0, "rbx": 1},
    {"cc": "DE", "loai": "cham", "vpn": 0, "tor": 180, "ms": 0, "mbps": 0, "rbx": 1},
    {"cc": "GB", "loai": "cham", "vpn": 0, "tor": 110, "ms": 0, "mbps": 0, "rbx": 1},
    {"cc": "FR", "loai": "cham", "vpn": 0, "tor": 95, "ms": 0, "mbps": 0, "rbx": 0},
    {"cc": "NL", "loai": "cham", "vpn": 0, "tor": 140, "ms": 0, "mbps": 0, "rbx": 0},
    {"cc": "SG", "loai": "cham", "vpn": 0, "tor": 45, "ms": 0, "mbps": 0, "rbx": 1},
    {"cc": "CA", "loai": "cham", "vpn": 0, "tor": 80, "ms": 0, "mbps": 0, "rbx": 0},
    {"cc": "AU", "loai": "cham", "vpn": 0, "tor": 52, "ms": 0, "mbps": 0, "rbx": 0},
    {"cc": "CH", "loai": "cham", "vpn": 0, "tor": 61, "ms": 0, "mbps": 0, "rbx": 0},
    {"cc": "SE", "loai": "cham", "vpn": 0, "tor": 54, "ms": 0, "mbps": 0, "rbx": 0},
    {"cc": "ZZ", "loai": "cham", "vpn": 0, "tor": 12, "ms": 0, "mbps": 0, "rbx": -1},  # mã không có cờ + rbx -1
]


class MockState:
    def __init__(self):
        self.reset()

    def reset(self):
        self.on = False
        self.cc = ""
        self.chon = ""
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
        self.chon_nhanh = ["XT", "XA"]
        self.cho_s = 0.0
        self.tong = 1894
        self.nuoc_override = None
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
        if self.chon:
            d["chon"] = self.chon
        if include_nuoc:
            d["nuoc"] = self.nuoc_override if self.nuoc_override is not None else COUNTRIES
            if self.chon_nhanh is not None:
                d["chon_nhanh"] = self.chon_nhanh
            if self.tong:
                d["tong"] = self.tong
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
                if STATE.cho_s:
                    time.sleep(STATE.cho_s)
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
                    if cc in ("XT", "XR", "XA"):
                        STATE.chon = cc
                        real_cc = "KR" if cc == "XA" else "JP"
                    else:
                        STATE.chon = ""
                        real_cc = cc
                    cinfo = next((x for x in COUNTRIES if x["cc"] == real_cc), {"loai": "cham", "ms": 0})
                    STATE.on = True
                    STATE.cc = real_cc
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
                    STATE.jobs[jid] = {"state": "done", "cc": real_cc, "msg": f"Đã đổi IP sang {real_cc} ({STATE.ip})."}
                return self._send_json(200, {"job": jid})
            if act == "doi":
                STATE.ip_seq += 1
                STATE.ip = f"198.51.100.{STATE.ip_seq}"
                STATE.jobs[jid] = {"state": "done", "msg": f"Đã đổi sang IP mới {STATE.ip}."}
                return self._send_json(200, {"job": jid})
            if act == "tat":
                STATE.on = False
                STATE.cc = ""
                STATE.chon = ""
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

    def new_ctx(w=390, h=844, lang="vi", theme="dark"):
        ctx = browser.new_context(viewport={"width": w, "height": h}, locale="vi-VN" if lang == "vi" else "en-US")
        ctx.add_init_script(f"localStorage.setItem('br_lang', '{lang}'); localStorage.setItem('br_theme', '{theme}');")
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

    # Đổi sang Mỗi lần mở máy (đang bật -> gửi do:'cai' ngay, luôn kèm ngat:false)
    page.click('#vp-xoay [data-xoay="phien"]')
    page.wait_for_timeout(300)
    cai_posts = [x for x in STATE.posts if x.get("do") == "cai"]
    ck("Đổi « Mỗi lần mở máy » lưu ngay bằng do:'cai', luôn kèm ngat:false",
       any(x.get("xoay") == "phien" for x in cai_posts) and all(x.get("ngat") is False for x in cai_posts), cai_posts)

    # 02/01r7 · #181: bỏ hẳn công tắc « Rớt VPN thì ngắt mạng »
    txt_all = page.evaluate("document.getElementById('vpdlg').textContent")
    ck("Không còn công tắc « Rớt VPN thì ngắt mạng » trong khung",
       page.locator("#vp-ngat").count() == 0 and "ngắt mạng" not in txt_all.lower() and "lộ IP" not in txt_all, txt_all[:200])
    ck("Ghi chú nói rõ VPN rớt thì máy về mạng thường, không mất điều khiển",
       "VPN rớt thì máy tự về mạng thường, không mất điều khiển." in page.locator("#vp-note").inner_text())
    n_cai = len([x for x in STATE.posts if x.get("do") == "cai"])
    STATE.ngat = True                                   # máy còn giữ cài đặt cũ (bật từ app bản cũ)
    page.evaluate("vpLoad(true)")
    page.wait_for_timeout(500)
    page.evaluate("vpLoad(true)")
    page.wait_for_timeout(500)
    cai2 = [x for x in STATE.posts if x.get("do") == "cai"][n_cai:]
    ck("Máy còn giữ chế độ ngắt mạng của bản cũ → web tự tắt đúng 1 lần, không khoá khung",
       len(cai2) == 1 and cai2[0].get("ngat") is False and not page.evaluate("VP.busy"), cai2)
    STATE.ngat = False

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

    # --- B) #184: công cụ đang khởi động vẫn có danh sách nước + bấm chọn được; hỏi lại mỗi 2 giây; bat:false, 409 old ---
    page.click("#vp-close")
    STATE.dang_bat = True; STATE.nuoc_override = []; STATE.tong = 0; STATE.chon_nhanh = []
    page.evaluate("VP.pid = ''; VP.nuoc = []")
    page.click('.bar [data-a="menu"]')
    page.click('#menu [data-a="vpn"]')
    page.wait_for_timeout(300)
    prep = page.evaluate("""() => ({the: $('vp-card').innerText, than: $('vp-body').hidden, n: document.querySelectorAll('#vp-lists .vp-ct').length,
      khoa: document.querySelectorAll('#vp-lists .vp-ct:disabled, #vp-xoay button:disabled, #vp-quick button:disabled').length, tong: $('vp-sum').textContent, that: VP.that})""")
    ck("dang_bat:true hiện « Công cụ đang khởi động · Cứ chọn nước, máy sẽ tự nối. », không còn câu « lần đầu (~1 phút) »",
       "Công cụ đang khởi động" in prep["the"] and "Cứ chọn nước, máy sẽ tự nối." in prep["the"] and "lần đầu" not in prep["the"], prep)
    ck("dang_bat:true + máy chủ trả danh sách rỗng: vẫn hiện danh sách lần trước, không khoá nút nào",
       not prep["than"] and prep["n"] >= 10 and prep["khoa"] == 0 and "1.894 IP" in prep["tong"] and prep["that"] is False, prep)
    so_truoc = len(STATE.posts)
    page.click('#vp-lists .vp-ct[data-cc="JP"]')
    page.wait_for_timeout(400)
    ck("dang_bat:true: bấm nước là gửi lệnh ngay, không phải chờ",
       [x.get("cc") for x in STATE.posts[so_truoc:] if x.get("do") == "dat"] == ["JP"], STATE.posts[so_truoc:])
    page.wait_for_function("() => !VP.busy", timeout=15000)
    STATE.reset()
    page.evaluate("vpLoad(false)")
    page.wait_for_timeout(300)
    STATE.dang_bat = True; STATE.nuoc_override = []; STATE.tong = 0; STATE.chon_nhanh = []
    page.evaluate("VP.pid = ''; openVpn()")
    page.wait_for_timeout(300)
    STATE.dang_bat = False; STATE.nuoc_override = None; STATE.tong = 1894; STATE.chon_nhanh = ["XT", "XA"]
    page.wait_for_timeout(2400)
    ck("dang_bat:true tự hỏi lại sau ~2 giây và thay bằng danh sách thật khi xong",
       page.evaluate("VP.that") is True and page.locator("#vp-lists .vp-ct").count() == len(COUNTRIES))
    page.click("#vp-close")

    # #184: mở hộp là có danh sách NGAY dù máy chủ trả lời chậm 1,5 giây: lần trước đã lưu → đúng danh sách đó; chưa từng lưu → các nước có sẵn
    STATE.cho_s = 1.5
    page.evaluate("VP.pid = ''; openVpn()")
    ngay = page.evaluate("({n: document.querySelectorAll('#vp-lists .vp-ct').length, tong: $('vp-sum').textContent, khoa: document.querySelectorAll('#vp-lists .vp-ct:disabled').length, the: $('vp-card').innerText, nut: document.querySelectorAll('#vp-quick .vp-qb').length})")
    ck("Mở hộp (đã có danh sách lưu): hiện đủ nước + tổng IP ngay lập tức, chưa cần máy chủ trả lời",
       ngay["n"] == len(COUNTRIES) and "1.894 IP · 14 nước" in ngay["tong"] and ngay["khoa"] == 0 and ngay["nut"] == 2 and "Đang đọc…" in ngay["the"], ngay)
    page.wait_for_timeout(1800)
    page.click("#vp-close")
    page.evaluate("localStorage.removeItem('cb_vp_ds'); VP.nhoT = 0; VP.pid = ''; openVpn()")
    ngay = page.evaluate("({n: document.querySelectorAll('#vp-lists .vp-ct').length, nhanh: VP.nuoc.filter(x => x.loai === 'nhanh').map(x => x.cc).join(' '), tongAn: $('vp-sum').hidden, nut: document.querySelectorAll('#vp-quick .vp-qb').length, so: $('vp-lists').innerText.match(/\\d/)})")
    ck("Mở hộp lần đầu tiên trong đời: có sẵn ≥ 20 nước (nhanh: JP KR TH), 2 nút chọn nhanh, không ghi số IP chưa biết",
       ngay["n"] >= 20 and ngay["nhanh"] == "JP KR TH" and ngay["tongAn"] and ngay["nut"] == 2 and ngay["so"] is None, ngay)
    page.wait_for_timeout(1800)
    ck("Máy chủ trả lời xong: danh sách thật thay danh sách có sẵn và được lưu lại",
       page.locator("#vp-lists .vp-ct").count() == len(COUNTRIES) and page.evaluate("JSON.parse(localStorage.getItem('cb_vp_ds')).nuoc.length") == len(COUNTRIES))
    STATE.cho_s = 0.0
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
    ck("Mở hộp gặp 502: chưa báo lỗi, vẫn có danh sách nước, 2 giây sau tự hỏi lại",
       s5["loiN"] == 1 and s5["tam"] is None and s5["poll"] and not s5["bodyHid"] and s5["cnt"] >= 10, s5)
    page.wait_for_timeout(4300)
    s5 = page.evaluate("({loiN: VP.loiN, tam: VP.err && VP.err.tam, poll: !!VP.pollT, bodyHid: $('vp-body').hidden})")
    ck("502 tới lần thứ 3 mới hiện lỗi tạm và lên lịch hỏi lại 10 giây",
       s5["loiN"] == 3 and s5["tam"] is True and s5["poll"] and s5["bodyHid"], s5)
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

    # --- F) Kiểm #180: chọn nhanh XR/XA, trạng thái nối/đã nối/lỗi, không lộ mã, tổng số, rbx, tìm roblox, tiếng Anh, 360/390/768/1366, sáng+tối ---
    # 1) Ẩn/hiện theo chon_nhanh
    STATE.reset()
    STATE.chon_nhanh = None
    c1 = new_ctx(390, 844, "vi", "light")
    p1 = c1.new_page()
    p1.goto(f"{BASE}/play.html?test=1&id={UID}&api={BASE}&ws=ws://127.0.0.1:1/v2/stream&tool=vpn", wait_until="domcontentloaded")
    p1.wait_for_selector("#vpdlg:not([hidden])")
    p1.wait_for_selector("#vp-lists .vp-ct")
    ck("Máy chủ cũ không trả chon_nhanh → ẩn cả hàng chọn nhanh", p1.locator("#vp-quick").is_hidden())

    STATE.chon_nhanh = ["XR"]
    p1.evaluate("vpLoad(false)")
    p1.wait_for_timeout(200)
    ck("máy chủ cũ gửi mã XR → vẫn hiện đúng nút « ⭐ IP tốt nhất »",
       not p1.locator("#vp-quick").is_hidden()
       and p1.locator('#vp-quick .vp-qb[data-cc="XR"]').count() == 1
       and "⭐ IP tốt nhất" in p1.locator("#vp-quick").inner_text()
       and p1.locator('#vp-quick .vp-qb[data-cc="XA"]').count() == 0)

    STATE.chon_nhanh = ["XT", "XA"]
    p1.evaluate("vpLoad(false)")
    p1.wait_for_timeout(200)
    thu_tu = p1.evaluate("""() => ["vp-card","vp-quick","vp-xoay","vp-q","vp-sum","vp-lists","vp-note"].map(i => Math.round(document.getElementById(i).getBoundingClientRect().top))""")
    ck("Thứ tự khung: thẻ trạng thái → 2 nút nhanh → Tự đổi IP → ô tìm → tổng → danh sách → ghi chú", thu_tu == sorted(thu_tu) and len(set(thu_tu)) == 7, thu_tu)
    ck("chon_nhanh đủ XT/XA → hiện cả 2 nút chọn nhanh",
       p1.locator('#vp-quick .vp-qb[data-cc="XT"]').count() == 1
       and p1.locator('#vp-quick .vp-qb[data-cc="XA"]').count() == 1)

    # 2) #183: cả hộp không còn tên game nào, kể cả khi máy chủ cũ vẫn gửi trường rbx
    sum_txt = p1.locator("#vp-sum").inner_text()
    ck("Dòng tổng chỉ còn « 1.894 IP · 14 nước »", sum_txt.strip() == "1.894 IP · 14 nước", sum_txt)
    note_txt = p1.locator("#vp-note").inner_text()
    ck("Ghi chú cuối khung bắt đầu bằng « Miễn phí. », không khoe « vượt chặn »",
       note_txt.startswith("Miễn phí. Máy chủ do tình nguyện viên") and "vượt chặn" not in note_txt.lower(), note_txt)
    ck("#183: cả hộp không còn chữ Roblox", "roblox" not in p1.locator("#vpdlg").inner_text().lower() and "roblox" not in p1.locator("#vpdlg").inner_html().lower())

    # 3) Gõ tìm vẫn chỉ tìm theo tên nước
    p1.fill("#vp-q", "nhat")
    ck("Tìm « nhat » ra đúng Nhật Bản", p1.eval_on_selector_all("#vp-lists .vp-ct", "els => els.map(e => e.dataset.cc)") == ["JP"])
    p1.fill("#vp-q", "")

    # 4) Bấm XR bằng bàn phím (Enter) gửi đúng thân & hiện thẻ trạng thái + nút chọn nhanh đang bật + không lộ mã XR/XA
    p1.locator('#vp-quick .vp-qb[data-cc="XT"]').focus()
    p1.keyboard.press("Enter")
    p1.wait_for_timeout(2500)
    xr_posts = [x for x in STATE.posts if x.get("do") == "dat" and x.get("cc") == "XT"]
    ck("Bấm nút IP tốt nhất (bằng bàn phím) gửi đúng do:'dat', cc:'XT'",
       len(xr_posts) == 1 and xr_posts[0].get("xoay") == "giu", xr_posts)
    dlg_xr = p1.locator("#vpdlg").inner_text()
    toast_xr = p1.locator("#toast-t").inner_text()
    ck("Đang dùng XT: thẻ có nhãn « ⭐ tốt nhất », nút có .on + ✓ + aria-pressed=true, không lộ mã",
       "⭐ tốt nhất" in p1.locator("#vp-card").inner_text()
       and p1.locator('#vp-quick .vp-qb[data-cc="XT"].on .vp-ck').inner_text().strip() == "✓"
       and p1.locator('#vp-quick .vp-qb[data-cc="XT"]').get_attribute("aria-pressed") == "true"
       and not re.search(r"\bX[RTA]\b", dlg_xr + " " + toast_xr),
       (dlg_xr[:200], toast_xr))

    # 5) Bấm XA gửi đúng thân & hiện nhãn ngẫu nhiên + không lộ mã
    p1.click('#vp-quick .vp-qb[data-cc="XA"]')
    p1.wait_for_timeout(2500)
    xa_posts = [x for x in STATE.posts if x.get("do") == "dat" and x.get("cc") == "XA"]
    ck("Bấm nút Ngẫu nhiên gửi đúng do:'dat', cc:'XA'", len(xa_posts) == 1, xa_posts)
    dlg_xa = p1.locator("#vpdlg").inner_text()
    ck("Đang dùng XA: thẻ có nhãn « 🎲 ngẫu nhiên », nút XA có .on + ✓ + aria-pressed=true, không lộ chữ XR/XA",
       "🎲 ngẫu nhiên" in p1.locator("#vp-card").inner_text()
       and p1.locator('#vp-quick .vp-qb[data-cc="XA"].on .vp-ck').inner_text().strip() == "✓"
       and p1.locator('#vp-quick .vp-qb[data-cc="XA"]').get_attribute("aria-pressed") == "true"
       and not re.search(r"\bX[RTA]\b", dlg_xa),
       dlg_xa[:200])

    # 6) Trạng thái đang nối khi cc rỗng (XR & XA) và trạng thái lỗi
    STATE.on = True; STATE.cc = ""; STATE.chon = "XR"; STATE.trang = "noi"; STATE.ip = ""
    p1.evaluate("vpLoad(true)")
    p1.wait_for_timeout(200)
    c_noi_xr = p1.locator("#vp-card").inner_text()
    ck("Đang nối XR (mã cũ, cc rỗng): hiện « Đang tìm IP tốt nhất… » + biểu tượng ⭐, không lộ mã",
       "Đang tìm IP tốt nhất…" in c_noi_xr
       and p1.locator("#vp-card .vp-fl.vp-ic").inner_text().strip() == "⭐"
       and not re.search(r"\bX[RTA]\b", c_noi_xr), c_noi_xr)

    STATE.chon = "XA"
    p1.evaluate("vpLoad(true)")
    p1.wait_for_timeout(200)
    c_noi_xa = p1.locator("#vp-card").inner_text()
    ck("Đang nối XA (cc rỗng): hiện « Đang nối một nước ngẫu nhiên… » + biểu tượng 🎲, không lộ XA",
       "Đang nối một nước ngẫu nhiên…" in c_noi_xa
       and p1.locator("#vp-card .vp-fl.vp-ic").inner_text().strip() == "🎲"
       and not re.search(r"\bX[RTA]\b", c_noi_xa), c_noi_xa)

    STATE.trang = "loi"; STATE.ma = "het_may"; STATE.chon = "XR"
    p1.evaluate("vpLoad(true)")
    p1.wait_for_timeout(200)
    c_loi_xr = p1.locator("#vp-card").inner_text()
    ck("Lỗi khi nối XR (cc rỗng): thẻ có lớp .err, không lộ chữ XR",
       p1.locator("#vp-card.err").count() == 1 and "Chưa tìm được IP phù hợp, thử lại sau ít phút" in c_loi_xr and "hết máy" not in c_loi_xr.lower()
       and not re.search(r"\bX[RTA]\b", c_loi_xr), c_loi_xr)
    cau = p1.evaluate("""() => [["het_may","","XR"],["het_may","","XA"],["","Chưa tìm được IP vào web Roblox, thử lại sau ít phút.",""],["","Chưa nối được, thử lại giúp mình.",""],["","het_may","XR"],["het_may","","JP"],["het_may","",null]].map(a => vpErrText(a[0], a[1], a[2]))""")
    ck("vpErrText: ⭐ / 🎲 có câu riêng (câu cũ của máy chủ cũng được làm sạch), nước thường vẫn « tạm hết máy trống »",
       cau[:5] == ["Chưa tìm được IP phù hợp, thử lại sau ít phút.", "Chưa nối được, thử lại giúp mình.", "Chưa tìm được IP phù hợp, thử lại sau ít phút.", "Chưa nối được, thử lại giúp mình.", "Chưa tìm được IP phù hợp, thử lại sau ít phút."] and all("Nước này hiện tạm hết máy trống" in x for x in cau[5:]), cau)
    c1.close()

    # 7) Kiểm tiếng Anh cho toàn bộ #180 (chọn nhanh, tổng số phẩy, rbx, trạng thái nối/đã nối, ghi chú)
    STATE.reset()
    STATE.on = True; STATE.cc = "JP"; STATE.chon = "XR"; STATE.ip = "203.0.113.55"; STATE.loai = "vpn"; STATE.ms = 85; STATE.trang = "dang"
    c_en2 = new_ctx(390, 844, "en", "dark")
    p_en2 = c_en2.new_page()
    p_en2.goto(f"{BASE}/play.html?test=1&id={UID}&api={BASE}&ws=ws://127.0.0.1:1/v2/stream&tool=vpn", wait_until="domcontentloaded")
    p_en2.wait_for_selector("#vpdlg:not([hidden])")
    p_en2.wait_for_selector("#vp-quick .vp-qb")
    p_en2.wait_for_timeout(200)
    en2_txt = p_en2.locator("#vpdlg").inner_text()
    vn2 = re.search(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", en2_txt, re.I)
    ck("Tiếng Anh #180: 2 nút chọn nhanh, nhãn ⭐ best, tổng « 1,894 IPs · 14 countries », ghi chú cuối khung, không lộ mã, không còn chữ Roblox",
       "⭐ Best IP" in en2_txt
       and "Fast, opens the most sites" in en2_txt
       and "🎲 Random" in en2_txt
       and "A different country each time" in en2_txt
       and "⭐ best" in en2_txt
       and "1,894 IPs · 14 countries" in en2_txt
       and "roblox" not in en2_txt.lower()
       and "Free. Servers are run by volunteers" in en2_txt
       and vn2 is None
       and not re.search(r"\bX[RTA]\b", en2_txt),
       en2_txt[:400])
    STATE.cc = ""; STATE.trang = "noi"; STATE.chon = "XA"
    p_en2.evaluate("vpLoad(true)")
    p_en2.wait_for_timeout(200)
    ck("Tiếng Anh đang nối XA (cc rỗng): « Connecting to a random country… »",
       "Connecting to a random country…" in p_en2.locator("#vp-card").inner_text(),
       p_en2.locator("#vp-card").inner_text())
    cau = p_en2.evaluate("""() => [["het_may","","XR"],["het_may","","XA"],["","Chưa tìm được IP vào web Roblox, thử lại sau ít phút.",""],["","Chưa nối được, thử lại giúp mình.",""]].map(a => vpErrText(a[0], a[1], a[2]))""")
    ck("vpErrText tiếng Anh cho ⭐ / 🎲 (kể cả câu tiếng Việt của máy chủ)", cau == ["No suitable IP found yet. Try again in a few minutes.", "Couldn't connect. Please try again."] * 2, cau)
    c_en2.close()

    # 8) Chế độ xem thử TEST (không truyền ?api=) có dữ liệu giả chon_nhanh, tong, rbx
    c_t = new_ctx(390, 844, "vi", "light")
    p_t = c_t.new_page()
    p_t.goto(f"{BASE}/play.html?test=1&id={UID}&ws=ws://127.0.0.1:1/v2/stream&tool=vpn", wait_until="domcontentloaded")
    p_t.wait_for_selector("#vpdlg:not([hidden])")
    p_t.wait_for_selector("#vp-quick .vp-qb")
    p_t.wait_for_timeout(200)
    ck("Chế độ xem thử TEST (không ?api=) hiện chọn nhanh và tổng số",
       p_t.locator("#vp-quick .vp-qb").count() == 2
       and "1.894 IP" in p_t.locator("#vp-sum").inner_text())
    c_t.close()

    # 9) Kiểm 360 / 390 / 768 / 1366 px không tràn, 2 cột chọn nhanh cùng hàng, nút cao ≥ 48px + chụp ảnh sáng & tối
    STATE.reset()
    STATE.on = True; STATE.cc = "JP"; STATE.chon = "XR"; STATE.ip = "203.0.113.88"; STATE.loai = "vpn"; STATE.ms = 85; STATE.trang = "dang"
    for vw, vh in [(360, 640), (390, 844), (768, 1024), (1366, 768)]:
        for th in ("light", "dark"):
            c_sz = new_ctx(vw, vh, "vi", th)
            pg = c_sz.new_page()
            pg.goto(f"{BASE}/play.html?test=1&id={UID}&api={BASE}&ws=ws://127.0.0.1:1/v2/stream&tool=vpn", wait_until="domcontentloaded")
            pg.wait_for_selector("#vpdlg:not([hidden])")
            pg.wait_for_selector("#vp-quick .vp-qb")
            pg.wait_for_timeout(200)
            ov = pg.evaluate("(() => { const el = document.querySelector('#vpdlg .in'); return { sw: el.scrollWidth, cw: el.clientWidth, docSw: document.documentElement.scrollWidth, docCw: document.documentElement.clientWidth }; })()")
            ck(f"Không tràn ngang ở {vw}×{vh} ({th})", ov["sw"] <= ov["cw"] + 1 and ov["docSw"] <= ov["docCw"] + 1, ov)
            qrects = pg.eval_on_selector_all("#vp-quick .vp-qb", "bs => bs.map(b => { const r = b.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), sw: b.scrollWidth, cw: b.clientWidth }; })")
            cat = pg.evaluate("""() => [...document.querySelectorAll("#vp-lists .vp-cn b")].filter(b => b.scrollWidth > b.clientWidth + 1 || b.scrollHeight > b.clientHeight + 2).map(b => b.textContent)""")
            ck(f"Tên nước không bị cắt ở {vw}×{vh} ({th})", not cat, cat)
            ck(f"2 nút chọn nhanh cùng 1 hàng, cao ≥ 48px, chữ không tràn ở {vw}×{vh} ({th})",
               len(qrects) == 2 and abs(qrects[0]["y"] - qrects[1]["y"]) <= 2
               and qrects[0]["h"] >= 48 and qrects[1]["h"] >= 48
               and qrects[0]["sw"] <= qrects[0]["cw"] + 1 and qrects[1]["sw"] <= qrects[1]["cw"] + 1,
               qrects)
            if vw in (360, 1366):
                shot(pg, f"vpn-180-{th}-{vw}.png")
                if vw == 360:
                    pg.evaluate("document.querySelector('#vpdlg .in').scrollTop = 360")
                    pg.wait_for_timeout(100)
                    shot(pg, f"vpn-180-{th}-360-mid.png")
                    pg.evaluate("const el = document.querySelector('#vpdlg .in'); el.scrollTop = el.scrollHeight")
                    pg.wait_for_timeout(100)
                    shot(pg, f"vpn-180-{th}-360-bot.png")
            c_sz.close()

    # --- G) web-3.104: chọn nước tự cuộn về đầu hộp (#vpdlg .in), blur #vp-q, giữ lỗi cuối (.vp-loi) sau khi toast tắt ---
    STATE.reset()
    c_g = new_ctx(390, 640, "vi", "dark")
    p_g = c_g.new_page()
    p_g.goto(f"{BASE}/play.html?test=1&id={UID}&api={BASE}&ws=ws://127.0.0.1:1/v2/stream&tool=vpn", wait_until="domcontentloaded")
    p_g.wait_for_selector("#vpdlg:not([hidden])")
    p_g.wait_for_selector("#vp-lists .vp-ct")
    p_g.wait_for_timeout(200)

    # 1) Cuộn hộp xuống cuối, focus ô tìm #vp-q rồi chọn 1 nước ở cuối danh sách (SE) -> blur #vp-q, hộp cuộn về đầu, thấy thẻ
    p_g.focus("#vp-q")
    p_g.evaluate("const el = document.querySelector('#vpdlg .in'); el.scrollTop = el.scrollHeight;")
    p_g.wait_for_timeout(100)
    st_before = p_g.evaluate("document.querySelector('#vpdlg .in').scrollTop")
    p_g.click('#vp-lists .vp-ct[data-cc="SE"]')
    p_g.wait_for_timeout(700)
    g1 = p_g.evaluate("""() => {
      const sc = document.querySelector('#vpdlg .in');
      const sr = sc.getBoundingClientRect(), cr = $('vp-card').getBoundingClientRect();
      return { top: sc.scrollTop, qFocused: document.activeElement === $('vp-q'), cardVis: cr.top >= sr.top - 2 && cr.bottom <= sr.bottom + 2, busy: VP.busy };
    }""")
    ck("Chọn nước ở cuối danh sách: blur #vp-q, cuộn #vpdlg .in về đầu và thấy thẻ #vp-card",
       st_before > 50 and g1["top"] <= 2 and not g1["qFocused"] and g1["cardVis"] and g1["busy"],
       (st_before, g1))
    p_g.wait_for_function("() => !VP.busy", timeout=10000)
    p_g.wait_for_timeout(200)
    ck("Sau khi nối xong nước cuối danh sách (SE): thẻ hiện đúng IP mới ở đầu hộp",
       "203.0.113." in p_g.locator("#vp-card").inner_text() and p_g.evaluate("document.querySelector('#vpdlg .in').scrollTop") <= 2)

    # 2) Chế độ prefers-reduced-motion: reduce -> nhảy thẳng scrollTop = 0 ngay lập tức
    p_g.emulate_media(reduced_motion="reduce")
    p_g.evaluate("const el = document.querySelector('#vpdlg .in'); el.scrollTop = el.scrollHeight;")
    p_g.click('#vp-lists .vp-ct[data-cc="AU"]')
    top_red = p_g.evaluate("document.querySelector('#vpdlg .in').scrollTop")
    ck("prefers-reduced-motion: reduce → nhảy thẳng về đầu (scrollTop === 0 ngay)", top_red == 0, top_red)
    p_g.wait_for_function("() => !VP.busy", timeout=10000)
    p_g.wait_for_timeout(200)

    # 3) Máy chủ giả trả lỗi -> dòng .vp-loi hiện trong #vp-card và VẪN CÒN sau khi toast tắt
    STATE.next_het_may = True
    p_g.click('#vp-lists .vp-ct[data-cc="TH"]')
    p_g.wait_for_function("() => !VP.busy", timeout=10000)
    p_g.wait_for_timeout(250)
    toast_err = p_g.locator("#toast-t").inner_text().strip()
    loi_el = p_g.locator("#vp-card .vp-loi")
    ck("Lỗi từ máy chủ: dòng .vp-loi hiện ngay ở cuối #vp-card với ⚠️ + đúng câu toast",
       loi_el.count() == 1 and loi_el.is_visible() and "⚠️" in loi_el.inner_text() and toast_err in loi_el.inner_text(),
       (toast_err, loi_el.inner_text() if loi_el.count() else None))
    p_g.wait_for_function("() => $('toast').hidden", timeout=10000)
    p_g.evaluate("vpLoad(true)")
    p_g.wait_for_timeout(250)
    ck("Sau khi toast tự tắt và poll lại: dòng .vp-loi vẫn còn trong #vp-card",
       p_g.locator("#toast").is_hidden() and loi_el.count() == 1 and loi_el.is_visible() and toast_err in loi_el.inner_text())

    # 4) Bắt đầu thao tác mới -> dòng .vp-loi biến mất ngay và không quay lại khi thành công
    p_g.click('#vp-lists .vp-ct[data-cc="JP"]')
    p_g.wait_for_timeout(150)
    ck("Bắt đầu thao tác mới: dòng .vp-loi biến mất ngay",
       p_g.locator("#vp-card .vp-loi").count() == 0 and p_g.evaluate("VP.loiCuoi === ''"))
    p_g.wait_for_function("() => !VP.busy", timeout=10000)
    p_g.wait_for_timeout(200)
    ck("Thao tác mới thành công: vẫn không còn .vp-loi",
       p_g.locator("#vp-card .vp-loi").count() == 0 and p_g.evaluate("VP.loiCuoi === ''"))

    # 5) Lỗi lại rồi đóng mở lại hộp -> không còn .vp-loi
    STATE.next_het_may = True
    p_g.click('#vp-lists .vp-ct[data-cc="TH"]')
    p_g.wait_for_function("() => !VP.busy", timeout=10000)
    p_g.wait_for_timeout(250)
    had_loi = p_g.locator("#vp-card .vp-loi").count() == 1
    p_g.click("#vp-close")
    p_g.wait_for_selector("#vpdlg[hidden]", state="attached")
    cleared_on_close = p_g.evaluate("VP.loiCuoi === ''")
    p_g.evaluate("openVpn()")
    p_g.wait_for_selector("#vpdlg:not([hidden])")
    p_g.wait_for_timeout(250)
    ck("Đóng rồi mở lại hộp: xoá VP.loiCuoi và không còn dòng .vp-loi",
       had_loi and cleared_on_close and p_g.locator("#vp-card .vp-loi").count() == 0 and p_g.evaluate("VP.loiCuoi === ''"),
       (had_loi, cleared_on_close, p_g.locator("#vp-card .vp-loi").count()))
    c_g.close()

    browser.close()

server.shutdown()
# --- #183: chữ khách nhìn thấy trên web không còn tên game (trừ bảng tra tên app khách tự cài, mã gói dịch vụ và chỗ tự đổi tên gói cũ) ---
for f in ("play.html", "index.html", "phone.html", "ios.html", "chplay.html", "play-app.js"):
    fp = os.path.join(SITE_DIR, f)
    if not os.path.isfile(fp):
        continue
    con = []
    for dong in open(fp, encoding="utf-8").read().split("\n"):
        for m in re.finditer(r"(?<![A-Za-z./_-])Roblox", dong):
            quanh = dong[max(0, m.start() - 30):m.end() + 30]
            if '"com.roblox.client": "Roblox"' in quanh or 'tên cũ "Blue Roblox"' in quanh:
                continue
            con.append(quanh.strip())
    ck(f"#183: {f} không còn chữ Roblox cho khách thấy", not con, con[:3])

print(f"\n== {PASS} đạt · {FAIL} hỏng")
sys.exit(0 if FAIL == 0 else 1)
