# -*- coding: utf-8 -*-
# cb-gen: 2027010207
# windows/cbvpnctl.py — 02/01r5 · #173: điều khiển cbvpn.exe (Thay đổi IP máy) cho điện thoại đám mây & máy thật.
# Chỉ dùng thư viện chuẩn Python 3.8+. Cài cạnh phonectl.py ở thư mục HOME của máy chủ.

import ctypes
import gzip
import hashlib
import hmac
import io
import json
import os
import random
import re
import secrets
import shutil
import string
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

VPN_CTL = "02/01r7"
VPN_VER = "02.01b"
CBVPN_FILE = ("cbvpn.exe", "075b8e22e94debb3d9ae76e520954863cd8a4f5e74582bb1b87999e8adac9749")  # (tên file, SHA-256 hex) — rỗng = chưa phát hành
CBTOR_FILE = ("cbtor.zip", "bb0d5b70b77b644dcced04f5d6541bb7baf30380dfafa09aa72ef846e71bbb55")  # (tên file, SHA-256 hex) — rỗng = chưa phát hành
CONG_SOCKS = 12099
CONG_API = 12098
WIN = os.name == "nt"            # bài kiểm chạy trên Linux đặt True để thử đủ các nhánh

_REPO_API_DEF = "https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents"
_REPO_RAW_DEF = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main"
_LOCK_STALE_S = 180          # khoá tải cũ quá 3 phút thì bỏ qua
_SAN_SANG_LOCK_STALE_S = 90  # khoá khởi động cũ quá 90 giây thì bỏ qua
_MAX_ZIP_BYTES = 80 * 1024 * 1024  # tổng dung lượng giải nén tối đa 80 MB
_FAIL_COOL_S = 600           # tải hỏng → 10 phút sau mới thử lại
_ALNUM = string.ascii_letters + string.digits
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

_TEN_NUOC = {
    "XR": "web Roblox", "XA": "ngẫu nhiên",          # 02/01r7 · #180: lựa chọn nhanh đặc biệt
    "JP": "Nhật Bản", "KR": "Hàn Quốc", "US": "Mỹ", "SG": "Singapore",
    "TH": "Thái Lan", "VN": "Việt Nam", "TW": "Đài Loan", "HK": "Hồng Kông",
    "GB": "Anh", "UK": "Anh", "DE": "Đức", "FR": "Pháp", "NL": "Hà Lan",
    "CA": "Canada", "AU": "Úc", "NZ": "New Zealand", "ID": "Indonesia",
    "MY": "Malaysia", "PH": "Philippines", "IN": "Ấn Độ", "BR": "Brazil",
    "RU": "Nga", "CH": "Thụy Sĩ", "SE": "Thụy Điển", "NO": "Na Uy",
    "FI": "Phần Lan", "DK": "Đan Mạch", "PL": "Ba Lan", "CZ": "Séc",
    "AT": "Áo", "BE": "Bỉ", "ES": "Tây Ban Nha", "IT": "Ý",
    "PT": "Bồ Đào Nha", "IE": "Ireland", "RO": "Romania", "BG": "Bulgaria",
    "UA": "Ukraine", "TR": "Thổ Nhĩ Kỳ", "IL": "Israel", "AE": "UAE",
    "ZA": "Nam Phi", "MX": "Mexico", "AR": "Argentina", "CL": "Chile",
    "CO": "Colombia", "LU": "Luxembourg", "HU": "Hungary", "GR": "Hy Lạp",
    "SK": "Slovakia", "HR": "Croatia", "RS": "Serbia", "LT": "Litva",
    "LV": "Latvia", "EE": "Estonia", "IS": "Iceland", "MD": "Moldova",
    "KZ": "Kazakhstan", "PK": "Pakistan", "BD": "Bangladesh", "KH": "Campuchia",
    "LA": "Lào", "MM": "Myanmar", "CN": "Trung Quốc", "MO": "Ma Cao",
    # 02/01r7 · #180: bổ sung các nước còn thiếu
    "AZ": "Azerbaijan", "SC": "Seychelles", "VG": "Quần đảo Virgin thuộc Anh",
    "BA": "Bosnia và Herzegovina", "GD": "Grenada", "UZ": "Uzbekistan",
    "PY": "Paraguay", "KG": "Kyrgyzstan", "SI": "Slovenia", "PE": "Peru",
    "CR": "Costa Rica", "EC": "Ecuador", "GE": "Georgia", "AM": "Armenia",
    "NP": "Nepal", "LK": "Sri Lanka", "MN": "Mông Cổ", "JO": "Jordan",
    "QA": "Qatar", "KW": "Kuwait", "BY": "Belarus", "CY": "Síp",
    "MT": "Malta", "NG": "Nigeria", "KE": "Kenya", "MA": "Ma-rốc",
    "TN": "Tunisia",
}
_CHON_DAC_BIET = ("XR", "XA")                        # 02/01r7 · #180: mã lựa chọn đặc biệt thay cho mã nước
_VPNDS_MAX_BYTES = 2 * 1024 * 1024                   # 02/01r7 · #180: giới hạn thân /cpapi/vpnds 2 MB
_VPNDS_SKEW_S = 300                                  # 02/01r7 · #180: lệch đồng hồ tối đa 300 giây
_CANH_RAM_MIN_MB = 700                               # 02/01r7 · #180: dưới 700 MB trống thì không bật sẵn khi chưa có máy dùng
_CANH_LOI_MAX = 3                                    # 02/01r7 · #180: chết / không bật được 3 lần trong 10 phút → giãn 10 phút
_CANH_CUA_SO_S = 600
_canh_st = {}                                        # 02/01r7 · #180: {home_key: {"su_co": [t,...], "gian_den": float}}
_chia_se_lan = set()                                 # 02/01r7 · #180: đánh dấu đã chạy lần đầu sau khi bật (4 máy → sau đó 2 máy)
_chia_se_mo_t = {}                                   # 02/01r7 · #180: mốc bật vòng chia sẻ theo home (đợi 90 giây mới chạy lần đầu)

