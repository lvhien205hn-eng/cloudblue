# -*- coding: utf-8 -*-
"""02/01r5 · #173: thử THẬT « cbvpn tun » trên máy Windows của GitHub (có quyền quản trị): card mạng ảo, VPN Gate + Tor thật.
   python tun_that.py --dir <thư mục có cbvpn.exe, wintun.dll, tor\\tor\\tor.exe>
   Nhật ký Actions là công khai → mọi IP chỉ in 2 cụm đầu. Bước nào hỏng vẫn chạy tiếp, cuối cùng mới trả mã lỗi."""
import argparse, ctypes, http.client, json, os, re, secrets, socket, ssl, struct, subprocess, sys, threading, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = argparse.ArgumentParser(); P.add_argument("--dir", required=True); P.add_argument("--exe", default="cbvpn.exe"); A = P.parse_args()
D = os.path.abspath(A.dir); EXE = os.path.join(D, A.exe); VPN = os.path.join(D, "du-lieu"); os.makedirs(VPN, exist_ok=True)
KHOA = secrets.token_hex(24); CONG = 12097; MK = secrets.token_hex(12)
kq = []; T0 = time.time()


def che(ip):
    ip = str(ip or "")
    return "v6" if ":" in ip else ".".join(ip.split(".")[:2] + ["x", "x"]) if ip.count(".") == 3 else ip or "?"


def ck(ten, dat, them=""):
    kq.append((ten, bool(dat)))
    print("%6.1fs  %s  %s%s" % (time.time() - T0, "OK  " if dat else "HONG", ten, (" · " + str(them)) if them != "" else ""), flush=True)
    return bool(dat)


class H(http.client.HTTPSConnection):
    """HTTPS có thể gắn địa chỉ nguồn (giả làm chương trình điều khiển từ xa gắn vào card vật lý)."""
    def __init__(self, host, nguon=None, timeout=12):
        super().__init__(host, timeout=timeout, context=ssl.create_default_context(), source_address=(nguon, 0) if nguon else None)


def trace(c=None, nguon=None, timeout=12):
    moi = c is None
    c = c or H("www.cloudflare.com", nguon, timeout)
    try:
        c.request("GET", "/cdn-cgi/trace", headers={"User-Agent": "curl/8"}); r = c.getresponse(); b = r.read().decode("utf-8", "replace")
        g = dict(x.split("=", 1) for x in b.splitlines() if "=" in x)
        return g.get("ip", ""), g.get("loc", "")
    finally:
        if moi: c.close()


def trace_cho(dk, han=20, nguon=None):
    """Hỏi lại tới khi dk(ip, loc) đúng hoặc hết hạn → (ip, loc, số giây)."""
    t = time.time(); ip = loc = ""
    while time.time() - t < han:
        try:
            ip, loc = trace(nguon=nguon, timeout=8)
            if dk(ip, loc): return ip, loc, time.time() - t
        except Exception as e: loc = "loi %s" % type(e).__name__
        time.sleep(0.4)
    return ip, loc, time.time() - t


def goi(m, p, b=None, timeout=60):
    c = http.client.HTTPConnection("127.0.0.1", CONG, timeout=timeout)
    try:
        c.request(m, p, json.dumps(b) if b is not None else None, {"X-Khoa": KHOA, "Content-Type": "application/json"})
        return json.loads(c.getresponse().read().decode("utf-8"))
    except Exception as e: return {"ok": False, "loi": "%s" % e}
    finally: c.close()


def card():
    try: return json.load(open(os.path.join(VPN, "card.json"), encoding="utf-8"))
    except Exception: return {}


def cho(dk, han):
    t = time.time()
    while time.time() - t < han:
        if dk(): return time.time() - t
        time.sleep(0.1)
    return None


def ps(lenh):
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", lenh], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
    return r.stdout.decode("utf-8", "replace").strip()


def co_card(): return "CloudBlue IP" in ps("Get-NetAdapter -IncludeHidden -ErrorAction SilentlyContinue | Where-Object Name -eq 'CloudBlue IP' | ForEach-Object Name")
def bang_duong(): return ps("Get-NetRoute -PolicyStore ActiveStore | Sort-Object DestinationPrefix,ifIndex,NextHop | ForEach-Object { \"$($_.DestinationPrefix) $($_.NextHop) $($_.ifIndex)\" }")


