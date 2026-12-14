# -*- coding: utf-8 -*-
# =====================================================================================================
#  CloudBlue PC — app máy tính cho KHÁCH: đăng nhập, xem danh sách máy, điều khiển máy mượt (giải mã phần cứng/CPU)
#
#  Chạy thử:   python bluepc.py                 (cần: pip install av pygame-ce numpy)
#  Đóng gói:   build.bat  → dist\CloudBluePC\CloudBluePC.exe (+ CloudBluePC.zip để đưa lên web)
#  Mở thẳng 1 máy:  CloudBluePC.exe blueroblox://phone/<mã máy>   (web có nút "Mở bằng app máy tính")
#
#  Mỗi cửa sổ máy là 1 tiến trình riêng (mở nhiều máy cùng lúc không giật nhau).
#  Không chứa khoá bí mật nào: chỉ khoá công khai Supabase (giống web/app Android) + phiên đăng nhập của chính khách.
# =====================================================================================================
import collections, datetime, hashlib, json, math, os, queue, re, secrets, subprocess, sys, threading, time, traceback, urllib.error, urllib.parse, urllib.request, webbrowser

APP_VER = "1.0.0"                                 # GitHub Actions ghi số bản thật (1.<số lần build>) trước khi đóng gói
SB = "https://nprftgodswlpzomcttal.supabase.co"
KEY = "sb_publishable_qfNcnOMv70nq5LIlYXDJzg_UtdWHVze"          # khoá CÔNG KHAI (giống web + app Android)
WEB = "https://cloudblue.vn"                    # web chính; Supabase settings.data.web ghi đè được (đổi tên miền không cần cập nhật app)
PHONE_API = "https://phone.cloudblue.vn"        # chỉ dùng khi máy chủ chưa báo đường cpapi (stream.api)
FROZEN = getattr(sys, "frozen", False)
HERE = os.path.dirname(os.path.abspath(sys.executable if FROZEN else __file__))
sys.path.insert(0, HERE)
DATA = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "BlueRobloxPC")
os.makedirs(DATA, exist_ok=True)
SESS, LOCKF, LOGF, PREFS = (os.path.join(DATA, x) for x in ("session.json", "session.lock", "log.txt", "settings.json"))
UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def app_code():
    """Số bản đang chạy (1.57 → 57) để so với download/pc.json trên web; bản chạy thử từ mã nguồn = 0."""
    m = re.match(r"^1\.(\d+)$", APP_VER)
    return int(m.group(1)) if m else 0


def log(*a):
    try:
        with open(LOGF, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a) + "\n")
        if os.path.getsize(LOGF) > 2_000_000: os.replace(LOGF, LOGF + ".old")
    except Exception: pass


def prefs(upd=None):
    try:
        with open(PREFS, encoding="utf-8") as f: p = json.load(f)
    except Exception: p = {}
    if upd:
        p.update(upd)
        tmp = f"{PREFS}.{os.getpid()}.tmp"           # ghi file tạm rồi thay 1 lần: cửa sổ khác đang đọc không bao giờ thấy file dở (mất cài đặt)
        try:
            with open(tmp, "w", encoding="utf-8") as f: json.dump(p, f)
            os.replace(tmp, PREFS)
        except Exception:
            try:
                with open(PREFS, "w", encoding="utf-8") as f: json.dump(p, f)
            except Exception: pass
            try: os.remove(tmp)
            except Exception: pass
    return p


# 16/11 · CỠ CHỮ do khách tự chỉnh (🎨 Giao diện): 80–130%, nhớ theo máy. 100% = y như cũ.
UI_MIN, UI_MAX, UI_STEP = 80, 130, 5
UI_ZOOM = 1.12        # 17/11c: cỡ chữ GỐC to hơn 12% (bằng cỡ chữ app điện thoại, đỡ mỏi mắt) — "100%" trong 🎨 Giao diện chính là cỡ mới này
def ui_scale():
    try: v = int(float(prefs().get("ui_scale") or 100))
    except (TypeError, ValueError): v = 100
    return max(UI_MIN, min(UI_MAX, v))


# 03/12 · MÀU GIAO DIỆN (🎨 Giao diện): "dark" = Thuỷ đêm (như trước) · "light" = Trời xanh (nền trời sáng, đồng bộ web 3.27). Nhớ theo máy, đổi xong app mở lại.
#   Chưa chọn → Tối (bản Sáng mới ra, chủ shop xem duyệt rồi mới đặt làm mặc định). LIGHT đọc 1 lần lúc mở app — mọi hằng màu bên dưới theo nó.
def ui_theme():
    v = str(prefs().get("theme") or "")
    return v if v in ("light", "dark") else "dark"


LIGHT = ui_theme() == "light"


# 12/12a (#107) · FONT CHUẨN Be Vietnam Pro (SIL OFL 1.1 — pc-client/fonts/OFL.txt) cho MỌI chữ của app: đủ 5 nét 400 / 500 / 600 / 700 / 800 đi kèm app
#   (chạy mã nguồn: pc-client/fonts · bản đóng gói PyInstaller: _internal/fonts = sys._MEIPASS/fonts). Nạp RIÊNG cho tiến trình (FR_PRIVATE — không cài vào Windows)
#   TRƯỚC khi tạo cửa sổ Tk / chữ pygame. GDI tách các nét ngoài Thường / Đậm thành họ riêng → 4 hằng FONT · FONT_MED · FONT_SEMI · FONT_XB;
#   họ nào không nạp được hoặc Tk không thấy (tkinter.font.families()) thì lùi về "Segoe UI" như trước. Họ riêng (Medium / SemiBold / ExtraBold) KHÔNG kèm "bold".
FONT_FILES = ("BeVietnamPro-Regular.ttf", "BeVietnamPro-Medium.ttf", "BeVietnamPro-SemiBold.ttf", "BeVietnamPro-Bold.ttf", "BeVietnamPro-ExtraBold.ttf")
FONT_FAM = (("Be Vietnam Pro", ("BeVietnamPro-Regular.ttf", "BeVietnamPro-Bold.ttf")), ("Be Vietnam Pro Medium", ("BeVietnamPro-Medium.ttf",)),
            ("Be Vietnam Pro SemiBold", ("BeVietnamPro-SemiBold.ttf",)), ("Be Vietnam Pro ExtraBold", ("BeVietnamPro-ExtraBold.ttf",)))
FONT_REG = {"done": False, "dir": None, "ok": set()}


def font_dir():
    """Thư mục chứa 5 file font: _internal/fonts (bản đóng gói) · pc-client/fonts (mã nguồn). Không có → None."""
    for d in (getattr(sys, "_MEIPASS", None), HERE, os.path.join(HERE, "_internal"), os.path.dirname(os.path.abspath(__file__))):
        if d and os.path.isfile(os.path.join(d, "fonts", FONT_FILES[0])): return os.path.join(d, "fonts")
    return None


def fonts_register():
    """Nạp 5 file font cho RIÊNG tiến trình này (AddFontResourceExW · FR_PRIVATE = 0x10) — gọi nhiều lần không sao. Trả tập file đã nạp được."""
    if FONT_REG["done"]: return FONT_REG["ok"]
    FONT_REG["done"] = True; d = font_dir(); FONT_REG["dir"] = d
    if not d or os.name != "nt": return FONT_REG["ok"]
    try:
        import ctypes
        add = ctypes.windll.gdi32.AddFontResourceExW
        add.argtypes = (ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p); add.restype = ctypes.c_int
        for f in FONT_FILES:
            p = os.path.join(d, f)
            if os.path.isfile(p) and add(p, 0x10, None) > 0: FONT_REG["ok"].add(f)
    except Exception as e: log("font:", e)
    return FONT_REG["ok"]


def font_names(fams=None):
    """(FONT, FONT_MED, FONT_SEMI, FONT_XB): họ chưa nạp được file — hoặc có danh sách họ của Tk (fams) mà không thấy — → "Segoe UI"."""
    ok = FONT_REG["ok"]; low = {str(x).lower() for x in fams} if fams is not None else None
    return tuple(n if all(f in ok for f in fs) and (low is None or n.lower() in low) else "Segoe UI" for n, fs in FONT_FAM)


fonts_register()
FONT, FONT_MED, FONT_SEMI, FONT_XB = font_names()


def fonts_pick(root):
    """Sau khi có cửa sổ Tk: kiểm lại bằng tkinter.font.families() (họ nào Tk không thấy → Segoe UI) · chữ mặc định của Tk (menu, ô nhập, hộp hỏi…) = FONT."""
    global FONT, FONT_MED, FONT_SEMI, FONT_XB
    try:
        import tkinter.font as tkf
        FONT, FONT_MED, FONT_SEMI, FONT_XB = font_names(tkf.families(root))
        if FONT != "Segoe UI":
            for n in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont", "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont"):
                try: tkf.nametofont(n, root).configure(family=FONT)
                except Exception: pass
    except Exception as e: log("font pick:", e)
    return FONT


def pg_font(pygame, size, bold=False):
    """12/12a (#107): chữ trong cửa sổ máy (pygame) = file Be Vietnam Pro đi kèm app; thiếu file → Segoe UI / Arial của Windows như trước."""
    d = FONT_REG.get("dir") or font_dir()
    p = os.path.join(d, FONT_FILES[3] if bold else FONT_FILES[0]) if d else ""
    if p and os.path.isfile(p):
        try: return pygame.font.Font(p, size)
        except Exception as e: log("pg font:", e)
    return pygame.font.SysFont("segoeui,arial", size, bold=bold)


# 16/11c · TIẾNG VIỆT / ENGLISH: khách chọn ở 🌐 (màn đăng nhập · dưới "Máy của tôi" · 🎨 Giao diện) → nhớ trong settings.json.
#   Chưa chọn → theo Windows: ngôn ngữ hiển thị / định dạng / vùng là Việt Nam → tiếng Việt, còn lại → English.
#   English: bluepc_en.py dịch mọi chữ Tk (nhãn, nút, menu, hộp thoại, tiêu đề) + chữ cửa sổ máy (T()). Thiếu file → tiếng Việt như cũ.
def _sys_vi():
    if os.name != "nt": return True
    try:
        import ctypes; k = ctypes.windll.kernel32
        if (k.GetUserDefaultUILanguage() & 0x3FF) == 0x2A or (k.GetUserDefaultLCID() & 0x3FF) == 0x2A: return True
        return k.GetUserGeoID(16) == 251                          # GEOCLASS_NATION · 251 = Việt Nam
    except Exception: return True


def ui_lang():
    v = str(prefs().get("lang") or "")
    return v if v in ("vi", "en") else ("vi" if _sys_vi() else "en")


LANG, EN_UI = ui_lang(), None
if LANG == "en":
    try:
        import bluepc_en; bluepc_en.install(); EN_UI = bluepc_en
    except Exception as _e:
        LANG = "vi"; log("lang en:", repr(_e))


def T(s): return EN_UI.tr(s) if EN_UI else s
def L(vi, en): return en if EN_UI else vi


# ================================================================ HTTP + Supabase
OUTDATED = {"v": False, "min": ""}               # máy chủ báo app đã cũ (APP_OUTDATED) / admin đặt bản tối thiểu (settings.min_app_pc)


def ver_lt(a, b):
    """'1.13' < '1.14' (so từng số, thiếu số = 0: '1.14' = '1.14.0' — giống máy chủ). Chuỗi lạ → False (không chặn nhầm)."""
    pa, pb = [int(x) for x in re.findall(r"\d+", str(a or ""))], [int(x) for x in re.findall(r"\d+", str(b or ""))]
    if not pa or not pb:
        return False
    n = max(len(pa), len(pb))
    return pa + [0] * (n - len(pa)) < pb + [0] * (n - len(pb))


def must_update():
    """App ĐÓNG GÓI bản thấp hơn mức admin đặt (hoặc máy chủ đã báo APP_OUTDATED) → bắt buộc cập nhật mới dùng tiếp."""
    return FROZEN and (OUTDATED["v"] or (bool(OUTDATED["min"]) and ver_lt(APP_VER, OUTDATED["min"])))


ERRORS = {
    "APP_OUTDATED": "Bản app này đã cũ — phải cập nhật mới dùng tiếp được.",
    "Invalid login credentials": "Sai email hoặc mật khẩu.", "Email not confirmed": "Email chưa xác nhận — mở hộp thư để xác nhận.",
    "SESSION_EXPIRED": "Phiên đăng nhập hết hạn, hãy đăng nhập lại.", "NOT_LOGGED_IN": "Hãy đăng nhập.",
    "NOT_ALLOWED": "Bạn không có quyền mở máy này.", "NOT_FOUND": "Không tìm thấy máy.", "MAINTENANCE": "Hệ thống đang bảo trì.",
    "SWITCH_EXPIRING": "Máy còn dưới 30 phút — gia hạn trước rồi hãy đổi Android.", "SWITCH_BUSY": "Máy đang nâng cấp / gia hạn — chờ 1–2 phút rồi đổi Android.",
    "SWITCHING": "Máy đang đổi Android — chờ máy mới tạo xong (2–5 phút).", "SWITCH_SAME": "Máy đang chạy bản Android này rồi.",
    "SWITCH_LIMIT": "Tài khoản đã dùng hết lượt đổi Android / máy chủ trong 24 giờ — thử lại sau.",
    "NO_OTHER_SERVER": "Hiện chưa có máy chủ khác còn chỗ cho bản Android này — máy của bạn vẫn giữ nguyên, thử lại sau ít phút.", "NO_PHONE": "Không tìm thấy máy (hoặc máy không phải của bạn).",
    "PHONE_NOT_ACTIVE": "Máy phải đang chạy mới làm được việc này.", "PHONE_LOCKED": "Máy đang bị khoá.", "BAD_ANDROID": "Bản Android này chưa bán.",
    "Service for this project is restricted": "⚠️ Hệ thống đang bảo trì nên tạm thời chưa đăng nhập / tải dữ liệu được. Vui lòng thử lại sau ít phút.",
    "SERVER_OFFLINE": "Máy chủ bản Android này đang bảo trì — thử lại sau.", "OUT_OF_CAPACITY": "Máy chủ bản Android này đang hết chỗ — chọn bản khác hoặc thử lại sau.",
    # 11/12d · 🧪 gói test Cloud Phone (SQL v94)
    "TEST_OFF": "Gói test đã tắt.", "TEST_USED": "Bạn đã dùng hết lượt mua gói test.",
    "TEST_BAD": "Gói test chưa cài đặt đúng — vui lòng báo admin.",
    "cloudphone_order_test": "Gói test chưa sẵn sàng — vui lòng thử lại sau.",
    # 13/12a · #131: bảo mật tài khoản
    "ADMIN_PROTECTED": "Tài khoản quản trị được bảo vệ — không đổi / đăng xuất từ đây.",
    "THIS_DEVICE": "Đây là thiết bị bạn đang dùng — bấm Đăng xuất ở menu.",
}


class ApiError(Exception):
    def __init__(self, code, msg, data=None): super().__init__(msg); self.code = code; self.data = data


def _dev_id():
    """Mã thiết bị (bản BĂM, không gửi mã gốc) gửi kèm yêu cầu lên Supabase (header x-cb-dev, SQL v29): nhiều tài khoản trên CÙNG 1 máy
       là bot gác nhận ra (chống cày Blue bằng clone). Ghép mã cài Windows + card mạng → máy quán net dùng chung ảnh Windows vẫn khác nhau."""
    parts = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0, winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)) as k:
            parts.append(str(winreg.QueryValueEx(k, "MachineGuid")[0]))
    except Exception: pass
    try:
        import uuid
        n = uuid.getnode()
        if not (n >> 40) & 1: parts.append("%012x" % n)          # bỏ MAC ngẫu nhiên (bit multicast) — Python tự bịa khi không đọc được
    except Exception: pass
    if not parts:
        try:
            f = os.path.join(DATA, "dev.id")
            if not os.path.exists(f):
                os.makedirs(DATA, exist_ok=True); open(f, "w").write(secrets.token_hex(16))
            parts.append(open(f).read().strip())
        except Exception: return ""
    return "p-" + hashlib.sha256(("cloudblue-dev:" + "|".join(parts)).encode()).hexdigest()[:32]


DEV_ID = _dev_id()


def http(method, url, body=None, headers=None, timeout=25):
    data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
    h = {"Accept": "application/json", "User-Agent": f"BlueRobloxPC/{APP_VER}"}
    if DEV_ID and url.startswith(SB): h["x-cb-dev"] = DEV_ID                   # chỉ gửi cho Supabase
    if isinstance(body, (dict, list)): h["Content-Type"] = "application/json"
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (urllib.error.URLError, OSError) as e:
        raise ApiError(0, "Không có kết nối mạng.") from e


SAID = {}                                              # câu máy chủ vừa trả → mã lỗi của câu đó (để biết lỗi thuộc ô mã giảm giá)
def err_text(code, raw):
    try:
        j = json.loads(raw.decode("utf-8") or "{}")
        m = next((j.get(k) for k in ("error_description", "msg", "message", "error") if j.get(k)), "") if isinstance(j, dict) else ""
    except Exception:
        m = ""
    if "APP_OUTDATED" in (m or ""): OUTDATED["v"] = True
    sm = re.match(r"^(.{12,}?)\s*\(([A-Z][A-Z0-9]*_[A-Z0-9_]+)\)\s*$", (m or "").strip(), re.S)
    if sm:                                             # v35: máy chủ viết sẵn câu dễ hiểu + (MÃ_LỖI) → hiện đúng câu đó (số tiền / số lần khớp cài đặt admin)
        if len(SAID) > 200: SAID.clear()
        SAID[sm.group(1).strip()] = sm.group(2); return sm.group(1).strip()
    best = max((k for k in ERRORS if k in (m or "")), key=len, default=None)       # mã DÀI NHẤT khớp (PROMO_TOO_MANY thắng TOO_MANY)
    return ERRORS[best] if best else (m or f"Lỗi {code}")


def code_text(c):
    """Mã lỗi trong kết quả JSON (VD {"ok": false, "err": "PROMO_EXPIRED"}) → câu dễ hiểu."""
    return err_text(0, json.dumps({"message": str(c or "")}).encode())


class FileLock:
    def __init__(self, path): self.path = path; self.f = None
    def __enter__(self):
        self.f = open(self.path, "a+")
        for _ in range(200):
            try:
                if os.name == "nt":
                    import msvcrt; self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl; fcntl.flock(self.f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except OSError:
                time.sleep(0.05)
        return self
    def __exit__(self, *a):
        try:
            if os.name == "nt":
                import msvcrt; self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl; fcntl.flock(self.f.fileno(), fcntl.LOCK_UN)
        except OSError: pass
        self.f.close()


class Auth:
    """Phiên đăng nhập dùng chung giữa cửa sổ danh sách và các cửa sổ máy (khoá file khi làm mới mã)."""
    def __init__(self): self.s = self._load(); self._sec_off = 0.0

    def _load(self):
        try: return json.load(open(SESS, encoding="utf-8"))
        except Exception: return {}

    def _save(self, j):
        self.s = {"access": j.get("access_token", ""), "refresh": j.get("refresh_token") or self.s.get("refresh", ""),
                  "exp": time.time() + float(j.get("expires_in") or 3600) - 90,
                  "uid": (j.get("user") or {}).get("id") or self.s.get("uid", ""), "email": (j.get("user") or {}).get("email") or self.s.get("email", "")}
        tmp = SESS + ".tmp"; json.dump(self.s, open(tmp, "w", encoding="utf-8")); os.replace(tmp, SESS)

    @property
    def logged_in(self): return bool(self._load().get("refresh"))

    @property
    def email(self): return self.s.get("email", "")

    @property
    def uid(self): return self.s.get("uid", "")

    def login(self, email, pw):
        code, raw = http("POST", SB + "/auth/v1/token?grant_type=password", {"email": email.strip(), "password": pw}, {"apikey": KEY})
        if code != 200: raise ApiError(code, err_text(code, raw))
        with FileLock(LOCKF): self._save(json.loads(raw))

    def logout(self):
        self.s = {}
        try: os.remove(SESS)
        except OSError: pass

    def token(self, force=False):
        with FileLock(LOCKF):
            self.s = self._load()                     # cửa sổ khác có thể vừa làm mới
            if not force and self.s.get("access") and self.s.get("exp", 0) > time.time(): return self.s["access"]
            if not self.s.get("refresh"): raise ApiError(401, "Hãy đăng nhập.")
            code, raw = http("POST", SB + "/auth/v1/token?grant_type=refresh_token", {"refresh_token": self.s["refresh"]}, {"apikey": KEY})
            if code != 200:
                if code in (400, 401): self.logout(); raise ApiError(401, "Phiên đăng nhập hết hạn, hãy đăng nhập lại.")
                raise ApiError(code, err_text(code, raw))
            self._save(json.loads(raw))
            return self.s["access"]

    def rest(self, path):
        code, raw = http("GET", SB + "/rest/v1/" + path, headers={"apikey": KEY, "Authorization": "Bearer " + self.token()})
        if code == 401:
            code, raw = http("GET", SB + "/rest/v1/" + path, headers={"apikey": KEY, "Authorization": "Bearer " + self.token(True)})
        if code >= 300: raise ApiError(code, err_text(code, raw))
        return json.loads(raw.decode("utf-8") or "null")

    def rpc(self, fn, args=None):
        code, raw = http("POST", SB + "/rest/v1/rpc/" + fn, args or {}, {"apikey": KEY, "Authorization": "Bearer " + self.token()})
        if code >= 300: raise ApiError(code, err_text(code, raw))
        t = raw.decode("utf-8").strip()
        return json.loads(t) if t else None

    def phones(self):
        own = self.rest(f"cloud_phones?user_id=eq.{self.uid}&status=in.(active,pending,expired,error)&order=created_at.asc&select=*") or []
        try:
            for p in self.rpc("cp_shared_with_me") or []: p["shared"] = True; own.append(p)
        except Exception: pass
        return own

    def cp(self, method, base, path, body=None):
        code, raw = http(method, f"{base}/cpapi/{path}", body if body is not None else ({} if method == "POST" else None),
                         {"Authorization": "Bearer " + self.token()}, timeout=60)
        if code >= 300: raise ApiError(code, err_text(code, raw))
        try: return json.loads(raw.decode("utf-8") or "{}")
        except Exception: return {}

    # ---------------- 13/12a · #131: Bảo mật tài khoản (đổi mật khẩu · thiết bị · tự văng · MFA admin) ----------------
    def session_ok(self):
        """1 còn / 0 đã bị đăng xuất / -1 chưa biết (không văng oan)."""
        if not self.logged_in or time.time() < getattr(self, "_sec_off", 0.0): return -1
        try:
            v = self.rpc("my_session_ok", {})
            if v is False: return 0
            if v is True: return 1
            return -1
        except ApiError as e:
            m = str(e)
            if e.code == 401 and ("SESSION_EXPIRED" in m or "hết hạn" in m or "expired" in m.lower()): return 0
            if e.code == 404 or any(x in m for x in ("my_session_ok", "Could not find the function", "PGRST202")):
                self._sec_off = time.time() + 1800
            return -1
        except Exception:
            return -1

    def change_password(self, cur, new):
        em = (self.email or self._load().get("email") or "").strip()
        if not em:
            raise ApiError(400, L("Không đọc được email tài khoản — đăng xuất rồi đăng nhập lại.", "Couldn't read the account email — log out and back in."))
        code, raw = http("POST", SB + "/auth/v1/token?grant_type=password", {"email": em, "password": cur}, {"apikey": KEY})
        if code in (400, 401): raise ApiError(400, L("Mật khẩu hiện tại không đúng.", "The current password is incorrect."))
        if code == 429: raise ApiError(429, L("Thử quá nhiều lần — đợi vài phút rồi thử lại.", "Too many attempts — wait a few minutes and try again."))
        if code >= 300: raise ApiError(code, err_text(code, raw))
        try:
            tmp = (json.loads(raw.decode("utf-8") or "{}") or {}).get("access_token") or ""
            if tmp: http("POST", SB + "/auth/v1/logout?scope=local", b"", {"apikey": KEY, "Authorization": "Bearer " + tmp}, timeout=6)
        except Exception: pass
        tok = self.token()
        code, raw = http("PUT", SB + "/auth/v1/user", {"password": new}, {"apikey": KEY, "Authorization": "Bearer " + tok})
        if code >= 300:
            try: ec = (json.loads(raw.decode("utf-8") or "{}") or {}).get("error_code") or ""
            except Exception: ec = ""
            if ec == "same_password": raise ApiError(code, L("Mật khẩu mới phải khác mật khẩu hiện tại.", "The new password must be different from the current one."))
            if ec == "weak_password": raise ApiError(code, L("Mật khẩu mới quá yếu — dùng ít nhất 8 ký tự, có cả chữ và số.", "The new password is too weak — use at least 8 characters with letters and numbers."))
            if ec == "reauthentication_needed": raise ApiError(code, L("Vì an toàn, hãy đăng xuất rồi đăng nhập lại, sau đó đổi mật khẩu.", "For your safety, log out and back in, then change your password."))
            raise ApiError(code, err_text(code, raw))
        try: http("POST", SB + "/auth/v1/logout?scope=others", b"", {"apikey": KEY, "Authorization": "Bearer " + self.token()}, timeout=10)
        except Exception: pass
        try: self.rpc("pw_changed", {})
        except Exception: pass

    def logout_others(self):
        code, raw = http("POST", SB + "/auth/v1/logout?scope=others", b"", {"apikey": KEY, "Authorization": "Bearer " + self.token()})
        if code >= 300 and code != 204: raise ApiError(code, err_text(code, raw))

    def logout_server(self, tok):
        if not tok: return
        try: http("POST", SB + "/auth/v1/logout?scope=local", b"", {"apikey": KEY, "Authorization": "Bearer " + tok}, timeout=4)
        except Exception: pass

    def sessions(self):
        v = self.rpc("my_sessions", {})
        return v if isinstance(v, list) else []

    def revoke_session(self, sid):
        return self.rpc("my_session_revoke", {"p_id": sid}) is True

    def is_admin_now(self):
        return self.rpc("is_admin", {}) is True

    def mfa_factor(self):
        code, raw = http("GET", SB + "/auth/v1/user", headers={"apikey": KEY, "Authorization": "Bearer " + self.token()})
        if code >= 300: raise ApiError(code, err_text(code, raw))
        j = json.loads(raw.decode("utf-8") or "{}")
        for f in (j.get("factors") or []):
            if isinstance(f, dict) and f.get("status") == "verified" and f.get("factor_type") == "totp" and f.get("id"):
                return f["id"]
        return None

    def mfa_verify(self, fid, code_str):
        tok = self.token()
        code, raw = http("POST", f"{SB}/auth/v1/factors/{fid}/challenge", {}, {"apikey": KEY, "Authorization": "Bearer " + tok})
        if code >= 300: raise ApiError(code, err_text(code, raw))
        cid = (json.loads(raw.decode("utf-8") or "{}") or {}).get("id") or ""
        code, raw = http("POST", f"{SB}/auth/v1/factors/{fid}/verify", {"challenge_id": cid, "code": code_str},
                         {"apikey": KEY, "Authorization": "Bearer " + tok})
        if code == 200:
            with FileLock(LOCKF): self._save(json.loads(raw))
            return
        if code in (400, 422):
            raise ApiError(400, L("Mã không đúng hoặc đã hết hạn — nhập mã mới trong Google Authenticator.", "Wrong or expired code — enter a new code from Google Authenticator."))
        raise ApiError(code, err_text(code, raw))


class CpClient:
    """CÔNG CỤ MÁY (cpapi trên máy chủ đang giữ máy: cài APK, clone tab, khởi động lại…).
       Đi THẲNG tới máy chủ qua cổng phát hình (TLS, ghim đúng chứng chỉ như cửa sổ máy) — không cần tên miền / Cloudflare;
       không nối được mới đi qua tên miền của máy chủ (stream.api)."""
    def __init__(self, auth, pid):
        self.auth, self.pid = auth, str(pid); self.ep = None; self.good = None

    def endpoint(self):
        if self.ep is None: self.ep = self.auth.rpc("cloudphone_endpoint", {"p_id": self.pid}) or {}
        return self.ep

    def _routes(self):
        st = self.endpoint().get("stream") or {}; cert = str(st.get("cert") or "").lower().replace(":", "")
        rs = []
        if cert:
            for d in sorted(st.get("direct") or [], key=lambda d: 0 if d.get("lan") else 1):
                if d.get("host") and d.get("port"): rs.append(("d", str(d["host"]), int(d["port"]), cert, 0.8 if d.get("lan") else 4.0))
        api = str(st.get("api") or PHONE_API).rstrip("/")
        rs.append(("w", api if api.startswith("https://") else PHONE_API, 443, "", 12.0))
        if self.good in rs: rs.remove(self.good); rs.insert(0, self.good)
        return rs

    @staticmethod
    def _open(r):
        import http.client, ssl
        kind, host, port, cert, cto = r
        if kind == "w":
            u = urllib.parse.urlparse(host)
            c = http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=cto, context=ssl.create_default_context()); c.connect()
            return c, (u.path.rstrip("/")[:-6] if u.path.rstrip("/").endswith("/cpapi") else u.path.rstrip("/"))
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        c = http.client.HTTPSConnection(host, port, timeout=cto, context=ctx); c.connect()
        if hashlib.sha256(c.sock.getpeercert(binary_form=True) or b"").hexdigest() != cert:      # không đúng máy chủ → không gửi gì
            c.close(); raise ssl.SSLError("sai chứng chỉ máy chủ")
        return c, ""

    def request(self, method, path, body=None, ctype="application/json", timeout=120):
        """path: 'reboot', 'clone', 'apps', 'upload?…' (theo máy này) hoặc '/job?id=…'. Trả (mã HTTP, bytes)."""
        sub = path.lstrip("/") if path.startswith("/") else f"{self.pid}/{path}"
        data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
        hdr = {"Authorization": "Bearer " + self.auth.token(), "Accept": "application/json", "User-Agent": f"BlueRobloxPC/{APP_VER}", "Connection": "close"}
        if data is not None: hdr["Content-Type"] = ctype
        last = None
        for r in self._routes():
            try: c, prefix = self._open(r)
            except Exception as e:                       # chưa nối được (chưa gửi gì) → thử đường sau
                last = e; continue
            try:
                c.sock.settimeout(timeout)
                c.request(method, f"{prefix}/cpapi/{sub}", body=data, headers=hdr); res = c.getresponse(); raw = res.read()
            except OSError as e:
                raise ApiError(0, "Mất kết nối tới máy chủ, thử lại.") from e
            finally:
                c.close()
            self.good = r
            return res.status, raw
        log("cpapi: không nối được", repr(last))
        raise ApiError(0, "Không nối được tới máy chủ của máy này — kiểm tra mạng rồi thử lại.")

    def json(self, method, path, body=None, ctype="application/json", timeout=120):
        code, raw = self.request(method, path, body, ctype, timeout)
        try: j = json.loads(raw.decode("utf-8") or "{}")
        except Exception: j = {}
        if not isinstance(j, dict): j = {"data": j}
        if code >= 300 and not (code == 409 and "size" in j):
            if code == 401: raise ApiError(401, "Phiên đăng nhập hết hạn, hãy đăng nhập lại.")
            raise ApiError(code, j.get("error") or err_text(code, raw), j)
        return j

    def wait_job(self, jid, on_msg=None, limit=1800):
        t0 = time.time()
        while time.time() - t0 < limit:
            try: j = self.json("GET", f"/job?id={jid}", timeout=30)
            except ApiError as e:
                if e.code in (0, 502, 503, 504): time.sleep(3); continue
                raise
            if on_msg and j.get("msg") and j.get("state") == "running": on_msg(j["msg"])
            if j.get("state") == "done": return j.get("msg") or "Xong."
            if j.get("state") == "error": raise ApiError(0, j.get("msg") or "Có lỗi.")
            time.sleep(2)
        raise ApiError(0, "Việc chạy quá lâu — kiểm tra lại máy sau ít phút.")

    def upload(self, fpath, on_prog=None):
        """Tải file lên máy chủ từng phần 8MB (đứt mạng thì nối tiếp đúng chỗ) → trả mã việc nền (cài / chép vào máy)."""
        name = os.path.basename(fpath); total = os.path.getsize(fpath); upid = secrets.token_hex(8); off = 0; CH = 8 * 1024 * 1024
        if total <= 0: raise ApiError(0, "File rỗng.")
        with open(fpath, "rb") as f:
            while True:
                f.seek(off); chunk = f.read(min(CH, total - off))
                q = urllib.parse.urlencode({"id": upid, "name": name, "total": total, "off": off})
                for tries in range(4):
                    try: j = self.json("POST", f"upload?{q}", chunk, "application/octet-stream", timeout=300); break
                    except ApiError as e:
                        if e.code not in (0, 502, 503, 504) or tries == 3: raise
                        time.sleep(2 + tries * 2)
                off = int(j.get("size", off + len(chunk)))
                if on_prog: on_prog(min(off, total), total)
                if j.get("job"): return j["job"]
                if off >= total: raise ApiError(0, "Máy chủ chưa nhận đủ file — thử lại.")


# ================================================================ Windows: đăng ký link blueroblox:// + bộ nhớ copy
def register_protocol():
    if os.name != "nt": return
    try:
        import winreg
        cmd = f'"{sys.executable}" "%1"' if FROZEN else f'"{sys.executable.replace("python.exe", "pythonw.exe")}" "{os.path.abspath(__file__)}" "%1"'
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\blueroblox") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:CloudBlue"); winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\blueroblox\shell\open\command") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
    except Exception as e:
        log("register_protocol:", e)


def hz_bucket(hz):
    """06/12j: tần số màn hình (Hz) → số khung xin máy chủ: 60 / 90 / 120 (đọc lỗi / màn thường = 60)."""
    try: hz = float(hz or 0)
    except (TypeError, ValueError): hz = 0.0
    return 120 if hz >= 105 else 90 if hz >= 80 else 60


_DISP_HZ = []
def disp_hz():
    """06/12j: tần số quét màn hình chính của PC (GetDeviceCaps VREFRESH) → 60 / 90 / 120. Gửi kèm HELLO khi xem điện thoại:
       máy thật 120 Hz chỉ phát 120 khung khi màn PC cũng ≥ 105 Hz (màn 60 Hz nhận 60 — khỏi phí đường truyền). Đo 1 lần / lần mở app."""
    if _DISP_HZ: return _DISP_HZ[0]
    hz = 0
    if os.name == "nt":
        try:
            import ctypes
            u, g = ctypes.windll.user32, ctypes.windll.gdi32
            dc = u.GetDC(0)
            try: hz = int(g.GetDeviceCaps(dc, 116))       # 116 = VREFRESH (0 / 1 = mặc định phần cứng)
            finally: u.ReleaseDC(0, dc)
        except Exception: hz = 0
    v = hz_bucket(hz if hz > 1 else 0); _DISP_HZ.append(v)
    return v


def clip_get():
    if os.name == "nt":
        try:
            import ctypes
            u, k = ctypes.windll.user32, ctypes.windll.kernel32
            u.GetClipboardData.restype = ctypes.c_void_p; k.GlobalLock.restype = ctypes.c_void_p; k.GlobalLock.argtypes = [ctypes.c_void_p]
            k.GlobalUnlock.argtypes = [ctypes.c_void_p]
            if not u.OpenClipboard(None): return ""
            try:
                h = u.GetClipboardData(13)
                if not h: return ""
                p = k.GlobalLock(h)
                try: return ctypes.wstring_at(p) if p else ""
                finally: k.GlobalUnlock(h)
            finally: u.CloseClipboard()
        except Exception: return ""
    try:
        import pygame; return pygame.scrap.get_text() or ""
    except Exception: return ""


def clip_put(text):
    if os.name == "nt":
        try:
            import ctypes
            u, k = ctypes.windll.user32, ctypes.windll.kernel32
            k.GlobalAlloc.restype = ctypes.c_void_p; k.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
            k.GlobalLock.restype = ctypes.c_void_p; k.GlobalLock.argtypes = [ctypes.c_void_p]; k.GlobalUnlock.argtypes = [ctypes.c_void_p]
            u.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]; u.SetClipboardData.restype = ctypes.c_void_p
            data = (text + "\0").encode("utf-16-le")
            h = k.GlobalAlloc(0x0042, len(data))
            p = k.GlobalLock(h); ctypes.memmove(p, data, len(data)); k.GlobalUnlock(h)
            if u.OpenClipboard(None):
                try: u.EmptyClipboard(); u.SetClipboardData(13, h)
                finally: u.CloseClipboard()
            return
        except Exception: pass
    try:
        import pygame; pygame.scrap.put_text(text)
    except Exception: pass


def spawn_viewer(pid, mode="--view", *extra):
    args = ([sys.executable, mode, pid] if FROZEN else [sys.executable, os.path.abspath(__file__), mode, pid]) + [str(x) for x in extra]
    kw = {}
    if os.name == "nt": kw["creationflags"] = 0x00000008 | 0x00000200       # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen(args, close_fds=True, **kw)


def spawn_tools(pid):
    """Cửa sổ Công cụ (xoay màn, độ rộng, cài APK, ứng dụng, clone tab…) của 1 máy — tiến trình riêng, mở từ thanh bên cửa sổ máy."""
    spawn_viewer(pid, "--tools")


def pictures_dir():
    """Thư mục Ảnh (Pictures) của Windows — kể cả khi đã chuyển sang OneDrive / ổ khác — + \\CloudBlue."""
    p = ""
    if os.name == "nt":
        try:
            import ctypes, uuid
            from ctypes import wintypes as wt
            class GUID(ctypes.Structure):
                _fields_ = [("d1", wt.DWORD), ("d2", wt.WORD), ("d3", wt.WORD), ("d4", ctypes.c_ubyte * 8)]
            g = GUID(); ctypes.memmove(ctypes.byref(g), uuid.UUID("33E28130-4E1E-4676-835A-98395C3BC3BB").bytes_le, 16)   # FOLDERID_Pictures
            res = ctypes.c_wchar_p(); sh = ctypes.windll.shell32
            sh.SHGetKnownFolderPath.argtypes = [ctypes.POINTER(GUID), wt.DWORD, wt.HANDLE, ctypes.POINTER(ctypes.c_wchar_p)]
            if sh.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(res)) == 0:
                p = res.value or ""; ctypes.windll.ole32.CoTaskMemFree(res)
        except Exception as e:
            log("pictures_dir:", e); p = ""
    d = os.path.join(p or os.path.join(os.path.expanduser("~"), "Pictures"), "CloudBlue")
    os.makedirs(d, exist_ok=True)
    return d


def shot_path():
    t = time.time()
    return os.path.join(pictures_dir(), time.strftime("cloudphone_%Y%m%d_%H%M%S", time.localtime(t)) + f"_{int(t * 1000) % 1000:03d}.png")


def open_folder(fp):
    """Mở thư mục chứa file (Windows: chọn sẵn file trong Explorer)."""
    try:
        if os.name == "nt": subprocess.Popen(["explorer", "/select,", os.path.normpath(fp)])
        else: webbrowser.open("file://" + os.path.dirname(os.path.abspath(fp)))
    except Exception as e: log("open_folder:", e)


def work_area(x=None, y=None):
    """Vùng làm việc (x, y, rộng, cao — đã trừ thanh tác vụ) của màn hình máy tính chứa điểm (x, y); không ghi điểm → màn hình chính."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes as wt
            class MI(ctypes.Structure):
                _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]
            u = ctypes.windll.user32
            u.MonitorFromPoint.argtypes = [wt.POINT, wt.DWORD]; u.MonitorFromPoint.restype = ctypes.c_void_p
            u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MI)]; u.GetMonitorInfoW.restype = wt.BOOL
            hm = u.MonitorFromPoint(wt.POINT(int(x or 0), int(y or 0)), 1 if x is None else 2)   # 1 = màn hình chính · 2 = màn hình gần nhất
            mi = MI(); mi.cbSize = ctypes.sizeof(MI)
            if hm and u.GetMonitorInfoW(hm, ctypes.byref(mi)):
                r = mi.rcWork
                if r.right > r.left and r.bottom > r.top: return (r.left, r.top, r.right - r.left, r.bottom - r.top)
        except Exception as e: log("work_area:", e)
    try:
        import pygame
        sw, sh = pygame.display.get_desktop_sizes()[0]
    except Exception: sw, sh = 1280, 800
    return (0, 0, sw, sh - 48)


def orient(wh): return "land" if wh[0] > wh[1] else "port"


def fit_geometry(vw, vh, area, bar, cur=None, prev=None, keep=None):
    """Cỡ + chỗ cửa sổ máy (x, y, rộng, cao — tính cả thanh công cụ) cho hình máy vw×vh.
       area = vùng làm việc của màn hình máy tính (x, y, rộng, cao). cur = cửa sổ hiện tại (x, y, rộng, cao).
       prev = (rộng, cao) hình lúc chỉnh cỡ lần trước — không có → lần đầu: cao ~90% màn hình, đặt giữa màn hình.
       Có prev (máy XOAY dọc ↔ ngang): giữ cạnh dài của hình (cửa sổ xoay theo, hình không to / nhỏ đi) + giữ tâm cửa sổ.
       keep = (rộng, cao) vùng hình đã dùng cho hướng này lần trước → xoay qua lại trả đúng cỡ khách đã kéo."""
    ax, ay, aw, ah = area; TOP = 34                         # chừa thanh tiêu đề cửa sổ
    mw, mh = max(200, aw * 0.97 - bar), max(150, ah - TOP - 8)
    if keep and keep[0] > 0 and keep[1] > 0 and abs(keep[0] / keep[1] - vw / vh) < 0.03 * vw / vh: w, h = keep
    elif cur and prev:
        sc = min(max(1, cur[2] - bar) / prev[0], max(1, cur[3]) / prev[1]); L = max(prev) * sc
        w, h = vw * L / max(vw, vh), vh * L / max(vw, vh)
    else:
        h = min(mh, ah * 0.9); w = h * vw / vh
    k = min(1.0, mw / w, mh / h); w, h = max(160, int(w * k)), max(120, int(h * k))
    W, H = w + bar, h
    if cur and prev: x, y = int(cur[0] + cur[2] / 2 - W / 2), int(cur[1] + cur[3] / 2 - H / 2)
    else: x, y = ax + (aw - W) // 2, ay + TOP + (ah - TOP - H) // 2
    x = max(ax, min(x, ax + aw - W)); y = max(ay + TOP, min(y, ay + ah - H))
    return x, y, W, H


def wrap_text(font, text, maxw):
    """Cắt chữ thành nhiều dòng vừa maxw điểm ảnh (font pygame)."""
    out = []
    for para in str(text).split("\n"):
        cur = ""
        for w in para.split(" "):
            t = (cur + " " + w).strip()
            if cur and font.size(t)[0] > maxw: out.append(cur); cur = w
            else: cur = t
        out.append(cur)
    return out


# ================================================================ CỬA SỔ MÁY (pygame + PyAV)
AK = {  # phím máy tính → mã phím Android
    "backspace": 67, "delete": 112, "return": 66, "enter": 66, "tab": 61, "escape": 111, "up": 19, "down": 20, "left": 21, "right": 22,
    "home": 122, "end": 123, "page up": 92, "page down": 93, "insert": 124,
}
META_CTRL, META_SHIFT, META_ALT = 0x1000, 0x1, 0x2
QUALITIES = [("auto", "Tự động"), ("hd", "Siêu nét"), ("bal", "Cân bằng"), ("eco", "Tiết kiệm")]
# 21.11k · máy PC (VPS GPU): thêm Siêu nét (2K, 16 Mbps — agent 21.11g) + khách tự chọn khung hình/giây (0 = theo mức nét)
PC_QUALITIES = [("auto", "Tự động"), ("uhd", "Siêu nét"), ("hd", "Nét"), ("bal", "Cân bằng"), ("eco", "Tiết kiệm")]
PC_FPS = [0, 30, 60, 120]
# 05/12c · máy chính bị tắt tiếng tuyệt đối → 2 nút "Âm + / Âm −" (phím âm lượng của MÁY) không còn tác dụng → gộp thành 1 nút 🔊 Âm thanh
#   (tiếng phát ở máy khách: bấm = thanh âm lượng · chuột phải = tắt / bật tiếng) — 16 nút, màn 720 px nút vẫn đủ cao để có chữ
TOOLS = [("back", "Quay lại"), ("home", "Màn chính"), ("recents", "Đa nhiệm"), ("audio", "Âm thanh"),
         ("rotate", "Xoay"), ("winmini", "Thu nhỏ tab"), ("wintile", "Sắp xếp tab"), ("shot", "Chụp màn"), ("paste", "Dán chữ"), ("copy", "Copy ra"),
         ("macro", "Auto click"), ("tools", "Công cụ"), ("quality", "Chất lượng"), ("swr", "Dải máy"), ("full", "Toàn màn"), ("hide", "Ẩn thanh"), ("info", "Thông số")]
REAL_TOOLS = list(TOOLS)                                                                   # 14/12h · 📱 máy thật: mở đủ Xoay · Thu nhỏ tab · Sắp xếp tab · Dải máy (chuyển tab) như ĐT đám mây
KEEP_TTL, KEEP_MAX, KEEP_SWEEP = 300.0, 3, 15.0        # 04/12d: giữ kết nối máy vừa rời 5 phút · tối đa 3 máy · quét mỗi 15 giây
# 23/11 · 🗗 TAB CỬA SỔ NHỎ (như Redfinger): winmini = app đang mở trong máy thành cửa sổ nhỏ ngay trên màn máy · wintile = xếp mọi cửa sổ
# 21/11 · MÁY PC THẬT (VPS GPU): thanh công cụ có phím Windows thay cho nút Android
PC_TOOLS = [("back", "Esc"), ("win", "Windows"), ("recents", "Win+Tab"), ("alttab", "Alt+Tab"), ("taskmgr", "Task Mgr"), ("macro", "Tự động"), ("paste", "Dán chữ"), ("copy", "Copy ra"),
            ("quality", "Chất lượng"), ("fps", "FPS"), ("swr", "Dải máy"), ("full", "Toàn màn"), ("hide", "Ẩn thanh"), ("info", "Thông số")]


def pc_keymap(pg):
    """Phím pygame → mã phím Android (máy PC tự đổi sang phím Windows): đủ chữ / số / F1–F12 / Ctrl / Alt / Shift / phím số…
       gửi NHẤN và NHẢ riêng như bàn phím thật (chơi game, tổ hợp phím đều được)."""
    m = {}
    def add(name, code):
        k = getattr(pg, name, None)
        if k is not None: m[k] = code
    for i in range(26): add("K_" + chr(97 + i), 29 + i)
    for i in range(10): add("K_%d" % i, 7 + i); add("K_KP%d" % i, 144 + i); add("K_KP_%d" % i, 144 + i)
    for i in range(1, 13): add("K_F%d" % i, 130 + i)
    for name, code in (("K_BACKSPACE", 67), ("K_TAB", 61), ("K_RETURN", 66), ("K_KP_ENTER", 160), ("K_ESCAPE", 111), ("K_SPACE", 62), ("K_UP", 19), ("K_DOWN", 20),
                       ("K_LEFT", 21), ("K_RIGHT", 22), ("K_DELETE", 112), ("K_INSERT", 124), ("K_HOME", 122), ("K_END", 123), ("K_PAGEUP", 92), ("K_PAGEDOWN", 93),
                       ("K_LSHIFT", 59), ("K_RSHIFT", 60), ("K_LCTRL", 113), ("K_RCTRL", 114), ("K_LALT", 57), ("K_RALT", 58), ("K_LGUI", 117), ("K_RGUI", 118),
                       ("K_LMETA", 117), ("K_RMETA", 118), ("K_MENU", 82), ("K_CAPSLOCK", 115), ("K_NUMLOCK", 143), ("K_NUMLOCKCLEAR", 143), ("K_SCROLLLOCK", 116),
                       ("K_SCROLLOCK", 116), ("K_PRINTSCREEN", 120), ("K_PRINT", 120), ("K_PAUSE", 121), ("K_BACKQUOTE", 68), ("K_MINUS", 69), ("K_EQUALS", 70),
                       ("K_LEFTBRACKET", 71), ("K_RIGHTBRACKET", 72), ("K_BACKSLASH", 73), ("K_SEMICOLON", 74), ("K_QUOTE", 75), ("K_COMMA", 55), ("K_PERIOD", 56),
                       ("K_SLASH", 76), ("K_KP_DIVIDE", 154), ("K_KP_MULTIPLY", 155), ("K_KP_MINUS", 156), ("K_KP_PLUS", 157), ("K_KP_PERIOD", 158)):
        add(name, code)
    return m


PC_BTN = {1: 0, 3: 1, 2: 2, 6: 3, 7: 4}            # nút chuột pygame → nút của giao thức (trái · phải · giữa · 2 nút phụ)
BAR, BAR_MIN, SWR_W = 72, 14, 28   # thanh công cụ bên phải · khi ẩn còn dải mỏng · dải vuốt chuyển máy bên trái
C_BG, C_BAR, C_ICON, C_HOT, C_TXT, C_DIM, C_ACC = (7, 18, 38), (13, 29, 61), (214, 228, 250), (61, 134, 255), (232, 241, 255), (159, 180, 216), (61, 134, 255)   # 17/11c: tông "Thuỷ đêm" như danh sách máy
SWR_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def swr_wrap_idx(cur, delta, total):
    """Chỉ số quay vòng trên danh sách máy của dải vuốt."""
    if total <= 0: return -1
    return ((cur + delta) % total + total) % total


def swr_next_name(lst, cur) -> str:
    """Tên máy kế tiếp trên dải vuốt (vuốt LÊN = idx + 1, quay vòng); rỗng khi dưới 2 máy."""
    if not lst or len(lst) < 2:
        return ""
    nxt = swr_wrap_idx(cur if isinstance(cur, int) and cur >= 0 else 0, 1, len(lst))
    if nxt < 0 or nxt >= len(lst):
        return ""
    item = lst[nxt]
    if not isinstance(item, dict):
        return ""
    return str(item.get("name") or "")


def swr_should_switch(dy, dt_ms):
    """Ngưỡng chuyển máy: quãng >= 56px, hoặc >= 24px kèm vận tốc >= 0,5 px/ms. Vuốt lên (dy < 0) = +1, xuống = -1."""
    dist = abs(float(dy))
    vel = dist / float(dt_ms) if dt_ms > 0 else 0.0
    if dist >= 56.0 or (dist >= 24.0 and vel >= 0.5):
        return 1 if dy < 0 else -1
    return 0


def swr_drag_offset(dy, view_h):
    """Độ lệch trượt hình khi kéo trên dải (có lực cản, tối đa 40% chiều cao khung hình)."""
    lim = max(80.0, float(view_h or 600) * 0.4)
    a = abs(float(dy))
    return (-1.0 if dy < 0 else 1.0) * (a * lim) / (a + lim)


def swr_phone_locked(p, now=None):
    """Máy ĐT đang bị khoá nếu locked=True và (locked_until rỗng hoặc > hiện tại)."""
    if not isinstance(p, dict) or not p.get("locked"): return False
    lu = p.get("locked_until")
    if not lu: return True
    dt = parse_iso(lu)
    if dt is None: return True
    now = now or now_utc()
    if dt.tzinfo is None: dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt > now


def swr_filter_phones(rows, cur_pid="", dock_open=None, now=None):
    """Lọc danh sách ĐT đám mây chạy được: active · UUID · không bị khoá · bỏ máy đang mở ở ô dock khác."""
    cur = str(cur_pid or "").strip().lower()
    opened = {str(x).strip().lower() for x in (dock_open or ()) if x}
    out, seen = [], set()
    for p in rows or []:
        if not isinstance(p, dict): continue
        pid = str(p.get("id") or "").strip().lower()
        if not pid or pid in seen or not SWR_UUID_RE.match(pid): continue
        if str(p.get("status") or "") != "active": continue
        if swr_phone_locked(p, now=now): continue
        if pid != cur and pid in opened: continue
        seen.add(pid)
        out.append({"id": pid, "name": str(p.get("name") or L("Máy", "Phone")), "until": str(p.get("expires_at") or "")})
    return out


def swr_filter_vps(items, cur_pid="", dock_open=None):
    """Lọc danh sách VPS chạy được: state == active · online · remote != False · không lock · bỏ máy đang mở ở ô dock khác."""
    cur = str(cur_pid or "").strip().lower()
    opened = {str(x).strip().lower() for x in (dock_open or ()) if x}
    out, seen = [], set()
    for x in items or []:
        if not isinstance(x, dict): continue
        if str(x.get("state") or "") != "active": continue
        pc = x.get("pc")
        if not isinstance(pc, dict): continue
        pid = str(pc.get("id") or "").strip().lower()
        if not pid or pid in seen or not SWR_UUID_RE.match(pid): continue
        if not pc.get("online") or pc.get("lock") or pc.get("remote") is False: continue
        if pid != cur and pid in opened: continue
        seen.add(pid)
        out.append({"id": pid, "name": str(pc.get("name") or "VPS GPU"), "until": str(x.get("until") or "")})
    return out


def swr_fmt_left(iso):
    """Thời hạn còn lại gọn cho bảng chọn nhanh."""
    if not iso: return ""
    dt = parse_iso(iso)
    if dt is None: return ""
    if dt.tzinfo is None: dt = dt.replace(tzinfo=datetime.timezone.utc)
    s = (dt - now_utc()).total_seconds()
    if s <= 0: return L("Đã hết hạn", "Expired")
    dd, hh, mm = int(s // 86400), int(s % 86400 // 3600), int(s % 3600 // 60)
    if dd >= 1: return L(f"{dd} ngày {hh} giờ", f"{dd}d {hh}h")
    if hh >= 1: return L(f"{hh} giờ {mm} phút", f"{hh}h {mm}m")
    return L(f"{mm} phút", f"{mm}m")


# ================================================================ 🔗 ĐỒNG BỘ THAO TÁC giữa các máy đang mở trong app (18/11b)
#   Bật "🔗 Đồng bộ" trên thanh chung của ô máy (đang mở ≥ 2 máy) → chạm / kéo / cuộn / phím / chữ gõ / dán ở 1 máy được gửi y hệt
#   sang các máy còn lại. Mỗi cửa sổ máy (tiến trình riêng) có 1 "sổ ghi" nhỏ trong BỘ NHỚ dùng chung của Windows (vùng nhớ có tên:
#   không ghi ra đĩa, không mở cổng mạng): máy đang được thao tác ghi sự kiện vào sổ của mình, các máy bạn đọc rồi gửi cho máy của
#   mình bằng CHÍNH phiên điều khiển đang có — máy chủ vẫn kiểm quyền từng máy như thường, không thêm quyền / đường vào nào.
import mmap, struct, zlib                                  # noqa: E402

SY_N, SY_REC, SY_DATA = 1024, 64, 48                       # số ô của sổ · cỡ 1 ô (byte) · phần dữ liệu trong 1 ô
SY_TOUCH, SY_KEY, SY_SCROLL, SY_CMD, SY_TEXT, SY_CLIP = 1, 2, 3, 4, 5, 6
SY_MOUSE = 7                                               # 21.11k: chuột máy PC (rê / nhấn / nhả) — chỉ máy PC làm theo
SY_CMDS = ("back", "home", "recents")
SY_TEXT_MAX = 16000                                        # chữ dán dài hơn (byte) → chỉ dán ở máy đang thao tác
SY_TOK = re.compile(r"[0-9A-Za-z]{4,40}")


class SyRing:
    """Sổ ghi vòng: 1 bên ghi – nhiều bên đọc. Mỗi ô 64 byte = số thứ tự (8) · loại · a · b · độ dài · dữ liệu (48) · mã kiểm (4).
       Bên đọc tự kiểm số thứ tự + mã kiểm của từng ô nên đọc trúng lúc bên kia đang ghi dở cũng không sao (lượt sau đọc lại)."""
    SIZE = SY_N * SY_REC
    _ST = struct.Struct("<QBBBB48sI")

    def __init__(self, base, key, write=False):
        self.write = bool(write); self.path = None; self.mm = None; self.seq = 0
        if os.name == "nt":
            self.mm = mmap.mmap(-1, self.SIZE, tagname="CloudBlueSync-" + key)       # vùng nhớ dùng chung có tên — không có file nào trên đĩa
        else:
            self.path = os.path.join(base, "sy-" + key + ".bin")
            fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
            try:
                if os.fstat(fd).st_size < self.SIZE: os.ftruncate(fd, self.SIZE)
                self.mm = mmap.mmap(fd, self.SIZE)
            finally: os.close(fd)
        self.seq = self.newest()                           # bên đọc: chỉ nhận thao tác TỪ LÚC NÀY · bên ghi: ghi tiếp sau ô mới nhất

    def _at(self, i):
        o = (i % SY_N) * SY_REC
        raw = self.mm[o:o + SY_REC]
        seq, kind, a, b, n, data, crc = self._ST.unpack(raw)
        if not seq or n > SY_DATA or crc != zlib.crc32(raw[:60]) or (seq - 1) % SY_N != i % SY_N: return None
        return seq, kind, a, b, data[:n]

    def newest(self):
        m = 0
        for i in range(SY_N):
            r = self._at(i)
            if r is not None and r[0] > m: m = r[0]
        return m

    def put(self, kind, a=0, b=0, data=b""):
        s = self.seq + 1
        head = struct.pack("<QBBBB48s", s, kind & 255, a & 255, b & 255, len(data), data)
        o = ((s - 1) % SY_N) * SY_REC
        self.mm[o:o + SY_REC] = head + struct.pack("<I", zlib.crc32(head))
        self.seq = s

    def take(self, limit=4096):
        """Các ô mới kể từ lần đọc trước → ([(loại, a, b, dữ liệu)…], lost). lost = bên ghi đã đi quá 1 vòng (mình đọc chậm) → bỏ qua tới ô mới nhất."""
        out = []
        while len(out) < limit:
            r = self._at(self.seq)                         # ô kế tiếp (số thứ tự seq + 1) nằm ở vị trí seq % SY_N
            if r is None: break
            if r[0] == self.seq + 1: self.seq += 1; out.append(r[1:])
            elif r[0] > self.seq + 1: self.seq = self.newest(); return out, True
            else: break
        return out, False

    def wipe(self):
        """Ghi đè cả sổ bằng ô trống (chữ đã gõ / dán không nằm lại trong bộ nhớ dùng chung) — số thứ tự vẫn chạy tiếp nên bên đọc không lệch."""
        for _ in range(SY_N): self.put(0)

    def close(self):
        m, self.mm = self.mm, None
        try:
            if m is not None: m.close()
        except Exception: pass
        if self.write and self.path:
            try: os.remove(self.path)
            except Exception: pass


def _sy_u16(v): return max(0, min(65535, int(v * 65535 + 0.5)))
def _sy_i16(v): return max(-32768, min(32767, int(v)))


class SyLink:
    """Phía CỬA SỔ MÁY của 🔗 Đồng bộ: ghi thao tác của khách ở máy này vào sổ của mình + (luồng nền) đọc sổ các máy bạn rồi gửi cho máy mình.
       cli_fn() trả luồng hình đang dùng (đổi khi nối lại). Chỉ gửi kéo / nhấc khi đã nhận được lần chạm xuống tương ứng; tắt đồng bộ, máy bạn
       rời nhóm hoặc đọc không kịp → tự nhấc các ngón đang giữ hộ."""
    POLL = 0.008

    def __init__(self, ipc, tok, cli_fn, pc=False):
        if not SY_TOK.fullmatch(str(tok or "")): raise ValueError("mã phiên không hợp lệ")
        self.pc = bool(pc); self.mdown = {}                 # 21.11k: cửa sổ máy PC → nhận cả chuột của máy PC bạn
        self.base = ipc; self.group = re.sub(r"[^0-9A-Za-z]", "", os.path.basename(os.path.normpath(ipc)))[:24] or "x"
        self.tok = str(tok); self.cli_fn = cli_fn
        self.on = False; self.out = None; self.peers = {}; self.gone = []; self.lock = threading.Lock()
        self.down = {}; self.txt = {}; self.th = None; self.stop = False; self.mv_t = 0.0

    def _key(self, tok): return self.group + "-" + tok

    def set(self, on, peers=()):
        """Bật với danh sách mã phiên của các máy bạn · tắt (on = False / không còn máy bạn). Trả True nếu đang đồng bộ."""
        want = []
        if on:
            for p in peers or ():
                if isinstance(p, str) and SY_TOK.fullmatch(p) and p != self.tok and p not in want and len(want) < 16: want.append(p)
        with self.lock:
            for t in list(self.peers):
                if t not in want: self.gone.append((t, self.peers.pop(t)))
            if want and self.out is None: self.out = SyRing(self.base, self._key(self.tok), write=True)
            for t in want:
                if t not in self.peers: self.peers[t] = SyRing(self.base, self._key(t))
            was, self.on = self.on, bool(self.peers)
        if was and not self.on and self.out is not None:
            try: self.out.wipe()
            except Exception as e: log("sync wipe:", e)
        if self.th is None and (self.on or self.gone):
            self.th = threading.Thread(target=self._run, daemon=True); self.th.start()
        return self.on

    # ---------- ghi (luồng chính của cửa sổ máy — thao tác của khách ở máy này) ----------
    def _put(self, kind, a=0, b=0, data=b""):
        r = self.out
        if not self.on or r is None: return
        try: r.put(kind, a, b, data)
        except Exception as e: log("sync put:", e)

    def touch(self, action, pointer, nx, ny):
        if action == 2:                                    # kéo: tối đa 1 ô / 6 ms (chuột rê rất nhanh không làm đầy sổ) — vị trí cuối đi kèm lúc nhấc
            now = time.time()
            if now - self.mv_t < 0.006: return
            self.mv_t = now
        self._put(SY_TOUCH, action, pointer, struct.pack("<HH", _sy_u16(nx), _sy_u16(ny)))

    def key(self, action, code, meta=0): self._put(SY_KEY, action, 0, struct.pack("<II", int(code) & 0xffffffff, int(meta) & 0xffffffff))
    def mouse(self, action, button, nx, ny):               # 21.11k: chuột máy PC (rê: tối đa 1 ô / 6 ms)
        if action == 0:
            now = time.time()
            if now - self.mv_t < 0.006: return
            self.mv_t = now
        self._put(SY_MOUSE, action, button, struct.pack("<HH", _sy_u16(nx), _sy_u16(ny)))
    def scroll(self, nx, ny, h, v): self._put(SY_SCROLL, 0, 0, struct.pack("<HHhh", _sy_u16(nx), _sy_u16(ny), _sy_i16(h), _sy_i16(v)))
    def cmd(self, name):
        if name in SY_CMDS: self._put(SY_CMD, SY_CMDS.index(name))
    def text(self, s): return self._long(SY_TEXT, s)
    def clip(self, s): return self._long(SY_CLIP, s)

    def _long(self, kind, s):
        raw = (s or "").encode("utf-8")
        if not raw: return True
        if len(raw) > SY_TEXT_MAX: return False
        for i in range(0, len(raw), SY_DATA): self._put(kind, 0, 1 if i + SY_DATA < len(raw) else 0, raw[i:i + SY_DATA])
        return True

    # ---------- đọc (luồng nền) ----------
    def _run(self):
        while not self.stop:
            try: self.pump()
            except Exception:
                if self.stop: return
                log("sync:", traceback.format_exc()); time.sleep(0.5)
            time.sleep(self.POLL if self.on else 0.05)

    def pump(self):
        with self.lock:
            gone, self.gone = self.gone, []
            batch = [(t, r.take()) for t, r in self.peers.items()] if self.on else []
        c = self.cli_fn()
        for t, r in gone:
            self._release(t, c); r.close()
        for t, (recs, lost) in batch:
            if lost: self._release(t, c)
            for kind, a, b, data in recs: self._apply(t, c, kind, a, b, data)

    def _release(self, t, c):
        for k in [k for k in self.down if k[0] == t]:
            x, y = self.down.pop(k)
            if c is not None: c.touch(1, k[1], x / 65535.0, y / 65535.0)
        for k in [k for k in self.mdown if k[0] == t]:      # nhả hộ nút chuột máy PC bạn đang giữ
            x, y = self.mdown.pop(k)
            if c is not None and hasattr(c, "mouse"): c.mouse(2, k[1], x / 65535.0, y / 65535.0)
        for k in [k for k in self.txt if k[0] == t]: del self.txt[k]

    def _apply(self, t, c, kind, a, b, data):
        if kind == SY_TOUCH and len(data) >= 4:
            x, y = struct.unpack_from("<HH", data); k = (t, b)
            if a == 0: self.down[k] = (x, y)
            elif k not in self.down: return                # kéo / nhấc mà chưa có lần chạm xuống (vừa bật đồng bộ giữa chừng) → bỏ
            elif a == 1: del self.down[k]
            else: self.down[k] = (x, y)
            if c is not None: c.touch(a, b, x / 65535.0, y / 65535.0)
        elif kind == SY_KEY and len(data) >= 8:
            code, meta = struct.unpack_from("<II", data)
            if c is not None: c.key(a, code, meta)
        elif kind == SY_MOUSE and len(data) >= 4:
            if not self.pc or a > 2 or b > 4: return       # máy điện thoại không làm theo chuột máy PC
            x, y = struct.unpack_from("<HH", data); k = (t, b)
            if a == 1: self.mdown[k] = (x, y)
            elif a == 2:
                if k not in self.mdown: return
                del self.mdown[k]
            if c is not None and hasattr(c, "mouse"): c.mouse(a, b, x / 65535.0, y / 65535.0)
        elif kind == SY_SCROLL and len(data) >= 8:
            x, y, h, v = struct.unpack_from("<HHhh", data)
            if c is not None: c.scroll(x / 65535.0, y / 65535.0, h, v)
        elif kind == SY_CMD:
            if c is not None and a < len(SY_CMDS): c.cmd(SY_CMDS[a])
        elif kind in (SY_TEXT, SY_CLIP):
            buf = self.txt.setdefault((t, kind), bytearray()); buf += data
            if not b:                                      # b = 1: còn mảnh nữa
                s = bytes(buf).decode("utf-8", "replace"); del self.txt[(t, kind)]
                if c is not None and s:
                    if kind == SY_TEXT: c.text(s)
                    else: c.clip_set(s, True)
            elif len(buf) > SY_TEXT_MAX + SY_DATA: del self.txt[(t, kind)]

    def close(self):
        self.stop = True
        with self.lock:
            rs = list(self.peers.values()) + [r for _, r in self.gone]; self.peers = {}; self.gone = []; self.on = False
            o, self.out = self.out, None
        if o is not None:
            try: o.wipe()
            except Exception: pass
            rs.append(o)
        for r in rs: r.close()


class _SyTee:
    """Bọc luồng hình của máy khách ĐANG thao tác khi bật 🔗 đồng bộ: lệnh vẫn gửi cho máy này như thường + ghi vào sổ cho các máy bạn làm theo.
       Lệnh khác (chất lượng, xoay, xin khung hình…) đi thẳng, không đồng bộ."""
    def __init__(self, cli, sy, warn=None): self._c, self._s, self._w = cli, sy, warn
    def __getattr__(self, k): return getattr(self._c, k)
    def touch(self, action, pointer, nx, ny): self._c.touch(action, pointer, nx, ny); self._s.touch(action, pointer, nx, ny)
    def key(self, action, code, meta=0): self._c.key(action, code, meta); self._s.key(action, code, meta)
    def mouse(self, action, button, nx, ny): self._c.mouse(action, button, nx, ny); self._s.mouse(action, button, nx, ny)   # 21.11k: chuột máy PC
    def text(self, s): self._c.text(s); self._s.text(s)
    def scroll(self, nx, ny, h, v): self._c.scroll(nx, ny, h, v); self._s.scroll(nx, ny, h, v)
    def cmd(self, name): self._c.cmd(name); self._s.cmd(name)
    def clip_set(self, text, paste=True):
        self._c.clip_set(text, paste)
        if paste and not self._s.clip(text) and self._w is not None: self._w()


def sy_probe(base, key):
    """(bước thử lúc đóng gói) Tiến trình CON: đọc sổ của tiến trình cha qua bộ nhớ dùng chung → thoát mã 7 nếu nhận đủ 3 thao tác đúng thứ tự."""
    code = 4
    try:
        r = SyRing(base, key); w = SyRing(base, key + "c", write=True)
        w.put(SY_CMD, 1)                                   # báo cha: đã sẵn sàng đọc
        got = []; t = time.time() + 12
        while time.time() < t and len(got) < 3:
            got += r.take()[0]; time.sleep(0.01)
        code = 7 if [g[0] for g in got] == [SY_TOUCH, SY_KEY, SY_CMD] and got[0][3] == struct.pack("<HH", 111, 222) else 3
        r.close(); w.close()
    except Exception: log("sy-probe:", traceback.format_exc())
    os._exit(code)                                         # thoát thẳng bằng mã (bản đóng gói không hiện hộp báo lỗi nào)


def sync_selftest():
    """🔗 Sổ ghi đồng bộ chạy được trên máy này không: ghi – đọc – tràn vòng trong 1 tiến trình, rồi GIỮA 2 TIẾN TRÌNH thật (cha ghi, con đọc)."""
    import tempfile
    d = tempfile.mkdtemp(); k = "t" + secrets.token_hex(4)
    w = SyRing(d, k, write=True); r = SyRing(d, k); rc = SyRing(d, k + "c"); p = None
    try:
        w.put(SY_TOUCH, 0, 0, struct.pack("<HH", 5, 6)); w.put(SY_CMD, 1)
        got, lost = r.take()
        if lost or [(g[0], g[1]) for g in got] != [(SY_TOUCH, 0), (SY_CMD, 1)]: raise RuntimeError(f"đọc sai {got!r}")
        for i in range(SY_N + 9): w.put(SY_KEY, 0, 0, struct.pack("<II", i, 0))
        if not r.take()[1]: raise RuntimeError("không nhận ra tràn vòng")
        w.put(SY_CMD, 2); got, lost = r.take()
        if lost or [(g[0], g[1]) for g in got] != [(SY_CMD, 2)]: raise RuntimeError(f"sau tràn vòng đọc sai {got!r}")
        cross = "?"
        try:
            exe = [sys.executable] if FROZEN else [sys.executable, os.path.abspath(__file__)]
            p = subprocess.Popen(exe + ["--sy-probe", d, k], close_fds=True)
            t = time.time() + 20; ready = False
            while time.time() < t and not ready and p.poll() is None:
                ready = any(g[0] == SY_CMD and g[1] == 1 for g in rc.take()[0]); time.sleep(0.02)
            if ready:
                w.put(SY_TOUCH, 0, 0, struct.pack("<HH", 111, 222)); w.put(SY_KEY, 0, 0, struct.pack("<II", 4, 0)); w.put(SY_CMD, 2)
                code = p.wait(timeout=20); cross = "ok" if code == 7 else f"LỖI (mã {code})"
            else: cross = "LỖI (tiến trình con không báo sẵn sàng)"
        except Exception as e: cross = f"LỖI ({e})"
        return f"đồng bộ: sổ ghi ok · giữa 2 tiến trình {cross}"
    finally:
        try:
            if p is not None and p.poll() is None: p.kill()
        except Exception: pass
        for x in (r, rc, w): x.close()
        try:
            import shutil; shutil.rmtree(d, ignore_errors=True)
        except Exception: pass



class AudioPlayer:
    """05/12c · H: Giải mã Opus bằng PyAV (`av.CodecContext.create('opus', 'r')`) → phát qua pygame-ce (`pygame.mixer` 48 kHz stereo).
       Hàng đợi giới hạn ≤ 15 gói (~300 ms) — đầy tự bỏ gói cũ cho đuổi kịp; mọi lỗi chỉ tắt tiếng phiên này, không đụng hình."""

    def __init__(self, volume=80, muted=False, max_q=15):
        self.vol = max(0, min(100, int(volume)))
        self.muted = bool(muted)
        self.max_q = max(4, int(max_q))
        self.q = collections.deque(maxlen=self.max_q)
        self.lock = threading.Lock()
        self.ev = threading.Event()
        self.rate = 48000; self.ch = 2; self.off_reason = ""
        self.dec = None; self.resamp = None; self.chan = None
        self.mix = (48000, 2)                  # tần số + số kênh THẬT của pygame.mixer (app có thể đã mở ở 44,1 kHz) → giải mã ra đúng định dạng đó
        self.closed = False; self.dead = False; self.worker = None

    def set_volume(self, vol):
        self.vol = max(0, min(100, int(vol)))
        ch = self.chan
        if ch is not None:
            try: ch.set_volume(0.0 if self.muted else self.vol / 100.0)
            except Exception: pass

    def set_muted(self, muted):
        self.muted = bool(muted)
        if self.muted:
            with self.lock: self.q.clear()
            ch = self.chan
            if ch is not None:
                try: ch.stop()
                except Exception: pass
        else:
            self.set_volume(self.vol)

    def _init_dec(self):
        import av
        ctx = av.CodecContext.create("opus", "r")
        ctx.sample_rate = self.rate
        try: ctx.layout = "stereo" if self.ch >= 2 else "mono"
        except Exception: pass
        self.dec = ctx
        fr, chs = self.mix
        self.resamp = av.AudioResampler(format="s16", layout="stereo" if chs >= 2 else "mono", rate=int(fr))

    def configure(self, info):
        if not isinstance(info, dict): return
        if info.get("off"):
            self.off_reason = str(info.get("off"))
            self.dead = True
            with self.lock: self.q.clear()
            return
        self.off_reason = ""; self.dead = False
        self.rate = int(info.get("rate") or 48000)
        self.ch = max(1, min(2, int(info.get("ch") or 2)))
        with self.lock:
            self.dec = None; self.resamp = None; self.q.clear()
        if self.worker is None and not self.closed:
            self.worker = threading.Thread(target=self._loop, daemon=True)
            self.worker.start()

    def decode_packet(self, data):
        """Giải mã 1 gói Opus → bytes PCM 16-bit 48 kHz stereo (dùng chung cho chạy thật + test)."""
        import av
        if self.dec is None: self._init_dec()
        out = bytearray()
        for fr in self.dec.decode(av.Packet(data)):
            rfs = self.resamp.resample(fr) if self.resamp is not None else [fr]
            if not isinstance(rfs, list): rfs = [rfs]
            for rf in rfs:
                arr = rf.to_ndarray()
                out += arr.tobytes()
        return bytes(out)

    def feed(self, pts_us, data):
        if self.closed or self.dead or self.muted or not data: return
        with self.lock:
            self.q.append((int(pts_us), data, time.monotonic()))
        self.ev.set()

    def _ensure_mixer(self):
        if self.chan is not None: return True
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=48000, size=-16, channels=2, buffer=1024)
            fr, sz, chs = pygame.mixer.get_init()
            if abs(int(sz)) != 16 or int(chs) not in (1, 2):
                log("audio mixer: định dạng lạ", (fr, sz, chs)); return False
            if (int(fr), int(chs)) != self.mix:
                self.mix = (int(fr), int(chs)); self.dec = None; self.resamp = None    # giải mã lại theo đúng tần số / số kênh của bộ trộn
            ch = pygame.mixer.Channel(0)
            ch.set_volume(0.0 if self.muted else self.vol / 100.0)
            self.chan = ch
            return True
        except Exception as e:
            log("audio mixer:", e)
            return False

    def _loop(self):
        buf = bytearray()
        while not self.closed and not self.dead:
            if not self.q:
                self.ev.wait(0.1); self.ev.clear(); continue
            now = time.monotonic()
            item = None
            with self.lock:
                while len(self.q) > 1 and now - self.q[0][2] > 0.30:
                    self.q.popleft()           # trễ > 300 ms → bỏ gói cũ cho đuổi kịp
                if self.q: item = self.q.popleft()
            if item is None or self.muted: continue
            if now - item[2] > 0.30: continue
            try:
                if not self._ensure_mixer(): continue       # biết định dạng bộ trộn TRƯỚC khi giải mã
                pcm = self.decode_packet(item[1])
                if not pcm: continue
                buf += pcm
                chunk_bytes = self.mix[0] * self.mix[1] * 2 // 25     # ~40 ms (2 gói Opus 20 ms) → phát liền mạch qua pygame.mixer
                if len(buf) < chunk_bytes: continue
                import pygame
                snd = pygame.mixer.Sound(buffer=bytes(buf))
                buf.clear()
                self.chan.set_volume(0.0 if self.muted else self.vol / 100.0)
                if not self.chan.get_busy(): self.chan.play(snd)
                elif self.chan.get_queue() is None: self.chan.queue(snd)
                else:
                    time.sleep(0.02)
                    if self.chan.get_queue() is None: self.chan.queue(snd)
            except Exception as e:
                log("audio decode:", e)
                self.dead = True; break

    def close(self):
        self.closed = True; self.ev.set()
        with self.lock: self.q.clear()
        ch = self.chan; self.chan = None
        if ch is not None:
            try: ch.stop()
            except Exception: pass


class Viewer:
    def __init__(self, pid, dock=None, pc=False):
        self.pid = pid; self.auth = Auth()
        self.pc = bool(pc)                                # 21/11: máy PC thật (VPS GPU) — chuột / phím thật, thanh công cụ phím Windows
        self.real = None                                  # 28/11 · SQL v70: 📱 điện thoại THẬT (BlueReal) — None = chưa biết
        self.pck = None; self.pc_keys = {}; self.pc_down = set(); self.pc_mt = 0.0
        self.dock = dock; self.docked = False              # 17/11d: dock = DockGuest — gắn vào ô bên phải của cửa sổ app
        self.lock = threading.Lock(); self.frame = None; self.vw = self.vh = 0
        self.state = ("connecting", "Đang kết nối…"); self.stats = {}; self.ping = 0; self.path = ""
        self.show_info = bool(prefs().get("info")); self.q = prefs().get("pcq" if self.pc else "q", "auto")
        _ip = prefs().get("info_pos")
        self._info_pos = (max(0.0, min(1.0, float(_ip[0]))), max(0.0, min(1.0, float(_ip[1])))) if isinstance(_ip, list) and len(_ip) == 2 else (0.01, 0.01)
        self._info_rect = None; self._info_drag = None
        if self.q not in [k for k, _ in (PC_QUALITIES if self.pc else QUALITIES)]: self.q = "auto"
        self.fpsx = int(num(prefs().get("pcf"))) if self.pc else 0          # 21.11k: khung hình/giây khách tự chọn cho máy PC (0 = theo mức nét)
        if self.fpsx not in PC_FPS: self.fpsx = 0
        self.name = "CloudBlue"; self.dec = None; self.need_key = True; self.last_kf_req = 0
        self.dec_errors = 0; self.mouse_down = False; self.kicked = False; self.cli = None; self.hover = None
        self.fps_n = 0; self.fps_t = time.time(); self.fps_show = 0.0
        self._ui_key = None; self._ui_surf = None; self._ui_tex = None
        self.bar_on = not prefs().get("bar_hidden")     # "Ẩn thanh" (F10): thanh công cụ thu thành dải mỏng bên phải, bấm dải để hiện lại
        self.full = False; self.fit = None; self.geo = {}  # fit = (rộng, cao) hình lúc chỉnh cỡ cửa sổ lần trước · geo = cỡ hình đã dùng cho từng hướng
        self.notice = None; self.notice_rect = None       # (chữ, hết hạn lúc, việc khi bấm vào) — thông báo nhỏ trên hình
        self.cp = None; self.gen = 0                      # cp = cổng công cụ máy (xoay, chụp màn…) · gen: tải lại hình thì bỏ sự kiện của luồng cũ
        # 16/11: gợi ý của máy chủ khi báo lỗi (fix = "reboot" → cho khởi động lại máy · boot = 1 → máy đang được bật, tự thử lại)
        self.err_x = {}; self.fix_arm = 0.0; self.fixing = False; self.auto_at = 0.0; self.auto_n = 0
        self.weak = False; self.stall = False; self.slow = False      # mạng yếu (máy chủ đã giảm nét) · đang đứng hình · chờ máy chủ lâu
        self.sy = None                                    # 18/11b: 🔗 đồng bộ thao tác với các máy đang mở cùng trong app (SyLink)
        # Dải vuốt chuyển máy ở mép TRÁI (giống web PR #157)
        self.swr_on = prefs().get("swr_on", True) is not False
        self.keep_on = prefs().get("keep_alive", True) is not False   # 04/12d: giữ kết nối máy vừa rời 5 phút (mặc định BẬT)
        self.parked = {}; self._park_lock = threading.Lock(); self._park_sweep_t = 0.0
        self._wel_fps = 0; self._last_wh = (0, 0); self._wor_last = None; self._prefs_mt = self._prefs_mtime()
        self.swr_raw = None; self.swr_list = []; self.dock_open = set()
        self.swr_drag = None; self.swr_pick = False; self.swr_pick_rects = []; self.swr_pick_box = None; self.swr_pick_close = None; self.swr_pick_keep = None
        self.swr_confirm = None; self.swr_snap_anim = None
        self.swr_last_go = 0.0; self.swr_wheel_t = 0.0; self.swr_list_t = 0.0; self.swr_loading = False
        self.swr_alt_pg = set()
        # 05/12c · H: âm thanh Opus từ máy (âm lượng 0–100% + tắt tiếng, lưu trong prefs)
        self.audio_on = prefs().get("audio_on", True) is not False
        self.audio_vol = max(0, min(100, int(num(prefs().get("audio_vol", 80)))))
        self.audio_off = ""; self.audio_pop = False; self._aud_drag = False
        self._aud_pop_rect = self._aud_sl_rect = self._aud_mut_rect = None
        self.aud = None if self.pc else AudioPlayer(volume=self.audio_vol, muted=not self.audio_on)
        # 06/12a: ĐƯỜNG UDP (WebRTC) song song với TCP — chỉ cửa sổ điều khiển điện thoại (không máy PC)
        self.rtc = None
        if not self.pc:
            try:
                import rtclink
                if rtclink.available():
                    self.rtc = rtclink.RtcLink(
                        on_frame=self._on_rtc_frame,
                        on_fallback=self._on_rtc_fallback,
                        on_state=self._on_rtc_state,
                        log_fn=log,
                        can_fn=lambda: not self.pc and not self._rtc_disabled_why(),
                    )
            except Exception as e:
                log("rtc init:", e); self.rtc = None
        try:
            import pcmacro; self.macro = pcmacro.MacroController(self, DATA)
        except Exception: self.macro = None

    def _rtc_disabled_why(self):
        """06/12b: lý do đường UDP bị tắt (CB_RTC=0 · settings.json rtc:false / rtc_remote:false · thiếu aiortc); rỗng = đang bật."""
        if self.pc: return ""
        try:
            import rtclink
            return rtclink.disabled_reason(prefs())
        except Exception:
            return "thiếu thư viện aiortc"

    def _stats_adm(self):
        """06/12i: phiên admin? Máy chủ (bluestream 28/11a) chỉ gửi trường "ctl" trong số liệu cho phiên đã qua is_admin() (có mã 2 bước)
           → bảng Thông số đầy đủ. Khách: chỉ khung/s · Mbps · trễ mạng."""
        d = self.stats
        return isinstance(d, dict) and d.get("ctl") is not None

    def _rtc_info_line(self):
        """06/12a: dòng trạng thái đường UDP trong bảng Thông số."""
        if self.pc: return ""
        lang = "en" if LANG == "en" else "vi"
        why = self._rtc_disabled_why()
        if why:
            if lang == "en":
                en_why = {"thiếu thư viện aiortc": "aiortc not installed",
                          "tắt bằng CB_RTC=0": "disabled via CB_RTC=0",
                          "đã tắt trong cài đặt": "disabled in settings",
                          "tắt từ xa (pc.json)": "disabled remotely"}.get(why, why)
                return f"UDP path: off — {en_why}"
            return f"Đường UDP: tắt — {why}"
        if self.rtc is not None:
            return self.rtc.status_line("", lang=lang)
        return "UDP path: off" if lang == "en" else "Đường UDP: tắt"

    def _ping_ui(self):
        """06/12h: số "trễ mạng" hiện cho khách. Hình + chạm đang đi UDP → độ trễ THẬT của đường UDP (RTT cặp ICE), không phải ping TCP
           (4G/5G: nhà mạng hay giữ gói TCP nhỏ → ping TCP 200–300 ms trong khi UDP 40 ms — khách tưởng lag). Như web (trễ mạng … (UDP))."""
        try:
            r = self.rtc
            if r is not None and r.is_on and r.rtt is not None: return int(r.rtt)
        except Exception:
            pass
        return self.ping

    # ---------- mạng ----------
    def connect(self):
        import brstream
        g0 = self.gen                                    # trong lúc hỏi máy chủ mà khách bấm F5 → lượt nối này bỏ (lượt mới lo)
        ep = self.auth.rpc("pc_endpoint" if self.pc else "cloudphone_endpoint", {"p_id": self.pid}) or {}
        if g0 != self.gen: return
        self.name = ep.get("name") or self.name
        if self.pc:                                      # máy PC: chưa nối tới máy chủ phát hình (đang tắt / khởi động / cài Windows) → tự hỏi lại sau 10 giây
            if not ep.get("online"):
                self.state = ("connecting", L("Máy PC chưa sẵn sàng (đang tắt, khởi động hoặc cài Windows) — tự thử lại…",
                                              "The PC isn't ready yet (off, starting or installing Windows) — retrying…")); self._post()
                def later(g1=self.gen):
                    time.sleep(10)
                    if g1 == self.gen and self.cli is None: self._connect_bg()
                threading.Thread(target=later, daemon=True).start()
                return
        elif ep.get("status") and ep.get("status") != "active":
            raise ApiError(0, "Máy chưa chạy (đang tạo, tạm dừng hoặc đã hết hạn).")
        if self.cp is None and not self.pc: self.cp = CpClient(self.auth, self.pid); self.cp.ep = ep
        if self.real is None and not self.pc:            # 28/11 · SQL v70: nhận biết máy THẬT (cột real_device)
            try: self.real = bool(((self.auth.rest(f"cloud_phones?id=eq.{self.pid}&select=real_device") or [{}])[0] or {}).get("real_device"))
            except Exception: self.real = None        # web chưa chạy SQL v70 (chưa có cột) / lỗi mạng → như ĐT đám mây, lần nối sau hỏi lại
        pref = prefs().get("path_" + str(ep.get("node")))
        self.gen += 1; g = self.gen
        use_rtc = (not self.pc) and (not self._rtc_disabled_why())
        cli = brstream.StreamClient(ep, lambda force=False: self.auth.token(force), self.pid,
                                    lambda k, d, g=g: self.on_event(k, d) if g == self.gen else None, q=self.q, client="pc", fpsx=(self.fpsx or None) if self.pc else None,
                                    fps=None if self.pc else disp_hz(),      # 06/12j: xem điện thoại → xin số khung = màn hình PC (60 / 90 / 120)
                                    prefer=tuple(pref) if pref else None, kind="pc" if self.pc else "phone", audio=not self.pc, rtc=use_rtc)
        self.node = ep.get("node")
        if self.rtc is not None: self.rtc.stop(send_off=False, clear_want=True)
        old, self.cli = self.cli, cli                    # luôn chỉ 1 luồng hình: luồng cũ (nếu có) đóng hẳn, không chạy ngầm đá phiên mới
        if old is not None and old is not cli: threading.Thread(target=old.close, daemon=True).start()
        cli.start()

    def _cp(self):
        if self.cp is None: self.cp = CpClient(self.auth, self.pid)
        return self.cp

    def on_event(self, k, d):
        if k == "video":
            if self.rtc is not None and self.rtc.is_on: return      # 06/12a: hình đang đi UDP → bỏ khung TCP còn trên đường
            self._decode(*d)
        elif k == "rtc":
            if self.rtc is not None and isinstance(d, dict): self.rtc.on_msg(d)
        elif k == "welcome":
            self.name = d.get("name") or self.name; self._reset_decoder(); self._post()
            if self.docked and self.dock is not None: self.dock.send("title", name=self.name)
            if isinstance(d, dict):                        # 04/12d: nhớ fps + cỡ hình + hướng máy cho lưới Xem tất cả & phiên đậu nền
                if d.get("fps"):
                    try: self._wel_fps = int(d["fps"])
                    except (TypeError, ValueError): pass
                if d.get("w") and d.get("h"):
                    try:
                        w, h = int(d["w"]), int(d["h"]); self._last_wh = (w, h)
                        if not self.pc: self._save_wor(w, h)
                    except (TypeError, ValueError): pass
                if self.rtc is not None and self.cli is not None:  # 06/12a: máy chủ có đường UDP → mở song song, đủ 3 khung mới chuyển
                    self.rtc.start(self.cli, want=bool(d.get("rtc")))
        elif k == "size":
            self._reset_decoder(); self._post()        # máy xoay / đổi cỡ: cửa sổ tự xoay theo khi có khung hình mới (run)
            if isinstance(d, dict) and d.get("w") and d.get("h"):     # 04/12d: lưu hướng mới vào wor_<pid>
                try:
                    w, h = int(d["w"]), int(d["h"]); self._last_wh = (w, h)
                    if not self.pc: self._save_wor(w, h)
                except (TypeError, ValueError): pass
        elif k == "clip":
            clip_put(d)
            if d:
                pv = d.replace("\r", " ").replace("\n", " ").strip()
                self._say("📋 " + L("Đã copy từ máy ra máy tính: ", "Copied from phone: ") + (pv[:50] + "…" if len(pv) > 50 else pv), 3.5)
        elif k == "audio_info":
            if isinstance(d, dict) and d.get("off"):
                self.audio_off = str(d.get("off"))
                if self.aud is not None: self.aud.configure(d)
            else:
                self.audio_off = ""
                if self.aud is not None: self.aud.configure(d)
                if not self.audio_on and self.cli is not None: self.cli.audio_ctl(False)
            self._post()
        elif k == "audio":
            if self.audio_on and self.aud is not None and isinstance(d, tuple) and len(d) == 2:
                self.aud.feed(d[0], d[1])
        elif k == "stats":
            if self.rtc is not None and isinstance(d, dict): self.rtc.note_server_stats(d)
            w = bool(d.get("weak")) if isinstance(d, dict) else False        # 16/11: máy chủ đang phải giảm nét vì mạng của khách yếu
            if w and not self.weak: self._say("📶 Mạng yếu — đã giảm nét cho hình mượt.", 6)
            g = bool(d.get("gfx")) if isinstance(d, dict) else False         # 28/11b: màn THẬT của máy đang bị vẽ hỏng (rác màu) → nhắc + bấm để khởi động lại
            if g and not getattr(self, "gfx_on", False):
                self._say("⚠ Màn hình máy đang lỗi hiển thị (hình nhiễu màu). Bấm vào đây để khởi động lại máy là hết — 1–2 phút, dữ liệu giữ nguyên.",
                          30, self._gfx_click)
            self.gfx_on = g
            self.weak = w; self.stats = d; self._post()
        elif k == "ping": self.ping = d
        elif k == "state":
            if d[0] == "closed" and self.state[0] in ("kicked", "error"): return      # giữ thông báo lỗi / "mở ở nơi khác"
            self.state = d
            x = d[3] if d[0] == "error" and len(d) > 3 and isinstance(d[3], dict) else {}
            if d[0] == "error" and not x and "Khởi động lại máy" in str(d[1]): x = {"fix": "reboot"}      # brstream bản cũ không chuyển gợi ý → đọc theo câu
            self.err_x = x
            if d[0] == "error" and x.get("boot") and self.auto_n < 40:       # máy đang được bật lại → tự thử lại sau 6 giây (tối đa ~4 phút)
                self.auto_n += 1; self.auto_at = time.time() + 6
            if d[0] == "connected":
                self.auto_n = 0; self.auto_at = 0.0
                self.path = d[1]
                if self.cli and self.cli.prefer: prefs({"path_" + str(self.node): list(self.cli.prefer)})
                if not getattr(self, "_upd_tried", False):             # có bản app mới → nhắc ngay trong cửa sổ máy
                    self._upd_tried = True; threading.Thread(target=self._upd_note, daemon=True).start()
                if not getattr(self, "_blue_tried", False):            # 💎 nhiệm vụ "mở máy đám mây" (SQL v27) — mỗi ngày 1 lần
                    self._blue_tried = True
                    threading.Thread(target=blue_play_task, args=(self.auth, lambda t: self._say(t, 5.0)), daemon=True).start()
                self._swr_refresh_bg(force=not bool(self.swr_list_t))
            if d[0] in ("reconnecting", "connecting"):
                self.need_key = True
                if self.rtc is not None: self.rtc.stop(send_off=False, clear_want=True)
            if d[0] in ("kicked", "error", "closed") and self.rtc is not None:
                self.rtc.stop(send_off=False, clear_want=True)
            if d[0] == "kicked": self.kicked = True
            if self.docked and self.dock is not None: self.dock.send("state", st=d[0], text=str(d[1])[:120])
            self._post()

    # ---------- giải mã ----------
    def _reset_decoder(self):
        import av
        ctx = av.CodecContext.create("h264", "r")
        try: ctx.thread_count = 1
        except Exception: pass
        try: ctx.thread_type = "SLICE"
        except Exception: pass
        try: ctx.options = {"flags": "+low_delay", "flags2": "+fast"}
        except Exception: pass
        self.dec = ctx; self.need_key = True

    def _decode(self, flags, pts, data):
        import av
        if self.dec is None: self._reset_decoder()
        if self.need_key and not (flags & 1): return self._ask_key()
        try:
            frames = self.dec.decode(av.Packet(data))
        except Exception as e:
            self.dec_errors += 1; log("decode:", e); self._reset_decoder(); return self._ask_key()
        self.need_key = False
        for fr in frames:
            self._push_frame(fr)

    def _push_frame(self, fr):
        """06/12a: đưa khung hình đã giải mã (từ TCP hoặc UDP) vào đúng ô khung mới nhất của cửa sổ."""
        arr = fr.to_ndarray(format="rgb24")
        with self.lock: self.frame = arr; self.vw, self.vh = fr.width, fr.height
        self._last_wh = (fr.width, fr.height)
        if not self.pc: self._save_wor(fr.width, fr.height)
        self.fps_n += 1
        self._post(new_frame=True)

    def _on_rtc_frame(self, fr):
        if self.state[0] in ("connecting", "reconnecting") and self.cli is not None:
            self.state = ("connected", self.cli.path or self.path)
        self._push_frame(fr)

    def _on_rtc_fallback(self):
        """06/12a: đường UDP rơi về TCP → đặt lại bộ giải mã TCP, đánh dấu cần khung khoá và xin C_KEYFRAME."""
        try: self._reset_decoder()
        except Exception: self.dec = None
        self.need_key = True; self.last_kf_req = 0
        self._ask_key(); self._post()

    def _on_rtc_state(self):
        if self.rtc is not None and self.rtc.is_on:
            self.need_key = True
        self._post()

    def _ask_key(self):
        if time.time() - self.last_kf_req > 1.0 and self.cli:
            self.last_kf_req = time.time(); self.cli.keyframe()

    def _post(self, new_frame=False):
        try:
            import pygame
            pygame.event.post(pygame.event.Event(self.EV_FRAME if new_frame else self.EV_UI))
        except Exception: pass

    # ---------- vòng chính ----------
    def run(self):
        import pygame
        try: pygame.mixer.pre_init(48000, -16, 2, 1024)                    # 05/12c · H: bộ trộn tiếng 48 kHz stereo (Opus) — đặt TRƯỚC pygame.init()
        except Exception: pass
        pygame.init()
        self.EV_FRAME = pygame.event.custom_type(); self.EV_UI = pygame.event.custom_type()
        try: pygame.scrap.init()
        except Exception: pass
        self.font = pg_font(pygame, 15); self.font_s = pg_font(pygame, 12); self.font_b = pg_font(pygame, 18, bold=True)   # 12/12a (#107): Be Vietnam Pro đi kèm app (thiếu → Segoe UI)
        sw, sh = (pygame.display.get_desktop_sizes() or [(1280, 800)])[0]
        vh = int(sh * 0.82); vw = int(vh * 9 / 16)
        self.gpu = False
        t0 = f"CloudBlue {self.pid} {os.getpid()}" if self.dock is not None else "CloudBlue"      # tên riêng để tìm đúng cửa sổ này khi gắn vào app
        icon = None                                                # 21.11k: logo CloudBlue trên thanh tiêu đề + thanh tác vụ (thay icon rắn mặc định của pygame)
        try:
            ico = app_icon_path()                                  # 07/12: logo Noel khi web bật công tắc Noel
            if os.path.isfile(ico): icon = pygame.image.load(ico); pygame.display.set_icon(icon)
        except Exception as e: log("icon:", e)
        try:
            from pygame._sdl2.video import Window, Renderer, Texture
            self.Texture = Texture
            self.win = Window(t0, size=(vw + self._bw() + self._sw(), vh), resizable=True, hidden=self.dock is not None)
            if icon is not None:
                try: self.win.set_icon(icon)
                except Exception as e: log("icon:", e)
            self.ren = Renderer(self.win, vsync=False, accelerated=1)
            self.gpu = True
        except Exception as e:
            log("GPU renderer không dùng được, dùng CPU:", e)
            self.screen = pygame.display.set_mode((vw + self._bw() + self._sw(), vh), pygame.RESIZABLE)
        if self.dock is not None: self._dock_start(t0)
        pygame.key.start_text_input()
        threading.Thread(target=self._connect_bg, daemon=True).start()
        clock = pygame.time.Clock(); running = True; dirty = True
        while running:
            evs = [pygame.event.wait(16 if self.swr_snap_anim is not None else 250)] + pygame.event.get()   # app-3.21: đang trượt hình về chỗ cũ → vẽ ~60 khung/giây cho mượt
            for e in evs:
                if e.type in (pygame.QUIT, getattr(pygame, "WINDOWCLOSE", -1)): running = False
                elif e.type == self.EV_FRAME: dirty = True
                elif e.type == self.EV_UI: dirty = True
                elif e.type in (getattr(pygame, "WINDOWRESIZED", -1), getattr(pygame, "VIDEORESIZE", -1), getattr(pygame, "WINDOWEXPOSED", -1)): dirty = True
                else:
                    dirty |= self._input(e, pygame)
            if self.vw and not self.docked and self._need_fit(): self._fit_window(pygame); dirty = True
            if self.docked and self.dock is not None:              # 17/11d: theo cỡ ô bên phải · lệnh của app (tách ra / đóng / nhận bàn phím)
                r = self._dock_sync()
                if r == "quit": running = False
                elif r: dirty = True
            n = self.notice                                   # thông báo do luồng khác đặt / xoá → đọc 1 lần
            if n and time.time() >= n[1]: self.notice = None; dirty = True
            if self.swr_snap_anim is not None: dirty = True
            dirty |= self._watch()
            if dirty: self._draw(pygame); dirty = False
            clock.tick(500)
        if self.docked and self.dock is not None: self.dock.send("bye")
        if self.sy is not None:
            try: self.sy.close()
            except Exception: pass
        if self.aud is not None:
            try: self.aud.close()
            except Exception: pass
        if self.rtc is not None:
            try: self.rtc.shutdown(send_off=False)
            except Exception: pass
        self._park_close_all()                             # 04/12d: thoát cửa sổ → gửi BYE đóng hết phiên đậu nền
        if self.cli: self.cli.close()
        pygame.quit()

    def _dock_sync(self):
        """Mỗi vòng (đang gắn trong app): theo cỡ ô · lệnh của app · báo app cỡ hình khi máy xoay (17/11e: app chia lại lưới nhiều máy).
           Trả "quit" = thoát (app đã đóng / bảo đóng máy) · True = cần vẽ lại · False = không có gì."""
        dirty = False
        for c in self.dock.sync():
            k = c.get("cmd")
            if k in ("gone", "close"): return "quit"
            elif k == "left": self.docked = False; self.fit = None; self.dock_open = set(); self._swr_apply_filter(); dirty = True; self._sync_set({})
            elif k == "undock": self._undock(c); self.dock_open = set(); self._swr_apply_filter(); dirty = True; self._sync_set({})
            elif k == "sync": self._sync_set(c); dirty = True      # 18/11b: app bật / tắt 🔗 đồng bộ, hoặc nhóm máy đang mở vừa đổi
            elif k == "open":
                self.dock_open = {str(x).strip().lower() for x in (c.get("pids") or ()) if x}
                self._swr_apply_filter(); dirty = True
            elif k == "focus": self.dock.focus()
            elif k == "full": self.full = bool(c.get("on"))          # 17/11e: app thôi toàn màn cho máy này (máy khác vừa xin / ô đóng)
            elif k == "tool": dirty |= self._tool_ipc(c)             # 12/12a (#108): bấm công cụ ở Ngăn kéo Công cụ của app
        if self.docked and self.dock is not None and self.vw and (self.vw, self.vh) != getattr(self, "_ar_sent", None):
            self._ar_sent = (self.vw, self.vh); self.dock.send("size", w=self.vw, h=self.vh)
        now = time.time()
        if self.docked and self.dock is not None and self.state[0] == "connected" and now - getattr(self, "_vt_st", 0.0) >= 1.0:
            self._vt_st = now                                    # 12/12a (#108): 1 giây / lần → thanh thông tin trên ô máy của app (KHÔNG gửi đường đi / UDP)
            st = self.stats if isinstance(self.stats, dict) else {}
            self.dock.send("stats", t="stats", fps=round(self.fps_show if now - self.fps_t < 2.5 else 0.0, 1),
                           mbps=round(num(st.get("kbps")) / 1000.0, 2), ping=int(num(self._ping_ui())))
        return dirty

    def _tool_ipc(self, c):
        """12/12a (#108): app bấm 1 công cụ ở Ngăn kéo Công cụ (tin {"cmd": "tool", "t": "tool", "k": …}) → làm y như bấm nút đó trên thanh
           công cụ của cửa sổ này. Chỉ nhận khoá có trên thanh của đúng loại máy (TOOLS · REAL_TOOLS · PC_TOOLS) + reload (F5) · mute · keep."""
        k = str(c.get("k") or "")
        ok = {t[0] for t in (PC_TOOLS if self.pc else REAL_TOOLS if self.real else TOOLS)} - {"tools"}
        try:
            import pygame
            if k == "reload": self._reload()
            elif k == "mute" and not self.pc: self._audio_toggle()
            elif k == "keep" and not self.pc: self._toggle_keep()
            elif k in ok: self._tool(k, pygame)
            else: return False
        except Exception:
            log("tool ipc:", traceback.format_exc()); return False
        return True

    def _cx(self):
        """Luồng hình để gửi thao tác của khách. Đang 🔗 đồng bộ → kèm ghi vào sổ cho các máy bạn làm theo (18/11b)."""
        c = self.cli; s = self.sy
        if c is None or s is None or not s.on: return c
        return _SyTee(c, s, lambda: self._say(L("Chữ dán dài quá — chỉ dán vào máy này, các máy khác không nhận.", "That text is too long to mirror — pasted into this phone only."), 5))

    def _sync_set(self, c):
        """🔗 Đồng bộ (18/11b): app bật / tắt, hoặc báo lại các máy bạn (mã phiên) khi có máy mở thêm / đóng bớt. Tách khỏi app → tắt."""
        d = self.dock; sy = self.sy
        on = bool(c.get("on")) and self.docked and d is not None
        was = bool(sy is not None and sy.on)
        if sy is None and not on: return
        try:
            if sy is None: sy = self.sy = SyLink(d.ipc, d.tok, lambda: self.cli, pc=self.pc)
            now = sy.set(on, c.get("peers") or ())
        except Exception:
            log("sync:", traceback.format_exc())
            if on: self._say(L("Máy này chưa đồng bộ được — vẫn điều khiển riêng như thường.", "Sync isn't available for this phone — it still works on its own."), 6)
            return
        if now and not was: self._say(L("Đồng bộ BẬT — thao tác ở 1 máy, các máy khác làm theo.", "Sync ON — the other phones follow what you do."), 4)
        elif was and not now: self._say(L("Đã tắt đồng bộ.", "Sync off."), 3)

    def _dock_start(self, title):
        """Gắn cửa sổ máy vào ô bên phải của app; không gắn được → hiện cửa sổ riêng như cũ + báo app thu ô lại."""
        ok = False
        if self.gpu:
            try: ok = self.dock.attach(title)
            except Exception: log("dock:", traceback.format_exc())
        self.docked = ok
        if not ok:
            try: self.dock.send("undocked")
            except Exception: pass
            self.dock = None
        if self.gpu:
            try:
                self.win.show()
                if not ok: self.win.title = "CloudBlue"
            except Exception as e: log("dock show:", e)
        if ok: self.dock.focus()

    def _undock(self, c):
        """App bấm ⧉ Cửa sổ riêng: tách khỏi ô bên phải → cửa sổ riêng bình thường (tự chỉnh cỡ theo hình)."""
        try: x, y, w, h = (int(c.get(k, d)) for k, d in (("x", 80), ("y", 60), ("w", 480), ("h", 860)))
        except Exception: x, y, w, h = 80, 60, 480, 860
        try: self.dock.detach(x, y, w, h)
        except Exception: log("undock:", traceback.format_exc())
        self.docked = False; self.full = False; self.fit = None
        try: self.win.title = f"{self.name} — CloudBlue"
        except Exception: pass

    def _watch(self):
        """16/11 · gọi ~4 lần / giây: tự thử lại khi máy đang được bật · báo đứng hình vì mạng chậm · nói rõ khi chờ máy chủ lâu. Trả True nếu cần vẽ lại."""
        now = time.time(); ch = False; c = self.cli; st = self.state[0]
        if self.auto_at and now >= self.auto_at:
            self.auto_at = 0.0
            if st == "error" and not self.fixing: self._retry(); ch = True
        rx = getattr(c, "last_rx", 0) if c is not None else 0
        if st == "connected" and rx:
            q = now - rx
            if q > 2.5 and not self.stall: self.stall = True; self._say("⏳ Mạng chậm — đang chờ hình…", 6)
            elif q < 1.0 and self.stall:
                self.stall = False; n = self.notice
                if n and str(n[0]).startswith("⏳"): self.notice = None; ch = True
        else: self.stall = False
        ht = getattr(c, "hello_t", 0) if c is not None else 0
        slow = bool(st in ("connecting", "reconnecting") and not self.fixing and ht and now - ht > 8 and rx and now - rx < 5)
        if slow != self.slow: self.slow = slow; ch = True
        if self.swr_list_t and now - self.swr_list_t >= 60.0:
            self._swr_refresh_bg()
        mnow = time.monotonic()                            # 04/12d: quét đóng phiên đậu nền quá 5 phút mỗi 15 giây + đọc lại cài đặt nếu vừa đổi ở Giao diện
        if mnow - self._park_sweep_t >= KEEP_SWEEP:
            self._park_sweep_t = mnow
            mt = self._prefs_mtime()
            if mt and mt != self._prefs_mt:
                self._prefs_mt = mt
                nk = prefs().get("keep_alive", True) is not False
                if nk != self.keep_on:
                    self.keep_on = nk; ch = True
                    if not nk: self._park_close_all()
                if self.rtc is not None and self._rtc_disabled_why():      # 06/12b: công tắc tắt UDP từ xa/cài đặt vừa cập nhật → về TCP ngay
                    was_on = self.rtc.is_on
                    self.rtc.stop(send_off=True, why="tắt từ xa", clear_want=True)
                    if was_on: self._on_rtc_fallback()
                    ch = True
            if self.parked: self._park_sweep(mnow)
        return ch

    def _fix_click(self):
        """Lỗi có gợi ý "Khởi động lại máy": bấm / phím K lần 1 = hỏi lại (8 giây), lần 2 = làm (cửa sổ máy không có hộp hỏi)."""
        if self.fixing: return
        if time.time() < self.fix_arm: self.fix_arm = 0.0; return self._fix_reboot()
        self.fix_arm = time.time() + 8
        self._say("Bấm lần nữa (hoặc phím K) để KHỞI ĐỘNG LẠI máy — khoảng 1–2 phút. App đang mở trong máy sẽ tắt, dữ liệu vẫn giữ nguyên.", 8)

    def _gfx_click(self):
        """28/11b: bấm vào lời nhắc "màn hình lỗi hiển thị" → hỏi lại 1 lần (bấm vào lời nhắc lần nữa mới làm — cửa sổ máy không có hộp hỏi)."""
        if self.fixing: return
        self._say("Bấm vào đây lần nữa để KHỞI ĐỘNG LẠI máy — khoảng 1–2 phút. App đang mở trong máy sẽ tắt, dữ liệu vẫn giữ nguyên.", 10, self._fix_reboot)

    def _fix_reboot(self):
        """Khởi động lại máy rồi CHỜ máy chủ làm xong mới nối lại (không nối trong lúc máy đang tắt / bật)."""
        if self.fixing: return
        self.fixing = True; self.notice = None; self.auto_at = 0.0; self.err_x = {}
        if self.rtc is not None: self.rtc.stop(send_off=False, clear_want=True)
        old, self.cli = self.cli, None; self.gen += 1
        self._park_drop(self.pid)                          # 04/12d: khởi động lại → bỏ cả phiên đậu nền (nếu có)
        if old: threading.Thread(target=old.close, daemon=True).start()
        self.kicked = False; self.state = ("connecting", "Đang khởi động lại máy… (1–2 phút)"); self.need_key = True; self._post()
        def job():
            try:
                cp = self._cp(); j = cp.json("POST", "reboot", {}, timeout=60)
                def prog(m): self.state = ("connecting", str(m)); self._post()
                if j.get("job"): cp.wait_job(j["job"], prog, limit=420)
                else: time.sleep(45)
            except Exception as e:
                log("fix reboot:", e)
                self.fixing = False
                self.state = ("error", "Chưa khởi động lại được: " + (str(e) or "lỗi") + " Bấm R để thử lại; vẫn lỗi thì báo hỗ trợ kèm tên máy."); self._post(); return
            self.fixing = False
            self.state = ("connecting", "Máy đã khởi động lại — đang kết nối…"); self._post()
            self._connect_bg()
        threading.Thread(target=job, daemon=True).start()

    def _connect_bg(self):
        try: self.connect()
        except Exception as e:
            self.state = ("error", str(e)); log("connect:", traceback.format_exc()); self._post()
            if must_update() and not getattr(self, "_outdated_seen", False):
                self._outdated_seen = True; threading.Thread(target=self._outdated, daemon=True).start()

    # ---------- cập nhật app ngay trong cửa sổ máy ----------
    def _outdated(self):
        """Máy chủ báo app đã cũ: có bản mới trên web → tự mở trình cập nhật (tải, thay bản, mở lại ĐÚNG máy này).
           Nhiều cửa sổ máy cùng báo / vừa tự cập nhật trong 10 phút → chỉ hiện nút (khỏi mở trình cập nhật lặp)."""
        info = fetch_update_info(force=True)
        if not info:
            self.upd_hint = "Chưa có bản mới trên trang tải — báo shop giúp nhé."; self._post(); return
        self.upd_info = info
        if update_claim(): self._open_updater()
        else: self.upd_hint = f"Bấm phím U hoặc bấm vào đây để cập nhật lên bản {info.get('version') or 'mới'}."; self._post()

    def _open_updater(self):
        """Mở trình cập nhật (danh sách máy ở chế độ cập nhật): tải + thay bản mới → tự mở lại máy này."""
        try: spawn_viewer(self.pid, "--update")
        except Exception as e:
            log("update: không mở được trình cập nhật:", repr(e))
            self.upd_hint = "Không mở được trình cập nhật — mở app CloudBlue PC rồi bấm Cập nhật."; self._post(); return
        self.upd_hint = "Đang cập nhật — app tự tải bản mới, đóng cửa sổ này rồi mở lại máy (khoảng 1 phút)."
        self._say("Đang mở trình cập nhật…", 4.0)

    def _upd_note(self):
        """Đang dùng máy mà web có bản app mới → nhắc 1 dòng (bấm vào để cập nhật) — mỗi bản nhắc tối đa 12 giờ / lần."""
        if not FROZEN: return
        info = fetch_update_info()
        if self.rtc is not None and self._rtc_disabled_why():              # 06/12b: pc.json vừa báo tắt đường UDP → về TCP ngay
            was_on = self.rtc.is_on
            self.rtc.stop(send_off=True, why="tắt từ xa", clear_want=True)
            if was_on: self._on_rtc_fallback()
        if not info or must_update(): return
        v = str(info.get("version") or ""); seen = prefs().get("upd_note") or {}
        if seen.get("v") == v and time.time() - num(seen.get("t")) < 43200: return
        prefs({"upd_note": {"v": v, "t": time.time()}})
        self._say(f"Có bản app mới {v} — bấm vào đây để cập nhật (app tự tải, máy này tự mở lại).", 15.0, self._open_updater)

    def _need_fit(self):
        """Chưa chỉnh cỡ lần nào, hoặc hình đổi tỉ lệ (máy XOAY dọc ↔ ngang: bấm Xoay, mở game / bản clone cần màn ngang…)."""
        if self.fit is None: return True
        if self.full or not self.vh or not self.fit[1]: return False      # toàn màn hình: hình tự vừa; thoát toàn màn mới chỉnh cửa sổ
        a0, a1 = self.fit[0] / self.fit[1], self.vw / self.vh
        return abs(a0 - a1) > 0.03 * a1

    def _fit_window(self, pygame):
        """Chỉnh cỡ cửa sổ theo hình máy. Lần đầu: to gần hết màn hình. Máy xoay dọc ↔ ngang: cửa sổ XOAY THEO, giữ độ to của hình
           (không phải tự kéo lại cửa sổ, không phải nghiêng đầu); xoay về hướng cũ → trả đúng cỡ khách đã kéo cho hướng đó."""
        vw, vh = self.vw, self.vh
        if not vw or not vh: return
        prev, self.fit = self.fit, (vw, vh)
        try:
            bw = self._bw() + self._sw()
            if self.gpu: (x, y), (W, H) = self.win.position, self.win.size
            else: (x, y), (W, H) = (0, 0), self.screen.get_size()
            cur = (x, y, W, H)
            if prev:                                            # nhớ cỡ hình của hướng cũ (khách có thể đã kéo cửa sổ)
                sc = min(max(1, W - bw) / prev[0], max(1, H) / prev[1])
                self.geo[orient(prev)] = (int(prev[0] * sc), int(prev[1] * sc))
            area = work_area(x + W // 2, y + H // 2) if (self.gpu and prev) else work_area()
            nx, ny, nW, nH = fit_geometry(vw, vh, area, bw, cur if prev else None, prev, self.geo.get(orient((vw, vh))))
            title = f"{self.name} — CloudBlue"
            if self.gpu:
                self.win.size = (nW, nH); self.win.position = (nx, ny); self.win.title = title
            else:
                self.screen = pygame.display.set_mode((nW, nH), pygame.RESIZABLE); pygame.display.set_caption(title)
        except Exception as e: log("fit:", e)

    def _bw(self): return BAR if self.bar_on else BAR_MIN

    def _sw(self):
        return SWR_W if (self.swr_on and len(self.swr_list) >= 2) else 0

    def _size(self):
        if self.gpu: return self.win.size
        return self.screen.get_size()

    def _video_rect(self):
        W, H = self._size(); sw = self._sw(); aw = max(1, W - self._bw() - sw)
        if not self.vw: return (sw, 0, aw, H)
        sc = min(aw / self.vw, H / self.vh); w, h = int(self.vw * sc), int(self.vh * sc)
        return (sw + (aw - w) // 2, (H - h) // 2, w, h)

    # ---------- vẽ ----------
    def _draw(self, pygame):
        W, H = self._size()
        with self.lock: arr = self.frame
        surf_v = pygame.image.frombuffer(arr if arr.flags["C_CONTIGUOUS"] else arr.tobytes(), (arr.shape[1], arr.shape[0]), "RGB") if arr is not None else None
        cur_swr = self._swr_cur_idx()
        swr_key = (self._sw(), len(self.swr_list), cur_swr, swr_next_name(self.swr_list, cur_swr),
                   self.swr_drag is not None,
                   bool(self.swr_drag and self.swr_drag.get("moved")),
                   int(round(self.swr_drag["dy"] / 4)) if (self.swr_drag and self.swr_drag.get("moved")) else 0,
                   self.swr_pick, bool(self.swr_confirm), self.swr_on, self.keep_on)
        key = (W, H, self.hover, self.q, tuple(self.state[:2]), self.show_info, surf_v is not None,
               int(self.fps_show) if self.show_info else 0, self.stats.get("kbps") if self.show_info else 0, self._ping_ui() if self.show_info else 0, self.path,
               self.bar_on, (self.notice or ("",))[0], self.slow, self.err_x.get("fix"), self.err_x.get("boot"), self.weak if self.show_info else 0,
               (round(self._info_pos[0], 3), round(self._info_pos[1], 3)) if self.show_info else None, self.macro.ui_key() if self.macro else None, swr_key,
               self.audio_on, self.audio_vol, self.audio_pop, self.audio_off,
               self._rtc_info_line() if self.show_info else "")
        if key != self._ui_key:                          # lớp nút / chữ chỉ vẽ lại khi có thay đổi (đỡ tốn CPU mỗi khung)
            ui = pygame.Surface((W, H), pygame.SRCALPHA); ui.fill((0, 0, 0, 0))
            self._draw_bar(pygame, ui, W, H)
            self._draw_overlay(pygame, ui, W, H, surf_v is not None)
            self._draw_swr(pygame, ui, W, H)
            self._ui_surf = ui; self._ui_key = key
            self._ui_tex = self.Texture.from_surface(self.ren, ui) if self.gpu else None
        x, y, w, h = self._video_rect()
        drag_y = 0
        if self.swr_drag and self.swr_drag.get("moved"):
            drag_y = int(round(swr_drag_offset(self.swr_drag["dy"], H)))
        elif self.swr_snap_anim is not None:
            off0, t0 = self.swr_snap_anim
            p = (time.monotonic() - t0) / 0.15
            if p >= 1.0: self.swr_snap_anim = None; drag_y = 0
            else: drag_y = int(round(off0 * (1.0 - p)))
        if self.gpu:
            r = self.ren; r.draw_color = C_BG; r.clear()
            if surf_v is not None: self.Texture.from_surface(r, surf_v).draw(dstrect=(x, y + drag_y, w, h))
            self._ui_tex.draw(dstrect=(0, 0, W, H))
            r.present()
        else:
            s = self.screen; s.fill(C_BG)
            if surf_v is not None: s.blit(pygame.transform.smoothscale(surf_v, (w, h)) if (w, h) != surf_v.get_size() else surf_v, (x, y + drag_y))
            s.blit(self._ui_surf, (0, 0)); pygame.display.flip()
        if time.time() - self.fps_t >= 1:
            self.fps_show = self.fps_n / (time.time() - self.fps_t); self.fps_n = 0; self.fps_t = time.time()

    def _tool_rects(self, W, H):
        if not self.bar_on: return []
        tl = PC_TOOLS if self.pc else REAL_TOOLS if self.real else TOOLS
        n = len(tl); gap = 4 if (H - 16) // n - 6 < 38 else 6
        step = max(22, min(64, (H - (6 if gap == 4 else 16)) // n)); top = max(3 if gap == 4 else 6, (H - step * n) // 2)
        return [(name, label, (W - BAR + 6, top + i * step, BAR - 12, step - gap)) for i, (name, label) in enumerate(tl)]

    def _draw_bar(self, pygame, s, W, H):
        if not self.bar_on:                              # thanh đang ẩn: dải mỏng có mũi tên ‹ — bấm vào để hiện lại
            hot = self.hover == "showbar"; x0 = W - BAR_MIN; cy = H // 2
            pygame.draw.rect(s, ((61, 134, 255, 150) if hot else C_BAR + (235,)), (x0, 0, BAR_MIN, H))
            pygame.draw.polygon(s, C_TXT if hot else C_ICON, [(x0 + 10, cy - 8), (x0 + 4, cy), (x0 + 10, cy + 8)])
            return
        pygame.draw.rect(s, C_BAR + (255,), (W - BAR, 0, BAR, H))
        for name, label, (x, y, w, h) in self._tool_rects(W, H):
            hot = self.hover == name; small = h < 38             # cửa sổ thấp: chỉ còn biểu tượng (bỏ chữ dưới nút)
            if hot: pygame.draw.rect(s, (61, 134, 255, 70), (x, y, w, h), border_radius=10)
            cx, cy = x + w // 2, y + (h // 2 if small else int(h * 0.38)); c = C_HOT if hot else C_ICON
            r = max(6, min(9, h // 3)) if small else max(7, min(11, h // 5))
            if name == "back": pygame.draw.polygon(s, c, [(cx + r, cy - r), (cx - r, cy), (cx + r, cy + r)], 2)
            elif name == "home": pygame.draw.circle(s, c, (cx, cy), r, 2)
            elif name == "recents": pygame.draw.rect(s, c, (cx - r, cy - r, 2 * r, 2 * r), 2, border_radius=3)
            elif name in ("volup", "voldown"):
                pygame.draw.polygon(s, c, [(cx - r, cy - 4), (cx - r // 2, cy - 4), (cx + 1, cy - r), (cx + 1, cy + r), (cx - r // 2, cy + 4), (cx - r, cy + 4)], 2)
                pygame.draw.line(s, c, (cx + 5, cy), (cx + r + 3, cy), 2)
                if name == "volup": pygame.draw.line(s, c, (cx + 5 + (r - 2) // 2, cy - (r - 2) // 2), (cx + 5 + (r - 2) // 2, cy + (r - 2) // 2), 2)
            elif name == "audio":                                  # 05/12c · H: loa âm thanh máy khách (bật/tắt + thanh âm lượng)
                ac = C_HOT if (self.audio_on and not self.audio_off) else C_DIM
                pygame.draw.polygon(s, ac, [(cx - r, cy - 4), (cx - r // 2, cy - 4), (cx + 1, cy - r), (cx + 1, cy + r), (cx - r // 2, cy + 4), (cx - r, cy + 4)], 2)
                if self.audio_on and not self.audio_off:
                    pygame.draw.arc(s, ac, (cx + 1, cy - 6, 7, 12), -1.0, 1.0, 2)
                    pygame.draw.arc(s, ac, (cx + 3, cy - 9, 9, 18), -1.0, 1.0, 2)
                else:
                    pygame.draw.line(s, (255, 90, 90), (cx + 4, cy - 5), (cx + r + 2, cy + 5), 2)
                    pygame.draw.line(s, (255, 90, 90), (cx + r + 2, cy - 5), (cx + 4, cy + 5), 2)
            elif name == "rotate":
                pygame.draw.arc(s, c, (cx - r, cy - r, 2 * r, 2 * r), 0.6, 5.6, 2); pygame.draw.polygon(s, c, [(cx + r - 1, cy - 7), (cx + r + 4, cy - 1), (cx + r - 6, cy - 1)])
            elif name == "paste":
                pygame.draw.rect(s, c, (cx - r + 2, cy - r + 2, 2 * r - 4, 2 * r), 2, border_radius=3); pygame.draw.rect(s, c, (cx - 4, cy - r - 1, 8, 5), 0, border_radius=2)
            elif name == "copy":                                   # 14/12j · #159: sao chép nội dung từ trong máy ra máy tính
                pygame.draw.rect(s, c, (cx - r + 4, cy - r + 4, 2 * r - 6, 2 * r - 6), 2, border_radius=2)
                pygame.draw.rect(s, c, (cx - r + 1, cy - r + 1, 2 * r - 6, 2 * r - 6), 2, border_radius=2)
            elif name == "macro":                                  # 30/11: ⚡ Tự động click (ghi thao tác + canh hình)
                mc_c = (255, 69, 58) if (self.macro and self.macro.mode == "rec") else (48, 209, 88) if (self.macro and self.macro.mode in ("play", "img")) else c
                pygame.draw.polygon(s, mc_c, [(cx + 2, cy - r), (cx - r + 2, cy + 1), (cx, cy + 1), (cx - 2, cy + r), (cx + r - 2, cy - 1), (cx, cy - 1)], 2)
            elif name == "tools":                                  # 4 ô vuông = công cụ (cài APK, clone tab…)
                q = max(3, r - 3)
                for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    pygame.draw.rect(s, c, (cx + (1 if dx > 0 else -q - 1), cy + (1 if dy > 0 else -q - 1), q, q), 2, border_radius=2)
            elif name == "quality":
                t = self.font_s.render({"auto": "AUTO", "uhd": "2K", "hd": "HD", "bal": L("CB", "BAL"), "eco": L("TK", "ECO")}.get(self.q, "AUTO"), True, c); s.blit(t, t.get_rect(center=(cx, cy)))
            elif name == "fps":                                    # 21.11k: khung hình/giây khách chọn (máy PC)
                t = self.font_s.render(str(self.fpsx) if self.fpsx else "FPS", True, c); s.blit(t, t.get_rect(center=(cx, cy)))
            elif name == "full":
                for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    ax, ay = cx + dx * r, cy + dy * r
                    pygame.draw.line(s, c, (ax, ay), (ax - dx * 6, ay), 2); pygame.draw.line(s, c, (ax, ay), (ax, ay - dy * 6), 2)
            elif name == "info":
                pygame.draw.circle(s, c, (cx, cy), r, 2); t = self.font_s.render("i", True, c); s.blit(t, t.get_rect(center=(cx, cy)))
            elif name == "shot":                                   # máy ảnh: thân + ống kính
                pygame.draw.rect(s, c, (cx - r, cy - r + 3, 2 * r, 2 * r - 4), 2, border_radius=3)
                pygame.draw.rect(s, c, (cx - 4, cy - r, 8, 4), 0, border_radius=1)
                pygame.draw.circle(s, c, (cx, cy + 1), max(3, r // 2), 2)
            elif name == "win":                                    # ⊞ logo Windows
                q = max(3, r - 2)
                for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    pygame.draw.rect(s, c, (cx + (1 if dx > 0 else -q - 1), cy + (1 if dy > 0 else -q - 1), q, q), 0, border_radius=1)
            elif name == "alttab":                                 # 2 cửa sổ chồng nhau
                pygame.draw.rect(s, c, (cx - r, cy - r + 3, r + 4, r + 2), 2, border_radius=2); pygame.draw.rect(s, c, (cx - 2, cy - 1, r + 3, r + 2), 2, border_radius=2)
            elif name == "taskmgr":                                # 3 cột biểu đồ
                for i, hh in enumerate((r, int(r * 1.6), int(r * 1.2))):
                    pygame.draw.rect(s, c, (cx - r + i * (r - 1), cy + r - hh, max(3, r // 2), hh), 0, border_radius=1)
            elif name == "winmini":                                # khung màn + 1 cửa sổ nhỏ ở góc
                pygame.draw.rect(s, c, (cx - r - 1, cy - r + 2, 2 * r + 2, 2 * r - 3), 2, border_radius=3)
                pygame.draw.rect(s, c, (cx, cy, r - 1, max(3, r - 3)), 0, border_radius=2)
            elif name == "wintile":                                # 4 cửa sổ ngang xếp lưới
                q, h2 = max(4, r - 1), max(3, r - 3)
                for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    pygame.draw.rect(s, c, (cx + (1 if dx > 0 else -q - 1), cy + (1 if dy > 0 else -h2 - 1), q, h2), 2, border_radius=2)
            elif name == "swr":                                    # ⇅ bật / tắt dải vuốt chuyển máy
                sc_ = C_HOT if (self.swr_on or hot) else C_DIM
                pygame.draw.line(s, sc_, (cx - 4, cy + r - 2), (cx - 4, cy - r + 2), 2)
                pygame.draw.polygon(s, sc_, [(cx - 4, cy - r), (cx - 8, cy - r + 5), (cx, cy - r + 5)])
                pygame.draw.line(s, sc_, (cx + 4, cy - r + 2), (cx + 4, cy + r - 2), 2)
                pygame.draw.polygon(s, sc_, [(cx + 4, cy + r), (cx, cy + r - 5), (cx + 8, cy + r - 5)])
            elif name == "keep":                                   # 04/12d: ⏱ bật / tắt giữ kết nối máy vừa rời 5 phút
                kc_ = C_HOT if (getattr(self, "keep_on", True) or hot) else C_DIM
                pygame.draw.circle(s, kc_, (cx, cy), r, 2)
                pygame.draw.line(s, kc_, (cx, cy), (cx, cy - max(3, r - 3)), 2)
                pygame.draw.line(s, kc_, (cx, cy), (cx + max(3, r - 4), cy + 2), 2)
            elif name == "hide":                                   # » = thu thanh sang phải
                for off in (-4, 3):
                    pygame.draw.lines(s, c, False, [(cx + off - 3, cy - r + 2), (cx + off + 3, cy), (cx + off - 3, cy + r - 2)], 2)
            if small: continue
            lb = self.font_s.render(T(dict(PC_QUALITIES if self.pc else QUALITIES).get(self.q, label) if name == "quality"
                                      else (f"{self.fpsx} FPS" if self.fpsx else L("FPS tự", "FPS auto")) if name == "fps" else label), True, C_DIM if not hot else C_TXT)
            s.blit(lb, lb.get_rect(center=(x + w // 2, y + int(h * 0.80))))

    def _draw_overlay(self, pygame, s, W, H, has_video):
        st = self.state[0]; sw = self._sw(); aw = max(1, W - self._bw() - sw)
        self.notice_rect = None; n = self.notice
        if n:                                            # thông báo nhỏ phía dưới hình (VD "Đang xoay ngang…", "Đã lưu ảnh…")
            lines = [ln for ln in wrap_text(self.font, T(n[0]), max(120, min(aw - 60, 560))) if ln][:3]
            if lines:
                lh = self.font.get_height() + 4; bw_ = max(self.font.size(ln)[0] for ln in lines) + 28; bh = lh * len(lines) + 16
                x0, y0 = sw + max(4, (aw - bw_) // 2), max(4, H - bh - 30)
                pygame.draw.rect(s, (6, 17, 42, 228), (x0, y0, bw_, bh), border_radius=12)
                if n[2]: pygame.draw.rect(s, C_ACC + (200,), (x0, y0, bw_, bh), 1, border_radius=12)   # bấm được → có viền
                for i, ln in enumerate(lines):
                    s.blit(self.font.render(ln, True, C_TXT), (x0 + 14, y0 + 8 + i * lh))
                self.notice_rect = (x0, y0, bw_, bh)
        if st != "connected" or not has_video:
            msg = self.state[1] if len(self.state) > 1 else ""
            if st == "connected" and not has_video: msg = "Đang lấy hình…"
            lines = [msg]
            if st == "kicked": lines = ["Máy đang được mở ở nơi khác.", "Bấm phím R hoặc bấm vào đây để mở lại tại đây."]
            if st == "error":
                x = self.err_x                               # 16/11: máy chủ gợi ý → nói rõ khách cần làm gì (trước đây chỉ "bấm R" rồi lỗi lặp lại)
                lines = [msg, (getattr(self, "upd_hint", "") or "Đang tìm bản mới…") if must_update()
                         else "App tự thử lại sau vài giây — không cần bấm gì." if x.get("boot") and self.auto_at
                         else "Bấm phím K (hoặc bấm vào đây) để KHỞI ĐỘNG LẠI MÁY · phím R: thử lại." if x.get("fix") == "reboot"
                         else "Bấm phím R để thử lại."]
            elif self.slow:                                  # máy chủ đang giữ kết nối chờ máy bật lên (máy vừa tự nghỉ / đang khởi động)
                lines = [msg, "Đang chờ máy PC gửi hình — máy vừa chập chờn mạng hoặc đang khởi động lại; app tự vào khi máy gửi hình." if self.pc
                         else "Máy đang được bật lên (thức dậy / khởi động) — thường 1–2 phút, app tự vào khi máy lên."]
            bw = min(aw - 40, 520); rows = []
            for i, ln in enumerate(lines):
                f_ = self.font_b if i == 0 else self.font
                rows += [(f_, w, C_TXT if i == 0 else C_DIM) for w in wrap_text(f_, T(ln), bw - 32) if w]
            rows = rows[:7]; box_h = 30 + 26 * len(rows)
            pygame.draw.rect(s, (6, 17, 42, 215), (sw + (aw - bw) // 2, H // 2 - box_h // 2, bw, box_h), border_radius=14)
            for i, (f_, ln, col) in enumerate(rows):
                t = f_.render(ln, True, col)
                s.blit(t, t.get_rect(center=(sw + aw // 2, H // 2 - box_h // 2 + 26 + 26 * i)))
        self._info_rect = None
        if self.show_info and st == "connected":
            d = self.stats
            enc = str(d.get("enc") or "").upper()                     # 28/11: máy chủ chỉ gửi tên bộ nén cho admin → khách không thấy
            adm = self._stats_adm()                                    # 06/12i: khách chỉ thấy khung/s · Mbps · trễ mạng — đường / bỏ khung / UDP chỉ admin
            txt = T(f"{self.fps_show:.0f} khung/s · {d.get('kbps', 0) / 1000:.1f} Mbps · trễ mạng {self._ping_ui()} ms")
            if adm:
                txt += T(f" · {T(self.path)}") + (f" · {enc}" if enc else "")
                if self.weak: txt += T(" · mạng yếu (đã giảm nét)")
                if d.get("drop"): txt += T(f" · bỏ {d['drop']}")
            lines_s = [self.font_s.render(txt, True, C_TXT)]
            rtc_ln = self._rtc_info_line() if adm else ""
            if rtc_ln:
                lines_s.append(self.font_s.render(rtc_ln, True, (110, 235, 175) if (self.rtc and self.rtc.is_on) else C_DIM))
            iw = max(sf.get_width() for sf in lines_s) + 14
            ih = sum(sf.get_height() for sf in lines_s) + 8 + 2 * (len(lines_s) - 1)
            ix = int(round(sw + 6 + max(0, aw - iw - 12) * max(0.0, min(1.0, self._info_pos[0]))))
            iy = int(round(6 + max(0, H - ih - 12) * max(0.0, min(1.0, self._info_pos[1]))))
            self._info_rect = (ix, iy, iw, ih)
            pygame.draw.rect(s, (0, 0, 0, 150), self._info_rect, border_radius=8)
            cy_i = iy + 4
            for sf in lines_s:
                s.blit(sf, (ix + 7, cy_i)); cy_i += sf.get_height() + 2
        if self.macro: self.macro.draw_bar(pygame, s, W - self._bw(), self.font_s)
        self._draw_audio_pop(pygame, s, W, H)

    def _draw_swr(self, pygame, s, W, H):
        """Vẽ dải vuốt chuyển máy ở mép TRÁI, thẻ xem trước khi kéo, bảng chọn nhanh và hộp xác nhận macro cục bộ."""
        sw = self._sw()
        if sw > 0:
            hot = self.hover == "swr_strip" or self.swr_drag is not None
            pygame.draw.rect(s, (6, 10, 28, 255), (0, 0, sw, H))
            pygame.draw.line(s, (90, 175, 255, 80), (sw - 1, 0), (sw - 1, H), 1)
            cx, cy = sw // 2, H // 2 - 12
            pygame.draw.circle(s, (61, 134, 255, 115 if hot else 65), (cx, cy), 10)
            pygame.draw.circle(s, (140, 196, 255, 170), (cx, cy), 10, 1)
            ac = C_TXT if hot else C_ICON
            pygame.draw.line(s, ac, (cx - 3, cy + 4), (cx - 3, cy - 4), 1)
            pygame.draw.polygon(s, ac, [(cx - 3, cy - 6), (cx - 6, cy - 2), (cx, cy - 2)])
            pygame.draw.line(s, ac, (cx + 3, cy - 4), (cx + 3, cy + 4), 1)
            pygame.draw.polygon(s, ac, [(cx + 3, cy + 6), (cx, cy + 2), (cx + 6, cy + 2)])
            idx = self._swr_cur_idx()
            cnt = self.font_s.render(f"{idx + 1 if idx >= 0 else 1}/{len(self.swr_list)}", True, C_TXT if hot else C_DIM)
            s.blit(cnt, cnt.get_rect(center=(cx, cy + 20)))
            nx = swr_next_name(self.swr_list, idx)
            if nx:
                lbl = "▲ " + nx
                max_len = min(int(0.45 * H), max(0, H - (cy + 34)))
                if max_len > 0:
                    if self.font_s.size(lbl)[0] > max_len:
                        lo, hi = 0, len(lbl)
                        while lo < hi:
                            mid = (lo + hi + 1) // 2
                            if self.font_s.size(lbl[:mid] + "…")[0] <= max_len:
                                lo = mid
                            else:
                                hi = mid - 1
                        lbl = (lbl[:lo] + "…") if lo > 0 else "…"
                    nsurf = self.font_s.render(lbl, True, C_TXT if hot else C_DIM)
                    rot = pygame.transform.rotate(nsurf, 90)
                    s.blit(rot, rot.get_rect(midtop=(cx, cy + 32)))
        aw = max(1, W - self._bw() - sw)
        if self.swr_drag and self.swr_drag.get("moved") and len(self.swr_list) >= 2:
            dy = self.swr_drag["dy"]
            direction = 1 if dy < 0 else -1
            cur = self._swr_cur_idx()
            nxt = swr_wrap_idx(cur if cur >= 0 else 0, direction, len(self.swr_list))
            if nxt >= 0:
                target = self.swr_list[nxt]
                ready = abs(dy) >= 56.0
                t1 = f"{'▲ ' if direction > 0 else '▼ '}{target['name']} · {nxt + 1}/{len(self.swr_list)}"
                t2 = L("Thả tay để chuyển máy", "Release to switch") if ready else L("Kéo thêm để chuyển máy", "Swipe further to switch")
                r1 = self.font_b.render(t1, True, C_TXT)
                r2 = self.font_s.render(t2, True, (140, 196, 255) if ready else C_DIM)
                cw = max(r1.get_width(), r2.get_width()) + 32
                ch = r1.get_height() + r2.get_height() + 24
                bx, by = sw + (aw - cw) // 2, (H - ch) // 2
                pygame.draw.rect(s, (6, 17, 42, 232), (bx, by, cw, ch), border_radius=14)
                pygame.draw.rect(s, C_ACC + (220 if ready else 120,), (bx, by, cw, ch), 2 if ready else 1, border_radius=14)
                s.blit(r1, r1.get_rect(center=(bx + cw // 2, by + 10 + r1.get_height() // 2)))
                s.blit(r2, r2.get_rect(center=(bx + cw // 2, by + ch - 10 - r2.get_height() // 2)))
        self.swr_pick_rects = []; self.swr_pick_box = None; self.swr_pick_close = None; self.swr_pick_keep = None
        if self.swr_pick:
            dim = pygame.Surface((W, H), pygame.SRCALPHA); dim.fill((0, 0, 0, 155)); s.blit(dim, (0, 0))    # hoà màu (không xoá thanh công cụ)
            items = self.swr_list
            bw = min(max(220, W - 40), 360)
            row_h = 44
            keep_h = 34 if not self.pc else 0
            max_rows = max(2, min(len(items), (H - 120 - keep_h) // row_h))
            bh = 52 + max_rows * row_h + keep_h + 14
            bx, by = (W - bw) // 2, (H - bh) // 2
            self.swr_pick_box = (bx, by, bw, bh)
            pygame.draw.rect(s, (10, 22, 46, 255), (bx, by, bw, bh), border_radius=14)
            pygame.draw.rect(s, (52, 98, 150, 255), (bx, by, bw, bh), 1, border_radius=14)
            ht = self.font_b.render(L("Chuyển nhanh máy", "Quick switch"), True, C_TXT)
            s.blit(ht, (bx + 16, by + 14))
            cl = self.font_s.render(L("Đóng (Esc)", "Close (Esc)"), True, C_DIM)
            cr = (bx + bw - cl.get_width() - 22, by + 12, cl.get_width() + 14, 24)
            self.swr_pick_close = cr
            pygame.draw.rect(s, (28, 44, 78, 255), cr, border_radius=8)
            s.blit(cl, (cr[0] + 7, cr[1] + 4))
            cur_pid = str(self.pid or "").lower()
            for i, it in enumerate(items[:max_rows]):
                ry = by + 48 + i * row_h
                rc = (bx + 12, ry, bw - 24, row_h - 6)
                me = it["id"] == cur_pid
                pygame.draw.rect(s, (30, 62, 132, 255) if me else (20, 38, 76, 255), rc, border_radius=10)
                if me: pygame.draw.rect(s, C_ACC + (220,), rc, 1, border_radius=10)
                nm = f"{i + 1}. {it['name']}" + (f" ({L('đang mở', 'active')})" if me else "")
                nt = self.font.render(nm[:34], True, C_TXT)
                s.blit(nt, (rc[0] + 10, rc[1] + 3))
                lt = swr_fmt_left(it.get("until"))
                st_txt = (lt if lt == L("Đã hết hạn", "Expired") else L("Còn ", "") + lt + L("", " left")) if lt else L("Đang chạy", "Running")
                s.blit(self.font_s.render(st_txt, True, C_DIM), (rc[0] + 10, rc[1] + 21))
                self.swr_pick_rects.append((rc, i, it))
            if keep_h:                                     # 04/12d: công tắc bật / tắt giữ kết nối 5 phút ngay dưới danh sách chuyển máy
                kr = (bx + 12, by + 48 + min(len(items), max_rows) * row_h + 4, bw - 24, 28)
                self.swr_pick_keep = kr
                pygame.draw.rect(s, (22, 46, 88, 255) if self.keep_on else (18, 30, 56, 255), kr, border_radius=8)
                kt = self.font_s.render(
                    L("● Giữ kết nối máy vừa rời 5 phút: BẬT", "● Keep left phone 5 min: ON") if self.keep_on
                    else L("○ Giữ kết nối máy vừa rời 5 phút: TẮT", "○ Keep left phone 5 min: OFF"),
                    True, C_TXT if self.keep_on else C_DIM)
                s.blit(kt, (kr[0] + 10, kr[1] + 7))
        if self.swr_confirm:
            dim = pygame.Surface((W, H), pygame.SRCALPHA); dim.fill((0, 0, 0, 165)); s.blit(dim, (0, 0))
            bw = min(max(240, W - 40), 380)
            lines = wrap_text(self.font, self.swr_confirm["msg"], bw - 32)[:4]
            lh = self.font.get_height() + 4
            bh = 36 + len(lines) * lh + 54
            bx, by = (W - bw) // 2, (H - bh) // 2
            self.swr_confirm["box_rect"] = (bx, by, bw, bh)
            pygame.draw.rect(s, (10, 22, 46, 255), (bx, by, bw, bh), border_radius=14)
            pygame.draw.rect(s, C_ACC + (180,), (bx, by, bw, bh), 1, border_radius=14)
            for i, ln in enumerate(lines):
                t = self.font.render(ln, True, C_TXT)
                s.blit(t, t.get_rect(center=(bx + bw // 2, by + 22 + i * lh)))
            btn_w = (bw - 40) // 2
            no_r = (bx + 14, by + bh - 44, btn_w, 32)
            yes_r = (bx + 26 + btn_w, by + bh - 44, btn_w, 32)
            self.swr_confirm["no_rect"] = no_r
            self.swr_confirm["yes_rect"] = yes_r
            pygame.draw.rect(s, (30, 50, 88, 255), no_r, border_radius=10)
            pygame.draw.rect(s, C_ACC + (240,), yes_r, border_radius=10)
            tn = self.font.render(L("Huỷ", "Cancel"), True, C_TXT)
            ty = self.font.render(L("Chuyển máy", "Switch"), True, (255, 255, 255))
            s.blit(tn, tn.get_rect(center=(no_r[0] + no_r[2] // 2, no_r[1] + no_r[3] // 2)))
            s.blit(ty, ty.get_rect(center=(yes_r[0] + yes_r[2] // 2, yes_r[1] + yes_r[3] // 2)))

    # ---------- chuột / bàn phím ----------
    def _norm(self, pos):
        x, y, w, h = self._video_rect()
        if not w or not h: return None
        nx, ny = (pos[0] - x) / w, (pos[1] - y) / h
        return (nx, ny) if 0 <= nx <= 1 and 0 <= ny <= 1 else None

    def _clamp(self, pos):
        x, y, w, h = self._video_rect()
        return (min(1, max(0, (pos[0] - x) / max(1, w))), min(1, max(0, (pos[1] - y) / max(1, h))))

    def _tool_at(self, pos):
        W, H = self._size()
        if not self.bar_on: return "showbar" if pos[0] >= W - BAR_MIN else None
        for name, _, (x, y, w, h) in self._tool_rects(W, H):
            if x <= pos[0] <= x + w and y <= pos[1] <= y + h: return name
        return None

    def _tool(self, name, pygame):
        c = self._cx()
        if self.pc and name in ("back", "win", "recents", "alttab", "taskmgr"):     # máy PC: Esc · phím Windows · Win+Tab · Alt+Tab · Ctrl+Shift+Esc
            if c: c.cmd(name)
            return
        if name in ("back", "home", "recents") and c: c.cmd(name)
        elif name == "rotate": self._rotate()
        elif name in ("winmini", "wintile"): self._win("mini" if name == "winmini" else "tile")
        elif name == "shot": self._shot()
        elif name == "paste" and c:
            t = clip_get()
            if t: c.clip_set(t, True)
        elif name == "copy" and c:
            c.cmd("getclip")
            self._say(L("⏳ Đang lấy nội dung đã copy từ máy ra máy tính…", "⏳ Fetching clipboard from phone to PC…"), 2.5)
        elif name == "quality":
            qs = [q for q, _ in (PC_QUALITIES if self.pc else QUALITIES)]
            i = qs.index(self.q) if self.q in qs else -1; self.q = qs[(i + 1) % len(qs)]; prefs({("pcq" if self.pc else "q"): self.q})
            if c: c.quality(self.q, fpsx=self.fpsx) if self.pc else c.quality(self.q)
            if self.pc: self._say(L("Chất lượng: ", "Quality: ") + T(dict(PC_QUALITIES).get(self.q, self.q)) + (f" · {self.fpsx} FPS" if self.fpsx else ""), 2)
        elif name == "fps" and self.pc:                    # 21.11k: khách tự chọn khung hình/giây cho máy PC
            i = PC_FPS.index(self.fpsx) if self.fpsx in PC_FPS else 0; self.fpsx = PC_FPS[(i + 1) % len(PC_FPS)]; prefs({"pcf": self.fpsx})
            if c: c.quality(self.q, fpsx=self.fpsx)
            self._say((L(f"Khung hình: {self.fpsx} FPS", f"Frame rate: {self.fpsx} FPS") + (L(" · mạng yếu tự hạ", " · lowered on weak networks") if self.q == "auto" else ""))
                      if self.fpsx else L("Khung hình: theo mức nét", "Frame rate: per quality"), 2)
        elif name == "full": self._toggle_full(pygame)
        elif name == "swr":
            self.swr_on = not self.swr_on; prefs({"swr_on": self.swr_on})
            if not self.docked and not self.full: self.fit = None
            self._say(L("Đã bật dải vuốt chuyển máy (hiện khi có ≥ 2 máy chạy).", "Swipe switcher strip ON (shown with 2+ running phones).") if self.swr_on
                      else L("Đã tắt dải vuốt chuyển máy.", "Swipe switcher strip OFF."), 3)
        elif name == "keep":
            self._toggle_keep()
        elif name in ("hide", "showbar"): self._toggle_bar(pygame)
        elif name == "tools":
            if self.docked and self.dock is not None: self.dock.send("tools", pid=self.pid)    # máy đang gắn trong app → trang Công cụ mở ngay bên trái
            else: spawn_tools(self.pid)
        elif name == "info": self.show_info = not self.show_info; prefs({"info": self.show_info})
        elif name == "macro" and self.macro: self.macro.open_dialog()
        elif name == "audio": self.audio_pop = not self.audio_pop

    def _pc_release(self, c=None):
        """Nhả mọi phím + nút chuột còn đang giữ bên máy PC."""
        c = c or self._cx()
        if c:
            for code in list(self.pc_keys.values()):
                try: c.key(1, code, 0)
                except Exception: pass
            for b in list(self.pc_down):
                try: c.mouse(2, b, 0.5, 0.5)
                except Exception: pass
        self.pc_keys.clear(); self.pc_down.clear()

    def _audio_toggle(self):
        """05/12c · H: bật / tắt tiếng máy phía khách (lưu prefs + gửi AUDIO_CTL)."""
        if self.pc: return
        if self.audio_off:
            self._say(T(self.audio_off), 4); return
        self.audio_on = not self.audio_on
        prefs({"audio_on": self.audio_on})
        if self.aud is not None: self.aud.set_muted(not self.audio_on)
        if self.cli is not None: self.cli.audio_ctl(self.audio_on)
        self._say("🔊 Đã bật âm thanh máy." if self.audio_on else "🔇 Đã tắt âm thanh máy.", 2.5)

    def _audio_set_vol(self, pct, save=False):
        v = max(0, min(100, int(pct)))
        self.audio_vol = v
        if self.aud is not None: self.aud.set_volume(v)
        if save: prefs({"audio_vol": v})

    def _draw_audio_pop(self, pygame, s, W, H):
        """05/12c · H: khung chỉnh âm lượng 0–100% + nút tắt tiếng bên cạnh thanh công cụ."""
        self._aud_pop_rect = self._aud_sl_rect = self._aud_mut_rect = None
        if not self.audio_pop or self.pc: return
        pw, ph = 216, (94 if not self.audio_off else 74)
        px = max(8, W - self._bw() - pw - 10)
        py = max(12, min(H - ph - 12, H // 2 - ph // 2))
        self._aud_pop_rect = (px, py, pw, ph)
        pygame.draw.rect(s, (10, 22, 48, 240), self._aud_pop_rect, border_radius=12)
        pygame.draw.rect(s, C_ACC + (180,), self._aud_pop_rect, 1, border_radius=12)
        hdr = self.font_s.render(T("Âm lượng") + (f" · {self.audio_vol}%" if not self.audio_off else ""), True, C_TXT)
        s.blit(hdr, (px + 12, py + 10))
        if self.audio_off:
            lns = wrap_text(self.font_s, T(self.audio_off), pw - 24)[:2]
            for i, ln in enumerate(lns):
                s.blit(self.font_s.render(ln, True, C_DIM), (px + 12, py + 32 + i * 16))
            return
        mr = (px + pw - 78, py + 6, 66, 24)
        self._aud_mut_rect = mr
        pygame.draw.rect(s, (48, 125, 255, 190) if self.audio_on else (180, 60, 60, 190), mr, border_radius=8)
        mt = self.font_s.render(T("Tắt tiếng" if self.audio_on else "Bật tiếng"), True, C_TXT)
        s.blit(mt, mt.get_rect(center=(mr[0] + mr[2] // 2, mr[1] + mr[3] // 2)))
        sx, sy, sw_, sh_ = px + 14, py + 52, pw - 28, 10
        self._aud_sl_rect = (sx, sy - 8, sw_, sh_ + 16)
        pygame.draw.rect(s, (50, 70, 110, 220), (sx, sy, sw_, sh_), border_radius=5)
        fw = int(sw_ * self.audio_vol / 100.0)
        if fw > 0:
            pygame.draw.rect(s, C_HOT if self.audio_on else C_DIM, (sx, sy, fw, sh_), border_radius=5)
        kx = sx + fw
        pygame.draw.circle(s, C_TXT, (kx, sy + sh_ // 2), 7)

    def _say(self, text, secs=3.0, action=None):
        self.notice = (str(text), time.time() + secs, action); self._post()

    def _rotate(self, to=None):
        """XOAY: khoá màn máy ngang / dọc qua cổng công cụ (mọi máy chủ đều có, xoay chắc chắn — không tự quay về như lệnh xoay cũ);
           không tới được thì gửi qua luồng hình. Hình đổi hướng → cửa sổ tự xoay theo (_fit_window)."""
        if self.state[0] != "connected" or not self.vw: return
        to = to or ("port" if self.vw > self.vh else "land"); land = to == "land"
        self._say("Đang xoay ngang…" if land else "Đang xoay dọc…", 4)
        def job():
            j = None
            try: j = self._cp().json("POST", "rotate", {"to": to, "dir": 1 if land else 0}, timeout=75)
            except Exception as e:
                log("rotate:", e)
                if self.cli: self.cli.rotate(to)
            if isinstance(j, dict) and "turned" in j:      # 23/11d: máy chủ mới XOAY THẬT (máy bỏ qua khoá xoay → cửa sổ phủ ép màn ngang) + báo kết quả
                if j.get("turned"):
                    n = self.notice
                    if n and n[0].startswith("Đang xoay"): self.notice = None; self._post()
                else: self._say(T(j.get("msg") or "Xong."), 7)
                return
            time.sleep(3.5)                              # 3,5 giây sau hình vẫn chưa đổi hướng → app đang mở chỉ chạy 1 hướng: nói rõ (khỏi tưởng nút hỏng)
            if ((self.vw or 0) > (self.vh or 0)) != land:
                self._say("Đã khoá màn NGANG. App đang mở chỉ chạy màn dọc nên chưa xoay — mở game / app hỗ trợ ngang là tự ngang." if land
                          else "Đã khoá màn DỌC. App đang mở chỉ chạy màn ngang nên chưa xoay.", 7)
            else:
                n = self.notice
                if n and n[0].startswith("Đang xoay"): self.notice = None; self._post()
        threading.Thread(target=job, daemon=True).start()

    def _win(self, what):
        """🗗 TAB CỬA SỔ NHỎ (23/11): app đang mở trong máy → cửa sổ nhỏ ngay trên màn máy (mini) · xếp mọi cửa sổ (tile) · phóng to (full).
           Máy chủ (cpapi 23/11a, /cpapi/<máy>/win) làm; kéo thanh trên cùng của cửa sổ để dời, kéo mép để đổi cỡ (chuột như chạm)."""
        if self.pc: return
        self._say({"mini": L("Đang thu nhỏ tab…", "Minimizing the tab…"), "tile": L("Đang sắp xếp tab…", "Arranging tabs…")}.get(what, L("Đang phóng to tab…", "Maximizing the tab…")), 8)
        def job():
            try:
                j = self._cp().json("POST", "win", {"do": what}, timeout=100)      # 23/11e: lần đầu máy chủ có thể bật lại giao diện hệ thống của máy (~10 giây)
                m = T(j.get("msg") or "Xong.")
                if j.get("fit") == "ask":                    # 23/11d: game chưa chắc vẽ lại theo cỡ cửa sổ → chỉ chỗ bấm Vừa khung
                    m += L(" Hình game chưa vừa cửa sổ? Mở 🧰 Công cụ › Màn hình › Mở lại vừa khung.", " Game doesn't fit its window? Open 🧰 Tools › Screen › Refit to window.")
                self._say(m, 11 if j.get("fit") == "ask" else 8)
            except Exception as e:
                log("win:", e); self._say(T(missing(str(e) or "Có lỗi, thử lại.")), 8)
        threading.Thread(target=job, daemon=True).start()

    def _shot(self):
        """CHỤP MÀN: ảnh gốc từ máy (nét, không nén) → thư mục Ảnh\\CloudBlue; máy chủ không chụp được thì lưu khung hình đang xem."""
        self._say("Đang chụp màn hình…", 10)
        with self.lock: arr = self.frame
        def job():
            fp, err = None, ""
            try:
                code, raw = self._cp().request("GET", "shot?fresh=1", timeout=40)
                if code == 200 and raw[:8] == b"\x89PNG\r\n\x1a\n":
                    fp = shot_path()
                    with open(fp, "wb") as f: f.write(raw)
                else: err = err_text(code, raw)
            except Exception as e:
                err = str(e); log("shot:", e)
            if fp is None and arr is not None:
                try:
                    import pygame
                    fp = shot_path(); pygame.image.save(pygame.image.frombuffer(arr.tobytes(), (arr.shape[1], arr.shape[0]), "RGB"), fp)
                except Exception as e:
                    log("shot local:", e); fp = None
            if fp: self._say(f"Đã lưu ảnh vào {os.path.dirname(fp)} — bấm vào đây để mở thư mục.", 8, lambda: open_folder(fp))
            else: self._say("Không chụp được màn hình" + (f": {err}" if err else "."), 6)
        threading.Thread(target=job, daemon=True).start()

    def _toggle_bar(self, pygame):
        """Ẩn / hiện thanh công cụ (F10). Cửa sổ hẹp / rộng ra đúng bằng phần thanh → hình giữ nguyên cỡ."""
        self.bar_on = not self.bar_on; self.hover = None; prefs({"bar_hidden": not self.bar_on})
        if not self.bar_on: self._say("Đã ẩn thanh công cụ — bấm dải mỏng bên phải hoặc phím F10 để hiện lại.", 4)
        if self.full or self.docked: return
        d = (BAR - BAR_MIN) * (1 if self.bar_on else -1)
        try:
            if self.gpu: W, H = self.win.size; self.win.size = (max(160, W + d), H)
            else: W, H = self.screen.get_size(); self.screen = pygame.display.set_mode((max(160, W + d), H), pygame.RESIZABLE)
        except Exception as e: log("bar:", e)

    def _toggle_full(self, pygame):
        if self.docked and self.dock is not None:          # đang gắn trong app → cả cửa sổ app phủ màn hình, chỉ còn màn máy
            self.full = not self.full; self.dock.send("full", on=self.full)
            if self.full: self._say("Toàn màn hình — bấm phím F11 (hoặc nút Toàn màn) để thoát.", 3)
            return
        try:
            self.full = not self.full
            if self.full: self._say("Toàn màn hình — bấm phím F11 (hoặc nút Toàn màn) để thoát.", 3)
            if self.gpu:
                if self.full: self.win.set_fullscreen(True)
                else: self.win.set_windowed()
            else: pygame.display.toggle_fullscreen()
        except Exception as e: log("full:", e)

    def _retry(self):
        if self.state[0] in ("kicked", "error"):
            self.kicked = False; self.state = ("connecting", "Đang kết nối…"); self.need_key = True; self.err_x = {}; self.fix_arm = 0.0
            threading.Thread(target=self._connect_bg, daemon=True).start()

    def _reload(self):
        """F5 — TẢI LẠI HÌNH: đóng luồng hình đang có, nối lại từ đầu (hình đứng / mờ lâu)."""
        if self.rtc is not None: self.rtc.stop(send_off=False, clear_want=True)
        old, self.cli = self.cli, None; self.gen += 1                    # bỏ mọi sự kiện còn lại của luồng cũ
        self._park_drop(self.pid)                                        # 04/12d: tải lại → nối mới hoàn toàn
        if old: threading.Thread(target=old.close, daemon=True).start()
        self.kicked = False; self.state = ("connecting", "Đang tải lại hình…"); self.need_key = True; self._post()
        threading.Thread(target=self._connect_bg, daemon=True).start()

    # ---------- 04/12d: nhớ hướng máy + đậu kết nối nền 5 phút ----------
    @staticmethod
    def _prefs_mtime():
        try: return os.path.getmtime(PREFS)
        except OSError: return 0.0

    @staticmethod
    def _cli_alive(cli):
        if cli is None or getattr(cli, "stop_flag", False) or getattr(cli, "closed", False): return False
        return bool(cli.alive) if hasattr(cli, "alive") else True

    @staticmethod
    def _close_async(c):
        if c is None: return
        try: c.stop_flag = True
        except Exception: pass
        threading.Thread(target=c.close, daemon=True).start()

    def _save_wor(self, w, h):
        """04/12d · Nhớ hướng ngang/dọc của máy vào cài đặt (wor_<pid>) để lưới Xem tất cả mở đúng hình."""
        pid = str(self.pid or "").strip().lower()
        if not pid or not w or not h: return
        prev = self._wor_last[1] if (self._wor_last and self._wor_last[0] == pid) else None
        land = orient_of(w, h, wor_get(pid) if prev is None else prev)
        if self._wor_last != (pid, land):
            self._wor_last = (pid, land)
            wor_save(pid, w, h, land)

    def _toggle_keep(self):
        """04/12d · Bật / tắt giữ kết nối máy vừa rời 5 phút; tắt thì đóng ngay các phiên đang đậu."""
        self.keep_on = not self.keep_on
        prefs({"keep_alive": self.keep_on}); self._prefs_mt = self._prefs_mtime()
        if not self.keep_on: self._park_close_all()
        self._say(L("Đã bật giữ kết nối máy vừa rời 5 phút.", "Keep left phone connected for 5 min: ON.") if self.keep_on
                  else L("Đã tắt giữ kết nối máy vừa rời 5 phút.", "Keep left phone connected for 5 min: OFF."), 3)

    def _on_parked_event(self, pid, cli, k, d):
        """04/12d · Sự kiện của phiên đậu nền: chỉ theo dõi lỗi / đá / đóng (gỡ im lặng) và đổi cỡ hình."""
        if k == "state" and d and d[0] in ("kicked", "error", "closed"):
            with self._park_lock:
                cur = self.parked.get(pid)
                if cur is not None and cur["cli"] is cli: self.parked.pop(pid, None)
        elif k == "size" and isinstance(d, dict) and d.get("w") and d.get("h"):
            try: w, h = int(d["w"]), int(d["h"])
            except (TypeError, ValueError): return
            with self._park_lock:
                cur = self.parked.get(pid)
                if cur is not None and cur["cli"] is cli: cur["wh"] = (w, h)
            wor_save(pid, w, h)

    def _park_cur(self, now=None):
        """04/12d · Đậu phiên Cloud Phone đang sống vào bể nền (nhẹ 10fps/300kbps, tối đa 3 máy). Trả True nếu đã đậu."""
        cli = self.cli
        if not self.keep_on or self.pc or cli is None or self.state[0] != "connected" or self.kicked or not self._cli_alive(cli):
            return False
        pid = str(self.pid or "").strip().lower()
        if not pid: return False
        now = time.monotonic() if now is None else float(now)
        was_rtc = bool(self.rtc is not None and self.rtc.want)
        if self.rtc is not None: self.rtc.stop(send_off=True, why="đỗ nền", clear_want=True)
        if hasattr(cli, "rtc_to_tcp"): cli.rtc_to_tcp()                    # 06/12b: chắc chắn nhả ngón/phím giữ qua DC trước khi đỗ nền
        self.cli = None
        try: cli.parked = True
        except Exception: pass
        wh = (self.vw, self.vh) if (self.vw and self.vh) else self._last_wh
        entry = {"cli": cli, "t": now, "cp": self.cp, "real": self.real, "node": getattr(self, "node", None),
                 "name": self.name, "path": self.path, "wh": wh, "fps": self._wel_fps, "q": self.q, "rtc": was_rtc}
        cli.on_event = lambda k, d, p=pid, c=cli: self._on_parked_event(p, c, k, d)
        evict = []
        with self._park_lock:
            prev = self.parked.pop(pid, None)
            if prev is not None and prev["cli"] is not cli: evict.append(prev["cli"])
            self.parked[pid] = entry
            while len(self.parked) > KEEP_MAX:
                oldest = min((p for p in self.parked if p != pid), key=lambda p: self.parked[p]["t"])
                evict.append(self.parked.pop(oldest)["cli"])
        for c in evict: self._close_async(c)
        try:
            if hasattr(cli, "quality"): cli.quality(self.q, fps=10, kbps=300)
        except Exception: pass
        return True

    def _park_take(self, pid, now=None):
        """04/12d · Nhận lại phiên đậu nền nếu còn sống trong hạn 5 phút; quá hạn / đã chết thì đóng và trả None."""
        pid = str(pid or "").strip().lower()
        now = time.monotonic() if now is None else float(now)
        with self._park_lock: e = self.parked.pop(pid, None)
        if e is None: return None
        if now - e["t"] >= KEEP_TTL or not self._cli_alive(e["cli"]):
            self._close_async(e["cli"])
            return None
        return e

    def _park_sweep(self, now=None):
        """04/12d · Quét đóng các phiên đậu nền quá 5 phút hoặc đã ngắt."""
        now = time.monotonic() if now is None else float(now)
        drop = []
        with self._park_lock:
            for pid in list(self.parked):
                e = self.parked[pid]
                if now - e["t"] >= KEEP_TTL or not self._cli_alive(e["cli"]):
                    drop.append(self.parked.pop(pid)["cli"])
        for c in drop: self._close_async(c)
        return len(drop)

    def _park_drop(self, pid):
        pid = str(pid or "").strip().lower()
        with self._park_lock: e = self.parked.pop(pid, None)
        if e is not None: self._close_async(e["cli"])

    def _park_close_all(self):
        """04/12d · Đóng hết các phiên đang đậu (gửi BYE) khi thoát cửa sổ hoặc tắt tính năng."""
        with self._park_lock:
            clis = [e["cli"] for e in self.parked.values()]
            self.parked.clear()
        for c in clis:
            try: c.close()
            except Exception: pass

    # ---------- dải vuốt chuyển máy ----------
    def _swr_cur_idx(self):
        cur = str(self.pid or "").strip().lower()
        for i, it in enumerate(self.swr_list):
            if it.get("id") == cur: return i
        return -1

    def _swr_apply_filter(self):
        if self.swr_raw is None:
            lst = list(self.swr_list)
        elif self.pc:
            lst = swr_filter_vps(self.swr_raw, cur_pid=self.pid, dock_open=self.dock_open)
        else:
            lst = swr_filter_phones(self.swr_raw, cur_pid=self.pid, dock_open=self.dock_open)
        prev_sw = self._sw()
        self.swr_list = lst
        if self._sw() != prev_sw and not self.docked and not self.full:
            self.fit = None
        self._post()

    def _swr_refresh_bg(self, force=False):
        if self.swr_loading: return
        now = time.time()
        if not force and now - self.swr_list_t < 60.0: return
        self.swr_loading = True
        def job():
            try:
                if self.pc:
                    res = self.auth.rpc("pc_my_vps", {}) or {}
                    raw = res.get("items") or [] if isinstance(res, dict) else []
                else:
                    uid = getattr(self.auth, "uid", None)
                    if not uid: return
                    own = self.auth.rest(f"cloud_phones?user_id=eq.{uid}&status=eq.active&select=id,name,status,expires_at,locked,locked_until&order=created_at.asc") or []
                    raw = list(own)
                    try:
                        for p in self.auth.rpc("cp_shared_with_me", {}) or []:
                            if isinstance(p, dict): raw.append(p)
                    except Exception: pass
                self.swr_raw = raw
                self.swr_list_t = time.time()
                self._swr_apply_filter()
            except Exception as e:
                log("swr refresh:", e)
            finally:
                self.swr_loading = False
        threading.Thread(target=job, daemon=True).start()

    def _swr_open_picker(self):
        if len(self.swr_list) < 2: return
        self.swr_pick = True
        self._swr_refresh_bg(force=True)
        self._post()

    def _swr_step(self, direction):
        if len(self.swr_list) < 2: return False
        cur = self._swr_cur_idx()
        nxt = swr_wrap_idx(cur if cur >= 0 else 0, 1 if direction > 0 else -1, len(self.swr_list))
        if nxt < 0: return False
        target = self.swr_list[nxt]
        return self._switch(target["id"], target["name"], 1 if direction > 0 else -1)

    def _switch(self, pid, name="", dir=0, force=False):
        """Chuyển sang máy khác tại chỗ (mẫu _reload): kiểm macro cục bộ, khoá 700ms, KHÔNG gửi stop lên máy chủ."""
        pid = str(pid or "").strip().lower()
        if not pid or not SWR_UUID_RE.match(pid) or pid == str(self.pid or "").strip().lower():
            return False
        now = time.monotonic()
        if not force and now - self.swr_last_go < 0.7:
            return False
        if not force and self.macro is not None and hasattr(self.macro, "local_busy"):
            loc = self.macro.local_busy()
            if loc:
                what = {"rec": L("ghi thao tác", "macro recording"),
                        "img": L("canh hình cục bộ", "local image watch"),
                        "pick": L("chọn vùng canh hình", "picking a watch area")}.get(loc, L("tự động click cục bộ", "local auto-click"))
                self.swr_confirm = {
                    "msg": L(f"Chuyển máy sẽ dừng {what}. Vẫn chuyển?", f"Switching phones will stop {what}. Switch anyway?"),
                    "pid": pid, "name": name or ("VPS GPU" if self.pc else L("Máy", "Phone")), "dir": dir,
                    "yes_rect": None, "no_rect": None, "box_rect": None,
                }
                self._post()
                return True
        return self._do_switch(pid, name, dir)

    def _do_switch(self, pid, name="", dir=0):
        self.swr_confirm = None; self.swr_pick = False; self.swr_drag = None; self.swr_snap_anim = None
        self.swr_last_go = time.monotonic()
        if self.macro is not None:
            try: self.macro.stop_all(silent=True)               # im lặng: KHÔNG gửi {"do": "stop"} lên máy chủ
            except Exception: pass
        if self.pc:
            try: self._pc_release()
            except Exception: pass
        else:
            if self.mouse_down and self.cli:
                try: self.cli.touch(1, 0, 0.5, 0.5)
                except Exception: pass
            self.mouse_down = False
        if not self._park_cur():                                # 04/12d: máy đang chạy → đậu nền 5 phút; còn lại đóng như cũ
            if self.rtc is not None: self.rtc.stop(send_off=False, clear_want=True)
            old, self.cli = self.cli, None
            if old is not None: self._close_async(old)
        self.pid = pid
        self.gen += 1; g = self.gen
        self.err_x = {}; self.fix_arm = 0.0; self.fixing = False; self.auto_at = 0.0; self.auto_n = 0
        self.weak = False; self.stall = False; self.slow = False; self.gfx_on = False; self.kicked = False
        self.need_key = True
        try: self._reset_decoder()
        except Exception: self.dec = None
        adopted = self._park_take(pid) if (self.keep_on and not self.pc) else None
        if adopted is not None:                                 # 04/12d: máy đang đậu nền còn sống → nhận lại ngay, bỏ qua "Đang kết nối…"
            cli = adopted["cli"]
            self.cp = adopted.get("cp"); self.real = adopted.get("real"); self.node = adopted.get("node")
            self.name = adopted.get("name") or name or self.name
            self.path = adopted.get("path") or ""
            self._wel_fps = int(adopted.get("fps") or 0)
            wh = adopted.get("wh") or (0, 0)
            self._last_wh = wh
            with self.lock:
                self.frame = None
                self.vw, self.vh = (wh[0], wh[1]) if (wh[0] and wh[1]) else (0, 0)
            try: cli.parked = False
            except Exception: pass
            cli.on_event = lambda k, d, g=g: self.on_event(k, d) if g == self.gen else None
            self.cli = cli
            self.state = ("connected", self.path)
            try:
                if hasattr(cli, "quality"): cli.quality(self.q, fps=max(60, self._wel_fps))
            except Exception: pass
            try:
                if hasattr(cli, "keyframe"): cli.keyframe()
            except Exception: pass
            if self.rtc is not None and adopted.get("rtc") and not self._rtc_disabled_why():
                self.rtc.start(cli, want=True)
        else:
            if name: self.name = name
            self.real = None; self.cp = None; self.node = None; self._wel_fps = 0; self._last_wh = (0, 0)
            with self.lock: self.frame = None; self.vw = self.vh = 0
            self.state = ("connecting", L("Đang mở ", "Opening ") + f"{self.name}…")
        if self.docked and self.dock is not None:
            self.dock.send("pid", pid=self.pid, name=self.name)
            if adopted is not None:
                self.dock.send("title", name=self.name)
                self.dock.send("state", st="connected", text=str(self.path)[:120])
        else:
            title = f"{self.name} — CloudBlue"
            try:
                if getattr(self, "gpu", False) and getattr(self, "win", None) is not None: self.win.title = title
                else:
                    import pygame
                    if pygame.display.get_init(): pygame.display.set_caption(title)
            except Exception: pass
        self._swr_apply_filter()
        idx = self._swr_cur_idx()
        if idx >= 0 and len(self.swr_list) >= 2: self._say(f"{self.name} · {idx + 1}/{len(self.swr_list)}", 1.6)
        else: self._say(self.name, 1.6)
        if adopted is None:
            threading.Thread(target=self._connect_bg, daemon=True).start()
        else:
            self._post()
        return True

    @staticmethod
    def _hit(rect, pos):
        return bool(rect and rect[0] <= pos[0] <= rect[0] + rect[2] and rect[1] <= pos[1] <= rect[1] + rect[3])

    def _swr_input(self, e, pygame):
        """Xử lý toàn bộ sự kiện của dải vuốt / bảng chọn / hộp xác nhận / Alt+PageUp/Down TRƯỚC khi gửi xuống máy."""
        t = e.type
        if self.swr_confirm is not None:
            if t == pygame.KEYDOWN:
                if e.key == getattr(pygame, "K_ESCAPE", 27):
                    self.swr_confirm = None; return True
                if e.key in (getattr(pygame, "K_RETURN", 13), getattr(pygame, "K_KP_ENTER", 1073741912)):
                    cf = self.swr_confirm; self._do_switch(cf["pid"], cf["name"], cf["dir"]); return True
                return False
            if t == pygame.MOUSEBUTTONDOWN and getattr(e, "button", 0) == 1:
                cf = self.swr_confirm
                if self._hit(cf.get("yes_rect"), e.pos):
                    self._do_switch(cf["pid"], cf["name"], cf["dir"]); return True
                if self._hit(cf.get("no_rect"), e.pos) or not self._hit(cf.get("box_rect"), e.pos):
                    self.swr_confirm = None; return True
                return True
            if t in (pygame.KEYUP, pygame.TEXTINPUT, pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL):
                return False
        if self.swr_pick:
            if t == pygame.KEYDOWN:
                if e.key == getattr(pygame, "K_ESCAPE", 27): self.swr_pick = False; return True
                return False
            if t == pygame.MOUSEBUTTONDOWN and getattr(e, "button", 0) == 1:
                if self._hit(self.swr_pick_close, e.pos): self.swr_pick = False; return True
                if self._hit(self.swr_pick_keep, e.pos): self._toggle_keep(); return True   # 04/12d
                cur = self._swr_cur_idx()
                for rc, idx, it in list(self.swr_pick_rects):
                    if self._hit(rc, e.pos):
                        self.swr_pick = False
                        if it["id"] != str(self.pid or "").lower():
                            self._switch(it["id"], it["name"], -1 if (cur >= 0 and idx < cur) else 1)
                        return True
                if not self._hit(self.swr_pick_box, e.pos): self.swr_pick = False; return True
                return True
            if t in (pygame.KEYUP, pygame.TEXTINPUT, pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL):
                return False
        pgup = getattr(pygame, "K_PAGEUP", None); pgdn = getattr(pygame, "K_PAGEDOWN", None)
        sw = self._sw()
        if t == pygame.KEYDOWN and e.key in (pgup, pgdn) and e.key is not None and (pygame.key.get_mods() & pygame.KMOD_ALT):
            if sw > 0:
                self.swr_alt_pg.add(e.key)
                self._swr_step(1 if e.key == pgdn else -1)
                return True
        if t == pygame.KEYUP and e.key in self.swr_alt_pg:
            self.swr_alt_pg.discard(e.key)
            return False
        if self.swr_drag is not None:
            if t == pygame.MOUSEMOTION:
                dx = e.pos[0] - self.swr_drag["x0"]; dy = e.pos[1] - self.swr_drag["y0"]
                self.swr_drag["dy"] = dy
                if not self.swr_drag["moved"] and (dx * dx + dy * dy) ** 0.5 >= 8.0: self.swr_drag["moved"] = True
                return True
            if t == pygame.MOUSEBUTTONUP and getattr(e, "button", 0) == 1:
                d = self.swr_drag; self.swr_drag = None
                dt_ms = (time.monotonic() - d["t0"]) * 1000.0
                if not d["moved"] and abs(d["dy"]) < 8.0 and dt_ms < 250.0:
                    self._swr_open_picker(); return True
                direction = swr_should_switch(d["dy"], dt_ms)
                if direction != 0:
                    if not self._swr_step(direction):
                        H = self._size()[1] if (getattr(self, "win", None) or getattr(self, "screen", None)) else 600
                        self.swr_snap_anim = (swr_drag_offset(d["dy"], H), time.monotonic())
                elif d["moved"]:
                    H = self._size()[1] if (getattr(self, "win", None) or getattr(self, "screen", None)) else 600
                    self.swr_snap_anim = (swr_drag_offset(d["dy"], H), time.monotonic())
                return True
            if t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                return False
        if sw > 0 and not self._info_drag:
            if t == pygame.MOUSEBUTTONDOWN and e.pos[0] < sw:
                if getattr(e, "button", 0) == 1:
                    self.swr_drag = {"x0": e.pos[0], "y0": e.pos[1], "t0": time.monotonic(), "dy": 0.0, "moved": False}
                    self.swr_snap_anim = None
                return True
            if t == pygame.MOUSEMOTION and e.pos[0] < sw:
                ch = self.hover != "swr_strip"; self.hover = "swr_strip"
                return ch
            if t == pygame.MOUSEBUTTONUP and e.pos[0] < sw:
                return False
            if t == pygame.MOUSEWHEEL:
                mpos = pygame.mouse.get_pos()
                if mpos and mpos[0] < sw:
                    now = time.monotonic()
                    if now - self.swr_wheel_t >= 0.6 and getattr(e, "y", 0) != 0:
                        self.swr_wheel_t = now
                        self._swr_step(1 if e.y < 0 else -1)
                    return True
        return None

    def _input(self, e, pygame):
        swr_r = self._swr_input(e, pygame)
        if swr_r is not None: return swr_r
        c = self._cx(); t = e.type
        if t == getattr(pygame, "WINDOWFOCUSGAINED", -2) and self.docked and self.dock is not None:   # 17/11e: máy này nhận bàn phím → app tô viền ô này
            self._act_t = time.time(); self.dock.send("act"); return False
        if self.pc and t == getattr(pygame, "WINDOWFOCUSLOST", -3):          # rời cửa sổ giữa chừng → nhả hết phím / nút chuột đang giữ (không kẹt bên máy PC)
            self._pc_release(c); return False
        if t == pygame.MOUSEMOTION:
            if self._aud_drag and self._aud_sl_rect:
                sx, _, sw_, _ = self._aud_sl_rect
                self._audio_set_vol(round((e.pos[0] - sx) * 100.0 / max(1, sw_)), save=False)
                return True
            if self._info_drag and self._info_rect:
                W, H = self._size(); aw = W - self._bw()
                ox, oy = self._info_drag; _, _, iw, ih = self._info_rect
                self._info_pos = (max(0.0, min(1.0, (e.pos[0] - ox - 6) / float(max(1, aw - iw - 12)))),
                                  max(0.0, min(1.0, (e.pos[1] - oy - 6) / float(max(1, H - ih - 12)))))
                return True
            if self.macro and self.macro.drag_bar_move(e.pos, self._size()[0] - self._bw(), self._size()[1]):
                return True
            hv = self._tool_at(e.pos)
            ch = hv != self.hover; self.hover = hv
            if self.pc:                                   # máy PC: rê chuột (không bấm) cũng tới máy — rê nhanh thì gửi ~120 lần/giây
                p = self._norm(e.pos) if not hv else None
                if p and (0 in self.pc_down or (self.macro and self.macro.mode == "rec")) and self.macro and self.macro.on_touch(2, 0, *p): return True
                if p and c and (self.pc_down or time.time() - self.pc_mt >= 0.008): self.pc_mt = time.time(); c.mouse(0, 0, *p)
                return ch
            if self.mouse_down and c:
                pt = self._clamp(e.pos)
                if not (self.macro and self.macro.on_touch(2, 0, *pt)): c.touch(2, 0, *pt)
            return ch
        if t == pygame.MOUSEBUTTONDOWN and e.button in (1, 2, 3):
            if self.docked and self.dock is not None:                       # bấm vào màn máy (đang gắn trong app) → bàn phím gõ vào máy
                self.dock.focus()
                if time.time() - getattr(self, "_act_t", 0.0) > 0.4:         # 17/11e: báo app ô này đang được chọn (viền xanh) — bấm dồn dập (game) thì thưa lại
                    self._act_t = time.time(); self.dock.send("act")
            if e.button == 1 and self.macro and self.macro.hit_bar(e.pos): return True
            if e.button == 1 and self._info_rect:
                ix, iy, iw, ih = self._info_rect
                if ix <= e.pos[0] <= ix + iw and iy <= e.pos[1] <= iy + ih:
                    self._info_drag = (e.pos[0] - ix, e.pos[1] - iy); return True
            if self.audio_pop and self._aud_pop_rect:
                px, py, pw, ph = self._aud_pop_rect
                if px <= e.pos[0] <= px + pw and py <= e.pos[1] <= py + ph:
                    if e.button == 1 and self._aud_mut_rect:
                        mx, my, mw, mh = self._aud_mut_rect
                        if mx <= e.pos[0] <= mx + mw and my <= e.pos[1] <= my + mh:
                            self._audio_toggle(); return True
                    if e.button == 1 and self._aud_sl_rect:
                        sx, sy, sw_, sh_ = self._aud_sl_rect
                        if sx - 6 <= e.pos[0] <= sx + sw_ + 6 and sy <= e.pos[1] <= sy + sh_:
                            self._aud_drag = True
                            self._audio_set_vol(round((e.pos[0] - sx) * 100.0 / max(1, sw_)), save=True)
                            return True
                    return True
                if self._tool_at(e.pos) != "audio": self.audio_pop = False
            tl = self._tool_at(e.pos)
            if tl == "audio" and e.button == 3: self._audio_toggle(); return True
            if tl and e.button == 1: self._tool(tl, pygame); return True
            nr, n = self.notice_rect, self.notice
            if e.button == 1 and nr and n and n[2] and nr[0] <= e.pos[0] <= nr[0] + nr[2] and nr[1] <= e.pos[1] <= nr[1] + nr[3]:
                act = n[2]; self.notice = None
                try: act()
                except Exception as ex: log("notice:", ex)
                return True
            if self.state[0] == "error" and e.button == 1 and must_update(): self._open_updater(); return True
            if self.state[0] == "error" and e.button == 1 and self.err_x.get("fix") == "reboot": self._fix_click(); return True
            if self.state[0] in ("kicked", "error") and e.button == 1: self._retry(); return True
            p = self._norm(e.pos)
            if self.pc:                                   # máy PC: nút trái / phải / giữa thật (chặn khi đang ghi/chọn hình Tự động click)
                b = PC_BTN.get(e.button)
                if p and e.button == 1 and self.macro and self.macro.on_touch(0, 0, *p): return True
                if p and c and b is not None: self.pc_down.add(b); c.mouse(1, b, *p)
                return False
            if p and c:
                if e.button == 1:
                    if self.macro and self.macro.on_touch(0, 0, *p): return True
                    self.mouse_down = True; c.touch(0, 0, *p)
                elif e.button == 3: c.cmd("back")
                elif e.button == 2: c.cmd("home")
            return False
        if self.pc and t == pygame.MOUSEBUTTONDOWN and e.button in (6, 7):        # 2 nút phụ (lùi / tới) của chuột
            p = self._norm(e.pos)
            if p and c: self.pc_down.add(PC_BTN[e.button]); c.mouse(1, PC_BTN[e.button], *p)
            return False
        if t == pygame.MOUSEBUTTONUP and e.button == 1:
            if self._aud_drag:
                self._aud_drag = False; self._audio_set_vol(self.audio_vol, save=True); return True
            if self._info_drag:
                self._info_drag = None; prefs({"info_pos": [round(self._info_pos[0], 4), round(self._info_pos[1], 4)]}); return True
            if self.macro and self.macro.drag_bar_up():
                return True
        if self.pc and t == pygame.MOUSEBUTTONUP:
            if e.button == 1 and self.macro and self.macro.on_touch(1, 0, *self._clamp(e.pos)):
                self.pc_down.discard(0); return True
            b = PC_BTN.get(e.button)
            if b is not None and b in self.pc_down:
                self.pc_down.discard(b)
                if c: c.mouse(2, b, *self._clamp(e.pos))
            return False
        if t == pygame.MOUSEBUTTONUP and e.button == 1:
            if self.mouse_down and c:
                pt = self._clamp(e.pos)
                if not (self.macro and self.macro.on_touch(1, 0, *pt)): c.touch(1, 0, *pt)
            self.mouse_down = False; return False
        if t == pygame.MOUSEWHEEL and not self.pc and getattr(e, "y", 0) and (self.audio_pop or self._tool_at(pygame.mouse.get_pos()) == "audio"):
            self._audio_set_vol(self.audio_vol + (5 if e.y > 0 else -5), save=True); self._post()     # 05/12c: lăn chuột trên nút 🔊 = to / nhỏ (máy khách)
            return True
        if t == pygame.MOUSEWHEEL and c:
            p = self._norm(pygame.mouse.get_pos())
            if p: c.scroll(p[0], p[1], int(-e.x * 120), int(e.y * 120))
            return False
        if t == pygame.TEXTINPUT and c:
            if self.pc:                                   # máy PC: phím đã gửi thật ở KEYDOWN; chỉ gửi chữ có dấu (Unikey / bộ gõ của máy mình)
                if e.text and any(ord(ch) > 126 for ch in e.text): c.text(e.text)
                return False
            if e.text and not (pygame.key.get_mods() & pygame.KMOD_CTRL): c.text(e.text)
            return False
        if self.pc and t in (pygame.KEYDOWN, pygame.KEYUP):
            down = t == pygame.KEYDOWN; mods = pygame.key.get_mods()
            if down and e.key == pygame.K_F11: self._toggle_full(pygame); return True                     # F11 vẫn là toàn màn hình của app
            if down and e.key == pygame.K_r and self.state[0] in ("kicked", "error"): self._retry(); return True
            if down and e.key == pygame.K_u and self.state[0] == "error" and must_update(): self._open_updater(); return True
            if not c: return False
            if mods & pygame.KMOD_CTRL and e.key == pygame.K_v and not (mods & pygame.KMOD_ALT):   # Ctrl+V → dán chữ của máy mình sang máy PC
                if down:                                                                     # 23/11b: Ctrl+Shift+V (Konsole…) → máy bấm đúng Ctrl+Shift+V
                    txt = clip_get()
                    if txt: c.clip_set(txt, 2 if mods & pygame.KMOD_SHIFT else True)
                return False
            if self.pck is None: self.pck = pc_keymap(pygame)
            code = self.pck.get(e.key)
            if code is None: return False
            if down: self.pc_keys[e.key] = code
            elif e.key in self.pc_keys: self.pc_keys.pop(e.key)
            else: return False
            c.key(0 if down else 1, code, 0)
            return False
        if t in (pygame.KEYDOWN, pygame.KEYUP):
            down = t == pygame.KEYDOWN; mods = pygame.key.get_mods(); name = pygame.key.name(e.key)
            if down and e.key == pygame.K_F11: self._toggle_full(pygame); return True
            if down and e.key == pygame.K_F10: self._toggle_bar(pygame); return True
            if down and e.key == pygame.K_F5: self._reload(); return True
            if down and e.key == pygame.K_F3: self.show_info = not self.show_info; return True
            if down and e.key == pygame.K_u and self.state[0] == "error" and must_update(): self._open_updater(); return True
            if down and e.key == pygame.K_k and self.state[0] == "error" and self.err_x.get("fix") == "reboot" and not must_update(): self._fix_click(); return True
            if down and e.key == pygame.K_r and self.state[0] in ("kicked", "error"): self._retry(); return True
            if not c: return False
            if mods & pygame.KMOD_CTRL and e.key == pygame.K_v:
                if down:
                    txt = clip_get()
                    if txt: c.clip_set(txt, True)
                return False
            if (mods & pygame.KMOD_CTRL) and (mods & pygame.KMOD_SHIFT) and e.key == pygame.K_c:
                if down:
                    c.cmd("getclip")
                    self._say(L("⏳ Đang lấy nội dung đã copy từ máy ra máy tính…", "⏳ Fetching clipboard from phone to PC…"), 2.5)
                return False
            meta = (META_CTRL if mods & pygame.KMOD_CTRL else 0) | (META_SHIFT if mods & pygame.KMOD_SHIFT else 0) | (META_ALT if mods & pygame.KMOD_ALT else 0)
            code = AK.get(name)
            if code is None and mods & pygame.KMOD_CTRL and len(name) == 1 and name.isalpha(): code = 29 + ord(name) - ord("a")   # Ctrl+A/C/X/Z…
            if code is not None: c.key(0 if down else 1, code, meta)
            return False
        return False


def run_viewer(pid, dock=None, ipc=None, tok=None, pc=False):
    try:
        g = DockGuest(dock, ipc, tok) if (dock and ipc and tok and os.name == "nt") else None
        Viewer(pid, g, pc=pc).run()
    except Exception:
        log("viewer:", traceback.format_exc())
        try:
            import tkinter.messagebox as mb
            mb.showerror("CloudBlue", "Không mở được cửa sổ máy. Chi tiết trong:\n" + LOGF)
        except Exception: pass


# ================================================================ VỎ GIAO DIỆN "THUỶ ĐÊM" (17/11c) — giống app điện thoại: thẻ bo góc · nút viên thuốc · ô nhập tròn
#   App vẫn dựng bằng tkinter như cũ; mọi cửa sổ lấy widget qua self.tk = Skin(tkinter, root):
#     · Frame có viền (highlightthickness ≥ 1)  → tự bo 4 góc (4 mảnh ảnh nhỏ đặt đè lên góc, viền thẳng vẫn là viền của Tk)
#     · Button                                   → nút viên thuốc vẽ bằng ảnh (bóng chuyển màu, rê chuột sáng lên, mờ khi khoá)
#     · Label có viền / pill=True                → chip viên thuốc (ô chọn, nhãn trạng thái)
#     · Entry                                    → ô nhập bo tròn, viền xanh khi đang gõ
#     · Scrollbar                                → thanh cuộn mảnh · Checkbutton → công tắc gạt
#   Ảnh tự vẽ bằng Python thuần (PNG, có khử răng cưa) nên không cần thêm thư viện nào; mọi thứ khác (Tk, Canvas, Menu…) lấy thẳng từ tkinter.
SUNK, SKY = ("#eef4fc", "#1b7fd6") if LIGHT else ("#06112a", "#8cc4ff")                   # nền ô nhập (lõm xuống) · xanh trời (chip Làm mới / Blue) — 12/12a: token web --sunk / --cyan
BTN_TOP, BTN_BOT = "#3d86ff", "#0b5fff"            # nút chính: bóng chuyển màu trên → dưới — 12/12a: đúng nút chính của web linear-gradient(#3D86FF, #0B5FFF)


def _png(w, h, rows, alpha=False):
    """rows = h dòng bytes (RGB hoặc RGBA) → file PNG (bytes)."""
    import struct, zlib
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if alpha else 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def _rr_rows(w, h, r, out, top, bot, ring=None, t=0):
    """Hình chữ nhật bo góc đặc (RGB): ngoài góc màu `out`, viền `ring` dày t px, ruột chuyển màu top → bot. Trả h dòng bytes."""
    import math
    r = max(0, min(int(r), w // 2, h // 2)); t = t if ring else 0; ring = ring or top
    rows = []
    for y in range(h):
        k = y / (h - 1) if h > 1 else 0.0
        fill = tuple(int(a + (b - a) * k + 0.5) for a, b in zip(top, bot))
        edge = y < t or y >= h - t
        mid = bytes(ring if edge else fill)
        if r <= y < h - r:
            rows.append(mid * w if edge else bytes(ring) * t + mid * (w - 2 * t) + bytes(ring) * t); continue
        cy = (r - y - 0.5) if y < r else (y - (h - r) + 0.5)
        left = bytearray()
        for x in range(r):
            cx = r - x - 0.5; d = math.sqrt(cx * cx + cy * cy)
            ao = min(1.0, max(0.0, r - d + 0.5)); ai = min(1.0, max(0.0, r - t - d + 0.5))
            left += bytes(int(o * (1 - ao) + g * (ao - ai) + f * ai + 0.5) for o, g, f in zip(out, ring, fill))
        right = b"".join(bytes(left[i:i + 3]) for i in range(3 * (r - 1), -1, -3))
        rows.append(bytes(left) + mid * (w - 2 * r) + right)
    return rows


def _disc(rows, cx, cy, rad, col):
    """Vẽ đè 1 hình tròn đặc (khử răng cưa) lên rows (list bytearray RGB)."""
    import math
    for y in range(max(0, int(cy - rad - 1)), min(len(rows), int(cy + rad + 2))):
        row = rows[y]
        for x in range(max(0, int(cx - rad - 1)), min(len(row) // 3, int(cx + rad + 2))):
            a = min(1.0, max(0.0, rad - math.sqrt((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2) + 0.5))
            if a > 0:
                i = 3 * x
                for j in range(3): row[i + j] = int(row[i + j] * (1 - a) + col[j] * a + 0.5)


class Skin:
    """Vỏ giao diện: đứng thay module tkinter (self.tk) — xem ghi chú đầu mục."""
    R_CARD, R_IN = 16, 13

    def __init__(self, tk, root):
        self._tk, self.root = tk, root
        try: sc = float(root.tk.call("tk", "scaling"))
        except Exception: sc = 96 / 72.0
        self.dp = max(0.8, min(4.0, sc / (96 / 72.0)))      # 1.0 = màn 100% · 1.5 = màn 150% (đã gồm cỡ chữ khách tự chỉnh)
        self._imgs, self._keep, self._rgbs, self._sizes, self._probe, self._dot, self._bad = {}, {}, {}, {}, None, None, False
        self._build()

    def __getattr__(self, k): return getattr(self._tk, k)

    # ---------- số đo · màu ----------
    def px(self, n): return int(n * self.dp + 0.5) if n > 0 else 0
    def ring(self, t): return max(1, int(t * self.dp + 0.5)) if t > 0 else 0

    def rgb(self, c):
        c = str(c); v = self._rgbs.get(c)
        if v is None:
            try: v = tuple(x >> 8 for x in self.root.winfo_rgb(c))
            except Exception: v = (13, 29, 61)
            self._rgbs[c] = v
        return v

    def wrap(self, kw):
        """wraplength app ghi theo điểm ảnh của màn 100% → nhân theo độ phóng (chữ to bao nhiêu thì bề ngang xuống dòng rộng bấy nhiêu)."""
        w = kw.get("wraplength")
        if isinstance(w, (int, float)) and w > 0 and self.dp > 1.0:
            try: lim = max(240, self.root.winfo_screenwidth() - 110)
            except Exception: lim = 4000
            kw["wraplength"] = min(int(w * self.dp), lim)
        return kw

    def bg_of(self, w):
        try: return str(w.cget("bg"))
        except Exception: return BG

    def mix(self, a, b, k):
        pa, pb = self.rgb(a), self.rgb(b)
        return "#%02x%02x%02x" % tuple(int(x * k + y * (1 - k) + 0.5) for x, y in zip(pa, pb))

    # ---------- ảnh (có nhớ đệm) ----------
    def _photo(self, key, make, keep=False):
        """Ảnh theo khoá (có nhớ đệm). keep=True: ảnh dùng chung, giữ mãi (đồng xu, công tắc). Ảnh khác: đệm đầy thì xoá đệm —
           widget nào đang dùng ảnh nào thì TỰ GIỮ ảnh đó (Tk xoá ảnh khi Python không còn ai giữ)."""
        im = self._keep.get(key) if keep else self._imgs.get(key)
        if im is None:
            import base64
            if len(self._imgs) > 900: self._imgs.clear()
            try:
                w, h, rows, alpha = make()
                im = self._tk.PhotoImage(master=self.root, data=base64.b64encode(_png(w, h, rows, alpha)).decode("ascii"), format="png")
            except Exception:                                            # vẽ ảnh lỗi (rất hiếm) → ảnh 1 điểm: nút / thẻ vẫn dùng được, chỉ mất nền bo tròn
                if not self._bad: self._bad = True; log("skin: ảnh lỗi", key[:3], traceback.format_exc())
                im = self.dot()
            (self._keep if keep else self._imgs)[key] = im
        return im

    def rr(self, w, h, r, out, top, bot=None, ring=None, t=0):
        """Ảnh chữ nhật bo góc w×h."""
        w, h = max(1, int(w)), max(1, int(h)); bot = bot or top; t = t if ring else 0
        key = ("rr", w, h, int(r), out, top, bot, ring, t)
        return self._photo(key, lambda: (w, h, _rr_rows(w, h, r, self.rgb(out), self.rgb(top), self.rgb(bot), self.rgb(ring) if ring else None, t), False))

    def corner(self, r, t, out, ring, fill, i):
        """1 trong 4 góc bo (0 trên-trái · 1 trên-phải · 2 dưới-trái · 3 dưới-phải) cỡ r×r của thẻ có viền."""
        def make():
            rows = [x[:3 * r] for x in _rr_rows(2 * r, 2 * r, r, self.rgb(out), self.rgb(fill), self.rgb(fill), self.rgb(ring), t)[:r]]
            if i in (1, 3): rows = [b"".join(x[j:j + 3] for j in range(3 * (r - 1), -1, -3)) for x in rows]
            if i in (2, 3): rows = rows[::-1]
            return r, r, rows, False
        return self._photo(("c", r, t, out, ring, fill, i), make)

    def switch(self, out, on):
        """Công tắc gạt (thay ô tích)."""
        w, h, gap = self.px(34), self.px(20), self.px(7)
        def make():
            a, b = (BTN_TOP, BTN_BOT) if on else (self.mix(DIM, out, .22), self.mix(DIM, out, .22))
            rows = [bytearray(x) for x in _rr_rows(w, h, h // 2, self.rgb(out), self.rgb(a), self.rgb(b), None if on else self.rgb(self.mix(DIM, out, .45)), self.ring(1))]
            k = h / 2.0 - self.px(3)
            _disc(rows, (w - h / 2.0) if on else h / 2.0, h / 2.0, k, self.rgb("#ffffff" if on else DIM))
            return w + gap, h, [x + bytes(self.rgb(out)) * gap for x in rows], False
        return self._photo(("sw", w, h, out, on), make, keep=True)

    def coin(self, out, d=18):
        """Đồng xu vàng nhỏ cạnh số dư."""
        d = self.px(d)
        def make():
            rows = [bytearray(x) for x in _rr_rows(d, d, d // 2, self.rgb(out), self.rgb("#ffe08a"), self.rgb("#f0a92c"), self.rgb("#c9861a"), self.ring(1))]
            return d, d, rows, False
        return self._photo(("coin", d, out), make, keep=True)

    def dot(self):
        if self._dot is None: self._dot = self._tk.PhotoImage(master=self.root, width=1, height=1)
        return self._dot

    def text_size(self, text, font, wrap=0):
        """Cỡ chữ đúng như Tk sẽ vẽ (nhiều dòng / tự xuống dòng đều tính) — đo bằng 1 nhãn ẩn."""
        key = (text, str(font), str(wrap)); v = self._sizes.get(key)
        if v is None:
            if self._probe is None: self._probe = self._tk.Label(self.root, bd=0, highlightthickness=0, padx=0, pady=0)
            p = self._probe
            self.root.tk.call(p._w, "configure", "-text", text or "X", "-font", font, "-wraplength", wrap or 0)
            v = (p.winfo_reqwidth() if text else 0, p.winfo_reqheight())
            if len(self._sizes) > 3000: self._sizes.clear()
            self._sizes[key] = v
        return v

    def chrome(self, win):
        """Windows 10/11: thanh tiêu đề tối + màu trùng nền app (máy khác / bản Windows cũ: bỏ qua, không lỗi)."""
        if os.name != "nt": return
        def go():
            try:
                import ctypes
                hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
                dwm = ctypes.windll.dwmapi.DwmSetWindowAttribute
                one = ctypes.c_int(0 if LIGHT else 1)                                                   # 03/12: giao diện Sáng → thanh tiêu đề sáng
                if dwm(hwnd, 20, ctypes.byref(one), 4) != 0: dwm(hwnd, 19, ctypes.byref(one), 4)       # DWMWA_USE_IMMERSIVE_DARK_MODE
                r, g, b = self.rgb(BG); col = ctypes.c_int(r | (g << 8) | (b << 16))
                dwm(hwnd, 35, ctypes.byref(col), 4)                                                    # Windows 11: màu thanh tiêu đề = nền app
                ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)   # vẽ lại khung (không đổi vị trí / cỡ / tiêu điểm)
            except Exception: pass
        try: win.after(30, go)
        except Exception: pass

    # ---------- các widget ----------
    def _build(self):
        sk, tk, root = self, self._tk, self.root

        class Frame(tk.Frame):
            """Frame của Tk; có viền (hoặc radius=…) thì tự bo góc. radius=0 → góc vuông như cũ · radius=99 → bo hết cỡ."""
            def __init__(f, master=None, cnf={}, **kw):
                kw = dict(cnf or {}, **kw)
                f._rad = kw.pop("radius", None); f._c = None; f._ci = None; f._sig = None; f._wh = None
                f._t = int(kw.get("highlightthickness") or 0)
                if f._t > 0: kw["highlightthickness"] = sk.ring(f._t)
                tk.Frame.__init__(f, master, **kw)
                if f._rad != 0 and (f._t > 0 or (f._rad or 0) > 0):
                    f.bindtags(("SkRing",) + tuple(f.bindtags()))
                    if f._rad is None or f._rad <= 30:        # 17/11d: góc bo có ngay từ lần vẽ đầu (khung "bo hết cỡ" chưa biết cỡ → chờ cỡ thật)
                        try: f._sk_lay(4000, 4000)
                        except Exception: pass

            def configure(f, cnf=None, **kw):
                if kw or isinstance(cnf, dict):
                    o = dict(cnf or {}, **kw)
                    if "radius" in o: f._rad = o.pop("radius")
                    if "highlightthickness" in o:
                        f._t = int(o["highlightthickness"] or 0); o["highlightthickness"] = sk.ring(f._t)
                    r = tk.Frame.configure(f, **o) if o else None
                    if f._wh and any(k in o for k in ("bg", "background", "highlightbackground", "highlightthickness", "cursor")):
                        try: f._sk_lay()
                        except Exception: pass
                    if "bg" in o or "background" in o:              # nền đổi → con trực tiếp vẽ lại phần "ngoài góc" theo màu mới
                        for c in list(f.children.values()):
                            try:
                                if isinstance(c, (Button, Chip)): c._paint()
                                elif isinstance(c, Frame): c._sk_lay()
                                elif isinstance(c, (Scrollbar, Scale)): c._draw()
                            except Exception: pass
                    return r
                return tk.Frame.configure(f, cnf)
            config = configure

            def _sk_lay(f, w=None, h=None):
                """Đặt / vẽ lại 4 góc theo cỡ + màu hiện tại."""
                if w is not None: f._wh = (w, h)
                if not f._wh: return
                w, h = f._wh
                r = sk.px(sk.R_CARD if f._rad is None else f._rad)
                r = min(r, w // 2, h // 2) if f._rad is not None else min(r, w // 2, max(sk.px(8), h // 4), h // 2)
                if r < 3:
                    for c in f._c or (): c.place_forget()
                    f._sig = None; return
                t = sk.ring(f._t); fill = str(tk.Frame.cget(f, "bg")); out = sk.bg_of(f.master)
                ring = str(tk.Frame.cget(f, "highlightbackground")) if t else fill
                cur = str(tk.Frame.cget(f, "cursor"))
                sig = (r, t, out, ring, fill, cur)
                if sig == f._sig: return
                new = f._sig is None
                f._sig = sig
                if f._c is None:
                    f._c = []
                    for i in range(4):
                        c = tk.Label(f, bd=0, highlightthickness=0, padx=0, pady=0)
                        c.bind("<Button-1>", lambda e, f=f: f.event_generate("<Button-1>", x=max(0, e.x_root - f.winfo_rootx()), y=max(0, e.y_root - f.winfo_rooty())))
                        f._c.append(c)
                f._ci = [sk.corner(r, t, out, ring, fill, i) for i in range(4)]         # thẻ tự giữ 4 ảnh góc của mình
                for i, c in enumerate(f._c):
                    c.configure(image=f._ci[i], bg=out, cursor=cur)
                    if new:
                        c.place(relx=i % 2, rely=i // 2, anchor=("nw", "ne", "sw", "se")[i], bordermode="outside")
                        c.lower()                                  # góc nằm DƯỚI nội dung của thẻ → không bao giờ che chữ

            def winfo_children(f):                                 # 4 mảnh góc là đồ trang trí: app duyệt / xoá con của thẻ không thấy chúng
                cs = tk.Frame.winfo_children(f)
                return [c for c in cs if c not in f._c] if f._c else cs

        def ring_ev(e):
            f = e.widget
            if not isinstance(f, Frame): return
            try: f._sk_lay(e.width, e.height)
            except Exception: pass
        root.bind_class("SkRing", "<Configure>", ring_ev)

        def pill(base, is_btn):
            class P(base):
                """Nút / chip viên thuốc: nền là 1 ảnh bo tròn vẽ đúng cỡ widget, chữ do Tk vẽ đè lên (compound=center).
                   Khoá (state=disabled) là khoá "mềm": Tk vẫn thấy nút thường (khỏi bị phủ chấm xám lên ảnh), app hỏi state vẫn ra disabled."""
                def __init__(p, master=None, cnf={}, **kw):
                    kw = dict(cnf or {}, **kw)
                    p._kind = kw.pop("kind", None) or ("ghost" if is_btn else "chip"); p._tint = kw.pop("tint", None); p._rad = kw.pop("radius", 99)
                    p._cmd = kw.pop("command", None); p._state = "disabled" if str(kw.pop("state", "normal")) == "disabled" else "normal"
                    p._padx, p._pady = int(kw.pop("padx", 14 if is_btn else 10)), int(kw.pop("pady", 7 if is_btn else 3))
                    p._fill = kw.pop("bg", kw.pop("background", None)); p._fg = kw.pop("fg", kw.pop("foreground", None))
                    p._ring = kw.pop("highlightbackground", None); t = kw.pop("highlightthickness", None); p._t = None if t is None else int(t)
                    p._cur = kw.pop("cursor", "hand2" if is_btn else ""); p._dim = bool(kw.pop("dim", True))
                    for k in ("activebackground", "activeforeground", "disabledforeground", "relief", "bd", "borderwidth", "image", "compound", "width", "height",
                              "highlightcolor", "pill"): kw.pop(k, None)
                    p._hot = p._down = p._foc = False; p._img = None; p._wh = None; p._sig = None; p._nat = (1, 1)
                    out = sk.bg_of(master)
                    if is_btn: kw["command"] = p._fire
                    base.__init__(p, master, image=sk.dot(), compound="center", bd=0, relief="flat", highlightthickness=0, padx=0, pady=0, bg=out, activebackground=out,
                                  cursor=p._cur if p._state == "normal" else "", **kw)
                    p.bindtags((str(p), "SkPill") + tuple(x for x in p.bindtags() if x not in (str(p), "Button", "Label")))
                    fg = p._look()[5]
                    base.configure(p, fg=fg, activeforeground=fg)
                    p._measure()
                    p._wh = p._nat; p._paint()                  # 17/11d: nền viên thuốc có ngay từ lần vẽ đầu (hết nháy chữ trơn → nút)

                def _fire(p):
                    if p._state != "disabled" and p._cmd: return p._cmd()

                def _measure(p):
                    tw, th = sk.text_size(str(base.cget(p, "text")), str(base.cget(p, "font")), str(base.cget(p, "wraplength")))
                    p._nat = (tw + 2 * sk.px(p._padx), th + 2 * sk.px(p._pady))
                    base.configure(p, width=p._nat[0], height=p._nat[1])

                def _look(p):
                    """(ngoài, trên, dưới, viền, dày viền, chữ) theo kiểu nút + trạng thái."""
                    out = sk.bg_of(p.master); k = p._kind; f = p._fill; ring = None; t = 0
                    if f is not None and k == "primary" and str(f).lower() == LINE: f = None       # app tô nút chính màu "khoá" → vẫn là nút chính (mờ đi khi khoá)
                    if p._tint:
                        top = bot = sk.mix(p._tint, out, .13); ring = sk.mix(p._tint, out, .45); t = 1; fg = p._fg or (sk.mix(p._tint, "#0b1b3a", .6) if LIGHT else p._tint)
                    elif f is not None and str(f).lower() not in (ACC, LINE, CARD):          # app tự tô màu riêng (nút vòng quay, nhãn gói…)
                        top = bot = str(f); fg = p._fg or TXT
                        if p._t and p._ring and str(p._ring).lower() != str(f).lower(): ring, t = str(p._ring), p._t
                    elif (f is not None and str(f).lower() == ACC) or (f is None and k == "primary"):
                        top, bot, fg = BTN_TOP, BTN_BOT, p._fg if p._fg and str(p._fg).lower() != TXT else "#ffffff"
                    elif k == "danger":
                        top = bot = sk.mix(BAD, out, .09); ring = sk.mix(BAD, out, .45); t = 1; fg = BAD
                    elif k == "flat":
                        top = bot = out; fg = p._fg or TXT
                    elif k == "soft":                                                         # nút phụ nổi hơn ghost 1 bậc: nền xanh nhạt
                        top = bot = sk.mix(ACC, out, .17); ring = sk.mix(ACC, out, .42); t = 1; fg = p._fg or TXT
                    else:                                                                     # ghost / soft / chip thường: nền tấm + viền mảnh
                        top = bot = CARD if out.lower() != CARD else sk.mix(BG, CARD, .45)
                        ring = str(p._ring) if (p._ring and str(p._ring).lower() not in (LINE, CARD)) else sk.mix("#5aafff", top, .30); t = 1; fg = p._fg or TXT
                        if p._t == 0: ring, t = None, 0
                    if p._state == "disabled" and not p._dim: pass                           # khoá nhưng vẫn vẽ rõ (nút đang được chọn)
                    elif p._state == "disabled":
                        top, bot, fg = sk.mix(top, out, .42), sk.mix(bot, out, .42), sk.mix(fg, out, .42)
                        if ring: ring = sk.mix(ring, out, .5)
                    elif p._down: top, bot = sk.mix("#000000", top, .14), sk.mix("#000000", bot, .14)
                    elif p._hot and (is_btn or p._cur == "hand2"):
                        top, bot = sk.mix("#16408f" if LIGHT else "#ffffff", top, .09), sk.mix("#16408f" if LIGHT else "#ffffff", bot, .09)
                        if ring: ring = sk.mix("#ffffff", ring, .25)
                    if p._foc and is_btn and p._state != "disabled": ring, t = sk.mix("#ffffff", ACC, .45), max(t, 1)
                    return out, top, bot, ring, sk.ring(t), fg

                def _paint(p):
                    if not p._wh: return
                    (w, h), look = p._wh, p._look()
                    sig = (w, h) + look
                    if sig == p._sig: return
                    p._sig = sig; out, top, bot, ring, t, fg = look
                    r = min(h // 2, w // 2, sk.px(p._rad) if p._rad < 99 else (h if h <= sk.px(38) else sk.px(15)))
                    p._img = sk.rr(w, h, r, out, top, bot, ring, t)
                    base.configure(p, image=p._img, fg=fg, activeforeground=fg, bg=out, activebackground=out, cursor=p._cur if p._state == "normal" else "")

                def configure(p, cnf=None, **kw):
                    if not (kw or isinstance(cnf, dict)): return base.configure(p, cnf)
                    o = dict(cnf or {}, **kw); meas = False
                    if "command" in o: p._cmd = o.pop("command")
                    if "state" in o: p._state = "disabled" if str(o.pop("state")) == "disabled" else "normal"
                    for a, b in (("bg", "_fill"), ("background", "_fill"), ("fg", "_fg"), ("foreground", "_fg"), ("highlightbackground", "_ring"),
                                 ("kind", "_kind"), ("tint", "_tint"), ("cursor", "_cur"), ("radius", "_rad"), ("dim", "_dim")):
                        if a in o: setattr(p, b, o.pop(a))
                    if "highlightthickness" in o: p._t = int(o.pop("highlightthickness") or 0)
                    for a in ("padx", "pady"):
                        if a in o: setattr(p, "_" + a, int(o.pop(a))); meas = True
                    for a in ("activebackground", "activeforeground", "disabledforeground", "relief", "bd", "borderwidth", "image", "compound", "width", "height", "highlightcolor"):
                        o.pop(a, None)
                    if o:
                        base.configure(p, **o)
                        meas = meas or any(a in o for a in ("text", "font", "wraplength"))
                    if meas: p._measure()
                    if p._wh: p._paint()
                    else:
                        fg = p._look()[5]; base.configure(p, fg=fg, activeforeground=fg, cursor=p._cur if p._state == "normal" else "")
                config = configure

                def cget(p, key):
                    if key == "state": return p._state
                    if key in ("bg", "background"): return p._fill if p._fill is not None else p._look()[1]
                    if key in ("fg", "foreground"): return p._fg if p._fg is not None else p._look()[5]
                    if key == "cursor": return p._cur
                    return base.cget(p, key)
                __getitem__ = cget
            P.__name__ = "Button" if is_btn else "Chip"
            return P

        Button, Chip = pill(tk.Button, True), pill(tk.Label, False)

        def pill_ev(what):
            def h(e):
                p = e.widget
                if not isinstance(p, (Button, Chip)): return
                fire = False
                try:
                    if what == "cfg": p._wh = (e.width, e.height)
                    elif what == "in": p._hot = True
                    elif what == "out":
                        p._hot = False
                        if not (isinstance(e.state, int) and e.state & 0x100): p._down = False      # còn giữ chuột trái thì quay lại nút vẫn bấm được (như nút Tk)
                    elif what == "foc": p._foc = True
                    elif what == "blur": p._foc = False
                    elif not isinstance(p, Button): return
                    elif what == "down": p._down = p._state != "disabled"
                    elif what == "up":
                        was, p._down = p._down, False
                        fire = was and 0 <= e.x < p.winfo_width() and 0 <= e.y < p.winfo_height()
                    elif what == "key": fire = True
                    p._paint()
                except Exception: log("skin:", traceback.format_exc())
                if fire:                                            # lệnh của nút chạy NGOÀI khối bắt lỗi của vỏ: lỗi trong lệnh ghi log riêng, không lẫn với lỗi vẽ
                    try: p._fire()
                    except Exception: log("ui: nút", traceback.format_exc())
            return h
        for seq, what in (("<Configure>", "cfg"), ("<Enter>", "in"), ("<Leave>", "out"), ("<FocusIn>", "foc"), ("<FocusOut>", "blur"),
                          ("<ButtonPress-1>", "down"), ("<ButtonRelease-1>", "up"), ("<Key-space>", "key")):
            root.bind_class("SkPill", seq, pill_ev(what))

        def Label(master=None, cnf={}, **kw):
            """Nhãn thường của Tk; có viền (highlightthickness ≥ 1) hoặc pill=True → chip viên thuốc."""
            kw = sk.wrap(dict(cnf or {}, **kw))
            if kw.pop("pill", False) or int(kw.get("highlightthickness") or 0) > 0 or kw.get("tint"): return Chip(master, **kw)
            return tk.Label(master, **kw)

        class Entry(tk.Entry):
            """Ô nhập bo tròn: ô nhập thật nằm trong 1 khung có viền; pack / grid / place tác động lên khung (kiểu ScrolledText)."""
            def __init__(e, master=None, cnf={}, **kw):
                kw = dict(cnf or {}, **kw)
                for k in ("bg", "background", "relief", "bd", "borderwidth", "highlightthickness", "highlightbackground", "highlightcolor"): kw.pop(k, None)
                e._ring = sk.mix("#5aafff", SUNK, .36)
                e._box = Frame(master, bg=SUNK, highlightthickness=1, highlightbackground=e._ring, radius=sk.R_IN)
                kw.setdefault("insertbackground", TXT); kw.setdefault("fg", TXT)
                tk.Entry.__init__(e, e._box, bg=SUNK, relief="flat", bd=0, highlightthickness=0, disabledbackground=SUNK, readonlybackground=SUNK,
                                  disabledforeground=DIM, selectbackground=ACC, selectforeground="#ffffff", **kw)
                tk.Entry.pack(e, fill="both", expand=True, padx=sk.px(11), pady=sk.px(3))
                e.bind("<FocusIn>", lambda _e: e._box.configure(highlightbackground=ACC), add="+")
                e.bind("<FocusOut>", lambda _e: e._box.configure(highlightbackground=e._ring), add="+")
                for m in (vars(tk.Pack).keys() | vars(tk.Grid).keys() | vars(tk.Place).keys()) - vars(tk.Entry).keys():
                    if m[0] != "_" and m not in ("config", "configure"): setattr(e, m, getattr(e._box, m))
                e.winfo_manager = e._box.winfo_manager

            def destroy(e):
                box, e._box = getattr(e, "_box", None), None
                if box is not None: box.destroy()
                else: tk.Entry.destroy(e)

        class Scrollbar(tk.Canvas):
            """Thanh cuộn mảnh (chỉ dọc): thanh trượt bo tròn, rê chuột sáng lên, nội dung vừa khung thì ẩn."""
            def __init__(s, master=None, cnf={}, **kw):
                kw = dict(cnf or {}, **kw)
                s._cmd = kw.pop("command", None); s._lo, s._hi, s._grab, s._hot = 0.0, 1.0, None, False
                tk.Canvas.__init__(s, master, width=sk.px(10), highlightthickness=0, bd=0, bg=sk.bg_of(master))
                for seq, fn in (("<Configure>", lambda e: s._draw()), ("<Map>", lambda e: s._draw()), ("<ButtonPress-1>", s._press), ("<B1-Motion>", s._drag),
                                ("<ButtonRelease-1>", s._up), ("<Enter>", lambda e: s._glow(True)), ("<Leave>", lambda e: s._glow(False))): s.bind(seq, fn)

            def set(s, lo, hi):
                lo, hi = float(lo), float(hi)
                if (lo, hi) != (s._lo, s._hi): s._lo, s._hi = lo, hi; s._draw()
            def get(s): return s._lo, s._hi
            def _glow(s, on): s._hot = on; s._draw()

            def _span(s):
                h = max(1, s.winfo_height()); sp = max(0.0, min(1.0, s._hi - s._lo)); n = min(h, max(sk.px(28), int(sp * h)))
                return h, n, (int(s._lo / (1 - sp) * (h - n)) if sp < 1 else 0)

            def _draw(s):
                s.delete("all"); out = sk.bg_of(s.master)
                if out != str(tk.Canvas.cget(s, "bg")): tk.Canvas.configure(s, bg=out)
                if s._hi - s._lo >= 0.999: return
                h, n, y = s._span(); w = max(1, s.winfo_width()); k = sk.px(6 if (s._hot or s._grab is not None) else 4)
                s.create_line(w / 2.0, y + k / 2.0 + 1, w / 2.0, y + n - k / 2.0 - 1, width=k, capstyle="round",
                              fill=sk.mix("#5aafff", BG, .55 if (s._hot or s._grab is not None) else .32))

            def _press(s, e):
                h, n, y = s._span()
                if y <= e.y <= y + n: s._grab = e.y - y
                else: s._grab = n / 2.0; s._drag(e)
                s._draw()
            def _drag(s, e):
                if s._grab is None or not s._cmd: return
                h, n, y = s._span(); sp = s._hi - s._lo
                s._cmd("moveto", max(0.0, min(1.0, (e.y - s._grab) / float(max(1, h - n)) * (1 - sp))))
            def _up(s, e): s._grab = None; s._draw()

        class Scale(tk.Canvas):
            """Thanh kéo ngang bo tròn (thay Scale của Tk): rãnh mảnh + núm tròn. Nhận from_ / to / resolution / variable / command như Scale."""
            def __init__(s, master=None, cnf={}, **kw):
                kw = dict(cnf or {}, **kw)
                s._lo, s._hi, s._res = float(kw.get("from_", 0)), float(kw.get("to", 100)), float(kw.get("resolution") or 1)
                s._var, s._cmd, s._h = kw.get("variable"), kw.get("command"), sk.px(26)
                s._val = s._lo
                tk.Canvas.__init__(s, master, height=s._h, highlightthickness=0, bd=0, bg=sk.bg_of(master), cursor=kw.get("cursor", "hand2"))
                if s._var is not None:
                    s._sync(); s._var.trace_add("write", lambda *_: s._sync())
                for seq, fn in (("<Configure>", lambda e: s._draw()), ("<ButtonPress-1>", s._drag), ("<B1-Motion>", s._drag)): s.bind(seq, fn)

            def cget(s, k):
                return s._lo if k in ("from", "from_") else s._hi if k == "to" else s._res if k == "resolution" else tk.Canvas.cget(s, k)
            __getitem__ = cget
            def get(s): return s._val

            def set(s, v):
                v = max(s._lo, min(s._hi, s._lo + round((float(v) - s._lo) / s._res) * s._res)); s._val = v
                if s._var is not None: s._var.set(int(v) if float(v).is_integer() else v)
                else: s._draw()

            def _sync(s):
                try:
                    s._val = max(s._lo, min(s._hi, float(s._var.get())))
                    if s.winfo_exists(): s._draw()
                except Exception: pass

            def _draw(s):
                s.delete("all"); out = sk.bg_of(s.master)
                if out != str(tk.Canvas.cget(s, "bg")): tk.Canvas.configure(s, bg=out)
                w, h = max(1, s.winfo_width()), s._h; k = h / 2.0
                x = k + (s._val - s._lo) / max(1e-9, s._hi - s._lo) * (w - 2 * k); t = sk.px(6)
                s.create_line(k, k, w - k, k, width=t, capstyle="round", fill=sk.mix("#5aafff", out, .22))
                if x > k: s.create_line(k, k, x, k, width=t, capstyle="round", fill=ACC)
                d = sk.px(18); s._knob = sk.rr(d, d, d // 2, out, "#ffffff", "#dbe8ff", sk.mix(ACC, "#ffffff", .6), sk.ring(1))
                s.create_image(int(x), int(k), image=s._knob)

            def _drag(s, e):
                w = max(1, s.winfo_width()); k = s._h / 2.0; old = s._val
                s.set(s._lo + max(0.0, min(1.0, (e.x - k) / max(1.0, w - 2 * k))) * (s._hi - s._lo))
                if s._val != old and s._cmd: s._cmd(str(s._val))

        def Checkbutton(master=None, cnf={}, **kw):
            """Ô tích → công tắc gạt (vẫn là Checkbutton của Tk, chỉ thay hình)."""
            kw = sk.wrap(dict(cnf or {}, **kw)); out = str(kw.get("bg") or kw.get("background") or sk.bg_of(master))
            for k in ("selectcolor", "relief", "bd", "borderwidth", "indicatoron", "image", "selectimage", "compound", "offrelief", "overrelief", "highlightthickness",
                      "activebackground"): kw.pop(k, None)
            kw.setdefault("cursor", "hand2"); kw.setdefault("activeforeground", kw.get("fg", TXT))
            c = tk.Checkbutton(master, image=sk.switch(out, False), selectimage=sk.switch(out, True), compound="left", indicatoron=False, bd=0, relief="flat",
                               offrelief="flat", overrelief="flat", selectcolor=out, activebackground=out, highlightthickness=0, **kw)
            return c

        def Toplevel(master=None, cnf={}, **kw):
            w = tk.Toplevel(master, cnf, **kw); sk.chrome(w); return w

        sk.Frame, sk.Label, sk.Button, sk.Chip, sk.Entry, sk.Scrollbar, sk.Scale, sk.Checkbutton, sk.Toplevel = Frame, Label, Button, Chip, Entry, Scrollbar, Scale, Checkbutton, Toplevel
        sk.Page, sk.Sheet = page_classes(tk)


class PlainSkin:
    """Dự phòng: dựng vỏ lỗi (rất hiếm — bản Tk lạ) → app vẫn chạy bằng widget Tk thường, chỉ kém đẹp. Các tuỳ chọn riêng của vỏ được bỏ qua."""
    dp = 1.0
    def __init__(self, tk): self._tk = tk; self.Page, self.Sheet = page_classes(tk)
    def __getattr__(self, k): return getattr(self._tk, k)
    def px(self, n): return int(n)
    def chrome(self, win): pass
    def coin(self, out, d=18): return ""
    def _kw(self, kw):
        return {k: v for k, v in kw.items() if k not in ("radius", "kind", "tint", "pill", "dim")}
    def Frame(self, master=None, **kw): return self._tk.Frame(master, **self._kw(kw))
    def Label(self, master=None, **kw):
        if kw.get("tint"): kw.setdefault("fg", kw["tint"]); kw.setdefault("bg", master["bg"])
        return self._tk.Label(master, **self._kw(kw))
    def Button(self, master=None, **kw):
        kind = kw.get("kind") or "ghost"
        kw.setdefault("bg", {"primary": ACC, "danger": "#3a1d27", "flat": BG}.get(kind, LINE)); kw.setdefault("fg", kw.get("tint") or TXT)
        o = dict(activebackground="#4b8cff" if kind == "primary" else "#2a3a5c", activeforeground=TXT, relief="flat", bd=0, cursor="hand2"); o.update(self._kw(kw))
        return self._tk.Button(master, **o)


# logo cá voi thu nhỏ sẵn (PNG, nền = màu nền app) cho đầu trang / màn đăng nhập — cỡ theo độ phóng màn hình
LOGO_PNG = {
    36: "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAMAAADW3miqAAABIFBMVEX+/fr5+Pbz9fXg6fLI2Oy20vGvyeihxO6mvd6euuKZu+aetdmartSNuvCNtemMsOJ7ru6Qp9B0pueFm8iAlMFqoutlnehgm+ldl+VZmu5ZmOxWlu1WledTlu9TlOtSkupPketNkOpZjdpNjupMj+pKjupKjOhHjetIi+hGiudGiedDiOZrgLVHg9s9g+U3fuJbcqxIbrlGYKM4VJwsS5cYPJYVOI4ROJgUN44TN44RN5MTNo0SNo0RNpESNY0RNY0RNYwQNY8RNIwQNIwQNIsPNIwRM4wQM4wQM4oQM4kPM4wQMooPMYQOM4sNMYoKL4kJLokMLX4OK3QHLIgFKocDKYYCKYcCKIYAJ4UJJGILIlcAHX8HFS8HFCoHEicHEiY+nS1wAAAC5ElEQVR42o2UfW+iQBDGtxRfUBFB0QIt6mlRXooEqZZCBbu9q61VjKgYa/T7f4tb2rtrL+WP7iabwPzyTGYyz4Dj8XA47nfLKfxypsvdPo4ewRE9u5fbO5hw7m5fdkjkCA6H/XI4njwkQQ+T8XC5PxwQtBw+JSJv2NNwiaDjbviUEPVH9xCOPAifhrsj2L+ME3RGs3DmemEwgg/jlz3Y3U4SmGDQH4RB31qM4OR2B5Z3X4X8+XW+mO2bGcIK/Ie7JUjQgfZWIzssUbgoaVsbwglIqslbWGmmw5zKRH9hOw5MhKAb9iuUSBSMaBqs1n4yBAeb1zKTxulCgS4bi0+Q77r+33yRVS6en9c5gef5nPYB+bNVOH+n/FDDS9wFJ6DbYWsEgjzbdmz3/nlUKVzPUY/hDSoux7ZbTakuqz8IqQigH0Tb1Tq0F/lUyohQxd7GTHVqIidyglRNn2BSDniBpWmVsvlq4GzJWNvQXmtptluXGlJDp04AONUJ4IaFDEmmChZOsmlzM0C5MjLX4Oqc2KhiAAOpNg2ctUZekmkTJ2s8mXfCyMx0W0hFandlHGAnJ2dVVN3zlM6lsvkMw7MdMmtY6QbSafItoXOGYUiol7cA9OY3Gp1N1XiRF2s5PHum1LstuS039FgIu6pVtnELZtH0l5HjhBqXwTN1oSVcXlwKrSsiTlbS81YQN9O3fe+1Quq1IqPKSl1pKW2lrSIdgDE9wtjYfzruw/sCWyrxl3xX6IpdUepU4+rZHqVFH1MwCq7zGb0l15Wm2lTbikphONWTssbahR+j4gaPFepc7+hNRVQasqqe9XoM3d868BME3Vlo0FSxWtW7aqPH5BiKNu5XN3Ho0/j67iboG1olX0UaZdOw5tFPNw5M/jOC4y02q9dySaLK82i98J03fyIj/G8pzxkEJl0xw9mN473/ii31xZz+4jFce/4/o8fm/GrzEXTdj683m39rYXxr9XxriX1nHf4GxcAbTxdRSRAAAAAASUVORK5CYII=",
    54: "iVBORw0KGgoAAAANSUhEUgAAADYAAAA2CAMAAAC7m5rvAAABIFBMVEX///r9/Pn4+Pj19vbx9Pfe6PPT3uvL3vHI2OvI1OfG0OO90uu8yN60yOG1wNioye6ev+aiudqJtu2RrNh7rexxrPVuqPOHnstuoOJkoe9jnuljmN5dne9ame1Yl+pTluxWk+VRkutOku1OkOpxh7tQjN9MjuhLiuRJjupJjOZJi+hIi+hIieVFiuhFiOdCiOhBhuU/hOM/gN05f+U1fOFWbqw4cMo3VJ4lRZYXOo8UN44TN44ROJcROJYTNo0SNo0SNY0RNpIRNY8RNY0RNYwQNY8RNI0QNI0QNIwQNIsQM4kQMooPM4sNMYkLL4oPL3wILokGLIcOK3IOKnEFK4cCKYYGJ3kAJoUAJIMGImwHHmAIFjIHEykHEigHEicHEiabPdBYAAAFKUlEQVR42p2WC1eiWhSAyRRUFEReKiAqiIiKoDj4KMnRRmrUsGTpaDf//7+4B62ZuXXHmvZysQT53M+z94b2B3nc73fb+7up+0eZ3t1vd4cXA4GCy9PTfvfjdjS6dk/I9Wh0+2MXvPuMgS/b6eX1zc3NKQz8fH053R5eD7Cn/eP9hfvd/YB8dy/uHwMOAlof7y5u3Q/K7cXdI7AT2v+zf/g4FXAPAIGe9tu/oQJuu3+C9rupe/M32I073QEjt5fvRWPgDBzXnQzHw2NcLrd7aDe/Pq1s4q6X69VgMvM9/+qg7nq+g7aj0559m81kgrR9t89inaVz8G60hR5Gp5U5Kxah0hF5w+I5xF4F3M3oAbr7ehIbL7qxPC+KkQ4mNNPsuh9gX++g6elwTOa9WFbkxSwcF5qpIwbqGnov3oO1jHCFUiMaNrlYdzEcT4Kn72LuxJOJWLqdIsoxe+N53mI2GH8Acye+Z8cKuURE7tq23e321wvnA9iwt9xg6XIYSUbRQBJs13sfG6xWnUSyIBYqUtWoKZViIRXvvcWGg6v/ZMC3CZSqlcTis0iqhZOvMWfs+974t3ufRdB8g+ZVmteYbIPJqihVgV9hV95KJmzPebnvg/AXImlVVNRiRSlWJLXVIgsmesDG47Ez6IN3x3MbQ9DE/Ce16SCFYqYoKZKkKQqAOCICa0YswK4Wnuev16ux63hxBGdAVo9mXi17GF6SaEEBFoKPwCVDEBTm61EoyGfX7nZk2fb6SzuSpvKoffQOWBiN5qqSqChiVS0qJhuGQucQbJaBtuGqE0WjKI6DKu/DOMVzWG92tFBGKtWqItWrUqOmNAwudHYOsJTFYRD4TxJnhCxFReR+AqFoOoWtQfmA5x2YFou0qNECiKTOFGDoPAQkXSJZoM0HbvNMGk3MYkg6ywsphN3MnMHShnPAvHxVy1dq+WpNIwLq/AxWzGQH+DZeEikxjUe6BEJlhHyhqCBy35t9i1NNTdOMhmbUNUNvlCNnAQZRVjkRlPLVohfHKTxKgHBQ+SydF9JIVN5geLMUWCjqtNhkhDZ5dg7kDDaVlLwJEjD0emQiiUbTTDZXFHKSkOVYGMMVRRGqmqDVBE3Pqy34gIW4djnemx/S7cz9rt2RYxlVEovVosDCkUjK0DXN1Btms2Ea9eaXJPDsPAzCaBHyun8srslwsfI3NpyhSwItUCiSopoSLWl0qUEXdUY0ykSgKwwl+RKXWEx+HtOJM+yBPEmSmKXSVEvnqypfr/F1HVgo1MowFD4PA6pdAmcctL3fS9lZYlRbyqUZo1ozdd00mm1Db5vNtkVA4XA4dJay2l9inaAN/Y5dLbpwJodTeUZVGFVjVJ2RDKZkMEosFA5BkYxQasGglF63oOGyC1JRVPimxus1Xtf5RpOvGQIXhs4iqYpVzRx1ve5c/WUvQVhtUwfmNS1gngmuhlVGU5m6ZX0hEvZzo3x1TAeLBYlyhXaDUWuMajCqmVVN3rTEptXKxNnp8ki9aXjOzO9gKMnlWpbQNrJ1M1uzONLiMmSCtDfuy7F/08wnQ39ls1gymSK5FrDXssrxRBIj5e76RVXQzN+OjqGzWi9A1bBYNKc2xTLcWdtdf70YvKgKRsf/DSpnMAmqpoOXWhYJdzZ9bz4c/GpnwaD6w1icOL1lBy2TSSwI3nFe/Bz6YCyeGMJzmWDt1S+PXpQFQ/jUyPf99cpx3qxCwcg/tWAMh33nDwvGZ9eZzy1Pn13VPrkYfnYN/ezS+4kV+1+jQ6koy3dxdgAAAABJRU5ErkJggg==",
    72: "iVBORw0KGgoAAAANSUhEUgAAAEgAAABICAMAAABiM0N1AAABIFBMVEX///z8/fr4+Pj29vby9/ny9Pbt8PTl6/Lf6PHc4u3P3u7K1+nEzuK0zOixwdygweaKvPWctNiJsuZ8tPZ2rfGBptyAnMxopfJpnOBhoPFdnO9amu9ZmOtVl+1Yk+NTlOxQk+tPkettisBUjNhPkOpOjOJNj+pMjOZKjulJjOhJiuVGi+lFiehEiOlEiORBh+dChedDheFAhOQ+hOU9guRSfsU8f943fuI/dMhFY6gmR5cUOJEUN44TN44RN5QTN40RNpETNo0SNo0SNY0RNY0RNYwQNY4RNIwQNI0QNIwQNIsPNIwQM4sQM4oQM4kQMokOM4oOMIUOL3sKL4kGLIcNKm4DKoYCKIUAJoQEJHYJHE0IFzYIEyoHEygHEicHEiY5NI88AAAH9UlEQVR42q2YC3eaShDH8YkI8hAEURFERBDxLYivRqK51ybpNQGRJu3t9/8Wd415NLdJG9tMzh5J4v7OzJ/d2ZmFvj3YVzBub7bXV2frX9rZ1fX25vZ+0sGg+89///329WZ7dTI/+Xv9BvsbfPFqe/N1P+8ZCPx6cz2fn11cfFy/yT5eXJzN59c3d1OfQF+/fdnOTy4v10fZ5eXJfPvlPjzowLm9nl9erI+2i8v59e2BBB04n+b/rH/L/pl/OpCgfZC3n04+rX/TwNTbvU4Q0P3L9fy3OYA0v/4C3h0E/Nr+blwP0W0BBAIC/RlnTwIyQSCwk8s/A12egOCgbzfzj0dMWi4Wq8PDzH1anfMboNF2foRDC28XbGbgwfXCwP3rwSWgEnR7dfZ2j9xgPHQm4XLl+mPZ8S/uSR/Prm6hmyMcWgQynEYQ2Vv7TgqFKW/16NINtH271LPASeTEUhbGNx5K9MtxeTd7kHsLXZ+8ObLZDickji9KMDVO1YoGge8W97GdXENvyWOPkeGEwBcKQh5m04pgUFjgPmY66O2c9SyU4VoRmEZEkFpxhMrh9DFnQkesodX5OYZWq3Wxko8gukUhk83q8Z/HgNan3oRKpzJltZYiRlTS8SbT6Wy2OD0atD7dBBMHSzfaGRnHxp/DO9v5q8WxoPXSPQ9mSM4mIhB7Z7IsO2MPiH4kaD1dB+dIxsrBaRRNoxk0nU4jKcwJ3ONAs2V4LiNoVSqXu23DGPSajW63Xs2CpXkU6MPOk1Ek19VEUa2IgloHn+AdanY+OX4N5E7dF7asg6WyDZUXRLEoiJWCUFGKQkXliv0MDr2SdfzQP/2/PDs2SRClikDymkRzugqGRjMGEycHefhF0MwLHcrxn/s0DeV4NQsRiiToWkWs18FoqKJuVbPlfvVF0GkwpmA08Zw09YeJnJknCqrS0FW11VDVZktqjoYsjnfNZ6Cl695F4/oOghBMmnraSYDjnSNZTVBKlYoE5FEESa0XBUvGExAUL5vl5AG0AJC1FwSeu9pn0XSayHAEHjx5tPAnwyRdqAtkQRdpXlNorilxQyoGRWKRFNe+1+g8AJDN2HHG/ma18MdwhqRLFPYUGtAnlcAkoEuxritgqECnrpyCorFoFEJbgxxyB9qwKI6jqRQC45Pz9QRNkUxeIvBw9p3O+XK51air3VZdbbV0vddsyTEIYKIxiLAHWQzaJz4ZzhIEmc8z2TgbhmycpBmuhg4fEuk0dKJ5o1IRJE0RFU0FS1CTKkM4sudEo5GcaeMUtP8eizKMKJAkmYk7HhXP0BxNsxEn/HBYDP44maULaokWDJEsNio031TJKg4l9phYBGE4Ky0D0KnvJJlCgadJMi5/xuMEyRX4IgHDTjABr9HdTBCiwQN9CkCfQr2hFbS2KrIHd6IJiDDEKnK3RWYhhdZ4jsmm0yAuEGOhVKqValn4PPTc9TLAUEvqNup6r6VrvW5D7/UM3cLuBAJiJ6t9G+i5B602LpIp00Qm4owjBMlwpVKxUBKUNCaP/UnIphpg8ShgOWu6rqgGWI6GWU3E7gw4ZFcsxDnsfvDGU5l8lkihyTTJgFcvMLQoMmQmlZA/y7GsaBRpoSnQginRRVOlC4ZFQQdSFK61Czl0c5/YgJ44guEURWVpnuMVkd8POp9nETmRA9pU+EZT4etNjVdbGq/0h8novUM52xgh8m4KPRQHviNTOIbg5ZJSE0WlISmFKkthUDzXBrLo3dY+jxnNQbfVHLRHaCRx4GCWaedQb/mYak9P/TAMPAfJ1ARBlERRLORxsI2IWlMBmui6ZhqaYTZ1vaWro/vAEhG42jdHSSdYfJez3dl04e4mKYKjJZWhSwyBZrJ5pmIU6IpZoqW2SAvtCtCoO6Tu/Ykk8xw3wu529//SyGTnJBi+rvIcR5JMtydwjabINVoS1+ionNYB+lgsDCXi8Vgc+FO2+RqbmmyWPx5HU7CmLEWtl7MkV2toDavVbFpd07R6d6Nt9aw0iCsBUBBStU1bToz92QsH5HIzSVE9pUCTjKTrhqEbgGS2m6bRBg+ddrOf3weVSEShTHfPiTm76YsnLSiCYtkamWEkntbaPK12irTaF4FGCi32VVoDAgFMBM5ZQB826tynvx9T7XTnJPEsWWoWuXZH4JodoFFf4fQ+0Gigcw08kohASaJsm/yIgh84L520090Ywaoto3OnS7fVtgbtDhhty+r0LCARjGartt2xRxg63k1/Uo1M/QmWrtqG0eyYnf0wO+222e+AH2D5XM22+6Y9YpOU501/WtbMPJ+Cc9WSCTTS+gKtDSRaHah0ZaAzum0zBdsaySjqhBfuL+ojd71zwHapjmp8byAw2qDC1Acao9palbXt8nBIpVH5PJg+1VnrV0q/1SIIHApBMhRbHY1se2BbgwHQaJSBKBZHEXy4DNcfvm+XXy1GF64fjp39JATF2arV7w8GnRGGOTjGgpp9dzF93nb/pDx2P2x24Q6cUjIVyXCqLTGAA1oIH/xxtvjrWasMyuOfFeyrxXSx9vzQSzOMZFtDFPM2U9edLlY/9EfbX7cQq6nnwCN7NKRSlLdxX260QAvxlqbmAsMoILATrk9fvgTYNzVvaLNOvTFLyeMw+LB6pfPbt1lvafyWHqiCvYX76rXEvvF7Uyu6BIX58het6Ls1x+/Wrr/fBcK7XWm83yXL+137vN9F1Ptdjb3fZd2fXx/+B/3N0Gk4CgYVAAAAAElFTkSuQmCC",
    108: "iVBORw0KGgoAAAANSUhEUgAAAGwAAABsCAMAAAC4uKf/AAABIFBMVEX///////39//38/fz7+vr3+vr3+Pj29/f29vb09vf09Pfs8fXg6PHT3uzD1uq4zuetxeORwvqkuNiRt+V/t/d6sPODqt6BncttqfRroOViovJfnvBcnO1bmetVmO5XlepTlO1Sk+xOk+xpi8NTjuFPkOtPjuZOkOpNjeZLj+xLj+dLjelKjOhKieNIjelIi+hHiuhFi+hGielGiORCiOdDhuhEhuFAhuZUgsZCguA/guM9guI7f95MecE3edZCbbc8WqIkRZUTOJMTN44RN5QTN40RNpETNo0SNo0RNo0RNY0RNYwQNY8QNI4RNIwQNIwQNIsPNIsQM4oQMooOMokMMIcILogGK4cIK30DKIUBJ4QKI10IFzcHEygHEicHEiZwPnEiAAAOxElEQVR42r2aC1vaTBOGFxEVyYGEQxIOSSDEEAIJBJIQCAGMFj6wpbYYCta+//9ffBNrrT3b1joX7gWK3MzOs7OzB/TfV/bhBpqb99fX764uVn9gF1fvrq/f337Ih68/G32Luok4Z2cv/ogFtBdnZxHx5lvclzB4w/vrK3jz6zdvXr/+M9jr6H/hy15dv7/9wB/APnwA1MuzC3jz6i8NgBdnLwH34cP3YfAtrtdnq7d/TbrjvV2dra+/cA49YN28O7t4u3pCe3tx9u7mAQ19Zr1fnz2VV5+9O1u//0xD96zri4s3qye3NxcX1/c0dM86e/kPWEB7eXZPQ/es1evVP7HXq3sauovXi5f/iAW0ly/u4hbBYHitL96s/pm9uQCVfLiD3fz37uwfsoB29u7WNfQxYG9X/9TefgwbgoRys754/W9hry/WN5C40HM49sk1BOpYPYuBRtCzOHbnGnTjk0RsHgTni08vludBsPg2ahCz6yeQ/WIe7nbbqzvC/HK7213Nvpb/9dPA5uvNRJJG093VefQqPB/R0nQz/xZ2c/XXvTi/CmiEYuiYmW7PgTUlUAqlxl/SXl9c3aD3f81aXgZplOa4PDDG29nqkogzNQ47mIRf0d6jv+/FYMegvFAoFAUOQ9JmM0KMWaxyCXp7/lU//j3s1eU5RtbYAhgv4Giyo1M1XuRPCOx0vfwK9u7FX3bjIpzu0WVwrFgq8uUUfkXgLV6sntDoy358/eId+mt9LNfTFClErBJfqmSQROI2X63a9MH0avmlQtDFXw+y8y2d4ABV4sFqeDIBnqn8GCO3869qZfQEyWMzQWSNj1gir2ZiCHfV0ohBo23w1TufALaabxmU7o/6Nb5aUbkUIoYlX0J0uFz9A9jqVcjEUQKjpaos13CUb4wlRATrxT+BLV9tpxJDIJzTtB6Jj8Y0IqbrYD6bzRfzxXL5pLDVagaJeNNHREsfZtJjAvpwt9mCbcIwXK+XwezVE8JWC5hiIJNwvV4+mUL0dDK+tcl0Mj09DXfb1ewJYVHaCqfxtOtw+wjtxdCd7e8lUhhOjy+jtPxksPl8sx0hvFarETiRpvP5TCYPTRqMxOMIH28WTwWbzzabCYkwxhaEmtDydb3BVz1NbVUqfrdt1/KQorfn6GkCFm4nNErSfR/GNd+yRWhtV4YXLbfOi2LXd4nYZIOeJFg7QO3TtbbIV04qgiiKilIBUxQZ2nr9ROYbtRQZ/j1sudhOmX1AdSFdVcAZUanylYqoyKIcPSpVRRQaoplB48fAFufzn7CWoZRAZL4GhGK2KIuVErSyImQLckWp5FhFbnIEK6u1ZPoRsPP1drNc/rAPITEStQxeUEWFpVhN1goUe6JoJYpVFb1E5aqdMh4jhY5LpH4Jm0MvjSbhevmjmmCM0nYmFSfLEJ+CaFerSpF3wbUS72qqwZe6lTpHcm5nCEXRLwIShBspFY/RP55eUlhNzOPJTFERFddVlKrqehrABl5L1qtdzx+Ppb7vqr+ELS+3kzTCM2kk7YLvs45TnHxicJmm2qorYM2mUlfkVgueNZpK1x8zaWyfaKmGT8fQz2f8gNk/SGeoPEaEi+/5vSawfrWkCIKgiA2xqkXykzVNBtHrKn8y7tOpWCweT9V1xfuFZ7Mo+DRJZVgyNb36hjZb7ab7abYsVuRiToDPL+fKwBJyJU3TatmCP6KTKH54cLCHlTXNSyfuYcv5fLFYnAcw/SyCO6nPQyKVJgkqV6Dj029cm21OJxIis4VGtZmjCrqiRWpUIjWqWreQGzOpWOIgsb+fiOEsb3rkvRqhXIepJ9zuonb3sXKerwMMoygqy5W/AzvfjrAYSnAFAeLDgw4VRSwIrqpVC/ygKbowqwEqcQsjK1bPxfE72AK+5WQ6nY4YkiAIZrL5+EsakVQ2z5XKdOJrWLCTEJYnadcGBYrG0IMMZbieoSrw3Km4/RQ6PgAQ2EEs43u6i5HoTlVjDEEg42gPw3EsHmPC/62CDQNCzOTYUqFGYMvL5ZdjeYSIvum2qg2lAa51m40WDKum1m0327pqj1Lx4wOAgW8HB3Fu2On1Ewy6Ux2GRXMPmeGEcrRE2JuEwW4ax6EPc8VSoZ+kv5R+sJ0k8H6Fl0VFrVabstzU5Lqs6mq1qaqGXhkTseTBnR3Gsb7VcaSYhO6GSyxfZIVyucRmc1mKIqB0DqfpvTSwuBxbY9DkiyJwFk6xFMfyFVkuQtrTtDIrKg1VZAW1qQts0WegDz9ZMpYuF0wvH59+hIWTfZqi2GKhCKQssOj1FtIrRmVyRZbK9rE9KXzQjYv1DJZFWaqoVBRoda0FajQaBqhR75igxn7q4Cjy6aPt57NZ0SfwyzuBwODkcqVyoZijMpl0glzvRghLUxTHloq5Yia2j+jL1avPVSmN8t0CW2kp9RJbsdV6mRVszRDY0rCjy2w/jY4OP1kyjtvFQncUZ3boPtx0q1Yssmw+Q+F7kx2kIYrKcYViSai1uEw+g5htsPy8IKNtvjsYQpws24OM0XW9ZlPtun5PV9uudJC8Zx0exzLewIWOvZ+pF1fpBFMuQsgyFInozTSVSkewoiCU4VFv1IjUdLdezG6/2RiRrlpVu5rWbTZ7hm43Nbur2W2j29UtU/XTsc+wZALr9xzHx/H16h42xTCpwII60ilivaNRGuLFciWhHD3KZTGPyMk03C5W5+E0hddEraJoitLWtI6udjTN0NWuoUNrtvV+6vDo8OjWDg+PwDHd6vVjzC5An7UcxyWWShMEIib9AxB9LpcrlsHYAuTZMkfACp0chcE6wJOcKqpyqSArTbVcUFTDFFhZN9RKoWKaspePHR8dfYLtY7bVLfRvswL6PHLGCUyS8mkSg9oyCZmDzVI56EQWWqFSoPJ5Gv402oY0ymRLMJyyVLnZNECNhtEGNZptC9RoWtoI2z+6hx3t5YeWnO3frrDRg1w3wRBOM5IkMRkS/CrACDsRKqUcW69UyrlsLpORoOdpRJfYRlvVQI22YRRZ0dY7JZZ3zXaZLQ5UmLfuHTs6jhO+46ijKLfOHxapweZUIqLaOUXQDIBKwknrhBcq9agVSly/3x8RcRyqgDrUhKps257RVGzH03UdNNlta1ELSTF5eA87SvZ9y3H6sdsM9HA+m6134XQiMTSB4jQHKjw5EU5k8aRVOTkpcjDlkhgsw2hfbdnNZlcz7K5p6W2313FM07Wb8HI4aI7x/aMHss/71sDxyePbPI6+nHkX4Xa720KmQnRNECsiD6Uf1IAwIUppFN+LpdK1bkPR4NFWOx3dtFTT7HR6pmm2Dbvd1avj9OdOTB7HSOhEE5ahH6uKr2fqxQzWPvMQEj4NyaEEJKFQEssw/g7jiRSUh2q1US+X6pqpC0VVNXWxqOqmKRQ0o22KNVgGPgwY3udFxxxj+PLy1Q+XTOcvo4QE4qpWG5EauRxFptP5Wo3KikZbhrZt1rNZ3ux0s1Spa5qRGq3WGIRwnEx+Yu3jfZXKifAFJpvZTxaD8/UpBtmyUFfqxRxbjGaCXGtg8Czb6BoKyyq20WRZcWCahUiHZhF02BlBdQOs41uDPiT6Q5VloROZuykD/XBDaoQyNlRklfpJmYMRx9VsWdG6XU83jG4TtKdbbc80dcfwLNOE55YL88oxBCp5ayD6kWMNWl4/Rq5Xy5+vqRdrItm35WZdFiIWW7N1o2vYbrdrm7Zrm47peI4VtQPT6Tmeq47wffDn6KNbx3tpfzDwLH+cxE+v5r9YwMMcd4zXqlo9CliGK2tNvdPWzaYaCd0yewMDFAiYXg9as+f0BtIBCPCuExOJjG9ZESuFTcPZL3cLommHrKkCl4GUXGrwoqEahsCbes8QedPstU94Q+/1Tkpt07LqvOrRe8efYDGM83h1YPqjVOrBHP+TIjVan5D9YoZIg1DKVE7tWBUqWzUdBSbeXs+I1Njr5aiSaTksVfDJeKR6QO2n0q7Hg5T9/vFD1s9gsMqTECFRJMXJXSHH6j1LzrGq09NYtuL0DDbHD502tAPLKeSKfWz/1qt4kuQgXJVcYSwhfLIJHrfD82oGtSHO5LgWDFgt0p5pNLxur9dRPafXthueAzFTvUHPspsDKQVahLKe5LyBNxgYLowv+vQh6xe7BbD6Ok5JfaXnmK4HKugMPNAhtOCMOfCGvQHo0IPsN/B9bj92iJH5vu95/nBg+yMcMZur89/Yu4I5FY8xPsTG6pmQ5sAsp2OBDeCn50DrONbQcQaOm6G5lufB86HV8cEtbLxdzH9royzYRFvbI7fDV81OryMrZscyTyBkTqdR7VmO1ZajtlPtWr7vqSaAzao3ljBET7/ckH7MdlJwFTIoxYw4ttqxICvKPUfPZqvOoAOaBIdyWd4ZDFmqbDnDAmRIx/XHfTJy6yr4/S3AxWo7IWEak0b+QMzmqo6l5nLV4cCKdOg4bLY0BFi/7w6cQrYMi1oGhy93up19u3p8xG7BcrYJJ/QeIpj+yHf9IfScCJ88gO4aOJZV8bxBx5cwxvf98Ygh4giXgt36e6viR21Izxab7ZSBQigqGMDDse8PLHPoec7QGfreoAuZHcUYWD0jhDGTNaC+t7lw8cit9nkQ7s4nEo3vIRTHSDpy0h4OBkMwkDkM/gkdR6m0NFntNqvvoqKt9sceIiyCy81ut45qlDSUIjGMdrVI93ZT9aU94jQqX05h4boKfrAdFB0iPP54ZDkPglW4gRplOZ3QiGCzCniWoyLWNAyWYbieB/NXPz4//u2zmAUQ55fr3Riqhiw/HOpstNN9GgbRn5Y/P6y+/qMjrWWwoY99lYfKcQypgrxl/fr4+P2fHdbNt2nM90DqfZAFc3l1/hjW1c2fHUMGMPnQI4nGoJqdbC/njzry//MzTyj5YRAQ0nS7CZarR8P+6Oj41WU4kcbTcBfO5o/6h49Hx394KL5cbKBMXwSL3zoU/+Pj/nkwW/zO+6Pj/me9yPC8VzSe9fLJ816red4LQ896Fep5L3k97/W1572Y97xXDp/3MuXzXhN93guwz3u195kvLf/j69j/BwR/uc2s8FYJAAAAAElFTkSuQmCC",
}


# ================================================================ TRANG TRONG CÙNG CỬA SỔ (17/11d)
#   Trước đây mỗi lần bấm (Nạp tiền, Thuê máy, Gia hạn, Công cụ…) app bật 1 CỬA SỔ MỚI → nháy, che nhau, khó quay lại.
#   Nay mọi "hộp" là 1 TRANG nằm ngay trong cửa sổ app: thanh trên có ← Quay lại (hoặc phím Esc), trang trước vẫn giữ nguyên chỗ đang xem.
#   Hộp hỏi / báo (Có / Không, thông báo) cũng hiện ngay trong app thay hộp trắng của Windows.
try:
    import tkinter.messagebox as _mbx0                    # bản gốc của hộp báo — chỉ thay bằng hộp trong app khi CHƯA ai thay (bộ thử thay riêng)
    _MB_ORIG = {k: getattr(_mbx0, k, None) for k in ("askyesno", "showinfo", "showerror")}
except Exception:
    _MB_ORIG = {}
_PAGE_CLS = {}


def page_classes(tkm):
    """(Page, Sheet) dựng trên module tkinter `tkm` — dùng chung cho vỏ đẹp lẫn vỏ dự phòng.
       Page  = cột nội dung của 1 trang (có sẵn hàm của cửa sổ: title, geometry, protocol, lift… để mã hộp thoại cũ chạy y nguyên).
       Sheet = lớp phủ giữa trang (thay cửa sổ nhỏ bật lên, VD mở quà vòng quay)."""
    got = _PAGE_CLS.get(id(tkm))
    if got: return got

    class _Win:
        """Các hàm "cửa sổ" không còn ý nghĩa khi nằm trong trang → làm lặng lẽ."""
        def geometry(self, *a, **k): return ""
        def minsize(self, *a, **k): return None
        maxsize = resizable = transient = minsize
        def protocol(self, *a, **k): return ""
        def deiconify(self): pass
        withdraw = iconify = deiconify
        def attributes(self, *a, **k): return None
        def focus_force(self):
            try: tkm.Misc.focus_force(self)
            except Exception: pass

    class Page(_Win, tkm.Frame):
        def __init__(self, master, dlg, **kw):
            tkm.Frame.__init__(self, master, **kw); self._dlg = dlg; self._title = ""

        def title(self, t=None):
            if t is None: return self._title
            self._title = str(t); lab = getattr(self._dlg, "title_lab", None)
            try:
                if lab is not None and lab.winfo_exists(): lab.configure(text=self._title)
            except Exception: pass
        wm_title = title

        def grab_set(self): pass                          # trang không chặn cả app (hộp hỏi trong app tự chặn khi cần)
        def grab_release(self): pass

        def lift(self, *a):                               # "đưa hộp lên trước" = đưa trang này lên trên cùng
            try: self._dlg.app.raise_page(self._dlg)
            except Exception: pass

        def configure(self, cnf=None, **kw):
            r = tkm.Frame.configure(self, cnf, **kw)
            o = dict(cnf, **kw) if isinstance(cnf, dict) else dict(kw)
            bg = o.get("bg", o.get("background"))
            if bg:
                try: self._dlg._recolor(str(bg))
                except Exception: pass
            return r
        config = configure

    class Sheet(_Win, tkm.Frame):
        def __init__(self, master, width, height, **kw):
            kw.setdefault("class_", "Sheet")
            tkm.Frame.__init__(self, master, width=width, height=height, **kw)
            self.pack_propagate(False); self.grid_propagate(False); self._title = ""
            try: dp = max(1.0, float(self.tk.call("tk", "scaling")) / (96 / 72.0))
            except Exception: dp = 1.0
            self.place(relx=0.5, y=int(16 * dp), anchor="n"); self.tkraise()

        def title(self, t=None):
            if t is None: return self._title
            self._title = str(t)
        wm_title = title

        def grab_set(self):
            try: tkm.Frame.grab_set(self)
            except Exception: pass

    _PAGE_CLS[id(tkm)] = (Page, Sheet)
    return Page, Sheet


class Modal:
    """Hộp hỏi / báo NGAY TRONG app (thay hộp trắng của Windows): thẻ bo tròn giữa khu nội dung, chặn bấm chỗ khác tới khi trả lời.
       Chạy đồng bộ như messagebox (chờ bằng wait_variable — app vẫn vẽ, vẫn nhận dữ liệu trong lúc chờ)."""
    stack = []
    ICON = {"warning": ("⚠", "WARN"), "error": ("⛔", "BAD"), "info": ("ℹ", "SKY")}

    def __init__(self, app, title, message, kind="info", icon=None, default=None):
        tk = app.tk; root = app.root; self.app = app; self.kind = kind; self.done = False
        self.var = tk.StringVar(master=root, value="")
        st = getattr(app, "stage", None)
        try: host = st if st is not None and st.winfo_ismapped() else root
        except Exception: host = root
        try: hw = max(260, host.winfo_width())
        except Exception: hw = 480
        dp = getattr(tk, "dp", 1.0)
        W = int(min(hw - 32, 440 * dp))
        sym, col = self.ICON.get(icon or ("error" if kind == "error" else "info" if kind == "info" else ""), ("", "TXT"))
        col = {"WARN": WARN, "BAD": BAD, "SKY": SKY, "TXT": TXT}.get(col, TXT)
        self.shadow = tk.Frame(root, bg="#02060f", radius=22)
        self.card = c = tk.Frame(root, bg=CARD, highlightbackground=_mix(ACC, CARD, .55), highlightthickness=1, radius=18, class_="Modal")
        hd = tk.Frame(c, bg=CARD); hd.pack(fill="x", padx=20, pady=(18, 4))
        if sym: tk.Label(hd, text=sym, font=(FONT, 13, "bold"), fg=col, bg=CARD).pack(side="left", padx=(0, 8))
        tk.Label(hd, text=str(title or "CloudBlue"), font=(FONT, 12, "bold"), fg=TXT, bg=CARD, anchor="w", justify="left",
                 wraplength=int((W - 80) / max(dp, 1.0))).pack(side="left", fill="x", expand=True)
        tk.Label(c, text=str(message or ""), font=(FONT, 10), fg=_mix(TXT, DIM, .55), bg=CARD, anchor="w", justify="left",
                 wraplength=int((W - 44) / max(dp, 1.0))).pack(fill="x", padx=20, pady=(4, 0))
        bb = tk.Frame(c, bg=CARD); bb.pack(fill="x", padx=16, pady=(16, 16))
        self.btns = {}
        if kind == "yesno":
            danger = icon == "warning"
            yes = app.btn(bb, L("Có", "Yes"), lambda: self.answer("yes"), "danger" if danger else "primary", padx=22, pady=7)
            no = app.btn(bb, L("Không", "No"), lambda: self.answer("no"), "ghost", padx=18, pady=7)
            yes.pack(side="right"); no.pack(side="right", padx=(0, 8))
            self.btns = {"yes": yes, "no": no}; self.dflt = "no" if str(default or "yes") == "no" else "yes"
        else:
            okb = app.btn(bb, L("Đã hiểu", "OK"), lambda: self.answer("ok"), "primary", padx=22, pady=7); okb.pack(side="right")
            self.btns = {"ok": okb}; self.dflt = "ok"
        c.bind("<Destroy>", lambda e: e.widget is c and self.answer("no" if kind == "yesno" else "ok"))   # app đóng khi hộp đang mở → hộp tự trả lời, không treo
        c.bind("<Return>", lambda e: (self.answer(self.dflt), "break")[1])
        c.bind("<Escape>", lambda e: (self.cancel(), "break")[1])
        for b in self.btns.values():
            b.bind("<Return>", lambda e: (self.answer(self.dflt), "break")[1], add="+")
            b.bind("<Escape>", lambda e: (self.cancel(), "break")[1], add="+")
        c.place(in_=host, relx=0.5, rely=0.42, anchor="center", width=W)
        try:
            root.update_idletasks(); h = c.winfo_reqheight()
            self.shadow.place(in_=host, relx=0.5, rely=0.42, y=int(5 * dp), anchor="center", width=W + int(10 * dp), height=h + int(8 * dp))
        except Exception: pass
        self.shadow.tkraise(); c.tkraise()
        Modal.stack.append(self)
        try: c.grab_set()
        except Exception: pass
        try: self.btns[self.dflt].focus_set()
        except Exception: pass

    def answer(self, v):
        if self.done: return
        self.done = True
        try: self.card.grab_release()
        except Exception: pass
        for w in (self.card, self.shadow):
            try: w.destroy()
            except Exception: pass
        if self in Modal.stack: Modal.stack.remove(self)
        if Modal.stack:                                   # hộp hỏi chồng nhau → trả quyền chặn cho hộp bên dưới
            try: Modal.stack[-1].card.grab_set()
            except Exception: pass
        self.var.set(v)

    def cancel(self): self.answer("no" if self.kind == "yesno" else "ok")

    def wait(self):
        if not self.done:
            try: self.app.root.wait_variable(self.var)
            except Exception: pass
        return self.var.get()


def install_modals(app):
    """Hộp báo của app (askyesno / showinfo / showerror) → hộp trong app. Bộ thử hay nơi khác đã thay thì để yên."""
    try: import tkinter.messagebox as mb
    except Exception: return
    def ask(title=None, message=None, **o):
        return Modal(app, title, message, "yesno", o.get("icon"), o.get("default")).wait() == "yes"
    def info(title=None, message=None, **o):
        Modal(app, title, message, "info", o.get("icon")).wait(); return "ok"
    def err(title=None, message=None, **o):
        Modal(app, title, message, "error", o.get("icon") or "error").wait(); return "ok"
    for name, fn in (("askyesno", ask), ("showinfo", info), ("showerror", err)):
        cur = getattr(mb, name, None)
        if cur is not None and cur is _MB_ORIG.get(name): setattr(mb, name, fn)


# ================================================================ CỬA SỔ DANH SÁCH (tkinter)
# 17/11c: bảng màu "Thuỷ đêm" của app điện thoại (nền xanh đêm · tấm nổi · viền xanh mờ · chữ trắng xanh)
# 03/12: bảng "Trời xanh" (LIGHT) — nền trời nhạt · tấm trắng · viền xanh nhạt · chữ xanh đậm; màu trạng thái đậm hơn cho đủ tương phản trên nền sáng
# 12/12a (VTX2): ĐÚNG token web (index.html html[data-theme]) — Sáng: --bg · --card · --line2 (trên nền trắng) · --fg · --muted · --blue · --ok · --warn · --bad;
#   Tối: bg · panel · line .30 (trên panel) · fg · muted · blue · ok · warn · bad. Viền Tk chỉ 1px không đổ bóng → lấy mức --line2 cho đủ thấy (Tối vốn đã bằng mức này).
BG, CARD, LINE, TXT, DIM, ACC, OK, WARN, BAD = (("#e6f3ff", "#ffffff", "#bfd4fb", "#0a1a3a", "#4a5d82", "#2b6ef0", "#0e9f74", "#b26b00", "#e0354f") if LIGHT else
                                               ("#071226", "#0d1d3d", "#244978", "#e8f1ff", "#9fb4d8", "#3d86ff", "#3ce0b0", "#ffd666", "#ff6b81"))
MONEY = "#0f3fb3" if LIGHT else "#f2f7ff"          # màu TIỀN & ƯU ĐÃI (giá, tổng, số dư, % giảm) — 12/12a: token web --money (Sáng #0f3fb3 · Tối #f2f7ff)
def deal_badge(t):         # nhãn gói nói về GIÁ (Giá tốt, Rẻ, Tiết kiệm, Giảm…) = xanh ngọc #00c2ff như nhãn ưu đãi của web; nhãn khác (Bán chạy, Đề xuất, Mới…) = xanh điện #0b5fff như HOT / MỚI
    s = str(t or "").lower()
    return any(k in s for k in ("giá", "rẻ", "tiết kiệm", "giảm", "sale", "%", "best value", "saver", "cheap"))
SEL_A, SEL_B = ("#dbe8ff", "#dbe8ff") if LIGHT else ("#1c3f93", "#17336f")                                   # 03/12: nền ô ĐANG CHỌN (hệ điều hành, gói, số ngày…)
SEL_FG, SEL_SUB, SEL_RING = ("#0a1a3a", "#1f5fe0", "#2b6ef0") if LIGHT else ("#ffffff", "#cfe4ff", "#7cbcff")    # chữ chính · chữ phụ · viền của ô đang chọn
D_TXT, D_WARN = "#e8f1ff", "#ffd666"       # chữ / màu chờ SÁNG cố định — cho băng nổi nền tối (VPS GPU, VPS NVMe) ở cả 2 giao diện
D_OK, D_BAD = "#3ce0b0", "#ff6b81"          # 03/12: màu trạng thái SÁNG cố định — cho chữ nằm trên nền tối cố định (hộp vòng quay) ở cả 2 giao diện
BRAND = "#2b6ef0" if LIGHT else "#3d86ff"          # màu chữ "Blue" trong tên CloudBlue — 12/12a: token web --blue
STATUS = {"active": ("Đang chạy", OK), "pending": ("Đang tạo…", WARN), "expired": ("Hết hạn — chờ gia hạn", BAD), "error": ("Lỗi", BAD)}


def left_secs(iso):
    """Số giây còn lại tới hạn (không đọc được → coi như còn rất lâu)."""
    try: return (datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00")) - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
    except Exception: return 9e9


def fmt_left(iso):
    try:
        d = datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        s = (d - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
        if s <= 0: return "đã hết hạn"
        dd, hh, mm = int(s // 86400), int(s % 86400 // 3600), int(s % 3600 // 60)
        loc = d.astimezone().strftime("%H:%M %d/%m/%Y")
        return (f"còn {dd} ngày {hh} giờ" if dd else f"còn {hh} giờ {mm} phút") + f" · hết hạn {loc}"
    except Exception:
        return ""


# ================================================================ MUA MÁY · GIA HẠN · NẠP TIỀN (giống hệt web: cùng RPC Supabase, cùng giá)
CP_RAM = [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 16]
CP_CPU = [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 16]
CP_DAYS, CP_FPS, CP_QTY = [7, 15, 30, 60], [30, 60], [1, 2, 5, 10]
CP_RES = [("540x960", "Nhẹ máy"), ("720x1280", "HD"), ("720x1600", "HD+ dài"), ("1080x1920", "Full HD")]
CP_HARD = {"ram": 16, "cpu": 16, "fps": 60}                  # 11/12d · ngừng bán 32 nhân: trần tuyệt đối 16GB · 16 nhân; trần THẬT mỗi máy theo bản Android ở AND_LIM / bảng giá
AND_LIM = {"9": (8, 8), "12": (16, 16), "15": (16, 16), "7": (16, 16)}   # (RAM GB, nhân) tối đa 1 máy: Android 9 (LDPlayer) · 12 / 15 (MuMu) · 7 (bảng giá android_limits ghi đè)
CP_DEF = {"price_ram_gb_day": 2500, "price_cpu_day": 2000, "min_ram": 1, "max_ram": 16, "min_cpu": 1, "max_cpu": 16,
          "min_days": 1, "max_days": 90, "min_fps": 10, "max_fps": 120}
AND_DEF = "12"   # 11/12k · #97 (chủ shop): web · app điện thoại · app PC đều CHỌN SẴN Android 12 — khách hay bấm nhầm Android 9 (nhiều app không chạy)
AND_HINT = {"9": "Bản cũ", "12": "Khuyên dùng · chạy nhiều app nhất", "15": "Mới nhất", "7": "Nhẹ"}
RENEW_DAYS = [1, 3, 7, 15, 30, 60, 90]
TOP_AMTS = [50000, 100000, 200000, 500000, 1000000]
BANKS = {"970422": "MB Bank", "970436": "Vietcombank", "970407": "Techcombank", "970416": "ACB", "970432": "VPBank", "970418": "BIDV",
         "970415": "VietinBank", "970423": "TPBank", "970403": "Sacombank", "970405": "Agribank", "970441": "VIB", "970443": "SHB",
         "970448": "OCB", "970426": "MSB"}
ERRORS.update({                                                  # mã lỗi của SQL → câu dễ hiểu (PHONE_LOCKED phải đứng trước LOCKED)
    "INSUFFICIENT_BALANCE": "Số dư không đủ.", "PHONE_LOCKED": "Máy đang bị khoá, không gia hạn được. Liên hệ hỗ trợ.",
    "LOCKED": "⛔ Tài khoản đã bị cấm do vi phạm điều khoản sử dụng. Nếu là nhầm lẫn, liên hệ hỗ trợ kèm tên đăng nhập.", "MIN_AMOUNT": "Số tiền thấp hơn mức nạp tối thiểu.",
    "TOO_MANY": "Bạn có quá nhiều lệnh nạp đang chờ. Thử lại sau ít phút.",
    "BAD_RAM": "RAM nằm ngoài giới hạn cho phép.", "BAD_CPU": "Số nhân CPU nằm ngoài giới hạn cho phép.", "BAD_DAYS": "Số ngày nằm ngoài giới hạn cho phép.",
    "BAD_RES": "Độ phân giải không hợp lệ.", "BAD_FPS": "FPS nằm ngoài giới hạn cho phép.", "BAD_QTY": "Số lượng không hợp lệ.",
    "FPS_TOO_HIGH": "Máy dưới 4 nhân chỉ chọn tối đa 60 FPS.", "OUT_OF_STOCK": "Đã hết hàng.",
    "MAX_PER_USER": "Tài khoản đã đủ số máy cho phép — gia hạn máy đang có hoặc xoá máy cũ để thuê máy khác.",
    "FREE_OFF": "Ưu đãi miễn phí đã kết thúc.", "FREE_LIMIT": "Máy miễn phí vượt cấu hình tối đa cho phép.",
    "FREE_USED": "Mỗi tài khoản chỉ được dùng thử 1 máy miễn phí — bạn đã nhận rồi.", "FREE_ONE": "Máy miễn phí chỉ nhận 1 máy mỗi lần.",
    "FREE_NO_RENEW": "Máy miễn phí không gia hạn được — hãy thuê máy mới.",
    "OUT_OF_CAPACITY": "Máy chủ đã hết chỗ cho cấu hình này. Chọn cấu hình nhỏ hơn hoặc quay lại sau.",
    "SERVER_OFFLINE": "Máy chủ bản Android này đang bảo trì — chọn bản khác.", "BAD_ANDROID": "Bản Android này chưa bán — chọn bản khác.",
    "PHONE_GONE": "Máy đã bị xoá vì hết hạn quá 30 phút — hãy thuê máy mới.", "NO_PHONE": "Không tìm thấy máy.",
})


def num(v):
    try: return float(v)
    except (TypeError, ValueError): return 0.0


def vnd(v):
    return f"{round(num(v)):,}".replace(",", ".") + "đ"


def parse_iso(s):
    try: return datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError): return None


def now_utc(): return datetime.datetime.now(datetime.timezone.utc)


# ---- mã VietQR (chuẩn EMVCo / NAPAS 247) — giống hệt web: app ngân hàng quét là tự điền số tiền + nội dung ----
def _tlv(i, v): return i + str(len(v)).zfill(2) + v


def _crc16(s):
    c = 0xFFFF
    for ch in s:
        c ^= ord(ch) << 8
        for _ in range(8): c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return f"{c:04X}"


def vietqr(bin_, acc, amount, memo):
    cons = _tlv("00", "A000000727") + _tlv("01", _tlv("00", bin_) + _tlv("01", acc)) + _tlv("02", "QRIBFTTA")
    p = (_tlv("00", "01") + _tlv("01", "12") + _tlv("38", cons) + _tlv("53", "704") + _tlv("54", str(int(round(amount))))
         + _tlv("58", "VN") + _tlv("62", _tlv("08", memo)) + "6304")
    return p + _crc16(p)


def notify_admin(text, auth=None):
    """Báo Telegram cho shop (giống web) — không chờ, lỗi thì thôi. Web chỉ nhận khi kèm mã đăng nhập của khách."""
    def job():
        try:
            h = {"Authorization": "Bearer " + auth.token()} if auth else None
            http("POST", WEB + "/api/notify-admin", {"text": text}, h, timeout=8)
        except Exception: pass
    threading.Thread(target=job, daemon=True).start()


class Shop:
    """Đọc giá, chỗ trống, số dư, tài khoản ngân hàng — cùng bảng/RPC với web."""
    def __init__(self, auth): self.auth = auth

    def profile(self):
        rows = self.auth.rest(f"profiles?id=eq.{self.auth.uid}&select=*") or []
        return rows[0] if rows else {}

    def pricing(self):
        p = dict(CP_DEF)
        try:
            rows = self.auth.rest("cloudphone_pricing?id=eq.1&select=*") or []
            if rows: p.update({k: v for k, v in rows[0].items() if v is not None})
        except ApiError as e:
            if e.code == 401: raise
            log("pricing:", e)
        for k, h in (("max_ram", "ram"), ("max_cpu", "cpu"), ("free_max_ram", "ram"), ("free_max_cpu", "cpu"), ("max_fps", "fps")):
            if p.get(k) is not None: p[k] = min(int(num(p[k])) or CP_HARD[h], CP_HARD[h])     # không bán vượt sức máy ảo
        return p

    def status(self):
        try: return self.auth.rpc("cloudphone_status") or {}
        except ApiError as e:
            if e.code == 401: raise
            return {}

    def site(self):
        rows = self.auth.rest("settings?id=eq.1&select=data") or []
        d = (rows[0].get("data") or {}) if rows else {}
        set_web(d.get("web"))
        if isinstance(d, dict): SITE["d"] = d                 # 21/11f · bảo trì riêng VPS GPU (pc_maint) + kênh liên hệ shop (linkDc / linkZl / linkTg)
        return d

    def live_count(self):
        try: return len(self.auth.rest(f"cloud_phones?user_id=eq.{self.auth.uid}&status=in.(pending,creating,active,expired,cancelling)&select=id") or [])
        except ApiError: return 0


def set_web(u):
    """Tên miền web do admin đặt trong Supabase (settings.data.web, VD https://cloudblue.vn) — chỉ nhận link https hợp lệ."""
    global WEB
    u = str(u or "").strip().rstrip("/")
    if re.fullmatch(r"https://[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*\.[a-z]{2,}", u, re.I): WEB = u


SITE = {"d": {}}                                         # settings.data lần đọc gần nhất (Shop.site)

# 05/12 · G · Giảm giá theo số lượng (settings.data.qty_disc · bật khi settings.data.qty_disc_v >= 86)
_QD = {"t": 0.0, "q": None, "v": 0, "xs": None}          # 07/12 · xs: 🎄 giảm giá Noel (settings.data.xmas_sale* — máy chủ SQL v91)


def qd_load(app, force=False):
    """Tải cấu hình giảm giá theo số lượng qua REST — nhớ 60 giây."""
    if force or _QD["t"] <= 0.0 or time.time() - _QD["t"] > 60:
        try:
            rows = app.auth.rest("settings?id=eq.1&select=q:data->qty_disc,v:data->qty_disc_v,xs:data->xmas_sale,xp:data->xmas_sale_pct,"
                                 "xu:data->xmas_sale_until,xv:data->xmas_sale_v") or []
            row = rows[0] if rows and isinstance(rows[0], dict) else {}
            q, v = row.get("q"), row.get("v")
            _QD["xs"] = {"on": row.get("xs") is True, "p": row.get("xp"), "u": row.get("xu"), "v": row.get("xv")}
            _QD["q"] = q if isinstance(q, dict) else None
            if isinstance(v, bool): _QD["v"] = 0
            elif isinstance(v, (int, float)) and v == v and abs(v) != float("inf"): _QD["v"] = int(v)
            elif isinstance(v, str) and v.strip().isdigit(): _QD["v"] = int(v.strip())
            else: _QD["v"] = 0
        except Exception:
            pass
        _QD["t"] = time.time()
    return _QD


def qd_on():
    """Chỉ bật khi máy chủ đã chạy SQL v86 (settings.data.qty_disc_v >= 86)."""
    v = _QD.get("v")
    try: return not isinstance(v, bool) and int(v) >= 86
    except Exception: return False


def _qd_int(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)): return None
    if isinstance(v, float) and (v != v or abs(v) == float("inf") or not v.is_integer()): return None
    return int(v)


def qd_tiers(key):
    """Danh sách bậc hợp lệ [(q, p), ...] (sắp q tăng dần, tối đa 5 bậc, trùng q giữ bậc sau)."""
    if not qd_on() or not key: return []
    cfg = _QD.get("q")
    arr = cfg.get(key) if isinstance(cfg, dict) else None
    if not isinstance(arr, list): return []
    by_q = {}
    for x in arr:
        if not isinstance(x, dict): continue
        q, p = _qd_int(x.get("q")), _qd_int(x.get("p"))
        if q is None or p is None or not (2 <= q <= 999999999) or not (1 <= p <= 90): continue
        by_q[q] = p
    return sorted(by_q.items())[:5]


def xs_pct(key=None):
    """07/12 · 🎄 % giảm giá Noel (0 nếu tắt / máy chủ chưa có SQL v91 / quá ngày tự tắt). App chỉ bán cloud phone + máy thật → không có Clone.
       Quy tắc y hệt web + SQL v91: xmas_sale = true, xmas_sale_v >= 91, % = 1–2 chữ số (sai → 25), trần 90."""
    if key == "clone": return 0
    x = _QD.get("xs") or {}
    if not x.get("on"): return 0
    v = x.get("v")
    try:
        if isinstance(v, bool) or float(v) < 91: return 0
    except Exception: return 0
    u = x.get("u")
    if isinstance(u, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", u):
        try:
            end = datetime.datetime.strptime(u + " 23:59:59", "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone(datetime.timedelta(hours=7)))
            if datetime.datetime.now(datetime.timezone.utc) > end: return 0
        except Exception: pass
    r = x.get("p"); r = "" if r is None or isinstance(r, bool) else (str(int(r)) if isinstance(r, float) and r.is_integer() else str(r))
    p = int(r) if re.fullmatch(r"\d{1,2}", r) else 25
    return max(0, min(90, p))


def _xs_join(a, b):
    """Gộp giảm theo số lượng a% với giảm Noel b% (làm tròn như SQL v91): 100 − (100 − a)·(100 − b)/100, trần 90."""
    return min(90, 100 - ((100 - a) * (100 - b)) // 100)


def xs_apply(v, key=None):
    """11/12l · Áp % giảm giá Noel lên giá đã tính CTV (làm tròn nửa lên rồi sàn đồng — khớp web xsApply & SQL v91)."""
    s = max(0, int(math.floor(num(v) + 0.5)))
    p = xs_pct(key)
    return (s * (100 - p)) // 100 if p > 0 else s


def xs_low(v, key=None):
    """11/12l · Giá 'từ …' sau giảm giá Noel (khớp web xsLow)."""
    p = xs_pct(key)
    return num(v) * (100 - p) / 100.0 if p > 0 else num(v)


def qd_pct(key, qty):
    """% giảm của đơn: theo số lượng (0 nếu chưa bật / chưa đạt bậc) gộp 🎄 giảm giá Noel (07/12)."""
    try: n = int(qty)
    except Exception: n = 0
    pct = 0
    if n >= 2:
        for q, p in qd_tiers(key):
            if q <= n: pct = p
    x = xs_pct(key)
    return _xs_join(pct, x) if x else pct


def qd_best(key):
    """Bậc giảm cao nhất (q, p) hoặc None."""
    best = None
    for q, p in qd_tiers(key):
        if best is None or p > best[1] or (p == best[1] and q < best[0]): best = (q, p)
    return best


def qd_next(key, qty):
    """Bậc kế tiếp có % cao hơn bậc đang đạt (q, p) hoặc None."""
    try: n = max(1, int(qty))
    except Exception: n = 1
    ts = qd_tiers(key); hit = None
    for q, p in ts:
        if q <= n: hit = (q, p)
    for q, p in ts:
        if q > n and (hit is None or p > hit[1]): return (q, p)
    return None


def qd_apply(sub, key, qty):
    """Áp % giảm theo số lượng lên tạm tính (làm tròn xuống đồng — khớp máy chủ & web)."""
    s = max(0, int(round(num(sub))))
    p = qd_pct(key, qty)
    return (s * (100 - p)) // 100 if p > 0 else s


def qd_low(v, key):
    """Giá thấp nhất sau bậc giảm cao nhất (cho hiển thị 'từ …')."""
    b = qd_best(key); x = xs_pct(key)
    p = _xs_join(b[1] if b else 0, x) if x else (b[1] if b else 0)
    return num(v) * (100 - p) / 100.0 if p else num(v)


def qd_badge(key):
    """Nhãn ưu đãi theo số lượng (chuỗi rỗng nếu không có)."""
    ts = qd_tiers(key); b = qd_best(key); x = xs_pct(key)
    noel = f"🎄 Noel giảm {x}%" if x else ""
    if not b: return noel
    t = f"🏷️ Mua nhiều giảm đến {b[1]}%" if len(ts) > 1 else f"🏷️ Mua ≥ {b[0]} giảm {b[1]}%"
    return noel + "  ·  " + t if noel else t


def qd_hint(key, qty, sub0):
    """Dòng giảm đang đạt + gợi ý mua thêm để lên bậc kế tiếp."""
    ts = qd_tiers(key); x = xs_pct(key)
    if not ts and not x: return ""
    try: n = max(1, int(qty))
    except Exception: n = 1
    hit = None
    for q, p in ts:
        if q <= n: hit = (q, p)
    nxt = qd_next(key, n)
    parts = []
    if hit:
        after = qd_apply(sub0, key, n); saved = max(0, int(round(num(sub0))) - after)
        parts.append(f"🏷️ Giảm {hit[1]}% (mua ≥ {hit[0]}): −{vnd(saved)}" if saved > 0 and not x else f"🏷️ Giảm {hit[1]}% (mua ≥ {hit[0]})")
    if x:
        sv = max(0, int(round(num(sub0))) - qd_apply(sub0, key, n))
        parts.insert(0, f"🎄 Giảm giá Noel {x}%" + (f" + mua nhiều {hit[1]}%" if hit else "") + (f": −{vnd(sv)}" if sv > 0 else ""))
    if nxt:
        parts.append(f"💡 Mua thêm {nxt[0] - n} để được giảm {nxt[1]}%")
    return "  ·  ".join(parts)


def zalo_group_url():
    """23/11 · Link nhóm Zalo của shop (settings.data.joinZl — admin nhập trên web). Chỉ nhận link http(s) không có khoảng trắng; không có → ""."""
    u = str((SITE.get("d") or {}).get("joinZl") or "").strip()
    return u if re.match(r"(?i)^https?://[^\s\"'<>]+$", u) and len(u) <= 200 else ""


def pc_maint_msg(prof=None):
    """21/11f · Bảo trì riêng VPS GPU (admin bật ở web: Cài đặt → Bảo trì) → câu báo cho khách thường; không bảo trì / admin → ""."""
    d = SITE.get("d") or {}
    if not d.get("pc_maint") or (prof or {}).get("role") == "admin": return ""
    m = str(d.get("pc_maint_msg") or "").strip()[:200]
    return L("🛠 VPS GPU đang bảo trì", "🛠 GPU VPS is under maintenance") + (f" — {m}" if m else "") + ". " + L("Máy và dữ liệu của bạn vẫn giữ nguyên.", "Your machine and data are kept.")


def mmss(sec):
    sec = max(0, int(sec)); h, m, x = sec // 3600, sec % 3600 // 60, sec % 60
    return f"{h}:{m:02d}:{x:02d}" if h else f"{m}:{x:02d}"


def is_ctv(prof): return bool(prof) and prof.get("ctv_status") == "approved" and num(prof.get("ctv_discount")) > 0
def ctv(prof, v): return int(math.floor(v * (100 - num(prof.get("ctv_discount"))) / 100 + 0.5)) if is_ctv(prof) else v
def per_day(pr, ram, cpu): return ram * num(pr.get("price_ram_gb_day")) + cpu * num(pr.get("price_cpu_day"))


def free_live(pr):
    if not pr.get("free_on"): return False
    u = pr.get("free_until")
    if not u: return True
    d = parse_iso(u)
    return bool(d and d > now_utc())


# 11/12d · 🧪 Gói test Cloud Phone (settings.data.cp_test · bật khi settings.data.cp_test_v >= 94 · SQL v94)
def _cp_test_num(v):
    """Số hữu hạn hợp lệ (loại bool / None / chuỗi rỗng / NaN / Inf)."""
    if isinstance(v, bool) or v is None: return None
    if isinstance(v, str):
        v = v.strip()
        if not v: return None
    try: f = float(v)
    except (TypeError, ValueError): return None
    return f if math.isfinite(f) else None


def cp_test_cfg(site):
    """Đọc đối tượng settings.data.cp_test (không hợp lệ → {})."""
    c = site.get("cp_test") if isinstance(site, dict) else None
    return c if isinstance(c, dict) else {}


def _cp_test_c(site):
    if not isinstance(site, dict): return {}
    c = site.get("cp_test")
    return c if isinstance(c, dict) else ({} if "cp_test" in site or "cp_test_v" in site else site)


def cp_test_live(site):
    """Chỉ đang bật khi đủ 3 điều kiện: cp_test_v >= 94, on is True, cấu hình và giá hợp lệ."""
    if not isinstance(site, dict): return False
    v = _cp_test_num(site.get("cp_test_v"))
    if v is None or v < 94: return False
    c = cp_test_cfg(site)
    if c.get("on") is not True: return False
    d, r, u, p = _cp_test_num(c.get("days")), _cp_test_num(c.get("ram")), _cp_test_num(c.get("cpu")), _cp_test_num(c.get("price"))
    return (d is not None and 1 <= d <= 365 and r is not None and r >= 1
            and u is not None and u >= 1 and p is not None and p >= 0)


def cp_test_price(site):
    """Giá cố định cả gói (làm tròn xuống đồng, tối thiểu 0)."""
    p = _cp_test_num(_cp_test_c(site).get("price"))
    return max(0, math.floor(p)) if p is not None else 0


def cp_test_name(site):
    """Tên gói test (rỗng → 'Gói test')."""
    s = str(_cp_test_c(site).get("name") or "").strip()
    return s or "Gói test"


def cp_test_sum(site):
    """Tóm tắt cấu hình gói test: '{days} ngày · {ram}GB RAM · {cpu} nhân'."""
    c = _cp_test_c(site)
    d = int(_cp_test_num(c.get("days")) or 0)
    r = int(_cp_test_num(c.get("ram")) or 0)
    u = int(_cp_test_num(c.get("cpu")) or 0)
    return f"{d} ngày · {r}GB RAM · {u} nhân"


def cp_test_note(site):
    """Ghi chú gói test (tiếng Anh ưu tiên note_en, thiếu thì dùng note)."""
    c = _cp_test_c(site)
    vi = str(c.get("note") or "").strip()
    en = str(c.get("note_en") or "").strip()
    return (en or vi) if EN_UI else vi


def and_list(pr):
    out = []
    for v in str(pr.get("android_versions") or "9").split(","):
        v = v.strip()
        if re.fullmatch(r"\d{1,2}", v) and v not in out: out.append(v)
    return out or ["9"]


def and_lim(pr, v):
    """Trần 1 máy của bản Android v = min(trần chung trong bảng giá, trần của bản đó) → (RAM GB, nhân)."""
    al = pr.get("android_limits") if isinstance(pr.get("android_limits"), dict) else {}
    x = al.get(str(v)) if isinstance(al.get(str(v)), dict) else {}
    r0, c0 = AND_LIM.get(str(v), AND_LIM["9"])
    r, c = int(num(x.get("ram"))) or r0, int(num(x.get("cpu"))) or c0
    return (max(1, min(int(num(pr.get("max_ram"))) or r, r, CP_HARD["ram"])), max(1, min(int(num(pr.get("max_cpu"))) or c, c, CP_HARD["cpu"])))


def paid_cfg(p):
    """22/11 · SQL v49: cấu hình ĐÃ MUA (paid_ram / paid_cpu) → (RAM GB, nhân). Đổi sang bản Android trần thấp chỉ TẠM hạ,
       đổi về bản cao hơn thì được trả đủ. Chưa chạy v49 (không có cột) → = cấu hình đang chạy."""
    return (max(int(num(p.get("ram"))), int(num(p.get("paid_ram")))), max(int(num(p.get("cpu"))), int(num(p.get("paid_cpu")))))


def paid_tag(p):
    """" (đã mua 12 nhân)" khi máy đang tạm chạy thấp hơn cấu hình đã mua; không thì chuỗi rỗng."""
    pr_, pc_ = paid_cfg(p); r, c = int(num(p.get("ram"))), int(num(p.get("cpu")))
    if pr_ <= r and pc_ <= c: return ""
    what = " · ".join(x for x in (f"{pr_}GB" if pr_ > r else "", (f"{pc_} " + L("nhân", "cores")) if pc_ > c else "") if x)
    return f" ({L('đã mua', 'bought')} {what})"


def full_and(pr, p):
    """Các bản Android chạy được ĐỦ cấu hình đã mua của máy p (theo trần trong bảng giá)."""
    q = paid_cfg(p)
    vs = [v for v in dict.fromkeys(x.strip() for x in str((pr or {}).get("android_versions") or "9").split(",")) if v]
    return [v for v in vs if and_lim(pr or {}, v)[0] >= q[0] and and_lim(pr or {}, v)[1] >= q[1]]


def cp_opts(arr, lo, hi):
    """Các mức để bấm chọn trong [lo, hi] (luôn có đúng mức tối đa)."""
    return sorted({v for v in arr if lo <= v <= hi} | ({hi} if hi >= lo else set()))


def and_room(st, v):
    """Chỗ trống của máy chủ bản Android v → (online?, RAM trống, nhân trống) · None = máy chủ chưa báo theo từng bản."""
    m = st.get("android") if isinstance(st.get("android"), dict) else None
    if not m: return None
    a = m.get(v)
    if not isinstance(a, dict) or a.get("online") is False: return (False, 0, 0)
    return (True, num(a.get("free_ram")), num(a.get("free_cpu")))


def and_slots(st, v, ram, cpu):
    """11/12e · SQL v95: số máy (ram, cpu) xếp được theo "rooms" = [[RAM trống, nhân trống], …] của TỪNG máy chủ (đã trừ ngưỡng tự ngừng +
       đơn đang chờ) · None = SQL cũ chưa có rooms. Máy chủ chỉ nhận máy khi còn chỗ trên CHÍNH NÓ (trước so TỔNG → đơn 16GB treo rồi hoàn tiền)."""
    m = st.get("android") if isinstance(st.get("android"), dict) else None
    a = m.get(v) if m else None
    rs = a.get("rooms") if isinstance(a, dict) else None
    if not isinstance(rs, list): return None
    r0, c0, n = max(num(ram), 0.01), max(num(cpu), 0.01), 0
    for x in rs:
        if isinstance(x, (list, tuple)) and len(x) >= 2:
            n += max(0, min(int((num(x[0]) + 1e-6) // r0), int((num(x[1]) + 1e-6) // c0)))
    return n


def and_best_room(st, v, ram, cpu):
    """Máy chủ trống nhất cho cấu hình (ram, cpu) → (RAM trống, nhân trống) · None = không có rooms."""
    m = st.get("android") if isinstance(st.get("android"), dict) else None
    a = m.get(v) if m else None
    rs = [x for x in (a.get("rooms") if isinstance(a, dict) and isinstance(a.get("rooms"), list) else []) if isinstance(x, (list, tuple)) and len(x) >= 2]
    if not rs: return None
    b = max(rs, key=lambda x: min(num(x[0]) / max(num(ram), 0.01), num(x[1]) / max(num(cpu), 0.01)))
    return (num(b[0]), num(b[1]))


def and_why(st, v, ram, cpu):
    """'' = còn chỗ · 'off' = máy chủ bản này đang bảo trì / chưa có · 'full' = không đủ RAM/CPU cho cấu hình đang chọn."""
    r = and_room(st, v)
    if r is None: return ""
    if not r[0]: return "off"
    n = and_slots(st, v, ram, cpu)                   # 11/12e · SQL v95: theo TỪNG máy chủ
    if n is not None: return "" if n >= 1 else "full"
    return "full" if r[1] < ram or r[2] < cpu else ""


class Chips:
    """Hàng nút chọn 1 trong nhiều (giống web): bấm → set_(giá trị) → on_change()."""
    def __init__(self, app, parent, items, get, set_, on_change, why=None, wrap=0):
        tk = app.tk; self.get, self.why = get, why
        self.frame = tk.Frame(parent, bg=BG); self.labels = []
        row = None
        for i, (val, text) in enumerate(items):
            if row is None or (wrap and i % wrap == 0):
                row = tk.Frame(self.frame, bg=BG); row.pack(fill="x", anchor="w")
            lb = tk.Label(row, text=text, font=(FONT, 10, "bold"), bg=CARD, fg=TXT, padx=12, pady=6, justify="center",
                          highlightthickness=1, highlightbackground=LINE, cursor="hand2")
            lb.pack(side="left", padx=(0, 6), pady=3)
            def click(_e, v=val):
                if self.why and self.why(v): return
                set_(v); on_change()
            lb.bind("<Button-1>", click)
            self.labels.append((val, lb))
        self.paint()

    def paint(self):
        cur = self.get()
        for v, lb in self.labels:
            off = bool(self.why and self.why(v)); on = (v == cur) and not off
            lb.config(bg=ACC if on else CARD, fg="#55607a" if off else TXT, cursor="arrow" if off else "hand2",
                      highlightbackground=ACC if on else LINE)


TIER_COLORS = {"blue": "#6f8cff", "teal": "#2fd3c5", "amber": "#ffb547", "violet": "#a77bff", "rose": "#ff6b8a", "green": "#46d989", "sky": "#38bdf8", "gold": "#f5c451"}
TIERS_DEF = [   # 🎴 5 gói mặc định — giống web (admin chỉnh trên web thì app đọc settings.cp_tiers)
    {"id": "lite", "icon": "💬", "name": "Blue Lite", "vi": "Treo app · nuôi acc", "ram": 2, "cpu": 2, "fps": 30, "res": "", "badge": "", "color": "blue",
     "fvi": ["Zalo, Facebook, TikTok, Telegram", "Chạy 24/7 kể cả khi tắt máy tính"]},
    {"id": "game", "icon": "🎮", "name": "Blue Game", "vi": "Game nhẹ · treo cả ngày", "ram": 4, "cpu": 2, "fps": 30, "res": "", "badge": "", "color": "teal",
     "fvi": ["Game 2D, nhàn rỗi, cờ, bài", "Treo game nhẹ ổn định"]},
    {"id": "roblox", "icon": "🕹️", "name": "Blue Plus", "vi": "Treo game 1 tab mượt", "ram": 4, "cpu": 4, "fps": 30, "res": "", "badge": "🔥 Bán chạy", "color": "amber",
     "fvi": ["1 tab game, đồ hoạ thấp", "Game dùng ~2GB RAM — vẫn còn dư"]},
    {"id": "pro", "icon": "🚀", "name": "Blue Pro", "vi": "Treo 2–4 tab game", "ram": 8, "cpu": 8, "fps": 30, "res": "", "badge": "⭐ Đề xuất", "color": "violet",
     "fvi": ["2–4 tab game cùng lúc", "Mỗi tab thêm cần ~1,5–2GB RAM"]},
    {"id": "max", "icon": "🔥", "name": "Blue Max", "vi": "Game nặng 3D · 60 FPS", "ram": 12, "cpu": 8, "fps": 60, "res": "", "badge": "", "color": "rose",
     "fvi": ["Free Fire, Liên Quân, PUBG Mobile…", "Không có card đồ hoạ — game nặng có thể giật"]},
]


def tier_clean(s):
    """Thẻ hiện cho khách không nhắc tên game: "Roblox" → "game", "Blue Roblox" → "Blue Plus" (gói admin lưu từ trước cũng tự đổi — giống web)."""
    s = str(s or "")
    if "roblox" not in s.lower(): return s
    r = re.sub(r"\s{2,}", " ", re.sub(r"(?i)\bgame(\s+game)+\b", "game", re.sub(r"(?i)roblox", "game", re.sub(r"(?i)blue\s*roblox", "Blue Plus", s)))).strip()
    return r[:1].upper() + r[1:] if r and s[:1].isupper() else r


def tiers_list(site):
    """Gói đang bật (tối đa 8): settings.cp_tiers do admin chỉnh trên web, trống thì 5 gói mặc định."""
    a = (site or {}).get("cp_tiers") if isinstance(site, dict) else None
    out = []
    for t in (a if isinstance(a, list) and a else TIERS_DEF):
        if not isinstance(t, dict) or t.get("on") is False: continue
        ram, cpu, name = int(num(t.get("ram"))), int(num(t.get("cpu"))), tier_clean(str(t.get("name") or "").strip())
        if ram > 0 and cpu > 0 and name:
            fv = (t.get("fen") if EN_UI and t.get("fen") else None) or t.get("fvi") or []
            fit = [tier_clean(str(x).strip()) for x in fv if str(x).strip()][:3]
            out.append({"id": str(t.get("id") or name), "icon": str(t.get("icon") or "📱")[:4], "name": name[:24],
                        "vi": tier_clean((t.get("en") if EN_UI and t.get("en") else None) or t.get("vi"))[:60],
                        "ram": ram, "cpu": cpu, "fps": int(num(t.get("fps"))) or 30, "res": str(t.get("res") or ""), "badge": tier_clean(t.get("badge"))[:20],
                        "color": TIER_COLORS.get(t.get("color"), t.get("color") if re.match(r"^#[0-9a-fA-F]{6}$", str(t.get("color") or "")) else TIER_COLORS["blue"]),
                        "fit": fit})
    return out[:8]


def _mix(a, b, k):
    """Trộn 2 màu #rrggbb: a·k + b·(1−k)."""
    pa, pb = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x * k + y * (1 - k)) for x, y in zip(pa, pb))


class AndTiles:
    """Bước ① — ô hệ điều hành TO, chia đều 1 hàng: "Android" nhỏ · số bản to · gợi ý. Bấm → set_(v) → on_change()."""
    def __init__(self, app, parent, items, get, set_, on_change, why=None):
        tk = app.tk; self.get, self.why = get, why
        self.frame = tk.Frame(parent, bg=BG); self.tiles = []
        for i, (val, hint) in enumerate(items):
            self.frame.grid_columnconfigure(i, weight=1, uniform="and")
            t = tk.Frame(self.frame, bg=CARD, highlightthickness=1, highlightbackground=LINE, cursor="hand2", height=tk.px(86))
            t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0), pady=2); t.grid_propagate(False); t.pack_propagate(False)
            inner = tk.Frame(t, bg=CARD); inner.place(relx=.5, rely=.5, anchor="center")
            k = tk.Label(inner, text="Android", font=(FONT, 9, "bold"), bg=CARD, fg=DIM)
            n = tk.Label(inner, text=str(val), font=(FONT, 22, "bold"), bg=CARD, fg=TXT)
            h = tk.Label(inner, text=hint, font=(FONT, 8, "bold"), bg=CARD, fg=WARN)
            for w in (k, n, h): w.pack()
            def click(_e, v=val):
                if self.why and self.why(v): return
                set_(v); on_change()
            for w in (t, inner, k, n, h): w.bind("<Button-1>", click)
            self.tiles.append((val, hint, t, inner, k, n, h))
        self.paint()

    def paint(self):
        cur = self.get()
        for v, hint, t, inner, k, n, h in self.tiles:
            w = self.why(v) if self.why else ""; off = bool(w); on = (v == cur) and not off
            bg = SEL_A if on else CARD
            t.config(bg=bg, highlightthickness=2 if on else 1, highlightbackground=SEL_RING if on else LINE, cursor="arrow" if off else "hand2")
            inner.config(bg=bg)
            k.config(bg=bg, text="✓ Android" if on else "Android", fg=SEL_SUB if on else ("#55607a" if off else DIM))
            n.config(bg=bg, fg=SEL_FG if on else ("#55607a" if off else TXT))
            h.config(bg=bg, text=("Bảo trì" if w == "off" else "Hết chỗ") if off else hint, fg=BAD if off else WARN)


class TierList:
    """Bước ② — danh sách gói dọc (thấy đủ hết, không phải kéo ngang): bấm hàng nào chọn hàng đó → dlg.pick_tier(gói).
       Hàng đang chọn: viền màu gói + "✓ Đã chọn" + mở thêm "phù hợp". paint() tô lại theo dlg.tier_on()."""
    def __init__(self, dlg, parent, tiers):
        tk = dlg.app.tk; self.dlg = dlg; self.rows = []
        self.frame = tk.Frame(parent, bg=BG)
        for t in tiers: self.rows.append(self._row(t))

    def _row(self, t):
        tk = self.dlg.app.tk; acc = t["color"]; bg = _mix(acc, CARD, .14)
        c = tk.Frame(self.frame, bg=bg, highlightthickness=1, highlightbackground=_mix(acc, BG, .45), cursor="hand2")
        c.pack(fill="x", pady=(0, 8))
        bar = tk.Frame(c, bg=acc, width=4); bar.pack(side="left", fill="y", padx=(9, 0), pady=11)       # 17/11c: vạch màu thụt vào trong (thẻ đã bo góc)
        body = tk.Frame(c, bg=bg); body.pack(side="left", fill="both", expand=True, padx=(10, 12), pady=9)
        top = tk.Frame(body, bg=bg); top.pack(fill="x")
        ic = tk.Label(top, text=t["icon"], font=(FONT, 16), bg=bg, fg=TXT, width=2); ic.pack(side="left", padx=(0, 8))
        mid = tk.Frame(top, bg=bg); mid.pack(side="left", fill="x", expand=True)
        nm = tk.Label(mid, text=t["name"], font=(FONT, 12, "bold"), bg=bg, fg=_mix(acc, "#ffffff", .55), anchor="w"); nm.pack(fill="x")
        wl = [c, bar, body, top, ic, mid, nm]
        if t["vi"]: x = tk.Label(mid, text=t["vi"], font=(FONT, 9), bg=bg, fg=DIM, anchor="w"); x.pack(fill="x"); wl.append(x)
        ands = self.dlg.tier_ands(t); allv = and_list(self.dlg.pr)
        spec = f"{t['cpu']} nhân · {t['ram']}GB RAM · {t['fps']} FPS"
        if len(ands) < len(allv): spec += "   ·   Android " + (" / ".join(ands) if ands else "— vượt trần")
        sp = tk.Label(mid, text=spec, font=(FONT, 9, "bold"), bg=bg, fg=TXT, anchor="w"); sp.pack(fill="x"); wl.append(sp)
        rt = tk.Frame(top, bg=bg); rt.pack(side="right", padx=(8, 0)); wl.append(rt)
        if t["badge"]: b = tk.Label(rt, text=t["badge"], font=(FONT, 8, "bold"), bg="#00c2ff" if deal_badge(t["badge"]) else "#0b5fff", fg="#03203a" if deal_badge(t["badge"]) else "white", padx=8, pady=2, pill=True); b.pack(anchor="e"); wl.append(b)
        per = per_day(self.dlg.pr, t["ram"], t["cpu"])     # 11/12k · #95: giá GỐC / ngày y hệt thẻ gói web (trước "từ" + trừ bậc giảm cao nhất + Noel → rẻ hơn web 34%, không mua được)
        pr = tk.Label(rt, text=vnd(per), font=(FONT, 13, "bold"), bg=bg, fg=MONEY, anchor="e"); pr.pack(anchor="e")
        pd = tk.Label(rt, text="/ ngày", font=(FONT, 8), bg=bg, fg=DIM, anchor="e"); pd.pack(anchor="e"); wl += [pr, pd]
        btn = tk.Label(top, text="Chọn", font=(FONT, 9, "bold"), bg=_mix(acc, CARD, .30), fg=TXT, padx=12, pady=5, cursor="hand2", pill=True)
        btn.pack(side="right", padx=(10, 0)); wl.append(btn)
        more = tk.Frame(body, bg=bg)
        mw = []
        for f in t["fit"]: y = tk.Label(more, text="✓  " + f, font=(FONT, 9), bg=bg, fg=TXT, anchor="w"); y.pack(fill="x"); mw.append(y)
        z = tk.Label(more, text=f"≈ {vnd(per * 30)} / 30 ngày", font=(FONT, 8), bg=bg, fg=DIM, anchor="w"); z.pack(fill="x"); mw.append(z)
        def click(_e, t=t): self.dlg.pick_tier(t)
        for w in wl + [more] + mw: w.bind("<Button-1>", click)
        return t, c, btn, more, ic

    def paint(self):
        for t, c, btn, more, ic in self.rows:
            on = self.dlg.tier_on(t)
            c.config(highlightthickness=2 if on else 1, highlightbackground=t["color"] if on else _mix(t["color"], BG, .45))
            btn.config(text="✓ Đã chọn" if on else "Chọn", bg=t["color"] if on else _mix(t["color"], CARD, .30), fg="#06112b" if on else TXT)
            if on: more.pack(fill="x", padx=(ic.winfo_reqwidth() + 8, 0), pady=(6, 0))
            else: more.pack_forget()




class Dlg:
    """Trang con (mua / gia hạn / nạp…) — 17/11d: hiện NGAY TRONG cửa sổ app (không bật cửa sổ mới). Thanh trên: ← Quay lại + tiêu đề ·
       giữa cuộn được · dưới (tổng tiền + nút) đứng yên. Esc / ← = về trang trước (trang trước giữ nguyên chỗ đang xem)."""
    def __init__(self, app, title, w=580, h=700, grow=True):
        tk = app.tk; self.app = app; self.alive = True
        g = max(1.0, getattr(app, "scale", 1.0)) if grow else 1.0          # chữ to / màn hình phóng to → trang rộng theo
        self.pw_px = int(w * g)
        self.page = pg = tk.Frame(getattr(app, "stage", None) or app.root, bg=BG)     # nền trang (phủ hết khu bên trái)
        Page = getattr(tk, "Page", None) or page_classes(tk)[0]
        self.win = d = Page(pg, self, bg=BG)                                 # cột nội dung ở giữa (rộng tối đa ≈ cỡ hộp cũ)
        self.appbar = bar = tk.Frame(d, bg=BG); bar.pack(side="top", fill="x", padx=14, pady=(12, 2))
        self.back_btn = app.btn(bar, L("←  Quay lại", "←  Back"), self.close, "ghost", padx=12, pady=5, font=(FONT, 9, "bold"))
        self.back_btn.pack(side="left")
        self.title_lab = tk.Label(bar, text="", font=(FONT, 12, "bold"), fg=TXT, bg=BG, anchor="w")
        self.title_lab.pack(side="left", fill="x", expand=True, padx=(12, 0))
        d.title(title)
        d.bind("<Escape>", lambda e: (self.close(), "break")[1])
        self.foot = tk.Frame(d, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=20); self.foot.pack(side="bottom", fill="x")
        self._foot_on = None; self._foot_used = False; self._foot_job = None
        self.foot.bind("<Configure>", self._foot_fix, add="+")     # 17/11c: chân trang (tổng tiền + nút) nổi, bo tròn như thanh dưới của app điện thoại
        wrap = tk.Frame(d, bg=BG); wrap.pack(side="top", fill="both", expand=True)
        cv = tk.Canvas(wrap, bg=BG, highlightthickness=0); sb = tk.Scrollbar(wrap, orient="vertical", command=cv.yview)
        self.body = tk.Frame(cv, bg=BG); win = cv.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
        cv.configure(yscrollcommand=sb.set); cv.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        app.scrollers[str(d)] = cv
        if hasattr(app, "push_page"): app.push_page(self)

    def _grab(self):
        try:
            if self.alive: self.win.focus_set()
        except Exception: pass

    def _recolor(self, bg):
        """Trang đổi màu nền (VD vòng quay xanh sapphire) → nền 2 bên + thanh trên đổi theo."""
        for w in (getattr(self, "page", None), getattr(self, "appbar", None), getattr(self, "title_lab", None)):
            try:
                if w is not None: w.configure(bg=bg)
            except Exception: pass

    def _foot_fix(self, e=None):
        """Chân trang đã từng có nút → luôn nổi, có viền bo tròn (tải lại nội dung không làm chân biến mất rồi hiện lại);
           trang không dùng chân → thu gọn (không để 1 vệt viền trơ trọi)."""
        try:
            if self.foot.winfo_children(): self._foot_used = True
            on = self._foot_used
            if on == self._foot_on: return
            self._foot_on = on
            self.foot.configure(highlightthickness=1 if on else 0)
            self.foot.pack_configure(padx=12 if on else 0, pady=(2, 12) if on else 0)
        except Exception: pass

    def _foot_thaw(self):
        self._foot_job = None
        try:
            if not self.alive or not self.foot.winfo_exists(): return
            if self.foot.winfo_children(): self.foot.pack_propagate(True)
            else: self._foot_job = self.foot.after(150, self._foot_thaw)
        except Exception: pass

    def close(self):
        self.alive = False
        self.app.scrollers.pop(str(self.win), None)
        if hasattr(self.app, "pop_page"): self.app.pop_page(self)
        else:
            try: self.page.destroy()
            except Exception: pass

    def clear(self):
        try:                                               # 17/11d: giữ chiều cao chân trang trong lúc dựng lại (hết giật lên / xuống, hết "tắt rồi mở")
            h = self.foot.winfo_height()
            if self.foot.winfo_children() and h > 4:
                self.foot.configure(height=h); self.foot.pack_propagate(False)
                if self._foot_job is None: self._foot_job = self.foot.after_idle(self._foot_thaw)
        except Exception: pass
        for w in self.body.winfo_children(): w.destroy()
        for w in self.foot.winfo_children(): w.destroy()

    def label(self, parent, text, font=None, fg=TXT, **kw):
        return self.app.tk.Label(parent, text=text, font=font or self.app.f_t, fg=fg, bg=parent["bg"], anchor="w", justify="left", **kw)

    def section(self, title, right="", parent=None):
        tk = self.app.tk
        f = tk.Frame(parent or self.body, bg=BG); f.pack(fill="x", padx=18, pady=(12, 2))
        hr = tk.Frame(f, bg=BG); hr.pack(fill="x")
        self.label(hr, title, (FONT, 10, "bold"), DIM).pack(side="left")
        if right: self.label(hr, right, self.app.f_s, DIM).pack(side="right")
        return f

    def loading(self, text="Đang tải…"):
        self.clear(); self.label(self.body, text, self.app.f_t, DIM).pack(padx=18, pady=30)

    def bg(self, job, ok, fail=None):
        """Chạy việc mạng ở luồng nền → gọi ok/fail trên luồng giao diện (cửa sổ đã đóng thì thôi)."""
        def run():
            try:
                r = job()
                self.app.ui(lambda: self.alive and ok(r))
            except Exception as e:
                m = str(e) or "Có lỗi, thử lại."; log("shop:", traceback.format_exc())
                if isinstance(e, ApiError) and e.code == 401: self.app.ui(lambda: (self.close(), self.app.show_login(m)))
                elif fail: self.app.ui(lambda: self.alive and fail(m))
        threading.Thread(target=run, daemon=True).start()


# ================= 🏷️ MÃ GIẢM GIÁ khi thanh toán (SQL v23 promo_check · gửi kèm p_promo) — giống web / app điện thoại =================
class PromoBox:
    """Ô mã + nút Áp dụng + dòng kết quả. ctx() = tham số promo_check của ĐƠN ĐANG CHỌN (None = chưa đủ thông tin).
       Đổi đơn → mã đã áp dụng tự kiểm lại sau 0,6 giây; mã sai hẳn không kiểm lại (khỏi bị tính nhập sai); ô có chữ mà mã sai → không cho thanh toán."""
    RECHECK = ("PROMO_MIN_ORDER", "PROMO_CTX", "BAD_PLAN", "NO_PHONE", "NO_MACHINE", "NO_PRODUCT")

    def __init__(self, dlg, parent, scope, ctx, changed, rpc="promo_check"):
        tk = dlg.app.tk; self.dlg, self.scope, self.ctx, self.changed = dlg, scope, ctx, changed
        self.rpc = rpc or "promo_check"                                 # 28/11f: máy thật kiểm mã bằng realphone_promo_check (giá theo mẫu máy)
        self.code, self.key, self.r, self.busy, self.seq = "", "", None, False, 0
        self.frame = tk.Frame(parent, bg=parent["bg"])
        row = tk.Frame(self.frame, bg=parent["bg"]); row.pack(fill="x")
        tk.Label(row, text="🏷️", font=("Segoe UI Emoji", 12), bg=parent["bg"], fg=TXT).pack(side="left")
        self.ent = tk.Entry(row, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
        self.ent.pack(side="left", fill="x", expand=True, ipady=5, padx=(6, 6))
        dlg.app.btn(row, "Áp dụng", lambda: self.check(), "soft").pack(side="left")
        self.res = dlg.label(self.frame, "Mã giảm giá (nếu có) — nhập rồi bấm Áp dụng.", dlg.app.f_s, DIM, wraplength=520); self.res.pack(fill="x", pady=(3, 0))
        self.mine = tk.Frame(self.frame, bg=parent["bg"])                  # 🎫 mã của tôi dùng được cho loại đơn này — bấm là điền + áp dụng (SQL v35)
        cs = my_codes(scope)
        if cs:
            self.mine.pack(fill="x", pady=(4, 0))
            dlg.label(self.mine, "🎫 Mã của bạn:", dlg.app.f_s, DIM).pack(side="left")
            for c in cs[:4]:
                dlg.app.btn(self.mine, code_label(c), lambda v=str(c.get("code")): self.pick(v), "soft", padx=8, pady=2).pack(side="left", padx=(6, 0))
        self.ent.bind("<KeyRelease>", self._typed); self.ent.bind("<Return>", lambda *_: self.check())

    def pick(self, code):
        self.ent.delete(0, "end"); self.ent.insert(0, code); self.check()

    @staticmethod
    def norm(v): return re.sub(r"[^A-Z0-9]", "", str(v or "").upper())
    def _keynow(self):
        c = self.ctx()
        return "" if c is None else json.dumps([self.code, self.scope, c], sort_keys=True)
    def live(self):
        return self.r if self.r is not None and not self.busy and self.key and self.key == self._keynow() else None
    @staticmethod
    def use(x): return bool(x and x.get("ok") and x.get("kind") == "discount" and x.get("use_promo"))
    def price(self, normal):
        x = self.live(); return max(0, num(x.get("price"))) if self.use(x) else normal
    def send(self): return self.code if self.use(self.live()) else None

    def _typed(self, _e=None):
        c = self.norm(self.ent.get())
        if c == self.code: return
        self.code, self.r, self.key, self.busy = c, None, "", False; self.seq += 1
        self.paint(); self.changed()

    def order_changed(self):
        if not self.code or self.r is None or self.busy: return
        r = self.r
        if not (r.get("ok") and r.get("kind") == "discount") and not r.get("net") and r.get("err") not in self.RECHECK: return
        if self._keynow() == self.key: return
        self.seq += 1; s = self.seq; self.busy = True; self.paint()
        self.dlg.app.root.after(600, lambda: self.dlg.alive and s == self.seq and (setattr(self, "busy", False), self.check()))

    def check(self, then=None):
        self.code = self.norm(self.ent.get())
        if not self.code: self.r, self.key = None, ""; self.paint(); self.changed(); return then and then()
        c = self.ctx()
        if c is None:
            self.r, self.key = {"ok": False, "err": "PROMO_CTX"}, ""; self.paint(); self.changed(); return then and then()
        k = json.dumps([self.code, self.scope, c], sort_keys=True); self.seq += 1; s = self.seq; self.busy = True; self.paint()
        code, scope, fn = self.code, self.scope, self.rpc
        def job():
            try: return self.dlg.app.auth.rpc(fn, {"p_code": code, "p_scope": scope, **c}) or {"ok": False, "err": "PROMO_INVALID"}
            except ApiError as e:
                m = str(e); off = fn in m or "promo_check" in m or "schema cache" in m or "Could not find" in m
                return {"ok": False, "err": "PROMO_OFF" if off else m, "net": not off}
        def done(r):
            if s != self.seq: return
            self.busy, self.r, self.key = False, (r if isinstance(r, dict) else {"ok": False, "err": "PROMO_INVALID"}), k
            self.paint(); self.changed()
            if then: then()
        self.dlg.bg(job, done)

    def err_of(self, x):
        e = str(x.get("err") or "")
        if x.get("ok") and x.get("kind") == "gift": return code_text("PROMO_IS_GIFT")
        if e == "PROMO_MIN_ORDER" and x.get("min_order") is not None: return f"Mã chỉ dùng cho đơn từ {vnd(x.get('min_order'))} (đơn này {vnd(x.get('base'))})."
        if e == "PROMO_DAY_LIMIT":
            lim = int(num(x.get("limit")) or num((OFFERS["pub"] or {}).get("day_limit")))
            return f"Mỗi tài khoản dùng tối đa {str(lim) + ' ' if lim > 0 else ''}mã giảm giá mỗi ngày — hôm nay bạn đã dùng đủ, mai dùng tiếp nhé."
        return code_text(e or "PROMO_INVALID")

    def paint(self):
        if not self.dlg.alive or not self.res.winfo_exists(): return
        if self.busy: self.res.config(text="⏳ Đang kiểm tra mã…", fg=DIM); return
        r = self.r
        if not self.code or r is None: self.res.config(text="Mã giảm giá (nếu có) — nhập rồi bấm Áp dụng.", fg=DIM); return
        if self.use(r): self.res.config(text=f"✓ Giảm {vnd(r.get('discount'))} → còn {vnd(r.get('price'))}", fg=OK)
        elif r.get("ok") and r.get("kind") == "discount": self.res.config(text="ℹ Giá CTV của bạn đã rẻ hơn — mã sẽ không được dùng (không mất lượt).", fg=DIM)
        else: self.res.config(text="⚠ " + self.err_of(r), fg=BAD)

    def ensure(self, ok, err_lbl):
        """Trước khi trả tiền: ô trống → mua bình thường; có chữ → phải là mã dùng được cho chính đơn này."""
        if not self.norm(self.ent.get()): self.code = ""; return ok()
        def decide():
            y = self.live()
            if y and y.get("ok") and y.get("kind") == "discount": ok()
            else: err_lbl.config(text=(self.err_of(y) if y else "Chưa kiểm tra được mã, thử lại.") + " Sửa hoặc xoá mã giảm giá để thanh toán.", fg=BAD)
        decide() if self.live() is not None else self.check(decide)

    def fail(self, m):
        """Đơn bị từ chối vì mã → hiện lỗi dưới ô mã."""
        k = SAID.get(m)
        if k and k.startswith("PROMO_"): self.r, self.key = {"ok": False, "err": k}, self._keynow(); self.paint(); return True
        for k in ERRORS:
            if k.startswith("PROMO_") and ERRORS[k] == m:
                self.r, self.key = {"ok": False, "err": k}, self._keynow(); self.paint(); return True
        return False


# ================= 💎 TÍCH BLUE (SQL v27): điểm danh, nhiệm vụ hằng ngày, trả bằng Blue (1 Blue = 1đ) =================
BLUE = {"info": None, "t": 0.0}
def blue_n(v): return f"{int(num(v)):,}".replace(",", ".")
def blue_on(): i = BLUE["info"]; return bool(i and i.get("on"))
def blue_load(auth):
    """Đọc blue_info (gọi ở luồng nền) — chưa chạy SQL v27 / lỗi → None (ẩn mọi thứ, app chạy như cũ)."""
    try: i = auth.rpc("blue_info")
    except ApiError as e:
        if e.code == 401: raise
        i = None
    BLUE["info"] = i if isinstance(i, dict) and "on" in i else None; BLUE["t"] = time.time()
    return BLUE["info"]
def blue_use(pay):
    i = BLUE["info"]
    if not (i and i.get("on") and i.get("can_use")): return 0
    pct = max(0, min(100, int(num((i.get("cfg") or {}).get("max_pct") if (i.get("cfg") or {}).get("max_pct") is not None else 100))))
    return max(0, min(int(num(i.get("blue"))), int(max(0, pay) * pct // 100)))
def blue_todo():
    i = BLUE["info"]
    return sum(1 for t in ((i or {}).get("tasks") or []) if not t.get("done") and t.get("ready")) if blue_on() else 0
def vn_today():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=7)).strftime("%Y-%m-%d")
def blue_intro_text(i):
    """Cách nhận / dùng Blue theo cấu hình admin đang bật (con số đổi theo admin) — hộp giới thiệu lần đầu của app PC."""
    i = i or {}; c = i.get("cfg") or {}; ln = []
    ck, sb, sd = int(num(c.get("checkin"))), int(num(c.get("streak_bonus"))), int(num(c.get("streak_days")))
    if ck > 0: ln.append(f"📅 Điểm danh mỗi ngày: +{blue_n(ck)} Blue" + (f" (đủ {sd} ngày liền thưởng thêm +{blue_n(sb)})" if sb > 0 and sd > 0 else ""))
    names = {"play": "📱 Mở máy đám mây", "share": "🔗 Chia sẻ link mời", "invite": "👥 Bạn được mời nạp tiền"}
    for t in i.get("tasks") or []:
        if t.get("id") in names and num(t.get("got")) > 0: ln.append(f"{names[t['id']]}: +{blue_n(t.get('got'))} Blue mỗi ngày")
    if num(c.get("ref")) > 0: ln.append(f"🎁 Bạn được mời nạp tiền lần đầu" + (f" (từ {vnd(c.get('ref_min_topup'))})" if num(c.get("ref_min_topup")) > 0 else "") + f": +{blue_n(c.get('ref'))} Blue")
    if num(c.get("cashback")) > 0: ln.append(f"💸 Mỗi đơn trả bằng tiền: hoàn {'%g' % num(c.get('cashback'))}% thành Blue")
    mp = 100 if c.get("max_pct") is None else max(0, min(100, int(num(c.get("max_pct")))))
    out = "\n".join(ln) + "\n\nDùng Blue: bật \"💎 Trả bằng Blue\" khi thuê / gia hạn máy — 1 Blue = 1đ" + (f", tối đa {mp}% mỗi đơn." if mp < 100 else ", trả được cả đơn.")
    if not i.get("can_use") and i.get("need_topup", True): out += "\n🔒 Nạp tiền" + (f" từ {vnd(i.get('use_min_topup'))}" if num(i.get("use_min_topup")) > 0 else " ít nhất 1 lần") + " để mở khoá trả bằng Blue (vẫn tích bình thường)."
    return out + "\n\nXem lại bất cứ lúc nào: bấm nút 💎 trên app."
def blue_play_task(auth, say=None):
    """Nhiệm vụ "mở máy đám mây": cửa sổ máy nối được → nhận (mỗi ngày thử 1 lần / tài khoản; đã nhận / chưa bật thì im lặng)."""
    k, d = "blue_play_" + str(auth.uid or ""), vn_today()
    if not auth.uid or prefs().get(k) == d: return
    try: r = auth.rpc("blue_task", {"p_task": "play"}) or {}
    except ApiError as e:
        if e.code != 0: prefs({k: d})                    # đã nhận / chưa bật / chưa chạy SQL v27 → thôi hôm nay · mất mạng → lần mở sau thử lại
        return
    except Exception: return
    prefs({k: d})
    if say and int(num(r.get("got"))) > 0: say(f"💎 +{blue_n(r.get('got'))} Blue — nhiệm vụ mở máy hôm nay")


class BluePay:
    """Dòng "💎 Trả bằng Blue" trong bảng thuê / gia hạn. use(pay) = số Blue sẽ trừ cho đơn."""
    def __init__(self, dlg, parent, changed, on=False):
        tk = dlg.app.tk; self.dlg = dlg
        self.var = tk.BooleanVar(value=on)
        self.frame = tk.Frame(parent, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        self.cb = tk.Checkbutton(self.frame, text="  💎 Trả bằng Blue", variable=self.var, command=changed, font=(FONT, 10, "bold"), fg=TXT, bg=CARD,
                                 selectcolor=BG, activebackground=CARD, activeforeground=TXT, anchor="w", cursor="hand2")
        self.cb.pack(fill="x", padx=8, pady=(6, 0))
        self.sub = dlg.label(self.frame, "", dlg.app.f_s, DIM, wraplength=500); self.sub.pack(fill="x", padx=34, pady=(0, 6))
    def use(self, pay): return blue_use(pay) if self.var.get() else 0
    def paint(self, pay, hide=False):
        if not self.frame.winfo_exists(): return
        if hide or not blue_on(): self.frame.pack_forget(); return
        if not self.frame.winfo_manager(): self.frame.pack(fill="x", pady=(8, 0))
        i = BLUE["info"]; can = bool(i.get("can_use")); have = int(num(i.get("blue"))); u = self.use(pay)
        ok = can and have > 0
        if not ok and self.var.get(): self.var.set(False)
        self.cb.config(state="normal" if ok else "disabled")
        self.sub.config(text="🔒 Nạp tiền lần đầu để dùng Blue (Blue vẫn được tích)." if not can else
                        "Chưa có Blue — điểm danh, làm nhiệm vụ để tích (bấm 💎 Tích Blue trên danh sách máy)." if have <= 0 else
                        f"Trừ {blue_n(u)} Blue (= {vnd(u)}) · còn {blue_n(have - u)} Blue" if u > 0 else f"Bạn có {blue_n(have)} Blue · 1 Blue = 1đ")


class BlueDlg(Dlg):
    """💎 Tích Blue: số Blue, chuỗi điểm danh, nhiệm vụ hôm nay (điểm danh · mở máy · chia sẻ link mời · mời bạn), cách nhận thêm, lịch sử."""
    TASK = {"checkin": ("📅", "Điểm danh hôm nay", "Ngày nào cũng ghé là có Blue"),
            "play": ("📱", "Mở máy đám mây", "Mở 1 máy bất kỳ (app PC, app Android hoặc web) là tự nhận"),
            "share": ("📣", "Chia sẻ link mời", "Copy link CloudBlue của bạn gửi bạn bè / nhóm"),
            "invite": ("🤝", "Bạn được mời nạp tiền", "Có bạn đăng ký qua link của bạn và NẠP TIỀN trong hôm nay")}
    KIND = {"checkin": "Điểm danh", "streak": "Thưởng chuỗi", "task": "Nhiệm vụ", "ref": "Mời bạn", "cashback": "Hoàn đơn",
            "spend": "Đã dùng", "refund": "Hoàn lại", "admin": "Admin", "clawback": "Thu lại", "creator": "Kiếm tiền (video)"}

    def __init__(self, app):
        super().__init__(app, "💎 Tích Blue", 560, 720)
        self.loading("Đang tải…")
        self.bg(lambda: blue_load(app.auth), self.draw, lambda m: self.loading(m))

    def draw(self, i):
        tk = self.app.tk; self.clear()
        if not i or not i.get("on"):
            self.loading("Tích Blue đang tạm tắt." if i else "Chưa mở được Tích Blue — máy chủ chưa bật tính năng này."); return
        cfg = i.get("cfg") or {}
        hero = tk.Frame(self.body, bg=CARD, highlightbackground=ACC, highlightthickness=1); hero.pack(fill="x", padx=18, pady=(16, 0))
        tk.Label(hero, text=f"💎 {blue_n(i.get('blue'))} Blue", font=(FONT, 20, "bold"), fg=TXT, bg=CARD, anchor="w").pack(fill="x", padx=14, pady=(10, 0))
        mp = int(num(cfg.get("max_pct") if cfg.get("max_pct") is not None else 100))
        self.label(hero, "1 Blue = 1đ khi thuê / gia hạn điện thoại đám mây" + (f" (tối đa {mp}% mỗi đơn)" if mp < 100 else "")
                   + " — bật 💎 Trả bằng Blue lúc thanh toán.", self.app.f_s, DIM, wraplength=490).pack(fill="x", padx=14, pady=(0, 10))
        if i.get("hold"):
            self.label(self.body, "🧊 Blue của bạn đang được tạm giữ để kiểm tra (không nhận / không dùng được). Liên hệ hỗ trợ nếu cần.", self.app.f_s, WARN, wraplength=520).pack(fill="x", padx=18, pady=(8, 0))
        elif i.get("new_account"):
            self.label(self.body, f"🆕 Tài khoản mới — sau {int(num(i.get('min_age_h')) or 24)} giờ mới bắt đầu tích Blue được.", self.app.f_s, WARN, wraplength=520).pack(fill="x", padx=18, pady=(8, 0))
        elif not i.get("can_use") and i.get("need_topup"):
            self.label(self.body, "🔒 Nạp tiền" + (f" từ {vnd(i.get('use_min_topup'))}" if num(i.get("use_min_topup")) > 0 else " lần đầu") + " để mở khoá trả bằng Blue. Blue vẫn được tích bình thường.", self.app.f_s, WARN, wraplength=520).pack(fill="x", padx=18, pady=(8, 0))
        if num(i.get("day_cap")) > 0:
            self.label(self.body, f"Hôm nay đã nhận {blue_n(i.get('today_earned'))} / {blue_n(i.get('day_cap'))} Blue (điểm danh + nhiệm vụ)", self.app.f_s, DIM, wraplength=520).pack(fill="x", padx=18, pady=(6, 0))
        sd, st, today = int(num(cfg.get("streak_days"))), int(num(i.get("streak"))), bool(i.get("today"))
        if 0 < sd <= 14 and num(cfg.get("checkin")) > 0:
            f = self.section("Chuỗi điểm danh", f"{st} ngày liền" if st else "bắt đầu hôm nay")
            row = tk.Frame(f, bg=BG); row.pack(fill="x")
            filled = ((st - 1) % sd) + 1 if today else st % sd; now = filled if today else filled + 1
            for k in range(1, sd + 1):
                got, big = k <= filled, k == sd
                c = tk.Frame(row, bg=CARD, highlightbackground=ACC if k == now else (OK if got else LINE), highlightthickness=1)
                c.pack(side="left", fill="x", expand=True, padx=2)
                tk.Label(c, text="Hôm nay" if k == now else f"Ngày {k}", font=self.app.f_s, fg=DIM, bg=CARD).pack()
                tk.Label(c, text="✓" if got else "+" + blue_n(num(cfg.get("checkin")) + (num(cfg.get("streak_bonus")) if big else 0)),
                         font=(FONT, 10, "bold"), fg=OK if got else (ACC if big else TXT), bg=CARD).pack(pady=(0, 4))
        ts = i.get("tasks") or []
        f = self.section("Nhiệm vụ hôm nay", f"{sum(1 for t in ts if t.get('done'))}/{len(ts)} xong")
        self.msg = self.label(f, "", self.app.f_s, OK, wraplength=520)
        for t in ts:
            tid = t.get("id"); ic, name, sub = self.TASK.get(tid, ("⭐", tid, ""))
            if tid == "invite" and t.get("ready"): sub = "Bạn bạn mời đã nạp tiền hôm nay 🎉"
            if tid == "play" and not t.get("ready") and not t.get("done"): sub = "Cần có 1 máy đang chạy — thuê máy rồi mở là nhận"
            fr = tk.Frame(f, bg=CARD, highlightbackground=LINE, highlightthickness=1); fr.pack(fill="x", pady=(0, 6))
            tk.Label(fr, text=ic, font=("Segoe UI Emoji", 15), bg=CARD, fg=TXT, width=2).pack(side="left", padx=(10, 6), pady=8)
            if t.get("done"): self.label(fr, "✓ Đã nhận", (FONT, 10, "bold"), OK).pack(side="right", padx=12)
            else:
                act = {"checkin": ("Điểm danh", self.checkin), "share": ("Chia sẻ", self.share),
                       "invite": ("Nhận", lambda: self.task("invite")) if t.get("ready") else ("Copy link mời", self.share),
                       "play": ("Mở máy", self.close) if t.get("ready") else ("Thuê máy", lambda: (self.close(), self.app.open_order()))}.get(tid)
                if act: self.app.btn(fr, act[0], act[1], "primary" if tid in ("checkin", "share") or t.get("ready") else "soft").pack(side="right", padx=10)
            tx = tk.Frame(fr, bg=CARD); tx.pack(side="left", fill="x", expand=True, pady=6)
            self.label(tx, f"{name}   +{blue_n(t.get('got'))}", (FONT, 10, "bold"), TXT).pack(fill="x")
            self.label(tx, sub, self.app.f_s, DIM, wraplength=330).pack(fill="x")
        self.msg.pack(fill="x")
        more = []
        if num(cfg.get("ref")) > 0: more.append(f"• Bạn bè bạn mời nạp tiền lần đầu" + (f" từ {vnd(cfg.get('ref_min_topup'))}" if num(cfg.get("ref_min_topup")) > 0 else "") + f" (khác mạng / thiết bị): +{blue_n(cfg.get('ref'))} Blue mỗi bạn")
        if num(cfg.get("cashback")) > 0: more.append(f"• Mỗi đơn trả bằng tiền (thuê, gia hạn, nâng cấp, mua hàng): hoàn {num(cfg.get('cashback')):g}% bằng Blue")
        more.append("• Nhiệm vụ làm mới lúc 0 giờ mỗi ngày (giờ Việt Nam)")
        f = self.section("Nhận thêm Blue"); self.label(f, "\n".join(more), self.app.f_s, DIM, wraplength=520).pack(fill="x")
        items = i.get("items") or []
        if items:
            f = self.section("Lịch sử Blue")
            for x in items[:20]:
                r = tk.Frame(f, bg=BG); r.pack(fill="x")
                d = parse_iso(x.get("t")); dv = int(num(x.get("delta")))
                self.label(r, (d.astimezone().strftime("%d/%m %H:%M") + " · " if d else "") + str(x.get("note") or self.KIND.get(x.get("kind"), x.get("kind"))),
                           self.app.f_s, DIM).pack(side="left")
                self.label(r, ("+" if dv >= 0 else "−") + blue_n(abs(dv)), (FONT, 9, "bold"), OK if dv >= 0 else BAD).pack(side="right")
        bb = tk.Frame(self.foot, bg=CARD); bb.pack(fill="x", padx=16, pady=10)
        self.app.btn(bb, "Đóng", self.close, "soft").pack(side="right")
        self.app.refresh(quiet=True)

    def _after(self, r, okmsg):
        self.bg(lambda: blue_load(self.app.auth), lambda i: (self.draw(i), self.alive and self.msg.config(text=okmsg)))

    def checkin(self):
        def done(r):
            r = r or {}
            self._after(r, f"🎉 +{blue_n(num(r.get('got')) + num(r.get('bonus')))} Blue — đủ chuỗi {r.get('streak')} ngày!" if num(r.get("bonus")) > 0
                        else f"💎 +{blue_n(r.get('got'))} Blue — điểm danh ngày {r.get('streak')}")
        self.bg(lambda: self.app.auth.rpc("blue_checkin"), done, lambda m: (self.msg.config(text=m, fg=BAD) if self.alive else None))

    def task(self, tid):
        name = self.TASK.get(tid, ("", tid))[1]
        self.bg(lambda: self.app.auth.rpc("blue_task", {"p_task": tid}), lambda r: self._after(r, f"💎 +{blue_n((r or {}).get('got'))} Blue · {name}"),
                lambda m: (self.msg.config(text=m, fg=BAD) if self.alive else None))

    def share(self):
        def job():
            try:
                r = self.app.auth.rpc("ref_info") or {}
                return WEB + "/?ref=" + r["code"] if r.get("code") else WEB + "/"
            except Exception: return WEB + "/"
        def done(link):
            text = T("Thuê điện thoại Android đám mây chạy 24/7 ở CloudBlue — đăng ký qua link của mình nhé: ") + link
            try: self.win.clipboard_clear(); self.win.clipboard_append(text)
            except Exception: pass
            self.task("share")
            self.app.ui(lambda: self.alive and self.msg.config(text="📋 Đã copy link mời — dán gửi bạn bè / nhóm (Zalo, Facebook, Discord…).", fg=OK))
        self.bg(job, done)


# ================= 🎁 ƯU ĐÃI & 🎬 KIẾM TIỀN (SQL v35) — mọi con số / câu chữ do MÁY CHỦ trả về, app chỉ hiển thị =================
# promo_public() → pub {day_limit, topup{levels[{min,pct}],days,max}, trial{hours,days,need,ram,cpu}, wheel, creator{rate,per,video_max,month_max,
#                       day_submit,platforms,blue_min}, blue, ticker[{k,vi,en}]}
# promo_my()     → my  {day_limit, day_used, topup_got, codes[{code,pct,amount,expires_at,scopes,usable,used,share,src}], trial{on,hours,need,ok,used}}
# Máy chủ chưa chạy SQL v35 → pub = None → app ẩn hết, chạy như cũ.
OFFERS = {"pub": None, "my": None, "t": 0.0}
SRC_NAME = {"wheel": "🎡 Vòng quay", "topup": "💰 Ưu đãi nạp", "gift": "🎁 Quà tặng"}
PLATFORM = {"tiktok": "TikTok", "youtube": "YouTube", "facebook": "Facebook", "instagram": "Instagram", "other": "nền tảng khác"}
def offers_load(auth):
    """Đọc promo_public + promo_my (gọi ở luồng nền). Chưa chạy SQL v35 → None (ẩn mọi thứ); mất mạng / máy chủ lỗi tạm → giữ bản cũ."""
    def soft(e): return e.code == 0 or e.code >= 500
    try: p = auth.rpc("promo_public")
    except ApiError as e:
        if e.code == 401: raise
        if soft(e): OFFERS["t"] = time.time(); return OFFERS
        p = None
    except Exception: p = None
    m = None
    if isinstance(p, dict):
        try: m = auth.rpc("promo_my")
        except ApiError as e:
            if e.code == 401: raise
            m = OFFERS["my"] if soft(e) else None
        except Exception: m = None
    OFFERS.update(pub=p if isinstance(p, dict) else None, my=m if isinstance(m, dict) else None, t=time.time())
    return OFFERS
def offers_fresh(auth, age=30.0):
    if time.time() - OFFERS["t"] > age: offers_load(auth)
    return OFFERS
def offers_sec(k):
    v = (OFFERS["pub"] or {}).get(k); return v if isinstance(v, dict) else None
def offers_topup():
    t = offers_sec("topup"); return t if t and t.get("levels") else None
def offers_text(o):
    o = o or {}
    return str((o.get("en") if EN_UI else None) or o.get("vi") or "")
def trial_hours(pr): return max(0, int(num((pr or {}).get("free_hours"))))
def trial_need(pr): return max(0, int(num((pr or {}).get("free_need_topup"))))
def trial_dur(pr):
    h = trial_hours(pr); return f"{h} giờ" if h > 0 else f"{int(num((pr or {}).get('free_days'))) or 1} ngày"
def trial_my():
    t = (OFFERS["my"] or {}).get("trial"); return t if isinstance(t, dict) else None
def trial_err(pr, admin=False):
    """"" = nhận được · không thì lý do. Chưa có SQL v35 / chưa tải xong → "" (máy chủ tự kiểm khi đặt)."""
    t = trial_my()
    if admin or not t: return ""
    if t.get("used"): return "Mỗi tài khoản chỉ được dùng thử 1 máy miễn phí — bạn đã nhận rồi."
    if not t.get("ok") and trial_need(pr) > 0: return f"Dùng thử miễn phí dành cho tài khoản đã nạp 1 lần từ {vnd(trial_need(pr))}."
    return ""
def trial_locked(pr, admin=False):
    t = trial_my(); return bool(not admin and t and not t.get("used") and not t.get("ok") and trial_need(pr) > 0)
def my_codes(scope=None):
    cs = (OFFERS["my"] or {}).get("codes") or []
    return [c for c in cs if isinstance(c, dict) and c.get("usable") and (scope is None or scope in (c.get("scopes") or []))][:6]
def code_label(c):
    return f"{c.get('code')}  −" + (f"{int(num(c.get('pct')))}%" if num(c.get("pct")) > 0 else vnd(c.get("amount")))
def offers_hint(dlg):
    """Dòng '🎁 Lần nạp này được tặng mã giảm N%' / '📱 Mở dùng thử…' dưới ô số tiền (hộp Nạp tiền)."""
    l = getattr(dlg, "oh", None)
    try:
        if l is None or not l.winfo_exists(): return
    except Exception: return
    amt = getattr(dlg, "amt", 0); out = []; tc = offers_topup(); my = OFFERS["my"] or {}
    if tc and not my.get("topup_got"):
        best = max([int(num(x.get("pct"))) for x in tc["levels"] if isinstance(x, dict) and amt >= num(x.get("min"))] or [0])
        if best > 0: out.append(f"🎁 Lần nạp này được tặng mã giảm {best}% cloud phone")
    tr = offers_sec("trial"); t = trial_my()
    if tr and t and not t.get("used") and not t.get("ok") and num(tr.get("need")) > 0 and amt >= num(tr.get("need")):
        out.append(f"📱 Mở dùng thử 1 cloud phone {int(num(tr.get('hours')))} giờ miễn phí" if num(tr.get("hours")) > 0 else "📱 Mở dùng thử 1 cloud phone miễn phí")
    l.config(text="\n".join(out))
    if out and not l.winfo_manager(): l.pack(fill="x", pady=(6, 0))
    elif not out and l.winfo_manager(): l.pack_forget()

def offers_after_top(dlg, amt):
    """Nạp xong (hộp Nạp tiền): đọc lại ưu đãi của tôi → báo mã vừa được tặng / lượt dùng thử vừa mở. Máy chủ quyết định, app chỉ hiện."""
    old = OFFERS["my"]; app = dlg.app
    if old is None: OFFERS["t"] = 0; return                       # chưa từng tải (chưa chạy SQL v35) → không đoán
    had = {str(c.get("code")) for c in (old.get("codes") or []) if isinstance(c, dict)}; was_ok = bool((old.get("trial") or {}).get("ok"))
    def show(_r):
        my = OFFERS["my"] or {}; t = my.get("trial") or {}; tk = app.tk
        new = [c for c in (my.get("codes") or []) if isinstance(c, dict) and c.get("usable") and c.get("src") == "topup" and str(c.get("code")) not in had]
        opened = bool(t.get("on") and t.get("ok") and not t.get("used") and not was_ok)
        try:
            bb = dlg.done_btn.master
            if new:
                dlg.label(dlg.foot, f"🎁 Bạn được tặng mã giảm giá cloud phone:  {code_label(new[0])}  — mã nằm ở 🎁 Ưu đãi, bấm chọn khi thuê / gia hạn máy.",
                          (FONT, 9, "bold"), OK, wraplength=540).pack(fill="x", padx=16, pady=(4, 0), before=bb)
            if opened:
                h = int(num(t.get("hours")))
                dlg.label(dlg.foot, f"📱 Đã mở dùng thử 1 cloud phone {str(h) + ' giờ ' if h > 0 else ''}miễn phí.", (FONT, 9, "bold"), OK, wraplength=540).pack(
                    fill="x", padx=16, pady=(4, 0), before=bb)
                app.btn(bb, "📱 Nhận máy dùng thử", lambda: (dlg.close(), OrderDlg(app, True)), "soft").pack(side="right", padx=(0, 8))
        except Exception: log("offers:", traceback.format_exc())
        try: app._paint_offers()
        except Exception: pass
    dlg.bg(lambda: offers_load(app.auth), show)


TICK_BG, TICK_RING = "#2a2106", "#7d6216"


class Ticker:
    """📣 Dòng chữ chạy ưu đãi trên cùng màn danh sách máy (bấm → hộp Ưu đãi). Chữ trôi sang trái ~40 px / giây, nối vòng liên tục."""
    GAP = "      •      "
    def __init__(self, app, holder):
        tk = app.tk; self.app = app; self.text = ""; self.x = 0.0; self.w = 1; self.job = None
        self.h = max(26, tk.px(26))
        self.box = tk.Frame(holder, bg=TICK_BG, highlightbackground=TICK_RING, highlightthickness=1, radius=99, cursor="hand2")     # 17/11c: viên thuốc vàng như app điện thoại
        self.cv = tk.Canvas(self.box, height=self.h, bg=TICK_BG, highlightthickness=0, cursor="hand2")
        for w in (self.box, self.cv): w.bind("<Button-1>", lambda e: OffersDlg(app))

    def set(self, items):
        t = self.GAP.join(x for x in items if x)
        if t == self.text: return
        self.text = t
        if not t:
            self.stop()
            try: self.cv.pack_forget(); self.box.pack_forget()
            except Exception: pass
            return
        import tkinter.font as tkfont
        f = tkfont.Font(family=FONT, size=10, weight="bold"); unit = t + self.GAP
        self.w = max(1, f.measure(unit)); self.cv.delete("all")
        self.cv.create_text(0, self.h // 2, text=unit * (2 + int(2600 / self.w)), anchor="w", fill="#ffe7a3", font=f, tags="t")      # lặp đủ dài để phủ kín cửa sổ rộng
        self.x = 0.0
        if not self.cv.winfo_manager():
            self.box.pack(fill="x", padx=18, pady=(10, 0)); self.cv.pack(fill="x", padx=self.h // 2 + 2, pady=1)       # chữ chạy trong phần thẳng của viên thuốc
        if self.job is None: self._step()

    def _step(self):
        self.job = None
        try:
            if not self.text or not self.cv.winfo_exists(): return
            self.x -= 1.2
            if self.x <= -self.w: self.x += self.w
            self.cv.coords("t", self.x, self.h // 2)
            self.job = self.cv.after(30, self._step)
        except Exception: self.job = None

    def stop(self):
        if self.job is not None:
            try: self.cv.after_cancel(self.job)
            except Exception: pass
            self.job = None


class OffersDlg(Dlg):
    """🎁 Ưu đãi: mã của tôi · ưu đãi khi nạp · dùng thử · vòng quay · Kiếm tiền · Blue (giống hộp Ưu đãi trên web)."""
    def __init__(self, app):
        super().__init__(app, "Ưu đãi", 600, 720)
        self.draw()
        self.bg(lambda: offers_load(app.auth), lambda _r: self.draw())

    def card(self, title):
        tk = self.app.tk
        c = tk.Frame(self.body, bg=CARD, highlightbackground=LINE, highlightthickness=1); c.pack(fill="x", padx=18, pady=(10, 0))
        self.label(c, title, (FONT, 11, "bold"), TXT).pack(fill="x", padx=12, pady=(10, 2))
        return c

    def copy(self, v, lbl):
        try: self.app.root.clipboard_clear(); self.app.root.clipboard_append(v)
        except Exception: pass
        try: lbl.config(text=f"✓ Đã chép mã {v}", fg=OK)
        except Exception: pass

    def codes(self):
        tk = self.app.tk; my = OFFERS["my"]
        if my is None: return
        cs = [c for c in (my.get("codes") or []) if isinstance(c, dict)]
        c = self.card("🎫 Mã của tôi")
        msg = self.label(c, "Chỉ dùng cho cloud phone: nhập ở ô 🏷️ Mã giảm giá khi thuê / gia hạn / nâng cấp máy — hoặc bấm chọn mã ngay dưới ô đó.",
                         self.app.f_s, DIM, wraplength=530)
        if not cs: self.label(c, "Chưa có mã nào. Mã từ ưu đãi nạp, vòng quay, quà tặng sẽ nằm ở đây.", self.app.f_s, DIM, wraplength=530).pack(fill="x", padx=12, pady=(0, 10)); return
        now = now_utc()
        for x in cs[:12]:
            ok = bool(x.get("usable")); exp = parse_iso(x.get("expires_at"))
            st = ("Đã dùng" if x.get("used") else "Dùng được đến " + (exp.astimezone().strftime("%H:%M %d/%m") if exp else "") if ok
                  else "Hết hạn" if exp is not None and exp <= now else "Đã tắt")
            r = tk.Frame(c, bg=BG, highlightbackground=LINE, highlightthickness=1); r.pack(fill="x", padx=12, pady=2)
            tk.Label(r, text=f"{int(num(x.get('pct')))}%" if num(x.get("pct")) > 0 else vnd(x.get("amount")), font=(FONT, 10, "bold"), fg=OK if ok else DIM, bg=BG, width=6).pack(side="left", padx=6, pady=6)
            if ok: self.app.btn(r, "Chép", lambda v=str(x.get("code")): self.copy(v, msg), "soft", padx=10, pady=2).pack(side="right", padx=8)
            tx = tk.Frame(r, bg=BG); tx.pack(side="left", fill="x", expand=True)
            tk.Label(tx, text=str(x.get("code")), font=("Consolas", 10, "bold"), fg=TXT if ok else DIM, bg=BG, anchor="w").pack(fill="x")
            tk.Label(tx, text=SRC_NAME.get(x.get("src"), "🎁 Mã giảm giá") + " · " + st + (" · 🤝 tặng bạn bè được" if ok and x.get("share") else ""),
                     font=(FONT, 8), fg=DIM, bg=BG, anchor="w").pack(fill="x")
        msg.pack(fill="x", padx=12, pady=(4, 10))

    def draw(self):
        if not self.alive: return
        tk = self.app.tk; app = self.app; self.clear()
        pub = OFFERS["pub"]; my = OFFERS["my"] or {}
        self.app.btn(self.foot, "Đóng", self.close, "soft").pack(side="right", padx=16, pady=10)
        if not pub:
            self.label(self.body, "Hiện chưa có ưu đãi nào.", self.app.f_t, DIM).pack(padx=18, pady=30); return
        top = bool(my_codes())
        if top: self.codes()
        tc = offers_topup()
        if tc:
            c = self.card("💰 Ưu đãi khi nạp")
            for x in tc["levels"]:
                if isinstance(x, dict): self.label(c, f"Nạp 1 lần từ {vnd(x.get('min'))}  →  mã giảm {int(num(x.get('pct')))}%", (FONT, 10, "bold"), MONEY).pack(fill="x", padx=12)
            self.label(c, f"Mỗi tài khoản nhận 1 mã (mức cao nhất của lần nạp đó), dùng 1 lần, hạn {int(num(tc.get('days')) or 7)} ngày"
                          + (f", giảm tối đa {vnd(tc.get('max'))}" if num(tc.get("max")) > 0 else "") + ". Chỉ dùng cho cloud phone: thuê, gia hạn, nâng cấp máy.",
                       self.app.f_s, DIM, wraplength=530).pack(fill="x", padx=12, pady=(4, 0))
            app.btn(c, "Nạp tiền", lambda: (self.close(), app.open_topup()), padx=12, pady=5).pack(anchor="w", padx=12, pady=(8, 10))
        tr = offers_sec("trial")
        if tr:
            h = int(num(tr.get("hours"))); need = int(num(tr.get("need"))); t = trial_my() or {}
            c = self.card(f"📱 Dùng thử cloud phone {str(h) + ' giờ' if h > 0 else str(int(num(tr.get('days')) or 1)) + ' ngày'} miễn phí")
            self.label(c, (f"Dành cho tài khoản đã nạp 1 lần từ {vnd(need)}. " if need > 0 else "") + f"Mỗi tài khoản 1 máy (tối đa {int(num(tr.get('ram')))}GB RAM · {int(num(tr.get('cpu')))} nhân). "
                          "Hết giờ, máy và dữ liệu tự xoá — muốn dùng tiếp thì thuê máy.", self.app.f_s, DIM, wraplength=530).pack(fill="x", padx=12)
            if t.get("used"): self.label(c, "✓ Bạn đã dùng thử rồi.", self.app.f_s, DIM).pack(fill="x", padx=12, pady=(6, 10))
            elif t and not t.get("ok") and need > 0: app.btn(c, f"Nạp {vnd(need)}", lambda: (self.close(), app.open_topup(need)), padx=12, pady=5).pack(anchor="w", padx=12, pady=(8, 10))
            else: app.btn(c, "Nhận máy dùng thử", lambda: (self.close(), OrderDlg(app, True)), padx=12, pady=5).pack(anchor="w", padx=12, pady=(8, 10))
        wh = offers_sec("wheel")
        if wh and wheel_live(WHEEL["st"]):
            c = self.card("🎡 Vòng quay may mắn")
            self.label(c, offers_text(wh), self.app.f_s, DIM, wraplength=530).pack(fill="x", padx=12)
            app.btn(c, "Mở vòng quay", lambda: (self.close(), wheel_open(app)), "soft", padx=12, pady=5).pack(anchor="w", padx=12, pady=(8, 10))
        cr = offers_sec("creator")
        if cr:
            c = self.card("🎬 Kiếm tiền")
            self.label(c, f"Làm video về CloudBlue: {blue_n(cr.get('per'))} view = {blue_n(cr.get('rate'))} 💎 Blue. View tăng thì nhận thêm.", self.app.f_s, DIM, wraplength=530).pack(fill="x", padx=12)
            app.btn(c, "Xem cách làm", lambda: (self.close(), CreatorDlg(app)), "soft", padx=12, pady=5).pack(anchor="w", padx=12, pady=(8, 10))
        bl = offers_sec("blue")
        if bl and blue_on():
            c = self.card("💎 Blue"); self.label(c, offers_text(bl), self.app.f_s, DIM, wraplength=530).pack(fill="x", padx=12, pady=(0, 10))
        dl = int(num(pub.get("day_limit")))
        if dl > 0:
            self.label(self.body, f"🎟 Mỗi tài khoản dùng tối đa {dl} mã giảm giá mỗi ngày." + (f"  Hôm nay: {int(num(my.get('day_used')))}/{dl}" if OFFERS["my"] is not None else ""),
                       self.app.f_s, DIM, wraplength=540).pack(fill="x", padx=18, pady=(10, 0))
        if not top: self.codes()
        tk.Frame(self.body, bg=BG, height=14).pack()


class CreatorDlg(Dlg):
    """🎬 Kiếm tiền: luật + gửi link video + danh sách video của tôi (báo view mới). creator_my / creator_submit / creator_report."""
    def __init__(self, app):
        super().__init__(app, "Kiếm tiền", 620, 780)
        self.data = None
        self.draw()
        self.reload()

    def reload(self):
        def ok(r): self.data = r if isinstance(r, dict) else {}; self.fill()
        def fail(m):
            self.data = self.data or {}; self.fill()
            if hasattr(self, "err"): self.err.config(text=m, fg=BAD)
        self.bg(lambda: self.app.auth.rpc("creator_my"), ok, fail)

    def draw(self):
        tk = self.app.tk; app = self.app; self.clear()
        cr = offers_sec("creator")
        app.btn(self.foot, "Đóng", self.close, "soft").pack(side="right", padx=16, pady=10)
        if not cr:
            self.label(self.body, "Chương trình Kiếm tiền đang tạm tắt.", app.f_t, DIM).pack(padx=18, pady=30); return
        hero = tk.Frame(self.body, bg=CARD, highlightbackground=OK, highlightthickness=1); hero.pack(fill="x", padx=18, pady=(14, 0))
        self.label(hero, f"{blue_n(cr.get('per'))} view = {blue_n(cr.get('rate'))} 💎", (FONT, 18, "bold"), OK).pack(fill="x", padx=14, pady=(10, 0))
        self.label(hero, "1 💎 Blue = 1đ khi thuê / gia hạn cloud phone", app.f_s, DIM).pack(fill="x", padx=14)
        self.sum = self.label(hero, "", (FONT, 9, "bold"), TXT); self.sum.pack(fill="x", padx=14, pady=(4, 10))
        pl = [str(x) for x in (cr.get("platforms") or [])]
        pf = ", ".join(PLATFORM.get(x, x) for x in pl if x != "other") + (" và nền tảng khác" if "other" in pl else "")
        caps = " · ".join(x for x in (f"Tối đa {blue_n(cr.get('video_max'))} 💎 / video" if num(cr.get("video_max")) > 0 else "",
                                      f"{blue_n(cr.get('month_max'))} 💎 / tháng" if num(cr.get("month_max")) > 0 else "",
                                      f"gửi tối đa {int(num(cr.get('day_submit')))} video / ngày" if num(cr.get("day_submit")) > 0 else "") if x)
        f = self.section("Cách làm")
        for t in ("1. Quay video giới thiệu CloudBlue — ví dụ treo game 24/7 trên cloud phone, cách thuê máy, so sánh giá.",
                  f"2. Đăng công khai lên {pf}. Nói hoặc ghi rõ tên web {WEB.split('//')[-1]}.",
                  "3. Dán link video vào ô bên dưới. Admin mở video kiểm tra rồi cộng 💎 theo số view.",
                  "4. View tăng thì bấm “Báo view mới” — mỗi lần duyệt cộng thêm 💎 cho phần view mới."):
            self.label(f, t, app.f_t, TXT, wraplength=540).pack(fill="x", pady=1)
        for t in ("• " + caps[:1].upper() + caps[1:] if caps else "",
                  "• Video của chính bạn, để công khai. Không mua view, không đăng lại video người khác — vi phạm bị từ chối.",
                  "• 💎 Blue chỉ dùng cho cloud phone (thuê / gia hạn), 1 💎 = 1đ" + (f", dùng được khi tài khoản đã nạp từ {vnd(cr.get('blue_min'))}" if num(cr.get("blue_min")) > 0 else "")
                  + ". Không dùng cho sản phẩm khác."):
            if t: self.label(f, t, app.f_s, DIM, wraplength=540).pack(fill="x", pady=1)
        f = self.section("Gửi video")
        self.url = tk.Entry(f, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat"); self.url.pack(fill="x", ipady=5)
        self.label(f, "Link video (TikTok, YouTube…) — dán link đầy đủ bắt đầu bằng https://", app.f_s, DIM).pack(fill="x")
        line = tk.Frame(f, bg=BG); line.pack(fill="x", pady=(6, 0))
        self.label(line, "Số view hiện tại:", app.f_s, DIM).pack(side="left")
        self.views = tk.Entry(line, width=10, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat"); self.views.pack(side="left", padx=6, ipady=4)
        self.label(line, "Ghi chú:", app.f_s, DIM).pack(side="left", padx=(8, 0))
        self.note = tk.Entry(line, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat"); self.note.pack(side="left", fill="x", expand=True, padx=6, ipady=4)
        self.err = self.label(f, "", app.f_s, BAD, wraplength=540); self.err.pack(fill="x", pady=(4, 0))
        self.send = app.btn(f, "Gửi video", self.submit); self.send.pack(anchor="w", pady=(4, 0))
        self.list_f = self.section("Video của bạn")
        self.fill()
        tk.Frame(self.body, bg=BG, height=14).pack()

    def fill(self):
        if not self.alive or not hasattr(self, "list_f"): return
        tk = self.app.tk; app = self.app; f = self.list_f
        for w in f.winfo_children()[1:]: w.destroy()                 # giữ dòng tiêu đề của mục
        o = self.data
        if o is None: self.label(f, "Đang tải…", app.f_s, DIM).pack(fill="x"); return
        self.sum.config(text=f"Đã nhận {blue_n(o.get('total'))} 💎   ·   tháng này {blue_n(o.get('month'))} 💎   ·   chờ duyệt {int(num(o.get('pending')))}")
        vs = [v for v in (o.get("videos") or []) if isinstance(v, dict)]
        if not vs: self.label(f, "Bạn chưa gửi video nào.", app.f_s, DIM).pack(fill="x"); return
        for v in vs:
            st = v.get("status"); r = tk.Frame(f, bg=CARD, highlightbackground=LINE, highlightthickness=1); r.pack(fill="x", pady=3)
            hd = tk.Frame(r, bg=CARD); hd.pack(fill="x", padx=10, pady=(8, 0))
            tk.Label(hd, text=PLATFORM.get(str(v.get("platform")), str(v.get("platform") or "")), font=(FONT, 9, "bold"), fg=ACC, bg=CARD).pack(side="left")
            tk.Label(hd, text="Đã duyệt" if st == "ok" else "Từ chối" if st == "rejected" else "Chờ duyệt", font=(FONT, 9, "bold"),
                     fg=OK if st == "ok" else BAD if st == "rejected" else WARN, bg=CARD).pack(side="right")
            u = str(v.get("url") or "")
            self.label(r, u if len(u) <= 76 else u[:50] + "…" + u[-22:], app.f_s, DIM).pack(fill="x", padx=10)
            self.label(r, f"Đã duyệt {blue_n(v.get('views'))} view  ·  đã nhận {blue_n(v.get('paid'))} 💎" + (f"  ·  bạn báo {blue_n(v.get('claimed'))} view" if v.get("claimed") is not None and st == "pending" else ""),
                       app.f_t, TXT).pack(fill="x", padx=10)
            if v.get("admin_note"): self.label(r, "💬 " + str(v.get("admin_note")), app.f_s, BAD if st == "rejected" else DIM, wraplength=520).pack(fill="x", padx=10)
            if st == "ok":
                ln = tk.Frame(r, bg=CARD); ln.pack(fill="x", padx=10, pady=(4, 0))
                e = tk.Entry(ln, width=12, font=(FONT, 10), bg=BG, fg=TXT, insertbackground=TXT, relief="flat"); e.pack(side="left", ipady=3)
                app.btn(ln, "Báo view mới", lambda vid=v.get("id"), ent=e: self.report(vid, ent), "soft", padx=10, pady=2).pack(side="left", padx=8)
            tk.Frame(r, bg=CARD, height=8).pack()

    def submit(self):
        u = self.url.get().strip(); vw = re.sub(r"\D", "", self.views.get()); nt = self.note.get().strip()
        if not re.match(r"(?i)^https://[^\s/]+\.[^\s/]+/.+", u):
            self.err.config(text="Link video không đúng — dán link đầy đủ bắt đầu bằng https://", fg=BAD); return
        self.err.config(text=""); self.send.config(state="disabled", text="Đang gửi…")
        def done(_r):
            self.send.config(state="normal", text="Gửi video")
            for e in (self.url, self.views, self.note): e.delete(0, "end")
            self.err.config(text="✓ Đã gửi — admin duyệt xong sẽ cộng 💎 vào tài khoản.", fg=OK); self.reload()
        def fail(m): self.send.config(state="normal", text="Gửi video"); self.err.config(text=m, fg=BAD)
        self.bg(lambda: self.app.auth.rpc("creator_submit", {"p_url": u, "p_views": int(vw) if vw and len(vw) <= 11 else None, "p_note": nt or None}), done, fail)

    def report(self, vid, ent):
        vw = re.sub(r"\D", "", ent.get())
        if not vw or len(vw) > 11: self.err.config(text="Nhập số view đang hiện trên video.", fg=BAD); return
        def done(_r): self.err.config(text="✓ Đã báo — admin duyệt xong sẽ cộng 💎 cho phần view mới.", fg=OK); self.reload()
        self.bg(lambda: self.app.auth.rpc("creator_report", {"p_id": vid, "p_views": int(vw)}), done, lambda m: self.err.config(text=m, fg=BAD))


class CodeDlg(Dlg):
    """🎟 Nhập mã: mã TẶNG MÁY (12 ký tự — nhận 1 máy miễn phí) hoặc mã CHIA SẺ / CHUYỂN NHƯỢNG máy (8 ký tự) — giống app điện thoại."""
    def __init__(self, app):
        super().__init__(app, "🎟 Nhập mã", 480, 300)
        tk = app.tk
        self.label(self.body, "Mã tặng máy (12 ký tự) → nhận 1 máy miễn phí.\nMã chia sẻ / chuyển nhượng máy (8 ký tự) → máy hiện trong danh sách của bạn.\n"
                              "Mã GIẢM GIÁ thì nhập ở ô 🏷️ khi thuê / gia hạn / nâng cấp.", self.app.f_s, DIM, wraplength=440).pack(fill="x", padx=18, pady=(16, 8))
        self.ent = tk.Entry(self.body, font=("Consolas", 16, "bold"), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat", justify="center")
        self.ent.pack(fill="x", padx=18, ipady=8); self.ent.focus_set(); self.ent.bind("<Return>", lambda *_: self.go())
        self.err = self.label(self.body, "", self.app.f_s, BAD, wraplength=440); self.err.pack(fill="x", padx=18, pady=(6, 0))
        bb = tk.Frame(self.foot, bg=CARD); bb.pack(fill="x", padx=16, pady=10)
        self.app.btn(bb, "Đóng", self.close, "soft").pack(side="left")
        self.b = self.app.btn(bb, "Nhận", self.go); self.b.pack(side="right")

    def go(self):
        import tkinter.messagebox as mb
        c = re.sub(r"[^A-Z0-9]", "", self.ent.get().upper())
        if len(c) < 4: self.err.config(text="Nhập mã tặng máy (12 ký tự) hoặc mã chia sẻ / chuyển nhượng (8 ký tự)."); return
        self.b.config(state="disabled", text="Đang kiểm tra…")
        if len(c) != 8:
            def done(r):
                r = r if isinstance(r, dict) else {}
                if not r.get("ok"):
                    e = str(r.get("err") or "PROMO_INVALID")
                    keep = e in ("SERVER_OFFLINE", "MAINTENANCE", "OUT_OF_CAPACITY", "OUT_OF_STOCK", "MAX_PER_USER", "BAD_ANDROID")
                    self.err.config(text=code_text(e) + (" Mã của bạn vẫn còn nguyên — thử lại sau." if keep else "")); self.b.config(state="normal", text="Nhận"); return
                self.close(); self.app.refresh()
                mb.showinfo("CloudBlue", f"🎁 Nhận máy tặng thành công — máy đang được tạo (Android {r.get('android')} · {r.get('ram')}GB · "
                                         f"{r.get('cpu')} nhân · {r.get('days')} ngày).", parent=self.app.root)
            self.bg(lambda: self.app.auth.rpc("promo_redeem_gift", {"p_code": c}), done, lambda m: (self.err.config(text=m), self.b.config(state="normal", text="Nhận")))
            return
        def done2(r):
            r = r if isinstance(r, dict) else {}
            self.close(); self.app.refresh()
            mb.showinfo("CloudBlue", f"🎉 Máy “{r.get('name')}” giờ là của bạn!" if r.get("kind") == "transfer"
                        else f"✓ Đã thêm máy “{r.get('name')}” được chia sẻ cho bạn.", parent=self.app.root)
        def _claim_rpc():
            if c.upper().startswith("V") and len(c) >= 6:
                return self.app.auth.rpc("pc_share_claim", {"p_code": c.upper()})
            return self.app.auth.rpc("cp_share_claim", {"p_code": c})
        self.bg(_claim_rpc, done2, lambda m: (self.err.config(text=m), self.b.config(state="normal", text="Nhận")))


def ua_label(ua):
    """13/12a · #131: đổi User-Agent phiên đăng nhập thành nhãn dễ hiểu (cùng quy tắc với web / Android)."""
    s = str(ua or "").strip()
    if not s: return L("Thiết bị không rõ", "Unknown device")
    m = re.match(r"^BlueRobloxApp/([\d.]+)", s)
    if m: return "📱 " + L("App Android ", "Android app ") + m.group(1)
    m = re.match(r"^BlueRobloxPC/([\d.]+)", s)
    if m: return "💻 " + L("App máy tính ", "PC app ") + m.group(1)
    lo = s.lower()
    os_n = ("iPhone" if "iphone" in lo else "iPad" if "ipad" in lo else "Android" if "android" in lo
            else "Windows" if "windows" in lo else "Mac" if ("mac os x" in lo or "macintosh" in lo)
            else "Chromebook" if "cros" in lo else "Linux" if "linux" in lo else "")
    br = ("Edge" if "edg/" in lo else "Opera" if ("opr/" in lo or "opera" in lo)
          else "Chrome" if ("crios" in lo or "chrome/" in lo) else "Firefox" if ("fxios" in lo or "firefox/" in lo)
          else "Safari" if "safari/" in lo else L("Trình duyệt", "Browser"))
    ic = "📱" if os_n in ("iPhone", "iPad", "Android") else "💻"
    return ic + " " + br + (" · " + os_n if os_n else "")


def _sec_parse_ts(iso):
    if not iso: return None
    try: return datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except Exception: return None


def _sec_fmt_date(iso):
    d = _sec_parse_ts(iso)
    return d.astimezone().strftime("%d/%m %H:%M") if d else ""


def _sec_rel(iso):
    d = _sec_parse_ts(iso)
    if not d: return ""
    s = max(0, int(time.time() - d.timestamp()))
    if s < 60: return L("vừa xong", "just now")
    if s < 3600: return f"{s // 60}" + L(" phút trước", " min ago")
    if s < 86400: return f"{s // 3600}" + L(" giờ trước", " h ago")
    return f"{s // 86400}" + L(" ngày trước", " days ago")


class MfaDlg(Dlg):
    """13/12a · #131: admin nhập mã 6 số (Google Authenticator) trong app PC để đủ quyền admin."""
    def __init__(self, app, fid):
        super().__init__(app, "🔐 " + L("Xác minh 2 bước (admin)", "2-step verification (admin)"), 460, 320)
        self.fid = fid; tk = app.tk
        self.label(self.body, L(
            "Tài khoản admin đã bật xác minh 2 bước. Mở app Google Authenticator, nhập mã 6 số của CloudBlue để dùng quyền admin trong app.",
            "This admin account has 2-step verification. Open Google Authenticator and enter the 6-digit CloudBlue code to use admin features in the app."),
            self.app.f_t, DIM, wraplength=410).pack(fill="x", padx=18, pady=(16, 10))
        self.ent = tk.Entry(self.body, font=("Consolas", 18, "bold"), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat", justify="center")
        self.ent.pack(fill="x", padx=18, ipady=8); self.ent.focus_set(); self.ent.bind("<Return>", lambda *_: self.go())
        self.err = self.label(self.body, "", self.app.f_s, BAD, wraplength=410); self.err.pack(fill="x", padx=18, pady=(8, 0))
        bb = tk.Frame(self.foot, bg=CARD); bb.pack(fill="x", padx=16, pady=10)
        self.app.btn(bb, L("Để sau", "Later"), self.close, "soft").pack(side="left")
        self.b = self.app.btn(bb, L("Xác nhận", "Verify"), self.go); self.b.pack(side="right")

    def go(self):
        import tkinter.messagebox as mb
        c = re.sub(r"\D", "", self.ent.get())[:8]
        if len(c) < 6:
            self.err.config(text=L("Nhập đủ 6 số trong Google Authenticator.", "Enter all 6 digits from Google Authenticator."))
            return
        self.err.config(text=""); self.b.config(state="disabled", text=L("Đang kiểm tra…", "Verifying…"))
        def done(_):
            self.app._mfa_need = False; self.app._mfa_fid = None
            self.close(); self.app.refresh()
            mb.showinfo("CloudBlue", L("✅ Đã xác minh 2 bước — đủ quyền admin.", "✅ 2-step verified — full admin access."), parent=self.app.root)
        self.bg(lambda: self.app.auth.mfa_verify(self.fid, c), done,
                lambda m: (self.err.config(text=m), self.b.config(state="normal", text=L("Xác nhận", "Verify"))))


class SecurityDlg(Dlg):
    """13/12a · #131: Bảo mật tài khoản — đổi mật khẩu · danh sách thiết bị · đăng xuất thiết bị khác (admin: chỉ xem, được bảo vệ)."""
    def __init__(self, app):
        super().__init__(app, "🔐 " + L("Bảo mật tài khoản", "Account security"), 560, 680)
        self._busy_pw = False
        self._load_all()

    def _load_all(self):
        self.clear()
        self.label(self.body, L("Đang tải…", "Loading…"), self.app.f_t, DIM).pack(pady=30)
        def fetch():
            prof = self.app.auth.rest(f"profiles?id=eq.{self.app.auth.uid}&select=role") or []
            role = (prof[0].get("role") if prof and isinstance(prof[0], dict) else "") or (getattr(self.app, "prof", None) or {}).get("role") or ""
            sess, serr = [], ""
            try: sess = self.app.auth.sessions()
            except Exception as e: serr = str(e)
            mfa_fid = None
            if role == "admin":
                try:
                    if not self.app.auth.is_admin_now(): mfa_fid = self.app.auth.mfa_factor()
                except Exception: pass
            return role, sess, serr, mfa_fid
        self.bg(fetch, self._paint, lambda m: (self.clear(), self.label(self.body, m, self.app.f_t, BAD, wraplength=480).pack(padx=18, pady=24)))

    def _paint(self, res):
        role, sess, serr, mfa_fid = res
        tk = self.app.tk; adm = role == "admin"
        self.clear()
        bb = tk.Frame(self.foot, bg=CARD); bb.pack(fill="x", padx=16, pady=10)
        self.app.btn(bb, L("Đóng", "Close"), self.close, "soft").pack(side="left")
        if adm:
            c = tk.Frame(self.body, bg=CARD, highlightbackground=ACC, highlightthickness=1, radius=16)
            c.pack(fill="x", padx=18, pady=(14, 10))
            self.label(c, "🛡 " + L("Tài khoản quản trị được bảo vệ", "Admin account protected"), self.app.f_h2, TXT, bg=CARD).pack(anchor="w", padx=14, pady=(12, 6))
            self.label(c, L(
                "Không đổi mật khẩu / email, không đăng xuất hàng loạt, không khoá hay xoá được tài khoản admin từ web, app hay khoá máy chủ — chỉ chủ shop làm được trong Supabase SQL Editor. Mỗi lần admin đăng nhập ở phiên mới, Telegram báo ngay.",
                "The admin password and email can't be changed, and the account can't be mass-signed-out, locked or deleted from the web, the apps or a server key — only the owner can, in the Supabase SQL Editor. Every new admin sign-in is reported on Telegram right away."),
                self.app.f_s, DIM, bg=CARD, wraplength=480).pack(fill="x", padx=14, pady=(0, 12))
            if mfa_fid:
                self.app.btn(bb, "🔐 " + L("Nhập mã 2 bước (admin)", "Enter 2-step code (admin)"),
                             lambda f=mfa_fid: MfaDlg(self.app, f)).pack(side="right")
            self._paint_sessions(sess, serr, read_only=True)
            return
        self.label(self.body, L(
            "Nghi người khác biết mật khẩu? Đổi mật khẩu — mọi thiết bị khác đang đăng nhập sẽ bị văng ra ngay.",
            "Think someone else knows your password? Change it — every other signed-in device is signed out right away."),
            self.app.f_s, DIM, wraplength=500).pack(fill="x", padx=18, pady=(12, 8))
        # Khối Đổi mật khẩu
        pwc = tk.Frame(self.body, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=16)
        pwc.pack(fill="x", padx=18, pady=(0, 12))
        self.label(pwc, "🔑 " + L("Đổi mật khẩu", "Change password"), self.app.f_h2, TXT, bg=CARD).pack(anchor="w", padx=14, pady=(12, 6))
        self._e = {}
        for k, lab in (("cur", L("Mật khẩu hiện tại", "Current password")),
                       ("n1", L("Mật khẩu mới (ít nhất 8 ký tự)", "New password (at least 8 characters)")),
                       ("n2", L("Nhập lại mật khẩu mới", "Repeat new password"))):
            self.label(pwc, lab, self.app.f_s, DIM, bg=CARD).pack(anchor="w", padx=14, pady=(4, 2))
            e = tk.Entry(pwc, font=(FONT, 11), bg=BG, fg=TXT, insertbackground=TXT, relief="flat", show="•")
            e.pack(fill="x", padx=14, ipady=6); self._e[k] = e
        self._pw_err = self.label(pwc, "", self.app.f_s, BAD, bg=CARD, wraplength=470); self._pw_err.pack(fill="x", padx=14, pady=(6, 0))
        self._pw_btn = self.app.btn(pwc, L("Đổi mật khẩu", "Change password"), self._do_pw)
        self._pw_btn.pack(anchor="e", padx=14, pady=(8, 4))
        self.label(pwc, L(
            "Đổi xong, mọi thiết bị khác (web, app điện thoại, app máy tính) bị đăng xuất ngay — máy đang mở ở đó cũng bị ngắt. Thiết bị này vẫn đăng nhập.",
            "Once changed, all other devices (web, phone app, PC app) are signed out right away — phones open there are disconnected. This device stays signed in."),
            self.app.f_s, DIM, bg=CARD, wraplength=470).pack(fill="x", padx=14, pady=(2, 12))
        # Danh sách thiết bị + nút đăng xuất tất cả thiết bị khác
        self._paint_sessions(sess, serr, read_only=False)
        self.app.btn(bb, "🚪 " + L("Đăng xuất tất cả thiết bị khác", "Sign out all other devices"),
                     self._do_others, "danger").pack(side="right")

    def _paint_sessions(self, sess, serr, read_only):
        tk = self.app.tk
        sc = tk.Frame(self.body, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=16)
        sc.pack(fill="x", padx=18, pady=(0, 14))
        self.label(sc, "📋 " + L("Thiết bị đang đăng nhập", "Signed-in devices"), self.app.f_h2, TXT, bg=CARD).pack(anchor="w", padx=14, pady=(12, 8))
        if serr:
            msg = (L("Chưa xem được danh sách thiết bị (máy chủ đang cập nhật).", "The device list isn't available yet (server updating).")
                   if any(x in serr for x in ("my_sessions", "Could not find the function", "404", "PGRST202")) else serr)
            self.label(sc, msg, self.app.f_s, DIM, bg=CARD, wraplength=470).pack(fill="x", padx=14, pady=(0, 12))
            return
        if not sess:
            self.label(sc, L("Chỉ có thiết bị này.", "Only this device."), self.app.f_s, DIM, bg=CARD).pack(anchor="w", padx=14, pady=(0, 12))
            return
        has_other = any(not r.get("is_current") for r in sess if isinstance(r, dict))
        for r in sess:
            if not isinstance(r, dict): continue
            row = tk.Frame(sc, bg=BG, highlightbackground=LINE, highlightthickness=1, radius=12)
            row.pack(fill="x", padx=14, pady=(0, 8))
            left = tk.Frame(row, bg=BG); left.pack(side="left", fill="x", expand=True, padx=10, pady=8)
            ttl = ua_label(r.get("user_agent")) + ((" · " + L("Thiết bị này", "This device")) if r.get("is_current") else "")
            self.label(left, ttl, (FONT, 10, "bold"), ACC if r.get("is_current") else TXT, bg=BG).pack(anchor="w")
            parts = []
            if r.get("ip"): parts.append(str(r["ip"]))
            cr = _sec_fmt_date(r.get("created_at"))
            if cr: parts.append(L("đăng nhập ", "signed in ") + cr)
            la = _sec_rel(r.get("last_at"))
            if la: parts.append(L("hoạt động ", "active ") + la)
            if read_only:
                parts.append(L("đã nhập mã 2 bước", "2-step verified") if r.get("aal") == "aal2" else L("CHƯA nhập mã 2 bước", "NOT 2-step verified"))
            self.label(left, " · ".join(parts), self.app.f_s, DIM, bg=BG, wraplength=360).pack(anchor="w")
            if not read_only and not r.get("is_current") and r.get("id"):
                self.app.btn(row, L("Đăng xuất", "Sign out"), lambda sid=r["id"]: self._do_revoke(sid),
                             "ghost", padx=10, pady=4, font=(FONT, 9, "bold")).pack(side="right", padx=8, pady=8)
        if not has_other:
            self.label(sc, L("Chỉ có thiết bị này.", "Only this device."), self.app.f_s, DIM, bg=CARD).pack(anchor="w", padx=14, pady=(0, 12))

    def _do_pw(self):
        import tkinter.messagebox as mb
        if self._busy_pw: return
        cur, n1, n2 = self._e["cur"].get(), self._e["n1"].get(), self._e["n2"].get()
        if not cur: self._pw_err.config(text=L("Nhập mật khẩu hiện tại.", "Enter your current password.")); return
        if len(n1) < 8: self._pw_err.config(text=L("Mật khẩu mới cần ít nhất 8 ký tự.", "The new password needs at least 8 characters.")); return
        if n1 != n2: self._pw_err.config(text=L("Hai mật khẩu mới không khớp.", "The new passwords do not match.")); return
        if n1 == cur: self._pw_err.config(text=L("Mật khẩu mới phải khác mật khẩu hiện tại.", "The new password must be different from the current one.")); return
        self._pw_err.config(text=""); self._busy_pw = True
        self._pw_btn.config(state="disabled", text=L("Đang đổi…", "Changing…"))
        def done(_):
            self._busy_pw = False
            mb.showinfo("CloudBlue", L("✅ Đã đổi mật khẩu. Mọi thiết bị khác đã bị đăng xuất.", "✅ Password changed. All other devices have been signed out."), parent=self.app.root)
            self._load_all()
        def err(m):
            self._busy_pw = False
            self._pw_err.config(text=m)
            self._pw_btn.config(state="normal", text=L("Đổi mật khẩu", "Change password"))
        self.bg(lambda: self.app.auth.change_password(cur, n1), done, err)

    def _do_revoke(self, sid):
        import tkinter.messagebox as mb
        if not mb.askyesno(L("Đăng xuất thiết bị?", "Sign out device?"),
                           L("Đăng xuất thiết bị đó? Thiết bị đó văng ra ngay, máy đang mở ở đó bị ngắt.",
                             "Sign out that device? It is signed out right away and any phone open there is disconnected."),
                           parent=self.app.root): return
        def done(_):
            mb.showinfo("CloudBlue", L("Đã đăng xuất thiết bị đó.", "That device has been signed out."), parent=self.app.root)
            self._load_all()
        self.bg(lambda: self.app.auth.revoke_session(sid), done, lambda m: mb.showerror("CloudBlue", m, parent=self.app.root))

    def _do_others(self):
        import tkinter.messagebox as mb
        if not mb.askyesno(L("Đăng xuất mọi thiết bị khác?", "Sign out all other devices?"),
                           L("Đăng xuất mọi thiết bị khác?\nMọi nơi khác đang đăng nhập tài khoản này (web, app điện thoại, app máy tính) bị văng ra ngay, máy đang mở ở đó bị ngắt. Thiết bị này vẫn đăng nhập. Nghi lộ mật khẩu thì đổi mật khẩu luôn.",
                             "Sign out all other devices?\nEvery other place signed in to this account (web, phone app, PC app) is signed out right away and phones open there are disconnected. This device stays signed in. If you think your password leaked, change it too."),
                           icon="warning", default="no", parent=self.app.root): return
        def done(_):
            mb.showinfo("CloudBlue", L("✅ Đã đăng xuất mọi thiết bị khác.", "✅ All other devices have been signed out."), parent=self.app.root)
            self._load_all()
        self.bg(self.app.auth.logout_others, done, lambda m: mb.showerror("CloudBlue", m, parent=self.app.root))


class OrderDlg(Dlg):
    """Thuê máy mới — y như bảng thuê trên web (giá, giới hạn, chỗ trống từng bản Android, máy miễn phí, CTV)."""
    def __init__(self, app, free=False):
        super().__init__(app, "📱 Cloud Phone — thuê điện thoại đám mây", 620, 800)
        self.want_free = bool(free)                                         # mở từ nút "Nhận máy dùng thử" → bật sẵn chế độ dùng thử
        self.loading("Đang tải bảng giá…")
        def load():
            sh = app.shop
            try: site = sh.site()
            except Exception: site = {}
            try: offers_fresh(app.auth)                                     # 🎁 lượt dùng thử + mã của tôi (SQL v35)
            except Exception: pass
            try: qd_load(app, True)                                         # 05/12 · G: bậc giảm giá theo số lượng
            except Exception: pass
            return sh.pricing(), sh.status(), sh.profile(), sh.live_count(), site
        self.bg(load, self._loaded, lambda m: self.loading(m))

    def _loaded(self, r):
        self.pr, self.st, self.prof, have, self.site = r
        self.custom = False                                                 # ⚙️ Tự chỉnh cấu hình đang mở
        self.picked = False                                                 # khách ĐÃ bấm 1 gói / tự chỉnh — chưa thì chưa hiện tiền
        p = self.pr; cl = lambda v, lo, hi: max(int(num(lo)), min(int(num(hi)), v))
        mpu = int(num(p.get("max_per_user")))
        self.left = 20 if mpu <= 0 or self.prof.get("role") == "admin" else mpu - have
        if self.left <= 0:
            self.loading(f"Mỗi tài khoản chỉ được thuê tối đa {mpu} máy — bạn đã có {have} máy.\nGia hạn máy đang có, hoặc xoá máy cũ (trên web) để thuê máy khác.")
            return
        if self.st.get("maint") and self.prof.get("role") != "admin":           # admin vẫn thuê được khi bảo trì (giống web) để thử máy
            self.loading("Hệ thống đang bảo trì" + (": " + str(self.st.get("maint_msg")) if self.st.get("maint_msg") else "") + ". Vui lòng quay lại sau."); return
        self.s = {"ram": cl(2, p["min_ram"], p["max_ram"]), "cpu": cl(2, p["min_cpu"], p["max_cpu"]), "days": cl(7, p["min_days"], p["max_days"]),
                  "res": "720x1280", "fps": cl(30, p["min_fps"], p["max_fps"]), "qty": 1, "android": AND_DEF, "free": False, "test": False}
        avs = and_list(p); ok = [v for v in avs if not and_why(self.st, v, *self.fit(v))]
        self.s["android"] = AND_DEF if AND_DEF in ok else (ok[0] if ok else (AND_DEF if AND_DEF in avs else avs[0]))   # 11/12k: mặc định Android 12
        pre = getattr(self, "preset", None)                                 # 12/12a (#108): Thuê nhanh ở màn chính → chọn sẵn Android · số ngày · gói
        if isinstance(pre, dict) and not self.want_free:
            if str(pre.get("android") or "") in avs: self.s["android"] = str(pre["android"])
            if num(pre.get("days")) > 0: self.s["days"] = cl(int(num(pre["days"])), p["min_days"], p["max_days"])
            t = next((x for x in tiers_list(self.site) if x["id"] == pre.get("tier")), None)
            if t is not None: self.pick_tier(t); return
        if self.want_free and free_live(p): self.set_free(True)
        else: self.build()

    # ---------- vẽ ----------
    def need(self):
        """Còn gói mà khách CHƯA chọn → chưa hiện số tiền nào (giống web + app điện thoại)."""
        return not self.s["free"] and not self.s.get("test") and not getattr(self, "picked", False) and bool(getattr(self, "tl", []))

    def step(self, n, title, sub=""):
        """Đầu mỗi bước: số tròn xanh + tiêu đề to + 1 dòng gợi ý."""
        tk = self.app.tk
        f = tk.Frame(self.body, bg=BG); f.pack(fill="x", padx=18, pady=(16, 6))
        hr = tk.Frame(f, bg=BG); hr.pack(fill="x")
        m = tk.px(28); cv = tk.Canvas(hr, width=m, height=m, bg=BG, highlightthickness=0); cv.pack(side="left", padx=(0, 10))
        cv.create_oval(2, 2, m - 2, m - 2, fill=ACC, outline="#9fd0ff", width=1); cv.create_text(m // 2, m // 2, text=str(n), fill="white", font=(FONT, 11, "bold"))
        tx = tk.Frame(hr, bg=BG); tx.pack(side="left", fill="x", expand=True)
        self.label(tx, title, (FONT, 12, "bold"), TXT).pack(fill="x")
        if sub: self.label(tx, sub, self.app.f_s, DIM, wraplength=500).pack(fill="x")
        return f

    def build(self):
        tk = self.app.tk; p, s = self.pr, self.s; self.clear(); self.rows = []
        site = getattr(self, "site", {})
        if s.get("test") and not cp_test_live(site): s["test"] = False        # 11/12d · 🧪 gói test bị tắt → tự bỏ chọn
        is_test = bool(s.get("test"))
        lo = lambda k: int(num(p.get(k)))
        if self.prof.get("role") == "admin" and (self.st.get("maint") or self.st.get("online") is False):
            self.label(self.body, "⚠ Đang bật BẢO TRÌ — khách không thuê được. Tài khoản admin vẫn thuê được (không giới hạn chỗ trống) để thử máy.",
                       (FONT, 10, "bold"), WARN, wraplength=540).pack(fill="x", padx=18, pady=(14, 0))
        qdb = qd_badge("cp")
        if qdb and not s["free"] and not is_test:
            self.label(self.body, qdb, (FONT, 10, "bold"), OK, wraplength=540).pack(fill="x", padx=18, pady=(10, 0))
        if free_live(p):
            fb = tk.Frame(self.body, bg=CARD, highlightbackground=WARN if s["free"] else LINE, highlightthickness=1); fb.pack(fill="x", padx=18, pady=(14, 0))
            v = tk.BooleanVar(value=s["free"])
            tk.Checkbutton(fb, text=f"  ★ Dùng thử MIỄN PHÍ {trial_dur(p)}", variable=v, command=lambda: self.set_free(v.get()),
                           font=(FONT, 11, "bold"), fg=TXT, bg=CARD, selectcolor=BG, activebackground=CARD, activeforeground=TXT,
                           anchor="w", cursor="hand2").pack(fill="x", padx=10, pady=(8, 0))
            self.label(fb, f"Tối đa {lo('free_max_ram')}GB RAM · {lo('free_max_cpu')} nhân · mỗi tài khoản 1 máy"
                           + (f" · dành cho tài khoản đã nạp 1 lần từ {vnd(trial_need(p))}" if trial_need(p) > 0 else "")
                           + f". Hết {trial_dur(p)} (tính từ lúc máy chạy) máy và dữ liệu tự xoá, không gia hạn được — muốn dùng tiếp thì thuê máy.",
                       self.app.f_s, DIM, wraplength=520).pack(fill="x", padx=12, pady=(0, 8))
            if trial_locked(p, self.prof.get("role") == "admin"):          # chưa nạp đủ → nói rõ + nút nạp đúng số tiền
                lk = tk.Frame(fb, bg=CARD); lk.pack(fill="x", padx=12, pady=(0, 8))
                self.app.btn(lk, f"Nạp {vnd(trial_need(p))}", lambda: (self.close(), self.app.open_topup(trial_need(p))), "soft", padx=10, pady=3).pack(side="right")
                self.label(lk, f"🔒 Nạp 1 lần từ {vnd(trial_need(p))} để mở dùng thử miễn phí.", (FONT, 9, "bold"), WARN).pack(side="left")
        # 11/12d · 🧪 Gói test Cloud Phone (admin bật + SQL v94)
        if cp_test_live(site):
            tb = tk.Frame(self.body, bg=CARD, highlightbackground=ACC if is_test else LINE, highlightthickness=1); tb.pack(fill="x", padx=18, pady=(14, 0))
            tv = tk.BooleanVar(value=is_test)
            tk.Checkbutton(tb, text=f"  🧪 {cp_test_name(site)}: {cp_test_sum(site)} — {vnd(cp_test_price(site))}", variable=tv,
                           command=lambda: self.set_test(tv.get()),
                           font=(FONT, 11, "bold"), fg=TXT, bg=CARD, selectcolor=BG, activebackground=CARD, activeforeground=TXT,
                           anchor="w", cursor="hand2").pack(fill="x", padx=10, pady=(8, 0))
            tnote = cp_test_note(site) or "Giá cố định cả gói, trả 1 lần · mỗi lần 1 máy · hết hạn gia hạn theo giá thường."
            self.label(tb, tnote, self.app.f_s, DIM, wraplength=520).pack(fill="x", padx=12, pady=(0, 8))
        def chp(key):                                        # tự chỉnh RAM / CPU / độ phân giải / FPS = đã chọn cấu hình
            def setv(v):
                self.s[key] = v
                if not self.picked:
                    self.picked = True; self.app.root.after_idle(lambda: self.alive and self.build())
            return setv
        get = lambda key: (lambda: self.s[key])
        avs = and_list(p)
        self.tl = [] if s["free"] or is_test else tiers_list(site)
        need = self.need()
        # ① Hệ điều hành — ô to
        f = self.step(1, "Chọn hệ điều hành", "Chưa chắc thì cứ để Android 12 (đã chọn sẵn) — chạy được nhiều app nhất." if len(avs) > 1 and AND_DEF in avs else "")
        self.rows.append(AndTiles(self.app, f, [(v, AND_HINT.get(v, "").split(" · ")[0]) for v in avs], get("android"), self.set_android, self.upd,
                                  why=lambda v: and_why(self.st, v, *((self.s["ram"], self.s["cpu"]) if self.s.get("test") else self.fit(v))) if self.prof.get("role") != "admin" else ""))
        self.rows[-1].frame.pack(fill="x", pady=(4, 0))
        self.and_note = self.label(f, "", self.app.f_s, DIM); self.and_note.pack(fill="x")
        if "15" in avs:
            self.label(f, "💡 Android 15 không vào được Google / Play Store? Chọn Android 12 — máy đang thuê thì dùng Khác ▾ → Đổi Android (giữ nguyên hạn).",
                       self.app.f_s, WARN, wraplength=540).pack(fill="x", pady=(4, 0))
        # ② Chọn gói (cùng danh sách với web) — gói test: cố định RAM/CPU, chỉ chọn độ phân giải + FPS
        self.cust_lbl = None
        if is_test:
            f = self.step(2, "Cấu hình gói test")
            self.label(f, f"🧪 {cp_test_sum(site)}", (FONT, 11, "bold"), TXT).pack(fill="x", pady=(4, 0))
            f = self.section("Độ phân giải")
            self.rows.append(Chips(self.app, f, [(r, f"{n}\n{r}") for r, n in CP_RES], get("res"), chp("res"), self.upd)); self.rows[-1].frame.pack(fill="x")
            f = self.section("FPS (khung hình / giây)")
            fps_hi = min(lo("max_fps"), 60) if s["cpu"] < 4 else lo("max_fps")
            self.rows.append(Chips(self.app, f, [(v, f"{v} FPS") for v in CP_FPS if lo("min_fps") <= v <= fps_hi], get("fps"), chp("fps"), self.upd)); self.rows[-1].frame.pack(fill="x")
        else:
            if self.tl:
                f = self.step(2, "Chọn gói", "Bấm 1 gói để xem giá — muốn khác thì mở ⚙️ Tự chỉnh ở dưới.")
                self.rows.append(TierList(self, f, self.tl)); self.rows[-1].frame.pack(fill="x", pady=(4, 0))
                self.tier_note = self.label(f, getattr(self, "_tier_msg", ""), self.app.f_s, WARN, wraplength=540); self.tier_note.pack(fill="x")
                self._tier_msg = ""
            else:
                self.step(2, ("Cấu hình máy dùng thử" if trial_hours(p) else "Cấu hình máy miễn phí") if s["free"] else "Cấu hình máy",
                          f"Tối đa {lo('free_max_ram')}GB RAM · {lo('free_max_cpu')} nhân — để mặc định là dùng được." if s["free"] else "Chọn RAM · CPU · FPS cho máy.")
            if self.tl:
                if self.picked and not any(self.tier_match(t) for t in self.tl): self.custom = True
                tg = tk.Frame(self.body, bg=CARD, highlightbackground=LINE, highlightthickness=1, cursor="hand2"); tg.pack(fill="x", padx=18, pady=(2, 2))
                self.cust_lbl = self.label(tg, "", (FONT, 10, "bold"), TXT, cursor="hand2"); self.cust_lbl.pack(side="left", padx=10, pady=8)
                arw = self.label(tg, "▴" if self.custom else "▾", (FONT, 11, "bold"), DIM, cursor="hand2"); arw.pack(side="right", padx=10)
                for w in (tg, self.cust_lbl, arw): w.bind("<Button-1>", lambda _e: self.toggle_custom())
            if not self.tl or self.custom:
                ar, ac = and_lim(p, s["android"])                                   # trần theo bản Android đang chọn (Android 9: 8GB · 8 nhân · Android 12 / 15: 16GB · 16 nhân)
                mr = min(ar, lo("free_max_ram") or 999) if s["free"] else ar
                mc = min(ac, lo("free_max_cpu") or 999) if s["free"] else ac
                f = self.section("RAM", f"{lo('min_ram')}–{mr} GB")
                self.rows.append(Chips(self.app, f, [(v, f"{v}GB") for v in cp_opts(CP_RAM, lo("min_ram"), mr)], get("ram"), chp("ram"), self.upd, wrap=8)); self.rows[-1].frame.pack(fill="x")
                f = self.section("CPU (nhân)", f"{lo('min_cpu')}–{mc} nhân")
                self.rows.append(Chips(self.app, f, [(v, str(v)) for v in cp_opts(CP_CPU, lo("min_cpu"), mc)], get("cpu"), chp("cpu"), self.upd, wrap=9)); self.rows[-1].frame.pack(fill="x")
                self.label(f, "💡 Treo game 1 tab: nên chọn từ 4GB RAM · 4 nhân (vào trận game đã dùng khoảng 2GB RAM) — 3GB · 2 nhân dễ giật. "
                              "Treo 2–4 tab: 8GB · 8 nhân.", self.app.f_s, DIM, wraplength=520).pack(fill="x", pady=(4, 0))
                f = self.section("Độ phân giải")
                self.rows.append(Chips(self.app, f, [(r, f"{n}\n{r}") for r, n in CP_RES], get("res"), chp("res"), self.upd)); self.rows[-1].frame.pack(fill="x")
                f = self.section("FPS (khung hình / giây)")
                self.rows.append(Chips(self.app, f, [(v, f"{v} FPS") for v in CP_FPS if lo("min_fps") <= v <= lo("max_fps")], get("fps"), chp("fps"), self.upd)); self.rows[-1].frame.pack(fill="x")
        # ③ Số ngày & số máy (máy miễn phí / gói test: số ngày cố định, 1 máy → bỏ bước này)
        if not s["free"] and not is_test:
            self.step(3, "Số ngày & số máy" if self.left > 1 else "Số ngày thuê")
            f = self.section("Số ngày", f"{lo('min_days')}–{lo('max_days')} ngày")
            line = tk.Frame(f, bg=BG); line.pack(fill="x")
            self.days_x = tk.Entry(line, width=6, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
            def typed(_e=None):
                try: v = int(self.days_x.get())
                except ValueError: return
                if lo("min_days") <= v <= lo("max_days"): self.s["days"] = v; self.upd()
            self.rows.append(Chips(self.app, line, [(v, f"{v} ngày") for v in CP_DAYS if lo("min_days") <= v <= lo("max_days")], get("days"),
                                   lambda v: (self.s.__setitem__("days", v), self.days_x.delete(0, "end")), self.upd))
            self.rows[-1].frame.pack(side="left")
            self.label(line, "  khác:", self.app.f_s, DIM).pack(side="left"); self.days_x.pack(side="left", ipady=4)
            self.days_x.bind("<KeyRelease>", typed)
            if self.left > 1:
                f = self.section("Số lượng máy")
                self.rows.append(Chips(self.app, f, [(v, f"{v} máy") for v in CP_QTY if v <= min(20, self.left)], get("qty"),
                                       lambda v: self.s.__setitem__("qty", v), self.upd)); self.rows[-1].frame.pack(fill="x")
        self.promo = self.bpay = None
        if not s["free"] and not is_test and not need:         # 🏷️ mã giảm giá + 💎 trả bằng Blue (máy miễn phí / gói test / chưa chọn gói: ẩn)
            f = self.section("Mã giảm giá · Blue")
            self.promo = PromoBox(self, f, "cp_new", lambda: None if self.s["free"] or self.s.get("test") else {"p_ram": self.s["ram"], "p_cpu": self.s["cpu"],
                                                                                      "p_days": self.s["days"], "p_qty": self.s["qty"]}, self.upd)
            self.promo.frame.pack(fill="x")
            if getattr(self, "_promo_code", ""): self.promo.ent.insert(0, self._promo_code); self.promo.check()
            self.bpay = BluePay(self, f, self.upd, getattr(self, "_blue_on", False))
        note = (p.get("order_note") or "").strip() or ("Máy mới tinh, không dính dữ liệu hay tài khoản Gmail của ai. Hết hạn máy tạm dừng — "
                                                       "gia hạn trong 30 phút, quá thời gian máy và dữ liệu bị xoá.")
        self.label(self.body, note, self.app.f_s, DIM, wraplength=530).pack(fill="x", padx=18, pady=(14, 18))
        # ---- chân: gói đang chọn + tổng tiền + nút ----
        ft = self.foot
        self.pick_lbl = self.label(ft, "", (FONT, 10, "bold"), TXT); self.pick_lbl.pack(fill="x", padx=16, pady=(10, 0))
        self.calc = self.label(ft, "", self.app.f_s, DIM); self.calc.pack(fill="x", padx=16)
        self.qd_lbl = self.label(ft, "", (FONT, 9, "bold"), OK, wraplength=540); self.qd_lbl.pack(fill="x", padx=16)
        r = tk.Frame(ft, bg=CARD); r.pack(fill="x", padx=16)
        self.total = self.label(r, "", (FONT, 18, "bold"), MONEY); self.total.pack(side="left")
        self.bal = self.label(r, "", self.app.f_t, DIM); self.bal.pack(side="right")
        self.err = self.label(ft, "", self.app.f_s, BAD, wraplength=540); self.err.pack(fill="x", padx=16)
        if not hasattr(self, "_ar_var"): self._ar_var = tk.BooleanVar(value=False)
        if is_test or s["free"]: self._ar_var.set(False)
        self._ar_cb = None
        if not is_test and not s["free"]:
            def _chk_ar():
                if self._ar_var.get() and num(self.prof.get("balance")) <= 0:
                    self._ar_var.set(False); self.err.config(text="Cần nạp tiền sẵn vào ví để bật Tự động gia hạn.", fg=BAD)
            self._ar_cb = tk.Checkbutton(ft, text="🔄 Tự động gia hạn (cần nạp tiền sẵn trong ví)", variable=self._ar_var, command=_chk_ar, bg=CARD, fg=TXT, selectcolor=BG, activebackground=CARD, activeforeground=TXT, font=self.app.f_s)
            self._ar_cb.pack(anchor="w", padx=16, pady=(2, 0))
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        self.app.btn(bb, "Huỷ", self.close, "soft").pack(side="left")
        self.go = self.app.btn(bb, "Thuê ngay", self.buy); self.go.pack(side="right")
        self.upd()

    def tier_match(self, t):
        """Cấu hình đang chọn khớp gói t (kẹp theo trần của bản Android đang chọn)."""
        p, s = self.pr, self.s; lo = lambda k: int(num(p.get(k))); ar, ac = and_lim(p, s["android"])
        cl = lambda v, a, b: max(a, min(b, v))
        return (s["ram"] == cl(t["ram"], lo("min_ram"), ar) and s["cpu"] == cl(t["cpu"], lo("min_cpu"), ac)
                and s["fps"] == cl(t["fps"], lo("min_fps"), lo("max_fps")) and (not t.get("res") or s["res"] == t["res"]))

    def tier_on(self, t):
        """Gói t đang được chọn = khách ĐÃ chọn + cấu hình khớp gói."""
        return getattr(self, "picked", False) and self.tier_match(t)

    def tier_ands(self, t):
        """Bản Android chạy được gói t (đủ trần RAM / nhân)."""
        return [v for v in and_list(self.pr) if t["ram"] <= and_lim(self.pr, v)[0] and t["cpu"] <= and_lim(self.pr, v)[1]]

    def pick_tier(self, t):
        """Bấm 1 gói → điền RAM · CPU · FPS (· độ phân giải); bản Android đang chọn không đủ trần → chuyển bản."""
        p, s = self.pr, self.s; lo = lambda k: int(num(p.get(k)))
        self.picked = True
        ands = self.tier_ands(t)
        if ands and s["android"] not in ands:
            free = [v for v in ands if not and_why(self.st, v, t["ram"], t["cpu"])]
            c = free or ands; s["android"] = AND_DEF if AND_DEF in c else c[0]          # 11/12k: ưu tiên Android 12
            self._tier_msg = f"Gói {t['name']} chạy trên Android {' / '.join(ands)} — đã chuyển sang Android {s['android']}."
        ar, ac = and_lim(p, s["android"]); cl = lambda v, a, b: max(a, min(b, v))
        s["ram"], s["cpu"] = cl(t["ram"], lo("min_ram"), ar), cl(t["cpu"], lo("min_cpu"), ac)
        s["fps"] = cl(t["fps"], lo("min_fps"), lo("max_fps"))
        if t.get("res") and any(r == t["res"] for r, _n in CP_RES): s["res"] = t["res"]
        self.app.root.after_idle(lambda: self.alive and self.build())

    def toggle_custom(self):
        self.custom = not self.custom
        self.app.root.after_idle(lambda: self.alive and self.build())

    def fit(self, v):
        """RAM / CPU đang chọn sau khi kẹp theo trần của bản Android v (đổi bản thì cấu hình tự kẹp lại)."""
        ar, ac = and_lim(self.pr, v)
        return min(self.s["ram"], ar), min(self.s["cpu"], ac)

    def set_android(self, v):
        """Đổi bản Android → danh sách RAM / CPU đổi theo trần của bản đó → vẽ lại bảng."""
        if self.s.get("test"):
            ta = str(cp_test_cfg(getattr(self, "site", {})).get("android") or "").strip()
            if ta and ta in and_list(self.pr) and v != ta:
                self._test_and_msg = f"Gói test chỉ dùng Android {ta}"
                return
        if v == self.s["android"]: return
        self.s["android"] = v
        if not self.s.get("test"): self.s["ram"], self.s["cpu"] = self.fit(v)
        self.app.root.after_idle(lambda: self.alive and self.build())

    def set_free(self, on):
        p, s = self.pr, self.s; s["free"] = bool(on)
        if on: s["test"] = False
        if on and self.prof.get("role") != "admin":
            s["ram"] = min(s["ram"], int(num(p.get("free_max_ram"))) or s["ram"]); s["cpu"] = min(s["cpu"], int(num(p.get("free_max_cpu"))) or s["cpu"]); s["qty"] = 1
        if on: s["days"] = int(num(p.get("free_days"))) or 1
        self.build()

    def set_test(self, on):
        """11/12d · 🧪 Bật / tắt chế độ gói test Cloud Phone (SQL v94)."""
        p, s, site = self.pr, self.s, getattr(self, "site", {})
        on = bool(on) and cp_test_live(site)
        s["test"] = on
        if on:
            s["free"] = False
            if hasattr(self, "_ar_var"): self._ar_var.set(False)
            c = cp_test_cfg(site)
            s["qty"] = 1
            s["ram"] = int(_cp_test_num(c.get("ram")) or 1)
            s["cpu"] = int(_cp_test_num(c.get("cpu")) or 1)
            s["days"] = int(_cp_test_num(c.get("days")) or 1)
            avs = and_list(p)
            ta = str(c.get("android") or "").strip()
            if ta and ta in avs:
                s["android"] = ta
            elif not ta:
                ar, ac = and_lim(p, s["android"])
                if s["android"] not in avs or s["ram"] > ar or s["cpu"] > ac:
                    fits = [v for v in avs if s["ram"] <= and_lim(p, v)[0] and s["cpu"] <= and_lim(p, v)[1]]
                    ok = [v for v in fits if not and_why(self.st, v, s["ram"], s["cpu"])]
                    if ok: s["android"] = ok[0]
                    elif fits: s["android"] = fits[0]
            if s["cpu"] < 4 and s["fps"] > 60: s["fps"] = 60
            self.picked = True
        self.build()

    def price_raw(self):
        s = self.s
        if s.get("free"): return 0
        if s.get("test"): return cp_test_price(getattr(self, "site", {}))
        return ctv(self.prof, per_day(self.pr, s["ram"], s["cpu"]) * s["days"]) * s["qty"]

    def price(self):
        s = self.s
        if s.get("free"): return 0
        if s.get("test"): return cp_test_price(getattr(self, "site", {}))
        return qd_apply(self.price_raw(), "cp", s["qty"])

    def check(self):
        p, s, st, adm = self.pr, self.s, self.st, self.prof.get("role") == "admin"
        lo = lambda k: num(p.get(k))
        is_test = bool(s.get("test"))
        if st.get("maint") and not adm: return "Hệ thống đang bảo trì, vui lòng quay lại sau."
        if st.get("online") is False and not adm: return "Máy chủ điện thoại đang tạm ngưng, vui lòng quay lại sau."
        if is_test:
            site = getattr(self, "site", {})
            if not cp_test_live(site): return "Gói test đã tắt."
            ta = str(cp_test_cfg(site).get("android") or "").strip()
            if ta and ta in and_list(p) and s["android"] != ta: return f"Gói test chỉ dùng Android {ta}"
        if s["free"] and not is_test and not adm:
            te = trial_err(p)                                               # v35: chưa nạp đủ / đã dùng thử rồi
            if te: return te
            if s["ram"] > lo("free_max_ram"): return f"Máy miễn phí tối đa {int(lo('free_max_ram'))}GB RAM."
            if s["cpu"] > lo("free_max_cpu"): return f"Máy miễn phí tối đa {int(lo('free_max_cpu'))} nhân."
        if s["android"] not in and_list(p): return "Hãy chọn hệ điều hành (bản Android)."
        ar, ac = and_lim(p, s["android"])
        if not is_test:
            if not lo("min_ram") <= s["ram"] <= ar: return f"Android {s['android']}: RAM từ {int(lo('min_ram'))} đến {ar} GB."
            if not lo("min_cpu") <= s["cpu"] <= ac: return f"Android {s['android']}: CPU từ {int(lo('min_cpu'))} đến {ac} nhân."
            if not s["free"] and not lo("min_days") <= s["days"] <= lo("max_days"): return f"Số ngày phải từ {int(lo('min_days'))} đến {int(lo('max_days'))}."
        else:
            if s["ram"] > ar or s["cpu"] > ac: return f"Android {s['android']} tối đa {ar}GB RAM · {ac} nhân mỗi máy."
        if not lo("min_fps") <= s["fps"] <= lo("max_fps"): return f"FPS phải từ {int(lo('min_fps'))} đến {int(lo('max_fps'))}."
        if s["cpu"] < 4 and s["fps"] > 60: return "Máy dưới 4 nhân chỉ chọn tối đa 60 FPS."
        if not is_test and s["qty"] > self.left and not adm: return f"Tài khoản của bạn chỉ còn được thuê thêm {self.left} máy."
        # 28/11 (SQL v69): bỏ "số lượng còn bán" nhập tay — chỉ chặn khi máy chủ hết chỗ (and_room ngay dưới)
        qty = 1 if (s["free"] or is_test) else s["qty"]
        r = and_room(st, s["android"])
        if r is not None and not adm:
            if not r[0]: return f"Máy chủ Android {s['android']} đang bảo trì — chọn bản khác."
            n = and_slots(st, s["android"], s["ram"], s["cpu"])                 # 11/12e · SQL v95: xếp theo TỪNG máy chủ
            if n is not None and n < qty:
                if n > 0: return (f"Máy chủ Android {s['android']} chỉ còn chỗ cho {n} máy {s['ram']}GB · {s['cpu']} nhân — chọn ít máy hơn, "
                                  "cấu hình nhỏ hơn hoặc bản Android khác.")
                b = and_best_room(st, s["android"], s["ram"], s["cpu"])
                return (f"Chưa máy chủ Android {s['android']} nào còn đủ chỗ cho máy {s['ram']}GB · {s['cpu']} nhân"
                        + (f" — máy chủ trống nhất còn {int(b[0])}GB RAM · {int(b[1])} nhân" if b else "")
                        + " — chọn cấu hình nhỏ hơn hoặc bản Android khác.")
            if n is None and (s["ram"] * qty > r[1] or s["cpu"] * qty > r[2]):
                return (f"Máy chủ Android {s['android']} chỉ còn trống {int(r[1])}GB RAM và {int(r[2])} nhân — chọn ít máy hơn, "
                        "cấu hình nhỏ hơn hoặc bản Android khác.")
        elif st and not adm and (s["ram"] * qty > num(st.get("free_ram")) or s["cpu"] * qty > num(st.get("free_cpu"))):
            return f"Máy chủ chỉ còn trống {int(num(st.get('free_ram')))}GB RAM và {int(num(st.get('free_cpu')))} nhân — chọn ít máy hơn hoặc cấu hình nhỏ hơn."
        return ""

    def upd(self):
        if not self.alive: return
        p, s = self.pr, self.s
        is_test = bool(s.get("test"))
        site = getattr(self, "site", {})
        test_lock = str(cp_test_cfg(site).get("android") or "").strip() if is_test else ""
        has_lock = bool(test_lock and test_lock in and_list(p))
        if has_lock:
            if s["android"] != test_lock: s["android"] = test_lock
        elif s["android"] not in and_list(p) or (self.prof.get("role") != "admin" and and_why(self.st, s["android"], s["ram"], s["cpu"])):  # hết chỗ → tự đổi bản còn chỗ
            ok = [v for v in and_list(p) if not and_why(self.st, v, s["ram"], s["cpu"])                # chỉ đổi sang bản chứa VỪA cấu hình đang chọn
                  and s["ram"] <= and_lim(p, v)[0] and s["cpu"] <= and_lim(p, v)[1]]
            if ok:
                nv = AND_DEF if AND_DEF in ok else ok[0]
                if nv != s["android"]: s["android"] = nv; self.app.root.after_idle(lambda: self.alive and self.build())
        for r in self.rows: r.paint()
        need = self.need()
        if getattr(self, "cust_lbl", None):
            try: self.cust_lbl.config(text="⚙️ Tự chỉnh cấu hình" + ("" if need else f"    {s['ram']}GB · {s['cpu']} nhân · {s['res']} · {s['fps']} FPS"))
            except Exception: pass
        why = {v: and_why(self.st, v, *((s["ram"], s["cpu"]) if is_test else self.fit(v))) for v in and_list(p)}   # giải thích vì sao bản Android bị mờ
        self.and_note.config(text="   ".join(f"Android {v}: " + ("máy chủ đang bảo trì" if w == "off" else "hết chỗ cho cấu hình này")
                                             for v, w in why.items() if w and self.prof.get("role") != "admin"))
        bal = num(self.prof.get("balance"))
        self.bal.config(text="Số dư: " + vnd(bal))
        tmsg = getattr(self, "_test_and_msg", "")
        self._test_and_msg = ""
        if need:                                             # CHƯA chọn gói → không hiện số tiền nào
            self.pick_lbl.config(text="Chưa chọn gói", fg=DIM)
            self.calc.config(text="Bấm 1 gói ở bước 2 để xem giá.")
            if getattr(self, "qd_lbl", None): self.qd_lbl.config(text="")
            self.total.config(text="—"); self.err.config(text="")
            self.go.config(text="Chọn gói trước", state="disabled", bg=LINE)
            return
        cur = None if is_test else next((t for t in getattr(self, "tl", []) if self.tier_on(t)), None)
        if is_test:
            self.pick_lbl.config(fg=TXT, text=f"🧪 {cp_test_name(site)}   ·   Android {s['android']} · {cp_test_sum(site)} · {s['fps']} FPS")
        else:
            name = ("★ Máy dùng thử" if trial_hours(p) else "★ Máy miễn phí") if s["free"] else (f"{cur['icon']}  {cur['name']}" if cur else "⚙️ Cấu hình tự chọn")
            self.pick_lbl.config(fg=TXT, text=f"{name}   ·   Android {s['android']} · {s['cpu']} nhân · {s['ram']}GB · {s['fps']} FPS · "
                                              + (trial_dur(p) if s["free"] else f"{s['days']} ngày" + (f" × {s['qty']} máy" if s["qty"] > 1 else "")))
        bad, sub0, price = self.check(), self.price_raw(), self.price()
        if getattr(self, "qd_lbl", None): self.qd_lbl.config(text="" if (s["free"] or is_test) else qd_hint("cp", s["qty"], sub0))
        if is_test:
            self.calc.config(text=f"🧪 {cp_test_name(site)} · {cp_test_sum(site)} · giá cố định cả gói")
        elif s["free"]:
            self.calc.config(text=f"Dùng thử miễn phí {trial_dur(p)} · Android {s['android']} · {s['ram']}GB · {s['cpu']} nhân")
        else:
            self.calc.config(text=f"({s['ram']}GB × {vnd(p.get('price_ram_gb_day'))} + {s['cpu']} nhân × {vnd(p.get('price_cpu_day'))}) × {s['days']} ngày"
                                  + (f" − {int(num(self.prof.get('ctv_discount')))}% CTV" if is_ctv(self.prof) else "") + (f" × {s['qty']} máy" if s["qty"] > 1 else "")
                                  + (f"  ·  🏷️ −{vnd(sub0 - price)}" if price < sub0 else ""))
        pz, bp = (None, None) if is_test else (getattr(self, "promo", None), getattr(self, "bpay", None))
        if pz: pz.order_changed(); self._promo_code = pz.code
        price0 = price; price = pz.price(price0) if pz and not s["free"] else price0
        bu = bp.use(price) if bp and not s["free"] else 0
        if bp: bp.paint(price, s["free"]); self._blue_on = bool(bp.var.get())
        disc = price0 - price; price = price - bu
        if not s["free"] and not is_test and (disc > 0 or bu > 0):
            self.calc.config(text=self.calc.cget("text") + (f"  ·  🏷️ −{vnd(disc)}" if disc > 0 else "") + (f"  ·  💎 −{blue_n(bu)} Blue" if bu > 0 else ""))
        self.total.config(text="—" if bad else vnd(price))
        low = (s["ram"] < 4 or s["cpu"] < 4) and cur is None and not s["free"] and not is_test     # gói đã ghi rõ công dụng → chỉ nhắc khi tự chỉnh
        warn = "" if bad else (tmsg if tmsg else "Số dư không đủ — cần nạp thêm " + vnd(price - bal) + "." if price > bal
                               else "⚠ Cấu hình này chưa đủ chơi game 3D (cần tối thiểu 4GB · 4 nhân) — hợp treo app, game nhẹ." if low else "")
        self.err.config(text=bad or warn, fg=BAD if bad or (not tmsg and price > bal) else WARN)
        if is_test:
            btn_txt = "Nạp tiền" if not bad and price > bal else "Thuê gói test"
        else:
            btn_txt = ("Nhận máy dùng thử" if trial_hours(p) else "Nhận máy miễn phí") if s["free"] else ("Nạp tiền" if not bad and price > bal else "💎 Thuê bằng Blue" if price <= 0 and bu > 0
                                                                       else "Thuê ngay" + (f" {s['qty']} máy" if s["qty"] > 1 else ""))
        self.go.config(text=btn_txt, state="disabled" if bad else "normal", bg=LINE if bad else ACC)

    def buy(self):
        if self.need(): return                                 # chưa chọn gói → nút đang khoá, chặn thêm 1 lớp
        bad = self.check()
        if bad: self.err.config(text=bad, fg=BAD); return
        if self.promo and not self.s["free"] and not self.s.get("test"): self.promo.ensure(self._buy, self.err)
        else: self._buy()

    def _buy(self):
        import tkinter.messagebox as mb
        s, bal = self.s, num(self.prof.get("balance"))
        if s.get("test"):                                      # 11/12d · 🧪 gói test → RPC cloudphone_order_test (4 tham số, không mã / Blue / tự gia hạn)
            site = getattr(self, "site", {})
            price = cp_test_price(site)
            if price > bal:
                need = price - bal; self.close(); self.app.open_topup(need); return
            what = f"🧪 {cp_test_name(site)} · Android {s['android']} · {s['ram']}GB · {s['cpu']} nhân · {s['days']} ngày · {s['res']} · {s['fps']} FPS"
            if not mb.askyesno("Xác nhận thuê gói test", what + f"\n\nGiá cố định: {vnd(price)}", parent=self.win): return
            self.go.config(state="disabled", text="Đang tạo đơn…")
            args = {"p_android": s["android"] or AND_DEF, "p_res": s["res"], "p_fps": s["fps"], "p_name": None}
            def done_test(_r):
                notify_admin(f"🧪 <b>Đơn GÓI TEST ĐT đám mây</b> — app PC\n1 máy × Android {s['android']} · "
                             f"{s['ram']}GB / {s['cpu']} nhân / {s['days']} ngày / {s['res']} / {s['fps']} FPS\nGiá: {vnd(price)}"
                             f"\n{self.app.auth.email}", self.app.auth)
                s["test"] = False
                self._promo_code = ""; self._blue_on = False; BLUE["t"] = 0; OFFERS["t"] = 0
                self.close(); self.app.refresh()
                mb.showinfo("CloudBlue", "Đã tạo đơn gói test! Máy đang khởi tạo (khoảng 2–3 phút).", parent=self.app.root)
            def fail_test(m):
                if "cloudphone_order_test" in m or "Could not find the function" in m:
                    m = "Gói test chưa sẵn sàng — vui lòng thử lại sau."
                self.upd(); self.err.config(text=m, fg=BAD)          # upd() trước — upd() ghi đè ô lỗi nên đặt câu lỗi sau cùng
            self.bg(lambda: self.app.auth.rpc("cloudphone_order_test", args), done_test, fail_test)
            return
        sub0, price0 = self.price_raw(), self.price()
        pz, bp = (self.promo, self.bpay) if not s["free"] else (None, None)
        pay = pz.price(price0) if pz else price0; bu = bp.use(pay) if bp else 0; price = pay - bu; code = pz.send() if pz else None
        if not s["free"] and price > bal:
            need = price - bal; self.close(); self.app.open_topup(need); return
        what = f"Android {s['android']} · {s['qty']} máy · {s['ram']}GB · {s['cpu']} nhân · " + (f"{s['days']} ngày · " if not s["free"] else "") + f"{s['res']} · {s['fps']} FPS"
        extra = ((f"\n🏷️ Giảm số lượng: −{vnd(sub0 - price0)}" if not s["free"] and price0 < sub0 else "")
                 + (f"\n🏷️ Mã {code}: −{vnd(price0 - pay)}" if code else "") + (f"\n💎 Trả {blue_n(bu)} Blue" if bu > 0 else ""))
        if not mb.askyesno("Xác nhận thuê máy", what + extra + ((f"\n\nMáy dùng thử {trial_dur(self.pr)} — không trừ tiền. Hết giờ máy và dữ liệu tự xoá." if trial_hours(self.pr) else "\n\nMáy miễn phí — không trừ tiền.") if s["free"] else f"\n\nTrừ {vnd(price)} từ số dư?"), parent=self.win): return
        self.go.config(state="disabled", text="Đang tạo đơn…")
        args = {"p_ram": s["ram"], "p_cpu": s["cpu"], "p_days": s["days"], "p_res": s["res"], "p_name": None, "p_fps": s["fps"],
                "p_qty": 1 if s["free"] else s["qty"], "p_android": s["android"]}
        if s["free"]: args["p_free"] = True
        if code: args["p_promo"] = code
        if bu > 0: args["p_blue"] = True
        ar_on = bool(getattr(self, "_ar_var", None) and self._ar_var.get()) and not s["free"]
        def done(_r):
            if ar_on:
                try: self.app.auth.rpc("auto_renew_set", {"p_kind": "cp", "p_target": "__latest__", "p_enabled": True, "p_days": s["days"]})
                except Exception: pass
            notify_admin(f"📱 <b>Đơn ĐT đám mây mới{' (MIỄN PHÍ)' if s['free'] else ''}</b> — app PC\n{s['qty']} máy × Android {s['android']} · "
                         f"{s['ram']}GB / {s['cpu']} nhân / {s['days']} ngày / {s['res']} / {s['fps']} FPS\nGiá: {vnd(price)}"
                         + (f" (mã {code})" if code else "") + (f" · 💎 {blue_n(bu)} Blue" if bu > 0 else "") + f"\n{self.app.auth.email}", self.app.auth)
            self._promo_code = ""; self._blue_on = False; BLUE["t"] = 0; OFFERS["t"] = 0
            self.close(); self.app.refresh()
            mb.showinfo("CloudBlue", ("Đã tạo đơn " + str(s["qty"]) + " máy!" if s["qty"] > 1 else "Đã tạo đơn!") +
                        " Máy đang khởi tạo (khoảng 2–3 phút) — danh sách tự cập nhật khi máy chạy.", parent=self.app.root)
        def fail(m):
            if self.promo: self.promo.fail(m)
            if "Blue" in m: threading.Thread(target=lambda: (blue_load(self.app.auth), self.app.ui(lambda: self.alive and self.upd())), daemon=True).start()
            self.upd(); self.err.config(text=m, fg=BAD)              # 11/12d: upd() trước — trước đây upd() ghi đè làm mất câu lỗi máy chủ trả về
        self.bg(lambda: self.app.auth.rpc("cloudphone_order_custom", args), done, fail)


class RenewDlg(Dlg):
    """Gia hạn 1 máy: chọn số ngày → trừ số dư (giá theo RAM/CPU của máy, có giảm CTV)."""
    def __init__(self, app, phone):
        super().__init__(app, "Gia hạn " + (phone.get("name") or "máy"), 540, 520)
        self.p = phone; self.days = 30
        self.loading("Đang tải giá…")
        self.bg(lambda: (app.shop.pricing(), app.shop.profile()), self._loaded, lambda m: self.loading(m))

    def _loaded(self, r):
        tk = self.app.tk; self.pr, self.prof = r; p = self.p; self.clear()
        mx = int(num(self.pr.get("max_days"))) or 90; self.days = min(30, mx)
        if num(getattr(self, "want_days", 0)) > 0: self.days = max(1, min(int(num(self.want_days)), mx))    # 12/12a (#108): Gia hạn nhanh +7 / +30 ngày
        self.label(self.body, p.get("name") or "Máy", self.app.f_h2).pack(fill="x", padx=18, pady=(16, 0))
        self.label(self.body, f"{p.get('ram')}GB RAM · {p.get('cpu')} nhân{paid_tag(p)} · Android {p.get('android') or '9'} · {fmt_left(p.get('expires_at'))}",
                   self.app.f_t, DIM, wraplength=490).pack(fill="x", padx=18)
        if paid_tag(p):                                   # 22/11 · SQL v49b: gia hạn lúc TẠM hạ → cấu hình đã mua hạ theo cấu hình đang chạy
            q = paid_cfg(p); fa = " / ".join("Android " + v for v in full_and(self.pr, p))
            self.label(self.body, f"⚠ Máy đang tạm chạy {p.get('ram')}GB · {p.get('cpu')} nhân (đã mua {q[0]}GB · {q[1]} nhân). Gia hạn bây giờ tính theo "
                                  f"cấu hình đang chạy và cấu hình đã mua hạ còn {p.get('ram')}GB · {p.get('cpu')} nhân."
                                  + (f" Muốn giữ {q[0]}GB · {q[1]} nhân: đổi sang {fa} trước rồi hãy gia hạn." if fa else ""),
                       self.app.f_s, WARN, wraplength=490).pack(fill="x", padx=18, pady=(6, 0))
        f = self.section("Gia hạn thêm", f"tối đa {mx} ngày")
        self.ch = Chips(self.app, f, [(d, f"{d} ngày") for d in RENEW_DAYS if d <= mx], lambda: self.days, lambda v: self._set(v, True), self.upd, wrap=4)
        self.ch.frame.pack(fill="x")
        line = tk.Frame(f, bg=BG); line.pack(fill="x", pady=(4, 0))
        self.label(line, "Số ngày khác:", self.app.f_s, DIM).pack(side="left")
        self.x = tk.Entry(line, width=6, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat"); self.x.pack(side="left", padx=6, ipady=4)
        def typed(_e=None):
            try: v = int(self.x.get())
            except ValueError: return
            if 1 <= v <= mx: self._set(v, False); self.upd()
        self.x.bind("<KeyRelease>", typed)
        f = self.section("Mã giảm giá · Blue")                # 🏷️ mã giảm giá (SQL v23) + 💎 trả bằng Blue (SQL v27)
        self.promo = PromoBox(self, f, "cp_renew", lambda: {"p_phone": self.p["id"], "p_days": self.days}, self.upd); self.promo.frame.pack(fill="x")
        self.bpay = BluePay(self, f, self.upd)
        ft = self.foot
        self.sum = self.label(ft, "", self.app.f_t, TXT); self.sum.pack(fill="x", padx=16, pady=(10, 0))
        self.err = self.label(ft, "", self.app.f_s, BAD, wraplength=500); self.err.pack(fill="x", padx=16)
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        self.app.btn(bb, "Huỷ", self.close, "soft").pack(side="left")
        self.go = self.app.btn(bb, "Gia hạn", self.renew); self.go.pack(side="right")
        self.upd()

    def _set(self, v, clear):
        self.days = v
        if clear: self.x.delete(0, "end")

    def total(self): return ctv(self.prof, per_day(self.pr, int(num(self.p.get("ram"))), int(num(self.p.get("cpu"))))) * self.days

    def pay(self):
        """(giá thường, giá sau mã, số Blue trừ, tiền trừ số dư)."""
        t0 = self.total(); pz, bp = getattr(self, "promo", None), getattr(self, "bpay", None)
        p1 = pz.price(t0) if pz else t0; bu = bp.use(p1) if bp else 0
        return t0, p1, bu, p1 - bu

    def upd(self):
        if not self.alive: return
        self.ch.paint()
        if getattr(self, "promo", None): self.promo.order_changed()
        per = ctv(self.prof, per_day(self.pr, int(num(self.p.get("ram"))), int(num(self.p.get("cpu"))))); bal = num(self.prof.get("balance"))
        t0, p1, bu, tot = self.pay()
        if getattr(self, "bpay", None): self.bpay.paint(p1)
        exp = parse_iso(self.p.get("expires_at")); base = max(now_utc(), exp) if exp else now_utc()
        new = (base + datetime.timedelta(days=self.days)).astimezone().strftime("%H:%M %d/%m/%Y")
        self.sum.config(text=f"Đơn giá {vnd(per)} / ngày" + (f" (CTV −{int(num(self.prof.get('ctv_discount')))}%)" if is_ctv(self.prof) else "")
                        + f"  ·  Hạn mới: {new}\nThanh toán: {vnd(tot)}" + (f" (🏷️ −{vnd(t0 - p1)})" if p1 < t0 else "")
                        + (f" (💎 −{blue_n(bu)} Blue)" if bu > 0 else "") + f"   ·   Số dư: {vnd(bal)}")
        self.err.config(text="" if tot <= bal else "Số dư không đủ — cần nạp thêm " + vnd(tot - bal) + ".")
        self.go.config(text=("💎 " if tot <= 0 and bu > 0 else "") + f"Gia hạn {self.days} ngày" if tot <= bal else "Nạp tiền")

    def renew(self): self.promo.ensure(self._renew, self.err)

    def _renew(self):
        import tkinter.messagebox as mb
        t0, p1, bu, tot = self.pay(); bal = num(self.prof.get("balance")); code = self.promo.send()
        if tot > bal: self.close(); self.app.open_topup(tot - bal); return
        extra = (f"\n🏷️ Mã {code}: −{vnd(t0 - p1)}" if code else "") + (f"\n💎 Trả {blue_n(bu)} Blue" if bu > 0 else "")
        if not mb.askyesno("Gia hạn", f"Gia hạn “{self.p.get('name')}” thêm {self.days} ngày, trừ {vnd(tot)} từ số dư?" + extra, parent=self.win): return
        self.go.config(state="disabled", text="Đang gia hạn…"); d = self.days
        args = {"p_id": self.p["id"], "p_days": d}
        if code: args["p_promo"] = code
        if bu > 0: args["p_blue"] = True
        def done(_r):
            BLUE["t"] = 0; self.close(); self.app.refresh()
            mb.showinfo("CloudBlue", f"Đã gia hạn +{d} ngày.", parent=self.app.root)
        def fail(m):
            self.promo.fail(m); self.err.config(text=m); self.go.config(state="normal"); self.upd()
        self.bg(lambda: self.app.auth.rpc("cloudphone_renew", args), done, fail)


# ================================================================ 🖥 VPS GPU (máy PC thật cho thuê — SQL v43, 21/11)
#   Mua tự động: khách chọn gói ngày + bản Windows → hệ thống tự giao máy trống đang online + tự cài đúng Windows (không có máy → đơn chờ, shop bật máy là tự giao).
#   Khách tự cài lại / đổi Windows tối đa N lần mỗi lượt thuê (shop đặt), tự gia hạn. Điều khiển = cửa sổ máy chế độ PC (chuột / phím thật).
#   Cơ sở dữ liệu chưa có phần này (hàm pc_* chưa có) → không hiện gì, app chạy như cũ.
VPS = {"info": None, "prod": None, "t": 0.0}


def vps_shop(auth, age=30.0):
    """(thông tin bán tự động, sản phẩm có bảng giá) — đọc lại tối đa 1 lần / age giây."""
    if VPS["info"] is not None and time.time() - VPS["t"] < age: return VPS["info"], VPS["prod"]
    i = auth.rpc("pc_shop_info", {}) or {}
    p = None
    if i.get("on") and i.get("product"):
        rows = auth.rest("product_list?id=eq." + urllib.parse.quote(str(i["product"])) + "&select=*") or []
        p = rows[0] if rows else None
    VPS.update(info=i, prod=p, t=time.time())
    return i, p


def vps_plans(prod):
    out = []
    for x in (prod or {}).get("plans") or []:
        try:
            d, pr = int(x.get("days")), int(num(x.get("price")))
            if d > 0 and pr >= 0: out.append((d, pr))
        except Exception: pass
    return sorted(out)


def vps_lin(os_id):
    """22.11f · bản Linux CachyOS (KDE): điều khiển như máy Windows, không dùng card NVIDIA."""
    return str(os_id or "").strip().lower() == "cachyos"


def vps_os_name(os_id, os_list=()):
    for o in os_list or ():
        if isinstance(o, dict) and o.get("id") == os_id and o.get("name"): return str(o["name"])
    return "Linux CachyOS" if vps_lin(os_id) else "Windows " + str(os_id or "").upper()


def vps_inst_time(os_id): return L("30–60 phút", "30–60 min") if vps_lin(os_id) else L("15–30 phút", "15–30 min")


VPS_LIN_NOTE = ("🐧 Linux CachyOS (KDE): điều khiển từ xa như máy Windows. Bản Linux không dùng card đồ hoạ NVIDIA và không chạy phần mềm / game Windows.",
                "🐧 Linux CachyOS (KDE): remote control just like Windows. The Linux edition doesn't use the NVIDIA GPU and can't run Windows apps / games.")


def vps_err(m):
    m = str(m or "")
    for k, vi, en in (("NO_LEFT", "Máy này đã hết lượt cài lại trong lượt thuê — nhắn shop nếu cần thêm.", "No reinstalls left for this rental."),
                      ("BUSY", "Máy đang cài hệ điều hành — chờ xong rồi thử lại.", "The OS is being installed — try again later."),
                      ("CANT_OS", "Máy của bạn chưa đổi được sang bản này (Linux cần máy UEFI đã tắt Secure Boot). Nhắn shop nếu cần.",   # 22.11f · SQL v50
                       "Your machine can't switch to this edition yet. Contact the shop."),
                      ("EXPIRED", "Máy đã hết hạn — gia hạn trước.", "Expired — renew first."),
                      ("NOT_AUTO", "Sản phẩm này chưa bật giao tự động.", "Automatic delivery is off."),
                      ("INSUFFICIENT_BALANCE", "Số dư không đủ — nạp thêm rồi thử lại.", "Not enough balance — top up first."),
                      ("SLOW_DOWN", "Bạn thao tác hơi nhanh — thử lại sau ít phút.", "Too many requests — try again later."),
                      ("NOT_ALLOWED", "Máy này không thuộc tài khoản của bạn.", "This machine is not on your account."),
                      ("OFFLINE", "Máy đang tắt / mất kết nối nên không nhận được lệnh. Cần bật lại thì nhắn shop kèm tên máy.",      # 22/11 · SQL v48
                       "The machine is offline and can't get the command. Contact the shop to turn it back on."),
                      ("BAD_CMD", "Lệnh không hợp lệ — cập nhật app rồi thử lại.", "Invalid command — update the app and try again.")):
        if k in m: return L(vi, en)
    return m


def vps_pow(pc, now=None):
    """22/11 · SQL v48: lệnh khởi động lại / tắt máy gần nhất (khách hoặc shop bấm) → (mã, chữ, màu, câu giải thích) hoặc None (như web):
       boot = đang khởi động lại (3 phút đầu luôn hiện; máy chưa báo về thì hiện tiếp tới 15 phút) · down = đang tắt · offd = đã tắt hẳn.
       Lệnh chưa tới máy (queued) chỉ tính khi máy đang bật."""
    p = (pc or {}).get("pow") or {}
    if not isinstance(p, dict) or p.get("cmd") not in ("reboot", "shutdown"): return None
    at = parse_iso(p.get("at")) if p.get("at") else None
    if not at: return None
    age = ((now or now_utc()) - at).total_seconds(); online = bool(pc.get("online"))
    got = p.get("state") in ("sent", "done"); shop = p.get("by") != "customer"
    if p["cmd"] == "reboot":
        boot = L("🔁 Đang khởi động lại…", "🔁 Restarting…")
        if not got:
            return ("boot", boot, WARN, L("Đang gửi lệnh tới máy — máy nhận là khởi động lại ngay.", "Sending the command — the machine restarts as soon as it gets it.")) if online and age < 600 else None
        if age < 180 or (not online and age < 900):
            return "boot", boot, WARN, ((L("Shop vừa khởi động lại máy. ", "The shop restarted the machine. ") if shop else "")
                                        + L("Thường 1–3 phút là dùng lại được. Quá 10 phút chưa lên thì nhắn shop kèm tên máy.",
                                            "Usually back in 1–3 minutes. Not back after 10 minutes? Contact the shop with the machine name."))
        return None
    down = L("⏻ Đang tắt máy…", "⏻ Shutting down…")
    if not got:
        return ("down", down, WARN, L("Đang gửi lệnh tới máy — máy nhận là tắt ngay.", "Sending the command — the machine turns off as soon as it gets it.")) if online and age < 600 else None
    if online: return ("down", down, WARN, L("Máy tắt sau khoảng 10 giây.", "It turns off in about 10 seconds.")) if age < 180 else None
    t = at.astimezone().strftime("%H:%M")
    return "offd", L("⏻ Đã tắt máy", "⏻ Shut down"), WARN, (
        L(f"Shop đã tắt máy lúc {t}. Cần dùng thì nhắn shop bật lại.", f"The shop shut it down at {t}. Contact the shop to turn it back on.") if shop
        else L(f"Bạn đã tắt máy lúc {t} — máy tắt hẳn. Cần dùng lại thì nhắn shop bật nguồn (shop đã được báo).",
               f"You shut it down at {t} — it stays off. Ask the shop to turn it back on (they have been notified)."))


def vps_state(x):
    """(mã, chữ, màu, câu giải thích) của 1 mục VPS."""
    pc = x.get("pc") or {}; job = pc.get("job") or None; st = x.get("state")
    lf = left_secs(x.get("until")) if x.get("until") else None
    if st == "waiting": return "wait", L("⏳ Đang chờ máy", "⏳ Waiting"), WARN, L(f"Shop đã nhận đơn. Có máy là tự giao + cài {x.get('os_name') or 'Windows'} — không cần nhắn shop.", "Order received — delivered automatically.")
    if st == "cancelled": return "end", L("✕ Đã huỷ", "✕ Cancelled"), DIM, L("Tiền hoàn (nếu có) đã về số dư.", "Any refund went to your balance.")
    if st == "ended": return "end", L("■ Đã kết thúc", "■ Ended"), DIM, (L("Hết hạn không gia hạn — máy đã được thu hồi và xoá sạch. Muốn dùng tiếp: thuê máy mới.",
                                                                          "Expired without renewal — the machine was reclaimed and wiped.") if x.get("end_why") == "expired" else "")
    if job:
        jn, jl = vps_os_name(job.get("os")), vps_lin(job.get("os"))
        if job.get("state") == "queued" and pc.get("online") is False:
            return "inst", L("⏸ Chờ bật máy để cài lại", "⏸ Waiting to power on"), WARN, ""
        return "inst", (L("⚙ Đang cài Linux CachyOS", "⚙ Installing Linux CachyOS") if jl else L("⚙ Đang cài Windows", "⚙ Installing Windows")), WARN, (
            L(f"Máy đang cài {jn} ({vps_inst_time(job.get('os'))}), xong là vào được.", f"Installing {jn} ({vps_inst_time(job.get('os'))}).")
            if job.get("state") == "sent" else L(f"Máy sắp khởi động lại để cài {jn}…", f"The machine will restart to install {jn}…"))
    gu = parse_iso(x.get("grace_until")) if x.get("grace_until") else None                 # 21/11f · v44: hết hạn nhưng máy còn giữ cho khách tới lúc này
    if lf is not None and lf <= 0 and gu and gu > now_utc():
        t = gu.astimezone().strftime("%H:%M %d/%m")
        return "exp", L("⛔ Hết hạn — đang giữ máy", "⛔ Expired — on hold"), BAD, (
            (L("🔒 Máy đã khoá. ", "🔒 Locked. ") if pc.get("lock") else L("Máy đã tự tắt. ", "Shut down. ") if pc.get("off") else "")
            + L(f"Gia hạn trước {t} để giữ máy + dữ liệu — gia hạn xong máy tự mở lại sau 1–2 phút. Quá giờ đó máy bị thu hồi và xoá sạch.",
                f"Renew before {t} to keep the machine and data — it unlocks 1–2 min after renewal. After that it is reclaimed and wiped."))
    if lf is not None and lf <= 0: return "exp", L("⛔ Hết hạn", "⛔ Expired"), BAD, (L("Máy đã tự tắt. Gia hạn để dùng tiếp — shop bật lại máy cho bạn.", "Renew and the shop turns it back on.")
                                                                                   if pc.get("off") else L("Gia hạn để dùng tiếp.", "Renew to keep using it."))
    pw = vps_pow(pc)                                                                       # 22/11 · v48: đang khởi động lại / đang tắt / đã tắt
    if pw: return pw
    if not pc.get("online"): return "off", L("○ Máy đang tắt / mất mạng", "○ Offline"), WARN, L("Máy chưa báo về. Lâu quá 5 phút thì nhắn shop kèm tên máy.", "Not reporting — contact the shop if it lasts.")
    if (pc.get("last_job") or {}).get("state") == "failed":
        return "warn", L("⚠ Cài lại chưa xong", "⚠ Reinstall failed"), WARN, L("Lần cài lại vừa rồi bị lỗi — bấm 📋 Báo admin để shop xử lý.", "The last reinstall failed — click 📋 Report to the admin.")
    return "run", L("● Sẵn sàng", "● Ready"), OK, ""


def fitwrap(w, pad=4):
    """Nhãn tự xuống dòng theo đúng bề ngang thật của nó (21/11f) — không bị cắt chữ khi cửa sổ hẹp / màn phóng to."""
    def on(e):
        n = max(120, int(e.width) - pad)
        try:
            if abs(int(float(str(w.cget("wraplength")) or 0)) - n) > 2: w.configure(wraplength=n)
        except Exception: pass
    try: w.bind("<Configure>", on, add="+")
    except Exception: pass
    return w


def vps_hidden(x, now=None):
    """21.11k · thẻ "Đã kết thúc" / "Đã huỷ" quá giờ tự ẩn (SQL v45b trả hide_at = kết thúc + 30 phút) → không vẽ nữa."""
    h = parse_iso(x.get("hide_at")) if isinstance(x, dict) and x.get("hide_at") else None
    return bool(h and h <= (now or now_utc()))


def vps_live(data):
    """Các VPS đang thuê, máy đang bật, điều khiển được ngay (để 'Mở tất cả' / đếm)."""
    out = []
    for x in ((data or {}).get("items") or []):
        if not isinstance(x, dict) or x.get("state") != "active": continue
        pc = x.get("pc") or {}
        if pc.get("id") and vps_state(x)[0] in ("run", "warn"): out.append(str(pc["id"]))
    return out


def vps_cards(app, slot, data, more=True, prof=None, mt_bar=True):
    """Thẻ "VPS GPU của bạn" (21.11k: ở Máy của tôi, giống thẻ máy Cloud Phone) — ▶ Điều khiển (mở thêm ô bên phải, mở được nhiều máy cùng lúc)
       · ⏱ Gia hạn · Khác ▾ (cài lại Windows, cửa sổ riêng, báo admin, 🗑 Huỷ máy). more = có nút "+ Thuê thêm"."""
    now_ = now_utc()
    items = [x for x in ((data or {}).get("items") or []) if isinstance(x, dict) and not vps_hidden(x, now_)]
    if not items: return
    tk = app.tk; mx = int(num((data or {}).get("reinstall_max", 2)))
    os_list = [o for o in ((data or {}).get("os") or []) if isinstance(o, dict) and o.get("id")]
    mt = pc_maint_msg(prof if prof is not None else getattr(app, "prof", None))      # 21/11f · bảo trì riêng VPS GPU → khoá điều khiển + cài lại
    can_cancel = bool((data or {}).get("cancel"))                                    # SQL v45: khách tự huỷ máy
    can_power = bool((data or {}).get("power"))                                      # 22/11 · SQL v48: khách tự khởi động lại / tắt máy
    try: docked = app.docked_pids()
    except Exception: docked = set()
    live = vps_live(data)
    can_ren = bool((data or {}).get("rename"))                                          # 27/11 · SQL v60: khách tự đặt tên riêng cho máy
    hd = tk.Frame(slot, bg=BG); hd.pack(fill="x", pady=(10, 4), padx=8)
    tk.Label(hd, text=L("🖥 VPS GPU của bạn", "🖥 Your GPU VPS"), font=(FONT, 13, "bold"), fg=TXT, bg=BG).pack(side="left")
    mini = more and bool(prefs().get("vps_min"))                                     # 27/11 · Ẩn ▴ / Hiện ▾ (nhớ trên máy) — chỉ ở Máy của tôi
    if more:
        def tog():
            prefs({"vps_min": not mini}); app._vps_sig = None; app._paint_vps(getattr(app, "vps_last", None))
        app.btn(hd, L("Hiện ▾", "Show ▾") if mini else L("Ẩn ▴", "Hide ▴"), tog, "ghost", padx=10, pady=4, font=(FONT, 9, "bold")).pack(side="right")
        if mini: return
    if more: app.btn(hd, L("+ Thuê thêm", "+ Rent more"), lambda: VpsBuyDlg(app), tint=SKY, padx=11, pady=4, font=(FONT, 9, "bold")).pack(side="right", padx=(0, 6))
    if hasattr(app, "open_wall") and any(isinstance(x.get("pc"), dict) and x["pc"].get("id") and x.get("state") == "active" for x in items):   # 22.11c: lưới xem trực tiếp mọi VPS GPU
        app.btn(hd, L("▦ Xem tất cả", "▦ View all"), lambda: app.open_wall("pc"), tint=OK, padx=11, pady=4,
                font=(FONT, 9, "bold")).pack(side="right", padx=(0, 6))
    if len(live) >= 2 and not mt and hasattr(app, "open_pc"):                       # mở hết các máy đang bật vào ô bên phải (mỗi máy 1 ô)
        app.btn(hd, L(f"▦ Mở tất cả ({len(live)})", f"▦ Open all ({len(live)})"), lambda ids=tuple(live): [app.open_pc(i) for i in ids], "ghost",
                padx=11, pady=4, font=(FONT, 9, "bold")).pack(side="right", padx=(0, 6))
    if mt and mt_bar: vps_maint_bar(app, slot, mt).pack(fill="x", padx=8, pady=(2, 4))      # trang VPS GPU đã có dòng bảo trì ở đầu trang → không lặp
    for x in items:
        pc = x.get("pc") or {}; code, st, col, why = vps_state(x); pid = str(pc.get("id") or "")
        c = tk.Frame(slot, bg=CARD, highlightbackground=OK if code == "run" else WARN if code in ("wait", "inst", "off", "warn", "boot", "down", "offd") else LINE, highlightthickness=1)
        c.pack(fill="x", padx=8, pady=4)
        row = tk.Frame(c, bg=CARD); row.pack(fill="x", padx=16, pady=(12, 2))
        tk.Label(row, text=str(x.get("label") or pc.get("name") or L("VPS GPU", "GPU VPS"))[:40] + ("" if x.get("label") else (f"  ·  {int(num(x.get('days')))} " + L("ngày", "days") if x.get("days") else "")),
                 font=(FONT, 12, "bold"), fg=TXT, bg=CARD).pack(side="left")
        if x.get("label") and pc.get("name"): tk.Label(row, text="  " + str(pc.get("name"))[:30], font=app.f_s, fg=DIM, bg=CARD).pack(side="left", pady=(2, 0))
        if can_ren and x.get("state") == "active" and pid:
            rn = tk.Label(row, text=" ✏️", font=("Segoe UI Emoji", 10), fg=DIM, bg=CARD, cursor="hand2"); rn.pack(side="left")
            rn.bind("<Button-1>", lambda _e, q=x: vps_rename(app, q))
        tk.Label(row, text=st, font=(FONT, 9, "bold"), tint=col, padx=10, pady=3).pack(side="right")
        spec = ([str(x.get("os_name") or "")] + [str(g) for g in (pc.get("gpus") or [])[:1] if g and not vps_lin(pc.get("os"))]          # Linux không dùng card đồ hoạ
                + ([f"{round(num(pc.get('ram_gb')))}GB RAM"] if num(pc.get("ram_gb")) > 0 else []))
        tk.Label(c, text=" · ".join(q for q in spec if q), font=app.f_t, fg=DIM, bg=CARD, anchor="w").pack(fill="x", padx=16)
        if why: fitwrap(tk.Label(c, text=why, font=app.f_s, fg=BAD if code in ("exp", "warn") else WARN if code in ("off", "inst", "wait", "boot", "down", "offd") else DIM, bg=CARD, anchor="w",
                                 wraplength=460, justify="left")).pack(fill="x", padx=16, pady=(2, 0))
        if code == "warn":                                          # 21/11f · cài lại lỗi → lý do + 📋 Báo admin
            jm = str((pc.get("last_job") or {}).get("msg") or "").strip()
            if jm: fitwrap(tk.Label(c, text=jm, font=app.f_s, fg=BAD, bg=CARD, anchor="w", wraplength=460, justify="left")).pack(fill="x", padx=16, pady=(2, 0))
            app.btn(c, "📋 " + L("Báo admin", "Report to the admin"), lambda q=x: VpsReportDlg(app, q), "ghost", padx=12, pady=5,
                    font=(FONT, 9, "bold")).pack(anchor="w", padx=16, pady=(6, 0))
        if code in ("inst", "wait"): vps_progress(app, c, x, code == "inst")      # 21/11f · thanh tiến độ có đếm giờ
        if x.get("state") == "active" and x.get("until") and left_secs(x["until"]) > 0:
            tk.Label(c, text="⏱ " + fmt_left(x["until"]), font=app.f_s, fg=WARN if left_secs(x["until"]) < 86400 else DIM, bg=CARD, anchor="w").pack(fill="x", padx=16, pady=(2, 0))
        hide = parse_iso(x.get("hide_at")) if x.get("hide_at") else None
        if code == "end" and hide:                                  # 21.11k: thẻ đã kết thúc tự ẩn sau 30 phút
            tk.Label(c, text="🕒 " + L("Thẻ này tự ẩn lúc ", "This card disappears at ") + hide.astimezone().strftime("%H:%M"), font=app.f_s, fg=DIM, bg=CARD,
                     anchor="w").pack(fill="x", padx=16, pady=(2, 0))
        if x.get("state") != "active" or not pid:
            tk.Frame(c, bg=CARD, height=10).pack(fill="x"); continue
        bar = tk.Frame(c, bg=CARD); bar.pack(fill="x", padx=16, pady=(10, 13))
        on = pid in docked
        b = app.btn(bar, L("▶  Đang mở", "▶  Open now") if on else "▶  " + L("Điều khiển", "Control"), lambda i=pid: app.open_pc(i), padx=18, pady=8)
        b.pack(side="left")
        if on: b.config(bg="#2fd9a6", fg="#03261b")
        if code not in ("run", "warn", "boot") or mt: b.config(state="disabled", bg=LINE)     # đang khởi động lại: vẫn mở được (máy lên là vào)
        mo = app.btn(bar, L("Khác ▾", "More ▾"), None, "ghost", padx=12, pady=8)
        mo.config(command=lambda q=x, w=mo: vps_more(app, q, w, os_list, mx, mt, can_cancel, can_ren)); mo.pack(side="right")
        if pid and code != "exp":
            app.btn(bar, "👥 " + L("Chia sẻ", "Share"), lambda i=pid, nm=str(x.get("label") or pc.get("name") or "VPS GPU"): VpsShareDlg(app, i, nm), "ghost", padx=10, pady=8).pack(side="right", padx=(0, 6))
        if x.get("rental") is not None:
            app.btn(bar, L("⏱ Gia hạn", "⏱ Renew"), lambda q=x: VpsRenewDlg(app, q), "ghost", pady=8).pack(side="right", padx=(0, 6))
        if can_power:                                               # 22/11 · ⏻ Nguồn: 🔁 khởi động lại · ⏻ tắt hẳn (máy phải đang bật)
            pb = app.btn(bar, L("⏻ Nguồn", "⏻ Power"), lambda q=x: VpsPowerDlg(app, q), "ghost", pady=8)
            pb.pack(side="right", padx=(0, 6))
            if code not in ("run", "warn") or mt: pb.config(state="disabled")



class VpsShareDlg(Dlg):
    """01/12 · 👥 Chia sẻ / chuyển nhượng VPS GPU & VPS Ảo hoá (SQL v74 pc_share_*)."""
    def __init__(self, app, pc_id, name):
        super().__init__(app, f"👥 {L('Chia sẻ', 'Share')} · {name}", 520, 480)
        self.pc_id = str(pc_id or ""); self.vps_name = name or "VPS"
        tk = app.tk
        top = tk.Frame(self.body, bg=BG); top.pack(fill="x", padx=16, pady=(12, 6))
        tk.Label(top, text=L("Tạo mã chia sẻ dùng chung (tối đa 5 người) hoặc chuyển nhượng VPS:",
                             "Create a share code (up to 5 people) or transfer this VPS:"), font=app.f_s, fg=DIM, bg=BG, anchor="w").pack(fill="x")
        self.v_days = tk.IntVar(value=7)
        dr = tk.Frame(self.body, bg=BG); dr.pack(fill="x", padx=16, pady=4)
        for dv, lbl in ((1, L("1 ngày", "1d")), (3, L("3 ngày", "3d")), (7, L("7 ngày", "7d")), (30, L("30 ngày", "30d")), (0, L("Vĩnh viễn", "Forever"))):
            tk.Radiobutton(dr, text=lbl, variable=self.v_days, value=dv, bg=BG, fg=TXT, selectcolor=CARD, activebackground=BG, activeforeground=TXT).pack(side="left", padx=(0, 8))
        br = tk.Frame(self.body, bg=BG); br.pack(fill="x", padx=16, pady=6)
        self.b_mk = app.btn(br, "👥 " + L("Tạo mã chia sẻ", "Create share code"), lambda: self._make("share"), padx=12, pady=6)
        self.b_mk.pack(side="left", padx=(0, 8))
        self.b_tr = app.btn(br, "🎁 " + L("Tạo mã chuyển nhượng", "Transfer code"), lambda: self._make("transfer"), "ghost", padx=12, pady=6)
        self.b_tr.pack(side="left")
        self.code_lbl = tk.Label(self.body, text="", font=(FONT, 13, "bold"), fg="#2fd9a6", bg=BG)
        self.code_lbl.pack(fill="x", padx=16, pady=(4, 4))
        self.lst = tk.Frame(self.body, bg=BG); self.lst.pack(fill="both", expand=True, padx=16, pady=6)
        self._load()

    def _make(self, kind):
        import tkinter.messagebox as mb
        if kind == "transfer" and not mb.askyesno("CloudBlue", L(f"Tạo mã chuyển nhượng “{self.vps_name}”? Người nhập mã sẽ thành chủ mới.", f"Transfer “{self.vps_name}”?"), parent=self.win):
            return
        payload = {"p_pc": self.pc_id, "p_kind": kind}
        if kind == "share": payload["p_days"] = int(self.v_days.get())
        def done(r):
            c = (r or {}).get("code") or ""
            if c:
                self.code_lbl.config(text=f"Mã mới: {c}  (đã chép vào clipboard)")
                try: self.win.clipboard_clear(); self.win.clipboard_append(c)
                except Exception: pass
            self._load()
        self.bg(lambda: self.app.auth.rpc("pc_share_create", payload), done, lambda m: mb.showerror("CloudBlue", m, parent=self.win))

    def _load(self):
        tk = self.app.tk
        def done(r):
            for w in self.lst.winfo_children(): w.destroy()
            items = r if isinstance(r, list) else ((r or {}).get("items") or (r or {}).get("shares") or [])
            if not items:
                tk.Label(self.lst, text=L("Chưa có chia sẻ hoặc mã nào đang hoạt động.", "No active shares yet."), font=self.app.f_s, fg=DIM, bg=BG).pack(anchor="w")
                return
            for it in items[:10]:
                row = tk.Frame(self.lst, bg=CARD, padx=10, pady=6); row.pack(fill="x", pady=3)
                who = it.get("code") or it.get("email") or it.get("user_name") or "User"
                k = L("Chuyển nhượng", "Transfer") if it.get("kind") == "transfer" else L("Chia sẻ", "Shared")
                tk.Label(row, text=f"{k} · {who}", font=self.app.f_s, fg=TXT, bg=CARD).pack(side="left")
                sid = str(it.get("id") or "")
                if sid:
                    self.app.btn(row, L("Thu hồi", "Revoke"), lambda s=sid: self.bg(lambda: self.app.auth.rpc("pc_share_revoke", {"p_id": s}), lambda _: self._load(), lambda _: None), "ghost", padx=8, pady=3).pack(side="right")
        self.bg(lambda: self.app.auth.rpc("pc_share_list", {"p_pc": self.pc_id}), done, lambda _: None)


def vps_rename(app, x):
    """✏️ Đổi tên VPS GPU (SQL v60 pc_my_rename): tên riêng chỉ khách thấy, tên gốc của shop vẫn hiện nhỏ để báo shop."""
    pc = x.get("pc") or {}
    n = ask_name(app, L("Đổi tên máy", "Rename machine"), L(f"Tên riêng chỉ bạn thấy (tối đa 32 ký tự). Tên gốc {pc.get('name')} vẫn hiện nhỏ bên cạnh.\nĐể trống = dùng lại tên gốc.",
                                                            f"Only you see this name (max 32 characters). Empty = use the original name {pc.get('name')}."), x.get("label"))
    if n is None: return
    def job():
        try:
            app.auth.rpc("pc_my_rename", {"p_pc": str(pc.get("id") or ""), "p_name": n})
            app.ui(lambda: (app.refresh(), vm_note(app, L(f'Đã đổi tên thành "{n}".', f'Renamed to "{n}".') if n else L("Đã bỏ tên riêng — dùng lại tên gốc.", "Name cleared."))))
        except Exception as e:
            m = str(e); m = L("Shop chưa bật đổi tên máy — thử lại sau.", "Renaming isn't available yet.") if vm_missing(m) else vps_err(m)
            app.ui(lambda: vm_note(app, m, True))
    threading.Thread(target=job, daemon=True).start()


def vps_more(app, x, widget, os_list, mx, mt, can_cancel, can_ren=False):
    """Menu "Khác ▾" của 1 VPS GPU: cài lại / đổi Windows · mở cửa sổ riêng · ✏️ đổi tên (SQL v60) · báo admin · 🗑 Huỷ máy (không hoàn tiền)."""
    pc = x.get("pc") or {}; pid = str(pc.get("id") or ""); code = vps_state(x)[0]; left = int(num(x.get("left")))
    m = app.tk.Menu(app.root, tearoff=0, bg=CARD, fg=TXT, activebackground=ACC, activeforeground=TXT, font=(FONT, 10))
    if x.get("rental") is not None:
        m.add_command(label=L(f"🔄 Cài lại / đổi hệ điều hành ({left}/{mx} lượt)…", f"🔄 Reinstall / switch the OS ({left}/{mx})…"),
                      command=lambda: VpsReDlg(app, x, os_list, mx), state="disabled" if left < 1 or code in ("inst", "exp") or not os_list or mt else "normal")
    m.add_command(label=L("⧉ Mở cửa sổ riêng", "⧉ Open in its own window"), command=lambda: spawn_viewer(pid, "--view", "--pc"),
                  state="normal" if code in ("run", "warn") and not mt else "disabled")
    if can_ren and x.get("state") == "active" and pid: m.add_command(label=L("✏️ Đổi tên máy…", "✏️ Rename machine…"), command=lambda: vps_rename(app, x))
    m.add_command(label=L("📋 Báo admin (copy nội dung gửi shop)…", "📋 Report to the admin…"), command=lambda: VpsReportDlg(app, x))
    if can_cancel:
        m.add_separator()
        m.add_command(label=L("🗑 Huỷ máy (trả máy, xoá sạch, không hoàn tiền)…", "🗑 Cancel machine (wipe, no refund)…"), command=lambda: VpsCancelDlg(app, x))
    try: m.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())
    finally: m.grab_release()


def vps_maint_bar(app, parent, msg):
    """21/11f · Dòng vàng "VPS GPU đang bảo trì" (admin bật riêng cho VPS GPU trên web)."""
    tk = app.tk; ac = "#ffc861"; bg = _mix(ac, BG, .14)
    f = tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=_mix(ac, BG, .6), radius=14)
    fitwrap(tk.Label(f, text=msg, font=(FONT, 10, "bold"), fg="#ffe3a3", bg=bg, anchor="w", justify="left", wraplength=520)).pack(fill="x", padx=14, pady=10)
    return f


def _bar_draw(cv, pct, col):
    """Thanh tiến độ bo tròn (vẽ bằng 2 nét đầu tròn trên Canvas)."""
    try:
        w = max(12, cv.winfo_width()); h = max(4, int(float(cv.cget("height")))); r = h / 2
        cv.delete("all")
        cv.create_line(r, r, w - r, r, width=h, fill=LINE, capstyle="round")
        cv.create_line(r, r, r + max(.5, (w - h) * max(0.0, min(1.0, pct))), r, width=h, fill=col, capstyle="round")
    except Exception: pass


def vps_progress(app, parent, x, inst):
    """21/11f · Thanh tiến độ + đồng hồ đếm (mỗi giây) cho VPS đang cài Windows / đang chờ máy. % ước tính theo thời gian thường mất
       (cài ~25 phút · chờ ~10 phút); lâu bất thường → vàng + nút 📋 Báo admin (như web / app điện thoại)."""
    tk = app.tk; pc = x.get("pc") or {}; job = pc.get("job") or {}
    box = tk.Frame(parent, bg=CARD); box.pack(fill="x", padx=16, pady=(8, 0))
    if inst and job.get("state") == "queued":
        if pc.get("online") is False:
            lbl = tk.Label(box, text="⏸ " + L("Máy đang tắt — chưa nhận lệnh cài lại, nhắn shop bật máy",
                                              "Machine is off — reinstall command not received yet, contact the shop to turn it on"),
                           font=app.f_s, fg=WARN, bg=CARD, anchor="w", justify="left")
            lbl.pack(fill="x"); fitwrap(lbl)
            app.btn(box, "📋 " + L("Báo admin", "Report to the admin"), lambda: VpsReportDlg(app, x), "ghost", padx=12, pady=5,
                    font=(FONT, 9, "bold")).pack(anchor="w", pady=(6, 0))
        else:
            lbl = tk.Label(box, text="⏳ " + L("Đang gửi lệnh tới máy…", "Sending command to the machine…"),
                           font=app.f_s, fg=DIM, bg=CARD, anchor="w", justify="left")
            lbl.pack(fill="x"); fitwrap(lbl)
        return box
    t0 = parse_iso((job.get("sent") or job.get("at")) if inst else x.get("created_at")) or now_utc()
    lin = inst and vps_lin(job.get("os"))
    exp = (45 if lin else 25 if inst else 10) * 60; osu = str(job.get("os") or "").upper()
    cv = tk.Canvas(box, height=max(6, tk.px(8)), bg=CARD, highlightthickness=0); cv.pack(fill="x")
    lbl = tk.Label(box, text="", font=app.f_s, fg=DIM, bg=CARD, anchor="w", justify="left"); lbl.pack(fill="x", pady=(4, 0)); fitwrap(lbl)
    rep = app.btn(box, "📋 " + L("Báo admin", "Report to the admin"), lambda: VpsReportDlg(app, x), "ghost", padx=12, pady=5, font=(FONT, 9, "bold"))
    st = {"late": None, "pct": 0, "col": SKY}
    cv.bind("<Configure>", lambda e: _bar_draw(cv, st["pct"] / 100, st["col"]), add="+")
    def tick():
        try:
            if not lbl.winfo_exists(): return
        except Exception: return
        sec = max(0, int((now_utc() - t0).total_seconds()))
        pct = int(min(96 if inst else 90, max(2, round(100 * (1 - math.exp(-sec / (exp * .55)))))))
        late = sec > exp * (2 if inst else 3)
        stage = (L("Đang chờ máy — có máy là tự giao + tự cài", "Waiting — assigned automatically") if not inst
                 else L("Khởi động lại vào bộ cài", "Restarting into setup") if sec < 150
                 else (L("Đang cài Linux CachyOS", "Installing Linux CachyOS") if sec < 45 * 60 else L("Sắp xong…", "Almost done…")) if lin
                 else L("Đang cài Windows ", "Installing Windows ") + osu if sec < 15 * 60
                 else L("Cài driver · khởi động lần đầu", "Drivers · first boot") if sec < 26 * 60 else L("Sắp xong…", "Almost done…"))
        st["pct"], st["col"] = pct, WARN if late else SKY
        _bar_draw(cv, pct / 100, st["col"])
        if st["late"] != late:
            st["late"] = late; lbl.config(fg=WARN if late else DIM)
            if late: rep.pack(anchor="w", pady=(6, 0))
            else: rep.pack_forget()
        lbl.config(text=f"{stage} · {pct}% · " + L("đã chạy ", "elapsed ") + mmss(sec)
                   + (L(" · lâu hơn bình thường", " · taking longer than usual") if late else L(" · thường ~", " · usually ~") + str(exp // 60) + L(" phút", " min")))
        try: lbl.after(1000, tick)
        except Exception: pass
    tick()
    return box


def vps_report_text(app, x):
    """Nội dung soạn sẵn gửi admin: máy · việc / lỗi · Windows · tài khoản · lượt thuê · giờ."""
    pc = x.get("pc") or {}; job = pc.get("job") or {}; lj = pc.get("last_job") or {}
    code, st = vps_state(x)[:2]
    def el(t):
        d = parse_iso(t)
        return mmss((now_utc() - d).total_seconds()) if d else "?"
    what = ((L("Cài lại hệ điều hành bị LỖI", "OS reinstall FAILED") + (f": {lj.get('msg')}" if lj.get("msg") else "")) if code == "warn"
            else (L("Máy đang tắt — lệnh cài lại chưa tới máy (đã chờ ", "Machine is off — reinstall command not received yet (waited ") + el(job.get("at")) + ")") if code == "inst" and job.get("state") == "queued" and pc.get("online") is False
            else (L("Cài lại ", "Reinstall ") + vps_os_name(job.get("os")) + L(" — đã chạy ", " — running for ") + el(job.get("sent") or job.get("at")) + L(" chưa xong", "")) if code == "inst"
            else (L("Chờ giao máy — đã chờ ", "Waiting for a machine — ") + el(x.get("created_at"))) if code == "wait"
            else st)
    prof = getattr(app, "prof", None) or {}
    user = str(prof.get("username") or prof.get("email") or getattr(getattr(app, "auth", None), "email", "") or "")
    return "\n".join([L("[CLOUDBLUE] VPS GPU CẦN HỖ TRỢ", "[CLOUDBLUE] GPU VPS NEEDS HELP"),
                      "• " + L("Máy: ", "Machine: ") + str(pc.get("name") or "—") + (f" (№ {pc.get('code')})" if pc.get("code") else ""),
                      "• " + L("Việc: ", "Problem: ") + what,
                      "• " + L("Hệ điều hành: ", "OS: ") + str(x.get("os_name") or ""),
                      "• " + L("Tài khoản: ", "Account: ") + user,
                      "• " + L("Lượt thuê: #", "Rental: #") + (str(x.get("rental")) if x.get("rental") is not None else "—"),
                      "• " + L("Lúc: ", "Time: ") + datetime.datetime.now().strftime("%H:%M %d/%m/%Y")])


class VpsReportDlg(Dlg):
    """📋 Báo admin (21/11f): nội dung đã copy sẵn — bấm 1 kênh liên hệ của shop (admin cài trên web), dán Ctrl+V và gửi."""
    def __init__(self, app, x):
        super().__init__(app, "📋 " + L("Báo admin", "Report to the admin"), 560, 600)
        tk = app.tk; self.msg = vps_report_text(app, x)
        self._copy()
        fitwrap(self.label(self.body, L("✓ Đã copy nội dung dưới đây. Bấm 1 kênh để mở, dán (Ctrl+V) và gửi cho admin — shop xử lý ngay.",
                                        "✓ Copied. Open a channel, paste (Ctrl+V) and send it to the admin."), app.f_t, OK, wraplength=500)).pack(fill="x", padx=18, pady=(16, 8))
        box = tk.Frame(self.body, bg=SUNK, highlightthickness=1, highlightbackground=LINE, radius=14); box.pack(fill="x", padx=18)
        fitwrap(tk.Label(box, text=self.msg, font=(FONT, 10), fg=TXT, bg=SUNK, anchor="w", justify="left", wraplength=480)).pack(fill="x", padx=14, pady=12)
        d = SITE.get("d") or {}; n = 0
        row = tk.Frame(self.body, bg=BG); row.pack(fill="x", padx=18, pady=(12, 0))
        for k, t in (("linkDc", "🎮 Discord"), ("linkZl", "💬 Zalo"), ("linkTg", "✈ Telegram")):
            u = str(d.get(k) or "").strip()
            if not re.match(r"(?i)^https?://\S+$", u): continue
            app.btn(row, t, lambda u=u: webbrowser.open(u), padx=16, pady=8).pack(side="left", padx=(0 if n == 0 else 8, 0)); n += 1
        app.btn(row if n < 3 else self.body, "🌐 " + L("Mở website", "Open website"), lambda: webbrowser.open(WEB), "ghost", padx=14, pady=8).pack(side="left", padx=(8 if n else 0, 0))
        ft = self.foot
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=12)
        app.btn(bb, L("Đóng", "Close"), self.close, "soft").pack(side="left")
        app.btn(bb, "📋 " + L("Copy lại", "Copy again"), self._copy, "ghost").pack(side="right")

    def _copy(self):
        try: self.app.root.clipboard_clear(); self.app.root.clipboard_append(self.msg)
        except Exception: pass


def vps_sig(mine):
    """Dấu vân tay trạng thái các VPS (đổi thì vẽ lại thẻ)."""
    it = [x for x in ((mine or {}).get("items") or []) if isinstance(x, dict)]
    def code(x):                                                   # 22/11 · trạng thái đổi theo giờ (VD hết "Đang khởi động lại…" sau 3 phút) → vẽ lại
        try: return vps_state(x)[0]
        except Exception: return ""
    return json.dumps([[x.get("state"), x.get("rental"), x.get("until"), (x.get("pc") or {}).get("id"), (x.get("pc") or {}).get("online"),
                        bool((x.get("pc") or {}).get("job")), ((x.get("pc") or {}).get("job") or {}).get("state"),
                        ((x.get("pc") or {}).get("last_job") or {}).get("state"), x.get("left"), (x.get("pc") or {}).get("pow"), code(x)] for x in it],
                      default=str, sort_keys=True)


def vps_texts(prod):
    """(tên, mô tả, [cấu hình]) của sản phẩm VPS GPU — đúng chữ admin nhập trên web (tiếng Anh nếu có bản tiếng Anh)."""
    p = prod or {}; en = LANG != "vi"
    nm = str((p.get("name_en") if en and p.get("name_en") else p.get("name")) or "VPS GPU")
    ds = str((p.get("description_en") if en and p.get("description_en") else p.get("description")) or "").strip()
    ft = (p.get("features_en") if en and p.get("features_en") else p.get("features")) or []
    return nm, ds, [str(f).strip() for f in ft if str(f or "").strip()][:6]


def vps_icon(f):
    l = f.lower()
    if "ram" in l: return "🧠"
    if re.search(r"gtx|rtx|gpu|vga|radeon|quadro|card", l): return "🎮"
    if re.search(r"ssd|nvme|hdd|disk|ổ", l): return "💾"
    if re.search(r"xeon|core|ryzen|cpu|nhân|luồng|i[3579]-|\d{4} ?v\d", l): return "⚙"
    if re.search(r"mbps|gbps|mạng|wifi|lan|net", l): return "🌐"
    if re.search(r"win", l): return "🪟"
    return "✨"


def os_split(o):
    """{"name": "Windows 10 Pro 22H2"} → ("Windows 10 Pro", "22H2")."""
    n = str((o or {}).get("name") or (o or {}).get("id") or "").strip()
    return (n.rsplit(" ", 1)[0], n.rsplit(" ", 1)[1]) if " " in n else ("Windows", n)


class VpsBuyDlg(Dlg):
    """🖥 Trang VPS GPU (21/11e) — 1 cấu hình: thẻ cấu hình nổi bật · ① chọn Windows · ② chọn thời gian · mã giảm giá · chân trang tổng tiền + Mua ngay.
       Giá / gói ngày / tên / cấu hình / bản Windows đọc từ web (admin chỉnh trên web → app đổi theo khi mở trang); bấm mua → đọc lại giá mới nhất rồi mới hỏi."""
    VIDEO = "/video/vps-gpu.mp4"           # video hướng dẫn 3 cách điều khiển (app điện thoại · app máy tính · web)
    HERO = "#16306f"

    def __init__(self, app):
        super().__init__(app, "🖥 VPS GPU", 640, 780)
        self.days = None; self.os = None; self.shown = -1; self.mine = None
        self.loading(L("Đang tải bảng giá…", "Loading prices…"))
        self._fetch()

    def _fetch(self):
        def job():
            try: self.app.shop.site()                                          # 21/11f · trạng thái bảo trì VPS GPU luôn mới khi mở trang
            except Exception: pass
            try: qd_load(self.app)                                             # 11/12l · 🎄 giảm giá Noel (SQL v91)
            except Exception: pass
            try: mine = self.app.auth.rpc("pc_my_vps", {})
            except Exception: mine = None
            return vps_shop(self.app.auth, 0), self.app.shop.profile(), mine
        self.bg(job, self._loaded, lambda m: self.loading(m))

    def _arm(self):
        """21/11f · Có máy đang chờ / đang cài → 20 giây đọc lại 1 lần; trạng thái đổi thì chỉ vẽ lại phần thẻ (không mất lựa chọn đang chọn)."""
        busy = any(vps_state(x)[0] in ("wait", "inst") for x in ((self.mine or {}).get("items") or []) if isinstance(x, dict))
        if busy and self.alive and getattr(self, "_poll_job", None) is None:
            try: self._poll_job = self.body.after(20000, self._poll)
            except Exception: pass

    def _poll(self):
        self._poll_job = None
        if not self.alive: return
        def ok(mine):
            if vps_sig(mine) != vps_sig(self.mine):
                self.mine = mine; box = getattr(self, "cards_box", None)
                try:
                    if box is not None and box.winfo_exists():
                        for w in box.winfo_children(): w.destroy()
                        vps_cards(self.app, box, mine, more=False, prof=self.prof, mt_bar=False)
                except Exception: log("vps poll:", traceback.format_exc())
            self._arm()
        self.bg(lambda: self.app.auth.rpc("pc_my_vps", {}), ok, lambda m: self._arm())

    def _loaded(self, r):
        tk = self.app.tk; app = self.app
        (self.info, self.prod), self.prof, self.mine = r
        self.clear()
        hd = tk.Frame(self.body, bg=BG); hd.pack(fill="x", padx=18, pady=(10, 0))
        tk.Label(hd, text=L("Máy tính thật có card đồ hoạ rời — cả máy chỉ mình bạn dùng.", "A real PC with a dedicated GPU — the whole machine is yours."),
                 font=app.f_t, fg=DIM, bg=BG, anchor="w").pack(side="left")
        app.btn(hd, "🎬 " + L("Video hướng dẫn", "Video guide"), lambda: webbrowser.open(WEB + self.VIDEO), tint=SKY, padx=11, pady=4,
                font=(FONT, 9, "bold")).pack(side="right")
        self.mt = pc_maint_msg(self.prof)                                     # 21/11f · bảo trì riêng VPS GPU (admin vẫn mua / vào được để thử)
        if self.mt: vps_maint_bar(app, self.body, self.mt).pack(fill="x", padx=18, pady=(10, 0))
        vmp = getattr(app, "vm_pcs", set())
        n_mine = len([x for x in ((self.mine or {}).get("items") or []) if isinstance(x, dict) and x.get("state") in ("active", "waiting")
                      and str((x.get("pc") or {}).get("id") or "") not in vmp])
        if n_mine:                                                      # 21.11k: trang này chỉ để MUA — quản lý / điều khiển ở Máy của tôi (như Cloud Phone)
            mb_ = tk.Frame(self.body, bg=CARD, highlightthickness=1, highlightbackground=_mix("#7cbcff", CARD, .5), radius=14); mb_.pack(fill="x", padx=18, pady=(12, 0))
            tk.Label(mb_, text=L(f"🖥 Bạn đang có {n_mine} VPS GPU — điều khiển, gia hạn, cài lại, huỷ máy ở Máy của tôi.",
                                 f"🖥 You have {n_mine} GPU VPS — control, renew, reinstall or cancel them in My machines."),
                     font=app.f_s, fg=TXT, bg=CARD, anchor="w", justify="left", wraplength=400).pack(side="left", fill="x", expand=True, padx=14, pady=10)
            app.btn(mb_, L("Máy của tôi  ›", "My machines  ›"), self.close, tint=SKY, padx=12, pady=5, font=(FONT, 9, "bold")).pack(side="right", padx=12)
        pl, os_ = vps_plans(self.prod), [o for o in (self.info or {}).get("os") or [] if o.get("id")]
        if not (self.info or {}).get("on") or not self.prod or not pl or not os_:
            c = tk.Frame(self.body, bg=CARD, highlightthickness=1, highlightbackground=LINE); c.pack(fill="x", padx=18, pady=16)
            tk.Label(c, text="🖥 " + L("VPS GPU tạm chưa mở bán", "GPU VPS isn't on sale right now"), font=app.f_h2, fg=TXT, bg=CARD, anchor="w").pack(fill="x", padx=18, pady=(16, 2))
            tk.Label(c, text=L("Shop đang chuẩn bị máy — quay lại sau ít phút, hoặc xem trên web.", "Please check back soon, or visit the website."),
                     font=app.f_t, fg=DIM, bg=CARD, anchor="w").pack(fill="x", padx=18, pady=(0, 16))
            return
        self.pl, self.oss = pl, os_
        if self.days not in [d for d, _ in pl]: self.days = next((d for d, _ in pl if d == 30), pl[0][0])
        if self.os not in [o["id"] for o in os_]: self.os = next((o["id"] for o in os_ if o.get("fast")), os_[0]["id"])
        mx = int(num((self.info or {}).get("reinstall_max", 2))); ready = bool((self.info or {}).get("ready"))
        nm, ds, ft = vps_texts(self.prod)

        # ---- thẻ cấu hình (1 cấu hình duy nhất → to, nổi bật)
        hb = self.HERO; edge = _mix("#7cbcff", hb, .55)
        hero = tk.Frame(self.body, bg=hb, highlightthickness=2, highlightbackground=edge, radius=22); hero.pack(fill="x", padx=18, pady=(14, 4))
        top = tk.Frame(hero, bg=hb); top.pack(fill="x", padx=20, pady=(18, 6))
        tk.Label(top, text="🖥", font=("Segoe UI Emoji", 30), bg=hb, fg=D_TXT).pack(side="left", padx=(0, 14))
        tk.Label(top, text=("⚡ " + L("Có máy sẵn", "In stock")) if ready else ("⏳ " + L("Đặt trước", "Pre-order")), font=(FONT, 9, "bold"),
                 tint=D_OK if ready else D_WARN, fg=D_OK if ready else D_WARN, padx=10, pady=3).pack(side="right", anchor="n", padx=(8, 0))
        mid = tk.Frame(top, bg=hb); mid.pack(side="left", fill="x", expand=True)
        fitwrap(tk.Label(mid, text=nm, font=(FONT, 19, "bold"), fg="#ffffff", bg=hb, anchor="w", justify="left")).pack(fill="x")
        fitwrap(tk.Label(mid, text=L("Máy PC thật · 1 cấu hình · tự giao + tự cài Windows", "Real PC · one configuration · auto delivery + Windows setup"),
                         font=app.f_s, fg="#cbdcff", bg=hb, anchor="w", justify="left")).pack(fill="x")
        if ft:
            chips = tk.Frame(hero, bg=hb); chips.pack(fill="x", padx=20, pady=(4, 0))
            row = None
            for i, f in enumerate(ft):
                if i % 3 == 0: row = tk.Frame(chips, bg=hb); row.pack(fill="x", anchor="w")
                tk.Label(row, text=vps_icon(f) + "  " + f, font=(FONT, 10, "bold"), bg=_mix("#ffffff", hb, .13), fg="#ffffff", padx=11, pady=5,
                         pill=True).pack(side="left", padx=(0, 7), pady=4)
        if ds: fitwrap(tk.Label(hero, text=ds, font=app.f_s, fg="#d2e2ff", bg=hb, anchor="w", justify="left", wraplength=540)).pack(fill="x", padx=20, pady=(6, 0))
        xk = self._xs_key(); xp = xs_pct(xk); xbadge = qd_badge(xk) if xp else ""
        best = min(pl, key=lambda p: p[1] / p[0])
        pr = tk.Frame(hero, bg=hb); pr.pack(fill="x", padx=20, pady=(10, 18))
        tk.Label(pr, text=L("chỉ từ", "from"), font=app.f_s, fg="#cbdcff", bg=hb).pack(side="left", anchor="s", pady=(0, 4))
        tk.Label(pr, text=vnd(xs_low(ctv(self.prof, best[1]) / best[0], xk)) + L(" / ngày", " / day"), font=(FONT, 20, "bold"), fg="#ffffff", bg=hb).pack(side="left", padx=(8, 0))
        if xbadge:
            tk.Label(pr, text=xbadge, font=(FONT, 9, "bold"), tint=D_OK, fg=D_OK, padx=10, pady=3).pack(side="left", padx=(10, 0), anchor="s", pady=(0, 3))

        # ---- quyền lợi
        bn = tk.Frame(self.body, bg=CARD, highlightthickness=1, highlightbackground=LINE, radius=18); bn.pack(fill="x", padx=18, pady=(10, 0))
        for i, (ic, t1, t2) in enumerate((
                ("⚡", L("Tự giao + cài Windows", "Auto delivery + setup"), L("Không cần nhắn shop", "No need to message the shop")),
                ("🎮", L("Chuột + phím thật", "Real mouse + keyboard"), L("Web · app điện thoại · app máy tính", "Web · phone app · PC app")),
                ("🔁", L("Đổi / cài lại Windows", "Switch / reinstall Windows"), f"{mx} " + L("lần mỗi lượt thuê", "times per rental")),
                ("🔒", L("Máy riêng của bạn", "Your own machine"), L("Trả máy là xoá sạch dữ liệu", "Wiped clean when returned")))):
            bn.grid_columnconfigure(i % 2, weight=1, uniform="bn")
            cell = tk.Frame(bn, bg=CARD); cell.grid(row=i // 2, column=i % 2, sticky="ew", padx=14, pady=(12 if i < 2 else 4, 12 if i >= 2 else 4))
            tk.Label(cell, text=ic, font=("Segoe UI Emoji", 16), bg=CARD, fg=TXT).pack(side="left", padx=(0, 10))
            tx = tk.Frame(cell, bg=CARD); tx.pack(side="left", fill="x", expand=True)
            tk.Label(tx, text=t1, font=(FONT, 10, "bold"), fg=TXT, bg=CARD, anchor="w").pack(fill="x")
            tk.Label(tx, text=t2, font=app.f_s, fg=DIM, bg=CARD, anchor="w").pack(fill="x")

        # ---- ① Windows
        any_lin = any(o.get("linux") is True or vps_lin(o.get("id")) for o in os_)
        f = self.section("①  " + (L("Chọn hệ điều hành", "Choose the OS") if any_lin else L("Chọn Windows", "Choose Windows")), L(f"đổi được {mx} lần trong lượt thuê", f"switchable {mx}× per rental"))
        self.tiles = []
        grid = tk.Frame(f, bg=BG); grid.pack(fill="x", pady=(4, 0))
        for i, o in enumerate(os_):
            grid.grid_columnconfigure(i, weight=1, uniform="os")
            k0, k1 = os_split(o)
            t = tk.Frame(grid, bg=CARD, highlightthickness=1, highlightbackground=LINE, cursor="hand2", height=tk.px(92))
            t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0), pady=2); t.grid_propagate(False); t.pack_propagate(False)
            inner = tk.Frame(t, bg=CARD); inner.place(relx=.5, rely=.5, anchor="center")
            a1 = tk.Label(inner, text=k0, font=(FONT, 9, "bold"), bg=CARD, fg=DIM)
            a2 = tk.Label(inner, text=k1, font=(FONT, 21, "bold"), bg=CARD, fg=TXT)
            rdy = o.get("ready") if isinstance(o.get("ready"), bool) else ready                   # SQL v50: có máy trống cài được ĐÚNG bản này
            a3 = tk.Label(inner, text=("⚡ " + L("Giao ngay", "Instant")) if o.get("fast") else ("⏳ " + ((L("Cài ~45 phút", "~45 min setup") if vps_lin(o.get("id")) else L("Cài ~20 phút", "~20 min setup")) if rdy else L("Chờ máy", "Waiting"))),
                          font=(FONT, 8, "bold"), bg=CARD, fg=OK if o.get("fast") else WARN)
            for w in (a1, a2, a3): w.pack()
            for w in (t, inner, a1, a2, a3): w.bind("<Button-1>", lambda _e, v=o["id"]: (setattr(self, "os", v), self.upd()))
            self.tiles.append((o, t, inner, a1, a2, a3))
        self.os_hint = fitwrap(self.label(f, "", app.f_s, OK, wraplength=560)); self.os_hint.pack(fill="x", pady=(6, 0))

        # ---- ② thời gian thuê
        f = self.section("②  " + L("Chọn thời gian thuê", "Choose rental time"), L("hết hạn gia hạn ngay trong app", "renew anytime in the app"))
        base = xs_apply(ctv(self.prof, pl[0][1]), xk) / pl[0][0]       # giá / ngày của gói ngắn nhất
        self.rows = []
        for d, price in pl:
            px = xs_apply(ctv(self.prof, price), xk)
            pd = px / d
            r = tk.Frame(f, bg=CARD, highlightthickness=1, highlightbackground=LINE, cursor="hand2", radius=16); r.pack(fill="x", pady=(4, 4))
            chk = tk.Label(r, text="○", font=(FONT, 14, "bold"), bg=CARD, fg=DIM); chk.pack(side="left", padx=(14, 6), pady=10)
            mid = tk.Frame(r, bg=CARD); mid.pack(side="left", fill="x", expand=True, pady=8)
            l1 = tk.Label(mid, text=f"{d} " + L("ngày", "days"), font=(FONT, 12, "bold"), fg=TXT, bg=CARD, anchor="w"); l1.pack(fill="x")
            l2 = tk.Label(mid, text=vnd(pd) + L(" / ngày", " / day"), font=app.f_s, fg=DIM, bg=CARD, anchor="w"); l2.pack(fill="x")
            rt = tk.Frame(r, bg=CARD); rt.pack(side="right", padx=(8, 16), pady=8)
            l3 = tk.Label(rt, text=vnd(px), font=(FONT, 13, "bold"), fg=SKY, bg=CARD, anchor="e"); l3.pack(anchor="e")
            ws = [r, chk, mid, l1, l2, rt, l3]                          # tô lại nền khi chọn (nhãn % giữ màu riêng)
            hit = list(ws)
            save = round((1 - pd / base) * 100) if base > 0 else 0
            if save >= 1:
                sv = tk.Label(rt, text=f"−{save}%" + L(" / ngày", " / day"), font=(FONT, 8, "bold"), tint=MONEY, padx=8, pady=1); sv.pack(anchor="e", pady=(2, 0)); hit.append(sv)
            for w in hit: w.bind("<Button-1>", lambda _e, v=d: (setattr(self, "days", v), self.upd()))
            self.rows.append((d, r, chk, ws))

        # ---- 🏷️ mã giảm giá (kiểm theo đúng đơn đang chọn, như web)
        f = self.section(L("Mã giảm giá", "Discount code"))
        self.promo = PromoBox(self, f, "vps_new", lambda: {"p_product": self.prod.get("id"), "p_days": self.days, "p_qty": 1} if self.prod else None, self.upd)
        self.promo.frame.pack(fill="x")
        fitwrap(self.label(self.body, L("Giá theo bảng giá shop (giảm CTV tự áp dụng). Hạn thuê tính từ lúc giao máy.",
                                        "Prices follow the shop's price list (reseller discount applied). Time starts when the machine is assigned."),
                           app.f_s, DIM, wraplength=580)).pack(fill="x", padx=18, pady=(10, 16))

        # ---- chân trang: tổng tiền + Mua ngay
        ft_ = self.foot
        top = tk.Frame(ft_, bg=CARD); top.pack(fill="x", padx=16, pady=(10, 0))
        left = tk.Frame(top, bg=CARD); left.pack(side="left", fill="x", expand=True)
        self.sum_l = self.label(left, "", app.f_s, DIM); self.sum_l.pack(fill="x")
        self.tot_l = self.label(left, "", (FONT, 17, "bold"), MONEY); self.tot_l.pack(fill="x")
        self.calc_l = self.label(left, "", app.f_s, DIM); self.calc_l.pack(fill="x")
        self.go = app.btn(top, L("Mua ngay", "Buy now"), self.buy, padx=20, pady=10); self.go.pack(side="right", padx=(10, 0))
        self._ar_var = tk.BooleanVar(value=False)
        def _chk_ar_pc():
            if self._ar_var.get() and num(self.prof.get("balance")) <= 0:
                self._ar_var.set(False); self.err.config(text=L("Cần nạp tiền sẵn vào ví để bật Tự động gia hạn.", "Top up wallet first to enable Auto-renew."), fg=BAD)
        tk.Checkbutton(ft_, text="🔄 " + L("Tự động gia hạn (cần nạp tiền sẵn trong ví)", "Auto-renew (requires wallet balance)"), variable=self._ar_var, command=_chk_ar_pc, bg=CARD, fg=TXT, selectcolor=BG, activebackground=CARD, activeforeground=TXT, font=app.f_s).pack(anchor="w", padx=16, pady=(4, 0))
        self.err = fitwrap(self.label(ft_, "", app.f_s, BAD, wraplength=580)); self.err.pack(fill="x", padx=16, pady=(2, 10))
        self.upd()

    def _xs_key(self, prod=None):
        p = prod if prod is not None else getattr(self, "prod", None)
        if not isinstance(p, dict) or p.get("cat") == "clone": return "clone"
        return "prod:" + str(p.get("id") or "")

    def price_raw(self): return ctv(getattr(self, "prof", None) or {}, next((pr for d, pr in self.pl if d == self.days), 0))
    def price(self): return xs_apply(self.price_raw(), self._xs_key())

    def upd(self):
        if not self.alive or not hasattr(self, "rows"): return
        ready = bool((self.info or {}).get("ready"))
        for o, t, inner, a1, a2, a3 in self.tiles:
            on = o["id"] == self.os; bg = SEL_A if on else CARD
            t.config(bg=bg, highlightthickness=2 if on else 1, highlightbackground=SEL_RING if on else LINE)
            for w in (inner, a1, a2, a3): w.config(bg=bg)
            a1.config(text=("✓ " if on else "") + os_split(o)[0], fg=SEL_SUB if on else DIM); a2.config(fg=SEL_FG if on else TXT)
        for d, r, chk, ws in self.rows:
            on = d == self.days; bg = SEL_B if on else CARD
            r.config(highlightthickness=2 if on else 1, highlightbackground=SEL_RING if on else LINE)
            for w in ws:
                try: w.config(bg=bg)
                except Exception: pass
            chk.config(text="✓" if on else "○", fg=SEL_RING if on else DIM)
        o = next((x for x in self.oss if x["id"] == self.os), {})
        rdy = o.get("ready") if isinstance(o.get("ready"), bool) else ready
        lin = vps_lin(o.get("id"))
        self.os_hint.config(text=(L("⚡ Có máy sẵn bản này — thanh toán xong vào điều khiển được ngay.", "⚡ A machine with this version is ready — use it right after payment.") if o.get("fast")
                            else L("⏳ Máy tự cài bản này cho bạn khoảng 30–60 phút (hạn thuê được cộng thêm 60 phút).", "⏳ Installed for you in ~30–60 min (60 min added to your time).") if rdy and lin
                            else L("⏳ Máy tự cài bản này cho bạn khoảng 20 phút (hạn thuê được cộng thêm 30 phút).", "⏳ Installed for you in ~20 min (30 min added to your time).") if rdy
                            else L("⏳ Shop đang chuẩn bị máy — có máy là tự giao + cài, không cần nhắn shop.", "⏳ Preparing a machine — delivered automatically."))
                            + ("\n" + L(*VPS_LIN_NOTE) if lin else ""),
                            fg=OK if o.get("fast") else WARN)
        self.promo.order_changed()
        raw = self.price_raw(); t0 = self.price(); t = self.promo.price(t0); bal = num(self.prof.get("balance")); self.shown = t
        xp = xs_pct(self._xs_key())
        nm = vps_texts(self.prod)[0]
        self.sum_l.config(text=f"{nm} · {os_split(o)[1]} · {self.days} " + L("ngày", "days"))
        self.tot_l.config(text=vnd(t))
        self.calc_l.config(text=L("Số dư: ", "Balance: ") + vnd(bal)
                           + (L(f"  ·  🎄 Noel −{xp}%", f"  ·  🎄 Xmas −{xp}%") if xp and t0 < raw else "")
                           + (f"  ·  🏷️ −{vnd(t0 - t)}" if t < t0 else "")
                           + (f"  ·  CTV −{int(num(self.prof.get('ctv_discount')))}%" if is_ctv(self.prof) else ""))
        self.err.config(text="" if t <= bal else L("Số dư không đủ — cần nạp thêm ", "Not enough balance — top up ") + vnd(t - bal) + ".", fg=BAD)
        self.go.config(text=L("Mua ngay", "Buy now") if t <= bal else L("Nạp tiền", "Top up"), state="normal")
        if getattr(self, "mt", ""):                                           # 21/11f · đang bảo trì → tạm không mua mới
            self.go.config(text="🛠 " + L("Đang bảo trì", "Maintenance"), state="disabled"); self.err.config(text=self.mt, fg=WARN)

    def buy(self):
        if getattr(self, "mt", ""): self.upd(); return
        def go():
            self.go.config(state="disabled", text=L("Đang kiểm giá…", "Checking price…"))
            def job():
                try: qd_load(self.app)
                except Exception: pass
                return vps_shop(self.app.auth, 0), self.app.shop.profile()
            self.bg(job, self._confirm, self._fail)
        self.promo.ensure(go, self.err)

    def _confirm(self, r):
        import tkinter.messagebox as mb
        (info, prod), prof = r
        pl = vps_plans(prod); price = next((pr for d, pr in pl if d == self.days), None)
        o = next((x for x in (info or {}).get("os") or [] if x.get("id") == self.os), None)
        if not (info or {}).get("on") or not prod or price is None or not o:
            mb.showinfo("CloudBlue", L("Bảng giá vừa được shop cập nhật — xem lại rồi bấm mua.", "The price list just changed — please review."), parent=self.win)
            return self._loaded(((info, prod), prof, self.mine))
        xk = self._xs_key(prod); xp = xs_pct(xk)
        raw = ctv(prof, price); t0 = xs_apply(raw, xk); t = self.promo.price(t0); bal = num(prof.get("balance"))
        if abs(t - self.shown) > 0.5:
            mb.showinfo("CloudBlue", L("Giá vừa được shop cập nhật: ", "Price updated: ") + vnd(t) + L(" — xem lại rồi bấm mua.", " — please review."), parent=self.win)
            return self._loaded(((info, prod), prof, self.mine))
        self.info, self.prod, self.prof = info, prod, prof
        if t > bal: self.upd(); self.close(); self.app.open_topup(t - bal); return
        code = self.promo.send(); k0, k1 = os_split(o); nm = vps_texts(prod)[0]
        if not mb.askyesno(L("Mua VPS GPU", "Buy GPU VPS"), f"{nm}\n{k0} {k1} · {self.days} " + L("ngày", "days") + "\n"
                           + (f"🎄 {L(f'Noel giảm {xp}%', f'Xmas {xp}% off')}  −{vnd(raw - t0)}\n" if xp and t0 < raw else "")
                           + (f"🏷️ {code}  −{vnd(t0 - t)}\n" if code else "") + L("Trừ ", "Charge ") + vnd(t) + L(" từ số dư?", " from your balance?"), parent=self.win):
            return self.upd()
        self.go.config(state="disabled", text=L("Đang xử lý…", "Working…"))
        args = {"p_product": prod["id"], "p_days": self.days, "p_os": self.os}
        if code: args["p_promo"] = code
        ar_on = bool(getattr(self, "_ar_var", None) and self._ar_var.get())
        def done(res):
            res = res or {}
            if ar_on:
                try: self.app.auth.rpc("auto_renew_set", {"p_kind": "pc", "p_target": str(res.get("pc") or "__latest__"), "p_enabled": True, "p_days": self.days})
                except Exception: pass
            VPS["t"] = 0; self.app.refresh()
            if res.get("state") == "active":
                msg = ((L(f"Đã giao máy {res.get('name')} — máy đang tự cài Linux CachyOS (30–60 phút). Theo dõi ở mục VPS GPU của bạn.", "Machine assigned — installing Linux CachyOS (30–60 min).")
                        if vps_lin(self.os) else L(f"Đã giao máy {res.get('name')} — máy đang tự cài Windows (~20 phút). Theo dõi ở mục VPS GPU của bạn.", "Machine assigned — installing Windows (~20 min)."))
                       if res.get("reinstall") else L(f"Đã giao máy {res.get('name')} — bấm ▶ Điều khiển ở mục VPS GPU của bạn.", "Your machine is ready — click ▶ Control."))
            else: msg = L("Đã nhận đơn — shop đang chuẩn bị máy. Có máy là tự giao + cài Windows, không cần nhắn shop.", "Order received — delivered automatically.")
            mb.showinfo("CloudBlue", msg, parent=self.app.root)
            if self.alive: self.loading(L("Đang tải…", "Loading…")); self._fetch()
        self.bg(lambda: self.app.auth.rpc("pc_buy", args), done, self._fail)

    def _fail(self, m):
        if self.promo.fail(m): self.upd(); return
        self.upd(); self.err.config(text=vps_err(m), fg=BAD)


class VpsReDlg(Dlg):
    """Cài lại / đổi hệ điều hành (chỉ xoá phần hệ thống: ổ C: / Linux) — giới hạn số lần mỗi lượt thuê.
       22.11f · SQL v50 trả "can" (máy đổi được sang bản nào); máy chủ cũ (không có "can") → ẩn bản Linux."""
    def __init__(self, app, item, os_list, mx):
        pc = item.get("pc") or {}
        can = pc.get("can") if isinstance(pc.get("can"), list) else None
        os_list = ([o for o in os_list if o.get("id") in can or o.get("id") == item.get("os")] if can is not None
                   else [o for o in os_list if not vps_lin(o.get("id"))])
        self.os_all = os_list
        any_lin = any(vps_lin(o.get("id")) for o in os_list) or vps_lin(pc.get("os"))
        super().__init__(app, (L("Cài lại / đổi hệ điều hành", "Reinstall / switch the OS") if any_lin else L("Cài lại / đổi Windows", "Reinstall / switch Windows")) + " · " + str(pc.get("name") or ""), 540, 560)
        self.it, self.pc = item, pc; self.os = item.get("os") if any(o.get("id") == item.get("os") for o in os_list) else (os_list[0]["id"] if os_list else None)
        tk = app.tk
        self.label(self.body, L(f"Còn {int(num(item.get('left')))}/{mx} lượt trong lượt thuê này.", f"{int(num(item.get('left')))}/{mx} reinstalls left."), self.app.f_t, DIM).pack(fill="x", padx=18, pady=(16, 0))
        f = self.section(L("Cài bản", "Install") if any_lin else L("Cài bản Windows", "Install Windows"))
        self.ch = Chips(app, f, [(o["id"], (o.get("name") or o["id"]) + (L("\n(đang dùng)", "\n(current)") if o["id"] == item.get("os") else "")) for o in os_list],
                        lambda: self.os, lambda v: (setattr(self, "os", v), self.warn_upd()), lambda: self.ch.paint(), wrap=2)
        self.ch.frame.pack(fill="x")
        self.warn = self.label(self.body, "", self.app.f_s, WARN, wraplength=490); self.warn.pack(fill="x", padx=18, pady=(12, 0)); self.warn_upd()
        ft = self.foot
        self.err = self.label(ft, "", self.app.f_s, BAD, wraplength=500); self.err.pack(fill="x", padx=16, pady=(10, 0))
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        app.btn(bb, L("Huỷ", "Cancel"), self.close, "soft").pack(side="left")
        self.go = app.btn(bb, L("Cài lại ngay", "Reinstall now"), self.run); self.go.pack(side="right")

    def warn_upd(self):
        """Lời cảnh báo theo bản đang chọn: xoá phần nào, cài bao lâu, lưu ý Linux."""
        try:
            cur_lin = vps_lin(self.pc.get("os")); sysx = L("phần hệ điều hành Linux", "the Linux system") if cur_lin else L("ổ C: (Windows)", "drive C: (Windows)")
            t = L(f"⚠️ Chỉ xoá {sysx} — ổ khác giữ nguyên. Máy khởi động lại và cài trong {vps_inst_time(self.os)}. Dữ liệu đã xoá không lấy lại được.",
                  f"⚠️ Only {sysx} is erased — other drives are kept. Takes {vps_inst_time(self.os)}.")
            self.warn.config(text=t + ("\n" + L(*VPS_LIN_NOTE) if vps_lin(self.os) else ""))
        except Exception: pass

    def run(self):
        import tkinter.messagebox as mb
        if not self.os: return
        nm = vps_os_name(self.os, self.os_all); cl = vps_lin(self.pc.get("os"))
        if not mb.askyesno(L("Cài lại", "Reinstall"), L(f"Cài lại máy {self.pc.get('name')} sang {nm}?\n\n{'Phần hệ điều hành Linux' if cl else 'Ổ C:'} bị xoá, không lấy lại được.",
                                                        f"Reinstall {self.pc.get('name')} with {nm}?\n\n{'The Linux system' if cl else 'Drive C:'} is erased."), parent=self.win): return
        self.go.config(state="disabled")
        def done(r):
            self.close(); self.app.refresh()
            mb.showinfo("CloudBlue", L(f"Đã gửi lệnh cài lại — còn {int(num((r or {}).get('left')))} lượt.", "Reinstall started."), parent=self.app.root)
        def fail(m): self.err.config(text=vps_err(m)); self.go.config(state="normal")
        self.bg(lambda: self.app.auth.rpc("pc_my_reinstall", {"p_pc": self.pc.get("id"), "p_os": self.os}), done, fail)


class VpsCancelDlg(Dlg):
    """21.11k · 🗑 Khách tự huỷ VPS GPU (SQL v45 pc_my_cancel): máy gỡ khỏi tài khoản ngay → shop thu hồi, xoá sạch mọi ổ, về kho — KHÔNG hoàn tiền.
       Nút Huỷ chỉ bấm được sau khi tick "Tôi hiểu" (khỏi bấm nhầm)."""
    def __init__(self, app, item):
        pc = item.get("pc") or {}
        super().__init__(app, L("Huỷ máy", "Cancel machine") + " · " + str(pc.get("name") or ""), 540, 460)
        self.it, self.pc = item, pc; tk = app.tk
        rest = fmt_left(item["until"]) if item.get("until") and left_secs(item["until"]) > 0 else ""
        box = tk.Frame(self.body, bg=_mix(BAD, CARD, .12), highlightthickness=1, highlightbackground=_mix(BAD, CARD, .5), radius=14)
        box.pack(fill="x", padx=18, pady=(18, 0))
        for t, f, col in ((L("⚠️ Máy bị GỠ KHỎI TÀI KHOẢN của bạn ngay.", "⚠️ The machine is REMOVED from your account right away."), (FONT, 11, "bold"), TXT),
                          (L("Shop thu hồi máy và XOÁ SẠCH toàn bộ dữ liệu (mọi ổ đĩa) để giao khách khác.", "The shop takes it back and ERASES all data (every drive)."), app.f_t, TXT),
                          ("💸 " + L("KHÔNG hoàn tiền", "NO refund") + (L(f" phần thời gian còn lại ({rest})", f" for the remaining time ({rest})") if rest else "")
                           + L(". Không hoàn tác được.", ". This cannot be undone."), (FONT, 10, "bold"), "#ffb3be")):
            fitwrap(tk.Label(box, text=t, font=f, fg=col, bg=_mix(BAD, CARD, .12), anchor="w", justify="left", wraplength=470)).pack(fill="x", padx=14, pady=(8, 0))
        tk.Frame(box, bg=_mix(BAD, CARD, .12), height=10).pack(fill="x")
        self.ok = tk.BooleanVar(value=False)
        tk.Checkbutton(self.body, text="  " + L("Tôi hiểu: mất hết dữ liệu, không hoàn tiền", "I understand: all data is erased, no refund"), variable=self.ok,
                       command=self._arm, font=(FONT, 10, "bold"), fg=TXT, bg=BG, activebackground=BG, activeforeground=TXT, selectcolor=CARD,
                       anchor="w").pack(fill="x", padx=18, pady=(14, 0))
        ft = self.foot
        self.err = self.label(ft, "", self.app.f_s, BAD, wraplength=500); self.err.pack(fill="x", padx=16, pady=(10, 0))
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        app.btn(bb, L("Giữ máy", "Keep it"), self.close, "soft").pack(side="left")
        self.go = app.btn(bb, "🗑 " + L("Huỷ máy", "Cancel machine"), self.run, tint=BAD); self.go.pack(side="right")
        self._arm()

    def _arm(self):
        try: self.go.config(state="normal" if self.ok.get() else "disabled")
        except Exception: pass

    def run(self):
        if not self.ok.get(): return
        self.go.config(state="disabled"); pid = str(self.pc.get("id") or "")
        def done(r):
            try:                                                   # máy đang mở ở ô bên phải → đóng ô đó
                d = getattr(self.app, "dockp", None)
                if d:
                    for q in [q for q in d.live() if q.pid == pid]: d.close_one(q) if hasattr(d, "close_one") else None
            except Exception: log("cancel dock:", traceback.format_exc())
            self.close(); self.app.refresh()
            import tkinter.messagebox as mb
            mb.showinfo("CloudBlue", L("Đã huỷ máy — máy đang được xoá sạch và trả về shop.", "Machine cancelled — it is being wiped and returned to the shop."), parent=self.app.root)
        def fail(m): self.err.config(text=vps_err(m)); self._arm()
        self.bg(lambda: self.app.auth.rpc("pc_my_cancel", {"p_pc": pid}), done, fail)


class VpsPowerDlg(Dlg):
    """22/11 · ⏻ Nguồn máy (SQL v48 pc_my_power) — như web: 🔁 Khởi động lại (máy tự bật lại sau 1–3 phút)
       · ⏻ Tắt máy (tắt HẲN — shop bật nguồn lại giúp, shop được báo ngay; nút Tắt chỉ bấm được sau khi tick "Tôi hiểu"). Máy phải đang bật."""
    def __init__(self, app, item):
        pc = item.get("pc") or {}
        super().__init__(app, L("Nguồn máy", "Power") + " · " + str(pc.get("name") or ""), 540, 560)
        self.it, self.pc = item, pc; tk = app.tk

        def box(col, mix, title, text):
            bg = _mix(col, CARD, mix)
            f = tk.Frame(self.body, bg=bg, highlightthickness=1, highlightbackground=_mix(col, CARD, .5), radius=14)
            tk.Label(f, text=title, font=(FONT, 12, "bold"), fg=TXT, bg=bg, anchor="w").pack(fill="x", padx=14, pady=(12, 0))
            fitwrap(tk.Label(f, text=text, font=app.f_t, fg=TXT, bg=bg, anchor="w", justify="left", wraplength=470)).pack(fill="x", padx=14, pady=(4, 0))
            return f, bg

        rb, _ = box(SKY, .10, "🔁 " + L("Khởi động lại", "Restart"),
                    L("Máy tắt rồi TỰ BẬT LẠI — thường 1–3 phút là dùng tiếp được. Chương trình đang mở bị đóng, dữ liệu đã lưu giữ nguyên.",
                      "The machine turns off and BACK ON by itself — usually ready again in 1–3 minutes. Open programs are closed; saved data is kept."))
        rb.pack(fill="x", padx=18, pady=(18, 0))
        self.go_rb = app.btn(rb, "🔁 " + L("Khởi động lại ngay", "Restart now"), lambda: self.run("reboot"), padx=16, pady=8)
        self.go_rb.pack(anchor="w", padx=14, pady=(10, 14))
        sd, sbg = box(BAD, .12, "⏻ " + L("Tắt máy", "Shut down"),
                      L("Máy TẮT HẲN, không tự bật lại. Muốn dùng lại phải nhắn shop bật nguồn giúp — thời gian thuê vẫn tính.",
                        "The machine STAYS OFF — it does not turn back on by itself. To use it again, ask the shop to power it on. Rental time keeps counting."))
        sd.pack(fill="x", padx=18, pady=(12, 0))
        self.ok = tk.BooleanVar(value=False)
        tk.Checkbutton(sd, text="  " + L("Tôi hiểu: máy tắt hẳn, cần nhắn shop bật lại", "I understand: it stays off until the shop powers it on"), variable=self.ok,
                       command=self._arm, font=(FONT, 10, "bold"), fg=TXT, bg=sbg, activebackground=sbg, activeforeground=TXT, selectcolor=CARD,
                       anchor="w").pack(fill="x", padx=14, pady=(10, 0))
        self.go_sd = app.btn(sd, "⏻ " + L("Tắt máy", "Shut down"), lambda: self.run("shutdown"), tint=BAD, padx=16, pady=8)
        self.go_sd.pack(anchor="w", padx=14, pady=(8, 14))
        ft = self.foot
        self.err = self.label(ft, "", self.app.f_s, BAD, wraplength=500); self.err.pack(fill="x", padx=16, pady=(10, 0))
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        app.btn(bb, L("Đóng", "Close"), self.close, "soft").pack(side="left")
        self._arm()

    def _arm(self):
        try: self.go_sd.config(state="normal" if self.ok.get() else "disabled")
        except Exception: pass

    def run(self, cmd):
        if cmd not in ("reboot", "shutdown") or (cmd == "shutdown" and not self.ok.get()): return
        pid = str(self.pc.get("id") or "")
        if not pid: return
        for b in (self.go_rb, self.go_sd):
            try: b.config(state="disabled")
            except Exception: pass
        def done(r):
            r = r if isinstance(r, dict) else {}
            if cmd == "shutdown":
                try:                                               # máy đang mở ở ô bên phải → đóng ô đó (máy tắt hẳn)
                    d = getattr(self.app, "dockp", None)
                    if d:
                        for q in [q for q in d.live() if q.pid == pid]: d.close_one(q) if hasattr(d, "close_one") else None
                except Exception: log("power dock:", traceback.format_exc())
            self.close(); self.app.refresh()
            import tkinter.messagebox as mb
            mb.showinfo("CloudBlue", L("Máy đang có lệnh chờ nhận — đợi chút là chạy.", "A command is already on its way — it runs in a moment.") if r.get("dup")
                        else L("Đã gửi lệnh khởi động lại — máy lên lại sau khoảng 1–3 phút.", "Restart sent — the machine is back in about 1–3 minutes.") if cmd == "reboot"
                        else L("Đã gửi lệnh tắt máy — máy tắt sau khoảng 10 giây. Cần dùng lại thì nhắn shop bật nguồn.",
                               "Shutdown sent — it turns off in about 10 seconds. Ask the shop to power it back on."), parent=self.app.root)
        def fail(m):
            self.err.config(text=vps_err(m))
            try: self.go_rb.config(state="normal")
            except Exception: pass
            self._arm()
        self.bg(lambda: self.app.auth.rpc("pc_my_power", {"p_pc": pid, "p_cmd": cmd}), done, fail)


class VpsRenewDlg(Dlg):
    """Gia hạn VPS GPU: giá theo gói ngày của sản phẩm (như mua mới)."""
    def __init__(self, app, item):
        pc = item.get("pc") or {}
        super().__init__(app, L("Gia hạn ", "Renew ") + str(pc.get("name") or "VPS GPU"), 540, 520)
        self.it, self.pc, self.days = item, pc, None
        self.loading(L("Đang tải bảng giá…", "Loading prices…"))
        self.bg(lambda: (vps_shop(app.auth, 0), app.shop.profile()), self._loaded, lambda m: self.loading(m))

    def _loaded(self, r):
        tk = self.app.tk; (self.info, self.prod), self.prof = r; self.clear()
        self.pl = vps_plans(self.prod)
        if not self.pl: self.loading(L("Chưa có bảng giá gia hạn — nhắn shop.", "No renewal prices yet.")); return
        self.days = self.pl[0][0]
        self.label(self.body, L("Hạn hiện tại: ", "Current expiry: ") + fmt_left(self.it.get("until")), self.app.f_t, DIM).pack(fill="x", padx=18, pady=(16, 0))
        f = self.section(L("Gia hạn thêm", "Add"))
        self.ch = Chips(self.app, f, [(d, f"+{d} " + L("ngày", "days") + "\n" + vnd(ctv(self.prof, pr))) for d, pr in self.pl], lambda: self.days, lambda v: setattr(self, "days", v), self.upd, wrap=3)
        self.ch.frame.pack(fill="x")
        ft = self.foot
        self.sum = self.label(ft, "", self.app.f_t, TXT); self.sum.pack(fill="x", padx=16, pady=(10, 0))
        self.err = self.label(ft, "", self.app.f_s, BAD, wraplength=500); self.err.pack(fill="x", padx=16)
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        self.app.btn(bb, L("Huỷ", "Cancel"), self.close, "soft").pack(side="left")
        self.go = self.app.btn(bb, L("Gia hạn", "Renew"), self.renew); self.go.pack(side="right")
        self.upd()

    def price(self): return ctv(self.prof, next((pr for d, pr in self.pl if d == self.days), 0))

    def upd(self):
        if not self.alive or not hasattr(self, "ch"): return
        self.ch.paint()
        tot, bal = self.price(), num(self.prof.get("balance"))
        exp = parse_iso(self.it.get("until")); base = max(now_utc(), exp) if exp else now_utc()
        new = (base + datetime.timedelta(days=self.days)).astimezone().strftime("%H:%M %d/%m/%Y")
        self.sum.config(text=L("Hạn mới: ", "New expiry: ") + new + "   ·   " + L("Thanh toán: ", "Total: ") + vnd(tot) + "   ·   " + L("Số dư: ", "Balance: ") + vnd(bal))
        self.err.config(text="" if tot <= bal else L("Số dư không đủ — cần nạp thêm ", "Not enough balance — top up ") + vnd(tot - bal) + ".")
        self.go.config(text=L(f"Gia hạn {self.days} ngày", f"Renew {self.days} days") if tot <= bal else L("Nạp tiền", "Top up"))

    def renew(self):
        import tkinter.messagebox as mb
        tot, bal = self.price(), num(self.prof.get("balance"))
        if tot > bal: self.close(); self.app.open_topup(tot - bal); return
        if not mb.askyesno(L("Gia hạn", "Renew"), L(f"Gia hạn {self.pc.get('name')} thêm {self.days} ngày, trừ {vnd(tot)}?", f"Renew {self.days} days for {vnd(tot)}?"), parent=self.win): return
        self.go.config(state="disabled"); d = self.days
        def done(r):
            self.close(); self.app.refresh()
            held = bool(self.it.get("grace_until"))                     # 21/11f · đang giữ máy (đã khoá) → tự mở lại
            mb.showinfo("CloudBlue", L("Đã gia hạn. Máy đã tắt lúc hết hạn — shop sẽ bật lại cho bạn.", "Renewed. The shop will turn the machine back on.") if (r or {}).get("was_off")
                        else L(f"Đã gia hạn +{d} ngày — máy tự mở lại sau khoảng 1–2 phút, dữ liệu giữ nguyên.", f"Renewed +{d} days — the machine unlocks in about 1–2 minutes.") if held
                        else L(f"Đã gia hạn +{d} ngày.", f"Renewed +{d} days."), parent=self.app.root)
        def fail(m): self.err.config(text=vps_err(m)); self.go.config(state="normal"); self.upd()
        self.bg(lambda: self.app.auth.rpc("pc_my_renew", {"p_pc": self.pc.get("id"), "p_days": d}), done, fail)


# ================================================================ ⚡ VPS NVMe (máy ảo Windows trên máy chủ Proxmox — SQL v56 · v59 · 27/11)
#   Mua: gói có sẵn (+ ổ thêm) hoặc 🛠 tự chọn cấu hình → hệ điều hành → số ngày (giá tính đúng như web / máy chủ).
#   "⚡ VPS NVMe của bạn" ở Máy của tôi: ▶ Điều khiển (cửa sổ máy PC như VPS GPU) · ⏱ Gia hạn · Khác ▾ (cửa sổ riêng, tắt / bật,
#   khởi động lại, nâng cấp, cài lại, ✏️ đổi tên, xoá). Máy chủ chưa có phần này (hàm vm_* chưa có) → không hiện gì, app chạy như cũ.
VMS = {"info": None, "t": 0.0}
VM_NAME = "VPS NVMe"
VM_ERRS = (("NOT_OPEN", "VPS NVMe chưa mở bán.", "VPS NVMe is not on sale yet."),
           ("BAD_PLAN", "Gói / số ngày không hợp lệ — mở lại trang rồi thử lại.", "Invalid plan or duration — reopen and try again."),
           ("BAD_OS", "Bản Windows này không dùng được cho cấu hình này.", "That Windows image can't be used with this configuration."),
           ("NO_CAPACITY", "Máy chủ đang hết chỗ cho cấu hình / bản Windows này — chọn cấu hình khác hoặc nhắn shop. Không trừ tiền.",
            "No capacity for this configuration right now — pick another or contact the shop. No charge."),
           ("SLOW_DOWN", "Thao tác hơi nhiều — chờ ít phút rồi thử lại.", "Too many attempts — wait a few minutes."),
           ("EXPIRED", "VPS đã hết hạn — gia hạn trước.", "This VPS has expired — renew first."),
           ("BUSY", "VPS đang được tạo / cài lại / đổi cấu hình — chờ xong rồi thử lại.", "The VPS is busy — try again when it finishes."),
           ("NO_REINSTALL_LEFT", "Đã hết lượt cài lại. Nhắn shop nếu cần thêm.", "No reinstalls left. Contact the shop."),
           ("NOT_ALLOWED", "VPS này không thuộc tài khoản của bạn.", "This VPS is not on your account."),
           ("NOT_AUTO", "Gói này chưa có bảng giá — nhắn shop.", "This plan has no price list — contact the shop."),
           ("BAD_CMD", "Lệnh không hợp lệ — cập nhật app rồi thử lại.", "Invalid command — update the app and try again."),
           ("MAINT", "VPS NVMe đang bảo trì — tạm chưa thuê mới / nâng cấp / cài lại được. VPS đang chạy và gia hạn vẫn bình thường.",
            "VPS NVMe is under maintenance — new rentals, upgrades and reinstalls are paused."),
           ("BAD_CONFIG", "Cấu hình chưa hợp lệ (vượt giới hạn, hoặc nâng cấp mà không tăng gì).", "Invalid configuration."),
           ("BAD_DISK", "Dung lượng ổ không hợp lệ.", "Invalid disk size."),
           ("NO_PRICE", "Shop chưa đặt giá cho phần này — nhắn shop.", "No price set for this yet — contact the shop."),
           ("HOST_OFF", "Máy chủ của VPS đang mất kết nối — thử lại sau ít phút.", "The VPS host is offline — try again in a few minutes."),
           ("INSUFFICIENT_BALANCE", "Số dư không đủ — nạp thêm rồi thử lại.", "Not enough balance — top up first."))


def vm_err(m):
    m = str(m or "")
    for k, vi, en in VM_ERRS:
        if k in m: return L(vi, en)
    return m


def vm_missing(m): return bool(re.search(r"does not exist|schema cache|Could not find|PGRST202", str(m or "")))


def vm_shop(auth, age=30.0):
    """vm_shop_info (gói, bản Windows, tự chọn cấu hình, bảo trì) — đọc lại tối đa 1 lần / age giây."""
    if VMS["info"] is not None and time.time() - VMS["t"] < age: return VMS["info"]
    i = auth.rpc("vm_shop_info", {}) or {}
    VMS.update(info=i if isinstance(i, dict) else {}, t=time.time())
    return VMS["info"]


def vm_cu(src):
    c = (src or {}).get("custom") if isinstance(src, dict) else None
    return c if isinstance(c, dict) else {}


def vm_r1k(v): return int(math.floor(num(v) / 1000.0 + 0.5)) * 1000


def vm_tier(c, month, days):
    """Giá cho `days` ngày từ giá 30 ngày (như máy chủ _vm_tier): làm tròn 1.000đ, tối thiểu 1.000đ, dưới 30 ngày cộng short_up %."""
    days = int(num(days))
    if month <= 0 or days < 1: return 0
    return max(1000, vm_r1k(month * days / 30.0 * ((1 + num(c.get("short_up")) / 100.0) if days < 30 else 1)))


def vm_month(c, cores, ram_gb, extra_gb):
    return vm_r1k(num(cores) * num(c.get("unit_cpu")) + num(ram_gb) * num(c.get("unit_ram")) + max(0, num(extra_gb)) * num(c.get("unit_disk")))


def vm_free_gb(src):
    c = vm_cu(src)
    return int(num(c.get("disk_free_gb"))) if "disk_free_gb" in c else 20


def vm_cust_on(info):
    c = vm_cu(info)
    return c.get("on") is True and num(c.get("unit_cpu")) > 0 and num(c.get("unit_ram")) > 0


def vm_disk_on(src): return num(vm_cu(src).get("unit_disk")) > 0


def vm_inc(p):
    """SQL v61: ổ TỚI mức này không tính thêm tiền cho gói p (≥ ổ của gói; máy chủ chưa chạy v61 = ổ của gói)."""
    p = p if isinstance(p, dict) else {}
    d = int(num(p.get("disk_gb")))
    return max(d, int(num(p.get("free_gb")))) if "free_gb" in p else d


def flow_box(tk, parent, bg, gap=6, vgap=4):
    """Khung xếp các chip từ trái sang phải, hết chỗ thì tự xuống dòng (27/11 — hàng quyền lợi tiếng Việt dài không bị cắt chữ)."""
    box = tk.Frame(parent, bg=bg, height=1)
    def lay(_e=None):
        try:
            W = box.winfo_width()
            if W <= 1: return
            x = y = rowh = 0
            for w in box.winfo_children():
                rw, rh = w.winfo_reqwidth(), w.winfo_reqheight()
                if x > 0 and x + rw > W: x = 0; y += rowh + vgap; rowh = 0
                w.place(x=x, y=y); x += rw + gap; rowh = max(rowh, rh)
            h = max(1, y + rowh)
            if int(float(str(box.cget("height")))) != h: box.configure(height=h)
        except Exception: pass
    box.bind("<Configure>", lay, add="+")
    return box


def vm_plans(info):
    return [p for p in ((info or {}).get("plans") or []) if isinstance(p, dict) and p.get("id") and (p.get("prices") or [])]


def vm_prices(p):
    out = []
    for x in (p or {}).get("prices") or []:
        try:
            d, pr = int(num(x.get("days"))), int(num(x.get("price")))
            if d > 0 and pr >= 0: out.append((d, pr))
        except Exception: pass
    return sorted(out)


def vm_p30(p):
    pr = vm_prices(p)
    return next(((d, x) for d, x in pr if d == 30), pr[-1] if pr else None)


def vm_low_day(info, prof=None):
    v = [(ctv(prof, x) if prof else x) / max(1, d) for p in vm_plans(info) for d, x in vm_prices(p) if x > 0]
    return xs_low(min(v), "vm") if v else 0


def vm_gb(mb):
    g = num(mb) / 1024.0
    return (f"{int(round(g))}" if abs(g - round(g)) < 0.05 else f"{g:.1f}") + " GB"


def vm_short_os(n): return re.sub(r"(?i)^windows\s+", "", str(n or "").strip())[:60]


def vm_os_key(n):
    """"Windows Server 2012 R2" → ("Windows Server", "2012 R2") · "Windows 10 LTSC 2021" → ("Windows", "10 LTSC 2021")."""
    x = vm_short_os(n); m = re.match(r"^(Server)\s+(.+)$", x, re.I)
    return ("Windows " + m.group(1), m.group(2)) if m else ("Windows", x)


def vm_os_for(images, ram_mb, disk_gb):
    return [i for i in (images or []) if isinstance(i, dict) and i.get("id") and num(i.get("min_ram")) <= num(ram_mb) and num(i.get("min_disk")) <= num(disk_gb)]


def vm_maint_msg(info=None, prof=None):
    """Bảo trì riêng VPS NVMe (admin bật trên web) → câu cho khách thường; admin / không bảo trì → ""."""
    d = SITE.get("d") or {}
    on = bool(d.get("vm_maint")) or (isinstance(info, dict) and info.get("maint") is True)
    if not on or (prof or {}).get("role") == "admin": return ""
    m = str(d.get("vm_maint_msg") or "").strip()[:200]
    return L("🛠 VPS NVMe đang bảo trì", "🛠 VPS NVMe is under maintenance") + (f" — {m}" if m else "") + ". " + L("VPS đang chạy vẫn dùng + gia hạn bình thường.", "Running VPS keep working.")


def vm_state(v):
    """(mã, chữ, màu, câu giải thích) của 1 VPS NVMe — như web."""
    lf = left_secs(v.get("until")) if v.get("until") else None
    if v.get("expired"):
        da = parse_iso(v.get("delete_at")) if v.get("delete_at") else None
        return "exp", L("⛔ Hết hạn", "⛔ Expired"), BAD, (L(f"Gia hạn trước {da.astimezone().strftime('%H:%M %d/%m')} để giữ VPS + dữ liệu — quá giờ đó VPS bị xoá.",
                                                              f"Renew before {da.astimezone().strftime('%H:%M %d/%m')} to keep the VPS and its data.") if da else L("Gia hạn để dùng tiếp.", "Renew to keep using it."))
    if v.get("err"): return "warn", L("⚠ Đang lỗi", "⚠ Error"), WARN, L("Máy chủ báo lỗi khi tạo / chạy VPS — shop đã được báo. Lâu quá thì nhắn shop kèm tên VPS.", "The host reported an error — the shop has been notified.")
    if v.get("cfg_busy"): return "cfg", L("⚙ Đang đổi cấu hình", "⚙ Applying new specs"), WARN, L("Máy chủ đang đặt cấu hình mới — VPS tự khởi động lại khoảng 1–2 phút, dữ liệu giữ nguyên.", "Applying the new specs — the VPS restarts in about 1–2 min.")
    if v.get("busy") or v.get("status") == "creating": return "inst", L("⚙ Đang tạo / cài Windows", "⚙ Setting up"), WARN, L("Máy chủ đang dựng VPS (thường 3–10 phút). Xong là bấm Điều khiển được.", "The VPS is being prepared (usually 3–10 min).")
    if v.get("want") == "stopped" or v.get("status") == "stopped": return "off", L("⏻ Đã tắt", "⏻ Stopped"), WARN, L("Bấm Khác ▾ → Bật để chạy lại.", "More ▾ → Start to run it again.")
    if not v.get("online"): return "boot", L("○ Đang khởi động…", "○ Starting…"), WARN, L("Windows đang lên (1–2 phút).", "Windows is starting (1–2 min).")
    if lf is not None and lf <= 0: return "exp", L("⛔ Hết hạn", "⛔ Expired"), BAD, L("Gia hạn để dùng tiếp.", "Renew to keep using it.")
    return "run", L("● Đang chạy", "● Running"), OK, ""


def vm_name(v): return str((v or {}).get("label") or (v or {}).get("name") or "VPS")[:40]


def vm_spec(v):
    return " · ".join(q for q in [str(v.get("plan_name") or ""), f"{int(num(v.get('cores')))} vCPU", vm_gb(v.get("ram_mb")) + " RAM",
                                   f"SSD NVMe {int(num(v.get('disk_gb')))} GB", vm_short_os(v.get("image_name"))] if q)


def vm_items(data): return [x for x in ((data or {}).get("items") or []) if isinstance(x, dict) and x.get("id") is not None]


def vm_pc_ids(data):
    """Máy PC (pc_machines) của các VPS NVMe — để mục VPS GPU không vẽ lặp máy ảo."""
    return {str(x.get("pc")) for x in vm_items(data) if x.get("pc")}


def vm_sig(data, prof=None):
    try:
        return json.dumps([[x.get(k) for k in ("id", "label", "status", "want", "online", "err", "busy", "cfg_busy", "expired", "until", "left", "cores", "ram_mb", "disk_gb", "image")]
                           + [vm_state(x)[0], fmt_left(x["until"]) if x.get("until") else ""] for x in vm_items(data)]
                          + [bool((data or {}).get("upgrade")), (data or {}).get("maint"), vm_maint_msg(data, prof), prefs().get("vm_min")], sort_keys=True, default=str)
    except Exception: return None


def vm_hero(app, parent, info):
    """Thẻ nổi bật đầu trang Thuê (như VPS GPU): tên · còn chỗ · cấu hình · quyền lợi · giá thấp nhất / ngày."""
    tk = app.tk; hb = "#14307a"; edge = _mix("#7cbcff", hb, .55)
    ps = vm_plans(info); free = any(p.get("free") for p in ps); low = vm_low_day(info, getattr(app, "prof", None)); mt = vm_maint_msg(info, getattr(app, "prof", None))
    xp = xs_pct("vm"); xbadge = qd_badge("vm") if xp else ""
    hero = tk.Frame(parent, bg=hb, highlightthickness=2, highlightbackground=edge, radius=22)
    top = tk.Frame(hero, bg=hb); top.pack(fill="x", padx=18, pady=(14, 4))
    tk.Label(top, text="⚡", font=("Segoe UI Emoji", 26), bg=hb, fg=D_TXT).pack(side="left", padx=(0, 12))
    rt = tk.Frame(top, bg=hb); rt.pack(side="right", anchor="n")
    tk.Label(rt, text=("🛠 " + L("Bảo trì", "Maintenance")) if mt else ("⚡ " + L("Còn chỗ", "Available")) if free else ("⏳ " + L("Tạm hết chỗ", "Sold out")),
             font=(FONT, 9, "bold"), tint=D_WARN if mt or not free else D_OK, fg=D_WARN if mt or not free else D_OK, padx=10, pady=3).pack(anchor="e")
    if low:
        pr = tk.Frame(rt, bg=hb); pr.pack(anchor="e", pady=(6, 0))
        tk.Label(pr, text=L("chỉ từ ", "from "), font=app.f_s, fg="#cbdcff", bg=hb).pack(side="left", anchor="s", pady=(0, 3))
        tk.Label(pr, text=vnd(low) + L(" / ngày", " / day"), font=(FONT, 17, "bold"), fg="#ffffff", bg=hb).pack(side="left")
    if xbadge:
        tk.Label(rt, text=xbadge, font=(FONT, 9, "bold"), tint=D_OK, fg=D_OK, padx=10, pady=3).pack(anchor="e", pady=(4, 0))
    mid = tk.Frame(top, bg=hb); mid.pack(side="left", fill="x", expand=True)
    tk.Label(mid, text=VM_NAME + " BLUE", font=(FONT, 18, "bold"), fg="#ffffff", bg=hb, anchor="w").pack(fill="x")
    fitwrap(tk.Label(mid, text=L("Máy ảo Windows riêng · SSD NVMe · chạy 24/7", "Your own Windows VM · NVMe SSD · on 24/7"), font=app.f_s, fg="#cbdcff", bg=hb,
                     anchor="w", justify="left")).pack(fill="x")
    def span(a):
        a = [x for x in a if x is not None]
        if not a: return ""
        lo, hi = min(a), max(a)
        f = lambda z: (str(int(z)) if abs(z - round(z)) < 1e-9 else f"{z:.1f}")
        return f(lo) if lo == hi else f(lo) + "–" + f(hi)
    frs = ([vm_free_gb(info)] if vm_cust_on(info) else []) + [vm_inc(p) for p in ps]          # v61: mỗi gói 1 mức ổ miễn phí
    chips = ([("⚙", span([num(p.get("cores")) for p in ps]) + " vCPU"), ("🧠", span([round(num(p.get("ram_mb")) / 102.4) / 10 for p in ps]) + " GB RAM"),
              ("💾", (L(f"SSD NVMe {span(frs)} GB miễn phí", f"{span(frs)} GB NVMe SSD free") if "custom" in (info or {})
                      else "SSD NVMe " + span([num(p.get("disk_gb")) for p in ps]) + " GB"))] if ps else [])
    mx = int(num((info or {}).get("reinstall_max")))
    perks = [("⚡", L("Tự tạo 3–10 phút", "Ready in 3–10 min")), ("🖥", L("Web · app ĐT · app máy tính", "Web · phone · PC app")),
             ("⬆", L("Nâng cấp sau khi thuê", "Upgrade anytime")) if (info or {}).get("upgrade") is True else (("🔁", L(f"Cài lại {mx} lần", f"{mx} reinstalls")) if mx > 0 else None),
             ("🔒", L("Máy riêng của bạn", "Your own VM"))]
    for grp, big in ((chips, True), ([p for p in perks if p], False)):
        if not grp: continue
        row = flow_box(tk, hero, hb); row.pack(fill="x", padx=18, pady=(6, 0))
        for ic, t in grp:
            tk.Label(row, text=ic + "  " + t, font=(FONT, 10 if big else 9, "bold"), bg=_mix("#ffffff", hb, .13 if big else .07), fg="#ffffff" if big else "#d9e6ff",
                     padx=10 if big else 8, pady=4 if big else 2, pill=True)
    tk.Frame(hero, bg=hb, height=12).pack(fill="x")
    return hero


class VmStep:
    """Ô số có − / + (vCPU · RAM · ổ): gõ hoặc bấm, tự kẹp trong [lo, hi], đổi → on_change()."""
    def __init__(self, dlg, parent, title, sub, value, lo, hi, step, on_change, enabled=True):
        tk = dlg.app.tk; self.lo, self.hi, self.step, self.cb = int(lo), int(max(lo, hi)), int(step), on_change
        bg = parent["bg"]
        self.frame = f = tk.Frame(parent, bg=bg)
        tx = tk.Frame(f, bg=bg); tx.pack(side="left", fill="x", expand=True)
        tk.Label(tx, text=title, font=(FONT, 10, "bold"), fg=TXT, bg=bg, anchor="w").pack(fill="x")
        if sub: fitwrap(tk.Label(tx, text=sub, font=dlg.app.f_s, fg=DIM, bg=bg, anchor="w", justify="left", wraplength=300)).pack(fill="x")
        self.v = int(max(self.lo, min(self.hi, int(num(value)))))
        self.minus = dlg.app.btn(f, "−", lambda: self.add(-self.step), "soft", padx=10, pady=3, font=(FONT, 12, "bold")); self.minus.pack(side="left")
        self.ent = tk.Entry(f, width=5, font=(FONT, 12, "bold"), justify="center", bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
        self.ent.pack(side="left", padx=6, ipady=4); self.ent.insert(0, str(self.v))
        self.plus = dlg.app.btn(f, "+", lambda: self.add(self.step), "soft", padx=10, pady=3, font=(FONT, 12, "bold")); self.plus.pack(side="left")
        self.ent.bind("<KeyRelease>", lambda e: self.typed(False)); self.ent.bind("<FocusOut>", lambda e: self.typed(True)); self.ent.bind("<Return>", lambda e: self.typed(True))
        if not enabled:
            for w in (self.minus, self.plus): w.config(state="disabled")
            self.ent.config(state="disabled")
        self.paint()

    def paint(self):
        try:
            if str(self.ent.cget("state")) == "disabled": return
            self.minus.config(state="normal" if self.v > self.lo else "disabled"); self.plus.config(state="normal" if self.v < self.hi else "disabled")
        except Exception: pass

    def set(self, v, write=True):
        v = int(max(self.lo, min(self.hi, int(num(v)))))
        changed = v != self.v; self.v = v
        if write:
            try: self.ent.delete(0, "end"); self.ent.insert(0, str(v))
            except Exception: pass
        self.paint()
        if changed: self.cb()

    def add(self, d): self.set(self.v + d)

    def typed(self, final):
        s = re.sub(r"[^0-9]", "", self.ent.get())
        if not s:
            if final: self.set(self.lo)
            return
        x = int(s)
        if final or self.lo <= x <= self.hi: self.set(x, write=final or not (self.lo <= x <= self.hi))


class VmBuyDlg(Dlg):
    """⚡ Thuê VPS NVMe (27/11): thẻ nổi bật · ① gói (4 cột) + 🛠 tự chọn cấu hình · ô cấu hình / thêm ổ · ② hệ điều hành · ③ thời gian (1 hàng, % tiết kiệm)
       · mã giảm giá · chân trang tổng tiền + Thuê ngay (luôn thấy, không phải kéo). Giá đọc từ máy chủ, bấm thuê → đọc lại giá mới nhất rồi mới hỏi."""
    def __init__(self, app, plan=None):
        super().__init__(app, "⚡ " + L("Thuê ", "Rent ") + VM_NAME, 700, 820)
        self.b = {"plan": plan, "cust": plan == "custom", "image": "", "days": 0, "disk": 0, "cc": 2, "cr": 4, "cd": 20}
        self.loading(L("Đang tải bảng giá…", "Loading prices…"))
        self._fetch()

    def _fetch(self):
        def job():
            try: self.app.shop.site()
            except Exception: pass
            try: qd_load(self.app)                                             # 11/12l · 🎄 giảm giá Noel (SQL v91)
            except Exception: pass
            return vm_shop(self.app.auth, 0), self.app.shop.profile()
        self.bg(job, self._loaded, lambda m: self.loading(L("Chưa mở được trang VPS NVMe — ", "Couldn't open VPS NVMe — ") + vm_err(m)))

    def _loaded(self, r):
        tk = self.app.tk; app = self.app
        self.info, self.prof = r; self.clear()
        self.app.prof = self.prof or getattr(self.app, "prof", None)
        info = self.info or {}; ps = vm_plans(info)
        sell = info.get("sell") is True or (info.get("admin") is True and (self.prof or {}).get("role") == "admin")
        if not sell or not ps:
            c = tk.Frame(self.body, bg=CARD, highlightthickness=1, highlightbackground=LINE, radius=16); c.pack(fill="x", padx=18, pady=16)
            tk.Label(c, text="⚡ " + L("VPS NVMe tạm chưa mở bán", "VPS NVMe isn't on sale right now"), font=app.f_h2, fg=TXT, bg=CARD, anchor="w").pack(fill="x", padx=18, pady=(16, 2))
            tk.Label(c, text=L("Shop đang chuẩn bị máy chủ — quay lại sau ít phút, hoặc xem trên web.", "Please check back soon, or visit the website."),
                     font=app.f_t, fg=DIM, bg=CARD, anchor="w").pack(fill="x", padx=18, pady=(0, 16))
            return
        self.ps = ps; self.mt = vm_maint_msg(info, self.prof)
        c = vm_cu(info); lim = self._lim()
        b = self.b
        if b["plan"] != "custom" and not any(p["id"] == b["plan"] for p in ps):
            fr = sorted([p for p in ps if p.get("free")], key=lambda p: (vm_p30(p) or (0, 0))[1]) or ps
            b["plan"] = fr[0]["id"]
        if b["cust"] and not vm_cust_on(info): b["cust"] = False
        b["cc"], b["cr"] = min(max(1, b["cc"]), lim[0]), min(max(1, b["cr"]), lim[1]); b["cd"] = max(20, vm_free_gb(info), min(b["cd"], lim[2]))
        p = self.plan()
        if p and not b["disk"]: b["disk"] = vm_inc(p)                     # v61: mặc định lấy hết phần ổ miễn phí của gói
        vm_hero(app, self.body, info).pack(fill="x", padx=18, pady=(12, 4))
        if self.mt: vps_maint_bar(app, self.body, self.mt).pack(fill="x", padx=18, pady=(8, 0))
        dks = sorted({vm_inc(x) for x in ps}); self.one_disk = len(dks) == 1
        f = self.section("①  " + L("Chọn cấu hình", "Choose a plan"),
                         (L(f"mọi gói có SSD NVMe {dks[0]} GB", f"every plan has a {dks[0]} GB NVMe SSD") + (L(" miễn phí", " free") if ("custom" in info and dks[0] <= vm_free_gb(info)) or any("free_gb" in x for x in ps) else "")) if self.one_disk else "")
        grid = tk.Frame(f, bg=BG); grid.pack(fill="x", pady=(4, 0)); self.tiles = []
        cols = 4
        for i in range(cols): grid.grid_columnconfigure(i, weight=1, uniform="vmp")
        for i, x in enumerate(ps):
            t = tk.Frame(grid, bg=CARD, highlightthickness=1, highlightbackground=LINE, cursor="hand2", radius=14)
            t.grid(row=i // cols, column=i % cols, sticky="nsew", padx=(0 if i % cols == 0 else 6, 0), pady=3)
            q = vm_p30(x); free = bool(x.get("free"))
            ws = [t]
            a1 = tk.Label(t, text=str(x.get("name") or x["id"])[:24], font=(FONT, 11, "bold"), fg=TXT if free else DIM, bg=CARD, anchor="w"); a1.pack(fill="x", padx=10, pady=(8, 0))
            a2 = tk.Label(t, text=f"⚙ {int(num(x.get('cores')))} vCPU\n🧠 {vm_gb(x.get('ram_mb'))} RAM" + ("" if self.one_disk else f"\n💾 SSD NVMe {vm_inc(x)} GB"),
                          font=app.f_s, fg=DIM, bg=CARD, anchor="w", justify="left"); a2.pack(fill="x", padx=10)
            qp = xs_apply(ctv(self.prof or {}, q[1]), "vm") if q else 0
            a3 = tk.Label(t, text=(vnd(qp) + ("/" + L("tháng", "month") if q[0] == 30 else f"/{q[0]} " + L("ngày", "days"))) if free and q else L("tạm hết chỗ", "sold out"),
                          font=(FONT, 10, "bold"), fg=SKY if free else DIM, bg=CARD, anchor="w"); a3.pack(fill="x", padx=10, pady=(2, 8))
            ws += [a1, a2, a3]
            if free:
                for w in ws: w.bind("<Button-1>", lambda _e, v=x["id"]: self.pick(v))
            self.tiles.append((x, t, ws))
        self.cust_t = None
        if vm_cust_on(info):
            t = tk.Frame(f, bg=CARD, highlightthickness=1, highlightbackground=LINE, cursor="hand2", radius=14); t.pack(fill="x", pady=(6, 0))
            r1 = tk.Frame(t, bg=CARD); r1.pack(fill="x", padx=12, pady=(8, 0))
            n1 = tk.Label(r1, text="🛠  " + L("Tự chọn cấu hình", "Custom specs"), font=(FONT, 11, "bold"), fg=TXT, bg=CARD, anchor="w"); n1.pack(side="left")
            self.cust_pr = tk.Label(r1, text="", font=(FONT, 10, "bold"), fg=SKY, bg=CARD); self.cust_pr.pack(side="right")
            self.cust_sp = tk.Label(t, text="", font=app.f_s, fg=DIM, bg=CARD, anchor="w"); self.cust_sp.pack(fill="x", padx=12, pady=(0, 8))
            for w in (t, r1, n1, self.cust_pr, self.cust_sp): w.bind("<Button-1>", lambda _e: self.pick("custom"))
            self.cust_t = (t, [t, r1, n1, self.cust_pr, self.cust_sp])
        self.cfg = tk.Frame(self.body, bg=BG); self.cfg.pack(fill="x", padx=18); self.cfg_key = None
        f = self.section("②  " + L("Hệ điều hành", "Operating system"), L("cài sẵn — thuê xong là dùng", "pre-installed"))
        self.os_box = tk.Frame(f, bg=BG); self.os_box.pack(fill="x", pady=(4, 0))
        f = self.section("③  " + L("Thời gian thuê", "Rental time"), L("thuê dài rẻ hơn", "longer is cheaper"))
        self.days_box = tk.Frame(f, bg=BG); self.days_box.pack(fill="x", pady=(4, 0))
        f = self.section(L("Mã giảm giá", "Discount code"))
        row = tk.Frame(f, bg=BG); row.pack(fill="x", pady=(2, 0))
        tk.Label(row, text="🏷️", font=("Segoe UI Emoji", 12), bg=BG, fg=TXT).pack(side="left")
        self.promo = tk.Entry(row, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
        self.promo.pack(side="left", fill="x", expand=True, ipady=5, padx=(6, 0))
        fitwrap(self.label(self.body, L("✅ Thanh toán xong máy chủ tự tạo VPS (thường 3–10 phút) — xem ở ⚡ VPS NVMe của bạn (Máy của tôi). Hạn tính từ lúc VPS lên. Hết chỗ thì không trừ tiền.",
                                        "✅ After payment the VPS is created automatically (usually 3–10 min). Time starts when it is up. No capacity → no charge."),
                           app.f_s, DIM, wraplength=620)).pack(fill="x", padx=18, pady=(12, 16))
        ft_ = self.foot
        top = tk.Frame(ft_, bg=CARD); top.pack(fill="x", padx=16, pady=(10, 0))
        left = tk.Frame(top, bg=CARD); left.pack(side="left", fill="x", expand=True)
        self.sum_l = fitwrap(self.label(left, "", app.f_s, DIM, wraplength=420)); self.sum_l.pack(fill="x")
        self.tot_l = self.label(left, "", (FONT, 17, "bold"), MONEY); self.tot_l.pack(fill="x")
        self.calc_l = self.label(left, "", app.f_s, DIM); self.calc_l.pack(fill="x")
        self.go = app.btn(top, L("Thuê ngay", "Rent now"), self.buy, padx=20, pady=10); self.go.pack(side="right", padx=(10, 0))
        self._ar_var = tk.BooleanVar(value=False)
        def _chk_ar_vm():
            if self._ar_var.get() and num(self.prof.get("balance")) <= 0:
                self._ar_var.set(False); self.err.config(text=L("Cần nạp tiền sẵn vào ví để bật Tự động gia hạn.", "Top up wallet first to enable Auto-renew."), fg=BAD)
        tk.Checkbutton(ft_, text="🔄 " + L("Tự động gia hạn (cần nạp tiền sẵn trong ví)", "Auto-renew (requires wallet balance)"), variable=self._ar_var, command=_chk_ar_vm, bg=CARD, fg=TXT, selectcolor=BG, activebackground=CARD, activeforeground=TXT, font=app.f_s).pack(anchor="w", padx=16, pady=(4, 0))
        self.err = fitwrap(self.label(ft_, "", app.f_s, BAD, wraplength=600)); self.err.pack(fill="x", padx=16, pady=(2, 10))
        self.upd()

    # ---- dữ liệu đang chọn
    def _lim(self):
        c = vm_cu(self.info); r = c.get("room") if isinstance(c.get("room"), dict) else {}
        def lim(mx, room, lo):
            m = max(lo, int(num(mx)) or lo)
            return max(lo, min(m, int(num(room)))) if num(room) > 0 else m
        return lim(c.get("max_cores") or 16, r.get("cores"), 1), lim(c.get("max_ram_gb") or 32, r.get("ram_gb"), 1), lim(c.get("max_disk_gb") or 200, r.get("disk_gb"), 20)

    def plan(self): return next((p for p in getattr(self, "ps", []) if p["id"] == self.b["plan"]), None)

    def spec_now(self):
        """(ram_mb, disk_gb) đang chọn."""
        b = self.b
        if b["cust"]: return b["cr"] * 1024, b["cd"]
        p = self.plan() or {}
        return int(num(p.get("ram_mb"))), max(int(num(p.get("disk_gb"))), b["disk"])

    def price_raw(self, days):
        b, c = self.b, vm_cu(self.info)
        prof = getattr(self, "prof", None) or {}
        if b["cust"]:
            if int(days) not in [int(num(x)) for x in (c.get("days") or [])]: return None
            ex = max(0, b["cd"] - vm_free_gb(self.info))
            if ex > 0 and not vm_disk_on(self.info): return None
            v = vm_tier(c, vm_month(c, b["cc"], b["cr"], ex), days) or None
            return ctv(prof, v) if v is not None else None
        p = self.plan()
        x = next((pr for d, pr in vm_prices(p) if d == int(days)), None)
        if x is None: return None
        ex = b["disk"] - vm_inc(p)                                         # v61: chỉ phần VƯỢT mức miễn phí của gói mới tính tiền
        if ex <= 0: return ctv(prof, x)
        if not vm_disk_on(self.info): return None
        return ctv(prof, x + vm_tier(c, ex * num(c.get("unit_disk")), days))

    def price_for(self, days):
        v = self.price_raw(days)
        return xs_apply(v, "vm") if v is not None else None

    def days_list(self):
        c = vm_cu(self.info)
        ds = [int(num(x)) for x in (c.get("days") or [])] if self.b["cust"] else [d for d, _ in vm_prices(self.plan())]
        return sorted(d for d in set(ds) if d > 0 and self.price_for(d) is not None)

    def pick(self, v):
        if v == "custom":
            if not vm_cust_on(self.info): return
            self.b["cust"] = True
        else:
            p = next((x for x in self.ps if x["id"] == v), None)
            if not p or not p.get("free"): return
            if self.b["plan"] != v: self.b["disk"] = vm_inc(p)
            self.b.update(cust=False, plan=v); self.b["disk"] = max(int(num(p.get("disk_gb"))), self.b["disk"])
        self.upd()

    # ---- ô cấu hình: tự chọn (vCPU · RAM · ổ) hoặc thêm ổ cho gói có sẵn
    def paint_cfg(self):
        b, c, info = self.b, vm_cu(self.info), self.info
        p = self.plan() or {}
        inc, d0 = vm_inc(p), int(num(p.get("disk_gb")))
        key = "c" if b["cust"] else ("d:" + str(p.get("id")) if vm_disk_on(info) or inc > d0 else "")
        if key == self.cfg_key: return
        self.cfg_key = key
        for w in self.cfg.winfo_children(): w.destroy()
        if not key: return
        tk = self.app.tk; lim = self._lim(); fr = vm_free_gb(info)
        box = tk.Frame(self.cfg, bg=CARD, highlightthickness=1, highlightbackground=LINE, radius=14); box.pack(fill="x", pady=(8, 0))
        tk.Label(box, text=("🛠  " + L("Cấu hình tự chọn", "Your custom specs")) if b["cust"] else ("💾  " + (L(f"Ổ SSD NVMe — miễn phí tới {inc} GB", f"SSD NVMe disk — free up to {inc} GB")
                                                                                                         if inc > d0 else L("Thêm ổ (không bắt buộc)", "Extra disk (optional)"))),
                 font=(FONT, 10, "bold"), fg=TXT, bg=CARD, anchor="w").pack(fill="x", padx=14, pady=(10, 2))
        def put(st): st.frame.pack(fill="x", padx=14, pady=(4, 4))
        if b["cust"]:
            self.st_c = VmStep(self, box, "⚙ vCPU", vnd(c.get("unit_cpu")) + " / vCPU / " + L("tháng", "month") + f" · {L('tối đa', 'max')} {lim[0]}", b["cc"], 1, lim[0], 1, lambda: self._cfg_set("cc", self.st_c.v)); put(self.st_c)
            self.st_r = VmStep(self, box, "🧠 RAM (GB)", vnd(c.get("unit_ram")) + " / GB / " + L("tháng", "month") + f" · {L('tối đa', 'max')} {lim[1]} GB", b["cr"], 1, lim[1], 1, lambda: self._cfg_set("cr", self.st_r.v)); put(self.st_r)
            self.st_d = VmStep(self, box, "💾 SSD NVMe (GB)", L(f"{fr} GB đầu miễn phí", f"first {fr} GB free") + (f" · {L('thêm', 'extra')} {vnd(c.get('unit_disk'))} / GB / {L('tháng', 'month')}" if vm_disk_on(info) else " · " + L("chưa bán ổ thêm", "no extra disk yet")),
                               b["cd"], 20, lim[2] if vm_disk_on(info) else max(20, fr), 10, lambda: self._cfg_set("cd", self.st_d.v)); put(self.st_d)
        else:
            on = vm_disk_on(info)
            sub = ((L(f"vượt {inc} GB: thêm {vnd(c.get('unit_disk'))} / GB / tháng", f"above {inc} GB: {vnd(c.get('unit_disk'))} / GB / month") if on else L(f"tối đa {inc} GB", f"up to {inc} GB"))
                   if inc > d0 else L(f"gói có sẵn {d0} GB · thêm {vnd(c.get('unit_disk'))} / GB / tháng", f"plan includes {d0} GB · extra {vnd(c.get('unit_disk'))} / GB / month"))
            self.st_p = VmStep(self, box, "💾 " + L("Ổ SSD NVMe (GB)", "SSD NVMe disk (GB)"), sub,
                               max(d0, b["disk"]), d0, max(inc, lim[2]) if on else inc, 10, lambda: self._cfg_set("disk", self.st_p.v)); put(self.st_p)
        tk.Frame(box, bg=CARD, height=6).pack(fill="x")

    def _cfg_set(self, k, v):
        self.b[k] = int(v); self.upd()

    def upd(self):
        if not self.alive or not hasattr(self, "tiles"): return
        b, info = self.b, self.info
        for x, t, ws in self.tiles:
            on = not b["cust"] and x["id"] == b["plan"]; bg = SEL_B if on else CARD
            t.config(highlightthickness=2 if on else 1, highlightbackground=SEL_RING if on else LINE)
            for w in ws:
                try: w.config(bg=bg)
                except Exception: pass
            try: ws[1].config(text=("✓ " if on else "") + str(x.get("name") or x["id"])[:24])
            except Exception: pass
        if self.cust_t:
            t, ws = self.cust_t; on = b["cust"]; bg = SEL_B if on else CARD
            t.config(highlightthickness=2 if on else 1, highlightbackground=SEL_RING if on else LINE)
            for w in ws:
                try: w.config(bg=bg)
                except Exception: pass
            c = vm_cu(info)
            cm = max(1000, vm_month(c, b["cc"], b["cr"], max(0, b["cd"] - vm_free_gb(info)))) if on else vm_month(c, 1, 1, 0)
            cm_pay = xs_apply(ctv(self.prof or {}, cm), "vm") if on else xs_low(ctv(self.prof or {}, cm), "vm")
            self.cust_pr.config(text=(vnd(cm_pay) if on else L("từ ", "from ") + vnd(cm_pay)) + "/" + L("tháng", "month"))
            self.cust_sp.config(text=(f"✓ ⚙ {b['cc']} vCPU · 🧠 {b['cr']} GB RAM · 💾 SSD NVMe {b['cd']} GB") if on else L("Chọn vCPU, RAM, ổ theo ý bạn", "Pick vCPU, RAM and disk"))
        self.paint_cfg()
        # ② hệ điều hành: chỉ bản máy chủ đã có máy mẫu (ready) + đủ RAM / ổ; bản thiếu RAM / ổ hiện mờ kèm lý do
        ram, disk = self.spec_now(); imgs = [i for i in ((info or {}).get("images") or []) if isinstance(i, dict) and i.get("ready")]
        ok = vm_os_for(imgs, ram, disk)
        if not any(i["id"] == b["image"] for i in ok): b["image"] = ok[0]["id"] if ok else ""
        tk = self.app.tk
        for w in self.os_box.winfo_children(): w.destroy()
        shown = ok + [i for i in imgs if i not in ok]
        if not shown:
            self.label(self.os_box, L("Chưa có bản Windows nào sẵn sàng — nhắn shop.", "No Windows image is ready yet."), self.app.f_s, WARN).pack(fill="x")
        for k, i in enumerate(shown):
            self.os_box.grid_columnconfigure(k % 3, weight=1, uniform="vmo")
            can = i in ok; on = can and i["id"] == b["image"]; bg = SEL_A if on else CARD
            t = tk.Frame(self.os_box, bg=bg, highlightthickness=2 if on else 1, highlightbackground=SEL_RING if on else LINE, cursor="hand2" if can else "arrow", radius=14)
            t.grid(row=k // 3, column=k % 3, sticky="nsew", padx=(0 if k % 3 == 0 else 6, 0), pady=3)
            k0, k1 = vm_os_key(i.get("name"))
            ls = [tk.Label(t, text=("✓ " if on else "") + k0, font=(FONT, 9, "bold"), bg=bg, fg=SEL_SUB if on else DIM),
                  tk.Label(t, text=k1, font=(FONT, 15, "bold"), bg=bg, fg=("#ffffff" if on else TXT) if can else DIM),
                  tk.Label(t, text=("⚡ " + L("có sẵn", "ready")) if can else (L(f"cần gói từ {vm_gb(i.get('min_ram'))} RAM", f"needs {vm_gb(i.get('min_ram'))} RAM") if num(i.get("min_ram")) > ram
                                                                              else L(f"cần ổ từ {int(num(i.get('min_disk')))} GB", f"needs a {int(num(i.get('min_disk')))} GB disk")),
                           font=(FONT, 8, "bold"), bg=bg, fg=OK if can else DIM)]
            for w in ls: w.pack(pady=(0, 0))
            ls[0].pack_configure(pady=(8, 0)); ls[-1].pack_configure(pady=(0, 8))
            if can:
                for w in [t] + ls: w.bind("<Button-1>", lambda _e, v=i["id"]: (self.b.__setitem__("image", v), self.upd()))
        # ③ thời gian: 1 hàng · giá · giá / ngày · % tiết kiệm
        ds = self.days_list()
        if b["days"] not in ds: b["days"] = 30 if 30 in ds else (ds[0] if ds else 0)
        for w in self.days_box.winfo_children(): w.destroy()
        prs = [(d, self.price_for(d)) for d in ds]; base = (prs[0][1] / prs[0][0]) if prs else 0
        for k, (d, pr) in enumerate(prs):
            self.days_box.grid_columnconfigure(k, weight=1, uniform="vmd")
            on = d == b["days"]; bg = SEL_B if on else CARD; pd = pr / d
            t = tk.Frame(self.days_box, bg=bg, highlightthickness=2 if on else 1, highlightbackground=SEL_RING if on else LINE, cursor="hand2", radius=14)
            t.grid(row=0, column=k, sticky="nsew", padx=(0 if k == 0 else 6, 0), pady=3)
            sv = round((1 - pd / base) * 100) if base > 0 else 0
            ls = [tk.Label(t, text=("✓ " if on else "") + f"{d} " + L("ngày", "days"), font=(FONT, 11, "bold"), bg=bg, fg=TXT),
                  tk.Label(t, text=vnd(pr), font=(FONT, 10, "bold"), bg=bg, fg=SKY),
                  tk.Label(t, text=vnd(pd) + "/" + L("ngày", "day") + (f"  −{sv}%" if sv >= 1 else ""), font=(FONT, 8, "bold"), bg=bg, fg=MONEY if sv >= 1 else DIM)]
            for w in ls: w.pack()
            ls[0].pack_configure(pady=(7, 0)); ls[-1].pack_configure(pady=(0, 7))
            for w in [t] + ls: w.bind("<Button-1>", lambda _e, v=d: (self.b.__setitem__("days", v), self.upd()))
        # chân trang
        raw = self.price_raw(b["days"]) if b["days"] else None
        pr = self.price_for(b["days"]) if b["days"] else None; bal = num((self.prof or {}).get("balance"))
        xp = xs_pct("vm")
        p = self.plan() or {}; img = next((i for i in ok if i["id"] == b["image"]), None)
        spec = (f"🛠 {b['cc']} vCPU · {b['cr']} GB RAM · SSD NVMe {b['cd']} GB" if b["cust"]
                else str(p.get("name") or "") + (f" + {b['disk'] - int(num(p.get('disk_gb')))} GB " + L("ổ", "disk") + f" (SSD NVMe {b['disk']} GB"
                                                 + (" · " + L("miễn phí", "free") if b["disk"] <= vm_inc(p) else (f" · {L('tính tiền', 'charged')} {b['disk'] - vm_inc(p)} GB" if vm_inc(p) > int(num(p.get("disk_gb"))) else "")) + ")"
                                                 if b["disk"] > int(num(p.get("disk_gb"))) else ""))
        self.sum_l.config(text=spec + (" · " + vm_short_os(img.get("name")) if img else "") + (f" · {b['days']} " + L("ngày", "days") if b["days"] else ""))
        self.tot_l.config(text=vnd(pr) if pr is not None else "—")
        self.calc_l.config(text=L("Số dư: ", "Balance: ") + vnd(bal)
                           + (L(f"  ·  🎄 Noel −{xp}%", f"  ·  🎄 Xmas −{xp}%") if xp and pr is not None and raw is not None and pr < raw else "")
                           + (f"  ·  CTV −{int(num((self.prof or {}).get('ctv_discount')))}%" if is_ctv(self.prof or {}) else "")
                           + ((L("  ·  thiếu ", "  ·  short by ") + vnd(pr - bal)) if pr is not None and pr > bal else ""))
        can = pr is not None and bool(b["image"]) and not self.mt
        self.go.config(text=L("Thuê ngay", "Rent now") if pr is None or pr <= bal else L("Nạp tiền", "Top up"), state="normal" if can else "disabled")
        self.err.config(text=self.mt if self.mt else "" if pr is not None else L("Chưa có giá cho cấu hình này — chọn lại.", "No price for this configuration."), fg=WARN if self.mt else BAD)

    def buy(self):
        if getattr(self, "mt", ""): return self.upd()
        b = self.b
        pr = self.price_for(b["days"]) if b["days"] else None
        if pr is None or not b["image"]: return
        code = re.sub(r"[^A-Za-z0-9_-]", "", self.promo.get().strip())[:40]
        self.go.config(state="disabled", text=L("Đang kiểm giá…", "Checking price…"))
        def job():
            try: qd_load(self.app)
            except Exception: pass
            return vm_shop(self.app.auth, 0), self.app.shop.profile()
        self.bg(job, lambda r: self._confirm(r, pr, code), self._fail)

    def _confirm(self, r, shown, code):
        import tkinter.messagebox as mb
        self.info, self.prof = r; b = self.b
        raw = self.price_raw(b["days"]); pr = self.price_for(b["days"]); xp = xs_pct("vm")
        if pr is None or abs(pr - shown) > 0.5:
            mb.showinfo("CloudBlue", L("Bảng giá vừa được shop cập nhật — xem lại rồi bấm thuê.", "The price list just changed — please review."), parent=self.win)
            return self._loaded((self.info, self.prof))
        bal = num((self.prof or {}).get("balance"))
        if not code and pr > bal: self.upd(); self.close(); self.app.open_topup(pr - bal); return
        ram, disk = self.spec_now(); img = next((i for i in vm_os_for([i for i in (self.info or {}).get("images") or [] if isinstance(i, dict) and i.get("ready")], ram, disk) if i["id"] == b["image"]), None)
        if not img:
            mb.showinfo("CloudBlue", L("Bản Windows vừa chọn tạm chưa có — chọn bản khác.", "That Windows image is not available right now — pick another."), parent=self.win)
            return self._loaded((self.info, self.prof))
        p = self.plan() or {}
        spec = (f"🛠 {b['cc']} vCPU · {b['cr']} GB RAM · SSD NVMe {b['cd']} GB" if b["cust"] else f"{p.get('name')} · SSD NVMe {max(b['disk'], int(num(p.get('disk_gb'))))} GB")
        if not mb.askyesno(L("Thuê VPS NVMe", "Rent VPS NVMe"), f"{spec}\n{img.get('name')} · {b['days']} " + L("ngày", "days") + "\n"
                           + (f"🎄 {L(f'Noel giảm {xp}%', f'Xmas {xp}% off')}  −{vnd(raw - pr)}\n" if xp and raw is not None and pr < raw else "")
                           + (f"🏷️ {code}\n" if code else "")
                           + L("Trừ ", "Charge ") + vnd(pr) + (L(" (trước giảm giá)", " (before discount)") if code else "") + L(" từ số dư?", " from your balance?"), parent=self.win):
            return self.upd()
        self.go.config(state="disabled", text=L("Đang xử lý…", "Working…"))
        if b["cust"]: fn, args = "vm_buy_custom", {"p_cores": b["cc"], "p_ram_gb": b["cr"], "p_disk_gb": b["cd"], "p_image": b["image"], "p_days": b["days"]}
        else:
            fn, args = "vm_buy", {"p_plan": b["plan"], "p_image": b["image"], "p_days": b["days"]}
            if b["disk"] > int(num(p.get("disk_gb"))): args["p_disk_gb"] = b["disk"]
        if code: args["p_promo"] = code
        ar_on = bool(getattr(self, "_ar_var", None) and self._ar_var.get())
        def done(res):
            res = res if isinstance(res, dict) else {}
            if ar_on:
                try: self.app.auth.rpc("auto_renew_set", {"p_kind": "vm", "p_target": str(res.get("id") or "__latest__"), "p_enabled": True, "p_days": b["days"]})
                except Exception: pass
            self.app.refresh()
            mb.showinfo("CloudBlue", L(f"Đã thuê VPS-{int(num(res.get('id')))} — máy chủ đang tạo (thường 3–10 phút). Xem ở ⚡ VPS NVMe của bạn.",
                                       f"VPS-{int(num(res.get('id')))} rented — it is being created (3–10 min)."), parent=self.app.root)
            self.close()
        self.bg(lambda: self.app.auth.rpc(fn, args), done, self._fail)

    def _fail(self, m):
        self.upd(); self.err.config(text=vm_err(m), fg=BAD)


class VmRenewDlg(Dlg):
    """⏱ Gia hạn VPS NVMe — bảng giá theo đúng cấu hình đang dùng (máy chủ tính sẵn trong vm_my), có mã giảm giá."""
    def __init__(self, app, v):
        super().__init__(app, L("Gia hạn ", "Renew ") + vm_name(v), 560, 540)
        self.v = v; tk = app.tk
        self.pl = vm_prices(v); self.days = next((d for d, _ in self.pl if d == 30), self.pl[0][0] if self.pl else 0)
        if not self.pl: self.loading(L("Chưa có bảng giá gia hạn — nhắn shop.", "No renewal prices yet.")); return
        self.label(self.body, L("Hạn hiện tại: ", "Current expiry: ") + (fmt_left(v.get("until")) if v.get("until") else "—"), app.f_t, DIM).pack(fill="x", padx=18, pady=(16, 0))
        f = self.section(L("Gia hạn thêm", "Add"))
        self.ch = Chips(app, f, [(d, f"+{d} " + L("ngày", "days") + "\n" + vnd(pr)) for d, pr in self.pl], lambda: self.days, lambda x: setattr(self, "days", x), self.upd, wrap=4)
        self.ch.frame.pack(fill="x")
        f = self.section(L("Mã giảm giá (nếu có)", "Discount code (optional)"))
        self.promo = tk.Entry(f, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat"); self.promo.pack(fill="x", ipady=5)
        ft = self.foot
        self.sum = self.label(ft, "", app.f_t, TXT); self.sum.pack(fill="x", padx=16, pady=(10, 0))
        self.err = fitwrap(self.label(ft, "", app.f_s, BAD, wraplength=500)); self.err.pack(fill="x", padx=16)
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        app.btn(bb, L("Huỷ", "Cancel"), self.close, "soft").pack(side="left")
        self.go = app.btn(bb, L("Gia hạn", "Renew"), self.renew); self.go.pack(side="right")
        self.upd()

    def price(self): return next((pr for d, pr in self.pl if d == self.days), 0)

    def upd(self):
        if not self.alive or not hasattr(self, "ch"): return
        self.ch.paint()
        tot, bal = self.price(), num((getattr(self.app, "prof", None) or {}).get("balance"))
        exp = parse_iso(self.v.get("until")) if self.v.get("until") else None; base = max(now_utc(), exp) if exp else now_utc()
        new = (base + datetime.timedelta(days=self.days)).astimezone().strftime("%H:%M %d/%m/%Y")
        self.sum.config(text=L("Hạn mới: ", "New expiry: ") + new + "   ·   " + L("Thanh toán: ", "Total: ") + vnd(tot) + "   ·   " + L("Số dư: ", "Balance: ") + vnd(bal))
        self.err.config(text="" if tot <= bal else L("Số dư không đủ — cần nạp thêm ", "Not enough balance — top up ") + vnd(tot - bal) + ".")
        self.go.config(text=L(f"Gia hạn {self.days} ngày", f"Renew {self.days} days") if tot <= bal else L("Nạp tiền", "Top up"))

    def renew(self):
        import tkinter.messagebox as mb
        tot, bal = self.price(), num((getattr(self.app, "prof", None) or {}).get("balance"))
        code = re.sub(r"[^A-Za-z0-9_-]", "", self.promo.get().strip())[:40]
        if not code and tot > bal: self.close(); self.app.open_topup(tot - bal); return
        if not mb.askyesno(L("Gia hạn", "Renew"), L(f"Gia hạn {vm_name(self.v)} thêm {self.days} ngày, trừ {vnd(tot)}?", f"Renew {self.days} days for {vnd(tot)}?")
                           + (f"\n🏷️ {code}" if code else ""), parent=self.win): return
        self.go.config(state="disabled"); args = {"p_id": int(num(self.v.get("id"))), "p_days": self.days}
        if code: args["p_promo"] = code
        def done(r):
            self.close(); self.app.refresh()
            u = parse_iso((r or {}).get("until")) if isinstance(r, dict) and r.get("until") else None
            mb.showinfo("CloudBlue", L("Đã gia hạn", "Renewed") + (L(" tới ", " until ") + u.astimezone().strftime("%H:%M %d/%m/%Y") if u else "") + ".", parent=self.app.root)
        def fail(m): self.err.config(text=vm_err(m)); self.go.config(state="normal")
        self.bg(lambda: self.app.auth.rpc("vm_my_renew", args), done, fail)


class VmUpDlg(Dlg):
    """⬆ Nâng cấp VPS NVMe (SQL v59 vm_my_upgrade): chỉ tăng vCPU / RAM / ổ; giá hỏi máy chủ (p_dry) — đúng số sẽ trừ."""
    def __init__(self, app, v, data):
        super().__init__(app, "⬆ " + L("Nâng cấp ", "Upgrade ") + vm_name(v), 600, 640)
        self.v = v; self.data = data or {}; self.seq = 0; self.price = None; tk = app.tk
        c = vm_cu(self.data); cur = (int(num(v.get("cores"))), int(-(-num(v.get("ram_mb")) // 1024)), int(num(v.get("disk_gb"))))
        self.cur = cur
        fr = int(num(v.get("free_gb"))); d_on = num(c.get("unit_disk")) > 0         # v61: ổ tới mức fr không tính tiền
        hi = (max(cur[0], int(num(c.get("max_cores"))) or 16), max(cur[1], int(num(c.get("max_ram_gb"))) or 32),
              max(cur[2], int(num(c.get("max_disk_gb"))) or 200, fr) if d_on else max(cur[2], fr))
        self.label(self.body, L("Hiện tại: ", "Now: ") + f"{cur[0]} vCPU · {vm_gb(v.get('ram_mb'))} RAM · SSD NVMe {cur[2]} GB", app.f_t, TXT).pack(fill="x", padx=18, pady=(16, 0))
        box = tk.Frame(self.body, bg=CARD, highlightthickness=1, highlightbackground=LINE, radius=14); box.pack(fill="x", padx=18, pady=(10, 0))
        mo = L("tháng", "month")
        self.s1 = VmStep(self, box, "⚙ vCPU", (vnd(c.get("unit_cpu")) + " / vCPU / " + mo) if num(c.get("unit_cpu")) > 0 else L("shop chưa bán thêm vCPU", "not for sale"), cur[0], cur[0], hi[0], 1, self.quote, num(c.get("unit_cpu")) > 0)
        self.s2 = VmStep(self, box, "🧠 RAM (GB)", (vnd(c.get("unit_ram")) + " / GB / " + mo) if num(c.get("unit_ram")) > 0 else L("shop chưa bán thêm RAM", "not for sale"), cur[1], cur[1], hi[1], 1, self.quote, num(c.get("unit_ram")) > 0)
        sub3 = " · ".join(x for x in ((L(f"miễn phí tới {fr} GB", f"free up to {fr} GB") if fr > cur[2] else ""),
                                       (vnd(c.get("unit_disk")) + " / GB / " + mo) if d_on else ("" if fr > cur[2] else L("shop chưa bán thêm ổ", "not for sale"))) if x)
        self.s3 = VmStep(self, box, "💾 SSD NVMe (GB)", sub3, cur[2], cur[2], hi[2], 10, self.quote, d_on or fr > cur[2])
        for s in (self.s1, self.s2, self.s3): s.frame.pack(fill="x", padx=14, pady=6)
        fitwrap(self.label(self.body, L("Chỉ tăng được. Tiền = phần chênh giá tháng × số ngày còn lại / 30. Tăng vCPU / RAM: VPS tự khởi động lại ~1–2 phút. Chỉ thêm ổ: không cần khởi động lại, ổ C tự nới. Dữ liệu giữ nguyên.",
                                        "Increase only. Price = monthly difference × days left / 30. More vCPU / RAM restarts the VPS (~1–2 min). Disk only: no restart. Data is kept."),
                           app.f_s, DIM, wraplength=540)).pack(fill="x", padx=18, pady=(10, 0))
        f = self.section(L("Mã giảm giá (nếu có)", "Discount code (optional)"))
        self.promo = tk.Entry(f, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat"); self.promo.pack(fill="x", ipady=5)
        ft = self.foot
        self.sum = fitwrap(self.label(ft, "", app.f_t, TXT, wraplength=520)); self.sum.pack(fill="x", padx=16, pady=(10, 0))
        self.err = fitwrap(self.label(ft, "", app.f_s, BAD, wraplength=520)); self.err.pack(fill="x", padx=16)
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        app.btn(bb, L("Huỷ", "Cancel"), self.close, "soft").pack(side="left")
        self.go = app.btn(bb, "⬆ " + L("Nâng cấp", "Upgrade"), self.run); self.go.pack(side="right")
        self.quote()

    def want(self): return self.s1.v, self.s2.v, self.s3.v

    def quote(self):
        if not self.alive: return
        self.seq += 1; s = self.seq; w = self.want(); self.price = None; self.go.config(state="disabled"); self.err.config(text="")
        if w == self.cur: self.sum.config(text=L("Bấm + để chọn mức cao hơn hiện tại.", "Press + to pick more than you have now."), fg=DIM); return
        self.sum.config(text=L("Đang hỏi giá…", "Getting the price…"), fg=DIM)
        def job(): return self.app.auth.rpc("vm_my_upgrade", {"p_id": int(num(self.v.get("id"))), "p_cores": w[0], "p_ram_gb": w[1], "p_disk_gb": w[2], "p_dry": True})
        def ok(r):
            if s != self.seq: return
            r = r if isinstance(r, dict) else {}
            self.price = int(num(r.get("price")))
            self.sum.config(text=L("Phải trả: ", "To pay: ") + (vnd(self.price) if self.price > 0 else L("0đ — miễn phí", "free")) + L(f" (còn {int(num(r.get('days_left')))} ngày)", f" ({int(num(r.get('days_left')))} days left)")
                            + ("  ·  " + (L("VPS tự khởi động lại ~1–2 phút", "the VPS restarts (~1–2 min)") if r.get("restart") else L("không cần khởi động lại", "no restart"))), fg=TXT)
            self.go.config(state="normal")
        def fail(m):
            if s != self.seq: return
            self.sum.config(text="", fg=DIM); self.err.config(text=vm_err(m))
        self.app.root.after(350, lambda: s == self.seq and self.alive and self.bg(job, ok, fail))

    def run(self):
        import tkinter.messagebox as mb
        if self.price is None: return
        w = self.want(); bal = num((getattr(self.app, "prof", None) or {}).get("balance"))
        code = re.sub(r"[^A-Za-z0-9_-]", "", self.promo.get().strip())[:40]
        if not code and self.price > bal: self.close(); self.app.open_topup(self.price - bal); return
        if not mb.askyesno(L("Nâng cấp", "Upgrade"), f"{vm_name(self.v)}: {w[0]} vCPU · {w[1]} GB RAM · SSD NVMe {w[2]} GB\n" + (L("Trừ ", "Charge ") + vnd(self.price) + L(" từ số dư?", " from your balance?") if self.price > 0 else L("Miễn phí (0đ) — nâng cấp ngay?", "Free (0đ) — upgrade now?"))
                           + (f"\n🏷️ {code}" if code else ""), parent=self.win): return
        self.go.config(state="disabled"); args = {"p_id": int(num(self.v.get("id"))), "p_cores": w[0], "p_ram_gb": w[1], "p_disk_gb": w[2]}
        if code: args["p_promo"] = code
        def done(r):
            self.close(); self.app.refresh()
            mb.showinfo("CloudBlue", L("Đã nâng cấp — VPS tự khởi động lại ~1–2 phút để nhận cấu hình mới.", "Upgraded — the VPS restarts in ~1–2 min.") if (r or {}).get("restart")
                        else L("Đã nâng cấp — ổ mới tự nới trong ~1 phút.", "Upgraded — the new disk space appears in ~1 min."), parent=self.app.root)
        def fail(m): self.err.config(text=vm_err(m)); self.go.config(state="normal")
        self.bg(lambda: self.app.auth.rpc("vm_my_upgrade", args), done, fail)


class VmReDlg(Dlg):
    """💿 Cài lại / đổi Windows cho VPS NVMe: XOÁ SẠCH ổ rồi dựng lại (vài phút), giới hạn số lần mỗi lượt thuê; tick "Tôi hiểu" mới bấm được."""
    def __init__(self, app, v, data):
        super().__init__(app, "💿 " + L("Cài lại / đổi Windows · ", "Reinstall / switch Windows · ") + vm_name(v), 560, 600)
        self.v = v; tk = app.tk; self.image = v.get("image")
        self.loading(L("Đang tải danh sách Windows…", "Loading…"))
        def job():
            try: return vm_shop(app.auth, 30)
            except Exception: return {}
        self.bg(job, lambda info: self._loaded(info, data))

    def _loaded(self, info, data):
        tk = self.app.tk; app = self.app; v = self.v; self.clear()
        rd = {i.get("id") for i in ((info or {}).get("images") or []) if isinstance(i, dict) and i.get("ready")}
        mi = (data or {}).get("images") or []
        has_rd = any(isinstance(i, dict) and "ready" in i for i in mi)          # 05/12 (SQL v84): vm_my tự báo bản nào có máy mẫu
        self.os = [i for i in vm_os_for(mi, v.get("ram_mb"), v.get("disk_gb"))
                   if (i.get("ready") is True if has_rd else (not rd or i["id"] in rd or i["id"] == v.get("image")))]
        if not any(i["id"] == self.image for i in self.os): self.image = self.os[0]["id"] if self.os else None
        self.label(self.body, L(f"Còn {int(num(v.get('left')))} lần cài lại trong lượt thuê này.", f"{int(num(v.get('left')))} reinstalls left."), app.f_t, DIM).pack(fill="x", padx=18, pady=(16, 0))
        f = self.section(L("Cài bản Windows", "Install Windows"))
        self.ch = Chips(app, f, [(i["id"], vm_short_os(i.get("name")) + (L("\n(đang dùng)", "\n(current)") if i["id"] == v.get("image") else "")) for i in self.os],
                        lambda: self.image, lambda x: setattr(self, "image", x), lambda: self.ch.paint(), wrap=2)
        self.ch.frame.pack(fill="x")
        box = tk.Frame(self.body, bg=_mix(BAD, CARD, .12), highlightthickness=1, highlightbackground=_mix(BAD, CARD, .5), radius=14); box.pack(fill="x", padx=18, pady=(14, 0))
        fitwrap(tk.Label(box, text=L("⚠️ Cài lại = XOÁ SẠCH ổ của VPS rồi dựng lại Windows mới (vài phút). Dữ liệu trong VPS mất hết, hạn giữ nguyên.",
                                     "⚠️ Reinstall wipes the VPS disk and sets up Windows again (a few minutes). All data is lost; your time is kept."),
                         font=app.f_t, fg=TXT, bg=_mix(BAD, CARD, .12), anchor="w", justify="left", wraplength=480)).pack(fill="x", padx=14, pady=10)
        self.ok = tk.BooleanVar(value=False)
        tk.Checkbutton(self.body, text="  " + L("Tôi hiểu: mất hết dữ liệu trong VPS", "I understand: all data in the VPS is lost"), variable=self.ok, command=self._arm,
                       font=(FONT, 10, "bold"), fg=TXT, bg=BG, activebackground=BG, activeforeground=TXT, selectcolor=CARD, anchor="w").pack(fill="x", padx=18, pady=(12, 0))
        ft = self.foot
        self.err = fitwrap(self.label(ft, "", app.f_s, BAD, wraplength=500)); self.err.pack(fill="x", padx=16, pady=(10, 0))
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        app.btn(bb, L("Huỷ", "Cancel"), self.close, "soft").pack(side="left")
        self.go = app.btn(bb, "💿 " + L("Cài lại", "Reinstall"), self.run, tint=BAD); self.go.pack(side="right")
        self._arm()

    def _arm(self):
        try: self.go.config(state="normal" if self.ok.get() and self.image else "disabled")
        except Exception: pass

    def run(self):
        if not self.ok.get() or not self.image: return
        self.go.config(state="disabled")
        def done(r):
            self.close(); self.app.refresh()
            import tkinter.messagebox as mb
            mb.showinfo("CloudBlue", L(f"Đang cài lại — xong trong vài phút (còn {int(num((r or {}).get('left')))} lần).", "Reinstalling — ready in a few minutes."), parent=self.app.root)
        def fail(m): self.err.config(text=vm_err(m)); self._arm()
        self.bg(lambda: self.app.auth.rpc("vm_my_reinstall", {"p_id": int(num(self.v.get("id"))), "p_image": self.image}), done, fail)


class VmDelDlg(Dlg):
    """🗑 Xoá VPS NVMe: xoá hẳn khỏi máy chủ, dữ liệu mất hết, KHÔNG hoàn tiền — tick "Tôi hiểu" mới bấm được."""
    def __init__(self, app, v):
        super().__init__(app, "🗑 " + L("Xoá ", "Delete ") + vm_name(v), 540, 440)
        self.v = v; tk = app.tk
        bg = _mix(BAD, CARD, .12)
        box = tk.Frame(self.body, bg=bg, highlightthickness=1, highlightbackground=_mix(BAD, CARD, .5), radius=14); box.pack(fill="x", padx=18, pady=(18, 0))
        fitwrap(tk.Label(box, text=L("⚠️ VPS bị xoá hẳn khỏi máy chủ, dữ liệu mất hết, KHÔNG hoàn tiền phần hạn còn lại. Không hoàn tác được.",
                                     "⚠️ The VPS is removed from the host, all data is lost and the remaining time is NOT refunded. This cannot be undone."),
                         font=(FONT, 10, "bold"), fg=TXT, bg=bg, anchor="w", justify="left", wraplength=470)).pack(fill="x", padx=14, pady=12)
        self.ok = tk.BooleanVar(value=False)
        tk.Checkbutton(self.body, text="  " + L("Tôi hiểu: xoá hẳn, không hoàn tiền", "I understand: permanent, no refund"), variable=self.ok, command=self._arm,
                       font=(FONT, 10, "bold"), fg=TXT, bg=BG, activebackground=BG, activeforeground=TXT, selectcolor=CARD, anchor="w").pack(fill="x", padx=18, pady=(14, 0))
        ft = self.foot
        self.err = fitwrap(self.label(ft, "", app.f_s, BAD, wraplength=500)); self.err.pack(fill="x", padx=16, pady=(10, 0))
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        app.btn(bb, L("Giữ VPS", "Keep it"), self.close, "soft").pack(side="left")
        self.go = app.btn(bb, "🗑 " + L("Xoá VPS", "Delete VPS"), self.run, tint=BAD); self.go.pack(side="right")
        self._arm()

    def _arm(self):
        try: self.go.config(state="normal" if self.ok.get() else "disabled")
        except Exception: pass

    def run(self):
        if not self.ok.get(): return
        self.go.config(state="disabled"); pid = str(self.v.get("pc") or "")
        def done(r):
            try:                                                   # VPS đang mở ở ô bên phải → đóng ô đó
                d = getattr(self.app, "dockp", None)
                if d and pid:
                    for q in [q for q in d.live() if q.pid == pid]: d.close_one(q) if hasattr(d, "close_one") else None
            except Exception: log("vm del dock:", traceback.format_exc())
            self.close(); self.app.refresh()
            import tkinter.messagebox as mb
            mb.showinfo("CloudBlue", L("Đã xoá VPS.", "VPS deleted."), parent=self.app.root)
        def fail(m): self.err.config(text=vm_err(m)); self._arm()
        self.bg(lambda: self.app.auth.rpc("vm_my_cancel", {"p_id": int(num(self.v.get("id")))}), done, fail)


def ask_name(app, title, hint, cur, limit=32):
    """✏️ Hộp nhập tên mới (dùng chung VPS NVMe / VPS GPU): None = bấm Huỷ; "" = bỏ tên riêng."""
    import tkinter.simpledialog as sd
    v = sd.askstring(title, hint, initialvalue=cur or "", parent=app.root)
    if v is None: return None
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f<>]", "", v)).strip()[:limit]


def vm_note(app, msg, err=False):
    import tkinter.messagebox as mb
    (mb.showerror if err else mb.showinfo)("CloudBlue", msg, parent=app.root)


def vm_rename(app, v):
    """✏️ Đổi tên VPS NVMe (vm_my_label — có từ SQL v56): tên riêng chỉ khách thấy, mã gốc VPS-… vẫn hiện nhỏ để báo shop."""
    n = ask_name(app, L("Đổi tên VPS", "Rename VPS"), L(f"Tên riêng chỉ bạn thấy (tối đa 32 ký tự). Mã gốc {v.get('name')} vẫn hiện nhỏ bên cạnh.\nĐể trống = dùng lại mã gốc.",
                                                        f"Only you see this name (max 32 characters). Empty = use the ID {v.get('name')}."), v.get("label"))
    if n is None: return
    def job():
        try:
            app.auth.rpc("vm_my_label", {"p_id": int(num(v.get("id"))), "p_label": n})
            app.ui(lambda: (app.refresh(), vm_note(app, L(f'Đã đổi tên thành "{n}".', f'Renamed to "{n}".') if n else L("Đã bỏ tên riêng — dùng lại mã gốc.", "Name cleared."))))
        except Exception as e:
            m = vm_err(str(e)); app.ui(lambda: vm_note(app, m, True))
    threading.Thread(target=job, daemon=True).start()


def vm_power(app, v, act):
    import tkinter.messagebox as mb
    q = {"stop": L(f"Tắt {vm_name(v)}? Bật lại được ngay trong app (Khác ▾ → Bật). Thời gian thuê vẫn tính.", f"Stop {vm_name(v)}? You can start it again anytime."),
         "start": L(f"Bật {vm_name(v)}? Windows lên sau khoảng 1–2 phút.", f"Start {vm_name(v)}? Windows is up in about 1–2 min."),
         "reset": L(f"Khởi động lại {vm_name(v)}? Dùng khi Windows bị treo — chương trình đang mở bị đóng, dữ liệu đã lưu giữ nguyên.",
                    f"Reset {vm_name(v)}? Use it when Windows hangs — open programs are closed.")}[act]
    if not mb.askyesno(VM_NAME, q, parent=app.root): return
    def job():
        try:
            app.auth.rpc("vm_my_power", {"p_id": int(num(v.get("id"))), "p_act": act})
            msg = {"stop": L("Đang tắt VPS (khoảng 1 phút).", "Stopping the VPS (about 1 min)."), "start": L("Đang bật VPS (1–2 phút).", "Starting the VPS (1–2 min)."),
                   "reset": L("Đang khởi động lại VPS.", "Resetting the VPS.")}[act]
            app.ui(lambda: (app.refresh(), vm_note(app, msg)))
        except Exception as e:
            m = vm_err(str(e)); app.ui(lambda: vm_note(app, m, True))
    threading.Thread(target=job, daemon=True).start()


def vm_more(app, v, data, widget):
    """Menu "Khác ▾" của 1 VPS NVMe: cửa sổ riêng · tắt / bật · khởi động lại · nâng cấp · cài lại · đổi tên · xoá."""
    code = vm_state(v)[0]; pid = str(v.get("pc") or ""); on = code in ("run", "boot", "cfg")
    mt = vm_maint_msg(data, getattr(app, "prof", None))
    c = vm_cu(data); up = (data or {}).get("upgrade") is True and (num(c.get("unit_cpu")) > 0 or num(c.get("unit_ram")) > 0 or num(c.get("unit_disk")) > 0)
    m = app.tk.Menu(app.root, tearoff=0, bg=CARD, fg=TXT, activebackground=ACC, activeforeground=TXT, font=(FONT, 10))
    m.add_command(label=L("⧉ Mở cửa sổ riêng", "⧉ Open in its own window"), command=lambda: spawn_viewer(pid, "--view", "--pc"), state="normal" if pid and on else "disabled")
    if code == "off": m.add_command(label=L("⏻ Bật VPS", "⏻ Start"), command=lambda: vm_power(app, v, "start"))
    else: m.add_command(label=L("⏻ Tắt VPS", "⏻ Stop"), command=lambda: vm_power(app, v, "stop"), state="normal" if on else "disabled")
    m.add_command(label=L("🔁 Khởi động lại (khi Windows treo)", "🔁 Reset (when Windows hangs)"), command=lambda: vm_power(app, v, "reset"), state="normal" if on else "disabled")
    if up: m.add_command(label=L("⬆ Nâng cấp vCPU / RAM / ổ…", "⬆ Upgrade vCPU / RAM / disk…"), command=lambda: VmUpDlg(app, v, data),
                         state="disabled" if code in ("inst", "exp", "cfg", "warn") or not v.get("until") or mt else "normal")
    m.add_command(label=L(f"💿 Cài lại / đổi Windows ({int(num(v.get('left')))} lần)…", f"💿 Reinstall / switch Windows ({int(num(v.get('left')))})…"), command=lambda: VmReDlg(app, v, data),
                  state="disabled" if code in ("inst", "exp") or num(v.get("left")) < 1 or mt else "normal")
    m.add_command(label=L("✏️ Đổi tên VPS…", "✏️ Rename VPS…"), command=lambda: vm_rename(app, v))
    m.add_separator()
    m.add_command(label=L("🗑 Xoá VPS (xoá hẳn, không hoàn tiền)…", "🗑 Delete VPS (permanent, no refund)…"), command=lambda: VmDelDlg(app, v))
    try: m.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())
    finally: m.grab_release()


def vm_cards(app, slot, data, prof=None):
    """"⚡ VPS NVMe của bạn" ở Máy của tôi (như thẻ VPS GPU): ▶ Điều khiển · ⏱ Gia hạn · Khác ▾ · + Thuê thêm · Ẩn ▴ / Hiện ▾ (nhớ trên máy)."""
    items = vm_items(data)
    if not items: return
    tk = app.tk; mini = bool(prefs().get("vm_min"))
    run = len([x for x in items if vm_state(x)[0] == "run"])
    hd = tk.Frame(slot, bg=BG); hd.pack(fill="x", pady=(10, 4), padx=8)
    tk.Label(hd, text="⚡ " + L("VPS NVMe của bạn", "Your VPS NVMe"), font=(FONT, 13, "bold"), fg=TXT, bg=BG).pack(side="left")
    tk.Label(hd, text=L(f"  {len(items)} VPS · {run} đang chạy", f"  {len(items)} VPS · {run} running"), font=app.f_s, fg=SKY, bg=BG).pack(side="left", pady=(3, 0))
    def tog():
        prefs({"vm_min": not mini}); app._vm_sig = None; app._paint_vm(getattr(app, "vm_last", None))
    app.btn(hd, L("Hiện ▾", "Show ▾") if mini else L("Ẩn ▴", "Hide ▴"), tog, "ghost", padx=10, pady=4, font=(FONT, 9, "bold")).pack(side="right")
    if mini: return
    app.btn(hd, L("+ Thuê thêm", "+ Rent more"), lambda: VmBuyDlg(app), tint=SKY, padx=11, pady=4, font=(FONT, 9, "bold")).pack(side="right", padx=(0, 6))
    mt = vm_maint_msg(data, prof if prof is not None else getattr(app, "prof", None))
    if mt: vps_maint_bar(app, slot, mt).pack(fill="x", padx=8, pady=(2, 4))
    try: docked = app.docked_pids()
    except Exception: docked = set()
    for v in items:
        code, st, col, why = vm_state(v); pid = str(v.get("pc") or ""); on = code in ("run", "boot", "cfg")
        c = tk.Frame(slot, bg=CARD, highlightbackground=OK if code == "run" else BAD if code in ("exp", "warn") else WARN, highlightthickness=1, radius=16)
        c.pack(fill="x", padx=8, pady=4)
        row = tk.Frame(c, bg=CARD); row.pack(fill="x", padx=16, pady=(12, 2))
        tk.Label(row, text=vm_name(v), font=(FONT, 12, "bold"), fg=TXT, bg=CARD).pack(side="left")
        if v.get("label"): tk.Label(row, text="  " + str(v.get("name") or ""), font=app.f_s, fg=DIM, bg=CARD).pack(side="left", pady=(2, 0))
        rn = tk.Label(row, text=" ✏️", font=("Segoe UI Emoji", 10), fg=DIM, bg=CARD, cursor="hand2"); rn.pack(side="left")
        rn.bind("<Button-1>", lambda _e, q=v: vm_rename(app, q))
        tk.Label(row, text=st, font=(FONT, 9, "bold"), tint=col, padx=10, pady=3).pack(side="right")
        tk.Label(c, text=vm_spec(v), font=app.f_t, fg=DIM, bg=CARD, anchor="w").pack(fill="x", padx=16)
        if why: fitwrap(tk.Label(c, text=why, font=app.f_s, fg=BAD if code in ("exp", "warn") else WARN, bg=CARD, anchor="w", wraplength=460, justify="left")).pack(fill="x", padx=16, pady=(2, 0))
        if v.get("until") and left_secs(v["until"]) > 0:
            tk.Label(c, text="⏱ " + fmt_left(v["until"]), font=app.f_s, fg=WARN if left_secs(v["until"]) < 86400 else DIM, bg=CARD, anchor="w").pack(fill="x", padx=16, pady=(2, 0))
        bar = tk.Frame(c, bg=CARD); bar.pack(fill="x", padx=16, pady=(10, 13))
        dk = pid in docked
        b = app.btn(bar, L("▶  Đang mở", "▶  Open now") if dk else "▶  " + L("Điều khiển", "Control"), lambda i=pid: app.open_pc(i, vm=True), padx=18, pady=8)
        b.pack(side="left")
        if dk: b.config(bg="#2fd9a6", fg="#03261b")
        if not (pid and on): b.config(state="disabled", bg=LINE)
        mo = app.btn(bar, L("Khác ▾", "More ▾"), None, "ghost", padx=12, pady=8)
        mo.config(command=lambda q=v, w=mo: vm_more(app, q, data, w)); mo.pack(side="right")
        rb = app.btn(bar, L("⏱ Gia hạn", "⏱ Renew"), lambda q=v: VmRenewDlg(app, q), "ghost", pady=8); rb.pack(side="right", padx=(0, 6))
        if not v.get("until") or not vm_prices(v): rb.config(state="disabled")


class TopupDlg(Dlg):
    """Nạp tiền bằng chuyển khoản: tạo mã nạp (create_topup) → mã VietQR → tự kiểm tra 5 giây/lần, ngân hàng báo có là cộng số dư."""
    def __init__(self, app, need=0):
        super().__init__(app, "Nạp tiền", 600, 640)
        self.need = need; self.top = None
        self.loading()
        self.bg(lambda: (app.shop.site(), app.shop.profile(), wheel_fresh(app.auth), offers_fresh(app.auth)), self._loaded, lambda m: self.loading(m))   # 🎡 vòng quay + 🎁 ưu đãi

    def _loaded(self, r):
        tk = self.app.tk; self.site, self.prof = r[0], r[1]; self.clear()
        self.min = max(1000, int(num(self.site.get("minTop")) or 10000))
        amt = max(self.min, int(-(-self.need // 1000) * 1000)) if self.need > 0 else max(self.min, 50000)
        self.amt = amt
        self.label(self.body, "Nạp tiền vào tài khoản", self.app.f_h2).pack(fill="x", padx=18, pady=(16, 0))
        self.label(self.body, "Số dư hiện tại: " + vnd(self.prof.get("balance")) + (f"   ·   Cần thêm {vnd(self.need)}" if self.need > 0 else ""),
                   self.app.f_t, DIM).pack(fill="x", padx=18)
        self.whb = tk.Frame(self.body, bg=BG); self.whb.pack(fill="x", padx=18); wheel_banner(self, self.whb)   # 🎡 vòng quay may mắn
        self._offers_box()                                                   # 💰 ưu đãi khi nạp + 📱 dùng thử (SQL v35)
        f = self.section("Số tiền nạp", f"tối thiểu {vnd(self.min)}")
        items = sorted(set([a for a in TOP_AMTS if a >= self.min] + ([amt] if self.need > 0 else [])))
        self.ch = Chips(self.app, f, [(a, vnd(a)) for a in items], lambda: self.amt, lambda v: (setattr(self, "amt", v), self.x.delete(0, "end")), self.upd, wrap=3)
        self.ch.frame.pack(fill="x")
        line = tk.Frame(f, bg=BG); line.pack(fill="x", pady=(6, 0))
        self.label(line, "Số khác:", self.app.f_s, DIM).pack(side="left")
        self.x = tk.Entry(line, width=12, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat"); self.x.pack(side="left", padx=6, ipady=4)
        self.label(line, "đ", self.app.f_t, DIM).pack(side="left")
        def typed(_e=None):
            v = int(re.sub(r"\D", "", self.x.get()) or 0)
            if v: self.amt = v; self.upd()
        self.x.bind("<KeyRelease>", typed)
        self.wh = self.label(f, "", self.app.f_s, W_SKY, wraplength=540)      # 🎡 "Lệnh nạp này được +N lượt quay" (wheel_hint tự hiện / ẩn)
        self.oh = self.label(f, "", (FONT, 9, "bold"), OK, wraplength=540)   # 🎁 "Lần nạp này được tặng mã giảm N%" (offers_hint tự hiện / ẩn)
        self.label(self.body, "Chuyển khoản ngân hàng: quét mã QR bằng app ngân hàng bất kỳ, tiền tự cộng vào số dư sau khoảng 1 phút.",
                   self.app.f_s, DIM, wraplength=540).pack(fill="x", padx=18, pady=(14, 4))
        lk = self.label(self.body, "Nạp bằng USDT / LTC trên web ↗", self.app.f_s, ACC, cursor="hand2"); lk.pack(fill="x", padx=18)
        lk.bind("<Button-1>", lambda e: webbrowser.open(WEB + "/?topup=1"))
        ft = self.foot
        self.err = self.label(ft, "", self.app.f_s, BAD, wraplength=540); self.err.pack(fill="x", padx=16, pady=(8, 0))
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(4, 12))
        self.app.btn(bb, "Huỷ", self.close, "soft").pack(side="left")
        self.go = self.app.btn(bb, "Tạo mã chuyển khoản", self.make); self.go.pack(side="right")
        if not str(self.site.get("bankAcc") or "").strip():
            self.err.config(text="Shop chưa cài tài khoản ngân hàng — tạm thời nạp trên web."); self.go.config(state="disabled", bg=LINE)
        self.upd()

    def _offers_box(self):
        tk = self.app.tk; tc = offers_topup(); tr = offers_sec("trial"); my = OFFERS["my"] or {}
        trial = bool(tr and num(tr.get("need")) > 0)
        if not tc and not trial: return
        c = tk.Frame(self.body, bg=CARD, highlightbackground=LINE, highlightthickness=1); c.pack(fill="x", padx=18, pady=(8, 0))
        if tc:
            self.label(c, "💰 Nạp 1 lần — nhận 1 mã giảm giá cloud phone", (FONT, 10, "bold"), TXT).pack(fill="x", padx=12, pady=(8, 2))
            row = tk.Frame(c, bg=CARD); row.pack(fill="x", padx=12)
            for x in tc["levels"]:
                if not isinstance(x, dict): continue
                self.app.btn(row, f"Từ {vnd(x.get('min'))} → mã {int(num(x.get('pct')))}%", lambda v=int(num(x.get("min"))): self._pick_amt(v), "soft", padx=8, pady=3).pack(side="left", padx=(0, 6))
            self.label(c, f"Mỗi tài khoản nhận 1 mã (mức cao nhất của lần nạp) · dùng 1 lần · hạn {int(num(tc.get('days')) or 7)} ngày · chỉ cho cloud phone (thuê / gia hạn / nâng cấp).",
                       self.app.f_s, DIM, wraplength=530).pack(fill="x", padx=12, pady=(4, 0))
            if my.get("topup_got"):
                mine = next((x for x in (my.get("codes") or []) if isinstance(x, dict) and x.get("src") == "topup" and x.get("usable")), None)
                self.label(c, "🎫 " + ("Mã của bạn: " + code_label(mine) if mine else "Bạn đã nhận mã của đợt này rồi."), (FONT, 9, "bold"), OK).pack(fill="x", padx=12, pady=(2, 0))
        if trial:
            t = trial_my() or {}; h = int(num(tr.get("hours"))); dur = f"{h} giờ" if h > 0 else f"{int(num(tr.get('days')) or 1)} ngày"
            self.label(c, "📱 " + ("Bạn đã dùng thử 1 máy rồi." if t.get("used")
                                   else f"Bạn được dùng thử 1 cloud phone {dur} miễn phí — mở + Thuê máy, tích “Dùng thử MIỄN PHÍ”." if t.get("ok")
                                   else f"Nạp 1 lần từ {vnd(tr.get('need'))} → dùng thử 1 cloud phone {dur} miễn phí."),
                       self.app.f_s, TXT, wraplength=530).pack(fill="x", padx=12, pady=(6 if tc else 8, 0))
        tk.Frame(c, bg=CARD, height=8).pack()

    def _pick_amt(self, v):
        self.amt = max(self.min, int(v))
        try: self.x.delete(0, "end")
        except Exception: pass
        self.upd()

    def upd(self):
        self.ch.paint(); wheel_hint(self); offers_hint(self)
        if self.top is None and hasattr(self, "go") and str(self.site.get("bankAcc") or "").strip():
            ok = self.amt >= self.min
            self.err.config(text="" if ok else "Số tiền tối thiểu là " + vnd(self.min) + ".")
            self.go.config(text=f"Tạo mã chuyển khoản {vnd(self.amt)}", state="normal" if ok else "disabled", bg=ACC if ok else LINE)

    def make(self):
        if self.amt < self.min: return
        self.go.config(state="disabled", text="Đang tạo mã…"); a = self.amt
        def fail(m): self.err.config(text=m); self.upd()
        self.bg(lambda: self.app.auth.rpc("create_topup", {"p_amount": a}), self._pay, fail)

    def _pay(self, t):
        tk = self.app.tk; self.top = t or {}; self.clear(); self.win.title("Chuyển khoản " + vnd(self.top.get("amount")))
        bin_ = str(self.site.get("bankBin") or "970422"); acc = re.sub(r"\D", "", str(self.site.get("bankAcc") or ""))
        name = str(self.site.get("bankName") or ""); amount = int(num(self.top.get("amount"))); memo = str(self.top.get("memo") or "")
        wrap = tk.Frame(self.body, bg=BG); wrap.pack(fill="x", padx=18, pady=16)
        cv = tk.Canvas(wrap, bg="white", highlightthickness=0)
        try:
            import qrcodegen
            q = qrcodegen.QrCode.encode_text(vietqr(bin_, acc, amount, memo), qrcodegen.QrCode.Ecc.MEDIUM)
            n = q.get_size(); sc = max(3, 248 // (n + 8)); side = (n + 8) * sc
            cv.config(width=side, height=side)
            for y in range(n):
                for x in range(n):
                    if q.get_module(x, y): cv.create_rectangle((x + 4) * sc, (y + 4) * sc, (x + 5) * sc, (y + 5) * sc, fill="black", width=0)
        except Exception:
            log("qr:", traceback.format_exc()); cv.config(width=248, height=60, bg=CARD)
            cv.create_text(124, 30, text="Không tạo được mã QR —\nchuyển khoản theo thông tin bên cạnh", fill=TXT, font=self.app.f_s)
        cv.pack(side="left", anchor="n")
        info = tk.Frame(wrap, bg=BG); info.pack(side="left", fill="both", expand=True, padx=(16, 0))
        def row(lab, val, copy=None, big=False, col=TXT):
            r = tk.Frame(info, bg=BG); r.pack(fill="x", pady=3)
            self.label(r, lab, self.app.f_s, DIM).pack(fill="x")
            vr = tk.Frame(r, bg=BG); vr.pack(fill="x")
            self.label(vr, val, (FONT, 13 if big else 11, "bold"), col).pack(side="left")
            if copy: self.app.btn(vr, "Chép", lambda: self.copy(copy), "soft", padx=8, pady=2).pack(side="right")
        row("Ngân hàng", BANKS.get(bin_, bin_)); row("Số tài khoản", acc, acc); row("Chủ tài khoản", name)
        row("Số tiền", vnd(amount), str(amount)); row("Nội dung chuyển khoản (ghi ĐÚNG)", memo, memo, True, WARN)
        self.label(self.body, "Mở app ngân hàng → Quét mã QR: số tiền và nội dung tự điền. Chuyển tay thì ghi đúng nội dung ở trên, "
                              "nếu không tiền sẽ không tự cộng. Mã có hiệu lực 20 phút.", self.app.f_s, DIM, wraplength=540).pack(fill="x", padx=18)
        ft = self.foot
        self.state = self.label(ft, "⏳ Đang chờ ngân hàng báo có… (tự kiểm tra, không cần bấm gì)", (FONT, 10, "bold"), WARN, wraplength=540)
        self.state.pack(fill="x", padx=16, pady=(10, 0))
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        self.done_btn = self.app.btn(bb, "Đóng", self.close, "soft"); self.done_btn.pack(side="right")
        threading.Thread(target=self._poll, daemon=True).start()

    def copy(self, v):
        try: self.app.root.clipboard_clear(); self.app.root.clipboard_append(v)
        except Exception: pass
        if hasattr(self, "state") and self.state.winfo_exists(): self.state.config(text=f"Đã chép: {v}   ·   ⏳ vẫn đang chờ ngân hàng báo có…", fg=WARN)

    def _poll(self):
        t0, tid = time.time(), self.top.get("id")
        while self.alive and time.time() - t0 < 25 * 60:
            time.sleep(5)
            if not self.alive: return
            try: rows = self.app.auth.rest(f"topups?id=eq.{tid}&select=status,amount") or []
            except Exception: continue
            if rows and rows[0].get("status") == "done":
                amt = rows[0].get("amount"); self.app.ui(lambda: self._done(amt)); return
            if not rows and time.time() - t0 > 60:
                self.app.ui(lambda: self.alive and self.state.config(
                    text="Mã nạp này đã hết hạn. Nếu bạn đã chuyển tiền mà chưa được cộng, liên hệ hỗ trợ kèm nội dung chuyển khoản.", fg=BAD)); return
        if self.alive:
            self.app.ui(lambda: self.alive and self.state.config(
                text="Chưa thấy tiền về. Nếu đã chuyển đúng nội dung mà quá 15 phút chưa cộng, liên hệ hỗ trợ kèm nội dung chuyển khoản.", fg=BAD))

    def _done(self, amt):
        if not self.alive: return
        self.state.config(text=f"✓ Đã nhận {vnd(amt)} — số dư đã được cộng.", fg=OK)
        self.done_btn.config(text="Xong", bg=ACC)
        wheel_after_top(self, amt)                     # 🎡 lệnh nạp được lượt quay → nút Quay ngay
        offers_after_top(self, amt)                    # 🎁 mã vừa được tặng / lượt dùng thử vừa mở (SQL v35)
        self.app.refresh()


# ================= 🎡 VÒNG QUAY MAY MẮN (SQL v34d) — giống web / app Android: nạp 100.000đ = 2 lượt · mua lượt 15.000đ · 🍀 vé may mắn 20.000đ =================
# Máy chủ rút số (wheel_spin) → app chỉ quay hình tới ĐÚNG ô mã khách nhận. Lúc chưa quay: hiện số. Đang quay: ẩn hết số + màu ô (dấu ?)
# → kim dừng → cửa sổ mở quà: hộp quà rơi · rung · NỔ (nắp bay, chớp sáng, tia sáng, pháo giấy + bong bóng) → thẻ mã. Khách KHÔNG thấy tỷ lệ.
# Quay thêm có tính phí: luôn hỏi lại (giá + số dư còn lại) — máy chủ trừ tiền và quay trong CÙNG 1 lệnh.
# Máy chủ chưa chạy SQL v34c / admin tắt → wheel_status lỗi hoặc state off → ẩn hết, app như cũ.
import math

WHEEL = {"st": None, "t": 0.0, "dlg": None}
W_INK, W_PEARL, W_PEARL2, W_SUB, W_SKY = "#0b1433", "#f2f7ff", "#c9d7ee", "#b9c8ea", "#8fd0ff"
W_DEEP, W_CARD, W_FOOT, W_EDGE, W_TILE = "#0d1640", "#132160", "#0a1132", "#2a3a78", "#14205a"
W_REV = "#060b1d"

ERRORS.update({                                                  # 🎡 vòng quay may mắn (SQL v34c)
    "PROMO_NOT_YOURS": "Mã này là mã riêng của tài khoản khác — chỉ tài khoản được tặng mới dùng được.",
    "PROMO_DAY_LIMIT": "Hôm nay bạn đã dùng đủ số mã giảm giá cho phép — mai dùng tiếp nhé.",
    "cloudphone_switch_retry": "Máy chủ chưa bật nút thử lại — nhắn shop để được tạo lại máy.",
    "WHEEL_NO_SPIN": "Bạn đã hết lượt quay — nạp thêm để nhận lượt mới.", "WHEEL_NOT_STARTED": "Vòng quay chưa bắt đầu.",
    "WHEEL_ENDED": "Chương trình vòng quay đã kết thúc.", "WHEEL_OFF": "Vòng quay đang tạm tắt.", "WHEEL_EMPTY": "Vòng quay đã hết giải.",
    "WHEEL_NO_BUY": "Hiện không bán thêm lượt quay.", "WHEEL_PRICE_CHANGED": "Giá quay thêm vừa thay đổi — xem lại giá rồi bấm lại.",
    "WHEEL_NEED_TOPUP": "Nạp từ 100.000đ trong chương trình để được quay thêm.",
    "WHEEL_BUY_LIMIT": "Hôm nay bạn đã mua đủ số lượt quay thêm — mai quay tiếp nhé.",
    "WHEEL_DAY_MAX": "Hôm nay bạn đã quay đủ số lượt miễn phí tối đa — mai quay tiếp, lượt còn lại vẫn giữ nguyên.",   # SQL v51: tối đa 20 lượt miễn phí / ngày
    "WHEEL_TERMS_CHANGED": "Điều kiện mua lượt / vé vừa đổi — xem lại rồi bấm lại.", "WHEEL_NO_LUCKY": "Hiện không bán vé may mắn.",   # SQL v34d
})


def wheel_load(auth):
    """Đọc wheel_status (gọi ở luồng nền). Chưa chạy SQL v34c → None (ẩn mọi thứ); mất mạng / máy chủ lỗi tạm → giữ bản cũ."""
    try: s = auth.rpc("wheel_status")
    except ApiError as e:
        if e.code == 401: raise
        if e.code == 0 or e.code >= 500: WHEEL["t"] = time.time(); return WHEEL["st"]
        s = None
    except Exception: s = None
    WHEEL["st"] = s if isinstance(s, dict) and s.get("state") else None; WHEEL["t"] = time.time()
    return WHEEL["st"]

def wheel_fresh(auth, age=30.0):
    if time.time() - WHEEL["t"] > age: wheel_load(auth)
    return WHEEL["st"]

def wheel_live(s=None):
    s = WHEEL["st"] if s is None else s
    return bool(s and s.get("state") in ("on", "soon") and (s.get("prizes") or []))

def wheel_per(s=None): return max(1, int(num((s or WHEEL["st"] or {}).get("spins_per")) or 1))

def wheel_first(s=None):
    """(nạp bao nhiêu, được mấy lượt) cho câu 'Nạp 100.000đ = 2 lượt'."""
    s = s or WHEEL["st"] or {}
    per = max(1, int(num(s.get("per")) or 100000)); a = max(int(num(s.get("min"))), per)
    return a, (a // per) * wheel_per(s)

def wheel_spins_for(amount, s=None):
    s = s or WHEEL["st"]
    if not s or num(amount) < num(s.get("min")): return 0
    return int(num(amount) // max(1, int(num(s.get("per")) or 100000))) * wheel_per(s)

def wheel_top(s=None):
    pz = (s or WHEEL["st"] or {}).get("prizes") or []
    av = [p for p in pz if p.get("left") is None or num(p.get("left")) > 0]
    return max([int(num(p.get("pct"))) for p in (av or pz)] or [0])

def wheel_when(iso):
    d = parse_iso(iso)
    return d.astimezone().strftime("%H:%M %d/%m") if d else ""

def wheel_order(pz):
    """Xen kẽ giải nhỏ / giải lớn: 5 · 40 · 10 · 50 · 15 · 60 · 20 · 80 · 25 (giống web + app Android)."""
    a = sorted(pz or [], key=lambda p: num(p.get("pct"))); lo = [p for p in a if num(p.get("pct")) < 40]; hi = [p for p in a if num(p.get("pct")) >= 40]; out = []
    while lo or hi:
        if lo: out.append(lo.pop(0))
        if hi: out.append(hi.pop(0))
    return out

def wheel_rate(v):
    v = round(float(num(v)), 2)
    return (str(int(v)) if v == int(v) else f"{v:.2f}".rstrip("0")).replace(".", ",")

def wheel_pcts(a):
    """[5, 10] → "5% hoặc 10%"."""
    v = sorted({int(num(x)) for x in (a or [])})
    if not v: return ""
    return f"{v[0]}%" if len(v) == 1 else "%, ".join(str(x) for x in v[:-1]) + f"% hoặc {v[-1]}%"

def wheel_lucky(s=None):
    """🍀 vé may mắn (SQL v34d): {price, pool, rate, lo, hi, else} — rate = % trúng nhóm mức cao · None = không bán vé / SQL cũ."""
    s = s or WHEEL["st"] or {}
    pool = [{"pct": int(num(p.get("pct"))), "rate": float(num(p.get("rate")))} for p in (s.get("lucky_pool") or []) if isinstance(p, dict)]
    if num(s.get("lucky_price")) <= 0 or not pool: return None
    lo = min(p["pct"] for p in pool); up = [p for p in pool if p["pct"] > lo]; g = up or pool
    return {"price": int(num(s.get("lucky_price"))), "pool": pool, "rate": round(sum(p["rate"] for p in g), 2),
            "lo": min(p["pct"] for p in g), "hi": max(p["pct"] for p in g), "else": lo if up else None}

def wheel_lucky_line(k):
    rg = f"{k['lo']}%" if k["lo"] == k["hi"] else f"{k['lo']}–{k['hi']}%"
    return f"{wheel_rate(k['rate'])}% trúng mã {rg}" + (f" · còn lại mã {k['else']}%" if k["else"] is not None else "")

def wheel_luck_slices(s=None):
    """Mặt vé: các mức giải của vé lặp lại cho đủ ~8 ô."""
    k = wheel_lucky(s)
    if not k: return []
    out = []
    for _ in range(max(1, -(-8 // len(k["pool"])))):
        for p in k["pool"]:
            if len(out) < 12: out.append({"pct": p["pct"], "stock": None, "left": None})
    return out

def wheel_mix(c1, c2, t):
    """Pha 2 màu #rrggbb (Tk không có độ trong suốt)."""
    t = max(0.0, min(1.0, t)); a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]; b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))

def wheel_ease(t, x1=.12, y1=.67, x2=.06, y2=1.0):
    """cubic-bezier(.12,.67,.06,1) — đúng đường chậm dần của web / app Android."""
    if t <= 0: return 0.0
    if t >= 1: return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(32):
        u = (lo + hi) / 2
        if 3 * (1 - u) ** 2 * u * x1 + 3 * (1 - u) * u * u * x2 + u ** 3 < t: lo = u
        else: hi = u
    u = (lo + hi) / 2
    return 3 * (1 - u) ** 2 * u * y1 + 3 * (1 - u) * u * u * y2 + u ** 3

def wheel_scale(app):
    """Màn hình phóng to 125–150%: chữ Tk tự to theo, hình vẽ trên Canvas phải nhân theo cho cân."""
    try: return max(1.0, min(2.0, float(app.root.tk.call("tk", "scaling")) / (96 / 72)))
    except Exception: return 1.0

def wheel_open(app, parent=None):
    """Mở hộp vòng quay (đang mở rồi thì đưa lên trước, không mở 2 hộp)."""
    d = WHEEL.get("dlg")
    if d is not None and d.alive:
        try: d.win.deiconify(); d.win.lift(); d.win.focus_force()
        except Exception: pass
        return d
    WHEEL["dlg"] = d = WheelDlg(app, parent)
    return d

def wheel_icon(cv, m):
    """Vòng quay nhỏ trên thẻ (giống icon web)."""
    k = m / 48.0; c = 24 * k; r = 19 * k
    for i in range(8):
        col = W_PEARL if i % 4 == 1 else "#3d7bff" if i % 2 else "#1b2a63"
        cv.create_arc(c - r, c - r, c + r, c + r, start=90 - (i + .5) * 45, extent=45, fill=col, outline="#9eacc8", width=1)
    cv.create_oval(c - 21 * k, c - 21 * k, c + 21 * k, c + 21 * k, outline="#dfe6f2", width=max(2, round(3 * k)))
    cv.create_oval(c - 5.5 * k, c - 5.5 * k, c + 5.5 * k, c + 5.5 * k, fill="#2a5fe0", outline="#e9eef8", width=max(1, round(1.6 * k)))
    cv.create_polygon(c, 9 * k, c - 4 * k, 1.5 * k, c + 4 * k, 1.5 * k, fill="#eef3fb", outline=W_INK)

def wheel_banner(owner, holder):
    """Thẻ 🎡 ngay trong hộp Nạp tiền + màn danh sách máy (ẩn khi chưa chạy SQL / admin tắt / đã kết thúc)."""
    app = getattr(owner, "app", owner); tk = app.tk; sc = wheel_scale(app)
    try:
        for w in holder.winfo_children(): w.destroy()
        holder.configure(height=1)                         # khung rỗng thì Tk giữ chiều cao cũ → ép về 1 px
    except Exception: return
    s = WHEEL["st"]
    if not wheel_live(s): return
    a, n = wheel_first(s); left = int(num(s.get("left"))); soon = s.get("state") == "soon"; hot = not soon and left > 0
    sub = (f"Bắt đầu {wheel_when(s.get('starts_at'))} · nạp {vnd(a)} = {n} lượt quay" if soon
           else f"Bạn đang có {left} lượt quay — lượt nào cũng trúng 1 mã giảm giá" if hot
           else f"Nạp {vnd(a)} = {n} lượt quay" + (f" · mua lượt {vnd(s.get('price'))}" if num(s.get("price")) > 0 else "")
                + (f" · 🍀 vé may mắn {vnd(wheel_lucky(s)['price'])}" if wheel_lucky(s) else ""))
    f = tk.Frame(holder, bg=W_CARD, highlightbackground="#5a6c9c", highlightthickness=1); f.pack(fill="x", pady=(8, 0))
    b = app.btn(f, f"🎡 Quay ngay · {left}" if hot else "Xem giải" if soon else "🎡 Mở vòng quay",
                lambda: wheel_open(app, owner if isinstance(owner, Dlg) else None), "primary" if hot else "soft")
    if not hot: b.config(bg="#24357a", activebackground="#33489a")
    b.pack(side="right", padx=10, pady=8)
    m = int(44 * sc); ic = tk.Canvas(f, width=m, height=m, bg=W_CARD, highlightthickness=0); ic.pack(side="left", padx=(10, 0), pady=8)
    wheel_icon(ic, m)
    ic.bind("<Button-1>", lambda e: wheel_open(app, owner if isinstance(owner, Dlg) else None)); ic.configure(cursor="hand2")
    tx = tk.Frame(f, bg=W_CARD); tx.pack(side="left", fill="x", expand=True, padx=10, pady=8)
    tk.Label(tx, text=f"Vòng quay may mắn · mã giảm đến {wheel_top(s)}%", font=(FONT, 10, "bold"), fg=W_PEARL, bg=W_CARD, anchor="w").pack(fill="x")
    tk.Label(tx, text=sub, font=(FONT, 9), fg=W_SUB, bg=W_CARD, anchor="w", justify="left", wraplength=300).pack(fill="x")

def wheel_hint(dlg):
    """Dòng '🎡 Lệnh nạp này được +N lượt quay' dưới ô số tiền (hộp Nạp tiền)."""
    l = getattr(dlg, "wh", None)
    try:
        if l is None or not l.winfo_exists(): return
    except Exception: return
    s = WHEEL["st"]; t = ""
    if wheel_live(s):
        n = wheel_spins_for(getattr(dlg, "amt", 0), s); a, fn = wheel_first(s)
        t = (f"🎡 Vòng quay bắt đầu {wheel_when(s.get('starts_at'))} — lệnh nạp từ lúc đó mới được tính lượt quay." if s.get("state") == "soon"
             else f"🎡 Lệnh nạp này được +{n} lượt quay may mắn" if n > 0 else f"🎡 Nạp từ {vnd(a)} để được {fn} lượt quay may mắn")
    l.config(text=t)
    if t and not l.winfo_manager(): l.pack(fill="x", pady=(6, 0))
    elif not t and l.winfo_manager(): l.pack_forget()

def wheel_after_top(dlg, amt):
    """Nạp xong (hộp Nạp tiền): lệnh nạp được lượt quay → báo +N lượt + nút 🎡 Quay ngay. Lần làm mới sau đọc lại số lượt từ máy chủ."""
    s = WHEEL["st"]; WHEEL["t"] = 0.0
    n = wheel_spins_for(amt, s) if s and s.get("state") == "on" else 0
    if n <= 0 or not dlg.alive: return
    try:
        dlg.state.config(text=f"✓ Đã nhận {vnd(amt)} — số dư đã được cộng.   🎡 +{n} lượt quay may mắn!", fg=OK)
        app = dlg.app
        dlg.app.btn(dlg.done_btn.master, f"🎡 Quay ngay · +{n} lượt", lambda: (dlg.close(), wheel_open(app))).pack(side="right", padx=(0, 8))
    except Exception: log("wheel:", traceback.format_exc())


class WheelDlg(Dlg):
    """🎡 Hộp vòng quay: vẽ trên Canvas, quay tới đúng ô máy chủ báo, ẩn số khi quay, mở quà, quay thêm có hỏi lại, hướng dẫn, mã của tôi, thể lệ."""
    LO = ("#22337f", "#16236a"); LO_IN = ("#121c4f", "#0d1540"); MID, MID_IN = "#4a86ff", "#1f4bc4"; HI, HI_IN = "#f4f7fc", "#c2cfe8"
    GONE, GONE_IN = "#2c3352", "#1a1f36"; MYS = ("#1d2c74", "#283d9c"); MYS_IN = ("#0e1648", "#142060")
    LK = (("#ffe08a", "#7a5a10"), ("#5cf0c2", "#0d7a5f"), ("#20b98c", "#0a5546"), ("#11524a", "#062a28"))   # 🍀 mặt vé: cao nhất vàng → thấp nhất xanh đậm
    LK_MYS = ("#0f5a4a", "#137a63"); LK_MYS_IN = ("#04261f", "#073a30")

    def __init__(self, app, parent=None):
        self.sc = sc = wheel_scale(app)
        super().__init__(app, "🎡 Vòng quay may mắn", int(560 * sc), int(840 * sc), grow=False)       # hộp này tự nhân theo cỡ chữ (sc) rồi
        self.parent = parent; self.S = int(360 * sc)
        self.st = WHEEL["st"]; self.rot = 0.0; self.mys = False; self.busy = False; self.win_i = -1; self.pz = []; self.paid_any = False
        self.act = "spin"; self.rules_open = False; self.cv = None; self.t_bulb = 0; self.hub_on = False; self.bulb_ids = []; self.geo = None; self.luck = False
        self.win.configure(bg=W_DEEP); self.body.configure(bg=W_DEEP)                       # nền xanh sapphire sâu (giống web)
        scv = app.scrollers.get(str(self.win))
        if scv is not None: scv.configure(bg=W_DEEP); scv.master.configure(bg=W_DEEP)
        self.foot.configure(bg=W_FOOT, highlightbackground=W_EDGE)
        self.loading("Đang tải vòng quay…")
        self.bg(lambda: wheel_load(app.auth), self._loaded, lambda m: self.loading(m))

    def px(self, v): return int(v * self.sc)

    def close(self):
        if not self.alive: return
        paid, par = self.paid_any, self.parent
        super().close()
        if WHEEL.get("dlg") is self: WHEEL["dlg"] = None
        try: self.app._paint_wheel()
        except Exception: pass
        if par is not None and getattr(par, "alive", False):                               # mở từ hộp Nạp tiền → trả lại hộp đó
            try:
                if getattr(par, "whb", None) is not None: wheel_banner(par, par.whb)
                wheel_hint(par); par._grab()
            except Exception: pass
        if paid:
            try: self.app.refresh(quiet=True)
            except Exception: pass

    def _grab(self):
        if self.alive: super()._grab()

    def _loaded(self, s):
        self.st = s
        if not s:
            self.clear(); self.label(self.body, "Vòng quay chưa mở — quay lại sau nhé.", self.app.f_t, W_SUB).pack(padx=18, pady=30)
            self.app.btn(self.foot, "Đóng", self.close, "soft").pack(side="right", padx=16, pady=10); return
        self.build()

    # ---------------------------------------------------------------- bố cục
    def build(self):
        tk = self.app.tk; self.clear()
        hd = tk.Frame(self.body, bg=W_DEEP); hd.pack(fill="x", padx=18, pady=(16, 0))
        tk.Label(hd, text="Vòng quay may mắn", font=(FONT, 17, "bold"), fg=W_PEARL, bg=W_DEEP).pack(side="left")
        tk.Label(hd, text=" VIP ", font=(FONT, 8, "bold"), fg=W_INK, bg=W_PEARL2, padx=5, pady=1, pill=True).pack(side="left", padx=8, pady=(4, 0))
        self.left_l = tk.Label(hd, text="", font=(FONT, 10, "bold"), bg=W_DEEP, padx=12, pady=3, pill=True); self.left_l.pack(side="right")
        self.sub_l = self.label(self.body, "", self.app.f_s, W_SUB, wraplength=500); self.sub_l.pack(fill="x", padx=18, pady=(4, 0))
        self.cv = tk.Canvas(self.body, width=self.S, height=int(self.S * 1.07), bg=W_DEEP, highlightthickness=0); self.cv.pack(pady=(6, 0))
        self.cv.tag_bind("hub", "<Button-1>", lambda e: self.hub())
        self.cv.tag_bind("hub", "<Enter>", lambda e: self.cv.configure(cursor="hand2" if self.hub_on and not self.busy else ""))
        self.cv.tag_bind("hub", "<Leave>", lambda e: self.cv.configure(cursor=""))
        self.luck_f = tk.Frame(self.body, bg=W_DEEP); self.luck_f.pack(fill="x", padx=18, pady=(6, 0))     # 🍀 vé may mắn
        self.err_l = self.label(self.body, "", self.app.f_s, BAD, wraplength=500); self.err_l.pack(fill="x", padx=18)
        self.guide_f = tk.Frame(self.body, bg=W_DEEP); self.guide_f.pack(fill="x", padx=18, pady=(8, 0))
        self.mine_f = tk.Frame(self.body, bg=W_DEEP); self.mine_f.pack(fill="x", padx=18, pady=(12, 0))
        self.rules_b = self.label(self.body, "📜 Thể lệ  ▸", (FONT, 10, "bold"), W_PEARL, cursor="hand2"); self.rules_b.pack(fill="x", padx=18, pady=(12, 14))
        self.rules_b.bind("<Button-1>", lambda e: self.toggle_rules())
        self.rules_f = tk.Frame(self.body, bg=W_DEEP)
        bb = tk.Frame(self.foot, bg=W_FOOT); bb.pack(fill="x", padx=16, pady=10)
        self.app.btn(bb, "Đóng", self.close, "soft").pack(side="left")
        self.go = self.app.btn(bb, "Quay", self.main, padx=18, pady=10); self.go.config(font=(FONT, 11, "bold"))
        self.go.pack(side="right", fill="x", expand=True, padx=(10, 0))
        self.render(); self._bulbs()

    def render(self):
        s = self.st or {}; left = int(num(s.get("left"))); st = s.get("state", "off"); a, n = wheel_first(s); has = st == "on" and left > 0
        self.left_l.config(text=f"{left} lượt", fg=W_INK if has else "#cfe0ff", bg=W_PEARL if has else "#16205a")
        self.sub_l.config(text=(f"Bắt đầu {wheel_when(s.get('starts_at'))}. Nạp {vnd(a)} = {n} lượt quay." if st == "soon"
                                else f"Nạp {vnd(a)} = {n} lượt · lượt nào cũng trúng mã giảm giá · số dư {vnd(self.balance())}" if st == "on"
                                else "Chương trình đã kết thúc. Mã đã trúng vẫn dùng được đến hết hạn." if st == "ended"
                                else "Vòng quay đang tạm tắt. Mã đã trúng vẫn dùng được đến hết hạn."))
        if not self.busy: self.pz = wheel_luck_slices(s) if self.luck else wheel_order(s.get("prizes"))
        self.buttons(); self.draw(); self.fill_luck(); self.fill_guide(); self.fill_mine(); self.fill_rules()

    def fill_luck(self):
        tk = self.app.tk; f = self.luck_f
        for w in f.winfo_children(): w.destroy()
        s = self.st or {}; k = wheel_lucky(s)
        if not k or s.get("state") != "on": return
        c = tk.Frame(f, bg="#0f3d37", highlightbackground="#4fd6ad", highlightthickness=1); c.pack(fill="x")
        b = self.app.btn(c, "Dùng vé", self.ask_lucky, padx=14, pady=6)
        b.config(bg="#2fd9a6", fg="#03261b", activebackground="#5cf0c2", activeforeground="#03261b", state="disabled" if self.busy else "normal")
        b.pack(side="right", padx=10, pady=8)
        tk.Label(c, text="🍀", font=(FONT, 18), fg="#ffffff", bg="#0f3d37").pack(side="left", padx=(10, 6))
        tx = tk.Frame(c, bg="#0f3d37"); tx.pack(side="left", fill="x", expand=True, pady=8)
        tk.Label(tx, text=f"Vé may mắn · {vnd(k['price'])}", font=(FONT, 10, "bold"), fg="#dcfff2", bg="#0f3d37", anchor="w").pack(fill="x")
        tk.Label(tx, text=wheel_lucky_line(k), font=(FONT, 9), fg="#a9dcc9", bg="#0f3d37", anchor="w", justify="left", wraplength=330).pack(fill="x")

    def balance(self):
        s = self.st or {}
        if s.get("balance") is not None: return num(s.get("balance"))
        return num((getattr(self.app, "prof", None) or {}).get("balance"))

    def buttons(self):
        s = self.st or {}; left = int(num(s.get("left"))); st = s.get("state", "off"); a, n = wheel_first(s); dis = False; self.act = "spin"; kind = "primary"
        if self.busy: txt, dis = "Đang quay…", True
        elif st == "off": txt, dis = "Vòng quay đang tạm tắt", True
        elif st == "ended": txt, dis = "Chương trình đã kết thúc", True
        elif st == "soon": txt, dis = f"Bắt đầu lúc {wheel_when(s.get('starts_at'))}", True
        elif left > 0: txt = f"🎡 Quay ngay · còn {left} lượt"
        elif s.get("can_buy"): txt, self.act, kind = (f"➕ Quay thêm · {vnd(s.get('price'))}/lượt" if num(s.get("earned")) > 0 else f"➕ Mua lượt quay · {vnd(s.get('price'))}"), "buy", "pearl"
        elif num(s.get("price")) > 0 and s.get("qualified") and s.get("buy_left") == 0: txt, self.act, kind = "Hôm nay đã mua đủ lượt — nạp thêm để nhận lượt mới", "top", "soft"
        else: txt, self.act, kind = f"💳 Nạp {vnd(a)} để nhận {n} lượt quay", "top", "soft"
        bg = {"primary": ACC, "pearl": W_PEARL2, "soft": "#24357a"}[kind]
        try:
            self.go.config(text=txt, state="disabled" if dis else "normal", bg="#1c2550" if dis else bg, fg=W_INK if kind == "pearl" else TXT,
                           activebackground="#ffffff" if kind == "pearl" else "#4b8cff", activeforeground=W_INK if kind == "pearl" else TXT,
                           disabledforeground="#8f9bbd")
        except Exception: pass
        self.hub_on = not self.busy and not self.luck and st == "on" and (left > 0 or bool(s.get("can_buy")))

    def main(self):
        if self.act == "top": self.to_topup(); return
        if self.act == "buy": self.ask(); return
        self.spin(False)

    def to_topup(self, need=0):
        par = self.parent
        self.close()
        if par is not None and getattr(par, "alive", False) and isinstance(par, TopupDlg): return    # đang ở hộp Nạp tiền rồi
        self.app.open_topup(need)

    def hub(self):
        s = self.st or {}
        if self.busy or not self.hub_on: return
        if int(num(s.get("left"))) > 0: self.spin(False)
        elif s.get("can_buy"): self.ask()

    def ask(self):
        """Quay thêm có tính phí: LUÔN hỏi lại, ghi rõ giá + số dư còn lại. Thiếu tiền → mời nạp thêm."""
        import tkinter.messagebox as mb
        s = self.st or {}; price = int(num(s.get("price"))); bal = self.balance()
        if self.busy or price <= 0 or not self.alive: return
        if bal < price:
            if mb.askyesno("Số dư chưa đủ", f"Quay thêm 1 lượt giá {vnd(price)} — số dư của bạn còn {vnd(bal)}.\n\nNạp thêm để quay tiếp?", parent=self.win):
                self.to_topup(price - bal)
            return
        more = "" if s.get("buy_left") is None else f"\nHôm nay còn mua được {int(num(s.get('buy_left')))} lượt / vé."
        note = "" if s.get("paid_max") is None else (f"🎯 Lượt mua chỉ trúng mã {wheel_pcts(s.get('paid_pcts'))} — mã lớn hơn có ở lượt nạp tiền"
                                                     + (" và 🍀 vé may mắn" if wheel_lucky(s) else "") + ".\n\n")
        if mb.askyesno("Quay thêm 1 lượt?" if num(s.get("earned")) > 0 else "Mua 1 lượt quay?",
                       f"{note}Trừ {vnd(price)} vào số dư · còn lại {vnd(bal - price)}.{more}\n\nTrả {vnd(price)} và quay?", parent=self.win):
            self.spin(True)

    def ask_lucky(self):
        """🍀 Dùng vé: LUÔN hỏi lại, ghi đủ từng mức giải + tỷ lệ, giá, số dư còn lại."""
        import tkinter.messagebox as mb
        s = self.st or {}; k = wheel_lucky(s); bal = self.balance()
        if self.busy or not k or s.get("state") != "on" or not self.alive: return
        if s.get("can_lucky") is False:
            mb.showinfo("Vé may mắn", "Hôm nay bạn đã mua đủ số lượt / vé — mai quay tiếp nhé.", parent=self.win); return
        if bal < k["price"]:
            if mb.askyesno("Số dư chưa đủ", f"Vé may mắn giá {vnd(k['price'])} — số dư của bạn còn {vnd(bal)}.\n\nNạp thêm để dùng vé?", parent=self.win):
                self.to_topup(k["price"] - bal)
            return
        odds = "\n".join(f"   Mã {p['pct']}% · {wheel_rate(p['rate'])}%" for p in sorted(k["pool"], key=lambda x: -x["pct"]))
        more = "" if s.get("buy_left") is None else f"\nHôm nay còn mua được {int(num(s.get('buy_left')))} lượt / vé."
        if mb.askyesno("🍀 Dùng 1 vé may mắn?", f"Giải của vé (tỷ lệ công khai):\n{odds}\n\nTrừ {vnd(k['price'])} vào số dư · còn lại {vnd(bal - k['price'])}.{more}\n\nTrả {vnd(k['price'])} và quay?",
                       parent=self.win):
            self.spin(True, lucky=True)

    # ---------------------------------------------------------------- quay
    def spin(self, pay=False, lucky=False):
        s = self.st
        if self.busy or not s or s.get("state") != "on" or not self.alive: return
        left = int(num(s.get("left"))); k = wheel_lucky(s) if lucky else None
        if lucky and not k: return
        if not lucky and left <= 0 and not pay:
            if s.get("can_buy"): self.ask()
            return
        self.luck = lucky; self.pz = wheel_luck_slices(s) if lucky else wheel_order(s.get("prizes"))
        self.busy = True; self.mys = True; self.win_i = -1; self.err_l.config(text="", fg=D_BAD); self.buttons(); self.draw(); self.fill_luck()   # ẨN hết số + màu ô
        if lucky: args = {"p_lucky": True, "p_price": k["price"], "p_terms": s.get("terms")}
        elif left > 0: args = {}                                                            # còn lượt miễn phí → máy chủ dùng lượt đó, không trừ tiền
        else:
            args = {"p_pay": True, "p_price": int(num(s.get("price")))}
            if s.get("terms"): args["p_terms"] = s.get("terms")                             # SQL cũ (chưa có terms) → gửi như bản 3
        self.bg(lambda: self.app.auth.rpc("wheel_spin", args), self._spun, self._fail)

    def _fail(self, m):
        self.busy = False; self.mys = False; self.luck = False; self.err_l.config(text=m, fg=D_BAD); self.render()
        self.bg(lambda: wheel_load(self.app.auth), lambda s: self._reloaded(s))                 # giá đổi / hết lượt… → đọc lại

    def _reloaded(self, s):
        if s: self.st = s
        if not self.busy: self.render()

    def _spun(self, r):
        if not isinstance(r, dict) or not r.get("code"): return self._fail("Vòng quay đã hết giải.")
        if num(r.get("paid")) > 0:
            self.paid_any = True
            p = getattr(self.app, "prof", None)
            if isinstance(p, dict): p["balance"] = r.get("balance")
            try:
                if getattr(self.app, "bal", None) is not None and self.app.bal.winfo_exists():
                    self.app.bal.config(text=vnd(r.get("balance")) + (f"  · CTV −{int(num(p.get('ctv_discount')))}%" if isinstance(p, dict) and is_ctv(p) else ""))
            except Exception: pass
        r["lucky"] = self.luck
        ks = [i for i, p in enumerate(self.pz) if num(p.get("pct")) == num(r.get("pct"))]                         # kim dừng đúng ô mã khách NHẬN
        if not ks: ks = [i for i, p in enumerate(self.pz) if num(p.get("pct")) == num(r.get("drawn"))] or [0]
        k = ks[secrets.randbelow(len(ks))]                                                                         # mặt vé: ô trùng → chọn ngẫu nhiên 1 ô
        seg = 360.0 / max(1, len(self.pz)); want = (-k * seg + (secrets.randbelow(1000) / 1000 - .5) * seg * .6) % 360; cur = self.rot % 360
        self.r0, self.r1, self.t0, self.dur, self.res, self.k = self.rot, self.rot + 360 * 8 + ((want - cur) % 360), time.time(), 5.6, r, k
        self._frame()

    def _frame(self):
        if not self.alive: return
        t = min(1.0, (time.time() - self.t0) / self.dur)
        self.rot = self.r0 + (self.r1 - self.r0) * wheel_ease(t); self.draw_disc()
        if t < 1: self.win.after(15, self._frame); return
        self.rot = self.r1; self.busy = False; self.win_i = self.k; r = self.res; s = self.st
        if s is not None:
            s["left"] = r.get("left", 0)
            if "buy_left" in r: s["buy_left"] = r.get("buy_left")
            if r.get("balance") is not None: s["balance"] = r.get("balance")
            if s.get("buy_left") == 0: s["can_buy"] = False; s["can_lucky"] = False
            self.render()
        self.win.after(380, lambda: self.alive and RevealWin(self, r))
        self.bg(lambda: wheel_load(self.app.auth), lambda s2: self._reloaded(s2))

    def after_reveal(self, what):
        if not self.alive: return
        self.mys = False; self._grab()                                   # hết bất ngờ → hiện lại số, ô vừa trúng sáng viền
        if self.luck: self.luck = False; self.win_i = -1; self.render()  # xong vé may mắn → về mặt vòng chính
        else: self.draw()
        if what == "again": self.spin(False)
        elif what == "buy": self.ask()
        elif what == "lucky": self.ask_lucky()

    # ---------------------------------------------------------------- vẽ (nền + đĩa quay + viền/đèn/kim/núm)
    def draw(self):
        cv = self.cv
        if cv is None or not cv.winfo_exists(): return
        cv.delete("all"); k = self.S / 200.0; cx, cy, R = 100 * k, 108 * k, 85 * k; self.geo = (k, cx, cy, R)
        for x, y, r in ((12, 9, 1), (186, 14, 1), (172, 46, 1.4), (20, 60, 1), (190, 92, 1), (8, 150, 1.2), (192, 168, 1), (28, 196, 1)):
            cv.create_oval(x * k - r, y * k - r, x * k + r, y * k + r, fill="#cfe0ff", outline="")              # sao lấp lánh
        for i in range(8, 0, -1):                                                                          # quầng sáng sân khấu
            rr = R + 20 * k * i / 8; cv.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, fill=wheel_mix(W_DEEP, "#1d3a8c", (8 - i) / 8 * .85), outline="")
        cv.create_oval(cx - 70 * k, cy + 92 * k, cx + 70 * k, cy + 104 * k, fill="#091033", outline="")         # bóng đổ dưới chân
        self.draw_disc(); O = ("over",)
        for i, col in enumerate(("#0b1233", "#8e9cb6", "#c8d2e3", "#f4f7fc", "#e3e9f4", "#b8c4d9", "#dfe6f2", "#9eabc4", "#0b1233")):   # viền bạch kim
            rr = R + (i * 1.5 + .5) * k; cv.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, outline=col, width=max(1, round(1.6 * k)), tags=O)
        self.bulb_ids = []
        for i in range(24):                                                                                # 24 bóng đèn: quầng vàng + lõi trắng
            a = math.radians(i * 15); x, y = cx + 91.5 * k * math.sin(a), cy - 91.5 * k * math.cos(a); r1, r2 = 3.4 * k, 2.1 * k
            self.bulb_ids.append((cv.create_oval(x - r1, y - r1, x + r1, y + r1, fill="#ffe6a0", outline="", tags=O),
                                  cv.create_oval(x - r2, y - r2, x + r2, y + r2, fill="#fffdf4", outline="#f0c35a", tags=O)))
        cv.create_polygon(cx, 31 * k, cx - 8 * k, 11 * k, cx + 8 * k, 11 * k, fill="#dfe6f2", outline=W_INK, width=1, tags=O)   # kim bạch kim + đá sapphire
        cv.create_line(cx, 29 * k, cx - 5.5 * k, 13 * k, fill="#ffffff", tags=O)
        cv.create_oval(cx - 7.5 * k, 1 * k, cx + 7.5 * k, 16 * k, fill="#eef3fb", outline=W_INK, width=1, tags=O)
        cv.create_oval(cx - 4 * k, 4.5 * k, cx + 4 * k, 12.5 * k, fill="#3d7bff", outline="#132c90", tags=O)
        cv.create_oval(cx - 2.2 * k, 5.6 * k, cx - .4 * k, 7.4 * k, fill="#ffffff", outline="", tags=O)
        on = self.hub_on and not self.busy; H = ("over", "hub")
        if on: cv.create_oval(cx - 36 * k, cy - 36 * k, cx + 36 * k, cy + 36 * k, outline="#6f9cff", width=max(2, round(2.4 * k)), tags=O)
        for rr, col in ((33, "#0b1233"), (31.5, "#8e9cb6"), (29.5, "#e9eef8"), (26, "#c6d1e6"), (24, "#0d2170"), (20, "#1b3fae"), (15, "#3d7bff")):  # núm QUAY
            cv.create_oval(cx - rr * k, cy - rr * k, cx + rr * k, cy + rr * k, fill=col if on or rr > 24 else wheel_mix(col, "#2a3150", .55), outline="", tags=H)
        cv.create_oval(cx - 12 * k, cy - 16 * k, cx - 2 * k, cy - 9 * k, fill="#9cc0ff" if on else "#5f6f95", outline="", tags=H)
        cv.create_text(cx, cy + .5 * k, text="QUAY", font=(FONT, -int(10.5 * k), "bold"), fill="#ffffff" if on else "#aab4cf", tags=H)

    def draw_disc(self):
        cv = self.cv
        if cv is None or self.geo is None or not cv.winfo_exists(): return
        k, cx, cy, R = self.geo; cv.delete("disc"); T = ("disc",)
        n = max(1, len(self.pz)); seg = 360.0 / n; lo = 0
        ranks = sorted({int(num(p.get("pct"))) for p in self.pz}, reverse=True) if self.luck else []
        def lkr(pct): r_ = ranks.index(pct); return 3 if r_ == len(ranks) - 1 and len(ranks) > 1 else min(2, r_)
        for i, p in enumerate(self.pz):
            pct = int(num(p.get("pct"))); gone = p.get("left") is not None and num(p.get("left")) == 0
            if self.mys and self.luck: c1, c2 = self.LK_MYS[i % 2], self.LK_MYS_IN[i % 2]
            elif self.luck: c1, c2 = self.LK[lkr(pct)]
            elif self.mys: c1, c2 = self.MYS[i % 2], self.MYS_IN[i % 2]
            elif gone: c1, c2 = self.GONE, self.GONE_IN
            elif pct >= 40: c1, c2 = self.HI, self.HI_IN
            elif pct >= 20: c1, c2 = self.MID, self.MID_IN
            else: c1, c2 = self.LO[lo % 2], self.LO_IN[lo % 2]; lo += 1
            st = 90 - ((i - .5) * seg + self.rot) - seg                    # ô i: giữa ô ở góc i·seg + rot, tính theo chiều kim đồng hồ từ 12 giờ
            for rr, t in ((R, 0), (R * .89, .2), (R * .78, .4), (R * .67, .6), (R * .56, .8), (R * .45, 1)):
                cv.create_arc(cx - rr, cy - rr, cx + rr, cy + rr, start=st, extent=seg, fill=wheel_mix(c1, c2, t), outline="", style="pieslice", tags=T)
        for i in range(n):                                                 # vạch chia + đinh tán
            a = math.radians((i - .5) * seg + self.rot)
            cv.create_line(cx, cy, cx + R * math.sin(a), cy - R * math.cos(a), fill="#b9c6de", width=1, tags=T)
            b = math.radians((i + .5) * seg + self.rot); x, y = cx + 80 * k * math.sin(b), cy - 80 * k * math.cos(b)
            cv.create_oval(x - 1.6 * k, y - 1.6 * k, x + 1.6 * k, y + 1.6 * k, fill=W_PEARL, outline=W_INK, tags=T)
        if not self.mys and 0 <= self.win_i < n:                           # ô vừa trúng: viền sáng
            st = 90 - ((self.win_i - .5) * seg + self.rot) - seg
            cv.create_arc(cx - R + 2, cy - R + 2, cx + R - 2, cy + R - 2, start=st, extent=seg, outline="#ffffff", width=max(2, round(1.8 * k)), style="pieslice", tags=T)
        fs = -int(15.5 * k * (1 if n <= 8 else .92 if n <= 10 else .8))
        for i, p in enumerate(self.pz):
            pct = int(num(p.get("pct"))); gone = p.get("left") is not None and num(p.get("left")) == 0; a = i * seg + self.rot; ar = math.radians(a)
            ang = (-a) % 360
            if self.mys:
                x, y = cx + 54 * k * math.sin(ar), cy - 54 * k * math.cos(ar)
                cv.create_text(x, y, text="?", angle=ang, font=(FONT, -int(19 * k), "bold"), fill="#dfe9ff", tags=T)
                continue
            rr = 58 * k if gone else 54 * k; x, y = cx + rr * math.sin(ar), cy - rr * math.cos(ar)
            ink = ("#2a1c00" if lkr(pct) == 0 else "#effff9") if self.luck else "#6f7da3" if gone else W_INK if pct >= 40 else "#eef4ff"
            cv.create_text(x, y, text=f"{pct}%", angle=ang, font=(FONT, fs, "bold"), fill=ink, tags=T)
            if gone:
                x2, y2 = cx + 42 * k * math.sin(ar), cy - 42 * k * math.cos(ar)
                cv.create_text(x2, y2, text="HẾT", angle=ang, font=(FONT, -int(7 * k), "bold"), fill="#8a95b8", tags=T)
        cv.tag_raise("over")

    def _bulbs(self):
        """Đèn viền: lúc chờ nhấp nháy chậm, lúc quay chạy đuổi nhanh."""
        if not self.alive or self.cv is None or not self.cv.winfo_exists(): return
        self.t_bulb += 1; fast = self.busy
        for i, (h, c) in enumerate(self.bulb_ids):
            lit = ((self.t_bulb + i) % 2 == 0) if fast else ((self.t_bulb // 5 + i) % 2 == 0)
            try:
                self.cv.itemconfig(h, fill="#ffe6a0" if lit else "#c6cfdf")
                self.cv.itemconfig(c, fill="#fffdf4" if lit else "#7c8496", outline="#f0c35a" if lit else "#5f677a")
            except Exception: return
        self.win.after(90 if fast else 130, self._bulbs)

    # ---------------------------------------------------------------- hướng dẫn · mã của tôi · thể lệ
    def fill_guide(self):
        tk = self.app.tk; f = self.guide_f
        for w in f.winfo_children(): w.destroy()
        s = self.st or {}; a, n = wheel_first(s); sp = wheel_per(s); days = int(num(s.get("days")) or 7)
        self.label(f, "📖 Hướng dẫn chơi", (FONT, 11, "bold"), W_PEARL).pack(fill="x", pady=(0, 4))
        steps = [("💳", f"Nạp {vnd(a)} = {n} lượt", f"Cứ {vnd(s.get('per'))} nạp được {sp} lượt quay miễn phí. Nạp ngân hàng hay crypto đều tính."),
                 ("🎡", "Bấm QUAY", "Đang quay, số trên vòng ẩn hết. Kim dừng là hộp quà nổ ra mã của bạn."),
                 ("🏷", "Dùng mã khi thanh toán", f"Nhập ở ô 🏷️ Mã giảm giá khi thuê / gia hạn máy. Mã dùng 1 lần, hạn {days} ngày.")]
        if num(s.get("price")) > 0:
            steps.append(("➕", f"Mua lượt {vnd(s.get('price'))}",
                          ("Hết lượt miễn phí vẫn quay tiếp được." if s.get("need_topup") else f"Không cần nạp đủ {vnd(a)} — có số dư là mua được.")
                          + (f" Lượt mua trúng mã {wheel_pcts(s.get('paid_pcts'))}." if s.get("paid_max") is not None else "") + " Luôn hỏi lại trước khi trừ tiền."))
        k = wheel_lucky(s)
        if k: steps.append(("🍀", f"Vé may mắn {vnd(k['price'])}", wheel_lucky_line(k) + ". Vòng đổi sang mặt vé riêng, trừ vào số dư, luôn hỏi lại trước khi trừ."))
        grid = tk.Frame(f, bg=W_DEEP); grid.pack(fill="x")
        for i, (ic, t, d) in enumerate(steps):
            c = tk.Frame(grid, bg=W_TILE, highlightbackground=W_EDGE, highlightthickness=1)
            c.grid(row=i // 2, column=i % 2, sticky="nsew", padx=(0, 4) if i % 2 == 0 else (4, 0), pady=3)
            tk.Label(c, text=ic, font=(FONT, 12), fg="#ffffff", bg="#2f66ec", width=2).pack(side="left", anchor="n", padx=8, pady=8)
            tx = tk.Frame(c, bg=W_TILE); tx.pack(side="left", fill="both", expand=True, pady=6, padx=(0, 8))
            tk.Label(tx, text=t, font=(FONT, 9, "bold"), fg="#ffffff", bg=W_TILE, anchor="w", justify="left", wraplength=185).pack(fill="x")
            tk.Label(tx, text=d, font=(FONT, 8), fg=W_SUB, bg=W_TILE, anchor="w", justify="left", wraplength=185).pack(fill="x")
        grid.grid_columnconfigure(0, weight=1, uniform="g"); grid.grid_columnconfigure(1, weight=1, uniform="g")
        self.label(f, "🌐 Chơi được cả trên web (vòng quay ngay trang chủ) và app Android (bản tải từ web). "
                      "Lượt quay, vé và mã dùng chung cho cả tài khoản.", self.app.f_s, W_SUB, wraplength=500).pack(fill="x", pady=(6, 0))

    def fill_mine(self):
        tk = self.app.tk; f = self.mine_f
        for w in f.winfo_children(): w.destroy()
        cs = (self.st or {}).get("codes") or []
        self.label(f, "🎟 Mã của tôi", (FONT, 11, "bold"), W_PEARL).pack(fill="x", pady=(0, 4))
        if not cs: self.label(f, "Mã bạn quay trúng sẽ nằm ở đây.", self.app.f_s, W_SUB).pack(fill="x"); return
        now = now_utc()
        for c in cs[:12]:
            exp = parse_iso(c.get("expires_at")); used = bool(c.get("used")); act = c.get("active", True) is not False; gone = exp is not None and exp <= now
            live = not used and act and not gone
            st = ("Đã dùng" if used else "Đã tắt" if not act else "Hết hạn" if gone else "Dùng được đến " + (exp.astimezone().strftime("%H:%M %d/%m") if exp else ""))
            if c.get("lucky"): st += f"  ·  🍀 vé {vnd(c.get('paid'))}"
            elif num(c.get("paid")) > 0: st += f"  ·  lượt mua {vnd(c.get('paid'))}"
            if live and c.get("share"): st += "  ·  🤝 tặng bạn bè được"
            r = tk.Frame(f, bg="#111b4c", highlightbackground="#26345f", highlightthickness=1); r.pack(fill="x", pady=2)
            big = num(c.get("pct")) >= 40
            tk.Label(r, text=f"{int(num(c.get('pct')))}%", font=(FONT, 10, "bold"), fg=W_INK if big else "#ffffff",
                     bg=(W_PEARL2 if big else "#2f66ec") if live else "#2c3352", width=5).pack(side="left", padx=8, pady=6)
            if live: self.app.btn(r, "Chép", lambda v=str(c.get("code")): self.copy(v), "soft", padx=10, pady=2).pack(side="right", padx=8)
            tx = tk.Frame(r, bg="#111b4c"); tx.pack(side="left", fill="x", expand=True)
            tk.Label(tx, text=str(c.get("code")), font=("Consolas", 10, "bold"), fg="#ffffff" if live else "#7f8bab", bg="#111b4c", anchor="w").pack(fill="x")
            tk.Label(tx, text=st, font=(FONT, 8), fg=W_SUB if live else "#6c779a", bg="#111b4c", anchor="w").pack(fill="x")

    def copy(self, v):
        try: self.app.root.clipboard_clear(); self.app.root.clipboard_append(v)
        except Exception: pass
        try: self.err_l.config(text=f"✓ Đã chép mã {v}", fg=D_OK)
        except Exception: pass

    def toggle_rules(self):
        self.rules_open = not self.rules_open
        self.rules_b.config(text="📜 Thể lệ  " + ("▾" if self.rules_open else "▸"))
        if self.rules_open: self.rules_f.pack(fill="x", padx=18, pady=(0, 16), after=self.rules_b)
        else: self.rules_f.pack_forget()

    def fill_rules(self):
        f = self.rules_f
        for w in f.winfo_children(): w.destroy()
        s = self.st or {}; sp = wheel_per(s); per = int(num(s.get("per")) or 100000); mn = vnd(s.get("min")); wl = 500
        lines = [f"⏰ Thời gian: từ {wheel_when(s.get('starts_at'))}" + (f" đến {wheel_when(s.get('ends_at'))}." if s.get("ends_at") else " đến khi có thông báo kết thúc."),
                 f"💳 Mỗi lệnh nạp thành công từ {mn} trong thời gian chương trình: cứ {vnd(per)} = {sp} lượt quay (ví dụ nạp {vnd(per * 2.5)} = {2 * sp} lượt). "
                 "Tính nạp ngân hàng và crypto; nạp qua Google Play không tính lượt."]
        if num(s.get("price")) > 0:
            lines.append(f"➕ Mua lượt: {vnd(s.get('price'))}/lượt, trừ vào số dư" + (f", dành cho tài khoản đã nạp từ {mn} trong chương trình" if s.get("need_topup") else "")
                         + (f", tối đa {int(num(s.get('buy_max')))} lượt mua + vé/ngày" if num(s.get("buy_max")) > 0 else "") + "."
                         + (f" Lượt mua chỉ trúng mã {wheel_pcts(s.get('paid_pcts'))}; mã lớn hơn có ở lượt nạp tiền" + (" và vé may mắn" if wheel_lucky(s) else "") + "."
                            if s.get("paid_max") is not None else "") + " Luôn hỏi lại trước khi trừ tiền.")
        k = wheel_lucky(s)
        if k:
            odds = " · ".join(f"mã {p['pct']}%: {wheel_rate(p['rate'])}%" for p in sorted(k["pool"], key=lambda x: -x["pct"]))
            lines.append(f"🍀 Vé may mắn: {vnd(k['price'])}/vé = 1 lượt quay riêng (không dùng lượt miễn phí), trừ vào số dư. Tỷ lệ công khai: {odds}. Mã từ vé không giới hạn số lượng.")
        lines += [f"🎟 Lượt nào cũng trúng 1 mã giảm giá: dùng 1 lần cho 1 đơn, hạn {int(num(s.get('days')) or 7)} ngày, " + ("giữ dùng sau hoặc tặng bạn bè dùng đều được" if s.get("share") else "chỉ tài khoản quay trúng dùng được")
                  + (f", giảm tối đa {vnd(s.get('max_disc'))}" if num(s.get("max_disc")) > 0 else "") + ".",
                  "🎲 Kết quả quay hoàn toàn ngẫu nhiên do máy chủ quyết định. Mỗi ô có tỷ lệ trúng khác nhau — giải càng lớn càng hiếm. "
                  "Giải có số lượng giới hạn; ô ghi HẾT là đã có người trúng hết."]
        for t in lines: self.label(f, t, self.app.f_s, W_SUB, wraplength=wl).pack(fill="x", pady=2)
        tb = self.app.tk.Frame(f, bg=W_TILE, highlightbackground=W_EDGE, highlightthickness=1); tb.pack(fill="x", pady=(6, 0))
        for p in sorted(s.get("prizes") or [], key=lambda x: -num(x.get("pct"))):
            r = self.app.tk.Frame(tb, bg=W_TILE); r.pack(fill="x", padx=10, pady=1)
            self.label(r, f"Mã giảm {int(num(p.get('pct')))}%", self.app.f_s, TXT).pack(side="left")
            self.label(r, "Không giới hạn" if p.get("stock") is None else f"{int(num(p.get('stock')))} giải · còn {int(num(p.get('left')))}", self.app.f_s, W_SUB).pack(side="right")


class RevealWin:
    """Cửa sổ mở quà: nền sapphire sâu · hộp quà rơi, rung, NỔ (nắp bay, chớp sáng, tia sáng xoay, pháo giấy rơi + bong bóng bay) → thẻ mã."""

    def __init__(self, dlg, r):
        app = dlg.app; tk = app.tk; self.sc = sc = dlg.sc; self.W, self.H = int(460 * sc), int(620 * sc)
        self.dlg = dlg; self.r = r; self.alive = True; self.big = num(r.get("pct")) >= 40
        self.win = w = tk.Sheet(dlg.win, self.W, self.H, bg=W_REV); w.title("🎁 Chúc mừng!"); w.configure(bg=W_REV); w.resizable(False, False)   # 17/11d: lớp phủ trong trang
        dlg.win.update_idletasks()
        x = dlg.win.winfo_rootx() + (dlg.win.winfo_width() - self.W) // 2; y = dlg.win.winfo_rooty() + 20
        w.geometry(f"{self.W}x{self.H}+{max(0, x)}+{max(0, y)}"); w.transient(dlg.win)
        w.protocol("WM_DELETE_WINDOW", self.close); w.bind("<Escape>", lambda e: self.close())
        self.cv = cv = tk.Canvas(w, width=self.W, height=self.H, bg=W_REV, highlightthickness=0); cv.pack(fill="both", expand=True)
        cx, cy = self.W / 2, self.H * .46
        for i in range(18, 0, -1):                                          # nền: quầng xanh sâu ở giữa (radial-gradient #16327a → #060b1d)
            rr = (14 + i * 22) * sc; cv.create_oval(cx - rr * 1.05, cy - rr * .92, cx + rr * 1.05, cy + rr * .92, fill=wheel_mix("#16327a", W_REV, i / 18), outline="")
        self.rays = [cv.create_polygon(cx, cy, cx, cy, cx, cy, fill="#16327a", outline="", state="hidden") for _ in range(18)]
        self.flash = cv.create_oval(cx, cy, cx, cy, fill="#ffffff", outline="", state="hidden")
        self.waves = [cv.create_oval(cx, cy, cx, cy, outline="#ffffff", width=1, state="hidden") for _ in range(2)]
        self.card = self.make_card(); self.card_id = None
        self.parts = []; self.t0 = time.time(); self.tb = None; self.cx, self.cy = cx, cy
        cv.bind("<Button-1>", self._bg_click)
        w.after(60, self._grab); self._frame()

    def _grab(self):
        try: self.win.grab_set(); self.win.focus_force()
        except Exception: pass

    def _bg_click(self, e):
        if self.tb is not None and (time.time() - self.tb) > .8: self.close("done")      # bấm ra ngoài thẻ (sau khi thẻ hiện) = Xong

    def make_card(self):
        tk = self.dlg.app.tk; r = self.r; big = self.big; app = self.dlg.app; bg = "#15215c"
        c = tk.Frame(self.cv, bg=bg, highlightbackground=W_PEARL2 if big else "#5a6c9c", highlightthickness=2 if big else 1)
        if r.get("lucky"): tk.Label(c, text=" 🍀 Vé may mắn ", font=(FONT, 9, "bold"), fg="#03261b", bg="#5cf0c2").pack(pady=(14, 0))
        tk.Label(c, text=("🎉 " if big else "🎁 ") + "Chúc mừng! Bạn nhận được", font=(FONT, 11, "bold"), fg=W_SKY, bg=bg).pack(pady=(8 if r.get("lucky") else 18, 0))
        tk.Label(c, text=f"−{int(num(r.get('pct')))}%", font=(FONT, 46, "bold"), fg=W_PEARL, bg=bg).pack()
        tk.Label(c, text="mã giảm giá", font=(FONT, 11, "bold"), fg=W_SUB, bg=bg).pack(pady=(0, 10))
        cr = tk.Frame(c, bg=bg); cr.pack()
        tk.Label(cr, text=str(r.get("code")), font=("Consolas", 15, "bold"), fg="#ffffff", bg="#060a1c", padx=12, pady=6).pack(side="left")
        self.cp = app.btn(cr, "Chép mã", self.copy, "soft", padx=10, pady=6); self.cp.pack(side="left", padx=(8, 0))
        exp = parse_iso(r.get("expires_at")); exp = exp.astimezone().strftime("%H:%M %d/%m/%Y") if exp else ""
        tk.Label(c, text=f"Dùng 1 lần · hạn đến {exp} · " + ("giữ dùng sau hoặc tặng bạn bè dùng đều được" if r.get("share") else "chỉ tài khoản của bạn dùng được")
                         + ". Nhập ở ô 🏷️ Mã giảm giá khi thuê / gia hạn máy.",
                 font=(FONT, 9), fg=W_SUB, bg=bg, justify="center", wraplength=int(self.W / self.sc) - 110).pack(padx=16, pady=(10, 0))
        if num(r.get("paid")) > 0:
            tk.Label(c, text=f"Đã trừ {vnd(r.get('paid'))} · số dư còn {vnd(r.get('balance'))}", font=(FONT, 9), fg=W_SUB, bg=bg).pack(pady=(4, 0))
        s = self.dlg.st or {}; lk = bool(r.get("lucky")); left = 0 if lk else int(num(s.get("left"))); buy = not lk and left <= 0 and bool(s.get("can_buy"))
        k = wheel_lucky(s); more = lk and k is not None and s.get("can_lucky") is not False
        bb = tk.Frame(c, bg=bg); bb.pack(fill="x", padx=18, pady=(14, 16))
        if left > 0: app.btn(bb, f"🎡 Quay tiếp · còn {left} lượt", lambda: self.close("again"), pady=9).pack(fill="x")
        elif buy:
            b = app.btn(bb, f"➕ Quay thêm · {vnd(s.get('price'))}", lambda: self.close("buy"), pady=9)
            b.config(bg=W_PEARL2, fg=W_INK, activebackground="#ffffff", activeforeground=W_INK); b.pack(fill="x")
        elif more:
            b = app.btn(bb, f"🍀 Dùng thêm vé · {vnd(k['price'])}", lambda: self.close("lucky"), pady=9)
            b.config(bg="#2fd9a6", fg="#03261b", activebackground="#5cf0c2", activeforeground="#03261b"); b.pack(fill="x")
        x = app.btn(bb, "Xong", lambda: self.close("done"), "soft" if left > 0 or buy or more else "primary", pady=8); x.pack(fill="x", pady=(6, 0))
        if left > 0 or buy or more: x.config(bg="#24357a", activebackground="#33489a")
        return c

    def copy(self):
        try: self.dlg.app.root.clipboard_clear(); self.dlg.app.root.clipboard_append(str(self.r.get("code")))
        except Exception: pass
        try: self.cp.config(text="✓ Đã chép")
        except Exception: pass

    def close(self, what="done"):
        if not self.alive: return
        self.alive = False
        try: self.win.grab_release()
        except Exception: pass
        try: self.win.destroy()
        except Exception: pass
        self.dlg.after_reveal(what)

    def _burst(self):
        self.tb = time.time(); n = 150 if self.big else 110; cx, cy = self.cx, self.cy + 30 * self.sc; sc = self.sc
        cols = ["#ffffff", W_PEARL, W_PEARL2, W_SKY, "#3d7bff", "#ffe7a8"] if self.big else [W_SKY, "#3d7bff", W_PEARL, W_PEARL2, "#3ce0b0"]
        rnd = secrets.SystemRandom()
        for i in range(n):
            a = rnd.random() * math.pi * 2; sp = (3 + rnd.random() * (10 if self.big else 8)) * sc; bub = rnd.random() < .28
            q = {"x": cx, "y": cy, "vx": math.cos(a) * sp, "vy": math.sin(a) * sp - (3 + rnd.random() * 3) * sc, "rot": rnd.random() * 6,
                 "vr": (rnd.random() - .5) * .4, "w": (4 + rnd.random() * 5) * sc, "h": (7 + rnd.random() * 7) * sc, "bub": bub}
            col = cols[i % len(cols)]
            q["id"] = (self.cv.create_oval(cx, cy, cx, cy, outline=col, width=max(1, round(1.6 * sc))) if bub
                       else self.cv.create_polygon(cx, cy, cx, cy, cx, cy, cx, cy, fill=col, outline=""))
            self.parts.append(q)
        for it in self.rays + self.waves + [self.flash]: self.cv.itemconfig(it, state="normal")

    def _frame(self):
        if not self.alive: return
        try:
            if not self.win.winfo_exists(): self.alive = False; return
        except Exception: self.alive = False; return
        cv = self.cv; now = time.time(); t = (now - self.t0) * 1000; cx, cy, sc = self.cx, self.cy, self.sc
        if self.tb is None and t >= 1250: self._burst()
        b = None if self.tb is None else (now - self.tb) * 1000
        if b is not None:                                                    # tia sáng xoay chậm
            s = min(1.0, b / 900); rr = 300 * sc * (.25 + .75 * s); rot = (now % 24) / 24 * 360
            for i, ray in enumerate(self.rays):
                a0, a1 = math.radians(i * 20 + rot), math.radians(i * 20 + 9 + rot)
                cv.coords(ray, cx, cy, cx + rr * math.cos(a0), cy + rr * math.sin(a0), cx + rr * math.cos(a1), cy + rr * math.sin(a1))
                if b < 950: cv.itemconfig(ray, fill=wheel_mix(W_REV, "#2a4fae" if i % 2 else "#1d3a8c", s))
        cv.delete("gift"); self._gift(t, b); cv.tag_lower("gift", self.flash)
        if b is not None:                                                    # chớp sáng: lõi trắng loé 0,14 giây + 2 vòng sóng nổ lan ra rồi tắt
            if b < 140:
                rr = (30 + 60 * b / 140) * sc; cv.coords(self.flash, cx - rr, cy - rr, cx + rr, cy + rr); cv.itemconfig(self.flash, fill="#ffffff" if b < 70 else "#dff1ff")
            else: cv.itemconfig(self.flash, state="hidden")
            for j, wv in enumerate(self.waves):
                u = (b - j * 110) / 520
                if 0 <= u <= 1:
                    rr = (40 + 250 * (1 - (1 - u) ** 2)) * sc; cv.coords(wv, cx - rr, cy - rr, cx + rr, cy + rr)
                    cv.itemconfig(wv, width=max(1, round((9 - 8 * u) * sc)), outline=wheel_mix("#ffffff", "#3d7bff", u), state="normal")
                else: cv.itemconfig(wv, state="hidden")
        if b is not None and self.parts:                                     # pháo giấy rơi · bong bóng bay lên (~3 giây)
            if b > 3300:
                for q in self.parts: cv.delete(q["id"])
                self.parts = []
            else:
                shrink = max(0.0, 1 - max(0.0, b - 1900) / 1400)
                for q in self.parts:
                    q["vx"] *= .982
                    q["vy"] = q["vy"] * .965 - .06 * sc if q["bub"] else q["vy"] * .985 + .24 * sc
                    q["x"] += q["vx"]; q["y"] += q["vy"]; q["rot"] += q["vr"]
                    if q["bub"]:
                        rr = q["w"] * .7 * shrink; cv.coords(q["id"], q["x"] - rr, q["y"] - rr, q["x"] + rr, q["y"] + rr)
                    else:
                        f = abs(math.cos(q["rot"] * 1.7)); w2, h2 = q["w"] / 2, max(.5, q["h"] * f / 2); ca, sa = math.cos(q["rot"]), math.sin(q["rot"])
                        cv.coords(q["id"], *[v for dx, dy in ((-w2, -h2), (w2, -h2), (w2, h2), (-w2, h2)) for v in (q["x"] + dx * ca - dy * sa, q["y"] + dx * sa + dy * ca)])
        if b is not None and b >= 300:                                       # thẻ mã bật ra (trượt lên) sau khi nổ
            u = min(1.0, (b - 300) / 380); e = 1 - (1 - u) ** 3; y = cy + 40 * sc * (1 - e)
            if self.card_id is None: self.card_id = cv.create_window(cx, y, window=self.card, width=self.W - int(56 * sc))
            else: cv.coords(self.card_id, cx, y)
        self.win.after(16 if b is None or b < 3400 else 50, self._frame)

    def _gift(self, t, b):
        """Hộp quà: rơi xuống (0–0,42 giây) · rung 3 nhịp · nổ: nắp bay lên xoay, thân hộp rơi xuống mờ dần."""
        cv = self.cv; sc = self.sc; cx, cy = self.cx, self.cy + 30 * sc
        drop = min(1.0, t / 420); ease = 1 - (1 - drop) ** 3; y0 = cy - 80 * sc * (1 - ease); k = 1.25 * sc * (.55 + .45 * ease)
        ang = math.radians(8 * math.sin((t - 500) / 260 * 2 * math.pi)) if b is None and 500 < t < 1280 else 0.0
        lid = (0.0, 0.0, 0.0, 1.0); body = (0.0, 1.0)
        if b is not None:
            u = min(1.0, b / 750); e2 = 1 - (1 - u) ** 3; lid = (-34 * e2, -220 * e2, math.radians(-40 * e2), 1 - u)
            v = max(0.0, min(1.0, (b - 120) / 520)); body = (60 * v * v, 1 - v)
        top, bot, rib, bow = ("#ffffff", W_PEARL2, "#3d7bff", "#3d7bff") if self.big else ("#5a95ff", "#2a5fe0", W_PEARL, W_PEARL)
        def poly(pts, dx, dy, rot, fill):
            c, s_ = math.cos(rot), math.sin(rot); out = []
            for x, y in pts:
                x, y = x * c - y * s_, x * s_ + y * c; out += [cx + (x + dx) * k, y0 + (y + dy) * k]
            cv.create_polygon(out, fill=fill, outline="", tags=("gift",))
        if body[1] > 0:
            m = lambda col: wheel_mix(W_REV, col, body[1])
            poly([(-60, -44), (60, -44), (60, 46), (-60, 46)], 0, body[0], ang, m(bot))
            poly([(-60, -44), (60, -44), (60, -12), (-60, -12)], 0, body[0], ang, m(top))
            poly([(-10, -44), (10, -44), (10, 46), (-10, 46)], 0, body[0], ang, m(rib))
        if lid[3] > 0:
            m = lambda col: wheel_mix(W_REV, col, lid[3]); ox, oy, rot = lid[0], -44 - 15 + lid[1], ang + lid[2]
            poly([(-70, -15), (70, -15), (70, 15), (-70, 15)], ox, oy, rot, m("#ffffff" if self.big else "#7aaeff"))
            poly([(-10, -15), (10, -15), (10, 15), (-10, 15)], ox, oy, rot, m(rib))
            for side in (-1, 1):                                              # nơ: 2 vòng bầu dục nghiêng
                tilt = math.radians(26 * side); loop = []
                for j in range(18):
                    q = j * math.pi / 9; ex, ey = 16 * math.cos(q), 10 * math.sin(q)
                    loop.append((side * 17 + ex * math.cos(tilt) - ey * math.sin(tilt), -15 - 9 + ex * math.sin(tilt) + ey * math.cos(tilt)))
                poly(loop, ox, oy, rot, m(bow))
                poly([(side * 17 + (x - side * 17) * .5, -24 + (y + 24) * .5) for x, y in loop], ox, oy, rot, m("#15215c"))
            poly([(-6, -30), (6, -30), (6, -18), (-6, -18)], ox, oy, rot, m(bow))


class UpgradeDlg(Dlg):
    """Nâng RAM / CPU cho máy đang chạy: trả thêm cho thời gian còn lại (máy chủ tính giá, có giảm CTV) — app và dữ liệu giữ nguyên."""
    def __init__(self, app, phone):
        super().__init__(app, "Nâng cấp " + (phone.get("name") or "máy"), 560, 560)
        self.p = phone; self.r0, self.c0 = int(num(phone.get("ram"))), int(num(phone.get("cpu"))); self.nr, self.nc = self.r0, self.c0
        self.cost, self.qid = 0, 0
        self.loading("Đang tải giá…")
        self.bg(lambda: (app.shop.pricing(), app.shop.profile()), self._loaded, lambda m: self.loading(m))

    def _loaded(self, r):
        tk = self.app.tk; self.pr, self.prof = r; p = self.p; self.clear()
        mr, mc = and_lim(self.pr, p.get("android") or "9")                 # trần theo bản Android của máy
        self.label(self.body, p.get("name") or "Máy", self.app.f_h2).pack(fill="x", padx=18, pady=(16, 0))
        self.label(self.body, f"Hiện tại {self.r0}GB RAM · {self.c0} nhân · {fmt_left(p.get('expires_at'))}", self.app.f_t, DIM, wraplength=500).pack(fill="x", padx=18)
        rams = sorted({v for v in (2, 3, 4, 6, 8, 10, 12, 16, mr) if self.r0 < v <= mr})
        cpus = sorted({v for v in (2, 3, 4, 6, 8, 10, 12, 16, mc) if self.c0 < v <= mc})
        f = self.section("RAM")
        self.cr = Chips(self.app, f, [(self.r0, f"Giữ {self.r0}GB")] + [(v, f"{v}GB") for v in rams], lambda: self.nr, lambda v: setattr(self, "nr", v), self.upd, wrap=7)
        self.cr.frame.pack(fill="x")
        if not rams: self.label(f, "RAM đã tối đa.", self.app.f_s, DIM).pack(fill="x")
        f = self.section("CPU")
        self.cc = Chips(self.app, f, [(self.c0, f"Giữ {self.c0} nhân")] + [(v, f"{v} nhân") for v in cpus], lambda: self.nc, lambda v: setattr(self, "nc", v), self.upd, wrap=7)
        self.cc.frame.pack(fill="x")
        if not cpus: self.label(f, "CPU đã tối đa.", self.app.f_s, DIM).pack(fill="x")
        f = self.section("Mã giảm giá")                       # 🏷️ mã giảm giá cho nâng cấp (SQL v23)
        self.promo = PromoBox(self, f, "cp_upgrade", lambda: None if (self.nr, self.nc) == (self.r0, self.c0)
                              else {"p_phone": self.p["id"], "p_ram": self.nr, "p_cpu": self.nc}, self._draw); self.promo.frame.pack(fill="x")
        self.label(self.body, "Máy tự khởi động lại khoảng 1 phút để nhận cấu hình mới — app và dữ liệu giữ nguyên. "
                              "Các lần gia hạn sau tính theo cấu hình mới.", self.app.f_s, DIM, wraplength=510).pack(fill="x", padx=18, pady=(14, 10))
        ft = self.foot
        self.sum = self.label(ft, "", self.app.f_t, TXT); self.sum.pack(fill="x", padx=16, pady=(10, 0))
        self.err = self.label(ft, "", self.app.f_s, BAD, wraplength=500); self.err.pack(fill="x", padx=16)
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        self.app.btn(bb, "Huỷ", self.close, "soft").pack(side="left")
        self.go = self.app.btn(bb, "Nâng cấp ngay", self.upgrade); self.go.pack(side="right")
        self.upd()

    def _local_quote(self):
        """Giá dự tính giống web (máy chủ vẫn tính lại chính xác lúc trừ tiền)."""
        exp = parse_iso(self.p.get("expires_at")); left = max(0.0, (exp - now_utc()).total_seconds() / 86400) if exp else 0.0
        raw = round(((self.nr - self.r0) * num(self.pr.get("price_ram_gb_day")) + (self.nc - self.c0) * num(self.pr.get("price_cpu_day"))) * left)
        pct = num(self.prof.get("ctv_discount")) if is_ctv(self.prof) else 0
        return int(-(-(raw * (100 - pct)) // 100))

    def upd(self):
        self.cr.paint(); self.cc.paint()
        same = self.nr == self.r0 and self.nc == self.c0
        if same: self.cost = 0; self._draw(); return
        self.cost = self._local_quote(); self._draw()
        self.qid += 1; q, nr, nc = self.qid, self.nr, self.nc
        def got(v):
            if q != self.qid: return
            try: self.cost = int(num(v))
            except Exception: pass
            self._draw()
        self.bg(lambda: self.app.auth.rpc("cloudphone_upgrade_quote", {"p_id": self.p["id"], "p_ram": nr, "p_cpu": nc}), got, lambda m: None)

    def _pay(self):
        pz = getattr(self, "promo", None)
        return pz.price(self.cost) if pz and (self.nr, self.nc) != (self.r0, self.c0) else self.cost

    def _draw(self):
        if not self.alive: return
        same = self.nr == self.r0 and self.nc == self.c0; bal = num(self.prof.get("balance"))
        if getattr(self, "promo", None) and not same: self.promo.order_changed()
        pay = self._pay()
        self.sum.config(text="Chọn RAM hoặc CPU muốn nâng." if same else
                        f"Cấu hình mới: {self.nr}GB RAM · {self.nc} nhân\nTrả thêm cho thời gian còn lại: {vnd(pay)}"
                        + (f" (🏷️ −{vnd(self.cost - pay)})" if pay < self.cost else "") + f"   ·   Số dư: {vnd(bal)}")
        self.err.config(text="" if same or pay <= bal else "Số dư không đủ — cần nạp thêm " + vnd(pay - bal) + ".")
        self.go.config(state="disabled" if same else "normal", bg=LINE if same else ACC, text="Nạp tiền" if not same and pay > bal else "Nâng cấp ngay")

    def upgrade(self):
        if self.nr == self.r0 and self.nc == self.c0: return
        self.promo.ensure(self._upgrade, self.err)

    def _upgrade(self):
        import tkinter.messagebox as mb
        bal = num(self.prof.get("balance")); pay = self._pay(); code = self.promo.send()
        if pay > bal: need = pay - bal; self.close(); self.app.open_topup(need); return
        if not mb.askyesno("Nâng cấp", f"Nâng “{self.p.get('name')}” lên {self.nr}GB RAM · {self.nc} nhân, trừ khoảng {vnd(pay)} từ số dư?"
                                       + (f" (mã {code})" if code else "") + "\nMáy sẽ tự khởi động lại khoảng 1 phút.", parent=self.win): return
        self.go.config(state="disabled", text="Đang nâng cấp…"); nr, nc = self.nr, self.nc
        def done(_r):
            self.close(); self.app.refresh()
            mb.showinfo("CloudBlue", f"Đã nâng lên {nr}GB · {nc} nhân — máy nhận cấu hình mới trong khoảng 1 phút.", parent=self.app.root)
        def fail(m):
            self.promo.fail(m); self.err.config(text=m); self.go.config(state="normal"); self._draw()
        args = {"p_id": self.p["id"], "p_ram": nr, "p_cpu": nc}
        if code: args["p_promo"] = code
        self.bg(lambda: self.app.auth.rpc("cloudphone_upgrade", args), done, fail)


def sw_limit(site=None):
    """Số lần đổi Android / máy chủ tối đa trong 24 giờ — SQL v67: settings.data.switch_limit, để trống = 3."""
    d = site if isinstance(site, dict) else (SITE.get("d") or {})
    x = str(d.get("switch_limit") if d.get("switch_limit") is not None else "").strip()
    return max(1, min(50, int(x))) if x.isdigit() else 3


def sw_quota(app):
    """(tối đa / 24 giờ, đã đổi trong 24 giờ) — đọc thẳng web: mọi máy MỚI của lệnh đổi (cột replaces) tạo trong 24 giờ, kể cả máy đã đổi tiếp
       (như SQL đếm). Lỗi mạng → (tối đa, 0)."""
    try: site = app.shop.site()
    except Exception: site = None
    lim = sw_limit(site)
    try:
        since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
        used = len(app.auth.rest(f"cloud_phones?user_id=eq.{app.auth.uid}&replaces=not.is.null&created_at=gte.{since}&select=id") or [])
    except Exception:
        used = 0
    return lim, used


class SwitchDlg(Dlg):
    """Đổi Android 9 / 12 / 15 (SQL v24 + v28): máy MỚI miễn phí, giữ nguyên hạn — v28: máy cũ + TOÀN BỘ dữ liệu bị xoá NGAY, xoá xong mới tạo máy mới.
       Bản mới có trần thấp hơn (Android 9: 8GB · 8 nhân) → máy mới TẠM hạ; 22/11 · SQL v49: máy nhớ cấu hình đã mua,
       đổi về bản cao hơn là được trả đủ (chưa chạy v49 thì như cũ: hạ luôn, không hoàn tiền phần chênh)."""
    def __init__(self, app, phone):
        super().__init__(app, "Đổi Android / máy chủ — " + (phone.get("name") or "máy"), 560, 640)
        self.p = phone; self.v = None; self.vers = []
        self.loading("Đang tải…")
        self.bg(lambda: (app.shop.pricing(), sw_quota(app)), self._loaded, lambda m: self.loading(m))

    def _loaded(self, r):
        tk = self.app.tk; pr, self.quota = r; self.pr = pr; p = self.p; self.clear()
        cur = str(p.get("android") or "9"); self.cur = cur
        allv = [v for v in dict.fromkeys(x.strip() for x in str(pr.get("android_versions") or "9").split(",")) if v]
        self.vers = [v for v in allv if v != cur]
        self.can_srv = cur in allv                                        # 28/11 · SQL v67: giữ Android đang dùng, chỉ sang máy chủ khác
        self.label(self.body, p.get("name") or "Máy", self.app.f_h2).pack(fill="x", padx=18, pady=(16, 0))
        self.label(self.body, f"Đang dùng Android {cur} · {p.get('ram')}GB · {p.get('cpu')} nhân{paid_tag(p)} · {fmt_left(p.get('expires_at'))}",
                   self.app.f_t, DIM, wraplength=500).pack(fill="x", padx=18)
        bb = tk.Frame(self.foot, bg=CARD)
        if not self.vers and not self.can_srv:
            self.label(self.body, "Chưa có bản Android nào khác để đổi.", self.app.f_t, DIM).pack(fill="x", padx=18, pady=14)
            bb.pack(fill="x", padx=16, pady=12); self.app.btn(bb, "Đóng", self.close, "soft").pack(side="right"); return
        lim, used = self.quota
        self.label(self.body, f"Còn {max(0, lim - used)}/{lim} lượt đổi trong 24 giờ (đổi Android và đổi máy chủ tính chung). Máy mới tự vào máy chủ còn trống nhất.",
                   self.app.f_s, DIM, wraplength=500).pack(fill="x", padx=18, pady=(4, 0))
        self.v = "12" if "12" in self.vers else (self.vers[0] if self.vers else "srv")
        f = self.section("Đổi sang")
        opts = ([("srv", f"🔀 Giữ Android {cur} · máy chủ khác")] if self.can_srv else []) + [(v, f"Android {v}") for v in self.vers]
        self.cv = Chips(self.app, f, opts, lambda: self.v, lambda x: setattr(self, "v", x), self.upd, wrap=3)
        self.cv.frame.pack(fill="x")
        self.note = self.label(self.body, "", self.app.f_s, DIM, wraplength=510); self.note.pack(fill="x", padx=18, pady=(8, 0))
        w = tk.Frame(self.body, bg=CARD, highlightbackground=BAD, highlightthickness=1); w.pack(fill="x", padx=18, pady=(12, 4))
        self.label(w, "⚠ Đổi Android hoặc đổi máy chủ sẽ XOÁ SẠCH toàn bộ dữ liệu trong máy: app, game, tài khoản đã đăng nhập, ảnh, file — không khôi phục được.",
                   (FONT, 10, "bold"), BAD, wraplength=500).pack(fill="x", padx=10, pady=(8, 2))
        self.label(w, "Bấm Đổi là máy cũ bị XOÁ NGAY (không mở được nữa), xoá xong mới tạo máy mới — khoảng 2–5 phút. Máy mới miễn phí, giữ nguyên hạn dùng.",
                   self.app.f_s, TXT, wraplength=500).pack(fill="x", padx=10, pady=(0, 8))
        self.okv = tk.BooleanVar(value=False)
        tk.Checkbutton(self.body, text="Tôi hiểu, toàn bộ dữ liệu trong máy sẽ bị xoá", variable=self.okv, command=self.upd, font=self.app.f_t,
                       fg=TXT, bg=BG, selectcolor=CARD, activebackground=BG, activeforeground=TXT, anchor="w", cursor="hand2").pack(fill="x", padx=14, pady=(8, 12))
        self.err = self.label(self.foot, "", self.app.f_s, BAD, wraplength=500); self.err.pack(fill="x", padx=16, pady=(8, 0))
        bb.pack(fill="x", padx=16, pady=(6, 12))
        self.app.btn(bb, "Huỷ", self.close, "soft").pack(side="left")
        self.go = self.app.btn(bb, "Đổi", self.switch); self.go.pack(side="right")
        self.upd()

    def new_cfg(self, v):
        mr, mc = and_lim(self.pr, v); r0, c0 = paid_cfg(self.p)          # 22/11 · v49: máy mới lấy theo cấu hình ĐÃ MUA, kẹp theo trần bản Android
        return min(r0, mr), min(c0, mc), mr, mc

    def upd(self):
        if not self.v: return
        self.cv.paint()
        srv = self.v == "srv"; av = self.cur if srv else self.v
        q = paid_cfg(self.p); keep = "paid_ram" in self.p                 # keep: đã chạy SQL v49
        r, c, mr, mc = self.new_cfg(av); red = r < q[0] or c < q[1]
        up = not red and (r > int(num(self.p.get("ram"))) or c > int(num(self.p.get("cpu"))))
        fa = " / ".join("Android " + v for v in full_and(self.pr, self.p))
        if red and keep:
            t = (f"Android {av} tối đa {mr}GB · {mc} nhân → máy mới tạm chạy {r}GB · {c} nhân. Cấu hình đã mua {q[0]}GB · {q[1]} nhân vẫn được giữ"
                 + (f" — đổi sang {fa} là trả đủ." if fa else "."))
        elif red:
            t = f"Android {av} tối đa {mr}GB · {mc} nhân → máy mới sẽ hạ còn {r}GB · {c} nhân, không hoàn tiền phần chênh."
        else:
            t = (f"Máy mới: Android {av} · {r}GB · {c} nhân · {self.p.get('res') or ''} · {self.p.get('fps') or 30} FPS"
                 + (" · ở máy chủ khác (không tạo lại ở máy chủ đang dùng)" if srv else "") + (" — trả đủ cấu hình đã mua" if up else ""))
        if av == "15" and not srv: t += "\nLưu ý: có khách báo Android 15 không vào được Google / Play Store — cần Google thì chọn Android 12."
        self.note.config(text=t, fg=WARN if red else DIM)
        on = bool(self.okv.get())
        self.go.config(text="Đổi sang máy chủ khác" if srv else f"Đổi sang Android {self.v}", state="normal" if on else "disabled", bg=BAD if on else LINE)

    def switch(self):
        import tkinter.messagebox as mb
        if not self.v or not self.okv.get(): return
        v = self.v; srv = v == "srv"; self.go.config(state="disabled", text="Đang gửi…"); self.err.config(text="")
        def done(_r):
            self.close(); self.app.refresh()
            mb.showinfo("CloudBlue", f"Đang xoá máy cũ… xoá xong tự tạo máy Android {self.cur} ở máy chủ khác (2–5 phút)." if srv
                        else f"Đang xoá máy cũ… xoá xong tự tạo máy Android {v} (2–5 phút).", parent=self.app.root)
        def fail(m):
            if srv and re.search(r"cloudphone_change_server|schema cache|does not exist|Could not find", m or ""):
                m = "Tính năng đang cập nhật — thử lại sau ít phút."
            self.err.config(text=m); self.upd()
        if srv: self.bg(lambda: self.app.auth.rpc("cloudphone_change_server", {"p_id": self.p["id"]}), done, fail)
        else: self.bg(lambda: self.app.auth.rpc("cloudphone_switch_android", {"p_id": self.p["id"], "p_android": v}), done, fail)


# ================= 🎞 16/11 · KHÁCH TỰ ĐỔI FPS (SQL doi-fps-1611 → cloudphone_set_fps) =================
FPS_PICK = [15, 20, 30, 45, 60, 90, 120]
def fps_tip(v):
    return "tiết kiệm nhất" if v < 20 else "mạng yếu" if v < 30 else "treo game" if v <= 30 else "cân bằng" if v <= 45 else "mượt" if v <= 60 else "rất mượt"


class FpsDlg(Dlg):
    """Đổi FPS của máy đang thuê: cùng máy đó, giữ nguyên dữ liệu, không tốn tiền. Hình truyền về đổi ở lần mở máy kế tiếp;
       máy Android 12 · 15 cần khởi động lại 1 lần để FPS mới có tác dụng trong game (máy chủ trả reboot = true → hỏi khách)."""
    def __init__(self, app, phone):
        super().__init__(app, "Đổi FPS — " + (phone.get("name") or "máy"), 560, 520)
        self.p = phone; self.cur = int(num(phone.get("fps")) or 30); self.v = self.cur; self.busy = False
        self.loading("Đang tải…")
        self.bg(lambda: app.shop.pricing(), self._loaded, lambda m: self.loading(m))

    def _loaded(self, pr):
        tk = self.app.tk; p = self.p; self.clear()
        small = int(num(p.get("cpu"))) < 4
        lo = int(num(pr.get("min_fps")) or 10); hi = min(int(num(pr.get("max_fps")) or 60), 60 if small else 120)
        opts = sorted({x for x in FPS_PICK if lo <= x <= hi} | {self.cur})
        self.label(self.body, p.get("name") or "Máy", self.app.f_h2).pack(fill="x", padx=18, pady=(16, 0))
        self.label(self.body, f"Android {p.get('android') or '9'} · {p.get('ram')}GB · {p.get('cpu')} nhân · đang dùng {self.cur} FPS",
                   self.app.f_t, DIM, wraplength=500).pack(fill="x", padx=18)
        s = self.section("Số khung hình mỗi giây")
        self.cv = Chips(self.app, s, [(x, f"{x} FPS\n{fps_tip(x)}") for x in opts], lambda: self.v, lambda x: setattr(self, "v", x), self.upd, wrap=4)
        self.cv.frame.pack(fill="x")
        self.label(self.body, "FPS càng cao hình càng mượt nhưng máy chạy nặng hơn và tốn mạng hơn. Treo game cả ngày nên để 30 FPS (mạng yếu: 20 FPS)."
                   + (" Máy dưới 4 nhân chọn tối đa 60 FPS." if small else ""), self.app.f_s, DIM, wraplength=510).pack(fill="x", padx=18, pady=(8, 0))
        self.label(self.body, "✔ Không tạo máy mới · không mất dữ liệu · không tốn tiền.", self.app.f_s, OK, wraplength=510).pack(fill="x", padx=18, pady=(4, 12))
        self.err = self.label(self.foot, "", self.app.f_s, BAD, wraplength=500); self.err.pack(fill="x", padx=16, pady=(8, 0))
        bb = tk.Frame(self.foot, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        self.app.btn(bb, "Đóng", self.close, "soft").pack(side="left")
        self.go = self.app.btn(bb, "Lưu", self.save); self.go.pack(side="right")
        self.upd()

    def upd(self):
        self.cv.paint()
        ch = self.v != self.cur and not self.busy
        self.go.config(text="Đang lưu…" if self.busy else f"Lưu {self.v} FPS" if self.v != self.cur else "Chọn số FPS khác để đổi",
                       state="normal" if ch else "disabled", bg=ACC if ch else LINE)

    def save(self):
        if self.busy or self.v == self.cur: return
        v = self.v; self.busy = True; self.err.config(text=""); self.upd()
        def done(r):
            self.busy = False; self.p["fps"] = v; self.cur = v; self.app.refresh(quiet=True)
            if isinstance(r, dict) and r.get("reboot"): return self._ask_reboot(v)
            import tkinter.messagebox as mb
            self.close()
            mb.showinfo("CloudBlue", f"Đã đổi sang {v} FPS — mở lại cửa sổ máy là thấy.", parent=self.app.root)
        def fail(m):
            self.busy = False; self.err.config(text=m); self.upd()
        self.bg(lambda: self.app.auth.rpc("cloudphone_set_fps", {"p_id": self.p["id"], "p_fps": v}), done, fail)

    def _ask_reboot(self, v):
        """Đã lưu FPS mới mà máy cần khởi động lại 1 lần (Android 12 · 15) → khởi động lại ngay, hay để sau (lần bật kế tiếp tự áp dụng)."""
        tk = self.app.tk; self.clear()
        self.label(self.body, f"✅ Đã lưu {v} FPS", self.app.f_h2, OK).pack(fill="x", padx=18, pady=(18, 0))
        self.label(self.body, "Hình truyền về đổi ngay ở lần mở máy kế tiếp.", self.app.f_t, TXT, wraplength=510).pack(fill="x", padx=18, pady=(4, 0))
        self.label(self.body, "Để FPS mới có tác dụng BÊN TRONG GAME, máy cần khởi động lại 1 lần (khoảng 1–2 phút). App đang mở trong máy sẽ tắt, "
                              "dữ liệu giữ nguyên. Chưa tiện thì để sau — lần máy bật lại kế tiếp sẽ tự áp dụng.", self.app.f_t, DIM, wraplength=510).pack(fill="x", padx=18, pady=(10, 0))
        self.st = self.label(self.body, "", self.app.f_t, ACC, wraplength=510); self.st.pack(fill="x", padx=18, pady=(12, 12))
        bb = tk.Frame(self.foot, bg=CARD); bb.pack(fill="x", padx=16, pady=12)
        self.b_later = self.app.btn(bb, "Để sau", self.close, "soft"); self.b_later.pack(side="left")
        self.b_now = self.app.btn(bb, "⚡ Khởi động lại ngay", self._reboot); self.b_now.pack(side="right")

    def _reboot(self):
        self.b_now.config(state="disabled", bg=LINE); self.st.config(text="Đang khởi động lại máy… (1–2 phút, có thể đóng hộp này)", fg=ACC)
        cp = CpClient(self.app.auth, self.p["id"])
        def job():
            j = cp.json("POST", "reboot", {}, timeout=60)
            if not j.get("job"): return "Máy đang khởi động lại — khoảng 1–2 phút."
            return cp.wait_job(j["job"], lambda m: self.app.ui(lambda: self.alive and self.st.config(text=str(m))), limit=420)
        def done(m):
            self.st.config(text="✅ " + str(m), fg=OK); self.b_later.config(text="Xong"); self.app.refresh(quiet=True)
        def fail(m):
            self.st.config(text="Chưa khởi động lại được: " + str(m), fg=BAD); self.b_now.config(state="normal", bg=ACC)
        self.bg(job, done, fail)



# ---------- 28/11 · 📱 BLUEREAL — THUÊ ĐIỆN THOẠI THẬT (SQL v70) ----------
_REAL_CAT = {"t": 0.0, "v": None, "q": None}
def real_catalog(app, force=False):
    """Danh sách mẫu máy thật + giá / ngày + còn máy (realphone_catalog) — nhớ 60 giây. Web chưa chạy SQL v70 → None."""
    if force or _REAL_CAT["v"] is None or time.time() - _REAL_CAT["t"] > 60:
        try: _REAL_CAT["v"] = app.auth.rpc("realphone_catalog", {}) or None
        except Exception: pass
        try:                                     # 05/12: số lượng HIỆN do admin nhập trên web (settings.real_qty) — web + app Android đọc cùng chỗ
            rows = app.auth.rest("settings?id=eq.1&select=q:data->real_qty") or []
            q = rows[0].get("q") if rows and isinstance(rows[0], dict) else None
            _REAL_CAT["q"] = q if isinstance(q, dict) else None
        except Exception: pass
        _REAL_CAT["t"] = time.time()
    return _REAL_CAT["v"]

def real_shown(m):
    """05/12 · Số "còn N máy" khách thấy: admin nhập ở web (trống = số máy thật · 0 = hết máy). Máy thật hết → luôn 0.
    Số máy tối đa / đơn vẫn theo máy thật (stock)."""
    r = max(0, int(num((m or {}).get("stock"))))
    if r <= 0: return 0
    q = _REAL_CAT.get("q")
    v = q.get(str((m or {}).get("id"))) if isinstance(q, dict) else None
    if v is None or str(v).strip() == "": return r
    try: return max(0, int(round(float(v))))
    except Exception: return r

def real_model_name(mid):
    for m in ((_REAL_CAT["v"] or {}).get("models") or []):
        if m.get("id") == mid: return m.get("name") or mid
    return str(mid or "").upper()

REAL_ERR = {"REAL_OUT": "Mẫu máy này vừa hết máy — chọn mẫu khác hoặc quay lại sau ít phút.", "REAL_NO_PRICE": "Mẫu máy này chưa mở bán.",
            "REAL_OFF": "Tạm ngừng cho thuê máy thật — quay lại sau.", "REAL_NO_MODEL": "Không có mẫu máy này.",
            "REAL_NOT_REAL": "Đây là ĐT đám mây — gia hạn bằng nút Gia hạn thường.", "INSUFFICIENT_BALANCE": "Số dư không đủ — nạp thêm rồi thử lại."}
def real_err(m):
    m = str(m or "")
    for k, v in REAL_ERR.items():
        if k in m: return v
    return m


class RealOrderDlg(Dlg):
    """📱 BlueReal: thuê điện thoại THẬT (Samsung Galaxy S9 / S10…) — y hệt hộp thuê ĐT đám mây (28/11f): ① mẫu máy · ② số ngày & số máy ·
       🏷️ mã giảm giá (realphone_promo_check) + 💎 trả bằng Blue · giá CTV · chân: tổng tiền + số dư · hỏi xác nhận · báo Telegram admin."""
    DAYS = (1, 3, 7, 15, 30)
    QTY = (1, 2, 3, 5, 10)
    step = OrderDlg.step                                                    # đầu bước: số tròn xanh + tiêu đề (dùng chung với hộp ĐT đám mây)

    def __init__(self, app):
        super().__init__(app, "📱 Thuê máy thật", 620, 780)
        self.m = None; self.days = 7; self.qty = 1; self.busy = False; self.promo = self.bpay = None
        self.loading("Đang tải mẫu máy…")
        def load():
            try: offers_fresh(app.auth)                                     # 🎫 mã của tôi (SQL v35) cho ô mã giảm giá
            except Exception: pass
            try: qd_load(app, True)                                         # 05/12 · G: bậc giảm giá theo số lượng
            except Exception: pass
            return real_catalog(app, True), app.shop.profile()
        self.bg(load, self._loaded, lambda m: self.loading(m))

    def _loaded(self, r):
        self.cat, self.prof = r
        ms = [m for m in ((self.cat or {}).get("models") or []) if num(m.get("price_day")) > 0]
        if not ms:
            self.clear()
            self.label(self.body, "Chưa có mẫu máy thật nào mở bán — quay lại sau nhé." if self.cat else "Tính năng đang cập nhật — thử lại sau ít phút.",
                       self.app.f_t, DIM, wraplength=540).pack(fill="x", padx=18, pady=18)
            self.app.btn(self.foot, "Đóng", self.close, "soft").pack(side="left", padx=16, pady=12); return
        self.ms = ms; self.adm = (self.prof or {}).get("role") == "admin"
        if (self.cat or {}).get("on") is False and not self.adm:          # 05/12: admin gạt TẮT "Đang cho thuê" trên web → app PC cũng ngừng
            self.clear()
            self.label(self.body, "Tạm ngừng cho thuê máy thật — quay lại sau nhé.", self.app.f_t, DIM, wraplength=540).pack(fill="x", padx=18, pady=18)
            self.app.btn(self.foot, "Đóng", self.close, "soft").pack(side="left", padx=16, pady=12); return
        self.m = next((m["id"] for m in ms if real_shown(m) > 0), ms[0]["id"])
        wm = getattr(self, "want_m", None)                                  # 12/12a (#108): Thuê nhanh / Thuê máy → chọn sẵn mẫu máy
        if wm is not None and any(m["id"] == wm for m in ms): self.m = wm
        self.mx = max(1, min(90, int(num((self.cat or {}).get("max_days")) or 90)))
        self.build()

    def _md(self): return next(m for m in self.ms if m["id"] == self.m)
    def qmax(self): return 10 if self.adm else max(1, min(10, int(num(self._md().get("stock")))))

    def build(self):
        tk = self.app.tk; self.clear(); self.rows = []; ms, adm = self.ms, self.adm
        if self.qty > self.qmax(): self.qty = self.qmax()
        self.label(self.body, f"📱 {(self.cat or {}).get('name') or 'BlueReal'} — điện thoại Samsung THẬT đặt tại shop, không phải giả lập", self.app.f_h2,
                   wraplength=560).pack(fill="x", padx=18, pady=(14, 0))
        qdb = qd_badge("real")
        if qdb: self.label(self.body, qdb, (FONT, 10, "bold"), OK, wraplength=540).pack(fill="x", padx=18, pady=(6, 0))
        # ① Chọn mẫu máy
        self.step(1, "Chọn mẫu máy", "Chạy game / app y như máy thật, điều khiển bằng app này, web hoặc app Android.")
        s = self.section("Mẫu máy")
        has_qd = qd_best("real") is not None
        self.rows.append(Chips(self.app, s, [(m["id"], f"{m.get('name')}\nAndroid {m.get('android')} · {int(num(m.get('ram')))}GB · "
                                                       + ("từ " if has_qd else "") + f"{vnd(qd_low(ctv(self.prof, num(m.get('price_day'))), 'real'))}/ngày · "
                                                       + (f"còn {real_shown(m)} máy" if real_shown(m) else "hết máy")) for m in ms],
                               lambda: self.m, self._set_model, self.upd,
                               why=lambda x: None if adm or real_shown(next(m for m in ms if m["id"] == x)) > 0 else "Hết máy", wrap=2))
        self.rows[-1].frame.pack(fill="x")
        nt = str(self._md().get("note") or "").strip()
        if nt: self.label(s, nt, self.app.f_s, DIM, wraplength=540).pack(fill="x", pady=(4, 0))
        # ② Số ngày & số máy
        self.step(2, "Số ngày & số máy" if self.qmax() > 1 else "Số ngày thuê")
        f = self.section("Số ngày", f"1–{self.mx} ngày")
        line = tk.Frame(f, bg=BG); line.pack(fill="x")
        self.days_x = tk.Entry(line, width=6, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
        if self.days not in self.DAYS: self.days_x.insert(0, str(self.days))
        def typed(_e=None):
            try: v = int(self.days_x.get())
            except ValueError: return
            if 1 <= v <= self.mx: self.days = v; self.upd()
        self.rows.append(Chips(self.app, line, [(d, f"{d} ngày") for d in self.DAYS if d <= self.mx], lambda: self.days,
                               lambda v: (setattr(self, "days", v), self.days_x.delete(0, "end")), self.upd))
        self.rows[-1].frame.pack(side="left")
        self.label(line, "  khác:", self.app.f_s, DIM).pack(side="left"); self.days_x.pack(side="left", ipady=4)
        self.days_x.bind("<KeyRelease>", typed)
        if self.qmax() > 1:
            f = self.section("Số lượng máy", f"còn {self.qmax()} máy rảnh")
            self.rows.append(Chips(self.app, f, [(v, f"{v} máy") for v in self.QTY if v <= self.qmax()], lambda: self.qty, lambda v: setattr(self, "qty", v), self.upd))
            self.rows[-1].frame.pack(fill="x")
        f = self.section("Tên máy (tuỳ chọn)")
        self.nm = tk.Entry(f, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat"); self.nm.pack(fill="x", ipady=5)
        if getattr(self, "_name", ""): self.nm.insert(0, self._name)
        self.nm.bind("<KeyRelease>", lambda *_: setattr(self, "_name", self.nm.get()[:40]))
        # 🏷️ Mã giảm giá + 💎 Trả bằng Blue
        f = self.section("Mã giảm giá · Blue")
        self.promo = PromoBox(self, f, "cp_new", lambda: {"p_model": self.m, "p_days": self.days, "p_qty": self.qty}, self.upd, rpc="realphone_promo_check")
        self.promo.frame.pack(fill="x")
        if getattr(self, "_promo_code", ""): self.promo.ent.insert(0, self._promo_code); self.promo.check()
        self.bpay = BluePay(self, f, self.upd, getattr(self, "_blue_on", False))
        self.label(self.body, "Điện thoại THẬT đặt tại shop, đã xoá sạch dữ liệu khách trước. Hết hạn máy tạm dừng — gia hạn trong 30 phút, "
                              "quá thời gian app + dữ liệu của bạn bị xoá, máy về lại shop.", self.app.f_s, DIM, wraplength=530).pack(fill="x", padx=18, pady=(14, 18))
        # ---- chân: mẫu đang chọn + tổng tiền + nút (như hộp ĐT đám mây) ----
        ft = self.foot
        self.pick_lbl = self.label(ft, "", (FONT, 10, "bold"), TXT); self.pick_lbl.pack(fill="x", padx=16, pady=(10, 0))
        self.calc = self.label(ft, "", self.app.f_s, DIM); self.calc.pack(fill="x", padx=16)
        self.qd_lbl = self.label(ft, "", (FONT, 9, "bold"), OK, wraplength=540); self.qd_lbl.pack(fill="x", padx=16)
        r = tk.Frame(ft, bg=CARD); r.pack(fill="x", padx=16)
        self.total = self.label(r, "", (FONT, 18, "bold"), MONEY); self.total.pack(side="left")
        self.bal = self.label(r, "", self.app.f_t, DIM); self.bal.pack(side="right")
        self.err = self.label(ft, "", self.app.f_s, BAD, wraplength=540); self.err.pack(fill="x", padx=16)
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        self.app.btn(bb, "Huỷ", self.close, "soft").pack(side="left")
        self.go = self.app.btn(bb, "Thuê ngay", self.order); self.go.pack(side="right")
        self.upd()

    def _set_model(self, x):
        if x == self.m: return
        self.m = x
        if self.promo: self._promo_code = self.promo.code
        if self.bpay: self._blue_on = bool(self.bpay.var.get())
        self.app.root.after_idle(lambda: self.alive and self.build())     # số máy rảnh / ghi chú đổi theo mẫu → vẽ lại

    def price_raw(self): return ctv(self.prof, num(self._md().get("price_day")) * self.days * self.qty)

    def price(self): return qd_apply(self.price_raw(), "real", self.qty)

    def pay(self):
        """(giá thường, giá sau mã, số Blue trừ, tiền trừ số dư)."""
        t0 = self.price(); pz, bp = self.promo, self.bpay
        p1 = pz.price(t0) if pz else t0; bu = bp.use(p1) if bp else 0
        return t0, p1, bu, p1 - bu

    def check(self):
        md = self._md()
        if not real_shown(md) and not self.adm: return "Mẫu máy này vừa hết máy — chọn mẫu khác hoặc quay lại sau ít phút."
        if not 1 <= self.days <= self.mx: return f"Số ngày phải từ 1 đến {self.mx}."
        if self.qty > self.qmax(): return f"Mẫu này chỉ còn {self.qmax()} máy rảnh — giảm số máy."
        return ""

    def upd(self):
        if not self.alive or not getattr(self, "go", None): return
        for r in self.rows: r.paint()
        md = self._md(); bal = num((self.prof or {}).get("balance"))
        if self.promo: self.promo.order_changed(); self._promo_code = self.promo.code
        sub0 = self.price_raw(); t0, p1, bu, tot = self.pay()
        if self.bpay: self.bpay.paint(p1); self._blue_on = bool(self.bpay.var.get())
        if getattr(self, "qd_lbl", None): self.qd_lbl.config(text=qd_hint("real", self.qty, sub0))
        self.pick_lbl.config(text=f"📱 {md.get('name')}   ·   Android {md.get('android')} · {int(num(md.get('ram')))}GB · {self.days} ngày"
                                  + (f" × {self.qty} máy" if self.qty > 1 else ""))
        self.calc.config(text=f"{vnd(num(md.get('price_day')))} × {self.days} ngày" + (f" × {self.qty} máy" if self.qty > 1 else "")
                              + (f" − {int(num(self.prof.get('ctv_discount')))}% CTV" if is_ctv(self.prof) else "")
                              + (f"  ·  🏷️ −{vnd(sub0 - t0)}" if t0 < sub0 else "")
                              + (f"  ·  🏷️ −{vnd(t0 - p1)}" if p1 < t0 else "") + (f"  ·  💎 −{blue_n(bu)} Blue" if bu > 0 else ""))
        bad = self.check()
        self.total.config(text="—" if bad else vnd(tot)); self.bal.config(text="Số dư: " + vnd(bal))
        self.err.config(text=bad or ("Số dư không đủ — cần nạp thêm " + vnd(tot - bal) + "." if tot > bal else ""), fg=BAD)
        self.go.config(text="Đang thuê…" if self.busy else ("Nạp tiền" if not bad and tot > bal else "💎 Thuê bằng Blue" if tot <= 0 and bu > 0
                                                         else "Thuê ngay" + (f" {self.qty} máy" if self.qty > 1 else "")),
                       state="disabled" if bad or self.busy else "normal", bg=LINE if bad else ACC)

    def order(self):
        if self.busy: return
        bad = self.check()
        if bad: self.err.config(text=bad, fg=BAD); return
        self.promo.ensure(self._order, self.err)

    def _order(self):
        import tkinter.messagebox as mb
        md = self._md(); sub0 = self.price_raw(); t0, p1, bu, tot = self.pay(); bal = num((self.prof or {}).get("balance")); code = self.promo.send() if self.promo else None
        if tot > bal: self.close(); return self.app.open_topup(tot - bal)
        m, d, q = self.m, self.days, self.qty; nm = (self.nm.get() or "").strip()[:40] or None
        extra = ((f"\n🏷️ Giảm số lượng: −{vnd(sub0 - t0)}" if t0 < sub0 else "")
                 + (f"\n🏷️ Mã {code}: −{vnd(t0 - p1)}" if code else "") + (f"\n💎 Trả {blue_n(bu)} Blue" if bu > 0 else ""))
        if not mb.askyesno("Xác nhận thuê máy", f"📱 {md.get('name')} · Android {md.get('android')} · {q} máy · {d} ngày" + extra + f"\n\nTrừ {vnd(tot)} từ số dư?", parent=self.win): return
        self.busy = True; self.err.config(text=""); self.upd()
        args = {"p_model": m, "p_days": d, "p_name": nm}
        if q > 1: args["p_qty"] = q
        if code: args["p_promo"] = code
        if bu > 0: args["p_blue"] = True
        def done(_):
            notify_admin(f"📱 <b>Đơn máy thật mới ({(self.cat or {}).get('name') or 'BlueReal'})</b> — app PC\n{q} máy × {md.get('name')} · Android {md.get('android')} · {d} ngày\n"
                         f"Giá: {vnd(p1)}" + (f" (mã {code})" if code else "") + (f" · 💎 {blue_n(bu)} Blue" if bu > 0 else ""), self.app.auth)
            self.busy = False; self._promo_code = ""; self._blue_on = False; BLUE["t"] = 0; OFFERS["t"] = 0
            self.close(); self.app.refresh(quiet=True)
            mb.showinfo("CloudBlue", f"Đã thuê {str(q) + ' máy ' if q > 1 else ''}{md.get('name')} · {d} ngày — máy đang được chuẩn bị (thường dưới 1 phút).", parent=self.app.root)
        def fail(e):
            self.busy = False
            if self.promo: self.promo.fail(e)
            if "Blue" in str(e): threading.Thread(target=lambda: (blue_load(self.app.auth), self.app.ui(lambda: self.alive and self.upd())), daemon=True).start()
            self.err.config(text=real_err(e)); self.upd()
        self.bg(lambda: self.app.auth.rpc("realphone_order", args), done, fail)


class RealRenewDlg(Dlg):
    """Gia hạn máy thật — như hộp gia hạn ĐT đám mây (28/11f): giá / ngày hiện tại của mẫu máy (giá CTV) · 🏷️ mã giảm giá · 💎 Blue (realphone_renew)."""
    DAYS = (1, 3, 7, 15, 30)
    def __init__(self, app, phone):
        super().__init__(app, "Gia hạn máy thật — " + (phone.get("name") or "máy"), 560, 560)
        self.p = phone; self.days = 7; self.busy = False; self.promo = self.bpay = None
        self.loading("Đang tải giá…")
        self.bg(lambda: (real_catalog(app, True), app.shop.profile()), self._loaded, lambda m: self.loading(m))

    def _loaded(self, r):
        tk = self.app.tk; cat, self.prof = r; self.clear(); p = self.p
        md = next((m for m in ((cat or {}).get("models") or []) if m.get("id") == p.get("real_model")), None)
        self.per = num((md or {}).get("price_day")); self.mx = max(1, min(90, int(num((cat or {}).get("max_days")) or 90)))
        self.label(self.body, p.get("name") or "Máy", self.app.f_h2).pack(fill="x", padx=18, pady=(16, 0))
        self.label(self.body, f"📱 Máy thật · {real_model_name(p.get('real_model'))} · {fmt_left(p.get('expires_at'))}", self.app.f_t, DIM, wraplength=500).pack(fill="x", padx=18)
        ft = self.foot
        self.sum = self.label(ft, "", self.app.f_t, TXT); self.sum.pack(fill="x", padx=16, pady=(10, 0))
        self.err = self.label(ft, "", self.app.f_s, BAD, wraplength=500); self.err.pack(fill="x", padx=16)
        bb = tk.Frame(ft, bg=CARD); bb.pack(fill="x", padx=16, pady=(6, 12))
        self.app.btn(bb, "Huỷ", self.close, "soft").pack(side="left")
        if not self.per:
            self.err.config(text="Mẫu máy này tạm ngừng gia hạn — nhắn shop."); return
        f = self.section("Gia hạn thêm", f"tối đa {self.mx} ngày")
        self.cd = Chips(self.app, f, [(d, f"{d} ngày") for d in self.DAYS if d <= self.mx], lambda: self.days, lambda v: self._set(v, True), self.upd, wrap=5)
        self.cd.frame.pack(fill="x")
        line = tk.Frame(f, bg=BG); line.pack(fill="x", pady=(4, 0))
        self.label(line, "Số ngày khác:", self.app.f_s, DIM).pack(side="left")
        self.x = tk.Entry(line, width=6, font=(FONT, 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat"); self.x.pack(side="left", padx=6, ipady=4)
        def typed(_e=None):
            try: v = int(self.x.get())
            except ValueError: return
            if 1 <= v <= self.mx: self._set(v, False); self.upd()
        self.x.bind("<KeyRelease>", typed)
        f = self.section("Mã giảm giá · Blue")
        self.promo = PromoBox(self, f, "cp_renew", lambda: {"p_phone": self.p["id"], "p_days": self.days}, self.upd, rpc="realphone_promo_check")
        self.promo.frame.pack(fill="x")
        self.bpay = BluePay(self, f, self.upd)
        self.go = self.app.btn(bb, "Gia hạn", self.renew); self.go.pack(side="right")
        self.upd()

    def _set(self, v, clear):
        self.days = v
        if clear: self.x.delete(0, "end")

    def pay(self):
        t0 = ctv(self.prof, self.per * self.days); pz, bp = self.promo, self.bpay
        p1 = pz.price(t0) if pz else t0; bu = bp.use(p1) if bp else 0
        return t0, p1, bu, p1 - bu

    def upd(self):
        if not self.alive or not getattr(self, "go", None): return
        self.cd.paint()
        if self.promo: self.promo.order_changed()
        t0, p1, bu, tot = self.pay(); bal = num((self.prof or {}).get("balance"))
        if self.bpay: self.bpay.paint(p1)
        exp = parse_iso(self.p.get("expires_at")); base = max(now_utc(), exp) if exp else now_utc()
        new = (base + datetime.timedelta(days=self.days)).astimezone().strftime("%H:%M %d/%m/%Y")
        self.sum.config(text=f"Đơn giá {vnd(ctv(self.prof, self.per))} / ngày" + (f" (CTV −{int(num(self.prof.get('ctv_discount')))}%)" if is_ctv(self.prof) else "")
                        + f"  ·  Hạn mới: {new}\nThanh toán: {vnd(tot)}" + (f" (🏷️ −{vnd(t0 - p1)})" if p1 < t0 else "")
                        + (f" (💎 −{blue_n(bu)} Blue)" if bu > 0 else "") + f"   ·   Số dư: {vnd(bal)}")
        self.err.config(text="" if tot <= bal else "Số dư không đủ — cần nạp thêm " + vnd(tot - bal) + ".")
        self.go.config(text="Đang gia hạn…" if self.busy else (("💎 " if tot <= 0 and bu > 0 else "") + f"Gia hạn {self.days} ngày" if tot <= bal else "Nạp tiền"),
                       state="disabled" if self.busy else "normal")

    def renew(self):
        if self.busy: return
        self.promo.ensure(self._renew, self.err)

    def _renew(self):
        import tkinter.messagebox as mb
        t0, p1, bu, tot = self.pay(); bal = num((self.prof or {}).get("balance")); code = self.promo.send()
        if tot > bal: self.close(); return self.app.open_topup(tot - bal)
        extra = (f"\n🏷️ Mã {code}: −{vnd(t0 - p1)}" if code else "") + (f"\n💎 Trả {blue_n(bu)} Blue" if bu > 0 else "")
        if not mb.askyesno("Gia hạn", f"Gia hạn “{self.p.get('name')}” thêm {self.days} ngày, trừ {vnd(tot)} từ số dư?" + extra, parent=self.win): return
        self.busy = True; self.err.config(text=""); self.upd(); d = self.days
        args = {"p_id": self.p["id"], "p_days": d}
        if code: args["p_promo"] = code
        if bu > 0: args["p_blue"] = True
        def done(_):
            self.busy = False; BLUE["t"] = 0; self.close(); self.app.refresh(quiet=True)
            mb.showinfo("CloudBlue", f"Đã gia hạn +{d} ngày — máy chủ ghi hạn mới trong ít giây.", parent=self.app.root)
        def fail(e):
            self.busy = False; self.promo.fail(e); self.err.config(text=real_err(e)); self.upd()
        self.bg(lambda: self.app.auth.rpc("realphone_renew", args), done, fail)

class LookDlg(Dlg):
    """16/11 · 🎨 Giao diện: thanh chỉnh CỠ CHỮ 80–130% (bấm Áp dụng → app mở lại với cỡ mới, nhớ theo máy) · ẩn / hiện ô ưu đãi đầu danh sách."""
    def __init__(self, app):
        super().__init__(app, "Giao diện", 520, 616)
        tk = app.tk; self.cur = ui_scale()
        self.label(self.body, "🔍 Cỡ chữ của app", app.f_h2).pack(fill="x", padx=18, pady=(16, 0))
        self.val = self.label(self.body, "", app.f_t, TXT); self.val.pack(fill="x", padx=18, pady=(4, 0))
        self.var = tk.IntVar(value=self.cur)
        self.sc = tk.Scale(self.body, from_=UI_MIN, to=UI_MAX, resolution=UI_STEP, orient="horizontal", variable=self.var, showvalue=False,
                           command=lambda *_: self.upd(), bg=ACC, fg=TXT, troughcolor=LINE, activebackground="#4b8cff", highlightthickness=0, bd=0,
                           sliderlength=34, width=18, sliderrelief="flat", cursor="hand2")
        self.sc.pack(fill="x", padx=18, pady=(6, 0))
        ends = tk.Frame(self.body, bg=BG); ends.pack(fill="x", padx=18)
        self.label(ends, f"nhỏ {UI_MIN}%", app.f_s, DIM).pack(side="left"); self.label(ends, f"to {UI_MAX}%", app.f_s, DIM).pack(side="right")
        box = tk.Frame(self.body, bg=CARD, highlightbackground=LINE, highlightthickness=1); box.pack(fill="x", padx=18, pady=(10, 0))
        self.demo = tk.Label(box, text="Chữ mẫu: Máy 6GB · 6 nhân · 60 FPS", fg=TXT, bg=CARD, anchor="w"); self.demo.pack(fill="x", padx=12, pady=10)
        self.label(self.body, "Kéo sang phải cho chữ TO hơn, sang trái cho NHỎ hơn rồi bấm Áp dụng. App sẽ tự mở lại cửa sổ danh sách với cỡ mới — "
                              "các cửa sổ máy đang mở không bị đóng.", app.f_s, DIM, wraplength=470).pack(fill="x", padx=18, pady=(8, 0))
        lr = tk.Frame(self.body, bg=BG); lr.pack(fill="x", padx=18, pady=(14, 0))            # 16/11c: 🌐 Tiếng Việt / English
        self.label(lr, "🌐 Ngôn ngữ · Language", app.f_h2).pack(side="left")
        for code, name in (("en", "English"), ("vi", "Tiếng Việt")):
            b = app.btn(lr, ("✓ " if LANG == code else "") + name, lambda c=code: self.app.set_lang(c), "soft" if LANG == code else "ghost", dim=False)
            b.pack(side="right", padx=(6, 0))
            if LANG == code: b.config(state="disabled")
        tr = tk.Frame(self.body, bg=BG); tr.pack(fill="x", padx=18, pady=(12, 0))            # 03/12: 🌙 Tối (Thuỷ đêm) / ☀ Sáng (Trời xanh)
        self.label(tr, L("🎨 Màu giao diện", "🎨 Colour theme"), app.f_h2).pack(side="left")
        for code, name in (("light", L("☀ Sáng (mới)", "☀ Light (new)")), ("dark", L("🌙 Tối", "🌙 Dark"))):
            cur = (code == "light") == LIGHT
            b = app.btn(tr, ("✓ " if cur else "") + name, lambda c=code: self.app.set_theme(c), "soft" if cur else "ghost", dim=False)
            b.pack(side="right", padx=(6, 0))
            if cur: b.config(state="disabled")
        self.pv = tk.BooleanVar(value=not prefs().get("promo_hide"))
        tk.Checkbutton(self.body, text="Hiện ô ưu đãi · vòng quay ở đầu danh sách máy", variable=self.pv, command=self.promo, font=app.f_t,
                       fg=TXT, bg=BG, selectcolor=CARD, activebackground=BG, activeforeground=TXT, anchor="w", cursor="hand2",
                       highlightthickness=0, bd=0).pack(fill="x", padx=14, pady=(14, 12))
        self.dv = tk.BooleanVar(value=prefs().get("dock", True) is not False)          # 17/11d
        tk.Checkbutton(self.body, text=L("Mở máy ngay trong cửa sổ app (ô bên phải, mở nhiều máy cùng lúc được) — tắt để mở cửa sổ riêng như trước",
                                         "Open phones inside the app window (right panel, several at once) — off = separate windows"),
                       variable=self.dv, command=lambda: prefs({"dock": bool(self.dv.get())}), font=app.f_t, fg=TXT, bg=BG, anchor="w",
                       cursor="hand2", wraplength=440, justify="left").pack(fill="x", padx=14, pady=(0, 12))
        self.kv = tk.BooleanVar(value=prefs().get("keep_alive", True) is not False)    # 04/12d
        tk.Checkbutton(self.body, text=L("Giữ kết nối máy vừa rời 5 phút (chuyển lại máy cũ tức thì, tối đa 3 máy)",
                                         "Keep left phone connected for 5 min (instant switch back, up to 3 phones)"),
                       variable=self.kv, command=lambda: prefs({"keep_alive": bool(self.kv.get())}), font=app.f_t, fg=TXT, bg=BG, anchor="w",
                       cursor="hand2", wraplength=440, justify="left").pack(fill="x", padx=14, pady=(0, 12))
        self.uv = tk.BooleanVar(value=vt_classic())                                    # 12/12a (#108): lối lùi an toàn về giao diện cũ
        tk.Checkbutton(self.body, text=L("Dùng giao diện cũ (danh sách thẻ như trước)", "Use the old layout (card list as before)"),
                       variable=self.uv, command=self.classic, font=app.f_t, fg=TXT, bg=BG, anchor="w",
                       cursor="hand2", wraplength=440, justify="left").pack(fill="x", padx=14, pady=(0, 12))
        bb = tk.Frame(self.foot, bg=CARD); bb.pack(fill="x", padx=16, pady=12)
        app.btn(bb, "Đóng", self.close, "soft").pack(side="left")
        self.go = app.btn(bb, "Áp dụng", self.apply); self.go.pack(side="right")
        app.btn(bb, "Mặc định 100%", lambda: (self.var.set(100), self.upd()), "ghost").pack(side="right", padx=8)
        self.upd()

    def value(self):
        try: v = int(round(float(self.var.get()) / UI_STEP)) * UI_STEP
        except Exception: v = self.cur
        return max(UI_MIN, min(UI_MAX, v))

    def upd(self):
        v = self.value(); ch = v != self.cur
        self.val.config(text=f"{v}%" + (" (mặc định)" if v == 100 else "") + (f"  ·  đang dùng {self.cur}%" if ch else ""))
        self.demo.config(font=(FONT, max(6, int(round(10 * v / self.cur)))))            # hộp này đang vẽ ở cỡ hiện tại → chữ mẫu theo tỉ lệ
        self.go.config(state="normal" if ch else "disabled", bg=ACC if ch else LINE)

    def promo(self):
        prefs({"promo_hide": not self.pv.get()}); self.app._promo_sig = None; self.app._paint_promo()

    def classic(self):
        """12/12a (#108): "Dùng giao diện cũ" → vẽ lại màn chính ngay (giao diện cũ = y nguyên mã cũ) · máy đang mở trong app giữ nguyên."""
        prefs({"ui_classic": bool(self.uv.get())})
        try: self.app.show_list()
        except Exception: log("ui classic:", traceback.format_exc())
        try:
            if self.app.dockp: self.app.dockp._relabel(); self.app.dockp._place()
        except Exception: pass

    def apply(self):
        v = self.value()
        if v == self.cur: return
        prefs({"ui_scale": v}); self.close(); self.app.restart_ui()


APP_NAMES = {"com.roblox.client": "Roblox", "com.facebook.katana": "Facebook", "com.zing.zalo": "Zalo", "org.telegram.messenger": "Telegram",
             "com.zhiliaoapp.musically": "TikTok", "com.ss.android.ugc.trill": "TikTok", "com.android.chrome": "Chrome",
             "com.termux": "Termux", "com.termux.api": "Termux:API", "com.termux.boot": "Termux:Boot", "bin.mt.plus": "MT Manager",
             "org.mozilla.firefox": "Firefox", "com.discord": "Discord", "com.whatsapp": "WhatsApp", "com.google.android.youtube": "YouTube"}


def app_label(pkg): return APP_NAMES.get(pkg, pkg)


def px_status(j):
    """🌐 Proxy (cpapi GET <máy>/proxy) → (dòng 1, màu, dòng 2, màu) cho thẻ Proxy. Giống hộp Proxy trên web / app điện thoại."""
    if not j.get("set"): return L("Chưa dùng proxy", "No proxy"), TXT, L("Máy đang đi mạng của máy chủ.", "The phone uses the server's network."), DIM
    s = j.get("state") or {}
    kind = {"socks5": "SOCKS5", "http": "HTTP"}.get(s.get("kind") or j.get("kind"), L("Tự nhận", "Auto"))
    head = f"{j.get('show') or '?'} · {kind}"
    if not j.get("online"): return head, TXT, L("Máy đang tắt — proxy tự bật khi máy bật.", "The phone is off — the proxy turns on when it starts."), WARN
    if s.get("alive") and s.get("mode") == "proxy":
        return head, TXT, L("✅ Đang chạy qua proxy", "✅ Running through the proxy") + (L(" · IP ra ", " · exit IP ") + str(s["ip"]) if s.get("ip") else "") + (f" · {s['ms']} ms" if s.get("ms") else ""), OK
    if s.get("alive") and s.get("mode") == "direct":
        return head, TXT, L("⚠ Proxy chưa dùng được", "⚠ The proxy doesn't work yet") + (": " + str(s["err"]) if s.get("err") else "") + \
            L(" — máy tạm đi mạng thường, tự thử lại mỗi 15 giây.", " — the phone uses the normal network for now and retries every 15 s."), WARN
    if s.get("mode") == "crashed":
        return head, TXT, L("❌ Proxy đã dừng", "❌ The proxy stopped") + (": " + str(s["err"]) if s.get("err") else "") + L(" — bấm Áp dụng lại.", " — tap Re-apply."), BAD
    return head, TXT, L("Proxy chưa chạy — bấm Áp dụng lại.", "The proxy isn't running — tap Re-apply."), WARN


def missing(m):
    """Máy chủ chưa lên bản có chức năng này → nói rõ thay vì lỗi khó hiểu."""
    return "Máy chủ của máy này chưa có tính năng này — đang được cập nhật, thử lại sau." if "Không có chức năng" in (m or "") else m


class ToolsDlg(Dlg):
    """CÔNG CỤ của 1 máy — đủ như bảng Công cụ của app điện thoại, chia thẻ:
       Màn hình: xoay ngang / dọc, độ rộng nhỏ nhất · Cài app: file APK / file khác / link · Ứng dụng: mở, dừng, xoá dữ liệu, gỡ
       · Clone tab: chạy thêm bản 2, 3… của 1 app (VD Roblox chính thức), mỗi bản 1 hồ sơ riêng để đăng nhập acc khác
       · Khác: mở link, vị trí GPS, chụp màn, nút nguồn, root, khởi động lại. Gọi cpapi qua đường thẳng tới máy chủ (CpClient)."""
    TABS = [("screen", "Màn hình"), ("install", "Cài app"), ("store", "Kho app"), ("apps", "Ứng dụng"), ("clone", "Clone tab"), ("root", "Root"), ("proxy", "Proxy"), ("more", "Khác")]
    REAL_TABS = ("screen", "install", "apps", "more")
    SW = [320, 360, 411, 480, 540, 600, 720, 800]

    def __init__(self, app, phone, tab=None):
        super().__init__(app, "Công cụ — " + (phone.get("name") or "máy"), 640, 720)
        self.p = phone; self.cp = CpClient(app.auth, phone["id"]); self.busy = False
        self.pkg, self.n, self.apps, self.counts, self.max = None, 1, [], {}, 4
        self.dens = None; self.dens_busy = False; self.loaded = set(); self.jobs_on = set()
        self.real = bool(phone.get("real_device"))      # 28/11 · SQL v70: 📱 máy thật → chỉ Cài app · Ứng dụng · Khác (cpapi 28/11e chặn phần giả lập)
        tabs = [t for t in self.TABS if t[0] in self.REAL_TABS] if self.real else self.TABS
        tk = app.tk; names = dict(self.TABS); shown = dict(tabs)
        if tab not in shown: tab = prefs().get("tools_tab")
        self.tab = tab if tab in shown else tabs[0][0]
        hdr = tk.Frame(self.win, bg=BG); hdr.pack(side="top", fill="x", padx=16, pady=(12, 0), before=self.body.master.master)   # thẻ đứng yên, phần dưới cuộn
        self.c_tab = Chips(app, hdr, tabs, lambda: self.tab, lambda v: setattr(self, "tab", v), self._show_tab, wrap=4)   # 22/11: 8 thẻ → 2 hàng
        self.c_tab.frame.pack(fill="x")
        self.pages = {k: tk.Frame(self.body, bg=BG) for k in names}
        self._page_screen(); self._page_install(); self._page_store(); self._page_apps(); self._page_clone(); self._page_root(); self._page_proxy(); self._page_more()
        bb = tk.Frame(self.foot, bg=CARD); bb.pack(fill="x", padx=16, pady=10)
        self.app.btn(bb, "Làm mới", self.refresh, "soft").pack(side="left")
        self.app.btn(bb, "Đóng", self.close, "soft").pack(side="right")
        self._show_tab()

    def close(self):
        super().close()
        if getattr(self.app, "tools_only", False):
            try: self.app.root.destroy()
            except Exception: pass

    def say(self, lbl, text, col=TXT):
        if self.alive and lbl.winfo_exists(): lbl.config(text=text, fg=col)

    @staticmethod
    def _wrap(lb, pad=6):
        """22/11: xuống dòng theo đúng bề rộng thật của chỗ chứa (wraplength cố định 580 bị cắt chữ khi trang hẹp hơn)."""
        lb.bind("<Configure>", lambda e: e.width > 60 and lb.config(wraplength=e.width - pad), add="+")
        return lb

    def muted(self, parent, text):
        self._wrap(self.label(parent, text, self.app.f_s, DIM, wraplength=540)).pack(fill="x")

    def msg(self, parent, pady=(8, 0)):
        lb = self._wrap(self.label(parent, "", (FONT, 10, "bold"), TXT, wraplength=540)); lb.pack(fill="x", pady=pady)
        return lb

    def _show_tab(self):
        for f in self.pages.values(): f.pack_forget()
        self.pages[self.tab].pack(fill="x", pady=(0, 16))
        self.c_tab.paint(); prefs({"tools_tab": self.tab})
        cv = self.app.scrollers.get(str(self.win))
        if cv is not None:
            try: cv.yview_moveto(0)
            except Exception: pass
        if self.tab not in self.loaded: self.refresh()

    def refresh(self):
        """Đọc lại dữ liệu của thẻ đang mở (màn hình máy / danh sách app)."""
        self.loaded.add(self.tab)
        if self.tab == "screen": self.load_density()
        elif self.tab in ("apps", "clone"): self.loaded.update(("apps", "clone")); self.load()
        elif self.tab == "root": self.load_root()
        elif self.tab == "proxy": self.load_proxy()
        elif self.tab == "store": self.load_store()

    def _bgjob(self, lbl, start, first):
        """Việc chạy lâu trên máy chủ (root, khởi động lại…): gửi → theo dõi mã việc → báo kết quả vào lbl."""
        if lbl in self.jobs_on: return
        self.jobs_on.add(lbl); self.say(lbl, first, WARN)
        def job():
            try:
                j = start()
                msg = self.cp.wait_job(j["job"], lambda m: self.app.ui(lambda: self.say(lbl, m, WARN))) if j.get("job") else (j.get("msg") or "Xong.")
                self.app.ui(lambda: self.say(lbl, ("" if msg[:1] in ("✅", "⏳") else "✓ ") + msg, OK))
            except Exception as e:
                m = str(e) or "Có lỗi."; log("tools job:", m); self.app.ui(lambda: self.say(lbl, "✗ " + missing(m), BAD))
            finally:
                self.app.ui(lambda: self.jobs_on.discard(lbl))
        threading.Thread(target=job, daemon=True).start()

    # ================= thẻ MÀN HÌNH: xoay + độ rộng nhỏ nhất =================
    def _page_screen(self):
        tk = self.app.tk; pg = self.pages["screen"]
        f = self.section("Tab cửa sổ nhỏ", parent=pg)                     # 23/11 · 🗗 như Redfinger
        self.muted(f, "Mở app (VD Roblox) rồi bấm Thu nhỏ tab: app thành cửa sổ nhỏ ngay trên màn hình máy, vẫn chạy và bấm được. "
                      "Mở tab khác (VD bản clone) rồi thu nhỏ tiếp. Kéo thanh trên cùng của cửa sổ để dời, kéo mép để đổi cỡ.")
        self.muted(f, "Game bị tràn viền trong cửa sổ: bấm vào cửa sổ đó rồi bấm Mở lại vừa khung (game khởi động lại, vẽ đúng cỡ cửa sổ).")
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(8, 0))
        self.app.btn(r, "Thu nhỏ tab", lambda: self.win("mini")).pack(side="left")
        self.app.btn(r, "Sắp xếp tab", lambda: self.win("tile"), "soft").pack(side="left", padx=(8, 0))
        self.app.btn(r, "Phóng to tab", lambda: self.win("full"), "soft").pack(side="left", padx=(8, 0))
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(8, 0))                                      # 23/11b · hàng riêng (chữ dài)
        self.app.btn(r, "Mở lại vừa khung", self.win_refit, "soft").pack(side="left")
        self.muted(f, "Bấm vào 1 cửa sổ rồi bấm Cửa sổ to hơn / nhỏ hơn để đổi cỡ cửa sổ đó. Màn ngang rộng: màn chính nằm ngang, chữ nhỏ lại, "
                      "xếp được nhiều tab clone hơn.")
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(8, 0))                                      # 23/11c · khách tự cho cửa sổ to / nhỏ
        self.app.btn(r, "Cửa sổ to hơn", lambda: self.win("grow"), "soft").pack(side="left")
        self.app.btn(r, "Cửa sổ nhỏ hơn", lambda: self.win("shrink"), "soft").pack(side="left", padx=(8, 0))
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(8, 0))                                      # 03/12e · màn hình chính CloudBlue trong máy to / nhỏ hơn
        self.app.btn(r, "Hiển thị to hơn", lambda: self.home_ui("bigger"), "soft").pack(side="left")
        self.app.btn(r, "Hiển thị nhỏ hơn", lambda: self.home_ui("smaller"), "soft").pack(side="left", padx=(8, 0))
        try: self.bg(lambda: self.cp.json("POST", "home", {"do": "lang", "lang": L("vi", "en")}, timeout=30), lambda j: None, lambda m: None)   # báo ngôn ngữ của khách cho màn hình chính
        except Exception: pass
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(8, 0))                                      # 23/11c · màn ngang rộng (600 dp + khoá ngang)
        self.app.btn(r, "Màn ngang rộng", self.win_wide, "soft").pack(side="left")
        self.app.btn(r, "Màn dọc như cũ", lambda: self.win("narrow"), "soft").pack(side="left", padx=(8, 0))
        self.win_msg = self.msg(f)
        f = self.section("Xoay màn", parent=pg)
        self.muted(f, "Khoá màn máy NGANG hoặc DỌC (giữ luôn cả khi tắt app). Game chỉ chạy màn ngang vẫn tự xoay ngang. "
                      "Cửa sổ máy trên máy tính tự xoay theo — không phải nghiêng đầu.")
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(8, 0))
        self.app.btn(r, "▭  Màn ngang", lambda: self.rotate("land")).pack(side="left")
        self.app.btn(r, "▯  Màn dọc", lambda: self.rotate("port"), "soft").pack(side="left", padx=(8, 0))
        self.rot_msg = self.msg(f)
        f = self.section("Độ rộng nhỏ nhất (Smallest width)", parent=pg)
        self.muted(f, "Như \"Độ rộng nhỏ nhất\" trong Tuỳ chọn nhà phát triển của Android: số càng LỚN thì chữ, biểu tượng, cửa sổ app càng NHỎ — "
                      "màn chứa được nhiều hơn (VD xếp nhiều tab clone). Số càng nhỏ thì mọi thứ càng to.")
        self.dens_now = self.label(f, "Đang đọc màn hình máy…", (FONT, 11, "bold"), TXT); self.dens_now.pack(fill="x", pady=(8, 2))
        self.c_sw = Chips(self.app, f, [(v, f"{v} dp") for v in self.SW], lambda: (self.dens or {}).get("sw"), self.set_density, lambda: None, wrap=4)
        self.c_sw.frame.pack(fill="x", pady=(4, 0))
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(8, 0))
        self.label(r, "Số khác (240 – 1600):", self.app.f_t, DIM).pack(side="left")
        self.sw_ent = tk.Entry(r, font=(FONT, 11), width=7, bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
        self.sw_ent.pack(side="left", padx=6, ipady=5); self.sw_ent.bind("<Return>", lambda e: self.custom_density())
        self.app.btn(r, "Đặt", self.custom_density).pack(side="left")
        self.sw_reset = self.app.btn(r, "Trả về mặc định", lambda: self.set_density(0, True), "soft"); self.sw_reset.pack(side="right")
        self.dens_msg = self.msg(f)

    def home_ui(self, do):
        """03/12e · 🏠 màn hình chính CloudBlue trong máy: to / nhỏ hơn 1 nấc (cpapi /home). Máy cũ chưa có giao diện này → home: false."""
        # 03/12: đổi cỡ hiển thị của CẢ máy (DPI) 1 nấc ~12% qua /density (dp càng nhỏ → chữ / biểu tượng càng to; giới hạn 240–1600 dp như máy chủ)
        big = do == "bigger"
        self.say(self.win_msg, L("Đang đổi cỡ hiển thị…", "Changing the display size…"), WARN)
        def job():
            c = self.cp.json("GET", "density", timeout=30)
            cur = int(c.get("sw") or 360); sw = max(240, min(1600, int(round(cur / 1.12 if big else cur * 1.12))))
            if sw == cur: return {"edge": True}
            return self.cp.json("POST", "density", {"sw": sw}, timeout=40)
        def ok(j):
            if j.get("edge"): return self.say(self.win_msg, L("Đã ở mức to nhất.", "Already at the biggest size.") if big else L("Đã ở mức nhỏ nhất.", "Already at the smallest size."), WARN)
            self.say(self.win_msg, "✓ " + (L("Chữ và biểu tượng đã to hơn — bấm lần nữa để to thêm.", "Text and icons are bigger — click again for more.") if big
                                          else L("Chữ và biểu tượng đã nhỏ hơn — bấm lần nữa để nhỏ thêm.", "Text and icons are smaller — click again for more.")), OK)
        self.bg(job, ok, lambda m: self.say(self.win_msg, "✗ " + missing(m), BAD))

    def win(self, what):
        """🗗 Tab cửa sổ nhỏ: thu nhỏ app đang mở / sắp xếp / phóng to / mở lại vừa khung (cpapi /win)."""
        self.say(self.win_msg, {"mini": "Đang thu nhỏ tab…", "tile": "Đang sắp xếp tab…", "refit": "Đang mở lại game trong cửa sổ…",
                                "grow": "Đang cho cửa sổ to hơn…", "shrink": "Đang cho cửa sổ nhỏ hơn…", "wide": "Đang bật màn ngang rộng…",
                                "narrow": "Đang trả màn dọc như cũ…"}.get(what, "Đang phóng to tab…"), WARN)
        def ok(j):
            m = T(j.get("msg") or "Xong.")
            if j.get("fit") == "ask" and what != "refit":    # 23/11d: game chưa chắc vẽ lại theo cỡ cửa sổ → nhắc nút Mở lại vừa khung ngay bên dưới
                m += L(" Hình game chưa vừa cửa sổ thì bấm Mở lại vừa khung.", " If the game doesn't fit its window, click Refit to window.")
            self.say(self.win_msg, "✓ " + m, OK)
        self.bg(lambda: self.cp.json("POST", "win", {"do": what}, timeout=100), ok, lambda m: self.say(self.win_msg, "✗ " + missing(m), BAD))

    def win_refit(self):
        """23/11b · 🖼 Mở lại vừa khung: game "cũ" dựng khung 1 lần → thu nhỏ bị tràn viền → máy chủ mở lại game NGAY TRONG cửa sổ trên cùng
           cho game vẽ đúng cỡ cửa sổ. Game khởi động lại → hỏi trước."""
        import tkinter.messagebox as mb
        if not mb.askyesno("Mở lại vừa khung", "Mở lại game của cửa sổ trên cùng (cửa sổ bạn vừa bấm vào) ngay trong cửa sổ đó cho vừa khung?\n\n"
                                               "Game sẽ khởi động lại — vào lại trận nếu cần.", parent=self.win_msg.winfo_toplevel()): return
        self.win("refit")

    def win_wide(self):
        """23/11c · 🖥 Màn ngang rộng: độ rộng nhỏ nhất 600 dp + khoá ngang → màn chính nằm ngang, chứa nhiều tab clone. App đang mở có thể vẽ lại → hỏi trước."""
        import tkinter.messagebox as mb
        if not mb.askyesno("Màn ngang rộng", "Bật màn ngang rộng? Màn chính nằm ngang, chữ / biểu tượng nhỏ lại để xếp được nhiều tab clone hơn.\n\n"
                                             "App đang mở có thể tải lại giao diện. Bấm Màn dọc như cũ để trả lại.", parent=self.win_msg.winfo_toplevel()): return
        self.win("wide")

    def rotate(self, to):
        land = to == "land"; self.say(self.rot_msg, "Đang xoay ngang…" if land else "Đang xoay dọc…", WARN)
        def ok(j):
            m = j.get("msg") or ("Đã khoá màn NGANG." if land else "Đã khoá màn DỌC.")
            if "turned" in j: self.say(self.rot_msg, "✓ " + m, OK); return      # 23/11d: máy chủ mới xoay thật + tự nói rõ kết quả
            self.say(self.rot_msg, "✓ " + m + (" App / game hỗ trợ ngang sẽ hiện ngang; app chỉ chạy màn dọc thì vẫn dọc." if land else ""), OK)
        self.bg(lambda: self.cp.json("POST", "rotate", {"to": to, "dir": 1 if land else 0}, timeout=75), ok,
                lambda m: self.say(self.rot_msg, "✗ " + missing(m), BAD))

    def _paint_density(self):
        d = self.dens or {}
        if d.get("sw"): self.say(self.dens_now, f"Đang dùng: {d['sw']} dp" + (f"   ·   mặc định của máy: {d['sw_default']} dp" if d.get("sw_default") else ""), TXT)
        if self.sw_reset.winfo_exists(): self.sw_reset.config(text=f"Trả về mặc định ({d['sw_default']} dp)" if d.get("sw_default") else "Trả về mặc định")
        self.c_sw.paint()

    def load_density(self):
        self.say(self.dens_now, "Đang đọc màn hình máy…", DIM)
        def got(j):
            self.dens = j; self._paint_density()
        self.bg(lambda: self.cp.json("GET", "density", timeout=30), got, lambda m: self.say(self.dens_now, "✗ " + missing(m), BAD))

    def custom_density(self):
        try: v = int(self.sw_ent.get().strip())
        except ValueError: v = 0
        if not 240 <= v <= 1600: self.say(self.dens_msg, "Nhập số từ 240 đến 1600 (dp).", BAD); return
        self.set_density(v)

    def set_density(self, sw, reset=False):
        if self.dens_busy: return
        self.dens_busy = True
        self.say(self.dens_msg, "Đang trả về mặc định…" if reset else f"Đang đặt {sw} dp…", WARN)
        def ok(j):
            self.dens_busy = False
            if j.get("sw"): self.dens = j
            self._paint_density(); self.say(self.dens_msg, "✓ " + (j.get("msg") or "Đã đổi."), OK)
        def fail(m):
            self.dens_busy = False; self.say(self.dens_msg, "✗ " + missing(m), BAD)
        self.bg(lambda: self.cp.json("POST", "density", {"reset": True} if reset else {"sw": int(sw)}, timeout=40), ok, fail)

    # ================= thẻ CÀI APP: file APK / file khác / link =================
    def _page_install(self):
        tk = self.app.tk; pg = self.pages["install"]
        f = self.section("Cài app / chép file vào máy", parent=pg)
        self.muted(f, "File .apk / .apks / .xapk / .apkm → cài vào máy. File khác (ảnh, video, tài liệu…) → chép vào thư mục Download của máy.")
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(8, 0))
        self.pick_btn = self.app.btn(r, "Chọn file trên máy tính…", self.pick); self.pick_btn.pack(side="left")
        lr = tk.Frame(f, bg=BG); lr.pack(fill="x", pady=(8, 0))
        self.link = tk.Entry(lr, font=(FONT, 10), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
        self.link.pack(side="left", fill="x", expand=True, ipady=6)
        self.link_btn = self.app.btn(lr, "Cài từ link", self.from_link, "soft"); self.link_btn.pack(side="left", padx=(6, 0))
        self.label(f, "Link tải trực tiếp file (thường kết thúc bằng .apk), không phải link trang web.", self.app.f_s, DIM).pack(fill="x", pady=(2, 0))
        self.up_msg = self.msg(f)

    def pick(self):
        from tkinter import filedialog
        if self.busy: return
        fp = filedialog.askopenfilename(parent=self.win, title="Chọn file để cài / chép vào máy",
                                        filetypes=[("App Android", "*.apk *.apks *.xapk *.apkm"), ("Tất cả file", "*.*")])
        if not fp: return
        mb_ = os.path.getsize(fp) / 1048576
        if mb_ > 4096: self.say(self.up_msg, "File lớn hơn 4GB — không gửi được.", BAD); return
        self._run_upload(lambda prog: self.cp.upload(fp, prog), os.path.basename(fp))

    def from_link(self):
        u = self.link.get().strip()
        if self.busy or not u: return
        if not re.match(r"^https?://\S+$", u): self.say(self.up_msg, "Link phải bắt đầu bằng http:// hoặc https://", BAD); return
        self._run_upload(lambda prog: self.cp.json("POST", "fromurl", {"url": u}).get("job"), u[-60:])

    def _run_upload(self, start, title):
        self.busy = True
        for b in (self.pick_btn, self.link_btn): b.config(state="disabled")
        self.say(self.up_msg, f"Đang gửi {title}…", WARN)
        t0 = [time.time()]
        def prog(done, total):
            sp = done / max(0.5, time.time() - t0[0]) / 1048576
            self.app.ui(lambda: self.say(self.up_msg, f"Đang tải lên {done * 100 // total}%  ({done / 1048576:.1f} / {total / 1048576:.1f} MB · {sp:.1f} MB/s)…", WARN))
        def job():
            try:
                jid = start(prog)
                if not jid: raise ApiError(0, "Máy chủ chưa nhận việc — thử lại.")
                self.app.ui(lambda: self.say(self.up_msg, "Đang cài / chép vào máy…", WARN))
                msg = self.cp.wait_job(jid, lambda m: self.app.ui(lambda: self.say(self.up_msg, m, WARN)))
                self.app.ui(lambda: (self.say(self.up_msg, "✓ " + msg, OK), self.loaded.difference_update(("apps", "clone"))))
            except Exception as e:
                m = str(e) or "Có lỗi."; log("tools upload:", traceback.format_exc())
                self.app.ui(lambda: self.say(self.up_msg, "✗ " + m, BAD))
            finally:
                def done():
                    self.busy = False
                    for b in (self.pick_btn, self.link_btn):
                        if b.winfo_exists(): b.config(state="normal")
                self.app.ui(done)
        threading.Thread(target=job, daemon=True).start()

    # ================= danh sách app (dùng chung cho thẻ Ứng dụng + Clone tab) =================
    def load(self, _retry=False):
        if not self.alive: return
        for box in (self.clone_box, self.apps_box):
            for w in box.winfo_children(): w.destroy()
            self.label(box, "Đang đọc danh sách app trong máy…", self.app.f_t, DIM).pack(fill="x")
        def got(r):
            a, c = r
            raw_apps = list((a or {}).get("apps") or [])
            self.counts = dict((c or {}).get("counts") or {}); self.max = int(num((c or {}).get("max")) or 4)
            self.apps = list(dict.fromkeys(p for p in raw_apps + list(self.counts.keys()) if p))
            if not self.apps and not _retry:
                try:
                    self.app.root.after(2000, lambda: self.alive and self.load(_retry=True))
                    return
                except Exception: pass
            if self.pkg not in self.apps: self.pkg = "com.roblox.client" if "com.roblox.client" in self.apps else (self.apps[0] if self.apps else None)
            self.n = max(1, min(self.max, self.counts.get(self.pkg, 0) + 1)) if self.pkg else 1
            self.draw(); self.draw_apps()
        def fail(m):
            for box in (self.clone_box, self.apps_box):
                for w in box.winfo_children(): w.destroy()
            self.say(self.cl_msg, "✗ " + m, BAD); self.say(self.ap_msg, "✗ " + m, BAD)
            self.loaded.difference_update(("apps", "clone"))
        self.bg(lambda: (self.cp.json("GET", "apps"), self.cp.json("GET", "clone")), got, fail)

    # ================= thẻ ỨNG DỤNG: mở / dừng / xoá dữ liệu / gỡ =================
    def _page_apps(self):
        pg = self.pages["apps"]
        f = self.section("Ứng dụng trong máy", parent=pg)
        self.muted(f, "App bạn đã cài (không gồm app hệ thống). Mở = mở toàn màn hình (game cần màn ngang tự xoay ngang).")
        self.apps_box = self.app.tk.Frame(f, bg=BG); self.apps_box.pack(fill="x", pady=(8, 0))
        self.ap_msg = self.msg(f)

    def draw_apps(self):
        tk = self.app.tk
        for w in self.apps_box.winfo_children(): w.destroy()
        if not self.apps:
            self.label(self.apps_box, "Máy chưa có app nào do bạn cài. Cài ở thẻ Cài app, hoặc từ CH Play trong máy.", self.app.f_t, DIM, wraplength=580).pack(fill="x")
            return
        for pkg in self.apps:
            row = tk.Frame(self.apps_box, bg=CARD, highlightbackground=LINE, highlightthickness=1); row.pack(fill="x", pady=(0, 6))
            br = tk.Frame(row, bg=CARD); br.pack(side="right", padx=8, pady=6)           # nút đặt trước → tên dài không đẩy mất nút
            for text, act, kind in (("Mở", "launch", "primary"), ("Dừng", "stop", "soft"), ("Xoá dữ liệu", "clear", "soft"), ("Gỡ", "uninstall", "danger")):
                self.app.btn(br, text, lambda a=act, p=pkg: self.app_act(a, p), kind, padx=9, pady=4).pack(side="left", padx=(4, 0))
            lf = tk.Frame(row, bg=CARD); lf.pack(side="left", fill="x", expand=True, padx=10, pady=6)
            k = self.counts.get(pkg, 0)
            self.label(lf, app_label(pkg) + (f"  ·  {k} bản clone" if k else ""), (FONT, 10, "bold"), TXT).pack(fill="x")
            if app_label(pkg) != pkg: self.label(lf, pkg, self.app.f_s, DIM).pack(fill="x")

    def app_act(self, act, pkg):
        import tkinter.messagebox as mb
        nm = app_label(pkg); k = self.counts.get(pkg, 0)
        if act == "clear" and not mb.askyesno("Xoá dữ liệu app", f"Xoá toàn bộ dữ liệu của {nm}?\n\nApp trở về như mới cài: acc đăng nhập, cài đặt trong app sẽ mất.",
                                              icon="warning", default="no", parent=self.win): return
        if act == "uninstall" and not mb.askyesno("Gỡ app", f"Gỡ {nm} khỏi máy?\n\nDữ liệu của app sẽ bị xoá" + (f", {k} bản clone cũng bị gỡ." if k else "."),
                                                  icon="warning", default="no", parent=self.win): return
        verb = {"launch": "mở", "stop": "dừng", "clear": "xoá dữ liệu", "uninstall": "gỡ"}[act]
        self.say(self.ap_msg, f"Đang {verb} {nm}…", WARN)
        def ok(j):
            o = str(j.get("out") or "")
            if "Failure" in o or "Exception" in o: self.say(self.ap_msg, f"✗ Chưa {verb} được {nm}: {o[-140:]}", BAD); return
            self.say(self.ap_msg, f"✓ Đã {verb} {nm}.", OK)
            if act == "uninstall": self.load()
        self.bg(lambda: self.cp.json("POST", act, {"pkg": pkg}, timeout=90), ok, lambda m: self.say(self.ap_msg, "✗ " + m, BAD))

    # ================= thẻ CLONE TAB =================
    def _page_clone(self):
        pg = self.pages["clone"]
        f = self.section("Clone tab — chạy thêm bản 2, 3… của 1 app để đăng nhập acc khác", parent=pg)
        self.muted(f, "Mỗi bản clone là 1 hồ sơ riêng của Android, dùng đúng app gốc đã cài trong máy. Bản clone hiện thành biểu tượng "
                      "\"Clone 1, 2…\" (hoặc tab Công việc) trên màn hình chính, hoặc bấm Mở bản ở đây — mở toàn màn hình, game ngang tự xoay ngang. "
                      "Mỗi bản cần thêm RAM / CPU.")
        self.clone_box = self.app.tk.Frame(f, bg=BG); self.clone_box.pack(fill="x", pady=(8, 0))
        self.cl_msg = self.msg(f)

    def draw(self):
        tk = self.app.tk
        for w in self.clone_box.winfo_children(): w.destroy()
        if not self.apps:
            self.label(self.clone_box, "Máy chưa có app nào. Cài app trước (VD game từ CH Play trong máy, hoặc file APK ở thẻ Cài app) rồi bấm Làm mới.",
                       self.app.f_t, DIM, wraplength=580).pack(fill="x"); return
        self.label(self.clone_box, "App cần clone", (FONT, 10, "bold"), DIM).pack(fill="x")
        items = [(k, app_label(k) + (f"  ×{self.counts[k]}" if self.counts.get(k) else "")) for k in self.apps]
        self.c_app = Chips(self.app, self.clone_box, items, lambda: self.pkg, self._pick_app, self.draw, wrap=3); self.c_app.frame.pack(fill="x")
        self.label(self.clone_box, f"Số bản clone muốn có (tổng, tối đa {self.max})", (FONT, 10, "bold"), DIM).pack(fill="x", pady=(8, 0))
        nr = tk.Frame(self.clone_box, bg=BG); nr.pack(fill="x")
        self.c_n = Chips(self.app, nr, [(i, f"{i} bản") for i in range(1, self.max + 1)], lambda: self.n, lambda v: setattr(self, "n", v), self._paint_n)
        self.c_n.frame.pack(side="left")
        self.go = self.app.btn(nr, "", self.clone); self.go.pack(side="left", padx=(10, 0)); self._paint_n()
        k = self.counts.get(self.pkg, 0)
        if k:
            row = tk.Frame(self.clone_box, bg=CARD, highlightbackground=LINE, highlightthickness=1); row.pack(fill="x", pady=(10, 0))
            self.label(row, f"{app_label(self.pkg)} đang có {k} bản clone", (FONT, 10, "bold"), TXT).pack(fill="x", padx=10, pady=(8, 2))
            br = tk.Frame(row, bg=CARD); br.pack(fill="x", padx=10, pady=(0, 8))
            for i in range(1, k + 1):
                self.app.btn(br, f"▶ Mở bản {i}", lambda i=i: self.open_clone(i), padx=10, pady=4).pack(side="left", padx=(0, 6))
            self.app.btn(br, "Bỏ clone", self.remove, "danger", padx=10, pady=4).pack(side="right")

    def _pick_app(self, v):
        self.pkg = v; self.n = max(1, min(self.max, self.counts.get(v, 0) + 1))

    def _paint_n(self):
        if hasattr(self, "go") and self.go.winfo_exists():
            k = self.counts.get(self.pkg, 0)
            self.go.config(text=f"Tạo {self.n} bản clone" if self.n > k else f"Đã có {k} bản", state="normal" if self.n > k else "disabled",
                           bg=ACC if self.n > k else LINE)

    def clone(self):
        if self.busy or not self.pkg: return
        pkg, n = self.pkg, self.n; self.busy = True; self.go.config(state="disabled")
        self.say(self.cl_msg, f"Đang tạo {n} bản clone {app_label(pkg)} (mỗi bản ~20 giây)…", WARN)
        def job():
            try:
                j = self.cp.json("POST", "clone", {"pkg": pkg, "n": n})
                msg = self.cp.wait_job(j.get("job"), lambda m: self.app.ui(lambda: self.say(self.cl_msg, m, WARN))) if j.get("job") else (j.get("msg") or "Xong.")
                def after_done():
                    if not self.alive: return
                    self.say(self.cl_msg, msg, OK)
                    try: self.app.root.after(2000, lambda: self.alive and self.load())
                    except Exception: self.load()
                self.app.ui(after_done)
            except Exception as e:
                m = str(e) or "Có lỗi."; self.app.ui(lambda: self.say(self.cl_msg, "✗ " + m, BAD))
            finally:
                self.app.ui(lambda: setattr(self, "busy", False))
        threading.Thread(target=job, daemon=True).start()

    def open_clone(self, i, close_main=False):
        pkg = self.pkg; self.say(self.cl_msg, f"Đang mở bản clone {i}…", WARN)
        body = {"pkg": pkg, "open": i}
        if close_main: body["close_main"] = 1
        def job():
            try: return self.cp.json("POST", "clone", body)
            except ApiError as e:
                if not close_main and e.code == 409 and isinstance(e.data, dict) and e.data.get("need_close"):
                    return {"_need_close": True, "error": str(e)}
                raise
        def ok(j):
            if j.get("_need_close"):
                import tkinter.messagebox as mb
                if mb.askyesno("Mở bản clone", f"{j['error']}\n\nTắt bản chính và mở bản clone?", icon="warning", default="no", parent=self.win):
                    self.open_clone(i, close_main=True)
                else:
                    self.say(self.cl_msg, "✗ " + j["error"], BAD)
                return
            self.say(self.cl_msg, "✓ " + (j.get("msg") or f"Đã mở bản clone {i}."), OK)
        self.bg(job, ok, lambda m: self.say(self.cl_msg, "✗ " + m, BAD))

    def remove(self):
        import tkinter.messagebox as mb
        pkg = self.pkg
        if not mb.askyesno("Bỏ clone", f"Bỏ tất cả bản clone của {app_label(pkg)}?\n\nAcc đăng nhập trong các bản clone sẽ bị xoá.", icon="warning", default="no", parent=self.win): return
        self.say(self.cl_msg, "Đang bỏ các bản clone…", WARN)
        self.bg(lambda: self.cp.json("POST", "clone", {"pkg": pkg, "remove": True}),
                lambda j: (self.say(self.cl_msg, "✓ " + (j.get("msg") or "Đã bỏ các bản clone."), OK), self.load()), lambda m: self.say(self.cl_msg, "✗ " + m, BAD))

    # ================= thẻ KHÁC: mở link, GPS, chụp màn, nút nguồn, root, khởi động lại =================
    def _page_more(self):
        tk = self.app.tk; pg = self.pages["more"]
        f = self.section("Mở link trên máy", parent=pg)
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(6, 0))
        self.url_ent = tk.Entry(r, font=(FONT, 10), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
        self.url_ent.pack(side="left", fill="x", expand=True, ipady=6); self.url_ent.bind("<Return>", lambda e: self.open_url())
        self.app.btn(r, "Mở trên máy", self.open_url, "soft").pack(side="left", padx=(6, 0))
        self.url_msg = self.msg(f, (4, 0))
        if self.real:                                    # 28/11: máy thật — chỉ chụp màn + nút nguồn (không GPS giả / Root / khởi động lại)
            f = self.section("Máy", parent=pg)
            self.muted(f, "📱 Máy thật: không có vị trí GPS giả, Root hay khởi động lại — máy tự xoay theo app.")
            r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(6, 0))
            self.app.btn(r, "Chụp màn hình", self.shot, "soft").pack(side="left")
            self.app.btn(r, "Nút nguồn (tắt / mở màn)", self.power, "soft").pack(side="left", padx=(8, 0))
            self.more_msg = self.msg(f)
            return
        f = self.section("Vị trí GPS giả (máy Android 12 trở lên)", parent=pg)
        self.muted(f, "Nhập toạ độ dạng: vĩ độ, kinh độ — trên Google Maps bấm chuột phải vào 1 điểm rồi bấm dòng số để copy. VD Hà Nội: 21.0285, 105.8542")
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(6, 0))
        self.gps_ent = tk.Entry(r, font=(FONT, 10), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
        self.gps_ent.insert(0, str(prefs().get("gps_" + str(self.p["id"])) or ""))
        self.gps_ent.pack(side="left", fill="x", expand=True, ipady=6); self.gps_ent.bind("<Return>", lambda e: self.set_gps())
        self.app.btn(r, "Đặt vị trí", self.set_gps).pack(side="left", padx=(6, 0))
        self.app.btn(r, "Tắt", lambda: self.set_gps(off=True), "soft").pack(side="left", padx=(6, 0))
        self.gps_msg = self.msg(f, (4, 0))
        f = self.section("Máy", parent=pg)
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(6, 0))
        self.app.btn(r, "Chụp màn hình", self.shot, "soft").pack(side="left")
        self.app.btn(r, "Nút nguồn (tắt / mở màn)", self.power, "soft").pack(side="left", padx=(8, 0))
        self.app.btn(r, "Root theo app…", self.go_root, "soft").pack(side="left", padx=(8, 0))
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(8, 0))
        self.app.btn(r, "⟳  Khởi động lại máy", self.reboot, "danger").pack(side="left")
        self.more_msg = self.msg(f)

    def open_url(self):
        u = self.url_ent.get().strip()
        if not u: return
        if not re.match(r"^https?://", u, re.I) and re.match(r"^[\w-]+(\.[\w-]+)+(/\S*)?$", u): u = "https://" + u      # gõ "google.com" cũng mở được
        if not re.match(r"^https?://\S+$", u, re.I): self.say(self.url_msg, "Link phải bắt đầu bằng http:// hoặc https://", BAD); return
        self.say(self.url_msg, "Đang mở…", WARN)
        self.bg(lambda: self.cp.json("POST", "url", {"url": u}, timeout=30), lambda j: self.say(self.url_msg, "✓ Đã mở trên máy.", OK),
                lambda m: self.say(self.url_msg, "✗ " + m, BAD))

    def set_gps(self, off=False):
        if off:
            self.say(self.gps_msg, "Đang tắt vị trí giả…", WARN)
            self.bg(lambda: self.cp.json("POST", "gps", {"off": True}, timeout=40), lambda j: self.say(self.gps_msg, "✓ " + (j.get("msg") or "Đã tắt vị trí giả."), OK),
                    lambda m: self.say(self.gps_msg, "✗ " + m, BAD))
            return
        m = re.search(r"(-?\d+(?:\.\d+)?)\s*[,; ]\s*(-?\d+(?:\.\d+)?)", self.gps_ent.get())
        if not m: self.say(self.gps_msg, "Nhập dạng: 21.0285, 105.8542", BAD); return
        lat, lng = float(m.group(1)), float(m.group(2))
        if not (-90 <= lat <= 90 and -180 <= lng <= 180): self.say(self.gps_msg, "Toạ độ không hợp lệ (vĩ độ −90 … 90, kinh độ −180 … 180).", BAD); return
        prefs({"gps_" + str(self.p["id"]): f"{m.group(1)}, {m.group(2)}"})
        self.say(self.gps_msg, "Đang đặt vị trí…", WARN)
        self.bg(lambda: self.cp.json("POST", "gps", {"lat": lat, "lng": lng}, timeout=60), lambda j: self.say(self.gps_msg, "✓ " + (j.get("msg") or "Đã đặt vị trí."), OK),
                lambda e: self.say(self.gps_msg, "✗ " + e, BAD))

    def shot(self):
        self.say(self.more_msg, "Đang chụp màn hình…", WARN)
        def job():
            code, raw = self.cp.request("GET", "shot?fresh=1", timeout=40)
            if code != 200 or raw[:8] != b"\x89PNG\r\n\x1a\n":
                raise ApiError(code, err_text(code, raw) if code != 200 else "Không chụp được màn hình.")
            fp = shot_path()
            with open(fp, "wb") as f: f.write(raw)
            return fp
        def ok(fp):
            self.say(self.more_msg, f"✓ Đã lưu ảnh: {fp}", OK); open_folder(fp)
        self.bg(job, ok, lambda m: self.say(self.more_msg, "✗ " + m, BAD))

    def power(self):
        self.say(self.more_msg, "Đang bấm nút nguồn…", WARN)
        self.bg(lambda: self.cp.json("POST", "key", {"code": 26}, timeout=20),
                lambda j: self.say(self.more_msg, "✓ Đã bấm nút nguồn — màn đang tắt thì bật lên, đang bật thì tắt.", OK), lambda m: self.say(self.more_msg, "✗ " + m, BAD))

    def go_root(self):
        self.tab = "root"; self.c_tab.paint(); self._show_tab()

    # ================= thẻ KHO APP: Termux, MT Manager, ZArchiver… — máy chủ tải từ trang CHÍNH CHỦ rồi cài 1 chạm (cpapi <máy>/store) =================
    def _page_store(self):
        tk = self.app.tk; pg = self.pages["store"]
        f = self.section("Kho app", parent=pg)
        self.muted(f, "Máy chủ tải từ trang chính chủ (Termux: GitHub · MT Manager: mt.cc · ZArchiver: zdevs.ru) rồi cài vào máy. "
                      "Lần đầu mất vài chục giây, máy sau cài ngay.")
        self.st_box = tk.Frame(f, bg=BG); self.st_box.pack(fill="x", pady=(8, 0))
        self.st_msg = self.msg(f)
        self.muted(f, "Cần root cho Termux / MT Manager → thẻ Root, bật cho app đó.")

    def load_store(self):
        self.loaded.add("store")
        for w in self.st_box.winfo_children(): w.destroy()
        self.label(self.st_box, "Đang tải…", self.app.f_s, DIM).pack(fill="x")
        def fail(m):
            for w in self.st_box.winfo_children(): w.destroy()
            self.say(self.st_msg, "✗ Không mở được kho: " + missing(m), BAD)
        self.bg(lambda: self.cp.json("GET", "store", timeout=60), self.draw_store, fail)

    def draw_store(self, j):
        tk = self.app.tk
        for w in self.st_box.winfo_children(): w.destroy()
        rows = [(a.get("icon") or "📦", a.get("name") or "?", a.get("desc") or "", bool(a.get("installed")), {"id": a["id"]})
                for a in (j.get("apps") or []) if a.get("id")]
        rows += [("📦", re.sub(r"(?i)\.(apk|apks|xapk|apkm)$", "", f["name"]), f"App shop thêm sẵn · {(f.get('size') or 0) / 1048576:.1f} MB", False, {"name": f["name"]})
                 for f in (j.get("files") or []) if f.get("name")]
        if not rows:
            self.label(self.st_box, "Máy chủ chưa cập nhật bản có Kho app — báo admin cập nhật.", self.app.f_t, DIM, wraplength=580).pack(fill="x"); return
        for icon, name, desc, inst, body in rows:
            fr = tk.Frame(self.st_box, bg=CARD, highlightbackground=LINE, highlightthickness=1); fr.pack(fill="x", pady=(0, 6))
            tk.Label(fr, text=icon, font=("Segoe UI Emoji", 16), bg=CARD, fg=TXT, width=2).pack(side="left", padx=(10, 6), pady=8)
            b = self.app.btn(fr, "Cài lại" if inst else "Cài", lambda body=body, name=name: self.store_install(body, name), "soft" if inst else "primary")
            b.pack(side="right", padx=10)
            tx = tk.Frame(fr, bg=CARD); tx.pack(side="left", fill="x", expand=True, pady=6)
            self.label(tx, name, (FONT, 10, "bold"), TXT).pack(fill="x")
            self.label(tx, desc + ("   ✓ Đã cài" if inst else ""), self.app.f_s, OK if inst else DIM, wraplength=420).pack(fill="x")

    def store_install(self, body, name):
        lbl = self.st_msg
        if lbl in self.jobs_on: self.say(lbl, "Đang cài app khác — đợi xong rồi bấm tiếp.", WARN); return
        self.jobs_on.add(lbl); self.say(lbl, f"Đang chuẩn bị {name}…", WARN)
        def job():
            try:
                j = self.cp.json("POST", "store", body, timeout=60)
                msg = self.cp.wait_job(j["job"], lambda m: self.app.ui(lambda: self.say(lbl, m, WARN))) if j.get("job") else (j.get("msg") or "Xong.")
                self.app.ui(lambda: (self.say(lbl, ("" if msg[:1] == "✅" else "✓ ") + msg, OK), self.load_store()))
            except Exception as e:
                m = str(e) or "Có lỗi."; log("store:", m); self.app.ui(lambda: self.say(lbl, "✗ " + missing(m), BAD))
            finally:
                self.app.ui(lambda: self.jobs_on.discard(lbl))
        threading.Thread(target=job, daemon=True).start()

    # ================= thẻ ROOT: công tắc root của máy + chọn app được dùng lệnh su (cpapi <máy>/rootcfg) =================
    def _page_root(self):
        tk = self.app.tk; pg = self.pages["root"]
        f = self.section("Root theo app", parent=pg)
        self.muted(f, "Chỉ app được bật bên dưới mới dùng được lệnh su (vd Termux). App khác xin root sẽ bị từ chối và hiện ở mục \"Vừa xin root\".")
        sw = tk.Frame(f, bg=CARD, highlightbackground=LINE, highlightthickness=1); sw.pack(fill="x", pady=(8, 0))
        self.rt_on = tk.BooleanVar(value=False)
        self.rt_cb = tk.Checkbutton(sw, text="  Bật root cho máy này", variable=self.rt_on, command=self._on_rt_on, font=(FONT, 11, "bold"),
                                    fg=TXT, bg=CARD, selectcolor=BG, activebackground=CARD, activeforeground=TXT, anchor="w", cursor="hand2", state="disabled")
        self.rt_cb.pack(fill="x", padx=10, pady=(8, 0))
        self.rt_st = self.label(sw, "Đang đọc…", self.app.f_s, DIM, wraplength=560); self.rt_st.pack(fill="x", padx=36, pady=(0, 8))
        self.rt_all = tk.BooleanVar(value=False)
        self.rt_all_cb = tk.Checkbutton(sw, text="  Mọi app được dùng root (tự đồng ý)", variable=self.rt_all, command=self._on_rt_all, font=(FONT, 10, "bold"),
                                        fg=TXT, bg=CARD, selectcolor=BG, activebackground=CARD, activeforeground=TXT, anchor="w", cursor="hand2", state="disabled")
        tr = tk.Frame(f, bg=BG); tr.pack(fill="x", pady=(8, 0))         # 05/12 · ⌨️ Root cho Termux + 🔓 Root toàn máy 1 chạm (giống web + app Android)
        self.rt_tx = self.app.btn(tr, "⌨ Root cho Termux (1 chạm)", self.termux_root); self.rt_tx.pack(side="left")
        self.rt_tx.config(state="disabled")
        self.rt_all_btn = self.app.btn(tr, "🔓 Root toàn máy (1 chạm)", self.root_all)
        self.rt_all_btn.config(state="disabled")
        self.muted(f, "Tự cài Termux nếu máy chưa có → bật root → cho Termux (và Termux:API / Boot / Widget nếu đã cài) dùng lệnh su.")
        self.rt_warn = self.label(f, "", self.app.f_s, WARN, wraplength=580)
        self.rt_box = tk.Frame(f, bg=BG); self.rt_box.pack(fill="x", pady=(8, 0))
        self.muted(f, "Một số game và app có thể phát hiện máy đã root. Chỉ bật cho app thật sự cần.")
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(8, 0))
        self.rt_save = self.app.btn(r, "Lưu", self.save_root); self.rt_save.pack(side="left")
        self.app.btn(r, "Đọc lại", self.load_root, "soft").pack(side="left", padx=(8, 0))
        self.rt_msg = self.msg(f)
        self.rt_cfg = None; self.rt_vars = []

    def load_root(self):
        self.loaded.add("root")
        self.say(self.rt_st, "Đang đọc…", DIM)
        def fail(m):
            if "chưa cập nhật" in m: self.say(self.rt_st, "Máy chủ chưa có tính năng này — báo admin cập nhật.", BAD)
            else: self.say(self.rt_st, "✗ Không đọc được: " + m, BAD)
        self.bg(lambda: self.cp.json("GET", "rootcfg", timeout=90), self.draw_root, fail)

    def _on_rt_on(self):
        if not self.rt_on.get() and getattr(self, "rt_all", None): self.rt_all.set(False)
        self.paint_root()

    def _on_rt_all(self):
        if getattr(self, "rt_all", None) and self.rt_all.get(): self.rt_on.set(True)
        self.paint_root()

    def draw_root(self, j):
        tk = self.app.tk; self.rt_cfg = j
        allow = list(j.get("apps") or []); aset = set(allow); has_all = "all" in j
        self.rt_on.set(bool(j.get("on"))); self.rt_cb.config(state="normal"); self.rt_tx.config(state="normal")
        if getattr(self, "rt_all", None) is not None: self.rt_all.set(bool(j.get("all")) if has_all else False)
        if getattr(self, "rt_all_cb", None) is not None:
            if has_all:
                self.rt_all_cb.config(state="normal")
                if not self.rt_all_cb.winfo_ismapped(): self.rt_all_cb.pack(fill="x", padx=10, pady=(0, 8))
            else:
                self.rt_all_cb.config(state="disabled"); self.rt_all_cb.pack_forget()
        if getattr(self, "rt_all_btn", None) is not None:
            if has_all:
                self.rt_all_btn.config(state="normal")
                if not self.rt_all_btn.winfo_ismapped(): self.rt_all_btn.pack(side="left", padx=(8, 0))
            else:
                self.rt_all_btn.config(state="disabled"); self.rt_all_btn.pack_forget()
        for w in self.rt_box.winfo_children(): w.destroy()
        self.rt_vars = []
        asked = [a for a in (j.get("asked") or []) if a.get("pkg") not in aset]
        shown = {a.get("pkg") for a in asked}
        apps = [x for x in dict.fromkeys(allow + list(j.get("installed") or [])) if x not in shown]
        apps.sort(key=lambda x: (x not in aset, app_label(x).lower()))
        def row(pkg, on, extra="", ask=False):
            fr = tk.Frame(self.rt_box, bg=CARD, highlightbackground=WARN if ask else LINE, highlightthickness=1); fr.pack(fill="x", pady=(0, 6))
            v = tk.BooleanVar(value=on); self.rt_vars.append((pkg, v))
            tk.Checkbutton(fr, text="  " + app_label(pkg), variable=v, font=(FONT, 10, "bold"), fg=TXT, bg=CARD, selectcolor=BG,
                           activebackground=CARD, activeforeground=TXT, anchor="w", cursor="hand2").pack(fill="x", padx=8, pady=(5, 0))
            if app_label(pkg) != pkg or extra: self.label(fr, pkg + extra, self.app.f_s, DIM).pack(fill="x", padx=34, pady=(0, 5))
            else: tk.Frame(fr, bg=CARD, height=5).pack(fill="x")
        if asked:
            self.label(self.rt_box, "Vừa xin root (chưa được bật)", self.app.f_s, WARN).pack(fill="x", pady=(0, 4))
            for a in asked: row(a["pkg"], False, ("  ·  xin lúc " + str(a.get("t", ""))[11:16]) if len(str(a.get("t", ""))) >= 16 else "", True)
        self.label(self.rt_box, "Ứng dụng trong máy", self.app.f_s, DIM).pack(fill="x", pady=(4, 4))
        if not apps and not asked:
            self.label(self.rt_box, "Chưa có app nào do bạn cài. Cài app (vd Termux) rồi bấm Đọc lại.", self.app.f_t, DIM, wraplength=580).pack(fill="x")
        for x in apps: row(x, x in aset)
        if j.get("selinux") == "Enforcing" and j.get("su") != "magisk":      # máy thật dùng Magisk: su chạy được cả khi Enforcing
            self.rt_warn.config(text="⚠ Máy đang bật SELinux Enforcing — root theo app có thể chưa dùng được. Báo hỗ trợ nếu app vẫn báo không có su.")
            self.rt_warn.pack(fill="x", pady=(6, 0), before=self.rt_box)
        else: self.rt_warn.pack_forget()
        self.paint_root()

    def paint_root(self):
        j = self.rt_cfg or {}; on = self.rt_on.get(); has_all = "all" in j
        all_on = bool(has_all and on and getattr(self, "rt_all", None) is not None and self.rt_all.get())
        if not j.get("online"): t = "Máy đang tắt hoặc mất kết nối — vẫn lưu được, máy bật lên tự áp dụng."
        elif on and j.get("su") is False: t = "Máy chưa bật root gốc — bấm Lưu: máy tự khởi động lại khoảng 1 phút để bật root, rồi cài cho app đã chọn."
        elif on != bool(j.get("on")) or all_on != bool(has_all and j.get("all")):
            t = "Bấm Lưu để bật root toàn máy." if all_on else ("Bấm Lưu để bật root." if on else "Bấm Lưu để tắt root.")
        elif all_on: t = ("Đang bật toàn máy — mọi app được dùng su" if j.get("running") else "Đã bật nhưng chưa chạy — bấm Lưu để chạy lại.")
        elif on: t = (f"Đang bật · {len(j.get('apps') or [])} app được dùng su" if j.get("running") else "Đã bật nhưng chưa chạy — bấm Lưu để chạy lại.")
        else: t = "Đang tắt — không app nào dùng được lệnh su."
        self.say(self.rt_st, t, DIM)

    def save_root(self):
        import tkinter.messagebox as mb
        if self.rt_cfg is None or self.rt_msg in self.jobs_on: return
        on = bool(self.rt_on.get()); has_all = "all" in (self.rt_cfg or {})
        all_on = bool(has_all and on and getattr(self, "rt_all", None) is not None and self.rt_all.get())
        apps = [] if all_on else [p for p, v in self.rt_vars if v.get()]
        if on and not all_on and not apps and not mb.askyesno("Root", "Chưa chọn app nào — bật root nhưng mọi app xin root sẽ bị từ chối. Vẫn lưu?", parent=self.win): return
        lbl = self.rt_msg; self.jobs_on.add(lbl); self.say(lbl, "Đang bật root toàn máy…" if all_on else "Đang lưu cấu hình root…", WARN)
        def job():
            try:
                if on and (self.rt_cfg or {}).get("su") is False:
                    self.app.ui(lambda: self.say(lbl, "Đang bật root — máy khởi động lại khoảng 1 phút…", WARN))
                body = {"on": on, "apps": list(dict.fromkeys(apps))}
                if has_all: body["all"] = all_on
                j = self.cp.json("POST", "rootcfg", body, timeout=60)
                msg = self.cp.wait_job(j["job"], lambda m: self.app.ui(lambda: self.say(lbl, m, WARN))) if j.get("job") else (j.get("msg") or "Đã lưu.")
                self.app.ui(lambda: (self.say(lbl, "✓ " + msg, OK), self.load_root()))
            except Exception as e:
                m = str(e) or "Có lỗi."; log("root:", m); self.app.ui(lambda: self.say(lbl, "✗ " + missing(m), BAD))
            finally:
                self.app.ui(lambda: self.jobs_on.discard(lbl))
        threading.Thread(target=job, daemon=True).start()

    def root_all(self):
        """05/12 · 🔓 Root toàn máy (1 chạm): bật root cho mọi app trên máy thật (POST rootcfg {on:true, all:true, apps:[]})."""
        if self.rt_cfg is None or "all" not in self.rt_cfg or self.rt_msg in self.jobs_on: return
        lbl = self.rt_msg; self.jobs_on.add(lbl)
        if getattr(self, "rt_all_btn", None) is not None: self.rt_all_btn.config(state="disabled")
        if getattr(self, "rt_tx", None) is not None: self.rt_tx.config(state="disabled")
        self.say(lbl, "Đang bật root toàn máy…", WARN)
        def job():
            try:
                j = self.cp.json("POST", "rootcfg", {"on": True, "all": True, "apps": []}, timeout=60)
                msg = self.cp.wait_job(j["job"], lambda m: self.app.ui(lambda: self.say(lbl, m, WARN))) if j.get("job") else (j.get("msg") or "")
                done = msg if (msg and msg.startswith("✅")) else "✅ Đã bật root toàn máy — mọi app xin root được tự đồng ý (kể cả app cài sau)."
                self.app.ui(lambda: (self.say(lbl, done, OK), self.load_root()))
            except Exception as e:
                m = str(e) or "Có lỗi."; log("root-all:", m); self.app.ui(lambda: self.say(lbl, "✗ " + missing(m), BAD))
            finally:
                def _fin():
                    self.jobs_on.discard(lbl)
                    st = "normal" if self.rt_cfg is not None else "disabled"
                    if getattr(self, "rt_tx", None) is not None: self.rt_tx.config(state=st)
                    if getattr(self, "rt_all_btn", None) is not None:
                        self.rt_all_btn.config(state=st if (self.rt_cfg is not None and "all" in self.rt_cfg) else "disabled")
                self.app.ui(_fin)
        threading.Thread(target=job, daemon=True).start()

    def termux_root(self):
        """05/12 · ⌨️ Root cho Termux 1 chạm: chưa có Termux → cài qua Kho app (cpapi <máy>/store) → bật root + cho Termux dùng su (rootcfg)."""
        if self.rt_cfg is None or self.rt_msg in self.jobs_on: return
        lbl = self.rt_msg; self.jobs_on.add(lbl); self.rt_tx.config(state="disabled"); self.say(lbl, "Đang làm Root cho Termux…", WARN)
        def job():
            try:
                cfg = self.rt_cfg or {}
                have = set(cfg.get("installed") or []) | set(cfg.get("apps") or [])
                if "com.termux" not in have:
                    self.app.ui(lambda: self.say(lbl, "Đang cài Termux (tải từ GitHub chính chủ)…", WARN))
                    j = self.cp.json("POST", "store", {"id": "termux"}, timeout=60)
                    if j.get("job"): self.cp.wait_job(j["job"], lambda m: self.app.ui(lambda: self.say(lbl, m, WARN)))
                    cfg = self.cp.json("GET", "rootcfg", timeout=90)
                inst = set(cfg.get("installed") or [])
                apps = list(dict.fromkeys(list(cfg.get("apps") or []) + ["com.termux"]
                                          + [p for p in ("com.termux.api", "com.termux.boot", "com.termux.widget") if p in inst]))
                self.app.ui(lambda: self.say(lbl, "Đang bật root cho Termux…", WARN))
                j = self.cp.json("POST", "rootcfg", {"on": True, "apps": apps}, timeout=60)
                if j.get("job"): self.cp.wait_job(j["job"], lambda m: self.app.ui(lambda: self.say(lbl, m, WARN)))
                self.app.ui(lambda: (self.say(lbl, "✅ Termux đã có root — mở Termux gõ: su", OK), self.load_root()))
            except Exception as e:
                m = str(e) or "Có lỗi."; log("termux-root:", m); self.app.ui(lambda: self.say(lbl, "✗ " + missing(m), BAD))
            finally:
                self.app.ui(lambda: (self.jobs_on.discard(lbl), self.rt_tx.config(state="normal" if self.rt_cfg is not None else "disabled")))
        threading.Thread(target=job, daemon=True).start()

    # ================= thẻ 🌐 PROXY: proxy riêng của máy (cpapi <máy>/proxy, 22/11) — CHỈ chủ máy; mật khẩu không bao giờ trả về app =================
    def _page_proxy(self):
        tk = self.app.tk; pg = self.pages["proxy"]
        f = self.section("Proxy riêng của máy", parent=pg)
        self.muted(f, "Mọi app trong máy đi Internet qua proxy của bạn. Proxy chết hoặc sai mật khẩu → máy tự đi mạng thường (không mất mạng), proxy sống lại thì tự dùng lại.")
        box = tk.Frame(f, bg=CARD, highlightbackground=LINE, highlightthickness=1); box.pack(fill="x", pady=(8, 0))
        self.px_cur = self._wrap(self.label(box, "Đang đọc…", (FONT, 11, "bold"), TXT, wraplength=500)); self.px_cur.pack(fill="x", padx=12, pady=(8, 0))
        self.px_st = self._wrap(self.label(box, "", self.app.f_s, DIM, wraplength=500)); self.px_st.pack(fill="x", padx=12, pady=(2, 8))
        self.label(f, "Proxy mới", (FONT, 10, "bold"), DIM).pack(fill="x", pady=(12, 2))
        self.px_ent = tk.Entry(f, font=("Consolas", 11), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
        self.px_ent.pack(fill="x", ipady=6); self.px_ent.bind("<Return>", lambda e: self.px_do("set"))
        self.px_kind = "auto"; self.px_touched = False
        def pick(v): self.px_kind = v; self.px_touched = True
        self.px_chips = Chips(self.app, f, [("auto", "Tự nhận"), ("socks5", "SOCKS5"), ("http", "HTTP")], lambda: self.px_kind, pick, lambda: self.px_chips.paint())
        self.px_chips.frame.pack(fill="x", pady=(6, 0))
        self.muted(f, "Dán 1 trong các dạng: IP:Port · IP:Port:User:Pass · User:Pass@IP:Port · socks5://… · http://… — “Tự nhận” tự thử SOCKS5 rồi HTTP.")
        r = tk.Frame(f, bg=BG); r.pack(fill="x", pady=(8, 0))
        self.px_save = self.app.btn(r, "Lưu & bật", lambda: self.px_do("set")); self.px_save.pack(side="left")
        self.px_again = self.app.btn(r, "Áp dụng lại", lambda: self.px_do("again"), "soft")
        self.px_off = self.app.btn(r, "Tắt proxy", lambda: self.px_do("off"), "danger")
        self.app.btn(r, "Đọc lại", self.load_proxy, "soft").pack(side="right")
        self.px_msg = self.msg(f)
        self.muted(f, "Web, app và game kết nối TCP đi qua proxy; gọi video / game dùng UDP vẫn đi mạng máy chủ. Đổi Android là máy mới — nhập lại proxy.")
        self.px_cfg = None

    def load_proxy(self):
        self.loaded.add("proxy")
        if not self.px_cfg: self.say(self.px_cur, "Đang đọc…", TXT)
        def fail(m):
            self.px_cfg = None; self._px_btns(False)
            if "Chỉ chủ máy" in m: self.say(self.px_cur, m, BAD); self.px_save.config(state="disabled"); self.px_ent.config(state="disabled")
            elif "chưa cập nhật" in m: self.say(self.px_cur, "Máy chủ chưa có tính năng này — báo admin cập nhật.", BAD)
            else: self.say(self.px_cur, "✗ Không đọc được: " + m, BAD)
            self.say(self.px_st, "", DIM)
        self.bg(lambda: self.cp.json("GET", "proxy", timeout=60), self.draw_proxy, fail)

    def _px_btns(self, on):
        for b in (self.px_again, self.px_off):
            if on and not b.winfo_ismapped(): b.pack(side="left", padx=(8, 0))
            elif not on: b.pack_forget()

    def draw_proxy(self, j):
        self.px_cfg = j; self.px_save.config(state="normal"); self.px_ent.config(state="normal")
        self._px_btns(bool(j.get("set")))
        if j.get("set") and not self.px_touched and j.get("kind") in ("auto", "socks5", "http"): self.px_kind = j["kind"]; self.px_chips.paint()
        self.say(self.px_cur, *px_status(j)[:2]); self.say(self.px_st, *px_status(j)[2:])

    def px_do(self, what):
        import tkinter.messagebox as mb
        lbl = self.px_msg
        if lbl in self.jobs_on: return
        url = self.px_ent.get().strip()
        if what == "set":
            if not url: self.say(lbl, "Dán proxy vào ô trước (vd 1.2.3.4:8080:user:pass).", BAD); self.px_ent.focus_set(); return
            if not re.search(r"[:@]", url) or re.search(r"\s", url): self.say(lbl, "Proxy phải có dạng IP:Port hoặc IP:Port:User:Pass (không có dấu cách).", BAD); return
        if what == "off" and not mb.askyesno("Proxy", "Tắt proxy? Máy quay về mạng của máy chủ.", parent=self.win): return
        body = {"do": "set", "url": url, "kind": self.px_kind} if what == "set" else {"do": what}
        if what == "set": self.px_ent.delete(0, "end")                 # không giữ mật khẩu proxy trong ô sau khi đã gửi
        self.jobs_on.add(lbl); self.say(lbl, {"set": "Đang bật proxy…", "off": "Đang tắt proxy…", "again": "Đang áp dụng lại proxy…"}[what], WARN)
        def job():
            try:
                j = self.cp.json("POST", "proxy", body, timeout=60)
                msg = self.cp.wait_job(j["job"], lambda m: self.app.ui(lambda: self.say(lbl, m, WARN))) if j.get("job") else (j.get("msg") or "Đã lưu.")
                self.app.ui(lambda: (self.say(lbl, "✓ " + msg, OK), self.load_proxy()))
            except Exception as e:
                m = str(e) or "Có lỗi."; log("proxy:", m); self.app.ui(lambda: (self.say(lbl, "✗ " + missing(m), BAD), self.load_proxy()))
            finally:
                self.app.ui(lambda: self.jobs_on.discard(lbl))
        threading.Thread(target=job, daemon=True).start()

    def reboot(self):
        import tkinter.messagebox as mb
        if not mb.askyesno("Khởi động lại", f"Khởi động lại máy “{self.p.get('name')}”?\n\nMáy tắt khoảng 1 phút rồi tự bật lại. Dữ liệu vẫn giữ.", parent=self.win): return
        self._bgjob(self.more_msg, lambda: self.cp.json("POST", "reboot", {}, timeout=60), "Đang khởi động lại máy (1–3 phút)…")


ERRORS.update({                                                  # 🏷️ mã giảm giá / mã tặng máy (SQL v23) · 💎 Tích Blue (SQL v27)
    "PROMO_INVALID": "Mã không đúng hoặc đã bị tắt.", "PROMO_EXPIRED": "Mã đã hết hạn.", "PROMO_NOT_STARTED": "Mã chưa đến ngày sử dụng.",
    "PROMO_USED_UP": "Mã đã hết lượt sử dụng.", "PROMO_USER_LIMIT": "Bạn đã dùng hết số lượt của mã này.", "PROMO_SCOPE": "Mã này không áp dụng cho loại đơn này.",
    "PROMO_MIN_ORDER": "Đơn chưa đạt giá trị tối thiểu để dùng mã này.", "PROMO_TOO_MANY": "Bạn nhập sai mã quá nhiều lần — thử lại sau 10 phút.",
    "PROMO_IS_GIFT": "Đây là mã TẶNG MÁY — nhập ở nút 🎟 Nhập mã trên danh sách máy (không dùng khi thanh toán).",
    "PROMO_IS_DISCOUNT": "Đây là mã giảm giá — nhập ở ô 🏷️ Mã giảm giá khi thuê / gia hạn / nâng cấp máy.", "PROMO_NOT_FOR_FREE": "Máy miễn phí không dùng mã giảm giá được.",
    "PROMO_EMPTY": "Hãy nhập mã.", "PROMO_CTX": "Chọn cấu hình / số ngày trước rồi bấm Áp dụng.", "PROMO_OFF": "Tính năng mã giảm giá chưa bật.",
    "BAD_CODE": "Mã không đúng, đã bị huỷ hoặc đã hết hạn.", "CODE_USED": "Mã này đã có người dùng rồi.", "OWN_PHONE": "Đây là máy của chính bạn.",
    "ALREADY_SHARED": "Bạn đã được chia sẻ máy này rồi.",
    "BLUE_DONE": "Hôm nay bạn đã điểm danh rồi — quay lại ngày mai nhé.", "BLUE_IP_LIMIT": "Mạng (wifi / 4G) này đã đủ số tài khoản nhận Blue hôm nay — mai thử lại nhé.",
    "BLUE_NEED_TOPUP": "Nạp tiền ít nhất 1 lần để mở khoá trả bằng Blue (Blue vẫn được tích bình thường).", "BLUE_EMPTY": "Bạn chưa có Blue để trả.",
    "BLUE_NOT_FOR_FREE": "Máy miễn phí không trả bằng Blue được.", "BLUE_OFF": "Tích Blue đang tạm tắt.",
    "TASK_DONE": "Hôm nay bạn đã nhận nhiệm vụ này rồi.", "TASK_NOT_YET": "Chưa xong nhiệm vụ — làm xong rồi bấm nhận nhé.",
    "TASK_OFF": "Nhiệm vụ này đang tạm tắt.", "BAD_TASK": "Nhiệm vụ không hợp lệ.",
    # 🛡️ bảo mật (SQL v29)
    "BLUE_DAY_CAP": "Hôm nay bạn đã nhận đủ Blue tối đa — mai quay lại nhé.", "BLUE_HOLD": "Blue của bạn đang được tạm giữ để kiểm tra — liên hệ hỗ trợ.",
    "BLUE_NEW_ACCOUNT": "Tài khoản mới — sau 24 giờ mới tích Blue được.", "MONEY_GUARD": "Bị chặn: không được tự cộng tiền.", "BLUE_GUARD": "Bị chặn.",
    "MAX_AMOUNT": "Số tiền quá lớn.", "banned": "⛔ Tài khoản đã bị cấm do vi phạm điều khoản sử dụng (gian lận / cày clone / lợi dụng lỗi). Nếu là nhầm lẫn, liên hệ hỗ trợ kèm tên đăng nhập.",
})
ERRORS.update({"FPS_NOT_ACTIVE": "Máy phải đang chạy mới đổi FPS được.", "FPS_WAIT": "Vừa đổi FPS xong — đợi vài giây rồi đổi tiếp nhé.",
               "cloudphone_set_fps": "Máy chủ chưa bật tính năng đổi FPS — thử lại sau ít phút."})                      # 16/11 · khách tự đổi FPS
ERRORS.update({"UPGRADE_PENDING": "Máy đang được nâng cấp, đợi khoảng 1 phút rồi thử lại.", "FREE_NO_UPGRADE": "Máy miễn phí không nâng cấp được — thuê máy trả phí để nâng.",
               "PHONE_NOT_ACTIVE": "Máy phải đang chạy mới làm được việc này.", "BAD_UPGRADE": "Cấu hình nâng cấp không hợp lệ."})


# ================================================================ TỰ CẬP NHẬT app PC (bấm 1 nút như app điện thoại)
# Bản cũ: tải CloudBluePC.zip (kiểm cỡ + SHA-256 trong download/pc.json) → giải nén vào thư mục "<tên>.update" CẠNH thư mục app
# → chạy CloudBluePC.exe MỚI trong đó với --finish-update rồi tự thoát. Bản mới: chờ app cũ tắt (đóng nốt cửa sổ máy) → đổi tên
# thư mục app cũ thành "<tên>.old-<giờ>" → chép bản mới vào đúng chỗ cũ (lỗi thì trả bản cũ) → mở lại app. Lần mở sau dọn thư mục thừa.
# AN TOÀN: chỉ đổi tên / xoá thư mục CHỈ chứa app (CloudBluePC.exe + _internal) — app nằm chung thư mục với file của khách → tải tay.
IS_WIN = os.name == "nt"
EXE_NAME = os.path.basename(sys.executable) if FROZEN else "CloudBluePC.exe"
EXTRA_OK = {"desktop.ini", "thumbs.db"}                # file Windows tự tạo trong thư mục — vẫn coi là thư mục chỉ có app


def app_folder_ok(d):
    """Thư mục CHỈ chứa app (CloudBluePC.exe + _internal) → mới được đổi tên / thay / xoá cả thư mục."""
    try: names = {n.lower() for n in os.listdir(d)}
    except OSError: return False
    return EXE_NAME.lower() in names and names <= {EXE_NAME.lower(), "_internal"} | EXTRA_OK


def find_app_dir(d):
    """Thư mục app trong d: chính d, hoặc thư mục con DUY NHẤT của d (file zip có thư mục gốc CloudBluePC/)."""
    if app_folder_ok(d): return d
    try: subs = os.listdir(d)
    except OSError: return None
    one = os.path.join(d, subs[0]) if len(subs) == 1 else ""
    return one if one and os.path.isdir(one) and app_folder_ok(one) else None


def _no_files(p):
    for _r, _d, files in os.walk(p):
        if files: return False
    return True


def remove_app_tree(p):
    """Xoá thư mục bản app cũ / gói cập nhật (CHỈ khi đúng là bản app, hoặc rỗng): _internal trước, CloudBluePC.exe SAU CÙNG
       → xoá dở (file đang bị giữ, VD trình cập nhật chưa thoát hẳn) thì lần sau vẫn nhận ra là của app để xoá tiếp. False = không phải của app."""
    import shutil
    if not os.path.isdir(p): return False
    a = find_app_dir(p)
    if a is None:
        if not _no_files(p): return False                                      # có file không phải của app → không đụng
        shutil.rmtree(p); return True
    if os.path.isdir(os.path.join(a, "_internal")): shutil.rmtree(os.path.join(a, "_internal"))
    for n in sorted(os.listdir(a), key=lambda n: n.lower() == EXE_NAME.lower()):   # exe sau cùng
        os.remove(os.path.join(a, n))
    os.rmdir(a)
    if a != p: os.rmdir(p)
    return True


def can_self_update(here=None):
    here = os.path.abspath(here or HERE)
    return bool(FROZEN and IS_WIN and os.path.dirname(here) != here and app_folder_ok(here))


def parent_writable(here=None):
    """Ghi được vào thư mục chứa thư mục app không (VD app đặt trong Program Files thì không) — thử tạo rồi xoá 1 thư mục tạm."""
    import tempfile
    try: os.rmdir(tempfile.mkdtemp(prefix=".cb-", dir=os.path.dirname(os.path.abspath(here or HERE)))); return True
    except OSError: return False


def _k32():
    import ctypes
    from ctypes import wintypes as wt
    k = ctypes.windll.kernel32
    k.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]; k.CreateToolhelp32Snapshot.restype = wt.HANDLE
    k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]; k.OpenProcess.restype = wt.HANDLE
    k.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]; k.QueryFullProcessImageNameW.restype = wt.BOOL
    k.TerminateProcess.argtypes = [wt.HANDLE, wt.UINT]; k.TerminateProcess.restype = wt.BOOL
    k.CloseHandle.argtypes = [wt.HANDLE]; k.CloseHandle.restype = wt.BOOL
    return ctypes, wt, k


def procs_at(exe):
    """PID mọi tiến trình đang chạy ĐÚNG file exe này (trừ chính mình) — Windows."""
    if not IS_WIN: return []
    ctypes, wt, k = _k32()
    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PE)]
    k.Process32FirstW.restype = k.Process32NextW.restype = wt.BOOL
    target = os.path.normcase(os.path.abspath(exe)); name = os.path.basename(target); out = []
    snap = k.CreateToolhelp32Snapshot(0x2, 0)                                   # TH32CS_SNAPPROCESS
    if not snap or snap == ctypes.c_void_p(-1).value: return out
    try:
        e = PE(); e.dwSize = ctypes.sizeof(PE); ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == name and e.th32ProcessID != os.getpid():
                h = k.OpenProcess(0x1000, False, e.th32ProcessID)                # PROCESS_QUERY_LIMITED_INFORMATION
                if h:
                    try:
                        buf = ctypes.create_unicode_buffer(1024); n = wt.DWORD(1024)
                        if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) and os.path.normcase(buf.value) == target: out.append(int(e.th32ProcessID))
                    finally: k.CloseHandle(h)
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally: k.CloseHandle(snap)
    return out


def kill_pid(pid):
    if not IS_WIN: return False
    ctypes, wt, k = _k32()
    h = k.OpenProcess(0x0001, False, int(pid))                                   # PROCESS_TERMINATE
    if not h: return False
    try: return bool(k.TerminateProcess(h, 1))
    finally: k.CloseHandle(h)


def launch_app(exe, *args):
    """Mở 1 exe tách hẳn khỏi tiến trình này; thư mục làm việc = thư mục của exe (không giữ thư mục app cũ)."""
    kw = {"creationflags": 0x00000008 | 0x00000200} if IS_WIN else {"start_new_session": True}   # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen([exe, *args], cwd=os.path.dirname(exe), close_fds=True, **kw)


def download_file(url, dest, on_prog=None, cancelled=lambda: False):
    """Tải về file (theo chuyển hướng) → (số byte, SHA-256)."""
    req = urllib.request.Request(url, headers={"User-Agent": f"BlueRobloxPC/{APP_VER}", "Accept": "*/*"})
    h = hashlib.sha256(); done = 0
    try:
        with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            while True:
                if cancelled(): raise ApiError(0, "Đã huỷ cập nhật.")
                b = r.read(262144)
                if not b: break
                f.write(b); h.update(b); done += len(b)
                if on_prog: on_prog(done, total)
    except urllib.error.HTTPError as e:
        raise ApiError(e.code, f"Tải bản mới lỗi (HTTP {e.code}) — thử lại sau ít phút.") from e
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        raise ApiError(0, "Mất mạng khi tải bản mới — kiểm tra mạng rồi thử lại.") from e
    except OSError as e:
        raise ApiError(0, f"Không ghi được file tải về (ổ đĩa đầy?): {e}") from e
    return done, h.hexdigest()


def prepare_update(info, here=None, on_prog=None, cancelled=lambda: False, url=None):
    """Bản cũ: tải + kiểm + giải nén bản mới vào '<thư mục app>.update' → trả thư mục app mới (chứa CloudBluePC.exe)."""
    import shutil, tempfile
    here = os.path.abspath(here or HERE); parent, base = os.path.split(here)
    stage = os.path.join(parent, base + ".update")
    _clear_stage(stage)                                                        # lần cập nhật trước dở dang
    fd, zp = tempfile.mkstemp(prefix="CloudBluePC-", suffix=".zip"); os.close(fd)
    try:
        n, sha = download_file(url or (WEB.rstrip("/") + "/download/CloudBluePC.zip"), zp, on_prog, cancelled)
        if num(info.get("size")) and n != int(num(info.get("size"))):
            raise ApiError(0, "File tải về chưa đủ — có thể web vừa lên bản mới hơn, thử lại.")
        if info.get("sha256") and sha != str(info["sha256"]).lower():
            raise ApiError(0, "File tải về không khớp mã kiểm tra — có thể web vừa lên bản mới hơn, thử lại.")
        if cancelled(): raise ApiError(0, "Đã huỷ cập nhật.")
        return extract_update(zp, here)
    finally:
        try: os.remove(zp)
        except OSError: pass


def _clear_stage(stage):
    if not os.path.exists(stage): return
    try: ok = remove_app_tree(stage)
    except OSError as e: raise ApiError(0, f"Thư mục cập nhật lần trước còn bị giữ ({stage}) — thử lại sau ít phút.") from e
    if not ok: raise ApiError(0, f"Có thư mục lạ trùng tên {stage} — đổi tên / xoá nó rồi thử lại.")


def extract_update(zp, here=None):
    """Giải nén gói cập nhật vào '<thư mục app>.update' → trả thư mục app mới. (GitHub Actions chạy hàm này với file zip thật trên Windows.)"""
    import shutil, zipfile
    here = os.path.abspath(here or HERE); parent, base = os.path.split(here)
    stage = os.path.join(parent, base + ".update")
    _clear_stage(stage)
    try:
        os.makedirs(stage)
        with zipfile.ZipFile(zp) as z:
            if z.testzip() is not None: raise ApiError(0, "File cập nhật bị hỏng — thử lại.")
            z.extractall(stage)
    except (OSError, zipfile.BadZipFile) as e:
        shutil.rmtree(stage, ignore_errors=True)
        raise ApiError(0, f"Không giải nén được bản mới (ổ đĩa đầy / không có quyền ghi?): {e}") from e
    except ApiError:
        shutil.rmtree(stage, ignore_errors=True); raise
    src = find_app_dir(stage)
    if not src:
        shutil.rmtree(stage, ignore_errors=True); raise ApiError(0, "Gói cập nhật thiếu CloudBluePC.exe — báo hỗ trợ.")
    return src


def finish_update(src, install, wait_pid=0, say=lambda m: None, procs=None, kill=None, sleep=time.sleep):
    """Bản MỚI (chạy từ thư mục .update): thay thư mục app cũ bằng bản mới. Trả (exe để mở lại, lỗi hoặc None, số cửa sổ phải đóng)."""
    import shutil
    procs = procs or procs_at; kill = kill or kill_pid
    src, install = os.path.abspath(src), os.path.abspath(install)
    exe = os.path.join(install, EXE_NAME)
    if not app_folder_ok(src): return None, "Bản mới tải về không đầy đủ — mở lại app rồi cập nhật lại.", 0
    if not app_folder_ok(install):                                             # không bao giờ đụng thư mục có file khác của khách
        return (exe if os.path.isfile(exe) else None), "Thư mục app có thêm file khác — không tự thay được. Tải bản mới trên web rồi giải nén đè.", 0
    say("Chờ app cũ đóng…")
    for _ in range(30):                                                        # app cũ tự thoát ngay sau khi mở trình cập nhật
        if not wait_pid or wait_pid not in procs(exe): break
        sleep(0.5)
    left = procs(exe); closed = len(left)
    if left:
        say("Đang đóng các cửa sổ máy đang mở…")
        for p in left: kill(p)
        for _ in range(20):
            if not procs(exe): break
            sleep(0.5)
    say("Đang thay bản mới…")
    old = f"{install}.old-{int(time.time())}"; err = None
    for _ in range(30):                                                        # phần mềm diệt virus đang quét file → thử lại vài giây
        try: os.rename(install, old); err = None; break
        except OSError as e: err = e; sleep(1)
    if err is not None:
        log("update: không đổi tên được thư mục app:", repr(err))
        return exe, ("Không thay được thư mục app vì có chương trình khác đang mở file trong đó (cửa sổ cmd, phần mềm diệt virus…). "
                     "Đã mở lại bản cũ — đóng chương trình đó rồi bấm cập nhật lại."), closed
    try:
        say("Đang chép bản mới…")
        shutil.copytree(src, install)
    except Exception as e:
        log("update: chép bản mới lỗi:", repr(e))
        shutil.rmtree(install, ignore_errors=True)
        try: os.rename(old, install)
        except OSError: return None, f"Cập nhật lỗi và chưa trả lại được bản cũ — app cũ đang nằm ở: {old}", closed
        return exe, f"Chép bản mới bị lỗi ({e}) — đã giữ nguyên bản cũ.", closed
    return exe, None, closed


UPD = {"info": None, "t": 0.0}                       # bản app mới hơn trên web (download/pc.json) — đọc tối đa 5 phút / lần


def apply_remote_rtc(pc_json):
    """06/12b: công tắc từ xa trong download/pc.json — "rtc": false / 0 → tắt đường UDP, nhớ vào settings.json khoá "rtc_remote".
       Thiếu trường "rtc" (hoặc True / 1) = bật như hiện tại. Trả True nếu đường UDP được phép bật từ xa, False nếu bị tắt."""
    if not isinstance(pc_json, dict): return True
    val = pc_json.get("rtc")
    try:
        import rtclink
        off = rtclink.rtc_flag_off(val)
    except Exception:
        off = (val is False) or (isinstance(val, (int, float)) and val == 0)
    want = not off
    p = prefs()
    cur = p.get("rtc_remote")
    if cur is None:
        if not want: prefs({"rtc_remote": False})
    elif bool(cur) != want:
        prefs({"rtc_remote": want})
    return want


# 07/12 · 🎄 Logo Noel đi theo công tắc Noel của web (⚙️ Cài đặt › 🎄 Noel: settings.data xmas_on · xmas_until · xmas_logo).
#   Chỉ đổi logo cửa sổ + thanh tác vụ (file .exe / lối tắt giữ logo thường). Nhớ trạng thái lần trước trong prefs để mở app không bị nháy logo.
NOEL_ICON = {"on": bool(prefs().get("noel_ico")), "t": 0.0}


def noel_logo_on(d):
    """d = {"on","until","logo"} (chữ, lấy bằng ->>). Bật khi công tắc Noel bật, chưa quá ngày tự tắt (hết ngày đó giờ VN) và admin không tắt riêng phần logo."""
    if not isinstance(d, dict) or str(d.get("on") or "").strip().lower() != "true": return False
    if str(d.get("logo") or "").strip().lower() == "false": return False
    u = str(d.get("until") or "").strip()
    if u:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", u): return False
        try: end = datetime.datetime.strptime(u, "%Y-%m-%d").replace(tzinfo=datetime.timezone(datetime.timedelta(hours=7))) + datetime.timedelta(days=1)
        except Exception: return False
        if datetime.datetime.now(datetime.timezone.utc) >= end: return False
    return True


def noel_fetch(timeout=8):
    """Đọc công tắc Noel (khoá công khai, chỉ 3 ô). Lỗi mạng → giữ trạng thái cũ."""
    try:
        sel = urllib.parse.quote("on:data->>xmas_on,until:data->>xmas_until,logo:data->>xmas_logo", safe=":,")
        code, raw = http("GET", SB + "/rest/v1/settings?id=eq.1&select=" + sel, headers={"apikey": KEY}, timeout=timeout)
        rows = json.loads(raw.decode("utf-8") or "[]") if code == 200 else None
        if isinstance(rows, list) and rows and isinstance(rows[0], dict):
            on = noel_logo_on(rows[0]); NOEL_ICON["t"] = time.time()
            if on != NOEL_ICON["on"]:
                NOEL_ICON["on"] = on
                try: prefs({"noel_ico": on})
                except Exception: pass
    except Exception as e: log("noel:", e)
    return NOEL_ICON["on"]


def app_icon_path():
    """icon_noel.png khi Noel đang bật (có file), còn lại icon.png."""
    base = getattr(sys, "_MEIPASS", HERE)
    p = os.path.join(base, "icon_noel.png")
    return p if NOEL_ICON["on"] and os.path.isfile(p) else os.path.join(base, "icon.png")


def fetch_update_info(force=False, timeout=8, with_min=True):
    """Bản app MỚI HƠN đang phát hành (dict của download/pc.json) hoặc None. Kèm bản tối thiểu admin đặt (settings.min_app_pc):
       cổng chặn app cũ vẫn cho đọc settings → app cũ bị chặn vẫn biết để hiện nút cập nhật. Bản chạy thử từ mã nguồn: luôn None."""
    if not FROZEN: return None
    if not force and time.time() - UPD["t"] < 300: return UPD["info"]
    if with_min:
        try:
            sel = urllib.parse.quote("min_app_pc:data->>min_app_pc,web:data->>web", safe=":,")     # chỉ lấy 2 ô cần (đỡ tốn băng thông)
            code, raw = http("GET", SB + "/rest/v1/settings?id=eq.1&select=" + sel, headers={"apikey": KEY}, timeout=timeout)
            rows = json.loads(raw.decode("utf-8") or "[]") if code == 200 else []
            d = rows[0] if isinstance(rows, list) and rows and isinstance(rows[0], dict) else None
            if d is not None: set_web(d.get("web")); OUTDATED["min"] = str(d.get("min_app_pc") or "").strip()
        except Exception as e: log("update check (settings):", e)
    try:
        code, raw = http("GET", WEB.rstrip("/") + "/download/pc.json", timeout=timeout)
        j = json.loads(raw.decode("utf-8") or "{}") if code == 200 else {}
        if code == 200 and isinstance(j, dict):
            apply_remote_rtc(j)                                             # 06/12b: công tắc từ xa bật/tắt đường UDP
        UPD["info"] = j if isinstance(j, dict) and int(num(j.get("code"))) > app_code() else None
        UPD["t"] = time.time()
    except Exception as e: log("update check:", e)
    return UPD["info"]


def update_claim(ttl=600):
    """Chỉ 1 nơi được TỰ mở trình cập nhật trong 10 phút (mở nhiều cửa sổ máy cùng lúc / cập nhật lỗi rồi mở lại app → không lặp)."""
    p = os.path.join(DATA, "update.claim")
    try:
        if time.time() - os.path.getmtime(p) < ttl: return False
        os.remove(p)
    except OSError: pass
    try: os.close(os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)); return True
    except OSError: return False


def cleanup_update_leftovers(here=None, tries=10, gap=3.0):
    """Bản mới mở lên: xoá thư mục '<tên>.update' và '<tên>.old-<số>' cạnh thư mục app — CHỈ khi bên trong đúng là bản app."""
    import shutil
    here = os.path.abspath(here or HERE); parent, base = os.path.split(here)
    if parent == here: return
    old_re = re.compile(re.escape(base) + r"\.old-\d+", re.I)
    try: names = os.listdir(parent)
    except OSError: return
    for n in names:
        if n.lower() != (base + ".update").lower() and not old_re.fullmatch(n): continue
        p = os.path.join(parent, n)
        if not os.path.isdir(p) or not (find_app_dir(p) or _no_files(p)): continue
        for i in range(tries):                                                 # trình cập nhật có thể còn đang thoát
            try: remove_app_tree(p); break
            except OSError:
                if i + 1 < tries: time.sleep(gap)


def run_finish_update(install, wait_pid, test_out=None, open_id=None):
    """--finish-update: cửa sổ nhỏ "Đang cập nhật…" trong lúc thay bản → mở lại app (lỗi thì mở lại bản cũ).
       test_out (GitHub Actions): không cửa sổ, không mở lại app — ghi kết quả ra file."""
    if test_out:
        try:
            exe, err, closed = finish_update(HERE, install, wait_pid)
            res = ["FAIL", err] if err else ["OK", f"closed={closed}", f"exe={exe}"]
        except Exception:
            res = ["FAIL", traceback.format_exc()]
        with open(test_out, "w", encoding="utf-8") as f: f.write("\n".join(res) + "\n")
        return
    import tkinter as tk
    root = tk.Tk(); root.title("CloudBlue — đang cập nhật"); root.configure(bg=BG); root.resizable(False, False)
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight(); root.geometry(f"470x150+{(sw - 470) // 2}+{(sh - 150) // 3}")
    tk.Label(root, text="Đang cập nhật CloudBlue PC…", font=(FONT, 12, "bold"), fg=TXT, bg=BG, anchor="w").pack(fill="x", padx=20, pady=(22, 4))
    sub = tk.Label(root, text="Chờ app cũ đóng…", font=(FONT, 10), fg=DIM, bg=BG, anchor="w", justify="left", wraplength=430)
    sub.pack(fill="x", padx=20)
    q = queue.Queue()
    def work():
        try: q.put(("done",) + finish_update(HERE, install, wait_pid, lambda m: q.put(("msg", m))))
        except Exception as e:
            log("update:", traceback.format_exc()); q.put(("done", os.path.join(install, EXE_NAME), f"Cập nhật lỗi: {e}", 0))
    def pump():
        try:
            while True:
                it = q.get_nowait()
                if it[0] == "msg": sub.config(text=it[1]); continue
                _, exe, err, _closed = it
                if err is None:
                    sub.config(text="Xong — đang mở lại app…", fg=OK)
                    try: launch_app(exe, "--updated", *([f"blueroblox://phone/{open_id}"] if open_id else []))   # mở lại máy đang dùng
                    except Exception as e: log("update: mở app mới lỗi:", e)
                    root.after(700, root.destroy); return
                sub.config(text=err, fg=BAD); log("update:", err)
                if exe and os.path.isfile(exe):
                    try: launch_app(exe)
                    except Exception as e: log("update: mở lại bản cũ lỗi:", e)
                tk.Button(root, text="Đóng", command=root.destroy, bg=LINE, fg=TXT, relief="flat", bd=0, font=(FONT, 10, "bold"),
                          padx=14, pady=5, cursor="hand2").pack(anchor="e", padx=20, pady=(8, 0))
                root.geometry("470x200"); return
        except queue.Empty: pass
        root.after(100, pump)
    threading.Thread(target=work, daemon=True).start()
    root.after(100, pump); root.mainloop()


class UpdateDlg(Dlg):
    """Bấm dải "Có bản app mới": tải + thay bản mới + tự mở lại (giống app điện thoại). App nằm chung thư mục với file khác → hướng dẫn tải tay."""
    def __init__(self, app, info, auto=False):
        super().__init__(app, "Cập nhật CloudBlue PC", 540, 360)
        tk = app.tk; self.info = info; self.stop = False; self.running = False; self.auto = can_self_update() and parent_writable()
        mb_ = num(info.get("size")) / 1048576
        f = self.section(f"Bản mới {info.get('version') or ''}" + (f"  ·  {mb_:.0f} MB" if mb_ else "") + f"  (đang dùng {APP_VER})")
        if self.auto:
            txt = ("Bấm Cập nhật ngay: app tự tải bản mới, đóng các cửa sổ máy đang mở, thay bản mới rồi tự mở lại (khoảng 1 phút). "
                   "Tài khoản, máy và cài đặt giữ nguyên.")
        else:
            txt = ("App đang nằm chung thư mục với file khác (hoặc trong thư mục không được ghi) nên không tự thay được. "
                   "Bấm Tải về → đóng app → giải nén file vừa tải đè lên thư mục app cũ → mở lại CloudBluePC.exe.")
        self.label(f, txt, self.app.f_t, TXT, wraplength=490).pack(fill="x")
        self.msg = self.label(f, "", (FONT, 10, "bold"), TXT, wraplength=490); self.msg.pack(fill="x", pady=(14, 0))
        bb = tk.Frame(self.foot, bg=CARD); bb.pack(fill="x", padx=16, pady=10)
        self.later = self.app.btn(bb, "Để sau", self.close, "soft"); self.later.pack(side="left")
        self.go = self.app.btn(bb, "Cập nhật ngay" if self.auto else "Tải về", self.start if self.auto else self.manual); self.go.pack(side="right")
        self.hand = self.app.btn(bb, "Tải bằng tay", self.manual, "soft")       # hiện khi tự cập nhật bị lỗi
        if auto and self.auto: app.root.after(400, self.start)                 # app quá cũ / bấm cập nhật từ cửa sổ máy → tải luôn, khỏi bấm thêm

    def say_(self, text, col=TXT):
        if self.alive and self.msg.winfo_exists(): self.msg.config(text=text, fg=col)

    def close(self):
        self.stop = True; super().close()

    def manual(self):
        webbrowser.open(WEB.rstrip("/") + "/download/CloudBluePC.zip")
        self.say_("Đang tải trong trình duyệt — tải xong: đóng app, giải nén đè lên thư mục app cũ, mở lại CloudBluePC.exe.", OK)

    def cancel(self):
        self.stop = True; self.say_("Đang huỷ…", WARN)

    def start(self):
        if self.running: return
        self.running = True; self.stop = False
        self.go.config(state="disabled"); self.later.config(text="Huỷ", command=self.cancel)
        self.say_("Đang tải bản mới…", WARN); last = [-1]
        def prog(done, total):
            pct = done * 100 // total if total else -1
            if pct == last[0]: return
            last[0] = pct
            t = f"Đang tải bản mới… {pct}%  ({done / 1048576:.0f} / {total / 1048576:.0f} MB)" if total else f"Đang tải bản mới… {done / 1048576:.0f} MB"
            self.app.ui(lambda: self.say_(t, WARN))
        def job():
            src = prepare_update(self.info, HERE, prog, lambda: self.stop)
            if self.stop: raise ApiError(0, "Đã huỷ cập nhật.")
            self.app.ui(lambda: self.say_("Đang mở trình cập nhật — app tự đóng rồi mở lại…", WARN))
            ro = getattr(self.app, "reopen_id", None)
            try: launch_app(os.path.join(src, EXE_NAME), "--finish-update", HERE, str(os.getpid()), *(["--open", ro] if ro else []))
            except OSError as e:
                log("update: không mở được trình cập nhật:", repr(e))
                raise ApiError(0, "Không mở được bản mới vừa tải (phần mềm diệt virus chặn?) — bấm Tải bằng tay.") from e
            return src
        def ok(_src):
            self.app.root.after(500, self.app.root.destroy)                # thoát để trình cập nhật thay được thư mục app
        def fail(m):
            self.running = False
            if self.go.winfo_exists(): self.go.config(state="normal")
            if self.later.winfo_exists(): self.later.config(text="Để sau", command=self.close)
            if self.go.winfo_exists(): self.go.config(text="Thử lại")
            if self.hand.winfo_exists() and not self.hand.winfo_ismapped() and "huỷ" not in m: self.hand.pack(side="right", padx=(0, 8))
            self.say_("✗ " + m, BAD)
        self.bg(job, ok, fail)


# ================================================================ ▦ XEM TẤT CẢ MÁY (17/11d)
#   Lưới mọi máy: máy đang chạy PHÁT HÌNH TRỰC TIẾP (chế độ xem trước của máy chủ: hình nhỏ ~8 khung/giây, chỉ xem —
#   không đá phiên đang điều khiển ở nơi khác), máy khác hiện trạng thái. Bấm ô = mở máy (hiện ngay ở ô bên phải).
#   Chỉ ô đang thấy trên màn hình mới phát hình (tối đa WALL_LIVE ô cùng lúc); rời trang là tắt hết.
WALL_LIVE = 12
_PPM = {}


def ppm_ok(root):
    """Tk của máy này đọc được ảnh PPM gửi thẳng (nhanh, không phải nén) chưa — thử 1 lần, nhớ kết quả."""
    v = _PPM.get("ok")
    if v is None:
        try:
            import tkinter as _t
            im = _t.PhotoImage(master=root, data=b"P6\n2 1\n255\n" + bytes((10, 20, 30, 200, 100, 50)), format="ppm")
            px = im.get(1, 0)
            px = tuple(int(x) for x in (px if isinstance(px, (tuple, list)) else str(px).split()))[:3]
            v = px == (200, 100, 50)
        except Exception: v = False
        _PPM["ok"] = v
    return v


def rgb_image_data(w, h, raw, ppm=True):
    """Ảnh RGB thô (w×h×3 byte) → (data, định dạng) cho PhotoImage: PPM (nhanh) hoặc PNG (dự phòng)."""
    if ppm: return b"P6\n%d %d\n255\n" % (w, h) + bytes(raw), "ppm"
    import base64
    s = w * 3
    return base64.b64encode(_png(w, h, [raw[i * s:(i + 1) * s] for i in range(h)])).decode("ascii"), "png"


def fit_box(fw, fh, bw, bh):
    """Cỡ hình vừa khít ô (giữ tỉ lệ, số chẵn cho bộ đổi cỡ)."""
    if fw <= 0 or fh <= 0 or bw <= 0 or bh <= 0: return 2, 2
    s = min(bw / fw, bh / fh)
    return max(2, int(fw * s) // 2 * 2), max(2, int(fh * s) // 2 * 2)


def orient_of(w, h, prev=False):
    """04/12d · Ngang (True) khi w > h * 1.1, dọc (False) khi h > w * 1.1, còn lại giữ hướng cũ (hysteresis)."""
    try: w, h = float(w or 0), float(h or 0)
    except (TypeError, ValueError): return bool(prev)
    if w <= 0 or h <= 0: return bool(prev)
    if w > h * 1.1: return True
    if h > w * 1.1: return False
    return bool(prev)


def res_wh(res):
    """04/12d · '720x1280' → (720, 1280); sai dạng → (0, 0)."""
    m = re.match(r"^\s*(\d+)\s*[xX×]\s*(\d+)\s*$", str(res or ""))
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def wor_key(pid): return "wor_" + str(pid or "").strip().lower()


def wor_get(pid, res=None):
    """04/12d · Hướng ban đầu của ô máy: nhớ trong cài đặt (wor_<pid>) → cỡ res đã mua → dọc."""
    v = prefs().get(wor_key(pid))
    if v == "l": return True
    if v == "p": return False
    w, h = res_wh(res)
    return orient_of(w, h, False) if w and h else False


def wor_save(pid, w, h, prev=None):
    """04/12d · Nhớ hướng ngang/dọc ('l'/'p') của máy vào cài đặt theo cỡ hình mới; trả về land (bool)."""
    if not pid: return bool(prev)
    cur = wor_get(pid) if prev is None else bool(prev)
    land = orient_of(w, h, cur)
    val = "l" if land else "p"
    k = wor_key(pid)
    if prefs().get(k) != val: prefs({k: val})
    return land


def wall_pack(lands, cols):
    """04/12d · Xếp ô lưới Xem tất cả theo thứ tự: dọc 1 cột · ngang 2 cột (hoặc cả hàng khi chỉ có 1–2 cột); không vừa thì xuống hàng."""
    cols = max(1, int(cols or 1))
    out = []; r = c = 0
    for land in lands:
        span = min(2, cols) if land else 1
        if c + span > cols: r += 1; c = 0
        out.append((r, c, span))
        c += span
        if c >= cols: r += 1; c = 0
    return out


def short_left(iso):
    """'còn 5 ngày' / 'còn 3 giờ' (ô nhỏ: chỉ đơn vị lớn nhất)."""
    t = fmt_left(iso).split(" · ")[0]
    m = re.match(r"(còn \d+ (ngày|giờ))", t)
    return m.group(1) if m else t


def phone_live(app, p):
    """Máy điều khiển được ngay (đang chạy, không bị khoá — admin thì được cả máy khoá)."""
    adm = (getattr(app, "prof", None) or {}).get("role") == "admin"
    return p.get("status") == "active" and (not p.get("locked") or adm)


class LiveTile:
    """1 ô xem trước trực tiếp. Giải mã ở luồng mạng của ô (hình đã thu nhỏ đúng cỡ ô), luồng giao diện chỉ việc dán ảnh."""

    def __init__(self, wall, p):
        self.wall, self.app, self.p, self.pid = wall, wall.app, p, str(p.get("id"))
        self.cli = None; self.dec = None; self.need_key = True; self.kf_t = 0.0; self.gen = 0
        self.lock = threading.Lock(); self.pending = None; self.frames = 0
        self.ended = ""; self.err = ""; self.playing = False; self.seen_t = 0.0; self.retry_at = 0.0
        self.land = wor_get(self.pid, p.get("res") if isinstance(p, dict) else None)  # 04/12d: theo hướng nhớ sẵn / res mua
        self._wor_saved = None
        self.box_wh = (320, 180) if self.land else (180, 320)                         # cỡ khung hình trong ô (luồng giao diện cập nhật)

    def _note_size(self, w, h):
        """04/12d · Cập nhật hướng ngang/dọc từ welcome / size / khung hình giải mã; đổi hướng thì báo lưới xếp lại."""
        if not w or not h: return
        nl = orient_of(w, h, self.land)
        ch = nl != self.land
        self.land = nl
        if ch or self._wor_saved != nl:
            self._wor_saved = nl
            wor_save(self.pid, w, h, nl)
        if ch: self.wall.orient_changed()

    def play(self):
        if self.playing or self.ended or time.time() < self.retry_at: return
        self.playing = True; self.err = ""; self.gen += 1
        threading.Thread(target=self._start, args=(self.gen,), daemon=True).start()

    def _start(self, g):
        try:
            import brstream
            ep = self.app.auth.rpc("cloudphone_endpoint", {"p_id": self.pid}) or {}
            if g != self.gen or not self.playing: return
            if not (ep.get("stream") or {}).get("preview"):
                self.ended = L("Máy chủ chưa có hình xem trước", "No live preview on this server yet"); self.playing = False; self.wall.dirty(); return
            mh = max(160, min(480, int(max(self.box_wh))))
            cli = brstream.StreamClient(ep, lambda force=False: self.app.auth.token(force), self.pid,
                                        lambda k, d, g=g: self._ev(g, k, d), q="eco", client="pc", maxh=mh, mode="preview")
            if g != self.gen or not self.playing: return
            self.cli = cli; cli.start()
        except TypeError:
            self.ended = L("Cập nhật app để xem trước", "Update the app for live preview"); self.playing = False; self.wall.dirty()
        except Exception as e:
            log("wall:", self.pid, e)
            self.err = str(e)[:120] or L("Chưa kết nối được", "Couldn't connect"); self.playing = False; self.retry_at = time.time() + 20; self.wall.dirty()

    def pause(self):
        self.playing = False; self.gen += 1
        c, self.cli = self.cli, None
        if c is not None: threading.Thread(target=c.close, daemon=True).start()
        self.dec = None; self.need_key = True

    def _ev(self, g, k, d):
        if g != self.gen: return
        if k == "video": self._decode(*d)
        elif k in ("welcome", "size") and isinstance(d, dict):     # 04/12d: nắm ngay hướng máy trước / khi xoay
            self._note_size(d.get("w"), d.get("h"))
        elif k == "state" and d and d[0] == "error":
            code = d[2] if len(d) > 2 else ""
            if code in ("PREVIEW_LIMIT", "NO_PREVIEW", "KICKED", "NOT_ACTIVE", "NOT_ALLOWED", "NOT_FOUND", "APP_OUTDATED"): self.ended = str(d[1])
            else: self.err = str(d[1]); self.retry_at = time.time() + 20
            self.playing = False; self.cli = None; self.wall.dirty()

    def _decode(self, flags, pts, data):
        try:
            import av
            if self.dec is None:
                ctx = av.CodecContext.create("h264", "r")
                try: ctx.thread_count = 1
                except Exception: pass
                try: ctx.options = {"flags": "+low_delay", "flags2": "+fast"}
                except Exception: pass
                self.dec = ctx; self.need_key = True
            if self.need_key and not (flags & 1):
                if time.time() - self.kf_t > 1.0 and self.cli is not None: self.kf_t = time.time(); self.cli.keyframe()
                return
            frames = self.dec.decode(av.Packet(data))
        except ImportError:
            self.ended = L("Máy này thiếu bộ giải mã hình", "No video decoder"); self.pause(); self.wall.dirty(); return
        except Exception as e:
            log("wall decode:", e); self.dec = None; self.need_key = True; return
        self.need_key = False
        if not frames: return
        fr = frames[-1]
        self._note_size(fr.width, fr.height)               # 04/12d: theo cỡ khung hình thật (ngang / dọc)
        tw, th = fit_box(fr.width, fr.height, *self.box_wh)
        try: arr = fr.reformat(width=tw, height=th, format="rgb24").to_ndarray()
        except Exception as e:
            log("wall frame:", e); return
        with self.lock: self.pending = (int(arr.shape[1]), int(arr.shape[0]), arr.tobytes())
        self.frames += 1

    def take(self):
        with self.lock:
            f, self.pending = self.pending, None
        return f


class PcTile(LiveTile):
    """22.11c · Ô xem trước 1 VPS GPU (máy PC thật): hình nhỏ CHỈ XEM qua trạm máy PC (máy chủ bản 22/11b) — không đá người đang điều khiển,
       máy PC không phải cài thêm gì. Máy chủ chưa lên bản có ô xem trước → ô hiện chữ, bấm vẫn điều khiển được."""

    def _note_size(self, w, h): pass                       # 04/12d: VPS GPU luôn ngang 16:9, không ghi wor_ / không xếp lại lưới ĐT

    def _start(self, g):
        try:
            import brstream
            ep = self.app.auth.rpc("pc_endpoint", {"p_id": self.pid}) or {}
            if g != self.gen or not self.playing: return
            st = ep.get("stream") or {}
            if not ep.get("online") or not (st.get("direct") or st.get("ws")):
                self.err = L("Máy chưa nối máy chủ (đang tắt, khởi động hoặc mất mạng)", "Not connected (off, booting or offline)")
                self.playing = False; self.retry_at = time.time() + 20; self.wall.dirty(); return
            mh = max(320, min(640, int(max(self.box_wh))))
            cli = brstream.StreamClient(ep, lambda force=False: self.app.auth.token(force), self.pid,
                                        lambda k, d, g=g: self._ev(g, k, d), q="eco", client="pc", maxh=mh, mode="preview", kind="pc")
            if g != self.gen or not self.playing: return
            self.cli = cli; cli.start()
        except TypeError:
            self.ended = L("Cập nhật app để xem trước", "Update the app for live preview"); self.playing = False; self.wall.dirty()
        except Exception as e:
            log("wall pc:", self.pid, e)
            self.err = str(e)[:120] or L("Chưa kết nối được", "Couldn't connect"); self.playing = False; self.retry_at = time.time() + 20; self.wall.dirty()

    def _ev(self, g, k, d):
        if g != self.gen: return
        if k == "state" and d and d[0] == "error":
            code = d[2] if len(d) > 2 else ""
            if code == "PREVIEW_LIMIT":                    # trạm máy PC bản cũ (< 22/11b) chưa có ô xem trước
                self.ended = L("Máy chủ chưa bật xem trước VPS GPU — bấm để điều khiển", "Live preview not enabled yet — click to control")
                self.playing = False; self.cli = None; self.wall.dirty(); return
            if code == "PV_FULL":                          # quá nhiều ô xem trước cùng lúc → thử lại sau
                self.err = str(d[1]); self.retry_at = time.time() + 30; self.playing = False; self.cli = None; self.wall.dirty(); return
        LiveTile._ev(self, g, k, d)


def pc_live(app, x):
    """22.11c · VPS GPU xem / điều khiển được ngay (đang thuê, máy đang chạy, không bảo trì — admin vẫn vào)."""
    try: code = vps_state(x)[0]
    except Exception: return False
    return x.get("state") == "active" and bool((x.get("pc") or {}).get("id")) and code in ("run", "warn") and not pc_maint_msg(getattr(app, "prof", None))


class WallDlg(Dlg):
    """▦ Xem tất cả máy: lưới mọi máy (máy đang chạy phát hình trực tiếp) · bấm ô = mở máy · trang tự cập nhật theo danh sách.
       22.11c: có cả VPS GPU (ô ngang 16:9, xem trước qua trạm máy PC) — khách có cả 2 loại thì có chip lọc Tất cả / VPS GPU / Cloud Phone."""
    GAP, PAD = 10, 16

    def __init__(self, app, kind="all"):
        super().__init__(app, L("Xem tất cả máy", "All machines"), 1180, 800)
        tk = app.tk; self.tk = tk; self.tiles = {}; self.cells = {}; self.ppm = ppm_ok(app.root)
        self.kind = kind if kind in ("all", "pc", "phone") else "all"
        self.rows = []; self.pcs = []; self.sig = None; self.t_vis = 0.0; self._dirty = False; self._orient_dirty = False; self._wait = None
        self.lay = {"pc": (0, 0), "phone": (0, 0)}         # mỗi lưới: (số cột, bề ngang ô)
        self.chips = tk.Frame(self.body, bg=BG)
        self.sum = self.label(self.body, "", app.f_t, DIM)
        self.hd_pc = self.label(self.body, "🖥 VPS GPU", (FONT, 11, "bold"), TXT)
        self.grid_pc = tk.Frame(self.body, bg=BG)
        self.hd_ph = self.label(self.body, "📱 Cloud Phone", (FONT, 11, "bold"), TXT)
        self.grid = tk.Frame(self.body, bg=BG)
        bb = tk.Frame(self.foot, bg=CARD); bb.pack(fill="x", padx=16, pady=10)
        self.label(bb, L("Bấm vào ô để điều khiển máy · chỉ ô đang thấy mới phát hình", "Click a machine to control it · only visible tiles play"),
                   app.f_s, DIM).pack(side="left")
        app.btn(bb, L("⟳ Làm mới", "⟳ Refresh"), self.reload, "ghost", padx=12, pady=5, font=(FONT, 9, "bold")).pack(side="right")
        for g in (self.grid, self.grid_pc): g.bind("<Configure>", lambda e: self._relayout(), add="+")
        self.update_rows(list(getattr(app, "rows_last", []) or []))
        self.win.after(120, self._tick)

    # ---------- dữ liệu ----------
    def _pc_rows(self):
        now_ = now_utc()
        data = getattr(self.app, "vps_last", None) or {}
        return [x for x in (data.get("items") or []) if isinstance(x, dict) and not vps_hidden(x, now_) and (x.get("pc") or {}).get("id")
                and x.get("state") not in ("ended", "cancelled")]

    def update_rows(self, rows):
        if not self.alive: return
        pcs = self._pc_rows()
        try:
            sig = json.dumps([self.kind, [[p.get(k) for k in ("id", "name", "status", "locked", "expires_at", "ram", "android")] for p in rows],
                              [[(x.get("pc") or {}).get("id"), (x.get("pc") or {}).get("name"), vps_state(x)[0], x.get("until"), x.get("os_name")] for x in pcs],
                              bool(pc_maint_msg(getattr(self.app, "prof", None)))], default=str)
        except Exception: sig = None
        self.rows = list(rows); self.pcs = pcs
        if sig is not None and sig == self.sig: return
        self.sig = sig; self._build()

    def set_kind(self, kind):
        if kind not in ("all", "pc", "phone") or kind == self.kind: return
        self.kind = kind; self.sig = None; self.update_rows(self.rows)

    def reload(self):
        for t in self.tiles.values(): t.ended = ""; t.err = ""; t.retry_at = 0.0
        self.sig = None; self.app.refresh(quiet=True); self.update_rows(self.rows); self.t_vis = 0.0

    def dirty(self): self._dirty = True                  # luồng khác báo ô đổi trạng thái → luồng giao diện vẽ lại ô
    def orient_changed(self): self._orient_dirty = True; self._dirty = True   # 04/12d: ô xoay dọc ↔ ngang → _tick xếp lại không dựng lại lưới

    def _tile_land(self, pid, p=None):
        """04/12d · Hướng hiện tại của ô Cloud Phone: luồng xem trước đang chạy → cài đặt wor_<pid> → res mua → dọc."""
        t = self.tiles.get(pid)
        if t is not None: return bool(t.land)
        return wor_get(pid, p.get("res") if isinstance(p, dict) else None)

    def _counts(self, show_ph, show_pc):
        run_ph = sum(1 for p in self.rows if phone_live(self.app, p)) if show_ph else 0
        run_pc = sum(1 for x in self.pcs if pc_live(self.app, x)) if show_pc else 0
        parts = []
        if show_pc and self.pcs: parts.append(f"{len(self.pcs)} VPS GPU")
        if show_ph and self.rows: parts.append(f"{len(self.rows)} Cloud Phone")
        t = " · ".join(parts) + L(f" · ● {run_ph + run_pc} đang chạy", f" · ● {run_ph + run_pc} running")
        pz = sum(1 for p in self.rows if p.get("status") == "expired") if show_ph else 0
        if pz: t += L(f" · ⏸ {pz} tạm dừng", f" · ⏸ {pz} paused")
        return t

    # ---------- dựng lưới ----------
    def _chips(self, both):
        for w in self.chips.winfo_children(): w.destroy()
        if not both: return False
        opts = (("all", L(f"Tất cả ({len(self.pcs) + len(self.rows)})", f"All ({len(self.pcs) + len(self.rows)})")),
                ("pc", f"🖥 VPS GPU ({len(self.pcs)})"), ("phone", f"📱 Cloud Phone ({len(self.rows)})"))
        for k, t in opts:
            on = k == self.kind
            b = self.app.btn(self.chips, t, lambda k=k: self.set_kind(k), "primary" if on else "ghost", padx=12, pady=4, font=(FONT, 9, "bold"))
            b.pack(side="left", padx=(0, 6))
        return True

    def _build(self):
        tk = self.tk
        both = bool(self.pcs) and bool(self.rows)
        kind = self.kind if both else ("pc" if self.pcs and not self.rows else "phone" if self.rows else "all")
        show_pc, show_ph = kind in ("all", "pc") and bool(self.pcs), kind in ("all", "phone") and bool(self.rows)
        for w in (self.chips, self.sum, self.hd_pc, self.grid_pc, self.hd_ph, self.grid): w.pack_forget()
        if self._chips(both): self.chips.pack(fill="x", padx=self.PAD, pady=(10, 0))
        self.sum.config(text=self._counts(show_ph, show_pc) if (show_ph or show_pc) else L("Bạn chưa có máy nào.", "You have no machines yet."))
        self.sum.pack(fill="x", padx=self.PAD + 2, pady=(8, 2))
        if show_pc:
            if show_ph: self.hd_pc.pack(fill="x", padx=self.PAD + 2, pady=(8, 0))
            self.grid_pc.pack(fill="x", padx=self.PAD, pady=(6, 10))
        if show_ph:
            if show_pc: self.hd_ph.pack(fill="x", padx=self.PAD + 2, pady=(8, 0))
            self.grid.pack(fill="x", padx=self.PAD, pady=(6, 16))
        keep = ({str(p.get("id")) for p in self.rows} if show_ph else set()) | ({str(x["pc"]["id"]) for x in self.pcs} if show_pc else set())
        for pid in list(self.tiles):
            if pid not in keep: self.tiles.pop(pid).pause()
        for g in (self.grid, self.grid_pc):
            for w in g.winfo_children(): w.destroy()
        self.cells = {}
        if show_pc:
            for x in self.pcs:
                pid = str(x["pc"]["id"]); live = pc_live(self.app, x)
                t = self.tiles.get(pid)
                if live and t is None: t = self.tiles[pid] = PcTile(self, {"id": pid})
                elif not live and t is not None: self.tiles.pop(pid).pause(); t = None
                self.cells[pid] = self._cell_pc(x, live)
        if show_ph:
            for p in self.rows:
                pid = str(p.get("id")); live = phone_live(self.app, p)
                t = self.tiles.get(pid)
                if live and t is None: t = self.tiles[pid] = LiveTile(self, p)
                elif not live and t is not None: self.tiles.pop(pid).pause(); t = None
                if t is not None: t.p = p
                self.cells[pid] = self._cell(p, live)
        self.lay = {"pc": (0, 0), "phone": (0, 0)}; self._relayout()

    def _box(self, parent, live, tone, icon, txt, sub, click):
        """Khung đen của 1 ô (hình trực tiếp nằm trên, lớp che hiện trạng thái khi chưa có hình)."""
        tk = self.tk
        edge = _mix(tone, BG, .45 if live else .40)
        box = tk.Frame(parent, bg="#02040c", highlightbackground=edge, highlightthickness=1, radius=12, cursor="hand2" if live else "")
        box.pack(fill="x"); box.pack_propagate(False)
        scr = tk.Label(box, bg="#02040c", bd=0, highlightthickness=0, cursor="hand2" if live else "")
        cover = tk.Frame(box, bg="#02040c", cursor="hand2" if live else "")
        inner = tk.Frame(cover, bg="#02040c"); inner.place(relx=.5, rely=.5, anchor="center")
        ic = tk.Label(inner, text=icon, font=("Segoe UI Emoji", 22), fg="#ffffff", bg="#02040c"); ic.pack()
        s1 = tk.Label(inner, text=txt, font=(FONT, 9, "bold"), fg=tone if live or tone == WARN else _mix(BAD, "#ffffff", .8), bg="#02040c",
                      wraplength=220, justify="center"); s1.pack(pady=(4, 0))
        s2 = tk.Label(inner, text=sub, font=(FONT, 8), fg=_mix("#ffffff", "#02040c", .7), bg="#02040c", justify="center"); s2.pack()
        cover.place(x=0, y=0, relwidth=1, relheight=1)
        dot = tk.Label(box, text="●" if live else "○", font=(FONT, 9, "bold"), fg=tone, bg="#02040c")
        dot.place(relx=1.0, x=-8, y=6, anchor="ne")
        for w in (box, scr, cover, inner, ic, s1, s2, dot): w.bind("<Button-1>", click)
        return {"box": box, "scr": scr, "cover": cover, "s1": s1, "s2": s2, "dot": dot, "img": None, "live": live, "shown": False}

    def _cell(self, p, live):
        tk = self.tk; app = self.app
        cell = tk.Frame(self.grid, bg=BG)
        st = p.get("status")
        tone = OK if live else WARN if st in ("pending", "cancelling") else BAD
        lk = p.get("locked") and not (getattr(app, "prof", None) or {}).get("role") == "admin"
        txt = ("🔒 " + L("Bị khoá", "Locked")) if lk else ("● " + L("Đang chạy", "Running")) if live else \
              ("◌ " + L("Đang tạo…", "Creating…")) if st == "pending" else ("⏸ " + L("Tạm dừng — chờ gia hạn", "Paused — renew to use")) if st == "expired" \
              else ("◌ " + L("Đang huỷ…", "Cancelling…")) if st == "cancelling" else ("⚠ " + L("Lỗi", "Error"))
        c = self._box(cell, live, tone, "📱", txt, L("Bấm để điều khiển", "Click to control") if live else "", lambda _e=None, p=p: self.open(p))
        nm = tk.Label(cell, text=p.get("name") or L("Máy", "Phone"), font=(FONT, 10, "bold"), fg=TXT, bg=BG, anchor="w")
        nm.pack(fill="x", pady=(6, 0))
        info = f"{p.get('ram')}GB · Android {p.get('android') or '9'}"
        if p.get("expires_at"):
            lf = left_secs(p["expires_at"]); info += " · " + short_left(p["expires_at"])
        else: lf = 9e9
        tk.Label(cell, text=info, font=app.f_s, fg=BAD if lf <= 0 else WARN if lf < 86400 else DIM, bg=BG, anchor="w").pack(fill="x")
        c.update(cell=cell, kind="phone"); return c

    def _cell_pc(self, x, live):
        """22.11c · ô 1 VPS GPU: khung ngang 16:9, tên + Windows + card + thời gian còn lại."""
        tk = self.tk; app = self.app; pc = x.get("pc") or {}
        cell = tk.Frame(self.grid_pc, bg=BG)
        code, st, col, why = vps_state(x)
        mt = pc_maint_msg(getattr(app, "prof", None))
        tone = OK if live else WARN if code in ("wait", "inst", "off", "warn", "boot", "down", "offd") or mt else BAD if code == "exp" else DIM
        txt = ("● " + L("Đang chạy", "Running")) if live else (L("🛠 Đang bảo trì", "🛠 Maintenance") if mt and code in ("run", "warn") else st)
        c = self._box(cell, live, tone, "🖥", txt, L("Bấm để điều khiển", "Click to control") if live else "", lambda _e=None, q=x: self.open_pc(q))
        nm = str(pc.get("name") or L("VPS GPU", "GPU VPS")) + (f"  ·  {pc.get('code')}" if pc.get("code") and str(pc.get("code")) not in str(pc.get("name") or "") else "")
        tk.Label(cell, text=nm, font=(FONT, 10, "bold"), fg=TXT, bg=BG, anchor="w").pack(fill="x", pady=(6, 0))
        spec = [str(x.get("os_name") or "")] + [str(g) for g in (pc.get("gpus") or [])[:1] if g]
        lf = left_secs(x["until"]) if x.get("until") else 9e9
        if x.get("until"): spec.append(short_left(x["until"]))
        tk.Label(cell, text=" · ".join(q for q in spec if q), font=app.f_s, fg=BAD if lf <= 0 else WARN if lf < 86400 else DIM, bg=BG, anchor="w").pack(fill="x")
        c.update(cell=cell, kind="pc"); return c

    def _relayout(self):
        if not self.alive: return
        dp = getattr(self.tk, "dp", 1.0); gap = int(self.GAP * dp)
        for kind, grid, mn, mx, ratio in (("phone", self.grid, 178, 6, 16 / 9), ("pc", self.grid_pc, 300, 4, 9 / 16)):
            try: W = grid.winfo_width()
            except Exception: continue
            if W < 50: continue
            cols = max(1, min(mx, int((W + gap) // (int(mn * dp) + gap))))
            tw = (W - gap * (cols - 1)) // cols
            if kind == "phone":                            # 04/12d: ô ngang chiếm 2 cột (tỉ lệ 16:9), ô dọc 1 cột (9:16), không dựng lại ô
                items = [(str(p.get("id")), p) for p in self.rows if (self.cells.get(str(p.get("id"))) or {}).get("kind") == "phone"]
                lands = tuple(self._tile_land(pid, p) for pid, p in items)
                key = (cols, tw, lands)
                if key == self.lay.get(kind): continue
                self.lay[kind] = key
                for j in range(6): grid.grid_columnconfigure(j, weight=1 if j < cols else 0, uniform=("wall" + kind) if j < cols else "")
                for (pid, _p), land, (r, col, span) in zip(items, lands, wall_pack(lands, cols)):
                    c = self.cells[pid]
                    bw = tw * span + gap * (span - 1)
                    bh = int(bw * (9 / 16 if land else 16 / 9))
                    c["bw"] = bw; c["land"] = land
                    c["cell"].grid(row=r, column=col, columnspan=span, sticky="new",
                                   padx=(0 if col == 0 else gap // 2, 0 if col + span >= cols else gap // 2), pady=(0, gap + 4))
                    c["box"].configure(height=bh)
                    t = self.tiles.get(pid)
                    if t is not None: t.box_wh = (max(40, bw - 8), max(40, bh - 8))
            else:
                if (cols, tw) == self.lay.get(kind): continue
                self.lay[kind] = (cols, tw)
                th = int(tw * ratio)
                for j in range(6): grid.grid_columnconfigure(j, weight=1 if j < cols else 0, uniform=("wall" + kind) if j < cols else "")
                ids = [str(x["pc"]["id"]) for x in self.pcs]
                i = 0
                for pid in ids:
                    c = self.cells.get(pid)
                    if c is None or c.get("kind") != kind: continue
                    c["cell"].grid(row=i // cols, column=i % cols, sticky="new", padx=(0 if i % cols == 0 else gap // 2, 0 if i % cols == cols - 1 else gap // 2), pady=(0, gap + 4))
                    c["box"].configure(height=th)
                    t = self.tiles.get(pid)
                    if t is not None: t.box_wh = (max(40, tw - 8), max(40, th - 8))
                    i += 1

    # ---------- phát hình ----------
    def _visible(self):
        """Mã các ô đang thấy trong khung cuộn (chỉ khi trang này đang ở trên cùng và cửa sổ không thu nhỏ)."""
        app = self.app
        try:
            if app.root.state() == "iconic": return set()
        except Exception: pass
        top = next((p for p in reversed(app.pages) if p.alive), None)
        if top is not self: return set()
        cv = app.scrollers.get(str(self.win))
        if cv is None: return set()
        try: y0, H = cv.winfo_rooty(), cv.winfo_height()
        except Exception: return set()
        out = set()
        for pid, c in self.cells.items():
            b = c["box"]
            try:
                if not b.winfo_ismapped(): continue
                a = b.winfo_rooty() - y0; h = b.winfo_height()
            except Exception: continue
            if a + h > 0 and a < H: out.add(pid)
        return out

    def _tick(self):
        if not self.alive: return
        if self._orient_dirty:                             # 04/12d: có ô xoay dọc ↔ ngang → xếp lại trên luồng giao diện
            self._orient_dirty = False; self.lay["phone"] = (0, 0); self._relayout()
        now = time.time()
        if now - self.t_vis > 1.0 or self._dirty:
            self.t_vis = now; self._dirty = False
            vis = self._visible()
            try: docked = set(self.app.docked_pids())                 # 17/11e: nhiều máy đang mở bên phải
            except Exception: docked = {self.app.docked_pid()}
            n = sum(1 for t in self.tiles.values() if t.playing)
            for pid, t in self.tiles.items():
                c = self.cells.get(pid); on = pid in docked
                if pid in vis and not on: t.seen_t = now
                want = pid in vis and not on
                if want and not t.playing and n < WALL_LIVE and not t.ended: t.play(); n += 1 if t.playing else 0
                elif t.playing and (on or (not want and now - t.seen_t > 3.0)): t.pause(); n -= 1     # máy đang mở bên phải: thôi phát ngay
                if c is not None: self._cover(c, t, on)
        for pid, t in self.tiles.items():
            f = t.take()
            c = self.cells.get(pid)
            if f is None or c is None: continue
            try:
                if c["img"] is None:
                    c["img"] = self.tk.PhotoImage(master=self.app.root); c["scr"].configure(image=c["img"])
                data, fmt = rgb_image_data(f[0], f[1], f[2], self.ppm)
                c["img"].configure(data=data, format=fmt)
                if not c["shown"]:
                    c["scr"].place(relx=.5, rely=.5, anchor="center"); c["scr"].tkraise(); c["dot"].tkraise(); c["shown"] = True
                    try: c["cover"].place_forget()
                    except Exception: pass
            except Exception as e:
                log("wall img:", e)
                if self.ppm: self.ppm = False                     # PPM hỏng trên máy này → chuyển sang PNG
        self.win.after(110, self._tick)

    def _cover(self, c, t, docked):
        """Ô chưa có hình (đang nối / dừng / lỗi / đang mở bên phải) → hiện lớp che với dòng trạng thái."""
        msg = L("▶ Đang mở ở ô bên phải", "▶ Open in the right panel") if docked else (t.ended or t.err)
        if docked or not t.playing:
            if c["shown"]:
                c["shown"] = False
                try: c["scr"].place_forget(); c["cover"].place(x=0, y=0, relwidth=1, relheight=1); c["cover"].tkraise(); c["dot"].tkraise()
                except Exception: pass
        try:
            tw = c.get("bw") or self.lay.get(c.get("kind") or "phone", (0, 0))[1]
            c["s2"].config(text=msg if msg else L("Bấm để điều khiển", "Click to control") if not t.playing else L("Đang lấy hình…", "Loading…"),
                           wraplength=max(80, tw - 24))
        except Exception: pass

    def open(self, p):
        if phone_live(self.app, p): self.app.open_machine(str(p.get("id")))
        elif p.get("status") == "expired" and not p.get("is_free") and not p.get("shared"): self.app.open_renew(p)

    def open_pc(self, x):
        """22.11c · bấm ô VPS GPU: đang chạy → mở điều khiển (ô bên phải) · hết hạn còn giữ máy → Gia hạn."""
        pid = str((x.get("pc") or {}).get("id") or "")
        if not pid: return
        if pc_live(self.app, x) and hasattr(self.app, "open_pc"): self.app.open_pc(pid)
        elif vps_state(x)[0] == "exp" and x.get("rental") is not None: VpsRenewDlg(self.app, x)

    def close(self):
        for t in self.tiles.values(): t.pause()
        super().close()


# ================================================================ ▶ Ô MÁY BÊN PHẢI (17/11d · Windows) — 17/11e: MỞ NHIỀU MÁY CÙNG LÚC
#   Bấm "Điều khiển" → màn hình máy hiện NGAY TRONG cửa sổ app, cạnh danh sách (không bật cửa sổ mới).
#   Cửa sổ máy vẫn là tiến trình riêng (pygame — mượt, lỗi không kéo app sập) nhưng được gắn vào ô bên phải (SetParent).
#   Hai bên nói chuyện qua file nhỏ trong %APPDATA%\CloudBluePC\ipc\<mã app>\ (m-*.json: máy → app · to-<mã>-*.json: app → máy).
#   Không gắn được (máy không phải Windows, khách tắt trong 🎨 Giao diện, lỗi) → máy mở cửa sổ riêng như cũ.

def ipc_put(d, name, obj):
    try:
        os.makedirs(d, exist_ok=True); p = os.path.join(d, name); t = p + ".tmp"
        with open(t, "w", encoding="utf-8") as f: json.dump(obj, f)
        os.replace(t, p); return True
    except Exception as e:
        log("ipc:", e); return False


def ipc_take(d, prefix):
    """Đọc + xoá các tin bắt đầu bằng prefix (theo thứ tự gửi)."""
    out = []
    try: names = sorted(n for n in os.listdir(d) if n.startswith(prefix) and n.endswith(".json"))
    except Exception: return out
    for n in names:
        p = os.path.join(d, n)
        try:
            with open(p, encoding="utf-8") as f: out.append(json.load(f))
        except Exception: pass
        try: os.remove(p)
        except Exception: pass
    return out


def ipc_name(prefix): return f"{prefix}{time.time_ns()}-{os.getpid()}-{secrets.token_hex(2)}.json"


class W32:
    """Vài hàm user32 của Windows để gắn / tách cửa sổ máy. Máy không phải Windows → ok = False (app mở cửa sổ riêng như cũ)."""
    GWL_STYLE, GWL_EXSTYLE, GW_CHILD, WM_CLOSE, SW_HIDE, SW_SHOW = -16, -20, 5, 0x0010, 0, 5
    WS_CHILD, WS_POPUP, WS_CLIPSIBLINGS, WS_CLIPCHILDREN = 0x40000000, 0x80000000, 0x04000000, 0x02000000
    WS_CAPTION, WS_THICKFRAME, WS_SYSMENU, WS_MINIMIZEBOX, WS_MAXIMIZEBOX = 0x00C00000, 0x00040000, 0x00080000, 0x00020000, 0x00010000
    WS_OVERLAPPEDWINDOW = 0x00CF0000
    WS_EX_APPWINDOW, WS_EX_WINDOWEDGE, WS_EX_CLIENTEDGE, WS_EX_DLGMODALFRAME = 0x40000, 0x100, 0x200, 0x1
    SWP_NOZORDER, SWP_NOACTIVATE, SWP_FRAMECHANGED, SWP_SHOWWINDOW = 0x4, 0x10, 0x20, 0x40

    def __init__(self):
        self.ok = False
        if os.name != "nt": return
        try:
            import ctypes
            from ctypes import wintypes as WT
            u = ctypes.WinDLL("user32", use_last_error=True); H = WT.HWND
            def fn(name, res, *args):
                f = getattr(u, name); f.restype = res; f.argtypes = list(args); return f
            self._IsWindow = fn("IsWindow", WT.BOOL, H)
            self._GetWindow = fn("GetWindow", H, H, WT.UINT)
            self._GetParent = fn("GetParent", H, H)
            self._SetParent = fn("SetParent", H, H, H)
            self._GetClientRect = fn("GetClientRect", WT.BOOL, H, ctypes.POINTER(WT.RECT))
            self._SetWindowPos = fn("SetWindowPos", WT.BOOL, H, H, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, WT.UINT)
            self._ShowWindow = fn("ShowWindow", WT.BOOL, H, ctypes.c_int)
            self._PostMessageW = fn("PostMessageW", WT.BOOL, H, WT.UINT, WT.WPARAM, WT.LPARAM)
            self._SetFocus = fn("SetFocus", H, H)
            self._FindWindowW = fn("FindWindowW", H, WT.LPCWSTR, WT.LPCWSTR)
            gl = getattr(u, "GetWindowLongPtrW", None) or u.GetWindowLongW
            sl = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
            gl.restype = ctypes.c_ssize_t; gl.argtypes = [H, ctypes.c_int]
            sl.restype = ctypes.c_ssize_t; sl.argtypes = [H, ctypes.c_int, ctypes.c_ssize_t]
            self._GetLong, self._SetLong, self._RECT, self._ref = gl, sl, WT.RECT, ctypes.byref
            self.ok = True
        except Exception as e: log("w32:", e)

    @staticmethod
    def _h(x): return int(x or 0)
    def is_window(self, hw): return bool(hw) and bool(self._IsWindow(int(hw)))
    def child(self, hw): return self._h(self._GetWindow(int(hw), self.GW_CHILD)) if hw else 0
    def parent(self, hw): return self._h(self._GetParent(int(hw))) if hw else 0
    def find(self, title): return self._h(self._FindWindowW(None, str(title)))
    def show(self, hw, on=True): self._ShowWindow(int(hw), self.SW_SHOW if on else self.SW_HIDE)
    def close(self, hw): return bool(self._PostMessageW(int(hw), self.WM_CLOSE, 0, 0))
    def focus(self, hw): self._SetFocus(int(hw))

    def client(self, hw):
        r = self._RECT()
        if not self._GetClientRect(int(hw), self._ref(r)): return (0, 0)
        return (r.right - r.left, r.bottom - r.top)

    def move(self, hw, x, y, w, h, show=False):
        return bool(self._SetWindowPos(int(hw), None, int(x), int(y), max(1, int(w)), max(1, int(h)),
                                       self.SWP_NOZORDER | self.SWP_NOACTIVATE | (self.SWP_SHOWWINDOW if show else 0)))

    def to_child(self, hw, parent):
        """Biến cửa sổ máy thành ô con của khung trong app (bỏ viền / thanh tiêu đề) rồi phủ kín khung."""
        hw, parent = int(hw), int(parent)
        st0 = self._GetLong(hw, self.GWL_STYLE); ex0 = self._GetLong(hw, self.GWL_EXSTYLE)
        st = (st0 & ~(self.WS_POPUP | self.WS_CAPTION | self.WS_THICKFRAME | self.WS_SYSMENU | self.WS_MINIMIZEBOX | self.WS_MAXIMIZEBOX)) \
             | self.WS_CHILD | self.WS_CLIPSIBLINGS | self.WS_CLIPCHILDREN
        self._SetLong(hw, self.GWL_STYLE, st)
        self._SetLong(hw, self.GWL_EXSTYLE, ex0 & ~(self.WS_EX_APPWINDOW | self.WS_EX_WINDOWEDGE | self.WS_EX_CLIENTEDGE | self.WS_EX_DLGMODALFRAME))
        self._SetParent(hw, parent)
        if self.parent(hw) != parent:                     # Windows không cho → trả lại như cũ
            self._SetLong(hw, self.GWL_STYLE, st0); self._SetLong(hw, self.GWL_EXSTYLE, ex0); return False
        w, h = self.client(parent)
        self._SetWindowPos(hw, None, 0, 0, max(1, w), max(1, h), self.SWP_NOZORDER | self.SWP_FRAMECHANGED | self.SWP_SHOWWINDOW)
        return True

    def to_top(self, hw, x, y, w, h, show=True):
        """Tách ra thành cửa sổ riêng bình thường (có thanh tiêu đề, kéo to nhỏ được) ở vị trí x, y."""
        hw = int(hw)
        self._SetParent(hw, None)
        st = (self._GetLong(hw, self.GWL_STYLE) & ~self.WS_CHILD) | self.WS_OVERLAPPEDWINDOW | self.WS_CLIPCHILDREN
        self._SetLong(hw, self.GWL_STYLE, st)
        self._SetLong(hw, self.GWL_EXSTYLE, self._GetLong(hw, self.GWL_EXSTYLE) | self.WS_EX_APPWINDOW)
        self._SetWindowPos(hw, None, int(x), int(y), max(160, int(w)), max(160, int(h)),
                           self.SWP_NOZORDER | self.SWP_FRAMECHANGED | (self.SWP_SHOWWINDOW if show else 0))


class DockGuest:
    """Phía CỬA SỔ MÁY: tự gắn vào ô bên phải của app · theo cỡ ô · nhận lệnh (tách ra / đóng / nhận bàn phím) · báo app (Công cụ, toàn màn, trạng thái)."""

    def __init__(self, parent, ipc, tok, api=None):
        self.parent = int(parent or 0); self.ipc = ipc or ""; self.tok = tok or ""; self.api = api or W32()
        self.hwnd = 0; self.on = False; self.size = None

    def attach(self, title, tries=40):
        a = self.api
        if not (a.ok and self.parent and self.ipc and a.is_window(self.parent)): return False
        for _ in range(tries):
            self.hwnd = a.find(title)
            if self.hwnd: break
            time.sleep(0.05)
        if not self.hwnd or not a.to_child(self.hwnd, self.parent): return False
        self.on = True; self.size = a.client(self.parent)
        self.send("hello", hwnd=self.hwnd); return True

    def sync(self):
        """Gọi vài lần mỗi giây. Trả danh sách lệnh: {"cmd": "gone"} (app đã đóng) · "left" (bị tách ra) · lệnh của app (undock / close / focus)."""
        if not self.on: return []
        a = self.api
        if not a.is_window(self.parent): self.on = False; return [{"cmd": "gone"}]
        if a.parent(self.hwnd) != self.parent: self.on = False; return [{"cmd": "left"}]
        sz = a.client(self.parent)
        if sz != self.size and sz[0] > 0 and sz[1] > 0:
            self.size = sz; a.move(self.hwnd, 0, 0, sz[0], sz[1])
        return ipc_take(self.ipc, f"to-{self.tok}-")

    def detach(self, x, y, w, h):
        if not self.on: return
        try: self.api.to_top(self.hwnd, x, y, w, h)
        except Exception as e: log("dock detach:", e)
        self.on = False; self.send("undocked")

    def focus(self):
        if self.on and self.hwnd:
            try: self.api.focus(self.hwnd)
            except Exception: pass

    def send(self, cmd, **kw):
        if self.ipc: ipc_put(self.ipc, ipc_name("m-"), dict(kw, cmd=cmd, tok=self.tok))


class _DockSess:
    """1 máy đang mở trong ô bên phải: khung của ô (thanh tên + màn máy) + cửa sổ máy (tiến trình riêng) gắn vào khung đó."""
    def __init__(self, pid, name, tok):
        self.pid, self.name, self.tok = pid, name, tok
        self.tile = self.head = self.hold = self.host = None
        self.dot = self.name_l = self.st_l = self.b_pop = self.b_close = None
        self.hwnd = 0; self.proc = None; self.child = 0; self.t0 = time.time(); self.pc = False
        self.ok = False; self.gone = False; self.kill_at = 0.0; self.undock_at = 0.0; self.rect = None
        self.ar = 9 / 16                                   # tỉ lệ rộng / cao của hình máy (máy xoay ngang, game → 16 / 9)
        self.st0 = ""; self.stats = None                   # 12/12a (#108): trạng thái nối · số liệu 1 giây (FPS · Mbps · trễ mạng)
        self.row2 = self.inf_l = self.exp_l = None          #   dòng thông tin dưới thanh tên (giao diện mới): chữ số liệu · nhãn hết hạn

    def alive(self):
        try: return self.proc is not None and self.proc.poll() is None
        except Exception: return False


def viewer_args(pid, *more):
    return ([sys.executable, "--view", str(pid)] if FROZEN else [sys.executable, os.path.abspath(__file__), "--view", str(pid)]) + [str(x) for x in more]


def launch_viewer(args):
    kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {}       # DETACHED_PROCESS | NEW_PROCESS_GROUP
    return subprocess.Popen(args, close_fds=True, **kw)


DOCK_MAX = 9                                               # 17/11e: mở tối đa chừng này máy cùng lúc trong cửa sổ app


class DockPanel:
    """▶ Ô MÁY bên phải cửa sổ app (phía APP) — 17/11e: MỞ NHIỀU MÁY CÙNG LÚC. Bấm "Điều khiển" máy nào → máy đó thêm 1 ô (máy
       đang mở giữ nguyên); nhiều ô tự chia lưới sao cho màn máy to nhất. Mỗi ô: ● tên · tình trạng · ⧉ cửa sổ riêng · ✕ đóng.
       Bấm vào máy nào thì bàn phím gõ vào máy đó (ô có viền xanh). Đóng ô: máy vẫn chạy trên máy chủ."""
    POLL = 250

    def __init__(self, app, api=None, launch=None):
        self.app = app; self.api = api or W32(); self.launch = launch or launch_viewer
        self.sess = []; self.old = []; self.act = None; self.full = None; self.list_off = False
        self.grown = None; self.job = None; self.drawer = None   # 12/12a (#108): 🧰 Ngăn kéo Công cụ (giao diện mới)
        self.sync = False                                 # 18/11b: 🔗 đồng bộ thao tác giữa các máy đang mở
        self.ipc = os.path.join(DATA, "ipc", str(os.getpid()))
        try:                                              # dọn thư mục tin của các lần mở app trước (quá 12 giờ)
            import shutil
            base = os.path.dirname(self.ipc)
            for n in os.listdir(base):
                q = os.path.join(base, n)
                if n != str(os.getpid()) and time.time() - os.path.getmtime(q) > 43200: shutil.rmtree(q, ignore_errors=True)
        except Exception: pass
        tk = app.tk; f_s = getattr(app, "f_s", (FONT, 9)); bf = (FONT, 9, "bold")
        self.frame = tk.Frame(app.shell, bg=BG)                                       # chưa hiện tới khi mở máy
        self.bar = tk.Frame(self.frame, bg=BG)                                        # thanh chung — chỉ hiện khi mở ≥ 2 máy
        self.b_all = app.btn(self.bar, L("✕  Đóng tất cả", "✕  Close all"), self.close_all, "ghost", padx=11, pady=4, font=bf)
        self.b_all.pack(side="right")
        self.b_list = app.btn(self.bar, L("«  Thu danh sách", "«  Hide list"), self.toggle_list, "ghost", padx=11, pady=4, font=bf)
        self.b_list.pack(side="right", padx=(0, 6))
        self.b_sync = app.btn(self.bar, L("🔗  Đồng bộ: tắt", "🔗  Sync: off"), self.toggle_sync, "ghost", padx=11, pady=4, font=bf)
        self.b_sync.pack(side="right", padx=(0, 6))
        self.cnt_l = tk.Label(self.bar, text="", font=(FONT, 12, "bold"), fg=TXT, bg=BG, anchor="w"); self.cnt_l.pack(side="left")
        self.tip_l = tk.Label(self.bar, text=L("bấm vào máy nào thì gõ phím vào máy đó", "keys go to the phone you click"),
                              font=f_s, fg=DIM, bg=BG, anchor="w")
        self.tip_l.pack(side="left", fill="x", expand=True, padx=(10, 8))
        self.area = tk.Frame(self.frame, bg=BG)                                       # các ô máy đặt bằng place() — tự chia lưới
        self.area.pack(side="top", fill="both", expand=True, padx=(2, 14), pady=(12, 14))
        self.area.bind("<Configure>", lambda e: self._place(), add="+")

    # ---------- trạng thái ----------
    def usable(self):
        return bool(self.api.ok) and prefs().get("dock", True) is not False and not getattr(self.app, "tools_only", False)

    def live(self): return [s for s in self.sess if not s.gone]

    def pids(self): return [s.pid for s in self.live()]

    def pid(self):
        """Máy đang được chọn (bàn phím gõ vào) — không có thì máy mở sau cùng."""
        lv = self.live()
        s = self.act if self.act in lv else (lv[-1] if lv else None)
        return s.pid if s is not None else None

    @property
    def cur(self):                                        # tương thích 17/11d (1 máy): máy đang được chọn
        lv = self.live()
        return self.act if self.act in lv else (lv[-1] if lv else None)

    def _row(self, pid):
        r = next((r for r in (getattr(self.app, "rows_last", None) or []) if str(r.get("id")) == str(pid)), None)
        if r is None:                                     # 21.11k: máy PC (VPS GPU) — tên lấy từ danh sách VPS
            for x in ((getattr(self.app, "vps_last", None) or {}).get("items") or []):
                pc = (x or {}).get("pc") or {} if isinstance(x, dict) else {}
                if str(pc.get("id") or "") == str(pid): return {"id": pid, "name": pc.get("name") or "VPS GPU"}
        return r

    def _status(self, s, text, col=None):
        try: s.st_l.config(text=text); s.dot.config(fg=col or DIM)
        except Exception: pass

    # ---------- mở / đóng ----------
    def open(self, pid, pc=False):
        pid = str(pid)
        s = next((x for x in self.live() if x.pid == pid), None)
        if s is not None:
            if s.alive(): self.focus(s); return True
            self._lost(s)                                  # cửa sổ máy cũ đã thoát mà chưa kịp dọn → mở lại
        if len(self.live()) >= DOCK_MAX:
            try:
                import tkinter.messagebox as mb
                mb.showinfo(L("Mở nhiều máy", "Many phones"),
                                    L(f"Đang mở {DOCK_MAX} máy cùng lúc — tối đa {DOCK_MAX}. Đóng bớt 1 máy (nút ✕ trên ô máy) rồi mở máy này.",
                                      f"{DOCK_MAX} phones are open — that's the limit. Close one (✕ on its panel) first."))
            except Exception: pass
            return True
        p = self._row(pid) or {}
        s = _DockSess(pid, p.get("name") or L("Máy", "Phone"), secrets.token_hex(5))
        s.pc = bool(pc)
        if s.pc: s.ar = 16 / 9                               # 21.11k: máy PC — màn ngang
        self._mk_tile(s)
        self.sess.append(s)
        self._show(True); self._relabel(); self._grow()
        try: self.app.root.update_idletasks()
        except Exception: pass
        self._place()
        try:
            os.makedirs(self.ipc, exist_ok=True)
            s.proc = self.launch(viewer_args(pid, "--dock", s.hwnd, "--ipc", self.ipc, "--tok", s.tok, *(["--pc"] if s.pc else [])))
        except Exception as e:
            log("dock: mở máy lỗi:", e)
            self.sess.remove(s); s.gone = True
            try: s.tile.destroy()
            except Exception: pass
            if not self.live(): self._show(False)
            else: self._relabel(); self._place()
            return False
        self._activate(s)
        self._open_push()
        self._kick(); self.app._dock_changed()
        return True

    def _mk_tile(self, s):
        a = self.app; tk = a.tk; px = getattr(tk, "px", lambda n: n); f_s = getattr(a, "f_s", (FONT, 9)); bf = (FONT, 9, "bold")
        t = tk.Frame(self.area, bg=BG)
        hd = tk.Frame(t, bg=BG); hd.pack(side="top", fill="x", pady=(0, 7))
        s.b_close = a.btn(hd, "✕", lambda s=s: self.close_one(s), "ghost", padx=9, pady=4, font=bf)
        s.b_close.pack(side="right")                                                 # nút xếp trước → ô hẹp thì tên máy bị cắt bớt, nút vẫn đủ
        s.b_pop = a.btn(hd, "⧉", lambda s=s: self.undock(s), "ghost", padx=9, pady=4, font=bf)
        s.b_pop.pack(side="right", padx=(0, 6))
        s.dot = tk.Label(hd, text="●", font=(FONT, 10, "bold"), fg=WARN, bg=BG); s.dot.pack(side="left")
        s.name_l = tk.Label(hd, text=s.name, font=(FONT, 11, "bold"), fg=TXT, bg=BG, anchor="w"); s.name_l.pack(side="left", padx=(6, 8))
        s.st_l = tk.Label(hd, text=L("Đang mở máy…", "Opening…"), font=f_s, fg=WARN, bg=BG, anchor="w"); s.st_l.pack(side="left", fill="x", expand=True)
        s.hold = tk.Frame(t, bg="#000000", highlightbackground=LINE, highlightthickness=1, radius=14)
        s.hold.pack(side="top", fill="both", expand=True)
        s.host = tk.Frame(s.hold, bg="#000000", highlightthickness=0)
        s.host.pack(fill="both", expand=True, padx=px(5), pady=px(5))
        s.host.bind("<Configure>", lambda e, s=s: self._fit_child(s), add="+")
        for w in (hd, s.dot, s.name_l, s.st_l, s.hold):
            w.bind("<Button-1>", lambda e, s=s: self.focus(s), add="+")              # bấm thanh tên / viền ô → chọn máy đó
        s.tile, s.head = t, hd
        s.hwnd = int(s.host.winfo_id())

    def _relabel(self):
        """1 máy: nút ghi đủ chữ như 17/11d · ≥ 2 máy: nút gọn + thanh chung (số máy, thu danh sách, đóng tất cả)."""
        self._vt_drawer_sync()
        lv = self.live(); one = len(lv) <= 1
        for s in lv:
            try:
                s.lbl_long = None; self._vt_lbl(s, one)
                s.name_l.config(font=(FONT, 12 if one else 11, "bold"))
                s.hold.config(highlightbackground=ACC if (s is self.act and not one) else LINE)
            except Exception: pass
        try:
            self.cnt_l.config(text=L(f"▦ {len(lv)} máy đang mở", f"▦ {len(lv)} phones open"))
            self.b_list.config(text=L("»  Hiện danh sách", "»  Show list") if self.list_off else L("«  Thu danh sách", "«  Hide list"))
            sy = self.sync and len(lv) >= 2
            self.b_sync.config(text=L("🔗  Đồng bộ: BẬT", "🔗  Sync: ON") if sy else L("🔗  Đồng bộ: tắt", "🔗  Sync: off"), fg=OK if sy else TXT,
                               state="normal" if len(lv) >= 2 else "disabled")
            self.tip_l.config(text=L("đang đồng bộ: thao tác ở 1 máy → mọi máy làm theo", "sync on: what you do on one phone happens on all") if sy
                              else L("bấm vào máy nào thì gõ phím vào máy đó", "keys go to the phone you click"), fg=OK if sy else DIM)
            if self.full is None and (len(lv) >= 2 or self.list_off):
                if not self.bar.winfo_manager(): self.bar.pack(side="top", fill="x", padx=self._padx(), pady=(12, 0), before=self.area)
                else: self.bar.pack_configure(padx=self._padx())
            elif self.bar.winfo_manager(): self.bar.pack_forget()
            if self.full is None: self.area.pack_configure(padx=self._padx())
        except Exception: log("dock bar:", traceback.format_exc())

    def _padx(self):
        """Lề trái / phải vùng máy: cạnh danh sách thì sát (2) · danh sách đã thu thì cách mép cửa sổ đều 2 bên."""
        return (14 if self.list_off else 2, 14 + self._vt_dpad())

    def _activate(self, s):
        """Ô đang được chọn (bàn phím gõ vào): viền xanh khi đang mở ≥ 2 máy."""
        if s is None or s.gone: return
        if self.act is not s:
            self.act = s; self._relabel()

    def _drop(self, s):
        """Bỏ ô của máy s khỏi lưới (không gửi lệnh gì cho cửa sổ máy)."""
        if s in self.sess: self.sess.remove(s)
        s.gone = True
        if self.full is s: self.set_full(None)
        if self.act is s:
            lv = self.live(); self.act = lv[-1] if lv else None
        try: s.tile.place_forget()
        except Exception: pass
        if s not in self.old: self.old.append(s)
        if self.sync:                                     # 18/11b: nhóm đồng bộ bớt 1 máy → báo các máy còn lại · còn dưới 2 máy → tắt
            if len(self.live()) < 2: self.set_sync(False)
            else: self._sync_push()
        self._open_push()

    def _after(self):
        """Sau khi bớt ô: chia lại lưới · hết máy → thu ô, trả cỡ cửa sổ · báo danh sách máy / Xem tất cả."""
        if not self.live(): self._show(False)
        else: self._relabel(); self._place()
        self.app._dock_changed()

    def _lost(self, s):
        """Cửa sổ máy đã thoát / tự mở cửa sổ riêng → bỏ ô."""
        self._drop(s); self._kick(); self._after()

    def _retire(self, s, how):
        """Thôi gắn máy s: 'close' = đóng máy (cửa sổ máy tự thoát) · 'undock' = tách ra cửa sổ riêng."""
        if how == "undock" and s.child:
            try:
                h = s.hold
                s.rect = (h.winfo_rootx(), h.winfo_rooty(), max(320, h.winfo_width()), max(480, h.winfo_height()))
            except Exception: s.rect = (80, 60, 480, 860)
            ipc_put(self.ipc, ipc_name(f"to-{s.tok}-"), {"cmd": "undock", "x": s.rect[0], "y": s.rect[1], "w": s.rect[2], "h": s.rect[3]})
            s.undock_at = time.time() + 3.0               # cửa sổ máy bản cũ không nghe lệnh → 3 giây sau app tự tách
        else:
            ipc_put(self.ipc, ipc_name(f"to-{s.tok}-"), {"cmd": "close"})
            if s.child and self.api.is_window(s.child):
                try: self.api.close(s.child)
                except Exception: pass
            s.kill_at = time.time() + 4.0
        self._drop(s); self._kick()

    def close_one(self, s):
        if s is None or s.gone: return
        self._retire(s, "close"); self._after()

    def close_all(self):
        for s in list(self.live()): self._retire(s, "close")
        self._after()

    def close(self):                                       # tương thích 17/11d (đăng xuất…): đóng hết
        self.close_all()

    def undock(self, s=None):
        s = s or self.cur
        if s is None or s.gone: return
        if not s.child: return self.close_one(s)
        self._retire(s, "undock"); self._after()

    def focus(self, s=None):
        s = s or self.cur
        if s is None or s.gone: return
        self._activate(s)
        if s.child:
            ipc_put(self.ipc, ipc_name(f"to-{s.tok}-"), {"cmd": "focus"})
            try: self.api.focus(s.child)
            except Exception: pass

    # ---------- 🔗 đồng bộ thao tác (18/11b) ----------
    def toggle_sync(self):
        if self.sync: return self.set_sync(False)
        if len(self.live()) < 2: return
        if not prefs().get("sync_tip"):                    # lần đầu: nói rõ đồng bộ làm gì
            try:
                import tkinter.messagebox as mb
                if not mb.askyesno(L("🔗 Bật đồng bộ?", "🔗 Turn sync on?"),
                                   L("Mọi cú bấm chuột, phím và chữ bạn gõ / dán ở 1 máy sẽ được gửi y hệt sang TẤT CẢ máy đang mở trong app. "
                                     "Hợp nhất khi các máy cùng độ phân giải và đang ở cùng một màn hình (ví dụ cài cùng 1 app, chỉnh cùng 1 cài đặt).\n\n"
                                     "Nhớ TẮT đồng bộ trước khi đăng nhập mỗi máy một tài khoản khác nhau.",
                                     "Every click, key and text you type or paste on one phone is sent to ALL phones open in the app. "
                                     "Works best when the phones share a resolution and show the same screen.\n\n"
                                     "Turn sync OFF before signing in to a different account on each phone.")): return
                prefs({"sync_tip": 1})
            except Exception: log("sync ask:", traceback.format_exc())
        self.set_sync(True)

    def set_sync(self, on):
        on = bool(on) and len(self.live()) >= 2
        if on == self.sync: return
        self.sync = on; self._sync_push(); self._relabel()

    def _sync_push(self):
        """Báo từng cửa sổ máy: đang 🔗 đồng bộ hay không + mã phiên của các máy bạn (để đọc thao tác của nhau qua bộ nhớ dùng chung)."""
        lv = self.live(); on = bool(self.sync) and len(lv) >= 2
        for s in lv:
            ipc_put(self.ipc, ipc_name(f"to-{s.tok}-"), {"cmd": "sync", "on": on, "peers": [x.tok for x in lv if x is not s] if on else []})

    def _open_push(self):
        """Báo từng cửa sổ máy danh sách pid đang mở trong các ô dock để dải vuốt bỏ các máy đang mở ở ô khác."""
        lv = self.live(); pids = [x.pid for x in lv]
        for s in lv:
            ipc_put(self.ipc, ipc_name(f"to-{s.tok}-"), {"cmd": "open", "pids": pids})

    def toggle_list(self):
        self.set_list(self.list_off)

    def set_list(self, show):
        """« Thu danh sách: cả cửa sổ app dành cho các máy · » Hiện danh sách: cột danh sách máy trở lại bên trái."""
        a = self.app; show = bool(show)
        if show == (not self.list_off): return
        self.list_off = not show
        try:
            if self.frame.winfo_manager() and self.full is None:
                if show:
                    a.stage.configure(width=self.stage_w()); a.stage.pack(side="left", fill="y", expand=False, before=self.frame)
                else: a.stage.pack_forget()
        except Exception: log("dock list:", traceback.format_exc())
        self._relabel(); self._place()

    def shutdown(self):
        """App sắp đóng / mở lại: tách mọi cửa sổ máy ra khỏi app TRƯỚC (đóng cửa sổ cha mà còn ô con của tiến trình khác dễ làm cửa sổ máy lỗi), rồi đóng."""
        allv = list(self.sess) + [o for o in self.old if o not in self.sess]
        for s in allv:
            ipc_put(self.ipc, ipc_name(f"to-{s.tok}-"), {"cmd": "close"})
            ch = s.child or (self.api.child(s.hwnd) if self.api.ok else 0)
            if ch and self.api.is_window(ch):
                try:
                    self.api.show(ch, False); self.api.to_top(ch, -32000, -32000, 400, 400, show=False); self.api.close(ch)
                except Exception as e: log("dock shutdown:", e)
        for s in allv:
            try:
                if s.alive(): s.proc.wait(timeout=1.5)
            except Exception:
                try: s.proc.terminate()
                except Exception: pass
        self.sess = []; self.old = []; self.act = None

    # ---------- bố cục ----------
    def _show(self, on):
        a = self.app; root = a.root
        try:
            if on:
                if self.frame.winfo_manager(): return
                a.stage.configure(width=self.stage_w()); a.stage.pack_configure(side="left", fill="y", expand=False)
                self.frame.pack(side="left", fill="both", expand=True)
            else:
                if self.full is not None: self.set_full(None)
                if self.list_off:
                    self.list_off = False
                    try: a.stage.pack(side="left", fill="both", expand=True, before=self.frame if self.frame.winfo_manager() else None)
                    except Exception: a.stage.pack(side="left", fill="both", expand=True)
                if not self.frame.winfo_manager(): return
                self.frame.pack_forget(); a.stage.pack_configure(side="left", fill="both", expand=True)
                g, self.grown = self.grown, None
                if g and root.state() == "normal" and abs(root.winfo_width() - g[2]) <= 2:      # app tự nới cửa sổ lúc mở máy → trả lại cỡ cũ
                    root.geometry(f"{g[0]}x{root.winfo_height()}+{g[1]}+{root.winfo_y()}")
        except Exception: log("dock show:", traceback.format_exc())

    def _bar_px(self): return BAR_MIN if prefs().get("bar_hidden") else BAR      # thanh công cụ bên phải của cửa sổ máy (điểm ảnh thật)

    def _need_w(self, rh):
        """Bề ngang cần cho các ô máy đặt cạnh nhau, cao gần hết cửa sổ (màn dọc 9:16, máy xoay ngang thì theo hình)."""
        dp = getattr(self.app.tk, "dp", 1.0); lv = self.live()
        ph = max(200, rh - int((118 if len(lv) >= 2 else 84) * dp))                  # trừ thanh chung + thanh tên + lề
        return int(sum(ph * s.ar + self._bar_px() + 12 * dp for s in lv) + 10 * dp * max(0, len(lv) - 1) + 16 * dp)

    def _grow(self):
        """Mở thêm máy mà cửa sổ app hẹp → nới cửa sổ (tối đa bằng màn hình). Cửa sổ đang phóng to / toàn màn → để nguyên."""
        a = self.app; root = a.root
        try:
            if root.state() != "normal" or self.full is not None: return
            rw, rh = max(root.winfo_width(), 300), max(root.winfo_height(), 300)
            need = (0 if self.list_off else self.stage_w(rw, cap=False)) + self._need_w(rh) + self._vt_dpad()
            if rw >= need: return
            scr = root.winfo_screenwidth(); nw = min(scr - 16, need)
            if nw <= rw + 2: return
            x, y = root.winfo_x(), root.winfo_y(); nx = max(0, min(x, scr - nw - 8))
            self.grown = (rw, x, nw) if self.grown is None else (self.grown[0], self.grown[1], nw)
            root.geometry(f"{nw}x{rh}+{nx}+{y}")
            if not self.list_off: a.stage.configure(width=self.stage_w(nw))
        except Exception: log("dock grow:", traceback.format_exc())

    def stage_w(self, rw=None, cap=True):
        """Bề ngang cột trái khi đang gắn máy: đủ cho danh sách máy; đang mở trang rộng (Công cụ, Thuê máy…) thì rộng theo trang,
           nhưng luôn chừa ≥ 340 điểm cho màn máy."""
        a = self.app; dp = getattr(a.tk, "dp", 1.0)
        try: rw = rw or max(a.root.winfo_width(), 300)
        except Exception: rw = rw or 1000
        top = next((p for p in reversed(getattr(a, "pages", [])) if p.alive), None)
        want = max(int(min(max(540 * dp, rw * 0.36), 640 * dp)), min(getattr(top, "pw_px", 0), int(700 * dp)))
        vt = getattr(a, "vt", None)
        if top is None and vt is not None and vt.alive(): want = vt.col_px()      # 12/12a (#108): giao diện mới — chỉ cột Thẻ ví + chồng thẻ, màn máy rộng nhất có thể
        return int(max(300, min(want, rw - 340 * dp))) if cap else int(want)

    def relayout(self):
        """Gọi khi mở / đóng trang: chỉnh lại bề ngang cột trái (nếu đang gắn máy). Danh sách đang thu mà có trang mới mở → hiện lại."""
        try:
            if not self.frame.winfo_manager() or self.full is not None: return
            if self.list_off and any(p.alive for p in getattr(self.app, "pages", [])): self.set_list(True)
            if not self.list_off:
                w = self.stage_w()
                if int(self.app.stage.cget("width")) != w: self.app.stage.configure(width=w)
        except Exception: pass

    def _grid(self, n, W, H, ars):
        """(cột, hàng, rộng ô, cao ô): thử mọi số cột, chọn cách làm TỔNG diện tích màn máy hiện ra lớn nhất."""
        dp = getattr(self.app.tk, "dp", 1.0); gap = int(10 * dp); head = int(38 * dp); pad = int(12 * dp); bar = self._bar_px()
        best = None
        for c in range(1, n + 1):
            r = -(-n // c)
            tw = (W - gap * (c - 1)) / c; th = (H - gap * (r - 1)) / r
            vw, vh = tw - pad - bar, th - head - pad
            if vw < 40 or vh < 40: continue
            area = sum((vh * ar) * vh if vw / vh > ar else vw * (vw / ar) for ar in ars)
            if best is None or area > best[0] * 1.0001: best = (area, c, r, tw, th)
        if best is None:
            c = max(1, min(n, int(W // max(1, 160 * dp)))); r = -(-n // c)
            return c, r, max(60, (W - gap * (c - 1)) / c), max(80, (H - gap * (r - 1)) / r)
        return best[1:]

    def _place(self):
        """Đặt các ô máy: 1 máy phủ kín · nhiều máy chia lưới (hàng cuối thiếu ô thì nằm giữa) · toàn màn → chỉ máy đó."""
        lv = self.live()
        try: W, H = self.area.winfo_width(), self.area.winfo_height()
        except Exception: return
        if W <= 1 or H <= 1 or not lv: return
        try:
            if self.full is not None and self.full in lv:
                for s in lv:
                    if s is self.full: s.tile.place(x=0, y=0, width=W, height=H)
                    else: s.tile.place_forget()
                return
            dp = getattr(self.app.tk, "dp", 1.0); gap = int(10 * dp)
            c, r, tw, th = self._grid(len(lv), W, H, [s.ar for s in lv])
            for i, s in enumerate(lv):
                row, col = divmod(i, c)
                in_row = min(c, len(lv) - row * c)
                x0 = (W - (in_row * tw + gap * (in_row - 1))) / 2 if in_row < c else 0
                s.tile.place(x=int(x0 + col * (tw + gap)), y=int(row * (th + gap)), width=int(tw), height=int(th))
        except Exception: log("dock place:", traceback.format_exc())

    def set_full(self, s):
        """Toàn màn hình máy s (F11 / nút Toàn màn trong máy): cả cửa sổ app phủ màn hình, chỉ còn màn máy đó · s = None: thôi."""
        a = self.app; root = a.root
        if s is not None and (s.gone or s not in self.sess): s = None
        if s is self.full: return
        was, self.full = self.full, s
        try:
            if s is not None:
                if was is not None:
                    try: was.head.pack(side="top", fill="x", pady=(0, 7), before=was.hold)
                    except Exception: pass
                    ipc_put(self.ipc, ipc_name(f"to-{was.tok}-"), {"cmd": "full", "on": False})
                else:
                    if self.bar.winfo_manager(): self.bar.pack_forget()
                    if a.stage.winfo_manager(): a.stage.pack_forget()
                    self.area.pack_configure(padx=0, pady=0)
                    root.attributes("-fullscreen", True)
                s.head.pack_forget()
            else:
                root.attributes("-fullscreen", False)
                if was is not None:
                    try: was.head.pack(side="top", fill="x", pady=(0, 7), before=was.hold)
                    except Exception: pass
                    if not was.gone: ipc_put(self.ipc, ipc_name(f"to-{was.tok}-"), {"cmd": "full", "on": False})
                self.area.pack_configure(padx=self._padx(), pady=(12, 14))
                if not self.list_off: a.stage.pack(side="left", fill="y", expand=False, before=self.frame)
                self._relabel()
        except Exception: log("dock full:", traceback.format_exc())
        self._vt_drawer_sync()                             # 12/12a (#108): toàn màn hình → ẩn Ngăn kéo Công cụ · thôi → hiện lại
        self._place()

    def _fit_child(self, s):
        if s.child and not s.gone:
            try: self.api.move(s.child, 0, 0, s.host.winfo_width(), s.host.winfo_height())
            except Exception: pass

    # ---------- theo dõi ----------
    def _kick(self):
        if self.job is None:
            try: self.job = self.app.root.after(self.POLL, self._poll)
            except Exception: self.job = None

    def _poll(self):
        self.job = None
        try:
            for m in ipc_take(self.ipc, "m-"): self._msg(m)
            now = time.time()
            for s in list(self.live()):
                if not s.alive(): self._lost(s); continue
                ch = self.api.child(s.hwnd)
                if ch and ch != s.child:
                    s.child = ch; s.ok = True; self._fit_child(s)
                    if s.st_l.cget("text") == L("Đang mở máy…", "Opening…"): self._status(s, L("Đang kết nối…", "Connecting…"), WARN)
                elif not ch and not s.ok and now - s.t0 > 25:              # 25 giây không gắn được → máy đã mở cửa sổ riêng
                    self._lost(s)
            for o in list(self.old):
                ch = self.api.child(o.hwnd) if self.api.ok else 0
                if o.undock_at and now >= o.undock_at and ch and o.alive():     # máy chưa tự tách → app tách hộ
                    o.undock_at = 0.0
                    try: self.api.to_top(ch, *(o.rect or (80, 60, 480, 860)))
                    except Exception as e: log("dock undock:", e)
                    ch = self.api.child(o.hwnd)
                if o.kill_at and now >= o.kill_at and o.alive():
                    o.kill_at = 0.0
                    try: o.proc.terminate()
                    except Exception: pass
                if not o.alive() or not ch:
                    if not o.alive() or (o.undock_at == 0.0 and not o.kill_at):
                        self.old.remove(o)
                        try: o.tile.destroy()
                        except Exception: pass
        except Exception: log("dock poll:", traceback.format_exc())
        if self.live() or self.old: self._kick()

    def _msg(self, m):
        tok = str(m.get("tok") or ""); k = m.get("cmd")
        s = next((x for x in list(self.sess) + self.old if x.tok == tok), None)
        if s is None: return
        on = s in self.sess and not s.gone
        if k == "hello":
            try: s.child = int(m.get("hwnd") or 0) or s.child
            except (TypeError, ValueError): pass
            s.ok = True; self._fit_child(s)
            if on: self._open_push()
            if self.sync and on: self._sync_push()             # 18/11b: đang đồng bộ mà mở thêm máy → máy mới vào nhóm
        elif k == "undocked" and on:                                       # máy không gắn được / tự tách → cửa sổ riêng
            s.undock_at = 0.0; self._lost(s)
        elif k == "undocked": s.undock_at = 0.0
        elif not on: return
        elif k == "state":
            st = str(m.get("st") or "")
            col = OK if st == "connected" else BAD if st in ("error", "kicked") else WARN
            txt = L("Đang chạy", "Running") if st == "connected" else str(m.get("text") or "")[:60]
            self._status(s, txt, col)
            s.st0 = st; self._vt_head(s)
        elif k == "stats":                                                 # 12/12a (#108): số liệu 1 giây / lần → thanh thông tin (KHÔNG đường đi / UDP)
            st = {"fps": num(m.get("fps")), "mbps": num(m.get("mbps")), "ping": num(m.get("ping")), "_t": time.time()}
            s.stats = st
            try:
                vs = getattr(self.app, "_vt_stats", None)
                if not isinstance(vs, dict): vs = self.app._vt_stats = {}
                vs[s.pid] = st
            except Exception: pass
            self._vt_head(s)
        elif k == "title" and m.get("name"):
            s.name = str(m["name"])[:40]
            try: s.name_l.config(text=s.name)
            except Exception: pass
        elif k == "pid":
            npid = str(m.get("pid") or "").strip()
            if npid:
                s.pid = npid
                if m.get("name"): s.name = str(m["name"])[:40]
                else:
                    r = self._row(npid)
                    if r and r.get("name"): s.name = str(r["name"])[:40]
                try: s.name_l.config(text=s.name)
                except Exception: pass
                self._open_push()
                if self.sync: self._sync_push()
                try: self.app._dock_changed()
                except Exception: pass
        elif k == "full":
            if m.get("on"): self.set_full(s)
            elif self.full is s: self.set_full(None)
        elif k == "act": self._activate(s)                                # khách bấm vào màn máy này → ô này được chọn
        elif k == "size":
            try: w, h = int(m.get("w") or 0), int(m.get("h") or 0)
            except (TypeError, ValueError): w = h = 0
            if w > 0 and h > 0 and abs(w / h - s.ar) > 0.05:                   # máy xoay ngang / dọc → chia lại lưới theo hình mới
                s.ar = w / h; self._place()
        elif k == "tools":
            d = getattr(self, "drawer", None)
            if d is not None and d.shown and not d.on: d.toggle(True); return      # 12/12a (#108): giao diện mới → mở Ngăn kéo Công cụ (đang mở thì vào trang Công cụ)
            p = self._row(m.get("pid") or s.pid)
            if p is not None: self.app.open_tools_page(p)

    # ---------- 🧰 giao diện mới (12/12a · #108): Ngăn kéo Công cụ · thanh thông tin trên ô máy ----------
    def send_tool(self, k, s=None):
        """Ngăn kéo Công cụ → cửa sổ máy đang chọn làm như bấm nút k trên thanh công cụ của nó (tin MỚI {"cmd": "tool", "t": "tool", "k": …})."""
        s = s or self.cur
        if s is None or s.gone or not k: return False
        ok = ipc_put(self.ipc, ipc_name(f"to-{s.tok}-"), {"cmd": "tool", "t": "tool", "k": str(k)})
        if ok and k != "macro": self.focus(s)                       # bàn phím về lại máy (macro mở hộp riêng của cửa sổ máy)
        return ok

    def _vt_dpad(self):
        d = getattr(self, "drawer", None)
        try: return d.pad() if d is not None and d.shown else 0
        except Exception: return 0

    def _vt_drawer_sync(self):
        """Ngăn kéo Công cụ chỉ có ở giao diện mới, khi đang mở máy và không toàn màn hình (giao diện cũ: y như trước)."""
        try:
            want = (not vt_classic()) and bool(self.frame.winfo_manager()) and self.full is None and bool(self.live())
            d = getattr(self, "drawer", None)
            if want and d is None: d = self.drawer = VtDrawer(self)
            if d is not None: d.show(want)
        except Exception: log("vt drawer:", traceback.format_exc())
        for s in self.live(): self._vt_head(s)                           # toàn màn hình → ẩn dòng thông tin của máy đó

    def _vt_head(self, s):
        """Thanh thông tin trên ô máy (giao diện mới) — dòng 2 dưới thanh tên: "Android 12 · 6 ms · 60 FPS" tô màu hạn (#111) ·
           bên phải "⏱ Hết hạn sau HH:MM:SS · Gia hạn" khi ≤ 48 giờ. Khách chỉ thấy khung/s và trễ mạng — KHÔNG đường đi / UDP (test_stats_khach)."""
        vt = getattr(self.app, "vt", None)
        if s is None or s.gone or vt is None or not vt.alive() or s.tile is None: return
        it = next((x for x in vt.items if x.get("pid") == s.pid), None)
        lvl = it["lvl"] if it else 0; col = BAD if lvl == 2 else WARN if lvl == 1 else None
        try:
            tk = self.app.tk
            if getattr(s, "row2", None) is None:
                s.row2 = tk.Frame(s.tile, bg=BG)
                s.inf_l = tk.Label(s.row2, text="", font=(FONT, 9), fg=DIM, bg=BG, anchor="w"); s.inf_l.pack(side="left", fill="x", expand=True)
                s.exp_l = tk.Label(s.row2, text="", font=(FONT, 9, "bold"), fg=BAD, bg=BG, cursor="hand2")
                s.exp_l.bind("<Button-1>", lambda e, s=s: self._vt_renew(s))
                for w in (s.row2, s.inf_l): w.bind("<Button-1>", lambda e, s=s: self.focus(s), add="+")
            con = s.st0 == "connected"
            if con:                                                        # nối rồi: chữ trạng thái ở dòng 2 (thanh tên chỉ còn tên + nút)
                t = vt_info_txt(it, s.stats if isinstance(s.stats, dict) and time.time() - s.stats.get("_t", 0) < 4 else None)
                if s.inf_l.cget("text") != t or str(s.inf_l.cget("fg")) != (col or DIM): s.inf_l.config(text=t, fg=col or DIM)
                if s.st_l.winfo_manager(): s.st_l.pack_forget()
            else:
                if s.inf_l.cget("text"): s.inf_l.config(text="")
                if not s.st_l.winfo_manager(): s.st_l.pack(side="left", fill="x", expand=True)
                s.st_l.config(fg=BAD if s.st0 in ("error", "kicked") else WARN)
            px = getattr(tk, "px", lambda n: int(n)); w = s.tile.winfo_width()
            self._vt_lbl(s, len(self.live()) <= 1)
            ex = bool(lvl and it and it["acts"].get("renew"))
            if ex:
                left = it["left"] if it["left"] is not None else 0
                t = (L("⏱ Hết hạn sau ", "⏱ Expires in ") + vt_hms(left) if left > 0 else L("⏱ Đã hết hạn", "⏱ Expired")) + L(" · Gia hạn", " · Renew")
                if left > 0 and w > 1 and vt_text_w(s.exp_l, t) > w - px(8): t = "⏱ " + vt_hms(left) + L(" · Gia hạn", " · Renew")   # ô rất hẹp: bỏ chữ "Hết hạn sau"
                if s.exp_l.cget("text") != t or str(s.exp_l.cget("fg")) != col: s.exp_l.config(text=t, fg=col)
            has_i = bool(s.inf_l.cget("text")); nar = bool(getattr(s, "r2n", False))
            if ex and has_i and w > 1:                     # 1 dòng (thông tin trái · hạn phải); ô hẹp (màn 1024 · nhiều máy cạnh nhau) → hạn xuống dòng riêng
                nar = s.inf_l.winfo_reqwidth() + s.exp_l.winfo_reqwidth() + px(16) + (px(24) if nar else 0) > w      # +24: không nhảy qua lại khi số đếm đổi bề ngang
            s.r2n = nar; lay = (ex, has_i, nar)
            if getattr(s, "r2lay", None) != lay:
                s.r2lay = lay; s.inf_l.pack_forget(); s.exp_l.pack_forget()
                if ex and (nar or not has_i):
                    if has_i: s.inf_l.pack(side="top", fill="x")
                    s.exp_l.pack(side="top", anchor="w")
                elif ex: s.exp_l.pack(side="right"); s.inf_l.pack(side="left", fill="x", expand=True)
                elif has_i: s.inf_l.pack(side="left", fill="x", expand=True)
            want = self.full is not s and (con or ex)
            if want and not s.row2.winfo_manager(): s.row2.pack(side="top", fill="x", pady=(0, 6), before=s.hold)
            elif not want and s.row2.winfo_manager(): s.row2.pack_forget()
        except Exception: log("vt head:", traceback.format_exc())

    def _vt_lbl(self, s, one):
        """Nút ô máy ghi đủ chữ ("⧉ Cửa sổ riêng" · "✕ Đóng máy") khi chỉ mở 1 máy — giao diện mới: thêm điều kiện ô máy rộng ≥ 380 điểm
           (Ngăn kéo Công cụ chiếm bên phải → màn 1024 ô máy hẹp: nút gọn để tên máy không bị cắt). Giao diện cũ: y như trước."""
        lng = bool(one)
        if lng and not vt_classic():
            w = s.tile.winfo_width() if s.tile is not None else 0
            if w > 1: lng = w >= getattr(self.app.tk, "px", lambda n: int(n))(380)
        if getattr(s, "lbl_long", None) == lng: return
        s.lbl_long = lng
        s.b_close.config(text=L("✕  Đóng máy", "✕  Close") if lng else "✕", padx=11 if lng else 9)
        s.b_pop.config(text=L("⧉  Cửa sổ riêng", "⧉  Own window") if lng else "⧉", padx=11 if lng else 9)

    def _vt_renew(self, s):
        vt = getattr(self.app, "vt", None)
        it = next((x for x in vt.items if x.get("pid") == s.pid), None) if vt is not None and vt.alive() else None
        if it is not None: vt.renew(it)

    def vt_tick(self):
        """VtHome gọi 1 giây / lần: đếm ngược hạn trên thanh thông tin · Ngăn kéo vẽ lại khi trạng thái công tắc đổi."""
        for s in self.live(): self._vt_head(s)
        d = getattr(self, "drawer", None)
        if d is not None and d.shown:
            try: d.render()
            except Exception: log("vt drawer:", traceback.format_exc())


# ================================================================ 💳 VÍ THẺ XẾP v2 (12/12a · #107–#111) — màn chính giao diện mới
#   Cột trái: Thẻ ví (số dư · Nạp tiền · Nhập mã · Ưu đãi · 💎 Blue · CTV) → thanh cảnh báo hết hạn (#111) → "Chồng thẻ đổi máy" gồm MỌI máy
#   (Cloud Phone · Cloud thật · VPS GPU · VPS ảo hoá): thẻ gập 1 dòng có dải màu sản phẩm, bấm để bung (chỉ 1 thẻ bung, nhớ ở settings.json) → ＋ Thuê thêm máy.
#   Vùng phải: chưa mở máy → lời chào · ưu đãi · Thuê nhanh 4 sản phẩm · phím tắt; mở máy → ô máy (DockPanel) như cũ, cột trái vẫn đổi máy được.
#   Nút / trang cũ vẫn tới được hết (menu ⋯, Khác ▾ của từng máy). 🎨 Giao diện › "Dùng giao diện cũ" (ui_classic) → show_list chạy Y NGUYÊN mã cũ.
VT_W = 312                                                  # bề ngang cột trái (điểm ảnh ở màn 100%)
VT_COL = "#f3f8ff" if LIGHT else "#0a1731"                  # nền cột trái (Thẻ ví + chồng thẻ)
VT_CARD2 = "#eef4ff" if LIGHT else "#132a52"                # ô thông số trong thẻ bung
VT_PREV = "#071226"                                         # nền ảnh xem trước (trùng nền logo cá voi)
VT_PRODUCTS = (                                             # #109: tên · dòng phụ · màu dải (Sáng / Tối) — thứ tự cố định Cloud Phone → VPS GPU → VPS ảo hoá → Cloud thật
    {"k": "cp", "icon": "📱", "name": "Cloud Phone", "en": "Cloud Phone", "sub": "Điện thoại đám mây", "sub_en": "Android phone in the cloud", "col": ("#2b6ef0", "#3d86ff"),
     "desc": "Android 9 · 12 · 15 chạy 24/7 — treo game, nuôi tài khoản", "desc_en": "Android 9 · 12 · 15 running 24/7 — idle games, grow accounts"},
    {"k": "vps", "icon": "🖥", "name": "VPS GPU", "en": "GPU VPS", "sub": "Máy tính có card đồ hoạ", "sub_en": "PC with a graphics card", "col": ("#1b7fd6", "#8cc4ff"),
     "desc": "Windows có card đồ hoạ rời — chơi game, làm đồ hoạ", "desc_en": "Windows with a dedicated graphics card — gaming, graphics work"},
    {"k": "vm", "icon": "⚡", "name": "VPS ảo hoá", "en": "Virtual VPS (NVMe)", "tab_en": "Virtual VPS", "sub": "Máy chủ ảo ổ NVMe", "sub_en": "NVMe virtual server", "col": ("#0f3fb3", "#2b6ef0"),
     "desc": "Máy chủ ảo ổ NVMe — chạy tool, treo phần mềm", "desc_en": "NVMe virtual server — run tools, keep software running"},
    {"k": "real", "icon": "📲", "name": "Cloud thật", "en": "Real Phone", "sub": "Điện thoại thật", "sub_en": "A physical phone", "col": ("#0e9f74", "#3ce0b0"),
     "desc": "Điện thoại thật, điều khiển từ xa", "desc_en": "A real phone, controlled remotely"},
)
VT_RENT = {"t": 0.0, "v": None, "busy": False, "try": 0.0}   # bảng giá 4 sản phẩm (đọc ở luồng nền, nhớ 5 phút — trang Thuê máy luôn đọc mới)
VT_DAYS = (1, 3, 7, 15, 30)
VT_PEEK = 40                                                                   # cao thẻ gập (dp)
VT_MARKS = (172800, 129600, 86400, 64800, 43200, 21600, 10800, 3600, 900)      # #111 mốc nhắc hạn: 48h · 36h · 24h · 18h · 12h · 6h · 3h · 1h · 15 phút


def vt_text_w(w, text):
    """Bề ngang (điểm ảnh) chữ text khi vẽ bằng font của nhãn w — 0 khi không đo được."""
    try: return int(w.tk.call("font", "measure", w.cget("font"), text))
    except Exception: return 0


def vt_info_txt(it, st):
    """Chữ thanh thông tin trên ô máy cho KHÁCH: "Android 12 · 6 ms · 60 FPS" — chỉ hệ điều hành · trễ mạng · khung/s,
       KHÔNG đường đi / UDP (quy tắc test_stats_khach). st = số liệu 1 giây của cửa sổ máy (None = chưa có / đã cũ)."""
    parts = [str(it["os"])] if it and it.get("os") else []
    if st:
        if st.get("ping"): parts.append(f"{int(st['ping'])} ms")
        parts.append(f"{int(round(st.get('fps') or 0))} FPS")
    return " · ".join(parts) or L("Đang chạy", "Running")


def vt_mark(left):
    """Mốc nhắc hạn vừa qua (giây): còn 20 giờ → mốc 24h · còn > 48 giờ hoặc đã hết hạn → None."""
    if left is None or left <= 0 or left > VT_MARKS[0]: return None
    return min(m for m in VT_MARKS if left <= m)


def vt_mark_txt(m):
    return L(f"{m // 3600} giờ", f"{m // 3600} hours") if m >= 3600 else L(f"{m // 60} phút", f"{m // 60} minutes")


def flash_window(root):
    """#111: nháy nút app trên thanh tác vụ Windows (FlashWindowEx · FLASHW_ALL | FLASHW_TIMERNOFG — nháy tới khi khách bấm vào app)."""
    if os.name != "nt": return False
    try:
        import ctypes
        from ctypes import wintypes as WT
        class FLASHWINFO(ctypes.Structure):
            _fields_ = [("cbSize", WT.UINT), ("hwnd", WT.HWND), ("dwFlags", WT.DWORD), ("uCount", WT.UINT), ("dwTimeout", WT.DWORD)]
        try: hw = int(root.wm_frame(), 16)
        except Exception: hw = ctypes.windll.user32.GetParent(root.winfo_id())
        fi = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hw, 0x3 | 0xC, 0, 0)
        return bool(ctypes.windll.user32.FlashWindowEx(ctypes.byref(fi)) or True)
    except Exception as e:
        log("flash:", e); return False


def vt_classic():
    """🎨 Giao diện › "Dùng giao diện cũ" (settings.json ui_classic) → màn chính chạy Y NGUYÊN mã cũ. Mặc định: giao diện mới."""
    return prefs().get("ui_classic") is True


def vt_prod(k): return next((p for p in VT_PRODUCTS if p["k"] == k), VT_PRODUCTS[0])
def vt_pname(p): return L(p["name"], p["en"])
def vt_ptab(p): return L(p["name"], p.get("tab_en") or p["en"])          # nút tab hẹp (Thuê nhanh): tên tiếng Anh ngắn
def vt_days(n): return L(f"{n} ngày", f"{n} day" if n == 1 else f"{n} days")
def vt_psub(p): return L(p["sub"], p["sub_en"])
def vt_pdesc(p): return L(p["desc"], p["desc_en"])
def vt_pcol(p): return p["col"][0 if LIGHT else 1]


def vt_font(kind, size):
    """Chữ VTX2: "semi" · "xb" (ExtraBold) · "med" — máy thiếu Be Vietnam Pro thì lùi về Segoe UI (semi / xb = đậm)."""
    fam = {"semi": FONT_SEMI, "xb": FONT_XB, "med": FONT_MED}.get(kind, FONT)
    if fam == "Segoe UI" and kind in ("semi", "xb"): return (FONT, size, "bold")
    return (fam, size)


def vt_fold(s):
    """Bỏ dấu + chữ thường để tìm: "xoay" khớp "Xoay màn", "dien thoai" khớp "Điện thoại"."""
    import unicodedata
    s = unicodedata.normalize("NFD", str(s or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def vt_level(left):
    """Mức cảnh báo hết hạn (#111): 2 = ĐỎ (còn ≤ 24 giờ, kể cả đã quá hạn mà còn gia hạn được) · 1 = VÀNG (≤ 48 giờ) · 0 = thường."""
    if left is None: return 0
    return 2 if left <= 86400 else 1 if left <= 172800 else 0


def vt_hms(left):
    v = max(0, int(left)); return f"{v // 3600:02d}:{v % 3600 // 60:02d}:{v % 60:02d}"


def vt_left_txt(left, lvl=0):
    """Thời hạn ngắn: ≤ 48 giờ → đếm ngược "còn HH:MM:SS" · còn lại → "còn N ngày"."""
    if left is None: return ""
    if left <= 0: return L("Đã hết hạn", "Expired")
    if lvl or left <= 172800: return L("còn ", "") + vt_hms(left) + L("", " left")
    return L(f"còn {int(left // 86400)} ngày", f"{int(left // 86400)} days left")


def vt_term(it):
    """Ô "Thời hạn" của thẻ bung: "còn N ngày · hết dd/mm/yyyy"."""
    e = parse_iso(it.get("exp")) if it.get("exp") else None
    if e is None: return L("Không giới hạn", "No end date")
    left = left_secs(it["exp"])
    return vt_left_txt(left, vt_level(left)) + " · " + L("hết ", "ends ") + e.astimezone().strftime("%d/%m/%Y")


def vt_short(st):
    """"● Đang chạy" → "Đang chạy" (bỏ ký hiệu đầu)."""
    return re.sub(r"^\W+", "", str(st or "")).strip()


def vt_items(app, rows):
    """MỌI máy của khách cho chồng thẻ: Cloud Phone + Cloud thật (auth.phones) · VPS GPU (pc_my_vps) · VPS ảo hoá (vm_my).
       Mỗi máy 1 dict: k · key · pid · p (dữ liệu gốc) · name · sub · os · cfg · exp · left · lvl (lvl_ok: được nhắc hạn) · run · on (đang mở)
       · st · short · stc · can_open · note [(chữ, màu)] · acts {hành động: được bấm?} — đúng điều kiện như thẻ máy cũ."""
    out = []; prof = getattr(app, "prof", None) or {}; adm = prof.get("role") == "admin"
    try: docked = app.docked_pids()
    except Exception: docked = set()
    for p in rows or []:
        if not isinstance(p, dict) or p.get("id") is None: continue
        pid = str(p["id"]); real = bool(p.get("real_device")); stt = p.get("status")
        st, col = STATUS.get(stt, (stt or "", DIM))
        left = left_secs(p["expires_at"]) if p.get("expires_at") else None
        av = str(p.get("android") or ("?" if real else "9"))
        if real:
            mn = real_model_name(p.get("real_model")); sub = f"{mn} · Android {av}"; cfg = f"{mn} · {p.get('ram')}GB RAM"
        else:
            sub = f"{p.get('ram')}GB · Android {av}"
            cfg = f"{p.get('ram')}GB RAM · {p.get('cpu')} " + L("nhân", "cores") + f"{paid_tag(p)} · {p.get('fps') or 30} FPS"
        note = []
        if stt == "error" and p.get("error"): note.append((str(p["error"]), BAD))
        if int(num(p.get("trial_hours"))) > 0 and stt != "error":
            note.append((f"🎁 Máy dùng thử {int(num(p.get('trial_hours')))} giờ — hết giờ máy và dữ liệu tự xoá, không gia hạn được.", WARN))
        try:
            if p.get("replaces") and stt in ("pending", "creating"): note.append((app.switch_note(p), WARN))
            elif app.switching(p): note.append(("🔄 Đang đổi Android: máy mới đang tạo, máy này vẫn dùng được tới lúc đó rồi tự xoá.", WARN))
            elif stt == "active" and str(p.get("error") or "").startswith(("Đổi Android", "Đổi máy chủ")): note.append((str(p["error"]), BAD))
        except Exception: pass
        if p.get("pending_ram") is not None: note.append((f"⏳ Đang nâng cấp lên {p.get('pending_ram')}GB · {p.get('pending_cpu')} nhân…", WARN))
        active = stt == "active" and (not p.get("locked") or adm)
        ok = not p.get("shared") and not p.get("is_free") and int(num(p.get("trial_hours"))) <= 0 and stt in ("active", "expired")
        out.append({"k": "real" if real else "cp", "key": "cp:" + pid, "pid": pid, "p": p, "name": str(p.get("name") or L("Máy", "Machine")),
                    "sub": sub, "os": "Android " + av, "cfg": cfg, "exp": p.get("expires_at"), "left": left, "lvl_ok": ok, "lvl": vt_level(left) if ok else 0,
                    "run": stt == "active", "on": pid in docked, "st": st, "short": vt_short(st), "stc": col, "can_open": active, "note": note,
                    "acts": {"renew": stt in ("active", "expired") and not p.get("is_free") and not p.get("shared"), "reboot": active and not real,
                             "more": not p.get("shared"), "retry": stt == "error" and bool(p.get("replaces")) and not p.get("shared")}})
    vd = getattr(app, "vps_last", None) or {}; vmp = getattr(app, "vm_pcs", set()) or set(); now_ = now_utc(); mt = pc_maint_msg(prof)
    for x in vd.get("items") or []:
        if not isinstance(x, dict) or vps_hidden(x, now_): continue
        pc = x.get("pc") or {}; pid = str(pc.get("id") or "")
        if pid and pid in vmp: continue                                         # máy ảo VPS ảo hoá → nằm ở phần VPS ảo hoá
        code, st, col, why = vps_state(x)
        left = left_secs(x["until"]) if x.get("until") else None; act = x.get("state") == "active"
        gpu = next((str(g) for g in (pc.get("gpus") or [])[:1] if g and not vps_lin(pc.get("os"))), "")
        ram = f"{round(num(pc.get('ram_gb')))}GB RAM" if num(pc.get("ram_gb")) > 0 else ""
        osn = str(x.get("os_name") or "Windows")
        note = [(why, BAD if code in ("exp", "warn") else WARN if code in ("off", "inst", "wait", "boot", "down", "offd") else DIM)] if why else []
        if code == "warn":
            jm = str((pc.get("last_job") or {}).get("msg") or "").strip()
            if jm: note.append((jm, BAD))
        hide = parse_iso(x.get("hide_at")) if x.get("hide_at") else None
        if code == "end" and hide: note.append(("🕒 " + L("Thẻ này tự ẩn lúc ", "This card disappears at ") + hide.astimezone().strftime("%H:%M"), DIM))
        key = "vps:" + (pid or str(x.get("id") or x.get("rental") or x.get("label") or ""))
        out.append({"k": "vps", "key": key, "pid": pid, "p": x, "name": str(x.get("label") or pc.get("name") or L("VPS GPU", "GPU VPS"))[:40],
                    "sub": gpu or osn, "os": osn, "cfg": " · ".join(q for q in (gpu, ram) if q) or osn, "exp": x.get("until"), "left": left,
                    "lvl_ok": act, "lvl": vt_level(left) if act else 0, "run": code in ("run", "warn", "boot"), "on": bool(pid) and pid in docked,
                    "st": st, "short": vt_short(st), "stc": col, "can_open": act and bool(pid) and code in ("run", "warn", "boot") and not mt,
                    "note": note, "code": code,
                    "acts": {"renew": act and x.get("rental") is not None, "power": act and bool(vd.get("power")) and bool(pid), "power_ok": code in ("run", "warn") and not mt,
                             "more": act and bool(pid), "share": act and bool(pid) and code != "exp", "report": code == "warn", "prog": code if code in ("inst", "wait") else ""}})
    md = getattr(app, "vm_last", None)
    for v in vm_items(md):
        code, st, col, why = vm_state(v); pid = str(v.get("pc") or ""); on_ = code in ("run", "boot", "cfg")
        left = left_secs(v["until"]) if v.get("until") else None
        osn = str(v.get("image_name") or "Windows")
        out.append({"k": "vm", "key": "vm:" + str(v.get("id")), "pid": pid, "p": v, "name": vm_name(v), "sub": str(v.get("plan_name") or "") or osn, "os": osn,
                    "cfg": f"{int(num(v.get('cores')))} vCPU · {vm_gb(v.get('ram_mb'))} RAM · NVMe {int(num(v.get('disk_gb')))} GB", "exp": v.get("until"), "left": left,
                    "lvl_ok": True, "lvl": vt_level(left), "run": code == "run", "on": bool(pid) and pid in docked, "st": st, "short": vt_short(st), "stc": col,
                    "can_open": bool(pid) and on_, "note": [(why, BAD if code in ("exp", "warn") else WARN)] if why else [], "code": code,
                    "acts": {"renew": bool(v.get("until")) and bool(vm_prices(v)), "reset": on_, "more": True}})
    return out


def vt_sort(items):
    """ĐỎ → VÀNG (sắp hết trước đứng trước) → đang chạy → còn lại (giữ thứ tự cũ)."""
    def key(a):
        i, it = a
        g = 0 if it["lvl"] == 2 else 1 if it["lvl"] == 1 else 2 if it["run"] else 3
        return (g, it["left"] if g < 2 and it["left"] is not None else 0, i)
    return [it for _i, it in sorted(enumerate(items), key=key)]


def vt_card_img(tk, w, h, r, out, fill, band=None, s=0, ring=None, t=0):
    """Ảnh nền thẻ bo góc có DẢI MÀU s px trên cùng (dải đi theo đúng đường bo). Vỏ dự phòng (PlainSkin) → None (vẽ hình chữ nhật)."""
    ph = getattr(tk, "_photo", None)
    if ph is None: return None
    w, h = max(2, int(w)), max(2, int(h)); s = max(0, min(int(s), h))
    def make():
        a = _rr_rows(w, h, r, tk.rgb(out), tk.rgb(fill), tk.rgb(fill), tk.rgb(ring) if ring else None, t)
        if band and s: a = _rr_rows(w, h, r, tk.rgb(out), tk.rgb(band), tk.rgb(band), tk.rgb(band) if ring else None, t)[:s] + a[s:]
        return w, h, a, False
    return ph(("vtc", w, h, int(r), out, fill, band, s, ring, t), make)


def vt_rent_load(app, force=False):
    """Bảng giá 4 sản phẩm cho Thuê nhanh / Thuê máy (gọi ở luồng nền): CP (pricing · status · site) · VPS GPU (vps_shop) · VPS ảo hoá (vm_shop)
       · Cloud thật (real_catalog) · giảm giá (qd_load). Nhớ 5 phút; force = đọc mới. Phần nào lỗi → None (trang đó tự báo khi mở)."""
    if not force and VT_RENT["v"] is not None and time.time() - VT_RENT["t"] < 300: return VT_RENT["v"]
    sh = app.shop; v = {}
    for k, fn in (("site", sh.site), ("pr", sh.pricing), ("st", sh.status), ("prof", sh.profile)):
        try: v[k] = fn()
        except ApiError as e:
            if e.code == 401: raise
            v[k] = None
        except Exception: v[k] = None
    for k, fn in (("vps", lambda: vps_shop(app.auth)), ("vm", lambda: vm_shop(app.auth)), ("real", lambda: real_catalog(app))):
        try: v[k] = fn()
        except Exception: v[k] = None
    try: qd_load(app)
    except Exception: pass
    VT_RENT.update(t=time.time(), v=v)
    return v


def vt_cp_lo(pr):
    """RAM · nhân nhỏ nhất bán được của Cloud Phone (cấu hình rẻ nhất 1 máy)."""
    return ((cp_opts(CP_RAM, int(num(pr.get("min_ram"))) or 1, int(num(pr.get("max_ram"))) or 16) or [1])[0],
            (cp_opts(CP_CPU, int(num(pr.get("min_cpu"))) or 1, int(num(pr.get("max_cpu"))) or 16) or [1])[0])


def vt_from(k, v, prof=None):
    """"Từ X đ/ngày" (#109): giá thấp nhất KHÁCH MUA ĐƯỢC — 1 máy, sau CTV + Noel, KHÔNG tính bậc giảm theo số lượng (bài học #95). 0 = chưa có giá."""
    v = v or {}; prof = prof if prof is not None else (v.get("prof") or {})
    try:
        if k == "cp":
            pr = v.get("pr") or {}
            if not pr.get("price_ram_gb_day") and not pr.get("price_cpu_day"): return 0
            return qd_apply(ctv(prof, per_day(pr, *vt_cp_lo(pr))), "cp", 1)
        if k == "vps":
            _info, prod = v.get("vps") or (None, None)
            pl = vps_plans(prod)
            if not pl: return 0
            d, x = min(pl, key=lambda t: t[1] / max(1, t[0]))
            key = "clone" if (prod or {}).get("cat") == "clone" else "prod:" + str((prod or {}).get("id") or "")
            return int(xs_low(ctv(prof, x) / max(1, d), key) + 0.5)
        if k == "vm": return int(vm_low_day(v.get("vm"), prof) + 0.5)
        if k == "real":
            ms = [m for m in ((v.get("real") or {}).get("models") or []) if num(m.get("price_day")) > 0]
            ms = [m for m in ms if real_shown(m) > 0] or ms
            return min(qd_apply(ctv(prof, num(m.get("price_day"))), "real", 1) for m in ms) if ms else 0
    except Exception: log("vt from:", traceback.format_exc())
    return 0


def vt_stock(k, v, prof=None):
    """(chữ, màu) tồn kho theo đúng dữ liệu từng trang: Còn hàng · Hết hàng / Tạm hết chỗ · Đặt trước · Bảo trì · Tạm ngưng. Chưa đọc được → None."""
    v = v or {}; prof = prof if prof is not None else (v.get("prof") or {})
    ok_, out_ = (L("Còn hàng", "In stock"), OK), (L("Hết hàng", "Sold out"), BAD)
    mt_, off_ = (L("Bảo trì", "Maintenance"), WARN), (L("Tạm ngưng", "Paused"), DIM)
    try:
        if k == "cp":
            pr, st = v.get("pr") or {}, v.get("st") or {}
            if not pr: return None
            if st.get("maint"): return mt_
            ram, cpu = vt_cp_lo(pr)
            return ok_ if any(not and_why(st, a, ram, cpu) for a in and_list(pr)) else out_
        if k == "vps":
            info, prod = v.get("vps") or (None, None)
            if not info: return None
            if not (info.get("on") and prod and vps_plans(prod)): return off_
            if pc_maint_msg(prof): return mt_
            return ok_ if info.get("ready") else (L("Đặt trước", "Pre-order"), WARN)
        if k == "vm":
            info = v.get("vm")
            if not info: return None
            if not (info.get("sell") is True and vm_plans(info)): return off_
            if vm_maint_msg(info, prof): return mt_
            return ok_ if any(p.get("free") for p in vm_plans(info)) else (L("Tạm hết chỗ", "Temporarily full"), BAD)
        if k == "real":
            cat = v.get("real")
            if not cat: return None
            if cat.get("on") is False: return off_
            return ok_ if any(real_shown(m) > 0 for m in (cat.get("models") or []) if num(m.get("price_day")) > 0) else out_
    except Exception: log("vt stock:", traceback.format_exc())
    return None


def vt_rows(k, v, prof=None):
    """Các gói chính của 1 sản phẩm (Thuê nhanh + trang Thuê máy): [{id · name · spec · price · unit · badge · ok · …}] — giá đúng hàm giá của trang thuê:
       Cloud Phone giá gốc / ngày như thẻ gói (#95) · VPS GPU giá gói sau CTV + Noel · VPS ảo hoá "từ … / ngày" · Cloud thật giá / ngày sau CTV + Noel."""
    v = v or {}; prof = prof if prof is not None else (v.get("prof") or {}); out = []
    try:
        if k == "cp":
            pr = v.get("pr") or {}
            if pr:
                for t in tiers_list(v.get("site") or {}):
                    out.append({"id": t["id"], "icon": t["icon"], "name": t["name"], "spec": f"{t['cpu']} " + L("nhân", "cores") + f" · {t['ram']}GB · {t['fps']} FPS",
                                "price": int(round(per_day(pr, t["ram"], t["cpu"]))), "unit": L("/ngày", "/day"), "badge": t.get("badge") or "", "ok": True, "t": t})
        elif k == "vps":
            info, prod = v.get("vps") or (None, None)
            key = "clone" if (prod or {}).get("cat") == "clone" else "prod:" + str((prod or {}).get("id") or "")
            nm = vps_texts(prod)[0] if prod else ""
            for d, x in vps_plans(prod):
                out.append({"id": d, "days": d, "name": L(f"{d} ngày", f"{d} days"), "spec": nm, "price": int(round(xs_low(ctv(prof, x), key))), "unit": "",
                            "badge": "", "ok": bool((info or {}).get("on"))})
        elif k == "vm":
            for p in vm_plans(v.get("vm")):
                ps = [ctv(prof, x) / max(1, d) for d, x in vm_prices(p) if x > 0]
                out.append({"id": p["id"], "name": str(p.get("name") or p["id"]), "from": True, "badge": "", "ok": bool(p.get("free")),
                            "spec": f"{int(num(p.get('cores')))} vCPU · {vm_gb(p.get('ram_mb'))} RAM · NVMe {int(num(p.get('disk_gb')))} GB"
                                    + ("" if p.get("free") else " · " + L("tạm hết chỗ", "full")),
                            "price": int(round(xs_low(min(ps), "vm"))) if ps else 0, "unit": L("/ngày", "/day")})
        elif k == "real":
            for m in ((v.get("real") or {}).get("models") or []):
                if num(m.get("price_day")) <= 0: continue
                n = real_shown(m)
                out.append({"id": m.get("id"), "name": str(m.get("name") or m.get("id")), "badge": "", "ok": n > 0, "unit": L("/ngày", "/day"),
                            "spec": L(f"còn {n} máy", f"{n} available") if n > 0 else L("Hết máy", "Out of stock"),
                            "price": qd_apply(ctv(prof, num(m.get("price_day"))), "real", 1)})
    except Exception: log("vt rows:", traceback.format_exc())
    return out


def vt_go(app, k, row=None, pre=None):
    """Mở ĐÚNG trang thuê hiện có của sản phẩm k — chọn sẵn gói / số ngày / mẫu máy (trang tự đọc giá mới nhất rồi mới hỏi)."""
    if k == "cp":
        d = OrderDlg(app)
        if pre: d.preset = dict(pre)
        elif row: d.preset = {"tier": row.get("id")}
        return d
    if k == "vps":
        d = VpsBuyDlg(app)
        if row and row.get("days"): d.days = row["days"]
        return d
    if k == "vm": return VmBuyDlg(app, plan=row.get("id") if row else None)
    d = RealOrderDlg(app)
    if row: d.want_m = row.get("id")
    return d


def vt_scroll(app, cv, frac, n=12):
    """Cuộn mượt khung cv tới vị trí frac (0 = đầu) — ~12 khung, chậm dần."""
    try: a = cv.yview()[0]
    except Exception: return
    b = max(0.0, min(1.0, frac))
    def step(i):
        try:
            if not cv.winfo_exists(): return
            cv.yview_moveto(a + (b - a) * (1 - (1 - i / n) ** 3))
            if i < n: cv.after(16, lambda: step(i + 1))
        except Exception: pass
    step(1)


def vt_bind(w, fn):
    """Bấm vào khung hoặc bất kỳ chữ nào trong khung → fn()."""
    try: w.bind("<Button-1>", lambda e: fn(), add="+")
    except Exception: pass
    for c in w.winfo_children():
        if c.winfo_class() not in ("Button", "Entry"): vt_bind(c, fn)


def vt_plan_row(app, parent, row, sel=False, cmd=None):
    """1 dòng gói (Thuê nhanh · trang Thuê máy): tên + cấu hình bên trái · giá bên phải · gói đang chọn viền xanh."""
    tk = app.tk; bg = SEL_B if sel else CARD
    f = tk.Frame(parent, bg=bg, highlightbackground=SEL_RING if sel else LINE, highlightthickness=2 if sel else 1, radius=14, cursor="hand2")
    lf = tk.Frame(f, bg=bg); lf.pack(side="left", fill="x", expand=True, padx=(14, 6), pady=8)
    hr = tk.Frame(lf, bg=bg); hr.pack(fill="x")
    tk.Label(hr, text=((row["icon"] + " ") if row.get("icon") else "") + str(row.get("name") or ""), font=vt_font("semi", 10), fg=SEL_FG if sel else TXT, bg=bg,
             anchor="w").pack(side="left")
    if row.get("badge"): tk.Label(hr, text=row["badge"], font=(FONT, 8, "bold"), tint=OK if deal_badge(row["badge"]) else ACC, padx=7, pady=1).pack(side="left", padx=(6, 0))
    if row.get("spec"): tk.Label(lf, text=row["spec"], font=(FONT, 8), fg=DIM if row.get("ok", True) else BAD, bg=bg, anchor="w").pack(fill="x")
    rf = tk.Frame(f, bg=bg); rf.pack(side="right", padx=(6, 14), pady=8)
    if row.get("price"):
        tk.Label(rf, text=(L("từ ", "from ") if row.get("from") else "") + vnd(row["price"]), font=vt_font("semi", 11), fg=MONEY, bg=bg).pack(side="left")
        if row.get("unit"): tk.Label(rf, text=row["unit"], font=(FONT, 8), fg=DIM, bg=bg).pack(side="left", pady=(3, 0))
    if cmd is not None: vt_bind(f, cmd)
    return f


def vt_keys():
    """Gợi ý phím tắt của cửa sổ máy (đúng phím trình xem đang bắt)."""
    return [("F11", L("Toàn màn hình", "Full screen")), ("F10", L("Ẩn / hiện thanh công cụ", "Hide / show the toolbar")),
            ("F5", L("Tải lại hình", "Reload the picture")), ("F3", L("Thông tin kết nối", "Connection info")),
            ("Ctrl+V", L("Dán chữ từ máy tính vào máy", "Paste text into the machine")), ("Alt+PgUp / PgDn", L("Đổi máy đang xem", "Switch machine"))]


class _VtBal:
    """app.bal ở giao diện mới — refresh() gọi .config(text=…) / .winfo_exists() như nhãn số dư cũ → chữ vẽ lên Thẻ ví."""
    def __init__(self, home): self.h = home
    def winfo_exists(self): return self.h.alive()
    def config(self, text=None, **_kw):
        if text is not None and str(text) != self.h.bal_t: self.h.bal_t = str(text); self.h._wal_draw()
    configure = config
    def cget(self, k): return self.h.bal_t if k == "text" else ""


class _VtBlue:
    """app.blue_btn ở giao diện mới — _paint_blue() gọi config(text=) · pack() · pack_forget() · winfo_manager() → chip 💎 Blue trên Thẻ ví."""
    def __init__(self, home): self.h = home; self.on = False; self.text = ""
    def winfo_exists(self): return self.h.alive()
    def winfo_manager(self): return "pack" if self.on else ""
    def config(self, text=None, **_kw):
        if text is not None and str(text) != self.text: self.text = str(text); self.h._wal_draw()
    configure = config
    def pack(self, *_a, **_kw):
        if not self.on: self.on = True; self.h._wal_draw()
    def pack_forget(self):
        if self.on: self.on = False; self.h._wal_draw()


class _VtMsg:
    """app.msg ở giao diện mới — refresh() lỗi mạng gọi .config(text=…) → dòng chữ đỏ nhỏ trên chồng thẻ (trống = ẩn)."""
    def __init__(self, lbl, before): self.l = lbl; self.before = before
    def winfo_exists(self):
        try: return bool(self.l.winfo_exists())
        except Exception: return False
    def config(self, text="", **_kw):
        try:
            self.l.configure(text=text or "")
            if text and not self.l.winfo_manager(): self.l.pack(fill="x", pady=(0, 4), before=self.before)
            elif not text and self.l.winfo_manager(): self.l.pack_forget()
        except Exception: pass
    configure = config


class VtHome:
    """💳 Màn chính giao diện mới (#108) dựng trong app.body. Giữ đủ các ô mã cũ vẽ vào (bal · blue_btn · upd_slot · tick_slot · ticker · zl_lbl ·
       promo_bar · wheel_slot · offers_slot · list_wrap · list · msg) nên refresh() / _paint_* chạy y như cũ. Làm mới 20 giây: so chữ ký —
       không đổi thì KHÔNG dựng lại thẻ (hết nháy), chỉ đổi chữ đếm ngược (1 giây / lần)."""
    def __init__(self, app):
        self.app = app; tk = self.tk = app.tk; self.sk = hasattr(tk, "_photo")
        self.items = []; self.sig = None; self.inner = None; self.cards = {}; self._fo = {}; self._wide = None; self._wsig = None; self._hsig = None
        self.open_key = prefs().get("vt_open"); self.flt = "all"; self.q = ""; self.fold = False; self._anim_key = None; self.warn_lbls = {}
        self.bal_t = "…"; self.rent_tab = "cp"; self.rs = {"and": AND_DEF, "days": 30, "tier": None}; self._rent_t = None; self.rent_body = None
        self.t0 = time.time()
        self.frm = tk.Frame(app.body, bg=VT_COL); self.frm.pack(fill="both", expand=True)
        self.left = tk.Frame(self.frm, bg=VT_COL, width=self.col_px())
        self.right = tk.Frame(self.frm, bg=BG)
        self._build_left(); self._build_right()
        self.frm.bind("<Configure>", self._relay, add="+")
        self.left.bind("<Configure>", lambda e: self.left.after_idle(self._warn_build) if self.items else None, add="+")
        self._relay()
        self.frm.after(1000, self._sec)

    # ---------- khung ----------
    def col_px(self): return int(VT_W * getattr(self.tk, "dp", 1.0))

    def alive(self):
        try: return bool(self.frm.winfo_exists())
        except Exception: return False

    def fobj(self, font):
        f = self._fo.get(font)
        if f is None:
            import tkinter.font as tkf
            f = self._fo[font] = tkf.Font(root=self.app.root, family=font[0], size=font[1], weight="bold" if "bold" in font[2:] else "normal")
        return f

    def fit(self, text, font, w):
        """Cắt chữ cho vừa w điểm ảnh (thêm "…")."""
        f = self.fobj(font); t = str(text or "")
        if f.measure(t) <= w: return t
        while t and f.measure(t + "…") > w: t = t[:-1]
        return (t.rstrip() + "…") if t else ""

    def _relay(self, e=None):
        """Cửa sổ đủ rộng và chưa mở máy → cột trái + vùng phải · hẹp / đang mở máy (ô máy chiếm bên phải) → chỉ cột trái."""
        try:
            W = self.frm.winfo_width()
            if W <= 1: W = max(1, self.app.root.winfo_width())
            docked = bool(self.app.docked_pids())
        except Exception: return
        wide = W >= self.tk.px(VT_W + 420) and not docked
        if wide == self._wide: return
        self._wide = wide
        try:
            self.left.pack_forget(); self.right.pack_forget()
            if wide:
                self.left.configure(width=self.col_px()); self.left.pack_propagate(False)
                self.left.pack(side="left", fill="y"); self.right.pack(side="left", fill="both", expand=True)
            else:
                self.left.pack_propagate(False); self.left.pack(side="left", fill="both", expand=True)
        except Exception: log("vt relay:", traceback.format_exc())

    def dock_changed(self):
        self._wide = None; self._relay()

    # ---------- cột trái ----------
    def _build_left(self):
        app, tk, lc = self.app, self.tk, self.left
        self.wal = tk.Canvas(lc, height=tk.px(136), bg=VT_COL, highlightthickness=0)
        self.wal.pack(fill="x", padx=12, pady=(12, 0))
        self.wal.bind("<Configure>", lambda e: self._wal_draw(), add="+")
        app.bal = _VtBal(self); app.blue_btn = _VtBlue(self)
        self.warn = tk.Frame(lc, bg=VT_COL)                                   # thanh cảnh báo hết hạn (#111) — chỉ hiện khi có máy ≤ 48 giờ
        app.upd_slot = tk.Frame(lc, bg=VT_COL); app.upd_slot.pack(fill="x", padx=12)
        app._paint_update(); self._fit_upd()
        hd = tk.Frame(lc, bg=VT_COL); hd.pack(fill="x", padx=12, pady=(12, 2))
        self.cnt = tk.Label(hd, text=L("Chồng thẻ đổi máy", "Machine stack"), font=vt_font("xb", 11), fg=ACC, bg=VT_COL, anchor="w"); self.cnt.pack(side="left")
        f9 = (FONT, 10, "bold")
        mo = app.btn(hd, "⋯", None, "ghost", padx=9, pady=1, font=f9); mo.config(command=lambda w=mo: self.menu(w)); mo.pack(side="right")
        app.btn(hd, "▦", lambda: app.open_wall(), "ghost", padx=8, pady=1, font=f9).pack(side="right", padx=(0, 4))
        app.btn(hd, "⟳", lambda: app.refresh(), "ghost", padx=8, pady=1, font=f9).pack(side="right", padx=(0, 4))
        self.chips = tk.Frame(lc, bg=VT_COL); self.chips.pack(fill="x", padx=12, pady=(6, 2))
        self.qbox = tk.Frame(lc, bg=VT_COL)                                   # ô tìm — chỉ hiện khi > 6 máy
        tk.Label(self.qbox, text="🔎", font=("Segoe UI Emoji", 10), fg=DIM, bg=VT_COL).pack(side="left")
        self.qent = tk.Entry(self.qbox, font=(FONT, 10), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
        self.qent.pack(side="left", fill="x", expand=True, padx=(6, 0), ipady=3)
        self.qent.bind("<KeyRelease>", lambda e: self._query(), add="+")
        try: qbg = self.qent.cget("bg")
        except Exception: qbg = CARD
        self.qph = tk.Label(self.qbox, text=L("Tìm máy theo tên…", "Search machines…"), font=(FONT, 9), fg=DIM, bg=qbg, cursor="xterm")
        self.qph.bind("<Button-1>", lambda e: self.qent.focus_set())
        self.qent.bind("<Configure>", lambda e: self._qph(), add="+")
        self.foot = tk.Frame(lc, bg=VT_COL); self.foot.pack(side="bottom", fill="x", padx=12, pady=(6, 12))
        app.btn(self.foot, "＋  " + L("Thuê thêm máy", "Rent another machine"), lambda: RentHubDlg(app), pady=9, font=(FONT, 10, "bold")).pack(fill="x")
        self.wrap = wrap = tk.Frame(lc, bg=VT_COL); wrap.pack(fill="both", expand=True, padx=12, pady=(4, 0))
        self.msg_l = tk.Label(wrap, text="", font=(FONT, 9), fg=BAD, bg=VT_COL, anchor="w", justify="left", wraplength=260)
        self.scv = cv = tk.Canvas(wrap, bg=VT_COL, highlightthickness=0)
        self.box = tk.Frame(cv, bg=VT_COL); bid = cv.create_window((0, 0), window=self.box, anchor="nw")
        self.box.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")), add="+")
        cv.bind("<Configure>", lambda e: cv.itemconfigure(bid, width=e.width), add="+")
        cv.pack(fill="both", expand=True)
        app.scrollers[str(cv)] = cv; app.scrollers[str(lc)] = cv
        app.list = self.box; app.msg = _VtMsg(self.msg_l, cv)
        self.inner = tk.Frame(self.box, bg=VT_COL); self.inner.pack(fill="x")
        tk.Label(self.inner, text=L("Đang tải…", "Loading…"), font=(FONT, 10), fg=DIM, bg=VT_COL).pack(pady=24)

    def _fit_upd(self):
        """Dải "Có bản app mới" (mã cũ, chữ rộng 400–420) nằm trong cột trái hẹp → xuống dòng theo cột, nền chữ trùng nền cột."""
        try: w = max(160, (self.left.winfo_width() or self.col_px()) - self.tk.px(64))
        except Exception: return
        def walk(x):
            for c in x.winfo_children():
                try:
                    if c.winfo_class() == "Label":
                        if float(str(c.cget("wraplength")) or 0) > 0: c.configure(wraplength=w)
                        if str(c.cget("bg")) == BG: c.configure(bg=VT_COL)
                except Exception: pass
                walk(c)
        try: walk(self.app.upd_slot)
        except Exception: pass

    def _who(self):
        pf = getattr(self.app, "prof", None) or {}
        n = str(pf.get("username") or "").strip() or str(getattr(self.app.auth, "email", "") or "").split("@")[0]
        return n[:22]

    def _hot(self, cv, tag, fn):
        cv.tag_bind(tag, "<Button-1>", lambda e: fn())
        cv.tag_bind(tag, "<Enter>", lambda e: cv.configure(cursor="hand2"))
        cv.tag_bind(tag, "<Leave>", lambda e: cv.configure(cursor=""))

    def _pill(self, cv, keep, x, y, text, tag, fn, kind="o", H=100, c=("#2b6ef0", "#1b7fd6"), small=False, right=False):
        """Nút viên thuốc vẽ thẳng lên Thẻ ví (nền chuyển màu): "w" = trắng nổi · "o" = viền trắng mờ. Trả mép phải."""
        tk = self.tk; f = vt_font("semi", 8 if small else 9)
        h = tk.px(22 if small else 30); w = self.fobj(f).measure(text) + tk.px(16 if small else 22)
        if right: x = x - w
        top = y - h // 2
        mid = tk.mix(c[1], c[0], max(0.0, min(1.0, (top + h / 2.0) / max(1, H)))) if self.sk else c[0]
        fill = "#ffffff" if kind == "w" else (tk.mix("#ffffff", mid, 0.16) if self.sk else c[0])
        im = tk.rr(w, h, h // 2, mid, fill, ring=None if kind == "w" else tk.mix("#ffffff", mid, 0.55), t=tk.ring(1)) if self.sk else None
        tags = (tag,) if tag else ()
        if im is not None: cv.create_image(x, top, image=im, anchor="nw", tags=tags); keep.append(im)
        else: cv.create_rectangle(x, top, x + w, top + h, fill=fill, outline="#ffffff", tags=tags)
        cv.create_text(x + w // 2, y, text=text, fill=c[0] if kind == "w" else "#ffffff", font=f, tags=tags)
        if fn is not None and tag: self._hot(cv, tag, fn)
        return x + w

    def _wal_draw(self):
        """Thẻ ví (#108 · 2.1): "Thẻ ví CloudBlue · tên" + "N mã giảm giá" · SỐ DƯ rất to (bấm = làm mới) · chip CTV / 💎 Blue · Nạp tiền · Nhập mã · Ưu đãi."""
        cv = getattr(self, "wal", None)
        try:
            if cv is None or not cv.winfo_exists(): return
            W = cv.winfo_width()
        except Exception: return
        if W < 120: return
        tk = self.tk; app = self.app; p = tk.px(16)
        main, _sep, extra = self.bal_t.partition("  · ")
        bl = getattr(app, "blue_btn", None); blue = bool(isinstance(bl, _VtBlue) and bl.on and bl.text)
        cts = [t for t in (extra.strip(), bl.text if blue else "") if t]
        fb = vt_font("xb", 22); lh = self.fobj(fb).metrics("linespace"); y0 = p + tk.px(18)
        cw = sum(self.fobj(vt_font("semi", 8)).measure(t) + tk.px(22) for t in cts)
        inline = bool(cts) and p + self.fobj(fb).measure(main or "…") + tk.px(10) + cw <= W - p       # chip CTV / 💎 cạnh số dư nếu đủ chỗ, không thì 1 hàng riêng
        yb = y0 + lh + tk.px(6) + (tk.px(28) if cts and not inline else 0); H = yb + tk.px(30) + p
        if int(float(cv.cget("height"))) != H: cv.configure(height=H)
        c1, c2 = ("#2b6ef0", "#1b7fd6") if LIGHT else ("#2b6ef0", "#0f3fb3")
        cv.delete("all"); keep = []
        im = tk.rr(W, H, tk.px(20), VT_COL, c1, c2) if self.sk else None
        if im is not None: cv.create_image(0, 0, image=im, anchor="nw"); keep.append(im)
        else: cv.create_rectangle(0, 0, W, H, fill=c1, outline="")
        who = self._who(); n = len(my_codes())
        rt = None
        if n:
            rt = cv.create_text(W - p, p, text=L(f"{n} mã giảm giá", f"{n} discount codes"), anchor="ne", fill="#ffffff", font=vt_font("semi", 9), tags=("codes",))
            self._hot(cv, "codes", lambda: OffersDlg(app))
        lim = ((cv.bbox(rt) or (W - p,))[0] - tk.px(10)) if rt else W - p
        cv.create_text(p, p, text=self.fit(L("Thẻ ví CloudBlue", "CloudBlue wallet") + (f" · {who}" if who else ""), vt_font("semi", 9), lim - p),
                       anchor="nw", fill="#dce8ff", font=vt_font("semi", 9))
        b = cv.create_text(p, y0, text=main or "…", anchor="nw", fill="#ffffff", font=fb, tags=("bal",))
        self._hot(cv, "bal", lambda: app.refresh())
        if cts:
            bb = cv.bbox(b) or (p, y0, p, y0 + lh)
            x, y = (bb[2] + tk.px(10), y0 + lh // 2 + tk.px(2)) if inline else (p, y0 + lh + tk.px(14))
            if extra.strip(): x = self._pill(cv, keep, x, y, extra.strip(), "ctv", None, H=H, c=(c1, c2), small=True) + tk.px(6)
            if blue: self._pill(cv, keep, x, y, bl.text, "blue", lambda: BlueDlg(app), H=H, c=(c1, c2), small=True)
        x = p; y = yb + tk.px(15)
        for key, lab, kind, fn in (("top", L("Nạp tiền", "Top up"), "w", lambda: app.open_topup()), ("code", L("Nhập mã", "Enter code"), "o", lambda: CodeDlg(app)),
                                   ("off", L("Ưu đãi", "Offers"), "o", lambda: OffersDlg(app))):
            x = self._pill(cv, keep, x, y, lab, key, fn, kind=kind, H=H, c=(c1, c2)) + tk.px(6)
        cv._keep = keep

    # ---------- dữ liệu ----------
    def render(self, rows):
        """Gọi từ Launcher.render (refresh 20 giây · đổi máy đang mở): chồng thẻ + thanh cảnh báo + Thẻ ví + Thuê nhanh."""
        app = self.app
        if not self.alive(): return
        self._relay(); self._fit_upd(); self._hello()
        if must_update():                                                      # app quá cũ: không cho mở / thuê máy tới khi cập nhật
            self.items = []
            if self.sig != "must":
                self.sig = "must"; box = self._swap(); tk = self.tk
                tk.Label(box, text=L("Cần cập nhật app để dùng tiếp", "Update the app to keep using it"), font=vt_font("semi", 12), fg=TXT, bg=VT_COL).pack(pady=(30, 6))
                fitwrap(tk.Label(box, text=L("Bấm ⬇ Cập nhật ngay ở dải đỏ phía trên — app tự tải, thay bản mới và mở lại.",
                                             "Click ⬇ Update now on the red bar above — the app downloads, installs and reopens itself."),
                                 font=(FONT, 9), fg=DIM, bg=VT_COL, justify="left", wraplength=260)).pack(fill="x")
            self._warn_build(); return
        if app._fast: app.root.after_cancel(app._fast); app._fast = None
        if any(p.get("status") in ("pending", "cancelling") or p.get("pending_ram") is not None for p in rows or [] if isinstance(p, dict)):
            app._fast = app.root.after(6000, lambda: app.refresh(quiet=True))  # máy đang tạo / nâng cấp → cập nhật nhanh hơn
        self.items = vt_sort(vt_items(app, rows))
        self._stack(); self._warn_build()
        if app.open_id:
            pid, app.open_id = app.open_id, None
            if any(str(p.get("id")) == pid for p in rows or [] if isinstance(p, dict)): app.open_machine(pid)
        self._rent_fetch()

    def _sig(self):
        try:
            return json.dumps([[it["key"], it["name"], it["sub"], it["os"], it["cfg"], it["st"], it["stc"], it["lvl"], it["run"], it["on"], it["can_open"],
                                it["note"], it["acts"], "" if it["lvl"] or it["left"] is None or it["left"] <= 172800 else vt_left_txt(it["left"])] for it in self.items]
                              + [self.open_key, self.flt, self.q, (getattr(self.app, "prof", None) or {}).get("role"), bool((VT_RENT["v"] or {}).get("pr"))],
                              sort_keys=True, default=str)
        except Exception: return None

    def _visible(self):
        q = vt_fold(self.q).strip(); out = []
        for it in self.items:
            if self.flt == "run" and not it["run"]: continue
            if self.flt == "exp" and not it["lvl"]: continue
            if self.flt == "off" and it["run"]: continue
            if q and q not in vt_fold(" ".join((it["name"], it["sub"], it["os"], it["cfg"], vt_pname(vt_prod(it["k"]))))): continue
            out.append(it)
        return out

    def _swap(self):
        """Khung thẻ mới thay khung cũ trong CÙNG 1 lượt vẽ (dựng xong mới đổi) → không nháy."""
        old = self.inner; self.inner = f = self.tk.Frame(self.box, bg=VT_COL)
        if old is not None:
            try: old.pack_forget(); old.destroy()
            except Exception: pass
        f.pack(fill="x"); self.cards = {}
        return f

    def _stack(self, force=False):
        """Chồng thẻ: thẻ gập (đã sắp ĐỎ → VÀNG → đang chạy → còn lại) rồi 1 thẻ bung ở cuối (như mẫu 15). Chữ ký không đổi → giữ nguyên."""
        sig = self._sig()
        if not force and sig is not None and sig == self.sig: return
        first = self.sig is None; self.sig = sig; tk = self.tk; n = len(self.items)
        self.cnt.config(text=L(f"Chồng thẻ đổi máy ({n})", f"Machine stack ({n})"))
        self._chips_build(n)
        box = self._swap()
        if not self.items: self._empty(box); return
        vis = self._visible()
        if not vis:
            tk.Label(box, text=L("Không có máy nào khớp.", "No machines match."), font=(FONT, 9), fg=DIM, bg=VT_COL).pack(pady=16); return
        ok = self.open_key if any(it["key"] == self.open_key for it in vis) else vis[0]["key"]
        for it in vis:
            if it["key"] != ok: self._peek(box, it)
        self._big(box, next(it for it in vis if it["key"] == ok))
        if first or time.time() - self.t0 < 15: self.box.after(150, self._show_open)   # lúc mới mở (VPS / VM tải sau): thẻ bung nằm cuối chồng → cuộn vừa đủ cho thấy nó

    def _chips_build(self, n):
        app, tk = self.app, self.tk
        for w in self.chips.winfo_children(): w.destroy()
        if n == 0: return
        items = (("all", L(f"Tất cả {n}", f"All {n}")), ("run", L("Đang chạy", "Running")), ("exp", L("Sắp hết hạn", "Expiring")), ("off", L("Đang tắt", "Off")))
        for i, (k, t) in enumerate(items):
            self.chips.grid_columnconfigure(i, weight=1, uniform="vtc")
            app.btn(self.chips, t, lambda k=k: self._filter(k), "primary" if self.flt == k else "soft", padx=4, pady=3,
                    font=(FONT, 8, "bold")).grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 3, 0))
        try:
            if n > 6 and not self.qbox.winfo_manager(): self.qbox.pack(fill="x", padx=12, pady=(4, 2), after=self.chips)
            elif n <= 6 and self.qbox.winfo_manager(): self.qbox.pack_forget(); self.q = ""; self.qent.delete(0, "end")
        except Exception: pass

    def _filter(self, k):
        self.flt = k; self._stack()

    def _qph(self):
        """Chữ mờ "Tìm máy theo tên…" khi ô tìm trống (không tự focus ô tìm)."""
        try:
            if self.qent.get(): self.qph.place_forget()
            else: self.qph.place(in_=self.qent, x=4, rely=0.5, anchor="w")
        except Exception: pass

    def _query(self):
        q = self.qent.get(); self._qph()
        if q != self.q: self.q = q; self._stack()

    def _empty(self, box):
        """Chưa có máy nào → thẻ mời "Bạn chưa có máy nào — chọn 1 trong 4 dịch vụ" + 4 nút sản phẩm."""
        tk, app = self.tk, self.app
        c = tk.Frame(box, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=16); c.pack(fill="x", pady=(4, 8))
        tk.Label(c, text="☁️", font=("Segoe UI Emoji", 20), fg=ACC, bg=CARD).pack(pady=(14, 0))
        fitwrap(tk.Label(c, text=L("Bạn chưa có máy nào — chọn 1 trong 4 dịch vụ", "You have no machines yet — pick one of 4 services"), font=vt_font("semi", 10),
                         fg=TXT, bg=CARD, justify="center", wraplength=240)).pack(fill="x", padx=14, pady=(4, 8))
        for p in VT_PRODUCTS:
            app.btn(c, p["icon"] + "  " + vt_pname(p), lambda k=p["k"]: vt_go(app, k), "soft", pady=6, font=(FONT, 9, "bold")).pack(fill="x", padx=14, pady=3)
        tk.Frame(c, bg=CARD, height=10).pack()

    # ---------- thẻ gập ----------
    def band(self, it): return BAD if it["lvl"] == 2 else WARN if it["lvl"] == 1 else vt_pcol(vt_prod(it["k"]))

    def _right_txt(self, it):
        """Chữ bên phải thẻ gập: ĐỎ / VÀNG → đếm ngược · đang mở → "Đang mở · còn …" · đang chạy → "còn N ngày" (chấm xanh đã nói đang chạy) · khác → "Đang tắt · còn …"."""
        lt = vt_left_txt(it["left"], it["lvl"])
        if it["lvl"]: return lt
        if it["on"]: return L("Đang mở", "Open") + (f" · {lt}" if lt else "")
        if it["run"]: return lt or it["short"]
        return f"{it['short']} · {lt}" if lt and it["short"] else (it["short"] or lt)

    def _peek(self, parent, it):
        tk = self.tk
        cv = tk.Canvas(parent, height=tk.px(VT_PEEK), bg=VT_COL, highlightthickness=0, cursor="hand2"); cv.pack(fill="x", pady=(0, 5))
        d = {"cv": cv, "it": it, "w": 0}; self.cards[it["key"]] = d
        cv.bind("<Configure>", lambda e, d=d: self._peek_draw(d), add="+")
        cv.bind("<Button-1>", lambda e, k=it["key"]: self.expand(k))
        return d

    def _peek_draw(self, d, force=False):
        cv, it = d["cv"], d["it"]; tk = self.tk
        try: W = cv.winfo_width()
        except Exception: return
        if W < 60 or (W == d["w"] and not force): return
        d["w"] = W; H = int(float(cv.cget("height"))); s = tk.px(4); x = tk.px(12); y = s + (H - s) // 2
        cv.delete("all"); band = self.band(it)
        im = vt_card_img(tk, W, H, tk.px(12), VT_COL, CARD, band, s)
        if im is not None: cv.create_image(0, 0, image=im, anchor="nw"); d["im"] = im
        else: cv.create_rectangle(0, 0, W - 1, H - 1, fill=CARD, outline=LINE); cv.create_rectangle(0, 0, W, s, fill=band, outline="")
        d["rt"] = cv.create_text(W - x, y, text=self._right_txt(it), anchor="e", fill=BAD if it["lvl"] == 2 else WARN if it["lvl"] else DIM, font=vt_font("med", 9))
        bb = cv.bbox(d["rt"]) or (W - x, 0, W - x, 0)
        d["dot"] = cv.create_text(bb[0] - tk.px(4), y, text="●", anchor="e", fill=OK if it["on"] else it["stc"], font=(FONT, 8))
        avail = bb[0] - tk.px(18) - x; fn, fs = vt_font("semi", 10), (FONT, 8)
        t1 = cv.create_text(x, y, text=self.fit(it["name"], fn, max(tk.px(40), int(avail * 0.78))), anchor="w", fill=TXT, font=fn)
        b1 = cv.bbox(t1) or (x, 0, x, 0)
        rest = avail - (b1[2] - b1[0]) - tk.px(6)
        if rest > tk.px(28) and it.get("sub"):
            cv.create_text(b1[2] + tk.px(6), y + 1, text=self.fit("· " + it["sub"], fs, rest), anchor="w", fill=DIM, font=fs)

    # ---------- thẻ bung ----------
    def _big(self, parent, it):
        tk, app = self.tk, self.app; s, m = tk.px(5), tk.px(12)
        cv = tk.Canvas(parent, bg=VT_COL, highlightthickness=0, height=tk.px(120)); cv.pack(fill="x", pady=(0, 6))
        inner = tk.Frame(cv, bg=CARD); wid = cv.create_window(m, s + tk.px(9), window=inner, anchor="nw")
        d = {"cv": cv, "it": it, "inner": inner, "big": True, "anim": None, "bgsz": None}; self.cards[it["key"]] = d
        def lay(e=None):
            try:
                W = cv.winfo_width()
                if W < 60: return
                cv.itemconfigure(wid, width=W - 2 * m)
                H = inner.winfo_reqheight() + s + tk.px(9) + m
                if d["anim"] is None and int(float(cv.cget("height"))) != H: cv.configure(height=H)
                self._big_bg(d)
            except Exception: pass
        d["lay"] = lay
        inner.bind("<Configure>", lay, add="+"); cv.bind("<Configure>", lay, add="+")
        try: self._big_fill(inner, it, d)
        except Exception: log("vt card:", traceback.format_exc())
        if self._anim_key == it["key"]:
            self._anim_key = None; cv.after(10, lambda: self._grow(d, tk.px(VT_PEEK)))
        return d

    def _big_bg(self, d):
        cv, it = d["cv"], d["it"]; tk = self.tk
        try: W, H = cv.winfo_width(), int(float(cv.cget("height")))
        except Exception: return
        if W < 60 or d["bgsz"] == (W, H): return
        d["bgsz"] = (W, H); ring = BAD if it["lvl"] == 2 else WARN if it["lvl"] else SEL_RING
        im = vt_card_img(tk, W, H, tk.px(16), VT_COL, CARD, self.band(it), tk.px(5), ring, tk.ring(2 if it["lvl"] else 1)) if self.sk else None
        cv.delete("bg")
        if im is not None: cv.create_image(0, 0, image=im, anchor="nw", tags=("bg",)); d["im"] = im
        else: cv.create_rectangle(0, 0, W - 1, H - 1, fill=CARD, outline=ring, tags=("bg",)); cv.create_rectangle(0, 0, W, tk.px(5), fill=self.band(it), outline="", tags=("bg",))
        cv.tag_lower("bg")

    def _grow(self, d, h0, n=10):
        """Bung thẻ: cao dần từ cỡ thẻ gập tới cỡ thật trong ~10 khung (chậm dần), xong cuộn tới thẻ."""
        cv, inner = d["cv"], d["inner"]; tk = self.tk; d["anim"] = True
        def step(i):
            try:
                if not cv.winfo_exists(): return
                H1 = inner.winfo_reqheight() + tk.px(5) + tk.px(9) + tk.px(12)
                cv.configure(height=max(1, int(h0 + (H1 - h0) * (1 - (1 - i / n) ** 3)))); self._big_bg(d)
                if i < n: cv.after(16, lambda: step(i + 1)); return
                d["anim"] = None; d["lay"](); cv.after(30, self._show_open)
            except Exception: d["anim"] = None
        step(1)

    def _show_open(self):
        d = next((x for x in self.cards.values() if x.get("big")), None)
        if not d: return
        try:
            self.box.update_idletasks(); cv = self.scv
            full = float(max(1, self.box.winfo_height())); y = d["cv"].winfo_y() + self.inner.winfo_y(); h = d["cv"].winfo_height(); vh = cv.winfo_height()
            if vh < self.tk.px(60) or h < self.tk.px(60):                          # cửa sổ chưa hiện xong → đo lại sau
                if time.time() - self.t0 < 20: self.box.after(250, self._show_open)
                return
            cur = cv.yview()[0] * full; g = self.tk.px(6); ctx = min(int(self.tk.px(VT_PEEK + 5) * 1.5), int(vh * 0.3))
            if y < cur: to = y - g
            elif y + h > cur + vh: to = min(y - g - ctx, y + h + g - vh)            # cuộn vừa đủ thấy trọn thẻ · thẻ cao hơn khung → mép trên thẻ + ~1,5 thẻ gập phía trên
            else: return
            vt_scroll(self.app, cv, max(0.0, min(to, full - vh)) / full)
        except Exception: pass

    def expand(self, key):
        """Bấm thẻ gập → bung thẻ đó (thẻ đang bung tự gập), nhớ trong settings.json."""
        self.open_key = key; self._anim_key = key
        try: prefs({"vt_open": key})
        except Exception: pass
        self._stack(force=True)

    def _cell3(self, it):
        st = (getattr(self.app, "_vt_stats", None) or {}).get(it["pid"]) if it["on"] else None
        if st and (st.get("ping") or st.get("fps")):
            return L("Đường truyền", "Connection"), " · ".join(q for q in ((f"{int(st['ping'])} ms" if st.get("ping") else ""), (f"{int(st['fps'])} FPS" if st.get("fps") else "")) if q)
        return L("Trạng thái", "Status"), (L("Đang mở", "Open") if it["on"] else it["short"])

    def _big_fill(self, inner, it, d):
        tk, app = self.tk, self.app; p = it["p"]; pr = vt_prod(it["k"]); col = vt_pcol(pr); a = it["acts"]
        hr = tk.Frame(inner, bg=CARD); hr.pack(fill="x")
        tk.Label(hr, text=it["name"], font=vt_font("xb", 12), fg=TXT, bg=CARD, anchor="w").pack(side="left", fill="x", expand=True)
        tk.Label(hr, text="● " + (L("Đang mở", "Open") if it["on"] else it["short"]), font=(FONT, 8, "bold"), tint=OK if it["on"] else it["stc"], padx=8, pady=2).pack(side="right")
        tk.Label(inner, text=pr["icon"] + " " + vt_pname(pr) + "  ·  " + vt_psub(pr), font=(FONT, 8), fg=col, bg=CARD, anchor="w").pack(fill="x", pady=(1, 6))
        pv = tk.Canvas(inner, height=tk.px(112), bg=CARD, highlightthickness=0, cursor="hand2" if it["can_open"] else "")
        pv.pack(fill="x")
        def pv_draw(e=None):
            try: W, H = pv.winfo_width(), int(float(pv.cget("height")))
            except Exception: return
            if W < 40: return
            pv.delete("all")
            im = tk.rr(W, H, tk.px(12), CARD, VT_PREV) if self.sk else None
            if im is not None: pv.create_image(0, 0, image=im, anchor="nw"); pv._im = im
            else: pv.create_rectangle(0, 0, W, H, fill=VT_PREV, outline="")
            lg = self._logo(54)
            if lg is not None: pv.create_image(W // 2, H // 2 - tk.px(10), image=lg)
            msg = (L("Đang mở ở khung bên phải  →", "Open in the panel on the right  →") if it["on"] else
                   L("Bấm ▶ Mở máy để điều khiển", "Click ▶ Open machine to control it") if it["can_open"] else it["short"])
            pv.create_text(W // 2, H - tk.px(14), text=msg, fill="#cfe1ff", font=vt_font("med", 9))
            pv.create_oval(tk.px(10), tk.px(10), tk.px(18), tk.px(18), fill=OK if it["on"] else it["stc"], outline="")
        pv.bind("<Configure>", pv_draw, add="+")
        if it["can_open"]: pv.bind("<Button-1>", lambda e: self.open(it))
        info = it["k"] == "vps" and not a.get("more")                             # VPS đang chờ máy / đã kết thúc: chỉ thông tin (như thẻ cũ)
        if not info:                                                               # nút ngay dưới ảnh màn → cột hẹp vẫn thấy ▶ Mở máy không phải cuộn
            b = app.btn(inner, ("▶  " + L("Đang mở", "Open now")) if it["on"] else ("▶  " + L("Mở máy", "Open machine")), lambda: self.open(it), pady=8)
            b.pack(fill="x", pady=(10, 0))
            if it["on"]: b.config(bg="#2fd9a6", fg="#03261b")
            if not it["can_open"]: b.config(state="disabled", bg=LINE)
            acts = self._acts(it)
            for k0 in range(0, len(acts), 3):
                row = tk.Frame(inner, bg=CARD); row.pack(fill="x", pady=(6, 0))
                for j, (lab, fn, en, pop) in enumerate(acts[k0:k0 + 3]):
                    row.grid_columnconfigure(j, weight=1, uniform="vta")
                    bb = app.btn(row, lab, None, "ghost", padx=4, pady=6, font=(FONT, 9, "bold"))
                    bb.config(command=(lambda fn=fn, w=bb: fn(w)) if pop else fn)
                    bb.grid(row=0, column=j, sticky="ew", padx=(0 if j == 0 else 4, 0))
                    if not en: bb.config(state="disabled")
            self._quick_renew(inner, it)
        g = tk.Frame(inner, bg=CARD); g.pack(fill="x", pady=(8, 0))
        for j in (0, 1): g.grid_columnconfigure(j, weight=1, uniform="vtg")
        cells = [(L("Hệ điều hành", "OS"), it["os"]), (L("Cấu hình", "Specs"), it["cfg"]), self._cell3(it), (L("Thời hạn", "Term"), vt_term(it))]
        for i, (cap, val) in enumerate(cells):
            c = tk.Frame(g, bg=VT_CARD2, radius=10); c.grid(row=i // 2, column=i % 2, sticky="nsew", padx=(0, 3) if i % 2 == 0 else (3, 0), pady=3)
            tk.Label(c, text=cap, font=(FONT, 8), fg=DIM, bg=VT_CARD2, anchor="w").pack(fill="x", padx=9, pady=(6, 0))
            v = fitwrap(tk.Label(c, text=val, font=vt_font("semi", 9), fg=(BAD if it["lvl"] == 2 else WARN if it["lvl"] else TXT) if i == 3 else TXT, bg=VT_CARD2,
                                 anchor="w", justify="left", wraplength=110))
            v.pack(fill="x", padx=9, pady=(0, 7))
            if i == 3: d["term"] = v
        for t, c_ in it["note"]:
            if t: fitwrap(tk.Label(inner, text=t, font=(FONT, 8), fg=c_, bg=CARD, anchor="w", justify="left", wraplength=240)).pack(fill="x", pady=(6, 0))
        if it["k"] == "vps" and a.get("prog"):
            try: vps_progress(app, inner, p, a["prog"] == "inst")
            except Exception: log("vt prog:", traceback.format_exc())
        self._copy_row(inner, it)

    def _acts(self, it):
        """Hàng nút của thẻ bung: (chữ, lệnh, bấm được?, lệnh cần nút để bật menu?) — đúng điều kiện như thẻ máy cũ."""
        app = self.app; p = it["p"]; a = it["acts"]; k = it["k"]; out = []
        rn = ("⏱ " + L("Gia hạn", "Renew"), lambda: self.renew(it), True, False)
        mo = (L("Khác ▾", "More ▾"), lambda w: self.more(it, w), True, True)
        if k in ("cp", "real"):
            if a.get("retry"): out.append(("🔁 " + L("Tạo lại", "Retry"), lambda: app.switch_retry(p), True, False))
            if a.get("renew"): out.append(rn)
            if a.get("reboot"): out.append(("⟳ " + L("Khởi động lại", "Restart"), lambda: app.reboot(p), True, False))
            if a.get("more"): out.append(mo)
        elif k == "vps":
            if a.get("renew"): out.append(rn)
            if a.get("power"): out.append(("⏻ " + L("Nguồn", "Power"), lambda: VpsPowerDlg(app, p), bool(a.get("power_ok")), False))
            out.append(mo)
            if a.get("share"):
                nm = str(p.get("label") or (p.get("pc") or {}).get("name") or "VPS GPU")
                out.append(("👥 " + L("Chia sẻ", "Share"), lambda: VpsShareDlg(app, it["pid"], nm), True, False))
            if a.get("report"): out.append(("📋 " + L("Báo admin", "Report"), lambda: VpsReportDlg(app, p), True, False))
        else:
            out.append(("⏱ " + L("Gia hạn", "Renew"), lambda: self.renew(it), bool(a.get("renew")), False))
            out.append(("🔁 " + L("Khởi động lại", "Restart"), lambda: vm_power(app, p, "reset"), bool(a.get("reset")), False))
            out.append(mo)
        return out

    def _quick_renew(self, inner, it):
        """Gia hạn nhanh (#108 · 2.4): "+7 ngày X đ · +30 ngày Y đ" — giá đúng hộp Gia hạn (ctv(per_day) × ngày); bấm → hộp Gia hạn chọn sẵn số ngày."""
        if it["k"] != "cp" or not it["acts"].get("renew"): return
        pr = (VT_RENT["v"] or {}).get("pr") or {}
        if not pr.get("price_ram_gb_day") and not pr.get("price_cpu_day"): return
        tk = self.tk; p = it["p"]; prof = getattr(self.app, "prof", None) or {}
        per = ctv(prof, per_day(pr, int(num(p.get("ram"))), int(num(p.get("cpu"))))); mx = int(num(pr.get("max_days"))) or 90
        q = tk.Frame(inner, bg=CARD); q.pack(fill="x", pady=(8, 0))
        tk.Label(q, text=L("Gia hạn nhanh:", "Quick renew:"), font=(FONT, 8), fg=DIM, bg=CARD).pack(side="left")
        for dd in (7, 30):
            if dd > mx: continue
            lb = tk.Label(q, text=f" +{dd} " + L("ngày", "days") + f" {vnd(per * dd)}", font=(FONT, 8, "bold"), fg=MONEY, bg=CARD, cursor="hand2")
            lb.pack(side="left"); lb.bind("<Button-1>", lambda e, dd=dd: self.renew(it, dd))

    def _copy_row(self, inner, it):
        """⧉ Sao chép mã máy (gửi hỗ trợ cho nhanh)."""
        tk = self.tk; p = it["p"]
        v = (str(p.get("id")) if it["k"] in ("cp", "real") else str((p.get("pc") or {}).get("name") or it["pid"] or "") if it["k"] == "vps"
             else str(p.get("name") or p.get("id") or ""))
        if not v: return
        lb = tk.Label(inner, text="⧉ " + L("Sao chép mã máy", "Copy machine ID"), font=(FONT, 8), fg=DIM, bg=CARD, cursor="hand2", anchor="w")
        lb.pack(fill="x", pady=(8, 0))
        def go(e=None):
            try: self.app.root.clipboard_clear(); self.app.root.clipboard_append(v)
            except Exception: return
            lb.config(text="✓ " + L("Đã chép: ", "Copied: ") + v, fg=OK)
            lb.after(2500, lambda: lb.winfo_exists() and lb.config(text="⧉ " + L("Sao chép mã máy", "Copy machine ID"), fg=DIM))
        lb.bind("<Button-1>", go)

    def _logo(self, size):
        app = self.app; dp = getattr(self.tk, "dp", 1.0)
        try:
            n = min(LOGO_PNG, key=lambda k: abs(k - size * dp)); im = app._logos.get(n)
            if im is None: im = app._logos[n] = self.tk.PhotoImage(master=app.root, data=LOGO_PNG[n], format="png")
            return im
        except Exception: return None

    # ---------- hành động ----------
    def open(self, it):
        app = self.app
        if not it["can_open"] or not it["pid"]: return
        if it["k"] in ("cp", "real"): app.open_machine(it["pid"])
        else: app.open_pc(it["pid"], vm=it["k"] == "vm")

    def renew(self, it, days=None):
        app = self.app; p = it["p"]
        if it["k"] == "vps": return VpsRenewDlg(app, p) if p.get("rental") is not None else None
        if it["k"] == "vm": return VmRenewDlg(app, p)
        if p.get("real_device"): return RealRenewDlg(app, p)
        d = RenewDlg(app, p)
        if days: d.want_days = int(days)
        return d

    def more(self, it, w):
        app = self.app; k = it["k"]
        if k in ("cp", "real"): return app.more(it["p"], w)
        if k == "vps":
            vd = getattr(app, "vps_last", None) or {}
            return vps_more(app, it["p"], w, [o for o in (vd.get("os") or []) if isinstance(o, dict) and o.get("id")], int(num(vd.get("reinstall_max", 2))),
                            pc_maint_msg(getattr(app, "prof", None)), bool(vd.get("cancel")), bool(vd.get("rename")))
        return vm_more(app, it["p"], getattr(app, "vm_last", None), w)

    def menu(self, w):
        """⋯ : tài khoản + mọi lối vào cũ (Thuê máy · Ưu đãi · Tích Blue · Xem tất cả · Giao diện · ngôn ngữ · web · Zalo · Đăng xuất)."""
        app = self.app
        m = self.tk.Menu(app.root, tearoff=0, bg=CARD, fg=TXT, activebackground=ACC, activeforeground="#ffffff", font=(FONT, 10))
        m.add_command(label=str(getattr(app.auth, "email", "") or ""), state="disabled")
        m.add_separator()
        m.add_command(label="🛒 " + L("Thuê máy (4 dịch vụ)…", "Rent a machine (4 services)…"), command=lambda: RentHubDlg(app))
        m.add_command(label="🎁 " + L("Ưu đãi…", "Offers…"), command=lambda: OffersDlg(app))
        if blue_on(): m.add_command(label="💎 " + L("Tích Blue…", "Blue points…"), command=lambda: BlueDlg(app))
        m.add_command(label="▦ " + L("Xem tất cả máy", "View all machines"), command=lambda: app.open_wall())
        m.add_separator()
        m.add_command(label="🔐 " + L("Bảo mật tài khoản…", "Account security…"), command=lambda: SecurityDlg(app))
        m.add_command(label="🎨 " + L("Giao diện…", "Appearance…"), command=lambda: LookDlg(app))
        m.add_command(label="🌐 English" if LANG == "vi" else "🌐 Tiếng Việt", command=lambda: app.set_lang("en" if LANG == "vi" else "vi"))
        m.add_command(label=L("Mở web ↗", "Open website ↗"), command=lambda: webbrowser.open(WEB))
        if getattr(app, "_zl_url", ""): m.add_command(label=L("💬 Nhóm Zalo ↗", "💬 Zalo group ↗"), command=lambda: webbrowser.open(app._zl_url))
        m.add_separator()
        m.add_command(label=L("Đăng xuất", "Log out"), command=app.logout)
        try: m.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())
        finally: m.grab_release()

    # ---------- thanh cảnh báo (#111) + đếm ngược 1 giây ----------
    def _warn_when(self, it, more=0):
        """Dòng 2 của 1 máy trên thanh cảnh báo: "hết hạn sau HH:MM:SS" (đếm từng giây) / "đã hết hạn" · thu gọn: thêm "· +N máy khác"."""
        left = it["left"] if it["left"] is not None else 0
        t = L("đã hết hạn", "has expired") if left <= 0 else L("hết hạn sau ", "expires in ") + vt_hms(left)
        return t + (L(f" · +{more} máy khác", f" · +{more} more") if more else "")

    def _warn_build(self):
        """Ngay dưới Thẻ ví: mỗi máy ≤ 48 giờ 1 dòng "⚠ <tên> hết hạn sau HH:MM:SS — [Gia hạn ngay]" · "Thu gọn" chỉ trong phiên này (không tắt hẳn)."""
        hot = [it for it in self.items if it["lvl"] and it["acts"].get("renew")]
        tk = self.tk
        try: ww = max(tk.px(120), (self.left.winfo_width() if self.left.winfo_width() > 1 else self.col_px()) - tk.px(150))
        except Exception: ww = tk.px(160)
        sig = json.dumps([[it["key"], it["name"], it["lvl"]] for it in hot] + [self.fold, ww // max(1, tk.px(24)) if hot else 0])
        if sig == self._wsig: return
        self._wsig = sig; self._warn_w = ww; app, w = self.app, self.warn
        for c in w.winfo_children(): c.destroy()
        self.warn_lbls = {}
        if not hot:
            w.pack_forget(); return
        col = BAD if any(it["lvl"] == 2 for it in hot) else WARN
        bgc = tk.mix(col, CARD, 0.10) if self.sk else CARD
        box = tk.Frame(w, bg=bgc, highlightbackground=col, highlightthickness=1, radius=14); box.pack(fill="x")
        hd = tk.Frame(box, bg=bgc); hd.pack(fill="x", padx=12, pady=(8, 4))
        tk.Label(hd, text=L(f"{len(hot)} máy sắp hết hạn", f"{len(hot)} machine(s) expiring soon"), font=vt_font("semi", 9), fg=col, bg=bgc).pack(side="left")
        tg = tk.Label(hd, text=L("Mở rộng ▾", "Expand ▾") if self.fold else L("Thu gọn ▴", "Collapse ▴"), font=(FONT, 8), fg=DIM, bg=bgc, cursor="hand2")
        tg.pack(side="right"); tg.bind("<Button-1>", lambda e: self._warn_fold())
        self._warn_more = len(hot) - 1 if self.fold else 0
        fn = vt_font("semi", 9)
        for it in (hot[:1] if self.fold else hot[:6]):
            r = tk.Frame(box, bg=bgc); r.pack(fill="x", padx=12, pady=(0, 7))
            app.btn(r, L("Gia hạn ngay", "Renew now"), lambda it=it: self.renew(it), "danger" if it["lvl"] == 2 else "soft", padx=8, pady=3,
                    font=(FONT, 8, "bold")).pack(side="right", padx=(6, 0))
            tx = tk.Frame(r, bg=bgc); tx.pack(side="left", fill="x", expand=True)      # 2 dòng: "⚠ <tên máy>" · "hết hạn sau HH:MM:SS" (cột hẹp vẫn đọc đủ tên)
            tk.Label(tx, text="⚠ " + self.fit(it["name"], fn, self._warn_w - self.fobj(fn).measure("⚠ ")), font=fn, fg=TXT, bg=bgc, anchor="w").pack(fill="x")
            lb = tk.Label(tx, text=self._warn_when(it, self._warn_more), font=(FONT, 8), fg=BAD if it["lvl"] == 2 else WARN, bg=bgc, anchor="w")
            lb.pack(fill="x")
            self.warn_lbls[it["key"]] = lb
        try: w.pack(fill="x", padx=12, pady=(8, 0), after=self.wal)
        except Exception: pass

    def _warn_fold(self):
        self.fold = not self.fold; self._wsig = None; self._warn_build()

    def _sec(self):
        if not self.alive(): return
        try: self._tick_texts()
        except Exception: log("vt tick:", traceback.format_exc())
        try:
            d = getattr(self.app, "dockp", None)
            if d: d.vt_tick()                                                   # ô máy đang mở: đếm ngược hạn trên thanh thông tin · Ngăn kéo Công cụ
        except Exception: log("vt dock tick:", traceback.format_exc())
        try: self._remind()
        except Exception: log("vt remind:", traceback.format_exc())
        try: self.frm.after(1000, self._sec)
        except Exception: pass

    def _tick_texts(self):
        """1 giây / lần: đếm ngược ở thẻ gập · ô Thời hạn · thanh cảnh báo. Máy đổi mức (vàng → đỏ…) → xếp lại chồng thẻ."""
        relvl = False
        for it in self.items:
            if not it.get("exp") or not it.get("lvl_ok"): continue
            left = left_secs(it["exp"])
            if left > 172800 + 2 and not it["lvl"]: continue
            it["left"] = left
            if vt_level(left) != it["lvl"]: it["lvl"] = vt_level(left); relvl = True
            d = self.cards.get(it["key"])
            if d and d.get("rt") is not None and not d.get("big"):
                t = self._right_txt(it)
                if d["cv"].itemcget(d["rt"], "text") != t:
                    d["cv"].itemconfigure(d["rt"], text=t); bb = d["cv"].bbox(d["rt"])
                    if bb: d["cv"].coords(d["dot"], bb[0] - self.tk.px(4), d["cv"].coords(d["dot"])[1])
            if d and d.get("term") is not None:
                t = vt_term(it)
                if d["term"].cget("text") != t: d["term"].config(text=t)
            lb = self.warn_lbls.get(it["key"])
            if lb is not None:
                t = self._warn_when(it, getattr(self, "_warn_more", 0))
                if lb.cget("text") != t: lb.config(text=t)
        if relvl:
            self.items = vt_sort(self.items); self._stack(); self._warn_build()

    # ---------- nhắc hạn theo mốc (#111) ----------
    def _remind(self, now=None):
        """Tới mốc 48h · 36h · 24h · 18h · 12h · 6h · 3h · 1h · 15 phút trước hạn → hộp nhắc nổi KHÔNG chặn + nháy thanh tác vụ.
           Mỗi mốc của mỗi máy (theo hạn hiện tại — gia hạn xong thì tính lại) chỉ nhắc 1 lần, nhớ trong settings.json "exp_noti".
           Nhiều máy tới mốc cùng lúc → gộp 1 hộp. Trả danh sách máy vừa nhắc."""
        now = time.time() if now is None else now
        if now - getattr(self, "_rm_t", 0.0) < 5: return []
        self._rm_t = now
        due = []
        for it in self.items:
            if not it.get("exp") or not it.get("lvl_ok") or not it["acts"].get("renew"): continue
            m = vt_mark(left_secs(it["exp"]))
            if m: due.append((it, m, f"{it['key']}|{it['exp']}|{m}"))
        if not due: return []
        pf = prefs(); seen = pf.get("exp_noti") if isinstance(pf.get("exp_noti"), dict) else {}
        new = [x for x in due if x[2] not in seen]
        if not new: return []
        seen = {k: v for k, v in seen.items() if now - num(v) < 4 * 86400}           # bỏ mốc cũ hơn 4 ngày cho file gọn
        for _it, _m, k in new: seen[k] = int(now)
        prefs({"exp_noti": seen})
        items = [x[0] for x in new]
        self._notice(items, min(x[1] for x in new), len({x[1] for x in new}) > 1)
        flash_window(self.app.root)
        return items

    def _notice(self, items, m, mixed=False):
        """Hộp nhắc nổi góc dưới trái (KHÔNG chặn bấm chỗ khác): mỗi máy 1 dòng + [Gia hạn] · [Để sau] · tự ẩn sau 3 phút
           (thanh cảnh báo đỏ / vàng dưới Thẻ ví vẫn còn)."""
        app, tk = self.app, self.tk; self._notice_close()
        lv = [vt_level(left_secs(it["exp"])) for it in items]; col = BAD if 2 in lv else WARN
        px = getattr(tk, "px", lambda n: int(n))
        c = self._nt = tk.Frame(app.root, bg=CARD, highlightbackground=col, highlightthickness=2, radius=16, class_="Modal")
        hd = tk.Frame(c, bg=CARD); hd.pack(fill="x", padx=14, pady=(12, 0))
        tk.Label(hd, text="⏰", font=("Segoe UI Emoji", 13), fg=col, bg=CARD).pack(side="left", padx=(0, 8))
        x = tk.Label(hd, text="✕", font=(FONT, 10, "bold"), fg=DIM, bg=CARD, cursor="hand2"); x.pack(side="right")
        x.bind("<Button-1>", lambda e: self._notice_close())
        n = len(items)
        tk.Label(hd, text=L("Máy sắp hết hạn", "Machine expiring soon") if n == 1 else L(f"{n} máy sắp hết hạn", f"{n} machines expiring soon"),
                 font=vt_font("semi", 11), fg=TXT, bg=CARD, anchor="w").pack(side="left", fill="x", expand=True)
        fitwrap(tk.Label(c, text=L("Các máy dưới đây sắp hết hạn — gia hạn để giữ máy và dữ liệu.", "These machines expire soon — renew to keep them and their data.") if mixed
                         else L(f"Còn dưới {vt_mark_txt(m)} — gia hạn để giữ máy và dữ liệu.", f"Less than {vt_mark_txt(m)} left — renew to keep the machine and its data."),
                         font=(FONT, 9), fg=DIM, bg=CARD, anchor="w", justify="left", wraplength=260)).pack(fill="x", padx=14, pady=(4, 0))
        for it, lvl in list(zip(items, lv))[:5]:
            r = tk.Frame(c, bg=CARD); r.pack(fill="x", padx=14, pady=(8, 0))
            app.btn(r, L("Gia hạn", "Renew"), lambda it=it: (self._notice_close(), self.renew(it)), "danger" if lvl == 2 else "soft", padx=10, pady=3,
                    font=(FONT, 8, "bold")).pack(side="right", padx=(8, 0))
            tx = tk.Frame(r, bg=CARD); tx.pack(side="left", fill="x", expand=True)
            tk.Label(tx, text=self.fit(it["name"], vt_font("semi", 9), px(190)), font=vt_font("semi", 9), fg=TXT, bg=CARD, anchor="w").pack(fill="x")
            tk.Label(tx, text=vt_term(it), font=(FONT, 8), fg=BAD if lvl == 2 else WARN, bg=CARD, anchor="w").pack(fill="x")
        if n > 5: tk.Label(c, text=L(f"+{n - 5} máy khác — xem thanh cảnh báo", f"+{n - 5} more — see the warning bar"), font=(FONT, 8), fg=DIM, bg=CARD, anchor="w").pack(fill="x", padx=14, pady=(6, 0))
        bb = tk.Frame(c, bg=CARD); bb.pack(fill="x", padx=14, pady=(10, 12))
        app.btn(bb, L("Để sau", "Later"), self._notice_close, "ghost", padx=12, pady=5, font=(FONT, 9, "bold")).pack(side="right")
        try:
            W = min(px(330), max(px(240), app.root.winfo_width() - px(24)))
            c.place(in_=app.root, x=px(12), rely=1.0, y=-px(12), anchor="sw", width=W); c.lift()
            self._nt_job = c.after(180000, self._notice_close)
        except Exception: log("vt notice:", traceback.format_exc())
        return c

    def _notice_close(self):
        c = getattr(self, "_nt", None); self._nt = None
        if c is not None:
            try: c.destroy()
            except Exception: pass

    # ---------- vùng phải: chào · ưu đãi · Thuê nhanh · phím tắt ----------
    def _build_right(self):
        app, tk, R = self.app, self.tk, self.right
        self.rcv = cv = tk.Canvas(R, bg=BG, highlightthickness=0); sb = tk.Scrollbar(R, orient="vertical", command=cv.yview)
        self.page = pg = tk.Frame(cv, bg=BG); pid_ = cv.create_window((0, 0), window=pg, anchor="nw")
        pg.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")), add="+")
        def fitw(e):
            w = min(e.width - tk.px(28), tk.px(820)); cv.coords(pid_, max(tk.px(14), (e.width - w) // 2), 0); cv.itemconfigure(pid_, width=max(1, w))
        cv.bind("<Configure>", fitw, add="+")
        cv.configure(yscrollcommand=sb.set); cv.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        app.scrollers[str(cv)] = cv; app.scrollers[str(R)] = cv; app.scrollers[str(app.root)] = cv
        hd = tk.Frame(pg, bg=BG); hd.pack(fill="x", padx=8, pady=(16, 0))
        self.hello = tk.Label(hd, text=L("Xin chào 👋", "Hello 👋"), font=vt_font("xb", 17), fg=TXT, bg=BG, anchor="w"); self.hello.pack(fill="x")
        fitwrap(tk.Label(hd, text=L("Bấm 1 thẻ ở cột trái để bung, rồi ▶ Mở máy — máy hiện ngay trong cửa sổ này, cột trái vẫn đổi máy được.",
                                    "Click a card on the left to expand it, then ▶ Open machine — it opens right in this window and you can still switch from the left."),
                         font=(FONT, 9), fg=DIM, bg=BG, anchor="w", justify="left", wraplength=560)).pack(fill="x", pady=(2, 0))
        lk = tk.Frame(pg, bg=BG); lk.pack(fill="x", padx=8, pady=(6, 0))
        for t, fn, c in ((L("🎨 Giao diện", "🎨 Appearance"), lambda: LookDlg(app), ACC), ("🌐 English" if LANG == "vi" else "🌐 Tiếng Việt",
                          lambda: app.set_lang("en" if LANG == "vi" else "vi"), DIM), (L("Mở web ↗", "Open website ↗"), lambda: webbrowser.open(WEB), ACC),
                         (L("Đăng xuất", "Log out"), app.logout, DIM)):
            x = tk.Label(lk, text=t, font=(FONT, 9), fg=c, bg=BG, cursor="hand2"); x.pack(side="left", padx=(0, 14))
            x.bind("<Button-1>", lambda e, fn=fn: fn())
        app.zl_lbl = tk.Label(lk, text=L("💬 Nhóm Zalo ↗", "💬 Zalo group ↗"), font=(FONT, 9), fg=ACC, bg=BG, cursor="hand2"); app._zl_on = False
        app.zl_lbl.bind("<Button-1>", lambda *_: webbrowser.open(app._zl_url) if getattr(app, "_zl_url", "") else None)
        app._paint_site()
        app.tick_slot = tk.Frame(pg, bg=BG); app.tick_slot.pack(fill="x")      # 📣 dòng chữ chạy ưu đãi (mã cũ)
        app.ticker = Ticker(app, app.tick_slot); app._offers_sig = None
        app.promo_bar = tk.Label(pg, text="", font=app.f_s, fg=DIM, bg=BG, cursor="hand2")
        app.promo_bar.bind("<Button-1>", lambda *_: app.toggle_promo()); app._promo_sig = None
        app.wheel_slot = tk.Frame(pg, bg=BG); app.wheel_slot.pack(fill="x", padx=8)
        app._paint_wheel()
        app.offers_slot = tk.Frame(pg, bg=BG); app.offers_slot.pack(fill="x", padx=8)
        app._paint_offers()
        app.list_wrap = tk.Frame(pg, bg=BG, height=1); app.list_wrap.pack(fill="x")
        app._paint_promo()
        self._rent_card(pg)
        self._tips(pg)

    def _hello(self):
        n = self._who(); sig = (n, LANG)
        if sig == self._hsig: return
        self._hsig = sig
        try: self.hello.config(text=L(f"Xin chào, {n} 👋", f"Hello, {n} 👋") if n else L("Xin chào 👋", "Hello 👋"))
        except Exception: pass
        self._wal_draw()

    def _tips(self, pg):
        tk = self.tk
        c = tk.Frame(pg, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=18); c.pack(fill="x", padx=8, pady=(12, 18))
        tk.Label(c, text="⌨  " + L("Phím tắt khi đang dùng máy", "Shortcuts while using a machine"), font=vt_font("semi", 11), fg=TXT, bg=CARD,
                 anchor="w").pack(fill="x", padx=16, pady=(12, 6))
        g = tk.Frame(c, bg=CARD); g.pack(fill="x", padx=16, pady=(0, 14))
        for i, (kk, t) in enumerate(vt_keys()):
            cell = tk.Frame(g, bg=CARD); cell.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 18), pady=3)
            tk.Label(cell, text=kk, font=(FONT, 8, "bold"), tint=ACC, padx=7, pady=1).pack(side="left")
            tk.Label(cell, text=t, font=(FONT, 9), fg=DIM, bg=CARD).pack(side="left", padx=(6, 0))

    def _rent_card(self, pg):
        """Thuê nhanh (#108 · 2.5): 4 tab sản phẩm · CP: Android (chọn sẵn 12) + thời hạn + gói + Tạm tính · 3 tab còn lại: gói chính + giá
           · [Thuê ngay] mở ĐÚNG hộp đặt hàng hiện có, chọn sẵn các lựa chọn."""
        tk = self.tk
        c = tk.Frame(pg, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=18); c.pack(fill="x", padx=8, pady=(14, 0))
        hd = tk.Frame(c, bg=CARD); hd.pack(fill="x", padx=16, pady=(14, 0))
        tk.Label(hd, text=L("Thuê thêm máy", "Rent another machine"), font=vt_font("xb", 14), fg=TXT, bg=CARD, anchor="w").pack(side="left")
        self.rent_stock = tk.Label(hd, text="", font=(FONT, 8, "bold"), fg=DIM, bg=CARD); self.rent_stock.pack(side="right")
        self.rent_tabs = tk.Frame(c, bg=CARD); self.rent_tabs.pack(fill="x", padx=16, pady=(10, 0))
        self.rent_body = tk.Frame(c, bg=CARD); self.rent_body.pack(fill="x", padx=16, pady=(8, 16))
        self._rent_build()

    def _rent_tabs_build(self):
        app = self.app
        for w in self.rent_tabs.winfo_children(): w.destroy()
        for i, p in enumerate(VT_PRODUCTS):
            self.rent_tabs.grid_columnconfigure(i, weight=1, uniform="vtr")
            app.btn(self.rent_tabs, p["icon"] + " " + vt_ptab(p), lambda k=p["k"]: self._rent_set("tab", k), "primary" if p["k"] == self.rent_tab else "soft",
                    padx=4, pady=5, font=(FONT, 9, "bold")).grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0))

    def _rent_set(self, k, v):
        if k == "tab": self.rent_tab = v
        else: self.rs[k] = v
        self._rent_build()

    def _rent_fetch(self, force=False):
        fresh = VT_RENT["v"] is not None and time.time() - VT_RENT["t"] < 300
        if fresh and not force:
            if self._rent_t != VT_RENT["t"]: self._rent_t = VT_RENT["t"]; self._rent_build(); self._stack()
            return
        if VT_RENT["busy"] or (not force and time.time() - VT_RENT["try"] < 30): return
        VT_RENT["busy"] = True; VT_RENT["try"] = time.time()
        def job():
            try: vt_rent_load(self.app, True)
            except Exception: log("vt rent:", traceback.format_exc())
            finally: VT_RENT["busy"] = False
            self.app.ui(lambda: self.alive() and self._rent_fetch())
        threading.Thread(target=job, daemon=True).start()

    def _rent_build(self):
        app, tk, box = self.app, self.tk, self.rent_body
        try:
            if box is None or not box.winfo_exists(): return
        except Exception: return
        for w in box.winfo_children(): w.destroy()
        self._rent_tabs_build()
        v = VT_RENT["v"]; k = self.rent_tab
        if v is None:
            tk.Label(box, text=L("Đang tải bảng giá…", "Loading prices…"), font=(FONT, 10), fg=DIM, bg=CARD).pack(pady=16); return
        prof = getattr(app, "prof", None) or v.get("prof") or {}
        sk = vt_stock(k, v, prof)
        self.rent_stock.config(text=("● " + sk[0]) if sk else "", fg=sk[1] if sk else DIM)
        rows = vt_rows(k, v, prof)
        try:
            if k == "cp": return self._rent_cp(box, v, prof, rows)
        except Exception: log("vt rent cp:", traceback.format_exc())
        if not rows:
            fitwrap(tk.Label(box, text=L("Chưa đọc được gói — bấm Mở trang thuê để xem.", "Plans aren't loaded — open the rental page to see them."), font=(FONT, 9),
                             fg=DIM, bg=CARD, anchor="w", justify="left", wraplength=400)).pack(fill="x", pady=(6, 0))
            return self._rent_foot(box, vt_pname(vt_prod(k)), "", lambda: vt_go(app, k))
        cur = self.rs.get(k) if any(r["id"] == self.rs.get(k) for r in rows) else next((r["id"] for r in rows if r.get("ok")), rows[0]["id"])
        self.rs[k] = cur
        for r in rows[:6]: vt_plan_row(app, box, r, r["id"] == cur, lambda r=r: self._rent_set(k, r["id"])).pack(fill="x", pady=3)
        row = next(r for r in rows if r["id"] == cur)
        lab = (f"{row['spec']} · {row['name']}" if k == "vps" and row.get("spec") else row["name"])
        amt = ((L("từ ", "from ") if row.get("from") else "") + vnd(row["price"]) + (row.get("unit") or "")) if row.get("price") else ""
        self._rent_foot(box, lab, amt, lambda: vt_go(app, k, row))

    def _rent_cp(self, box, v, prof, rows):
        app, tk = self.app, self.tk; pr = v.get("pr") or {}; st = v.get("st") or {}; rs = self.rs
        if not pr or not rows:
            tk.Label(box, text=L("Chưa đọc được bảng giá — bấm Thuê ngay để mở trang thuê.", "Prices aren't loaded — click Rent now to open the rental page."),
                     font=(FONT, 9), fg=DIM, bg=CARD, anchor="w").pack(fill="x", pady=(6, 0))
            return self._rent_foot(box, "Cloud Phone", "", lambda: vt_go(app, "cp"))
        avs = and_list(pr)
        if rs["and"] not in avs: rs["and"] = AND_DEF if AND_DEF in avs else avs[0]
        lo, hi = int(num(pr.get("min_days"))) or 1, int(num(pr.get("max_days"))) or 90
        days = [d for d in VT_DAYS if lo <= d <= hi] or [lo]
        if rs["days"] not in days: rs["days"] = 30 if 30 in days else days[-1]
        self._chip_row(box, L("Hệ điều hành", "Operating system"), [(a, f"Android {a}" + (L(" · Mặc định", " · Default") if a == AND_DEF else "")) for a in avs],
                       rs["and"], lambda a: self._rent_set("and", a))
        self._chip_row(box, L("Thời hạn", "Duration"), [(d, vt_days(d)) for d in days], rs["days"], lambda d: self._rent_set("days", d))
        cur = rs["tier"] if any(r["id"] == rs["tier"] for r in rows) else next((r["id"] for r in rows if r.get("badge")), rows[0]["id"])
        rs["tier"] = cur
        tk.Label(box, text=L("Gói", "Plan"), font=(FONT, 8, "bold"), fg=DIM, bg=CARD, anchor="w").pack(fill="x", pady=(8, 2))
        for r in rows: vt_plan_row(app, box, r, r["id"] == cur, lambda r=r: self._rent_set("tier", r["id"])).pack(fill="x", pady=3)
        row = next(r for r in rows if r["id"] == cur); t = row["t"]
        ands = [a for a in avs if t["ram"] <= and_lim(pr, a)[0] and t["cpu"] <= and_lim(pr, a)[1]]        # như OrderDlg.pick_tier: bản Android không đủ trần → chuyển bản
        av = rs["and"]
        if ands and av not in ands:
            fr = [a for a in ands if not and_why(st, a, t["ram"], t["cpu"])] or ands; av = AND_DEF if AND_DEF in fr else fr[0]
        ar, ac = and_lim(pr, av); cl = lambda x, a, b: max(int(num(a)), min(int(b), x))
        tot = qd_apply(ctv(prof, per_day(pr, cl(t["ram"], pr.get("min_ram"), ar), cl(t["cpu"], pr.get("min_cpu"), ac)) * rs["days"]), "cp", 1)
        pre = {"android": av, "days": rs["days"], "tier": cur}
        self._rent_foot(box, f"{row['name']} · " + vt_days(rs["days"]) + f" · Android {av}", vnd(tot), lambda: vt_go(app, "cp", pre=pre))

    def _chip_row(self, box, title, items, cur, fn):
        tk = self.tk
        tk.Label(box, text=title, font=(FONT, 8, "bold"), fg=DIM, bg=CARD, anchor="w").pack(fill="x", pady=(6, 3))
        r = tk.Frame(box, bg=CARD); r.pack(fill="x")
        for val, lab in items:
            self.app.btn(r, lab, lambda v_=val: fn(v_), "primary" if val == cur else "soft", padx=10, pady=4, font=(FONT, 9, "bold")).pack(side="left", padx=(0, 6), pady=2)

    def _rent_foot(self, box, label, amount, go):
        tk = self.tk
        ft = tk.Frame(box, bg=CARD); ft.pack(fill="x", pady=(12, 0))
        tk.Frame(ft, bg=LINE, height=1).pack(fill="x", pady=(0, 10))
        lf = tk.Frame(ft, bg=CARD); lf.pack(side="left", fill="x", expand=True)
        tk.Label(lf, text=label, font=(FONT, 8), fg=DIM, bg=CARD, anchor="w").pack(fill="x")
        if amount: tk.Label(lf, text=amount, font=vt_font("xb", 15), fg=MONEY, bg=CARD, anchor="w").pack(fill="x")
        self.app.btn(ft, "＋  " + L("Thuê ngay", "Rent now"), go, padx=16, pady=8).pack(side="right")


class RentHubDlg(Dlg):
    """🛒 Thuê máy (#109): 4 sản phẩm đúng thứ tự Cloud Phone → VPS GPU → VPS ảo hoá → Cloud thật (tên · dòng phụ · mô tả · "Từ X đ/ngày" · tồn kho · [Xem gói])
       · thanh tab 4 sản phẩm dính trên cùng (bấm = cuộn mượt tới mục) · mỗi sản phẩm 1 mục: gói chính + giá, bấm mở ĐÚNG trang thuê hiện có
       · "Dịch vụ khác" (Proxy) ở cuối — không làm mất sản phẩm đang có."""
    def __init__(self, app, k=None):
        super().__init__(app, L("Thuê máy", "Rent a machine"), 1000, 820)
        self.k = k if k in [p["k"] for p in VT_PRODUCTS] else "cp"; self.v = None; self.secs = {}; self.cards = {}; self.ncol = 0
        self.tabs = app.tk.Frame(self.win, bg=BG)
        try: self.tabs.pack(side="top", fill="x", padx=18, pady=(4, 6), before=self.body.master.master)
        except Exception: self.tabs.pack(side="top", fill="x")
        self._tabs()
        self.loading(L("Đang tải bảng giá…", "Loading prices…"))
        self.bg(lambda: vt_rent_load(app, True), self._loaded, lambda m: self.loading(m))

    def _tabs(self):
        app = self.app
        for w in self.tabs.winfo_children(): w.destroy()
        for i, p in enumerate(VT_PRODUCTS):
            self.tabs.grid_columnconfigure(i, weight=1, uniform="vtt")
            app.btn(self.tabs, p["icon"] + "  " + vt_pname(p), lambda k=p["k"]: self.go(k), "primary" if p["k"] == self.k else "soft", padx=8, pady=6,
                    font=(FONT, 10, "bold")).grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 6, 0))

    def _loaded(self, v):
        self.v = v or {}; self.clear(); tk, app = self.app.tk, self.app
        prof = getattr(app, "prof", None) or self.v.get("prof") or {}
        hd = tk.Frame(self.body, bg=BG); hd.pack(fill="x", padx=18, pady=(10, 0))
        tk.Label(hd, text=L("Thuê máy", "Rent a machine"), font=vt_font("xb", 20), fg=TXT, bg=BG, anchor="w").pack(fill="x")
        tk.Label(hd, text=L("4 dịch vụ CloudBlue — chọn đúng loại bạn cần", "4 CloudBlue services — pick the one you need"), font=(FONT, 10), fg=DIM, bg=BG,
                 anchor="w").pack(fill="x")
        self.grid = tk.Frame(self.body, bg=BG); self.grid.pack(fill="x", padx=12, pady=(12, 4))
        for p in VT_PRODUCTS: self.cards[p["k"]] = self._card(p, prof)
        self.grid.bind("<Configure>", lambda e: self._lay(), add="+"); self._lay(True)
        for p in VT_PRODUCTS: self.secs[p["k"]] = self._sec(p, prof)
        self._other()
        if self.k != "cp": self.app.root.after(120, lambda: self.alive and self.go(self.k))

    def _lay(self, force=False):
        """Máy tính rộng: 4 cột · hẹp: 2 × 2."""
        try: n = 4 if self.grid.winfo_width() >= self.app.tk.px(860) or (force and self.pw_px >= self.app.tk.px(860)) else 2
        except Exception: n = 2
        if n == self.ncol and not force: return
        self.ncol = n
        for j in range(4): self.grid.grid_columnconfigure(j, weight=1 if j < n else 0, uniform="vtp" if j < n else "")
        for i, p in enumerate(VT_PRODUCTS):
            self.cards[p["k"]].grid(row=i // n, column=i % n, sticky="nsew", padx=6, pady=6)

    def desc(self, p):
        if p["k"] == "vps":
            prod = ((self.v or {}).get("vps") or (None, None))[1]
            ds = vps_texts(prod)[1] if prod else ""
            if ds: return ds if len(ds) <= 110 else ds[:108].rstrip() + "…"
        return vt_pdesc(p)

    def fits(self, p):
        """2–3 gạch "Phù hợp cho…" — chỉ lấy từ mô tả / đặc điểm đang có (gói Cloud Phone · cấu hình VPS GPU), không bịa."""
        v = self.v or {}
        if p["k"] == "cp":
            out = []
            for t in tiers_list(v.get("site") or {}):
                for f in t.get("fit") or []:
                    if f and f not in out: out.append(f)
            return out[:3]
        if p["k"] == "vps":
            prod = (v.get("vps") or (None, None))[1]
            return vps_texts(prod)[2][:3] if prod else []
        return []

    def _card(self, p, prof):
        tk, app = self.app.tk, self.app; k = p["k"]; col = vt_pcol(p); sel = k == self.k
        c = tk.Frame(self.grid, bg=CARD, highlightbackground=SEL_RING if sel else LINE, highlightthickness=2 if sel else 1, radius=16, cursor="hand2")
        st = tk.Canvas(c, height=tk.px(5), bg=CARD, highlightthickness=0); st.pack(fill="x", padx=16, pady=(12, 0))
        st.bind("<Configure>", lambda e, st=st, col=col: (st.delete("all"), st.create_rectangle(0, 0, e.width, e.height, fill=col, outline="")), add="+")
        top = tk.Frame(c, bg=CARD); top.pack(fill="x", padx=16, pady=(10, 0))
        tk.Label(top, text=p["icon"], font=("Segoe UI Emoji", 20), bg=CARD, fg=col).pack(side="left")
        sk = vt_stock(k, self.v, prof)
        if sk: tk.Label(top, text="● " + sk[0], font=(FONT, 8, "bold"), tint=sk[1], padx=8, pady=2).pack(side="right")
        tk.Label(c, text=vt_pname(p), font=vt_font("xb", 14), fg=TXT, bg=CARD, anchor="w").pack(fill="x", padx=16, pady=(6, 0))
        tk.Label(c, text=vt_psub(p), font=(FONT, 9), fg=col, bg=CARD, anchor="w").pack(fill="x", padx=16)
        fitwrap(tk.Label(c, text=self.desc(p), font=(FONT, 9), fg=DIM, bg=CARD, anchor="nw", justify="left", wraplength=200, height=3)).pack(fill="x", padx=16, pady=(6, 0))
        f = vt_from(k, self.v, prof)
        tk.Label(c, text=(L("Từ ", "From ") + vnd(f) + L("/ngày", "/day")) if f else L("Xem giá trong trang thuê", "See prices inside"), font=vt_font("semi", 12),
                 fg=MONEY, bg=CARD, anchor="w").pack(fill="x", padx=16, pady=(8, 0))
        app.btn(c, L("Xem gói", "View plans"), lambda: vt_go(app, k), padx=14, pady=6, font=(FONT, 9, "bold")).pack(anchor="w", padx=16, pady=(10, 14))
        vt_bind(c, lambda: self.go(k))
        return c

    def _sec(self, p, prof):
        tk, app = self.app.tk, self.app; k = p["k"]; col = vt_pcol(p)
        s = tk.Frame(self.body, bg=BG); s.pack(fill="x", padx=12, pady=(20, 0))
        hd = tk.Frame(s, bg=BG); hd.pack(fill="x", padx=6)
        tk.Label(hd, text=p["icon"], font=("Segoe UI Emoji", 16), bg=BG, fg=col).pack(side="left", padx=(0, 8))
        tx = tk.Frame(hd, bg=BG); tx.pack(side="left", fill="x", expand=True)
        tk.Label(tx, text=vt_pname(p), font=vt_font("xb", 14), fg=TXT, bg=BG, anchor="w").pack(fill="x")
        tk.Label(tx, text=vt_psub(p) + " — " + self.desc(p), font=(FONT, 9), fg=DIM, bg=BG, anchor="w").pack(fill="x")
        app.btn(hd, L("Mở trang thuê  →", "Open rental page  →"), lambda: vt_go(app, k), padx=12, pady=6, font=(FONT, 9, "bold")).pack(side="right")
        fs = self.fits(p)
        if fs:
            tk.Label(s, text=L("Phù hợp cho:", "Good for:"), font=(FONT, 8, "bold"), fg=DIM, bg=BG, anchor="w").pack(fill="x", padx=(46, 6), pady=(6, 0))
            for b in fs: tk.Label(s, text="•  " + str(b), font=(FONT, 9), fg=TXT, bg=BG, anchor="w").pack(fill="x", padx=(52, 6))
        box = tk.Frame(s, bg=BG); box.pack(fill="x", pady=(8, 0))
        rows = vt_rows(k, self.v, prof)
        if not rows:
            tk.Label(box, text=L("Chưa có gói nào mở bán — quay lại sau nhé.", "No plans on sale yet — check back later."), font=(FONT, 9), fg=DIM, bg=BG,
                     anchor="w").pack(fill="x", padx=6)
        for r in rows[:8]:
            vt_plan_row(app, box, r, False, lambda r=r: vt_go(app, k, r, pre={"tier": r["id"]} if k == "cp" else None)).pack(fill="x", padx=6, pady=3)
        return s

    def _other(self):
        """Dịch vụ khác (Proxy) — sản phẩm thứ 5 trên web: không nằm trong 4 mục chính nhưng không mất lối vào."""
        tk, app = self.app.tk, self.app
        s = tk.Frame(self.body, bg=BG); s.pack(fill="x", padx=12, pady=(24, 16))
        tk.Label(s, text=L("Dịch vụ khác", "Other services"), font=vt_font("semi", 11), fg=DIM, bg=BG, anchor="w").pack(fill="x", padx=6)
        c = tk.Frame(s, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=14); c.pack(fill="x", padx=6, pady=(6, 0))
        r = tk.Frame(c, bg=CARD); r.pack(fill="x", padx=14, pady=10)
        tk.Label(r, text="🌐", font=("Segoe UI Emoji", 14), bg=CARD, fg=ACC).pack(side="left", padx=(0, 10))
        tx = tk.Frame(r, bg=CARD); tx.pack(side="left", fill="x", expand=True)
        tk.Label(tx, text=L("Proxy riêng", "Private proxy"), font=vt_font("semi", 10), fg=TXT, bg=CARD, anchor="w").pack(fill="x")
        tk.Label(tx, text=L("Proxy dân cư — mua trên web, gắn cho từng máy ở Công cụ › Proxy riêng của máy.",
                            "Residential proxies — buy on the website, attach one to each machine in Tools › Machine proxy."), font=(FONT, 8), fg=DIM, bg=CARD,
                 anchor="w").pack(fill="x")
        app.btn(r, L("Mở trên web ↗", "Open on the website ↗"), lambda: webbrowser.open(WEB.rstrip("/") + "/#proxy-dan-cu"), "soft", padx=12, pady=6,
                font=(FONT, 9, "bold")).pack(side="right")

    def go(self, k):
        """Bấm tab / thẻ sản phẩm → chọn + cuộn mượt tới mục của sản phẩm đó."""
        self.k = k; self._tabs()
        for kk, c in self.cards.items():
            try: c.configure(highlightbackground=SEL_RING if kk == k else LINE, highlightthickness=2 if kk == k else 1)
            except Exception: pass
        sec = self.secs.get(k); cv = self.app.scrollers.get(str(self.win))
        if sec is None or cv is None: return
        try:
            self.body.update_idletasks()
            vt_scroll(self.app, cv, max(0, sec.winfo_y() - 8) / float(max(1, self.body.winfo_height())))
        except Exception: pass


# ---------------------------------------------------------------- 🧰 NGĂN KÉO CÔNG CỤ (12/12a · #108 · SPEC mục 2.7 + phần PC) — cột phải 296dp cạnh ô máy
VT_DRAW_W = 296
VT_TOOL_GROUPS = (("screen", "Màn hình", "Screen"), ("audio", "Âm thanh", "Sound"), ("keys", "Bàn phím & chữ", "Keyboard & text"),
                  ("files", "Tệp & ứng dụng", "Files & apps"), ("win", "Cửa sổ / Tab", "Windows / tabs"), ("machine", "Máy", "Machine"),
                  ("net", "Kết nối", "Connection"), ("auto", "Tự động (macro)", "Automation (macro)"))
VT_K_PHONE, VT_K_ALL, VT_K_CP, VT_K_PC = ("cp", "real"), ("cp", "real", "vps", "vm"), ("cp",), ("vps", "vm")
VT_QUICK = {"phone": ("back", "home", "recents", "paste", "shot", "full"), "pc": ("pc:back", "win", "pc:recents", "alttab", "paste", "full")}
VT_SHORT = {"paste": ("Dán chữ", "Paste"), "shot": ("Chụp màn", "Screenshot"), "full": ("Toàn màn", "Full screen"), "win": ("Windows", "Windows"),
            "pc:recents": ("Win+Tab", "Win+Tab"), "recents": ("Đa nhiệm", "Recents")}
VT_NO_RECENT = ("close", "undock", "list", "minfo")


def vt_tools():
    """Mọi công cụ của Ngăn kéo: (khoá, icon, chữ Việt, chữ Anh, nhóm, loại máy dùng được, việc, phím tắt).
       việc: ("v", k) = cửa sổ máy làm như bấm nút k trên thanh công cụ (IPC "tool") · ("t", thẻ) = trang Công cụ đúng thẻ · ("a", tên) = việc của app.
       Phủ ĐỦ TOOLS · REAL_TOOLS · PC_TOOLS · ToolsDlg.TABS + hành động máy; loại máy đúng như bây giờ (bài kiểm test_pc_vtx2 đếm)."""
    P, A, C, X = VT_K_PHONE, VT_K_ALL, VT_K_CP, VT_K_PC
    return (
        ("rotate", "⟳", "Xoay màn", "Rotate screen", "screen", P, ("v", "rotate"), ""),
        ("full", "⛶", "Toàn màn hình", "Full screen", "screen", A, ("v", "full"), "F11"),
        ("quality", "◐", "Chất lượng hình", "Picture quality", "screen", A, ("v", "quality"), ""),
        ("fps", "🎞", "Khung hình / giây", "Frame rate", "screen", X, ("v", "fps"), ""),
        ("shot", "📷", "Chụp màn hình", "Screenshot", "screen", P, ("v", "shot"), ""),
        ("hide", "▭", "Ẩn / hiện thanh công cụ", "Hide / show the toolbar", "screen", A, ("v", "hide"), "F10"),
        ("tab:screen", "📐", "Độ phân giải · độ rộng nhỏ nhất…", "Resolution · smallest width…", "screen", P, ("t", "screen"), ""),
        ("audio", "🔊", "Âm lượng", "Volume", "audio", P, ("v", "audio"), ""),
        ("mute", "🔇", "Tắt / bật tiếng", "Mute / unmute", "audio", P, ("v", "mute"), ""),
        ("paste", "📋", "Dán chữ từ máy tính", "Paste text from this PC", "keys", A, ("v", "paste"), "Ctrl+V"),
        ("copy", "📤", "Copy chữ từ máy ra máy tính", "Copy text from phone to PC", "keys", A, ("v", "copy"), "Ctrl+Shift+C"),
        ("back", "◁", "Quay lại", "Back", "keys", P, ("v", "back"), ""),
        ("home", "○", "Màn chính", "Home", "keys", P, ("v", "home"), ""),
        ("recents", "▢", "Đa nhiệm", "Recent apps", "keys", P, ("v", "recents"), ""),
        ("pc:back", "⎋", "Esc", "Esc", "keys", X, ("v", "back"), ""),
        ("win", "⊞", "Phím Windows", "Windows key", "keys", X, ("v", "win"), ""),
        ("pc:recents", "▦", "Win+Tab", "Win+Tab", "keys", X, ("v", "recents"), ""),
        ("alttab", "⇆", "Alt+Tab", "Alt+Tab", "keys", X, ("v", "alttab"), ""),
        ("taskmgr", "📊", "Task Manager", "Task Manager", "keys", X, ("v", "taskmgr"), "Ctrl+Shift+Esc"),
        ("tools", "🧰", "Trang Công cụ đầy đủ", "Full Tools page", "files", P, ("a", "tools"), ""),
        ("tab:install", "📦", "Cài app (APK / link) · gửi tệp", "Install apps (APK / link) · send files", "files", P, ("t", "install"), ""),
        ("tab:store", "🛍", "Kho app", "App store", "files", C, ("t", "store"), ""),
        ("tab:apps", "📱", "Ứng dụng trong máy", "Apps on the machine", "files", P, ("t", "apps"), ""),
        ("tab:clone", "🧬", "Clone tab (chạy nhiều bản 1 app)", "Clone tab (run an app several times)", "files", C, ("t", "clone"), ""),
        ("tab:root", "🔓", "Root theo app", "Root per app", "files", C, ("t", "root"), ""),
        ("winmini", "🗗", "Thu nhỏ tab", "Mini window tab", "win", P, ("v", "winmini"), ""),
        ("wintile", "▤", "Sắp xếp tab", "Tile tabs", "win", P, ("v", "wintile"), ""),
        ("swr", "↕", "Dải vuốt chuyển máy", "Swipe switcher strip", "win", A, ("v", "swr"), "Alt+PgUp/PgDn"),
        ("undock", "⧉", "Mở cửa sổ riêng", "Open in its own window", "win", A, ("a", "undock"), ""),
        ("close", "✕", "Đóng máy này (máy vẫn chạy)", "Close this machine (it keeps running)", "win", A, ("a", "close"), ""),
        ("renew", "⏱", "Gia hạn máy này", "Renew this machine", "machine", A, ("a", "renew"), ""),
        ("upgrade", "⬆", "Nâng cấp RAM / CPU", "Upgrade RAM / CPU", "machine", C, ("a", "upgrade"), ""),
        ("switch", "🔁", "Đổi Android / máy chủ", "Change Android / server", "machine", C, ("a", "switch"), ""),
        ("fpsdlg", "🎞", "Đổi FPS của máy", "Change the machine's FPS", "machine", C, ("a", "fpsdlg"), ""),
        ("reboot", "⟳", "Khởi động lại", "Restart", "machine", P, ("a", "reboot"), ""),
        ("power", "⏻", "Nguồn (bật · tắt · khởi động lại)", "Power (on · off · restart)", "machine", ("vps",), ("a", "power"), ""),
        ("vmreset", "⟳", "Khởi động lại", "Restart", "machine", ("vm",), ("a", "vmreset"), ""),
        ("tab:more", "⚙", "Khác: mở link, GPS, nút nguồn…", "More: open link, GPS, power key…", "machine", P, ("t", "more"), ""),
        ("more", "⋯", "Tuỳ chọn khác của máy…", "More machine options…", "machine", A, ("a", "more"), ""),
        ("minfo", "ℹ", "Thông tin máy", "Machine info", "machine", A, ("a", "minfo"), ""),
        ("list", "☰", "Về danh sách máy", "Back to the machine list", "machine", A, ("a", "list"), ""),
        ("info", "📈", "Thông số kết nối", "Connection stats", "net", A, ("v", "info"), "F3"),
        ("reload", "↻", "Tải lại hình", "Reload the picture", "net", A, ("v", "reload"), "F5"),
        ("keep", "🔗", "Giữ kết nối máy vừa rời 5 phút", "Keep the last phone connected 5 min", "net", P, ("v", "keep"), ""),
        ("tab:proxy", "🌐", "Proxy riêng của máy", "Machine proxy", "net", C, ("t", "proxy"), ""),
        ("macro", "🖱", "Auto click · macro", "Auto click · macro", "auto", A, ("v", "macro"), ""),
    )


class VtDrawer:
    """🧰 Ngăn kéo Công cụ (12/12a · #108 · mục 2.7): cột phải 296dp cạnh các ô máy (DockPanel) · gập được (nhớ settings.json "vt_drawer") ·
       trượt mượt bằng place() + after(16) ~10 khung, chậm dần. Tác động lên máy ĐANG CHỌN trong DockPanel: công cụ của cửa sổ máy qua IPC "tool" ·
       trang Công cụ đúng thẻ · việc của app (gia hạn, nâng cấp, đổi Android, khởi động lại…). Ô "Tìm công cụ…" so bỏ dấu, KHÔNG tự focus ·
       "Hay dùng" 4 công cụ gần nhất (settings.json "vt_recent") · 6 công cụ nhanh · nhóm có nhãn · phím tắt · trạng thái Bật / Tắt của công tắc."""
    fobj = VtHome.fobj
    fit = VtHome.fit

    def __init__(self, dock):
        self.dock = dock; self.app = app = dock.app; self.tk = tk = app.tk
        self.px = getattr(tk, "px", lambda n: int(n)); dp = getattr(tk, "dp", 1.0)
        self.w = int(VT_DRAW_W * dp); self.hw = self.px(26)
        self.on = prefs().get("vt_drawer", True) is not False
        self.shown = False; self.q = ""; self.sig = None; self.anim = None; self.inner = None; self._fo = {}
        f = dock.frame
        self.frm = tk.Frame(f, bg=VT_COL, highlightbackground=LINE, highlightthickness=1)
        self.hdl = tk.Canvas(f, width=self.hw, bg=VT_COL, highlightthickness=0, cursor="hand2")
        self.hdl.bind("<Configure>", lambda e: self._hdl_draw(), add="+")
        self.hdl.bind("<Button-1>", lambda e: self.toggle(True))
        self._build()

    def pad(self): return self.w + self.px(10) if self.on else self.hw + self.px(6)

    # ---------- khung ----------
    def _build(self):
        tk, app, f = self.tk, self.app, self.frm
        hd = tk.Frame(f, bg=VT_COL); hd.pack(fill="x", padx=12, pady=(10, 0))
        app.btn(hd, "›", lambda: self.toggle(False), "ghost", padx=10, pady=1, font=(FONT, 11, "bold")).pack(side="right")
        tk.Label(hd, text="🧰 " + L("Công cụ", "Tools"), font=vt_font("xb", 12), fg=TXT, bg=VT_COL, anchor="w").pack(side="left")
        self.who = tk.Label(f, text="", font=(FONT, 8), fg=DIM, bg=VT_COL, anchor="w"); self.who.pack(fill="x", padx=14, pady=(2, 0))
        qb = tk.Frame(f, bg=VT_COL); qb.pack(fill="x", padx=12, pady=(8, 6))
        self.qent = tk.Entry(qb, font=(FONT, 10), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat")
        self.qent.pack(fill="x", ipady=4)
        self.qent.bind("<KeyRelease>", lambda e: self._query(), add="+")
        try: qbg = self.qent.cget("bg")
        except Exception: qbg = CARD
        self.qph = tk.Label(qb, text="🔎  " + L("Tìm công cụ…", "Search tools…"), font=(FONT, 9), fg=DIM, bg=qbg, cursor="xterm")
        self.qph.bind("<Button-1>", lambda e: self.qent.focus_set())
        self.qent.bind("<Configure>", lambda e: self._qph(), add="+")
        wrap = tk.Frame(f, bg=VT_COL); wrap.pack(fill="both", expand=True)
        self.cv = cv = tk.Canvas(wrap, bg=VT_COL, highlightthickness=0)
        self.box = tk.Frame(cv, bg=VT_COL); bid = cv.create_window((0, 0), window=self.box, anchor="nw")
        self.box.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")), add="+")
        cv.bind("<Configure>", lambda e: cv.itemconfigure(bid, width=e.width), add="+")
        cv.pack(fill="both", expand=True)
        app.scrollers[str(cv)] = cv; app.scrollers[str(f)] = cv

    def _qph(self):
        try:
            if self.qent.get(): self.qph.place_forget()
            else: self.qph.place(in_=self.qent, x=4, rely=0.5, anchor="w")
        except Exception: pass

    def _query(self):
        q = self.qent.get(); self._qph()
        if q != self.q: self.q = q; self.render()

    def _hdl_show(self):
        self.hdl.place(relx=1.0, x=0, y=0, relheight=1.0, width=self.hw, anchor="ne")
        try: self.hdl.tk.call("raise", self.hdl._w)                       # Canvas.lift() là nâng hình vẽ — nâng chính ô vẽ phải gọi thẳng lệnh raise
        except Exception: pass

    def _hdl_draw(self):
        cv = self.hdl
        try: W, H = cv.winfo_width(), cv.winfo_height()
        except Exception: return
        if W < 4 or H < 40: return
        cv.delete("all")
        cv.create_line(1, 0, 1, H, fill=LINE)
        cv.create_text(W // 2, self.px(18), text="‹", fill=ACC, font=(FONT, 13, "bold"))
        cv.create_text(W // 2, H // 2, text="🧰  " + L("Công cụ", "Tools"), angle=90, fill=ACC, font=vt_font("semi", 9))

    def show(self, want):
        """DockPanel gọi (mở / đóng máy, đổi máy chọn, toàn màn): hiện / ẩn ngăn kéo (hoặc dải gập) và vẽ lại nếu cần."""
        if not want:
            if self.shown:
                self.shown = False
                for w in (self.frm, self.hdl):
                    try: w.place_forget()
                    except Exception: pass
            return
        if not self.shown:
            self.shown = True
            if self.on: self.frm.place(relx=1.0, x=0, y=0, relheight=1.0, width=self.w, anchor="ne"); self.frm.lift()
            else: self._hdl_show()
        self.render()

    def toggle(self, on=None):
        """Mở / gập ngăn kéo: vùng máy chừa chỗ trước (đổi cỡ màn máy 1 lần) rồi ngăn kéo trượt vào · gập: trượt ra rồi trả chỗ."""
        on = (not self.on) if on is None else bool(on)
        if on == self.on or not self.shown: return
        self.on = on
        try: prefs({"vt_drawer": on})
        except Exception: pass
        if on:
            self.hdl.place_forget(); self.dock._relabel(); self.dock._place()
            self.frm.place(relx=1.0, x=self.w, y=0, relheight=1.0, width=self.w, anchor="ne"); self.frm.lift()
            self.sig = None; self.render(); self._slide(self.w, 0)
        else:
            def done():
                try: self.frm.place_forget()
                except Exception: pass
                if self.shown and not self.on: self._hdl_show()
                self.dock._relabel(); self.dock._place()
            self._slide(0, self.w, done)

    def _slide(self, a, b, done=None, n=10):
        if self.anim is not None:
            try: self.frm.after_cancel(self.anim)
            except Exception: pass
            self.anim = None
        def step(i):
            self.anim = None
            try:
                self.frm.place_configure(x=int(round(a + (b - a) * (1 - (1 - i / n) ** 3))))
                if i < n: self.anim = self.frm.after(16, lambda: step(i + 1)); return
            except Exception: pass
            if done: done()
        step(1)

    # ---------- dữ liệu ----------
    def _item(self, s):
        vt = getattr(self.app, "vt", None)
        if s is None or vt is None or not vt.alive(): return None
        return next((x for x in vt.items if x.get("pid") == s.pid), None)

    def _kind(self, s, it):
        if it is not None: return it["k"]
        if s is None: return "cp"
        if s.pc: return "vps"
        return "real" if (self.dock._row(s.pid) or {}).get("real_device") else "cp"

    def _p(self, s, it):
        return (it or {}).get("p") or (self.dock._row(s.pid) if s is not None else None) or {}

    def _en(self, key, it, p):
        """Bấm được không — đúng điều kiện như menu / thẻ máy cũ (máy khoá, đang đổi Android, đã hết hạn…)."""
        app = self.app; a = (it or {}).get("acts") or {}
        role = (getattr(app, "prof", None) or {}).get("role")
        act = p.get("status") == "active"
        if key.startswith("tab:") or key == "tools": return act and (not p.get("locked") or role == "admin")
        if key == "renew": return bool(a.get("renew")) if it is not None else True
        if key == "upgrade": return act and not p.get("locked") and not p.get("is_free") and p.get("pending_ram") is None
        if key in ("switch", "fpsdlg"):
            try: sw = app.switching(p)
            except Exception: sw = False
            return act and not p.get("locked") and not sw
        if key == "reboot": return bool(a.get("reboot")) if it is not None else act
        if key == "power": return bool(a.get("power")) and bool(a.get("power_ok"))
        if key == "vmreset": return bool(a.get("reset"))
        if key == "more": return bool(a.get("more")) if it is not None else True
        return True

    def _state(self, key, pf, kind):
        """Chữ trạng thái bên phải dòng: công tắc → (Bật / Tắt, True / False) · mức đang chọn → (chữ, None) · không có → None."""
        pc = kind in VT_K_PC
        if key == "hide": on = not pf.get("bar_hidden")
        elif key == "swr": on = pf.get("swr_on", True) is not False
        elif key == "keep": on = pf.get("keep_alive", True) is not False
        elif key == "info": on = bool(pf.get("info"))
        elif key == "mute": on = pf.get("audio_on", True) is not False
        elif key == "quality":
            q = pf.get("pcq" if pc else "q", "auto")
            return (T(dict(PC_QUALITIES if pc else QUALITIES).get(q, QUALITIES[0][1])), None)
        elif key == "fps" and pc:
            f = int(num(pf.get("pcf")))
            return ((f"{f} FPS" if f else L("Theo mức nét", "Per quality")), None)
        else: return None
        return (L("Bật", "On") if on else L("Tắt", "Off"), on)

    # ---------- vẽ ----------
    def render(self, force=False):
        """Vẽ lại khi đổi máy chọn / loại máy / chữ tìm / trạng thái công tắc / "Hay dùng" (so chữ ký — không nháy)."""
        if not self.shown or not self.on: return
        s = self.dock.cur; it = self._item(s); kind = self._kind(s, it); p = self._p(s, it); pf = prefs()
        tools = [t for t in vt_tools() if kind in t[5]]
        en = {t[0]: self._en(t[0], it, p) for t in tools}
        st = {t[0]: self._state(t[0], pf, kind) for t in tools}
        rec = [k for k in (pf.get("vt_recent") or []) if isinstance(k, str)]
        sig = json.dumps([s.pid if s else None, s.name if s else "", kind, self.q, en, st, rec, LANG], default=str, sort_keys=True)
        if not force and sig == self.sig: return
        self.sig = sig; tk, app = self.tk, self.app
        self.who.config(text=(L("Đang chỉnh: ", "For: ") + s.name + " · " + vt_pname(vt_prod(kind))) if s is not None else L("Chưa mở máy nào", "No machine open"))
        old = self.inner; self.inner = box = tk.Frame(self.box, bg=VT_COL)
        by = {t[0]: t for t in tools}
        q = vt_fold(self.q).strip()
        if q:
            gl = {g[0]: L(g[1], g[2]) for g in VT_TOOL_GROUPS}
            hit = [t for t in tools if q in vt_fold(" ".join((t[2], t[3], gl.get(t[4], ""), t[7])))]
            if not hit: tk.Label(box, text=L("Không thấy công cụ nào.", "No tools match."), font=(FONT, 9), fg=DIM, bg=VT_COL).pack(pady=16)
            else: self._card(box, hit, en, st)
        else:
            rc = [by[k] for k in rec if k in by and k not in VT_NO_RECENT][:4]
            if rc:
                self._label(box, L("Hay dùng", "Recently used"))
                g = tk.Frame(box, bg=VT_COL); g.pack(fill="x", padx=12, pady=(0, 4))
                for i, t in enumerate(rc):
                    g.grid_columnconfigure(i % 2, weight=1, uniform="vtr")
                    b = app.btn(g, t[1] + " " + self.fit(self._short(t), (FONT, 8, "bold"), self.px(100)), None, "soft", padx=6, pady=4, font=(FONT, 8, "bold"))
                    b.config(command=(lambda t=t, b=b: self.run(t, b)))
                    if not en.get(t[0]): b.config(state="disabled")
                    b.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0 if i % 2 == 0 else 4, 0), pady=2)
            self._quick(box, [by[k] for k in VT_QUICK["pc" if kind in VT_K_PC else "phone"] if k in by], en)
            for gk, gv, ge in VT_TOOL_GROUPS:
                rows = [t for t in tools if t[4] == gk]
                if not rows: continue
                self._label(box, L(gv, ge)); self._card(box, rows, en, st)
            self._label(box, L("Phím tắt (khi đang bấm vào màn máy)", "Shortcuts (while the machine screen has focus)"))
            c = tk.Frame(box, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=12); c.pack(fill="x", padx=12, pady=(0, 12))
            for k_, d_ in vt_keys():
                r = tk.Frame(c, bg=CARD); r.pack(fill="x", padx=10, pady=(5, 0))
                tk.Label(r, text=k_, font=(FONT, 8, "bold"), tint=ACC, padx=6, pady=1).pack(side="left")
                tk.Label(r, text=d_, font=(FONT, 8), fg=TXT, bg=CARD, anchor="w").pack(side="left", fill="x", expand=True, padx=(8, 0))
            tk.Frame(c, bg=CARD, height=6).pack()
        box.pack(fill="x")
        if old is not None:
            try: old.destroy()
            except Exception: pass

    def _short(self, t):
        v = VT_SHORT.get(t[0])
        return L(v[0], v[1]) if v else L(t[2], t[3])

    def _label(self, box, text):
        self.tk.Label(box, text=text.upper(), font=vt_font("semi", 8), fg=DIM, bg=VT_COL, anchor="w").pack(fill="x", padx=14, pady=(10, 4))

    def _quick(self, box, tl, en):
        """6 công cụ nhanh (lưới 3 × 2): điện thoại Quay lại · Màn chính · Đa nhiệm · Dán chữ · Chụp màn · Toàn màn — máy PC: Esc · Windows · Win+Tab · Alt+Tab · Dán chữ · Toàn màn."""
        tk = self.tk
        g = tk.Frame(box, bg=VT_COL); g.pack(fill="x", padx=12, pady=(6, 0))
        for i, t in enumerate(tl):
            g.grid_columnconfigure(i % 3, weight=1, uniform="vtq")
            ok = en.get(t[0], True)
            c = tk.Frame(g, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=12, cursor="hand2" if ok else "")
            c.grid(row=i // 3, column=i % 3, sticky="nsew", padx=(0 if i % 3 == 0 else 5, 0), pady=(0, 5))
            a = tk.Label(c, text=t[1], font=("Segoe UI Emoji", 12), fg=ACC if ok else DIM, bg=CARD); a.pack(pady=(7, 0))
            b = tk.Label(c, text=self.fit(self._short(t), (FONT, 8), self.px(80)), font=(FONT, 8), fg=TXT if ok else DIM, bg=CARD); b.pack(pady=(0, 7))
            if ok: vt_bind(c, lambda t=t, c=c: self.run(t, c)); self._hover(c, (c, a, b))

    def _card(self, box, rows, en, st):
        tk = self.tk
        c = tk.Frame(box, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=12); c.pack(fill="x", padx=12)
        for i, t in enumerate(rows):
            if i: tk.Frame(c, bg=LINE, height=1).pack(fill="x", padx=10)
            ok = en.get(t[0], True); s_ = st.get(t[0])
            r = tk.Frame(c, bg=CARD, cursor="hand2" if ok else ""); r.pack(fill="x", padx=2, pady=1)
            ic = tk.Label(r, text=t[1], font=("Segoe UI Emoji", 10), fg=ACC if ok else DIM, bg=CARD, width=2); ic.pack(side="left", padx=(8, 4), pady=5)
            ws = [r, ic]
            if s_ is not None:
                tk.Label(r, text=self.fit(s_[0], (FONT, 8, "bold"), self.px(92)), font=(FONT, 8, "bold"), tint=ACC if s_[1] is None else OK if s_[1] else DIM,
                         padx=7, pady=1).pack(side="right", padx=(4, 8))
            elif t[7]:
                h = tk.Label(r, text=t[7], font=(FONT, 8), fg=DIM, bg=CARD); h.pack(side="right", padx=(4, 10)); ws.append(h)
            nm = tk.Label(r, text=L(t[2], t[3]), font=(FONT, 9), fg=TXT if ok else DIM, bg=CARD, anchor="w"); nm.pack(side="left", fill="x", expand=True)
            ws.append(nm)
            if ok: vt_bind(r, lambda t=t, r=r: self.run(t, r)); self._hover(r, ws)
        tk.Frame(c, bg=CARD, height=3).pack()

    def _hover(self, w, ws):
        def paint(on):
            for x in ws:
                try: x.config(bg=VT_CARD2 if on else CARD)
                except Exception: pass
        w.bind("<Enter>", lambda e: paint(True), add="+"); w.bind("<Leave>", lambda e: paint(False), add="+")

    # ---------- làm ----------
    def run(self, t, w=None):
        """Bấm 1 công cụ → làm trên máy ĐANG CHỌN của DockPanel; nhớ vào "Hay dùng" (4 công cụ gần nhất)."""
        s = self.dock.cur
        if s is None: return
        key, act = t[0], t[6]
        if key not in VT_NO_RECENT:
            try:
                r = [key] + [k for k in (prefs().get("vt_recent") or []) if k != key]
                prefs({"vt_recent": r[:4]})
            except Exception: pass
        try:
            if act[0] == "v": self.dock.send_tool(act[1], s)
            elif act[0] == "t": self._tab(s, act[1])
            else: self._app(act[1], s, w)
        except Exception: log("vt tool:", traceback.format_exc())
        try: self.frm.after(500, self.render)                 # công tắc vừa bấm (cửa sổ máy ghi settings.json) → dòng đổi Bật / Tắt
        except Exception: pass

    def _tab(self, s, tab):
        app = self.app; p = self._p(s, self._item(s))
        if not p.get("id"): return
        for x in list(getattr(app, "pages", [])):
            if isinstance(x, ToolsDlg) and x.alive and str(x.p.get("id")) == str(p.get("id")):
                try: x.close()
                except Exception: pass
        ToolsDlg(app, p, tab)

    def _app(self, name, s, w=None):
        app = self.app; it = self._item(s); p = self._p(s, it); vt = getattr(app, "vt", None)
        if name == "tools": app.open_tools_page(p)
        elif name == "undock": self.dock.undock(s)
        elif name == "close": self.dock.close_one(s)
        elif name == "renew":
            if vt is not None and it is not None: vt.renew(it)
            elif p.get("id"): app.open_renew(p)
        elif name == "upgrade": app.open_upgrade(p)
        elif name == "switch": app.open_switch(p)
        elif name == "fpsdlg": FpsDlg(app, p)
        elif name == "reboot": app.reboot(p)
        elif name == "power": VpsPowerDlg(app, p)
        elif name == "vmreset": vm_power(app, p, "reset")
        elif name == "more":
            if vt is not None and it is not None: vt.more(it, w if w is not None else self.frm)
            else: app.more(p, w if w is not None else self.frm)
        elif name == "minfo": self._minfo(s, it)
        elif name == "list":
            self.dock.set_list(True)
            if vt is not None and it is not None: vt.expand(it["key"])

    def _minfo(self, s, it):
        """Thông tin máy: tên · loại · hệ điều hành · cấu hình · còn hạn · trễ mạng / FPS (khách — không đường đi / UDP)."""
        st = s.stats if isinstance(getattr(s, "stats", None), dict) else {}
        ln = [L("Tên: ", "Name: ") + (it["name"] if it else s.name)]
        if it is not None:
            ln += [L("Loại: ", "Type: ") + vt_pname(vt_prod(it["k"])) + " · " + vt_psub(vt_prod(it["k"])), L("Hệ điều hành: ", "OS: ") + (it["os"] or "—"),
                   L("Cấu hình: ", "Specs: ") + (it["cfg"] or "—"), L("Thời hạn: ", "Term: ") + (vt_term(it) or "—")]
        if st.get("ping") or st.get("fps"):
            ln.append(L("Đường truyền: ", "Connection: ") + " · ".join(x for x in ((f"{int(st['ping'])} ms" if st.get("ping") else ""),
                                                                                (f"{int(round(st.get('fps') or 0))} FPS")) if x))
        Modal(self.app, L("Thông tin máy", "Machine info"), "\n".join(ln), "info")


class Launcher:
    def __init__(self, open_id=None, tools_for=None, updated=False, upd_mode=False, reopen=None):
        import tkinter as tk
        pos = prefs().get("pos") if time.time() - num(prefs().get("pos_t")) < 60 else None     # 17/11d: mở lại app (đổi cỡ chữ / ngôn ngữ) → đúng chỗ cũ
        self.tk = tk; self.auth = Auth(); self.shop = Shop(self.auth); self.open_id = open_id; self.rows = []; self.busy = False
        self.just_updated = updated
        self.upd_mode = upd_mode; self.reopen_id = reopen      # --update <máy>: tự tải bản mới, xong mở lại đúng máy đó
        if FROZEN and not tools_for: threading.Thread(target=cleanup_update_leftovers, daemon=True).start()   # dọn thư mục của lần cập nhật trước
        self.scrollers = {}; self._fast = None; self._q = queue.Queue(); self._logos = {}; self._list_sig = None
        self.root = tk.Tk(); self.root.title("CloudBlue PC"); self.root.configure(bg=BG)
        fonts_pick(self.root)                             # 12/12a (#107): Tk thấy Be Vietnam Pro chưa (không thấy → Segoe UI) + chữ mặc định của Tk theo FONT
        self.scale = ui_scale() / 100.0 * UI_ZOOM         # 16/11: cỡ chữ khách tự chỉnh (🎨 Giao diện) — chữ Tk tính theo điểm nên nhân hệ số là to / nhỏ theo · 17/11c: × UI_ZOOM
        if abs(self.scale - 1.0) > 0.01:
            try: self.root.tk.call("tk", "scaling", float(self.root.tk.call("tk", "scaling")) * self.scale)
            except Exception as e: log("scale:", e); self.scale = 1.0
        try: self.scale = max(0.5, min(4.0, float(self.root.tk.call("tk", "scaling")) / (96 / 72.0)))     # 17/11c: tính cả độ phóng màn hình của Windows (125% · 150%…)
        except Exception: pass
        g = max(1.0, self.scale)                          # chữ to → cửa sổ rộng / cao theo (chữ nhỏ thì giữ cỡ cửa sổ cũ)
        try: sw_, sh_ = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        except Exception: sw_, sh_ = 1920, 1080
        w0 = 600 if tools_for or vt_classic() else 1080          # 12/12a (#108): giao diện mới = cột Thẻ ví + vùng Thuê nhanh → cửa sổ rộng hơn
        self.root.geometry(f"{min(int(w0 * g), max(480, sw_ - 40))}x{min(int(760 * g), max(540, sh_ - 80))}"); self.root.minsize(480, 540)
        self.root.bind_all("<MouseWheel>", self._wheel)
        self.root.after(40, self._pump)
        try:
            ico = app_icon_path()                                  # 07/12: logo Noel khi web bật công tắc Noel (nhớ từ lần trước)
            if os.path.isfile(ico): self.root.iconphoto(True, tk.PhotoImage(file=ico))
        except Exception: pass
        self._noel_ico = NOEL_ICON["on"]
        threading.Thread(target=lambda: (noel_fetch(), self._q.put(self._noel_icon_sync)), daemon=True).start()
        self.f_h1 = (FONT, 18, "bold"); self.f_h2 = (FONT, 12, "bold"); self.f_t = (FONT, 10); self.f_s = (FONT, 9)
        try: self.tk = tk = Skin(tk, self.root)                     # 17/11c: từ đây mọi cửa sổ dựng bằng widget đã "mặc áo" (bo góc, nút viên thuốc…)
        except Exception:
            log("skin:", traceback.format_exc()); self.tk = tk = PlainSkin(tk)   # vỏ lỗi → widget Tk thường, app vẫn dùng được
        tk.chrome(self.root)
        # 17/11d: [khu trang: danh sách máy / các trang con] [ô máy bên phải (Windows)] — mọi thứ hiện NGAY TRONG cửa sổ này
        self.shell = tk.Frame(self.root, bg=BG); self.shell.pack(fill="both", expand=True)
        self.stage = tk.Frame(self.shell, bg=BG); self.stage.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.stage, bg=BG); self.pages = []; self.dockp = None; self.tools_only = bool(tools_for)
        self.stage.bind("<Configure>", lambda e: self._layout_stage(), add="+")
        self.root.bind("<Escape>", self.back, add="+")
        self._sec_t = 0.0; self._sec_busy = False; self._mfa_asked = False; self._mfa_need = False; self._mfa_fid = None   # 13/12a · #131
        self.root.bind("<FocusIn>", lambda e: self._sec_check(False) if e.widget is self.root else None, add="+")
        self.root.after(60000, self._sec_tick)
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        install_modals(self)
        if isinstance(pos, (list, tuple)) and len(pos) == 2 and not tools_for:
            try: self.root.geometry(f"+{max(0, int(pos[0]))}+{max(0, int(pos[1]))}")
            except Exception: pass
        self._layout_stage()
        if tools_for:                                    # mở từ nút "Công cụ" của cửa sổ máy riêng: trang Công cụ ngay trong cửa sổ này
            self.root.title(L("Công cụ — CloudBlue", "Tools — CloudBlue"))
            tk.Label(self.body, text=L("Đang tải…", "Loading…"), font=self.f_t, fg=DIM, bg=BG).pack(pady=40)
            self._open_tools(tools_for)
        elif self.auth.logged_in: self.show_list()
        else: self.show_login()

    def _open_tools(self, pid):
        import tkinter.messagebox as mb
        def job():
            try:
                p = next((x for x in self.auth.phones() if str(x.get("id")) == pid), None)
                if not p: raise ApiError(404, "Không tìm thấy máy này trong tài khoản.")
                self.ui(lambda: ToolsDlg(self, p))
            except Exception as e:
                m = str(e); self.ui(lambda: (mb.showerror("CloudBlue", m), self.root.destroy()))
        threading.Thread(target=job, daemon=True).start()

    def clear(self):
        for w in self.body.winfo_children(): w.destroy()

    # ---------- 17/11d: trang trong cùng cửa sổ ----------
    def _layout_stage(self, e=None):
        """Chỉ trang trên cùng được hiện (danh sách máy khi không mở trang nào) — nằm giữa, rộng tối đa theo từng trang."""
        try:
            W = self.stage.winfo_width()
            if W <= 1: W = max(1, self.root.winfo_width())
        except Exception: return
        dp = getattr(self.tk, "dp", 1.0)
        self.pages = [p for p in self.pages if p.alive]
        top = self.pages[-1] if self.pages else None
        for p in self.pages:
            try:
                if p is top:
                    p.page.place(x=0, y=0, relwidth=1, relheight=1); p.page.tkraise()
                    p.win.place(relx=0.5, y=0, anchor="n", relheight=1, width=min(W, p.pw_px))
                elif p.page.winfo_manager(): p.page.place_forget()
            except Exception: pass
        try:
            vt = getattr(self, "vt", None)                     # 12/12a (#108): giao diện mới phủ hết bề ngang (cột trái + vùng phải tự chia)
            if top is None: self.body.place(relx=0.5, y=0, anchor="n", relheight=1, width=W if vt is not None and vt.alive() else min(W, int(1180 * dp))); self.body.tkraise()
            elif self.body.winfo_manager(): self.body.place_forget()
        except Exception: pass
        if getattr(self, "dockp", None): self.dockp.relayout()       # đang gắn máy: cột trái rộng theo trang đang mở

    def push_page(self, dlg):
        self.pages = [p for p in self.pages if p.alive and p is not dlg] + [dlg]
        self._layout_stage()
        try: dlg.win.after(10, lambda: dlg.alive and dlg.win.winfo_exists() and dlg.win.focus_force())    # như hộp cũ: Esc / Enter tới đúng trang
        except Exception: pass

    def pop_page(self, dlg):
        if dlg in self.pages: self.pages.remove(dlg)
        try: dlg.page.destroy()
        except Exception: pass
        self._layout_stage()
        if getattr(self, "tools_only", False) and not any(p.alive for p in self.pages):     # cửa sổ Công cụ riêng: đóng trang = đóng cửa sổ
            try: self.root.after(10, self.quit)
            except Exception: pass

    def raise_page(self, dlg):
        if dlg in self.pages and dlg.alive:
            self.pages.remove(dlg); self.pages.append(dlg); self._layout_stage()

    def close_pages(self):
        for p in reversed(list(self.pages)):
            try:
                if p.alive: p.close()
            except Exception: log("page:", traceback.format_exc())
        self.pages = []; self._layout_stage()

    def back(self, e=None):
        """Esc / ← : đóng hộp hỏi đang mở, không thì về trang trước."""
        if Modal.stack:
            Modal.stack[-1].cancel(); return "break"
        try:
            if self.root.grab_current() is not None: return None        # lớp phủ (mở quà…) đang chặn → để nó tự xử lý
        except Exception: pass
        live = [p for p in self.pages if p.alive]
        if live:
            live[-1].close(); return "break"
        return None

    def quit(self):
        try:
            if self.dockp: self.dockp.shutdown()
        except Exception: log("dock:", traceback.format_exc())
        try: self.root.destroy()
        except Exception: pass

    # ---------- 17/11d: mở máy (ô bên phải) · Xem tất cả ----------
    def open_machine(self, pid, pc=False):
        """Bấm Điều khiển: Windows → máy hiện NGAY ở ô bên phải cửa sổ app; không gắn được / khách tắt → cửa sổ máy riêng như cũ.
           21.11k: pc = máy PC thật (VPS GPU) — cũng gắn vào ô bên phải, mở chung với các máy Cloud Phone."""
        pid = str(pid)
        if self.dockp is None and not self.tools_only:
            try: self.dockp = DockPanel(self)
            except Exception: log("dock:", traceback.format_exc()); self.dockp = False
        d = self.dockp
        if d and d.usable():
            try:
                if d.open(pid, pc=pc): return
            except Exception: log("dock open:", traceback.format_exc())
        if pc: spawn_viewer(pid, "--view", "--pc")
        else: spawn_viewer(pid)

    def docked_pid(self):
        try: return self.dockp.pid() if self.dockp else None
        except Exception: return None

    def docked_pids(self):
        """17/11e: mọi máy đang mở trong cửa sổ app (mở nhiều máy cùng lúc)."""
        try: return set(self.dockp.pids()) if self.dockp else set()
        except Exception: return set()

    def _dock_changed(self):
        try: self._vps_sig = None; self._paint_vps(getattr(self, "vps_last", None))      # 21.11k: thẻ VPS đang mở → "▶ Đang mở"
        except Exception: log("vps dock:", traceback.format_exc())
        for p in self.pages:
            if isinstance(p, WallDlg) and p.alive: p.dirty()
        try:
            if getattr(self, "rows_last", None) is not None and hasattr(self, "list") and self.list.winfo_exists(): self.render(self.rows_last)   # thẻ máy đang mở ghi "Đang mở"
        except Exception: log("dock:", traceback.format_exc())
        vt = getattr(self, "vt", None)
        if vt is not None and vt.alive(): vt.dock_changed()      # 12/12a (#108): mở máy → ô máy chiếm bên phải, chỉ còn cột Thẻ ví · đóng hết → hiện lại Thuê nhanh

    def _wall_rows(self, rows):
        for p in list(self.pages):
            if isinstance(p, WallDlg) and p.alive:
                try: p.update_rows(rows)
                except Exception: log("wall:", traceback.format_exc())

    def open_wall(self, kind="all"):
        """▦ Xem tất cả: kind = "all" (nút ở Máy của tôi) · "pc" (nút ở thẻ VPS GPU của bạn — 22.11c) · "phone"."""
        w = next((p for p in self.pages if isinstance(p, WallDlg) and p.alive), None)
        if w is not None:
            self.raise_page(w)
            try: w.set_kind(kind)
            except Exception: log("wall:", traceback.format_exc())
        else: WallDlg(self, kind)

    def open_tools_page(self, p):
        t = next((x for x in self.pages if isinstance(x, ToolsDlg) and x.alive and str(x.p.get("id")) == str(p.get("id"))), None)
        if t is not None: self.raise_page(t)
        else: ToolsDlg(self, p)

    def btn(self, parent, text, cmd, kind="primary", **kw):
        """Nút viên thuốc (17/11c): primary = xanh bóng · ghost / soft = nền tấm viền mảnh · danger = đỏ nhạt · flat = không viền · tint="#màu" = chip màu."""
        o = dict(padx=14, pady=7, font=(FONT, 10, "bold")); o.update(kw)
        return self.tk.Button(parent, text=text, command=cmd, kind=kind, **o)

    def ui(self, fn):
        """Luồng nền gửi việc cập nhật giao diện về luồng chính (Tk chỉ an toàn khi gọi từ luồng chính)."""
        self._q.put(fn)

    def _noel_icon_sync(self):
        """07/12: công tắc Noel đổi → đổi logo cửa sổ ngay (luồng giao diện). Kiểm lại mỗi 30 phút."""
        try:
            if NOEL_ICON["on"] != self._noel_ico:
                self._noel_ico = NOEL_ICON["on"]
                self.root.iconphoto(True, __import__("tkinter").PhotoImage(file=app_icon_path()))
        except Exception as e: log("noel icon:", e)
        try: self.root.after(30 * 60 * 1000, lambda: threading.Thread(target=lambda: (noel_fetch(), self._q.put(self._noel_icon_sync)), daemon=True).start())
        except Exception: pass

    def _pump(self):
        try: self.root.after(40, self._pump)              # hẹn lượt sau TRƯỚC: việc nào mở hộp hỏi (chờ khách trả lời) thì các việc khác vẫn chạy tiếp
        except Exception: return
        try:
            while True:
                fn = self._q.get_nowait()
                try: fn()
                except Exception: log("ui:", traceback.format_exc())
        except queue.Empty: pass

    def _wheel(self, e):
        """Lăn chuột cuộn đúng cửa sổ đang trỏ vào (danh sách máy hoặc hộp thoại mua / nạp).
           17/11c: cuộn TRƯỢT ÊM (không giật từng nấc) + bàn rê cảm ứng lăn ít một cũng cuộn được."""
        cv = None; w = e.widget                         # 17/11d: tìm khung cuộn gần nhất chứa chỗ đang trỏ (trang con · danh sách máy)
        try:
            while w is not None and cv is None:
                cv = self.scrollers.get(str(w)); w = getattr(w, "master", None)
        except Exception: return
        if cv is None or not cv.winfo_exists() or not e.delta: return
        try: self._glide(cv, -e.delta / 120.0)
        except Exception: cv.yview_scroll(int(-e.delta / 120), "units")

    def _glide(self, cv, notches):
        box = cv.bbox("all")
        if not box: return
        full, view = float(box[3] - box[1]), float(cv.winfo_height())
        if full <= view + 1: return
        st = getattr(cv, "_glide", None)
        if st is None or st["job"] is None: st = cv._glide = {"t": cv.yview()[0] * full, "job": None}
        st["t"] = max(0.0, min(full - view, st["t"] + notches * self.tk.px(110)))
        if st["job"] is None: self._glide_step(cv)

    def _glide_step(self, cv):
        st = getattr(cv, "_glide", None)
        if st is None: return
        st["job"] = None
        try:
            if not cv.winfo_exists(): return
            box = cv.bbox("all"); full = float(box[3] - box[1]) if box else 0.0
            if full <= 0: return
            cur = cv.yview()[0] * full; d = st["t"] - cur
            if abs(d) < 1.0: cv.yview_moveto(st["t"] / full); return
            cv.yview_moveto((cur + d * 0.34) / full)
            if abs(cv.yview()[0] * full - cur) < 0.01: return            # chạm đầu / cuối danh sách
            st["job"] = self.root.after(12, lambda: self._glide_step(cv))
        except Exception: pass

    def logo(self, parent, size=36):
        """Logo cá voi (ảnh nhỏ nhúng sẵn trong file, nền trùng nền app) — chọn cỡ gần nhất với độ phóng màn hình."""
        tk = self.tk
        try:
            n = min(LOGO_PNG, key=lambda k: abs(k - size * tk.dp)); im = self._logos.get(n)
            if im is None: im = self._logos[n] = tk.PhotoImage(master=self.root, data=LOGO_PNG[n], format="png")
            return tk.Label(parent, image=im, bg=BG, bd=0, highlightthickness=0)
        except Exception:
            log("logo:", traceback.format_exc()); return tk.Label(parent, bg=BG)

    # ---------- mua / nạp / gia hạn / nâng cấp / huỷ (cửa sổ con) ----------
    def open_order(self): OrderDlg(self)
    def open_topup(self, need=0): TopupDlg(self, need)
    def open_renew(self, p): RealRenewDlg(self, p) if p.get("real_device") else RenewDlg(self, p)     # 28/11: 📱 máy thật gia hạn theo giá mẫu máy
    def open_upgrade(self, p): UpgradeDlg(self, p)
    def open_switch(self, p): SwitchDlg(self, p)

    def switch_note(self, p):
        """Chữ cho máy MỚI của lệnh đổi Android (SQL v28: máy cũ bị xoá TRƯỚC, xoá xong mới tạo máy mới)."""
        v = p.get("android") or "?"
        if any(str(r.get("id")) == str(p.get("replaces")) and r.get("status") in ("active", "expired") for r in getattr(self, "rows_last", []) or []):
            return f"🔄 Máy mới đổi sang Android {v} — đang tạo (2–5 phút), xong thì máy cũ tự xoá."
        if p.get("node") == "wait-old":
            return f"🔄 Đang xoá máy cũ… xoá xong tự tạo máy Android {v}" + (" ở máy chủ khác" if p.get("avoid_node") else "") + " (2–5 phút)."
        e = str(p.get("error") or "")
        return (f"🔄 Máy cũ đã xoá — đang tạo máy Android {v}" + (" ở máy chủ khác" if p.get("avoid_node") else "") + " (2–5 phút)."
                + ("\n" + e if e.startswith("Đổi Android:") else ""))

    def switching(self, p):
        """Máy đang đổi Android dở (máy mới còn đang tạo)?"""
        t = p.get("switch_to")
        return bool(t) and any(str(r.get("id")) == str(t) and r.get("status") in ("pending", "creating") for r in getattr(self, "rows_last", []) or [])

    def rename(self, p):
        """24/11 · khách đổi tên ĐT đám mây của mình (như nút ✏️ Đổi tên trên web / app điện thoại) — tên mới hiện ở mọi nơi."""
        import tkinter.messagebox as mb, tkinter.simpledialog as sd
        n = sd.askstring("Đổi tên máy", "Tên mới cho máy:", initialvalue=p.get("name") or "", parent=self.root)
        if n is None or not n.strip() or n.strip() == (p.get("name") or ""): return
        n = n.strip()
        def job():
            try:
                self.auth.rpc("cloudphone_rename", {"p_id": p["id"], "p_name": n})
                self.ui(self.refresh)
            except Exception as e:
                m = str(e); self.ui(lambda m=m: mb.showerror("CloudBlue", m, parent=self.root))
        threading.Thread(target=job, daemon=True).start()

    def cancel(self, p):
        import tkinter.messagebox as mb
        if not mb.askyesno("Huỷ máy", f"Huỷ máy “{p.get('name')}”?\n\nMáy và TOÀN BỘ dữ liệu trong máy sẽ bị XOÁ vĩnh viễn, không hoàn tiền.",
                           icon="warning", default="no", parent=self.root): return
        def job():
            try:
                self.auth.rpc("cloudphone_cancel", {"p_id": p["id"]})
                self.ui(lambda: (self.refresh(), mb.showinfo("CloudBlue", "Đang huỷ máy — máy sẽ biến mất khỏi danh sách trong ít phút.", parent=self.root)))
            except Exception as e:
                m = str(e); self.ui(lambda m=m: mb.showerror("CloudBlue", m, parent=self.root))
        threading.Thread(target=job, daemon=True).start()

    def set_lang(self, code):
        """16/11c · 🌐 đổi Tiếng Việt / English → nhớ theo máy, mở lại app (cửa sổ máy đang mở giữ nguyên, mở lại máy là theo ngôn ngữ mới)."""
        if code not in ("vi", "en") or code == LANG: return
        prefs({"lang": code}); self.restart_ui()

    def set_theme(self, code):
        """03/12 · 🎨 đổi màu giao diện Sáng (Trời xanh) / Tối (Thuỷ đêm) → nhớ theo máy, mở lại app (như đổi ngôn ngữ)."""
        if code not in ("light", "dark") or (code == "light") == LIGHT: return
        prefs({"theme": code}); self.restart_ui()

    def restart_ui(self):
        """16/11 · mở lại app (tiến trình mới) để áp dụng cỡ chữ mới — cửa sổ máy đang mở là tiến trình riêng nên không bị đóng."""
        try:
            args = [sys.executable] if FROZEN else [sys.executable, os.path.abspath(__file__)]
            kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}     # DETACHED_PROCESS | NEW_PROCESS_GROUP
            subprocess.Popen(args, close_fds=True, **kw)
        except Exception as e:
            log("restart:", e)
            import tkinter.messagebox as mb
            mb.showinfo("CloudBlue", "Đã lưu — đóng app rồi mở lại là thấy.", parent=self.root); return
        try: prefs({"pos": [self.root.winfo_x(), self.root.winfo_y()], "pos_t": time.time()})     # 17/11d: app mới mở đúng chỗ cũ
        except Exception: pass
        self.root.after(200, self.quit)

    def toggle_promo(self):
        prefs({"promo_hide": not prefs().get("promo_hide")}); self._promo_sig = None; self._paint_promo()

    def _paint_promo(self):
        """16/11 · dòng nhỏ "Ẩn ưu đãi ▴" / "🎁 Hiện ưu đãi · vòng quay ▾" trên các ô 🎡 Vòng quay · 🎬 Kiếm tiền · 🎁 Ưu đãi — khách bấm ẩn / hiện,
           nhớ theo máy. Ẩn chỉ để gọn danh sách: dòng chữ chạy và hộp Nạp tiền vẫn như cũ. Không có ô nào → không hiện dòng này."""
        bar, ws, os_, anchor = (getattr(self, k, None) for k in ("promo_bar", "wheel_slot", "offers_slot", "list_wrap"))
        try:
            if any(w is None or not w.winfo_exists() for w in (bar, ws, os_, anchor)): return
            hide = bool(prefs().get("promo_hide")); any_ = bool(ws.winfo_children() or os_.winfo_children())
            sig = (hide, any_)
            if getattr(self, "_promo_sig", None) == sig: return
            self._promo_sig = sig
            for w in (bar, ws, os_): w.pack_forget()
            if any_:
                bar.config(text="🎁 Hiện ưu đãi · vòng quay  ▾" if hide else "Ẩn ưu đãi  ▴", fg=ACC if hide else DIM)
                bar.pack(anchor="e", padx=10, pady=(2, 0), before=anchor)
            if not hide:
                ws.pack(fill="x", padx=8, before=anchor); os_.pack(fill="x", padx=8, before=anchor)
        except Exception: log("promo:", traceback.format_exc())

    def more(self, p, widget):
        """Menu "Khác" của 1 máy: công cụ (xoay màn, độ rộng, cài app, ứng dụng, clone tab…), nâng cấp RAM/CPU, huỷ máy."""
        m = self.tk.Menu(self.root, tearoff=0, bg=CARD, fg=TXT, activebackground=ACC, activeforeground=TXT, font=(FONT, 10))
        m.add_command(label="✏️ Đổi tên máy…", command=lambda: self.rename(p))       # 24/11: khách tự đổi tên ĐT đám mây (máy chia sẻ không có menu này)
        m.add_separator()
        if p.get("real_device"):                    # 28/11 · SQL v70: 📱 máy THẬT — không công cụ giả lập / nâng cấp / đổi Android / FPS
            m.add_command(label="📱 Máy thật: không nâng cấp / đổi Android / đổi FPS được", state="disabled")
            m.add_separator()
            m.add_command(label="Trả máy sớm (huỷ — app, file của bạn sẽ bị xoá)", command=lambda: self.cancel(p))
            try: m.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())
            finally: m.grab_release()
            return
        can_up = p.get("status") == "active" and not p.get("locked") and not p.get("is_free") and p.get("pending_ram") is None
        on = p.get("status") == "active" and (not p.get("locked") or (getattr(self, "prof", None) or {}).get("role") == "admin")
        for lab, tab in (("Tab cửa sổ nhỏ · Xoay màn · Độ rộng nhỏ nhất…", "screen"), ("Cài app (APK / link)…", "install"), ("Ứng dụng trong máy…", "apps"),
                         ("Clone tab…", "clone"), ("Root theo app…", "root"), ("🌐 Proxy riêng của máy…", "proxy"), ("Khác: mở link, GPS, chụp màn…", "more")):
            m.add_command(label=lab, command=lambda t=tab: ToolsDlg(self, p, t), state="normal" if on else "disabled")
        m.add_separator()
        m.add_command(label="Nâng cấp RAM / CPU", command=lambda: self.open_upgrade(p), state="normal" if can_up else "disabled")
        sw = self.switching(p); can_sw = p.get("status") == "active" and not p.get("locked") and not sw
        m.add_command(label=f"Đổi FPS (đang {int(num(p.get('fps')) or 30)} FPS)…", command=lambda: FpsDlg(self, p),      # 16/11: khách tự đổi FPS, không tạo máy mới
                      state="normal" if can_sw else "disabled")
        m.add_command(label="Đang đổi Android… (chờ máy mới)" if sw else "Đổi Android / máy chủ…", command=lambda: self.open_switch(p),
                      state="normal" if can_sw else "disabled")
        m.add_separator()
        m.add_command(label="Huỷ máy (xoá vĩnh viễn)", command=lambda: self.cancel(p))
        try: m.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())
        finally: m.grab_release()

    # ---------- đăng nhập ----------
    def show_login(self, msg=""):
        self.close_pages()                                # 17/11d: phiên hết hạn / đăng xuất → về hẳn màn đăng nhập (đóng mọi trang con + máy đang gắn)
        try:
            if self.dockp: self.dockp.close()
        except Exception: pass
        tk = self.tk; self.clear()
        box = tk.Frame(self.body, bg=BG); box.place(relx=0.5, rely=0.46, anchor="center")
        self.logo(box, 72).pack(pady=(0, 10))
        hb = tk.Frame(box, bg=BG); hb.pack()                        # chữ "CloudBlue" 2 màu giống logo web
        for t, c in (("Cloud", TXT), ("Blue", BRAND)):
            tk.Label(hb, text=t, font=(FONT, 26, "bold"), fg=c, bg=BG, bd=0, padx=0, highlightthickness=0).pack(side="left")
        tk.Label(box, text="Điện thoại đám mây — điều khiển trên máy tính", font=self.f_t, fg=DIM, bg=BG).pack(pady=(2, 18))
        card = tk.Frame(box, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=20); card.pack(fill="x")     # 17/11c: tấm nổi bo góc như app điện thoại
        inn = tk.Frame(card, bg=CARD); inn.pack(fill="x", padx=20, pady=18)
        ents = {}
        for k, lab, show in (("email", "Email", ""), ("pw", "Mật khẩu", "•")):
            tk.Label(inn, text=lab, font=self.f_t, fg=DIM, bg=CARD, anchor="w").pack(fill="x")
            e = tk.Entry(inn, font=(FONT, 12), bg=CARD, fg=TXT, insertbackground=TXT, relief="flat", show=show, width=30)
            e.pack(fill="x", ipady=6, pady=(4, 12)); ents[k] = e
        ents["email"].insert(0, prefs().get("email", ""))
        err = tk.Label(inn, text=msg, font=self.f_t, fg=BAD, bg=CARD, wraplength=320, justify="left"); err.pack(fill="x")
        def go(*_):
            if self.busy: return
            em, pw = ents["email"].get().strip(), ents["pw"].get()
            if not em or not pw: err.config(text="Nhập email và mật khẩu."); return
            self.busy = True; b.config(text="Đang đăng nhập…")
            def job():
                try:
                    self.auth.login(em, pw); self._mfa_asked = False; prefs({"email": em}); self.ui(self.show_list)
                except Exception as e:
                    m = str(e); self.ui(lambda m=m: (err.config(text=m), b.config(text="Đăng nhập")))
                finally: self.busy = False
            threading.Thread(target=job, daemon=True).start()
        b = self.btn(inn, "Đăng nhập", go, pady=9); b.pack(fill="x", pady=(8, 0))
        ents["pw"].bind("<Return>", go); ents["email"].bind("<Return>", lambda *_: ents["pw"].focus_set())
        lk = tk.Label(box, text="Chưa có tài khoản? Đăng ký trên web  ↗", font=self.f_t, fg=ACC, bg=BG, cursor="hand2"); lk.pack(pady=(16, 0))
        lk.bind("<Button-1>", lambda *_: webbrowser.open(WEB))
        lg = tk.Label(box, text="🌐 English" if LANG == "vi" else "🌐 Tiếng Việt", font=self.f_t, fg=DIM, bg=BG, cursor="hand2"); lg.pack(pady=(12, 0))
        lg.bind("<Button-1>", lambda *_: self.set_lang("en" if LANG == "vi" else "vi"))          # 16/11c
        (ents["pw"] if ents["email"].get() else ents["email"]).focus_set()

    # ---------- danh sách máy ----------
    def show_list(self):
        """17/11c · bố cục giống app điện thoại: logo + CloudBlue · viên số dư / Blue ở góc phải · dòng chữ chạy bo tròn ·
           "Máy của tôi" + chip Làm mới · thẻ máy bo góc · thanh nổi dưới cùng (Thuê máy · Nạp tiền · Nhập mã).
           12/12a (#108): mặc định là giao diện mới (VtHome) — khách chọn "Dùng giao diện cũ" (ui_classic) thì chạy Y NGUYÊN mã dưới đây."""
        if not vt_classic(): return self._vt_show()
        self.vt = None
        tk = self.tk; self.clear(); self._list_sig = None
        top = tk.Frame(self.body, bg=BG); top.pack(fill="x", padx=18, pady=(14, 0))
        self.logo(top).pack(side="left", padx=(0, 9))
        for t, c in (("Cloud", TXT), ("Blue", BRAND)):
            tk.Label(top, text=t, font=(FONT, 17, "bold"), fg=c, bg=BG, bd=0, padx=0, highlightthickness=0).pack(side="left")
        bp = tk.Frame(top, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=99, cursor="hand2"); bp.pack(side="right")     # viên số dư — bấm để nạp tiền
        ci = tk.Label(bp, image=tk.coin(CARD), bg=CARD, bd=0, cursor="hand2"); ci.pack(side="left", padx=(10, 5), pady=5)
        self.bal = tk.Label(bp, text="…", font=(FONT, 11, "bold"), fg=MONEY, bg=CARD, cursor="hand2"); self.bal.pack(side="left", padx=(0, 13))
        for w in (bp, ci, self.bal): w.bind("<Button-1>", lambda *_: self.open_topup())
        self.blue_btn = self.btn(top, "💎 Tích Blue", lambda: BlueDlg(self), tint=SKY, padx=12, pady=5)      # hiện khi máy chủ đã bật Tích Blue (SQL v27)
        sub = tk.Frame(self.body, bg=BG); sub.pack(fill="x", padx=18, pady=(8, 0))
        tk.Label(sub, text=self.auth.email, font=self.f_s, fg=DIM, bg=BG).pack(side="left")
        self.btn(sub, "Đăng xuất", self.logout, "ghost", padx=10, pady=3, font=(FONT, 9, "bold")).pack(side="right")
        self.btn(sub, "🎨 Giao diện", lambda: LookDlg(self), "ghost", padx=10, pady=3, font=(FONT, 9, "bold")).pack(side="right", padx=6)       # 16/11: cỡ chữ · ẩn / hiện ô ưu đãi
        lk = tk.Label(sub, text="Mở web ↗", font=self.f_s, fg=ACC, bg=BG, cursor="hand2"); lk.pack(side="right", padx=(0, 8))
        lk.bind("<Button-1>", lambda *_: webbrowser.open(WEB))
        lg = tk.Label(sub, text="🌐 English" if LANG == "vi" else "🌐 Tiếng Việt", font=self.f_s, fg=DIM, bg=BG, cursor="hand2"); lg.pack(side="right", padx=(0, 14))
        lg.bind("<Button-1>", lambda *_: self.set_lang("en" if LANG == "vi" else "vi"))          # 16/11c
        self.zl_lbl = tk.Label(sub, text=L("💬 Nhóm Zalo ↗", "💬 Zalo group ↗"), font=self.f_s, fg=ACC, bg=BG, cursor="hand2"); self._zl_on = False   # 23/11 · link nhóm Zalo
        self.zl_lbl.bind("<Button-1>", lambda *_: webbrowser.open(self._zl_url) if getattr(self, "_zl_url", "") else None)
        self._paint_site()
        self.tick_slot = tk.Frame(self.body, bg=BG); self.tick_slot.pack(fill="x")         # 📣 dòng chữ chạy ưu đãi (SQL v35) — trống khi chưa bật
        self.ticker = Ticker(self, self.tick_slot); self._offers_sig = None
        self.upd_slot = tk.Frame(self.body, bg=BG); self.upd_slot.pack(fill="x", padx=18)    # báo có bản app mới (nếu có)
        self._paint_update()
        hd = tk.Frame(self.body, bg=BG); hd.pack(fill="x", padx=18, pady=(12, 0))
        tk.Label(hd, text="Máy của tôi", font=self.f_h1, fg=TXT, bg=BG).pack(side="left")
        self.btn(hd, "⟳ Làm mới", self.refresh, tint=SKY, padx=11, pady=4, font=(FONT, 9, "bold")).pack(side="right")
        self.btn(hd, L("▦ Xem tất cả", "▦ View all"), self.open_wall, tint=OK, padx=11, pady=4, font=(FONT, 9, "bold")).pack(side="right", padx=(0, 8))   # 17/11d
        nav = tk.Frame(self.body, bg=CARD, highlightbackground=LINE, highlightthickness=1, radius=22)      # thanh nổi dưới cùng (giống thanh thẻ của app điện thoại)
        nav.pack(side="bottom", fill="x", padx=18, pady=(4, 14))
        navs = (("📱 Cloud Phone", self.open_order, "primary"), ("📲 Máy thật", lambda: RealOrderDlg(self), "primary"), ("🖥 VPS GPU", lambda: VpsBuyDlg(self), "primary"),
                ("⚡ VPS NVMe", lambda: VmBuyDlg(self), "primary"),
                ("Nạp tiền", self.open_topup, "flat"), ("🎟 Nhập mã", lambda: CodeDlg(self), "flat"))
        for i, (t, cmd, kind) in enumerate(navs):
            nav.grid_columnconfigure(i, weight=1, uniform="nav")
            self.btn(nav, t, cmd, kind, pady=9).grid(row=0, column=i, sticky="ew", padx=(8 if i == 0 else 3, 8 if i == len(navs) - 1 else 3), pady=8)
        # 17/11c: các ô ưu đãi + thẻ máy nằm CHUNG 1 vùng cuộn (như app điện thoại) → màn hình thấp (laptop 768) kéo xuống là thấy nhiều máy
        wrap = tk.Frame(self.body, bg=BG); wrap.pack(fill="both", expand=True, padx=(10, 5), pady=(6, 2))
        cv = tk.Canvas(wrap, bg=BG, highlightthickness=0); sb = tk.Scrollbar(wrap, orient="vertical", command=cv.yview)
        page = tk.Frame(cv, bg=BG); win = cv.create_window((0, 0), window=page, anchor="nw")
        page.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
        cv.configure(yscrollcommand=sb.set); cv.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.scrollers[str(self.root)] = cv
        self.promo_bar = tk.Label(page, text="", font=self.f_s, fg=DIM, bg=BG, cursor="hand2")      # 16/11: bấm để ẩn / hiện các ô ưu đãi bên dưới
        self.promo_bar.bind("<Button-1>", lambda *_: self.toggle_promo()); self._promo_sig = None
        self.wheel_slot = tk.Frame(page, bg=BG); self.wheel_slot.pack(fill="x", padx=8)   # 🎡 vòng quay may mắn (SQL v34c) — trống khi chưa bật
        self._paint_wheel()
        self.offers_slot = tk.Frame(page, bg=BG); self.offers_slot.pack(fill="x", padx=8)   # 🎬 Kiếm tiền · 🎁 Ưu đãi (SQL v35) — trống khi chưa bật
        self._paint_offers()
        self.vps_slot = tk.Frame(page, bg=BG); self.vps_slot.pack(fill="x", padx=8)         # 21/11 · 🖥 VPS GPU của bạn (SQL v43) — trống khi chưa có
        self._vps_sig = None; self._paint_vps(getattr(self, "vps_last", None))
        self.vm_slot = tk.Frame(page, bg=BG); self.vm_slot.pack(fill="x", padx=8)           # 27/11 · ⚡ VPS NVMe của bạn (SQL v56) — trống khi chưa có
        self._vm_sig = None; self._paint_vm(getattr(self, "vm_last", None))
        self.list = tk.Frame(page, bg=BG); self.list.pack(fill="x", pady=(10, 0))             # các thẻ máy
        self._cards = []; self._ncol = 0; self.list.bind("<Configure>", lambda e: self._lay_cards(), add="+")
        self.list_wrap = self.list; self._paint_promo()
        self.msg = tk.Label(self.list, text="Đang tải…", font=self.f_t, fg=DIM, bg=BG); self.msg.pack(pady=30)
        self.refresh()
        self._tick()

    def _vt_show(self):
        """12/12a (#108): màn chính giao diện mới (Ví Thẻ Xếp v2) — xem VtHome. refresh() / _tick() / _paint_* dùng chung với giao diện cũ."""
        self.clear(); self._list_sig = None
        self.vt = VtHome(self)
        self._layout_stage()
        self.refresh()
        self._tick()

    def _paint_site(self):
        """23/11 · Link NHÓM Zalo admin đặt trên web (Cài đặt › Nội dung trang › Nhóm Zalo) → chữ bấm được cạnh "Mở web ↗". Không có link → ẩn."""
        lb = getattr(self, "zl_lbl", None)
        try:
            if lb is None or not lb.winfo_exists(): return
            u = zalo_group_url(); self._zl_url = u
            if u and not self._zl_on: lb.pack(side="right", padx=(0, 12)); self._zl_on = True
            elif not u and self._zl_on: lb.pack_forget(); self._zl_on = False
        except Exception as e: log("paint_site:", e)

    def _tick(self):
        if hasattr(self, "list") and self.list.winfo_exists():
            self.refresh(quiet=True)
            self.root.after(20000, self._tick)

    def refresh(self, quiet=False):
        def job():
            try:
                # bản app tối thiểu + bản mới đọc TRƯỚC danh sách máy: app cũ bị cổng chặn đọc máy vẫn hiện được nút ⬇ Cập nhật ngay
                if not getattr(self, "_site_ok", False) or time.time() - getattr(self, "_site_t", 0) > 300:   # tên miền web + bản app tối thiểu (5 phút/lần)
                    try:
                        sd = self.shop.site(); self._site_ok = True; self._site_t = time.time()
                        OUTDATED["min"] = str(sd.get("min_app_pc") or "").strip()
                    except Exception: pass
                if FROZEN and (not getattr(self, "_upd_checked", False) or (must_update() and not getattr(self, "update_info", None))):
                    self._upd_checked = True                       # 1 lần mỗi lần mở app (bắt buộc cập nhật mà chưa đọc được → đọc lại)
                    u = fetch_update_info(force=True, timeout=10, with_min=not getattr(self, "_site_ok", False))
                    if u: self.update_info = u
                rows = self.auth.phones()
                if any(isinstance(r, dict) and r.get("real_device") for r in rows or []): real_catalog(self)   # 28/11: tên mẫu máy thật (nhớ 60 giây)
                try: vps = self.auth.rpc("pc_my_vps", {})                     # 21/11 · VPS GPU của tôi (cơ sở dữ liệu chưa có phần này → bỏ qua)
                except Exception: vps = None
                try: vm = self.auth.rpc("vm_my", {})                          # 27/11 · VPS NVMe của tôi (chưa có hàm → không hiện; lỗi mạng → giữ lần trước)
                except Exception as e: vm = None if vm_missing(str(e)) or (isinstance(e, ApiError) and e.code == 401) else getattr(self, "vm_last", None)
                try: prof = self.shop.profile()
                except ApiError as e:
                    if e.code == 401: raise
                    prof = None
                if time.time() - BLUE["t"] > 60: blue_load(self.auth)          # 💎 Tích Blue (tối đa 1 lần / phút)
                if time.time() - WHEEL["t"] > 60: wheel_load(self.auth)        # 🎡 vòng quay may mắn (tối đa 1 lần / phút)
                if time.time() - OFFERS["t"] > 120: offers_load(self.auth)     # 🎁 ưu đãi + Kiếm tiền (tối đa 1 lần / 2 phút)
                def show():
                    self._paint_update(); self._paint_blue(); self._paint_wheel(); self._paint_offers(); self._paint_promo(); self._paint_site(); self._auto_update()
                    if prof is not None: self.prof = prof; self._admin_mfa_check()
                    if prof is not None and hasattr(self, "bal") and self.bal.winfo_exists():
                        self.bal.config(text=vnd(prof.get("balance")) + (f"  · CTV −{int(num(prof.get('ctv_discount')))}%" if is_ctv(prof) else ""))
                    self.vps_last = vps                                         # 21.11k: trước render → khách chỉ có VPS thì danh sách Cloud Phone hiện 1 dòng gọn
                    self.vm_last = vm; self.vm_pcs = vm_pc_ids(vm)                # máy ảo VPS NVMe → không vẽ lặp ở VPS GPU
                    self.render(rows)
                    self._paint_vps(vps)
                    self._paint_vm(vm)
                self.ui(show)
            except ApiError as e:
                m = str(e)
                if e.code == 401: self.ui(lambda m=m: self.show_login(m))
                elif must_update(): self.ui(self._show_outdated)                    # app cũ bị chặn → dải đỏ + nút cập nhật (trước đây chỉ hiện chữ)
                elif not quiet: self.ui(lambda m=m: self.msg.config(text=m) if self.msg.winfo_exists() else None)
            except Exception as e:
                log("refresh:", traceback.format_exc())
        threading.Thread(target=job, daemon=True).start()

    def _show_outdated(self):
        self._paint_update()
        if hasattr(self, "list") and self.list.winfo_exists(): self.render([])
        self._auto_update()

    def _auto_update(self):
        """Tự mở hộp Cập nhật và tải luôn: app quá cũ (không dùng được nữa) hoặc mở từ nút cập nhật của cửa sổ máy.
           Mỗi lần mở app tối đa 1 lần; app cũ tự mở thì cần update_claim (cập nhật lỗi → mở lại app → không tự tải lặp)."""
        u = getattr(self, "update_info", None)
        if not u or getattr(self, "_auto_upd", False) or not (self.upd_mode or must_update()): return
        if not self.upd_mode and not update_claim(): return
        self._auto_upd = True
        UpdateDlg(self, u, auto=True)

    def _paint_blue(self):
        b = getattr(self, "blue_btn", None)
        if b is None or not b.winfo_exists(): return
        if not blue_on(): b.pack_forget(); return
        n = blue_todo()
        b.config(text=f"💎 {blue_n(BLUE['info'].get('blue'))} Blue" + (f"  •{n}" if n else ""))
        if not b.winfo_manager(): b.pack(side="right", padx=(0, 8))
        i = BLUE["info"]; k, d = "blue_nudge_" + str(self.auth.uid or ""), vn_today(); ki = "blue_intro_" + str(self.auth.uid or "")
        if i and not prefs().get(ki):                    # lần đầu thấy Tích Blue → hộp hướng dẫn cách nhận (1 lần / tài khoản / máy)
            prefs({ki: 1, k: d})
            try:
                import tkinter.messagebox as mb
                self.root.after(800, lambda: mb.askyesno("🎉 Mới: Tích Blue", "Tích Blue để thuê / gia hạn máy rẻ hơn — 1 Blue = 1đ. Cách nhận:\n\n"
                                                         + blue_intro_text(i) + "\n\nMở Tích Blue để điểm danh ngay?", parent=self.root) and BlueDlg(self))
            except Exception: pass
        elif i and not i.get("today") and prefs().get(k) != d:
            prefs({k: d})
            try:
                import tkinter.messagebox as mb
                self.root.after(800, lambda: mb.askyesno("💎 Tích Blue", f"Hôm nay bạn chưa điểm danh — nhận +{blue_n(i.get('next_got'))} Blue ngay?",
                                                         parent=self.root) and BlueDlg(self))
            except Exception: pass

    def _paint_wheel(self):
        slot = getattr(self, "wheel_slot", None)
        if slot is not None and slot.winfo_exists(): wheel_banner(self, slot)

    def _paint_offers(self):
        """📣 dòng chữ chạy + 2 ô 🎬 Kiếm tiền / 🎁 Ưu đãi (SQL v35). Máy chủ chưa bật → không hiện gì."""
        tk = self.tk; pub = OFFERS["pub"] or {}
        tkr = getattr(self, "ticker", None)
        if tkr is not None:
            try: tkr.set([str((x.get("en") if EN_UI else None) or x.get("vi") or "") for x in (pub.get("ticker") or []) if isinstance(x, dict)])
            except Exception: log("ticker:", traceback.format_exc())
        slot = getattr(self, "offers_slot", None)
        try:
            if slot is None or not slot.winfo_exists(): return
        except Exception: return
        cr, tc, tr, mine = offers_sec("creator"), offers_topup(), offers_sec("trial"), len(my_codes())
        sig = json.dumps([cr, tc, tr, mine], sort_keys=True, default=str)
        if getattr(self, "_offers_sig", None) == sig: return
        self._offers_sig = sig
        for w in slot.winfo_children(): w.destroy()
        slot.configure(height=1)                           # khung rỗng thì Tk giữ chiều cao cũ → ép về 1 px (có ô mới thì tự giãn lại)
        def tile(col, icon, title, sub, cmd, edge):
            f = tk.Frame(slot, bg=CARD, highlightbackground=edge, highlightthickness=1, cursor="hand2")
            f.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 0), pady=(8, 0))
            t1 = tk.Label(f, text=icon + "  " + title, font=(FONT, 10, "bold"), fg=TXT, bg=CARD, anchor="w", cursor="hand2")
            t2 = tk.Label(f, text=sub, font=self.f_s, fg=DIM, bg=CARD, anchor="w", justify="left", wraplength=250, cursor="hand2")
            t1.pack(fill="x", padx=10, pady=(7, 0)); t2.pack(fill="x", padx=10, pady=(0, 7))
            for w in (f, t1, t2): w.bind("<Button-1>", lambda *_: cmd())
        col = 0
        if cr:
            tile(col, "🎬", f"Kiếm tiền · {blue_n(cr.get('per'))} view = {blue_n(cr.get('rate'))} 💎", "Làm video về CloudBlue trên TikTok, YouTube… view càng tăng 💎 càng nhiều.",
                 lambda: CreatorDlg(self), OK); col += 1
        sub = []
        if tc:
            lv = [x for x in tc["levels"] if isinstance(x, dict)]
            if lv: sub.append(f"Nạp từ {vnd(lv[0].get('min'))} nhận mã đến {int(num(lv[-1].get('pct')))}%")
        if tr:
            h = int(num(tr.get("hours"))); dur = f"{h} giờ" if h > 0 else f"{int(num(tr.get('days')) or 1)} ngày"
            sub.append(f"nạp {vnd(tr.get('need'))} dùng thử {dur}" if num(tr.get("need")) > 0 else f"dùng thử {dur} miễn phí")
        if mine: sub.append(f"bạn có {mine} mã")
        if sub: tile(col, "🎁", "Ưu đãi cloud phone", " · ".join(sub), lambda: OffersDlg(self), WARN); col += 1
        for i in range(col): slot.grid_columnconfigure(i, weight=1, uniform="ofr")

    def switch_retry(self, p):
        """🔁 Máy mới của lệnh ĐỔI ANDROID đang "Lỗi" → khách tự xếp lại lệnh tạo máy (hạn dùng vẫn giữ) — SQL doi-android-1511."""
        import tkinter.messagebox as mb
        def job():
            try:
                self.auth.rpc("cloudphone_switch_retry", {"p_id": p["id"]})
                self.ui(lambda: (self.refresh(), mb.showinfo("CloudBlue", "Đã xếp lại lệnh tạo máy — máy mới sẽ có sau ít phút. Hạn dùng của bạn vẫn giữ nguyên.", parent=self.root)))
            except Exception as e:
                m = str(e); self.ui(lambda m=m: mb.showerror("CloudBlue", m, parent=self.root))
        threading.Thread(target=job, daemon=True).start()

    def _paint_update(self):
        """Dải báo trên danh sách máy: "Có bản app mới — Cập nhật" (bấm 1 lần: tự tải, thay bản, mở lại) / "Đã cập nhật lên bản …".
           Bắt buộc cập nhật (app quá cũ) → dải ĐỎ, danh sách máy ẩn tới khi cập nhật."""
        u = getattr(self, "update_info", None); slot = getattr(self, "upd_slot", None)
        if slot is None or not slot.winfo_exists(): return
        mode = "force" if must_update() else ("avail" if u else ("done" if self.just_updated else ""))
        if slot.winfo_children() and getattr(self, "_upd_mode", None) == mode: return
        for w in slot.winfo_children(): w.destroy()
        slot.configure(height=1)                           # khung rỗng thì Tk giữ chiều cao cũ → ép về 1 px (có ô mới thì tự giãn lại)
        self._upd_mode = mode
        tk = self.tk
        if mode == "force":
            C2 = "#3a1420"
            b = tk.Frame(slot, bg=C2, highlightbackground=BAD, highlightthickness=1); b.pack(fill="x", pady=(10, 0))
            go = self.btn(b, "⬇ Cập nhật ngay", (lambda: UpdateDlg(self, u)) if u else (lambda: webbrowser.open(WEB.rstrip("/") + "/download/CloudBluePC.zip")),
                          padx=12, pady=6)
            go.pack(side="right", padx=10, pady=10)
            tk.Label(b, text=f"⛔ Bắt buộc cập nhật — bản {APP_VER} đã cũ", font=(FONT, 11, "bold"), fg="#ffd0d0", bg=C2, anchor="w").pack(fill="x", padx=12, pady=(10, 0))
            tk.Label(b, text=(f"Cập nhật lên bản {u.get('version')} mới dùng tiếp được. " if u and u.get("version") else "Tải bản mới nhất mới dùng tiếp được. ")
                     + "Tài khoản và máy của bạn giữ nguyên.", font=self.f_s, fg=TXT, bg=C2, anchor="w", justify="left", wraplength=420).pack(fill="x", padx=12, pady=(0, 10))
            return
        if not u:
            if self.just_updated:
                tk.Label(slot, text=f"✓ Đã cập nhật lên bản {APP_VER}.", font=(FONT, 10, "bold"), fg=OK, bg=BG, anchor="w").pack(fill="x", pady=(8, 0))
            return
        C2 = "#14324f"
        b = tk.Frame(slot, bg=C2, highlightbackground=ACC, highlightthickness=1, cursor="hand2"); b.pack(fill="x", pady=(10, 0))
        go = self.btn(b, "Cập nhật", lambda: UpdateDlg(self, u), padx=12, pady=5); go.pack(side="right", padx=10, pady=8)
        t1 = tk.Label(b, text=f"Có bản app mới {u.get('version') or ''} (đang dùng {APP_VER})", font=(FONT, 10, "bold"), fg=TXT, bg=C2, anchor="w", cursor="hand2")
        t2 = tk.Label(b, text="Bấm Cập nhật: app tự tải, thay bản mới rồi tự mở lại — tài khoản giữ nguyên." if can_self_update() and parent_writable()
                      else "Bấm Cập nhật để xem cách tải bản mới.", font=self.f_s, fg=DIM, bg=C2, anchor="w", cursor="hand2", justify="left", wraplength=400)
        t1.pack(fill="x", padx=12, pady=(8, 0)); t2.pack(fill="x", padx=12, pady=(0, 8))
        for w in (b, t1, t2): w.bind("<Button-1>", lambda *_: UpdateDlg(self, u))

    def open_pc(self, pid, vm=False):
        """21/11: mở cửa sổ điều khiển máy PC thật (VPS GPU) — cửa sổ riêng, chuột / phím thật.
           21/11f: đọc lại trạng thái bảo trì trước — VPS GPU đang bảo trì thì khách thường chưa vào được (admin vẫn vào).
           27/11: VPS NVMe (vm=True) mở như VPS GPU; bảo trì VPS NVMe không chặn điều khiển (VPS đang chạy vẫn dùng bình thường)."""
        def go():
            try: self.open_machine(str(pid), pc=True)                # 21.11k: gắn vào ô bên phải (mở thêm được nhiều máy) — không gắn được thì cửa sổ riêng
            except Exception: log("open pc:", traceback.format_exc())
        if vm: go(); return
        def job():
            try: self.shop.site()
            except Exception: pass
            m = pc_maint_msg(getattr(self, "prof", None))
            if not m: self.ui(go); return
            import tkinter.messagebox as mb
            self.ui(lambda: mb.showinfo("CloudBlue", m, parent=self.root))
        threading.Thread(target=job, daemon=True).start()

    def _paint_vm(self, data):
        """27/11 · Máy của tôi: "⚡ VPS NVMe của bạn" (dưới VPS GPU). Vẽ lại khi trạng thái / thời gian còn lại / máy đang mở đổi (không nháy màn)."""
        slot = getattr(self, "vm_slot", None)
        if slot is None or not slot.winfo_exists(): return
        try: sig = json.dumps([vm_sig(data, getattr(self, "prof", None)), sorted(self.docked_pids())], default=str)
        except Exception: sig = None
        if sig is not None and sig == getattr(self, "_vm_sig", None): return
        self._vm_sig = sig
        for w in slot.winfo_children(): w.destroy()
        if not vm_items(data): return
        try: vm_cards(self, slot, data, prof=getattr(self, "prof", None))
        except Exception: log("vm cards:", traceback.format_exc())

    def _paint_vps(self, data):
        """21.11k · Máy của tôi: thẻ VPS GPU đầy đủ như thẻ Cloud Phone (▶ Điều khiển mở thêm ô bên phải — mở được nhiều máy cùng lúc, Gia hạn, Khác ▾ có Huỷ máy).
           Trang 🖥 VPS GPU chỉ còn để mua. Vẽ lại khi trạng thái / thời gian còn lại / máy đang mở đổi (không nháy màn)."""
        slot = getattr(self, "vps_slot", None)
        if slot is None or not slot.winfo_exists(): return
        now_ = now_utc(); vmp = getattr(self, "vm_pcs", set())
        items = [x for x in ((data or {}).get("items") or []) if isinstance(x, dict) and not vps_hidden(x, now_) and str((x.get("pc") or {}).get("id") or "") not in vmp]
        if data: data = dict(data, items=items)                                          # 27/11: máy ảo VPS NVMe nằm ở mục riêng
        try:
            sig = json.dumps([vps_sig({"items": items}), sorted(self.docked_pids()), pc_maint_msg(getattr(self, "prof", None)), bool((data or {}).get("cancel")),
                              bool((data or {}).get("power")), bool((data or {}).get("rename")), [x.get("label") for x in items], prefs().get("vps_min"),
                              [fmt_left(x["until"]) if x.get("until") else "" for x in items], [x.get("hide_at") for x in items]], sort_keys=True, default=str)
        except Exception: sig = None
        if sig is not None and sig == getattr(self, "_vps_sig", None): return
        self._vps_sig = sig
        for w in slot.winfo_children(): w.destroy()
        if not items: return
        try: vps_cards(self, slot, data, more=True, prof=getattr(self, "prof", None), mt_bar=True)
        except Exception: log("vps cards:", traceback.format_exc())

    def _rows_sig(self, rows):
        """Dấu vân tay của mọi thứ đang vẽ trong danh sách máy (máy + dòng "còn … ngày" + quyền admin + cờ bắt buộc cập nhật)."""
        try:
            vps_any = any(isinstance(x, dict) and x.get("state") in ("active", "waiting") for x in ((getattr(self, "vps_last", None) or {}).get("items") or []))
            return json.dumps([must_update(), (getattr(self, "prof", None) or {}).get("role"), sorted(self.docked_pids()), vps_any, rows,
                               [fmt_left(p["expires_at"]) if p.get("expires_at") else "" for p in rows]], sort_keys=True, default=str)
        except Exception: return None

    def render(self, rows):
        tk = self.tk; self.rows_last = rows
        self._wall_rows(rows)                             # 17/11d: trang ▦ Xem tất cả (nếu đang mở) cập nhật theo
        vt = getattr(self, "vt", None)
        if vt is not None and vt.alive(): return vt.render(rows)      # 12/12a (#108): giao diện mới — chồng thẻ tự so chữ ký, chỉ vẽ lại khi đổi
        if not self.list.winfo_exists(): return
        sig = self._rows_sig(rows)                          # 17/11c: 20 giây app tự hỏi máy chủ 1 lần — không có gì đổi thì GIỮ NGUYÊN các thẻ (hết nháy màn)
        same = sig is not None and sig == self._list_sig and bool(self.list.winfo_children())
        self._list_sig = sig
        if not same:
            for w in self.list.winfo_children(): w.destroy()
        if must_update():                                  # app quá cũ: không cho mở / thuê máy tới khi cập nhật
            if not same:
                tk.Label(self.list, text="Cần cập nhật app để dùng tiếp", font=self.f_h2, fg=TXT, bg=BG).pack(pady=(40, 6))
                tk.Label(self.list, text="Bấm ⬇ Cập nhật ngay ở dải đỏ phía trên — app tự tải, thay bản mới và mở lại.", font=self.f_t, fg=DIM, bg=BG).pack()
                self.msg = tk.Label(self.list, bg=BG)
            return
        if self._fast: self.root.after_cancel(self._fast); self._fast = None
        if any(p.get("status") in ("pending", "cancelling") or p.get("pending_ram") is not None for p in rows):
            self._fast = self.root.after(6000, lambda: self.refresh(quiet=True))         # máy đang tạo / nâng cấp → cập nhật nhanh hơn
        if not rows:
            if not same:
                if any(isinstance(x, dict) and x.get("state") in ("active", "waiting") for x in ((getattr(self, "vps_last", None) or {}).get("items") or [])):
                    r_ = tk.Frame(self.list, bg=BG); r_.pack(fill="x", padx=16, pady=(14, 4))      # 21.11k: khách chỉ có VPS GPU → 1 dòng gọn mời thuê Cloud Phone
                    tk.Label(r_, text=L("☁️ Bạn chưa có Cloud Phone.", "☁️ No cloud phones yet."), font=self.f_t, fg=DIM, bg=BG).pack(side="left")
                    self.btn(r_, L("+ Thuê Cloud Phone", "+ Rent a cloud phone"), self.open_order, "ghost", padx=11, pady=4, font=(FONT, 9, "bold")).pack(side="right")
                else:
                    tk.Label(self.list, text="Bạn chưa có máy nào.", font=self.f_h2, fg=TXT, bg=BG).pack(pady=(40, 6))
                    tk.Label(self.list, text="Thuê máy ngay trong app — chọn cấu hình, thanh toán bằng số dư.", font=self.f_t, fg=DIM, bg=BG).pack()
                    self.btn(self.list, "+ Thuê máy", self.open_order).pack(pady=14)
                self.msg = tk.Label(self.list, bg=BG)
            return
        if not same:
            self.msg = tk.Label(self.list, bg=BG)
            self._cards = [self._card(p) for p in rows]
            self._lay_cards(True)
        if self.open_id:
            pid, self.open_id = self.open_id, None
            if any(str(p.get("id")) == pid for p in rows): self.open_machine(pid)

    def _lay_cards(self, force=False):
        """Xếp thẻ máy thành lưới theo bề ngang: cửa sổ thường = 1 cột (như điện thoại); kéo rộng / phóng to = 2–3 cột → nhìn được nhiều máy cùng lúc."""
        try:
            cards = [c for c in getattr(self, "_cards", []) if c.winfo_exists()]
            n = max(1, min(3, int(self.list.winfo_width() // self.tk.px(500))))
            if not cards or (not force and n == getattr(self, "_ncol", 0)): return
            self._ncol = n
            for j in range(3): self.list.grid_columnconfigure(j, weight=1 if j < n else 0, uniform="card" if j < n else "")
            for i, c in enumerate(cards): c.grid(row=i // n, column=i % n, sticky="nsew", padx=8, pady=(0, 10))
        except Exception: log("cards:", traceback.format_exc())

    def _card(self, p):
        """Thẻ 1 máy (17/11c: bo góc, nhãn trạng thái dạng chip, nút viên thuốc — giống thẻ máy của app điện thoại). Trả về khung thẻ (chưa xếp chỗ)."""
        tk = self.tk
        c = tk.Frame(self.list, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        row = tk.Frame(c, bg=CARD); row.pack(fill="x", padx=16, pady=(13, 3))
        tk.Label(row, text=p.get("name") or "Máy", font=(FONT, 13, "bold"), fg=TXT, bg=CARD).pack(side="left")
        st, col = STATUS.get(p.get("status"), (p.get("status") or "", DIM))
        tk.Label(row, text="● " + st, font=(FONT, 9, "bold"), tint=col, padx=10, pady=3).pack(side="right")
        info = f"{p.get('ram')}GB RAM · {p.get('cpu')} nhân{paid_tag(p)} · {p.get('res') or ''} · {p.get('fps') or 30} FPS · Android {p.get('android') or '9'}"
        if p.get("real_device"): info = f"📱 Máy thật · {real_model_name(p.get('real_model'))} · Android {p.get('android') or '?'} · {p.get('ram')}GB RAM"   # 28/11 · SQL v70
        if p.get("shared"): info += " · được chia sẻ"
        tk.Label(c, text=info, font=self.f_t, fg=DIM, bg=CARD, anchor="w").pack(fill="x", padx=16)
        if p.get("expires_at"):                                    # còn dưới 1 ngày → vàng · hết hạn → đỏ (nhìn là biết máy nào cần gia hạn)
            lf = left_secs(p["expires_at"])
            tk.Label(c, text="⏱ " + fmt_left(p["expires_at"]), font=self.f_s, fg=BAD if lf <= 0 else WARN if lf < 86400 else DIM, bg=CARD, anchor="w").pack(fill="x", padx=16, pady=(2, 0))
        if p.get("status") == "error" and p.get("error"): tk.Label(c, text=p["error"], font=self.f_s, fg=BAD, bg=CARD, anchor="w", wraplength=440, justify="left").pack(fill="x", padx=16)
        if p.get("status") == "error" and p.get("replaces") and not p.get("shared"):       # máy mới của lệnh đổi Android → khách tự thử lại
            self.btn(c, "🔁 Thử tạo lại máy", lambda q=p: self.switch_retry(q), "soft", padx=10, pady=4).pack(anchor="w", padx=16, pady=(6, 0))
        if int(num(p.get("trial_hours"))) > 0 and p.get("status") != "error":
            tk.Label(c, text=f"🎁 Máy dùng thử {int(num(p.get('trial_hours')))} giờ — hết giờ máy và dữ liệu tự xoá, không gia hạn được.", font=self.f_s, fg=WARN, bg=CARD,
                     anchor="w", wraplength=440, justify="left").pack(fill="x", padx=16)
        if p.get("replaces") and p.get("status") in ("pending", "creating"):
            tk.Label(c, text=self.switch_note(p), font=self.f_s, fg=WARN, bg=CARD,
                     anchor="w", wraplength=440, justify="left").pack(fill="x", padx=16)
        elif self.switching(p):
            tk.Label(c, text="🔄 Đang đổi Android: máy mới đang tạo, máy này vẫn dùng được tới lúc đó rồi tự xoá.", font=self.f_s, fg=WARN, bg=CARD,
                     anchor="w", wraplength=440, justify="left").pack(fill="x", padx=16)
        elif p.get("status") == "active" and str(p.get("error") or "").startswith(("Đổi Android", "Đổi máy chủ")):
            tk.Label(c, text=p["error"], font=self.f_s, fg=BAD, bg=CARD, anchor="w", wraplength=440, justify="left").pack(fill="x", padx=16)
        if p.get("pending_ram") is not None:
            tk.Label(c, text=f"⏳ Đang nâng cấp lên {p.get('pending_ram')}GB · {p.get('pending_cpu')} nhân…", font=self.f_s, fg=WARN, bg=CARD, anchor="w").pack(fill="x", padx=16)
        bar = tk.Frame(c, bg=CARD); bar.pack(fill="x", padx=16, pady=(11, 14))
        st = p.get("status"); adm = (getattr(self, "prof", None) or {}).get("role") == "admin"
        active = st == "active" and (not p.get("locked") or adm)                 # admin: toàn quyền (kể cả máy bị khoá, lúc bảo trì)
        on = str(p["id"]) in self.docked_pids()                                 # 17/11d: máy đang mở ở ô bên phải (17/11e: nhiều máy)
        b = self.btn(bar, L("▶  Đang mở", "▶  Open now") if on else "▶  Điều khiển", lambda pid=str(p["id"]): self.open_machine(pid), padx=18, pady=8)
        if on: b.config(bg="#2fd9a6", fg="#03261b")
        b.pack(side="left")
        if not active: b.config(state="disabled", bg=LINE)
        if active and not p.get("real_device"): self.btn(bar, "Khởi động lại", lambda q=p: self.reboot(q), "ghost", pady=8).pack(side="left", padx=8)
        if p.get("shared"): return c                                # máy người khác chia sẻ: chỉ điều khiển
        mo = self.btn(bar, "Khác ▾", None, "ghost", padx=12, pady=8); mo.config(command=lambda q=p, w=mo: self.more(q, w)); mo.pack(side="right")
        if st in ("active", "expired") and not p.get("is_free"):
            self.btn(bar, "Gia hạn", lambda q=p: self.open_renew(q), "ghost", pady=8).pack(side="right", padx=(0, 6))
        return c

    def reboot(self, p):
        import tkinter.messagebox as mb
        if not mb.askyesno("Khởi động lại", f"Khởi động lại máy “{p.get('name')}”? Mất khoảng 1 phút."): return
        def job():
            try:
                CpClient(self.auth, p["id"]).json("POST", "reboot", {})
                self.ui(lambda: mb.showinfo("CloudBlue", "Đang khởi động lại máy — chờ khoảng 1 phút rồi mở lại."))
            except Exception as e:
                m = str(e); self.ui(lambda m=m: mb.showerror("CloudBlue", m))
        threading.Thread(target=job, daemon=True).start()

    def _sec_tick(self):
        self._sec_check(False)
        try: self.root.after(60000, self._sec_tick)
        except Exception: pass

    def _sec_check(self, force=False):
        """13/12a · #131: phiên này bị đăng xuất từ nơi khác → về màn đăng nhập; KHÔNG đụng tài khoản admin."""
        if self._sec_busy or not self.auth.logged_in: return
        prof = getattr(self, "prof", None)
        if not isinstance(prof, dict) or not prof or prof.get("role") == "admin": return
        now = time.time()
        if not force and now - self._sec_t < 20: return
        self._sec_busy = True; self._sec_t = now
        def job():
            try:
                if self.auth.session_ok() == 0:
                    msg = L("Tài khoản vừa đổi mật khẩu hoặc đã đăng xuất khỏi mọi thiết bị — hãy đăng nhập lại.",
                            "This account's password was changed or it was signed out of all devices — please log in again.")
                    self.ui(lambda m=msg: (self.auth.logout(), self.show_login(m)))
            finally:
                self._sec_busy = False
        threading.Thread(target=job, daemon=True).start()

    def _admin_mfa_check(self):
        """13/12a · #131: admin đã bật 2 bước mà phiên chưa nhập mã → mở MfaDlg 1 lần mỗi phiên chạy."""
        if self._mfa_asked or not self.auth.logged_in: return
        prof = getattr(self, "prof", None)
        if not isinstance(prof, dict) or prof.get("role") != "admin": return
        self._mfa_asked = True
        def job():
            try:
                if self.auth.is_admin_now():
                    self._mfa_need = False; self._mfa_fid = None; return
                fid = self.auth.mfa_factor()
                if fid:
                    self._mfa_need = True; self._mfa_fid = fid
                    self.ui(lambda f=fid: MfaDlg(self, f))
            except Exception: pass
        threading.Thread(target=job, daemon=True).start()

    def logout(self):
        tok = self.auth.s.get("access", "")
        threading.Thread(target=self.auth.logout_server, args=(tok,), daemon=True).start()   # 13/12a · #131
        self.prof = None; self._mfa_asked = False; self._mfa_need = False; self._mfa_fid = None
        self.auth.logout(); self.show_login()

    def run(self): self.root.mainloop()


def skin_selftest():
    """17/11c · dựng thử VỎ GIAO DIỆN ngay trên máy đóng gói (GitHub Actions = Windows thật, đúng bản Tk nằm trong exe): ảnh PNG tự vẽ nạp được + đúng màu,
       nút viên thuốc đúng cỡ + bấm được, thẻ bo đủ 4 góc, ô nhập / thanh kéo / công tắc chạy. Trả 1 dòng tóm tắt; sai chỗ nào → ném lỗi (selftest FAIL)."""
    import tkinter as tk
    try: root = tk.Tk()
    except Exception as e: return f"skin: bỏ qua (máy này không mở được cửa sổ Tk: {e})"
    try:
        root.withdraw(); sk = Skin(tk, root); hits = []
        top = sk.Toplevel(root); top.configure(bg=BG); top.geometry("560x460+40+40")
        card = sk.Frame(top, bg=CARD, highlightbackground=LINE, highlightthickness=1); card.pack(fill="x", padx=18, pady=14)
        sk.Label(card, text="Máy thử", font=(FONT, 12, "bold"), fg=TXT, bg=CARD).pack(anchor="w", padx=16, pady=(12, 2))
        chip = sk.Label(card, text="● Đang chạy", font=(FONT, 9, "bold"), tint=OK, padx=10, pady=3); chip.pack(anchor="w", padx=16)
        b = sk.Button(card, text="▶  Điều khiển", command=lambda: hits.append(1), kind="primary", font=(FONT, 10, "bold"), padx=18, pady=8); b.pack(side="left", padx=16, pady=12)
        g = sk.Button(card, text="Gia hạn", command=None, kind="ghost", font=(FONT, 10, "bold")); g.pack(side="right", padx=16)
        wide = sk.Button(top, text="Thuê máy", command=None, kind="primary"); wide.pack(fill="x", padx=18)
        e = sk.Entry(top, font=(FONT, 11)); e.pack(fill="x", padx=18, pady=10, ipady=4); e.insert(0, "abc")
        var = tk.IntVar(value=100); sc = sk.Scale(top, from_=80, to=130, resolution=5, variable=var); sc.pack(fill="x", padx=18)
        bv = tk.BooleanVar(value=False); cb = sk.Checkbutton(top, text="  công tắc", variable=bv, fg=TXT, bg=BG); cb.pack(anchor="w", padx=18)
        t_end = time.time() + 4.0
        while time.time() < t_end:                        # chờ cửa sổ dựng xong (các nút nhận cỡ thật rồi mới vẽ nền)
            root.update_idletasks(); root.update()
            if b._img is not None and wide._img is not None and chip._img is not None and card._c: break
            time.sleep(0.02)
        names = set(root.tk.splitlist(root.tk.call("image", "names")))
        def has(w, opt="-image"): return str(root.tk.call(str(w), "cget", opt)) in names
        try:
            px = sk.rr(40, 20, 8, "#000000", ACC).get(20, 10)
            px = tuple(int(v) for v in (px if isinstance(px, (tuple, list)) else str(px).split()))[:3]
        except Exception as ex: px = ("không đọc được điểm ảnh", str(ex))
        b.event_generate("<ButtonPress-1>", x=4, y=4); b.event_generate("<ButtonRelease-1>", x=4, y=4); cb.invoke(); var.set(120); root.update()
        errs = []
        if sk._bad: errs.append("ảnh PNG tự vẽ không nạp được")
        if px != sk.rgb(ACC): errs.append(f"màu ảnh sai {px}")
        if not (has(b) and has(g) and has(chip) and has(wide)): errs.append("nút / chip chưa có ảnh nền")
        rw, rh = b.winfo_reqwidth(), b.winfo_reqheight(); nw, nh = b._nat               # Tk phải hiểu width / height của nút có ảnh là ĐIỂM ẢNH (lệch vài điểm thì được)
        if not (0.7 * nw - 4 <= rw <= 1.35 * nw + 12 and 0.7 * nh - 4 <= rh <= 1.35 * nh + 12): errs.append(f"cỡ nút {rw}x{rh} lệch cỡ tính {nw}x{nh}")
        if wide.winfo_width() < 400 or wide._wh != (wide.winfo_width(), wide.winfo_height()): errs.append(f"nút kéo giãn {wide.winfo_width()} / {wide._wh}")
        if not (card._c and len(card._c) == 4 and all(has(c) for c in card._c)): errs.append("thẻ chưa bo đủ 4 góc")
        if e.get() != "abc" or e._box.winfo_height() <= e.winfo_height(): errs.append("ô nhập bo tròn")
        if hits != [1]: errs.append(f"bấm nút không gọi lệnh {hits}")
        if bv.get() is not True or not has(cb, "-selectimage"): errs.append("công tắc")
        if sc.get() != 120: errs.append("thanh kéo")
        try:                                                   # 17/11d: trang + lớp phủ dựng được
            Pg, Sh = page_classes(tk)
            class _D: app = None; title_lab = None
            pg = Pg(top, _D(), bg=BG); pg.title("x"); pg.geometry("1x1"); pg.protocol("WM_DELETE_WINDOW", None); pg.configure(bg=CARD)
            sh = Sh(top, 120, 80, bg=BG); sh.title("y"); sh.destroy(); pg.destroy()
        except Exception as ex: errs.append(f"trang: {ex}")
        if errs: raise RuntimeError("skin: " + " · ".join(errs))
        return (f"skin ok · Tk {root.tk.call('info', 'patchlevel')} · dp {sk.dp:.2f} · nút {b.winfo_width()}x{b.winfo_height()} · {len(names)} ảnh"
                f" · ppm {'có' if ppm_ok(root) else 'không (dùng png)'} · ô máy {'có' if W32().ok else 'không'}")
    finally:
        try: root.destroy()
        except Exception: pass


def selftest(out):
    """Mở thử mọi thư viện cửa sổ máy cần (giải mã H.264, cửa sổ GPU, tkinter) → ghi kết quả ra file."""
    res = []
    try:
        import av, numpy, pygame, tkinter, ssl, brstream, qrcodegen, bluepc_en   # noqa: F401,E401
        from pygame._sdl2.video import Window, Renderer, Texture                 # noqa: F401
        ctx = av.CodecContext.create("h264", "r"); ctx.options = {"flags": "+low_delay"}
        res.append(f"av {av.__version__} · pygame {pygame.version.ver} · numpy {numpy.__version__} · {ssl.OPENSSL_VERSION}")
        res.append(f"procs {len(procs_at(sys.executable))} · app folder ok {app_folder_ok(HERE)}")    # đọc được tiến trình (cần cho tự cập nhật)
        pygame.init()
        try:
            w = Window("selftest", size=(64, 64), hidden=True); r = Renderer(w)
            s = pygame.image.frombuffer(numpy.zeros((16, 16, 3), numpy.uint8).tobytes(), (16, 16), "RGB")
            Texture.from_surface(r, s).draw(dstrect=(0, 0, 16, 16)); r.present(); res.append("gpu ok")
        except Exception as e: res.append(f"gpu: {e} (dùng CPU)")
        pygame.quit()
        try: res.append(sync_selftest())                  # 18/11b: sổ ghi 🔗 đồng bộ (bộ nhớ dùng chung) — chỉ báo, không làm đỏ lần build
        except Exception as e: res.append(f"đồng bộ: LỖI {e}")
        try:
            import rtclink                                # 06/12a: kiểm tra thư viện đường UDP (aiortc) trong bản đóng gói
            res.append("rtc ok" if rtclink.available() else f"rtc off: {rtclink.IMPORT_ERROR}")
        except Exception as e: res.append(f"rtc: LỖI {e}")
        res.append(skin_selftest())                       # 17/11c: vỏ giao diện dựng được trên đúng bản Tk đi kèm exe — hỏng → FAIL → bản này KHÔNG phát hành
        res.insert(0, "OK")
    except Exception:
        res.insert(0, "FAIL"); res.append(traceback.format_exc())
    with open(out, "w", encoding="utf-8") as f: f.write("\n".join(res) + "\n")


def main():
    if os.name == "nt":
        try:
            import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(2)      # chữ / hình nét trên màn hình phóng to 125–150%
        except Exception: pass
    args = sys.argv[1:]
    if len(args) >= 3 and args[0] == "--sy-probe": return sy_probe(args[1], args[2])      # 18/11b: tiến trình con của bước thử 🔗 đồng bộ
    if len(args) >= 2 and args[0] == "--selftest":                 # GitHub Actions: kiểm tra bản exe có đủ thư viện trước khi đưa khách
        return selftest(args[1])
    if len(args) >= 3 and args[0] == "--finish-update":              # bản mới vừa tải: thay thư mục app cũ rồi mở lại app
        t = args.index("--test") if "--test" in args else -1
        o = args.index("--open") if "--open" in args else -1
        oid = args[o + 1] if 0 <= o < len(args) - 1 and UUID_RE.fullmatch(args[o + 1]) else None
        try: wp = int(args[2])
        except ValueError: wp = 0
        return run_finish_update(args[1], wp, args[t + 1] if 0 <= t < len(args) - 1 else None, oid)
    if len(args) >= 1 and args[0] == "--update":                      # nút cập nhật trong cửa sổ máy: tải bản mới → mở lại đúng máy đó
        rid = args[1] if len(args) >= 2 and UUID_RE.fullmatch(args[1]) else None
        return Launcher(upd_mode=True, reopen=rid).run()
    if len(args) >= 2 and args[0] == "--view":
        def opt(k):
            i = args.index(k) if k in args else -1
            return args[i + 1] if 0 <= i < len(args) - 1 else None
        return run_viewer(args[1], opt("--dock"), opt("--ipc"), opt("--tok"), "--pc" in args)      # 17/11d: --dock <khung> = gắn vào ô bên phải của app · 21/11: --pc = máy PC thật
    if len(args) >= 2 and args[0] == "--tools":
        if not UUID_RE.fullmatch(args[1]) or not Auth().logged_in: return
        return Launcher(tools_for=args[1]).run()
    link = next((a for a in args if a.lower().startswith("blueroblox:")), "")
    m = UUID_RE.search(link)
    open_id = m.group(0) if m else None
    register_protocol()
    if open_id and link.lower().startswith("blueroblox://pc/"):          # 21/11: web bấm "Mở bằng app" cho máy PC (VPS GPU)
        if Auth().logged_in: spawn_viewer(open_id, "--view", "--pc"); return
        open_id = None                                     # chưa đăng nhập → mở app, đăng nhập xong mở máy từ danh sách VPS GPU
    if open_id and Auth().logged_in:
        spawn_viewer(open_id); return                     # bấm "Mở bằng app" trên web → mở thẳng cửa sổ máy
    Launcher(open_id, updated="--updated" in args).run()


if __name__ == "__main__":
    main()
