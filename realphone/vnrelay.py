# -*- coding: utf-8 -*-
# cb-gen: 2026122107 — SỐ ĐỜI của file (chỉ tăng). sua-tat-ca / cloudphoned KHÔNG cài file có số đời nhỏ hơn file đang chạy (chống tải nhầm bản cũ lên GitHub).
# vnrelay.py — 30/11a · VPS TRUNG CHUYỂN NỘI ĐỊA (đường trong nước cho web / iPhone) — MÁY CHỦ TỰ CÀI, không phải dán lệnh từng máy.
#
# VPS trong nước chạy frps + Caddy (tên miền mây xám). Mỗi máy chủ Windows chạy frpc.exe (tác vụ "CloudBlue-FRP", tự chạy khi Windows
# khởi động) mở 2 đường về VPS:
#     n<N>-ws   → cổng WebSocket của phát hình (STREAM_WS_PORT, mặc định 8020)   — web / iPhone:  wss://<tên miền>/n<N>/…
#     n<N>-tls  → cổng phát hình thẳng (STREAM_PORT, mặc định 8189)              — app:           <VPS>:<cổng>
#     n<N>-udp  → cổng UDP của đường UDP/WebRTC (cbrtc, STREAM_RTC_PORT = STREAM_PORT)  — 06/12e: VPS:<cùng số cổng n<N>-tls>/udp
#                 (máy chủ KHÔNG mở được cổng UDP trên modem vẫn có đường UDP: khách 4G → VPS (UDP) → frp → cbrtc; tắt riêng: VPS_UDP=0)
# N = phần số của NODE_ID (1–99). bluestream đọc RELAY_WSS / RELAY_DIRECT / RELAY_UDP trong cloudphone.conf rồi báo web (tự đọc lại khi file đổi).
#
# Cấu hình chung (địa chỉ VPS, mã FRP…) nằm ở bảng RIÊNG cloud_relay trên web (SQL v73 — chỉ khoá máy chủ đọc được; khách và trình
# duyệt KHÔNG đọc được). File này, mỗi lần chạy:
#   • máy chủ ĐÃ cài tay (có frp\frpc.toml + RELAY_WSS, đường đang thông) mà bảng còn trống → chép cấu hình lên bảng (1 lần);
#   • máy chủ CHƯA có → tải frpc ĐÚNG bản máy chủ mẫu đang chạy (đối chiếu SHA-256), ghi frpc.toml, tạo tác vụ, chạy, THỬ đường qua VPS
#     thông rồi mới ghi RELAY_WSS / RELAY_DIRECT (không thông thì không đụng đường khách đang đi);
#   • admin đổi mã FRP / đổi VPS / tắt trên web → mọi máy chủ tự làm theo (≤ 30 phút); frpc chết → bật lại;
#   • VPS hỏng 2 lượt liền → tạm quay về đường cũ, VPS sống lại → tự bật lại.
#   • 11/12h: VPS sắp hết băng thông tháng (≥ 97% hạn mức, đọc https://<host>/cb-bw.json + settings.data.relay_vps) → tạm đỗ TRƯỚC khi bị cắt, mua thêm / sang tháng (< ngưỡng − 2%) → tự bật lại.
#   • 11/12i: NHIỀU trung chuyển (SQL v96: VPS r1 + trung chuyển NHÀ h1 trên đường FPT nhà…) — đọc MỌI dòng cloud_relay, chọn theo (prio, id) + sức khoẻ
#     (TCP tới frps + HTTPS /cb-ok nối thẳng IP). Dòng đang đi hỏng → chuyển NGAY sang dòng khác đang thông; dòng ưu tiên hơn thông lại 2 lượt liền →
#     chỉ chuyển về khi máy chủ vắng khách trung chuyển (đổi frpc = rớt phiên) / đã đi dự phòng ≥ 6 giờ / 02–06 giờ sáng. Trung chuyển nhà không bao giờ
#     bị chặn băng thông. Máy chủ có CF_DNS_TOKEN tự sửa bản ghi A của trung chuyển nhà khi IP nhà đổi. Chỉ có 1 dòng → y hệt trước.
#   • 11/12j: trung chuyển NHÀ chỉ được dùng UDP (RELAY_UDP / TURN) khi STUN 3478 của trạm trả lời (modem nhà mở UDP qua UPnP — modem khởi động
#     lại là mất) · lượt dò thử ghi thêm u (STUN trả lời) / same (máy chủ cùng mạng với trạm) · `--probe-home` = dò ngay mọi trạm nhà (nút 🔎 Kiểm tra lại).
#   • 21/12r7 (#46, riêng máy thật): máy chủ cùng IP công khai với trạm nhà (same=True) mà modem chặn vòng IP công khai (hairpin) → nối thẳng
#     IP LAN nội bộ (stat.lan, stat.t < 900 giây) sau khi xác thực TCP frps + HTTPS /cb-ok ĐÚNG chứng chỉ tên miền; RELAY_WSS/DIRECT/UDP gửi khách vẫn là tên miền / IP công khai.
# Ai gọi: sua-tat-ca.py (mỗi lần cập nhật) · cloudphoned (30 phút / lần, --tu-dong) · tay: python vnrelay.py   (--chi-kiem = chỉ xem).
#         cpapi việc "relaycheck" (admin bấm 🔎 Kiểm tra lại): python vnrelay.py --probe-home  (chỉ dò + ghi seen, không đổi đường đi).
# KHÔNG BAO GIỜ in mã FRP / địa chỉ VPS ra màn hình hay nhật ký.
import os, sys, re, io, json, math, time, hashlib, http.client, socket, struct, subprocess, zipfile
import urllib.request, urllib.error, urllib.parse

VNRELAY_VER = "21/12r7"
WIN = os.name == "nt"
B = os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
FRP_DIR = os.path.join(B, "frp")
FRPC = os.path.join(FRP_DIR, "frpc.exe")
TOML = os.path.join(FRP_DIR, "frpc.toml")
FLOG = os.path.join(FRP_DIR, "frpc.log")
CONF_F = os.path.join(B, "cloudphone.conf")
LOGS = os.path.join(B, "logs")
STATE_F = os.path.join(LOGS, "relay.json")           # cloudphoned đọc file này → báo web (thẻ máy chủ)
LOCK_F = os.path.join(LOGS, "relay.lock")
TASK = "CloudBlue-FRP"
NW = 0x08000000 if WIN else 0
ONLY_CHECK = "--chi-kiem" in sys.argv
PROBE_HOME = "--probe-home" in sys.argv                # 11/12j: cpapi "relaycheck" — dò ngay mọi trạm nhà, in 1 dòng CBPROBE
UA = "cloudblue-vnrelay"
FRP_URL = "https://github.com/fatedier/frp/releases/download/v{v}/frp_{v}_windows_amd64.zip"
FRP_SUMS = "https://github.com/fatedier/frp/releases/download/v{v}/frp_sha256_checksums.txt"
PARK_AFTER = 2                                       # số lượt liền đường qua VPS không thông → tạm quay về đường cũ
BW_PARK_PCT = 97.0                                   # 11/12h: phần trăm hạn mức tháng thì tạm đỗ
BW_RESUME_GAP = 2.0                                  # đã đỗ vì băng thông thì chỉ bật lại khi pct < ngưỡng − 2 (chống bật/tắt liên tục)
BW_MAX_AGE = 3 * 3600                                # bộ đếm cũ hơn mức này thì coi như không biết
RELAY_KEYS = ("RELAY_WSS", "RELAY_DIRECT", "RELAY_UDP", "RELAY_TURN", "RELAY_TURN_KEY", "RELAY_TURN_VPS", "RELAY_TURN_VPS_KEY", "RELAY_TURN_TLS", "RELAY_TURN_TLS_KEY")
ROUTES_F = os.path.join(LOGS, "routes.json")          # 11/12i: sổ đường nối của phát hình (bluestream ghi 60 giây / lần) → máy chủ có vắng khách trung chuyển không
UP_NEED = 2                                          # 11/12i: dòng ưu tiên hơn phải thông 2 lượt liền mới chuyển về
FALLBACK_S = 6 * 3600                                # 11/12i: đã đi dự phòng ≥ 6 giờ → chuyển về dù còn khách
NIGHT_VN = (2, 6)                                    # 11/12i: 02:00–06:00 giờ VN (UTC+7) → chuyển về dù còn khách
QUIET_AGE = 180                                      # 11/12i: sổ đường nối cũ hơn mức này → không tin là vắng khách
NEXT_OK, NEXT_SOON, NEXT_NOW = 1800, 300, 120        # 11/12i: relay.json next_s — cloudphoned gọi lại vnrelay sau chừng này giây
DDNS_GAP = 600                                       # 11/12i: sửa bản ghi A của trung chuyển nhà tối đa 1 lần / 600 giây / máy chủ
SEEN_MIN_S = 600                                     # 11/12i·d: dò thử trung chuyển nhà (kể cả đang TẮT / không áp dụng máy chủ này) ≤ 1 lần / 600 giây / dòng
SEEN_MAX_HOME, SEEN_MAX = 3, 20                      # 11/12i·d: mỗi lượt dò thử tối đa 3 dòng nhà · relay.json "seen" giữ tối đa 20 dòng
CF_API = "https://api.cloudflare.com/client/v4"
NOT_PUB4 = ("0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12", "192.168.0.0/16", "198.18.0.0/15",
            "224.0.0.0/3")                           # 11/12i: IPv4 KHÔNG dùng được trên Internet (mạng nội bộ / CGNAT / loopback / multicast…)
LAN_NETS = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")   # 21/12r7: IPv4 mạng LAN nội bộ hợp lệ (RFC 1918)
LAN_STAT_MAX_AGE = 900                               # 21/12r7: stat.t của trạm nhà phải mới < 900 giây mới tin stat.lan
LAN_FAIL_MSG = "máy chủ này cùng IP với trạm nhưng không thấy trạm trong LAN (khác cục mạng hoặc trạm tắt)"
TOP_OURS = ("serveraddr", "serverport", "auth.method", "auth.token", "token", "loginfailexit", "log.to", "log.level", "log.maxdays")


def _ssl_ca_extra():
    """Windows cũ (10 1511 Lite) thiếu chứng chỉ gốc → nạp THÊM bộ Mozilla có sẵn trên máy (certifi / pip). Chỉ thêm, không bớt."""
    if not WIN: return
    try:
        import ssl
        if getattr(ssl, "_cb_extra", None) is not None: return
        cands = [os.environ.get("SSL_CERT_FILE") or "", r"C:\CloudBluePC\os\cacert.pem"]
        for mod in ("certifi", "pip._vendor.certifi"):
            try: cands.append(__import__(mod, fromlist=["where"]).where())
            except Exception: pass
        extra = [x for x in dict.fromkeys(cands) if x and os.path.isfile(x)]
        ssl._cb_extra = extra
        if not extra: return
        base, keep = ssl._create_default_https_context, {}
        def ctx(*a, **k):
            if a or k or "c" not in keep:
                c = base(*a, **k)
                for x in extra:
                    try: c.load_verify_locations(cafile=x)
                    except Exception: pass
                if a or k: return c
                keep["c"] = c
            return keep["c"]
        ssl._create_default_https_context = ctx
    except Exception: pass


def say(*a): print(*a, flush=True)


def run2(cmd, t=30):
    """(mã thoát, stdout + stderr) — mã -1 = quá giờ / không chạy được."""
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=t, creationflags=NW, stdin=subprocess.DEVNULL)
        return r.returncode, (r.stdout or b"").decode("utf-8", "replace") + (r.stderr or b"").decode("utf-8", "replace")
    except Exception as e:
        return -1, type(e).__name__


def ps(script, t=90): return run2(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], t)

def psq(s): return str(s).replace("'", "''")


def is_admin():
    if not WIN: return False
    try:
        import ctypes; return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception: return False


# ------------------------------------------------------------------ cloudphone.conf
def conf():
    c = {}
    try: raw = open(CONF_F, "rb").read().decode("utf-8", "replace")
    except OSError: return c
    for ln in raw.splitlines():
        ln = ln.lstrip("\ufeff")
        if "=" in ln and not ln.lstrip().startswith("#"):
            k, v = ln.split("=", 1); c[k.strip()] = v.strip()
    return c


