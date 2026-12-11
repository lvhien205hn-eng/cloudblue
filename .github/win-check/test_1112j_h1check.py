# -*- coding: utf-8 -*-
"""11/12j · #104–#106 TRẠM TRUNG CHUYỂN NHÀ h1 — giữ cổng UDP qua UPnP · stat v2 · đổi máy / 2 máy cùng chạy · nút 🔎 Kiểm tra lại ·
   máy chủ chỉ đi UDP qua trạm nhà khi STUN trả lời · `vnrelay.py --probe-home` (CBPROBE) · cloudphoned gửi seen u / same · cpapi relaycheck.
   KHÔNG đụng mạng / modem thật: modem UPnP giả (http.server 127.0.0.1), SSDP tiêm hàm, web / DoH / GitHub giả; không chạm C:\\blue.
   Chỉ dùng IP tài liệu (192.0.2.x / 198.51.100.x / 203.0.113.x — RFC 5737) và IP LAN mẫu 10.0.0.x.
   Chạy: python3 .github/win-check/test_1112j_h1check.py"""
import ast
import calendar
import contextlib
import http.server
import importlib.util
import io
import json
import os
import re
import shutil
import socket
import ssl
import sys
import tempfile
import threading
import time
import types
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", str(extra)[:1500], flush=True)


def quiet(fn, *a, **k):
    buf = io.StringIO()
    r = e = None
    with contextlib.redirect_stdout(buf):
        try:
            r = fn(*a, **k)
        except Exception as x:
            e = x
    return r, e, buf.getvalue()


def load(name, path, home):
    os.environ["CB_HOME"] = home
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


IP1, IP2 = "203.0.113.11", "198.51.100.22"            # IP công khai của trạm (giả) · IP khác
LAN, LAN2, OLDLAN, OTHER = "10.0.0.5", "10.0.0.77", "10.0.0.7", "10.0.0.9"
NOTLAN = "192.0.2.90"                                  # TEST-NET (không phải IP LAN) → bỏ đoán modem, không đụng mạng thật
SB_KEY = "sb-service-secret-test-only"
TOKH = "ma-frp-tram-nha-bi-mat"
PL = {"port": 7000, "ws_base": 18000, "tls_base": 19000, "wss_path": "/v2/stream", "frp_ver": "0.72.0", "frp_sha": "a" * 64}
PUB_RX = re.compile(r"(?<![\d.])(203\.0\.113|198\.51\.100|192\.0\.2)\.\d{1,3}(?![\d])")
C1 = {"MAY_CHINH": "1", "SUPABASE_URL": "https://web.example", "SUPABASE_SERVICE_KEY": SB_KEY, "HOME_LAN_IP": LAN}
T0 = 1797000000

home = tempfile.mkdtemp(prefix="hr1112j-")
HR = load("homerelay_j", os.path.join(ROOT, "windows", "homerelay.py"), home)
HR.set_home(home)
# Chốt an toàn cho CẢ bài thử: không SSDP thật, không đoán modem thật, không DoH / GitHub / 1.1.1.1 thật
HR.ssdp_search = lambda *a, **k: []
HR.detect_lan_ip = lambda: NOTLAN
UPNP_WAN_REAL = HR.upnp_wan_ip                         # 12/12a: giữ bản thật để thử riêng (luôn qua modem giả)
HR.upnp_wan_ip = lambda *a, **k: None
HR.dns_check = lambda *a, **k: None
HR.latest_gen = lambda c: None
HR.detect_public_ip = lambda: IP1
HR.cf_trace_ip = lambda *a, **k: IP1
SRC = open(os.path.join(ROOT, "windows", "homerelay.py"), encoding="utf-8").read()


# ------------------------------------------------------------------ modem UPnP giả (MiniUPnPd thu nhỏ) trên 127.0.0.1
DESC = ('<?xml version="1.0"?><root xmlns="urn:schemas-upnp-org:device-1-0"><device><deviceType>urn:schemas-upnp-org:device:InternetGatewayDevice:1'
        '</deviceType><deviceList><device><deviceList><device><serviceList><service><serviceType>urn:schemas-upnp-org:service:WANIPConnection:1'
        '</serviceType><controlURL>%s</controlURL></service></serviceList></device></deviceList></device></deviceList></device></root>')
ST = "urn:schemas-upnp-org:service:WANIPConnection:1"


class IGD:
    def __init__(s):
        s.table, s.order, s.calls, s.fail_add = {}, [], [], None
        s.flaky, s.strict, s.no_del = {}, False, set()       # 12/12a: cổng rớt kết nối N lần · 718 cả khi trỏ đúng máy · không cho xoá (606)
        igd = s

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path == "/rootDesc.xml":
                    b = (DESC % "/ctl/IPConn").encode()
                elif self.path == "/evil.xml":                 # controlURL tuyệt đối trỏ ra Internet → bộ giữ cổng phải bỏ
                    b = (DESC % "http://203.0.113.5:5000/ctl/IPConn").encode()
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/xml")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                req = self.rfile.read(n).decode("utf-8")
                act = (self.headers.get("SOAPAction") or "").strip().strip('"').split("#")[-1]
                code, out = igd.handle(act, dict(re.findall(r"<(New\w+)>([^<]*)</\1>", req)))
                if code == -1:                                 # modem bận: đóng kết nối không trả lời → máy trạm thấy lỗi mạng (mã 0)
                    self.close_connection = True
                    return
                if code == 200:
                    b = ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><u:%sResponse xmlns:u="%s">%s'
                         '</u:%sResponse></s:Body></s:Envelope>' % (act, ST, "".join("<%s>%s</%s>" % (k, v, k) for k, v in out.items()), act)).encode()
                    self.send_response(200)
                else:
                    b = ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><s:Fault><faultcode>s:Client'
                         '</faultcode><faultstring>UPnPError</faultstring><detail><UPnPError xmlns="urn:schemas-upnp-org:control-1-0"><errorCode>%d'
                         '</errorCode><errorDescription>x</errorDescription></UPnPError></detail></s:Fault></s:Body></s:Envelope>' % code).encode()
                    self.send_response(500)
                self.send_header("Content-Type", 'text/xml; charset="utf-8"')
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

        s.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=s.srv.serve_forever, daemon=True).start()
        s.url = "http://127.0.0.1:%d" % s.srv.server_address[1]
        s.loc = s.url + "/rootDesc.xml"

    def handle(s, act, a):
        key = (int(a.get("NewExternalPort") or 0), a.get("NewProtocol") or "")
        s.calls.append((act, key[0]))
        if act == "AddPortMapping":
            if s.fail_add:
                return s.fail_add, {}
            if s.flaky.get(key[0], 0) > 0:
                s.flaky[key[0]] -= 1
                return -1, {}
            cur = s.table.get(key)
            if cur and (s.strict or cur["client"] != a.get("NewInternalClient")):
                return 718, {}
            if not cur:
                s.order.append(key)
            s.table[key] = {"client": a.get("NewInternalClient"), "iport": int(a.get("NewInternalPort") or 0), "desc": a.get("NewPortMappingDescription"),
                            "lease": int(a.get("NewLeaseDuration") or 0), "en": a.get("NewEnabled")}
            return 200, {}
        if act == "GetSpecificPortMappingEntry":
            cur = s.table.get(key)
            if not cur:
                return 714, {}
            return 200, {"NewInternalPort": cur["iport"], "NewInternalClient": cur["client"], "NewEnabled": cur["en"],
                         "NewPortMappingDescription": cur["desc"], "NewLeaseDuration": cur["lease"]}
        if act == "DeletePortMapping":
            if key not in s.table:
                return 714, {}
            if key[0] in s.no_del:
                return 606, {}
            del s.table[key]
            s.order.remove(key)
            return 200, {}
        if act == "GetGenericPortMappingEntry":
            i = int(a.get("NewPortMappingIndex") or 0)
            if i >= len(s.order):
                return 713, {}
            k = s.order[i]
            cur = s.table[k]
            return 200, {"NewRemoteHost": "", "NewExternalPort": k[0], "NewProtocol": k[1], "NewInternalPort": cur["iport"],
                         "NewInternalClient": cur["client"], "NewEnabled": cur["en"], "NewPortMappingDescription": cur["desc"],
                         "NewLeaseDuration": cur["lease"]}
        if act == "GetExternalIPAddress":
            return 200, {"NewExternalIPAddress": IP1}
        return 401, {}

    def put(s, port, client, desc, proto="UDP"):
        key = (port, proto)
        if key not in s.table:
            s.order.append(key)
        s.table[key] = {"client": client, "iport": port, "desc": desc, "lease": 0, "en": "1"}

    def n(s, act):
        return sum(1 for x in s.calls if x[0] == act)

    def close(s):
        s.srv.shutdown()
        s.srv.server_close()


