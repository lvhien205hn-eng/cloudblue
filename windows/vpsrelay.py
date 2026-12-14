# -*- coding: utf-8 -*-
# cb-gen: 2026121405 — SỐ ĐỜI của file (chỉ tăng). sua-tat-ca / cloudphoned KHÔNG cài file có số đời nhỏ hơn file đang chạy (chống tải nhầm bản cũ lên GitHub).
# vpsrelay.py — 03/12k · THAY VPS TRUNG CHUYỂN NỘI ĐỊA BẰNG SSH (chủ shop 03/12: "nhập root, mật khẩu và ssh — nó tự kết nối và cài, làm y cái r1;
#               nếu con r1 bị sao thì thay thế con khác vào").
#
# Ai gọi: cpapi (web admin › 🛠 Quản lý › 🛰 VPS trung chuyển › "Thay VPS") — đưa 1 dòng JSON qua STDIN:
#     {"host": "<IP VPS>", "port": 22, "user": "root", "pass": "<mật khẩu>", "domain": "<tên miền, bỏ trống = tự tạo>"}
# Việc làm (in "CB_STEP n/7 …" cho web theo dõi; lỗi in "CB_ERR …" rồi thoát mã 2):
#   1. Tìm ssh.exe có sẵn của Windows (OpenSSH Client). Không tải thêm chương trình nào.
#   2. Đọc cấu hình VPS đang dùng ở bảng riêng cloud_relay (cổng frps, dải cổng, bản frp) → VPS mới cài Y HỆT, máy chủ không phải đổi gì khác.
#   3. Nối SSH thử (Ubuntu / Debian, quyền root). Mật khẩu đưa cho ssh qua SSH_ASKPASS (file tạm, xoá ngay) — không nằm trên dòng lệnh.
#   4. Tên miền cho VPS mới: tự tạo bản ghi r2 / r3… trên Cloudflare bằng mã DNS máy chủ đang có (hoặc dùng tên miền admin nhập sẵn).
#   5. Cài trên VPS: frps (đúng bản frp các máy chủ đang chạy, đối chiếu mã kiểm) + Caddy (đường /n<N>/ → cổng của từng máy chủ) + chặn dải cổng
#      WebSocket từ ngoài. Mã FRP MỚI sinh ngẫu nhiên — không dùng lại mã cũ.
#   6. Thử https://<tên miền>/cb-ok thẳng tới VPS mới (đã có chứng chỉ) rồi mới đi tiếp.
#   7. Ghi địa chỉ + mã mới vào cloud_relay → MỌI máy chủ tự chuyển sang VPS mới (vnrelay.py, ≤ 30 phút; máy chủ này chuyển ngay). VPS cũ
#      không bị đụng tới — máy chủ nào chưa chuyển vẫn đi VPS cũ nếu nó còn sống.
# KHÔNG BAO GIỜ in mật khẩu SSH / mã FRP / mã Cloudflare ra màn hình hay nhật ký.
import os, sys, re, json, time, hashlib, socket, ssl, struct, secrets, shutil, tempfile, subprocess
import urllib.request, urllib.error, urllib.parse

VPSRELAY_VER = "03/12l"
WIN = os.name == "nt"
B = os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
CONF_F = os.path.join(B, "cloudphone.conf")
KNOWN_F = os.path.join(B, "frp", "vps_known_hosts")
NW = 0x08000000 if WIN else 0
UA = "cloudblue-vpsrelay"
DEF = {"port": 7000, "ws_base": 18000, "tls_base": 19000, "wss_path": "/v2/stream"}
HOST_RX = r"[a-z0-9]([a-z0-9.-]{0,250}[a-z0-9])?"
IP4_RX = r"(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)"
TURN_MIN, TURN_MAX = 40000, 40999


class Stop(Exception):
    pass


try: sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)   # 03/12l: Windows — chữ Việt qua pipe của cpapi không văng UnicodeEncodeError
except Exception: pass


def say(*a): print(*a, flush=True)
def step(n, t, total=7): say(f"CB_STEP {n}/{total} {t}")


def conf():
    c = {}
    try: raw = open(CONF_F, "rb").read().decode("utf-8", "replace")
    except OSError: return c
    for ln in raw.splitlines():
        ln = ln.lstrip("\ufeff")
        if "=" in ln and not ln.lstrip().startswith("#"):
            k, v = ln.split("=", 1); c[k.strip()] = v.strip()
    return c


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


# ------------------------------------------------------------------ phần thuần (bộ thử gọi thẳng)
def chk_params(p):
    """Kiểm thứ admin nhập → dict sạch. Sai → Stop(lời báo cho admin). Không trả / không in mật khẩu ở lời báo."""
    p = p if isinstance(p, dict) else {}
    host = str(p.get("host") or "").strip().lower()
    if not re.fullmatch(IP4_RX, host): raise Stop("Địa chỉ VPS phải là IPv4 (ví dụ 203.0.113.10).")
    a = [int(x) for x in host.split(".")]
    if a[0] in (0, 10, 127) or a[0] >= 224 or (a[0] == 172 and 16 <= a[1] <= 31) or (a[0] == 192 and a[1] == 168) or (a[0] == 169 and a[1] == 254) or (a[0] == 100 and 64 <= a[1] <= 127):
        raise Stop("Địa chỉ VPS phải là IP công khai (không phải IP nội bộ).")
    try: port = int(str(p.get("port") or 22).strip())
    except ValueError: port = 0
    if not 1 <= port <= 65535: raise Stop("Cổng SSH phải từ 1 tới 65535.")
    user = str(p.get("user") or "root").strip()
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user): raise Stop("Tài khoản SSH không hợp lệ.")
    if user != "root": raise Stop("Bản này chỉ cài được bằng tài khoản root.")
    pw = p.get("pass")
    if not isinstance(pw, str) or not pw or len(pw) > 200 or re.search(r"[\r\n\x00]", pw): raise Stop("Chưa nhập mật khẩu SSH (1–200 ký tự, 1 dòng).")
    dom = str(p.get("domain") or "").strip().lower().rstrip(".")
    if dom and (not re.fullmatch(HOST_RX, dom) or "." not in dom or len(dom) > 200): raise Stop("Tên miền không hợp lệ.")
    return {"host": host, "port": port, "user": user, "pass": pw, "domain": dom}


