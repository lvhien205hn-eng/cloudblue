# -*- coding: utf-8 -*-
# =====================================================================================================
#  pcvpn.py — Công cụ « THAY ĐỔI IP MÁY » cho VPS Windows (02/01r5 · #173)
#  Quản lý tiến trình cbvpn.exe (chế độ card mạng ảo `cbvpn tun`) trên 127.0.0.1:12097,
#  tải tệp có ghim sha256, gắn socket của agent/remote vào card vật lý qua card.json.
#  Chỉ dùng thư viện chuẩn Python 3.8+, import được trên Linux để chạy test.
# =====================================================================================================
import hashlib
import http.client
import ipaddress
import json
import os
import random
import re
import secrets
import shutil
import socket
import ssl
import string
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile

VPN_VER = "02.01b"
GOC = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main/windows/"
# Chuỗi rỗng = CHƯA PHÁT HÀNH -> không bao giờ tải / chạy tệp không có mã sha256 ghim
FILES = {
    "cbvpn.exe": "075b8e22e94debb3d9ae76e520954863cd8a4f5e74582bb1b87999e8adac9749",
    "cbvpn-2012.exe": "1fb8dda1d78e4adbafdb81922984ffc021ae1580059130d711ebba0c84acb3fb",
    "wintun.dll": "e5da8447dc2c320edc0fc52fa01885c103de8c118481f683643cacc3220dafce",
    "cbtor.zip": "bb0d5b70b77b644dcced04f5d6541bb7baf30380dfafa09aa72ef846e71bbb55",
}

API_HOST = "127.0.0.1"
API_PORT = 12097
API_ADDR = "%s:%d" % (API_HOST, API_PORT)
MAX_FILE_BYTES = 60 << 20
MAX_ZIP_EXTRACT = 200 << 20
LOCK_TTL_S = 90.0
IDLE_STOP_S = 600.0
VIEW_GAP_S = 60.0
CARD_FRESH_S = 30.0
CARD_CACHE_S = 2.0
LOCK_TAI_S = 240.0                                   # 02.01c · #184: khoá bật / tải (mạng chậm tải ~30 MB có thể quá 90 giây)
NHO_HAN_S = 14 * 86400.0                             # 02.01c · #184: danh sách nước đã nhớ dùng được 14 ngày
TAI_SAN_TRE_S = (20.0, 600.0)                        # 02.01c · #184: tải sẵn sau 20 giây – 10 phút (rải ra, các VPS không tải cùng lúc)
TAI_SAN_TRONG = 1 << 30                              # còn dưới 1 GB trống thì không tải sẵn
BACKOFF_STEPS = (30, 60, 120, 300)
BIND_ERRNOS = frozenset((10049, 10051, 10065, 10022, 99, 101, 113))
MSG_UNRELEASED = "Công cụ đang được cập nhật, thử lại sau ít phút."
MSG_NO_CARD = "Máy chưa mở được card mạng ảo, khởi động lại máy rồi thử lại."
WIN = os.name == "nt"
_SHA_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_CC_RE = re.compile(r"^[A-Za-z]{2}$")
_CHON_DAC_BIET = ("XR", "XA")                        # 02/01r7 · #180: lựa chọn đặc biệt (IP tốt nhất / ngẫu nhiên)
_ALNUM = string.ascii_letters + string.digits


def ma_vao(cc):
    """02.01c · #183: mã web / app gửi → mã của cbvpn (XT = « IP tốt nhất », cbvpn gọi là XR)."""
    c = str(cc or "").strip().upper()
    return "XR" if c == "XT" else c


def ma_ra(cc):
    """02.01c · #183: mã của cbvpn → mã gửi cho web / app."""
    c = str(cc or "").strip().upper()
    return "XT" if c == "XR" else c


def _cau_loi_pc(r, cc=""):
    """02/01r7 · #180: câu báo lỗi thân thiện cho lựa chọn XR / XA trên VPS."""
    d = r if isinstance(r, dict) else {}
    ma = str(d.get("ma") or "").strip().lower()
    cc_u = str(cc or "").strip().upper()
    if cc_u == "XR":
        mac_dinh = "Chưa tìm được IP phù hợp, thử lại sau ít phút."
    elif cc_u == "XA":
        mac_dinh = "Chưa nối được, thử lại giúp mình."
    else:
        mac_dinh = "Không đổi được IP."
    if ma in ("qua_gio", "mang", "het_may"):
        return mac_dinh
    loi = str(d.get("loi") or "").strip()
    return loi or mac_dinh


def _rand_str(n):
    return "".join(secrets.choice(_ALNUM) for _ in range(n))


def _is_sha256(s):
    return isinstance(s, str) and bool(_SHA_RE.match(s))


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest().lower()


def _write_json_atomic(path, obj):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    tmp = "%s.tmp.%d.%d" % (path, os.getpid(), threading.get_ident())
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _doi_cho(src, dst, cho=6.0):
    """02.01c · #184: đặt src vào chỗ dst. Windows không cho ghi đè file đang chạy nhưng cho ĐỔI TÊN nó: ghi đè không được
       thì đổi tên file cũ sang « .cu-… » rồi đặt file mới; file đang bị giữ chặt thì thử lại trong ~6 giây."""
    han, lan, cu = time.time() + float(cho), 0, ""
    while True:
        try:
            os.replace(src, dst)
            return True
        except OSError:
            lan += 1
        if not cu and os.path.exists(dst):
            ten_cu = "%s.cu-%d" % (dst, int(time.time() * 1000))
            try:
                os.replace(dst, ten_cu)
                cu = ten_cu
                continue
            except OSError:
                pass
        if time.time() >= han or not os.path.exists(src):
            if cu and not os.path.exists(dst):
                try:
                    os.replace(cu, dst)
                except OSError:
                    pass
            return False
        time.sleep(min(0.2 * lan, 1.0))