print("1. Bản · số đời · dải TURN mặc định 128 cổng · bảng mở cổng mới (TCP mở tay, UDP qua UPnP)")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d{8,12})", s).group(1))
VNR = open(os.path.join(ROOT, "windows", "vnrelay.py"), encoding="utf-8").read()
CPD = open(os.path.join(ROOT, "cloudphoned.py"), encoding="utf-8").read()
CPA = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read()
SUA = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
ck("homerelay 12/12a · cb-gen ≥ 2026121202 · vnrelay / cloudphoned / cpapi cb-gen ≥ 2026121201 (máy chủ tự nhận bản mới)",
   HR.HOMERELAY_VER == "12/12a" and gen(SRC) >= 2026121202 and gen(VNR) >= 2026121201 and gen(CPD) >= 2026121201 and gen(CPA) >= 2026121201,
   (HR.HOMERELAY_VER, gen(SRC), gen(VNR), gen(CPD), gen(CPA)))
ck("dấu bản sua-tat-ca vẫn có trong file mới (VNRELAY_VER 06/12e · cloudphoned bản 10/12z · cpapi bản 10/12j) → sua-tat-ca cài được ngay",
   'VNRELAY_VER = "06/12e"' in VNR and "cloudphoned bản 10/12z" in CPD and "cpapi bản 10/12j" in CPA
   and all(m in SUA for m in ('"cloudphoned bản 10/12z"', "'VNRELAY_VER = \"06/12e\"'", '"cpapi bản 10/12j"')))
cfg = HR.cfg_of(C1)
ck("dải TURN mặc định 40000-40127 · HOME_LAN_IP chỉ nhận IP LAN · HOME_UPNP mặc định bật · HOME_IGD chỉ nhận http + IP LAN",
   (cfg["turn_min"], cfg["turn_max"]) == (40000, 40127) and cfg["lan_want"] == LAN and cfg["upnp"] is True
   and HR.cfg_of(dict(C1, HOME_LAN_IP=IP1))["lan_want"] is None and HR.cfg_of(dict(C1, HOME_UPNP="0"))["upnp"] is False
   and HR.cfg_of(dict(C1, HOME_IGD="http://10.0.0.1:5000/rootDesc.xml"))["igd_url"] == "http://10.0.0.1:5000/rootDesc.xml"
   and HR.cfg_of(dict(C1, HOME_IGD="http://203.0.113.5:5000/x.xml"))["igd_url"] == "", cfg)
mt = HR.modem_table(PL, cfg, LAN)
ck("bảng mở cổng: TCP 7000 · 80 · 443 · 19001-19099 mở tay → IP LAN · UDP 3478 · 19001-19099 · 40000-40127 = bật UPnP (trạm tự mở) · nhắc BIOS",
   "TCP      7000" in mt and "19001-19099" in mt and "UPnP" in mt and "40000-40127" in mt and "Restore on AC Power Loss" in mt and "TCP+UDP" not in mt, mt)

print("2. Modem UPnP: tìm modem (chỉ IP LAN) · thêm đủ · 718 không xoá · lấy lại cổng của trạm cũ · dọn thừa · kiểm nhanh 60 giây · modem khởi động lại")
igd = IGD()
ssdp = lambda *a, **k: [igd.loc]
g = HR.igd_find(ssdp=ssdp)
ck("igd_find: SSDP (tiêm) → đọc mô tả → controlURL WANIPConnection:1",
   g == {"ctrl": igd.url + "/ctl/IPConn", "st": ST, "loc": igd.loc}, g)
ck("máy lạ trả SSDP trỏ ra Internet / https / controlURL tuyệt đối ra ngoài → bỏ (không gọi)",
   HR.igd_find(locs=["http://203.0.113.5:5000/rootDesc.xml"]) is None and HR.igd_find(locs=["https://10.0.0.1/rootDesc.xml"]) is None
   and HR.igd_find(locs=[igd.url + "/evil.xml"]) is None)
os.makedirs(HR.HR, exist_ok=True)
open(os.path.join(HR.HR, "frps.toml"), "w").write("# trạm đã setup\n")
igd.put(3478, "127.0.0.1", "CloudBlue UDP 3478")              # 228 cổng thêm tay 11/12 (mô tả cũ) → cập nhật mô tả mới
igd.put(19005, OTHER, "Parsec")                               # thiết bị khác của chủ shop giữ 1 cổng cần → CHỈ đếm, không xoá
igd.put(19006, OLDLAN, "CloudBlue h1 UDP 19006")              # máy trạm CŨ (đã thay) → lấy lại cho máy này
igd.put(40500, "127.0.0.1", "CloudBlue h1 UDP 40500")         # của mình, cổng không còn cần (dải TURN cũ) → dọn
igd.put(40501, "127.0.0.1", "Game")                           # không phải của mình → giữ
igd.put(40502, OLDLAN, "CloudBlue h1 UDP 40502")              # của trạm cũ, cổng không còn cần, trỏ máy khác → giữ (chỉ dọn mapping trỏ máy này)
igd.put(19007, OTHER, "NAS", proto="TCP")                     # TCP của thiết bị khác → không đụng
HR.random = types.SimpleNamespace(choice=lambda seq: 19010)
st = {}
u, e, out = quiet(HR.upnp_step, C1, cfg, PL, st, now=T0, ssdp=ssdp)
want = [3478] + list(range(19001, 19100)) + list(range(40000, 40128))
mine = [p for p in want if p != 19005]
ck("lượt đầy đủ: 228 cổng cần · giữ được 227 (thiếu 19005) · xung đột 1 · ok False · thời hạn 0 · mô tả 'CloudBlue h1 UDP <cổng>' · trỏ máy này",
   e is None and u["want"] == 228 and u["n"] == 227 and u["conflict"] == 1 and u["ok"] is False and u["igd"] is True
   and all(igd.table[(p, "UDP")]["client"] == "127.0.0.1" and igd.table[(p, "UDP")]["lease"] == 0
           and igd.table[(p, "UDP")]["desc"] == "CloudBlue h1 UDP %d" % p and igd.table[(p, "UDP")]["iport"] == p for p in mine), (u, e, out[-300:]))
ck("718 ở cổng của thiết bị khác → KHÔNG xoá / sửa (Parsec 19005 → 10.0.0.9 còn nguyên) · TCP của thiết bị khác không đụng",
   igd.table[(19005, "UDP")] == {"client": OTHER, "iport": 19005, "desc": "Parsec", "lease": 0, "en": "1"}
   and igd.table[(19007, "TCP")]["desc"] == "NAS" and not any(x == ("DeletePortMapping", 19005) for x in igd.calls))
ck("cổng của trạm CŨ (mô tả CloudBlue h1, trỏ IP khác) → xoá + thêm lại cho máy này · mô tả cũ 'CloudBlue UDP' → cập nhật",
   igd.table[(19006, "UDP")]["client"] == "127.0.0.1" and ("DeletePortMapping", 19006) in igd.calls
   and igd.table[(3478, "UDP")]["desc"] == "CloudBlue h1 UDP 3478")
ck("dọn thừa: CHỈ mapping 'CloudBlue h1' trỏ máy này mà cổng không còn cần (40500) · giữ 'Game' 40501 · giữ 40502 trỏ máy khác",
   (40500, "UDP") not in igd.table and igd.table[(40501, "UDP")]["desc"] == "Game" and igd.table[(40502, "UDP")]["client"] == OLDLAN
   and [x for x in igd.calls if x[0] == "DeletePortMapping"] == [("DeletePortMapping", 19006), ("DeletePortMapping", 40500)], igd.calls[-6:])
ck("nhật ký UPnP ghi số cổng + xung đột · không có IP công khai", "UPnP: giữ 227/228" in out and "1 cổng bị thiết bị khác giữ" in out
   and not PUB_RX.search(out), out[-400:])
igd.calls.clear()
u2 = HR.upnp_step(C1, cfg, PL, st, now=T0 + 60)
ck("60 giây sau: kiểm nhanh ĐÚNG 2 cổng (3478 + 1 cổng ngẫu nhiên) · không thêm lại · giữ số của lượt đầy đủ",
   [x[0] for x in igd.calls] == ["GetSpecificPortMappingEntry"] * 2 and [x[1] for x in igd.calls] == [3478, 19010]
   and (u2["n"], u2["conflict"], u2["ok"], u2["t"]) == (227, 1, False, T0 + 60), (igd.calls, u2))
del igd.table[(19005, "UDP")]
igd.order.remove((19005, "UDP"))
for k in list(igd.table):                                     # modem khởi động lại → MiniUPnPd mất hết cổng UPnP
    if k[1] == "UDP":
        del igd.table[k]
        igd.order.remove(k)
igd.calls.clear()
u3 = HR.upnp_step(C1, cfg, PL, st, now=T0 + 120)
ck("modem khởi động lại (mất hết cổng UDP): lượt kiểm nhanh thấy thiếu 3478 → thêm lại ĐỦ 228/228 · ok True",
   igd.calls[0] == ("GetSpecificPortMappingEntry", 3478) and igd.n("AddPortMapping") == 228 and u3["ok"] is True and u3["n"] == 228
   and u3["conflict"] == 0 and all((p, "UDP") in igd.table for p in want), (igd.calls[:3], u3))