def plan_of(row):
    """Dòng cloud_relay đang dùng → thông số VPS mới phải cài y hệt. Thiếu bản frp → Stop."""
    row = row if isinstance(row, dict) else {}
    def num(k, lo, hi):
        try: v = int(row.get(k))
        except (TypeError, ValueError): v = DEF[k]
        return v if lo <= v <= hi else DEF[k]
    pl = {"port": num("port", 1, 65535), "ws_base": num("ws_base", 1024, 64000), "tls_base": num("tls_base", 1024, 64000),
          "wss_path": row.get("wss_path") if str(row.get("wss_path") or "").startswith("/") and not re.search(r"[\s\"'<>]", str(row.get("wss_path"))) else DEF["wss_path"],
          "cur_host": str(row.get("host") or "").strip().lower(), "has_row": bool(row.get("id"))}
    fv = str(row.get("frp_ver") or "").strip().lstrip("v")
    if not re.fullmatch(r"\d{1,2}\.\d{1,3}\.\d{1,3}", fv):
        raise Stop("Chưa biết bản frp các máy chủ đang chạy (cloud_relay.frp_ver trống) — để 1 máy chủ đang đi VPS chạy cập nhật 1 lượt rồi bấm lại.")
    pl["frp_ver"] = fv
    if abs(pl["ws_base"] - pl["tls_base"]) < 100: raise Stop("Dải cổng trong cấu hình đang dùng bị chồng nhau — không cài theo được.")
    return pl


def turn_key(token):
    """10/12aa: khoá bí mật TURN dẫn xuất từ mã FRP (giống hệt vnrelay.py)."""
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


def turn_sh(key, pub_ip, tls1, tls99):
    """10/12aa: đoạn bash cài coturn (TURN UDP thật, cổng 3478 + dải 40000-40999/udp) trên VPS Ubuntu/Debian. Chạy riêng (turn_only) hoặc gắn cuối bootstrap."""
    if not re.fullmatch(r"[0-9a-f]{16,128}", str(key or "")): raise Stop("Khoá TURN không hợp lệ.")
    pub_ip = str(pub_ip or "").strip()
    if pub_ip and not re.fullmatch(IP4_RX, pub_ip): raise Stop("IP công khai cho TURN không hợp lệ.")
    t1, t99 = int(tls1), int(tls99)
    if not (1 <= t1 <= t99 <= 65535): raise Stop("Dải cổng TLS/UDP không hợp lệ.")
    v = {"KEY": key, "PUB_IP": pub_ip, "TURN_MIN": TURN_MIN, "TURN_MAX": TURN_MAX, "TLS1": t1, "TLS99": t99}
    s = r'''# CloudBlue · 10/12aa: cài TURN (coturn, UDP thật)
export DEBIAN_FRONTEND=noninteractive
echo "CB_VPS cài TURN (coturn)"
apt-get update -qq >/dev/null 2>&1 || true
if apt-get install -y -qq coturn >/dev/null 2>&1; then
  [ -f /etc/turnserver.conf ] && [ ! -f /etc/turnserver.conf.truoc-cloudblue ] && cp /etc/turnserver.conf /etc/turnserver.conf.truoc-cloudblue
  cat > /etc/turnserver.conf <<'CB_TURN_EOF'
listening-port=3478
fingerprint
use-auth-secret
static-auth-secret=@KEY@
realm=cloudblue
min-port=@TURN_MIN@
max-port=@TURN_MAX@
no-tcp
no-tls
no-dtls
no-tcp-relay
no-cli
no-multicast-peers
denied-peer-ip=0.0.0.0-0.255.255.255
denied-peer-ip=10.0.0.0-10.255.255.255
denied-peer-ip=100.64.0.0-100.127.255.255
denied-peer-ip=127.0.0.0-127.255.255.255
denied-peer-ip=169.254.0.0-169.254.255.255
denied-peer-ip=172.16.0.0-172.31.255.255
denied-peer-ip=192.0.0.0-192.0.0.255
denied-peer-ip=192.168.0.0-192.168.255.255
denied-peer-ip=198.18.0.0-198.19.255.255
denied-peer-ip=224.0.0.0-255.255.255.255
user-quota=12
total-quota=1500
stale-nonce=600
simple-log
CB_TURN_EOF
  LOC=$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}' | head -1 || true)
  if [ -n "@PUB_IP@" ] && [ -n "$LOC" ] && [ "$LOC" != "@PUB_IP@" ]; then
    echo "external-ip=@PUB_IP@/$LOC" >> /etc/turnserver.conf
  fi
  chgrp turnserver /etc/turnserver.conf 2>/dev/null && chmod 640 /etc/turnserver.conf || true
  mkdir -p /etc/default
  echo "TURNSERVER_ENABLED=1" > /etc/default/coturn
  systemctl enable coturn >/dev/null 2>&1 || true
  systemctl restart coturn >/dev/null 2>&1 || true
  if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
    ufw allow 3478/udp >/dev/null || true
    ufw allow @TURN_MIN@:@TURN_MAX@/udp >/dev/null || true
    ufw allow @TLS1@:@TLS99@/udp >/dev/null || true
  fi
  if systemctl is-active --quiet coturn 2>/dev/null; then
    echo "CB_TURN_OK"
  else
    echo "CB_WARN TURN chưa chạy"
  fi
else
  echo "CB_WARN TURN chưa cài được gói coturn"
fi
'''
    for k, val in v.items(): s = s.replace("@" + k + "@", str(val))
    if re.search(r"@[A-Z0-9_]+@", s): raise Stop("Kịch bản TURN còn chỗ chưa điền.")
    return s


