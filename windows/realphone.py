# -*- coding: utf-8 -*-
# cb-gen: 2026121409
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
import os
import re
import shlex
import time

# ---------------------------------------------------------------------------
# Hằng số gói ứng dụng & màn chính
# ---------------------------------------------------------------------------

LAUNCHER_PKG = "vn.cloudblue.launcher"
LAUNCHER_HOME = "vn.cloudblue.launcher/.Home"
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

# Khách chỉ thấy các app này (+ app khách tự cài)
KEEP_VISIBLE = {
    "com.android.chrome",
    "com.android.vending",
}

# 05/12 (Claude): chỉ ẩn BIỂU TƯỢNG (tắt đúng 1 activity, cần root) — app vẫn chạy ngầm. Magisk: khách mở ra tắt quyền root của shell
# là máy không tự xoá sạch được nữa. Mở lại khi cần: adb shell su -c 'pm enable com.topjohnwu.magisk/.ui.MainActivity'
# 09/12c (chủ 05:00 "chỉ để app Magisk + CH Play + Chrome"): KHÔNG ẩn Magisk nữa — để khách thấy công cụ root.
# Root vẫn khoá như cũ (root_access chỉ ADB + tự từ chối app) để khách không tắt được quyền dọn máy.
HIDE_ICON = ()
SHOW_ICON = ("com.topjohnwu.magisk/.ui.MainActivity",)   # máy đã bị ẩn từ bản 05/12 → bật lại biểu tượng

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


def plan_icon_hide(comps) -> list:
    """09/12d (chủ 05:00 "chỉ để Magisk + CH Play + Chrome"): app có biểu tượng mà KHÔNG được tắt cả gói
    chỉ vì tên chứa từ khoá mạng (vd com.kt.wificm — KT WiFi Manager) → chỉ ẩn BIỂU TƯỢNG (cần root), app vẫn chạy.
    Gói trong NEVER_TOUCH chính xác (Cài đặt, Magisk, CloudBlue…) hoặc tiền tố cấm → không đụng."""
    out = []
    for c in comps or ():
        pkg = c.split("/", 1)[0]
        if pkg in NEVER_TOUCH or pkg.startswith(NEVER_TOUCH_PREFIXES):
            continue
        if any(kw in pkg.lower() for kw in NEVER_TOUCH_KEYWORDS):
            out.append(c)
    return out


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


def model_root_via_recovery(model: str) -> bool:
    """True cho dòng Galaxy S10 (SM-G970*, G973*, G975*, G977*) chỉ có root khi khởi động qua recovery."""
    return bool(_S10_RE.match((model or "").strip()))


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
    return bool(re.search(r"Override\s+size:\s*\d+x\d+", out or "", re.IGNORECASE))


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
#   · user restriction no_factory_reset: chặn khôi phục cài đặt gốc trong Cài đặt (mất root + Gỡ lỗi USB = máy chết với cửa hàng).
#   · 06/12a TỰ NỐI LẠI USB (tin chủ shop 06/12 04:39): máy chủ (PC) sập / khởi động lại → cáp vẫn có điện nhưng điện thoại KHÔNG
#     nối lại dữ liệu (S10 thật: 04:14 có điện, USB_STATE đứng ở DISCONNECTED 26 phút tới khi rút cáp cắm lại). Có điện từ máy tính
#     (power_supply/usb/online=1) mà cổng USB chưa 'configured' liên tục ≥ 60 giây → ghi disconnect / connect vào soft_connect của
#     UDC (máy cũ không có thì tắt-bật sys.usb.config). 4 lần đầu mỗi 60 giây, sau đó 10 phút / lần (cục sạc thường / PC tắt hẳn).
# Admin cần tắt hẳn 1 máy: đặt trạng thái 🚫 Tắt trong admin › 📱 Máy thật → cloudphoned gỡ cbguard (remove_guard).
# ---------------------------------------------------------------------------
GUARD_VER = "14.12e"   # b: GPU Exynos đọc gpu_freq_table · c: 100% = trả xung về gốc · d: giữ khoá GPU mỗi 0,5 giây (epic Samsung hay nhả) · e: ít tốn CPU (resetprop -w + fifo)
                       # 06.12a: TỰ NỐI LẠI USB — máy chủ sập / khởi động lại mà điện thoại có điện nhưng không nối dữ liệu → tự rút-cam cổng USB bằng phần mềm
                       # 14.12d: HỖ TRỢ BOX P30 LAN/OTG — giữ mở ADB TCP 5555 qua khởi động lại (khi có eth0/usb0 hoặc /data/adb/cb_lan_adb) + usb_fix bỏ qua khi đang chạy OTG Ethernet
                       # 14.12e: ẨN ROOT & PLAY INTEGRITY — tự resetprop che bootloader/Knox + tự đưa app/game không xin root vào Magisk DenyList (sửa lỗi game báo rooted/device could not be verified trên máy thật)
GUARD_DEV = "/data/adb/service.d/cbguard.sh"
INTEGRITY_PROPS_DEV = "/data/adb/post-fs-data.d/cb_integrity.sh"
PIF_MOD_DIR = "/data/adb/modules/playintegrityfix"
PIF_GH_URLS = (
    "https://github.com/osm0sis/PlayIntegrityFork/releases/latest/download/PlayIntegrityFork-v19.zip",
    "https://github.com/osm0sis/PlayIntegrityFork/releases/download/v19/PlayIntegrityFork-v19.zip",
)
PIF_GH_API = "https://api.github.com/repos/osm0sis/PlayIntegrityFork/releases/latest"
GUARD_PID = "/data/adb/cbguard.pid"
GUARD_WPID = "/data/adb/cbguard.wpid"   # tiến trình con canh tắt nguồn (resetprop -w)
GUARD_ON = True            # cloudphoned đặt theo REAL_GUARD trong cloudphone.conf
PERF_PCT = 85              # cloudphoned đặt theo REAL_PERF_PCT (50–100; 100 = không giới hạn)