igd.calls.clear()
HR.upnp_step(C1, cfg, PL, st, now=T0 + 180)
n_quick = igd.n("AddPortMapping")
igd.calls.clear()
HR.upnp_step(C1, cfg, PL, st, now=T0 + 120 + HR.UPNP_FULL_S)
n_full = igd.n("AddPortMapping")
igd.calls.clear()
HR.upnp_step(C1, cfg, PL, st, now=T0 + 121 + HR.UPNP_FULL_S, force=True)
ck("đủ cổng → kiểm nhanh không thêm · 30 phút → thêm lại tất cả · force (IP đổi / Kiểm tra lại) → thêm lại ngay",
   n_quick == 0 and n_full == 228 and igd.n("AddPortMapping") == 228, (n_quick, n_full, igd.n("AddPortMapping")))
igd.table[(19050, "UDP")]["client"] = OTHER                   # thiết bị khác chiếm 1 cổng (kiểm nhanh trúng cổng đó → làm lượt đầy đủ)
HR.random = types.SimpleNamespace(choice=lambda seq: 19050)
igd.calls.clear()
u4 = HR.upnp_step(C1, cfg, PL, st, now=T0 + 200 + HR.UPNP_FULL_S)
ck("kiểm nhanh thấy cổng đang trỏ máy khác → lượt đầy đủ · cổng đó (mô tả của mình nhưng máy khác) được lấy lại",
   igd.n("AddPortMapping") >= 228 and igd.table[(19050, "UDP")]["client"] == "127.0.0.1" and u4["ok"] is True, u4)
HR.random = types.SimpleNamespace(choice=lambda seq: 19010)
igd.calls.clear()
u5 = HR.upnp_step(HR.cfg_of(dict(C1, HOME_UPNP="0")) and C1, HR.cfg_of(dict(C1, HOME_UPNP="0")), PL, {}, now=T0)
u6 = HR.upnp_step(C1, cfg, PL, {}, now=T0, yield_=True)
os.rename(os.path.join(HR.HR, "frps.toml"), os.path.join(HR.HR, "frps.toml.x"))
u7 = HR.upnp_step(C1, cfg, PL, {}, now=T0, ssdp=ssdp)
os.rename(os.path.join(HR.HR, "frps.toml.x"), os.path.join(HR.HR, "frps.toml"))
ck("HOME_UPNP=0 → không gọi modem (on False) · đang nhường máy khác → không gọi (err yield) · máy CHƯA setup trạm (không frps.toml) → không gọi",
   not igd.calls and u5["on"] is False and u5["err"] == "off" and u6["err"] == "yield" and u6["ok"] is None
   and "chưa setup" in u7["err"] and u7["ok"] is None, (igd.calls, u5, u6, u7))
igd.fail_add = 501
igd.calls.clear()
u8, e8, out8 = quiet(HR.upnp_step, C1, cfg, PL, {}, now=T0, force=True, ssdp=ssdp)
igd.fail_add = None
ck("modem từ chối liên tục → dừng lượt sau 20 lỗi liền (không gửi 228 lệnh) · ok False · err ghi rõ",
   igd.n("AddPortMapping") == 20 and u8["ok"] is False and "20 lỗi liền" in u8["err"], (igd.n("AddPortMapping"), u8))
cfg_big = HR.cfg_of(dict(C1, HOME_TURN_MAX="40400"))
pp, cap = HR.upnp_ports(PL, cfg_big)
u9 = HR.upnp_step(C1, cfg_big, PL, {}, now=T0, force=True, ssdp=ssdp)
ck("dải TURN > 256 cổng → chỉ giữ 256 cổng đầu · err 'cap'", cap is True and len(pp) == 1 + 99 + 256 and u9["err"] == "cap" and u9["want"] == 356, u9)
igd2 = IGD()
st2 = {}
HR.upnp_step(C1, cfg, PL, st2, now=T0, ssdp=lambda *a, **k: [igd2.loc])
igd2.close()
u10, e10, _ = quiet(HR.upnp_step, C1, cfg, PL, st2, now=T0 + 60, ssdp=lambda *a, **k: [igd2.loc])
ck("modem tắt / mất mạng LAN → igd False · ok False · lời 'không thấy modem UPnP' · không văng lỗi",
   e10 is None and u10["igd"] is False and u10["ok"] is False and "không thấy modem UPnP" in u10["err"], (u10, e10))
ck("stat.upnp chỉ có số + lời ngắn (không IP công khai)", not PUB_RX.search(json.dumps([u, u3, u8, u10], ensure_ascii=False)))

print("2b. 12/12a: modem bận giữa loạt lệnh → thử lại NGAY trong lượt · lỗi kéo dài → lượt sau giãn dần 1→30 phút · kiểm nhanh bỏ cổng chưa mở được")
HR.UPNP_RETRY_WAIT = (0, 0)                                   # bài thử không ngủ thật
igd3 = IGD()
ss3 = lambda *a, **k: [igd3.loc]
igd3.flaky = {40119: 1, 19050: 2}                             # máy trạm thật 12/12: 226/228 · URLError ở 40119 (modem rớt kết nối giữa loạt 228 lệnh)
st3 = {}
u11, e11, out11 = quiet(HR.upnp_step, C1, cfg, PL, st3, now=T0, ssdp=ss3)
ck("cổng rớt kết nối giữa loạt → thử lại trong CÙNG lượt (2 lần) → đủ 228/228 · ok True · err rỗng · nhật ký 'thử lại được 2' · skip rỗng",
   e11 is None and u11["n"] == 228 and u11["ok"] is True and u11["err"] == "" and igd3.n("AddPortMapping") == 228 + 2 + 1
   and all((p, "UDP") in igd3.table for p in want) and st3.get("upnp_bad") == 0 and st3.get("upnp_skip") == []
   and "2 cổng lỗi thoáng qua đã thử lại được" in out11, (u11, e11, out11[-300:], igd3.n("AddPortMapping")))
igd3.calls.clear()
u11b = HR.upnp_step(C1, cfg, PL, st3, now=T0 + 60)
ck("lượt sau (60 giây) chỉ kiểm nhanh 2 cổng, không thêm lại", igd3.n("AddPortMapping") == 0 and u11b["ok"] is True and len(igd3.calls) == 2, igd3.calls)

igd3.flaky = {40119: 10 ** 6}                                 # 1 cổng lỗi KÉO DÀI
for k in list(igd3.table):
    del igd3.table[k]
igd3.order.clear()
HR.random = types.SimpleNamespace(choice=lambda seq: 40119 if 40119 in seq else seq[0])
st4, fulls, allc, u12s = {}, [], [], []
for k in range(41):                                           # vòng run 60 giây / lượt trong 40 phút
    igd3.calls.clear()
    u12, e12, _ = quiet(HR.upnp_step, C1, cfg, PL, st4, now=T0 + 60 * k, ssdp=ss3)
    allc += igd3.calls
    u12s.append((u12, e12, dict(bad=st4.get("upnp_bad"), skip=list(st4.get("upnp_skip") or []))))
    if igd3.n("AddPortMapping"):
        fulls.append(60 * k)
u12a = u12s[0]
ck("lỗi kéo dài: 227/228 · ok False · err 'còn 1 cổng lỗi sau 3 lần thử (… cổng 40119)' · upnp_skip = [40119] · upnp_bad 1",
   u12a[1] is None and u12a[0]["n"] == 227 and u12a[0]["ok"] is False and u12a[0]["conflict"] == 0
   and "còn 1 cổng lỗi sau 3 lần thử" in u12a[0]["err"] and "40119" in u12a[0]["err"] and u12a[2] == {"bad": 1, "skip": [40119]}, u12a)
ck("lượt đầy đủ giãn dần 1 · 2 · 4 · 8 · 16 · 30 phút (40 phút chỉ 6 lượt, không phải 41) · kiểm nhanh không bao giờ dò cổng đang lỗi",
   fulls == [0, 60, 180, 420, 900, 1860] and ("GetSpecificPortMappingEntry", 40119) not in allc
   and all(x[0]["n"] == 227 and x[1] is None for x in u12s) and [HR.upnp_backoff({"upnp_bad": b}) for b in (None, 0, 1, 2, 3, 4, 5, 6, 9)]
   == [60, 60, 60, 120, 240, 480, 960, 1800, 1800], (fulls, [HR.upnp_backoff({"upnp_bad": b}) for b in (None, 0, 1, 2, 3, 4, 5, 6, 9)]))
igd3.calls.clear()
HR.upnp_step(C1, cfg, PL, st4, now=T0 + 60 * 41, force=True)
n_force = igd3.n("AddPortMapping")
igd3.flaky = {}
igd3.calls.clear()
u12f, _, out12f = quiet(HR.upnp_step, C1, cfg, PL, st4, now=T0 + 60 * 42, force=True)
igd3.calls.clear()
u12g = HR.upnp_step(C1, cfg, PL, st4, now=T0 + 60 * 43)
ck("🔎 Kiểm tra lại (force) vẫn làm ngay dù đang giãn · modem hết lỗi → 228/228 · bad 0 · skip rỗng · lượt sau chỉ kiểm nhanh",
   n_force >= 228 and u12f["ok"] is True and u12f["n"] == 228 and st4["upnp_bad"] == 0 and st4["upnp_skip"] == [] and igd3.n("AddPortMapping") == 0
   and u12g["ok"] is True, (n_force, u12f, st4.get("upnp_bad"), igd3.calls))
