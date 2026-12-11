# -*- coding: utf-8 -*-
# cb-gen: 2026121103 — SỐ ĐỜI của file (chỉ tăng).
# homerelay.py — 11/12i · TRUNG CHUYỂN NHÀ trên Windows (bản sao của VPS r1: frps + Caddy + cbturn).
#
# Chỉ chạy trên máy nhà (MAY_CHINH=1 hoặc RELAY_AUTO=0 trong cloudphone.conf; máy chủ thường bị từ chối trừ khi --force).
# Các lệnh:
#   python homerelay.py setup [--force]            cài đặt (cần Admin, chạy lại được)
#   python homerelay.py run [--force]              giữ 3 tiến trình frps / caddy / cbturn + tự cập nhật IP + tự kiểm
#   python homerelay.py check                      xem tình trạng (chỉ đọc)
#   python homerelay.py on [--nodes 23,54] [--prio N] [--force]   bật dòng trung chuyển nhà trên web
#   python homerelay.py off [--force]              tắt dòng trung chuyển nhà trên web
#   python homerelay.py uninstall [--force]        dừng + xoá tác vụ / tường lửa + tắt trên web (giữ lại file)
#
# KHÔNG BAO GIỜ in hoặc ghi ra nhật ký: SUPABASE_SERVICE_KEY, mã FRP (token), khoá TURN, CF_DNS_TOKEN, IP thật.
import base64
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

HOMERELAY_VER = "11/12i"
CADDY_VER = "2.11.9"
# cbturn.exe dựng lại được từ windows/cbturn (Go 1.27.4, ra đúng từng byte trên mọi máy):
#   CGO_ENABLED=0 GOOS=windows GOARCH=amd64 go build -trimpath -buildvcs=false -ldflags "-s -w -buildid=" -o ../cbturn.exe .
CBTURN_SHA256 = "443ae897f190ef54bc0f82f8b73be35602824b02396643dc386298384e2e54e4"

WIN = os.name == "nt"
NW = 0x08000000 if WIN else 0
UA = "cloudblue-homerelay"

B = os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
HR = os.path.join(B, "homerelay")
CONF_F = os.path.join(B, "cloudphone.conf")
LOGS = os.path.join(B, "logs")
LOG_F = os.path.join(LOGS, "homerelay.log")
STATE_F = os.path.join(LOGS, "homerelay.json")
LOCK_F = os.path.join(LOGS, "homerelay.lock")

TASK = "CloudBlue-HomeRelay"
FW_PREFIX = "CloudBlue HomeRelay"
FRP_URL = "https://github.com/fatedier/frp/releases/download/v{v}/frp_{v}_windows_amd64.zip"
FRP_SUMS = "https://github.com/fatedier/frp/releases/download/v{v}/frp_sha256_checksums.txt"
CADDY_URL = "https://github.com/caddyserver/caddy/releases/download/v{v}/caddy_{v}_windows_amd64.zip"
CADDY_SUMS = "https://github.com/caddyserver/caddy/releases/download/v{v}/caddy_{v}_checksums.txt"
REPO_RAW_MAIN = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main"
REPO_RAW_RX = re.compile(r"^https://raw\.githubusercontent\.com/lvhien205hn-eng/cloudblue/([A-Za-z0-9][A-Za-z0-9._-]{0,60})$")
REPO_API_WIN = "https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents/windows/"

DEF = {"port": 7000, "ws_base": 18000, "tls_base": 19000, "wss_path": "/v2/stream"}
HOST_RX = r"[a-z0-9]([a-z0-9.-]{0,250}[a-z0-9])?"
IP4_RX = r"(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)"
NODES_RX = r"[0-9]{1,2}(,[0-9]{1,2})*"


class Stop(Exception):
    pass


try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
except Exception:
    pass


def set_home(base_dir):
    """Đổi thư mục gốc (tiện cho bài thử — không đụng C:\\blue)."""
    global B, HR, CONF_F, LOGS, LOG_F, STATE_F, LOCK_F
    B = base_dir
    HR = os.path.join(B, "homerelay")
    CONF_F = os.path.join(B, "cloudphone.conf")
    LOGS = os.path.join(B, "logs")
    LOG_F = os.path.join(LOGS, "homerelay.log")
    STATE_F = os.path.join(LOGS, "homerelay.json")
    LOCK_F = os.path.join(LOGS, "homerelay.lock")


def say(*a):
    print(*a, flush=True)


def log_line(msg, secrets_=()):
    s = clean(msg, secrets_)
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = "[%s] %s" % (ts, s)
    say(line)
    try:
        os.makedirs(LOGS, exist_ok=True)
        with open(LOG_F, "a", encoding="utf-8", errors="replace") as f:
            f.write(line + "\n")
    except OSError:
        pass


IP4_ANY_RX = re.compile(r"(?<![\d.])(\d{1,3})\.(\d{1,3})\.\d{1,3}\.\d{1,3}(?!\d)")


def clean(text, secrets_=()):
    t = str(text or "")
    for s in secrets_:
        if s and len(str(s)) >= 4:
            t = t.replace(str(s), "***")
    return IP4_ANY_RX.sub(r"\1.\2.x.x", t)   # 11/12i: che mọi IPv4 (lỗi web / Caddy có thể chép nguyên IP nhà)


def mask_ip(ip):
    """Che 2 octet cuối khi ghi log: 203.0.113.45 → 203.0.x.x."""
    s = str(ip or "").strip()
    if not re.fullmatch(IP4_RX, s):
        return "x.x.x.x"
    p = s.split(".")
    return "%s.%s.x.x" % (p[0], p[1])


def is_public_ipv4(ip):
    s = str(ip or "").strip()
    if not re.fullmatch(IP4_RX, s):
        return False
    a = [int(x) for x in s.split(".")]
    if a[0] in (0, 10, 127) or a[0] >= 224:
        return False
    if a[0] == 100 and 64 <= a[1] <= 127:
        return False
    if a[0] == 169 and a[1] == 254:
        return False
    if a[0] == 172 and 16 <= a[1] <= 31:
        return False
    if a[0] == 192 and a[1] == 0 and a[2] == 0:
        return False
    if a[0] == 192 and a[1] == 168:
        return False
    if a[0] == 198 and a[1] in (18, 19):
        return False
    return True


def _int(x, d):
    try:
        return int(str(x).strip())
    except (TypeError, ValueError, AttributeError):
        return d


def _ssl_ca_extra():
    if not WIN:
        return
    try:
        if getattr(ssl, "_cb_extra", None) is not None:
            return
        cands = [os.environ.get("SSL_CERT_FILE") or "", r"C:\CloudBluePC\os\cacert.pem"]
        for mod in ("certifi", "pip._vendor.certifi"):
            try:
                cands.append(__import__(mod, fromlist=["where"]).where())
            except Exception:
                pass
        extra = [x for x in dict.fromkeys(cands) if x and os.path.isfile(x)]
        ssl._cb_extra = extra
        if not extra:
            return
        base, keep = ssl._create_default_https_context, {}

        def ctx(*a, **k):
            if a or k or "c" not in keep:
                c = base(*a, **k)
                for x in extra:
                    try:
                        c.load_verify_locations(cafile=x)
                    except Exception:
                        pass
                if a or k:
                    return c
                keep["c"] = c
            return keep["c"]

        ssl._create_default_https_context = ctx
    except Exception:
        pass


def run2(cmd, t=30):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=t, creationflags=NW, stdin=subprocess.DEVNULL)
        return r.returncode, (r.stdout or b"").decode("utf-8", "replace") + (r.stderr or b"").decode("utf-8", "replace")
    except Exception as e:
        return -1, type(e).__name__


def ps(script, t=90):
    return run2(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], t)


def psq(s):
    return str(s).replace("'", "''")


def is_admin():
    if not WIN:
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


# ------------------------------------------------------------------ cloudphone.conf & cấu hình
def conf():
    c = {}
    try:
        raw = open(CONF_F, "rb").read().decode("utf-8", "replace")
    except OSError:
        return c
    for ln in raw.splitlines():
        ln = ln.lstrip("\ufeff")
        if "=" in ln and not ln.lstrip().startswith("#"):
            k, v = ln.split("=", 1)
            c[k.strip()] = v.strip()
    return c


def may_chinh(c):
    return str(c.get("MAY_CHINH", "")).strip().lower() in ("1", "true", "yes", "on")


def home_relay_off(c):
    return str(c.get("HOME_RELAY", "1")).strip().lower() in ("0", "off", "false", "no")


def guard_write(c, force=False):
    """Từ chối lệnh ghi trên máy chủ thường (RELAY_AUTO != 0 và không có MAY_CHINH=1), trừ khi --force."""
    if force:
        return
    if may_chinh(c):
        return
    ra = str(c.get("RELAY_AUTO", "1")).strip().lower()
    if ra not in ("0", "off", "false", "no"):
        raise Stop(
            "Từ chối: đây là máy chủ thường (RELAY_AUTO ≠ 0 và không có MAY_CHINH=1). "
            "Một máy không vừa là máy chủ vừa là trung chuyển nhà (dùng --force nếu thật sự muốn chạy)."
        )


def cfg_of(c):
    host = str(c.get("HOME_RELAY_HOST") or "h1.cloudblue.vn").strip().lower().rstrip(".")
    if not re.fullmatch(HOST_RX, host) or "." not in host:
        raise Stop("HOME_RELAY_HOST không hợp lệ.")
    rid = _int(c.get("HOME_RELAY_ID"), 2)
    if not (2 <= rid <= 1000):
        raise Stop("HOME_RELAY_ID phải từ 2 đến 1000 (id=1 dành cho VPS chính).")
    https_port = _int(c.get("HOME_HTTPS_PORT"), 443)
    http_port = _int(c.get("HOME_HTTP_PORT"), 80)
    if not (1 <= https_port <= 65535 and 1 <= http_port <= 65535):
        raise Stop("HOME_HTTPS_PORT / HOME_HTTP_PORT phải trong khoảng 1..65535.")
    tmin = _int(c.get("HOME_TURN_MIN"), 40000)
    tmax = _int(c.get("HOME_TURN_MAX"), 40999)
    if not (1024 <= tmin <= tmax <= 65535):
        raise Stop("Dải cổng HOME_TURN_MIN / HOME_TURN_MAX không hợp lệ.")
    return {
        "host": host,
        "id": rid,
        "https_port": https_port,
        "http_port": http_port,
        "turn_min": tmin,
        "turn_max": tmax,
        "off": home_relay_off(c),
        "cf_token": (c.get("CF_DNS_TOKEN") or "").strip(),
        "fw_block": str(c.get("HOME_FW_BLOCK", "1")).strip().lower() not in ("0", "off", "false", "no"),   # 0 = không đặt 2 luật chặn cổng nội bộ
    }


