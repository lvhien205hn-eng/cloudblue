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
        self.ver = "02.01c"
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

        cbvpnctl.WIN = True   # chạy đủ các nhánh của máy chủ Windows kể cả khi bài kiểm chạy trên Linux

        # ---- 1. Kiểm thử cơ bản của cbvpnctl ----
        ck("ten_nuoc JP -> Nhật Bản", cbvpnctl.ten_nuoc("jp") == "Nhật Bản")
        ck("ten_nuoc lạ trả mã nước", cbvpnctl.ten_nuoc("zz") == "ZZ")
        ck("mk_moi dài 24 ký tự", len(cbvpnctl.mk_moi()) == 24 and cbvpnctl.mk_moi().isalnum())
        px_ex = cbvpnctl.px_cho("cp_1", "abc", "10.0.2.2")
        ck("px_cho đúng cấu trúc", px_ex == {"kind": "socks5", "host": "10.0.2.2", "port": 12099, "user": "cp_1", "pass": "abc", "vpn": True})

        # sha256 ghim phải đúng tệp đang nằm trong kho windows/ (máy chủ từ chối tệp lệch mã)
        kho_win = os.path.join(os.path.dirname(os.path.abspath(cbvpnctl.__file__)))
        lech = []
        for ten_f, ghim_f in (cbvpnctl.CBVPN_FILE, cbvpnctl.CBTOR_FILE):
            with open(os.path.join(kho_win, ten_f), "rb") as fh:
                if hashlib.sha256(fh.read()).hexdigest() != ghim_f:
                    lech.append(ten_f)
        ck("sha256 ghim khớp cbvpn.exe + cbtor.zip trong kho", not lech, lech)

        # sha256 rỗng -> san_sang trả False với đúng câu báo, canh() không làm gì
        ghim_that = (cbvpnctl.CBVPN_FILE, cbvpnctl.CBTOR_FILE)
        cbvpnctl.CBVPN_FILE, cbvpnctl.CBTOR_FILE = ("cbvpn.exe", ""), ("cbtor.zip", "")
        ok_s, msg_s = cbvpnctl.san_sang(home)
        ck("sha256 rỗng -> san_sang trả False + đúng câu báo",
           (not ok_s) and msg_s == "Máy chủ đang cập nhật công cụ đổi IP, thử lại sau ít phút.", (ok_s, msg_s))
        canh_bat = []
        _orig_bat = cbvpnctl._bat_tien_trinh
        cbvpnctl._bat_tien_trinh = lambda h: (canh_bat.append(h), (True, ""))[1]
        cbvpnctl.canh(home, True)
        cbvpnctl._bat_tien_trinh = _orig_bat
        ck("sha256 rỗng -> canh() không bật tiến trình", len(canh_bat) == 0, canh_bat)
        cbvpnctl.CBVPN_FILE, cbvpnctl.CBTOR_FILE = ghim_that

        # zip độc (../x, đường dẫn tuyệt đối, ổ đĩa, quá dung lượng) bị từ chối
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

        abs_zip = os.path.join(home, "abs.zip")
        with zipfile.ZipFile(abs_zip, "w") as zf:
            zf.writestr("/etc/evil.txt", "bad")
        err_abs = None
        try:
            cbvpnctl._giai_nen_an_toan(abs_zip, dest_dir)
        except ValueError as e:
            err_abs = str(e)
        ck("giải nén zip đường dẫn tuyệt đối bị từ chối", bool(err_abs), err_abs)

        drv_zip = os.path.join(home, "drv.zip")
        with zipfile.ZipFile(drv_zip, "w") as zf:
            zf.writestr("C:/evil.txt", "bad")
        err_drv = None
        try:
            cbvpnctl._giai_nen_an_toan(drv_zip, dest_dir)
        except ValueError as e:
            err_drv = str(e)
        ck("giải nén zip chứa ổ đĩa (C:/) bị từ chối", bool(err_drv), err_drv)

        big_zip = os.path.join(home, "big.zip")
        with zipfile.ZipFile(big_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("tor.exe", b"A" * 4096)
        err_big = None
        try:
            cbvpnctl._giai_nen_an_toan(big_zip, dest_dir, max_bytes=1024)
        except ValueError as e:
            err_big = str(e)
        ck("giải nén zip vượt giới hạn dung lượng bị từ chối", bool(err_big) and not os.path.exists(dest_dir), err_big)

        good_zip = os.path.join(home, "good.zip")
        with zipfile.ZipFile(good_zip, "w") as zf:
            zf.writestr("tor.exe", b"tor-binary")
        cbvpnctl._giai_nen_an_toan(good_zip, dest_dir)
        ck("giải nén zip hợp lệ qua thư mục tạm rồi đổi tên",
           os.path.isfile(os.path.join(dest_dir, "tor.exe")) and open(os.path.join(dest_dir, "tor.exe"), "rb").read() == b"tor-binary")

        # sha256 sai không dùng; sha256 đúng tải và lưu thành công
        dl_payload = [b"corrupted-binary-content"]
        class DlHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(dl_payload[0])
        dl_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), DlHandler)
        dl_port = dl_srv.server_address[1]
        threading.Thread(target=dl_srv.serve_forever, daemon=True).start()
        dl_home = tempfile.mkdtemp(prefix="cb_vpndl_")
        with open(os.path.join(dl_home, "cloudphone.conf"), "w", encoding="utf-8") as f:
            f.write(f"REPO_API=http://127.0.0.1:{dl_port}\nREPO_RAW=http://127.0.0.1:{dl_port}\n")
        res_dl = cbvpnctl._tai_file(dl_home, "cbvpn.exe", hashlib.sha256(b"expected-good").hexdigest())
        ck("sha256 sai không dùng và không lưu file", res_dl is None and not os.path.exists(os.path.join(dl_home, "vpn", "cbvpn.exe")))
        dl_payload[0] = b"expected-good"
        os.remove(os.path.join(dl_home, "vpn", "tai_loi.json"))
        res_dl_ok = cbvpnctl._tai_file(dl_home, "cbvpn.exe", hashlib.sha256(b"expected-good").hexdigest())
        dl_srv.shutdown(); dl_srv.server_close()
        ck("sha256 đúng tải và lưu thành công", bool(res_dl_ok) and os.path.isfile(os.path.join(dl_home, "vpn", "cbvpn.exe")))
        shutil.rmtree(dl_home, ignore_errors=True)

        # ---- 1b. _ensure_conf không cộng dồn lan_ip & giữ lan_ip khi lan_ip=None ----
        cf_home = tempfile.mkdtemp(prefix="cb_vpncf_")
        c1 = cbvpnctl._ensure_conf(cf_home, lan_ip="192.0.2.10")
        c2 = cbvpnctl._ensure_conf(cf_home, lan_ip="192.0.2.20")
        c3 = cbvpnctl._ensure_conf(cf_home, lan_ip=None)
        ck("_ensure_conf thay lan_ip mới, không cộng dồn cũ",
           c1["socks"] == ["127.0.0.1:12099", "192.0.2.10:12099"]
           and c2["socks"] == ["127.0.0.1:12099", "192.0.2.20:12099"], (c1["socks"], c2["socks"]))
        ck("_ensure_conf(lan_ip=None) giữ lan_ip đang có trong conf.json",
           c3["socks"] == ["127.0.0.1:12099", "192.0.2.20:12099"], c3["socks"])
        shutil.rmtree(cf_home, ignore_errors=True)

        # ---- 1c. san_sang kiểm 'nghe', tắt pid khi treo, bỏ qua nếu bản cũ không có 'nghe', và khoá file ----
        ss_home = tempfile.mkdtemp(prefix="cb_vpnss_")
        cbvpnctl._ensure_conf(ss_home)
        _orig_files = (cbvpnctl.CBVPN_FILE, cbvpnctl.CBTOR_FILE)
        _orig_goi = cbvpnctl.goi
        _orig_dbf = cbvpnctl._dam_bao_file
        _orig_bt = cbvpnctl._bat_tien_trinh
        _orig_ktp = cbvpnctl._kiem_va_tat_pid
        try:
            cbvpnctl.CBVPN_FILE = ("cbvpn.exe", "a" * 64)
            cbvpnctl.CBTOR_FILE = ("cbtor.zip", "b" * 64)
            cbvpnctl._dam_bao_file = lambda h, **k: (True, "")

            # Bản cũ không trả 'nghe' -> bỏ qua, không khởi động lại
            restarts = []
            cbvpnctl._bat_tien_trinh = lambda h: (restarts.append(1), (True, ""))[1]
            cbvpnctl.goi = lambda h, m, p, b=None, timeout=50: {"ok": True, "ver": cbvpnctl.VPN_VER}
            ok_old, _ = cbvpnctl.san_sang(ss_home, lan_ip="192.0.2.33")
            ck("san_sang bản cũ không trả 'nghe' -> bỏ qua bước khởi động lại", ok_old and len(restarts) == 0, (ok_old, restarts))

            # Tiến trình đang chạy nhưng 'nghe' thiếu lan_ip -> ghi conf mới, gọi /tat, bật lại
            state_ss = {"running": True, "nghe": ["127.0.0.1:12099"], "tat": 0, "bat": 0}
            def fake_goi_nghe(h, m, p, b=None, timeout=50):
                if p == "/tt":
                    if not state_ss["running"]:
                        return {"ok": False, "ma": "tat"}
                    return {"ok": True, "ver": cbvpnctl.VPN_VER, "nghe": list(state_ss["nghe"]), "pid": 4321}
                if p == "/tat":
                    state_ss["tat"] += 1
                    state_ss["running"] = False
                    return {"ok": True}
                return {"ok": True}
            def fake_bat_nghe(h):
                state_ss["bat"] += 1
                state_ss["running"] = True
                state_ss["nghe"] = ["127.0.0.1:12099", "192.0.2.44:12099"]
                return True, ""
            cbvpnctl.goi = fake_goi_nghe
            cbvpnctl._bat_tien_trinh = fake_bat_nghe
            ok_ng, _ = cbvpnctl.san_sang(ss_home, lan_ip="192.0.2.44", cho=5)
            conf_after = cbvpnctl._read_conf(ss_home)
            ck("san_sang thiếu lan_ip trong 'nghe' -> ghi conf mới, /tat và bật lại",
               ok_ng and state_ss["tat"] == 1 and state_ss["bat"] == 1 and "192.0.2.44:12099" in conf_after.get("socks", []),
               (ok_ng, state_ss, conf_after.get("socks")))

            # Tiến trình treo không thoát sau /tat -> gọi _kiem_va_tat_pid đúng pid
            killed_pids = []
            cbvpnctl.goi = lambda h, m, p, b=None, timeout=50: {"ok": True, "ver": cbvpnctl.VPN_VER, "pid": 9876} if p == "/tt" else {"ok": True}
            cbvpnctl._kiem_va_tat_pid = lambda pid: (killed_pids.append(pid), True)[1]
            _orig_ct = cbvpnctl._cho_thoat
            cbvpnctl._cho_thoat = lambda pid, giay: False            # 02/01r8: giả tiến trình 9876 còn sống mãi
            cbvpnctl._dung_tien_trinh(ss_home, {"pid": 9876}, timeout=0.2)
            cbvpnctl._cho_thoat = _orig_ct
            ck("_dung_tien_trinh quá hạn gọi _kiem_va_tat_pid đúng pid", killed_pids == [9876], killed_pids)

            # Khoá file: 2 luồng cùng gọi san_sang -> chỉ bật cbvpn 1 lần
            conc_state = {"up": False, "spawns": 0}
            def fake_goi_conc(h, m, p, b=None, timeout=50):
                if p == "/tt":
                    return {"ok": True, "ver": cbvpnctl.VPN_VER} if conc_state["up"] else {"ok": False, "ma": "tat"}
                return {"ok": True}
            def fake_bat_conc(h):
                conc_state["spawns"] += 1
                time.sleep(0.3)
                conc_state["up"] = True
                return True, ""
            cbvpnctl.goi = fake_goi_conc
            cbvpnctl._bat_tien_trinh = fake_bat_conc
            res_conc = []
            ths = [threading.Thread(target=lambda: res_conc.append(cbvpnctl.san_sang(ss_home, cho=5))) for _ in range(2)]
            for t in ths: t.start()
            for t in ths: t.join()
            ck("2 tiến trình cùng gọi san_sang -> khoá file ngăn bật 2 cbvpn",
               conc_state["spawns"] == 1 and all(ok for ok, _ in res_conc), (conc_state, res_conc))
        finally:
            cbvpnctl.CBVPN_FILE, cbvpnctl.CBTOR_FILE = _orig_files
            cbvpnctl.goi = _orig_goi
            cbvpnctl._dam_bao_file = _orig_dbf
            cbvpnctl._bat_tien_trinh = _orig_bt
            cbvpnctl._kiem_va_tat_pid = _orig_ktp
            shutil.rmtree(ss_home, ignore_errors=True)

        # ---- 1d. trang() chuyển tiếp mbps & câu lỗi sạch tiếng Việt ----
        fake.mays["cp_mbps"] = {
            "ten": "cp_mbps", "on": True, "cc": "JP", "ip": "203.0.113.55",
            "loai": "vpn", "ms": 70, "mbps": 42.5, "tu": int(time.time()),
            "trang": "dang", "loi": "", "xoay": "giu", "phut": 30, "ngat": False, "ke": 0, "dem": 1,
        }
        tr_mbps = cbvpnctl.trang(home, "cp_mbps", nuoc=False)
        tr_no_mbps = cbvpnctl.trang(home, "cp_none", nuoc=False)
        ck("trang() chuyển tiếp mbps khi cbvpn có trả, không có thì thôi",
           tr_mbps.get("mbps") == 42.5 and "mbps" not in tr_no_mbps, (tr_mbps, tr_no_mbps))
        fake.mays.pop("cp_mbps", None)

        msg_clean = cbvpnctl.cau_loi({"ok": False, "ma": "qua_gio", "loi": "cbvpn SOCKS5 adb HTTP 500"}, cc="JP")
        ck("cau_loi lọc từ kỹ thuật và trả câu tiếng Việt thường",
           msg_clean == "Chưa nối được sang Nhật Bản, thử lại hoặc chọn nước khác."
           and not any(w in msg_clean.lower() for w in ("cbproxy", "cbvpn", "socks", "adb", "500")), msg_clean)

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

        # 02/01r7 · #181: app cũ gửi ngat=True -> bỏ qua, không đẩy lại vào máy, lưu False
        rc, out = run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                          json.dumps({"do": "cai", "xoay": "phut", "phut": 20, "ngat": True}) + "\n")
        st_cai = pc.load()["phones"][0]
        ck("cai với ngat=True của app cũ -> bỏ qua, không ngắt mạng, không đẩy lại",
           rc == 0 and len(apply_calls) == 1 and st_cai["vpn"].get("ngat") is False and not st_cai["proxy"].get("ngat"), (rc, out, apply_calls, st_cai))

        # máy còn giữ ngat=True từ bản cũ -> lần cai kế tiếp gỡ và áp lại vào máy
        st_cu = pc.load(); st_cu["phones"][0]["vpn"]["ngat"] = True; st_cu["phones"][0]["proxy"]["ngat"] = True
        with open(pc.STATE, "w", encoding="utf-8") as f:
            json.dump(st_cu, f)
        rc, out = run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                          json.dumps({"do": "cai", "xoay": "phut", "phut": 20}) + "\n")
        st_cai = pc.load()["phones"][0]
        ck("máy giữ ngat=True của bản cũ -> cai gỡ và áp lại, không còn ngat",
           rc == 0 and len(apply_calls) == 2 and not apply_calls[-1].get("ngat") and st_cai["vpn"].get("ngat") is False and "ngat" not in st_cai["proxy"], (rc, out, apply_calls, st_cai))

        # _px_apply thật không bao giờ ghi "failover": false, kể cả bản lưu cũ còn ngat=True
        captured_conf = {}
        orig_px_local, orig_px_root = pc._px_local, pc._px_root
        pc._px_local = lambda: __file__
        def fake_px_root(p, sc, files=(), timeout=120):
            for src, nm in files:
                if nm == "conf.json":
                    captured_conf.update(json.load(open(src, encoding="utf-8")))
            return '{"ok":true,"state":{"mode":"proxy","ip":"203.0.113.20","ms":92}}\nPX_END\n'
        pc._px_root = fake_px_root
        p_cu = json.loads(json.dumps(pc.load()["phones"][0])); p_cu["proxy"]["ngat"] = True
        ok_a, _, _ = orig_px_apply(p_cu, quiet=True)
        pc._px_local, pc._px_root = orig_px_local, orig_px_root
        ck("conf cbproxy không bao giờ có failover=False (VPN rớt là về mạng thường)", ok_a and captured_conf.get("host") and "failover" not in captured_conf, captured_conf)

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

        # ---- 2b. _vpn_ghi: không đè mất thay đổi song song trong lúc chờ + máy bị xoá trong lúc chờ ----
        _orig_goi_pc = cbvpnctl.goi
        def goi_concurrent_edit(h, method, path, body=None, timeout=50):
            if method == "POST" and path == "/dat":
                # Mô phỏng lệnh khác gia hạn + thêm máy cp_2 trong lúc cmd_vpn đang chờ cbvpn
                st_other = pc.load()
                st_other["phones"][0]["expires_at"] = "2029-12-31"
                st_other["phones"].append({"name": "cp_2", "port": 16416})
                pc.save(st_other)
            return _orig_goi_pc(h, method, path, body=body, timeout=timeout)
        cbvpnctl.goi = goi_concurrent_edit
        rc, out = run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_1", get=False, gon=False, stdin=True),
                          json.dumps({"do": "dat", "cc": "KR", "xoay": "giu", "phut": 30, "ngat": False}) + "\n")
        cbvpnctl.goi = _orig_goi_pc
        st_after_conc = pc.load()["phones"]
        cp1_after = next((x for x in st_after_conc if x["name"] == "cp_1"), {})
        ck("_vpn_ghi giữ thay đổi song song (gia hạn + máy mới) trong lúc chờ",
           rc == 0 and cp1_after.get("expires_at") == "2029-12-31"
           and any(x["name"] == "cp_2" for x in st_after_conc)
           and (cp1_after.get("vpn") or {}).get("cc") == "KR", st_after_conc)

        # Máy bị xoá trong lúc chờ /dat -> không tạo lại, gọi cbvpnctl.bo và báo lỗi gọn
        bo_deleted = []
        _orig_bo_pc = cbvpnctl.bo
        cbvpnctl.bo = lambda h, ten: (bo_deleted.append(ten), _orig_bo_pc(h, ten))[1]
        def goi_delete_phone(h, method, path, body=None, timeout=50):
            res_g = _orig_goi_pc(h, method, path, body=body, timeout=timeout)
            if method == "POST" and path == "/dat":
                st_d = pc.load()
                st_d["phones"] = [x for x in st_d["phones"] if x["name"] != "cp_2"]
                with open(pj, "w", encoding="utf-8") as f:
                    json.dump(st_d, f)
            return res_g
        cbvpnctl.goi = goi_delete_phone
        rc, out = run_cmd(pc.cmd_vpn, types.SimpleNamespace(name="cp_2", get=False, gon=False, stdin=True),
                          json.dumps({"do": "dat", "cc": "JP", "xoay": "giu", "phut": 30, "ngat": False}) + "\n")
        cbvpnctl.goi = _orig_goi_pc
        cbvpnctl.bo = _orig_bo_pc
        st_after_del = pc.load()["phones"]
        ck("máy bị xoá trong lúc chờ -> không tạo lại, gọi cbvpnctl.bo và báo VPN_FAIL",
           rc == 1 and "VPN_FAIL" in out and "cp_2" in bo_deleted
           and not any(x["name"] == "cp_2" for x in st_after_del), (rc, out, bo_deleted, st_after_del))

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

        # settings tắt (settings.data.vpn = {"on": false}): dat/doi/cai bị 403, NHƯNG tat vẫn được phép (200)
        SETTINGS["vpn"] = {"on": False}
        cp._vpn_cfg_cache["t"] = 0.0
        st_c, body_c = api_req("GET", f"/cpapi/{CLOUD_ID}/vpn")
        ck("settings tắt -> GET trả bat=False và vẫn thấy on=True", st_c == 200 and body_c.get("bat") is False and body_c.get("on") is True, body_c)
        st_c, body_c = api_req("POST", f"/cpapi/{CLOUD_ID}/vpn", body={"do": "dat", "cc": "JP"})
        ck("settings tắt -> POST dat bị 403", st_c == 403, (st_c, body_c))
        st_c, body_c = api_req("POST", f"/cpapi/{CLOUD_ID}/vpn", body={"do": "doi"})
        ck("settings tắt -> POST doi bị 403", st_c == 403, (st_c, body_c))
        st_c, body_c = api_req("POST", f"/cpapi/{CLOUD_ID}/vpn", body={"do": "cai", "xoay": "giu", "phut": 30, "ngat": False})
        ck("settings tắt -> POST cai bị 403", st_c == 403, (st_c, body_c))
        _orig_run_job = cp.run_job
        cp.run_job = lambda jid, fn: cp._pxbusy.discard(CLOUD_ID)
        st_c, body_c = api_req("POST", f"/cpapi/{CLOUD_ID}/vpn", body={"do": "tat"})
        cp.run_job = _orig_run_job
        ck("settings tắt -> POST tat VẪN được phép (200 + job)", st_c == 200 and "job" in body_c, (st_c, body_c))
        # máy thử: tắt với khách nhưng máy có mã trong "thu" vẫn dùng được; mã quá ngắn / mã máy khác thì không
        for thu_c, mong in ((["aaaaaaaa-0000-4000-8000-000000000001"], True), (["AAAAAAAA"], True), (["aaaa"], False), (["bbbbbbbb"], False), ("aaaaaaaa", False)):
            SETTINGS["vpn"] = {"on": False, "thu": thu_c}; cp._vpn_cfg_cache["t"] = 0.0
            st_c, body_c = api_req("GET", f"/cpapi/{CLOUD_ID}/vpn?nuoc=0")
            ck(f"máy thử {thu_c!r} -> bat={mong}", st_c == 200 and body_c.get("bat") is mong, (st_c, body_c))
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
        ck("GET khi tiến trình chưa chạy -> on=False, trang=tat, có ngay danh sách đã nhớ, không báo « đang chuẩn bị » (02/01r8 · #184)",
           st_c == 200 and body_c.get("on") is False and body_c.get("trang") == "tat" and len(body_c.get("nuoc") or []) >= 1 and "dang_bat" not in body_c, body_c)
        os.remove(os.path.join(home, "vpn", "nuoc_nho.json")); cp._vpn_boot_t[0] = time.time()
        st_c, body_c = api_req("GET", f"/cpapi/{CLOUD_ID}/vpn")
        ck("… máy chủ chưa từng có danh sách -> nuoc=[], dang_bat=True",
           st_c == 200 and body_c.get("nuoc") == [] and body_c.get("dang_bat") is True, body_c)
        ck("GET khi tiến trình chưa chạy gọi bật ngầm", len(boot_called) == 1, boot_called)

        cbvpnctl.san_sang = orig_san_sang
        cp_srv.shutdown(); cp_srv.server_close()

        # ---- 4. Kiểm thử cấu hình cập nhật (sua-tat-ca.py + setup.ps1) ----
        sua_txt = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
        setup_txt = open(os.path.join(ROOT, "windows", "setup.ps1"), encoding="utf-8").read()
        ctl_txt = open(os.path.join(ROOT, "windows", "cbvpnctl.py"), encoding="utf-8").read()
        ck("cbvpnctl.py có VPN_CTL và cb-gen", 'VPN_CTL = "02/01r9"' in ctl_txt and "cb-gen: 2027010209" in ctl_txt)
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