def bbr_sh(quic_port=7001, domain=""):
    """14/12a · #144: tối ưu tầng mạng Linux trên VPS cho khách di động 4G/5G:
       1) Bật TCP BBR + fq + nới buffer UDP/TCP 16 MB (giảm 60–80% bufferbloat TCP/WSS trên 4G/5G);
       2) Mở thêm UDP 443 (HTTP/3 QUIC / cbquic), UDP quic_port (frps QUIC), TCP 5349 (TURNS TLS);
       3) Nếu Caddy đã có chứng chỉ Let's Encrypt cho domain → tự bật thêm TURNS TLS 5349 trên coturn."""
    qp = int(quic_port)
    if not (1 <= qp <= 65535): raise Stop("Cổng QUIC không hợp lệ.")
    dom = str(domain or "").strip().lower()
    if dom and not re.fullmatch(HOST_RX, dom): raise Stop("Tên miền BBR/TURNS không hợp lệ.")
    s = f'''# CloudBlue · 14/12a: bật TCP BBR + fq + UDP 443 / QUIC + TURNS TLS 5349
echo "CB_VPS tối ưu mạng 4G/5G (TCP BBR + QUIC UDP 443)"
mkdir -p /etc/sysctl.d
cat > /etc/sysctl.d/99-cloudblue-bbr.conf <<'CB_BBR_EOF'
net.core.default_qdisc=fq
net.ipv4.tcp_congestion_control=bbr
net.core.rmem_max=16777216
net.core.wmem_max=16777216
net.ipv4.tcp_fastopen=3
net.ipv4.tcp_mtu_probing=1
CB_BBR_EOF
sysctl -p /etc/sysctl.d/99-cloudblue-bbr.conf >/dev/null 2>&1 || true
if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
  ufw allow 443/udp >/dev/null || true
  ufw allow {qp}/udp >/dev/null || true
  ufw allow 5349/tcp >/dev/null || true
fi
'''
    if dom:
        s += f'''CERT_DIR="/var/lib/caddy/.local/share/caddy/certificates/acme-v02.api.letsencrypt.org-directory/{dom}"
if [ -f "$CERT_DIR/{dom}.crt" ] && [ -f "$CERT_DIR/{dom}.key" ] && [ -f /etc/turnserver.conf ]; then
  mkdir -p /etc/coturn-certs
  cp "$CERT_DIR/{dom}.crt" /etc/coturn-certs/cert.pem && cp "$CERT_DIR/{dom}.key" /etc/coturn-certs/key.pem
  chown -R turnserver:turnserver /etc/coturn-certs 2>/dev/null || true
  chmod 600 /etc/coturn-certs/key.pem 2>/dev/null || true
  sed -i '/^no-tcp$/d; /^no-tls$/d; /^tls-listening-port=/d; /^cert=/d; /^pkey=/d' /etc/turnserver.conf
  printf 'tls-listening-port=5349\\ncert=/etc/coturn-certs/cert.pem\\npkey=/etc/coturn-certs/key.pem\\n' >> /etc/turnserver.conf
  systemctl restart coturn >/dev/null 2>&1 || true
fi
'''
    return s


