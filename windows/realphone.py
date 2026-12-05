# -*- coding: utf-8 -*-
"""
realphone.py — Vòng đời ĐIỆN THOẠI THẬT cho thuê (chuẩn bị · ngủ đông · đánh thức · xoá sạch mềm · kiểm).

Mọi hàm giao tiếp thiết bị đều nhận callable `sh(cmd, timeout=30) -> (code, out)` (và tuỳ chọn
`install(apk_path) -> (code, out)`), KHÔNG tự gọi `adb` / `subprocess`.

Ràng buộc an toàn:
- KHÔNG BAO GIỜ khôi phục cài đặt gốc (mất Gỡ lỗi USB / root, dính FRP).
- KHÔNG vượt FRP / KG / mật khẩu khoá màn hình của khách.
- Tắt app bằng `pm disable-user --user 0` (đảo được), không đụng các gói hệ thống trong NEVER_TOUCH.
"""

import re
import shlex
import time

# ---------------------------------------------------------------------------
# Hằng số gói ứng dụng & màn chính
# ---------------------------------------------------------------------------

LAUNCHER_PKG = "vn.cloudblue.launcher"
LAUNCHER_HOME = "vn.cloudblue.launcher/.Home"

# Khách chỉ thấy các app này (+ app khách tự cài)
KEEP_VISIBLE = {
    "com.android.chrome",
    "com.android.vending",
}

# 05/12 (Claude): chỉ ẩn BIỂU TƯỢNG (tắt đúng 1 activity, cần root) — app vẫn chạy ngầm. Magisk: khách mở ra tắt quyền root của shell
# là máy không tự xoá sạch được nữa. Mở lại khi cần: adb shell su -c 'pm enable com.topjohnwu.magisk/.ui.MainActivity'
HIDE_ICON = ("com.topjohnwu.magisk/.ui.MainActivity",)

# Gói tuyệt đối không tắt / không gỡ (tên chính xác)
NEVER_TOUCH = KEEP_VISIBLE | {
    # Android cốt lõi / SystemUI / Settings / màn chính dự phòng
    "android",
    "com.android.systemui",
    "com.android.settings",
    "com.sec.android.app.launcher",  # giữ làm dự phòng nếu CloudBlue Home lỗi
    # GMS / GSF / WebView
    "com.google.android.gms",
    "com.google.android.gsf",
    "com.google.android.gsf.login",
    "com.google.android.webview",
    "com.android.webview",
    "com.google.android.trichromelibrary",
    # Bàn phím
    "com.samsung.android.honeyboard",
    "com.google.android.inputmethod.latin",
    "com.sec.android.inputmethod",
    # Điện thoại / Telecom / Shell
    "com.android.phone",
    "com.android.server.telecom",
    "com.android.telecom",
    "com.android.shell",
    # Root / CloudBlue / Quyền / Trình cài đặt gói
    "com.topjohnwu.magisk",
    "vn.cloudblue.launcher",
    "vn.cloudblue.realguard",
    "com.android.permissioncontroller",
    "com.google.android.permissioncontroller",
    "com.google.android.packageinstaller",
    "com.android.packageinstaller",
}

# Tiền tố gói tuyệt đối không đụng
NEVER_TOUCH_PREFIXES = (
    "com.google.android.trichromelibrary",
    "com.android.providers.",
    "com.samsung.android.providers.",
)

# Từ khoá trong tên gói tuyệt đối không đụng (radio / mạng / kết nối)
NEVER_TOUCH_KEYWORDS = (
    "ims",
    "telephony",
    "wifi",
    "bluetooth",
    "nfc",
)