_GUARD_SH = """#!/system/bin/sh
# cbguard __VER__ (CloudBlue) - may that cho thue: TAT NGUON -> KHOI DONG LAI; giu Go loi USB + tu noi lai USB; CPU/GPU toi da __PCT__%
PCT=__PCT__
RB=__RB__
R=${CBG_ROOT:-}
PF=$R/data/adb/cbguard.pid
WF=$R/data/adb/cbguard.wpid
FF=$R/data/adb/cbguard.fifo
LG=$R/data/adb/cbguard.log
lg() { [ -f $LG ] && [ $(wc -c < $LG) -gt 65536 ] && : > $LG; echo "$(date '+%d/%m %H:%M:%S') $*" >> $LG; }
sd() {
  case "$1" in
    0*thermal*|0*battery*) ;;
    0*) lg "khach TAT NGUON ($1) -> khoi dong lai"; setprop sys.powerctl "$RB"; return 1 ;;
  esac
  return 0
}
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
best_le() { b=0; for f in $2; do [ "$f" -le "$1" ] 2>/dev/null && [ "$f" -gt "$b" ] && b=$f; done; echo $b; }
GF=; GT=
cap() {
  GF=; GT=
  for p in $R/sys/devices/system/cpu/cpufreq/policy*; do
    [ -f $p/cpuinfo_max_freq ] || continue
    mx=$(cat $p/cpuinfo_max_freq); lim=$((mx * PCT / 100))
    b=$(best_le $lim "$(cat $p/scaling_available_frequencies 2>/dev/null)")
    [ "$b" -gt 0 ] || b=$lim
    [ "$(cat $p/scaling_max_freq 2>/dev/null)" = "$b" ] || echo $b > $p/scaling_max_freq 2>/dev/null
  done
  g=$R/sys/kernel/gpu
  gt=$g/gpu_available_frequencies; [ -f $gt ] || gt=$g/gpu_freq_table
  if [ -f $g/gpu_max_clock ] && [ -f $gt ]; then
    fs=$(cat $gt); mx=0
    for f in $fs; do [ "$f" -gt "$mx" ] 2>/dev/null && mx=$f; done
    b=$(best_le $((mx * PCT / 100)) "$fs")
    [ "$b" -gt 0 ] && [ "$(cat $g/gpu_max_clock)" != "$b" ] && echo $b > $g/gpu_max_clock 2>/dev/null
    [ "$b" -gt 0 ] && [ "$b" -lt "$mx" ] && { GF=$g/gpu_max_clock; GT=$b; }
  fi
  k=$R/sys/class/kgsl/kgsl-3d0/devfreq
  if [ -f $k/max_freq ] && [ -f $k/available_frequencies ]; then
    fs=$(cat $k/available_frequencies); mx=0
    for f in $fs; do [ "$f" -gt "$mx" ] 2>/dev/null && mx=$f; done
    b=$(best_le $((mx * PCT / 100)) "$fs")
    [ "$b" -gt 0 ] && [ "$(cat $k/max_freq)" != "$b" ] && echo $b > $k/max_freq 2>/dev/null
    [ -z "$GT" ] && [ "$b" -gt 0 ] && [ "$b" -lt "$mx" ] && { GF=$k/max_freq; GT=$b; }
  fi
  return 0
}
keep_adb() {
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
hide_root_apps() {
  # 14.12e: che dau hieu mo khoa bootloader/Knox bang resetprop + tu them app/game khong cap root vao Magisk DenyList
  if command -v resetprop >/dev/null 2>&1; then
    [ "$(getprop ro.boot.verifiedbootstate)" = "green" ] || resetprop -n ro.boot.verifiedbootstate green 2>/dev/null
    [ "$(getprop ro.boot.veritymode)" = "enforcing" ] || resetprop -n ro.boot.veritymode enforcing 2>/dev/null
    [ "$(getprop ro.boot.vbmeta.device_state)" = "locked" ] || resetprop -n ro.boot.vbmeta.device_state locked 2>/dev/null
    [ "$(getprop ro.boot.flash.locked)" = "1" ] || resetprop -n ro.boot.flash.locked 1 2>/dev/null
    [ "$(getprop ro.boot.warranty_bit)" = "0" ] || resetprop -n ro.boot.warranty_bit 0 2>/dev/null
    [ "$(getprop ro.warranty_bit)" = "0" ] || resetprop -n ro.warranty_bit 0 2>/dev/null
    [ "$(getprop ro.vendor.boot.warranty_bit)" = "0" ] || resetprop -n ro.vendor.boot.warranty_bit 0 2>/dev/null
    [ "$(getprop ro.vendor.warranty_bit)" = "0" ] || resetprop -n ro.vendor.warranty_bit 0 2>/dev/null
    [ "$(getprop ro.is_ever_orange)" = "0" ] || resetprop -n ro.is_ever_orange 0 2>/dev/null
    [ "$(getprop sys.oem_unlock_allowed)" = "0" ] || resetprop -n sys.oem_unlock_allowed 0 2>/dev/null
    [ "$(getprop ro.build.tags)" = "test-keys" ] && resetprop -n ro.build.tags release-keys 2>/dev/null
    [ "$(getprop ro.build.type)" = "userdebug" ] && resetprop -n ro.build.type user 2>/dev/null
  fi
  command -v magisk >/dev/null 2>&1 || return 0
  [ -f "$R/data/adb/cb_no_autohide" ] && return 0
  magisk --denylist status >/dev/null 2>&1 || magisk --denylist enable >/dev/null 2>&1
  if [ -d "$R/data/adb/modules/playintegrityfix" ] && [ ! -f "$R/data/adb/modules/playintegrityfix/disable" ]; then
    magisk --denylist rm com.google.android.gms >/dev/null 2>&1
  fi
  allow_u=$(magisk --sqlite "SELECT uid FROM policies WHERE policy=2 AND uid>=10000" 2>/dev/null | tr '\n' ' ')
  cur_dl=$(magisk --denylist ls 2>/dev/null)
  pm list packages -U -3 2>/dev/null | while IFS= read -r ln; do
    case "$ln" in package:*) ;; *) continue ;; esac
    pk=${ln#package:}; pk=${pk%% *}
    uid=${ln##*uid:}
    case "$pk" in ''|com.topjohnwu.magisk|vn.cloudblue.*|shop.blueroblox.*) continue ;; esac
    case " $allow_u " in *"uid=$uid "*|*" $uid "*) continue ;; esac
    case "$cur_dl" in *"$pk|"*) continue ;; esac
    magisk --denylist add "$pk" >/dev/null 2>&1
  done
}
[ -z "$CBG_ONCE" ] && start_watch
lg "chay ban __VER__ (PCT=$PCT RB=$RB canh=$WATCH ngu=$ZF)"
n=0
while true; do
  if [ "$WATCH" != 1 ]; then sd "$(getprop sys.shutdown.requested)" || { [ -n "$CBG_ONCE" ] || sleep 5; }; fi
  if [ $((n % 60)) -eq 0 ]; then
    cap; keep_adb; keep_lan_adb; usb_fix; hide_root_apps
    if [ "$WATCH" = 1 ]; then
      w=$(cat $WF 2>/dev/null)
      if [ -z "$w" ] || ! grep -q cbguard /proc/$w/cmdline 2>/dev/null; then lg "tien trinh canh tat nguon da dung -> chay lai"; start_watch; fi
    fi
  fi
  # GPU: dich vu epic cua Samsung nha khoa gpu_max_clock vai giay / lan -> dat lai ngay (read la lenh san cua shell, khong tao tien trinh)
  if [ -n "$GT" ]; then gv=; read gv < $GF 2>/dev/null; [ "$gv" = "$GT" ] || echo $GT > $GF 2>/dev/null; fi
  [ -n "$CBG_ONCE" ] && exit 0
  n=$((n + 1)); zz 0.5
done
"""