_MSG_CHUA_CO = "Máy chủ đang cập nhật công cụ đổi IP, thử lại sau ít phút."
_MSG_TAT = "Công cụ đổi IP đang khởi động lại, thử lại sau vài giây."
_TECH_WORDS_RE = re.compile(r"\b(cbproxy|cbvpn|socks5?|adb|http\s+\d{3}|errno|winerror|traceback)\b", re.I)


def da_phat_hanh():
    """True khi cả cbvpn.exe lẫn cbtor.zip đều đã có mã SHA-256 ghim."""
    return bool(str(CBVPN_FILE[1] or "").strip() and str(CBTOR_FILE[1] or "").strip())


def sach_loi(msg, mac_dinh="Chưa thực hiện được yêu cầu đổi IP, thử lại sau."):
    """Bảo đảm câu báo cho khách là tiếng Việt thường, không lộ tên kỹ thuật / mã lỗi thô."""
    s = str(msg or "").strip()
    if not s or _TECH_WORDS_RE.search(s):
        return mac_dinh
    return s


def cau_loi(res, cc="", mac_dinh=None):
    """Chuyển phản hồi lỗi từ dịch vụ đổi IP thành câu tiếng Việt gọn cho khách."""
    r = res if isinstance(res, dict) else {}
    ma = str(r.get("ma") or "").strip().lower()
    cc_u = str(cc or "").strip().upper()
    tn = ten_nuoc(cc_u) if cc_u else ""
    if mac_dinh is None:
        if cc_u == "XR":                             # 02/01r7 · #180: câu lỗi riêng cho lựa chọn nhanh
            mac_dinh = "Chưa tìm được IP vào web Roblox, thử lại sau ít phút."
        elif cc_u == "XA":
            mac_dinh = "Chưa nối được, thử lại giúp mình."
        else:
            mac_dinh = (f"Chưa nối được sang {tn}, thử lại hoặc chọn nước khác."
                        if tn else "Chưa đổi được IP, thử lại hoặc chọn nước khác.")
    if ma == "tat":
        return _MSG_TAT
    if ma == "het_ip_moi":
        return "Nước này tạm chưa có IP khác, thử lại sau ít phút."
    if ma == "nuoc_la":
        return f"Chưa hỗ trợ {tn or 'nước đã chọn'}, hãy chọn nước khác."
    if ma in ("qua_gio", "mang", "het_may"):
        return mac_dinh
    if ma == "khong_may":
        return "Máy chưa bật đổi IP."
    return sach_loi(r.get("loi"), mac_dinh)


def ten_nuoc(cc):
    """Tên nước tiếng Việt cho các nước hay gặp; không biết thì trả chính mã nước."""
    s = str(cc or "").strip().upper()
    if not s:
        return ""
    return _TEN_NUOC.get(s, s)


def ten_chon(may, cc=""):
    """02/01r7 · #180: trả tên nước thật từ trạng thái máy (may['cc']) nếu có, không thì ten_nuoc(cc)."""
    c_that = str(may.get("cc") or "").strip().upper() if isinstance(may, dict) else ""
    return ten_nuoc(c_that or cc)


def mk_moi():
    """Sinh mật khẩu SOCKS5 ngẫu nhiên 24 ký tự [A-Za-z0-9]."""
    return "".join(secrets.choice(_ALNUM) for _ in range(24))


def px_cho(ten, mk, host):
    """Cấu hình proxy SOCKS5 trỏ về cbvpn trên máy chủ."""
    return {
        "kind": "socks5",
        "host": str(host),
        "port": CONG_SOCKS,
        "user": str(ten),
        "pass": str(mk),
        "vpn": True,
    }


def _vpn_dir(home):
    return os.path.join(str(home), "vpn")


def _conf_path(home):
    return os.path.join(_vpn_dir(home), "conf.json")


_sha_nho = {}                # {đường dẫn: (cỡ, mốc sửa, mã)} — vòng canh 60 giây không phải đọc lại cả file


def _fsha256(fp):
    try:
        st = os.stat(fp)
        dau = (st.st_size, getattr(st, "st_mtime_ns", st.st_mtime))
        cu = _sha_nho.get(fp)
        if cu and cu[0] == dau:
            return cu[1]
        h = hashlib.sha256()
        with open(fp, "rb") as f:
            while True:
                b = f.read(65536)
                if not b:
                    break
                h.update(b)
        _sha_nho[fp] = (dau, h.hexdigest())
        return _sha_nho[fp][1]
    except OSError:
        return ""


def _read_repo_urls(home):
    api_base = _REPO_API_DEF
    raw_base = _REPO_RAW_DEF
    try:
        cf = os.path.join(str(home), "cloudphone.conf")
        if os.path.isfile(cf):
            with open(cf, encoding="utf-8", errors="ignore") as f:
                for ln in f:
                    ln = ln.strip()
                    if not ln or ln.startswith("#") or "=" not in ln:
                        continue
                    k, _, v = ln.partition("=")
                    k = k.strip(); v = v.strip().strip('"').strip("'")
                    if k == "REPO_API" and v:
                        api_base = v
                    elif k == "REPO_RAW" and v:
                        raw_base = v
    except OSError:
        pass
    api_w = api_base.rstrip("/") + "/windows/"
    raw_w = raw_base.rstrip("/") + "/windows/"
    return api_w, raw_w


