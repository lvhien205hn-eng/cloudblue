# -*- coding: utf-8 -*-
"""Bộ thử cbproxy trên Linux THẬT với iptables THẬT, trong 1 không gian mạng riêng (unshare -n) — không đụng mạng của máy chạy thử.
   Dựng: "web" 203.0.113.5 (+ 1.1.1.1 trả /cdn-cgi/trace), proxy SOCKS5 + HTTP 198.51.100.7 (đi ra bằng IP 198.51.100.8).
   App thường nối 203.0.113.5 → iptables → cbproxy → proxy → web: web thấy IP 198.51.100.8 = đã qua proxy; thấy 203.0.113.5 = đi thẳng.
   Chạy (root):  python3 test_cbproxy.py [đường dẫn cbproxy-x86_64]"""
import base64, json, os, select, socket, socketserver, struct, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else os.path.join(HERE, "cbproxy-x86_64")
if "--inner" not in sys.argv:
    r = subprocess.run(["unshare", "-n", sys.executable, os.path.abspath(__file__), BIN, "--inner"])
    sys.exit(r.returncode)

MARK = 0x40000000
WEB, TRACE, PX, PX_OUT, ISP_DNS, DNS2 = "203.0.113.5", "1.1.1.1", "198.51.100.7", "198.51.100.8", "192.168.1.1", "8.8.8.8"
USER, PASS = "khach", "mk:2@x"
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:600], flush=True)


def sh(*a, check=False):
    r = subprocess.run(list(a), capture_output=True, text=True)
    if check and r.returncode: raise RuntimeError(" ".join(a) + ": " + r.stderr)
    return r


def wait(fn, t=10.0, step=0.1):
    end = time.time() + t
    while time.time() < end:
        v = fn()
        if v: return v
        time.sleep(step)
    return fn()


def ifaddr(name, ip):
    """Như 'ifconfig lo:N IP netmask 255.255.255.255 up' (máy thử không có lệnh ip): ioctl SIOCSIFADDR / SIOCSIFNETMASK / SIOCSIFFLAGS."""
    import fcntl
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    req = lambda a: struct.pack("16sH2s4s8s", name.encode(), socket.AF_INET, b"\0\0", socket.inet_aton(a), b"\0" * 8)
    if ip: fcntl.ioctl(s, 0x8916, req(ip)); fcntl.ioctl(s, 0x891C, req("255.255.255.255"))
    fl = struct.unpack("16sH22s", fcntl.ioctl(s, 0x8913, struct.pack("16sH22s", name.encode(), 0, b"\0" * 22)))[1]
    fcntl.ioctl(s, 0x8914, struct.pack("16sH22s", name.encode(), fl | 0x1 | 0x40, b"\0" * 22))      # IFF_UP | IFF_RUNNING
    s.close()


ifaddr("lo", None)
for i, a in enumerate((WEB, TRACE, PX, PX_OUT, ISP_DNS, DNS2)): ifaddr("lo:%d" % (i + 1), a)


# ---------------------------------------------------------------- "web": trả IP người hỏi
class Web(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True; daemon_threads = True


class WebH(socketserver.BaseRequestHandler):
    def handle(self):
        s = self.request; s.settimeout(5)
        data = b""
        while b"\r\n\r\n" not in data:
            x = s.recv(4096)
            if not x: return
            data += x
        ip = self.client_address[0]
        body = ("fl=1\nip=%s\nts=1\n" % ip if b"/cdn-cgi/trace" in data.split(b"\r\n")[0] else ip).encode()
        if b"GET /big" in data: body = b"x" * (5 * 1024 * 1024)
        s.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % len(body) + body)


for host in (WEB, TRACE):
    w = Web((host, 80), WebH); threading.Thread(target=w.serve_forever, daemon=True).start()


class Echo(socketserver.BaseRequestHandler):
    def handle(self):
        while True:
            x = self.request.recv(65536)
            if not x: break
            self.request.sendall(x)


e9 = Web((WEB, 9000), Echo); threading.Thread(target=e9.serve_forever, daemon=True).start()


