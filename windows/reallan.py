# -*- coding: utf-8 -*-
# cb-gen: 2027010203
"""
reallan.py — 14/12d · Tích hợp kết nối LAN (OTG / Ethernet / ADB TCP-IP) cho Box Phone Farm P30 (CloudBlue Máy Thật).

Chức năng chính:
  1. Tự phát hiện dải mạng LAN cục bộ (ipconfig / arp -a) + đọc cấu hình REAL_LAN_* trong cloudphone.conf.
  2. Quét nhanh song song các máy đang mở cổng ADB TCP (mặc định 5555 — chuẩn Box P30 OTG/LAN) và gọi `adb connect`.
  3. Ánh xạ bền vững: Serial phần cứng (`ro.serialno`) ↔ địa chỉ ADB LAN (`<ip>:5555`).
     • Đổi IP DHCP hay chuyển Box P30 qua lại giữa USB ↔ LAN đều GIỮ NGUYÊN 1 máy trong kho & đơn thuê (không bị trùng máy).
     • Nếu nhiều máy trong box trùng serial mẫu (`0123456789ABCDEF` / rỗng), tự dùng MAC `eth0` (`lan-<mac>`) hoặc `ip:port` để không đè nhau.
     • Tuyệt đối loại bỏ mọi máy ảo giả lập (`127.0.0.1:*`, `localhost:*`, `[::1]:*`, `emulator-*`, `ro.kernel.qemu=1`).
  4. Ghi nguyên tử bảng ánh xạ `logs/real-lan-map.json` để `cloudphoned`, `cpapi`, `bluestream`, `bang-may-that`, `cai-may-that`, `maythat`
     dùng chung `resolve_target(serial)` theo thời gian thực.
  5. Hỗ trợ bật 1 chạm ADB qua LAN (5555) cho điện thoại đang cắm USB trên Box P30 (`adb tcpip 5555` + ghi cờ `/data/adb/cb_lan_adb`
     cho `cbguard` giữ cổng 5555 tự động sau mỗi lần khởi động lại).

Không cần thư viện ngoài (chỉ dùng thư viện chuẩn Python 3).
"""
import concurrent.futures
import datetime
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time

REALLAN_VER = "27/12r1"
WIN = os.name == "nt"
NW = 0x08000000 if WIN else 0

DEFAULT_PORT = 5555
DEFAULT_SCAN_S = 60.0
DEFAULT_CONNECT_TIMEOUT = 0.85
DEFAULT_WORKERS = 64
MAX_SCAN_HOSTS = 1024

EMU_PREFIXES = ("127.0.0.1:", "localhost:", "[::1]:", "emulator-", "0.0.0.0:")
SERIAL_RX = re.compile(r"^[A-Za-z0-9._:-]{3,64}$")
LAN_TARGET_RX = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){3}):(\d{1,5})$")
DUMMY_SERIALS = {
    "", "unknown", "none", "null", "default", "n/a",
    "0123456789abcdef", "1234567890abcdef", "0000000000000000",
    "0123456789", "1234567890", "ffffffffffffffff", "00000000",
}
VIRTUAL_ADAPTER_KW = (
    "vethernet", "hyper-v", "wsl", "docker", "virtualbox", "vmware",
    "loopback", "teredo", "isatap", "bluetooth", "tailscale", "zerotier",
    "wireguard", "wintun", "tap-windows", "openvpn", "radmin", "hamachi",
    "npcap", "nordlynx", "cloudflare", "warp",
)

_LOCK = threading.Lock()
_META_CACHE = {}     # target -> {"serial", "model", "eth0", "mac", "qemu", "ts"}
_MAP_CACHE = {}      # path -> (mtime, size, data_dict)
_SCAN_STATE = {"last_full": 0.0, "last_fast": 0.0, "offline_cnt": {}}


# ---------------------------------------------------------------------------
# Hàm thuần: nhận diện serial / LAN target / cấu hình
# ---------------------------------------------------------------------------

def is_emu_id(serial: str) -> bool:
    """True nếu chuỗi là thiết bị giả lập cục bộ (MuMu / MEmu / LDPlayer / AVD) — TUYỆT ĐỐI bỏ qua."""
    s = str(serial or "").strip()
    if not s:
        return True
    low = s.lower()
    if low.startswith(EMU_PREFIXES):
        return True
    m = LAN_TARGET_RX.match(s)
    if m:
        try:
            ip = ipaddress.IPv4Address(m.group(1))
            if ip.is_loopback or ip.is_unspecified:
                return True
        except ValueError:
            return True
    return False


def is_lan_target(serial: str) -> bool:
    """True nếu `serial` là địa chỉ ADB TCP/IP hợp lệ trên mạng LAN (`a.b.c.d:port`, không phải loopback)."""
    s = str(serial or "").strip()
    m = LAN_TARGET_RX.match(s)
    if not m:
        return False
    try:
        ip = ipaddress.IPv4Address(m.group(1))
        port = int(m.group(2))
    except ValueError:
        return False
    if ip.is_loopback or ip.is_unspecified or ip.is_multicast or not (1 <= port <= 65535):
        return False
    return True


def is_real_adb_id(serial: str) -> bool:
    """True nếu là serial USB thật HOẶC địa chỉ LAN thật (không phải giả lập cục bộ)."""
    s = str(serial or "").strip()
    if not s or is_emu_id(s):
        return False
    return bool(SERIAL_RX.fullmatch(s))


def safe_filename_id(serial: str) -> str:
    """Biến serial (kể cả dạng `192.168.1.50:5555`) thành tên tệp an toàn trên Windows (không có `:`)."""
    s = re.sub(r"[^A-Za-z0-9._-]", "_", str(serial or "").strip())
    return s or "unknown"


def split_lan_target(target: str):
    """'192.168.1.50:5555' -> ('192.168.1.50', 5555) hoặc ('', 0)."""
    m = LAN_TARGET_RX.match(str(target or "").strip())
    if not m:
        return "", 0
    return m.group(1), int(m.group(2))


def is_valid_hw_serial(sr: str) -> bool:
    """True nếu `ro.serialno` có thể dùng làm khoá phần cứng duy nhất (không rỗng, không phải chuỗi giả/mặc định)."""
    s = str(sr or "").strip()
    if len(s) < 4 or len(s) > 64:
        return False
    if s.lower() in DUMMY_SERIALS:
        return False
    if ":" in s or " " in s or not SERIAL_RX.fullmatch(s):
        return False
    if len(set(s.lower())) <= 1:
        return False
    return True


def normalize_mac(mac: str) -> str:
    """'aa:bb:cc:dd:ee:ff' -> 'aabbccddeeff' (rỗng nếu không hợp lệ / toàn 0)."""
    s = re.sub(r"[^0-9a-fA-F]", "", str(mac or "")).lower()
    if len(s) != 12 or s in ("000000000000", "ffffffffffff", "020000000000"):
        return ""
    return s


def lan_cfg(cfg=None) -> dict:
    """Đọc các khoá REAL_LAN_* từ dict cấu hình `cloudphone.conf`."""
    c = cfg if isinstance(cfg, dict) else {}

    def _bool(key, default):
        raw = str(c.get(key, "")).strip().lower()
        if raw == "":
            return default
        return raw not in ("0", "false", "off", "no")

    def _float(key, default, lo=5.0, hi=3600.0):
        try:
            v = float(c.get(key, default) or default)
            return max(lo, min(hi, v))
        except (TypeError, ValueError):
            return default

    ports = []
    raw_ports = str(c.get("REAL_LAN_PORTS") or DEFAULT_PORT)
    for tok in re.split(r"[,;\s]+", raw_ports):
        if tok.isdigit():
            p = int(tok)
            if 1 <= p <= 65535 and p not in ports:
                ports.append(p)
    if not ports:
        ports = [DEFAULT_PORT]

    subnets = [x.strip() for x in re.split(r"[,;\n]+", str(c.get("REAL_LAN_SUBNETS") or "")) if x.strip()]
    hosts = [x.strip() for x in re.split(r"[,;\n]+", str(c.get("REAL_LAN_HOSTS") or "")) if x.strip()]

    emu = str(c.get("EMU") or "").strip().lower()
    is_mc = str(c.get("MAY_CHINH") or "").strip().lower() in ("1", "true", "yes", "on")
    # 15/12b · #186/#187: Chỉ tự bật quét Box P30 LAN trên máy chủ máy thật (EMU=none hoặc chưa khai EMU, không phải MAY_CHINH).
    # Máy chủ CloudPhone (EMU=mumu/ld/memu) chung mạng LAN 192.168.1.0/24 KHÔNG tự quét cổng 5555 để tránh tranh chấp ADB & tạo hàng loạt unauthorized với máy chủ máy thật (trừ khi ghi rõ REAL_LAN=1).
    default_on = (not emu or emu == "none") and (not is_mc)

    return {
        "on": _bool("REAL_LAN", default_on),
        "subnets": subnets,
        "hosts": hosts,
        "ports": ports,
        "scan_s": _float("REAL_LAN_SCAN_S", DEFAULT_SCAN_S, lo=15.0, hi=1800.0),
        "prefer_lan": _bool("REAL_LAN_PREFER", False),
        "auto_tcpip": _bool("REAL_LAN_AUTO_TCPIP", True),
    }


# ---------------------------------------------------------------------------
# Phân tích mạng LAN cục bộ (ipconfig / arp -a / ip addr / ip neigh)
# ---------------------------------------------------------------------------

def _is_usable_lan_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.IPv4Address(ip_str)
    except ValueError:
        return False
    if ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified or ip.is_reserved:
        return False
    return ip.is_private


def parse_ipconfig(text: str) -> list:
    """Phân tích output `ipconfig` (Windows) -> [{"name", "ip", "mask", "cidr"}]. Bỏ adapter ảo (WSL/Hyper-V/Docker/VPN)."""
    out = []
    cur_name = ""
    cur_ip = ""
    cur_mask = ""
    cur_gw = False

    def flush():
        nonlocal cur_name, cur_ip, cur_mask, cur_gw
        if cur_name and cur_ip and _is_usable_lan_ip(cur_ip):
            low = cur_name.lower()
            if not any(kw in low for kw in VIRTUAL_ADAPTER_KW):
                try:
                    net = ipaddress.IPv4Network(f"{cur_ip}/{cur_mask or '255.255.255.0'}", strict=False)
                    # Kẹp tối đa /24 để không bao giờ quét 65.534 IP trên mạng /16
                    if net.prefixlen < 24:
                        net = ipaddress.IPv4Network(f"{cur_ip}/24", strict=False)
                    out.append({
                        "name": cur_name.strip().rstrip(":"),
                        "ip": cur_ip,
                        "mask": cur_mask or "255.255.255.0",
                        "cidr": str(net),
                        "has_gw": cur_gw,
                    })
                except ValueError:
                    pass
        cur_ip = ""
        cur_mask = ""
        cur_gw = False

    for raw in (text or "").splitlines():
        ln = raw.rstrip()
        if ln and not ln[0].isspace() and ln.endswith(":"):
            flush()
            cur_name = ln[:-1].strip()
            continue
        m_ip = re.search(r"IPv4[^:]*:\s*(\d{1,3}(?:\.\d{1,3}){3})", ln, re.I)
        if m_ip:
            cur_ip = m_ip.group(1)
            continue
        m_mk = re.search(r"Subnet Mask[^:]*:\s*(\d{1,3}(?:\.\d{1,3}){3})", ln, re.I)
        if m_mk:
            cur_mask = m_mk.group(1)
            continue
        if re.search(r"Default Gateway[^:]*:\s*\d{1,3}\.", ln, re.I):
            cur_gw = True
    flush()
    # Ưu tiên adapter có gateway (mạng LAN chính) trước
    out.sort(key=lambda x: (not x.get("has_gw"), x["ip"]))
    return out


def parse_arp(text: str) -> list:
    """Phân tích `arp -a` (Windows) hoặc `ip neigh` (Linux) -> danh sách IPv4 nội bộ đang sống (bỏ broadcast/multicast)."""
    ips = []
    seen = set()
    for raw in (text or "").splitlines():
        s = raw.strip()
        if not s or s.lower().startswith("interface:"):
            continue
        m = re.match(r"^(\d{1,3}(?:\.\d{1,3}){3})\b", s)
        if not m:
            continue
        ip_s = m.group(1)
        if ip_s in seen or not _is_usable_lan_ip(ip_s):
            continue
        # Bỏ địa chỉ broadcast .255 / .0 và dòng FAILED/INCOMPLETE
        if ip_s.endswith(".255") or ip_s.endswith(".0"):
            continue
        low = s.lower()
        if "ff-ff-ff-ff-ff-ff" in low or "ff:ff:ff:ff:ff:ff" in low or "incomplete" in low or "failed" in low:
            continue
        seen.add(ip_s)
        ips.append(ip_s)
    return ips


def detect_local_adapters() -> list:
    """Lấy danh sách card mạng LAN cục bộ thật trên máy chủ này."""
    if WIN:
        try:
            r = subprocess.run(["ipconfig"], capture_output=True, timeout=8, creationflags=NW, stdin=subprocess.DEVNULL)
            out = (r.stdout or b"").decode("utf-8", "replace")
            adapters = parse_ipconfig(out)
            if adapters:
                return adapters
        except Exception:
            pass
    else:
        try:
            r = subprocess.run(["ip", "-o", "-4", "addr", "show"], capture_output=True, timeout=8, stdin=subprocess.DEVNULL)
            txt = (r.stdout or b"").decode("utf-8", "replace")
            res = []
            for ln in txt.splitlines():
                m = re.search(r"^\d+:\s+(\S+)\s+inet\s+(\d+\.\d+\.\d+\.\d+)/(\d+)", ln.strip())
                if not m:
                    continue
                ifname, ip_s, pfx = m.group(1), m.group(2), int(m.group(3))
                if not _is_usable_lan_ip(ip_s):
                    continue
                if any(kw in ifname.lower() for kw in VIRTUAL_ADAPTER_KW):
                    continue
                net = ipaddress.IPv4Network(f"{ip_s}/{max(24, pfx)}", strict=False)
                res.append({"name": ifname, "ip": ip_s, "mask": str(net.netmask), "cidr": str(net), "has_gw": True})
            if res:
                return res
        except Exception:
            pass
    # Fallback nhẹ bằng UDP socket (không gửi gói ra ngoài)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(1.0)
        s.connect(("8.8.8.8", 80))
        ip_s = s.getsockname()[0]
        s.close()
        if _is_usable_lan_ip(ip_s):
            net = ipaddress.IPv4Network(f"{ip_s}/24", strict=False)
            return [{"name": "LAN", "ip": ip_s, "mask": "255.255.255.0", "cidr": str(net), "has_gw": True}]
    except Exception:
        pass
    return []


