# -*- coding: utf-8 -*-
# =====================================================================================================
#  pcagent.py — PHẦN MỀM CloudBlue trên MÁY PC CHO THUÊ (chạy ngầm bằng tài khoản SYSTEM, tự chạy lúc Windows khởi động)
#
#  Việc làm (bản 21.11f):
#    · ĐĂNG KÝ máy lên hệ thống (pc_enroll): lần đầu bằng MÃ ĐĂNG KÝ trong bộ cài, sau lệnh cài lại bằng VÉ 1 lần
#    · BÁO SỐNG + cấu hình máy (pc_poll) mỗi ~30 giây, nhận LỆNH từ trang quản trị:
#        reinstall  cài lại / đổi bản Windows / dọn máy (ghi lệnh lên phân vùng cứu hộ rồi khởi động lại vào bộ cài)
#        reboot · shutdown · update
#    · báo kết quả lệnh cài lại sau khi Windows mới lên
#    · tự cập nhật theo bản admin công bố (kiểm sha256 từng file, chỉ tải từ đúng kho GitHub của shop)
#    · HẠN THUÊ (SQL v42): nhận hạn từ máy chủ, báo trước cho khách, hết hạn thì tự tắt máy (mất mạng vẫn đếm; chỉnh lùi đồng hồ không lách được)
#      21.11f + SQL v44: lượt thuê TỰ THU HỒI → hết hạn thì KHOÁ máy (tắt tự đăng nhập + khởi động lại) thay vì tắt; khách gia hạn → tự mở lại;
#      quá hạn → máy chủ thu hồi, máy giữ khoá tới khi nhận lệnh cài sạch
#    · báo VIỆC LẠ về web (bảo mật trên máy bị đổi, đồng hồ bị chỉnh lùi, máy hết hạn bị bật lại) → admin nhận mail / Telegram
#    · chỉnh đồng hồ máy theo máy chủ khi lệch quá 2 phút; máy mới cài không có mạng thì hiện hộp báo tại máy
#    · báo về web máy còn THIẾU DRIVER nào (card mạng, VGA…) — thẻ Máy PC hiện nhãn "thiếu driver"; tại máy xem os\status.txt
#    · ĐIỀU KHIỂN TỪ XA (đợt 2, SQL v43): giữ chương trình pcremote.py chạy trong phiên màn hình của máy (tự mở lại khi nó thoát / người dùng
#      đăng xuất). pcremote tự nối RA máy chủ phát hình và chỉ quay màn hình khi có khách của máy / admin mở điều khiển. Tắt: cb.json "remote": false
#    · (21.11e) đặt BỘ CÀI bản mới nhất lên phân vùng cứu hộ (\cb\pe-next): bộ cài cũ nằm cố định trong ảnh khởi động gọi tiếp bản này
#      → sửa bộ cài không cần tạo lại ISO / cài lại máy bằng USB
#    · (21.11h) công tắc "Cho khách quyền Admin" của shop (pc_poll.cust_admin) → cb.json "user_admin" + chạy ngay pha system của cb_provision
#      (21.11i) ghi luôn công tắc lên cb.json của PHÂN VÙNG CỨU HỘ → cài lại (khách thuê mới / đổi Windows) thì khách có quyền Admin NGAY từ đầu
#    · (21.11j) thư mục C:\CloudBluePC được ẩn (Ẩn + Hệ thống) cho khách khỏi để ý — cb_provision.lockdown() ở mỗi pha system
#    · (22.11a) pcremote: TLS an toàn nhiều luồng — hết "Mất kết nối" cứ một lúc khi khách điều khiển máy PC
#    · (22.11b) pcremote: bấm vào ô nhập chữ trên máy PC → app điện thoại tự bật bàn phím (UI Automation + con trỏ chữ)
#    · (22.11c) cb_provision: khách có quyền Admin → cài phần mềm KHÔNG hiện hộp hỏi quyền / mật khẩu (UAC) · GIẢ LẬP ANDROID (MuMu, LDPlayer…)
#      chạy được: 1 lần tắt thứ chiếm VT-x (Hyper-V / VBS / Memory Integrity) + báo web tình trạng ảo hoá (info.emu: VT trong BIOS, hypervisor, máy ảo)
#    · (22.11d) đổi sang CachyOS (Linux) theo lệnh cài lại os=cachyos (bộ cài có kèm ISO CachyOS) · bản kê công bố có mục "linux" → thay bộ cài
#      CachyOS (cb-install.sh, grub.cfg, agent Linux…) trên phân vùng cứu hộ — sửa phần Linux không cần tạo lại ISO
#    · (22.11e) máy đã đổi sang CachyOS có agent CloudBlue bản Linux (linux/cbagent.py, dùng lại lõi này) → vẫn hiện trên web, đổi lại Windows được
#      · mỗi lần agent chạy: bộ cài CachyOS trên phân vùng cứu hộ khớp bản kê đang công bố (lần cập nhật trước tải lỗi thì làm bù)
#    · (22.11f) CachyOS: điều khiển từ xa (linux/cbremote.py + cbcap.py — quay màn hình KDE, chuột / phím) · không dùng driver NVIDIA trên Linux
#    · (07.12a) ⚖️ CÂN CPU giữa 2 CPU (máy 2 CPU > 64 luồng): dời app của khách từ CPU nóng sang CPU nguội (cf_round — như máy chủ cloud phone)
#      · VPS ảo hoá: cài Google Chrome lỗi → tự thử lại sau 2 giờ ngay trong lần chạy (trước: chờ máy khởi động lại) · báo web tình trạng Chrome
#        · máy đã "thôi" (lỗi 3 lần ở bản agent cũ) → bản agent mới thử lại đủ 3 lần (logs\chrome.done ghi kèm "agent")
#    · (07.12b) VPS ảo hoá Windows Server 2012 R2: link "latest/chrome_installer.exe" của Google nay chuyển sang ChromeSetup.exe đòi Windows 10
#      (WinError 193 trên 2012 R2) → tải thẳng bộ cài offline Chrome 109.0.5414.168 chính chủ (dl.google.com/release2 — bản cuối cho 2012 R2),
#      kiểm sha256 + chữ ký Google, cài cho cả máy (--system-level)
#    · (07.12c) 🩺 sức khoẻ máy → web admin: số lần SẬP 3 ngày + mã màn xanh / treo cứng, ai khởi động lại (1074), lỗi phần cứng WHEA,
#      driver card đồ hoạ treo (4101 / nvlddmkm), minidump, số thanh RAM / khe, nhiệt độ + % + công suất GPU (cao nhất 1 giờ) — chỉ đọc
#    · (07.12d) 🩺 + card màn hình đang cắm: tên · BẢN DRIVER (NVIDIA 27.21.14.6677 → 466.77) · mã lỗi thiết bị · ngày driver.
#      🛠 chỉnh ổn định VPS GPU (máy PC có card NVIDIA, không phải VPS ảo hoá / máy chủ cloud phone): TdrDelay 10 / TdrDdiDelay 20
#      (card bận nhiều tab game không bị Windows reset → bớt màn xanh 0x116) + tắt tiết kiệm điện khe PCIe (ASPM) — bớt lỗi WHEA trên main X99.
#      Cân CPU: cả máy chờ 10 phút giữa 2 lần dời (chống đảo qua đảo lại).
#    · (07.12h) 🧠 RAM hỏng khe nào + tự loại trang RAM lỗi: đọc WHEA chi tiết (CPER / MCA + bảng ACPI SRAT) → chỉ đúng khe RAM A–H (CPU 1/2,
#      kênh 0–3) & số trang RAM Windows đã loại; khi có lỗi RAM thật → bật chính sách PFA (MemPersistOffline 1, MemPfaThreshold ≤ 4).
#    · (07.12i) 📦 WinRAR tự cài 1 lần cho mọi máy Windows khách thuê (bỏ qua máy chủ cloud phone) — tải bản 7.23 tiếng Việt, kiểm sha256 + chữ ký
#      Authenticode (win.rar GmbH), cài im lặng /S, ghi logs\winrar.done, lỗi thử lại sau 2 giờ (tối đa 3 lần), báo web info.winrar.
#    · (07.12j) VPS ảo hoá: tự cài CloudBlue Game Java (Java 8 Temurin + MicroEmulator 2.0.4 gốc) — kéo thả game .jar là chơi
#    · (07.12k) CloudBlue Game Java 1.1: sửa lỗi thêm game đầu tiên báo "You cannot call a method on a null-valued expression" (agent tự ghi đè tool trên máy đã cài)
#    · (07.12g) 🔧 tự sửa driver VGA: card NVIDIA báo mã 32 (dịch vụ driver nvlddmkm bị đặt Disabled — 07/12 máy 100 sau khi Windows Update
#      tự cập nhật + khởi động lại: card mất driver, khách treo tool không có card đồ hoạ) → đặt lại Start = 3 + khởi động lại RIÊNG thiết bị card
#      (tắt / bật thiết bị, không khởi động lại máy). Tối đa 1 lần / 6 giờ; vẫn lỗi → web báo "cần khởi động lại máy".
#    · (07.12f) 🛠 + chặn Windows Update tự tải / tự cài / tự khởi động lại máy đang cho thuê (AUOptions 2, NoAutoRebootWithLoggedOnUsers 1)
#      và không cho Windows Update tự thay driver card đồ hoạ (ExcludeWUDriversInQualityUpdate 1) — 07/12 máy 113 / 100 bị Windows Update khởi động lại.
#    · (07.12e) 🩺 chi tiết 200 lỗi WHEA mới nhất: thành phần (CPU / RAM / khe PCIe) · kiểu lỗi · APIC ID → CPU 1 hay CPU 2 · thiết bị PCIe
#      → web hiện "nghi hỏng: …" để chủ shop thay đúng linh kiện (07/12 máy 113: 0x124 + 999 lỗi WHEA, sập ngay khi khách bật tool).
#    · (11.12a) VPS ảo hoá cài app (Chrome / WinRAR / CloudBlue Game Java) ổn định trên máy yếu: bộ cài đã ghim sha256 khớp → bỏ qua kiểm
#      Authenticode (timeout kiểm chữ ký cho MSI không ghim 180s, hết giờ báo TIMEOUT); cài lần lượt qua 1 khoá dùng chung; thử lại theo bậc
#      10 phút / 30 phút / 1 giờ / 2 giờ (tối đa 5 lần); not_vm hẹn xét lại sau 5 phút.
#    · (23.12a) #15 ảnh nền thương hiệu cho máy PC / VPS ảo hoá MỚI: bản kê thêm mục "media" (os/wallpaper.jpg|png ≤ 6 MB), media_sync kiểm
#      sha256 + đầu tệp JPEG/PNG và chép cả phân vùng cứu hộ; nhận máy mới qua logs\wall.json theo dấu phần cứng hw (đăng ký lần đầu hoặc
#      identity.json mới ghi ≤ 6 giờ), áp nền 1 lần bằng tác vụ CloudBluePC Wall (S-1-5-32-545, LeastPrivilege) rồi xoá tác vụ; máy cũ không đụng.
#    · (02.01a) #173 🌍 « THAY ĐỔI IP MÁY » cho VPS Windows (agent/pcvpn.py): quản lý cbvpn tun, tự bật lại khi chết (canh), gắn socket agent vào card vật lý (gan_card).
#    · (02.01c) #184 tải sẵn công cụ đổi IP lúc rảnh (1 lần, ~30 MB) → khách mở lần đầu dùng được ngay; bản mới tải xong mới tắt bản cũ; nhớ danh sách nước; #183 tên trung tính.
#    · (02.01d) #185 đổi nước / đổi IP xong là trang mở lại ra IP mới ngay: kết nối cũ đang rảnh bị đóng liền, trang đang tải dở vẫn chạy nốt (cbvpn 02.01c).
#    · (03.01a) nước ít máy mà máy không trả lời thì bỏ sau 8 giây (trước 45 giây), nước chậm mở song song nên nhanh hơn. #184
#  Máy cho thuê KHÔNG giữ khoá bí mật nào của hệ thống: chỉ khoá công khai của web + mã riêng của chính máy này.
#
#  Lệnh tại máy (PowerShell Admin):   C:\CloudBluePC\cbpc.cmd status | reinstall <bản> [all|disk|system] | enroll | log
# =====================================================================================================
import ctypes, hashlib, json, os, re, socket, ssl, struct, subprocess, sys, tempfile, threading, time, traceback, uuid
import urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, "..", "lib"), HERE):
    _p = os.path.abspath(_p)
    if _p not in sys.path: sys.path.insert(0, _p)

import cbcore as C                                               # noqa: E402
import cbrec                                                     # noqa: E402
import cbsys                                                     # noqa: E402
from cbsys import BUS_EXTERNAL, WIN, WinSys                                    # noqa: E402

try: import cbgamejava as GJ                                                     # noqa: E402
except Exception: GJ = None
try: import pcvpn                                                                # noqa: E402
except Exception: pcvpn = None

AGENT_VER = "03.01a"
BASE = os.path.abspath(os.path.join(HERE, ".."))                 # C:\CloudBluePC
if pcvpn is not None:
    try: pcvpn.gan_card(BASE)
    except Exception: pass