st_old = {"igd": dict(st3["igd"]), "upnp_full_t": T0, "upnp": {"on": True, "igd": True, "ok": False, "n": 226, "want": 228, "conflict": 0,
                                                             "err": "lỗi UPnP URLError ở cổng 40119", "t": T0}}
igd3.calls.clear()
HR.upnp_step(C1, cfg, PL, st_old, now=T0 + 30)
quick_old = list(igd3.calls)
igd3.calls.clear()
u12h = HR.upnp_step(C1, cfg, PL, st_old, now=T0 + 60)
ck("trạng thái của bản 11/12j (chưa có upnp_bad / upnp_skip, 226/228) → 30 giây: kiểm nhanh · 60 giây: thêm lại đủ 228/228 (như cũ)",
   all(x[0] == "GetSpecificPortMappingEntry" for x in quick_old) and igd3.n("AddPortMapping") == 228 and u12h["ok"] is True, (quick_old, u12h))

igd4 = IGD()
igd4.strict = True                                            # modem không cho ghi đè mapping có sẵn (718 cả khi trỏ đúng máy này)
igd4.put(19020, "127.0.0.1", "CloudBlue h1 UDP 19020")        # đã trỏ đúng máy này → coi như đã mở, KHÔNG xoá
igd4.put(19021, "127.0.0.1", "Game")                          # app khác trên CHÍNH máy này, cùng cổng → coi như đã mở, không xoá
igd4.put(19022, "127.0.0.1", "CloudBlue h1 UDP 19022")
igd4.table[(19022, "UDP")]["en"] = "0"                        # của mình nhưng đang tắt → xoá + thêm lại
igd4.put(19030, OLDLAN, "CloudBlue h1 UDP 19030")             # của trạm cũ nhưng modem không cho xoá (606) → coi như xung đột, không lặp lại mỗi phút
igd4.no_del = {19030}
st5 = {}
u13, e13, out13 = quiet(HR.upnp_step, C1, cfg, PL, st5, now=T0, ssdp=lambda *a, **k: [igd4.loc])
ck("modem không cho ghi đè: cổng đã trỏ đúng máy này = đã mở (không xoá 19020 / 'Game' 19021) · của mình đang tắt → xoá + thêm lại · "
   "không cho xoá mapping trạm cũ → xung đột (bad 0, không làm lại mỗi phút)",
   e13 is None and u13["n"] == 227 and u13["conflict"] == 1 and u13["ok"] is False and ("DeletePortMapping", 19020) not in igd4.calls
   and ("DeletePortMapping", 19021) not in igd4.calls and igd4.table[(19021, "UDP")]["desc"] == "Game"
   and ("DeletePortMapping", 19022) in igd4.calls and igd4.table[(19022, "UDP")]["en"] == "1" and igd4.table[(19030, "UDP")]["client"] == OLDLAN
   and st5["upnp_bad"] == 0 and st5["upnp_skip"] == [19030], (u13, e13, st5.get("upnp_skip"), out13[-300:]))
igd4.close()

_sc, seen_sc = HR.soap_call, []
HR.soap_call = lambda g, *a, **k: (seen_sc.append(g["ctrl"]) or _sc(g, *a, **k))
try:
    w1 = UPNP_WAN_REAL(igd=st3["igd"])
    w2 = UPNP_WAN_REAL()
    n_seen = len(seen_sc)
    w3 = UPNP_WAN_REAL(igd={"ctrl": "http://203.0.113.5:5000/ctl/IPConn", "st": ST})
    w4 = UPNP_WAN_REAL(igd={"ctrl": igd3.url + "/ctl/IPConn", "st": "urn:la"})
finally:
    HR.soap_call = _sc
ck("chẩn đoán NAT hỏi modem bộ giữ cổng đang dùng TRƯỚC (SSDP bị chặn vẫn so được) · igd trỏ ra Internet / loại dịch vụ lạ → bỏ, không gọi",
   w1 == IP1 and w2 is None and w3 is None and w4 is None and n_seen == 1 and len(seen_sc) == 1, (w1, w2, w3, w4, seen_sc))
ck("tự kiểm 5 phút · lệnh check · setup đều đưa modem bộ giữ cổng (st igd) cho chẩn đoán NAT",
   SRC.count('upnp_wan_ip(igd=st.get("igd"))') == 2 and SRC.count('upnp_wan_ip(igd=state_read().get("igd"))') == 1 and "upnp_wan_ip()" not in SRC)
igd3.close()
HR.random = types.SimpleNamespace(choice=lambda seq: 19010)

print("3. stat v2 (đúng hợp đồng A1) · không IP công khai · IP LAN chỉ dạng 10/172.16/192.168")
stv = HR.make_stat(T0, True, True, False, 30.5, None, 0.4, False, host="DESKTOP-TRAM", mid="a1b2c3d4e5f6", since=T0 - 100, boot_t=T0 - 900,
                   lan=LAN, lan_want=IP1, lan_ok=False, dns_ok=True,
                   upnp={"on": True, "igd": True, "ok": False, "n": 200, "want": 228, "conflict": 2, "err": "lỗi ở 203.0.113.5 qua 10.0.0.1", "t": T0},
                   moved={"t": T0 - 50, "from": "OLD<script>"}, dup=None,
                   chk={"req": T0 - 5, "t": T0, "ok": False, "items": [{"k": "lan", "ok": False, "msg": "IP LAN đổi 10.0.0.5 → 10.0.0.77, IP nhà 203.0.113.11"},
                                                                     {"k": "xxx", "ok": True, "msg": "bỏ"}]})
sj = json.dumps(stv, ensure_ascii=False)
ck("đủ khoá A1: t ok frps caddy turn cert_days ip_changed_t gb_day nat_warn ver host mid since boot_t lan lan_want lan_ok dns_ok upnp moved dup chk",
   set(stv) == {"t", "ok", "frps", "caddy", "turn", "cert_days", "ip_changed_t", "gb_day", "nat_warn", "ver", "host", "mid", "since", "boot_t",
                "lan", "lan_want", "lan_ok", "dns_ok", "upnp", "moved", "dup", "chk"} and stv["ok"] is False and stv["ver"] == HR.HOMERELAY_VER, sorted(stv))
ck("IP công khai bị che (lan_want công khai → null · 203.0.x.x trong lời) · IP LAN giữ nguyên · tên máy lạ → '?' · chk chỉ nhận 9 khoá",
   stv["lan"] == LAN and stv["lan_want"] is None and not PUB_RX.search(sj) and "10.0.0.77" in sj and "10.0.0.1" in sj and "203.0.x.x" in sj
   and stv["moved"] == {"t": T0 - 50, "from": "?"} and [x["k"] for x in stv["chk"]["items"]] == ["lan"], sj)
ck("make_stat gọi kiểu cũ (8 tham số) → y hệt 11/12i (không thêm khoá)",
   set(HR.make_stat(T0, True, True, True, 80, None, 1.0)) == {"t", "ok", "frps", "caddy", "turn", "cert_days", "ip_changed_t", "gb_day", "nat_warn", "ver"})
ck("mid = 12 ký tự hex ổn định · boot_t ≤ bây giờ", re.fullmatch(r"[0-9a-f]{12}", HR.machine_id()) is not None and HR.machine_id() == HR.machine_id()
   and (HR.boot_time() is None or HR.boot_time() <= time.time()))

print("4. Đổi máy trạm / 2 máy cùng chạy (máy bật sau nhường) · tiếp quản · cảnh báo hết hạn")
A_MID, B_MID = "aaaaaaaaaaaa", "bbbbbbbbbbbb"
sa = {}
_, _, oa = quiet(HR.owner_step, sa, {"mid": A_MID, "t": T0 - 100, "host": "MAY-CU", "since": T0 - 9000}, T0, B_MID, T0 - 50)
ck("stat trên web của máy KHÁC còn mới + máy kia bật trước → máy này NHƯỜNG 15 phút · ghi dup (tên máy kia)",
   HR.yielding(sa, T0) and sa["yield_until"] == T0 + HR.YIELD_S and sa["dup_last"] == {"t": T0, "other": "MAY-CU"} and "NHƯỜNG" in oa, sa)