def detect_arp_ips() -> list:
    """Đọc bảng ARP của hệ điều hành để lấy nhanh các thiết bị vừa hoạt động trong LAN."""
    cmd = ["arp", "-a"] if WIN else ["ip", "neigh"]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=8, creationflags=NW, stdin=subprocess.DEVNULL)
        return parse_arp((r.stdout or b"").decode("utf-8", "replace"))
    except Exception:
        return []


def detect_p30_serial_ports() -> list:
    """Windows (chỉ đọc): phát hiện cổng COM điều khiển Box P30 (chip CH340 / CP210x / USB-SERIAL) để hiển thị chẩn đoán."""
    if not WIN:
        return []
    ps_cmd = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
        "Get-CimInstance Win32_PnPEntity -Filter \"Name LIKE '%(COM%'\" -ErrorAction SilentlyContinue | "
        "ForEach-Object { $_.Name }"
    )
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
            capture_output=True, timeout=10, creationflags=NW, stdin=subprocess.DEVNULL,
        )
        out = (r.stdout or b"").decode("utf-8", "replace")
    except Exception:
        return []
    ports = []
    for ln in out.splitlines():
        s = ln.strip()
        if not s:
            continue
        if re.search(r"CH340|CH341|CP210|USB[- ]SERIAL|FTDI|PROLIFIC", s, re.I):
            ports.append(s)
    return ports


def parse_range_spec(spec: str, default_ports=(DEFAULT_PORT,), max_hosts=MAX_SCAN_HOSTS) -> list:
    """Mở rộng 1 chuỗi địa chỉ/dải IP -> [(ip, port), ...].
    Hỗ trợ:
      - '192.168.1.50'
      - '192.168.1.50:5556'
      - '192.168.1.0/24'
      - '192.168.1.50-192.168.1.80'
      - '192.168.1.50-80'
    """
    s = str(spec or "").strip()
    if not s or s.lower() == "auto":
        return []
    ports = list(default_ports or (DEFAULT_PORT,))
    out = []

    # ip:port đơn lẻ
    m_hp = LAN_TARGET_RX.match(s)
    if m_hp:
        ip_s, p = m_hp.group(1), int(m_hp.group(2))
        if _is_usable_lan_ip(ip_s) and 1 <= p <= 65535:
            return [(ip_s, p)]
        return []

    # CIDR a.b.c.d/24
    if "/" in s:
        try:
            net = ipaddress.IPv4Network(s, strict=False)
            if net.num_addresses > max_hosts + 2:
                # Kẹp về /24 quanh địa chỉ đã nhập để tránh quét quá lớn
                ip0 = s.split("/", 1)[0]
                net = ipaddress.IPv4Network(f"{ip0}/24", strict=False)
            for host in net.hosts():
                ip_s = str(host)
                if _is_usable_lan_ip(ip_s):
                    for p in ports:
                        out.append((ip_s, p))
                        if len(out) >= max_hosts:
                            return out
        except ValueError:
            return []
        return out

    # Dải a.b.c.10-a.b.c.50 hoặc a.b.c.10-50
    if "-" in s:
        a, b = [x.strip() for x in s.split("-", 1)]
        try:
            ip_a = ipaddress.IPv4Address(a)
            if "." not in b and b.isdigit():
                octs = a.split(".")
                ip_b = ipaddress.IPv4Address(".".join(octs[:3] + [b]))
            else:
                ip_b = ipaddress.IPv4Address(b)
            lo, hi = int(ip_a), int(ip_b)
            if lo > hi:
                lo, hi = hi, lo
            for n in range(lo, min(hi + 1, lo + max_hosts)):
                ip_s = str(ipaddress.IPv4Address(n))
                if _is_usable_lan_ip(ip_s):
                    for p in ports:
                        out.append((ip_s, p))
                        if len(out) >= max_hosts:
                            return out
        except ValueError:
            return []
        return out

    # IP đơn lẻ a.b.c.d
    if _is_usable_lan_ip(s):
        return [(s, p) for p in ports]
    return []


def expand_targets(cfg=None, known_hosts=(), arp_ips=(), adapters=None, own_ips=None,
                   include_subnets=True, max_hosts=MAX_SCAN_HOSTS) -> list:
    """Tổng hợp danh sách (ip, port) cần kiểm tra cổng mở — luôn loại IP của chính máy chủ & loopback."""
    lc = lan_cfg(cfg)
    ports = lc["ports"]
    if adapters is None and include_subnets and (not lc["subnets"] or any(x.lower() == "auto" for x in lc["subnets"])):
        adapters = detect_local_adapters()
    own = set(own_ips or ())
    for ad in (adapters or ()):
        if ad.get("ip"):
            own.add(ad["ip"])

    res = []
    seen = set()

    def add(ip_s, p):
        if not ip_s or ip_s in own or not _is_usable_lan_ip(ip_s):
            return
        k = (ip_s, int(p))
        if k not in seen and len(res) < max_hosts:
            seen.add(k)
            res.append(k)

    # 1. Các máy LAN đã từng thấy (nhanh nhất)
    for h in (known_hosts or ()):
        for ip_s, p in parse_range_spec(h, ports, max_hosts):
            add(ip_s, p)
    # 2. Danh sách REAL_LAN_HOSTS cấu hình tay
    for h in lc["hosts"]:
        for ip_s, p in parse_range_spec(h, ports, max_hosts):
            add(ip_s, p)
    # 3. Các máy đang có trong bảng ARP
    for ip_s in (arp_ips or ()):
        for p in ports:
            add(ip_s, p)
    # 4. Quét toàn dải subnet (cấu hình tay hoặc tự dò LAN cục bộ)
    if include_subnets:
        subs = lc["subnets"]
        use_auto = (not subs) or any(x.lower() == "auto" for x in subs)
        for spec in subs:
            if spec.lower() == "auto":
                continue
            for ip_s, p in parse_range_spec(spec, ports, max_hosts):
                add(ip_s, p)
        if use_auto:
            for ad in (adapters or ()):
                for ip_s, p in parse_range_spec(ad.get("cidr", ""), ports, max_hosts):
                    add(ip_s, p)
    return res


# ---------------------------------------------------------------------------
# Thăm dò cổng TCP 5555 song song + adb connect
# ---------------------------------------------------------------------------

def _tcp_open(ip_s: str, port: int, timeout: float = DEFAULT_CONNECT_TIMEOUT) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        return s.connect_ex((ip_s, int(port))) == 0
    except OSError:
        return False
    finally:
        try:
            s.close()
        except OSError:
            pass


def probe_open_ports(targets: list, timeout: float = DEFAULT_CONNECT_TIMEOUT,
                     workers: int = DEFAULT_WORKERS, probe_fn=None) -> list:
    """Quét song song danh sách (ip, port) -> trả các cặp đang MỞ cổng ADB TCP."""
    if not targets:
        return []
    fn = probe_fn or (lambda ip_s, p: _tcp_open(ip_s, p, timeout))
    n_workers = max(1, min(int(workers or DEFAULT_WORKERS), len(targets)))
    opened = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=n_workers) as ex:
        futs = {ex.submit(fn, ip_s, p): (ip_s, p) for ip_s, p in targets}
        for f in concurrent.futures.as_completed(futs):
            try:
                if f.result():
                    opened.append(futs[f])
            except Exception:
                pass
    opened.sort(key=lambda x: (tuple(int(o) for o in x[0].split(".")), x[1]))
    return opened


# ---------------------------------------------------------------------------
# Lưu / đọc bảng ánh xạ nguyên tử `logs/real-lan-map.json` & `real-lan-hosts.json`
# ---------------------------------------------------------------------------

def default_map_path(home: str = None) -> str:
    b = home or os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(b, "logs", "real-lan-map.json")


def default_hosts_path(home: str = None) -> str:
    b = home or os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(b, "logs", "real-lan-hosts.json")


def load_map(map_path: str = None) -> dict:
    """Đọc `real-lan-map.json` có đệm mtime để gọi siêu nhanh trong `cpapi` / `bluestream` / `cloudphoned`."""
    p = map_path or default_map_path()
    try:
        st = os.stat(p)
        sig = (st.st_mtime_ns, st.st_size)
    except OSError:
        return {"by_serial": {}, "by_target": {}}
    with _LOCK:
        hit = _MAP_CACHE.get(p)
        if hit and hit[0] == sig:
            return hit[1]
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            d = {}
        data = {
            "by_serial": d.get("by_serial") if isinstance(d.get("by_serial"), dict) else {},
            "by_target": d.get("by_target") if isinstance(d.get("by_target"), dict) else {},
        }
    except Exception:
        data = {"by_serial": {}, "by_target": {}}
    with _LOCK:
        _MAP_CACHE[p] = (sig, data)
    return data


def save_map(map_path: str, by_serial: dict, by_target: dict = None) -> bool:
    """Ghi nguyên tử bảng ánh xạ serial <-> ADB target (chỉ ghi khi nội dung đổi)."""
    p = map_path or default_map_path()
    if by_target is None:
        by_target = {}
        for sr, info in (by_serial or {}).items():
            if not isinstance(info, dict):
                continue
            for k in ("target", "lan_target"):
                t = info.get(k)
                if t and is_lan_target(t):
                    by_target[t] = sr
    payload = {"v": 1, "by_serial": by_serial or {}, "by_target": by_target}
    cur = load_map(p)
    if cur.get("by_serial") == payload["by_serial"] and cur.get("by_target") == payload["by_target"]:
        return True
    try:
        os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
        tmp = p + f".tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.flush()
        os.replace(tmp, p)
        with _LOCK:
            _MAP_CACHE.pop(p, None)
        return True
    except OSError:
        return False


def load_known_hosts(hosts_path: str = None) -> list:
    p = hosts_path or default_hosts_path()
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, list):
            return [str(x) for x in d if is_lan_target(str(x))]
    except Exception:
        pass
    return []


def save_known_hosts(hosts_path: str, hosts: list) -> bool:
    p = hosts_path or default_hosts_path()
    clean = sorted({str(x) for x in (hosts or ()) if is_lan_target(str(x))})
    if clean == load_known_hosts(p):
        return True
    try:
        os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
        tmp = p + f".tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(clean, f, ensure_ascii=False, indent=1)
        os.replace(tmp, p)
        return True
    except OSError:
        return False


def resolve_target(serial: str, map_path: str = None) -> str:
    """Dịch serial gốc trong kho (vd `R58M24VYL5W`) sang địa chỉ ADB đang hoạt động (`R58M24VYL5W` nếu USB hoặc `192.168.1.50:5555` nếu Box P30 LAN)."""
    sr = str(serial or "").strip()
    if not sr:
        return sr
    if is_lan_target(sr):
        return sr
    m = load_map(map_path)
    rec = m.get("by_serial", {}).get(sr)
    if isinstance(rec, dict):
        tgt = str(rec.get("target") or "").strip()
        if tgt and is_real_adb_id(tgt):
            return tgt
    return sr


def device_info_from_map(serial: str, map_path: str = None) -> dict:
    """Đọc thông tin kết nối đã lưu của 1 serial (`via`, `target`, `ip`, `port`, `mac`) từ `real-lan-map.json`."""
    sr = str(serial or "").strip()
    m = load_map(map_path)
    rec = m.get("by_serial", {}).get(sr)
    return dict(rec) if isinstance(rec, dict) else {}


# ---------------------------------------------------------------------------
# Giao tiếp ADB + nhận diện serial thật & hợp nhất USB / LAN
# ---------------------------------------------------------------------------

def default_adb_exe(home: str = None) -> str:
    b = home or os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
    cand = os.path.join(b, "platform-tools", "adb.exe" if WIN else "adb")
    if os.path.isfile(cand):
        return cand
    return shutil.which("adb") or "adb"


def _adb_env(home: str = None) -> dict:
    e = dict(os.environ, ADB_LOCAL_TRANSPORT_MAX_PORT="5553")
    if home:
        pt = os.path.join(home, "platform-tools")
        if os.path.isdir(pt):
            e["PATH"] = pt + os.pathsep + e.get("PATH", "")
    return e


def _default_adb_run(adb_exe: str, home: str = None):
    env = _adb_env(home)

    def _run(args, timeout=15):
        try:
            r = subprocess.run(
                [adb_exe] + list(args),
                capture_output=True, timeout=timeout,
                creationflags=NW, stdin=subprocess.DEVNULL, env=env,
            )
            out = ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")
            return r.returncode, out
        except subprocess.TimeoutExpired:
            return 124, "timeout"
        except Exception as e:
            return 1, str(e)

    return _run


def parse_adb_devices(text: str) -> list:
    """Phân tích `adb devices -l` -> [{"target", "state", "model", "via", "tid"}], bỏ giả lập cục bộ."""
    rows = []
    for raw in (text or "").splitlines():
        s = raw.strip()
        if not s or s.startswith("*") or s.lower().startswith("list of devices") or s.lower().startswith("adb "):
            continue
        p = s.split()
        if len(p) < 2:
            continue
        tgt, st = p[0], p[1]
        if st == "no" and len(p) > 2 and p[2].startswith("permissions"):
            st = "no permissions"
        if not is_real_adb_id(tgt):
            continue
        get = lambda k: next((x.split(":", 1)[1] for x in p[2:] if x.startswith(k + ":")), "")
        via = "lan" if is_lan_target(tgt) else "usb"
        rows.append({
            "target": tgt,
            "state": st,
            "model": get("model").replace("_", "-")[:40],
            "tid": get("transport_id")[:10],
            "via": via,
        })
    return rows


_LAN_PROBE_SH = (
    "echo @@sr=$(getprop ro.serialno); "
    "echo @@bsr=$(getprop ro.boot.serialno); "
    "echo @@model=$(getprop ro.product.model); "
    "echo @@qemu=$(getprop ro.kernel.qemu); "
    "echo @@eth=$(ip -o -4 addr show eth0 2>/dev/null | head -n1); "
    "echo @@mac=$(cat /sys/class/net/eth0/address 2>/dev/null || cat /sys/class/net/wlan0/address 2>/dev/null)"
)


def parse_lan_probe(text: str) -> dict:
    kv = {}
    for ln in (text or "").splitlines():
        m = re.match(r"\s*@@([a-z]+)=(.*)$", ln)
        if m:
            kv[m.group(1)] = m.group(2).strip()
    sr = kv.get("sr") or kv.get("bsr") or ""
    if not is_valid_hw_serial(sr) and is_valid_hw_serial(kv.get("bsr", "")):
        sr = kv["bsr"]
    eth_ip = ""
    m_ip = re.search(r"\binet\s+(\d{1,3}(?:\.\d{1,3}){3})", kv.get("eth") or "")
    if m_ip:
        eth_ip = m_ip.group(1)
    return {
        "hw_serial": sr if is_valid_hw_serial(sr) else "",
        "model": (kv.get("model") or "").strip().replace("_", "-")[:40],
        "qemu": (kv.get("qemu") or "").strip() == "1",
        "eth0": eth_ip,
        "mac": normalize_mac(kv.get("mac") or ""),
    }


