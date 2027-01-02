# -*- coding: utf-8 -*-
# cb-gen: 2027010203
"""
realphone.py — Vòng đời ĐIỆN THOẠI THẬT cho thuê (chuẩn bị · ngủ đông · đánh thức · xoá sạch mềm · kiểm).

Mọi hàm giao tiếp thiết bị đều nhận callable `sh(cmd, timeout=30) -> (code, out)` (và tuỳ chọn
`install(apk_path) -> (code, out)`), KHÔNG tự gọi `adb` / `subprocess`.

Ràng buộc an toàn:
- KHÔNG BAO GIỜ khôi phục cài đặt gốc (mất Gỡ lỗi USB / root, dính FRP).
- KHÔNG vượt FRP / KG / mật khẩu khoá màn hình của khách.
- Tắt app bằng `pm disable-user --user 0` (đảo được), không đụng các gói hệ thống trong NEVER_TOUCH.
"""

import base64
import hashlib
import json
import os
import re
import shlex
import threading
import time

# ---------------------------------------------------------------------------
# Hằng số gói ứng dụng & màn chính
# ---------------------------------------------------------------------------

LAUNCHER_PKG = "vn.cloudblue.launcher"
LAUNCHER_HOME = "vn.cloudblue.launcher/.Home"
GSFID_PKG = "vn.cloudblue.gsfid"
# 08/12 (Claude): KHOÁ MÀN CHÍNH — khách không được thoát ra màn chính gốc của máy (Samsung One UI / TouchWiz…).
# Chỉ tắt (pm disable-user, đảo được) khi CloudBlue Home đã cài + bật; tắt xong mà màn chính không về CloudBlue → bật lại ngay (an toàn).
# 14/12f · #153: Android 10+ (SDK >= 29: Galaxy S10 Android 12, Ulefone Armor Android 12–14…) — nút Đa nhiệm (Recents / Quickstep /
# KEYCODE_APP_SWITCH=187) chạy NHỜ màn chính gốc (com.sec.android.app.launcher · com.android.launcher3 · nexuslauncher).
# Tắt các gói RECENTS_HOMES trên Android 10+ làm nút Đa nhiệm bấm không chạy → Android 10+ phải GIỮ BẬT RECENTS_HOMES
# (và tự bật lại nếu trước đó bị tắt), khoá CloudBlue Home bằng set-home-activity + cmd role add-role-holder.
RECENTS_HOMES = ("com.sec.android.app.launcher", "com.android.launcher3", "com.google.android.apps.nexuslauncher")
STOCK_HOMES_DISABLE = ("com.sec.android.app.easylauncher", "com.sec.android.emergencylauncher")
STOCK_HOMES = ("com.sec.android.app.launcher", "com.sec.android.app.easylauncher", "com.android.launcher3",
               "com.google.android.apps.nexuslauncher", "com.sec.android.emergencylauncher")

# 17/12r1 · C3: SAI (Split APKs Installer — mã nguồn mở Aefyr/SAI) cài được .apk / .xapk / .apks trực tiếp trên máy thật.
# Ghim đúng SHA-256 từ bản phát hành chính thức https://github.com/Aefyr/SAI/releases/tag/4.5
SAI_PKG = "com.aefyr.sai"
SAI_APK_NAME = "SAI-4.5.apk"
SAI_APK_URL = "https://github.com/Aefyr/SAI/releases/download/4.5/SAI-4.5.apk"
SAI_APK_SHA256 = "632ce65cc6cde1fb5704375b18bccffd0bfa4d476385375ab8088bc21f5f8f11"

# Khách chỉ thấy các app này (+ app khách tự cài)
KEEP_VISIBLE = {
    "com.android.chrome",
    "com.android.vending",
    "com.google.android.apps.nbu.files",   # 14/12l · #168: Files by Google để khách mở & cài APK tải từ web
    SAI_PKG,                               # 17/12r1 · C3: SAI (Split APKs Installer) cài .apk / .xapk / .apks trên màn hình
}

# 14/12l · #168: Bộ cài đặt gói APK (Android Package Kit / Package Installer) & trình tệp / tải xuống — luôn giữ bật & cấp quyền cài APK từ web
APK_INSTALLER_KEEP = (
    "com.google.android.packageinstaller",
    "com.android.packageinstaller",
    "com.samsung.android.packageinstaller",
    "com.android.permissioncontroller",
    "com.google.android.permissioncontroller",
    "com.android.documentsui",
    "com.google.android.documentsui",
    "com.sec.android.app.myfiles",
    "com.google.android.apps.nbu.files",
    SAI_PKG,
    "com.android.externalstorage",
    "com.android.providers.downloads",
    "com.android.providers.downloads.ui",
    "com.android.intentresolver",
    "com.android.photopicker",
)
APK_INSTALL_SOURCES = (
    "com.android.chrome",
    "com.sec.android.app.sbrowser",
    "com.android.documentsui",
    "com.google.android.documentsui",
    "com.google.android.apps.nbu.files",
    SAI_PKG,
    "com.sec.android.app.myfiles",
    "com.android.providers.downloads",
    "com.android.providers.downloads.ui",
)
APK_RESTORE_CANDS = (
    "com.google.android.packageinstaller",
    "com.android.packageinstaller",
    "com.samsung.android.packageinstaller",
    "com.android.permissioncontroller",
    "com.google.android.permissioncontroller",
    "com.android.documentsui",
    "com.google.android.documentsui",
    "com.sec.android.app.myfiles",
    "com.android.providers.downloads",
    "com.android.providers.downloads.ui",
    "com.android.intentresolver",
)

# 05/12 (Claude): chỉ ẩn BIỂU TƯỢNG (tắt đúng 1 activity, cần root) — app vẫn chạy ngầm. Magisk: khách mở ra tắt quyền root của shell
# là máy không tự xoá sạch được nữa. Mở lại khi cần: adb shell su -c 'pm enable com.topjohnwu.magisk/.ui.MainActivity'
# 20/12r1 (chủ 05:00 "ẩn hết tất cả, chỉ giữ CH Play và Chrome, root thì ở mục Công cụ"): ẩn lại Magisk (thay 09/12c) + Cài đặt + Files + SAI.
# Root của khách: web / app › Công cụ › 🔓 Root → realtools.real_rootcfg_set ghi thẳng quyền vào Magisk, không cần mở app Magisk.
HIDE_ICON = ("com.topjohnwu.magisk/.ui.MainActivity",)
SHOW_ICON = ()
ICONS_OFF_F = "/data/adb/cb_icons_off"                   # sổ biểu tượng đã ẩn trên máy → 🚫 Tắt hẳn máy (unlock_home) bật lại đúng những cái này

ICON_KEEP = {"com.android.chrome", "com.android.vending"}                        # 20/12r1: 2 biểu tượng duy nhất khách thấy (+ app khách tự cài)
ICON_TOOLS = {"com.topjohnwu.magisk", SAI_PKG, "com.google.android.apps.nbu.files"}   # công cụ shop cài qua adb (nằm trong -3) → vẫn ẩn biểu tượng

# Gói tuyệt đối không tắt / không gỡ (tên chính xác)
NEVER_TOUCH = KEEP_VISIBLE | {
    # Android cốt lõi / SystemUI / Settings / màn chính dự phòng
    "android",
    "com.android.systemui",
    "com.android.settings",
    "com.sec.android.app.launcher",  # giữ làm dự phòng nếu CloudBlue Home lỗi + chạy Đa nhiệm (Android 10+)
    "com.android.launcher3",         # 14/12f · #153: giữ để Đa nhiệm (Quickstep) hoạt động trên Android 10+ (AOSP/Ulefone)
    "com.google.android.apps.nexuslauncher",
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
    "vn.cloudblue.gsfid",
    "com.android.permissioncontroller",
    "com.google.android.permissioncontroller",
    "com.google.android.packageinstaller",
    "com.android.packageinstaller",
    "com.samsung.android.packageinstaller",
    "com.android.documentsui",
    "com.google.android.documentsui",
    "com.sec.android.app.myfiles",
    "com.android.externalstorage",
    "com.android.providers.downloads",
    "com.android.providers.downloads.ui",
    "com.android.intentresolver",
    "com.android.photopicker",
    # 15/12d · #190: Gói hệ thống Google tự đẩy qua Play Store (hiện trong `pm list packages -3` nhưng KHÔNG phải app khách)
    "com.google.android.safetycore",
    "com.google.android.verifier",
    "com.google.android.contactkeys",
    "com.google.android.gms.supervision",
    "com.google.android.as",
    "com.google.android.as.oss",
    "com.google.android.adservices.api",
    "com.google.android.modulemetadata",
    "com.google.android.captiveportallogin",
    "com.google.android.networkstack",
    "com.google.android.ext.services",
    "com.google.android.ext.shared",
}

# Tiền tố gói tuyệt đối không đụng
NEVER_TOUCH_PREFIXES = (
    "com.google.android.trichromelibrary",
    "com.google.mainline.",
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

# Các gói cần `pm clear` khi xoá sạch mềm (#245: KHÔNG xoá com.google.android.gsf để giữ cố định mã GSF đã đăng ký Google)
CLEAR_PKGS = (
    "com.android.chrome",
    "com.android.vending",
    "com.google.android.gms",
    "com.sec.android.app.sbrowser",
)

GSF_BROADCAST_CMD = "am broadcast -f 0x10000020 -a vn.cloudblue.gsfid.GET -n vn.cloudblue.gsfid/.Gsf"
_GSF_BCAST_RE = re.compile(r'result=1,\s*data="(\d{6,25})"')
GSF_QUERY_CMD = "content query --uri content://com.google.android.gsf.gservices --where \"name='android_id'\""
_GSF_VAL_RE = re.compile(r"value=(\d{6,25})")
_PKG_VC_RE = re.compile(r"\bversionCode=(\d+)\b")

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

# 09/12: thư mục / tệp hệ thống Samsung tự tạo (không phải dữ liệu khách) — S7 Android 8 báo nhầm ".face, Playlists, Samsung"
SAMSUNG_SDCARD_SYS = {".face", "Playlists", "Samsung", ".thumbnails", ".SamsungAccount"}
_ALLOWED_SDCARD_TOP = set(STANDARD_SDCARD_DIRS) | {"Android", ".", ".."} | SAMSUNG_SDCARD_SYS

# 05/12 · Hằng số bảo mật Magisk (đối chiếu mã nguồn topjohnwu/Magisk v31.0 Config.kt & native/src/core/db.rs;
# từ v31.1 SuPolicy mặc định là Deny nhưng ghi settings vẫn tương thích Magisk ≤ 31.0 và giữ làm dấu kiểm)
MAGISK_ROOT_DISABLED = 0       # ROOT_ACCESS_DISABLED
MAGISK_ROOT_APPS_ONLY = 1      # ROOT_ACCESS_APPS_ONLY
MAGISK_ROOT_ADB_ONLY = 2       # ROOT_ACCESS_ADB_ONLY — chỉ ADB shell (uid 2000), chặn app xin root
MAGISK_ROOT_APPS_AND_ADB = 3   # ROOT_ACCESS_APPS_AND_ADB
MAGISK_SU_PROMPT = 0           # SU_PROMPT
MAGISK_SU_AUTO_DENY = 1        # SU_AUTO_DENY — tự từ chối, không hiện hộp thoại cho khách bấm
MAGISK_SU_AUTO_ALLOW = 2       # SU_AUTO_ALLOW
MAGISK_POLICY_DENY = 1         # SuPolicy::Deny
MAGISK_POLICY_ALLOW = 2        # SuPolicy::Allow
ROT_HELPER_PKG = "vn.cloudblue.xoay"

_S10_RE = re.compile(r"^(?:SM-)?G97[0357]", re.IGNORECASE)
_S10_BOARD_RE = re.compile(r"^(?:exynos9820|beyond[012x])", re.IGNORECASE)
_ROOT_MANAGER_PKGS = (
    "com.topjohnwu.magisk",
    "io.github.vvb2060.magisk",
    "io.github.huskydg.magisk",
    "me.weishu.kernelsu",
    "me.bmax.apatch",
    "eu.chainfire.supersu",
    "org.lsposed.manager",
    "de.robv.android.xposed.installer",
)
_SU_BIN_PATHS = (
    "/debug_ramdisk/su",
    "/sbin/su",
    "/system/xbin/su",
    "/system/bin/su",
    "/vendor/bin/su",
    "/data/adb/ksu/bin/su",
    "/data/adb/ap/bin/su",
)
_PIF_DEVICE_SDK = {
    "bluejay": 32,
    "panther": 33,
    "cheetah": 33,
    "lynx": 33,
    "felix": 33,
    "tangorpro": 33,
    "shiba": 34,
    "husky": 34,
    "akita": 34,
    "tokay": 34,
    "caiman": 34,
    "komodo": 34,
    "comet": 34,
    "tegu": 35,
    "frankel": 36,
    "blazer": 36,
    "mustang": 36,
    "rango": 36,
}
# Các dòng Samsung S7 / S9 / S10 được CloudBlue ROM Tool hỗ trợ tự root
REAL_ROOT_MIN_BAT_DEFAULT = 50   # 08/12: pin tối thiểu để tự root (cloudphoned REAL_ROOT_MIN_BAT)
ROOT_MODELS = ("SM-G930", "SM-G935", "SM-G960", "SM-G965", "SM-G970", "SM-G973", "SM-G975", "SM-G977")
# 08/12 (Claude): bản Samsung Mỹ/Canada (Snapdragon) khoá bootloader vĩnh viễn — hậu tố U / U1 (Mỹ) · W (Canada).
# Những máy này KHÔNG bật được "OEM unlock" nên không mở bootloader → không flash Magisk → không root / cbguard được.
# (Bản quốc tế Exynos F, F/DS, N… vẫn mở khoá được nên vẫn tự root bình thường.)
_LOCKED_BL_RE = re.compile(r"^(?:SM-)?G9[0-9]{2}(?:U1|U|W)(?:/DS)?$", re.IGNORECASE)
_PKG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.]*$")
_ACCOUNT_LINE_RE = re.compile(r"^Account\s*\{name=(.+?),\s*type=([^}]+)\}$")
_UI_NODE_RE = re.compile(r"<node\b([^>]+)/?>")
_UI_ATTR_RE = re.compile(r'(\w[\w-]*)="([^"]*)"')
_UI_BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
_ACCOUNTS_HDR_RE = re.compile(r"^Accounts:\s*\d*$")
_WIFI_SEC_RE = re.compile(
    r"^(?:open|none|wep|owe|wpa\d?|eap|sae|psk|dpp|passpoint|osen|ft|unknown)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Hàm thuần (KHÔNG gọi sh)
# ---------------------------------------------------------------------------

def parse_gsf_id(out: str) -> str:
    """#245: Trích mã GSF ID (chuỗi số thập phân 6–25 chữ số) từ output `content query` GSF gservices. Không có → ''."""
    m = _GSF_VAL_RE.search(str(out or ""))
    return m.group(1) if m else ""


def parse_gsf_broadcast(out: str) -> str:
    """#245/#247: Trích mã GSF ID từ output `am broadcast -a vn.cloudblue.gsfid.GET -n vn.cloudblue.gsfid/.Gsf`. Không có → ''."""
    m = _GSF_BCAST_RE.search(str(out or ""))
    return m.group(1) if m else ""


def parse_pkg_version_code(out: str) -> int:
    """Trích `versionCode` (int) từ output `dumpsys package <pkg>`. Không có → 0."""
    m = _PKG_VC_RE.search(str(out or ""))
    try:
        return int(m.group(1)) if m else 0
    except (TypeError, ValueError):
        return 0


_HEX_DIGEST_RE = re.compile(r"^[0-9a-fA-F]{32}(?:[0-9a-fA-F]{32})?$")
_LAUNCHER_DIGEST_CACHE = {}


def launcher_digests(apk) -> set:
    """01/01r6 · #164: Đọc file APK trên máy chủ, trả {sha256 hex thường, md5 hex thường}.
    Không đọc được / file < 1000 byte → set() (không nâng). Nhớ đệm theo (đường dẫn, mtime_ns, size)."""
    if not apk:
        return set()
    try:
        path = os.path.abspath(str(apk))
        st = os.stat(path)
        if not os.path.isfile(path) or st.st_size < 1000:
            return set()
        key = (path, st.st_mtime_ns, st.st_size)
        cached = _LAUNCHER_DIGEST_CACHE.get(key)
        if cached is not None:
            return set(cached)
        h_sha = hashlib.sha256()
        h_md5 = hashlib.md5()
        total = 0
        with open(path, "rb") as fh:
            while True:
                chunk = fh.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                h_sha.update(chunk)
                h_md5.update(chunk)
        if total < 1000:
            return set()
        res = frozenset((h_sha.hexdigest().lower(), h_md5.hexdigest().lower()))
        if len(_LAUNCHER_DIGEST_CACHE) > 64:
            _LAUNCHER_DIGEST_CACHE.clear()
        _LAUNCHER_DIGEST_CACHE[key] = res
        return set(res)
    except OSError:
        return set()


def parse_digest(out: str) -> str:
    """01/01r6 · #164: Lấy từ đầu tiên là hex đúng 64 hoặc 32 ký tự trong kết quả lệnh, chữ thường; không có → ''."""
    for tok in str(out or "").split():
        if _HEX_DIGEST_RE.fullmatch(tok):
            return tok.lower()
    return ""


_FG_PKG_RE = re.compile(r"\b([a-zA-Z][a-zA-Z0-9_]*(?:\.[a-zA-Z0-9_]+)+)/")


def parse_foreground_pkg(out: str) -> str:
    """01/01r6 · #164: Trích tên gói app đang ở màn trước từ output `dumpsys window` / `dumpsys activity activities`."""
    text = str(out or "")
    for key in ("mCurrentFocus", "topResumedActivity", "mResumedActivity", "mFocusedApp"):
        for line in text.splitlines():
            if key not in line:
                continue
            m = _FG_PKG_RE.search(line)
            if m:
                return m.group(1)
    return ""


def _call_sh_out(sh, cmd: str, timeout: int = 20) -> str:
    try:
        res = sh(cmd, timeout=timeout)
    except TypeError:
        try:
            res = sh(cmd, timeout)
        except TypeError:
            res = sh(cmd)
    if isinstance(res, tuple):
        return str(res[1] if len(res) > 1 else "")
    return str(res or "")


def read_gsf(sh) -> str:
    """#245/#247: Đọc mã GSF ID phía máy thật theo thứ tự:
    (a) `am broadcast -a vn.cloudblue.gsfid.GET -n vn.cloudblue.gsfid/.Gsf` → parse `result=1, data="(\\d{6,25})"`;
    (b) dự phòng lệnh `content query` cũ (máy có root / shell có quyền).
    Trả chuỗi số thập phân (6–25 chữ số) hoặc '' nếu chưa có."""
    if not callable(sh):
        return ""
    try:
        out_b = _call_sh_out(sh, GSF_BROADCAST_CMD, timeout=20)
    except Exception:
        out_b = ""
    val = parse_gsf_broadcast(out_b)
    if val:
        return val
    try:
        out_q = _call_sh_out(sh, GSF_QUERY_CMD, timeout=20)
    except Exception:
        out_q = ""
    return parse_gsf_id(out_q)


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


def parse_launcher_comps(out: str) -> list:
    """09/12d: `query-activities --brief` → ["pkg/activity", …] (giữ nguyên dạng máy in ra)."""
    comps = []
    for line in (out or "").splitlines():
        t = line.strip()
        if "/" in t and " " not in t and re.match(r"^[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+$", t) and t not in comps:
            comps.append(t)
    return comps


def plan_icon_hide(comps, third_pkgs=()) -> list:
    """20/12r1: mọi biểu tượng còn lại ngoài Chrome + CH Play thuộc gói KHÔNG được tắt (Cài đặt, Magisk, Files, SAI, bàn phím, KT WiFi…)
    → chỉ ẩn BIỂU TƯỢNG (cần root), app vẫn chạy. Không đụng CloudBlue, màn chính gốc và app / game trong `third_pkgs` (khách, chủ shop cài)."""
    third = set(third_pkgs or ())
    out = []
    for c in comps or ():
        pkg = c.split("/", 1)[0]
        if pkg in ICON_KEEP or pkg in STOCK_HOMES or pkg.startswith("vn.cloudblue."):
            continue
        if pkg in ICON_TOOLS or (pkg not in third and is_never_touch(pkg)):
            out.append(c)
    return out


_PRELOAD_RE = re.compile(r"^package:/data/app/([^/~]+)/([^/]+)\.apk=([A-Za-z0-9_.]+)$")
_BASE_APK_RE = re.compile(r"^package:/data/app/.+/base\.apk=([A-Za-z0-9_.]+)$")
_FIRST_INSTALL_RE = re.compile(r"\bfirstInstallTime=(\d{4})-\d{2}-\d{2}\b")
_PKG_HDR_RE = re.compile(r"^\s*Package \[([^\]]+)\]")
_FACTORY_YEARS = ("2008", "2009")
_DUMPSYS_INSTALL_CMD = (
    "dumpsys package packages 2>/dev/null | "
    "grep -E '^[[:space:]]*(Package \\[|Hidden system packages:|firstInstallTime=)'"
)
_FACTORY_CACHE = {}   # 21/12r7: {serial: {pkg: (is_factory_bool, ts)}} — nhớ kết quả theo máy (chỉ nhớ khi đọc được thật)
_FACTORY_CACHE_TTL = 21600


def parse_preload_pkgs(out: str) -> list:
    """20/12r1: app nhà máy Samsung cài kèm (Excel, OneDrive, Samsung Pay…) cũng nằm trong `pm list packages -3` như app khách.
    Phân biệt bằng chỗ để tệp (`pm list packages -3 -f`): nhà máy = /data/app/SecCalculator_R/SecCalculator_R.apk;
    app cài sau (CH Play, adb, tải APK) luôn = /data/app/<gói>-<mã ngẫu nhiên>/base.apk → không bao giờ bị tính nhầm."""
    pk = set()
    for ln in (out or "").splitlines():
        m = _PRELOAD_RE.match(ln.strip())
        if m and m.group(2) != "base" and not m.group(1).startswith(m.group(3) + "-"):
            pk.add(m.group(3))
    return sorted(pk)


def parse_base_apk_pkgs(out: str) -> list:
    """21/12r7: trích các gói có đường dẫn `/data/app/.../base.apk` từ `pm list packages -3 -f` (đã bỏ `\\r`)."""
    pk = set()
    for ln in (out or "").splitlines():
        m = _BASE_APK_RE.match(ln.strip())
        if m:
            pk.add(m.group(1))
    return sorted(pk)


def parse_pkg_install_years(txt: str) -> dict:
    """21/12r7: đọc năm của `firstInstallTime` cho từng khối `Package [<gói>]` từ output `dumpsys package`
    (bỏ qua phần `Hidden system packages:` để lấy đúng khối chính của gói; chịu được dòng kết thúc bằng `\\r`)."""
    out = {}
    cur = None
    in_hidden = False
    for raw in (txt or "").replace("\r", "").splitlines():
        s = raw.strip()
        if not s:
            continue
        if s.startswith("Hidden system packages:"):
            in_hidden = True
            cur = None
            continue
        if in_hidden:
            if not raw[0].isspace() and s.endswith(":"):
                in_hidden = False
            else:
                continue
        mh = _PKG_HDR_RE.match(raw)
        if mh:
            cur = mh.group(1).strip()
            continue
        if cur and cur not in out:
            mi = _FIRST_INSTALL_RE.search(s)
            if mi:
                out[cur] = mi.group(1)
    return out


def is_factory_first_install(txt: str, pkg: str = "") -> bool:
    """21/12r7 · Hàm thuần: năm của `firstInstallTime` ∈ {2008, 2009} → app nhà máy (kể cả khi CH Play cập nhật thành `base.apk`).
    Không đọc được / dữ liệu rỗng / năm khác → False (an toàn tuyệt đối cho app khách và app shop cài)."""
    if not isinstance(txt, str) or not txt.strip():
        return False
    clean = txt.replace("\r", "")
    years = parse_pkg_install_years(clean)
    if pkg:
        return years.get(str(pkg).strip()) in _FACTORY_YEARS
    if years:
        return next(iter(years.values())) in _FACTORY_YEARS
    mi = _FIRST_INSTALL_RE.search(clean)
    return bool(mi and mi.group(1) in _FACTORY_YEARS)


def _sh_pair(sh, cmd: str, timeout: int = 20):
    """Gọi `sh(cmd, timeout)` (chịu cả hàm 1 tham số và hàm trả str hoặc (rc, out))."""
    try:
        res = sh(cmd, timeout)
    except TypeError:
        res = sh(cmd)
    if isinstance(res, tuple) and len(res) == 2:
        return int(res[0]), "" if res[1] is None else str(res[1])
    return 0, "" if res is None else str(res)


def detect_factory_base_pkgs(sh, cand_pkgs, cache=None, serial: str = "", ttl: int = _FACTORY_CACHE_TTL) -> set:
    """21/12r7: nhận diện app nhà máy đã bị CH Play cập nhật sang `base.apk` trong danh sách `cand_pkgs`
    bằng đúng 1 lệnh `dumpsys package packages | grep -E ...`, có nhớ kết quả theo máy.
    Gói nào không đọc được `firstInstallTime` thì coi là app khách (không trả về, không ẩn)."""
    cands = sorted({
        p for p in (cand_pkgs or ())
        if isinstance(p, str) and _PKG_RE.fullmatch(p) and not is_never_touch(p)
    })
    if not cands:
        return set()
    now = time.time()
    store = cache
    sr = str(serial or "").strip()
    if store is None and sr:
        if len(_FACTORY_CACHE) > 256:
            _FACTORY_CACHE.clear()
        store = _FACTORY_CACHE.setdefault(sr, {})
    factory = set()
    need = []
    for p in cands:
        ent = store.get(p) if isinstance(store, dict) else None
        if isinstance(ent, tuple) and len(ent) == 2 and (now - ent[1]) < ttl:
            if ent[0]:
                factory.add(p)
        else:
            need.append(p)
    if not need:
        return factory
    try:
        rc, out = _sh_pair(sh, _DUMPSYS_INSTALL_CMD, 20)
    except Exception:
        return factory
    if rc != 0 and not out.strip():
        return factory
    years = parse_pkg_install_years(out)
    for p in need:
        yr = years.get(p)
        if not yr:
            continue                                       # không đọc được → coi là app khách, KHÔNG ẩn và không ghim cache
        is_fac = yr in _FACTORY_YEARS
        if isinstance(store, dict):
            store[p] = (is_fac, now)
        if sr and store is not _FACTORY_CACHE.get(sr):
            if len(_FACTORY_CACHE) > 256:
                _FACTORY_CACHE.clear()
            _FACTORY_CACHE.setdefault(sr, {})[p] = (is_fac, now)
        if is_fac:
            factory.add(p)
    return factory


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


def plan_disable(launcher_pkgs, all_pkgs, already_disabled=(), third_pkgs=()) -> list:
    """Danh sách gói cần `pm disable-user --user 0`:
    (launcher_pkgs ∪ (SAMSUNG_BLOAT ∩ all_pkgs)) − NEVER_TOUCH − already_disabled − third_pkgs.
    17/12r2 · #210: KHÔNG BAO GIỜ tắt app bên thứ ba (`pm list packages -3` — game/app chủ shop cài).
    """
    candidates = set(launcher_pkgs or ()) | (SAMSUNG_BLOAT & set(all_pkgs or ()))
    dis = set(already_disabled or ())
    third = set(third_pkgs or ())
    return sorted(p for p in candidates if not is_never_touch(p) and p not in dis and p not in third)


def plan_uninstall(user_pkgs_now, baseline_user_pkgs, keep=()) -> list:
    """Danh sách app khách tự cài cần gỡ: `pm list packages -3` hiện tại − ảnh gốc − keep − NEVER_TOUCH."""
    base = set(baseline_user_pkgs or ())
    kp = set(keep or ())
    return sorted(
        p
        for p in set(user_pkgs_now or ())
        if p not in base and p not in kp and not is_never_touch(p)
    )


def parse_account_list(dumpsys_account_out: str) -> list:
    """14/12j · #162 · Trả danh sách `[(name, type), ...]` các tài khoản từ `dumpsys account`."""
    out = []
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
            m = _ACCOUNT_LINE_RE.match(s)
            if m:
                out.append((m.group(1).strip(), m.group(2).strip()))
            else:
                in_accounts = False
    return out


def parse_accounts(dumpsys_account_out: str) -> int:
    """Đếm số tài khoản từ `dumpsys account`, chỉ tính các dòng `Account {name=..., type=...}` trong phần `Accounts:`."""
    return len(parse_account_list(dumpsys_account_out))


_AUTH_DESC_RE = re.compile(r"AuthenticatorDescription\s*\{type=([^}]+)\}.*?ComponentInfo\{([^/]+)/", re.IGNORECASE)


def parse_account_auth_pkgs(dumpsys_account_out: str) -> dict:
    """Trả `{account_type: package_name}` từ phần RegisteredServicesCache trong `dumpsys account`."""
    out = {}
    for m in _AUTH_DESC_RE.finditer(dumpsys_account_out or ""):
        tp = m.group(1).strip()
        pk = m.group(2).strip()
        if tp and pk and tp not in out:
            out[tp] = pk
    return out


def parse_ui_nodes(xml_text: str) -> list:
    """14/12j · #162 · Phân tích `uiautomator dump` XML thành danh sách nút có toạ độ tâm `(cx, cy)`."""
    import html as _html
    nodes = []
    for m in _UI_NODE_RE.finditer(xml_text or ""):
        attrs = {k: _html.unescape(v) for k, v in _UI_ATTR_RE.findall(m.group(1))}
        bm = _UI_BOUNDS_RE.search(attrs.get("bounds") or "")
        if not bm:
            continue
        x1, y1, x2, y2 = (int(bm.group(i)) for i in range(1, 5))
        if x2 <= x1 or y2 <= y1:
            continue
        nodes.append({
            "text": (attrs.get("text") or "").strip(),
            "desc": (attrs.get("content-desc") or "").strip(),
            "rid": (attrs.get("resource-id") or "").strip(),
            "clickable": attrs.get("clickable") == "true",
            "cx": (x1 + x2) // 2,
            "cy": (y1 + y2) // 2,
        })
    return nodes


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
    if secure is False:              # 09/12: Android 8 không có « locksettings get-disabled » — không bảo mật = chỉ vuốt (đạt)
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


# 19/12r7 · #399: « Custom binary blocked by OEM Lock ». Android (OemLockService) hễ thấy lệnh cấm no_factory_reset là TẮT LUÔN « Mở khoá OEM »
# trong phân vùng persistent → máy ROM gốc Samsung đã root khởi động lại lần sau bị bộ nạp chặn, phải nạp lại ROM. cbguard từng đặt lệnh này
# cho mọi máy từ 05/12. Từ nay: máy ROM gốc Samsung KHÔNG đặt (và gỡ lệnh cũ); bo ROM AOSP của Box vẫn chặn khôi phục gốc như trước.
OEM_STATE_SH = (
    "echo OFP=$(getprop ro.build.fingerprint); echo OHW=$(getprop ro.hardware)$(getprop ro.board.platform); "
    "su -c 'p=$(getprop ro.frp.pst); [ -e \"$p\" ] && echo OBIT=$(tail -c 1 \"$p\" | od -An -tu1)'"
)
OEM_REBOOT_MSG = ("Máy đang TẮT « Mở khoá OEM » — khởi động lại lúc này sẽ bị chặn (Custom binary blocked by OEM Lock). "
                  "Mở máy, vào Cài đặt › Tuỳ chọn nhà phát triển, bật lại « Mở khoá OEM » rồi mới khởi động lại. "
                  "(23/12r1: trang này đang khoá với khách — ở admin › Máy thật đặt máy sang « Tắt » để mở được, xong đặt lại như cũ.)")


def parse_oem_state(out: str) -> dict:
    """Hàm thuần: {stock: ROM gốc Samsung?, s9: đời Exynos 9810?, bit: 1 | 0 | None = không đọc được}."""
    kv = {}
    for ln in (out or "").splitlines():
        k, sep, v = ln.strip().partition("=")
        if sep and k in ("OFP", "OHW", "OBIT"):
            kv[k] = v.strip()
    bit = kv.get("OBIT", "")
    return {"stock": kv.get("OFP", "").lower().startswith("samsung/"), "s9": "9810" in kv.get("OHW", ""),
            "bit": int(bit) if bit in ("0", "1") else None}


def oem_reboot_block(run) -> str:
    """run(lệnh shell) → chữ trả về. Trả câu cảnh báo nếu khởi động lại sẽ làm máy bị khoá, '' nếu an toàn / không đọc được."""
    try:
        st = parse_oem_state(run(OEM_STATE_SH))
    except Exception:
        return ""
    return OEM_REBOOT_MSG if st["stock"] and st["s9"] and st["bit"] == 0 else ""


def model_root_via_recovery(model: str, board: str = "") -> bool:
    """True cho dòng Galaxy S10 (SM-G970*, G973*, G975*, G977* kể cả dạng SM_G973F từ adb devices -l hoặc phần cứng Exynos 9820 / beyond* khi Box P30 đổi tên model) chỉ có root khi khởi động qua recovery."""
    m = (model or "").strip().replace("_", "-")
    if _S10_RE.match(m):
        return True
    if board and _S10_BOARD_RE.match(str(board).strip()):
        return True
    return False


def model_bootloader_locked(model: str) -> bool:
    """08/12 (Claude): True cho bản Samsung Mỹ/Canada (Snapdragon) khoá bootloader vĩnh viễn (hậu tố U / U1 / W).
    Những máy này không bật được 'OEM unlock' → không root / cài Magisk / chạy cbguard được → hệ thống không trông chờ cbguard."""
    m = (model or "").strip().upper().replace("_", "-")
    if m and not m.startswith("SM-"):
        m = "SM-" + m
    return bool(_LOCKED_BL_RE.match(m))


def rom_present(dirs, model: str) -> bool:
    """08/12 (Claude): kho ROM có ROM gốc cho mã máy này chưa (thư mục <kho-rom>/<MODEL>/ có file AP_*.tar.md5 / AP_*.tar)."""
    import os
    m = (model or "").strip().upper().replace("_", "-")
    if not m:
        return False
    if m and not m.startswith("SM-"):
        m = "SM-" + m
    for d in dirs or ():
        if not d:
            continue
        for sub in (os.path.join(d, m), os.path.join(d, "kho-rom", m)):
            try:
                if any(f.upper().startswith("AP_") and f.lower().endswith((".tar.md5", ".tar")) for f in os.listdir(sub)):
                    return True
            except OSError:
                pass
    return False


ROM_PARTS = ("BL", "AP", "CP", "CSC", "HOME_CSC")
ROM_MIN_ZIP = 200 * 1024 * 1024          # zip ROM gốc S7–S10 ≥ ~1,5 GB — nhỏ hơn 200 MB chắc chắn không phải
ROM_SETTLE_S = 60                         # file chưa đổi 60 giây = trình duyệt tải xong


def rom_code(model: str) -> str:
    """'SM-G930K' → 'G930K' (mã nằm trong tên file ROM: AP_G930KKKU2ESD1_…)."""
    m = (model or "").strip().upper().replace("_", "-")
    return m[3:] if m.startswith("SM-") else m


def rom_page_url(model: str) -> str:
    """08/12f: trang tải ROM gốc cho mã máy (chủ bấm tải — hệ thống KHÔNG tự tải ROM từ trang bên thứ ba)."""
    m = (model or "").strip().upper().replace("_", "-")
    if m and not m.startswith("SM-"):
        m = "SM-" + m
    return "https://samfw.com/firmware/" + m if m else ""


def rom_zip_candidates(dirs, model: str, now: float = None, settle_s: float = ROM_SETTLE_S) -> list:
    """08/12f: file .zip ROM gốc của mã máy trong thư mục Tải về / Desktop: tên có mã máy (G930K), ≥ 200 MB, tải xong (không còn
    .crdownload / .part cùng tên, không đổi trong settle_s giây). Mới nhất trước."""
    import os, time as _t
    code = rom_code(model)
    if not code:
        return []
    t = _t.time() if now is None else now
    out = []
    for d in dirs or ():
        try:
            names = os.listdir(d)
        except OSError:
            continue
        low = {n.lower() for n in names}
        for n in names:
            if not n.lower().endswith(".zip") or code not in n.upper():
                continue
            if (n + ".crdownload").lower() in low or (n + ".part").lower() in low:
                continue
            p = os.path.join(d, n)
            try:
                stt = os.stat(p)
            except OSError:
                continue
            if stt.st_size < ROM_MIN_ZIP or t - stt.st_mtime < settle_s:
                continue
            out.append((stt.st_mtime, p))
    return [p for _, p in sorted(out, reverse=True)]


def _rom_part(name: str) -> str:
    """'AP_G930K….tar.md5' → 'AP' · 'HOME_CSC_…' → 'HOME_CSC' · khác → ''."""
    import re
    m = re.match(r"^(HOME_CSC|BL|AP|CP|CSC)_[^/\\]+\.tar(\.md5)?$", name, re.I)
    return m.group(1).upper() if m else ""


def tar_md5_ok(path: str) -> bool:
    """Kiểm MD5 ở cuối file .tar.md5 (dòng '<32 hex>  tên'). File .tar thường (không có md5) → True."""
    import hashlib, os, re
    if not path.lower().endswith(".md5"):
        return True
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        f.seek(max(0, size - 1024))
        tail = f.read()
        m = re.search(rb"([0-9a-fA-F]{32})[ \t]+[^\r\n\x00]+\r?\n?$", tail)
        if not m:
            return False
        data_len = size - (len(tail) - m.start())
        h = hashlib.md5(); f.seek(0); left = data_len
        while left > 0:
            b = f.read(min(4 * 1024 * 1024, left))
            if not b:
                return False
            h.update(b); left -= len(b)
    return h.hexdigest().lower() == m.group(1).decode().lower()


def rom_import_zip(zip_path: str, model: str, repo_dir: str, verify=tar_md5_ok, log=None) -> dict:
    """08/12f: giải nén zip ROM gốc chủ đã tải → <repo_dir>/<SM-MODEL>/ (BL_ / AP_ / CP_ / CSC_ / HOME_CSC_ .tar.md5).
    Chặn nhầm máy: file AP_ phải mang đúng mã máy. Kiểm MD5 từng file trước khi đưa vào kho (lỗi → xoá, kho giữ nguyên).
    Khoá <MODEL>/.dang-nhap (nhiều tiến trình cùng thấy 1 zip). → {"ok", "files", "why"}"""
    import os, shutil, time as _t, zipfile
    say = log or (lambda *_: None)
    code = rom_code(model)
    if not code or not repo_dir:
        return {"ok": False, "files": [], "why": "thiếu mã máy / thư mục kho ROM"}
    dst = os.path.join(repo_dir, "SM-" + code)
    os.makedirs(dst, exist_ok=True)
    lock = os.path.join(dst, ".dang-nhap")
    try:
        if os.path.exists(lock) and _t.time() - os.path.getmtime(lock) > 1800:
            os.remove(lock)                                   # khoá cũ (tiến trình chết giữa chừng)
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.close(fd)
    except OSError:
        return {"ok": False, "files": [], "why": "đang có tiến trình khác nhập ROM này"}
    tmp = os.path.join(dst, ".nhap-tam")
    try:
        try:
            zf = zipfile.ZipFile(zip_path)
        except (OSError, zipfile.BadZipFile) as e:
            return {"ok": False, "files": [], "why": "không mở được zip: " + str(e)[:120]}
        with zf:
            parts = {}
            for zi in zf.infolist():
                if zi.is_dir():
                    continue
                base = zi.filename.replace("\\", "/").rsplit("/", 1)[-1]
                pt = _rom_part(base)
                if pt and pt not in parts:
                    parts[pt] = (zi, base)
            if "AP" not in parts:
                return {"ok": False, "files": [], "why": "zip không có file AP_ (không phải ROM gốc Samsung dạng Odin)"}
            if code not in parts["AP"][1].upper():
                return {"ok": False, "files": [], "why": "ROM của máy khác (file " + parts["AP"][1] + " không mang mã " + code + ")"}
            shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
            got = []
            for pt in ROM_PARTS:
                if pt not in parts:
                    continue
                zi, base = parts[pt]
                say("giải nén " + base + " (" + str(round(zi.file_size / 1048576)) + " MB)…")
                out = os.path.join(tmp, base)
                with zf.open(zi) as src, open(out, "wb") as w:
                    shutil.copyfileobj(src, w, 4 * 1024 * 1024)
                if verify and not verify(out):
                    return {"ok": False, "files": [], "why": "sai MD5: " + base + " (file tải lỗi — tải lại)"}
                got.append(base)
        for f in os.listdir(dst):                             # bộ cũ (nếu có) của cùng loại → thay bằng bộ mới
            if _rom_part(f) in {_rom_part(g) for g in got}:
                try: os.remove(os.path.join(dst, f))
                except OSError: pass
        for g in got:
            os.replace(os.path.join(tmp, g), os.path.join(dst, g))
        return {"ok": True, "files": got, "why": ""}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        try: os.remove(lock)
        except OSError: pass


def device_checklist(st: dict) -> dict:
    """08/12 (Claude): máy thật CÒN THIẾU GÌ + CÁCH LÀM từng bước (chung cho cloudphoned → web admin và công cụ Nhận diện & Cài máy).
    st: usb_state, model, rooted, magisk, home, battery (int), rented_by ('admin' | 'customer' | None), in_kho, has_baseline,
        oem_unlock ('1' | '0' | ''), romtool_ok, rom_ok (True / False / None = không biết), rom_dir.
    Trả {"miss": [{"t": việc thiếu, "how": cách làm}], "ok": [điều đã đạt], "done": bool}."""
    st = st if isinstance(st, dict) else {}
    miss, ok = [], []
    add = lambda t, how, url="": miss.append(dict({"t": t, "how": how}, **({"url": url} if url else {})))
    model = (st.get("model") or "").strip().upper().replace("_", "-")
    if st.get("usb_state") not in (None, "", "device"):
        add("Máy chưa cho phép Gỡ lỗi USB (" + str(st.get("usb_state")) + ")",
            "Mở khoá màn hình điện thoại → bấm « Cho phép » (tick « Luôn cho phép từ máy tính này »). Không thấy hộp hỏi: rút cáp cắm lại; "
            "hoặc Cài đặt › Tùy chọn nhà phát triển › tắt rồi bật lại Gỡ lỗi USB.")
        return {"miss": miss, "ok": ok, "done": False}
    known = model.startswith(("SM-G93", "SM-G96", "SM-G97"))
    if not known and not st.get("in_kho"):
        add("Mẫu máy lạ (" + (model or "?") + ") — không phải S7 / S9 / S10",
            "Hệ thống chỉ tự thêm kho S7 (SM-G93x) · S9 (SM-G96x) · S10 (SM-G97x). Máy khác: thêm tay ở web admin › Máy cho thuê › 📱 Máy thật.")
    if not st.get("in_kho"):
        add("Chưa có trong kho", "Hệ thống tự thêm trong ~10 phút (chỉ S7 / S9 / S10). Hoặc thêm tay ở web admin › 📱 Máy thật (máy đang cắm → Thêm vào kho).")
    elif not st.get("has_baseline"):
        add("Chưa chuẩn bị máy (chưa cài CloudBlue Home / chưa tắt app thừa)",
            "Hệ thống tự chuẩn bị trong vài phút — hoặc bấm « 🧹 Chuẩn bị lại ».")
    home = str(st.get("home") or "")
    if home.split("/", 1)[0] == LAUNCHER_PKG:
        ok.append("Màn chính CloudBlue")
    elif st.get("has_baseline"):
        add("Màn chính chưa phải CloudBlue (" + (home.split("/", 1)[0] or "?") + ")",
            "Hệ thống tự khoá lại trong 1 phút. Vẫn chưa được: bấm « 🔒 Khoá màn chính »; báo thiếu CloudBlue Home thì bấm « 🧹 Chuẩn bị lại ».")
    if st.get("rooted") and st.get("magisk"):
        ok.append("Đã root + Magisk")
    elif st.get("rooted"):
        ok.append("Đã root")
    elif known:
        if model_bootloader_locked(model):
            add("Bản Mỹ / Canada (" + model + ") khoá bootloader — KHÔNG root được",
                "Máy vẫn cho thuê được nhưng không có Magisk / cbguard (game cần root sẽ không chạy). Muốn root: đổi sang bản quốc tế F / F-DS hoặc Hàn N / K / S / L.")
        elif str(st.get("oem_unlock") or "") == "0":
            add("Chưa bật « Mở khoá OEM » (OEM unlock)",
                "Cài đặt › Thông tin điện thoại › Thông tin phần mềm › bấm 7 lần « Số hiệu bản tạo » → quay lại Cài đặt › Tùy chọn nhà phát triển › bật « Mở khoá OEM ». "
                "Không thấy mục này: kết nối Wi-Fi, chỉnh ngày lùi 7 ngày, kiểm tra cập nhật phần mềm rồi khởi động lại máy.")
        elif not st.get("romtool_ok"):
            add("Máy chủ chưa có ROM Tool → chưa tự root",
                "Chép thư mục CloudBlue-ROM-Magisk-Tool vào C:\\blue\\romtool (hoặc ghi ROMTOOL_DIR=<thư mục> trong C:\\blue\\cloudphone.conf) rồi bấm ↻ Bật lại trên bảng máy thật.")
        elif st.get("rom_ok") is False:
            add("Thiếu ROM gốc " + model + " trong kho ROM",
                "Bấm « 🌐 Mở trang tải ROM » → tải file .zip của " + model + " (đúng vùng máy, VD máy Hàn K = KTC) về thư mục Downloads trên máy chủ này. "
                "Không cần giải nén: hệ thống tự thấy file, giải nén, kiểm MD5, đưa vào " + (st.get("rom_dir") or "kho-rom") + "\\" + model
                + "\\ rồi tự root (≤ 2 phút sau khi tải xong).", rom_page_url(model))
        elif st.get("battery") is not None and int(st.get("battery") or 0) < REAL_ROOT_MIN_BAT_DEFAULT:
            add("Pin " + str(st.get("battery")) + "% — chưa đủ để flash (cần ≥ " + str(REAL_ROOT_MIN_BAT_DEFAULT) + "%)",
                "Cứ cắm sạc (củ ≥ 2A) — đủ pin hệ thống tự root + cài Magisk.")
        elif st.get("rented_by") == "customer":
            add("Đang có khách thuê → chưa root", "Tự root sau khi khách trả máy (máy admin thuê thử thì vẫn tự root ngay).")
        else:
            add("Chưa root — đủ điều kiện, hệ thống đang / sẽ tự root + cài Magisk",
                "Không cần làm gì: để máy cắm USB. Muốn chạy ngay: bấm « 🔓 Root ngay ». Máy sẽ tự vào Download mode → flash → khởi động lại (5–15 phút).")
    return {"miss": miss, "ok": ok, "done": not miss}


def root_supported(model: str) -> bool:
    """True nếu mẫu máy thuộc dòng Samsung S7 / S9 / S10 được ROM Tool hỗ trợ tự root.
    Bản Mỹ/Canada khoá bootloader (hậu tố U / U1 / W) → False: không root được, hệ thống bỏ qua cbguard."""
    m = (model or "").strip().upper().replace("_", "-")
    if not m:
        return False
    if not m.startswith("SM-"):
        m = "SM-" + m
    if model_bootloader_locked(m):
        return False
    return any(m.startswith(p) for p in ROOT_MODELS)


def root_supported_hw(model: str = "", board: str = "", bootloader: str = "", model_id: str = "") -> bool:
    """14/12n · #172/#174: Kiểm hỗ trợ root theo cả tên model, phần cứng (board/bootloader) và model_id trong kho.
    Hữu ích cho máy trong Box P30 đã đổi ro.product.model (VD Armor-8 / Armor-Pad-3-Pro) chạy main Samsung S7/S9/S10."""
    if root_supported(model):
        return True
    bl = (bootloader or "").strip().upper()
    if bl:
        m_bl = re.match(r"^(G9[367]\d[A-Z0-9]{1,2})", bl)
        if m_bl:
            cand = "SM-" + m_bl.group(1)
            if model_bootloader_locked(cand):
                return False
            if root_supported(cand):
                return True
    bd = (board or "").strip().lower()
    if bd and re.match(r"^(exynos9820|exynos9810|exynos8890|beyond|star|hero)", bd):
        return True
    mid = (model_id or "").strip().lower()
    if mid in ("s7", "s9", "s10"):
        return True
    return False


def parse_cmdline_hw(cmdline: str = "", props: dict = None) -> dict:
    """14/12o + 15/12d · #179/#181/#182/#190: Phân tích phần cứng thật từ /proc/cmdline + props để phát hiện ROM Box P30 giả model/platform/bootloader/fingerprint."""
    props = props if isinstance(props, dict) else {}
    cl = str(cmdline or "")
    kv = {}
    for tok in cl.split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            kv[k.strip()] = v.strip()
    em_model = (props.get("ro.boot.em.model") or kv.get("androidboot.em.model") or kv.get("model") or "").strip()
    bl_cmd = (kv.get("androidboot.bootloader") or "").strip()
    bl_prop = (props.get("ro.boot.bootloader") or props.get("ro.bootloader") or "").strip()
    bl_alt = (props.get("ro.bootloader") or "").strip()
    plat = (props.get("ro.board.platform") or "").strip()
    pboard = (props.get("ro.product.board") or "").strip()
    rhw = (props.get("ro.hardware") or kv.get("androidboot.hardware") or "").strip()
    # Ưu tiên board phần cứng thật (Exynos/Samsung) nếu ro.board.platform bị ROM Box P30 giả sang chip khác (VD MT6789V/CD trên exynos9810)
    board = ""
    for b_cand in (pboard, plat, rhw):
        if b_cand and re.match(r"^(exynos9820|exynos9810|exynos8890|beyond|star|hero)", b_cand.lower()):
            board = b_cand
            break
    if not board:
        board = plat or pboard or rhw
    model = (props.get("ro.product.model") or "").strip()
    fp = (props.get("ro.build.fingerprint") or "").strip()
    rel = (props.get("ro.build.version.release") or "").strip()

    real_model = ""
    for cand in (em_model, model):
        c = cand.upper().replace("_", "-")
        if re.match(r"^SM-[GN]\d{3}", c):
            real_model = c
            break
    if not real_model:
        for b_src in (bl_cmd, bl_prop, bl_alt):
            m_bl = re.match(r"^(G9[367]\d(?:U1|[A-Z])|N9[3567]\d(?:U1|[A-Z]))", (b_src or "").strip().upper())
            if m_bl:
                real_model = "SM-" + m_bl.group(1)
                break
    # 15/12r1 · #191/#192: Nhận diện chính xác bo mạch Samsung qua Device Tree nhân Linux (spoofer ROM Box P30 không thể giả)
    dt_model = (props.get("dt_model") or props.get("ro.product.vendor.device") or props.get("ro.product.odm.device") or "").strip()
    dt_low = dt_model.lower()
    if not real_model and dt_low:
        for kw, sm_code in (
            ("star2lte", "SM-G965F"), ("star2qlte", "SM-G965U"), ("star2", "SM-G965F"),
            ("starlte", "SM-G960F"), ("starqlte", "SM-G960U"), ("star", "SM-G960F"),
            ("crownlte", "SM-N960F"), ("crownqlte", "SM-N960U"), ("crown", "SM-N960F"),
            ("beyondx", "SM-G977B"), ("beyond2", "SM-G975F"), ("beyond1", "SM-G973F"), ("beyond0", "SM-G970F"),
            ("hero2lte", "SM-G935F"), ("herolte", "SM-G930F"),
            ("dream2lte", "SM-G955F"), ("dreamlte", "SM-G950F"),
        ):
            if kw in dt_low:
                real_model = sm_code
                break

    bd_low = board.lower()
    is_exynos = bool(re.match(r"^(exynos9820|exynos9810|exynos8890|beyond|star|hero)", bd_low))
    spoof_reasons = []
    if is_exynos and model and not re.match(r"(?i)^(SM-)?[GN]\d{3}|Galaxy", model):
        spoof_reasons.append(f"model giả '{model}' trên chip Samsung {board}")
    if is_exynos and plat and plat.lower() != bd_low and not re.match(r"^(exynos|universal|samsung|beyond|star|hero)", plat.lower()):
        spoof_reasons.append(f"platform giả '{plat}' trên board thật '{board}'")
    bl_chk = bl_prop or bl_alt
    if is_exynos and bl_chk and re.match(r"^(AP|BP|UP|TP|SP|ZP)\d[A-Z0-9]\.", bl_chk.upper()):
        spoof_reasons.append(f"bootloader giả '{bl_chk}' trên {board}")
    if fp and ("test-keys" in fp or "dev-keys" in fp or ":userdebug/" in fp or ":eng/" in fp):
        spoof_reasons.append("fingerprint tuỳ biến (test-keys/userdebug)")
    # Phát hiện fingerprint ghép giả (Frankenstein): Android <= 13 nhưng mang mã dựng Pixel Android 14/15/16 (UP1A/UP2A/AP2A/AP31/BP2A/BP3A)
    if fp and re.search(r":(10|11|12|13)/[^/]+/(UP|AP|BP)\d[A-Z0-9]\.", fp):
        spoof_reasons.append("fingerprint ghép giả không có chứng nhận CTS Google")
    elif rel and rel.split(".")[0] in ("10", "11", "12", "13") and bl_chk and re.match(r"^(UP|AP|BP)\d[A-Z0-9]\.", bl_chk.upper()):
        if not any("bootloader giả" in r for r in spoof_reasons):
            spoof_reasons.append(f"mã dựng giả '{bl_chk}' không khớp Android {rel}")

    chip_family = ""
    if bd_low.startswith(("exynos9820", "beyond")):
        chip_family = "S10 (Exynos 9820)"
    elif bd_low.startswith(("exynos9810", "star")):
        chip_family = "S9/Note9 (Exynos 9810)"
    elif bd_low.startswith(("exynos8890", "hero")):
        chip_family = "S7 (Exynos 8890)"

    return {
        "model": model,
        "em_model": em_model,
        "real_model": real_model,
        "board": board,
        "platform": plat,
        "product_board": pboard,
        "chip_family": chip_family,
        "bootloader": bl_chk,
        "cmdline_bootloader": bl_cmd,
        "fingerprint": fp,
        "spoofed_rom": bool(spoof_reasons),
        "spoof_reasons": spoof_reasons,
        "recovery_mode": model_root_via_recovery(real_model or model, board),
    }


def parse_users(out: str) -> list:
    """05/12 · Đọc danh sách user ID từ `pm list users` (UserInfo{id:name:flags})."""
    ids = []
    for m in re.finditer(r"UserInfo\{(\d+):", out or ""):
        u = int(m.group(1))
        if u not in ids:
            ids.append(u)
    return sorted(ids)


def parse_magisk_int(out: str):
    """05/12 · Đọc 1 số nguyên từ kết quả `magisk --sqlite "SELECT value ..."` (dạng `value=2` hoặc `2`)."""
    for raw in (out or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        m = re.search(r"(?:^|\|)value=(-?\d+)(?:\||$)", s)
        if m:
            return int(m.group(1))
        if re.fullmatch(r"-?\d+", s):
            return int(s)
    return None


def parse_magisk_uids(out: str) -> list:
    """05/12 · Đọc danh sách UID >= 10000 từ `magisk --sqlite "SELECT uid FROM policies WHERE uid >= 10000"`."""
    uids = []
    for raw in (out or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        m = re.search(r"(?:^|\|)uid=(\d+)(?:\||$)", s)
        if m:
            u = int(m.group(1))
        elif re.fullmatch(r"\d+", s):
            u = int(s)
        else:
            continue
        if u >= 10000 and u not in uids:
            uids.append(u)
    return sorted(uids)


def parse_wm_size_override(out: str) -> bool:
    """05/12 · True nếu `wm size` đang có `Override size:`."""
    o = re.search(r"Override\s+size:\s*(\d+)x(\d+)", out or "", re.IGNORECASE)
    p = re.search(r"Physical\s+size:\s*(\d+)x(\d+)", out or "", re.IGNORECASE)
    if o and p and int(p[1]) == 1440 and int(o[1]) == 1080 and int(o[2]) * 4 == int(p[2]) * 3:
        return False                      # 19/12 #381: FHD+ mặc định của chính Samsung (S9+/S10: 1440×2960 → 1080×2220), không phải khách chỉnh
    return bool(o)


def parse_wm_density_override(out: str, default_dpi: int = 0) -> bool:
    """05/12 · True nếu `wm density` có Override density khác mức mặc định của CloudBlue (default_dpi)."""
    m = re.search(r"Override\s+density:\s*(\d+)", out or "", re.IGNORECASE)
    if not m:
        return False
    ov = int(m.group(1))
    return not (default_dpi and ov == int(default_dpi))


def _magisk_sql_cmd(sql: str) -> str:
    """05/12 · Dựng lệnh chạy `magisk --sqlite` qua `su -c`."""
    escaped = sql.replace("\\", "\\\\").replace('"', '\\"')
    return f'su -c "magisk --sqlite \\"{escaped}\\""'


def _magisk_missing_out(code: int, out: str) -> bool:
    low = (out or "").lower()
    return code == 127 or "not found" in low or "inaccessible" in low


# ---------------------------------------------------------------------------
# 05/12 15:01 (Claude) · CHỐNG PHÁ MÁY THUÊ — cbguard: script root chạy nền trên điện thoại (Magisk service.d → tự chạy lại mỗi lần bật máy)
#   · khách bấm TẮT NGUỒN (menu nguồn, bảng thông báo, Cài đặt, hẹn giờ tắt…) → đổi thành KHỞI ĐỘNG LẠI: Android đặt
#     sys.shutdown.requested="0<lý do>" ngay đầu quá trình tắt (vài giây trước khi tắt hẳn) → cbguard đặt sys.powerctl=reboot.
#     Tắt vì quá nóng / hết pin (lý do có "thermal" / "battery") thì KHÔNG đổi (bảo vệ phần cứng). S10: khởi động lại qua recovery (giữ root).
#   · CPU + GPU tối đa PERF_PCT % (mặc định 85) — ghi lại mỗi 30 giây (Samsung hay tự nâng lại); khách không có root (Magisk chỉ ADB) nên không ép xung được.
#   · khách tắt Gỡ lỗi USB / Tuỳ chọn nhà phát triển → tự bật lại (máy chủ không mất máy).
#   · user restriction no_factory_reset: chặn khôi phục cài đặt gốc — CHỈ bo ROM AOSP của Box; ROM gốc Samsung thì KHÔNG (xem OEM_STATE_SH, #399).
#   · 06/12a TỰ NỐI LẠI USB (tin chủ shop 06/12 04:39): máy chủ (PC) sập / khởi động lại → cáp vẫn có điện nhưng điện thoại KHÔNG
#     nối lại dữ liệu (S10 thật: 04:14 có điện, USB_STATE đứng ở DISCONNECTED 26 phút tới khi rút cáp cắm lại). Có điện từ máy tính
#     (power_supply/usb/online=1) mà cổng USB chưa 'configured' liên tục ≥ 60 giây → ghi disconnect / connect vào soft_connect của
#     UDC (máy cũ không có thì tắt-bật sys.usb.config). 4 lần đầu mỗi 60 giây, sau đó 10 phút / lần (cục sạc thường / PC tắt hẳn).
#   · 23/12r1 · #19 KHOÁ TRANG CÀI ĐẶT LÀM MẤT KẾT NỐI: tắt điểm vào Ethernet / USB trong Cài đặt, canh logcat SettingsActivity đóng
#     ngay Cài đặt khi khách mở trang Ethernet / USB / Tuỳ chọn nhà phát triển / Đặt lại (+ thông báo CloudBlue), và tự bật lại
#     Ethernet khi bị tắt (eth_disabled=0 → nháy eth0 → khởi động lại nếu mở OEM, giãn 6 giờ). REAL_PAGE_LOCK=0 để tắt; /data/adb/cb_pages_off để tạm mở.
#   · 26/12r1 · #71 PIN LUÔN ĐẦY: bo trong Box không có pin, ăn điện thẳng → Android vẫn tưởng đang xả (AC false, % tụt dần, cảnh báo pin yếu,
#     0 % là tự tắt máy). cbguard ghim BatteryService: ac 1 · status 5 (đầy, không hiện thông báo sạc) · level 100 · temp 30 °C (dumpsys battery set,
#     không đụng phần cứng), canh lại mỗi 30 giây và sau mỗi lần khởi động. REAL_BAT_FULL: 0 tắt (trả số thật) · 1 chỉ bo không pin (mặc định) · 2 mọi máy.
#   · 01/01r1 · #151 GAME CẤM ADB: có game trong danh sách (AOP) → tắt THẬT Gỡ lỗi USB (adb_enabled=0, Android tự dừng dịch vụ adbd, xoá service.adb.tcp.port)
#     và chạy 1 tiến trình adbd riêng ở cổng 5555 cho máy chủ. Chỉ Android 9–10 đã root + đang nối dây LAN; mất LAN / máy chủ không nối lại được trong 2 phút /
#     tiến trình riêng chết liên tục → tự bật lại như cũ; khởi động lại máy thì Android tự bật ADB như thường. AOM: 0 tắt · 1 theo danh sách · 2 luôn tắt ADB.
# Admin cần tắt hẳn 1 máy: đặt trạng thái 🚫 Tắt trong admin › 📱 Máy thật → cloudphoned gỡ cbguard (remove_guard).
# ---------------------------------------------------------------------------
GUARD_VER = "02.01r1"  # b: GPU Exynos đọc gpu_freq_table · c: 100% = trả xung về gốc · d: giữ khoá GPU mỗi 0,5 giây (epic Samsung hay nhả) · e: ít tốn CPU (resetprop -w + fifo)
                       # 06.12a: TỰ NỐI LẠI USB — máy chủ sập / khởi động lại mà điện thoại có điện nhưng không nối dữ liệu → tự rút-cam cổng USB bằng phần mềm
                       # 14.12d: HỖ TRỢ BOX P30 LAN/OTG — giữ mở ADB TCP 5555 qua khởi động lại (khi có eth0/usb0 hoặc /data/adb/cb_lan_adb) + usb_fix bỏ qua khi đang chạy OTG Ethernet
                       # 14.12e: ẨN ROOT & PLAY INTEGRITY — tự resetprop che bootloader/Knox + tự đưa app/game không xin root vào Magisk DenyList
                       # 14.12k: SỬA DỨT ĐIỂM ẨN ROOT — che thêm ro.boot.mode=recovery (S10), ro.debuggable=0, ro.secure=1, ro.adb.secure=1, vendor.boot.*, gỡ com.android.vending khỏi DenyList khi có PIF, ẩn app Magisk, tự tải & đẩy custom.pif.prop (spoofProvider=1) từ máy chủ
                       # 14.12o: #179/#181/#182 — che thêm vbmeta.digest, build.fingerprint/description, QEMU/emulator markers, Zygisk Assistant, xoá cache DroidGuard GMS, hỗ trợ TrickyStore target.txt + vá boot Magisk trực tiếp trên máy khi có adb root / TWRP
                       # 15.12a: #184 — chống văng game (tắt Android 12 Phantom Process Killer, Cached Apps Freezer, Adaptive Battery, Doze, Samsung GOS; giãn hide_root_apps từ 30s → 5 phút) & chống đá game/nghẽn ADB khi đang thuê (lock_home go_home=False + mute rented nhẹ)
                       # 15.12d: #190 — chống chặn game máy thật toàn diện (che dấu vết ROM tuỳ biến / USB debug / thư mục anti-cheat / mock location / adb_wifi + phát hiện chính xác Box P30 spoofed ROM qua ro.product.board & Frankenstein fingerprint + chẩn đoán sâu)
                       # 15.12f: #190 — dọn /data/local/tmp/cb-su-* & scrcpy rác, sạch install_non_market_apps/package_verifier Android 10+, thêm TrickyStore + keybox.xml, sửa _remove_accounts_ui ưu tiên email trước 'google' (tránh bấm nhầm Autofill trên AOSP 12L) + stayon true cho LAN
                       # 21.12r9 · #52 #53: bo không pin (battery/temp <= -100) → trần mặc định NOBAT_PCT (60%), tự học hạ 5% (tối thiểu 45%) khi sụt áp SP* và hồi sau 3 ngày ổn định; giữ trần CPU liên tục 0,5s không nâng lên
                       # 23.12r1 · #19: khoá trang Cài đặt làm mất kết nối (tắt điểm vào Ethernet/USB + canh logcat SettingsActivity đóng Cài đặt cho Ethernet/USB/Development/Reset + thông báo CloudBlue + keep_net tự bật lại eth_disabled=0 / nháy eth0 / khởi động lại khi OEM mở)
                       # 26.12r1 · #71: pin luôn đầy cho bo không pin (keep_bat: dumpsys battery set ac 1 / status 5 / level 100 / temp 300, mốc /data/adb/cbguard.bat; BAT=0 hoặc gỡ cbguard → dumpsys battery reset)
                       # 01.01r1 · #151: game cấm ADB → tắt thật Gỡ lỗi USB + adbd riêng cổng 5555 cho máy chủ (AOM / AOP, mốc /data/adb/cbguard.aos)
                       # 01.01r2 · #151: bo ROM MOD S9+ có dịch vụ cb_guard (cb_rommod.sh guard) cứ ~5 giây bật lại Gỡ lỗi USB → đang tắt thì dừng dịch vụ đó (ctl.stop) + giữ hộ « Mở khoá OEM », thôi tắt thì cho chạy lại (ctl.start)
                       # 01.01r3 · #152–#157: giữ RAM trống trên S9 / S9+ Android 10 (tiến trình riêng --ram): tắt app rác Samsung / nhà mạng chạy ngầm (ghi sổ, bật lại được), đóng app hệ thống nặng nằm nền, lúc không chơi game thì xả hồ đệm hình + nén RAM nguội
                       # 01.01r4 · #159: nén sâu hơn khi không ai chạm máy (≥ 15 giây), xả Buffers, page-cluster 0, tắt hình nền động Samsung khi màn chính là CloudBlue Home, xem nhanh mỗi 10 giây
                       # 02.01r1 · #170/#171: tắt sạch sâu dấu ADB còn lại trong bộ nhớ (persist.adb.tcp.port, persist.sys.usb.config, development_settings_enabled) bằng resetprop -n; giữ nguyên trên đĩa (persistent_properties) để khởi động lại vẫn nối được cổng 5555 (AOD, mốc /data/adb/cbguard.aoh)
REAL_GAME_STAB_VER = "15.12f"
ANTICHEAT_SDCARD_JUNK = (
    "TWRP", "OrangeFox", "Fox", "PBRP", "SHRP", "Magisk",
    "LSPosed", "Xposed", "Frida", "LuckyPatcher", "GameGuardian",
)
REAL_GAME_KILLERS = ("com.samsung.android.game.gos", "com.samsung.android.sm.devicesecurity")
GUARD_DEV = "/data/adb/service.d/cbguard.sh"
KEEP_DEV = "/data/local/tmp/cbkeep.sh"
KEEP_BOOT = "/data/adb/service.d/cbkeep.sh"
KEEP_PID = "/data/local/tmp/.cbkeep.pid"
KEEP_OFF = "/data/local/tmp/.cbkeep_off"
KEEP_V = "5"
# 30/12r3 · Windows chỉ nhận dòng lệnh ≤ 32.767 ký tự: cbkeep v5 mã hoá base64 dài 33.444 → máy chủ không gửi được, máy giữ mãi bản cũ. Kịch bản dài hơn
#   mức này thì gửi từng khúc vào 1 file tạm trong máy rồi mới giải mã (Dev._b64_in).
B64_ONE_MAX, B64_PART = 31000, 12000

# 22/12 · cbkeep.sh — canh app/game đang mở (bản gốc duy nhất: windows/cbkeep.sh)
CBKEEP_SH = r"""#!/system/bin/sh
# cbkeep.sh — Canh app/game đang mở trên cloud phone & máy thật (CloudBlue).
# Tự mở lại khi app đang mở bị văng (sập hoặc bị giết ngầm); KHÔNG mở lại khi khách tự đóng.
# Viết thuần POSIX sh (tương thích mksh + toybox Android 9–15 và Git Bash sh khi thử).
# v2 (22/12g): sập lần 2 trong ~1 phút → Android hiện hộp « … đã dừng » và GIỮ tiến trình (không có am_proc_died)
#   → crash_hold: chờ HOLD_S giây, tiến trình sập (đúng PID, đúng gói) còn bị giữ thì dừng gói rồi mở lại.
#   am_crash ghi [PID, user, gói] (log thật MuMu Android 15) — v1 so nhầm PID với user nên cờ « sập lúc đang mở » không bật.
# v3 (28/12 · #99/#100 Roblox nhiều tab cửa sổ nhỏ « mở tab 1 đóng tab 2 tab 3 », « qua đêm văng hết tab »):
#   - tab cửa sổ nhỏ đang HIỆN chết ở oomAdj 101..199 (vis+1..+99) — v2 coi là chạy nền (SKIP nen). Nay: gói + user đã từng lên màn
#     (wm_set_resumed_activity, hoặc đang có cửa sổ lúc cbkeep khởi động) mà chết ở 101..199 = tab đang mở → mở lại.
#   - « da-chay »: app nhân bản (App Cloner) tự dựng lại tiến trình bằng dịch vụ nền → pidof thấy còn dù cửa sổ đã mất. Tab đang mở
#     chỉ coi là còn chạy khi CÒN CỬA SỔ của đúng gói + đúng user (dumpsys window windows).
#   - sổ mở lại tính theo gói + user (bản clone u10 / u11 không ăn chung 3 lần / 600 s với bản chính); đọc được sổ cũ « lúc gói ».
#   - sập lần 2 (hộp « đã dừng ») của tab đang hiện mà không phải app được chọn cũng được crash_hold lo (oomAdj lúc sập ≤ 199).
# v4 (29/12 · #131/#132 — app tự bật lên sau « Đóng tất cả », hộp « Tải ứng dụng này xuống từ Play » cứ hiện lại):
#   - Samsung Android 10 (S9 / S9+) ghi am_proc_died 8 ô [user, PID, gói, ?, oomAdj, …]: v1–v3 đọc ô 4 (luôn 3..7) làm oomAdj → app nào
#     chết ngầm cũng bị coi là đang mở rồi bật lên đè màn khách. Nay 8 ô → oomAdj là ô 5; 5 ô (Android gốc) và 7 ô (Samsung 12) vẫn ô 4.
#   - nhớ MỌI lần đóng gần đây (v3 chỉ nhớ lần cuối): « Đóng tất cả » nhiều app cùng lúc → app nào cũng được coi là khách đóng.
#   - app tự đóng cả tab (finish-and-remove-task) = tự thoát như app-request.
#   - game có khoá của Google Play (màn com.pairip.licensecheck.*) mà bản cài không tải từ Play: Play hiện hộp báo rồi game tự thoát
#     → không mở lại (mở lại chỉ làm hộp báo hiện thêm lần nữa).
# v5 (30/12 · #132 — hộp « Tải ứng dụng này xuống từ Play » tự hiện dù khách không mở game):
#   - Android bật ngầm tiến trình của app để chạy việc nền (JobScheduler) / nhận tin (broadcast): lúc đó oomAdj = 0 y như app đang mở,
#     app tự tắt → v1–v4 tưởng khách đang chơi bị văng rồi mở lên đè màn. Nay xem thêm procState (ô ngay sau oomAdj): 2 = màn khách đang
#     thấy, TOP_SLEEPING = màn đang tắt; số khác = chạy ngầm → kệ.
CBKEEP_V=5

D=${CBKEEP_DIR:-/data/local/tmp}
export TMPDIR="$D"
OFFF="$D/.cbkeep_off"
PAUSEF="$D/.cbkeep_pause"
PIDF="$D/.cbkeep.pid"
LOGF="$D/cbkeep.log"
HISTF="$D/.cbk_hist"
FSF="$D/.cbk_fs"
TEST_MODE=${CBKEEP_TEST:-0}
PROCD=${CBKEEP_PROC:-/proc}
HOLD_S=${CBKEEP_HOLD_S:-3}
if [ "$TEST_MODE" = 1 ]; then
  PROCD=${CBKEEP_PROC:-$D/proc}
  HOLD_S=${CBKEEP_HOLD_S:-0}
fi
CR=$(printf '\r')
# v5 · procState của app trên cùng lúc màn tắt (TOP_SLEEPING): Android 9 = 11 · 10 = 13 · 11 trở lên = 12
SDK=${CBKEEP_SDK:-}
[ -z "$SDK" ] && [ "$TEST_MODE" != 1 ] && SDK=$(getprop ro.build.version.sdk 2>/dev/null)
SDK=${SDK%$CR}
case "$SDK" in 28) TOP_SLEEP=11 ;; 29) TOP_SLEEP=13 ;; *) TOP_SLEEP=12 ;; esac

[ -f "$OFFF" ] && exit 0

if [ "$TEST_MODE" != 1 ]; then
  mkdir -p "$D" 2>/dev/null
  if [ -f "$PIDF" ]; then
    _op=$(cat "$PIDF" 2>/dev/null)
    case "$_op" in
      ''|*[!0-9]*) ;;
      *)
        if [ "$_op" != "$$" ] && kill -0 "$_op" 2>/dev/null; then
          if [ -r "/proc/$_op/cmdline" ] && tr '\0' ' ' < "/proc/$_op/cmdline" 2>/dev/null | grep -q cbkeep; then
            exit 0
          fi
        fi
        ;;
    esac
  fi
  echo "$$" > "$PIDF" 2>/dev/null
fi

HOME_PKG=""
if [ "$TEST_MODE" != 1 ]; then
  _hl=$(cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null | tail -n 1)
  _hl=${_hl%$CR}
  case "$_hl" in */*) HOME_PKG=${_hl%%/*} ;; esac
fi

log_ev() {
  printf '%s %s %s %s %s\n' "$1" "$2" "$3" "$4" "$5" >> "$LOGF" 2>/dev/null
  set -- $(wc -l < "$LOGF" 2>/dev/null)
  _lc=$1
  case "$_lc" in
    ''|*[!0-9]*) ;;
    *)
      if [ "$_lc" -gt 400 ]; then
        tail -n 200 "$LOGF" > "$LOGF.tmp" 2>/dev/null && mv -f "$LOGF.tmp" "$LOGF" 2>/dev/null
      fi
      ;;
  esac
}

do_skip() {
  log_ev "$1" "SKIP" "$2" "$3" "$4"
  if [ "$TEST_MODE" = 1 ]; then
    printf 'SKIP %s %s\n' "$2" "$4"
  fi
}

is_ignored() {
  case "$1" in
    ''|android|system|\
    com.android.*|com.google.android.*|\
    com.mumu.*|com.netease.*|app.lawnchair*|\
    com.sec.*|com.samsung.*|vn.cloudblue.*|shop.blueroblox.*|\
    com.topjohnwu.magisk|io.github.huskydg.magisk)
      return 0 ;;
  esac
  [ -n "$HOME_PKG" ] && [ "$1" = "$HOME_PKG" ] && return 0
  return 1
}

split5() {
  _s=$1
  f1=${_s%%,*}
  if [ "$_s" = "$f1" ]; then f2=""; f3=""; f4=""; f5=""; return; fi
  _s=${_s#*,}; f2=${_s%%,*}
  if [ "$_s" = "$f2" ]; then f3=""; f4=""; f5=""; return; fi
  _s=${_s#*,}; f3=${_s%%,*}
  if [ "$_s" = "$f3" ]; then f4=""; f5=""; return; fi
  _s=${_s#*,}; f4=${_s%%,*}
  if [ "$_s" = "$f4" ]; then f5=""; return; fi
  f5=${_s#*,}
}

# Mở gói $1 cho user $2 (màn khởi động của app; không có thì monkey cho user 0)
start_pkg() {
  _sc=$(cmd package resolve-activity --brief --user "$2" -c android.intent.category.LAUNCHER "$1" 2>/dev/null | tail -n 1)
  _sc=${_sc%$CR}
  case "$_sc" in
    */*)
      am start --user "$2" -n "$_sc" -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -f 0x10200000 >/dev/null 2>&1
      ;;
    *)
      if [ "$2" = 0 ]; then
        monkey -p "$1" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
      fi
      ;;
  esac
  return 0
}

# v3 · Gói + user ĐÃ LÊN MÀN (tab khách đã mở): « gói@user » trong SEEN. Thêm khi app lên màn, bỏ khi app bị đóng / chết lúc chạy nền.
SEEN=" "
seen_has() {
  case "$SEEN" in *" $1@$2 "*) return 0 ;; esac
  return 1
}
seen_add() {
  seen_has "$1" "$2" && return 0
  [ ${#SEEN} -gt 4000 ] && SEEN=" "
  SEEN="$SEEN$1@$2 "
}
seen_del() {
  seen_has "$1" "$2" || return 0
  SEEN="${SEEN%%" $1@$2 "*} ${SEEN#*" $1@$2 "}"
}

# v4 · Các lần gói bị đóng chủ động (am_kill) gần đây, mỗi dòng « gói|user|PID|lúc|lý do » (mới nhất ở cuối)
NL='
'
KILLS="$NL"
kill_add() {
  [ ${#KILLS} -gt 3000 ] && KILLS="$NL"
  KILLS="$KILLS$1|$2|$3|$4|$5$NL"
}
# Gói $1 của user $2 (PID $3) chết lúc $4 là do vừa bị đóng? → _kw = lý do. Đúng PID: ≤ 30 s (game nặng nhả bộ nhớ lâu); khác PID: ≤ 5 s
kill_recent() {
  _kw=""
  case "$KILLS" in *"$NL$1|$2|"*) ;; *) return 1 ;; esac
  _kr=${KILLS##*"$NL$1|$2|"}
  _kr=${_kr%%"$NL"*}
  _kpid=${_kr%%|*}
  _kr=${_kr#*|}
  _kt=${_kr%%|*}
  case "$_kt" in ''|*[!0-9]*) return 1 ;; esac
  _kd=$(($4 - _kt))
  [ "$_kd" -ge -1 ] || return 1
  if [ "$_kpid" = "$3" ]; then
    [ "$_kd" -le 30 ] || return 1
  else
    [ "$_kd" -le 5 ] || return 1
  fi
  _kw=${_kr#*|}
  return 0
}

# Danh sách cửa sổ (khi thử: file $D/wins giả; không có file = không đọc được)
wins_dump() {
  if [ "$TEST_MODE" = 1 ]; then
    [ -f "$D/wins" ] && cat "$D/wins" 2>/dev/null
    return 0
  fi
  dumpsys window windows 2>/dev/null
}

# Gói $1 của user $2 còn CỬA SỔ? (dòng « Window{… u<user> <gói>/… ») — không đọc được danh sách → coi như còn (giữ cách v2)
has_win() {
  _hw=$(wins_dump | grep -F 'Window{')
  [ -z "$_hw" ] && return 0
  printf '%s\n' "$_hw" | grep -qF " u$2 $1/"
}

# Lúc cbkeep khởi động: tab đang có cửa sổ = đã lên màn (khách mở từ trước khi cbkeep chạy / cập nhật)
seen_seed() {
  _sl=$(wins_dump | sed -n 's/.*Window{[0-9a-f]* u\([0-9][0-9]*\) \([A-Za-z0-9_.]*\)\/.*/\2@\1/p')
  for _se in $_sl; do
    _sp=${_se%@*}
    _su=${_se##*@}
    is_ignored "$_sp" || seen_add "$_sp" "$_su"
  done
  return 0
}

# oomAdj hiện tại của PID $1 → _oa (không đọc được → rỗng)
adj_of() {
  _oa=""
  case "$1" in ''|*[!0-9]*) return 0 ;; esac
  _oa=$(cat "$PROCD/$1/oom_score_adj" 2>/dev/null)
  _oa=${_oa%$CR}
  case "$_oa" in ''|-|*[!0-9-]*) _oa="" ;; esac
  return 0
}

# v5 · procState đang áp dụng của PID $1 gói $2 → _ps (không đọc được → rỗng; khi thử: file cb_pst giả)
pst_of() {
  _ps=""
  case "$1" in ''|*[!0-9]*) return 0 ;; esac
  if [ "$TEST_MODE" = 1 ]; then
    _ps=$(cat "$PROCD/$1/cb_pst" 2>/dev/null)
  else
    _ps=$(dumpsys activity processes "$2" 2>/dev/null | sed -n "/ProcessRecord{[^ ]* $1:/,/setProcState=/p" | sed -n 's/.*setProcState=\([0-9]*\).*/\1/p' | head -n 1)
  fi
  _ps=${_ps%$CR}
  return 0
}

# v5 · procState $1 = màn khách đang thấy (2 = TOP, hoặc TOP_SLEEPING lúc tắt màn)? Không ghi / không đọc được → coi như phải (giữ cách v4)
on_screen() {
  case "$1" in ''|*[!0-9]*|2|"$TOP_SLEEP") return 0 ;; esac
  return 1
}

# Số lần đã mở lại gói $1 của user $3 trong 600 s tính tới $2 → _hc (chỉ đọc sổ; vòng chính tự dọn sổ). Dòng sổ cũ « lúc gói » = user 0
hold_count() {
  _hc=0
  [ -f "$HISTF" ] || return 0
  while IFS=' ' read -r _ht _hp _hu; do
    case "$_ht" in ''|*[!0-9]*) continue ;; esac
    [ -z "$_hu" ] && _hu=0
    [ "$_hp" = "$1" ] && [ "$_hu" = "$3" ] && [ $(($2 - _ht)) -le 600 ] && _hc=$((_hc + 1))
  done < "$HISTF"
  return 0
}

# Gói $1 đang có tiến trình chạy? (khi thử: dò cmdline trong PROCD giả)
is_running() {
  if [ "$TEST_MODE" = 1 ]; then
    for _ir in "$PROCD"/*/cmdline; do
      [ -f "$_ir" ] || continue
      _irn=$(tr '\0' ' ' < "$_ir" 2>/dev/null)
      _irn=${_irn%% *}
      [ "$_irn" = "$1" ] && return 0
    done
    return 1
  fi
  pidof "$1" >/dev/null 2>&1
}

# am_kill gói $1 lý do $2 lúc $3 là do chính crash_hold dừng gói? (dấu FSF « gói lúc », lý do « stop <gói> … », ≤ 10 s)
own_stop() {
  case "$2" in "stop $1"*) ;; *) return 1 ;; esac
  [ -f "$FSF" ] || return 1
  _osp=""
  _ost=""
  read -r _osp _ost < "$FSF" 2>/dev/null
  [ "$_osp" = "$1" ] || return 1
  case "$_ost" in ''|*[!0-9]*) return 1 ;; esac
  [ $(($3 - _ost)) -ge -2 ] && [ $(($3 - _ost)) -le 10 ]
}

# 22/12g · App đang mở bị SẬP ($1 = PID, $2 = gói, $3 = user, $4 = lúc sập). Sập lần 2 trong ~1 phút Android hiện hộp
#   « … đã dừng / keeps stopping » và GIỮ tiến trình chờ khách bấm → không có am_proc_died → v1 không mở lại.
#   Chờ HOLD_S giây: tiến trình sập (đúng PID, đúng gói) vẫn còn → dừng gói (đóng luôn hộp lỗi) rồi mở lại.
#   Đã chết như thường (sập lần đầu) → nhánh am_proc_died lo. Vẫn theo tạm dừng / tắt / tối đa 3 lần mỗi 600 s.
#   KHÔNG đụng hộp « không phản hồi » (ANR): game nặng hay đứng vài giây rồi chạy tiếp.
crash_hold() {
  case "$1" in ''|*[!0-9]*) return 0 ;; esac
  [ "$HOLD_S" -gt 0 ] 2>/dev/null && sleep "$HOLD_S"
  [ -f "$OFFF" ] && return 0
  [ -d "$PROCD/$1" ] || return 0
  _hn=$(tr '\0' ' ' < "$PROCD/$1/cmdline" 2>/dev/null)
  _hn=${_hn%% *}
  [ "$_hn" = "$2" ] || return 0
  _hnow=$4
  if [ "$TEST_MODE" != 1 ]; then
    _hnow=$(date +%s 2>/dev/null)
    case "$_hnow" in ''|*[!0-9]*) _hnow=$4 ;; esac
  fi
  if [ -f "$PAUSEF" ]; then
    _hpt=$(cat "$PAUSEF" 2>/dev/null)
    _hpt=${_hpt%%.*}
    case "$_hpt" in
      ''|*[!0-9]*) ;;
      *)
        if [ $((_hnow - _hpt)) -lt 120 ]; then
          do_skip "$_hnow" "$2" "$3" "pause"
          return 0
        fi
        ;;
    esac
  fi
  hold_count "$2" "$_hnow" "$3"
  if [ "$_hc" -ge 3 ]; then
    do_skip "$_hnow" "$2" "$3" "lap"
    return 0
  fi
  printf '%s %s %s\n' "$_hnow" "$2" "$3" >> "$HISTF" 2>/dev/null
  printf '%s %s\n' "$2" "$_hnow" > "$FSF" 2>/dev/null      # am_kill « stop <gói> » ngay sau đây là của cbkeep, không phải khách đóng
  if [ "$TEST_MODE" = 1 ]; then
    rm -rf "$PROCD/$1" 2>/dev/null                    # thử: dừng gói = tiến trình cũ mất · mở lại = tiến trình mới (PID + 1)
    mkdir -p "$PROCD/$(($1 + 1))" 2>/dev/null && printf '%s\0' "$2" > "$PROCD/$(($1 + 1))/cmdline"
    printf 'HOLD %s %s\n' "$2" "$3"
    log_ev "$_hnow" "RELAUNCH" "$2" "$3" "sap-hop"
    printf 'RELAUNCH %s %s\n' "$2" "$3"
    return 0
  fi
  am force-stop --user "$3" "$2" >/dev/null 2>&1
  sleep 1
  start_pkg "$2" "$3"
  log_ev "$_hnow" "RELAUNCH" "$2" "$3" "sap-hop"
  return 0
}

run_loop() {
  RES_PKG=""
  RES_USER=""
  KILLS="$NL"
  FIN_PKG=""
  FIN_T=""
  CRASH_PKG=""
  CRASH_T=""
  CRASH_FG=0
  CRASH_TOP=0
  CRASH_USR=""
  LIC_PKG=""
  LIC_USER=""
  LIC_T=""
  seen_seed

  while IFS= read -r line; do
    line=${line%$CR}
    case "$line" in *:*\[*\]) ;; *) continue ;; esac
    _head=${line%%:*}
    _tail=${line#*:}

    _oifs=$IFS
    set -f
    IFS=' 	'
    # shellcheck disable=SC2086
    set -- $_head
    set +f
    IFS=$_oifs
    _ts=$1
    _tag=$5
    now=${_ts%%.*}
    case "$now" in ''|*[!0-9]*) continue ;; esac

    _body=${_tail#*\[}
    _body=${_body%\]*}
    split5 "$_body"

    case "$_tag" in
      wm_set_resumed_activity|am_set_resumed_activity)
        case "$f2" in
          */*)
            RES_PKG=${f2%%/*}
            RES_USER=$f1
            is_ignored "$RES_PKG" || seen_add "$RES_PKG" "$RES_USER"
            # v4: màn kiểm quyền Google Play vừa lên → nhớ gói; game vào được màn chính của nó (được cấp quyền) → bỏ nhớ
            case "$f2" in
              */com.pairip.*)
                LIC_PKG=$RES_PKG
                LIC_USER=$RES_USER
                LIC_T=$now
                ;;
              *)
                [ "$RES_PKG" = "$LIC_PKG" ] && [ "$RES_USER" = "$LIC_USER" ] && LIC_PKG=""
                ;;
            esac
            ;;
        esac
        ;;

      am_kill)
        # 22/12g: am_kill do CHÍNH crash_hold dừng gói (dấu .cbk_fs cùng gói, ≤ 10 s) → không coi là khách đóng
        if ! own_stop "$f3" "$f5" "$now"; then
          kill_add "$f3" "$f1" "$f2" "$now" "$f5"
          seen_del "$f3" "$f1"
        fi
        ;;

      wm_finish_activity|am_finish_activity)
        case "$f5" in
          app-request*|finish-and-remove-task*)
            case "$f4" in
              */*)
                FIN_PKG=${f4%%/*}
                FIN_T=$now
                seen_del "$FIN_PKG" "$f1"
                ;;
            esac
            ;;
        esac
        ;;

      am_crash)
        for _c in "$f1" "$f2" "$f3"; do
          case "$_c" in
            *.*)
              case "$_c" in
                *[!0-9.]*)
                  CRASH_PKG=$_c
                  CRASH_T=$now
                  # app đang ở màn trên cùng lúc sập? (Android có thể đẩy oomAdj lên trước khi tiến trình chết hẳn)
                  # 22/12g: Android ghi [PID, user, gói] (log thật) — vẫn nhận dạng cũ [user, PID, gói]
                  CRASH_FG=0
                  CRASH_TOP=0
                  _cpid=""
                  CRASH_USR=""
                  if [ "$_c" = "$RES_PKG" ]; then
                    if [ "$f2" = "$RES_USER" ]; then
                      CRASH_FG=1
                      _cpid=$f1
                    elif [ "$f1" = "$RES_USER" ]; then
                      CRASH_FG=1
                      _cpid=$f2
                    fi
                    [ "$CRASH_FG" = 1 ] && CRASH_USR=$RES_USER && CRASH_TOP=1
                  fi
                  # v3: tab cửa sổ nhỏ đang HIỆN (đã lên màn, oomAdj lúc sập 0..199) dù không phải app được chọn
                  if [ "$CRASH_FG" = 0 ]; then
                    for _cu in "$f2" "$f1"; do
                      if [ "$_cu" = "$f2" ]; then _cp=$f1; else _cp=$f2; fi
                      seen_has "$_c" "$_cu" || continue
                      adj_of "$_cp"
                      case "$_oa" in ''|-*) continue ;; esac
                      if [ "$_oa" -le 199 ]; then
                        # v5: oomAdj thấp vì đang chạy việc nền / nhận tin chứ không phải tab đang hiện → không mở lên đè màn khách
                        pst_of "$_cp" "$_c"
                        on_screen "$_ps" || continue
                        CRASH_FG=1
                        _cpid=$_cp
                        CRASH_USR=$_cu
                        break
                      fi
                    done
                  fi
                  if [ "$CRASH_FG" = 1 ]; then
                    if [ "$TEST_MODE" = 1 ]; then
                      crash_hold "$_cpid" "$_c" "$CRASH_USR" "$now"
                    else
                      crash_hold "$_cpid" "$_c" "$CRASH_USR" "$now" </dev/null >/dev/null 2>&1 &
                    fi
                  fi
                  break
                  ;;
              esac
              ;;
          esac
        done
        ;;

      am_proc_died)
        _usr=$f1
        _dpid=$f2
        _proc=$f3
        _adj=$f4
        _pst=${f5%%,*}
        # v4: Samsung Android 10 ghi 8 ô, thêm 1 ô trước oomAdj → f5 = « oomAdj,procState,free,cached »
        case "$f5" in *,*,*,*) _adj=${f5%%,*}; _pst=${f5#*,}; _pst=${_pst%%,*} ;; esac

        # 1. Bỏ qua tiến trình phụ (tên có ':')
        case "$_proc" in *:*) continue ;; esac
        # 2. Bỏ qua gói hệ thống / của shop / HOME mặc định
        is_ignored "$_proc" && continue

        # Bỏ sự kiện cũ phát lại từ logcat -T 1 khi mới khởi động
        if [ "$TEST_MODE" != 1 ]; then
          _rnow=$(date +%s 2>/dev/null)
          case "$_rnow" in
            ''|*[!0-9]*) ;;
            *) [ $((_rnow - now)) -gt 60 ] && continue ;;
          esac
        fi

        # 3. Đang mở = oomAdj 0..100 (màn trên cùng / đang hiện; âm = tiến trình hệ thống, Android tự bật lại)
        #    v3: oomAdj 101..199 (tab cửa sổ nhỏ đang hiện, vis+1..+99) mà gói + user đã lên màn (SEEN) → cũng là đang mở
        #    Android cũ không ghi oomAdj → gói == RES_PKG và user == RES_USER
        #    Sập (am_crash) lúc đang mở ≤ 10 s trước → vẫn là đang mở
        #    v5: procState có ghi mà không phải 2 (TOP) / TOP_SLEEPING → tiến trình chạy ngầm (việc nền, nhận tin, app khác gọi) → không phải đang mở
        _fg=0
        _tab=0
        _on=1
        _job=0
        on_screen "$_pst" || _on=0
        seen_has "$_proc" "$_usr" && _tab=1
        _adja=${_adj#-}
        case "$_adja" in
          ''|*[!0-9]*)
            [ "$_proc" = "$RES_PKG" ] && [ "$_usr" = "$RES_USER" ] && _fg=1
            ;;
          *)
            if [ "$_on" = 0 ]; then
              [ "$_adj" -ge 0 ] && [ "$_adj" -le 199 ] && _job=1
            elif [ "$_adj" -ge 0 ] && [ "$_adj" -le 100 ]; then
              _fg=1
            elif [ "$_adj" -gt 100 ] && [ "$_adj" -le 199 ] && [ "$_tab" = 1 ]; then
              _fg=1
            fi
            ;;
        esac
        # v5: sập trong lúc chạy ngầm (_job) của app không phải app khách đang chọn → vẫn là chạy ngầm
        if [ "$_fg" = 0 ] && [ "$CRASH_FG" = 1 ] && [ "$_proc" = "$CRASH_PKG" ] && [ -n "$CRASH_T" ] &&
           { [ "$_job" = 0 ] || [ "$CRASH_TOP" = 1 ]; }; then
          if [ -z "$CRASH_USR" ] || [ "$CRASH_USR" = "$_usr" ]; then
            _dt=$((now - CRASH_T))
            [ "$_dt" -ge -1 ] && [ "$_dt" -le 10 ] && _fg=1
          fi
        fi
        if [ "$_fg" = 0 ]; then
          seen_del "$_proc" "$_usr"
          _nw="nen"
          kill_recent "$_proc" "$_usr" "$_dpid" "$now" && _nw="kill:$_kw"
          do_skip "$now" "$_proc" "$_usr" "$_nw"
          continue
        fi
        [ "$_proc" = "$RES_PKG" ] && [ "$_usr" = "$RES_USER" ] && _tab=1

        # 4. am_kill cùng gói + user vừa rồi -> khách / hệ thống chủ động đóng (v4: nhớ mọi app khi « Đóng tất cả »)
        if kill_recent "$_proc" "$_usr" "$_dpid" "$now"; then
          do_skip "$now" "$_proc" "$_usr" "kill:$_kw"
          continue
        fi

        # 5. finish app-request / finish-and-remove-task cùng gói trong <= 5 s -> app tự thoát
        if [ "$_proc" = "$FIN_PKG" ] && [ -n "$FIN_T" ]; then
          _dt=$((now - FIN_T))
          if [ "$_dt" -ge -1 ] && [ "$_dt" -le 5 ]; then
            do_skip "$now" "$_proc" "$_usr" "tu-thoat"
            continue
          fi
        fi

        # 5b. v4: game tự thoát ngay sau màn kiểm quyền của Google Play (bản không tải từ Play) → mở lại chỉ làm hộp báo hiện lại
        if [ -n "$LIC_PKG" ] && [ "$_proc" = "$LIC_PKG" ] && [ "$_usr" = "$LIC_USER" ]; then
          _dt=$((now - LIC_T))
          if [ "$_dt" -ge -1 ] && [ "$_dt" -le 600 ]; then
            seen_del "$_proc" "$_usr"
            do_skip "$now" "$_proc" "$_usr" "play"
            continue
          fi
        fi

        # 6. Đang tạm dừng hoặc đã tắt
        if [ -f "$PAUSEF" ]; then
          _pt=$(cat "$PAUSEF" 2>/dev/null)
          _pt=${_pt%%.*}
          case "$_pt" in
            ''|*[!0-9]*) ;;
            *)
              if [ $((now - _pt)) -lt 120 ]; then
                do_skip "$now" "$_proc" "$_usr" "pause"
                continue
              fi
              ;;
          esac
        fi
        if [ -f "$OFFF" ]; then
          do_skip "$now" "$_proc" "$_usr" "off"
          if [ "$TEST_MODE" = 1 ]; then continue; else exit 0; fi
        fi

        # 7. Chặn vòng lặp: tối đa 3 lần mở lại / 600 s cho mỗi gói + user (v3; dòng sổ cũ « lúc gói » = user 0)
        _cnt=0
        _last_r=0
        : > "$HISTF.tmp" 2>/dev/null
        if [ -f "$HISTF" ]; then
          while IFS=' ' read -r _ht _hp _hu; do
            case "$_ht" in ''|*[!0-9]*) continue ;; esac
            [ -z "$_hu" ] && _hu=0
            if [ $((now - _ht)) -le 600 ]; then
              printf '%s %s %s\n' "$_ht" "$_hp" "$_hu" >> "$HISTF.tmp"
              if [ "$_hp" = "$_proc" ] && [ "$_hu" = "$_usr" ]; then
                _cnt=$((_cnt + 1))
                [ "$_ht" -gt "$_last_r" ] && _last_r=$_ht
              fi
            fi
          done < "$HISTF"
          mv -f "$HISTF.tmp" "$HISTF" 2>/dev/null
        else
          rm -f "$HISTF.tmp" 2>/dev/null
        fi
        if [ "$_cnt" -ge 3 ]; then
          do_skip "$now" "$_proc" "$_usr" "lap"
          continue
        fi

        # 8. Lý do mở lại
        _why="chet-ngam"
        if [ "$_proc" = "$CRASH_PKG" ] && [ -n "$CRASH_T" ]; then
          _dt=$((now - CRASH_T))
          if [ "$_dt" -ge -1 ] && [ "$_dt" -le 10 ]; then
            _why="sap"
          fi
        fi

        if [ "$TEST_MODE" = 1 ]; then
          if is_running "$_proc" && { [ "$_tab" = 0 ] || has_win "$_proc" "$_usr"; }; then
            do_skip "$now" "$_proc" "$_usr" "da-chay"
            continue
          fi
          printf '%s %s %s\n' "$now" "$_proc" "$_usr" >> "$HISTF" 2>/dev/null
          log_ev "$now" "RELAUNCH" "$_proc" "$_usr" "$_why"
          printf 'RELAUNCH %s %s\n' "$_proc" "$_usr"
          continue
        fi

        # Chờ trước khi mở lại (10 s nếu vừa mở lại trong 60 s, ngược lại 2 s)
        if [ "$_last_r" -gt 0 ] && [ $((now - _last_r)) -le 60 ]; then
          sleep 10
        else
          sleep 2
        fi
        [ -f "$OFFF" ] && exit 0

        # v3: tab đang mở chỉ « đã chạy » khi CÒN CỬA SỔ của đúng gói + user (app nhân bản tự dựng lại tiến trình bằng dịch vụ nền)
        if is_running "$_proc" && { [ "$_tab" = 0 ] || has_win "$_proc" "$_usr"; }; then
          do_skip "$now" "$_proc" "$_usr" "da-chay"
          continue
        fi

        printf '%s %s %s\n' "$now" "$_proc" "$_usr" >> "$HISTF" 2>/dev/null
        start_pkg "$_proc" "$_usr"
        log_ev "$now" "RELAUNCH" "$_proc" "$_usr" "$_why"
        ;;
    esac
  done
}

if [ "$TEST_MODE" = 1 ]; then
  run_loop
  exit 0
fi

while [ ! -f "$OFFF" ]; do
  logcat -b events -v epoch -T 1 -s \
    am_proc_died am_crash am_kill \
    wm_finish_activity am_finish_activity \
    wm_set_resumed_activity am_set_resumed_activity 2>/dev/null | run_loop
  [ -f "$OFFF" ] && exit 0
  sleep 5
done
"""

_KEEP_BOOT_SH = """#!/system/bin/sh
# cbkeep boot launcher (CloudBlue)
while [ "$(getprop sys.boot_completed)" != "1" ]; do sleep 2; done
[ -f /data/local/tmp/.cbkeep_off ] && exit 0
[ -f /data/local/tmp/cbkeep.sh ] && setsid sh /data/local/tmp/cbkeep.sh </dev/null >/dev/null 2>&1 &
"""
INTEGRITY_PROPS_DEV = "/data/adb/post-fs-data.d/cb_integrity.sh"
INTEGRITY_LATE_DEV = "/data/adb/service.d/cb_integrity_late.sh"
PIF_MOD_DIR = "/data/adb/modules/playintegrityfix"
PIF_UPDATE_DIR = "/data/adb/modules_update/playintegrityfix"
ZA_MOD_DIR = "/data/adb/modules/zygisk-assistant"
ZA_UPDATE_DIR = "/data/adb/modules_update/zygisk-assistant"
TS_MOD_DIR = "/data/adb/modules/tricky_store"
TS_UPDATE_DIR = "/data/adb/modules_update/tricky_store"
TS_GH_API = "https://api.github.com/repos/5ec1cff/TrickyStore/releases/latest"
TS_GH_URLS = (
    "https://github.com/5ec1cff/TrickyStore/releases/latest/download/Tricky-Store-v1.2.1-173-release.zip",
)
MAGISK_APK_BAK = "/data/adb/cb_magisk_bak.apk"
PIF_GH_URLS = (
    "https://github.com/osm0sis/PlayIntegrityFork/releases/latest/download/PlayIntegrityFork-v19.zip",
    "https://github.com/osm0sis/PlayIntegrityFork/releases/download/v19/PlayIntegrityFork-v19.zip",
)
PIF_GH_API = "https://api.github.com/repos/osm0sis/PlayIntegrityFork/releases/latest"
ZA_GH_API = "https://api.github.com/repos/snake-4/Zygisk-Assistant/releases/latest"
ZA_GH_URLS = (
    "https://github.com/snake-4/Zygisk-Assistant/releases/download/v2.1.4/Zygisk-Assistant-v2.1.4-2e30322-release.zip",
)
MAGISK_GH_API = "https://api.github.com/repos/topjohnwu/Magisk/releases/latest"
MAGISK_GH_URLS = (
    "https://github.com/topjohnwu/Magisk/releases/download/v28.1/Magisk-v28.1.apk",
)
GUARD_PID = "/data/adb/cbguard.pid"
GUARD_WPID = "/data/adb/cbguard.wpid"   # tiến trình con canh tắt nguồn (resetprop -w)
GUARD_LPID = "/data/adb/cbguard.lpid"   # tiến trình con canh trang Cài đặt
GUARD_NB = "/data/adb/cbguard.nb"       # 21.12r9 · #52 #53: trạng thái tự học nguồn bo không pin (p boot ts n)
GUARD_ON = True            # cloudphoned đặt theo REAL_GUARD trong cloudphone.conf
PAGE_LOCK = True           # cloudphoned đặt theo REAL_PAGE_LOCK trong cloudphone.conf (0 = tắt)
PAGE_LOCK_MSG = "Mục này đã khoá để máy không bị mất kết nối. (Locked to keep this phone connected.)"
PERF_PCT = 85              # cloudphoned đặt theo REAL_PERF_PCT (50–100; 100 = không giới hạn)
NOBAT_PCT = 60             # cloudphoned đặt theo REAL_NOBAT_PCT (45–100) cho bo không pin
NOBAT_MIN = 45             # trần thấp nhất khi tự học hạ áp bo không pin
NOBAT_STEP = 5             # mỗi lần sụt áp SP* hạ 5% / sau 3 ngày ổn định hồi 5%
BAT_FULL = 1               # 26/12r1 · #71: cloudphoned / real_daemon đặt theo REAL_BAT_FULL — 0 tắt · 1 ghim pin 100% cho bo không pin · 2 ghim mọi máy thật
GUARD_BAT = "/data/adb/cbguard.bat"   # mốc « cbguard đang ghim pin » (để BAT=0 / gỡ cbguard biết mà trả lại số thật)
GUARD_AOS = "/data/adb/cbguard.aos"      # 01/01r1 · #151: « pid boot_id » của tiến trình adbd riêng khi đang tắt Gỡ lỗi USB
GUARD_AOE = "/data/adb/cbguard.aoenv"    # biến môi trường của adbd gốc (để adbd riêng có PATH của Magisk)
GUARD_AOH = "/data/adb/cbguard.aoh"      # 02/01r3 · #170/#171: cờ đang giấu dấu ADB còn lại trong bộ nhớ (đĩa vẫn giữ cổng 5555 + adb)
GUARD_RPID = "/data/adb/cbguard.rpid"    # 01/01r3 · #152: tiến trình con --ram (giữ RAM trống), chạy từng lượt rồi thoát
GUARD_LITE = "/data/adb/cb_lite_off"     # sổ gói hệ thống cbguard đã tắt, mỗi dòng « d:gói » (pm disable-user) hoặc « u:gói » (pm uninstall -k --user 0) — để bật lại đúng những gói đó
GUARD_RAMBOOT = "/data/adb/post-fs-data.d/cbram.sh"   # đặt ngưỡng app nền rỗng của Samsung (30 → 8) lúc khởi động
GUARD_RAMSW = "/data/adb/cbram.swp"                   # 01/01r4 · #161: tệp RAM ảo thêm
RAM_SWAP_GB = 4       # 01/01r4 · #161: số GB RAM ảo thêm mặc định (máy có sẵn 2 GB nén → 6 GB thật + 6 GB ảo)
RAM_ON = True            # real_daemon đặt theo REAL_RAM trong cloudphone.conf
RAM_LIST_VER = "3"       # đổi 4 danh sách dưới đây thì tăng số này (máy tự bật lại gói không còn trong danh sách)
# 74 gói app rác Samsung / nhà mạng chạy ngầm: tắt bằng pm disable-user (ghi sổ GUARD_LITE để bật lại được)
RAM_OFF_PKGS = (
    # Nhà mạng Hàn Quốc / tin tức cài sẵn
    "com.skt.skaf.OA00199800", "com.skt.skaf.OA00018282", "com.sktelecom.smartcard.SmartcardService",
    "com.kt.olleh.servicemenu", "de.axelspringer.yana.zeropage",
    # Đối tác Microsoft / Facebook cài sẵn
    "com.microsoft.appmanager", "com.facebook.appmanager", "com.facebook.services", "com.facebook.system",
    # Định vị & quét mạng chạy nền của Samsung
    "com.sec.location.nsflp2", "com.samsung.android.server.wifi.mobilewips.client",
    "com.samsung.android.beaconmanager", "com.samsung.android.ipsgeofence",
    "com.samsung.android.samsungpositioning", "com.samsung.android.networkdiagnostic", "com.sec.bcservice",
    # Màn hình cạnh (Edge)
    "com.samsung.android.app.cocktailbarservice", "com.samsung.android.app.appsedge",
    "com.samsung.android.app.clipboardedge", "com.samsung.android.app.taskedge",
    "com.samsung.android.app.sbrowseredge", "com.samsung.android.service.peoplestripe", "com.sec.android.app.quicktool",
    # Sức khoẻ số / nhận diện ảnh & câu chuyện thư viện
    "com.samsung.android.forest", "com.samsung.cmh", "com.samsung.faceservice",
    "com.samsung.storyservice", "com.samsung.ipservice", "com.samsung.mlp", "com.samsung.android.provider.filterprovider",
    # Thu thập dữ liệu / chẩn đoán / Knox phụ
    "com.samsung.android.dqagent", "com.samsung.android.bbc.bbcagent", "com.samsung.android.dsms",
    "com.samsung.android.sdm.config", "com.samsung.android.knox.analytics.uploader", "com.samsung.knox.securefolder",
    # DeX / kết nối máy tính & chia sẻ màn hình
    "com.sec.android.desktopmode.uiservice", "com.samsung.android.mdx", "com.samsung.android.mdx.kit",
    "com.samsung.android.mdx.quickboard", "com.samsung.android.mdecservice", "com.samsung.android.mcfserver",
    "com.samsung.android.smartmirroring",
    # Chia sẻ nhanh / thiết bị xung quanh
    "com.samsung.android.app.sharelive", "com.samsung.android.aware.service",
    "com.samsung.android.allshare.service.fileshare", "com.samsung.android.allshare.service.mediashare",
    "com.samsung.android.app.simplesharing",
    # Kho ứng dụng / giao diện / trình cài sẵn Samsung
    "com.sec.spp.push", "com.sec.android.widgetapp.samsungapps", "com.samsung.android.themestore",
    "com.samsung.android.app.omcagent", "com.samsung.android.easysetup", "com.samsung.android.svcagent",
    "com.samsung.android.kidsinstaller", "com.sec.android.preloadinstaller",
    # Dịch vụ cá nhân hoá / AOD / nhắc việc / Game Optimizing Service
    "com.samsung.android.rubin.app", "com.samsung.android.runa", "com.sec.android.daemonapp",
    "com.samsung.android.app.galaxyfinder", "com.samsung.android.app.reminder", "com.samsung.android.app.aodservice",
    "com.samsung.android.timezone.updater", "com.samsung.android.game.gos",
    # Cảm biến ANT+
    "com.dsi.ant.server", "com.dsi.ant.service.socket", "com.dsi.ant.plugins.antplus",
    # Tiện ích Google ít dùng trên máy thuê
    "com.google.android.as", "com.google.android.apps.restore", "com.google.android.partnersetup",
    "com.google.android.projection.gearhead", "com.google.android.apps.turbo", "com.google.android.feedback",
    # Quản lý thiết bị IMS nhà mạng
    "com.ims.dm",
)
# Nhóm tài khoản Samsung — chỉ tắt khi máy KHÔNG đăng nhập tài khoản Samsung
RAM_SS_PKGS = (
    "com.osp.app.signin", "com.samsung.android.mobileservice", "com.samsung.android.scloud",
    "com.samsung.android.fmm", "com.samsung.android.authfw", "com.samsung.android.rlc",
)
# Gói « persistent »: disable-user rồi vẫn tự chạy lúc khởi động → gỡ khỏi user 0, giữ dữ liệu, cài lại được
RAM_RM_PKGS = (
    "com.ktpns.pa", "com.kt.serviceagent", "com.skt.skaf.OA00412131",
    "com.sec.android.diagmonagent", "com.expway.embmsserver",
)
# VoLTE / VoWiFi — chỉ gỡ khi máy KHÔNG có SIM
RAM_IMS_PKGS = (
    "com.sec.imsservice", "com.sec.ims", "com.sec.imslogger",
    "com.sec.epdg", "com.sec.epdgtestapp", "com.sec.sve", "com.sec.unifiedwfc",
)
# Đã thử thật: tắt là hỏng (thiếu com.android.nfc thì trang NFC của Cài đặt văng) — không bao giờ được thêm vào 4 danh sách trên
RAM_MUST_KEEP = (
    # Trợ năng (khách bật auto-click ở đây), trang Pin, bảo vệ / nhiệt / TEE / chính sách hệ thống Samsung
    "com.samsung.accessibility", "com.samsung.android.lool", "com.samsung.android.kgclient", "com.sec.android.sdhms",
    "com.trustonic.teeservice", "com.samsung.android.sm.policy", "com.samsung.android.sm.provider",
    "com.samsung.android.da.daagent", "com.samsung.android.cidmanager", "com.sec.android.app.launcher",
    # Bàn phím, điện thoại, giao diện, âm thanh, chụp màn hình Samsung
    "com.samsung.android.honeyboard", "com.samsung.android.app.telephonyui", "com.samsung.android.themecenter",
    "com.sec.android.app.soundalive", "com.samsung.android.app.smartcapture",
    # Thành phần cốt lõi Android, Google Play & GMS
    "com.android.systemui", "com.android.settings", "com.android.phone", "com.android.bluetooth",
    "com.android.nfc", "com.android.se",
    "com.android.chrome", "com.android.vending", "com.google.android.gms", "com.google.android.gsf",
    # WebView, bộ cài APK, quyền, quản lý tệp, Magisk & CloudBlue Home
    "com.google.android.webview", "com.android.packageinstaller", "com.android.permissioncontroller",
    "com.google.android.packageinstaller", "com.google.android.permissioncontroller",
    "com.android.documentsui", "com.sec.android.app.myfiles", "com.topjohnwu.magisk", "vn.cloudblue.launcher",
)
BAT_PIN_CMD = ("dumpsys battery set ac 1; dumpsys battery set status 5; "
               "dumpsys battery set level 100; dumpsys battery set temp 300")

_GUARD_AO_SH = r"""# ===== 01.01r1 · #151: TAT THAT « Go loi USB » khi may co game cam ADB (adb_enabled=0, dich vu adbd cua Android dung),
# may chu van dieu khien qua 1 tien trinh adbd rieng o cong 5555 tren day LAN. Co su co la tra lai nhu cu. =====
AOM=__AOM__
AOP="__AOP__"
AOD=__AOD__
AOS=$R/data/adb/cbguard.aos
AOE=$R/data/adb/cbguard.aoenv
AOH=$R/data/adb/cbguard.aoh
PPF=$R/data/property/persistent_properties
rgs=; AO=0; AP=; AOG=; AOX=0; AOC=0; AOF=0; AOW=0; AOB=; AOR=0; AOK=0; AOQ=0; AOZ=0; AOHW=0; AOHX=0; AOL=240
ao_boot() { bi=; read bi < $R/proc/sys/kernel/random/boot_id 2>/dev/null; }
ad_ok() {
  case "$1" in ''|*[!0-9]*) return 1 ;; esac
  sa=; sb=; sc=
  read sa sb sc _z < "$R/proc/$1/stat" 2>/dev/null
  [ "$sb" = "(adbd)" ] || return 1
  case "$sc" in Z|X|x) return 1 ;; esac
  return 0
}
ao_rom() {   # 01.01r2: bo ROM MOD S9+ co dich vu init « cb_guard » (cb_rommod.sh guard) cu ~5 giay bat lai Go loi USB -> dang tat thi dung no, thoi tat thi cho chay lai. $1 = stop | start
  rgs=$(getprop init.svc.cb_guard)
  case "$1:$rgs" in
    stop:running|stop:restarting) lg "ROM MOD: tam dung dich vu cb_guard (no cu 5 giay bat lai Go loi USB)"; setprop ctl.stop cb_guard ;;
    start:stopped|start:stopping) lg "ROM MOD: cho dich vu cb_guard chay lai"; setprop ctl.start cb_guard ;;
    *) return 1 ;;
  esac
}
ao_oem() {   # cb_guard dang dung thi giu ho « Mo khoa OEM » (bat that qua dich vu cua Android, y nhu cb_guard): tat ma khoi dong lai la bo bi chan
  [ "$(getprop sys.oem_unlock_allowed)" = 0 ] || return 0
  lg "ROM MOD: « Mo khoa OEM » vua bi tat -> bat lai"
  pm set-user-restriction no_factory_reset 0 >/dev/null 2>&1
  pm set-user-restriction no_oem_unlock 0 >/dev/null 2>&1
  service call oem_lock 4 i32 1 >/dev/null 2>&1
}
ao_want() {
  AOG=
  case "$AOM" in 2) AOG=moi-may; return 0 ;; 1) ;; *) return 1 ;; esac
  for g in $AOP; do
    for d in "$R/data/data/$g" "$R"/data/user/*/"$g"; do [ -d "$d" ] && { AOG=$g; return 0; }; done
  done
  return 1
}
ao_idle() {
  for f in $R/proc/[0-9]*/stat; do
    sp=; read sa sb sc sp _z < "$f" 2>/dev/null
    [ "$sp" = "$1" ] && return 1
  done
  return 0
}
ao_conn() { grep -i ":15B3 [0-9A-F]*:[0-9A-F]* 01 " $R/proc/net/tcp $R/proc/net/tcp6 2>/dev/null | grep -qvi "0100007F:[0-9A-F]* 01 "; }
ao_listen() { grep -qi ":15B3 [0-9A-F]*:[0-9A-F]* 0A " $R/proc/net/tcp $R/proc/net/tcp6 2>/dev/null; }
ao_can() {
  [ -n "$AOB" ] || return 1
  [ -n "$CBG_ONCE" ] || [ $((n - AOB)) -ge 90 ] || return 1
  [ "$n" -ge "$AOX" ] || return 1
  case "$(getprop ro.build.version.sdk)" in 28|29) ;; *) lg "tat Go loi USB: chua ho tro ban Android nay -> bo qua"; AOM=0; return 1 ;; esac
  [ -x "$R/system/bin/adbd" ] || { lg "tat Go loi USB: khong thay adbd -> bo qua"; AOM=0; return 1; }
  [ "$(getprop persist.adb.tcp.port)" = 5555 ] || return 1
  [ -f "$R/dev/.cb_adbwd/bpid" ] && return 1
  eth_ip || return 1
  ao_conn || return 1
  return 0
}
ao_sys() {   # adbd cua he thong con chay khong (bo qua tien trinh rieng + con cua no) -> lv
  lv=
  for p in $(pidof adbd 2>/dev/null); do
    [ "$p" = "$AP" ] && continue
    sb=; sc=; sp=; read sa sb sc sp _z < "$R/proc/$p/stat" 2>/dev/null
    [ "$sb" = "(adbd)" ] || continue
    case "$sc" in Z|X|x) continue ;; esac
    [ -n "$AP" ] && [ "$sp" = "$AP" ] && continue
    lv="$lv $p"
  done
  [ -n "$lv" ]
}
ao_quiet() {
  i=0
  while [ $i -lt 30 ]; do
    ao_sys || return 0
    [ $i -eq 10 ] && stop adbd 2>/dev/null
    [ $i -eq 22 ] && kill -9 $lv 2>/dev/null
    sleep 0.2; i=$((i + 1))
  done
  return 1
}
ao_run() {
  rc="runcon u:r:adbd:s0"; [ "$1" = 1 ] || rc=
  if [ -s "$AOE" ]; then
    ( setsid env -i $(cat "$AOE") $rc "$R/system/bin/adbd" </dev/null >/dev/null 2>&1 & echo "$! $bi" > "$AOS" )
  else
    ( PATH=/sbin:/system/sbin:/product/bin:/apex/com.android.runtime/bin:/system/bin:/system/xbin:/odm/bin:/vendor/bin:/vendor/xbin:$PATH setsid $rc "$R/system/bin/adbd" </dev/null >/dev/null 2>&1 & echo "$! $bi" > "$AOS" )
  fi
}
ao_spawn() {
  if [ "$(getprop persist.adb.tcp.port)" != 5555 ]; then
    command -v resetprop >/dev/null 2>&1 && resetprop -n persist.adb.tcp.port 5555 2>/dev/null
    [ "$(getprop persist.adb.tcp.port)" = 5555 ] || setprop persist.adb.tcp.port 5555
  fi
  ao_boot
  for k in 1 0; do
    ao_run $k; i=0
    while [ $i -lt 25 ]; do
      AP=; read AP _z < "$AOS" 2>/dev/null
      if ad_ok "$AP" && ao_listen; then echo -1000 > "$R/proc/$AP/oom_score_adj" 2>/dev/null; return 0; fi
      [ $i -gt 5 ] && [ ! -d "$R/proc/$AP" ] && break
      sleep 0.2; i=$((i + 1))
    done
    [ -n "$AP" ] && kill -9 "$AP" 2>/dev/null
    AP=; rm -f "$AOS"
  done
  return 1
}
ao_disk() {
  grep -q 'persist.adb.tcp.port..5555' "$PPF" 2>/dev/null && grep -q 'persist.sys.usb.config..[a-z_,]*adb' "$PPF" 2>/dev/null
}
ao_keep_disk() {
  ao_disk && return 0
  setprop persist.adb.tcp.port 5555
  setprop persist.sys.usb.config mtp,adb
  ao_disk
}
ao_hide() {
  [ "$AOD" = 1 ] && [ "$AO" = 1 ] || return 0
  command -v resetprop >/dev/null 2>&1 || return 0
  hf=0; [ -f "$AOH" ] || hf=1
  if [ "$1" = du ] || [ ! -f "$AOH" ]; then
    if [ ! -f "$AOH" ] && [ "$n" -lt "$AOHX" ]; then return 1; fi
    if ! ao_keep_disk; then
      [ "$AOHW" = 1 ] || { AOHW=1; lg "chua giau duoc: cau hinh cong 5555 chua nam tren dia"; }
      AOHX=$((n + 1200))
      rm -f "$AOH"
      return 1
    fi
  fi
  if [ ! -f "$AOH" ]; then
    [ -n "$bi" ] || ao_boot
    echo "$bi" > "$AOH"
  fi
  [ -z "$(getprop persist.adb.tcp.port)" ] || resetprop -n persist.adb.tcp.port "" 2>/dev/null
  case "$(getprop persist.sys.usb.config)" in *adb*) resetprop -n persist.sys.usb.config mtp 2>/dev/null ;; esac
  if [ "$1" = du ]; then
    [ "$(settings get global development_settings_enabled 2>/dev/null)" = 0 ] || settings put global development_settings_enabled 0
  fi
  [ -z "$(getprop persist.adb.tcp.port)" ] || resetprop --delete persist.adb.tcp.port 2>/dev/null
  AOHW=0; AOHX=0
  [ "$hf" = 1 ] && lg "da xoa dau ADB con lai trong bo nho (dia giu nguyen de khoi dong lai van noi duoc)"
  return 0
}
ao_show() {
  [ -f "$AOH" ] || return 0
  rm -f "$AOH"
  setprop persist.adb.tcp.port 5555
  case "$(getprop persist.sys.usb.config)" in *adb*) ;; *) setprop persist.sys.usb.config mtp,adb ;; esac
}
ao_clean() {
  ao_rom stop; [ -n "$rgs" ] && ao_oem
  [ "$(settings get global adb_enabled 2>/dev/null)" = 0 ] || settings put global adb_enabled 0
  [ "$(settings get global adb_allowed_connection_time 2>/dev/null)" = 0 ] || settings put global adb_allowed_connection_time 0
  if [ "$AOD" = 1 ]; then
    if [ "$AO" = 1 ]; then ao_hide du; else ao_keep_disk; fi
  else
    case "$(getprop persist.sys.usb.config)" in *adb*) ;; *) setprop persist.sys.usb.config mtp,adb ;; esac
  fi
  ao_sys && { lg "dich vu adbd cua he thong tu bat lai -> dung"; stop adbd 2>/dev/null; }
  [ -z "$(getprop service.adb.tcp.port)" ] || setprop service.adb.tcp.port ""
}
ao_on() {
  lg "can tat Go loi USB ($AOG) -> tat that, dieu khien chay rieng qua mang day"
  for p in $(pidof adbd 2>/dev/null); do
    ad_ok "$p" || continue
    tr '\000' '\n' < "$R/proc/$p/environ" 2>/dev/null | grep -v -e '^ANDROID_SOCKET_' -e '^ASH_STANDALONE' > "$AOE.new"
    [ -s "$AOE.new" ] && mv -f "$AOE.new" "$AOE"
    break
  done
  ao_rom stop
  settings put global adb_allowed_connection_time 0
  [ "$(settings get global adb_wifi_enabled 2>/dev/null)" = 1 ] && settings put global adb_wifi_enabled 0
  settings put global adb_enabled 0
  ao_quiet; ao_clean
  if ao_spawn; then AO=1; AOC=$n; AOF=0; AOW=0; AOR=0; AOZ=0; lg "da tat Go loi USB; tien trinh dieu khien rieng $AP"; ao_hide du; return 0; fi
  ao_off "khong bat duoc tien trinh dieu khien rieng"; AOX=$((n + AOL)); AOL=$((AOL * 2)); [ $AOL -gt 3600 ] && AOL=3600
  return 1
}
ao_off() {
  lg "tra lai Go loi USB nhu cu ($1)"
  ao_show
  a=$AP; AO=0; AP=; AOK=0; AOQ=0; rm -f "$AOS"
  if ad_ok "$a"; then kill "$a" 2>/dev/null; sleep 0.5; ad_ok "$a" && kill -9 "$a" 2>/dev/null; fi
  if lan_up || [ -f "$LF" ]; then setprop service.adb.tcp.port 5555; fi
  [ "$(settings get global development_settings_enabled)" = "1" ] || settings put global development_settings_enabled 1
  settings put global adb_enabled 1
  ao_rom start
  i=0; while [ $i -lt 10 ]; do [ -n "$(pidof adbd 2>/dev/null)" ] && return 0; sleep 0.3; i=$((i + 1)); done
  start adbd 2>/dev/null
}
ao_init() {
  if [ -f "$AOS" ]; then
    ao_boot; pa=; pb=
    read pa pb _z < "$AOS" 2>/dev/null
    if [ "$pb" = "$bi" ] && ad_ok "$pa"; then AO=1; AP=$pa; AOC=0; AOF=1; return 0; fi
    rm -f "$AOS"
  fi
  ao_show
  ao_rom start
  return 0
}
ao_tick() {
  if [ $AO = 1 ]; then
    if [ $((n % 2)) -eq 0 ] && ! ad_ok "$AP"; then
      AOR=$((AOR + 1)); lg "tien trinh dieu khien rieng da dung -> bat lai (lan $AOR)"
      ao_quiet
      if [ $AOR -gt 5 ] || ! ao_spawn; then ao_off "tien trinh dieu khien rieng chet lien tuc"; AOX=$((n + 3600)); return; fi
      ao_hide
    fi
    [ $((n % 10)) -eq 0 ] || return
    if [ "$AOM" = 0 ]; then
      [ $n -ge 20 ] || [ -n "$CBG_ONCE" ] || return
      ao_off "da tat trong cau hinh"; return
    fi
    if [ "$AOD" = 1 ]; then
      ao_hide
    elif [ -f "$AOH" ]; then
      lg "tat che do giu sach dau ADB -> tra lai nhu cu"
      ao_show
      [ "$(settings get global development_settings_enabled 2>/dev/null)" = "1" ] || settings put global development_settings_enabled 1
    fi
    if ao_want; then AOZ=0
    else
      AOZ=$((AOZ + 1))
      if [ $AOZ -ge 360 ] && ao_idle "$AP"; then ao_off "khong con game can tat"; return; fi
    fi
    [ -n "$rgs" ] && ao_rom stop && ao_clean   # khung Android khoi dong lai thi init tu bat cb_guard len
    if lan_up; then AOW=0; else AOW=$((AOW + 1)); [ $AOW -ge 3 ] && { ao_off "mat mang day"; return; }; fi
    [ $((n % 60)) -eq 0 ] || return
    ao_clean
    if ao_conn; then AOC=$n; AOF=1; AOR=0; AOL=240
    elif [ $AOF = 0 ] && [ $((n - AOC)) -ge 240 ]; then ao_off "may chu khong noi lai duoc trong 2 phut"; AOX=$((n + 1200))
    elif [ $((n - AOC)) -ge 1200 ]; then ao_off "10 phut khong co may chu noi vao"; fi
    return
  fi
  [ $((n % 10)) -eq 0 ] || return
  [ "$AOM" = 0 ] && return
  [ -n "$AOB" ] || { [ "$(getprop sys.boot_completed)" = 1 ] && AOB=$n; }
  if ao_want; then AOK=$((AOK + 1)); else AOK=0; AOQ=0; return; fi
  [ $AOK -ge 3 ] || [ -n "$CBG_ONCE" ] || return
  ao_can || return
  for p in $(pidof adbd 2>/dev/null); do
    ad_ok "$p" && ! ao_idle "$p" && { AOQ=$((AOQ + 1)); [ $AOQ -lt 6 ] && return; break; }
  done
  AOQ=0; ao_on
}
"""

_GUARD_RAM_SH = r"""# ===== 01.01r3 · #152-#157: GIU RAM TRONG (S9 / S9+ Exynos, Android 10 - da do that) =====
# Chay rieng: sh cbguard.sh --ram (vong canh goi moi 2 phut, 10 phut dau sau khi chay thi moi 30 giay). Moi luot:
#  1) tat app rac Samsung / nha mang chay ngam (ghi so $RLF de bat lai duoc), go khoi user 0 nhung goi "persistent" tat roi van tu chay
#  2) dong app HE THONG nang (>= 8 MB) dang nam nen; luon chua lai du so app nen, vi Android doan "thieu RAM" theo SO app nen
#     (it hon CUR_TRIM_EMPTY_PROCESSES la no giet app lon moi khi co tin bao + bao game xa bo nho)
#  3) luc KHONG choi game nang: xa ho dem hinh (ION pool) + cho nhan nen phan RAM nguoi vao zram
# KHONG BAO GIO dong / tat app khach cai (pm list packages -3).
RAMM=__RAMM__
RKP="__RKP__"
RLV=__RLV__
RLO="__RLO__"
RLS="__RLS__"
RLU="__RLU__"
RLI="__RLI__"
RAO=__RAO__
RAB=__RAB__
RGN=0
RPF=$R/data/adb/cbguard.rpid
RLF=$R/data/adb/cb_lite_off
RVF=$R/data/adb/cbguard.rv
RCF=$R/data/adb/cbguard.rc
RSF=$R/data/adb/cbguard.rs
RQF=$R/data/adb/cbguard.sq
RBF=$R/data/adb/cbguard.rb
RTF=$R/data/adb/cbguard.rt
RWF=$R/data/adb/cbguard.sw
RPB=$R/data/adb/post-fs-data.d/cbram.sh
VMX=$R/proc/sys/vm/extra_free_kbytes
VMS=$R/proc/sys/vm/swappiness
VMC=$R/proc/sys/vm/page-cluster
ram_mem() {
  mF=0; mC=0; mA=0; mS=0; mB=0; mR=0
  while read -r k v _z; do
    case "$k" in MemFree:) mF=$((v / 1024)) ;; Cached:) mC=$((v / 1024)) ;; AnonPages:) mA=$((v / 1024)) ;; SwapFree:) mS=$((v / 1024)) ;; Buffers:) mB=$((v / 1024)) ;; SReclaimable:) mR=$((v / 1024)) ;; esac
  done < $R/proc/meminfo
  mT=$((mF + mC))
}
ram_idle() {
  # 0 = khong ai cham may tu 15 giay nay, hoac man dang tat
  pw=$(dumpsys power 2>/dev/null | grep -E 'mLastUserActivityTime=|mWakefulness=')
  case "$pw" in *mWakefulness=Dozing*|*mWakefulness=Asleep*) return 0 ;; esac
  ia=${pw#*mLastUserActivityTime=}; [ "$ia" != "$pw" ] || return 1
  ia=${ia#*\(}; ia=${ia%% ms ago*}
  case "$ia" in ''|*[!0-9]*) return 1 ;; esac
  [ "$ia" -ge 15000 ]
}
ram_vm_back() {
  # tra lai 2 so cua nhan (ghi trong $RQF truoc khi doi) - ke ca khi luot truoc bi dung giua chung
  [ -f $RQF ] || return 0
  e0=; s0=; read -r e0 s0 _z < $RQF
  [ "$e0" -ge 1000 ] 2>/dev/null && [ "$s0" -ge 10 ] 2>/dev/null && { echo "$e0" > $VMX; echo "$s0" > $VMS; }
  rm -f $RQF
}
ram_name() { c=$(tr '\0' ' ' < $1/cmdline 2>/dev/null); c=${c%% *}; }
ram_mine() { o=; [ -f $RPF ] && read -r o _z < $RPF; [ "$o" = "$$" ]; }
ram_lv() {
  # TE = so app nen rong toi thieu Android can de coi la du RAM; LV = muc thieu RAM Android dang tinh (0 = binh thuong); NE = so app CEM that, bo sandboxed/isolated/picked (-1 neu khong doc duoc)
  TE=15; LV=0; NE=-1
  ap=$(dumpsys activity processes 2>/dev/null | grep -E 'CUR_TRIM_EMPTY_PROCESSES|mLastMemoryLevel|/CEM ')
  case "$ap" in *CUR_TRIM_EMPTY_PROCESSES[:=]*) TE=${ap#*CUR_TRIM_EMPTY_PROCESSES[:=]}; TE=${TE%%[!0-9]*} ;; esac
  case "$ap" in *mLastMemoryLevel=*) LV=${ap#*mLastMemoryLevel=}; LV=${LV%%[!0-9]*} ;; esac
  [ -n "$TE" ] || TE=15; [ -n "$LV" ] || LV=0
  ne=0; hc=0
  while IFS= read -r ln; do
    case "$ln" in *"/CEM "*)
      hc=1
      case "$ln" in *:sandboxed_process*|*isolated*|*": picked "*) ;; *) ne=$((ne + 1)) ;; esac ;;
    esac
  done <<X
$ap
X
  [ $hc = 1 ] && NE=$ne
}
ram_on() {
  case "$1" in
    d:*) pm enable --user 0 ${1#d:} </dev/null >/dev/null 2>&1 ;;
    u:*) cmd package install-existing --user 0 ${1#u:} </dev/null >/dev/null 2>&1 ;;
    c:*) pm enable "${1#c:}" </dev/null >/dev/null 2>&1 ;;
  esac
}
ram_wall() {
  # hinh nen dong cua Samsung giu 1 tien trinh + 1 khung hinh + bo nho GPU (~50 MB) ma man chinh CloudBlue che het -> tat thanh phan do. Khach tu dat anh nen / dung man chinh khac thi khong dung
  case " $RKP " in *" com.android.systemui "*) return 0 ;; esac
  hm=$(cmd package resolve-activity --brief -c android.intent.category.HOME -a android.intent.action.MAIN 2>/dev/null </dev/null | tail -n 1)
  case "$hm" in vn.cloudblue.launcher/*) ;; *) return 0 ;; esac
  rw=$(dumpsys wallpaper 2>/dev/null | grep -m1 -o 'mWallpaperComponent=ComponentInfo{com.android.systemui/com.android.systemui.infinity[^}]*}')
  rw=${rw#*\{}; rw=${rw%\}}; [ -n "$rw" ] || return 0
  o=$(pm disable "$rw" </dev/null 2>&1); case "$o" in *"new state: disabled"*) ;; *) return 0 ;; esac
  case "$rec" in *" c:$rw "*) ;; *) echo "c:$rw" >> $RLF; rec="${rec}c:$rw " ;; esac
  RO=$((RO + 1))
}
ram_off() {
  # $1 = d (pm disable-user) | u (pm uninstall -k --user 0); $2 = goi. Da tat / khong co tren may thi bo qua
  case "$en" in *" package:$2 "*) ;; *) return 0 ;; esac
  case " $RKP " in *" $2 "*) return 0 ;; esac
  [ $k -lt $mx ] || { left=$((left + 1)); return 0; }
  [ -n "$CBG_ONCE" ] || ram_mine || exit 0
  k=$((k + 1))
  if [ "$1" = u ]; then
    o=$(pm uninstall -k --user 0 $2 </dev/null 2>&1); case "$o" in *Success*) ;; *) return 0 ;; esac
  else
    o=$(pm disable-user --user 0 $2 </dev/null 2>&1); case "$o" in *disabled-user*) ;; *) return 0 ;; esac
  fi
  case "$rec" in *" $1:$2 "*) ;; *) echo "$1:$2" >> $RLF; rec="$rec$1:$2 " ;; esac
  RO=$((RO + 1))
}
ram_lite() {
  RO=0
  key="$BID|$RLV|$RAMM|$RKP"; vv=
  [ -f $RVF ] && IFS= read -r vv < $RVF
  [ "$vv" = "$key" ] && return 0
  [ "$vv" = "$key|u" ] && [ "${TE:-15}" -gt 8 ] && return 0   # nhom go da xong, con cho lan khoi dong sau de tat nhom con lai
  lo=; ls=; lu=; li=
  if [ "$RAMM" = 1 ]; then
    lo=$RLO; ls=$RLS; lu=$RLU; li=$RLI
    # co SIM -> giu goi goi dien VoLTE
    case ",$(getprop gsm.sim.state)," in *,READY,*|*,LOADED,*|*,PIN_REQUIRED,*|*,PUK_REQUIRED,*|*,NETWORK_LOCKED,*) li= ;; esac
    # da dang nhap tai khoan Samsung -> giu nhom tai khoan Samsung
    [ -n "$ls" ] && dumpsys account 2>/dev/null | grep -qE 'Account \{name=.*, type=com\.osp\.app\.signin\}' && ls=
  fi
  # goi da tat ma nay khong con can tat (doi danh sach / chu shop dan giu / tat tinh nang) -> bat lai
  if [ -f $RLF ]; then
    wl=" $lo $ls $lu $li "; kf=
    for x in $(cat $RLF); do
      p=${x#?:}; h=0
      case "$x" in
        c:*)
          if [ "$RAMM" = 1 ]; then
            h=1
            case " $RKP " in *" com.android.systemui "*) h=0 ;; esac
          fi ;;
        d:*)
          case " $lo $ls " in *" $p "*) h=1 ;; esac
          case " $lu $li " in *" $p "*) h=0 ;; esac
          case " $RKP " in *" $p "*) h=0 ;; esac ;;
        *)
          case "$wl" in *" $p "*) h=1 ;; esac
          case " $RKP " in *" $p "*) h=0 ;; esac ;;
      esac
      if [ $h = 1 ]; then kf="$kf$x
"; else ram_on "$x"; RO=$((RO + 1)); fi
    done
    if [ -n "$kf" ]; then printf '%s' "$kf" > $RLF; else rm -f $RLF; fi
  fi
  if [ "$RAMM" != 1 ]; then rm -f $RPB; echo "$key" > $RVF; lg "giu RAM: TAT (bat lai $RO goi)"; return 0; fi
  en=" $(pm list packages -s -e 2>/dev/null </dev/null | tr '\n' ' ') "
  case "$en" in *" package:com.android.settings "*) ;; *) return 1 ;; esac
  rec=" "; [ -f $RLF ] && rec=" $(tr '\n' ' ' < $RLF) "
  k=0; left=0; mx=300; [ "$RBZ" = 1 ] && mx=3
  for x in $lu $li; do ram_off u $x; done
  ram_wall
  # app rac thuong: chi tat khi nguong app nen da ha (tu lan khoi dong sau khi co $RPB), khong thi so app nen xuong duoi nguong
  if [ "$TE" -le 8 ]; then
    for x in $lo $ls; do ram_off d $x; done
    [ $left = 0 ] && echo "$key" > $RVF
  elif [ $left = 0 ]; then echo "$key|u" > $RVF
  fi
  return 0
}
ram_boot() {
  # Samsung giu toi 30 app nen rong: ha con 8 tu lan khoi dong sau (doc 1 lan luc khoi dong). Khong doi so app co man hinh (24)
  v=$(getprop ro.cfg.dha_empty_max); case "$v" in ''|*[!0-9]*) return 0 ;; esac
  grep -q "^# cbram $RLV " $RPB 2>/dev/null && return 0
  mkdir -p ${RPB%/*} 2>/dev/null
  cat > $RPB.new <<Y
#!/system/bin/sh
# cbram $RLV (CloudBlue) - so app nen rong Android giu lai: 30 -> 8
command -v resetprop >/dev/null 2>&1 || exit 0
[ "\$(getprop ro.cfg.dha_empty_max)" -gt 8 ] 2>/dev/null || exit 0
resetprop -n ro.cfg.dha_empty_max 8 2>/dev/null
resetprop -n ro.cfg.dha_empty_init 8 2>/dev/null
Y
  chmod 755 $RPB.new && mv -f $RPB.new $RPB
}
ram_scan() {
  # RBZ=1: khach dang mo / vua dung app nang. can = app he thong nang dang nam nen, du so luot thi dong duoc
  RBZ=0; RBN=; RK=0; RBG=0; RT=0; can=
  sy=" $(pm list packages -s -U 2>/dev/null </dev/null | sed -n 's/.*uid:\([0-9]*\).*/\1/p' | sort -u | tr '\n' ' ') "
  case "$sy" in *" 1000 "*) ;; *) return 1 ;; esac
  ob=; old=; new=; fs=1
  [ -f $RCF ] && read -r ob old < $RCF
  if [ "$ob" = "$BID" ]; then fs=0; old=" $old "; else old=" "; fi
  ps0=$(stat -c '%u %n' $R/proc/[0-9]* 2>/dev/null)
  while read -r u d; do
    [ "$u" -ge 1000 ] 2>/dev/null && [ "$u" != 2000 ] || continue
    a=; { read -r a < $d/oom_score_adj; } 2>/dev/null
    [ "$a" -ge 0 ] 2>/dev/null || continue
    rs=0; sh=0; { read -r _a rs sh _z < $d/statm; } 2>/dev/null
    rs=$(((${rs:-0} - ${sh:-0}) / 256))
    [ "$a" -ge 900 ] && [ $rs -ge 200 ] && RBG=1
    if [ "$a" -lt 100 ]; then
      ram_name $d
      case "$c" in ''|vn.cloudblue.*) ;; *) RT=$((RT + rs)) ;; esac
    fi
    if [ "$a" -lt 900 ] && { [ $rs -ge 200 ] || { [ "$a" -lt 200 ] && [ $rs -ge 120 ]; }; }; then
      ram_name $d
      case "$c" in ''|vn.cloudblue.*|com.google.android.gms*|com.samsung.android.honeyboard*) ;; *) RBZ=1; RBN="$c(${rs}MB,$a)" ;; esac
    fi
    [ "$a" -ge 850 ] || continue
    RK=$((RK + 1))
    [ $rs -ge 8 ] || continue
    ram_name $d; lim=2; [ $fs = 1 ] && lim=1
    case "$c" in
      ''|vn.cloudblue.*|com.samsung.android.kgclient*|com.sec.android.app.launcher*) continue ;;
      com.android.chrome*) lim=8 ;;
      com.google.android.verifier*|com.google.android.safetycore*|com.google.android.contactkeys*) ;;
      *) case "$sy" in *" $((u % 100000)) "*) ;; *) continue ;; esac ;;
    esac
    p=${d##*/}; n=1
    case "$old" in *" $p:"*) n=${old#*" $p:"}; n=$((${n%% *} + 1)) ;; esac
    new="$new$p:$n "
    [ $n -ge $lim ] && can="$can$rs $p ${c#com.}
"
  done <<X
$ps0
X
  echo "$BID $new" > $RCF
  return 0
}
ram_kill() {
  RN=0; RL=
  [ "$LV" = 0 ] || return 0
  if [ "$NE" -ge 0 ]; then mx=$((NE - TE - 3)); else mx=$((RK - TE - 4)); fi
  [ $mx -gt 0 ] || return 0
  while read -r rs p c; do
    [ -n "$p" ] || continue
    [ $RN -lt $mx ] || break
    a=; { read -r a < $R/proc/$p/oom_score_adj; } 2>/dev/null
    [ "$a" -ge 850 ] 2>/dev/null || continue
    ${CBG_KILL:-kill} -9 $p 2>/dev/null && { RN=$((RN + 1)); RL="$RL $c($rs)"; }
  done <<X
$(echo "$can" | sort -rn)
X
}
ram_ao() {
  # RAM AO THEM (#161): tep trao doi $RAO GB dung SAU vung nen vnswap0 2 GB san co. zswap dung truoc moi vung trao doi nen trang van NEN trong RAM, chi trang khong nen duoc
  # moi xuong bo nho trong -> chua them app / tab nen ma gan nhu khong ghi flash. Bo nho trong con it thi khong tao / tra lai cho khach
  sz=0; us=0; vn=0
  [ -f $R/proc/swaps ] && while read -r sf _t ss su _p; do
    case "$sf" in */vnswap0) vn=1 ;; */cbram.swp) sz=$((ss / 1024)); us=$((su / 1024)) ;; esac
  done < $R/proc/swaps
  wm=0; [ "$RAMM" = 1 ] && wm=$((RAO * 1024))
  [ $sz -gt 0 ] || [ $wm -gt 0 ] || [ -f $RSW ] || return 0
  fr=; read -r _f _s _u fr _z <<X
$(df -k $R/data 2>/dev/null </dev/null | tail -n 1)
X
  case "$fr" in ''|*[!0-9]*) return 0 ;; esac
  fr=$((fr / 1024))
  if [ $sz -gt 0 ]; then
    [ $wm -gt 0 ] && [ $sz -ge $((wm - 16)) ] && [ $sz -le $((wm + 16)) ] && [ $fr -ge 2048 ] && return 0
    ram_mem; [ $us -lt $((mT - 900)) ] || return 0
    swapoff $RSW </dev/null >/dev/null 2>&1 || return 0
    rm -f $RSW; fr=$((fr + sz)); lg "RAM ao: tra lai $sz MB bo nho trong (con trong $fr MB)"
  fi
  [ $wm -gt 0 ] || { rm -f $RSW; return 0; }
  [ $vn = 1 ] || return 0
  wb=; [ -f $RWF ] && read -r wb _z < $RWF; [ "$wb" = "$BID" ] && return 0
  if [ -f $RSW ]; then
    if [ "$(stat -c %s $RSW 2>/dev/null)" = "$RAB" ]; then
      swapon $RSW </dev/null >/dev/null 2>&1 && return 0
      mkswap $RSW </dev/null >/dev/null 2>&1 && swapon $RSW </dev/null >/dev/null 2>&1 && return 0
    fi
    rm -f $RSW
  fi
  [ $fr -ge $((wm + 8192)) ] || return 0
  if fallocate -l $RAB $RSW </dev/null >/dev/null 2>&1 && chmod 600 $RSW && mkswap $RSW </dev/null >/dev/null 2>&1 && swapon $RSW </dev/null >/dev/null 2>&1; then
    lg "RAM ao: them $RAO GB sau vung nen san co"
  else
    rm -f $RSW; echo "$BID" > $RWF; lg "RAM ao: khong bat duoc -> bo qua toi lan khoi dong sau"
  fi
}
ram_pool() {
  for f in $R/sys/kernel/debug/ion/heaps/*_shrink; do [ -f $f ] && echo 0 > $f 2>/dev/null; done
  [ "$RI" = 1 ] || return 0
  ram_mem
  if [ $mB -ge 24 ] && [ -f $R/proc/partitions ]; then
    while read -r _a _b _c nm _z; do
      case "$nm" in sd*|dm-*) blockdev --flushbufs $R/dev/block/$nm </dev/null >/dev/null 2>&1 ;; esac
    done < $R/proc/partitions
    ram_mem
  fi
  [ $((mB + mR)) -ge 100 ] || return 0
  now=$(date +%s); tl=0; [ -f $RBF ] && read -r tl _z < $RBF; case "$tl" in ''|*[!0-9]*) tl=0 ;; esac
  [ $((now - tl)) -ge 21600 ] || [ "$tl" -gt "$now" ] || return 0
  echo "$now" > $RBF; echo 3 > $R/proc/sys/vm/drop_caches 2>/dev/null
}
ram_squeeze() {
  # nang extra_free_kbytes vai giay cho kswapd nen RAM rieng dang nguoi vao zram; swappiness 200 = chi nen RAM rieng, khong vut cache file
  [ -f $VMX ] && [ -f $VMS ] || return 0
  ram_mem; la=0; lb=; [ -f $RSF ] && read -r la lb _z < $RSF
  [ "$lb" = "$BID" ] || la=0; case "$la" in ''|*[!0-9]*) la=0 ;; esac
  # RI=1 (khong ai cham) va khong co app khach nang nam nen -> nen sau toi ~180 MB + nua phan app dang mo; con lai giu muc nhe cu
  lo=560; rst=120; tg=380
  if [ "$RI" = 1 ] && [ "$RBG" = 0 ]; then
    if [ "$RT" -ge 20 ]; then tg=$((180 + RT / 2)); [ $tg -gt 380 ] && tg=380; lo=$((tg + 80)); else lo=260; rst=60; tg=180; fi
  fi
  [ $mA -ge $lo ] && [ $mA -ge $((la + rst)) ] && [ $mC -ge 600 ] && [ $mS -ge 600 ] || return 0
  need=$((mA - tg)); [ $need -gt 900 ] && need=900; [ $need -gt $((mS - 300)) ] && need=$((mS - 300))
  e0=$(cat $VMX 2>/dev/null); s0=$(cat $VMS 2>/dev/null)   # /proc/sys phai doc bang cat: lenh read doc tung ky tu chi ra 1 chu so
  [ "$e0" -ge 1000 ] 2>/dev/null && [ "$s0" -ge 10 ] 2>/dev/null || return 0
  echo "$e0 $s0" > $RQF
  trap 'ram_vm_back; rm -f $RPF; exit 0' TERM INT HUP
  echo 200 > $VMS 2>/dev/null
  if [ "$(cat $VMS 2>/dev/null)" = 200 ]; then
    echo $(((mF + need) * 1024)) > $VMX 2>/dev/null
    i=0; while [ $i -lt 20 ]; do sleep 0.5; i=$((i + 1)); ram_mem; [ $mA -le $((tg + 20)) ] && break; done
  fi
  ram_vm_back; trap - TERM INT HUP
  sleep 1; ram_mem; echo "$mA $BID" > $RSF
}
ram_run() {
  export TMPDIR=$R/data/local/tmp
  [ "$(getprop ro.hardware):$(getprop ro.build.version.sdk)" = "samsungexynos9810:29" ] || return 0
  [ "$(getprop sys.boot_completed)" = 1 ] || return 0
  up=; read -r up _z < $R/proc/uptime; up=${up%%.*}; [ "${up:-0}" -ge 150 ] 2>/dev/null || return 0
  BID=$(cat $R/proc/sys/kernel/random/boot_id 2>/dev/null); [ -n "$BID" ] || BID=-
  ram_vm_back
  if [ "$RAMM" != 1 ]; then
    [ -f $VMC ] && [ "$(cat $VMC 2>/dev/null)" = 0 ] && echo 3 > $VMC 2>/dev/null
    ram_lite
    ram_ao
    return 0
  fi
  [ -f $VMC ] && [ "$(cat $VMC 2>/dev/null)" = 3 ] && echo 0 > $VMC 2>/dev/null
  ram_mem; t0=$mT; a0=$mA
  ram_boot; ram_lv
  RI=0; ram_idle && RI=1
  ram_scan || return 0
  ram_lite; RN=0; RL=
  [ $RO = 0 ] && ram_kill
  [ $((RN + RO)) -gt 0 ] && sleep 1
  ram_ao
  if [ $RBZ = 0 ]; then ram_pool; ram_squeeze; fi
  ram_mem
  now=$(date +%s); case "$now" in ''|*[!0-9]*) now=0 ;; esac
  rl=0; [ -f $RTF ] && read -r _a rl _z < $RTF; case "$rl" in ''|*[!0-9]*) rl=0 ;; esac
  lg_ok=0
  if [ $((RN + RO)) -gt 0 ]; then
    lg_ok=1
  elif [ $((mT - t0)) -ge 100 ] && { [ $((now - rl)) -ge 1800 ] || [ "$now" -lt "$rl" ]; }; then
    lg_ok=1
  fi
  if [ $lg_ok = 1 ]; then
    [ "$RI" = 1 ] && ch=khong || ch=co
    lg "RAM trong $t0 -> $mT MB (rieng $a0 -> $mA; app nen $RK/$NE, can > $TE, muc $LV; dang dung: ${RBN:-khong}; cham: $ch; app mo ${RT}MB); tat $RO goi, dong $RN:$RL"
    rl=$now
  fi
  echo "$mA $rl" > $RTF
}
if [ "$1" = "--ram" ]; then
  [ -n "$CBG_ONCE" ] || echo "$$ $(date +%s)" > $RPF
  ram_run
  rm -f $RPF
  exit 0
fi
ram_go() {
  [ -z "$CBG_ONCE" ] || return 0
  [ "$RAMM" = 1 ] || [ -f $RLF ] || [ -f $RSW ] || return 0
  rq=; rt=; [ -f $RPF ] && read -r rq rt _z < $RPF
  if [ -n "$rq" ] && grep -q cbguard /proc/$rq/cmdline 2>/dev/null; then
    case "$rt" in ''|*[!0-9]*) return 0 ;; esac
    [ $(($(date +%s) - rt)) -ge 900 ] || return 0
    kill -9 $rq 2>/dev/null; lg "giu RAM: luot truoc treo -> dung, chay lai"
  fi
  sh $0 --ram </dev/null >/dev/null 2>&1 &
}
ram_tick() {
  # moi 10 giay xem nhanh: RAM rieng phinh hon cuoi luot truoc >= 150 MB thi goi luot som, toi da 1 luot / phut
  [ "$RAMM" = 1 ] && [ $((n - RGN)) -ge 120 ] && [ -f $RTF ] || return 0
  rla=; read -r rla _z < $RTF; case "$rla" in ''|*[!0-9]*) return 0 ;; esac
  rma=0; while read -r rtk rtv _z; do [ "$rtk" = AnonPages: ] && { rma=$((rtv / 1024)); break; }; done < $R/proc/meminfo
  [ $rma -ge 330 ] && [ $rma -ge $((rla + 150)) ] || return 0
  RGN=$n; ram_go
}
"""

_GUARD_SH = """#!/system/bin/sh
# cbguard __VER__ (CloudBlue) - may that cho thue: TAT NGUON -> KHOI DONG LAI; giu Go loi USB + tu noi lai USB; CPU/GPU toi da __PCT__%
PCT=__PCT__
NBP=__NBP__
RB=__RB__
PG=__PG__
BAT=__BAT__
R=${CBG_ROOT:-}
PF=$R/data/adb/cbguard.pid
WF=$R/data/adb/cbguard.wpid
FF=$R/data/adb/cbguard.fifo
LG=$R/data/adb/cbguard.log
NF=$R/data/adb/cbguard.nb
LPF=$R/data/adb/cbguard.lpid
PQ=$R/data/adb/cbguard.pq
NK=$R/data/adb/cbguard.net
NRB=$R/data/adb/cbguard.netrb
BTF=$R/data/adb/cbguard.bat
RSW=$R/data/adb/cbram.swp
PGA='com.android.settings/.Settings$EthernetSettingsActivity com.android.settings/.Settings$UsbDetailsActivity'
E=$PCT
lg() { [ -f $LG ] && [ $(wc -c < $LG) -gt 65536 ] && : > $LG; echo "$(date '+%d/%m %H:%M:%S') $*" >> $LG; }
sd() {
  # may sap tat / khoi dong lai (ly do nao cung vay): tra tep RAM ao truoc de Android go /data cho sach
  [ -n "$1" ] && [ -f $RSW ] && swapoff $RSW </dev/null >/dev/null 2>&1 &
  case "$1" in
    0*thermal*|0*battery*) ;;
    0*) lg "khach TAT NGUON ($1) -> khoi dong lai"; setprop sys.powerctl "$RB"; return 1 ;;
  esac
  return 0
}
bad_page() {
  case "$1" in
    *[Ee]thernet*) return 0 ;;
    *.usb.*|*UsbDetails*|*UsbSettings*) return 0 ;;
    *[Dd]evelopment*) return 0 ;;
    *MasterClear*|*MainClear*|*FactoryReset*|*ResetNetwork*|*ResetSettings*|*ResetDashboard*|*.Reset*) return 0 ;;
  esac
  return 1
}
if [ "$1" = "--badpage" ]; then bad_page "$2"; exit $?; fi
if [ "$1" = "--pages" ]; then
  lc=; nt=0
  trap 'kill $lc 2>/dev/null; rm -f $PQ; exit 0' TERM INT
  msg=$(echo __PGMSG__ | base64 -d 2>/dev/null)
  # trang Cai dat da mo san tu truoc khi bat dau canh (truoc khi co khoa / luc cbguard dang cai lai) quay lai KHONG ghi dong nhat ky nao
  # -> dong 1 lan cho sach. Chi lam khi Cai dat dang co man hinh mo (luc may vua khoi dong thi khong co -> khong dung gi)
  if [ ! -f "$R/data/adb/cb_pages_off" ] && dumpsys activity activities 2>/dev/null | grep -q "Hist.*ActivityRecord{[^}]* com.android.settings/"; then
    cmd activity force-stop com.android.settings >/dev/null 2>&1 || am force-stop com.android.settings >/dev/null 2>&1
    lg "bat dau canh trang: Cai dat dang mo san -> dong 1 lan"
  fi
  while true; do
    rm -f $PQ; mkfifo $PQ 2>/dev/null || { [ -n "$CBG_ONCE" ] && exit 1; sleep 60; continue; }
    logcat -b main -v brief -T 1 -s SettingsActivity:D > $PQ 2>/dev/null &
    lc=$!
    while IFS= read -r ln; do
      case "$ln" in *"Switching to fragment "*) ;; *) continue ;; esac
      fr=${ln##*Switching to fragment }
      fr=${fr%%[!A-Za-z0-9_.$]*}
      if [ -z "$CBG_ONCE" ]; then
        o=; read o < $PF 2>/dev/null
        if [ -z "$o" ] || ! grep -q cbguard /proc/$o/cmdline 2>/dev/null || ! grep -q -e "--pages" "$0" 2>/dev/null; then kill $lc 2>/dev/null; rm -f $PQ; exit 0; fi
      fi
      [ -f "$R/data/adb/cb_pages_off" ] && continue
      bad_page "$fr" || continue
      cmd activity force-stop com.android.settings >/dev/null 2>&1 || am force-stop com.android.settings >/dev/null 2>&1
      lg "khach mo trang bi khoa ($fr) -> dong Cai dat"
      now=$(date +%s 2>/dev/null); case "$now" in ''|*[!0-9]*) now=0 ;; esac
      if [ $((now - nt)) -ge 30 ] || [ "$now" -lt "$nt" ]; then
        nt=$now
        # thong bao phai gui duoi quyen shell (uid 2000): gui bang root thi Android bo qua (khong co goi nao ten root) -> su -lp 2000, hong moi gui thang
        [ -n "$msg" ] && { su -lp 2000 -c "cmd notification post -S bigtext -t CloudBlue cbpage '$msg'" </dev/null || cmd notification post -S bigtext -t CloudBlue cbpage "$msg"; } >/dev/null 2>&1
      fi
    done < $PQ
    kill $lc 2>/dev/null; wait $lc 2>/dev/null; lc=
    [ -n "$CBG_ONCE" ] && { rm -f $PQ; exit 0; }
    sleep 5
  done
fi
__RAM_SH__
if [ "$1" = "--watch" ]; then
  # tien trinh canh tat nguon: resetprop -w cho sys.shutdown.requested doi (khong ton CPU khi cho)
  rp=
  trap 'kill $rp 2>/dev/null; exit 0' TERM INT
  fast=0
  while true; do
    s=$(getprop sys.shutdown.requested)
    sd "$s" || sleep 5
    t=$SECONDS
    resetprop -w sys.shutdown.requested "$s" >/dev/null 2>&1 &
    rp=$!; wait $rp; rp=
    if [ $((SECONDS - t)) -lt 1 ]; then fast=$((fast + 1)); else fast=0; fi
    [ $fast -gt 5 ] && sleep 1
  done
fi
if [ -z "$CBG_ONCE" ] && [ -f $PF ]; then
  o=$(cat $PF 2>/dev/null)
  if [ -n "$o" ] && [ "$o" != "$$" ] && grep -q cbguard /proc/$o/cmdline 2>/dev/null; then exit 0; fi
fi
echo $$ > $PF
ZF=0
if [ -z "$CBG_ONCE" ]; then
  [ -p $FF ] || { rm -f $FF; mkfifo $FF 2>/dev/null; }
  if [ -p $FF ]; then s0=$SECONDS; read -t 2 _z <> $FF; [ $((SECONDS - s0)) -ge 1 ] && ZF=1; fi
fi
zz() { if [ $ZF = 1 ]; then read -t $1 _z <> $FF; else sleep $1; fi; }
WATCH=0
start_watch() {
  command -v resetprop >/dev/null 2>&1 || return 1
  sh $0 --watch </dev/null >/dev/null 2>&1 &
  echo $! > $WF; WATCH=1
}
PAGES=0
start_pages() {
  [ "$PG" = 1 ] || return 1
  command -v logcat >/dev/null 2>&1 || return 1
  sh $0 --pages </dev/null >/dev/null 2>&1 &
  echo $! > $LPF; PAGES=1
}
best_le() { b=0; mn=0; for f in $2; do [ "$f" -gt 0 ] 2>/dev/null || continue; [ "$mn" -eq 0 ] || [ "$f" -lt "$mn" ] && mn=$f; [ "$f" -le "$1" ] 2>/dev/null && [ "$f" -gt "$b" ] && b=$f; done; [ "$b" -gt 0 ] || b=$mn; echo $b; }
eff_pct() {
  # 21.12r9 (#52 #53): bo trong Box khong co pin (battery/temp <= -100) -> tran NBP, tu hoc ha 5% khi sut ap SP* (toi thieu 45%), hoi 5% sau 3 ngay on dinh
  bt=
  read bt < $R/sys/class/power_supply/battery/temp 2>/dev/null
  # 21.12r10: co bo bao pin 30 do nhu that -> nhan them bang "khong co man hinh" (lcdtype=-1/0 trong /proc/cmdline)
  cl=; read cl < $R/proc/cmdline 2>/dev/null
  case " $cl " in
    *lcdtype=-*|*"lcdtype=0 "*|*"lcdtype=0x0 "*) ;;
    *) [ -n "$bt" ] && [ "$bt" -le -100 ] 2>/dev/null || { E=$PCT; return 0; } ;;
  esac
  bid=; rr=
  read bid < $R/proc/sys/kernel/random/boot_id 2>/dev/null
  read rr < $R/proc/reset_reason 2>/dev/null
  now=$(date +%s 2>/dev/null)
  case "$now" in ''|*[!0-9]*) now=0 ;; esac
  np=; ob=; ots=; sn=; ok=0; chg=0
  if [ -f "$NF" ]; then
    read np ob ots sn _z < "$NF" 2>/dev/null
    case "$np$ots$sn" in
      ''|*[!0-9]*) ;;
      *)
        if [ -n "$np" ] && [ -n "$ob" ] && [ -n "$ots" ] && [ -n "$sn" ] && [ "$np" -ge 45 ] 2>/dev/null && [ "$np" -le 100 ] 2>/dev/null; then
          ok=1
        fi ;;
    esac
  fi
  if [ "$ok" != 1 ]; then
    np=$NBP; ob=${bid:--}; ots=$now; sn=0; chg=1
  else
    if [ -n "$bid" ] && [ "$bid" != "$ob" ]; then
      ob=$bid; chg=1
      case "$rr" in
        SP*)
          np=$((np - 5))
          [ "$np" -lt 45 ] 2>/dev/null && np=45
          sn=$((sn + 1))
          ots=$now
          lg "bo khong pin SUT AP ($rr) -> tran CPU/GPU con ${np}%"
          ;;
      esac
    fi
    if [ "$now" -ge 1767225600 ] 2>/dev/null; then
      if [ "$ots" -lt 1767225600 ] 2>/dev/null || [ "$ots" -gt "$now" ] 2>/dev/null; then
        ots=$now; chg=1
      elif [ "$np" -lt "$NBP" ] 2>/dev/null && [ $((now - ots)) -ge 259200 ] 2>/dev/null; then
        np=$((np + 5))
        [ "$np" -gt "$NBP" ] 2>/dev/null && np=$NBP
        ots=$now; chg=1
        lg "bo khong pin on dinh 3 ngay -> hoi tran CPU/GPU len ${np}%"
      fi
    fi
    if [ "$np" -gt "$NBP" ] 2>/dev/null; then
      np=$NBP; chg=1
    fi
  fi
  if [ "$chg" = 1 ]; then
    echo "$np $ob $ots $sn" > "$NF.new" 2>/dev/null && mv -f "$NF.new" "$NF" 2>/dev/null
  fi
  E=$PCT
  [ "$np" -lt "$E" ] 2>/dev/null && E=$np
  return 0
}
GF=; GT=; CP=
cap() {
  eff_pct
  GF=; GT=; CP=
  for p in $R/sys/devices/system/cpu/cpufreq/policy*; do
    [ -f $p/cpuinfo_max_freq ] || continue
    mx=$(cat $p/cpuinfo_max_freq); lim=$((mx * E / 100))
    b=$(best_le $lim "$(cat $p/scaling_available_frequencies 2>/dev/null)")
    [ "$b" -gt 0 ] || b=$lim
    [ "$(cat $p/scaling_max_freq 2>/dev/null)" = "$b" ] || echo $b > $p/scaling_max_freq 2>/dev/null
    [ "$b" -gt 0 ] 2>/dev/null && [ "$b" -lt "$mx" ] 2>/dev/null && CP="$CP $p/scaling_max_freq=$b"
  done
  g=$R/sys/kernel/gpu
  gt=$g/gpu_available_frequencies; [ -f $gt ] || gt=$g/gpu_freq_table
  if [ -f $g/gpu_max_clock ] && [ -f $gt ]; then
    fs=$(cat $gt); mx=0
    for f in $fs; do [ "$f" -gt "$mx" ] 2>/dev/null && mx=$f; done
    b=$(best_le $((mx * E / 100)) "$fs")
    [ "$b" -gt 0 ] && [ "$(cat $g/gpu_max_clock)" != "$b" ] && echo $b > $g/gpu_max_clock 2>/dev/null
    [ "$b" -gt 0 ] && [ "$b" -lt "$mx" ] && { GF=$g/gpu_max_clock; GT=$b; }
  fi
  k=$R/sys/class/kgsl/kgsl-3d0/devfreq
  if [ -f $k/max_freq ] && [ -f $k/available_frequencies ]; then
    fs=$(cat $k/available_frequencies); mx=0
    for f in $fs; do [ "$f" -gt "$mx" ] 2>/dev/null && mx=$f; done
    b=$(best_le $((mx * E / 100)) "$fs")
    [ "$b" -gt 0 ] && [ "$(cat $k/max_freq)" != "$b" ] && echo $b > $k/max_freq 2>/dev/null
    [ -z "$GT" ] && [ "$b" -gt 0 ] && [ "$b" -lt "$mx" ] && { GF=$k/max_freq; GT=$b; }
  fi
  return 0
}
cold_cap() {
  # 19.12r5 (#390): bo trong Box khong co pin -> cam bien bao pin -20 do C -> dich vu nhiet Samsung tuong may dong bang,
  # bop CPU con 1170/1794 MHz -> dieu khien tre. Chi go khi nhiet do pin la SO GIA (<= -10 do) va CPU dang mat (< 75 do).
  cl=$R/sys/power/cpufreq_max_limit; bt=; cm=; ct=; cx=
  [ -f $cl ] && read bt < $R/sys/class/power_supply/battery/temp 2>/dev/null
  [ -n "$bt" ] && [ "$bt" -le -100 ] 2>/dev/null || return 0
  read cm < $cl 2>/dev/null; read cx _z < $R/sys/power/cpufreq_table 2>/dev/null
  [ "$cm" -gt 0 ] 2>/dev/null && [ "$cx" -gt "$cm" ] 2>/dev/null || return 0
  read ct < $R/sys/class/thermal/thermal_zone0/temp 2>/dev/null
  [ "$ct" -lt 75000 ] 2>/dev/null || return 0
  echo $cx > $cl 2>/dev/null
  [ -n "$CCL" ] || { CCL=1; lg "pin bao ${bt} (so gia, bo khong co pin) -> go ghim CPU $cm -> $cx"; }
}
CCL=
nobat() {
  # 26.12r1 (#71): cung quy tac voi eff_pct - "khong co man hinh" (lcdtype=-1/0) hoac cam bien pin <= -10 do (so gia)
  kt=; kc=
  read kc < $R/proc/cmdline 2>/dev/null
  case " $kc " in *lcdtype=-*|*"lcdtype=0 "*|*"lcdtype=0x0 "*) return 0 ;; esac
  read kt < $R/sys/class/power_supply/battery/temp 2>/dev/null
  [ -n "$kt" ] && [ "$kt" -le -100 ] 2>/dev/null
}
KBL=
keep_bat() {
  # 26.12r1 (#71): bo Box an dien thang, khong co pin -> Android tuong dang xa pin (AC false, % tut dan, canh bao pin yeu, 0% la tu tat may).
  # Ghim BatteryService: dang cam sac (ac 1) + day (status 5: khong hien thong bao "dang sac") + 100% + 30 do. Chi la so bao cho Android,
  # khong dung phan cung. Dat lai sau moi lan khoi dong (Android quen khi khoi dong lai). BAT=0 (hoac bo co pin khi BAT=1) -> tra so that.
  command -v dumpsys >/dev/null 2>&1 || return 0
  [ "$(getprop sys.boot_completed)" = 1 ] || return 0
  kw=0
  case "$BAT" in 2) kw=1 ;; 1) nobat && kw=1 ;; esac
  if [ "$kw" != 1 ]; then
    if [ -f "$BTF" ]; then
      dumpsys battery reset >/dev/null 2>&1
      rm -f "$BTF"; KBL=
      lg "pin: bo ghim, tra ve so that (BAT=$BAT)"
    fi
    return 0
  fi
  kv=$(dumpsys battery 2>/dev/null)
  case "$kv" in *"level: "*) ;; *) return 0 ;; esac
  kl=${kv#*level: }; kl=${kl%%[!0-9]*}
  ks=${kv#*status: }; ks=${ks%%[!0-9]*}
  case "$kv" in *"AC powered: true"*) ka=1 ;; *) ka=0 ;; esac
  if [ "$ka" = 1 ] && [ "$ks" = 5 ] && [ "$kl" = 100 ]; then
    [ -f "$BTF" ] || : > "$BTF"
    return 0
  fi
  dumpsys battery set ac 1 >/dev/null 2>&1
  dumpsys battery set status 5 >/dev/null 2>&1
  dumpsys battery set level 100 >/dev/null 2>&1
  dumpsys battery set temp 300 >/dev/null 2>&1
  : > "$BTF"
  if [ -z "$KBL" ]; then KBL=1; lg "bo khong pin: pin bao ${kl:-?}% -> ghim 100% (day, cam sac)"; fi
}
keep_adb() {
  [ "$AO" = 1 ] && return 0
  case "$(getprop sys.usb.config)" in *adb*) return 0 ;; esac
  [ "$(settings get global development_settings_enabled)" = "1" ] || settings put global development_settings_enabled 1
  [ "$(settings get global adb_enabled)" = "1" ] || { settings put global adb_enabled 1; lg "bat lai Go loi USB"; }
}
LF=$R/data/adb/cb_lan_adb
LT=$R/data/adb/cbguard.lan
lan_up() {
  for ni in eth0 usb0; do
    [ -d "$R/sys/class/net/$ni" ] || continue
    car=; ost=
    read car < "$R/sys/class/net/$ni/carrier" 2>/dev/null
    read ost < "$R/sys/class/net/$ni/operstate" 2>/dev/null
    case "$car:$ost" in 1:*|*:up|*:unknown) return 0 ;; esac
  done
  return 1
}
keep_lan_adb() {
  [ "$AO" = 1 ] && return 0
  # 14.12d: Box P30 OTG/LAN — co mang day eth0/usb0 hoac co /data/adb/cb_lan_adb -> giu mo cong ADB TCP (5555)
  lp=
  if [ -f "$LF" ]; then
    read lp < "$LF" 2>/dev/null
    case "$lp" in ''|*[!0-9]*) lp=5555 ;; esac
  elif lan_up; then
    lp=5555
  else
    return 0
  fi
  cur=$(getprop service.adb.tcp.port)
  [ "$cur" = "$lp" ] && return 0
  now=$(date +%s); tl=0
  [ -f "$LT" ] && read tl < "$LT" 2>/dev/null
  [ -z "$tl" ] && tl=0
  [ $((now - tl)) -ge 60 ] || [ -n "$CBG_ONCE" ] || return 0
  echo "$now" > "$LT"
  setprop service.adb.tcp.port "$lp"
  stop adbd 2>/dev/null; start adbd 2>/dev/null
  lg "Box P30 LAN: mo cong ADB TCP $lp"
}
UF=$R/data/adb/cbguard.usb
usb_fix() {
  # 06.12a: may chu sap / khoi dong lai -> cap co dien nhung dien thoai khong noi lai du lieu USB -> tu rut-cam cong USB bang phan mem
  # 14.12d: dang chay che do Box P30 OTG/LAN (co eth0/usb0 hoac co /data/adb/cb_lan_adb) -> KHONG reset USB (tranh ngat mang day OTG)
  if lan_up || [ -f "$LF" ]; then [ -f $UF ] && rm -f $UF; return 0; fi
  tp=$(getprop service.adb.tcp.port)
  case "$tp" in ''|-1|0) ;; *) [ -f $UF ] && rm -f $UF; return 0 ;; esac
  on=; st=; u=
  read on < $R/sys/class/power_supply/usb/online 2>/dev/null
  for u in $R/sys/class/udc/*; do [ -f $u/state ] && read st < $u/state 2>/dev/null; break; done
  [ -z "$st" ] && read st < $R/sys/class/android_usb/android0/state 2>/dev/null
  case "$on:$st" in
    1:configured|1:CONFIGURED|1:suspended|1:) [ -f $UF ] && rm -f $UF; return 0 ;;
    1:*) ;;
    *) [ -f $UF ] && rm -f $UF; return 0 ;;
  esac
  now=$(date +%s); tl=; k=0
  [ -f $UF ] && read tl k < $UF
  [ -n "$tl" ] || { echo "$now 0" > $UF; return 0; }
  k=${k:-0}; gap=60; [ $k -ge 4 ] && gap=600
  [ $((now - tl)) -ge $gap ] || return 0
  k=$((k + 1)); echo "$now $k" > $UF
  if [ -n "$u" ] && [ -f $u/soft_connect ]; then
    lg "co dien tu may chu nhung USB chua noi ($st) -> rut-cam lai cong USB (lan $k)"
    echo disconnect > $u/soft_connect 2>/dev/null; sleep 2; echo connect > $u/soft_connect 2>/dev/null
  else
    c=$(getprop persist.sys.usb.config); case "$c" in *adb*) ;; *) c=mtp,adb ;; esac
    lg "co dien tu may chu nhung USB chua noi ($st) -> bat lai cong USB $c (lan $k)"
    setprop sys.usb.config none; sleep 2; setprop sys.usb.config "$c"
  fi
}
lock_entries() {
  for c in $PGA; do
    if [ "$PG" = 1 ]; then pm disable "$c" >/dev/null 2>&1
    else pm default-state "$c" >/dev/null 2>&1 || pm enable "$c" >/dev/null 2>&1; fi
  done
}
eth_ip() { ip -4 addr show eth0 2>/dev/null | grep -q "inet "; }
oem_ok() {
  case "$(getprop ro.build.fingerprint)" in samsung/*|Samsung/*) ;; *) return 0 ;; esac
  op=$(getprop ro.frp.pst)
  [ -n "$op" ] && [ -e "$R$op" ] || return 1
  [ "$(tail -c 1 "$R$op" 2>/dev/null | od -An -tu1 | tr -d ' ')" = "1" ]
}
keep_net() {
  [ "$PG" = 1 ] || return 0
  if grep -q 'name="eth_disabled" value="1"' "$R/data/system/users/0/settings_system.xml" 2>/dev/null && [ "$(settings get system eth_disabled 2>/dev/null)" = "1" ]; then
    settings put system eth_disabled 0
    lg "khach TAT Ethernet (eth_disabled=1) -> bat lai"
    # lan dau: ghi moc roi cho 1 nhip. Nhip sau van thay 1 (dat lai khong an / khach tat tiep) -> KHONG lap vo han o day, di tiep cac buoc duoi
    [ -f "$NK" ] || { echo "1 0" > "$NK"; return 0; }
  fi
  [ -f "$NK" ] || return 0
  ns=; nc=
  read ns nc _z < "$NK" 2>/dev/null
  case "$ns$nc" in ''|*[!0-9]*) rm -f "$NK"; return 0 ;; esac
  if eth_ip; then rm -f "$NK"; lg "Ethernet da co mang lai"; return 0; fi
  nc=$((nc + 1))
  if [ "$ns" = 1 ]; then
    echo "2 $nc" > "$NK"
    lg "Ethernet chua len -> tat/bat lai cong eth0"
    ip link set eth0 down 2>/dev/null; sleep 1; ip link set eth0 up 2>/dev/null
    return 0
  fi
  if [ "$nc" -lt 3 ]; then echo "$ns $nc" > "$NK"; return 0; fi
  rm -f "$NK"
  [ -d "$R/sys/class/net/eth0" ] || { lg "Ethernet van chua len - khong con cong eth0, khong khoi dong lai"; return 0; }
  now=$(date +%s 2>/dev/null); case "$now" in ''|*[!0-9]*) now=0 ;; esac
  tl=0; [ -f "$NRB" ] && read tl < "$NRB" 2>/dev/null; case "$tl" in ''|*[!0-9]*) tl=0 ;; esac
  if [ "$tl" -gt 0 ] && [ $((now - tl)) -lt 21600 ]; then lg "Ethernet van chua len - da khoi dong lai trong 6 gio qua"; return 0; fi
  if ! oem_ok; then lg "Ethernet van chua len - KHONG khoi dong lai: Mo khoa OEM dang tat"; return 0; fi
  echo "$now" > "$NRB"
  lg "Ethernet van chua len -> khoi dong lai may"
  setprop sys.powerctl "$RB"
}
hide_root_apps() {
  # 14.12k: che dau hieu mo khoa bootloader/Knox/recovery/debug bang resetprop + tu them app/game khong cap root vao Magisk DenyList
  if command -v resetprop >/dev/null 2>&1; then
    [ "$(getprop ro.boot.verifiedbootstate)" = "green" ] || resetprop -n ro.boot.verifiedbootstate green 2>/dev/null
    [ "$(getprop vendor.boot.verifiedbootstate)" = "green" ] || resetprop -n vendor.boot.verifiedbootstate green 2>/dev/null
    [ "$(getprop ro.boot.veritymode)" = "enforcing" ] || resetprop -n ro.boot.veritymode enforcing 2>/dev/null
    [ "$(getprop ro.boot.veritymode.managed)" = "yes" ] || resetprop -n ro.boot.veritymode.managed yes 2>/dev/null
    [ "$(getprop ro.boot.vbmeta.device_state)" = "locked" ] || resetprop -n ro.boot.vbmeta.device_state locked 2>/dev/null
    [ "$(getprop vendor.boot.vbmeta.device_state)" = "locked" ] || resetprop -n vendor.boot.vbmeta.device_state locked 2>/dev/null
    [ "$(getprop ro.boot.flash.locked)" = "1" ] || resetprop -n ro.boot.flash.locked 1 2>/dev/null
    [ "$(getprop ro.secureboot.lockstate)" = "locked" ] || resetprop -n ro.secureboot.lockstate locked 2>/dev/null
    [ "$(getprop ro.boot.warranty_bit)" = "0" ] || resetprop -n ro.boot.warranty_bit 0 2>/dev/null
    [ "$(getprop ro.warranty_bit)" = "0" ] || resetprop -n ro.warranty_bit 0 2>/dev/null
    [ "$(getprop ro.vendor.boot.warranty_bit)" = "0" ] || resetprop -n ro.vendor.boot.warranty_bit 0 2>/dev/null
    [ "$(getprop ro.vendor.warranty_bit)" = "0" ] || resetprop -n ro.vendor.warranty_bit 0 2>/dev/null
    [ "$(getprop ro.is_ever_orange)" = "0" ] || resetprop -n ro.is_ever_orange 0 2>/dev/null
    [ "$(getprop ro.debuggable)" = "0" ] || resetprop -n ro.debuggable 0 2>/dev/null
    [ "$(getprop ro.force.debuggable)" = "0" ] || resetprop -n ro.force.debuggable 0 2>/dev/null
    [ "$(getprop ro.secure)" = "1" ] || resetprop -n ro.secure 1 2>/dev/null
    [ "$(getprop ro.adb.secure)" = "1" ] || resetprop -n ro.adb.secure 1 2>/dev/null
    [ "$(getprop ro.boot.selinux)" = "enforcing" ] || resetprop -n ro.boot.selinux enforcing 2>/dev/null
    [ "$(getprop ro.boot.mode)" = "recovery" ] && resetprop -n ro.boot.mode unknown 2>/dev/null
    [ "$(getprop ro.bootmode)" = "recovery" ] && resetprop -n ro.bootmode unknown 2>/dev/null
    [ "$(getprop vendor.boot.mode)" = "recovery" ] && resetprop -n vendor.boot.mode unknown 2>/dev/null
    case "$(getprop ro.build.tags)" in *test-keys*|*dev-keys*) resetprop -n ro.build.tags release-keys 2>/dev/null ;; esac
    case "$(getprop ro.build.type)" in userdebug|eng) resetprop -n ro.build.type user 2>/dev/null ;; esac
  fi
  command -v magisk >/dev/null 2>&1 || return 0
  [ -f "$R/data/adb/cb_no_autohide" ] && return 0
  magisk --denylist status >/dev/null 2>&1 || magisk --denylist enable >/dev/null 2>&1
  if { [ -d "$R/data/adb/modules/playintegrityfix" ] && [ ! -f "$R/data/adb/modules/playintegrityfix/disable" ]; } || [ -d "$R/data/adb/modules_update/playintegrityfix" ]; then
    magisk --denylist rm com.google.android.gms >/dev/null 2>&1
    magisk --denylist rm com.android.vending >/dev/null 2>&1
  else
    magisk --denylist add com.google.android.gms com.google.android.gms.unstable >/dev/null 2>&1
    magisk --denylist add com.android.vending >/dev/null 2>&1
  fi
  allow_u=$(magisk --sqlite "SELECT uid FROM policies WHERE policy=2 AND uid>=10000" 2>/dev/null | tr '\n' ' ')
  cur_dl=$(magisk --denylist ls 2>/dev/null)
  pm list packages -U -3 2>/dev/null | while IFS= read -r ln; do
    case "$ln" in package:*) ;; *) continue ;; esac
    pk=${ln#package:}; pk=${pk%% *}
    uid=${ln##*uid:}
    case "$pk" in ''|com.topjohnwu.magisk|vn.cloudblue.*|shop.blueroblox.*|com.google.android.gms|com.android.vending) continue ;; esac
    case " $allow_u " in *"uid=$uid "*|*" $uid "*) continue ;; esac
    case "$cur_dl" in *"$pk|"*) continue ;; esac
    magisk --denylist add "$pk" >/dev/null 2>&1
  done
}
keep_game_stab() {
  # 15.12a (#184): tat Phantom Process Killer & Cached Apps Freezer (Android 12+) de khong giet game/auto sau 5-15 phut
  [ "$(settings get global settings_enable_monitor_phantom_procs 2>/dev/null)" = "false" ] || settings put global settings_enable_monitor_phantom_procs false 2>/dev/null
  [ "$(settings get global cached_apps_freezer 2>/dev/null)" = "disabled" ] || settings put global cached_apps_freezer disabled 2>/dev/null
  device_config set_sync_disabled_for_tests persistent >/dev/null 2>&1 || true
  device_config put activity_manager max_phantom_processes 2147483647 >/dev/null 2>&1 || true
}
__AO_SH__
[ -z "$CBG_ONCE" ] && start_watch
[ -z "$CBG_ONCE" ] && start_pages
eff_pct
lg "chay ban __VER__ (PCT=$PCT NBP=$NBP E=$E RB=$RB PG=$PG BAT=$BAT canh=$WATCH trang=$PAGES ngu=$ZF tat-adb=$AOM)"
n=0
ao_init
while true; do
  ao_tick
  if [ "$WATCH" != 1 ]; then sd "$(getprop sys.shutdown.requested)" || { [ -n "$CBG_ONCE" ] || sleep 5; }; fi
  if [ $((n % 60)) -eq 0 ]; then
    cap; keep_adb; keep_lan_adb; usb_fix; keep_net
    keep_bat
    if [ "$WATCH" = 1 ]; then
      w=$(cat $WF 2>/dev/null)
      if [ -z "$w" ] || ! grep -q cbguard /proc/$w/cmdline 2>/dev/null; then lg "tien trinh canh tat nguon da dung -> chay lai"; start_watch; fi
    fi
    if [ "$PAGES" = 1 ]; then
      w=$(cat $LPF 2>/dev/null)
      if [ -z "$w" ] || ! grep -q cbguard /proc/$w/cmdline 2>/dev/null; then lg "tien trinh canh trang Cai dat da dung -> chay lai"; start_pages; fi
    fi
  fi
  [ $((n % 10)) -eq 0 ] && cold_cap
  if [ $((n % 600)) -eq 0 ]; then
    hide_root_apps; keep_game_stab
  fi
  # 01.01r3 (#152): giu RAM trong - tien trinh rieng (khong chan vong canh), 10 phut dau moi 30 giay roi moi 2 phut
  if [ $n -lt 1200 ]; then gi=60; else gi=240; fi
  if [ $((n % gi)) -eq 0 ]; then RGN=$n; ram_go; elif [ $((n % 20)) -eq 10 ]; then ram_tick; fi
  # GPU: dich vu epic cua Samsung nha khoa gpu_max_clock vai giay / lan -> dat lai ngay (read la lenh san cua shell, khong tao tien trinh)
  if [ -n "$GT" ]; then gv=; read gv < $GF 2>/dev/null; [ "$gv" = "$GT" ] || echo $GT > $GF 2>/dev/null; fi
  # CPU: giu tran scaling_max_freq moi 0,5 giay, khong nang len khi Samsung dang de thap hon (khong tao tien trinh con)
  for x in $CP; do cf=${x%%=*}; ct=${x#*=}; cv=; read cv < $cf 2>/dev/null; [ "$cv" -gt "$ct" ] 2>/dev/null && echo $ct > $cf 2>/dev/null; done
  [ $((n % 7200)) -eq 0 ] && lock_entries
  [ -n "$CBG_ONCE" ] && exit 0
  n=$((n + 1)); zz 0.5
done
"""


def game_stability_cmds(sdk: int = 0, rooted: bool = False) -> list:
    """15/12a · #184: Hàm thuần trả danh sách lệnh shell chống văng game trên điện thoại thật (Android 10–15 / Samsung Exynos Box P30):
    1) Tắt Android 12+ Phantom Process Killer (max_phantom_processes=32 giết game & overlay auto sau 5–15 phút bằng Signal 9).
    2) Tắt Cached Apps Freezer, Adaptive Battery, App Standby, Doze (deviceidle disable), always_finish_activities=0.
    3) Tắt Samsung GOS (com.samsung.android.game.gos) nếu có & whitelist Doze + RUN_ANY_IN_BACKGROUND cho toàn bộ app/game người dùng (`pm list packages -3`).
    Chạy an toàn cả máy chưa root lẫn máy đã root, KHÔNG đóng game đang mở."""
    try:
        s = int(sdk or 0)
    except (TypeError, ValueError):
        s = 0
    cmds = []
    # 1. Tắt Phantom Process Killer (Android 12+ / SDK >= 31, vô hại trên SDK thấp hơn) + Cached Apps Freezer + pin thích ứng
    c_sys = (
        "settings put global settings_enable_monitor_phantom_procs false 2>/dev/null; "
        "settings put global cached_apps_freezer disabled 2>/dev/null; "
        "settings put global adaptive_battery_management_enabled 0 2>/dev/null; "
        "settings put global app_standby_enabled 0 2>/dev/null; "
        "settings put global always_finish_activities 0 2>/dev/null; "
        "settings put global activity_starts_logging_enabled 0 2>/dev/null; "
        "settings put secure send_action_app_error 0 2>/dev/null; "
        "dumpsys deviceidle disable >/dev/null 2>&1 || cmd deviceidle disable >/dev/null 2>&1 || true; "
        "cmd deviceidle unforce >/dev/null 2>&1 || true; "
        "true"
    )
    cmds.append(c_sys)
    if s == 0 or s >= 30:
        cmds.append(
            "device_config set_sync_disabled_for_tests persistent >/dev/null 2>&1 || true; "
            "device_config put activity_manager max_phantom_processes 2147483647 >/dev/null 2>&1 || true; "
            "device_config put activity_manager max_cached_processes 64 >/dev/null 2>&1 || true; "
            "true"
        )
    # 2. Tắt Samsung GOS / Device Security bóp hiệu năng & giết game chạy nền (nếu cài)
    killers = " ".join(REAL_GAME_KILLERS)
    cmds.append(
        f"for p in {killers}; do "
        'pm path "$p" >/dev/null 2>&1 && pm disable-user --user 0 "$p" >/dev/null 2>&1; '
        "done; true"
    )
    # 3. Whitelist Doze + cấp RUN_ANY_IN_BACKGROUND cho mọi app/game người dùng (không bị LMK/SmartManager giết sau 5 phút)
    cmds.append(
        "for p in $(pm list packages -3 2>/dev/null | cut -d: -f2); do "
        '[ -n "$p" ] || continue; '
        'dumpsys deviceidle whitelist +"$p" >/dev/null 2>&1 || cmd deviceidle whitelist +"$p" >/dev/null 2>&1 || true; '
        'cmd appops set "$p" RUN_ANY_IN_BACKGROUND allow >/dev/null 2>&1 || true; '
        'cmd appops set "$p" RUN_IN_BACKGROUND allow >/dev/null 2>&1 || true; '
        "done; true"
    )
    if rooted:
        cmds.append(
            "su -c 'setprop persist.sys.fflag.override.settings_enable_monitor_phantom_procs false 2>/dev/null; "
            "setprop persist.sys.fflag.override.settings_enable_monitor_phantom_procs_enabled false 2>/dev/null; true'"
        )
    return cmds


def game_anticheat_hardening_cmds(sdk: int = 0, rooted: bool = False) -> list:
    """15/12d + 15/12f · #190: Hàm thuần trả danh sách lệnh shell làm sạch & chống game chặn trên điện thoại thật (an toàn cho cả máy chưa root lẫn đã root, KHÔNG ngắt ADB/LAN/game đang chạy):
    1) Dọn thư mục kích hoạt anti-cheat trên /sdcard (TWRP/Magisk/LSPosed/Frida/LuckyPatcher/GameGuardian...) và tệp rác /data/local/tmp (kể cả cb-su-*, scrcpy-server.jar, ws_scrcpy.pid, cb_orig_*.img).
    2) Tắt mock_location test provider & adb_wifi_enabled (flag wireless debugging hay bị anti-cheat bắt, không ảnh hưởng ADB tcpip 5555). Trên Android 10+ (SDK >= 29): trả install_non_market_apps=0 & package_verifier_enable=1 (app cài APK vẫn dùng appops REQUEST_INSTALL_PACKAGES).
    3) Trên máy đã root: che thêm thuộc tính ROM tuỳ biến (lineage/cm/crdroid/aospa/pixelos) & che sys.usb.state/config/init.svc.adbd bằng resetprop -n (chỉ đổi bộ nhớ, KHÔNG tắt adbd)."""
    try:
        s = int(sdk or 0)
    except (TypeError, ValueError):
        s = 0
    junk = " ".join(f"/sdcard/{j}" for j in ANTICHEAT_SDCARD_JUNK)
    sec_clean = (
        "settings put global install_non_market_apps 0 2>/dev/null; "
        "settings put secure install_non_market_apps 0 2>/dev/null; "
        "settings put global package_verifier_enable 1 2>/dev/null; "
        if (s == 0 or s >= 29) else ""
    )
    cmds = [
        f"rm -rf {junk} /data/local/tmp/cb-s[u]-* /data/local/tmp/ws_scrcpy.pid /data/local/tmp/scrcpy-server.jar /data/local/tmp/cb_orig_*.img /data/local/tmp/frida* /data/local/tmp/*xposed* /data/local/tmp/*magisk* 2>/dev/null; true",
        (
            "settings put global adb_wifi_enabled 0 2>/dev/null; "
            "settings put secure mock_location 0 2>/dev/null; "
            + sec_clean +
            "for P in gps network fused; do cmd location providers remove-test-provider $P >/dev/null 2>&1; done; "
            "appops set com.android.shell android:mock_location default >/dev/null 2>&1; "
            "true"
        ),
    ]
    if rooted:
        cmds.append(
            "su -c '"
            "if command -v resetprop >/dev/null 2>&1; then "
            "  resetprop -n sys.usb.state mtp 2>/dev/null; "
            "  resetprop -n sys.usb.config mtp 2>/dev/null; "
            "  resetprop -n persist.sys.usb.config mtp 2>/dev/null; "
            "  resetprop -n init.svc.adbd stopped 2>/dev/null; "
            "  for p in $(resetprop 2>/dev/null | grep -oE \"ro\\.(lineage|cm|crdroid|aospa|pixelos|evolution|omni|pa)\\.[A-Za-z0-9_.-]+\"); do "
            "    resetprop --delete \"$p\" 2>/dev/null; "
            "  done; "
            "fi; true'"
        )
    return cmds


def _bat_mode(bat_full=None) -> int:
    """26/12r1 · #71: chế độ ghim pin 0 / 1 / 2 (None = theo BAT_FULL; True = 1, False = 0)."""
    v = BAT_FULL if bat_full is None else bat_full
    if isinstance(v, bool):
        return 1 if v else 0
    try:
        return max(0, min(2, int(v)))
    except (TypeError, ValueError):
        return 1


_AO_PKG_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+")
_LITE_COMP_RE = re.compile(r"[A-Za-z][\w.]{2,118}/[\w.$]{3,200}", re.ASCII)


def adb_off_mode(v) -> int:
    """01/01r1 · #151: chế độ tắt Gỡ lỗi USB 0 / 1 / 2 (None / sai kiểu = 0; True = 1)."""
    if isinstance(v, bool):
        return 1 if v else 0
    if v is None:
        return 0
    try:
        return max(0, min(2, int(v)))
    except (TypeError, ValueError):
        return 0


def adb_sach_mode(v=1) -> int:
    """02/01r3 · #170/#171: tắt sạch sâu dấu ADB còn lại trong bộ nhớ 1 = bật, 0 = tắt (None / sai kiểu = 1; True = 1; False = 0; số > 0 = 1)."""
    if v is None:
        return 1
    if isinstance(v, bool):
        return 1 if v else 0
    if isinstance(v, float):
        return (1 if v > 0 else 0) if v == v else 1
    try:
        return 1 if int(v) > 0 else 0
    except (TypeError, ValueError):
        return 1


def adb_signs(v: str) -> list:
    """02/01r3 · #170/#171 · Hàm thuần: chuỗi đo AOV (9 cột phân cách bằng '|') → danh sách tên dấu ADB còn lộ, đúng thứ tự cột.
    Thiếu cột / sai kiểu → coi cột đó rỗng (không lộ)."""
    if not isinstance(v, str) or not v:
        return []
    cols = [c.strip() for c in v.split("|")]
    if len(cols) < 9:
        cols.extend([""] * (9 - len(cols)))
    out = []
    if cols[0] == "running":
        out.append("init.svc.adbd")
    if "adb" in cols[1]:
        out.append("sys.usb.config")
    if "adb" in cols[2]:
        out.append("sys.usb.state")
    if "adb" in cols[3]:
        out.append("persist.sys.usb.config")
    if cols[4] not in ("", "0", "-1"):
        out.append("service.adb.tcp.port")
    if cols[5] not in ("", "0", "-1"):
        out.append("persist.adb.tcp.port")
    if cols[6] == "1":
        out.append("adb_enabled")
    if cols[7] == "1":
        out.append("adb_wifi_enabled")
    if cols[8] == "1":
        out.append("development_settings_enabled")
    return out


def adb_off_pkgs(v) -> str:
    r"""01/01r1 · #151: danh sách tên gói (list / tuple / set hoặc chuỗi cách nhau bằng khoảng trắng, phẩy, chấm phẩy) → chuỗi 'a.b c.d':
    chỉ giữ tên gói Android hợp lệ (re.fullmatch [A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+, ≤ 120 ký tự), bỏ trùng, giữ thứ tự, tối đa 40 gói. Sai kiểu → ''."""
    if isinstance(v, str):
        items = re.split(r"[\s,;]+", v)
    elif isinstance(v, (list, tuple, set)):
        items = v
    else:
        return ""
    out = []
    seen = set()
    for it in items:
        if not isinstance(it, str):
            continue
        p = it.strip()
        if not p or len(p) > 120 or p in seen or not _AO_PKG_RE.fullmatch(p):
            continue
        seen.add(p)
        out.append(p)
        if len(out) >= 40:
            break
    return " ".join(out)


def ram_on_mode(v=None) -> int:
    """01/01r3 · #152: giữ RAM trống 1 = bật, 0 = tắt. None = theo RAM_ON; True/False; số > 0 = 1; sai kiểu = theo RAM_ON."""
    dflt = 1 if RAM_ON else 0
    if v is None:
        return dflt
    if isinstance(v, bool):
        return 1 if v else 0
    if isinstance(v, float):
        return (1 if v > 0 else 0) if v == v else dflt
    try:
        return 1 if int(v) > 0 else 0
    except (TypeError, ValueError):
        return dflt


def ram_swap_gb(v=None) -> int:
    """01/01r4 · #161: số GB RAM ảo thêm (0..8, 0 = tắt). None / NaN / sai kiểu = RAM_SWAP_GB; True = RAM_SWAP_GB; False = 0."""
    if v is None:
        return RAM_SWAP_GB
    if isinstance(v, bool):
        return RAM_SWAP_GB if v else 0
    try:
        if isinstance(v, float):
            if v != v or v == float("inf") or v == float("-inf"):
                return RAM_SWAP_GB
            n = int(v)
        elif isinstance(v, str):
            f = float(v.strip())
            if f != f or f == float("inf") or f == float("-inf"):
                return RAM_SWAP_GB
            n = int(f)
        else:
            n = int(v)
    except (TypeError, ValueError, OverflowError):
        return RAM_SWAP_GB
    return max(0, min(8, n))


def guard_script(perf_pct=PERF_PCT, model: str = "", nobat_pct=None, page_lock=None, bat_full=None,
                 adb_off=0, adb_pkgs=(), ram=None, ram_keep=(), ram_gb=None, adb_sach=1) -> str:
    """Hàm thuần: nội dung cbguard.sh. S10 (root qua recovery) khởi động lại vào recovery để giữ Magisk."""
    try:
        pct = int(perf_pct)
    except (TypeError, ValueError):
        pct = 85
    pct = max(50, min(100, pct))
    try:
        nbp = int(NOBAT_PCT if nobat_pct is None else nobat_pct)
    except (TypeError, ValueError):
        nbp = 60
    nbp = max(NOBAT_MIN, min(100, nbp))
    pg = 1 if (PAGE_LOCK if page_lock is None else bool(page_lock)) else 0
    pgmsg = base64.b64encode(PAGE_LOCK_MSG.encode("utf-8")).decode("ascii")
    rb = "reboot,recovery" if model_root_via_recovery(model) else "reboot,cbguard"
    aom = adb_off_mode(adb_off)
    aop = adb_off_pkgs(adb_pkgs) if aom == 1 else ""
    aod = adb_sach_mode(adb_sach)
    ramm = ram_on_mode(ram)
    rkp = adb_off_pkgs(ram_keep)
    rao = ram_swap_gb(ram_gb) if ramm == 1 else 0
    return (
        _GUARD_SH.replace("__RAM_SH__\n", _GUARD_RAM_SH)
        .replace("__AO_SH__\n", _GUARD_AO_SH)
        .replace("__RAMM__", str(ramm))
        .replace("__RKP__", rkp)
        .replace("__RLV__", str(RAM_LIST_VER))
        .replace("__RLO__", " ".join(RAM_OFF_PKGS))
        .replace("__RLS__", " ".join(RAM_SS_PKGS))
        .replace("__RLU__", " ".join(RAM_RM_PKGS))
        .replace("__RLI__", " ".join(RAM_IMS_PKGS))
        .replace("__RAO__", str(rao))
        .replace("__RAB__", str(rao * 1073741824))
        .replace("__AOM__", str(aom))
        .replace("__AOP__", aop)
        .replace("__AOD__", str(aod))
        .replace("__VER__", GUARD_VER)
        .replace("__PCT__", str(pct))
        .replace("__NBP__", str(nbp))
        .replace("__RB__", rb)
        .replace("__PG__", str(pg))
        .replace("__PGMSG__", pgmsg)
        .replace("__BAT__", str(_bat_mode(bat_full)))
    )


def battery_pin_plan(dump_out: str, nobat_hint: bool = False) -> dict:
    """26/12r1 · #71 · Hàm thuần: đọc `dumpsys battery` → có cần ghim pin 100 % không.
    {'level': int|None, 'nobat': bool, 'pinned': bool, 'cmd': str} — nobat = nhiệt độ pin ≤ -10 °C (số giả của bo không pin) hoặc nobat_hint;
    pinned = AC powered true + status 5 + level 100; cmd = BAT_PIN_CMD khi có mức pin, là bo không pin và chưa ghim (ngược lại '')."""
    s = dump_out if isinstance(dump_out, str) else ("" if dump_out is None else str(dump_out))
    s = s.replace("\r\n", "\n").replace("\r", "\n")

    def num(key):
        m = re.search(r"^[ \t]*" + key + r":[ \t]*(-?\d+)[ \t]*$", s, re.M)
        return int(m.group(1)) if m else None

    level, status, temp = num("level"), num("status"), num("temperature")
    ac = re.search(r"^[ \t]*AC powered:[ \t]*(true|false)[ \t]*$", s, re.M | re.I)
    pinned = bool(ac and ac.group(1).lower() == "true") and status == 5 and level == 100
    nobat = bool(nobat_hint) or (temp is not None and temp <= -100)
    cmd = BAT_PIN_CMD if (level is not None and nobat and not pinned) else ""
    return {"level": level, "nobat": nobat, "pinned": pinned, "cmd": cmd}


_INTEGRITY_PROPS_SH = r"""#!/system/bin/sh
# cb_integrity 15.12r1 (CloudBlue) - che thuoc tinh mo khoa bootloader / Knox / recovery / debug / vbmeta / test-keys + don ROM gia Box P30 Frankenstein o giai doan post-fs-data
command -v resetprop >/dev/null 2>&1 || exit 0
resetprop -n ro.boot.verifiedbootstate green 2>/dev/null
resetprop -n vendor.boot.verifiedbootstate green 2>/dev/null
resetprop -n ro.boot.veritymode enforcing 2>/dev/null
resetprop -n ro.boot.veritymode.managed yes 2>/dev/null
resetprop -n ro.boot.vbmeta.device_state locked 2>/dev/null
resetprop -n vendor.boot.vbmeta.device_state locked 2>/dev/null
resetprop -n ro.boot.vbmeta.hash_alg sha256 2>/dev/null
resetprop -n ro.boot.vbmeta.avb_version 1.0 2>/dev/null
resetprop -n ro.boot.vbmeta.invalidate_on_error yes 2>/dev/null
if [ -z "$(getprop ro.boot.vbmeta.digest)" ]; then
  resetprop -n ro.boot.vbmeta.digest 7a3f5c8e1d9b4a2f6e0c8d1a3b5e7f9c2d4a6b8e0f1c3d5e7a9b1c3d5e7f9a1b 2>/dev/null
fi
resetprop -n ro.boot.flash.locked 1 2>/dev/null
resetprop -n vendor.boot.flash.locked 1 2>/dev/null
resetprop -n ro.secureboot.lockstate locked 2>/dev/null
resetprop -n ro.boot.realmebootstate green 2>/dev/null
resetprop -n ro.boot.realme.lockstate 1 2>/dev/null
resetprop -n ro.boot.warranty_bit 0 2>/dev/null
resetprop -n ro.warranty_bit 0 2>/dev/null
resetprop -n ro.vendor.boot.warranty_bit 0 2>/dev/null
resetprop -n ro.vendor.warranty_bit 0 2>/dev/null
resetprop -n ro.boot.kg.bit 00 2>/dev/null
resetprop -n ro.boot.em.status 0x0 2>/dev/null
resetprop -n ro.is_ever_orange 0 2>/dev/null
resetprop -n ro.debuggable 0 2>/dev/null
resetprop -n ro.force.debuggable 0 2>/dev/null
resetprop -n ro.secure 1 2>/dev/null
resetprop -n ro.adb.secure 1 2>/dev/null
resetprop -n ro.boot.selinux enforcing 2>/dev/null
resetprop --delete ro.boot.verifiedbooterror 2>/dev/null
resetprop --delete ro.boot.verifyerrorpart 2>/dev/null
resetprop --delete ro.build.selinux 2>/dev/null
resetprop --delete ro.kernel.qemu 2>/dev/null
resetprop --delete ro.boot.qemu 2>/dev/null
resetprop --delete ro.hardware.virtual_device 2>/dev/null
resetprop --delete ro.boot.hardware.virtual_device 2>/dev/null
resetprop -n sys.usb.state mtp 2>/dev/null
resetprop -n sys.usb.config mtp 2>/dev/null
resetprop -n persist.sys.usb.config mtp 2>/dev/null
resetprop -n init.svc.adbd stopped 2>/dev/null
for p in $(resetprop 2>/dev/null | grep -oE 'ro\.(lineage|cm|crdroid|aospa|pixelos|pixelexperience|protonaosp|pchanger|evolution|omni|pa|spdbg|settingpatch)\.[A-Za-z0-9_.-]+'); do
  resetprop --delete "$p" 2>/dev/null
done
# 15/12r1 · #191/#192: Neu ROM Box P30 gia model/platform/bootloader/fingerprint Frankenstein (VD Armor/Ulefone/MTK tren Samsung Exynos 9810/9820), tra lai bo prop Samsung dong nhat de anti-cheat trong game khong bat lech phan cung
_PB=$(getprop ro.product.board 2>/dev/null)
_MD=$(getprop ro.product.model 2>/dev/null)
_PL=$(getprop ro.board.platform 2>/dev/null)
case "$_PB" in
  exynos9810*|star*|crown*|exynos9820*|beyond*)
    _NEED_UNSPOOF=0
    case "$_MD" in SM-*|Galaxy*) ;; *) _NEED_UNSPOOF=1 ;; esac
    case "$_PL" in MT*|mt*|qcom*) _NEED_UNSPOOF=1 ;; esac
    if [ "$_NEED_UNSPOOF" = "1" ]; then
      _DT=$(tr '\0' ' ' </proc/device-tree/model 2>/dev/null || tr '\0' ' ' </sys/firmware/devicetree/base/model 2>/dev/null)
      _SM="SM-G960F"; _DV="starlte"; _NM="starltexx"; _BL="G960FXXUHFVG4"; _PLAT="exynos9810"
      _FP="samsung/starltexx/starlte:10/QP1A.190711.020/G960FXXUHFVG4:user/release-keys"
      _DESC="starltexx-user 10 QP1A.190711.020 G960FXXUHFVG4 release-keys"
      case "$_DT$_PB" in
        *STAR2*|*star2*)
          _SM="SM-G965F"; _DV="star2lte"; _NM="star2ltexx"; _BL="G965FXXUHFVG4"
          _FP="samsung/star2ltexx/star2lte:10/QP1A.190711.020/G965FXXUHFVG4:user/release-keys"
          _DESC="star2ltexx-user 10 QP1A.190711.020 G965FXXUHFVG4 release-keys" ;;
        *CROWN*|*crown*)
          _SM="SM-N960F"; _DV="crownlte"; _NM="crownltexx"; _BL="N960FXXS9FVG2"
          _FP="samsung/crownltexx/crownlte:10/QP1A.190711.020/N960FXXS9FVG2:user/release-keys"
          _DESC="crownltexx-user 10 QP1A.190711.020 N960FXXS9FVG2 release-keys" ;;
        *BEYOND*|*beyond*|*exynos9820*)
          _SM="SM-G973F"; _DV="beyond1"; _NM="beyond1ltexx"; _BL="G973FXXSGHWC1"; _PLAT="exynos9820"
          _FP="samsung/beyond1ltexx/beyond1:12/SP1A.210812.016/G973FXXSGHWC1:user/release-keys"
          _DESC="beyond1ltexx-user 12 SP1A.210812.016 G973FXXSGHWC1 release-keys" ;;
      esac
      resetprop -n ro.product.brand samsung 2>/dev/null
      resetprop -n ro.product.manufacturer samsung 2>/dev/null
      resetprop -n ro.product.model "$_SM" 2>/dev/null
      resetprop -n ro.product.device "$_DV" 2>/dev/null
      resetprop -n ro.product.name "$_NM" 2>/dev/null
      resetprop -n ro.product.system.brand samsung 2>/dev/null
      resetprop -n ro.product.system.manufacturer samsung 2>/dev/null
      resetprop -n ro.product.system.model "$_SM" 2>/dev/null
      resetprop -n ro.product.system.device "$_DV" 2>/dev/null
      resetprop -n ro.product.vendor.brand samsung 2>/dev/null
      resetprop -n ro.product.vendor.manufacturer samsung 2>/dev/null
      resetprop -n ro.product.vendor.model "$_SM" 2>/dev/null
      resetprop -n ro.product.vendor.device "$_DV" 2>/dev/null
      resetprop -n ro.board.platform "$_PLAT" 2>/dev/null
      resetprop -n ro.hardware "$_PLAT" 2>/dev/null
      resetprop -n ro.boot.hardware "$_PLAT" 2>/dev/null
      resetprop -n ro.boot.bootloader "$_BL" 2>/dev/null
      resetprop -n ro.bootloader "$_BL" 2>/dev/null
      resetprop -n ro.build.fingerprint "$_FP" 2>/dev/null
      resetprop -n ro.system.build.fingerprint "$_FP" 2>/dev/null
      resetprop -n ro.vendor.build.fingerprint "$_FP" 2>/dev/null
      resetprop -n ro.bootimage.build.fingerprint "$_FP" 2>/dev/null
      resetprop -n ro.build.description "$_DESC" 2>/dev/null
    fi ;;
esac
rm -rf /data/local/tmp/cb-su-* /data/local/tmp/ws_scrcpy.pid /data/local/tmp/scrcpy-server.jar /sdcard/TWRP /sdcard/Magisk /sdcard/LSPosed /sdcard/Frida 2>/dev/null
[ "$(getprop ro.boot.mode)" = "recovery" ] && resetprop -n ro.boot.mode unknown 2>/dev/null
[ "$(getprop ro.bootmode)" = "recovery" ] && resetprop -n ro.bootmode unknown 2>/dev/null
[ "$(getprop vendor.boot.mode)" = "recovery" ] && resetprop -n vendor.boot.mode unknown 2>/dev/null
for p in $(resetprop 2>/dev/null | grep -oE 'ro\.[A-Za-z0-9_.-]*build\.tags'); do
  case "$(getprop "$p")" in *test-keys*|*dev-keys*) resetprop -n "$p" release-keys 2>/dev/null ;; esac
done
for p in $(resetprop 2>/dev/null | grep -oE 'ro\.[A-Za-z0-9_.-]*build\.type'); do
  case "$(getprop "$p")" in userdebug|eng) resetprop -n "$p" user 2>/dev/null ;; esac
done
for p in $(resetprop 2>/dev/null | grep -oE 'ro\.[A-Za-z0-9_.-]*build\.(fingerprint|description)'); do
  v="$(getprop "$p")"
  case "$v" in
    *test-keys*|*dev-keys*|*userdebug*|*:eng/*|*" eng "*)
      nv=$(printf '%s' "$v" | sed -e 's/test-keys/release-keys/g' -e 's/dev-keys/release-keys/g' -e 's/userdebug/user/g' -e 's/:eng\//:user\//g')
      [ -n "$nv" ] && [ "$nv" != "$v" ] && resetprop -n "$p" "$nv" 2>/dev/null
      ;;
  esac
done
case "$(getprop ro.build.tags)" in *test-keys*|*dev-keys*) resetprop -n ro.build.tags release-keys 2>/dev/null ;; esac
case "$(getprop ro.build.type)" in userdebug|eng) resetprop -n ro.build.type user 2>/dev/null ;; esac
if [ -f /sys/fs/selinux/enforce ] && [ "$(cat /sys/fs/selinux/enforce 2>/dev/null)" = "0" ]; then
  chmod 640 /sys/fs/selinux/enforce 2>/dev/null
  chmod 440 /sys/fs/selinux/policy 2>/dev/null
fi
resetprop --compact 2>/dev/null || true
exit 0
"""

_INTEGRITY_LATE_SH = r"""#!/system/bin/sh
# cb_integrity_late 14.12o (CloudBlue) - ap lai cac thuoc tinh bao mat sau sys.boot_completed=1 (tranh ROM Samsung/Box P30 ghi de lai)
{
  i=0
  while [ "$(getprop sys.boot_completed)" != "1" ] && [ $i -lt 90 ]; do
    sleep 1
    i=$((i + 1))
  done
  [ -x /data/adb/post-fs-data.d/cb_integrity.sh ] && sh /data/adb/post-fs-data.d/cb_integrity.sh
} &
exit 0
"""


def integrity_props_script() -> str:
    """14/12o · Hàm thuần: nội dung /data/adb/post-fs-data.d/cb_integrity.sh che bootloader/Knox/recovery/debug/vbmeta/fingerprint cho Play Integrity."""
    return _INTEGRITY_PROPS_SH


def integrity_late_script() -> str:
    """14/12o · Hàm thuần: nội dung /data/adb/service.d/cb_integrity_late.sh áp lại sau khi boot xong."""
    return _INTEGRITY_LATE_SH


def parse_pkg_processes(dumpsys_out: str, pkgs=()) -> dict:
    """14/12k · Hàm thuần: trích các tiến trình phụ (`pkg:sub`, ...) của từng gói từ `dumpsys package` để thêm đủ vào Magisk DenyList."""
    want = {str(p).strip() for p in (pkgs or ()) if _PKG_RE.match(str(p or "").strip())}
    res = {}
    if not want or not dumpsys_out:
        return res
    cur = ""
    for raw in dumpsys_out.splitlines():
        m_pkg = re.search(r"Package \[([A-Za-z][A-Za-z0-9_.]*)\]", raw)
        if m_pkg:
            cur = m_pkg.group(1) if m_pkg.group(1) in want else ""
            continue
        if not cur:
            continue
        m_pr = re.search(r"processName=([A-Za-z0-9_.:-]+)", raw)
        if m_pr:
            pr = m_pr.group(1).strip()
            if pr and pr != cur and re.match(r"^[A-Za-z][A-Za-z0-9_.:-]+$", pr):
                res.setdefault(cur, set()).add(pr)
    return {k: sorted(v) for k, v in res.items()}


def build_zygisk_denylist_cmds(hide_pkgs=(), unhide_pkgs=(), pif_installed: bool = True, hide_procs=None) -> list:
    """14/12k · Hàm thuần: dựng lệnh bật Zygisk + Enforce DenyList + thêm/gỡ app (và tiến trình phụ) trên Magisk.
    Theo tài liệu PlayIntegrityFork: khi PIFork đang cài, KHÔNG đưa com.google.android.gms & com.android.vending
    vào Enforce DenyList để hook Zygisk của PIFork nạp được vào com.google.android.gms.unstable."""
    cmds = [
        _magisk_sql_cmd("REPLACE INTO settings (key,value) VALUES('zygisk',1)"),
        _magisk_sql_cmd("REPLACE INTO settings (key,value) VALUES('denylist',1)"),
        "su -c 'magisk --denylist enable 2>/dev/null; true'",
    ]
    if pif_installed:
        cmds.append("su -c 'magisk --denylist rm com.google.android.gms 2>/dev/null; true'")
        cmds.append("su -c 'magisk --denylist rm com.android.vending 2>/dev/null; true'")
    else:
        cmds.append("su -c 'magisk --denylist add com.google.android.gms com.google.android.gms.unstable 2>/dev/null; true'")
        cmds.append("su -c 'magisk --denylist add com.android.vending 2>/dev/null; true'")
    skip = {
        "com.topjohnwu.magisk",
        LAUNCHER_PKG,
        "vn.cloudblue.realguard",
        GSFID_PKG,
        "vn.cloudblue.xoay",
        "com.google.android.gms",
        "com.android.vending",
    }
    for pk in sorted({str(x).strip() for x in (unhide_pkgs or ()) if _PKG_RE.match(str(x or "").strip())}):
        cmds.append(f"su -c 'magisk --denylist rm {pk} 2>/dev/null; true'")
    proc_map = hide_procs if isinstance(hide_procs, dict) else {}
    for pk in sorted({str(x).strip() for x in (hide_pkgs or ()) if _PKG_RE.match(str(x or "").strip()) and str(x).strip() not in skip}):
        cmds.append(f"su -c 'magisk --denylist add {pk} 2>/dev/null; true'")
        for pr in sorted({str(x).strip() for x in (proc_map.get(pk) or ()) if re.match(r"^[A-Za-z][A-Za-z0-9_.:-]+$", str(x or "").strip())}):
            if pr != pk:
                cmds.append(f"su -c 'magisk --denylist add {pk} {pr} 2>/dev/null; true'")
    return cmds


def parse_integrity_status(out: str) -> dict:
    """14/12k · Hàm thuần: đọc kết quả kiểm tra trạng thái ẩn root / Play Integrity trên máy thật (cả khi đã root lẫn chưa root)."""
    kv = {}
    for ln in (out or "").splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            kv[k.strip()] = v.strip()
    rooted = kv.get("ROOTED", "1") != "0"
    root_kind = kv.get("ROOT_KIND", "magisk" if rooted else "none")
    zygisk = kv.get("ZYGISK") == "1"
    denylist = kv.get("DENYLIST") == "1"
    pif_inst = kv.get("PIF") == "1"
    pif_stage = kv.get("PIF_STAGE") == "1"
    pif_ver = kv.get("PIF_VER", "")
    pif_fp = kv.get("PIF_FP") == "1"
    pif_sp = kv.get("PIF_SP", "")
    tricky = kv.get("TRICKY") == "1"
    za_inst = kv.get("ZA") == "1"
    za_stage = kv.get("ZA_STAGE") == "1"
    props_sh = kv.get("PROPS_SH") == "1"
    vb = kv.get("VB", "")
    wb = kv.get("WB", "")
    vbmeta = kv.get("VBMETA", "")
    flash_lock = kv.get("FLASH_LOCK", "")
    boot_mode = kv.get("BOOT_MODE", "")
    dbg = kv.get("DBG", "")
    tags = kv.get("TAGS", "")
    btype = kv.get("TYPE", "")
    magisk_app = kv.get("MAGISK_APP") == "1"
    root_apps = [x for x in (kv.get("ROOT_APPS") or "").split(",") if x]
    hw = kv.get("HW", "")
    pboard = kv.get("PBOARD", "")
    rhw = kv.get("RHW", "")
    mdl = kv.get("MODEL", "")
    bl = kv.get("BL", "") or kv.get("BBL", "")
    bbl = kv.get("BBL", "")
    fp = kv.get("FP", "")
    rel = kv.get("REL", "")
    sdk_s = kv.get("SDK", "")
    se = kv.get("SE", "")
    dev_opt = kv.get("DEV_OPT", "")
    adb_on = kv.get("ADB_ON", "")
    adb_wifi = kv.get("ADB_WIFI", "")
    mock_loc = kv.get("MOCK_LOC", "")
    acc_on = kv.get("ACC_ON", "")
    sd_trig = [x for x in (kv.get("SD_TRIG") or "").split(",") if x]
    em_mdl = kv.get("EM_MODEL", "")
    su_paths = [x for x in (kv.get("SU_PATHS") or "").split(",") if x]
    hw_id = parse_cmdline_hw(
        kv.get("CMDLINE", ""),
        {
            "ro.product.model": mdl,
            "ro.boot.em.model": em_mdl,
            "ro.board.platform": hw,
            "ro.product.board": pboard,
            "ro.hardware": rhw,
            "ro.boot.bootloader": kv.get("BL", ""),
            "ro.bootloader": bbl,
            "ro.build.fingerprint": fp,
            "ro.build.version.release": rel,
        },
    )
    spoofed_rom = bool(hw_id.get("spoofed_rom"))
    issues = []

    bl_leaks = []
    if vb and vb != "green":
        bl_leaks.append(f"verifiedbootstate={vb}")
    if wb and wb not in ("0", ""):
        bl_leaks.append(f"warranty_bit={wb}")
    if vbmeta and vbmeta != "locked":
        bl_leaks.append(f"vbmeta={vbmeta}")
    if flash_lock and flash_lock != "1":
        bl_leaks.append(f"flash.locked={flash_lock}")
    if boot_mode == "recovery":
        bl_leaks.append("boot.mode=recovery")
    if dbg == "1":
        bl_leaks.append("ro.debuggable=1")
    if tags and ("test-keys" in tags or "dev-keys" in tags):
        bl_leaks.append(f"build.tags={tags}")
    if btype and btype in ("userdebug", "eng"):
        bl_leaks.append(f"build.type={btype}")
    if fp and ("test-keys" in fp or "dev-keys" in fp or ":userdebug/" in fp or ":eng/" in fp):
        bl_leaks.append("fingerprint=test-keys/userdebug")
    if se and se.lower() == "permissive":
        bl_leaks.append("SELinux=Permissive")
    if sd_trig:
        bl_leaks.append(f"sdcard_anticheat={','.join(sd_trig[:4])}")
    if adb_wifi == "1":
        bl_leaks.append("adb_wifi_enabled=1")
    if mock_loc == "1":
        bl_leaks.append("mock_location=1")

    clean_stock = False
    unreadable = not (mdl or vb or tags or btype or hw or pboard)
    if not rooted:
        if magisk_app or su_paths:
            hint_rec = " (Galaxy S10 cần khởi động qua Recovery để nạp Magisk)" if model_root_via_recovery(mdl, hw) else ""
            issues.append(
                f"Phát hiện Magisk/su ({','.join(root_apps or su_paths or ['magisk'])}) nhưng ADB chưa có quyền root{hint_rec} — không thể chạy ẩn root"
            )
        if spoofed_rom:
            sr_txt = "; ".join(hw_id.get("spoof_reasons") or ())
            issues.append(
                f"ROM Box P30 tuỳ biến ({sr_txt}) chưa có Magisk + PlayIntegrityFork — game kiểm tra Play Integrity (vd Realm of Legends) sẽ báo 'This device could not be verified'; cần cài Root Magisk rồi chạy 🛡 Ẩn root"
            )
        if bl_leaks:
            issues.append(
                f"Máy chưa có root Magisk nhưng đang lộ dấu hiệu bootloader mở / ROM tuỳ biến ({', '.join(bl_leaks)}) — game sẽ chặn 'unverified / rooted'; cần nạp Magisk trước rồi chạy 🛡 Ẩn root"
            )
        elif unreadable:
            issues.append("Chưa đọc được thông số máy qua ADB (máy vừa khởi động lại / bận) — thử chạy lại")
        elif not magisk_app and not su_paths and not spoofed_rom:
            clean_stock = True
    else:
        if not zygisk:
            issues.append("Magisk chưa bật Zygisk (cần bật để chạy PlayIntegrityFork & ẩn root)")
        if not denylist:
            issues.append("Magisk chưa bật Enforce DenyList (app/game vẫn thấy mount root)")
        if not pif_inst and not pif_stage:
            issues.append("Chưa cài module PlayIntegrityFork (Play Integrity không đạt DEVICE)")
        elif pif_stage and not pif_inst:
            issues.append("PlayIntegrityFork vừa cài vào modules_update — cần khởi động lại máy 1 lần để có hiệu lực")
        elif not pif_fp:
            issues.append("PlayIntegrityFork chưa có custom.pif.prop / custom.pif.json (cần cập nhật vân tay Play Integrity)")
        elif pif_sp == "0" and not tricky:
            issues.append("custom.pif.prop đang đặt spoofProvider=0 khi không có TrickyStore (Play Integrity sẽ rớt DEVICE)")
        if not props_sh or bl_leaks:
            detail = ", ".join(bl_leaks) if bl_leaks else f"verifiedbootstate={vb or '?'}, warranty_bit={wb or '?'}"
            issues.append(f"Thuộc tính bootloader/Knox đang lộ ({detail})")
        if magisk_app:
            issues.append("App Magisk (com.topjohnwu.magisk) vẫn còn lộ trong danh sách gói — game quét PackageManager sẽ phát hiện root")
    return {
        "rooted": rooted,
        "root_kind": root_kind,
        "clean_stock": clean_stock,
        "spoofed_rom": spoofed_rom,
        "spoof_reasons": hw_id.get("spoof_reasons") or [],
        "real_hw_model": hw_id.get("real_model") or "",
        "chip_family": hw_id.get("chip_family") or "",
        "zygisk": zygisk,
        "denylist": denylist,
        "pif_installed": pif_inst,
        "pif_staged": pif_stage,
        "pif_ver": pif_ver,
        "pif_fp": pif_fp,
        "pif_spoof_provider": pif_sp,
        "tricky_store": tricky,
        "zygisk_assistant": za_inst,
        "zygisk_assistant_staged": za_stage,
        "props_script": props_sh,
        "magisk_app_visible": magisk_app,
        "root_apps": root_apps,
        "verified_boot": vb,
        "warranty_bit": wb,
        "vbmeta_state": vbmeta,
        "flash_locked": flash_lock,
        "boot_mode": boot_mode,
        "debuggable": dbg,
        "build_tags": tags,
        "build_type": btype,
        "bootloader": bl,
        "fingerprint": fp,
        "hardware": hw_id.get("board") or hw,
        "platform": hw,
        "product_board": pboard,
        "model": mdl,
        "selinux": se,
        "dev_opt": dev_opt,
        "adb_enabled": adb_on,
        "adb_wifi": adb_wifi,
        "mock_location": mock_loc,
        "accessibility_on": acc_on,
        "sd_triggers": sd_trig,
        "sdk": sdk_s,
        "release": rel,
        "su_paths": su_paths,
        "leaks": bl_leaks,
        "ok": len(issues) == 0,
        "issues": issues,
    }


def parse_deep_diag(out: str) -> dict:
    """15/12d · #190: Phân tích kết quả chẩn đoán sâu ROM / anti-cheat / tài khoản / gói cài trên điện thoại thật."""
    sections = {}
    cur = "header"
    buf = []
    for raw in (out or "").splitlines():
        m = re.match(r"^===([A-Z0-9_]+)===$", raw.strip())
        if m:
            sections[cur] = "\n".join(buf).strip()
            cur = m.group(1).lower()
            buf = []
        else:
            buf.append(raw)
    sections[cur] = "\n".join(buf).strip()
    props = {}
    for ln in (sections.get("props") or "").splitlines():
        m = re.match(r"^\[([^\]]+)\]:\s*\[(.*)\]$", ln.strip())
        if m:
            props[m.group(1)] = m.group(2)
        elif "=" in ln:
            k, v = ln.split("=", 1)
            props[k.strip()] = v.strip()
    accs = parse_account_list(sections.get("accounts") or "")
    pkgs3 = parse_pkgs(sections.get("pkgs3") or "")
    suspicious_pkgs = parse_pkgs(sections.get("sus_pkgs") or "")
    hw = parse_cmdline_hw(sections.get("cmdline") or "", props)

    # 17/12r1 · C5: Phân tích "khả năng root" và "cơ chế đổi model của ROM box" (CHỈ ĐỌC)
    rc_raw = sections.get("root_cap") or ""
    rc_kv = {}
    for ln in rc_raw.splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            rc_kv[k.strip()] = v.strip()
    su_path = rc_kv.get("su_path") or ""
    su_id = rc_kv.get("su_id") or ""
    has_su = bool(su_path) or ("uid=0" in su_id)
    bl_locked = props.get("ro.boot.flash.locked") or rc_kv.get("flash_locked") or ""
    vb_state = props.get("ro.boot.verifiedbootstate") or ""
    vbmeta_state = props.get("ro.boot.vbmeta.device_state") or ""
    oem_allow = props.get("sys.oem_unlock_allowed") or ""
    adb_root_prop = props.get("service.adb.root") or ""
    debuggable = props.get("ro.debuggable") or ""
    root_cap = {
        "adb_root": rc_kv.get("adb_root") or ("uid=0" if "uid=0" in (sections.get("id") or "") else ("prop=1" if adb_root_prop == "1" else "no")),
        "has_su": has_su,
        "su_path": su_path,
        "su_ver": rc_kv.get("su_ver") or "",
        "bootloader_locked": bl_locked,
        "vbmeta_device_state": vbmeta_state,
        "verified_boot": vb_state,
        "oem_unlock_allowed": oem_allow,
        "debuggable": debuggable,
        "warranty_bit": props.get("ro.boot.warranty_bit") or "",
    }

    bm_raw = sections.get("box_model_mech") or ""
    bm_em_props, bm_sys_apps, bm_services = [], [], []
    bm_sub = "props"
    for ln in bm_raw.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s == "--EM_PROPS--":
            bm_sub = "props"; continue
        if s == "--BOX_APPS--":
            bm_sub = "apps"; continue
        if s == "--BOX_SVCS--":
            bm_sub = "svcs"; continue
        if bm_sub == "props":
            bm_em_props.append(s)
        elif bm_sub == "apps":
            if s.startswith("package:"):
                bm_sys_apps.append(s[8:].strip())
            else:
                bm_sys_apps.append(s)
        elif bm_sub == "svcs":
            bm_services.append(s)
    box_model_mech = {
        "em_props": bm_em_props[:120],
        "vendor_box_apps": bm_sys_apps[:80],
        "unusual_services": bm_services[:80],
    }

    return {
        "id": sections.get("id") or "",
        "uname": sections.get("uname") or "",
        "selinux": sections.get("selinux") or "",
        "cmdline": sections.get("cmdline") or "",
        "hw": hw,
        "props": props,
        "settings": sections.get("settings") or "",
        "accounts": [{"name": n, "type": t} for n, t in accs],
        "accounts_raw": (sections.get("accounts") or "")[:3000],
        "pkgs3": pkgs3,
        "suspicious_pkgs": suspicious_pkgs,
        "box_props": (sections.get("box_props") or "")[:3000],
        "rom_files": (sections.get("rom_files") or "")[:2000],
        "bins": sections.get("bins") or "",
        "sdcard": sections.get("sdcard") or "",
        "tmp": sections.get("tmp") or "",
        "displays": sections.get("displays") or "",
        "mounts_sus": sections.get("mounts_sus") or "",
        "net_listen": sections.get("net_listen") or "",
        "root_capability": root_cap,
        "box_model_mechanism": box_model_mech,
    }


def pif_prop_ok(text: str) -> bool:
    """14/12k · Kiểm tra nội dung custom.pif.prop hợp lệ cho PlayIntegrityFork v19."""
    s = str(text or "")
    return (
        "FINGERPRINT=google/" in s
        and "MODEL=" in s
        and "SECURITY_PATCH=" in s
        and "DEVICE_INITIAL_SDK_INT=" in s
        and "ro.build.fingerprint=google/" in s
    )


def build_pif_prop(
    model: str,
    product: str,
    device: str,
    build_id: str,
    incremental: str,
    security_patch: str,
    first_api: int = 33,
    spoof_provider: bool = True,
    canary_id: str = "",
    spoof_vending_finger: bool = True,
) -> str:
    """14/12o · Hàm thuần: sinh file custom.pif.prop chuẩn PlayIntegrityFork v19 (mặc định spoofProvider=1 + spoofVendingFinger=1 cho Magisk không TrickyStore)."""
    fp = f"google/{product}/{device}:CANARY/{build_id}/{incremental}:user/release-keys"
    sp_val = "1" if spoof_provider else "0"
    svf_val = "1" if (spoof_vending_finger and spoof_provider) else "0"
    lines = [
        "# Build Fields",
        "MANUFACTURER=Google",
        f"MODEL={model}",
        f"FINGERPRINT={fp}",
        "BRAND=google",
        f"PRODUCT={product}",
        f"DEVICE={device}",
        "RELEASE=CANARY",
        f"ID={build_id}",
        f"INCREMENTAL={incremental}",
        "TYPE=user",
        "TAGS=release-keys",
        f"SECURITY_PATCH={security_patch}",
        f"DEVICE_INITIAL_SDK_INT={int(first_api)}",
        "",
        "# System Properties",
        f"ro.build.fingerprint={fp}",
        f"ro.build.id={build_id}",
        f"ro.product.device={device}",
        f"ro.product.name={product}",
        f"ro.build.version.security_patch={security_patch}",
        "ro.board.first_api_level=32",
        f"ro.product.first_api_level={int(first_api)}",
        "",
        "# Advanced Settings",
        "spoofBuild=1",
        "spoofProps=1",
        f"spoofProvider={sp_val}",
        "spoofSignature=0",
        f"spoofVendingFinger={svf_val}",
        "spoofVendingSdk=0",
        "verboseLogs=0",
    ]
    if canary_id:
        lines.append(f"# Source: {canary_id}")
    return "\n".join(lines) + "\n"


def pif_prop_fetch(dirs, get=None, log=None, max_age_s: int = 43200) -> str:
    """14/12k · Tải / cache custom.pif.prop (vân tay Pixel Canary mới nhất từ Google Flash Station) ngay trên PC máy chủ.
    Tránh phụ thuộc wget/busybox/internet bên trong từng điện thoại và tránh lỗi autopif4.sh đặt spoofProvider=0."""
    dirs = [d for d in (dirs or ()) if d]
    stale_fallback = ""
    now_t = time.time()
    for d in dirs:
        p = os.path.join(d, "custom.pif.prop")
        try:
            if os.path.isfile(p):
                txt = open(p, encoding="utf-8", errors="replace").read()
                if pif_prop_ok(txt) and "spoofProvider=1" in txt:
                    if now_t - os.path.getmtime(p) <= max_age_s:
                        return p
                    if not stale_fallback:
                        stale_fallback = p
        except OSError:
            pass
    if not dirs:
        return stale_fallback
    if get is None:
        def get(u, timeout=20, headers=None):
            import urllib.request
            hdr = {"User-Agent": "Mozilla/5.0 (CloudBlue-PIF)"}
            if headers:
                hdr.update(headers)
            req = urllib.request.Request(u, headers=hdr)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()

    def _get_txt(u, timeout=20, headers=None):
        try:
            raw = get(u, timeout, headers) if headers else get(u, timeout)
        except TypeError:
            raw = get(u, timeout)
        return raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw or "")

    try:
        import json as _js
        h_ver = _get_txt("https://developer.android.com/about/versions", 20)
        vers = sorted(
            set(re.findall(r'href="(/about/versions/\d+)"', h_ver)),
            key=lambda s: int(s.rsplit("/", 1)[1]),
            reverse=True,
        )
        beta_path = vers[0] if vers else "/about/versions/16"
        h_beta = _get_txt("https://developer.android.com" + beta_path, 20)
        dl_links = sorted(set(re.findall(r'href="([^"]*download[^"]*)"', h_beta)))
        ota_url = next((x for x in dl_links if "download-ota" in x), None) or next((x for x in dl_links if "download" in x), None)
        devs = []
        if ota_url:
            if ota_url.startswith("/"):
                ota_url = "https://developer.android.com" + ota_url
            h_ota = _get_txt(ota_url, 20)
            devs = re.findall(r'<tr id="([^"]+)">\s*<td>([^<]+)</td>', h_ota)
        if not devs:
            devs = [("panther", "Pixel 7"), ("cheetah", "Pixel 7 Pro"), ("shiba", "Pixel 8"), ("komodo", "Pixel 9 Pro XL")]
        # Ưu tiên máy Pixel có DEVICE_INITIAL_SDK_INT <= 34 (tránh lỗi đòi RKP keybox ở API >= 36)
        devs_sorted = sorted(devs, key=lambda it: (0 if _PIF_DEVICE_SDK.get(it[0], 37) <= 34 else 1, _PIF_DEVICE_SDK.get(it[0], 37)))

        h_flash = _get_txt("https://flash.android.com/", 20)
        mk = re.search(r'<body[^>]*data-client-config=[^;]*;([^&"\'<>\s]+)', h_flash)
        if not mk:
            return stale_fallback
        api_key = mk.group(1)

        picked = None
        for dev_code, dev_model in devs_sorted[:6]:
            prod = f"{dev_code}_beta"
            try:
                raw_st = _get_txt(
                    f"https://content-flashstation-pa.googleapis.com/v1/builds?product={prod}&key={api_key}",
                    20,
                    {"Referer": "https://flash.android.com"},
                )
                st = _js.loads(raw_st)
                builds = st.get("flashstationBuild") or []
                canaries = [
                    b for b in builds
                    if b.get("canary") or (isinstance(b.get("previewMetadata"), dict) and b["previewMetadata"].get("canary"))
                ]
                b = canaries[-1] if canaries else None
                if b and b.get("releaseCandidateName") and b.get("buildId"):
                    pm = b.get("previewMetadata") if isinstance(b.get("previewMetadata"), dict) else {}
                    picked = (dev_model.strip(), prod, dev_code.strip(), str(b["releaseCandidateName"]).strip(), str(b["buildId"]).strip(), str(pm.get("id") or ""))
                    break
            except Exception:
                continue
        if not picked:
            return stale_fallback
        model_n, prod_n, dev_n, rc_id, inc_id, cid = picked
        ym = ""
        m_ym = re.search(r"canary-(\d{4})(\d{2})", cid)
        if m_ym:
            ym = f"{m_ym.group(1)}-{m_ym.group(2)}"
        sec_patch = ""
        if ym:
            try:
                h_sb = _get_txt("https://source.android.com/docs/security/bulletin/pixel", 20)
                m_sp = re.search(rf"<td>({re.escape(ym)}-\d{{2}})</td>", h_sb)
                if m_sp:
                    sec_patch = m_sp.group(1)
            except Exception:
                pass
            if not sec_patch:
                sec_patch = f"{ym}-05"
        else:
            sec_patch = time.strftime("%Y-%m-05")
        first_api = _PIF_DEVICE_SDK.get(dev_n, 33)
        prop_txt = build_pif_prop(
            model=model_n,
            product=prod_n,
            device=dev_n,
            build_id=rc_id,
            incremental=inc_id,
            security_patch=sec_patch,
            first_api=first_api,
            spoof_provider=True,
            canary_id=cid,
        )
        dst_dir = dirs[0]
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, "custom.pif.prop")
        tmp = dst + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(prop_txt)
        os.replace(tmp, dst)
        if log:
            log(f"[realphone] đã tải vân tay Play Integrity ({model_n} · {rc_id} · patch {sec_patch}) → {dst}")
        return dst
    except Exception as e:
        if log:
            log(f"[realphone] tải custom.pif.prop lỗi: {e}")
        return stale_fallback


def _pif_zip_ok(data: bytes) -> bool:
    if not data or len(data) < 20000:
        return False
    try:
        import io, zipfile
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = set(z.namelist())
            return "module.prop" in names
    except Exception:
        return False


def pif_fetch(dirs, get=None, log=None) -> str:
    """14/12e · Tìm hoặc tải cache PlayIntegrityFork.zip (osm0sis/PlayIntegrityFork) vào thư mục kho-app. Trả đường dẫn hoặc ''."""
    dirs = [d for d in (dirs or ()) if d]
    for d in dirs:
        for fn in ("PlayIntegrityFork.zip", "PlayIntegrityFork-v19.zip", "playintegrityfix.zip"):
            p = os.path.join(d, fn)
            try:
                if os.path.isfile(p) and _pif_zip_ok(open(p, "rb").read()):
                    return p
            except OSError:
                pass
    if not dirs:
        return ""
    if get is None:
        def get(u, timeout=60):
            import urllib.request
            req = urllib.request.Request(u, headers={"User-Agent": "CloudBlue-PIF"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
    urls = list(PIF_GH_URLS)
    try:
        import json as _js
        rel = _js.loads(get(PIF_GH_API, 20).decode("utf-8", "replace"))
        for a in rel.get("assets") or ():
            du = a.get("browser_download_url") or ""
            if du.lower().endswith(".zip") and "playintegrityfork" in (a.get("name") or "").lower():
                if du not in urls:
                    urls.insert(0, du)
    except Exception:
        pass
    dst_dir = dirs[0]
    os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, "PlayIntegrityFork.zip")
    for u in urls:
        try:
            b = get(u, 90)
            if _pif_zip_ok(b):
                tmp = dst + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(b)
                os.replace(tmp, dst)
                if log:
                    log(f"[realphone] đã tải PlayIntegrityFork ({len(b)} B) → {dst}")
                return dst
        except Exception as e:
            if log:
                log(f"[realphone] tải PlayIntegrityFork ({u[:60]}): {e}")
    return ""


def zygisk_assistant_fetch(dirs, get=None, log=None) -> str:
    """14/12o · #181: Tìm hoặc tải cache Zygisk-Assistant.zip (snake-4/Zygisk-Assistant) vào kho-app để ẩn dấu vết Zygisk/mount trước game chống root."""
    dirs = [d for d in (dirs or ()) if d]
    for d in dirs:
        for fn in ("Zygisk-Assistant.zip", "zygisk-assistant.zip"):
            p = os.path.join(d, fn)
            try:
                if os.path.isfile(p) and _pif_zip_ok(open(p, "rb").read()):
                    return p
            except OSError:
                pass
    if not dirs:
        return ""
    if get is None:
        def get(u, timeout=60):
            import urllib.request
            req = urllib.request.Request(u, headers={"User-Agent": "CloudBlue-ZA"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
    urls = list(ZA_GH_URLS)
    try:
        import json as _js
        rel = _js.loads(get(ZA_GH_API, 20).decode("utf-8", "replace"))
        for a in rel.get("assets") or ():
            du = a.get("browser_download_url") or ""
            nm = (a.get("name") or "").lower()
            if du.lower().endswith(".zip") and "release" in nm and "zygisk" in nm:
                if du not in urls:
                    urls.insert(0, du)
    except Exception:
        pass
    dst_dir = dirs[0]
    os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, "Zygisk-Assistant.zip")
    for u in urls:
        try:
            b = get(u, 90)
            if _pif_zip_ok(b):
                tmp = dst + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(b)
                os.replace(tmp, dst)
                if log:
                    log(f"[realphone] đã tải Zygisk-Assistant ({len(b)} B) → {dst}")
                return dst
        except Exception as e:
            if log:
                log(f"[realphone] tải Zygisk-Assistant ({u[:60]}): {e}")
    return ""


def tricky_store_fetch(dirs, get=None, log=None) -> str:
    """15/12f · #190: Tìm hoặc tải cache TrickyStore.zip (5ec1cff/TrickyStore) vào kho-app để vượt Keystore2 ErrorCode(-1000) / Hardware Attestation."""
    dirs = [d for d in (dirs or ()) if d]
    for d in dirs:
        for fn in ("TrickyStore.zip", "Tricky-Store.zip", "trickystore.zip"):
            p = os.path.join(d, fn)
            try:
                if os.path.isfile(p) and _pif_zip_ok(open(p, "rb").read()):
                    return p
            except OSError:
                pass
    if not dirs:
        return ""
    if get is None:
        def get(u, timeout=60):
            import urllib.request
            req = urllib.request.Request(u, headers={"User-Agent": "CloudBlue-TS"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
    urls = list(TS_GH_URLS)
    try:
        import json as _js
        rel = _js.loads(get(TS_GH_API, 20).decode("utf-8", "replace"))
        for a in rel.get("assets") or ():
            du = a.get("browser_download_url") or ""
            nm = (a.get("name") or "").lower()
            if du.lower().endswith(".zip") and "tricky" in nm:
                if du not in urls:
                    urls.insert(0, du)
    except Exception:
        pass
    dst_dir = dirs[0]
    os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, "TrickyStore.zip")
    for u in urls:
        try:
            b = get(u, 90)
            if _pif_zip_ok(b):
                tmp = dst + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(b)
                os.replace(tmp, dst)
                if log:
                    log(f"[realphone] đã tải TrickyStore ({len(b)} B) → {dst}")
                return dst
        except Exception as e:
            if log:
                log(f"[realphone] tải TrickyStore ({u[:60]}): {e}")
    return ""




def valid_keybox_xml(path: str) -> bool:
    """15/12r1 · #191/#192: Kiểm tra keybox.xml hợp lệ cho TrickyStore (có AndroidAttestation + PrivateKey + Certificate, không rỗng/hỏng)."""
    if not path or not os.path.isfile(path):
        return False
    try:
        txt = open(path, encoding="utf-8", errors="replace").read(200000)
    except OSError:
        return False
    return ("<AndroidAttestation>" in txt and "<PrivateKey" in txt and "<Certificate" in txt and len(txt) >= 500)


def _magisk_apk_ok(data: bytes) -> bool:
    if not data or len(data) < 500000:
        return False
    try:
        import io, zipfile
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = set(z.namelist())
            return "assets/boot_patch.sh" in names and any(n.endswith("libmagiskboot.so") for n in names)
    except Exception:
        return False


def sai_apk_ok(data: bytes) -> bool:
    """17/12r1 · C3: Kiểm tra đúng SHA-256 ghim của SAI-4.5.apk (Aefyr/SAI chính thức trên GitHub)."""
    if not data or len(data) < 100000:
        return False
    return hashlib.sha256(data).hexdigest().lower() == SAI_APK_SHA256


def sai_apk_fetch(dirs, get=None, log=None) -> str:
    """17/12r1 · C3: Tìm hoặc tải cache SAI-4.5.apk (Split APKs Installer) từ GitHub chính thức với SHA-256 ghim.
    Nếu không tải được hoặc lệch SHA-256 → KHÔNG giữ file lạ, trả ''."""
    lg = log if callable(log) else (lambda *a: None)
    dirs = [d for d in (dirs or ()) if d]
    for d in dirs:
        for fn in (SAI_APK_NAME, "SAI.apk", "sai.apk"):
            p = os.path.join(d, fn)
            try:
                if os.path.isfile(p) and sai_apk_ok(open(p, "rb").read()):
                    return p
            except OSError:
                pass
    if not dirs:
        return ""
    if get is None:
        def get(u, timeout=60):
            import urllib.request
            req = urllib.request.Request(u, headers={"User-Agent": "CloudBlue-SAI"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
    dst_dir = dirs[0]
    try:
        os.makedirs(dst_dir, exist_ok=True)
        b = get(SAI_APK_URL, 90)
        if not sai_apk_ok(b):
            lg("[realphone] SAI-4.5.apk tải về lệch SHA-256 — từ chối lưu")
            return ""
        dst = os.path.join(dst_dir, SAI_APK_NAME)
        tmp = dst + ".tmp"
        with open(tmp, "wb") as f:
            f.write(b)
        os.replace(tmp, dst)
        return dst
    except Exception as e:
        lg(f"[realphone] chưa tải được SAI-4.5.apk: {e}")
        return ""


def magisk_apk_fetch(dirs, get=None, log=None) -> str:
    """14/12o · #179/#182: Tìm hoặc tải cache Magisk.apk chính chủ (topjohnwu/Magisk) vào kho-app để tự vá boot/recovery khi máy có adb root / TWRP."""
    dirs = [d for d in (dirs or ()) if d]
    for d in dirs:
        for fn in ("Magisk.apk", "magisk.apk"):
            p = os.path.join(d, fn)
            try:
                if os.path.isfile(p) and _magisk_apk_ok(open(p, "rb").read()):
                    return p
            except OSError:
                pass
        try:
            for fn in sorted(os.listdir(d), reverse=True):
                if re.match(r"(?i)^magisk[-_]?v?\d.*\.apk$", fn):
                    p = os.path.join(d, fn)
                    if os.path.isfile(p) and _magisk_apk_ok(open(p, "rb").read()):
                        return p
        except OSError:
            pass
    if not dirs:
        return ""
    if get is None:
        def get(u, timeout=90):
            import urllib.request
            req = urllib.request.Request(u, headers={"User-Agent": "CloudBlue-Magisk"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
    urls = list(MAGISK_GH_URLS)
    try:
        import json as _js
        rel = _js.loads(get(MAGISK_GH_API, 20).decode("utf-8", "replace"))
        for a in rel.get("assets") or ():
            du = a.get("browser_download_url") or ""
            nm = (a.get("name") or "").lower()
            if du.lower().endswith(".apk") and "magisk" in nm and "debug" not in nm:
                if du not in urls:
                    urls.insert(0, du)
    except Exception:
        pass
    dst_dir = dirs[0]
    os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, "Magisk.apk")
    for u in urls:
        try:
            b = get(u, 120)
            if _magisk_apk_ok(b):
                tmp = dst + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(b)
                os.replace(tmp, dst)
                if log:
                    log(f"[realphone] đã tải Magisk APK ({len(b)} B) → {dst}")
                return dst
        except Exception as e:
            if log:
                log(f"[realphone] tải Magisk APK ({u[:60]}): {e}")
    return ""


def parse_guard_status(out: str) -> dict:
    """Hàm thuần: kết quả lệnh kiểm cbguard → {'alive': bool, 'read': bool, 'ver': str, 'pct': int, 'nb': int, 'pg': int} (+ 'bat': int từ 26.12r1; 'ao': int, 'aop': str, 'ao_on': bool, 'ao_hid': bool khi có dòng AOM=; 'aod': int khi có dòng AOD=; 'ao_ro': list khi có dòng AOV=; 'ram': int, 'rkp': str khi có dòng RAMM=, từ 01.01r3)."""
    s = out or ""
    m = re.search(r"cbguard ([0-9][0-9A-Za-z.]*)", s)
    p = re.search(r"^PCT=(\d+)\s*$", s, re.M)
    nb = re.search(r"^NBP=(\d+)\s*$", s, re.M)
    pg = re.search(r"^PG=(\d+)\s*$", s, re.M)
    bt = re.search(r"^BAT=(\d+)\s*$", s, re.M)
    ao = re.search(r"^AOM=(\d+)\s*$", s, re.M)
    aod = re.search(r"^AOD=(\d+)\s*$", s, re.M)
    aov = re.search(r"^AOV=(.*)$", s, re.M)
    rm = re.search(r"^RAMM=(\d+)\s*$", s, re.M)
    rao = re.search(r"^RAO=(\d+)\s*$", s, re.M)
    st = {
        "alive": "GUARD_OK" in s,
        "read": "GUARD_ST" in s,
        "ver": m.group(1) if m else "",
        "pct": int(p.group(1)) if p else 0,
        "nb": int(nb.group(1)) if nb else 0,
        "pg": int(pg.group(1)) if pg else -1,
    }
    if bt:
        st["bat"] = int(bt.group(1))   # bản trước 26.12r1 không có dòng này — đã khác GUARD_VER nên vẫn được cài lại
    if ao:
        ap = re.search(r'^AOP="([^"]*)"\s*$', s, re.M)
        st["ao"] = int(ao.group(1))
        st["aop"] = ap.group(1).strip() if ap else ""
        st["ao_on"] = bool(re.search(r"^AO_RUN\s*$", s, re.M))
        st["ao_hid"] = bool(re.search(r"^AO_HID\s*$", s, re.M))
    if aod:
        st["aod"] = int(aod.group(1))
    if aov:
        st["ao_ro"] = adb_signs(aov.group(1).rstrip("\r"))
    if rm:
        rk = re.search(r'^RKP="([^"]*)"\s*$', s, re.M)
        st["ram"] = int(rm.group(1))
        st["rkp"] = rk.group(1).strip() if rk else ""
    if rao:
        st["rao"] = int(rao.group(1))
    return st


def parse_power_state(out: str) -> dict:
    """21.12r9 · #52 #53: Hàm thuần đọc trạng thái nguồn từ output lệnh su (BT/RR/NB/PCT/PW_END)."""
    s = out if isinstance(out, str) else ""
    lines = s.splitlines()
    read_ok = any(ln.strip() == "PW_END" for ln in lines)
    temp = None
    reason = ""
    nb_p = 0
    n_drop = 0
    pct_cfg = 0
    for raw in lines:
        ln = raw.strip()
        if ln.startswith("BT="):
            v = ln[3:].strip()
            if re.fullmatch(r"-?\d+", v):
                temp = int(v)
        elif ln.startswith("RR="):
            reason = ln[3:].strip()[:40]
        elif ln.startswith("NB="):
            parts = ln[3:].strip().split()
            if (
                len(parts) >= 4
                and parts[0].isdigit()
                and parts[2].isdigit()
                and parts[3].isdigit()
            ):
                pv = int(parts[0])
                if NOBAT_MIN <= pv <= 100:
                    nb_p = pv
                    n_drop = int(parts[3])
        elif ln.startswith("PCT="):
            v = ln[4:].strip()
            if v.startswith("PCT="):
                v = v[4:].strip()
            if v.isdigit():
                pct_cfg = int(v)
    lcd = re.search(r"^LCD=lcdtype=(-\d+|0|0x0)\s*$", s, re.M)                   # 21.12r10: không màn hình = bo trong Box
    nobat = bool(lcd) or (temp is not None and temp <= -100)
    sp = reason.startswith("SP")
    if nobat:
        if pct_cfg > 0 and nb_p > 0:
            eff = min(pct_cfg, nb_p)
        elif nb_p > 0:
            eff = nb_p
        else:
            eff = pct_cfg
    else:
        eff = pct_cfg
    return {
        "read": read_ok,
        "nobat": nobat,
        "temp": temp,
        "reason": reason,
        "sp": sp,
        "pct": eff,
        "n": n_drop,
    }



# ---------------------------------------------------------------------------
# 05/12d · 05/12c · H1 — MÁY THẬT IM TUYỆT ĐỐI (tắt hết loa + rung, không đụng cbguard 0,5s)
# ---------------------------------------------------------------------------
MUTE_ON = True             # cloudphoned đặt theo REAL_MUTE trong cloudphone.conf (mặc định 1)
MUTE_STREAMS_BASE = (1, 2, 4, 5, 8)    # tương thích cũ (system 1, ring 2, alarm 4, notification 5, dtmf 8)
MUTE_STREAMS_ZERO = (1, 2, 5, 8)       # 05/12d: luồng có Min = 0 (system, ring, notification, dtmf)
MUTE_STREAMS_ONE = (0, 4, 10)          # 05/12d: luồng có Min = 1 (voice_call, alarm, accessibility — --set 0 bị Android từ chối)
MUTE_STREAM_MUSIC = 3                  # music/game(3) — 0 khi không ai nghe, ScrcpyAudio nâng khi đang bắt remote_submix
CLOCK_PKGS = (
    "com.sec.android.app.clockpackage",
    "com.google.android.deskclock",
    "com.android.deskclock",
    "com.oneplus.deskclock",
    "com.android.alarmclock",
)
SILENCE_STREAMS = (
    ("VOICE_CALL", 0),
    ("SYSTEM", 1),
    ("RING", 2),
    ("MUSIC", 3),
    ("ALARM", 4),
    ("NOTIFICATION", 5),
    ("DTMF", 8),
    ("ACCESSIBILITY", 10),
)
SILENCE_DUMPSYS_CMD = "dumpsys audio | grep -E '^- STREAM_|Muted:|Min:|Max:|streamVolume:|Current:|Devices:'"
SILENCE_PGREP_PAT = "com[.]genymobile[.]scrcpy[.]Server.*audio=true"
_SID_NAME = {sid: name.lower() for name, sid in SILENCE_STREAMS}
MUTE_SYS_KEYS = (
    "haptic_feedback_enabled",
    "vibrate_when_ringing",
    "vibrate_on",
    "vibrate_in_silent",
    "sound_effects_enabled",
    "lockscreen_sounds_enabled",
    "dtmf_tone",
    "charging_sounds_enabled",
    "notification_vibration_intensity",
    "ring_vibration_intensity",
    "haptic_feedback_intensity",
    "media_vibration_intensity",
    "alarm_vibration_intensity",
)


def audio_streams_parse(text: str) -> dict:
    """05/12d: đọc phần 'Stream volumes' của `dumpsys audio` (cùng logic với bluestream.audio_streams_parse)."""
    out = {}
    cur_blk = None
    for raw in (text or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        m_hd = re.match(r"^-\s+(STREAM_[A-Z0-9_]+)\s*:", s)
        if m_hd:
            cur_blk = {"muted": False, "min": 0, "max": 15, "vol": None, "cur": {}, "devs": []}
            out[m_hd.group(1)] = cur_blk
            continue
        if cur_blk is None:
            continue
        m_mut = re.match(r"^Muted:\s*(true|false)\b", s, re.IGNORECASE)
        if m_mut:
            cur_blk["muted"] = m_mut.group(1).lower() == "true"
            continue
        m_min = re.match(r"^Min:\s*(-?\d+)\b", s)
        if m_min:
            cur_blk["min"] = int(m_min.group(1))
            continue
        m_max = re.match(r"^Max:\s*(-?\d+)\b", s)
        if m_max:
            cur_blk["max"] = int(m_max.group(1))
            continue
        m_vol = re.match(r"^streamVolume:\s*(-?\d+)\b", s)
        if m_vol:
            cur_blk["vol"] = int(m_vol.group(1))
            continue
        if s.startswith("Current:"):
            rest = s.split(":", 1)[1]
            for m_c in re.finditer(r"\(([^)]+)\)\s*:\s*(-?\d+)(?:\\\d+)?", rest):
                cur_blk["cur"][m_c.group(1).strip()] = int(m_c.group(2))
            continue
        if s.startswith("Devices:"):
            rest = s.split(":", 1)[1].strip()
            # Android 12: "Devices: remote_submix" · Android 15: "Devices: remote_submix(8000)" / "speaker(2)" → bỏ hậu tố (mã hex)
            cur_blk["devs"] = [d2 for d2 in (re.sub(r"\([0-9A-Fa-fx]*\)$", "", d) for d in re.split(r"[,\s]+", rest)) if d2 and d2.lower() != "none"]
            continue
    return out


def silence_plan(streams: dict) -> list:
    """05/12d: lập danh sách (stream_id, min_level) cần hạ (cùng logic với bluestream.silence_plan)."""
    if not isinstance(streams, dict):
        return []
    plan = []
    for name, sid in SILENCE_STREAMS:
        info = streams.get("STREAM_" + name) or streams.get(name)
        if not isinstance(info, dict):
            continue
        devs = list(info.get("devs") or ())
        if "remote_submix" in devs:
            continue
        cur = info.get("cur") or {}
        vol = info.get("vol")
        lv = None
        if devs:
            d0 = devs[0]
            if d0 in cur:
                lv = cur[d0]
            elif vol is not None:
                lv = vol
        else:
            if vol is not None:
                lv = vol
            elif "speaker" in cur:
                lv = cur["speaker"]
        if lv is None:
            continue
        mn = int(info.get("min", 0) or 0)
        if int(lv) > mn:
            plan.append((sid, mn))
    return plan


def _vol_cmd_expr(sdk: int, stream_var: str, level: str = "0") -> str:
    """05/12d · 05/12c: chọn thứ tự lệnh chỉnh âm lượng theo bản Android (Android 8/10 ưu tiên `media`, Android 11+ ưu tiên `cmd media_session`)."""
    if sdk and int(sdk) < 30:
        return f"media volume --stream {stream_var} --set {level} 2>/dev/null || cmd media_session volume --stream {stream_var} --set {level} 2>/dev/null"
    return f"cmd media_session volume --stream {stream_var} --set {level} 2>/dev/null || media volume --stream {stream_var} --set {level} 2>/dev/null"


VIB_DONE_F = "/data/local/tmp/.cbvib"   # gói đã chặn rung (mỗi dòng 1 gói) — lượt định kỳ chỉ xử lý gói MỚI cài


def mute_cmds(sdk: int = 0, mute_music: bool = True, full: bool = False) -> list:
    """05/12d · 05/12c: hàm thuần trả danh sách lệnh shell chạy bằng root (`su -c ...`) để máy thật IM TUYỆT ĐỐI:
    1) Tắt mọi cài đặt rung & âm chạm / khoá màn / bàn phím số / sạc + chế độ im lặng + chặn PLAY_AUDIO các app đồng hồ có cài.
    2) Đặt âm lượng về Min: 0 cho hệ thống (1), chuông (2), thông báo (5), DTMF (8); 1 cho cuộc gọi (0), báo thức (4), trợ năng (10).
    3) Đặt STREAM_MUSIC (3) = 0 khi KHÔNG có tiến trình scrcpy audio=true đang chạy (mẫu `com[.]genymobile...` chống pgrep tự khớp sh).
    4) Chặn quyền rung (`cmd appops set <pkg> VIBRATE ignore`) cho MỌI gói trên máy (tăng dần qua `.cbvib`).
    """
    try:
        s = int(sdk or 0)
    except (TypeError, ValueError):
        s = 0
    keys = " ".join(MUTE_SYS_KEYS)
    clocks = " ".join(CLOCK_PKGS)
    c_settings = (
        f"su -c 'for k in {keys}; do settings put system $k 0 2>/dev/null; done; "
        "settings put secure charging_sounds_enabled 0 2>/dev/null; "
        "settings put global charging_sounds_enabled 0 2>/dev/null; "
        "settings put global mode_ringer 0 2>/dev/null; "
        f'for p in {clocks}; do pm path "$p" >/dev/null 2>&1 && '
        '{ cmd appops set "$p" PLAY_AUDIO ignore || appops set "$p" PLAY_AUDIO ignore; } >/dev/null 2>&1; done; true\''
    )
    st_zero = " ".join(str(x) for x in MUTE_STREAMS_ZERO)
    st_one = " ".join(str(x) for x in MUTE_STREAMS_ONE)
    vol_s0 = _vol_cmd_expr(s, "$s", "0")
    vol_s1 = _vol_cmd_expr(s, "$s", "1")
    c_streams = f"su -c 'for s in {st_zero}; do {vol_s0}; done; for s in {st_one}; do {vol_s1}; done; true'"
    cmds = [c_settings, c_streams]
    if mute_music:
        # Chỉ đưa STREAM_MUSIC về 0 khi không ai đang bắt tiếng remote_submix (dấu [.] để pgrep không tự khớp sh)
        vol_m = _vol_cmd_expr(s, str(MUTE_STREAM_MUSIC), "0")
        c_music = (
            f"su -c 'pgrep -f \"{SILENCE_PGREP_PAT}\" >/dev/null 2>&1 "
            f"|| ({vol_m}); true'"
        )
        cmds.append(c_music)
    c_vib = (
        "su -c '" + ("rm -f " + VIB_DONE_F + "; " if full else "") + "f=" + VIB_DONE_F + "; touch $f; "
        'for p in $(pm list packages 2>/dev/null | cut -d: -f2); do '
        '[ -n "$p" ] || continue; grep -qx "$p" $f 2>/dev/null && continue; '
        '{ cmd appops set "$p" VIBRATE ignore || appops set "$p" VIBRATE ignore; } >/dev/null 2>&1; echo "$p" >> $f; done; true\''
    )
    cmds.append(c_vib)
    return cmds


def mute_status_cmd(sdk: int = 0) -> str:
    """05/12d · 05/12c: lệnh đọc trạng thái tắt loa / tắt rung của máy thật (đưa kết quả vào `parse_mute_status`)."""
    return (
        'for k in haptic_feedback_enabled vibrate_when_ringing vibrate_on sound_effects_enabled lockscreen_sounds_enabled dtmf_tone; '
        'do echo "$k=$(settings get system $k 2>/dev/null)"; done; '
        f'{SILENCE_DUMPSYS_CMD} 2>/dev/null; '
        'ig=0; al=0; for p in $(pm list packages -3 2>/dev/null | cut -d: -f2 | head -n 40); do '
        'o=$(appops get "$p" VIBRATE 2>/dev/null); '
        'case "$o" in *ignore*) ig=$((ig+1));; *allow*) al=$((al+1));; esac; done; '
        'echo "vib_ignored=$ig"; echo "vib_allowed=$al"'
    )


def parse_mute_status(out: str) -> dict:
    """05/12d · 05/12c: phân tích kết quả kiểm im lặng máy thật → dict {'ok', 'settings', 'streams', 'vib_ignored', 'vib_allowed', 'issues'}.
       Đọc khối `dumpsys audio` (Current / Devices) như bluestream; ok=False nếu không đọc được luồng nào hoặc loa của luồng nào > Min
       (bỏ qua luồng đang ra remote_submix). `issues` ghi rõ kiểu 'music 11>0 (speaker)'."""
    settings = {}
    streams = {}
    vib_ignored = 0
    vib_allowed = 0
    issues = []

    def _to_int(v):
        v = (v or "").strip()
        if re.fullmatch(r"-?\d+", v):
            return int(v)
        return None

    parsed_audio = audio_streams_parse(out or "")
    streams_read = 0

    for raw in (out or "").splitlines():
        ln = raw.strip()
        if not ln:
            continue
        m_st = re.match(r"^stream_(\d+)\s*=\s*(\d+)$", ln)
        if m_st and not parsed_audio:
            streams[int(m_st.group(1))] = int(m_st.group(2))
            streams_read += 1
            continue
        m_vol = re.search(r"\[stream\s*(\d+)\].*?volume\s+is\s+(\d+)", ln, re.IGNORECASE)
        if m_vol and not parsed_audio:
            streams[int(m_vol.group(1))] = int(m_vol.group(2))
            streams_read += 1
            continue
        m_kv = re.match(r"^([a-z0-9_]+)\s*=\s*(.*)$", ln)
        if m_kv:
            k, v = m_kv.group(1), m_kv.group(2).strip()
            iv = _to_int(v)
            if k == "vib_ignored" and iv is not None:
                vib_ignored = iv
            elif k == "vib_allowed" and iv is not None:
                vib_allowed = iv
            elif k in MUTE_SYS_KEYS:
                settings[k] = iv
            continue
        if re.search(r"\bVIBRATE\s*:\s*ignore\b", ln, re.IGNORECASE):
            vib_ignored += 1
        elif re.search(r"\bVIBRATE\s*:\s*allow\b", ln, re.IGNORECASE):
            vib_allowed += 1

    if parsed_audio:
        for name, sid in SILENCE_STREAMS:
            info = parsed_audio.get("STREAM_" + name)
            if not isinstance(info, dict):
                continue
            devs = list(info.get("devs") or ())
            if "remote_submix" in devs:
                streams_read += 1
                continue
            cur = info.get("cur") or {}
            vol = info.get("vol")
            dev_name, lv = "speaker", None
            if devs:
                d0 = devs[0]
                if d0 in cur:
                    dev_name, lv = d0, cur[d0]
                elif vol is not None:
                    dev_name, lv = d0, vol
            else:
                if vol is not None:
                    dev_name, lv = "speaker", vol
                elif "speaker" in cur:
                    dev_name, lv = "speaker", cur["speaker"]
            if lv is None:
                continue
            streams[sid] = int(lv)
            streams_read += 1
            mn = int(info.get("min", 0) or 0)
            if int(lv) > mn:
                issues.append(f"{name.lower()} {int(lv)}>{mn} ({dev_name})")
    elif streams:
        for s_id, lv in sorted(streams.items()):
            mn = 1 if s_id in MUTE_STREAMS_ONE else 0
            if lv > mn:
                nm = _SID_NAME.get(s_id, f"stream_{s_id}")
                issues.append(f"{nm} {lv}>{mn} (speaker)")

    if streams_read == 0:
        issues.append("không đọc được luồng âm lượng nào")

    for k in ("haptic_feedback_enabled", "vibrate_when_ringing", "vibrate_on", "sound_effects_enabled", "lockscreen_sounds_enabled", "dtmf_tone"):
        if settings.get(k) not in (None, 0):
            issues.append(f"{k}={settings[k]} (phải = 0)")
    if vib_allowed > 0:
        issues.append(f"còn {vib_allowed} app được phép rung (VIBRATE=allow)")

    return {
        "ok": streams_read > 0 and len(issues) == 0,
        "settings": settings,
        "streams": streams,
        "vib_ignored": vib_ignored,
        "vib_allowed": vib_allowed,
        "issues": issues,
    }


def verify_report(state: dict) -> dict:
    """Đánh giá trạng thái máy sau khi xoá sạch -> `{"ok": bool, "issues": [chuỗi tiếng Việt]}`."""
    st = state or {}
    issues = []

    vis = list(st.get("extra_visible") or ())
    if vis:
        preview = ", ".join(vis[:5]) + ("..." if len(vis) > 5 else "")
        issues.append(f"còn {len(vis)} app hiện ngoài Chrome + CH Play: {preview}")
    if st.get("magisk_icon"):
        issues.append("còn biểu tượng Magisk trên máy (khách mở được)")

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

    # 05/12 · B0: bảo mật Magisk (chỉ kiểm khi khóa được truyền từ verify() của máy có root)
    if st.get("magisk_missing"):
        issues.append("không có lệnh magisk để kiểm tra bảo mật root")
    else:
        if "magisk_root_access" in st and st["magisk_root_access"] != MAGISK_ROOT_ADB_ONLY:
            issues.append(f"Magisk root_access={st['magisk_root_access']} (phải là {MAGISK_ROOT_ADB_ONLY} = chỉ ADB)")
        if "magisk_auto_response" in st and st["magisk_auto_response"] != MAGISK_SU_AUTO_DENY:
            issues.append(f"Magisk su_auto_response={st['magisk_auto_response']} (phải là {MAGISK_SU_AUTO_DENY} = tự từ chối)")
        app_uids = list(st.get("magisk_app_uids") or ())
        if app_uids:
            preview = ", ".join(str(u) for u in app_uids[:5]) + ("..." if len(app_uids) > 5 else "")
            issues.append(f"Magisk vẫn còn {len(app_uids)} quyền root cho app (uid {preview})")
        if st.get("magisk_prefs_auto_allow"):
            issues.append("Magisk prefs vẫn còn su_auto_response=2 (tự đồng ý root)")

    # 05/12 · B2: kiểm các thay đổi khách có thể để lại sau khi dùng công cụ máy
    if st.get("size_override"):
        issues.append("màn hình vẫn còn override kích thước (wm size)")
    if st.get("density_override"):
        issues.append("mật độ hiển thị chưa trả về mặc định (wm density)")
    if st.get("rotation_dirty"):
        issues.append("xoay màn hình chưa trả về mặc định")
    if st.get("gps_mock"):
        issues.append("vẫn còn vị trí giả (GPS mock)")
    hp = (st.get("http_proxy") or "").strip()
    if hp and hp.lower() not in ("null", "none", ":0"):
        issues.append(f"vẫn còn cấu hình http_proxy toàn cục ({hp})")
    if st.get("cbproxy_leftover"):
        issues.append("còn sót cbproxy hoặc luật iptables CBPX")
    extra_users = [u for u in (st.get("extra_users") or ()) if int(u) != 0]
    if extra_users:
        issues.append(f"còn sót {len(extra_users)} người dùng clone (user {', '.join(str(u) for u in extra_users[:5])})")
    if st.get("freeform_on"):
        issues.append("vẫn đang bật chế độ cửa sổ tự do (freeform)")
    if st.get("guard_dead"):                                    # 05/12 15:01
        issues.append("chưa chạy bảo vệ máy cbguard (chặn tắt nguồn / giới hạn hiệu năng 85%)")

    return {"ok": len(issues) == 0, "issues": issues}


# 09/12 (chủ 04:37 "thêm cách fix"): mỗi lỗi của « Kiểm & Sẵn sàng » → cách sửa + công cụ tự sửa được không
_FIX_RULES = (
    (r"app hiện ngoài Chrome|biểu tượng Magisk", "Công cụ tự tắt (ẩn) mọi app trừ Chrome + CH Play — không gỡ, bật lại được.", True),
    (r"^còn \d+ app lạ", "Bấm 🧹 Xoá sạch trên web (📱 Máy thật) hoặc gỡ app đó trên máy.", False),
    (r"tài khoản trên máy|danh sách tài khoản", "Trên điện thoại: Cài đặt › Tài khoản › xoá hết tài khoản (Google, Samsung…).", False),
    (r"còn khoá bảo mật", "Trên điện thoại: Cài đặt › Màn hình khoá › Kiểu khoá màn hình → « Không » (phải nhập mã cũ).", False),
    (r"trạng thái khoá màn hình", "Công cụ tự tắt khoá. Vẫn báo: Cài đặt › Màn hình khoá › Kiểu khoá → « Không » hoặc « Vuốt ».", True),
    (r"^/sdcard còn", "Công cụ tự xoá các file / thư mục khách đó trên /sdcard (giữ thư mục chuẩn).", True),
    (r"màn chính không phải CloudBlue", "Công cụ tự cài CloudBlue Home (tắt Play Protect cho cài qua USB) rồi khoá màn chính.", True),
    (r"không có lệnh magisk", "Máy chưa có Magisk: bấm 🔓 Root + Magisk (ROM Tool).", False),
    (r"Magisk|quyền root cho app", "Công cụ tự khoá Magisk: root chỉ cho ADB, app xin root tự bị từ chối.", True),
    (r"override kích thước|wm size", "Công cụ tự trả kích thước màn hình (wm size reset).", True),
    (r"mật độ hiển thị|wm density", "Công cụ tự trả mật độ hiển thị về mặc định CloudBlue.", True),
    (r"xoay màn hình", "Công cụ tự khoá hướng dọc mặc định (tắt tự xoay cảm biến).", True),
    (r"GPS mock|vị trí giả", "Công cụ tự gỡ vị trí giả.", True),
    (r"http_proxy|cbproxy|CBPX", "Công cụ tự gỡ proxy.", True),
    (r"người dùng clone", "Công cụ tự xoá người dùng clone.", True),
    (r"freeform", "Công cụ tự tắt cửa sổ tự do.", True),
    (r"cbguard", "Công cụ tự cài lại bảo vệ máy cbguard (cần root).", True),
    (r"âm lượng|rung|haptic|sound_effects|dtmf|vibrate", "Công cụ tự tắt loa + rung.", True),
)


def issue_fix(issue: str) -> dict:
    """→ {"how": cách sửa (tiếng Việt), "auto": công cụ tự sửa được}. Hàm thuần — bộ thử gọi thẳng."""
    t = str(issue or "")
    for rx, how, auto in _FIX_RULES:
        if re.search(rx, t, re.IGNORECASE):
            return {"how": how, "auto": auto}
    return {"how": "Bấm 🧰 Chuẩn bị máy rồi Kiểm lại; vẫn còn thì gửi nhật ký cho hỗ trợ.", "auto": False}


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

# ---------------------------------------------------------------------------
# 10/12j · CloudBlue Home bản MỚI NHẤT cho máy thật (chủ shop: "máy thật cài mới vào là tự nhận giao diện mới")
#   Máy chủ máy thật chỉ cài launcher cho máy CHƯA có (prep / ensure_launcher) → máy cũ giữ bản cũ. Nhưng file nó cài
#   (HOME\cblauncher.apk, HOME\redroid\cblauncher.apk) trước đây không ai cập nhật → máy mới vẫn nhận bản cũ.
#   launcher_fetch tải windows/cblauncher.apk + cblauncher.json từ GitHub; CHỈ ghi khi sha256 của APK khớp json (ghi tạm rồi os.replace).
#   launcher_pick chọn file để cài: cặp apk + json khớp sha (bản cao nhất); lệch sha → bỏ qua cặp đó (giữ file cũ hợp lệ).
# ---------------------------------------------------------------------------
LAUNCHER_FETCH_S = 1200                   # tải lại tối đa 20 phút / lần
LAUNCHER_GH_API = "https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents/windows/"
LAUNCHER_GH_RAW = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main/windows/"


def _sha256(b) -> str:
    import hashlib
    return hashlib.sha256(b or b"").hexdigest()


def launcher_meta_ok(apk_bytes, meta) -> bool:
    """Hàm thuần: APK (bytes) khớp cblauncher.json (dict: sha256 64 ký tự, pkg đúng, cỡ hợp lý)."""
    if not isinstance(meta, dict): return False
    want = str(meta.get("sha256") or "").lower()
    if len(want) != 64 or meta.get("pkg", LAUNCHER_PKG) != LAUNCHER_PKG: return False
    if not apk_bytes or not (20000 < len(apk_bytes) < 20000000): return False
    return _sha256(apk_bytes) == want


def _launcher_rank(meta) -> tuple:
    """(đời, mã bản) để so bản nào mới hơn — "gen" nếu có, không thì số trước dấu chấm của "ver"."""
    m = meta if isinstance(meta, dict) else {}
    g = m.get("gen")
    if not (isinstance(g, int) and not isinstance(g, bool) and g >= 1):
        mm = re.match(r"\s*(\d{1,4})\.", str(m.get("ver") or ""))
        g = int(mm.group(1)) if mm else 1
    try: c = int(m.get("code") or 0)
    except (TypeError, ValueError): c = 0
    return (g, c)


def launcher_pick(dirs, read=None):
    """Chọn file CloudBlue Home để cài cho máy thật. dirs: thư mục theo thứ tự ưu tiên (mỗi thư mục có cblauncher.apk + cblauncher.json).
       Cặp khớp sha256 → chọn bản cao nhất (bằng nhau thì thư mục đứng trước). Không cặp nào khớp → APK đầu tiên có trong các thư mục
       KHÔNG có json (file cũ đặt tay — giữ như trước); APK lệch sha với json của nó thì không dùng. Không có gì → None.
       read(path) -> bytes | None (để test); mặc định đọc đĩa."""
    import json as _json
    def _rd(p):
        try:
            with open(p, "rb") as h: return h.read()
        except OSError: return None
    read = read or _rd
    best, best_rank, loose = None, None, None
    for d in dirs or ():
        if not d: continue
        ap, jp = os.path.join(d, "cblauncher.apk"), os.path.join(d, "cblauncher.json")
        a = read(ap)
        if not a: continue
        jb = read(jp)
        if jb is None:
            loose = loose or ap; continue
        try: meta = _json.loads(jb.decode("utf-8"))
        except Exception: continue
        if not launcher_meta_ok(a, meta): continue
        rk = _launcher_rank(meta)
        if best_rank is None or rk > best_rank: best, best_rank = ap, rk
    return best or loose


def _launcher_gh_get(fn, timeout=90):
    """Tải 1 file windows/<fn> từ GitHub: API contents?ref=main (Accept raw) rồi raw.githubusercontent. Lỗi → None."""
    import urllib.request
    for url, hdr in ((LAUNCHER_GH_API + fn + "?ref=main", {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
                     (LAUNCHER_GH_RAW + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"})):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=timeout) as r: return r.read()
        except Exception: pass
    return None


def launcher_fetch(dirs, get=None, log=None) -> dict:
    """Tải CloudBlue Home mới nhất từ GitHub vào MỌI thư mục `dirs` (ghi tạm rồi os.replace). Chỉ ghi khi APK khớp sha256 của json.
       Thư mục đã có đúng bản này thì bỏ qua. get(fn) -> bytes | None (để test). Trả {"ok", "ver", "wrote": [thư mục], "why"}."""
    import json as _json
    get = get or _launcher_gh_get
    log = log or (lambda m: None)
    raw = get("cblauncher.json")
    try: meta = _json.loads(raw.decode("utf-8")) if raw else None
    except Exception: meta = None
    if not isinstance(meta, dict) or len(str(meta.get("sha256") or "")) != 64 or meta.get("pkg", LAUNCHER_PKG) != LAUNCHER_PKG:
        return {"ok": False, "ver": "", "wrote": [], "why": "không tải được / sai cblauncher.json"}
    want = str(meta["sha256"]).lower(); ver = str(meta.get("ver") or "")
    todo = []
    for d in dirs or ():
        if not d: continue
        try:
            with open(os.path.join(d, "cblauncher.apk"), "rb") as h: cur = h.read()
        except OSError: cur = b""
        try:
            with open(os.path.join(d, "cblauncher.json"), "rb") as h: cj = _json.loads(h.read().decode("utf-8"))
        except Exception: cj = None
        if not (cur and _sha256(cur) == want and isinstance(cj, dict) and str(cj.get("sha256") or "").lower() == want):
            todo.append(d)
        else:
            try: os.utime(os.path.join(d, "cblauncher.json"), None)    # đánh dấu "vừa hỏi" → launcher_due không hỏi lại ngay
            except OSError: pass
    if not todo: return {"ok": True, "ver": ver, "wrote": [], "why": "đã là bản mới"}
    apk = get("cblauncher.apk")
    if not launcher_meta_ok(apk, meta):
        return {"ok": False, "ver": ver, "wrote": [], "why": "APK tải về lệch sha256 — giữ file cũ"}
    wrote = []
    for d in todo:
        try:
            os.makedirs(d, exist_ok=True)
            ap, jp = os.path.join(d, "cblauncher.apk"), os.path.join(d, "cblauncher.json")
            with open(ap + ".tmp", "wb") as h: h.write(apk)
            with open(jp + ".tmp", "wb") as h: h.write(raw)
            os.replace(ap + ".tmp", ap); os.replace(jp + ".tmp", jp)
            wrote.append(d)
        except OSError as e:
            log(f"chưa ghi được CloudBlue Home vào {d}: {e}")
    if wrote: log(f"đã tải CloudBlue Home bản {ver} ({want[:12]}) → {len(wrote)} thư mục")
    return {"ok": bool(wrote), "ver": ver, "wrote": wrote, "why": "" if wrote else "không ghi được file"}


def launcher_due(json_path, now=None, every=LAUNCHER_FETCH_S) -> bool:
    """Hàm thuần-ish: cblauncher.json chưa có hoặc cũ hơn `every` giây → cần tải lại."""
    try: return (time.time() if now is None else now) - os.path.getmtime(json_path) >= every
    except OSError: return True


class Dev:
    """Điều khiển vòng đời 1 điện thoại thật thông qua hàm `sh` (không tự gọi adb)."""

    adb_off = None       # 01/01r1 · #151: None = giữ nguyên chế độ đang có trên máy · 0/1/2 do real_daemon đặt trước khi gọi install_guard()
    adb_off_pkgs = ()    # danh sách gói game cấm ADB (chỉ dùng khi adb_off == 1)
    adb_sach = None      # 02/01r3 · #170/#171: None = giữ nguyên giá trị AOD đang có trên máy · 0/1 do real_daemon đặt trước khi gọi install_guard()
    ram_on = None        # 01/01r3 · #152: None = giữ nguyên chế độ đang có trên máy (chưa có thì theo RAM_ON) · 0/1 do real_daemon đặt trước khi gọi install_guard()
    ram_keep = ()        # gói chủ shop dặn giữ lại (không tắt / gỡ khi giữ RAM trống)
    ram_gb = None        # 01/01r4 · #161: số GB RAM ảo thêm; None = giữ nguyên số đang có trên máy (chưa có thì RAM_SWAP_GB)
    last_guard = None    # kết quả guard_status() gần nhất

    def __init__(self, sh, install=None, model="", log=print, serial=""):
        self.sh = sh
        self.install = install
        self.model = model or ""
        self.log = log or (lambda *a, **kw: None)
        self.serial = str(serial or "").strip()
        self._factory_cache = _FACTORY_CACHE.setdefault(self.serial, {}) if self.serial else {}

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

    def _root_mode(self) -> str:
        """14/12k · Nhận diện cách chạy lệnh root: 'su_c' | 'direct' (adbd uid=0) | 'su_0' | 'su_path:<bin>' | ''."""
        _, out = self._sh("su -c id", timeout=15)
        if "uid=0" in (out or ""):
            return "su_c"
        _, out0 = self._sh("id", timeout=10)
        if "uid=0" in (out0 or ""):
            return "direct"
        _, out2 = self._sh("su 0 id", timeout=10)
        if "uid=0" in (out2 or ""):
            return "su_0"
        probe = "; ".join(
            f"[ -x {p} ] && {p} -c id 2>/dev/null | grep -q uid=0 && echo SUPATH={p} && exit 0"
            for p in _SU_BIN_PATHS
        )
        _, out3 = self._sh(probe + "; true", timeout=15)
        m = re.search(r"SUPATH=(\S+)", out3 or "")
        if m:
            return "su_path:" + m.group(1)
        return ""

    def _root_sh(self, inner_cmd: str, timeout: int = 30, mode: str = None):
        """Chạy lệnh shell bằng quyền root theo phương thức máy hỗ trợ."""
        m = mode or self._root_mode()
        if m == "direct":
            return self._sh(inner_cmd, timeout=timeout)
        if m == "su_0":
            return self._sh(f"su 0 sh -c {shlex.quote(inner_cmd)}", timeout=timeout)
        if m.startswith("su_path:"):
            sb = m.split(":", 1)[1]
            return self._sh(f"{sb} -c {shlex.quote(inner_cmd)}", timeout=timeout)
        return self._sh(f"su -c {shlex.quote(inner_cmd)}", timeout=timeout)

    def _detect_root_kind(self, mode: str = None) -> str:
        """14/12k · Nhận diện hệ root đang chạy: 'magisk' | 'ksu' | 'apatch' | 'su_other' | 'none'."""
        m = mode if mode is not None else self._root_mode()
        if not m:
            return "none"
        _, o = self._root_sh(
            "if command -v magisk >/dev/null 2>&1 || [ -d /data/adb/magisk ]; then echo RK=magisk; "
            "elif command -v ksud >/dev/null 2>&1 || [ -d /data/adb/ksu ]; then echo RK=ksu; "
            "elif command -v apd >/dev/null 2>&1 || [ -d /data/adb/ap ]; then echo RK=apatch; "
            "else echo RK=su_other; fi",
            timeout=15,
            mode=m,
        )
        mt = re.search(r"RK=(\w+)", o or "")
        return mt.group(1) if mt else "magisk"

    def _resolve_board(self) -> str:
        _, out = self._sh("echo $(getprop ro.board.platform) $(getprop ro.product.board) $(getprop ro.boot.hardware)", timeout=10)
        for tok in (out or "").split():
            if tok.strip():
                return tok.strip()
        return ""

    def has_root(self) -> bool:
        """Kiểm tra quyền root (su -c id, adbd uid=0, hoặc su 0 id)."""
        return bool(self._root_mode())

    def magisk_up(self) -> bool:
        """Kiểm tra daemon `magiskd` đang chạy qua `ps -A`."""
        _, out = self._sh("ps -A", timeout=15)
        return bool(re.search(r"\bmagiskd\b", out))

    def root_state(self) -> str:
        """Trạng thái root của máy: 'root' | 'magisk_no_root' | 'none' | 'unknown'.
        05/12 (Claude): adb chập chờn / máy đang khởi động → 'unknown' (KHÔNG coi là chưa root — tránh đem máy đã root đi nạp lại).
        14/12o: Nhận diện thêm Magisk đã ẩn gói / init.svc.magiskd."""
        code, out = self._sh("echo cbok", timeout=10)
        if code != 0 or "cbok" not in out:
            return "unknown"
        if self.has_root():
            return "root"
        code, out = self._sh("pm path com.topjohnwu.magisk", timeout=15)
        if "package:" in (out or "") or self.magisk_up():
            return "magisk_no_root"
        _, out_m = self._sh(
            "echo SVC=$(getprop init.svc.magiskd); "
            "[ -e /data/adb/magisk ] || [ -e /data/adb/cb_magisk_bak.apk ] && echo MAGDIR=1",
            timeout=10,
        )
        if "SVC=running" in (out_m or "") or "MAGDIR=1" in (out_m or ""):
            return "magisk_no_root"
        _, ps = self._sh("ps -A", timeout=15)
        if not re.search(r"\bsystem_server\b", ps or ""):
            return "unknown"                     # chưa đọc được danh sách tiến trình (Android chưa lên hẳn) → chưa kết luận
        return "none"

    def probe_hw_identity(self) -> dict:
        """14/12o · #179/#181/#182: Đọc phần cứng thật (/proc/cmdline + props) kể cả khi ROM Box P30 giả model/bootloader."""
        cmd = (
            "echo MODEL=$(getprop ro.product.model); "
            "echo EM_MODEL=$(getprop ro.boot.em.model); "
            "echo BOARD=$(getprop ro.board.platform); "
            "echo PBOARD=$(getprop ro.product.board); "
            "echo RHW=$(getprop ro.hardware); "
            "echo BL=$(getprop ro.boot.bootloader); "
            "echo BBL=$(getprop ro.bootloader); "
            "echo FP=$(getprop ro.build.fingerprint); "
            "echo REL=$(getprop ro.build.version.release); "
            "echo VB=$(getprop ro.boot.verifiedbootstate); "
            "echo FL=$(getprop ro.boot.flash.locked); "
            "echo OEM=$(getprop sys.oem_unlock_allowed); "
            "echo DBG=$(getprop ro.debuggable); "
            "echo TAGS=$(getprop ro.build.tags); "
            "echo TYPE=$(getprop ro.build.type); "
            "echo ABI=$(getprop ro.product.cpu.abi); "
            "echo SLOT=$(getprop ro.boot.slot_suffix); "
            "echo DT_MODEL=$(tr '\\0' ' ' </proc/device-tree/model 2>/dev/null || tr '\\0' ' ' </sys/firmware/devicetree/base/model 2>/dev/null); "
            "echo VDEV=$(getprop ro.product.vendor.device); "
            "echo CMDLINE=$(cat /proc/cmdline 2>/dev/null | tr '\\n' ' ')"
        )
        _, out = self._sh(cmd, timeout=15)
        kv = {}
        for ln in (out or "").splitlines():
            if "=" in ln:
                k, v = ln.split("=", 1)
                kv[k.strip()] = v.strip()
        hw = parse_cmdline_hw(
            kv.get("CMDLINE", ""),
            {
                "ro.product.model": kv.get("MODEL", ""),
                "ro.boot.em.model": kv.get("EM_MODEL", ""),
                "ro.board.platform": kv.get("BOARD", ""),
                "ro.product.board": kv.get("PBOARD", ""),
                "dt_model": kv.get("DT_MODEL", ""),
                "ro.product.vendor.device": kv.get("VDEV", ""),
                "ro.hardware": kv.get("RHW", ""),
                "ro.boot.bootloader": kv.get("BL", ""),
                "ro.bootloader": kv.get("BBL", ""),
                "ro.build.fingerprint": kv.get("FP", ""),
                "ro.build.version.release": kv.get("REL", ""),
            },
        )
        hw.update({
            "verified_boot": kv.get("VB", ""),
            "flash_locked": kv.get("FL", ""),
            "oem_unlock": kv.get("OEM", ""),
            "debuggable": kv.get("DBG", ""),
            "build_tags": kv.get("TAGS", ""),
            "build_type": kv.get("TYPE", ""),
            "abi": kv.get("ABI", ""),
            "slot_suffix": kv.get("SLOT", ""),
        })
        return hw

    def patch_boot_with_magisk(self, magisk_apk: str, push_fn, pull_fn=None, backup_dir: str = "") -> dict:
        """14/12o · #179/#182: Tự vá & nạp trực tiếp phân vùng boot/recovery bằng Magisk ngay trên thiết bị khi có adbd uid=0 (adb root hoặc TWRP).
        Không cần Odin, không cần file ROM gốc trong kho-rom, chạy được ngay cả trên máy Box P30 đã sửa model giả (VD Armor-Pad-3-Pro / exynos9810)."""
        if not magisk_apk or not os.path.isfile(magisk_apk):
            return {"ok": False, "msg": "Thiếu file Magisk.apk hợp lệ để vá phân vùng boot."}
        if not callable(push_fn):
            return {"ok": False, "msg": "Thiếu hàm push_fn để đẩy Magisk.apk lên máy."}
        rm = self._root_mode()
        if not rm:
            return {"ok": False, "msg": "Thiết bị chưa có quyền root shell (adbd uid=0 hoặc su) để vá boot trực tiếp."}
        hw = self.probe_hw_identity()
        abi = (hw.get("abi") or "arm64-v8a").strip()
        abi_dir = "arm64-v8a" if "64" in abi else "armeabi-v7a"
        rec_mode = bool(hw.get("recovery_mode"))
        slot = (hw.get("slot_suffix") or "").strip()
        part_base = "recovery" if rec_mode else "boot"
        cands = []
        for nm in (part_base + slot, part_base.upper() + slot, part_base, part_base.upper()):
            if nm and nm not in cands:
                cands.append(nm)
        find_blk = (
            "BLK=''; "
            f"for n in {' '.join(cands)}; do "
            "  for p in /dev/block/by-name/$n /dev/block/bootdevice/by-name/$n /dev/block/platform/*/by-name/$n /dev/block/platform/*/*/by-name/$n; do "
            "    if [ -e \"$p\" ]; then BLK=\"$p\"; break 2; fi; "
            "  done; "
            "done; "
            "echo BLK=$BLK; "
            "[ -n \"$BLK\" ] && echo BLKSZ=$(blockdev --getsize64 \"$BLK\" 2>/dev/null || echo 0)"
        )
        _, bo = self._root_sh(find_blk, timeout=20, mode=rm)
        m_blk = re.search(r"BLK=(\S+)", bo or "")
        blk = m_blk.group(1).strip() if m_blk else ""
        m_sz = re.search(r"BLKSZ=(\d+)", bo or "")
        blk_sz = int(m_sz.group(1)) if m_sz else 0
        if not blk:
            return {"ok": False, "msg": f"Không tìm thấy phân vùng {part_base} trên máy (board={hw.get('board') or '?'})."}

        work = "/data/local/tmp/cb_magisk_patch"
        orig_img = f"/data/local/tmp/cb_orig_{part_base}.img"
        rapk = f"{work}/Magisk.apk"
        self._root_sh(f"rm -rf {work} && mkdir -p {work}", timeout=15, mode=rm)
        _, dump_o = self._root_sh(
            f"dd if={shlex.quote(blk)} of={orig_img} bs=4096 2>&1 && sync && "
            f"SZ=$(wc -c < {orig_img} 2>/dev/null || echo 0); echo DUMP_SZ=$SZ; "
            f"head -c 8 {orig_img} 2>/dev/null | tr -cd 'A-Za-z!' && echo ''",
            timeout=60,
            mode=rm,
        )
        m_dsz = re.search(r"DUMP_SZ=(\d+)", dump_o or "")
        dump_sz = int(m_dsz.group(1)) if m_dsz else 0
        if dump_sz < 4 * 1024 * 1024 or "ANDROID!" not in (dump_o or ""):
            return {"ok": False, "msg": f"Không đọc được ảnh {part_base} hợp lệ từ {blk} (size={dump_sz})."}
        if callable(pull_fn) and backup_dir:
            try:
                os.makedirs(backup_dir, exist_ok=True)
                pull_fn(orig_img, os.path.join(backup_dir, f"orig_{part_base}_{int(time.time())}.img"), 60)
            except Exception:
                pass

        try:
            push_fn(magisk_apk, rapk, 90)
        except Exception as e:
            return {"ok": False, "msg": f"Đẩy Magisk.apk lên máy lỗi: {e}"}

        rec_env = "true" if rec_mode else "false"
        patch_cmd = (
            f"cd {work} || exit 1; "
            f"unzip -o -j {rapk} 'assets/*' 'lib/{abi_dir}/*' -d {work} >/dev/null 2>&1 || "
            f"busybox unzip -o -j {rapk} 'assets/*' 'lib/{abi_dir}/*' -d {work} >/dev/null 2>&1; "
            "for f in libmagiskboot.so libmagiskinit.so libmagisk.so libmagiskpolicy.so libmagisk64.so libmagisk32.so; do "
            "  [ -f \"$f\" ] && chmod 755 \"$f\"; "
            "done; "
            "[ -f libmagiskboot.so ] && cp -f libmagiskboot.so magiskboot && chmod 755 magiskboot; "
            "[ -f libmagiskinit.so ] && cp -f libmagiskinit.so magiskinit && chmod 755 magiskinit; "
            "[ -f libmagisk.so ] && cp -f libmagisk.so magisk64 && chmod 755 magisk64; "
            "[ -f libmagisk64.so ] && cp -f libmagisk64.so magisk64 && chmod 755 magisk64; "
            "[ -f libmagisk32.so ] && cp -f libmagisk32.so magisk32 && chmod 755 magisk32; "
            "[ -f libmagiskpolicy.so ] && cp -f libmagiskpolicy.so magiskpolicy && chmod 755 magiskpolicy; "
            "if [ ! -x ./magiskboot ] || [ ! -f ./boot_patch.sh ]; then echo PATCH_MISSING_TOOLS; exit 2; fi; "
            f"KEEPVERITY=true KEEPFORCEENCRYPT=true RECOVERYMODE={rec_env} sh ./boot_patch.sh {orig_img} 2>&1; "
            "RC=$?; echo PATCH_RC=$RC; "
            "if [ -f new-boot.img ]; then "
            "  NSZ=$(wc -c < new-boot.img 2>/dev/null || echo 0); echo NEW_SZ=$NSZ; "
            "  head -c 8 new-boot.img 2>/dev/null | tr -cd 'A-Za-z!' && echo ''; "
            "fi"
        )
        _, po = self._root_sh(patch_cmd, timeout=120, mode=rm)
        if "PATCH_MISSING_TOOLS" in (po or ""):
            return {"ok": False, "msg": "Không giải nén được magiskboot/boot_patch.sh từ Magisk.apk (thiếu unzip trên máy)."}
        m_nsz = re.search(r"NEW_SZ=(\d+)", po or "")
        new_sz = int(m_nsz.group(1)) if m_nsz else 0
        if new_sz < 4 * 1024 * 1024 or "ANDROID!" not in (po or ""):
            tail = (po or "").strip().splitlines()[-3:]
            return {"ok": False, "msg": f"Vá {part_base} bằng Magisk thất bại (size={new_sz}): {' | '.join(tail)[:200]}"}
        if blk_sz > 0 and new_sz > blk_sz:
            return {"ok": False, "msg": f"Ảnh vá ({new_sz} B) vượt kích thước phân vùng {blk} ({blk_sz} B) — dừng để bảo vệ máy."}

        _, fo = self._root_sh(
            f"dd if={work}/new-boot.img of={shlex.quote(blk)} bs=4096 2>&1 && sync && echo FLASH_OK",
            timeout=90,
            mode=rm,
        )
        if "FLASH_OK" not in (fo or ""):
            return {"ok": False, "msg": f"Ghi ảnh Magisk vào {blk} lỗi: {(fo or '')[-180:]}"}
        # Cài app Magisk APK để magiskd khởi tạo database sạch sau khi khởi động lại
        try:
            self._sh(f"pm install -r -g {rapk} 2>/dev/null || true", timeout=60)
        except Exception:
            pass
        # 15/12e · #190: Cài sẵn cb_lan_adb + service.d/cb_lan_boot.sh + cb_integrity.sh TRƯỚC khi reboot
        # để máy Box P30 chạy thuần LAN tự mở lại cổng ADB 5555 ngay ở lần khởi động Magisk đầu tiên (không mất mạng LAN!)
        try:
            lan_boot_sh = (
                "#!/system/bin/sh\n"
                "# cb_lan_boot 15.12e (CloudBlue) - mo san cong ADB LAN 5555 ngay lan boot Magisk dau tien\n"
                "i=0; while [ \"$(getprop sys.boot_completed)\" != \"1\" ] && [ $i -lt 90 ]; do sleep 1; i=$((i+1)); done\n"
                "setprop persist.adb.tcp.port 5555 2>/dev/null\n"
                "setprop service.adb.tcp.port 5555 2>/dev/null\n"
                "stop adbd 2>/dev/null; start adbd 2>/dev/null\n"
                "exit 0\n"
            )
            b64_lb = base64.b64encode(lan_boot_sh.encode("utf-8")).decode("ascii")
            self._root_sh(
                "mkdir -p /data/adb/service.d /data/adb/post-fs-data.d && "
                "echo 5555 > /data/adb/cb_lan_adb && "
                f"echo {b64_lb} | base64 -d > /data/adb/service.d/cb_lan_boot.sh && "
                "chmod 755 /data/adb/service.d/cb_lan_boot.sh && "
                "setprop persist.adb.tcp.port 5555 2>/dev/null; true",
                timeout=20,
                mode=rm,
            )
            self.install_integrity_props(force=True, root_mode=rm)
        except Exception:
            pass
        self._root_sh(f"rm -rf {work}", timeout=15, mode=rm)
        return {
            "ok": True,
            "part": part_base,
            "block": blk,
            "recovery_reboot": rec_mode,
            "msg": f"✅ Đã vá & nạp Magisk trực tiếp vào phân vùng {part_base} ({blk}) — cần khởi động lại" + (" qua Recovery" if rec_mode else "") + " để kích hoạt root!",
        }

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

    def _magisk_lockdown(self, clear_policies: bool = True):
        """05/12 · B0 + F: khoá Magisk chỉ cho ADB (root_access=2), tự từ chối app (su_auto_response=1), xoá policies app + bỏ tự đồng ý trong prefs."""
        c0, o0 = self._sh("su -c 'command -v magisk'", timeout=15)
        if _magisk_missing_out(c0, o0) or (c0 != 0 and not o0.strip()):
            self.log("[realphone] không có lệnh magisk — bỏ qua khoá Magisk")
            return False, "không có lệnh magisk để khoá bảo mật root"
        if clear_policies:
            self._sh(_magisk_sql_cmd("DELETE FROM policies WHERE uid >= 10000"), timeout=15)
        c1, o1 = self._sh(
            _magisk_sql_cmd(f"REPLACE INTO settings (key,value) VALUES('root_access',{MAGISK_ROOT_ADB_ONLY})"),
            timeout=15,
        )
        c2, o2 = self._sh(
            _magisk_sql_cmd(f"REPLACE INTO settings (key,value) VALUES('su_auto_response',{MAGISK_SU_AUTO_DENY})"),
            timeout=15,
        )
        try:                                       # 05/12 · F: prefs app Magisk về "1" (tự từ chối) — bỏ root toàn máy của khách trước
            import realtools as _rt
            self._sh(_rt.build_magisk_autoresp_cmd(False), timeout=20)
        except Exception as e:
            self.log(f"[realphone] chưa đặt lại prefs Magisk (tự từ chối): {e!r}")
        if _magisk_missing_out(c1, o1) or _magisk_missing_out(c2, o2):
            return False, "không có lệnh magisk để khoá bảo mật root"
        return True, ""

    def _cb_dpi_default(self) -> int:
        _, out = self._sh("settings get global cb_dpi_default")
        s = (out or "").strip()
        if s.isdigit():
            v = int(s)
            if 72 <= v <= 640:
                return v
        return 0

    def guard_status(self) -> dict:
        """05/12 · cbguard đang chạy không + bản nào (cần root)."""
        _, out = self._sh(
            f"su -c 'p=$(cat {GUARD_PID} 2>/dev/null); [ -n \"$p\" ] && grep -q cbguard /proc/$p/cmdline 2>/dev/null && echo GUARD_OK; "
            f"head -n 2 {GUARD_DEV} 2>/dev/null | grep -o \"cbguard [0-9][0-9A-Za-z.]*\"; "
            f"grep -m1 \"^PCT=\" {GUARD_DEV} 2>/dev/null; grep -m1 \"^NBP=\" {GUARD_DEV} 2>/dev/null; "
            f"grep -m1 \"^PG=\" {GUARD_DEV} 2>/dev/null; grep -m1 \"^BAT=\" {GUARD_DEV} 2>/dev/null; "
            f"grep -m1 \"^AOM=\" {GUARD_DEV} 2>/dev/null; grep -m1 \"^AOP=\" {GUARD_DEV} 2>/dev/null; "
            f"grep -m1 \"^AOD=\" {GUARD_DEV} 2>/dev/null; "
            f"grep -m1 \"^RAMM=\" {GUARD_DEV} 2>/dev/null; grep -m1 \"^RKP=\" {GUARD_DEV} 2>/dev/null; "
            f"grep -m1 \"^RAO=\" {GUARD_DEV} 2>/dev/null; "
            f"[ -f {GUARD_AOS} ] && echo AO_RUN; [ -f {GUARD_AOH} ] && echo AO_HID; "
            f"echo \"AOV=$(getprop init.svc.adbd)|$(getprop sys.usb.config)|$(getprop sys.usb.state)|$(getprop persist.sys.usb.config)|$(getprop service.adb.tcp.port)|$(getprop persist.adb.tcp.port)|$(settings get global adb_enabled 2>/dev/null)|$(settings get global adb_wifi_enabled 2>/dev/null)|$(settings get global development_settings_enabled 2>/dev/null)\"; "
            f"echo GUARD_ST'",
            timeout=15,
        )
        return parse_guard_status(out)

    def power_state(self) -> dict:
        """21.12r9 · #52 #53: đọc trạng thái nguồn (bo không pin / lý do khởi động / trần tự học cbguard.nb)."""
        _, out = self._sh(
            f"su -c 'bt=; read bt < /sys/class/power_supply/battery/temp 2>/dev/null; echo \"BT=$bt\"; "
            f"echo \"LCD=$(grep -o \"lcdtype=[^ ]*\" /proc/cmdline 2>/dev/null)\"; "
            f"rr=; read rr < /proc/reset_reason 2>/dev/null; echo \"RR=$rr\"; "
            f"nb=; read nb < {GUARD_NB} 2>/dev/null; echo \"NB=$nb\"; "
            f"pc=$(grep -m1 \"^PCT=\" {GUARD_DEV} 2>/dev/null); echo \"PCT=${{pc#PCT=}}\"; echo PW_END'",
            timeout=15,
        )
        return parse_power_state(out)

    def install_guard(self, perf_pct=None, model: str = "", nobat_pct=None, page_lock=None, bat_full=None) -> bool:
        """05/12 · Cài / cập nhật cbguard vào Magisk service.d rồi chạy ngay (tách khỏi phiên adb). Đã đúng bản + đang chạy → bỏ qua.
        22/12: kèm cbkeep (canh app đang mở) — vòng canh 10 phút của cloudphoned / real_daemon tự cài lại nếu chết / khác bản."""
        ok = self._install_guard(perf_pct, model, nobat_pct, page_lock, bat_full)
        if ok:
            try:
                self.install_keep()
            except Exception as e:
                self.log(f"[realphone] cài cbkeep: {e}")
        return ok

    def _install_guard(self, perf_pct=None, model: str = "", nobat_pct=None, page_lock=None, bat_full=None) -> bool:
        if not GUARD_ON or not self.has_root():
            return False
        try:
            want_pct = max(50, min(100, int(PERF_PCT if perf_pct is None else perf_pct)))
        except (TypeError, ValueError):
            want_pct = 85
        try:
            want_nb = max(NOBAT_MIN, min(100, int(NOBAT_PCT if nobat_pct is None else nobat_pct)))
        except (TypeError, ValueError):
            want_nb = 60
        want_pg = 1 if (PAGE_LOCK if page_lock is None else bool(page_lock)) else 0
        want_bat = _bat_mode(bat_full)
        st = self.guard_status()
        self.last_guard = st
        if self.adb_off is None and st.get("read") is False:
            self.log("[realphone] chưa đọc được trạng thái cbguard — bỏ qua để không ghi đè chế độ tắt ADB")
            return False
        want_ao = st.get("ao", 0) if self.adb_off is None else adb_off_mode(self.adb_off)
        want_ap = (st.get("aop", "") if self.adb_off is None else adb_off_pkgs(self.adb_off_pkgs)) if want_ao == 1 else ""
        want_aod = st.get("aod", 1) if self.adb_sach is None else adb_sach_mode(self.adb_sach)
        want_ram = st.get("ram", ram_on_mode(None)) if self.ram_on is None else ram_on_mode(self.ram_on)
        if not RAM_ON:
            want_ram = 0
        want_rk = st.get("rkp", "") if self.ram_on is None else adb_off_pkgs(self.ram_keep)
        want_rao = (st.get("rao", ram_swap_gb(None)) if self.ram_gb is None else ram_swap_gb(self.ram_gb)) if want_ram == 1 else 0
        if (st["alive"] and st["ver"] == GUARD_VER and st["pct"] == want_pct and st["nb"] == want_nb and st.get("pg") == want_pg
                and st.get("bat", want_bat) == want_bat and st.get("ao", want_ao) == want_ao and st.get("aop", want_ap) == want_ap
                and st.get("aod", want_aod) == want_aod
                and st.get("ram", want_ram) == want_ram and st.get("rkp", want_rk) == want_rk and st.get("rao", want_rao) == want_rao):
            return True
        model = model or self._resolve_model(self.model)
        body = guard_script(want_pct, model, want_nb, want_pg, want_bat, want_ao, want_ap, want_ram, want_rk, want_rao, want_aod)
        src = self._b64_in(base64.b64encode(body.encode("utf-8")).decode("ascii"))     # 30/12r3: dài quá mức Windows nhận thì tự gửi từng khúc
        if not src:
            self.log("[realphone] chưa gửi được cbguard vào máy (adb chập chờn) — lượt sau thử lại")
            return False
        _, out = self._sh(
            f"su -c 'mkdir -p /data/adb/service.d && {src} | base64 -d > {GUARD_DEV}.new && chmod 755 {GUARD_DEV}.new "
            f"&& mv -f {GUARD_DEV}.new {GUARD_DEV} && echo GW_OK'",
            timeout=30,
        )
        if "GW_OK" not in out:
            self.log(f"[realphone] chưa ghi được cbguard: {out.strip()[:120]}")
            return False
        self._sh(
            f"su -c 'for f in {GUARD_PID} {GUARD_WPID} {GUARD_LPID} {GUARD_RPID}; do p=$(cat $f 2>/dev/null); p=${{p%% *}}; [ -n \"$p\" ] && grep -q cbguard /proc/$p/cmdline 2>/dev/null && kill $p; done; "
            f"pkill -f \"SettingsActivity:[D]\" 2>/dev/null; "   # logcat mồ côi của vòng canh trang (tiến trình mẹ chết đột ngột) — [D] để không khớp chính dòng lệnh này
            f"rm -f {GUARD_PID} {GUARD_WPID} {GUARD_LPID} {GUARD_RPID} /data/adb/cbguard.pq; setsid sh {GUARD_DEV} </dev/null >/dev/null 2>&1 &'",
            timeout=20,
        )
        oem = parse_oem_state(self._sh(OEM_STATE_SH, timeout=20)[1])
        # 19/12r7 · #399: ROM gốc Samsung mà đặt lệnh cấm này là Android tắt « Mở khoá OEM » → lần khởi động sau máy chết. Gỡ luôn lệnh cũ.
        self._sh(f"su -c 'pm set-user-restriction no_factory_reset {0 if oem['stock'] else 1}'", timeout=20)
        if oem["stock"] and oem["s9"] and oem["bit"] == 0:
            self.log("[realphone] ⚠ " + OEM_REBOOT_MSG)
        for _ in range(6):
            self.last_guard = self.guard_status()
            if self.last_guard["alive"]:
                return True
            time.sleep(0.5)
        self.log("[realphone] cbguard chưa chạy sau khi cài")
        return False

    def _b64_in(self, b64: str) -> str:
        """30/12r3 · Trả về đoạn lệnh in chuỗi base64 `b64` BÊN TRONG máy (đặt trong su -c '…'). Ngắn → `echo <chuỗi>` như cũ; dài quá B64_ONE_MAX →
        gửi từng khúc (quyền root) vào 1 file tạm rồi `cat` file đó, đọc xong xoá. "" = gửi hỏng."""
        if len(b64) <= B64_ONE_MAX:
            return "echo " + b64
        tmp = f"/data/local/tmp/.cbup_{os.getpid()}_{threading.get_ident() % 100000}.b64"
        for i in range(0, len(b64), B64_PART):
            _, out = self._sh(f"su -c 'printf %s {b64[i:i + B64_PART]} {'>>' if i else '>'} {tmp} && echo UP_OK'", timeout=30)
            if "UP_OK" not in out:
                self._sh(f"su -c 'rm -f {tmp}'", timeout=15)
                return ""
        return f"{{ cat {tmp}; rm -f {tmp}; }}"

    def install_keep(self) -> bool:
        """22/12 · Cài / cập nhật cbkeep.sh vào /data/local/tmp + trình khởi động Magisk service.d rồi bật ngay."""
        if not self.has_root():
            return False
        _, st = self._sh(
            f"su -c '[ -f {KEEP_OFF} ] && echo K_OFF; "
            f"grep -qx \"CBKEEP_V={KEEP_V}\" {KEEP_DEV} 2>/dev/null && [ -f {KEEP_BOOT} ] && echo K_VER; "
            f"p=$(cat {KEEP_PID} 2>/dev/null); [ -n \"$p\" ] && kill -0 \"$p\" 2>/dev/null "
            f"&& tr \"\\0\" \" \" < \"/proc/$p/cmdline\" 2>/dev/null | grep -q cbkeep && echo K_RUN'",
            timeout=15,
        )
        if "K_OFF" in st:
            return False
        if "K_VER" in st and "K_RUN" in st:
            return True
        raw = CBKEEP_SH.encode("utf-8")
        src = self._b64_in(base64.b64encode(raw).decode("ascii"))
        if not src:
            self.log("[realphone] chưa gửi được cbkeep vào máy (adb chập chờn) — lượt sau thử lại")
            return False
        b64_boot = base64.b64encode(_KEEP_BOOT_SH.encode("utf-8")).decode("ascii")
        _, out = self._sh(
            f"su -c 'mkdir -p /data/adb/service.d /data/local/tmp "
            f"&& {src} | base64 -d > {KEEP_DEV}.new && [ $(wc -c < {KEEP_DEV}.new) -eq {len(raw)} ] && chmod 755 {KEEP_DEV}.new && mv -f {KEEP_DEV}.new {KEEP_DEV} "
            f"&& echo {b64_boot} | base64 -d > {KEEP_BOOT}.new && chmod 755 {KEEP_BOOT}.new && mv -f {KEEP_BOOT}.new {KEEP_BOOT} "
            f"&& echo KW_OK'",
            timeout=30,
        )
        if "KW_OK" not in out:
            self.log(f"[realphone] chưa ghi được cbkeep: {out.strip()[:120]}")
            return False
        self._sh(
            f"su -c 'p=$(cat {KEEP_PID} 2>/dev/null); [ -n \"$p\" ] && tr \"\\0\" \" \" < \"/proc/$p/cmdline\" 2>/dev/null | grep -q cbkeep && {{ kill -15 -\"$p\" 2>/dev/null || kill \"$p\" 2>/dev/null; }}; "
            f"rm -f {KEEP_PID}; setsid sh {KEEP_DEV} </dev/null >/dev/null 2>&1 &'",
            timeout=20,
        )
        return True

    def foreground_pkg(self) -> str:
        """01/01r6 · #164: Đọc tên gói app đang ở màn trước (mCurrentFocus / topResumedActivity). Không đọc được → ''."""
        _, out = self._sh(
            "dumpsys window 2>/dev/null | grep -E 'mCurrentFocus|mFocusedApp';"
            " dumpsys activity activities 2>/dev/null | grep -m1 -E 'topResumedActivity|mResumedActivity'",
            timeout=15,
        )
        return parse_foreground_pkg(out)

    def is_screen_on(self):
        """01/01r6 · #164: True nếu màn hình đang sáng (Awake), False nếu tắt (Asleep/Dozing), None nếu không đọc được."""
        _, out = self._sh(
            "dumpsys power 2>/dev/null | grep -E 'mWakefulness=|Display Power: state='",
            timeout=10,
        )
        s = str(out or "")
        if "mWakefulness=Awake" in s:
            return True
        if "mWakefulness=Asleep" in s or "mWakefulness=Dozing" in s:
            return False
        if "state=ON" in s:
            return True
        if "state=OFF" in s:
            return False
        return None

    def launcher_digest(self) -> str:
        """01/01r6 · #164: Đọc mã tệp (sha256 hoặc md5) của APK CloudBlue Home đang cài trên máy. Không đọc được → ''."""
        _, out = self._sh(
            f'p=$(pm path {LAUNCHER_PKG} 2>/dev/null </dev/null | head -n 1); '
            f'p=${{p#package:}}; '
            f'[ -n "$p" ] && {{ sha256sum "$p" 2>/dev/null || md5sum "$p" 2>/dev/null; }}',
            timeout=15,
        )
        return parse_digest(out)

    def launcher_perms(self) -> bool:
        """02/01r1 · #165: cấp cho CloudBlue Home 2 quyền « vẽ trên app khác » + « xem app đang mở » để hiện khung « RAM thật + RAM ảo » nổi trên CPU‑Z. Chạy lại bao nhiêu lần cũng được; không hiện gì, không đụng app / cài đặt của khách."""
        try:
            _, out = self._sh(
                f"cmd appops set {LAUNCHER_PKG} SYSTEM_ALERT_WINDOW allow </dev/null; "
                f"cmd appops set {LAUNCHER_PKG} GET_USAGE_STATS allow </dev/null; "
                f"cmd appops get {LAUNCHER_PKG} SYSTEM_ALERT_WINDOW </dev/null",
                timeout=15,
            )
            s = str(out or "").lower()
            return ("allow" in s) and ("error" not in s) and ("exception" not in s)
        except Exception:
            return False

    def ensure_launcher(self, launcher_apk=None, upgrade: bool = False) -> bool:
        """09/12: cài CloudBlue Home nếu chưa có. Samsung đời cũ (S7 Android 8) bật « Xác minh app qua USB » (Play Protect) →
        lệnh cài qua ADB treo chờ người bấm trên máy → tắt xác minh cho cài qua USB trước khi cài.
        01/01r6 · #164: upgrade=True → máy đã có mà mã tệp (digest) khác file APK trên máy chủ
        thì cài đè (self.install → `adb install -r`), đọc lại digest để chắc đã khớp; KHÔNG gỡ app, KHÔNG gửi phím Home,
        KHÔNG đổi màn chính đang đặt, KHÔNG đụng cài đặt của khách (cb_lang, cb_scale, cb_bg, thứ tự app)."""
        self._launcher_upgraded = False
        _, out_all = self._sh("pm list packages")
        installed = LAUNCHER_PKG in parse_pkgs(out_all)
        if installed:
            if not upgrade:
                return True
            want = launcher_digests(launcher_apk)
            if not want:
                return False
            cur = self.launcher_digest()
            if not cur:
                return False
            if cur in want:
                self._launcher_upgraded = False
                return True
            if not (launcher_apk and self.install):
                return False
            self._sh("settings put global verifier_verify_adb_installs 0")
            self._sh("settings put global package_verifier_enable 0")
            code, out = self.install(launcher_apk)
            self._sh("settings put global package_verifier_enable 1 2>/dev/null; true")
            new = self.launcher_digest()
            ok = bool(new) and new in want
            self._launcher_upgraded = ok
            self.log(
                f"[realphone] nâng CloudBlue Home: "
                f"{'xong' if ok else 'lỗi ' + str(out).strip()[:120]}"
            )
            if ok:
                self.launcher_perms()
            return ok
        if not (launcher_apk and self.install):
            return False
        self._sh("settings put global verifier_verify_adb_installs 0")
        self._sh("settings put global package_verifier_enable 0")
        code, out = self.install(launcher_apk)
        self._sh("settings put global package_verifier_enable 1 2>/dev/null; true")
        _, out_all = self._sh("pm list packages")
        ok = LAUNCHER_PKG in parse_pkgs(out_all)
        self.log(f"[realphone] cài CloudBlue Home: {'xong' if ok else 'lỗi ' + str(out).strip()[:120]}")
        if ok:
            self.launcher_cfg()                       # 09/12 (chủ 04:48 "chưa có ảnh nền"): ảnh nền CloudBlue ngay sau khi cài
            self.launcher_perms()
        return ok

    def ensure_gsfid(self, gsfid_apk=None, min_code=None) -> bool:
        """#245/#247: Cài hoặc nâng cấp app trợ giúp đọc mã GSF (vn.cloudblue.gsfid) nếu máy chưa có
        hoặc versionCode đang cài thấp hơn bản trên máy chủ (dùng self.install → `adb install -r`)."""
        want_code = 0
        if min_code is not None:
            try:
                want_code = int(min_code)
            except (TypeError, ValueError):
                want_code = 0
        elif gsfid_apk:
            try:
                jp = os.path.join(os.path.dirname(os.path.abspath(str(gsfid_apk))), "cbgsfid.json")
                with open(jp, encoding="utf-8") as fh:
                    meta = json.load(fh)
                if isinstance(meta, dict):
                    want_code = int(meta.get("code") or 0)
            except Exception:
                want_code = 0
        _, out_all = self._sh("pm list packages")
        installed = GSFID_PKG in parse_pkgs(out_all)
        if installed:
            if want_code <= 0:
                return True
            _, out_dp = self._sh(f"dumpsys package {GSFID_PKG}", timeout=15)
            cur_code = parse_pkg_version_code(out_dp)
            if cur_code >= want_code:
                return True
        if not (gsfid_apk and self.install):
            return installed
        self._sh("settings put global verifier_verify_adb_installs 0")
        self._sh("settings put global package_verifier_enable 0")
        _, out = self.install(gsfid_apk)
        self._sh("settings put global package_verifier_enable 1 2>/dev/null; true")   # trả lại Play Protect quét app sau khi cài
        _, out_after = self._sh("pm list packages")
        ok = GSFID_PKG in parse_pkgs(out_after)
        self.log(f"[realphone] cài {GSFID_PKG}: {'xong' if ok else 'lỗi ' + str(out).strip()[:120]}")
        return ok

    def launcher_cfg(self):
        """CloudBlue Home: tiếng Việt + nền « Ảnh CloudBlue » (cb_bg 0; mặc định của app là hình nền máy = ảnh Samsung)."""
        self._sh(f"am broadcast -a vn.cloudblue.launcher.CFG -n '{LAUNCHER_PKG}/.Home$Cfg' --es cb_lang vi --ei cb_bg 0")

    def extra_visible_apps(self) -> list:
        """09/12 (chủ 04:49 "dọn tất cả app chỉ giữ Chrome và CH Play"): app HỆ THỐNG + app nhà máy cài kèm còn biểu tượng trên máy mà chưa tắt
        (trừ Chrome, CH Play, CloudBlue Home, gói hệ thống không được đụng và 17/12r2 · #210: KHÔNG BAO GIỜ tắt app khách / chủ shop cài)."""
        _, out_launch = self._sh(
            "cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER"
        )
        _, out_all = self._sh("pm list packages")
        _, out_dis = self._sh("pm list packages -d")
        launch_pkgs = parse_launcher_pkgs(out_launch)
        dis_pkgs = parse_pkgs(out_dis)
        third = self._third_keep(launcher_pkgs=launch_pkgs, dis_pkgs=dis_pkgs)
        if third is None:
            return []
        shown = set(launch_pkgs)                                 # 19/12 #381: chỉ tính app CÓ biểu tượng (game.gos không có, Samsung tự bật lại hoài → báo oan)
        return [p for p in plan_disable(
            launch_pkgs,
            parse_pkgs(out_all),
            dis_pkgs,
            third_pkgs=third,
        ) if p in shown]

    def _third_keep(self, launcher_pkgs=None, dis_pkgs=None):
        """20/12r1 + 21/12r7: app khách / chủ shop cài (`pm list packages -3` trừ app nhà máy cài kèm —
        gồm cả app nhà máy bị CH Play cập nhật sang `base.apk` có `firstInstallTime` năm 2008/2009) — không bao giờ tắt / ẩn.
        Đọc hỏng (adb chập chờn) → None: nơi gọi phải bỏ qua lượt này, không được coi là « không có app khách »."""
        c1, o1 = self._sh("pm list packages -3")
        if c1 != 0:
            return None
        _, o2 = self._sh("pm list packages -3 -f")
        third = set(parse_pkgs(o1))
        preload = set(parse_preload_pkgs(o2))
        base_pkgs = (set(parse_base_apk_pkgs(o2)) & third) - preload
        if base_pkgs:
            if launcher_pkgs is None:
                _, o_l = self._sh("cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER")
                lset = set(parse_launcher_pkgs(o_l))
            else:
                lset = set(launcher_pkgs)
            if dis_pkgs is None:
                _, o_d = self._sh("pm list packages -d")
                dset = set(parse_pkgs(o_d))
            else:
                dset = set(dis_pkgs)
            cand = sorted(p for p in base_pkgs if p in lset and p not in dset)
            if cand:
                preload |= detect_factory_base_pkgs(
                    self._sh, cand, cache=self._factory_cache, serial=self.serial
                )
        return sorted(third - preload)

    def hide_extra_apps(self) -> dict:
        """Tắt (pm disable-user) mọi app có biểu tượng trừ Chrome + CH Play (+ gói hệ thống); có root thì ẩn luôn biểu tượng Magisk, Cài đặt, Files, SAI.
        Không gỡ, không xoá dữ liệu — bật lại được bằng pm enable. Trả {disabled, hidden_icons, failed}."""
        disabled, failed = [], []
        for pkg in self.extra_visible_apps():
            code, out = self._sh(f"pm disable-user --user 0 {pkg}")
            if code == 0 and "Failure" not in out and "Exception" not in out:
                disabled.append(pkg)
            else:
                failed.append(pkg)
                self.log(f"[realphone] không tắt được {pkg}: {out.strip()[:80]}")
        shown = self.show_icons()
        hidden_icons = self.hide_icons()
        self.ensure_apk_installer()
        return {"disabled": disabled, "hidden_icons": hidden_icons, "shown_icons": shown, "failed": failed}

    def hide_icons(self) -> list:
        """09/12d + 20/12r1: ẩn BIỂU TƯỢNG của app không được tắt cả gói (Magisk, Cài đặt, Files, SAI, KT WiFi Manager…). Cần root; không root → bỏ qua.
        Cài đặt: ẩn xong mà lệnh mở Cài đặt của Android không chạy nữa (đời máy dùng chung 1 cửa) → bật lại ngay."""
        if not self.has_root():
            return []
        _, out = self._sh("cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER")
        third = self._third_keep(launcher_pkgs=parse_launcher_pkgs(out))
        if third is None:
            return []
        done = []
        for comp in plan_icon_hide(parse_launcher_comps(out), third):
            c_sh = comp.replace("$", "\\$")
            code, o = self._sh(f"su -c 'pm disable {c_sh}'", timeout=20)
            if not (code == 0 and "disabled" in o.lower() and "exception" not in o.lower()):
                self.log(f"[realphone] không ẩn được biểu tượng {comp}: {o.strip()[:80]}")
                continue
            if comp.startswith("com.android.settings/"):
                _, rs = self._sh("cmd package resolve-activity --brief -a android.settings.SETTINGS")
                if "com.android.settings/" not in rs:
                    self._sh(f"su -c 'pm enable {c_sh}'", timeout=20)
                    self.log("[realphone] máy này ẩn biểu tượng Cài đặt thì mất luôn lối vào Cài đặt → giữ lại")
                    continue
            done.append(comp)
        if done:
            names = " ".join(c.replace("$", "\\$") for c in done)
            self._sh(f"su -c 'for c in {names}; do echo $c >> {ICONS_OFF_F}; done'", timeout=15)
        return done

    def restore_icons(self) -> int:
        """20/12r1: bật lại mọi biểu tượng hide_icons đã ẩn (admin TẮT HẲN máy / đem máy đi). Cần root."""
        if not self.has_root():
            return 0
        _, out = self._sh(f"su -c 'cat {ICONS_OFF_F} 2>/dev/null'", timeout=15)
        comps = parse_launcher_comps(out)
        for comp in comps:
            self._sh("su -c 'pm enable " + comp.replace("$", "\\$") + "'", timeout=20)
        if comps:
            self._sh(f"su -c 'rm -f {ICONS_OFF_F}'", timeout=15)
        return len(comps)

    def show_icons(self) -> list:
        """09/12c: bật lại biểu tượng Magisk (bản 05/12 từng ẩn). Cần root; máy không có Magisk / không root → bỏ qua."""
        if not SHOW_ICON or not self.has_root():
            return []
        _, out_all = self._sh("pm list packages")
        all_pkgs = parse_pkgs(out_all)
        shown = []
        for comp in SHOW_ICON:
            if comp.split("/", 1)[0] not in all_pkgs:
                continue
            code, out = self._sh(f"su -c 'pm enable {comp}'", timeout=20)
            if code == 0 and "enabled" in out.lower() and "exception" not in out.lower():
                shown.append(comp)
        return shown

    def _get_sdk(self) -> int:
        """Đọc phiên bản Android SDK (ro.build.version.sdk) 1 lần / phiên và lưu đệm (0 = không đọc được)."""
        cached = getattr(self, "_sdk_cache", None)
        if cached is not None:
            return cached
        _, out = self._sh("getprop ro.build.version.sdk")
        m = re.search(r"\b(\d{2})\b", out or "")
        sdk = int(m.group(1)) if m else 0
        self._sdk_cache = sdk
        return sdk

    def lock_home(self, launcher_apk=None, go_home: bool = True) -> dict:
        """08/12 (Claude): ép màn chính = CloudBlue Home + tắt màn chính gốc (không cần root). Chạy lại nhiều lần vô hại:
        đã khoá đúng thì chỉ tốn 3 lệnh đọc. Trả {ok, changed: [..], home, why}.
        09/12: có launcher_apk mà máy chưa có CloudBlue Home → tự cài trước (trước đây báo « chưa cài » mãi).
        14/12f · #153: Android 10+ (SDK >= 29) GIỮ BẬT RECENTS_HOMES (và tự bật lại nếu từng bị tắt) để nút Đa nhiệm chạy bình thường,
        đồng thời khoá CloudBlue Home bằng set-home-activity + cmd role add-role-holder.
        15/12a · #184: go_home=False (máy ĐANG CÓ KHÁCH THUÊ) → nếu màn chính đã là CloudBlue thì trả ngay bằng 1 lệnh đọc nhẹ
        (không spam `pm list packages`), và TUYỆT ĐỐI không gửi `input keyevent 3` (HOME) tránh đá khách văng ra khỏi game!"""
        if launcher_apk:
            self.ensure_launcher(launcher_apk)
        if not go_home:
            home_fast = self._get_home()
            if home_fast.split("/", 1)[0] == LAUNCHER_PKG:
                return {"ok": True, "changed": [], "home": home_fast, "why": ""}
        _, out_all = self._sh("pm list packages")
        pk = set(parse_pkgs(out_all))
        _, out_d = self._sh("pm list packages -d")
        dis = set(parse_pkgs(out_d))
        changed = []
        if LAUNCHER_PKG not in pk:
            # chưa có CloudBlue Home → TUYỆT ĐỐI không để máy mất màn chính: bật lại màn chính gốc
            for p in STOCK_HOMES[:4]:
                if p in pk and p in dis:
                    self._sh(f"pm enable {p}")
                    changed.append("+" + p)
            return {"ok": False, "changed": changed, "home": self._get_home(), "why": "chưa cài CloudBlue Home"}
        if LAUNCHER_PKG in dis:
            self._sh(f"pm enable {LAUNCHER_PKG}")
            changed.append("+" + LAUNCHER_PKG)
        home = self._get_home()
        sdk = self._get_sdk() if (any(p in pk for p in RECENTS_HOMES) and (getattr(self, "_sdk_cache", None) is None)) else getattr(self, "_sdk_cache", 0)
        keep_recents = sdk >= 29
        re_enabled = []
        if keep_recents:
            for p in RECENTS_HOMES:
                if p in pk and p in dis:
                    code, out = self._sh(f"pm enable {p}")
                    if code == 0 and "Failure" not in out and "Exception" not in out:
                        re_enabled.append(p)
                        changed.append("+" + p)
                        dis.discard(p)
        if home.split("/", 1)[0] != LAUNCHER_PKG or re_enabled:
            self._sh(f"cmd package set-home-activity {LAUNCHER_HOME}")
            if keep_recents:
                self._sh(f"cmd role add-role-holder --user 0 android.app.role.HOME {LAUNCHER_PKG}")
            if home.split("/", 1)[0] != LAUNCHER_PKG:
                changed.append("home")
        newly = []
        to_disable = STOCK_HOMES_DISABLE if keep_recents else STOCK_HOMES
        for p in to_disable:
            if p in pk and p not in dis:
                code, out = self._sh(f"pm disable-user --user 0 {p}")
                if code == 0 and "Failure" not in out and "Exception" not in out:
                    newly.append(p)
                    changed.append("-" + p)
                else:
                    self.log(f"[realphone] khoá màn chính: không tắt được {p}: {out.strip()[:80]}")
        if changed:
            home = self._get_home()
            if home.split("/", 1)[0] != LAUNCHER_PKG:
                self._sh(f"cmd package set-home-activity {LAUNCHER_HOME}")
                if keep_recents:
                    self._sh(f"cmd role add-role-holder --user 0 android.app.role.HOME {LAUNCHER_PKG}")
                home = self._get_home()
        ok = home.split("/", 1)[0] == LAUNCHER_PKG
        if not ok and newly:
            for p in newly:                      # an toàn: không về được CloudBlue → trả lại màn chính gốc, không để máy đen màn
                self._sh(f"pm enable {p}")
            home = self._get_home()
        if changed:
            self.log(f"[realphone] 🔒 khoá màn chính CloudBlue: {' '.join(changed)} → {home or '?'}")
        if ok and go_home and (newly or re_enabled):
            self._sh("input keyevent 3")         # về màn chính CloudBlue ngay (chỉ khi máy rảnh; đang thuê go_home=False không đá khỏi game)
        return {"ok": ok, "changed": changed, "home": home, "why": "" if ok else "màn chính chưa về CloudBlue"}

    def unlock_home(self) -> bool:
        """08/12 (Claude): bật lại màn chính gốc (admin TẮT HẲN máy / đem máy đi)."""
        _, out_d = self._sh("pm list packages -d")
        dis = set(parse_pkgs(out_d))
        for p in STOCK_HOMES[:4]:
            if p in dis:
                self._sh(f"pm enable {p}")
        self.restore_icons()
        return True

    def remove_guard(self) -> bool:
        """05/12 · Gỡ cbguard (admin cần TẮT HẲN máy / đem máy đi) + bỏ chặn khôi phục gốc. 22/12: gỡ luôn cbkeep."""
        if not self.has_root():
            return False
        try:
            self.remove_keep()
        except Exception as e:
            self.log(f"[realphone] gỡ cbkeep: {e}")
        # tắt cbguard trước, rồi chạy 1 vòng bản 100% + PG=0 (CBG_ONCE) để trả CPU / GPU về xung gốc và mở lại mục Cài đặt — không thì máy kẹt tới lần khởi động lại sau
        # 26/12r1 · #71: vòng đó chạy BAT=0 → đang ghim pin (có mốc cbguard.bat) thì dumpsys battery reset, trả lại số pin thật
        # 01/01r1 · #151: vòng đó chạy AOM=0 → đang tắt Gỡ lỗi USB (có mốc cbguard.aos) thì dừng adbd riêng và bật lại Gỡ lỗi USB như cũ
        # 01/01r3 · #152: trả lại thông số nhân (cbguard.sq) nếu --ram đang dở tay, gỡ cbram.sh và bật lại các gói trong sổ GUARD_LITE
        src = self._b64_in(base64.b64encode(guard_script(100, "", page_lock=False, bat_full=0, ram=0).encode("utf-8")).decode("ascii")) or "true"
        tmp = "/data/local/tmp/cbg-uncap.sh"
        _, out = self._sh(
            f"su -c 'for f in {GUARD_PID} {GUARD_WPID} {GUARD_LPID} {GUARD_RPID}; do p=$(cat $f 2>/dev/null); p=${{p%% *}}; [ -n \"$p\" ] && grep -q cbguard /proc/$p/cmdline 2>/dev/null && kill $p; done; "
            f"[ -f /data/adb/cbguard.sq ] && {{ read a b < /data/adb/cbguard.sq; [ \"$a\" -ge 1000 ] && [ \"$b\" -ge 10 ] && {{ echo $a > /proc/sys/vm/extra_free_kbytes; echo $b > /proc/sys/vm/swappiness; }}; rm -f /data/adb/cbguard.sq; }}; "
            f"pkill -f \"SettingsActivity:[D]\" 2>/dev/null; "
            f"{src} | base64 -d > {tmp} && CBG_ONCE=1 sh {tmp} </dev/null >/dev/null 2>&1; "
            f"[ -f {GUARD_BAT} ] && dumpsys battery reset >/dev/null 2>&1; "
            f"swapoff {GUARD_RAMSW} >/dev/null 2>&1; "
            f"rm -f {tmp} {GUARD_PID} {GUARD_WPID} {GUARD_LPID} {GUARD_RPID} {GUARD_BAT} {GUARD_AOS} {GUARD_AOE} {GUARD_AOH} {GUARD_RAMBOOT} {GUARD_RAMSW} /data/adb/cbguard.fifo /data/adb/cbguard.pq /data/adb/cbguard.net /data/adb/cbguard.netrb /data/adb/cbguard.rv /data/adb/cbguard.rc /data/adb/cbguard.rs /data/adb/cbguard.rb /data/adb/cbguard.rt /data/adb/cbguard.sw {GUARD_DEV}; echo GR_OK'",
            timeout=60,
        )
        self._sh("su -c 'pm set-user-restriction no_factory_reset 0'", timeout=20)
        try:
            self.restore_lite()
        except Exception as e:
            self.log(f"[realphone] bật lại gói giữ RAM: {e}")
        return "GR_OK" in out

    def restore_lite(self) -> int:
        """01/01r3 · #152: bật lại đúng những gói cbguard đã tắt để giữ RAM (sổ GUARD_LITE) khi admin TẮT HẲN máy / đem máy đi. Trả số gói."""
        _, out = self._sh(f"su -c 'cat {GUARD_LITE} 2>/dev/null'", timeout=15)
        dis, un, comp = [], [], []
        seen_d, seen_u, seen_c = set(), set(), set()
        for raw in (out or "").splitlines():
            ln = raw.strip()
            if len(ln) < 4 or ln[1] != ":" or ln[0] not in ("d", "u", "c"):
                continue
            pkg = ln[2:]
            if ln[0] == "c":
                if not _LITE_COMP_RE.fullmatch(pkg):
                    continue
                if pkg not in seen_c:
                    seen_c.add(pkg)
                    comp.append(pkg)
                continue
            if len(pkg) > 120 or not _AO_PKG_RE.fullmatch(pkg):
                continue
            if ln[0] == "d":
                if pkg not in seen_d:
                    seen_d.add(pkg)
                    dis.append(pkg)
            else:
                if pkg not in seen_u:
                    seen_u.add(pkg)
                    un.append(pkg)
        if not dis and not un and not comp:
            return 0
        all_ok = True
        done = 0
        for i in range(0, len(dis), 12):
            batch = dis[i:i + 12]
            chunk = " ".join(batch)
            _, o = self._sh(f"su -c 'for p in {chunk}; do pm enable --user 0 $p; done >/dev/null 2>&1; echo RL_OK'", timeout=40)
            if "RL_OK" in o:
                done += len(batch)
            else:
                all_ok = False
        for i in range(0, len(un), 12):
            batch = un[i:i + 12]
            chunk = " ".join(batch)
            _, o = self._sh(f"su -c 'for p in {chunk}; do cmd package install-existing --user 0 $p; done >/dev/null 2>&1; echo RL_OK'", timeout=40)
            if "RL_OK" in o:
                done += len(batch)
            else:
                all_ok = False
        for i in range(0, len(comp), 12):
            batch = comp[i:i + 12]
            chunk = " ".join(f"'\\''{c}'\\''" if "$" in c else c for c in batch)
            _, o = self._sh(f"su -c 'for p in {chunk}; do pm enable \"$p\"; done >/dev/null 2>&1; echo RL_OK'", timeout=40)
            if "RL_OK" in o:
                done += len(batch)
            else:
                all_ok = False
        if all_ok:
            self._sh(f"su -c 'rm -f {GUARD_LITE}'", timeout=15)
        return done

    def remove_keep(self) -> bool:
        """22/12 · Gỡ cbkeep (dừng tiến trình + xoá script và trình khởi động Magisk service.d)."""
        if not self.has_root():
            return False
        _, out = self._sh(
            f"su -c 'p=$(cat {KEEP_PID} 2>/dev/null); [ -n \"$p\" ] && tr \"\\0\" \" \" < \"/proc/$p/cmdline\" 2>/dev/null | grep -q cbkeep && {{ kill -15 -\"$p\" 2>/dev/null || kill \"$p\" 2>/dev/null; }}; "
            f"rm -f {KEEP_PID} {KEEP_DEV} {KEEP_BOOT}; echo KR_OK'",
            timeout=20,
        )
        return "KR_OK" in out

    def mute(self, sdk: int = 0, mute_music: bool = True, full: bool = False, rented: bool = False) -> bool:
        """05/12c · H1: tắt toàn bộ loa + rung của máy thật (Android 8 / 10 / 12 / 15). Bỏ qua nếu MUTE_ON=False.
        15/12a · #184: rented=True (máy đang có khách chơi game) → chế độ nhẹ: chỉ kiểm `dumpsys audio` và chỉ chỉnh luồng loa nào thực sự > Min,
        và chỉ chặn rung cho gói người dùng (`pm list packages -3`, bỏ qua 350+ gói hệ thống) để không làm chớp thanh âm lượng / tắc ADB giữa trận."""
        if not MUTE_ON:
            return False
        s = int(sdk or 0)
        if s <= 0:
            _, out_sdk = self._sh("getprop ro.build.version.sdk", timeout=10)
            s = int(out_sdk.strip()) if (out_sdk or "").strip().isdigit() else 0
        rooted = self.has_root()
        if rented and not full:
            _, a_out = self._sh(SILENCE_DUMPSYS_CMD, timeout=15)
            plan = silence_plan(audio_streams_parse(a_out))
            if not mute_music:
                plan = [x for x in plan if x[0] != MUTE_STREAM_MUSIC]
            if plan:
                parts = []
                for sid, mn in plan:
                    if sid == MUTE_STREAM_MUSIC:
                        parts.append(f'pgrep -f "{SILENCE_PGREP_PAT}" >/dev/null 2>&1 || ({_vol_cmd_expr(s, str(sid), str(mn))})')
                    else:
                        parts.append(f"({_vol_cmd_expr(s, str(sid), str(mn))})")
                cmd_st = "; ".join(parts) + "; true"
                self._sh(f"su -c '{cmd_st}'" if rooted else cmd_st, timeout=20)
            c_vib3 = (
                "f=" + VIB_DONE_F + "; touch $f; "
                'for p in $(pm list packages -3 2>/dev/null | cut -d: -f2); do '
                '[ -n "$p" ] || continue; grep -qx "$p" $f 2>/dev/null && continue; '
                '{ cmd appops set "$p" VIBRATE ignore || appops set "$p" VIBRATE ignore; } >/dev/null 2>&1; echo "$p" >> $f; done; true'
            )
            self._sh(f"su -c '{c_vib3}'" if rooted else c_vib3, timeout=25)
            return True
        for cmd in mute_cmds(s, mute_music=mute_music, full=full):
            if rooted:
                self._sh(cmd, timeout=45)
            else:
                inner = cmd[7:-1] if cmd.startswith("su -c '") and cmd.endswith("'") else cmd
                self._sh(inner, timeout=45)
        return True

    def optimize_game_stability(self, sdk: int = 0) -> dict:
        """15/12a + 15/12d · #184/#190: Áp cấu hình chống văng game + làm sạch chống game chặn (an toàn cho cả máy đang thuê)."""
        s = int(sdk or 0)
        if s <= 0:
            try:
                s = self._get_sdk()
            except Exception:
                s = 0
        rooted = False
        try:
            rooted = self.has_root()
        except Exception:
            rooted = False
        cmds = game_stability_cmds(sdk=s, rooted=rooted)
        ran = 0
        for cmd in cmds:
            try:
                self._sh(cmd, timeout=25)
                ran += 1
            except Exception:
                pass
        ac = self.harden_game_anticheat(sdk=s, rooted=rooted)
        return {"ok": ran > 0, "ran": ran, "anticheat_ran": ac.get("ran", 0), "sdk": s, "rooted": rooted, "ver": REAL_GAME_STAB_VER}

    def harden_game_anticheat(self, sdk: int = 0, rooted: bool = None) -> dict:
        """15/12d · #190: Dọn sạch thư mục/cờ kích hoạt anti-cheat game trên máy thật (KHÔNG ngắt ADB/LAN/game đang chạy)."""
        if rooted is None:
            try:
                rooted = self.has_root()
            except Exception:
                rooted = False
        cmds = game_anticheat_hardening_cmds(sdk=sdk, rooted=bool(rooted))
        ran = 0
        for cmd in cmds:
            try:
                self._sh(cmd, timeout=25)
                ran += 1
            except Exception:
                pass
        return {"ok": ran > 0, "ran": ran, "rooted": bool(rooted), "ver": REAL_GAME_STAB_VER}

    def deep_anti_cheat_diag(self) -> dict:
        """15/12d · #190: Chẩn đoán sâu CHỈ ĐỌC tình trạng ROM Box P30 / anti-cheat / Play Integrity / tài khoản / gói cài trên máy thật."""
        cmd = (
            "echo ===ID===; id 2>/dev/null; "
            "echo ===UNAME===; uname -a 2>/dev/null; "
            "echo ===SELINUX===; getenforce 2>/dev/null; "
            "echo ===CMDLINE===; cat /proc/cmdline 2>/dev/null | tr '\\n' ' '; echo ''; "
            "echo ===PROPS===; "
            "for k in ro.product.model ro.product.brand ro.product.manufacturer ro.product.device ro.product.name "
            "ro.product.board ro.board.platform ro.hardware ro.boot.hardware ro.bootloader ro.boot.bootloader "
            "ro.boot.em.model ro.build.fingerprint ro.build.display.id ro.build.id ro.build.version.release "
            "ro.build.version.sdk ro.build.version.security_patch ro.build.tags ro.build.type ro.debuggable "
            "ro.secure ro.adb.secure ro.boot.verifiedbootstate ro.boot.vbmeta.device_state ro.boot.flash.locked "
            "ro.boot.warranty_bit sys.oem_unlock_allowed service.adb.tcp.port service.adb.root sys.usb.config "
            "sys.usb.state persist.sys.usb.config ro.boot.selinux ro.kernel.qemu ro.boot.qemu; do "
            "  echo \"$k=$(getprop $k 2>/dev/null)\"; "
            "done; "
            "echo ===BOX_PROPS===; "
            "getprop 2>/dev/null | grep -iE 'box|fake|spoof|hook|xposed|lsposed|magisk|ksu|apatch|su\\.|persist\\.sys\\.|persist\\.vendor\\.|ro\\.vendor\\.build\\.fingerprint|ro\\.system\\.build\\.fingerprint|ro\\.odm\\.|ulefone|armor|chang|farm|cloud|spdbg|settingpatch' | head -n 100; "
            "echo ===ROM_FILES===; "
            "ls -la /data/local /data/misc/sp* /persist 2>/dev/null | head -n 40; "
            "find /system/bin /system/xbin /vendor/bin /product/bin -maxdepth 2 \\( -iname '*box*' -o -iname '*spoof*' -o -iname '*fake*' -o -iname '*su*' -o -iname '*magisk*' -o -iname '*spdbg*' \\) 2>/dev/null | head -n 40; "
            "echo ===SETTINGS===; "
            "for ns_k in 'global adb_enabled' 'global development_settings_enabled' 'global adb_wifi_enabled' "
            "'global stay_on_while_plugged_in' 'global http_proxy' 'global install_non_market_apps' "
            "'global verifier_verify_adb_installs' 'global package_verifier_enable' "
            "'secure mock_location' 'secure accessibility_enabled' 'secure enabled_accessibility_services' "
            "'secure android_id' 'secure install_non_market_apps'; do "
            "  set -- $ns_k; echo \"$1.$2=$(settings get $1 $2 2>/dev/null)\"; "
            "done; "
            "echo ===ACCOUNTS===; dumpsys account 2>/dev/null | head -n 90; "
            "echo ===PKGS3===; pm list packages -3 2>/dev/null; "
            "echo ===SUS_PKGS===; pm list packages 2>/dev/null | grep -iE 'magisk|ksu|apatch|supersu|xposed|lsposed|edxposed|frida|fake|spoof|box|farm|changer|hook|lucky|guardian|auto|click|scrcpy|adb|root|zygisk|shamiko|tricky|pif|deviceinfo|hardware|clone|virtual|cloud' | head -n 80; "
            "echo ===BINS===; "
            "for b in su magisk ksud apd resetprop busybox daemonsu; do p=$(command -v $b 2>/dev/null); [ -n \"$p\" ] && echo \"$b=$p\"; done; "
            "for d in /data/adb /sbin /debug_ramdisk /system/xbin /vendor/xbin; do [ -e \"$d\" ] && echo \"DIR $d:\" && ls -la \"$d\" 2>/dev/null | head -n 20; done; "
            "echo ===SDCARD===; ls -la /sdcard 2>/dev/null | head -n 40; "
            "echo ===TMP===; ls -la /data/local/tmp 2>/dev/null | head -n 40; "
            "echo ===DISPLAYS===; dumpsys display 2>/dev/null | grep -E 'mDisplayId=|DisplayDeviceInfo\\{|uniqueId=' | head -n 20; "
            "echo ===MOUNTS_SUS===; grep -iE 'magisk|ksu|apatch|overlay|zygisk|lsposed|frida|xposed' /proc/mounts 2>/dev/null | head -n 30; "
            "echo ===NET_LISTEN===; grep ' 0A ' /proc/net/tcp /proc/net/tcp6 2>/dev/null | head -n 20; "
            "echo ===ROOT_CAP===; "
            "echo \"su_path=$(command -v su 2>/dev/null || ls /system/xbin/su /sbin/su /vendor/bin/su 2>/dev/null | head -n 1)\"; "
            "echo \"su_ver=$(su -v 2>/dev/null | head -n 1)\"; "
            "echo \"su_id=$(su -c id 2>/dev/null | head -n 1)\"; "
            "echo \"flash_locked=$(getprop ro.boot.flash.locked 2>/dev/null)\"; "
            "echo ===BOX_MODEL_MECH===; "
            "echo '--EM_PROPS--'; "
            "getprop 2>/dev/null | grep -iE 'em\\.|emulat|ro\\.boot\\.em|phonefarm|mybox|cloudphone|deviceinfo|spoof|changer|ro\\.product\\.(model|brand|device|manufacturer|board)|ro\\.board\\.platform' | head -n 100; "
            "echo '--BOX_APPS--'; "
            "pm list packages -s 2>/dev/null | grep -iE 'box|farm|cloud|changer|spoof|device|emul|ulefone|p30|mybox|phone|settingpatch|spdbg' | head -n 60; "
            "echo '--BOX_SVCS--'; "
            "service list 2>/dev/null | grep -ivE 'android\\.|com\\.android\\.|com\\.google\\.|SurfaceFlinger|media\\.|audio|sensor|power|input|window|activity|package|mount|wifi|bluetooth|telecom|telephony|nfc|location|camera|drm|gatekeeper|keystore|vibrator|thermal|usb|display|battery|jobscheduler|alarm|notification|connectivity|network|trust|user|device_policy|account|content|clipboard|statusbar|wallpaper|overlay|input_method|accessibility|autofill|appops|permission|role|storagestats|diskstats|procstats|meminfo|cpuinfo|gfxinfo|dbinfo|usagestats|webviewupdate|shortcut|launcherapps|media_session|media_router|midi|print|search|uimode|vr|dreams|biometric|fingerprint|face|iris|textservices|textclassification|voiceinteraction|soundtrigger|backup|rollback|binarytransparency|reboot_readiness|stats|tracing|bugreport|incident|dropbox|recovery|system_update|otadexopt|pinner|blob_store|gamed|game' | head -n 60"
        )
        _, out = self._sh(cmd, timeout=35)
        return parse_deep_diag(out)

    def mute_status(self, sdk: int = 0) -> dict:
        """05/12c · H1: đọc + đánh giá trạng thái im lặng của máy thật."""
        _, out = self._sh(mute_status_cmd(sdk), timeout=30)
        return parse_mute_status(out)

    def ensure_apk_installer(self, files_apk=None, sai_apk=None) -> list:
        """14/12l · #168 + 17/12r1 · C3: Bảo đảm bộ cài gói APK (Package Installer / DocumentsUI / Files by Google / SAI)
        luôn bật (kể cả khôi phục gói hệ thống lỡ bị gỡ user 0), cài Files by Google & SAI (.apk/.xapk/.apks, có kiểm SHA-256),
        và cấp quyền REQUEST_INSTALL_PACKAGES cho Chrome + trình quản lý tệp + SAI."""
        _, out_d = self._sh("pm list packages -d")
        dis = set(parse_pkgs(out_d))
        _, out_all = self._sh("pm list packages")
        all_p = set(parse_pkgs(out_all))
        _, out_u = self._sh("pm list packages -u")
        uninst_u = set(parse_pkgs(out_u)) - all_p
        done = []
        for pkg in APK_RESTORE_CANDS:
            if pkg in uninst_u or (pkg not in all_p and "packageinstaller" in pkg):
                c_ex, o_ex = self._sh(f"cmd package install-existing --user 0 {pkg} 2>/dev/null || pm install-existing {pkg} 2>/dev/null")
                if c_ex == 0 and ("installed" in (o_ex or "").lower() or "package" in (o_ex or "").lower()):
                    all_p.add(pkg)
                    done.append("restore:" + pkg)
        for pkg in APK_INSTALLER_KEEP:
            if pkg in dis:
                c, o = self._sh(f"pm enable {pkg}")
                if c == 0 and "Failure" not in o and "Exception" not in o:
                    done.append("+" + pkg)
        if files_apk and os.path.isfile(files_apk) and "com.google.android.apps.nbu.files" not in all_p and self.install:
            self._sh("settings put global verifier_verify_adb_installs 0")
            self._sh("settings put global package_verifier_enable 0")
            self.install(files_apk)
            self._sh("settings put global package_verifier_enable 1 2>/dev/null; true")
            _, out_after = self._sh("pm list packages")
            if "com.google.android.apps.nbu.files" in parse_pkgs(out_after):
                all_p.add("com.google.android.apps.nbu.files")
                done.append("+install:nbu.files")
        if sai_apk and os.path.isfile(sai_apk) and SAI_PKG not in all_p and self.install:
            try:
                _sai_ok = sai_apk_ok(open(sai_apk, "rb").read())
            except OSError:
                _sai_ok = False
            if _sai_ok:
                self._sh("settings put global verifier_verify_adb_installs 0")
                self._sh("settings put global package_verifier_enable 0")
                self.install(sai_apk)
                self._sh("settings put global package_verifier_enable 1 2>/dev/null; true")
                _, out_after_s = self._sh("pm list packages")
                if SAI_PKG in parse_pkgs(out_after_s):
                    all_p.add(SAI_PKG)
                    done.append("+install:sai")
        present_src = [p for p in APK_INSTALL_SOURCES if p in all_p]
        if present_src:
            src_list = " ".join(present_src)
            sdk_now = 0
            try:
                sdk_now = self._get_sdk()
            except Exception:
                sdk_now = 0
            # 15/12f · #190: Android 10+ (SDK >= 29) dùng appops REQUEST_INSTALL_PACKAGES, KHÔNG bật cờ cũ install_non_market_apps=1 gây anti-cheat báo lỗi
            legacy_cmd = (
                "settings put secure install_non_market_apps 1 >/dev/null 2>&1; "
                "settings put global install_non_market_apps 1 >/dev/null 2>&1; "
                if (0 < sdk_now < 29) else
                "settings put secure install_non_market_apps 0 >/dev/null 2>&1; "
                "settings put global install_non_market_apps 0 >/dev/null 2>&1; "
            )
            self._sh(
                legacy_cmd +
                f"for p in {src_list}; do cmd appops set \"$p\" REQUEST_INSTALL_PACKAGES allow >/dev/null 2>&1; done; true",
                timeout=25,
            )
            done.append("install_sources:" + str(len(present_src)))
        return done

    def prep(self, launcher_apk=None, files_apk=None, sai_apk=None, gsfid_apk=None) -> dict:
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
        # 14/12m · #170: mặc định khoá màn dọc (tắt tự xoay cảm biến để máy nằm ngang trong Box P30 không tự xoay) · #168: giữ bàn phím ảo trên máy
        self._sh("settings put system accelerometer_rotation 0")
        self._sh("settings put system user_rotation 0")
        self._sh("wm user-rotation lock 0 >/dev/null 2>&1")
        self._sh("settings put secure show_ime_with_hard_keyboard 1")

        # 1b. 05/12 (Claude): khách / lần trước lỡ tắt Chrome, CH Play, bộ cài APK, CloudBlue GSF hay màn chính CloudBlue → bật lại + cấp quyền cài APK
        _, out_d0 = self._sh("pm list packages -d")
        for pkg in sorted((KEEP_VISIBLE | {LAUNCHER_PKG, GSFID_PKG}) & set(parse_pkgs(out_d0))):
            self._sh(f"pm enable {pkg}")
        self.ensure_apk_installer(files_apk=files_apk, sai_apk=sai_apk)

        # 2. Launcher CloudBlue + app trợ giúp đọc GSF (vn.cloudblue.gsfid)
        _, out_all = self._sh("pm list packages")
        all_pkgs = parse_pkgs(out_all)
        if LAUNCHER_PKG not in all_pkgs and launcher_apk and self.install:
            if self.ensure_launcher(launcher_apk):           # 09/12: tắt xác minh app qua USB trước (S7 treo lệnh cài)
                all_pkgs.append(LAUNCHER_PKG)
            else:
                self.log("[realphone] cài launcher thất bại")
        if gsfid_apk and self.install:
            if self.ensure_gsfid(gsfid_apk=gsfid_apk) and GSFID_PKG not in all_pkgs:
                all_pkgs.append(GSFID_PKG)

        self._sh(f"cmd package set-home-activity {LAUNCHER_HOME}")
        if LAUNCHER_PKG in all_pkgs:
            self.launcher_cfg()
            self.lock_home()                    # 08/12: khoá cứng — tắt màn chính gốc, khách không thoát ra được

        # 3. Tắt app thừa theo plan_disable (17/12r2 · #210: KHÔNG tắt game/app khách, chủ shop cài · 20/12r1: app nhà máy cài kèm thì có tắt)
        _, out_launch = self._sh(
            "cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER"
        )
        _, out_dis = self._sh("pm list packages -d")
        third = self._third_keep()
        todo = [] if third is None else plan_disable(
            parse_launcher_pkgs(out_launch),
            all_pkgs,
            parse_pkgs(out_dis),
            third_pkgs=third,
        )
        disabled = []
        for pkg in todo:
            code, out = self._sh(f"pm disable-user --user 0 {pkg}")
            if code == 0 and "Failure" not in out and "Exception" not in out:
                disabled.append(pkg)
            else:
                self.log(f"[realphone] không tắt được {pkg}: {out.strip()[:80]}")

        # 3b. 05/12 (Claude) + 20/12r1: ẩn biểu tượng Magisk, Cài đặt, Files, SAI… + B0 khoá Magisk chỉ ADB / tự từ chối (cần root; không có root thì bỏ qua)
        rooted = self.has_root()
        hidden_icons = self.hide_icons() if rooted else []
        magisk_locked = False
        guard = False
        if rooted:
            magisk_locked, _ = self._magisk_lockdown(clear_policies=True)
            guard = self.install_guard()          # 05/12 15:01: chặn tắt nguồn · CPU/GPU ≤ 85% · giữ Gỡ lỗi USB · chặn khôi phục gốc
            try:
                self.install_keep()               # 22/12: canh app/game đang mở, tự mở lại khi bị văng
            except Exception as e:
                self.log(f"[realphone] cài cbkeep: {e}")
            try:
                self.install_integrity_props(force=False)   # 14/12e: che bootloader/Knox (bỏ qua nếu đã có đúng bản)
            except Exception as e:
                self.log(f"[realphone] cài cb_integrity: {e}")

        # 3c. 05/12c · H1: tắt hết loa + rung của máy thật (chỉ phát tiếng qua máy khách)
        muted = self.mute(full=True) if MUTE_ON else False
        # 3d. 15/12a · #184: chống văng game (Phantom Process Killer, Cached Apps Freezer, Adaptive Battery, Doze, GOS)
        try:
            self.optimize_game_stability()
        except Exception as e:
            self.log(f"[realphone] tối ưu chống văng game: {e}")

        # 4. Chụp baseline và trả kết quả
        snap = self.snapshot()
        return {
            "disabled": disabled,
            "hidden_icons": hidden_icons,
            "magisk_locked": magisk_locked,
            "guard": guard,
            "muted": muted,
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
        self._sh("dumpsys deviceidle enable >/dev/null 2>&1 || true")
        self._sh("cmd deviceidle force-idle")
        return True

    def wake(self, stay: bool = True) -> bool:
        """Đánh thức máy khi có khách (bật lại Wi-Fi nếu tắt, bật màn, mở khoá vuốt, tắt Doze chống văng game)."""
        self._sh("cmd deviceidle unforce")
        self._sh("dumpsys deviceidle disable >/dev/null 2>&1 || cmd deviceidle disable >/dev/null 2>&1 || true")
        if not self._wifi_enabled():
            self._sh("svc wifi enable")
        self._sh("input keyevent 224")
        self._sh("wm dismiss-keyguard")
        if stay:
            self._sh("svc power stayon usb")
        self._sh("settings put system screen_off_timeout 600000")
        return True

    def _dump_ui(self) -> list:
        """Chụp cây giao diện hiện tại qua `uiautomator dump` → list[node] (có thử lại khi máy đang dựng hình)."""
        tmp = "/data/local/tmp/cb_ui_wipe.xml"
        for flag in ("--compressed ", ""):
            _, out = self._sh(f"rm -f {tmp}; uiautomator dump {flag}{tmp} >/dev/null 2>&1 && cat {tmp}; rm -f {tmp}", timeout=15)
            if "<node" in (out or ""):
                return parse_ui_nodes(out)
            time.sleep(0.5)
        return []

    @staticmethod
    def _find_ui_node(nodes: list, patterns, rid_patterns=(), prefer_clickable: bool = False) -> dict:
        """Tìm nút khớp text / content-desc / resource-id (ưu tiên nút clickable)."""
        pats = [p.lower() for p in (patterns or ()) if p]
        rids = [r.lower() for r in (rid_patterns or ()) if r]
        best = None
        for n in (nodes or ()):
            t = (n.get("text") or "").lower()
            d = (n.get("desc") or "").lower()
            r = (n.get("rid") or "").lower()
            hit = False
            for p in pats:
                if p and (t == p or d == p or p in t or p in d):
                    hit = True
                    break
            if not hit and rids:
                for rp in rids:
                    if rp and rp in r:
                        hit = True
                        break
            if hit:
                if n.get("clickable"):
                    return n
                if not prefer_clickable and best is None:
                    best = n
        return best

    def _remove_accounts_ui(self, max_rounds: int = 8) -> int:
        """14/12j · #162 + 14/12l · #169 + 14/12m · #170: Tự xoá tài khoản (Google / Samsung / app) trên máy CHƯA root qua Cài đặt → Quản lý tài khoản + uiautomator.
        Trả số tài khoản đã xoá được."""
        _, acc0 = self._sh("dumpsys account")
        before = parse_account_list(acc0)
        if not before:
            return 0
        self.wake(stay=True)
        # 15/12f · #190: Box P30 LAN (không cắm cáp USB-PC) cần stayon true để màn hình không tắt giữa lúc dọn tài khoản
        self._sh("svc power stayon true >/dev/null 2>&1; input keyevent 224 >/dev/null 2>&1; wm dismiss-keyguard >/dev/null 2>&1; true")
        # 14/12m · #170: khoá dọc trước khi đọc cỡ màn để toạ độ vuốt không lệch khi máy nằm ngang trong Box P30
        self._sh("settings put system accelerometer_rotation 0; settings put system user_rotation 0; wm user-rotation lock 0 >/dev/null 2>&1")
        _, wm_sz0 = self._sh("wm size")
        m_sz = re.search(r"(\d{3,4})x(\d{3,4})", wm_sz0 or "")
        a_sz = int(m_sz.group(1)) if m_sz else 1080
        b_sz = int(m_sz.group(2)) if m_sz else 1920
        sw_w, sw_h = min(a_sz, b_sz), max(a_sz, b_sz)
        sx, sy1, sy2 = max(100, sw_w // 2), max(400, int(sw_h * 0.75)), max(150, int(sw_h * 0.25))
        removed = 0
        rem_pats = ("xoá tài khoản", "xóa tài khoản", "gỡ tài khoản", "remove account", "delete account", "đăng xuất", "sign out")
        cfm_pats = ("xoá tài khoản", "xóa tài khoản", "gỡ tài khoản", "remove account", "delete account", "đăng xuất", "sign out", "gỡ bỏ", "xác nhận", "đồng ý", "xoá", "xóa", "remove", "delete", "confirm", "ok")
        mgr_specific = ("quản lý tài khoản", "manage accounts", "mật khẩu và tài khoản", "passwords & accounts", "người dùng và tài khoản", "users & accounts", "tài khoản và sao lưu", "accounts and backup")
        mgr_generic = ("tài khoản", "accounts")
        more_pats = ("tuỳ chọn khác", "tùy chọn khác", "more options")
        # 15/12f · #190: Tránh bấm nhầm mục "Dịch vụ tự động điền: Google" (Autofill) nằm trên cùng màn hình Mật khẩu & tài khoản Android 12L AOSP
        autofill_skip = ("tự động điền", "autofill", "dịch vụ tự động", "mật khẩu đã lưu", "saved passwords")
        for _ in range(max_rounds):
            _, acc_now = self._sh("dumpsys account")
            cur = parse_account_list(acc_now)
            if not cur:
                break
            exact_names = []
            provider_names = []
            for nm, tp in cur:
                if nm:
                    exact_names.append(nm)
                    if "@" in nm and nm.split("@", 1)[0]:
                        exact_names.append(nm.split("@", 1)[0])
                if tp == "com.google":
                    provider_names.append("google")
                elif "samsung" in (tp or "").lower():
                    provider_names.append("samsung")
                elif tp:
                    seg = [p for p in re.split(r"[._-]+", tp) if len(p) >= 3 and p.lower() not in ("com", "org", "net", "auth", "login", "app", "android")]
                    if seg:
                        provider_names.append(seg[-1])

            def _find_acc_target(nd_list):
                t1 = self._find_ui_node(nd_list, exact_names)
                if t1:
                    return t1
                # Chỉ dùng tên nhà cung cấp (vd "google") nếu loại trừ mục Autofill ở đầu danh sách
                filt = [
                    n for n in (nd_list or ())
                    if not any(sk in ((n.get("text") or "") + " " + (n.get("desc") or "")).lower() for sk in autofill_skip)
                ]
                # Nếu trên màn hình có chữ "tự động điền" / "autofill" thì chỉ lấy node nằm dưới y > 350 của nút đó
                af_y = 0
                for n in (nd_list or ()):
                    txt_l = ((n.get("text") or "") + " " + (n.get("desc") or "")).lower()
                    if any(sk in txt_l for sk in ("tự động điền", "autofill")):
                        af_y = max(af_y, int(n.get("cy") or 0) + 120)
                if af_y > 0:
                    filt_below = [n for n in filt if int(n.get("cy") or 0) > af_y]
                    if filt_below:
                        filt = filt_below
                return self._find_ui_node(filt, provider_names)

            self._sh("input keyevent 224 >/dev/null 2>&1; wm dismiss-keyguard >/dev/null 2>&1; am force-stop com.android.settings >/dev/null 2>&1; true")
            nodes = []
            for act in ("android.settings.SYNC_SETTINGS", "android.settings.MANAGE_ACCOUNTS", "android.settings.ACCOUNT_SYNC_SETTINGS", "android.settings.SETTINGS"):
                self._sh(f"am start -W -f 0x10008000 -a {act} >/dev/null 2>&1", timeout=15)
                time.sleep(1.1)
                nodes = self._dump_ui()
                if nodes:
                    break
            if not nodes:
                break
            # Samsung One UI / Android 12–14 AOSP ("Mật khẩu và tài khoản" / "Tài khoản và sao lưu")
            target = _find_acc_target(nodes)
            if not target:
                mgr = (self._find_ui_node(nodes, mgr_specific)
                       or self._find_ui_node(nodes, mgr_generic, prefer_clickable=True))
                if mgr:
                    self._sh(f"input tap {mgr['cx']} {mgr['cy']}")
                    time.sleep(1.0)
                    nodes = self._dump_ui()
                    target = _find_acc_target(nodes)
            for _sw in range(3):
                if target:
                    break
                self._sh(f"input swipe {sx} {sy1} {sx} {sy2} 250")
                time.sleep(0.6)
                nodes = self._dump_ui()
                target = _find_acc_target(nodes)
            if not target:
                break
            self._sh(f"input tap {target['cx']} {target['cy']}")
            time.sleep(1.0)
            nodes2 = self._dump_ui()
            btn_rm = self._find_ui_node(nodes2, rem_pats, rid_patterns=("remove_account", "button_remove", "com.android.settings:id/button"))
            if not btn_rm:
                # Một số ROM (Google / AOSP) cần bấm vào tên tài khoản 1 bước nữa sau khi bấm "Google"
                sub_t = self._find_ui_node(nodes2, [nm for nm, _ in cur if nm])
                if sub_t:
                    self._sh(f"input tap {sub_t['cx']} {sub_t['cy']}")
                    time.sleep(0.9)
                    nodes2 = self._dump_ui()
                    btn_rm = self._find_ui_node(nodes2, rem_pats, rid_patterns=("remove_account", "button_remove", "com.android.settings:id/button"))
            for _sw2 in range(2):
                if btn_rm:
                    break
                self._sh(f"input swipe {sx} {sy1} {sx} {sy2} 250")
                time.sleep(0.5)
                nodes2 = self._dump_ui()
                btn_rm = self._find_ui_node(nodes2, rem_pats, rid_patterns=("remove_account", "button_remove", "com.android.settings:id/button"))
            if not btn_rm:
                more = self._find_ui_node(nodes2, more_pats)
                if more:
                    self._sh(f"input tap {more['cx']} {more['cy']}")
                    time.sleep(0.6)
                    nodes2 = self._dump_ui()
                    btn_rm = self._find_ui_node(nodes2, rem_pats, rid_patterns=("remove_account", "button_remove", "com.android.settings:id/button"))
            if not btn_rm:
                break
            self._sh(f"input tap {btn_rm['cx']} {btn_rm['cy']}")
            time.sleep(0.9)
            for _cf in range(2):
                nodes3 = self._dump_ui()
                btn_ok = self._find_ui_node(nodes3, cfm_pats, rid_patterns=("android:id/button1", "button1", "remove_account"))
                if not btn_ok:
                    break
                self._sh(f"input tap {btn_ok['cx']} {btn_ok['cy']}")
                time.sleep(1.2)
                _, acc_chk = self._sh("dumpsys account")
                if len(parse_account_list(acc_chk)) < len(cur):
                    break
            _, acc_after = self._sh("dumpsys account")
            after = parse_account_list(acc_after)
            if len(after) < len(cur):
                removed += len(cur) - len(after)
            else:
                break
        self._sh("input keyevent 3")
        return removed

    def read_gsf_id(self) -> str:
        """#245/#247: Đọc mã GSF ID hiện tại (chỉ đọc) qua read_gsf (broadcast vn.cloudblue.gsfid rồi dự phòng content query)."""
        return read_gsf(self._sh)

    def soft_wipe(self, baseline, keep=(), shop_ssid=None, allow_reboot: bool = True) -> dict:
        """Xoá sạch mềm dữ liệu khách (KHÔNG factory reset). Trả `{removed, need_reboot, issues, gsf}`."""
        root_mode = self._root_mode()
        rooted = bool(root_mode)
        removed = []
        issues = []
        need_reboot = False
        gsf_before = self.read_gsf_id()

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

        # 2. Tài khoản (14/12j · #162: chưa root → tự xoá qua UI Cài đặt TRƯỚC khi pm clear GMS/GSF để không bị văng Settings)
        _, out_all = self._sh("pm list packages")
        all_pkgs = set(parse_pkgs(out_all))
        if not rooted:
            _, acc_out = self._sh("dumpsys account")
            if parse_accounts(acc_out) > 0:
                try:
                    self._remove_accounts_ui()
                except Exception as e:
                    self.log(f"[realphone] tự xoá tài khoản UI lỗi: {e}")
                _, acc_out2 = self._sh("dumpsys account")
                rem_accs = parse_account_list(acc_out2)
                if rem_accs:
                    auth_map = parse_account_auth_pkgs(acc_out2)
                    cleared_auth = set()
                    for _, tp in rem_accs:
                        ap = auth_map.get(tp)
                        if ap and ap in all_pkgs and ap not in cleared_auth and not is_never_touch(ap) and not ap.startswith(("com.google.android.gms", "com.google.android.gsf", "com.android.")):
                            cleared_auth.add(ap)
                            self._sh(f"pm clear {ap}")
                    for apkg in ("com.osp.app.signin", "com.samsung.android.mobileservice", "com.samsung.android.scloud"):
                        if apkg in all_pkgs:
                            self._sh(f"pm clear {apkg}")
                    _, acc_out3 = self._sh("dumpsys account")
                    if parse_accounts(acc_out3) > 0:
                        issues.append("còn tài khoản — cần admin xoá tay")

        # 3. pm clear Chrome, CH Play, GMS, Samsung Internet (nếu có; #245 giữ nguyên GSF) + xoá clipboard tạm
        for pkg in CLEAR_PKGS:
            if pkg in all_pkgs:
                code, out = self._sh(f"pm clear {pkg}")
                if rooted and (code != 0 or "Failed" in out):
                    self._root_sh(f"pm clear {pkg}", mode=root_mode)
        self._sh("cmd clipboard set-text '' >/dev/null 2>&1; true")

        # 3b. Có root → xoá thẳng DB tài khoản
        if rooted:
            code, out = self._root_sh(
                "rm -f /data/system_ce/0/accounts_ce.db* /data/system_de/0/accounts_de.db* /data/system/users/0/accounts.db*",
                mode=root_mode,
            )
            if code == 0:
                need_reboot = True
            else:
                issues.append(f"xoá database tài khoản thất bại: {out.strip()[:80]}")

        # 4. File trên /sdcard
        if rooted:
            self._root_sh("find /data/media/0 -mindepth 1 -maxdepth 1 ! -name Android -exec rm -rf {} +", mode=root_mode)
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

        # 6b. 05/12 · B2: trả lại mọi thiết lập khách có thể đã đổi (kích thước, DPI, xoay, GPS, proxy/cbproxy, clone user, freeform, Magisk)
        self._sh("wm size reset")
        cbd = self._cb_dpi_default()
        self._sh(f"wm density {cbd}" if cbd else "wm density reset")
        self._sh(f"am force-stop {ROT_HELPER_PKG} >/dev/null 2>&1")
        self._sh("settings put system accelerometer_rotation 0")
        self._sh("settings put system user_rotation 0")
        self._sh("wm user-rotation lock 0 >/dev/null 2>&1")
        self._sh("for P in gps network fused; do cmd location providers remove-test-provider $P >/dev/null 2>&1; done; true")
        self._sh("appops set com.android.shell android:mock_location default")
        self._sh("settings delete global http_proxy")
        self._sh("settings delete global global_http_proxy_host")
        self._sh("settings delete global global_http_proxy_port")
        if rooted:
            self._sh(
                "su -c '[ -x /data/adb/cbproxy/cbproxy ] && /data/adb/cbproxy/cbproxy down -d /data/adb/cbproxy; "
                "rm -rf /data/adb/cbproxy /data/local/tmp/cbproxy.json; "
                "iptables -t nat -D OUTPUT -j CBPX 2>/dev/null; iptables -t nat -F CBPX 2>/dev/null; iptables -t nat -X CBPX 2>/dev/null; "
                "iptables -t nat -F CBPXD 2>/dev/null; iptables -t nat -X CBPXD 2>/dev/null; "
                "iptables -D OUTPUT -j CBPXF 2>/dev/null; iptables -F CBPXF 2>/dev/null; iptables -X CBPXF 2>/dev/null; "
                "ip6tables -D OUTPUT -j CBPX6 2>/dev/null; ip6tables -F CBPX6 2>/dev/null; ip6tables -X CBPX6 2>/dev/null; "
                "ip6tables -F CBPX6D 2>/dev/null; ip6tables -X CBPX6D 2>/dev/null; true'",
                timeout=40,
            )
        _, users_out = self._sh("pm list users")
        for uid in parse_users(users_out):
            if uid != 0:
                c_u, o_u = self._sh(f"pm remove-user {uid}")
                if rooted and (c_u != 0 or "Error" in o_u or "Exception" in o_u):
                    self._sh(f"su -c 'pm remove-user {uid}'")
        self._sh("settings put global enable_freeform_support 0")
        self._sh("settings put global force_resizable_activities 0")
        self._sh("settings put global enable_non_resizable_multi_window 0")
        if rooted:
            ok_mg, mg_err = self._magisk_lockdown(clear_policies=True)
            if not ok_mg and mg_err:
                issues.append(mg_err)

        # 7. Chạy lại prep() (màn chính, tắt lại app bị bật) + kiểm GSF không đổi (#245)
        self.prep()
        gsf_after = self.read_gsf_id()
        if gsf_before and gsf_after and gsf_after != gsf_before:
            issues.append("mã GSF đổi — cần đăng ký lại")

        # 8. Khởi động lại nếu cần (S10 dùng reboot recovery để giữ root; dừng framework rồi xoá lại DB tài khoản tránh system_server ghi ngược lúc tắt)
        # 15/12d · #190: Máy CHƯA root đang chạy thuần LAN (allow_reboot=False) không tự reboot vì sẽ đóng cổng ADB 5555 làm mất kết nối
        if need_reboot and allow_reboot:
            if rooted:
                self._root_sh(
                    "stop; rm -f /data/system_ce/0/accounts_ce.db* /data/system_de/0/accounts_de.db* /data/system/users/0/accounts.db*; sync",
                    mode=root_mode,
                )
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
            "gsf": gsf_after or gsf_before,
        }

    def fix_issues(self, issues, launcher_apk=None, files_apk=None, sai_apk=None, gsfid_apk=None) -> list:
        """09/12: tự sửa các lỗi « Kiểm & Sẵn sàng » mà công cụ sửa được (issue_fix(...)["auto"]). KHÔNG gỡ app / xoá tài khoản /
        phá mã khoá. Trả danh sách việc đã làm."""
        txt = "\n".join(str(x) for x in (issues or ()))
        done = []
        rooted = self.has_root()
        if re.search(r"khoá màn hình", txt) and self._get_lock() != "secure":
            self._sh("locksettings set-disabled true")
            self._sh("settings put secure lockscreen.disabled 1")
            done.append("tắt khoá màn hình")
        m_sd = re.search(r"/sdcard còn \d+ file/thư mục khách: (.+)", txt)
        if m_sd:
            _, top_out = self._sh("ls -A /sdcard")
            for name in parse_sdcard_ls(top_out, ""):
                if name and "/" not in name and name not in (".", "..") and name not in _ALLOWED_SDCARD_TOP:
                    self._sh(f"rm -rf '/sdcard/{name}'")
                    done.append("xoá /sdcard/" + name)
        if re.search(r"kích thước|wm size", txt):
            self._sh("wm size reset"); done.append("wm size reset")
        if re.search(r"mật độ|wm density", txt):
            cbd = self._cb_dpi_default()
            self._sh(f"wm density {cbd}" if cbd else "wm density reset"); done.append("wm density")
        if re.search(r"xoay", txt):
            self._sh(f"am force-stop {ROT_HELPER_PKG} >/dev/null 2>&1")
            self._sh("settings put system accelerometer_rotation 0"); self._sh("settings put system user_rotation 0"); self._sh("wm user-rotation lock 0 >/dev/null 2>&1"); done.append("xoay")
        if re.search(r"GPS|vị trí giả", txt):
            self._sh("for P in gps network fused; do cmd location providers remove-test-provider $P >/dev/null 2>&1; done; true")
            self._sh("appops set com.android.shell android:mock_location default"); done.append("gỡ GPS giả")
        if re.search(r"http_proxy", txt):
            for k in ("http_proxy", "global_http_proxy_host", "global_http_proxy_port"):
                self._sh(f"settings delete global {k}")
            done.append("gỡ proxy")
        if re.search(r"người dùng clone", txt):
            _, users_out = self._sh("pm list users")
            for uid in parse_users(users_out):
                if uid != 0:
                    self._sh(f"pm remove-user {uid}")
            done.append("xoá user clone")
        if re.search(r"freeform", txt):
            self._sh("settings put global enable_freeform_support 0"); done.append("tắt freeform")
        if re.search(r"âm lượng|rung|haptic|sound_effects|dtmf|vibrate", txt):
            self.mute(full=True); done.append("tắt loa + rung")
        if rooted and re.search(r"Magisk|quyền root cho app", txt) and "không có lệnh magisk" not in txt:
            ok_mg, _ = self._magisk_lockdown(clear_policies=True); done.append("khoá Magisk" + ("" if ok_mg else " (lỗi)"))
        if rooted and re.search(r"cbguard", txt):
            done.append("cbguard " + ("đã cài" if self.install_guard() else "lỗi"))
            self.install_keep()
        if re.search(r"màn chính", txt):
            r = self.lock_home(launcher_apk=launcher_apk)
            done.append("khoá màn chính CloudBlue" + ("" if r.get("ok") else " — " + str(r.get("why"))))
        _, out_pk = self._sh("pm list packages")
        if LAUNCHER_PKG in parse_pkgs(out_pk):
            self.launcher_cfg()                       # 09/12: ảnh nền CloudBlue (chỉ khi admin bấm sửa — không đè hình khách tự chọn)
            done.append("ảnh nền CloudBlue")
        if re.search(r"app hiện ngoài Chrome|biểu tượng Magisk", txt):
            h = self.hide_extra_apps()
            done.append(f"ẩn {len(h['disabled'])} app" + (" · hiện lại Magisk" if h.get("shown_icons") else "")
                        + (f" (không tắt được {len(h['failed'])})" if h["failed"] else ""))
        self._sh("settings put secure show_ime_with_hard_keyboard 1")
        self.ensure_apk_installer(files_apk=files_apk, sai_apk=sai_apk)
        if gsfid_apk and self.install:
            self.ensure_gsfid(gsfid_apk=gsfid_apk)
        return done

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

        # 05/12 · B2: kiểm kích thước, mật độ, xoay, GPS mock, proxy/cbproxy, clone user, freeform
        _, wm_sz = self._sh("wm size")
        _, wm_den = self._sh("wm density")
        cbd = self._cb_dpi_default()
        _, acc_rot = self._sh("settings get system accelerometer_rotation")
        _, usr_rot = self._sh("settings get system user_rotation")
        _, ps_out = self._sh("ps -A", timeout=15)
        rot_dirty = (
            (acc_rot or "").strip() == "1"
            or (usr_rot or "").strip() not in ("", "0", "null")
            or bool(re.search(r"\bvn\.cloudblue\.xoay\b", ps_out or ""))
        )

        _, loc_out = self._sh("dumpsys location | grep -i -m5 -E 'TestProvider|test provider|mock'")
        _, mock_op = self._sh("appops get com.android.shell android:mock_location")
        gps_mock = (
            bool(re.search(r"TestProvider|test provider", loc_out or "", re.IGNORECASE))
            or bool(re.search(r"mock_location:\s*allow\b", mock_op or "", re.IGNORECASE))
        )

        _, http_px = self._sh("settings get global http_proxy")
        _, users_out = self._sh("pm list users")
        extra_users = [u for u in parse_users(users_out) if u != 0]
        _, ff_out = self._sh("settings get global enable_freeform_support")
        freeform_on = (ff_out or "").strip() == "1"

        rooted = self.has_root()
        cbproxy_leftover = bool(re.search(r"\bcbproxy\b", ps_out or ""))
        if rooted and not cbproxy_leftover:
            _, px_chk = self._sh(
                "su -c '[ -d /data/adb/cbproxy ] && echo DIR; iptables -t nat -S CBPX 2>/dev/null | head -n 1; "
                "iptables -S CBPXF 2>/dev/null | head -n 1; ip6tables -S CBPX6 2>/dev/null | head -n 1'",
                timeout=15,
            )
            if re.search(r"\bDIR\b|\bCBPX", px_chk or ""):
                cbproxy_leftover = True

        extra_visible = self.extra_visible_apps()            # 09/12: chỉ được hiện Chrome + CH Play
        state = {
            "extra_visible": extra_visible,
            "extra_pkgs": extra_pkgs,
            "accounts": accounts,
            "lock": lock,
            "sdcard_files": sdcard_files,
            "home": home,
            "size_override": parse_wm_size_override(wm_sz),
            "density_override": parse_wm_density_override(wm_den, default_dpi=cbd),
            "rotation_dirty": rot_dirty,
            "gps_mock": gps_mock,
            "http_proxy": (http_px or "").strip(),
            "cbproxy_leftover": cbproxy_leftover,
            "extra_users": extra_users,
            "freeform_on": freeform_on,
        }

        # 05/12 · B0: kiểm bảo mật Magisk (chỉ khi máy có root)
        if rooted:
            c_m, o_m = self._sh("su -c 'command -v magisk'", timeout=15)
            if _magisk_missing_out(c_m, o_m) or (c_m != 0 and not o_m.strip()):
                state["magisk_missing"] = True
            else:
                c1, o1 = self._sh(_magisk_sql_cmd("SELECT value FROM settings WHERE key='root_access'"), timeout=15)
                c2, o2 = self._sh(_magisk_sql_cmd("SELECT value FROM settings WHERE key='su_auto_response'"), timeout=15)
                c3, o3 = self._sh(_magisk_sql_cmd("SELECT uid FROM policies WHERE uid >= 10000"), timeout=15)
                if _magisk_missing_out(c1, o1) or _magisk_missing_out(c2, o2):
                    state["magisk_missing"] = True
                else:
                    state["magisk_root_access"] = parse_magisk_int(o1)
                    state["magisk_auto_response"] = parse_magisk_int(o2)
                    state["magisk_app_uids"] = parse_magisk_uids(o3)
                _, o4 = self._sh(
                    'su -c \'grep -q "name=\\"su_auto_response\\">2<" '
                    '/data/user_de/0/com.topjohnwu.magisk/shared_prefs/com.topjohnwu.magisk_preferences.xml '
                    "2>/dev/null && echo AUTO_ALLOW'",
                    timeout=15,
                )
                if "AUTO_ALLOW" in (o4 or ""):
                    state["magisk_prefs_auto_allow"] = True
            if GUARD_ON:
                state["guard_dead"] = not self.guard_status()["alive"]     # 05/12 15:01
            _, o_ic = self._sh("cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER")
            state["magisk_icon"] = any(c.split("/", 1)[0] in (o_ic or "") and c.split("/", 1)[1] in (o_ic or "") for c in HIDE_ICON)

        return verify_report(state)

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

    def enable_lan_adb(self, port: int = 5555) -> bool:
        """14/12d: bật ADB qua mạng LAN (Box P30 OTG/LAN) bền vững trên máy thật đã root."""
        p = max(1, min(65535, int(port or 5555)))
        self._sh("settings put global adb_allowed_connection_time 0")
        if not self.has_root():
            return False
        _, out = self._sh(
            f"su -c 'mkdir -p /data/adb && echo {p} > /data/adb/cb_lan_adb && chmod 644 /data/adb/cb_lan_adb "
            f"&& setprop service.adb.tcp.port {p} && echo LAN_OK'",
            timeout=20,
        )
        return "LAN_OK" in (out or "")

    def install_integrity_props(self, force: bool = True, root_mode: str = None) -> bool:
        """14/12o · Cài /data/adb/post-fs-data.d/cb_integrity.sh + service.d/cb_integrity_late.sh + chạy ngay để che bootloader/Knox/recovery/debug/vbmeta qua resetprop."""
        rm = root_mode or self._root_mode()
        if not rm:
            return False
        if not force:
            _, chk = self._root_sh(
                f'[ -x {INTEGRITY_PROPS_DEV} ] && grep -q "cb_integrity 15.12r1" {INTEGRITY_PROPS_DEV} 2>/dev/null '
                f'&& [ -x {INTEGRITY_LATE_DEV} ] && echo CUR_OK',
                timeout=15,
                mode=rm,
            )
            if "CUR_OK" in (chk or ""):
                return True
        b64 = base64.b64encode(integrity_props_script().encode("utf-8")).decode("ascii")
        b64_late = base64.b64encode(integrity_late_script().encode("utf-8")).decode("ascii")
        _, out = self._root_sh(
            f"mkdir -p /data/adb/post-fs-data.d /data/adb/service.d "
            f"&& echo {b64} | base64 -d > {INTEGRITY_PROPS_DEV} && chmod 755 {INTEGRITY_PROPS_DEV} "
            f"&& echo {b64_late} | base64 -d > {INTEGRITY_LATE_DEV} && chmod 755 {INTEGRITY_LATE_DEV} "
            f"&& sh {INTEGRITY_PROPS_DEV} && echo CBINT_OK",
            timeout=25,
            mode=rm,
        )
        return "CBINT_OK" in (out or "") or "INT_PROPS_OK" in (out or "")

    def _probe_public_integrity(self) -> str:
        """14/12o + 15/12d · Đọc các dấu hiệu bootloader / ROM Box P30 / anti-cheat KHÔNG cần quyền root (chạy được trên mọi máy thật kể cả máy chưa root)."""
        rm_checks = " ".join(_ROOT_MANAGER_PKGS)
        su_checks = " ".join(_SU_BIN_PATHS)
        sd_checks = " ".join(ANTICHEAT_SDCARD_JUNK)
        cmd = (
            "echo VB=$(getprop ro.boot.verifiedbootstate); "
            "echo WB=$(getprop ro.boot.warranty_bit); "
            "echo VBMETA=$(getprop ro.boot.vbmeta.device_state); "
            "echo FLASH_LOCK=$(getprop ro.boot.flash.locked); "
            "echo BOOT_MODE=$(getprop ro.boot.mode); "
            "echo DBG=$(getprop ro.debuggable); "
            "echo TAGS=$(getprop ro.build.tags); "
            "echo TYPE=$(getprop ro.build.type); "
            "echo HW=$(getprop ro.board.platform); "
            "echo PBOARD=$(getprop ro.product.board); "
            "echo RHW=$(getprop ro.hardware); "
            "echo MODEL=$(getprop ro.product.model); "
            "echo EM_MODEL=$(getprop ro.boot.em.model); "
            "echo BL=$(getprop ro.boot.bootloader); "
            "echo BBL=$(getprop ro.bootloader); "
            "echo FP=$(getprop ro.build.fingerprint); "
            "echo REL=$(getprop ro.build.version.release); "
            "echo SDK=$(getprop ro.build.version.sdk); "
            "echo SE=$(getenforce 2>/dev/null); "
            "echo DEV_OPT=$(settings get global development_settings_enabled 2>/dev/null); "
            "echo ADB_ON=$(settings get global adb_enabled 2>/dev/null); "
            "echo ADB_WIFI=$(settings get global adb_wifi_enabled 2>/dev/null); "
            "echo MOCK_LOC=$(settings get secure mock_location 2>/dev/null); "
            "echo ACC_ON=$(settings get secure accessibility_enabled 2>/dev/null); "
            "echo CMDLINE=$(cat /proc/cmdline 2>/dev/null | tr '\\n' ' '); "
            f"ra=''; for p in {rm_checks}; do pm path \"$p\" 2>/dev/null | grep -q '^package:' && ra=\"${{ra:+$ra,}}$p\"; done; "
            "echo ROOT_APPS=$ra; "
            "case \",$ra,\" in *,com.topjohnwu.magisk,*) echo MAGISK_APP=1;; *) echo MAGISK_APP=0;; esac; "
            f"sp=''; for s in {su_checks}; do [ -e \"$s\" ] && sp=\"${{sp:+$sp,}}$s\"; done; "
            "echo SU_PATHS=$sp; "
            f"st=''; for d in {sd_checks}; do [ -e \"/sdcard/$d\" ] && st=\"${{st:+$st,}}$d\"; done; "
            "echo SD_TRIG=$st"
        )
        _, out = self._sh(cmd, timeout=20)
        return out or ""

    def integrity_status(self) -> dict:
        """14/12o · Đọc trạng thái ẩn root + Play Integrity trên máy thật (chẩn đoán rõ cả máy đã root lẫn máy chưa root)."""
        rm = self._root_mode()
        pub = self._probe_public_integrity()
        if not rm:
            st = parse_integrity_status("ROOTED=0\nROOT_KIND=none\n" + pub)
            st["rooted"] = False
            return st
        inner = (
            "if command -v magisk >/dev/null 2>&1 || [ -d /data/adb/magisk ]; then echo ROOT_KIND=magisk; "
            "elif command -v ksud >/dev/null 2>&1 || [ -d /data/adb/ksu ]; then echo ROOT_KIND=ksu; "
            "elif command -v apd >/dev/null 2>&1 || [ -d /data/adb/ap ]; then echo ROOT_KIND=apatch; "
            "else echo ROOT_KIND=su_other; fi; "
            "echo ZYGISK=$(magisk --sqlite \"SELECT value FROM settings WHERE key=\\\"zygisk\\\"\" 2>/dev/null | sed -n \"s/.*value=//p\" | head -1); "
            "echo DENYLIST=$(magisk --sqlite \"SELECT value FROM settings WHERE key=\\\"denylist\\\"\" 2>/dev/null | sed -n \"s/.*value=//p\" | head -1); "
            f"D_PIF=''; "
            f"if [ -d {PIF_MOD_DIR} ] && [ ! -f {PIF_MOD_DIR}/disable ] && [ ! -f {PIF_MOD_DIR}/remove ]; then echo PIF=1; D_PIF={PIF_MOD_DIR}; "
            f"echo PIF_VER=$(sed -n \"s/^version=//p\" {PIF_MOD_DIR}/module.prop 2>/dev/null | head -1); "
            "else echo PIF=0; fi; "
            f"if [ -f {PIF_UPDATE_DIR}/module.prop ]; then echo PIF_STAGE=1; [ -z \"$D_PIF\" ] && D_PIF={PIF_UPDATE_DIR}; "
            f"else echo PIF_STAGE=0; fi; "
            "if [ -n \"$D_PIF\" ] && { [ -s \"$D_PIF/custom.pif.prop\" ] || [ -s \"$D_PIF/custom.pif.json\" ] || [ -s \"$D_PIF/pif.prop\" ] || [ -s \"$D_PIF/pif.json\" ]; }; then "
            "echo PIF_FP=1; "
            "echo PIF_SP=$(sed -n \"s/^spoofProvider=//p\" \"$D_PIF/custom.pif.prop\" 2>/dev/null | tr -d '\\r' | head -1); "
            "else echo PIF_FP=0; fi; "
            f"if [ -d {ZA_MOD_DIR} ] && [ ! -f {ZA_MOD_DIR}/disable ] && [ ! -f {ZA_MOD_DIR}/remove ]; then echo ZA=1; else echo ZA=0; fi; "
            f"[ -f {ZA_UPDATE_DIR}/module.prop ] && echo ZA_STAGE=1 || echo ZA_STAGE=0; "
            "[ -d /data/adb/tricky_store ] && echo TRICKY=1 || echo TRICKY=0; "
            f"[ -x {INTEGRITY_PROPS_DEV} ] && echo PROPS_SH=1 || echo PROPS_SH=0; "
            "echo VB=$(getprop ro.boot.verifiedbootstate); echo WB=$(getprop ro.boot.warranty_bit)"
        )
        _, out = self._root_sh(inner, timeout=25, mode=rm)
        # Merge public probe first, root probe second (root values override VB/WB if both present)
        st = parse_integrity_status("ROOTED=1\n" + pub + "\n" + (out or ""))
        st["rooted"] = True
        st["root_mode"] = rm
        return st

    def hide_magisk_manager(self, root_mode: str = None) -> bool:
        """14/12k · Ẩn hoàn toàn app Magisk Manager (com.topjohnwu.magisk) khỏi PackageManager để game không quét thấy:
        sao lưu APK vào /data/adb/cb_magisk_bak.apk rồi gỡ gói ở user 0 (magiskd, su, magisk --sqlite vẫn hoạt động bình thường)."""
        rm = root_mode or self._root_mode()
        if not rm:
            return False
        _, chk = self._sh("pm path com.topjohnwu.magisk", timeout=15)
        m = re.search(r"^package:(\S+)", chk or "", re.M)
        if not m:
            return True  # đã ẩn / không có app com.topjohnwu.magisk
        apk_path = m.group(1).strip()
        # Chỉ gỡ khi magiskd + magisk --sqlite chắc chắn chạy độc lập được
        _, mg_ok = self._root_sh("magisk --sqlite \"SELECT key FROM settings LIMIT 1\" >/dev/null 2>&1 && echo MG_OK", timeout=15, mode=rm)
        if "MG_OK" not in (mg_ok or ""):
            return False
        self._root_sh(
            f"[ -f {MAGISK_APK_BAK} ] || cp -f {shlex.quote(apk_path)} {MAGISK_APK_BAK} 2>/dev/null; "
            "pm uninstall --user 0 com.topjohnwu.magisk 2>/dev/null || pm uninstall com.topjohnwu.magisk 2>/dev/null; true",
            timeout=25,
            mode=rm,
        )
        _, chk2 = self._sh("pm path com.topjohnwu.magisk", timeout=15)
        return "package:" not in (chk2 or "")

    def setup_integrity(
        self,
        pif_zip: str = "",
        push_fn=None,
        run_autopif: bool = True,
        clear_gms: bool = False,
        force_pif: bool = False,
        pif_prop: str = "",
        hide_magisk_app: bool = True,
        za_zip: str = "",
        ts_zip: str = "",
        keybox_xml: str = "",
    ) -> dict:
        """14/12o · #181: Cài trọn bộ ẩn root + vượt xác minh thiết bị (Play Integrity + game chống root như Realm of Legends) cho máy thật đã root:
        1. Cài + chạy ngay /data/adb/post-fs-data.d/cb_integrity.sh & /data/adb/service.d/cb_integrity_late.sh (che bootloader/Knox/vbmeta/debug/test-keys/QEMU).
        2. Cài module PlayIntegrityFork + Zygisk-Assistant (ẩn dấu vết Zygisk & mount khỏi game trong DenyList).
        3. Đẩy custom.pif.prop chuẩn (spoofProvider=1 + spoofVendingFinger=1 khi không có TrickyStore) vào cả modules và modules_update;
           nếu thiếu mới chạy autopif4.sh trên máy & sửa spoofProvider=1.
        4. Bật Magisk Zygisk + Enforce DenyList + thêm toàn bộ app/game chưa cấp root (gồm cả tiến trình phụ) vào DenyList,
           đồng thời gỡ com.google.android.gms & com.android.vending khỏi DenyList khi có PIFork; cập nhật TrickyStore target.txt nếu có.
        5. Xoá cache DroidGuard GMS (dg.db / app_dg_cache — không đăng xuất tài khoản Google) + killpi.sh để game nhận verdict mới ngay.
        6. Ẩn gói com.topjohnwu.magisk (sao lưu APK trước vào /data/adb/cb_magisk_bak.apk)."""
        rm = self._root_mode()
        if not rm:
            st0 = self.integrity_status()
            reason = "; ".join(st0.get("issues") or ()) or "Máy thật chưa có quyền root (Magisk)."
            return {
                "ok": False,
                "rooted": False,
                "clean_stock": bool(st0.get("clean_stock")),
                "spoofed_rom": bool(st0.get("spoofed_rom")),
                "needs_reboot": False,
                "issues": st0.get("issues") or [reason],
                "status": st0,
                "msg": reason,
            }

        before = self.integrity_status()
        root_kind = before.get("root_kind") or self._detect_root_kind(rm)
        props_ok = self.install_integrity_props(force=True, root_mode=rm)
        try:
            self.harden_game_anticheat(rooted=True)
        except Exception:
            pass

        def _mod_inst_cmd(rpath: str) -> str:
            if root_kind == "ksu":
                return f"ksud module install {rpath} 2>&1"
            if root_kind == "apatch":
                return f"apd module install {rpath} 2>&1"
            return f"magisk --install-module {rpath} 2>&1"

        pif_active = bool(before.get("pif_installed"))
        pif_staged = bool(before.get("pif_staged"))
        pif_installed = pif_active or pif_staged
        newly_installed_pif = False
        if (not pif_installed or force_pif) and pif_zip and push_fn and os.path.isfile(pif_zip):
            rzip = "/data/local/tmp/cb_pif.zip"
            try:
                push_fn(pif_zip, rzip, 90)
                _, mo = self._root_sh(
                    f"{_mod_inst_cmd(rzip)}; rm -f {rzip}; "
                    f"if [ -f {PIF_UPDATE_DIR}/module.prop ] || [ -f {PIF_MOD_DIR}/module.prop ]; then echo PIF_MOD_VERIFIED; fi",
                    timeout=60,
                    mode=rm,
                )
                mo_low = (mo or "").lower()
                if (
                    "pif_mod_verified" in mo_low
                    or "done" in mo_low
                    or "success" in mo_low
                    or "reboot" in mo_low
                    or "playintegrity" in mo_low
                ):
                    pif_installed = True
                    pif_staged = True
                    newly_installed_pif = True
                else:
                    self.log(f"[realphone] cài PlayIntegrityFork thất bại: {(mo or '')[:180]}")
            except Exception as e:
                self.log(f"[realphone] đẩy PlayIntegrityFork lỗi: {e}")

        # 14/12o · #181: Cài Zygisk-Assistant để ẩn hoàn toàn dấu vết Zygisk & mount trước game chống root
        za_active = bool(before.get("zygisk_assistant"))
        za_staged = bool(before.get("zygisk_assistant_staged"))
        za_installed = za_active or za_staged
        newly_installed_za = False
        if (not za_installed) and za_zip and push_fn and os.path.isfile(za_zip):
            rzazip = "/data/local/tmp/cb_za.zip"
            try:
                push_fn(za_zip, rzazip, 90)
                _, zmo = self._root_sh(
                    f"{_mod_inst_cmd(rzazip)}; rm -f {rzazip}; "
                    f"if [ -f {ZA_UPDATE_DIR}/module.prop ] || [ -f {ZA_MOD_DIR}/module.prop ]; then echo ZA_MOD_VERIFIED; fi",
                    timeout=60,
                    mode=rm,
                )
                zmo_low = (zmo or "").lower()
                if "za_mod_verified" in zmo_low or "done" in zmo_low or "success" in zmo_low or "reboot" in zmo_low:
                    za_installed = True
                    za_staged = True
                    newly_installed_za = True
            except Exception as e:
                self.log(f"[realphone] đẩy Zygisk-Assistant lỗi: {e}")

        # Lấy danh sách app bên thứ 3 CHƯA được cấp quyền root (+ tiến trình phụ từ dumpsys package)
        _, out_3 = self._sh("pm list packages -U -3", timeout=25)
        out_pol = ""
        if root_kind == "magisk":
            _, out_pol = self._root_sh(
                f'magisk --sqlite "SELECT uid FROM policies WHERE policy={MAGISK_POLICY_ALLOW} AND uid >= 10000"',
                timeout=15,
                mode=rm,
            )
        allow_uids = set(parse_magisk_uids(out_pol))
        hide_pkgs = []
        unhide_pkgs = []
        for raw in (out_3 or "").splitlines():
            m = re.match(r"^\s*package:(\S+)\s+uid:(\d+)", raw)
            if not m:
                continue
            pk, u = m.group(1).strip(), int(m.group(2))
            if u in allow_uids:
                unhide_pkgs.append(pk)
            else:
                hide_pkgs.append(pk)

        hide_procs = {}
        if hide_pkgs and root_kind == "magisk":
            _, dmp = self._sh("dumpsys package packages | grep -E 'Package \\[|processName='", timeout=20)
            hide_procs = parse_pkg_processes(dmp, hide_pkgs)

        if root_kind == "magisk":
            dl_cmds = build_zygisk_denylist_cmds(
                hide_pkgs,
                unhide_pkgs,
                pif_installed=pif_installed,
                hide_procs=hide_procs,
            )
            if rm == "su_c" and len(dl_cmds) <= 15:
                for cmd in dl_cmds:
                    self._sh(cmd, timeout=20)
            else:
                # Gộp theo từng cụm 25 lệnh để chạy nhanh (chỉ 1-2 lần adb shell cho hàng chục app)
                inner_parts = []
                for c in dl_cmds:
                    if c.startswith("su -c '") and c.endswith("'"):
                        inner_parts.append(c[7:-1])
                    elif c.startswith('su -c "') and c.endswith('"'):
                        inner_parts.append(c[7:-1].replace('\\"', '"').replace("\\\\", "\\"))
                    else:
                        inner_parts.append(c)
                for i in range(0, len(inner_parts), 25):
                    chunk = "; ".join(inner_parts[i : i + 25])
                    self._root_sh(chunk, timeout=30, mode=rm)

        # Cập nhật custom.pif.prop (ưu tiên file vân tay Pixel Canary lấy sẵn từ máy chủ -> không bị lỗi mạng/wget trong điện thoại)
        autopif_ok = False
        prop_txt = ""
        if pif_prop:
            if os.path.isfile(pif_prop):
                try:
                    prop_txt = open(pif_prop, encoding="utf-8", errors="replace").read()
                except OSError:
                    prop_txt = ""
            elif pif_prop_ok(pif_prop):
                prop_txt = pif_prop
        if pif_installed:
            if prop_txt and pif_prop_ok(prop_txt):
                b64_p = base64.b64encode(prop_txt.encode("utf-8")).decode("ascii")
                _, po = self._root_sh(
                    f"WROTE=0; for D in {PIF_MOD_DIR} {PIF_UPDATE_DIR}; do "
                    "[ -d \"$D\" ] || continue; "
                    f"echo {b64_p} | base64 -d > \"$D/custom.pif.prop\" && chmod 644 \"$D/custom.pif.prop\" && rm -f \"$D/custom.pif.json\" \"$D/pif.json\"; "
                    "if [ -d /data/adb/tricky_store ]; then sed -i 's/^spoofProvider=.*/spoofProvider=0/' \"$D/custom.pif.prop\" 2>/dev/null; fi; "
                    "[ -s \"$D/custom.pif.prop\" ] && WROTE=1; "
                    "done; "
                    f"[ -f {PIF_MOD_DIR}/killpi.sh ] && sh {PIF_MOD_DIR}/killpi.sh 2>&1 || true; "
                    "rm -rf /data/data/com.google.android.gms/app_dg_cache/* /data/data/com.google.android.gms/databases/dg.db* 2>/dev/null || true; "
                    "killall com.google.android.gms.unstable com.android.vending 2>/dev/null || true; "
                    "[ \"$WROTE\" = 1 ] && echo PIF_FP_OK; echo AUTOPIF_DONE",
                    timeout=40,
                    mode=rm,
                )
                autopif_ok = "PIF_FP_OK" in (po or "")
            if (not autopif_ok) and run_autopif:
                _, ao = self._root_sh(
                    f"D=''; [ -d {PIF_MOD_DIR} ] && D={PIF_MOD_DIR}; [ -z \"$D\" ] && [ -d {PIF_UPDATE_DIR} ] && D={PIF_UPDATE_DIR}; "
                    "if [ -n \"$D\" ]; then "
                    "  [ -f \"$D/autopif4.sh\" ] && sh \"$D/autopif4.sh\" 2>&1 || { [ -f \"$D/autopif2.sh\" ] && sh \"$D/autopif2.sh\" 2>&1; }; "
                    "  if [ ! -d /data/adb/tricky_store ] && [ -s \"$D/custom.pif.prop\" ]; then "
                    "    sed -i 's/^spoofProvider=0/spoofProvider=1/; s/^spoofVendingFinger=0/spoofVendingFinger=1/' \"$D/custom.pif.prop\" 2>/dev/null; "
                    "  fi; "
                    "  [ -f \"$D/killpi.sh\" ] && sh \"$D/killpi.sh\" 2>&1 || true; "
                    "  [ -s \"$D/custom.pif.prop\" ] || [ -s \"$D/custom.pif.json\" ] && echo PIF_FP_OK; "
                    "fi; "
                    "rm -rf /data/data/com.google.android.gms/app_dg_cache/* /data/data/com.google.android.gms/databases/dg.db* 2>/dev/null || true; "
                    "killall com.google.android.gms.unstable com.android.vending 2>/dev/null || true; "
                    "echo AUTOPIF_DONE",
                    timeout=60,
                    mode=rm,
                )
                autopif_ok = ("PIF_FP_OK" in (ao or "")) or (
                    "AUTOPIF_DONE" in (ao or "") and "error:" not in (ao or "").lower() and "not found" not in (ao or "").lower()
                )

        # 14/12o + 15/12f + 15/12r1 · #181/#190/#191/#192: Phối hợp thông minh PlayIntegrityFork & TrickyStore:
        #   - Chỉ cài / bật TrickyStore khi có keybox.xml hợp lệ (tránh cài TrickyStore thiếu keybox làm hỏng PlayIntegrityFork spoofProvider=1)
        #   - Khi có keybox.xml hợp lệ: ghi keybox.xml + security_patch.txt + target.txt (thêm '!' cho leaf-gen) vượt Keystore2 ErrorCode(-1000) & đạt STRONG/DEVICE
        has_valid_kb = valid_keybox_xml(keybox_xml)
        ts_installed = bool(before.get("tricky_store"))
        newly_installed_ts = False
        if (not ts_installed) and has_valid_kb and ts_zip and push_fn and os.path.isfile(ts_zip):
            rtszip = "/data/local/tmp/cb_ts.zip"
            try:
                push_fn(ts_zip, rtszip, 90)
                _, tmo = self._root_sh(
                    f"{_mod_inst_cmd(rtszip)}; rm -f {rtszip}; "
                    f"mkdir -p /data/adb/tricky_store; "
                    f"if [ -f {TS_UPDATE_DIR}/module.prop ] || [ -f {TS_MOD_DIR}/module.prop ]; then echo TS_MOD_VERIFIED; fi",
                    timeout=60,
                    mode=rm,
                )
                if "TS_MOD_VERIFIED" in (tmo or "") or "done" in (tmo or "").lower() or "success" in (tmo or "").lower():
                    ts_installed = True
                    newly_installed_ts = True
            except Exception as e:
                self.log(f"[realphone] đẩy TrickyStore lỗi: {e}")
        if ts_installed:
            if has_valid_kb and push_fn:
                try:
                    push_fn(keybox_xml, "/data/local/tmp/cb_keybox.xml", 30)
                    self._root_sh(
                        "mkdir -p /data/adb/tricky_store && mv -f /data/local/tmp/cb_keybox.xml /data/adb/tricky_store/keybox.xml && chmod 600 /data/adb/tricky_store/keybox.xml",
                        timeout=15,
                        mode=rm,
                    )
                except Exception:
                    pass
            # Chỉ tạm tắt module TrickyStore rỗng nếu chắc chắn máy báo NO_KB (không có keybox.xml); ngược lại đồng bộ target.txt + security_patch.txt
            _, kb_chk = self._root_sh('[ -s /data/adb/tricky_store/keybox.xml ] && echo HAS_KB || echo NO_KB', timeout=10, mode=rm)
            if "NO_KB" in (kb_chk or "") and not has_valid_kb:
                self._root_sh(f"[ -d {TS_MOD_DIR} ] && touch {TS_MOD_DIR}/disable; true", timeout=10, mode=rm)
            else:
                self._root_sh(f"rm -f {TS_MOD_DIR}/disable 2>/dev/null; true", timeout=10, mode=rm)
                ts_pkgs = ["com.google.android.gms!", "com.android.vending!", "com.google.android.gsf!"] + [
                    (p + "!") for p in hide_pkgs if p not in ("com.google.android.gms", "com.android.vending", "com.google.android.gsf")
                ]
                ts_txt = "\n".join(dict.fromkeys(ts_pkgs)) + "\n"
                b64_ts = base64.b64encode(ts_txt.encode("utf-8")).decode("ascii")
                sp_txt = "all=2025-11-05\n"
                if pif_prop and os.path.isfile(pif_prop):
                    try:
                        m_sp = re.search(r"SECURITY_PATCH=(\d{4}-\d{2}-\d{2})", open(pif_prop, encoding="utf-8", errors="replace").read())
                        if m_sp:
                            sp_txt = f"all={m_sp.group(1)}\n"
                    except OSError:
                        pass
                b64_sp = base64.b64encode(sp_txt.encode("utf-8")).decode("ascii")
                self._root_sh(
                    f"mkdir -p /data/adb/tricky_store && echo {b64_ts} | base64 -d > /data/adb/tricky_store/target.txt && chmod 644 /data/adb/tricky_store/target.txt "
                    f"&& echo {b64_sp} | base64 -d > /data/adb/tricky_store/security_patch.txt && chmod 644 /data/adb/tricky_store/security_patch.txt",
                    timeout=15,
                    mode=rm,
                )

        magisk_hidden = False
        if hide_magisk_app and root_kind == "magisk":
            magisk_hidden = self.hide_magisk_manager(root_mode=rm)

        if clear_gms:
            self._sh("pm clear com.android.vending; pm clear com.google.android.gms", timeout=40)

        needs_reboot = (not before.get("zygisk")) or newly_installed_pif or (pif_staged and not pif_active) or newly_installed_za or (za_staged and not za_active) or newly_installed_ts
        core_ok = bool(props_ok) and (pif_installed if (pif_zip or pif_active) else True)
        if pif_installed and run_autopif and not autopif_ok and not before.get("pif_fp"):
            core_ok = False
        extra_procs_n = sum(len(v) for v in hide_procs.values())
        msg = (
            f"{'Đã bật' if core_ok else 'Chưa hoàn tất'} ẩn root & Play Integrity "
            f"(resetprop={'OK' if props_ok else 'lỗi'} · Zygisk+DenyList cho {len(hide_pkgs)} app"
            + (f" +{extra_procs_n} tiến trình phụ" if extra_procs_n else "")
            + (f" · PlayIntegrityFork={'OK (chờ reboot)' if (pif_staged and not pif_active) else ('OK' if pif_installed else 'CHƯA CÀI')}" if pif_installed or pif_zip else "")
            + (f" · Zygisk-Assistant={'OK (chờ reboot)' if (za_staged and not za_active) else 'OK'}" if za_installed else "")
            + (f" · vân tay PIF={'OK' if autopif_ok else ('có sẵn' if before.get('pif_fp') else 'CHƯA CÓ')}" if pif_installed else "")
            + (" · đã ẩn app Magisk" if magisk_hidden else "")
            + ("). Khởi động lại máy 1 lần" + (" (qua Recovery cho S10)" if model_root_via_recovery(self.model, before.get("hardware", "")) else "") + " để Zygisk & PlayIntegrityFork có hiệu lực!" if needs_reboot else ").")
        )
        return {
            "ok": core_ok,
            "rooted": True,
            "root_kind": root_kind,
            "props_ok": props_ok,
            "pif": pif_installed,
            "pif_staged": pif_staged and not pif_active,
            "zygisk_assistant": za_installed,
            "autopif": autopif_ok or bool(before.get("pif_fp")),
            "magisk_hidden": magisk_hidden,
            "hidden_count": len(hide_pkgs),
            "hidden_procs": extra_procs_n,
            "needs_reboot": needs_reboot,
            "recovery_reboot": model_root_via_recovery(self.model, before.get("hardware", "")),
            "msg": msg,
        }