def bootstrap(pl, domain, token, ssh_port, pub_ip=""):
    """Kịch bản bash chạy trên VPS (qua 'bash -s'). Mọi giá trị chèn vào đã được kiểm dạng → không chèn lệnh được. Chạy lại nhiều lần được."""
    if not re.fullmatch(HOST_RX, domain) or not re.fullmatch(r"[A-Za-z0-9_-]{24,120}", token): raise Stop("Tên miền / mã không hợp lệ.")
    v = {"DOMAIN": domain, "TOKEN": token, "FRP_VER": pl["frp_ver"], "PORT": int(pl["port"]), "QUIC_PORT": int(pl["port"]) + 1, "WS_BASE": int(pl["ws_base"]), "TLS_BASE": int(pl["tls_base"]),
         "WS1": int(pl["ws_base"]) + 1, "WS99": int(pl["ws_base"]) + 99, "TLS1": int(pl["tls_base"]) + 1, "TLS99": int(pl["tls_base"]) + 99, "SSH_PORT": int(ssh_port)}
    s = r'''#!/bin/bash
# CloudBlue · cài VPS trung chuyển (frps + Caddy) — do vpsrelay.py gửi sang; chạy lại nhiều lần được.
set -eu
export DEBIAN_FRONTEND=noninteractive
st() { echo "CB_VPS $*"; }
[ "$(id -u)" = 0 ] || { echo "CB_ERR cần quyền root"; exit 11; }
. /etc/os-release 2>/dev/null || true
case "${ID:-}" in ubuntu|debian) ;; *) echo "CB_ERR hệ điều hành '${ID:-?}' chưa hỗ trợ (cần Ubuntu hoặc Debian)"; exit 12 ;; esac
case "$(uname -m)" in x86_64) FA=amd64 ;; aarch64) FA=arm64 ;; *) echo "CB_ERR CPU $(uname -m) chưa hỗ trợ"; exit 13 ;; esac
st "cài gói cần thiết"
apt-get update -qq >/dev/null 2>&1 || true
apt-get install -y -qq curl ca-certificates tar gnupg debian-keyring debian-archive-keyring apt-transport-https iptables >/dev/null 2>&1 || apt-get install -y -qq curl ca-certificates tar gnupg >/dev/null
st "tải frp @FRP_VER@"
cd /tmp; F=frp_@FRP_VER@_linux_$FA
curl -fsSL --retry 3 -o "$F.tar.gz" "https://github.com/fatedier/frp/releases/download/v@FRP_VER@/$F.tar.gz"
curl -fsSL --retry 3 -o frp_sums.txt "https://github.com/fatedier/frp/releases/download/v@FRP_VER@/frp_sha256_checksums.txt"
grep " $F.tar.gz\$" frp_sums.txt | sha256sum -c - >/dev/null 2>&1 || { echo "CB_ERR frp tải về sai mã kiểm"; exit 14; }
tar xzf "$F.tar.gz"; install -m 755 "$F/frps" /usr/local/bin/frps; rm -rf "$F" "$F.tar.gz" frp_sums.txt
st "ghi cấu hình frps"
mkdir -p /etc/frp
( umask 077; cat > /etc/frp/frps.toml <<'CB_EOF'
bindPort = @PORT@
quicBindPort = @QUIC_PORT@
auth.method = "token"
auth.token = "@TOKEN@"
allowPorts = [ { start = @WS1@, end = @WS99@ }, { start = @TLS1@, end = @TLS99@ } ]
log.to = "/var/log/frps.log"
log.level = "info"
log.maxDays = 3
CB_EOF
)
cat > /etc/systemd/system/cb-frps.service <<'CB_EOF'
[Unit]
Description=CloudBlue frps (VPS trung chuyen)
After=network-online.target
Wants=network-online.target
[Service]
ExecStart=/usr/local/bin/frps -c /etc/frp/frps.toml
Restart=always
RestartSec=3
LimitNOFILE=1048576
[Install]
WantedBy=multi-user.target
CB_EOF
cat > /etc/systemd/system/cb-relay-fw.service <<'CB_EOF'
[Unit]
Description=CloudBlue relay: chi Caddy trong may duoc goi dai cong WebSocket
After=network-pre.target
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/sh -c 'iptables -C INPUT ! -i lo -p tcp --dport @WS1@:@WS99@ -j DROP 2>/dev/null || iptables -I INPUT ! -i lo -p tcp --dport @WS1@:@WS99@ -j DROP'
[Install]
WantedBy=multi-user.target
CB_EOF
systemctl daemon-reload
systemctl enable cb-frps >/dev/null 2>&1; systemctl restart cb-frps
if command -v iptables >/dev/null 2>&1; then systemctl enable cb-relay-fw >/dev/null 2>&1; systemctl restart cb-relay-fw || echo "CB_WARN chưa chặn được dải cổng @WS1@-@WS99@ từ ngoài"; else echo "CB_WARN VPS không có iptables — dải cổng @WS1@-@WS99@ đang mở ra ngoài"; fi
if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
  st "mở cổng trên ufw"
  ufw allow @SSH_PORT@/tcp >/dev/null; ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null; ufw allow @PORT@/tcp >/dev/null; ufw allow @TLS1@:@TLS99@/tcp >/dev/null
fi
st "cài Caddy"
if ! command -v caddy >/dev/null 2>&1; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -qq >/dev/null 2>&1 || true
  apt-get install -y -qq caddy >/dev/null
fi
st "ghi cấu hình Caddy"
mkdir -p /etc/caddy
[ -f /etc/caddy/Caddyfile ] && [ ! -f /etc/caddy/Caddyfile.truoc-cloudblue ] && cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.truoc-cloudblue
{
  echo "@DOMAIN@ {"
  echo "	handle /cb-ok {"
  echo "		respond \"ok\" 200"
  echo "	}"
  n=1
  while [ $n -le 99 ]; do
    echo "	handle_path /n$n/* {"
    echo "		reverse_proxy 127.0.0.1:$((@WS_BASE@ + n))"
    echo "	}"
    n=$((n + 1))
  done
  echo "	handle {"
  echo "		respond 404"
  echo "	}"
  echo "}"
} > /etc/caddy/Caddyfile
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1 || { echo "CB_ERR cấu hình Caddy không hợp lệ"; exit 15; }
systemctl enable caddy >/dev/null 2>&1; systemctl restart caddy
sleep 2
systemctl is-active --quiet cb-frps || { echo "CB_ERR frps không chạy được: $(journalctl -u cb-frps -n 3 --no-pager 2>/dev/null | tail -1 | cut -c1-160)"; exit 16; }
systemctl is-active --quiet caddy || { echo "CB_ERR Caddy không chạy được: $(journalctl -u caddy -n 3 --no-pager 2>/dev/null | tail -1 | cut -c1-160)"; exit 17; }
@TURN_BLOCK@echo "CB_RELAY_OK frps=$(/usr/local/bin/frps --version 2>/dev/null | head -1) caddy=$(caddy version 2>/dev/null | cut -d' ' -f1)"
'''
    for k, val in v.items(): s = s.replace("@" + k + "@", str(val))
    s = s.replace("@TURN_BLOCK@", turn_sh(turn_key(token), pub_ip, v["TLS1"], v["TLS99"]) + bbr_sh(v["QUIC_PORT"], domain))
    if re.search(r"@[A-Z0-9_]+@", s): raise Stop("Kịch bản cài còn chỗ chưa điền.")
    return s