_NET_PROBE_SH = (
    "echo @@eth=$(ip -o -4 addr show eth0 2>/dev/null | head -n1); "
    "echo @@eth1=$(ip -o -4 addr show eth1 2>/dev/null | head -n1); "
    "echo @@usb=$(ip -o -4 addr show usb0 2>/dev/null | head -n1); "
    "echo @@rndis=$(ip -o -4 addr show rndis0 2>/dev/null | head -n1); "
    "echo @@ncm=$(ip -o -4 addr show ncm0 2>/dev/null | head -n1); "
    "echo @@anyeth=$(ip -o -4 addr show 2>/dev/null | grep -E '^[0-9]+: (eth[0-9]+|usb[0-9]+|rndis[0-9]+|ncm[0-9]+|enx[0-9a-fA-F]+)' | head -n1); "
    "echo @@wlan=$(ip -o -4 addr show wlan0 2>/dev/null | head -n1); "
    "echo @@ethlink=$(ip -o link show 2>/dev/null | grep -E '^[0-9]+: (eth[0-9]+|usb[0-9]+|rndis[0-9]+|ncm[0-9]+|enx[0-9a-fA-F]+):' | head -n4 | tr '\\n' ';'); "
    "echo @@wifi_on=$(settings get global wifi_on 2>/dev/null | head -n1); "
    "echo @@route=$(ip route get 8.8.8.8 2>/dev/null | head -n1); "
    "echo @@tcpport=$(getprop service.adb.tcp.port 2>/dev/null | head -n1); "
    "echo @@usbstate=$(getprop sys.usb.state 2>/dev/null | head -n1); "
    "echo @@board=$(getprop ro.product.board 2>/dev/null | head -n1); "
    "echo @@bl=$(getprop ro.bootloader 2>/dev/null | head -n1)"
)


def parse_phone_net(text: str) -> dict:
    """14/12n · #158/#161/#173/#178 · Phân tích kết quả dò mạng trên điện thoại thật (dây LAN eth0/eth1/usb0/ncm0/enx* vs Wi-Fi wlan0 + trạng thái USB/ADB TCP)."""
    kv = {}
    for ln in (text or "").splitlines():
        m = re.match(r"\s*@@([a-z0-9_]+)=(.*)$", ln)
        if m:
            kv[m.group(1)] = m.group(2).strip()

    def _ip(s):
        m = re.search(r"\binet\s+(\d{1,3}(?:\.\d{1,3}){3})", s or "")
        return m.group(1) if m else ""

    eth0 = _ip(kv.get("eth")) or _ip(kv.get("eth1")) or _ip(kv.get("usb")) or _ip(kv.get("rndis")) or _ip(kv.get("ncm")) or _ip(kv.get("anyeth"))
    wlan0 = _ip(kv.get("wlan"))
    route_line = kv.get("route") or ""
    m_dev = re.search(r"\bdev\s+(\S+)", route_line)
    route_dev = m_dev.group(1) if m_dev else ""

    eth_if = ""
    m_if = re.search(r"\b(eth\d+|usb\d+|rndis\d+|ncm\d+|enx[0-9a-fA-F]+):", kv.get("ethlink") or "")
    if m_if:
        eth_if = m_if.group(1)
    elif eth0:
        if _ip(kv.get("eth")):
            eth_if = "eth0"
        elif _ip(kv.get("eth1")):
            eth_if = "eth1"
        elif _ip(kv.get("usb")):
            eth_if = "usb0"
        elif _ip(kv.get("rndis")):
            eth_if = "rndis0"
        elif _ip(kv.get("ncm")):
            eth_if = "ncm0"
        else:
            m_a = re.search(r"^\d+:\s+(\S+)", kv.get("anyeth") or "")
            eth_if = (m_a.group(1).rstrip(":") if m_a else "eth0")

    eth_prefixes = ("eth", "usb", "rndis", "ncm", "enx")
    if eth0 and (not route_dev or route_dev.startswith(eth_prefixes)):
        net_via = "lan"
    elif route_dev.startswith(eth_prefixes):
        net_via = "lan"
    elif eth0 and not wlan0:
        net_via = "lan"
    elif wlan0 or route_dev.startswith("wlan"):
        net_via = "wifi"
    elif route_dev:
        net_via = "mobile"
    else:
        net_via = "none"

    wifi_raw = (kv.get("wifi_on") or "").strip()
    tcp_raw = (kv.get("tcpport") or "").strip()
    tcp_port = int(tcp_raw) if tcp_raw.isdigit() and 1 <= int(tcp_raw) <= 65535 else 0
    return {
        "net_via": net_via,
        "eth0": eth0,
        "wlan0": wlan0,
        "route_dev": route_dev,
        "eth_if": eth_if,
        "wifi_on": wifi_raw not in ("0", "false"),
        "adb_tcp_port": tcp_port,
        "usb_state": (kv.get("usbstate") or "").strip(),
        "hw_board": (kv.get("board") or "").strip(),
        "hw_bootloader": (kv.get("bl") or "").strip(),
    }


def probe_phone_net(target: str, adb_exe: str = None, home: str = None, run_fn=None) -> dict:
    """14/12j · #158/#161 · Kiểm tra điện thoại thật có đang nhận mạng dây LAN (eth0/eth1/usb0) hay đang dùng Wi-Fi."""
    run = run_fn or _default_adb_run(adb_exe or default_adb_exe(home), home)
    try:
        rc, out = run(["-s", target, "shell", _NET_PROBE_SH], timeout=8)
        if rc == 0 and "@@eth=" in (out or ""):
            return parse_phone_net(out)
    except Exception:
        pass
    return {"net_via": "none", "eth0": "", "wlan0": "", "route_dev": "", "eth_if": "", "wifi_on": True}


def ensure_phone_lan(target: str, port: int = DEFAULT_PORT, allow_tcpip: bool = True,
                     adb_exe: str = None, home: str = None, run_fn=None) -> dict:
    """14/12j · #158/#161 · Tự động dò & kích hoạt mạng LAN cho điện thoại Box P30:
      1. Nếu thấy giao diện Ethernet (eth0/eth1/usb0) nhưng chưa có IP → thử kéo interface UP + xin DHCP (khi có root).
      2. Nếu máy đang mất mạng hoàn toàn (net_via=='none') và Wi-Fi đang tắt → bật lại Wi-Fi dự phòng.
      3. Nếu máy đang cắm USB và allow_tcpip=True → bật sẵn ADB TCP/IP (cổng 5555) để khi gạt Box P30 sang OTG/LAN máy tự nối ngay.
      Trả dict mở rộng từ probe_phone_net kèm `tcpip_ok`, `tcpip_msg`, `lan_hint`.
    """
    run = run_fn or _default_adb_run(adb_exe or default_adb_exe(home), home)
    info = probe_phone_net(target, adb_exe=adb_exe, home=home, run_fn=run)

    # 1) Có giao diện Ethernet nhưng chưa nhận IPv4 -> thử kích hoạt
    eth_if = info.get("eth_if") or ""
    if eth_if and not info.get("eth0"):
        try:
            run(["-s", target, "shell",
                 f"svc ethernet enable 2>/dev/null; ip link set {eth_if} up 2>/dev/null; "
                 f"su -c 'svc ethernet enable 2>/dev/null; ip link set {eth_if} up; ndc interface setcfg {eth_if} up 2>/dev/null; dhcpcd -n {eth_if} 2>/dev/null; dhclient {eth_if} 2>/dev/null' 2>/dev/null; true"],
                timeout=12)
            time.sleep(1.5)
            info = probe_phone_net(target, adb_exe=adb_exe, home=home, run_fn=run)
        except Exception:
            pass

    # 2) Nếu vẫn mất mạng hoàn toàn & Wi-Fi đang tắt -> bật Wi-Fi để máy không bị mất mạng khi đang ở chế độ USB
    if info.get("net_via") == "none" and not info.get("wifi_on", True):
        try:
            run(["-s", target, "shell", "svc wifi enable 2>/dev/null; true"], timeout=8)
            time.sleep(1.5)
            info = probe_phone_net(target, adb_exe=adb_exe, home=home, run_fn=run)
        except Exception:
            pass

    # 3) Bật sẵn ADB LAN cổng 5555 cho máy đang cắm USB (chuyển sang OTG/LAN là tự kết nối ngay)
    tcpip_ok = False
    tcpip_msg = ""
    cur_tcp = int(info.get("adb_tcp_port") or 0)
    if cur_tcp == int(port or DEFAULT_PORT):
        tcpip_ok = True
        tcpip_msg = f"Đã mở sẵn ADB LAN cổng {cur_tcp}"
    elif allow_tcpip and not is_lan_target(target):
        try:
            r_tcp = enable_phone_lan_adb(target, port=port, adb_exe=adb_exe, home=home, run_fn=run)
            tcpip_ok = bool(r_tcp.get("ok"))
            tcpip_msg = str(r_tcp.get("msg") or "")
            if tcpip_ok:
                info["adb_tcp_port"] = int(port or DEFAULT_PORT)
        except Exception as e:
            tcpip_msg = str(e)

    hint = ""
    if info.get("net_via") == "lan":
        hint = f"Đã nhận dây LAN ({info.get('eth0') or info.get('eth_if') or 'eth0'})"
    elif eth_if and not info.get("eth0"):
        hint = (f"Đã thấy card dây LAN ({eth_if}) nhưng chưa nhận IP từ Router/DHCP "
                "— kiểm tra dây mạng LAN Box P30 cắm chung Router DHCP với máy chủ")
    elif info.get("net_via") == "wifi":
        hint = (f"Đang dùng Wi-Fi ({info.get('wlan0') or 'wlan0'}), chưa thấy card LAN eth0 "
                "— Box P30 đang ở chế độ USB-PC (bấm đúp 2 lần nút OTG/USB trên mặt Box P30 hoặc rút cáp USB khỏi PC để chuyển sang OTG/LAN)")
    else:
        hint = ("Chưa có mạng (không thấy eth0 và chưa nối Wi-Fi) "
                "— đèn LAN trên Box P30 sáng nhưng Box vẫn đang ở chế độ USB-PC nên mạch OTG/LAN chưa cấp vào điện thoại; "
                "đã bật sẵn ADB LAN 5555, bấm đúp 2 lần nút OTG/USB trên mặt Box P30 (hoặc rút cáp USB nối Box→PC, giữ nguyên nguồn + dây LAN) để máy nhận eth0 & lên web!")

    out = dict(info)
    out["tcpip_ok"] = tcpip_ok
    out["tcpip_msg"] = tcpip_msg
    out["lan_hint"] = hint
    return out


def _probe_lan_target(target: str, run_fn, ttl: float = 300.0) -> dict:
    now_t = time.time()
    with _LOCK:
        hit = _META_CACHE.get(target)
        if hit and now_t - hit.get("ts", 0) < ttl:
            return hit
    code, out = run_fn(["-s", target, "shell", _LAN_PROBE_SH], timeout=8)
    if code != 0 or "@@sr=" not in out:
        return {}
    meta = parse_lan_probe(out)
    meta["ts"] = now_t
    with _LOCK:
        _META_CACHE[target] = meta
    return meta


def list_unified(adb_exe: str = None, home: str = None, cfg=None, map_path: str = None,
                 run_fn=None, cleanup_offline: bool = True) -> dict:
    """Đọc `adb devices -l`, ánh xạ thiết bị LAN -> serial phần cứng bền vững, gộp trùng USB+LAN,
    ghi `logs/real-lan-map.json`.
    Trả về `{canonical_serial: {"state", "model", "via", "target", "ip", "port", "mac", "usb_target", "lan_target"}}`.
    """
    lc = lan_cfg(cfg)
    mp = map_path or default_map_path(home)
    run = run_fn or _default_adb_run(adb_exe or default_adb_exe(home), home)

    code, out = run(["devices", "-l"], timeout=15)
    raw_rows = parse_adb_devices(out if code == 0 else "")

    old_map = load_map(mp)
    old_by_target = old_map.get("by_target") or {}
    old_by_serial = old_map.get("by_serial") or {}

    usb_rows = [r for r in raw_rows if r["via"] == "usb"]
    lan_rows = [r for r in raw_rows if r["via"] == "lan"]

    # Thăm dò song song các thiết bị LAN đang ở trạng thái device để lấy ro.serialno / MAC / model
    lan_metas = {}
    online_lan = [r["target"] for r in lan_rows if r["state"] == "device"]
    if online_lan:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(16, len(online_lan))) as ex:
            futs = {ex.submit(_probe_lan_target, t, run): t for t in online_lan}
            for f in concurrent.futures.as_completed(futs):
                t = futs[f]
                try:
                    lan_metas[t] = f.result() or {}
                except Exception:
                    lan_metas[t] = {}

    # Xoá cache meta cho các target LAN đã offline / mất
    live_lan_set = set(online_lan)
    with _LOCK:
        for k in list(_META_CACHE):
            if k not in live_lan_set:
                _META_CACHE.pop(k, None)

    # Phát hiện trường hợp nhiều máy LAN cùng báo 1 ro.serialno giả/trùng (ROM box chưa đổi serial)
    hw_counts = {}
    for t, meta in lan_metas.items():
        if meta.get("qemu"):
            continue
        hw = meta.get("hw_serial") or ""
        if hw:
            hw_counts[hw] = hw_counts.get(hw, 0) + 1

    # Dọn các kết nối LAN bị offline kéo dài (≥ 2 lượt) để ADB không tích tụ máy chết
    if cleanup_offline:
        cur_off = {r["target"] for r in lan_rows if r["state"] == "offline"}
        with _LOCK:
            oc = _SCAN_STATE["offline_cnt"]
            for k in list(oc):
                if k not in cur_off:
                    oc.pop(k, None)
            to_drop = []
            for t in cur_off:
                oc[t] = oc.get(t, 0) + 1
                if oc[t] >= 2:
                    to_drop.append(t)
                    oc.pop(t, None)
        for t in to_drop:
            try:
                run(["disconnect", t], timeout=6)
            except Exception:
                pass

    unified = {}
    new_by_serial = dict(old_by_serial)
    new_by_target = dict(old_by_target)

    # 1. Nạp máy USB trước
    for r in usb_rows:
        sr = r["target"]
        unified[sr] = {
            "state": r["state"],
            "model": r["model"],
            "via": "usb",
            "target": sr,
            "usb_target": sr,
            "lan_target": "",
            "ip": "",
            "port": 0,
            "mac": "",
        }

    # 2. Nạp & gộp máy LAN (Box P30 OTG/LAN)
    live_known_hosts = []
    for r in lan_rows:
        tgt = r["target"]
        st = r["state"]
        ip_s, port_n = split_lan_target(tgt)
        meta = lan_metas.get(tgt) or {}
        if meta.get("qemu"):
            continue
        if st == "device":
            live_known_hosts.append(tgt)

        hw = meta.get("hw_serial") or ""
        mac = meta.get("mac") or ""
        if hw and hw_counts.get(hw, 0) == 1:
            canon = hw
        elif st != "device" and old_by_target.get(tgt):
            canon = old_by_target[tgt]
        elif mac:
            canon = f"lan-{mac}"
        else:
            canon = tgt

        model = r["model"] or meta.get("model") or ""
        if canon in unified:
            # Cùng 1 máy vật lý đang nối cả USB lẫn LAN -> gộp thành 1 dòng (không tạo máy trùng!)
            u = unified[canon]
            u["lan_target"] = tgt
            u["ip"] = ip_s
            u["port"] = port_n
            if mac:
                u["mac"] = mac
            if not u["model"] and model:
                u["model"] = model
            if u["state"] == "device" and st == "device":
                u["via"] = "usb+lan"
                u["target"] = tgt if lc["prefer_lan"] else u["usb_target"]
            elif st == "device":
                u["state"] = "device"
                u["via"] = "lan"
                u["target"] = tgt
            # (nếu USB đang 'device' còn LAN 'offline' -> giữ nguyên USB!)
        else:
            unified[canon] = {
                "state": st,
                "model": model,
                "via": "lan",
                "target": tgt,
                "usb_target": "",
                "lan_target": tgt,
                "ip": ip_s,
                "port": port_n,
                "mac": mac,
            }

    # 3. Cập nhật bảng ánh xạ bền vững (xóa ánh xạ cũ nếu máy đã chuyển IP mới)
    now_i = int(time.time())
    for canon, info in unified.items():
        if info["via"] in ("lan", "usb+lan") and info["state"] == "device":
            # Nếu máy trước đó có IP khác, gỡ ánh xạ by_target cũ
            prev = new_by_serial.get(canon)
            if isinstance(prev, dict) and prev.get("lan_target") and prev["lan_target"] != info["lan_target"]:
                new_by_target.pop(prev["lan_target"], None)
            new_by_serial[canon] = {
                "target": info["target"],
                "via": info["via"],
                "lan_target": info["lan_target"],
                "ip": info["ip"],
                "port": info["port"],
                "mac": info["mac"],
                "model": info["model"],
                "ts": now_i,
            }
            if info["lan_target"]:
                new_by_target[info["lan_target"]] = canon
        elif info["via"] == "usb" and info["state"] == "device":
            # Máy đang cắm USB trực tiếp -> đảm bảo resolve_target trả về serial USB (không trỏ sang IP LAN cũ đã chết)
            if canon in new_by_serial:
                prev = dict(new_by_serial[canon])
                prev["target"] = canon
                prev["via"] = "usb"
                prev["ts"] = now_i
                new_by_serial[canon] = prev

    save_map(mp, new_by_serial, new_by_target)
    if live_known_hosts:
        hp = default_hosts_path(home)
        merged_hosts = sorted(set(load_known_hosts(hp)) | set(live_known_hosts))
        save_known_hosts(hp, merged_hosts)

    return unified


