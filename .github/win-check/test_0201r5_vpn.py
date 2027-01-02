# -*- coding: utf-8 -*-
"""02/01r5 · #173 — Kiểm thử toàn bộ phần máy chủ Windows cho « Thay đổi IP máy » (cbvpnctl + phonectl + cpapi + bluestream + cloudphoned).
Chạy ngoại tuyến (không cần mạng, không cần MuMu): python -X utf8 .github/win-check/test_0201r5_vpn.py"""
import hashlib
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
import zipfile

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))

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


# ---------- Máy chủ API giả làm cbvpn.exe trên 127.0.0.1 cổng trống ----------
class FakeCbvpn:
    def __init__(self, khoa):
        self.khoa = khoa
        self.ver = "02.01a"
        self.mays = {}
        self.calls = []
        self.nuoc = [
            {"cc": "JP", "loai": "nhanh", "vpn": True, "tor": True, "ms": 85, "mbps": 50},
            {"cc": "KR", "loai": "nhanh", "vpn": True, "tor": True, "ms": 92, "mbps": 45},
            {"cc": "US", "loai": "cham", "vpn": False, "tor": True, "ms": 210, "mbps": 12},
        ]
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
                    self._send(200, {"ok": True, "ver": outer.ver, "chay": 10, "may": len(outer.mays), "ham": len(outer.mays), "nguon": {}})
                elif u.path == "/nuoc":
                    self._send(200, {"ok": True, "t": int(time.time()), "nuoc": outer.nuoc})
                elif u.path == "/may":
                    ten = (q.get("ten") or [""])[0]
                    if ten:
                        m = outer.mays.get(ten)
                        self._send(200, {"ok": True, "may": m if m else {"on": False, "trang": "tat"}})
                    else:
                        self._send(200, {"ok": True, "ds": list(outer.mays.values())})
                else:
                    self._send(404, {"ok": False, "ma": "sai_yc", "loi": "Không có."})

            def do_POST(self):
                if not self._auth():
                    return
                ln = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(ln) if ln else b"{}"
                b = json.loads(raw.decode("utf-8")) if raw else {}
                outer.calls.append(("POST", self.path, b))
                if self.path == "/dat":
                    cc = str(b.get("cc") or "").upper()
                    if cc == "XX":
                        self._send(200, {"ok": False, "ma": "nuoc_la", "loi": "Nước XX chưa có máy chủ."})
                        return
                    ten = b["may"]
                    m = {
                        "ten": ten, "on": True, "cc": cc, "ip": f"203.0.113.{10 if cc == 'JP' else 20}",
                        "loai": "vpn", "ms": 85 if cc == "JP" else 92, "tu": int(time.time()),
                        "trang": "dang", "loi": "", "xoay": b.get("xoay", "giu"),
                        "phut": int(b.get("phut", 30)), "ngat": bool(b.get("ngat")), "ke": 0, "dem": 1,
                    }
                    outer.mays[ten] = m
                    self._send(200, {"ok": True, "may": m})
                elif self.path == "/doi":
                    ten = b["may"]
                    m = outer.mays.get(ten)
                    if not m:
                        self._send(200, {"ok": False, "ma": "khong_may", "loi": "Máy chưa bật."})
                        return
                    m["dem"] += 1
                    m["ip"] = f"203.0.113.{10 + m['dem']}"
                    self._send(200, {"ok": True, "may": m})
                elif self.path == "/cai":
                    ten = b["may"]
                    m = outer.mays.get(ten)
                    if not m:
                        self._send(200, {"ok": False, "ma": "khong_may", "loi": "Máy chưa bật."})
                        return
                    m["xoay"] = b.get("xoay", m["xoay"])
                    m["phut"] = int(b.get("phut", m["phut"]))
                    m["ngat"] = bool(b.get("ngat", m["ngat"]))
                    self._send(200, {"ok": True, "may": m})
                elif self.path == "/mo":
                    ten = b["may"]
                    m = outer.mays.get(ten)
                    self._send(200, {"ok": True, "xoay": bool(m and m.get("xoay") == "phien")})
                elif self.path == "/bo":
                    outer.mays.pop(b.get("may"), None)
                    self._send(200, {"ok": True})
                elif self.path == "/tat":
                    self._send(200, {"ok": True})
                else:
                    self._send(404, {"ok": False, "ma": "sai_yc", "loi": "Không có."})

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def main():
    home = tempfile.mkdtemp(prefix="cb_vpn_test_")
    try:
        os.environ["HOME"] = home
        os.environ["USERPROFILE"] = home
        os.environ["CB_HOME"] = home
        os.makedirs(os.path.join(home, "redroid"), exist_ok=True)
        os.makedirs(os.path.join(home, "logs"), exist_ok=True)
        with open(os.path.join(home, "cloudphone.conf"), "w", encoding="utf-8") as f:
            f.write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=k\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-vpn\n")

        import cbvpnctl
        khoa = "K" * 40
        fake = FakeCbvpn(khoa)
        os.makedirs(os.path.join(home, "vpn"), exist_ok=True)
        conf_path = os.path.join(home, "vpn", "conf.json")
        with open(conf_path, "w", encoding="utf-8") as f:
            json.dump({"khoa": khoa, "api": f"127.0.0.1:{fake.port}", "socks": ["127.0.0.1:12099"]}, f)

        # ---- 1. Kiểm thử cơ bản của cbvpnctl ----
        ck("ten_nuoc JP -> Nhật Bản", cbvpnctl.ten_nuoc("jp") == "Nhật Bản")
        ck("ten_nuoc lạ trả mã nước", cbvpnctl.ten_nuoc("zz") == "ZZ")
        ck("mk_moi dài 24 ký tự", len(cbvpnctl.mk_moi()) == 24 and cbvpnctl.mk_moi().isalnum())
        px_ex = cbvpnctl.px_cho("cp_1", "abc", "10.0.2.2")
        ck("px_cho đúng cấu trúc", px_ex == {"kind": "socks5", "host": "10.0.2.2", "port": 12099, "user": "cp_1", "pass": "abc", "vpn": True})

        # md5 rỗng -> san_sang trả False với đúng câu báo
        ok_s, msg_s = cbvpnctl.san_sang(home)
        ck("md5 rỗng -> san_sang trả False + câu báo", (not ok_s) and "chưa có công cụ đổi IP" in msg_s, (ok_s, msg_s))

        # zip độc (../x) bị từ chối
        evil_zip = os.path.join(home, "evil.zip")
        with zipfile.ZipFile(evil_zip, "w") as zf:
            zf.writestr("../escape.txt", "bad")
        dest_dir = os.path.join(home, "unzip_test")
        err_zip = None
        try:
            cbvpnctl._giai_nen_an_toan(evil_zip, dest_dir)
        except ValueError as e:
            err_zip = str(e)
        ck("giải nén zip độc (../x) bị từ chối", bool(err_zip) and not os.path.exists(os.path.join(home, "escape.txt")), err_zip)

        # md5 sai không dùng
        class BadDlHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"corrupted-binary-content")
        dl_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), BadDlHandler)
        dl_port = dl_srv.server_address[1]
        threading.Thread(target=dl_srv.serve_forever, daemon=True).start()
        dl_home = tempfile.mkdtemp(prefix="cb_vpndl_")
        with open(os.path.join(dl_home, "cloudphone.conf"), "w", encoding="utf-8") as f:
            f.write(f"REPO_API=http://127.0.0.1:{dl_port}\nREPO_RAW=http://127.0.0.1:{dl_port}\n")
        res_dl = cbvpnctl._tai_file(dl_home, "cbvpn.exe", hashlib.md5(b"expected-good").hexdigest())
        dl_srv.shutdown(); dl_srv.server_close()
        ck("md5 sai không dùng và không lưu file", res_dl is None and not os.path.exists(os.path.join(dl_home, "vpn", "cbvpn.exe")))
        shutil.rmtree(dl_home, ignore_errors=True)

        # mo() không chặn khi cổng chết (< 50 ms)
        dead_s = socket.socket()
        dead_s.bind(("127.0.0.1", 0))
        dead_port = dead_s.getsockname()[1]
        dead_s.close()
        dead_home = tempfile.mkdtemp(prefix="cb_vpndead_")
        os.makedirs(os.path.join(dead_home, "vpn"), exist_ok=True)
        with open(os.path.join(dead_home, "vpn", "conf.json"), "w", encoding="utf-8") as f:
            json.dump({"khoa": khoa, "api": f"127.0.0.1:{dead_port}"}, f)
        t0 = time.perf_counter()
        cbvpnctl.mo(dead_home, "cp_1")
        dt_ms = (time.perf_counter() - t0) * 1000.0
        ck("mo() không chặn khi cổng chết (< 50 ms)", dt_ms < 50.0, f"{dt_ms:.1f} ms")
        shutil.rmtree(dead_home, ignore_errors=True)

        # ---- 2. Kiểm thử phonectl.py ----
        pj = os.path.join(home, "redroid", "phones.json")
        orig_khach_px = {"kind": "http", "host": "1.2.3.4", "port": 8080, "user": "u1", "pass": "p1"}
        with open(pj, "w", encoding="utf-8") as f:
            json.dump({"phones": [{"name": "cp_1", "port": 16384, "proxy": dict(orig_khach_px)}]}, f)

        pc = load_mod("phonectl_vpn_test", "windows/phonectl.py")
        pc.HOME = home
        pc.STATE = pj
        pc._need = lambda name: (lambda st: (st, pc.rec(name, st)))(pc.load())

        apply_calls = []
        pc.is_running = lambda name, p=None, v=None: True
        orig_px_apply = pc._px_apply
        def rec_px_apply(p, quiet=False):
            apply_calls.append(json.loads(json.dumps(p.get("proxy"))))
            return True, "ok", {"mode": "proxy", "alive": True}
        pc._px_apply = rec_px_apply
        orig_san_sang = cbvpnctl.san_sang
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

        # dat JP (có proxy riêng của khách -> cất vào proxy_khach + gọi _px_apply)
        rc, out = run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                          json.dumps({"do": "dat", "cc": "JP", "xoay": "phien", "phut": 30, "ngat": False}) + "\n")
        st_now = pc.load()["phones"][0]
        ck("phonectl dat JP thành công + câu báo đúng", rc == 0 and "VPN_OK Đã đổi sang IP Nhật Bản · 85 ms" in out, (rc, out))
        ck("proxy riêng của khách được cất vào proxy_khach", st_now.get("proxy_khach") == orig_khach_px, st_now.get("proxy_khach"))
        ck("đẩy proxy VPN vào máy lần đầu", len(apply_calls) == 1 and apply_calls[-1].get("vpn") is True, apply_calls)

        # dat KR cùng ngat=False -> đang đúng bản proxy VPN nên KHÔNG đẩy lại vào máy
        rc, out = run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                          json.dumps({"do": "dat", "cc": "KR", "xoay": "phut", "phut": 15, "ngat": False}) + "\n")
        ck("dat nước khác cùng ngat -> KHÔNG đẩy lại vào máy", rc == 0 and "Hàn Quốc" in out and len(apply_calls) == 1, (rc, out, len(apply_calls)))

        # doi -> chỉ gọi /doi, không đụng máy
        rc, out = run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                          json.dumps({"do": "doi"}) + "\n")
        ck("doi thành công và không đẩy lại vào máy", rc == 0 and "VPN_OK" in out and len(apply_calls) == 1, (rc, out, len(apply_calls)))

        # cai đổi ngat False -> True -> PHẢI gọi _px_apply lại với ngat=True
        rc, out = run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                          json.dumps({"do": "cai", "xoay": "phut", "phut": 20, "ngat": True}) + "\n")
        ck("cai đổi ngat -> đẩy lại vào máy với ngat=True", rc == 0 and len(apply_calls) == 2 and apply_calls[-1].get("ngat") is True, (rc, out, apply_calls))

        # kiểm _px_apply thật ghi "failover": false khi ngat=True
        captured_conf = {}
        orig_px_local, orig_px_root = pc._px_local, pc._px_root
        pc._px_local = lambda: __file__
        def fake_px_root(p, sc, files=(), timeout=120):
            for src, nm in files:
                if nm == "conf.json":
                    captured_conf.update(json.load(open(src, encoding="utf-8")))
            return '{"ok":true,"state":{"mode":"proxy","ip":"203.0.113.20","ms":92}}\nPX_END\n'
        pc._px_root = fake_px_root
        ok_a, _, _ = orig_px_apply(pc.load()["phones"][0], quiet=True)
        pc._px_local, pc._px_root = orig_px_local, orig_px_root
        ck("ngat=True -> conf cbproxy có failover=False", ok_a and captured_conf.get("failover") is False, captured_conf)

        # cmd_proxy --get khi đang bật VPN -> set=False, vpn=True, không lộ gì khác
        rc, out = run_cmd(pc.cmd_proxy, types.SimpleNamespace(name="cp_1", get=True, set=False, off=False, again=False, url="", url_stdin=False, kind="auto"))
        px_info = json.loads(out.split("PROXY ", 1)[1])
        ck("cmd_proxy --get khi đang VPN -> set=False, vpn=True", rc == 0 and px_info.get("set") is False and px_info.get("vpn") is True and not px_info.get("host"), px_info)

        # cmd_proxy --off khi đang bật VPN -> PROXY_FAIL
        rc, out = run_cmd(pc.cmd_proxy, types.SimpleNamespace(name="cp_1", get=False, set=False, off=True, again=False, url="", url_stdin=False, kind="auto"))
        ck("cmd_proxy --off khi đang VPN -> PROXY_FAIL", rc == 1 and "Thay đổi IP máy" in out, (rc, out))

        # tat -> gọi /bo, trả proxy_khach về proxy + gọi _px_apply
        rc, out = run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                          json.dumps({"do": "tat"}) + "\n")
        st_now = pc.load()["phones"][0]
        ck("tat thành công + trả lại proxy_khach", rc == 0 and "Đã tắt" in out and "vpn" not in st_now and st_now.get("proxy") == orig_khach_px and "proxy_khach" not in st_now, (rc, out, st_now))
        ck("tat đẩy lại proxy cũ vào máy", len(apply_calls) == 3 and apply_calls[-1] == orig_khach_px, apply_calls[-1])

        # dat lại rồi đặt proxy tay (cmd_proxy --set) -> VPN tự tắt (gọi /bo, xoá vpn & proxy_khach)
        run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                json.dumps({"do": "dat", "cc": "JP", "xoay": "giu", "phut": 30, "ngat": False}) + "\n")
        ck("cbvpn đang có cp_1 trước khi đặt proxy tay", "cp_1" in fake.mays)
        rc, out = run_cmd(pc.cmd_proxy, types.SimpleNamespace(name="cp_1", get=False, set=True, off=False, again=False, url="5.6.7.8:9090", url_stdin=False, kind="socks5"))
        st_now = pc.load()["phones"][0]
        ck("đặt proxy tay thì VPN tắt + xoá vpn/proxy_khach", rc == 0 and "cp_1" not in fake.mays and "vpn" not in st_now and "proxy_khach" not in st_now, (rc, out, st_now))

        # MOVE_KEEP giữ vpn và proxy_khach
        ck("MOVE_KEEP giữ vpn và proxy_khach", "vpn" in pc.MOVE_KEEP and "proxy_khach" in pc.MOVE_KEEP, pc.MOVE_KEEP)

        # cbvpn mất trí nhớ (xoá trong fake.mays) -> _proxy_keep tự POST /dat lại
        run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                json.dumps({"do": "dat", "cc": "JP", "xoay": "phien", "phut": 30, "ngat": False}) + "\n")
        fake.mays.clear()
        pc._px_state = lambda p: {"alive": True, "ver": pc.CBPX_VER}
        pc._proxy_keep(pc.load()["phones"][0])
        ck("cbvpn mất trí nhớ -> _proxy_keep tự đặt lại", "cp_1" in fake.mays and fake.mays["cp_1"]["cc"] == "JP", fake.mays)

        # ---- 3. Kiểm thử cpapi.py ----
        cp = load_mod("cpapi_vpn_test", "cpapi.py")
        cp.HOME = home
        cp.PHONES_FILE = pj
        cp._lph = {"key": None, "v": None}
        cp.cbvpnctl = cbvpnctl

        OWNER = "33333333-3333-4333-8333-333333333333"
        SHARED = "66666666-6666-4666-8666-666666666666"
        CLOUD_ID = "aaaaaaaa-0000-4000-8000-000000000001"
        REAL_ID = "aaaaaaaa-0000-4000-8000-000000000002"
        SETTINGS = {}

        def fake_sb_get(path, token=None):
            if path.startswith("/rest/v1/settings?id=eq.1"):
                return [{"data": dict(SETTINGS)}]
            if CLOUD_ID in path:
                return [{"id": CLOUD_ID, "user_id": OWNER, "name": "Máy 1", "ram": 4, "cpu": 4, "status": "active",
                         "node": "win-vpn", "container": "cp_1", "port": 16384, "locked": False, "real_device": None}]
            if REAL_ID in path:
                return [{"id": REAL_ID, "user_id": OWNER, "name": "Máy thật", "ram": 8, "cpu": 8, "status": "active",
                         "node": "win-vpn", "container": "real_1", "port": None, "locked": False, "real_device": "dev1"}]
            return []

        cp.sb_get = fake_sb_get
        cp.real_serial = lambda p: "SER123"
        cp.share_users = lambda pid: {SHARED}
        cp.maint = lambda: {"maint": False}
        cp.is_locked = lambda p: False
        TOKS = {"t-owner": {"uid": OWNER, "admin": False}, "t-shared": {"uid": SHARED, "admin": False}}
        cp.whoami = lambda tok: TOKS.get(tok)

        cp_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), cp.H)
        cp_port = cp_srv.server_address[1]
        threading.Thread(target=cp_srv.serve_forever, daemon=True).start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def api_req(method, path, tok="t-owner", body=None):
            url = f"http://127.0.0.1:{cp_port}{path}"
            hdr = {"Authorization": f"Bearer {tok}"}
            data = None
            if body is not None:
                data = json.dumps(body).encode("utf-8")
                hdr["Content-Type"] = "application/json"
            req = urllib.request.Request(url, data=data, headers=hdr, method=method)
            try:
                with opener.open(req, timeout=10) as r:
                    return r.status, json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read().decode("utf-8"))

        # Người được chia sẻ bị 403
        st_c, body_c = api_req("GET", f"/cpapi/{CLOUD_ID}/vpn", tok="t-shared")
        ck("người được chia sẻ bị 403 (GET)", st_c == 403, (st_c, body_c))
        st_c, body_c = api_req("POST", f"/cpapi/{CLOUD_ID}/vpn", tok="t-shared", body={"do": "doi"})
        ck("người được chia sẻ bị 403 (POST)", st_c == 403, (st_c, body_c))

        # Máy thật trả 409 old:true
        st_c, body_c = api_req("GET", f"/cpapi/{REAL_ID}/vpn", tok="t-owner")
        ck("máy thật trả 409 old=True", st_c == 409 and body_c.get("old") is True, (st_c, body_c))

        # GET khi tiến trình đang chạy + ?nuoc=0
        cp._vpn_cfg_cache["t"] = 0.0
        st_c, body_c = api_req("GET", f"/cpapi/{CLOUD_ID}/vpn")
        ck("GET cpapi trả trạng thái + danh sách nuoc", st_c == 200 and body_c.get("on") is True and len(body_c.get("nuoc") or []) == 3, (st_c, body_c))
        st_c, body_c = api_req("GET", f"/cpapi/{CLOUD_ID}/vpn?nuoc=0")
        ck("GET cpapi ?nuoc=0 không kèm nuoc", st_c == 200 and "nuoc" not in body_c, body_c)

        # settings tắt (settings.data.vpn = {"on": false})
        SETTINGS["vpn"] = {"on": False}
        cp._vpn_cfg_cache["t"] = 0.0
        st_c, body_c = api_req("GET", f"/cpapi/{CLOUD_ID}/vpn")
        ck("settings tắt -> GET trả bat=False", st_c == 200 and body_c.get("bat") is False, body_c)
        st_c, body_c = api_req("POST", f"/cpapi/{CLOUD_ID}/vpn", body={"do": "dat", "cc": "JP"})
        ck("settings tắt -> POST dat bị 403", st_c == 403, (st_c, body_c))
        SETTINGS.clear()
        cp._vpn_cfg_cache["t"] = 0.0

        # GET khi tiến trình chưa chạy -> trả ngay dang_bat=True, on=False (khi máy chưa bật VPN)
        fake.close()
        with open(pj, "w", encoding="utf-8") as f:
            json.dump({"phones": [{"name": "cp_1", "port": 16384}]}, f)
        cp._lph = {"key": None, "v": None}
        boot_called = []
        cbvpnctl.san_sang = lambda h, lan_ip=None, cho=60: (boot_called.append(h) or (False, ""))
        cp._vpn_boot_t[0] = 0.0
        st_c, body_c = api_req("GET", f"/cpapi/{CLOUD_ID}/vpn")
        time.sleep(0.05)
        ck("GET khi tiến trình chưa chạy -> on=False, trang=tat, nuoc=[], dang_bat=True",
           st_c == 200 and body_c.get("on") is False and body_c.get("trang") == "tat" and body_c.get("nuoc") == [] and body_c.get("dang_bat") is True, body_c)
        ck("GET khi tiến trình chưa chạy gọi bật ngầm", len(boot_called) == 1, boot_called)

        cbvpnctl.san_sang = orig_san_sang
        cp_srv.shutdown(); cp_srv.server_close()

        # ---- 4. Kiểm thử cấu hình cập nhật (sua-tat-ca.py + setup.ps1) ----
        sua_txt = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
        setup_txt = open(os.path.join(ROOT, "windows", "setup.ps1"), encoding="utf-8").read()
        ctl_txt = open(os.path.join(ROOT, "windows", "cbvpnctl.py"), encoding="utf-8").read()
        ck("cbvpnctl.py có VPN_CTL và cb-gen", 'VPN_CTL = "02/01r5"' in ctl_txt and "cb-gen: 2027010205" in ctl_txt)
        ck("sua-tat-ca.py có cbvpnctl.py trong FILES + NEW_WITH", '"windows/cbvpnctl.py"' in sua_txt and '"cbvpnctl.py": "cpapi.py"' in sua_txt)
        ck("setup.ps1 có cbvpnctl.py", '"cbvpnctl.py"' in setup_txt)

    finally:
        shutil.rmtree(home, ignore_errors=True)

    print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt", flush=True)
    if BAD:
        print("LỖI:", BAD, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