def pick_name(zone, taken, ip_of=None, ip=""):
    """Tên miền cho VPS mới trong vùng `zone`: r2, r3… — tên nào CHƯA có bản ghi, hoặc đã trỏ sẵn đúng IP này. → (tên, đã có sẵn?)"""
    for k in range(2, 60):
        nm = f"r{k}.{zone}"
        if nm not in taken: return nm, False
        if ip and ip_of and ip_of.get(nm) == ip: return nm, True
    raise Stop("Hết tên r2…r59 trong vùng " + zone + " — xoá bớt bản ghi cũ trên Cloudflare.")


def clean(text, secrets_=()):
    """Bỏ mọi chuỗi bí mật khỏi chữ sắp in ra."""
    t = str(text or "")
    for s in secrets_:
        if s and len(str(s)) >= 4: t = t.replace(str(s), "***")
    return t


# ------------------------------------------------------------------ SSH (ssh.exe có sẵn của Windows)
def find_ssh():
    cands = [shutil.which("ssh")]
    root = os.environ.get("SystemRoot") or r"C:\Windows"
    cands += [os.path.join(root, "System32", "OpenSSH", "ssh.exe"), os.path.join(root, "Sysnative", "OpenSSH", "ssh.exe")]
    for c in cands:
        if c and os.path.isfile(c): return c
    return None


def ssh_run(ssh, p, cmd, data=None, timeout=120):
    """Chạy 1 lệnh trên VPS → (mã thoát, chữ in ra). Mật khẩu đưa qua SSH_ASKPASS (file tạm trong thư mục riêng, xoá ngay sau lệnh)."""
    d = tempfile.mkdtemp(prefix="cbssh-")
    try:
        pwf = os.path.join(d, "p.txt")
        with open(pwf, "w", encoding="utf-8", newline="") as h: h.write(p["pass"])
        if WIN:
            ask = os.path.join(d, "ask.cmd")
            with open(ask, "w", encoding="ascii", newline="\r\n") as h: h.write('@echo off\ntype "%~dp0p.txt"\n')
        else:
            ask = os.path.join(d, "ask.sh")
            with open(ask, "w", encoding="ascii") as h: h.write('#!/bin/sh\ncat "$(dirname "$0")/p.txt"\n')
            os.chmod(ask, 0o700)
        os.makedirs(os.path.dirname(KNOWN_F), exist_ok=True)
        env = dict(os.environ, SSH_ASKPASS=ask, SSH_ASKPASS_REQUIRE="force", DISPLAY=os.environ.get("DISPLAY") or "cloudblue:0")
        args = [ssh, "-p", str(p["port"]), "-o", "StrictHostKeyChecking=accept-new", "-o", "UserKnownHostsFile=" + KNOWN_F, "-o", "GlobalKnownHostsFile=" + KNOWN_F,
                "-o", "PreferredAuthentications=password,keyboard-interactive", "-o", "PubkeyAuthentication=no", "-o", "NumberOfPasswordPrompts=1",
                "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=4", "-o", "LogLevel=ERROR",
                f"{p['user']}@{p['host']}", cmd]
        try:
            r = subprocess.run(args, input=data if data is not None else None, stdin=None if data is not None else subprocess.DEVNULL,
                               capture_output=True, timeout=timeout, env=env, creationflags=NW)
            return r.returncode, ((r.stdout or b"").decode("utf-8", "replace") + (r.stderr or b"").decode("utf-8", "replace"))
        except subprocess.TimeoutExpired:
            return 124, "quá giờ"
        except OSError as e:
            return 126, f"không chạy được ssh: {e}"
    finally:
        try:
            with open(os.path.join(d, "p.txt"), "w") as h: h.write("x" * 64)
        except OSError: pass
        shutil.rmtree(d, ignore_errors=True)


def ssh_why(rc, out):
    """Lời báo dễ hiểu cho lỗi nối SSH hay gặp."""
    o = (out or "").lower()
    if "permission denied" in o: return "VPS từ chối mật khẩu (sai mật khẩu, hoặc VPS không cho root đăng nhập bằng mật khẩu)."
    if "host key verification failed" in o or "remote host identification has changed" in o:
        return "Khoá máy của VPS khác lần trước (VPS vừa cài lại?) — xoá dòng của IP này trong file frp\\vps_known_hosts trên máy chủ rồi bấm lại."
    if "connection refused" in o: return "VPS từ chối kết nối ở cổng SSH đó (sai cổng, hoặc SSH chưa bật)."
    if "timed out" in o or rc == 124: return "Không nối được tới VPS (quá giờ) — kiểm IP, cổng SSH và tường lửa của nhà cung cấp."
    if "no route to host" in o or "could not resolve" in o: return "Không tìm thấy đường tới VPS — kiểm lại địa chỉ."
    if rc == 126: return "Máy chủ này không chạy được ssh.exe của Windows."
    return "Nối SSH lỗi (mã %s): %s" % (rc, (out or "").strip().splitlines()[-1][:160] if (out or "").strip() else "không có lời báo")