# Gói rác Samsung + 2 gói cập nhật OTA (OTA ghi đè recovery đã vá -> mất root)
SAMSUNG_BLOAT = {
    # Bixby
    "com.samsung.android.bixby.agent",
    "com.samsung.android.bixby.agent.dummy",
    "com.samsung.android.bixby.service",
    "com.samsung.android.bixby.wakeup",
    "com.samsung.android.bixbyvision.framework",
    "com.samsung.android.visionintelligence",
    "com.samsung.android.app.routines",
    "com.samsung.systemui.bixby2",
    # Galaxy Store
    "com.sec.android.app.samsungapps",
    "com.sec.android.app.billing",
    # Samsung Pay / Pass
    "com.samsung.android.spay",
    "com.samsung.android.spayfw",
    "com.samsung.android.samsungpass",
    "com.samsung.android.samsungpassautofill",
    # Facebook cài sẵn
    "com.facebook.katana",
    "com.facebook.system",
    "com.facebook.appmanager",
    "com.facebook.services",
    # OneDrive
    "com.microsoft.skydrive",
    # Game Launcher / Game Tools / GOS
    "com.samsung.android.game.gamehome",
    "com.samsung.android.game.gametools",
    "com.samsung.android.game.gos",
    # AR Zone
    "com.samsung.android.arzone",
    "com.samsung.android.aremoji",
    "com.samsung.android.ardrawing",
    "com.samsung.android.livestickers",
    # Samsung Health
    "com.sec.android.app.shealth",
    # Samsung Members
    "com.samsung.android.voc",
    # SmartThings
    "com.samsung.android.oneconnect",
    # Samsung Free / Samsung Daily / Bixby Home
    "com.samsung.android.app.spage",
    # Samsung Internet
    "com.sec.android.app.sbrowser",
    # Cập nhật phần mềm OTA (chặn để tránh mất recovery đã vá Magisk)
    "com.wssyncmldm",
    "com.sec.android.soagent",
}

# Các gói cần `pm clear` khi xoá sạch mềm
CLEAR_PKGS = (
    "com.android.chrome",
    "com.android.vending",
    "com.google.android.gms",
    "com.google.android.gsf",
    "com.sec.android.app.sbrowser",
)

# Thư mục chuẩn trên /sdcard cần giữ / tạo lại sau khi dọn
STANDARD_SDCARD_DIRS = (
    "DCIM",
    "Download",
    "Pictures",
    "Movies",
    "Music",
    "Documents",
    "Alarms",
    "Notifications",
    "Ringtones",
    "Podcasts",
    "Audiobooks",
    "Recordings",
)

# Mục do hệ thống / thư viện ảnh tự tạo trong thư mục chuẩn — không phải file khách (05/12, đo trên S10 thật)
_MEDIA_JUNK = (".thumbnails", ".nomedia")
_MEDIA_JUNK_PREFIX = (".pending-", ".trashed-")

_ALLOWED_SDCARD_TOP = set(STANDARD_SDCARD_DIRS) | {"Android", ".", ".."}