class _TcpRowPid(ctypes.Structure):
    _fields_ = [("dwState", ctypes.c_uint32), ("dwLocalAddr", ctypes.c_uint32), ("dwLocalPort", ctypes.c_uint32),
                ("dwRemoteAddr", ctypes.c_uint32), ("dwRemotePort", ctypes.c_uint32), ("dwOwningPid", ctypes.c_uint32)]


class _TcpRow(ctypes.Structure):
    _fields_ = [("dwState", ctypes.c_uint32), ("dwLocalAddr", ctypes.c_uint32), ("dwLocalPort", ctypes.c_uint32),
                ("dwRemoteAddr", ctypes.c_uint32), ("dwRemotePort", ctypes.c_uint32)]


def doc_tcp(pid=None):
    """Đọc bảng TCP IPv4 (GetExtendedTcpTable, AF_INET=2, TCP_TABLE_OWNER_PID_ALL=5); lọc theo pid nếu có."""
    iphlp = ctypes.windll.iphlpapi
    iphlp.GetExtendedTcpTable.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32), ctypes.c_int, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32]
    iphlp.GetExtendedTcpTable.restype = ctypes.c_uint32
    sz = ctypes.c_uint32(0)
    rc = iphlp.GetExtendedTcpTable(None, ctypes.byref(sz), 0, 2, 5, 0)
    buf = None
    for _ in range(4):
        if rc == 0 and buf is not None: break
        if rc != 122 or sz.value < 4: return []
        buf = ctypes.create_string_buffer(sz.value + 4096)
        sz.value = len(buf)
        rc = iphlp.GetExtendedTcpTable(buf, ctypes.byref(sz), 0, 2, 5, 0)
    if rc != 0 or buf is None: return []
    n = min(struct.unpack_from("<I", buf.raw, 0)[0], (len(buf) - 4) // ctypes.sizeof(_TcpRowPid))
    rows = (_TcpRowPid * n).from_buffer_copy(buf, 4)
    return [r for r in rows if pid is None or r.dwOwningPid == pid]


def cat_tcp(pid, tap_ip):
    """Cắt kết nối TCP của tiến trình pid tới các IP trong tap_ip bằng SetTcpEntry (MIB_TCP_STATE_DELETE_TCB=12)."""
    iphlp = ctypes.windll.iphlpapi
    iphlp.SetTcpEntry.argtypes = [ctypes.c_void_p]
    iphlp.SetTcpEntry.restype = ctypes.c_uint32
    da_cat = 0
    for r in doc_tcp(pid):
        if socket.inet_ntoa(struct.pack("<I", r.dwRemoteAddr)) in tap_ip:
            row = _TcpRow(12, r.dwLocalAddr, r.dwLocalPort, r.dwRemoteAddr, r.dwRemotePort)
            if iphlp.SetTcpEntry(ctypes.byref(row)) == 0: da_cat += 1
    return da_cat


def bat():
    env = dict(os.environ, GODEBUG="x509usefallbackroots=1")
    p = subprocess.Popen([EXE, "tun", "-c", os.path.join(D, "conf.json")], cwd=D, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    threading.Thread(target=lambda: [print("        cbvpn:", x.decode("utf-8", "replace").rstrip()) for x in p.stdout], daemon=True).start()
    return p, cho(lambda: goi("GET", "/tt", timeout=3).get("ok"), 15)


json.dump({"khoa": KHOA, "api": "127.0.0.1:%d" % CONG, "dir": VPN, "tor": os.path.join(D, "tor", "tor", "tor.exe"), "vpngate": True, "tor_on": True,
           "tun": True, "thang": ["cloudblue.vn", "supabase.co"], "nghi_phut": 0}, open(os.path.join(D, "conf.json"), "w"))

# 1 — lúc đầu
ip0, loc0 = trace(); print("IP lúc đầu %s · nước %s · %s" % (che(ip0), loc0, sys.getwindowsversion()), flush=True)
duong0 = bang_duong()

# 2 — kết nối giữ sống suốt bài (giả làm đường điều khiển từ xa đã nối sẵn)
song = {"n": 0, "ngat": 0.0, "ip": set(), "loi": "", "chay": True}
def giu_song():
    c = H("www.cloudflare.com", timeout=15); cuoi = time.time()
    while song["chay"]:
        try:
            ip, _ = trace(c); song["ip"].add(ip); song["n"] += 1
            song["ngat"] = max(song["ngat"], time.time() - cuoi); cuoi = time.time()
        except Exception as e: song["loi"] = "%s sau %d lượt: %s" % (type(e).__name__, song["n"], e); return
        time.sleep(1)
threading.Thread(target=giu_song, daemon=True).start()
time.sleep(2)

# 3 — bật chương trình, chưa chọn nước
p, t = bat(); ck("chương trình trả lời", t is not None, "%.1fs" % (t or -1))
time.sleep(2); ip, loc = trace()
ck("chưa chọn nước → mạng giữ nguyên, chưa có card", ip == ip0 and not co_card() and card().get("bat") is False, card().get("loi"))
n = goi("GET", "/nuoc"); ds = n.get("nuoc") or []
ck("có danh sách nước", len(ds) >= 20, "%d nước, nhanh: %s" % (len(ds), ",".join(x["cc"] for x in ds if x["loai"] == "nhanh")))

# 4 — Nhật
t = time.time(); r = goi("POST", "/dat", {"may": "vps", "mk": MK, "cc": "JP", "xoay": "giu", "phut": 30, "ngat": False}); m = r.get("may") or {}
ck("chọn Nhật Bản", r.get("ok"), "%.1fs · %s ms · %s Mbps · %s" % (time.time() - t, m.get("ms"), m.get("mbps"), r.get("loi") or m.get("loai")))
t = cho(lambda: card().get("bat") is True, 15); ck("card mạng ảo mở trong 10 giây", t is not None and t <= 10, "%s · %s" % ("%.1fs" % t if t is not None else "không mở", card().get("loi") or ""))
ip1, loc1, t = trace_cho(lambda i, l: l == "JP", 15); ck("mọi ứng dụng ra mạng bằng IP Nhật", loc1 == "JP" and ip1 != ip0, "%s %s sau %.1fs" % (che(ip1), loc1, t))
o = subprocess.run(["curl.exe", "-s", "--max-time", "15", "https://www.cloudflare.com/cdn-cgi/trace"], stdout=subprocess.PIPE).stdout.decode()
ck("chương trình khác (curl) cũng vậy", "loc=JP" in o, (re.search(r"loc=\w+", o) or [""])[0])

# 5 — gắn vào card vật lý
c5 = card(); ip5, loc5, _ = trace_cho(lambda i, l: i == ip0, 10, nguon=c5.get("ip")); ck("kết nối gắn card vật lý vẫn đi mạng thường", ip5 == ip0, "%s %s" % (che(ip5), loc5))

# 6 — DNS
def tra(ten, fam=0):
    try: return sorted({x[4][0] for x in socket.getaddrinfo(ten, 443, fam, socket.SOCK_STREAM)})
    except OSError as e: return ["loi %s" % e.errno]
a = tra("example.com"); ck("tên miền: có IPv4, không lộ IPv6", a and all(re.fullmatch(r"[\d.]+", x) for x in a), "%d địa chỉ" % len(a))
ck("tên miền của CloudBlue vẫn tra được", all(re.fullmatch(r"[\d.]+", x) for x in tra("cloudblue.vn")))
t = time.time(); [tra("www.%s" % x) for x in ("google.com", "wikipedia.org", "github.com", "microsoft.com", "python.org")]; ck("tra 5 tên mới", time.time() - t < 8, "%.2fs" % (time.time() - t))

# 7 — UDP
def udp(ip, cong, goi_, han=5):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(han); t = time.time()
    try: s.connect((ip, cong)); s.send(goi_); return len(s.recv(2048)), time.time() - t
    except OSError as e: return "%s" % (e.errno or type(e).__name__), time.time() - t
    finally: s.close()
ntp = None
for h in ("time.cloudflare.com", "time.google.com"):
    x = tra(h, socket.AF_INET)
    if x and re.fullmatch(r"[\d.]+", x[0]):
        ntp = udp(x[0], 123, b"\x1b" + 47 * b"\0")
        if ntp[0] == 48: break
ck("UDP (kiểu game) đi được", ntp and ntp[0] == 48, ntp)
q = udp("1.1.1.1", 443, b"x" * 1200); ck("QUIC bị từ chối ngay để trình duyệt dùng đường thường", q[0] in ("10054", "10061") and q[1] < 2, q)

# 8 — tốc độ
def tai(byte, nha="speed.cloudflare.com", duong=""):
    c = H(nha, timeout=40); t = time.time(); n = 0
    try:
        c.request("GET", duong or "/__down?bytes=%d" % byte, headers={"User-Agent": "curl/8"}); r = c.getresponse(); t1 = time.time()
        if r.status != 200: return 0, "HTTP %s" % r.status
        while n < byte:
            b = r.read(min(65536, byte - n))
            if not b: break
            n += len(b)
            if time.time() - t > 30: break
        return n, n * 8 / max(0.01, time.time() - t1) / 1e6
    except Exception as e: return n, "%s" % type(e).__name__
    finally: c.close()
n_, mb = tai(6_000_000)
if n_ != 6_000_000:                 # Cloudflare đôi khi trả 403 / 429 cho IP VPN → đo lại bằng kho tải của Tor Project
    print("        trang đo Cloudflare: %s" % mb, flush=True)
    n_, mb = tai(6_000_000, "archive.torproject.org", "/tor-package-archive/torbrowser/16.0.4/tor-expert-bundle-windows-x86_64-16.0.4.tar.gz")
ck("tải 6 MB qua Nhật", n_ == 6_000_000, "%s Mbps" % (round(mb, 1) if isinstance(mb, float) else mb))

# 9 — đổi IP (khi VPN Nhật chậm, cbvpn có thể chuyển sang Tor Nhật → Cloudflare trả loc=T1)
t = time.time(); r = goi("POST", "/doi", {"may": "vps"}); m = r.get("may") or {}; loai = m.get("loai")
ok = ck("bấm Đổi IP", r.get("ok"), "%.1fs · %s" % (time.time() - t, r.get("loi") or loai or ""))
mong = "T1" if (ok and loai == "tor") else "JP"
if ok: ip2, loc2, t = trace_cho(lambda i, l: i != ip1 and l == mong, 15); ck("IP mới khác IP cũ, vẫn Nhật", ip2 != ip1 and loc2 == mong, "%s → %s %s" % (che(ip1), che(ip2), loc2))

# 11 — 30 kết nối song song
res = []
def mot():
    try: res.append(trace(timeout=25)[1])
    except Exception as e: res.append("loi")
ts = [threading.Thread(target=mot) for _ in range(30)]; t = time.time(); [x.start() for x in ts]; [x.join() for x in ts]
ck("30 kết nối cùng lúc", res.count(mong) >= 28, "%d/30 %s trong %.1fs" % (res.count(mong), mong, time.time() - t))

# 10 — nhóm nhiều nước
t = time.time(); r = goi("POST", "/dat", {"may": "vps", "mk": MK, "cc": "DE", "xoay": "giu", "phut": 30, "ngat": False}); m = r.get("may") or {}
ok = ck("chuyển sang Đức (nhóm chậm hơn)", r.get("ok"), "%.1fs · %s ms · %s Mbps · %s" % (time.time() - t, m.get("ms"), m.get("mbps"), r.get("loi") or m.get("loai")))
if ok:
    ip3, loc3, t = trace_cho(lambda i, l: l in ("T1", "DE"), 20); ck("IP Đức", loc3 in ("T1", "DE") and ip3 != ip0, "%s %s" % (che(ip3), loc3))
    n_, mb = tai(3_000_000)
    if n_ != 3_000_000:             # Cloudflare hay chặn trang đo với các nút ra Tor lớn (403 / 429) → đo bằng kho tải của chính Tor Project
        print("        trang đo Cloudflare: %s" % mb, flush=True)
        n_, mb = tai(3_000_000, "archive.torproject.org", "/tor-package-archive/torbrowser/16.0.4/tor-expert-bundle-windows-x86_64-16.0.4.tar.gz")
    ck("tải 3 MB qua Đức", n_ == 3_000_000, "%s Mbps" % (round(mb, 1) if isinstance(mb, float) else mb))
    ck("UDP vẫn đi được (mạng thường)", udp(tra("time.cloudflare.com", socket.AF_INET)[0], 123, b"\x1b" + 47 * b"\0")[0] == 48)

# 12 — chương trình chết đột ngột
r = goi("POST", "/dat", {"may": "vps", "mk": MK, "cc": "JP", "xoay": "giu", "phut": 30, "ngat": False}); cho(lambda: card().get("bat") is True, 8)
subprocess.run(["taskkill", "/F", "/PID", str(p.pid)], stdout=subprocess.DEVNULL); t = time.time()
ip4, loc4, t = trace_cho(lambda i, l: i == ip0, 20); ck("chương trình chết → máy tự về mạng thường ngay", ip4 == ip0 and t <= 8, "%.1fs" % t)
ck("card ảo tự biến mất", cho(lambda: not co_card(), 15) is not None)

# 13 — bật lại tự nối
p, t = bat(); ck("bật lại", t is not None)
ip6, loc6, t = trace_cho(lambda i, l: l == "JP", 60); ck("bật lại tự nối đúng nước đã chọn", loc6 == "JP", "%.1fs" % t)

# 16 — « Vào web Roblox » (#180)
n = goi("GET", "/nuoc"); ck("có 2 lựa chọn nhanh + tổng số IP", n.get("chon") == ["XR", "XA"] and int(n.get("tong") or 0) > 1200, "%s IP" % n.get("tong"))
t = time.time(); r = goi("POST", "/dat", {"may": "vps", "mk": MK, "cc": "XR", "xoay": "giu", "phut": 30}); m = r.get("may") or {}
if ck("chọn « Vào web Roblox »", r.get("ok") and m.get("chon") == "XR" and m.get("cc") not in ("", "VN", None), "%.1fs · %s · %s ms · %s" % (time.time() - t, m.get("cc"), m.get("ms"), r.get("loi") or "")):
    ipx, locx, t = trace_cho(lambda i, l: i != ip0 and l == m.get("cc"), 20)
    o = subprocess.run(["curl.exe", "-s", "-o", "NUL", "-L", "--max-time", "25", "-w", "%{http_code} %{url_effective}", "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                        "https://www.roblox.com/login"], stdout=subprocess.PIPE).stdout.decode()
    ck("trang đăng nhập Roblox mở được qua IP mới", ipx != ip0 and o.startswith("200 https://www.roblox.com/"), "%s %s · %s" % (che(ipx), locx, o))

# 17 — VPN bị chặn đứt giữa chừng, app cũ còn gửi « ngắt mạng » (#181): máy phải tự về mạng thường, KHÔNG BAO GIỜ mất mạng
r = goi("POST", "/dat", {"may": "vps", "mk": MK, "cc": "JP", "xoay": "giu", "phut": 30, "ngat": True}); m = r.get("may") or {}
ck("app cũ gửi « ngắt mạng » → nhận mà bỏ qua", r.get("ok") and m.get("ngat") is False, r.get("loi") or m.get("ngat"))
trace_cho(lambda i, l: l == "JP", 15)
ds_may = goi("GET", "/ds").get("may") or []
vip_set = {str(x[0]) for x in ds_may if re.fullmatch(r"[\d.]+", str(x[0]))}
try:
    for m_ in (json.load(open(os.path.join(VPN, "vpngate.json"), encoding="utf-8")).get("may") or []):
        ip_ = str((m_ or {}).get("ip") or "")
        if re.fullmatch(r"[\d.]+", ip_): vip_set.add(ip_)
except Exception: pass
ip_hien = str((goi("GET", "/may?ten=vps").get("may") or {}).get("ip") or "")
if re.fullmatch(r"[\d.]+", ip_hien): vip_set.add(ip_hien)
vip = sorted(vip_set)
kieu = "không rõ"; ip_may = ""
for x in ds_may:
    if isinstance(x, list) and len(x) >= 3 and ip_hien and (ip_hien == str(x[0]) or (len(x) > 5 and ip_hien == str(x[5]))):
        kieu = "UDP" if x[2] == 1 else "TCP"; ip_may = str(x[0]); break
print("        máy đang dùng trước khi chặn: %s · IP ra %s%s" % (kieu, che(ip_hien), (" · IP máy %s" % che(ip_may)) if ip_may and ip_may != ip_hien else ""), flush=True)
lt = {"chay": True, "cuoi": time.time(), "lau": 0.0, "ok": 0, "hong": 0, "ip": ""}
def lien_tuc():
    while lt["chay"]:
        try:
            i, _ = trace(timeout=6); lt["ok"] += 1; lt["ip"] = i
            lt["lau"] = max(lt["lau"], time.time() - lt["cuoi"]); lt["cuoi"] = time.time()
        except Exception: lt["hong"] += 1
        time.sleep(0.5)
ps("Set-NetFirewallProfile -All -Enabled True -DefaultOutboundAction Allow -DefaultInboundAction Allow")
threading.Thread(target=lien_tuc, daemon=True).start(); time.sleep(3)
o = ps("New-NetFirewallRule -DisplayName cbthu1 -Direction Outbound -Action Block -RemoteAddress %s | Out-Null; New-NetFirewallRule -DisplayName cbthu2 -Direction Outbound -Action Block -Program '%s' | Out-Null; "
       "(Get-NetFirewallRule -DisplayName cbthu* | Measure-Object).Count" % (",".join("'%s'" % x for x in vip), os.path.join(D, "tor", "tor", "tor.exe")))
cat0 = cat_tcp(p.pid, vip_set); da_cat = [cat0]
def cat_tiep():
    for _ in range(4):
        time.sleep(3); da_cat[0] += cat_tcp(p.pid, vip_set)
t_cat = threading.Thread(target=cat_tiep, daemon=True); t_cat.start()
ck("đã chặn đường tới %d máy VPN + Tor" % len(vip), len(vip) > 100 and o.strip().endswith("2"), o[-120:])
t = time.time(); ve = cho(lambda: lt["ip"] == ip0, 45); time.sleep(25)
t_cat.join(timeout=1)
print("        đã cắt %d kết nối TCP (lần đầu %d)" % (da_cat[0], cat0), flush=True)
m = goi("GET", "/may?ten=vps").get("may") or {}         # sau khi về mạng thường, máy được phép tự nối lại nếu tìm ra 1 máy VPN khác không nằm trong danh sách chặn
ck("VPN bị chặn đứt → tự về mạng thường", ve is not None and (lt["ip"] == ip0 or (m.get("trang") == "dang" and m.get("cc") == "JP")),
   "%s · trạng thái %s%s" % ("%.1fs" % ve if ve is not None else "không về", m.get("trang"), "" if lt["ip"] == ip0 else " · rồi tự nối lại bằng máy VPN khác"))
c = card(); ip8, loc8, t = trace_cho(lambda i, l: i == ip0, 10, nguon=c.get("ip") if c.get("bat") else None)
ck("phiên điều khiển MỚI (gắn card vật lý) vẫn nối được lúc VPN rớt", ip8 == ip0, "%.1fs" % t)
lt["chay"] = False; ck("mạng của máy đứng lâu nhất < 20 giây rồi tự chạy lại", lt["ok"] > 20 and lt["lau"] < 20, "%.1fs · %d lượt được, %d lượt hỏng" % (lt["lau"], lt["ok"], lt["hong"]))
ps("Remove-NetFirewallRule -DisplayName cbthu1; Remove-NetFirewallRule -DisplayName cbthu2")
r = goi("POST", "/dat", {"may": "vps", "mk": MK, "cc": "KR", "xoay": "giu", "phut": 30}); ip9, loc9, t = trace_cho(lambda i, l: l == "KR", 20)
ck("hết chặn → chọn nước khác nối lại được ngay", r.get("ok") and loc9 == "KR", "%s · %.1fs" % (r.get("loi") or loc9, t))

# 14, 15 — tắt
t = time.time(); r = goi("POST", "/bo", {"may": "vps"}); x = cho(lambda: card().get("bat") is False, 6)
ip7, loc7, t = trace_cho(lambda i, l: i == ip0, 15); ck("bấm Tắt → về IP thường", ip7 == ip0, "%.1fs" % t); ck("bấm Tắt → card biến mất", cho(lambda: not co_card(), 10) is not None)
goi("POST", "/tat"); ck("tắt hẳn < 5 giây", cho(lambda: p.poll() is not None, 5) is not None, p.poll())
time.sleep(2); duong1 = bang_duong()
ck("bảng đường mạng y như lúc đầu", duong1 == duong0, "" if duong1 == duong0 else "khác %d dòng" % len(set(duong1.splitlines()) ^ set(duong0.splitlines())))

# 2 — kết quả kết nối giữ sống
song["chay"] = False; time.sleep(1.5)
ck("kết nối đã mở từ trước KHÔNG rớt suốt bài", not song["loi"] and song["n"] > 20, song["loi"] or "%d lượt" % song["n"])
ck("… và vẫn là IP thật, ngắt lâu nhất < 5 giây", song["ip"] == {ip0} and song["ngat"] < 5, "%.1fs" % song["ngat"])

try:
    s = open(os.path.join(VPN, "cbvpn.log"), encoding="utf-8", errors="replace").read()
    print("---- nhật ký cbvpn (che IP)\n" + re.sub(r"\b(\d+\.\d+)\.\d+\.\d+\b", r"\1.x.x", s)[-5000:])
except OSError: pass
h = [x for x, d in kq if not d]; print("== %d/%d đạt · %.0f giây%s" % (len(kq) - len(h), len(kq), time.time() - T0, "" if not h else " · HỎNG: " + " | ".join(h)))
sys.exit(1 if h else 0)