# ---------------------------------------------------------------- proxy thử: SOCKS5 (user/pass) + HTTP CONNECT (Basic), đi ra bằng 198.51.100.8 + mang dấu
def out_conn(host, port):
    c = socket.socket(); c.setsockopt(socket.SOL_SOCKET, socket.SO_MARK, MARK); c.bind((PX_OUT, 0)); c.settimeout(5)
    c.connect((host, port)); c.settimeout(None); return c


def pipe(a, b):
    """Chuyển 2 chiều, hỗ trợ đóng 1 chiều (bên này hết gửi → báo bên kia hết gửi, vẫn nhận tiếp chiều còn lại)."""
    live = {a, b}
    try:
        while live:
            r, _, _ = select.select(list(live), [], [], 60)
            if not r: break
            for s in r:
                o = b if s is a else a
                x = s.recv(65536)
                if x: o.sendall(x); continue
                live.discard(s)
                try: o.shutdown(socket.SHUT_WR)
                except OSError: pass
    except OSError: pass
    finally:
        for s in (a, b):
            try: s.close()
            except OSError: pass


PSTATE = {"socks": None, "http": None, "conns": 0, "last": None, "dns_delay": 0.0}


class Socks(socketserver.BaseRequestHandler):
    def handle(self):
        s = self.request; PSTATE["conns"] += 1
        try:
            v, n = s.recv(2); m = s.recv(n)
            if 2 not in m: s.sendall(b"\x05\xff"); return
            s.sendall(b"\x05\x02")
            hdr = s.recv(2); u = s.recv(hdr[1]); pl = s.recv(1)[0]; p = s.recv(pl)
            if (u.decode(), p.decode()) != (USER, PASS): s.sendall(b"\x01\x01"); return
            s.sendall(b"\x01\x00")
            h = s.recv(4); at = h[3]
            if at == 1: host = socket.inet_ntoa(s.recv(4))
            elif at == 3: host = s.recv(s.recv(1)[0]).decode()
            else: s.sendall(b"\x05\x08\x00\x01" + b"\0" * 6); return
            port = struct.unpack(">H", s.recv(2))[0]
            PSTATE["last"] = host
            if host in ("api.ipify.org", "web.test", "tls.test", "css.thu.vn"): host = WEB
            try: o = out_conn(host, port)
            except OSError: s.sendall(b"\x05\x05\x00\x01" + b"\0" * 6); return
            s.sendall(b"\x05\x00\x00\x01" + socket.inet_aton(PX) + b"\x04\x38")
            pipe(s, o)
        except Exception: pass


class Http(socketserver.BaseRequestHandler):
    def handle(self):
        s = self.request; PSTATE["conns"] += 1
        try:
            d = b""
            while b"\r\n\r\n" not in d:
                x = s.recv(4096)
                if not x: return
                d += x
            lines = d.split(b"\r\n"); f = lines[0].split()
            if f[0] != b"CONNECT": s.sendall(b"HTTP/1.1 405 No\r\n\r\n"); return
            want = b"Basic " + base64.b64encode((USER + ":" + PASS).encode())
            if not any(l.lower().startswith(b"proxy-authorization:") and l.split(b":", 1)[1].strip() == want for l in lines[1:]):
                s.sendall(b"HTTP/1.1 407 Auth\r\nProxy-Authenticate: Basic\r\n\r\n"); return
            host, _, port = f[1].decode().rpartition(":")
            PSTATE["last"] = host
            if host in ("api.ipify.org", "web.test", "tls.test", "css.thu.vn"): host = WEB
            try: o = out_conn(host, int(port))
            except OSError: s.sendall(b"HTTP/1.1 502 Bad Gateway\r\n\r\n"); return
            s.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
            pipe(s, o)
        except Exception: pass


def start_proxy(kind):
    srv = Web((PX, 1080 if kind == "socks" else 3128), Socks if kind == "socks" else Http)
    threading.Thread(target=srv.serve_forever, daemon=True).start(); PSTATE[kind] = srv