calls_y = []
_saved = {k: getattr(HR, k) for k in ("sb",)}
HR.sb = lambda c, m, q, body=None, prefer=None: (calls_y.append((m, q)) or (200, [{"addr": IP2}], ""))
rs = HR.ip_sync_step(C1, cfg, sa, IP2, None, T0 + 30)
HR.sb = _saved["sb"]
ck("máy đang nhường: đồng bộ IP KHÔNG ghi web / DNS (dù IP khác dòng trên web)", rs == (IP1, False) and not calls_y, (rs, calls_y))
sb_ = {}
HR.owner_step(sb_, {"mid": B_MID, "t": T0 - 100, "host": "MAY-MOI", "since": T0 - 50}, T0, A_MID, T0 - 9000)
ck("máy kia bật SAU → máy này giữ quyền (không nhường) nhưng vẫn ghi dup", not HR.yielding(sb_, T0) and sb_["dup_last"]["other"] == "MAY-MOI", sb_)
sc = {}
_, _, oc = quiet(HR.owner_step, sc, {"mid": A_MID, "t": T0 - 700, "host": "MAY-CU"}, T0, B_MID, T0 - 50)
ck("stat của máy khác đã cũ > 10 phút → máy này tiếp quản · moved {t, from: MAY-CU} · không nhường",
   sc.get("moved") == {"t": T0, "from": "MAY-CU"} and not HR.yielding(sc, T0) and "chuyển sang máy này" in oc, sc)
HR.owner_step(sa, {"mid": B_MID, "t": T0 + 300, "host": "MAY-MOI"}, T0 + 300, B_MID, T0 - 50)
mid_state = dict(sa)
HR.owner_step(sa, {"mid": B_MID, "t": T0 + 650, "host": "MAY-MOI"}, T0 + 700, B_MID, T0 - 50)
ck("máy nhường: máy kia thôi ghi > 10 phút (stat trên web chỉ còn của mình) → tiếp quản · moved from máy kia · thôi nhường",
   mid_state.get("yield_until") and sa.get("moved") == {"t": T0 + 700, "from": "MAY-CU"} and not HR.yielding(sa, T0 + 700) and "dup_last" not in sa, sa)
HR.owner_step(sb_, {"mid": A_MID, "t": T0 + 800}, T0 + 800, A_MID, T0 - 9000)
keep_dup = "dup_last" in sb_
HR.owner_step(sb_, {"mid": A_MID, "t": T0 + 1000}, T0 + 1000, A_MID, T0 - 9000)
ck("máy giữ quyền: máy kia tắt → giữ cảnh báo 2 máy tới 15 phút rồi bỏ (không ghi moved)", keep_dup and "dup_last" not in sb_ and "moved" not in sb_, sb_)
sd = {}
HR.owner_step(sd, {"t": T0 - 10, "host": "X"}, T0, B_MID, T0)
HR.owner_step(sd, {"mid": "KHONG-HOP-LE", "t": T0 - 10}, T0, B_MID, T0)
ck("stat bản cũ (không mid) / mid sai dạng → không coi là máy khác (nâng cấp 11/12i → 11/12j không báo oan)", sd == {}, sd)

print("5. Tự kiểm 5 phút + nút 🔎 Kiểm tra lại: 9 mục · ghi chk · xoá moved khi đã xác nhận · cách sửa khi lỗi")
_saved = {k: getattr(HR, k) for k in ("tcp_open", "check_caddy_local", "stun_probe", "frps_gb_day", "sb", "upnp_wan_ip", "dns_check", "detect_lan_ip",
                                      "latest_gen", "machine_id", "host_name")}
patches = []
DBROW = {"addr": IP1, "stat": {"mid": "cccccccccccc", "t": T0 - 60, "host": "DESKTOP-TRAM"}}


def fake_sb(c, m, q, body=None, prefer=None):
    patches.append((m, q, body))
    if m == "GET" and "select=addr,stat" in q:
        return 200, [json.loads(json.dumps(DBROW))], ""
    return 204, None, ""


try:
    HR.tcp_open = lambda *a, **k: True
    HR.check_caddy_local = lambda *a, **k: (True, 60.0)
    HR.stun_probe = lambda *a, **k: 1.0
    HR.frps_gb_day = lambda *a, **k: 0.4
    HR.sb = fake_sb
    HR.upnp_wan_ip = lambda *a, **k: IP1
    HR.dns_check = lambda *a, **k: True
    HR.detect_lan_ip = lambda: LAN
    HR.latest_gen = lambda c: HR.own_gen()
    HR.machine_id = lambda: "cccccccccccc"
    HR.host_name = lambda: "DESKTOP-TRAM"
    stH = {"since": T0 - 1000, "moved": {"t": T0 - 100, "from": "MAY-CU"},
           "upnp": {"on": True, "igd": True, "ok": True, "n": 228, "want": 228, "conflict": 0, "err": "", "t": T0 - 30}}
    s5 = HR.health_step(C1, cfg, PL, stH, now=T0, pub_ip=IP1)
    ck("tự kiểm 5 phút: stat v2 (host · mid · since · lan_ok · dns_ok · upnp) · moved còn (chưa xác nhận) · chưa có chk",
       s5["host"] == "DESKTOP-TRAM" and s5["mid"] == "cccccccccccc" and s5["since"] == T0 - 1000 and s5["lan"] == LAN and s5["lan_ok"] is True
       and s5["dns_ok"] is True and s5["upnp"]["n"] == 228 and s5["moved"] == {"t": T0 - 100, "from": "MAY-CU"} and "chk" not in s5
       and s5["nat_warn"] is False and not PUB_RX.search(json.dumps(s5)), s5)
    patches.clear()
    s6 = HR.health_step(C1, cfg, PL, stH, now=T0 + 10, pub_ip=IP1, full=True, chk_req=T0 + 5)
    it = s6.get("chk", {}).get("items", [])
    ck("Kiểm tra lại: chk {req, t, ok, items} · đúng 9 mục theo thứ tự svc cert ip nat dns upnp lan dup ver · tất cả ✓ → ok True",
       s6["chk"]["req"] == T0 + 5 and s6["chk"]["t"] == T0 + 10 and s6["chk"]["ok"] is True and [x["k"] for x in it] == list(HR.CHK_KEYS)
       and all(x["ok"] is True for x in it), it)
    ck("đã ổn + req > moved.t → bỏ moved (admin đã xác nhận thay máy) · PATCH stat kèm chk · không IP công khai",
       s6["moved"] is None and "moved" not in stH and patches[-1][0] == "PATCH" and patches[-1][2]["stat"]["chk"]["ok"] is True
       and not PUB_RX.search(json.dumps(patches[-1][2], ensure_ascii=False)), (s6.get("moved"), patches[-1:]))
    s7 = HR.health_step(C1, cfg, PL, stH, now=T0 + 300, pub_ip=IP1)
    ck("lượt tự kiểm sau vẫn mang kết quả Kiểm tra lại gần nhất (web hiện được)", s7.get("chk", {}).get("req") == T0 + 5, s7.get("chk"))
    HR.detect_lan_ip = lambda: LAN2
    HR.upnp_wan_ip = lambda *a, **k: "100.64.7.8"
    HR.dns_check = lambda *a, **k: False
    HR.latest_gen = lambda c: HR.own_gen() + 1
    HR.check_caddy_local = lambda *a, **k: (True, 5.0)
    HR.tcp_open = lambda *a, **k: False
    DBROW = {"addr": IP2, "stat": {"mid": "dddddddddddd", "t": T0 + 590, "host": "MAY-KHAC", "since": T0 - 99999}}
    stF = {"since": T0 - 1000, "moved": {"t": T0 + 100, "from": "MAY-CU"},
           "upnp": {"on": True, "igd": False, "ok": False, "n": 0, "want": 228, "conflict": 0, "err": "không thấy modem UPnP — UPnP trên modem đang tắt?", "t": T0},
           "igd": {"ctrl": "http://10.0.0.1:5000/ctl/IPConn", "st": ST}}
    s8 = HR.health_step(C1, cfg, PL, stF, now=T0 + 600, pub_ip=IP1, full=True, chk_req=T0 + 595)
    im = {x["k"]: x for x in s8["chk"]["items"]}
    ck("lỗi → từng mục ✗ kèm CÁCH SỬA: frps (schtasks) · chứng chỉ (TCP 80) · IP lệch · CGNAT · DNS · UPnP (Modem 10.0.0.1 › Access › UPnP › Enable) · "
       "IP LAN đổi (DHCP) · 2 máy (homerelay.py stop) · bản mới (update)",
       s8["chk"]["ok"] is False and all(im[k]["ok"] is False for k in HR.CHK_KEYS)
       and "schtasks /Run" in im["svc"]["msg"] and "TCP 80" in im["cert"]["msg"] and "CGNAT" in im["nat"]["msg"]
       and "Kiểm tra lại" in im["dns"]["msg"] and "Modem 10.0.0.1 › Access › UPnP › Enable › Save" in im["upnp"]["msg"]
       and "10.0.0.5 → 10.0.0.77" in im["lan"]["msg"] and "DHCP" in im["lan"]["msg"] and "MAY-KHAC" in im["dup"]["msg"]
       and " stop" in im["dup"]["msg"] and " update" in im["ver"]["msg"] and all(len(x["msg"]) <= 140 for x in im.values()), im)
    ck("còn lỗi → GIỮ moved (chưa xác nhận) · máy này (bật sau) đang nhường → mục ip ghi 'đang nhường'… (ở lượt này máy kia bật trước)",
       s8["moved"] == {"t": T0 + 100, "from": "MAY-CU"} and HR.yielding(stF, T0 + 600), (s8["moved"], stF.get("yield_until")))
