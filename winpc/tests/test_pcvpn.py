# -*- coding: utf-8 -*-
"""02/01r5 · #173 — Kiểm thử đơn vị winpc/agent/pcvpn.py (giả API + giả tệp, không tạo card, không tải mạng)."""
import errno
import hashlib
import http.server
import io
import json
import os
import shutil
import socket
import socketserver
import sys
import tempfile
import threading
import time
import zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
AGENT_DIR = os.path.abspath(os.path.join(HERE, "..", "agent"))
if AGENT_DIR not in sys.path:
    sys.path.insert(0, AGENT_DIR)

import pcvpn  # noqa: E402

OK = 0
FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", repr(extra)[:300])


def sha(b):
    return hashlib.sha256(b).hexdigest()


def make_zip(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


class FakeApi:
    """Máy chủ API cbvpn giả trên 127.0.0.1:<port>."""

    def __init__(self, khoa, ver=pcvpn.VPN_VER):
        self.khoa = khoa
        self.ver = ver
        self.alive = True
        self.may = {"on": False, "trang": "tat"}
        self.calls = []
        self.nuoc = [
            {"cc": "JP", "loai": "nhanh", "vpn": 12, "tor": 0, "ms": 80, "mbps": 35},
            {"cc": "DE", "loai": "cham", "vpn": 0, "tor": 90, "ms": 0, "mbps": 0},
        ]
        self.ip_n = 10
        parent = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def _send(self, code, obj):
                raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _auth(self):
                if self.headers.get("X-Khoa") != parent.khoa:
                    self._send(403, {"ok": False, "ma": "sai_mk"})
                    return False
                return True

            def do_GET(self):
                if not parent.alive:
                    self.connection.close()
                    return
                if not self._auth():
                    return
                parent.calls.append(("GET", self.path, None))
                if self.path == "/tt":
                    return self._send(200, {"ok": True, "ver": parent.ver, "chay": 5, "may": 1 if parent.may.get("on") else 0})
                if self.path == "/nuoc":
                    return self._send(200, {"ok": True, "t": int(time.time()), "nuoc": parent.nuoc})
                if self.path.startswith("/may"):
                    return self._send(200, {"ok": True, "may": parent.may})
                self._send(404, {"ok": False})

            def do_POST(self):
                if not parent.alive:
                    self.connection.close()
                    return
                if not self._auth():
                    return
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
                parent.calls.append(("POST", self.path, body))
                if self.path == "/dat":
                    parent.ip_n += 1
                    parent.may = {
                        "ten": "vps", "on": True, "cc": body["cc"], "ip": "203.0.113.%d" % parent.ip_n,
                        "loai": "vpn" if body["cc"] == "JP" else "tor", "ms": 82, "mbps": 35,
                        "tu": int(time.time()), "trang": "dang", "loi": "",
                        "xoay": body["xoay"], "phut": body["phut"], "ngat": body["ngat"], "ke": 0, "dem": 1,
                    }
                    return self._send(200, {"ok": True, "may": parent.may})
                if self.path == "/doi":
                    parent.ip_n += 1
                    parent.may["ip"] = "198.51.100.%d" % parent.ip_n
                    return self._send(200, {"ok": True, "may": parent.may})
                if self.path == "/cai":
                    for k in ("xoay", "phut", "ngat"):
                        if k in body:
                            parent.may[k] = body[k]
                    return self._send(200, {"ok": True, "may": parent.may})
                if self.path == "/bo":
                    parent.may = {"on": False, "trang": "tat"}
                    return self._send(200, {"ok": True})
                if self.path == "/mo":
                    return self._send(200, {"ok": True, "xoay": True})
                if self.path == "/tat":
                    parent.alive = False
                    return self._send(200, {"ok": True})
                self._send(404, {"ok": False})

        class Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
            daemon_threads = True

        self.srv = Srv(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


tmp = tempfile.mkdtemp(prefix="cb_pcvpn_test_")
orig_files = dict(pcvpn.FILES)
try:
    print("1. Hằng số & chặn tệp chưa ghim sha256")
    win_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "windows")
    sai = []
    for ten, ghim in sorted(pcvpn.FILES.items()):
        with open(os.path.join(win_dir, ten), "rb") as fh:
            if hashlib.sha256(fh.read()).hexdigest() != ghim:
                sai.append(ten)
    ck("VPN_VER = 02.01c và sha256 ghim của cả 4 tệp khớp tệp trong kho windows/",
       pcvpn.VPN_VER == "02.01c" and sorted(pcvpn.FILES) == ["cbtor.zip", "cbvpn-2012.exe", "cbvpn.exe", "wintun.dll"] and not sai, sai)
    pcvpn.FILES.update({"cbvpn.exe": "", "cbvpn-2012.exe": "", "cbtor.zip": ""})   # từ đây thử cảnh chưa phát hành
    logs = []
    v0 = pcvpn.PcVpn(os.path.join(tmp, "unrel"), logs.append)
    v0.api_port = 1  # không chạy
    try:
        v0.chuan_bi()
        unrel_err = ""
    except RuntimeError as e:
        unrel_err = str(e)
    ck("chuan_bi khi chưa ghim sha256 → báo chưa phát hành", unrel_err == pcvpn.MSG_UNRELEASED, unrel_err)
    r_get = v0.xu_ly({"do": "vpn", "v": "get", "_req": 7})
    ck("xu_ly get khi chưa ghim sha256 → ok:False, giữ _req, không bật ngầm",
       r_get.get("ok") is False and r_get.get("loi") == pcvpn.MSG_UNRELEASED and r_get.get("_req") == 7, r_get)

    print("2. chuan_bi: tải tệp đúng mã, chọn bản 2012 R2, giải nén zip an toàn, giữ khoá")
    b_exe = b"MZ-cbvpn-win10"
    b_exe12 = b"MZ-cbvpn-2012"
    b_win = b"MZ-wintun-dll"
    b_tor = make_zip({"tor/tor.exe": b"MZ-tor-bin", "tor/geoip": b"geo"})
    b_badzip = make_zip({"../escape.txt": b"evil"})
    pcvpn.FILES.update({
        "cbvpn.exe": sha(b_exe),
        "cbvpn-2012.exe": sha(b_exe12),
        "wintun.dll": sha(b_win),
        "cbtor.zip": sha(b_tor),
    })
    blobs = {
        "cbvpn.exe": b_exe,
        "cbvpn-2012.exe": b_exe12,
        "wintun.dll": b_win,
        "cbtor.zip": b_tor,
    }
    dl_hits = []

    def fake_tai(url, limit=pcvpn.MAX_FILE_BYTES):
        name = url.rsplit("/", 1)[-1]
        dl_hits.append(name)
        return blobs[name]

    v1 = pcvpn.PcVpn(os.path.join(tmp, "w10"), logs.append, tai=fake_tai)
    v1._legacy_override = False
    c1 = v1.chuan_bi()
    ck("Win10+: tải cbvpn.exe, wintun.dll, cbtor.zip và giải nén tor.exe",
       open(v1._p("cbvpn.exe"), "rb").read() == b_exe and os.path.isfile(v1._p("tor", "tor", "tor.exe"))
       and c1["tor_on"] is True and c1["tun"] is True and c1["thang"] == ["cloudblue.vn", "supabase.co"]
       and c1["nghi_phut"] == 0 and len(c1["khoa"]) == 48, c1)
    dl_hits.clear()
    c1b = v1.chuan_bi()
    ck("chuan_bi lần 2: không tải lại tệp đã khớp sha256 và giữ nguyên khoá",
       dl_hits == [] and c1b["khoa"] == c1["khoa"], (dl_hits, c1b["khoa"] == c1["khoa"]))

    v12 = pcvpn.PcVpn(os.path.join(tmp, "w2012"), logs.append, tai=fake_tai)
    v12._legacy_override = True
    v12._test_tor_runnable = lambda p: False
    c12 = v12.chuan_bi()
    ck("2012 R2: chọn cbvpn-2012.exe chép thành cbvpn.exe và tor.exe lỗi → tor_on=False",
       open(v12._p("cbvpn.exe"), "rb").read() == b_exe12 and c12["tor_on"] is False, c12)

    # Kiểm giải nén zip chặn path traversal
    zpath = os.path.join(tmp, "bad.zip")
    with open(zpath, "wb") as f:
        f.write(b_badzip)
    try:
        pcvpn._safe_extract_zip(zpath, os.path.join(tmp, "zout"))
        zip_blocked = False
    except ValueError:
        zip_blocked = True
    ck("_safe_extract_zip chặn đường dẫn '..'", zip_blocked)

    # Kiểm sai sha256 bị chặn trước khi đổi tên
    vbad = pcvpn.PcVpn(os.path.join(tmp, "badsha"), logs.append, tai=lambda u, limit=0: b"tampered")
    vbad._legacy_override = False
    try:
        vbad.chuan_bi()
        sha_blocked = False
    except ValueError:
        sha_blocked = True
    ck("tệp tải về sai sha256 → từ chối, không ghi cbvpn.exe",
       sha_blocked and not os.path.exists(vbad._p("cbvpn.exe")))

    print("3. goi(), bat(), khoá liên tiến trình & xu_ly()")
    vapi = pcvpn.PcVpn(os.path.join(tmp, "api"), logs.append, tai=fake_tai)
    vapi._legacy_override = False
    conf = vapi.chuan_bi()
    api = FakeApi(conf["khoa"])
    vapi.api_port = api.port
    try:
        # Bỏ qua proxy môi trường
        os.environ["HTTP_PROXY"] = "http://127.0.0.1:9"
        tt = vapi.goi("GET", "/tt")
        ck("goi GET /tt kèm X-Khoa thành công kể cả khi có HTTP_PROXY", tt.get("ok") is True and tt.get("ver") == pcvpn.VPN_VER, tt)
        api.khoa = "wrong"
        tt403 = vapi.goi("GET", "/tt")
        ck("sai X-Khoa → 403 sai_mk", tt403.get("ok") is False and tt403.get("ma") == "sai_mk", tt403)
        api.khoa = conf["khoa"]

        # xu_ly get
        rg = vapi.xu_ly({"do": "vpn", "v": "get", "nuoc": 1, "_req": 11})
        ck("xu_ly get trả đúng định dạng + danh sách nước + _req",
           rg.get("ok") is True and rg.get("on") is False and len(rg.get("nuoc", [])) == 2 and rg.get("_req") == 11, rg)
        rg0 = vapi.xu_ly({"do": "vpn", "v": "get", "nuoc": 0, "_req": 12})
        ck("xu_ly get nuoc=0 không kèm danh sách nước", rg0.get("ok") is True and "nuoc" not in rg0, rg0)

        # Kiểm định đầu vào dat
        ck("dat cc sai → sai_yc", vapi.xu_ly({"do": "vpn", "v": "dat", "cc": "JPN", "xoay": "giu", "phut": 15}).get("ma") == "sai_yc")
        ck("dat phut ngoài 5..240 → sai_yc", vapi.xu_ly({"do": "vpn", "v": "dat", "cc": "JP", "xoay": "phut", "phut": 3}).get("ma") == "sai_yc")

        # dat thành công khi card.json bat=true
        pcvpn._write_json_atomic(vapi._p("card.json"), {"bat": True, "ip": "192.0.2.10", "t": int(time.time()), "pid": 99999})
        rd = vapi.xu_ly({"do": "vpn", "v": "dat", "cc": "jp", "xoay": "phut", "phut": 10, "ngat": True, "_req": 21})
        sv = pcvpn._read_json(vapi._p("vpn.json"))
        ck("dat thành công: trả trạng thái + lưu vpn.json (mk 24 ký tự)",
           rd.get("ok") is True and rd.get("on") is True and rd.get("cc") == "JP" and rd.get("_req") == 21
           and sv.get("on") is True and len(sv.get("mk", "")) == 24, (rd, sv))
        gui_dat = [c for c in api.calls if c[1] == "/dat"][-1]
        ck("dat với ngat=True của app cũ → bỏ qua, gửi false, lưu false (#181)",
           rd.get("ngat") is False and sv.get("ngat") is False and '"ngat": true' not in json.dumps(gui_dat), (rd, sv, gui_dat))
        sv_cu = dict(sv, ngat=True); pcvpn._write_json_atomic(vapi._p("vpn.json"), sv_cu)
        rcu = vapi.xu_ly({"do": "vpn", "v": "get", "_req": 210})
        ck("vpn.json cũ còn ngat=True → trạng thái báo false (#181)", rcu.get("ok") is True and rcu.get("ngat") is False, rcu)

        # doi & cai
        rdoi = vapi.xu_ly({"do": "vpn", "v": "doi", "_req": 22})
        ck("doi đổi sang IP mới", rdoi.get("ok") is True and rdoi.get("ip") != rd.get("ip"), rdoi)
        rcai = vapi.xu_ly({"do": "vpn", "v": "cai", "xoay": "phien", "phut": 30, "ngat": False, "_req": 23})
        ck("cai ghi lại ngat=False vào vpn.json (#181)", pcvpn._read_json(vapi._p("vpn.json")).get("ngat") is False)
        ck("cai lưu cài đặt mới vào API và vpn.json",
           rcai.get("ok") is True and rcai.get("xoay") == "phien" and pcvpn._read_json(vapi._p("vpn.json")).get("xoay") == "phien", rcai)

        # mo() khi xoay == phien
        vapi._last_view = 0.0
        before_mo = len([c for c in api.calls if c[1] == "/mo"])
        vapi.mo()
        vapi.mo()  # gọi liền < 60s → bỏ qua
        after_mo = len([c for c in api.calls if c[1] == "/mo"])
        ck("mo() gửi POST /mo khi đủ 60 giây và bỏ qua nếu gọi liền", after_mo == before_mo + 1, (before_mo, after_mo))

        # dat khi card.json không mở được → /bo, xoá vpn.json, báo lỗi MSG_NO_CARD
        pcvpn._write_json_atomic(vapi._p("card.json"), {"bat": False, "loi": "wintun fail", "t": int(time.time())})
        orig_wait = vapi._wait_card_on
        vapi._wait_card_on = lambda timeout=8.0: orig_wait(timeout=0.3)
        rnc = vapi.xu_ly({"do": "vpn", "v": "dat", "cc": "DE", "xoay": "giu", "phut": 15, "_req": 24})
        vapi._wait_card_on = orig_wait
        ck("card không mở được → gọi /bo, xoá vpn.json, trả câu lỗi chuẩn",
           rnc.get("ok") is False and rnc.get("loi") == pcvpn.MSG_NO_CARD and not os.path.exists(vapi._p("vpn.json"))
           and any(c[1] == "/bo" for c in api.calls), rnc)

        # tat kể cả khi tiến trình không trả lời
        api.alive = False
        rtat = vapi.xu_ly({"do": "vpn", "v": "tat", "_req": 25})
        ck("tat luôn thành công kể cả khi tiến trình không trả lời", rtat.get("ok") is True and rtat.get("on") is False, rtat)

        # canh(): rảnh 10 phút khi không bật → /tat
        api.alive = True
        vapi._last_seen = time.time() - 700
        with open(vapi._p("seen.t"), "w", encoding="ascii") as f:
            f.write("%.0f\n" % (time.time() - 700))
        vapi.canh()
        ck("canh(): không bật + rảnh > 10 phút → gọi POST /tat",
           any(c[1] == "/tat" for c in api.calls) and not api.alive)

        # canh(): vpn.json on=True mà chết → bật lại + giãn bậc khi hỏng
        pcvpn._write_json_atomic(vapi._p("vpn.json"), {"on": True, "cc": "JP", "xoay": "giu", "phut": 15, "ngat": False, "mk": "A" * 24})
        vapi.bat = lambda: (False, "fail")
        vapi.canh()
        ck("canh(): tiến trình chết, bật lỗi → giãn 30 giây, không ném lỗi",
           vapi._fail_cnt == 1 and vapi._next_try > time.time() + 20)

        # Kiểm nhật ký không lộ khoá / mk
        joined_logs = "\n".join(logs)
        ck("nhật ký không chứa khoá hoặc mk", conf["khoa"] not in joined_logs and sv["mk"] not in joined_logs)

        # Khoá liên tiến trình hết hạn 90s tự gỡ
        lk_path = vapi._p("stale.lock")
        with open(lk_path, "w", encoding="ascii") as f:
            f.write("123 0\n")
        os.utime(lk_path, (time.time() - 120, time.time() - 120))
        with pcvpn._FileLock(lk_path, ttl=90.0, wait=2.0):
            got_lock = True
        ck("khoá liên tiến trình cũ > 90 giây tự gỡ và lấy lại được", got_lock and not os.path.exists(lk_path))
    finally:
        os.environ.pop("HTTP_PROXY", None)
        api.close()

    print("4. gan_card(goc): gắn source_address card vật lý + bỏ qua nội bộ + lùi khi lỗi gắn")
    gdir = os.path.join(tmp, "gan")
    os.makedirs(os.path.join(gdir, "vpn"), exist_ok=True)
    pcvpn._write_json_atomic(os.path.join(gdir, "vpn", "card.json"), {"bat": True, "ip": "198.51.100.5", "t": time.time()})

    calls = []
    fail_mode = [None]
    real_orig = socket.create_connection

    def fake_create_conn(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None, *args, **kwargs):
        calls.append((address, source_address))
        if fail_mode[0] == "bind" and source_address is not None:
            raise OSError(errno.EADDRNOTAVAIL if hasattr(errno, "EADDRNOTAVAIL") else 10049, "cannot assign")
        if fail_mode[0] == "other":
            raise ConnectionRefusedError("refused")
        return "OK_SOCK"

    pcvpn._ORIG_CREATE_CONN = None
    socket.create_connection = fake_create_conn
    try:
        pcvpn.gan_card(gdir)
        socket.create_connection(("203.0.113.1", 443))
        ck("đích ngoài + card.json tươi → gắn source_address=(card_ip, 0)",
           calls[-1] == (("203.0.113.1", 443), ("198.51.100.5", 0)), calls[-1])

        socket.create_connection(("127.0.0.1", 12097))
        socket.create_connection(("192.168.1.5", 80))
        socket.create_connection(("10.0.0.2", 80))
        ck("loopback / mạng nội bộ → KHÔNG gắn source_address",
           all(sa is None for _, sa in calls[-3:]), calls[-3:])

        socket.create_connection(("203.0.113.1", 443), source_address=("1.2.3.4", 0))
        ck("bên gọi tự truyền source_address → giữ nguyên", calls[-1][1] == ("1.2.3.4", 0), calls[-1])

        calls.clear()
        fail_mode[0] = "bind"
        res_fb = socket.create_connection(("203.0.113.1", 443))
        ck("lỗi gắn địa chỉ (EADDRNOTAVAIL/10049) → nối lại bình thường",
           res_fb == "OK_SOCK" and len(calls) == 2 and calls[0][1] == ("198.51.100.5", 0) and calls[1][1] is None, calls)

        calls.clear()
        fail_mode[0] = "other"
        try:
            socket.create_connection(("203.0.113.1", 443))
            reraised = False
        except ConnectionRefusedError:
            reraised = True
        ck("lỗi khác (ConnectionRefusedError) → ném nguyên, không nối lại", reraised and len(calls) == 1, calls)

        # card.json cũ > 30s → không gắn
        fail_mode[0] = None
        pcvpn._write_json_atomic(os.path.join(gdir, "vpn", "card.json"), {"bat": True, "ip": "198.51.100.5", "t": time.time() - 60})
        pcvpn._GAN_CACHE_T = 0.0
        socket.create_connection(("203.0.113.1", 443))
        ck("card.json cũ > 30 giây → không gắn", calls[-1][1] is None, calls[-1])
    finally:
        socket.create_connection = real_orig
        pcvpn._ORIG_CREATE_CONN = None

    print("5. Nối pcremote._on_macro do='vpn'")
    import pcremote  # noqa: E402
    sent = []

    class FakeConn:
        def send(self, t, payload=b""):
            sent.append((t, json.loads(payload.decode("utf-8"))))

    rm = pcremote.Remote(lambda: None, lambda *a: None, pcremote.NullIO(), lambda: None)
    rm.vpn = None
    rm._on_macro(FakeConn(), json.dumps({"do": "vpn", "v": "get", "_req": 99}).encode("utf-8"))
    time.sleep(0.15)
    ck("pcremote thiếu pcvpn → trả err:UNKNOWN kèm _req",
       len(sent) == 1 and sent[0][0] == pcremote.S_MACRO and sent[0][1] == {"ok": False, "err": "UNKNOWN", "_req": 99}, sent)

    print("6. 02.01c: tải sẵn lúc rảnh, thay file không cần tắt trước, nhớ danh sách nước, mã XT (#183 #184)")
    g6 = os.path.join(tmp, "g6")
    exe6, wt6, zip6 = b"exe-moi", b"wintun-moi", make_zip({"tor/tor.exe": b"tor"})
    pcvpn.FILES.clear()
    pcvpn.FILES.update({"cbvpn.exe": sha(exe6), "cbvpn-2012.exe": sha(b"2012"), "wintun.dll": sha(wt6), "cbtor.zip": sha(zip6)})
    kho6 = {"cbvpn.exe": exe6, "wintun.dll": wt6, "cbtor.zip": zip6}
    lan6, hong6 = [], [0]

    def tai6(url, limit=0):
        fn = url.rsplit("/", 1)[-1]
        lan6.append(fn)
        if hong6[0] > 0:
            hong6[0] -= 1
            raise OSError("rot mang")
        return kho6[fn]

    sleep0 = pcvpn.time.sleep
    v6 = pcvpn.PcVpn(g6, tai=tai6)
    v6._legacy_override = False
    v6.api_port = 1                                  # chưa có gì chạy
    hen = v6._san_t - time.time()
    ck("hẹn tải sẵn rải trong 20 giây – 10 phút", 15 < hen <= 600, hen)
    v6.canh()
    ck("chưa tới giờ hẹn → chưa tải gì", not lan6)
    v6._san_t = 0
    v6.canh()
    ck("tới giờ → tải sẵn đủ 3 tệp, chưa bật gì", v6._san_xong and sorted(lan6) == ["cbtor.zip", "cbvpn.exe", "wintun.dll"], lan6)
    v6.canh()
    ck("không tải lại lần 2", len(lan6) == 3)
    v6.chuan_bi()
    ck("bật lần đầu dùng ngay tệp đã tải sẵn, không tải thêm", len(lan6) == 3 and v6._tor_du(), lan6)
    pcvpn.time.sleep = lambda s: None
    try:
        kho6["cbvpn.exe"] = b"exe-moi-hon"
        pcvpn.FILES["cbvpn.exe"] = sha(b"exe-moi-hon")
        hong6[0] = 2
        v6.tai_san()
        ck("rớt mạng 2 lần → tự tải lại tới khi được", open(v6._p("cbvpn.exe"), "rb").read() == b"exe-moi-hon" and not hong6[0])
        pcvpn.FILES["cbvpn.exe"] = sha(b"ban-nua")
        kho6["cbvpn.exe"] = b"sai-noi-dung"
        try:
            v6.tai_san()
            sai = False
        except ValueError:
            sai = True
        ck("tệp sai mã → từ chối, bản đang có vẫn nguyên", sai and open(v6._p("cbvpn.exe"), "rb").read() == b"exe-moi-hon")
    finally:
        pcvpn.time.sleep = sleep0

    api6 = FakeApi("K" * 48)
    api6.nuoc = [{"cc": c, "loai": "nhanh", "vpn": 3, "tor": 0, "ms": 90, "mbps": 30, "rbx": True} for c in ("JP", "KR", "TH")]
    v6.api_port, v6._khoa = api6.port, "K" * 48
    api6.ver = "ban-cu"
    r6, _ = v6.bat()
    ck("có bản mới mà chưa tải được → dùng tiếp bản đang chạy, không tắt", r6 and api6.alive and not any(c[1] == "/tat" for c in api6.calls), api6.calls)
    api6.ver = pcvpn.VPN_VER
    g1 = v6.xu_ly({"v": "get"})
    ck("danh sách nước không lộ trường nội bộ", len(g1["nuoc"]) == 3 and not any("rbx" in x for x in g1["nuoc"]), g1)
    api6.may = {"on": True, "cc": "JP", "chon": "XR", "trang": "dang"}
    ck("« IP tốt nhất » gửi cho web / app bằng mã XT", v6.xu_ly({"v": "get", "nuoc": 0}).get("chon") == "XT")
    v6._wait_card_on = lambda timeout=8.0: (True, "")
    v6.xu_ly({"v": "dat", "cc": "XT"})
    ck("web / app gửi XT hay XR đều được", [c[2]["cc"] for c in api6.calls if c[1] == "/dat"] == ["XR"] and v6._read_saved().get("cc") == "XR")
    v6._bat_bg = lambda: None
    api6.close()
    v6.api_port = 1
    t6 = time.time()
    g2 = v6.xu_ly({"v": "get"})
    ck("công cụ chưa chạy → trả lời nhanh, có ngay danh sách đã nhớ", time.time() - t6 < 2 and len(g2["nuoc"]) == 3 and "dang_bat" not in g2 and g2["chon"] == "XT" and g2["trang"] == "noi", g2)
    os.remove(v6._p("nuoc_nho.json"))
    g3 = v6.xu_ly({"v": "get"})
    ck("chưa từng có danh sách → báo đang khởi động", g3.get("dang_bat") is True and g3["nuoc"] == [])
    goi6, bat6 = [], []
    v6.bat = lambda: (bat6.append(1), (True, ""))[1]
    v6.goi = lambda m, p, b=None, timeout=15: (goi6.append(p), {"ok": False, "ma": "tat"} if p == "/doi" else {"ok": True, "may": {"on": True, "cc": "JP"}})[1]
    r7 = v6.xu_ly({"v": "doi"})
    ck("đổi IP lúc công cụ vừa chết → tự bật lại rồi nối", r7.get("ok") and bat6 == [1] and goi6 == ["/doi", "/dat"], (r7, goi6))
    ck("câu lỗi không có tên game", pcvpn._cau_loi_pc({"ma": "het_may"}, "XR") == "Chưa tìm được IP phù hợp, thử lại sau ít phút.")
    lk = os.path.join(g6, "k.lock")
    open(lk, "w").write("999999999 1.0\n")
    os.utime(lk, (time.time() - 5, time.time() - 5))
    t6 = time.time()
    with pcvpn._FileLock(lk, ttl=240, wait=5):
        pass
    ck("nơi giữ khoá đã chết → lấy khoá ngay", time.time() - t6 < 2)
finally:
    pcvpn.FILES.clear()
    pcvpn.FILES.update(orig_files)
    shutil.rmtree(tmp, ignore_errors=True)

print("\n== %d đạt · %d hỏng" % (OK, FAIL))
sys.exit(0 if FAIL == 0 else 1)