def guard_script(perf_pct=PERF_PCT, model: str = "") -> str:
    """Hàm thuần: nội dung cbguard.sh. S10 (root qua recovery) khởi động lại vào recovery để giữ Magisk."""
    try:
        pct = int(perf_pct)
    except (TypeError, ValueError):
        pct = 85
    pct = max(50, min(100, pct))
    rb = "reboot,recovery" if model_root_via_recovery(model) else "reboot,cbguard"
    return _GUARD_SH.replace("__VER__", GUARD_VER).replace("__PCT__", str(pct)).replace("__RB__", rb)


_INTEGRITY_PROPS_SH = """#!/system/bin/sh
# cb_integrity 14.12e (CloudBlue) - che thuoc tinh mo khoa bootloader / Knox o giai doan post-fs-data (truoc Play Services & game)
command -v resetprop >/dev/null 2>&1 || exit 0
resetprop -n ro.boot.verifiedbootstate green 2>/dev/null
resetprop -n ro.boot.veritymode enforcing 2>/dev/null
resetprop -n ro.boot.vbmeta.device_state locked 2>/dev/null
resetprop -n ro.boot.flash.locked 1 2>/dev/null
resetprop -n ro.boot.warranty_bit 0 2>/dev/null
resetprop -n ro.warranty_bit 0 2>/dev/null
resetprop -n ro.vendor.boot.warranty_bit 0 2>/dev/null
resetprop -n ro.vendor.warranty_bit 0 2>/dev/null
resetprop -n ro.is_ever_orange 0 2>/dev/null
resetprop -n sys.oem_unlock_allowed 0 2>/dev/null
[ "$(getprop ro.build.tags)" = "test-keys" ] && resetprop -n ro.build.tags release-keys 2>/dev/null
[ "$(getprop ro.build.type)" = "userdebug" ] && resetprop -n ro.build.type user 2>/dev/null
exit 0
"""


def integrity_props_script() -> str:
    """14/12e · Hàm thuần: nội dung /data/adb/post-fs-data.d/cb_integrity.sh che bootloader/Knox cho Play Integrity."""
    return _INTEGRITY_PROPS_SH


def build_zygisk_denylist_cmds(hide_pkgs=(), unhide_pkgs=(), pif_installed: bool = True) -> list:
    """14/12e · Hàm thuần: dựng lệnh bật Zygisk + Enforce DenyList + thêm/gỡ app trên Magisk.
    Lưu ý theo tài liệu PlayIntegrityFork: khi PIFork đang cài, KHÔNG đưa com.google.android.gms vào Enforce DenyList
    để hook Zygisk của PIFork nạp được vào com.google.android.gms.unstable."""
    cmds = [
        _magisk_sql_cmd("REPLACE INTO settings (key,value) VALUES('zygisk',1)"),
        _magisk_sql_cmd("REPLACE INTO settings (key,value) VALUES('denylist',1)"),
        "su -c 'magisk --denylist enable 2>/dev/null; true'",
    ]
    if pif_installed:
        cmds.append("su -c 'magisk --denylist rm com.google.android.gms 2>/dev/null; true'")
    skip = {"com.topjohnwu.magisk", LAUNCHER_PKG, "vn.cloudblue.realguard", "vn.cloudblue.xoay", "com.google.android.gms"}
    for pk in sorted({str(x).strip() for x in (unhide_pkgs or ()) if _PKG_RE.match(str(x or "").strip())}):
        cmds.append(f"su -c 'magisk --denylist rm {pk} 2>/dev/null; true'")
    for pk in sorted({str(x).strip() for x in (hide_pkgs or ()) if _PKG_RE.match(str(x or "").strip()) and str(x).strip() not in skip}):
        cmds.append(f"su -c 'magisk --denylist add {pk} 2>/dev/null; true'")
    return cmds