def _pid_song(pid):
    """02.01c: tiến trình mang số này còn sống không (không xem được thì coi như còn)."""
    try:
        pid = int(pid)
        if pid <= 0:
            return True
        if not WIN:
            os.kill(pid, 0)
            return True
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = ctypes.c_void_p
        k32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k32.OpenProcess(0x00100000, 0, pid)
        if not h:
            return ctypes.get_last_error() != 87     # 87 = không có tiến trình mang số này
        try:
            return k32.WaitForSingleObject(h, 0) != 0
        finally:
            k32.CloseHandle(h)
    except ProcessLookupError:
        return False
    except Exception:
        return True


def _is_legacy_win():
    if not WIN:
        return False
    try:
        v = sys.getwindowsversion()
        return (v.major, v.minor) < (10, 0)
    except Exception:
        return False


def _default_ssl_ctx(goc):
    ctx = ssl.create_default_context()
    ca = os.path.join(goc, "os", "cacert.pem")
    if os.path.isfile(ca):
        try:
            ctx.load_verify_locations(ca)
        except Exception:
            pass
    return ctx


def _safe_extract_zip(zip_path, dst_dir):
    """Giải nén zip an toàn: chặn '..', đường dẫn tuyệt đối, symlink và bom nén."""
    os.makedirs(dst_dir, exist_ok=True)
    root = os.path.abspath(dst_dir)
    total = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            name = info.filename
            if not name or name.startswith(("/", "\\")):
                raise ValueError("duong dan zip khong hop le: %s" % name)
            norm = name.replace("\\", "/")
            parts = [p for p in norm.split("/") if p]
            if any(p == ".." or ":" in p for p in parts):
                raise ValueError("duong dan zip khong an toan: %s" % name)
            # Chặn symlink (POSIX mode 0o120000)
            if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                raise ValueError("khong ho tro symlink trong zip: %s" % name)
            target = os.path.abspath(os.path.join(root, *parts))
            if target != root and not target.startswith(root + os.sep):
                raise ValueError("duong dan zip vuot ra ngoai thu muc dich")
            if info.is_dir() or name.endswith(("/", "\\")):
                os.makedirs(target, exist_ok=True)
                continue
            total += info.file_size
            if total > MAX_ZIP_EXTRACT:
                raise ValueError("goi zip giai nen qua lon")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(info, "r") as src, open(target, "wb") as out:
                got = 0
                while True:
                    chunk = src.read(262144)
                    if not chunk:
                        break
                    got += len(chunk)
                    if got > MAX_ZIP_EXTRACT:
                        raise ValueError("tep trong zip qua lon")
                    out.write(chunk)


class _FileLock:
    """Khoá liên tiến trình bằng file có hạn (mặc định 90 giây)."""

    def __init__(self, path, ttl=LOCK_TTL_S, wait=15.0):
        self.path = path
        self.ttl = float(ttl)
        self.wait = float(wait)
        self.held = False

    def __enter__(self):
        d = os.path.dirname(self.path)
        if d:
            os.makedirs(d, exist_ok=True)
        deadline = time.time() + self.wait
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                try:
                    os.write(fd, ("%d %.3f\n" % (os.getpid(), time.time())).encode("ascii"))
                finally:
                    os.close(fd)
                self.held = True
                return self
            except FileExistsError:
                try:
                    age = time.time() - os.path.getmtime(self.path)
                    chu = ""
                    if age > 1.0:                    # 02.01c: nơi giữ khoá đã chết (agent vừa bị tắt) → lấy khoá ngay, không chờ hết hạn
                        try:
                            with open(self.path, "r", encoding="ascii") as f:
                                chu = f.read().split(" ")[0].strip()
                        except (OSError, ValueError):
                            chu = ""
                    if age > self.ttl or (chu.isdigit() and not _pid_song(chu)):
                        try:
                            os.remove(self.path)
                            continue
                        except OSError:
                            pass                     # nơi khác đang đọc → chờ nhịp sau (vẫn tính hạn chờ)
                except OSError:
                    continue
                if time.time() >= deadline:
                    raise TimeoutError("khong lay duoc khoa pcvpn")
                time.sleep(0.1)

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.held:
            self.held = False
            for _ in range(10):                      # 02.01c · #184: nơi khác đang đọc file khoá thì Windows chưa cho xoá → thử lại, đừng để khoá kẹt
                try:
                    os.remove(self.path)
                    return False
                except FileNotFoundError:
                    return False
                except OSError:
                    time.sleep(0.02)
            try:
                os.utime(self.path, (1, 1))          # vẫn vướng → ghi là hết hạn để nơi sau lấy được ngay
            except OSError:
                pass
        return False


_INTERNAL_V4 = (
    ipaddress.IPv4Network("127.0.0.0/8"),
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
    ipaddress.IPv4Network("100.64.0.0/10"),
    ipaddress.IPv4Network("169.254.0.0/16"),
    ipaddress.IPv4Network("0.0.0.0/8"),
    ipaddress.IPv4Network("224.0.0.0/4"),
    ipaddress.IPv4Network("255.255.255.255/32"),
)


def _is_internal_host(host):
    """True nếu đích là loopback / mạng nội bộ (không gắn qua card vật lý)."""
    if not host:
        return True
    h = str(host).strip().lower()
    if h in ("localhost", "localhost.localdomain") or h.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(h)
        if ip.version == 6:
            return True
        return any(ip in net for net in _INTERNAL_V4)
    except ValueError:
        return False


_ORIG_CREATE_CONN = None
_GAN_LOCK = threading.Lock()
_GAN_GOC = ""
_GAN_CACHE_T = 0.0
_GAN_CACHE_VAL = None