def disconnect_lan_targets(adb_exe: str = None, home: str = None, run_fn=None, only_states=None) -> list:
    """15/12b · #186/#187 · Ngắt các kết nối ADB LAN (IP:port mạng nội bộ, KHÔNG BAO GIỜ đụng 127.0.0.1/localhost/emulator-* hay USB).
    Dùng trên máy chủ CloudPhone (EMU!=none) khi tắt REAL_LAN để gỡ các máy Box P30 từng nối nhầm, tránh tranh chấp cổng 5555 với máy chủ máy thật.
    """
    run = run_fn or _default_adb_run(adb_exe or default_adb_exe(home), home)
    code, out = run(["devices", "-l"], timeout=12)
    if code != 0:
        return []
    allow = set(only_states) if only_states else None
    dropped = []
    for r in parse_adb_devices(out):
        if r.get("via") != "lan" or not is_lan_target(r.get("target")):
            continue
        if allow is not None and r.get("state") not in allow:
            continue
        tgt = r["target"]
        try:
            run(["disconnect", tgt], timeout=6)
            dropped.append(tgt)
        except Exception:
            pass
    return dropped


def scan_and_connect(cfg=None, adb_exe: str = None, home: str = None, full: bool = True,
                     extra_specs=(), run_fn=None, probe_fn=None, log=None) -> dict:
    """Quét mạng LAN (Box P30) tìm các máy mở cổng ADB TCP (5555...) và gọi `adb connect`.
    Trả về {"scanned": int, "open": [...], "connected": [...], "already": [...], "failed": [...], "adapters": [...]}.
    """
    lc = lan_cfg(cfg)
    log_fn = log or (lambda *a: None)
    run = run_fn or _default_adb_run(adb_exe or default_adb_exe(home), home)

    adapters = detect_local_adapters() if full else []
    arp_ips = detect_arp_ips()
    known = load_known_hosts(default_hosts_path(home))

    cfg_use = dict(cfg) if isinstance(cfg, dict) else {}
    if extra_specs:
        prev_h = str(cfg_use.get("REAL_LAN_HOSTS") or "")
        cfg_use["REAL_LAN_HOSTS"] = ",".join([prev_h] + [str(x) for x in extra_specs if x])

    targets = expand_targets(
        cfg_use,
        known_hosts=known,
        arp_ips=arp_ips,
        adapters=adapters if full else (),
        include_subnets=full,
    )

    # Đọc danh sách đang kết nối sẵn trong ADB để không gọi lại adb connect vô ích
    _, out_dev = run(["devices", "-l"], timeout=12)
    cur_rows = {r["target"]: r["state"] for r in parse_adb_devices(out_dev) if r["via"] == "lan"}

    opened = probe_open_ports(targets, probe_fn=probe_fn)
    # 14/12n · #173/#178: Lượt 2 sau quét toàn dải LAN — lượt 1 đã làm nóng bảng ARP Windows, quét lại ngay các IP vừa xuất hiện trong ARP với timeout dài hơn (1.2s) để không bao giờ sót máy Box P30 vừa nhận DHCP!
    arp_after = arp_ips
    if full and probe_fn is None:
        try:
            arp_after = detect_arp_ips()
            own_set = {ad.get("ip") for ad in (adapters or ()) if ad.get("ip")}
            seen_open = set(opened)
            ports_use = lc["ports"]
            retry_targets = [
                (ip_s, p) for ip_s in arp_after
                if ip_s not in own_set
                for p in ports_use
                if (ip_s, p) not in seen_open
            ]
            if retry_targets:
                extra_open = probe_open_ports(retry_targets, timeout=1.2, workers=min(32, len(retry_targets)))
                if extra_open:
                    opened = sorted(set(opened) | set(extra_open), key=lambda x: (tuple(int(o) for o in x[0].split(".")), x[1]))
        except Exception:
            pass
    already, connected, failed, unauth = [], [], [], []
    to_connect = []
    for ip_s, p in opened:
        tgt = f"{ip_s}:{p}"
        st_cur = cur_rows.get(tgt)
        if st_cur == "device":
            already.append(tgt)
        elif st_cur == "unauthorized":
            # 15/12b: Không spam adb connect liên tục lên máy đang unauthorized (vừa vô ích vừa dễ đánh văng phiên của máy chủ khác)
            unauth.append(tgt)
        else:
            to_connect.append(tgt)

    if to_connect:
        def _conn(tgt):
            if cur_rows.get(tgt) == "offline":
                run(["disconnect", tgt], timeout=5)
            rc, o = run(["connect", tgt], timeout=6)
            low = (o or "").lower()
            ok = rc == 0 and ("connected to" in low or "already connected" in low) and "cannot" not in low and "failed" not in low
            return tgt, ok, (o or "").strip()

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(16, len(to_connect))) as ex:
            for tgt, ok, msg in ex.map(_conn, to_connect):
                if ok:
                    connected.append(tgt)
                else:
                    failed.append((tgt, msg[:120]))

    if connected:
        log_fn(f"[reallan] 🌐 đã nối thêm {len(connected)} máy Box P30 LAN: {', '.join(connected[:8])}"
               + (f" (+{len(connected) - 8})" if len(connected) > 8 else ""))
        hp = default_hosts_path(home)
        save_known_hosts(hp, list(set(known) | set(connected) | set(already)))

    return {
        "scanned": len(targets),
        "arp_count": len(arp_after),
        "open": [f"{ip}:{p}" for ip, p in opened],
        "connected": connected,
        "already": already,
        "unauth": unauth,
        "failed": failed,
        "adapters": adapters,
    }


def scan_if_due(cfg=None, adb_exe: str = None, home: str = None, run_fn=None, probe_fn=None, log=None) -> dict:
    """Gọi định kỳ từ `cloudphoned` (30 giây / lần):
      - Lượt nhanh (mỗi 25s): kiểm các máy đã biết + ARP (~0,2 giây).
      - Lượt đầy đủ (mỗi REAL_LAN_SCAN_S = 60s): quét cả dải mạng LAN tìm máy Box P30 mới (~1,5 giây).
    """
    lc = lan_cfg(cfg)
    if not lc["on"]:
        return {"skipped": True}
    now_t = time.time()
    do_full = (now_t - _SCAN_STATE["last_full"]) >= lc["scan_s"]
    do_fast = (now_t - _SCAN_STATE["last_fast"]) >= 25.0
    if not do_full and not do_fast:
        return {"skipped": True}
    if do_full:
        _SCAN_STATE["last_full"] = now_t
    _SCAN_STATE["last_fast"] = now_t
    return scan_and_connect(cfg=cfg, adb_exe=adb_exe, home=home, full=do_full,
                            run_fn=run_fn, probe_fn=probe_fn, log=log)


# ---------------------------------------------------------------------------
# Bật ADB qua LAN (5555) bền vững cho điện thoại Box P30 đang cắm USB
# ---------------------------------------------------------------------------

def enable_phone_lan_adb(target: str, port: int = DEFAULT_PORT, adb_exe: str = None,
                         home: str = None, run_fn=None) -> dict:
    """Bật ADB qua mạng LAN (cổng 5555) cho 1 điện thoại thật (đang cắm USB hoặc LAN trên Box P30):
      1. Tắt tự thu hồi quyền gỡ lỗi USB sau 7 ngày (`adb_allowed_connection_time 0`).
      2. Nếu máy đã root (Magisk): ghi cờ `/data/adb/cb_lan_adb` (chứa số cổng) để `cbguard` tự giữ mở cổng 5555 sau mỗi lần khởi động lại.
      3. Nếu đang cắm USB: chạy `adb -s <target> tcpip <port>` để mở ngay cổng 5555.
      4. Đọc địa chỉ IP hiện tại của máy (`eth0` / `usb0` / `wlan0`).
    """
    p = max(1, min(65535, int(port or DEFAULT_PORT)))
    run = run_fn or _default_adb_run(adb_exe or default_adb_exe(home), home)

    run(["-s", target, "shell", "settings put global adb_allowed_connection_time 0"], timeout=10)
    run(["-s", target, "shell", f"setprop persist.adb.tcp.port {p} 2>/dev/null; true"], timeout=8)

    # Kiểm tra root & đặt cờ bền vững cho cbguard
    persistent = False
    _, out_id = run(["-s", target, "shell", "su -c id"], timeout=10)
    if "uid=0" in (out_id or ""):
        _, out_mk = run(
            ["-s", target, "shell", f"su -c 'mkdir -p /data/adb && echo {p} > /data/adb/cb_lan_adb && chmod 644 /data/adb/cb_lan_adb && echo OK'"],
            timeout=12,
        )
        persistent = "OK" in (out_mk or "")

    # Đọc IP + kiểm cổng ADB TCP hiện tại trước khi gọi tcpip (tránh restart adbd không cần thiết nếu cổng đã mở đúng!)
    _, out_ip = run(
        ["-s", target, "shell", "echo @@tcp=$(getprop service.adb.tcp.port 2>/dev/null); for i in eth0 eth1 usb0 ncm0 wlan0; do ip -o -4 addr show $i 2>/dev/null; done"],
        timeout=10,
    )
    ip_found, iface_found, cur_tcp = "", "", 0
    for ln in (out_ip or "").splitlines():
        if ln.strip().startswith("@@tcp="):
            v_t = ln.strip().split("=", 1)[1].strip()
            if v_t.isdigit():
                cur_tcp = int(v_t)
            continue
        m = re.search(r"^\d+:\s+(\S+)\s+inet\s+(\d{1,3}(?:\.\d{1,3}){3})", ln.strip())
        if m and _is_usable_lan_ip(m.group(2)):
            iface_found, ip_found = m.group(1), m.group(2)
            break

    tcpip_ok = True
    tcpip_msg = ""
    already_open = (cur_tcp == p)
    if not is_lan_target(target) and not already_open:
        rc, o = run(["-s", target, "tcpip", str(p)], timeout=12)
        tcpip_ok = (rc == 0) or ("restarting in tcp mode" in (o or "").lower())
        tcpip_msg = (o or "").strip()
        if tcpip_ok:
            # 14/12l · #166: tcpip khởi động lại adbd ~1–2s → đợi máy lên lại hẳn để bước kiểm root/ẩn root ngay sau đó không bị device offline
            try:
                run(["-s", target, "wait-for-device"], timeout=8)
                for _ in range(6):
                    rc_chk, o_chk = run(["-s", target, "shell", "echo cbok"], timeout=5)
                    if rc_chk == 0 and "cbok" in (o_chk or ""):
                        break
                    time.sleep(0.4)
            except Exception:
                pass

    msg = f"Đã mở sẵn ADB LAN cổng {p}" if already_open else f"Đã bật ADB LAN cổng {p}"
    if persistent:
        msg += " (bền vững qua khởi động lại nhờ Magisk/cbguard)"
    if ip_found:
        msg += f" · IP {iface_found}: {ip_found}:{p}"
    elif not tcpip_ok:
        msg = f"Lỗi bật tcpip {p}: {tcpip_msg[:120]}"

    return {
        "ok": tcpip_ok,
        "already_open": already_open,
        "port": p,
        "ip": ip_found,
        "iface": iface_found,
        "persistent_root": persistent,
        "msg": msg,
    }


def connect_lan_target(target: str, adb_exe: str = None, home: str = None, run_fn=None, timeout: int = 8) -> tuple:
    """17/12r4 · #214: Gọi `adb connect <ip:port>` cho 1 mục tiêu LAN hợp lệ → `(ok: bool, out: str)`."""
    tgt = str(target or "").strip()
    if not is_lan_target(tgt):
        return False, "not-lan-target"
    run = run_fn or _default_adb_run(adb_exe or default_adb_exe(home), home)
    rc, o = run(["connect", tgt], timeout=timeout)
    low = (o or "").lower()
    ok = rc == 0 and ("connected to" in low or "already connected" in low) and "cannot" not in low and "failed" not in low
    return ok, (o or "").strip()


