# -*- coding: utf-8 -*-
# cb-gen: 2027010205
# windows/cbvpnctl.py — 02/01r5 · #173: điều khiển cbvpn.exe (Thay đổi IP máy) cho điện thoại đám mây & máy thật.
# Chỉ dùng thư viện chuẩn Python 3.8+. Cài cạnh phonectl.py ở thư mục HOME của máy chủ.

import hashlib
import json
import os
import secrets
import string
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

VPN_CTL = "02/01r5"
VPN_VER = "02.01a"
CBVPN_FILE = ("cbvpn.exe", "")
CBTOR_FILE = ("cbtor.zip", "")
CONG_SOCKS = 12099
CONG_API = 12098

_REPO_API_DEF = "https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents"
_REPO_RAW_DEF = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main"
_LOCK_STALE_S = 180          # khoá tải cũ quá 3 phút thì bỏ qua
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

_MSG_CHUA_CO = "Máy chủ chưa có công cụ đổi IP — báo admin cập nhật."
_MSG_TAT = "Công cụ đổi IP đang khởi động lại, thử lại sau vài giây."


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


def _fmd5(fp):
    try:
        h = hashlib.md5()
        with open(fp, "rb") as f:
            while True:
                b = f.read(65536)
                if not b:
                    break
                h.update(b)
        return h.hexdigest()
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
    """Tạo hoặc cập nhật <home>/vpn/conf.json (giữ nguyên khoá 40 ký tự đã tạo)."""
    vd = _vpn_dir(home)
    os.makedirs(vd, exist_ok=True)
    cur = _read_conf(home)
    khoa = str(cur.get("khoa") or "")
    if len(khoa) < 24:
        khoa = "".join(secrets.choice(_ALNUM) for _ in range(40))
    socks = []
    for s in (cur.get("socks") or []):
        if isinstance(s, str) and s not in socks:
            socks.append(s)
    local_s = f"127.0.0.1:{CONG_SOCKS}"
    if local_s not in socks:
        socks.insert(0, local_s)
    if lan_ip:
        lan_s = f"{str(lan_ip).strip()}:{CONG_SOCKS}"
        if lan_s not in socks:
            socks.append(lan_s)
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