# ------------------------------------------------------------------ Cloudflare DNS (mã DNS máy chủ đang có — CF_DNS_TOKEN)
def cf(c, method, path, body=None):
    tok = (c.get("CF_DNS_TOKEN") or "").strip()
    api = (c.get("CF_API") or "https://api.cloudflare.com/client/v4").rstrip("/")
    if not tok: return None
    try:
        req = urllib.request.Request(api + path, data=None if body is None else json.dumps(body).encode("utf-8"), method=method,
                                     headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json", "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r: j = json.loads(r.read().decode("utf-8", "replace"))
        return j if isinstance(j, dict) else None
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read().decode("utf-8", "replace"))
        except Exception: return {"success": False, "errors": [{"message": "HTTP %s" % e.code}]}
    except Exception:
        return None


def dns_make(c, cur_host, ip):
    """Tạo (hoặc dùng lại) bản ghi A r<k>.<vùng> → ip, mây xám. → tên miền. Không làm được → Stop(lời báo)."""
    if not (c.get("CF_DNS_TOKEN") or "").strip():
        raise Stop("Máy chủ này chưa có mã Cloudflare DNS — tự tạo bản ghi A (mây xám) trỏ về IP của VPS rồi nhập tên miền đó vào ô Tên miền và bấm lại.")
    z = cf(c, "GET", "/zones?per_page=50")
    zones = [x for x in ((z or {}).get("result") or []) if isinstance(x, dict) and x.get("name") and x.get("id")]
    if not zones: raise Stop("Mã Cloudflare DNS của máy chủ này không đọc được vùng tên miền nào — nhập sẵn tên miền vào ô Tên miền.")
    zones.sort(key=lambda x: -len(x["name"]))
    zone = next((x for x in zones if cur_host == x["name"] or cur_host.endswith("." + x["name"])), None) or (zones[0] if len(zones) == 1 else None)
    if not zone: raise Stop("Không biết tạo tên miền ở vùng nào — nhập sẵn tên miền vào ô Tên miền.")
    r = cf(c, "GET", f"/zones/{zone['id']}/dns_records?type=A&per_page=500")
    if not r or not r.get("success"): raise Stop("Không đọc được danh sách bản ghi trên Cloudflare — nhập sẵn tên miền vào ô Tên miền.")
    recs = [x for x in (r.get("result") or []) if isinstance(x, dict)]
    nm, have = pick_name(zone["name"], {str(x.get("name") or "").lower() for x in recs}, {str(x.get("name") or "").lower(): x.get("content") for x in recs}, ip)
    if not have:
        r = cf(c, "POST", f"/zones/{zone['id']}/dns_records", {"type": "A", "name": nm, "content": ip, "ttl": 60, "proxied": False, "comment": "CloudBlue VPS trung chuyen"})
        if not r or not r.get("success"):
            raise Stop("Cloudflare không cho tạo bản ghi " + nm + ": " + str(((r or {}).get("errors") or [{}])[0].get("message") or "lỗi")[:120])
    return nm


# ------------------------------------------------------------------ thử đường + ghi cấu hình
def probe(domain, ip, tries=18, wait=10):
    """GET https://<domain>/cb-ok THẲNG tới ip (không chờ DNS lan ra). True = Caddy trả 'ok' với chứng chỉ hợp lệ của tên miền."""
    ctx = ssl.create_default_context(); last = ""
    for i in range(tries):
        try:
            with socket.create_connection((ip, 443), timeout=10) as raw:
                with ctx.wrap_socket(raw, server_hostname=domain) as s:
                    s.sendall(("GET /cb-ok HTTP/1.1\r\nHost: %s\r\nUser-Agent: %s\r\nConnection: close\r\n\r\n" % (domain, UA)).encode("ascii"))
                    buf = b""
                    while len(buf) < 4096:
                        ch = s.recv(1024)
                        if not ch: break
                        buf += ch
            if buf.startswith(b"HTTP/1.1 200") and buf.rstrip().endswith(b"ok"): return True, ""
            last = "VPS trả lời lạ"
        except ssl.SSLError as e: last = "chưa có chứng chỉ (%s)" % str(e)[:60]
        except OSError as e: last = "chưa nối được cổng 443 (%s)" % str(e)[:60]
        if i < tries - 1: time.sleep(wait)
    return False, last


PREV_KEYS = ("host", "addr", "direct_host", "token", "port")


def prev_of(row):
    """Dòng cloud_relay đang dùng → chuỗi JSON cho cột extra (GIỮ VPS TRƯỚC để bấm quay lại được). Chưa có VPS nào → None.
       Cột extra nằm trong bảng riêng (chỉ khoá máy chủ đọc được) — cùng chỗ với mã đang dùng, không lộ thêm ra đâu."""
    if not isinstance(row, dict) or not row.get("host") or not row.get("token"): return None
    return json.dumps({"prev": {k: row.get(k) for k in PREV_KEYS}, "at": int(time.time())}, ensure_ascii=False)


def prev_in(row):
    """Đọc VPS trước từ cột extra → dict đủ host + token, hoặc None."""
    try: pv = (json.loads((row or {}).get("extra") or "{}") or {}).get("prev")
    except (ValueError, AttributeError): pv = None
    return pv if isinstance(pv, dict) and pv.get("host") and pv.get("token") else None