def try_persist_lan_adb(sh_fn, port: int = DEFAULT_PORT) -> dict:
    """17/12r4 · #214 · 02/01r3 · #170: Trước khi reboot máy LAN, kiểm đĩa trước (nếu cổng 5555 đã nằm trên đĩa thì không setprop để khỏi lộ lại trong bộ nhớ),
    rồi ghi cờ `/data/adb/cb_lan_adb` nếu có root và đọc lại → `{'status': 'ok'|'no', 'persist': bool, 'persist_port': str, 'cb_lan_adb': str, 'disk': bool}`."""
    p = max(1, min(65535, int(port or DEFAULT_PORT)))
    disk_ok = False
    if p == 5555:
        try:
            dr = sh_fn('echo @@disk=$(su -c "grep -c persist.adb.tcp.port..5555 /data/property/persistent_properties" 2>/dev/null)', 10)
            draw = str(dr[1] if isinstance(dr, tuple) else (dr or ""))
        except Exception:
            draw = ""
        for ln in draw.splitlines():
            m = re.match(r"\s*@@disk=(.*)$", ln)
            if m:
                dv = m.group(1).strip()
                disk_ok = dv.isdigit() and int(dv) >= 1
                break
    set_part = "" if disk_ok else f"setprop persist.adb.tcp.port {p} 2>/dev/null; "
    cmd = (
        f"{set_part}"
        f"if su -c id 2>/dev/null | grep -q uid=0; then "
        f"su -c 'mkdir -p /data/adb && echo {p} > /data/adb/cb_lan_adb && chmod 644 /data/adb/cb_lan_adb' 2>/dev/null; fi; "
        "echo @@p=$(getprop persist.adb.tcp.port 2>/dev/null); "
        "echo @@f=$(cat /data/adb/cb_lan_adb 2>/dev/null || su -c 'cat /data/adb/cb_lan_adb' 2>/dev/null)"
    )
    try:
        r = sh_fn(cmd, 12)
        raw = str(r[1] if isinstance(r, tuple) else (r or ""))
    except Exception:
        raw = ""
    kv = {}
    for ln in raw.splitlines():
        m = re.match(r"\s*@@([a-z]+)=(.*)$", ln)
        if m:
            kv[m.group(1)] = m.group(2).strip()
    p_val = kv.get("p", "")
    f_val = kv.get("f", "")
    ok = disk_ok or (p_val.isdigit() and 1 <= int(p_val) <= 65535) or (f_val.isdigit() and 1 <= int(f_val) <= 65535)
    return {
        "status": "ok" if ok else "no",
        "persist": bool(ok),
        "persist_port": p_val,
        "cb_lan_adb": f_val,
        "disk": bool(disk_ok),
    }


_USB_SEG_RX = re.compile(r"^([A-Za-z][A-Za-z0-9_]*)\(([^()]*)\)$")
_USB_SR_RX = re.compile(r"^[A-Za-z0-9._-]{3,64}$")
_USB_PORT_RX = re.compile(r"Port_#(\d+)", re.I)

_USB_TOPO_PS = (
    "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
    "$ErrorActionPreference='SilentlyContinue';"
    "$want=@{};"
    "foreach($s in ($env:CB_SRS -split ',')){$t=$s.Trim();if($t){$want[$t.ToLowerInvariant()]=$true}};"
    "if($want.Count -eq 0){'{\"devs\":[],\"parents\":{}}';exit 0};"
    "$keys=@('DEVPKEY_Device_LocationPaths','DEVPKEY_Device_LocationInfo','DEVPKEY_Device_Parent',"
    "'DEVPKEY_Device_LastKnownParent','DEVPKEY_Device_LastArrivalDate');"
    "function Get-Props([string]$iid){"
    "$m=@{};foreach($p in @(Get-PnpDeviceProperty -InstanceId $iid -KeyName $keys -ErrorAction SilentlyContinue)){$m[$p.KeyName]=$p.Data};"
    "return $m};"
    "$devs=@();$parents=@{};"
    "$all=@(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object {$_.InstanceId -like 'USB\\VID_*' -and $_.InstanceId -notlike '*&MI_*'});"
    "foreach($d in $all){"
    "$id=[string]$d.InstanceId;$parts=$id -split '\\\\';"
    "if($parts.Length -lt 3){continue};"
    "$tail=$parts[$parts.Length-1];"
    "if(-not $want.ContainsKey($tail.ToLowerInvariant())){continue};"
    "$pm=Get-Props $id;$arr='';$ad=$pm['DEVPKEY_Device_LastArrivalDate'];"
    "if($ad -is [datetime]){$arr=$ad.ToUniversalTime().ToString('o')}elseif($ad){$arr=[string]$ad};"
    "$pr=[string]$pm['DEVPKEY_Device_Parent'];$lkp=[string]$pm['DEVPKEY_Device_LastKnownParent'];"
    "$devs+=@{id=$id;sr=$tail;present=[bool]$d.Present;lp=$pm['DEVPKEY_Device_LocationPaths'];"
    "li=[string]$pm['DEVPKEY_Device_LocationInfo'];parent=$pr;lkp=$lkp;arr=$arr};"
    "$cur=if($pr){$pr}else{$lkp};"
    "for($lv=0;$lv -lt 8 -and $cur;$lv++){"
    "if($parents.ContainsKey($cur)){break};"
    "$ppm=Get-Props $cur;$ppr=[string]$ppm['DEVPKEY_Device_Parent'];$plkp=[string]$ppm['DEVPKEY_Device_LastKnownParent'];"
    "$parents[$cur]=@{lp=$ppm['DEVPKEY_Device_LocationPaths'];li=[string]$ppm['DEVPKEY_Device_LocationInfo'];parent=$ppr;lkp=$plkp};"
    "$cur=if($ppr){$ppr}else{$plkp}"
    "}};"
    "@{devs=@($devs);parents=$parents}|ConvertTo-Json -Compress -Depth 5"
)


def usb_path_key(path: str) -> tuple:
    """17/12r13 · #235 (hàm thuần): Đổi LocationPath USB Windows thành tuple (tên_đoạn, số) để sort đúng thứ tự cây cổng."""
    if not isinstance(path, str):
        return ()
    s = path.strip()
    if not s:
        return ()
    parts = s.split("#")
    out = []
    for seg in parts:
        m = _USB_SEG_RX.match(seg.strip())
        if not m:
            return ()
        name = m.group(1).upper()
        arg = m.group(2).strip()
        if name == "PCI":
            try:
                num = int(arg, 16)
            except ValueError:
                num = sum(ord(c) for c in arg) if arg else 0
        else:
            try:
                num = int(arg, 10)
            except ValueError:
                num = sum(ord(c) for c in arg) if arg else 0
        out.append((name, num))
    return tuple(out)


def usb_host_prefix(path) -> str:
    """17/12r13 · #235 (hàm thuần): Phần path tới hết đoạn USB(n) ĐẦU TIÊN sau USBROOT(...) — cổng host mà cáp box cắm vào."""
    if not isinstance(path, str):
        return ""
    s = path.strip()
    if not s:
        return ""
    parts = [p.strip() for p in s.split("#") if p.strip()]
    root_idx = -1
    for i, seg in enumerate(parts):
        up = seg.upper()
        if up.startswith("USBROOT(") and up.endswith(")"):
            root_idx = i
            break
    if root_idx < 0:
        return ""
    for j in range(root_idx + 1, len(parts)):
        up = parts[j].upper()
        if up.startswith("USB(") and up.endswith(")"):
            return "#".join(parts[:j + 1])
    return ""


def _usb_pick_lp(val) -> str:
    if isinstance(val, str):
        s = val.strip()
        return s if "USBROOT(" in s.upper() else ""
    if isinstance(val, (list, tuple)):
        for item in val:
            if isinstance(item, str):
                s = item.strip()
                if "USBROOT(" in s.upper():
                    return s
    return ""


def _usb_port_from_li(val) -> int:
    m = _USB_PORT_RX.search(str(val or ""))
    if not m:
        return 0
    try:
        v = int(m.group(1))
        return v if v > 0 else 0
    except ValueError:
        return 0


def usb_build_path(dev_props: dict, parents: dict = None) -> str:
    """17/12r13 · #235 (hàm thuần): Lấy LocationPath chứa USBROOT, hoặc dựng đệ quy (tối đa 8 tầng) từ cha + Port_#nnnn."""
    pmap = parents if isinstance(parents, dict) else {}
    pmap_low = {str(k).strip().lower(): v for k, v in pmap.items() if k is not None}

    def _build(props, depth, seen):
        if not isinstance(props, dict) or depth > 8:
            return ""
        for k in ("LocationPaths", "lp", "DEVPKEY_Device_LocationPaths", "path"):
            p0 = _usb_pick_lp(props.get(k))
            if p0:
                return p0
        port = 0
        for k in ("LocationInfo", "li", "DEVPKEY_Device_LocationInfo"):
            port = _usb_port_from_li(props.get(k))
            if port > 0:
                break
        if port <= 0 or depth >= 8:
            return ""
        cand_parents = []
        for k in ("Parent", "parent", "DEVPKEY_Device_Parent", "LastKnownParent", "lkp", "DEVPKEY_Device_LastKnownParent"):
            v = props.get(k)
            if isinstance(v, str) and v.strip():
                cand_parents.append(v.strip())
        for pid in cand_parents:
            plow = pid.lower()
            if plow in seen:
                continue
            pnode = pmap.get(pid) if pid in pmap else pmap_low.get(plow)
            if pnode is None:
                continue
            if isinstance(pnode, str):
                pp = _usb_pick_lp(pnode)
                if pp:
                    return f"{pp}#USB({port})"
            elif isinstance(pnode, dict):
                pp = _build(pnode, depth + 1, seen | {plow})
                if pp:
                    return f"{pp}#USB({port})"
        return ""

    return _build(dev_props, 0, frozenset())


def _parse_arr_ts(val) -> float:
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val or "").strip()
    if not s:
        return 0.0
    m_ms = re.search(r"/Date\((-?\d+)", s)
    if m_ms:
        try:
            return float(m_ms.group(1)) / 1000.0
        except ValueError:
            return 0.0
    try:
        iso = s[:-1] + "+00:00" if s.endswith(("Z", "z")) else s
        iso = re.sub(r"(\.\d{6})\d+", r"\1", iso)
        return datetime.datetime.fromisoformat(iso).timestamp()
    except Exception:
        return 0.0


def collect_usb_topo(serials, run_ps=None, timeout: int = 45) -> dict:
    """17/12r13 · #235: Đọc cây cổng USB (kể cả thiết bị non-present) qua Get-PnpDevice trên Windows.
    Truyền danh sách serial qua biến môi trường CB_SRS (không nội suy lệnh). Mọi lỗi -> {}, không raise.
    """
    try:
        if run_ps is None and os.name != "nt":
            return {}
        want_map = {}
        for raw in (serials or ()):
            s = str(raw or "").strip()
            if not s or not _USB_SR_RX.fullmatch(s):
                continue
            low = s.lower()
            if low not in want_map:
                want_map[low] = s
        if not want_map:
            return {}
        env = dict(os.environ, CB_SRS=",".join(want_map.values()))
        if run_ps is not None:
            raw_out = run_ps(_USB_TOPO_PS, env)
            if isinstance(raw_out, (bytes, bytearray)):
                out = raw_out.decode("utf-8", "replace")
            else:
                out = str(raw_out or "")
        else:
            r = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _USB_TOPO_PS],
                capture_output=True, timeout=timeout, creationflags=NW, stdin=subprocess.DEVNULL, env=env,
            )
            out = (r.stdout or b"").decode("utf-8", "replace")
        out = out.strip()
        if not out:
            return {}
        payload = json.loads(out)
        if not isinstance(payload, dict):
            return {}
        devs_raw = payload.get("devs")
        if isinstance(devs_raw, dict):
            devs_list = [devs_raw]
        elif isinstance(devs_raw, list):
            devs_list = devs_raw
        else:
            devs_list = []
        parents = payload.get("parents") if isinstance(payload.get("parents"), dict) else {}

        best = {}
        best_rank = {}
        for item in devs_list:
            if not isinstance(item, dict):
                continue
            dev_id = str(item.get("id") or "").strip()
            if "&MI_" in dev_id.upper():
                continue
            sr_raw = str(item.get("sr") or "").strip()
            if not sr_raw and "\\" in dev_id:
                sr_raw = dev_id.rsplit("\\", 1)[-1].strip()
            canon = want_map.get(sr_raw.lower())
            if not canon:
                continue
            path = usb_build_path(item, parents)
            present = bool(item.get("present"))
            arr_raw = item.get("arr")
            arr_ts = _parse_arr_ts(arr_raw)
            rank = (1 if present else 0, arr_ts, 1 if path else 0)
            if canon not in best_rank or rank > best_rank[canon]:
                best_rank[canon] = rank
                best[canon] = {
                    "path": path,
                    "present": present,
                    "arr": arr_raw if arr_raw is not None else "",
                    "id": dev_id,
                }
        return best
    except Exception:
        return {}


def default_usb_topo_path(home: str = None) -> str:
    b = home or os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(b, "logs", "real-usb-topo.json")


def load_usb_topo(path: str = None) -> dict:
    p = path or default_usb_topo_path()
    empty = {"v": 1, "t": 0, "by_path": {}, "by_sr": {}}
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            return empty
        by_path = d.get("by_path") if isinstance(d.get("by_path"), dict) else {}
        by_sr = d.get("by_sr") if isinstance(d.get("by_sr"), dict) else {}
        try:
            t_v = int(d.get("t") or 0)
        except (TypeError, ValueError):
            t_v = 0
        return {"v": 1, "t": t_v, "by_path": by_path, "by_sr": by_sr}
    except Exception:
        return empty


def save_usb_topo(path: str, data: dict) -> bool:
    p = path or default_usb_topo_path()
    if not isinstance(data, dict):
        return False
    payload = {
        "v": 1,
        "t": int(data.get("t") or 0),
        "by_path": data.get("by_path") if isinstance(data.get("by_path"), dict) else {},
        "by_sr": data.get("by_sr") if isinstance(data.get("by_sr"), dict) else {},
    }
    try:
        os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
        tmp = p + f".tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.flush()
        os.replace(tmp, p)
        return True
    except OSError:
        return False