def _read_conf(home):
    try:
        with open(_conf_path(home), encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _vpn_luon(home):
    """02/01r7 · #180: mặc định máy chủ luôn bật sẵn cbvpn (True); tắt khẩn bằng VPN_LUON=0 ở môi trường hoặc cloudphone.conf."""
    off_vals = ("0", "false", "no", "off")
    env_v = os.environ.get("VPN_LUON")
    if env_v is not None and env_v.strip() != "":
        return env_v.strip().lower() not in off_vals
    try:
        cf = os.path.join(str(home), "cloudphone.conf")
        if os.path.isfile(cf):
            with open(cf, encoding="utf-8-sig", errors="ignore") as f:
                for ln in f:
                    ln = ln.strip()
                    if not ln or ln.startswith("#") or "=" not in ln:
                        continue
                    k, _, v = ln.partition("=")
                    if k.strip() == "VPN_LUON":
                        val = v.strip().strip('"').strip("'")
                        if val != "":
                            return val.lower() not in off_vals
    except OSError:
        pass
    return True


def _ram_trong_mb():
    """02/01r7 · #180: đọc RAM vật lý còn trống (MB) qua GlobalMemoryStatusEx; lỗi hoặc khác Windows trả None."""
    if os.name != "nt":
        return None
    try:
        class _MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        st = _MEMORYSTATUSEX()
        st.dwLength = ctypes.sizeof(st)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return None
        return float(st.ullAvailPhys) / (1024.0 * 1024.0)
    except Exception:
        return None


def _ensure_conf(home, lan_ip=None):
    """Tạo hoặc cập nhật <home>/vpn/conf.json (giữ nguyên khoá 40 ký tự đã tạo).
    socks chỉ gồm 127.0.0.1:12099 + <lan_ip hiện tại>:12099 (thay cũ, không cộng dồn);
    lan_ip=None (điện thoại đám mây gọi) thì giữ địa chỉ mạng nhà đang có trong conf.json."""
    vd = _vpn_dir(home)
    os.makedirs(vd, exist_ok=True)
    cur = _read_conf(home)
    khoa = str(cur.get("khoa") or "")
    if len(khoa) < 24:
        khoa = "".join(secrets.choice(_ALNUM) for _ in range(40))
    local_s = f"127.0.0.1:{CONG_SOCKS}"
    lan_clean = str(lan_ip or "").strip()
    if lan_clean:
        socks = [local_s]
        lan_s = f"{lan_clean}:{CONG_SOCKS}"
        if lan_s != local_s:
            socks.append(lan_s)
    else:
        socks = [local_s]
        for s in (cur.get("socks") or []):
            if isinstance(s, str):
                s = s.strip()
                if s and s not in socks:
                    socks.append(s)
    api_addr = str(cur.get("api") or f"127.0.0.1:{CONG_API}")
    vd_norm = vd.replace("\\", "/")
    tor_exe = os.path.join(vd, "tor", "tor.exe").replace("\\", "/")
    luon = _vpn_luon(home)                           # 02/01r7 · #180: luôn bật sẵn trên máy chủ trừ khi VPN_LUON=0
    conf = {
        "khoa": khoa,
        "socks": socks,
        "api": api_addr,
        "dir": vd_norm,
        "tor": tor_exe,
        "vpngate": True,
        "tor_on": True,
        "moi_ham": 3,
        "toi_da_ham": 40,
        "toi_da_tor": 12,
        "luon": luon,
        "nghi_phut": 0 if luon else 30,
    }
    if cur != conf:
        fp = _conf_path(home)
        tmp = fp + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(conf, f, ensure_ascii=False, indent=2)
        os.replace(tmp, fp)
    return conf


def _giai_nen_an_toan(zip_path, dest_dir, max_bytes=_MAX_ZIP_BYTES, strip_root=None):
    """Giải nén zip vào thư mục tạm rồi đổi tên sang dest_dir; chặn zip-slip và giới hạn tổng dung lượng ≤ 80 MB."""
    dest_abs = os.path.abspath(dest_dir)
    parent = os.path.dirname(dest_abs)
    os.makedirs(parent, exist_ok=True)
    tmp_dir = tempfile.mkdtemp(prefix=".cbtor_tmp_", dir=parent)
    base = os.path.realpath(tmp_dir)
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            infos = zf.infolist()
            total_hdr = 0
            entries = []
            for info in infos:
                nm = info.filename
                if not nm:
                    continue
                norm = nm.replace("\\", "/")
                if norm.startswith("/") or os.path.isabs(nm) or (len(norm) >= 2 and norm[1] == ":"):
                    raise ValueError(f"Đường dẫn zip không hợp lệ: {nm}")
                parts = [p for p in norm.split("/") if p]
                if any(p == ".." or ":" in p for p in parts):
                    raise ValueError(f"Đường dẫn zip thoát thư mục: {nm}")
                if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                    raise ValueError(f"Không cho phép liên kết tượng trưng trong zip: {nm}")
                if strip_root and parts and parts[0] == strip_root:
                    parts = parts[1:]
                target = os.path.realpath(os.path.join(base, *parts)) if parts else base
                if target != base and not target.startswith(base + os.sep):
                    raise ValueError(f"Đường dẫn zip thoát thư mục: {nm}")
                if not (nm.endswith("/") or info.is_dir()):
                    total_hdr += max(0, int(info.file_size or 0))
                    if total_hdr > max_bytes:
                        raise ValueError("Gói dữ liệu vượt quá dung lượng giải nén cho phép.")
                entries.append((info, parts, nm.endswith("/") or info.is_dir()))

            total_written = 0
            for info, parts, is_dir in entries:
                if not parts:
                    continue
                target = os.path.join(base, *parts)
                if is_dir:
                    os.makedirs(target, exist_ok=True)
                else:
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with zf.open(info, "r") as src, open(target, "wb") as dst:
                        while True:
                            buf = src.read(65536)
                            if not buf:
                                break
                            total_written += len(buf)
                            if total_written > max_bytes:
                                raise ValueError("Gói dữ liệu vượt quá dung lượng giải nén cho phép.")
                            dst.write(buf)
        old_dir = None
        if os.path.exists(dest_abs):
            old_dir = tmp_dir + ".old"
            os.rename(dest_abs, old_dir)
        try:
            os.rename(tmp_dir, dest_abs)
        except Exception:
            if old_dir and os.path.exists(old_dir) and not os.path.exists(dest_abs):
                try:
                    os.rename(old_dir, dest_abs)
                except OSError:
                    pass
            raise
        if old_dir:
            shutil.rmtree(old_dir, ignore_errors=True)
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise


def _tai_lock_acquire(vd):
    lf = os.path.join(vd, "tai.lock")
    now = time.time()
    try:
        if os.path.isfile(lf):
            try:
                t0 = float(open(lf, encoding="utf-8").read().strip() or "0")
            except Exception:
                t0 = os.path.getmtime(lf)
            if now - t0 < _LOCK_STALE_S:
                return None
            try:
                os.remove(lf)
            except OSError:
                pass
        fd = os.open(lf, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(str(now))
        return lf
    except OSError:
        return None


def _tai_lock_release(lf):
    if lf:
        try:
            os.remove(lf)
        except OSError:
            pass


def _fail_cool_active(vd, fn):
    ff = os.path.join(vd, "tai_loi.json")
    try:
        d = json.load(open(ff, encoding="utf-8"))
        t = float((d or {}).get(fn) or 0)
        return (time.time() - t) < _FAIL_COOL_S
    except Exception:
        return False


def _fail_cool_mark(vd, fn, ok=False):
    ff = os.path.join(vd, "tai_loi.json")
    try:
        d = json.load(open(ff, encoding="utf-8")) if os.path.isfile(ff) else {}
        if not isinstance(d, dict):
            d = {}
    except Exception:
        d = {}
    if ok:
        d.pop(fn, None)
    else:
        d[fn] = time.time()
    try:
        with open(ff + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(ff + ".tmp", ff)
    except OSError:
        pass


def _tai_file(home, fn, want_sha256):
    """Tải 1 file từ GitHub (API raw rồi raw.githubusercontent), kiểm SHA-256 ghim, ghi .tmp rồi đổi tên."""
    vd = _vpn_dir(home)
    os.makedirs(vd, exist_ok=True)
    fp = os.path.join(vd, fn)
    want = str(want_sha256 or "").strip().lower()
    if want and _fsha256(fp).lower() == want:
        return fp
    if not want:
        return None
    if _fail_cool_active(vd, fn):
        return None
    api_w, raw_w = _read_repo_urls(home)
    urls = (
        (api_w + fn, {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
        (raw_w + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"}),
    )
    for url, hdr in urls:
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if hashlib.sha256(data).hexdigest().lower() == want:
                tmp = fp + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(data)
                os.replace(tmp, fp)
                _fail_cool_mark(vd, fn, ok=True)
                return fp
        except Exception:
            pass
    _fail_cool_mark(vd, fn, ok=False)
    return None


def _dam_bao_file(home):
    """Bảo đảm có đủ cbvpn.exe + tor/ đúng SHA-256. Trả (ok, câu báo)."""
    fn_vpn, sha_vpn = CBVPN_FILE[0], str(CBVPN_FILE[1] or "").strip().lower()
    fn_tor, sha_tor = CBTOR_FILE[0], str(CBTOR_FILE[1] or "").strip().lower()
    if not sha_vpn or not sha_tor:
        return False, _MSG_CHUA_CO
    vd = _vpn_dir(home)
    os.makedirs(vd, exist_ok=True)
    vpn_fp = os.path.join(vd, fn_vpn)
    tor_fp = os.path.join(vd, fn_tor)
    tor_dir = os.path.join(vd, "tor")
    tor_mark = os.path.join(tor_dir, ".cbtor.sha256")
    tor_exe = os.path.join(tor_dir, "tor.exe")

    need_vpn = _fsha256(vpn_fp).lower() != sha_vpn
    need_tor_zip = _fsha256(tor_fp).lower() != sha_tor
    need_tor_ext = need_tor_zip or (not os.path.isfile(tor_exe))
    if not need_tor_ext:
        try:
            if open(tor_mark, encoding="utf-8").read().strip().lower() != sha_tor:
                need_tor_ext = True
        except OSError:
            need_tor_ext = True
    if not need_vpn and not need_tor_ext:
        return True, ""

    lf = _tai_lock_acquire(vd)
    if lf is None:
        return False, "Đang tải công cụ đổi IP, thử lại sau ít phút."
    try:
        if need_vpn:
            if not _tai_file(home, fn_vpn, sha_vpn):
                return False, "Chưa tải được công cụ đổi IP, thử lại sau vài phút."
        if need_tor_zip:
            if not _tai_file(home, fn_tor, sha_tor):
                return False, "Chưa tải được dữ liệu cho công cụ đổi IP, thử lại sau vài phút."
        if need_tor_ext:
            # Nếu trong zip mọi mục đều nằm dưới thư mục đầu "tor/" thì bỏ tiền tố đó để giải gọn vào <home>/vpn/tor
            with zipfile.ZipFile(tor_fp, "r") as zf:
                names = [n.replace("\\", "/") for n in zf.namelist() if n]
            has_tor_root = bool(names) and all(n == "tor" or n == "tor/" or n.startswith("tor/") for n in names)
            _giai_nen_an_toan(tor_fp, tor_dir, strip_root="tor" if has_tor_root else None)
            os.makedirs(tor_dir, exist_ok=True)
            with open(tor_mark, "w", encoding="utf-8") as f:
                f.write(sha_tor)
        return True, ""
    except Exception:
        return False, "Chưa chuẩn bị được công cụ đổi IP, thử lại sau ít phút."
    finally:
        _tai_lock_release(lf)


def goi(home, method, path, body=None, timeout=50):
    """Gọi API HTTP cục bộ của cbvpn (127.0.0.1:12098). Không nối được → ma='tat'."""
    conf = _read_conf(home)
    api = str(conf.get("api") or f"127.0.0.1:{CONG_API}").strip()
    khoa = str(conf.get("khoa") or "")
    url = f"http://{api}{path}"
    hdr = {"X-Khoa": khoa, "Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        hdr["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdr, method=str(method).upper())
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            j = json.loads(raw) if raw.strip() else {}
            return j if isinstance(j, dict) else {"ok": False, "ma": "loi", "loi": "Phản hồi không hợp lệ."}
    except urllib.error.HTTPError as e:
        try:
            raw = e.read().decode("utf-8", "replace")
            j = json.loads(raw) if raw.strip() else {}
            if isinstance(j, dict):
                return j
        except Exception:
            pass
        return {"ok": False, "ma": "loi", "loi": "Công cụ đổi IP gặp sự cố tạm thời, thử lại sau vài giây."}
    except Exception:
        return {"ok": False, "ma": "tat", "loi": _MSG_TAT}


def _san_sang_lock_acquire(vd, wait_s=30, stale_s=_SAN_SANG_LOCK_STALE_S):
    """Khoá file O_EXCL (hạn 90 giây) giữa cpapi và cloudphoned để không bật 2 cbvpn cùng lúc."""
    os.makedirs(vd, exist_ok=True)
    lf = os.path.join(vd, "san_sang.lock")
    deadline = time.time() + max(0.0, float(wait_s or 0))
    while True:
        now = time.time()
        try:
            if os.path.isfile(lf):
                try:
                    t0 = float(open(lf, encoding="utf-8").read().strip() or "0")
                except Exception:
                    t0 = os.path.getmtime(lf)
                if now - t0 >= stale_s:
                    try:
                        os.remove(lf)
                    except OSError:
                        pass
            fd = os.open(lf, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(f"{now}\n")
            return lf
        except OSError:
            if time.time() >= deadline:
                return None
            time.sleep(0.2)


def _san_sang_lock_release(lf):
    if lf:
        try:
            os.remove(lf)
        except OSError:
            pass


def _kiem_va_tat_pid(pid):
    """Kiểm tiến trình mang pid đúng là cbvpn.exe rồi mới buộc tắt."""
    try:
        pid_i = int(pid)
    except (TypeError, ValueError):
        return False
    if pid_i <= 0 or os.name != "nt":
        return False
    nowin = 0x08000000
    try:
        r = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid_i}", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=5, creationflags=nowin,
        )
        out = (r.stdout or "").strip()
        if not out or "cbvpn.exe" not in out.lower():
            return False
        # Đảm bảo cột đầu tiên (tên tiến trình) đúng là "cbvpn.exe"
        first = out.splitlines()[0].split(",")[0].strip().strip('"').lower()
        if first != "cbvpn.exe":
            return False
        subprocess.run(
            ["taskkill", "/PID", str(pid_i), "/F"],
            capture_output=True, text=True, timeout=5, creationflags=nowin,
        )
        return True
    except Exception:
        return False


def _dung_tien_trinh(home, tt, timeout=8.0):
    """Gọi /tat và chờ tiến trình thoát (≤ 8 giây); quá hạn thì kiểm đúng tên cbvpn.exe theo pid rồi tắt."""
    goi(home, "POST", "/tat", {}, timeout=5)
    t_stop = time.time()
    while time.time() - t_stop < float(timeout):
        time.sleep(0.4)
        r = goi(home, "GET", "/tt", timeout=1.5)
        if not r.get("ok"):
            return True
    pid = (tt or {}).get("pid") if isinstance(tt, dict) else None
    if pid and _kiem_va_tat_pid(pid):
        t_k = time.time()
        while time.time() - t_k < 2.0:
            time.sleep(0.25)
            r = goi(home, "GET", "/tt", timeout=1.0)
            if not r.get("ok"):
                return True
    return False


def _can_khoi_dong_lai(tt, lan_ip=None):
    """True nếu cbvpn đang chạy nhưng khác phiên bản hoặc thiếu địa chỉ lan_ip trong trường 'nghe'."""
    if not isinstance(tt, dict) or not tt.get("ok"):
        return True
    if str(tt.get("ver") or "") != VPN_VER:
        return True
    lan_clean = str(lan_ip or "").strip()
    if lan_clean and isinstance(tt.get("nghe"), list):
        want = f"{lan_clean}:{CONG_SOCKS}"
        if want not in tt["nghe"]:
            return True
    return False


def _bat_tien_trinh(home):
    """Bật cbvpn.exe tách hẳn khỏi tiến trình Python."""
    vd = _vpn_dir(home)
    exe = os.path.join(vd, CBVPN_FILE[0])
    cf = _conf_path(home)
    cmd = [exe, "chay", "-c", cf]
    base_fl = 0x00000008 | 0x00000200 | 0x08000000  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
    breakaway = 0x01000000                           # CREATE_BREAKAWAY_FROM_JOB
    for fl in (base_fl | breakaway, base_fl):
        try:
            subprocess.Popen(
                cmd,
                cwd=vd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=fl,
                close_fds=True,
            )
            return True, ""
        except OSError:
            pass
    return False, "Chưa bật được công cụ đổi IP, thử lại sau ít phút."


def san_sang(home, lan_ip=None, cho=60):
    """Bảo đảm có file đúng SHA-256 + cbvpn.exe đúng bản đang chạy và trả lời API."""
    if not WIN:
        return False, "Công cụ đổi IP chỉ hỗ trợ máy chủ Windows."
    if not da_phat_hanh():
        return False, _MSG_CHUA_CO

    # Đường nhanh: tiến trình đang chạy đúng bản và đã nghe đủ địa chỉ cần thiết
    tt = goi(home, "GET", "/tt", timeout=3)
    if tt.get("ok") and not _can_khoi_dong_lai(tt, lan_ip=lan_ip):
        _ensure_conf(home, lan_ip=lan_ip)
        return True, ""

    vd = _vpn_dir(home)
    lf = _san_sang_lock_acquire(vd, wait_s=min(max(5, int(cho or 60)), _SAN_SANG_LOCK_STALE_S))
    if lf is None:
        return False, "Công cụ đổi IP đang khởi động, thử lại sau vài giây."
    try:
        # Kiểm lại sau khi lấy khoá (tiến trình Python khác có thể vừa khởi động xong)
        tt = goi(home, "GET", "/tt", timeout=3)
        if tt.get("ok"):
            if not _can_khoi_dong_lai(tt, lan_ip=lan_ip):
                _ensure_conf(home, lan_ip=lan_ip)
                return True, ""
            _ensure_conf(home, lan_ip=lan_ip)
            _dung_tien_trinh(home, tt, timeout=8.0)

        ok_f, msg_f = _dam_bao_file(home)
        if not ok_f:
            return False, msg_f

        _ensure_conf(home, lan_ip=lan_ip)
        ok_p, msg_p = _bat_tien_trinh(home)
        if not ok_p:
            return False, msg_p

        t0 = time.time()
        while time.time() - t0 < max(1, int(cho or 60)):
            time.sleep(0.5)
            r = goi(home, "GET", "/tt", timeout=2)
            if r.get("ok"):
                return True, ""
        return False, "Công cụ đổi IP khởi động quá lâu, thử lại sau ít giây."
    finally:
        _san_sang_lock_release(lf)


def trang(home, ten, luu=None, nuoc=True):
    """Đọc trạng thái VPN của 1 máy đúng dạng GET /cpapi/<id>/vpn."""
    q = "/may?ten=" + urllib.parse.quote(str(ten or ""), safe="")
    rm = goi(home, "GET", q, timeout=5)
    if not rm.get("ok") and rm.get("ma") == "tat":
        if isinstance(luu, dict) and luu.get("cc"):
            luu_cc = str(luu.get("cc") or "").strip().upper()
            la_db = luu_cc in _CHON_DAC_BIET         # 02/01r7 · #180: lưu XR / XA khi cbvpn chưa chạy → cc="", chon=mã đó
            out = {
                "ok": True,
                "on": True,
                "cc": "" if la_db else str(luu.get("cc") or ""),
                "ip": "",
                "loai": "",
                "ms": 0,
                "tu": 0,
                "trang": "noi",
                "loi": "",
                "xoay": str(luu.get("xoay") or "giu"),
                "phut": int(luu.get("phut") or 30),
                "ngat": False,                       # 02/01r7 · #181: luôn false (bỏ « rớt VPN thì ngắt mạng »)
                "ke": 0,
                "bat": True,
            }
            if la_db:
                out["chon"] = luu_cc
        else:
            out = {
                "ok": True,
                "on": False,
                "cc": "",
                "ip": "",
                "loai": "",
                "ms": 0,
                "tu": 0,
                "trang": "tat",
                "loi": "",
                "xoay": "giu",
                "phut": 30,
                "ngat": False,
                "ke": 0,
                "bat": True,
            }
        if nuoc:
            out["nuoc"] = []
            out["tong"] = 0
            out["chon_nhanh"] = []
        return out

    may = rm.get("may") if isinstance(rm.get("may"), dict) else {}
    on = bool(may.get("on"))
    chon = str(may.get("chon") or "").strip().upper()
    out = {
        "ok": True,
        "on": on,
        "cc": str(may.get("cc") or ""),
        "ip": str(may.get("ip") or ""),
        "loai": str(may.get("loai") or ""),
        "ms": int(may.get("ms") or 0),
        "tu": int(may.get("tu") or 0),
        "trang": str(may.get("trang") or ("dang" if on else "tat")),
        "loi": sach_loi(may.get("loi"), "") if may.get("loi") else "",
        "xoay": str(may.get("xoay") or ((luu or {}).get("xoay") if isinstance(luu, dict) else None) or "giu"),
        "phut": int(may.get("phut") or ((luu or {}).get("phut") if isinstance(luu, dict) else None) or 30),
        "ngat": False,                               # 02/01r7 · #181: luôn false
        "ke": int(may.get("ke") or 0),
        "bat": True,
    }
    if chon:                                         # 02/01r7 · #180: chuyển tiếp lựa chọn đặc biệt (XR / XA)
        out["chon"] = chon
    if "mbps" in may and may.get("mbps") is not None:
        out["mbps"] = may.get("mbps")
    if nuoc:
        rn = goi(home, "GET", "/nuoc", timeout=5)
        if rn.get("ok"):
            out["nuoc"] = rn.get("nuoc") if isinstance(rn.get("nuoc"), list) else []
            try:
                out["tong"] = int(rn.get("tong") or 0)
            except (TypeError, ValueError):
                out["tong"] = 0
            out["chon_nhanh"] = [str(x) for x in rn.get("chon")] if isinstance(rn.get("chon"), list) else []
        else:
            out["nuoc"] = []
            out["tong"] = 0
            out["chon_nhanh"] = []
    return out


def mo(home, ten):
    """Báo cbvpn « khách vừa mở máy » (xoay theo phiên). Chạy ngầm, không chờ, không ném lỗi."""
    if not home or not ten:
        return
    try:
        if not os.path.isfile(_conf_path(home)):
            return
    except Exception:
        return

    def _run():
        try:
            goi(home, "POST", "/mo", {"may": str(ten)}, timeout=3)
        except Exception:
            pass

    try:
        threading.Thread(target=_run, daemon=True).start()
    except Exception:
        pass


def bo(home, ten):
    """Tắt VPN của máy trên cbvpn, quên luôn."""
    if not home or not ten:
        return {"ok": True}
    try:
        return goi(home, "POST", "/bo", {"may": str(ten)}, timeout=15)
    except Exception:
        return {"ok": False, "ma": "tat", "loi": _MSG_TAT}


def tat(home):
    """Yêu cầu cbvpn lưu trạng thái rồi thoát."""
    if not home:
        return {"ok": True}
    try:
        return goi(home, "POST", "/tat", {}, timeout=10)
    except Exception:
        return {"ok": False, "ma": "tat", "loi": _MSG_TAT}


def canh(home, can, lan_ip=None):
    """Vòng canh ~60 giây/lần: 02/01r7 · #180 giữ chạy sẵn khi VPN_LUON khác 0 (trừ khi RAM trống < 700 MB và chưa có máy dùng);
    chết / không bật được 3 lần trong 10 phút thì giãn 10 phút mới thử lại."""
    if not WIN:
        return
    if not da_phat_hanh():
        return
    can_that = bool(can)
    if can_that:
        want_run = True
    elif _vpn_luon(home):
        ram_mb = _ram_trong_mb()
        want_run = (ram_mb is None or ram_mb >= _CANH_RAM_MIN_MB)
    else:
        want_run = False

    if want_run:
        hk = os.path.abspath(str(home))
        st = _canh_st.setdefault(hk, {"su_co": [], "gian_den": 0.0})
        now = time.time()
        if now < st["gian_den"]:
            return
        if st["gian_den"] > 0:
            st["gian_den"] = 0.0
        st["su_co"] = [t for t in st["su_co"] if now - t < _CANH_CUA_SO_S]
        tt = goi(home, "GET", "/tt", timeout=3)
        if _can_khoi_dong_lai(tt, lan_ip=lan_ip):
            chet = not bool(isinstance(tt, dict) and tt.get("ok"))
            ok_s, _ = san_sang(home, lan_ip=lan_ip, cho=30)
            if chet or not ok_s:
                now2 = time.time()
                st["su_co"] = [t for t in st["su_co"] if now2 - t < _CANH_CUA_SO_S]
                st["su_co"].append(now2)
                if len(st["su_co"]) >= _CANH_LOI_MAX:
                    st["gian_den"] = now2 + _CANH_CUA_SO_S
    else:
        def _bg():
            try:
                _dam_bao_file(home)
            except Exception:
                pass
        try:
            threading.Thread(target=_bg, daemon=True).start()
        except Exception:
            pass


def ky_vpnds(khoa_chung, t):
    """02/01r7 · #180: ký HMAC-SHA256 cho GET /cpapi/vpnds bằng khoá chung (không gửi khoá ra ngoài)."""
    if not khoa_chung:
        return ""
    try:
        ti = int(str(t).strip())
    except (TypeError, ValueError):
        return ""
    khoa = hashlib.sha256(("cb-vpnds|" + str(khoa_chung)).encode("utf-8")).digest()
    msg = f"vpnds|{ti}".encode("utf-8")
    return hmac.new(khoa, msg, hashlib.sha256).hexdigest()


def kiem_vpnds(khoa_chung, t, k, now=None):
    """02/01r7 · #180: kiểm chữ ký X-Cb-T / X-Cb-K của /cpapi/vpnds (lệch giờ tối đa 300 giây)."""
    if not khoa_chung or t is None or k is None:
        return False
    try:
        ti = int(str(t).strip())
    except (TypeError, ValueError):
        return False
    t_now = time.time() if now is None else float(now)
    if abs(t_now - ti) > _VPNDS_SKEW_S:
        return False
    want = ky_vpnds(khoa_chung, ti)
    if not want:
        return False
    got = str(k).strip().lower()
    return hmac.compare_digest(want, got)


def ban_tu_nodes(rows, minh=""):
    """02/01r7 · #180: đổi danh sách dòng cloud_nodes (cột id) thành địa chỉ gốc máy chủ bạn (bỏ chính mình, chỉ nhận tên có số cuối)."""
    minh_s = str(minh or "").strip().lower()
    minh_m = re.search(r"(\d+)$", minh_s)
    minh_so = minh_m.group(1) if minh_m else ""
    out, seen = [], set()
    for r in (rows or []):
        nid = str(r.get("id") if isinstance(r, dict) else r or "").strip()
        if not nid or nid.lower() == minh_s:
            continue
        m = re.search(r"(\d+)$", nid)
        if not m:
            continue
        so = m.group(1)
        if minh_so and so == minh_so:
            continue
        url = f"https://phone{so}.cloudblue.vn"
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out


def chia_se(home, khoa_chung, cac_ban, minh=""):
    """02/01r7 · #180: hỏi danh sách IP từ 2 máy chủ bạn ngẫu nhiên (lần đầu sau khi bật: 4 máy) rồi gộp vào cbvpn của mình.
    Trả tổng số máy mới gộp được; mọi lỗi nuốt êm, không ghi log khoá."""
    try:
        if not home or not khoa_chung or not cac_ban:
            return 0
        bo_qua = set()
        m_s = str(minh or "").strip().rstrip("/").lower()
        if m_s:
            bo_qua.add(m_s)
            if "://" in m_s:
                nl = urllib.parse.urlparse(m_s).netloc.lower()
                if nl:
                    bo_qua.add(nl)
            else:
                mm = re.search(r"(\d+)$", m_s)
                if mm:
                    so = mm.group(1)
                    bo_qua.add(f"https://phone{so}.cloudblue.vn")
                    bo_qua.add(f"http://phone{so}.cloudblue.vn")
                    bo_qua.add(f"phone{so}.cloudblue.vn")
        peers, seen = [], set()
        for raw_u in cac_ban:
            u = str(raw_u or "").strip().rstrip("/")
            if not u or not (u.startswith("http://") or u.startswith("https://")):
                continue
            ul = u.lower()
            nl = urllib.parse.urlparse(ul).netloc
            if ul in bo_qua or (nl and nl in bo_qua) or ul in seen:
                continue
            seen.add(ul)
            peers.append(u)
        if not peers:
            return 0
        hk = os.path.abspath(str(home))
        so_may = 4 if hk not in _chia_se_lan else 2
        _chia_se_lan.add(hk)
        chon = random.sample(peers, min(so_may, len(peers)))
        tong_them = 0
        for goc in chon:
            try:
                t = int(time.time())
                sig = ky_vpnds(khoa_chung, t)
                if not sig:
                    continue
                req = urllib.request.Request(
                    goc + "/cpapi/vpnds",
                    headers={
                        "X-Cb-T": str(t),
                        "X-Cb-K": sig,
                        "Accept": "application/json",
                        "Accept-Encoding": "gzip",
                        "User-Agent": "BlueRoblox",
                    },
                    method="GET",
                )
                with _OPENER.open(req, timeout=15) as resp:
                    raw = resp.read(_VPNDS_MAX_BYTES + 1)
                    if len(raw) > _VPNDS_MAX_BYTES:
                        continue
                    ce = str(resp.headers.get("Content-Encoding") or "").lower()
                    if "gzip" in ce:
                        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
                            raw = gz.read(_VPNDS_MAX_BYTES + 1)
                        if len(raw) > _VPNDS_MAX_BYTES:
                            continue
                data = json.loads(raw.decode("utf-8", "replace"))
                if not isinstance(data, dict) or data.get("ok") is False or not isinstance(data.get("may"), list):
                    continue
                if not data.get("may"):
                    continue
                rg = goi(home, "POST", "/gop", data, timeout=15)
                if isinstance(rg, dict) and rg.get("ok"):
                    try:
                        tong_them += max(0, int(rg.get("them") or 0))
                    except (TypeError, ValueError):
                        pass
            except Exception:
                pass
        return tong_them
    except Exception:
        return 0


def chia_se_tu_dong(home, khoa_chung, lay_ban, minh="", bat=True, now=None):
    """02/01r7 · #180: lịch chia sẻ ~20 phút (±20 %, lần đầu sau 90 giây), dùng <home>/vpn/chia_se.json để tránh chạy trùng giữa cloudphoned và real_daemon."""
    try:
        if not WIN or not da_phat_hanh() or not bat or not khoa_chung:
            return 0
        t_now = time.time() if now is None else float(now)
        hk = os.path.abspath(str(home))
        t_mo = _chia_se_mo_t.get(hk)
        if t_mo is None:
            _chia_se_mo_t[hk] = t_now
            return 0
        if t_now - t_mo < 90:
            return 0
        vd = _vpn_dir(home)
        os.makedirs(vd, exist_ok=True)
        cs_fp = os.path.join(vd, "chia_se.json")
        lk_fp = os.path.join(vd, "chia_se.lock")
        # Khoá nhẹ O_EXCL (hạn 60 giây) để hai tiến trình không cùng chạy trong 1 giây
        try:
            if os.path.isfile(lk_fp) and (t_now - os.path.getmtime(lk_fp)) > 60:
                try:
                    os.remove(lk_fp)
                except OSError:
                    pass
            fd = os.open(lk_fp, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
        except OSError:
            return 0
        try:
            cs = {}
            try:
                with open(cs_fp, encoding="utf-8") as f:
                    d = json.load(f)
                    if isinstance(d, dict):
                        cs = d
            except Exception:
                cs = {}
            ke = float(cs.get("ke") or 0)
            t_cu = float(cs.get("t") or 0)
            if ke > 0 and t_now < ke and (ke - t_now) <= 3600:
                return 0
            if t_cu > 0 and 0 <= (t_now - t_cu) < 900:
                return 0
            gian = random.uniform(960.0, 1440.0)     # 20 phút ± 20 %
            tmp = cs_fp + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"t": int(t_now), "ke": int(t_now + gian)}, f)
            os.replace(tmp, cs_fp)
        finally:
            try:
                os.remove(lk_fp)
            except OSError:
                pass
        cac_ban = lay_ban() if callable(lay_ban) else lay_ban
        if not cac_ban:
            return 0
        return chia_se(home, khoa_chung, cac_ban, minh)
    except Exception:
        return 0