def conf_set(want):
    """Sửa / thêm dòng KHOÁ=GIÁ_TRỊ trong cloudphone.conf, giữ nguyên mọi dòng khác (như `phonectl setconf`). Bản cũ → cloudphone.conf.bak."""
    data = open(CONF_F, "rb").read() if os.path.isfile(CONF_F) else b""
    bom = data[:3] == b"\xef\xbb\xbf"; raw = data[3 if bom else 0:].decode("utf-8", errors="replace")
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines, done = [], set()
    for l in raw.splitlines():
        k = l.split("=", 1)[0].strip()
        if "=" in l and not l.lstrip().startswith("#") and k in want:
            if k in done: continue
            l = f"{k}={want[k]}"; done.add(k)
        lines.append(l)
    lines += [f"{k}={v}" for k, v in want.items() if k not in done]
    out = (b"\xef\xbb\xbf" if bom else b"") + (nl.join(lines) + nl).encode("utf-8")
    if data:
        with open(CONF_F + ".bak", "wb") as f: f.write(data)
    with open(CONF_F + ".tmp", "wb") as f: f.write(out)
    os.replace(CONF_F + ".tmp", CONF_F)


def node_n(node_id):
    """Số của máy chủ trên VPS = phần số của NODE_ID (1–99). Không có / ngoài khoảng → None."""
    d = re.sub(r"\D", "", str(node_id or ""))
    try: n = int(d) if d else 0
    except ValueError: n = 0
    return n if 1 <= n <= 99 else None


# ------------------------------------------------------------------ web (bảng riêng cloud_relay — khoá máy chủ)
def sb(c, method, q, body=None, prefer=None):
    """Gọi bảng trên web bằng khoá máy chủ → (mã HTTP, dữ liệu). 0 = không nối được / chưa có khoá."""
    url, key = (c.get("SUPABASE_URL") or "").rstrip("/"), c.get("SUPABASE_SERVICE_KEY") or ""
    if not url or not key: return 0, None
    h = {"apikey": key, "Authorization": "Bearer " + key, "User-Agent": UA, "Content-Type": "application/json"}
    if prefer: h["Prefer"] = prefer
    try:
        req = urllib.request.Request(url + "/rest/v1/" + q, data=None if body is None else json.dumps(body).encode("utf-8"), headers=h, method=method)
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception:
        return 0, None


# ------------------------------------------------------------------ frpc.toml (đọc phần cần — Python cũ trên máy chủ không có tomllib)
def _tval(v):
    v = v.strip()
    if v[:1] == '"':
        m = re.match(r'"((?:[^"\\]|\\.)*)"', v)
        return re.sub(r"\\(.)", r"\1", m.group(1)) if m else v.strip('"')
    if v[:1] == "'":
        m = re.match(r"'([^']*)'", v)
        return m.group(1) if m else v.strip("'")
    v = v.split("#", 1)[0].strip()
    return int(v) if re.fullmatch(r"-?\d+", v) else v


def _int(x, d=None):
    try: return int(x)
    except (TypeError, ValueError): return d


def toml_read(text):
    """{"addr", "port", "token", "proxies": {tên: (cổng máy, cổng VPS)}, "extra": [dòng khác ở đầu file]}."""
    top, prox, extra, cur, sect = {}, [], [], None, ""
    for ln in (text or "").splitlines():
        s = ln.strip()
        if not s or s[0] == "#": continue
        if s[0] == "[":
            name = s.strip("[] \t").lower()
            if s.startswith("[["):
                cur = {} if name == "proxies" else None; sect = "[[" + name
                if cur is not None: prox.append(cur)
            else:
                cur = None; sect = name
            continue
        if "=" not in s: continue
        k, v = s.split("=", 1); k = k.strip()
        if sect.startswith("[["):
            if cur is not None: cur[k] = _tval(v)
            continue
        full = (sect + "." if sect else "") + k
        top[full] = _tval(v)
        if not sect and full.lower() not in TOP_OURS: extra.append(s)
    out = {"addr": str(top.get("serverAddr") or ""), "port": _int(top.get("serverPort"), 7000),
           "token": str(top.get("auth.token") or top.get("token") or ""), "proxies": {}, "extra": extra[:20]}
    for p in prox:
        if p.get("name") and str(p.get("type", "tcp")).lower() in ("tcp", "udp"):            # 06/12e: thêm đường n<N>-udp
            out["proxies"][str(p["name"])] = (_int(p.get("localPort")), _int(p.get("remotePort")))
    return out


def toml_make(row, n, lws, ltls, ludp=0, quic=False, server_addr=None):
    q = lambda s: '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'
    extra = [l for l in str(row.get("extra") or "").splitlines() if l.strip() and "=" in l and not l.strip().startswith(("[", "#"))
             and l.split("=", 1)[0].strip().lower() not in TOP_OURS][:20]
    srv_port = int(row["port"]) + 1 if quic else int(row["port"])
    tr_lines = ['transport.protocol = "quic"'] if quic else []
    addr = str(server_addr or row["addr"])
    return "\n".join(
        ["# CloudBlue · VPS trung chuyển nội địa — file do vnrelay.py TỰ GHI (đổi ở web admin; sửa tay sẽ bị ghi đè ở lượt sau).",
         "serverAddr = " + q(addr), "serverPort = %d" % srv_port] + tr_lines +
        ['auth.method = "token"', "auth.token = " + q(row["token"]), "loginFailExit = false",
         "log.to = " + q(FLOG.replace("\\", "/")), 'log.level = "info"', "log.maxDays = 3"] + extra +
        ["", "[[proxies]]", 'name = "n%d-ws"' % n, 'type = "tcp"', 'localIP = "127.0.0.1"', "localPort = %d" % lws,
         "remotePort = %d" % (int(row["ws_base"]) + n),
         "", "[[proxies]]", 'name = "n%d-tls"' % n, 'type = "tcp"', 'localIP = "127.0.0.1"', "localPort = %d" % ltls,
         "remotePort = %d" % (int(row["tls_base"]) + n), ""] +
        (["[[proxies]]", 'name = "n%d-udp"' % n, 'type = "udp"', 'localIP = "127.0.0.1"', "localPort = %d" % ludp,   # 06/12e: UDP/WebRTC qua VPS
          "remotePort = %d" % (int(row["tls_base"]) + n), ""] if ludp else []))


def turn_tls_probe(host, port=5349, timeout=1.5):
    """14/12a · #144: dò nhanh cổng TURNS TLS (mặc định 5349) trên VPS. Mở → số ms (float), đóng / lỗi → None."""
    host = str(host or "").strip()
    if not host: return None
    clk = getattr(time, "monotonic", time.time)
    t0 = clk()
    try:
        with socket.create_connection((host, int(port)), timeout=float(timeout)):
            return round(max(0.0, (clk() - t0) * 1000.0), 1)
    except OSError:
        return None


def udp_port(c):
    """06/12e: cổng UDP của cbrtc (giống bluestream: STREAM_RTC_PORT, mặc định = STREAM_PORT) — 0 = không mở đường UDP qua VPS
       (VPS_UDP=0 trong cloudphone.conf, hoặc máy chủ tắt đường UDP STREAM_RTC=0)."""
    off = lambda k, d="1": str(c.get(k, d)).strip().lower() in ("0", "off", "false", "no")
    if off("VPS_UDP") or off("STREAM_RTC"): return 0
    p = _int(c.get("STREAM_RTC_PORT")) or _int(c.get("STREAM_PORT"), 8189) or 8189
    return p if 1 <= p <= 65535 else 0


def toml_n(t):
    """Số N đang dùng trong frpc.toml cài tay (tên đường n<N>-ws / n<N>-tls). Không rõ → None."""
    ns = {int(m.group(1)) for m in (re.fullmatch(r"n(\d{1,2})-(?:ws|tls)", k) for k in ((t or {}).get("proxies") or {})) if m}
    return ns.pop() if len(ns) == 1 else None


# ------------------------------------------------------------------ frpc.exe + tác vụ Windows
def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""): h.update(blk)
    return h.hexdigest()


def frpc_ver():
    if not os.path.isfile(FRPC): return ""
    rc, out = run2([FRPC, "-v"], 20)
    m = re.search(r"\d+\.\d+\.\d+", out or "")
    return m.group(0) if (rc == 0 and m) else ""


def http_get(url, t=180, cap=80 << 20):
    """Tải 1 tệp: Python → curl.exe → PowerShell. None = không tải được."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=t) as r: data = r.read(cap + 1)
        if 0 < len(data) <= cap: return data
    except Exception: pass
    if not WIN: return None
    tmp = os.path.join(FRP_DIR, "tai.tmp")
    for cmd in (["curl.exe", "-sSL", "--max-time", str(t), "-A", UA, "-o", tmp, url],
                ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                 "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; $ProgressPreference = 'SilentlyContinue'; "
                 "Invoke-WebRequest -UseBasicParsing -TimeoutSec %d -UserAgent '%s' -Uri '%s' -OutFile '%s'" % (t, UA, psq(url), psq(tmp))]):
        try:
            os.makedirs(FRP_DIR, exist_ok=True)
            run2(cmd, t + 30)
            with open(tmp, "rb") as f: data = f.read()
            os.remove(tmp)
            if 0 < len(data) <= cap: return data
        except Exception: pass
    return None


def ensure_frpc(row):
    """(được?, lời). Có sẵn frpc.exe chạy được → giữ nguyên. Chưa có → tải ĐÚNG bản máy chủ mẫu đang chạy, đối chiếu SHA-256 rồi mới đặt vào."""
    if frpc_ver(): return True, ""
    ver = str(row.get("frp_ver") or "").strip(); sha = str(row.get("frp_sha") or "").strip().lower()
    if not re.fullmatch(r"\d{1,2}\.\d{1,3}\.\d{1,3}", ver): return False, "trên web chưa ghi bản frp (frp_ver) — chưa tải được frpc"
    data = http_get(FRP_URL.format(v=ver))
    if not data: return False, f"chưa tải được frp {ver} từ GitHub (mạng?) — lượt sau tự thử lại"
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        name = next(x for x in z.namelist() if x.replace("\\", "/").split("/")[-1].lower() == "frpc.exe")
        exe = z.read(name)
    except Exception:
        return False, f"tệp frp {ver} tải về bị hỏng — lượt sau tự thử lại"
    if re.fullmatch(r"[0-9a-f]{64}", sha):
        if hashlib.sha256(exe).hexdigest() != sha: return False, f"frpc {ver} tải về KHÁC bản máy chủ mẫu đang chạy (SHA-256 lệch) — KHÔNG cài"
    else:
        sums = (http_get(FRP_SUMS.format(v=ver), 60, 1 << 20) or b"").decode("utf-8", "replace").lower()
        if not re.search(r"(?m)^%s\s+\*?frp_%s_windows_amd64\.zip\s*$" % (hashlib.sha256(data).hexdigest(), re.escape(ver)), sums):
            return False, f"không đối chiếu được mã kiểm của frp {ver} — KHÔNG cài"
    os.makedirs(FRP_DIR, exist_ok=True)
    with open(FRPC + ".new", "wb") as f: f.write(exe)
    os.replace(FRPC + ".new", FRPC)
    time.sleep(2)                                                  # Windows Defender có thể gỡ ngay sau khi ghi
    if not frpc_ver(): return False, "frpc.exe vừa đặt vào đã bị gỡ / không chạy được (Windows Defender?) — lượt sau tự thử lại"
    return True, f"đã tải frpc {ver}"


def task_exists(): return run2(["schtasks", "/Query", "/TN", TASK], 30)[0] == 0


def task_create():
    scr = ("$a = New-ScheduledTaskAction -Execute '%s' -Argument '-c \"%s\"' -WorkingDirectory '%s'; "
           "$t = New-ScheduledTaskTrigger -AtStartup; "
           "$p = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest; "
           "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RestartCount 999 "
           "-RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero); "
           "Register-ScheduledTask -TaskName '%s' -Action $a -Trigger $t -Principal $p -Settings $s -Force | Out-Null"
           % (psq(FRPC), psq(TOML), psq(FRP_DIR), TASK))
    ps(scr, 90)
    if task_exists(): return True
    run2(["schtasks", "/Create", "/TN", TASK, "/SC", "ONSTART", "/RU", "SYSTEM", "/RL", "HIGHEST", "/TR", '"%s" -c "%s"' % (FRPC, TOML), "/F"], 60)
    return task_exists()


def frpc_running():
    return "frpc.exe" in (run2(["tasklist", "/FI", "IMAGENAME eq frpc.exe", "/NH"], 30)[1] or "").lower()


def frpc_stop():
    run2(["schtasks", "/End", "/TN", TASK], 30)
    ps("Get-CimInstance Win32_Process -Filter \"Name='frpc.exe'\" | Where-Object { $_.ExecutablePath -eq '%s' } | "
       "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" % psq(FRPC), 60)


def frpc_start():
    run2(["schtasks", "/Change", "/TN", TASK, "/ENABLE"], 30)
    run2(["schtasks", "/Run", "/TN", TASK], 30)


def log_hint():
    """Đoán lý do từ nhật ký frpc (chỉ nói LOẠI lỗi — không chép dòng nhật ký vì có địa chỉ VPS)."""
    try:
        with open(FLOG, "rb") as f:
            f.seek(max(0, os.path.getsize(FLOG) - 6000)); s = f.read().decode("utf-8", "replace").lower()
    except OSError: return ""
    bad = (("mã FRP không khớp với VPS (VPS vừa đổi mã? → đổi lại trên web admin)", ("authorization failed", "doesn't match token", "authentication")),
           ("cổng trên VPS đã có máy khác dùng / không được phép", ("port already used", "already exists", "port not allowed", "port unavailable")),
           ("không nối được tới VPS (VPS tắt / chặn cổng?)", ("i/o timeout", "connection refused", "actively refused", "connect to server error", "no route")))
    p_ok = s.rfind("start proxy success")
    p_bad, why = max((max(s.rfind(k) for k in keys), msg) for msg, keys in bad)
    if p_bad > p_ok: return why                                    # việc xảy ra SAU CÙNG quyết định
    return "ok" if p_ok >= 0 else ""


def bw_get(url, t=8, cap=4096):
    """11/12h: đọc bộ đếm băng thông công khai trên VPS qua urllib. Quá cap hoặc lỗi → None."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=t) as r:
            data = r.read(cap + 1)
        return data if len(data) <= cap else None
    except Exception:
        return None