def merge_usb_topo(old: dict, fresh: dict, now=None) -> dict:
    """17/12r13 · #235 (hàm thuần): Gộp kết quả dò cổng USB mới vào file đệm cũ.
    - Serial chuyển sang path mới → xoá by_path[path_cũ] nếu còn trỏ serial này.
    - Path mới từng thuộc serial khác (bo bị thay khe) → serial cũ mất path khỏi by_sr.
    """
    now_i = int(time.time() if now is None else now)
    old_d = old if isinstance(old, dict) else {}
    by_path = {
        str(k): dict(v) for k, v in (old_d.get("by_path") or {}).items()
        if isinstance(k, str) and k.strip() and isinstance(v, dict)
    }
    by_sr = {
        str(k): str(v) for k, v in (old_d.get("by_sr") or {}).items()
        if isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip()
    }
    try:
        t_out = int(old_d.get("t") or 0)
    except (TypeError, ValueError):
        t_out = 0

    changed = False
    for sr_k, info in (fresh or {}).items():
        sr = str(sr_k or "").strip()
        if not sr:
            continue
        if isinstance(info, dict):
            path = str(info.get("path") or "").strip()
        elif isinstance(info, str):
            path = info.strip()
        else:
            path = ""
        if not path:
            continue
        old_path = by_sr.get(sr)
        if old_path and old_path != path:
            rec_old = by_path.get(old_path)
            if isinstance(rec_old, dict) and rec_old.get("sr") == sr:
                by_path.pop(old_path, None)
        prev_rec = by_path.get(path)
        if isinstance(prev_rec, dict):
            prev_sr = prev_rec.get("sr")
            if prev_sr and prev_sr != sr and by_sr.get(prev_sr) == path:
                by_sr.pop(prev_sr, None)
        by_path[path] = {"sr": sr, "t": now_i}
        by_sr[sr] = path
        changed = True

    if changed:
        t_out = now_i
    return {"v": 1, "t": t_out, "by_path": by_path, "by_sr": by_sr}


def usb_slot_order(topo: dict, serials, n_slots: int = 20, rev: bool = False) -> dict:
    """17/12r13 · #235 (hàm thuần): Xếp thứ tự khe thật theo cây cổng USB cùng host_prefix đa số."""
    sr_set = {str(s).strip() for s in (serials or ()) if str(s or "").strip()}
    if not isinstance(topo, dict) or not sr_set:
        return {"by_sr": {}, "n_paths": 0, "complete": False, "host": ""}
    by_path = topo.get("by_path") if isinstance(topo.get("by_path"), dict) else {}
    by_sr_t = topo.get("by_sr") if isinstance(topo.get("by_sr"), dict) else {}

    # Tìm host_prefix chiếm đa số trong các serial thuộc box
    host_counts = {}
    for sr in sr_set:
        p = str(by_sr_t.get(sr) or "").strip()
        if not p:
            for bp, rec in by_path.items():
                if isinstance(rec, dict) and rec.get("sr") == sr:
                    p = bp
                    break
        if not p:
            continue
        hp = usb_host_prefix(p)
        if hp:
            host_counts[hp] = host_counts.get(hp, 0) + 1

    if not host_counts:
        return {"by_sr": {}, "n_paths": 0, "complete": False, "host": ""}

    host_prefix = sorted(host_counts.items(), key=lambda kv: (-kv[1], usb_path_key(kv[0]), kv[0]))[0][0]

    # Lấy TẤT CẢ by_path có cùng host_prefix (kể cả bo cũ không còn trong serials để giữ đúng khe trống)
    path_to_sr = {}
    for p, rec in by_path.items():
        if isinstance(p, str) and usb_host_prefix(p) == host_prefix:
            sr_v = str((rec or {}).get("sr") or "").strip() if isinstance(rec, dict) else ""
            path_to_sr[p] = sr_v
    for sr in sr_set:
        p = str(by_sr_t.get(sr) or "").strip()
        if p and usb_host_prefix(p) == host_prefix and p not in path_to_sr:
            path_to_sr[p] = sr

    host_paths = sorted(path_to_sr.keys(), key=lambda p: (usb_path_key(p), p))
    n = len(host_paths)
    if n > int(n_slots):
        return {"by_sr": {}, "n_paths": n, "complete": False, "host": host_prefix, "why": "too_many"}

    out_by_sr = {}
    for idx, p in enumerate(host_paths):
        rank = idx + 1
        slot = (n + 1 - rank) if rev else rank
        sr_v = path_to_sr.get(p) or ""
        if sr_v and sr_v in sr_set:
            out_by_sr[sr_v] = slot

    complete = (n == int(n_slots)) and all(sr in out_by_sr for sr in sr_set)
    return {"by_sr": out_by_sr, "n_paths": n, "complete": complete, "host": host_prefix}


def usb_suffix(path, host) -> str:
    """17/12r14 (hàm thuần): Phần path sau `host + "#"` (không khớp -> "")."""
    if not isinstance(path, str) or not isinstance(host, str):
        return ""
    p = path.strip()
    h = host.strip()
    if not p or not h:
        return ""
    prefix = h + "#"
    if p.upper().startswith(prefix.upper()):
        return p[len(prefix):]
    return ""


def default_usb_calib_path(home: str = None) -> str:
    b = home or os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(b, "logs", "real-usb-calib.json")


def load_usb_calib(path: str = None) -> dict:
    """17/12r14: Đọc bảng hiệu chỉnh số khe theo suffix USB (`logs/real-usb-calib.json`)."""
    p = path or default_usb_calib_path()
    empty = {"v": 1, "boxes": {}}
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            return empty
        raw_boxes = d.get("boxes") if isinstance(d.get("boxes"), dict) else {}
        boxes = {}
        for bid, bval in raw_boxes.items():
            if not isinstance(bid, str) or not bid.strip() or not isinstance(bval, dict):
                continue
            raw_bs = bval.get("by_suffix") if isinstance(bval.get("by_suffix"), dict) else {}
            by_suf = {}
            for sk, sv in raw_bs.items():
                if not isinstance(sk, str) or not sk.strip() or isinstance(sv, bool):
                    continue
                try:
                    sl = int(sv)
                except (TypeError, ValueError):
                    continue
                if sl >= 1:
                    by_suf[sk.strip()] = sl
            try:
                tv = int(bval.get("t") or 0)
            except (TypeError, ValueError):
                tv = 0
            boxes[bid.strip()] = {"by_suffix": by_suf, "t": tv}
        return {"v": 1, "boxes": boxes}
    except Exception:
        return empty


def save_usb_calib(path: str, data: dict) -> bool:
    """17/12r14: Ghi nguyên tử bảng hiệu chỉnh số khe theo suffix USB."""
    p = path or default_usb_calib_path()
    if not isinstance(data, dict):
        return False
    raw_boxes = data.get("boxes") if isinstance(data.get("boxes"), dict) else {}
    boxes = {}
    for bid, bval in raw_boxes.items():
        if not isinstance(bid, str) or not bid.strip() or not isinstance(bval, dict):
            continue
        raw_bs = bval.get("by_suffix") if isinstance(bval.get("by_suffix"), dict) else {}
        by_suf = {}
        for sk, sv in raw_bs.items():
            if not isinstance(sk, str) or not sk.strip() or isinstance(sv, bool):
                continue
            try:
                sl = int(sv)
            except (TypeError, ValueError):
                continue
            if sl >= 1:
                by_suf[sk.strip()] = sl
        try:
            tv = int(bval.get("t") or 0)
        except (TypeError, ValueError):
            tv = 0
        boxes[bid.strip()] = {"by_suffix": by_suf, "t": tv}
    payload = {"v": 1, "boxes": boxes}
    try:
        os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
        tmp = p + f".tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.flush()
        os.replace(tmp, p)
        return True
    except OSError:
        return False


def _usb_sr_path(topo: dict, sr: str) -> str:
    if not isinstance(topo, dict) or not sr:
        return ""
    by_sr_t = topo.get("by_sr") if isinstance(topo.get("by_sr"), dict) else {}
    p = str(by_sr_t.get(sr) or "").strip()
    if p:
        return p
    by_path = topo.get("by_path") if isinstance(topo.get("by_path"), dict) else {}
    for bp, rec in by_path.items():
        if isinstance(rec, dict) and rec.get("sr") == sr and isinstance(bp, str) and bp.strip():
            return bp.strip()
    return ""


def _usb_majority_host(topo: dict, serials) -> str:
    if not isinstance(topo, dict):
        return ""
    host_counts = {}
    for sr in serials:
        p = _usb_sr_path(topo, sr)
        if not p:
            continue
        hp = usb_host_prefix(p)
        if hp:
            host_counts[hp] = host_counts.get(hp, 0) + 1
    if not host_counts:
        return ""
    return sorted(host_counts.items(), key=lambda kv: (-kv[1], usb_path_key(kv[0]), kv[0]))[0][0]


def usb_slots_from_calib(topo: dict, calib_box, serials, n_slots: int = 20) -> dict:
    """17/12r14 (hàm thuần): Ánh xạ serial -> khe thật từ bảng hiệu chỉnh `by_suffix`.
    host = host_prefix đa số (như `usb_slot_order`); mỗi serial có path cùng host -> suffix -> by_suffix[suffix] (1..n_slots, không trùng).
    """
    n_sl = max(1, int(n_slots or 20))
    sr_set = {str(s).strip() for s in (serials or ()) if str(s or "").strip()}
    if not isinstance(topo, dict) or not sr_set:
        return {"by_sr": {}, "host": "", "n_paths": 0, "n_calib": 0}

    host_prefix = _usb_majority_host(topo, sr_set)
    if not host_prefix:
        return {"by_sr": {}, "host": "", "n_paths": 0, "n_calib": 0}

    by_path = topo.get("by_path") if isinstance(topo.get("by_path"), dict) else {}
    host_paths = set()
    for p in by_path:
        if isinstance(p, str) and usb_host_prefix(p) == host_prefix:
            host_paths.add(p)
    sr_paths = {}
    for sr in sr_set:
        p = _usb_sr_path(topo, sr)
        if p and usb_host_prefix(p) == host_prefix:
            host_paths.add(p)
            sr_paths[sr] = p

    raw_bs = {}
    if isinstance(calib_box, dict):
        if isinstance(calib_box.get("by_suffix"), dict):
            raw_bs = calib_box["by_suffix"]
        elif "by_suffix" not in calib_box and "t" not in calib_box:
            raw_bs = calib_box

    by_suf_ci = {}
    for sk, sv in raw_bs.items():
        if not isinstance(sk, str) or not sk.strip() or isinstance(sv, bool):
            continue
        try:
            sl = int(sv)
        except (TypeError, ValueError):
            continue
        if 1 <= sl <= n_sl:
            by_suf_ci[sk.strip().upper()] = sl

    out_by_sr = {}
    used_slots = set()
    for sr in sorted(sr_paths.keys(), key=lambda s: (usb_path_key(sr_paths[s]), sr_paths[s], s)):
        suf = usb_suffix(sr_paths[sr], host_prefix)
        if not suf:
            continue
        sl = by_suf_ci.get(suf.upper())
        if sl and sl not in used_slots:
            out_by_sr[sr] = sl
            used_slots.add(sl)

    return {
        "by_sr": out_by_sr,
        "host": host_prefix,
        "n_paths": len(host_paths),
        "n_calib": len(out_by_sr),
    }


_USB_TAIL_PORT_RX = re.compile(r"^USB\((\d+)\)$", re.I)


def usb_calib_infer(topo: dict, known_by_sr: dict, serials, n_slots: int = 20) -> dict:
    """17/12r14 (hàm thuần): Suy luận số khe các vị trí còn lại từ các điểm đã biết theo quy luật tuyến tính trên hub cha.
    - Gom vị trí theo hub cha (path bỏ đoạn cuối), số cổng = số trong đoạn `USB(n)` cuối.
    - Nhóm có >= 2 điểm đã biết và mọi điểm khớp `slot = a + s*cổng` (s = +1 hoặc -1) -> đoán các vị trí còn lại trong nhóm.
    - Nhóm có đúng 1 điểm: dùng s chung nếu mọi nhóm đã khớp đều cùng s.
    - Chỉ nhận dự đoán nằm trong 1..n_slots, chưa bị dùng, không trùng nhau.
    Trả về `{serial: slot}`.
    """
    n_sl = max(1, int(n_slots or 20))
    if not isinstance(topo, dict) or not isinstance(known_by_sr, dict) or not known_by_sr:
        return {}
    known = {}
    for sr_k, sl_v in known_by_sr.items():
        sr = str(sr_k or "").strip()
        if not sr or isinstance(sl_v, bool):
            continue
        try:
            sl = int(sl_v)
        except (TypeError, ValueError):
            continue
        if 1 <= sl <= n_sl:
            known[sr] = sl
    if not known:
        return {}

    sr_set = {str(s).strip() for s in (serials or ()) if str(s or "").strip()}
    all_check = sr_set | set(known.keys())
    host_prefix = _usb_majority_host(topo, all_check)

    groups = {}  # parent_hub -> {"known": [(port, slot)], "unknown": [(port, sr)]}
    for sr in sorted(all_check):
        p = _usb_sr_path(topo, sr)
        if not p:
            continue
        if host_prefix and usb_host_prefix(p) != host_prefix:
            continue
        parts = [seg.strip() for seg in p.split("#") if seg.strip()]
        if len(parts) < 2:
            continue
        m = _USB_TAIL_PORT_RX.match(parts[-1])
        if not m:
            continue
        port = int(m.group(1))
        hub = "#".join(parts[:-1]).upper()
        grp = groups.setdefault(hub, {"known": [], "unknown": []})
        if sr in known:
            grp["known"].append((port, known[sr]))
        elif sr in sr_set:
            grp["unknown"].append((port, sr))

    group_fit = {}  # hub -> (s, a)
    matched_slopes = set()
    for hub, grp in groups.items():
        pts = grp["known"]
        if len(pts) < 2:
            continue
        if len({pt[0] for pt in pts}) < 2:
            continue
        fit_pos = {sl - port for port, sl in pts}
        fit_neg = {sl + port for port, sl in pts}
        if len(fit_pos) == 1 and len(fit_neg) != 1:
            a = next(iter(fit_pos))
            group_fit[hub] = (1, a)
            matched_slopes.add(1)
        elif len(fit_neg) == 1 and len(fit_pos) != 1:
            a = next(iter(fit_neg))
            group_fit[hub] = (-1, a)
            matched_slopes.add(-1)

    common_s = next(iter(matched_slopes)) if len(matched_slopes) == 1 else None
    if common_s is not None:
        for hub, grp in groups.items():
            pts = grp["known"]
            if len(pts) == 1:
                p0, sl0 = pts[0]
                a = sl0 - common_s * p0
                group_fit[hub] = (common_s, a)

    used_slots = set(known.values())
    candidates = []
    pred_counts = {}
    for hub, (s, a) in group_fit.items():
        for port, sr in groups[hub]["unknown"]:
            pred = a + s * port
            if 1 <= pred <= n_sl and pred not in used_slots:
                candidates.append((sr, pred))
                pred_counts[pred] = pred_counts.get(pred, 0) + 1

    out = {}
    for sr, pred in candidates:
        if pred_counts.get(pred) == 1:
            out[sr] = pred
    return out


def _calib_for_box(usb_calib, bid: str):
    if not isinstance(usb_calib, dict):
        return None
    if isinstance(usb_calib.get("boxes"), dict):
        bx = usb_calib["boxes"].get(bid)
        return bx if isinstance(bx, dict) else None
    if bid in usb_calib and isinstance(usb_calib[bid], dict):
        return usb_calib[bid]
    if isinstance(usb_calib.get("by_suffix"), dict):
        return usb_calib
    return None