def _read_card_cached(goc):
    global _GAN_CACHE_T, _GAN_CACHE_VAL
    now = time.time()
    if now - _GAN_CACHE_T < CARD_CACHE_S and _GAN_CACHE_VAL is not None:
        return _GAN_CACHE_VAL
    with _GAN_LOCK:
        now = time.time()
        if now - _GAN_CACHE_T < CARD_CACHE_S and _GAN_CACHE_VAL is not None:
            return _GAN_CACHE_VAL
        data = _read_json(os.path.join(goc, "vpn", "card.json"))
        _GAN_CACHE_T = now
        _GAN_CACHE_VAL = data
        return data


def gan_card(goc):
    """Gắn socket.create_connection của tiến trình hiện tại vào IP card vật lý (đọc từ <goc>\\vpn\\card.json).
       Không có file / không bật / đích nội bộ / lỗi gắn địa chỉ -> nối bình thường."""
    global _ORIG_CREATE_CONN, _GAN_GOC, _GAN_CACHE_T, _GAN_CACHE_VAL
    with _GAN_LOCK:
        _GAN_GOC = goc
        _GAN_CACHE_T = 0.0
        _GAN_CACHE_VAL = None
        if _ORIG_CREATE_CONN is not None:
            return
        orig = socket.create_connection
        _ORIG_CREATE_CONN = orig

    def _wrapped(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None, *args, **kwargs):
        if source_address is not None or not address:
            return orig(address, timeout, source_address, *args, **kwargs)
        host = address[0] if isinstance(address, (tuple, list)) and len(address) >= 1 else ""
        if _is_internal_host(host):
            return orig(address, timeout, source_address, *args, **kwargs)
        card = _read_card_cached(_GAN_GOC)
        ip = str(card.get("ip") or "").strip() if card.get("bat") is True else ""
        try:
            ts = float(card.get("t") or 0)
        except (TypeError, ValueError):
            ts = 0.0
        now = time.time()
        if ip and ts > 0 and (now - ts) <= CARD_FRESH_S and (ts - now) <= 10.0:
            try:
                ipaddress.IPv4Address(ip)
            except ValueError:
                ip = ""
        else:
            ip = ""
        if not ip:
            return orig(address, timeout, source_address, *args, **kwargs)
        try:
            return orig(address, timeout, (ip, 0), *args, **kwargs)
        except OSError as e:
            err_no = getattr(e, "winerror", None) or e.errno
            if err_no in BIND_ERRNOS:
                return orig(address, timeout, None, *args, **kwargs)
            raise

    socket.create_connection = _wrapped