def bw_read(c, row, now=None):
    """11/12h: đọc băng thông tháng của VPS (cb-bw.json) + hạn mức/ngưỡng ghi đè trên web (settings.data.relay_vps). Không biết → None."""
    try:
        if str(c.get("RELAY_BW_GUARD", "1")).strip() == "0": return None
        if now is None: now = time.time()
        code, rows = sb(c, "GET", "settings?id=eq.1&select=rv:data->relay_vps")
        rv = rows[0].get("rv") if (code == 200 and isinstance(rows, list) and rows and isinstance(rows[0], dict) and isinstance(rows[0].get("rv"), dict)) else {}
        if rv.get("bw_guard") is False: return None
        x = rv.get("bw_pct")
        park_pct = float(x) if (isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and 50 <= x <= 100) else BW_PARK_PCT
        q = rv.get("quota_gb")
        q_over = float(q) if (isinstance(q, (int, float)) and not isinstance(q, bool) and math.isfinite(q) and 0 < q <= 1_000_000) else 0.0
        url = "https://%s/cb-bw.json" % row["host"]
        data = bw_get(url)
        if data is None: return None
        j = json.loads(data.decode("utf-8", "replace"))
        if not isinstance(j, dict): return None
        used = j.get("used_gb")
        if isinstance(used, bool) or not isinstance(used, (int, float)) or not math.isfinite(used) or used < 0: return None
        ts = j.get("t")
        if isinstance(ts, bool) or not isinstance(ts, (int, float)) or not math.isfinite(ts) or ts <= 0 or abs(now - ts) > BW_MAX_AGE: return None
        mo = j.get("month")
        if mo and isinstance(mo, str) and mo != time.strftime("%Y-%m", time.gmtime(now + 7 * 3600)): return None
        if q_over > 0:
            quota = q_over
        else:
            jq = j.get("quota_gb")
            if isinstance(jq, bool) or not isinstance(jq, (int, float)) or not math.isfinite(jq) or jq <= 0: return None
            quota = float(jq)
        return {"pct": round(used / quota * 100, 1), "used": round(float(used), 1), "quota": round(quota, 1), "park_pct": park_pct}
    except Exception:
        return None


class _LanHTTPSConnection(http.client.HTTPSConnection):
    """21/12r7: nối TCP tới IP LAN nhưng SNI + Host + kiểm chứng chỉ vẫn theo tên miền công khai."""
    def __init__(self, host, port=None, connect_ip="", timeout=socket._GLOBAL_DEFAULT_TIMEOUT, context=None, conn_fn=None):
        super().__init__(host, port=port, timeout=timeout, context=context)
        self._connect_ip = str(connect_ip)
        self._conn_fn = conn_fn

    def connect(self):
        if self._conn_fn is not None:
            raw = self._conn_fn((self._connect_ip, self.port), timeout=self.timeout)
        else:
            raw = socket.create_connection((self._connect_ip, self.port), self.timeout, self.source_address)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            try: raw.close()
            except OSError: pass
            raise


def probe(host, n, path="/v2/stream", t=8, via_addr=None, conn=None, ctx=None):
    """Thử CẢ đường: VPS (Caddy) → frps → frpc máy này → cổng WebSocket của phát hình. True thông · False không · None không thử được."""
    if via_addr:
        hc = None
        try:
            hc = _LanHTTPSConnection(str(host), connect_ip=via_addr, timeout=t, context=ctx or _ctx(), conn_fn=conn)
            hc.request("GET", "/n%d%s" % (n, path), headers={"User-Agent": UA, "Connection": "close"})
            r = hc.getresponse()
            if r.status != 200: return False
            body = r.read(200)
            return b"BlueRoblox stream" in body
        except Exception:
            return False
        finally:
            if hc is not None:
                try: hc.close()
                except Exception: pass
    try:
        req = urllib.request.Request("https://%s/n%d%s" % (host, n, path), headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=t) as r: body = r.read(200)
        return b"BlueRoblox stream" in body
    except urllib.error.HTTPError:
        return False
    except urllib.error.URLError as e:
        return None if "CERTIFICATE" in str(getattr(e, "reason", "")).upper() else False
    except Exception:
        return False


# ------------------------------------------------------------------ 03/12m · ĐO đường máy chủ ↔ VPS (mỗi lượt, 30 phút / lần)
# Thẻ máy chủ trên web admin hiện: độ trễ tới VPS + tốc độ CẢ VÒNG máy chủ → VPS → máy chủ, và mức TỆ NHẤT trong 24 giờ — để biết VPS / đường lên
# có nghẽn không trước khi tính thêm VPS thứ hai. Chỉ ĐO — không đổi cấu hình. Không in mã đo, không in địa chỉ.
NET_KEEP_S = 86400
NET_KB = 2048


def tcp_rtt(addr, port, tries=3, t=4, conn=None):
    """Độ trễ tới VPS (ms) = thời gian bắt tay TCP tới cổng frps, lấy lần nhanh nhất. Không nối được → None."""
    best = None
    for _ in range(tries):
        t0 = time.perf_counter()
        try:
            sk = (conn or socket.create_connection)((str(addr), int(port)), timeout=t); sk.close()
        except (OSError, ValueError, TypeError): continue
        ms = (time.perf_counter() - t0) * 1000
        best = ms if best is None else min(best, ms)
    return None if best is None else round(best, 1)


def speed_token(c):
    """Mã đo tốc độ — GIỐNG SPEED_TOKEN trong bluestream.py (băm từ khoá máy chủ; không in ra)."""
    node = (c.get("NODE_ID") or "").strip() or socket.gethostname()
    return hashlib.sha256(((c.get("SUPABASE_SERVICE_KEY") or "") + "|" + node + "|cb-speed").encode()).hexdigest()[:24]


def loop_speed(host, n, tok, kb=NET_KB, t=20, opener=None, via_addr=None, conn=None, ctx=None):
    """Tốc độ CẢ VÒNG máy chủ → VPS → máy chủ (Mbps): tải kb KB từ chính phát hình của máy này qua VPS (/nN/v2/speed).
       ≈ phần băng thông VPS + đường lên của máy chủ còn trống cho khách. Bản phát hình cũ / đang có người đo / lỗi → None."""
    if via_addr and opener is None:
        hc = None
        try:
            hc = _LanHTTPSConnection(str(host), connect_ip=via_addr, timeout=t, context=ctx or _ctx(), conn_fn=conn)
            hc.request("GET", "/n%d/v2/speed?kb=%d&t=%s" % (n, kb, tok), headers={"User-Agent": UA, "Connection": "close"})
            t0 = time.perf_counter(); got = first = 0; t1 = None
            r = hc.getresponse()
            if r.status != 200: return None
            while True:
                b = r.read(65536)
                if not b: break
                got += len(b)
                if t1 is None: t1 = time.perf_counter(); first = len(b)
                if time.perf_counter() - t0 > t: break
            dt = time.perf_counter() - (t1 or t0)
            if got < kb * 1024 * 0.5 or got - first <= 0 or dt <= 0: return None
            return round((got - first) * 8 / dt / 1e6, 1)
        except Exception:
            return None
        finally:
            if hc is not None:
                try: hc.close()
                except Exception: pass
    try:
        req = urllib.request.Request("https://%s/n%d/v2/speed?kb=%d&t=%s" % (host, n, kb, tok), headers={"User-Agent": UA})
        t0 = time.perf_counter(); got = first = 0; t1 = None
        with (opener or urllib.request.urlopen)(req, timeout=t) as r:
            if getattr(r, "status", 200) != 200: return None
            while True:
                b = r.read(65536)
                if not b: break
                got += len(b)
                if t1 is None: t1 = time.perf_counter(); first = len(b)
                if time.perf_counter() - t0 > t: break
        dt = time.perf_counter() - (t1 or t0)
        if got < kb * 1024 * 0.5 or got - first <= 0 or dt <= 0: return None
        return round((got - first) * 8 / dt / 1e6, 1)
    except Exception:
        return None


def net_measure(row, host, n, c, prev, now=None, rtt_fn=None, speed_fn=None, via_addr=None):
    """→ {rtt, mbps, rtt_max, mbps_min, nh} (thiếu số nào bỏ số đó). nh = các lần đo 24 giờ gần nhất [[lúc, ms, Mbps]…] (giữ trong sổ, không gửi web)."""
    out = {}
    try:
        now = int(now or time.time())
        rtt = (rtt_fn or tcp_rtt)(via_addr or row.get("addr"), row.get("port"))
        mb = speed_fn(host, n, speed_token(c)) if speed_fn is not None else loop_speed(host, n, speed_token(c), via_addr=via_addr)
        hist = [h for h in (prev.get("nh") or []) if isinstance(h, list) and len(h) == 3 and isinstance(h[0], (int, float)) and 0 <= now - h[0] <= NET_KEEP_S][-59:]
        if rtt is not None or mb is not None: hist.append([now, rtt, mb])
        if rtt is not None: out["rtt"] = rtt
        if mb is not None: out["mbps"] = mb
        rs = [h[1] for h in hist if isinstance(h[1], (int, float))]; ms = [h[2] for h in hist if isinstance(h[2], (int, float))]
        if rs: out["rtt_max"] = max(rs)
        if ms: out["mbps_min"] = min(ms)
        if hist: out["nh"] = hist
    except Exception:
        pass
    return out


# ------------------------------------------------------------------ trạng thái + khoá 1 lượt
def state_read():
    try:
        with open(STATE_F, encoding="utf-8") as f: d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception: return {}