_SLOT_LABEL_RX = re.compile(r"#\s*(\d{1,3})\b")


def parse_slot_from_label(label: str) -> int:
    """17/12r1 · C2: Đọc số khe từ tên máy dạng 'S9 #13' / 'Box1 #7' → 13 (không có → 0)."""
    m = _SLOT_LABEL_RX.search(str(label or ""))
    if not m:
        return 0
    try:
        v = int(m.group(1))
        return v if 1 <= v <= 200 else 0
    except ValueError:
        return 0


def _norm_mac(mac: str) -> str:
    return re.sub(r"[^0-9a-f]", "", str(mac or "").lower())


def _ip_sort_key(ip: str, serial: str = ""):
    s = str(ip or "").strip().split(":", 1)[0]
    try:
        return (0, int(ipaddress.ip_address(s)), str(serial or ""))
    except ValueError:
        return (1, 0, str(serial or ""))


def box_slot_fix(slot: int, state: str, label: str = "") -> str:
    """17/12r1 · C2: Gợi ý sửa bằng tiếng Việt cho từng trạng thái khe Box P30."""
    st = str(state or "missing")
    tag = f" ({label})" if label else ""
    if st == "ok":
        return f"Khe {slot}{tag}: bình thường"
    if st == "missing":
        return f"Khe {slot}{tag}: không thấy trên LAN — kiểm dây mạng / rút cắm lại bo khe {slot}"
    if st == "usb_only":
        return f"Khe {slot}{tag}: chỉ có USB (chưa lên LAN) — bấm đúp nút OTG/LAN trên box hoặc bật ADB 5555 cho khe {slot}"
    if st == "unauthorized":
        return f"Khe {slot}{tag}: chưa cấp quyền ADB — cắm USB 1 lần bấm 'Luôn cho phép gỡ lỗi USB' hoặc chép adbkey"
    if st == "offline":
        return f"Khe {slot}{tag}: ADB offline — kiểm nguồn / rút cắm lại bo khe {slot} hoặc kiểm trùng IP DHCP"
    if st == "no_net":
        return f"Khe {slot}{tag}: không có mạng (eth0/Wi-Fi mất) — kiểm dây mạng LAN / Router DHCP cho khe {slot}"
    return f"Khe {slot}{tag}: lỗi ({st}) — kiểm tra lại bo khe {slot}"


def _classify_slot_state(seen_v) -> str:
    if not seen_v:
        return "missing"
    st = str(seen_v.get("state") or "")
    if st == "unauthorized":
        return "unauthorized"
    if st != "device":
        return "offline"
    via = str(seen_v.get("via") or "usb")
    if via == "usb":
        return "usb_only"
    nv = str(seen_v.get("net_via") or "")
    if nv == "none":
        return "no_net"
    return "ok"


def resolve_box_slots(boxes_cfg=None, seen_devs=None, db_devs=None, node_id: str = "", usb_topo=None, usb_calib=None) -> dict:
    """17/12r1 · C2 (+ 17/12r14 hiệu chỉnh khe USB thật): Ánh xạ các máy thật vào từng khe của từng Box
    (ưu tiên: map admin -> bảng hiệu chỉnh USB calib -> suy luận hub infer -> #N trong label -> IP LAN tăng dần).

    Trả về:
      {
        "boxes": [{id, name, node, slots, auto, ok, want, bad: [slot...], summary, usb, src_usb, items: [...]}],
        "by_serial": {serial: {box, box_name, slot, slot_state, auto, src, fix}},
        "metrics": {box_id: {want, ok, bad: [slot...]}}
      }
    """
    seen = dict(seen_devs or {})
    db_list = list(db_devs.values()) if isinstance(db_devs, dict) else list(db_devs or ())
    db_by_sr = {str(d.get("serial")): d for d in db_list if isinstance(d, dict) and d.get("serial")}

    # Gộp tất cả serial biết được trên máy chủ này (thấy qua ADB hoặc có trong kho real_devices)
    all_srs = sorted(set(seen.keys()) | set(db_by_sr.keys()))
    mac_to_sr = {}
    ip_to_sr = {}
    for sr in all_srs:
        sv = seen.get(sr) or {}
        mc = _norm_mac(sv.get("mac") or "")
        if len(mc) == 12:
            mac_to_sr[mc] = sr
        ip = str(sv.get("ip") or "").strip()
        if ip:
            ip_to_sr[ip] = sr
            ip_to_sr[f"{ip}:{sv.get('port') or 5555}"] = sr
        tgt = str(sv.get("target") or "").strip()
        if tgt:
            ip_to_sr[tgt] = sr

    raw_boxes = [b for b in (boxes_cfg or []) if isinstance(b, dict)]
    if node_id:
        raw_boxes = [b for b in raw_boxes if not b.get("node") or str(b.get("node")) == str(node_id)]
    if not raw_boxes:
        raw_boxes = [{
            "id": "box1",
            "name": "Box 1",
            "node": node_id or "",
            "slots": max(20, len(all_srs)) if all_srs else 20,
            "map": {},
        }]

    member_of = {}
    for idx, bx in enumerate(raw_boxes):
        bid = str(bx.get("id") or f"box{idx + 1}").strip()[:40] or f"box{idx + 1}"
        raw_mem = bx.get("members")
        if isinstance(raw_mem, list):
            for x in raw_mem:
                s = str(x).strip()
                if s and s not in member_of:
                    member_of[s] = bid

    used_srs = set()
    boxes_out = []
    by_serial = {}
    metrics = {}
    topo_t = int(usb_topo.get("t") or 0) if isinstance(usb_topo, dict) else 0

    for idx, bx in enumerate(raw_boxes):
        bid = str(bx.get("id") or f"box{idx + 1}").strip()[:40] or f"box{idx + 1}"
        bname = str(bx.get("name") or bid).strip()[:60] or bid
        raw_mem = bx.get("members")
        mem = [str(x).strip() for x in raw_mem if str(x).strip()] if isinstance(raw_mem, list) else []
        if mem:
            cand = [sr for sr in all_srs if member_of.get(sr) == bid]
        else:
            cand = [sr for sr in all_srs if sr not in member_of]
        try:
            n_slots = max(1, min(100, int(bx.get("slots") or 20)))
        except (TypeError, ValueError):
            n_slots = 20
        mp_raw = bx.get("map") if isinstance(bx.get("map"), dict) else {}
        slot_to_sr = {}
        slot_src = {}
        auto_slots = set()

        # 1. Gán khe theo map admin khai báo (serial, MAC hoặc IP:port)
        for k_s, val in mp_raw.items():
            try:
                sl = int(str(k_s).strip())
            except ValueError:
                continue
            if not (1 <= sl <= n_slots):
                continue
            v_str = str(val or "").strip()
            if not v_str:
                continue
            mc = _norm_mac(v_str)
            sr_hit = (
                v_str if (v_str in seen or v_str in db_by_sr)
                else mac_to_sr.get(mc) if len(mc) == 12
                else ip_to_sr.get(v_str) or v_str
            )
            slot_to_sr[sl] = sr_hit
            slot_src[sl] = "map"
            used_srs.add(sr_hit)

        # 2a. Chưa có map admin: ưu tiên bảng hiệu chỉnh USB thật (usb_calib), còn thiếu thì suy luận theo hub (infer)
        is_auto_box = not bool(mp_raw)
        calib_box = _calib_for_box(usb_calib, bid)
        t_calib = int(calib_box.get("t") or 0) if isinstance(calib_box, dict) else 0
        usb_meta = {"n_paths": 0, "calib": 0, "infer": 0, "complete": False, "t": topo_t, "t_calib": t_calib, "host": ""}
        rem_usb_count = 0
        if is_auto_box and isinstance(usb_topo, dict):
            rem_usb = [sr for sr in cand if sr not in used_srs]
            rem_usb_count = len(rem_usb)
            ucal = usb_slots_from_calib(usb_topo, calib_box, rem_usb, n_slots=n_slots)
            usb_meta["n_paths"] = int(ucal.get("n_paths") or 0)
            usb_meta["host"] = str(ucal.get("host") or "")
            calib_assigned = {}
            for sr, sl in sorted((ucal.get("by_sr") or {}).items(), key=lambda kv: (kv[1], kv[0])):
                if 1 <= sl <= n_slots and sl not in slot_to_sr and sr not in used_srs:
                    slot_to_sr[sl] = sr
                    slot_src[sl] = "usb"
                    used_srs.add(sr)
                    auto_slots.add(sl)
                    calib_assigned[sr] = sl
            if calib_assigned and any(sr not in used_srs for sr in rem_usb):
                inferred = usb_calib_infer(usb_topo, calib_assigned, rem_usb, n_slots=n_slots)
                for sr, sl in sorted(inferred.items(), key=lambda kv: (kv[1], kv[0])):
                    if 1 <= sl <= n_slots and sl not in slot_to_sr and sr not in used_srs:
                        slot_to_sr[sl] = sr
                        slot_src[sl] = "infer"
                        used_srs.add(sr)
                        auto_slots.add(sl)

        # 2b. Phần còn lại (hoặc box có map một phần): tự xếp theo "#<N>" trong label, rồi thứ tự members hoặc IP LAN tăng dần
        rem_srs = [sr for sr in cand if sr not in used_srs]
        if is_auto_box or len(slot_to_sr) < n_slots:
            # Ưu tiên số "#<N>" trong label
            unplaced = []
            for sr in rem_srs:
                lb = str((db_by_sr.get(sr) or {}).get("label") or "")
                sl = parse_slot_from_label(lb)
                if 1 <= sl <= n_slots and sl not in slot_to_sr:
                    slot_to_sr[sl] = sr
                    slot_src[sl] = "label"
                    used_srs.add(sr)
                    auto_slots.add(sl)
                else:
                    unplaced.append(sr)
            # Còn lại xếp theo thứ tự members (giữ nguyên số khe khi đổi USB↔LAN) hoặc IP LAN tăng dần vào các khe còn trống
            if mem:
                unplaced.sort(key=lambda sr: mem.index(sr) if sr in mem else len(mem))
            else:
                unplaced.sort(key=lambda sr: _ip_sort_key((seen.get(sr) or {}).get("ip") or "", sr))
            free_slots = [s for s in range(1, n_slots + 1) if s not in slot_to_sr]
            for sr, sl in zip(unplaced, free_slots):
                slot_to_sr[sl] = sr
                slot_src[sl] = "ip"
                used_srs.add(sr)
                auto_slots.add(sl)

        items = []
        ok_n = 0
        src_usb = 0
        src_infer = 0
        bad_slots = []
        box_srs = []
        for sl in range(1, n_slots + 1):
            sr = slot_to_sr.get(sl) or ""
            sv = seen.get(sr) if sr else None
            db_d = db_by_sr.get(sr) if sr else None
            lb = str((db_d or {}).get("label") or (sv or {}).get("model") or "")
            sst = _classify_slot_state(sv)
            fix = box_slot_fix(sl, sst, lb)
            src = slot_src.get(sl, "") if sr else ""
            if sr:
                box_srs.append(sr)
            if src == "usb":
                src_usb += 1
            elif src == "infer":
                src_infer += 1
            if sst == "ok":
                ok_n += 1
            else:
                bad_slots.append(sl)
            bat = None
            if isinstance(sv, dict) and sv.get("battery") is not None:
                bat = sv.get("battery")
            elif isinstance(db_d, dict) and db_d.get("battery") is not None:
                bat = db_d.get("battery")
            it = {
                "slot": sl,
                "serial": sr,
                "label": lb,
                "ip": str((sv or {}).get("ip") or ""),
                "via": str((sv or {}).get("via") or ""),
                "state": str((sv or {}).get("state") or ("missing" if not sv else "")),
                "slot_state": sst,
                "battery": bat,
                "low_bat": bool(bat is not None and int(bat) < 20),
                "auto": sl in auto_slots,
                "src": src,
                "fix": fix,
            }
            items.append(it)
            if sr:
                by_serial[sr] = {
                    "box": bid,
                    "box_name": bname,
                    "slot": sl,
                    "slot_state": sst,
                    "auto": sl in auto_slots,
                    "src": src,
                    "fix": fix,
                }

        usb_meta["calib"] = src_usb
        usb_meta["infer"] = src_infer
        usb_meta["complete"] = bool(
            is_auto_box
            and box_srs
            and src_usb == len(box_srs)
            and (src_usb >= n_slots or (len(raw_boxes) > 1 or src_usb >= rem_usb_count))
        )

        miss_str = ", ".join(str(x) for x in bad_slots[:12]) + ("…" if len(bad_slots) > 12 else "")
        b_summary = (
            f"{bname}: {ok_n}/{n_slots} ✅ đủ"
            if not bad_slots
            else f"{bname}: {ok_n}/{n_slots} — thiếu khe {miss_str}"
        )
        boxes_out.append({
            "id": bid,
            "name": bname,
            "node": str(bx.get("node") or node_id or ""),
            "slots": n_slots,
            "members_n": len(mem),
            "auto": bool(is_auto_box or auto_slots),
            "ok": ok_n,
            "want": n_slots,
            "bad": bad_slots,
            "summary": b_summary,
            "usb": usb_meta,
            "src_usb": src_usb,
            "items": items,
        })
        metrics[bid] = {"want": n_slots, "ok": ok_n, "bad": bad_slots}

    return {"boxes": boxes_out, "by_serial": by_serial, "metrics": metrics}


