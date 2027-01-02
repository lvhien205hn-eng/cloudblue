# -*- coding: utf-8 -*-
# cb-gen: 2027010205
# windows/cbvpnctl.py — 02/01r5 · #173: điều khiển cbvpn.exe (Thay đổi IP máy) cho điện thoại đám mây & máy thật.
# Chỉ dùng thư viện chuẩn Python 3.8+. Cài cạnh phonectl.py ở thư mục HOME của máy chủ.

import hashlib
import json
import os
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

VPN_CTL = "02/01r5"
VPN_VER = "02.01a"
CBVPN_FILE = ("cbvpn.exe", "4b8a867a416b18bb6143389cd745e5e83d61aa90ef8fa3fa386fb241c2f9a704")  # (tên file, SHA-256 hex) — rỗng = chưa phát hành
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
}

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
    tn = ten_nuoc(cc) if cc else ""
    if mac_dinh is None:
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
    """Tên nước tiếng Việt cho ~60 nước hay gặp; không biết thì trả chính mã nước."""
    s = str(cc or "").strip().upper()
    if not s:
        return ""
    return _TEN_NUOC.get(s, s)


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
        "nghi_phut": 30,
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
            out = {
                "ok": True,
                "on": True,
                "cc": str(luu.get("cc") or ""),
                "ip": "",
                "loai": "",
                "ms": 0,
                "tu": 0,
                "trang": "noi",
                "loi": "",
                "xoay": str(luu.get("xoay") or "giu"),
                "phut": int(luu.get("phut") or 30),
                "ngat": bool(luu.get("ngat")),
                "ke": 0,
                "bat": True,
            }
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
        return out

    may = rm.get("may") if isinstance(rm.get("may"), dict) else {}
    on = bool(may.get("on"))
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
        "ngat": bool(may.get("ngat") if "ngat" in may else ((luu or {}).get("ngat") if isinstance(luu, dict) else False)),
        "ke": int(may.get("ke") or 0),
        "bat": True,
    }
    if "mbps" in may and may.get("mbps") is not None:
        out["mbps"] = may.get("mbps")
    if nuoc:
        rn = goi(home, "GET", "/nuoc", timeout=5)
        out["nuoc"] = rn.get("nuoc") if (rn.get("ok") and isinstance(rn.get("nuoc"), list)) else []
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
    """Vòng canh ~60 giây/lần: can=True mà chết/khác bản/thiếu lan_ip → bật lại; can=False → chỉ tải sẵn file ngầm."""
    if not WIN:
        return
    if not da_phat_hanh():
        return
    if can:
        tt = goi(home, "GET", "/tt", timeout=3)
        if _can_khoi_dong_lai(tt, lan_ip=lan_ip):
            san_sang(home, lan_ip=lan_ip, cho=30)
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