def state_write(d):
    try:
        os.makedirs(LOGS, exist_ok=True)
        with open(STATE_F + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
        os.replace(STATE_F + ".tmp", STATE_F)
    except OSError: pass


def lock():
    try:
        if os.path.isfile(LOCK_F) and time.time() - os.path.getmtime(LOCK_F) < 900: return False
        os.makedirs(LOGS, exist_ok=True)
        with open(LOCK_F, "w") as f: f.write(str(os.getpid()))
    except OSError: pass
    return True


def unlock():
    try: os.remove(LOCK_F)
    except OSError: pass


# ------------------------------------------------------------------ TURN (10/12aa)
def turn_key(token):
    """10/12aa: khoá bí mật TURN dẫn xuất từ mã FRP (giống hệt vpsrelay.py) — không lưu thêm cột trên web."""
    return hashlib.sha256(("cb-turn|" + str(token)).encode()).hexdigest()[:40]


def stun_probe(host, port=3478, timeout=1.5, tries=2):
    """10/12aa: gửi STUN Binding Request (RFC 5389) qua UDP tới host:port. Nhận 0x0101 cùng txid → số ms (float), DNS lỗi / hết giờ / sai → None."""
    host = str(host or "").strip()
    if not host: return None
    try: ip = socket.getaddrinfo(host, int(port), socket.AF_INET, socket.SOCK_DGRAM)[0][4][0]
    except (OSError, IndexError, ValueError): return None
    clk = getattr(time, "monotonic", time.time)
    for _ in range(max(1, int(tries))):
        txid = os.urandom(12)
        pkt = struct.pack(">HHI", 0x0001, 0, 0x2112A442) + txid
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.settimeout(float(timeout))
            t0 = clk()
            s.sendto(pkt, (ip, int(port)))
            data, _ = s.recvfrom(2048)
            if len(data) >= 20:
                mt, _, ck = struct.unpack(">HHI", data[:8])
                if mt == 0x0101 and ck == 0x2112A442 and data[8:20] == txid:
                    return round(max(0.0, (clk() - t0) * 1000.0), 1)
        except OSError:
            pass
        finally:
            try: s.close()
            except OSError: pass
    return None


# ------------------------------------------------------------------ 11/12i · NHIỀU trung chuyển (VPS r1 + trung chuyển NHÀ h1…) — máy chủ tự chọn
# Bảng cloud_relay (SQL v96) có thêm prio (số nhỏ đi trước, mặc định 100) · nodes ('23,54' = chỉ các máy chủ đó, trống = mọi máy chủ) · kind ('vps' |
# 'home') · https_port (trống = 443). Web chưa chạy SQL v96 → các cột này không có → dùng giá trị mặc định (y hệt trước).
HOME_FRPS = os.path.join(B, "homerelay", "frps.toml")   # 11/12i: máy trung chuyển nhà (homerelay.py setup) có file này


def self_home(c):
    """11/12i: vnrelay đang chạy trên CHÍNH máy trung chuyển nhà (có homerelay\\frps.toml hoặc MAY_CHINH=1)? → bỏ qua mọi dòng kind 'home'
       (không tự đi qua chính mình / không dò chính mình qua IP công khai)."""
    return os.path.isfile(HOME_FRPS) or str(c.get("MAY_CHINH", "")).strip().lower() in ("1", "true", "yes", "on")


def rid(r):
    return _int((r or {}).get("id"), 0) or 0


def rprio(r):
    p = _int(r.get("prio"))
    return p if isinstance(p, int) else 100


def rkind(r):
    return "home" if str(r.get("kind") or "").strip().lower() == "home" else "vps"


REV_KEYS = ("id", "kind", "host", "wss_path", "addr", "port", "direct_host", "token", "ws_base", "tls_base", "https_port", "frp_ver", "extra")


def rrev(r):
    """11/12i · mốc "cấu hình đường đổi" của 1 dòng (relay.json rev — đổi thì bộ đếm lượt hỏng fails tính lại) = băm các trường ảnh hưởng frpc.toml /
       RELAY_* (địa chỉ, mã, cổng, tên miền, bản frp…). KHÔNG dùng updated_at: trung chuyển nhà ghi stat 5 phút / lần, admin sửa ưu tiên / máy chủ
       áp dụng / tên / bật-tắt → updated_at đổi mà đường không đổi → fails không bao giờ tới 2 → không bao giờ tạm về đường cũ. vpsrelay đổi VPS
       (addr / host đổi) → rev vẫn đổi. Chỉ là mã băm (không chứa mã FRP / địa chỉ trần), chỉ nằm trong relay.json trên máy (không gửi web)."""
    if not r: return ""
    return hashlib.sha256("\x1f".join("" if r.get(k) is None else str(r.get(k)) for k in REV_KEYS).encode("utf-8")).hexdigest()[:16]


SEEN_X = ("u", "same")                               # 11/12j: u = STUN 3478 của trạm nhà trả lời · same = máy chủ cùng IP công khai với trạm (cùng mạng)


def _isint(v): return isinstance(v, int) and not isinstance(v, bool)


def seen_merge(old, ids, fresh, now, extra=None):
    """11/12i·d · relay.json "seen" = {"<rid>": {"ok": bool, "t": unix, "u"?: bool, "same"?: bool}}: lần dò gần nhất của máy chủ này tới từng
       trung chuyển (cloudphoned gửi web → admin thấy "h1 nối được từ N/M máy chủ" TRƯỚC khi bật cho tất cả). old = seen lượt trước · ids = các rid
       còn trên web (None = lượt này chưa đọc được bảng → giữ nguyên) · fresh = {rid: ok} vừa dò trong lượt · extra (11/12j) = {rid: {u, same, ut}}
       vừa dò STUN (ut = lúc dò — chỉ nằm trong relay.json, không gửi web). Không chứa địa chỉ / mã. Giữ tối đa SEEN_MAX dòng mới nhất."""
    out = {}
    for k, v in (old.items() if isinstance(old, dict) else ()):
        t = v.get("t") if isinstance(v, dict) else None
        if (isinstance(k, str) and isinstance(v, dict) and isinstance(v.get("ok"), bool) and _isint(t) and (ids is None or k in ids)):
            out[k] = {"ok": v["ok"], "t": t}
            out[k].update({x: v[x] for x in SEEN_X if isinstance(v.get(x), bool)})
            if _isint(v.get("ut")): out[k]["ut"] = v["ut"]
    for k, ok in (fresh or {}).items():
        e = out.get(str(k)) or {}
        out[str(k)] = dict({x: e[x] for x in SEEN_X + ("ut",) if x in e}, ok=bool(ok), t=int(now))
    for k, ex in (extra or {}).items():
        if str(k) in out and isinstance(ex, dict):
            out[str(k)].update({x: ex[x] for x in SEEN_X if isinstance(ex.get(x), bool)})
            if _isint(ex.get("ut")): out[str(k)]["ut"] = ex["ut"]
    if len(out) > SEEN_MAX: out = dict(sorted(out.items(), key=lambda kv: -kv[1]["t"])[:SEEN_MAX])
    return out


PIP_KEEP_S = 3600                                    # 11/12j: nhớ IP ra Internet của máy chủ 1 giờ (chỉ lưu mã băm trong relay.json)
TRACE_URLS = ("https://1.1.1.1/cdn-cgi/trace", "https://1.0.0.1/cdn-cgi/trace")


def _ctx():
    import ssl
    ctx = ssl.create_default_context()
    for x in (getattr(ssl, "_cb_extra", None) or ()):
        try: ctx.load_verify_locations(cafile=x)
        except Exception: pass
    return ctx


def my_pub_ip(t=6, urls=TRACE_URLS):
    """IP ra Internet của máy chủ này = dòng ip= của https://1.1.1.1/cdn-cgi/trace (kiểm chứng chỉ) → chuỗi; hỏng / IP nội bộ → None."""
    ctx = _ctx()
    for url in urls:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=t, context=ctx) as r:
                txt = r.read(8192).decode("utf-8", "replace")
        except Exception: continue
        for ln in txt.splitlines():
            if ln.startswith("ip="):
                ip = ln.split("=", 1)[1].strip()
                return ip if pub_ipv4(ip) else None
    return None


def ip_h(ip): return hashlib.sha256(("cb-ip|" + str(ip or "").strip()).encode("utf-8")).hexdigest()[:16]


def same_net(addr, prev, keep, now=None):
    """Máy chủ này ra Internet bằng CHÍNH IP của trạm (cùng mạng nhà — modem không cho đi vòng ra IP công khai rồi vào lại) → True / False;
       chưa biết IP của mình → None. keep = dict ghi pip_h / pip_t (relay.json) để 1 giờ mới hỏi lại 1 lần."""
    now = int(time.time() if now is None else now)
    ph, pt = prev.get("pip_h"), prev.get("pip_t")
    if not (isinstance(ph, str) and _isint(pt) and 0 <= now - pt < PIP_KEEP_S):
        ip = my_pub_ip()
        if not ip: return None
        ph, pt = ip_h(ip), now
    keep["pip_h"], keep["pip_t"] = ph, pt
    return ph == ip_h(addr)


def udp_fwd(host, port, t=2.0):
    """Gửi 1 gói UDP rác tới host:port (cổng UDP direct của chính máy chủ này trên trạm) → "closed" = modem trả ICMP không có cổng (chưa mở UDP /
       UPnP) · "open" = gói đi vào trong (hết giờ, không ai trả lời — đúng) · "unknown" = lỗi khác (DNS…)."""
    s = None
    try:
        ip = socket.getaddrinfo(str(host), int(port), socket.AF_INET, socket.SOCK_DGRAM)[0][4][0]
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(float(t))
        s.connect((ip, int(port)))
        s.send(b"cb-probe")
        s.recv(512)
        return "open"
    except (ConnectionResetError, ConnectionRefusedError):
        return "closed"
    except socket.timeout:
        return "open"
    except Exception:
        return "unknown"
    finally:
        try:
            if s: s.close()
        except OSError: pass


def https_port(r):
    p = _int(r.get("https_port"))
    return p if isinstance(p, int) and 1 <= p <= 65535 else 443


def hostp(r):
    """Tên miền dùng trong URL: tên trần khi cổng HTTPS là 443, ngược lại tên:cổng (urllib tự tách cổng; SNI vẫn là tên trần)."""
    p = https_port(r)
    return str(r["host"]) if p == 443 else "%s:%d" % (r["host"], p)


def allowed(r, n):
    """Dòng này áp dụng cho máy chủ số n? nodes trống / null → mọi máy chủ; '23,54' → chỉ n23 và n54."""
    s = str(r.get("nodes") or "").strip()
    return not s or n in {int(x) for x in re.findall(r"\d{1,4}", s)}


def host_ok(h):
    h = str(h or "")
    return "." in h and bool(re.fullmatch(r"[a-z0-9]([a-z0-9.-]{0,250}[a-z0-9])?", h))


def pub_ipv4(s):
    """IPv4 dùng được trên Internet (không phải mạng nội bộ / CGNAT / loopback / multicast)."""
    try:
        import ipaddress
        ip = ipaddress.IPv4Address(str(s or "").strip())
        return not any(ip in ipaddress.ip_network(x) for x in NOT_PUB4)
    except ValueError:
        return False


def lan_ipv4(s):
    """21/12r7: IPv4 mạng LAN nội bộ hợp lệ (RFC 1918: 10/8, 172.16/12, 192.168/16)."""
    try:
        import ipaddress
        raw = str(s or "").strip()
        if not raw or any(ch.isspace() for ch in raw): return False
        ip = ipaddress.IPv4Address(raw)
        return any(ip in ipaddress.ip_network(x) for x in LAN_NETS)
    except ValueError:
        return False


def home_lan_ip(r, now=None):
    """21/12r7: lấy IP LAN nội bộ của trạm nhà từ stat.lan khi kind='home', stat.lan là IPv4 nội bộ hợp lệ và stat.t mới < 900 giây."""
    if not isinstance(r, dict) or rkind(r) != "home": return ""
    st = r.get("stat")
    if not isinstance(st, dict): return ""
    lan = str(st.get("lan") or "").strip()
    if not lan_ipv4(lan): return ""
    ts = st.get("t")
    if isinstance(ts, bool) or not isinstance(ts, (int, float)) or not math.isfinite(ts) or ts <= 0: return ""
    now_t = time.time() if now is None else float(now)
    if abs(now_t - float(ts)) >= LAN_STAT_MAX_AGE: return ""
    return lan


def wss_host(u):
    try: return (urllib.parse.urlparse(str(u or "").strip()).hostname or "").lower()
    except ValueError: return ""