class PcVpn:
    """Quản lý cbvpn tun trong VPS Windows (dùng chung cho pcagent và pcremote)."""

    def __init__(self, goc, log=None, tai=None):
        self.goc = os.path.abspath(goc)
        self.dir = os.path.join(self.goc, "vpn")
        self.log = log or (lambda m: None)
        self.tai = tai
        self.api_host = API_HOST
        self.api_port = API_PORT
        self._bg_lock = threading.Lock()
        self._bg_starting = False
        self._acl_done = False
        self._fail_cnt = 0
        self._next_try = 0.0
        self._last_seen = 0.0
        self._last_view = 0.0
        self._khoa = ""
        self._legacy_override = None
        self._san_t = time.time() + random.uniform(*TAI_SAN_TRE_S)      # 02.01c · #184: lúc tải sẵn công cụ
        self._san_loi = 0
        self._san_xong = False
        self._nho_t = 0.0

    def _p(self, *parts):
        return os.path.join(self.dir, *parts)

    def _is_legacy(self):
        if self._legacy_override is not None:
            return bool(self._legacy_override)
        return _is_legacy_win()

    def _exe_src_name(self):
        return "cbvpn-2012.exe" if self._is_legacy() else "cbvpn.exe"

    def _has_pins(self):
        return _is_sha256(FILES.get(self._exe_src_name(), "")) and _is_sha256(FILES.get("wintun.dll", ""))

    def _secure_dir(self):
        os.makedirs(self.dir, exist_ok=True)
        if not WIN or self._acl_done:
            return
        self._acl_done = True
        try:
            icacls = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "icacls.exe")
            subprocess.run(
                [icacls, self.dir, "/inheritance:r", "/grant", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                creationflags=0x08000000,
            )
        except Exception as e:
            self.log("[vpn] dat quyen thu muc loi: %s" % str(e)[:120])

    def _download(self, url):
        if self.tai is not None:
            try:
                data = self.tai(url, limit=MAX_FILE_BYTES)
            except TypeError:
                data = self.tai(url)
            if not isinstance(data, (bytes, bytearray)):
                raise ValueError("du lieu tai ve khong hop le")
            if len(data) > MAX_FILE_BYTES:
                raise ValueError("file qua lon")
            return bytes(data)
        req = urllib.request.Request(url, headers={"User-Agent": "CloudBluePC-VPN/" + VPN_VER})
        ctx = _default_ssl_ctx(self.goc)
        with urllib.request.urlopen(req, timeout=120, context=ctx) as r:
            buf = bytearray()
            while True:
                chunk = r.read(262144)
                if not chunk:
                    break
                buf += chunk
                if len(buf) > MAX_FILE_BYTES:
                    raise ValueError("file qua lon")
            return bytes(buf)

    def _ensure_file(self, src_name, dst_path, expected_sha):
        want = expected_sha.lower()
        if self._dung_ma(dst_path, want):
            return
        moi = dst_path + ".moi"
        if not self._dung_ma(moi, want):
            url = GOC.rstrip("/") + "/" + src_name
            self.log("[vpn] dang tai %s" % src_name)
            data, loi = None, None
            for cho in (0, 2, 5):                    # 02.01c · #184: rớt mạng giữa chừng thì tự tải lại, không báo lỗi cho khách ngay
                if cho:
                    time.sleep(cho)
                try:
                    data = self._download(url)
                    if hashlib.sha256(data).hexdigest().lower() == want:
                        break
                    data, loi = None, ValueError("sai sha256 %s" % src_name)
                except Exception as e:
                    data, loi = None, e
            if data is None:
                raise loi if loi is not None else ValueError("khong tai duoc %s" % src_name)
            tmp = "%s.tmp.%d" % (dst_path, os.getpid())
            try:
                with open(tmp, "wb") as f:
                    f.write(data)
                if not _doi_cho(tmp, moi):
                    raise OSError("khong luu duoc %s" % src_name)
            finally:
                try:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                except OSError:
                    pass
        if not _doi_cho(moi, dst_path):
            raise OSError("khong thay duoc %s (dang bi giu)" % src_name)

    @staticmethod
    def _dung_ma(path, want):
        try:
            return os.path.isfile(path) and _sha256_file(path) == want
        except OSError:
            return False

    def _tor_du(self):
        """Tor đã giải nén đúng bản ghim chưa (không ghim = không cần)."""
        sha = FILES.get("cbtor.zip", "")
        if not _is_sha256(sha):
            return True
        try:
            with open(self._p("tor", ".sha256"), "r", encoding="ascii") as f:
                return f.read().strip().lower() == sha.lower() and bool(self._find_tor_exe())
        except OSError:
            return False

    def tai_san(self):
        """02.01c · #184: tải sẵn các tệp còn thiếu mà KHÔNG đụng bản đang chạy → khách bấm là bật được ngay. Trả True khi đã đủ."""
        self._secure_dir()
        exe_src = self._exe_src_name()
        for src, dst in ((exe_src, self._p("cbvpn.exe")), ("wintun.dll", self._p("wintun.dll"))):
            self._ensure_file(src, dst, FILES[src])
        if not self._tor_du():
            self._ensure_file("cbtor.zip", self._p("cbtor.zip"), FILES["cbtor.zip"])
        return True

    def _tien_trinh(self, tat=False):
        """02.01c: tên các file .exe đang chạy trong thư mục này (cbvpn, tor); tat=True thì tắt hẳn để nhả cổng, card ảo và file."""
        ra = []
        if not WIN:
            return ra
        goc = os.path.normcase(os.path.abspath(self.dir)) + os.sep
        try:
            import ctypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.OpenProcess.restype = ctypes.c_void_p
            k32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
            k32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_ulong)]
            k32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            k32.CloseHandle.argtypes = [ctypes.c_void_p]
            pids, can = (ctypes.c_ulong * 8192)(), ctypes.c_ulong(0)
            if not k32.K32EnumProcesses(ctypes.byref(pids), ctypes.sizeof(pids), ctypes.byref(can)):
                return ra
            for pid in pids[:can.value // ctypes.sizeof(ctypes.c_ulong)]:
                if not pid or pid == os.getpid():
                    continue
                h = k32.OpenProcess(0x1000 | 0x00100000 | (0x0001 if tat else 0), 0, pid)        # xem tên + chờ (+ tắt)
                if not h:
                    continue
                try:
                    ten, dai = ctypes.create_unicode_buffer(1024), ctypes.c_ulong(1024)
                    if k32.QueryFullProcessImageNameW(h, 0, ten, ctypes.byref(dai)) and os.path.normcase(ten.value).startswith(goc) \
                            and k32.WaitForSingleObject(h, 0) != 0:
                        if tat and k32.TerminateProcess(h, 1):
                            k32.WaitForSingleObject(h, 3000)
                        ra.append(os.path.basename(ten.value).lower())
                finally:
                    k32.CloseHandle(h)
        except Exception:
            pass
        return ra

    def _cho_tra_loi(self, cho=15.0):
        """02.01c: cbvpn đang sống mà chưa trả lời = thường là VPS đang nặng tải → chờ thêm, đừng tắt oan (khách đang dùng sẽ rớt)."""
        han = time.time() + cho
        while time.time() < han and any(x.startswith("cbvpn") for x in self._tien_trinh()):
            tt = self.goi("GET", "/tt", timeout=6)
            if tt.get("ok"):
                return tt
            time.sleep(0.5)
        return {"ok": False, "ma": "tat"}

    def _don_rac(self):
        try:
            for ten in os.listdir(self.dir):
                if ".cu-" in ten:
                    try:
                        os.remove(self._p(ten))
                    except OSError:
                        pass
        except OSError:
            pass

    def _find_tor_exe(self):
        for rel in (("tor", "tor.exe"), ("tor", "tor", "tor.exe")):
            p = self._p(*rel)
            if os.path.isfile(p):
                return p
        return ""

    def _test_tor_runnable(self, tor_exe):
        try:
            kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "timeout": 10}
            if WIN:
                kw["creationflags"] = 0x08000000
            r = subprocess.run([tor_exe, "--version"], **kw)
            return r.returncode == 0
        except Exception:
            return False

    def _load_khoa(self):
        if self._khoa:
            return self._khoa
        c = _read_json(self._p("conf.json"))
        k = str(c.get("khoa") or "").strip()
        if len(k) >= 24:
            self._khoa = k
        return self._khoa

    def chuan_bi(self):
        """Chuẩn bị thư mục, tải tệp có ghim sha256, giải nén Tor (nếu có), ghi conf.json."""
        self._secure_dir()
        exe_src = self._exe_src_name()
        exe_sha = FILES.get(exe_src, "")
        wintun_sha = FILES.get("wintun.dll", "")
        if not _is_sha256(exe_sha) or not _is_sha256(wintun_sha):
            raise RuntimeError(MSG_UNRELEASED)

        self._ensure_file(exe_src, self._p("cbvpn.exe"), exe_sha)
        self._ensure_file("wintun.dll", self._p("wintun.dll"), wintun_sha)

        tor_exe = ""
        tor_on = False
        tor_sha = FILES.get("cbtor.zip", "")
        if _is_sha256(tor_sha):
            tor_dir = self._p("tor")
            stamp_path = os.path.join(tor_dir, ".sha256")
            cur_stamp = ""
            try:
                with open(stamp_path, "r", encoding="ascii") as f:
                    cur_stamp = f.read().strip().lower()
            except OSError:
                cur_stamp = ""
            if cur_stamp != tor_sha.lower() or not self._find_tor_exe():
                zip_dst = self._p("cbtor.zip")
                self._ensure_file("cbtor.zip", zip_dst, tor_sha)
                _safe_extract_zip(zip_dst, tor_dir)
                try:
                    os.remove(zip_dst)
                except OSError:
                    pass
                with open(stamp_path, "w", encoding="ascii", newline="\n") as f:
                    f.write(tor_sha.lower() + "\n")
            tor_exe = self._find_tor_exe()
            if tor_exe:
                if self._is_legacy():
                    tor_on = self._test_tor_runnable(tor_exe)
                    if not tor_on:
                        self.log("[vpn] 2012 R2: tor.exe khong chay duoc -> tat tor_on")
                else:
                    tor_on = True

        old_conf = _read_json(self._p("conf.json"))
        khoa = str(old_conf.get("khoa") or "").strip()
        if len(khoa) < 24:
            khoa = _rand_str(48)
        self._khoa = khoa
        conf = {
            "khoa": khoa,
            "api": "%s:%d" % (self.api_host, self.api_port),
            "dir": self.dir,
            "tor": tor_exe,
            "vpngate": True,
            "tor_on": bool(tor_on),
            "tun": True,
            "thang": ["cloudblue.vn", "supabase.co"],
            "nghi_phut": 0,
        }
        _write_json_atomic(self._p("conf.json"), conf)
        return conf

    def goi(self, method, path, body=None, timeout=15):
        """Gọi API HTTP cục bộ 127.0.0.1:12097 kèm X-Khoa, không đi qua proxy hệ thống."""
        khoa = self._load_khoa()
        conn = None
        try:                                         # 02.01c · #184: Windows mất ~2 giây mới báo cổng đóng → tự hỏi nhanh trong 0,8 giây
            socket.create_connection((self.api_host, self.api_port), 0.8).close()
        except OSError:
            return {"ok": False, "ma": "tat", "loi": "Công cụ đổi IP chưa chạy."}
        try:
            conn = http.client.HTTPConnection(self.api_host, self.api_port, timeout=timeout)
            hdrs = {"X-Khoa": khoa, "Connection": "close"}
            payload = None
            if body is not None:
                payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
                hdrs["Content-Type"] = "application/json"
            conn.request(method, path, body=payload, headers=hdrs)
            resp = conn.getresponse()
            raw = resp.read(4 << 20)
            try:
                data = json.loads(raw.decode("utf-8", "replace")) if raw else {}
            except Exception:
                return {"ok": False, "ma": "mang", "loi": "Phản hồi không hợp lệ."}
            if not isinstance(data, dict):
                return {"ok": False, "ma": "mang", "loi": "Phản hồi không hợp lệ."}
            if resp.status == 403:
                return {"ok": False, "ma": "sai_mk", "loi": "Sai khoá điều khiển."}
            return data
        except socket.timeout:
            return {"ok": False, "ma": "qua_gio", "loi": "Công cụ trả lời chậm, thử lại."}
        except OSError:
            return {"ok": False, "ma": "tat", "loi": "Công cụ đổi IP chưa chạy."}
        except Exception:
            return {"ok": False, "ma": "mang", "loi": "Không gọi được công cụ đổi IP."}
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

    def _spawn(self):
        exe = self._p("cbvpn.exe")
        conf = self._p("conf.json")
        env = dict(os.environ)
        gd = env.get("GODEBUG", "")
        if "x509usefallbackroots=1" not in gd:
            env["GODEBUG"] = (gd + "," if gd else "") + "x509usefallbackroots=1"
        kw = {
            "cwd": self.dir,
            "env": env,
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "close_fds": True,
        }
        if WIN:
            kw["creationflags"] = 0x08000000 | 0x00000200  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
        return subprocess.Popen([exe, "tun", "-c", conf], **kw)

    def bat(self):
        """Đảm bảo cbvpn.exe đúng bản VPN_VER đang chạy và trả lời GET /tt trong ≤ 12 giây."""
        with _FileLock(self._p("pcvpn.lock"), ttl=LOCK_TAI_S, wait=45.0):
            tt = self.goi("GET", "/tt", timeout=2)
            if not tt.get("ok"):
                tt = self._cho_tra_loi()
            if tt.get("ok"):
                if str(tt.get("ver") or "") == VPN_VER:
                    return True, ""
                try:
                    self.tai_san()                   # 02.01c · #184: tải đủ bản mới rồi mới tắt bản cũ; chưa tải được thì dùng tiếp bản cũ
                except Exception as e:
                    self.log("[vpn] chua tai duoc ban moi (%s) -> dung tiep ban dang chay" % str(e)[:120])
                    return True, ""
                self.log("[vpn] ban cu (%s != %s) -> tat de bat ban moi" % (tt.get("ver"), VPN_VER))
                self.goi("POST", "/tat", timeout=3)
                t0 = time.time()
                while time.time() - t0 < 5.0:
                    if not self.goi("GET", "/tt", timeout=1).get("ok"):
                        break
                    time.sleep(0.25)

            sot = self._tien_trinh(tat=True)
            if sot:
                self.log("[vpn] da tat tien trinh treo: %s" % ", ".join(sot)[:100])
            try:
                self.chuan_bi()
            except RuntimeError as e:
                return False, str(e)
            except Exception as e:
                self.log("[vpn] chuan bi loi: %s" % str(e)[:160])
                return False, "Không chuẩn bị được công cụ đổi IP."

            try:
                proc = self._spawn()
            except Exception as e:
                self.log("[vpn] khong bat duoc cbvpn.exe: %s" % str(e)[:160])
                return False, "Không khởi động được công cụ đổi IP."

            deadline = time.time() + 12.0
            while time.time() < deadline:
                if proc is not None and proc.poll() is not None:
                    self.log("[vpn] cbvpn.exe thoat som ma %s" % proc.returncode)
                    return False, "Công cụ đổi IP thoát sớm."
                if self.goi("GET", "/tt", timeout=1.5).get("ok"):
                    self._don_rac()
                    return True, ""
                time.sleep(0.2)
            self.log("[vpn] cho GET /tt qua 12 giay khong tra loi")
            return False, "Công cụ đổi IP khởi động quá lâu."

    def _bat_bg(self):
        with self._bg_lock:
            if self._bg_starting:
                return
            self._bg_starting = True

        def _run():
            try:
                self.bat()
            except Exception as e:
                self.log("[vpn] bat ngam loi: %s" % str(e)[:120])
            finally:
                with self._bg_lock:
                    self._bg_starting = False

        threading.Thread(target=_run, name="pcvpn-start", daemon=True).start()

    def _touch_seen(self):
        now = time.time()
        self._last_seen = now
        try:
            os.makedirs(self.dir, exist_ok=True)
            with open(self._p("seen.t"), "w", encoding="ascii", newline="\n") as f:
                f.write("%.0f\n" % now)
        except OSError:
            pass

    def _read_seen(self):
        t = self._last_seen
        try:
            with open(self._p("seen.t"), "r", encoding="ascii") as f:
                v = float(f.read().strip())
                if v > t:
                    t = v
        except Exception:
            pass
        return t

    def _read_saved(self):
        return _read_json(self._p("vpn.json"))

    def _save_state(self, st):
        _write_json_atomic(self._p("vpn.json"), st)

    def _clear_state(self):
        try:
            p = self._p("vpn.json")
            if os.path.exists(p):
                os.remove(p)
        except OSError:
            pass

    def _nho_ghi(self, nuoc, tong, chon):
        """02.01c · #184: nhớ danh sách nước (≤ 1 lần / 10 phút) để lúc công cụ chưa chạy khách vẫn chọn được ngay."""
        now = time.time()
        if not nuoc or now - self._nho_t < 600.0:
            return
        self._nho_t = now
        if len(nuoc) < 0.7 * len(self._nho_doc(2 * 86400.0)[0]):        # vừa bật, chưa dò xong → 1 phút sau xem lại
            self._nho_t = now - 540.0
            return
        try:
            _write_json_atomic(self._p("nuoc_nho.json"), {"t": int(now), "tong": int(tong or 0), "chon": list(chon or []), "nuoc": nuoc})
        except Exception:
            pass

    def _nho_doc(self, han=NHO_HAN_S):
        d = _read_json(self._p("nuoc_nho.json"))
        try:
            if isinstance(d.get("nuoc"), list) and d["nuoc"] and -86400 < time.time() - float(d.get("t") or 0) < han:
                return d["nuoc"], int(d.get("tong") or 0), [str(x) for x in (d.get("chon") or [])]
        except (TypeError, ValueError):
            pass
        return [], 0, []

    def _fmt_status(self, may, saved=None, nuoc=None, dang_bat=False, tong=None, chon_nhanh=None):
        m = may if isinstance(may, dict) else {}
        sv = saved if isinstance(saved, dict) else {}
        on = bool(m.get("on"))
        sv_cc = str(sv.get("cc") or "").strip().upper()
        chon = str(m.get("chon") or "").strip().upper()
        if not chon and on and sv_cc in _CHON_DAC_BIET:
            chon = sv_cc
        cc_out = str(m.get("cc") or ("" if sv_cc in _CHON_DAC_BIET else (sv_cc if on else "")) or "")
        out = {
            "ok": True,
            "on": on,
            "cc": cc_out,
            "ip": str(m.get("ip") or ""),
            "loai": str(m.get("loai") or ""),
            "ms": int(m.get("ms") or 0),
            "mbps": int(m.get("mbps") or 0),
            "tu": int(m.get("tu") or 0),
            "trang": str(m.get("trang") or ("dang" if on else "tat")),
            "loi": str(m.get("loi") or ""),
            "xoay": str(m.get("xoay") or sv.get("xoay") or "giu"),
            "phut": int(m.get("phut") or sv.get("phut") or 15),
            "ngat": False,                           # 02/01r7 · #181: bỏ « rớt VPN thì ngắt mạng », luôn false
            "ke": int(m.get("ke") or 0),
            "bat": True,
        }
        if chon:                                     # 02/01r7 · #180: chuyển tiếp lựa chọn đặc biệt (XR / XA)
            out["chon"] = ma_ra(chon)
        if nuoc is not None:
            out["nuoc"] = nuoc
            if tong is not None:
                out["tong"] = int(tong)
            if chon_nhanh is not None:
                out["chon_nhanh"] = chon_nhanh
        if dang_bat:
            out["dang_bat"] = True
        return out

    def _wait_card_on(self, timeout=8.0):
        deadline = time.time() + timeout
        last_loi = ""
        while time.time() < deadline:
            card = _read_json(self._p("card.json"))
            if card.get("bat") is True:
                return True, ""
            if card.get("loi"):
                last_loi = str(card.get("loi"))
            time.sleep(0.25)
        card = _read_json(self._p("card.json"))
        if card.get("bat") is True:
            return True, ""
        return False, str(card.get("loi") or last_loi or "het thoi gian cho card.json")

    def _kill_by_card_pid(self):
        card = _read_json(self._p("card.json"))
        try:
            pid = int(card.get("pid") or 0)
        except (TypeError, ValueError):
            pid = 0
        if pid <= 0 or not WIN:
            return False
        try:
            r = subprocess.run(
                ["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"],
                capture_output=True,
                timeout=10,
                creationflags=0x08000000,
            )
            txt = (r.stdout or b"").decode("utf-8", "replace").lower()
            if "cbvpn.exe" not in txt:
                return False
            subprocess.run(
                ["taskkill", "/F", "/PID", str(pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
                creationflags=0x08000000,
            )
            return True
        except Exception:
            return False

    def _err(self, ma, loi, rid=None):
        r = {"ok": False, "ma": ma, "loi": loi}
        if rid is not None:
            r["_req"] = rid
        return r

    def xu_ly(self, req):
        """Xử lý yêu cầu điều khiển VPN từ web (qua C_MACRO do='vpn')."""
        if not isinstance(req, dict):
            return {"ok": False, "ma": "sai_yc", "loi": "Yêu cầu không hợp lệ."}
        rid = req.get("_req")
        v = str(req.get("v") or "get").strip().lower()
        self._touch_seen()

        def _ret(d):
            if rid is not None:
                d["_req"] = rid
            return d

        if v == "get":
            want_nuoc = req.get("nuoc", 1) not in (0, "0", False)
            tt = self.goi("GET", "/tt", timeout=2)
            if not tt.get("ok"):
                if not self._has_pins():
                    return self._err("chua_phat_hanh", MSG_UNRELEASED, rid)
                self._bat_bg()
                sv = self._read_saved()
                sv_cc = str(sv.get("cc") or "").strip().upper()
                la_db = sv_cc in _CHON_DAC_BIET      # 02/01r7 · #180: lưu XR / XA khi cbvpn chưa chạy
                res = {
                    "ok": True,
                    "on": bool(sv.get("on")),
                    "cc": "" if (la_db or not sv.get("on")) else sv_cc,
                    "ip": "",
                    "loai": "",
                    "ms": 0,
                    "mbps": 0,
                    "tu": 0,
                    "trang": "noi" if sv.get("on") else "tat",
                    "loi": "",
                    "xoay": str(sv.get("xoay") or "giu"),
                    "phut": int(sv.get("phut") or 15),
                    "ngat": False,
                    "ke": 0,
                    "bat": True,
                }
                if sv.get("on") and la_db:
                    res["chon"] = ma_ra(sv_cc)
                nho = self._nho_doc()                # 02.01c · #184: có danh sách đã nhớ thì khách chọn được ngay, không báo « đang chuẩn bị »
                if not nho[0]:
                    res["dang_bat"] = True
                if want_nuoc:
                    res["nuoc"], res["tong"], res["chon_nhanh"] = nho
                return _ret(res)
            rm = self.goi("GET", "/may?ten=vps", timeout=5)
            may = rm.get("may") if rm.get("ok") else {}
            nuoc = None
            tong = None
            chon_nhanh = None
            if want_nuoc:
                rn = self.goi("GET", "/nuoc", timeout=5)
                if rn.get("ok"):
                    nuoc = [{k: x[k] for k in x if k != "rbx"} for x in (rn.get("nuoc") if isinstance(rn.get("nuoc"), list) else []) if isinstance(x, dict)]
                    try:
                        tong = int(rn.get("tong") or 0)
                    except (TypeError, ValueError):
                        tong = 0
                    chon_nhanh = [ma_ra(x) for x in rn.get("chon")] if isinstance(rn.get("chon"), list) else []
                    self._nho_ghi(nuoc, tong, chon_nhanh)
                if not nuoc:
                    nuoc, tong, chon_nhanh = self._nho_doc()
            return _ret(self._fmt_status(may, self._read_saved(), nuoc=nuoc, tong=tong, chon_nhanh=chon_nhanh))

        if v == "dat":
            cc = ma_vao(req.get("cc"))
            xoay = str(req.get("xoay") or "giu").strip().lower()
            try:
                phut = int(req.get("phut", 15))
            except (TypeError, ValueError):
                phut = -1
            if not _CC_RE.match(cc) or xoay not in ("giu", "phien", "phut") or not (5 <= phut <= 240):
                return self._err("sai_yc", "Yêu cầu không hợp lệ.", rid)
            ok, msg = self.bat()
            if not ok:
                return self._err("chua_phat_hanh" if msg == MSG_UNRELEASED else "tat", msg, rid)
            sv = self._read_saved()
            mk = str(sv.get("mk") or "")
            if len(mk) < 8 or len(mk) > 64:
                mk = _rand_str(24)
            r = self.goi("POST", "/dat", {
                "may": "vps", "mk": mk, "cc": cc, "xoay": xoay, "phut": phut, "ngat": False,      # #181: không bao giờ ngắt mạng
            }, timeout=50)
            if not r.get("ok"):
                return self._err(str(r.get("ma") or "loi"), _cau_loi_pc(r, cc), rid)
            self._save_state({"on": True, "cc": cc, "xoay": xoay, "phut": phut, "ngat": False, "mk": mk})
            ok_card, why = self._wait_card_on(timeout=8.0)
            if not ok_card:
                self.log("[vpn] card mang ao khong mo duoc: %s" % why[:160])
                self.goi("POST", "/bo", {"may": "vps"}, timeout=5)
                self._clear_state()
                return self._err("card", MSG_NO_CARD, rid)
            return _ret(self._fmt_status(r.get("may"), self._read_saved()))

        if v == "doi":
            r = self.goi("POST", "/doi", {"may": "vps"}, timeout=50)
            sv = self._read_saved()
            if r.get("ma") == "tat" and sv.get("on") and sv.get("cc"):      # 02.01c: công cụ vừa tắt → tự bật lại rồi nối, không báo lỗi cho khách
                ok, msg = self.bat()
                if not ok:
                    return self._err("tat", msg, rid)
                r = self.goi("POST", "/dat", {
                    "may": "vps", "mk": str(sv.get("mk") or "") or _rand_str(24), "cc": sv["cc"], "xoay": sv.get("xoay", "giu"),
                    "phut": int(sv.get("phut") or 15), "ngat": False,
                }, timeout=50)
            if not r.get("ok"):
                return self._err(str(r.get("ma") or "loi"), str(r.get("loi") or "Không đổi được IP."), rid)
            return _ret(self._fmt_status(r.get("may"), self._read_saved()))

        if v == "cai":
            xoay = str(req.get("xoay") or "giu").strip().lower()
            try:
                phut = int(req.get("phut", 15))
            except (TypeError, ValueError):
                phut = -1
            if xoay not in ("giu", "phien", "phut") or not (5 <= phut <= 240):
                return self._err("sai_yc", "Yêu cầu không hợp lệ.", rid)
            r = self.goi("POST", "/cai", {"may": "vps", "xoay": xoay, "phut": phut, "ngat": False}, timeout=15)
            if not r.get("ok"):
                return self._err(str(r.get("ma") or "loi"), str(r.get("loi") or "Không lưu được cài đặt."), rid)
            sv = self._read_saved()
            if sv.get("on"):
                sv["xoay"], sv["phut"], sv["ngat"] = xoay, phut, False
                self._save_state(sv)
            return _ret(self._fmt_status(r.get("may"), sv))

        if v == "tat":
            r = self.goi("POST", "/bo", {"may": "vps"}, timeout=10)
            self._clear_state()
            if not r.get("ok"):
                self._kill_by_card_pid()
            return _ret(self._fmt_status({"on": False, "trang": "tat"}))

        return self._err("sai_yc", "Lệnh không hợp lệ.", rid)

    def canh(self):
        """Gọi định kỳ mỗi ~30 giây từ pcagent: tự bật lại nếu đang bật mà chết; tự tắt sau 10 phút rảnh."""
        try:
            now = time.time()
            sv = self._read_saved()
            if sv.get("on"):
                tt = self.goi("GET", "/tt", timeout=3)
                if tt.get("ok") and (str(tt.get("ver") or "") == VPN_VER or not self._has_pins()):   # khác bản → bat() tắt bản cũ, bật bản mới
                    self._fail_cnt = 0
                    self._next_try = 0.0
                    return
                if now < self._next_try:
                    return
                ok, msg = self.bat()
                if ok:
                    self._fail_cnt = 0
                    self._next_try = 0.0
                    rm = self.goi("GET", "/may?ten=vps", timeout=5)
                    if rm.get("ok") and not (rm.get("may") or {}).get("on") and sv.get("cc"):
                        mk = str(sv.get("mk") or _rand_str(24))
                        self.goi("POST", "/dat", {
                            "may": "vps",
                            "mk": mk,
                            "cc": sv["cc"],
                            "xoay": sv.get("xoay", "giu"),
                            "phut": int(sv.get("phut") or 15),
                            "ngat": False,
                        }, timeout=50)
                else:
                    delay = BACKOFF_STEPS[min(self._fail_cnt, len(BACKOFF_STEPS) - 1)]
                    self._fail_cnt += 1
                    self._next_try = now + delay
                    self.log("[vpn] canh bat lai that bai (%s), thu lai sau %ds" % (msg[:80], delay))
            else:
                tt = self.goi("GET", "/tt", timeout=2)
                if tt.get("ok"):
                    seen = self._read_seen()
                    if seen == 0.0:
                        self._touch_seen()
                    elif now - seen >= IDLE_STOP_S:
                        self.log("[vpn] ranh 10 phut -> tat cbvpn cho nhe may")
                        self.goi("POST", "/tat", timeout=3)
                elif not self._san_xong and now >= self._san_t and self._has_pins():
                    self._tai_san_canh(now)
        except Exception as e:
            try:
                self.log("[vpn] canh loi: %s" % str(e)[:120])
            except Exception:
                pass

    def _tai_san_canh(self, now):
        """02.01c · #184: VPS chưa dùng công cụ bao giờ → tải sẵn lúc rảnh (~30 MB, 1 lần), khách mở lần đầu là dùng được ngay."""
        try:
            self._secure_dir()
            if shutil.disk_usage(self.dir).free < TAI_SAN_TRONG:
                self._san_t = now + 3600.0
                return
            with _FileLock(self._p("pcvpn.lock"), ttl=LOCK_TAI_S, wait=1.0):
                self.tai_san()
            self._san_xong = True
            self.log("[vpn] da tai san cong cu doi IP")
        except Exception as e:
            self._san_loi += 1
            self._san_t = now + min(3600.0, 60.0 * 2 ** min(self._san_loi, 6))
            self.log("[vpn] tai san chua duoc (%s), thu lai sau %ds" % (str(e)[:80], self._san_t - now))

    def mo(self):
        """Khách vừa mở điều khiển (sau ≥ 60 giây không ai xem) -> nếu xoay=='phien' thì POST /mo."""
        try:
            now = time.time()
            gap = now - self._last_view
            self._last_view = now
            if gap < VIEW_GAP_S:
                return
            sv = self._read_saved()
            if sv.get("on") and sv.get("xoay") == "phien":
                self.goi("POST", "/mo", {"may": "vps"}, timeout=5)
        except Exception:
            pass