def stop_proxy(kind):
    srv = PSTATE.get(kind)
    if srv: srv.shutdown(); srv.server_close(); PSTATE[kind] = None


start_proxy("socks"); start_proxy("http")

# ---------------------------------------------------------------- máy DNS giả: nhà mạng 192.168.1.1 (UDP → 127.0.0.1), thật 1.1.1.1 + 8.8.8.8 (UDP+TCP → 203.0.113.5)
DNS_HITS = {"isp": 0, "tcp": 0, "udp": 0}


def dns_encode_name(name):
    return b"".join(bytes([len(p)]) + p.encode() for p in name.strip(".").split(".") if p) + b"\x00"


def dns_read_name(pkt, off):
    labels, end = [], None
    for _ in range(32):
        n = pkt[off]
        if n == 0:
            return ".".join(labels), (end if end is not None else off + 1)
        if (n & 0xC0) == 0xC0:
            if end is None: end = off + 2
            off = ((n & 0x3F) << 8) | pkt[off + 1]
        else:
            labels.append(pkt[off + 1:off + 1 + n].decode("latin1"))
            off += 1 + n
    return "", off


def dns_make_query(name, qtype=1, qid=0x1234):
    return struct.pack(">HHHHHH", qid, 0x0100, 1, 0, 0, 0) + dns_encode_name(name) + struct.pack(">HH", qtype, 1)


def dns_make_a_resp(req, ip, ttl=300):
    qid = struct.unpack(">H", req[:2])[0]
    _, off = dns_read_name(req, 12)
    qsec = req[12:off + 4]
    ans = b"\xc0\x0c" + struct.pack(">HHIH", 1, 1, ttl, 4) + socket.inet_aton(ip)
    return struct.pack(">HHHHHH", qid, 0x8180, 1, 1, 0, 0) + qsec + ans


def dns_parse_resp(resp):
    qid, flags, qd, an, _, _ = struct.unpack(">HHHHHH", resp[:12])
    rcode = flags & 0x0F
    off = 12
    for _ in range(qd):
        _, off = dns_read_name(resp, off)
        off += 4
    ips = []
    for _ in range(an):
        _, off = dns_read_name(resp, off)
        typ, cls, _, rdlen = struct.unpack(">HHIH", resp[off:off + 10])
        off += 10
        if typ == 1 and cls == 1 and rdlen == 4:
            ips.append(socket.inet_ntoa(resp[off:off + 4]))
        off += rdlen
    return qid, rcode, an, ips


class UdpSrv(socketserver.ThreadingMixIn, socketserver.UDPServer):
    allow_reuse_address = True; daemon_threads = True