def https_ok(addr, host, port=443, t=6, conn=None, ctx=None):
    """GET https://<host>[:cổng]/cb-ok nối THẲNG tới addr (không hỏi DNS — IP nhà vừa đổi mà DNS chưa kịp theo cũng không đánh giá sai), kiểm chứng
       chỉ theo tên miền (SNI = tên trần, không kèm cổng). Trả 200 + thân bắt đầu bằng "ok" → True; lỗi gì cũng → False."""
    try:
        if ctx is None:
            import ssl
            ctx = ssl.create_default_context()
            for x in (getattr(ssl, "_cb_extra", None) or ()):      # Windows cũ thiếu chứng chỉ gốc → bộ Mozilla có sẵn trên máy (_ssl_ca_extra)
                try: ctx.load_verify_locations(cafile=x)
                except Exception: pass
        host, port = str(host), int(port)
        clk = getattr(time, "monotonic", time.time)
        raw = (conn or socket.create_connection)((str(addr), port), timeout=t)
        try:
            s = ctx.wrap_socket(raw, server_hostname=host)
            try:
                s.settimeout(t)
                s.sendall(("GET /cb-ok HTTP/1.1\r\nHost: %s\r\nUser-Agent: %s\r\nConnection: close\r\n\r\n"
                           % (host if port == 443 else "%s:%d" % (host, port), UA)).encode("ascii"))
                buf, end = b"", clk() + t                          # đọc trả lời tối đa t giây TỔNG (trung chuyển trả nhỏ giọt không giữ vnrelay mãi)
                while len(buf) < 8192:
                    left = end - clk()
                    if left <= 0: break
                    s.settimeout(min(t, left))
                    ch = s.recv(4096)
                    if not ch: break
                    buf += ch
            finally:
                s.close()
        finally:
            raw.close()
        head, _, body = buf.partition(b"\r\n\r\n")
        st = head.split(b"\r\n", 1)[0].split()
        if len(st) < 2 or not st[0].startswith(b"HTTP/") or st[1] != b"200": return False
        if b"chunked" in head.lower():
            m = re.match(rb"\s*([0-9a-fA-F]{1,6})[^\r\n]*\r\n", body)
            body = body[m.end():m.end() + int(m.group(1), 16)] if m else b""
        if body.lstrip().startswith(b"ok"):
            return True
        # 12/12b: VPS r1 (dựng tay 29/11, trước khi có quy ước "ok") trả /cb-ok = 200 + "Content-Length: 0" → vẫn là Caddy của mình
        # (nối THẲNG IP trong bảng + chứng chỉ đúng tên miền) → sống. Thiếu dòng Content-Length: 0 (thân chưa về kịp / trang lạ) → vẫn False.
        return not body.strip() and re.search(rb"(?im)^content-length:[ \t]*0[ \t]*\r?$", head) is not None
    except Exception:
        return False


def alive_at(addr, r):
    """21/12r7: thử TCP frps (2 lần, 4 giây) VÀ HTTPS /cb-ok tới `addr` nhưng SNI/Host/chứng chỉ theo `r['host']`."""
    try:
        if not addr: return False
        return tcp_rtt(addr, r.get("port"), tries=2, t=4) is not None and https_ok(addr, r.get("host"), https_port(r))
    except Exception:
        return False


def connect_addr(r, same=None, now=None, cur_addr=""):
    """21/12r7: chọn địa chỉ kết nối tới trung chuyển → (ok, eff_addr, via_lan, lan_tried).
       Chỉ dùng IP LAN khi: kind='home' · same is True · stat.lan nội bộ hợp lệ · stat.t < 900s · TCP frps + HTTPS /cb-ok (đúng chứng chỉ tên miền) qua LAN đạt.
       Đang đi LAN (cur_addr là IP LAN) mà LAN còn sống → giữ LAN (không đảo qua lại mỗi lượt)."""
    pub = str((r or {}).get("addr") or "").strip()
    if rkind(r or {}) != "home":
        return alive_at(pub, r), pub, False, False
    lan = home_lan_ip(r, now) if same is True else ""
    if lan and lan_ipv4(cur_addr):
        if alive_at(lan, r): return True, lan, True, True
        if alive_at(pub, r): return True, pub, False, True
        return False, pub, False, True
    if alive_at(pub, r): return True, pub, False, False
    if lan:
        if alive_at(lan, r): return True, lan, True, True
        return False, pub, False, True
    return False, pub, False, False


def alive(r, same=None, now=None, cur_addr=""):
    """Trung chuyển còn sống? = nối TCP được cổng frps (2 lần, 4 giây) VÀ Caddy trả /cb-ok qua HTTPS đúng chứng chỉ của tên miền (hỗ trợ LAN khi cùng mạng với trạm nhà)."""
    ok, _, _, _ = connect_addr(r, same=same, now=now, cur_addr=cur_addr)
    return ok


def quiet(now=None, path=None):
    """Máy chủ đang vắng khách đi trung chuyển? (sổ đường nối logs/routes.json mới ≤ 180 giây: không ai xem qua trung chuyển v.vps + pc.vps = 0,
       không phiên UDP nào đi TURN / frp vt.turn + vt.frp = 0). Không đọc được / sổ cũ → False (coi như còn khách)."""
    try:
        with open(path or ROUTES_F, encoding="utf-8") as f: d = json.load(f)
        if not isinstance(d, dict): return False
        now = time.time() if now is None else now
        ts = d.get("t")
        if isinstance(ts, bool) or not isinstance(ts, (int, float)) or not abs(now - ts) <= QUIET_AGE: return False

        def num(sec, k):
            v = (d.get(sec) or {}).get(k, 0)
            if isinstance(v, bool) or not isinstance(v, (int, float)): raise ValueError(sec)
            return v
        return num("v", "vps") + num("pc", "vps") == 0 and num("vt", "turn") + num("vt", "frp") == 0
    except Exception:
        return False


def night_vn(now):
    return NIGHT_VN[0] <= time.gmtime(now + 7 * 3600).tm_hour < NIGHT_VN[1]


def cf_api(c, method, path, body=None):
    """Gọi API Cloudflare bằng CF_DNS_TOKEN của máy chủ (như vpsrelay.cf) → dict / None. KHÔNG in mã."""
    tok = (c.get("CF_DNS_TOKEN") or "").strip()
    if not tok: return None
    api = (c.get("CF_API") or CF_API).rstrip("/")
    try:
        req = urllib.request.Request(api + path, data=None if body is None else json.dumps(body).encode("utf-8"), method=method,
                                     headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json", "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r: j = json.loads(r.read(1 << 20).decode("utf-8", "replace"))
        return j if isinstance(j, dict) else None
    except urllib.error.HTTPError as e:
        try:
            j = json.loads(e.read(1 << 16).decode("utf-8", "replace"))
            return j if isinstance(j, dict) else {"success": False}
        except Exception:
            return {"success": False}
    except Exception:
        return None


def ddns_home(c, rows, prev, now=None):
    """IP nhà đổi → homerelay ghi addr mới lên web → máy chủ có CF_DNS_TOKEN sửa bản ghi A (mây xám, TTL 60) của tên miền trung chuyển nhà cho khớp.
       Mọi dòng kind 'home' (kể cả đang tắt) có addr là IPv4 công khai + tên miền hợp lệ. Tối đa 1 lần / 600 giây / máy chủ.
       → mốc vừa làm (ghi relay.json ddns_t) · None = chưa tới lượt / không có gì để làm. Lỗi chỉ báo 1 dòng — không in mã, không in IP."""
    now = time.time() if now is None else now
    if not (c.get("CF_DNS_TOKEN") or "").strip(): return None
    homes = [r for r in rows if rkind(r) == "home" and pub_ipv4(r.get("addr")) and host_ok(r.get("host"))]
    if not homes: return None
    last = prev.get("ddns_t")
    if isinstance(last, (int, float)) and not isinstance(last, bool) and 0 <= now - last < DDNS_GAP: return None
    z = cf_api(c, "GET", "/zones?per_page=50")
    zones = sorted((x for x in ((z or {}).get("result") or []) if isinstance(x, dict) and x.get("name") and x.get("id")), key=lambda x: -len(str(x["name"])))
    if not zones:
        say("   · DDNS trung chuyển nhà: mã Cloudflare DNS của máy chủ này không đọc được vùng tên miền nào (thiếu quyền / mạng?)")
        return now
    for r in homes:
        h, ip = str(r["host"]), str(r["addr"]).strip()
        zone = next((x for x in zones if h == str(x["name"]).lower() or h.endswith("." + str(x["name"]).lower())), None)
        if not zone:
            say(f"   · DDNS {h}: mã Cloudflare của máy chủ này không quản tên miền này — bỏ qua"); continue
        q = cf_api(c, "GET", "/zones/%s/dns_records?type=A&name=%s" % (zone["id"], urllib.parse.quote(h)))
        if not q or not q.get("success"):
            say(f"   · DDNS {h}: không đọc được bản ghi trên Cloudflare (mã thiếu quyền / mạng?)"); continue
        recs = [x for x in (q.get("result") or []) if isinstance(x, dict) and str(x.get("name") or "").lower() == h]
        if any(str(x.get("content") or "").strip() == ip for x in recs): continue          # khớp IP nhà rồi
        if recs:
            what, res = "sửa", cf_api(c, "PATCH", "/zones/%s/dns_records/%s" % (zone["id"], recs[0].get("id")), {"content": ip, "ttl": 60, "proxied": False})
        else:
            what, res = "tạo", cf_api(c, "POST", "/zones/%s/dns_records" % zone["id"],
                                      {"type": "A", "name": h, "content": ip, "ttl": 60, "proxied": False, "comment": "CloudBlue trung chuyen nha"})
        say(f"   ✓ DDNS {h}: đã {what} bản ghi A theo IP nhà mới (mây xám, TTL 60)" if (res or {}).get("success")
            else f"   · DDNS {h}: Cloudflare không cho {what} bản ghi A (mã thiếu quyền Sửa DNS?) — lượt sau thử lại")
    return now


# ------------------------------------------------------------------ việc chính
def seed_row(c, t, node):
    """Máy chủ này đã cài tay ĐỦ (frpc.toml có địa chỉ + mã + 2 đường n<N>-ws / n<N>-tls, cloudphone.conf có RELAY_WSS) → dòng chép lên web."""
    if not t or not t.get("addr") or not t.get("token"): return None
    n = toml_n(t)
    if n is None: return None
    ws = (t["proxies"].get("n%d-ws" % n) or (None, None))[1]; tls = (t["proxies"].get("n%d-tls" % n) or (None, None))[1]
    if not isinstance(ws, int) or not isinstance(tls, int): return None
    ws -= n; tls -= n
    wss = (c.get("RELAY_WSS") or "").strip()
    try: u = urllib.parse.urlparse(wss) if wss else None
    except ValueError: u = None
    pfx = "/n%d" % n
    if not u or u.scheme != "wss" or not u.hostname or not u.path.startswith(pfx + "/"): return None
    if not (1024 <= ws <= 64000 and 1024 <= tls <= 64000): return None
    rd = (c.get("RELAY_DIRECT") or "").strip()
    row = {"id": 1, "enabled": True, "host": u.hostname.lower(), "wss_path": u.path[len(pfx):], "addr": t["addr"], "port": int(t["port"] or 7000),
           "direct_host": (rd.rsplit(":", 1)[0].strip() if ":" in rd else "") or t["addr"], "token": t["token"], "ws_base": ws, "tls_base": tls,
           "extra": "\n".join(t.get("extra") or [])[:2000] or None, "seeded_by": str(node)[:60]}
    v = frpc_ver()
    if v:
        row["frp_ver"] = v; row["frp_sha"] = sha256_file(FRPC)
    return row


def row_bad(row):
    """Thiếu / sai trường nào trong dòng cấu hình trên web → tên trường. Đủ → ''."""
    if not re.fullmatch(r"[a-z0-9]([a-z0-9.-]{0,250}[a-z0-9])?", str(row.get("host") or "")): return "host"
    if not str(row.get("wss_path") or "").startswith("/") or re.search(r"[\s\"'<>]", str(row.get("wss_path"))): return "wss_path"
    for k in ("addr", "direct_host"):
        if k == "direct_host" and not row.get(k): continue
        if not re.fullmatch(r"[A-Za-z0-9.:\-\[\]]{3,255}", str(row.get(k) or "")): return k
    if not (1 <= (_int(row.get("port"), 0)) <= 65535): return "port"
    for k in ("ws_base", "tls_base"):
        if not (1024 <= (_int(row.get(k), 0)) <= 64000): return k
    if not row.get("token") or re.search(r"[\r\n]", str(row["token"])): return "token"
    if row.get("https_port") not in (None, "") and https_port(row) != _int(row.get("https_port")): return "https_port"   # 11/12i (SQL v96)
    return ""


def n_clash(c, node, n):
    """Máy chủ KHÁC (còn báo cáo trong 2 ngày) có cùng số N → tên máy chủ đó. Không trùng → ''."""
    code, rows = sb(c, "GET", "cloud_nodes?select=id,updated_at")
    if code != 200 or not isinstance(rows, list): return ""
    lim = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 2 * 86400))
    for r in rows:
        i = str(r.get("id") or "")
        if i and i != node and node_n(i) == n and str(r.get("updated_at") or "")[:19] >= lim: return i
    return ""