_S10_RE = re.compile(r"^(?:SM-)?G97[0357]", re.IGNORECASE)
# Các dòng Samsung S7 / S9 / S10 được CloudBlue ROM Tool hỗ trợ tự root
ROOT_MODELS = ("SM-G930", "SM-G935", "SM-G960", "SM-G965", "SM-G970", "SM-G973", "SM-G975", "SM-G977")
_PKG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.]*$")
_ACCOUNT_LINE_RE = re.compile(r"^Account\s*\{name=.*,\s*type=.*\}$")
_ACCOUNTS_HDR_RE = re.compile(r"^Accounts:\s*\d*$")
_WIFI_SEC_RE = re.compile(
    r"^(?:open|none|wep|owe|wpa\d?|eap|sae|psk|dpp|passpoint|osen|ft|unknown)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Hàm thuần (KHÔNG gọi sh)
# ---------------------------------------------------------------------------

def is_never_touch(pkg: str) -> bool:
    """True nếu gói thuộc danh sách tuyệt đối không tắt / không gỡ."""
    if not pkg:
        return True
    p = pkg.strip()
    if p in NEVER_TOUCH:
        return True
    if p.startswith(NEVER_TOUCH_PREFIXES):
        return True
    low = p.lower()
    return any(kw in low for kw in NEVER_TOUCH_KEYWORDS)


def parse_pkgs(out: str) -> list:
    """Đọc danh sách tên gói từ output `pm list packages` (đã sắp xếp, bỏ trùng)."""
    pkgs = set()
    for ln in (out or "").splitlines():
        s = ln.strip()
        if s.startswith("package:"):
            pkg = s.split(":", 1)[1].strip()
            if pkg:
                pkgs.add(pkg)
    return sorted(pkgs)


def parse_launcher_pkgs(out: str) -> list:
    """Đọc các gói có biểu tượng màn chính từ `cmd package query-activities --brief -a MAIN -c LAUNCHER`."""
    pkgs = set()
    for ln in (out or "").splitlines():
        s = ln.strip()
        if "/" in s and " " not in s and not s.startswith(("Activity", "priority")):
            pkg = s.split("/", 1)[0].strip()
            if "." in pkg and _PKG_RE.fullmatch(pkg):
                pkgs.add(pkg)
    return sorted(pkgs)


def parse_home_activity(out: str) -> str:
    """Đọc component màn chính từ `cmd package resolve-activity --brief -a MAIN -c HOME`."""
    for ln in reversed((out or "").splitlines()):
        s = ln.strip()
        if "/" in s and " " not in s and not s.startswith(("Activity", "priority", "No")):
            pkg = s.split("/", 1)[0].strip()
            if "." in pkg and _PKG_RE.fullmatch(pkg):
                return s
    return ""


def plan_disable(launcher_pkgs, all_pkgs, already_disabled=()) -> list:
    """Danh sách gói cần `pm disable-user --user 0`:
    (launcher_pkgs ∪ (SAMSUNG_BLOAT ∩ all_pkgs)) − NEVER_TOUCH − already_disabled.
    """
    candidates = set(launcher_pkgs or ()) | (SAMSUNG_BLOAT & set(all_pkgs or ()))
    dis = set(already_disabled or ())
    return sorted(p for p in candidates if not is_never_touch(p) and p not in dis)


def plan_uninstall(user_pkgs_now, baseline_user_pkgs, keep=()) -> list:
    """Danh sách app khách tự cài cần gỡ: `pm list packages -3` hiện tại − ảnh gốc − keep − NEVER_TOUCH."""
    base = set(baseline_user_pkgs or ())
    kp = set(keep or ())
    return sorted(
        p
        for p in set(user_pkgs_now or ())
        if p not in base and p not in kp and not is_never_touch(p)
    )


def parse_accounts(dumpsys_account_out: str) -> int:
    """Đếm số tài khoản từ `dumpsys account`, chỉ tính các dòng `Account {name=..., type=...}` trong phần `Accounts:`."""
    count = 0
    in_accounts = False
    for raw in (dumpsys_account_out or "").splitlines():
        s = raw.strip()
        if not s:
            in_accounts = False
            continue
        if _ACCOUNTS_HDR_RE.match(s):
            in_accounts = True
            continue
        if in_accounts:
            if _ACCOUNT_LINE_RE.match(s):
                count += 1
            else:
                in_accounts = False
    return count


def parse_lock(out_locksettings_get_disabled: str, out_dumpsys_lock: str) -> str:
    """Xác định trạng thái khoá màn hình: 'none' | 'swipe' | 'secure' | 'unknown'."""
    disabled = None
    for raw in reversed((out_locksettings_get_disabled or "").splitlines()):
        s = raw.strip().lower()
        if not s:
            continue
        if s == "true":
            disabled = True
            break
        if s == "false":
            disabled = False
            break

    dl = out_dumpsys_lock or ""
    if disabled is None:
        m_dis = re.search(r"\blockscreen\.disabled\s*[:=]\s*(1|0|true|false)\b", dl, re.IGNORECASE)
        if m_dis:
            val = m_dis.group(1).lower()
            disabled = val in ("1", "true")

    secure = None
    sec_matches = re.findall(
        r"\b(?:secure|mIsSecure|isSecure|isKeyguardSecure|isDeviceSecure)\s*[:=]\s*(true|false)\b",
        dl,
        re.IGNORECASE,
    )
    if sec_matches:
        lows = [v.lower() for v in sec_matches]
        secure = True if "true" in lows else False

    if secure is None:
        m_cred = re.search(
            r"\bCredentialType\s*[:=]\s*(PIN|PASSWORD|PATTERN|NONE|-1|\d+)\b",
            dl,
            re.IGNORECASE,
        )
        if m_cred:
            v = m_cred.group(1).upper()
            if v in ("NONE", "-1", "0"):
                secure = False
            else:
                secure = True

    if secure is None:
        m_qual = re.search(r"\bQuality\s*[:=]\s*(?:0x)?([0-9a-fA-F]+)\b", dl)
        if m_qual:
            secure = int(m_qual.group(1), 16) > 0

    if secure is True:
        return "secure"
    if disabled is True:
        return "none"
    if disabled is False and secure is False:
        return "swipe"
    return "unknown"


def parse_wifi_networks(out: str) -> list:
    """Đọc danh sách `[(id, ssid)]` từ `cmd wifi list-networks`."""
    nets = []
    for raw in (out or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        low = s.lower()
        if low.startswith(("network id", "no networks", "error", "exception")):
            continue
        m = re.match(r"^(\d+)\s+(.+)$", s)
        if not m:
            continue
        net_id = int(m.group(1))
        rest = m.group(2).strip()
        # Định dạng chuẩn AOSP: "%-15d %-32s %s" -> cột SSID và Security type cách nhau >= 2 khoảng trắng
        parts = re.split(r"\s{2,}", rest)
        if len(parts) >= 2:
            ssid = parts[0].strip()
        else:
            tokens = rest.rsplit(None, 1)
            if len(tokens) == 2 and _WIFI_SEC_RE.match(tokens[1]):
                ssid = tokens[0].strip()
            else:
                ssid = rest
        if len(ssid) >= 2 and ssid[0] == '"' and ssid[-1] == '"':
            ssid = ssid[1:-1]
        nets.append((net_id, ssid))
    return nets


def parse_current_wifi_ssid(out: str) -> str:
    """Đọc SSID Wi-Fi đang kết nối từ `cmd wifi status` (hoặc `dumpsys wifi`)."""
    text = out or ""
    m = re.search(r'Wifi is connected to "([^"]+)"', text)
    if m:
        return m.group(1)
    if "Wifi is disabled" in text or "Wifi is not connected" in text:
        return ""
    m = re.search(r'\bSSID:\s*"([^"]+)"', text)
    if m:
        ssid = m.group(1).strip()
        return "" if ssid.lower() in ("<unknown ssid>", "none") else ssid
    m = re.search(r"\bSSID:\s*([^,\r\n]+)", text)
    if m:
        ssid = m.group(1).strip().strip('"')
        return "" if ssid.lower() in ("<unknown ssid>", "none") else ssid
    return ""


def parse_sdcard_ls(top_out: str, sub_out: str = "") -> list:
    """Tìm file / thư mục khách còn sót trên /sdcard (ngoài `Android` và các thư mục chuẩn rỗng)."""
    leftovers = []
    for raw in (top_out or "").splitlines():
        name = raw.strip()
        if not name or name in _ALLOWED_SDCARD_TOP:
            continue
        if name.startswith("ls:"):
            continue
        leftovers.append(name)

    cur_dir = ""
    for raw in (sub_out or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        if s.startswith("ls:"):
            continue
        if s.endswith(":"):
            cur_dir = s[:-1].rstrip("/")
            continue
        if s in (".", ".."):
            continue
        if s in _MEDIA_JUNK or s.startswith(_MEDIA_JUNK_PREFIX):
            continue
        leftovers.append(f"{cur_dir}/{s}" if cur_dir else s)

    return leftovers


def model_root_via_recovery(model: str) -> bool:
    """True cho dòng Galaxy S10 (SM-G970*, G973*, G975*, G977*) chỉ có root khi khởi động qua recovery."""
    return bool(_S10_RE.match((model or "").strip()))


def root_supported(model: str) -> bool:
    """True nếu mẫu máy thuộc dòng Samsung S7 / S9 / S10 được ROM Tool hỗ trợ tự root."""
    m = (model or "").strip().upper().replace("_", "-")
    if not m:
        return False
    if not m.startswith("SM-"):
        m = "SM-" + m
    return any(m.startswith(p) for p in ROOT_MODELS)


def verify_report(state: dict) -> dict:
    """Đánh giá trạng thái máy sau khi xoá sạch -> `{"ok": bool, "issues": [chuỗi tiếng Việt]}`."""
    st = state or {}
    issues = []

    extra = list(st.get("extra_pkgs") or ())
    if extra:
        preview = ", ".join(extra[:5]) + ("..." if len(extra) > 5 else "")
        issues.append(f"còn {len(extra)} app lạ chưa gỡ: {preview}")

    accounts = st.get("accounts", 0)
    if accounts is None:
        issues.append("không đọc được danh sách tài khoản")
    elif accounts > 0:
        issues.append(f"còn {accounts} tài khoản trên máy")

    lock = st.get("lock", "unknown")
    if lock == "secure":
        issues.append("máy vẫn còn khoá bảo mật (PIN/mật khẩu/hình vẽ)")
    elif lock not in ("none", "swipe"):
        issues.append(f"không xác định được trạng thái khoá màn hình ({lock})")

    sd = st.get("sdcard_files", ())
    if isinstance(sd, int):
        if sd > 0:
            issues.append(f"/sdcard còn {sd} file khách")
    else:
        sd_list = list(sd or ())
        if sd_list:
            preview = ", ".join(sd_list[:5]) + ("..." if len(sd_list) > 5 else "")
            issues.append(f"/sdcard còn {len(sd_list)} file/thư mục khách: {preview}")

    home = (st.get("home") or "").strip()
    is_cb_home = home == LAUNCHER_PKG or home.startswith(LAUNCHER_PKG + "/")
    if not is_cb_home:
        issues.append(f"màn chính không phải CloudBlue ({home or 'trống'})")

    return {"ok": len(issues) == 0, "issues": issues}


def _baseline_user_pkgs(baseline) -> list:
    if isinstance(baseline, dict):
        if "user_pkgs" in baseline:
            return list(baseline.get("user_pkgs") or ())
        if "third" in baseline:
            return list(baseline.get("third") or ())
        return []
    if baseline:
        return list(baseline)
    return []


# ---------------------------------------------------------------------------
# Lớp Dev (mọi thao tác đều đi qua `sh` / `install`)
# ---------------------------------------------------------------------------

class Dev:
    """Điều khiển vòng đời 1 điện thoại thật thông qua hàm `sh` (không tự gọi adb)."""

    def __init__(self, sh, install=None, model="", log=print):
        self.sh = sh
        self.install = install
        self.model = model or ""
        self.log = log or (lambda *a, **kw: None)

    def _sh(self, cmd: str, timeout: int = 30):
        res = self.sh(cmd, timeout)
        if isinstance(res, tuple) and len(res) == 2:
            return int(res[0]), "" if res[1] is None else str(res[1])
        return 0, "" if res is None else str(res)

    def _get_lock(self) -> str:
        _, out_ls = self._sh("locksettings get-disabled")
        _, out_kg = self._sh("dumpsys window | grep -A10 KeyguardServiceDelegate")
        return parse_lock(out_ls, out_kg)

    def _get_home(self) -> str:
        _, out = self._sh(
            "cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME"
        )
        return parse_home_activity(out)

    def _get_wifi_ssid(self) -> str:
        code, out = self._sh("cmd wifi status")
        ssid = parse_current_wifi_ssid(out)
        if ssid or "Wifi is disabled" in out or "Wifi is not connected" in out:
            return ssid
        if code != 0 or not out.strip():
            _, d_out = self._sh("dumpsys wifi | grep -m1 mWifiInfo")
            return parse_current_wifi_ssid(d_out)
        return ""

    def _wifi_enabled(self) -> bool:
        _, out = self._sh("settings get global wifi_on")
        val = out.strip()
        if val == "0":
            return False
        if val in ("1", "2"):
            return True
        _, st_out = self._sh("cmd wifi status")
        return "wifi is disabled" not in st_out.lower()

    def _resolve_model(self, fallback: str = "") -> str:
        m = (self.model or fallback or "").strip()
        if not m:
            _, out = self._sh("getprop ro.product.model")
            m = out.strip()
        return m

    def has_root(self) -> bool:
        """Kiểm tra quyền root qua `su -c id`."""
        _, out = self._sh("su -c id", timeout=15)
        return "uid=0" in out

    def magisk_up(self) -> bool:
        """Kiểm tra daemon `magiskd` đang chạy qua `ps -A`."""
        _, out = self._sh("ps -A", timeout=15)
        return bool(re.search(r"\bmagiskd\b", out))

    def root_state(self) -> str:
        """Trạng thái root của máy: 'root' | 'magisk_no_root' | 'none' | 'unknown'.
        05/12 (Claude): adb chập chờn / máy đang khởi động → 'unknown' (KHÔNG coi là chưa root — tránh đem máy đã root đi nạp lại)."""
        code, out = self._sh("echo cbok", timeout=10)
        if code != 0 or "cbok" not in out:
            return "unknown"
        if self.has_root():
            return "root"
        code, out = self._sh("pm path com.topjohnwu.magisk", timeout=15)
        if "package:" in out or self.magisk_up():
            return "magisk_no_root"
        _, ps = self._sh("ps -A", timeout=15)
        if not re.search(r"\bsystem_server\b", ps or ""):
            return "unknown"                     # chưa đọc được danh sách tiến trình (Android chưa lên hẳn) → chưa kết luận
        return "none"

    def snapshot(self) -> dict:
        """Chụp trạng thái máy dùng làm ảnh gốc (baseline)."""
        _, out_third = self._sh("pm list packages -3")
        _, out_dis = self._sh("pm list packages -d")
        _, out_rel = self._sh("getprop ro.build.version.release")
        _, out_model = self._sh("getprop ro.product.model")
        model = out_model.strip() or self.model
        if model and not self.model:
            self.model = model
        return {
            "at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "user_pkgs": parse_pkgs(out_third),
            "disabled": parse_pkgs(out_dis),
            "home": self._get_home(),
            "wifi_ssid": self._get_wifi_ssid(),
            "android": out_rel.strip(),
            "model": model,
        }

    def prep(self, launcher_apk=None) -> dict:
        """Chuẩn bị máy cho thuê (chạy lại nhiều lần vô hại)."""
        lock = self._get_lock()

        # 1. Cài đặt hệ thống
        self._sh("settings put global adb_allowed_connection_time 0")
        if lock != "secure":
            self._sh("locksettings set-disabled true")
        self._sh("settings put global ota_disable_automatic_update 1")
        self._sh("settings put system screen_off_timeout 60000")
        self._sh("settings put global stay_on_while_plugged_in 0")
        self._sh("settings put global protect_battery 1")   # 05/12 (Claude): Samsung "Bảo vệ pin" sạc tối đa 85% — máy cắm USB 24/7

        # 1b. 05/12 (Claude): khách / lần trước lỡ tắt Chrome, CH Play hay màn chính CloudBlue → bật lại
        _, out_d0 = self._sh("pm list packages -d")
        for pkg in sorted((KEEP_VISIBLE | {LAUNCHER_PKG}) & set(parse_pkgs(out_d0))):
            self._sh(f"pm enable {pkg}")

        # 2. Launcher CloudBlue
        _, out_all = self._sh("pm list packages")
        all_pkgs = parse_pkgs(out_all)
        if LAUNCHER_PKG not in all_pkgs and launcher_apk and self.install:
            code, out = self.install(launcher_apk)
            if code == 0:
                all_pkgs.append(LAUNCHER_PKG)
            else:
                self.log(f"[realphone] cài launcher thất bại: {out}")

        self._sh(f"cmd package set-home-activity {LAUNCHER_HOME}")
        if LAUNCHER_PKG in all_pkgs:
            self._sh(
                f"am broadcast -a vn.cloudblue.launcher.CFG -n '{LAUNCHER_PKG}/.Home$Cfg' --es cb_lang vi --ei cb_bg 0"
            )

        # 3. Tắt app thừa theo plan_disable
        _, out_launch = self._sh(
            "cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER"
        )
        _, out_dis = self._sh("pm list packages -d")
        todo = plan_disable(parse_launcher_pkgs(out_launch), all_pkgs, parse_pkgs(out_dis))
        disabled = []
        for pkg in todo:
            code, out = self._sh(f"pm disable-user --user 0 {pkg}")
            if code == 0 and "Failure" not in out and "Exception" not in out:
                disabled.append(pkg)
            else:
                self.log(f"[realphone] không tắt được {pkg}: {out.strip()[:80]}")

        # 3b. 05/12 (Claude): ẩn biểu tượng Magisk (cần root; không có root thì bỏ qua)
        hidden_icons = []
        todo_icons = [c for c in HIDE_ICON if c.split("/", 1)[0] in all_pkgs]
        if todo_icons and self.has_root():
            for comp in todo_icons:
                code, out = self._sh(f"su -c 'pm disable {comp}'", timeout=20)
                if code == 0 and "disabled" in out.lower() and "exception" not in out.lower():
                    hidden_icons.append(comp)
                else:
                    self.log(f"[realphone] không ẩn được biểu tượng {comp}: {out.strip()[:80]}")

        # 4. Chụp baseline và trả kết quả
        snap = self.snapshot()
        return {
            "disabled": disabled,
            "hidden_icons": hidden_icons,
            "home": snap["home"],
            "baseline": snap,
        }

    def sleep(self, wifi_off: bool = False) -> bool:
        """Ngủ đông khi không có khách (tắt màn, giảm timeout, ép Doze; tuỳ chọn tắt Wi-Fi)."""
        self._sh("svc power stayon false")
        self._sh("settings put system screen_off_timeout 15000")
        if wifi_off:
            self._sh("svc wifi disable")
        self._sh("input keyevent 223")
        self._sh("cmd deviceidle force-idle")
        return True

    def wake(self, stay: bool = True) -> bool:
        """Đánh thức máy khi có khách (bật lại Wi-Fi nếu tắt, bật màn, mở khoá vuốt)."""
        self._sh("cmd deviceidle unforce")
        if not self._wifi_enabled():
            self._sh("svc wifi enable")
        self._sh("input keyevent 224")
        self._sh("wm dismiss-keyguard")
        if stay:
            self._sh("svc power stayon usb")
        self._sh("settings put system screen_off_timeout 600000")
        return True

    def soft_wipe(self, baseline, keep=(), shop_ssid=None) -> dict:
        """Xoá sạch mềm dữ liệu khách (KHÔNG factory reset). Trả `{removed, need_reboot, issues}`."""
        rooted = self.has_root()
        removed = []
        issues = []
        need_reboot = False

        # 1. Force-stop + gỡ app khách tự cài
        _, out_third = self._sh("pm list packages -3")
        to_remove = plan_uninstall(parse_pkgs(out_third), _baseline_user_pkgs(baseline), keep=keep)
        for pkg in to_remove:
            self._sh(f"am force-stop {pkg}")
            c1, o1 = self._sh(f"pm uninstall --user 0 {pkg}")
            c2, o2 = self._sh(f"pm uninstall {pkg}")
            ok1 = (c1 == 0 and "Failure" not in o1 and "DELETE_FAILED" not in o1 and "Exception" not in o1) or ("Success" in o1)
            ok2 = (c2 == 0 and "Failure" not in o2 and "DELETE_FAILED" not in o2 and "Exception" not in o2) or ("Success" in o2)
            if ok1 or ok2:
                removed.append(pkg)
            else:
                err = (o2 or o1).strip()
                if "DEVICE_POLICY" in err.upper() or "admin" in err.lower():
                    issues.append(f"không gỡ được {pkg} (app là device admin — cần admin gỡ tay)")
                else:
                    issues.append(f"không gỡ được {pkg}: {err[:80]}")

        # 2. pm clear Chrome, CH Play, GMS, GSF, Samsung Internet (nếu có)
        _, out_all = self._sh("pm list packages")
        all_pkgs = set(parse_pkgs(out_all))
        for pkg in CLEAR_PKGS:
            if pkg in all_pkgs:
                code, out = self._sh(f"pm clear {pkg}")
                if rooted and (code != 0 or "Failed" in out):
                    self._sh(f"su -c 'pm clear {pkg}'")

        # 3. Tài khoản
        if rooted:
            code, out = self._sh(
                "su -c 'rm -f /data/system_ce/0/accounts_ce.db* /data/system_de/0/accounts_de.db*'"
            )
            if code == 0:
                need_reboot = True
            else:
                issues.append(f"xoá database tài khoản thất bại: {out.strip()[:80]}")
        else:
            _, acc_out = self._sh("dumpsys account")
            if parse_accounts(acc_out) > 0:
                issues.append("còn tài khoản — cần admin xoá tay")

        # 4. File trên /sdcard
        if rooted:
            self._sh("su -c 'find /data/media/0 -mindepth 1 -maxdepth 1 ! -name Android -exec rm -rf {} +'")
        else:
            _, ls_out = self._sh("ls -A /sdcard")
            for raw in ls_out.splitlines():
                name = raw.strip()
                if not name or name in (".", "..", "Android") or name.startswith("ls:"):
                    continue
                target = shlex.quote(f"/sdcard/{name}")
                self._sh(f"rm -rf {target}")
        dirs_arg = " ".join(f"/sdcard/{d}" for d in STANDARD_SDCARD_DIRS)
        self._sh(f"mkdir -p {dirs_arg}")

        # 5. Wi-Fi: quên mọi mạng khác shop_ssid (không biết shop_ssid -> không quên gì)
        if shop_ssid:
            _, wifi_out = self._sh("cmd wifi list-networks")
            for net_id, ssid in parse_wifi_networks(wifi_out):
                if ssid != shop_ssid:
                    self._sh(f"cmd wifi forget-network {net_id}")

        # 6. Khoá màn hình: nếu secure -> báo issue, KHÔNG cố phá
        if self._get_lock() == "secure":
            issues.append("khách đặt mã khoá màn hình — cần admin xử lý")

        # 7. Chạy lại prep() (màn chính, tắt lại app bị bật)
        self.prep()

        # 8. Khởi động lại nếu cần (S10 dùng reboot recovery để giữ root)
        if need_reboot:
            base_model = baseline.get("model", "") if isinstance(baseline, dict) else ""
            model = self._resolve_model(fallback=base_model)
            if model_root_via_recovery(model):
                self._sh("reboot recovery")
            else:
                self._sh("reboot")

        # 9. Trả báo cáo
        return {
            "removed": removed,
            "need_reboot": need_reboot,
            "issues": issues,
        }

    def verify(self, baseline, keep=()) -> dict:
        """Kiểm tra máy sau khi xoá sạch mềm -> kết quả `verify_report`."""
        _, out_third = self._sh("pm list packages -3")
        extra_pkgs = plan_uninstall(parse_pkgs(out_third), _baseline_user_pkgs(baseline), keep=keep)

        _, acc_out = self._sh("dumpsys account")
        accounts = parse_accounts(acc_out)

        lock = self._get_lock()

        _, top_out = self._sh("ls -A /sdcard")
        dirs_arg = " ".join(f"/sdcard/{d}" for d in STANDARD_SDCARD_DIRS)
        _, sub_out = self._sh(f"ls -A {dirs_arg}")
        sdcard_files = parse_sdcard_ls(top_out, sub_out)

        home = self._get_home()

        return verify_report(
            {
                "extra_pkgs": extra_pkgs,
                "accounts": accounts,
                "lock": lock,
                "sdcard_files": sdcard_files,
                "home": home,
            }
        )

    def ensure_root(self, model: str = ""):
        """Đảm bảo máy đang có Magisk root:
        - đã có magiskd -> True;
        - S10 chưa có magiskd -> `reboot recovery` -> 'rebooting';
        - máy khác -> False.
        """
        if self.magisk_up():
            return True
        m = (model or "").strip() or self._resolve_model()
        if model_root_via_recovery(m):
            self._sh("reboot recovery")
            return "rebooting"
        return False