def start_dns_udp(ip, ans_ip, key):
    class H(socketserver.BaseRequestHandler):
        def handle(self):
            data, sock = self.request
            if len(data) < 12: return
            DNS_HITS[key] += 1
            sock.sendto(dns_make_a_resp(data, ans_ip, ttl=3000 if key == "isp" else 300), self.client_address)
    srv = UdpSrv((ip, 53), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def start_dns_tcp(ip, ans_ip):
    class H(socketserver.BaseRequestHandler):
        def handle(self):
            s = self.request; s.settimeout(20)
            try:
                while True:
                    lb = b""
                    while len(lb) < 2:
                        x = s.recv(2 - len(lb))
                        if not x: return
                        lb += x
                    n = struct.unpack(">H", lb)[0]
                    req = b""
                    while len(req) < n:
                        x = s.recv(n - len(req))
                        if not x: return
                        req += x
                    if PSTATE["dns_delay"] > 0:
                        time.sleep(PSTATE["dns_delay"])
                    DNS_HITS["tcp"] += 1
                    resp = dns_make_a_resp(req, ans_ip, ttl=300)
                    s.sendall(struct.pack(">H", len(resp)) + resp)
            except OSError:
                pass
    srv = Web((ip, 53), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


start_dns_udp(ISP_DNS, "127.0.0.1", "isp")
for dip in (TRACE, DNS2):
    start_dns_udp(dip, WEB, "udp")
    start_dns_tcp(dip, WEB)


def dns_udp(server_ip, name, qtype=1, timeout=5.0):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(timeout)
    try:
        qid = int(time.time() * 1000) & 0xFFFF
        s.sendto(dns_make_query(name, qtype, qid), (server_ip, 53))
        data, addr = s.recvfrom(4096)
        _, rcode, an, ips = dns_parse_resp(data)
        return rcode, an, ips, addr
    except OSError as e:
        return -1, 0, ["ERR " + str(e)], None
    finally:
        s.close()


def dns_tcp(server_ip, name, qtype=1, timeout=5.0):
    s = None
    try:
        s = socket.create_connection((server_ip, 53), timeout=timeout)
        q = dns_make_query(name, qtype, 0x4567)
        s.sendall(struct.pack(">H", len(q)) + q)
        lb = b""
        while len(lb) < 2:
            x = s.recv(2 - len(lb))
            if not x: return -1, 0, ["EOF"]
            lb += x
        n = struct.unpack(">H", lb)[0]
        data = b""
        while len(data) < n:
            x = s.recv(n - len(data))
            if not x: break
            data += x
        _, rcode, an, ips = dns_parse_resp(data)
        return rcode, an, ips
    except OSError as e:
        return -1, 0, ["ERR " + str(e)]
    finally:
        if s: s.close()

D = "/tmp/cbpx-test"; PUBF = D + "/pub.json"
sh("rm", "-rf", D); os.makedirs(D)
ENV = dict(os.environ, CBPX_PUB=PUBF)


def conf(path, kind, port, pw=PASS, ips=(PX,), dns=None):
    c = {"kind": kind, "host": "proxy.test", "ips": list(ips), "port": port, "user": USER, "pass": pw}
    if dns is not None: c["dns"] = dns
    json.dump(c, open(path, "w"))
    return path


def cb(*a, t=40):
    r = subprocess.run([BIN] + list(a), capture_output=True, text=True, env=ENV, timeout=t)
    try: return json.loads(r.stdout.strip().splitlines()[-1]), r
    except Exception: return {}, r


def app_ip(host=WEB, port=80, path="/"):
    """App bình thường (không dấu) hỏi web: trả IP web thấy."""
    try:
        s = socket.create_connection((host, port), timeout=8)
        s.sendall(b"GET " + path.encode() + b" HTTP/1.1\r\nHost: x\r\n\r\n")
        d = b""
        while True:
            x = s.recv(65536)
            if not x: break
            d += x
        s.close()
        return d.split(b"\r\n\r\n", 1)[1].decode() if b"\r\n\r\n" in d else "?"
    except OSError as e:
        return "ERR " + str(e)


def st(): return cb("status", "-d", D)[0]


print("1. Thử proxy (cbproxy test)")
j, r = cb("test", "-c", conf(D + "/s.json", "socks5", 1080))
ck("SOCKS5 + user/pass đúng → ok, IP ra 198.51.100.8", j.get("ok") and j.get("kind") == "socks5" and j.get("ip") == PX_OUT, (j, r.stderr[-200:]))
j, _ = cb("test", "-c", conf(D + "/bad.json", "socks5", 1080, pw="sai"))
ck("SOCKS5 sai mật khẩu → báo SAI user / mật khẩu", not j.get("ok") and "SAI user" in j.get("err", ""), j)
j, _ = cb("test", "-c", conf(D + "/a.json", "auto", 3128))
ck("kiểu 'tự nhận' với proxy HTTP → nhận ra http, IP ra đúng", j.get("ok") and j.get("kind") == "http" and j.get("ip") == PX_OUT, j)
j, _ = cb("test", "-c", conf(D + "/dead.json", "auto", 1999))
ck("proxy chết (cổng đóng) → báo không nối được", not j.get("ok") and "không nối được" in j.get("err", ""), j)

print("2. Bật (up) — SOCKS5")
ck("chưa bật: app đi thẳng (web thấy 203.0.113.5)", app_ip() == WEB, app_ip())
j, r = cb("up", "-c", conf(D + "/up.json", "socks5", 1080), "-d", D)
ck("up → ok, chế độ proxy, đã gắn iptables, IP ra 198.51.100.8", j.get("ok") and j["state"]["mode"] == "proxy" and j["state"]["rules"] and j["state"]["ip"] == PX_OUT, (j, r.stderr[-300:]))
ck("app thường (không biết gì về proxy) → web thấy IP của proxy", app_ip() == PX_OUT, app_ip())
ck("trang báo IP kiểu Cloudflare cũng thấy IP proxy", "ip=" + PX_OUT in app_ip(TRACE, 80, "/cdn-cgi/trace"), app_ip(TRACE, 80, "/cdn-cgi/trace"))
big = app_ip(WEB, 80, "/big")
ck("tải 5 MB qua proxy: đủ, đúng từng byte", big == "x" * (5 * 1024 * 1024), len(big))
s = socket.create_connection((WEB, 9000), timeout=5); payload = os.urandom(2 * 1024 * 1024); got = bytearray()
threading.Thread(target=lambda: (s.sendall(payload), s.shutdown(socket.SHUT_WR)), daemon=True).start()
while True:
    x = s.recv(65536)
    if not x: break
    got += x
s.close()
ck("gửi + nhận 2 MB 2 chiều (đóng 1 chiều đúng cách)", bytes(got) == payload, len(got))
ck("cổng nội bộ / loopback KHÔNG qua proxy", socket.create_connection(("127.0.0.1", 12081), timeout=2) is not None)
ck("iptables: có chain CBPX + chặn UDP 443 (CBPXF)", sh("iptables", "-t", "nat", "-C", "OUTPUT", "-j", "CBPX").returncode == 0 and "443" in sh("iptables", "-S", "CBPXF").stdout,
   sh("iptables", "-S", "CBPXF").stdout)

# 27/11 · đọc trước tên miền (SNI / Host) ở cổng web → proxy nhận TÊN MIỀN (kho proxy CloudBlue mới đi được IPv6 riêng của ô)
def raw_req(host, port, data, read=True):
    try:
        s = socket.create_connection((host, port), timeout=8); s.sendall(data); d = b""
        if read:
            while True:
                x = s.recv(65536)
                if not x: break
                d += x
        else:
            time.sleep(0.6)
        s.close(); return d
    except OSError as e:
        return ("ERR " + str(e)).encode()


def client_hello(sni):
    n = sni.encode()
    ext = struct.pack(">HHHBH", 0, len(n) + 5, len(n) + 3, 0, len(n)) + n
    ext += struct.pack(">HH", 0x0033, 1200) + os.urandom(1200)            # khoá chia sẻ dài (như ML-KEM) → ClientHello qua 2 gói TCP
    body = b"\x03\x03" + os.urandom(32) + b"\x00" + struct.pack(">H", 2) + b"\x13\x01" + b"\x01\x00" + struct.pack(">H", len(ext)) + ext
    hs = b"\x01" + struct.pack(">I", len(body))[1:] + body
    return b"\x16\x03\x01" + struct.pack(">H", len(hs)) + hs


PSTATE["last"] = None
d = raw_req(WEB, 80, b"GET / HTTP/1.1\r\nHost: Web.Test\r\nUser-Agent: t\r\n\r\n")
ck("HTTP cổng 80 có dòng Host tên miền → proxy nhận tên miền 'web.test' (không phải IP), trang vẫn trả đúng", PSTATE["last"] == "web.test" and d.endswith(PX_OUT.encode()), (PSTATE["last"], d[-60:]))
PSTATE["last"] = None
raw_req(WEB, 443, client_hello("tls.test"), read=False)
ck("TLS cổng 443: đọc SNI 'tls.test' trong ClientHello (dài, qua 2 gói) → proxy nhận tên miền", PSTATE["last"] == "tls.test", PSTATE["last"])
PSTATE["last"] = None
d = raw_req(WEB, 80, b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
ck("Host không phải tên miền thật ('x') → đi theo IP như cũ", PSTATE["last"] == WEB and d.endswith(PX_OUT.encode()), (PSTATE["last"], d[-40:]))
PSTATE["last"] = None
t0 = time.time(); s9 = socket.create_connection((WEB, 9000), timeout=5); s9.sendall(b"hi"); s9.shutdown(socket.SHUT_WR); e9 = s9.recv(10); s9.close()
ck("cổng không phải web (9000) → không chờ đọc trước, đi theo IP, không trễ thêm", PSTATE["last"] == WEB and e9 == b"hi" and time.time() - t0 < 0.2, (PSTATE["last"], e9, round(time.time() - t0, 3)))
pub = json.load(open(PUBF)) if os.path.isfile(PUBF) else {}
ck("trạng thái công khai (adb thường đọc) có chế độ + IP ra, KHÔNG có mật khẩu", pub.get("mode") == "proxy" and pub.get("ip") == PX_OUT and PASS not in json.dumps(pub), pub)

print("3. Đích không tới được qua proxy → báo lỗi, KHÔNG đi thẳng (không lộ IP)")
r9 = app_ip(WEB, 9999)
ck("cổng đóng phía đích → app thấy lỗi / đóng, proxy vẫn dùng", r9 != WEB and st().get("mode") == "proxy", (r9, st()))

print("4. Proxy chết → tự đi mạng thường → proxy sống lại → quay lại proxy")
stop_proxy("socks")
ips = [app_ip() for _ in range(4)]
ck("proxy chết: app VẪN vào được web (đi thẳng)", all(x == WEB for x in ips), ips)
ck("trạng thái chuyển 'direct' + lý do", wait(lambda: st().get("mode") == "direct", 10) and st().get("err"), st())
t0 = time.time(); start_proxy("socks")
ck("proxy sống lại → tự quay về 'proxy' (≤ ~20 giây)", wait(lambda: st().get("mode") == "proxy", 30, 0.5), (st(), time.time() - t0))
ck("… app lại đi qua proxy", wait(lambda: app_ip() == PX_OUT, 5), app_ip())

print("5. Tiến trình proxy chết bất ngờ → gỡ iptables ngay, tự bật lại")
wp = int(open(D + "/worker.pid").read())
os.kill(wp, 9)
ck("tự bật lại tiến trình mới + gắn lại iptables", wait(lambda: st().get("running") and st().get("rules") and int(open(D + "/worker.pid").read()) != wp, 15, 0.3), st())
ck("… app vẫn qua proxy", wait(lambda: app_ip() == PX_OUT, 10), app_ip())
sh("iptables", "-t", "nat", "-D", "OUTPUT", "-j", "CBPX")
ck("iptables bị xoá mất (Android nạp lại) → tự gắn lại trong ~15 giây", wait(lambda: sh("iptables", "-t", "nat", "-C", "OUTPUT", "-j", "CBPX").returncode == 0, 25, 0.5))

print("6. Đổi sang proxy HTTP (up lần 2 thay bản cũ)")
j, r = cb("up", "-c", conf(D + "/h.json", "http", 3128), "-d", D)
ck("up HTTP → proxy, kiểu http", j.get("ok") and j["state"]["mode"] == "proxy" and j["state"]["kind"] == "http", (j, r.stderr[-200:]))
ck("chỉ còn 1 bộ iptables (không chồng 2 lần)", sh("iptables", "-t", "nat", "-S", "OUTPUT").stdout.count("CBPX") == 1, sh("iptables", "-t", "nat", "-S", "OUTPUT").stdout)
ck("app qua proxy HTTP", app_ip() == PX_OUT, app_ip())

print("7. Sai mật khẩu từ đầu → vẫn bật nhưng đi mạng thường (máy không mất mạng)")
j, _ = cb("up", "-c", conf(D + "/w.json", "socks5", 1080, pw="sai"), "-d", D)
ck("up với mật khẩu sai → chế độ direct + lý do 'SAI user / mật khẩu'", j.get("ok") and j["state"]["mode"] == "direct" and "SAI user" in j["state"].get("err", ""), j)
ck("app vẫn vào web (đi thẳng)", app_ip() == WEB, app_ip())

print("8. Tắt (down)")
j, _ = cb("down", "-d", D)
ck("down → gỡ sạch iptables, tiến trình dừng", j.get("ok") and not j.get("rules") and not st().get("running") and "CBPX" not in sh("iptables-save").stdout, (j, st()))
ck("app đi thẳng như chưa từng bật", app_ip() == WEB, app_ip())
ck("không còn file trạng thái công khai", not os.path.exists(PUBF))

print("9. DNS qua proxy (02.01a)")
# (g) conf KHÔNG có dns → hỏi 192.168.1.1 vẫn ra 127.0.0.1, không có chuỗi CBPXD
j, _ = cb("up", "-c", conf(D + "/nodns.json", "socks5", 1080), "-d", D)
rc, an, ips, addr = dns_udp(ISP_DNS, "css.thu.vn")
ck("(g) conf không có dns → hỏi 192.168.1.1 vẫn ra 127.0.0.1, không có chuỗi CBPXD",
   j.get("ok") and ips == ["127.0.0.1"] and "CBPXD" not in sh("iptables", "-t", "nat", "-S").stdout, (ips, sh("iptables", "-t", "nat", "-S").stdout))

# (j) chuẩn bị script CBPX_PING gửi câu hỏi UDP tới 192.168.1.1
PING_SH = D + "/fake_ping.sh"
with open(PING_SH, "w") as f:
    f.write("#!/bin/sh\nexec %s -c 'import socket,sys\n"
            "try:\n"
            " n=sys.argv[-1]\n"
            " q=b\"\\x12\\x34\\x01\\x00\\x00\\x01\\x00\\x00\\x00\\x00\\x00\\x00\"+b\"\".join(bytes([len(p)])+p.encode() for p in n.split(\".\") if p)+b\"\\x00\\x00\\x01\\x00\\x01\"\n"
            " s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.settimeout(1.5)\n"
            " s.sendto(q,(\"%s\",53)); s.recvfrom(512)\n"
            "except Exception: pass\n' \"$@\"\n" % (sys.executable, ISP_DNS))
os.chmod(PING_SH, 0o755)
ENV["CBPX_PING"] = PING_SH

j, r = cb("up", "-c", conf(D + "/dns.json", "socks5", 1080, dns=True), "-d", D)
ck("up với dns=true → ok, chế độ proxy", j.get("ok") and j["state"]["mode"] == "proxy", (j, r.stderr[-300:]))
ck("(j) tự kiểm DNS → trạng thái dns='qua' và có đếm dns_q", wait(lambda: st().get("dns") == "qua" and st().get("dns_q", 0) > 0, 10, 0.2), st())

# (a) app hỏi 192.168.1.1 → nhận 203.0.113.5 và gói trả lời mang đúng nguồn 192.168.1.1:53
rc, an, ips, addr = dns_udp(ISP_DNS, "css.thu.vn")
ck("(a) hỏi 192.168.1.1 → nhận 203.0.113.5, nguồn trả lời đúng 192.168.1.1:53",
   rc == 0 and ips == [WEB] and addr == (ISP_DNS, 53), (rc, ips, addr))

# (b) AAAA (28) và HTTPS (65) → NOERROR rỗng
rc28, an28, ips28, _ = dns_udp(ISP_DNS, "css.thu.vn", qtype=28)
rc65, an65, ips65, _ = dns_udp(ISP_DNS, "css.thu.vn", qtype=65)
ck("(b) AAAA và loại 65 → trả NOERROR rỗng", rc28 == 0 and an28 == 0 and rc65 == 0 and an65 == 0, ((rc28, an28), (rc65, an65)))

# (c) hỏi lần 2 lấy từ đệm (không tăng lượt hỏi ra máy DNS thật)
tcp_before, udp_before = DNS_HITS["tcp"], DNS_HITS["udp"]
rc, an, ips, addr = dns_udp(ISP_DNS, "css.thu.vn")
ck("(c) hỏi lần 2 lấy từ đệm", rc == 0 and ips == [WEB] and DNS_HITS["tcp"] == tcp_before and DNS_HITS["udp"] == udp_before,
   (ips, tcp_before, DNS_HITS["tcp"], udp_before, DNS_HITS["udp"]))

# (d) đường proxy chậm 2 giây → đường phụ trả trong < 1,5 giây
PSTATE["dns_delay"] = 2.0
t0 = time.time()
rc, an, ips, addr = dns_udp(ISP_DNS, "cham.thu.vn")
dt = time.time() - t0
PSTATE["dns_delay"] = 0.0
ck("(d) đường proxy chậm 2 giây → trả 203.0.113.5 trong < 1,5 giây", rc == 0 and ips == [WEB] and dt < 1.5, (rc, ips, round(dt, 3)))

# (e) hỏi bằng TCP 53
rc, an, ips = dns_tcp(ISP_DNS, "tcp.thu.vn")
ck("(e) hỏi DNS qua TCP 53 → nhận 203.0.113.5", rc == 0 and ips == [WEB], (rc, ips))

# (f) app nối 127.0.0.1:80 có Host: css.thu.vn → web thấy IP proxy; không có Host hợp lệ → không treo, không lặp
d1 = raw_req("127.0.0.1", 80, b"GET / HTTP/1.1\r\nHost: css.thu.vn\r\n\r\n")
t0 = time.time()
d2 = raw_req("127.0.0.1", 80, b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
dt2 = time.time() - t0
ck("(f) nối 127.0.0.1:80 với Host: css.thu.vn → qua proxy; không Host hợp lệ → không treo, không lặp",
   d1.endswith(PX_OUT.encode()) and PX_OUT.encode() not in d2 and dt2 < 2.0, (d1[-40:], d2[:40], round(dt2, 3)))

# (h) tắt proxy giả → về đi thẳng và DNS trở lại hỏi 192.168.1.1; bật lại → qua cbproxy
stop_proxy("socks")
_ = [app_ip() for _ in range(4)]
ck("(h1) tắt proxy → chuyển direct và DNS quay lại hỏi 192.168.1.1 (ra 127.0.0.1)",
   wait(lambda: st().get("mode") == "direct" and dns_udp(ISP_DNS, "css.thu.vn")[2] == ["127.0.0.1"], 12, 0.3),
   (st().get("mode"), dns_udp(ISP_DNS, "css.thu.vn")))
start_proxy("socks")
ck("(h2) bật lại proxy → về chế độ proxy và DNS đi qua cbproxy (ra 203.0.113.5)",
   wait(lambda: st().get("mode") == "proxy" and dns_udp(ISP_DNS, "phuchoi.thu.vn")[2] == [WEB], 30, 0.5),
   (st().get("mode"), dns_udp(ISP_DNS, "phuchoi.thu.vn")))

# (i) kill -9 worker → super gỡ sạch rồi bật lại; down → không còn chuỗi nào tên CBPX*
wp = int(open(D + "/worker.pid").read())
os.kill(wp, 9)
ck("(i1) kill -9 worker → super gỡ sạch rồi bật lại + DNS chạy lại",
   wait(lambda: st().get("running") and st().get("rules") and int(open(D + "/worker.pid").read()) != wp and dns_udp(ISP_DNS, "saukill.thu.vn")[2] == [WEB], 15, 0.3),
   st())
j, _ = cb("down", "-d", D)
v6out = sh("ip6tables-save").stdout
ck("(i2) down → không còn chuỗi nào tên CBPX* (IPv4 + IPv6)",
   j.get("ok") and not j.get("rules") and "CBPX" not in sh("iptables-save").stdout and "CBPX" not in v6out,
   (j, sh("iptables-save").stdout[:300], v6out[:300]))

print(f"\ncbproxy: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)