def diagnose_box_p30(home: str = None, cfg=None, adb_exe: str = None, arm_tcpip: bool = True,
                     run_fn=None, log=None, boxes_cfg=None, db_devs=None, node_id: str = "") -> dict:
    """14/12n · #173/#178 · Chẩn đoán & kích hoạt đầy đủ Box P30 LAN (quét LAN 2 lượt + kiểm COM CH340 + kiểm từng máy eth0/usb/tcpip 5555)."""
    log_fn = log if callable(log) else (lambda *a: None)
    adb = adb_exe or default_adb_exe(home)
    run = run_fn or _default_adb_run(adb, home)
    lc = lan_cfg(cfg)
    port = int((lc.get("ports") or [DEFAULT_PORT])[0])

    ads = detect_local_adapters()
    coms = detect_p30_serial_ports()

    # 15/12b · #186/#187: Không quét / adb connect Box P30 LAN trên máy chủ CloudPhone (EMU!=none) hoặc khi REAL_LAN=0
    # để tránh tranh chấp cổng 5555 và gây hàng loạt unauthorized với máy chủ Máy Thật (vd: Server 18 / win93).
    if not lc["on"]:
        emu_name = str((cfg or {}).get("EMU") or "").strip()
        dropped = disconnect_lan_targets(adb_exe=adb, home=home, run_fn=run)
        if dropped:
            log_fn(f"[reallan] 🧹 đã ngắt {len(dropped)} kết nối Box P30 LAN thừa trên máy chủ CloudPhone này để không tranh chấp với máy chủ Máy Thật.")
        summary = (
            f"⛔ Máy chủ này đang tắt quét Box P30 LAN"
            + (f" (đây là máy chủ CloudPhone EMU={emu_name})" if emu_name and emu_name.lower() != "none" else " (REAL_LAN=0)")
            + (f" · đã tự gỡ {len(dropped)} kết nối LAN thừa." if dropped else ".")
        )
        action = (
            "Hãy chọn đúng máy chủ Máy Thật ở danh sách trên (máy chủ có EMU=none, vd: Server 18-- phone that / win93) rồi bấm lại "
            "🌐 Kiểm tra & Bật Box P30 LAN! (Chỉ thêm REAL_LAN=1 vào cloudphone.conf nếu thực sự muốn máy chủ này quản lý Box P30 LAN)."
        )
        return {
            "ok": True,
            "lan_disabled": True,
            "disconnected": dropped,
            "adapters": ads,
            "com_ports": coms,
            "scan": {"scanned": 0, "arp_count": 0, "open": [], "connected": [], "already": [], "unauth": [], "failed": [], "adapters": ads},
            "online": 0, "usb": 0, "lan": 0, "eth0": 0, "wifi": 0, "no_net": 0,
            "unauthorized": 0, "offline": 0, "tcpip_ready": 0, "port": port,
            "summary": summary,
            "action": action,
            "items": [],
        }

    scan = scan_and_connect(cfg=cfg, adb_exe=adb, home=home, full=True, run_fn=run, log=log_fn)
    devs = list_unified(adb_exe=adb, home=home, cfg=cfg, run_fn=run)

    items = []
    usb_n = lan_n = eth_n = wifi_n = nonet_n = tcp_ready_n = unauth_n = offline_n = 0
    for sr, d in sorted(devs.items()):
        if d.get("state") != "device":
            st_d = str(d.get("state") or "offline")
            if st_d == "unauthorized":
                unauth_n += 1
            else:
                offline_n += 1
            items.append({
                "serial": sr,
                "model": d.get("model", ""),
                "via": d.get("via", "usb"),
                "state": st_d,
                "net_via": "unauthorized" if st_d == "unauthorized" else "offline",
            })
            continue
        tgt = d.get("target") or sr
        via = d.get("via") or "usb"
        if via in ("usb", "usb+lan"):
            usb_n += 1
        if via in ("lan", "usb+lan"):
            lan_n += 1
        net = ensure_phone_lan(tgt, port=port, allow_tcpip=(arm_tcpip and via == "usb"), adb_exe=adb, home=home, run_fn=run)
        nv = net.get("net_via") or "none"
        if nv == "lan":
            eth_n += 1
        elif nv == "wifi":
            wifi_n += 1
        else:
            nonet_n += 1
        if net.get("tcpip_ok") or int(net.get("adb_tcp_port") or 0) == port or via in ("lan", "usb+lan"):
            tcp_ready_n += 1
        items.append({
            "serial": sr,
            "target": tgt,
            "model": d.get("model", ""),
            "via": via,
            "ip": d.get("ip", ""),
            "state": "device",
            "net_via": nv,
            "eth0": net.get("eth0", ""),
            "eth_if": net.get("eth_if", ""),
            "wlan0": net.get("wlan0", ""),
            "adb_tcp_port": int(net.get("adb_tcp_port") or 0),
            "usb_state": net.get("usb_state", ""),
            "hw_board": net.get("hw_board", ""),
            "hw_bootloader": net.get("hw_bootloader", ""),
            "hint": net.get("lan_hint", ""),
        })

    online_n = sum(1 for x in items if x.get("state") == "device")
    need_usb_rescue = False
    if eth_n > 0:
        extra_st = []
        if offline_n > 0:
            extra_st.append(f"offline: {offline_n}")
        if unauth_n > 0:
            extra_st.append(f"unauthorized: {unauth_n}")
        summary = (
            f"✅ Box P30 LAN hoạt động: {eth_n}/{online_n} máy đã nhận dây LAN (eth0) · ADB LAN: {lan_n} · ADB USB: {usb_n}"
            + (f" · {', '.join(extra_st)}" if extra_st else "")
        )
        action = (
            f"Còn {offline_n} máy đang offline — nếu máy vừa khởi động lại (chưa root), cắm tạm USB để mở lại ADB 5555 hoặc kiểm tra trùng IP DHCP trong Router."
            if offline_n > 0 else ""
        )
    elif online_n > 0 and usb_n > 0:
        summary = (
            f"⚡ Đã mở sẵn ADB LAN cổng {port} cho {tcp_ready_n}/{online_n} máy (ADB USB: {usb_n} · ADB LAN: {lan_n} · eth0: 0 · Wi-Fi: {wifi_n} · mất mạng: {nonet_n}). "
            f"Quét LAN {scan.get('scanned', 0)} IP (ARP: {scan.get('arp_count', 0)}) → mở ADB: {len(scan.get('open') or ())}."
        )
        action = (
            "Đèn LAN trên Box P30 đã sáng (mạch switch có điện), NHƯNG toàn bộ điện thoại vẫn đang nối ở chế độ USB-PC nên Android chưa thấy card mạng eth0. "
            "Bấm ĐÚP 2 LẦN nút nguồn/OTG trên mặt Box P30 (hoặc rút cáp USB nối Box→PC, giữ nguyên dây nguồn + dây LAN cắm cùng Router với máy chủ) — sau 5–10 giây toàn bộ máy sẽ tự nhận mạng dây LAN eth0 & lên web!"
        )
    elif unauth_n > 0:
        summary = (
            f"⚠ Quét LAN {scan.get('scanned', 0)} IP (ARP: {scan.get('arp_count', 0)}) · mở ADB {port}: {len(scan.get('open') or ())} · "
            f"{unauth_n} máy UNAUTHORIZED (chưa cấp quyền ADB cho máy chủ này) · online: 0."
        )
        action = (
            "Các máy Box P30 ĐÃ có mạng LAN & mở sẵn cổng ADB 5555, NHƯNG chưa tin cậy khoá ADB (adbkey) của máy chủ này! "
            "Kiểm tra xem bạn đã chọn đúng máy chủ Máy Thật (vd: Server 18-- phone that / win93) chưa; nếu muốn nối sang máy chủ mới này thì cắm tạm cáp USB 1 lần bấm 'Luôn cho phép gỡ lỗi USB' (hoặc chép tệp adbkey từ máy chủ cũ)."
        )
    else:
        summary = f"Quét LAN {scan.get('scanned', 0)} IP (ARP: {scan.get('arp_count', 0)}) · mở ADB: {len(scan.get('open') or ())} · máy online: {online_n}."
        usb_rescue_action = (
            "Box P30 vẫn có điện nhưng các bo đã tắt cổng ADB LAN 5555 (xảy ra sau khi khởi động lại / mất điện). "
            "Cách cứu: cắm cáp USB Box→máy chủ này (hoặc bấm ĐÚP nút nguồn/OTG trên mặt box để chuyển sang chế độ USB-PC) "
            "→ chờ 1–2 phút máy chủ tự mở lại 5555 cho từng bo → bấm ĐÚP OTG lần nữa (hoặc rút USB) để về LAN."
        )
        if coms and online_n == 0:
            need_usb_rescue = True
            action = usb_rescue_action
        elif online_n == 0:
            known_map = load_map(default_map_path(home))
            if known_map.get("by_serial") or known_map.get("by_target"):
                need_usb_rescue = True
                action = (
                    "Máy chủ không còn thấy cáp USB điều khiển box (COM CH340) — cắm lại cáp USB của box vào đúng máy chủ này. "
                    + usb_rescue_action
                )
            else:
                action = "Kiểm tra dây LAN Box P30 có cắm cùng Router/Switch với máy chủ và các điện thoại đã bật nguồn + mở ADB 5555 chưa."
        else:
            action = "Kiểm tra dây LAN Box P30 có cắm cùng Router/Switch với máy chủ và các điện thoại đã bật nguồn + mở ADB 5555 chưa."

    seen_for_box = {}
    for it in items:
        sr_k = it.get("serial")
        if sr_k:
            seen_for_box[sr_k] = dict(devs.get(sr_k) or {}, **it)
    nid = node_id or str((cfg or {}).get("NODE_ID") or "")
    usb_topo = None
    usb_topo_view = {}
    try:
        db_list_u = list(db_devs.values()) if isinstance(db_devs, dict) else list(db_devs or ())
        topo_srs = sorted(
            set(seen_for_box.keys())
            | {str(d.get("serial") or "").strip() for d in db_list_u if isinstance(d, dict) and d.get("serial")}
        )
        tp_path = default_usb_topo_path(home)
        old_tp = load_usb_topo(tp_path)
        fresh_tp = collect_usb_topo(topo_srs)
        if fresh_tp:
            usb_topo = merge_usb_topo(old_tp, fresh_tp)
            save_usb_topo(tp_path, usb_topo)
        else:
            usb_topo = old_tp
        if isinstance(usb_topo, dict):
            usb_topo_view = dict(usb_topo.get("by_sr") or {})
    except Exception:
        usb_topo = None
        usb_topo_view = {}
    usb_calib = None
    try:
        usb_calib = load_usb_calib(default_usb_calib_path(home))
    except Exception:
        usb_calib = None
    box_res = resolve_box_slots(boxes_cfg=boxes_cfg, seen_devs=seen_for_box, db_devs=db_devs, node_id=nid, usb_topo=usb_topo, usb_calib=usb_calib)

    usb_positions = []
    if isinstance(usb_topo, dict):
        bx0_host = ""
        if box_res.get("boxes"):
            bx0_host = str(((box_res["boxes"][0].get("usb") or {}).get("host")) or "")
        pos_srs = sorted(set(seen_for_box.keys()) | set(usb_topo_view.keys()) | set(box_res.get("by_serial", {}).keys()))
        pos_rows = []
        for sr_p in pos_srs:
            pth = _usb_sr_path(usb_topo, sr_p)
            if not pth:
                continue
            h_p = bx0_host or usb_host_prefix(pth)
            suf_p = usb_suffix(pth, h_p) if h_p else ""
            bs_p = box_res.get("by_serial", {}).get(sr_p) or {}
            pos_rows.append((usb_path_key(pth), pth, sr_p, {
                "serial": sr_p,
                "path": pth,
                "suffix": suf_p,
                "slot": int(bs_p.get("slot") or 0),
                "src": str(bs_p.get("src") or ""),
            }))
        pos_rows.sort(key=lambda x: (x[0], x[1], x[2]))
        usb_positions = [x[3] for x in pos_rows]

    res = {
        "ok": True,
        "adapters": ads,
        "com_ports": coms,
        "scan": scan,
        "online": online_n,
        "usb": usb_n,
        "lan": lan_n,
        "eth0": eth_n,
        "wifi": wifi_n,
        "no_net": nonet_n,
        "unauthorized": unauth_n,
        "offline": offline_n,
        "tcpip_ready": tcp_ready_n,
        "port": port,
        "summary": summary,
        "action": action,
        "items": items,
        "boxes": box_res["boxes"],
        "by_serial": box_res["by_serial"],
        "real_box": box_res["metrics"],
        "usb_topo": usb_topo_view,
        "usb_positions": usb_positions,
    }
    if need_usb_rescue:
        res["need_usb_rescue"] = True
    return res


def save_lan_conf(conf_path: str, updates: dict) -> bool:
    """Cập nhật an toàn các khoá REAL_LAN_* vào `cloudphone.conf` (giữ nguyên mọi khoá khác & thứ tự file)."""
    allowed = {"REAL_LAN", "REAL_LAN_SUBNETS", "REAL_LAN_HOSTS", "REAL_LAN_PORTS", "REAL_LAN_SCAN_S", "REAL_LAN_PREFER", "REAL_LAN_AUTO_TCPIP"}
    clean = {k: str(v).strip() for k, v in (updates or {}).items() if k in allowed}
    if not clean:
        return True
    try:
        lines = open(conf_path, encoding="utf-8-sig").read().splitlines()
    except OSError:
        lines = []
    seen = set()
    out = []
    for ln in lines:
        s = ln.strip()
        if s and not s.startswith("#") and "=" in s:
            k = s.split("=", 1)[0].strip()
            if k in clean:
                out.append(f"{k}={clean[k]}")
                seen.add(k)
                continue
        out.append(ln)
    for k, v in clean.items():
        if k not in seen:
            out.append(f"{k}={v}")
    try:
        os.makedirs(os.path.dirname(os.path.abspath(conf_path)), exist_ok=True)
        tmp = conf_path + f".tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out) + "\n")
        os.replace(tmp, conf_path)
        return True
    except OSError:
        return False


def _load_conf_file(path: str) -> dict:
    d = {}
    try:
        for ln in open(path, encoding="utf-8-sig"):
            s = ln.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                d[k.strip()] = v.strip().strip('"')
    except OSError:
        pass
    return d


def _main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    home = os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
    cfg = _load_conf_file(os.path.join(home, "cloudphone.conf"))
    if "--scan" in args or not args:
        print(f"CloudBlue reallan {REALLAN_VER} — quét mạng LAN Box P30…")
        res = scan_and_connect(cfg=cfg, home=home, full=True, log=print)
        print(f"Card mạng: {', '.join(a['name'] + ' ' + a['cidr'] for a in res['adapters']) or '(không rõ)'}")
        print(f"Đã quét {res['scanned']} địa chỉ · mở cổng ADB: {len(res['open'])} · nối mới: {len(res['connected'])} · đã nối sẵn: {len(res['already'])}")
        devs = list_unified(home=home, cfg=cfg)
        if not devs:
            print("Chưa thấy điện thoại nào (USB hoặc LAN).")
        for sr, info in sorted(devs.items()):
            print(f"  {sr:18s}  {info['via']:7s}  {info['state']:12s}  {info['model'] or '?':16s}  {info['target']}")
        return 0
    if "--enable-lan" in args:
        devs = list_unified(home=home, cfg=cfg)
        port = lan_cfg(cfg)["ports"][0]
        usb_devs = [(sr, i) for sr, i in devs.items() if i["state"] == "device" and i["via"] in ("usb", "usb+lan")]
        if not usb_devs:
            print("Không có điện thoại USB nào đang nối để bật ADB LAN.")
            return 1
        for sr, info in usb_devs:
            r = enable_phone_lan_adb(info["usb_target"] or info["target"], port=port, home=home)
            print(f"  {sr}: {r['msg']}")
        return 0
    if "--list" in args:
        devs = list_unified(home=home, cfg=cfg)
        print(json.dumps(devs, ensure_ascii=False, indent=2))
        return 0
    print("Cách dùng: python reallan.py [--scan | --enable-lan | --list]")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