def parse_integrity_status(out: str) -> dict:
    """14/12e · Hàm thuần: đọc kết quả lệnh kiểm tra trạng thái ẩn root / Play Integrity trên máy thật."""
    kv = {}
    for ln in (out or "").splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            kv[k.strip()] = v.strip()
    zygisk = kv.get("ZYGISK") == "1"
    denylist = kv.get("DENYLIST") == "1"
    pif_inst = kv.get("PIF") == "1"
    pif_ver = kv.get("PIF_VER", "")
    pif_fp = kv.get("PIF_FP") == "1"
    props_sh = kv.get("PROPS_SH") == "1"
    vb = kv.get("VB", "")
    wb = kv.get("WB", "")
    issues = []
    if not zygisk:
        issues.append("Magisk chưa bật Zygisk (cần bật để chạy PlayIntegrityFork & ẩn root)")
    if not denylist:
        issues.append("Magisk chưa bật Enforce DenyList (app/game vẫn thấy mount root)")
    if not pif_inst:
        issues.append("Chưa cài module PlayIntegrityFork (Play Integrity không đạt DEVICE)")
    elif not pif_fp:
        issues.append("PlayIntegrityFork chưa có custom.pif.prop / custom.pif.json (cần chạy autopif)")
    if not props_sh or (vb and vb != "green") or (wb and wb not in ("0", "")):
        issues.append(f"Thuộc tính bootloader/Knox đang lộ (verifiedbootstate={vb or '?'}, warranty_bit={wb or '?'})")
    return {
        "zygisk": zygisk,
        "denylist": denylist,
        "pif_installed": pif_inst,
        "pif_ver": pif_ver,
        "pif_fp": pif_fp,
        "props_script": props_sh,
        "verified_boot": vb,
        "warranty_bit": wb,
        "ok": len(issues) == 0,
        "issues": issues,
    }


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