UPDATE_REL = re.compile(r"^(agent|lib|os|pe)/[A-Za-z0-9_.-]{1,60}\.(py|cmd|xml|json|txt|pem|ini)$")
UPDATE_BASE = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/"       # chỉ nhận bản cập nhật từ kho này
LINUX_REL = re.compile(r"^linux/[A-Za-z0-9_.-]{1,60}\.(sh|cfg|py|service)$")        # 22.11d · bộ cài CachyOS trên phân vùng cứu hộ (mục "linux" của bản kê)
MEDIA_REL = re.compile(r"^os/wallpaper\.(jpg|png)$")                                # 23.12a (#15) · ảnh nền thương hiệu (mục "media" của bản kê)
MEDIA_MAX_BYTES = 6 << 20
MEDIA_RETRY_S = 2 * 3600
WALL_NEW_S = 6 * 3600
WALL_EXPIRE_S = 7 * 86400
WALL_TRY_GAP_S = 60
WALL_TASK = "CloudBluePC Wall"
RENT_WARN_S = 2 * 86400                  # bắt đầu NHẮC khách từ khi hạn thuê còn 2 ngày (máy chủ gửi rent.warn_min thì theo máy chủ — thuê ngắn thì khoảng này ngắn theo)
RENT_EVERY_S = 4 * 3600                  # trong khoảng nhắc: nhắc lại mỗi 4 giờ + mỗi lần bật máy (máy chủ gửi rent.every_min thì theo máy chủ; 0 = chỉ nhắc ở các mốc)
RENT_MARKS = (3600, 1800, 600, 300, 60)  # giờ cuối luôn nhắc ở các mốc: còn 60 · 30 · 10 · 5 · 1 phút
RENT_MIN_S = 600                         # admin tắt báo trước (0) thì vẫn báo khách 10 phút + 1 phút trước khi máy tự tắt
RENT_BOOT_TELL = 60                      # vừa bật máy mà đang trong khoảng nhắc: chờ hỏi máy chủ tối đa 60 giây (có thể vừa được gia hạn) rồi nhắc 1 lần
RENT_POP_MAX = 6 * 3600                  # hộp nhắc nằm trên màn hình tới lần nhắc kế (tối đa 6 giờ) hoặc tới khi khách bấm OK
RENT_BOOT_GRACE = 180                    # máy bật lên lúc ĐÃ hết hạn: chờ hỏi máy chủ tối đa 3 phút (có thể vừa được gia hạn) rồi mới tắt
RENT_LAST_CALL = 60                      # hết hạn: báo khách, 60 giây sau tắt máy (lượt thuê tự thu hồi: 60 giây sau KHOÁ máy)
RENT_LOCK_RETRY = 180                    # 21.11f: đã ra lệnh khởi động lại để khoá mà 3 phút sau máy vẫn chạy → ra lệnh lại
WINLOGON = r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon"
RENT_SAVE_S = 120                        # ghi lại mốc thời gian (chống chỉnh lùi đồng hồ) tối đa 2 phút / lần
CLOCK_FIX_S = 120                        # đồng hồ máy lệch giờ máy chủ quá 2 phút → agent đặt lại theo máy chủ (cb.json "clock_fix": false để tắt)
NO_NET_TELL_S = 150                      # máy CHƯA đăng ký mà quá 2,5 phút vẫn không có địa chỉ IP → hiện 1 hộp báo tại máy (mỗi lần agent chạy 1 lần)
REMOTE_MUTEX = "Global\\CloudBluePCRemote" # khoá do pcremote.py giữ khi đang chạy
REMOTE_RETRY_S = 60                      # pcremote chưa chạy: mở lại, tối đa 1 lần / phút
PE_NEXT_FILES = ("pe/cb_pe.py", "lib/cbcore.py", "lib/cbrec.py", "lib/cbsys.py")   # bộ cài WinPE (cb_pe.py) chỉ cần đúng 4 file này
PE_NEXT_DIR = "cb\\pe-next\\"                # trên phân vùng cứu hộ — bộ cài 21.11d trở lên đọc next.json ở đây (cb_pe.NEXT_DIR)
CHROME_URL_MSI = "https://dl.google.com/dl/chrome/install/googlechromestandaloneenterprise64.msi"
# 07.12b · Windows Server 2012 R2 (build < 10240): bộ cài OFFLINE Chrome 109.0.5414.168 (bản cuối Google làm cho Windows 8.1 / 2012 R2) — địa chỉ +
# sha256 do máy chủ cập nhật của Google trả (update.googleapis.com, Windows 6.3) · file PE x64 chạy được từ Windows 5.2. Link cũ
# "chrome/install/latest/chrome_installer.exe" nay chuyển sang ChromeSetup.exe đòi Windows 10 → 2012 R2 báo WinError 193 (VPS-36, 07/12).
CHROME_URL_2012 = "https://dl.google.com/release2/chrome/nvwf3mhcdg76ot6qwp75ovmh2u_109.0.5414.168/109.0.5414.168_chrome_installer.exe"
CHROME_SHA_2012 = "5fccbc9fb42a616c06b6bda64086d045908a8e6a23ac739baa1454dbf31b091b"
CHROME_ARGS_2012 = ("--system-level", "--do-not-launch-chrome", "--verbose-logging")   # cài cho cả máy (agent chạy SYSTEM) → C:\Program Files\Google\Chrome
SIG_TIMEOUT_S = 180                          # 11.12a: timeout kiểm chữ ký Authenticode (máy yếu / PowerShell khởi động chậm)
RETRY_STEPS_S = (600, 1800, 3600, 7200)      # 11.12a: bậc thử lại theo số lần lỗi (10 phút · 30 phút · 1 giờ · 2 giờ)
NOT_VM_RETRY_S = 300                         # 11.12a: chưa thấy dấu VPS ảo hoá → 5 phút sau xét lại
CHROME_MIN_BYTES = 1 << 20                   # bộ cài Chrome tải về phải > 1 MB
CHROME_MAX_TRIES = 5                         # 11.12a: thất bại 5 lần (đếm qua các lần khởi động) → thôi
CHROME_TIMEOUT_S = 1200                      # tối đa 20 phút cho msiexec / bộ cài Chrome
CHROME_PATHS = (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
CHROME_POL_KEY = r"HKLM\SOFTWARE\Policies\Google\Chrome"
WINRAR_URL = "https://www.rarlab.com/rar/winrar-x64-723vn.exe"
WINRAR_SHA = "e9b0a91ce03726a16d29d437c78567c3b4c561086380f14a318cc6ceab2037ef"
WINRAR_FILE = "cb-winrar-723vn.exe"
WINRAR_ARGS = ("/S",)
WINRAR_PATHS = (r"C:\Program Files\WinRAR\WinRAR.exe", r"C:\Program Files (x86)\WinRAR\WinRAR.exe")
WINRAR_SIGNER = "win.rar GmbH"
WINRAR_MIN_BYTES = 1 << 20
WINRAR_MAX_TRIES = 5
WINRAR_TIMEOUT_S = 600
GJ_MAX_TRIES = 5


# ====================================================================================== đọc phần cứng (không cần WMI)
def parse_smbios(raw):
    """Bảng SMBIOS thô (GetSystemFirmwareTable 'RSMB') → {'uuid','sys_serial','board_serial','vendor','product','board'}."""
    out = {"uuid": "", "sys_serial": "", "board_serial": "", "vendor": "", "product": "", "board": ""}
    if not raw or len(raw) < 12: return out
    n = int.from_bytes(raw[4:8], "little")
    t = raw[8:8 + n]
    i = 0
    while i + 4 <= len(t):
        typ, ln = t[i], t[i + 1]
        if ln < 4: break
        body = t[i:i + ln]
        j = i + ln
        strs = []
        while j < len(t) and t[j] != 0:
            e = t.find(b"\0", j)
            if e < 0: e = len(t)
            strs.append(t[j:e].decode("ascii", "replace").strip()); j = e + 1
        j += 2 if not strs else 1

        def S(off):
            k = body[off] if off < len(body) else 0
            return strs[k - 1] if 0 < k <= len(strs) else ""
        if typ == 1 and not out["uuid"]:
            out["vendor"], out["product"], out["sys_serial"] = S(4), S(5), S(7)
            if ln >= 0x19: out["uuid"] = body[8:24].hex()
        elif typ == 2 and not out["board"]:
            out["board"], out["board_serial"] = (S(4) + " " + S(5)).strip(), S(7)
        elif typ == 127:
            break
        i = j
    return out


def hw_id(smb, disk_serial, disk_model):
    """Dấu phần cứng: giữ nguyên khi cài lại Windows; đổi khi thay bo mạch / ổ hệ thống. 64 ký tự hex."""
    s = "cbpc1|%s|%s|%s|%s|%s" % (smb.get("uuid", ""), smb.get("board_serial", ""), smb.get("sys_serial", ""), (disk_serial or "").strip(), (disk_model or "").strip())
    return hashlib.sha256(s.lower().encode("utf-8")).hexdigest()


class WinHost:
    """Thông tin máy + các việc chỉ Windows làm được. Bộ thử thay bằng lớp giả."""
    def hostname(self):
        return os.environ.get("COMPUTERNAME") or socket.gethostname()

    def _reg(self, path, name, default=None):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k: return winreg.QueryValueEx(k, name)[0]
        except Exception:
            return default

    def os_ver(self):
        p = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
        return "%s.%s.%s.%s" % (self._reg(p, "CurrentMajorVersionNumber", 10), self._reg(p, "CurrentMinorVersionNumber", 0),
                                self._reg(p, "CurrentBuildNumber", self._reg(p, "CurrentBuild", "0")), self._reg(p, "UBR", 0))

    def os_name(self):
        p = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
        return "%s %s" % (self._reg(p, "ProductName", "Windows"), self._reg(p, "DisplayVersion", "") or self._reg(p, "ReleaseId", ""))

    def cpu(self):
        return (str(self._reg(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString", "") or "").strip(), os.cpu_count() or 0)

    def ram_gb(self):
        try:
            import ctypes

            class M(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong), ("avail", ctypes.c_ulonglong),
                            ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("x", ctypes.c_ulonglong)]
            m = M(); m.l = ctypes.sizeof(M)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return round(m.total / 2 ** 30, 1)
        except Exception:
            return 0

    def gpus(self):
        out = []
        try:
            import winreg
            base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
            for i in range(16):
                d = self._reg(base + "\\%04d" % i, "DriverDesc")
                if d and d not in out: out.append(str(d))
        except Exception:
            pass
        return out

    def lan_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close()
            return ip
        except OSError:
            return ""

    def uptime(self):
        try:
            import ctypes
            ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_ulonglong
            return int(ctypes.windll.kernel32.GetTickCount64() // 1000)
        except Exception:
            return 0

    def smbios(self):
        try:
            import ctypes
            k = ctypes.windll.kernel32
            k.GetSystemFirmwareTable.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32]
            k.GetSystemFirmwareTable.restype = ctypes.c_uint32
            n = k.GetSystemFirmwareTable(0x52534D42, 0, None, 0)
            if not n: return parse_smbios(b"")
            buf = ctypes.create_string_buffer(n)
            k.GetSystemFirmwareTable(0x52534D42, 0, buf, n)
            return parse_smbios(buf.raw)
        except Exception:
            return parse_smbios(b"")

    def power(self, reboot=True, delay=5, msg=""):
        a = ["shutdown", "/r" if reboot else "/s", "/t", str(int(delay)), "/f"]
        if msg: a += ["/c", msg[:120]]
        try: subprocess.run(a, capture_output=True, timeout=60)
        except Exception: pass

    def autologon(self, on):
        """21.11f · Bật / tắt TỰ ĐĂNG NHẬP Windows. Khoá máy hết hạn: tắt → khởi động lại dừng ở màn hình đăng nhập (mọi chương trình của khách dừng);
           gia hạn: bật lại. Chỉ đổi AutoAdminLogon — tài khoản + mật khẩu bộ cài đã ghi giữ nguyên. True nếu Windows nhận."""
        try:
            r = subprocess.run(["reg", "add", WINLOGON, "/v", "AutoAdminLogon", "/t", "REG_SZ", "/d", "1" if on else "0", "/f"], capture_output=True, timeout=60)
            return r.returncode == 0
        except Exception:
            return False

    def abort_shutdown(self):
        """Huỷ lệnh tắt máy đang đếm ngược (khách vừa được gia hạn trong phút cuối)."""
        try: subprocess.run(["shutdown", "/a"], capture_output=True, timeout=60)
        except Exception: pass

    def set_clock(self, epoch):
        """Đặt đồng hồ hệ thống theo giờ quốc tế `epoch` (giây). Cần quyền SYSTEM / quản trị. True nếu Windows nhận."""
        try:
            import ctypes

            class ST(ctypes.Structure):
                _fields_ = [(n, ctypes.c_ushort) for n in ("y", "mo", "dow", "d", "h", "mi", "s", "ms")]
            t = time.gmtime(int(epoch))
            st = ST(t.tm_year, t.tm_mon, (t.tm_wday + 1) % 7, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec, 0)
            return bool(ctypes.windll.kernel32.SetSystemTime(ctypes.byref(st)))
        except Exception:
            return False

    def show_code(self, code):
        """Ghi SỐ MÁY ra màn hình nền CHUNG (C:\\Users\\Public\\Desktop): file "May so <số> (CloudBlue).txt" — mọi tài khoản đều thấy ngay tên file, tài khoản thường
           không xoá / sửa được. Số máy rỗng → gỡ file. Trả True nếu màn hình nền đã đúng."""
        try:
            desk = os.path.join(os.environ.get("PUBLIC", "C:\\Users\\Public"), "Desktop")
            want = ("May so %s (CloudBlue).txt" % code) if code else ""
            if os.path.isdir(desk):
                for f in os.listdir(desk):
                    if re.fullmatch(r"May so .{1,40} \(CloudBlue\)\.txt", f) and f != want:
                        try: os.remove(os.path.join(desk, f))
                        except OSError: pass
            if want:
                os.makedirs(desk, exist_ok=True)
                with open(os.path.join(desk, want), "w", encoding="utf-8-sig", newline="") as f:
                    f.write("MÁY SỐ: %s\r\n\r\nKhi cần hỗ trợ (máy lỗi, gia hạn...), hãy báo cho shop SỐ MÁY này.\r\nCloudBlue PC\r\n" % code)
            return True
        except Exception:
            return False

    def drivers(self):
        """Tóm tắt driver của máy (cbcore.drv_summary: thiết bị chưa có driver, card mạng đã nhận, VGA đang chạy driver cơ bản). Không đọc được → None."""
        try: return C.drv_summary(cbsys.pnp_devices())
        except Exception: return None

    def remote_running(self):
        """Chương trình điều khiển từ xa (pcremote.py) có đang chạy không."""
        return cbsys.mutex_exists(REMOTE_MUTEX)

    def remote_start(self, script):
        """Mở pcremote.py bằng SYSTEM trong PHIÊN MÀN HÌNH đang hiện (agent nằm ở phiên 0 không thấy màn hình). Trả (pid, số phiên)."""
        py = os.path.join(BASE, "py", "pythonw.exe")
        if not os.path.isfile(py): py = sys.executable
        return cbsys.spawn_console([py, "-I", "-B", script, "run"], cwd=BASE)

    def notify(self, text, secs=60):
        """Hiện hộp thông báo cho người đang dùng máy (mọi phiên đăng nhập) bằng msg.exe của Windows. Không chờ ai bấm; không có msg.exe thì thôi."""
        try:
            exe = os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "System32", "msg.exe")
            subprocess.Popen([exe, "*", "/TIME:%d" % max(5, int(secs)), str(text)[:250]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, close_fds=True)
        except Exception: pass

    def mutex(self, name="Global\\CloudBluePCAgent"):
        """True nếu đây là bản agent DUY NHẤT đang chạy."""
        try:
            import ctypes
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]; k.CreateMutexW.restype = ctypes.c_void_p
            k.CloseHandle.argtypes = [ctypes.c_void_p]
            h = k.CreateMutexW(None, 0, name)
            if not h: return True                                             # không tạo được khoá → cứ chạy (thà 2 bản còn hơn không bản nào)
            if ctypes.get_last_error() == 183:                                # ERROR_ALREADY_EXISTS: bản khác đang chạy
                k.CloseHandle(h); return False                                # đóng ngay — giữ lại thì chính mình làm khoá "còn mãi"
            self._mx = h
            return True
        except Exception:
            return True

    def restart_self(self):
        try:
            subprocess.Popen([sys.executable, "-I", "-B", os.path.abspath(__file__), "run", "--wait"], close_fds=True,
                             creationflags=0x00000008 | 0x00000200 | 0x08000000)       # tách hẳn khỏi tác vụ đang chạy, không cửa sổ
            return True
        except Exception:
            return False

    def selfcheck(self, script):
        try:
            r = subprocess.run([sys.executable, "-I", "-B", script, "selfcheck"], capture_output=True, timeout=120, creationflags=0x08000000 if WIN else 0)
            return r.returncode == 0, ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")[-400:]
        except Exception as e:
            return False, str(e)


# ====================================================================================== mạng
class Net:
    def __init__(self, cfg, base=BASE):
        self.url = (cfg.get("sb_url") or "").rstrip("/")
        self.key = cfg.get("sb_key") or ""
        self.ctx = ssl.create_default_context()
        ca = os.path.join(base, "os", "cacert.pem")                # Windows vừa cài chưa đủ chứng chỉ gốc → mang theo bộ chứng chỉ
        if os.path.isfile(ca):
            try: self.ctx.load_verify_locations(ca)
            except Exception: pass

    def rpc(self, fn, body, timeout=20):
        """Gọi hàm trên Supabase bằng khoá CÔNG KHAI. Trả dict, hoặc None khi lỗi mạng / máy chủ."""
        if not self.url or not self.key: return None
        req = urllib.request.Request(self.url + "/rest/v1/rpc/" + fn, data=json.dumps(body).encode("utf-8"), method="POST",
                                     headers={"apikey": self.key, "Authorization": "Bearer " + self.key, "Content-Type": "application/json",
                                              "User-Agent": "CloudBluePC/" + AGENT_VER})
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=self.ctx) as r:
                t = r.read().decode("utf-8")
                return json.loads(t) if t.strip() else {}
        except urllib.error.HTTPError as e:
            try: self.last_err = "HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:200])
            except Exception: self.last_err = "HTTP %s" % e.code
        except Exception as e:
            self.last_err = "%s: %s" % (type(e).__name__, e)
        return None

    last_err = ""

    def get(self, url, timeout=60, limit=8 << 20):
        req = urllib.request.Request(url, headers={"User-Agent": "CloudBluePC/" + AGENT_VER})
        with urllib.request.urlopen(req, timeout=timeout, context=self.ctx) as r:
            b = r.read(limit + 1)
            if len(b) > limit: raise ValueError("file qua lon")
            return b


def span_txt(sec):
    """Số giây → chữ không dấu cho hộp thông báo: '2 ngay 3 gio' · '5 gio 10 phut' · '9 phut' · '40 giay'."""
    sec = max(0, int(sec))
    d, h, m = sec // 86400, sec % 86400 // 3600, sec % 3600 // 60
    if d: return "%d ngay" % d + (" %d gio" % h if h else "")
    if h: return "%d gio" % h + (" %d phut" % m if m else "")
    if m: return "%d phut" % m
    return "%d giay" % sec


# ====================================================================================== 05.12a · Google Chrome cho VPS ảo hoá
def is_vps_vm(paths):
    """Hàm thuần: có dấu VPS ảo hoá (vm\\maymau.ps1 hoặc vm\\maymau.done) trong danh sách đường dẫn tồn tại?
       Máy PC thật cho thuê / VPS GPU không có các dấu này → False."""
    if not paths: return False
    for p in paths:
        s = str(p or "").replace("\\", "/").strip().lower().rstrip("/")
        if s in ("vm/maymau.ps1", "vm/maymau.done") or s.endswith("/vm/maymau.ps1") or s.endswith("/vm/maymau.done"):
            return True
    return False


def chrome_installer_for(build):
    """Hàm thuần: chọn bộ cài Chrome theo số build Windows (int, chuỗi số, hoặc chuỗi phiên bản '10.0.14393.0').
       Build >= 10240 → MSI 64-bit (Server 2016/2019/2022, Win10); 0 < build < 10240 → bản 2012 R2 (Chrome 109); không rõ → None."""
    b = 0
    if isinstance(build, int) and not isinstance(build, bool):
        b = build
    elif isinstance(build, str):
        s = build.strip()
        if s.isdigit(): b = int(s)
        else:
            parts = s.split(".")
            if len(parts) >= 3 and parts[2].isdigit(): b = int(parts[2])
    if b <= 0: return None
    if b >= 10240:
        return {"kind": "msi", "url": CHROME_URL_MSI, "file": "cb-chrome.msi", "note": ""}
    return {"kind": "exe", "url": CHROME_URL_2012, "file": "cb-chrome-109.exe", "sha256": CHROME_SHA_2012, "args": list(CHROME_ARGS_2012),
            "note": "2012 R2: Chrome 109 (Google ngừng cập nhật cho Windows này)"}


def soft_state(done_json, exists, max_tries):
    """Hàm thuần: xét trạng thái tự cài phần mềm từ file *.done (dict / JSON str / None) và file exe đang tồn tại hay không.
       → 'done' (đã cài xong — khách gỡ sau đó cũng không cài lại) | 'present' (đã có sẵn) | 'give_up' (đã lỗi đủ max_tries lần) | 'install'."""
    d = None
    if isinstance(done_json, dict):
        d = done_json
    elif isinstance(done_json, str) and done_json.strip():
        try:
            j = json.loads(done_json)
            if isinstance(j, dict): d = j
        except Exception:
            d = None
    if d and d.get("ok") is True:
        return "done"
    if exists:
        return "present"
    if d:
        try: tries = int(d.get("tries") or 0)
        except (TypeError, ValueError): tries = 0
        if tries >= max_tries:
            return "give_up"
    return "install"


def retry_delay_s(tries):
    """11.12a · Số giây chờ thử lại theo bậc từ số lần đã lỗi: lần 1 → 600s, lần 2 → 1800s, lần 3 → 3600s, sau đó → 7200s."""
    idx = max(0, int(tries) - 1)
    return RETRY_STEPS_S[idx if idx < len(RETRY_STEPS_S) else -1]


def chrome_state(done_json, exists):
    """Hàm thuần: xét trạng thái cài Google Chrome từ logs\\chrome.done (dict / JSON str / None) và chrome.exe đang tồn tại hay không.
       → 'done' (đã cài xong — khách gỡ sau đó cũng không cài lại) | 'present' (đã có sẵn) | 'give_up' (đã lỗi 5 lần) | 'install'."""
    return soft_state(done_json, exists, CHROME_MAX_TRIES)


def chrome_exe_path(paths=CHROME_PATHS):
    """Trả đường dẫn chrome.exe đầu tiên tồn tại trên máy, hoặc ''."""
    for p in paths:
        try:
            if os.path.isfile(p): return p
        except OSError: pass
    return ""


def chrome_version(exe_path):
    """Đọc số bản Chrome từ tên thư mục con cạnh chrome.exe (vd 131.0.6778.86). Không có → ''."""
    if not exe_path: return ""
    try:
        d = os.path.dirname(exe_path)
        vers = [n for n in os.listdir(d) if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", n) and os.path.isdir(os.path.join(d, n))]
        if vers:
            vers.sort(key=lambda v: tuple(int(x) for x in v.split(".")))
            return vers[-1]
    except OSError: pass
    return ""


def chrome_ssl_ctx(base=BASE):
    """Ngữ cảnh TLS cho tải Chrome (ưu tiên certifi nếu có + os\\cacert.pem kèm theo — tránh lỗi chứng chỉ gốc trên 2012 R2)."""
    ctx = ssl.create_default_context()
    ca = ""
    try:
        import certifi
        ca = certifi.where()
    except Exception:
        ca = ""
    if not ca or not os.path.isfile(ca):
        ca = os.path.join(base, "os", "cacert.pem")
    if ca and os.path.isfile(ca):
        try: ctx.load_verify_locations(ca)
        except Exception: pass
    return ctx


def chrome_download(url, dst, base=BASE, timeout=300, limit=300 << 20):
    """Tải bộ cài Chrome bằng urllib (TLS chuẩn + certifi/cacert.pem), ghi từng khối tới `dst`. Lỗi / quá cỡ → ném lỗi."""
    req = urllib.request.Request(url, headers={"User-Agent": "CloudBluePC/" + AGENT_VER})
    ctx = chrome_ssl_ctx(base)
    got = 0
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r, open(dst, "wb") as f:
        while True:
            b = r.read(262144)
            if not b: break
            got += len(b)
            if got > limit: raise ValueError("file Chrome qua lon")
            f.write(b)
    return got


def chrome_verify_sig(path, signer="Google"):
    """Kiểm chữ ký Authenticode của file tải về (Status Valid, Subject chứa `signer`), cửa sổ ẩn, timeout SIG_TIMEOUT_S (180s). → (hợp lệ?, chi tiết)."""
    if not str(signer or "").strip():
        return False, "BAD:no_signer"
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    cmd = ("$s = Get-AuthenticodeSignature -FilePath $env:CB_SIG_PATH; "
           "if ($s -and ('' + $s.Status) -eq 'Valid' -and $s.SignerCertificate -and $env:CB_SIG_WHO "
           "-and ('' + $s.SignerCertificate.Subject) -match [regex]::Escape($env:CB_SIG_WHO)) "
           "{ Write-Output 'OK' } else { Write-Output ('BAD:' + ('' + $s.Status)) }")
    env = dict(os.environ, CB_SIG_PATH=str(path), CB_SIG_WHO=str(signer))
    try:
        r = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", cmd],
                           capture_output=True, timeout=SIG_TIMEOUT_S, env=env, creationflags=0x08000000 if WIN else 0)
        out = ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace").strip()
        return (r.returncode == 0 and out.splitlines()[-1].strip() == "OK") if out else False, out[-160:]
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT (%ds)" % SIG_TIMEOUT_S
    except Exception as e:
        return False, str(e)[:160]


def chrome_set_policies():
    """Đặt chính sách nhẹ cho Chrome ở HKLM\\SOFTWARE\\Policies\\Google\\Chrome (tắt tab quảng cáo + không hỏi trình duyệt mặc định)."""
    flags = 0x08000000 if WIN else 0
    for name in ("PromotionalTabsEnabled", "DefaultBrowserSettingEnabled"):
        try:
            subprocess.run(["reg.exe", "add", CHROME_POL_KEY, "/v", name, "/t", "REG_DWORD", "/d", "0", "/f"],
                           capture_output=True, timeout=30, creationflags=flags)
        except Exception: pass


def chrome_run_inst(argv, timeout=CHROME_TIMEOUT_S):
    """Chạy msiexec / bộ cài Chrome im lặng, cửa sổ ẩn, có timeout. → (mã thoát, chữ lỗi ngắn)."""
    try:
        r = subprocess.run([str(x) for x in argv], capture_output=True, timeout=timeout, creationflags=0x08000000 if WIN else 0)
        return r.returncode, ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")[-200:]
    except subprocess.TimeoutExpired:
        return 124, "qua thoi gian (%ds)" % timeout
    except Exception as e:
        return 9009, str(e)[:200]


def chrome_install_win(build, base=BASE, log=lambda m: None, download=None, verify_sig=None, run_inst=None, check_exists=None, set_policies=None):
    """Tải + kiểm kích thước (> 1 MB) + kiểm chữ ký Google + cài Chrome (MSI hoặc bản 2012 R2) + đặt chính sách nhẹ.
       → (ok, ver, err). Không bao giờ ném lỗi."""
    plan = chrome_installer_for(build)
    if not plan: return False, "", "khong ro build Windows (%s)" % build
    if plan["note"]: log(plan["note"])
    dl = download or (lambda u, d: chrome_download(u, d, base=base))
    vsig = verify_sig or chrome_verify_sig
    rinst = run_inst or chrome_run_inst
    chk = check_exists or chrome_exe_path
    pol = set_policies or chrome_set_policies
    dst = os.path.join(tempfile.gettempdir(), plan["file"])
    try:
        try:
            if os.path.exists(dst): os.remove(dst)
        except OSError: pass
        log("Google Chrome: đang tải %s" % plan["url"])
        dl(plan["url"], dst)
        sz = os.path.getsize(dst) if os.path.isfile(dst) else 0
        if sz <= CHROME_MIN_BYTES:
            return False, "", "file tai ve qua nho (%d byte)" % sz
        if plan.get("sha256"):                                     # 07.12b: bộ cài cố định (2012 R2) → phải đúng từng byte
            h = hashlib.sha256()
            with open(dst, "rb") as fh:
                for blk in iter(lambda: fh.read(1 << 20), b""): h.update(blk)
            if h.hexdigest().lower() != plan["sha256"].lower():
                return False, "", "sha256 bo cai khong khop (%s)" % h.hexdigest()[:16]
            log("Google Chrome: sha256 đã khớp — bỏ qua kiểm chữ ký Authenticode")      # 11.12a: sha256 cố định chặt hơn chữ ký
        else:                                                      # 11.12a: bộ cài không ghim sha256 (MSI mới nhất) → kiểm chữ ký Google
            ok_sig, detail = vsig(dst)
            if not ok_sig:
                return False, "", "chu ky Authenticode khong hop le (%s)" % (detail or "?")
        argv = ["msiexec.exe", "/i", dst, "/qn", "/norestart"] if plan["kind"] == "msi" else [dst] + list(plan.get("args") or ["/silent", "/install"])
        rc, out = rinst(argv, CHROME_TIMEOUT_S)
        exe = chk()
        if exe:
            try: pol()
            except Exception: pass
            return True, chrome_version(exe) if isinstance(exe, str) else "", ""
        return False, "", "cai xong (ma %s) nhung chua thay chrome.exe %s" % (rc, out.strip()[:80])
    except Exception as e:
        return False, "", "%s: %s" % (type(e).__name__, str(e)[:160])
    finally:
        try:
            if os.path.exists(dst): os.remove(dst)
        except OSError: pass


# ====================================================================================== 07.12i · WinRAR cho mọi máy Windows thuê
def winrar_exe_path(paths=WINRAR_PATHS):
    """Trả đường dẫn WinRAR.exe đầu tiên tồn tại trên máy, hoặc ''."""
    for p in paths:
        try:
            if os.path.isfile(p): return p
        except OSError: pass
    return ""


def winrar_state(done_json, exists):
    """Hàm thuần: xét trạng thái cài WinRAR từ logs\\winrar.done (dict / JSON str / None) và WinRAR.exe đang tồn tại hay không.
       → 'done' | 'present' | 'give_up' | 'install'."""
    return soft_state(done_json, exists, WINRAR_MAX_TRIES)


def winrar_install_win(base=BASE, log=lambda m: None, download=None, verify_sig=None, run_inst=None, check_exists=None):
    """Tải + kiểm kích thước (> 1 MB) + kiểm sha256 cố định (bỏ qua Authenticode khi đã khớp) + cài WinRAR im lặng (/S).
       → (ok, ver, err). Không bao giờ ném lỗi."""
    dl = download or (lambda u, d: chrome_download(u, d, base=base))
    rinst = run_inst or chrome_run_inst
    chk = check_exists or winrar_exe_path
    dst = os.path.join(tempfile.gettempdir(), WINRAR_FILE)
    try:
        try:
            if os.path.exists(dst): os.remove(dst)
        except OSError: pass
        log("WinRAR: đang tải %s" % WINRAR_URL)
        dl(WINRAR_URL, dst)
        sz = os.path.getsize(dst) if os.path.isfile(dst) else 0
        if sz <= WINRAR_MIN_BYTES:
            return False, "", "file tai ve qua nho (%d byte)" % sz
        h = hashlib.sha256()
        with open(dst, "rb") as fh:
            for blk in iter(lambda: fh.read(1 << 20), b""): h.update(blk)
        if h.hexdigest().lower() != WINRAR_SHA.lower():
            return False, "", "sha256 bo cai khong khop (%s)" % h.hexdigest()[:16]
        log("WinRAR: sha256 đã khớp — bỏ qua kiểm chữ ký Authenticode")      # 11.12a: sha256 cố định chặt hơn chữ ký, tránh PowerShell timeout trên máy yếu
        argv = [dst] + list(WINRAR_ARGS)
        rc, out = rinst(argv, WINRAR_TIMEOUT_S)
        if rc != 0:
            return False, "", "bo cai WinRAR tra ma %s %s" % (rc, (out or "").strip()[:80])
        exe = chk()
        if exe:
            return True, "7.23", ""
        return False, "", "cai xong (ma %s) nhung chua thay WinRAR.exe %s" % (rc, (out or "").strip()[:80])
    except Exception as e:
        return False, "", "%s: %s" % (type(e).__name__, str(e)[:160])
    finally:
        try:
            if os.path.exists(dst): os.remove(dst)
        except OSError: pass


# ====================================================================================== 07.12a · ⚖️ CÂN CPU GIỮA 2 CPU
# Máy PC / VPS GPU 2 CPU (2 × E5-2686 v4 = 72 luồng): Windows 10 chia 2 "nhóm CPU" và đặt MỖI tiến trình vào 1 nhóm lúc tạo (không bao giờ
# chia lại) → app / giả lập của khách có thể dồn về 1 CPU trong khi CPU kia rảnh. Cùng cách với máy chủ cloud phone (phonectl cpufair 06/12d,
# chạy thật từ 06/12): ~1 phút / lần đo % từng nhóm + CPU từng tiến trình CỦA KHÁCH (phiên màn hình ≥ 1, bỏ tiến trình hệ thống) trong 3 giây;
# nhóm nóng ≥ CF_MIN % và lệch ≥ CF_DIFF điểm → dời tối đa CF_MAX tiến trình (chọn tiến trình vừa khít phần lệch) sang nhóm nguội bằng
# SetThreadGroupAffinity từng luồng — app vẫn chạy, không mất dữ liệu. Tiến trình đã dời được GHIM (mỗi lượt dời nốt luồng mới sinh); vừa dời
# → CF_COOL_S giây không dời nữa (không đảo qua đảo lại); bị chặn quyền → 6 giờ sau mới thử lại. Máy còn rảnh (nhóm nóng < CF_MIN) thì để
# nguyên: dời sang CPU kia chỉ làm app đọc bộ nhớ xa hơn.
# Tắt: admin bấm "⚖️ Cân CPU máy PC" ở tab Máy PC (bản kê agent.cpu_fair = false → máy trả tiến trình đã dời về nhóm cũ) hoặc cb.json
# "cpu_fair": false trên máy. Máy chủ cloud phone (có C:\blue\phonectl.py) bỏ qua — cloudphoned đã tự cân máy ảo ở đó.
CF_MIN, CF_DIFF, CF_MAX, CF_COOL_S, CF_DENY_S = 35.0, 15.0, 2, 900, 6 * 3600
CF_SAMPLE_S, CF_EVERY_S, CF_FIRST_S = 3.0, 60, 120
CF_GAP_S = 600                                   # 07.12c: vừa dời ở máy → 10 phút CẢ MÁY không dời thêm (07/12 máy 100: Roblox 1→2 rồi 63 giây sau 2 Roblox khác 2→1 = đảo qua đảo lại)
CF_TRACK = 0.05                                  # tiến trình dùng ≥ chừng này luồng mới theo dõi (bỏ tiến trình đứng yên)
CF_FRESH_S = 300                                 # kết quả cũ hơn 5 phút thì không báo web nữa
CF_SRV = (r"C:\blue\phonectl.py", r"C:\blue\cloudphoned.py")
CF_SKIP = frozenset(("[system process]", "system", "idle", "registry", "memory compression", "secure system", "smss.exe", "csrss.exe",
                     "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe", "lsaiso.exe", "fontdrvhost.exe", "dwm.exe", "logonui.exe",
                     "audiodg.exe", "msmpeng.exe", "nissrv.exe", "sgrmbroker.exe"))


def cf_plan(grp, procs, old, t):
    """Chọn tiến trình dời sang nhóm CPU nào (hàm thuần — bộ thử gọi thẳng; cùng công thức phonectl.cpufair_plan).
       grp = [{"n": số luồng, "pct": % bận}, …] từng nhóm · procs = {khoá: {"g": nhóm đang chạy (None = chưa rõ), "use": số luồng đang dùng}}
       old = sổ {khoá: {"home", "pin", "t", "deny"}} → ([(khoá, từ nhóm, sang nhóm, use)], {"diff", "need", "hot", "cold", "why"})."""
    info = {"diff": None, "need": 0.0}
    if len(grp) < 2: info["why"] = "1nhom"; return [], info
    pc = [float(x.get("pct") or 0) for x in grp]; nn = [max(1, int(x.get("n") or 1)) for x in grp]
    hot = max(range(len(grp)), key=lambda i: (pc[i], -i)); cold = min(range(len(grp)), key=lambda i: (pc[i], i))
    diff = pc[hot] - pc[cold]; info.update(diff=round(diff, 1), hot=hot, cold=cold)
    if pc[hot] < CF_MIN: info["why"] = "ranh"; return [], info
    if diff < CF_DIFF: info["why"] = "deu"; return [], info
    bh, bc = pc[hot] * nn[hot] / 100.0, pc[cold] * nn[cold] / 100.0
    need = bh - (bh + bc) / (nn[hot] + nn[cold]) * nn[hot]          # số luồng phải chuyển để 2 nhóm cùng % (nhóm to / nhỏ khác nhau vẫn đúng)
    info["need"] = round(need, 2)
    cands = []
    for k, v in procs.items():
        o = old.get(k) or {}
        if v.get("g") != hot or float(v.get("use") or 0) < CF_TRACK: continue
        if float(o.get("deny") or 0) > t or t - float(o.get("t") or 0) < CF_COOL_S: continue
        cands.append((k, float(v["use"]), o.get("home")))
    moves = []
    while cands and len(moves) < CF_MAX and need >= 0.25:
        fit = [c for c in cands if c[1] <= 1.5 * need]              # dời xong phần lệch còn ≤ ½ → không đảo chiều
        if not fit: break
        k, u, home = min(fit, key=lambda c: (abs(need - c[1]) - (0.3 if c[2] == cold else 0.0), c[0]))   # vốn ở nhóm nguội → ưu tiên trả về nhà
        moves.append((k, hot, cold, round(u, 2))); need -= u; cands = [c for c in cands if c[0] != k]
    if not moves: info["why"] = "khongkhop" if cands else "khongcomay"
    return moves, info


class _CfGA(ctypes.Structure):
    _fields_ = [("Mask", ctypes.c_size_t), ("Group", ctypes.c_ushort), ("Res", ctypes.c_ushort * 3)]


class _CfTE(ctypes.Structure):                   # THREADENTRY32
    _fields_ = [("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong), ("tid", ctypes.c_ulong), ("pid", ctypes.c_ulong),
                ("base", ctypes.c_long), ("delta", ctypes.c_long), ("flags", ctypes.c_ulong)]


class _CfPE(ctypes.Structure):                   # PROCESSENTRY32W
    _fields_ = [("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong), ("pid", ctypes.c_ulong), ("heap", ctypes.c_size_t),
                ("mod", ctypes.c_ulong), ("threads", ctypes.c_ulong), ("ppid", ctypes.c_ulong), ("pri", ctypes.c_long), ("flags", ctypes.c_ulong),
                ("exe", ctypes.c_wchar * 260)]


class CfWin:
    """Lớp gọi Windows thật cho cf_round (bộ thử thay bằng lớp giả cùng tên hàm). kernel32 RIÊNG (use_last_error + kiểu đối số riêng)."""
    def __init__(self):
        k = ctypes.WinDLL("kernel32", use_last_error=True); H = ctypes.c_void_p; U = ctypes.c_ulong
        k.CreateToolhelp32Snapshot.restype = H; k.CreateToolhelp32Snapshot.argtypes = [U, U]
        k.Thread32First.argtypes = [H, ctypes.POINTER(_CfTE)]; k.Thread32Next.argtypes = [H, ctypes.POINTER(_CfTE)]
        k.Process32FirstW.argtypes = [H, ctypes.POINTER(_CfPE)]; k.Process32NextW.argtypes = [H, ctypes.POINTER(_CfPE)]
        k.OpenThread.restype = H; k.OpenThread.argtypes = [U, ctypes.c_int, U]
        k.OpenProcess.restype = H; k.OpenProcess.argtypes = [U, ctypes.c_int, U]
        k.CloseHandle.argtypes = [H]
        k.GetThreadGroupAffinity.argtypes = [H, ctypes.POINTER(_CfGA)]
        k.SetThreadGroupAffinity.argtypes = [H, ctypes.POINTER(_CfGA), ctypes.POINTER(_CfGA)]
        k.GetProcessTimes.argtypes = [H] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4
        k.ProcessIdToSessionId.argtypes = [U, ctypes.POINTER(U)]
        k.GetActiveProcessorCount.restype = U; k.GetActiveProcessorCount.argtypes = [ctypes.c_ushort]
        k.GetActiveProcessorGroupCount.restype = ctypes.c_ushort; k.GetActiveProcessorGroupCount.argtypes = []
        nt = ctypes.WinDLL("ntdll"); nt.NtQuerySystemInformationEx.restype = ctypes.c_long
        self.k, self.nt = k, nt

    def ngroups(self): return int(self.k.GetActiveProcessorGroupCount() or 1)

    def cpu_groups(self):
        """{(nhóm, luồng): (bận, tổng)} giờ CPU từng luồng của MỌI nhóm (NtQuerySystemInformationEx 8 theo nhóm) · không đọc được → None."""
        import struct
        out = {}
        for g in range(max(1, min(64, self.ngroups()))):
            buf = ctypes.create_string_buffer(48 * 64); ret = ctypes.c_ulong(0); gi = ctypes.c_ushort(g)
            if self.nt.NtQuerySystemInformationEx(8, ctypes.byref(gi), 2, buf, 48 * 64, ctypes.byref(ret)) != 0: return None
            raw = buf.raw
            for i in range(min(64, ret.value // 48)):
                idle, kern, user = struct.unpack_from("<qqq", raw, 48 * i)
                out[(g, i)] = (kern + user - idle, kern + user)
        return out or None

    def procs(self):
        """{pid: tên file chạy} mọi tiến trình (Toolhelp32)."""
        k = self.k; out = {}
        h = k.CreateToolhelp32Snapshot(2, 0)                          # TH32CS_SNAPPROCESS
        if not h or h == ctypes.c_void_p(-1).value: return out
        try:
            pe = _CfPE(); pe.dwSize = ctypes.sizeof(_CfPE)
            ok = k.Process32FirstW(h, ctypes.byref(pe))
            while ok:
                out[int(pe.pid)] = str(pe.exe or "")
                ok = k.Process32NextW(h, ctypes.byref(pe))
        finally: k.CloseHandle(h)
        return out

    def session(self, pid):
        s = ctypes.c_ulong(0)
        return int(s.value) if self.k.ProcessIdToSessionId(int(pid), ctypes.byref(s)) else None

    def threads(self, pids):
        """{pid: [tid, …]} các luồng của các tiến trình trong pids (1 lần chụp cho cả máy)."""
        k = self.k; out = {}; pids = {int(p) for p in pids}
        h = k.CreateToolhelp32Snapshot(4, 0)                          # TH32CS_SNAPTHREAD
        if not h or h == ctypes.c_void_p(-1).value: return out
        try:
            te = _CfTE(); te.dwSize = ctypes.sizeof(_CfTE)
            ok = k.Thread32First(h, ctypes.byref(te))
            while ok:
                if int(te.pid) in pids: out.setdefault(int(te.pid), []).append(int(te.tid))
                ok = k.Thread32Next(h, ctypes.byref(te))
        finally: k.CloseHandle(h)
        return out

    def ptimes(self, pids):
        """{pid: (lúc tạo, giờ CPU đã dùng — 100 ns)} — PROCESS_QUERY_LIMITED_INFORMATION; lúc tạo để không nhầm PID được dùng lại."""
        k = self.k; out = {}
        for pid in pids:
            h = k.OpenProcess(0x1000, 0, int(pid))
            if not h: continue
            try:
                c, e, kt, ut = ctypes.c_ulonglong(), ctypes.c_ulonglong(), ctypes.c_ulonglong(), ctypes.c_ulonglong()
                if k.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(ut)): out[int(pid)] = (int(c.value), kt.value + ut.value)
            finally: k.CloseHandle(h)
        return out

    def tgroups(self, tids):
        """{tid: nhóm CPU của luồng} — THREAD_QUERY_LIMITED_INFORMATION."""
        k = self.k; out = {}
        for tid in tids:
            h = k.OpenThread(0x0800, 0, int(tid))
            if not h: continue
            try:
                ga = _CfGA()
                if k.GetThreadGroupAffinity(h, ctypes.byref(ga)): out[int(tid)] = int(ga.Group)
            finally: k.CloseHandle(h)
        return out

    def move(self, tids, g):
        """Dời các luồng sang nhóm g (được chạy MỌI luồng của nhóm) → (số luồng đã ở / đã sang g, số bị CHẶN quyền, số lỗi khác)."""
        k = self.k; n = int(k.GetActiveProcessorCount(int(g)))
        if n <= 0: return 0, 0, len(tids)
        ga = _CfGA(); ga.Mask = (1 << n) - 1; ga.Group = int(g)
        ok = den = bad = 0
        for tid in tids:
            h = k.OpenThread(0x0020 | 0x0040, 0, int(tid))            # THREAD_SET_INFORMATION | THREAD_QUERY_INFORMATION
            if not h:
                if ctypes.get_last_error() == 5: den += 1
                else: bad += 1                                        # luồng vừa kết thúc …
                continue
            try:
                cur = _CfGA()
                if k.GetThreadGroupAffinity(h, ctypes.byref(cur)) and int(cur.Group) == int(g): ok += 1; continue
                if k.SetThreadGroupAffinity(h, ctypes.byref(ga), None): ok += 1
                elif ctypes.get_last_error() == 5: den += 1
                else: bad += 1
            finally: k.CloseHandle(h)
        return ok, den, bad


def _cf_load(path):
    try:
        with open(path, encoding="utf-8") as f: d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception: return {}


def _cf_save(path, d):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f)
        os.replace(path + ".tmp", path)
    except Exception: pass


def _cf_name(exe):
    return re.sub(r"[^A-Za-z0-9 ._()+-]", "?", str(exe or "?"))[:40]


def cf_metric(res, log, t):
    """Kết quả 1 lượt → info.cpu_fair cho web (cùng dạng metrics.cpu_fair của máy chủ cloud phone): % + số luồng từng nhóm, số tiến trình
       + luồng app của khách mỗi nhóm, đã dời 24 giờ, đang ghim, bị chặn, 3 lượt dời gần nhất."""
    lg = [x for x in log if t - float(x[0]) < 86400]
    return {"t": res.get("t"), "g": [x.get("pct") for x in res.get("grp") or []], "n": [x.get("n") for x in res.get("grp") or []],
            "vm": res.get("vm"), "use": res.get("use"), "pin": res.get("pinned", 0), "deny": res.get("deny", 0), "unk": res.get("unk", 0),
            "why": res.get("why", ""), "mv24": len(lg), "last": [{"n": x[1], "to": x[3], "t": int(x[0])} for x in lg[-3:]], "cfg": res.get("cfg"),
            "pc": 1}


def cf_round(w, path, on=True, dry=False, now=time.time, sleep=time.sleep, mypid=None):
    """1 lượt cân CPU → (info.cpu_fair hoặc None khi máy chỉ 1 nhóm CPU, [dòng nhật ký]). on=False: trả mọi tiến trình đã dời về nhóm cũ 1 lần.
       dry=True: chỉ đo + in, không dời, không ghi sổ."""
    t = now(); mypid = os.getpid() if mypid is None else mypid
    old = _cf_load(path)
    old_p = old.get("procs") if isinstance(old.get("procs"), dict) else {}
    log = [x for x in (old.get("log") or []) if isinstance(x, list) and len(x) == 4 and t - float(x[0] or 0) < 86400][-200:]
    acts = []
    if not on:                                                        # admin tắt → trả tiến trình đã dời về nhóm cũ
        n = 0
        pins = {k: o for k, o in old_p.items() if isinstance(o, dict) and o.get("pin") is not None and o.get("home") is not None and o["pin"] != o["home"]}
        if pins and not dry:
            pt = w.ptimes([int(o.get("pid") or 0) for o in pins.values()])
            th = w.threads([int(o.get("pid") or 0) for o in pins.values()])
            for k, o in pins.items():
                pid = int(o.get("pid") or 0)
                if pid not in pt or pt[pid][0] != o.get("c"): continue    # tiến trình đã thoát / PID của tiến trình khác
                ok, den, bad = w.move(th.get(pid, []), int(o["home"])); n += 1
                acts.append("%s: trả về CPU %d (%d luồng)" % (o.get("n") or k, int(o["home"]) + 1, ok))
        if not dry: _cf_save(path, {"t": t, "procs": {}, "log": log, "off": True})
        return {"off": True, "t": int(t), "reset": n, "pc": 1}, acts
    try: ng = int(w.ngroups())
    except Exception: ng = 1
    if ng < 2: return None, acts
    names = w.procs()
    cand = {}
    for pid, exe in names.items():
        if pid in (0, 4, mypid) or str(exe).lower() in CF_SKIP: continue
        s = w.session(pid)
        if s is None or s < 1: continue                               # dịch vụ / tiến trình hệ thống (phiên 0) → không đụng
        cand[pid] = exe
    g0 = w.cpu_groups(); p0 = w.ptimes(list(cand)); w0 = now()
    sleep(CF_SAMPLE_S)
    g1 = w.cpu_groups(); p1 = w.ptimes(list(cand)); dt = max(0.5, now() - w0)
    if not g0 or not g1: return {"t": int(t), "why": "khongdo", "pc": 1}, acts
    grp = []
    for g in sorted({x[0] for x in g1}):
        ks = [x for x in g1 if x[0] == g and x in g0]
        b = sum(g1[x][0] - g0[x][0] for x in ks); tt = sum(g1[x][1] - g0[x][1] for x in ks)
        grp.append({"n": len(ks), "pct": round(max(0.0, min(100.0, 100.0 * b / tt)), 1) if tt > 0 else 0.0})
    raw_g = [x["pct"] for x in grp]
    og = old.get("ema") if isinstance(old.get("ema"), dict) else {}
    if og.get("g") and len(og["g"]) == len(grp) and 0 <= t - float(og.get("t") or 0) < 180:     # TB với lần đo trước (≤ 3 phút, chưa dời gì)
        for x, p in zip(grp, og["g"]): x["pct"] = round((x["pct"] + float(p)) / 2, 1)              # → CPU vọt lên chốc lát không làm dời app
    seen = {}                                                         # khoá "pid:lúc tạo" → (pid, tên, luồng đang dùng)
    for pid in cand:
        if pid in p0 and pid in p1 and p0[pid][0] == p1[pid][0]:
            seen["%d:%d" % (pid, p1[pid][0])] = (pid, cand[pid], max(0, p1[pid][1] - p0[pid][1]) / 1e7 / dt)
    track = {k: v for k, v in seen.items() if v[2] >= CF_TRACK or k in old_p}
    th = w.threads([v[0] for v in track.values()])
    tg = w.tgroups([x for v in track.values() for x in th.get(v[0], [])])
    procs, new = {}, {}
    for k, (pid, exe, use) in track.items():
        cnt = {}
        for x in th.get(pid, []):
            if x in tg: cnt[tg[x]] = cnt.get(tg[x], 0) + 1
        g = max(cnt, key=lambda k_: (cnt[k_], -k_)) if cnt else None    # nhóm có NHIỀU luồng của tiến trình nhất
        o = old_p.get(k) if isinstance(old_p.get(k), dict) else {}
        u_ = (use + float(o["use"])) / 2 if o.get("use") is not None and t - float(old.get("t") or 0) < 180 else use
        procs[k] = {"g": g, "use": round(u_, 2)}
        e = {"pid": pid, "c": int(k.split(":")[1]), "n": _cf_name(exe), "home": o.get("home") if o.get("home") is not None else g, "use": round(use, 2)}
        for kk in ("pin", "t", "deny"):
            if o.get(kk) is not None: e[kk] = o[kk]
        new[k] = e
    rep = 0
    for k, e in new.items():                                          # tiến trình đã ghim: dời nốt luồng mới sinh ở nhóm cũ
        pin = e.get("pin")
        if pin is None or float(e.get("deny") or 0) > t: continue
        stray = [x for x in th.get(e["pid"], []) if tg.get(x) is not None and tg[x] != pin]
        if stray and not dry: rep += w.move(stray, int(pin))[0]
        procs[k]["g"] = int(pin)
    moves, info = cf_plan(grp, procs, new, t)
    last_mv = max([float(x[0]) for x in log] or [0.0])
    if moves and t - last_mv < CF_GAP_S: moves, info = [], dict(info, why="cho")      # 07.12c: còn trong 10 phút sau lần dời trước → chờ
    moved = []
    for k, f, to, u in moves:
        e = new[k]
        if dry: moved.append({"n": e["n"], "f": f, "to": to, "u": u, "dry": 1}); acts.append("(thử) %s: sẽ dời sang CPU %d (dùng %.1f luồng)" % (e["n"], to + 1, u)); continue
        ok, den, bad = w.move(th.get(e["pid"], []), to)
        if ok and ok >= den:
            e.update(pin=to, t=t); procs[k]["g"] = to; moved.append({"n": e["n"], "f": f, "to": to, "u": u}); log.append([t, e["n"], f, to])
            if e.get("home") == to: e.pop("pin", None)               # về đúng nhóm gốc → khỏi ghim
            acts.append("%s: dời sang CPU %d (app dùng %.1f luồng, %d luồng đã dời) — CPU %d: %.0f%% · CPU %d: %.0f%%"
                        % (e["n"], to + 1, u, ok, f + 1, grp[f]["pct"], to + 1, grp[to]["pct"]))
        elif den:
            e["deny"] = t + CF_DENY_S
            acts.append("%s: KHÔNG dời được — app chặn đổi luồng (%d luồng bị từ chối), %d giờ sau thử lại" % (e["n"], den, CF_DENY_S // 3600))
        else:
            e["t"] = t
            acts.append("%s: dời lỗi (%d luồng lỗi) — thử lại sau %d phút" % (e["n"], bad, CF_COOL_S // 60))
    cnt_g = [0] * len(grp); use_g = [0.0] * len(grp)
    for v in procs.values():
        if v["g"] is not None and 0 <= v["g"] < len(grp) and v["use"] >= CF_TRACK: cnt_g[v["g"]] += 1; use_g[v["g"]] += v["use"]
    res = {"ok": True, "t": int(t), "grp": grp, "vm": cnt_g, "use": [round(x, 1) for x in use_g], "n": len(procs),
           "unk": sum(1 for v in procs.values() if v["g"] is None), "diff": info.get("diff"), "need": info.get("need"), "why": info.get("why", ""),
           "moved": moved, "pinned": sum(1 for e in new.values() if e.get("pin") is not None and e.get("pin") != e.get("home")),
           "deny": sum(1 for e in new.values() if float(e.get("deny") or 0) > t), "rep": rep, "cfg": [CF_MIN, CF_DIFF, CF_MAX, int(CF_COOL_S)]}
    if not dry: _cf_save(path, {"t": t, "procs": new, "log": log[-200:], "ema": {} if moved else {"t": t, "g": raw_g}})   # vừa dời → lần sau đo mới hẳn
    return cf_metric(res, log, t), acts


# ====================================================================================== 07.12c · 🩺 SỨC KHOẺ MÁY (vì sao máy sập)
# VPS GPU khách báo "treo được vài tab là sập hẳn" (07/12: máy 113 / 100 / 21 / 30 khởi động lại giữa chừng) mà web không biết vì sao.
# Agent đọc nhật ký System 3 ngày (cùng cách cloudphoned 06/12c): 41 = Kernel-Power tắt ngang (BugcheckCode ≠ 0 → màn xanh, = 0 → treo cứng /
# mất điện / nguồn yếu), 1001 = BugCheck màn xanh, 6008 = tắt không bình thường, 1074 = ai / chương trình nào chủ động khởi động lại
# (khách bấm, Windows Update…) · số lỗi phần cứng WHEA · số lần driver card đồ hoạ treo rồi tự hồi (Display 4101 / nvlddmkm) · số file
# minidump · số thanh RAM / số khe · nhiệt độ + % + công suất GPU (nvidia-smi ~1 phút / lần, giữ nhiệt cao nhất 1 giờ). Chỉ ĐỌC, không đổi gì trên máy.
HL_SCAN_S, HL_GPU_S, HL_FIRST_S, HL_TMAX_S = 600, 60, 60, 3600
HL_PS = (
    r"$b = try { (Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).LastBootUpTime } catch { $null }; "
    r"if ($b) { 'BOOT=' + [int64](($b.ToUniversalTime() - [datetime]'1970-01-01').TotalSeconds) }; "
    r"$s = (Get-Date).AddDays(-3); $e0 = [datetime]'1970-01-01'; "
    r"try { Get-WinEvent -FilterHashtable @{LogName='System'; Id=41,1001,6008,1074; StartTime=$s} -ErrorAction SilentlyContinue "
    r"| Where-Object { ($_.Id -eq 41 -and $_.ProviderName -match 'Kernel-Power') -or ($_.Id -eq 6008 -and $_.ProviderName -match 'EventLog') "
    r"-or ($_.Id -eq 1001 -and $_.ProviderName -match 'BugCheck|SystemErrorReporting') -or ($_.Id -eq 1074 -and $_.ProviderName -match 'User32') } "
    r"| Select-Object -First 120 | ForEach-Object { "
    r"$ts = [int64](($_.TimeCreated.ToUniversalTime() - $e0).TotalSeconds); "
    r"$p0 = if ($_.Properties -and $_.Properties.Count -gt 0) { '' + $_.Properties[0].Value } else { '' }; "
    r"$msg = (($_.Message -replace '[\r\n]+',' ') -replace '\|',' '); "
    r"if ($msg.Length -gt 200) { $msg = $msg.Substring(0, 200) }; "
    r"'EV=' + $ts + '|' + $_.Id + '|' + ($p0 -replace '\|',' ') + '|' + $msg } } catch {}; "
    r"try { 'WHEA=' + @(Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-WHEA-Logger'; StartTime=$s} "
    r"-MaxEvents 999 -ErrorAction SilentlyContinue).Count } catch {}; "
    r"try { $nv = @(Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Display','nvlddmkm'; StartTime=$s} -MaxEvents 999 "
    r"-ErrorAction SilentlyContinue | Where-Object { $_.ProviderName -eq 'nvlddmkm' -or $_.Id -eq 4101 }); 'NV=' + $nv.Count; "
    r"if ($nv.Count) { 'NVT=' + [int64](($nv[0].TimeCreated.ToUniversalTime() - $e0).TotalSeconds) } } catch {}; "
    r"try { 'DMP=' + @(Get-ChildItem ($env:SystemRoot + '\Minidump\*.dmp') -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $s }).Count } catch {}; "
    r"try { 'RAM=' + ((@(Get-CimInstance Win32_PhysicalMemory -ErrorAction Stop) | ForEach-Object { [int]($_.Capacity / 1GB) }) -join ',') } catch {}; "
    r"try { 'SLOTS=' + [int]((Get-CimInstance Win32_PhysicalMemoryArray -ErrorAction Stop | Measure-Object -Property MemoryDevices -Sum).Sum) } catch {}; "
    r"try { foreach ($x in @(Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-WHEA-Logger'; StartTime=$s} -MaxEvents 200 "
    r"-ErrorAction SilentlyContinue)) { $m = ('' + $x.Message) -replace '[\r\n]+',' | '; "
    r"$c = if ($m -match 'component:\s*([^|]+)') { $matches[1].Trim() } else { '' }; $so = if ($m -match 'Error Source:\s*([^|]+)') { $matches[1].Trim() } else { '' }; "
    r"$ty = if ($m -match 'Error Type:\s*([^|]+)') { $matches[1].Trim() } else { '' }; $ap = if ($m -match 'APIC ID[^:|]*:\s*(\d+)') { $matches[1] } else { '' }; "
    r"$dv = if ($m -match 'Primary Device Name:\s*([^|]+)') { $matches[1].Trim() } elseif ($m -match 'Device Name:\s*([^|]+)') { $matches[1].Trim() } else { '' }; "
    r"'WH=' + $x.Id + '|' + ($c -replace '\|',' ') + '|' + ($so -replace '\|',' ') + '|' + ($ty -replace '\|',' ') + '|' + $ap + '|' + ($dv -replace '\|',' ') } } catch {}; "
    r"try { $wk = 'MCABank','MciStat','MciAddr','MciMisc','ApicId','ErrorSource','ValidBits','PhysicalAddress','Node','Card','Module','Bank','Device','Channel','ErrorType'; "
    r"foreach ($e in @(Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-WHEA-Logger'; Id=47,19,18; StartTime=$s} -MaxEvents 60 -ErrorAction SilentlyContinue)) { "
    r"try { $ts = [int64](($e.TimeCreated.ToUniversalTime() - $e0).TotalSeconds); $x = [xml]$e.ToXml(); $kv = @(); $raw = ''; "
    r"foreach ($d in @($x.Event.EventData.Data)) { $nm = '' + $d.Name; $vl = ('' + $d.InnerText).Trim(); "
    r"if ($nm -eq 'RawData') { $raw = $vl -replace '[^0-9A-Fa-f]',''; if ($raw.Length -gt 4096) { $raw = $raw.Substring(0, 4096) } } "
    r"elseif ($wk -contains $nm -and $vl -ne '') { $kv += ($nm + '=' + ($vl -replace '[|;=]','')) } }; "
    r"'WX=' + $e.Id + '|' + $ts + '|' + ($kv -join ';') + '|' + $raw } catch {} } } catch {}; "
    r"try { $bp = $null; $nb = 0; $hf = $false; "
    r"$bk = Get-Item 'HKLM:\SYSTEM\CurrentControlSet\Control\WHEA\BadPages' -ErrorAction SilentlyContinue; "
    r"if ($bk) { foreach ($vn in $bk.GetValueNames()) { $v = $bk.GetValue($vn); if ($v -is [byte[]]) { $nb += $v.Length; $hf = $true } } }; "
    r"if (-not $hf) { $wk2 = Get-Item 'HKLM:\SYSTEM\CurrentControlSet\Control\WHEA' -ErrorAction SilentlyContinue; "
    r"if ($wk2) { $v = $wk2.GetValue('BadPages'); if ($v -is [byte[]]) { $nb = $v.Length; $hf = $true } } }; "
    r"if ($hf) { $bp = [int][math]::Floor($nb / 8) } "
    r"else { $bo = & bcdedit.exe /enum '{badmemory}' 2>$null; if ($LASTEXITCODE -eq 0 -and $bo) { $in = $false; $cnt = 0; "
    r"foreach ($ln in $bo) { if ($ln -match '^\s*badmemorylist\s+(.+)$') { $in = $true; $cnt += @($matches[1].Trim() -split '\s+' | Where-Object { $_ -match '^(0x)?[0-9a-fA-F]+$' }).Count } "
    r"elseif ($in -and $ln -match '^\s+(.+)$') { $cnt += @($matches[1].Trim() -split '\s+' | Where-Object { $_ -match '^(0x)?[0-9a-fA-F]+$' }).Count } "
    r"elseif ($in) { $in = $false } }; $bp = $cnt } }; "
    r"if ($null -ne $bp) { 'BADPG=' + $bp } } catch {}; "
    r"try { Get-CimInstance Win32_VideoController -ErrorAction Stop | ForEach-Object { 'VGA=' + (('' + $_.Name) -replace '\|',' ') + '|' + $_.DriverVersion "
    r"+ '|' + (('' + $_.PNPDeviceID) -replace '\|',' ') + '|' + $_.ConfigManagerErrorCode + '|' + $(if ($_.DriverDate) { ([datetime]$_.DriverDate).ToString('yyyyMMdd') } else { '' }) } } catch {}; "
    r"exit 0"
)


def _hl_bugcheck(eid, p0, msg):
    """Mã màn xanh từ 1 sự kiện (41: Properties[0] = BugcheckCode · 1001: '0x…' trong lời) — 0 = không có mã (treo cứng / mất điện)."""
    s = (p0 or "").strip()
    if eid == 41:
        if re.fullmatch(r"0x[0-9a-fA-F]+|\d+", s):
            try: return int(s, 0)
            except ValueError: pass
        m = re.search(r"BugcheckCode\s*[:=]?\s*(0x[0-9a-fA-F]+|\d+)", msg or "", re.I)
        if m:
            try: return int(m.group(1), 0)
            except ValueError: pass
        return 0
    if eid == 1001:
        m = re.search(r"\b0x([0-9a-fA-F]{1,8})\b", s + " " + (msg or ""))
        if m:
            try: return int(m.group(1), 16)
            except ValueError: pass
    return 0


def _hl_who(msg):
    """1074: tên chương trình đã chủ động tắt / khởi động lại (vd shutdown.exe, TrustedInstaller.exe, MoUsoCoreWorker.exe, explorer.exe)."""
    m = re.search(r"([A-Za-z0-9_.-]+\.exe)", msg or "", re.I)
    return m.group(1)[:32] if m else "?"


def hl_drv_ver(raw, ven=""):
    """Bản driver Windows → bản người dùng thấy: NVIDIA '27.21.14.6677' → '466.77' (5 số cuối của 2 nhóm cuối). Hãng khác / lạ → giữ nguyên (≤ 24 ký tự)."""
    raw = re.sub(r"[^0-9.]", "", str(raw or ""))[:24]
    p = raw.split(".")
    if ven.upper() == "10DE" and len(p) == 4 and all(x.isdigit() for x in p) and len(p[2]) == 2:   # driver cơ bản của Windows (10.0.10586.0) giữ nguyên
        d = (p[2] + p[3].zfill(4))[-5:]
        return "%d.%s" % (int(d[:3]), d[3:])
    return raw


def hl_parse(text, now=None, srat=None):
    """Hàm thuần (bộ thử gọi thẳng): đầu ra HL_PS → {"n24", "n72": số lần SẬP (41 / 1001 / 6008 trong 120 giây = 1 lần), "last": epoch lần sập
       mới nhất, "codes": ["0x00000116", …] (mã màn xanh, mới nhất trước, 0 = treo cứng / mất điện → không ghi), "hang": số lần sập KHÔNG có mã,
       "rs": [[epoch, "tên.exe"], …] (≤ 5 lần chủ động khởi động lại gần nhất), "boot", "whea", "nv", "nvt", "dmp", "ram": [GB / thanh], "slots",
       "mem": giải mã khe RAM lỗi + GB từng CPU theo SRAT, "bp": số trang RAM Windows đã loại}."""
    now_ts = time.time() if now is None else float(now)
    out = {"n24": 0, "n72": 0, "last": None, "codes": [], "hang": 0, "rs": [], "boot": None}
    evs = []; wh = []; wx = []
    for raw in (text or "").splitlines():
        ln = raw.strip()
        if "=" not in ln: continue
        k, v = ln.split("=", 1)
        if k == "EV":
            parts = v.split("|", 3)
            if len(parts) < 2: continue
            try: ts = int(float(parts[0].strip())); eid = int(parts[1].strip())
            except ValueError: continue
            if ts <= 0 or ts > now_ts + 3600 or now_ts - ts > 72 * 3600: continue
            p0 = parts[2] if len(parts) > 2 else ""; msg = parts[3] if len(parts) > 3 else ""
            if eid == 1074:
                if len(out["rs"]) < 5: out["rs"].append([ts, _hl_who(msg)])
            elif eid in (41, 1001, 6008):
                evs.append((ts, eid, _hl_bugcheck(eid, p0, msg)))
        elif k in ("BOOT", "WHEA", "NV", "NVT", "DMP", "SLOTS"):
            try:
                n = int(float(v.strip()))
                if n >= 0: out[k.lower()] = n
            except ValueError: pass
        elif k == "BADPG":
            try:
                n = int(float(v.strip()))
                if n >= 0: out["bp"] = n
            except ValueError: pass
        elif k == "RAM":
            out["ram"] = [int(x) for x in v.split(",") if x.strip().isdigit()][:32]
        elif k == "WH":                                              # 07.12e: 1 lỗi WHEA → gom ở dưới
            q = (v.split("|") + [""] * 5)[:6]
            wh.append([re.sub(r"[^ -~]", "?", x.strip())[:48] for x in q])
        elif k == "WX":                                              # 07.12h: sự kiện WHEA chi tiết (CPER / MCA) → giải mã khe RAM
            q = (v.split("|", 3) + ["", "", ""])[:4]
            try:
                eid = int(q[0].strip())
                ts = int(float(q[1].strip())) if q[1].strip() else 0
            except ValueError:
                continue
            f = {}
            for item in q[2].split(";"):
                if "=" in item:
                    fk, fv = item.split("=", 1)
                    fk, fv = fk.strip(), fv.strip()
                    if fk: f[fk] = fv
            rh = re.sub(r"[^0-9a-fA-F]", "", q[3])[:4096]
            if len(rh) % 2: rh = rh[:-1]
            try: rb = bytes.fromhex(rh) if rh else b""
            except ValueError: rb = b""
            wx.append({"id": eid, "ts": ts, "f": f, "raw": rb})
        elif k == "VGA":                                             # 07.12d: card màn hình đang cắm → [tên, bản driver, "10DE:1B80", mã lỗi, ngày driver]
            q = (v.split("|") + ["", "", "", ""])[:5]
            m = re.search(r"VEN_([0-9A-F]{4})&DEV_([0-9A-F]{4})", q[2].upper())
            try: err = int(q[3].strip() or 0)
            except ValueError: err = -1
            if len(out.setdefault("vga", [])) < 6:
                out["vga"].append([re.sub(r"[^ -~]", "?", q[0].strip())[:60], hl_drv_ver(q[1], m.group(1) if m else ""), "%s:%s" % m.groups() if m else "",
                                   err, q[4].strip()[:8]])
    evs.sort(key=lambda x: x[0], reverse=True)
    cl = []                                                          # [ts, code] mới nhất trước — 41 + 6008 + 1001 của cùng 1 lần sập (≤ 120 s) gộp 1
    for ts, eid, code in evs:
        if cl and abs(cl[-1][0] - ts) <= 120:
            if not cl[-1][1] and code: cl[-1][1] = code
        else:
            cl.append([ts, code])
    out["n24"] = sum(1 for ts, _ in cl if now_ts - ts <= 86400)
    out["n72"] = len(cl)
    out["hang"] = sum(1 for _, c in cl if not c)
    if cl: out["last"] = cl[0][0]
    for _, c in cl:
        hx = "0x%08x" % c
        if c and hx not in out["codes"]: out["codes"].append(hx)
        if len(out["codes"]) >= 5: break
    out["rs"].sort(key=lambda x: -x[0])
    if wh: out["wh"] = hl_whea(wh)
    sr = srat if isinstance(srat, dict) else {}
    gb = sr.get("gb")
    if isinstance(gb, dict): gb = [gb.get(i, 0) for i in range(max(gb) + 1)] if gb else []
    elif isinstance(gb, (list, tuple)): gb = list(gb)
    else: gb = []
    if wx:
        out["mem"] = hl_memslot(wx, sr)
        if gb: out["mem"]["gb"] = gb
    elif len(gb) >= 2:
        out["mem"] = {"gb": gb}
    return out


def hl_whea(rows):
    """Hàm thuần: [[id, thành phần, nguồn lỗi, kiểu lỗi, APIC ID, thiết bị], …] (≤ 200 lỗi WHEA mới nhất) → {"n": số dòng, "fatal": số lỗi NẶNG (id 18 / 20 / 46),
       "top": [[số lần, id, thành phần, kiểu lỗi], …] ≤ 4 nhóm nhiều nhất, "cpu": [số lỗi CPU 1, CPU 2] theo APIC ID (< 64 = CPU 1 · 2 × E5 v4),
       "apic": [[APIC ID, số lần], …] ≤ 4, "dev": [[thiết bị PCIe, số lần], …] ≤ 3}."""
    grp, apic, dev = {}, {}, {}
    cpu = [0, 0]; fatal = 0
    for r in rows:
        r = (list(r) + [""] * 6)[:6]
        try: eid = int(r[0])
        except ValueError: eid = 0
        if eid in (18, 20, 46): fatal += 1
        kk = (eid, r[1], r[3]); grp[kk] = grp.get(kk, 0) + 1
        if r[4].isdigit():
            a = int(r[4]); apic[a] = apic.get(a, 0) + 1; cpu[1 if a >= 64 else 0] += 1
        if r[5]:
            m = re.search(r"VEN_([0-9A-Fa-f]{4})&DEV_([0-9A-Fa-f]{4})", r[5])
            d = ("%s:%s" % m.groups()).upper() if m else r[5][:40]
            dev[d] = dev.get(d, 0) + 1
    top = sorted(grp.items(), key=lambda x: -x[1])[:4]
    return {"n": len(rows), "fatal": fatal, "top": [[n, k[0], k[1], k[2]] for k, n in top], "cpu": cpu,
            "apic": [[a, n] for a, n in sorted(apic.items(), key=lambda x: -x[1])[:4]], "dev": [[d, n] for d, n in sorted(dev.items(), key=lambda x: -x[1])[:3]]}


# 07.12h · 🧠 RAM hỏng khe nào (bảng ACPI SRAT + giải mã CPER / MCA)
CPER_XPF_MCA = "8a1e1d01-42f9-4557-9c33-565e5cccb3b0"
CPER_PLAT_MEM = "a5bc1114-6f64-4ede-b863-3e83ed7c83b1"


def srat_read():
    """Đọc bảng ACPI SRAT qua GetSystemFirmwareTable (chỉ Windows, chỉ đọc). Không phải Windows / lỗi → b''."""
    if not WIN: return b""
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        fn = k32.GetSystemFirmwareTable
        fn.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32]
        fn.restype = ctypes.c_uint32
        sig = int.from_bytes(b"SRAT", "little")
        sz = fn(0x41435049, sig, None, 0)
        if sz < 48 or sz > 4 * 1024 * 1024: return b""
        buf = ctypes.create_string_buffer(sz)
        got = fn(0x41435049, sig, buf, sz)
        return buf.raw[:got] if 48 <= got <= sz else b""
    except Exception:
        return b""


def srat_parse(b):
    """Hàm thuần: bytes bảng ACPI SRAT → {"apic": {apic_id: node}, "mem": [[node, base, length], …], "gb": [GB node0, GB node1, …]}.
       Chuẩn hoá node về chỉ số 0, 1, … theo thứ tự tăng dần."""
    if not isinstance(b, (bytes, bytearray, memoryview)) or len(b) < 48:
        return {"apic": {}, "mem": [], "gb": []}
    b = bytes(b)
    raw_apic, raw_mem, doms = {}, [], set()
    off, n = 48, len(b)
    while off + 2 <= n:
        et, el = b[off], b[off + 1]
        if el < 2 or off + el > n: break
        if et == 0 and el >= 16:                                     # Processor Local APIC Affinity
            flags = struct.unpack_from("<I", b, off + 4)[0]
            if flags & 1:
                dom = b[off + 2] | (b[off + 9] << 8) | (b[off + 10] << 16) | (b[off + 11] << 24)
                raw_apic[b[off + 3]] = dom; doms.add(dom)
        elif et == 1 and el >= 40:                                   # Memory Affinity
            flags = struct.unpack_from("<I", b, off + 28)[0]
            if flags & 1:
                dom = struct.unpack_from("<I", b, off + 2)[0]
                base = struct.unpack_from("<Q", b, off + 8)[0]
                length = struct.unpack_from("<Q", b, off + 16)[0]
                if length > 0: raw_mem.append((dom, base, length)); doms.add(dom)
        elif et == 2 and el >= 24:                                   # Processor Local x2APIC Affinity
            flags = struct.unpack_from("<I", b, off + 12)[0]
            if flags & 1:
                dom = struct.unpack_from("<I", b, off + 4)[0]
                x2 = struct.unpack_from("<I", b, off + 8)[0]
                raw_apic[x2] = dom; doms.add(dom)
        off += el
    nodes = sorted(doms)
    nmap = {d: i for i, d in enumerate(nodes)}
    apic = {a: nmap[d] for a, d in raw_apic.items()}
    mem = [[nmap[d], base, length] for d, base, length in raw_mem]
    gb_b = {}
    for nd, _, length in mem: gb_b[nd] = gb_b.get(nd, 0) + length
    gb = []
    if mem:
        for i in range(len(nodes)):
            v = round(gb_b.get(i, 0) / (1 << 30), 1)
            gb.append(int(v) if v == int(v) else v)
    return {"apic": apic, "mem": mem, "gb": gb}


def _hl_int(v):
    if isinstance(v, bool) or v is None: return None
    if isinstance(v, int): return v
    s = str(v).strip()
    if not s: return None
    try: return int(s, 0)
    except ValueError: pass
    try: return int(s, 10)                                           # "0010" (số 0 đứng đầu) → 10
    except ValueError: return None


def hl_memslot(rows, srat=None):
    """Hàm thuần: rows từ dòng WX ([{"id", "ts", "f", "raw"}, …]) + srat → {"sl": [[khe, sock(0/1/-1), ch(-1), n, bank(-1)], …] ≤ 8,
       "un": không ra khe A–H, "n": tổng, "fatal": số Id 18, "pg": số PFN khác nhau (≤ 64), "oth": số sự kiện KHÔNG phải lỗi RAM (bỏ qua)}.
       Chỉ tính lỗi RAM: Id 47 · section Platform memory · MCA có MCACOD mẫu bộ điều khiển nhớ — lỗi cache / PCIe của CPU (Id 19 / 18)
       không bị đổ oan cho RAM ("RAM lỗi ở CPU 2")."""
    sr = srat if isinstance(srat, dict) else {}
    apic_map = sr.get("apic") or {}
    mem_rng = sr.get("mem") or []
    grp, pfns = {}, set()
    fatal = un = oth = 0
    for r in rows or []:
        if not isinstance(r, dict): continue
        eid = _hl_int(r.get("id")) or 0
        f = r.get("f") if isinstance(r.get("f"), dict) else {}
        raw = r.get("raw") or b""
        if isinstance(raw, str):
            try: raw = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", raw))
            except ValueError: raw = b""
        bank = status = mca_addr = apic = phys = node = ch = None
        got_cper = plat = False
        pos = raw.find(b"CPER") if isinstance(raw, (bytes, bytearray)) else -1
        if pos >= 0 and len(raw) - pos >= 128:
            cper = raw[pos:]
            sec_cnt = min(struct.unpack_from("<H", cper, 10)[0], 32)
            for idx in range(sec_cnt):
                doff = 128 + idx * 72
                if doff + 72 > len(cper): break
                soff, slen = struct.unpack_from("<II", cper, doff)
                if soff < 128 or soff >= len(cper): continue
                guid = str(uuid.UUID(bytes_le=cper[doff + 16:doff + 32])).lower()
                sec = cper[soff:soff + slen]
                if guid == CPER_XPF_MCA:
                    got_cper = True
                    if len(sec) >= 40: bank = struct.unpack_from("<I", sec, 36)[0]
                    if len(sec) >= 48: status = struct.unpack_from("<Q", sec, 40)[0]
                    if len(sec) >= 56: mca_addr = struct.unpack_from("<Q", sec, 48)[0]
                    if len(sec) >= 72: apic = struct.unpack_from("<I", sec, 68)[0]
                    if status is not None and (status & (1 << 58)) and mca_addr is not None:
                        phys = mca_addr
                elif guid == CPER_PLAT_MEM:
                    got_cper = plat = True
                    if len(sec) >= 8:
                        vb = struct.unpack_from("<Q", sec, 0)[0]
                        if (vb & (1 << 1)) and len(sec) >= 24: phys = struct.unpack_from("<Q", sec, 16)[0]
                        if (vb & (1 << 3)) and len(sec) >= 34: node = struct.unpack_from("<H", sec, 32)[0]
        if not got_cper:
            bank = _hl_int(f.get("MCABank"))
            if bank is None: bank = _hl_int(f.get("Bank"))
            status = _hl_int(f.get("MciStat"))
            apic = _hl_int(f.get("ApicId"))
            mca_addr = _hl_int(f.get("MciAddr"))
            vb = _hl_int(f.get("ValidBits"))
            pf = _hl_int(f.get("PhysicalAddress"))
            if pf is not None and (vb is None or (vb & (1 << 1))): phys = pf
            elif mca_addr is not None and (status is None or (status & (1 << 58))): phys = mca_addr
            nf = _hl_int(f.get("Node"))
            if nf is not None and (vb is None or (vb & (1 << 3))): node = nf
        mc_mem = False
        if status is not None:
            mcacod = status & 0xFFFF
            if (mcacod & 0xEF80) == 0x0080:
                mc_mem = True
                c = mcacod & 0xF
                if c != 15: ch = c
        if not (eid == 47 or plat or mc_mem):                        # lỗi cache / đường nối / PCIe của CPU → không phải RAM
            oth += 1; continue
        if eid == 18: fatal += 1
        if ch is None:
            cf = _hl_int(f.get("Channel"))
            if cf is not None and 0 <= cf < 8: ch = cf
        sock = None
        if apic is not None and apic in apic_map: sock = apic_map[apic]
        if sock is None and phys is not None:
            for nd, base, length in mem_rng:
                if base <= phys < base + length: sock = nd; break
        if sock is None and node is not None and node >= 0: sock = node
        if sock in (0, 1) and ch is not None and 0 <= ch <= 3:
            slot = "ABCDEFGH"[sock * 4 + ch]
        elif sock is not None and sock >= 0:
            slot = "CPU%d?" % (sock + 1); un += 1
        else:
            slot = "?"; un += 1
        if phys is not None and phys >= (1 << 20) and len(pfns) < 64:
            pfns.add(phys >> 12)
        key = (slot, sock if sock is not None else -1, ch if ch is not None else -1)
        cur = grp.get(key)
        bk = bank if bank is not None else -1
        if cur is None: grp[key] = [1, bk]
        else:
            cur[0] += 1
            if cur[1] < 0 and bk >= 0: cur[1] = bk
    sl = [[k[0], k[1], k[2], v[0], v[1]] for k, v in sorted(grp.items(), key=lambda x: (-x[1][0], x[0][0]))[:8]]
    n = sum(v[0] for v in grp.values())
    return {"sl": sl, "un": un, "n": n, "fatal": fatal, "pg": len(pfns), "oth": oth}


def hl_smi_path():
    """nvidia-smi: PATH → System32 → thư mục NVSMI → kho driver (driver cũ cài từ ISO không đưa vào PATH). Không có → ''."""
    import glob, shutil
    p = shutil.which("nvidia-smi") or ""
    if p: return p
    for c in [r"C:\Windows\System32\nvidia-smi.exe", r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"] + \
             sorted(glob.glob(r"C:\Windows\System32\DriverStore\FileRepository\nv*\nvidia-smi.exe"), reverse=True):
        if os.path.isfile(c): return c
    return ""


def hl_gpu_parse(text):
    """Hàm thuần: 'nhiệt, %, W, W giới hạn' từng dòng (csv, noheader, nounits) → [[°C, %, W, W giới hạn], …] (số lỗi / [N/A] → None)."""
    rows = []
    for ln in (text or "").splitlines():
        cells = [c.strip() for c in ln.split(",")]
        if len(cells) < 2: continue
        vals = []
        for c in cells[:4]:
            try: vals.append(round(float(c)))
            except ValueError: vals.append(None)
        while len(vals) < 4: vals.append(None)
        if vals[0] is None and vals[1] is None: continue
        rows.append(vals)
    return rows[:6]


def hl_gpu_sample(smi, run=subprocess.run):
    if not smi: return None
    r = run([smi, "--query-gpu=temperature.gpu,utilization.gpu,power.draw,power.limit", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=20, creationflags=0x08000000 if WIN else 0)
    return hl_gpu_parse(r.stdout or "")


VH_EVERY_S = 6 * 3600                   # 07.12g · 🔧 tự sửa driver VGA tối đa 1 lần / 6 giờ
VH_PS = (
    r"$d = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'PCI\VEN_10DE*' -and $_.Class -eq 'Display' "
    r"-and [int]$_.ConfigManagerErrorCode -eq 32 }); 'N=' + $d.Count; "
    r"if ($d.Count) { $k = 'HKLM:\SYSTEM\CurrentControlSet\Services\nvlddmkm'; $st = (Get-ItemProperty $k -Name Start -ErrorAction SilentlyContinue).Start; "
    r"'START=' + $st; if ($st -eq 4) { Set-ItemProperty $k -Name Start -Value 3 -Type DWord -ErrorAction SilentlyContinue; "
    r"'SET=' + (Get-ItemProperty $k -Name Start -ErrorAction SilentlyContinue).Start }; "
    r"foreach ($x in $d) { Disable-PnpDevice -InstanceId $x.InstanceId -Confirm:$false -ErrorAction SilentlyContinue; Start-Sleep 3; "
    r"Enable-PnpDevice -InstanceId $x.InstanceId -Confirm:$false -ErrorAction SilentlyContinue }; Start-Sleep 8; "
    r"'AFTER=' + ((@(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'PCI\VEN_10DE*' -and $_.Class -eq 'Display' }) "
    r"| ForEach-Object { [int]$_.ConfigManagerErrorCode }) -join ',') }; exit 0"
)


def vh_parse(text):
    """Hàm thuần: đầu ra VH_PS → {"n": số card mã 32, "start": Start cũ của nvlddmkm, "set": Start sau khi đặt, "after": [mã lỗi từng card NVIDIA sau khi sửa],
       "ok": True khi mọi card về 0}."""
    out = {"n": 0}
    for raw in (text or "").splitlines():
        if "=" not in raw: continue
        k, v = raw.strip().split("=", 1)
        if k == "N" and v.strip().isdigit(): out["n"] = int(v)
        elif k in ("START", "SET") and v.strip().isdigit(): out[k.lower()] = int(v)
        elif k == "AFTER": out["after"] = [int(x) for x in v.split(",") if x.strip().lstrip("-").isdigit()][:6]
    if out["n"]: out["ok"] = bool(out.get("after")) and all(x == 0 for x in out["after"])
    return out


def vh_run(run=subprocess.run):
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    r = run([ps, "-NoProfile", "-NonInteractive", "-Command", VH_PS], capture_output=True, text=True, timeout=120,
            stdin=subprocess.DEVNULL, creationflags=0x08000000 if WIN else 0)
    return vh_parse(r.stdout or "")


def hl_scan(run=subprocess.run, srat=None):
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    r = run([ps, "-NoProfile", "-NonInteractive", "-Command", HL_PS], capture_output=True, text=True, timeout=60,
            stdin=subprocess.DEVNULL, creationflags=0x08000000 if WIN else 0)
    if srat is None:
        try: srat = srat_parse(srat_read())
        except Exception: srat = {}
    return hl_parse(r.stdout or "", srat=srat)


# ====================================================================================== 07.12d · 🛠 CHỈNH ỔN ĐỊNH VPS GPU
# Dữ liệu 🩺 07/12 (15 máy VPS GPU): card đồ hoạ treo rồi Windows reset driver (4101 / nvlddmkm) tới 32 lần / 3 ngày, sập màn xanh 0x116
# (VIDEO_TDR_FAILURE) / 0x1E khi khách treo nhiều tab game; lỗi phần cứng WHEA 0x124 / 0x122 (main X99 2 CPU + card qua PCIe). 2 chỉnh an toàn:
#   · TdrDelay 10 / TdrDdiDelay 20 (mặc định Windows 2 / 5 giây): card bận nhiều cửa sổ game cùng lúc không bị coi là "treo" → không reset driver
#     giữa chừng (reset hỏng = màn xanh 0x116). Có hiệu lực từ lần khởi động lại kế tiếp.
#   · tắt tiết kiệm điện khe PCIe (ASPM) của gói nguồn đang dùng: khe card đồ hoạ chuyển trạng thái điện liên tục là nguồn lỗi WHEA hay gặp trên main X99.
#     Có hiệu lực ngay.
# Chỉ máy PC / VPS GPU có card NVIDIA — không làm trên VPS ảo hoá, máy chủ cloud phone. Tắt: bản kê admin "pc_tune": false / cb.json "pc_tune": false.
TUNE_TDR = (("TdrDelay", 10), ("TdrDdiDelay", 20))
TUNE_GD_KEY = r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
# 07.12f · Windows Update trên máy đang cho thuê: 07/12 máy 113 / 100 (22H2) bị Windows Update tự nâng 19045.4291 → 6456 rồi TỰ KHỞI ĐỘNG LẠI
# (1074 TrustedInstaller.exe / RunDll32.EXE) giữa lúc khách treo tool = khách thấy "máy sập". Đặt chính sách (Win 10 Pro / 1511 / 22H2 đều nhận):
#   AUOptions 2 = chỉ BÁO có bản cập nhật (không tự tải / tự cài) · NoAutoRebootWithLoggedOnUsers 1 = có người đăng nhập thì không tự khởi động lại
#   · ExcludeWUDriversInQualityUpdate 1 = Windows Update không tự thay driver card đồ hoạ (giữ bản đúng của máy). Có hiệu lực ngay.
TUNE_AU_KEY = r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU"
TUNE_WU_KEY = r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
TUNE_WU = ((TUNE_AU_KEY, "AUOptions", 2), (TUNE_AU_KEY, "NoAutoRebootWithLoggedOnUsers", 1), (TUNE_WU_KEY, "ExcludeWUDriversInQualityUpdate", 1))


def tune_hex_idx(text):
    """Hàm thuần: đầu ra `powercfg /query … SUB_PCIEXPRESS ASPM` → (AC, DC) — 2 số 0x… cuối (dòng 'Current AC/DC Power Setting Index', mọi ngôn ngữ)."""
    hx = re.findall(r":\s*0x([0-9a-fA-F]{8})\s*$", text or "", re.M)
    if len(hx) < 2: return None, None
    return int(hx[-2], 16), int(hx[-1], 16)


def tune_apply(run=subprocess.run, reg=None, log=lambda m: None):
    """Đặt TDR + chính sách Windows Update + tắt ASPM khe PCIe (chỉ đổi khi khác) → {"tdr": [TdrDelay, TdrDdiDelay], "wu": [AUOptions, NoAutoReboot…,
       ExcludeWUDrivers…], "aspm": [AC, DC], "chg": [đã đổi gì]}. reg = (đọc(khoá, tên), ghi(khoá, tên, số)) cho bộ thử."""
    chg = []
    if reg is None:
        import winreg

        def rd(key, name):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k: return int(winreg.QueryValueEx(k, name)[0])
            except (OSError, ValueError, TypeError): return None

        def wr(key, name, val):
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
                winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(val))
    else: rd, wr = reg

    def put(key, name, want, at_least):
        cur = rd(key, name)
        if cur is None or (cur < want if at_least else cur != want):
            try: wr(key, name, want); chg.append("%s %s→%d" % (name, cur, want)); cur = rd(key, name)
            except OSError as e: log("[ổn định] không ghi được %s: %r" % (name, e))
        return cur
    tdr = [put(TUNE_GD_KEY, name, want, True) for name, want in TUNE_TDR]
    wu = [put(key, name, want, False) for key, name, want in TUNE_WU]
    pc = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "powercfg.exe")
    fl = 0x08000000 if WIN else 0
    q = lambda: run([pc, "/query", "SCHEME_CURRENT", "SUB_PCIEXPRESS", "ASPM"], capture_output=True, text=True, timeout=30, creationflags=fl)
    ac, dc = tune_hex_idx(q().stdout or "")
    if ac is not None and (ac != 0 or dc != 0):
        for sw in ("/setacvalueindex", "/setdcvalueindex"):
            run([pc, sw, "SCHEME_CURRENT", "SUB_PCIEXPRESS", "ASPM", "0"], capture_output=True, text=True, timeout=30, creationflags=fl)
        run([pc, "/setactive", "SCHEME_CURRENT"], capture_output=True, text=True, timeout=30, creationflags=fl)
        chg.append("ASPM %s/%s→0" % (ac, dc))
        ac, dc = tune_hex_idx(q().stdout or "")
    return {"tdr": tdr, "wu": wu, "aspm": [ac, dc], "chg": chg}


# 07.12h · 🧠 tự loại trang RAM lỗi (WHEA PFA — không ghi BadPages, để Windows tự cách ly trang lỗi & giữ qua khởi động lại)
RG_KEY = r"SYSTEM\CurrentControlSet\Control\WHEA\Policy"
RG_WANT = (("MemPersistOffline", 1), ("MemPfaThreshold", 4), ("MemPfaDisable", 0), ("DisableOffline", 0))


def ram_apply(reg=None, log=lambda m: None):
    """Đặt chính sách WHEA PFA tự loại trang RAM lỗi (MemPfaThreshold chỉ hạ khi chưa có hoặc > 4; các khoá còn lại đặt đúng khi khác)
       → {"pol": [MemPersistOffline, MemPfaThreshold], "chg": [đã đổi gì]}. reg = (rd(khoá, tên), wr(khoá, tên, số)) cho bộ thử."""
    chg = []
    if reg is None:
        import winreg

        def rd(key, name):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k: return int(winreg.QueryValueEx(k, name)[0])
            except (OSError, ValueError, TypeError): return None

        def wr(key, name, val):
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
                winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(val))
    else: rd, wr = reg

    vals = {}
    for name, want in RG_WANT:
        cur = rd(RG_KEY, name)
        if cur is None or (cur > want if name == "MemPfaThreshold" else cur != want):
            try: wr(RG_KEY, name, want); chg.append("%s %s→%d" % (name, cur, want)); cur = rd(RG_KEY, name)
            except OSError as e: log("[RAM] không ghi được %s: %r" % (name, e))
        vals[name] = cur
    return {"pol": [vals.get("MemPersistOffline"), vals.get("MemPfaThreshold")], "chg": chg}


def media_img_ok(rel, data):
    """Kiểm chữ ký đầu tệp ảnh (JPEG FF D8 FF / PNG 89 50 4E 47 0D 0A 1A 0A)."""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 8: return False
    if str(rel).endswith(".jpg"): return bytes(data[:3]) == b"\xff\xd8\xff"
    if str(rel).endswith(".png"): return bytes(data[:8]) == b"\x89PNG\r\n\x1a\n"
    return False


def wall_task_xml(base):
    """XML tác vụ một lần CloudBluePC Wall (chạy trong phiên người đang đăng nhập, LeastPrivilege, S-1-5-32-545)."""
    b = str(base).rstrip("\\")
    args = (
        '/c reg delete "HKCU\\Software\\CloudBluePC" /v Wallpaper /f & '
        'reg delete "HKCU\\Software\\CloudBluePC" /v Wallpaper2 /f & '
        '"%s\\py\\pythonw.exe" -I -B "%s\\os\\cb_provision.py" logon'
    ) % (b, b)
    return (
        '<?xml version="1.0" encoding="UTF-16"?>\r\n'
        '<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\r\n'
        '  <RegistrationInfo><Description>CloudBluePC Wall</Description></RegistrationInfo>\r\n'
        '  <Triggers />\r\n'
        '  <Principals>\r\n'
        '    <Principal id="Users">\r\n'
        '      <GroupId>S-1-5-32-545</GroupId>\r\n'
        '      <RunLevel>LeastPrivilege</RunLevel>\r\n'
        '    </Principal>\r\n'
        '  </Principals>\r\n'
        '  <Settings>\r\n'
        '    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>\r\n'
        '    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>\r\n'
        '    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>\r\n'
        '    <AllowHardTerminate>true</AllowHardTerminate>\r\n'
        '    <StartWhenAvailable>false</StartWhenAvailable>\r\n'
        '    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>\r\n'
        '    <AllowStartOnDemand>true</AllowStartOnDemand>\r\n'
        '    <Enabled>true</Enabled>\r\n'
        '    <Hidden>true</Hidden>\r\n'
        '    <ExecutionTimeLimit>PT5M</ExecutionTimeLimit>\r\n'
        '    <Priority>7</Priority>\r\n'
        '  </Settings>\r\n'
        '  <Actions Context="Users">\r\n'
        '    <Exec>\r\n'
        '      <Command>cmd.exe</Command>\r\n'
        '      <Arguments>%s</Arguments>\r\n'
        '    </Exec>\r\n'
        '  </Actions>\r\n'
        '</Task>\r\n'
    ) % C.xml_esc(args)


# ====================================================================================== agent
class Agent:
    def __init__(self, sysx, host, net, base=BASE, log=None):
        self.s, self.h, self.net, self.base = sysx, host, net, base.rstrip("\\")
        self._log = log or (lambda m: None)
        self.cfg = C.load_json(sysx, self.p("cb.json")) or {}
        self.sec_now = False                                        # 21.11h: công tắc quyền Admin vừa đổi → vòng chính chạy ngay pha system của cb_provision
        self.rec_admin_ok = None                                    # 21.11i: công tắc đã ghi / đã khớp trên phân vùng cứu hộ (mỗi lần agent chạy kiểm 1 lần)
        self.ident = C.load_json(sysx, self.p("identity.json")) or None
        if self.ident and not (self.ident.get("id") and self.ident.get("token")): self.ident = None
        self.poll_s, self.ticks, self.fail = 30, 0, 0
        self.pending_done = None            # kết quả lệnh chờ báo về web
        self.result_from_rec = False
        self.rebooting = False
        self.bad_update = None
        self.enroll_turn = 0
        self.name = (self.ident or {}).get("name") or ""
        self.rent = C.load_json(sysx, self.p("rent.json")) or {}    # hạn thuê máy chủ giao: {"until", "skew", "hi", "warned", "off"} — giữ cả khi mất mạng / khởi động lại
        if not isinstance(self.rent, dict): self.rent = {}
        self.events = []                    # việc lạ chờ báo về web (kèm trong p_info.ev)
        self.t_start = sysx.now()
        self.rent_synced = False            # từ lúc agent chạy đã hỏi được máy chủ về hạn thuê chưa
        self.rent_call = None               # lúc đã báo khách "máy sắp tắt" (lượt thuê tự thu hồi: "máy sắp khoá")
        self.lock_at = None                 # 21.11f: lúc ra lệnh khởi động lại để khoá máy (trong lần agent chạy này)
        self.lock_ok = False                # 21.11f: lần chạy này đã giữ "tắt tự đăng nhập" cho máy đang khoá chưa
        self.rent_boot_told = False         # từ lúc agent chạy (máy bật) đã nhắc khách "sắp hết hạn" lần nào chưa
        self.code = str((self.ident or {}).get("code") or "")       # SỐ MÁY (vị trí trong dàn) do admin đặt trên web / người cài gõ lúc cài xong
        self.code_shown = False             # lần chạy này đã ghi số máy ra màn hình nền chưa
        try: self.code_pending = bool(C.clean_code((C.load_json(sysx, self.p("seed.json")) or {}).get("code") or ""))     # người cài vừa gõ số máy → phải báo về web
        except Exception: self.code_pending = False
        self.rent_saved = 0
        self.clock_at = None                # lần gần nhất đã (thử) chỉnh đồng hồ theo máy chủ
        self.net_told = False               # đã hiện hộp "máy chưa có mạng" trong lần chạy này chưa
        self.drv = None                     # tình trạng driver gần nhất (cbcore.drv_brief) — gửi về web trong info.drv, ghi vào os\status.txt
        try: self.label = C.clean_label((C.load_json(sysx, self.p("seed.json")) or {}).get("label") or "")    # TÊN MÁY người cài gõ lúc cài xong → phải đưa lên web (ô "Tên hiển thị")
        except Exception: self.label = ""
        self.label_at = None                # lần gần nhất thử báo tên máy
        self.label_tries = 0
        self.remote_try = None              # lần gần nhất thử mở chương trình điều khiển từ xa
        self.remote_err = ""                # lỗi mở gần nhất (ghi nhật ký 1 lần / loại lỗi)
        self.chrome_checked = False         # 05.12a: mỗi lần agent chạy xét tự cài Chrome (chỉ VPS ảo hoá) tối đa 1 lần
        self.chrome_status = ""             # "" | "not_vm" | "present" | "done" | "give_up" | "busy" | "ok" | "fail" | "err"
        self.chrome_retry_at = None         # 07.12a: cài lỗi → lúc được thử lại (trong lần agent chạy này)
        self.chrome_ver = ""; self.chrome_err = ""; self.chrome_tries = 0
        self.winrar_checked = False         # 07.12i: mỗi lần agent chạy xét tự cài WinRAR (mọi máy Windows trừ máy chủ cloud phone) tối đa 1 lần
        self.winrar_status = ""             # "" | "skip" | "present" | "done" | "give_up" | "busy" | "ok" | "fail" | "err"
        self.winrar_retry_at = None         # 07.12i: cài lỗi → lúc được thử lại (trong lần agent chạy này)
        self.winrar_ver = ""; self.winrar_err = ""; self.winrar_tries = 0
        self.gamejava_checked = False       # 07.12j: mỗi lần agent chạy xét tự cài CloudBlue Game Java (chỉ VPS ảo hoá) tối đa 1 lần
        self.gamejava_status = ""           # "" | "not_vm" | "skip" | "present" | "done" | "give_up" | "busy" | "ok" | "fail" | "err"
        self.gamejava_retry_at = None       # 07.12j: cài lỗi → lúc được thử lại (trong lần agent chạy này)
        self.gamejava_ver = ""; self.gamejava_err = ""; self.gamejava_tries = 0
        self._inst_lock = threading.Lock()  # 11.12a: khoá dùng chung cho 3 luồng cài (Chrome / WinRAR / Game Java) — cài lần lượt
        self.cf_res = None                  # 07.12a: kết quả cân CPU gần nhất (info.cpu_fair) · cf_at: lúc có kết quả · cf_off: đã trả app về nhóm cũ (admin tắt)
        self.cf_at = 0.0; self.cf_off = False; self.cf_srv = None
        self.hl_res = None; self.hl_at = 0.0     # 07.12c · 🩺 kết quả đọc nhật ký sập (hl_scan) + lúc đọc
        self.tune_res = None                    # 07.12d · 🛠 kết quả chỉnh ổn định (TDR + ASPM)
        self.ram_res = None                     # 07.12h · 🧠 kết quả bật tự loại trang RAM lỗi (WHEA PFA)
        self.vh_res = None; self.vh_at = 0.0     # 07.12g · 🔧 lần tự sửa driver VGA gần nhất
        self.hl_gpu = None; self.hl_gt = 0.0; self.hl_tmax = []; self.hl_smi = None   # GPU lần đo gần nhất · [(lúc, °C cao nhất)] 1 giờ · đường dẫn nvidia-smi
        self.media_sig = None               # 23.12a (#15): bản kê media đã đồng bộ gần nhất
        self.media_retry_at = None          # 23.12a: tải media lỗi → hẹn thử lại sau 2 giờ
        self.wall_try_at = None             # 23.12a: lần thử áp nền gần nhất (cách nhau ≥ 60 giây)

    def p(self, rel): return self.base + "\\" + rel
    def log(self, m): self._log(m)

    # ------------------------------------------------------------------ thông tin máy
    def sys_disk(self):
        try:
            v = cbrec.system_volume(self.s)
            return next((d for d in self.s.disks() if v and d.index == v.disk), None)
        except Exception:
            return None

    def calc_hw(self):
        d = self.sys_disk()
        return hw_id(self.h.smbios(), d.serial if d else "", d.model if d else "")

    def info(self):
        ver = self.h.os_ver()
        cpu, cores = self.h.cpu()
        i = {"host": self.h.hostname(), "os": C.os_id(ver), "os_ver": ver, "os_name": self.h.os_name(), "agent": AGENT_VER, "cpu": cpu, "cores": cores,
             "ram_gb": self.h.ram_gb(), "gpus": self.h.gpus()[:6], "lan_ip": self.h.lan_ip(), "uptime": self.h.uptime()}
        try:
            i["fw"] = self.s.firmware()
            i["disks"] = [{"model": (d.model or "")[:40], "gb": round(d.size / 1e9), "bus": d.bus_name, "ssd": d.ssd} for d in self.s.disks()
                          if not d.removable and d.bus not in BUS_EXTERNAL][:8]
            i["rec"] = cbrec.status(self.s)
        except Exception as e:
            i["err"] = str(e)[:120]
        smb = self.h.smbios()
        i["board"] = (smb.get("board") or (smb.get("vendor", "") + " " + smb.get("product", "")).strip())[:60]
        try:                                                        # driver: thiết bị nào chưa có driver, card mạng / VGA đã nhận chưa → web hiện nhãn "thiếu driver"
            d = self.h.drivers()
            if d is not None: self.drv = i["drv"] = C.drv_brief(d)
        except Exception: pass
        try:                                                        # tình trạng bảo mật trên máy (cb_provision đặt mốc): khách là tài khoản thường? đã khoá quyền?
            i["sec"] = {"std": not self.cfg.get("user_admin"), "hard": bool(self.s.exists(self.p("logs\\harden.done"))),
                        "lock": bool(self.s.exists(self.p("logs\\lock.done")))}
        except Exception: pass
        try:                                                        # điều khiển từ xa: bản + tình trạng do pcremote ghi (web hiện cho admin khi máy "chưa nối")
            r = self.remote_info()
            if r: i["rmt"] = r
        except Exception: pass
        try:                                                        # 22.11c · giả lập Android chạy được không (cb_provision ghi logs\emu.json)
            e = self.emu_info()
            if e: i["emu"] = e
        except Exception: pass
        try:                                                        # 07.12a · VPS ảo hoá: Google Chrome đã có / đang cài / lỗi gì → web admin
            c = self.chrome_info()
            if c: i["chrome"] = c
        except Exception: pass
        try:                                                        # 07.12i · WinRAR đã có / đang cài / lỗi gì → web admin
            w = self.winrar_info()
            if w: i["winrar"] = w
        except Exception: pass
        try:                                                        # 07.12j · VPS ảo hoá: CloudBlue Game Java đã có / đang cài / lỗi gì → web admin
            g = self.gamejava_info()
            if g: i["gamejava"] = g
        except Exception: pass
        try:                                                        # 07.12a · ⚖️ cân CPU giữa 2 CPU (máy 2 CPU)
            f = self.cf_info()
            if f: i["cpu_fair"] = f
        except Exception: pass
        try:                                                        # 07.12c · 🩺 sức khoẻ máy: vì sao sập, GPU nóng, RAM, WHEA
            h = self.hl_info()
            if h: i["health"] = h
        except Exception: pass
        try:                                                        # 23.12a (#15) · ảnh nền thương hiệu (máy mới)
            wl = self.wall_info()
            if wl: i["wall"] = wl
        except Exception: pass
        return i

    # ------------------------------------------------------------------ 07.12c · 🩺 sức khoẻ máy
    def hl_gpu_tick(self, now=None, sample=None):
        """Đo GPU 1 lần (nvidia-smi) — giữ nhiệt cao nhất 1 giờ. Không có card NVIDIA / lỗi → bỏ qua."""
        t = time.time() if now is None else now
        if sample is None:
            if self.hl_smi is None: self.hl_smi = hl_smi_path()
            sample = hl_gpu_sample(self.hl_smi)
        if not sample: return None
        self.hl_gpu, self.hl_gt = sample, t
        temps = [r[0] for r in sample if r and r[0] is not None]
        if temps: self.hl_tmax.append((t, max(temps)))
        self.hl_tmax = [x for x in self.hl_tmax if t - x[0] <= HL_TMAX_S][-120:]
        return sample

    def hl_scan_tick(self, now=None, res=None):
        t = time.time() if now is None else now
        r = res if res is not None else hl_scan()
        if isinstance(r, dict): self.hl_res, self.hl_at = r, t
        return self.hl_res

    def hl_info(self, now=None):
        """info.health: {"c": kết quả hl_parse (≤ 1 giờ), "g": [[°C, %, W, W giới hạn], …] (≤ 5 phút), "tmax": °C cao nhất 1 giờ}."""
        t = time.time() if now is None else now
        out = {}
        if self.hl_res and t - self.hl_at <= 3600: out["c"] = self.hl_res
        if self.hl_gpu and t - self.hl_gt <= 300: out["g"] = self.hl_gpu
        tm = [x[1] for x in self.hl_tmax if t - x[0] <= HL_TMAX_S]
        if tm: out["tmax"] = max(tm)
        if getattr(self, "tune_res", None): out["tune"] = self.tune_res
        if getattr(self, "ram_res", None): out["ram"] = self.ram_res
        if getattr(self, "vh_res", None) and t - float(getattr(self, "vh_at", 0) or 0) <= 86400: out["vh"] = self.vh_res
        return out or None

    # ------------------------------------------------------------------ 07.12d · 🛠 chỉnh ổn định VPS GPU
    def tune_want(self, srv_paths=CF_SRV):
        """'' = chỉnh · lý do không chỉnh: off (cb.json / bản kê admin "pc_tune": false) · vm (VPS ảo hoá) · srv (máy chủ cloud phone) · nonv (không có card NVIDIA)."""
        if self.cfg.get("pc_tune") is False: return "off"
        m = getattr(self, "last_manifest", None)
        if isinstance(m, dict) and m.get("pc_tune") is False: return "off"
        if is_vps_vm([p for p in (self.p("vm\\maymau.ps1"), self.p("vm\\maymau.done")) if self.s.exists(p)]): return "vm"
        if any(os.path.exists(x) for x in srv_paths): return "srv"
        vga = (self.hl_res or {}).get("vga") or []
        if not (self.hl_smi or any(str(r[2]).upper().startswith("10DE:") for r in vga if isinstance(r, list) and len(r) > 2)): return "nonv"
        return ""

    def vh_tick(self, run=None, now=None, srv_paths=CF_SRV):
        """07.12g · 🔧 card NVIDIA báo mã 32 (theo lần đọc 🩺 mới nhất) → tự sửa (≤ 1 lần / VH_EVERY_S). Trả kết quả hoặc None (không cần / chưa tới lượt)."""
        t = time.time() if now is None else now
        vga = (self.hl_res or {}).get("vga") or []
        bad = [r for r in vga if isinstance(r, list) and len(r) > 3 and str(r[2]).upper().startswith("10DE:") and r[3] == 32]
        if not bad or t - float(self.vh_at or 0) < VH_EVERY_S: return None
        if self.tune_want(srv_paths) in ("off", "vm", "srv"): return None
        self.vh_at = t
        r = (run or vh_run)()
        r["t"] = int(t)
        self.vh_res = r
        self.log("[driver VGA] card NVIDIA mã 32 (dịch vụ driver bị tắt) → %s" % (
            "ĐÃ SỬA, card chạy lại driver" if r.get("ok") else "đã thử sửa (Start %s→%s), card vẫn lỗi %s — cần khởi động lại máy" % (r.get("start"), r.get("set"), r.get("after"))))
        return r

    def tune_tick(self, apply=None, boot=None, srv_paths=CF_SRV):
        """1 lần / lần agent chạy (sau lần đọc 🩺 đầu). Vừa đổi TDR → ghi logs\tune.json lúc đổi; máy chưa khởi động lại từ lúc đó → rb = 1 (chờ khởi động lại)."""
        why = self.tune_want(srv_paths)
        if why: self.tune_res = {"skip": why}; return self.tune_res
        r = (apply or tune_apply)(log=self.log)
        path = self.p("logs\\tune.json")
        st = C.load_json(self.s, path); st = st if isinstance(st, dict) else {}
        if any(c.startswith("Tdr") for c in r.get("chg") or []):
            st["tdr_t"] = int(self.s.now()); C.save_json(self.s, path, st)
        b = boot if boot is not None else (self.hl_res or {}).get("boot")
        out = {"tdr": r.get("tdr"), "aspm": r.get("aspm")}
        if r.get("wu") is not None: out["wu"] = r.get("wu")
        if st.get("tdr_t") and (not b or int(b) < int(st["tdr_t"])): out["rb"] = 1
        if r.get("chg"): self.log("[ổn định VPS GPU] đã chỉnh: " + ", ".join(r["chg"]) + (" — TDR có hiệu lực sau lần khởi động lại kế tiếp" if out.get("rb") else ""))
        self.tune_res = out
        return out

    def ram_tick(self, apply=None, boot=None, srv_paths=CF_SRV):
        """07.12h · 🧠 khi có lỗi RAM thật → bật chính sách PFA tự loại trang RAM lỗi (1 lần / lần agent chạy). Ghi logs\\ram.json lúc đổi; boot < t → rb = 1."""
        hl = self.hl_res if isinstance(self.hl_res, dict) else {}
        mem = hl.get("mem") if isinstance(hl.get("mem"), dict) else {}
        wh = hl.get("wh") if isinstance(hl.get("wh"), dict) else {}
        has_err = (int(mem.get("n") or 0) > 0) or any(isinstance(r, list) and len(r) > 2 and "memory" in str(r[2]).lower() for r in (wh.get("top") or []))
        if not has_err: return None
        why = self.tune_want(srv_paths)
        if why in ("off", "vm", "srv"): self.ram_res = {"skip": why}; return self.ram_res
        r = (apply or ram_apply)(log=self.log)
        path = self.p("logs\\ram.json")
        st = C.load_json(self.s, path); st = st if isinstance(st, dict) else {}
        if r.get("chg"):
            st["t"] = int(self.s.now()); C.save_json(self.s, path, st)
        b = boot if boot is not None else hl.get("boot")
        out = {"pol": r.get("pol")}
        if st.get("t") and (not b or int(b) < int(st["t"])): out["rb"] = 1
        if r.get("chg"): self.log("[RAM] đã bật tự loại trang RAM lỗi: " + ", ".join(r["chg"]) + (" — có hiệu lực sau lần khởi động lại kế tiếp" if out.get("rb") else ""))
        self.ram_res = out
        return out

    def chrome_info(self):
        """07.12a · {"s": tình trạng, "v": bản, "n": số lần đã thử, "e": lỗi gần nhất} — chỉ VPS ảo hoá (máy khác / chưa xét → None)."""
        st = self.chrome_status
        if not st or st == "not_vm": return None
        out = {"s": st}
        if self.chrome_ver: out["v"] = re.sub(r"[^0-9.]", "", self.chrome_ver)[:24]
        if self.chrome_tries: out["n"] = int(self.chrome_tries)
        if self.chrome_err and st in ("fail", "err", "give_up"): out["e"] = re.sub(r"[^ -~]", "?", self.chrome_err)[:120]
        return out

    def winrar_info(self):
        """07.12i · {"s": tình trạng, "v": bản, "n": số lần đã thử, "e": lỗi gần nhất} — mọi máy Windows (bỏ qua / chưa xét → None)."""
        st = self.winrar_status
        if not st or st == "skip": return None
        out = {"s": st}
        if self.winrar_ver: out["v"] = re.sub(r"[^0-9.]", "", self.winrar_ver)[:24]
        if self.winrar_tries: out["n"] = int(self.winrar_tries)
        if self.winrar_err and st in ("fail", "err", "give_up"): out["e"] = re.sub(r"[^ -~]", "?", self.winrar_err)[:120]
        return out

    def gamejava_info(self):
        """07.12j · {"s": tình trạng, "v": bản, "n": số lần đã thử, "e": lỗi gần nhất} — chỉ VPS ảo hoá (máy khác / bỏ qua / chưa xét → None)."""
        st = self.gamejava_status
        if not st or st in ("not_vm", "skip"): return None
        out = {"s": st}
        if self.gamejava_ver: out["v"] = re.sub(r"[^0-9.]", "", self.gamejava_ver)[:24]
        if self.gamejava_tries: out["n"] = int(self.gamejava_tries)
        if self.gamejava_err and st in ("fail", "err", "give_up"): out["e"] = re.sub(r"[^ -~]", "?", self.gamejava_err)[:120]
        return out

    # ------------------------------------------------------------------ 07.12a · ⚖️ cân CPU giữa 2 CPU
    def cf_want(self):
        """Bật trừ khi cb.json "cpu_fair": false hoặc bản kê admin công bố có "cpu_fair": false (nút ⚖️ Cân CPU máy PC trên web)."""
        if self.cfg.get("cpu_fair") is False: return False
        m = getattr(self, "last_manifest", None)
        return not (isinstance(m, dict) and m.get("cpu_fair") is False)

    def cf_tick(self, w, srv_paths=CF_SRV):
        """1 lượt cân CPU (luồng nền ~1 phút / lần). Máy chủ cloud phone → không làm (cloudphoned tự cân). Trả info.cpu_fair hoặc None."""
        if self.cf_srv is None: self.cf_srv = any(os.path.exists(x) for x in srv_paths)
        if self.cf_srv: self.cf_res = None; return None
        on = self.cf_want()
        if not on and self.cf_off: return self.cf_res                 # đã trả app về nhóm cũ — chờ admin bật lại
        res, acts = cf_round(w, self.p("logs\\cpufair.json"), on=on)
        for a in acts: self.log("[cân CPU] " + a)
        self.cf_off = not on
        self.cf_res = res; self.cf_at = time.time()
        return res

    def cf_info(self):
        r = self.cf_res
        if not r: return None
        if r.get("off"): return r
        return r if time.time() - self.cf_at <= CF_FRESH_S else None

    def emu_info(self):
        """22.11c · Tình trạng ảo hoá cho giả lập Android (cb_provision.emu() ghi logs\\emu.json) → bản gọn gửi web; chưa có → None.
           vt: VT-x / AMD-V bật trong BIOS (None = đang có hypervisor, Windows giấu) · hv: Windows đang chạy hypervisor · vm: máy ảo · ok: chạy được giả lập
           · rb: đã dọn, chờ khởi động lại · why: lý do không chạy được (chữ không dấu)."""
        path = self.p("logs\\emu.json")
        if not self.s.exists(path): return None
        j = json.loads(self.s.read_text(path) or "{}")
        if not isinstance(j, dict): return None
        b = lambda v: v if isinstance(v, bool) else None
        return {"vt": b(j.get("vt")), "hv": bool(j.get("hv")), "vm": bool(j.get("vm")), "ok": bool(j.get("ready")), "rb": bool(j.get("reboot")),
                "why": re.sub(r"[^ -~]", "?", str(j.get("why") or ""))[:120], "cpu": re.sub(r"[^ -~]", "?", str(j.get("cpu") or ""))[:60]}

    # ------------------------------------------------------------------ điều khiển từ xa (đợt 2)
    def remote_info(self):
        """Tình trạng pcremote ghi ở logs\\remote.state ("<lúc ghi> <bản> <tình trạng>") → {"v", "s", "age"}; chưa có → None."""
        if self.cfg.get("remote") is False: return {"v": "", "s": "tat tren may nay (cb.json remote = false)", "age": 0}
        path = self.p("logs\\remote.state")
        if not self.s.exists(path): return None
        q = self.s.read_text(path).strip().split(" ", 2)
        if len(q) < 3 or not q[0].isdigit(): return None
        return {"v": re.sub(r"[^0-9A-Za-z._-]", "", q[1])[:16], "s": re.sub(r"[^ -~]", "?", q[2])[:120], "age": max(0, int(self.s.now() - int(q[0])))}

    def remote_keep(self):
        """Giữ pcremote.py chạy trong phiên màn hình: chưa chạy (vừa bật máy / người dùng đăng xuất rồi đăng nhập / nó tự thoát để lên bản mới) → mở lại.
           Trả "run" · "start" · "wait" · "err" · None (không áp dụng). Không bao giờ ném lỗi."""
        try:
            if self.cfg.get("remote") is False or not self.ident: return None
            script = self.p("agent\\pcremote.py")
            if not self.s.exists(script): return None
            if self.h.remote_running(): self.remote_err = ""; return "run"
            now = self.s.now()
            if self.remote_try is not None and now - self.remote_try < REMOTE_RETRY_S: return "wait"
            self.remote_try = now
            pid, sid = self.h.remote_start(script)
            self.log("đã mở chương trình điều khiển từ xa trong phiên màn hình %s (pid %s)" % (sid, pid))
            return "start"
        except Exception as e:
            if str(e) != self.remote_err:
                self.remote_err = str(e); self.log("chưa mở được chương trình điều khiển từ xa: %s" % e)
            return "err"

    def write_status(self):
        """Ghi os\\status.txt — tình trạng agent KHÔNG có bí mật, tài khoản thường đọc được (thư mục os cho đọc) để chủ shop xem tại máy
           khi máy không hiện trên web mà trên máy không còn tài khoản quản trị. Chỉ ghi khi tình trạng đổi."""
        rent = self.rent_line()
        try: lan = self.h.lan_ip() or ""
        except Exception: lan = ""
        drv = self.drv_lines()
        st = (bool(self.ident), self.fail == 0, self.name, (self.net.last_err if (self.net is not None and self.fail) else "") or "", rent, lan, self.code, drv)
        if st == getattr(self, "_last_status", None): return
        self._last_status = st
        lines = ["CloudBlue PC - tinh trang (ghi luc %s)" % time.strftime("%Y-%m-%d %H:%M:%S"),
                 "Phan mem agent: %s" % AGENT_VER,
                 "Mang LAN: %s" % (("co - dia chi IP %s" % lan) if lan else "KHONG CO dia chi IP - kiem tra day mang / driver card mang"),
                 "Card mang: %s" % drv[0], "Driver: %s" % drv[1],
                 "So may: %s" % (C.clean_code(self.code) or "chua dat (dat tren web: Bang quan tri > May PC > Sua)"),
                 "Dang ky voi he thong: %s" % (("ROI - ten tren web: %s" % (self.name or "?")) if st[0] else "CHUA (dang thu dang ky)"),
                 "Ket noi may chu: %s" % ("duoc" if st[1] else ("CHUA DUOC - %s" % st[3][:200])),
                 "Han thue: %s" % rent,
                 "May khong hien tren web: kiem tra day mang / driver card mang; van khong duoc thi cai lai bang USB CloudBlue."]
        try: self.s.write_text(self.p("os\\status.txt"), "\r\n".join(lines) + "\r\n")
        except Exception: pass

    def drv_lines(self):
        """2 dòng (chữ không dấu) về driver cho os\\status.txt: (card mạng, các thiết bị còn thiếu driver)."""
        d = self.drv
        if not isinstance(d, dict): return ("chua kiem duoc", "chua kiem duoc")
        net = {"ok": "da nhan driver", "miss": "CHUA CO DRIVER - can goi driver dung loai card (xem dong Driver)",
               "none": "KHONG THAY card mang nao da nhan driver"}.get(d.get("net"), "?")
        names = [str(x)[:80] for x in (d.get("names") or [])][:6]
        n = int(d.get("miss") or 0)
        txt = "du - moi thiet bi da co driver" if not n else "THIEU %d thiet bi: %s%s" % (n, "; ".join(names), " ..." if n > len(names) else "")
        if d.get("vga") == "basic": txt += " | VGA dang chay driver co ban cua Windows (chua co driver cua hang)"
        return (net, txt)

    # ------------------------------------------------------------------ tên máy người cài gõ lúc cài xong → tên hiển thị trên web
    def label_drop(self):
        self.label = ""
        try:
            seed = C.load_json(self.s, self.p("seed.json")) or {}
            if "label" in seed: C.save_json(self.s, self.p("seed.json"), {k: v for k, v in seed.items() if k != "label"})
        except Exception: pass

    def label_sync(self):
        """Người cài gõ TÊN MÁY ở bộ cài (seed.json "label") → sau khi máy đăng ký xong, báo tên đó lên web bằng hàm pc_label (máy chủ chỉ nhận trong 24 giờ đầu sau khi đăng ký).
           Web đã đúng tên / máy chủ đã trả lời dứt khoát → xoá khỏi seed.json. Chưa gọi được (mất mạng, cơ sở dữ liệu chưa có phần này) → thử lại: 10 phút/lần, sau 12 lần thì 1 giờ/lần."""
        if not self.label or not self.ident: return
        if self.label == self.name:
            self.log("tên máy trên web đã đúng tên gõ lúc cài: '%s'" % self.name); self.label_drop(); return
        now = self.s.now()
        if self.label_at is not None and 0 <= now - self.label_at < (600 if self.label_tries <= 12 else 3600): return
        self.label_at = now; self.label_tries += 1
        r = self.net.rpc("pc_label", {"p_id": self.ident["id"], "p_token": self.ident["token"], "p_name": self.label})
        if not isinstance(r, dict):
            if self.label_tries in (1, 13):
                old_db = str(self.net.last_err or "").startswith("HTTP 404")
                self.log("chưa báo được tên máy '%s' lên web (%s) — sẽ thử lại" % (self.label, "cơ sở dữ liệu chưa có phần này: chạy file SQL mới nhất" if old_db else self.net.last_err))
            return
        if r.get("ok"):
            nm = str(r.get("name") or self.label)[:40]
            self.log("đã báo tên máy lên web: '%s'" % nm)
            self.label_drop()
            if nm != self.name:
                self.name = nm
                try:
                    self.ident = dict(self.ident, name=nm)
                    C.save_json(self.s, self.p("identity.json"), self.ident); cbrec.save_identity(self.s, self.ident)
                except Exception: pass
            return
        err = str(r.get("err") or "")
        if err in ("LATE", "BAD_NAME"):
            self.log("web không nhận tên máy '%s' gõ lúc cài (%s) — đặt tên trên trang quản trị › Máy PC" % (self.label, "quá 24 giờ sau khi đăng ký" if err == "LATE" else "tên không hợp lệ"))
            self.label_drop()
        elif self.label_tries in (1, 13):
            self.log("chưa báo được tên máy '%s' lên web (%s) — sẽ thử lại" % (self.label, err or "?"))

    # ------------------------------------------------------------------ số máy (vị trí máy trong dàn — khách báo lỗi theo số này)
    def code_sync(self, r, sent):
        """Sau mỗi lần hỏi được máy chủ: máy chủ đã nhận số máy vừa gửi → xoá khỏi seed.json; số máy trên web (admin sửa / vừa nhận) khác số đang ghi → ghi lại ra màn hình."""
        if sent:
            seed = C.load_json(self.s, self.p("seed.json")) or {}
            if "code" in seed:
                C.save_json(self.s, self.p("seed.json"), {k: v for k, v in seed.items() if k != "code"})
                self.log("đã báo số máy '%s' về web" % sent)
            self.code_pending = False
        c = r.get("code")
        if not isinstance(c, str): return                           # máy chủ bản cũ không gửi số máy → để nguyên
        c = c.strip()[:40]
        if c != self.code or not self.code_shown:
            if c != self.code:
                self.code = c
                self.ident = dict(self.ident or {}, code=c); C.save_json(self.s, self.p("identity.json"), self.ident)
                self.log("số máy: %s" % (c or "(chưa đặt)"))
            self.code_shown = bool(self.h.show_code(C.clean_code(c)))    # tên file trên màn hình nền chỉ dùng chữ / số an toàn

    def tag(self):
        """'CloudBlue PC' kèm số máy cho các hộp báo trên màn hình: 'CloudBlue PC [may so 14-85]'."""
        c = C.clean_code(self.code)
        return "CloudBlue PC [may so %s]" % c if c else "CloudBlue PC"

    # ------------------------------------------------------------------ hạn thuê + việc lạ
    def event(self, k, **kw):
        """Ghi 1 việc lạ để báo về web ở lần gọi máy chủ kế (mỗi loại 1 mục đang chờ, tối đa 8 mục)."""
        if len(self.events) < 8 and not any(e.get("k") == k for e in self.events): self.events.append(dict(kw, k=k))

    def rent_save(self):
        try:
            C.save_json(self.s, self.p("rent.json"), self.rent); self.rent_saved = self.s.now()
        except Exception: pass

    def rent_est(self):
        """Giờ MÁY CHỦ ước tính (giây) = giờ máy + độ lệch đo ở lần hỏi máy chủ gần nhất.
           Lúc mất mạng mà đồng hồ máy bị chỉnh LÙI → nối tiếp từ mốc lớn nhất đã thấy (không lách được hạn thuê) + báo việc lạ."""
        r = self.rent
        est = self.s.now() + (r.get("skew") or 0)
        hi = r.get("hi") or 0
        if est < hi - 300:
            self.event("clock", d=int(est - hi))
            self.log("đồng hồ máy bị chỉnh lùi %d giây → hạn thuê vẫn tính theo mốc cũ" % (hi - est))
            r["skew"] = (r.get("skew") or 0) + (hi - est); est = hi
            self.rent_save()
        elif est > hi:
            r["hi"] = est
        return est

    def clock_fix(self, r):
        """Đồng hồ máy lệch giờ máy chủ quá CLOCK_FIX_S giây → đặt lại theo máy chủ (bản Windows tuỳ biến hay lệch đúng 1 giờ sau khi cài, pin CMOS yếu…).
           Mỗi 10 phút thử tối đa 1 lần. Các mốc thời gian agent đang giữ được dời theo để không tính nhầm."""
        if self.cfg.get("clock_fix") is False: return False
        try: now_srv = int(r.get("now") or 0)
        except (TypeError, ValueError): return False
        if now_srv < 1_600_000_000: return False
        before = self.s.now()
        d = now_srv - before
        if abs(d) <= CLOCK_FIX_S: return False
        if self.clock_at is not None and abs(before - self.clock_at) < 600: return False
        ok = False
        try: ok = bool(self.h.set_clock(now_srv))
        except Exception: ok = False
        moved = self.s.now() - before
        self.clock_at = self.s.now()
        if not ok:
            self.log("đồng hồ máy lệch %+d giây so với máy chủ nhưng KHÔNG chỉnh được" % d); return False
        self.log("đồng hồ máy lệch %+d giây so với máy chủ → đã chỉnh lại theo máy chủ" % d)
        self.t_start += moved
        if self.rent_call is not None: self.rent_call += moved
        if self.rent_saved: self.rent_saved += moved
        if self.rent.get("skew") is not None:                        # độ lệch đã đo trước đó không còn đúng nữa
            self.rent["skew"] = now_srv - self.s.now(); self.rent["hi"] = max(now_srv, 0)
        return True

    def rent_stop_off(self, why):
        """Đang đếm ngược tắt máy mà hạn thuê đổi (được gia hạn / bỏ hạn) → huỷ lệnh tắt."""
        if self.rent_call is None: return
        self.rent_call = None
        self.log("huỷ lệnh tắt máy: %s" % why)
        try: self.h.abort_shutdown()
        except Exception: pass

    def rent_sync(self, r):
        """Sau mỗi lần hỏi được máy chủ: nhận hạn thuê + chỉnh độ lệch đồng hồ (máy chủ là chuẩn)."""
        if not isinstance(r.get("rent"), dict): return                # máy chủ chưa có phần hạn thuê (chưa chạy SQL v42) → không làm gì
        u = r["rent"].get("until")
        u = int(u) if isinstance(u, (int, float)) and not isinstance(u, bool) and u > 0 else None
        try: now_srv = int(r.get("now") or 0)
        except (TypeError, ValueError): now_srv = 0
        if now_srv > 1_600_000_000:
            self.rent["skew"] = now_srv - self.s.now(); self.rent["hi"] = now_srv
        self.rent_synced = True
        ch = False
        for key, name, hi in (("warn_min", "warn_s", 10080), ("every_min", "every_s", 1440)):     # khoảng nhắc + nhịp nhắc do admin đặt trên web (phút)
            v = r["rent"].get(key)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= hi and int(v) * 60 != self.rent.get(name):
                self.rent[name] = int(v) * 60; ch = True
        lk = r["rent"].get("lock") is True                         # 21.11f (SQL v44): lượt thuê tự thu hồi → hết hạn thì KHOÁ máy thay vì tắt
        g = r["rent"].get("grace_min")
        g = int(g) * 60 if isinstance(g, (int, float)) and not isinstance(g, bool) and 0 <= g <= 1440 else 0
        if lk != bool(self.rent.get("lock_mode")) or g != int(self.rent.get("grace_s") or 0):
            self.rent["lock_mode"] = lk; self.rent["grace_s"] = g; ch = True
        if u != self.rent.get("until"):
            self.rent_stop_off("hạn thuê vừa đổi")
            self.rent["until"] = u; self.rent["warned"] = []; self.rent.pop("off", None); self.rent.pop("told", None)
            self.log("hạn thuê: %s" % ("không đặt hạn" if u is None else "còn %s" % span_txt(u - self.rent_est())))
            self.rent_save()
        elif ch or (u and self.s.now() - self.rent_saved >= RENT_SAVE_S):
            self.rent_save()
        if self.rent.get("locked"):                                   # máy đang khoá vì hết hạn
            if u is not None and u - self.rent_est() > 60: self.rent_unlock("được gia hạn")
            elif u is None and not r["rent"].get("hold"): self.rent_unlock("máy chủ bỏ hạn thuê")
            # bỏ hạn + hold: máy vừa bị thu hồi, chờ máy chủ ra lệnh cài sạch → giữ khoá

    def rent_plan(self):
        """(khoảng nhắc, nhịp nhắc lại, các mốc) tính bằng giây cho hạn thuê hiện tại."""
        w, e = self.rent.get("warn_s"), self.rent.get("every_s")
        w = RENT_WARN_S if not isinstance(w, int) else w
        e = RENT_EVERY_S if not isinstance(e, int) else e
        win = w if w > 0 else RENT_MIN_S
        return win, e, sorted({m for m in RENT_MARKS if m < win} | {win}, reverse=True)

    def rent_line(self):
        u = self.rent.get("until")
        if not u: return "khong dat han"
        left = u - (self.s.now() + (self.rent.get("skew") or 0))
        if left <= 0:
            if self.rent.get("locked"): return "DA HET HAN - may da KHOA. Gia han de mo lai."
            return "DA HET HAN - may tu tat. Lien he shop de gia han."
        if left < 60: return "con duoi 1 phut"
        return "con %s" % span_txt(left // 60 * 60 if left < 3600 else left // 3600 * 3600)      # làm tròn (phút / giờ) để không ghi lại file liên tục

    def rent_check(self):
        """Soát hạn thuê (chạy cả khi mất mạng). Trả số giây tối đa được nghỉ trước lần soát sau, hoặc None nếu máy không đặt hạn."""
        u = self.rent.get("until")
        if not u: return None
        est = self.rent_est()
        left = u - est
        if left > 0:
            if left > 5: self.rent_stop_off("còn hạn thuê")            # dư vài giây do đo lại đồng hồ thì không huỷ lệnh tắt đang đếm
            win, every, marks = self.rent_plan()
            if left > win:                                             # chưa tới khoảng nhắc
                if self.s.now() - self.rent_saved >= RENT_SAVE_S: self.rent_save()
                return max(2, min(left - win, 300))
            # ĐANG TRONG KHOẢNG NHẮC (mặc định 2 ngày cuối): nhắc khi vừa vào khoảng / tới 1 mốc của giờ cuối, nhắc LẠI theo nhịp, và mỗi lần bật máy
            if self.s.now() - self.rent_saved >= RENT_SAVE_S: self.rent_save()
            if not (self.rent_synced or self.s.now() - self.t_start >= RENT_BOOT_TELL or left <= 2 * RENT_BOOT_TELL):
                return 5                                               # máy vừa bật: chờ hỏi máy chủ đã (có thể chủ shop vừa gia hạn lúc máy đang tắt)
            done, told = self.rent.get("warned") or [], self.rent.get("told")
            told = told if isinstance(told, (int, float)) and told <= est else None      # mốc "đã nhắc" nằm ở tương lai (đồng hồ bị chỉnh) → coi như chưa nhắc
            due = (any(left <= w and w not in done for w in marks)     # máy vừa bật khi còn 5 phút thì chỉ nhắc 1 lần "con 5 phut"
                   or (every > 0 and (told is None or est - told >= every))
                   or not self.rent_boot_told)
            self.rent_boot_told = True
            nxt = [left - w for w in marks if w < left] + [left]       # tới mốc kế / lúc hết hạn
            if due:
                self.rent["warned"] = [w for w in marks if left <= w]
                self.rent["told"] = int(est); self.rent_save()
                if every > 0: nxt.append(every)
                self.log("nhắc khách: hạn thuê còn %s" % span_txt(left))
                try: when = time.strftime("%H:%M ngay %d/%m", time.localtime(self.rent["until"]))
                except Exception: when = ""
                g = int(self.rent.get("grace_s") or 0)
                tail = ("Het han may se KHOA%s, qua han may bi thu hoi va xoa sach. Gia han ngay trong app / web CloudBlue."
                        % (" (gia han trong %d phut sau do van giu duoc may)" % (g // 60) if g >= 60 else "")) if self.rent.get("lock_mode") \
                    else "Het han may se TU TAT. Lien he shop de gia han."
                self.h.notify("%s: may nay con %s nua la HET HAN THUE%s. %s"
                              % (self.tag(), span_txt(left), " (het han luc %s)" % when if when else "", tail), max(45, min(min(nxt) - 3, RENT_POP_MAX)))
            elif every > 0 and told is not None:
                nxt.append(max(1, told + every - est))
            return max(2, min(min(nxt), 300))
        if self.rent.get("lock_mode") or self.rent.get("locked") == u:
            return self.rent_lock_step(u)                              # 21.11f: lượt thuê tự thu hồi → KHOÁ máy (không tắt)
        if not self.rent_synced and self.s.now() - self.t_start < RENT_BOOT_GRACE:
            return 10                                                  # vừa bật máy: chờ hỏi máy chủ đã (có thể chủ shop vừa gia hạn lúc máy đang tắt)
        if self.rent_call is None:
            self.rent_call = self.s.now()
            self.event("rent_boot" if self.rent.get("off") else "rent_off")
            self.log("HẾT HẠN THUÊ → báo khách, %d giây nữa tắt máy" % RENT_LAST_CALL)
            self.h.notify("%s: may nay da HET HAN THUE. May se TU TAT sau %d giay. Lien he shop de gia han." % (self.tag(), RENT_LAST_CALL), RENT_LAST_CALL)
            # Windows tự đếm ngược + hiện lời nhắn của chính nó (máy không có msg.exe vẫn thấy). Khách có huỷ lệnh này thì 60 giây nữa agent vẫn tắt.
            self.h.power(reboot=False, delay=RENT_LAST_CALL, msg="CloudBlue PC: het han thue - may tu tat sau %d giay. Lien he shop de gia han." % RENT_LAST_CALL)
            return 3                                                   # nhịp kế báo về web ngay
        wait = RENT_LAST_CALL - (self.s.now() - self.rent_call)
        if wait > 0: return max(2, min(15, wait))
        self.rent["off"] = int(est); self.rent_save()
        self.log("hết hạn thuê → TẮT MÁY")
        self.h.power(reboot=False, delay=0, msg="CloudBlue PC: het han thue - may tat.")
        self.rent_call = self.s.now() + RENT_LAST_CALL                 # lệnh tắt bị chặn / máy chưa tắt: 2 phút sau ra lệnh lại
        return 30

    def rent_lock_step(self, u):
        """21.11f · Hết hạn, lượt thuê TỰ THU HỒI (SQL v44): KHOÁ máy thay vì tắt — báo khách, 60 giây sau tắt tự đăng nhập + khởi động lại → máy dừng ở
           màn hình đăng nhập, mọi chương trình của khách dừng. Máy vẫn chạy để: khách gia hạn trong thời gian chờ → tự mở lại (giữ nguyên dữ liệu);
           quá hạn → máy chủ thu hồi rồi ra lệnh cài sạch + tắt máy. Trả số giây nghỉ."""
        if self.rent.get("locked") == u:                              # đã khoá cho đúng hạn này
            if not self.lock_ok:
                self.lock_ok = bool(self.h.autologon(False))           # mỗi lần agent chạy: giữ "tắt tự đăng nhập" (phòng ai bật lại)
            if self.lock_at is not None and self.s.now() - self.lock_at >= RENT_LOCK_RETRY:
                self.log("đã ra lệnh khoá mà máy vẫn chạy → khởi động lại lần nữa")
                self.lock_at = self.s.now()
                self.h.power(reboot=True, delay=5, msg="CloudBlue PC: het han thue - may khoa.")
            return 60
        if not self.rent_synced and self.s.now() - self.t_start < RENT_BOOT_GRACE:
            return 10                                                  # vừa bật máy: chờ hỏi máy chủ đã (có thể vừa được gia hạn)
        if self.rent_call is None:
            self.rent_call = self.s.now()
            g = int(self.rent.get("grace_s") or 0)
            self.event("rent_lock")
            self.log("HẾT HẠN THUÊ → báo khách, %d giây nữa KHOÁ máy (lượt thuê tự thu hồi)" % RENT_LAST_CALL)
            self.h.notify("%s: may nay da HET HAN THUE. May se KHOA sau %d giay. Gia han%s de giu may + du lieu - gia han xong may tu mo lai."
                          % (self.tag(), RENT_LAST_CALL, " trong %d phut" % (g // 60) if g >= 60 else ""), RENT_LAST_CALL)
            return 3                                                   # nhịp kế báo về web ngay
        wait = RENT_LAST_CALL - (self.s.now() - self.rent_call)
        if wait > 0: return max(2, min(15, wait))
        self.rent["locked"] = u; self.rent.pop("off", None); self.rent_save()
        self.rent_call = None
        self.lock_ok = bool(self.h.autologon(False))
        self.lock_at = self.s.now()
        self.log("hết hạn thuê → KHOÁ MÁY (tắt tự đăng nhập + khởi động lại)")
        self.h.power(reboot=True, delay=5, msg="CloudBlue PC: het han thue - may khoa. Gia han de mo lai.")
        return 60

    def rent_unlock(self, why):
        """21.11f · Mở khoá máy (được gia hạn / máy chủ bỏ hạn): bật lại tự đăng nhập + khởi động lại để vào thẳng Windows như cũ."""
        self.rent.pop("locked", None); self.rent_call = None; self.lock_at = None; self.lock_ok = False
        self.rent_save()
        self.h.autologon(True)
        self.log("MỞ KHOÁ máy (%s) → bật lại tự đăng nhập + khởi động lại" % why)
        self.h.power(reboot=True, delay=15, msg="CloudBlue PC: da gia han - may khoi dong lai de mo khoa sau 15 giay.")

    # ------------------------------------------------------------------ đăng ký
    def enroll(self):
        """Xin mã máy. Thử lần lượt: vé cài lại → mã đăng ký của bộ cài → không mã (khi admin bấm 'Cho đăng ký lại')."""
        seed = C.load_json(self.s, self.p("seed.json")) or {}
        prev_id = (C.load_json(self.s, self.p("identity.json")) or {}).get("id")
        hw = seed.get("hw") or (self.ident or {}).get("hw") or self.calc_hw()
        keys = [k for k in (seed.get("ticket"), seed.get("enroll_key")) if k] + [None]
        key = keys[self.enroll_turn % len(keys)]
        self.enroll_turn += 1
        r = self.net.rpc("pc_enroll", {"p_hw": hw, "p_info": self.info(), "p_key": key})
        if not r:
            self.fail += 1
            self.log("đăng ký: chưa gọi được máy chủ (%s)" % self.net.last_err)
            self.tell_no_net()
            return False
        self.fail = 0
        if not r.get("ok"):
            why = {"NEED_KEY": "cần mã đăng ký — vào trang quản trị › Máy PC bấm 'Cho đăng ký lại' cho máy này, hoặc cài lại bằng USB / ISO CloudBlue",
                   "BAD_KEY": "mã đăng ký / vé không đúng hoặc đã hết hạn", "WRONG_NET": "máy đang ở mạng khác lúc trước",
                   "SLOW_DOWN": "gọi quá dồn dập, thử lại sau", "BAD_HW": "dấu phần cứng sai"}.get(r.get("err"), str(r.get("err")))
            self.log("đăng ký chưa được: %s" % why); return False
        self.ident = {"id": r["id"], "token": r["token"], "hw": hw, "name": r.get("name") or ""}
        self.name = self.ident["name"]
        C.save_json(self.s, self.p("identity.json"), self.ident)
        if not prev_id:                                             # 23.12a (#15): đăng ký mã máy lần đầu → đánh dấu máy mới để cập nhật ảnh nền
            try: C.save_json(self.s, self.p("logs\\wall.json"), {"hw": hw, "new": True, "sha": "", "ap": 0, "t": int(self.s.now())})
            except Exception: pass
        if seed:                                                    # xoá bí mật 1 lần khỏi máy (mã đăng ký, vé)
            C.save_json(self.s, self.p("seed.json"), {k: v for k, v in seed.items() if k not in ("ticket", "enroll_key")})
        try: cbrec.save_identity(self.s, self.ident)
        except Exception: pass
        self.poll_s = int(r.get("poll_s") or 30)
        self.enroll_turn = 0
        self.log("ĐÃ ĐĂNG KÝ: máy %s (%s) — %s" % (self.name, r["id"], "đã duyệt" if r.get("approved") else "chờ admin duyệt trên trang quản trị"))
        return True

    def tell_no_net(self):
        """Máy mới cài (chưa đăng ký) mà không có địa chỉ IP → hiện 1 hộp báo tại máy để người cài biết vì sao máy không hiện trên web."""
        if self.net_told or self.s.now() - self.t_start < NO_NET_TELL_S: return
        try: lan = self.h.lan_ip()
        except Exception: lan = "?"
        if lan: return
        self.net_told = True
        why = "Kiem tra day mang / driver card mang."
        d = self.drv if isinstance(self.drv, dict) else {}
        if d.get("net") == "miss": why = "Card mang CHUA CO DRIVER: %s. Can goi driver dung loai card nay." % "; ".join(str(x) for x in (d.get("names") or [])[:2])[:110]
        elif d.get("net") == "none": why = "Khong thay card mang nao da nhan driver (thieu driver card mang?)."
        self.log("máy chưa có địa chỉ IP (%s) → báo tại máy" % {"miss": "card mạng chưa có driver", "none": "không thấy card mạng nào đã nhận driver"}.get(d.get("net"), "dây mạng / driver card mạng"))
        self.h.notify("CloudBlue PC: may nay CHUA CO MANG (chua co dia chi IP) nen chua hien tren web. " + why, 600)

    # ------------------------------------------------------------------ lệnh
    def done(self, oid, ok, result):
        self.pending_done = {"id": oid, "ok": bool(ok), "result": result}

    def check_result(self):
        """Bộ cài vừa làm xong 1 lệnh cài lại? → chuẩn bị báo về web."""
        if self.pending_done: return
        try: res = cbrec.take_result(self.s)
        except Exception: res = None
        if not isinstance(res, dict):
            try: self.job_orphan()
            except Exception: pass
            return
        if not re.fullmatch(r"[0-9]{1,18}", str(res.get("id"))):
            cbrec.take_result(self.s, clear=True); return           # lệnh gõ tại máy (không có số trên web) → không cần báo
        self.done(int(res["id"]), res.get("ok"), {k: res.get(k) for k in ("msg", "os", "secs", "pe")})
        self.result_from_rec = True

    def job_orphan(self):
        """21.11d — bộ cài đã cài xong CHÍNH Windows này theo 1 lệnh nhưng không ghi được file kết quả (bộ cài bản ≤ 21.11c trên máy thật: WinPE gán chữ ổ
           cho phân vùng cứu hộ rồi bộ cài đổi chữ → đường dẫn cũ không còn). Dấu hiệu: lệnh còn nằm "đang chạy" trên phân vùng cứu hộ mà seed.json của
           Windows đang chạy mang đúng số lệnh đó. → gỡ lệnh cũ (để máy không bao giờ tự cài lại theo lệnh đã xong) + báo XONG về web. Mỗi lần agent chạy xét 1 lần."""
        if self.orphan_checked: return
        self.orphan_checked = True
        seed = C.load_json(self.s, self.p("seed.json")) or {}
        job = cbrec.pending_job(self.s)
        if not (isinstance(seed, dict) and isinstance(job, dict) and seed.get("from") == "job"): return
        if job.get("id") is None or str(job.get("id")) != str(seed.get("order")) or job.get("state") != "running": return
        cbrec.drop_job(self.s)
        self.log("lệnh cài lại #%s: bộ cài đã cài xong Windows này nhưng không ghi được kết quả → agent gỡ lệnh cũ + báo đã xong" % job.get("id"))
        if re.fullmatch(r"[0-9]{1,18}", str(job.get("id"))):
            self.done(int(job["id"]), True, {"msg": "xong (agent tự nhận ra: bộ cài không ghi được kết quả)", "os": seed.get("os"), "pe": seed.get("pe")})

    orphan_checked = False

    def handle(self, o):
        cmd, oid, args = o.get("cmd"), o.get("id"), o.get("args") or {}
        self.log("nhận lệnh #%s: %s %s" % (oid, cmd, {k: v for k, v in args.items() if k != "ticket"}))
        if cmd in ("reboot", "shutdown"):
            self.done(oid, True, {"msg": "đang %s" % ("khởi động lại" if cmd == "reboot" else "tắt máy")})
            self.poll(send_info=False)                              # báo xong TRƯỚC khi tắt (lệnh không bị giao lại sau khi máy lên)
            if self.pending_done is None:
                self.rebooting = True
                self.h.power(reboot=(cmd == "reboot"), delay=10, msg="CloudBlue: may se %s sau 10 giay." % ("khoi dong lai" if cmd == "reboot" else "tat"))
            return
        if cmd == "update":
            v = self.update(self.last_manifest, force=True)
            self.done(oid, bool(v), {"msg": v or "không có bản mới / tải lỗi", "agent": AGENT_VER})
            return
        if cmd == "reinstall":
            try:                                                    # 21.11d: Windows ĐANG CHẠY chính là do lệnh này cài ra mà máy chủ lại giao lần nữa
                seed = C.load_json(self.s, self.p("seed.json")) or {}   # = bộ cài đã cài xong nhưng không ghi được file kết quả (bộ cài bản ≤ 21.11c lỗi chữ ổ) → báo XONG, không cài lại
                mine = isinstance(seed, dict) and seed.get("from") == "job" and oid is not None and str(seed.get("order")) == str(oid)
            except Exception: mine, seed = False, {}
            if mine:
                try: cbrec.drop_job(self.s)
                except Exception: pass
                self.log("lệnh #%s: Windows này do chính lệnh đó cài ra (bộ cài không ghi được kết quả) → báo đã xong, KHÔNG cài lại" % oid)
                self.done(oid, True, {"msg": "xong (agent tự nhận ra: bộ cài không ghi được kết quả)", "os": seed.get("os"), "pe": seed.get("pe")})
                return
            try:
                old = cbrec.pending_job(self.s)
                tries = int((old or {}).get("tries") or 0) if (old or {}).get("id") == oid else 0
                if tries >= 2:                                      # đã khởi động lại 2 lần mà không vào được bộ cài → thôi, báo lỗi
                    cbrec.drop_job(self.s)
                    self.done(oid, False, {"msg": "máy không khởi động được vào bộ cài lại (đã thử 2 lần) — cần cài bằng USB"}); return
                job = {"id": oid, "os": args.get("os"), "wipe": args.get("wipe") or "all", "ticket": args.get("ticket"),
                       "hw": (self.ident or {}).get("hw"), "tries": tries + 1}
                img = cbrec.stage_job(self.s, job, self.h.hostname(), self.s.now())
            except C.Stop as e:
                self.done(oid, False, {"msg": str(e)[:300]}); return
            except Exception as e:
                self.done(oid, False, {"msg": "lỗi chuẩn bị cài lại: %s" % str(e)[:200]}); self.log(traceback.format_exc()); return
            self.log("đã ghi lệnh cài lại %s (%s) → khởi động lại vào bộ cài sau 30 giây" % (img["id"], job["wipe"]))
            self.rebooting = True
            what = "CAI CachyOS (Linux)" if C.is_linux(img) else "CAI LAI WINDOWS"
            self.h.power(reboot=True, delay=30, msg="CloudBlue: may se %s sau 30 giay. Du lieu tren may se bi xoa." % what)
            return
        self.done(oid, False, {"msg": "agent bản %s không biết lệnh '%s'" % (AGENT_VER, cmd)})

    last_manifest = None

    # ------------------------------------------------------------------ tự cập nhật
    def update(self, m, force=False):
        """Bản admin công bố khác bản đang chạy → tải, kiểm sha256, chạy thử, thay file, khởi động lại agent. Trả tên bản mới hoặc None."""
        if not isinstance(m, dict) or not m.get("ver") or not isinstance(m.get("files"), dict): return None
        ver = str(m["ver"])
        if ver == AGENT_VER or (ver == self.bad_update and not force): return None
        if "agent/pcagent.py" not in m["files"]: return None            # bản công bố phải kèm chính agent (để số bản khớp, không cập nhật lặp)
        try:
            if self.s.exists(self.p("update\\applied.txt")) and self.s.read_text(self.p("update\\applied.txt")).strip() == ver: return None
        except Exception: pass
        base = str(m.get("base") or "")
        allow = self.cfg.get("update_base") or UPDATE_BASE
        if not base.startswith(allow) or not re.fullmatch(r"[A-Za-z0-9._-]{1,24}", ver):
            self.log("bỏ qua bản cập nhật %s: nguồn không đúng kho của shop" % ver); self.bad_update = ver; return None
        try:
            got = {}
            for rel, sha in m["files"].items():
                if not UPDATE_REL.match(rel) or not re.fullmatch(r"[0-9a-f]{64}", str(sha)):
                    raise ValueError("tên file / mã kiểm không hợp lệ: %s" % rel)
                data = self.net.get(base.rstrip("/") + "/" + rel)
                if hashlib.sha256(data).hexdigest() != sha: raise ValueError("sai mã kiểm: %s" % rel)
                if rel.endswith(".py"): compile(data.decode("utf-8"), rel, "exec")
                got[rel] = data
            stage = self.p("update\\" + ver)
            for rel, data in got.items(): self.s.write_bytes(stage + "\\" + rel.replace("/", "\\"), data)
            for rel in ("lib/cbsys.py", "lib/cbcore.py", "lib/cbrec.py", "agent/pcagent.py"):       # bản thử phải đủ bộ để tự chạy
                if rel not in got:
                    try: self.s.write_bytes(stage + "\\" + rel.replace("/", "\\"), self.s.read_bytes(self.p(rel.replace("/", "\\"))))
                    except Exception: pass
            ok, out = self.h.selfcheck(stage + "\\agent\\pcagent.py")
            if not ok: raise ValueError("bản mới chạy thử không đạt: %s" % out)
            for rel, data in got.items():
                dst = self.p(rel.replace("/", "\\"))
                try:
                    if self.s.exists(dst): self.s.write_bytes(dst + ".bak", self.s.read_bytes(dst))
                except Exception: pass
                self.s.write_bytes(dst, data)
            try:                                                   # bộ cài trên phân vùng cứu hộ cũng lên bản mới
                rec = cbrec.find_recovery(self.s)
                if rec:
                    for rel, data in got.items(): self.s.write_bytes(rec.root + "cb\\" + rel.replace("/", "\\"), data)
                    self.pe_next(rec, got)
                    self.linux_sync(rec, base, m.get("linux"))
            except Exception as e:
                self.log("chưa cập nhật được phân vùng cứu hộ: %s" % e)
            self.media_sync(base, m.get("media"))
            self.s.write_text(self.p("update\\applied.txt"), ver)
            self.log("ĐÃ CẬP NHẬT lên bản %s (%d file) → khởi động lại agent" % (ver, len(got)))
            self.restart = True
            return ver
        except Exception as e:
            self.log("cập nhật bản %s lỗi: %s" % (ver, e)); self.bad_update = ver
            return None

    def linux_sync(self, rec, base, lin):
        """22.11d · Bản kê có mục "linux" ({"linux/cb-install.sh": sha256, …}) → thay các file đó trong cb\\linux của PHÂN VÙNG CỨU HỘ (chỉ máy cài
           từ bộ cài có kèm CachyOS: đã có cb\\linux\\cachyos.iso). File đã đúng mã thì thôi; tải lỗi / sai mã → giữ file cũ, ghi nhật ký. Trả số file đã thay."""
        if not isinstance(lin, dict) or not lin: return 0
        if not self.s.exists(rec.root + "cb\\linux\\cachyos.iso"): return 0
        n, bad = 0, []
        for rel, sha in sorted(lin.items())[:40]:
            if not LINUX_REL.match(str(rel)) or not re.fullmatch(r"[0-9a-f]{64}", str(sha)): bad.append(str(rel)[:40]); continue
            dst = rec.root + "cb\\" + rel.replace("/", "\\")
            try:
                if self.s.exists(dst) and hashlib.sha256(self.s.read_bytes(dst)).hexdigest() == sha: continue
            except Exception: pass
            try:
                data = self.net.get(base.rstrip("/") + "/" + rel, limit=4 << 20)
                if hashlib.sha256(data).hexdigest() != sha: raise ValueError("sai mã kiểm")
                self.s.write_bytes(dst, data); n += 1
            except Exception as e:
                bad.append("%s (%s)" % (rel, str(e)[:60]))
        if n or bad: self.log("bộ cài CachyOS trên phân vùng cứu hộ: thay %d file%s" % (n, ("; chưa thay: " + ", ".join(bad[:5])) if bad else ""))
        return n

    restart = False
    pe_synced = False

    def pe_next(self, rec, got=None):
        """Đặt BỘ CÀI bản này lên phân vùng cứu hộ (\\cb\\pe-next\\: 4 file + next.json ghi SAU CÙNG) cho lần cài lại / đổi Windows sau.
           Bộ cài nằm cố định trong ảnh khởi động (boot.wim) chỉ chạy bản đặt ở đây khi số thứ tự (PE_SEQ) LỚN HƠN của nó và đúng mã băm
           từng file → sửa bộ cài không cần tạo lại ISO. Bản không có PE_SEQ (cũ hơn 21.11d) → gỡ bản đặt trước để dùng bộ cài của boot.wim.
           got = file vừa tải (ưu tiên); thiếu thì lấy file agent đang dùng rồi tới file trên phân vùng cứu hộ. Trả số thứ tự đã đặt / None."""
        base = rec.root + PE_NEXT_DIR
        src = {}
        for rel in PE_NEXT_FILES:
            data = (got or {}).get(rel)
            for path in ([] if data else [self.p(rel.replace("/", "\\")), rec.root + "cb\\" + rel.replace("/", "\\")]):
                try: data = self.s.read_bytes(path)
                except Exception: data = None
                if data: break
            if not data or len(data) > (2 << 20):
                self.log("chưa đặt được bộ cài mới lên phân vùng cứu hộ: thiếu %s" % rel); return None
            src[rel] = data
        m = re.search(rb"(?m)^PE_SEQ\s*=\s*(\d{1,6})\b", src["pe/cb_pe.py"])
        if not m:
            try:
                if self.s.exists(base + "next.json"): self.s.remove(base + "next.json"); self.log("bộ cài bản này chưa có số thứ tự → gỡ bộ cài đặt trước trên phân vùng cứu hộ")
            except Exception: pass
            return None
        seq = int(m.group(1))
        mv = re.search(rb'(?m)^PE_VER\s*=\s*"([A-Za-z0-9._-]{1,16})"', src["pe/cb_pe.py"])
        meta = {"seq": seq, "ver": mv.group(1).decode() if mv else str(seq), "files": {rel: hashlib.sha256(d).hexdigest() for rel, d in src.items()}}
        try:
            old = C.load_json(self.s, base + "next.json")
            if isinstance(old, dict) and old.get("seq") == seq and old.get("files") == meta["files"] \
               and all(hashlib.sha256(self.s.read_bytes(base + rel.replace("/", "\\"))).hexdigest() == h for rel, h in meta["files"].items()):
                return seq                                          # đã đặt đúng bản này rồi
        except Exception: pass
        try:
            if self.s.exists(base + "next.json"): self.s.remove(base + "next.json")      # gỡ trước: đang ghi dở thì bộ cài không thấy bản nào (dùng bản của boot.wim)
        except Exception: pass
        for rel, data in src.items(): self.s.write_bytes(base + rel.replace("/", "\\"), data)
        self.s.write_text(base + "next.json", json.dumps(meta, ensure_ascii=True, sort_keys=True))
        self.log("đã đặt bộ cài bản %s (số %d) lên phân vùng cứu hộ — lần cài lại / đổi Windows sau dùng bản này" % (meta["ver"], seq))
        return seq

    def pe_sync(self):
        """1 lần mỗi lần agent chạy: bộ cài trên phân vùng cứu hộ khớp bản agent đang dùng (bản cập nhật đầu lên 21.11e do agent CŨ chép file,
           agent cũ chưa biết đặt pe-next → agent mới làm bù; lúc cập nhật mà chưa ghi được phân vùng cứu hộ cũng được làm lại)."""
        if self.pe_synced: return
        self.pe_synced = True
        try:
            rec = cbrec.find_recovery(self.s)
            if rec:
                self.pe_next(rec)
                m = self.last_manifest if isinstance(self.last_manifest, dict) else {}
                base = str(m.get("base") or "")
                if base and base.startswith(self.cfg.get("update_base") or UPDATE_BASE):        # 22.11e · bộ cài CachyOS khớp bản kê đang công bố
                    self.linux_sync(rec, base, m.get("linux"))
        except Exception as e:
            self.log("chưa đặt được bộ cài mới lên phân vùng cứu hộ: %r" % (e,))

    # ------------------------------------------------------------------ 23.12a (#15) · ảnh nền thương hiệu cho máy mới
    def media_sync(self, base, media):
        """Tải + kiểm sha256 + chữ ký JPEG/PNG cho mục "media" (tối đa 4 mục, 6 MB), lưu .bak, ghi đè & chép sang phân vùng cứu hộ.
           Không bao giờ ném lỗi ra ngoài; lỗi → ghi nhật ký 1 dòng, hẹn thử lại sau 2 giờ. Trả danh sách tệp vừa thay."""
        changed = []
        try:
            if not isinstance(media, dict) or not media or len(media) > 4: return []
            bad = []
            rec = None
            try: rec = cbrec.find_recovery(self.s)
            except Exception: rec = None
            for rel, sha in sorted(media.items())[:4]:
                rel_s, sha_s = str(rel), str(sha)
                if not MEDIA_REL.match(rel_s) or not re.fullmatch(r"[0-9a-f]{64}", sha_s):
                    bad.append(rel_s[:40]); continue
                dst = self.p(rel_s.replace("/", "\\"))
                try:
                    if self.s.exists(dst) and hashlib.sha256(self.s.read_bytes(dst)).hexdigest() == sha_s:
                        continue
                except Exception: pass
                try:
                    data = self.net.get(str(base).rstrip("/") + "/" + rel_s, limit=MEDIA_MAX_BYTES)
                    if not isinstance(data, (bytes, bytearray)) or len(data) > MEDIA_MAX_BYTES:
                        raise ValueError("quá cỡ")
                    if hashlib.sha256(data).hexdigest() != sha_s:
                        raise ValueError("sai mã kiểm")
                    if not media_img_ok(rel_s, data):
                        raise ValueError("không phải ảnh hợp lệ")
                    try:
                        if self.s.exists(dst): self.s.write_bytes(dst + ".bak", self.s.read_bytes(dst))
                    except Exception: pass
                    self.s.write_bytes(dst, bytes(data))
                    if rec:
                        try: self.s.write_bytes(rec.root + "cb\\" + rel_s.replace("/", "\\"), bytes(data))
                        except Exception: pass
                    changed.append(rel_s)
                except Exception as e:
                    bad.append("%s (%s)" % (rel_s, str(e)[:60]))
            if bad:
                self.media_retry_at = self.s.now() + MEDIA_RETRY_S
                self.log("ảnh nền: chưa đồng bộ được (%s) — thử lại sau 2 giờ" % ", ".join(bad[:4]))
            elif changed:
                self.log("ảnh nền: đã cập nhật %s" % ", ".join(changed))
        except Exception as e:
            try: self.media_retry_at = self.s.now() + MEDIA_RETRY_S
            except Exception: pass
            self.log("ảnh nền: lỗi đồng bộ: %r" % (e,))
        return changed

    def _ident_mtime(self):
        p = self.p("identity.json")
        fn = getattr(self.s, "mtime", None)
        if callable(fn):
            try: return fn(p)
            except Exception: return None
        try:
            if os.path.exists(p): return os.path.getmtime(p)
        except OSError: pass
        return None

    def wall_state(self):
        """Trạng thái logs\\wall.json theo dấu phần cứng hw (quyết định máy mới đúng 1 lần cho mỗi hw)."""
        hw = (self.ident or {}).get("hw") or self.calc_hw()
        wp = self.p("logs\\wall.json")
        w = C.load_json(self.s, wp)
        if isinstance(w, dict) and w.get("hw") == hw:
            return w
        mt = self._ident_mtime()
        now = self.s.now()
        is_new = mt is not None and 0 <= (now - float(mt)) <= WALL_NEW_S
        w = {"hw": hw, "new": bool(is_new), "sha": "", "ap": 0, "t": int(now)}
        try: C.save_json(self.s, wp, w)
        except Exception: pass
        return w

    def wall_has_user(self):
        try:
            rc, out = self.s.run(["tasklist", "/FI", "IMAGENAME eq explorer.exe", "/NH"], timeout=15, change=False)
            return rc == 0 and "explorer.exe" in (out or "").lower()
        except Exception:
            return False

    def wall_apply(self):
        """Chạy tác vụ 1 lần CloudBluePC Wall (S-1-5-32-545, LeastPrivilege) để đặt lại nền trong phiên người đang đăng nhập; luôn xoá tác vụ."""
        xml_path = self.p("logs\\wall-task.xml")
        try:
            self.s.write_bytes(xml_path, wall_task_xml(self.base).encode("utf-16"))
            rc1, out1 = self.s.run(["schtasks", "/create", "/tn", WALL_TASK, "/xml", xml_path, "/f"], timeout=20)
            if rc1 != 0:
                self.log("ảnh nền: tạo tác vụ thất bại (%s)" % str(out1)[:120]); return False
            rc2, out2 = self.s.run(["schtasks", "/run", "/tn", WALL_TASK], timeout=20)
            if rc2 != 0:
                self.log("ảnh nền: chạy tác vụ thất bại (%s)" % str(out2)[:120]); return False
            for _ in range(15):
                self.s.sleep(2)
                rcq, outq = self.s.run(["schtasks", "/query", "/tn", WALL_TASK, "/fo", "LIST"], timeout=15, change=False)
                if rcq != 0 or "running" not in (outq or "").lower(): break
            return True
        except Exception as e:
            self.log("ảnh nền: lỗi áp dụng: %r" % (e,))
            return False
        finally:
            try: self.s.run(["schtasks", "/delete", "/tn", WALL_TASK, "/f"], timeout=15)
            except Exception: pass
            try:
                if self.s.exists(xml_path): self.s.remove(xml_path)
            except Exception: pass

    def media_once(self):
        """Mỗi lần agent chạy (và khi bản kê đổi): đồng bộ ảnh nền rồi áp 1 lần nếu là máy MỚI + có người đăng nhập."""
        try:
            if not self.ident or not isinstance(self.last_manifest, dict): return False
            m = self.last_manifest
            base = str(m.get("base") or "")
            allow = self.cfg.get("update_base") or UPDATE_BASE
            med = m.get("media")
            if not base or not base.startswith(allow) or not isinstance(med, dict) or not med:
                return False
            sig = (base, tuple(sorted((str(k), str(v)) for k, v in med.items())))
            now = self.s.now()
            if sig != self.media_sig or (self.media_retry_at is not None and now >= self.media_retry_at):
                self.media_retry_at = None
                self.media_sync(base, med)
                self.media_sig = sig
            w = self.wall_state()
            if not w.get("new"): return False
            if w.get("t") and (now - float(w["t"])) > WALL_EXPIRE_S:
                w["new"] = False
                try: C.save_json(self.s, self.p("logs\\wall.json"), w)
                except Exception: pass
                return False
            want_sha = ""
            for rel, sha in sorted(med.items())[:4]:
                rel_s, sha_s = str(rel), str(sha)
                if not MEDIA_REL.match(rel_s) or not re.fullmatch(r"[0-9a-f]{64}", sha_s): continue
                dst = self.p(rel_s.replace("/", "\\"))
                try:
                    if self.s.exists(dst) and hashlib.sha256(self.s.read_bytes(dst)).hexdigest() == sha_s:
                        want_sha = sha_s; break
                except Exception: pass
            if not want_sha: return False
            if self.wall_try_at is not None and (now - self.wall_try_at) < WALL_TRY_GAP_S: return False
            self.wall_try_at = now
            if not self.wall_has_user(): return False
            if self.wall_apply():
                w["new"] = False; w["ap"] = int(self.s.now()); w["sha"] = want_sha
                try: C.save_json(self.s, self.p("logs\\wall.json"), w)
                except Exception: pass
                self.log("ảnh nền: đã áp dụng cho máy mới (%s)" % want_sha[:12])
                return True
            return False
        except Exception as e:
            self.log("ảnh nền: lỗi media_once: %r" % (e,))
            return False

    def wall_info(self):
        """info['wall'] = {'v': 12 ký tự đầu mã ảnh đang có, 'new': 0|1, 'ap': lúc áp hoặc 0}."""
        v = ""
        for rel in ("os\\wallpaper.jpg", "os\\wallpaper.png"):
            p = self.p(rel)
            try:
                if self.s.exists(p):
                    v = hashlib.sha256(self.s.read_bytes(p)).hexdigest()[:12]; break
            except Exception: pass
        w = C.load_json(self.s, self.p("logs\\wall.json"))
        if not isinstance(w, dict): w = {}
        return {"v": v, "new": 1 if w.get("new") else 0, "ap": int(w.get("ap") or 0)}

    # ------------------------------------------------------------------ 1 nhịp
    def poll(self, send_info=True):
        sent_ev = list(self.events) if send_info else []
        info = self.info() if send_info else None
        if sent_ev: info["ev"] = sent_ev
        code_new = ""
        if send_info and self.code_pending:                         # người cài vừa gõ SỐ MÁY lúc cài xong (bộ cài ghi vào seed.json) → gửi kèm tới khi máy chủ nhận
            try: code_new = C.clean_code(((C.load_json(self.s, self.p("seed.json")) or {}).get("code")) or "")
            except Exception: code_new = ""
            if code_new: info["code_new"] = code_new
        body = {"p_id": self.ident["id"], "p_token": self.ident["token"], "p_info": info, "p_done": self.pending_done}
        sent_done = self.pending_done
        r = self.net.rpc("pc_poll", body)
        if r is None:
            self.fail += 1
            if self.fail in (1, 10) or self.fail % 100 == 0: self.log("chưa gọi được máy chủ (%s) — lần %d" % (self.net.last_err, self.fail))
            return None
        self.fail = 0
        if not r.get("ok"):
            if r.get("err") == "BAD_TOKEN":
                self.log("mã máy không còn dùng được → đăng ký lại")
                self.ident = dict(self.ident, token="")
                C.save_json(self.s, self.p("identity.json"), self.ident)
                self.ident = None
            return r
        try: self.code_sync(r, code_new)
        except Exception as e: self.log("lỗi phần số máy: %r" % (e,))
        if sent_done is not None and self.pending_done is sent_done:
            self.pending_done = None
            if self.result_from_rec:
                try: cbrec.take_result(self.s, clear=True)
                except Exception: pass
                self.result_from_rec = False
        self.poll_s = max(10, min(600, int(r.get("poll_s") or 30)))
        if r.get("name") and r["name"] != self.name:
            self.name = r["name"]
            try:
                idf = C.load_json(self.s, self.p("identity.json")) or {}
                idf["name"] = self.name; C.save_json(self.s, self.p("identity.json"), idf); cbrec.save_identity(self.s, idf)
            except Exception: pass
        self.last_manifest = r.get("agent")
        if sent_ev: self.events = [e for e in self.events if e not in sent_ev]
        try: self.clock_fix(r)
        except Exception: self.log("lỗi chỉnh đồng hồ: " + traceback.format_exc())
        try: self.rent_sync(r)
        except Exception: self.log("lỗi nhận hạn thuê: " + traceback.format_exc())
        try: self.admin_sync(r)
        except Exception: self.log("lỗi công tắc quyền Admin: " + traceback.format_exc())
        return r

    def admin_sync(self, r):
        """21.11h · Công tắc "Cho khách quyền Admin" của shop (SQL v46: pc_poll trả cust_admin; máy chủ cũ không có trường này → giữ nguyên như cũ).
           Đổi thì ghi cb.json "user_admin" rồi bảo vòng chính chạy NGAY pha `system` của cb_provision: bật → thêm tài khoản khách vào nhóm
           Administrators (+ nhắn khách khởi động lại 1 lần) · tắt → hạ lại thành tài khoản thường."""
        if not isinstance(r, dict) or "cust_admin" not in r: return False
        want = r.get("cust_admin") is True
        try: self.rec_admin(want)
        except Exception as e: self.log("chưa ghi được công tắc quyền Admin lên phân vùng cứu hộ: %r" % (e,))
        cur = self.cfg.get("user_admin")
        if cur is not None and bool(cur) == want: return False
        cfg = C.load_json(self.s, self.p("cb.json"))
        cfg = dict(cfg if isinstance(cfg, dict) else self.cfg)
        cfg["user_admin"] = want
        C.save_json(self.s, self.p("cb.json"), cfg)
        self.cfg = cfg
        if cur is None and not want: return False                   # 21.11i: máy mới cài — chỉ ghi RÕ "tắt" (lần đăng nhập đầu chờ biết công tắc), không có gì đổi
        self.sec_now = True
        self.log("shop %s quyền Admin cho tài khoản khách → áp dụng ngay" % ("BẬT" if want else "TẮT"))
        self.event("admin", on=1 if want else 0)
        return True

    def rec_admin(self, want):
        """21.11i · Ghi công tắc quyền Admin vào cb.json trên PHÂN VÙNG CỨU HỘ: bộ cài chép file này sang Windows mới mỗi lần cài lại (khách thuê mới,
           đổi Windows, dọn máy) → lần đăng nhập đầu đã biết công tắc: bật thì tài khoản khách giữ quyền Admin ngay từ đầu như máy cài thường,
           không phải khởi động lại thêm. Mỗi giá trị kiểm 1 lần mỗi lần agent chạy; chỉ ghi khi khác. File lạ / không đọc được → không đụng."""
        if self.rec_admin_ok is want: return False
        rec = cbrec.find_recovery(self.s)
        if not rec:
            self.rec_admin_ok = want; return False
        path = rec.root + "cb\\cb.json"
        rc = C.load_json(self.s, path)
        if not isinstance(rc, dict) or not rc.get("images"):
            self.log("cb.json trên phân vùng cứu hộ không đọc được — không ghi công tắc quyền Admin"); self.rec_admin_ok = want; return False
        if rc.get("user_admin") is want:
            self.rec_admin_ok = want; return False
        rc = dict(rc, user_admin=want)
        C.save_json(self.s, path, rc)
        back = C.load_json(self.s, path)
        if not isinstance(back, dict) or back.get("user_admin") is not want or back.get("images") != rc["images"]:
            self.log("ghi công tắc quyền Admin lên phân vùng cứu hộ chưa được — lần chạy sau thử lại"); return False
        self.rec_admin_ok = want
        self.log("đã ghi công tắc quyền Admin (%s) lên phân vùng cứu hộ → cài lại máy: khách %s ngay từ lần đăng nhập đầu"
                 % ("BẬT" if want else "TẮT", "có quyền Admin" if want else "là tài khoản thường"))
        return True

    def chrome_heal(self, installer=None, exists_fn=None):
        """05.12a · VPS ảo hoá ĐANG CÓ: tự cài Google Chrome 1 lần ở luồng nền (không chặn vòng chính).
           PC thật / VPS GPU (không có vm\\maymau.ps1 hoặc vm\\maymau.done) → not_vm (hẹn xét lại sau 5 phút).
           Khách tự gỡ Chrome sau khi đã có logs\\chrome.done (ok=true) → không cài lại. Thất bại 5 lần (qua các lần khởi động) → thôi."""
        try:
            if self.chrome_checked:
                if not (self.chrome_retry_at is not None and self.chrome_status in ("fail", "err", "not_vm") and self.s.now() >= self.chrome_retry_at):
                    return self.chrome_status or "done"
                self.chrome_retry_at = None                         # 11.12a: tới hạn thử lại (lỗi theo bậc / not_vm sau 5 phút)
            self.chrome_checked = True
            markers = [p for p in (self.p("vm\\maymau.ps1"), self.p("vm\\maymau.done")) if self.s.exists(p)]
            if not is_vps_vm(markers):
                self.chrome_status = "not_vm"
                self.chrome_retry_at = self.s.now() + NOT_VM_RETRY_S
                return "not_vm"
            done_path = self.p("logs\\chrome.done")
            done = C.load_json(self.s, done_path)
            if isinstance(done, dict) and done.get("ok") is not True and done.get("agent") != AGENT_VER and int(done.get("tries") or 0) > 0:
                done = dict(done, tries=0)                          # 07.12a: lỗi ghi ở bản agent CŨ (kể cả đã "thôi") → bản mới được thử lại đủ số lần
            chk = exists_fn or chrome_exe_path
            exe = chk()
            st = chrome_state(done, bool(exe))
            if isinstance(done, dict):
                try: self.chrome_tries = int(done.get("tries") or 0)
                except (TypeError, ValueError): pass
                self.chrome_ver = str(done.get("ver") or ""); self.chrome_err = str(done.get("err") or "")
            if st == "present":
                if not self.chrome_ver and isinstance(exe, str): self.chrome_ver = chrome_version(exe)
                if done is None:
                    ver = chrome_version(exe) if isinstance(exe, str) else ""
                    try: C.save_json(self.s, done_path, {"ok": True, "ver": ver, "tries": 0, "ts": int(self.s.now()), "had": True})
                    except Exception: pass
                self.chrome_status = "present"; return "present"
            if st in ("done", "give_up"):
                self.chrome_status = st; return st
            build = self.h.os_ver()
            if not chrome_installer_for(build):
                self.log("Google Chrome: không rõ số build Windows (%s) → bỏ qua" % build)
                self.chrome_status = "err"; return "err"
            tries = int((done or {}).get("tries") or 0) + 1 if isinstance(done, dict) else 1
            inst = installer or (lambda b: chrome_install_win(b, base=self.base, log=self.log, check_exists=chk))
            self.chrome_status = "busy"

            def run():
                try:
                    with self._inst_lock:                           # 11.12a: cài lần lượt, không tải / cài song song trên máy yếu
                        ok, ver, err = inst(build)
                    rec = {"ok": bool(ok), "ver": ver or "", "tries": tries, "ts": int(self.s.now()), "agent": AGENT_VER}
                    if not ok and err: rec["err"] = str(err)[:200]
                    try: C.save_json(self.s, done_path, rec)
                    except Exception: pass
                    self.chrome_status = "ok" if ok else "fail"
                    self.chrome_tries = tries; self.chrome_ver = ver or ""; self.chrome_err = "" if ok else str(err or "")[:200]
                    if not ok and tries < CHROME_MAX_TRIES: self.chrome_retry_at = self.s.now() + retry_delay_s(tries)
                    if ok:
                        self.log("Google Chrome: đã cài xong (%s, lần %d)" % (ver or "?", tries))
                    else:
                        self.log("Google Chrome: chưa cài được (lần %d/%d): %s%s"
                                 % (tries, CHROME_MAX_TRIES, str(err)[:160], " — thôi không thử nữa" if tries >= CHROME_MAX_TRIES else ""))
                except Exception as e:
                    rec = {"ok": False, "ver": "", "tries": tries, "ts": int(self.s.now()), "err": str(e)[:200], "agent": AGENT_VER}
                    try: C.save_json(self.s, done_path, rec)
                    except Exception: pass
                    self.chrome_status = "fail"
                    self.chrome_tries = tries; self.chrome_err = str(e)[:200]
                    if tries < CHROME_MAX_TRIES: self.chrome_retry_at = self.s.now() + retry_delay_s(tries)
                    self.log("Google Chrome: lỗi luồng cài (lần %d/%d): %r" % (tries, CHROME_MAX_TRIES, e))
            threading.Thread(target=run, name="chrome-heal", daemon=True).start()
            return "start"
        except Exception as e:
            self.chrome_status = "err"
            self.log("Google Chrome: lỗi xét cài đặt: %r" % (e,))
            return "err"

    def winrar_heal(self, installer=None, exists_fn=None, srv_paths=CF_SRV):
        """07.12i · Mọi máy Windows khách thuê (trừ máy chủ cloud phone): tự cài WinRAR 1 lần ở luồng nền (không chặn vòng chính).
           Khách tự gỡ WinRAR sau khi đã có logs\\winrar.done (ok=true) → không cài lại. Thất bại 5 lần → thôi."""
        try:
            if self.winrar_checked:
                if not (self.winrar_retry_at is not None and self.winrar_status in ("fail", "err") and self.s.now() >= self.winrar_retry_at):
                    return self.winrar_status or "done"
                self.winrar_retry_at = None                         # 11.12a: lần trước lỗi → tới bậc thử lại
            self.winrar_checked = True
            if not WIN:
                self.winrar_status = "skip"; return "skip"
            if any((self.s.exists(x) or os.path.exists(x)) for x in srv_paths):
                self.winrar_status = "skip"; return "skip"
            done_path = self.p("logs\\winrar.done")
            done = C.load_json(self.s, done_path)
            if isinstance(done, dict) and done.get("ok") is not True and done.get("agent") != AGENT_VER:
                try: old_tries = int(done.get("tries") or 0)
                except (TypeError, ValueError): old_tries = 0
                if old_tries > 0:
                    done = dict(done, tries=0)                      # lỗi ghi ở bản agent CŨ (kể cả đã "thôi") → bản mới được thử lại đủ số lần
            chk = exists_fn or winrar_exe_path
            exe = chk()
            st = winrar_state(done, bool(exe))
            if isinstance(done, dict):
                try: self.winrar_tries = int(done.get("tries") or 0)
                except (TypeError, ValueError): pass
                self.winrar_ver = str(done.get("ver") or ""); self.winrar_err = str(done.get("err") or "")
            if st == "present":
                if done is None:
                    try: C.save_json(self.s, done_path, {"ok": True, "ver": "", "tries": 0, "ts": int(self.s.now()), "had": True})
                    except Exception: pass
                self.winrar_status = "present"; return "present"
            if st in ("done", "give_up"):
                self.winrar_status = st; return st
            try: prev_tries = int((done or {}).get("tries") or 0) if isinstance(done, dict) else 0
            except (TypeError, ValueError): prev_tries = 0
            tries = prev_tries + 1
            inst = installer or (lambda: winrar_install_win(base=self.base, log=self.log, check_exists=chk))
            self.winrar_status = "busy"

            def run():
                try:
                    with self._inst_lock:                           # 11.12a: cài lần lượt, dùng chung khoá với Chrome / Game Java
                        ok, ver, err = inst()
                    rec = {"ok": bool(ok), "ver": ver or "", "tries": tries, "ts": int(self.s.now()), "agent": AGENT_VER}
                    if not ok and err: rec["err"] = str(err)[:200]
                    try: C.save_json(self.s, done_path, rec)
                    except Exception: pass
                    self.winrar_status = "ok" if ok else "fail"
                    self.winrar_tries = tries; self.winrar_ver = ver or ""; self.winrar_err = "" if ok else str(err or "")[:200]
                    if not ok and tries < WINRAR_MAX_TRIES: self.winrar_retry_at = self.s.now() + retry_delay_s(tries)
                    if ok:
                        self.log("WinRAR: đã cài xong (%s, lần %d)" % (ver or "?", tries))
                    else:
                        self.log("WinRAR: chưa cài được (lần %d/%d): %s%s"
                                 % (tries, WINRAR_MAX_TRIES, str(err)[:160], " — thôi không thử nữa" if tries >= WINRAR_MAX_TRIES else ""))
                except Exception as e:
                    rec = {"ok": False, "ver": "", "tries": tries, "ts": int(self.s.now()), "err": str(e)[:200], "agent": AGENT_VER}
                    try: C.save_json(self.s, done_path, rec)
                    except Exception: pass
                    self.winrar_status = "fail"
                    self.winrar_tries = tries; self.winrar_err = str(e)[:200]
                    if tries < WINRAR_MAX_TRIES: self.winrar_retry_at = self.s.now() + retry_delay_s(tries)
                    self.log("WinRAR: lỗi luồng cài (lần %d/%d): %r" % (tries, WINRAR_MAX_TRIES, e))
            threading.Thread(target=run, name="winrar-heal", daemon=True).start()
            return "start"
        except Exception as e:
            self.winrar_status = "err"
            self.log("WinRAR: lỗi xét cài đặt: %r" % (e,))
            return "err"

    def gamejava_heal(self, installer=None, exists_fn=None):
        """07.12j · VPS ảo hoá: tự cài CloudBlue Game Java 1 lần ở luồng nền (không chặn vòng chính).
           PC thật / VPS GPU (không có vm\\maymau.ps1 hoặc vm\\maymau.done) → not_vm (hẹn xét lại sau 5 phút).
           Đã done mà file .ps1 trên đĩa khác GJ.ps1_bytes() → tự ghi đè .ps1 (không tải lại gì)."""
        try:
            if self.gamejava_checked:
                if not (self.gamejava_retry_at is not None and self.gamejava_status in ("fail", "err", "not_vm") and self.s.now() >= self.gamejava_retry_at):
                    return self.gamejava_status or "done"
                self.gamejava_retry_at = None
            self.gamejava_checked = True
            if GJ is None:
                self.gamejava_status = "skip"; return "skip"
            markers = [p for p in (self.p("vm\\maymau.ps1"), self.p("vm\\maymau.done")) if self.s.exists(p)]
            if not is_vps_vm(markers):
                self.gamejava_status = "not_vm"
                self.gamejava_retry_at = self.s.now() + NOT_VM_RETRY_S
                return "not_vm"
            done_path = self.p("logs\\gamejava.done")
            done = C.load_json(self.s, done_path)
            if isinstance(done, dict) and done.get("ok") is not True and done.get("agent") != AGENT_VER:
                try: old_tries = int(done.get("tries") or 0)
                except (TypeError, ValueError): old_tries = 0
                if old_tries > 0:
                    done = dict(done, tries=0)
            chk = exists_fn or GJ.is_installed
            installed = bool(chk())
            st = GJ.gj_state(done, installed)
            if isinstance(done, dict):
                try: self.gamejava_tries = int(done.get("tries") or 0)
                except (TypeError, ValueError): pass
                self.gamejava_ver = str(done.get("ver") or ""); self.gamejava_err = str(done.get("err") or "")
            if st in ("present", "done"):
                if st == "present" and done is None:
                    try: C.save_json(self.s, done_path, {"ok": True, "ver": GJ.GJ_VER, "tries": 0, "ts": int(self.s.now()), "had": True, "agent": AGENT_VER})
                    except Exception: pass
                try:
                    if self.s.exists(GJ.PS1_PATH):
                        want_ps1 = GJ.ps1_bytes()
                        if self.s.read_bytes(GJ.PS1_PATH) != want_ps1:
                            self.s.write_bytes(GJ.PS1_PATH, want_ps1)
                            self.log("CloudBlue Game Java: đã cập nhật file giao diện (%s)" % GJ.GJ_VER)
                except Exception as e:
                    self.log("CloudBlue Game Java: chưa cập nhật được file giao diện: %r" % (e,))
                self.gamejava_status = st; return st
            if st == "give_up":
                self.gamejava_status = st; return st
            try: prev_tries = int((done or {}).get("tries") or 0) if isinstance(done, dict) else 0
            except (TypeError, ValueError): prev_tries = 0
            tries = prev_tries + 1
            inst = installer or (lambda: GJ.install_win(
                download=lambda u, d: chrome_download(u, d, base=self.base),
                verify_sig=lambda p: chrome_verify_sig(p, GJ.JRE_SIGNER),
                run=chrome_run_inst,
                log=self.log,
            ))
            self.gamejava_status = "busy"

            def run():
                try:
                    with self._inst_lock:                           # 11.12a: cài lần lượt, dùng chung khoá với Chrome / WinRAR
                        ok, ver, err = inst()
                    rec = {"ok": bool(ok), "ver": ver or "", "tries": tries, "ts": int(self.s.now()), "agent": AGENT_VER}
                    if not ok and err: rec["err"] = str(err)[:200]
                    try: C.save_json(self.s, done_path, rec)
                    except Exception: pass
                    self.gamejava_status = "ok" if ok else "fail"
                    self.gamejava_tries = tries; self.gamejava_ver = ver or ""; self.gamejava_err = "" if ok else str(err or "")[:200]
                    if not ok and tries < GJ_MAX_TRIES: self.gamejava_retry_at = self.s.now() + retry_delay_s(tries)
                    if ok:
                        self.log("CloudBlue Game Java: đã cài xong (%s, lần %d)" % (ver or "?", tries))
                    else:
                        self.log("CloudBlue Game Java: chưa cài được (lần %d/%d): %s%s"
                                 % (tries, GJ_MAX_TRIES, str(err)[:160], " — thôi không thử nữa" if tries >= GJ_MAX_TRIES else ""))
                except Exception as e:
                    rec = {"ok": False, "ver": "", "tries": tries, "ts": int(self.s.now()), "err": str(e)[:200], "agent": AGENT_VER}
                    try: C.save_json(self.s, done_path, rec)
                    except Exception: pass
                    self.gamejava_status = "fail"
                    self.gamejava_tries = tries; self.gamejava_err = str(e)[:200]
                    if tries < GJ_MAX_TRIES: self.gamejava_retry_at = self.s.now() + retry_delay_s(tries)
                    self.log("CloudBlue Game Java: lỗi luồng cài (lần %d/%d): %r" % (tries, GJ_MAX_TRIES, e))
            threading.Thread(target=run, name="gamejava-heal", daemon=True).start()
            return "start"
        except Exception as e:
            self.gamejava_status = "err"
            self.log("CloudBlue Game Java: lỗi xét cài đặt: %r" % (e,))
            return "err"

    def tick(self):
        """1 nhịp làm việc. Trả số giây nghỉ trước nhịp sau."""
        nap = self._tick()
        if not self.rebooting:
            self.remote_keep()
            # 11.12a: cài lần lượt (chung 1 khoá) → bộ nhỏ / khách cần trước: WinRAR → Game Java → Chrome (bộ cài to nhất, có thể tới 20 phút)
            try: self.winrar_heal()
            except Exception as e: self.log("WinRAR: lỗi gọi cài đặt: %r" % (e,))
            try: self.gamejava_heal()
            except Exception as e: self.log("CloudBlue Game Java: lỗi gọi cài đặt: %r" % (e,))
            self.chrome_heal()
        self.write_status()
        return nap

    def _tick(self):
        nap = self._work()
        if self.rebooting: return nap                               # đang khởi động lại / cài lại theo lệnh → không xét hạn thuê
        try: rn = self.rent_check()
        except Exception:
            self.log("lỗi soát hạn thuê: " + traceback.format_exc()); rn = None
        return nap if rn is None else max(1, min(nap, rn))

    def _work(self):
        self.ticks += 1
        if self.rebooting: return 30
        if not self.ident:
            if self.enroll(): return 2
            return min(900, 30 * (2 ** min(self.enroll_turn // 3, 5)))
        self.check_result()
        r = self.poll(send_info=(self.ticks % 10 == 1 or self.pending_done is not None or bool(self.events) or self.code_pending))
        if r is None: return min(300, self.poll_s * (1 + min(self.fail, 9)))
        if not r.get("ok"): return 5
        try: self.label_sync()
        except Exception as e: self.log("lỗi phần tên máy: %r" % (e,))
        self.pe_sync()
        self.media_once()
        if r.get("order"):
            try: self.handle(r["order"])
            except Exception:
                self.log("lỗi khi làm lệnh: " + traceback.format_exc())
                self.done(r["order"].get("id"), False, {"msg": "agent lỗi khi làm lệnh"})
            if self.pending_done is not None and not self.rebooting: return 2      # báo kết quả ngay ở nhịp kế
        elif self.update(self.last_manifest):
            return 1
        return self.poll_s


# ====================================================================================== chạy thật
def make_logger(base):
    path = os.path.join(base, "logs", "agent.log")

    def log(m):
        line = "%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), m)
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if os.path.exists(path) and os.path.getsize(path) > 1_000_000:
                try: os.replace(path, path + ".1")
                except OSError: pass
            with open(path, "a", encoding="utf-8") as f: f.write(line + "\n")
        except OSError: pass
        try: print(line, flush=True)
        except Exception: pass
    return log


def build():
    log = make_logger(BASE)
    s = WinSys(log=lambda *a: None)
    host = WinHost()
    ag = Agent(s, host, None, BASE, log)
    ag.net = Net(ag.cfg, BASE)
    return ag, log


def cmd_run(argv):
    ag, log = build()
    if "--wait" in argv: time.sleep(3)
    for _ in range(12):                                             # bản cũ đang thoát (vừa tự cập nhật) → chờ tối đa 1 phút
        if ag.h.mutex(): break
        if "--wait" not in argv: return 0                            # đã có 1 agent đang chạy (tác vụ canh 5 phút gọi) → thôi
        time.sleep(5)
    else:
        return 0
    log("=== CloudBlue PC agent %s chạy · máy %s · %s ===" % (AGENT_VER, ag.h.hostname(), "đã có mã máy" if ag.ident else "chưa đăng ký"))
    if not ag.net.url or not ag.net.key:
        log("THIẾU sb_url / sb_key trong %s — agent chờ (không làm gì)" % ag.p("cb.json"))
    secure(ag, log)
    if WIN: cf_start(ag, log)                                         # 07.12a: ⚖️ cân CPU giữa 2 CPU (luồng nền, ~1 phút / lần)
    if WIN: hl_start(ag, log)                                         # 07.12c: 🩺 sức khoẻ máy (đọc nhật ký sập 10 phút / lần, GPU 1 phút / lần)
    if WIN and pcvpn is not None: vpn_start(ag, log)                  # 02.01a: 🌍 canh công cụ đổi IP (luồng nền, ~30 giây / lần)
    t_sec = time.time()
    while True:
        try: nap = ag.tick()
        except Exception:
            log("lỗi nhịp: " + traceback.format_exc()); nap = 30
        if ag.restart:
            if ag.h.restart_self(): return 0
            ag.restart = False
        since = abs(time.time() - t_sec)
        if since > 6 * 3600 or ag.sec_now or (since > 300 and ag.ident and ag.fail == 0 and vga_pending()):     # driver VGA còn chờ mạng → máy có mạng rồi thì cài nốt
            ag.sec_now = False; secure(ag, log); t_sec = time.time()                   # 21.11h: shop vừa đổi công tắc quyền Admin → làm ngay
        time.sleep(max(1, min(900, nap)))


def vpn_start(ag, log):
    """02.01a · luồng nền canh công cụ đổi IP (pcvpn.canh) mỗi ~30 giây, không làm chậm nhịp báo cáo."""
    vp = pcvpn.PcVpn(BASE, log, tai=ag.net.get)

    def loop():
        while True:
            time.sleep(30)
            try: vp.canh()
            except Exception: pass
    try: threading.Thread(target=loop, name="pcvpn", daemon=True).start()
    except Exception as e: log("[vpn] không chạy được luồng canh: %r" % (e,))


def cf_start(ag, log):
    """07.12a · luồng nền cân CPU: chờ CF_FIRST_S giây sau khi agent chạy rồi ~CF_EVERY_S giây / lượt. Lỗi → ghi nhật ký tối đa 6 giờ / lần."""
    def loop():
        time.sleep(CF_FIRST_S)
        w, said = None, 0.0
        while True:
            try:
                if w is None: w = CfWin()
                ag.cf_tick(w)
            except Exception as e:
                if time.time() - said > 6 * 3600: said = time.time(); log("[cân CPU] lỗi: %r" % (e,))
            time.sleep(CF_EVERY_S)
    try: threading.Thread(target=loop, name="cpufair", daemon=True).start()
    except Exception as e: log("[cân CPU] không chạy được luồng: %r" % (e,))


def hl_start(ag, log):
    """07.12c · luồng nền 🩺: chờ HL_FIRST_S giây, đo GPU mỗi HL_GPU_S giây, đọc nhật ký sập mỗi HL_SCAN_S giây. Lỗi → ghi nhật ký tối đa 6 giờ / lần."""
    def loop():
        time.sleep(HL_FIRST_S)
        last_scan, said = 0.0, 0.0
        while True:
            try: ag.hl_gpu_tick()
            except Exception as e:
                if time.time() - said > 6 * 3600: said = time.time(); log("[sức khoẻ] lỗi đo GPU: %r" % (e,))
            if time.time() - last_scan >= HL_SCAN_S:
                last_scan = time.time()
                try:
                    r = ag.hl_scan_tick()
                    if ag.tune_res is None:                                     # 07.12d: chỉnh ổn định 1 lần sau lần đọc 🩺 đầu
                        try: ag.tune_tick()
                        except Exception as e: ag.tune_res = {"skip": "err"}; log("[ổn định VPS GPU] lỗi: %r" % (e,))
                    if ag.ram_res is None:                                      # 07.12h: 🧠 có lỗi RAM → bật tự loại trang RAM lỗi (PFA)
                        try: ag.ram_tick()
                        except Exception as e: ag.ram_res = {"skip": "err"}; log("[RAM] lỗi bật tự loại trang RAM lỗi: %r" % (e,))
                    try:                                                        # 07.12g: 🔧 card NVIDIA mã 32 → tự sửa, rồi đọc lại ngay
                        if ag.vh_tick(): ag.hl_scan_tick()
                    except Exception as e: log("[driver VGA] lỗi tự sửa: %r" % (e,))
                    if r and r.get("n24"): log("[sức khoẻ] máy đã sập %d lần / 24 giờ · mã %s · treo cứng %d" % (r["n24"], ",".join(r.get("codes") or []) or "-", r.get("hang") or 0))
                except Exception as e:
                    if time.time() - said > 6 * 3600: said = time.time(); log("[sức khoẻ] lỗi đọc nhật ký: %r" % (e,))
            time.sleep(HL_GPU_S)
    try: threading.Thread(target=loop, name="health", daemon=True).start()
    except Exception as e: log("[sức khoẻ] không chạy được luồng: %r" % (e,))


def vga_pending(base=BASE):
    """cb_provision còn gói driver VGA chưa cài xong (lúc đăng nhập đầu chưa có mạng / card chưa nhận driver)?"""
    try:
        with open(os.path.join(base, "logs", "vga.json"), encoding="utf-8") as f: st = json.load(f)
        return isinstance(st, dict) and st.get("state") in ("wait", "fail")
    except Exception:
        return False


def secure(ag, log):
    """Gọi pha `system` của cb_provision: khoá lại quyền thư mục C:\\CloudBluePC + phân vùng cứu hộ, và hạ tài khoản khách xuống tài khoản thường nếu
       lần đăng nhập đầu chưa làm xong. Agent chạy bằng SYSTEM nên làm được; lỗi thì ghi nhật ký rồi bỏ qua."""
    prov, py = os.path.join(BASE, "os", "cb_provision.py"), os.path.join(BASE, "py", "python.exe")
    try:
        if os.path.isfile(prov) and os.path.isfile(py):
            rc, out = ag.s.run([py, "-I", "-B", prov, "system"], timeout=3000)      # có thể kèm cài nốt driver VGA (tối đa 40 phút)
            if rc != 0: log("khoá quyền (cb_provision system) báo mã %s" % rc)
    except Exception as e:
        log("khoá quyền lỗi: %s" % e)
    try:                                                            # cb_provision thấy bảo mật bị đổi (vd tài khoản khách có lại quyền Admin) → báo về web
        ev = os.path.join(BASE, "logs", "sec.event")
        if os.path.isfile(ev):
            with open(ev, encoding="ascii", errors="replace") as f: txt = f.read(200).strip()
            os.remove(ev)
            if txt: ag.event("sec", m=txt[:120]); log("việc lạ về bảo mật: %s" % txt[:120])
    except Exception as e:
        log("đọc sec.event lỗi: %s" % e)


def cmd_selfcheck(argv):
    """Bản mới tự thử trước khi thay bản cũ: nạp đủ mô-đun, đọc cấu hình, dựng thông tin máy — không gọi mạng, không đổi gì."""
    s = WinSys(log=lambda *a: None)
    ag = Agent(s, WinHost(), None, BASE, lambda m: None)
    i = ag.info()
    assert i.get("host") and i.get("os_ver") and len(ag.calc_hw()) == 64
    assert C.CORE_VER and cbrec.REC_VER
    import pcvpn as _vp
    assert _vp.VPN_VER and hasattr(_vp, "PcVpn") and hasattr(_vp, "gan_card")
    rs = os.path.join(HERE, "pcremote.py")                          # chương trình điều khiển từ xa đi kèm cũng phải tự thử đạt
    if os.path.isfile(rs):
        r = subprocess.run([sys.executable, "-I", "-B", rs, "selfcheck"], capture_output=True, timeout=60, creationflags=0x08000000 if WIN else 0)
        assert r.returncode == 0, "pcremote selfcheck: %s" % ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")[-300:]
    print("selfcheck ok", AGENT_VER)
    return 0


def cmd_status(argv):
    ag, _ = build()
    i = ag.info()
    print("CloudBlue PC agent %s" % AGENT_VER)
    print("  May:        %s  (%s %s)" % (i["host"], i.get("os_name", ""), i["os_ver"]))
    print("  Dang ky:    %s" % ("ROI - ma so may %s, ten tren web: %s" % (ag.ident["id"], ag.ident.get("name") or "?") if ag.ident else "CHUA"))
    print("  May chu:    %s" % (ag.net.url or "(chua co sb_url trong cb.json)"))
    rec = i.get("rec") or {}
    print("  Cuu ho:     %s" % ("co - doi duoc sang: " + ", ".join(rec.get("images") or []) if rec.get("ok") else "KHONG CO phan vung cuu ho (cai lai phai dung USB)"))
    print("  Phan cung:  %s - %s luong - %s GB RAM - %s" % (i.get("cpu"), i.get("cores"), i.get("ram_gb"), ", ".join(i.get("gpus") or []) or "?"))
    print("  Han thue:   %s" % ag.rent_line())
    try: rmt = ag.remote_info()
    except Exception: rmt = None
    print("  Tu xa:      %s" % (("%s%s%s" % (rmt["s"], (" (ban %s)" % rmt["v"]) if rmt["v"] else "", (" - ghi %d giay truoc" % rmt["age"]) if rmt["age"] > 120 else "")) if rmt
                                 else "chua chay (agent tu mo trong vong 1 phut sau khi may dang ky xong)"))
    if ag.ident:
        r = ag.net.rpc("pc_poll", {"p_id": ag.ident["id"], "p_token": ag.ident["token"], "p_info": None, "p_done": None})
        print("  Ket noi:    %s" % ("OK - %s, %s" % ("da duyet" if r.get("approved") else "CHO ADMIN DUYET", r.get("status")) if r and r.get("ok")
                                     else "LOI - %s" % ((r or {}).get("err") or ag.net.last_err)))
    return 0


def cmd_reinstall(argv):
    """cbpc reinstall <bản> [all|disk|system] — cài lại ngay tại máy (cần quyền Admin)."""
    ag, log = build()
    rec = cbrec.status(ag.s)
    if not rec.get("ok"):
        print("May nay KHONG co phan vung cuu ho CloudBlue -> cai lai phai dung USB / ISO CloudBlue."); return 2
    want = argv[0] if argv else ""
    wipe = argv[1] if len(argv) > 1 else "all"
    if want not in rec["images"] or wipe not in ("all", "disk", "system"):
        print("Cach dung:  cbpc reinstall <%s> [all|disk|system]" % "|".join(rec["images"]))
        print("   all    = xoa MOI o cung trong may (mac dinh - dung khi doi khach)")
        print("   disk   = xoa ca o he thong, cac o cung khac giu nguyen")
        print("   system = chi dinh dang lai phan vung Windows (C:), cac phan vung khac giu nguyen")
        return 2
    print("\n  SE CAI LAI WINDOWS %s - kieu xoa: %s. DU LIEU SE MAT, KHONG LAY LAI DUOC." % (want, wipe))
    if "--yes" not in argv and input("  Go  XOA  roi Enter de tiep tuc: ").strip().upper() != "XOA":
        print("  Da huy."); return 1
    job = {"id": "local-%d" % int(time.time()), "os": want, "wipe": wipe}
    if ag.ident:
        r = ag.net.rpc("pc_allow_reenroll", {"p_id": ag.ident["id"], "p_token": ag.ident["token"]})
        if r and r.get("ok"): job["ticket"], job["hw"] = r["ticket"], ag.ident.get("hw")
        else: print("  (!) Chua xin duoc ve dang ky lai (%s) - sau khi cai xong vao trang quan tri bam 'Cho dang ky lai'." % ((r or {}).get("err") or ag.net.last_err))
    try:
        cbrec.stage_job(ag.s, job, ag.h.hostname(), time.time())
    except C.Stop as e:
        print("  KHONG LAM DUOC: %s" % e); return 3
    log("cài lại tại máy: %s (%s)" % (want, wipe))
    print("  Da ghi lenh. May khoi dong lai sau 15 giay...")
    ag.h.power(reboot=True, delay=15, msg="CloudBlue: cai lai Windows.")
    return 0


def cmd_enroll(argv):
    ag, log = build()
    ag.ident = None
    for _ in range(3):
        if ag.enroll(): print("DA DANG KY: %s" % ag.ident["id"]); return 0
    print("CHUA DANG KY DUOC - xem C:\\CloudBluePC\\logs\\agent.log"); return 1


def cmd_log(argv):
    p = os.path.join(BASE, "logs", "agent.log")
    try:
        with open(p, encoding="utf-8", errors="replace") as f: print("".join(f.readlines()[-60:]))
    except OSError:
        print("(chua co nhat ky)")
    return 0


def main(argv):
    try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
    cmd = argv[0] if argv else "status"
    fn = {"run": cmd_run, "selfcheck": cmd_selfcheck, "status": cmd_status, "reinstall": cmd_reinstall, "enroll": cmd_enroll, "log": cmd_log}.get(cmd)
    if cmd in ("version", "--version"): print(AGENT_VER); return 0
    if not fn:
        print("Lenh: status | reinstall <ban> [all|disk|system] | enroll | log | version"); return 2
    return fn(argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
