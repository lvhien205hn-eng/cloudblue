# -*- coding: utf-8 -*-
"""02/01r7 · #180 — Kiểm thử phần Python cho « IP tốt nhất » (XR của cbvpn = XT gửi cho web / app), « Ngẫu nhiên » (XA), cbvpn luôn bật sẵn và chia sẻ danh sách giữa các máy chủ.
Chạy ngoại tuyến (Linux lẫn Windows): python -X utf8 .github/win-check/test_0201r7_vpn_nhieu.py"""
import gzip
import http.server
import importlib.util
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import types
import urllib.error
import urllib.parse
import urllib.request

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))
sys.path.insert(0, os.path.join(ROOT, "winpc", "agent"))

OK = [0, 0]
BAD = []


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        BAD.append(name)
        print("  ✗", name, "→", str(extra)[:500], flush=True)


def load_mod(name, relpath):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, relpath))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---------- Máy chủ HTTP giả làm cbvpn.exe ----------
class FakeCbvpn:
    def __init__(self, khoa, old_mode=False):
        self.khoa = khoa
        self.ver = "02.01b"
        self.alive = True
        self.old_mode = old_mode
        self.mays = {}
        self.calls = []
        self.gop_bodies = []
        self.ds_calls = 0
        self.ds_payload = {
            "ok": True,
            "v": 1,
            "t": int(time.time()),
            "may": [
                ["198.51.100.1", 443, 0, "TH", "TH", "198.51.100.1", 40, 90, int(time.time()), int(time.time()), 1, int(time.time())],
                ["198.51.100.2", 1194, 1, "JP", "JP", "198.51.100.2", 60, 75, int(time.time()), int(time.time()), 1, int(time.time())],
            ],
        }
        self.nuoc = [
            {"cc": "TH", "loai": "nhanh", "vpn": 15, "tor": 2, "ms": 92, "mbps": 45, "rbx": 1},
            {"cc": "JP", "loai": "nhanh", "vpn": 30, "tor": 5, "ms": 75, "mbps": 60, "rbx": 1},
            {"cc": "DE", "loai": "nhanh", "vpn": 12, "tor": 80, "ms": 150, "mbps": 35, "rbx": 0},
        ]
        self.tong = 548
        self.chon_nhanh = ["XR", "XA"]
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, obj):
                b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def _auth(self):
                if not outer.alive:
                    self.connection.close()
                    return False
                if self.headers.get("X-Khoa") != outer.khoa:
                    self._send(403, {"ok": False, "ma": "sai_mk", "loi": "Sai khoá."})
                    return False
                return True

            def do_GET(self):
                if not self._auth():
                    return
                u = urllib.parse.urlparse(self.path)
                q = urllib.parse.parse_qs(u.query)
                outer.calls.append(("GET", u.path, q))
                if u.path == "/tt":
                    self._send(200, {"ok": True, "ver": outer.ver, "chay": 10, "may": len(outer.mays)})
                elif u.path == "/nuoc":
                    if outer.old_mode:
                        self._send(200, {"ok": True, "t": int(time.time()), "nuoc": outer.nuoc})
                    else:
                        self._send(200, {
                            "ok": True, "t": int(time.time()),
                            "nuoc": outer.nuoc, "tong": outer.tong, "chon": list(outer.chon_nhanh),
                        })
                elif u.path == "/may":
                    ten = (q.get("ten") or [""])[0]
                    m = outer.mays.get(ten)
                    self._send(200, {"ok": True, "may": dict(m) if m else {"on": False, "trang": "tat"}})
                elif u.path == "/ds":
                    outer.ds_calls += 1
                    self._send(200, outer.ds_payload)
                else:
                    self._send(404, {"ok": False, "ma": "sai_yc"})

            def do_POST(self):
                if not self._auth():
                    return
                ln = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(ln) if ln else b"{}"
                b = json.loads(raw.decode("utf-8")) if raw else {}
                outer.calls.append(("POST", self.path, b))
                if self.path == "/dat":
                    cc = str(b.get("cc") or "").upper()
                    ten = b["may"]
                    if cc == "XR":
                        m = {
                            "ten": ten, "on": True, "cc": "TH", "chon": "XR",
                            "ip": "198.51.100.77", "loai": "vpn", "ms": 92, "mbps": 45,
                            "tu": int(time.time()), "trang": "dang", "loi": "",
                            "xoay": b.get("xoay", "giu"), "phut": int(b.get("phut", 30)),
                            "ngat": bool(b.get("ngat")), "ke": 0, "dem": 1,
                        }
                    elif cc == "XA":
                        m = {
                            "ten": ten, "on": True, "cc": "DE", "chon": "XA",
                            "ip": "198.51.100.88", "loai": "vpn", "ms": 150, "mbps": 35,
                            "tu": int(time.time()), "trang": "dang", "loi": "",
                            "xoay": b.get("xoay", "giu"), "phut": int(b.get("phut", 30)),
                            "ngat": bool(b.get("ngat")), "ke": 0, "dem": 1,
                        }
                    else:
                        m = {
                            "ten": ten, "on": True, "cc": cc,
                            "ip": "198.51.100.99", "loai": "vpn", "ms": 75, "mbps": 60,
                            "tu": int(time.time()), "trang": "dang", "loi": "",
                            "xoay": b.get("xoay", "giu"), "phut": int(b.get("phut", 30)),
                            "ngat": bool(b.get("ngat")), "ke": 0, "dem": 1,
                        }
                    outer.mays[ten] = m
                    self._send(200, {"ok": True, "may": m})
                elif self.path == "/gop":
                    outer.gop_bodies.append(b)
                    them = len(b.get("may") or [])
                    self._send(200, {"ok": True, "them": them, "tong": 100 + them})
                elif self.path == "/bo":
                    outer.mays.pop(b.get("may"), None)
                    self._send(200, {"ok": True})
                else:
                    self._send(404, {"ok": False})

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