def _giai_nen_an_toan(zip_path, dest_dir):
    """Giải nén zip vào dest_dir, từ chối mọi đường dẫn thoát ra ngoài (zip-slip)."""
    os.makedirs(dest_dir, exist_ok=True)
    base = os.path.realpath(dest_dir)
    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        for info in infos:
            nm = info.filename
            if not nm:
                continue
            norm = nm.replace("\\", "/")
            if norm.startswith("/") or (len(norm) >= 2 and norm[1] == ":"):
                raise ValueError(f"Đường dẫn zip không hợp lệ: {nm}")
            parts = [p for p in norm.split("/") if p]
            if any(p == ".." for p in parts):
                raise ValueError(f"Đường dẫn zip thoát thư mục: {nm}")
            target = os.path.realpath(os.path.join(base, *parts)) if parts else base
            if target != base and not target.startswith(base + os.sep):
                raise ValueError(f"Đường dẫn zip thoát thư mục: {nm}")
        for info in infos:
            nm = info.filename
            if not nm:
                continue
            norm = nm.replace("\\", "/")
            parts = [p for p in norm.split("/") if p]
            if not parts:
                continue
            target = os.path.join(base, *parts)
            if nm.endswith("/") or info.is_dir():
                os.makedirs(target, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with zf.open(info, "r") as src, open(target + ".tmp", "wb") as dst:
                    while True:
                        buf = src.read(65536)
                        if not buf:
                            break
                        dst.write(buf)
                os.replace(target + ".tmp", target)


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


def _tai_file(home, fn, want_md5):
    """Tải 1 file từ GitHub (API raw rồi raw.githubusercontent), kiểm md5 ghim, ghi .tmp rồi đổi tên."""
    vd = _vpn_dir(home)
    os.makedirs(vd, exist_ok=True)
    fp = os.path.join(vd, fn)
    if want_md5 and _fmd5(fp) == want_md5:
        return fp
    if not want_md5:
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
            if hashlib.md5(data).hexdigest() == want_md5:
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
    """Bảo đảm có đủ cbvpn.exe + tor/ đúng md5. Trả (ok, câu báo)."""
    fn_vpn, md5_vpn = CBVPN_FILE
    fn_tor, md5_tor = CBTOR_FILE
    if not md5_vpn or not md5_tor:
        return False, _MSG_CHUA_CO
    vd = _vpn_dir(home)
    os.makedirs(vd, exist_ok=True)
    vpn_fp = os.path.join(vd, fn_vpn)
    tor_fp = os.path.join(vd, fn_tor)
    tor_mark = os.path.join(vd, "tor", ".cbtor.md5")
    tor_exe = os.path.join(vd, "tor", "tor.exe")

    need_vpn = _fmd5(vpn_fp) != md5_vpn
    need_tor_zip = _fmd5(tor_fp) != md5_tor
    need_tor_ext = need_tor_zip or (not os.path.isfile(tor_exe))
    if not need_tor_ext:
        try:
            if open(tor_mark, encoding="utf-8").read().strip() != md5_tor:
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
            if not _tai_file(home, fn_vpn, md5_vpn):
                return False, "Chưa tải được công cụ đổi IP, thử lại sau vài phút."
        if need_tor_zip:
            if not _tai_file(home, fn_tor, md5_tor):
                return False, "Chưa tải được gói Tor cho công cụ đổi IP, thử lại sau vài phút."
        if need_tor_ext:
            # Kiểm xem trong zip có sẵn thư mục đầu "tor/" không để giải nén đúng vị trí <home>/vpn/tor/tor.exe
            with zipfile.ZipFile(tor_fp, "r") as zf:
                names = [n.replace("\\", "/") for n in zf.namelist()]
            dest = vd if any(n.startswith("tor/") for n in names) else os.path.join(vd, "tor")
            _giai_nen_an_toan(tor_fp, dest)
            os.makedirs(os.path.join(vd, "tor"), exist_ok=True)
            with open(tor_mark, "w", encoding="utf-8") as f:
                f.write(md5_tor)
        return True, ""
    except Exception as e:
        return False, f"Lỗi chuẩn bị công cụ đổi IP: {e}"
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
        return {"ok": False, "ma": "loi", "loi": f"Lỗi API đổi IP (HTTP {e.code})."}
    except Exception:
        return {"ok": False, "ma": "tat", "loi": _MSG_TAT}


def _bat_tien_trinh(home):
    """Bật cbvpn.exe tách hẳn khỏi tiến trình Python."""
    vd = _vpn_dir(home)
    exe = os.path.join(vd, CBVPN_FILE[0])
    cf = _conf_path(home)
    cmd = [exe, "chay", "-c", cf]
    base_fl = 0x00000008 | 0x00000200 | 0x08000000  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
    breakaway = 0x01000000                           # CREATE_BREAKAWAY_FROM_JOB
    last_err = None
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
        except OSError as e:
            last_err = e
    return False, f"Không bật được công cụ đổi IP: {last_err}"


def san_sang(home, lan_ip=None, cho=60):
    """Bảo đảm có file đúng md5 + cbvpn.exe đúng bản đang chạy và trả lời API."""
    if os.name != "nt":
        return False, "Công cụ đổi IP chỉ hỗ trợ máy chủ Windows."
    fn_vpn, md5_vpn = CBVPN_FILE
    fn_tor, md5_tor = CBTOR_FILE
    if not md5_vpn or not md5_tor:
        return False, _MSG_CHUA_CO

    # Kiểm tiến trình đang chạy trước
    tt = goi(home, "GET", "/tt", timeout=3)
    if tt.get("ok"):
        cur_ver = str(tt.get("ver") or "")
        if cur_ver == VPN_VER:
            # Nếu cần nghe thêm lan_ip mà conf chưa có thì vẫn giữ bản đang chạy (lần tới khởi động sẽ có)
            _ensure_conf(home, lan_ip=lan_ip)
            return True, ""
        # Bản khác → yêu cầu tắt, chờ tối đa 8 giây rồi thay file + bật bản mới
        goi(home, "POST", "/tat", {}, timeout=5)
        t_stop = time.time()
        while time.time() - t_stop < 8.0:
            time.sleep(0.4)
            r = goi(home, "GET", "/tt", timeout=1.5)
            if not r.get("ok"):
                break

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
        "loi": str(may.get("loi") or ""),
        "xoay": str(may.get("xoay") or ((luu or {}).get("xoay") if isinstance(luu, dict) else None) or "giu"),
        "phut": int(may.get("phut") or ((luu or {}).get("phut") if isinstance(luu, dict) else None) or 30),
        "ngat": bool(may.get("ngat") if "ngat" in may else ((luu or {}).get("ngat") if isinstance(luu, dict) else False)),
        "ke": int(may.get("ke") or 0),
        "bat": True,
    }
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
    """Vòng canh ~60 giây/lần: can=True mà chết/khác bản → bật lại; can=False → chỉ tải sẵn file ngầm."""
    if os.name != "nt":
        return
    fn_vpn, md5_vpn = CBVPN_FILE
    fn_tor, md5_tor = CBTOR_FILE
    if not md5_vpn or not md5_tor:
        return
    if can:
        tt = goi(home, "GET", "/tt", timeout=3)
        if not tt.get("ok") or str(tt.get("ver") or "") != VPN_VER:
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