def write_row(c, pl, domain, ip, token):
    """Ghi địa chỉ + mã của VPS mới vào bảng riêng cloud_relay (dòng 1) → mọi máy chủ tự chuyển. True = đã ghi."""
    row = {"enabled": True, "host": domain, "addr": ip, "direct_host": ip, "token": token, "port": pl["port"], "ws_base": pl["ws_base"],
           "tls_base": pl["tls_base"], "wss_path": pl["wss_path"], "frp_ver": pl["frp_ver"]}
    if pl.get("has_row"):                                     # giữ VPS đang dùng làm "VPS trước"; cài lại CÙNG VPS mới (bấm lần 2) thì không ghi đè VPS trước
        code0, cur = sb(c, "GET", "cloud_relay?id=eq.1&select=host,addr,direct_host,token,port")
        cur = cur[0] if code0 == 200 and isinstance(cur, list) and cur else None
        pv = prev_of(cur) if cur and str(cur.get("host") or "").lower() != domain else None
        if pv: row["extra"] = pv
    if pl.get("has_row"): code, _ = sb(c, "PATCH", "cloud_relay?id=eq.1", row, prefer="return=minimal")
    else: code, _ = sb(c, "POST", "cloud_relay", dict(row, id=1, seeded_by="vpsrelay"), prefer="return=minimal")
    return code in (200, 201, 204)


def add(p, c=None, run=None):
    c = c if c is not None else conf(); run = run or ssh_run
    p = chk_params(p); sec = [p["pass"]]
    step(1, "Tìm công cụ SSH của Windows")
    ssh = find_ssh()
    if not ssh: raise Stop("Máy chủ này không có OpenSSH của Windows (Windows 10 bản cũ). Mở 🛠 Quản lý ở một máy chủ Windows 10 22H2 rồi bấm lại.")
    step(2, "Đọc cấu hình VPS đang dùng")
    code, rows = sb(c, "GET", "cloud_relay?id=eq.1&select=id,host,port,ws_base,tls_base,wss_path,frp_ver")
    if code != 200: raise Stop("Không đọc được cấu hình VPS trên web (mã %s) — kiểm mạng / khoá máy chủ rồi bấm lại." % code)
    pl = plan_of((rows or [{}])[0] if rows else {})
    step(3, "Nối SSH tới VPS")
    rc, o = run(ssh, p, "echo CB_HELLO uid=$(id -u) os=$(. /etc/os-release 2>/dev/null; echo ${ID:-?}) cpu=$(uname -m)", timeout=60)
    m = re.search(r"CB_HELLO uid=(\d+) os=(\S+) cpu=(\S+)", o or "")
    if not m: raise Stop(ssh_why(rc, clean(o, sec)))
    if m.group(1) != "0": raise Stop("Tài khoản SSH này không phải root.")
    if m.group(2) not in ("ubuntu", "debian"): raise Stop("VPS chạy '%s' — bản này chỉ cài được trên Ubuntu / Debian." % m.group(2)[:20])
    say(f"   VPS: {m.group(2)} · {m.group(3)}")
    step(4, "Tên miền cho VPS mới")
    domain = p["domain"] or dns_make(c, pl["cur_host"], p["host"])
    say("   tên miền: " + domain)
    step(5, "Cài frps + Caddy trên VPS (2–5 phút)")
    token = secrets.token_urlsafe(36); sec.extend([token, turn_key(token)])
    rc, o = run(ssh, p, "bash -s", data=bootstrap(pl, domain, token, p["port"], pub_ip=p["host"]).encode("utf-8"), timeout=1200)
    o = clean(o, sec)
    for ln in (o or "").splitlines():
        if ln.startswith(("CB_VPS ", "CB_WARN ")): say("   " + ln.split(" ", 1)[1][:160])
    if "CB_RELAY_OK" not in (o or ""):
        em = re.search(r"CB_ERR (.*)", o or "")
        raise Stop("Cài trên VPS chưa xong: " + (em.group(1).strip()[:200] if em else ssh_why(rc, o)))
    step(6, "Thử đường qua VPS mới (chờ chứng chỉ, tối đa 3 phút)")
    ok, why = probe(domain, p["host"])
    if not ok: raise Stop(f"VPS đã cài xong nhưng https://{domain}/cb-ok chưa thông: {why}. Kiểm bản ghi DNS (mây xám, trỏ đúng IP) và tường lửa cổng 80 / 443 của nhà cung cấp rồi bấm lại — chưa đổi gì ở các máy chủ.")
    step(7, "Ghi cấu hình — các máy chủ tự chuyển sang VPS mới")
    if not write_row(c, pl, domain, p["host"], token): raise Stop("VPS mới đã sẵn sàng nhưng chưa ghi được cấu hình lên web — bấm lại (cài lại không sao).")
    say(f"CB_DONE VPS mới {domain} đã sẵn sàng. Máy chủ này chuyển ngay, các máy chủ khác tự chuyển trong ≤ 30 phút. VPS cũ không bị đụng tới.")
    return domain


def back(c=None):
    """↩ Quay lại VPS trước (đổi chỗ VPS đang dùng ↔ VPS trước, nên bấm lần nữa là về lại VPS mới). Không SSH, không cài gì."""
    c = c if c is not None else conf()
    say("CB_STEP 1/2 Đọc cấu hình VPS đang dùng")
    code, rows = sb(c, "GET", "cloud_relay?id=eq.1&select=host,addr,direct_host,token,port,extra")
    if code != 200: raise Stop("Không đọc được cấu hình VPS trên web (mã %s) — kiểm mạng / khoá máy chủ rồi bấm lại." % code)
    cur = rows[0] if isinstance(rows, list) and rows else {}
    pv = prev_in(cur)
    if not pv: raise Stop("Chưa có VPS trước để quay lại (chỉ có sau khi thay VPS bằng ô này).")
    row = {k: pv.get(k) for k in ("host", "addr", "direct_host", "token")}
    try: row["port"] = int(pv.get("port") or 7000)
    except (TypeError, ValueError): row["port"] = 7000
    row["enabled"] = True; row["extra"] = prev_of(cur)
    say("CB_STEP 2/2 Ghi cấu hình — các máy chủ tự chuyển về VPS trước")
    code, _ = sb(c, "PATCH", "cloud_relay?id=eq.1", row, prefer="return=minimal")
    if code not in (200, 204): raise Stop("Chưa ghi được cấu hình lên web (mã %s) — bấm lại." % code)
    say("CB_DONE Đã quay lại VPS trước (%s). Máy chủ này chuyển ngay, các máy chủ khác tự chuyển trong ≤ 30 phút." % str(pv["host"])[:80])
    return pv["host"]