finally:
    for k, v in _saved.items():
        setattr(HR, k, v)
stL = {"igd": {"ctrl": "http://192.168.100.100:5000/ctl/IPConn", "st": ST}}
statL = {"frps": False, "caddy": False, "turn": True, "cert_days": 3, "nat_warn": True, "dns_ok": False, "host": "H" * 40,
         "upnp": {"on": True, "igd": True, "ok": False, "n": 200, "want": 228, "conflict": 28, "err": "x" * 90, "t": T0},
         "lan_want": "192.168.100.201", "lan": "192.168.100.202", "dup": {"t": T0, "other": "K" * 40}}
itL = {x["k"]: x for x in HR.chk_items(C1, cfg, PL, stL, statL, IP1, IP2)}
statL["upnp"] = {"on": True, "igd": True, "ok": False, "n": 20, "want": 228, "conflict": 0, "err": "modem từ chối 20 lỗi liền — " + "y" * 80, "t": T0}
itL2 = {x["k"]: x for x in HR.chk_items(C1, cfg, PL, stL, statL, IP1, IP2)}
ck("tên máy 40 ký tự / IP LAN dài / lỗi modem dài → mọi lời ≤ 140 ký tự mà VẪN giữ 'Sửa: …' (homerelay.py stop · DHCP · UPnP) · mục lỗi nào cũng có cách sửa",
   all(len(x["msg"]) <= 140 for x in list(itL.values()) + list(itL2.values())) and "homerelay.py stop" in itL["dup"]["msg"]
   and "DHCP" in itL["lan"]["msg"] and "192.168.100.201" in itL["lan"]["msg"] and "tắt UPnP ở app đó" in itL["upnp"]["msg"]
   and "Modem 192.168.100.100 › Access › UPnP" in itL2["upnp"]["msg"]
   and all("Sửa:" in x["msg"] for x in list(itL.values()) + list(itL2.values()) if x["ok"] is False), [itL, itL2["upnp"]])

print("6. Đọc yêu cầu Kiểm tra lại (SQL v97 · check_req) · đổi giờ · vòng run chạy NGAY · bấm lúc trạm tắt thì không kiểm bù")
ts = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + ".654321+00:00"
pv = [HR.parse_ts("2026-12-12T01:02:03.999999+00:00"), HR.parse_ts("2026-12-12T08:02:03+07:00"), HR.parse_ts("2026-12-12 01:02:03Z"),
      HR.parse_ts("2026-12-12T01:02:03.5+0700"), HR.parse_ts("2026-12-12T01:02:03-05"), HR.parse_ts("x"), HR.parse_ts(None), HR.parse_ts("2026-13-40T01:02:03Z")]
base = calendar.timegm((2026, 12, 12, 1, 2, 3, 0, 0, 0))
ck("parse_ts: làm tròn XUỐNG giây (giống web floor(Date.parse/1000)) · múi +07:00 / +0700 / -05 / Z · sai → None",
   pv == [base, base, base, base - 7 * 3600, base + 5 * 3600, None, None, None], pv)
_saved = {k: getattr(HR, k) for k in ("sb",)}
HR.sb = lambda c, m, q, body=None, prefer=None: (400, None, "column cloud_relay.check_req does not exist")
r400 = HR.check_req_poll(C1, cfg)
HR.sb = lambda c, m, q, body=None, prefer=None: (200, [{"check_req": None}], "")
rnone = HR.check_req_poll(C1, cfg)
HR.sb = lambda c, m, q, body=None, prefer=None: (200, [{"check_req": "2026-12-12T01:02:03.4+00:00"}], "") if q == "cloud_relay?id=eq.2&select=check_req" else (0, None, "")
rok = HR.check_req_poll(C1, cfg)
HR.sb = _saved["sb"]
ck("check_req_poll: chưa chạy SQL v97 (400) → None (không văng) · chưa bấm → None · có → giây unix · chỉ đọc 1 cột", (r400, rnone, rok) == (None, None, base), (r400, rnone, rok))
order = []
_saved = {k: getattr(HR, k) for k in ("ip_sync_step", "upnp_step", "health_step")}
try:
    HR.ip_sync_step = lambda c, cfg, st, last_ip, restart_cbturn_fn=None, now=None, force=False: (order.append(("ip", force)) or (IP1, False))
    HR.upnp_step = lambda c, cfg, pl, st, force=False, now=None, yield_=False, ssdp=None: (order.append(("upnp", force)) or {})
    HR.health_step = lambda c, cfg, pl, st, now=None, pub_ip=None, full=False, chk_req=None: (
        order.append(("health", full, chk_req, pub_ip)) or {"chk": {"ok": False, "items": [{"k": "upnp", "ok": False}]}})
    stR = {}
    _, eR, oR = quiet(HR.run_check, C1, cfg, PL, stR, T0 + 5, IP1)
finally:
    for k, v in _saved.items():
        setattr(HR, k, v)
ck("run_check: IP (force — so cả DNS) → UPnP thêm lại ngay → tự kiểm đủ (full + chk_req) → chk_done = req · nhật ký 'còn 1 việc (upnp)'",
   eR is None and order == [("ip", True), ("upnp", True), ("health", True, T0 + 5, IP1)] and stR.get("chk_done") == T0 + 5
   and "còn 1 việc (upnp)" in oR, (order, stR, oR))


class _Proc:
    pid = 4321

    def poll(self):
        return None

    def terminate(self):
        pass

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


def run_once(req_t, reset_done=None):
    ran = []
    keys = ("sb", "ip_sync_step", "upnp_step", "health_step", "run_check", "stop_own_exes")
    saved = {k: getattr(HR, k) for k in keys}
    orig_popen = HR.subprocess.Popen
    try:
        if reset_done is not None:
            s0 = HR.state_read()
            s0["chk_done"] = reset_done
            HR.state_write(s0)

        def sbx(c, m, q, body=None, prefer=None):
            if "id=eq.1&" in q:
                return 200, [dict(PL, id=1)], ""
            if "select=check_req" in q:
                return 200, [{"check_req": ts(req_t) if req_t else None}], ""
            return 204, None, ""
        HR.sb = sbx
        HR.ip_sync_step = lambda c, cfg, st, last_ip, restart_cbturn_fn=None, now=None, force=False: (last_ip, False)
        HR.upnp_step = lambda *a, **k: {}
        HR.health_step = lambda *a, **k: {}
        HR.run_check = lambda c, cfg, pl, st, req, last_ip, fn=None: (ran.append(req) or (last_ip, {}))
        HR.stop_own_exes = lambda *a, **k: None
        HR.subprocess.Popen = lambda *a, **k: _Proc()
        rc, er, _ = quiet(HR.cmd_run, dict(C1), False, True)
        return rc, er, ran, HR.state_read()
    finally:
        HR.subprocess.Popen = orig_popen
        for k, v in saved.items():
            setattr(HR, k, v)


now_r = int(time.time())
rc1, er1, ran1, s_1 = run_once(now_r)
rc2, er2, ran2, s_2 = run_once(now_r)
rc3, er3, ran3, s_3 = run_once(now_r - 3600, reset_done=0)
ck("vòng run: thấy check_req mới (sau lúc bật) → chạy Kiểm tra lại NGAY 1 lần · lượt sau cùng yêu cầu → không chạy lại",
   (rc1, er1, ran1) == (0, None, [now_r]) and s_1.get("chk_done") == now_r and (rc2, ran2) == (0, []) and s_1.get("since"), (rc1, er1, ran1, rc2, ran2))
ck("yêu cầu cũ hơn lúc trạm bật (bấm khi trạm đang tắt — web đã báo không trả lời) → chỉ đánh dấu, không kiểm bù",
   (rc3, er3, ran3) == (0, None, []) and s_3.get("chk_done") == now_r - 3600, (rc3, er3, ran3, s_3.get("chk_done")))
ck("vòng run đọc check_req 20 giây / lần · giữ cổng UPnP 60 giây / lần · tự kiểm lần đầu sau 45 giây (không đỏ oan lúc khởi động)",
   HR.CHK_POLL_S == 20 and HR.UPNP_CHECK_S == 60 and "t0 - 300.0 + 45.0" in SRC and 'safe("UPnP", upnp_step' in SRC)

print("7. Mất điện: khoá cũ trước lần khởi động · setup đặt nguồn + ghi HOME_LAN_IP (chỉ nối thêm) · lệnh stop / update")
_saved = {k: getattr(HR, k) for k in ("_pid_alive", "boot_time")}
try:
    os.makedirs(HR.LOGS, exist_ok=True)
    open(HR.LOCK_F, "w").write("999999")
    mt_ = os.path.getmtime(HR.LOCK_F)
    HR._pid_alive = lambda pid: True                           # số PID cũ đã bị tiến trình khác dùng lại sau khi khởi động
    HR.boot_time = lambda now=None: int(mt_) + 100
    lk_stale = HR.acquire_lock()
    HR.release_lock()
    open(HR.LOCK_F, "w").write("999999")
    HR.boot_time = lambda now=None: int(os.path.getmtime(HR.LOCK_F)) - 100
    lk_live = HR.acquire_lock()