def parse_guard_status(out: str) -> dict:
    """Hàm thuần: kết quả lệnh kiểm cbguard → {'alive': bool, 'ver': str}."""
    s = out or ""
    m = re.search(r"cbguard ([0-9][0-9A-Za-z.]*)", s)
    p = re.search(r"^PCT=(\d+)\s*$", s, re.M)
    return {"alive": "GUARD_OK" in s, "ver": m.group(1) if m else "", "pct": int(p.group(1)) if p else 0}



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
        issues.append(f"còn {len(vis)} app hiện ngoài Chrome + CH Play + Magisk: {preview}")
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
    (r"app hiện ngoài Chrome|biểu tượng Magisk", "Công cụ tự tắt (ẩn) mọi app trừ Chrome + CH Play + Magisk — không gỡ, bật lại được.", True),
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
    (r"xoay màn hình", "Công cụ tự bật lại tự xoay, hướng dọc.", True),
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

    def _root_mode(self) -> str:
        """14/12j · #162 · Nhận diện cách chạy lệnh root: 'su_c' | 'direct' (adbd đã là uid=0) | 'su_0' | ''."""
        _, out = self._sh("su -c id", timeout=15)
        if "uid=0" in (out or ""):
            return "su_c"
        _, out0 = self._sh("id", timeout=10)
        if "uid=0" in (out0 or ""):
            return "direct"
        _, out2 = self._sh("su 0 id", timeout=10)
        if "uid=0" in (out2 or ""):
            return "su_0"
        return ""

    def _root_sh(self, inner_cmd: str, timeout: int = 30, mode: str = None):
        """Chạy lệnh shell bằng quyền root theo phương thức máy hỗ trợ."""
        m = mode or self._root_mode()
        if m == "direct":
            return self._sh(inner_cmd, timeout=timeout)
        if m == "su_0":
            return self._sh(f"su 0 sh -c {shlex.quote(inner_cmd)}", timeout=timeout)
        return self._sh(f"su -c {shlex.quote(inner_cmd)}", timeout=timeout)

    def has_root(self) -> bool:
        """Kiểm tra quyền root (su -c id, adbd uid=0, hoặc su 0 id)."""
        return bool(self._root_mode())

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
            f"head -n 2 {GUARD_DEV} 2>/dev/null | grep -o \"cbguard [0-9][0-9A-Za-z.]*\"; grep -m1 \"^PCT=\" {GUARD_DEV} 2>/dev/null; echo GUARD_ST'",
            timeout=15,
        )
        return parse_guard_status(out)

    def install_guard(self, perf_pct=None, model: str = "") -> bool:
        """05/12 · Cài / cập nhật cbguard vào Magisk service.d rồi chạy ngay (tách khỏi phiên adb). Đã đúng bản + đang chạy → bỏ qua."""
        if not GUARD_ON or not self.has_root():
            return False
        want_pct = max(50, min(100, int(PERF_PCT if perf_pct is None else perf_pct)))
        st = self.guard_status()
        if st["alive"] and st["ver"] == GUARD_VER and st["pct"] == want_pct:
            return True
        model = model or self._resolve_model(self.model)
        body = guard_script(want_pct, model)
        b64 = base64.b64encode(body.encode("utf-8")).decode("ascii")
        _, out = self._sh(
            f"su -c 'mkdir -p /data/adb/service.d && echo {b64} | base64 -d > {GUARD_DEV}.new && chmod 755 {GUARD_DEV}.new "
            f"&& mv -f {GUARD_DEV}.new {GUARD_DEV} && echo GW_OK'",
            timeout=30,
        )
        if "GW_OK" not in out:
            self.log(f"[realphone] chưa ghi được cbguard: {out.strip()[:120]}")
            return False
        self._sh(
            f"su -c 'for f in {GUARD_PID} {GUARD_WPID}; do p=$(cat $f 2>/dev/null); [ -n \"$p\" ] && grep -q cbguard /proc/$p/cmdline 2>/dev/null && kill $p; done; "
            f"rm -f {GUARD_PID} {GUARD_WPID}; setsid sh {GUARD_DEV} </dev/null >/dev/null 2>&1 &'",
            timeout=20,
        )
        self._sh("su -c 'pm set-user-restriction no_factory_reset 1'", timeout=20)
        for _ in range(6):
            if self.guard_status()["alive"]:
                return True
            time.sleep(0.5)
        self.log("[realphone] cbguard chưa chạy sau khi cài")
        return False

    def ensure_launcher(self, launcher_apk=None) -> bool:
        """09/12: cài CloudBlue Home nếu chưa có. Samsung đời cũ (S7 Android 8) bật « Xác minh app qua USB » (Play Protect) →
        lệnh cài qua ADB treo chờ người bấm trên máy → tắt xác minh cho cài qua USB trước khi cài."""
        _, out_all = self._sh("pm list packages")
        if LAUNCHER_PKG in parse_pkgs(out_all):
            return True
        if not (launcher_apk and self.install):
            return False
        self._sh("settings put global verifier_verify_adb_installs 0")
        self._sh("settings put global package_verifier_enable 0")
        code, out = self.install(launcher_apk)
        _, out_all = self._sh("pm list packages")
        ok = LAUNCHER_PKG in parse_pkgs(out_all)
        self.log(f"[realphone] cài CloudBlue Home: {'xong' if ok else 'lỗi ' + str(out).strip()[:120]}")
        if ok:
            self.launcher_cfg()                       # 09/12 (chủ 04:48 "chưa có ảnh nền"): ảnh nền CloudBlue ngay sau khi cài
        return ok

    def launcher_cfg(self):
        """CloudBlue Home: tiếng Việt + nền « Ảnh CloudBlue » (cb_bg 0; mặc định của app là hình nền máy = ảnh Samsung)."""
        self._sh(f"am broadcast -a vn.cloudblue.launcher.CFG -n '{LAUNCHER_PKG}/.Home$Cfg' --es cb_lang vi --ei cb_bg 0")

    def extra_visible_apps(self) -> list:
        """09/12 (chủ 04:49 "dọn tất cả app chỉ giữ Chrome và CH Play"): app còn biểu tượng trên máy mà chưa tắt (trừ Chrome, CH Play,
        CloudBlue Home và gói hệ thống không được đụng)."""
        _, out_launch = self._sh(
            "cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER"
        )
        _, out_all = self._sh("pm list packages")
        _, out_dis = self._sh("pm list packages -d")
        return plan_disable(parse_launcher_pkgs(out_launch), parse_pkgs(out_all), parse_pkgs(out_dis))

    def hide_extra_apps(self) -> dict:
        """Tắt (pm disable-user) mọi app có biểu tượng trừ Chrome + CH Play (+ gói hệ thống); có root thì ẩn luôn biểu tượng Magisk.
        Không gỡ, không xoá dữ liệu — bật lại được bằng pm enable. Trả {disabled, hidden_icons, failed}."""
        disabled, failed = [], []
        for pkg in self.extra_visible_apps():
            code, out = self._sh(f"pm disable-user --user 0 {pkg}")
            if code == 0 and "Failure" not in out and "Exception" not in out:
                disabled.append(pkg)
            else:
                failed.append(pkg)
                self.log(f"[realphone] không tắt được {pkg}: {out.strip()[:80]}")
        hidden_icons = []
        if self.has_root():
            _, out_all = self._sh("pm list packages")
            all_pkgs = parse_pkgs(out_all)
            for comp in HIDE_ICON:
                if comp.split("/", 1)[0] not in all_pkgs:
                    continue
                code, out = self._sh(f"su -c 'pm disable {comp}'", timeout=20)
                if code == 0 and "disabled" in out.lower() and "exception" not in out.lower():
                    hidden_icons.append(comp)
                else:
                    self.log(f"[realphone] không ẩn được biểu tượng {comp}: {out.strip()[:80]}")
        shown = self.show_icons()
        hidden_icons += self.hide_keyword_icons()
        return {"disabled": disabled, "hidden_icons": hidden_icons, "shown_icons": shown, "failed": failed}

    def hide_keyword_icons(self) -> list:
        """09/12d: ẩn biểu tượng app mạng/nhà mạng không được tắt gói (vd KT WiFi Manager). Cần root; không root → bỏ qua."""
        if not self.has_root():
            return []
        _, out = self._sh("cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER")
        done = []
        for comp in plan_icon_hide(parse_launcher_comps(out)):
            code, o = self._sh(f"su -c 'pm disable {comp}'", timeout=20)
            if code == 0 and "disabled" in o.lower() and "exception" not in o.lower():
                done.append(comp)
            else:
                self.log(f"[realphone] không ẩn được biểu tượng {comp}: {o.strip()[:80]}")
        return done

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

    def lock_home(self, launcher_apk=None) -> dict:
        """08/12 (Claude): ép màn chính = CloudBlue Home + tắt màn chính gốc (không cần root). Chạy lại nhiều lần vô hại:
        đã khoá đúng thì chỉ tốn 3 lệnh đọc. Trả {ok, changed: [..], home, why}.
        09/12: có launcher_apk mà máy chưa có CloudBlue Home → tự cài trước (trước đây báo « chưa cài » mãi).
        14/12f · #153: Android 10+ (SDK >= 29) GIỮ BẬT RECENTS_HOMES (và tự bật lại nếu từng bị tắt) để nút Đa nhiệm chạy bình thường,
        đồng thời khoá CloudBlue Home bằng set-home-activity + cmd role add-role-holder."""
        if launcher_apk:
            self.ensure_launcher(launcher_apk)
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
        if ok and (newly or re_enabled):
            self._sh("input keyevent 3")         # về màn chính CloudBlue ngay
        return {"ok": ok, "changed": changed, "home": home, "why": "" if ok else "màn chính chưa về CloudBlue"}

    def unlock_home(self) -> bool:
        """08/12 (Claude): bật lại màn chính gốc (admin TẮT HẲN máy / đem máy đi)."""
        _, out_d = self._sh("pm list packages -d")
        dis = set(parse_pkgs(out_d))
        for p in STOCK_HOMES[:4]:
            if p in dis:
                self._sh(f"pm enable {p}")
        return True

    def remove_guard(self) -> bool:
        """05/12 · Gỡ cbguard (admin cần TẮT HẲN máy / đem máy đi) + bỏ chặn khôi phục gốc."""
        if not self.has_root():
            return False
        # tắt cbguard trước, rồi chạy 1 vòng bản 100% (CBG_ONCE) để trả CPU / GPU về xung gốc — không thì máy kẹt ở X % tới lần khởi động lại sau
        b64 = base64.b64encode(guard_script(100, "").encode("utf-8")).decode("ascii")
        tmp = "/data/local/tmp/cbg-uncap.sh"
        _, out = self._sh(
            f"su -c 'for f in {GUARD_PID} {GUARD_WPID}; do p=$(cat $f 2>/dev/null); [ -n \"$p\" ] && grep -q cbguard /proc/$p/cmdline 2>/dev/null && kill $p; done; "
            f"echo {b64} | base64 -d > {tmp} && CBG_ONCE=1 sh {tmp} </dev/null >/dev/null 2>&1; "
            f"rm -f {tmp} {GUARD_PID} {GUARD_WPID} /data/adb/cbguard.fifo {GUARD_DEV}; echo GR_OK'",
            timeout=30,
        )
        self._sh("su -c 'pm set-user-restriction no_factory_reset 0'", timeout=20)
        return "GR_OK" in out

    def mute(self, sdk: int = 0, mute_music: bool = True, full: bool = False) -> bool:
        """05/12c · H1: tắt toàn bộ loa + rung của máy thật (Android 8 / 10 / 12 / 15). Bỏ qua nếu MUTE_ON=False."""
        if not MUTE_ON:
            return False
        s = int(sdk or 0)
        if s <= 0:
            _, out_sdk = self._sh("getprop ro.build.version.sdk", timeout=10)
            s = int(out_sdk.strip()) if (out_sdk or "").strip().isdigit() else 0
        rooted = self.has_root()
        for cmd in mute_cmds(s, mute_music=mute_music, full=full):
            if rooted:
                self._sh(cmd, timeout=45)
            else:
                inner = cmd[7:-1] if cmd.startswith("su -c '") and cmd.endswith("'") else cmd
                self._sh(inner, timeout=45)
        return True

    def mute_status(self, sdk: int = 0) -> dict:
        """05/12c · H1: đọc + đánh giá trạng thái im lặng của máy thật."""
        _, out = self._sh(mute_status_cmd(sdk), timeout=30)
        return parse_mute_status(out)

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
        # 05/12 · B2: xoay về mặc định (tự xoay bật, user_rotation=0)
        self._sh("settings put system accelerometer_rotation 1")
        self._sh("settings put system user_rotation 0")

        # 1b. 05/12 (Claude): khách / lần trước lỡ tắt Chrome, CH Play hay màn chính CloudBlue → bật lại
        _, out_d0 = self._sh("pm list packages -d")
        for pkg in sorted((KEEP_VISIBLE | {LAUNCHER_PKG}) & set(parse_pkgs(out_d0))):
            self._sh(f"pm enable {pkg}")

        # 2. Launcher CloudBlue
        _, out_all = self._sh("pm list packages")
        all_pkgs = parse_pkgs(out_all)
        if LAUNCHER_PKG not in all_pkgs and launcher_apk and self.install:
            if self.ensure_launcher(launcher_apk):           # 09/12: tắt xác minh app qua USB trước (S7 treo lệnh cài)
                all_pkgs.append(LAUNCHER_PKG)
            else:
                self.log("[realphone] cài launcher thất bại")

        self._sh(f"cmd package set-home-activity {LAUNCHER_HOME}")
        if LAUNCHER_PKG in all_pkgs:
            self.launcher_cfg()
            self.lock_home()                    # 08/12: khoá cứng — tắt màn chính gốc, khách không thoát ra được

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

        # 3b. 05/12 (Claude): ẩn biểu tượng Magisk + B0 khoá Magisk chỉ ADB / tự từ chối (cần root; không có root thì bỏ qua)
        hidden_icons = []
        rooted = self.has_root()
        todo_icons = [c for c in HIDE_ICON if c.split("/", 1)[0] in all_pkgs]
        if todo_icons and rooted:
            for comp in todo_icons:
                code, out = self._sh(f"su -c 'pm disable {comp}'", timeout=20)
                if code == 0 and "disabled" in out.lower() and "exception" not in out.lower():
                    hidden_icons.append(comp)
                else:
                    self.log(f"[realphone] không ẩn được biểu tượng {comp}: {out.strip()[:80]}")
        if rooted:
            self.show_icons()                     # 09/12c: giữ biểu tượng Magisk cho khách
            hidden_icons += self.hide_keyword_icons()   # 09/12d: KT WiFi Manager… chỉ ẩn biểu tượng
        magisk_locked = False
        guard = False
        if rooted:
            magisk_locked, _ = self._magisk_lockdown(clear_policies=True)
            guard = self.install_guard()          # 05/12 15:01: chặn tắt nguồn · CPU/GPU ≤ 85% · giữ Gỡ lỗi USB · chặn khôi phục gốc
            try:
                self.install_integrity_props(force=False)   # 14/12e: che bootloader/Knox (bỏ qua nếu đã có đúng bản)
            except Exception as e:
                self.log(f"[realphone] cài cb_integrity: {e}")

        # 3c. 05/12c · H1: tắt hết loa + rung của máy thật (chỉ phát tiếng qua máy khách)
        muted = self.mute(full=True) if MUTE_ON else False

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

    def _dump_ui(self) -> list:
        """Chụp cây giao diện hiện tại qua `uiautomator dump` → list[node] (trả [] nếu lỗi)."""
        tmp = "/data/local/tmp/cb_ui_wipe.xml"
        _, out = self._sh(f"rm -f {tmp}; uiautomator dump {tmp} >/dev/null 2>&1 && cat {tmp}; rm -f {tmp}", timeout=15)
        if "<node" not in (out or ""):
            return []
        return parse_ui_nodes(out)

    @staticmethod
    def _find_ui_node(nodes: list, patterns, rid_patterns=()) -> dict:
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
                if best is None:
                    best = n
        return best

    def _remove_accounts_ui(self, max_rounds: int = 6) -> int:
        """14/12j · #162 · Tự xoá tài khoản (Google / Samsung / app) trên máy CHƯA root qua Cài đặt → Quản lý tài khoản + uiautomator.
        Trả số tài khoản đã xoá được."""
        _, acc0 = self._sh("dumpsys account")
        before = parse_account_list(acc0)
        if not before:
            return 0
        self._sh("input keyevent 224")
        self._sh("wm dismiss-keyguard")
        removed = 0
        rem_pats = ("xoá tài khoản", "xóa tài khoản", "remove account", "delete account")
        cfm_pats = ("xoá tài khoản", "xóa tài khoản", "remove account", "delete account", "xoá", "xóa", "remove", "ok")
        mgr_pats = ("quản lý tài khoản", "manage accounts")
        for _ in range(max_rounds):
            _, acc_now = self._sh("dumpsys account")
            cur = parse_account_list(acc_now)
            if not cur:
                break
            names = [nm for nm, _ in cur if nm]
            self._sh("am start -W -a android.settings.SYNC_SETTINGS >/dev/null 2>&1", timeout=15)
            time.sleep(1.0)
            nodes = self._dump_ui()
            if not nodes:
                break
            # Samsung One UI đôi khi dừng ở trang "Tài khoản và sao lưu" → bấm vào "Quản lý tài khoản"
            target = self._find_ui_node(nodes, names)
            if not target:
                mgr = self._find_ui_node(nodes, mgr_pats)
                if mgr:
                    self._sh(f"input tap {mgr['cx']} {mgr['cy']}")
                    time.sleep(1.0)
                    nodes = self._dump_ui()
                    target = self._find_ui_node(nodes, names)
            if not target:
                # Cuộn xuống 1 lượt nếu danh sách tài khoản dài
                self._sh("input swipe 500 1500 500 500 250")
                time.sleep(0.6)
                nodes = self._dump_ui()
                target = self._find_ui_node(nodes, names)
            if not target:
                break
            self._sh(f"input tap {target['cx']} {target['cy']}")
            time.sleep(1.0)
            nodes2 = self._dump_ui()
            btn_rm = self._find_ui_node(nodes2, rem_pats, rid_patterns=("remove_account", "button_remove"))
            if not btn_rm:
                # Một số ROM đặt nút "Xoá tài khoản" trong menu 3 chấm góc phải hoặc cuối trang
                self._sh("input swipe 500 1500 500 500 250")
                time.sleep(0.5)
                nodes2 = self._dump_ui()
                btn_rm = self._find_ui_node(nodes2, rem_pats, rid_patterns=("remove_account", "button_remove"))
            if not btn_rm:
                break
            self._sh(f"input tap {btn_rm['cx']} {btn_rm['cy']}")
            time.sleep(0.8)
            nodes3 = self._dump_ui()
            btn_ok = self._find_ui_node(nodes3, cfm_pats, rid_patterns=("android:id/button1", "button1", "remove_account"))
            if btn_ok:
                self._sh(f"input tap {btn_ok['cx']} {btn_ok['cy']}")
                time.sleep(1.2)
            _, acc_after = self._sh("dumpsys account")
            after = parse_account_list(acc_after)
            if len(after) < len(cur):
                removed += len(cur) - len(after)
            else:
                break
        self._sh("input keyevent 3")
        return removed

    def soft_wipe(self, baseline, keep=(), shop_ssid=None) -> dict:
        """Xoá sạch mềm dữ liệu khách (KHÔNG factory reset). Trả `{removed, need_reboot, issues}`."""
        root_mode = self._root_mode()
        rooted = bool(root_mode)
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

        # 2. pm clear Chrome, CH Play, GMS, GSF, Samsung Internet (nếu có) + xoá clipboard tạm
        _, out_all = self._sh("pm list packages")
        all_pkgs = set(parse_pkgs(out_all))
        for pkg in CLEAR_PKGS:
            if pkg in all_pkgs:
                code, out = self._sh(f"pm clear {pkg}")
                if rooted and (code != 0 or "Failed" in out):
                    self._root_sh(f"pm clear {pkg}", mode=root_mode)
        self._sh("cmd clipboard set-text '' >/dev/null 2>&1; true")

        # 3. Tài khoản (14/12j · #162: có root → xoá thẳng DB; chưa root → tự xoá qua UI Cài đặt)
        if rooted:
            code, out = self._root_sh(
                "rm -f /data/system_ce/0/accounts_ce.db* /data/system_de/0/accounts_de.db*",
                mode=root_mode,
            )
            if code == 0:
                need_reboot = True
            else:
                issues.append(f"xoá database tài khoản thất bại: {out.strip()[:80]}")
        else:
            _, acc_out = self._sh("dumpsys account")
            if parse_accounts(acc_out) > 0:
                # Xoá dữ liệu 1 số dịch vụ tài khoản Samsung/OEM nếu có trước khi mở Cài đặt
                for apkg in ("com.osp.app.signin", "com.samsung.android.mobileservice"):
                    if apkg in all_pkgs:
                        self._sh(f"pm clear {apkg}")
                try:
                    self._remove_accounts_ui()
                except Exception as e:
                    self.log(f"[realphone] tự xoá tài khoản UI lỗi: {e}")
                _, acc_out2 = self._sh("dumpsys account")
                if parse_accounts(acc_out2) > 0:
                    issues.append("còn tài khoản — cần admin xoá tay")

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
        self._sh("wm user-rotation free >/dev/null 2>&1")
        self._sh("settings put system accelerometer_rotation 1")
        self._sh("settings put system user_rotation 0")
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
                "iptables -D OUTPUT -j CBPXF 2>/dev/null; iptables -F CBPXF 2>/dev/null; iptables -X CBPXF 2>/dev/null; "
                "ip6tables -D OUTPUT -j CBPX6 2>/dev/null; ip6tables -F CBPX6 2>/dev/null; ip6tables -X CBPX6 2>/dev/null; true'",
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

    def fix_issues(self, issues, launcher_apk=None) -> list:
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
            self._sh("settings put system accelerometer_rotation 1"); self._sh("settings put system user_rotation 0"); done.append("xoay")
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
            (acc_rot or "").strip() == "0"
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

    def install_integrity_props(self, force: bool = True) -> bool:
        """14/12e · Cài /data/adb/post-fs-data.d/cb_integrity.sh + chạy ngay để che bootloader/Knox qua resetprop."""
        if not self.has_root():
            return False
        if not force:
            _, chk = self._sh(f"su -c '[ -x {INTEGRITY_PROPS_DEV} ] && grep -q \"cb_integrity 14.12e\" {INTEGRITY_PROPS_DEV} 2>/dev/null && echo CUR_OK'", timeout=15)
            if "CUR_OK" in (chk or ""):
                return True
            if self.guard_status().get("alive") and self.guard_status().get("ver") == GUARD_VER:
                return True
        b64 = base64.b64encode(integrity_props_script().encode("utf-8")).decode("ascii")
        _, out = self._sh(
            f"su -c 'mkdir -p /data/adb/post-fs-data.d && echo {b64} | base64 -d > {INTEGRITY_PROPS_DEV} "
            f"&& chmod 755 {INTEGRITY_PROPS_DEV} && sh {INTEGRITY_PROPS_DEV} && echo CBINT_OK'",
            timeout=25,
        )
        return "CBINT_OK" in (out or "")

    def integrity_status(self) -> dict:
        """14/12e · Đọc trạng thái ẩn root + Play Integrity trên máy thật."""
        if not self.has_root():
            return {"ok": False, "rooted": False, "issues": ["máy chưa có quyền root (Magisk)"]}
        cmd = (
            "su -c '"
            "echo ZYGISK=$(magisk --sqlite \"SELECT value FROM settings WHERE key=\\\"zygisk\\\"\" 2>/dev/null | sed -n \"s/.*value=//p\" | head -1); "
            "echo DENYLIST=$(magisk --sqlite \"SELECT value FROM settings WHERE key=\\\"denylist\\\"\" 2>/dev/null | sed -n \"s/.*value=//p\" | head -1); "
            f"if [ -d {PIF_MOD_DIR} ] && [ ! -f {PIF_MOD_DIR}/disable ]; then echo PIF=1; "
            f"echo PIF_VER=$(sed -n \"s/^version=//p\" {PIF_MOD_DIR}/module.prop 2>/dev/null | head -1); "
            f"if [ -s {PIF_MOD_DIR}/custom.pif.prop ] || [ -s {PIF_MOD_DIR}/custom.pif.json ] || [ -s {PIF_MOD_DIR}/pif.prop ] || [ -s {PIF_MOD_DIR}/pif.json ]; then echo PIF_FP=1; else echo PIF_FP=0; fi; "
            "else echo PIF=0; echo PIF_FP=0; fi; "
            f"[ -x {INTEGRITY_PROPS_DEV} ] && echo PROPS_SH=1 || echo PROPS_SH=0; "
            "echo VB=$(getprop ro.boot.verifiedbootstate); echo WB=$(getprop ro.boot.warranty_bit)'"
        )
        _, out = self._sh(cmd, timeout=25)
        st = parse_integrity_status(out)
        st["rooted"] = True
        return st

    def setup_integrity(self, pif_zip: str = "", push_fn=None, run_autopif: bool = True, clear_gms: bool = False, force_pif: bool = False) -> dict:
        """14/12e · 14/12i · Cài trọn bộ ẩn root + vượt xác minh thiết bị (Play Integrity) cho máy thật đã root:
        1. Cài + chạy ngay /data/adb/post-fs-data.d/cb_integrity.sh (resetprop che bootloader/Knox).
        2. Bật Magisk Zygisk + Enforce DenyList + đưa toàn bộ app/game chưa cấp root vào DenyList (trừ com.google.android.gms khi có PIFork).
        3. Cài module PlayIntegrityFork (nếu chưa cài hoặc force_pif=True, có pif_zip + push_fn) + chạy autopif4.sh/autopif2.sh + killpi.sh."""
        if not self.has_root():
            return {"ok": False, "needs_reboot": False, "msg": "Máy thật chưa có quyền root (Magisk)."}
        before = self.integrity_status()
        props_ok = self.install_integrity_props()
        pif_installed = bool(before.get("pif_installed"))
        newly_installed_pif = False
        if (not pif_installed or force_pif) and pif_zip and push_fn and os.path.isfile(pif_zip):
            rzip = "/data/local/tmp/cb_pif.zip"
            try:
                push_fn(pif_zip, rzip, 90)
                _, mo = self._sh(f"su -c 'magisk --install-module {rzip} 2>&1; rm -f {rzip}'", timeout=60)
                if "done" in (mo or "").lower() or "success" in (mo or "").lower() or "reboot" in (mo or "").lower() or "playintegrity" in (mo or "").lower():
                    pif_installed = True
                    newly_installed_pif = True
                else:
                    self.log(f"[realphone] cài PlayIntegrityFork: {(mo or '')[:160]}")
            except Exception as e:
                self.log(f"[realphone] đẩy PlayIntegrityFork lỗi: {e}")
        # Lấy danh sách app bên thứ 3 CHƯA được cấp quyền root để đưa vào DenyList
        _, out_3 = self._sh("pm list packages -U -3", timeout=25)
        _, out_pol = self._sh(_magisk_sql_cmd(f"SELECT uid FROM policies WHERE policy={MAGISK_POLICY_ALLOW} AND uid >= 10000"), timeout=15)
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
        for cmd in build_zygisk_denylist_cmds(hide_pkgs, unhide_pkgs, pif_installed=pif_installed):
            self._sh(cmd, timeout=20)
        autopif_ok = False
        if pif_installed and run_autopif:
            _, ao = self._sh(
                f"su -c 'D={PIF_MOD_DIR}; "
                "[ -f $D/autopif4.sh ] && sh $D/autopif4.sh 2>&1 || { [ -f $D/autopif2.sh ] && sh $D/autopif2.sh 2>&1; }; "
                "[ -f $D/killpi.sh ] && sh $D/killpi.sh 2>&1; echo AUTOPIF_DONE'",
                timeout=60,
            )
            autopif_ok = "AUTOPIF_DONE" in (ao or "")
        if clear_gms:
            self._sh("pm clear com.android.vending; pm clear com.google.android.gms", timeout=40)
        needs_reboot = (not before.get("zygisk")) or newly_installed_pif
        msg = (
            f"Đã bật ẩn root & Play Integrity (resetprop={'OK' if props_ok else 'lỗi'} · Zygisk+DenyList cho {len(hide_pkgs)} app"
            + (f" · PlayIntegrityFork={'OK' if pif_installed else 'chưa cài'}" if pif_installed or pif_zip else "")
            + (" · đã cập nhật vân tay Play Integrity" if autopif_ok else "")
            + ("). Khởi động lại máy 1 lần để Zygisk & PlayIntegrityFork có hiệu lực!" if needs_reboot else ").")
        )
        return {
            "ok": True,
            "props_ok": props_ok,
            "pif": pif_installed,
            "autopif": autopif_ok,
            "hidden_count": len(hide_pkgs),
            "needs_reboot": needs_reboot,
            "msg": msg,
        }