def turn_only(p, c=None, run=None):
    """10/12aa: chỉ cài TURN (coturn) lên VPS ĐANG DÙNG — không đổi DNS, frps, token hay cloud_relay."""
    c = c if c is not None else conf(); run = run or ssh_run
    p = chk_params(p)
    step(1, "Tìm công cụ SSH của Windows", 5)
    ssh = find_ssh()
    if not ssh: raise Stop("Máy chủ này không có OpenSSH của Windows (Windows 10 bản cũ). Mở 🛠 Quản lý ở một máy chủ Windows 10 22H2 rồi bấm lại.")
    step(2, "Đọc cấu hình VPS đang dùng", 5)
    code, rows = sb(c, "GET", "cloud_relay?id=eq.1&select=addr,direct_host,token,tls_base")
    if code != 200: raise Stop("Không đọc được cấu hình VPS trên web (mã %s) — kiểm mạng / khoá máy chủ rồi bấm lại." % code)
    row = rows[0] if isinstance(rows, list) and rows else {}
    token = str(row.get("token") or "")
    if not token: raise Stop("Chưa có VPS trung chuyển đang dùng trên web (cloud_relay chưa có mã).")
    key = turn_key(token); sec = [p["pass"], token, key]
    try: tb = int(row.get("tls_base"))
    except (TypeError, ValueError): tb = DEF["tls_base"]
    if not (1024 <= tb <= 64000): tb = DEF["tls_base"]
    step(3, "Kiểm đúng VPS đang dùng và nối SSH", 5)
    cur_h = str(row.get("direct_host") or row.get("addr") or "").strip()
    cur_ips = set()
    if cur_h:
        if re.fullmatch(IP4_RX, cur_h): cur_ips.add(cur_h)
        else:
            try: cur_ips = {x[4][0] for x in socket.getaddrinfo(cur_h, None, socket.AF_INET)}
            except OSError: cur_ips = set()
    if p["host"] not in cur_ips:
        raise Stop("IP vừa nhập không phải VPS trung chuyển đang dùng — kiểm lại (nút này chỉ cài thêm TURN, không đổi VPS).")
    rc, o = run(ssh, p, "echo CB_HELLO uid=$(id -u) os=$(. /etc/os-release 2>/dev/null; echo ${ID:-?}) cpu=$(uname -m)", timeout=60)
    m = re.search(r"CB_HELLO uid=(\d+) os=(\S+) cpu=(\S+)", o or "")
    if not m: raise Stop(ssh_why(rc, clean(o, sec)))
    if m.group(1) != "0": raise Stop("Tài khoản SSH này không phải root.")
    if m.group(2) not in ("ubuntu", "debian"): raise Stop("VPS chạy '%s' — bản này chỉ cài được trên Ubuntu / Debian." % m.group(2)[:20])
    say(f"   VPS: {m.group(2)} · {m.group(3)}")
    step(4, "Cài TURN (coturn) trên VPS đang dùng", 5)
    rc, o = run(ssh, p, "bash -s", data=turn_sh(key, p["host"], tb + 1, tb + 99).encode("utf-8"), timeout=600)
    o = clean(o, sec)
    for ln in (o or "").splitlines():
        if ln.startswith(("CB_VPS ", "CB_WARN ")): say("   " + ln.split(" ", 1)[1][:160])
    if "CB_TURN_OK" not in (o or ""):
        em = re.search(r"CB_ERR (.*)", o or "")
        raise Stop("Chưa cài được TURN trên VPS: " + (em.group(1).strip()[:200] if em else ssh_why(rc, o)))
    step(5, "Thử cổng UDP 3478 (STUN/TURN) từ ngoài", 5)
    ms = stun_probe(p["host"])
    if ms is None:
        raise Stop("Đã cài TURN nhưng cổng UDP 3478 chưa thông từ ngoài — mở UDP 3478 và 40000–40999 ở tường lửa của nhà cung cấp VPS rồi bấm lại.")
    say(f"CB_DONE TURN đã chạy trên VPS đang dùng (trả lời sau {ms:.0f} ms) — các máy chủ tự dùng đường UDP mới trong ≤ 30 phút, không đổi gì khác.")
    return ms


def main():
    try:
        try: p = json.loads(sys.stdin.readline() or "{}")
        except ValueError: p = {}
        if isinstance(p, dict) and p.get("do") == "back": back()
        elif isinstance(p, dict) and p.get("do") == "turn": turn_only(chk_params(p))
        else: add(p)
        vn = os.path.join(B, "vnrelay.py")
        if os.path.isfile(vn):                                # máy chủ này chuyển sang VPS mới ngay (các máy chủ khác: cloudphoned gọi ~30 phút / lần)
            try: subprocess.run([sys.executable, "-u", vn, "--tu-dong"], cwd=B, capture_output=True, timeout=600, stdin=subprocess.DEVNULL, creationflags=NW)
            except Exception: pass
        return 0
    except Stop as e:
        say("CB_ERR " + str(e)); return 2
    except Exception as e:
        say("CB_ERR lỗi không ngờ: %s" % type(e).__name__); return 3


if __name__ == "__main__":
    sys.exit(main())