finally:
    for k, v in _saved.items():
        setattr(HR, k, v)
    try:
        os.remove(HR.LOCK_F)
    except OSError:
        pass
ck("khoá run ghi TRƯỚC lần Windows khởi động (mất điện) → bỏ qua dù số PID trùng · khoá của tiến trình đang chạy thật → từ chối",
   lk_stale is True and lk_live is False, (lk_stale, lk_live))
ck("_pid_alive (Windows) chỉ tin tiến trình python", '"python" in (out or "").lower()' in SRC)
open(HR.CONF_F, "wb").write(b"MAY_CHINH=1\r\nSUPABASE_URL=https://web.example")
ok_a = HR.conf_append("HOME_LAN_IP", LAN)
raw = open(HR.CONF_F, "rb").read()
ck("conf_append: CHỈ nối thêm (thiếu xuống dòng thì thêm) · các dòng cũ giữ nguyên · conf() đọc được",
   ok_a and raw == b"MAY_CHINH=1\r\nSUPABASE_URL=https://web.example\r\nHOME_LAN_IP=10.0.0.5\r\n" and HR.conf().get("HOME_LAN_IP") == LAN, raw)
seg = SRC.split("def cmd_setup")[1].split("def conf_append")[0]
ck("setup: powercfg standby / hibernate = 0 + /hibernate off · HOME_LAN_IP chỉ ghi khi conf chưa có, ưu tiên IP LAN của trạm cũ trên web · nhắc BIOS",
   '"standby-timeout-ac", "0"' in seg and '"hibernate-timeout-ac", "0"' in seg and '"/hibernate", "off"' in seg
   and 'if not cfg["lan_want"]:' in seg and 'get("lan_want")' in seg and "conf_append(\"HOME_LAN_IP\"" in seg and "Restore on AC Power Loss" in seg)
_saved = {k: getattr(HR, k) for k in ("WIN", "is_admin", "run2", "ps", "sb")}
cmds, sbc = [], []
try:
    HR.WIN = True
    HR.is_admin = lambda: True
    HR.run2 = lambda cmd, t=30: (cmds.append(" ".join(cmd)) or (0, ""))
    HR.ps = lambda script, t=90: (cmds.append("PS " + script[:60]) or (0, ""))
    HR.sb = lambda *a, **k: (sbc.append(a) or (204, None, ""))
    rS, eS, oS = quiet(HR.cmd_stop, {"MAY_CHINH": "1"})
finally:
    for k, v in _saved.items():
        setattr(HR, k, v)
ck("stop: /End + /DISABLE tác vụ + dừng 3 exe của trạm · KHÔNG đụng web (dòng trung chuyển vẫn bật cho máy trạm mới)",
   eS is None and rS == 0 and cmds[:2] == ["schtasks /End /TN %s" % HR.TASK, "schtasks /Change /TN %s /DISABLE" % HR.TASK]
   and any(x.startswith("PS ") for x in cmds) and not sbc, (cmds, sbc, eS))
ck("lệnh off / uninstall vẫn là tắt trên web (khác stop) · cách dùng có stop + update",
   "stop|update" in SRC and "def cmd_stop(" in SRC and "def cmd_update(" in SRC)

upd = tempfile.mkdtemp(prefix="hr1112j-upd-")
shutil.copy2(os.path.join(ROOT, "windows", "homerelay.py"), os.path.join(upd, "homerelay.py"))
HU = load("homerelay_upd", os.path.join(upd, "homerelay.py"), upd)
HU.set_home(upd)
HU.WIN = False
mine_b = open(os.path.join(upd, "homerelay.py"), "rb").read()
newer = mine_b.replace(b"cb-gen: %d" % gen(SRC), b"cb-gen: %d" % (gen(SRC) + 7), 1).replace(b'HOMERELAY_VER = "%s"' % HR.HOMERELAY_VER.encode(), b'HOMERELAY_VER = "99/12z"', 1)
seen_req = []


class _R:
    def __init__(s, b):
        s.b = b

    def read(s, n=-1):
        return s.b if n < 0 else s.b[:n]

    def __enter__(s):
        return s

    def __exit__(s, *a):
        return False


def upd_with(data):
    orig = urllib.request.urlopen
    urllib.request.urlopen = lambda req, timeout=None, context=None: (seen_req.append((req, context)) or _R(data))
    try:
        return quiet(HU.cmd_update, {"MAY_CHINH": "1"})
    finally:
        urllib.request.urlopen = orig


r_same = upd_with(mine_b)
same_ok = open(os.path.join(upd, "homerelay.py"), "rb").read() == mine_b
r_bad = upd_with(newer.replace(b"def main(", b"def main((", 1))
r_nov = upd_with(b"# cb-gen: 2099010101\nprint('x')\n")
r_big = upd_with(newer + b"#" * (1 << 20))
untouched = open(os.path.join(upd, "homerelay.py"), "rb").read() == mine_b
r_new = upd_with(newer)
ck("update: bản GitHub không mới hơn → không đổi · hỏng / không phải homerelay / quá 1 MB → từ chối, GIỮ bản đang chạy",
   r_same[1] is None and "bản mới nhất" in r_same[2] and same_ok and all(isinstance(x[1], HU.Stop) for x in (r_bad, r_nov, r_big)) and untouched,
   (r_same[2][-200:], [str(x[1]) for x in (r_bad, r_nov, r_big)]))
ck("update: số đời lớn hơn + dịch được → .bak = bản cũ · file mới ghi đè · tải HTTPS raw.githubusercontent (main) có kiểm chứng chỉ",
   r_new[1] is None and open(os.path.join(upd, "homerelay.py"), "rb").read() == newer and open(os.path.join(upd, "homerelay.py.bak"), "rb").read() == mine_b
   and seen_req[-1][0].full_url.startswith("https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main/windows/homerelay.py?t=")
   and isinstance(seen_req[-1][1], ssl.SSLContext) and seen_req[-1][1].verify_mode == ssl.CERT_REQUIRED, (r_new, seen_req[-1:]))
log_all = open(HR.LOG_F, encoding="utf-8").read() if os.path.isfile(HR.LOG_F) else ""
ck("nhật ký trạm không có IP công khai / khoá", not PUB_RX.search(log_all) and SB_KEY not in log_all and TOKH not in log_all, log_all[-500:])
igd.close()

print("8. vnrelay: trạm nhà chỉ bật UDP khi STUN trả lời · dòng VPS y hệt cũ · trạm nhà chết vẫn tạm đỗ · seen u / same · --probe-home (CBPROBE)")
_src = open(os.path.join(HERE, "test_1112i_multirelay.py"), encoding="utf-8").read()
G = {"__file__": os.path.join(HERE, "test_1112i_multirelay.py"), "__name__": "h1112i"}
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(_src[:_src.index('print("1. chỉ có id=1')], "test_1112i_multirelay.py", "exec"), G)
W2, ADDR, A2, H1, TOK2, SECRETS, pick = G["W2"], G["ADDR"], G["A2"], G["H1"], G["TOK2"], G["SECRETS"], G["pick"]


def stun_by(w, ok):
    w.m.stun_probe = lambda h, *a, **k: (9.0 if ok.get(h) else None)


w = W2()
w.rows = {1: w.r1(), 2: w.r2()}
w.up = {ADDR: True, A2: True}
stun = {ADDR: True, A2: False}
stun_by(w, stun)
s1 = w.go()
cf1 = w.conf()
ck("trạm nhà (đang chọn) STUN KHÔNG trả lời → RELAY_UDP / RELAY_TURN để trống · TCP (RELAY_WSS / DIRECT) vẫn bật · báo 'UDP qua trạm nhà: tắt'",
   s1.get("rid") == 2 and s1.get("st") == "on" and all(cf1.get(k, "") == "" for k in ("RELAY_UDP", "RELAY_TURN", "RELAY_TURN_KEY"))
   and cf1.get("RELAY_WSS", "").startswith("wss://%s/n23" % H1) and cf1.get("RELAY_DIRECT") == "%s:19023" % A2
   and "UDP qua trạm nhà: tắt (STUN 3478 không trả lời" in w.out and "udp" not in s1 and " · UDP qua nhà" not in s1.get("msg", "")
   and (s1.get("seen") or {}).get("2", {}).get("u") is False, (s1, cf1, w.out))
stun[A2] = True
s2 = w.go(dt=1900)
cf2 = w.conf()
ck("STUN trả lời lại → RELAY_UDP = trạm:19023 + TURN · seen u True", cf2.get("RELAY_UDP") == "%s:19023" % A2
   and cf2.get("RELAY_TURN") == "turn:%s:3478?transport=udp" % A2 and s2.get("udp") == 1 and s2["seen"]["2"]["u"] is True, (s2, cf2))