def step():
    c = conf(); node = (c.get("NODE_ID") or "").strip(); prev = state_read()
    sel = {}                                                       # 11/12i: trung chuyển đã chọn + mốc chọn → relay.json (KHÔNG có địa chỉ / mã)
    ac, sids = {}, [None]                                          # 11/12i·d: alive() đã dò trong lượt (rid → ok) · các rid còn trên web (None = chưa đọc được)
    ac_addr, same_c = {}, {}                                       # 21/12r7: (eff_addr, via_lan, lan_tried) và kết quả same_net() nhớ trong lượt
    sx, sc = {}, {}                                                # 11/12j: STUN đã dò trong lượt (rid → {u, same, ut}) · (host → ms) dùng chung 1 lần dò
    t = None
    for k_ in ("pip_h", "pip_t"):
        if k_ in prev: sel[k_] = prev[k_]

    def done(st, msg, **kw):
        d = dict({"t": int(time.time()), "ver": VNRELAY_VER, "st": st, "msg": msg[:240]}, **kw)
        if "nh" not in d and isinstance(prev.get("nh"), list): d["nh"] = prev["nh"][-60:]      # 03/12m: giữ các lần đo cũ qua lượt lỗi / lượt chỉ kiểm
        for k, v in sel.items(): d.setdefault(k, v)
        if "seen" not in d:                                        # 11/12i·d: lần dò từng trung chuyển — lượt trả về sớm vẫn giữ số cũ
            sn = seen_merge(prev.get("seen"), sids[0], ac, d["t"], sx)
            if sn: d["seen"] = sn
        if not ONLY_CHECK: state_write(d)
        say("   " + {"on": "✓", "off": "=", "none": "-", "nosql": "-", "err": "✗"}.get(st, "·") + " VPS trung chuyển: " + msg)
        return d

    def same_of(r):                                                # 21/12r7: same_net() nhớ trong lượt theo rid
        k = rid(r)
        if k not in same_c: same_c[k] = same_net(r.get("addr"), prev, sel)
        return same_c[k]

    def alive_of(r):                                               # 11/12i·d + 21/12r7: alive/connect_addr nhớ trong lượt (gồm fallback LAN cho trạm nhà)
        k = rid(r)
        if k not in ac:
            sm = same_of(r) if rkind(r) == "home" else None
            cur_a = (t["addr"] if (t and (t.get("token") == str(r.get("token") or "") or _int(prev.get("rid"), -1) == k)) else "")
            ok, eff_a, via_l, tried_l = connect_addr(r, same=sm, cur_addr=cur_a)
            ac[k] = bool(ok)
            ac_addr[k] = (eff_a, via_l, tried_l)
        return ac[k]

    def stun_home(r):                                              # 11/12j: STUN 3478 tới trạm nhà (3 lần) — nhớ trong lượt, ghi seen u / same
        th = str(r.get("direct_host") or r.get("addr") or "").strip()
        if th not in sc: sc[th] = stun_probe(th, tries=3)
        sx[rid(r)] = {"u": sc[th] is not None, "ut": int(time.time())}
        sm = same_of(r)
        if sm is not None: sx[rid(r)]["same"] = sm
        return sc[th]

    def keep(msg):                                                 # không hỏi được web → KHÔNG đổi gì, giữ trạng thái cũ
        say("   · VPS trung chuyển: " + msg)
        return prev

    def off(why, rev):                                             # admin TẮT trên web (11/12i: / không còn trung chuyển nào cho máy chủ này) → quay về đường cũ
        had = any((c.get(k) or "").strip() for k in RELAY_KEYS)
        if ONLY_CHECK: return done("off", why + (" — máy chủ này còn bật (lần chạy thật sẽ tắt)" if had else ""))
        if had: conf_set({k: "" for k in RELAY_KEYS})
        if is_admin() and (frpc_running() or task_exists()):
            frpc_stop(); run2(["schtasks", "/Change", "/TN", TASK, "/DISABLE"], 30)
        return done("off", why + " — máy chủ này đi đường cũ" + (" (vừa tắt)" if had else ""), rev=rev)

    if not WIN: return done("none", "chỉ dùng cho máy chủ Windows")
    if not c.get("SUPABASE_URL") or not c.get("SUPABASE_SERVICE_KEY"): return done("none", "máy chủ chưa dán khoá web — bỏ qua")
    code, rows = sb(c, "GET", "cloud_relay?select=*&order=id.asc")         # 11/12i: MỌI dòng (VPS r1 + trung chuyển nhà…) — trước chỉ id=1
    if code == 404: return done("nosql", "web chưa chạy SQL v73 (bảng cloud_relay) — máy chủ giữ nguyên như đang chạy")
    if code != 200 or not isinstance(rows, list): return keep("chưa hỏi được web (mạng?) — giữ nguyên như đang chạy")
    rows = [r for r in rows if isinstance(r, dict) and rid(r) != 99 and str(r.get("host") or "").lower() != "cf-turn.cloudblue.invalid"]
    if self_home(c) and any(rkind(r) == "home" for r in rows):    # 11/12i: máy nhà không bao giờ tự dùng / tự dò trung chuyển nhà
        say(f"   · máy này chạy trung chuyển nhà (homerelay / MAY_CHINH=1) → bỏ qua {sum(rkind(r) == 'home' for r in rows)} dòng trung chuyển nhà")
        rows = [r for r in rows if rkind(r) != "home"]
    t = None
    if os.path.isfile(TOML):
        try:
            with open(TOML, "rb") as f: t = toml_read(f.read().decode("utf-8-sig", "replace"))
        except OSError: t = None
    row = next((r for r in rows if rid(r) == 1), None)

    if (not row or not row.get("token")) and not any(r.get("token") for r in rows if r is not row):
        seed = seed_row(c, t, node)                                # web chưa có cấu hình → máy chủ đã cài tay thì chép lên (chỉ dòng id=1)
        if not seed: return done("none", "web chưa có cấu hình — cài tay 1 máy chủ là các máy chủ khác tự theo")
        if ONLY_CHECK: return done("none", "máy chủ này đã cài tay, web còn trống — lần chạy thật sẽ chép cấu hình lên web")
        if probe(seed["host"], toml_n(t), seed["wss_path"]) is not True:
            return done("none", "máy chủ này đã cài tay nhưng đường qua VPS chưa thông — CHƯA chép cấu hình lên web")
        if row: code2, _ = sb(c, "PATCH", "cloud_relay?id=eq.1&token=is.null", {k: v for k, v in seed.items() if k != "id"}, prefer="return=minimal")
        else: code2, _ = sb(c, "POST", "cloud_relay", seed, prefer="resolution=ignore-duplicates,return=minimal")
        code, rows = sb(c, "GET", "cloud_relay?select=*&order=id.asc")
        rows = [r for r in rows if isinstance(r, dict) and not (self_home(c) and rkind(r) == "home")] if (code == 200 and isinstance(rows, list)) else []
        row = next((r for r in rows if rid(r) == 1), None)
        if not row or not row.get("token"): return done("err", f"chưa chép được cấu hình lên web (HTTP {code2})")
        say("   ✓ đã chép cấu hình VPS trung chuyển của máy chủ này lên web — các máy chủ khác tự cài theo (≤ 30 phút)")

    if not ONLY_CHECK:                                             # 11/12i: IP nhà đổi → sửa bản ghi A của trung chuyển nhà (máy chủ có CF_DNS_TOKEN)
        try: dt = ddns_home(c, rows, prev)
        except Exception: dt = None
        if dt: sel["ddns_t"] = int(dt)
    if "ddns_t" not in sel and isinstance(prev.get("ddns_t"), int) and not isinstance(prev.get("ddns_t"), bool): sel["ddns_t"] = prev["ddns_t"]

    # ---- 11/12i·d: dò THỬ trung chuyển nhà — cả dòng đang TẮT / không áp dụng cho máy chủ này (máy nhà đã bỏ dòng nhà ở trên) — để admin thấy
    #      "h1 nối được từ N/M máy chủ" trước khi bật cho tất cả. Chỉ dò (TCP frps + /cb-ok), KHÔNG đổi cách chọn · ≤ 1 lần / SEEN_MIN_S / dòng.
    sids[0] = {str(rid(r)) for r in rows}
    ps0, now0 = (prev.get("seen") if isinstance(prev.get("seen"), dict) else {}), time.time()
    for r in [r for r in rows if rkind(r) == "home" and r.get("token") and r.get("addr") and host_ok(r.get("host"))][:SEEN_MAX_HOME]:
        o = ps0.get(str(rid(r)))
        t0 = o.get("ut") if isinstance(o, dict) else None            # 11/12j: theo lúc dò STUN (ut) — t được làm mới mỗi lượt chọn trung chuyển
        if isinstance(t0, int) and not isinstance(t0, bool) and 0 <= now0 - t0 < SEEN_MIN_S: continue
        ok_h = alive_of(r)
        _, via_l_h, _ = ac_addr.get(rid(r), (r.get("addr"), False, False))
        say(f"   · dò trung chuyển nhà {str(r.get('host'))[:80]}: "
            + ("nối được qua LAN" if ok_h and via_l_h else "nối được" if ok_h else ("chưa nối được — " + LAN_FAIL_MSG if same_of(r) is True else "chưa nối được")))
        ms_ = stun_home(r)                                         # 11/12j: + STUN 3478 (UDP qua modem nhà) → seen u · cùng mạng với trạm → seen same
        say("     UDP (STUN 3478): " + ("trả lời" if ms_ is not None else "KHÔNG trả lời") + (" · máy chủ cùng mạng với trạm" if sx[rid(r)].get("same") else ""))

    on = [r for r in rows if r.get("enabled") and r.get("token")]
    rev = rrev(on[0] if on else row or (rows[0] if rows else None))           # 11/12i: băm trường kết nối (không theo updated_at)
    if not on: return off("admin đang TẮT trên web", rev)
    good = [r for r in on if not row_bad(r)]
    if not good: return done("err", f"cấu hình trên web thiếu / sai ({row_bad(on[0])}) — sửa ở web admin", rev=rev)
    n = toml_n(t); manual = n is not None
    if n is None: n = node_n(node)
    if n is None: return done("err", f"tên máy chủ «{node[:30]}» không có số 1–99 → không tự cài được", rev=rev)
    if not manual:
        other = n_clash(c, node, n)
        if other: return done("err", f"số n{n} trùng với máy chủ {other[:30]} — không tự cài (đổi NODE_ID 1 trong 2 máy)", n=n, rev=rev)
    cands = sorted((r for r in good if allowed(r, n)), key=lambda r: (rprio(r), rid(r)))
    if not cands: return off(f"không có trung chuyển nào bật cho máy chủ này (n{n})", rev)

    # ---- 11/12i: chọn trung chuyển. Chỉ 1 dòng → y hệt trước (không dò sức khoẻ — cứ cài / dò đường / đếm lượt hỏng / tạm đỗ như cũ).
    multi, top, now = len(cands) > 1, cands[0], time.time()
    hc, bwm = {}, {}

    def bw_of(r):                                                  # 11/12h: băng thông tháng — CHỈ VPS (trung chuyển nhà không bao giờ bị chặn) · nhớ trong lượt
        if rid(r) not in bwm: bwm[rid(r)] = None if rkind(r) == "home" else bw_read(c, r)
        return bwm[rid(r)]

    def bw_block(r, bw):                                           # đã đỗ vì băng thông (trên CHÍNH dòng này) → chỉ bật lại khi < ngưỡng − 2
        return bool(bw) and (bw["pct"] >= bw["park_pct"] or (bool(prev.get("bw_park")) and _int(prev.get("rid"), 1) == rid(r)
                                                             and bw["pct"] >= bw["park_pct"] - BW_RESUME_GAP))

    def healthy(r):                                                # sống (TCP frps + /cb-ok) VÀ không bị chặn băng thông — tính lười, nhớ trong lượt
        if rid(r) not in hc: hc[rid(r)] = alive_of(r) and not bw_block(r, bw_of(r))
        return hc[rid(r)]

    def _t_match(r):
        if not t or int(t["port"] or 0) != int(r["port"]) or t["token"] != str(r["token"]): return False
        if t["addr"] == str(r["addr"]): return True
        if rkind(r) == "home" and lan_ipv4(t["addr"]):
            lh = home_lan_ip(r, now)
            if lh and t["addr"] == lh: return True
        return False

    match = (next((r for r in cands if _t_match(r)), None)
             or next((r for r in cands if rid(r) == _int(prev.get("rid"), -1)), None))   # frpc.toml khác mọi dòng (IP nhà đổi / đổi mã) → dòng đang đi
    pu = prev.get("up") if isinstance(prev.get("up"), dict) else {}
    ft = prev.get("fell_t")                                        # chỉ 1 ứng viên → không có "dự phòng": bỏ mốc cũ (khỏi tính oan "≥ 6 giờ" khi bật lại dòng kia)
    fell_t = ft if multi and isinstance(ft, (int, float)) and not isinstance(ft, bool) and 0 < ft <= now else None
    row, up, note, switched, waiting, cur_bad = top, {}, "", False, False, False
    if multi:
        cur = None if prev.get("parked") else match                # đang tạm đỗ (khách đã về đường cũ) → đổi trung chuyển không làm rớt ai
        if cur is not None and healthy(cur):
            row = cur
            b = next((r for r in cands[:cands.index(cur)] if healthy(r)), None)      # dòng ưu tiên hơn đã thông lại
            if b is not None:
                k = str(rid(b)); up = {k: (_int(pu.get(k), 0) or 0) + 1}
                why = ""
                if up[k] >= UP_NEED:                               # đổi frpc = rớt phiên đang đi trung chuyển → chỉ chuyển lúc vắng khách / đã lâu / đêm
                    why = ("vắng khách trung chuyển" if quiet(now) else "đã đi dự phòng ≥ 6 giờ" if fell_t is not None and now - fell_t >= FALLBACK_S
                           else "02–06 giờ sáng" if night_vn(now) else "")
                if why: row, switched, up, note = b, True, {}, f"{b['host']} thông lại {UP_NEED} lượt liền + {why} → chuyển về {b['host']}"
                else: waiting, note = True, f"{b['host']} đã thông lại — chờ vắng khách trung chuyển rồi chuyển về"
        elif cur is not None:                                      # dòng đang đi hỏng → chuyển NGAY sang dòng khác đang thông
            b = next((r for r in cands if r is not cur and healthy(r)), None)
            if b is not None: row, switched, note = b, True, f"{cur['host']} không thông → chuyển sang {b['host']}" + (" (dự phòng)" if b is not top else "")
            else: row, cur_bad, note = cur, True, f"{cur['host']} không thông — chưa có trung chuyển khác thông"
        else:                                                      # cài lần đầu / đang tạm đỗ → dòng tốt nhất đang thông (không dòng nào thông → giữ dòng cũ / dòng đầu)
            row = next((r for r in cands if healthy(r)), None) or match or top
            if match is not None and row is not match:
                switched, note = True, f"chuyển sang {row['host']}" + (" (dự phòng)" if row is not top else "")
        fell_t = None if row is top else (fell_t or now)
        if note: say("   · " + note)
    sel.update(rid=rid(row), kind=rkind(row), host=str(row["host"])[:80],
               next_s=NEXT_OK if not multi else NEXT_NOW if (switched or cur_bad) else NEXT_SOON if row is not top else NEXT_OK)
    if up: sel["up"] = up
    if fell_t is not None: sel["fell_t"] = int(fell_t)
    if multi and ONLY_CHECK:
        say(f"   · sẽ chọn: {row['host']} ({'trung chuyển nhà' if rkind(row) == 'home' else 'VPS'}, ưu tiên {rprio(row)}) — chỉ kiểm, không đổi gì")
    if _int(prev.get("rid"), 1) != rid(row) and prev.get("nh"):
        prev = dict(prev); prev.pop("nh", None)                    # đổi trung chuyển → số đo 24 giờ tính lại (không trộn 2 đường)

    rev = rrev(row)                                                 # 11/12i: ghi stat / sửa ưu tiên · máy chủ áp dụng · tên → rev KHÔNG đổi (fails giữ)
    host, hname, path = hostp(row), str(row["host"]), str(row["wss_path"])      # 11/12i: host = tên[:cổng] cho URL (https_port ≠ 443) · hname = tên trần
    via = "VPS" if rkind(row) == "vps" else "trung chuyển nhà"
    if rid(row) in ac_addr:
        eff_addr, via_lan, _ = ac_addr[rid(row)]
    elif rkind(row) == "home" and same_of(row) is True:             # 21/12r7: cả khi chỉ có 1 dòng trạm nhà (not multi) vẫn dò LAN nếu cùng IP công khai
        alive_of(row)
        eff_addr, via_lan, _ = ac_addr[rid(row)]
    else:
        eff_addr, via_lan = str(row["addr"]), False
    same_home_dead = (rkind(row) == "home" and same_of(row) is True and ac.get(rid(row)) is False)
    bw = bw_of(row)                                                 # 11/12h: VPS sắp hết băng thông tháng → tạm đỗ TRƯỚC khi nhà cung cấp cắt mạng
    if bw_block(row, bw):
        had = any((c.get(k) or "").strip() for k in RELAY_KEYS)
        msg = f"n{n}: VPS sắp hết băng thông tháng ({bw['pct']:g}% · {bw['used']:g}/{bw['quota']:g} GB) → TẠM quay về đường cũ — mua thêm + sửa hạn mức (admin › 🛰) là tự bật lại"
        if multi: sel["next_s"] = NEXT_SOON
        if ONLY_CHECK: return done("err", msg + (" (lần chạy thật sẽ đỗ)" if had else ""), n=n, rev=rev, parked=1, bw=bw["pct"])
        if had: conf_set({k: "" for k in RELAY_KEYS})
        return done("err", msg, n=n, rev=rev, parked=1, bw_park=1, bw=bw["pct"])
    lws = _int(c.get("STREAM_WS_PORT"), 8020) or 8020; ltls = _int(c.get("STREAM_PORT"), 8189) or 8189; ludp = udp_port(c)
    want_p = {"n%d-ws" % n: (lws, int(row["ws_base"]) + n), "n%d-tls" % n: (ltls, int(row["tls_base"]) + n)}
    if ludp: want_p["n%d-udp" % n] = (ludp, int(row["tls_base"]) + n)       # 06/12e: UDP cùng số cổng với n<N>-tls (TCP/UDP không đụng nhau)
    toml_ok = bool(t) and t["addr"] == str(eff_addr) and int(t["port"] or 0) == int(row["port"]) and t["token"] == str(row["token"]) and t["proxies"] == want_p
    dh = "%s:%d" % (row.get("direct_host") or row["addr"], int(row["tls_base"]) + n)
    want_c = {"RELAY_WSS": "wss://%s/n%d%s" % (host, n, path), "RELAY_DIRECT": dh, "RELAY_UDP": dh if ludp else "", "RELAY_TURN": "", "RELAY_TURN_KEY": "", "RELAY_TURN_VPS": "", "RELAY_TURN_VPS_KEY": "", "RELAY_TURN_TLS": "", "RELAY_TURN_TLS_KEY": ""}
    home = rkind(row) == "home"
    probe_turn = str(c.get("RELAY_TURN_PROBE", "1")).strip() != "0"
    if ludp and (probe_turn or home):                              # 11/12j: trạm nhà → luôn dò STUN (cổng UDP của modem nhà có thể đã mất)
        th = str(row.get("direct_host") or row["addr"]).strip()
        turn_ms = stun_home(row) if home else stun_probe(th)
        if turn_ms is not None and probe_turn:
            want_c["RELAY_TURN"] = f"turn:{th}:3478?transport=udp"
            want_c["RELAY_TURN_KEY"] = turn_key(str(row["token"]))
            if not home:
                want_c["RELAY_TURN_VPS"] = want_c["RELAY_TURN"]
                want_c["RELAY_TURN_VPS_KEY"] = want_c["RELAY_TURN_KEY"]
                if turn_tls_probe(hname) is not None:
                    want_c["RELAY_TURN_TLS"] = f"turns:{hname}:5349?transport=tcp"
                    want_c["RELAY_TURN_TLS_KEY"] = want_c["RELAY_TURN_KEY"]
        if home and turn_ms is None:                               # modem nhà chưa mở UDP — trừ trường hợp máy chủ CÙNG MẠNG LAN với trạm (NAT hairpinning chặn STUN ra IP công khai)
            is_same = bool(sx.get(rid(row), {}).get("same"))
            st_h = row.get("stat") if isinstance(row.get("stat"), dict) else {}
            lan_h = home_lan_ip(row)
            up_h = st_h.get("upnp") if isinstance(st_h.get("upnp"), dict) else {}
            st_ok = bool(st_h.get("turn") and up_h.get("ok") and abs(time.time() - float(st_h.get("t") or 0)) < 900)
            lan_ms = stun_probe(lan_h) if (is_same and lan_h and probe_turn) else None
            if is_same and (lan_ms is not None or st_ok):
                if lan_ms is not None and probe_turn:
                    want_c["RELAY_TURN"] = f"turn:{lan_h}:3478?transport=udp"
                    want_c["RELAY_TURN_KEY"] = turn_key(str(row["token"]))
                    turn_ms = lan_ms
                    say(f"   · TURN trạm nhà qua LAN: trả lời sau {lan_ms:.0f} ms (máy chủ cùng mạng với trạm)")
                else:
                    say("   · UDP qua trạm nhà: giữ BẬT (máy chủ cùng mạng với trạm · UPnP/TURN của trạm nhà đang xanh)")
            else:
                want_c["RELAY_UDP"] = ""
                say("   · UDP qua trạm nhà: tắt (STUN 3478 không trả lời — modem chưa mở UDP/UPnP)")
        if probe_turn:
            say(f"   · TURN trên {via}: " + (f"trả lời sau {turn_ms:.0f} ms" if turn_ms is not None else "chưa cài (admin bấm 📡 Cài TURN)" if via == "VPS"
                                         else "chưa trả lời (máy nhà: python homerelay.py check)"))
        if home and probe_turn:                                    # 13/12b · #143: đang đi trạm nhà (tiết kiệm băng thông VPS cho Wi-Fi/TCP) vẫn lấy TURN của VPS khoẻ cho riêng 4G/5G
            for vr in cands:
                if rkind(vr) != "vps": continue
                if bw_block(vr, bw_of(vr)): continue
                vh = str(vr.get("direct_host") or vr["addr"]).strip()
                vms = stun_probe(vh)
                if vms is not None:
                    want_c["RELAY_TURN_VPS"] = f"turn:{vh}:3478?transport=udp"
                    want_c["RELAY_TURN_VPS_KEY"] = turn_key(str(vr["token"]))
                    vh_dom = str(vr.get("host") or "").strip()
                    if vh_dom and turn_tls_probe(vh_dom) is not None:
                        want_c["RELAY_TURN_TLS"] = f"turns:{vh_dom}:5349?transport=tcp"
                        want_c["RELAY_TURN_TLS_KEY"] = want_c["RELAY_TURN_VPS_KEY"]
                    say(f"   · TURN VPS (riêng 4G/5G): trả lời sau {vms:.0f} ms")
                    break
    c_diff = {k: v for k, v in want_c.items() if (c.get(k) or "").strip() != v}
    core = {k: v for k, v in c_diff.items() if k not in ("RELAY_TURN", "RELAY_TURN_KEY", "RELAY_TURN_VPS", "RELAY_TURN_VPS_KEY", "RELAY_TURN_TLS", "RELAY_TURN_TLS_KEY")   # 11/12a + 13/12b + 14/12a: VPS chết → dò STUN hỏng chỉ làm RELAY_TURN* khác — vẫn phải đỗ
            and not (home and k == "RELAY_UDP" and v == "")}       # 11/12j: trạm nhà chết → STUN hỏng gạt RELAY_UDP — vẫn phải đỗ như cũ
    have_exe = bool(frpc_ver()); have_task = task_exists(); running = frpc_running()
    need = [x for x, ok in (("frpc.exe", have_exe), ("frpc.toml", toml_ok), ("tác vụ", have_task), ("bật frpc", running)) if not ok]
    fails = int(prev.get("fails") or 0) if prev.get("rev") == rev and _int(prev.get("rid"), 1) == rid(row) else 0   # 11/12i: đổi trung chuyển → đếm lại

    if same_home_dead:                                              # 21/12r7: cùng IP công khai mà cả IP công khai lẫn LAN đều hỏng / sai chứng chỉ → KHÔNG ghi frpc.toml
        if ONLY_CHECK:
            return done("err", f"n{n}: {LAN_FAIL_MSG}", n=n, rev=rev)
        fails += 1
        if multi: sel["next_s"] = NEXT_NOW
        if fails >= PARK_AFTER and not core:
            conf_set({k: "" for k in RELAY_KEYS})
            if multi: sel["next_s"] = NEXT_SOON
            return done("err", f"n{n}: {LAN_FAIL_MSG} ({fails} lượt liền → TẠM quay về đường cũ)", n=n, rev=rev, fails=fails, parked=1)
        old = wss_host(c.get("RELAY_WSS"))
        if (multi or _int(prev.get("rid"), 1) != rid(row)) and old and old != hname:
            conf_set({k: "" for k in RELAY_KEYS})
            return done("err", f"n{n}: {LAN_FAIL_MSG} · frpc đã rời {old} → TẠM quay về đường cũ", n=n, rev=rev, fails=fails, parked=1)
        if multi and prev.get("parked") and core: sel["next_s"] = NEXT_SOON
        return done("err", f"n{n}: {LAN_FAIL_MSG}" + ("" if not core else " · chưa bật cho khách"), n=n, rev=rev, fails=fails,
                    **({"parked": 1} if prev.get("parked") and core else {}))

    if ONLY_CHECK:
        if need: return done("err", f"máy chủ này còn thiếu: {', '.join(need)} (lần chạy thật sẽ tự làm)", n=n, rev=rev)
        ok = probe(host, n, path, via_addr=eff_addr) if via_lan else probe(host, n, path)
        return done("on" if ok is not False else "err", (f"đang đi {hname} (n{n})" + (" · qua LAN" if via_lan else "") if ok else f"n{n}: đường qua {via} chưa thông" if ok is False
                                                         else f"n{n}: frpc đang chạy (không thử được đường — chứng chỉ)"), n=n, rev=rev)
    did = []
    if need:
        if not is_admin(): return done("err", f"cần quyền Admin để làm: {', '.join(need)} — chạy lệnh A trong PowerShell (Admin)", n=n, rev=rev, fails=fails)
        if not have_exe:
            ok, msg = ensure_frpc(row)
            if not ok: return done("err", msg, n=n, rev=rev, fails=fails)
            did.append(msg)
        if not toml_ok:
            os.makedirs(FRP_DIR, exist_ok=True)
            if os.path.isfile(TOML) and not os.path.isfile(TOML + ".truoc"):
                with open(TOML, "rb") as a, open(TOML + ".truoc", "wb") as b: b.write(a.read())
            toml_txt = toml_make(row, n, lws, ltls, ludp, server_addr=eff_addr) if via_lan else toml_make(row, n, lws, ltls, ludp)
            with open(TOML + ".new", "wb") as f: f.write(toml_txt.encode("utf-8"))
            os.replace(TOML + ".new", TOML); did.append("ghi frpc.toml" + (" (qua LAN)" if via_lan else ""))
        if not have_task:
            if not task_create(): return done("err", "không tạo được tác vụ CloudBlue-FRP (Task Scheduler)", n=n, rev=rev, fails=fails)
            did.append("tạo tác vụ tự chạy")
        if running: frpc_stop(); time.sleep(1)
        frpc_start(); did.append("bật frpc")

    ok = None
    for i in range(8 if need else 2):                              # vừa bật: chờ frpc đăng nhập VPS (tới ~25 giây)
        if i: time.sleep(3)
        ok = probe(host, n, path, via_addr=eff_addr) if via_lan else probe(host, n, path)
        if ok is True: break
    hint = log_hint()
    if ok is None: ok = True if hint == "ok" and frpc_running() else False       # không kiểm được chứng chỉ → tin nhật ký frpc
    if ok is not True:
        fails += 1
        why = (hint if hint and hint != "ok" else "frpc KHÔNG chạy" if not frpc_running() else "phát hình (bluestream) có đang chạy không?")
        if multi: sel["next_s"] = NEXT_NOW                         # 11/12i: dòng đang đi vừa hỏng → kiểm lại sớm
        if fails >= PARK_AFTER and not core:                       # VPS hỏng nhiều lượt liền → tạm cho khách đi đường cũ
            conf_set({k: "" for k in RELAY_KEYS})
            if multi: sel["next_s"] = NEXT_SOON
            return done("err", f"n{n}: đường qua {via} không thông {fails} lượt liền → TẠM quay về đường cũ (thông lại sẽ tự bật) — {why}", n=n, rev=rev, fails=fails, parked=1)
        old = wss_host(c.get("RELAY_WSS"))
        if (multi or _int(prev.get("rid"), 1) != rid(row)) and old and old != hname:   # 11/12i: frpc vừa rời trung chuyển cũ mà đường mới chưa thông → RELAY_*
            conf_set({k: "" for k in RELAY_KEYS})                  #   còn chỉ chỗ frpc không còn ở → tạm cho khách đi đường cũ ngay (không chờ 2 lượt). Cả khi vừa
                                                                   #   còn 1 dòng (admin tắt h1 lúc đang đi h1); chỉ có id=1 từ đầu thì rid không đổi → y hệt trước
            return done("err", f"n{n}: đường qua {hname} chưa thông — {why} · frpc đã rời {old} → TẠM quay về đường cũ (thông lại sẽ tự bật)",
                        n=n, rev=rev, fails=fails, parked=1)
        if multi and prev.get("parked") and core: sel["next_s"] = NEXT_SOON
        return done("err", f"n{n}: đường qua {via} chưa thông — {why}" + ("" if not core else " · chưa bật cho khách"), n=n, rev=rev, fails=fails,
                    **({"parked": 1} if prev.get("parked") and core else {}))
    if c_diff:
        conf_set(c_diff); did.append("ghi RELAY_WSS / RELAY_DIRECT / RELAY_UDP / RELAY_TURN (phát hình tự đọc lại ≤ 1 phút)")
    net = net_measure(row, host, n, c, prev, via_addr=eff_addr) if via_lan else net_measure(row, host, n, c, prev)   # 03/12m + 21/12r7: đo độ trễ + tốc độ cả vòng
    if net.get("rtt") is not None or net.get("mbps") is not None:
        say(f"   · đường tới {via}" + (" (qua LAN)" if via_lan else "") + ": " + " · ".join(x for x in (("trễ %s ms" % net["rtt"]) if net.get("rtt") is not None else "",
                                                               ("cả vòng %s Mbps" % net["mbps"]) if net.get("mbps") is not None else "") if x))
    udp_on = bool(ludp) and bool(want_c["RELAY_UDP"])               # 11/12j: trạm nhà STUN hỏng → không có đường UDP
    if udp_on: net["udp"] = 1                                       # 06/12e: có đường UDP/WebRTC qua VPS (thẻ máy chủ)
    tag = ((" · trung chuyển nhà" if rkind(row) == "home" else "") + (" · qua LAN" if via_lan else "") + ((" · UDP qua " + ("nhà" if rkind(row) == "home" else "VPS")) if udp_on else "")
           + (" · dự phòng" if multi and row is not top and not switched else "") + (" · " + note if switched or waiting else ""))
    return done("on", f"đang đi {hname} (n{n})" + tag + (" — vừa làm: " + ", ".join(x for x in did if x) if did else ""), **({"bw": bw["pct"]} if bw else {}), n=n, rev=rev, **net)