# ---------- Máy chủ HTTP giả làm máy chủ bạn (/cpapi/vpnds) ----------
class FakePeer:
    def __init__(self, mode="ok", khoa="", rows=None, use_gzip=True):
        self.mode = mode
        self.khoa = khoa
        self.rows = rows if rows is not None else [["203.0.113.5", 443, 0, "JP", "JP", "203.0.113.5", 50, 70, 1, 1, 1, 1]]
        self.use_gzip = use_gzip
        self.hits = 0
        self.seen_headers = []
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                outer.hits += 1
                outer.seen_headers.append(dict(self.headers.items()))
                if outer.mode == "garbage":
                    b = b"<<<NOT-JSON-GARBAGE>>>"
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                    return
                if outer.mode == "err500":
                    b = b'{"error":"fail"}'
                    self.send_response(500)
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                    return
                if outer.mode == "huge":
                    b = b"A" * (2 * 1024 * 1024 + 4096)
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                    return
                if outer.mode == "huge_gz":
                    raw = b'{"ok":true,"v":1,"may":[' + (b'"' + b"B" * 1024 + b'",') * 2200 + b'""]}'
                    b = gzip.compress(raw)
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Encoding", "gzip")
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                    return
                import cbvpnctl as _vc
                if outer.khoa and not _vc.kiem_vpnds(outer.khoa, self.headers.get("X-Cb-T") or "", self.headers.get("X-Cb-K") or ""):
                    b = json.dumps({"error": "Không được phép."}).encode("utf-8")
                    self.send_response(403)
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                    return
                payload = json.dumps({"ok": True, "v": 1, "t": int(time.time()), "may": outer.rows}, separators=(",", ":")).encode("utf-8")
                want_gz = outer.use_gzip and "gzip" in (self.headers.get("Accept-Encoding") or "").lower()
                body = gzip.compress(payload) if want_gz else payload
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                if want_gz:
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def main():
    home = tempfile.mkdtemp(prefix="cb_vpn180_test_")
    secret_key = "SUPER_SECRET_SUPABASE_KEY_DO_NOT_LEAK_987654321"
    orig_env_luon = os.environ.pop("VPN_LUON", None)
    peers_to_close = []
    fake = None
    fake_old = None
    cp_srv = None
    try:
        os.environ["HOME"] = home
        os.environ["USERPROFILE"] = home
        os.environ["CB_HOME"] = home
        os.makedirs(os.path.join(home, "redroid"), exist_ok=True)
        os.makedirs(os.path.join(home, "logs"), exist_ok=True)
        with open(os.path.join(home, "cloudphone.conf"), "w", encoding="utf-8") as f:
            f.write(f"SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY={secret_key}\nPUBLIC_BASE=https://phone23.cloudblue.vn\nNODE_ID=win23\n")

        import cbvpnctl
        cbvpnctl.WIN = True
        khoa = "K" * 40
        fake = FakeCbvpn(khoa, old_mode=False)
        os.makedirs(os.path.join(home, "vpn"), exist_ok=True)
        with open(os.path.join(home, "vpn", "conf.json"), "w", encoding="utf-8") as f:
            json.dump({"khoa": khoa, "api": f"127.0.0.1:{fake.port}", "socks": ["127.0.0.1:12099"]}, f)

        # ---- 1. Tên nước, ten_chon, cau_loi XR/XA ----
        print("1. Tên nước, ten_chon và câu lỗi XR / XA", flush=True)
        thieu = [c for c in (
            "XR", "XA", "EE", "AE", "AZ", "SC", "VG", "BA", "GD", "UZ", "PY", "KG",
            "SI", "PE", "CR", "EC", "GE", "AM", "NP", "LK", "MN", "JO", "QA", "KW",
            "BY", "CY", "MT", "NG", "KE", "MA", "TN"
        ) if c not in cbvpnctl._TEN_NUOC]
        ck("_TEN_NUOC đủ XR, XA và 29 nước bổ sung", not thieu and cbvpnctl.ten_nuoc("XR") == "tốt nhất" and cbvpnctl.ten_nuoc("XA") == "ngẫu nhiên", thieu)
        ck("ten_chon dùng nước thật may['cc'] khi có", cbvpnctl.ten_chon({"cc": "TH", "chon": "XR"}, "XR") == "Thái Lan")
        ck("ten_chon lùi về ten_nuoc(cc) khi may không có cc", cbvpnctl.ten_chon({}, "XR") == "tốt nhất" and cbvpnctl.ten_chon(None, "XA") == "ngẫu nhiên")
        ck("cau_loi XR đúng câu tiếng Việt",
           cbvpnctl.cau_loi({"ok": False, "ma": "het_may"}, cc="XR") == "Chưa tìm được IP phù hợp, thử lại sau ít phút.")
        ck("cau_loi XA đúng câu tiếng Việt",
           cbvpnctl.cau_loi({"ok": False, "ma": "qua_gio"}, cc="XA") == "Chưa nối được, thử lại giúp mình.")

        # ---- 2. Chữ ký HMAC ky_vpnds / kiem_vpnds ----
        print("2. Chữ ký HMAC /cpapi/vpnds (đúng / sai / lệch giờ / phát lại sau 5 phút)", flush=True)
        t0 = 1770000000
        sig_ok = cbvpnctl.ky_vpnds(secret_key, t0)
        ck("chữ ký đúng trong hạn được chấp nhận", cbvpnctl.kiem_vpnds(secret_key, t0, sig_ok, now=t0 + 120) is True)
        ck("chữ ký sai bị từ chối", cbvpnctl.kiem_vpnds(secret_key, t0, "0" * 64, now=t0) is False)
        ck("sai khoá bí mật bị từ chối", cbvpnctl.kiem_vpnds("wrong-key", t0, sig_ok, now=t0) is False)
        ck("lệch giờ về tương lai > 300 giây bị từ chối", cbvpnctl.kiem_vpnds(secret_key, t0 + 301, cbvpnctl.ky_vpnds(secret_key, t0 + 301), now=t0) is False)
        ck("phát lại sau 5 phút (301 giây) bị từ chối", cbvpnctl.kiem_vpnds(secret_key, t0, sig_ok, now=t0 + 301) is False)
        ck("không có khoá hoặc chữ ký rỗng bị từ chối", not cbvpnctl.kiem_vpnds("", t0, sig_ok, now=t0) and not cbvpnctl.kiem_vpnds(secret_key, "abc", sig_ok, now=t0))

        # ---- 3. _ensure_conf & VPN_LUON ----
        print("3. _ensure_conf & canh() với VPN_LUON, RAM < 700 MB và giãn sau 3 lần hỏng", flush=True)
        cf_home = tempfile.mkdtemp(prefix="cb_vpn180_cf_")
        try:
            c_def = cbvpnctl._ensure_conf(cf_home)
            ck("_ensure_conf mặc định luon=True, nghi_phut=0", c_def.get("luon") is True and c_def.get("nghi_phut") == 0, c_def)
            with open(os.path.join(cf_home, "cloudphone.conf"), "w", encoding="utf-8") as f:
                f.write("VPN_LUON=0\n")
            c_off = cbvpnctl._ensure_conf(cf_home)
            ck("_ensure_conf khi cloudphone.conf VPN_LUON=0 -> luon=False, nghi_phut=30", c_off.get("luon") is False and c_off.get("nghi_phut") == 30, c_off)
            os.remove(os.path.join(cf_home, "cloudphone.conf"))
            os.environ["VPN_LUON"] = "0"
            c_env = cbvpnctl._ensure_conf(cf_home)
            os.environ.pop("VPN_LUON", None)
            ck("_ensure_conf khi biến môi trường VPN_LUON=0 -> luon=False, nghi_phut=30", c_env.get("luon") is False and c_env.get("nghi_phut") == 30, c_env)
        finally:
            shutil.rmtree(cf_home, ignore_errors=True)

        # Kiểm canh()
        canh_home = tempfile.mkdtemp(prefix="cb_vpn180_canh_")
        orig_goi = cbvpnctl.goi
        orig_ss = cbvpnctl.san_sang
        orig_ram = cbvpnctl._ram_trong_mb
        orig_dbf = cbvpnctl._dam_bao_file
        try:
            ss_calls = []
            ss_ret = [(False, "fail")]
            cbvpnctl.goi = lambda h, m, p, b=None, timeout=50: {"ok": False, "ma": "tat"}
            cbvpnctl.san_sang = lambda h, lan_ip=None, cho=60: (ss_calls.append((h, lan_ip)), ss_ret[0])[1]
            cbvpnctl._dam_bao_file = lambda h, **k: (True, "")
            cbvpnctl._ram_trong_mb = lambda: 4096.0

            # Mặc định VPN_LUON=1: can=False vẫn bật sẵn
            cbvpnctl._canh_st.clear()
            ss_calls.clear()
            cbvpnctl.canh(canh_home, False)
            ck("canh() giữ chạy khi VPN_LUON mặc định (kể cả can=False)", len(ss_calls) == 1, ss_calls)

            # VPN_LUON=0 và can=False: KHÔNG bật sẵn
            cbvpnctl._canh_st.clear()
            ss_calls.clear()
            os.environ["VPN_LUON"] = "0"
            cbvpnctl.canh(canh_home, False)
            os.environ.pop("VPN_LUON", None)
            ck("canh() không bật khi VPN_LUON=0 và không máy nào bật", len(ss_calls) == 0, ss_calls)

            # RAM trống < 700 MB và can=False: không bật sẵn; can=True: vẫn bật
            cbvpnctl._canh_st.clear()
            ss_calls.clear()
            cbvpnctl._ram_trong_mb = lambda: 512.0
            cbvpnctl.canh(canh_home, False)
            ck("canh() RAM trống < 700 MB và can=False -> không bật sẵn", len(ss_calls) == 0, ss_calls)
            cbvpnctl.canh(canh_home, True)
            ck("canh() RAM trống < 700 MB nhưng can=True -> vẫn bật", len(ss_calls) == 1, ss_calls)

            # Hỏng 3 lần trong 10 phút -> giãn 10 phút (lần 4 bị bỏ qua), hết 10 phút thử lại
            cbvpnctl._canh_st.clear()
            ss_calls.clear()
            cbvpnctl._ram_trong_mb = lambda: 4096.0
            cbvpnctl.canh(canh_home, False)
            cbvpnctl.canh(canh_home, False)
            cbvpnctl.canh(canh_home, False)
            cbvpnctl.canh(canh_home, False)
            cbvpnctl.canh(canh_home, False)
            ck("canh() hỏng 3 lần liên tiếp -> giãn 10 phút, lần 4 & 5 không đập tiếp", len(ss_calls) == 3, ss_calls)
            hk_c = os.path.abspath(canh_home)
            cbvpnctl._canh_st[hk_c]["gian_den"] = time.time() - 1
            cbvpnctl._canh_st[hk_c]["su_co"] = [time.time() - 700] * 3
            cbvpnctl.canh(canh_home, False)
            ck("canh() hết hạn giãn 10 phút -> thử lại được", len(ss_calls) == 4, ss_calls)
        finally:
            cbvpnctl.goi = orig_goi
            cbvpnctl.san_sang = orig_ss
            cbvpnctl._ram_trong_mb = orig_ram
            cbvpnctl._dam_bao_file = orig_dbf
            cbvpnctl._canh_st.clear()
            os.environ.pop("VPN_LUON", None)
            shutil.rmtree(canh_home, ignore_errors=True)

        # ---- 4. trang() với cbvpn mới, cbvpn cũ, và cbvpn chưa chạy ----
        print("4. trang() với cbvpn mới, bản cũ và khi chưa chạy", flush=True)
        fake.mays["cp_xr"] = {
            "ten": "cp_xr", "on": True, "cc": "TH", "chon": "XR",
            "ip": "198.51.100.77", "loai": "vpn", "ms": 92, "mbps": 45,
            "tu": int(time.time()), "trang": "dang", "loi": "",
            "xoay": "giu", "phut": 30, "ngat": False, "ke": 0,
        }
        tr_new = cbvpnctl.trang(home, "cp_xr", nuoc=True)
        ck("trang() bản mới trả tong, chon_nhanh, chon=XT và cc=TH",
           tr_new.get("cc") == "TH" and tr_new.get("chon") == "XT"
           and tr_new.get("tong") == 548 and tr_new.get("chon_nhanh") == ["XT", "XA"], tr_new)

        fake_old = FakeCbvpn(khoa, old_mode=True)
        old_home = tempfile.mkdtemp(prefix="cb_vpn180_old_")
        try:
            os.makedirs(os.path.join(old_home, "vpn"), exist_ok=True)
            with open(os.path.join(old_home, "vpn", "conf.json"), "w", encoding="utf-8") as f:
                json.dump({"khoa": khoa, "api": f"127.0.0.1:{fake_old.port}"}, f)
            tr_old = cbvpnctl.trang(old_home, "cp_1", nuoc=True)
            ck("trang() bản cũ không có chon/tong -> chon_nhanh=[] và tong=0",
               tr_old.get("chon_nhanh") == [] and tr_old.get("tong") == 0 and "chon" not in tr_old, tr_old)
        finally:
            fake_old.close()
            fake_old = None
            shutil.rmtree(old_home, ignore_errors=True)

        # Khi cbvpn chưa chạy mà máy có lưu cc đặc biệt (XR)
        fake.alive = False
        tr_off = cbvpnctl.trang(home, "cp_xr", luu={"cc": "XR", "xoay": "phien", "phut": 20, "ngat": True}, nuoc=True)
        fake.alive = True
        ck("trang() khi cbvpn tắt + lưu XR -> cc='', chon='XT', vẫn có danh sách đã nhớ (02/01r8 · #184)",
           tr_off.get("on") is True and tr_off.get("cc") == "" and tr_off.get("chon") == "XT"
           and tr_off.get("tong") == 548 and tr_off.get("chon_nhanh") == ["XT", "XA"] and tr_off.get("nuoc"), tr_off)

        # ---- 5. cpapi.py: /cpapi/vpnds (403, 200, gzip, cache, 503, không lộ KEY) & act=='vpn' ----
        print("5. cpapi.py /cpapi/vpnds và act=='vpn' (XR / XA)", flush=True)
        pj = os.path.join(home, "redroid", "phones.json")
        with open(pj, "w", encoding="utf-8") as f:
            json.dump({"phones": [{"name": "cp_xr", "port": 16384, "vpn": {"cc": "XR", "xoay": "giu", "phut": 30, "ngat": False, "mk": "M" * 24}}]}, f)

        cp = load_mod("cpapi_180_test", "cpapi.py")
        cp.HOME = home
        cp.PHONES_FILE = pj
        cp._lph = {"key": None, "v": None}
        cp.cbvpnctl = cbvpnctl
        cp_logs = []
        cp.log = lambda *a: cp_logs.append(" ".join(str(x) for x in a))

        OWNER = "33333333-3333-4333-8333-333333333333"
        CLOUD_ID = "aaaaaaaa-0000-4000-8000-000000000010"
        cp.sb_get = lambda path, token=None: (
            [{"data": {}}] if path.startswith("/rest/v1/settings?id=eq.1") else
            [{"id": CLOUD_ID, "user_id": OWNER, "name": "Máy XR", "ram": 4, "cpu": 4, "status": "active",
              "node": "win23", "container": "cp_xr", "port": 16384, "locked": False, "real_device": None}]
            if CLOUD_ID in path else []
        )
        cp.share_users = lambda pid: set()
        cp.maint = lambda: {"maint": False}
        cp.is_locked = lambda p: False
        cp.whoami = lambda tok: {"uid": OWNER, "admin": False} if tok == "tok-owner" else None

        cp_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cp.H)
        cp_port = cp_srv.server_address[1]
        threading.Thread(target=cp_srv.serve_forever, daemon=True).start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def raw_req(method, path, headers=None, body=None):
            url = f"http://127.0.0.1:{cp_port}{path}"
            hdr = dict(headers or {})
            data = None
            if body is not None:
                data = json.dumps(body).encode("utf-8")
                hdr["Content-Type"] = "application/json"
            req = urllib.request.Request(url, data=data, headers=hdr, method=method)
            try:
                with opener.open(req, timeout=10) as r:
                    return r.status, dict(r.headers.items()), r.read()
            except urllib.error.HTTPError as e:
                return e.code, dict(e.headers.items()), e.read()

        # /cpapi/vpnds không chữ ký / chữ ký sai -> 403
        st_no, h_no, b_no = raw_req("GET", "/cpapi/vpnds")
        st_bad, h_bad, b_bad = raw_req("GET", "/cpapi/vpnds", {"X-Cb-T": str(int(time.time())), "X-Cb-K": "deadbeef"})
        ck("/cpapi/vpnds thiếu / sai chữ ký -> 403 Không được phép",
           st_no == 403 and st_bad == 403 and json.loads(b_bad.decode("utf-8")) == {"error": "Không được phép."}, (st_no, st_bad, b_bad))

        # /cpapi/vpnds chữ ký đúng + gzip + cache 60 giây
        cp._vpnds_cache["t"] = 0.0
        cp._vpnds_cache["raw"] = None
        fake.ds_calls = 0
        now_s = int(time.time())
        sig_now = cbvpnctl.ky_vpnds(secret_key, now_s)
        st_gz, h_gz, b_gz = raw_req("GET", "/cpapi/vpnds", {"X-Cb-T": str(now_s), "X-Cb-K": sig_now, "Accept-Encoding": "gzip"})
        dec_gz = json.loads(gzip.decompress(b_gz).decode("utf-8")) if st_gz == 200 else {}
        st_pl, h_pl, b_pl = raw_req("GET", "/cpapi/vpnds", {"X-Cb-T": str(now_s), "X-Cb-K": sig_now})
        dec_pl = json.loads(b_pl.decode("utf-8")) if st_pl == 200 else {}
        ck("/cpapi/vpnds chữ ký đúng -> 200 gzip + không gzip, đệm 60 giây (chỉ gọi /ds 1 lần)",
           st_gz == 200 and h_gz.get("Content-Encoding") == "gzip" and len(dec_gz.get("may") or []) == 2
           and st_pl == 200 and "Content-Encoding" not in h_pl and dec_pl == dec_gz and fake.ds_calls == 1,
           (st_gz, st_pl, fake.ds_calls))

        # /cpapi/vpnds khi cbvpn tắt -> 503
        cp._vpnds_cache["t"] = 0.0
        cp._vpnds_cache["raw"] = None
        fake.alive = False
        st_503, h_503, b_503 = raw_req("GET", "/cpapi/vpnds", {"X-Cb-T": str(now_s), "X-Cb-K": sig_now})
        fake.alive = True
        ck("/cpapi/vpnds khi cbvpn chưa chạy -> 503", st_503 == 503, (st_503, b_503))

        # Khoá bí mật không bao giờ lộ trong phản hồi hay nhật ký
        all_blobs = b"".join([b_no, b_bad, b_gz, gzip.decompress(b_gz), b_pl, b_503]).decode("utf-8", "replace")
        all_hdrs = json.dumps([h_no, h_bad, h_gz, h_pl, h_503])
        all_logs = "\n".join(cp_logs)
        ck("khoá bí mật KHÔNG xuất hiện trong phản hồi, đầu mục hay nhật ký",
           secret_key not in all_blobs and secret_key not in all_hdrs and secret_key not in all_logs)

        # GET /cpapi/<id>/vpn trả tong, chon_nhanh, chon (khi chạy và khi tắt)
        st_v1, _, b_v1 = raw_req("GET", f"/cpapi/{CLOUD_ID}/vpn", {"Authorization": "Bearer tok-owner"})
        j_v1 = json.loads(b_v1.decode("utf-8"))
        ck("GET /cpapi/<id>/vpn trả tong, chon_nhanh, chon khi cbvpn chạy",
           st_v1 == 200 and j_v1.get("tong") == 548 and j_v1.get("chon_nhanh") == ["XT", "XA"]
           and j_v1.get("chon") == "XT" and j_v1.get("cc") == "TH", j_v1)

        fake.alive = False
        orig_ss_cp = cbvpnctl.san_sang
        cbvpnctl.san_sang = lambda h, lan_ip=None, cho=60: (False, "")
        cp._vpn_boot_t[0] = 0.0
        st_v2, _, b_v2 = raw_req("GET", f"/cpapi/{CLOUD_ID}/vpn", {"Authorization": "Bearer tok-owner"})
        cbvpnctl.san_sang = orig_ss_cp
        fake.alive = True
        j_v2 = json.loads(b_v2.decode("utf-8"))
        ck("GET /cpapi/<id>/vpn khi cbvpn tắt + lưu XR -> cc='', chon='XT', vẫn có danh sách đã nhớ",
           st_v2 == 200 and j_v2.get("on") is True and j_v2.get("cc") == "" and j_v2.get("chon") == "XT"
           and j_v2.get("tong") == 548 and j_v2.get("chon_nhanh") == ["XT", "XA"] and j_v2.get("nuoc"), j_v2)

        # POST /cpapi/<id>/vpn dat XR & XA -> câu báo đang nối đúng
        msgs_seen = {}
        orig_run_job = cp.run_job
        orig_sub_run = cp.subprocess.run
        def sync_run_job(jid, fn):
            def fake_sub(*a, **kw):
                msgs_seen[jid] = cp.JOBS[jid]["msg"]
                return types.SimpleNamespace(returncode=0, stdout="VPN_OK Đã đổi sang IP Thái Lan · 92 ms\n", stderr="")
            cp.subprocess.run = fake_sub
            try:
                fn(jid)
            finally:
                cp.subprocess.run = orig_sub_run
        cp.run_job = sync_run_job
        st_xr, _, b_xr = raw_req("POST", f"/cpapi/{CLOUD_ID}/vpn", {"Authorization": "Bearer tok-owner"}, {"do": "dat", "cc": "XR"})
        jid_xr = json.loads(b_xr.decode("utf-8")).get("job")
        st_xa, _, b_xa = raw_req("POST", f"/cpapi/{CLOUD_ID}/vpn", {"Authorization": "Bearer tok-owner"}, {"do": "dat", "cc": "XA"})
        jid_xa = json.loads(b_xa.decode("utf-8")).get("job")
        cp.run_job = orig_run_job
        ck("POST dat XR báo đúng câu đang tìm IP tốt nhất",
           st_xr == 200 and msgs_seen.get(jid_xr) == "Đang tìm IP tốt nhất (~5–30 giây)…", (st_xr, msgs_seen.get(jid_xr)))
        ck("POST dat XA báo đúng câu đang nối ngẫu nhiên",
           st_xa == 200 and msgs_seen.get(jid_xa) == "Đang nối một nước ngẫu nhiên (~5–30 giây)…", (st_xa, msgs_seen.get(jid_xa)))

        # ---- 6. chia_se() và ban_tu_nodes() và chia_se_tu_dong() ----
        print("6. chia_se() (4 máy lần đầu / 2 máy lần sau, bỏ chính mình, nuốt mọi lỗi)", flush=True)
        ban_list = cbvpnctl.ban_tu_nodes([
            {"id": "win23"}, {"id": "win4"}, {"id": "real12"}, {"id": "main-no-num"}, {"id": "win4"},
        ], minh="win23")
        ck("ban_tu_nodes đổi win4/real12 -> phone*.cloudblue.vn, bỏ tên không có số và bỏ chính mình",
           ban_list == ["https://phone4.cloudblue.vn", "https://phone12.cloudblue.vn"], ban_list)

        # Tạo 6 máy chủ bạn tốt + 1 chính mình
        good_peers = [FakePeer("ok", khoa=secret_key, rows=[[f"203.0.113.{i}", 443, 0, "JP", "JP", f"203.0.113.{i}", 50, 70, 1, 1, 1, 1]]) for i in range(6)]
        self_peer = FakePeer("ok", khoa=secret_key)
        peers_to_close.extend(good_peers + [self_peer])

        cbvpnctl._chia_se_lan.clear()
        fake.gop_bodies.clear()
        urls_all = [p.url for p in good_peers] + [self_peer.url]
        n1 = cbvpnctl.chia_se(home, secret_key, urls_all, minh=self_peer.url)
        hits1 = sum(p.hits for p in good_peers)
        ck("chia_se lần đầu chọn đúng 4 máy, bỏ chính mình và gộp thành công",
           hits1 == 4 and self_peer.hits == 0 and n1 == 4 and len(fake.gop_bodies) == 4, (hits1, self_peer.hits, n1))

        for p in good_peers:
            p.hits = 0
        n2 = cbvpnctl.chia_se(home, secret_key, urls_all, minh=self_peer.url)
        hits2 = sum(p.hits for p in good_peers)
        ck("chia_se lần sau chọn đúng 2 máy và bỏ chính mình",
           hits2 == 2 and self_peer.hits == 0 and n2 == 2, (hits2, self_peer.hits, n2))

        # Bảo đảm đầu mục gửi tới máy bạn KHÔNG chứa khoá bí mật thô
        all_peer_hdrs = json.dumps([p.seen_headers for p in good_peers])
        ck("chia_se không gửi khoá bí mật trong header", secret_key not in all_peer_hdrs)

        # Máy bạn chết / trả rác / 500 / thân > 2 MB (thô & gzip) -> nuốt lỗi êm
        dead_s = socket.socket()
        dead_s.bind(("127.0.0.1", 0))
        dead_port = dead_s.getsockname()[1]
        dead_s.close()
        p_garb = FakePeer("garbage")
        p_500 = FakePeer("err500")
        p_huge = FakePeer("huge")
        p_hgz = FakePeer("huge_gz")
        peers_to_close.extend([p_garb, p_500, p_huge, p_hgz])

        bad_home = tempfile.mkdtemp(prefix="cb_vpn180_bad_")
        try:
            os.makedirs(os.path.join(bad_home, "vpn"), exist_ok=True)
            with open(os.path.join(bad_home, "vpn", "conf.json"), "w", encoding="utf-8") as f:
                json.dump({"khoa": khoa, "api": f"127.0.0.1:{fake.port}"}, f)
            fake.gop_bodies.clear()
            n_bad = cbvpnctl.chia_se(
                bad_home, secret_key,
                [f"http://127.0.0.1:{dead_port}", p_garb.url, p_500.url, p_huge.url, p_hgz.url],
                minh="win23",
            )
            ck("chia_se nuốt lỗi khi máy bạn chết / trả rác / 500 / thân > 2 MB (thô + gzip)",
               n_bad == 0 and len(fake.gop_bodies) == 0, (n_bad, len(fake.gop_bodies)))
        finally:
            shutil.rmtree(bad_home, ignore_errors=True)

        # chia_se_tu_dong: đợi 90 giây đầu và tránh chạy 2 lần qua chia_se.json
        cbvpnctl._chia_se_mo_t.clear()
        cbvpnctl._chia_se_lan.clear()
        cs_fp = os.path.join(home, "vpn", "chia_se.json")
        if os.path.exists(cs_fp):
            os.remove(cs_fp)
        for p in good_peers:
            p.hits = 0
        base_t = 1770001000.0
        r_a = cbvpnctl.chia_se_tu_dong(home, secret_key, lambda: [good_peers[0].url], "win23", bat=True, now=base_t)
        r_b = cbvpnctl.chia_se_tu_dong(home, secret_key, lambda: [good_peers[0].url], "win23", bat=True, now=base_t + 60)
        r_c = cbvpnctl.chia_se_tu_dong(home, secret_key, lambda: [good_peers[0].url], "win23", bat=True, now=base_t + 95)
        r_d = cbvpnctl.chia_se_tu_dong(home, secret_key, lambda: [good_peers[0].url], "win23", bat=True, now=base_t + 120)
        ck("chia_se_tu_dong đợi 90 giây đầu rồi ghi chia_se.json để không chạy trùng",
           r_a == 0 and r_b == 0 and r_c == 1 and r_d == 0 and good_peers[0].hits == 1 and os.path.isfile(cs_fp),
           (r_a, r_b, r_c, r_d, good_peers[0].hits))

        # ---- 7. phonectl.py cmd_vpn dat XR / XA lưu đúng và in nước thật ----
        print("7. phonectl.py cmd_vpn dat XR / XA", flush=True)
        with open(pj, "w", encoding="utf-8") as f:
            json.dump({"phones": [{"name": "cp_1", "port": 16384}]}, f)
        pc = load_mod("phonectl_180_test", "windows/phonectl.py")
        pc.HOME = home
        pc.STATE = pj
        pc._need = lambda name: (lambda st: (st, pc.rec(name, st)))(pc.load())
        pc.is_running = lambda name, p=None, v=None: True
        pc._px_apply = lambda p, quiet=False: (True, "ok", {"mode": "proxy", "alive": True})
        orig_ss_pc = cbvpnctl.san_sang
        cbvpnctl.san_sang = lambda h, lan_ip=None, cho=60: (True, "")

        def run_cmd(fn, args_ns, stdin_text=""):
            buf_out = io.StringIO()
            old_out, old_in = sys.stdout, sys.stdin
            sys.stdout = buf_out
            sys.stdin = types.SimpleNamespace(buffer=io.BytesIO(stdin_text.encode("utf-8")))
            code = 0
            try:
                fn(args_ns)
            except SystemExit as e:
                code = int(e.code or 0)
            finally:
                sys.stdout, sys.stdin = old_out, old_in
            return code, buf_out.getvalue().strip()

        rc_xr, out_xr = run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                                json.dumps({"do": "dat", "cc": "XR", "xoay": "giu", "phut": 30, "ngat": False}) + "\n")
        st_xr_p = pc.load()["phones"][0]
        ck("cmd_vpn dat XR lưu p['vpn']['cc']=='XR' và in nước thật",
           rc_xr == 0 and (st_xr_p.get("vpn") or {}).get("cc") == "XR"
           and out_xr == "VPN_OK Đã đổi sang IP Thái Lan · 92 ms", (rc_xr, out_xr, st_xr_p))

        rc_xa, out_xa = run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                                json.dumps({"do": "dat", "cc": "XA", "xoay": "giu", "phut": 30, "ngat": False}) + "\n")
        st_xa_p = pc.load()["phones"][0]
        ck("cmd_vpn dat XA lưu p['vpn']['cc']=='XA' và in nước thật (Đức)",
           rc_xa == 0 and (st_xa_p.get("vpn") or {}).get("cc") == "XA"
           and out_xa == "VPN_OK Đã đổi sang IP Đức · 150 ms", (rc_xa, out_xa, st_xa_p))
        cbvpnctl.san_sang = orig_ss_pc

        # ---- 8. winpc/agent/pcvpn.py: XR / XA, tong, chon_nhanh, chon, câu lỗi ----
        print("8. winpc/agent/pcvpn.py (XR / XA, tong, chon_nhanh, chon)", flush=True)
        import pcvpn
        vps_home = tempfile.mkdtemp(prefix="cb_vpn180_vps_")
        try:
            vp = pcvpn.PcVpn(vps_home)
            vp._khoa = khoa
            vp.api_port = fake.port
            vp.bat = lambda: (True, "")
            pcvpn._write_json_atomic(vp._p("card.json"), {"bat": True, "ip": "192.0.2.10", "t": int(time.time()), "pid": 99999})
            rd_xr = vp.xu_ly({"do": "vpn", "v": "dat", "cc": "XR", "xoay": "giu", "phut": 15, "ngat": False, "_req": 1})
            rg_xr = vp.xu_ly({"do": "vpn", "v": "get", "nuoc": 1, "_req": 2})
            ck("pcvpn dat XR thành công, get chuyển tiếp tong, chon_nhanh và chon='XT'",
               rd_xr.get("ok") is True and rd_xr.get("cc") == "TH" and rd_xr.get("chon") == "XT"
               and rg_xr.get("tong") == 548 and rg_xr.get("chon_nhanh") == ["XT", "XA"] and rg_xr.get("chon") == "XT",
               (rd_xr, rg_xr))
            ck("pcvpn _cau_loi_pc cho XR và XA khớp câu báo chuẩn",
               pcvpn._cau_loi_pc({"ok": False, "ma": "het_may"}, "XR") == "Chưa tìm được IP phù hợp, thử lại sau ít phút."
               and pcvpn._cau_loi_pc({"ok": False, "ma": "qua_gio"}, "XA") == "Chưa nối được, thử lại giúp mình.")
        finally:
            shutil.rmtree(vps_home, ignore_errors=True)

    finally:
        if orig_env_luon is not None:
            os.environ["VPN_LUON"] = orig_env_luon
        else:
            os.environ.pop("VPN_LUON", None)
        for p in peers_to_close:
            try:
                p.close()
            except Exception:
                pass
        if fake:
            try:
                fake.close()
            except Exception:
                pass
        if fake_old:
            try:
                fake_old.close()
            except Exception:
                pass
        if cp_srv:
            try:
                cp_srv.shutdown()
                cp_srv.server_close()
            except Exception:
                pass
        shutil.rmtree(home, ignore_errors=True)

    print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt", flush=True)
    if BAD:
        print("LỖI:", BAD, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