w.close()
w = W2()
w.rows = {1: w.r1()}
w.up = {ADDR: True}
stun_by(w, {})
s3 = w.go()
ck("dòng VPS: STUN hỏng → RELAY_UDP vẫn bật như cũ (chỉ TURN trống) — không đổi hành vi VPS",
   s3.get("rid") == 1 and w.conf().get("RELAY_UDP") == "%s:19023" % ADDR and w.conf().get("RELAY_TURN", "") == "" and s3.get("udp") == 1
   and "UDP qua trạm nhà" not in w.out, (s3, w.conf()))
w.close()
w = W2()
w.rows = {2: w.r2()}
w.up = {A2: True}
stun_by(w, {A2: True})
w.go()
had = w.conf().get("RELAY_UDP")
w.up[A2] = False
stun_by(w, {})
sA = w.go(dt=100)
sB = w.go(dt=100)
cfB = w.conf()
ck("chỉ có trạm nhà mà trạm chết (STUN cũng hỏng) → vẫn TẠM về đường cũ sau 2 lượt như trước (gạt UDP không chặn việc đỗ)",
   had == "%s:19023" % A2 and sA.get("fails") == 1 and sB.get("parked") == 1 and all(cfB.get(k) == "" for k in G["RK5"]), (sA, sB, cfB))
w.close()

w = W2()
w.rows = {1: w.r1(), 2: w.r2(enabled=False)}
w.up = {ADDR: True, A2: True}
stun_by(w, {A2: True})
w.m.my_pub_ip = lambda *a, **k: A2                            # máy chủ cùng mạng với trạm (cùng IP công khai)
s4 = w.go()
sn4 = (s4.get("seen") or {}).get("2") or {}
ck("dò thử trạm nhà: seen có u (STUN) + same (cùng mạng) + ut (lúc dò, chỉ trong relay.json) · in 'máy chủ cùng mạng với trạm'",
   sn4.get("ok") is True and sn4.get("u") is True and sn4.get("same") is True and sn4.get("ut") == int(w.clock[0]) and "cùng mạng với trạm" in w.out
   and isinstance(s4.get("pip_h"), str) and A2 not in json.dumps(s4), (s4, w.out))
calls_ip = []
w.m.my_pub_ip = lambda *a, **k: (calls_ip.append(1) or ADDR)
s5 = w.go(dt=700)
ck("IP ra Internet của máy chủ nhớ 1 giờ (chỉ mã băm) → lượt 700 giây sau không hỏi lại · same giữ nguyên", not calls_ip and s5["seen"]["2"]["same"] is True, (calls_ip, s5.get("seen")))
w.close()
m8 = W2().m
mm = m8.seen_merge({"2": {"ok": True, "t": 5, "u": True, "same": False, "ut": 4}, "3": {"ok": True, "t": 6, "u": "yes", "same": 1}},
                   None, {"2": False}, 100, {"2": {"u": False, "ut": 99, "same": "x"}, "9": {"u": True}})
ck("seen_merge: lượt mới giữ u / same cũ rồi cập nhật bằng số mới · chỉ nhận bool · extra cho dòng không có → bỏ",
   mm == {"2": {"ok": False, "t": 100, "u": False, "same": False, "ut": 99}, "3": {"ok": True, "t": 6}}, mm)

w = W2()
w.rows = {1: w.r1(), 2: w.r2(enabled=False)}
w.up = {ADDR: True, A2: True}
stun_by(w, {A2: True})
w.m.udp_fwd = lambda h, p, t=2.0: (w.calls.append(("fwd", h, p)) or "open")
w.go()
snap0 = w.snap()[:2]
w.m.PROBE_HOME = True
w.calls.clear()
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rcP = w.m.main()
outP = buf.getvalue()
lastP = outP.strip().splitlines()[-1]
jP = json.loads(lastP[len("CBPROBE "):]) if lastP.startswith("CBPROBE ") else None
stP = w.m.state_read()
ck("--probe-home: dò NGAY (bỏ qua 600 giây) · dòng cuối đúng 1 dòng CBPROBE {rid: {tcp, https, udp, fwd, ms, same}} · thoát 0",
   rcP == 0 and jP == {"2": {"tcp": True, "https": True, "udp": True, "fwd": "open", "ms": 9.0, "same": None}}
   and sum(1 for x in outP.splitlines() if x.startswith("CBPROBE ")) == 1 and ("fwd", A2, 19023) in w.calls, (rcP, outP))
ck("--probe-home chỉ ghi seen (ok · u · ut) — KHÔNG đổi frpc.toml / cloudphone.conf · không in IP / mã",
   w.snap()[:2] == snap0 and stP["seen"]["2"]["ok"] is True and stP["seen"]["2"]["u"] is True and not any(x in outP for x in SECRETS), (stP.get("seen"), outP))
w.up[A2] = False
stun_by(w, {})
w.m.udp_fwd = lambda h, p, t=2.0: "closed"
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    w.m.main()
jP2 = json.loads(buf.getvalue().strip().splitlines()[-1][len("CBPROBE "):])
ck("trạm chết / modem chưa mở UDP → tcp / https / udp False · fwd closed · ms null", jP2 == {"2": {"tcp": False, "https": False, "udp": False, "fwd": "closed",
                                                                                                    "ms": None, "same": None}}, jP2)
w.table = False
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rcE = w.m.main()
ck("web lỗi → vẫn in CBPROBE {} + thoát 0", rcE == 0 and buf.getvalue().strip().splitlines()[-1] == "CBPROBE {}", buf.getvalue())
w.close()
w = W2(conf_extra="MAY_CHINH=1\r\n")
w.rows = {1: w.r1(), 2: w.r2()}
w.m.PROBE_HOME = True
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    w.m.main()
ck("máy trạm nhà (MAY_CHINH=1) không tự dò chính mình → CBPROBE {}", buf.getvalue().strip().splitlines()[-1] == "CBPROBE {}", buf.getvalue())
w.close()

srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
srv.bind(("127.0.0.1", 0))
p_open = srv.getsockname()[1]
tmp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
tmp.bind(("127.0.0.1", 0))
p_closed = tmp.getsockname()[1]
tmp.close()
f_open, f_closed = m8.udp_fwd("127.0.0.1", p_open, 0.5), m8.udp_fwd("127.0.0.1", p_closed, 0.5)
srv.close()
ck("udp_fwd thật trên 127.0.0.1: cổng có nghe (không trả lời) → open · cổng không ai nghe (ICMP) → closed", (f_open, f_closed) == ("open", "closed"), (f_open, f_closed))

print("9. cloudphoned gửi seen u / same (chỉ bool, không ut) · cpapi việc relaycheck + caps")
CPM = ast.parse(CPD)
td = tempfile.mkdtemp(prefix="cpd1112j-")
SF = os.path.join(td, "relay.json")
json.dump({"st": "on", "seen": {"2": {"ok": True, "t": T0, "u": False, "same": True, "ut": T0}, "3": {"ok": False, "t": T0, "u": "yes", "same": 1},
                                "1": {"ok": True, "t": T0}}, "pip_h": "abc", "pip_t": T0}, open(SF, "w"))
ri = pick(CPM, {"relay_info"}, {"os": os, "json": json, "re": re, "RELAY_STATE_F": SF}, "cloudphoned.py")["relay_info"]
oi = ri(SF)
ck("relay_info: seen {ok, t, u?, same?} — u / same chỉ khi là bool · KHÔNG gửi ut / pip_h / pip_t",
   oi.get("seen") == {"2": {"ok": True, "t": T0, "u": False, "same": True}, "3": {"ok": False, "t": T0}, "1": {"ok": True, "t": T0}}
   and "pip_h" not in oi and "pip_t" not in oi, oi)
shutil.rmtree(td, ignore_errors=True)
CPAM = ast.parse(CPA)
gc = pick(CPAM, {"NODE_ACTS", "CPAPI_CAPS"}, {})
ck("cpapi: NODE_ACTS['relaycheck'] = vnrelay.py --probe-home · 120 giây · không cần gõ mã · CAPS có 'relaycheck'",
   gc["NODE_ACTS"].get("relaycheck") == ("Dò trạm trung chuyển nhà từ máy chủ này (chỉ đọc · 11/12j)", ["vnrelay.py", "--probe-home"], 120, False)
   and "relaycheck" in gc["CPAPI_CAPS"] and tuple(gc["CPAPI_CAPS"][:2]) == ("turn", "rtclog"), gc.get("CPAPI_CAPS"))
ck("vnrelay --probe-home ép stdout UTF-8 (cpapi chạy qua ống, không PYTHONIOENCODING)", 'sys.stdout.reconfigure(encoding="utf-8"' in VNR.split("def probe_home")[1][:1200])
IDX = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
ck("web gọi đúng hợp đồng: rpc admin_relay_check · việc máy chủ 'relaycheck' · đọc dòng CBPROBE", "admin_relay_check" in IDX and "relaycheck" in IDX and "CBPROBE" in IDX)

shutil.rmtree(home, ignore_errors=True)
shutil.rmtree(upd, ignore_errors=True)
print("\nTổng kết test_1112j_h1check: %d/%d đạt" % (OK[0], OK[1]))
sys.exit(0 if OK[0] == OK[1] else 1)