def plan_from_r1(row):
    """Đọc thông số chuẩn từ dòng id=1 (frp_ver, port, ws_base, tls_base, wss_path, frp_sha)."""
    row = row if isinstance(row, dict) else {}

    def num(k, lo, hi):
        v = _int(row.get(k), DEF[k])
        return v if lo <= v <= hi else DEF[k]

    fv = str(row.get("frp_ver") or "").strip().lstrip("v")
    if not re.fullmatch(r"\d{1,2}\.\d{1,3}\.\d{1,3}", fv):
        raise Stop("Dòng id=1 trên cloud_relay chưa có frp_ver hợp lệ.")
    wp = str(row.get("wss_path") or "").strip()
    if not wp.startswith("/") or re.search(r"[\s\"'<>]", wp):
        wp = DEF["wss_path"]
    ws_base = num("ws_base", 1024, 64000)
    tls_base = num("tls_base", 1024, 64000)
    if abs(ws_base - tls_base) < 100:
        raise Stop("Dải cổng ws_base / tls_base của dòng id=1 bị chồng nhau.")
    sha = str(row.get("frp_sha") or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        sha = None
    return {
        "port": num("port", 1, 65535),
        "ws_base": ws_base,
        "tls_base": tls_base,
        "wss_path": wp,
        "frp_ver": fv,
        "frp_sha": sha,
    }


# ------------------------------------------------------------------ hàm thuần: khoá TURN, file cấu hình, tường lửa
def turn_key(token):
    """Khoá bí mật TURN dẫn xuất từ mã FRP — GIỐNG HỆT vnrelay.turn_key / vpsrelay.turn_key."""
    return hashlib.sha256(("cb-turn|" + str(token)).encode()).hexdigest()[:40]


def make_frps_toml(pl, token, log_path, web_user, web_pass):
    """Nội dung frps.toml khớp vpsrelay.bootstrap() + thêm webServer 127.0.0.1:7500 để đọc lưu lượng."""
    if not token or re.search(r"[\r\n\"]", str(token)):
        raise Stop("Mã FRP không hợp lệ.")
    if not web_user or not web_pass or re.search(r"[\r\n\"]", str(web_user) + str(web_pass)):
        raise Stop("Thông tin webServer frps không hợp lệ.")
    ws1, ws99 = int(pl["ws_base"]) + 1, int(pl["ws_base"]) + 99
    tls1, tls99 = int(pl["tls_base"]) + 1, int(pl["tls_base"]) + 99
    lp = str(log_path).replace("\\", "/")
    lines = [
        "bindPort = %d" % int(pl["port"]),
        'auth.method = "token"',
        'auth.token = "%s"' % token,
        "allowPorts = [ { start = %d, end = %d }, { start = %d, end = %d } ]" % (ws1, ws99, tls1, tls99),
        'log.to = "%s"' % lp,
        'log.level = "info"',
        "log.maxDays = 3",
        'webServer.addr = "127.0.0.1"',
        "webServer.port = 7500",
        'webServer.user = "%s"' % web_user,
        'webServer.password = "%s"' % web_pass,
    ]
    return "\n".join(lines) + "\n"


def make_caddyfile(host, ws_base, caddy_data_dir, http_port=80, https_port=443):
    """Caddyfile khớp vpsrelay.bootstrap() + khối chung (admin off, storage file_system, cổng theo conf, không email)."""
    host = str(host or "").strip().lower().rstrip(".")
    if not re.fullmatch(HOST_RX, host) or "." not in host:
        raise Stop("Tên miền Caddy không hợp lệ.")
    ws_base = int(ws_base)
    http_port = int(http_port)
    https_port = int(https_port)
    if not (1 <= http_port <= 65535 and 1 <= https_port <= 65535):
        raise Stop("Cổng HTTP/HTTPS không hợp lệ.")
    data_dir = str(caddy_data_dir).replace("\\", "/")
    data_tok = ('"%s"' % data_dir) if " " in data_dir else data_dir
    site = host if https_port == 443 else "%s:%d" % (host, https_port)
    out = [
        "{",
        "\tadmin off",
        "\tstorage file_system %s" % data_tok,
        "\thttp_port %d" % http_port,
        "\thttps_port %d" % https_port,
        "}",
        "",
        "%s {" % site,
        "\thandle /cb-ok {",
        '\t\trespond "ok" 200',
        "\t}",
    ]
    for n in range(1, 100):
        out.append("\thandle_path /n%d/* {" % n)
        out.append("\t\treverse_proxy 127.0.0.1:%d" % (ws_base + n))
        out.append("\t}")
    out.extend([
        "\thandle {",
        "\t\trespond 404",
        "\t}",
        "}",
    ])
    return "\n".join(out) + "\n"


def firewall_rules(hr_dir, pl, cfg):
    """Danh sách luật tường lửa chiều vào cho HomeRelay. TUYỆT ĐỐI không mở 18001-18099 (ws_base) hay 7500."""
    frps = os.path.join(hr_dir, "frps.exe")
    caddy = os.path.join(hr_dir, "caddy.exe")
    cbturn = os.path.join(hr_dir, "cbturn.exe")
    tls1, tls99 = int(pl["tls_base"]) + 1, int(pl["tls_base"]) + 99
    http_p, https_p = int(cfg["http_port"]), int(cfg["https_port"])
    caddy_ports = str(http_p) if http_p == https_p else "%d,%d" % (http_p, https_p)
    turn_ports = "3478,%d-%d" % (int(cfg["turn_min"]), int(cfg["turn_max"]))
    return [
        (FW_PREFIX + " frps bind", "TCP", str(int(pl["port"])), frps),
        (FW_PREFIX + " frps tls", "TCP", "%d-%d" % (tls1, tls99), frps),
        (FW_PREFIX + " frps udp", "UDP", "%d-%d" % (tls1, tls99), frps),
        (FW_PREFIX + " caddy", "TCP", caddy_ports, caddy),
        (FW_PREFIX + " cbturn", "UDP", turn_ports, cbturn),
    ]


def firewall_block_rules(pl):
    """Luật CHẶN chiều vào (mọi chương trình) cho cổng chỉ dùng trong máy: frps ws 18001-18099 (Caddy nối 127.0.0.1:18000+N) + bảng điều khiển
       frps 7500 — TCP lẫn UDP. Windows Firewall KHÔNG lọc lưu lượng loopback (127.0.0.1) → Caddy → 127.0.0.1:180xx và homerelay đọc
       127.0.0.1:7500 không bị ảnh hưởng. Luật chặn thắng luật cho phép → modem / ai đó lỡ mở cổng thì máy khác vẫn không vào được
       (giống luật DROP trên VPS r1). Tên luật cố định (uninstall gỡ được dù không đọc được dòng id=1)."""
    ports = "%d-%d,7500" % (int(pl["ws_base"]) + 1, int(pl["ws_base"]) + 99)
    return [(FW_PREFIX + " block internal TCP", "TCP", ports), (FW_PREFIX + " block internal UDP", "UDP", ports)]


def firewall_cmds(hr_dir, pl, cfg):
    """Tạo danh sách lệnh netsh (xoá luật cũ rồi thêm lại) để cài tường lửa Windows: 5 luật cho phép + 2 luật chặn cổng nội bộ."""
    cmds = []
    for name, proto, ports, prog in firewall_rules(hr_dir, pl, cfg):
        cmds.append(["netsh", "advfirewall", "firewall", "delete", "rule", "name=" + name])
        cmds.append([
            "netsh", "advfirewall", "firewall", "add", "rule",
            "name=" + name, "dir=in", "action=allow",
            "protocol=" + proto, "localport=" + ports,
            "program=" + prog, "profile=any",
        ])
    for name, proto, ports in firewall_block_rules(pl):
        cmds.append(["netsh", "advfirewall", "firewall", "delete", "rule", "name=" + name])
        if not cfg.get("fw_block", True):        # HOME_FW_BLOCK=0 trong cloudphone.conf → chỉ gỡ, không đặt lại (lối thoát nếu bản Windows nào đó lọc loopback)
            continue
        cmds.append([
            "netsh", "advfirewall", "firewall", "add", "rule",
            "name=" + name, "dir=in", "action=block",
            "protocol=" + proto, "localport=" + ports, "profile=any",
        ])
    return cmds


def firewall_delete_cmds(hr_dir, pl, cfg):
    names = [x[0] for x in firewall_rules(hr_dir, pl, cfg)] + [x[0] for x in firewall_block_rules(pl)]
    return [["netsh", "advfirewall", "firewall", "delete", "rule", "name=" + name] for name in names]


ADMIN_KEYS = ("enabled", "label", "prio", "nodes")   # admin chỉnh trên web (bảng Các trung chuyển) — setup chạy lại KHÔNG ghi đè


def build_upsert_payload(pl, cfg, pub_ip, token, existing=False):
    """Dữ liệu ghi vào dòng cloud_relay id=HOME_RELAY_ID lúc setup. Tạo lần đầu: đủ trường (enabled=False, kind='home', prio=10, nodes=None).
       Dòng ĐÃ có (setup chạy lại, VD chỉ để cập nhật Caddy): chỉ các trường kỹ thuật — giữ nguyên enabled / prio / nodes / label admin đã đặt."""
    d = {
        "enabled": False,
        "kind": "home",
        "label": "Nhà FPT",
        "prio": 10,
        "nodes": None,
        "host": cfg["host"],
        "wss_path": pl["wss_path"],
        "port": int(pl["port"]),
        "ws_base": int(pl["ws_base"]),
        "tls_base": int(pl["tls_base"]),
        "frp_ver": pl["frp_ver"],
        "frp_sha": pl.get("frp_sha"),
        "addr": pub_ip,
        "direct_host": pub_ip,
        "token": token,
        "https_port": None if int(cfg["https_port"]) == 443 else int(cfg["https_port"]),
    }
    if existing:
        for k in ADMIN_KEYS:
            d.pop(k, None)
    return d


def _is_missing_v96(code, err_text):
    if code not in (400, 404, 422):
        return False
    low = str(err_text or "").lower()
    if "pgrst204" in low or "schema cache" in low or "does not exist" in low:
        return True
    for col in ("prio", "kind", "label", "https_port", "nodes", "stat"):
        if col in low and ("column" in low or "could not find" in low):
            return True
    return False


# ------------------------------------------------------------------ Supabase + Cloudflare + HTTP
def sb(c, method, q, body=None, prefer=None):
    """Gọi bảng trên web bằng khoá máy chủ → (mã HTTP, dữ liệu, chuỗi lỗi ngắn)."""
    url, key = (c.get("SUPABASE_URL") or "").rstrip("/"), c.get("SUPABASE_SERVICE_KEY") or ""
    if not url or not key:
        return 0, None, "chưa có SUPABASE_URL / SUPABASE_SERVICE_KEY"
    h = {"apikey": key, "Authorization": "Bearer " + key, "User-Agent": UA, "Content-Type": "application/json"}
    if prefer:
        h["Prefer"] = prefer
    try:
        req = urllib.request.Request(
            url + "/rest/v1/" + q,
            data=None if body is None else json.dumps(body).encode("utf-8"),
            headers=h,
            method=method,
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(raw) if raw.strip() else None), ""
    except urllib.error.HTTPError as e:
        try:
            err_raw = e.read(1 << 16).decode("utf-8", "replace")
        except Exception:
            err_raw = ""
        return e.code, None, (err_brief(err_raw) or "HTTP %s" % e.code)
    except Exception as e:
        return 0, None, type(e).__name__


def err_brief(raw):
    """Lỗi PostgREST → chỉ code · message · hint. BỎ 'details': Postgres chép NGUYÊN dòng vào đó
       ("Failing row contains (…)") — có cả mã FRP lẫn IP nhà."""
    s = str(raw or "")
    try:
        j = json.loads(s)
    except ValueError:
        j = None
    if isinstance(j, dict):
        s = " · ".join(str(j[k]) for k in ("code", "message", "hint") if j.get(k))
    elif "Failing row" in s or '"details"' in s:
        s = ""
    return clean(s)[:400]


def cf(c, method, path, body=None):
    tok = (c.get("CF_DNS_TOKEN") or "").strip()
    api = (c.get("CF_API") or "https://api.cloudflare.com/client/v4").rstrip("/")
    if not tok:
        return None
    try:
        req = urllib.request.Request(
            api + path,
            data=None if body is None else json.dumps(body).encode("utf-8"),
            method=method,
            headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json", "User-Agent": UA},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            j = json.loads(r.read().decode("utf-8", "replace"))
        return j if isinstance(j, dict) else None
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            return {"success": False, "errors": [{"message": "HTTP %s" % e.code}]}
    except Exception:
        return None


def dns_sync(c, host, ip):
    """Nếu có CF_DNS_TOKEN thì cập nhật (PATCH/POST) bản ghi A mây xám TTL 60 cho host → ip. Trả (ok, msg)."""
    if not (c.get("CF_DNS_TOKEN") or "").strip():
        return False, "không có CF_DNS_TOKEN"
    host = str(host or "").strip().lower().rstrip(".")
    if not re.fullmatch(HOST_RX, host) or not is_public_ipv4(ip):
        return False, "host hoặc IP không hợp lệ"
    z = cf(c, "GET", "/zones?per_page=50")
    zones = [x for x in ((z or {}).get("result") or []) if isinstance(x, dict) and x.get("name") and x.get("id")]
    zones.sort(key=lambda x: -len(x["name"]))
    zone = next((x for x in zones if host == x["name"].lower() or host.endswith("." + x["name"].lower())), None)
    if not zone:
        return False, "không tìm thấy vùng DNS trên Cloudflare"
    q = urllib.parse.urlencode({"type": "A", "name": host})
    r = cf(c, "GET", "/zones/%s/dns_records?%s" % (zone["id"], q))
    if not r or not r.get("success"):
        return False, "không đọc được bản ghi DNS"
    recs = [x for x in (r.get("result") or []) if isinstance(x, dict) and str(x.get("name") or "").lower() == host]
    payload = {"type": "A", "name": host, "content": ip, "ttl": 60, "proxied": False}
    if recs:
        rec = recs[0]
        if str(rec.get("content") or "").strip() == ip and rec.get("proxied") is False and _int(rec.get("ttl"), 0) == 60:
            return True, "DNS đã khớp"
        r2 = cf(c, "PATCH", "/zones/%s/dns_records/%s" % (zone["id"], rec["id"]), payload)
        return (True, "đã cập nhật DNS") if (r2 and r2.get("success")) else (False, "PATCH DNS lỗi")
    r2 = cf(c, "POST", "/zones/%s/dns_records" % zone["id"], payload)
    return (True, "đã tạo bản ghi DNS") if (r2 and r2.get("success")) else (False, "POST DNS lỗi")


def http_get(url, t=180, cap=120 << 20, headers=None):
    hdr = {"User-Agent": UA}
    if headers:
        hdr.update(headers)
    try:
        req = urllib.request.Request(url, headers=hdr)
        with urllib.request.urlopen(req, timeout=t) as r:
            data = r.read(cap + 1)
        if 0 < len(data) <= cap:
            return data
    except Exception:
        pass
    if not WIN or headers:
        return None
    tmp = os.path.join(HR, "tai.tmp")
    for cmd in (
        ["curl.exe", "-sSL", "--max-time", str(t), "-A", UA, "-o", tmp, url],
        ["powershell", "-NoProfile", "-NonInteractive", "-Command",
         "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; "
         "$ProgressPreference = 'SilentlyContinue'; "
         "Invoke-WebRequest -UseBasicParsing -TimeoutSec %d -UserAgent '%s' -Uri '%s' -OutFile '%s'"
         % (t, UA, psq(url), psq(tmp))],
    ):
        try:
            os.makedirs(HR, exist_ok=True)
            run2(cmd, t + 30)
            with open(tmp, "rb") as f:
                data = f.read()
            os.remove(tmp)
            if 0 < len(data) <= cap:
                return data
        except Exception:
            pass
    return None


# ------------------------------------------------------------------ dò IP công khai + IP LAN
# IP ghi lên cloud_relay (addr / direct_host → máy chủ có CF_DNS_TOKEN trỏ bản ghi A của h1 theo → Caddy xin chứng chỉ cho h1) CHỈ lấy từ HTTPS
# có kiểm chứng chỉ (1.1.1.1 → 1.0.0.1). KHÔNG lấy từ UPnP: máy nào trong mạng nhà cũng trả lời SSDP được → giả IP → trỏ h1 về máy kẻ gian →
# xin được chứng chỉ thật cho h1 → nhận mã FRP + luồng khách của 14 máy chủ. UPnP chỉ còn để CHẨN ĐOÁN (CGNAT / NAT 2 lớp) — không ghi đi đâu.
CF_TRACE_URLS = ("https://1.1.1.1/cdn-cgi/trace", "https://1.0.0.1/cdn-cgi/trace")
NAT_EVERY = 1800                                     # chẩn đoán NAT (UPnP) trong vòng run: tối đa 1 lần / 30 phút


def upnp_wan_ip(timeout=2.5):
    """CHỈ ĐỂ CHẨN ĐOÁN — hỏi modem qua UPnP SSDP + SOAP GetExternalIPAddress → IPv4 WAN modem tự báo (kể cả IP nội bộ / CGNAT) hoặc None.
       TUYỆT ĐỐI không ghi kết quả này lên cloud_relay / DNS (ai trong mạng nhà cũng trả lời SSDP được)."""
    st_list = (
        "urn:schemas-upnp-org:service:WANIPConnection:1",
        "urn:schemas-upnp-org:service:WANPPPConnection:1",
        "urn:schemas-upnp-org:device:InternetGatewayDevice:1",
    )
    locs = []
    for st in st_list:
        msg = (
            "M-SEARCH * HTTP/1.1\r\n"
            "HOST: 239.255.255.250:1900\r\n"
            'MAN: "ssdp:discover"\r\n'
            "MX: 1\r\n"
            "ST: %s\r\n\r\n" % st
        ).encode("ascii")
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        try:
            s.settimeout(timeout)
            s.sendto(msg, ("239.255.255.250", 1900))
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                try:
                    data, _ = s.recvfrom(4096)
                except OSError:
                    break
                m = re.search(rb"(?im)^location:\s*(\S+)\s*$", data)
                if m:
                    loc = m.group(1).decode("ascii", "replace").strip()
                    if loc not in locs:
                        locs.append(loc)
        except OSError:
            pass
        finally:
            try:
                s.close()
            except OSError:
                pass
        if locs:
            break

    for loc in locs[:4]:
        try:
            with urllib.request.urlopen(urllib.request.Request(loc, headers={"User-Agent": UA}), timeout=timeout) as r:
                xml = r.read(256 << 10).decode("utf-8", "replace")
        except Exception:
            continue
        for srv_type in (
            "urn:schemas-upnp-org:service:WANIPConnection:1",
            "urn:schemas-upnp-org:service:WANIPConnection:2",
            "urn:schemas-upnp-org:service:WANPPPConnection:1",
        ):
            idx = xml.find(srv_type)
            if idx < 0:
                continue
            chunk = xml[idx:idx + 1200]
            m = re.search(r"<controlURL>\s*([^<\s]+)\s*</controlURL>", chunk, re.I)
            if not m:
                continue
            ctrl_url = urllib.parse.urljoin(loc, m.group(1).strip())
            soap = (
                '<?xml version="1.0"?>'
                '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
                's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
                "<s:Body>"
                '<u:GetExternalIPAddress xmlns:u="%s"/>'
                "</s:Body></s:Envelope>" % srv_type
            ).encode("utf-8")
            req = urllib.request.Request(
                ctrl_url,
                data=soap,
                method="POST",
                headers={
                    "Content-Type": 'text/xml; charset="utf-8"',
                    "SOAPAction": '"%s#GetExternalIPAddress"' % srv_type,
                    "User-Agent": UA,
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    body = r.read(16 << 10).decode("utf-8", "replace")
                mip = re.search(r"<NewExternalIPAddress>\s*([0-9.]+)\s*</NewExternalIPAddress>", body, re.I)
                if mip and re.fullmatch(IP4_RX, mip.group(1).strip()):
                    return mip.group(1).strip()
            except Exception:
                continue
    return None


def https_ctx():
    """ssl mặc định (CERT_REQUIRED + check_hostname: nối https://1.1.1.1 thì chứng chỉ phải ghi đúng IP đó trong SAN) + bộ CA Mozilla
       dự phòng của máy (Windows cũ thiếu chứng chỉ gốc — _ssl_ca_extra). Chỉ THÊM nơi tin, không tắt kiểm."""
    ctx = ssl.create_default_context()
    for x in (getattr(ssl, "_cb_extra", None) or ()):
        try:
            ctx.load_verify_locations(cafile=x)
        except Exception:
            pass
    return ctx


def cf_trace_ip(timeout=6, urls=CF_TRACE_URLS):
    """IP công khai của mạng nhà = dòng ip= của https://1.1.1.1/cdn-cgi/trace (hỏng → https://1.0.0.1/cdn-cgi/trace), KIỂM chứng chỉ.
       Cloudflare vốn đã biết IP nhà (bản ghi A của h1 do DDNS nằm trên Cloudflare) → hỏi 1.1.1.1 không đưa IP nhà cho bên thứ ba mới.
       Cả 2 hỏng / trả IP không công khai → None (bên gọi GIỮ IP cũ, không ghi gì)."""
    ctx = https_ctx()
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                txt = r.read(8192).decode("utf-8", "replace")
        except Exception:
            continue
        for ln in txt.splitlines():
            if ln.startswith("ip="):
                ip = ln.split("=", 1)[1].strip()
                if is_public_ipv4(ip):
                    return ip
                break
    return None


def detect_public_ip():
    """IP nhà để GHI lên cloud_relay — CHỈ từ HTTPS có kiểm chứng chỉ (cf_trace_ip). Không bao giờ hỏi UPnP ở đây."""
    return cf_trace_ip()


def nat_diag(pub_ip, wan_ip):
    """Chẩn đoán (không ghi IP đi đâu): so IP ra Internet (HTTPS) với IP WAN modem tự báo qua UPnP → (cảnh báo, lời).
       cảnh báo None = không so được · False = khớp · True = lệch → có thể CGNAT / NAT 2 lớp (mở cổng modem này không đủ)."""
    if not pub_ip:
        return None, "chưa dò được IP qua HTTPS — chưa so được"
    if not wan_ip:
        return None, "modem không trả lời UPnP — không so được (không sao, chỉ là chẩn đoán)"
    if wan_ip == pub_ip:
        return False, "IP WAN modem báo (UPnP) khớp IP ra Internet — mở cổng trên modem này là đủ"
    a = [int(x) for x in wan_ip.split(".")]
    why = ("CGNAT — nhà mạng chưa cấp IP thật cho modem" if a[0] == 100 and 64 <= a[1] <= 127
           else "NAT 2 lớp — modem nằm sau 1 thiết bị NAT khác" if not is_public_ipv4(wan_ip)
           else "NAT 2 lớp / đường ra Internet khác / có máy lạ trả lời UPnP")
    return True, ("IP WAN modem báo (UPnP) KHÁC IP ra Internet → có thể CGNAT / NAT 2 lớp (%s): mở cổng trên modem này sẽ KHÔNG đủ "
                  "— gọi nhà mạng xin IP thật / mở cổng ở thiết bị phía trước" % why)


def detect_lan_ip():
    """Tự dò IP LAN của máy này để in bảng mở cổng modem."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("1.1.1.1", 80))
        ip = s.getsockname()[0]
        if re.fullmatch(IP4_RX, ip):
            return ip
    except OSError:
        pass
    finally:
        try:
            s.close()
        except OSError:
            pass
    return "<IP LAN của máy này>"


# ------------------------------------------------------------------ tải & đối chiếu 3 file thực thi
def hash_file(path, algo="sha256"):
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


# Sổ mã kiểm ghi LÚC TẢI (HR\exe-sha256.json): exe chỉ được dùng lại khi đúng phiên bản + đúng SHA-256 ghi lúc tải và đã đối chiếu với mã kiểm
# chính thức trên GitHub. Không còn tin chuỗi `-v` / `version` (exe giả in gì cũng được). Lệch / thiếu sổ → tải lại + kiểm lại.
PIN_NAME = "exe-sha256.json"


def pin_read(hr_dir):
    try:
        with open(os.path.join(hr_dir, PIN_NAME), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def pin_write(hr_dir, name, ver, sha):
    d = pin_read(hr_dir)
    d[name] = {"ver": str(ver), "sha256": str(sha)}
    p = os.path.join(hr_dir, PIN_NAME)
    with open(p + ".new", "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f)
    os.replace(p + ".new", p)


def pin_clear(hr_dir):
    try:
        os.remove(os.path.join(hr_dir, PIN_NAME))
    except OSError:
        pass


def pinned_ok(hr_dir, name, ver):
    """exe đang có khớp mã kiểm ghi lúc tải (cùng phiên bản) → True. Không có sổ / khác bản / lệch mã / không đọc được → False."""
    rec = pin_read(hr_dir).get(name)
    if not (isinstance(rec, dict) and rec.get("ver") == str(ver) and re.fullmatch(r"[0-9a-f]{64}", str(rec.get("sha256") or ""))):
        return False
    exe_p = os.path.join(hr_dir, name)
    try:
        return os.path.isfile(exe_p) and hash_file(exe_p, "sha256") == rec["sha256"]
    except OSError:
        return False


def ensure_frps(ver, hr_dir=None):
    hr_dir = hr_dir or HR
    exe_p = os.path.join(hr_dir, "frps.exe")
    if pinned_ok(hr_dir, "frps.exe", ver):
        return exe_p
    data = http_get(FRP_URL.format(v=ver))
    if not data:
        raise Stop("Chưa tải được frp %s từ GitHub." % ver)
    sums = (http_get(FRP_SUMS.format(v=ver), 60, 1 << 20) or b"").decode("utf-8", "replace").lower()
    got = hashlib.sha256(data).hexdigest()
    if not re.search(r"(?m)^%s\s+\*?frp_%s_windows_amd64\.zip\s*$" % (got, re.escape(ver)), sums):
        raise Stop("Mã kiểm SHA-256 của frp %s không khớp — KHÔNG cài." % ver)
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        name = next(x for x in z.namelist() if x.replace("\\", "/").split("/")[-1].lower() == "frps.exe")
        exe = z.read(name)
    except Exception:
        raise Stop("Tệp zip frp %s bị hỏng hoặc thiếu frps.exe." % ver)
    os.makedirs(hr_dir, exist_ok=True)
    with open(exe_p + ".new", "wb") as f:
        f.write(exe)
    os.replace(exe_p + ".new", exe_p)
    pin_write(hr_dir, "frps.exe", ver, hashlib.sha256(exe).hexdigest())
    return exe_p


def ensure_caddy(ver=CADDY_VER, hr_dir=None):
    hr_dir = hr_dir or HR
    exe_p = os.path.join(hr_dir, "caddy.exe")
    if pinned_ok(hr_dir, "caddy.exe", ver):
        return exe_p
    data = http_get(CADDY_URL.format(v=ver))
    if not data:
        raise Stop("Chưa tải được Caddy %s từ GitHub." % ver)
    sums = (http_get(CADDY_SUMS.format(v=ver), 60, 1 << 20) or b"").decode("utf-8", "replace").lower()
    got = hashlib.sha512(data).hexdigest()
    if not re.search(r"(?m)^%s\s+\*?caddy_%s_windows_amd64\.zip\s*$" % (got, re.escape(ver)), sums):
        raise Stop("Mã kiểm SHA-512 của Caddy %s không khớp — KHÔNG cài." % ver)
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        name = next(x for x in z.namelist() if x.replace("\\", "/").split("/")[-1].lower() == "caddy.exe")
        exe = z.read(name)
    except Exception:
        raise Stop("Tệp zip Caddy %s bị hỏng hoặc thiếu caddy.exe." % ver)
    os.makedirs(hr_dir, exist_ok=True)
    with open(exe_p + ".new", "wb") as f:
        f.write(exe)
    os.replace(exe_p + ".new", exe_p)
    pin_write(hr_dir, "caddy.exe", ver, hashlib.sha256(exe).hexdigest())
    return exe_p


def _norm_repo_raw(v):
    s = str(v or "").strip().rstrip("/")
    return s if REPO_RAW_RX.fullmatch(s) else REPO_RAW_MAIN


def ensure_cbturn(c=None, hr_dir=None, local_cands=None):
    c = c or {}
    hr_dir = hr_dir or HR
    exe_p = os.path.join(hr_dir, "cbturn.exe")
    if os.path.isfile(exe_p) and hash_file(exe_p, "sha256") == CBTURN_SHA256:
        return exe_p
    cands = list(local_cands or [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "cbturn.exe"),
        os.path.join(B, "cbturn.exe"),
        os.path.join(B, "windows", "cbturn.exe"),
    ])
    for src in cands:
        if src and os.path.isfile(src) and os.path.abspath(src) != os.path.abspath(exe_p):
            if hash_file(src, "sha256") == CBTURN_SHA256:
                os.makedirs(hr_dir, exist_ok=True)
                shutil.copy2(src, exe_p + ".new")
                os.replace(exe_p + ".new", exe_p)
                return exe_p
    raw_base = _norm_repo_raw(c.get("REPO_RAW")) + "/windows/"
    for url, hdr in (
        (REPO_API_WIN + "cbturn.exe", {"Accept": "application/vnd.github.raw", "User-Agent": UA}),
        (raw_base + "cbturn.exe?t=%d" % int(time.time()), {"User-Agent": UA, "Cache-Control": "no-cache"}),
    ):
        data = http_get(url, 120, 40 << 20, headers=hdr)
        if data and hashlib.sha256(data).hexdigest() == CBTURN_SHA256:
            os.makedirs(hr_dir, exist_ok=True)
            with open(exe_p + ".new", "wb") as f:
                f.write(data)
            os.replace(exe_p + ".new", exe_p)
            return exe_p
    raise Stop("Không tìm thấy / tải được cbturn.exe đúng mã kiểm SHA-256 (%s…)." % CBTURN_SHA256[:12])


# ------------------------------------------------------------------ trạng thái cục bộ, quyền file, tác vụ Windows
def state_read():
    try:
        with open(STATE_F, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def state_write(d):
    try:
        os.makedirs(LOGS, exist_ok=True)
        with open(STATE_F + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(STATE_F + ".tmp", STATE_F)
    except OSError:
        pass


def lock_secret_acl(path):
    """icacls: chỉ cho SYSTEM + Administrators đọc/ghi (dùng SID chuẩn mọi ngôn ngữ Windows)."""
    if not WIN:
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        return True
    rc, _ = run2(["icacls", path, "/inheritance:r", "/grant:r", "*S-1-5-18:(R,W)", "*S-1-5-32-544:(F)"], 30)
    if rc != 0:
        rc, _ = run2(["icacls", path, "/inheritance:r", "/grant:r", "SYSTEM:(R,W)", "Administrators:(F)"], 30)
    return rc == 0


SID_SYSTEM, SID_ADMINS, SID_USERS, SID_AUTH, SID_ALL = "*S-1-5-18", "*S-1-5-32-544", "*S-1-5-32-545", "*S-1-5-11", "*S-1-1-0"


def acl_dir_cmds(hr_dir, data_dir):
    """Lệnh icacls khoá thư mục HomeRelay. C:\\blue thừa hưởng 'Authenticated Users: sửa' từ C:\\ → người dùng thường thay được frps / caddy / cbturn
       (chạy bằng SYSTEM) và đọc được khoá riêng TLS. Sau khi khoá:
         HR          : chủ = Administrators · bỏ thừa kế · SYSTEM + Administrators toàn quyền · Users chỉ đọc + chạy (check chạy thường vẫn xem được)
         caddy-data  : (khoá riêng TLS của Caddy) CHỈ SYSTEM + Administrators.
       SID chuẩn (mọi ngôn ngữ Windows). KHÔNG dùng /T với /inheritance:r (file con mất hết quyền) — Windows tự lan quyền thừa kế xuống file con;
       frps.toml / turn.secret giữ quyền riêng của lock_secret_acl."""
    return [
        ["icacls", hr_dir, "/setowner", SID_ADMINS, "/T", "/C", "/Q"],
        ["icacls", hr_dir, "/inheritance:r", "/grant:r", SID_SYSTEM + ":(OI)(CI)F", SID_ADMINS + ":(OI)(CI)F", SID_USERS + ":(OI)(CI)RX"],
        ["icacls", hr_dir, "/remove:g", SID_AUTH, SID_ALL],
        ["icacls", data_dir, "/inheritance:r", "/grant:r", SID_SYSTEM + ":(OI)(CI)F", SID_ADMINS + ":(OI)(CI)F"],
        ["icacls", data_dir, "/remove:g", SID_USERS, SID_AUTH, SID_ALL],
    ]


def lock_dir_acl(hr_dir=None, data_dir=None):
    """Chạy acl_dir_cmds (chỉ Windows). → True khi 2 lệnh khoá chính (/inheritance:r + /grant:r) thành công; /setowner, /remove: bỏ qua mã lỗi."""
    if not WIN:
        return True
    hr_dir = hr_dir or HR
    data_dir = data_dir or os.path.join(hr_dir, "caddy-data")
    ok = True
    for cmd in acl_dir_cmds(hr_dir, data_dir):
        rc, _ = run2(cmd, 120)
        if "/inheritance:r" in cmd and rc != 0:
            ok = False
    return ok


def hr_locked_before(hr_dir=None):
    """Thư mục HR đã được setup khoá từ trước (chủ = Administrators / SYSTEM)? Chưa có / chủ là người dùng thường (tạo sẵn trước khi khoá →
       có thể cài sẵn exe + sổ mã kiểm giả) → False → setup bỏ sổ mã kiểm, tải lại + kiểm lại mọi exe. Không phải Windows → True."""
    if not WIN:
        return True
    hr_dir = hr_dir or HR
    if not os.path.isdir(hr_dir):
        return False
    rc, out = ps("(Get-Acl -LiteralPath '%s').GetOwner([System.Security.Principal.SecurityIdentifier]).Value" % psq(hr_dir), 30)
    return rc == 0 and (out or "").strip() in ("S-1-5-32-544", "S-1-5-18")


def task_exists():
    return run2(["schtasks", "/Query", "/TN", TASK], 30)[0] == 0


def _pythonw_exe():
    exe = sys.executable or "python.exe"
    if exe.lower().endswith("python.exe"):
        pw = exe[:-10] + "pythonw.exe"
        if os.path.isfile(pw):
            return pw
    return exe


def task_create(script_path=None):
    sp = script_path or os.path.join(B, "homerelay.py")
    pyw = _pythonw_exe()
    scr = (
        "$a = New-ScheduledTaskAction -Execute '%s' -Argument '\"%s\" run' -WorkingDirectory '%s'; "
        "$t = New-ScheduledTaskTrigger -AtStartup; "
        "$p = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest; "
        "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries "
        "-StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) "
        "-ExecutionTimeLimit ([TimeSpan]::Zero); "
        "Register-ScheduledTask -TaskName '%s' -Action $a -Trigger $t -Principal $p -Settings $s -Force | Out-Null"
        % (psq(pyw), psq(sp), psq(B), TASK)
    )
    ps(scr, 90)
    if task_exists():
        return True
    run2([
        "schtasks", "/Create", "/TN", TASK, "/SC", "ONSTART", "/RU", "SYSTEM", "/RL", "HIGHEST",
        "/TR", '"%s" "%s" run' % (pyw, sp), "/F",
    ], 60)
    return task_exists()


def task_delete():
    run2(["schtasks", "/End", "/TN", TASK], 30)
    run2(["schtasks", "/Delete", "/TN", TASK, "/F"], 30)


def own_exes(hr_dir=None):
    hr_dir = hr_dir or HR
    return [os.path.join(hr_dir, x) for x in ("frps.exe", "caddy.exe", "cbturn.exe")]


def stop_own_exes(hr_dir=None):
    """Dừng frps / caddy / cbturn CỦA homerelay còn sót (tác vụ bị /End, python chết ngang → con mồ côi giữ cổng, cbturn giữ IP cũ).
       Chỉ tiến trình có đường dẫn exe ĐÚNG HỆT HR\\frps.exe / caddy.exe / cbturn.exe (như vnrelay.frpc_stop) — không đụng tiến trình khác."""
    if not WIN:
        return
    want = ", ".join("'%s'" % psq(p) for p in own_exes(hr_dir))
    ps("$w = @(%s); Get-CimInstance Win32_Process -Filter \"Name='frps.exe' OR Name='caddy.exe' OR Name='cbturn.exe'\" | "
       "Where-Object { $_.ExecutablePath -and ($w -contains $_.ExecutablePath) } | "
       "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" % want, 60)


def task_restart():
    """Sau setup: bật (lại) tác vụ để frps / Caddy / cbturn chạy NGAY với cấu hình mới — không phải chờ khởi động lại máy."""
    run2(["schtasks", "/End", "/TN", TASK], 30)
    stop_own_exes()
    return run2(["schtasks", "/Run", "/TN", TASK], 30)[0] == 0


def modem_table(pl, cfg, lan_ip):
    tls1, tls99 = int(pl["tls_base"]) + 1, int(pl["tls_base"]) + 99
    rows = [
        ("frps (kết nối máy chủ)", "TCP", str(int(pl["port"]))),
        ("Caddy HTTP (xin chứng chỉ)", "TCP", str(int(cfg["http_port"]))),
        ("Caddy HTTPS (web khách)", "TCP", str(int(cfg["https_port"]))),
        ("frps direct + UDP", "TCP+UDP", "%d-%d" % (tls1, tls99)),
        ("cbturn (STUN/TURN)", "UDP", "3478"),
        ("cbturn (dải relay UDP)", "UDP", "%d-%d" % (int(cfg["turn_min"]), int(cfg["turn_max"]))),
    ]
    out = [
        "",
        "=== BẢNG MỞ CỔNG MODEM (Port Forwarding → IP LAN %s) ===" % lan_ip,
    ]
    for desc, proto, ports in rows:
        out.append("  %-8s %-14s → %s   (%s)" % (proto, ports, lan_ip, desc))
    out.append("  * KHÔNG mở cổng %d-%d hay 7500 ra ngoài." % (int(pl["ws_base"]) + 1, int(pl["ws_base"]) + 99))
    out.append("  * Nhớ đặt DHCP Reservation (gán cố định IP LAN %s cho máy này trong modem)." % lan_ip)
    return "\n".join(out)


# ------------------------------------------------------------------ kiểm tra sức khoẻ + STUN + frps serverinfo
def stun_probe(host="127.0.0.1", port=3478, timeout=1.5, tries=2):
    host = str(host or "").strip()
    if not host:
        return None
    try:
        ip = socket.getaddrinfo(host, int(port), socket.AF_INET, socket.SOCK_DGRAM)[0][4][0]
    except (OSError, IndexError, ValueError):
        return None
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
            try:
                s.close()
            except OSError:
                pass
    return None


def tcp_open(host, port, timeout=3.0):
    try:
        with socket.create_connection((str(host), int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def check_caddy_local(host, https_port=443, timeout=6.0):
    """TLS tới 127.0.0.1:https_port với SNI = host, GET /cb-ok → (ok_bool, cert_days_or_None)."""
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection(("127.0.0.1", int(https_port)), timeout=timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as s:
                cert = s.getpeercert() or {}
                cert_days = None
                na = cert.get("notAfter")
                if na:
                    try:
                        exp = ssl.cert_time_to_seconds(na)
                        cert_days = round((exp - time.time()) / 86400.0, 1)
                    except Exception:
                        pass
                req = ("GET /cb-ok HTTP/1.1\r\nHost: %s\r\nUser-Agent: %s\r\nConnection: close\r\n\r\n" % (host, UA)).encode("ascii")
                s.sendall(req)
                buf = b""
                while len(buf) < 4096:
                    ch = s.recv(1024)
                    if not ch:
                        break
                    buf += ch
        hdr, _, body = buf.partition(b"\r\n\r\n")
        ok = hdr.startswith((b"HTTP/1.1 200", b"HTTP/1.0 200")) and body.lstrip().startswith(b"ok")
        return ok, cert_days
    except Exception:
        return False, None


def frps_gb_day(st, now=None):
    """Đọc /api/serverinfo từ frps webServer (127.0.0.1:7500) để ước tính GB trong ngày (nếu có)."""
    user, pw = st.get("ws_user"), st.get("ws_pass")
    if not user or not pw:
        return None
    try:
        auth = base64.b64encode(("%s:%s" % (user, pw)).encode("utf-8")).decode("ascii")
        req = urllib.request.Request(
            "http://127.0.0.1:7500/api/serverinfo",
            headers={"Authorization": "Basic " + auth, "User-Agent": UA},
        )
        with urllib.request.urlopen(req, timeout=4) as r:
            j = json.loads(r.read(65536).decode("utf-8", "replace"))
        if not isinstance(j, dict):
            return None
        total = float(j.get("totalTrafficIn") or 0) + float(j.get("totalTrafficOut") or 0)
        now = float(now or time.time())
        day = time.strftime("%Y-%m-%d", time.gmtime(now + 7 * 3600))
        prev_day = st.get("bw_day")
        base = float(st.get("bw_base") or 0)
        if prev_day != day or total < base:
            st["bw_day"] = day
            st["bw_base"] = total
            base = total
        return round(max(0.0, (total - base) / (1024.0 ** 3)), 2)
    except Exception:
        return None


def make_stat(now, frps_ok, caddy_ok, turn_ok, cert_days, ip_changed_t, gb_day, nat_warn=None):
    """Tạo đối tượng stat gửi lên cloud_relay.stat — TUYỆT ĐỐI KHÔNG chứa IP hay bí mật.
       nat_warn: True = IP WAN modem (UPnP) lệch IP ra Internet (có thể CGNAT / NAT 2 lớp) · False = khớp · None = không so được."""
    return {
        "t": int(now),
        "ok": bool(frps_ok and caddy_ok and turn_ok),
        "frps": bool(frps_ok),
        "caddy": bool(caddy_ok),
        "turn": bool(turn_ok),
        "cert_days": cert_days,
        "ip_changed_t": int(ip_changed_t) if ip_changed_t else None,
        "gb_day": gb_day,
        "nat_warn": nat_warn if nat_warn in (True, False) else None,
        "ver": HOMERELAY_VER,
    }


# ------------------------------------------------------------------ vòng quản lý tiến trình con & đồng bộ IP
class ChildProc:
    def __init__(self, name, cmd, cwd):
        self.name = name
        self.cmd = list(cmd)
        self.cwd = cwd
        self.proc = None
        self.started_at = 0.0
        self.backoff = 5.0
        self.next_try = 0.0

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self, now=None):
        now = time.monotonic() if now is None else now
        self.proc = subprocess.Popen(
            self.cmd, cwd=self.cwd,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=NW,
        )
        self.started_at = now
        self.next_try = 0.0
        return self.proc

    def stop(self):
        p = self.proc
        self.proc = None
        if p is None or p.poll() is not None:
            return
        try:
            p.terminate()
            p.wait(timeout=8)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass

    def tick(self, now=None):
        """Giữ tiến trình con chạy: thoát thì nghỉ 5 s, tăng dần tối đa 60 s."""
        now = time.monotonic() if now is None else now
        if self.alive():
            if now - self.started_at >= 60.0:
                self.backoff = 5.0
            return False
        if self.proc is not None:
            # vừa thoát
            self.proc = None
            self.next_try = now + self.backoff
            log_line("%s đã thoát — sẽ bật lại sau %.0f giây" % (self.name, self.backoff))
            self.backoff = min(60.0, self.backoff * 2.0)
            return False
        if now >= self.next_try:
            try:
                self.start(now)
                log_line("đã bật %s (PID %s)" % (self.name, getattr(self.proc, "pid", "?")))
                return True
            except Exception as e:
                self.next_try = now + self.backoff
                log_line("không bật được %s (%s) — thử lại sau %.0f giây" % (self.name, type(e).__name__, self.backoff))
                self.backoff = min(60.0, self.backoff * 2.0)
        return False


def cbturn_cmd(hr_dir, pub_ip, cfg):
    return [
        os.path.join(hr_dir, "cbturn.exe"),
        "-listen", "0.0.0.0:3478",
        "-public-ip", str(pub_ip),
        "-secret-file", os.path.join(hr_dir, "turn.secret"),
        "-realm", "cloudblue",
        "-min-port", str(int(cfg["turn_min"])),
        "-max-port", str(int(cfg["turn_max"])),
        "-log", os.path.join(hr_dir, "cbturn.log"),
    ]


def ip_sync_step(c, cfg, st, last_ip, restart_cbturn_fn=None, now=None):
    """Bước 60 s: kiểm IP công khai (CHỈ HTTPS có kiểm chứng chỉ); nếu khác lần trước hoặc khác addr trên DB → PATCH + bật lại cbturn + DNS
       (nếu có token). HTTPS hỏng → giữ IP cũ, không ghi gì."""
    now = int(now or time.time())
    cur_ip = detect_public_ip()
    if not cur_ip or not is_public_ipv4(cur_ip):
        return last_ip, False
    row_addr = None
    code, rows, _ = sb(c, "GET", "cloud_relay?id=eq.%d&select=addr" % int(cfg["id"]))
    if code == 200 and isinstance(rows, list) and rows:
        row_addr = str(rows[0].get("addr") or "").strip()
    changed = (cur_ip != last_ip) or (row_addr is not None and cur_ip != row_addr)
    if not changed:
        return cur_ip, False
    code_p, _, err_p = sb(
        c, "PATCH", "cloud_relay?id=eq.%d" % int(cfg["id"]),
        {"addr": cur_ip, "direct_host": cur_ip}, prefer="return=minimal",
    )
    if code_p not in (200, 204):
        log_line("IP nhà đổi (%s) nhưng chưa cập nhật được Supabase (HTTP %s: %s)" % (mask_ip(cur_ip), code_p, err_p[:80]))
        return last_ip, False
    if restart_cbturn_fn:
        restart_cbturn_fn(cur_ip)
    if cfg.get("cf_token"):
        ok_d, msg_d = dns_sync(c, cfg["host"], cur_ip)
        log_line("IP nhà đổi → %s · DNS: %s (%s)" % (mask_ip(cur_ip), "OK" if ok_d else "lỗi", msg_d))
    else:
        log_line("IP nhà đổi → %s (chưa có CF_DNS_TOKEN — máy chủ có token sẽ tự cập nhật DNS)" % mask_ip(cur_ip))
    st["ip_changed_t"] = now
    st["last_ip_masked"] = mask_ip(cur_ip)
    st["nat_t"] = 0                      # IP vừa đổi → lượt tự kiểm sau chẩn đoán NAT lại ngay
    state_write(st)
    return cur_ip, True


def health_step(c, cfg, pl, st, now=None, pub_ip=None):
    """Bước 5 phút: tự kiểm frps / caddy / turn → ghi homerelay.json + PATCH cloud_relay.stat (không chứa IP).
       pub_ip (IP HTTPS đang dùng) có → chẩn đoán NAT qua UPnP tối đa 1 lần / 30 phút (chỉ ghi cờ nat_warn, không ghi IP)."""
    now = int(now or time.time())
    frps_ok = tcp_open("127.0.0.1", pl["port"])
    caddy_ok, cert_days = check_caddy_local(cfg["host"], cfg["https_port"])
    turn_ok = stun_probe("127.0.0.1", 3478) is not None
    gb_day = frps_gb_day(st, now)
    if pub_ip and not (0 <= now - _int(st.get("nat_t"), 0) < NAT_EVERY):
        st["nat_warn"] = nat_diag(pub_ip, upnp_wan_ip())[0]
        st["nat_t"] = now
    stat = make_stat(now, frps_ok, caddy_ok, turn_ok, cert_days, st.get("ip_changed_t"), gb_day, st.get("nat_warn"))
    st["stat"] = stat
    state_write(st)
    sb(c, "PATCH", "cloud_relay?id=eq.%d" % int(cfg["id"]), {"stat": stat}, prefer="return=minimal")
    return stat


# ------------------------------------------------------------------ khoá 1 tiến trình cho `run`
def _pid_alive(pid):
    if not pid or pid <= 0:
        return False
    if WIN:
        rc, out = run2(["tasklist", "/FI", "PID eq %d" % pid, "/NH"], 15)
        return rc == 0 and str(pid) in (out or "")
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def acquire_lock():
    os.makedirs(LOGS, exist_ok=True)
    if os.path.isfile(LOCK_F):
        try:
            old = int(open(LOCK_F, encoding="utf-8").read().strip() or "0")
        except Exception:
            old = 0
        if old and old != os.getpid() and _pid_alive(old):
            return False
    try:
        with open(LOCK_F, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
        return True
    except OSError:
        return False


def release_lock():
    try:
        if os.path.isfile(LOCK_F):
            cur = int(open(LOCK_F, encoding="utf-8").read().strip() or "0")
            if cur == os.getpid():
                os.remove(LOCK_F)
    except Exception:
        pass


# ------------------------------------------------------------------ các lệnh chính
def cmd_setup(c=None, force=False):
    c = conf() if c is None else c
    guard_write(c, force=force)
    if WIN and not is_admin():
        raise Stop("Lệnh setup cần chạy bằng PowerShell (Admin).")
    cfg = cfg_of(c)

    code1, rows1, err1 = sb(c, "GET", "cloud_relay?id=eq.1&select=*")
    if code1 != 200 or not isinstance(rows1, list) or not rows1:
        raise Stop("Không đọc được dòng id=1 trên cloud_relay (HTTP %s: %s)." % (code1, err1[:120]))
    pl = plan_from_r1(rows1[0])

    code2, rows2, err2 = sb(c, "GET", "cloud_relay?id=eq.%d&select=*" % cfg["id"])
    if code2 != 200 or not isinstance(rows2, list):
        raise Stop("Không đọc được dòng id=%d trên cloud_relay (HTTP %s: %s)." % (cfg["id"], code2, err2[:120]))
    existing = rows2[0] if rows2 else None
    token = str((existing or {}).get("token") or "").strip() or secrets.token_urlsafe(32)
    tkey = turn_key(token)
    sec_mask = [token, tkey, c.get("SUPABASE_SERVICE_KEY") or "", cfg["cf_token"]]

    say("   Khoá quyền thư mục %s (chỉ SYSTEM + Administrators sửa · Users chỉ đọc · caddy-data chỉ SYSTEM + Administrators)…" % HR)
    trust_pins = hr_locked_before(HR)    # khoá TRƯỚC khi tải; thư mục chưa từng khoá (lần đầu / ai đó tạo sẵn) → không tin sổ mã kiểm cũ
    caddy_data = os.path.join(HR, "caddy-data")
    os.makedirs(caddy_data, exist_ok=True)
    if not lock_dir_acl(HR, caddy_data):
        say("   ⚠ chưa khoá được quyền thư mục (icacls lỗi) — vẫn cài tiếp; chạy lại setup bằng PowerShell (Admin)")
    if not trust_pins:
        pin_clear(HR)

    say("1/7 Tải và kiểm tra frps %s…" % pl["frp_ver"])
    ensure_frps(pl["frp_ver"], HR)
    say("2/7 Tải và kiểm tra Caddy %s…" % CADDY_VER)
    caddy_exe = ensure_caddy(CADDY_VER, HR)
    say("3/7 Kiểm tra cbturn.exe (SHA-256)…")
    ensure_cbturn(c, HR)

    say("4/7 Ghi frps.toml, Caddyfile, turn.secret…")

    st = state_read()
    ws_user = st.get("ws_user") or "cb"
    ws_pass = st.get("ws_pass") or secrets.token_urlsafe(18)
    st["ws_user"], st["ws_pass"] = ws_user, ws_pass
    state_write(st)

    frps_toml = os.path.join(HR, "frps.toml")
    with open(frps_toml + ".new", "w", encoding="utf-8", newline="\n") as f:
        f.write(make_frps_toml(pl, token, os.path.join(HR, "frps.log"), ws_user, ws_pass))
    os.replace(frps_toml + ".new", frps_toml)
    lock_secret_acl(frps_toml)

    caddyfile = os.path.join(HR, "Caddyfile")
    with open(caddyfile + ".new", "w", encoding="utf-8", newline="\n") as f:
        f.write(make_caddyfile(cfg["host"], pl["ws_base"], caddy_data, cfg["http_port"], cfg["https_port"]))
    os.replace(caddyfile + ".new", caddyfile)
    rc_v, out_v = run2([caddy_exe, "validate", "--config", caddyfile, "--adapter", "caddyfile"], 30)
    if rc_v != 0:
        raise Stop("Caddyfile không hợp lệ: " + clean(out_v, sec_mask)[:200])

    secret_f = os.path.join(HR, "turn.secret")
    with open(secret_f + ".new", "w", encoding="utf-8", newline="\n") as f:
        f.write(tkey + "\n")
    os.replace(secret_f + ".new", secret_f)
    lock_secret_acl(secret_f)

    say("5/7 Cấu hình tường lửa Windows…")
    for cmd in firewall_cmds(HR, pl, cfg):
        run2(cmd, 30)

    say("6/7 Tạo tác vụ Windows %s (SYSTEM · AtStartup)…" % TASK)
    if not task_create():
        raise Stop("Không tạo được tác vụ %s (Task Scheduler)." % TASK)

    say("7/7 Dò IP nhà và ghi dòng cloud_relay id=%d (%s)…" % (
        cfg["id"], "đã có — chỉ cập nhật trường kỹ thuật" if existing else "tạo mới, enabled=false"))
    pub_ip = detect_public_ip()
    if not pub_ip:
        raise Stop("Không dò được IP công khai của mạng nhà qua HTTPS (https://1.1.1.1 và https://1.0.0.1 /cdn-cgi/trace đều thất bại) — chưa ghi gì.")
    nat_w, nat_msg = nat_diag(pub_ip, upnp_wan_ip())
    say("   %s NAT: %s" % ("⚠" if nat_w else "·", nat_msg))
    payload = build_upsert_payload(pl, cfg, pub_ip, token, existing=bool(existing))
    if existing:                         # chạy lại: chỉ trường kỹ thuật — Bật / ưu tiên / máy chủ áp dụng / tên admin đặt trên web giữ nguyên
        code_w, _, err_w = sb(c, "PATCH", "cloud_relay?id=eq.%d" % cfg["id"], payload, prefer="return=minimal")
    else:
        code_w, _, err_w = sb(c, "POST", "cloud_relay", dict(payload, id=cfg["id"]), prefer="return=minimal")
    if _is_missing_v96(code_w, err_w):
        raise Stop("Bảng cloud_relay thiếu cột mới — chạy SQL v96 trước.")
    if code_w not in (200, 201, 204):
        raise Stop("Không ghi được dòng id=%d lên cloud_relay (HTTP %s: %s)." % (cfg["id"], code_w, clean(err_w, sec_mask)[:160]))

    if cfg["cf_token"]:
        ok_d, msg_d = dns_sync(c, cfg["host"], pub_ip)
        say("   DNS %s: %s (%s)" % (cfg["host"], "OK" if ok_d else "lỗi", msg_d))

    if WIN:
        ok_t = task_restart()
        say("   Tác vụ %s: %s" % (TASK, "đã bật — frps / Caddy / cbturn chạy nền với cấu hình mới" if ok_t
                                  else "chưa bật được — khởi động lại máy hoặc chạy: schtasks /Run /TN " + TASK))
    on_txt = ("đang TẮT cho tới khi chạy `on` / bật trên web" if not existing
              else "giữ nguyên Bật/Tắt · ưu tiên · máy chủ áp dụng như trên web (%s)" % ("đang BẬT" if existing.get("enabled") else "đang TẮT"))
    say("✓ Cài đặt trung chuyển nhà hoàn tất (host=%s · id=%d · IP=%s · %s)." % (cfg["host"], cfg["id"], mask_ip(pub_ip), on_txt))
    say(modem_table(pl, cfg, detect_lan_ip()))
    return 0


def cmd_run(c=None, force=False, once=False):
    reload_conf = c is None      # chạy thật (tác vụ) → đọc lại cloudphone.conf mỗi vòng: HOME_RELAY=0 có tác dụng không cần bật lại tác vụ
    c = conf() if c is None else c
    guard_write(c, force=force)
    cfg0 = cfg_of(c)
    if not acquire_lock():
        raise Stop("homerelay.py run đang chạy ở tiến trình khác.")
    children = {}
    try:
        st = state_read()
        last_ip = None
        last_ip_t = 0.0
        last_hp_t = 0.0
        pl = None
        cur = {"cfg": cfg0, "swept": False}

        def stop_all():
            for ch in children.values():
                ch.stop()
            children.clear()

        def restart_cbturn(new_ip):
            ch = children.get("cbturn")
            if ch:
                ch.stop()
            children["cbturn"] = ChildProc("cbturn", cbturn_cmd(HR, new_ip, cur["cfg"]), HR)
            children["cbturn"].tick()            # bật ngay; lỗi → ChildProc tự thử lại có nghỉ (không làm sập vòng)

        while True:
            cur_c = (conf() or c) if reload_conf else c
            try:
                cfg = cfg_of(cur_c)
            except Stop:
                cfg = cfg0                       # conf vừa sửa sai → giữ cấu hình lúc bật, không tắt ngang dịch vụ
            cur["cfg"] = cfg
            if cfg["off"]:
                if children:
                    log_line("HOME_RELAY=0 — dừng các tiến trình con và ngủ 60 giây")
                    stop_all()
                if once:
                    return 0
                time.sleep(60)
                continue

            if pl is None:
                code1, rows1, _ = sb(cur_c, "GET", "cloud_relay?id=eq.1&select=*")
                if code1 == 200 and isinstance(rows1, list) and rows1:
                    pl = plan_from_r1(rows1[0])
                else:
                    pl = dict(DEF, frp_ver="0.0.0", frp_sha=None)

            now_m = time.monotonic()
            if not last_ip:
                last_ip = detect_public_ip()
            if not children and last_ip:
                if not cur["swept"]:
                    stop_own_exes()              # con mồ côi của lần chạy trước (giữ cổng 7000/443/3478) → dọn trước khi bật
                    cur["swept"] = True
                children["frps"] = ChildProc("frps", [os.path.join(HR, "frps.exe"), "-c", os.path.join(HR, "frps.toml")], HR)
                children["caddy"] = ChildProc("caddy", [os.path.join(HR, "caddy.exe"), "run", "--config", os.path.join(HR, "Caddyfile"), "--adapter", "caddyfile"], HR)
                children["cbturn"] = ChildProc("cbturn", cbturn_cmd(HR, last_ip, cfg), HR)

            for ch in list(children.values()):
                ch.tick(now_m)

            if now_m - last_ip_t >= 60.0 or last_ip_t == 0.0:
                last_ip_t = now_m
                last_ip, _ = ip_sync_step(cur_c, cfg, st, last_ip, restart_cbturn_fn=restart_cbturn)

            if now_m - last_hp_t >= 300.0 or last_hp_t == 0.0:
                last_hp_t = now_m
                health_step(cur_c, cfg, pl, st, pub_ip=last_ip)

            if once:
                return 0
            time.sleep(5)
    except KeyboardInterrupt:
        log_line("nhận tín hiệu dừng — tắt các tiến trình con")
        return 0
    finally:
        for ch in children.values():
            ch.stop()
        release_lock()


def cmd_check(c=None):
    c = conf() if c is None else c
    cfg = cfg_of(c)
    say("=== KIỂM TRA TRUNG CHUYỂN NHÀ (%s · id=%d) ===" % (cfg["host"], cfg["id"]))

    code1, rows1, _ = sb(c, "GET", "cloud_relay?id=eq.1&select=*")
    pl = plan_from_r1(rows1[0]) if (code1 == 200 and isinstance(rows1, list) and rows1) else dict(DEF, frp_ver="?", frp_sha=None)

    frps_ok = tcp_open("127.0.0.1", pl["port"])
    caddy_ok, cert_days = check_caddy_local(cfg["host"], cfg["https_port"])
    turn_ms = stun_probe("127.0.0.1", 3478)
    say("  frps (TCP %d):   %s" % (pl["port"], "OK" if frps_ok else "CHƯA NGHE"))
    say("  caddy (TLS %d):  %s%s" % (
        cfg["https_port"],
        "OK" if caddy_ok else "CHƯA THÔNG",
        (" · chứng chỉ còn %.0f ngày" % cert_days) if cert_days is not None else "",
    ))
    say("  cbturn (UDP 3478): %s" % (("OK (%.0f ms)" % turn_ms) if turn_ms is not None else "CHƯA TRẢ LỜI"))

    pub_ip = detect_public_ip()
    try:
        dns_ips = sorted({x[4][0] for x in socket.getaddrinfo(cfg["host"], None, socket.AF_INET)})
    except OSError:
        dns_ips = []
    dns_match = bool(pub_ip and pub_ip in dns_ips)
    say("  IP nhà (HTTPS Cloudflare): %s · DNS %s: %s (%s)" % (
        mask_ip(pub_ip) if pub_ip else "không dò được",
        cfg["host"],
        ", ".join(mask_ip(x) for x in dns_ips) if dns_ips else "chưa có bản ghi A",
        "KHỚP" if dns_match else "LỆCH",
    ))
    nat_w, nat_msg = nat_diag(pub_ip, upnp_wan_ip() if pub_ip else None)
    say("  %s NAT: %s" % ("⚠" if nat_w else "·", nat_msg))

    code2, rows2, _ = sb(c, "GET", "cloud_relay?id=eq.%d&select=id,enabled,prio,nodes,kind,label,https_port,stat" % cfg["id"])
    if code2 == 200 and isinstance(rows2, list) and rows2:
        r2 = rows2[0]
        say("  cloud_relay id=%d: enabled=%s · prio=%s · nodes=%s" % (
            cfg["id"], r2.get("enabled"), r2.get("prio"), r2.get("nodes") or "(mọi máy chủ)",
        ))
    else:
        say("  cloud_relay id=%d: chưa đọc được (HTTP %s)" % (cfg["id"], code2))

    if WIN:
        rc_fw, out_fw = run2(["netsh", "advfirewall", "firewall", "show", "rule", "name=all"], 30)
        found = [ln.split(":", 1)[1].strip() for ln in (out_fw or "").splitlines() if FW_PREFIX in ln and ":" in ln]
        say("  Tường lửa (%s): %d luật" % (FW_PREFIX, len(found)) if rc_fw == 0 else "  Tường lửa: chưa kiểm được")
        say("  Tác vụ %s: %s" % (TASK, "CÓ" if task_exists() else "CHƯA CÓ"))

    say(modem_table(pl, cfg, detect_lan_ip()))
    return 0 if (frps_ok and caddy_ok and turn_ms is not None and dns_match) else 1


def _parse_nodes_arg(val):
    """'23,54' · '23, 54' · '23 54' · '23;54' → '23,54' (bỏ trùng, giữ thứ tự — giống ô 'Máy chủ áp dụng' trên web). Trống → None (mọi máy chủ)."""
    if val is None:
        return None
    parts = [x for x in re.split(r"[\s,;]+", str(val).strip()) if x]
    if not parts:
        return None
    s = ",".join(dict.fromkeys(parts))
    if not re.fullmatch(NODES_RX, s):
        raise Stop("--nodes không hợp lệ (ví dụ: 23 hoặc 23,54).")
    return s


def cmd_on(c=None, nodes=None, prio=None, force=False):
    c = conf() if c is None else c
    guard_write(c, force=force)
    cfg = cfg_of(c)
    patch = {"enabled": True, "nodes": _parse_nodes_arg(nodes)}
    if prio is not None:
        p = _int(prio, -1)
        if not (0 <= p <= 1000):
            raise Stop("--prio phải từ 0 đến 1000.")
        patch["prio"] = p
    code, data, err = sb(c, "PATCH", "cloud_relay?id=eq.%d&select=id" % cfg["id"], patch, prefer="return=representation")
    if _is_missing_v96(code, err):
        raise Stop("Bảng cloud_relay thiếu cột mới — chạy SQL v96 trước.")
    if code not in (200, 204):
        raise Stop("Không bật được dòng id=%d (HTTP %s)." % (cfg["id"], code))
    if code == 200 and isinstance(data, list) and not data:
        raise Stop("Chưa có dòng id=%d trên cloud_relay — chạy `homerelay.py setup` trước." % cfg["id"])
    say("✓ Đã BẬT trung chuyển nhà id=%d (nodes=%s%s)." % (
        cfg["id"], patch["nodes"] or "mọi máy chủ",
        ", prio=%d" % patch["prio"] if "prio" in patch else "",
    ))
    return 0


def cmd_off(c=None, force=False):
    c = conf() if c is None else c
    guard_write(c, force=force)
    cfg = cfg_of(c)
    code, _, err = sb(c, "PATCH", "cloud_relay?id=eq.%d" % cfg["id"], {"enabled": False}, prefer="return=minimal")
    if code not in (200, 204):
        raise Stop("Không tắt được dòng id=%d (HTTP %s: %s)." % (cfg["id"], code, err[:80]))
    say("✓ Đã TẮT trung chuyển nhà id=%d." % cfg["id"])
    return 0


def cmd_uninstall(c=None, force=False):
    c = conf() if c is None else c
    guard_write(c, force=force)
    cfg = cfg_of(c)
    say("1/4 Dừng và xoá tác vụ %s…" % TASK)
    if WIN:
        task_delete()
        stop_own_exes()      # chỉ HR\frps.exe / caddy.exe / cbturn.exe đúng đường dẫn (không đụng tiến trình khác)
    say("2/4 Xoá các luật tường lửa %s…" % FW_PREFIX)
    pl = dict(DEF)
    if WIN:
        for cmd in firewall_delete_cmds(HR, pl, cfg):
            run2(cmd, 30)
    say("3/4 Tắt dòng id=%d trên cloud_relay (enabled=false)…" % cfg["id"])
    sb(c, "PATCH", "cloud_relay?id=eq.%d" % cfg["id"], {"enabled": False}, prefer="return=minimal")
    say("4/4 Đã gỡ tác vụ & tường lửa (giữ nguyên tệp trong %s)." % HR)
    return 0


def parse_cli(argv):
    args = list(argv)
    force = False
    if "--force" in args:
        force = True
        args = [x for x in args if x != "--force"]
    if not args:
        raise Stop("Cách dùng: homerelay.py <setup|run|check|on|off|uninstall> [--nodes 23,54] [--prio N] [--force]")
    cmd = args[0].lower()
    rest = args[1:]
    opts = {"force": force, "nodes": None, "prio": None}
    i = 0
    while i < len(rest):
        if rest[i] == "--nodes" and i + 1 < len(rest):
            opts["nodes"] = rest[i + 1]
            i += 2
        elif rest[i].startswith("--nodes="):
            opts["nodes"] = rest[i].split("=", 1)[1]
            i += 1
        elif rest[i] == "--prio" and i + 1 < len(rest):
            opts["prio"] = rest[i + 1]
            i += 2
        elif rest[i].startswith("--prio="):
            opts["prio"] = rest[i].split("=", 1)[1]
            i += 1
        else:
            raise Stop("Tham số không hợp lệ: " + rest[i])
    return cmd, opts


def main(argv=None):
    _ssl_ca_extra()
    try:
        cmd, opts = parse_cli(sys.argv[1:] if argv is None else argv)
        if cmd == "setup":
            return cmd_setup(force=opts["force"])
        if cmd == "run":
            return cmd_run(force=opts["force"])
        if cmd == "check":
            return cmd_check()
        if cmd == "on":
            return cmd_on(nodes=opts["nodes"], prio=opts["prio"], force=opts["force"])
        if cmd == "off":
            return cmd_off(force=opts["force"])
        if cmd == "uninstall":
            return cmd_uninstall(force=opts["force"])
        raise Stop("Lệnh không hợp lệ: %s (dùng: setup, run, check, on, off, uninstall)" % cmd)
    except Stop as e:
        say("✗ " + clean(str(e)))
        return 2
    except Exception as e:
        say("✗ Lỗi không ngờ: %s" % type(e).__name__)
        return 3


if __name__ == "__main__":
    sys.exit(main())