def probe_home():
    """11/12j · --probe-home (cpapi "relaycheck" — admin bấm 🔎 Kiểm tra lại): dò NGAY mọi trạm nhà từ máy chủ này (bỏ qua SEEN_MIN_S): TCP frps ·
       HTTPS /cb-ok · STUN 3478 · cổng UDP direct của CHÍNH máy chủ này trên trạm (fwd: closed = modem chưa mở UDP). Chỉ ghi seen vào relay.json —
       KHÔNG đổi frpc / cloudphone.conf / đường đi. In vài dòng cho người đọc, cuối cùng đúng 1 dòng CBPROBE {...} (không IP, không mã). Luôn thoát 0."""
    try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # cpapi chạy qua ống (pipe) không đặt PYTHONIOENCODING → chữ Việt làm văng lỗi
    except Exception: pass
    res = {}
    try:
        c = conf()
        if not c.get("SUPABASE_URL") or not c.get("SUPABASE_SERVICE_KEY"): say("   · máy chủ chưa dán khoá web — không dò được")
        elif self_home(c): say("   · máy này chạy trạm nhà — không tự dò chính mình")
        else:
            code, rows = sb(c, "GET", "cloud_relay?select=*&order=id.asc")
            if code != 200 or not isinstance(rows, list): say(f"   · chưa hỏi được web (HTTP {code}) — chưa dò được")
            else:
                homes = [r for r in rows if isinstance(r, dict) and rkind(r) == "home" and r.get("token") and r.get("addr") and host_ok(r.get("host"))][:SEEN_MAX_HOME]
                if not homes: say("   · web chưa có trạm nhà nào")
                t = None
                if os.path.isfile(TOML):
                    try:
                        with open(TOML, "rb") as f: t = toml_read(f.read().decode("utf-8-sig", "replace"))
                    except OSError: t = None
                n = toml_n(t) or node_n(c.get("NODE_ID"))
                prev, keep, fresh, extra, now = state_read(), {}, {}, {}, int(time.time())
                for r in homes:
                    k = str(rid(r))
                    try:
                        th = str(r.get("direct_host") or r["addr"]).strip()
                        tcp = tcp_rtt(r.get("addr"), r.get("port"), tries=2, t=4) is not None
                        hs = bool(https_ok(r.get("addr"), r.get("host"), https_port(r)))
                        ms = stun_probe(th, tries=3)
                        same = same_net(r.get("addr"), prev, keep, now)
                        lan_ok = None
                        if same is True and not (tcp and hs):
                            lan_ip = home_lan_ip(r, now)
                            if lan_ip:
                                l_tcp = tcp_rtt(lan_ip, r.get("port"), tries=2, t=4) is not None
                                l_hs = bool(https_ok(lan_ip, r.get("host"), https_port(r))) if l_tcp else False
                                lan_ok = bool(l_tcp and l_hs)
                                if ms is None: ms = stun_probe(lan_ip, tries=3)
                            else:
                                lan_ok = False
                        fwd = udp_fwd(th, int(r["tls_base"]) + n) if (n and same is not True and _int(r.get("tls_base"))) else "unknown"
                    except Exception as e:
                        say(f"   ✗ dò {str(r.get('host'))[:80]}: lỗi {type(e).__name__}"); continue
                    res[k] = {"tcp": tcp, "https": hs, "udp": ms is not None, "fwd": fwd, "ms": ms, "same": same}
                    if lan_ok is not None: res[k]["lan"] = lan_ok
                    fresh[k] = bool((tcp and hs) or (lan_ok is True))
                    extra[k] = dict({"u": ms is not None, "ut": now}, **({"same": same} if same is not None else {}))
                    lan_tag = (" · qua LAN ✓" if lan_ok is True else f" · qua LAN ✗ ({LAN_FAIL_MSG})" if lan_ok is False else "")
                    say(f"   · {str(r.get('host'))[:80]}: TCP frps {'✓' if tcp else '✗'} · HTTPS {'✓' if hs else '✗'}{lan_tag} · UDP (STUN) "
                        + (f"✓ {ms:.0f} ms" if ms is not None else "✗") + f" · cổng UDP của máy chủ này: {fwd}"
                        + (" · máy chủ CÙNG MẠNG với trạm" if same else ""))
                if fresh and not ONLY_CHECK and lock():
                    try:
                        cur = state_read()
                        cur["seen"] = seen_merge(cur.get("seen"), None, fresh, now, extra)
                        cur.update(keep)
                        state_write(cur)
                    finally:
                        unlock()
    except Exception as e:                                         # không in chi tiết lỗi (tránh dính mã FRP / địa chỉ)
        say(f"   ✗ dò trạm nhà lỗi {type(e).__name__}")
    print("CBPROBE " + json.dumps(res, separators=(",", ":"), ensure_ascii=False), flush=True)
    return 0


def main():
    _ssl_ca_extra()
    if PROBE_HOME: return probe_home()
    if not lock():
        say("   · VPS trung chuyển: đang có lượt khác chạy — thôi"); return 0
    try:
        step()
    except Exception as e:                                         # không in chi tiết lỗi (tránh dính mã FRP)
        tb = sys.exc_info()[2]
        while tb and tb.tb_next: tb = tb.tb_next
        say(f"   ✗ VPS trung chuyển: lỗi {type(e).__name__} (dòng {tb.tb_lineno if tb else '?'})")
    finally:
        unlock()
    return 0


if __name__ == "__main__":
    sys.exit(main())
