# -*- coding: utf-8 -*-
# cb-gen: 2027010209 — SỐ ĐỜI của file (chỉ tăng). sua-tat-ca / cloudphoned KHÔNG cài file có số đời nhỏ hơn file đang chạy (chống tải nhầm bản cũ lên GitHub).
# =====================================================================
#  phonectl.py — BẢN WINDOWS: LDPlayer 9 (Android 9) · MuMu (Android 12 / 7) · MEmu. Mỗi máy chủ chạy 1 loại (cloudphone.conf EMU=).
#   Cùng câu lệnh với bản Ubuntu để cloudphoned.py / cpapi.py dùng y nguyên.
#   python phonectl.py probe        ← in thông tin giả lập (gửi hỗ trợ khi cài máy chủ MuMu/MEmu mới)
#   python phonectl.py create TÊN --ram 4 --cpu 4 --days 7 [--res 720x1280] [--nowait]
#   python phonectl.py list | capacity | delete TÊN | stop TÊN | start TÊN | restart TÊN | renew TÊN --days N
#   python phonectl.py resize TÊN --ram 6 --cpu 6 | waitboot TÊN | connect-all | reap | rootfix --all | ksuprobe TÊN
#   python phonectl.py idle [--dry -v] | sleep TÊN | wake TÊN | wake --all   ← máy bỏ không 18 giờ tự NGỦ, khách mở máy tự bật lại (IDLE_STOP_H)
#   python phonectl.py bonho [TÊN…] | bonho --sua TÊN… [--gb N]   ← bộ nhớ /data máy khách (chỉ đọc) · --sua: nới ĐÚNG máy ghi tên, không tắt máy
#   python phonectl.py disk TÊN --gb N   ← đặt bộ nhớ 1 máy lên N GB (khách mua thêm — cloudphoned gọi) · chỉ lớn lên, giữ dữ liệu
#                                     (máy MỚI tự nới lúc lên lần đầu theo cấu hình: DISK_TIERS; máy cũ chỉ nới khi khách mua / admin gõ tên)
#  Máy số N của MEmu ⇄ adb 127.0.0.1:(21503 + 10·N)
# =====================================================================
import argparse, atexit, base64, contextlib, ctypes, datetime, glob, hashlib, json, os, re, shutil, subprocess, sys, threading, time

def _ssl_ca_extra():
    """28/11f · Windows cũ (10 1511 Lite): kho chứng chỉ gốc của Windows có thể thiếu → Python báo CERTIFICATE_VERIFY_FAILED khi tải cpsu / cbwp.apk /
       … từ GitHub. Nạp THÊM bộ chứng chỉ gốc Mozilla có sẵn trên máy (certifi / bản trong pip / CloudBlue PC) — chỉ thêm, không bớt."""
    if os.name != "nt": return
    try:
        import ssl
        if getattr(ssl, "_cb_extra", None) is not None: return
        cands = [os.environ.get("SSL_CERT_FILE") or "", r"C:\CloudBluePC\os\cacert.pem"]
        for mod in ("certifi", "pip._vendor.certifi"):
            try: cands.append(__import__(mod, fromlist=["where"]).where())
            except Exception: pass
        extra = [x for x in dict.fromkeys(cands) if x and os.path.isfile(x)]
        ssl._cb_extra = extra
        if not extra: return
        base, keep = ssl._create_default_https_context, {}
        def ctx(*a, **k):
            if a or k or "c" not in keep:
                c = base(*a, **k)
                for x in extra:
                    try: c.load_verify_locations(cafile=x)
                    except Exception: pass
                if a or k: return c
                keep["c"] = c
            return keep["c"]
        ssl._create_default_https_context = ctx
    except Exception: pass
_ssl_ca_extra()

HOME = os.environ.get("BLUE_HOME") or os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HOME, "redroid", "phones.json")
CONF_F = os.path.join(HOME, "cloudphone.conf")
ADB = os.path.join(HOME, "platform-tools", "adb.exe")
os.environ["ADB_LOCAL_TRANSPORT_MAX_PORT"] = "5553"      # adb không tự dò emulator-55xx (LDPlayer hiện trùng máy) — xem panel.py
GRACE_MIN = 30
BOOT_WAIT = 300
SAFE = re.compile(r"^[A-Za-z0-9_.-]+$")
VMDATA = os.path.join(HOME, "vmdata")                     # thư mục RIÊNG từng máy trên Windows (LDPlayer: ảnh / file chia sẻ của máy) — xoá máy là xoá luôn

def _conf():
    c = {}
    try:
        for line in open(CONF_F, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1); c[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError: pass
    return c
CONF = _conf()
def may_chinh(c=None):
    c = CONF if c is None else c
    return str(c.get("MAY_CHINH", "")).strip().lower() in ("1", "true", "yes", "on")
def emu_none(c=None):
    c = CONF if c is None else c
    return str(c.get("EMU", "")).strip().lower() == "none" or may_chinh(c)
try: BOOT_WAIT = max(30, int(float(CONF.get("BOOT_WAIT_S") or BOOT_WAIT)))      # 17/11f: BOOT_WAIT_S trong cloudphone.conf (mặc định 300 giây)
except (TypeError, ValueError): pass
RESERVE = float(CONF.get("WIN_RAM_RESERVE", "4") or 4)          # GB RAM Windows luôn chừa lại
MEMU_DIRS = [CONF.get("MEMU_DIR", ""), os.environ.get("MEMU_DIR", ""), r"C:\Program Files\Microvirt\MEmu", r"D:\Program Files\Microvirt\MEmu",
             r"C:\Microvirt\MEmu", r"D:\Microvirt\MEmu", r"C:\Program Files (x86)\Microvirt\MEmu"]
MEMU = "" if emu_none(CONF) else next((d for d in MEMU_DIRS if d and os.path.isfile(os.path.join(d, "memuc.exe"))), "")
# ---------- LDPlayer 9 (thay MEmu): có ldconsole.exe mà KHÔNG có MEmu, hoặc conf EMU=ld ----------
LD_DIRS = [CONF.get("LD_DIR", ""), r"C:\LDPlayer\LDPlayer9", r"D:\LDPlayer\LDPlayer9", r"C:\Program Files\LDPlayer\LDPlayer9",
           r"C:\leidian\LDPlayer9", r"D:\leidian\LDPlayer9"]
LD = "" if emu_none(CONF) else next((d for d in LD_DIRS if d and os.path.isfile(os.path.join(d, "ldconsole.exe"))), "")
# ---------- MuMu (NetEase, Android 12 / Android 7): MuMuManager.exe / mumu-cli.exe ----------
MUMU_DIRS = [CONF.get("MUMU_DIR", ""), os.environ.get("MUMU_DIR", ""), r"C:\Program Files\Netease\MuMuPlayer-12.0", r"D:\Program Files\Netease\MuMuPlayer-12.0",
             r"C:\Program Files\Netease\MuMu Player 12", r"D:\Program Files\Netease\MuMu Player 12", r"C:\Program Files\Netease\MuMuPlayer",
             r"D:\Program Files\Netease\MuMuPlayer", r"C:\Program Files\MuMuPlayerGlobal-12.0", r"D:\Program Files\MuMuPlayerGlobal-12.0",
             r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0", r"C:\Program Files\Netease\MuMu", r"D:\Program Files\Netease\MuMu"]
MUMU_REL = (r"nx_main\mumu-cli.exe", r"shell\MuMuManager.exe", r"nx_main\MuMuManager.exe", "MuMuManager.exe", "mumu-cli.exe")
MUMU_CACHE = os.path.join(HOME, "redroid", "mumu_dir.txt")      # chỗ cài MuMu dò được lần trước (khỏi dò lại mỗi lệnh)
def _mumu_in(d):
    """File lệnh của MuMu trong thư mục d (tìm cả thư mục con ≤ 3 cấp). Không có → ""."""
    if not d or not os.path.isdir(d): return ""
    for rel in MUMU_REL:
        f = os.path.join(d, rel)
        if os.path.isfile(f): return f
    top = os.path.abspath(d).rstrip("\\/").count(os.sep)
    for root, dirs, files in os.walk(d):
        if root.rstrip("\\/").count(os.sep) - top >= 3: dirs[:] = []
        low = {x.lower(): x for x in files}
        for n in ("mumu-cli.exe", "mumumanager.exe"):
            if n in low: return os.path.join(root, low[n])
    return ""
def _mumu_root(f):
    d = os.path.dirname(f)
    return os.path.dirname(d) if os.path.basename(d).lower() in ("shell", "nx_main") else d
def _reg_dir(v):
    """Thư mục lấy từ 1 giá trị registry: đường dẫn uninstall.exe (có ngoặc kép, có tham số), MuMuPlayer.exe,0 hoặc InstallLocation."""
    v = (v or "").strip()
    if v.startswith('"'): v = v[1:].split('"', 1)[0]
    else:
        m = re.match(r"(.+?\.(?:exe|ico|dll))(?:[\s,].*)?$", v, re.I)
        if m: v = m.group(1)
    v = v.strip().rstrip("\\/")
    if re.search(r"\.(exe|ico|dll)$", v, re.I): v = os.path.dirname(v)
    return v if v and os.path.isdir(v) else ""
def _fixed_drives():
    try:
        k = ctypes.windll.kernel32; m = k.GetLogicalDrives()
        return [chr(65 + i) for i in range(26) if m >> i & 1 and k.GetDriveTypeW(f"{chr(65 + i)}:\\") == 3]
    except Exception: return ["C", "D", "E"]
def _proc_dirs(word):
    """Thư mục của các chương trình ĐANG CHẠY có tên chứa word (MuMu đang mở → biết ngay MuMu cài ở đâu)."""
    out = []
    try:
        k = ctypes.WinDLL("kernel32"); ps = ctypes.WinDLL("psapi"); k.OpenProcess.restype = ctypes.c_void_p
        arr = (ctypes.c_ulong * 8192)(); n = ctypes.c_ulong()
        if not ps.EnumProcesses(arr, ctypes.sizeof(arr), ctypes.byref(n)): return out
        for pid in arr[:n.value // ctypes.sizeof(ctypes.c_ulong)]:
            h = k.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
            if not h: continue
            try:
                buf = ctypes.create_unicode_buffer(1024); sz = ctypes.c_ulong(1024)
                if k.QueryFullProcessImageNameW(ctypes.c_void_p(h), 0, buf, ctypes.byref(sz)) and word in os.path.basename(buf.value).lower():
                    out += [os.path.dirname(buf.value), os.path.dirname(os.path.dirname(buf.value))]
            finally: k.CloseHandle(ctypes.c_void_p(h))
    except Exception: pass
    return out
def _mumu_guess():
    """MuMu cài chỗ khác mặc định: khoá gỡ cài đặt trong registry → chương trình MuMu đang chạy → thư mục Netease/MuMu ở mọi ổ cứng."""
    out = []
    try:
        import winreg
        for hv, base in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                         (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                         (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall")):
            try: k = winreg.OpenKey(hv, base)
            except OSError: continue
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    sub = winreg.EnumKey(k, i); sk = winreg.OpenKey(k, sub)
                    def val(n):
                        try: return str(winreg.QueryValueEx(sk, n)[0] or "")
                        except OSError: return ""
                    if "mumu" not in (sub + " " + val("DisplayName")).lower(): continue
                    for n in ("InstallLocation", "InstallDir", "DisplayIcon", "UninstallString"):
                        d = _reg_dir(val(n))
                        if d: out += [d, os.path.dirname(d)]
                except OSError: continue
    except Exception: pass
    out += _proc_dirs("mumu")
    for dr in _fixed_drives():
        for pat in (r"\Program Files\Netease\*", r"\Program Files (x86)\Netease\*", r"\Netease\*", r"\Program Files\MuMu*",
                    r"\Program Files (x86)\MuMu*", r"\MuMu*", r"\*\MuMu*", r"\*\Netease\*"):
            out += glob.glob(dr + ":" + pat)
    return out
def _find_mumu(deep=True):
    for d in MUMU_DIRS:
        f = _mumu_in(d)
        if f: return _mumu_root(f), f
    try:
        f = _mumu_in(open(MUMU_CACHE, encoding="utf-8").read().strip())
        if f: return _mumu_root(f), f
    except OSError: pass
    if not deep: return "", ""
    seen = set()
    for d in _mumu_guess():
        key = os.path.normcase(os.path.abspath(d))
        if key in seen: continue
        seen.add(key)
        f = _mumu_in(d)
        if f:
            try: open(MUMU_CACHE, "w", encoding="utf-8").write(_mumu_root(f))
            except OSError: pass
            return _mumu_root(f), f
    return "", ""
_E = "none" if emu_none(CONF) else CONF.get("EMU", "").strip().lower()
if _E == "none":
    MUMU, MUMU_CLI = "", ""
    EMU = "none"
    MEMU = ""
else:
    MUMU, MUMU_CLI = _find_mumu(deep=_E == "mumu" or (not _E and not LD and not MEMU))   # máy chủ LDPlayer/MEmu: khỏi dò MuMu sâu
    if _E in ("ld", "mumu", "memu"): EMU = _E
    elif LD and not MEMU and not MUMU: EMU = "ld"
    elif MUMU and not MEMU and not LD: EMU = "mumu"
    else: EMU = "ld" if LD and not MEMU else ("memu" if MEMU else ("mumu" if MUMU else "ld"))
    if EMU == "ld": MEMU = LD                  # các chỗ kiểm tra "có giả lập chưa" dùng chung biến MEMU
    if EMU == "mumu": MEMU = MUMU
EMU_NAME = {"ld": "LDPlayer 9", "mumu": "MuMu", "memu": "MEmu", "none": "Không giả lập (chỉ máy thật)"}[EMU]
# Các bản Android máy chủ này bán (đơn khách chọn bản nào thì tạo bản đó). LDPlayer 9 = Android 9 · EMU=none = "-" (chỉ máy thật).
if EMU == "none":
    ANDROIDS = ["-"]
    DEF_ANDROID = "-"
else:
    ANDROIDS = [x.strip() for x in (CONF.get("ANDROIDS") or {"ld": "9", "mumu": "12,7", "memu": "7"}[EMU]).split(",") if x.strip()]
    DEF_ANDROID = ANDROIDS[0] if ANDROIDS else "9"
MEMU_CODES = {"5": "51", "7": "76", "9": "96"}          # memuc create <mã>: 76 = Android 7.1 64-bit · 96 = Android 9 64-bit
def tpl_name(ver):
    """Máy MẪU cho 1 bản Android (admin tạo tay 1 lần trong giả lập, đặt tên tpl_a12 / tpl_a7…) → máy khách được NHÂN BẢN từ máy mẫu."""
    return CONF.get(f"TPL_A{ver}", f"tpl_a{ver}")
def norm_android(v):
    v = str(v or "").strip().split(".")[0]
    if EMU == "ld": return "9"
    return v if v in ANDROIDS else DEF_ANDROID
NOWIN = 0x08000000

def run(args, timeout=180, text=True):
    """Chạy lệnh, ghi kết quả ra FILE tạm (không dùng pipe): memuc hay để lại tiến trình con giữ pipe → Python chờ mãi
       dù đã quá giờ (khoá MEmu bị giữ hàng chục phút, đơn khách bị huỷ). Quá giờ → tắt cả cây tiến trình, trả về ngay."""
    import tempfile
    args = [str(x) for x in args]
    with tempfile.TemporaryFile() as fo, tempfile.TemporaryFile() as fe:
        try: p = subprocess.Popen(args, stdout=fo, stderr=fe, stdin=subprocess.DEVNULL, creationflags=NOWIN)
        except OSError as e:
            if getattr(e, "winerror", 0) == 206:      # 30/12r3: Windows chỉ nhận dòng lệnh ≤ 32.767 ký tự — trước đây hỏng mà không ai biết
                print(f"   ⚠ LỆNH QUÁ DÀI ({sum(len(x) + 3 for x in args)} ký tự), Windows từ chối: {' '.join(args)[:90]}…", flush=True)
            return subprocess.CompletedProcess(args, 127, "", str(e))
        try: code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            tree = ["/T"] if args[0].lower().endswith(("memuc.exe", "ldconsole.exe")) else []      # adb: KHÔNG /T (adb server có thể là "con" → chết theo)
            subprocess.run(["taskkill", "/PID", str(p.pid)] + tree + ["/F"], capture_output=True, creationflags=NOWIN)
            try: p.wait(timeout=10)
            except subprocess.TimeoutExpired: pass
            code = 124
        fo.seek(0); fe.seek(0); out, err = fo.read(), fe.read()
    if text: out, err = out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
    if code == 124: err = (err or "") + ("timeout" if text else b"timeout")
    return subprocess.CompletedProcess(args, code, out, err)
LONG_F = os.path.join(HOME, "redroid", "memuc_long.flag")
_LONG_OPS = ("clone", "create", "import", "export")
def _long_mark(on):
    """Đánh dấu "đang chạy lệnh MEmu DÀI" (nhân bản / tạo máy, có thể vài phút) → chương trình khác chờ, không coi là treo."""
    try:
        if on: open(LONG_F, "w").write(str(os.getpid()))
        elif open(LONG_F).read().strip() == str(os.getpid()): os.remove(LONG_F)
    except OSError: pass
def _long_busy():
    try:
        pid = open(LONG_F).read().strip()
        return pid.isdigit() and int(pid) != os.getpid() and _pid_alive(pid) and time.time() - os.path.getmtime(LONG_F) < 960
    except OSError: return False
MUMU_CLONE_T = 900          # 15/11: giây tối đa cho 1 lần MuMu nhân bản máy mẫu (máy chủ bận có thể mất nhiều phút)
def _lock_touch(name):
    """15/11: đang giữ khoá LÂU hợp lệ (nhân bản máy mẫu) → làm mới giờ file khoá để lệnh khác thấy khoá còn mới thì CHỜ, không coi là treo."""
    f = os.path.join(HOME, "redroid", name + ".lock")
    try:
        if open(f).read().strip() == str(os.getpid()): os.utime(f, None)
    except OSError: pass
UNSTICK_AGE = 300 if EMU == "mumu" else 420     # khoá giữ CHƯA quá chừng này giây = chương trình giữ khoá còn đang làm việc (mọi lệnh giả lập có giờ chặn riêng trong run())
def _unstick_memuc():
    """Khoá memuc bị giữ quá lâu (1 lệnh memuc treo) → tắt các memuc.exe đang treo + gỡ khoá, để đơn khách không bị huỷ.
       KHÔNG tắt chương trình giữ khoá khi khoá còn MỚI (< UNSTICK_AGE): 12/11 win3 nhiều khách mở máy ngủ cùng lúc → lệnh chờ lâu
       tắt luôn lệnh đang bật máy dở ("mã 1", "lệnh MEmu bị treo") → máy nào cũng bật lỗi. Khoá mới → chỉ chờ tiếp."""
    if _long_busy():          # đang nhân bản / tạo máy cho khách (hợp lệ, vài phút) → CHỜ, không tắt (tắt giữa chừng = máy hỏng + đơn lỗi)
        t0 = time.time()
        while _long_busy() and time.time() - t0 < 600: time.sleep(3)
        return
    try:
        if time.time() - os.path.getmtime(os.path.join(HOME, "redroid", "memuc.lock")) < UNSTICK_AGE: return
    except OSError: return                                # không còn khoá → không có gì để gỡ
    run(["powershell", "-NoProfile", "-Command",
         "Get-CimInstance Win32_Process | Where-Object { $_.Name -in 'memuc.exe','ldconsole.exe' } | Where-Object { $_.CreationDate -lt (Get-Date).AddSeconds(-45) } | "
         "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"], 60)
    # chương trình đang GIỮ khoá (vd connect-all cũ treo từ lâu) → tắt nó; Windows không cho xoá file khoá khi nó còn mở
    lf = os.path.join(HOME, "redroid", "memuc.lock")
    try:
        pid = open(lf).read().strip()
        if pid.isdigit() and int(pid) != os.getpid():
            subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True, creationflags=NOWIN)
    except OSError: pass
    time.sleep(2)
    try: os.remove(lf)
    except OSError: pass
    print("   (lệnh MEmu bị treo → đã gỡ, làm tiếp)", flush=True)
def _ld_cfgfile(i): return os.path.join(LD, "vms", "config", f"leidian{int(i)}.config")
def ld_cfg(i, **kv):
    """Ghi thẳng file cài đặt máy LDPlayer (chỉ khi máy đang TẮT): luôn bật ADB nội bộ + root (không có → adb 'offline')."""
    f = _ld_cfgfile(i)
    try: d = json.load(open(f, encoding="utf-8-sig"))
    except Exception: d = {}
    d.update({"basicSettings.adbDebug": 1, "basicSettings.rootMode": True}); d.update(kv)
    try:
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w", encoding="utf-8") as fo: json.dump(d, fo, ensure_ascii=False, indent=4)
    except OSError: pass
LD_SHARE_KEYS = ("statusSettings.sharedPictures", "statusSettings.sharedMisc", "statusSettings.sharedApplications")
def _ld_share_kv(i, name):
    """LDPlayer: thư mục chia sẻ của máy (Pictures / Misc / Applications — Android thấy ở /sdcard/Pictures…) → thư mục RIÊNG
       vmdata/TÊN/… của đúng máy đó. Mặc định MỌI máy dùng chung Documents/XuanZhi9/… → khách này thấy ảnh / file của khách kia."""
    if not _vmname_ok(name): return {}
    try: d = json.load(open(_ld_cfgfile(i), encoding="utf-8-sig"))
    except Exception: d = {}
    keys = [k for k, v in d.items() if "shared" in k.lower() and isinstance(v, str)] or list(LD_SHARE_KEYS)
    out = {}
    for k in keys:
        sub = re.sub(r"(?i)^.*shared", "", k.split(".")[-1]) or "Misc"
        p = os.path.join(_vmdir(name), sub)
        try: os.makedirs(p, exist_ok=True)
        except OSError: continue
        out[k] = p.replace("\\", "/")
    return out
def _vmname_ok(name):
    """Tên máy dùng làm tên thư mục được: chữ/số đứng đầu, không chấm/cách cuối (Windows bỏ chấm cuối → 2 tên trùng 1 thư mục)."""
    return bool(name) and bool(re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$", str(name))) and not str(name).endswith(".")
def _vmdir(name): return os.path.join(VMDATA, str(name).lower())          # Windows không phân biệt hoa thường → luôn chữ thường
def _vmdata_rm(name):
    """Máy bị xoá → xoá luôn thư mục riêng của máy (ảnh / file chia sẻ của khách đi theo máy, không để sót cho máy sau)."""
    if not _vmname_ok(name): return
    root = os.path.realpath(VMDATA); p = os.path.realpath(_vmdir(name))
    if os.path.dirname(p) != root or not os.path.isdir(p): return            # chỉ đúng 1 thư mục con trực tiếp của vmdata
    shutil.rmtree(p, ignore_errors=True)
def _forget_files(name):
    """14/11: máy đã xoá hẳn → xoá luôn mọi dấu vết nhỏ của nó trên máy chủ (dấu cài app sẵn, lịch chống kẹt / bật lỗi, suất khởi động)."""
    d = os.path.join(HOME, "redroid")
    for fn in os.listdir(d) if os.path.isdir(d) else []:
        if fn.startswith(f"pre_{name}_") and fn.endswith(".ok"):
            try: os.remove(os.path.join(d, fn))
            except OSError: pass
    for f in (os.path.join(d, "heal.json"), os.path.join(d, "startfail.json")):
        try:
            j = json.load(open(f, encoding="utf-8"))
            if isinstance(j, dict) and j.pop(name, None) is not None: json.dump(j, open(f, "w", encoding="utf-8"))
        except Exception: pass
    try: _boot_done(name)
    except Exception: pass
    try:
        vc = _vpnctl()
        if vc: vc.bo(HOME, name)
    except Exception: pass
def _vmdata_rm_if_gone(name):
    """Chỉ xoá thư mục riêng khi đọc được danh sách máy và CHẮC CHẮN không còn máy nào tên đó."""
    if not _vmname_ok(name): return
    v = vms_sure()
    if v and not any(str(x["name"]).lower() == str(name).lower() for x in v.values()): _vmdata_rm(name)
def _ldrun(args, timeout):
    return run([os.path.join(LD, "ldconsole.exe")] + [str(x) for x in args], timeout)
def _ldlist():
    r = _ldrun(["list2"], 60); out = {}
    for ln in (r.stdout or "").splitlines():
        q = ln.strip().split(",")
        if len(q) >= 5 and q[0].isdigit() and int(q[0]) < 99999:      # 99999 = trình quản lý nhiều máy, không phải máy
            out[int(q[0])] = {"name": q[1].strip(), "running": q[4].strip() == "1", "pid": q[5] if len(q) > 5 else "-1"}
    return out
def _ok(out=""): return subprocess.CompletedProcess([], 0, out, "")
def _ld(a, timeout):
    """Dịch lệnh memuc → ldconsole (LDPlayer 9). Trả kết quả GIỐNG memuc để phần còn lại của tool dùng y nguyên."""
    a = [str(x) for x in a]; c = a[0]
    def ix(): return a[a.index("-i") + 1] if "-i" in a else "0"
    if c == "listvms":
        L = _ldlist(); run_only = "--running" in a
        return _ok("\n".join(f"{i},{x['name']},0,{1 if x['running'] else 0},{x['pid']}" for i, x in sorted(L.items()) if x["running"] or not run_only))
    if c == "ensurebase":
        # 17/11a: LDPlayer vừa cài không có máy nào — list2 chỉ ra dòng "99999,…" (màn hình máy tính, không phải máy). Phần còn lại của tool
        # coi danh sách rỗng là "chưa đọc được" (an toàn cho lệnh xoá) nên không tạo được máy nào. CHỈ khi CHẮC LDPlayer trống (list2 chạy
        # được, không có máy, có dòng 99999 hoặc thư mục vms không có leidianN) mới tạo máy gốc tên LDPlayer. Không chắc → báo lỗi, không tạo.
        r = _ldrun(["list2"], 60)
        lines = [ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip()]
        if any(re.match(r"^\d+,", ln) and not ln.startswith("99999,") for ln in lines): return _ok("LDBASE co")
        desk = any(ln.startswith("99999,") for ln in lines)
        try: dirs = [d for d in os.listdir(os.path.join(LD, "vms")) if re.fullmatch(r"leidian\d+", d)]
        except OSError: dirs = None
        if r.returncode not in (0, None) or not (desk or dirs == []):
            return subprocess.CompletedProcess([], 1, r.stdout, ((r.stderr or "").strip() + " chưa chắc LDPlayer trống (lệnh list2 lỗi / không trả lời)").strip())
        r2 = _ldrun(["add", "--name", "LDPlayer"], timeout)
        for _ in range(20):
            if _ldlist(): return _ok("LDBASE da_tao")
            time.sleep(2)
        return subprocess.CompletedProcess([], 1, r2.stdout, ((r2.stderr or "").strip() + " LDPlayer không tạo được máy gốc").strip())
    if c == "create":
        before = set(_ldlist()); tmp = f"new_{int(time.time())}"
        r = _ldrun(["add", "--name", tmp], timeout)
        new = sorted(set(_ldlist()) - before)
        if not new: return subprocess.CompletedProcess([], 1, r.stdout, (r.stderr or "") + " LDPlayer không tạo được máy")
        ld_cfg(new[-1]); return _ok(f"index: {new[-1]}")
    if c == "rename": return _ldrun(["rename", "--index", ix(), "--title", a[-1]], timeout)
    if c == "start":
        cur = _ldlist().get(int(ix())) or {}
        if not cur.get("running"): ld_cfg(ix(), **_ld_share_kv(ix(), cur.get("name")))      # thư mục chia sẻ RIÊNG của máy này
        r = _ldrun(["launch", "--index", ix()], timeout); time.sleep(3)
        if not (_ldlist().get(int(ix())) or {}).get("running"): time.sleep(10)
        if not (_ldlist().get(int(ix())) or {}).get("running"): return subprocess.CompletedProcess([], 1, r.stdout, "start vm failed")
        return _ok("start ok")
    if c == "stop":
        r = _ldrun(["quit", "--index", ix()], timeout)
        for _ in range(20):
            if not (_ldlist().get(int(ix())) or {}).get("running"): break
            time.sleep(2)
        return _ok("stop ok")
    if c == "stopall": return _ldrun(["quitall"], timeout)
    if c == "remove":
        r = _ldrun(["remove", "--index", ix()], timeout)
        return _ok("remove ok") if int(ix()) not in _ldlist() else subprocess.CompletedProcess([], 1, r.stdout, "remove failed")
    if c == "setconfigex":
        k, v = a[-2], a[-1]
        if k == "memory": return _ldrun(["modify", "--index", ix(), "--memory", v], timeout)
        if k == "cpus": return _ldrun(["modify", "--index", ix(), "--cpu", v], timeout)
        if k == "enable_su": return _ldrun(["modify", "--index", ix(), "--root", "1"], timeout)
        if k == "fps": return _ldrun(["globalsetting", "--fps", CONF.get("LD_FPS", "60"), "--audio", "0"], timeout)   # FPS của LDPlayer là CHUNG mọi máy → giữ 60 (kéo/lướt mượt)
        return _ok()                                                     # chế độ vẽ, gmem… LDPlayer không có → bỏ qua
    if c == "getconfigex":
        k = a[-1]
        if k == "cpus":
            try: return _ok("Value: " + str(json.load(open(_ld_cfgfile(ix()), encoding="utf-8-sig")).get("advancedSettings.cpuCount", "?")))
            except Exception: return _ok("Value: ?")
        return _ok("Value: 1")
    return _ok()
# ---------------- MuMu: dịch lệnh memuc → MuMuManager / mumu-cli ----------------
def _mumurun(args, timeout): return run([MUMU_CLI] + [str(x) for x in args], timeout)
def _mumu_json(txt):
    txt = (txt or "").strip()
    i = min([k for k in (txt.find("{"), txt.find("[")) if k >= 0] or [-1])
    if i < 0: return None
    try: return json.loads(txt[i:])
    except Exception:
        try: return json.loads(txt[i:txt.rfind("}") + 1])
        except Exception: return None
_MUMU_INFO = {"t": 0, "v": {}}
def _mumu_info(fresh=True):
    if not fresh and time.time() - _MUMU_INFO["t"] < 5: return _MUMU_INFO["v"]
    j = _mumu_json(_mumurun(["info", "-v", "all"], 60).stdout) or {}
    if isinstance(j, dict) and ("index" in j or "name" in j) and not any(isinstance(v, dict) for v in j.values()): j = {str(j.get("index", 0)): j}
    out = {}
    for k, v in (j.items() if isinstance(j, dict) else enumerate(j or [])):
        if isinstance(v, dict):
            ix = str(v.get("index", k))
            if ix.isdigit(): out[int(ix)] = v
    _MUMU_INFO.update(t=time.time(), v=out)
    return out
def _mumu_major(v): return str((v or {}).get("android_version") or "").split(".")[0].strip()     # "15.0" → "15"
def _mumu_running(v): return bool(v.get("is_process_started") or v.get("is_android_started") or str(v.get("player_state", "")).startswith("start"))
def _mumu_list(): return {i: {"name": str(v.get("name", "")), "running": _mumu_running(v), "pid": v.get("pid", -1)} for i, v in _mumu_info().items()}
_MUMU_KEYS = {}
_MUMU_MODE_KEYS = ("performance_mode", "resolution_mode")
def _mumu_all(idx):
    """Mọi cài đặt HIỆN TẠI của 1 máy MuMu (đọc mới, không dùng bộ nhớ đệm) → dict ({} nếu không đọc được)."""
    j = _mumu_json(_mumurun(["setting", "-v", str(idx), "-a"], 60).stdout)
    if not isinstance(j, dict) or not j: j = _mumu_json(_mumurun(["setting", "--vmindex", str(idx), "--all"], 60).stdout)
    return j if isinstance(j, dict) else {}
def _fnum(x):
    try: return float(str(x).strip())
    except (TypeError, ValueError): return None
def _mumu_hw_eff(allk):
    """(nhân, RAM GB, chế độ) máy MuMu SẼ CHẠY: vm_cpu / vm_mem nếu MuMu có 2 khoá đó, không thì số của chế độ đang chọn."""
    mode = str(allk.get("performance_mode", "")).strip()
    c, m = _fnum(allk.get("vm_cpu")), _fnum(allk.get("vm_mem"))
    if c is None and mode: c = _fnum(allk.get(f"performance_cpu.{mode}"))
    if m is None and mode: m = _fnum(allk.get(f"performance_mem.{mode}"))
    return c, m, mode
def _mumu_hw_ok(allk, cpu, mem):
    c, m, _ = _mumu_hw_eff(allk)
    return c is not None and m is not None and int(round(c)) == int(cpu) and abs(m - float(mem)) < 0.01
def _mumu_hw(idx, cpu, mem):
    """Đặt nhân + RAM THẬT cho 1 máy MuMu (máy phải TẮT) rồi ĐỌC LẠI kiểm tra → (ok, chữ). Thử lần lượt tới khi đúng:
       ① số custom trước, chế độ custom sau · ② đổi chế độ qua middle rồi về custom · ③ ghi thẳng vm_cpu / vm_mem."""
    idx = str(idx); cpu = int(cpu); mem = float(mem)
    _MUMU_KEYS.pop(idx, None)
    allk = _mumu_all(idx)
    if not allk: return False, "không đọc được cài đặt MuMu của máy này"
    if _mumu_hw_ok(allk, cpu, mem): return True, f"đã đúng {cpu} nhân · {mem:g}GB"
    cv, mv = str(cpu), f"{mem:.6f}"
    tries = (("custom trước, chế độ sau", [("performance_cpu.custom", cv), ("performance_mem.custom", mv), ("performance_mode", "custom")]),
             ("đổi chế độ qua lại", [("performance_mode", "middle"), ("performance_mode", "custom")]),
             ("ghi thẳng vm_cpu/vm_mem", [("vm_cpu", cv), ("vm_mem", f"{mem:g}")]))
    done = []
    for name, kv in tries:
        kv = [(k, v) for k, v in kv if k in allk]
        if not kv: continue
        for k, v in kv:
            r = _mumurun(["setting", "-v", idx, "-k", k, "-val", v], 60)
            o = ((r.stdout or "") + (r.stderr or "")).lower()
            if r.returncode not in (0, None) or "error" in o or "invalid" in o:
                _mumurun(["setting", "--vmindex", idx, "--key", k, "--value", v], 60)
        done.append(name)
        allk = _mumu_all(idx) or allk
        if _mumu_hw_ok(allk, cpu, mem): return True, f"đã đặt {cpu} nhân · {mem:g}GB ({name})"
    c, m, mode = _mumu_hw_eff(allk)
    return False, f"MuMu vẫn ghi {c if c is None else int(c)} nhân · {m}GB (chế độ {mode or '?'}) sau khi thử: {', '.join(done) or 'không có khoá nào'}"
def _mumu_set(idx, kv):
    """Ghi cài đặt máy MuMu (máy phải đang TẮT). Tự dò tên khoá (MuMu đổi tên khoá theo bản)."""
    if idx not in _MUMU_KEYS:
        _MUMU_KEYS[idx] = _mumu_json(_mumurun(["setting", "-v", idx, "-a"], 60).stdout) or _mumu_json(_mumurun(["setting", "--vmindex", idx, "--all"], 60).stdout) or {}
    allk = _MUMU_KEYS[idx] if isinstance(_MUMU_KEYS[idx], dict) else {}
    def pick(*names):
        for n in names:
            if n in allk: return n
        for n in names:
            hit = [k for k in allk if k.startswith(n)]
            if hit: return sorted(hit, key=len)[0]
        return names[0]
    want = []
    for k, v in kv.items():
        if k == "cpu": want += [(pick("performance_mode"), "custom"), (pick("performance_cpu.custom", "performance_cpu"), str(v))]
        elif k == "mem": want += [(pick("performance_mode"), "custom"), (pick("performance_mem.custom", "performance_mem"), f"{float(v):.6f}")]
        elif k == "res":
            w, h, d = v
            want += [(pick("resolution_mode"), "custom"), (pick("resolution_width.custom", "resolution_width"), str(w)),
                     (pick("resolution_height.custom", "resolution_height"), str(h)), (pick("resolution_dpi.custom", "resolution_dpi"), str(d))]
        elif k == "root": want.append((pick("root_permission"), "true"))
        elif k == "fps": want.append((pick("max_frame_rate"), str(v)))
        else: want.append((k, str(v)))
    # CHẾ ĐỘ ghi SAU CÙNG: MuMu chép số của chế độ (custom/middle…) sang cấu hình máy ảo (vm_cpu / vm_mem) lúc ĐẶT CHẾ ĐỘ.
    # Ghi chế độ trước rồi mới ghi số "custom" → máy ảo giữ số custom CŨ (mặc định 4 nhân · 6GB) — lỗi "mua 16GB ra 6GB" 09/11.
    want = [x for x in want if x[0] not in _MUMU_MODE_KEYS] + [x for x in want if x[0] in _MUMU_MODE_KEYS]
    seen = set()
    for k, v in want:
        if k in seen or (allk and k not in allk and k not in ("performance_mode", "resolution_mode")): continue
        seen.add(k)
        r = _mumurun(["setting", "-v", idx, "-k", k, "-val", v], 60)
        o = ((r.stdout or "") + (r.stderr or "")).lower()
        if r.returncode not in (0, None) or "error" in o or "invalid" in o:
            _mumurun(["setting", "--vmindex", idx, "--key", k, "--value", v], 60)
# ---- MuMu: bật / tắt 1 máy mà KHÔNG giữ khoá memuc lúc chờ máy lên / xuống (12/11: giữ khoá cả phút → lệnh khác chờ quá lâu) ----
MUMU_START_WAIT = 60        # giây chờ máy MuMu hiện "đang chạy" sau lệnh launch (máy chủ bận có thể quá 30 giây)
MUMU_POLL = 3               # giây giữa 2 lần xem máy đã lên chưa
MUMU_MAIN_SETTLE = 20       # giây chờ MuMuNxMain vừa mở lại nhận lệnh
MUMU_MAIN_F = os.path.join(HOME, "redroid", "mumu_main_fix.txt")      # lúc mở lại MuMuNxMain gần nhất
MUMU_MAIN_FIX = CONF.get("MUMU_MAIN_FIX", "1").strip() != "0"         # 0 = không tự mở lại chương trình chính của MuMu
def _mumu_locked(fn, wait=240, long_op=False):
    """fn() trong khoá memuc (lệnh MuMu không chạy chồng). Chờ lâu → _unstick_memuc (khoá mới thì chỉ chờ tiếp) → chờ thêm.
       long_op (16/11e — nhân bản máy mẫu, vài phút): máy khách đang khởi động lại (đã tắt, chưa bật) → trả khoá, chờ máy đó được bật
       rồi mới nhân bản (tối đa CYC_WAIT giây) — không để máy khách nằm tắt suốt lúc nhân bản."""
    t0 = time.time(); t_c = time.time(); lk = None; said = False
    while lk is None:
        lk = _Lock("memuc", wait=wait)
        try: lk.__enter__()
        except RuntimeError:
            lk = None
            if _long_busy() and time.time() - t0 < MUMU_CLONE_T + 600: continue     # 15/11: lệnh khác đang NHÂN BẢN máy cho khách → chờ tiếp
            _unstick_memuc(); lk = _Lock("memuc", wait=240); lk.__enter__()
        if long_op and time.time() - t_c < CYC_WAIT and _cyc_busy():
            lk.__exit__(); lk = None
            if not said: print("   (máy khách đang khởi động lại → chờ máy đó bật xong rồi mới nhân bản)", flush=True); said = True
            time.sleep(2)
    try: return fn()
    finally: lk.__exit__()
def _mumu_do(args, timeout, why=""):
    """15/11: lệnh MuMu đi qua chương trình chính (xoá máy, đổi tên…). Chương trình chính kẹt ("mainnx request failed") → mở lại nó
       rồi gửi lại lệnh 1 lần. Trước 15/11 chỉ bật / tắt máy có bước này → tạo máy (đổi Android) / xoá máy lỗi mãi tới khi admin mở lại MuMu."""
    r = _mumurun(args, timeout)
    if _mumu_main_bad(r) and _mumu_main_fix(why or str(args[0])): r = _mumurun(args, timeout)
    return r
def _mumu_stable(tries=6, gap=2.0):
    """15/11: danh sách máy MuMu đọc 2 LẦN LIỀN GIỐNG NHAU. MuMu đang xoá / nhân bản máy khác thì 1 lần đọc có thể THIẾU máy
       → máy đang có bị tưởng là "máy mới" → tạo máy báo lỗi oan. Mãi không ổn định → trả lần đọc đủ máy nhất."""
    prev = None; best = {}
    for k in range(tries):
        cur = _mumu_list()
        if cur and len(cur) > len(best): best = cur
        if cur and prev and set(cur) == set(prev) and all(cur[i]["name"] == prev[i]["name"] for i in cur): return cur
        prev = cur
        if k < tries - 1: time.sleep(gap)
    return best
def _mumu_out_err(r):
    """Lỗi MuMu ghi trong kết quả lệnh (errcode khác 0 đầu tiên, kể cả nằm trong khối con) — không có → ''."""
    o = ((r.stdout or "") + " " + (r.stderr or "")) if r is not None else ""
    for m in re.finditer(r'"errcode"\s*:\s*(-?\d+)', o):
        if int(m.group(1)) == 0: continue
        e = re.search(r'"errmsg"\s*:\s*"([^"]*)"', o[m.end():m.end() + 300])
        return (f"mã {m.group(1)}" + (f" · {e.group(1)}" if e and e.group(1) else ""))[:160]
    return ""
def _mumu_out_new(r):
    """Số máy MỚI mà MuMu ghi trong kết quả create / clone, dạng {"7": {"errcode": 0, …}} → [7]. Kết quả không có dạng đó → []."""
    j = _mumu_json((r.stdout or "") if r is not None else "")
    out = []
    if isinstance(j, dict):
        for k, v in j.items():
            try:
                if str(k).isdigit() and isinstance(v, dict) and int(v.get("errcode", 0) or 0) == 0: out.append(int(k))
            except (TypeError, ValueError): pass
    return out
def _fail_reason(r):
    """1 dòng ngắn: vì sao tạo máy lỗi. In ở dòng CUỐI của lệnh create → cloudphoned gửi nguyên vào Telegram cho admin (trước 15/11 tin
       Telegram chỉ thấy danh sách máy, mất hẳn lý do thật)."""
    o = ((r.stdout or "") + " " + (r.stderr or "")) if r is not None else ""
    if EMU == "mumu":
        e = _mumu_out_err(r)
        if _mumu_main_bad(r):
            return (f"chương trình chính MuMu (MuMuNxMain) không trả lời [{e or 'mainnx request failed'}] — "
                    + ("đã tự mở lại 1 lần mà chưa được, đơn sẽ được tạo lại sau" if "đã mở lại MuMuNxMain" in o else "CHƯA tự mở lại (xem MUMU_MAIN_FIX), đơn sẽ được tạo lại sau"))
        if e: return "MuMu báo " + e
    m = re.search(r"(chưa có máy mẫu[^|]*|không đọc được danh sách[^|]*|MuMu tạo ra Android[^|]*|không tạo được đúng 1 máy[^|·]*|không có sẵn Android[^|]*)", o)
    if m: return m.group(1).strip()[:170]
    if r is not None and r.returncode == 124: return "lệnh tạo máy của giả lập quá giờ (máy chủ đang rất bận)"
    return (o.strip().splitlines() or ["không rõ"])[-1].strip()[-170:]
def _mumu_is_on(idx):
    return bool((_mumu_locked(_mumu_list).get(int(idx)) or {}).get("running"))
def _mumu_main_bad(r):
    """Lệnh MuMu báo {"errcode": -502, "errmsg": "mainnx request failed"}: chương trình chính MuMuNxMain treo / không chạy
       → không bật / tắt được máy nào (12/11 win3: 15 máy ngủ không bật lại được)."""
    o = ((r.stdout or "") + " " + (r.stderr or "")) if r is not None else ""
    return "mainnx" in o.lower() or bool(re.search(r'errcode"?\s*[:=]\s*-502\b', o))
def _mumu_main_up(exe):
    """Mở MuMuNxMain tách khỏi phonectl (phonectl thoát / nhóm tiến trình bị tắt thì MuMu vẫn chạy)."""
    for fl in (0x00000008 | 0x00000200 | 0x01000000, 0x00000008 | 0x00000200):     # DETACHED | NEW_PROCESS_GROUP | BREAKAWAY_FROM_JOB
        try:
            subprocess.Popen([exe], cwd=os.path.dirname(exe), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=fl, close_fds=True); return True
        except OSError: continue
    return False
def _mumu_main_fix(why=""):
    """MuMuNxMain không trả lời → tắt nó rồi mở lại (máy khách đang chạy là tiến trình riêng MuMuNxDevice / MuMuVMMHeadless,
       không tắt theo). Nhiều lệnh cùng gặp lỗi → chỉ 1 lệnh mở lại; 3 phút tối đa 1 lần. True = vừa mở lại / lệnh khác vừa mở lại."""
    exe = os.path.join(MUMU or "", "nx_main", "MuMuNxMain.exe")
    if not MUMU_MAIN_FIX or EMU != "mumu" or not os.path.isfile(exe): return False
    try: lk = _Lock("mumu_main", wait=120); lk.__enter__()
    except RuntimeError: return False
    try:
        try: last = float(open(MUMU_MAIN_F).read().strip() or 0)
        except (OSError, ValueError): last = 0.0
        if time.time() - last < 180: return True
        print(f"   ({EMU_NAME}: chương trình chính không trả lời{' khi ' + why if why else ''} → mở lại MuMuNxMain)", flush=True)
        subprocess.run(["taskkill", "/IM", "MuMuNxMain.exe", "/F"], capture_output=True, creationflags=NOWIN)
        time.sleep(3)
        if _WIN and PRIV_GUARD and not _is_admin():     # 17/11e2: còn MuMuNxMain chạy quyền Admin (lệnh này quyền thường không tắt được)
            for _k in range(3):
                left = [p for p in _img_pids(("mumunxmain.exe",)) if _elev(p) is not False]
                if not left: break
                time.sleep(2)
            if left:
                try: open(MUMU_MAIN_F, "w").write(str(time.time()))
                except OSError: pass
                print("   (không tắt được MuMuNxMain — nó chạy quyền Admin còn lệnh này thì không → KHÔNG mở thêm bản thứ 2 (sẽ lẫn quyền, "
                      "không bật được máy nào). Chạy lệnh bằng Terminal (Admin))", flush=True)
                return False
        up = _mumu_main_up(exe)
        try: open(MUMU_MAIN_F, "w").write(str(time.time()))
        except OSError: pass
        time.sleep(MUMU_MAIN_SETTLE)                       # chương trình chính cần ~10–20 giây mới nhận lệnh
        return up
    finally: lk.__exit__()
# 16/11 — KHÁCH TỰ ĐỔI FPS (web / app gọi cloudphone_set_fps → ô fps của cloud_phones). Giả lập chỉ cho ghi "khung/giây tối đa" lúc máy
# TẮT → mỗi lần BẬT máy (start / restart / wake / tự bật lại sau khi văng) đọc FPS khách đang chọn rồi ghi TRƯỚC khi bật.
# Hình phát ra thì đổi ngay ở lần mở máy kế (bluestream đọc ô fps mỗi lần mở); FPS TRONG game đổi sau lần khởi động lại máy.
_FPS_FORCE = {}            # số máy → FPS chính lệnh này vừa đặt (reconfig) — ưu tiên hơn web
def _fps_wanted(idx):
    """(tên máy, FPS khách đang chọn) của máy MuMu số idx · None nếu không phải máy khách cp_… / không biết FPS.
       Đọc web tối đa 6 giây (gọi NGOÀI khoá memuc); không đọc được → theo phones.json. Web khác phones.json → ghi lại phones.json."""
    try:
        if EMU != "mumu": return None
        i = int(idx); st = load()
        p = next((x for x in st["phones"] if str(x.get("idx", "")) == str(i) and str(x.get("name", "")).startswith("cp_")), None)
        if not p: return None
        nm = p["name"]
        if i in _FPS_FORCE: return nm, clamp_fps(_FPS_FORCE[i])
        fps = None
        try:
            import urllib.parse
            rows = _sb_get("cloud_phones?select=fps&container=eq." + urllib.parse.quote(nm)
                           + "&status=in.(active,expired,pending,creating)&order=created_at.desc&limit=1", timeout=6) or []
            if rows and rows[0].get("fps"): fps = clamp_fps(rows[0]["fps"])
        except Exception: pass
        if fps is None: return (nm, clamp_fps(p["fps"])) if p.get("fps") else None
        if not p.get("fps") or clamp_fps(p["fps"]) != fps:
            st = load(); q = rec(nm, st)
            if q: q["fps"] = fps; save(st)
        return nm, fps
    except Exception: return None
def _mumu_start(idx, timeout, locked=False):
    """Bật 1 máy MuMu: khoá memuc CHỈ lúc ghi cài đặt + gửi lệnh launch; chờ máy lên (≤ MUMU_START_WAIT giây) ở NGOÀI khoá.
       MuMu báo mainnx → mở lại chương trình chính rồi gửi launch thêm 1 lần. locked=True: đang trong khoá (gọi từ _mumu)."""
    idx = str(idx)
    want = None if locked else _fps_wanted(idx)           # (tên máy, FPS khách chọn) — đọc web ở NGOÀI khoá
    def launch():
        v = _mumu_list().get(int(idx)) or {}
        if v.get("running"): return None
        fps = want[1] if want and want[0] == str(v.get("name", "")) else None      # đúng máy đó (số máy không bị đổi giữa chừng) mới ghi
        if MUMU_PERF or fps or MUMU_RENDERER or GFX_DX_AFTER:
            try: _mumu_perf(idx, fps, str(v.get("name", "")))   # giữ app chạy nền / không tự hạ FPS / card rời / FPS khách chọn — ghi lúc máy đang tắt
            except Exception: pass
        return _mumurun(["control", "-v", idx, "launch"], timeout)
    if locked:                                            # đường cũ (trong khoá): gửi lệnh rồi chờ ngắn trong khoá
        r = launch()
        if r is None: return _ok("start ok")
        for _ in range(15):
            if (_mumu_list().get(int(idx)) or {}).get("running"): return _ok("start ok")
            time.sleep(2)
        return subprocess.CompletedProcess([], 1, r.stdout, (r.stderr or "") + " start vm failed")
    r = _mumu_locked(launch)
    if r is None: _cyc_clear(); return _ok("start ok (đã chạy sẵn)")
    if _mumu_main_bad(r) and _mumu_main_fix(f"bật máy #{idx}"):
        r = _mumu_locked(launch)
        if r is None: _cyc_clear(); return _ok("start ok")
    _cyc_clear()                                          # 16/11e: đã gửi lệnh bật → lệnh nhân bản đang nhường được chạy tiếp
    t0 = time.time()
    while time.time() - t0 < MUMU_START_WAIT:
        time.sleep(MUMU_POLL)
        if _mumu_is_on(idx): return _ok("start ok")
    return subprocess.CompletedProcess([], 1, r.stdout, (r.stderr or "") + " start vm failed")
def _mumu_stop(idx, timeout, locked=False):
    """Tắt 1 máy MuMu: khoá memuc chỉ lúc gửi lệnh shutdown; chờ máy tắt (≤ 40 giây) ở ngoài khoá. MuMu báo mainnx → mở lại rồi gửi lại."""
    idx = str(idx)
    def shut():
        _stop_marks(idx)                                  # 16/11e: dấu "đang khởi động lại" ghi đúng lúc tắt thật
        _guest_sync(idx)                                  # 16/11k2: Android ghi hết dữ liệu xuống đĩa rồi mới tắt ngang
        return _mumurun(["control", "-v", idx, "shutdown"], timeout)
    if locked:
        shut()
        for _ in range(20):
            if not (_mumu_list().get(int(idx)) or {}).get("running"): break
            time.sleep(2)
        return _ok("stop ok")
    r = _mumu_locked(shut)
    if _mumu_main_bad(r) and _mumu_main_fix(f"tắt máy #{idx}"):
        r = _mumu_locked(lambda: _mumurun(["control", "-v", idx, "shutdown"], timeout))
    for _ in range(20):
        if not _mumu_is_on(idx): break
        time.sleep(2)
    return _ok("stop ok")
def _mumu_perf(idx, fps=None, name=""):
    """Ghi MUMU_PERF (+ FPS khách chọn, nếu có · 03/12a: + chế độ vẽ) cho 1 máy MuMu (máy phải đang tắt). Trả số khoá vừa ghi (0 = đã đúng sẵn)."""
    cur = _mumu_json(_mumurun(["setting", "-v", idx, "-a"], 60).stdout) or {}
    want = {k: val for k, val in MUMU_PERF.items() if k in cur and str(cur.get(k)).strip().lower() != val}
    rnd = None
    if "renderer_mode" in cur:
        r0 = str(cur.get("renderer_mode")).strip().lower(); rnd, why = gfx_renderer(name, r0)
        if rnd and rnd != r0:
            want["renderer_mode"] = rnd
            print(f"   (máy #{idx}: chế độ vẽ {r0 or '?'} → {rnd} — {why})", flush=True)
        else: rnd = None
    if fps and MUMU_FPS_CAP > 0 and int(fps) > MUMU_FPS_CAP:
        print(f"   (máy #{idx}: FPS khách chọn {int(fps)} → ghi {MUMU_FPS_CAP} theo MUMU_FPS_CAP)", flush=True); fps = MUMU_FPS_CAP
    if fps:
        fk = "max_frame_rate" if "max_frame_rate" in cur else next((k for k in sorted(cur, key=len) if k.startswith("max_frame_rate")), None)
        if fk and _fnum(cur.get(fk)) != float(int(fps)):
            want["fps"] = int(fps)
            print(f"   (máy #{idx}: khung/giây trong máy {cur.get(fk)} → {int(fps)} theo lựa chọn của khách)", flush=True)
    if want: _MUMU_KEYS.pop(str(idx), None); _mumu_set(str(idx), want)
    if rnd:                                                # MuMu không nhận giá trị → nói rõ (không để tưởng đã đổi)
        got = str((_mumu_json(_mumurun(["setting", "-v", idx, "-a"], 60).stdout) or {}).get("renderer_mode", "")).strip().lower()
        if got != rnd: print(f"   ⚠ máy #{idx}: MuMu không nhận chế độ vẽ {rnd} (đang là {got or '?'})", flush=True)
    return len(want)
def _mumu_create_variants(ver):
    """24/11 · Các cách gọi lệnh TẠO MÁY MỚI của MuMu, thử lần lượt (cách trước MuMu không nhận thì cách sau):
       MuMu 6 (mumu-cli / MuMuManager) tạo mới MẶC ĐỊNH là Android 15 → muốn Android 12 phải nói rõ: create --version 12.
       --mini = "ổ nhỏ" giống máy mẫu tạo bằng tay trong MuMu → bộ nhớ máy khách nới đúng theo cấu hình (DISK_TIERS), không lấy hết ổ.
       Cuối cùng: create trống (MuMu bản cũ) — tạo ra sai bản thì phần gọi xoá đúng máy đó, không giao nhầm bản cho khách."""
    v = str(ver or "").split(".")[0].strip()
    out = []
    if v.isdigit(): out += [["create", "--number", "1", "--version", v, "--mini"], ["create", "--number", "1", "--version", v]]
    return out + [["create"]]
def _mumu(a, timeout):
    """Dịch lệnh memuc → MuMu. Trả kết quả GIỐNG memuc để phần còn lại của tool dùng y nguyên."""
    a = [str(x) for x in a]; c = a[0]
    def ix(): return a[a.index("-i") + 1] if "-i" in a else "0"
    def running(i): return (_mumu_list().get(int(i)) or {}).get("running")
    if c == "listvms":
        L = _mumu_list(); run_only = "--running" in a
        return _ok("\n".join(f"{i},{x['name']},0,{1 if x['running'] else 0},{x['pid']}" for i, x in sorted(L.items()) if x["running"] or not run_only))
    if c == "create":                                     # create <bản android>: có máy mẫu tpl_a<bản> → nhân bản, không thì tạo mới
        # 15/11 — ĐỔI ANDROID lỗi "chưa tạo được máy mới sau 3 lần" (win4): MuMu trả "mainnx request failed" (-502) khi nhân bản =
        # chương trình chính MuMuNxMain kẹt; bản cũ không tự mở lại ở bước này → tạo lần nào lỗi lần đó. Giờ: -502 → mở lại
        # MuMuNxMain → nhân bản lại 1 lần. Thêm: đánh dấu "lệnh dài" (lệnh khác chờ, không tắt lệnh nhân bản giữa chừng), nhân bản
        # được tới 15 phút khi máy chủ bận, đọc danh sách ổn định trước / sau, lỗi thì ghi rõ MuMu báo gì.
        ver = a[1] if len(a) > 1 else DEF_ANDROID
        def keep(): _long_mark(True); _lock_touch("memuc"); _lock_touch("memu")
        _long_mark(True)
        try:
            L0 = _mumu_stable()
            if not L0:                                    # không đọc được danh sách → KHÔNG tạo (đọc sau sẽ tưởng mọi máy có sẵn là máy mới → nhận nhầm máy của chủ)
                return subprocess.CompletedProcess([], 1, "", "không đọc được danh sách máy MuMu — chưa tạo máy")
            before = set(L0); tpl = next((i for i, x in L0.items() if x["name"] == tpl_name(ver)), None)
            fresh = lambda L: sorted(i for i in set(L) - before if not str(L[i]["name"]).startswith(("cp_", "spare_")))   # cp_… / spare_… = máy ĐÃ CÓ (lần đọc trước thiếu)
            if tpl is not None and L0[tpl].get("running"):   # máy mẫu đang BẬT thì MuMu không nhân bản được → tắt máy mẫu trước
                print(f"   (máy mẫu {tpl_name(ver)} đang bật → tắt rồi mới nhân bản)", flush=True)
                _mumu_stop(tpl, 120, locked=True)
            def go():
                if tpl is not None: return _mumurun(["clone", "-v", tpl], max(int(timeout), MUMU_CLONE_T))
                r = None
                for args in _mumu_create_variants(ver):          # 24/11: chọn ĐÚNG bản Android khi tạo mới; MuMu bản cũ không nhận → bỏ dần tuỳ chọn
                    r = _mumurun(args, timeout)
                    if r.returncode == 124 or _mumu_main_bad(r) or _mumu_out_new(r): return r        # đang chép / MuMu kẹt / đã tạo → phần dưới lo
                    time.sleep(2); L1 = _mumu_list(); d1 = vnow()
                    if (L1 and fresh(L1)) or (d0 is not None and d1 is not None and (d1 - d0)): return r   # đã có máy mới (hoặc đang chép) → dùng
                    if r.returncode == 0 and not _mumu_out_err(r): return r                            # MuMu nhận lệnh, máy có thể hiện trễ → chờ ở dưới
                    print(f"   (MuMu không nhận lệnh '{' '.join(args)}': {(_mumu_out_err(r) or (r.stderr or r.stdout or '').strip())[:120]} → thử cách khác)", flush=True)
                return r
            vdir = os.path.join(MUMU or "", "vms")       # mỗi máy MuMu là 1 thư mục con ở đây → có thư mục MỚI = MuMu đang / đã chép máy mới
            def vnow():
                try: return {x for x in os.listdir(vdir) if os.path.isdir(os.path.join(vdir, x))}
                except OSError: return None
            d0 = vnow()
            keep(); t0 = time.time(); r = go(); fixed = False; copying = False
            if _mumu_main_bad(r):                         # chương trình chính MuMu báo không trả lời
                time.sleep(3); L1 = _mumu_list(); d1 = vnow()
                copying = d0 is not None and d1 is not None and bool(d1 - d0)
                if L1 and fresh(L1): pass                 # máy mới đã có dù MuMu báo lỗi → dùng luôn
                elif copying:                             # MuMu đang chép máy mới (chỉ là trả lời chậm) → KHÔNG tắt MuMu, chờ máy hiện ra
                    print(f"   (MuMu báo chậm trả lời nhưng đang chép máy mới: {', '.join(sorted(d1 - d0))[:80]} → chờ)", flush=True)
                else:                                     # chưa hề tạo gì = kẹt thật → mở lại MuMuNxMain → nhân bản lại 1 lần
                    keep()
                    if _mumu_main_fix(f"nhân bản máy mẫu Android {ver}"): fixed = True; keep(); r = go()
            keep()
            slow = r.returncode == 124 or copying         # lệnh nhân bản quá giờ / MuMu vẫn đang chép → chờ máy mới lâu hơn
            err = "" if copying else _mumu_out_err(r)
            hint = [i for i in _mumu_out_new(r) if i not in before]
            new = []; seen = None; t_end = time.time() + (600 if slow else 20 if err else 150)
            while time.time() < t_end:                    # máy mới có thể hiện trễ; phải thấy ĐÚNG 1 máy mới 2 lần đọc liền (không tin 1 lần đọc thiếu)
                L1 = _mumu_list()
                if L1:
                    if len(hint) == 1 and hint[0] in L1: new = hint; break
                    cand = fresh(L1)
                    if len(cand) == 1 and cand == seen: new = cand; break
                    seen = cand if len(cand) == 1 else None
                keep(); time.sleep(3)
            if len(new) != 1:                             # 0 hoặc nhiều hơn 1 máy "mới" → không chắc máy nào là của mình → không dùng
                n_new = len(fresh(_mumu_list() or {}))
                why = err or (f"MuMu chép máy mới chưa xong sau {int(time.time() - t0)} giây" if slow else "")
                return subprocess.CompletedProcess([], 1, r.stdout, (r.stderr or "") + f" MuMu không tạo được đúng 1 máy (thấy {n_new} máy mới sau {int(time.time() - t0)} giây)"
                                                   + (f" · MuMu báo: {why}" if why else "") + (" · đã mở lại MuMuNxMain 1 lần" if fixed else ""))
            got = ""
            for _ in range(5):                            # thông tin máy mới có thể chưa đủ ngay
                got = _mumu_major(_mumu_info().get(new[0]))      # MuMu 6 tạo mới mặc định Android 15 → khách mua bản khác phải nhân bản máy mẫu đúng bản
                if got: break
                time.sleep(2)
            if got and got != str(ver):
                _mumu_do(["delete", "-v", new[0]], timeout, "xoá máy sai bản")  # đúng 1 máy vừa tạo (đã kiểm ở trên) → xoá, không giao nhầm bản cho khách
                return subprocess.CompletedProcess([], 1, r.stdout, f"MuMu tạo ra Android {got}, không phải Android {ver} — cần máy mẫu {tpl_name(ver)} (Android {ver})")
            return _ok(f"index: {new[0]}")
        finally: _long_mark(False)
    if c == "rename":
        r = _mumu_do(["rename", "-v", ix(), "-n", a[-1]], timeout, "đổi tên máy")
        if (_mumu_list().get(int(ix())) or {}).get("name") != a[-1]: r = _mumurun(["rename", "--vmindex", ix(), "--name", a[-1]], timeout)
        return r
    if c in ("start", "stop"):                            # memuc() chạy 2 lệnh này bằng _mumu_start / _mumu_stop (không giữ khoá lúc chờ)
        return (_mumu_start if c == "start" else _mumu_stop)(ix(), timeout, locked=True)
    if c == "stopall": return _mumurun(["control", "-v", "all", "shutdown"], timeout)
    if c == "remove":
        if int(ix()) not in _mumu_list(): return subprocess.CompletedProcess([], 1, "", f"MuMu không có máy #{ix()} — không xoá")
        r = _mumu_do(["delete", "-v", ix()], timeout, "xoá máy")
        if int(ix()) not in _mumu_list(): return _ok("remove ok")
        e = _mumu_out_err(r)
        return subprocess.CompletedProcess([], 1, r.stdout, "remove failed" + (f" · MuMu báo: {e}" if e else ""))
    if c == "setconfigex":
        k, v = a[-2], a[-1]
        if k == "memory": _mumu_set(ix(), {"mem": float(v) / 1024})
        elif k == "cpus": _mumu_set(ix(), {"cpu": v})
        elif k == "enable_su": _mumu_set(ix(), {"root": 1})
        elif k == "fps": _mumu_set(ix(), {"fps": v})
        return _ok()
    if c == "getconfigex":
        allk = _mumu_json(_mumurun(["setting", "-v", ix(), "-a"], 60).stdout) or {}
        if a[-1] == "cpus": return _ok("Value: " + str(next((allk[k] for k in allk if k.startswith("performance_cpu")), "?")))
        return _ok("Value: 1")
    if c == "clone": return _mumurun(["clone", "-v", ix()], timeout)
    return _ok()
_IDX_CHECK = ("remove", "rename")                 # lệnh làm mất / đổi máy → phải chắc máy số đó CÓ THẬT trước khi chạy
def _proc_ct(pid):
    """16/11e: giờ (giây, Unix) chương trình số pid được chạy — cùng số PID mà khác giờ chạy = chương trình KHÁC (Windows dùng lại số).
       Không đọc được → None (khi đó chỉ kiểm PID như cũ)."""
    try:
        pid = int(pid)
        if os.name == "nt":
            k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)
            if not h: return None
            try:
                c, e_, kt, ut = (ctypes.c_ulonglong() for _ in range(4))
                if not k.GetProcessTimes(ctypes.c_void_p(h), ctypes.byref(c), ctypes.byref(e_), ctypes.byref(kt), ctypes.byref(ut)): return None
                return c.value / 1e7 - 11644473600.0
            finally: k.CloseHandle(ctypes.c_void_p(h))
        st = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
        bt = next(float(l.split()[1]) for l in open("/proc/stat") if l.startswith("btime"))
        return bt + int(st[19]) / os.sysconf("SC_CLK_TCK")
    except Exception: return None
_ME = {}
def _who():
    """'PID GIỜ_CHẠY' của chính lệnh này — ghi vào dấu để chương trình khác nhận đúng."""
    if "w" not in _ME:
        ct = _proc_ct(os.getpid()); _ME["w"] = f"{os.getpid()} {int(ct)}" if ct else str(os.getpid())
    return _ME["w"]
def _alive_who(s):
    """Dấu 'PID [GIỜ_CHẠY]' còn là chương trình ĐANG CHẠY (không phải số PID đã bị dùng lại)?"""
    p = str(s or "").split()
    if not p or not p[0].isdigit() or not _pid_alive(p[0]): return False
    if len(p) > 1 and p[1].lstrip("-").isdigit():
        ct = _proc_ct(p[0])
        if ct is not None and abs(ct - int(p[1])) > 3: return False
    return True
def _mine_who(s): return str(s or "").split()[:1] == [str(os.getpid())]
_RS_PEND = []                      # tên máy sắp TẮT để bật lại — dấu "đang khởi động lại" ghi lúc tắt thật (_stop_marks)
def _restart_mark(name):
    """16/11c: máy này sắp được TẮT rồi BẬT lại (khởi động lại / nâng cấu hình / đổi độ phân giải-FPS / đổi chế độ vẽ / sửa máy kẹt)
       → ghi redroid/restart_<tên>.json (mốc + mã chương trình). Phát hình (bluestream) thấy dấu: khách mở máy giữa chừng được
       báo "đang khởi động lại, tự vào khi máy lên" thay vì lỗi "không lấy được hình". Dấu tự hết khi Android lên xong / quá 5 phút.
       16/11e: CHỈ GHI LÚC TẮT THẬT (lệnh tắt được gửi). Trước: ghi ngay lúc nhận lệnh → lệnh còn xếp hàng (chờ máy chủ tạo máy khác
       xong, chờ lượt bật) mà máy vẫn chạy, khách đã bị báo "đang khởi động lại" và không vào được máy."""
    if not name or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", str(name)): return
    _RS_WHY[name] = _rs_caller()
    if name not in _RS_PEND: _RS_PEND.append(name)
def _restart_write(name):
    try: _restart_log(name, _RS_WHY.pop(name, "") or _rs_caller())
    except Exception: pass
    try:
        os.makedirs(os.path.join(HOME, "redroid"), exist_ok=True)
        ct = _proc_ct(os.getpid())
        with open(os.path.join(HOME, "redroid", f"restart_{name}.json"), "w", encoding="utf-8") as f:
            json.dump(dict({"t": time.time(), "pid": os.getpid()}, **({"ct": int(ct)} if ct else {})), f)
    except (OSError, TypeError, ValueError): pass
# 03/12m · SỔ KHỞI ĐỘNG LẠI: mỗi lần 1 máy bị tắt-bật lại ghi 1 dòng {lúc, tên máy, lệnh phonectl, hàm ra lệnh} vào logs/restarts.jsonl.
# cloudphoned đọc sổ → thẻ máy chủ trên web admin hiện "24 giờ qua khởi động lại mấy lần, do lệnh nào" (bắt đúng thứ làm nhiều máy
# cùng báo "đang khởi động lại"). Chỉ GHI THÊM — không đổi cách khởi động lại.
RS_LOG_F = os.path.join(HOME, "logs", "restarts.jsonl")
RS_LOG_MAX = 300000
_RS_WHY = {}
def _rs_caller():
    """Tên hàm đã gọi _restart_mark / _restart_write (bỏ qua các hàm trung gian của chính phần dấu)."""
    try:
        f = sys._getframe(2)
        while f is not None and f.f_code.co_name in ("_restart_mark", "_restart_write", "_stop_marks"): f = f.f_back
        return f.f_code.co_name[:32] if f is not None else ""
    except Exception: return ""
def _rs_cmd(argv=None):
    """Lệnh phonectl đang chạy (từ đầu tiên không phải cờ): restart · ksfix · resize · watch…"""
    for a in (sys.argv[1:] if argv is None else argv):
        if a and not a.startswith("-"): return re.sub(r"[^A-Za-z0-9_.-]", "", a)[:24]
    return ""
def _restart_log(name, fn, path=None, now=None, kind=""):
    path = path or RS_LOG_F
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            if os.path.getsize(path) > RS_LOG_MAX:                 # sổ dài quá → giữ nửa sau (không để phình mãi)
                with open(path, "rb") as f: tail = f.read()[-RS_LOG_MAX // 2:]
                tail = tail[tail.find(b"\n") + 1:]
                with open(path + ".tmp", "wb") as f: f.write(tail)
                os.replace(path + ".tmp", path)
        except OSError: pass
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(dict({"t": int(now or time.time()), "n": str(name)[:80], "c": _rs_cmd(), "f": str(fn or "")[:32]},
                                    **({"k": str(kind)[:8]} if kind else {}))) + "\n")
    except (OSError, TypeError, ValueError): pass
def _op_file(iv): return os.path.join(HOME, "redroid", f"op_{iv}.mark")
_OP_MINE = set()
def _op_mark(iv):
    """16/11b: lệnh này vừa TẮT máy số iv (khởi động lại / nâng cấp / đổi cấu hình / root / cho ngủ…) → ghi dấu "đang làm dở" + mã chương trình.
       Lệnh chạy xong (thoát bình thường) → tự gỡ dấu của mình; bị ngắt giữa chừng → dấu của chương trình đã tắt không còn hiệu lực."""
    try:
        os.makedirs(os.path.join(HOME, "redroid"), exist_ok=True)
        with open(_op_file(iv), "w") as f: f.write(_who())
        if not _OP_MINE: atexit.register(lambda: [_op_unmark(x) for x in list(_OP_MINE)])
        _OP_MINE.add(str(iv))
    except OSError: pass
def _op_unmark(iv):
    try:
        f = _op_file(iv)
        if _mine_who(open(f).read()): os.remove(f)
    except OSError: pass
def _op_busy(iv):
    """Có lệnh phonectl KHÁC (còn đang chạy) vừa tắt máy số iv và chưa làm xong? Dấu của chương trình đã tắt / quá 15 phút → không tính."""
    try:
        f = _op_file(iv)
        if time.time() - os.path.getmtime(f) > 900: return False
        w = open(f).read().strip()
        return not _mine_who(w) and _alive_who(w)
    except (OSError, ValueError): return False
# ---------- 16/11e: KHỞI ĐỘNG LẠI GỌN (tắt → bật liền) ----------
# Lệnh nhân bản máy mẫu (tạo máy cho đơn mới) giữ khoá giả lập vài phút. Trước: khách bấm khởi động lại đúng lúc đó → máy bị TẮT rồi
# lệnh BẬT phải chờ nhân bản xong (vài phút, nhiều đơn liền thì lâu hơn) → khách thấy "đang khởi động lại… đã 348 giây".
# Giờ: lúc TẮT máy để bật lại, lệnh ghi redroid/cycle_<pid>.flag → lệnh nhân bản thấy cờ thì nhường (tối đa CYC_WAIT giây) tới khi
# máy đó đã được gửi lệnh bật. Cờ tự gỡ lúc gửi lệnh bật / lệnh thoát / chương trình đã tắt / quá 4 phút.
CYC_WAIT = 300
_CYC = {"on": False}
def _cyc_file(): return os.path.join(HOME, "redroid", f"cycle_{os.getpid()}.flag")
def _cyc_set():
    try:
        os.makedirs(os.path.join(HOME, "redroid"), exist_ok=True)
        with open(_cyc_file(), "w") as f: f.write(_who())
        if not _ME.get("cyc_ax"): _ME["cyc_ax"] = True; atexit.register(_cyc_clear)
    except OSError: pass
def _cyc_clear():
    try: os.remove(_cyc_file())
    except OSError: pass
def _cyc_busy():
    """Có máy khách ĐANG khởi động lại (đã tắt, chưa gửi lệnh bật) của lệnh KHÁC còn chạy?"""
    for f in glob.glob(os.path.join(HOME, "redroid", "cycle_*.flag")):
        try:
            if time.time() - os.path.getmtime(f) > 240: continue
            w = open(f).read().strip()
            if w and not _mine_who(w) and _alive_who(w): return True
        except (OSError, ValueError): pass
    return False
@contextlib.contextmanager
def _cycle():
    """Khối TẮT → BẬT lại 1 máy: lúc tắt thật thì dựng cờ (lệnh nhân bản nhường), gửi lệnh bật xong / ra khỏi khối thì gỡ."""
    _CYC["on"] = True
    try: yield
    finally: _CYC["on"] = False; _cyc_clear()
def _stop_marks(iv):
    """Gọi ĐÚNG LÚC gửi lệnh tắt máy số iv (đã có khoá giả lập): dấu "lệnh đang làm dở" + dấu "đang khởi động lại" của máy chờ
       + cờ khởi động lại gọn (nếu đang trong khối _cycle)."""
    _op_mark(iv)
    if not _RS_PEND:                                           # 03/12m: tắt máy KHÔNG kèm bật lại (cho ngủ, tắt, đổi cấu hình…) → cũng ghi sổ (loại "op")
        try: _restart_log("#" + str(iv), _rs_caller(), kind="op")
        except Exception: pass
    while _RS_PEND: _restart_write(_RS_PEND.pop(0))
    if _CYC["on"]: _cyc_set()
# ---------------------------------------------------------------- 17/11e: QUYỀN ADMIN CỦA GIẢ LẬP
# Bảng CloudBlue chạy bằng quyền Admin (tác vụ BlueRoblox, RunLevel Highest) → mọi máy ảo được bật bằng quyền Admin. Bật máy từ cửa
# sổ KHÔNG Admin (lệnh A dán vào PowerShell thường, mở MuMu bằng tay…) → giả lập chạy lẫn 2 quyền → MuMu hiện "Unable to start the
# Android Device — There is currently a conflict, unable to start with administrator privileges" và KHÔNG bật được máy nào nữa (máy ngủ
# không thức, máy mới không lên) tới khi máy chạy sai quyền tắt hết (17/11 sau khi chạy lệnh A). Nay: phonectl KHÔNG Admin mà bảng /
# giả lập đang chạy Admin → không bật máy nào, báo rõ · phonectl Admin mà chương trình chính MuMu chạy quyền thường → mở lại nó ·
# `phonectl quyen` xem quyền từng máy · `phonectl quyen --sua` (Admin) khởi động lại đúng các máy đang chạy sai quyền. Tắt: PRIV_GUARD=0
PRIV_GUARD = str(CONF.get("PRIV_GUARD", "1")).strip() != "0"
PRIV_VER = "17/11e2"          # 17/11e2: chỉ chặn khi người gõ lệnh · thấy cả MuMuVMMSVC · --sua tắt êm cùng lúc, bật theo lượt, kiểm lại
PCTL_SUB = "10/12j"           # 10/12j: 🏠 CloudBlue Home 2 CHỈ cho máy MỚI (máy đã có 1.x giữ nguyên, kể cả lúc khởi động lại) + Chrome MuMu (com.android.chromium) được cài APK tải về + máy ≥ 5.5GB bật sẵn hồ sơ bản clone lúc máy bật · 10/12f: 🪶 MÁY NHẸ 2 — tắt app hệ thống khách không dùng (chỉ giữ CH Play + Chrome cho khách; dịch vụ Google / WebView / bàn phím / màn hình chính giữ nguyên), 1 lần / máy kể cả máy đang chạy, không khởi động lại (phonectl lite --undo bật lại) · 10/12e: 🧨 XOÁ SÂU máy giả lập lỗi (lệnh xoá của MuMu không ăn → xoá thẳng thư mục máy ảo, giả lập còn thấy thì trả lại) + máy sót không phải máy khách tắt ≥ 7 ngày tự xoá (dondep --mocoi) · máy CŨ đang chạy không cập nhật CloudBlue Home / không gửi nền trong lượt canh (chỉ máy mới / đổi Android / bật lại — chủ 10/12 11:42) · 10/12d: 🖼 NỀN THƯƠNG HIỆU BẮT BUỘC — CloudBlue Home mọi máy ảo dùng nền Ảnh CloudBlue (cb_bg 0, home_bg) + hình nền hệ thống bị giả lập đặt lại (mã dumpsys khác) → đặt lại ảnh CloudBlue (hết "giữ ảnh khách") · 10/12c: ⏻ admin khởi động lại / tắt máy chủ không kẹt khi giả lập treo (_prep_off có hạn giờ, win5) · 💤 TẮT NGỦ ĐÔNG (idle --khong-ngu: không cho máy nào ngủ thêm; máy đã ngủ để nguyên chờ xoá) + mốc "không ai dùng" (idle.json use — có người xem / app / game ở màn trước = đang dùng) để cloudphoned xoá máy không ai dùng N ngày · 09/12n: 🧹 dondep --mocoi xoá BẢN TRÙNG (máy tắt ở đây mà khách dùng bản ở máy chủ khác còn sống, thấy liền ≥ 24 giờ) + MÁY THỬ admin tạo tay hết hạn ≥ 24 giờ (không có dòng web, đang tắt) · 06/12d: ⚖️ cân CPU giữa 2 CPU (cpufair — dời máy ảo từ nhóm CPU nóng sang nhóm nguội, đổi nhóm từng luồng, máy vẫn chạy) · 04/12f: cứu máy kẹt khởi động — TẮT hẳn CloudBlue Home bản cũ (đổi màn hình chính lúc kẹt không đủ, đo trên 2 máy khách) + diag in màn hình chính · 04/12e: máy Android 15 KẸT KHỞI ĐỘNG vì CloudBlue Home bản cũ (màn đen, khởi động lại vẫn kẹt) → lượt canh launcher tự trả màn hình chính gốc + khởi động lại máy; chưa có bản mới thì không đặt lại (home_heal) · 04/12c: Cửa hàng Play hết bị cấm chạy nền (cấm làm Play văng / tải treo — PLAY_FREE_SH; máy đang bị cấm tự trả lại qua perms 5 phút / lần) · 03/12m: sổ khởi động lại (logs/restarts.jsonl — máy nào bị tắt-bật lại, lệnh nào, lúc nào → thẻ máy chủ trên web admin) · 03/12l: chỉ đổi dấu bản (cùng lượt với maythat.py — kiểm / chuẩn bị máy thật) · 03/12k: chỉ đổi dấu bản (cùng lượt với cpapi 03/12k — thay VPS trung chuyển bằng SSH) · 03/12j: Android 15 — nhận ổ chung theo tên / điểm gắn (mọi kiểu ổ), ẩn mục trong Files bằng root, báo lý do · 03/12i: Android 15 — tách ổ chung bằng root qua adb root (lệnh thường bị từ chối) · 03/12h: chỉ đổi dấu bản (cùng lượt với cloudphoned / sua-tat-ca 03/12h) · 03/12g: sửa lỗi bản 03/12f (HOME_SW gọi hàm chưa định nghĩa → mọi lệnh phonectl hỏng) · 03/12f: launcher --since (máy cũ chỉ đổi giao diện khi khởi động lại), hỏi bản launcher mới 5 phút / lần · 03/12e: Android 12 — ẩn mục "… Shared Folder" trong app Files (tắt com.android.externalstorage của giả lập) · 03/12d: launcher --flagged (chỉ máy mới / máy thử) · 03/12c: tách cả ổ ảo MuMuShared (Android 15) + bỏ mục ổ chung trong app Files + tắt app cửa hàng / nhân bản của giả lập · 03/12b: 🏠 CloudBlue Home (launcher …: tự tải, cài lúc máy bật, --guard canh khách đổi / gỡ) + 🔎 brandscan (chỉ đọc) · 03/12a: màn vừa bật đã bị giả lập vẽ hỏng → tự tắt hẳn + bật lại; lặp lại → riêng máy đó sang chế độ vẽ dx; bỏ các khoá MuMu không có thật của bản 02/12 · 28/11h: đo CPU đủ MỌI nhóm CPU (máy 2 CPU > 64 luồng) khi giãn lượt bật máy · 28/11f: 🧹 dondep --mocoi (máy cp_… mồ côi + máy mất tên không rõ của ai, đã tắt lâu) · dòng web tạo lỗi / hoàn tiền = máy thừa · 🖼 Android 13+ ảnh nền bằng app trợ giúp cbwp.apk (không cần root) · 27/11n: 🚚 CHUYỂN MÁY KHÁCH SANG MÁY CHỦ KHÁC giữ nguyên dữ liệu (moveout / moveset / movedrop / moveback / moveabort, create --nostart; máy đang chuyển đi không bật lại được) · 27/11m: 🔓 Root theo app chạy được trên Android 9 (LDPlayer 9 không có /debug_ramdisk → cpsu mới tự tạo; trước báo "Chưa bật được root: STOPPED") · lỗi root báo đúng dòng lý do · 27/11l: đo % card bằng nvidia-smi ở thư mục NVSMI khi không có trong PATH (driver cũ như máy cài từ ISO) · 27/11f: cbproxy 27.11a — đọc trước tên miền (SNI / Host) ở cổng web, xin proxy theo tên miền (kho proxy CloudBlue đi IPv6 riêng); máy đang chạy bản cbproxy cũ tự thay trong vòng canh 5 phút · 27/11e: card đồ hoạ — máy MuMu gộp đủ tiến trình MuMuVMMHeadless (hết báo nhầm "Ngoài máy khách") · 24/11a: MuMu tạo máy mẫu ĐÚNG bản Android (create --version 12/15 --mini) · mktpl all / mktpl 12,15 · 24/11b: tạo xong báo cloudphoned đọc lại ngay
                              # 17/11e3: danh sách máy không bao giờ bị ghi đè khi đọc lỗi · đặt lại tên máy bị mất tên · quyen không đếm trùng
                              # 17/11e4: kiểm / sửa lẫn quyền chỉ trên máy chủ MuMu (LDPlayer / MEmu không có lỗi này → không đụng máy)
                              # 17/11f: máy chủ bật lại → bật máy khách SONG SONG, máy có khách đang chờ lên trước, máy treo lúc bật tự bật lại ·
                              #         tắt êm (Android tự tắt) trước khi khởi động lại máy chủ · tự dọn máy khách đã huỷ kể cả máy mất tên
                              # 17/11g: máy chủ bị TẮT NGANG làm hỏng file hệ thống Android (roles.xml rỗng…) → máy không lên: tự đổi tên file
                              #         hỏng, Android tự tạo lại (BOOT_FIX) · lệnh khammay: vì sao máy không lên (chỉ đọc)
                              # 17/11h: tự TẮT TIẾNG loa Windows của máy chủ (HOST_MUTE, 10 phút kiểm 1 lần) · lệnh tattieng
                              # 18/11a: máy khách chỉ TỰ NGỦ khi 18 GIỜ liền không ai mở máy + không thấy máy có việc (IDLE_STOP_H; trước 30 phút)
                              # 18/11b: BỘ NHỚ máy MỚI: MuMu "chế độ ổ nhỏ" → /data chỉ 2,9GB → nới bằng resize2fs lúc lên lần đầu
                              # 19/11a: bộ nhớ MIỄN PHÍ theo cấu hình (RAM < 4GB → 8GB · 4–7GB → 13GB · từ 8GB → 16GB: DISK_TIERS) ·
                              #         create --disk N · lệnh disk TÊN --gb N (khách MUA THÊM bộ nhớ) · máy cũ để nguyên
                              # 22/11a: 🌐 PROXY RIÊNG TỪNG MÁY (khách dán IP:Port:User:Pass) — cbproxy trong máy (root, iptables) · lệnh proxy /
                              #         proxykeep · tự bật lại sau khi máy bật / khởi động lại / mỗi 5 phút · proxy chết → máy tự đi mạng thường
                              # 23/11b: 🗗 tab cửa sổ nhỏ — Android 12L+ không ép đổi cỡ (game thu nhỏ thì Android thu nhỏ cả hình vừa cửa sổ) ·
                              #         giữ tới 64 app chạy nền (tab nhỏ bị app khác che không bị Android tắt sớm)
_WIN = os.name == "nt"
EMU_IMGS = {"mumu": ("mumunxmain.exe", "mumunxdevice.exe", "mumuvmmheadless.exe", "mumuplayer.exe", "mumumultiplayer.exe", "mumuvmmsvc.exe"),
            "ld": ("dnplayer.exe", "ld9boxheadless.exe", "ldboxheadless.exe", "dnmultiplayer.exe"),
            "memu": ("memu.exe", "memuheadless.exe", "memuconsole.exe")}
_PRIV = {}
_PNAME = {"mumunxmain.exe": "chương trình chính", "mumuvmmsvc.exe": "dịch vụ máy ảo"}     # tiến trình "chung" của MuMu quyết định quyền bật máy
                                                  # (17/11e4: cửa sổ quản lý nhiều máy do chủ máy mở tay không tính — không gây xung đột)


def _is_admin():
    if not _WIN: return False
    try: return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception: return False


def _elev(pid):
    """Tiến trình pid chạy bằng quyền Admin? True · False (quyền thường) · None (đã thoát / không đọc được).
       Không phải Admin mà bị từ chối đọc quyền của tiến trình → coi là Admin (Windows không cho cửa sổ thường đọc tiến trình Admin)."""
    if not _WIN: return None
    try:
        k = ctypes.WinDLL("kernel32", use_last_error=True); a = ctypes.WinDLL("advapi32", use_last_error=True)
        k.OpenProcess.restype = ctypes.c_void_p; k.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        a.OpenProcessToken.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_void_p)]
        a.GetTokenInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
        hp = k.OpenProcess(0x1000, False, int(pid))                      # PROCESS_QUERY_LIMITED_INFORMATION
        if not hp: return None
        try:
            tok = ctypes.c_void_p()
            if not a.OpenProcessToken(hp, 0x0008, ctypes.byref(tok)):    # TOKEN_QUERY
                if ctypes.get_last_error() != 5 or _is_admin(): return None
                sid = ctypes.c_ulong(0)                                     # 17/11e2: dịch vụ Windows (phiên 0, chạy SYSTEM) → không biết
                if k.ProcessIdToSessionId(ctypes.c_ulong(int(pid)), ctypes.byref(sid)) and sid.value == 0: return None
                return True
            try:
                e = ctypes.c_ulong(0); n = ctypes.c_ulong(0)
                if not a.GetTokenInformation(tok, 20, ctypes.byref(e), 4, ctypes.byref(n)): return None   # TokenElevation
                return bool(e.value)
            finally: k.CloseHandle(tok)
        finally: k.CloseHandle(hp)
    except Exception: return None


def _img_pids(imgs):
    """{pid: tên file} các tiến trình có tên (chữ thường) trong imgs — tasklist, không cần quyền Admin."""
    out = {}
    if not _WIN: return out
    try:
        import csv, io
        r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, timeout=30, creationflags=NOWIN)
        for row in csv.reader(io.StringIO((r.stdout or b"").decode("utf-8", "replace"))):
            if len(row) >= 2 and row[0].strip().lower() in imgs and row[1].strip().isdigit(): out[int(row[1])] = row[0].strip()
    except Exception: pass
    return out


def _svc_pids():
    """PID bảng CloudBlue + dịch vụ (panel / cloudphoned / bluestream / cpapi) — dòng lệnh đọc bằng PowerShell."""
    if not _WIN: return []
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "Get-CimInstance Win32_Process | Where-Object { ($_.Name -like 'python*' -and $_.CommandLine -match "
                            "'(panel|cloudphoned|bluestream|cpapi)\\.py') -or $_.Name -eq 'BlueRobloxServer.exe' } | ForEach-Object { $_.ProcessId }"],
                           capture_output=True, timeout=40, creationflags=NOWIN)
        return [int(x) for x in (r.stdout or b"").decode("ascii", "replace").split() if x.isdigit() and int(x) != os.getpid()]
    except Exception: return []


def _priv_block():
    """'' = bật máy được · câu báo = phonectl KHÔNG Admin mà bảng CloudBlue / giả lập đang chạy bằng quyền Admin (bật từ đây → giả lập
       báo xung đột quyền, không bật được máy nào nữa). Nhớ 60 giây.
       17/11e2: CHỈ chặn khi NGƯỜI gõ lệnh trong cửa sổ PowerShell — bảng / dịch vụ / lệnh A gọi phonectl (không có cửa sổ) → không
       chặn, chạy như trước 17/11e (máy chủ có bảng chạy quyền thường không bao giờ bị chặn oan).
       17/11e4: chỉ máy chủ MuMu (LDPlayer / MEmu không có lỗi xung đột quyền)."""
    if not _WIN or not PRIV_GUARD or EMU != "mumu": return ""
    try: tty = bool(sys.stdout is not None and sys.stdout.isatty())
    except Exception: tty = False
    if not tty: return ""
    now = time.time()
    if now - _PRIV.get("t", 0) < 60: return _PRIV.get("v", "")
    v = ""
    try:
        if not _is_admin():
            hit = next((p for p in _img_pids(EMU_IMGS.get(EMU, ())) if _elev(p)), None) or next((p for p in _svc_pids() if _elev(p)), None)
            if hit:
                v = ("QUYEN: lệnh này đang chạy KHÔNG có quyền Admin mà bảng CloudBlue / giả lập đang chạy bằng quyền Admin — bật máy từ đây "
                     f"{EMU_NAME} sẽ báo xung đột quyền và không bật được máy nào nữa. Mở PowerShell bằng quyền Admin (chuột phải Start → "
                     "Terminal (Admin)) rồi chạy lại.")
    except Exception: v = ""
    _PRIV.update(t=now, v=v)
    return v


def _priv_main_fix():
    """phonectl chạy Admin (dịch vụ bật máy) mà: chương trình chính MuMu (MuMuNxMain) chạy quyền thường (ai đó mở MuMu bằng tay / bật
       từ cửa sổ thường) → mở lại nó bằng quyền Admin TRƯỚC khi bật máy (máy đang chạy không bị tắt) · 17/11e2: dịch vụ máy ảo MuMu
       (MuMuVMMSVC) chạy quyền thường mà KHÔNG máy ảo nào chạy → tắt nó (bật máy kế mở lại bằng quyền Admin) · có máy ảo chạy quyền
       thường → báo rõ 1 dòng (10 phút / lần; sửa = lệnh A bằng Terminal (Admin)) — KHÔNG tự khởi động lại máy khách. Nhớ 60 giây."""
    if not _WIN or not PRIV_GUARD or EMU != "mumu" or not _is_admin(): return False
    now = time.time()
    if now - _PRIV.get("mt", 0) < 60: return False
    _PRIV["mt"] = now
    pr = {p: im.lower() for p, im in _img_pids(("mumunxmain.exe", "mumuvmmsvc.exe", "mumuvmmheadless.exe")).items()}
    wrong = {p: im for p, im in pr.items() if _elev(p) is False}
    if not wrong: return False
    did = False
    if "mumunxmain.exe" in wrong.values():
        did = bool(_mumu_main_fix("chương trình chính MuMu chạy KHÔNG quyền Admin (lẫn quyền → không bật được máy)"))
    hl = [p for p, im in wrong.items() if im == "mumuvmmheadless.exe"]
    if hl:
        if now - _PRIV.get("wt", 0) > 600:
            _PRIV["wt"] = now
            print(f"⚠ QUYEN: {len(hl)} máy ảo đang chạy KHÔNG quyền Admin (bật từ cửa sổ thường) → {EMU_NAME} có thể báo xung đột quyền, "
                  "không bật được máy khác. Sửa: chuột phải Start → Terminal (Admin) → dán lệnh A (bước 4b bật lại đúng quyền).", flush=True)
    elif "mumuvmmsvc.exe" in wrong.values() and "mumuvmmheadless.exe" not in pr.values():
        for p, im in wrong.items():
            if im == "mumuvmmsvc.exe": subprocess.run(["taskkill", "/PID", str(p), "/F"], capture_output=True, creationflags=NOWIN)
        print(f"   ({EMU_NAME}: dịch vụ máy ảo MuMuVMMSVC chạy quyền thường mà không máy nào dùng → đã tắt, bật máy sẽ mở lại bằng quyền Admin)",
              flush=True)
        time.sleep(2); did = True
    return did


def _hl_info(pids):
    """{pid: (số máy | -1, pid cha)} các tiến trình MuMuVMMHeadless trong pids — số máy đọc từ dòng lệnh (--comment
       MuMuPlayer-12.0-<số>). MuMu chạy 2 tiến trình / máy (vỏ + máy thật, cùng dòng lệnh) → dùng để gộp. Không đọc được → {}."""
    out = {}
    if not _WIN or not pids: return out
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'MuMuVMMHeadless.exe' } | ForEach-Object { '{0}|{1}|{2}' -f $_.ProcessId, $_.ParentProcessId, $_.CommandLine }"],
                           capture_output=True, timeout=40, creationflags=NOWIN)
        for ln in (r.stdout or b"").decode("utf-8", "replace").splitlines():
            q = ln.strip().split("|", 2)
            if len(q) < 3 or not q[0].isdigit() or int(q[0]) not in pids: continue
            cl = q[2]
            m = re.search(r"--comment\s+\"?[^\s\"]*?-(\d+)\"?(?:\s|$)", cl) or re.search(r"MuMuPlayer[^\s\"\\]*?-(\d+)(?![\d.])", cl)
            out[int(q[0])] = (int(m.group(1)) if m else -1, int(q[1]) if q[1].isdigit() else 0)
    except Exception: pass
    return out
def _hl_idx(pids): return {p: i for p, (i, _) in _hl_info(pids).items() if i >= 0}


def _vm_label(i, nm, pids):
    return f"{nm} (#{i})" if i is not None and int(i) >= 0 else f"{nm} (pid {pids[0] if pids else '?'})"


def _priv_report():
    """(phonectl Admin?, quyền bảng / dịch vụ, [(pid, tên file, quyền)] tiến trình chung của giả lập (chương trình chính, dịch vụ máy
       ảo…), [(số máy, tên, quyền, [pid])] máy đang chạy). Quyền: True / False / None. 17/11e2: MuMu — máy ảo đang chạy mà MuMuManager
       không báo vẫn được thấy qua tiến trình MuMuVMMHeadless (số máy đọc từ dòng lệnh; không đọc được → số -1)."""
    me = _is_admin()
    sv = [_elev(p) for p in _svc_pids()]
    svc = True if any(x is True for x in sv) else (False if any(x is False for x in sv) else None)
    allp = {p: im.lower() for p, im in _img_pids(EMU_IMGS.get(EMU, ())).items()}
    main = [(p, im, _elev(p)) for p, im in sorted(allp.items()) if im in _PNAME]
    vms = []
    try:
        if EMU == "mumu":
            try: info = _mumu_info() or {}
            except Exception: info = {}
            seen = set()
            for i, v in sorted(info.items()):
                pids = [int(x) for x in (v.get("headless_pid"), v.get("pid")) if str(x).strip().lstrip("-").isdigit() and int(x) > 0]
                if not _mumu_running(v): continue
                seen.update(pids)
                e = next((x for x in (_elev(p) for p in pids) if x is not None), None)    # máy ảo (MuMuVMMHeadless) quyết định, không đọc được → cửa sổ
                vms.append((i, str(v.get("name", "")), e, pids))
            extra = sorted(p for p, im in allp.items() if im == "mumuvmmheadless.exe" and p not in seen)
            if extra:
                hi = _hl_info(set(extra)); byidx = {}
                try:
                    for x in load().get("phones", []):
                        if str(x.get("idx", "")).strip().isdigit(): byidx[int(x["idx"])] = str(x.get("name", ""))
                except Exception: pass
                pos = {i: k for k, (i, _, _, _) in enumerate(vms)}                       # số máy → vị trí trong vms
                own = {q: k for k, (_, _, _, pp) in enumerate(vms) for q in pp}         # pid → vị trí
                for p in extra:                                                         # 17/11e3: tiến trình thứ 2 của máy đã biết → gộp
                    i, par = hi.get(p, (-1, 0))
                    k = pos.get(i) if i >= 0 else None
                    if k is None and par in own: k = own[par]
                    if k is None: k = next((own[q] for q, (_, qp) in hi.items() if qp == p and q in own), None)
                    if k is not None:
                        i0, nm0, e0, pp0 = vms[k]; vms[k] = (i0, nm0, e0 if e0 is not None else _elev(p), pp0 + [p]); own[p] = k; continue
                    vms.append((i, str((info.get(i) or {}).get("name") or byidx.get(i) or "máy ?"), _elev(p), [p]))
                    own[p] = len(vms) - 1
                    if i >= 0: pos[i] = len(vms) - 1
        else:
            for i, x in sorted((vms_sure(tries=1) or {}).items()):
                if not x.get("running"): continue
                pids = _vm_pids(i)
                ev = [e for e in (_elev(p) for p in pids) if e is not None]
                if pids: vms.append((int(i), str(x.get("name", "")), (True if any(ev) else False) if ev else None, pids))
    except Exception: pass
    return me, svc, main, vms


def _emu_alive(pid):
    """Tiến trình pid còn chạy VÀ là của giả lập (số PID có thể bị chương trình khác dùng lại)."""
    im = _proc_image(pid).lower()
    return bool(im) and any(k in im for k in _VM_IMAGES.get(EMU, ()))


def _android_off(p):
    """Tắt ÊM bằng Android (reboot -p): Android ghi xong dữ liệu rồi tắt → máy ảo tự thoát. Đi qua adb (không qua giả lập) nên vẫn làm
       được lúc giả lập báo xung đột quyền. Thử quyền shell rồi root."""
    s_ = serial(p)
    try:
        if (adb("-s", s_, "get-state", timeout=10).stdout or "").strip() != "device": adb_connect(p["port"])
        adb("-s", s_, "shell", "reboot -p", timeout=12)
        if (adb("-s", s_, "get-state", timeout=8).stdout or "").strip() == "device": adb("-s", s_, "shell", "su -c 'reboot -p'", timeout=12)
    except Exception: pass


def _kill_pids(pids):
    """Tắt cưỡng bức đúng các tiến trình (chỉ khi là của giả lập) → ['MuMuVMMHeadless.exe #123', …]."""
    out = []
    for pid in pids:
        im = _proc_image(pid)
        if im and any(k in im.lower() for k in _VM_IMAGES.get(EMU, ())):
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, creationflags=NOWIN); out.append(f"{im} #{pid}")
    return out


def _priv_leftovers(wait=60):
    """Đã tắt hết máy khách sai quyền: (1) tắt chương trình chính MuMu chạy sai quyền (nó giữ dịch vụ máy ảo sai quyền còn sống) →
       (2) chờ dịch vụ máy ảo MuMuVMMSVC chạy sai quyền tự thoát (≤ wait giây); còn → tắt CHỈ KHI không còn máy ảo nào chạy (còn máy
       đang chạy thì không đụng) → (3) mở lại chương trình chính bằng quyền Admin (lúc này không còn gì sai quyền → không báo xung đột).
       Trả ([tên file còn chạy sai quyền], đã mở lại chương trình chính?)."""
    if not _WIN or EMU != "mumu": return [], False
    imgs = ("mumuvmmsvc.exe", "mumunxmain.exe", "mumuvmmheadless.exe")
    def snap():
        pr = {p: im.lower() for p, im in _img_pids(imgs).items()}
        return pr, {p: im for p, im in pr.items() if _elev(p) is False}
    pr, wrong = snap()
    if not wrong: return [], False
    main_bad = [p for p, im in wrong.items() if im == "mumunxmain.exe"]
    for p in main_bad: subprocess.run(["taskkill", "/PID", str(p), "/F"], capture_output=True, creationflags=NOWIN)
    if main_bad: print("   … chương trình chính MuMu chạy quyền thường → đã tắt (mở lại bằng quyền Admin ở dưới)", flush=True)
    t0 = time.time()
    while "mumuvmmsvc.exe" in wrong.values() and time.time() - t0 < wait:
        time.sleep(3); pr, wrong = snap()
    if "mumuvmmsvc.exe" in wrong.values():
        if "mumuvmmheadless.exe" not in pr.values():
            for p, im in wrong.items():
                if im == "mumuvmmsvc.exe": subprocess.run(["taskkill", "/PID", str(p), "/F"], capture_output=True, creationflags=NOWIN)
            print("   … dịch vụ máy ảo MuMu (MuMuVMMSVC) còn chạy quyền thường, không máy nào dùng → đã tắt (bật máy sẽ mở lại bằng quyền Admin)", flush=True)
            time.sleep(3)
        else:
            print("   ⚠ dịch vụ máy ảo MuMu (MuMuVMMSVC) còn chạy quyền thường mà vẫn có máy ảo đang chạy → không đụng (bật máy có thể còn báo xung đột)", flush=True)
    redone = False
    if main_bad:
        _PRIV["mt"] = 0.0
        try: open(MUMU_MAIN_F, "w").write("0")             # bỏ giới hạn 3 phút: mở lại ngay
        except OSError: pass
        redone = bool(_mumu_main_fix("chạy sai quyền"))
    return sorted({im.lower() for p, im in _img_pids(imgs).items() if _elev(p) is False}), redone


def memuc(*a, timeout=300):
    """memuc chỉ xử lý 1 lệnh một lúc (chạy chồng → "read failed: 233") → xếp hàng bằng khoá + thử lại.
       memuc gặp số máy KHÔNG CÓ (VD "-i 7" khi không có máy 7, hay "-i None") thì làm NHẦM SANG MÁY #0 (đã thấy: rename -i 7 đổi tên máy #0)
       → chặn số máy sai ở đây; remove / rename còn kiểm tra máy số đó đang có trong listvms ngay trước khi chạy."""
    if EMU == "none" or emu_none():
        return subprocess.CompletedProcess([], 1, "", "không có giả lập (EMU=none)")
    iv = None
    if "-i" in a:
        k = a.index("-i"); iv = str(a[k + 1]).strip() if k + 1 < len(a) else ""
        if not iv.isdigit():
            return subprocess.CompletedProcess([], 1, "", f"bỏ lệnh {a[0]}: số máy không hợp lệ ({iv or 'trống'}) — không chạy để khỏi làm nhầm máy #0")
        # 16/11b: dấu "đang làm dở" (wake không bật chen ngang) — 16/11e: ghi lúc gửi lệnh tắt thật (_stop_marks), không ghi lúc còn chờ khoá
    if a and str(a[0]) == "start" and iv is not None:   # 27/11n: máy đang CHUYỂN sang máy chủ khác (đang chép ổ dữ liệu) → không lệnh nào được bật lại
        mv = _mv_moving_idx(iv)
        if mv: return subprocess.CompletedProcess([], 1, "", f"MOVING: máy {mv} đang chuyển sang máy chủ khác — không bật ở máy chủ này")
    if a and str(a[0]) == "start":                       # 17/11e: lẫn quyền Admin / quyền thường → giả lập báo xung đột, không bật được máy nào nữa
        pb = _priv_block()
        if pb: print("❌ " + pb, flush=True); return subprocess.CompletedProcess([], 1, "", pb)
        _priv_main_fix()
    if EMU == "mumu":
        c0 = str(a[0]) if a else ""
        if c0 == "start" and iv is not None: return _mumu_start(iv, timeout)     # khoá chỉ lúc gửi lệnh, chờ máy lên ngoài khoá
        if c0 == "stop" and iv is not None: return _mumu_stop(iv, timeout)
        return _mumu_locked(lambda: _mumu(a, timeout), wait=min(max(120, timeout), 260), long_op=c0 in ("create", "clone"))
    if EMU == "ld":
        lk = _Lock("memuc", wait=min(max(120, timeout), 260))
        try: lk.__enter__()
        except RuntimeError: _unstick_memuc(); lk = _Lock("memuc", wait=60); lk.__enter__()
        try:
            if iv is not None and a and str(a[0]) == "stop": _stop_marks(iv)       # 16/11e: ghi dấu lúc tắt thật (đã có khoá)
            return _ld(a, timeout)
        finally: lk.__exit__()
    r = None; long_op = bool(a) and str(a[0]) in _LONG_OPS
    for i in range(4):
        lk = _Lock("memuc", wait=min(max(120, timeout), 260))
        try: lk.__enter__()
        except RuntimeError:
            _unstick_memuc(); lk = _Lock("memuc", wait=60)
            try: lk.__enter__()
            except RuntimeError: return subprocess.CompletedProcess([], 1, "", "MEmu đang bận quá lâu (đợi khoá memuc) — thử lại sau")
        try:
            if iv is not None and str(a[0]) == "stop": _stop_marks(iv)            # 16/11e: ghi dấu lúc tắt thật (đã có khoá)
            if iv is not None and str(a[0]) in _IDX_CHECK:
                lv = run([os.path.join(MEMU, "memuc.exe"), "listvms"], 60)
                have = {ln.split(",")[0].strip() for ln in (lv.stdout or "").splitlines() if ln.strip()[:1].isdigit()}
                if iv not in have:
                    return subprocess.CompletedProcess([], 1, "", f"MEmu không có máy #{iv} (hoặc chưa đọc được danh sách) — không {a[0]}, tránh làm nhầm máy #0")
            if long_op: _long_mark(True)
            r = run([os.path.join(MEMU, "memuc.exe")] + list(a), timeout)
        finally:
            if long_op: _long_mark(False)
            lk.__exit__()
        o = (r.stdout or "") + (r.stderr or "")
        if "read failed" not in o and "connect failed" not in o.lower(): return r
        time.sleep(2 + 2 * i)
    return r
def adb(*a, timeout=60): return run([ADB] + list(a), timeout)

# ---------- trạng thái ----------
STATE_BAK = STATE + ".bak"                        # 17/11e3: bản sao lần ghi thành công gần nhất
STATE_ERR = os.path.join(HOME, "redroid", "phones_errors.log")
def _state_err(msg):
    try:
        os.makedirs(os.path.dirname(STATE_ERR), exist_ok=True)
        if os.path.isfile(STATE_ERR) and os.path.getsize(STATE_ERR) > 200000: os.replace(STATE_ERR, STATE_ERR + ".1")
        with open(STATE_ERR, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{os.getpid()}\t{' '.join(str(x) for x in sys.argv[1:3])}\t{msg}\n")
    except Exception: pass
def _read_list(path):
    """{"phones": [...]} · None = file chưa có · lỗi đọc / sai dạng → raise."""
    try:
        with open(path, "rb") as f: raw = f.read()
    except FileNotFoundError: return None
    if not raw.strip(): raise ValueError("file rỗng (0 byte)")
    d = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(d, dict) or not isinstance(d.get("phones"), list): raise ValueError("sai dạng (không có danh sách phones)")
    return d
def load():
    """Đọc redroid/phones.json. File chưa có (máy chủ mới) → danh sách rỗng.
       17/11e3: đọc lỗi (lệnh khác đang thay file / file hỏng) → thử lại ~2,5 giây → dùng bản sao phones.json.bak → vẫn không được →
       BÁO LỖI, không trả danh sách rỗng giả (trước: rỗng giả → nhận lại máy lạc tưởng mất hết máy → dựng lại danh sách, mất dấu ngủ
       và máy không tìm được theo tên — máy chủ 156 17/11 17:08)."""
    last = None
    for k in range(10):
        try:
            d = _read_list(STATE)
            return d if d is not None else {"phones": []}
        except Exception as e:
            last = e; time.sleep(0.25)
    _state_err(f"đọc phones.json lỗi: {type(last).__name__}: {last}")
    try:
        d = _read_list(STATE_BAK)
        if d is not None:
            print(f"   (phones.json đọc lỗi ({type(last).__name__}) → dùng bản sao phones.json.bak)", flush=True)
            return d
    except Exception: pass
    if isinstance(last, ValueError) and "0 byte" in str(last): return {"phones": []}     # file rỗng, không có bản sao: không còn gì để giữ
    raise RuntimeError(f"không đọc được redroid\\phones.json ({type(last).__name__}: {last}) — dừng, KHÔNG ghi gì để khỏi mất danh sách máy")
_DROPPED = set()          # tên máy CHÍNH lệnh này cố ý bỏ khỏi danh sách (xoá / quên / dọn) — save() không giữ lại
def drop_phone(st, name):
    _DROPPED.add(name); st["phones"] = [x for x in st["phones"] if x["name"] != name]
def save(st):
    # 14/11: nhiều lệnh phonectl chạy cùng lúc (tạo máy, nối lại adb, cho ngủ, chống kẹt…) — lệnh đọc danh sách TRƯỚC khi lệnh khác
    # thêm máy rồi ghi đè → MẤT DÒNG máy vừa tạo → bộ dọn máy thừa tưởng máy khách là máy thừa. Giờ: dòng đang có trên đĩa mà bản
    # sắp ghi không có (và lệnh này không cố ý bỏ) → giữ lại.
    # 17/11e3: 1 lệnh ghi 1 lúc (khoá phones_save) · file tạm RIÊNG mỗi lệnh (trước: chung phones.json.tmp → 2 lệnh ghi cùng lúc làm
    # hỏng file) · đọc file trên đĩa để gộp mà lỗi → load() báo lỗi → KHÔNG ghi · ghi xong giữ bản sao phones.json.bak.
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with _Lock("phones_save", wait=30):
        names = {x.get("name") for x in st.get("phones", [])}
        for x in load().get("phones", []):
            if x.get("name") not in names and x.get("name") not in _DROPPED: st["phones"].append(x)
        data = json.dumps(st, ensure_ascii=False, indent=1)
        tmp = f"{STATE}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(data); f.flush()
            try: os.fsync(f.fileno())
            except OSError: pass
        for k in range(20):
            try: os.replace(tmp, STATE); break
            except PermissionError:                     # Windows: lệnh khác đang mở file → chờ chút rồi thay
                if k == 19:
                    try: os.remove(tmp)
                    except OSError: pass
                    _state_err("không thay được phones.json (đang bị giữ)"); raise
                time.sleep(0.15)
        try:
            bt = f"{STATE_BAK}.{os.getpid()}.tmp"
            with open(bt, "w", encoding="utf-8") as f: f.write(data)
            os.replace(bt, STATE_BAK)
        except Exception: pass
def rec(name, st=None): return next((x for x in (st or load())["phones"] if x["name"] == name), None)
def now(): return datetime.datetime.now().astimezone()
def parse_dt(s):
    d = datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00")); return d if d.tzinfo else d.astimezone()
def fmt(dt): return dt.strftime("%d/%m/%Y %H:%M")
def port_of(idx):
    """Cổng adb của máy số idx. LDPlayer: 5555+2N · MEmu: 21503+10N · MuMu: đọc từ MuMu (thường 16384+32N)."""
    if EMU == "ld": return 5555 + 2 * int(idx)
    if EMU == "mumu":
        v = _mumu_info(fresh=False).get(int(idx)) or _mumu_info().get(int(idx)) or {}
        try: return int(v.get("adb_port"))
        except (TypeError, ValueError): return 16384 + 32 * int(idx)
    return 21503 + 10 * int(idx)
def vms_sure(tries=3):
    """vms() nhưng đọc lại khi danh sách rỗng (memuc bận / lỗi) — giả lập luôn có ít nhất 1 máy."""
    for k in range(tries):
        v = vms()
        if v: return v
        if k < tries - 1: time.sleep(2)
    return {}
def _new_vm(before, after, name=None):
    """Số máy VỪA tạo — chỉ nhận máy có TÊN mới xuất hiện thêm (máy cũ bị MEmu đánh lại số vẫn giữ tên → không bao giờ bị nhận nhầm).
       Ưu tiên máy mang tên đặt sẵn (memuc clone -r TÊN). Không có → None (chờ tiếp / đơn lỗi, an toàn)."""
    from collections import Counter
    old = {(i, x["name"]) for i, x in before.items()}
    extra = Counter(x["name"] for x in after.values()) - Counter(x["name"] for x in before.values())
    cand = [i for i, x in sorted(after.items()) if (i, x["name"]) not in old and extra.get(x["name"])]
    if name:
        hit = [i for i in cand if after[i]["name"] == name]
        if hit: return max(hit)
    return max(cand) if cand else None                   # máy mới luôn nằm cuối danh sách
def create_vm(android, name=None):
    """Tạo 1 máy ảo mới ĐÚNG bản Android → (kết quả lệnh, số máy hoặc None). Không tạo được đúng bản → lỗi (đơn được hoàn tiền),
       KHÔNG BAO GIỜ tạo nhầm bản khác (khách trả tiền Android 7 mà nhận Android 12).
       name: tên sẽ đặt cho máy (MEmu nhân bản đặt tên luôn lúc nhân bản → tìm lại máy chắc chắn theo tên)."""
    ver = norm_android(android)
    cur = vms_sure()
    if not cur and EMU == "ld":                            # 17/11a: LDPlayer vừa cài chưa có máy nào → tạo máy gốc rồi tạo tiếp (win8)
        r0 = memuc("ensurebase", timeout=240)
        if r0.returncode != 0:
            why = ((r0.stderr or "").strip() or "không rõ lý do")[-110:]
            return subprocess.CompletedProcess([], 1, "", f"không đọc được danh sách máy của {EMU_NAME} ({why}) — mở LDPlayer 1 lần, thấy có máy trong danh sách rồi thử lại"), None
        if "da_tao" in (r0.stdout or ""): print("   (LDPlayer chưa có máy nào → đã tạo máy gốc 'LDPlayer' — đừng xoá máy này)", flush=True)
        cur = vms_sure()
    if not cur: return subprocess.CompletedProcess([], 1, "", f"không đọc được danh sách máy của {EMU_NAME} — thử lại sau"), None
    has_tpl = any(x["name"] == tpl_name(ver) for x in cur.values())
    clone = False
    if EMU == "ld": r = memuc("create", "96", timeout=240)
    elif EMU == "mumu":
        if not has_tpl and ver != DEF_ANDROID:            # MuMu tạo mới = bản mặc định của MuMu (ANDROIDS[0]); bản khác phải có máy mẫu
            return subprocess.CompletedProcess([], 1, "", f"chưa có máy mẫu {tpl_name(ver)} (Android {ver}) trong MuMu"), None
        r = memuc("create", ver, timeout=300)
    else:
        tpl = next((i for i, x in sorted(cur.items()) if x["name"] == tpl_name(ver)), None)
        if tpl is not None:                               # MEmu: bản không có mã tạo sẵn (VD Android 12) → nhân bản máy mẫu
            clone = True
            if cur[tpl]["running"]:                       # máy mẫu đang bật → tắt hẳn rồi mới nhân bản
                memuc("stop", "-i", tpl, timeout=120)
                for _ in range(20):
                    if not (vms().get(tpl) or {}).get("running"): break
                    time.sleep(3)
            r = memuc(*(["clone", "-i", tpl] + (["-r", name] if name else [])), timeout=900)
            o = ((r.stdout or "") + (r.stderr or "")).lower()
            if name and "success" not in o and re.search(r"invalid|unknown|usage|param|argument|error", o):
                r = memuc("clone", "-i", tpl, timeout=900)       # memuc bản này không nhận "-r TÊN" → nhân bản thường
        elif ver in MEMU_CODES: r = memuc("create", MEMU_CODES[ver], timeout=240)
        else: return subprocess.CompletedProcess([], 1, "", f"MEmu không có sẵn Android {ver} — tạo máy mẫu {tpl_name(ver)}"), None
    o = ((r.stdout or "") + (r.stderr or "")).lower()
    m = None if clone else re.search(r"index\D*(\d+)", r.stdout or "")
    idx = int(m.group(1)) if m else None
    if idx is not None and idx in cur: idx = None          # số máy trong kết quả là máy CŨ → không tin, dò lại
    if idx is None and ("success" in o or r.returncode in (0, None)):
        t_end = time.time() + (240 if clone else 60)       # MEmu báo "clone vm finished" nhưng máy mới hiện trong danh sách có thể trễ
        while idx is None and time.time() < t_end:
            after = vms()
            if after: idx = _new_vm(cur, after, name)
            if idx is None: time.sleep(3)
    if idx is None:                                       # ghi danh sách máy lúc lỗi vào nhật ký → biết MEmu đặt máy mới ra sao
        after = vms()
        lst = " ".join(f"{i}:{x['name']}" for i, x in sorted(after.items()))
        r = subprocess.CompletedProcess(r.args, r.returncode or 1,
                                        (r.stdout or "").strip() + f" | không thấy máy mới trong {EMU_NAME} | máy hiện có: {lst[:170] or '(không đọc được)'}", r.stderr)
    return r, idx

def _pid_alive(pid):
    try:
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))      # PROCESS_QUERY_LIMITED_INFORMATION
        if not h: return False
        code = ctypes.c_ulong(); ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)); ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259                                              # STILL_ACTIVE
    except Exception: return True

class _Lock:            # khoá file: các lệnh memuc không chạy chồng nhau. Khoá của chương trình đã tắt → tự gỡ.
    def __init__(self, name, wait=600): self.p = os.path.join(HOME, "redroid", name + ".lock"); self.wait = wait
    def __enter__(self):
        os.makedirs(os.path.dirname(self.p), exist_ok=True)
        for _ in range(int(self.wait * 4)):
            try:
                self.fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(self.fd, str(os.getpid()).encode()); return self
            except FileExistsError:
                try:
                    pid = open(self.p).read().strip()
                    if (pid.isdigit() and not _pid_alive(pid)) or (not pid and time.time() - os.path.getmtime(self.p) > 30) \
                            or time.time() - os.path.getmtime(self.p) > 960: os.remove(self.p)
                except Exception: pass
                time.sleep(0.25)
        raise RuntimeError("đợi khoá quá lâu")
    def __exit__(self, *a):
        try: os.close(self.fd); os.remove(self.p)
        except Exception: pass

def _sb_patch(name, fields):
    """Báo web (Supabase) khi cổng máy đổi — MEmu có thể đánh lại số máy khi xoá máy khác."""
    try:
        import urllib.request, urllib.parse
        url = CONF["SUPABASE_URL"].rstrip("/") + "/rest/v1/cloud_phones?container=eq." + urllib.parse.quote(name)
        k = CONF["SUPABASE_SERVICE_KEY"]
        req = urllib.request.Request(url, data=json.dumps(fields).encode(), method="PATCH",
                                     headers={"apikey": k, "Authorization": "Bearer " + k, "Content-Type": "application/json", "Prefer": "return=minimal"})
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e: print("   (không báo được web:", e, ")")

def stream_url(port):
    import urllib.parse
    q = urllib.parse.quote; base = CONF.get("PUBLIC_BASE", "https://phone.cloudblue.vn").rstrip("/"); udid = f"127.0.0.1:{port}"
    ws = base.replace("https://", "wss://") + "/?action=proxy-adb&remote=" + q("tcp:8886", safe="") + "&udid=" + q(udid, safe="")
    return f"{base}/#!action=stream&udid={q(udid, safe='')}&player=webcodecs&ws={q(ws, safe='')}"

def IDX(p, _v=None):
    """Số máy MEmu THẬT của máy này — tìm theo TÊN mỗi lần (số máy trong MEmu có thể đổi). Đổi → cập nhật cổng + báo web."""
    v = _v if _v is not None else vms()
    hit = [i for i, x in v.items() if x["name"] == p["name"]]
    if not hit: return None
    i = hit[0]
    if int(p.get("idx", -1)) != i or int(p.get("port", 0)) != port_of(i):
        st = load(); q = rec(p["name"], st)
        if q:
            q["idx"], q["port"] = i, port_of(i); save(st)
            print(f"   ↪ {p['name']}: MEmu đổi số máy → #{i}, cổng {port_of(i)}")
            if p["name"].startswith("cp_"): _sb_patch(p["name"], {"port": port_of(i), "stream_url": stream_url(port_of(i))})
        p["idx"], p["port"] = i, port_of(i)
    return i

def vms():
    """{index: {name, running}} theo memuc listvms (index,tên,cửa sổ,đang chạy,pid,dung lượng)."""
    if EMU == "none" or emu_none(): return {}
    out = {}
    for line in (memuc("listvms", timeout=60).stdout or "").splitlines():
        p = line.split(",")
        if len(p) >= 4 and p[0].strip().isdigit():
            out[int(p[0])] = {"name": p[1].strip(), "running": p[3].strip() == "1"}
    return out
def is_running(name, p=None, _v=None):
    p = p or rec(name)
    if not p: return False
    v = _v if _v is not None else vms()
    i = IDX(p, v)
    return i is not None and bool(v[i]["running"])

def mem():
    class M(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong), ("avail", ctypes.c_ulonglong),
                    ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("x", ctypes.c_ulonglong)]
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.total / 2**30, m.avail / 2**30

HIDE = CONF.get("HIDE_WINDOWS", "1") == "1"      # 1 = cửa sổ giả lập của máy khách chạy ngầm (không lên thanh taskbar, đỗ gần hết ngoài màn hình)
PARK = (CONF.get("PARK") or "corner").strip().lower()    # corner: góc phải dưới màn hình chính, chỉ lộ PARK_SHOW điểm ảnh · screen: nằm hẳn trong màn hình
PARK_SHOW = max(4, int(CONF.get("PARK_SHOW", "24") or 24))
KEEP_PROP = "CloudBlueKeep"                      # bluestream đánh dấu cửa sổ phải nằm hẳn trong màn hình mới quay được → không dời đi
def park_xy(rc, mode=None):
    """Chỗ đỗ cửa sổ máy khách chạy ngầm (điểm ảnh thật) — GIỐNG HỆT park_xy trong bluestream.py.
       KHÔNG đỗ ở (-32000, -32000): đó là toạ độ Windows dành cho cửa sổ thu nhỏ → Windows Graphics Capture báo
       "The parameter is incorrect", không quay được (app màn đen)."""
    u = ctypes.windll.user32
    sw, sh = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    if (mode or PARK) == "screen": return max(0, sw - (rc[2] - rc[0])), max(0, sh - (rc[3] - rc[1]))
    return sw - PARK_SHOW, sh - PARK_SHOW
def hide_window(name, show=False):
    """Cho cửa sổ giả lập của máy khách chạy ngầm: kiểu tool window (không lên taskbar), đỗ ở góc phải dưới màn hình chính chỉ lộ
       PARK_SHOW điểm ảnh (PARK=screen: nằm hẳn trong màn hình), nằm dưới mọi cửa sổ. KHÔNG thu nhỏ (giả lập ngừng vẽ),
       KHÔNG đẩy ra (-32000, -32000) (Windows không cho quay → app màn đen). Cửa sổ ở chỗ đỗ cũ -32000 được dời sang chỗ mới."""
    if not HIDE and not show: return 0
    u = ctypes.windll.user32; found = []
    try: u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))      # toạ độ điểm ảnh thật (như bluestream) dù Windows đặt phóng to 125%…
    except Exception: pass
    PROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, _):
        n = u.GetWindowTextLengthW(h)
        if n:
            b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1); t = b.value
            if t == name or t.endswith(f"({name})") or t.endswith(f" {name}") or t == f"MEmu_{name}": found.append(h)
        return True
    u.EnumWindows(PROC(cb), 0)
    GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = -20, 0x80, 0x40000
    for h in found:
        ex = u.GetWindowLongW(h, GWL_EXSTYLE)
        if show:
            u.RemovePropW(h, KEEP_PROP)
            u.SetWindowLongW(h, GWL_EXSTYLE, (ex | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW); u.ShowWindow(h, 5)
            u.SetWindowPos(h, 0, 100, 100, 0, 0, 0x0001 | 0x0004)
            continue
        if u.GetPropW(h, KEEP_PROP): continue                                    # bluestream cần cửa sổ nằm trong màn hình → giữ nguyên
        rc = (ctypes.c_long * 4)(); u.GetWindowRect(ctypes.c_void_p(h), rc)
        px, py = park_xy(rc)
        if (ex & WS_EX_TOOLWINDOW) and abs(rc[0] - px) <= 2 and abs(rc[1] - py) <= 2: continue   # đã đỗ đúng chỗ → không đụng (không gián đoạn phát hình)
        if ex & WS_EX_TOOLWINDOW:                                                # đã chạy ngầm (VD chỗ đỗ cũ -32000) → chỉ dời chỗ, không ẩn/hiện
            u.SetWindowPos(h, 1, px, py, 0, 0, 0x0001 | 0x0010)                 # HWND_BOTTOM, giữ kích thước, không lấy focus
            continue
        u.ShowWindow(h, 0)                                                       # ẩn tạm để đổi kiểu cửa sổ (Windows chỉ đổi taskbar khi hiện lại)
        u.SetWindowLongW(h, GWL_EXSTYLE, (ex | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)
        u.SetWindowPos(h, 1, px, py, 0, 0, 0x0001 | 0x0010)
        u.ShowWindow(h, 4)                                                       # hiện lại (không lấy focus) → giả lập vẫn vẽ hình
    return len(found)

def serial(p): return f"127.0.0.1:{p['port']}"
def adb_connect(port): return adb("connect", f"127.0.0.1:{port}", timeout=20)
def ashell(name, script, port=None, timeout=60):
    p = rec(name); s = f"127.0.0.1:{port or p['port']}"
    if (adb("-s", s, "get-state", timeout=15).stdout or "").strip() != "device": adb_connect(port or p["port"])
    return adb("-s", s, "shell", script, timeout=timeout)

BROWSERS = ("com.android.chrome com.android.chromium org.mozilla.firefox com.brave.browser com.google.android.gm com.google.android.documentsui "
            "com.android.documentsui com.google.android.apps.nbu.files com.kiwibrowser.browser com.opera.browser "
            "com.microsoft.emmx mark.via.gp com.sec.android.app.sbrowser com.mi.android.globalFileexplorer com.UCMobile.intl")
# 04/12c · CỬA HÀNG PLAY HẾT VĂNG. Bản cũ (TUNE) cấm Play chạy nền (appops RUN_ANY_IN_BACKGROUND ignore + nhóm restricted) cho Play khỏi tự
#   cập nhật app. Play là app hệ thống nằm sẵn trong danh sách miễn tiết kiệm pin (dumpsys deviceidle whitelist: "system-excidle,com.android.vending")
#   — Cài đặt của Android KHÔNG BAO GIỜ cho khách cấm app như vậy, chỉ lệnh adb đặt được → Play rơi vào trạng thái nó không lường trước:
#   dịch vụ tải / cài / khôi phục app của Play (RestoreServiceV2, tải app…) bị Android chặn mỗi lần Play không đứng ở màn trước
#   (Android 12+: ForegroundServiceStartNotAllowedException → Play văng; Android 9: lệnh bật dịch vụ bị bỏ ngầm → tải / cài treo).
#   Khách báo 04/12: "vô CH Play nó toàn văng", Android 9 / 12 / 15 đều vậy. Nay: KHÔNG cấm nữa + máy đang bị cấm thì TRẢ LẠI 1 lần
#   (chỉ khi thấy "ignore"; Play đang ở màn trước thì để lượt sau — 5 phút / lần qua `phonectl perms`, và mỗi lần máy bật qua TUNE).
#   Đo trên MuMu Android 15: đổi ignore → allow không tắt Play (pid giữ nguyên).
PLAY_FREE_SH = ("case \"$(cmd appops get com.android.vending RUN_ANY_IN_BACKGROUND 2>/dev/null)\" in *ignore*) "
                "dumpsys window 2>/dev/null | grep mCurrentFocus | grep -q com.android.vending || "
                "{ cmd appops set com.android.vending RUN_ANY_IN_BACKGROUND allow; am set-standby-bucket com.android.vending active; } >/dev/null 2>&1;; esac")
# 10/12f · 🪶 MÁY NHẸ 2 (chủ shop: chỉ giữ CH Play và Chrome cho khách dùng, cắt giảm tối đa app hệ thống không cần thiết cho máy đỡ nặng).
#   Chỉ tắt (pm disable-user --user 0, KHÔNG gỡ — bật lại được bằng `phonectl lite --undo`), chỉ khi là app HỆ THỐNG đang bật (`pm list packages -s -e`),
#   bỏ qua app đang ở màn trước, chạy 1 lần / máy (dấu /data/local/tmp/.br_lite2; --undo đặt dấu .br_lite2_off để lượt canh 5 phút không tắt lại).
#   KHÔNG đụng cached_apps_freezer / doze / standby (TUNE cố ý tắt để treo game qua đêm). KHÔNG đổi bàn phím mặc định.
LITE2_PKGS = (
    # AOSP / máy ảo
    "com.android.camera2", "com.android.camera",
    "com.android.music", "com.android.calendar", "com.android.deskclock", "com.android.calculator2",
    "com.android.contacts", "com.android.dialer", "com.android.messaging", "com.android.mms",
    "com.android.email", "com.android.soundrecorder", "com.android.quicksearchbox", "com.android.htmlviewer",
    "com.android.printspooler", "com.android.bips", "com.android.printservice.recommendation",
    "com.android.dreams.basic", "com.android.dreams.phototable", "com.android.egg",
    "com.android.wallpaper.livepicker", "com.android.wallpaperbackup", "com.android.calllogbackup",
    "com.android.cellbroadcastreceiver", "com.android.cellbroadcastreceiver.module", "com.android.emergency",
    "com.android.stk", "com.android.traceur", "com.android.hotspot2.osulogin", "com.android.storagemanager",
    "com.android.bookmarkprovider", "com.android.smspush", "com.android.sharedstoragebackup",
    "com.android.wallpaper", "com.android.federatedcompute.services", "com.android.ondevicepersonalization.services",
    # Google (không phải lõi)
    "com.google.android.contacts", "com.google.android.dialer", "com.google.android.apps.messaging",
    "com.google.android.calendar", "com.google.android.deskclock", "com.google.android.apps.photos",
    "com.google.android.gm", "com.google.android.youtube", "com.google.android.apps.youtube.music",
    "com.google.android.music", "com.google.android.videos", "com.google.android.apps.maps",
    "com.google.android.apps.docs", "com.google.android.googlequicksearchbox", "com.google.android.apps.googleassistant",
    "com.google.android.apps.wellbeing", "com.google.android.marvin.talkback", "com.google.android.apps.tachyon",
    "com.google.android.apps.turbo", "com.google.android.as", "com.google.android.projection.gearhead",
    "com.google.ar.core", "com.google.android.apps.subscriptions.red", "com.google.android.apps.magazines",
    "com.google.android.keep",
    # Giả lập
    "com.mumu.acc", "com.nemu.oaidmanager", "com.netease.mumu.cloner",
    "com.android.flysilkworm", "com.android.ld.appstore",
)
LITE2_BROWSERS = ("com.android.browser", "org.chromium.browser")
LITE2_KEEP = frozenset((
    "com.android.vending", "com.google.android.gms", "com.google.android.gsf",
    "com.android.chrome", "com.android.chromium", "com.google.android.webview", "com.android.webview",
    "com.google.android.play.games", "app.lawnchair", "amirz.rootless.nexuslauncher", "com.android.launcher3",
    "com.android.settings", "com.android.systemui",
    "com.android.packageinstaller", "com.google.android.packageinstaller",
    "com.android.permissioncontroller", "com.google.android.permissioncontroller",
    "com.android.documentsui", "com.google.android.documentsui", "com.android.externalstorage",
    "com.android.providers.downloads", "com.android.providers.downloads.ui", "com.android.providers.media.module",
    "com.android.shell", "com.android.phone", "com.android.server.telecom",
    "com.android.managedprovisioning", "com.android.intentresolver", "com.android.photopicker",
    "com.android.wallpapercropper", "com.nemu.nlp", "com.mumu.shared.sdk",
    # 10/12z: MuMu CHẶN mọi lệnh cài APK (bấm file .apk trong Files / trình duyệt / ZArchiver…) rồi giao cho com.mumu.store cài
    #   (InstallLocalApkService) — tắt app này = bấm file APK KHÔNG có gì xảy ra (khách báo 10/12). Biểu tượng đã do CloudBlue Home ẩn (com.mumu.*).
    "com.mumu.store",
    # Thư viện ảnh: Android 9 / 12 chưa có trình chọn ảnh riêng (photopicker) → app / game chọn ảnh (ACTION_PICK) cần nó; không chạy ngầm nên không nặng máy
    "com.android.gallery3d", "com.android.gallery",
    "com.android.inputmethod.latin", "com.sohu.inputmethod.sogou.chuizi", "com.android.inputmethod.pinyin",
))
assert not (set(LITE2_PKGS) & LITE2_KEEP), "LITE2_PKGS trùng LITE2_KEEP"
assert not (set(LITE2_BROWSERS) & LITE2_KEEP), "LITE2_BROWSERS trùng LITE2_KEEP"
assert not any(p.startswith(("vn.cloudblue", "shop.blueroblox")) for p in LITE2_PKGS + LITE2_BROWSERS), "LITE2_PKGS chứa gói CloudBlue"
LITE2_SH = (
    "[ -f /data/local/tmp/.br_lite2_off ] || [ -f /data/local/tmp/.br_lite2 ] || { "
    "F=$(dumpsys window 2>/dev/null | grep -m1 mCurrentFocus); "
    "for p in " + " ".join(LITE2_PKGS) + "; do "
    "case \"$F\" in *\"$p/\"*) continue;; esac; "
    "pm list packages -s -e $p 2>/dev/null | grep -qx \"package:$p\" || continue; "
    "pm disable-user --user 0 $p >/dev/null 2>&1 && echo $p >> /data/local/tmp/.cb_lite2; "
    "done; "
    "if pm list packages -e com.android.chrome 2>/dev/null | grep -qx package:com.android.chrome; then "
    "for p in " + " ".join(LITE2_BROWSERS) + "; do "
    "case \"$F\" in *\"$p/\"*) continue;; esac; "
    "pm list packages -s -e $p 2>/dev/null | grep -qx \"package:$p\" && pm disable-user --user 0 $p >/dev/null 2>&1 && echo $p >> /data/local/tmp/.cb_lite2; "
    "done; fi; "
    "settings put global wifi_scan_always_enabled 0 >/dev/null 2>&1; "
    "settings put global ble_scan_always_enabled 0 >/dev/null 2>&1; "
    "settings put global network_recommendations_enabled 0 >/dev/null 2>&1; "
    "settings put global auto_update_apps 0 >/dev/null 2>&1; "
    "bmgr enable false >/dev/null 2>&1; "
    "touch /data/local/tmp/.br_lite2; }"
)


def lite2_plan(enabled_sys_pkgs, focus="", chrome_on=True):
    """Hàm thuần (10/12f): tập gói hệ thống đang bật → danh sách gói MÁY NHẸ 2 sẽ tắt (cùng luật với LITE2_SH)."""
    sys_on = set()
    for x in (enabled_sys_pkgs or ()):
        s = str(x or "").strip()
        if s.startswith("package:"): s = s[8:]
        if s: sys_on.add(s)
    foc = str(focus or "")
    foc_s = foc.strip()
    cands = LITE2_PKGS + (LITE2_BROWSERS if chrome_on else ())
    return [p for p in cands if p in sys_on and p not in LITE2_KEEP and not p.startswith(("vn.cloudblue", "shop.blueroblox"))
            and f"{p}/" not in foc and foc_s != p]


# 10/12z: máy đã bị tắt com.mumu.store (máy nhẹ 2 · ẩn app giả lập 03/12c) → BẬT LẠI (5 phút / lần qua `phonectl perms` + mỗi lần máy bật qua TUNE)
STORE_ON_SH = ("pm list packages -d 2>/dev/null | grep -qx package:com.mumu.store && pm enable com.mumu.store >/dev/null 2>&1; true")
PERM_SH = ("for p in " + BROWSERS + "; do pm path $p >/dev/null 2>&1 || continue; "
           "case \"$(appops get $p REQUEST_INSTALL_PACKAGES 2>/dev/null)\" in *allow*) ;; "
           "*) appops set $p REQUEST_INSTALL_PACKAGES allow >/dev/null 2>&1;; esac; done; " + PLAY_FREE_SH + "; " + LITE2_SH + "; " + STORE_ON_SH)

CLONE_BOOT_SH = ("m=$(sed -n 's/^MemTotal: *\\([0-9]*\\).*/\\1/p' /proc/meminfo 2>/dev/null); "
                 "if [ \"${m:-0}\" -ge 5767168 ] 2>/dev/null; then "
                 "for u in $(pm list users 2>/dev/null | sed -n 's/.*UserInfo{\\([0-9]*\\):CloneTab[0-9]*:.*/\\1/p'); do am start-user $u >/dev/null 2>&1 & done; fi; true")
TUNE = (# CLONE TAB cần Android cho phép nhiều người dùng (máy ảo mặc định chỉ 1) — mất khi khởi động lại nên đặt lại mỗi lần
        "[ \"$(getprop fw.max_users)\" = 8 ] || setprop fw.max_users 8; "
        # Trình cài đặt ban đầu của Google bị lỗi trên máy ảo (Android 9/10 kẹt ở MÀN ĐEN) → tắt nó + đánh dấu "đã cài đặt xong"
        "if pm path com.google.android.setupwizard >/dev/null 2>&1 && [ \"$(settings get secure user_setup_complete)\" != 1 ]; then "
        "settings put global device_provisioned 1; settings put secure user_setup_complete 1; "
        "pm disable com.google.android.setupwizard >/dev/null 2>&1; am start -a android.intent.action.MAIN -c android.intent.category.HOME >/dev/null 2>&1; fi; "
        # MÁY NHẸ: tắt app Google chạy ngầm khách không dùng (chuyển máy, sao lưu, khảo sát, đọc chữ, đồng bộ lịch/danh bạ) — tắt 1 lần, bật lại được
        "[ -f /data/local/tmp/.br_lite ] || { for p in com.google.android.apps.pixelmigrate com.google.android.apps.restore com.google.android.backuptransport "
        "com.google.android.carriersetup com.google.android.feedback com.google.android.partnersetup com.google.android.tts "
        "com.google.android.syncadapters.calendar com.google.android.syncadapters.contacts com.google.android.onetimeinitializer; do "
        "pm disable-user --user 0 $p >/dev/null 2>&1; done; touch /data/local/tmp/.br_lite; }; "
        # 10/12f · MÁY NHẸ 2: tắt thêm app hệ thống khách không dùng (chỉ giữ CH Play + Chrome), 1 lần / máy
        + LITE2_SH + "; " + STORE_ON_SH + "; "
        # hiệu ứng chuyển cảnh NHANH 0,5× (KHÔNG tắt hẳn = 0: launcher Android 12/15 của MuMu (Lawnchair) văng khi bấm nút đa nhiệm
        # và app bấm vào chỉ phóng to icon rồi KHÔNG MỞ — lỗi khách báo 09/11)
        "settings put global window_animation_scale 0.5; settings put global transition_animation_scale 0.5; "
        "settings put global animator_duration_scale 0.5; settings put global package_verifier_enable 0; "
        # cửa sổ nổi: mở nhiều app/tab cùng lúc (có hiệu lực sau lần khởi động lại máy kế tiếp). Android 13+ KHÔNG ép đổi cỡ + cho app không
        # đổi cỡ vào cửa sổ → Android thu nhỏ CẢ HÌNH game vừa cửa sổ (máy MuMu Android 15 thật: đúng chỗ, game không phải mở lại). 23/11d:
        # Android 12L trở xuống ÉP app đổi cỡ được — máy MuMu Android 12 thật vẽ cửa sổ kiểu thu hình lệch lên góc trên trái màn (bản 23/11b đặt
        # kiểu đó từ 12L); game kiểu cũ thì cpapi mở lại ngay trong tab cho vừa khung. Giống cpapi.win_conf_sh (WIN_SCM_SDK = 33).
        "settings put global enable_freeform_support 1; settings put global enable_sizecompat_freeform 1; "
        "if [ \"$(getprop ro.build.version.sdk)\" -ge 33 ] 2>/dev/null; then settings put global force_resizable_activities 0; "
        "settings put global enable_non_resizable_multi_window 1; else settings put global force_resizable_activities 1; fi; "
        # treo game qua đêm: không ngủ đông (doze), không xếp app vào nhóm hạn chế, không đóng băng app chạy nền
        "dumpsys deviceidle disable >/dev/null 2>&1; settings put global app_standby_enabled 0; "
        "settings put global adaptive_battery_management_enabled 0; settings put global always_finish_activities 0; "
        "device_config put activity_manager_native_boot use_freezer false >/dev/null 2>&1; "
        "settings put global cached_apps_freezer disabled; "
        # 23/11b: tab nhỏ nằm dưới app khác (bị che → Android coi là chạy nền) — nới số app chạy nền Android được giữ (mặc định 32)
        "device_config put activity_manager max_cached_processes 64 >/dev/null 2>&1; "
        # 22/12: chặn GMS ghi đè device_config (max_cached_processes / use_freezer) + tắt phantom process killer
        "device_config set_sync_disabled_for_tests persistent >/dev/null 2>&1; "
        "device_config put activity_manager max_phantom_processes 2147483647 >/dev/null 2>&1; "
        "settings put global settings_enable_monitor_phantom_procs false >/dev/null 2>&1; "
        # 04/12c: KHÔNG còn cấm Cửa hàng Play chạy nền (cấm làm Play văng / tải treo — xem PLAY_FREE_SH); máy đang bị cấm → trả lại
        + PLAY_FREE_SH + "; "
        "settings put global package_verifier_user_consent -1; settings put global upload_apk_enable 0; "
        "settings put global verifier_verify_adb_installs 0; settings put global stay_on_while_plugged_in 7; "
        "settings put system screen_off_timeout 2147483647; svc power stayon true; "
        # Trình duyệt bị MÀN ĐEN (máy ảo không có chip đồ hoạ): Firefox dùng WebRender phần mềm
        # (Chrome trên Android KHÔNG chạy được khi tắt GPU → đã bỏ cờ --disable-gpu cũ, nó làm Chrome văng ngay lúc mở)
        "rm -f /data/local/chrome-command-line /data/local/tmp/chrome-command-line /data/local/tmp/webview-command-line 2>/dev/null; "
        "for d in /data/data/org.mozilla.firefox/files/mozilla/*.default*; do [ -d \"$d\" ] || continue; "
        "grep -q webrender.software \"$d/user.js\" 2>/dev/null || { printf 'user_pref(\"gfx.webrender.software\", true);\\nuser_pref(\"layers.acceleration.disabled\", true);\\nuser_pref(\"gfx.canvas.accelerated\", false);\\n' >> \"$d/user.js\"; "
        "chown $(stat -c %u \"$d\"):$(stat -c %g \"$d\") \"$d/user.js\"; }; done 2>/dev/null; "
        # Cổng VPN: Android mở /dev/tun (docker chỉ có /dev/net/tun) → thiếu thì VPN báo "Failed to connect"
        "[ -c /dev/tun ] || { rm -f /dev/tun; mknod /dev/tun c 10 200; }; "
        # 14/12e · chống phóng to form chữ / game trên Cloud Phone: sửa font_scale lệch chuẩn (≠ 1.0 khi quá to > 1.15 hoặc quá nhỏ < 0.85)
        #   + đồng bộ lại cb_dpi_default khi máy đã nâng 2K (Override size) mà cb_dpi_default vẫn giữ mức cũ của 720p (tránh phóng to form EditText/WebView)
        "fs=$(settings get system font_scale 2>/dev/null); case \"$fs\" in ''|null|1|1.0|1.00|0.9*|1.0*|1.1|1.10|1.15) ;; *) settings put system font_scale 1.0 >/dev/null 2>&1;; esac; "
        # 10/12j · máy ≥ 5.5 GB: bật sẵn các hồ sơ bản clone (CloneTab…) → biểu tượng bản clone của CloudBlue Home 2 bấm là mở ngay sau khởi động lại.
        #   Máy 4 GB KHÔNG tự bật (tốn RAM) — bấm biểu tượng thì Home 2 tự xin bật hồ sơ.
        + CLONE_BOOT_SH + "; chmod 666 /dev/tun")

# 22/12 · cbkeep.sh — canh app/game đang mở (bản gốc duy nhất: windows/cbkeep.sh)
CBKEEP_V = "5"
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
# 30/12r3 · Windows chỉ nhận dòng lệnh ≤ 32.767 ký tự. Trước đây cả cbkeep.sh (base64) nằm trong TUNE / PERM_SH: từ cbkeep v3 (28/12) TUNE dài 34.047
#   → Windows từ chối CẢ lệnh: máy bật từ hôm đó không được tối ưu (chống ngủ đông, cửa sổ nổi, nhiều người dùng cho clone tab…); v4 thì PERM_SH cũng hỏng.
#   Nay TUNE / PERM_SH chỉ HỎI (in CBKEEP_NEED khi máy thiếu / khác bản), keep_put() gửi file theo khúc ngắn. test_3012r3_lenh_dai.py canh độ dài.
ADB_CMD_MAX = 30000
_CBKEEP_B64 = base64.b64encode(CBKEEP_SH.encode("utf-8")).decode("ascii")
KEEP_UP_SH = (
    # CBKEEP=0 (cả máy chủ) ghi "srv" vào .cbkeep_off → bật lại CBKEEP=1 thì gỡ dấu đó; .cbkeep_off đặt tay (nội dung khác) vẫn giữ tắt riêng máy đó
    "[ \"$(cat /data/local/tmp/.cbkeep_off 2>/dev/null)\" = srv ] && rm -f /data/local/tmp/.cbkeep_off; "
    "if [ ! -f /data/local/tmp/.cbkeep_off ] && command -v base64 >/dev/null 2>&1 && command -v setsid >/dev/null 2>&1; then "
    f"grep -qx 'CBKEEP_V={CBKEEP_V}' /data/local/tmp/cbkeep.sh 2>/dev/null || echo CBKEEP_NEED; "
    "if [ -f /data/local/tmp/cbkeep.sh ]; then _kp=$(cat /data/local/tmp/.cbkeep.pid 2>/dev/null); "       # bản cũ vẫn canh tiếp trong lúc chờ bản mới
    "if [ -z \"$_kp\" ] || ! kill -0 \"$_kp\" 2>/dev/null || ! tr '\\0' ' ' < \"/proc/$_kp/cmdline\" 2>/dev/null | grep -q cbkeep; then "
    "setsid sh /data/local/tmp/cbkeep.sh >/dev/null 2>&1 </dev/null & "
    "fi; fi; fi; true"
)
def keep_put_cmds(tmp="/data/local/tmp/.cbk_up.b64", part=12000):
    """30/12r3 · Các lệnh đưa cbkeep.sh vào máy: từng khúc base64, lệnh cuối kiểm đủ số byte + đúng bản rồi mới thay bản cũ, dừng vòng cũ, bật vòng mới."""
    d, n = "/data/local/tmp", len(CBKEEP_SH.encode("utf-8"))
    out = [f"printf %s {_CBKEEP_B64[i:i + part]} {'>>' if i else '>'} {tmp}" for i in range(0, len(_CBKEEP_B64), part)]
    out.append(
        f"base64 -d {tmp} > {d}/cbkeep.sh.new 2>/dev/null; rm -f {tmp}; "
        f"if [ \"$(wc -c < {d}/cbkeep.sh.new | tr -d ' ')\" = {n} ] && grep -qx 'CBKEEP_V={CBKEEP_V}' {d}/cbkeep.sh.new 2>/dev/null "
        f"&& mv -f {d}/cbkeep.sh.new {d}/cbkeep.sh && chmod 755 {d}/cbkeep.sh; then "
        f"_kp=$(cat {d}/.cbkeep.pid 2>/dev/null); [ -n \"$_kp\" ] && tr '\\0' ' ' < \"/proc/$_kp/cmdline\" 2>/dev/null | grep -q cbkeep && {{ kill -15 -\"$_kp\" 2>/dev/null || kill \"$_kp\" 2>/dev/null; }}; "
        f"rm -f {d}/.cbkeep.pid; setsid sh {d}/cbkeep.sh >/dev/null 2>&1 </dev/null & echo CBKEEP_OK; "
        f"else rm -f {d}/cbkeep.sh.new; echo CBKEEP_BAD; fi")
    return out
def keep_put(port):
    """30/12r3 · Máy thiếu / khác bản cbkeep.sh (KEEP_UP_SH in CBKEEP_NEED) → gửi bản hiện tại. True = máy đã nhận đủ và bật."""
    s_, o = f"127.0.0.1:{port}", ""
    for c_ in keep_put_cmds(f"/data/local/tmp/.cbk_{os.getpid()}.b64"):
        r = adb("-s", s_, "shell", c_, timeout=30); o = r.stdout or ""
        if r.returncode: break
    if "CBKEEP_OK" in o: return True
    print(f"   ⚠ {s_}: chưa gửi được cbkeep.sh v{CBKEEP_V}: {(o or r.stderr or '').strip()[:90]}", flush=True)
    return False
KEEP_OFF_SH = (
    "[ -f /data/local/tmp/.cbkeep_off ] || echo srv > /data/local/tmp/.cbkeep_off; "
    "_kp=$(cat /data/local/tmp/.cbkeep.pid 2>/dev/null); "
    "[ -n \"$_kp\" ] && tr '\\0' ' ' < \"/proc/$_kp/cmdline\" 2>/dev/null | grep -q cbkeep && { kill -15 -\"$_kp\" 2>/dev/null || kill \"$_kp\" 2>/dev/null; }; "
    "rm -f /data/local/tmp/.cbkeep.pid; true"
)
CBKEEP_ON = str(CONF.get("CBKEEP", "1")).strip() != "0"
KEEP_SH = KEEP_UP_SH if CBKEEP_ON else KEEP_OFF_SH
# 30/12r3 · dấu « đã tối ưu từ lần bật này » (theo boot_id). Máy đang chạy mà chưa có dấu = bật lúc TUNE còn bị Windows từ chối → PERM_SH in CB_TUNE_NEED,
#   grant_perms chạy TUNE bù 1 lần (mỗi máy tối đa 1 lần / giờ). Không đọc được boot_id thì thôi, không hỏi.
TUNED_SH = "cat /proc/sys/kernel/random/boot_id > /data/local/tmp/.cb_tuned 2>/dev/null"
TUNE_ASK_SH = ("_bi=$(cat /proc/sys/kernel/random/boot_id 2>/dev/null); _ta=$(cat /data/local/tmp/.cb_tune_ask 2>/dev/null); "
               "case \"$_ta\" in ''|*[!0-9]*) _ta=0;; esac; "
               "[ -n \"$_bi\" ] && [ \"$(cat /data/local/tmp/.cb_tuned 2>/dev/null)\" != \"$_bi\" ] && [ $(( $(date +%s) - _ta )) -gt 3600 ] && echo CB_TUNE_NEED; true")
TUNE += "; " + TUNED_SH + "; " + KEEP_SH
# 01/01r6 · #158 · DỌN RAM (chạy cùng lượt perms 5 phút / lần, adb shell thường):
#   1) com.mumu.acc bị MuMu giấu khỏi `pm list packages` nên LITE2_SH không tắt được → kiểm bằng pidof + tắt, ghi .cb_lite2 để lite --undo bật lại.
#   2) TRIM_SH: am kill app hệ thống đang nằm nền (mọi tiến trình oom_score_adj ≥ 900) ở 2 lượt liên tiếp (.cb_cu) và cách lần giết gần nhất ≥ 1800 giây (.cb_tr).
RAM_TRIM = str(CONF.get("RAM_TRIM", "1")).strip() != "0"
RAM_TRIM_PKGS = (
    "com.android.vending", "com.google.android.configupdater",
    "com.android.packageinstaller", "com.google.android.packageinstaller",
    "com.android.permissioncontroller", "com.google.android.permissioncontroller",
    "com.android.documentsui", "com.google.android.documentsui",
    "com.android.gallery3d", "com.mumu.store",
    "com.android.providers.calendar", "com.android.keychain",
    "com.android.managedprovisioning",
)
_RAM_TRIM_RX = "|".join(p.replace(".", r"\.") for p in RAM_TRIM_PKGS)
ACC_OFF_SH = (
    "if [ ! -f /data/local/tmp/.br_lite2_off ] && pidof com.mumu.acc >/dev/null 2>&1; then "
    "case \"$(pm disable-user --user 0 com.mumu.acc 2>&1)\" in *disabled*) "
    "grep -qx com.mumu.acc /data/local/tmp/.cb_lite2 2>/dev/null || echo com.mumu.acc >> /data/local/tmp/.cb_lite2;; esac; fi"
)
TRIM_SH = (
    "_tn=$(date +%s 2>/dev/null); case \"$_tn\" in ''|*[!0-9]*) _tn=0;; esac; "
    "_tr=$(cat /data/local/tmp/.cb_tr 2>/dev/null); case \"$_tr\" in ''|*[!0-9]*) _tr=0;; esac; "
    "if [ \"$_tr\" -eq 0 ] || [ \"$_tn\" -lt \"$_tr\" ] || [ $((_tn - _tr)) -ge 1800 ]; then "
    "_o=\" $(cat /data/local/tmp/.cb_cu 2>/dev/null) \"; "
    f"ps -A -o PID,NAME 2>/dev/null | grep -E ' ({_RAM_TRIM_RX})(:.*)?$' | {{ "
    "_al=\" \"; _bd=\" \"; "
    "while read -r _p _c; do _k=${_c%%:*}; _a=; "
    "[ -r \"/proc/$_p/oom_score_adj\" ] && read -r _a < \"/proc/$_p/oom_score_adj\" 2>/dev/null; "
    "case \"$_al\" in *\" $_k \"*) ;; *) _al=\"$_al$_k \" ;; esac; "
    "[ \"${_a:-0}\" -ge 900 ] 2>/dev/null || _bd=\"$_bd$_k \"; "
    "done; _nw=; _kd=0; "
    "for _k in $_al; do case \"$_bd\" in *\" $_k \"*) continue ;; esac; "
    "case \"$_o\" in *\" $_k \"*) am kill \"$_k\" >/dev/null 2>&1; _kd=1 ;; *) _nw=\"$_nw $_k\" ;; esac; "
    "done; printf '%s\\n' \"$_nw\" > /data/local/tmp/.cb_cu 2>/dev/null; "
    "[ \"$_kd\" = 1 ] && [ \"$_tn\" -gt 0 ] && printf '%s\\n' \"$_tn\" > /data/local/tmp/.cb_tr 2>/dev/null; "
    "}; fi; true"
)
RAM_SH = ACC_OFF_SH + "; " + TRIM_SH
_PERM_NO_RAM = PERM_SH + "; " + TUNE_ASK_SH + "; " + KEEP_SH
_PERM_WITH_RAM = PERM_SH + "; " + RAM_SH + "; " + TUNE_ASK_SH + "; " + KEEP_SH
PERM_SH += ("; " + RAM_SH if RAM_TRIM else "") + "; " + TUNE_ASK_SH + "; " + KEEP_SH
# Bản làm bù cho máy khách ĐANG MỞ: bỏ lệnh đưa cỡ chữ về 1.0 (đổi cỡ chữ làm app đang mở vẽ lại từ đầu) — lần bật máy sau TUNE vẫn sửa như cũ.
TUNE_LIVE = re.sub(r'fs=\$\(settings get system font_scale .*?esac; ', '', TUNE, count=1, flags=re.S)

# 01/01r6 · #158 · TẮT ADB THẬT trên máy ảo MuMu (Android 12 → 15): dừng dịch vụ adbd của Android, chạy adbd riêng ở cổng ngẫu nhiên chỉ nhận từ 10.0.2.2
#   + bẻ cổng 5555 bằng iptables nên máy chủ vẫn nối 127.0.0.1:<port> như cũ. Khởi động lại máy = về adbd thường.
CAO_SH = r"""#!/system/bin/sh
# cbao 1 (CloudBlue, 01/01r6) - tat THAT dich vu ADB cua Android trong may ao (game cam ADB vao duoc), may chu van dieu khien qua 1 tien trinh
# adbd rieng o cong ngau nhien, CHI nhan ket noi tu may chu (10.0.2.2); app trong may khong noi vao duoc. May khoi dong lai = tro ve nhu cu.
#   start = chay nen (goi bang root, tra ve ngay) | stop = tra lai nhu cu | fix = vong canh / adbd rieng chet thi tra lai nhu cu | st = trang thai
#   /data/local/tmp/.cb_ao = "<ban> <bat|khach|cho|loi|tat> <pid adbd rieng> <cong> <boot_id> <ly do>"
VER=1; umask 077
R=${CB_R:-}; T=$R/data/local/tmp; D=$R/data/adb/cbao; SF=$T/.cb_ao; L=$T/cbao.log; CG=$R/sys/fs/cgroup
AD=$R/apex/com.android.adbd/bin/adbd; [ -x "$AD" ] || AD=$R/system/bin/adbd
HIP=10.0.2.2; HHX=0202000A; OFF=$D/off; PF=$D/pid
BID=$(cat $R/proc/sys/kernel/random/boot_id 2>/dev/null); [ -n "$BID" ] || BID=-
now() { nw=; read -r nw _z < $R/proc/uptime; nw=${nw%%.*}; }
lg() { echo "$(date '+%d/%m %H:%M:%S') $*" >> $L; }
st() { echo "$VER $1 ${AP:-0} ${P:-0} $BID $2" > $SF.n; chown root:shell $SF.n 2>/dev/null; chmod 640 $SF.n; mv -f $SF.n $SF; }
alive() { case "$1" in ''|0|*[!0-9]*) return 1 ;; esac; [ -d "$R/proc/$1" ] && grep -q "$2" "$R/proc/$1/cmdline" 2>/dev/null; }
tcp() { cat $R/proc/net/tcp6 $R/proc/net/tcp 2>/dev/null; }
# cong $1 (hex) dang nghe / dang co may chu noi vao
lis() { tcp | grep -qi ":$1 0*:0000 0A "; }
con() { tcp | grep -qi ":$1 [0-9A-F]*$HHX:[0-9A-F]* 01 "; }
sysd() { [ "$(getprop init.svc.adbd)" = running ]; }
rule() {   # $1 = -I | -D | -C
  rn=1; [ "$1" = -I ] || rn=
  iptables -w -t nat $1 PREROUTING $rn -s $HIP -p tcp --dport 5555 -j REDIRECT --to-ports $P 2>/dev/null || r1=1
  iptables -w $1 INPUT $rn -p tcp --dport $P ! -s $HIP -j REJECT --reject-with tcp-reset 2>/dev/null || r1=1
  ip6tables -w $1 INPUT $rn -p tcp --dport $P -j REJECT 2>/dev/null || r1=1
}
rules_on() { r1=; rule -C; [ -z "$r1" ] && return 0; r1=; rule -D; r1=; rule -I; [ -z "$r1" ]; }
spawn() {
  setprop service.adb.listen_addrs "tcp:$P"
  for k in 1 0; do
    rc="runcon u:r:adbd:s0"; [ $k = 1 ] || rc=
    ( setsid env -i $(cat $D/env) $rc "$AD" --root_seclabel=u:r:su:s0 </dev/null >/dev/null 2>&1 & echo $! > $D/ap )
    i=0; while [ $i -lt 30 ]; do
      AP=; read -r AP < $D/ap 2>/dev/null
      if alive "$AP" adbd && lis $PX; then setprop service.adb.listen_addrs ""; echo -1000 > $R/proc/$AP/oom_score_adj 2>/dev/null; return 0; fi
      sleep 0.1; i=$((i + 1))
    done
    [ -n "$AP" ] && kill -9 $AP 2>/dev/null
  done
  AP=; setprop service.adb.listen_addrs ""; return 1
}
# tien trinh may chu da bat qua adb (cbkeep, proxy, phat hinh...) nam trong nhom cua adbd -> dua ra ngoai, dung adbd khong giet lay chung
cgout() {
  for p in $S; do
    c=$(sed -n 's/^0:://p' $R/proc/$p/cgroup 2>/dev/null); [ -n "$c" ] && [ "$c" != / ] && [ -f "$CG$c/cgroup.procs" ] || continue
    for q in $(cat "$CG$c/cgroup.procs" 2>/dev/null); do case " $S " in *" $q "*) ;; *) echo $q > $CG/cgroup.procs 2>/dev/null ;; esac; done
  done
}
back() {   # tra lai dich vu ADB nhu cu, roi thoat
  lg "tra lai dich vu ADB nhu cu ($1)"
  r1=; rule -D; sysd || start adbd
  i=0; while [ $i -lt 20 ]; do sysd && break; sleep 0.2; i=$((i + 1)); done
  [ -n "$AP" ] && { kill $AP 2>/dev/null; sleep 0.3; alive "$AP" adbd && kill -9 $AP 2>/dev/null; }
  AP=; st "${2:-tat}" "$1"; rm -f $PF $OFF; exit 0
}
go() {
  op=; [ -f $PF ] && read -r op _z < $PF
  if [ -n "$op" ] && [ "$op" != "$$" ] && alive "$op" cbao; then echo "DANG CHAY $op"; exit 0; fi
  mkdir -p $D; chmod 700 $D; echo "$$" > $PF; rm -f $OFF; echo -1000 > $R/proc/$$/oom_score_adj 2>/dev/null
  [ -f $L ] && [ "$(stat -c %s $L 2>/dev/null)" -gt 60000 ] 2>/dev/null && tail -n 120 $L > $L.n && mv -f $L.n $L
  [ -f $L ] || : > $L; chown root:shell $L 2>/dev/null; chmod 640 $L
  AP=; P=; S=$(pidof adbd)
  sysd && [ -n "$S" ] || { st cho "dich vu adbd chua chay"; rm -f $PF; exit 0; }
  con 15B3 || { st cho "may chu chua noi qua $HIP"; rm -f $PF; exit 0; }
  for p in $S; do tr '\000' '\n' < $R/proc/$p/environ 2>/dev/null | grep -v -e '^ANDROID_SOCKET_' -e '^ASH_STANDALONE' -e ' ' > $D/env; [ -s $D/env ] && break; done
  [ -s $D/env ] || { st loi "khong doc duoc moi truong adbd"; rm -f $PF; exit 0; }
  P=$((42000 + RANDOM % 17000)); i=0; PX=$(printf %04X $P)
  while tcp | grep -qi ":$PX " && [ $i -lt 50 ]; do P=$((P + 1)); PX=$(printf %04X $P); i=$((i + 1)); done
  spawn || { st loi "khong chay duoc adbd rieng"; rm -f $PF; exit 0; }
  rules_on || back "khong dat duoc luat mang" loi
  cgout; stop adbd; i=0
  while [ $i -lt 40 ] && sysd; do sleep 0.1; i=$((i + 1)); done
  sysd && back "khong dung duoc dich vu adbd" loi
  i=0; while [ $i -lt 90 ]; do con $PX && break; sleep 0.5; i=$((i + 1)); done
  con $PX || back "may chu khong noi lai duoc trong 45 giay" loi
  lg "da tat dich vu ADB cua Android; dieu khien rieng pid $AP cong $P"; st bat; now; T0=$nw; TC=$nw; TR=$nw; RS=0; SS=0; echo "BAT $AP $P"
}
loop() {
  while :; do
    sleep 5; now
    [ -f $OFF ] && back "may chu yeu cau"
    if ! alive "$AP" adbd; then
      RS=$((RS + 1)); lg "adbd rieng da dung -> bat lai (lan $RS)"
      [ $RS -le 6 ] || back "adbd rieng chet lien tuc" loi
      spawn || back "khong bat lai duoc adbd rieng" loi
      st bat
    fi
    if sysd; then   # co gi do bat lai dich vu ADB: khach tu bat trong Cai dat thi ton trong, con lai thi dung no
      if [ "$(settings get global adb_enabled 2>/dev/null)" = 1 ]; then [ "$KB" = 1 ] || { KB=1; lg "khach tu bat Go loi USB trong Cai dat -> de nguyen"; st khach; }
      else SS=$((SS + 1)); [ $SS -le 20 ] || back "dich vu ADB cu bi bat lai" loi; stop adbd; KB=; st bat; fi
    elif [ "$KB" = 1 ]; then KB=; st bat; fi
    [ $((nw - TR)) -ge 30 ] || continue
    TR=$nw; rules_on || lg "luat mang bi mat, dat lai khong duoc"
    if con $PX; then TC=$nw; RS=0; elif [ $((nw - TC)) -ge 240 ]; then back "4 phut khong co may chu noi vao"; fi
  done
}
case "$1" in
  start)
    [ "$(id -u)" = 0 ] || { echo CAO_NOROOT; exit 1; }
    mkdir -p $D; chmod 700 $D; [ "$0" = $D/cbao.sh ] || { cp "$0" $D/cbao.sh && chmod 700 $D/cbao.sh; } || { echo CAO_NOCP; exit 1; }
    S=$(pidof adbd); S=${S%% *}; ns=; [ -n "$S" ] && ns="nsenter -t $S -m"
    setsid $ns sh $D/cbao.sh go </dev/null >/dev/null 2>&1 &
    echo CAO_GO ;;
  go) echo $$ > $CG/cgroup.procs 2>/dev/null; go; loop ;;
  stop|fix)
    op=; read -r op _z < $PF 2>/dev/null; read -r v0 s0 AP P b0 _z < $SF 2>/dev/null
    case "$s0" in bat|khach) ;; *) echo CAO_KHONG_BAT; exit 0 ;; esac
    [ "$b0" = "$BID" ] || { echo CAO_KHONG_BAT; exit 0; }
    if alive "$op" cbao; then
      [ "$1" = stop ] || { alive "$AP" adbd && { echo CAO_CON; exit 0; }; }
      [ "$1" = stop ] && { touch $OFF; echo CAO_STOP; exit 0; }
      sleep 12; alive "$op" cbao && { echo CAO_CON; exit 0; }
    fi
    echo CAO_TRA; back "vong canh khong con" ;;
  st) cat $SF 2>/dev/null ;;
esac
"""
CAO_ON = str(CONF.get("CLOUD_ADB_OFF", "1")).strip() != "0"
CAO_V = 1
CAO_SDK = (31, 35)   # Android 12 → 15 (đã thử thật trên 12 và 15)
CAO_F = os.path.join(HOME, "redroid", "adb_off.json")
CAO_ST_F = os.path.join(HOME, "redroid", "adb_off_st.json")
CAO_FAIL_S = 21600
CAO_VIEW_S = 90
CAO_WAIT_S = 3600
CAO_BUDGET_S = 170
_CAO_B = CAO_SH.encode("utf-8")
_CAO_B64 = base64.b64encode(_CAO_B).decode("ascii")
_CAO_MD5 = hashlib.md5(_CAO_B).hexdigest()
_CAO_PKG_RX = re.compile(r"^[A-Za-z0-9_.]{3,120}$")
_CAO_NAME_RX = re.compile(r"^[\w.-]{1,64}$")
CAO_ASK_SH = (
    "_ao=$(cat /data/local/tmp/.cb_ao 2>/dev/null | tr '\\r\\n' '  '); "
    "_up=; [ -r /proc/uptime ] && read -r _up _z < /proc/uptime 2>/dev/null; _up=${_up%%.*}; "
    "_shz=$(pm path moe.shizuku.privileged.api 2>/dev/null | grep -c '^package:'); "
    "printf 'CB_AO|%s|%s|%s|%s|%s|%s|%s\\n' \"$_ao\" \"$(getprop init.svc.adbd 2>/dev/null)\" "
    "\"$(settings get global adb_enabled 2>/dev/null)\" \"$(getprop ro.build.version.sdk 2>/dev/null)\" "
    "\"${_up:-0}\" \"$(cat /proc/sys/kernel/random/boot_id 2>/dev/null)\" \"${_shz:-0}\"; true"
)

def cao_cfg(raw):
    """01/01r6 · #158 · Hàm thuần: chuẩn hoá cấu hình từ adb_off.json → {mode, pkgs, on, off, ram}."""
    if not isinstance(raw, dict):
        return {"mode": 0, "pkgs": (), "on": frozenset(), "off": frozenset(), "ram": 1}
    m = raw.get("mode", 0)
    if isinstance(m, bool):
        mode = 1 if m else 0
    else:
        try:
            mode = max(0, min(2, int(str(m).strip()) if isinstance(m, str) else int(m)))
        except (TypeError, ValueError, OverflowError):
            mode = 0
    pkgs, seen_p = [], set()
    vp = raw.get("pkgs")
    if isinstance(vp, (list, tuple, set, frozenset)):
        for x in vp:
            if not isinstance(x, str): continue
            s = x.strip()
            if s in seen_p or not _CAO_PKG_RX.fullmatch(s) or "." not in s or s.startswith(".") or s.endswith(".") or ".." in s:
                continue
            seen_p.add(s); pkgs.append(s)
            if len(pkgs) >= 60: break
    def _names(v):
        out = set()
        if isinstance(v, (list, tuple, set, frozenset)):
            for x in v:
                if not isinstance(x, str): continue
                s = x.strip()
                if not s or not _CAO_NAME_RX.fullmatch(s): continue
                out.add(s)
                if len(out) >= 2000: break
        return frozenset(out)
    rv = raw.get("ram", 1)
    ram = 0 if (rv is False or rv == 0 or (isinstance(rv, str) and rv.strip() == "0")) else 1
    return {"mode": mode, "pkgs": tuple(pkgs), "on": _names(raw.get("on")), "off": _names(raw.get("off")), "ram": ram}

def cao_want(name, cfg, pkgs=()):
    """01/01r6 · #158 · Hàm thuần: máy `name` có cần tắt thật ADB theo `cfg` và danh sách gói khách cài `pkgs` không?"""
    if not isinstance(cfg, dict): return False
    nm = str(name or "")
    if nm and nm in (cfg.get("off") or ()): return False
    if nm and nm in (cfg.get("on") or ()): return True
    m = cfg.get("mode", 0)
    if m == 2: return True
    if m == 1:
        wp = cfg.get("pkgs") or ()
        if not wp or not pkgs: return False
        ps = pkgs if isinstance(pkgs, (set, frozenset)) else set(pkgs)
        return any(k in ps for k in wp)
    return False

def cao_parse(o):
    """01/01r6 · #158 · Hàm thuần: đọc dòng cuối CB_AO|... từ đầu ra CAO_ASK_SH → dict hoặc None."""
    if not isinstance(o, str): return None
    hit = None
    for ln in o.replace("\r", "").splitlines():
        if ln.startswith("CB_AO|"): hit = ln
    if not hit: return None
    parts = hit.split("|")
    if len(parts) < 8: return None
    def _i0(x):
        try: return int(str(x).strip())
        except (TypeError, ValueError): return 0
    ao_s = "|".join(parts[1:-6]).strip()
    ver, st, pid, port, boot, why = 0, "", 0, 0, "", ""
    if ao_s:
        toks = ao_s.split(None, 5)
        if len(toks) >= 2:
            ver, st = _i0(toks[0]), toks[1]
            pid = _i0(toks[2]) if len(toks) > 2 else 0
            port = _i0(toks[3]) if len(toks) > 3 else 0
            boot = toks[4] if len(toks) > 4 else ""
            why = toks[5].strip() if len(toks) > 5 else ""
    svc, en, sdk_s, up_s, bid, shz_s = parts[-6:]
    return {
        "ver": ver, "st": st, "pid": pid, "port": port, "boot": boot, "why": why,
        "svc": svc.strip(), "en": en.strip(), "sdk": _i0(sdk_s),
        "up": _i0(up_s.strip().split(".", 1)[0]), "bid": bid.strip(), "shz": _i0(shz_s) > 0,
    }

def cao_plan(info, want, boot=False, seen_age=None, fail_age=None, wait_age=None):
    """01/01r6 · #158 · Hàm thuần: quyết định ('start'|'stop'|'', lý do) dựa trên trạng thái máy và cấu hình."""
    if not isinstance(info, dict): return "", "không đọc được"
    sdk = int(info.get("sdk") or 0)
    if not (CAO_SDK[0] <= sdk <= CAO_SDK[1]): return "", f"Android {sdk} chưa áp dụng"
    st = str(info.get("st") or ""); boot_s = str(info.get("boot") or ""); bid = str(info.get("bid") or "")
    on = st in ("bat", "khach") and bool(bid) and boot_s == bid
    if on:
        return ("", st) if want else ("stop", "web tắt")
    if not want: return "", ""
    if str(info.get("en") or "") == "1": return "", "khách bật Gỡ lỗi USB"
    if info.get("shz"): return "", "máy có Shizuku"
    svc = str(info.get("svc") or "")
    if svc != "running": return "", f"dịch vụ adbd: {svc or 'trống'}"
    if fail_age is not None and fail_age < CAO_FAIL_S: return "", "mới lỗi, chờ"
    if boot: return "start", "lúc máy bật"
    up = int(info.get("up") or 0)
    if up < 90: return "", "máy vừa bật"
    if seen_age is not None and seen_age < CAO_VIEW_S and up > 900 and (wait_age or 0) < CAO_WAIT_S:
        return "", "đang có người xem, chờ"
    return "start", ""

def cao_up_cmds(tmp=None, part=12000):
    """01/01r6 · #158 · Gửi CAO_SH theo từng khúc base64 ≤ 12000, giải mã ra /data/local/tmp/cbao_up.sh, kiểm đủ byte + md5sum."""
    tmp = tmp or f"/data/local/tmp/.cbao_{os.getpid()}.b64"
    d, n, md = "/data/local/tmp", len(_CAO_B), _CAO_MD5
    out = [f"printf %s {_CAO_B64[i:i + part]} {'>>' if i else '>'} {tmp}" for i in range(0, len(_CAO_B64), part)]
    out.append(
        f"base64 -d {tmp} > {d}/cbao_up.sh 2>/dev/null; rm -f {tmp}; "
        f"_m=$(md5sum {d}/cbao_up.sh 2>/dev/null); _m=${{_m%% *}}; "
        f"if [ \"$(wc -c < {d}/cbao_up.sh | tr -d ' ')\" = {n} ] && [ \"$_m\" = {md} ]; then "
        f"chmod 700 {d}/cbao_up.sh 2>/dev/null; echo CAO_UP_OK; "
        f"else rm -f {d}/cbao_up.sh; echo CAO_UP_BAD; fi")
    return out

def _cao_root(name, p, cmd, timeout=30):
    """01/01r6 · #158 · Chạy lệnh bằng ROOT (cmd KHÔNG được chứa dấu nháy đơn '): ưu tiên MuMuManager sh (không qua adb), thiếu CAO_ → adb su -c."""
    assert "'" not in cmd, "cmd trong _cao_root không được chứa dấu nháy đơn"
    out = ""
    try:
        p = p or rec(name) or {"name": name}
        if EMU == "mumu":
            try: i = IDX(p)
            except Exception: i = None
            if i is not None:
                try:
                    r = _mumurun(["sh", "-v", str(i), "-c", cmd], timeout)
                    out = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()
                    if "CAO_" in out: return out
                except Exception: pass
        port = (p or {}).get("port")
        if port:
            try:
                r = adb("-s", f"127.0.0.1:{port}", "shell", f"su -c '{cmd}'", timeout=timeout)
                o2 = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()
                if "CAO_" in o2 or not out: out = o2
            except Exception: pass
    except Exception: pass
    return out

CAO_LOCK_S = 180   # 01/01r8 · #158: khoá tệp theo tên máy khi bật cbao (tự hết hạn sau 180 giây)

def _cao_lock_try(name):
    """01/01r8 · #158 · Giữ khoá tệp theo tên máy tránh 2 tiến trình cùng chạy cao_start; tự hết hạn sau 180 giây."""
    safe = re.sub(r"[^\w.-]", "_", str(name or "")) or "x"
    lp = os.path.join(HOME, "redroid", f"cao_{safe}.lock")
    tok = f"{os.getpid()} {time.time():.3f} {threading.get_ident()}"
    try: os.makedirs(os.path.dirname(lp), exist_ok=True)
    except OSError: pass
    for _ in range(2):
        try:
            fd = os.open(lp, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try: os.write(fd, tok.encode("ascii"))
            finally: os.close(fd)
            return lp, tok
        except FileExistsError:
            stale = False
            try:
                raw = open(lp, encoding="ascii", errors="ignore").read().strip().split()
                pid = raw[0] if raw else ""
                ts = float(raw[1]) if len(raw) > 1 else os.path.getmtime(lp)
                if (time.time() - ts) > CAO_LOCK_S or (pid.isdigit() and not _pid_alive(pid)) \
                        or (not pid and (time.time() - os.path.getmtime(lp)) > 30):
                    stale = True
            except FileNotFoundError:
                continue
            except Exception:
                try: stale = (time.time() - os.path.getmtime(lp)) > CAO_LOCK_S
                except OSError: continue
            if stale:
                try: os.remove(lp)
                except OSError: return None, ""
                continue
            return None, ""
        except OSError:
            return None, ""
    return None, ""

def _cao_lock_rel(lp, tok):
    """01/01r8 · #158 · Thả khoá tệp nếu vẫn thuộc tiến trình / luồng này."""
    if not lp: return
    try:
        if open(lp, encoding="ascii", errors="ignore").read().strip() == tok:
            os.remove(lp)
    except OSError: pass

def cao_start(name, p, port):
    """01/01r6 · #158 · Gửi cbao.sh và bật ẩn ADB, chờ tối đa 75 giây tới khi st==bat và dịch vụ adbd dừng."""
    lp, tok = _cao_lock_try(name)                             # 01/01r8 · #158: không để 2 tiến trình cùng bật cbao trên 1 máy
    if not lp:
        print(f"   ⏳ {name}: tiến trình khác đang bật ẩn ADB — bỏ qua", flush=True)
        return None, "tiến trình khác đang bật ẩn ADB"
    try:
        s_ = f"127.0.0.1:{port}"
        try:                                                  # 01/01r8 · #158: lấy khoá xong hỏi lại — tránh tiến trình khác vừa bật xong rồi ta rm .cb_ao bật đè
            r0 = adb("-s", s_, "shell", CAO_ASK_SH, timeout=15)
            i0 = cao_parse(r0.stdout or "") if r0.returncode == 0 else None
        except Exception:
            i0 = None
        if i0 and i0["st"] in ("bat", "khach") and i0["bid"] and i0["boot"] == i0["bid"]:
            print(f"   🔌 {name}: ẩn ADB đã bật sẵn", flush=True)
            return True, ""
        o_up = ""
        for c_ in cao_up_cmds():
            r = adb("-s", s_, "shell", c_, timeout=30)
            o_up = (r.stdout or "") + (r.stderr or "")
            if r.returncode: break
        if "CAO_UP_OK" not in o_up:
            why = (f"gửi script lỗi: {' '.join(o_up.split())}" if o_up.strip() else "gửi script lỗi")[:80]
            print(f"   ⚠ {name}: chưa tắt được ADB: {why}", flush=True)
            return False, why
        ro = _cao_root(name, p, "rm -f /data/local/tmp/.cb_ao; sh /data/local/tmp/cbao_up.sh start; rm -f /data/local/tmp/cbao_up.sh", timeout=30)
        if "CAO_GO" not in ro:
            why = (" ".join(ro.split()) or "không có quyền root")[:80]
            print(f"   ⚠ {name}: chưa tắt được ADB: {why}", flush=True)
            return False, why
        t0 = time.time(); bad_prev = False; last_why = ""
        for _ in range(75):
            time.sleep(1)
            if bad_prev:
                try: adb_connect(port)
                except Exception: pass
            r = adb("-s", s_, "shell", CAO_ASK_SH, timeout=15)
            info = cao_parse(r.stdout or "") if r.returncode == 0 else None
            bad_prev = (r.returncode != 0 or info is None)
            if info:
                same_boot = bool(info["bid"]) and info["boot"] == info["bid"]
                if info["st"] == "bat" and same_boot and info["svc"] != "running":
                    try:
                        ko = adb("-s", s_, "shell", KEEP_SH, timeout=30).stdout or ""
                        if "CBKEEP_NEED" in ko: keep_put(port)
                    except Exception: pass
                    print(f"   🔌 {name}: đã tắt ADB của Android (game cấm ADB vào được)", flush=True)
                    return True, ""
                if same_boot and info["st"] in ("loi", "cho", "tat"):
                    last_why = (info["why"] or info["st"])[:80]
                    print(f"   ⚠ {name}: chưa tắt được ADB: {last_why}", flush=True)
                    return False, last_why
            if time.time() - t0 >= 75: break
        why = (last_why or "quá 75 giây chưa chuyển xong")[:80]
        print(f"   ⚠ {name}: chưa tắt được ADB: {why}", flush=True)
        return False, why
    finally:
        _cao_lock_rel(lp, tok)

def cao_stop(name, p, port):
    """01/01r6 · #158 · Dừng cbao và trả dịch vụ ADB Android về bình thường (chờ tối đa 20 giây)."""
    s_ = f"127.0.0.1:{port}"
    ro = _cao_root(name, p, "sh /data/adb/cbao/cbao.sh stop", timeout=30)
    if "CAO_KHONG_BAT" in ro: return True, "không bật"
    t0 = time.time(); bad_prev = False
    for _ in range(20):
        time.sleep(1)
        if bad_prev:
            try: adb_connect(port)
            except Exception: pass
        r = adb("-s", s_, "shell", CAO_ASK_SH, timeout=15)
        info = cao_parse(r.stdout or "") if r.returncode == 0 else None
        bad_prev = (r.returncode != 0 or info is None)
        if info and info["svc"] == "running":
            print(f"   🔌 {name}: đã bật lại ADB thường của Android", flush=True)
            return True, ""
        if time.time() - t0 >= 20: break
    why = (" ".join(ro.split()) or "quá 20 giây chưa thấy adbd chạy lại")[:80]
    print(f"   ⚠ {name}: chưa tắt chế độ ẩn ADB: {why}", flush=True)
    return False, why

def cao_fix(name, p):
    """01/01r6 · #158 · Cứu máy mất adb khi lần trước đang bật cbao (vòng canh / adbd riêng chết → trả adbd như cũ)."""
    ro = _cao_root(name, p, "sh /data/adb/cbao/cbao.sh fix", timeout=40)
    m = re.search(r"CAO_[A-Z0-9_]+", ro)
    return m.group(0) if m else (" ".join(ro.split()) or "CAO_ERR")[:80]

def _cao_cfg_load():
    try:
        with open(CAO_F, encoding="utf-8") as f: return json.load(f)
    except Exception: return None

def _cao_st_load():
    try:
        with open(CAO_ST_F, encoding="utf-8") as f: d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception: return {}

def _cao_st_save(d):
    try:
        keep = {str(x.get("name")) for x in (load().get("phones") or []) if isinstance(x, dict) and x.get("name")}
        d = {k: v for k, v in (d or {}).items() if k in keep and isinstance(v, dict)}
        os.makedirs(os.path.dirname(CAO_ST_F), exist_ok=True)
        with open(CAO_ST_F + ".new", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
        os.replace(CAO_ST_F + ".new", CAO_ST_F)
    except Exception: pass

_CAO_ST_LK = threading.Lock()
def _cao_st_put(name, cur):
    with _CAO_ST_LK:
        d = _cao_st_load()
        d[name] = cur
        _cao_st_save(d)

def cao_tick(name, port, o, boot=False):
    """01/01r6 · #158 · Đọc trạng thái CB_AO|, xét bật/tắt theo cấu hình web và ghi sổ CAO_ST_F. Không bao giờ ném lỗi."""
    try:
        if not CAO_ON or EMU != "mumu": return
        now_t = time.time()
        all_st = _cao_st_load()
        cur = dict(all_st.get(name) or {}) if isinstance(all_st.get(name), dict) else {}
        info = cao_parse(o)
        if info is None:
            cur.update(t=int(now_t), st=cur.get("st", ""), why="không đọc được")
            _cao_st_put(name, cur); return
        cfg = cao_cfg(_cao_cfg_load())
        st_cur = info["st"] if (info["bid"] and info["boot"] == info["bid"]) else ""
        on = st_cur in ("bat", "khach")
        sdk_ok = CAO_SDK[0] <= info["sdk"] <= CAO_SDK[1]
        p = rec(name) or {"name": name, "port": port}
        if cfg["mode"] == 1 and name not in cfg["on"] and name not in cfg["off"]:
            if on:
                want = bool(cfg["pkgs"])
            elif sdk_ok and cfg["pkgs"]:
                want = cao_want(name, cfg, _pkgs(p, third=True))
            else:
                want = False
        else:
            want = cao_want(name, cfg)
        seen_age = None
        try:
            _okv, seen_map = _viewers()
            ts = float((seen_map or {}).get(str(port)) or 0)
            if ts > 0: seen_age = max(0.0, now_t - ts)
        except Exception: pass
        fail_t = cur.get("fail_t")
        fail_age = (now_t - float(fail_t)) if isinstance(fail_t, (int, float)) and fail_t > 0 else None
        want_t = cur.get("want_t")
        wait_age = (now_t - float(want_t)) if isinstance(want_t, (int, float)) and want_t > 0 else None
        act, why = cao_plan(info, want, boot=boot, seen_age=seen_age, fail_age=fail_age, wait_age=wait_age)
        if on or not want:
            cur.pop("want_t", None)
        elif act == "" and why == "đang có người xem, chờ" and not want_t:
            cur["want_t"] = int(now_t)
        if act == "start":
            if not boot and (now_t - _HEAL_T0) > CAO_BUDGET_S:
                cur.update(t=int(now_t), st=st_cur or "cho", why="hết giờ lượt này, để lượt sau", boot=info["bid"])
                _cao_st_put(name, cur); return
            fresh = _cao_st_load().get(name) or {}
            if fresh.get("st") in ("bat", "khach") and info["bid"] and fresh.get("boot") == info["bid"] and (fresh.get("t") or 0) >= int(now_t):
                return                                        # 01/01r8 · #158: tiến trình khác vừa bật xong trong lúc lượt này đang xét
            ok_s, why_s = cao_start(name, p, port)
            if ok_s is None: return                           # 01/01r8 · #158: tiến trình khác đang giữ khoá bật → không ghi đè lỗi
            if ok_s:
                cur.pop("fail_t", None); cur.pop("want_t", None)
                cur.update(t=int(time.time()), st="bat", why="", boot=info["bid"])
            else:
                cur["fail_t"] = int(time.time())
                cur.update(t=int(time.time()), st="loi", why=why_s, boot=info["bid"])
        elif act == "stop":
            ok_x, why_x = cao_stop(name, p, port)
            cur.pop("want_t", None)
            cur.update(t=int(time.time()), st=("tat" if ok_x else st_cur), why=("" if ok_x else why_x), boot=info["bid"])
        else:
            if on:
                cur.update(t=int(now_t), st=st_cur, why=info["why"], boot=info["bid"])
            else:
                st_out = st_cur
                why_out = why
                if not st_out:
                    if why in ("đang có người xem, chờ", "máy vừa bật"): st_out = "cho"
                    elif why == "mới lỗi, chờ": st_out = "loi"; why_out = cur.get("why") or why
                    elif why == "khách bật Gỡ lỗi USB": st_out = "khach"
                cur.update(t=int(now_t), st=st_out, why=why_out, boot=info["bid"])
        _cao_st_put(name, cur)
    except Exception: pass

def android_ready(port, wait=120):
    """Android SẴN SÀNG THẬT (dịch vụ settings + package chạy) — sys.boot_completed vẫn = 1 khi giao diện đang khởi động lại
    (sau đặt ảnh nền) nên không tin được; chạy tối ưu lúc đó là mất hết."""
    t0 = time.time()
    while time.time() - t0 < wait:
        o = (adb("-s", f"127.0.0.1:{port}", "shell", "settings get global device_provisioned; pm path android", timeout=15).stdout or "")
        if "package:" in o and "rror" not in o and "an't find" not in o: return True
        time.sleep(3)
    return False
def tune(name, port=None):
    """Tối ưu máy (máy nhẹ, tắt hiệu ứng, chống ngủ đông…) — KIỂM TRA đã ăn chưa, chưa thì làm lại (tối đa 3 lần)."""
    port = port or (rec(name) or {}).get("port")
    if not port: return False
    for _t in range(3):
        android_ready(port)
        try:
            if "CBKEEP_NEED" in (adb("-s", f"127.0.0.1:{port}", "shell", TUNE, timeout=120).stdout or ""): keep_put(port)
        except Exception: pass
        o = (adb("-s", f"127.0.0.1:{port}", "shell", "settings get global animator_duration_scale; [ -f /data/local/tmp/.br_lite ] && echo LITE", timeout=15).stdout or "")
        try: anim_ok = abs(float((o.split() or ["x"])[0]) - 0.5) < 0.01
        except ValueError: anim_ok = False
        if anim_ok and "LITE" in o: return True
        time.sleep(10)
    print(f"   ⚠ {name}: chưa tối ưu được hết (sẽ làm lại lần khởi động sau)", flush=True)
    return False
_HEAL_T0 = time.time()
def grant_perms(name, port=None, heal=True, ao=True):
    port = port or (rec(name) or {}).get("port")
    if not port: return
    s_ = f"127.0.0.1:{port}"
    try:
        cfg = cao_cfg(_cao_cfg_load())
        cmd = (PERM_SH if RAM_SH in PERM_SH else _PERM_WITH_RAM) if (RAM_TRIM and cfg["ram"]) else _PERM_NO_RAM
        do_ao = bool(ao and CAO_ON and EMU == "mumu")
        if do_ao: cmd += "; " + CAO_ASK_SH
        r = adb("-s", s_, "shell", cmd, timeout=60)
        o = r.stdout or ""
        if heal and "CB_TUNE_NEED" in o and time.time() - _HEAL_T0 < 150:       # máy bật từ lúc TUNE còn bị từ chối → tối ưu bù (lượt perms tối đa 300 giây)
            o += adb("-s", s_, "shell", "date +%s > /data/local/tmp/.cb_tune_ask; " + TUNE_LIVE, timeout=90).stdout or ""
            print(f"   ⚙ {name}: tối ưu bù sau khi bật máy", flush=True)
        if "CBKEEP_NEED" in o: keep_put(port)
        if do_ao:
            if "CB_AO|" in o:
                cao_tick(name, port, o)
            elif r.returncode != 0:
                all_st = _cao_st_load()
                cur = all_st.get(name) if isinstance(all_st.get(name), dict) else {}
                now_t = time.time()
                fix_t = cur.get("fix_t")
                if cur.get("st") in ("bat", "khach") and (not isinstance(fix_t, (int, float)) or now_t - float(fix_t) > 600):
                    res = cao_fix(name, rec(name) or {"name": name, "port": port})
                    cur = dict(cur); cur["fix_t"] = int(now_t); cur["t"] = int(now_t)
                    if res == "CAO_TRA": cur["st"] = "tat"; cur["why"] = "tự cứu adbd"
                    _cao_st_put(name, cur)
                    print(f"   🔧 {name}: adb không trả lời (đang bật ẩn ADB) → cao_fix: {res}", flush=True)
    except Exception: pass

WP = os.path.join(HOME, "wallpaper.png")
_WPV = {}
def wp_ver():
    """Mã phiên bản ảnh nền (đổi file wallpaper.png → mã đổi)."""
    try:
        st = os.stat(WP); k = (st.st_size, int(st.st_mtime))
        if _WPV.get("k") != k: _WPV.update(k=k, v=hashlib.md5(open(WP, "rb").read()).hexdigest()[:12])
        return _WPV["v"]
    except OSError: return "0"
# 28/11f · ẢNH NỀN ANDROID 13+ (user 28/11 14:11: máy Android 15 hiện ảnh nền mặc định của MuMu, không có ảnh CloudBlue). MuMu Android 15 bật
#   root bằng KernelSU — lệnh su bị GIẤU với adb shell → cách chép file ảnh nền bằng su không chạy. Nay: cài app trợ giúp cbwp.apk (vn.cloudblue.wp,
#   quyền SET_WALLPAPER như mọi app ảnh nền, không biểu tượng — nguồn .github/wp-check, thử trên máy ảo Android 12 / 13 / 15 trong CI) → chép ảnh
#   vào thư mục của app → app đặt ảnh nền bằng WallpaperManager (Android tự vẽ lại NGAY, không khởi động lại giao diện, không cần root) → GỠ app.
#   Dấu /data/local/tmp/.br_wp2 = "<mã ảnh> <id ảnh nền Android>": ảnh CloudBlue bản mới chỉ thay khi ảnh nền hiện tại vẫn là ảnh CloudBlue lần trước
#   (cùng id) — khách đã tự đổi ảnh nền thì giữ. Android ≤ 12 giữ cách cũ (đang chạy tốt). App lỗi / chưa có file → cách cũ. WALLPAPER_APP=0 = tắt.
WPA_FILE = ("cbwp.apk", "a0fde7a1db4ec9e30f13c5ba810ef1e7")                                # md5 ghim: file lạ / sai bản không bao giờ cài vào máy khách
WPA_PKG = "vn.cloudblue.wp"
WPA_SVC = WPA_PKG + "/.Svc"
WPA_EXT = f"/sdcard/Android/data/{WPA_PKG}/files"
def _wpa_local():
    """windows/cbwp.apk trên máy chủ (tải từ GitHub nếu thiếu / sai md5). None = chưa dùng được."""
    import urllib.request
    fn, want = WPA_FILE
    if len(want) != 32: return None
    fp = os.path.join(HOME, "redroid", fn)
    if _fmd5(fp) == want: return fp
    for url, hdr in ((CPSU_API + fn, {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
                     (CPSU_RAW + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"})):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=90) as r: d = r.read()
            if hashlib.md5(d).hexdigest() == want:
                os.makedirs(os.path.dirname(fp), exist_ok=True)
                with open(fp + ".tmp", "wb") as f: f.write(d)
                os.replace(fp + ".tmp", fp); return fp
        except Exception: pass
    return None
WP_ID_RX = re.compile(r"System wallpaper state:[^\n]*\n(?:[^\n]*\n){0,4}?[^\n]*?User 0: id=(\d+)")
def _wp_cur_id(s_):
    """10/12d · mã hình nền HỆ THỐNG đang dùng (dumpsys wallpaper, không cần root). "" = không đọc được."""
    o = adb("-s", s_, "shell", "dumpsys wallpaper 2>/dev/null | head -40", timeout=20).stdout or ""
    m = WP_ID_RX.search(o.replace("\r", ""))
    return m.group(1) if m else ""
def _wp_by_app(name, s_, ver, force=False):
    """Đặt ảnh nền bằng app trợ giúp. True = vừa đặt · False = đang đúng ảnh CloudBlue · None = không làm được (dùng cách cũ).
       10/12d (chủ 10/12 "bắt buộc phải có nền thương hiệu, không để lộ là giả lập"): hết "giữ ảnh khách tự đổi" — MuMu tự đặt lại ảnh logo của nó
       (mã hình nền đổi) bị tưởng là khách đổi → máy kẹt nền MuMu mãi. Nay: mã hình nền đang dùng khác mã ảnh CloudBlue đã đặt → đặt lại."""
    o = (adb("-s", s_, "shell", "cat /data/local/tmp/.br_wp2 2>/dev/null", timeout=15).stdout or "").split()
    have_ver = o[0] if o else ""; have_id = o[1] if len(o) > 1 and o[1].isdigit() else ""
    if not force and have_ver == ver and have_id:
        cur = _wp_cur_id(s_)
        if not cur or cur == have_id: return False           # đúng ảnh CloudBlue (hoặc không đọc được mã → không đụng)
        print(f"   🖼 {name}: hình nền bị đổi (mã {cur} ≠ ảnh CloudBlue {have_id}) → đặt lại ảnh CloudBlue", flush=True)
    if_id = None
    apk = _wpa_local()
    if not apk: return None
    tmp = "/data/local/tmp/cbwp.apk"
    adb("-s", s_, "push", apk, tmp, timeout=120)
    io = adb("-s", s_, "shell", f"pm install -r --user 0 {tmp} 2>&1", timeout=180).stdout or ""
    if "Success" not in io:
        adb("-s", s_, "shell", f"pm uninstall {WPA_PKG} >/dev/null 2>&1", timeout=60)
        io = adb("-s", s_, "shell", f"pm install -r --user 0 {tmp} 2>&1", timeout=180).stdout or ""
    adb("-s", s_, "shell", f"rm -f {tmp}", timeout=15)
    if "Success" not in io:
        print(f"   ({name}: chưa cài được app ảnh nền: {io.strip()[-120:]} — dùng cách cũ)", flush=True); return None
    res = ""
    try:
        adb("-s", s_, "shell", f"mkdir -p {WPA_EXT}; rm -f {WPA_EXT}/res.txt {WPA_EXT}/wp.png", timeout=30)
        adb("-s", s_, "push", WP, f"{WPA_EXT}/wp.png", timeout=120)
        _wcmd = (f"am start-foreground-service --user 0 -n {WPA_SVC}" + (f" --ei if_id {if_id}" if if_id is not None else "") + " >/dev/null 2>&1")
        adb("-s", s_, "shell", _wcmd, timeout=30)
        for _i in range(60):
            res = (adb("-s", s_, "shell", f"cat {WPA_EXT}/res.txt 2>/dev/null", timeout=15).stdout or "").strip()
            if res: break
            if _i == 10:
                adb("-s", s_, "shell", f"am startservice --user 0 -n {WPA_SVC}" + (f" --ei if_id {if_id}" if if_id is not None else "") + " >/dev/null 2>&1", timeout=30)
            time.sleep(0.5)
    finally:
        adb("-s", s_, "shell", f"pm uninstall {WPA_PKG} >/dev/null 2>&1", timeout=60)       # gỡ ngay — ảnh nền vẫn giữ
    w = res.split()
    if w[:1] == ["OK"] and len(w) > 1 and w[1].isdigit():
        adb("-s", s_, "shell", f"echo '{ver} {w[1]}' > /data/local/tmp/.br_wp2", timeout=15)
        print(f"   🖼 {name}: đã đặt ảnh nền CloudBlue (Android 13+, không khởi động lại giao diện)", flush=True); return True
    if w[:1] == ["SKIP"]:                                      # (không còn gửi if_id → app không trả SKIP; giữ để máy chạy app bản cũ)
        print(f"   ({name}: app ảnh nền bỏ qua (SKIP) — lần canh sau đặt lại)", flush=True); return False
    print(f"   ({name}: app ảnh nền chưa đặt được: {res[:120] or 'không trả lời'} — dùng cách cũ)", flush=True)
    return None

WP_FILE = ("wallpaper.png", "85164d8c8c6ae56ffe440f0b991b2cff")        # 10/12d: ảnh nền CloudBlue (cá voi + nền đa giác, chủ chọn 10/12 10:38) — md5 ghim
_WPS = {}
def wp_sync():
    """10/12d · tải windows/wallpaper.png đúng md5 ghim về máy chủ (máy chủ cũ còn ảnh lúc cài). Mỗi tiến trình hỏi 1 lần. True = đã đúng / vừa tải."""
    if "ok" in _WPS: return _WPS["ok"]
    import urllib.request
    fn, want = WP_FILE
    if _fmd5(WP) == want: _WPS["ok"] = True; return True
    for url, hdr in ((CPSU_API + fn, {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
                     (CPSU_RAW + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"})):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=90) as r: d = r.read()
            if hashlib.md5(d).hexdigest() == want:
                with open(WP + ".tmp", "wb") as f: f.write(d)
                os.replace(WP + ".tmp", WP); _WPV.clear()
                print("   🖼 đã tải ảnh nền CloudBlue mới về máy chủ", flush=True)
                _WPS["ok"] = True; return True
        except Exception: pass
    _WPS["ok"] = False; return False
def set_wallpaper(name, port, force=False, gentle=False):
    """Ảnh nền CloudBlue cho máy: chép thẳng vào file ảnh nền của Android (cần root) rồi khởi động lại giao diện ~30 giây.
       Mỗi máy chỉ đặt 1 lần cho mỗi phiên bản ảnh. Ra ảnh mới → máy đang dùng ảnh nền cũ của mình được chép sẵn ảnh mới,
       KHÔNG khởi động lại (khách không bị gián đoạn) — ảnh mới hiện từ lần khởi động sau. Khách đã TỰ ĐỔI ảnh nền → giữ ảnh của khách.
       28/11f: Android 13+ → app trợ giúp cbwp.apk (xem _wp_by_app), lỗi mới về cách này.
       10/12c gentle=True (lượt tự áp dụng cho MỌI máy đang chạy, chủ 10/12 "nền áp dụng all máy"): KHÔNG BAO GIỜ khởi động lại giao diện
       (khách đang treo game không bị văng) — Android 12+ đặt ngay bằng app, Android cũ hơn chỉ chép sẵn ảnh (hiện từ lần bật máy sau)."""
    if CONF.get("WALLPAPER", "1") != "1": return False
    try: wp_sync()                                             # 10/12d: ảnh mới chưa có trên máy chủ → tải về trước
    except Exception: pass
    if not os.path.isfile(WP): return False
    s_ = f"127.0.0.1:{port}"; ver = wp_ver(); quiet = False
    android_ready(port, 45)
    try: sdk = int((adb("-s", s_, "shell", "getprop ro.build.version.sdk", timeout=15).stdout or "0").strip() or 0)
    except (ValueError, AttributeError): sdk = 0
    if CONF.get("WALLPAPER_APP", "1") == "1" and sdk >= 31:
        r = _wp_by_app(name, s_, ver, force)
        if r is not None: return r
    if not force:
        o = adb("-s", s_, "shell", "[ -f /data/local/tmp/.br_wp ] && echo \"Y:$(cat /data/local/tmp/.br_wp)\"", timeout=15).stdout or ""
        if "Y:" in o:
            has_real = adb("-s", s_, "shell", "su -c '[ -s /data/system/users/0/wallpaper ] && echo HAS_WP' 2>/dev/null", timeout=15).stdout or ""
            if o.split("Y:", 1)[1].strip() == ver and ("HAS_WP" in has_real or "HAS_WP" not in has_real and sdk < 29):
                if "HAS_WP" in has_real: return False
            same = adb("-s", s_, "shell", "su -c 'cmp -s /data/system/users/0/wallpaper_orig /data/local/tmp/br_wp.png && echo SAME'", timeout=30).stdout or ""
            if "SAME" in same:
                if CONF.get("WALLPAPER_UPDATE", "1") != "1":
                    adb("-s", s_, "shell", f"echo {ver} > /data/local/tmp/.br_wp", timeout=15); return False
                quiet = True
            elif "HAS_WP" in has_real:
                adb("-s", s_, "shell", f"echo {ver} > /data/local/tmp/.br_wp", timeout=15); return False
    if gentle: quiet = True                                    # 10/12c: chỉ chép sẵn, không khởi động lại giao diện
    adb("-s", s_, "push", WP, "/data/local/tmp/br_wp.png", timeout=120)
    sc = ("D=/data/system/users/0; mkdir -p $D; "
          "cp /data/local/tmp/br_wp.png $D/wallpaper && chown system:system $D/wallpaper && chmod 600 $D/wallpaper && "
          "for f in wallpaper_orig wallpaper_lock wallpaper_lock_orig; do cp /data/local/tmp/br_wp.png $D/$f; chown system:system $D/$f; chmod 600 $D/$f; done && "
          f"rm -f $D/wallpaper_info.xml && restorecon $D/wallpaper* 2>/dev/null; echo {ver} > /data/local/tmp/.br_wp && sync && echo WP_OK")
    if quiet:
        so = adb("-s", s_, "shell", "su -c '" + sc + "'", timeout=60).stdout or ""
        if "WP_OK" in so:
            print(f"   🖼 {name}: đã chép ảnh nền CloudBlue mới (hiện từ lần khởi động sau)", flush=True)
            return True
    if gentle:
        print(f"   ({name}: chưa chép được ảnh nền (su lỗi) — để lần bật máy sau)", flush=True); return False
    if EMU == "ld":
        so = adb("-s", s_, "shell", "su -c '" + sc + "'", timeout=60).stdout or ""
        if "WP_OK" in so:
            i = next((k for k, x in vms().items() if x["name"] == name), None)
            if i is not None:
                adb("disconnect", s_, timeout=15)
                _ldrun(["reboot", "--index", i], 60); time.sleep(20)
            print(f"   🖼 {name}: đã đặt ảnh nền CloudBlue", flush=True)
            return True
    else:
        sp = _ss_pid(port)
        so = adb("-s", s_, "shell", "su -c '" + sc + "'", timeout=60).stdout or ""
        if "WP_OK" in so:
            adb("-s", s_, "shell", "su -c 'stop; sleep 2; start'", timeout=60)
            print(f"   🖼 {name}: đã đặt ảnh nền CloudBlue", flush=True)
        elif CONF.get("WALLPAPER_APP", "1") == "1":
            r = _wp_by_app(name, s_, ver, True)
            if r is not None: return r
            print(f"   ⚠ {name}: chưa đặt được ảnh nền (su lỗi & app ảnh nền không chạy)", flush=True); return False
        else:
            print(f"   ⚠ {name}: chưa đặt được ảnh nền (su lỗi)", flush=True); return False
    time.sleep(8)
    if EMU != "ld":
        # 16/11k: "stop; start" chỉ khởi động lại GIAO DIỆN — sys.boot_completed vẫn = 1 → bản cũ tưởng xong ngay, giao máy cho khách
        # lúc giao diện còn đang lên (khách mở máy: "DeadSystemException", màn đen). Giờ chờ system_server mới + màn khởi động tắt.
        if not _fw_wait(port, sp, 180): print(f"   ({name}: giao diện chưa lên lại sau 3 phút — vẫn làm tiếp)", flush=True)
        return True
    t0 = time.time()
    while time.time() - t0 < 180:
        adb_connect(port)
        if booted(port): break
        time.sleep(3)
    return True

def auto_dpi(res):
    w, h = (int(x) for x in res.split("x")); return max(160, min(640, round(min(w, h) / 2.25)))
def clamp_fps(v):
    try: v = int(v)
    except Exception: v = 30
    return min(max(v, 10), 120)

def _host_ram():
    try: return mem()[0]
    except Exception: return 0.0
if EMU == "mumu":
    # MuMu (Android 12 / 15): trần 1 máy 16GB · 32 nhân = mức cao nhất MuMu cho (giống giới hạn bán trên web: bảng giá → android_limits).
    MAX_RAM = float(CONF.get("MEMU_MAX_RAM") or 16)
    MAX_CPU = int(float(CONF.get("MEMU_MAX_CPU") or 32))
else:
    MAX_RAM = float(CONF.get("MEMU_MAX_RAM", "8" if EMU == "ld" else "16") or 16)     # MEmu (Android 7 / 12) tối đa 16GB/máy · LDPlayer 9 (Android 9) tối đa 8GB
    MAX_CPU = int(float(CONF.get("MEMU_MAX_CPU", "8" if EMU == "ld" else "16") or 8))  # MEmu tối đa 16 nhân · LDPlayer 9 tối đa 8 nhân
LD_MEM = (256, 512, 768, 1024, 1536, 2048, 3072, 4096, 6144, 8192, 12288, 16384)
# MuMu: máy cloud luôn "chạy nền" (cửa sổ ẩn) → mặc định MuMu TẠM DỪNG app + HẠ FPS khi cửa sổ không ở trước → game tải hình rất chậm.
#   app_keptlive = giữ app chạy nền · dynamic_adjust_frame_rate = tự hạ FPS (tắt) · force_discrete_graphics = bắt dùng card rời (RTX)
#   vertical_sync = chờ màn hình (tắt) · prevent_sleep = không cho Windows ngủ. Tắt cả bộ: MUMU_PERF=0 trong cloudphone.conf
MUMU_PERF = {} if CONF.get("MUMU_PERF", "1") == "0" else {
    # app_keptlive = "giữ app chạy nền" của MuMu: TẮT — MuMu Android 15 mở MỖI APP thành 1 tab = 1 màn hình riêng, luồng hình chỉ thấy
    # màn chính → khách bấm app không thấy mở (lỗi khách báo 09/11, bật từ 08/11). Android tự giữ app chạy nền như bình thường.
    "app_keptlive": "false", "dynamic_adjust_frame_rate": "false", "force_discrete_graphics": "true", "vertical_sync": "false", "prevent_sleep": "true",
    # root_permission = "Enable root" (Developer options) của MuMu: BẬT cho mọi máy — máy nào bật lại (start / ramfix / khoidonglai /
    # perfset lúc tắt) là có root (09/11: nhiều máy bấm "Root máy" không ăn vì MuMu chỉ cho ghi lúc máy TẮT).
    "root_permission": "true"}
# ---------- 03/12a: MÀN BỊ GIẢ LẬP VẼ HỎNG (rác màu: hình nền / icon / ảnh thành nhiễu, chữ vẫn nét) ----------
# 28/11 đã đo: ảnh chụp thẳng trong Android cũng rác → lỗi VẼ của giả lập (card), không phải bộ nén / mạng; tắt hẳn rồi bật lại là hết.
# Bản 02/12 ghi các khoá không có trong MuMu (graphics_render_mode, astc_texture, gpu_memory_optimization…) và renderer_mode = "directx"
# (MuMu chỉ có "vk" = Speed+ / Vulkan và "dx" = Compatible+ / DirectX) → không sửa được gì. Bản này:
#   · máy vừa bật mà màn đã rác → TỰ tắt hẳn rồi bật lại (khách chưa kịp dùng), tối đa GFX_BOOT_TRIES lần     (tắt: GFX_BOOT_CHECK=0)
#   · máy bị lặp lại ≥ GFX_DX_AFTER lần trong GFX_DAYS ngày → lần bật kế chuyển RIÊNG máy đó sang "dx" — cách MuMu khuyên khi lỗi hiển thị
#     (0 = không tự chuyển) · ép mọi máy: MUMU_RENDERER=dx (hoặc vk) trong cloudphone.conf
#   · mỗi lần bắt được ghi 1 dòng vào logs\gfx-events.log (giờ, máy, độ nhiễu, lúc nào, % VRAM) để biết có đi theo card đầy hay không
def _cnum(k, d, lo, hi, cast=float):
    try: return max(lo, min(hi, cast(CONF.get(k, "") or d)))
    except (TypeError, ValueError): return d
MUMU_RENDERER = {"dx": "dx", "directx": "dx", "vk": "vk", "vulkan": "vk"}.get(str(CONF.get("MUMU_RENDERER", "")).strip().lower(), "")
GFX_BOOT = CONF.get("GFX_BOOT_CHECK", "1") != "0"
GFX_BAD = _cnum("GFX_BAD", 0.30, 0.05, 1.0)
GFX_BOOT_TRIES = _cnum("GFX_BOOT_TRIES", 2, 0, 3, int)
GFX_DX_AFTER = _cnum("GFX_DX_AFTER", 2, 0, 99, int)
GFX_DAYS = 7
GFX_LOG = os.path.join(HOME, "logs", "gfx-events.log")
# ---------- 18/11 → 19/11: BỘ NHỚ MÁY KHÁCH THEO CẤU HÌNH ----------
# Khách báo máy chỉ còn 3GB. MuMu: máy mẫu tpl_a12 / tpl_a15 tạo ở "chế độ ổ nhỏ" (mini_disk) → máy nhân bản ra đều vậy: /data là ext4
# 2,9GB nằm trên phân vùng đã lớn sẵn (sdc3: 128GB Android 12 · 931GB Android 15). Chỉ tắt mini_disk rồi khởi động lại KHÔNG nới (thử
# trên máy thử win5 18/11). Cách nới: resize2fs <ổ /data> <N>G bằng ROOT ngay lúc máy đang chạy — chỉ LỚN lên (không bao giờ thu nhỏ),
# dữ liệu giữ nguyên, khách không bị ngắt. Thử trên máy thử win5 19/11: 2,9GB → 19,6GB trong 1 giây, khởi động lại 2 lần vẫn giữ (cả
# Android 12 lẫn 15). Root: Android 12 qua "su -c" · Android 15 (KernelSU, không có su cho adb) qua "adb root" đúng 1 lệnh rồi "adb unroot"
# (DISK_ADBROOT=0: không dùng).
# Chủ máy 19/11: CHỈ MÁY MỚI, máy cũ để nguyên · bộ nhớ MIỄN PHÍ theo cấu hình (DISK_TIERS, mặc định RAM < 4GB → 8GB · 4–7GB → 13GB ·
# từ 8GB → 16GB) · khách MUA THÊM được (SQL v40 + web, admin bật / tắt + đặt giá).
#   · create --disk N (cloudphoned truyền cỡ web đã tính) → máy mới có dấu disk_new = N → lần đầu lên (wait_boot) thì nới, xong bỏ dấu.
#   · disk TÊN --gb N (cloudphoned gọi khi khách mua thêm / nâng RAM lên bậc cao hơn) → máy đang chạy: nới ngay · đang tắt / ngủ: hẹn lần bật.
#   · máy cũ (không có dấu) KHÔNG BAO GIỜ bị đụng, trừ khi khách mua thêm hoặc admin gõ đúng tên: `phonectl bonho --sua TÊN`.
#   · ổ máy chủ còn < DISK_HOST_MIN_GB trống → không nới, chỉ báo · không có root → báo, thử lại lần bật sau (tối đa 5 lần).
# Tắt hẳn: DISK_FIX=0 · bậc: DISK_TIERS=0:8,4:13,8:16 · trần 1 máy: DISK_MAX_GB=64.
DISK_TIERS_DEF = "0:8,4:13,8:16"             # 19/11 chủ máy: RAM < 4GB → 8GB · 4–7GB → 13GB · từ 8GB → 16GB (khách mua thêm thì cao hơn)
def _disk_tiers(txt):
    """"RAM_tối_thiểu:GB,…" → [(ram, gb)] tăng dần. Sai dạng → bậc mặc định."""
    out = []
    try:
        for part in str(txt or "").replace(";", ",").split(","):
            if not part.strip(): continue
            r, g = part.split(":"); out.append((max(0.0, float(r)), max(4, min(512, int(float(g))))))
    except (ValueError, TypeError): out = []
    return sorted(out) or _disk_tiers(DISK_TIERS_DEF)
DISK_TIERS = _disk_tiers(CONF.get("DISK_TIERS") or DISK_TIERS_DEF)
try: DISK_MAX = max(8, min(512, int(float(CONF.get("DISK_MAX_GB", "64") or 64))))
except ValueError: DISK_MAX = 64
def disk_tier(ram):
    """Bộ nhớ MIỄN PHÍ (GB) của máy theo RAM — theo DISK_TIERS (cùng bậc với web: cloudphone_pricing.disk_tiers)."""
    try: r = float(ram or 0)
    except (TypeError, ValueError): r = 0.0
    gb = DISK_TIERS[0][1]
    for t, g in DISK_TIERS:
        if r >= t: gb = g
    return min(gb, DISK_MAX)
DISK_FIX = str(CONF.get("DISK_FIX", "1")).strip() != "0"
try: DISK_HOST_MIN = float(CONF.get("DISK_HOST_MIN_GB", "30") or 30)
except ValueError: DISK_HOST_MIN = 30.0
DG_ADBROOT = str(CONF.get("DISK_ADBROOT", "1")).strip() != "0"       # 0 = không dùng "adb root" (khi đó máy Android 15 / KernelSU không nới được)
DG_LOG = os.path.join(HOME, "redroid", "disk_events.log")
_DG_DEV = re.compile(r"^/dev/block/[A-Za-z0-9_.\-/]{1,60}$")
_DG_ROOT = {}                                                  # cổng → cách chạy root được ("su -c" / "su 0 sh -c" / "")
_DG_SAID = set()                                               # (tên máy, mã) đã báo trong lệnh này
_DG_STATE_SH = ("df -k /data 2>/dev/null | tail -n +2 | head -1; echo @@; mount 2>/dev/null | grep ' /data ' | head -1; echo @@; "
                "D=$(mount 2>/dev/null | grep ' /data ' | head -1 | cut -d' ' -f1); [ -n \"$D\" ] && cat /sys/class/block/${D##*/}/size 2>/dev/null")
def _dg_state(port):
    """/data của máy đang chạy (chỉ đọc, không cần root) → {total, avail (byte), dev, fs, part (byte)} — thiếu thì None / ''."""
    out = {"total": None, "avail": None, "dev": "", "fs": "", "part": None}
    try: o = adb("-s", f"127.0.0.1:{port}", "shell", _DG_STATE_SH, timeout=20).stdout or ""
    except Exception: return out
    parts = (o.split("@@") + ["", "", ""])[:3]
    t = parts[0].split()
    if len(t) >= 4 and t[1].isdigit() and t[3].isdigit(): out["total"], out["avail"] = int(t[1]) * 1024, int(t[3]) * 1024
    m = parts[1].split()
    if len(m) >= 5 and m[1] == "on" and m[2] == "/data" and m[3] == "type": out["dev"], out["fs"] = m[0], m[4]
    elif len(m) >= 3 and m[1] == "/data": out["dev"], out["fs"] = m[0], m[2]
    z = parts[2].split()
    if z and z[0].isdigit(): out["part"] = int(z[0]) * 512
    return out
def _dg_root(port, script, timeout=900):
    """Chạy script (KHÔNG có dấu nháy đơn) bằng ROOT trong máy: cách đã nhớ trước, rồi su -c · su 0 sh -c · adb đã là root.
       Trả chữ in ra (script phải in DG_END ở cuối) · None = không có root / adb không nối được."""
    s_ = f"127.0.0.1:{port}"; body = "[ $(id -u) = 0 ] || { echo DG_NOROOT; exit 0; }; " + script
    order = ([_DG_ROOT[port]] if port in _DG_ROOT else []) + [m for m in ("su -c", "su 0 sh -c", "") if m != _DG_ROOT.get(port)]
    for pre in order:
        try: r = adb("-s", s_, "shell", body if pre == "" else f"{pre} '{body}'", timeout=timeout)
        except Exception: return None
        o = ((r.stdout or "") + " " + (r.stderr or "")).strip()
        if "DG_END" in o and "DG_NOROOT" not in o: _DG_ROOT[port] = pre; return o
        if _adb_gone(o) or r.returncode == 124: return None
    _DG_ROOT.pop(port, None)
    if not DG_ADBROOT: return None
    # 19/11 (thử trên máy thử win5): Android 15 của MuMu dùng KernelSU → không có su cho adb, nhưng "adb root" chạy được → dùng adbd quyền
    # root ĐÚNG 1 lệnh rồi trả adbd về quyền thường ngay ("adb unroot"). adbd khởi động lại 2 lần (vài giây) — chỉ xảy ra với máy MỚI lúc
    # lên lần đầu (chưa giao khách), máy khách vừa MUA THÊM bộ nhớ (chạm có thể khựng 1–2 giây, hình vẫn chạy) hoặc máy admin gõ tên.
    def back_up():
        for _ in range(10):
            time.sleep(1.5)
            if _adb_fresh(port): return True
        return False
    rooted = False; o = ""
    try:
        r = adb("-s", s_, "root", timeout=20); o0 = ((r.stdout or "") + " " + (r.stderr or "")).lower()
        if "as root" not in o0 or "cannot" in o0: return None
        rooted = True
        if back_up():
            r = adb("-s", s_, "shell", body, timeout=timeout); o = ((r.stdout or "") + " " + (r.stderr or "")).strip()
    except Exception: o = ""
    finally:
        if rooted:
            try: adb("-s", s_, "unroot", timeout=20); back_up()
            except Exception: pass
    return o if "DG_END" in o and "DG_NOROOT" not in o else None
def _dg_event(name, port, before, after, kq, why=""):
    try:
        os.makedirs(os.path.dirname(DG_LOG), exist_ok=True)
        if os.path.isfile(DG_LOG) and os.path.getsize(DG_LOG) > 200000: os.replace(DG_LOG, DG_LOG + ".1")
        with open(DG_LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{name}\t{port}\t{before}\t{after}\t{kq}\t{why}\n")
    except OSError: pass
def _dg_hostfree():
    try: return shutil.disk_usage(os.path.join(MUMU, "vms") if EMU == "mumu" and MUMU else HOME).free / 2**30
    except Exception: return None
DG_OK = 0.95                 # df báo nhỏ hơn cỡ hệ thống tệp ~2% (siêu dữ liệu ext4) → coi là đủ khi ≥ 95% cỡ đích
def disk_grow(port, name="", fix=True, want_gb=None):
    """Bộ nhớ /data của 1 máy đang chạy → (mã, chữ). want_gb = cỡ đích (GB). Mã: ok (đã đủ) · grown (vừa nới) · small (nhỏ, fix=False) ·
       noroot · nopart (phân vùng nhỏ hơn cỡ đích) · notext4 · hostlow (ổ máy chủ sắp đầy) · fail · ? (không đọc được) · skip (không phải MuMu / tắt)."""
    if EMU != "mumu" or not DISK_FIX: return "skip", ""
    if not want_gb:
        p = rec(name) if name else None
        want_gb = int((p or {}).get("disk_gb") or disk_tier((p or {}).get("ram")))
    want_gb = max(4, min(DISK_MAX, int(want_gb)))
    want = want_gb * 2**30; gb = lambda x: f"{x / 2**30:.1f}GB" if x else "?"
    st = _dg_state(port)
    if not st["total"]: return "?", "không đọc được /data (adb chưa nối / Android chưa lên)"
    if st["total"] >= want * DG_OK: return "ok", f"/data {gb(st['total'])}"
    if not fix: return "small", f"/data {gb(st['total'])} (trống {gb(st['avail'])})"
    try:
        with _Lock(f"disk_{int(port)}", wait=240):               # 19/11: 2 lệnh cùng nới 1 máy (mua thêm ↔ máy vừa bật) → lần lượt
            return _dg_grow_locked(port, name, want_gb, want, gb)
    except RuntimeError: return "?", "lệnh khác đang nới bộ nhớ máy này — thử lại sau"
def _dg_grow_locked(port, name, want_gb, want, gb):
    st = _dg_state(port)                                       # đọc lại trong khoá: lệnh khác có thể vừa nới xong
    if not st["total"]: return "?", "không đọc được /data (adb chưa nối / Android chưa lên)"
    if st["total"] >= want * DG_OK: return "ok", f"/data {gb(st['total'])}"
    if not _DG_DEV.match(st["dev"] or ""): return "?", f"không rõ ổ chứa /data ({st['dev'][:40] or 'không thấy'})"
    if st["fs"] != "ext4": return "notext4", f"/data kiểu {st['fs'] or '?'} — chỉ nới được ext4"
    if not st["part"] or st["part"] < want: return "nopart", f"phân vùng /data chỉ {gb(st['part'])} < {want_gb}GB"
    hf = _dg_hostfree()
    if hf is not None and hf < DISK_HOST_MIN:
        return "hostlow", f"ổ máy chủ chỉ còn {hf:.0f}GB trống (< {DISK_HOST_MIN:g}GB) — chưa nới, dọn ổ máy chủ trước"
    o = _dg_root(port, f"resize2fs {st['dev']} {want_gb}G 2>&1 | tail -3; sync; echo DG_END")
    if o is None:
        return "noroot", "máy không cho máy chủ quyền root (su / adb root) — nới tay: MuMu › Cài đặt thiết bị › Ổ đĩa › Dung lượng ổ › Mở rộng"
    st2 = _dg_state(port)
    if st2["total"] and st2["total"] >= want * DG_OK:
        _dg_event(name, port, st["total"], st2["total"], "grown")
        return "grown", f"/data {gb(st['total'])} → {gb(st2['total'])} (trống {gb(st2['avail'])})"
    why = " | ".join(x.strip() for x in o.replace("DG_END", "").splitlines() if x.strip())[-160:]
    _dg_event(name, port, st["total"], st2["total"], "fail", why)
    return "fail", f"resize2fs chưa nới được ({why or 'không rõ'}) · /data {gb(st2['total'] or st['total'])}"
DG_TRIES = 5
def _int0(x):
    try: return int(float(x or 0))
    except (TypeError, ValueError): return 0
def _disk_target(p):
    """Cỡ đích (GB) của 1 máy trong danh sách: dấu disk_new (máy mới / đã hẹn) → disk_gb → bậc theo RAM."""
    for k in ("disk_new", "disk_gb"):
        try:
            v = int(float((p or {}).get(k) or 0))
            if v >= 4: return min(v, DISK_MAX)
        except (TypeError, ValueError): pass
    return disk_tier((p or {}).get("ram"))
def _disk_hook(name, port):
    """Gọi sau khi máy vừa lên (wait_boot). CHỈ máy có dấu disk_new (máy MỚI, hoặc máy khách mua thêm lúc đang tắt / ngủ): /data nhỏ hơn
       cỡ đích → nới. Đã đủ / vừa nới → bỏ dấu, ghi disk_gb. Chưa nới được → giữ dấu, thử lại lần bật sau (tối đa DG_TRIES lần).
       Máy không có dấu → không làm gì. Không bao giờ ném lỗi."""
    try:
        p = rec(name)
        if not p or not p.get("disk_new"): return
        t = _disk_target(p)
        k, msg = disk_grow(port, name, want_gb=t)
        if k == "?": return                                    # chưa đọc được (adb / Android chưa sẵn) → để lần sau, không tính lần thử
        if k == "grown": print(f"   💾 {name}: bộ nhớ {msg}", flush=True)
        elif k not in ("ok", "skip") and (name, k) not in _DG_SAID:
            _DG_SAID.add((name, k)); print(f"   💾 {name}: bộ nhớ chưa đủ {t}GB — {msg}", flush=True)
        st = load(); q = rec(name, st)
        if not q: return
        if k in ("ok", "grown", "skip"):
            for x in ("disk_new", "disk_try", "disk_buy"): q.pop(x, None)
            if k != "skip": q["disk_gb"] = max(t, _int0(q.get("disk_gb")))
        else:
            q["disk_try"] = int(q.get("disk_try") or 0) + 1
            if q["disk_try"] >= DG_TRIES and not q.get("disk_buy"):     # máy khách đã MUA thêm: lần bật nào cũng thử tới khi được
                q.pop("disk_new", None); print(f"   💾 {name}: thôi tự nới bộ nhớ sau {DG_TRIES} lần ({k})", flush=True)
        save(st)
    except Exception as e: print(f"   (nới bộ nhớ lỗi: {e!r})"[:200], flush=True)
# 16/11k: trần "khung/giây tối đa" ghi vào máy MuMu — 0 (mặc định) = đúng FPS khách chọn. Chỉ dùng khi chẩn đoán (bluestream --kiemhinh)
# thấy bộ nén trong máy ra hình hỏng ở FPS cao: phonectl setconf MUMU_FPS_CAP=60 rồi khởi động lại các máy đó.
try: MUMU_FPS_CAP = max(0, int(float(CONF.get("MUMU_FPS_CAP", "0") or 0)))
except ValueError: MUMU_FPS_CAP = 0
def configure(idx, ram, cpu, res, dpi):
    w, h = res.lower().split("x")
    if EMU == "ld":
        if float(ram) > MAX_RAM: print(f"   (gói {float(ram):g}GB → LDPlayer chạy tối đa {MAX_RAM:g}GB/máy, đặt {MAX_RAM:g}GB)", flush=True)
        mb = int(min(float(ram), MAX_RAM) * 1024); mb = max([m for m in LD_MEM if m <= mb] or [1024])
        c = max(1, int(round(min(float(cpu), MAX_CPU))))
        d = int(dpi or auto_dpi(res))
        _ldrun(["modify", "--index", idx, "--resolution", f"{w},{h},{d}", "--cpu", min(c, 4), "--memory", min(mb, 8192), "--root", "1"], 60)
        ld_cfg(idx, **{"advancedSettings.cpuCount": c, "advancedSettings.memorySize": mb,
                       "advancedSettings.resolution": {"width": int(w), "height": int(h)}, "advancedSettings.resolutionDpi": d})
        _ldrun(["globalsetting", "--audio", "0", "--fps", CONF.get("LD_FPS", "60")], 60)
        return
    if EMU == "mumu":
        if float(ram) > MAX_RAM: print(f"   (gói {float(ram):g}GB → MuMu chạy tối đa {MAX_RAM:g}GB/máy, đặt {MAX_RAM:g}GB)", flush=True)
        _mumu_set(str(idx), {"res": (int(w), int(h), int(dpi or auto_dpi(res))), "root": 1, **MUMU_PERF})
        ok, msg = _mumu_hw(str(idx), max(1, int(round(min(float(cpu), MAX_CPU)))), min(float(ram), MAX_RAM))
        print(f"   {'✓' if ok else '⚠'} MuMu #{idx}: {msg}", flush=True)
        return
    if float(ram) > MAX_RAM: print(f"   (gói {float(ram):g}GB → MEmu chỉ chạy tối đa {MAX_RAM:g}GB/máy, đặt {MAX_RAM:g}GB)", flush=True)
    ram = min(float(ram), MAX_RAM); cpu = min(float(cpu), MAX_CPU)
    for k, v in (("memory", int(float(ram) * 1024)), ("cpus", max(1, int(round(float(cpu))))), ("is_customed_resolution", 1),
                 ("resolution_width", w), ("resolution_height", h), ("vbox_dpi", int(dpi or auto_dpi(res))), ("enable_su", 1),
                 ("graphics_render_mode", CONF.get("MEMU_RENDER", "1")),          # 1 = DirectX: MƯỢT (OpenGL 0 thấy 3D trên web nhưng máy vẽ chậm gấp nhiều lần)
                 ("gmem_opt", CONF.get("MEMU_GMEM_OPT", "1")),                    # GPU memory optimization: BẬT (game cần). Tắt: MEMU_GMEM_OPT=0
                 ("enable_audio", 0)):                                            # máy cloud không cần âm thanh → đỡ CPU
        memuc("setconfigex", "-i", idx, k, v, timeout=60)

# ---------- MÁY MẪU: admin chỉnh tay 1 máy trong MEmu (GPU memory optimization, ASTC, chế độ vẽ…) → máy mới chép y cài đặt đó ----------
TPL_KEYS = re.compile(r"gpu|astc|render|graphic|opt|turbo|vulkan|cache|vk_|egl|gles", re.I)
TPL_SKIP = {"memory", "cpus", "fps", "enable_su", "resolution_width", "resolution_height", "vbox_dpi", "is_customed_resolution"}
def memu_file(idx):
    root = os.path.join(MEMU, "MemuHyperv VMs"); nm = "MEmu" if int(idx) == 0 else f"MEmu_{int(idx)}"
    f = os.path.join(root, nm, nm + ".memu")
    return f if os.path.isfile(f) else ""
def memu_props(idx):
    f = memu_file(idx)
    if not f: return {}
    t = open(f, encoding="utf-8", errors="replace").read()
    return {m.group(1): m.group(2) for m in re.finditer(r'GuestProperty\s+name="([^"]+)"\s+value="([^"]*)"', t)}
def template_props():
    name = CONF.get("MEMU_TEMPLATE", "")
    if not name: return {}
    i = next((k for k, x in vms().items() if x["name"] == name), None)
    if i is None: return {}
    return {k: v for k, v in memu_props(i).items() if TPL_KEYS.search(k) and k not in TPL_SKIP}
def apply_template(idx, quiet=False):
    props = template_props()
    for k, v in props.items(): memuc("setconfigex", "-i", idx, k, v, timeout=60)
    if props and not quiet: print(f"   🧩 chép {len(props)} cài đặt từ máy mẫu '{CONF.get('MEMU_TEMPLATE')}'", flush=True)
    return props

def booted(port):
    r = adb("-s", f"127.0.0.1:{port}", "shell", "getprop sys.boot_completed", timeout=15)
    return (r.stdout or "").strip() == "1"

# ---------- 16/11k: SỔ KHOÁ ANDROID (keystore2) HỎNG → Android sập / tự khởi động lại liên tục ----------
# 16/11 (máy chủ 156): máy mới vừa giao 7 giây thì keystore2 văng "Failed to open database ... persistent ... file is not a database
# (Error code 26)" → system_server chết theo (DeadSystemException) → màn đen, adb offline, khách chờ hàng giờ; máy nào tạo ra cũng bị.
# File /data/misc/keystore/persistent.sqlite hỏng (máy mẫu / máy bị tắt ngang lúc đang ghi → đầu file toàn số 0) → mọi máy nhân bản
# từ đó mang file hỏng. Sửa: đầu file KHÔNG phải "SQLite format 3" → xoá file hỏng (Android tự tạo lại file mới; máy mới không mất gì,
# máy đang sập vốn đã không dùng được) → khởi động lại Android 1 lần → chờ lên lại. File tốt / chưa có file → không đụng gì.
KS_DB = "/data/misc/keystore/persistent.sqlite"
KS_FIX = str(CONF.get("KS_FIX", "1")).strip() != "0"         # 0 = chỉ báo, không tự sửa
# 16/11k2 — bản 16/11k chưa cứu được máy 156: máy hỏng sổ khoá KHỞI ĐỘNG LẠI LIÊN TỤC, không bao giờ tới "Android đã lên" (chỗ bản k
# mới kiểm), adb chỉ nối được vài chục giây mỗi vòng rồi "offline" (adb còn giữ đường nối cũ → phải gỡ nối + nối lại). Giờ:
#   · lệnh kiểm + xoá file hỏng gộp trong MỘT lệnh adb (kịp trong lúc adb vừa nối được), không có dấu nháy nào trong lệnh (qua adb + su
#     kiểu gì cũng không vỡ), chỉ chạy tiếp khi ĐANG LÀ ROOT, đọc file lỗi thì KHÔNG xoá;
#   · thử lần lượt 3 cách có quyền root: "su -c" · "su 0 sh -c" · adb đã là root — nhớ cách chạy được;
#   · MỌI chỗ chờ Android lên (tạo máy, khởi động lại, bật máy, khách mở máy) đều canh: adb vừa nối là kiểm + sửa ngay;
#   · chống kẹt (bảng ~2 phút/lần) cũng canh; lệnh ksfix canh tới khi nối được (mặc định 5 phút), không nối được thì khởi động lại máy rồi canh tiếp.
# 17/11g — FILE HỆ THỐNG ANDROID HỎNG. Máy chủ bị tắt ngang (mất điện / bấm reset / sập) lúc máy khách đang chạy → file Android đang ghi
# dở thành file RỖNG → system_server sập ngay lúc khởi động ("Missing <roles> in roles.xml"), zygote bật lại ~7 giây / vòng, Android không
# bao giờ lên, MuMu báo VERR_ROM_START_TIMEOUT, khách thấy quay mãi (18/11 máy chủ 156: 5 lần tắt ngang trong 50 phút). File THIẾU thì
# Android tự tạo lại như lần bật đầu → trong CÙNG lệnh root với kiểm sổ khoá: Android CHƯA lên mà file có đó nhưng rỗng / không chứa tên
# thẻ của chính nó → ĐỔI TÊN sang .hong (không xoá). Máy đã lên (boot_completed = 1) không bao giờ bị đụng. Tắt: BOOT_FIX=0 (chỉ báo).
BOOT_FIX = str(CONF.get("BOOT_FIX", "1")).strip() != "0"
BF_DIR = "/data/misc_de/0/apexdata/com.android.permission"
BF_FILES = ("roles", "runtime-permissions")                    # <tên>.xml — thẻ gốc trong file cùng tên
def _bf_sh(fix):
    act = "elif mv $P $P.hong; then sync; echo BF_FIXED_$X; else echo BF_FAIL_$X; " if fix else "else echo BF_BAD_$X; "
    return ("if [ x$(getprop sys.boot_completed) != x1 ]; then for X in " + " ".join(BF_FILES) + "; do P=" + BF_DIR + "/$X.xml; "
            "if [ -e $P ]; then if [ -s $P ] && grep -q $X $P; then :; " + act + "fi; fi; done; fi; ")
_KS_ROOT_SH = "[ $(id -u) = 0 ] || { echo KS_NOROOT; exit 0; }; "
_KS_BODY = ("F=" + KS_DB + "; if [ ! -e $F ]; then echo KS_NOFILE; elif [ ! -s $F ]; then echo KS_EMPTY; "
            "elif ! H=$(head -c 6 $F); then echo KS_ERR; elif [ x$H = xSQLite ]; then echo KS_OK; else echo KS_BAD $(stat -c %s $F 2>/dev/null); ")
_KS_HEAD = _KS_ROOT_SH + _KS_BODY
_KS_SH = _KS_ROOT_SH + _bf_sh(False) + _KS_BODY + "fi"         # chỉ kiểm (sổ khoá + file hệ thống)
_KS_FIX_SH = (_KS_ROOT_SH + _bf_sh(BOOT_FIX) + _KS_BODY        # kiểm + sửa: đổi tên file hệ thống hỏng (BOOT_FIX) · xoá sổ khoá hỏng (KS_FIX)
              + ("rm -f $F $F-wal $F-shm $F-journal; sync; if [ -e $F ]; then echo KS_RMFAIL; else echo KS_FIXED; fi; " if KS_FIX else "") + "fi")
_BF_HIT = {}                                                   # cổng → {"n": số lần vừa sửa, "t": lúc sửa, "fixed" / "bad" / "fail": [tên file], "said": đã báo}
def _port_name(port):
    try: return next((str(p["name"]) for p in load()["phones"] if str(p.get("port")) == str(port)), f"máy cổng {port}")
    except Exception: return f"máy cổng {port}"
def _bf_parse(port, o):
    """Đọc dấu BF_… trong chữ lệnh root trả về → in 1 dòng + ghi nhật ký cho mỗi phát hiện mới. Không bao giờ ném lỗi."""
    try:
        got = {"FIXED": [], "BAD": [], "FAIL": []}
        for k, f in re.findall(r"BF_(FIXED|BAD|FAIL)_([a-z][a-z-]*)", o or ""):
            if f in BF_FILES and f not in got[k]: got[k].append(f)
        h = _BF_HIT.setdefault(port, {"n": 0, "said": set()})
        h["fixed"], h["bad"], h["fail"] = got["FIXED"], got["BAD"], got["FAIL"]
        if not any(got.values()): return
        nm = _port_name(port); ff = lambda L: ", ".join(x + ".xml" for x in L)
        if got["FIXED"]:
            h["n"] += 1; h["t"] = time.time(); h["last"] = list(got["FIXED"])
            print(f"   📄 {nm}: file hệ thống Android HỎNG do máy chủ bị tắt ngang ({ff(got['FIXED'])}) → đã đổi tên file hỏng, Android tự tạo lại "
                  "và khởi động tiếp (1–2 phút)", flush=True)
            _ks_event(nm, "file hệ thống hỏng: " + ff(got["FIXED"]))
            try: _restart_write(nm)                           # phát hình báo khách "máy đang khởi động lại, tự vào khi xong"
            except Exception: pass
        for k, txt in (("BAD", "→ Android sập liên tục, không lên" + ("" if BOOT_FIX else " (BOOT_FIX=0 → chỉ báo, không tự sửa)")),
                       ("FAIL", "nhưng CHƯA đổi tên được file hỏng")):
            new = [x for x in got[k] if (k, x) not in h["said"]]
            if new:
                h["said"].update((k, x) for x in new)
                print(f"   📄 {nm}: file hệ thống Android HỎNG ({ff(new)}) {txt}", flush=True)
    except Exception: pass
def _sig_of(txt):
    """Dấu hiệu Android sập lúc khởi động: dòng "Caused by" cuối của khối FATAL EXCEPTION (ưu tiên IN SYSTEM PROCESS) gần nhất. '' = không có."""
    L = (txt or "").splitlines()
    k = max((i for i, x in enumerate(L) if "FATAL EXCEPTION IN SYSTEM PROCESS" in x), default=-1)
    if k < 0: k = max((i for i, x in enumerate(L) if "FATAL EXCEPTION" in x), default=-1)
    if k < 0: return ""
    blk = L[k:k + 80]; cb = [x for x in blk if "Caused by:" in x]
    line = cb[-1] if cb else (blk[1] if len(blk) > 1 else blk[0])
    line = re.sub(r"^.*?(?:AndroidRuntime|DEBUG)\s*:\s*", "", line).strip()
    return re.sub(r"^Caused by:\s*", "", line)[:200]
def _bf_sig(port, n=300):
    """Dấu hiệu sập đọc từ logcat của máy (không cần root). '' = không thấy / không nối được."""
    try: return _sig_of(adb("-s", f"127.0.0.1:{port}", "shell", f"logcat -d -b crash -t {int(n)}", timeout=20).stdout or "")
    except Exception: return ""
_KS_METHODS = ("su -c", "su 0 sh -c", "")                     # su kiểu MuMu / Magisk · su kiểu AOSP · adb đã là root (chạy thẳng)
_KS_ROOT = {}                                                  # cổng → cách đã chạy được
_KS_WHY = {}                                                   # cổng → vì sao lần gần nhất chưa kiểm được
_KS_SIZE = {}                                                  # cổng → cỡ file hỏng vừa thấy (ghi nhật ký)
_KS_DONE = {}                                                  # tên máy → số lần đã sửa trong lệnh này (chống vòng lặp)
KS_LOG = os.path.join(HOME, "redroid", "ks_events.log")
def _last(o, n=70): return ((o or "").strip().splitlines() or ["không trả lời"])[-1].strip()[:n]
def _adb_gone(o):
    """Chữ adb trả về cho biết KHÔNG nối được máy (khác với lệnh trong máy báo lỗi)."""
    low = (o or "").lower()
    return ("device offline" in low or ("device '" in low and "not found" in low) or "no devices" in low or "error: closed" in low
            or "cannot connect" in low or "connection reset" in low or "protocol fault" in low or "device unauthorized" in low)
def _ks_exec(port, script, timeout=12):
    """Chạy script bằng ROOT trong máy: thử cách đã nhớ trước rồi tới các cách còn lại. Trả (mã KS_… cuối cùng hoặc "", chữ trả về).
       adb báo offline → gỡ nối + nối lại (lần gọi sau dùng đường nối mới). Không bao giờ ném lỗi."""
    s_ = f"127.0.0.1:{port}"; last = ""
    order = ([_KS_ROOT[port]] if port in _KS_ROOT else []) + [m for m in _KS_METHODS if m != _KS_ROOT.get(port, None)]
    for pre in order:
        try: r = adb("-s", s_, "shell", script if pre == "" else f"{pre} '{script}'", timeout=timeout)
        except Exception as e: _KS_WHY[port] = f"adb lỗi {e}"[:90]; return "", ""
        o = ((r.stdout or "") + " " + (r.stderr or "")).strip(); last = o
        toks = re.findall(r"KS_[A-Z]+", o)
        if toks and toks[-1] != "KS_NOROOT":
            _KS_ROOT[port] = pre; _KS_WHY.pop(port, None)
            m = re.search(r"KS_BAD (\d+)", o)
            if m: _KS_SIZE[port] = int(m.group(1))
            _bf_parse(port, o)                                # 17/11g: file hệ thống Android hỏng (đã đổi tên / chỉ báo)
            return toks[-1], o
        if not toks and (_adb_gone(o) or r.returncode == 124):
            _KS_WHY[port] = "adb chưa nối được máy (" + _last(o, 50) + ")" if r.returncode != 124 else "máy không trả lời lệnh adb (quá giờ)"
            if "offline" in o.lower():                        # adb còn giữ đường nối cũ từ trước khi máy khởi động lại → nối lại từ đầu
                try: adb("disconnect", s_, timeout=10); adb("connect", s_, timeout=15)
                except Exception: pass
            return "", o
    _KS_ROOT.pop(port, None)
    _KS_WHY[port] = "máy chưa cho máy chủ quyền root (" + _last(last, 60) + ")"
    return "", last
_KS_MAP = {"KS_BAD": "bad", "KS_RMFAIL": "bad", "KS_OK": "ok", "KS_NOFILE": "none", "KS_EMPTY": "none", "KS_FIXED": "fixed"}
def keystore_state(port):
    """"ok" · "bad" (hỏng → Android sập liên tục) · "none" (chưa có file / file rỗng — bình thường) · "?" (chưa kiểm được — lý do ở _KS_WHY)."""
    tok, o = _ks_exec(port, _KS_SH)
    if tok == "KS_ERR": _KS_WHY[port] = "không đọc được file sổ khoá (lệnh head lỗi) — không đụng"
    return _KS_MAP.get(tok, "?")
def _ks_fix_now(port):
    """Kiểm + XOÁ file hỏng trong cùng 1 lệnh adb → "fixed" (vừa xoá file hỏng) · "ok" · "none" · "bad" (hỏng mà không xoá được) · "?"."""
    tok, o = _ks_exec(port, _KS_FIX_SH, timeout=20)
    if tok == "KS_ERR": _KS_WHY[port] = "không đọc được file sổ khoá (lệnh head lỗi) — không đụng"
    return _KS_MAP.get(tok, "?")
def _ks_reboot(port, off=False):
    """Khởi động lại (off=True: tắt hẳn) Android bằng root — làm được thì tốt, không được thì máy đang sập cũng tự khởi động lại."""
    pre = _KS_ROOT.get(port, "su -c"); c = "reboot -p" if off else "reboot"
    try: adb("-s", f"127.0.0.1:{port}", "shell", c if pre == "" else f"{pre} '{c}'", timeout=12)
    except Exception: pass
def _ks_noroot(port):
    """Lần kiểm gần nhất: adb NỐI ĐƯỢC nhưng máy không cho máy chủ quyền root (VD máy Android 15 dùng KernelSU giấu su với adb) → không kiểm / sửa được."""
    return "quyền root" in _KS_WHY.get(port, "")
def _ks_event(name, why, port=None):
    """Ghi 1 dòng vào redroid/ks_events.log (lệnh A đọc để báo admin: máy nào bị, lúc nào, lúc đang làm gì)."""
    try:
        os.makedirs(os.path.dirname(KS_LOG), exist_ok=True)
        if os.path.isfile(KS_LOG) and os.path.getsize(KS_LOG) > 200000: os.replace(KS_LOG, KS_LOG + ".1")
        with open(KS_LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{name}\t{why or '-'}\t{_KS_SIZE.get(port, '')}\n")
    except OSError: pass
def _boot_id(port):
    o = (adb("-s", f"127.0.0.1:{port}", "shell", "cat /proc/sys/kernel/random/boot_id", timeout=12).stdout or "").strip()
    return o if re.fullmatch(r"[0-9a-fA-F-]{20,40}", o) else ""
def _ss_pid(port):
    """PID của system_server (giao diện Android) — đổi số = giao diện vừa sập / khởi động lại. "" = chưa chạy / không đọc được."""
    o = (adb("-s", f"127.0.0.1:{port}", "shell", "pidof system_server", timeout=12).stdout or "").strip().split()
    return o[0] if o and o[0].isdigit() else ""
def _fw_wait(port, old_pid="", wait=180):
    """Chờ giao diện Android lên THẬT sau "stop; start" (sys.boot_completed vẫn = 1 nên không tin được): system_server chạy với PID
       MỚI + gói android trả lời + màn khởi động (bootanim) đã tắt. Trả True khi xong."""
    t0 = time.time(); s_ = f"127.0.0.1:{port}"
    while time.time() - t0 < wait:
        adb_connect(port)
        pid = _ss_pid(port)
        if pid:
            o = adb("-s", s_, "shell", "getprop init.svc.bootanim; pm path android", timeout=15).stdout or ""
            up = "package:" in o and "running" not in o
            if up and (pid != old_pid or not old_pid or time.time() - t0 > 25): return True   # PID cũ sau 25 giây = giao diện không hề khởi động lại
        time.sleep(3)
    return False
def _adb_fresh(port):
    """adb báo máy "offline" (đường nối cũ từ trước khi máy khởi động lại — `adb connect` chỉ trả "already connected") → gỡ nối + nối lại.
       Trả True nếu máy đang ở trạng thái device."""
    s_ = f"127.0.0.1:{port}"
    try:
        r = adb("-s", s_, "get-state", timeout=10); o = ((r.stdout or "") + " " + (r.stderr or "")).lower().strip()
        if o.startswith("device"): return True
        if "offline" in o: adb("disconnect", s_, timeout=10)
        adb("connect", s_, timeout=15)
    except Exception: pass
    return False
def _wait_reboot(name, port, old_bid, p=None, wait=None):
    """Sau lệnh khởi động lại Android: chờ lên lại ở lần khởi động MỚI (boot_id đổi, hoặc đã thấy máy xuống rồi lên lại).
       Máy ảo lỡ TẮT hẳn (giả lập coi reboot là tắt máy) → bật lại. Không đọc được boot_id cũ mà 90 giây máy vẫn "đã lên" → coi là xong."""
    wait = wait or BOOT_WAIT; t0 = time.time(); started = False; down = False
    while time.time() - t0 < wait:
        time.sleep(4)
        _adb_fresh(port)
        bid = _boot_id(port); up = bool(bid) and booted(port)
        if not bid or not up or (old_bid and bid != old_bid): down = True
        if up and (down or time.time() - t0 > 90): return True
        if not bid and not started and time.time() - t0 > 60:
            try:
                q = p or rec(name)
                if q and not is_running(name, q):
                    print(f"   ({name}: máy ảo tắt hẳn sau lệnh khởi động lại → bật lại)", flush=True)
                    start_phone(q); started = True
            except Exception: pass
    return False
def _ks_after_fix(name, port, p=None, why="", wait=None):
    """Vừa xoá file sổ khoá hỏng → ghi nhật ký, báo "đang khởi động lại", khởi động lại Android, chờ lên lại. True = Android đã lên lại."""
    _KS_DONE[name] = _KS_DONE.get(name, 0) + 1
    sz = _KS_SIZE.get(port)
    print(f"   🔑 {name}: sổ khoá Android (keystore) HỎNG{(' — ' + why) if why else ''}" + (f" (file {sz} byte)" if sz else "")
          + " → đã xoá file hỏng, khởi động lại Android (1–3 phút)…", flush=True)
    _ks_event(name, why, port)
    _restart_write(name)                                      # phát hình báo khách "máy đang khởi động lại, tự vào khi xong"
    bid = _boot_id(port)
    _ks_reboot(port)
    ok = _wait_reboot(name, port, bid, p, wait)
    st_ = keystore_state(port) if ok else "?"
    print(f"      {'✓' if ok and st_ != 'bad' else '✗'} {name}: " + ("Android đã lên lại, sổ khoá " + {"ok": "tốt", "none": "mới (tốt)", "bad": "VẪN HỎNG", "?": "chưa kiểm lại được"}[st_]
                                                if ok else "Android chưa lên lại sau khi sửa (máy chủ bận?) — chống kẹt sẽ canh tiếp"), flush=True)
    return ok and st_ != "bad"
def keystore_heal(name, port, p=None, why="", state=None):
    """Sổ khoá hỏng → xoá file hỏng + khởi động lại Android + chờ lên lại. True = đã sửa xong (Android đã lên lại).
       False = không hỏng / không sửa được (không bao giờ ném lỗi)."""
    try:
        if EMU == "ld": return False                          # Android 9: keystore kiểu cũ (không có file này)
        if not (KS_FIX or BOOT_FIX) or _KS_DONE.get(name, 0) >= 2:
            if keystore_state(port) == "bad":
                print(f"   🔑 {name}: sổ khoá Android (keystore) HỎNG{(' — ' + why) if why else ''} → Android sẽ sập liên tục (màn đen)", flush=True)
                print("      (KS_FIX=0 → chỉ báo, không tự sửa)" if not KS_FIX else "      ✗ đã sửa 2 lần trong lệnh này mà vẫn hỏng → dừng (báo Claude)", flush=True)
            return False
        r = _ks_fix_now(port)                                 # 17/11g: cùng lệnh này cũng đổi tên file hệ thống hỏng (BOOT_FIX), kể cả khi KS_FIX=0
        if r == "bad":
            print(f"   🔑 {name}: sổ khoá Android (keystore) HỎNG{(' — ' + why) if why else ''}"
                  + (" — ✗ chưa xoá được file hỏng" if KS_FIX else " → Android sẽ sập liên tục (màn đen) · KS_FIX=0 → chỉ báo, không tự sửa"), flush=True)
        if r != "fixed": return False
        return _ks_after_fix(name, port, p, why)
    except Exception as e:
        print(f"   (kiểm sổ khoá {name} lỗi: {e})", flush=True); return False
def _wait_android(name, port, p=None, wait=None, step=3, why="lúc chờ Android lên", info=None):
    """Chờ Android lên xong (sys.boot_completed = 1) → True / quá giờ → False. TRONG LÚC CHỜ: adb vừa nối được là kiểm + sửa sổ khoá
       ngay (máy hỏng sổ khoá khởi động lại liên tục, KHÔNG BAO GIỜ tới boot_completed — bản 16/11k chờ tới đó mới kiểm nên không cứu được).
       Sửa xong → khởi động lại Android → chờ lên lại (tính lại đủ giờ chờ)."""
    wait = wait or BOOT_WAIT; t0 = time.time(); ks = None; tp = 0.0; nr = 0
    poke = EMU != "ld" and (KS_FIX or BOOT_FIX)
    bf0 = _BF_HIT.get(port, {}).get("n", 0)
    while time.time() - t0 < wait:
        seen = _adb_fresh(port)
        up = booted(port)
        if info is not None and (seen or up): info["adb"] = True     # 17/11f: adb đã nối được ít nhất 1 lần (máy ảo có chạy, Android đang lên)
        if poke and ks is None and _KS_DONE.get(name, 0) < 2 and (up or time.time() - tp >= 4):
            tp = time.time()
            try: r = _ks_fix_now(port)
            except Exception: r = "?"
            bn = _BF_HIT.get(port, {}).get("n", 0)
            if bn != bf0: bf0 = bn; t0 = time.time()        # 17/11g: vừa đổi tên file hệ thống hỏng → Android khởi động tiếp, tính lại đủ giờ chờ
            if r == "fixed": return _ks_after_fix(name, port, p, why, wait)
            if r in ("ok", "none", "bad"): ks = r
            elif _ks_noroot(port):                            # adb nối được mà không có root (Android 15 / KernelSU) → thôi canh, chờ như cũ
                nr += 1
                if nr >= 2: ks = "noroot"
        if up: return True
        time.sleep(step)
    return False
KS_OK_F = os.path.join(HOME, "redroid", "ks_ok.json")
_KS_OK_VER = "|g"                                              # 17/11g: lệnh kiểm có thêm phần file hệ thống → dấu cũ không còn tính
def _ks_ok_load():
    try:
        with open(KS_OK_F, encoding="utf-8") as f: return json.load(f)
    except Exception: return {}
def _ks_ok_put(nm, bid):
    try:
        d = _ks_ok_load(); d[nm] = bid
        os.makedirs(os.path.dirname(KS_OK_F), exist_ok=True); tmp = KS_OK_F + ".%d.tmp" % os.getpid()
        with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f)
        os.replace(tmp, KS_OK_F)
    except OSError: pass
def _ks_tick(nm, p, tries=3):
    """Chống kẹt (bảng gọi ~2 phút/lần): máy đang chạy → kiểm + sửa sổ khoá. Máy tốt chỉ kiểm 1 LẦN mỗi lần Android khởi động (nhớ boot_id).
       Máy chưa nối được (đang khởi động lại liên tục) → canh vài nhịp. True = vừa xoá file hỏng + đã gửi lệnh khởi động lại (không chờ)."""
    port = p["port"]
    for k in range(max(1, tries)):
        bid = _boot_id(port)
        if bid and _ks_ok_load().get(nm) == bid + _KS_OK_VER: return False
        b0 = _BF_HIT.get(port, {}).get("n", 0)
        r = _ks_fix_now(port)
        hb = _BF_HIT.get(port, {})
        if hb.get("n", 0) != b0 and r in ("ok", "none", "bad"):   # 17/11g: vừa đổi tên file hệ thống hỏng → Android tự khởi động tiếp (không cần lệnh khởi động lại)
            print(f"KHOI_DONG_LAI {nm}: file hệ thống Android hỏng do máy chủ bị tắt ngang (" + ", ".join(x + ".xml" for x in hb.get("last") or [])
                  + ") → đã đổi tên file hỏng, Android tự tạo lại và khởi động tiếp", flush=True)
            return True
        if r in ("ok", "none"):
            if bid: _ks_ok_put(nm, bid + _KS_OK_VER)
            return False
        if r == "fixed":
            _KS_DONE[nm] = _KS_DONE.get(nm, 0) + 1
            print(f"KHOI_DONG_LAI {nm}: sổ khoá Android hỏng (máy sập / khởi động lại liên tục) → đã xoá file hỏng + khởi động lại Android", flush=True)
            _ks_event(nm, "chống kẹt", port); _restart_write(nm); _ks_reboot(port)
            return True
        if r == "bad": return False
        if _ks_noroot(port):                                  # không có root cho máy chủ → nhớ cho lần khởi động này, khỏi thử lại mỗi 2 phút
            if bid: _ks_ok_put(nm, bid + _KS_OK_VER)
            return False
        if k + 1 < tries: time.sleep(3); _adb_fresh(port)
    return False
def _guest_sync(idx):
    """16/11k2: trước khi TẮT máy ảo (giả lập tắt ngang như rút điện) → bảo Android ghi hết dữ liệu đang chờ xuống đĩa. Tắt ngang lúc đang
       ghi dở là 1 đường làm hỏng file (sổ khoá, dữ liệu app). Không nối được adb thì bỏ qua (tối đa 6 giây)."""
    try: adb("-s", f"127.0.0.1:{port_of(idx)}", "shell", "sync", timeout=6)
    except Exception: pass

def _gfx_shot(s_):
    """Chụp màn THẬT của Android dạng thô (RGBA) → (rộng, cao, bytes) hoặc None — y như bluestream._raw_shot."""
    try:
        import struct
        p = subprocess.run([ADB, "-s", s_, "exec-out", "screencap"], capture_output=True, timeout=20, creationflags=NOWIN if os.name == "nt" else 0)
        raw = p.stdout or b""
        if p.returncode != 0 or len(raw) < 16: return None
        w, h = struct.unpack("<II", raw[:8]); n = w * h * 4
        if not (0 < w <= 4096 and 0 < h <= 4096) or len(raw) < n + 12: return None
        return w, h, raw[len(raw) - n:]
    except Exception:
        return None


def gfx_noise(w, h, px, step=6):
    """Độ nhiễu 0–1 của 1 khung = tỉ lệ điểm "lởm chởm" (độ sáng lệch hẳn 2 điểm kề, ngang hoặc dọc). Màn thường < 0,10 · màn vẽ hỏng > 0,3."""
    try:
        if w < 16 or h < 16 or len(px) < w * h * 4: return None
        g = px[1::4]; rough = tot = 0
        for y in range(4, h - 4, step):
            r0 = y * w; up = g[r0 - w: r0]; row = g[r0: r0 + w]; dn = g[r0 + w: r0 + 2 * w]
            for x in range(2, w - 2, 2):
                c2 = row[x] * 2; tot += 1
                if abs(c2 - row[x - 1] - row[x + 1]) > 60 or abs(c2 - up[x] - dn[x]) > 60: rough += 1
        return rough / tot if tot else None
    except Exception:
        return None


def gfx_same(a, b, step=12):
    """Tỉ lệ điểm lấy mẫu gần như KHÔNG đổi giữa 2 ảnh chụp thô cùng cỡ (màn đứng yên ≈ 1)."""
    try:
        (w, h, p), (w2, h2, q) = a, b
        if (w, h) != (w2, h2) or len(p) < w * h * 4 or len(q) < w * h * 4: return 0.0
        g1, g2 = p[1::4], q[1::4]; same = tot = 0
        for y in range(0, h, step):
            r = y * w
            for x in range(0, w, step):
                tot += 1
                if abs(g1[r + x] - g2[r + x]) <= 10: same += 1
        return same / tot if tot else 0.0
    except Exception:
        return 0.0


def gfx_probe(s_, pause=2.0):
    """Màn THẬT đang bị vẽ hỏng? 2 ảnh cách `pause` giây: cả 2 nhiễu ≥ GFX_BAD VÀ gần như đứng yên → (True, độ nhiễu). Còn lại (False, số đo / None)."""
    a = _gfx_shot(s_); v1 = gfx_noise(*a) if a else None
    if v1 is None or v1 < GFX_BAD: return False, v1
    time.sleep(pause)
    b = _gfx_shot(s_); v2 = gfx_noise(*b) if b else None
    if v2 is None or v2 < GFX_BAD: return False, v2
    return gfx_same(a, b) >= 0.75, min(v1, v2)


def _gfx_vram():
    """% VRAM đang dùng của card đầy nhất (để biết lỗi vẽ có đi theo card đầy không). Không đo được → ''."""
    try:
        r = subprocess.run([_smi_exe(), "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True,
                           timeout=15, creationflags=NOWIN if os.name == "nt" else 0)
        pc = [float(a) * 100 / float(b) for a, b in (ln.split(",")[:2] for ln in (r.stdout or "").strip().splitlines() if ln.count(",") >= 1) if float(b) > 0]
        return f"{max(pc):.0f}" if pc else ""
    except Exception:
        return ""


def gfx_event(name, v, where):
    """Ghi 1 lần bắt được màn vẽ hỏng: giờ · máy · độ nhiễu · lúc nào (boot / restart / phien) · % VRAM. File quá 512 KB → giữ nửa sau."""
    try:
        os.makedirs(os.path.dirname(GFX_LOG), exist_ok=True)
        if os.path.isfile(GFX_LOG) and os.path.getsize(GFX_LOG) > 512 * 1024:
            keep = open(GFX_LOG, "rb").read()[-256 * 1024:]
            with open(GFX_LOG + ".new", "wb") as h: h.write(keep[keep.find(b"\n") + 1:])
            os.replace(GFX_LOG + ".new", GFX_LOG)
        with open(GFX_LOG, "a", encoding="utf-8") as h:
            h.write(f"{int(time.time())}\t{name}\t{(v or 0):.2f}\t{where}\t{_gfx_vram()}\n")
    except Exception:
        pass


def gfx_count(name, days=None, now_t=None):
    """Số lần máy `name` bị bắt vẽ hỏng trong `days` ngày gần đây (đọc gfx-events.log — bluestream cũng ghi vào file này)."""
    try:
        t_min = (now_t or time.time()) - (days or GFX_DAYS) * 86400; n = 0
        with open(GFX_LOG, encoding="utf-8", errors="replace") as h:
            for ln in h:
                f_ = ln.rstrip("\n").split("\t")
                if len(f_) >= 2 and f_[1] == name and f_[0].isdigit() and int(f_[0]) >= t_min: n += 1
        return n
    except Exception:
        return 0


GFX_DX_F = os.path.join(HOME, "redroid", "gfx-dx.json")       # máy nào đã được TỰ chuyển sang dx: {tên: {"t": lúc chuyển, "ok": Android đã lên lại?, "bad": dx không lên được}}
GFX_DX_GRACE_S = 900


def _dx_state(name=None, **kv):
    """Đọc sổ gfx-dx.json; có kv → ghi cho máy `name` (ghi qua file tạm). Lỗi đọc / ghi → coi như sổ trống, không ném lỗi."""
    try:
        with open(GFX_DX_F, encoding="utf-8") as h: d = json.load(h)
        if not isinstance(d, dict): d = {}
    except Exception:
        d = {}
    if name and kv:
        try:
            d[name] = dict(d.get(name) if isinstance(d.get(name), dict) else {}, **kv)
            os.makedirs(os.path.dirname(GFX_DX_F), exist_ok=True)
            with open(GFX_DX_F + ".new", "w", encoding="utf-8") as h: json.dump(d, h)
            os.replace(GFX_DX_F + ".new", GFX_DX_F)
        except Exception:
            pass
    return d


def gfx_renderer(name, cur, now_t=None):
    """Chế độ vẽ nên ghi cho máy MuMu lúc bật → (giá trị, lý do) · (None, "") = để nguyên. cur = giá trị đang có (chữ thường).
       Máy được tự chuyển sang dx mà sau GFX_DX_GRACE_S giây Android vẫn chưa lần nào lên lại (dx không hợp máy chủ này) → trả về vk, thôi thử dx."""
    if MUMU_RENDERER: return MUMU_RENDERER, "theo MUMU_RENDERER trong cloudphone.conf"
    st = (_dx_state().get(name) if name else None) or {}
    t = now_t or time.time()
    if cur == "dx" and st.get("t") and not st.get("ok") and not st.get("bad") and t - float(st.get("t") or 0) > GFX_DX_GRACE_S:
        _dx_state(name, bad=1)
        return "vk", "đã thử chế độ dx nhưng Android chưa lên lại lần nào → trả về vk"
    if GFX_DX_AFTER and name and cur != "dx" and not st.get("bad") and gfx_count(name, now_t=t) >= GFX_DX_AFTER:
        _dx_state(name, t=int(t), ok=0)
        return "dx", f"màn bị vẽ hỏng ≥ {GFX_DX_AFTER} lần trong {GFX_DAYS} ngày → chế độ tương thích"
    if cur not in ("vk", "dx"): return "vk", "giá trị cũ không có trong MuMu"
    return None, ""


def gfx_boot_fix(name, port, where="boot"):
    """Máy VỪA BẬT (khách chưa kịp dùng) mà màn đã bị vẽ hỏng → tự tắt hẳn rồi bật lại, tối đa GFX_BOOT_TRIES lần. → True = màn sạch / không đo
       được · False = vẫn hỏng (đã ghi nhật ký) · None = bật lại không lên. Không bao giờ ném lỗi ra ngoài."""
    try:
        if (_dx_state().get(name) or {}).get("t") and not (_dx_state().get(name) or {}).get("ok"): _dx_state(name, ok=1)   # Android đã lên dưới chế độ dx
    except Exception: pass
    if not GFX_BOOT: return True
    s_ = f"127.0.0.1:{port}"
    try:
        for k in range(GFX_BOOT_TRIES + 1):
            android_ready(port, 45); time.sleep(4)
            bad, v = gfx_probe(s_)
            if not bad:
                if k: print(f"   🎨 {name}: bật lại xong — màn đã sạch", flush=True)
                return True
            gfx_event(name, v, where)
            if k >= GFX_BOOT_TRIES: break
            p = rec(name)
            if not p: print(f"   ⚠ {name}: màn bị vẽ hỏng (độ nhiễu {v:.2f}) nhưng máy chưa có trong danh sách → không tự bật lại", flush=True); return False
            i = IDX(p)
            if i is None or _op_busy(i): return False              # lệnh khác đang tắt / bật máy này → không chen (lần bật sau kiểm lại)
            print(f"   🎨 {name}: máy vừa bật mà màn đã bị vẽ hỏng (độ nhiễu {v:.2f}) → tự tắt hẳn rồi bật lại ({k + 1}/{GFX_BOOT_TRIES})", flush=True)
            _pre_slot(p)                                           # xin lượt bật trước rồi mới tắt (như ép khởi động lại)
            with _cycle():
                _restart_mark(name); adb("disconnect", s_, timeout=15)
                ok, how = force_stop(p)
                if not ok: print(f"   ⚠ {name}: chưa tắt được máy để bật lại ({how})", flush=True); return False
                time.sleep(3); r = start_phone(p)
                if r is None or _start_failed(r): time.sleep(10); r = start_phone(p)
            if r is None or _start_failed(r): print(f"   ⚠ {name}: bật lại không được", flush=True); return None
            up = _wait_android(name, port, why="sau khi bật lại vì màn vẽ hỏng"); _boot_done(name)
            if not up: return None
        print(f"   ⚠ {name}: màn VẪN bị vẽ hỏng sau {GFX_BOOT_TRIES} lần bật lại — card đồ hoạ của máy chủ đang quá tải (xem % VRAM) hoặc driver lỗi; "
              f"nhật ký: logs\\gfx-events.log", flush=True)
        return False
    except Exception as e:
        print(f"   (kiểm màn lúc bật lỗi: {type(e).__name__}: {e})", flush=True); return True


def _gfx_later(name):
    """Lệnh nền (tách khỏi lệnh đang chạy): chờ Android của máy vừa khởi động lại lên → kiểm màn, hỏng thì tự bật lại (gfxboot TÊN)."""
    if not GFX_BOOT: return False
    for fl in (0x00000008 | 0x00000200 | NOWIN, 0) if os.name == "nt" else (0,):
        try:
            subprocess.Popen([sys.executable, os.path.abspath(__file__), "gfxboot", name], cwd=HOME, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=fl, close_fds=True)
            return True
        except OSError: continue
    return False


def cmd_gfxboot(a):
    """gfxboot TÊN — (lệnh nền sau khi khách / admin khởi động lại máy) chờ Android lên rồi kiểm màn; hỏng → tự tắt hẳn + bật lại, xong bật lại proxy.
       gfxboot --xem — in 30 dòng cuối của nhật ký lỗi vẽ + số lần của từng máy trong 7 ngày."""
    if a.xem or not a.name:
        try: ls = open(GFX_LOG, encoding="utf-8", errors="replace").read().splitlines()
        except OSError: ls = []
        if not ls: print("Chưa bắt được lần màn vẽ hỏng nào (logs\\gfx-events.log trống)."); return
        cnt = {}
        for ln in ls:
            f_ = ln.split("\t")
            if len(f_) >= 2 and f_[0].isdigit() and int(f_[0]) >= time.time() - GFX_DAYS * 86400: cnt[f_[1]] = cnt.get(f_[1], 0) + 1
        for ln in ls[-30:]:
            f_ = (ln.split("\t") + [""] * 5)[:5]
            print((time.strftime("%d/%m %H:%M", time.localtime(int(f_[0]))) if f_[0].isdigit() else "?") + f" · {f_[1]} · độ nhiễu {f_[2]} · {f_[3]}" + (f" · VRAM {f_[4]}%" if f_[4] else ""))
        print(f"== {GFX_DAYS} ngày gần đây: " + (", ".join(f"{k} ×{n}" for k, n in sorted(cnt.items(), key=lambda x: -x[1])) or "không có"))
        return
    p = rec(a.name)
    if not p: return
    t0 = time.time()
    while time.time() - t0 < BOOT_WAIT and not booted(p["port"]):
        time.sleep(4); adb_connect(p["port"])
    if not booted(p["port"]): return
    i = IDX(p)
    if i is None or _op_busy(i): return                       # lệnh khác đang tắt / bật máy này → không chen
    n0 = gfx_count(a.name)
    gfx_boot_fix(a.name, p["port"], where="restart")
    if p.get("proxy") and gfx_count(a.name) > n0: _proxy_later(a.name)         # vừa tự bật lại → proxy của máy cần bật lại


# ---------- 03/12b: 🏠 CLOUDBLUE HOME — màn hình chính riêng (khách không còn thấy màn hình chính / cửa hàng của giả lập) ----------
#   App: windows/cblauncher.apk + cblauncher.json trên GitHub (dựng + thử tự động ở .github/launcher — Android 9 / 12 / 15; chạy Android 7 → 15).
#   Máy chủ tự tải về redroid\ (đối chiếu sha256 ghi trong cblauncher.json — file lạ / tải dở không bao giờ được cài vào máy khách).
#   BẬT cho mọi máy: công tắc trên web (cloudphoned ghi C:\blue\launcher.on) hoặc LAUNCHER=1 trong cloudphone.conf · LAUNCHER=0 = máy chủ này không dùng.
#   Bật rồi: máy nào bật lên cũng được cài + đặt làm màn hình chính mặc định; ~2 phút / lần cloudphoned gọi "launcher --all --guard":
#   khách đổi lại màn hình chính cũ / gỡ app → tự đặt lại (KHOÁ). Màn hình chính gốc của giả lập KHÔNG bị gỡ / tắt
#   (nút đa nhiệm của Android 10+ có thể chạy nhờ nó — "brandscan" bên dưới đọc cho biết) — nó chỉ không còn là mặc định + bị ẩn khỏi danh sách app.
#   Tay:  phonectl launcher                    xem file + công tắc
#         phonectl launcher TÊN | --all [--force]      cài + đặt cho máy đang chạy
#         phonectl launcher TÊN | --all --off          trả màn hình chính gốc + gỡ app
#         phonectl launcher TÊN --size 0..3            cỡ hiển thị của khách: 0 Nhỏ · 1 Vừa · 2 To · 3 Rất to
LCH_DIR = os.path.join(HOME, "redroid"); LCH_APK = os.path.join(LCH_DIR, "cblauncher.apk"); LCH_JSON = os.path.join(LCH_DIR, "cblauncher.json")
HOME_ST_F = os.path.join(HOME, "logs", "home-status.json")
LCH_FLAG = os.path.join(HOME, "launcher.on"); LCH_PKG = "vn.cloudblue.launcher"; LCH_HOME = LCH_PKG + "/.Home"; LCH_SYNC_S = 300
_CMP_RX = re.compile(r"[A-Za-z][\w.]*/[\w.$]+")


def launcher_on(name=None):
    """Công tắc: LAUNCHER=1 / 0 trong conf thắng · còn lại theo file launcher.on do cloudphoned ghi: "*" = mọi máy · danh sách tên = chỉ các máy đó (chế độ thử)."""
    v = str(CONF.get("LAUNCHER", "")).strip()
    if v in ("0", "1"): return v == "1"
    try:
        with open(LCH_FLAG, encoding="utf-8") as h: t = h.read().split()
    except OSError: return False
    return not t or "*" in t or "1" in t or (name is not None and name in t)


# ---------- 03/12b: 🔒 Ổ CHUNG CỦA GIẢ LẬP — mỗi máy chỉ thấy dữ liệu của chính mình ----------
#   MuMu gắn MỘT thư mục Windows (Documents\MuMuSharedFolder) vào MỌI máy trên máy chủ, đè lên Tải xuống / Ảnh / Phim / Nhạc của Android
#   → khách thấy file của khách khác (baomat.py chỉ dọn được file cũ hơn 30 phút, và file khách tải về cũng mất theo).
#   Ở đây: gỡ các điểm gắn ổ chung NGAY TRONG máy (cần quyền root của adb) → Tải xuống / Ảnh… trở về bộ nhớ RIÊNG của máy đó.
#   Chỉ đụng điểm gắn có nguồn là ổ chung (MuMuShared…); ổ riêng từng máy (private_shared) và ổ của trình cài (install_apk, keymap_config, products) để nguyên.
#   MuMu gắn lại mỗi lần máy bật → wait_boot + lượt canh --guard làm lại. Máy gỡ xong mà thư mục riêng không ghi được → ghi sổ, 7 ngày không đụng máy đó
#   (khởi động lại máy là về như cũ). Tắt cả tính năng: SHARE_LOCK=0.
SHARE_LOCK = str(CONF.get("SHARE_LOCK", "1")).strip() != "0"
SHARE_FS = ("mumuvmmsf", "vboxsf")
SHARE_SRC_RX = re.compile(r"(?i)^(mumu)?shared?(folder)?$|^mumushared")
SHARE_SKIP_F = os.path.join(HOME, "redroid", "share-skip2.json"); SHARE_SKIP_S = 7 * 86400   # 03/12j: đổi tên file → máy bản 03/12i lỡ đưa vào sổ (Android 15) được thử lại
SHARE_DIRS = ("Download", "Pictures", "DCIM", "Movies", "Music")


def share_mps(mounts):
    """Hàm thuần: nội dung /proc/mounts → các điểm gắn Ổ CHUNG (dài trước — gỡ từ trong ra ngoài)."""
    out = set()
    for ln in (mounts or "").splitlines():
        p = ln.split()
        if len(p) < 3 or "private" in p[1].lower() or not re.fullmatch(r"/[\w./+-]+", p[1]) or p[2] == "tmpfs": continue
        by_src = SHARE_SRC_RX.search(p[0].rsplit("/", 1)[-1])                       # 03/12j: MỌI kiểu ổ (Android 15 không dùng mumuvmmsf / vboxsf) — nhận theo TÊN NGUỒN
        by_mp = re.fullmatch(r"/mnt/shared/[^/]+", p[1]) and SHARE_SRC_RX.search(p[1].rsplit("/", 1)[-1])   # … hoặc theo ĐIỂM GẮN /mnt/shared/<tên ổ chung>
        if by_src or by_mp: out.add(p[1])
    return sorted(out, key=lambda x: (-len(x), x))


def _share_skip(name=None, add=False):
    try:
        with open(SHARE_SKIP_F, encoding="utf-8") as h: d = json.load(h)
    except (OSError, ValueError): d = {}
    d = {k: v for k, v in d.items() if time.time() - float(v or 0) < SHARE_SKIP_S}
    if add and name:
        d[name] = int(time.time())
        try:
            with open(SHARE_SKIP_F + ".new", "w", encoding="utf-8") as h: json.dump(d, h)
            os.replace(SHARE_SKIP_F + ".new", SHARE_SKIP_F)
        except OSError: pass
    return name in d if name else d


def share_vols(txt):
    """Hàm thuần: kết quả "sm list-volumes all" → id các Ổ ẢO / ổ rời ĐANG GẮN là ổ chung của giả lập
       (Android 15: ổ STUB tên MuMuShared — chính là mục "… Shared Files" trong app Files). Bộ nhớ trong (private, emulated;0) không bao giờ đụng."""
    out = []
    for ln in (txt or "").splitlines():
        p = ln.split()
        if (len(p) >= 2 and p[1] == "mounted" and not p[0].startswith(("private", "emulated")) and re.fullmatch(r"[\w:,.-]{1,64}", p[0])
                and (SHARE_SRC_RX.search(p[0]) or p[0].startswith(("stub", "public")))): out.append(p[0])
    return out


SHARE_LBL_F = os.path.join(HOME, "redroid", "share-lbl.json")
SHARE_LBL_RX = re.compile(r"(?i)mumu|nemu|netease|shared f")


def _share_lbl(name=None, titles=None):
    """Sổ "app Files của máy nào còn mục mang tên giả lập" (để web admin thấy). Gọi có name → ghi; trả cả sổ."""
    try:
        with open(SHARE_LBL_F, encoding="utf-8") as h: d = json.load(h)
    except (OSError, ValueError): d = {}
    if name is not None:
        if titles: d[name] = list(titles)[:3]
        else: d.pop(name, None)
        try:
            with open(SHARE_LBL_F + ".new", "w", encoding="utf-8") as h: json.dump(d, h, ensure_ascii=False)
            os.replace(SHARE_LBL_F + ".new", SHARE_LBL_F)
        except OSError: pass
    return d


def share_labels(s_):
    """Tên các mục (ổ) app Files đang hiện mà còn mang tên giả lập. [] = sạch · None = không hỏi được."""
    q = "content query --uri content://com.android.externalstorage.documents/root --projection title"
    o = adb("-s", s_, "shell", f"su -c '{q}' 2>&1 | head -12", timeout=30).stdout or ""
    if "title=" not in o and "Could not find provider" not in o:   # 03/12i: Android 15 của giả lập (adb không có su) — quyền thường của adb cũng đọc được danh sách này
        o = adb("-s", s_, "shell", f"{q} 2>&1 | head -12", timeout=30).stdout or ""
    if "title=" not in o: return None
    return [t.strip()[:40] for t in re.findall(r"title=([^,\r\n]*)", o) if SHARE_LBL_RX.search(t)]


# 03/12i · ANDROID 15 của giả lập (KernelSU — adb không có su): lệnh thường KHÔNG gỡ được ổ chung ("sm unmount" / "umount" bị từ chối) → máy chủ báo
#   "chưa tách được" và app Files vẫn hiện mục "… Shared Files" (chủ shop gặp 03/12 10:47 trên máy Android 15). Giờ: lệnh thường không được thì
#   dùng root qua "adb root" ĐÚNG 1 LỆNH rồi "adb unroot" (cùng cách đang dùng để nới bộ nhớ máy Android 15 — _dg_root). adbd khởi động lại nên chạm
#   của khách có thể khựng 1–2 giây → chống lặp: root rồi mà ổ vẫn còn gắn, hoặc ổ tự gắn lại quá 3 lần / giờ → 7 ngày không đụng máy đó nữa.
SHARE_ROOT_F = os.path.join(HOME, "redroid", "share-root.json")


def _share_tries(name):
    """Số lần đã phải dùng root để tách máy này trong 1 giờ qua (tính cả lần này)."""
    try:
        with open(SHARE_ROOT_F, encoding="utf-8") as h: d = json.load(h)
    except (OSError, ValueError): d = {}
    now_ = time.time()
    d = {k: [t for t in v if now_ - float(t) < 3600] for k, v in d.items() if isinstance(v, list)}
    d = {k: v for k, v in d.items() if v}
    d.setdefault(name, []).append(int(now_))
    try:
        with open(SHARE_ROOT_F + ".new", "w", encoding="utf-8") as h: json.dump(d, h)
        os.replace(SHARE_ROOT_F + ".new", SHARE_ROOT_F)
    except OSError: pass
    return len(d[name])


# 03/12j · ANDROID 15 — SỐ ĐO MÁY THẬT sau bản 03/12i (chủ shop 03/12 11:55: "adr 15 vẫn thấy chữ mumu"):
#   • /proc/mounts của Android 15 KHÔNG có dòng nào kiểu mumuvmmsf / vboxsf → ổ chung ở đó dùng KIỂU Ổ KHÁC; bản cũ chỉ nhận 2 kiểu đó nên không thấy
#     điểm gắn nào, chỉ thấy "ổ ảo" MuMuShared rồi gọi "sm unmount" — lệnh này không có tác dụng với ổ ảo của giả lập (kể cả bằng root) → báo "vẫn còn
#     gắn" và đưa máy vào sổ bỏ qua 7 ngày.
#   Giờ: (1) nhận ổ chung theo TÊN NGUỒN / ĐIỂM GẮN với mọi kiểu ổ + hỏi thẳng "/mnt/shared/MuMuShared có phải điểm gắn không" (số thiết bị khác thư
#   mục cha); (2) dữ liệu RIÊNG = không còn ĐIỂM GẮN nào — bản ghi ổ ảo còn lại không tính, không dùng root vì nó; (3) mục mang tên giả lập trong app
#   Files (do bản ghi ổ ảo còn lại) → tắt app hệ thống hiện mục đó như Android 12, lệnh thường bị từ chối thì dùng root; (4) ghi LÝ DO từng máy chưa
#   xong vào logs/home-status.json → web admin đọc được; (5) sổ bỏ qua đổi tên file → các máy bản 03/12i lỡ đưa vào sổ được thử lại.
SHARE_TOP = "/mnt/shared/MuMuShared"
LOOK_CMD = ("cat /proc/mounts; echo '#VOLS#'; sm list-volumes all 2>/dev/null; echo '#DEV#'; "
            "stat -c %d /mnt/shared " + SHARE_TOP + " 2>/dev/null | tr '\\n' ' '")
_SHARE_WHY = {}


def share_lock(name, port, quiet=False):
    """Tách máy khỏi ổ chung của giả lập. True = vừa tách / vừa ẩn mục · False = đang riêng sẵn / không áp dụng · None = chưa xong (đã in lý do)."""
    if EMU != "mumu" or not SHARE_LOCK: return False
    if _share_skip(name): _SHARE_WHY[name] = "bo-qua-7-ngay"; return False
    s_ = f"127.0.0.1:{port}"
    foreign = lambda vs: [v for v in vs if not SHARE_SRC_RX.search(v)]       # ổ rời / ổ ảo KHÁC (public:…, stub:…) — gỡ được bằng lệnh của Android
    def look():                                                # adb chưa trả lời KHÔNG được hiểu là "đã gỡ hết" → hỏi lại vài lần, vẫn không được → None
        for _ in range(4):
            raw = adb("-s", s_, "shell", LOOK_CMD, timeout=25).stdout or ""
            m, sep, rest = raw.partition("#VOLS#"); v, _, dv = rest.partition("#DEV#")
            if sep and m.strip():
                mp = share_mps(m); d = dv.split()
                if len(d) == 2 and d[0] != d[1] and SHARE_TOP not in mp: mp.append(SHARE_TOP)   # là điểm gắn mà /proc/mounts không kể tên
                return mp, share_vols(v)
            time.sleep(2)
        return None
    st0 = look()
    if st0 is None: return False                               # chưa hỏi được máy → lượt canh sau
    mps, vols = st0
    if not mps and not foreign(vols):                          # không còn điểm gắn nào = dữ liệu đã riêng; chỉ còn (nếu có) mục mang tên giả lập trong app Files
        lbl = share_labels(s_) if vols else _share_lbl().get(name)
        if not lbl:
            if vols and lbl is not None: _share_lbl(name, [])
            _SHARE_WHY.pop(name, None); return False
        _share_lbl(name, lbl)
        if vols:                                               # thử lệnh gỡ của Android (không root, 1 lệnh): bản giả lập nào gỡ được bản ghi ổ ảo thì mục tự mất, khỏi tắt app hệ thống
            adb("-s", s_, "shell", "; ".join(f"sm unmount '{v}' 2>/dev/null" for v in vols) + "; true", timeout=60)
            lb2 = share_labels(s_)
            if lb2 is not None and not lb2:
                _share_lbl(name, []); _SHARE_WHY.pop(name, None)
                print(f"   🔒 {name}: đã gỡ ổ ảo của giả lập (0 điểm gắn, {len(vols)} ổ ảo) — mục ổ chung biến khỏi app Files", flush=True); return True
        if files_root_hide(name, s_): _SHARE_WHY.pop(name, None); return True
        _SHARE_WHY[name] = "chua-an-nhan"; return False
    one = lambda m: f"umount -l '{m}' 2>/dev/null || su -c \"umount -l '{m}'\" 2>/dev/null || su 0 umount -l '{m}' 2>/dev/null"
    vol1 = lambda v: f"sm unmount '{v}' 2>/dev/null || su -c \"sm unmount '{v}'\" 2>/dev/null"
    adb("-s", s_, "shell", "; ".join([vol1(v) for v in vols] + [one(m) for m in mps]) + "; true", timeout=120)
    lm, lv = look() or (mps, vols)
    if lm or foreign(lv):                                      # lệnh thường bị từ chối (Android 15 / KernelSU) → root đúng 1 lệnh (adb root … adb unroot)
        try: ro = _dg_root(port, "; ".join([f"sm unmount {v}" for v in lv] + [f"umount -l {m}" for m in lm]) + "; echo DG_END", timeout=120)
        except Exception: ro = None
        if ro is not None:
            st1 = look()
            if st1 is None:
                _SHARE_WHY[name] = "adb-im-sau-root"
                print(f"   ⚠ {name}: vừa dùng quyền root để tách ổ chung nhưng máy chưa trả lời lại — lượt canh sau kiểm tiếp", flush=True); return None
            lm, lv = st1
            if lm or foreign(lv):
                _share_skip(name, add=True); _SHARE_WHY[name] = "root-con-gan:%d+%d" % (len(lm), len(foreign(lv)))
                print(f"   ⚠ {name}: đã dùng quyền root mà ổ chung của giả lập vẫn còn gắn (còn {len(lm)} điểm gắn, {len(foreign(lv))} ổ ảo) — 7 ngày tới không đụng máy này nữa (tránh làm khựng máy khách nhiều lần)", flush=True)
                try:                                           # dữ liệu chưa tách được thì ít nhất cũng ẩn mục mang tên giả lập
                    lb = share_labels(s_)
                    if lb: _share_lbl(name, lb); files_root_hide(name, s_)
                except Exception: pass
                return None
            if _share_tries(name) > 3:
                _share_skip(name, add=True)
                print(f"   ⚠ {name}: ổ chung của giả lập tự gắn lại nhiều lần trong 1 giờ — lần này vẫn tách, 7 ngày tới không đụng máy này nữa", flush=True)
    if lm or foreign(lv):
        _SHARE_WHY[name] = "khong-root:%d+%d" % (len(lm), len(foreign(lv)))
        print(f"   ⚠ {name}: chưa tách được khỏi ổ chung của giả lập (còn {len(lm)}/{len(mps)} điểm gắn, {len(foreign(lv))}/{len(vols)} ổ ảo — adb của máy này chưa có quyền root?)", flush=True); return None
    wt = "for d in " + " ".join(SHARE_DIRS) + "; do mkdir -p /sdcard/$d 2>/dev/null; f=/sdcard/$d/.cb_w$$; echo x > $f 2>/dev/null && rm -f $f || echo BAD=$d; done; echo W_END"
    o = adb("-s", s_, "shell", wt, timeout=40).stdout or ""
    if "BAD=" in o and "W_END" in o:                             # thư mục riêng nằm dưới điểm gắn do giả lập tạo bằng root → cho đúng chủ / quyền như thư mục chuẩn bên cạnh
        fix = ("ref=/data/media/0/Documents; [ -d $ref ] || ref=/data/media/0/Alarms; [ -d $ref ] || ref=/data/media/0/Android; "
               "og=$(stat -c %u:%g $ref); md=$(stat -c %a $ref); for d in " + " ".join(SHARE_DIRS) + "; do p=/data/media/0/$d; [ -d $p ] || mkdir -p $p; chown $og $p; chmod $md $p; restorecon $p 2>/dev/null; done")
        adb("-s", s_, "shell", f"sh -c '{fix}' 2>/dev/null || su -c '{fix}' 2>/dev/null; true", timeout=40)
        o = adb("-s", s_, "shell", wt, timeout=40).stdout or ""
        if "BAD=" in o and "W_END" in o:                         # 03/12j: Android 15 không có su → root đúng 1 lệnh
            try: _dg_root(port, fix + "; echo DG_END", timeout=60)
            except Exception: pass
            o = adb("-s", s_, "shell", wt, timeout=40).stdout or ""
    if "W_END" not in o or "BAD=" in o:
        bad = ", ".join(re.findall(r"BAD=(\w+)", o)) or "không kiểm được"
        _share_skip(name, add=True); _SHARE_WHY[name] = "thu-muc:" + bad[:40]
        print(f"   ⚠ {name}: đã tách khỏi ổ chung nhưng thư mục riêng chưa ghi được ({bad}) — 7 ngày tới không đụng máy này; khởi động lại máy là về như cũ", flush=True); return None
    top = sorted({m for m in mps if re.fullmatch(r"/mnt/shared/[\w.-]+", m)})
    # thư mục gắn (giờ rỗng) + bộ nhớ đệm danh sách ổ của app Files → bỏ, để mục "… Shared Folder" không còn chỗ bám; Android tự dựng lại danh sách khi khách mở Files
    adb("-s", s_, "shell", "".join(f"su -c \"rmdir '{m}'\" 2>/dev/null; " for m in top)
        + "for p in com.android.externalstorage com.android.documentsui com.google.android.documentsui; do am force-stop $p 2>/dev/null; done; true", timeout=40)
    lbl = share_labels(s_)
    _share_lbl(name, lbl or [])
    if lbl and files_root_hide(name, s_): lbl = []
    if lbl: _SHARE_WHY[name] = "chua-an-nhan"
    else: _SHARE_WHY.pop(name, None)
    print(f"   🔒 {name}: đã tách khỏi ổ chung của giả lập ({len(mps)} điểm gắn, {len(vols)} ổ ảo) — Tải xuống / Ảnh… giờ là bộ nhớ riêng của máy"
          + ("" if not lbl else " · ⚠ app Files vẫn còn mục: " + ", ".join(lbl)), flush=True)
    return True


# ---------- 03/12e: Android 12 của giả lập — mục "… Shared Folder" trong app Files ----------
#   Kết quả quét máy thật: mục đó do CHÍNH app hệ thống com.android.externalstorage của giả lập tự thêm (root_id=MuMuShared, tên nằm trong app đó,
#   có cả bản tiếng Pháp / Đức) → gỡ ổ chung + bỏ thư mục gắn xong nó VẪN hiện. Không sửa app của giả lập → TẮT app đó (pm disable-user, bật lại được
#   bằng launcher --off). Đổi lại: app Files mất mục duyệt TOÀN BỘ bộ nhớ máy — vẫn còn Tải xuống / Ảnh / Video / Nhạc / Tài liệu; app quản lý file
#   khách tự cài vẫn duyệt bình thường. Không muốn đánh đổi: FILES_ROOT_HIDE=0 trong cloudphone.conf.
FILES_ROOT_HIDE = str(CONF.get("FILES_ROOT_HIDE", "1")).strip() != "0"
FILES_PROV = "com.android.externalstorage"


def files_root_hide(name, s_):
    if not FILES_ROOT_HIDE: return False
    o = adb("-s", s_, "shell", f"(pm disable-user --user 0 {FILES_PROV} >/dev/null 2>&1 || su -c 'pm disable-user --user 0 {FILES_PROV}' >/dev/null 2>&1); "
            f"grep -q -x {FILES_PROV} /data/local/tmp/.cb_hidden 2>/dev/null || echo {FILES_PROV} >> /data/local/tmp/.cb_hidden; "
            "for p in com.android.documentsui com.google.android.documentsui; do am force-stop $p 2>/dev/null; done; "
            f"echo OFF=$(pm list packages -d 2>/dev/null | grep -c -x 'package:{FILES_PROV}')", timeout=60).stdout or ""
    if "OFF=1" not in o:                                       # 03/12j: Android 15 — lệnh thường bị từ chối, adb không có su → root đúng 1 lệnh (adb root … adb unroot)
        try:                                                   # tối đa 2 lần / giờ / máy — adbd phải khởi động lại, không lặp 2 phút / lần trên máy khách
            if _share_tries(name + "|an") <= 2 and _dg_root(int(s_.rsplit(":", 1)[1]), f"pm disable-user --user 0 {FILES_PROV}; echo DG_END", timeout=60) is not None:
                o = adb("-s", s_, "shell", f"grep -q -x {FILES_PROV} /data/local/tmp/.cb_hidden 2>/dev/null || echo {FILES_PROV} >> /data/local/tmp/.cb_hidden; "
                        "for p in com.android.documentsui com.google.android.documentsui; do am force-stop $p 2>/dev/null; done; "
                        f"echo OFF=$(pm list packages -d 2>/dev/null | grep -c -x 'package:{FILES_PROV}')", timeout=60).stdout or ""
        except Exception: pass
    if "OFF=1" not in o:
        print(f"   ⚠ {name}: chưa ẩn được mục ổ chung của giả lập trong app Files", flush=True); return False
    _share_lbl(name, [])
    print(f"   🙈 {name}: đã ẩn mục ổ đĩa mang tên giả lập trong app Files (Tải xuống / Ảnh / Video vẫn còn)", flush=True)
    return True


# ---------- 03/12c: app của giả lập có BIỂU TƯỢNG mang tên giả lập (cửa hàng, nhân bản app) → TẮT (không gỡ, không sửa file); launcher --off bật lại ----------
BRAND_APPS = ("com.netease.mumu.cloner",)    # 10/12z: bỏ com.mumu.store — MuMu cài APK qua app này (tắt = khách bấm file .apk không cài được)


def brand_hide(name, port):
    s_ = f"127.0.0.1:{port}"
    o = adb("-s", s_, "shell", "for p in " + " ".join(BRAND_APPS) + "; do pm list packages -e $p 2>/dev/null | grep -q \"^package:$p$\" && pm disable-user --user 0 $p >/dev/null 2>&1 "
            "&& echo HID=$p && echo $p >> /data/local/tmp/.cb_hidden; done; true", timeout=60).stdout or ""
    hid = [p for p in re.findall(r"HID=([\w.]+)", o) if p in BRAND_APPS]
    if hid: print(f"   🙈 {name}: đã tắt app của giả lập: " + ", ".join(hid), flush=True)
    return hid


def brand_unhide(s_):
    o = adb("-s", s_, "shell", "cat /data/local/tmp/.cb_hidden 2>/dev/null", timeout=15).stdout or ""
    back = [p for p in BRAND_APPS + (FILES_PROV,) if p in o.split()]
    if back: adb("-s", s_, "shell", "; ".join(f"pm enable {p} >/dev/null 2>&1" for p in back) + "; rm -f /data/local/tmp/.cb_hidden", timeout=40)
    return back


def launcher_file():
    """(đường dẫn APK, mã bản 12 ký tự) khi cblauncher.apk khớp sha256 ghi trong cblauncher.json — thiếu / lệch / sai gói → (None, "")."""
    try:
        with open(LCH_JSON, encoding="utf-8") as h: j = json.load(h)
        want = str(j.get("sha256", "")).lower()
        if len(want) != 64 or j.get("pkg") != LCH_PKG: return None, ""
        with open(LCH_APK, "rb") as h: d = h.read()
        if not (20000 < len(d) < 20000000) or hashlib.sha256(d).hexdigest() != want: return None, ""
        return LCH_APK, want[:12]
    except Exception:
        return None, ""


def _lch_get(fn):
    import urllib.request
    for url, hdr in ((CPSU_API + fn, {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
                     (CPSU_RAW + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"})):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=90) as r: return r.read()
        except Exception: pass
    return None


def launcher_sync(force=False):
    """Bản CloudBlue Home mới nhất trên GitHub → thư mục redroid (hỏi tối đa 20 phút / lần). Chỉ thay file khi APK tải về KHỚP sha256 trong cblauncher.json."""
    chk = LCH_JSON + ".chk"
    try:
        if not force and time.time() - os.path.getmtime(chk) < LCH_SYNC_S: return launcher_file()
    except OSError: pass
    try:
        os.makedirs(LCH_DIR, exist_ok=True)
        with open(chk, "w") as h: h.write(str(int(time.time())))
    except OSError: pass
    try:
        raw = _lch_get("cblauncher.json"); j = json.loads(raw.decode("utf-8")) if raw else None
        want = str((j or {}).get("sha256", "")).lower()
        if j and len(want) == 64 and j.get("pkg") == LCH_PKG and launcher_file()[1] != want[:12]:
            d = _lch_get("cblauncher.apk")
            if d and hashlib.sha256(d).hexdigest() == want:
                with open(LCH_APK + ".tmp", "wb") as h: h.write(d)
                os.replace(LCH_APK + ".tmp", LCH_APK)
                with open(LCH_JSON + ".tmp", "wb") as h: h.write(raw)
                os.replace(LCH_JSON + ".tmp", LCH_JSON)
                print(f"   🏠 đã tải CloudBlue Home bản {j.get('ver')} ({want[:12]})", flush=True)
    except Exception as e:
        print(f"   (chưa tải được CloudBlue Home: {type(e).__name__}: {e})", flush=True)
    return launcher_file()


_LCH_U = {}                                   # máy → số giây Android đã chạy từ lần bật gần nhất (None = không đọc được) — cho chế độ "máy khởi động lại mới đổi"
_LCH_E = {}                                   # máy → còn app của giả lập (BRAND_APPS) đang bật không — _lch_state hỏi luôn trong cùng lệnh adb
_LCH_B = {}                                   # 10/12d: máy → dấu "đã bật nền Ảnh CloudBlue" (/data/local/tmp/.cb_bg) — _lch_state hỏi luôn
_LCH_BF = {}                                  # 10/12d: lần gửi nền Home lỗi gần nhất (giây) — chống thử lại mỗi 2 phút
# 10/12d · NỀN THƯƠNG HIỆU BẮT BUỘC (chủ 10/12 10:36: "nhiều máy chưa lên ảnh nền … không được để lộ là giả lập", ảnh: màn CloudBlue Home mà nền là
#   logo MuMu). CloudBlue Home mặc định vẽ HÌNH NỀN CỦA MÁY (nền = 1) → hình nền hệ thống bị giả lập đặt lại (MuMu: ảnh logo M) là lộ ngay. Máy thật
#   đã dùng nền « Ảnh CloudBlue » (cb_bg 0, ảnh đóng sẵn trong app — realphone.launcher_cfg). Nay mọi máy ảo cũng vậy: lượt canh launcher (~2 phút)
#   gửi cb_bg 0 cho máy chưa có dấu .cb_bg = HOME_BG_MARK (mỗi máy 1 lần / dấu — khách tự chọn nền khác trong ⋮ Tuỳ chỉnh thì giữ). HOME_BG=0 tắt.
HOME_BG = str(CONF.get("HOME_BG", "1")).strip() != "0"
HOME_BG_MARK = "1"
HOME_BG_SH = ("am broadcast -f 32 -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --ei cb_bg 0 2>&1")   # -f 32: cả app đang ở trạng thái dừng
def home_bg(name, s_, force=False):
    """Bật nền « Ảnh CloudBlue » cho CloudBlue Home. True = vừa gửi · False = đã có / tắt · None = lỗi."""
    if not HOME_BG or (not force and _LCH_B.get(s_) == HOME_BG_MARK): return False
    if not force and time.time() - _LCH_BF.get(s_, 0) < 1800: return None     # vừa lỗi → 30 phút mới thử lại (không rác nhật ký mỗi 2 phút)
    o = adb("-s", s_, "shell", HOME_BG_SH, timeout=30).stdout or ""
    if "Broadcast completed" not in o:
        _LCH_BF[s_] = time.time()
        print(f"   ⚠ {name}: chưa bật được nền Ảnh CloudBlue cho CloudBlue Home — {o.strip()[-120:]}", flush=True); return None
    _LCH_BF.pop(s_, None)
    adb("-s", s_, "shell", f"echo {HOME_BG_MARK} > /data/local/tmp/.cb_bg", timeout=15)
    _LCH_B[s_] = HOME_BG_MARK
    print(f"   🖼 {name}: CloudBlue Home dùng nền Ảnh CloudBlue (không lộ hình nền giả lập)", flush=True)
    return True


def _lch_state(s_):
    """1 lệnh adb: (bản đã cài theo dấu, app còn trong máy?, màn hình chính mặc định hiện tại "gói/lớp" hoặc "")."""
    o = adb("-s", s_, "shell", f"echo M=$(cat /data/local/tmp/.cb_home 2>/dev/null); echo P=$(pm path {LCH_PKG} 2>/dev/null | head -1); "
            "echo H=$(cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null | tail -1); "
            "echo E=$(pm list packages -e 2>/dev/null | grep -c -E '^package:(" + "|".join(p.replace(".", "[.]") for p in BRAND_APPS) + ")$'); "
            "echo U=$(cut -d. -f1 /proc/uptime 2>/dev/null); echo B=$(cat /data/local/tmp/.cb_bg 2>/dev/null)", timeout=25).stdout or ""
    kv = dict(ln.split("=", 1) for ln in o.splitlines() if "=" in ln)
    _LCH_B[s_] = kv.get("B", "").strip()
    cur = kv.get("H", "").strip()
    _LCH_E[s_] = kv.get("E", "").strip() not in ("", "0")
    _LCH_U[s_] = int(kv["U"]) if kv.get("U", "").strip().isdigit() else None
    return kv.get("M", "").strip(), "package:" in kv.get("P", ""), (cur if _CMP_RX.fullmatch(cur) and not cur.startswith("android/") else "")


# 03/12f · CỠ HIỂN THỊ MẶC ĐỊNH của máy dùng giao diện CloudBlue: "độ rộng nhỏ nhất" ~450 dp (chủ shop chọn — vừa mắt hơn mức gốc 360 dp).
#   Đặt 1 LẦN lúc máy được chuyển sang giao diện mới; máy khách ĐÃ tự chỉnh cỡ thì giữ cỡ của khách. Ghi mốc vào cài đặt Android cb_dpi_default
#   để nút "Cỡ mặc định" (cpapi /density) trả về đúng mức này. Sau đó khách chỉnh to / nhỏ tuỳ ý. HOME_SW=0 = không đổi cỡ.
HOME_SW = (lambda v: int(float(v)) if re.fullmatch(r"\s*\d{1,4}(\.\d+)?\s*", str(v)) else 450)(CONF.get("HOME_SW", 450))   # 03/12g: đọc thẳng CONF (bản 03/12f gọi _cf() — hàm định nghĩa ở CUỐI file → phonectl không chạy được)


def home_dpi_plan(txt, sw=None):
    """Hàm thuần: kết quả "wm size; wm density" → (mật độ mặc định mới, có đặt luôn không). None = không đọc được / tắt.
       Không đặt khi khách đã tự chỉnh (mật độ đang dùng khác mức gốc của máy)."""
    sw = HOME_SW if sw is None else sw
    size = {k: (int(a), int(b)) for k, a, b in re.findall(r"(Physical|Override) size:\s*(\d+)x(\d+)", txt or "")}
    den = {k: int(v) for k, v in re.findall(r"(Physical|Override) density:\s*(\d+)", txt or "")}
    w, h = size.get("Override") or size.get("Physical") or (0, 0)
    short = min(w, h); pd = den.get("Physical") or 0; cur = den.get("Override") or pd
    if not sw or not short or not cur: return None
    base = max(160, min(640, round(short / 2.25))) if "Override" in size else pd       # mức gốc — cùng cách tính với cpapi /density
    d = max(120, min(640, round(short * 160 / sw)))
    return d, (cur == base and d != cur)


def home_dpi(name, s_):
    p = home_dpi_plan(adb("-s", s_, "shell", "wm size; wm density", timeout=20).stdout)
    if not p: return False
    d, do = p
    adb("-s", s_, "shell", f"settings put global cb_dpi_default {d}" + (f"; wm density {d}" if do else ""), timeout=25)
    if do: print(f"   📐 {name}: cỡ hiển thị mặc định mới ({HOME_SW} dp)", flush=True)
    return do


# 10/12j · CloudBlue Home 2 (mọi app ra màn chính, biểu tượng bản clone) CHỈ cho máy MỚI — chủ shop: "máy cũ để nguyên". Máy đã có Home 1.x
#   giữ 1.x mãi (cả lúc khởi động lại); máy chưa từng có / khách đã gỡ / máy vừa được cứu kẹt / admin --force → cài bản mới.
#   Đời (gen) = số trước dấu chấm của bản ("1.26" → 1, "2.31" → 2). Máy ghi bản đã cài vào /data/local/tmp/.cb_home_v (máy cũ chưa có
#   → đọc versionName của app; không đọc được → coi là đời 1).
LCH_VER_F = "/data/local/tmp/.cb_home_v"


def lch_gen(ver):
    """Hàm thuần: đời của bản CloudBlue Home ("2.31" → 2). Rỗng / không phải dạng số.số → 1."""
    m = re.match(r"\s*(?:versionName=)?(\d{1,4})\.", str(ver or ""))
    try: return max(1, int(m.group(1))) if m else 1
    except (TypeError, ValueError): return 1


def lch_may_upgrade(mark, ver, force):
    """Hàm thuần: máy đang có bản `mark` ("" = chưa từng có) được nâng lên bản `ver` không. Máy đời cũ hơn (1.x → 2.x) KHÔNG nâng, trừ force."""
    if force: return True
    if not str(mark or "").strip(): return True
    if lch_gen(mark) < lch_gen(ver): return False
    return True


def lch_srv_ver(j):
    """Hàm thuần: bản của cblauncher.json ("ver", có "gen" thì lấy đời theo "gen") → "2.31". Không có → ""."""
    j = j if isinstance(j, dict) else {}
    v = str(j.get("ver") or "").strip()
    g = j.get("gen")
    if isinstance(g, int) and not isinstance(g, bool) and g >= 1 and lch_gen(v) != g:
        return f"{g}.{int(j.get('code') or 0)}"
    return v


def launcher_ver():
    """Bản (dạng "2.31") của cblauncher.json đang có trên máy chủ — "" khi không đọc được."""
    try:
        with open(LCH_JSON, encoding="utf-8") as h: return lch_srv_ver(json.load(h))
    except Exception: return ""


def _lch_dev_ver(s_):
    """Bản CloudBlue Home đang cài trong máy: dấu .cb_home_v, không có thì versionName của app; không đọc được → "1.0" (máy cũ)."""
    o = adb("-s", s_, "shell", f"cat {LCH_VER_F} 2>/dev/null; dumpsys package {LCH_PKG} 2>/dev/null | grep -m1 versionName", timeout=25).stdout or ""
    for ln in o.splitlines():
        m = re.search(r"(?:^|versionName=)\s*(\d{1,4}\.[\w.]*)", ln.strip())
        if m: return m.group(1)
    return "1.0"


def set_launcher(name, port, force=False, quiet=False, st=None, upgrade=True):
    """Cài (hoặc cập nhật) CloudBlue Home + đặt làm màn hình chính mặc định. True = vừa cài / vừa đặt lại · False = đã đúng sẵn · None = không làm được."""
    fp, ver = launcher_file()
    if not fp:
        if not quiet: print(f"   ⚠ {name}: máy chủ chưa có cblauncher.apk hợp lệ (phonectl launcher để tải)", flush=True)
        return None
    if not force and heal_hold(name, ver): return False     # 04/12e: máy vừa kẹt khởi động với ĐÚNG bản này → giữ màn hình chính gốc tới khi có bản mới
    s_ = f"127.0.0.1:{port}"
    hr = _heal_load().get(name); healed = False
    if isinstance(hr, dict) and hr.get("dis"):                 # 04/12f: lúc cứu kẹt đã TẮT bản cũ → bật lại rồi mới cài bản mới / đặt màn hình chính
        adb("-s", s_, "shell", f"pm enable --user 0 {LCH_PKG} 2>&1", timeout=30)
        _heal_put(name, hr.get("ver", ""), False, hr.get("t"))
        upgrade = healed = True                                # 10/12e: máy từng kẹt vì bản cũ → luôn cài bản mới (không bật lại bản cũ) — 10/12j: kể cả khác đời
    mark, have, cur = st or _lch_state(s_)
    did = ""; sv = launcher_ver()
    # 10/12e: upgrade=False (lượt canh máy đang chạy) → bản mới chỉ cài lúc bật máy · 10/12j: máy đã có Home đời cũ (1.x) giữ nguyên, không lên 2.x
    if force or not have or (mark != ver and (upgrade or not mark) and lch_may_upgrade(_lch_dev_ver(s_) if mark else "", sv, healed)):
        def inst():
            r = adb("-s", s_, "install", "-r", fp, timeout=240); return (r.stdout or "") + (r.stderr or "")
        out = inst()
        if "Success" not in out and re.search(r"UPDATE_INCOMPATIBLE|signatures do not match|VERSION_DOWNGRADE", out):
            adb("-s", s_, "uninstall", LCH_PKG, timeout=60); out = inst()       # bản thử ký khoá khác / bản cao hơn → gỡ rồi cài (chỉ mất cách xếp biểu tượng)
        if "Success" not in out:
            print(f"   ⚠ {name}: chưa cài được CloudBlue Home — {out.strip()[-160:]}", flush=True); return None
        adb("-s", s_, "shell", f"echo {ver} > /data/local/tmp/.cb_home", timeout=15)
        adb("-s", s_, "shell", f"echo {sv} > {LCH_VER_F}" if re.fullmatch(r"\d{1,4}\.[\w.]{1,20}", sv) else f"rm -f {LCH_VER_F}", timeout=15)   # 10/12j: đời bản đã cài
        did = "cài lại (khách đã gỡ)" if mark and not have else "cài"
        if not mark:                                           # lần ĐẦU máy này dùng giao diện CloudBlue → cỡ hiển thị mặc định mới (khách đã tự chỉnh thì giữ)
            try: home_dpi(name, s_)
            except Exception as e: print(f"   (cỡ hiển thị mặc định lỗi: {type(e).__name__}: {e})", flush=True)
        cur = _lch_state(s_)[2]                                # vừa gỡ bản thử thì Android bỏ luôn lựa chọn mặc định → hỏi lại rồi mới quyết
    if not cur.startswith(LCH_PKG + "/"):
        if cur: adb("-s", s_, "shell", f"[ -s /data/local/tmp/.cb_home_old ] || echo '{cur}' > /data/local/tmp/.cb_home_old", timeout=15)   # để --off trả đúng cái cũ
        o2 = (adb("-s", s_, "shell", f"cmd package set-home-activity {LCH_HOME} 2>&1", timeout=30).stdout or "")
        if "uccess" not in o2:
            print(f"   ⚠ {name}: đã cài CloudBlue Home nhưng chưa đặt được làm màn hình chính — {o2.strip()[-120:]}", flush=True); return None
        did = (did + " + " if did else "") + ("đặt lại làm màn hình chính (bị đổi sang " + cur.split("/")[0] + ")" if mark and have else "đặt làm màn hình chính")
        top = (adb("-s", s_, "shell", "dumpsys activity activities 2>/dev/null | grep -m1 -E 'ResumedActivity|mFocusedApp'", timeout=20).stdout or "").lower()
        if any(h in top for h in HOMES if h != LCH_PKG) or (cur and cur.split("/")[0].lower() in top):
            adb("-s", s_, "shell", "input keyevent 3", timeout=15)   # đang đứng ở màn hình chính cũ → về màn mới. Đang mở app của khách thì KHÔNG đụng.
        _HOME_CACHE.pop(port, None)
    elif (_LCH_U.get(s_) or 0) < HOME_NUDGE_S:
        # 04/12e: Android 10+ lúc khởi động chọn màn hình chính TRƯỚC khi dịch vụ vai trò (RoleService) nạp xong → có lần mở màn hình chính GỐC
        # của giả lập (MuMu: cửa hàng, nhân bản app, quảng cáo game) dù mặc định đã là CloudBlue Home (đo trên MuMu 15, ~1/3 lần bật) — khách
        # thấy tới khi tự bấm Home. Máy vừa bật (< HOME_NUDGE_S giây) mà đang đứng ở màn hình chính gốc → về CloudBlue Home. App của khách: không đụng.
        top = (adb("-s", s_, "shell", "dumpsys activity activities 2>/dev/null | grep -m1 -E 'ResumedActivity|mFocusedApp'", timeout=20).stdout or "").lower()
        if any(h.lower() + "/" in top for h in HOMES if h != LCH_PKG):
            adb("-s", s_, "shell", "input keyevent 3", timeout=15)
            did = (did + " + " if did else "") + "về màn chính CloudBlue (lúc bật máy Android mở màn chính gốc)"
            _HOME_CACHE.pop(port, None)
    if did: print(f"   🏠 {name}: CloudBlue Home {ver} — {did}", flush=True)
    try:                                                       # 10/12d: nền Ảnh CloudBlue (máy chưa có dấu .cb_bg)
        if "cài" in did and home_bg(name, s_, force=True): pass   # 10/12e: chỉ lúc vừa cài (máy mới / bật lại / khách gỡ) — máy cũ đang chạy không đụng
    except Exception as e: print(f"   (nền Ảnh CloudBlue lỗi: {type(e).__name__}: {e})", flush=True)
    if _LCH_E.get(s_):
        if brand_hide(name, port): did = did or "ẩn app"
        _LCH_E[s_] = False
    return bool(did)


def _home_old(s_):
    """Màn hình chính gốc để trả lại: dấu .cb_home_old (set_launcher ghi lúc đổi), không có thì màn hình chính khác đầu tiên của máy. "" = không thấy."""
    old = (adb("-s", s_, "shell", "cat /data/local/tmp/.cb_home_old 2>/dev/null", timeout=15).stdout or "").strip()
    if not _CMP_RX.fullmatch(old) or old.startswith(LCH_PKG):
        ls = (adb("-s", s_, "shell", "cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null", timeout=20).stdout or "")
        old = next((x.strip() for x in ls.splitlines() if _CMP_RX.fullmatch(x.strip()) and not x.strip().startswith((LCH_PKG, "android/", "com.android.settings"))), "")
    return old


def unset_launcher(name, port, quiet=False):
    """Trả màn hình chính gốc của giả lập + gỡ CloudBlue Home. False = máy không có app (không đụng gì)."""
    s_ = f"127.0.0.1:{port}"
    mark, have, cur = _lch_state(s_)
    if not have and not mark: return False
    old = _home_old(s_)
    if old: adb("-s", s_, "shell", f"cmd package set-home-activity {old} 2>&1", timeout=30)
    brand_unhide(s_)
    adb("-s", s_, "uninstall", LCH_PKG, timeout=60)
    adb("-s", s_, "shell", f"rm -f /data/local/tmp/.cb_home /data/local/tmp/.cb_home_old {LCH_VER_F}", timeout=15)
    _HOME_CACHE.pop(port, None)
    print(f"   {name}: đã gỡ CloudBlue Home" + (f", màn hình chính về {old.split('/')[0]}" if old else ""), flush=True)
    return True


# ---------- 04/12e: 🩹 MÁY KẸT KHỞI ĐỘNG VÌ CLOUDBLUE HOME BẢN CŨ (Android 15 MuMu — màn đen, chỉ có thanh trạng thái) ----------
#   CloudBlue Home tới bản 1.16 không "directBootAware". Android 15 của MuMu chọn màn hình chính lúc người dùng CHƯA mở khoá (đang khởi động)
#   rồi từ chối mở nó ("Package vn.cloudblue.launcher is not encryption aware") → không màn hình chính nào chạy → Android không bao giờ khởi
#   động xong (sys.boot_completed rỗng mãi, người dùng 0 kẹt BOOTING); khách bấm khởi động lại vẫn kẹt (2/3 lần bật). Bản mới (sau 1.16) sửa ở app.
#   Máy ĐANG kẹt: lượt canh ~2 phút ("launcher --all --guard") thấy Android chạy > HEAL_S giây mà chưa xong + màn hình chính là CloudBlue Home
#   bản cũ → trả màn hình chính gốc → khởi động lại máy (lên bình thường). Lên xong lượt canh cài bản mới rồi mới đặt lại; máy chủ còn đúng
#   bản cũ thì KHÔNG đặt lại cho máy đó (khỏi kẹt lần bật sau). Mỗi máy tối đa 1 lần / HEAL_GAP giây; lệnh khác đang tắt / bật máy → không chen.
HEAL_S = max(240, BOOT_WAIT + 30); HEAL_GAP = 1200; HEAL_F = os.path.join(HOME, "redroid", "home_heal.json")
HOME_NUDGE_S = 1200                                          # set_launcher: máy bật chưa tới 20 phút mà đứng ở màn chính gốc → về CloudBlue Home


def _heal_load():
    try:
        with open(HEAL_F, encoding="utf-8") as h: d = json.load(h)
        return d if isinstance(d, dict) else {}
    except Exception: return {}


def _heal_put(name, ver, dis=False, t=None):
    try:
        d = _heal_load(); d[name] = {"t": int(t or time.time()), "ver": ver, "dis": bool(dis)}
        os.makedirs(os.path.dirname(HEAL_F), exist_ok=True); tmp = HEAL_F + ".%d.tmp" % os.getpid()
        with open(tmp, "w", encoding="utf-8") as h: json.dump(d, h)
        os.replace(tmp, HEAL_F)
    except OSError: pass


def heal_hold(name, ver):
    """True = máy này vừa được cứu khỏi kẹt khởi động với ĐÚNG bản CloudBlue Home đang có trên máy chủ → chưa đặt lại (chờ bản mới)."""
    r = _heal_load().get(name)
    return bool(ver) and isinstance(r, dict) and r.get("ver") == ver


def heal_need(kv, wait=None):
    """Hàm thuần: kết quả lệnh kiểm (B = sys.boot_completed · U = số giây Android đã chạy · H = chủ màn hình chính · D = số dòng DIRECT_BOOT_AWARE
       của CloudBlue Home · S = trạng thái người dùng 0 · V = API Android) → có phải máy kẹt khởi động vì CloudBlue Home bản cũ không.
       Chỉ Android 10+ (API 29+): Android 9 không chọn màn hình chính lúc khoá (bản mới cũng KHÔNG directBootAware trên Android 9)."""
    wait = HEAL_S if wait is None else wait
    u, v = str(kv.get("U", "")).strip(), str(kv.get("V", "")).strip()
    return (str(kv.get("B", "")).strip() != "1" and u.isdigit() and int(u) >= wait and v.isdigit() and int(v) >= 29    # Android 9: màn chính không cần chạy trước mở khoá
            and re.search(r"(?:^|\s)" + re.escape(LCH_PKG) + r"(?:/|\s|$)", str(kv.get("H", "")).strip()) is not None   # vai trò HOME (tên gói) hoặc resolve (gói/lớp)
            and str(kv.get("D", "")).strip() in ("", "0") and "RUNNING_UNLOCKED" not in str(kv.get("S", "")))


def home_heal(name, port, p=None):
    """Máy kẹt khởi động vì CloudBlue Home bản cũ → trả màn hình chính gốc + khởi động lại máy (lệnh nền restart). True = vừa cứu (không chờ máy lên)."""
    r0 = _heal_load().get(name)
    if isinstance(r0, dict) and "dis" in r0 and time.time() - (r0.get("t") or 0) < HEAL_GAP: return False   # bản ghi 04/12e (chưa tắt app) → cứu lại ngay
    if p is not None:
        i = IDX(p)
        if i is not None and _op_busy(i): return False
    s_ = f"127.0.0.1:{port}"
    adb_connect(port)
    o = adb("-s", s_, "shell", "echo B=$(getprop sys.boot_completed); echo V=$(getprop ro.build.version.sdk); echo U=$(cut -d. -f1 /proc/uptime 2>/dev/null); "
            "echo H=$(cmd role get-role-holders --user 0 android.app.role.HOME 2>/dev/null; "
            "cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null | tail -1); "
            f"echo D=$(dumpsys package {LCH_PKG} 2>/dev/null | grep -c DIRECT_BOOT_AWARE); "
            "echo S=$(am get-started-user-state 0 2>&1 | head -1); echo M=$(cat /data/local/tmp/.cb_home 2>/dev/null)", timeout=45).stdout or ""
    kv = dict(ln.split("=", 1) for ln in o.splitlines() if "=" in ln)
    if not heal_need(kv): return False
    old = _home_old(s_)
    if not old:
        print(f"   ⚠ {name}: kẹt khởi động (CloudBlue Home bản cũ) nhưng không thấy màn hình chính gốc để trả lại", flush=True); return False
    r = adb("-s", s_, "shell", f"cmd package set-home-activity {old} 2>&1", timeout=30)
    # 04/12f: đo 05/12 trên 2 máy khách — chỉ đổi màn hình chính lúc máy đang kẹt KHÔNG đủ (lần bật sau Android vẫn mở CloudBlue Home bản cũ).
    # Tắt hẳn bản cũ (pm disable-user): app đã tắt thì Android không thể chọn làm màn hình chính dù lựa chọn được ghi ở đâu. Lên xong lượt canh
    # bật lại + cài bản mới (directBootAware) rồi mới đặt lại. sync: ghi xuống đĩa trước khi tắt-bật máy ảo.
    d = adb("-s", s_, "shell", f"pm disable-user --user 0 {LCH_PKG} 2>&1; sync", timeout=40)
    dis = "disabled" in (d.stdout or "")
    if "uccess" not in (r.stdout or "") and not dis:
        print(f"   ⚠ {name}: kẹt khởi động — chưa trả được màn hình chính gốc / chưa tắt được bản cũ: "
              f"{((r.stdout or '') + (d.stdout or '')).strip()[-160:]}", flush=True); return False
    _heal_put(name, kv.get("M", "").strip(), dis)
    _HOME_CACHE.pop(port, None)
    # Khởi động lại như khách bấm "Khởi động lại" (tắt máy ảo rồi bật — lệnh nền, lượt canh không phải chờ). KHÔNG dùng "adb reboot":
    # đo 04/12 trên MuMu 15, adb reboot có lần làm cầu adb của giả lập treo hẳn (device offline tới khi tắt-bật máy ảo).
    how = "khởi động lại máy" if _bg_pctl("restart", name) else ""
    if not how:
        _restart_write(name); adb("-s", s_, "reboot", timeout=30); how = "khởi động lại Android"
    print(f"   🩹 {name}: kẹt khởi động {kv.get('U', '?').strip()} giây (CloudBlue Home bản cũ, {kv.get('S', '').strip() or '?'}) → "
          f"trả màn hình chính {old.split('/')[0]}{' + tắt bản cũ' if dis else ''} + {how}", flush=True)
    return True


def _bg_pctl(*args):
    """Chạy "phonectl.py <args>" thành lệnh nền tách khỏi lệnh đang chạy (như _gfx_later). True = đã chạy được."""
    for fl in (0x00000008 | 0x00000200 | NOWIN, 0) if os.name == "nt" else (0,):
        try:
            subprocess.Popen([sys.executable, os.path.abspath(__file__)] + [str(x) for x in args], cwd=HOME, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=fl, close_fds=True)
            return True
        except OSError: continue
    return False


def cmd_launcher(a):
    if getattr(a, "wait", False) and a.name:                        # 04/12e: lệnh nền sau "restart" — chờ Android lên rồi mới canh (về CloudBlue Home ngay)
        p0 = rec(a.name)
        if p0:
            t0 = time.time()
            while time.time() - t0 < BOOT_WAIT and not booted(p0["port"]):
                adb_connect(p0["port"]); time.sleep(4)
            if booted(p0["port"]): android_ready(p0["port"], 60)
    fp, ver = launcher_sync(force=not a.guard)
    if not a.name and not a.all:
        print("CloudBlue Home: " + (f"file hợp lệ, bản {ver}" if fp else "CHƯA có file hợp lệ trên máy chủ (GitHub chưa có windows/cblauncher.apk?)")
              + " · công tắc: " + ("BẬT (máy bật lên tự cài, ~2 phút canh 1 lần)" if launcher_on() else "tắt")); return
    v = vms(); n = ok = ch = sh_ok = sh_bad = 0
    for p in load()["phones"]:
        if not ((a.all or p["name"] == a.name) and is_running(p["name"], p, v)): continue
        if a.guard and not booted(p["port"]):                      # máy đang lên: wait_boot sẽ lo — 04/12e: trừ máy KẸT khởi động vì CloudBlue Home bản cũ
            if not a.off and a.size is None:
                try: home_heal(p["name"], p["port"], p)
                except Exception as e: print(f"   ⚠ {p['name']}: cứu kẹt khởi động lỗi {type(e).__name__}: {e}", flush=True)
            continue
        if a.flagged and not launcher_on(p["name"]): continue      # 03/12d: chế độ "chỉ máy mới" / "thử" — máy không có tên trong launcher.on thì không đụng
        adb_connect(p["port"]); st = None
        if a.since and not a.off and a.size is None:               # 03/12f · chế độ "máy mới + máy khởi động lại": máy cũ ĐANG CHẠY từ trước mốc → bỏ qua
            s1 = f"127.0.0.1:{p['port']}"
            try: st = _lch_state(s1)
            except Exception: continue
            up = _LCH_U.get(s1)
            if not (st[0] or st[1]) and (up is None or time.time() - up < a.since): continue      # chưa từng dùng giao diện mới + bật từ TRƯỚC mốc
        n += 1
        try:
            if a.size is not None and not a.off:
                adb("-s", f"127.0.0.1:{p['port']}", "shell", f"am start -n {LCH_HOME} --ei cb_scale {max(0, min(3, a.size))}", timeout=30); r = True
            else:
                r = unset_launcher(p["name"], p["port"], quiet=a.guard) if a.off else set_launcher(p["name"], p["port"], force=a.force, quiet=a.guard, st=st, upgrade=a.force or not a.guard)
        except Exception as e: r = None; print(f"   ⚠ {p['name']}: {type(e).__name__}: {e}", flush=True)
        if r is not None: ok += 1
        if r: ch += 1
        if not a.off and a.size is None:                           # 🔒 cùng lượt: tách máy khỏi ổ chung của giả lập
            try: sh = share_lock(p["name"], p["port"], quiet=a.guard)
            except Exception as e: sh = None; print(f"   ⚠ {p['name']}: ổ chung {type(e).__name__}: {e}", flush=True)
            if sh is None: sh_bad += 1
            elif not _share_skip(p["name"]): sh_ok += 1          # 03/12j: máy đang nằm trong sổ bỏ qua KHÔNG tính là "đã riêng" (đếm riêng ở "skip")
            if sh: ch += 1
    if not a.off and a.size is None and (a.all or n):
        try:
            os.makedirs(os.path.dirname(HOME_ST_F), exist_ok=True)
            with open(HOME_ST_F + ".new", "w", encoding="utf-8") as h:
                json.dump({"at": int(time.time()), "all": bool(a.all), "n": n, "ok": ok, "ver": ver, "sh_ok": sh_ok, "sh_bad": sh_bad, "skip": len(_share_skip()), "why": dict(list(_SHARE_WHY.items())[:6]),
                           "lbl_bad": len(_share_lbl()), "lbl": sorted({t for v in _share_lbl().values() for t in v})[:3]}, h)
            os.replace(HOME_ST_F + ".new", HOME_ST_F)
        except OSError: pass
    if not a.guard or ch or n != ok or sh_bad: print(f"LAUNCHER_KQ may={n} xong={ok} doi={ch} loi={n - ok} o_chung_loi={sh_bad}" + (" (go)" if a.off else ""))


# ---------- 03/12b: 🔎 QUÉT NHÃN GIẢ LẬP — chỉ ĐỌC thông tin HỆ THỐNG của máy đang chạy ----------
#   Để biết chính xác còn chỗ nào trong Android hiện tên giả lập (ổ đĩa "… Shared Folder" trong app Files, app hệ thống, bàn phím, hình khởi động…)
#   trước khi viết phần ẩn / đổi tên. KHÔNG đọc app / file / tài khoản của khách: chỉ gói HỆ THỐNG, ổ đĩa, thuộc tính máy có tên giả lập; địa chỉ IP bị che.
BRAND_F = os.path.join(HOME, "logs", "brand-scan.json")
BRAND_RX = "mumu|nemu|netease|microvirt|memu|ldmnq|ldplayer|leidian|bignox|bluestacks"


def brand_scan(port):
    s_ = f"127.0.0.1:{port}"
    def q(cmd, n=1400, t=30):
        try: o = (adb("-s", s_, "shell", cmd, timeout=t).stdout or "").strip()
        except Exception as e: o = f"(lỗi {type(e).__name__})"
        return re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", "x.x.x.x", o)[:n]
    g = f"grep -i -E '{BRAND_RX}'"
    return {
        "sdk": q("getprop ro.build.version.sdk", 8),
        "pkgs": q(f"pm list packages -s 2>/dev/null | {g} | sed 's/^package://' | head -40"),
        "icons": q(f"cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER 2>/dev/null | grep / | {g} | head -12"),
        "homes": q("cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null | grep / | head -8", 500),
        "recents": q("dumpsys activity recents 2>/dev/null | grep -m3 -i -E 'mRecentsComponent|mRecentsUid'; settings get secure navigation_mode", 400),
        "vols": q("sm list-volumes all 2>/dev/null | head -12", 600),
        "mount": q("dumpsys mount 2>/dev/null | grep -i -E 'VolumeInfo|DiskInfo|VolumeRecord|fsLabel|fsUuid|description|nickname|internalPath| path=|type=' | head -50", 2600),
        "roots": q("content query --uri content://com.android.externalstorage.documents/root 2>&1 | cut -c1-260 | head -8", 1800),
        "docprov": q("dumpsys activity providers 2>/dev/null | grep -i document | cut -c1-160 | head -10", 1000),
        "storage": q("ls -d /storage/* /mnt/shared/* 2>/dev/null | head -14; ls -d /sdcard/*[Mm]u[Mm]u* 2>/dev/null | head -8", 700),
        "ime": q("ime list -s 2>/dev/null | head -6", 400),
        "bootanim": q("ls -l /system/media/bootanimation.zip /product/media/bootanimation.zip /system/product/media/bootanimation.zip /oem/media/bootanimation.zip 2>/dev/null | cut -c1-120", 500),
        "props": q(f"getprop | {g} | cut -c1-120 | head -40", 3000),
        "sets": q(f"for t in global secure system; do settings list $t 2>/dev/null | {g} | cut -c1-110 | sed \"s/^/$t: /\"; done | head -16", 1400),
        "overlay": q(f"cmd overlay list 2>/dev/null | {g} | head -8", 500),
        "roots_su": q("su -c 'content query --uri content://com.android.externalstorage.documents/root --projection root_id:title:flags' 2>&1 | cut -c1-200 | head -8", 1200),
        "strs": q("for p in com.android.externalstorage com.android.documentsui com.google.android.documentsui com.android.providers.media.module; do a=$(pm path $p 2>/dev/null | head -1 | cut -d: -f2); "
                  "[ -n \"$a\" ] && echo \"$p $(unzip -p $a resources.arsc 2>/dev/null | tr -d '\\000' | grep -a -o -i 'mumu[ A-Za-z]\\{0,24\\}' | sort -u | head -4 | tr '\\n' '|')\"; done", 900, 60),
        "mntdir": q("ls -la /mnt/shared/ 2>&1 | cut -c1-90 | head -10", 700),
        "mnts": q("grep -E ' /mnt/shared| /data/media/0/| /mnt/pass_through/0/emulated/0/' /proc/mounts | cut -d' ' -f1-3 | head -24; stat -c '%d %n' /mnt/shared /mnt/shared/* 2>/dev/null | head -8", 1500),   # 03/12j: kiểu ổ THẬT của ổ chung (Android 15 không phải mumuvmmsf)
        "shares": q("grep -E ' (mumuvmmsf|vboxsf|9p|virtiofs) ' /proc/mounts | cut -d' ' -f1-3 | head -30; id | cut -c1-60", 1800),
        "sys_rw": q("getprop ro.boot.verifiedbootstate; mount | grep -E ' /(system|product|vendor) ' | cut -c1-110 | head -4; (su -c id || su 0 id) 2>&1 | cut -c1-60", 500),
    }


def cmd_brandscan(a):
    """brandscan — quét 1 máy đang chạy cho MỖI bản Android trên máy chủ này (tối đa 3), ghi logs\\brand-scan.json (cloudphoned báo lên web cho admin). Chỉ đọc."""
    v = vms(); seen = set(); scans = []
    for p in load()["phones"]:
        if len(seen) >= 3: break
        if not is_running(p["name"], p, v) or not booted(p["port"]): continue
        adb_connect(p["port"])
        sdk = (adb("-s", f"127.0.0.1:{p['port']}", "shell", "getprop ro.build.version.sdk", timeout=15).stdout or "").strip()
        if not sdk.isdigit() or sdk in seen: continue
        seen.add(sdk)
        try: scans.append(brand_scan(p["port"]))
        except Exception as e: scans.append({"sdk": sdk, "err": f"{type(e).__name__}: {e}"})
    out = {"at": int(time.time()), "emu": EMU, "pctl": PCTL_SUB, "scans": scans}
    try:
        os.makedirs(os.path.dirname(BRAND_F), exist_ok=True)
        with open(BRAND_F + ".new", "w", encoding="utf-8") as h: json.dump(out, h, ensure_ascii=False)
        os.replace(BRAND_F + ".new", BRAND_F)
    except Exception as e: print(f"(không ghi được brand-scan.json: {e})")
    if not a.quiet:
        for sc in scans:
            print(f"== Android SDK {sc.get('sdk')}")
            for k, val in sc.items():
                if k != "sdk" and val: print(f"-- {k}\n{val}")
    print(f"BRAND_KQ ban_android={len(scans)}")


# 10/12m · 🩹 BẢN VÁ NÓNG MuMu LÀM CHROME TRẮNG TRANG. MuMu tự tải "bản vá nóng" vào /data/system/etc/mumu-configs (nhãn
# persist.sys.hot_update_working_tag 12.2662 > ro.build.hot_update_system_tag 12.2554, tải 09/12) → trên Android 12 zygote riêng của
# Chrome / Chromium (app zygote) sập ngay khi mở (SIGSEGV strncmp NULL) → trang nào cũng trắng (Firefox vẫn chạy). Máy tải bản vá hỏng thì
# KHÔNG có thư mục đó + nhãn = bản theo máy → Chrome chạy bình thường (đo 10/12 trên 7 máy chủ). Cách sửa (adb thường làm được, không cần
# root): cất nguyên thư mục bản vá → mumu-configs.cbold (giữ lại, admin mumuhp unclean trả được) · nhãn về bản theo máy · ô chặn file tạm
# tải về (thư mục 000 có 1 file bên trong) → MuMu không tải lại. Có tác dụng từ lần khởi động sau → lúc máy vừa bật mà phải cất thì
# khởi động lại thêm 1 lần trước khi giao máy (tối đa 1 lần / 30 phút / máy). Đã thử bd7 (win83) + máy admin (win82): Google tải được.
# MUMU_HP_CLEAN = danh sách bản Android áp dụng (mặc định "12"; "0" = tắt).
MUMU_HP_VERS = [v for v in re.split(r"[ ,;]+", str(CONF.get("MUMU_HP_CLEAN", "12")).strip()) if re.fullmatch(r"\d{1,2}", v) and v != "0"]
_HP_D = "/data/system/etc/mumu-configs"
def mumu_hp_sh(vers):
    """Lệnh shell (adb thường): in HP_SKIP (không phải bản Android cần sửa) / HP_OK (sạch) / HP_CLEAN (vừa cất bản vá) / HP_FAIL."""
    D = _HP_D
    return ('R=$(getprop ro.build.version.release); case " ' + " ".join(vers) + ' " in *" $R "*) ;; *) echo HP_SKIP; exit 0;; esac; '
            f'D={D}; S=$(getprop ro.build.hot_update_system_tag); W=$(getprop persist.sys.hot_update_working_tag); A=$(getprop persist.sys.hot_update_data_tag); '
            'X=; if [ -n "$S" ]; then [ "$W" != "$S" ] && X=1; [ -n "$A" ] && [ "$A" != "$S" ] && X=1; fi; '
            'for f in cr7 shared_libs; do [ -e $D/$f ] && X=1; done; '
            'if [ -n "$X" ]; then mkdir -p /data/local/tmp/cbhp; [ -s /data/local/tmp/cbhp/tag ] || echo "$W $A" > /data/local/tmp/cbhp/tag; '
            'if [ -d $D ]; then O=$D.cbold; [ -e $O ] && O=$D.cbold.$(date +%s); mv $D $O || { echo HP_FAIL mv; exit 0; }; fi; mkdir -p $D; chmod 755 $D; '
            '[ -n "$S" ] && setprop persist.sys.hot_update_working_tag $S && setprop persist.sys.hot_update_data_tag $S; fi; '
            'if [ ! -d $D/file-update.config.tmp ]; then rm -f $D/file-update.config.tmp; mkdir -p $D/file-update.config.tmp && '
            'touch $D/file-update.config.tmp/cb; chmod 000 $D/file-update.config.tmp; fi; '
            # #55 (chủ 10/12 17:41 "xoá cái bản lỗi đi, bản nào chạy được thì mới giữ lại"): máy đã SẠCH (lần kiểm sau lúc cất) → xoá hẳn
            # bản vá lỗi đã cất (.cbold…) + bản nén sao lưu; thư mục con của root (app) adb thường không xoá được thì để đó
            'if [ -n "$X" ]; then echo HP_CLEAN; else if ls -d $D.cbold* >/dev/null 2>&1; then rm -rf $D.cbold* /data/local/tmp/cbhp/mc.tgz 2>/dev/null; '
            'su -c "rm -rf $D.cbold*" >/dev/null 2>&1; fi; echo HP_OK; fi')
_HP_SEEN = {}                                                     # cổng → lúc thấy máy sạch (vòng 5 phút: 30 phút mới kiểm lại 1 lần)
def mumu_hp_keep(name, port, force=False):
    """Kiểm + cất bản vá nóng MuMu (xem trên). Trả mã HP_… ("" khi không chạy / lỗi adb). Không bao giờ ném lỗi."""
    if EMU != "mumu" or not MUMU_HP_VERS or not port: return ""
    if not force and time.time() - _HP_SEEN.get(str(port), 0) < 1800: return "HP_OK"
    try: o = adb("-s", f"127.0.0.1:{port}", "shell", mumu_hp_sh(MUMU_HP_VERS), timeout=60).stdout or ""
    except Exception: return ""
    m = re.findall(r"HP_[A-Z]+", o); t = m[-1] if m else ""
    if t in ("HP_OK", "HP_SKIP"): _HP_SEEN[str(port)] = time.time()
    if t == "HP_CLEAN": print(f"   🩹 {name}: đã cất bản vá nóng MuMu (làm Chrome trắng trang) — có tác dụng từ lần khởi động sau", flush=True)
    elif t == "HP_FAIL": print(f"   ⚠ {name}: chưa cất được bản vá nóng MuMu ({_last(o, 60)})", flush=True)
    return t
def _hp_boot(name, port):
    """Lúc máy vừa bật: phải cất bản vá → khởi động lại thêm 1 lần (Chrome mới hết trắng) rồi chờ lên lại. Trả True nếu Android lên."""
    t = mumu_hp_keep(name, port, force=True)
    if t != "HP_CLEAN": return True
    mk = os.path.join(HOME, "redroid", f"hp_rb_{name}")
    try:
        if time.time() - os.path.getmtime(mk) < 1800: return True     # vừa khởi động lại vì việc này → không lặp
    except OSError: pass
    try: os.makedirs(os.path.dirname(mk), exist_ok=True); open(mk, "w").close()
    except OSError: pass
    print(f"   ↻ {name}: khởi động lại 1 lần để bỏ bản vá nóng MuMu (Chrome hết trắng trang)", flush=True)
    try: adb("-s", f"127.0.0.1:{port}", "reboot", timeout=30)
    except Exception: return True
    time.sleep(8)
    return _wait_android(name, port, why="sau khi bỏ bản vá nóng MuMu")
# 10/12o · 🧬 CLONE TAB LÀM SẬP MÁY trên MuMu Android 12 (#46/#47 "clone tab không chạy"). Ảnh Android 12 của MuMu KHÔNG có
# /system/bin/gatekeeperd → lúc hồ sơ clone (managed profile) mở khoá, LockSettingsService.tieManagedProfileLockIfNecessary gọi
# getGateKeeperService().getSecureUserId() trên null → system_server NullPointerException → Android tự khởi động lại (dropbox
# system_server_crash, đo 10/12 trên máy admin win82: mỗi lần bấm mở bản clone là sập). Hàm đó bỏ qua ngay nếu hồ sơ ĐÃ có file khoá
# ràng buộc (mStorage.hasChildProfileLock = /data/system/users/<id>/gatekeeper.profile.key không rỗng) → ghi sẵn file đó cho mọi hồ sơ
# managed (bằng root qua "mumu-cli sh", nemuinit — adb thường không ghi được /data/system) TRƯỚC khi bật hồ sơ. Máy có gatekeeperd
# (Android 15…) không đụng. File chỉ là dấu, không chứa khoá thật: máy khách không đặt mật khẩu màn khoá nên Android không bao giờ cần
# giải mã nó (lỗi giải mã nếu có chỉ ghi nhật ký). Tắt: GK_FIX=0.
GK_FIX = str(CONF.get("GK_FIX", "1")).strip() != "0"
GK_SH = ("[ -e /system/bin/gatekeeperd ] && { echo GK_HAS; exit 0; }; n=0; t=0; "
         "for f in /data/system/users/[0-9]*.xml; do [ -f $f ] || continue; grep -q -e profile.MANAGED -e CloneTab $f 2>/dev/null || continue; "
         "u=${f##*/}; u=${u%.xml}; [ -d /data/system/users/$u ] || continue; t=$((t+1)); F=/data/system/users/$u/gatekeeper.profile.key; "
         "[ -s $F ] && continue; printf cb > $F && chown system:system $F && chmod 600 $F && n=$((n+1)); done; echo GK_OK $n/$t")
_GK_SEEN = {}                                                    # tên máy → lúc đã kiểm (vòng 5 phút: 6 giờ / lần)
def gk_fix(name, p=None, quiet=False):
    """Ghi dấu khoá hồ sơ clone (xem trên). Trả chữ GK_… ("" khi không phải MuMu / lỗi). Không bao giờ ném lỗi."""
    if EMU != "mumu" or not GK_FIX: return ""
    try:
        p = p or rec(name)
        i = IDX(p) if p else None
        if i is None: return ""
        r = _mumurun(["sh", "-v", i, "-c", GK_SH], 40)
        o = (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return "" if quiet else print(f"   (clone: dấu khoá hồ sơ lỗi {type(e).__name__}: {e})", flush=True) or ""
    m = re.search(r"GK_(OK|HAS)( (\d+)/(\d+))?", o)
    if not m: return ""
    _GK_SEEN[name] = time.time()
    if m.group(1) == "OK" and m.group(3) and int(m.group(3)) > 0:
        print(f"   🧬 {name}: ghi dấu khoá cho {m.group(3)}/{m.group(4)} hồ sơ clone (MuMu A12 thiếu gatekeeper → mở clone không còn sập máy)", flush=True)
    return m.group(0)
CLONE_HOME = CONF.get("CLONE_HOME", "1").strip() != "0"           # 10/12y · 0 = không tự nâng Home cho máy có bản clone
CH_KEEP_F = os.path.join(HOME, "redroid", "clone_home.json")


def clone_home_keep(p):
    """10/12y · #61: máy có bản clone (hồ sơ CloneTab) → CloudBlue Home đúng bản máy chủ (chỉ Home 2 vẽ biểu tượng bản clone; 2.30 ẩn app
       hệ thống có sẵn trong hồ sơ). Máy Home đời cũ / chưa có Home cũng nâng (như cpapi lúc khách bấm clone, 10/12s). 6 giờ / lần / máy."""
    fp, ver = launcher_file()
    if not fp: return None
    try:
        with open(CH_KEEP_F, encoding="utf-8") as h: d = json.load(h)
        if not isinstance(d, dict): d = {}
    except Exception: d = {}
    k = p["name"]; e = d.get(k) if isinstance(d.get(k), dict) else {}
    if e.get("ver") == ver and time.time() - float(e.get("t") or 0) < 21600: return None
    s_ = f"127.0.0.1:{p['port']}"
    n = (adb("-s", s_, "shell", "pm list users 2>/dev/null | grep -c CloneTab", timeout=20).stdout or "").strip()
    r = None
    if n.isdigit() and int(n) > 0:
        mark, have, cur = _lch_state(s_)
        if mark != ver or not have:
            old = (lch_gen(_lch_dev_ver(s_)) < 2) if (mark and have) else True
            r = set_launcher(k, p["port"], force=old, quiet=True, upgrade=True)
            print(f"   CloudBlue Home cho máy có bản clone {k}: " + ("đã nâng" if r else "không đổi" if r is False else "chưa được"), flush=True)
    d[k] = {"ver": ver, "t": time.time()}
    try:
        with open(CH_KEEP_F + ".new", "w", encoding="utf-8") as h: json.dump(d, h)
        os.replace(CH_KEEP_F + ".new", CH_KEEP_F)
    except OSError: pass
    return r


MLK_TOOL_OLD = 300          # 10/12t · lệnh MuMuManager / memuc chạy quá 5 phút = treo (lệnh thường vài giây, bật máy ≤ 2 phút)
MLK_HOLD_OLD = 900          # lệnh phonectl giữ khoá memuc quá 15 phút (không phải tạo / nhân bản máy) = treo
MLK_LONG_OLD = 1800         # lệnh tạo / nhân bản máy quá 30 phút = treo (như sua-tat-ca HUNG_S)
MLK_SAFE_RX = r"(?i)phonectl\.py\S*\s+(?:mumulock)\b"          # không tự tắt chính mình


def _mlk_procs():
    """[(pid, giây đã chạy, tên ảnh, dòng lệnh rút gọn)] các tiến trình python phonectl + MuMuManager / memuc / MuMuNxMain."""
    if not _WIN: return []
    ps_ = ("Get-CimInstance Win32_Process | Where-Object { ($_.Name -like 'python*' -and $_.CommandLine -match 'phonectl') -or "
           "$_.Name -in 'MuMuManager.exe','memuc.exe','MuMuNxMain.exe','ldconsole.exe' } | ForEach-Object { '{0}|{1}|{2}|{3}' -f $_.ProcessId, "
           "[int]((Get-Date) - $_.CreationDate).TotalSeconds, $_.Name, (($_.CommandLine -replace '\\s+', ' ') -replace '\\|', '/') }")
    r = run(["powershell", "-NoProfile", "-Command", ps_], 60)
    res = []
    for ln in (r.stdout or "").splitlines():
        q = ln.strip().split("|", 3)
        if len(q) == 4 and q[0].isdigit() and q[1].lstrip("-").isdigit() and int(q[0]) != os.getpid():
            cl = re.sub(r"^.*?(phonectl\.py)", r"\1", q[3]) if "phonectl" in q[3] else q[3][-90:]
            res.append((int(q[0]), int(q[1]), q[2], cl[:160]))
    return res


def _mlk_file(name):
    p = os.path.join(HOME, "redroid", name)
    try: return open(p).read().strip(), int(time.time() - os.path.getmtime(p))
    except OSError: return None, None


def mlk_plan(procs, lock_pid, long_pid):
    """Hàm thuần · 10/12t: tiến trình nào được tắt khi MuMu treo → [(pid, lý do)]. KHÔNG bao giờ tắt máy ảo của khách
       (MuMuVMMHeadless / MuMuNxDevice không nằm trong danh sách), chỉ: lệnh MuMuManager/memuc treo · lệnh phonectl giữ khoá quá lâu."""
    kill = []
    for pid, age, img, cl in procs:
        low = img.lower()
        if low in ("mumumanager.exe", "memuc.exe", "ldconsole.exe") and age >= MLK_TOOL_OLD:
            kill.append((pid, f"lệnh {img} treo {age // 60} phút"))
        elif low.startswith("python") and not re.search(MLK_SAFE_RX, cl):
            is_long = bool(re.search(r"\s(?:create|template|mktpl|pool|move\w*|resize|renew|bootall|rebootserver|shutdownserver|cleanup|nhanlai|dondep)\b", cl))
            if str(pid) == str(lock_pid) and not is_long and age >= MLK_HOLD_OLD:
                kill.append((pid, f"giữ khoá MuMu {age // 60} phút"))
            elif str(pid) in (str(lock_pid), str(long_pid)) and is_long and age >= MLK_LONG_OLD:
                kill.append((pid, f"tạo / nhân bản máy treo {age // 60} phút"))
    return kill


def cmd_mumulock(a):
    """10/12t · CHỈ ADMIN (qua web): xem ai giữ khoá MuMu (memuc) + lệnh MuMu treo · --fix: tắt lệnh treo, gỡ khoá, mở lại MuMuNxMain.
       Máy khách đang chạy (MuMuVMMHeadless / MuMuNxDevice) KHÔNG bị tắt. win5 10/12: khoá kẹt cả buổi → mọi lệnh khởi động lại máy báo _mumu_locked."""
    lp, la = _mlk_file("memuc.lock"); gp, ga = _mlk_file("memuc_long.flag")
    pr = _mlk_procs()
    print(f"KHOÁ memuc: pid={lp} · {la}s · {'còn sống' if lp and lp.isdigit() and _pid_alive(lp) else 'không'}")
    print(f"CỜ tạo máy: pid={gp} · {ga}s · {'còn sống' if gp and gp.isdigit() and _pid_alive(gp) else 'không'}")
    for pid, age, img, cl in sorted(pr, key=lambda x: -x[1]):
        print(f"  {pid:>6} {age:>6}s {img:<16} {cl}")
    if getattr(a, "killvm", ""):                           # 10/12v · máy kẹt « đang bật » làm MuMu treo → tắt ĐÚNG tiến trình máy ảo đó (không cần khoá / MuMu)
        nm = a.killvm.strip()
        p = next((x for x in load()["phones"] if x.get("name") == nm), None) if re.fullmatch(r"cp_[0-9a-f]{6,16}", nm) else None
        if not p or not str(p.get("idx", "")).strip().isdigit(): print(f"MUMULOCK_KILLVM 0 · không thấy máy {nm} (hoặc chưa có số máy)"); return
        hit = _mumu_vm_cmd_pids(int(p["idx"]))
        for pid, im in hit:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, creationflags=NOWIN)
            print(f"  ✗ đã tắt {im} #{pid} (máy {nm} · số {p['idx']})")
        print(f"MUMULOCK_KILLVM {len(hit)}"); return
    if not a.fix: return
    plan = mlk_plan(pr, lp, gp)
    for pid, why in plan:
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, creationflags=NOWIN)
        print(f"  ✗ đã tắt {pid}: {why}")
    for nm, pid in (("memuc.lock", lp), ("memuc_long.flag", gp)):
        if pid and (not pid.isdigit() or not _pid_alive(pid) or any(str(k) == pid for k, _ in plan)):
            try: os.remove(os.path.join(HOME, "redroid", nm)); print(f"  ✓ gỡ {nm}")
            except OSError: pass
    if EMU == "mumu":
        try: os.remove(MUMU_MAIN_F)                        # cho mở lại ngay (không chờ 3 phút)
        except OSError: pass
        print("  mở lại MuMuNxMain: " + ("được" if _mumu_main_fix("admin gỡ treo") else "không (xem dòng trên)"))
        r = _mumurun(["info", "-v", "all"], 60)
        print("  MuMu trả lời: " + ("CÓ" if (r is not None and (r.stdout or "").strip().startswith("{")) else "CHƯA — " + ((r.stdout or r.stderr or "") if r is not None else "")[-160:]))
    print(f"MUMULOCK_KQ tat={len(plan)}")


def cmd_gkfix(a):
    """phonectl gkfix TÊN [TÊN…] | --all — ghi dấu khoá hồ sơ clone cho máy MuMu Android 12 (đang chạy)."""
    want = set(a.names or []); v = vms(); n = 0
    for p in load()["phones"]:
        if not (a.all or p["name"] in want) or p.get("kind") in ("gpu", "real"): continue
        if not is_running(p["name"], p, v): continue
        print(f"{p['name']}: {gk_fix(p['name'], p) or 'bỏ qua'}", flush=True); n += 1
        if getattr(a, "show", False) and EMU == "mumu":
            try:
                r = _mumurun(["sh", "-v", IDX(p), "-c", "id; ls -la /system/bin/gatekeeperd; ls -la /data/system/users/; "
                              "ls -la /data/system/users/*/gatekeeper.profile.key"], 40)
                print(f"   MUMU_CLI={MUMU_CLI} rc={r.returncode} " + chr(10) + ((r.stdout or "") + (r.stderr or ""))[-1500:], flush=True)
            except Exception as e: print(f"   show lỗi {type(e).__name__}: {e}", flush=True)
    print(f"gkfix: {n} máy", flush=True)
def wait_boot(name, port, apps=True):
    ok = _wait_android(name, port, why="lúc máy vừa bật")   # 16/11k2: canh + sửa sổ khoá ngay trong lúc chờ (giữ suất khởi động)
    _boot_done(name)                                     # Android lên (hoặc quá giờ) → trả suất khởi động cho máy khác
    if ok and gfx_boot_fix(name, port) is None: ok = False      # 03/12a: màn vừa bật đã vẽ hỏng → tự bật lại TRƯỚC khi tối ưu / giao máy
    if ok and EMU == "mumu" and GK_FIX: gk_fix(name, quiet=True)  # 10/12o: hồ sơ clone có dấu khoá TRƯỚC khi tune bật hồ sơ (A12 thiếu gatekeeper → sập)
    if ok and EMU == "mumu" and MUMU_HP_VERS:                    # 10/12m: bản vá nóng MuMu làm Chrome trắng trang → cất + bật lại 1 lần
        try: ok = _hp_boot(name, port)
        except Exception as e: print(f"   (bản vá MuMu lỗi: {type(e).__name__}: {e})", flush=True)
    if ok:
        try: set_wallpaper(name, port)
        except Exception as e: print("   (ảnh nền lỗi:", e, ")")
        if launcher_on(name):                                  # 03/12b: 🏠 màn hình chính CloudBlue + 🔒 tách ổ chung (công tắc trên web / LAUNCHER=1)
            try:
                launcher_sync(); android_ready(port, 60); set_launcher(name, port, quiet=True)
            except Exception as e: print(f"   (CloudBlue Home lỗi: {type(e).__name__}: {e})", flush=True)
            try: share_lock(name, port, quiet=True)
            except Exception as e: print(f"   (tách ổ chung lỗi: {type(e).__name__}: {e})", flush=True)
        sp0 = _ss_pid(port) if EMU != "ld" else ""
        try: hide_window(name)
        except Exception: pass
        tune(name, port); grant_perms(name, port, ao=False)
        _root_keep({"name": name}, port)
        _proxy_keep({"name": name}, port)                # 22/11: máy có 🌐 proxy riêng → bật lại (iptables + tiến trình mất khi máy tắt)
        if EMU == "mumu" and DISK_FIX: _disk_hook(name, port)     # 19/11: máy MỚI / máy vừa mua thêm bộ nhớ (có dấu disk_new) → nới tới cỡ đích
        if sp0:                                          # 16/11k: giao diện sập giữa lúc tối ưu (PID đổi) → kiểm sổ khoá lần nữa, chờ lên lại
            sp1 = _ss_pid(port)
            if sp1 != sp0:
                print(f"   ⚠ {name}: giao diện Android vừa sập / khởi động lại giữa chừng → kiểm lại trước khi giao", flush=True)
                if not keystore_heal(name, port, why="giao diện sập"): _fw_wait(port, sp0, 120)
                android_ready(port, 60)
        if apps: preinstall(name, port)
    if ok and EMU == "mumu" and CAO_ON:                  # 01/01r6 · #158: máy vừa khởi động xong → tắt thật ADB ngay nếu cấu hình yêu cầu
        try:
            ao_o = adb("-s", f"127.0.0.1:{port}", "shell", CAO_ASK_SH, timeout=20).stdout or ""
            cao_tick(name, port, ao_o, boot=True)
        except Exception: pass
    return ok

# ---------- cài app sẵn: mọi file .apk trong <BLUE>\apk-cai-san ----------
def preinstall(name, port, force=False):
    d = os.path.join(HOME, "apk-cai-san")
    if not os.path.isdir(d): return
    have = adb("-s", f"127.0.0.1:{port}", "shell", "pm list packages -3", timeout=60).stdout or ""
    for f in sorted(os.listdir(d)):
        if not f.lower().endswith(".apk"): continue
        mark = os.path.join(HOME, "redroid", f"pre_{name}_{f}.ok")
        if os.path.exists(mark) and not force: continue
        r = adb("-s", f"127.0.0.1:{port}", "install", "-r", "-g", os.path.join(d, f), timeout=900)
        print(("+ " if "Success" in (r.stdout or "") else "! ") + f"{name}: {f}")
        if "Success" in (r.stdout or ""): open(mark, "w").close()

# ---------- lệnh ----------
def cmd_create(a):
    st = load()
    if rec(a.name, st): print("LỖI: đã có máy tên này."); sys.exit(1)
    if not SAFE.match(a.name): print("LỖI: tên máy chỉ gồm chữ, số, _ . -"); sys.exit(1)
    if not re.match(r"^\d+x\d+$", a.res): print("LỖI: --res phải dạng 720x1280."); sys.exit(1)
    if not MEMU: print("LỖI: không thấy MEmu (memuc.exe)."); sys.exit(4)
    tot, av = mem(); zz = _sleep_ram(st); av -= zz                # máy đang NGỦ sẽ bật lại khi khách mở → RAM của chúng không bán cho máy mới
    need = min(float(a.ram), MAX_RAM)                     # MEmu chạy tối đa 16GB/máy → chỉ cần đủ RAM cho phần thật sự cấp
    if av - (need + 1) < RESERVE:
        print(f"HẾT HÀNG: RAM Windows còn {av:.1f}GB" + (f" (đã chừa {zz:.1f}GB cho máy đang ngủ)" if zz else "")
              + f", máy {need:g}GB cần thêm {need + 1:g}GB và chừa {RESERVE:g}GB."); sys.exit(2)
    nostart = bool(getattr(a, "nostart", False)); mvj = str(getattr(a, "movejob", "") or "")   # 27/11n: máy TRỐNG nhận dữ liệu chuyển tới (không bật)
    if mvj and not _JOB_RX.match(mvj): print("LỖI: --movejob không hợp lệ."); sys.exit(1)
    if nostart and EMU not in ("mumu", "ld"): print(f"LỖI: {EMU_NAME} chưa nhận máy chuyển từ máy chủ khác được."); sys.exit(4)
    ngb = float(getattr(a, "needgb", 0) or 0)
    if nostart and ngb > 0:                                          # 27/11n: ổ chứa máy ảo phải đủ chỗ cho ổ dữ liệu sắp chép tới (+ chừa 10 GB)
        try:
            root = os.path.join(MUMU, "vms") if EMU == "mumu" and MUMU else os.path.join(LD, "vms") if EMU == "ld" and LD else HOME
            fr = shutil.disk_usage(root if os.path.isdir(root) else HOME).free / 2**30
            if fr < ngb * 1.2 + 10:
                print(f"HẾT CHỖ Ổ CỨNG: ổ chứa máy ảo còn {fr:.0f} GB, máy chuyển tới cần ~{ngb * 1.2 + 10:.0f} GB."); sys.exit(2)
        except OSError: pass
    try: open(os.path.join(HOME, "redroid", f"creating_{os.getpid()}.flag"), "w").write(a.name)   # báo "đang tạo máy khách" → dựng máy sẵn nhường đường
    except OSError: pass
    ver = norm_android(a.android)
    sp = take_spare(a.name) if ver == DEF_ANDROID and not nostart else None    # máy dựng sẵn là bản Android mặc định của máy chủ (máy nhận chuyển: luôn nhân bản mới)
    if sp is not None:
        idx = sp
        print(f"[1/4] ⚡ Dùng máy dựng sẵn (MEmu #{idx}) → đổi tên, RAM, CPU…", flush=True)
        with _Lock("memu", wait=1500):
            dpi = a.dpi or auto_dpi(a.res)
            configure(idx, a.ram, a.cpu, a.res, dpi)
            memuc("setconfigex", "-i", idx, "fps", clamp_fps(a.fps), timeout=60)
            apply_template(idx)
    else:
        print(f"[1/4] Tạo máy Android {ver} trên {EMU_NAME}…", flush=True)
        with _Lock("memu", wait=1500):
            for oi, ox in sorted(vms().items(), reverse=True):   # máy trùng tên còn sót trong MEmu (lần tạo trước bị ngắt) → xoá trước
                if ox["name"] == a.name:
                    print(f"   (xoá máy sót cùng tên #{oi})", flush=True); memuc("stop", "-i", oi, timeout=60); memuc("remove", "-i", oi, timeout=180)
            r, idx = create_vm(ver, a.name)
            if idx is None:
                print("LỖI tạo máy:", ((r.stdout or "") + (r.stderr or "")).strip()[-300:])
                print("LÝ DO:", _fail_reason(r), flush=True); sys.exit(4)
            print(f"[2/4] Đã tạo máy #{idx} → đặt tên, RAM, CPU, root…", flush=True)
            for _t in range(4):                                          # đổi tên PHẢI thành công — máy tìm theo TÊN (không thì thành "MEmuNN" mồ côi)
                memuc("rename", "-i", idx, a.name, timeout=60)
                if (vms().get(idx) or {}).get("name") == a.name: break
                time.sleep(3)
            else:
                print(f"LỖI: MEmu không đổi tên được máy #{idx} → xoá máy dở", flush=True)
                memuc("remove", "-i", idx, timeout=180); sys.exit(4)
            dpi = a.dpi or auto_dpi(a.res)
            configure(idx, a.ram, a.cpu, a.res, dpi)
            memuc("setconfigex", "-i", idx, "fps", clamp_fps(a.fps), timeout=60)
            apply_template(idx)
    port = port_of(idx); exp = now() + datetime.timedelta(days=a.days)
    if getattr(a, "until", ""):                     # đổi Android: máy mới giữ ĐÚNG hạn của máy cũ (không làm tròn lên cả ngày)
        try:
            u = parse_dt(a.until)
            if now() < u <= now() + datetime.timedelta(days=a.days + 1): exp = u
        except Exception: pass
    row = {"name": a.name, "idx": idx, "port": port, "ram": a.ram, "cpu": a.cpu, "res": a.res, "fps": clamp_fps(a.fps), "dpi": dpi,
           "android": ver, "kind": EMU, "created": fmt(now()), "expires": exp.isoformat()}
    if EMU == "mumu" and DISK_FIX and not nostart:                  # 19/11: máy MỚI → lần đầu lên tự nới bộ nhớ (máy cũ không có dấu)
        dg = _int0(getattr(a, "disk", 0))
        row["disk_new"] = min(dg, DISK_MAX) if dg >= 4 else disk_tier(a.ram)     # web truyền cỡ đã tính (bậc RAM + phần khách mua) · không có → bậc RAM
    if nostart: row.update(hold=True, move_in=mvj or "1")           # 27/11n: để TẮT, chờ ổ dữ liệu từ máy chủ cũ (moveset) — không gì tự bật
    st = load(); st["phones"].append(row); save(st)
    if nostart:
        print("MOVEIN " + json.dumps({"idx": idx, "port": port, "dir": _vm_dir(idx) if EMU == "mumu" else None, "emu": EMU, "android": ver}), flush=True)
        return
    print(f"[3/4] Bật máy…", flush=True)
    _boot_take(a.name, True)
    s = memu_start(idx)
    if _start_failed(s): _boot_done(a.name)
    if not a.nowait: print(f"[4/4] Chờ Android khởi động (tối đa {BOOT_WAIT // 60} phút)…", flush=True)
    if s.returncode not in (0, None) and "SUCCESS" not in (s.stdout or "").upper():
        print("CẢNH BÁO bật máy:", (s.stdout or s.stderr or "").strip()[-200:])
    ok = True if a.nowait else wait_boot(a.name, port)
    print(f"✅ Đã tạo máy '{a.name}' (#{idx})  | cổng {port} | RAM {a.ram:g}GB CPU {a.cpu:g} | hết hạn {fmt(exp)}")
    print("   Android đã khởi động xong, sẵn sàng điều khiển." if ok else "   CẢNH BÁO: máy chưa kết nối được trình điều khiển, sẽ tự thử lại.")

def _need(name):
    st = load(); p = rec(name, st)
    if not p: print("Không có máy tên này."); sys.exit(1)
    if IDX(p) is None: print(f"LỖI: không thấy máy '{name}' trong MEmu (đã bị xoá tay?)."); sys.exit(4)
    st = load(); return st, rec(name, st)      # đọc lại 1 lần (IDX có thể vừa ghi cổng mới) — p PHẢI nằm trong st: sửa p rồi save(st) mới ghi được
                                               # (bản cũ trả load(), rec(name) = 2 lần đọc khác nhau → gia hạn / đổi độ phân giải không bao giờ được ghi)

def _kill_named(nm):
    """Tắt + xoá ĐÚNG máy tên nm trong giả lập: đọc lại số máy trước MỖI lệnh, không bao giờ đụng máy khác tên.
       True = chắc chắn đã mất · False = chưa xoá được / không đọc được danh sách máy (KHÔNG kết luận bừa là đã xoá)."""
    def at():
        v = vms_sure()
        if not v: return False, None, None
        k = next((k for k, x in v.items() if x["name"] == nm), None)
        return True, k, (v[k] if k is not None else None)
    for _t in range(3):
        seen, k, x = at()
        if not seen: time.sleep(3); continue
        if k is None: _vmdata_rm_if_gone(nm); return True
        if x["running"]:
            memuc("stop", "-i", k, timeout=120)
            for _w in range(20):
                seen, k, x = at()
                if seen and (k is None or not x["running"]): break
                time.sleep(3)
        seen, k, x = at()
        if not seen: time.sleep(3); continue
        if k is None: _vmdata_rm_if_gone(nm); return True
        r = memuc("remove", "-i", k, timeout=180)
        seen, k2, _x = at()
        if seen and k2 is None: _vmdata_rm_if_gone(nm); return True
        print(f"   (chưa xoá được {nm}, thử lại: {((r.stdout or '') + (r.stderr or '')).strip()[-120:]})", flush=True); time.sleep(5)
    seen, k, x = at()                                          # 10/12e: lệnh xoá của giả lập không ăn 3 lần (máy hỏng / "tab lỗi") → xoá sâu
    if seen and k is None: _vmdata_rm_if_gone(nm); return True
    if seen and x is not None and not x["running"]:
        try: return _deep_rm(k, nm)
        except Exception as e: print(f"   (xoá sâu {nm} lỗi: {type(e).__name__}: {e})", flush=True)
    return False

def _kill_locked(nm):
    """_kill_named trong khoá giả lập. Giả lập bận quá lâu (đang tạo máy khác) → False (chưa xoá, lần sau thử lại) — không văng lỗi."""
    try:
        with _Lock("memu", wait=300): return _kill_named(nm)
    except RuntimeError:
        print(f"   ({EMU_NAME} đang bận quá lâu — chưa xoá {nm}, thử lại sau)", flush=True); return False

def cmd_delete(a):
    """delete TÊN — xoá máy + toàn bộ dữ liệu. Chỉ bỏ khỏi danh sách khi giả lập CHẮC CHẮN không còn máy đó.
       Xoá chưa được → GIỮ trong danh sách, thoát mã 5 (cloudphoned giữ "đang huỷ" và thử lại, máy khách không bị hiểu là đã xoá).
       Máy cp_… không còn trong danh sách nhưng vẫn nằm trong giả lập (lần xoá trước lỗi) → xoá đúng máy tên đó."""
    st = load(); p = rec(a.name, st)
    v = vms_sure()
    if not v: print(f"LỖI: không đọc được danh sách máy của {EMU_NAME} — thử lại sau."); sys.exit(4)
    if not p:
        if str(a.name).startswith("cp_") and any(x["name"] == a.name for x in v.values()):
            gone = _kill_locked(a.name)
            if gone: _forget_files(a.name); print(f"🗑️  Đã xoá máy thừa '{a.name}' (không còn trong danh sách) và toàn bộ dữ liệu."); return
            print(f"⚠ Chưa xoá được '{a.name}' trong {EMU_NAME} — sẽ thử lại sau."); sys.exit(5)
        print("Không có máy tên này."); sys.exit(1)
    i = IDX(p, v)
    if i is None:                          # máy đã không còn trong giả lập → chỉ xoá khỏi danh sách
        st = load(); drop_phone(st, a.name); save(st)
        _vmdata_rm_if_gone(a.name); _forget_files(a.name)
        print(f"🗑️  '{a.name}' không còn trong {EMU_NAME} — đã bỏ khỏi danh sách."); return
    adb("disconnect", serial(p), timeout=15)
    gone = _kill_locked(a.name)
    if not gone:                                     # không xoá được → GIỮ trong danh sách (vẫn tính RAM, lần sau thử lại), KHÔNG thử số máy khác
        print(f"⚠ Chưa xoá được '{a.name}' trong {EMU_NAME} — máy vẫn giữ trong danh sách, sẽ thử lại sau."); sys.exit(5)
    st = load(); drop_phone(st, a.name); save(st)
    _forget_files(a.name)
    print(f"🗑️  Đã xoá máy '{a.name}' và toàn bộ dữ liệu.")

def _sb_get(path, timeout=25):
    """Đọc Supabase (khoá máy chủ trong cloudphone.conf) → list/dict. Lỗi → ném lỗi (KHÔNG coi là "không có")."""
    import urllib.request
    url = CONF["SUPABASE_URL"].rstrip("/") + "/rest/v1/" + path; k = CONF["SUPABASE_SERVICE_KEY"]
    req = urllib.request.Request(url, headers={"apikey": k, "Authorization": "Bearer " + k, "Accept": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8") or "[]")

def _web_rows(names):
    """{tên máy: dòng web} (ưu tiên dòng còn sống khi trùng tên). Đọc lỗi → None (KHÔNG kết luận gì, không xoá gì)."""
    import urllib.parse
    out = {}
    try:
        for i in range(0, len(names), 40):
            part = names[i:i + 40]
            for r in _sb_get("cloud_phones?select=id,container,status,node,ram,cpu,res,fps,android,expires_at&container=in.("
                             + ",".join(urllib.parse.quote(n) for n in part) + ")") or []:
                c = r.get("container")
                if c and (c not in out or out[c].get("status") in ("cancelled", "error")): out[c] = r
    except Exception:
        return None
    return out
ADOPT_ST = ("active", "expired")
def _adopt(v=None, quiet=False):
    """14/11: máy cp_… CÓ trong giả lập mà KHÔNG có trong danh sách (phones.json mất dòng) trong khi web ghi máy đó đang thuê ở
       máy chủ này → NHẬN LẠI vào danh sách (giữ nguyên máy + dữ liệu khách; đang tắt thì bảng / cloudphoned tự bật lại).
       Trả [tên đã nhận lại]."""
    v = v if v is not None else vms_sure()
    if not v: return []
    st = load(); mine = {p["name"] for p in st["phones"]}
    strays = {x["name"]: i for i, x in v.items() if str(x["name"]).startswith("cp_") and x["name"] not in mine}
    if not strays: return []
    web = _web_rows(sorted(strays))
    if web is None:
        if not quiet: print("   (không đọc được web — chưa nhận lại máy nào)", flush=True)
        return []
    me = CONF.get("NODE_ID", ""); got = []
    for nm, i in sorted(strays.items()):
        r = web.get(nm)
        if not r or r.get("status") not in ADOPT_ST or (r.get("node") or me) != me: continue
        res = r.get("res") or "720x1280"
        if not re.match(r"^\d+x\d+$", str(res)): res = "720x1280"
        row = {"name": nm, "idx": i, "port": port_of(i), "ram": float(r.get("ram") or 2), "cpu": float(r.get("cpu") or 2), "res": res,
               "fps": clamp_fps(r.get("fps") or 30), "dpi": auto_dpi(res), "android": norm_android(r.get("android") or DEF_ANDROID),
               "kind": EMU, "created": fmt(now()), "expires": r.get("expires_at") or (now() + datetime.timedelta(days=1)).isoformat(),
               "adopted": int(time.time())}
        st = load()
        if rec(nm, st): continue
        st["phones"].append(row); save(st); got.append(nm)
        print(f"NHAN_LAI {nm} (#{i}, cổng {row['port']}): giả lập còn máy, web đang thuê ở máy chủ này → đã nhận lại vào danh sách (giữ dữ liệu)", flush=True)
    return got
_DEF_VM = re.compile(r"^(Android Device|MuMu安卓设备|MuMu Android Device)(-\d+)?$", re.I)     # tên MuMu tự đặt cho máy mới
def _node_rows():
    """Máy web ghi đang thuê ở máy chủ này (có cổng). Đọc lỗi → None."""
    import urllib.parse
    me = CONF.get("NODE_ID", "")
    if not me: return None
    try:
        return _sb_get("cloud_phones?select=container,port,status,node,ram,cpu,res,fps,android,expires_at&node=eq."
                       + urllib.parse.quote(me) + "&status=in.(" + ",".join(ADOPT_ST) + ")") or []
    except Exception: return None
def _rename_back(v=None):
    """17/11e3 — MÁY BỊ MẤT TÊN trong giả lập (17/11 máy chủ 156: MuMu chạy lẫn quyền → lệnh đổi tên lúc tạo máy không được lưu,
       máy khách cp_147fd67c52 thành "Android Device-13" → tìm theo tên không thấy, khách mở mãi không được, lệnh A báo "máy lạ").
       Máy khách (danh sách, hoặc web ghi đang thuê ở máy chủ này) mà giả lập KHÔNG có máy đúng tên, trong khi ĐÚNG ô của máy đó (cổng
       adb = cổng của máy) là máy mang tên mặc định của MuMu, đang TẮT, không thuộc máy khách nào khác → đặt lại đúng tên (giữ dữ liệu)
       rồi ghi lại cấu hình (RAM / CPU / độ phân giải / FPS). Không xoá, không tạo máy nào. Trả [(tên, số máy)]."""
    if EMU != "mumu": return []
    v = v if v is not None else vms_sure()
    if not v: return []
    names = {x["name"] for x in v.values()}
    st = load(); want = {}
    for p in st["phones"]:
        nm = str(p.get("name", ""))
        if nm.startswith("cp_") and nm not in names and str(p.get("port", "")).isdigit(): want[nm] = dict(p)
    for r in _node_rows() or []:
        nm = str(r.get("container") or "")
        if nm.startswith("cp_") and nm not in names and nm not in want and str(r.get("port") or "").isdigit():
            want[nm] = {"name": nm, "port": int(r["port"]), "ram": r.get("ram"), "cpu": r.get("cpu"), "res": r.get("res"), "fps": r.get("fps")}
    if not want: return []
    held = {int(p["idx"]) for p in st["phones"] if str(p.get("idx", "")).isdigit() and p.get("name") in names}    # ô của máy khách đang có tên
    byport = {}
    for i in v:
        try: byport.setdefault(int(port_of(i)), i)
        except Exception: pass
    done = []
    for nm, p in sorted(want.items()):
        port = int(p["port"]); i = byport.get(port)
        if i is None or i == 0 or i in held: continue
        x = v.get(i) or {}
        if not _DEF_VM.match(str(x.get("name", ""))) or x.get("running"): continue
        if sum(1 for q in want.values() if int(q["port"]) == port) > 1:
            print(f"   ⚠ {nm}: ô #{i} đúng cổng {port} nhưng có 2 máy khách cùng cổng này — không đoán, báo Claude", flush=True); continue
        old = x.get("name")
        for _t in range(3):
            memuc("rename", "-i", i, nm, timeout=60)
            if (vms().get(i) or {}).get("name") == nm: break
            time.sleep(3)
        else:
            print(f"   ⚠ {nm}: ô #{i} ('{old}') đúng cổng {port} nhưng chưa đặt lại tên được — chạy lại lệnh A sau ít phút", flush=True); continue
        try:
            res = str(p.get("res") or "720x1280"); res = res if re.match(r"^\d+x\d+$", res) else "720x1280"
            configure(i, float(p.get("ram") or 2), float(p.get("cpu") or 2), res, p.get("dpi") or auto_dpi(res))
            memuc("setconfigex", "-i", i, "fps", clamp_fps(p.get("fps") or 30), timeout=60)
        except Exception as e: print(f"   (ghi lại cấu hình {nm} lỗi: {repr(e)[:120]})", flush=True)
        st2 = load(); q = rec(nm, st2)
        if q and (q.get("idx") != i or q.get("port") != port): q["idx"], q["port"] = i, port; save(st2)
        done.append((nm, i))
        print(f"NHAN_LAI {nm} (#{i}, cổng {port}): máy bị MẤT TÊN trong giả lập ('{old}') → đã đặt lại tên + ghi lại cấu hình (giữ dữ liệu)", flush=True)
    return done
def cmd_nhanlai(a):
    rb = []
    try: rb = _rename_back()
    except Exception as e: print(f"   (đặt lại tên máy lỗi: {repr(e)[:160]})", flush=True)
    got = _adopt()
    print(f"NHANLAI {json.dumps({'adopted': got, 'renamed': [n for n, _ in rb]}, ensure_ascii=False)}")

LIVE_WEB = ("pending", "creating", "active", "expired", "cancelling")      # web: máy còn "sống" (đang tạo / đang thuê / chờ gia hạn / đang huỷ)
LOST_MIN_AGE = 600                                                          # khách huỷ chưa quá ngần này giây → chưa dọn máy mất tên (chờ mọi việc lắng)
def _vm_dir(i):
    """Thư mục máy ảo MuMu số i (…\\vms\\<tên>-<i>) — đúng 1 thư mục khớp mới trả, không thì None."""
    if EMU != "mumu" or not MUMU: return None
    root = os.path.join(MUMU, "vms")
    try: hit = [d for d in os.listdir(root) if re.search(r"-%d$" % int(i), d) and os.path.isdir(os.path.join(root, d))]
    except OSError: return None
    return os.path.join(root, hit[0]) if len(hit) == 1 else None
def _vm_born(i):
    """Lúc thư mục máy ảo số i được tạo (= lúc máy ảo được tạo / nhân bản) → datetime, không biết → None."""
    d = _vm_dir(i)
    try: return datetime.datetime.fromtimestamp(os.path.getctime(d)).astimezone() if d else None
    except OSError: return None
def _lost_scan(v, st, force=False):
    """17/11f — máy MẤT TÊN còn sót: máy MuMu mang tên mặc định ("Android Device-N"), không phải máy gốc #0. Hỏi web theo CỔNG của ô đó
       (cổng adb = 16384 + 32 × số máy; máy khách nào từng nằm ở ô đó đều có dòng trên web):
         · còn dòng đang thuê / đang tạo / đang huỷ, hoặc máy chủ còn ghi máy khách ở cổng đó → máy mất tên của khách ĐANG THUÊ: giữ (chạy
           `phonectl nhanlai` để đặt lại tên) — KHÔNG BAO GIỜ xoá;
         · mọi dòng đều "đã huỷ", lần huỷ gần nhất quá 10 phút, máy đang TẮT và thư mục máy ảo được tạo TRƯỚC lúc khách huỷ (đúng là máy
           của khách đó, không phải máy admin mới tạo tay ở cùng ô) → máy sót của khách đã huỷ: dondep --xoa xoá được;
         · không có dòng nào / không kiểm được ngày tạo → không rõ: chỉ báo, không tự xoá.
       Trả ([(số máy, tên, cổng, tên máy khách đã huỷ)], số máy của khách đang thuê, số máy không rõ). Đọc web lỗi → ném lỗi (nơi gọi không xoá gì)."""
    import urllib.parse
    if EMU != "mumu": return [], 0, 0
    cand = [(i, x) for i, x in sorted(v.items()) if i != 0 and _DEF_VM.match(str(x["name"]))]
    if not cand: return [], 0, 0
    me = CONF.get("NODE_ID", "")
    if not me: return [], 0, len(cand)
    ports = {}
    for i, x in cand:
        try: ports[int(port_of(i))] = i
        except Exception: pass
    try:
        rows = _sb_get("cloud_phones?select=container,port,status,node,updated_at&node=eq." + urllib.parse.quote(me)
                       + "&port=in.(" + ",".join(str(p_) for p_ in sorted(ports)) + ")") or []
    except Exception as e:
        print(f"   (không đọc được web để kiểm máy mất tên: {str(e)[:120]} — không xoá máy mất tên nào)", flush=True); return [], 0, len(cand)
    by = {}
    for r in rows:
        try: by.setdefault(int(r.get("port")), []).append(r)
        except (TypeError, ValueError): pass
    mine = {}
    for p in st["phones"]:
        try: mine[int(p.get("port"))] = p["name"]
        except (TypeError, ValueError, KeyError): pass
    idxs = {str(p.get("idx")) for p in st["phones"]}
    lost = []; keep = unk = 0
    for i, x in cand:
        nm = str(x["name"])
        try: port = int(port_of(i))
        except Exception: unk += 1; continue
        rr = by.get(port, [])
        live = [r for r in rr if r.get("status") != "cancelled"]          # chỉ "đã huỷ" mới tính là hết dùng (LIVE_WEB + mọi trạng thái lạ đều giữ)
        if live or port in mine or str(i) in idxs:
            keep += 1
            print(f"· {nm:<18} #{i} cổng {port} · máy MẤT TÊN của khách đang thuê ({(live[0].get('container') if live else mine.get(port)) or '?'})"
                  " — giữ nguyên; đặt lại tên:  python phonectl.py nhanlai", flush=True); continue
        if not rr:
            born = _vm_born(i)
            if force and not x["running"] and born is not None and (now() - born).total_seconds() >= LOST_ORPHAN_H * 3600:   # 28/11f --mocoi
                lost.append((i, nm, port, "không rõ của ai"))
                print(f"✗ {nm:<18} #{i} cổng {port} · tắt · máy MẤT TÊN không có trên web, tạo {fmt(born)} (≥ {LOST_ORPHAN_H:g} giờ) — máy mồ côi, xoá", flush=True); continue
            unk += 1; print(f"· {nm:<18} #{i} cổng {port} · {'đang chạy' if x['running'] else 'tắt'} · KHÔNG CÓ TRÊN WEB (máy tạo tay / tạo dở) — không tự xoá", flush=True); continue
        last = None
        for r in rr:
            try:
                t_ = parse_dt(r.get("updated_at"))
                if last is None or t_ > last[0]: last = (t_, r)
            except Exception: pass
        born = _vm_born(i)
        why = ""
        if x["running"]: why = "đang chạy"
        elif last is None or born is None: why = "không kiểm được ngày tạo máy ảo / ngày huỷ"
        elif (now() - last[0]).total_seconds() < LOST_MIN_AGE: why = "khách vừa huỷ chưa quá 10 phút"
        elif born >= last[0] - datetime.timedelta(seconds=60): why = "máy ảo được tạo SAU lúc khách ở ô này huỷ (máy khác, không phải máy của khách đó)"
        if why.startswith("máy ảo được tạo SAU") and force and not x["running"] and born is not None \
           and (now() - born).total_seconds() >= LOST_ORPHAN_H * 3600:                                  # 28/11f --mocoi
            lost.append((i, nm, port, "không rõ của ai"))
            print(f"✗ {nm:<18} #{i} cổng {port} · tắt · máy MẤT TÊN ({why}), tạo {fmt(born)} (≥ {LOST_ORPHAN_H:g} giờ, không ai thuê ở ô này) — máy mồ côi, xoá", flush=True); continue
        if why:
            unk += 1; print(f"· {nm:<18} #{i} cổng {port} · web: đã huỷ ({last[1].get('container') if last else '?'}) nhưng {why} — không tự xoá", flush=True); continue
        lost.append((i, nm, port, str(last[1].get("container") or "?")))
        print(f"✗ {nm:<18} #{i} cổng {port} · tắt · máy MẤT TÊN của khách ĐÃ HUỶ ({last[1].get('container')}, huỷ {fmt(last[0])}) — còn sót, chiếm ổ đĩa", flush=True)
    return lost, keep, unk
def _kill_lost(i, nm):
    """Xoá ĐÚNG máy số i đang mang tên mặc định nm (máy mất tên của khách đã huỷ). Kiểm lại TRONG khoá giả lập ngay trước khi xoá: vẫn đúng
       số, đúng tên (chỉ 1 máy mang tên đó), đang tắt, không phải máy gốc, máy chủ không ghi máy khách nào ở ô / cổng đó, giả lập không đang
       nhân bản. Sai 1 điều → không xoá. True = chắc chắn đã mất."""
    try:
        with _Lock("memu", wait=120):
            if _long_busy(): return False
            v = vms_sure(); x = (v or {}).get(i)
            if not v or not x or i == 0 or x["name"] != nm or x["running"] or not _DEF_VM.match(str(nm)): return False
            if sum(1 for y in v.values() if y["name"] == nm) != 1: return False
            try: port = int(port_of(i))
            except Exception: return False
            for p in load()["phones"]:
                if str(p.get("idx")) == str(i) or str(p.get("port")) == str(port): return False
            memuc("remove", "-i", i, timeout=180)
            v2 = vms_sure()
            return bool(v2) and i not in v2
    except RuntimeError: return False
# 28/11f (user 28/11 14:03 "tự check những máy kẹt, máy hết hạn, máy khách không có tên … tự ép buộc xoá vĩnh viễn"):
#   · dòng web "tạo lỗi" (error) / "hoàn tiền" (refunded) đã yên ≥ 30 phút = máy CHƯA TỪNG giao khách (đổi Android quá 1 giờ bị huỷ lệnh,
#     tạo lỗi → hoàn tiền) → máy ảo còn sót = máy thừa, xoá như máy đã huỷ (khách bấm Thử lại thì máy chủ tạo máy mới)
#   · --mocoi: máy cp_… KHÔNG CÒN DÒNG NÀO trên web (tìm cả theo mã đơn — máy đang tạo dở chưa ghi tên máy lên web vẫn thấy), đang TẮT, tạo đã
#     ≥ ORPHAN_H giờ (2) → xoá · máy MẤT TÊN ("Android Device-N") không rõ của ai, đang TẮT, tạo đã ≥ LOST_ORPHAN_H giờ (24) → xoá.
#     Máy đang chạy / máy gốc #0 / máy mẫu tpl_… / máy MEMU_TEMPLATE không bao giờ bị đụng.
DEAD_LATE = ("error", "refunded", "failed")
try: ORPHAN_H = max(0.5, float(CONF.get("ORPHAN_H", "2") or 2))
except (TypeError, ValueError): ORPHAN_H = 2.0
try: LOST_ORPHAN_H = max(2.0, float(CONF.get("LOST_ORPHAN_H", "24") or 24))
except (TypeError, ValueError): LOST_ORPHAN_H = 24.0
_CP_ID_RX = re.compile(r"^cp_([0-9a-f]{10})$")
def _row_dead(r):
    """Dòng web của máy đã hết dùng: đã huỷ · tạo lỗi / hoàn tiền mà đã yên ≥ 30 phút."""
    st_ = (r or {}).get("status") or ""
    if st_ == "cancelled": return True
    if st_ in DEAD_LATE:
        try: return (now() - parse_dt(r.get("updated_at"))).total_seconds() >= 1800
        except Exception: return False
    return False
def _rows_by_cname(n):
    """Dòng web theo MÃ ĐƠN trong tên máy (cp_ + 10 ký tự đầu của mã) — máy đang tạo dở chưa ghi tên máy lên web vẫn tìm được."""
    m = _CP_ID_RX.match(str(n or ""))
    if not m: return None
    h = m.group(1)
    lo, hi = f"{h[:8]}-{h[8:]}00-0000-0000-000000000000", f"{h[:8]}-{h[8:]}ff-ffff-ffff-ffffffffffff"
    return _sb_get(f"cloud_phones?select=id,container,status,node,updated_at&id=gte.{lo}&id=lte.{hi}") or []
def _is_tpl_name(n):
    n = str(n or "")
    return n.startswith("tpl_") or n == (CONF.get("MEMU_TEMPLATE") or "\0")

# 09/12n (chủ 09/12 23:06 "máy hết hạn chỉ tắt chứ không xoá → đầy máy chủ, ép xoá hẳn"): 2 loại máy còn nằm chiếm chỗ mà dondep cũ không đụng:
#   · BẢN TRÙNG: máy cp_… ở đây TẮT, web ghi máy đó đang chạy ở MÁY CHỦ KHÁC còn sống (lần chuyển máy / đổi máy chủ trước xoá bản cũ lỗi —
#     VD win82 giữ bản cũ cp_84e4… trong khi khách dùng bản ở win1) → thấy liền ≥ DUP_H giờ (24) mới xoá (đang chuyển máy thì không đụng).
#   · MÁY THỬ admin tạo tay (tên không phải cp_…, KHÔNG có dòng web nào) mà hạn ghi trong danh sách máy chủ đã qua ≥ TEST_EXP_H giờ (24),
#     đang tắt → xoá (VD win82 "test1" hết hạn 05/12 vẫn nằm đó). Máy mẫu tpl_… / máy gốc / máy đang chạy: không bao giờ đụng.
#   Chỉ chạy cùng --mocoi (cloudphoned tự dọn 10 phút / lần).
try: DUP_H = max(1.0, float(CONF.get("DUP_H", "24") or 24))
except (TypeError, ValueError): DUP_H = 24.0
try: TEST_EXP_H = max(1.0, float(CONF.get("TEST_EXP_H", "24") or 24))
except (TypeError, ValueError): TEST_EXP_H = 24.0
DUP_F = os.path.join(HOME, "redroid", "dondep_dup.json")
LIVE_NODE_S = 600
def dup_due(seen, cur, t_now, hours=None):
    """Hàm thuần: seen {tên: lúc thấy trùng lần đầu} · cur = các tên đang trùng lượt này → (seen mới, [tên đã trùng ≥ hours giờ]).
       Tên hết trùng → bỏ khỏi sổ (lần sau trùng lại tính lại từ đầu)."""
    h = DUP_H if hours is None else hours
    out = {}
    for n in cur:
        try: t0 = float(seen.get(n) or 0)
        except (TypeError, ValueError): t0 = 0.0
        out[n] = t0 if 0 < t0 <= t_now else t_now
    return out, sorted(n for n, t0 in out.items() if t_now - t0 >= h * 3600)
def test_expired(p, t_now=None, hours=None):
    """Hàm thuần: máy thử (bản ghi phones.json) đã hết hạn ≥ hours giờ? Không có / sai hạn → False (không đụng)."""
    h = TEST_EXP_H if hours is None else hours
    try: exp = parse_dt((p or {}).get("expires"))
    except Exception: return False
    if exp is None: return False
    return ((t_now or now()) - exp).total_seconds() >= h * 3600
def _live_nodes():
    """Tên các máy chủ báo về web trong LIVE_NODE_S giây qua. Lỗi → None (không kết luận, không xoá bản trùng)."""
    try:
        rows = _sb_get("cloud_nodes?select=id,updated_at") or []
        return {r["id"] for r in rows if r.get("id") and (now() - parse_dt(r.get("updated_at"))).total_seconds() <= LIVE_NODE_S}
    except Exception: return None

# 10/12e (chủ 10/12 11:42 "máy nào đã không chạy quá 7 ngày xoá sạch cho gọn, xoá sâu vào bên trong — lắm tab lỗi không xoá được"):
#   · XOÁ SÂU: MuMu báo xoá lỗi 3 lần (máy hỏng / "tab lỗi" trong bảng nhiều máy) → đổi tên thư mục máy ảo (…\vms\<…>-<số>) sang
#     .cbxoa_…: giả lập không còn thấy máy → xoá hẳn thư mục; giả lập VẪN thấy → trả tên thư mục về như cũ, không mất gì, báo lỗi.
#     Đổi tên lỗi (tệp đang bị giữ = máy còn chạy ngầm) → không đụng. Chỉ MuMu, chỉ máy đang tắt, không bao giờ máy gốc #0 / máy mẫu tpl_….
#   · MÁY SÓT TẮT ≥ STALE_DAYS NGÀY (mặc định 7): máy trong giả lập KHÔNG thuộc danh sách máy khách, không phải máy mẫu / máy dựng sẵn /
#     máy gốc, web không có máy nào còn sống mang tên đó hoặc ở cổng đó, đang tắt, và thư mục máy ảo không đổi gì ≥ STALE_DAYS ngày
#     (không chạy ≥ 7 ngày) → xoá (lệnh xoá của giả lập, lỗi thì xoá sâu). Máy tên trống (MuMu đọc hỏng cấu hình) cũng tính.
#     Máy khách đang thuê (có trong danh sách / web còn sống): KHÔNG BAO GIỜ đụng ở đây — máy không ai dùng ≥ 7 ngày đã có idle_purge.
#   Chỉ chạy cùng dondep --mocoi (cloudphoned tự dọn 10 phút / lần). DEEP_RM=0 / STALE_DAYS=0 trong cloudphone.conf = tắt.
DEEP_RM = str(CONF.get("DEEP_RM", "1")).strip() != "0"
try: STALE_DAYS = max(0.0, float(CONF.get("STALE_DAYS", "7") or 7))
except (TypeError, ValueError): STALE_DAYS = 7.0
TRASH_PFX = ".cbxoa_"
def _vm_root():
    if EMU == "mumu" and MUMU: return os.path.join(MUMU, "vms")
    if EMU == "ld" and LD: return os.path.join(LD, "vms")
    return ""
def _vm_dir_any(i):
    """Thư mục máy ảo số i: MuMu …\\vms\\<tên>-<i> (đúng 1 thư mục khớp) · LDPlayer …\\vms\\leidian<i>. Không chắc → None."""
    if EMU == "mumu": return _vm_dir(i)
    root = _vm_root()
    if EMU == "ld" and root:
        d = os.path.join(root, f"leidian{int(i)}")
        return d if os.path.isdir(d) else None
    return None
def _dir_last(d, depth=3, cap=4000):
    """Lúc gần nhất có tệp nào trong thư mục d được ghi (máy ảo chạy là ổ đĩa ảo / cấu hình được ghi) → epoch, không đọc được → None."""
    best = None; seen = 0; stack = [(d, 0)]
    while stack:
        cur, dep = stack.pop()
        try: it = list(os.scandir(cur))
        except OSError: continue
        for e in it:
            seen += 1
            if seen > cap: return best
            try:
                stt = e.stat(follow_symlinks=False); m = stt.st_mtime
                best = m if best is None or m > best else best
                if e.is_dir(follow_symlinks=False) and dep + 1 < depth: stack.append((e.path, dep + 1))
            except OSError: pass
    return best
def _trash_sweep():
    """Xoá các thư mục .cbxoa_… còn sót (lần xoá sâu trước bị ngắt giữa chừng). Trả số thư mục đã xoá."""
    root = _vm_root(); n = 0
    if not root: return 0
    try: names = [x for x in os.listdir(root) if x.startswith(TRASH_PFX)]
    except OSError: return 0
    for x in names:
        shutil.rmtree(os.path.join(root, x), ignore_errors=True)
        if not os.path.exists(os.path.join(root, x)): n += 1
    return n
def _deep_rm(i, nm):
    """XOÁ SÂU máy MuMu số i mang tên nm (đang tắt) khi lệnh xoá của MuMu không ăn. Gọi TRONG khoá giả lập. True = giả lập không còn máy đó."""
    if EMU != "mumu" or not DEEP_RM or i in (None, 0) or _is_tpl_name(nm): return False
    v = vms_sure(); x = (v or {}).get(i)
    if not v or not x or x["name"] != nm or x["running"]: return False
    if nm and sum(1 for y in v.values() if y["name"] == nm) != 1: return False
    d = _vm_dir(i)
    if not d: print(f"   (xoá sâu {nm or '#' + str(i)}: không thấy đúng 1 thư mục máy ảo số {i} — không đụng)", flush=True); return False
    trash = os.path.join(os.path.dirname(d), TRASH_PFX + os.path.basename(d) + f"_{int(time.time())}")
    try: os.rename(d, trash)
    except OSError as e:
        print(f"   (xoá sâu {nm or '#' + str(i)}: thư mục máy ảo đang bị giữ ({type(e).__name__}) — máy còn chạy ngầm, chưa đụng)", flush=True); return False
    time.sleep(2)
    v2 = vms_sure()
    still = (not v2) or (i in v2 and v2[i]["name"] == nm)
    if still:
        try: os.rename(trash, d)
        except OSError as e: print(f"   ⚠ xoá sâu {nm or '#' + str(i)}: trả lại thư mục lỗi {e} — thư mục ở {trash}", flush=True); return False
        print(f"   (xoá sâu {nm or '#' + str(i)}: giả lập vẫn thấy máy sau khi dời thư mục → đã trả lại như cũ, không xoá)", flush=True); return False
    shutil.rmtree(trash, ignore_errors=True)
    _vmdata_rm_if_gone(nm) if nm else None
    print(f"   🧨 xoá sâu {nm or '(máy không tên)'} #{i}: lệnh xoá của {EMU_NAME} không ăn → đã xoá thẳng thư mục máy ảo", flush=True)
    return True
def _kill_idx(i, nm):
    """Xoá máy sót số i mang tên nm (đang tắt, không thuộc máy khách nào). Kiểm lại TRONG khoá giả lập. True = chắc chắn đã mất."""
    try:
        with _Lock("memu", wait=120):
            if _long_busy(): return False
            v = vms_sure(); x = (v or {}).get(i)
            if not v or not x or i == 0 or x["name"] != nm or x["running"] or _is_tpl_name(nm): return False
            st = load(); port = None
            try: port = int(port_of(i))
            except Exception: pass
            for p in st["phones"]:
                if str(p.get("idx")) == str(i) or (port is not None and str(p.get("port")) == str(port)) or (nm and p.get("name") == nm): return False
            for _t in range(2):
                memuc("remove", "-i", i, timeout=180)
                v2 = vms_sure()
                if v2 and (i not in v2 or v2[i]["name"] != nm):
                    if nm: _vmdata_rm_if_gone(nm)
                    return True
                time.sleep(3)
            return _deep_rm(i, nm)
    except RuntimeError: return False
def stale_due(vms_, phones, web_live, last_use, t_now, days=None):
    """Hàm thuần: máy sót tắt quá `days` ngày → [(số máy, tên)].
       vms_ {số: {name, running}} · phones = phones.json · web_live = tập tên + "port:N" web còn sống · last_use {số: epoch | None}."""
    d = STALE_DAYS if days is None else days
    if d <= 0: return []
    mine_n = {str(p.get("name")) for p in phones if p.get("name")}
    mine_i = {str(p.get("idx")) for p in phones}; mine_p = {str(p.get("port")) for p in phones}
    out = []
    for i, x in sorted(vms_.items()):
        nm = str(x.get("name") or "")
        if i == 0 or x.get("running") or _is_tpl_name(nm) or nm.startswith("spare_"): continue
        if nm in mine_n or str(i) in mine_i: continue
        try: port = str(port_of(i))
        except Exception: continue
        if port in mine_p or (nm and nm in web_live) or f"port:{port}" in web_live: continue
        lu = last_use.get(i)
        if lu is None or t_now - lu < d * 86400: continue
        out.append((i, nm))
    return out

def cmd_dondep(a):
    """dondep [--xoa] — máy khách CÒN SÓT trên máy chủ dù web đã HUỶ (status cancelled): máy cũ đổi Android, đơn huỷ lúc máy chủ
       tắt, lần xoá trước lỗi… → web vẫn thấy "8 máy · đã cấp 48GB" dù không ai thuê. Gồm cả máy cp_… KHÔNG còn trong danh sách
       nhưng vẫn nằm trong giả lập. Không --xoa: chỉ liệt kê. --xoa: xoá hẳn đúng các máy web ghi cancelled (máy ảo + dữ liệu).
       Máy KHÔNG có trên web hoặc web ghi đang dùng: chỉ báo, không bao giờ tự xoá. Dòng cuối: DONDEP {json} (web đọc)."""
    import urllib.parse
    st = load(); listed = [p["name"] for p in st["phones"] if str(p.get("name", "")).startswith("cp_")]
    me = CONF.get("NODE_ID", "") or "máy chủ này"
    v = vms_sure()
    if not v: print(f"LỖI: không đọc được danh sách máy của {EMU_NAME} — KHÔNG xoá gì."); sys.exit(4)
    strays = sorted({x["name"] for x in v.values() if str(x["name"]).startswith("cp_")} - set(listed))
    names = listed + strays
    if not names and not (EMU == "mumu" and any(_DEF_VM.match(str(x["name"])) and i != 0 for i, x in v.items())):
        print(f"{me}: không có máy khách nào — không có gì để dọn.")
        print("DONDEP " + json.dumps({"node": me, "total": 0, "dead": 0, "deleted": 0, "fail": 0, "unknown": 0})); return
    db = {}
    try:
        for i in range(0, len(names), 40):
            part = names[i:i + 40]
            for r in _sb_get("cloud_phones?select=container,status,node,updated_at&container=in.(" + ",".join(urllib.parse.quote(n) for n in part) + ")") or []:
                if not _row_dead(r) or r.get("container") not in db: db[r.get("container")] = r    # trùng tên: ưu tiên dòng còn sống
    except Exception as e:
        print(f"LỖI: không đọc được web (Supabase): {e} — KHÔNG xoá gì."); sys.exit(4)
    gone = []; unknown = 0; orphan = 0; mocoi = bool(getattr(a, "mocoi", False))
    me_id = CONF.get("NODE_ID", ""); dup_now = []; dup_n = 0; test_n = 0; live = _live_nodes() if mocoi else None
    try: dup_seen = json.load(open(DUP_F, encoding="utf-8")) if mocoi else {}
    except (OSError, ValueError): dup_seen = {}
    if not isinstance(dup_seen, dict): dup_seen = {}
    if mocoi:                                                              # 09/12n: máy thử admin tạo tay (không phải cp_…)
        tests = [p_["name"] for p_ in st["phones"] if p_.get("name") and not str(p_["name"]).startswith(("cp_", "spare_")) and not _is_tpl_name(p_["name"])]
        if tests:
            try:
                have = {r.get("container") for r in (_sb_get("cloud_phones?select=container&container=in.(" + ",".join(urllib.parse.quote(n) for n in tests) + ")") or [])}
            except Exception: have = None                                  # đọc web lỗi → không đụng máy thử
            for n in tests:
                p_ = rec(n, st); i_ = next((k for k, x in v.items() if x["name"] == n), None)
                if have is None or n in have or i_ is None or i_ == 0 or bool(v[i_]["running"]) or not test_expired(p_): continue
                if _mv_get(n) or (p_ or {}).get("move_in"): continue
                gone.append(n); test_n += 1
                print(f"✗ {n:<16} máy THỬ (không có trên web) · tắt · hết hạn {fmt(parse_dt(p_.get('expires')))} quá {TEST_EXP_H:g} giờ → xoá", flush=True)
    for n in names:
        r = db.get(n); p = rec(n, st); stray = n in strays
        i = next((k for k, x in v.items() if x["name"] == n), None); run_ = i is not None and bool(v[i]["running"])
        why = ""
        if not r and mocoi and not _is_tpl_name(n):                       # 28/11f: tìm theo mã đơn (máy tạo dở chưa ghi tên máy lên web)
            try: rr_ = _rows_by_cname(n)
            except Exception as e: rr_ = None; print(f"   (không đọc được web cho {n}: {str(e)[:100]} — không đụng)", flush=True)
            if rr_:
                r = next((x for x in rr_ if not _row_dead(x)), None) or rr_[0]
            elif rr_ is not None and _CP_ID_RX.match(n) and i is not None and not run_:
                born = _vm_born(i)
                if born is not None and (now() - born).total_seconds() >= ORPHAN_H * 3600:
                    r = {"status": "mocoi"}; why = f"máy MỒ CÔI: web không còn dòng nào, tắt, tạo {fmt(born)}"
        stt = (r or {}).get("status") or "KHÔNG CÓ TRÊN WEB"; nd = (r or {}).get("node") or ""
        dead = bool(r) and (_row_dead(r) or stt == "mocoi")
        if dead and stt in DEAD_LATE and run_:
            dead = False                                                   # máy tạo lỗi mà ĐANG CHẠY: để luồng tạo máy / lượt sau xử lý
        if (not dead and mocoi and r and live is not None and stt in ("active", "expired") and nd and nd != me_id and nd in live
                and not run_ and i is not None and i != 0 and not _mv_get(n) and not (p or {}).get("move_in")):
            dup_now.append(n)                                              # 09/12n: BẢN TRÙNG — khách đang dùng bản ở máy chủ khác
            if dup_seen.get(n): why = f"BẢN TRÙNG (web: máy chủ {nd} đang dùng) — thấy từ {time.strftime('%d/%m %H:%M', time.localtime(float(dup_seen[n])))}"
        if dead:
            gone.append(n)
            if stt == "mocoi": orphan += 1
        elif not r: unknown += 1
        cfg = f"RAM {p.get('ram')}GB · {p.get('cpu')} nhân" if p else "máy THỪA (không còn trong danh sách)"
        print(f"{'✗' if dead else '·'} {n:<16} {cfg} · {'đang chạy' if run_ else 'tắt'}"
              f" · web: {why or stt}{(' (máy chủ ' + nd + ')') if nd and nd != CONF.get('NODE_ID', '') else ''}", flush=True)
    if mocoi:                                                              # 09/12n: bản trùng thấy liền ≥ DUP_H giờ → xoá
        dup_seen, due = dup_due(dup_seen, dup_now, time.time())
        try:
            os.makedirs(os.path.dirname(DUP_F), exist_ok=True)
            with open(DUP_F + ".tmp", "w", encoding="utf-8") as f: json.dump(dup_seen, f)
            os.replace(DUP_F + ".tmp", DUP_F)
        except OSError: due = []                                           # không ghi được sổ → không xoá (lần sau tính lại)
        for n in due:
            if n not in gone: gone.append(n); dup_n += 1; print(f"✗ {n:<16} bản trùng đã {DUP_H:g} giờ (khách dùng bản ở máy chủ khác) → xoá bản ở đây", flush=True)
    stale = []                                                             # 10/12e: máy sót (không phải máy khách) tắt ≥ STALE_DAYS ngày
    if mocoi and STALE_DAYS > 0:
        try:
            cand = stale_due(v, st["phones"], set(), {i: 0.0 for i in v}, time.time())       # lọc thô trước (chưa hỏi web / ổ đĩa)
            if cand:
                ports = sorted({str(port_of(i)) for i, _n in cand})
                nms = sorted({n for _i, n in cand if n})
                live_ = set()
                for r in (_sb_get("cloud_phones?select=container,port,status,node&node=eq." + urllib.parse.quote(me_id or "-")
                                  + "&port=in.(" + ",".join(ports) + ")") or []):
                    if r.get("status") in LIVE_WEB: live_.add(f"port:{r.get('port')}")
                for k_ in range(0, len(nms), 40):
                    for r in (_sb_get("cloud_phones?select=container,status&container=in.(" + ",".join(urllib.parse.quote(n) for n in nms[k_:k_ + 40]) + ")") or []):
                        if r.get("status") != "cancelled": live_.add(str(r.get("container")))
                lu = {}
                for i, _n in cand:
                    d_ = _vm_dir_any(i); lu[i] = _dir_last(d_) if d_ else None
                stale = [(i, n) for i, n in stale_due(v, st["phones"], live_, lu, time.time()) if n not in gone]
                for i, n in stale:
                    print(f"✗ {(n or '(không tên)'):<16} #{i} · tắt · không phải máy khách, web không ai thuê · không chạy ≥ {STALE_DAYS:g} ngày"
                          f" (lần cuối {time.strftime('%d/%m %H:%M', time.localtime(lu[i]))}) → xoá", flush=True)
        except Exception as e:
            stale = []; print(f"   (không kiểm được máy sót lâu ngày: {str(e)[:120]} — không xoá máy nào loại này)", flush=True)
    keep = len(names) - len(gone)
    print(f"\n{me}: {len(names)} máy khách ({len(strays)} máy thừa) · {len(gone)} máy web đã HUỶ nhưng còn sót trên máy chủ · {keep} máy giữ nguyên")
    lost, lost_keep, lost_unk = _lost_scan(v, st, force=mocoi)   # 17/11f: máy MẤT TÊN ("Android Device-N") của khách đã huỷ → cũng dọn
    ok = 0
    if gone and not a.xoa:
        print("→ Xoá hẳn các máy ✗ (máy ảo + dữ liệu, KHÔNG khôi phục được):  python phonectl.py dondep --xoa")
    elif gone:
        for n in gone:
            a.name = n
            try: cmd_delete(a); ok += 1
            except SystemExit: print(f"⚠ {n}: chưa xoá được — chạy lại sau", flush=True)
        print(f"Xong: đã xoá {ok}/{len(gone)} máy đã huỷ. Web cập nhật số máy / RAM đã cấp sau ~30 giây.")
    ok2 = 0
    if lost and not a.xoa:
        print(f"→ Xoá hẳn {len(lost)} máy mất tên của khách đã huỷ (✗ ở trên):  python phonectl.py dondep --xoa")
    elif lost:
        for i, nm, port, who in lost:
            if _kill_lost(i, nm): ok2 += 1; print(f"🗑️  Đã xoá máy mất tên '{nm}' (#{i}, cổng {port}) của khách đã huỷ {who} và toàn bộ dữ liệu.", flush=True)
            else: print(f"⚠ {nm} (#{i}): chưa xoá được (giả lập đang bận / máy vừa đổi) — lần sau thử lại", flush=True)
    ok3 = 0
    stale = [(i, nm) for i, nm in stale if i not in {l_[0] for l_ in lost}]     # máy mất tên đã có lượt riêng ở trên
    if stale and not a.xoa:
        print(f"→ Xoá hẳn {len(stale)} máy sót tắt ≥ {STALE_DAYS:g} ngày (✗ ở trên):  python phonectl.py dondep --xoa --mocoi")
    elif stale:
        for i, nm in stale:
            if _kill_idx(i, nm): ok3 += 1; print(f"🗑️  Đã xoá máy sót '{nm or '(không tên)'}' (#{i}) không chạy ≥ {STALE_DAYS:g} ngày.", flush=True)
            else: print(f"⚠ {nm or '(không tên)'} (#{i}): chưa xoá được — lần sau thử lại", flush=True)
    tr = _trash_sweep() if (a.xoa and mocoi) else 0
    if tr: print(f"🧹 đã xoá {tr} thư mục máy ảo còn sót từ lần xoá sâu trước", flush=True)
    print("DONDEP " + json.dumps({"node": me, "total": len(names), "dead": len(gone) + len(lost) + len(stale), "deleted": ok + ok2 + ok3,
                                  "fail": (len(gone) - ok + len(lost) - ok2 + len(stale) - ok3) if a.xoa else 0, "unknown": unknown + lost_unk, "lost": len(lost), "lost_live": lost_keep,
                                  "orphan": orphan, "dup": dup_n, "test": test_n, "stale": len(stale)}))

def cmd_forget(a):
    """forget TÊN: bỏ máy khỏi danh sách CHỈ KHI giả lập chắc chắn không còn máy đó (máy "ma") — không bao giờ xoá máy thật."""
    st = load(); p = rec(a.name, st)
    if not p: print("Không có máy tên này trong danh sách."); return
    v = vms_sure()
    if not v: print(f"LỖI: không đọc được danh sách máy của {EMU_NAME} — thử lại sau."); sys.exit(4)
    if any(x["name"] == a.name for x in v.values()): print(f"LỖI: '{a.name}' vẫn còn trong {EMU_NAME} — không bỏ khỏi danh sách."); sys.exit(3)
    drop_phone(st, a.name); save(st); _vmdata_rm(a.name)
    try:
        vc = _vpnctl()
        if vc: vc.bo(HOME, a.name)
    except Exception: pass
    print(f"Đã bỏ '{a.name}' khỏi danh sách ({EMU_NAME} không còn máy này).")

def set_hold(name, on, sleep=False):
    """hold = máy CỐ Ý tắt (admin khoá / hết hạn) → bộ tự bật lại không đụng vào. Tắt ngoài ý muốn (bấm Close trong MEmu, MEmu văng) → tự bật lại.
       sleep = máy NGỦ (tự tắt vì lâu không dùng, khách mở là bật lại) — cũng là hold. Bật lại (on=False) hoặc tạm dừng thật → hết ngủ."""
    st = load(); p = rec(name, st)
    if not p: return
    ch = bool(p.get("hold")) != on
    p["hold"] = on
    if on and sleep: ch = ch or not p.get("sleep"); p["sleep"] = p.get("sleep") or int(time.time())
    elif p.pop("sleep", None) is not None: ch = True
    if ch: save(st)
def cmd_stop(a):
    st, p = _need(a.name); adb("disconnect", serial(p), timeout=15)
    memuc("stop", "-i", IDX(p), timeout=120); set_hold(a.name, True); print(f"⏸  Đã tạm dừng '{a.name}'.")

def _start_failed(r): return "fail" in ((r.stdout or "") + (r.stderr or "")).lower() or r.returncode not in (0, None)
def memu_unstick():
    """MEmu bị kẹt (mọi máy 'start vm failed') → tắt hẳn tiến trình MEmu chạy ngầm. Chỉ làm khi KHÔNG có máy nào đang chạy."""
    if EMU == "mumu": return False
    r = memuc("listvms", "--running", timeout=30) if EMU in ("ld", "mumu") else run([os.path.join(MEMU, "memuc.exe"), "listvms", "--running"], 30)
    if r.returncode not in (0, None) or any(ln.strip() and ln[0].isdigit() for ln in (r.stdout or "").splitlines()):
        return False
    for im in (("dnplayer.exe", "Ld9BoxHeadless.exe", "LdBoxHeadless.exe", "Ld9BoxSVC.exe", "LdBoxSVC.exe", "ldconsole.exe") if EMU == "ld" else
               ("MEmuConsole.exe", "MEmuHeadless.exe", "MEmu.exe", "MemuService.exe", "MEmuSVC.exe")):
        run(["taskkill", "/F", "/T", "/IM", im], 30)
    time.sleep(5); print("   (MEmu bị kẹt → đã tự khởi động lại phần chạy ngầm của MEmu)", flush=True); return True
START_GAP = float(CONF.get("MEMU_START_GAP", "15") or 15)      # MEmu: bật xong 1 máy chờ thêm N giây rồi mới bật máy kế
def _close_memu_errors():
    """Đóng hộp thoại "MEmu start error" (VD "The computer memory is low…"). Để mở thì lệnh bật máy treo tới 2,5 phút
       → phần nhận đơn đứng → web thấy máy chủ mất kết nối. Trả về số hộp thoại đã đóng."""
    if os.name != "nt": return 0
    try:
        u = ctypes.windll.user32; hits = []
        PROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def cb(h, _):
            n = u.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1); t = b.value.lower()
                if "memu start error" in t or "memory is low" in t: hits.append(h)
            return True
        u.EnumWindows(PROC(cb), 0)
        for h in hits: u.PostMessageW(ctypes.c_void_p(h), 0x0010, 0, 0)        # WM_CLOSE = bấm OK / X
        return len(hits)
    except Exception: return 0
FAIL_F = os.path.join(HOME, "redroid", "startfail.json")
def _fails():
    try: return json.load(open(FAIL_F, encoding="utf-8"))
    except Exception: return {}
def _fails_put(d):
    try: json.dump(d, open(FAIL_F, "w", encoding="utf-8"))
    except Exception: pass
def _memu_front_pids(name):
    """PID cửa sổ MEmu (MEmu.exe) đang mở cho máy tên name — cửa sổ đó giữ hộp thoại lỗi khi máy không bật được."""
    if os.name != "nt" or not name: return set()
    try:
        u = ctypes.windll.user32; k = ctypes.windll.kernel32; pids = set()
        PROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def cb(h, _):
            n = u.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1); t = b.value
                if t == name or t.endswith(f"({name})") or t.endswith(f" {name}"):
                    pid = ctypes.c_ulong(); u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(pid)); pids.add(pid.value)
            return True
        u.EnumWindows(PROC(cb), 0)
        out = set()
        for pid in pids:                                      # chỉ nhận đúng tiến trình MEmu.exe (không đụng chương trình khác trùng tên cửa sổ)
            hp = k.OpenProcess(0x1000, False, pid)
            if not hp: continue
            buf = ctypes.create_unicode_buffer(520); sz = ctypes.c_ulong(520)
            if k.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(sz)) and buf.value.lower().endswith("\\memu.exe"): out.add(pid)
            k.CloseHandle(hp)
        return out
    except Exception: return set()
def _vm_up(idx):
    """Máy ảo MEmu đã CHẠY (tiến trình máy ảo đã lên — Android có thể vẫn đang khởi động, màn đen vài chục giây là bình thường)."""
    r = memuc("isvmrunning", "-i", idx, timeout=30)
    o = ((r.stdout or "") + (r.stderr or "")).strip().lower()
    if "not running" in o: return False
    if "running" in o: return True
    x = vms().get(int(idx)); return bool(x and x["running"])          # bản MEmu không có lệnh isvmrunning
def _try_start(idx, name):
    """1 lần bật máy MEmu: (đã chạy?, kết quả lệnh, lý do lỗi).
       Chỉ coi là LỖI khi MEmu hiện hộp thoại lỗi (VD "memory is low") hoặc sau 90 giây máy ảo vẫn KHÔNG chạy.
       Máy đang khởi động (màn đen) KHÔNG bao giờ bị tắt."""
    import threading
    hit, stop = [], []
    def watch():                                                      # suốt lúc bật + chờ: hộp thoại lỗi hiện ra là đóng ngay
        while not stop:
            if _close_memu_errors(): hit.append(1)
            time.sleep(2)
    th = threading.Thread(target=watch, daemon=True); th.start()
    up = False; r = None
    try:
        r = memuc("start", "-i", idx, timeout=150)
        if not _start_failed(r):
            t0 = time.time()
            while time.time() - t0 < 90 and not hit:
                if _vm_up(idx): up = True; break
                time.sleep(3)
            if up:
                time.sleep(START_GAP)                                 # MEmu có thể báo lỗi vài giây sau → chờ rồi mới cho máy khác bật
                up = not hit
    finally: stop.append(1); th.join(5)
    if up: return True, r, ""
    why = "MEmu báo thiếu RAM (memory is low)" if hit else ("lệnh bật lỗi" if _start_failed(r) else "máy ảo không chạy sau 90 giây")
    if hit or not _vm_up(idx):                                        # chỉ dọn khi máy THẬT SỰ không chạy / có hộp thoại lỗi
        for pid in _memu_front_pids(name):                            # cửa sổ MEmu của máy này (đang giữ hộp thoại lỗi) → đóng
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=NOWIN)
        memuc("stop", "-i", idx, timeout=60)
    else:
        return True, r, ""                                            # máy vẫn chạy (khởi động chậm) → coi là bật được
    return False, subprocess.CompletedProcess(getattr(r, "args", []), 1, (getattr(r, "stdout", "") or "") + f" | {why}", getattr(r, "stderr", "") or ""), why
def memu_start(idx):
    """Bật 1 máy. MEmu: MỖI LẦN CHỈ BẬT 1 MÁY (khoá "vmstart", mọi chương trình dùng chung) — 2 máy bật cùng lúc MEmu hay báo
       "The computer memory is low" dù RAM còn nhiều. Máy không lên → đóng cửa sổ MEmu của máy đó + tắt hẳn → thử lại 1 lần;
       vẫn lỗi → tạm không bật máy đó 10 phút (không giữ lượt bật của máy khác)."""
    if EMU != "memu":
        r = memuc("start", "-i", idx, timeout=150)
        if _start_failed(r):
            time.sleep(8); r = memuc("start", "-i", idx, timeout=150)
        if _start_failed(r) and memu_unstick():
            r = memuc("start", "-i", idx, timeout=150)
        return r
    lk = _Lock("vmstart", wait=900)
    try: lk.__enter__(); got = True
    except RuntimeError: got = False                          # chờ quá 15 phút → vẫn bật (không để khách chờ mãi)
    try:
        x = vms().get(int(idx))
        if x and x["running"]: return _ok("SUCCESS: vm is already running")
        name = (x or {}).get("name") or ""
        fl = _fails(); f = fl.get(name) or {}
        if name and f.get("n", 0) >= 2 and time.time() - f.get("t", 0) < 600:
            return subprocess.CompletedProcess([], 1, "", f"{name}: MEmu bật lỗi {f['n']} lần liền — tạm không thử, {int((600 - time.time() + f['t']) // 60) + 1} phút nữa thử lại")
        r = None
        for k in range(2):
            up, r, why = _try_start(idx, name)
            if up:
                if name in fl: fl.pop(name, None); _fails_put(fl)
                return r
            print(f"   (MEmu chưa bật được {name or '#' + str(idx)}: {why} → " + ("thử lại sau 20 giây)" if k == 0 else "tạm dừng máy này 10 phút)"), flush=True)
            if k == 0: time.sleep(20)
        if memu_unstick():                                    # không máy nào chạy mà vẫn lỗi → MEmu chạy ngầm bị kẹt → khởi động lại MEmu, thử lần cuối
            up, r, why = _try_start(idx, name)
            if up:
                if name in fl: fl.pop(name, None); _fails_put(fl)
                return r
        if name:
            f = fl.get(name) or {"n": 0}; f["n"] = f.get("n", 0) + 1; f["t"] = time.time(); fl[name] = f; _fails_put(fl)
        return r
    finally:
        if got: lk.__exit__()
# ---------- GIÃN CÁCH BẬT MÁY (14/11) ----------
# Máy chủ "sập" khi nhiều máy khách KHỞI ĐỘNG cùng lúc (đơn mới dồn, khách mở nhiều máy ngủ, giả lập văng rồi bật lại hết): lúc khởi
# động là lúc 1 máy ngốn CPU + ổ cứng nhiều nhất. Giờ mọi lệnh bật máy (tạo, bật lại, đánh thức, khởi động lại…) xin "suất khởi
# động": tối đa BOOT_PARALLEL máy cùng khởi động, 2 lần bật cách nhau ≥ BOOT_GAP_S giây, CPU thật ≥ BOOT_CPU_PCT% thì chờ dịu bớt.
# Việc khách đang chờ (tạo máy, mở máy ngủ, khởi động lại) được thêm 1 suất + nửa khoảng cách. Android lên → trả suất ngay; lệnh
# không chờ Android lên thì suất tự hết sau BOOT_HOLD_S giây. Chờ quá 15 phút → vẫn bật (không để khách chờ mãi).
def _cfn(k, d):
    try: return float(CONF.get(k, d) or d)
    except (TypeError, ValueError): return float(d)
BOOT_PAR = max(1, int(_cfn("BOOT_PARALLEL", 2)))
BOOT_GAP = max(0.0, _cfn("BOOT_GAP_S", 20))
BOOT_HOLD = max(30.0, _cfn("BOOT_HOLD_S", 150))
BOOT_CPU = max(50.0, min(101.0, _cfn("BOOT_CPU_PCT", 90)))
BOOT_MAXWAIT = 900
BOOT_F = os.path.join(HOME, "redroid", "bootslots.json")
PRIO = False                                   # lệnh hiện tại là việc khách đang chờ (main() đặt)
# 17/11f — ĐỢT BẬT HÀNG LOẠT (máy chủ vừa khởi động lại): trước đây bootall bật TỪNG MÁY MỘT, mỗi máy chờ Android tới 5 phút mới sang
# máy sau → máy chủ 30 máy mất cả giờ, 1 máy treo là cả hàng đứng; khách mở máy thì lệnh bật của khách đụng lệnh đang xếp hàng → quay mãi.
# Giờ: bootall chia việc cho nhiều lệnh con (boot1) chạy cùng lúc theo SUẤT (BOOTALL_PARALLEL), máy có khách vừa dùng lên trước, khách mở
# máy nào thì máy đó được CHEN lên (dấu redroid/prio_<tên>.flag), máy ảo treo lúc bật được tắt hẳn + bật lại 1 lần (BOOT_RESCUE_S).
def _bootall_par():
    """Số máy bật CÙNG LÚC trong đợt bật hàng loạt: BOOTALL_PARALLEL (cloudphone.conf); không ghi → BOOT_PARALLEL nếu admin đã tự ghi
       (máy chủ yếu), không thì theo số luồng CPU: ≥ 48 luồng 4 máy · ≥ 24 luồng 3 máy · còn lại theo BOOT_PARALLEL."""
    v = int(_cfn("BOOTALL_PARALLEL", 0))
    if v > 0: return min(v, 8)
    if str(CONF.get("BOOT_PARALLEL", "") or "").strip(): return BOOT_PAR
    n = os.cpu_count() or 8
    return max(BOOT_PAR, 4 if n >= 48 else 3 if n >= 24 else 2)
BOOT_RESCUE_S = max(0.0, _cfn("BOOT_RESCUE_S", 150))     # máy vừa bật mà ngần này giây adb chưa nối được lần nào → tắt hẳn + bật lại 1 lần · 0 = tắt
WAKE_RESCUE_RUN = _cfn("WAKE_RESCUE_RUN", 1) > 0          # 10/12z: khách mở máy mà máy ảo "đang chạy" nhưng treo (adb không nối) → cũng tắt hẳn + bật lại 1 lần
BOOT_NOWAIT_S = 75                                       # lệnh bật KHÔNG chờ Android (start): suất tự hết sau ngần này giây
_NAME_OK = re.compile(r"[A-Za-z0-9_.-]{1,80}")
def _prio_f(key): return os.path.join(HOME, "redroid", f"prio_{key}.flag")
def _prio_ask(key):
    """Khách vừa mở máy `key` mà lệnh khác (đợt bật hàng loạt) đang giữ máy đó trong hàng chờ → đánh dấu cho máy đó lên trước."""
    if not _NAME_OK.fullmatch(str(key)): return
    try:
        os.makedirs(os.path.join(HOME, "redroid"), exist_ok=True)
        with open(_prio_f(key), "w") as f: f.write(str(int(time.time())))
    except OSError: pass
def _prio_on(key):
    try: return 0 <= time.time() - os.path.getmtime(_prio_f(key)) < 900
    except (OSError, ValueError): return False
def _prio_clear(key):
    try: os.remove(_prio_f(key))
    except (OSError, ValueError): pass
def _bs_load():
    try:
        d = json.load(open(BOOT_F, encoding="utf-8"))
        return {"slots": {str(k): float(v) for k, v in (d.get("slots") or {}).items()}, "last": float(d.get("last") or 0)}
    except Exception: return {"slots": {}, "last": 0.0}
def _bs_save(d):
    try:
        os.makedirs(os.path.dirname(BOOT_F), exist_ok=True); tmp = BOOT_F + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f)
        os.replace(tmp, BOOT_F)
    except Exception: pass
def _cpu_groups():
    """28/11h · giờ CPU từng luồng của MỌI nhóm CPU (máy > 64 luồng, VD 2 CPU × 36 luồng, Windows chia 2 nhóm) → {(nhóm, luồng): (bận, tổng)};
       không đọc được → None (dùng GetSystemTimes như cũ — có thể chỉ thấy 1 nhóm = 1 CPU)."""
    import struct
    k = ctypes.windll.kernel32; nt = ctypes.windll.ntdll
    k.GetActiveProcessorGroupCount.restype = ctypes.c_ushort; nt.NtQuerySystemInformationEx.restype = ctypes.c_long
    out = {}
    for g in range(max(1, min(64, int(k.GetActiveProcessorGroupCount() or 1)))):
        buf = ctypes.create_string_buffer(48 * 64); ret = ctypes.c_ulong(0); gi = ctypes.c_ushort(g)
        if nt.NtQuerySystemInformationEx(8, ctypes.byref(gi), 2, buf, 48 * 64, ctypes.byref(ret)) != 0: return None   # 8 = SystemProcessorPerformanceInformation
        raw = buf.raw
        for i in range(min(64, ret.value // 48)):
            idle, kern, user = struct.unpack_from("<qqq", raw, 48 * i)
            out[(g, i)] = (kern + user - idle, kern + user)
    return out or None
def _cpu_pct(dt=1.0):
    """% CPU thật của cả máy chủ (đo dt giây). Không đo được → 0 (không chặn). 28/11h: cộng đủ mọi nhóm CPU (máy 2 CPU)."""
    if os.name != "nt": return 0.0
    try:
        a = _cpu_groups()
        if a:
            time.sleep(dt); b = _cpu_groups()
            if b:
                bu = sum(b[x][0] - a[x][0] for x in b if x in a); to = sum(b[x][1] - a[x][1] for x in b if x in a)
                if to > 0: return max(0.0, min(100.0, 100.0 * bu / to))
    except Exception: pass
    try:
        class FT(ctypes.Structure): _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]
        def get():
            i, k, u = FT(), FT(), FT(); ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
            return [(x.hi << 32) | x.lo for x in (i, k, u)]
        a = get(); time.sleep(dt); b = get()
        tot = (b[1] - a[1]) + (b[2] - a[2])                      # thời gian nhân (kernel) đã gồm thời gian rảnh
        return max(0.0, min(100.0, 100.0 * (1 - (b[0] - a[0]) / tot))) if tot > 0 else 0.0
    except Exception: return 0.0
def _boot_take(key, prio=None, maxwait=None, par=None):
    """Chờ tới lượt được bật 1 máy (xem trên). Trả số giây đã chờ. maxwait (16/11e): chờ quá chừng đó giây → None (KHÔNG giữ lượt).
       17/11f: par = số suất riêng của đợt bật hàng loạt · đang chờ mà khách mở đúng máy này (_prio_ask) → thành việc ưu tiên ngay."""
    prio0 = PRIO if prio is None else prio
    t0 = time.time(); said = t0 - 55                       # chờ quá 5 giây mới báo, sau đó 1 phút / lần
    while True:
        if maxwait is not None and time.time() - t0 > maxwait: return None
        prio = prio0 or _prio_on(key)
        cap = (par or BOOT_PAR) + (1 if prio else 0); gap = BOOT_GAP / 2 if prio else BOOT_GAP
        late = time.time() - t0 > BOOT_MAXWAIT
        hot = 0.0 if late or prio else _cpu_pct()           # khách đang chờ → không chờ CPU dịu (chỉ giới hạn số máy + giãn cách)
        if par and not prio and hot < 60: gap = BOOT_GAP / 2        # đợt bật hàng loạt lúc máy chủ còn rảnh → giãn cách một nửa
        why = ""
        try:
            with _Lock("bootslot", wait=60):
                d = _bs_load(); now = time.time()
                d["slots"] = {k: t for k, t in d["slots"].items() if now - t < BOOT_HOLD and k != key}
                if late or (len(d["slots"]) < cap and now - d["last"] >= gap and (prio or hot < BOOT_CPU)):
                    d["slots"][key] = now; d["last"] = now; _bs_save(d); return now - t0
                why = (f"{len(d['slots'])} máy đang khởi động" if len(d["slots"]) >= cap else
                       f"CPU đang {hot:.0f}%" if hot >= BOOT_CPU else f"giãn cách {gap:.0f} giây giữa 2 lần bật")
        except RuntimeError:
            if late: return time.time() - t0
        if time.time() - said > 60:
            print(f"   (chờ lượt bật {key}: {why or 'đang bận'} — giãn cách để máy chủ không quá tải)", flush=True); said = time.time()
        time.sleep(2)
_PRE = set()                                   # 16/11e: máy đã xin lượt bật TRƯỚC khi tắt (start_phone dùng luôn lượt đó)
PRE_CLONE_S = 600                              # 16/11e: MuMu đang nhân bản máy mẫu → máy khách (vẫn chạy) chờ tối đa chừng này giây rồi mới tắt
def _boot_touch(key):
    """Đã có lượt (xin trước khi tắt) → tính lại giờ giữ lượt từ lúc bật thật."""
    try:
        with _Lock("bootslot", wait=60):
            d = _bs_load(); now = time.time(); d["slots"][str(key)] = now; d["last"] = max(d["last"], now); _bs_save(d)
    except Exception: pass
def _pre_release():
    for k in list(_PRE): _PRE.discard(k); _boot_done(k)
def _pre_slot(p, prio=None, maxwait=None):
    """16/11e: máy ĐANG CHẠY sắp bị tắt để bật lại → xin lượt bật NGAY BÂY GIỜ (máy vẫn chạy, khách vẫn dùng trong lúc chờ),
       có lượt rồi mới tắt → bật liền sau khi tắt. Trước: tắt trước rồi mới xếp hàng → máy nằm TẮT cả lúc chờ (máy chủ bận: nhiều phút).
       MuMu đang nhân bản máy mẫu → chờ xong rồi mới xin lượt (tắt lúc đó thì lệnh bật phải chờ nhân bản xong).
       False = chờ quá maxwait giây mà chưa có lượt (KHÔNG tắt máy)."""
    nm = p["name"]
    try: on = is_running(nm, p)
    except Exception: on = False
    if not on: return True                                 # máy đang tắt sẵn → start_phone xin lượt như cũ
    t0 = time.time()
    if EMU == "mumu":
        while _long_busy() and time.time() - t0 < min(PRE_CLONE_S, maxwait if maxwait is not None else PRE_CLONE_S): time.sleep(2)
    w = _boot_take(nm, prio, None if maxwait is None else max(1.0, maxwait - (time.time() - t0)))
    if w is None: return False
    if not _PRE: atexit.register(_pre_release)
    _PRE.add(nm); return True
def _boot_done(key):
    """Máy đã lên (hoặc bật lỗi) → trả suất khởi động cho máy khác."""
    _prio_clear(key)
    try:
        with _Lock("bootslot", wait=60):
            d = _bs_load()
            if d["slots"].pop(str(key), None) is not None: _bs_save(d)
    except Exception: pass
def _boot_short(key):
    """17/11f: lệnh bật KHÔNG chờ Android lên (start — cloudphoned tự bật lại máy tắt ngoài ý muốn) không bao giờ trả suất sớm → mỗi máy
       giữ suất đủ BOOT_HOLD_S (150 giây), đợt bật sau khi máy chủ khởi động lại chậm hẳn. Giờ: suất của lệnh đó tự hết sau BOOT_NOWAIT_S giây."""
    try:
        with _Lock("bootslot", wait=60):
            d = _bs_load(); k = str(key)
            if k in d["slots"]:
                d["slots"][k] = min(d["slots"][k], time.time() - max(0.0, BOOT_HOLD - BOOT_NOWAIT_S)); _bs_save(d)
    except Exception: pass
def start_phone(p, guard=None, par=None):
    """guard (16/11b, chỉ wake dùng): hàm kiểm "có nên thôi không bật nữa" gọi SAU khi chờ tới lượt — trả True thì trả suất, trả None.
       par (17/11f): số suất của đợt bật hàng loạt (boot1)."""
    took = False
    try: on = is_running(p["name"], p)
    except Exception: on = False
    if not on:
        if p["name"] in _PRE: _PRE.discard(p["name"]); _boot_touch(p["name"])     # 16/11e: đã xin lượt trước khi tắt
        else: _boot_take(p["name"], par=par)
        took = True                                       # máy đang chạy sẵn → không giành suất của máy khác
    if guard is not None and not on and guard():
        if took: _boot_done(p["name"])
        return None
    r = memu_start(IDX(p)); adb_connect(p["port"])
    if not _start_failed(r): set_hold(p["name"], False)
    elif took: _boot_done(p["name"])
    return r
def cmd_start(a):
    st, p = _need(a.name); r = start_phone(p)
    if _start_failed(r): print("❌ MEmu không bật được máy:", ((r.stdout or "") + (r.stderr or "")).strip()[-200:]); sys.exit(5)
    _boot_short(a.name)                                   # 17/11f: lệnh này không chờ Android → suất tự hết sớm (không giữ đủ 150 giây)
    print("✅ Đã bật")
def _proc_image(pid):
    """Tên file chạy của tiến trình (VD MuMuVMMHeadless.exe); '' nếu tiến trình không còn / không đọc được."""
    if os.name != "nt": return ""
    try:
        k = ctypes.windll.kernel32; hp = k.OpenProcess(0x1000, False, int(pid))       # PROCESS_QUERY_LIMITED_INFORMATION
        if not hp: return ""
        try:
            buf = ctypes.create_unicode_buffer(520); sz = ctypes.c_ulong(520)
            return os.path.basename(buf.value) if k.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(sz)) else ""
        finally: k.CloseHandle(hp)
    except Exception: return ""
_VM_IMAGES = {"mumu": ("mumu",), "ld": ("dnplayer", "ldbox", "ld9box"), "memu": ("memu",)}   # chỉ tắt tiến trình CỦA giả lập (số PID có thể bị chương trình khác dùng lại)
def _vm_pids(idx):
    """PID máy ảo chạy ngầm + cửa sổ của ĐÚNG 1 máy (MuMu: info · LDPlayer: list2). MEmu không có → []."""
    out = []
    try:
        if EMU == "mumu":
            v = _mumu_info().get(int(idx)) or {}; out = [v.get("headless_pid"), v.get("pid")]
        elif EMU == "ld":
            for ln in (_ldrun(["list2"], 60).stdout or "").splitlines():
                q = ln.strip().split(",")
                if len(q) >= 7 and q[0].strip() == str(idx): out = [q[6], q[5]]       # pid máy ảo (Ld9BoxHeadless), pid cửa sổ (dnplayer)
    except Exception: pass
    return [int(x) for x in out if str(x).strip().isdigit() and int(x) > 0]
_MUMU_VM_IMAGES = ("mumuvmmheadless.exe", "mumunxdevice.exe", "mumuplayer.exe")
def mumu_cmd_match(cmdline, idx):
    """Hàm thuần (10/12k): dòng lệnh tiến trình có đúng thư mục máy MuMu số idx (VD …MuMuPlayerGlobal-12.0-10, không nhận -100)."""
    try: n = int(idx)
    except (TypeError, ValueError): return False
    return bool(re.search(r"MuMuPlayer[\w]*-\d+(?:\.\d+)?-%d(?![\d])" % n, str(cmdline or ""), re.I))
def _mumu_vm_cmd_pids(idx):
    """10/12k: [(pid, tên file)] tiến trình máy ảo MuMu của ĐÚNG máy idx tìm theo dòng lệnh (khi MuMu không báo PID)."""
    if os.name != "nt": return []
    txt = ""
    try:
        txt = subprocess.run(["wmic", "process", "where", "name like 'MuMu%'", "get", "ProcessId,Name,CommandLine", "/format:list"],
                             capture_output=True, text=True, timeout=40, creationflags=NOWIN).stdout or ""
    except Exception: txt = ""
    return mumu_wmic_pick(txt, idx)
def mumu_wmic_pick(txt, idx):
    """Hàm thuần (10/12k): đầu ra `wmic … /format:list` (có dòng trống giữa từng trường) → [(pid, tên file)] máy ảo MuMu số idx."""
    out, cur = [], {}
    def flush():
        im = str(cur.get("Name") or ""); pid = str(cur.get("ProcessId") or "").strip()
        if im.lower() in _MUMU_VM_IMAGES and pid.isdigit() and mumu_cmd_match(cur.get("CommandLine"), idx): out.append((int(pid), im))
    for ln in str(txt or "").splitlines():
        k, eq, val = ln.strip().partition("=")
        if not eq or k not in ("CommandLine", "Name", "ProcessId"): continue
        if k in cur: flush(); cur.clear()
        cur[k] = val.strip()
    if cur: flush()
    return out
def force_stop(p, graceful=True):
    """TẮT HẲN 1 máy: tắt bình thường trước; ~40 giây vẫn chạy (máy treo, giả lập không tắt được) → tắt cưỡng bức đúng tiến trình
       của máy đó (kiểm tên file chạy là của giả lập). Không đụng máy khác. Trả về (đã tắt?, cách tắt).
       graceful=False: nơi gọi vừa tắt bình thường rồi mà máy vẫn chạy → vào thẳng bước tắt cưỡng bức."""
    i = IDX(p)
    if i is None: return False, f"không thấy máy trong {EMU_NAME}"
    if not graceful: _stop_marks(str(i))                  # 16/11e: tắt thẳng bằng tiến trình → vẫn ghi dấu đang khởi động lại
    if graceful:
        memuc("stop", "-i", i, timeout=90)
        if not is_running(p["name"], p): return True, "tắt bình thường"
    killed = []
    pids = _vm_pids(i) + (sorted(_memu_front_pids(p["name"])) if EMU == "memu" else [])
    for pid in pids:
        im = _proc_image(pid)
        if im and any(k in im.lower() for k in _VM_IMAGES.get(EMU, ())):
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, creationflags=NOWIN); killed.append(f"{im} #{pid}")
    if not killed and EMU == "mumu":                       # 10/12k: MuMu không báo PID (mất dấu) → tìm đúng tiến trình theo tên thư mục máy trong dòng lệnh
        for pid, im in _mumu_vm_cmd_pids(i):
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, creationflags=NOWIN); killed.append(f"{im} #{pid}")
    how = "máy treo → tắt cưỡng bức " + (", ".join(killed) if killed else "(không thấy tiến trình của máy)")
    if not killed and EMU == "mumu":
        # 10/12k (win91 máy 16GB kẹt từ trưa): MuMu ghi máy "đang bật" mà KHÔNG còn tiến trình nào → lệnh tắt / bật đều không ăn.
        # Trạng thái kẹt nằm ở chương trình chính MuMuNxMain → mở lại nó (máy khách khác là tiến trình riêng, không tắt theo).
        time.sleep(3)
        if is_running(p["name"], p) and _mumu_main_fix("máy kẹt « đang bật » mà không có tiến trình"):
            how += " → đã mở lại chương trình chính MuMu"
            memuc("stop", "-i", i, timeout=60)
    for k in range(20):
        if k == 10: memuc("stop", "-i", i, timeout=60)        # giả lập vẫn ghi "đang chạy" → nhắc tắt lần nữa
        if not is_running(p["name"], p): return True, how
        time.sleep(2)
    return False, how
def cmd_restart(a):
    st, p = _need(a.name)
    _pre_slot(p)                                              # 16/11e: xin lượt bật trước (máy còn chạy) → tắt xong bật liền
    with _cycle():
        hard, force = _restart_body(a, p)
    if launcher_on(p["name"]): _bg_pctl("launcher", p["name"], "--guard", "--wait")   # 04/12e: lên xong → đúng màn CloudBlue Home ngay (không chờ lượt canh 2 phút)
    if p.get("proxy"): _proxy_later(p["name"])                   # 22/11: máy có 🌐 proxy → bật lại proxy ngay khi Android lên (không chờ vòng 5 phút)
    _gfx_later(p["name"])                                        # 03/12a: Android lên mà màn vẫn vẽ hỏng → tự tắt hẳn + bật lại
    _ao_later(p)                                                 # 01/01r8 · #158: Android lên → bật lại root theo app + tắt thật ADB ngay
    print("✅ Đã khởi động lại (máy treo — đã tắt hẳn rồi bật)" if hard else "✅ Đã ép khởi động lại" if force else "✅ Đã khởi động lại")
def _restart_body(a, p):
    _restart_mark(a.name); adb("disconnect", serial(p), timeout=15)
    force = bool(getattr(a, "force", False)); hard = False
    if force:                                                 # admin ÉP khởi động lại (máy treo): tắt hẳn rồi mới bật
        ok, how = force_stop(p); print(("   ✓ " if ok else "   ⚠ ") + how, flush=True)
        if not ok: print(f"❌ Chưa tắt được máy ({EMU_NAME} không trả lời) — đợi 1 phút rồi thử lại, hoặc ■ Tắt tất cả → ▶ Bật tất cả."); sys.exit(6)
    else:
        memuc("stop", "-i", IDX(p), timeout=120)
        # 16/11: khách / admin bấm "Khởi động lại" mà máy TREO (tắt êm không được) → trước đây máy vẫn chạy, lệnh bật không làm gì,
        # máy treo mãi tới khi admin ép. Chờ thêm 15 giây (máy chủ bận tắt chậm); vẫn chạy → tắt hẳn ĐÚNG máy đó rồi bật.
        t_w = time.time()
        while time.time() - t_w < 15 and is_running(a.name, p): time.sleep(3)
        if is_running(a.name, p):
            ok, how = force_stop(p, graceful=False); print(("   ✓ " if ok else "   ⚠ ") + how, flush=True)
            if not ok: print("❌ Chưa tắt được máy (máy đang treo) — đợi 1 phút rồi bấm khởi động lại lần nữa, hoặc báo hỗ trợ."); sys.exit(6)
            force = True                                      # vừa tắt cưỡng bức → bật lỗi thì thử lại 1 lần (như ép khởi động lại)
            hard = True
    time.sleep(3); r = start_phone(p)
    if _start_failed(r) and force:
        time.sleep(10); r = start_phone(p)                    # vừa tắt cưỡng bức: giả lập có thể cần vài giây mới bật lại được
    if _start_failed(r): print(f"❌ {EMU_NAME} không bật được máy:", ((r.stdout or "") + (r.stderr or "")).strip()[-200:]); sys.exit(5)
    return hard, force

def _ks_kick(p):
    """Máy ảo treo cứng (canh mãi adb không nối được): tắt hẳn rồi bật lại — như ép khởi động lại, KHÔNG chờ Android (lệnh gọi sẽ canh tiếp)."""
    nm = p["name"]; i = IDX(p)
    if i is None or _op_busy(i): return False              # lệnh khác đang tắt / bật máy này → không chen
    _pre_slot(p)
    with _cycle():
        _restart_mark(nm); adb("disconnect", serial(p), timeout=15)
        ok, how = force_stop(p); print(("     ✓ " if ok else "     ⚠ ") + how, flush=True)
        if not ok: return False
        time.sleep(3); r = start_phone(p)
        if r is None or _start_failed(r): time.sleep(10); r = start_phone(p)
    return not (r is None or _start_failed(r))
def cmd_ksfix(a):
    """16/11k2: SỔ KHOÁ Android (keystore) hỏng → máy sập / khởi động lại liên tục (màn đen, khách chờ mãi). Lệnh này CANH từng máy tới lúc
       adb nối được rồi kiểm + xoá file hỏng + khởi động lại Android, chờ lên lại.
         phonectl ksfix TÊN [TÊN …]   ·   phonectl ksfix --all (mọi máy khách đang chạy)
         --chi-kiem: chỉ báo, không sửa · --cho GIÂY: canh tối đa (mặc định 300) · --bat: máy đang tắt thì bật lên để kiểm
       17/11g: cùng lúc kiểm + sửa FILE HỆ THỐNG Android hỏng do máy chủ bị tắt ngang (roles.xml… rỗng → Android không bao giờ lên): đổi tên
       file hỏng, Android tự tạo lại, chờ máy lên. Dòng cuối "KSFIX: … hỏng N · đã sửa M" tính cả 2 loại."""
    if EMU == "ld": print("KSFIX: máy chủ LDPlayer (Android 9) không dùng sổ khoá kiểu mới — không cần kiểm."); return
    st = load(); names = list(a.names or [])
    if a.all: names = [str(p["name"]) for p in st["phones"] if str(p.get("name", "")).startswith(("cp_", "spare_"))]
    if not names: print("Cách dùng: phonectl ksfix TÊN_MÁY  ·  phonectl ksfix --all  (thêm --chi-kiem để chỉ kiểm, --cho GIÂY để canh lâu hơn)"); sys.exit(1)
    cho = max(10, int(getattr(a, "cho", 300) or 300)); fixing = not a.chi_kiem and (KS_FIX or BOOT_FIX)
    bfix = {}; bbad = {}                                    # 17/11g: tên máy → [file hệ thống vừa đổi tên] / [file hỏng chưa sửa]
    v = vms(); pend = {}; off = err = 0
    for nm in names:
        p = rec(nm, st)
        if not p: print(f"   - {nm}: không có trong danh sách máy chủ này"); continue
        try: on = is_running(nm, p, v)
        except Exception: on = False
        if not on:
            if fixing and (getattr(a, "bat", False) or (not a.all and not p.get("hold"))):
                print(f"   ▶ {nm}: máy đang tắt → bật lên để kiểm", flush=True)
                r = start_phone(p)
                if r is None or _start_failed(r): print(f"   ✗ {nm}: {EMU_NAME} không bật được máy"); err += 1; continue
            else:
                off += 1; print(f"   - {nm}: máy đang tắt / ngủ — bỏ qua (lần bật sau tự kiểm)"); continue
        pend[nm] = p
    n = len(pend); res = {}; bids = {}; t0 = time.time(); said = False; kicked = set(); nr = {}
    while pend and time.time() - t0 < cho:
        for nm, p in list(pend.items()):
            port = p["port"]; _adb_fresh(port)
            b0 = _BF_HIT.get(port, {}).get("n", 0)
            r = _ks_fix_now(port) if fixing else keystore_state(port)
            hb = _BF_HIT.get(port, {})
            if hb.get("n", 0) != b0: bfix[nm] = list(hb.get("last") or [])
            if r != "?" and (hb.get("bad") or hb.get("fail")): bbad[nm] = list(hb.get("bad") or []) + list(hb.get("fail") or [])
            if r == "?" and _ks_noroot(port):                 # adb nối được nhưng không có root (Android 15 / KernelSU) → không kiểm được, bỏ qua
                nr[nm] = nr.get(nm, 0) + 1
                if nr[nm] >= 2:
                    pend.pop(nm); res[nm] = "noroot"
                    print(f"   - {nm}: máy không cho máy chủ quyền root (Android 15 / KernelSU) — không kiểm được sổ khoá, bỏ qua", flush=True)
                continue
            if r == "?":
                # canh lâu mà adb chưa nối được lần nào → máy ảo treo cứng: tắt hẳn + bật lại 1 lần rồi canh tiếp (đầu lần khởi động adb nối được)
                if fixing and nm not in kicked and time.time() - t0 > min(90, cho / 2):
                    kicked.add(nm)
                    print(f"   ↻ {nm}: canh {int(time.time() - t0)} giây chưa nối được adb → tắt hẳn + bật lại máy ảo rồi canh tiếp", flush=True)
                    try: _ks_kick(p)
                    except SystemExit: pass
                    except Exception as e: print(f"     (bật lại lỗi: {e})", flush=True)
                continue
            res[nm] = r; pend.pop(nm)
            if r == "fixed":
                sz = _KS_SIZE.get(port)
                print(f"   🔑 {nm}: sổ khoá HỎNG" + (f" (file {sz} byte)" if sz else "") + " → đã xoá file hỏng, khởi động lại Android…", flush=True)
                _ks_event(nm, "lệnh ksfix", port); _restart_write(nm); bids[nm] = _boot_id(port); _ks_reboot(port)
            elif r == "bad":
                print(f"   ✗ {nm}: sổ khoá HỎNG" + (" (chạy lại không kèm --chi-kiem để sửa)" if not fixing else " — chưa xoá được file hỏng" if KS_FIX
                                                     else " (KS_FIX=0 → chỉ báo, không tự sửa)"), flush=True)
            else: print(f"   ✓ {nm}: sổ khoá " + ("tốt" if r == "ok" else "chưa có (bình thường)"), flush=True)
        if pend:
            if not said and time.time() - t0 > 8:
                said = True; print(f"   … còn {len(pend)} máy chưa nối được (đang khởi động / sập liên tục) — canh tối đa {cho} giây", flush=True)
            time.sleep(2)
    for nm, p in pend.items():
        err += 1; print(f"   ✗ {nm}: chưa kiểm được — {_KS_WHY.get(p['port'], 'adb chưa nối được máy')}", flush=True)
    fixed = [nm for nm, r in res.items() if r == "fixed"]; okf = 0
    if fixed:
        print(f"   Chờ {len(fixed)} máy vừa sửa lên lại (tối đa {BOOT_WAIT // 60} phút)…", flush=True)
        for nm in fixed:
            p = rec(nm) or {}; port = p.get("port")
            ok = bool(port) and _wait_reboot(nm, port, bids.get(nm, ""), p)
            k = keystore_state(port) if ok else "?"
            if ok and k != "bad":
                okf += 1; res[nm] = "fixed_ok"; print(f"   ✓ {nm}: Android đã lên lại, sổ khoá " + {"ok": "tốt", "none": "mới (tốt)", "?": "chưa kiểm lại được"}[k], flush=True)
                try: set_hold(nm, False)
                except Exception: pass
            else: print(f"   ✗ {nm}: " + ("sổ khoá VẪN HỎNG sau khi sửa" if ok else "Android chưa lên lại sau khi sửa — chống kẹt sẽ canh tiếp"), flush=True)
    # 17/11g: máy vừa đổi tên file hệ thống hỏng → Android tự khởi động tiếp: chờ lên (máy vừa sửa cả sổ khoá đã chờ ở trên)
    bok = set(); bno = set(); bw = [nm for nm in bfix if nm not in fixed]
    if bw:
        print(f"   Chờ {len(bw)} máy vừa sửa file hệ thống lên (tối đa {BOOT_WAIT // 60} phút)…", flush=True)
        for nm in bw:
            p = rec(nm) or {}; port = p.get("port")
            ok = bool(port) and _wait_android(nm, port, p, why="sau khi sửa file hệ thống")
            if ok:
                bok.add(nm); print(f"   ✓ {nm}: Android đã lên sau khi sửa file hệ thống", flush=True)
                try: set_hold(nm, False)
                except Exception: pass
            else:
                bno.add(nm); print(f"   ✗ {nm}: Android CHƯA lên sau khi sửa file hệ thống — xem vì sao: phonectl khammay {nm}", flush=True)
    def _rep_ok(nm):
        r = res.get(nm)
        if r in ("bad", "fixed"): return False                 # sổ khoá hỏng chưa xoá được / xoá rồi mà Android chưa lên lại
        if nm in bbad and nm not in bfix: return False         # file hệ thống hỏng chưa đổi tên (chỉ kiểm / đổi tên lỗi)
        if nm in bfix and r != "fixed_ok" and nm not in bok: return False
        return True
    broken = {nm for nm, r in res.items() if r in ("fixed", "fixed_ok", "bad")} | set(bfix) | set(bbad)
    repaired = {nm for nm in broken if _rep_ok(nm)}
    nnr = sum(1 for r in res.values() if r == "noroot"); nbf = len(set(bfix) | set(bbad))
    print(f"KSFIX: kiểm {n} máy đang chạy · hỏng {len(broken)} · đã sửa {len(repaired)} · lỗi {err + (len(fixed) - okf) + len(bno)}"
          + (f" · {off} máy tắt (bỏ qua)" if off else "") + (f" · {nnr} máy không có root cho máy chủ (bỏ qua)" if nnr else "")
          + (f" · trong đó file hệ thống hỏng {nbf}" if nbf else ""))
    if fixing and len(broken) > len(repaired): sys.exit(2)
    if fixing and err: sys.exit(3)

# ---------- 17/11g: KHÁM MÁY — vì sao máy không lên (chỉ ĐỌC) ----------
def _kh_tail(path, n=300000):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2); z = f.tell(); f.seek(max(0, z - n)); return f.read().decode("utf-8", "replace")
    except OSError: return ""
def _kh_host(i):
    """Dấu vết phía máy chủ của máy ảo MuMu số i (không cần adb): bước khởi động cuối Android báo về, mã lỗi VBox gần nhất, cỡ ổ dữ liệu."""
    out = []
    try:
        d = _vm_dir(i)
        if not d: return out
        st_ = re.findall(r"android_boot_status\W{1,8}([A-Za-z_]{3,40})", _kh_tail(os.path.join(d, "logs", "shell.log")))
        if st_:
            seq = []
            for x in st_[-40:]:
                if not seq or seq[-1] != x: seq.append(x)
            out.append("bước khởi động Android gần nhất (shell.log): " + " → ".join(seq[-4:]) + (f" · lặp lại {st_.count(st_[0])} vòng" if len(st_) > 8 and st_.count(st_[0]) > 2 else ""))
        ve = re.findall(r"VERR_[A-Z0-9_]{3,40}", _kh_tail(os.path.join(d, "logs", "VBox.log"), 120000))
        if ve: out.append("mã lỗi máy ảo gần nhất (VBox.log): " + ", ".join(dict.fromkeys(ve[-6:])))
        f = os.path.join(d, "data.vdi")
        if os.path.isfile(f): out.append(f"ổ dữ liệu máy: {os.path.getsize(f) / 2**20:.0f} MB")
        fr = shutil.disk_usage(d).free / 2**30
        if fr < 10: out.append(f"⚠ ổ đĩa máy chủ chỉ còn {fr:.1f} GB trống")
    except Exception: pass
    return out
def _kham_one(nm, p, v, inf):
    """Khám 1 máy → (mã, câu kết luận); in các dòng chi tiết. Chỉ đọc: không sửa, không tắt / bật gì."""
    i = IDX(p, v); port = p.get("port"); s_ = f"127.0.0.1:{port}"
    print(f"--- {nm} · máy số {i if i is not None else '?'} · cổng {port} · Android {p.get('android') or '?'}"
          + (" · đang NGỦ" if p.get("sleep") else " · đang GIỮ (khoá / tạm dừng)" if p.get("hold") else ""), flush=True)
    if i is None: return "MAT", f"{EMU_NAME} không còn máy tên này (máy \"ma\") — chạy lệnh A để xử lý"
    m = inf.get(i, {}) if isinstance(inf, dict) else {}
    ec = m.get("launch_err_code"); em = str(m.get("launch_err_msg") or "").strip()[:100]
    err_txt = f"{ec} {em}".strip() if ec not in (None, 0, "0", "") else ""
    if m:
        print(f"   {EMU_NAME}: tiến trình {'chạy' if m.get('is_process_started') else 'tắt'} · Android {'đã lên' if m.get('is_android_started') else 'chưa lên'}"
              + (f" · trạng thái {m.get('player_state')}" if m.get("player_state") else "") + (f" · lỗi lúc bật: {err_txt}" if err_txt else ""), flush=True)
    if not is_running(nm, p, v):
        return "TAT", "máy đang tắt" + (" (ngủ — khách mở là tự bật)" if p.get("sleep") else " (đang giữ / khoá)" if p.get("hold") else f" — bật: phonectl start {nm}")
    host = _kh_host(i) if EMU == "mumu" else []
    seen = _adb_fresh(port); up = booted(port)
    if up:
        return "OK", "Android ĐÃ LÊN — máy bình thường"
    if not seen:
        for x in host: print("   " + x, flush=True)
        return "ADB", ("máy ảo chạy nhưng adb KHÔNG nối được (Android không mở được cổng adb / máy ảo treo lúc bật)" + (f" · {EMU_NAME} báo {err_txt}" if err_txt else "")
                       + f" — thử: phonectl restart {nm} --force · vẫn vậy thì gửi Claude các dòng trên")
    try: upt = float(((adb("-s", s_, "shell", "cat /proc/uptime", timeout=10).stdout or "").split() or ["0"])[0])
    except Exception: upt = 0.0
    p1 = _ss_pid(port); time.sleep(8); p2 = _ss_pid(port)
    loop = bool(p1 and p2 and p1 != p2)
    sig = _bf_sig(port)
    ks = keystore_state(port)                                 # lệnh root CHỈ KIỂM (in dòng 📄 nếu file hệ thống hỏng)
    bad = list(_BF_HIT.get(port, {}).get("bad") or [])
    print(f"   adb nối được · Android CHƯA lên · máy ảo đã chạy {int(upt)} giây · giao diện (system_server) "
          + ("SẬP / bật lại liên tục" if loop else "chưa chạy" if not (p1 or p2) else "đang chạy") + f" · sổ khoá: "
          + {"ok": "tốt", "none": "chưa có (bình thường)", "bad": "HỎNG", "?": "chưa kiểm được (" + _KS_WHY.get(port, "?") + ")"}[ks], flush=True)
    if sig: print("   dấu hiệu sập: " + sig, flush=True)
    for x in host: print("   " + x, flush=True)
    if bad:
        return "FILE", ("file hệ thống Android HỎNG (" + ", ".join(x + ".xml" for x in bad) + ") do máy chủ bị tắt ngang → sửa (giữ dữ liệu khách): phonectl ksfix " + nm)
    if ks == "bad": return "KS", f"sổ khoá Android HỎNG → sửa: phonectl ksfix {nm}"
    mf = re.search(r"Missing <([a-z-]+)> in ", sig or "")
    if mf and ks == "?" and _ks_noroot(port):
        return "FILE", (f"file hệ thống Android HỎNG ({mf.group(1)}.xml) do máy chủ bị tắt ngang, nhưng máy không cho máy chủ quyền root (Android 15) "
                        "nên CHƯA tự sửa được — gửi Claude dòng này (dữ liệu khách còn nguyên trong ổ máy)")
    if sig: return "SAP", "Android SẬP lúc khởi động vì lý do chưa có cách tự sửa — gửi Claude dòng \"dấu hiệu sập\" ở trên (dữ liệu khách còn nguyên trong ổ máy)"
    if upt and upt < 240: return "DANGLEN", f"Android đang khởi động (máy ảo mới chạy {int(upt)} giây) — chờ thêm 2–3 phút"
    if ks == "?" and _ks_noroot(port):
        return "ROOT", "Android chưa lên; máy không cho máy chủ quyền root (Android 15) nên không kiểm sâu được" + (f" · {EMU_NAME} báo {err_txt}" if err_txt else "")
    return "CHUALEN", f"Android chưa lên sau {int(upt)} giây, không thấy dấu hiệu sập — thử: phonectl restart {nm} --force"
def cmd_khammay(a):
    """17/11g: VÌ SAO MÁY KHÔNG LÊN — chỉ ĐỌC (không sửa, không tắt / bật gì).
         phonectl khammay TÊN [TÊN …]   ·   phonectl khammay --all (mọi máy khách đang chạy mà Android chưa lên)
       Mỗi máy 1 dòng kết luận: KHAMMAY <tên>: [MÃ] <vì sao + làm gì>. MÃ: OK · TAT · MAT · ADB · FILE · KS · SAP · ROOT · DANGLEN · CHUALEN."""
    st = load(); v = vms(); names = list(dict.fromkeys(a.names or [])); inf = {}
    if EMU == "mumu":
        try: inf = _mumu_info()
        except Exception: inf = {}
    if a.all:
        for p in st["phones"]:
            nm = str(p.get("name", ""))
            if not nm.startswith(("cp_", "spare_")) or p.get("hold") or nm in names: continue
            try:
                if is_running(nm, p, v) and not booted(p["port"]): names.append(nm)
            except Exception: pass
        if not names: print("KHAMMAY: mọi máy khách đang chạy đều đã lên Android — không có máy nào cần khám."); return
    if not names: print("Cách dùng: phonectl khammay TÊN_MÁY [TÊN …]  ·  phonectl khammay --all"); sys.exit(1)
    out = {}
    for nm in names:
        p = rec(nm, st)
        if not p: print(f"--- {nm}: không có trong danh sách máy chủ này", flush=True); out[nm] = "KHONGCO"; continue
        try: code, txt = _kham_one(nm, p, v, inf)
        except Exception as e: code, txt = "LOI", f"khám lỗi: {e}"
        out[nm] = code
        print(f"KHAMMAY {nm}: [{code}] {txt}", flush=True)
    print("KHAMMAY xong: " + " · ".join(f"{k} {sum(1 for c in out.values() if c == k)}" for k in sorted(set(out.values()))), flush=True)

def cmd_waitboot(a):
    st, p = _need(a.name)
    if not is_running(a.name, p): start_phone(p)          # máy đang tắt (lần bật trước bị ngắt) → bật lại rồi mới chờ
    ok = wait_boot(a.name, p["port"], apps=not a.noapps)
    print("Android đã khởi động xong." if ok else "Chưa kết nối được, sẽ tự thử lại."); sys.exit(0 if ok else 5)

def cmd_renew(a):
    # 23/12a: GHI HẠN MỚI TRƯỚC — không hỏi giả lập. Bản cũ gọi _need() → IDX() → listvms (khoá memuc, chờ tới ~6 phút) RỒI MỚI ghi:
    # MuMu treo / lệnh khác giữ khoá memuc lâu (máy chủ quá tải 22/12: rootfix --all giữ khoá 46 phút, MuMuNxMain không trả lời) → lệnh
    # gia hạn chết trước khi ghi → web giữ « chờ cộng N ngày » hơn 1 ngày, cloudphoned cứ 15 giây chạy lại (khách đã trả tiền mà hạn
    # trên web không đổi). Giờ: đọc phones.json → ghi hạn → in RENEW_OK → gỡ dấu tạm dừng (renew_boot, KHÔNG hỏi giả lập — 23/12b) →
    # xong ngay; bật lại máy do lượt tự bật mỗi phút lo. cloudphoned đo bằng hạn trong file, thấy đã cộng thì chỉ ghi lên web, không cộng 2 lần.
    # Khoá riêng từng máy + so với hạn web (--base): 2 bản cloudphoned cùng gia hạn 1 máy → bản sau thấy hạn đã gồm lần này → KHÔNG cộng 2 lần.
    try: lk = _Lock("renew_" + re.sub(r"[^\w.-]", "_", str(a.name)), wait=90); lk.__enter__()
    except RuntimeError: print("❌ Đang có lệnh gia hạn khác cho máy này — thử lại sau."); sys.exit(3)
    try:
        st = load(); q = rec(a.name, st)
        if not q: print("Không có máy tên này."); sys.exit(1)
        cur = parse_dt(q["expires"]); wb = None
        if getattr(a, "base", ""):                           # hạn trên web muộn hơn hạn ghi trong máy chủ → cộng từ hạn trên web (khách không thiệt)
            try: wb = parse_dt(a.base)
            except Exception: wb = None
        add = datetime.timedelta(days=a.days)
        if wb is not None and cur >= wb + add - datetime.timedelta(minutes=5):
            base = cur                                       # hạn trong máy chủ ĐÃ gồm lần gia hạn này (lệnh trước / bản cloudphoned khác) → không cộng lại
            print(f"   (hạn trong máy chủ đã gồm lần gia hạn +{a.days} ngày này — không cộng lần 2)", flush=True)
        else:
            base = max(cur, now(), wb or cur) + add
            q["expires"] = base.isoformat(); save(st)
            if parse_dt(rec(a.name)["expires"]) != base: print("❌ Chưa ghi được hạn mới vào phones.json."); sys.exit(3)
    finally: lk.__exit__()
    print(f"🔄 '{a.name}' gia hạn +{a.days} ngày → hết hạn {fmt(base)}")
    print("RENEW_OK " + base.isoformat(), flush=True)
    renew_boot(a.name, q)

def renew_boot(name, q):
    """23/12a·b · SAU khi đã ghi hạn mới — KHÔNG hỏi giả lập (23/12a còn hỏi: giả lập treo / khoá memuc bị giữ → lệnh gia hạn treo thêm vài
       phút, cloudphoned chỉ báo hạn mới lên web khi lệnh xong → khách vẫn thấy « chờ gia hạn »). Máy đang ngủ → để ngủ (khách mở là bật).
       Máy bị giữ tắt (tạm dừng lúc hết hạn) → gỡ dấu giữ → lượt tự bật máy (bootall, bảng gọi mỗi phút) bật lại như mọi máy còn hạn.
       Máy đang chạy / tắt ngoài ý muốn → không làm gì (bootall cũng tự bật máy còn hạn đang tắt)."""
    if _asleep(q): return "ngu"
    if not q.get("hold"): return "khonggiu"
    try: set_hold(name, False)
    except Exception as e:
        print(f"   (hạn mới ĐÃ ghi; chưa gỡ được dấu tạm dừng: {type(e).__name__}: {str(e)[:160]} — lần gia hạn / bật tay sau sẽ gỡ)", flush=True)
        return "loi"
    print("   (gỡ dấu tạm dừng → lượt tự bật máy mỗi phút sẽ bật lại máy này)", flush=True)
    return "gohold"

def cmd_resize(a):
    st, p = _need(a.name)
    ram = a.ram if a.ram > 0 else float(p["ram"]); cpu = a.cpu if a.cpu > 0 else float(p["cpu"])
    tot, av = mem(); av -= _sleep_ram(st)
    if ram > float(p["ram"]) and av - (ram - float(p["ram"])) < RESERVE: print("LỖI: RAM Windows không đủ để nâng."); sys.exit(4)
    _pre_slot(p)                                              # 16/11e
    with _cycle():
        _restart_mark(p.get("name")); adb("disconnect", serial(p), timeout=15); memuc("stop", "-i", IDX(p), timeout=120); time.sleep(3)
        configure(IDX(p), ram, cpu, p.get("res", "720x1280"), p.get("dpi"))
        fl = _fails()
        if fl.pop(a.name, None) is not None: _fails_put(fl)      # cấu hình mới → bỏ lịch "tạm không bật" do lỗi bật với cấu hình cũ
        start_phone(p)
    wait_boot(a.name, p["port"], apps=False)
    st = load(); q = rec(a.name, st); q["ram"], q["cpu"] = ram, cpu; save(st)
    print(f"⬆️ '{a.name}' → {ram:g}GB RAM · {cpu:g} nhân")

# ---------- KIỂM / SỬA RAM + NHÂN THẬT của máy khách (lỗi 09/11: gói 16GB · 8 nhân mà Android chỉ thấy ~6GB) ----------
def _live_hw(p):
    """RAM (GB) + số nhân Android ĐANG THẤY (máy phải chạy) → (gb, nhân); không hỏi được → (None, None)."""
    s = serial(p)
    try:
        if (adb("-s", s, "get-state", timeout=10).stdout or "").strip() != "device": adb_connect(p["port"])
        out = adb("-s", s, "shell", "head -1 /proc/meminfo; nproc", timeout=15).stdout or ""
    except Exception:
        return None, None
    m = re.search(r"MemTotal:\s*(\d+)\s*kB", out); n = re.search(r"^\s*(\d+)\s*$", out, re.M)
    return (int(m.group(1)) / 1048576 if m else None), (int(n.group(1)) if n else None)

def _hw_row(p, v):
    """Kiểm 1 máy: gói đã bán · giả lập đang đặt · Android đang thấy → dict (bad = danh sách chỗ sai)."""
    want_r, want_c = float(p["ram"]), int(round(float(p["cpu"])))
    cap_r, cap_c = min(want_r, MAX_RAM), max(1, min(want_c, MAX_CPU))
    i = IDX(p, v)
    r = {"idx": i, "want": (want_r, want_c), "cap": (cap_r, cap_c), "set": (None, None), "live": (None, None), "run": False, "bad": [], "fix": False}
    if i is None: r["bad"].append("không thấy máy trong giả lập"); return r
    r["run"] = bool(v[i]["running"])
    if EMU == "mumu":
        allk = _mumu_all(i); c, m, _mode = _mumu_hw_eff(allk); r["set"] = (m, c)
        if c is None or m is None: r["bad"].append("không đọc được cài đặt MuMu")
        elif not _mumu_hw_ok(allk, cap_c, cap_r): r["bad"].append(f"MuMu đang đặt {m:g}GB · {int(c)} nhân"); r["fix"] = True
    if r["run"]:
        gb, n = _live_hw(p); r["live"] = (gb, n)
        if gb is not None and gb < cap_r * 0.9: r["bad"].append(f"Android chỉ thấy {gb:.1f}GB"); r["fix"] = True
        if n is not None and n < cap_c: r["bad"].append(f"Android chỉ thấy {n} nhân"); r["fix"] = True
    if (cap_r, cap_c) != (want_r, want_c): r["bad"].append(f"trần máy chủ chỉ cho {cap_r:g}GB · {cap_c} nhân")
    return r

def _hw_cap_warn():
    if EMU == "mumu" and (MAX_RAM < 16 or MAX_CPU < 32):
        print(f"⚠ Trần 1 máy đang là {MAX_RAM:g}GB · {MAX_CPU} nhân — THẤP hơn mức web bán cho MuMu (Android 12/15: 16GB · 32 nhân)\n"
              "  → máy gói lớn bị cắt bớt. Sửa trước:  python phonectl.py setconf MEMU_MAX_RAM=16 MEMU_MAX_CPU=32", flush=True)
        return True
    return False

def cmd_ramcheck(a):
    st = load(); v = vms()
    print(f"{EMU_NAME} · trần 1 máy: {MAX_RAM:g}GB · {MAX_CPU} nhân (MEMU_MAX_RAM / MEMU_MAX_CPU trong cloudphone.conf)", flush=True)
    _hw_cap_warn()
    bad, capped = [], []
    for p in sorted(st["phones"], key=lambda x: x["name"]):
        r = _hw_row(p, v)
        sm, sc = r["set"]; lg, ln = r["live"]
        s_txt = f"{sm:g}GB/{int(sc)}" if sm is not None and sc is not None else "—"
        l_txt = f"{lg:.1f}GB/{ln}" if lg is not None and ln is not None else ("(đang tắt)" if not r["run"] else "?")
        print(f"{'✗' if r['bad'] else '✓'} {p['name']:<15} #{'?' if r['idx'] is None else r['idx']:<3} gói {r['want'][0]:g}GB/{r['want'][1]}"
              f" · giả lập {s_txt} · Android {l_txt}" + (f"  ← {'; '.join(r['bad'])}" if r["bad"] else ""), flush=True)
        if r["fix"]: bad.append(p["name"])
        elif r["bad"] and r["cap"] != r["want"]: capped.append(p["name"])
    print(f"\n{len(st['phones'])} máy · {len(bad)} máy cần sửa RAM/CPU" + (f": {' '.join(bad)}" if bad else "")
          + (f" · {len(capped)} máy bị trần máy chủ cắt" if capped else ""))
    if bad: print("→ Sửa (máy đang chạy tự tắt + bật lại ~1–2 phút):  python phonectl.py ramfix --all   ·   1 máy:  python phonectl.py ramfix TÊN")

def cmd_ramfix(a):
    if EMU != "mumu": print("ramfix chỉ dùng cho máy chủ MuMu (LDPlayer / MEmu: dùng resize)."); sys.exit(1)
    st = load(); names = [p["name"] for p in st["phones"]] if a.all else list(a.names)
    if not names: print("Cách dùng: python phonectl.py ramfix TÊN [TÊN…]   hoặc   python phonectl.py ramfix --all"); sys.exit(1)
    capw = _hw_cap_warn(); ok_n = fail_n = skip_n = 0
    for name in names:
        p = rec(name)
        if not p: print(f"✗ {name}: không có trong danh sách máy của máy chủ này", flush=True); fail_n += 1; continue
        r = _hw_row(p, vms())
        if r["idx"] is None: print(f"✗ {name}: không thấy trong MuMu", flush=True); fail_n += 1; continue
        if not r["fix"]:
            skip_n += 1
            if not a.all: print(f"✓ {name}: đã đúng {r['cap'][0]:g}GB · {r['cap'][1]} nhân" + (" (trần máy chủ cắt bớt — xem cảnh báo trên)" if r["cap"] != r["want"] else ""), flush=True)
            continue
        i = r["idx"]; m, c = r["cap"]; was = r["run"]
        print(f"→ {name} (#{i}): {'; '.join(r['bad'])} → đặt {m:g}GB · {c} nhân{' (tắt máy…)' if was else ''}", flush=True)
        if was: _pre_slot(p)                                     # 16/11e
        with _cycle():
            if was:
                adb("disconnect", serial(p), timeout=15); memuc("stop", "-i", i, timeout=120); time.sleep(3)
            ok, msg = _mumu_hw(str(i), c, m)
            if not ok and was:                                   # máy bị bật lại giữa chừng (vòng tự bật của cloudphoned) → tắt lại, thử lần nữa
                memuc("stop", "-i", i, timeout=120); time.sleep(3); ok, msg = _mumu_hw(str(i), c, m)
            print(f"   {'✓' if ok else '✗'} {msg}", flush=True)
            if was: start_phone(p)
        if was:
            wait_boot(name, p["port"], apps=False)
            gb, n = _live_hw(p)
            good = gb is not None and gb >= m * 0.9 and (n is None or n >= c)
            print(f"   {'✓' if good else '✗'} Android đang thấy: {'?' if gb is None else f'{gb:.1f}GB'} · {'?' if n is None else n} nhân", flush=True)
            ok = ok and good
        else:
            print("   (máy đang tắt — lần bật sau chạy cấu hình mới)", flush=True)
        if ok: ok_n += 1
        else: fail_n += 1
    print(f"\nXong: sửa được {ok_n} · lỗi {fail_n} · đã đúng sẵn {skip_n}" + (" · nhớ sửa trần máy chủ (cảnh báo ở trên)" if capw else ""))
    if fail_n: sys.exit(2)

def cmd_reconfig(a):
    st, p = _need(a.name)
    res = a.res or p.get("res") or "720x1280"; fps = clamp_fps(a.fps or p.get("fps", 30)); dpi = auto_dpi(res)
    _pre_slot(p)                                              # 16/11e
    with _cycle():
        _restart_mark(p.get("name")); adb("disconnect", serial(p), timeout=15); memuc("stop", "-i", IDX(p), timeout=120); time.sleep(3)
        configure(IDX(p), p["ram"], p["cpu"], res, dpi)
        if EMU == "mumu": _FPS_FORCE[int(IDX(p))] = fps    # 16/11: trước đây đổi FPS chỉ ghi vào danh sách, máy vẫn chạy FPS cũ → ghi lúc bật (start)
        elif EMU == "memu": memuc("setconfigex", "-i", IDX(p), "fps", fps, timeout=60)
        start_phone(p)
    ok = wait_boot(a.name, p["port"], apps=False)
    st = load(); q = rec(a.name, st); q["res"], q["fps"], q["dpi"] = res, fps, dpi; save(st)
    print(f"✅ '{a.name}' → {res} · {fps} FPS" + ("" if ok else " (đang kết nối lại)"))

def liveres_dpi(res, cur_txt="", sw=None):
    """14/12e · Tính mật độ DPI hợp lý khi đổi độ phân giải nóng (vd nâng 2K 1440x2560):
    giữ đúng độ rộng dp (HOME_SW=450 khi máy có CloudBlue Home / cb_dpi_default, hoặc dp khách đang dùng)
    thay vì ép trần 640 dpi (4x xxxhdpi) gây phóng to form chữ / EditText / WebView trong game."""
    w, h = (int(x) for x in str(res).split("x", 1))
    short = min(w, h)
    if short <= 0:
        return 320
    if sw is not None and int(sw) >= 240:
        return max(120, min(640, round(short * 160 / int(sw))))
    cur_sw = 0
    has_cbd = False
    if cur_txt:
        m_cbd = re.search(r"CBD=(\d{2,3})", cur_txt)
        if m_cbd and 120 <= int(m_cbd.group(1)) <= 640:
            has_cbd = True
        sz = {k: (int(a), int(b)) for k, a, b in re.findall(r"(Physical|Override) size:\s*(\d+)x(\d+)", cur_txt)}
        dn = {k: int(v) for k, v in re.findall(r"(Physical|Override) density:\s*(\d+)", cur_txt)}
        cw, ch = sz.get("Override") or sz.get("Physical") or (0, 0)
        cd = dn.get("Override") or dn.get("Physical") or 0
        cshort = min(cw, ch)
        if cshort > 0 and cd > 0:
            s_calc = round(cshort * 160 / cd)
            if 300 <= s_calc <= 650:
                cur_sw = s_calc
    if cur_sw:
        return max(120, min(640, round(short * 160 / cur_sw)))
    if (has_cbd or HOME_SW) and HOME_SW:
        return max(120, min(640, round(short * 160 / HOME_SW)))
    return auto_dpi(res)


def parse_webview_info(out):
    """14/12e · Đọc đầu ra `dumpsys webviewupdate` → {'cur_pkg', 'cur_ver', 'cur_major', 'old', 'valid': [(pkg, ver, major, code), ...]}."""
    s = out or ""
    cur_pkg = cur_ver = ""
    cur_major = 0
    m = re.search(r"Current WebView package\s*\([^)]*\):\s*\(([^,\s]+)\s*,\s*([^)]+)\)", s)
    if m:
        cur_pkg = m.group(1).strip()
        cur_ver = m.group(2).strip()
        mm = re.match(r"(\d+)", cur_ver)
        if mm:
            cur_major = int(mm.group(1))
    valid = []
    for pkg, ver, code in re.findall(
        r"Valid package\s+([A-Za-z0-9_.]+)\s+\(versionName:\s*([^,\s)]+),\s*versionCode:\s*(\d+)", s
    ):
        mm = re.match(r"(\d+)", ver)
        maj = int(mm.group(1)) if mm else 0
        valid.append((pkg, ver, maj, int(code)))
    return {
        "cur_pkg": cur_pkg,
        "cur_ver": cur_ver,
        "cur_major": cur_major,
        "old": bool(0 < cur_major < 115),
        "valid": valid,
    }


def pick_best_webview(info):
    """14/12e · Chọn gói WebView hợp lệ mới nhất (chỉ đổi khi có gói mới hơn hẳn gói đang chạy)."""
    if not isinstance(info, dict):
        return ""
    valid = info.get("valid") or []
    cur_pkg = info.get("cur_pkg") or ""
    cur_maj = int(info.get("cur_major") or 0)
    if not valid:
        return ""
    pref = {"com.google.android.webview": 2, "com.android.chrome": 1}
    best = max(valid, key=lambda x: (x[2], pref.get(x[0], 0), x[3]))
    if best[0] != cur_pkg and (best[2] > cur_maj or (best[2] == cur_maj and pref.get(best[0], 0) > pref.get(cur_pkg, 0))):
        return best[0]
    return ""


def cmd_liveres(a):
    st, p = _need(a.name)
    if not re.match(r"^\d{3,4}x\d{3,4}$", a.res): print("LỖI: --res phải dạng 720x1280."); sys.exit(1)
    s_ = serial(p)
    cur_txt = (adb("-s", s_, "shell", "wm size; wm density; echo CBD=$(settings get global cb_dpi_default 2>/dev/null)", timeout=20).stdout or "")
    dpi = liveres_dpi(a.res, cur_txt)
    adb("-s", s_, "shell", f"wm size {a.res}; wm density {dpi}; settings put global cb_dpi_default {dpi}; settings put system font_scale 1.0", timeout=25)
    p["res"], p["dpi"] = a.res, dpi; save(st); print(f"✅ '{a.name}' → {a.res} (dpi {dpi}, font_scale 1.0) — không khởi động lại")


def cmd_formfix(a):
    """14/12e · Sửa lỗi game phóng to form chữ / không nhập được trên Cloud Phone:
    đặt font_scale=1.0 · tính lại mật độ DPI chuẩn theo cỡ màn hiện tại · cập nhật cb_dpi_default · chuyển sang WebView mới nhất nếu có."""
    st = load()
    names = list(a.names or ()) or ([p["name"] for p in st["phones"]] if a.all else [])
    if not names:
        print("Cách dùng: phonectl formfix TÊN [TÊN…] | --all", flush=True); return
    for nm in names:
        p = rec(nm, st)
        if not p: continue
        s_ = serial(p)
        o = adb("-s", s_, "shell", "wm size; wm density; echo CBD=$(settings get global cb_dpi_default 2>/dev/null); echo FS=$(settings get system font_scale 2>/dev/null); dumpsys webviewupdate 2>/dev/null | head -n 40", timeout=25).stdout or ""
        sz = {k: (int(x), int(y)) for k, x, y in re.findall(r"(Physical|Override) size:\s*(\d+)x(\d+)", o)}
        w, h = sz.get("Override") or sz.get("Physical") or (720, 1280)
        dpi = liveres_dpi(f"{w}x{h}", "", sw=HOME_SW or 450)
        wv = parse_webview_info(o)
        best_wv = pick_best_webview(wv)
        cmds = [f"wm density {dpi}", f"settings put global cb_dpi_default {dpi}", "settings put system font_scale 1.0"]
        if best_wv:
            cmds.append(f"cmd webviewupdate set-webview-implementation {best_wv}")
        adb("-s", s_, "shell", "; ".join(cmds), timeout=25)
        note = f"dpi={dpi}, font_scale=1.0"
        if best_wv: note += f", webview→{best_wv}"
        elif wv.get("old"): note += f", webview cũ ({wv['cur_pkg']} {wv['cur_ver']} — nên cập nhật Android System WebView trên CH Play)"
        print(f"FORMFIX {nm}: ✅ {w}x{h} ({note})", flush=True)

def cmd_connect_all(a):
    st = load(); v = vms()
    held = _bs_load()["slots"]
    for p in st["phones"]:
        if p["name"] in held and booted(p["port"]): _boot_done(p["name"])
    online = {l.split()[0] for l in (adb("devices", timeout=20).stdout or "").splitlines()[1:] if l.strip().endswith("device")}
    n = 0
    for p in st["phones"]:
        if serial(p) in online or not is_running(p["name"], p, v): continue
        adb_connect(p["port"]); n += 1; print("🔌 nối lại", p["name"], serial(p))
    if n == 0: print("Tất cả máy đã kết nối.")
    if HIDE:
        for p in st["phones"]:
            if is_running(p["name"], p, v):
                try: hide_window(p["name"])
                except Exception: pass

def cmd_reap(a):
    st = load(); n = 0
    for p in list(st["phones"]):
        exp = parse_dt(p["expires"])
        if exp + datetime.timedelta(minutes=GRACE_MIN) < now():
            a.name = p["name"]; cmd_delete(a); n += 1
        elif exp < now() and is_running(p["name"], p):
            memuc("stop", "-i", IDX(p), timeout=120); print(f"⏸  Hết hạn → tạm dừng '{p['name']}'")
    print(f"Xong. Đã xoá {n} máy.")

def cmd_preinstall(a):
    st = load(); v = vms()
    for p in st["phones"]:
        if (a.all and is_running(p["name"], p, v)) or p["name"] == a.name:
            adb_connect(p["port"]); preinstall(p["name"], p["port"], a.force); grant_perms(p["name"])

def cmd_perms(a):
    v = vms()
    for p in load()["phones"]:
        if is_running(p["name"], p, v): grant_perms(p["name"])


def cmd_lite(a):
    """10/12f · MÁY NHẸ 2: tắt app hệ thống không cần thiết trên máy ảo đang chạy (chỉ giữ CH Play + Chrome).
       phonectl lite [TÊN …] [--all] [--dry] [--undo] [--force]"""
    want = set(a.names or [])
    if not want and not a.all:
        print("Cách dùng: phonectl lite TÊN [TÊN…] | --all [--dry | --undo | --force]", flush=True); return
    v = vms(); n = 0
    for p in load()["phones"]:
        nm = p["name"]
        if p.get("kind") in ("gpu", "real"): continue
        if not ((a.all or nm in want) and is_running(nm, p, v)): continue
        n += 1
        adb_connect(p["port"])
        s_ = f"127.0.0.1:{p['port']}"
        try:
            if a.dry:
                o = (adb("-s", s_, "shell",
                         "echo ---SYS; pm list packages -s -e 2>/dev/null; "
                         "echo ---FOC; dumpsys window 2>/dev/null | grep -m1 mCurrentFocus; "
                         "echo ---CHR; pm list packages -e com.android.chrome 2>/dev/null", timeout=40).stdout or "")
                sec, parts = None, {"SYS": [], "FOC": [], "CHR": []}
                for ln in o.splitlines():
                    t = ln.strip()
                    if t in ("---SYS", "---FOC", "---CHR"): sec = t[3:]; continue
                    if sec and t: parts[sec].append(t)
                chrome_on = any(x == "package:com.android.chrome" for x in parts["CHR"])
                pkgs = lite2_plan(parts["SYS"], focus=" ".join(parts["FOC"]), chrome_on=chrome_on)
                print(f"LITE {nm} (dry): sẽ tắt {len(pkgs)} app" + (": " + ", ".join(pkgs) if pkgs else ""), flush=True)
            elif a.undo:
                undo_sh = ("for p in $(cat /data/local/tmp/.cb_lite2 2>/dev/null); do "
                           "pm enable --user 0 $p >/dev/null 2>&1 && echo ON=$p; done; "
                           "rm -f /data/local/tmp/.cb_lite2 /data/local/tmp/.br_lite2; "
                           "touch /data/local/tmp/.br_lite2_off")
                o = adb("-s", s_, "shell", undo_sh, timeout=90).stdout or ""
                back = list(dict.fromkeys(ln.strip()[3:] for ln in o.splitlines() if ln.strip().startswith("ON=")))
                print(f"LITE {nm} (undo): đã bật lại {len(back)} app" + (": " + ", ".join(back) if back else ""), flush=True)
            else:
                pre = "rm -f /data/local/tmp/.br_lite2 /data/local/tmp/.br_lite2_off; " if a.force else ""
                o = adb("-s", s_, "shell", pre + LITE2_SH + "; echo ---CB; cat /data/local/tmp/.cb_lite2 2>/dev/null", timeout=120).stdout or ""
                tail = o.split("---CB", 1)[1] if "---CB" in o else ""
                pkgs = list(dict.fromkeys(ln.strip() for ln in tail.splitlines() if ln.strip()))
                print(f"LITE {nm}: đã tắt {len(pkgs)} app" + (": " + ", ".join(pkgs) if pkgs else ""), flush=True)
        except Exception as e:
            print(f"   ⚠ {nm}: lite lỗi: {type(e).__name__}: {e}", flush=True)
    if not n:
        print("LITE: không có máy ảo đang chạy nào khớp.", flush=True)


def _ao_wait(name):
    """01/01r8 · #158 · Lệnh nền sau khởi động lại / mở máy ngủ: chờ Android lên → bật lại root theo app + tắt thật ADB ngay."""
    p0 = rec(name)
    if not p0: return False
    port = p0["port"]
    t0 = time.time()
    while time.time() - t0 < BOOT_WAIT and not booted(port):
        adb_connect(port); time.sleep(4)
    if not booted(port): return False
    android_ready(port, 60); time.sleep(5)
    if p0.get("root_on"):
        try: _root_keep({"name": name}, port)
        except Exception: pass
    if EMU == "mumu" and CAO_ON:
        try:
            o = adb("-s", f"127.0.0.1:{port}", "shell", CAO_ASK_SH, timeout=20).stdout or ""
            cao_tick(name, port, o, boot=True)
        except Exception: pass
    return True

def _ao_later(p):
    """01/01r8 · #158 · Nếu máy cần root theo app hoặc tắt thật ADB → chạy nền 'adboff TÊN --wait'."""
    try:
        if not isinstance(p, dict) or not p.get("name"): return False
        nm = p["name"]
        need = bool(p.get("root_on"))
        if not need and EMU == "mumu" and CAO_ON:
            cfg = cao_cfg(_cao_cfg_load())
            if nm not in cfg["off"]:
                need = (nm in cfg["on"]) or (cfg["mode"] == 2) or (cfg["mode"] == 1 and bool(cfg["pkgs"]))
        if not need: return False
        return bool(_bg_pctl("adboff", nm, "--wait"))
    except Exception:
        return False

def cmd_adboff(a):
    """01/01r6 · #158 · Tắt thật ADB trên máy ảo MuMu đang chạy.
       phonectl adboff [TÊN…] [--all] [--on | --off | --st]
       01/01r8 · #158 · --wait (nội bộ, 1 máy): chờ Android lên rồi bật lại root theo app + tắt thật ADB ngay."""
    if getattr(a, "wait", False) and len(a.names or []) == 1:
        _ao_wait(a.names[0]); return
    want = set(a.names or [])
    if not want and not a.all:
        if not a.on and not a.off:
            a.all = True
        else:
            print("Cách dùng: phonectl adboff TÊN [TÊN…] | --all [--on | --off | --st]", flush=True); return
    if EMU != "mumu":
        print(f"ADBOFF: chỉ áp dụng cho MuMu (máy chủ đang dùng {EMU_NAME}).", flush=True); return
    v = vms(); n = 0
    for p in load()["phones"]:
        nm = p["name"]
        if p.get("kind") in ("gpu", "real"): continue
        if not ((a.all or nm in want) and is_running(nm, p, v)): continue
        n += 1; port = p["port"]; s_ = f"127.0.0.1:{port}"
        adb_connect(port)
        r = adb("-s", s_, "shell", CAO_ASK_SH, timeout=20)
        info = cao_parse(r.stdout or "") if r.returncode == 0 else None
        if a.on:
            if not info: print(f"ADBOFF {nm}: không đọc được trạng thái", flush=True); continue
            if not (CAO_SDK[0] <= info["sdk"] <= CAO_SDK[1]): print(f"ADBOFF {nm}: bỏ qua (Android {info['sdk']} chưa áp dụng)", flush=True); continue
            st_cur = info["st"] if (info["bid"] and info["boot"] == info["bid"]) else ""
            if st_cur in ("bat", "khach"): print(f"ADBOFF {nm}: đang {st_cur} (pid={info['pid']} port={info['port']})", flush=True); continue
            if info["en"] == "1": print(f"ADBOFF {nm}: bỏ qua (khách bật Gỡ lỗi USB)", flush=True); continue
            if info["shz"]: print(f"ADBOFF {nm}: bỏ qua (máy có Shizuku)", flush=True); continue
            if info["svc"] != "running": print(f"ADBOFF {nm}: bỏ qua (dịch vụ adbd: {info['svc'] or 'trống'})", flush=True); continue
            ok_s, why_s = cao_start(nm, p, port)
            if ok_s is None: print(f"ADBOFF {nm}: {why_s}", flush=True); continue   # 01/01r8 · #158
            cur = dict(_cao_st_load().get(nm) or {})
            if ok_s:
                cur.pop("fail_t", None); cur.pop("want_t", None)
                cur.update(t=int(time.time()), st="bat", why="", boot=info["bid"])
            else:
                cur["fail_t"] = int(time.time())
                cur.update(t=int(time.time()), st="loi", why=why_s, boot=info["bid"])
            _cao_st_put(nm, cur)
        elif a.off:
            if not info: print(f"ADBOFF {nm}: không đọc được trạng thái", flush=True); continue
            st_cur = info["st"] if (info["bid"] and info["boot"] == info["bid"]) else ""
            if st_cur not in ("bat", "khach"): print(f"ADBOFF {nm}: chưa bật (svc={info['svc'] or '?'})", flush=True); continue
            ok_x, why_x = cao_stop(nm, p, port)
            cur = dict(_cao_st_load().get(nm) or {})
            cur.pop("want_t", None)
            cur.update(t=int(time.time()), st=("tat" if ok_x else st_cur), why=("" if ok_x else why_x), boot=info["bid"])
            _cao_st_put(nm, cur)
        else:
            if not info: print(f"ADBOFF {nm}: không đọc được trạng thái", flush=True)
            else:
                st_cur = info["st"] if (info["bid"] and info["boot"] == info["bid"]) else ""
                print(f"ADBOFF {nm}: st={st_cur or '-'} svc={info['svc'] or '-'} en={info['en'] or '-'} sdk={info['sdk']} up={info['up']}s shz={1 if info['shz'] else 0}"
                      + (f" pid={info['pid']} port={info['port']}" if st_cur in ("bat", "khach") else "")
                      + (f" ({info['why']})" if info["why"] else ""), flush=True)
    if not n:
        print("ADBOFF: không có máy ảo đang chạy nào khớp.", flush=True)

# ---------- 04/12c · 🩺 CHẨN ĐOÁN MÁY KẸT KHỞI ĐỘNG (web admin: công cụ máy chủ → do=diag) ----------
#   Khách báo 04/12: máy Android 15 màn đen (chỉ còn thanh trạng thái), khởi động lại vẫn không lên — sys.boot_completed không bao giờ = 1.
#   heal không kiểm sâu được Android 15 (KernelSU: adb không có su) → admin không có cách xem trong máy đang kẹt ở đâu.
#   Lệnh này CHỈ ĐỌC, KHÔNG root, không tắt / bật / sửa gì: thuộc tính khởi động · người dùng Android · cửa sổ đang giữ tiêu điểm · logcat
#   (bộ crash + dòng lỗi của các dịch vụ khởi động). Lọc trong Python (toybox grep -E nhiều nhánh bị Segmentation fault trên MuMu 15).
#   phonectl diag            → mọi máy đang chạy mà Android CHƯA khởi động xong
#   phonectl diag TÊN [TÊN…] → đúng các máy đó (kể cả máy đang chạy bình thường)
DIAG_PROPS = ("ro.build.version.release", "sys.boot_completed", "dev.bootcomplete", "sys.user.0.ce_available", "init.svc.bootanim",
              "service.bootanim.exit", "ro.crypto.state", "persist.sys.safemode", "init.svc.keystore2", "init.svc.vold")
DIAG_TAGS = re.compile(r"\b(ActivityManager|ActivityTaskManager|AndroidRuntime|UserController|LockSettings\w*|SyntheticPassword\w*|keystore2|"
                       r"vold|StorageManager\w*|SystemServer\w*|Watchdog|PackageManager|WindowManager|FallbackHome|Zygote|init|libc|DEBUG|"
                       r"SystemUi\w*|KeyguardViewMediator|BootReceiver|ksud|KernelSU)\b")
DIAG_SKIP = re.compile(r"Displayed |START u0|Start proc |Killing \d+:|has died|chatty|Background concurrent|Skipped \d+ frames")


def diag_text(o, n_crash=60, n_err=60):
    """Hàm thuần: chữ adb trả về (các khối ---TÊN) → bản tóm tắt ngắn cho admin (crash cuối + dòng E/F/W của dịch vụ khởi động)."""
    parts, cur = {}, None
    for ln in (o or "").splitlines():
        m = re.match(r"^---([A-Z]+)\s*$", ln.strip())
        if m: cur = m.group(1); parts.setdefault(cur, []); continue
        if cur: parts[cur].append(ln.rstrip())
    out = []
    for k in ("PROP", "USERS", "FOCUS", "HOME"):
        out += [f"  [{k}] " + x.strip() for x in parts.get(k, []) if x.strip()][:14]
    cr = [x for x in parts.get("CRASH", []) if x.strip() and "beginning of" not in x]
    if cr: out.append("  [CRASH] (cuối)"); out += ["    " + x[:200] for x in cr[-n_crash:]]
    lg = [x for x in parts.get("LOG", []) if re.search(r"\s[EFW]\s", x) and DIAG_TAGS.search(x) and not DIAG_SKIP.search(x)]
    # máy kẹt khởi động hay lặp 1 lỗi hàng trăm lần → gộp dòng trùng (bỏ giờ / pid / tid), giữ lần cuối + số lần
    # (cpapi chỉ giữ 12000 ký tự cuối của việc máy chủ)
    seen = {}
    for x in lg:
        k = re.sub(r"^\d\d-\d\d \d\d:\d\d:\d\d\.\d+\s+\d+\s+\d+\s+", "", x.strip())
        seen[k] = (seen.pop(k, (0, ""))[0] + 1, x)
    lg = [(f"(×{c}) " if c > 1 else "") + x.strip() for c, x in seen.values()]
    if lg: out.append("  [LOG] dòng lỗi / cảnh báo của dịch vụ khởi động (cuối)"); out += ["    " + x[:200] for x in lg[-n_err:]]
    return "\n".join(out)


def cmd_diag(a):
    v = vms(); want = set(a.names or [])
    sh = ("echo ---PROP; for k in " + " ".join(DIAG_PROPS) + "; do echo \"$k=$(getprop $k)\"; done; echo \"uptime=$(cut -d' ' -f1 /proc/uptime)\"; "
          "echo ---USERS; pm list users 2>&1 | head -n 8; "
          "echo ---FOCUS; dumpsys window 2>/dev/null | grep mCurrentFocus | head -n 2; dumpsys window 2>/dev/null | grep mFocusedApp | head -n 2; "
          "echo ---HOME; echo \"role=$(cmd role get-role-holders --user 0 android.app.role.HOME 2>&1)\"; "      # 04/12f: màn hình chính (máy kẹt vì CloudBlue Home)
          "echo \"resolve=$(cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>&1 | tail -1)\"; "
          "echo \"pref=$(dumpsys package preferred-xml 2>/dev/null | grep 'item name' | head -n 2)\"; echo \"user0=$(am get-started-user-state 0 2>&1 | head -1)\"; "
          f"echo \"cbhome_off=$(pm list packages -d 2>/dev/null | grep -c {LCH_PKG})\"; echo \"cbhome_dba=$(dumpsys package {LCH_PKG} 2>/dev/null | grep -c DIRECT_BOOT_AWARE)\"; "
          "echo ---CRASH; logcat -d -b crash -t 400 2>&1; echo ---LOG; logcat -d -b main,system -t 6000 2>&1; echo ---END")
    n = 0
    for p in load()["phones"]:
        nm = p["name"]
        if (want and nm not in want) or not is_running(nm, p, v): continue
        s_ = f"127.0.0.1:{p['port']}"
        try: bc = (adb("-s", s_, "shell", "getprop sys.boot_completed", timeout=15).stdout or "").strip()
        except Exception as e: bc = f"lỗi adb {type(e).__name__}"
        if not want and bc == "1": continue
        n += 1
        hr = _heal_load().get(nm)
        print(f"=== {nm} · cổng {p['port']} · boot_completed={bc!r}" + (f" · đã tự cứu lúc {time.strftime('%H:%M %d/%m', time.localtime(hr.get('t') or 0))}"
              + (" (đã tắt bản cũ)" if hr.get("dis") else "") if isinstance(hr, dict) else ""), flush=True)
        try: o = adb("-s", s_, "shell", sh, timeout=120).stdout or ""
        except Exception as e: print(f"  (không đọc được: {type(e).__name__}: {e})", flush=True); continue
        print((diag_text(o) if want else diag_text(o, 20, 30)) or "  (máy không trả lời gì — adb chưa nối được?)", flush=True)   # quét mọi máy → ngắn lại
    print(f"DIAG_DONE {n} máy" + ("" if n or want else " — không có máy nào đang kẹt khởi động"), flush=True)

def cmd_quyen(a):
    """17/11e: xem quyền Admin của bảng CloudBlue, tiến trình chung của giả lập và từng máy đang chạy. --sua (phải chạy Admin): mở lại
       chương trình chính chạy sai quyền + tắt êm rồi bật lại ĐÚNG các máy khách đang chạy sai quyền. Dòng cuối (lệnh A đọc):
       QUYEN_KQ dung | khong_biet | khong_can | sai=N | khong_admin | bang_thuong | da_sua=N chua_sua=N [main=da_mo_lai] [con_sai=N].
       Không xoá / tạo máy nào. 17/11e4: máy chủ LDPlayer / MEmu → chỉ báo (khong_can), không tắt / bật lại máy nào."""
    if EMU != "mumu":
        me = _is_admin(); sv = [_elev(p) for p in _svc_pids()]
        svc = True if any(x is True for x in sv) else (False if any(x is False for x in sv) else None)
        W = lambda e: "Admin" if e else ("quyền thường" if e is False else "?")
        print(f"== Quyền chạy — máy chủ {CONF.get('NODE_ID') or '?'} ({EMU_NAME}) · phonectl {PCTL_SUB}")
        print(f"   lệnh này: {W(me)} · bảng / dịch vụ CloudBlue: {W(svc) if svc is not None else 'không thấy'}")
        print(f"   ✓ {EMU_NAME} không có lỗi xung đột quyền như MuMu → không cần tắt / bật lại máy nào")
        print("QUYEN_KQ khong_can"); return
    me, svc, main, vms = _priv_report()
    want = svc if svc is not None else (True if any(e for _, _, e, _ in vms) else (me if not vms else None))
    W = lambda e: "Admin" if e else ("quyền thường" if e is False else "?")
    print(f"== Quyền chạy — máy chủ {CONF.get('NODE_ID') or '?'} ({EMU_NAME}) · phonectl {PCTL_SUB}")
    print(f"   lệnh này: {W(me)} · bảng / dịch vụ CloudBlue: {W(svc) if svc is not None else 'không thấy'}"
          + "".join(f" · {_PNAME.get(im, im)}: {W(e)}" for _, im, e in main))
    bad = [(i, nm, pids) for i, nm, e, pids in vms if want is not None and e is not None and e != want]
    badm = [(p, im) for p, im, e in main if want is not None and e is not None and e != want]
    print(f"   máy đang chạy: {len(vms)} · đúng quyền: {sum(1 for _, _, e, _ in vms if e == want)}"
          + (f" · SAI QUYỀN: {', '.join(_vm_label(*x) for x in bad)}" if bad else "")
          + (f" · tiến trình chung sai quyền: {', '.join(_PNAME.get(im, im) for _, im in badm)}" if badm else ""))
    if want is None: print("QUYEN_KQ khong_biet"); return
    if not bad and not badm: print("   ✓ mọi máy cùng quyền " + W(want)); print("QUYEN_KQ dung"); return
    if not getattr(a, "sua", False):
        print("   ✗ lẫn quyền → giả lập báo xung đột, không bật được máy. Sửa: PowerShell (Admin) / Terminal (Admin) → phonectl.py quyen --sua")
        print(f"QUYEN_KQ sai={len(bad) + len(badm)}"); return
    if want is False:
        print("   ✗ bảng CloudBlue chạy quyền THƯỜNG mà có máy / chương trình giả lập chạy quyền Admin (bật từ cửa sổ Admin) → lẫn quyền.\n"
              "     Sửa: khởi động lại Windows lúc vắng khách (bảng tự chạy lại, mọi máy bật lại cùng 1 quyền)")
        print("QUYEN_KQ bang_thuong"); sys.exit(3)
    if not me:
        print("   ✗ phải chạy bằng PowerShell (Admin) / Terminal (Admin) — bảng CloudBlue chạy bằng quyền Admin"); print("QUYEN_KQ khong_admin"); sys.exit(3)
    ours = [(i, nm, pids) for i, nm, pids in bad if re.match(r"^(cp|spare)_", nm or "") and i is not None and int(i) >= 0]
    other = [x for x in bad if x not in ours]
    for i, nm, pids in other:
        print(f"   ⚠ {_vm_label(i, nm, pids)} chạy sai quyền nhưng không phải máy khách → không đụng: tắt tay máy này trong {EMU_NAME} "
              "(còn chạy là bật máy khác vẫn bị xung đột)")
    done, left = [], [nm for _, nm, _ in other]
    st0 = load(); todo = []; seen_nm = set()
    for i, nm, pids in ours:
        if nm in seen_nm: continue                         # 17/11e3: 1 máy chỉ tắt / bật 1 lần
        seen_nm.add(nm)
        p = rec(nm, st0)
        if not p: print(f"   ⚠ {nm} (#{i}): không có trong danh sách máy khách của máy chủ — không đụng"); left.append(nm); continue
        todo.append((i, nm, pids, p))
    # 1) TẮT HẾT máy sai quyền trước rồi mới BẬT lại (còn 1 máy chạy quyền thường là máy bật bằng Admin vẫn bị MuMu báo xung đột).
    #    Tắt êm bằng Android cho MỌI máy cùng lúc (đi qua adb, không qua giả lập đang báo xung đột) → chờ ≤ 60 giây
    import threading
    for i, nm, pids, p in todo:
        print(f"   … {nm} (#{i}) chạy quyền thường → tắt êm rồi bật lại bằng quyền Admin (khách đang xem bị ngắt ~1–3 phút)", flush=True)
        _restart_mark(nm); _stop_marks(str(i))            # dấu "đang khởi động lại" (khách mở máy được báo chờ) + dịch vụ không bật chen
    th = [threading.Thread(target=_android_off, args=(p,), daemon=True) for _, _, _, p in todo]
    for t in th: t.start()
    for t in th: t.join(30)
    alive = lambda pids: bool(pids) and _emu_alive(pids[0])
    run_ = list(todo); t_w = time.time()
    while run_ and time.time() - t_w < 60:
        time.sleep(3); run_ = [x for x in run_ if alive(x[2])]
    # 2) còn chạy → lệnh tắt của giả lập → chờ ≤ 25 giây
    for i, nm, pids, p in run_: memuc("stop", "-i", str(i), timeout=90)
    t_w = time.time()
    while run_ and time.time() - t_w < 25:
        time.sleep(3); run_ = [x for x in run_ if alive(x[2])]
    # 3) còn chạy (máy treo) → tắt cưỡng bức đúng tiến trình của máy đó
    for i, nm, pids, p in run_:
        k = _kill_pids([x for x in pids if _emu_alive(x)])
        print(("   ✓ " if k else "   ⚠ ") + f"{nm}: không tự tắt → tắt cưỡng bức " + (", ".join(k) if k else "(không tắt được)"), flush=True)
    if run_: time.sleep(4)
    gone = []
    for x in todo:
        if alive(x[2]): left.append(x[1]); print(f"   ✗ {x[1]}: chưa tắt được — không bật lại (chạy lại lệnh sau 1 phút)", flush=True)
        else: gone.append(x); adb("disconnect", serial(x[3]), timeout=15)
    # 4) tiến trình chung của MuMu chạy sai quyền: tắt chương trình chính sai quyền → chờ dịch vụ máy ảo sai quyền thoát → mở lại
    #    chương trình chính bằng quyền Admin (sau khi máy sai quyền đã tắt hết → MuMu không báo xung đột nữa)
    main_fixed = False
    if gone or badm: _lo, main_fixed = _priv_leftovers(60 if gone else 30)
    # 5) bật lại bằng quyền Admin THEO LƯỢT (tối đa vài máy cùng khởi động), trả lượt ngay khi Android lên
    queue = list(gone); booting = {}; t_end = time.time() + 1500
    while (queue or booting) and time.time() < t_end:
        for nm in list(booting):
            p, t1 = booting[nm]
            if time.time() - t1 > 240 or booted(p["port"]): _boot_done(nm); del booting[nm]
        if queue and _boot_take(queue[0][1], prio=True, maxwait=2) is not None:
            i, nm, pids, p = queue.pop(0); _PRE.add(nm)
            r = start_phone(p)
            if r is None or _start_failed(r):
                _PRE.discard(nm); _boot_done(nm); left.append(nm)
                print(f"   ✗ {nm}: chưa bật lại được — " + ((((r.stdout or "") + (r.stderr or "")).strip()[-160:]) if r is not None else "?")
                      + " (bảng sẽ tự bật lại)", flush=True)
            else:
                done.append(nm); booting[nm] = (p, time.time()); print(f"   ✓ {nm}: đã bật lại bằng quyền Admin", flush=True)
            continue
        time.sleep(3)
    for x in queue: left.append(x[1]); print(f"   ✗ {x[1]}: hết giờ chờ lượt bật — bảng sẽ tự bật lại máy này", flush=True)
    # 6) kiểm lại
    me2, svc2, main2, vms2 = _priv_report()
    nb = sum(1 for _, _, e, _ in vms2 if e is False) + sum(1 for _, _, e in main2 if e is False)
    print(f"   sau khi sửa: máy đang chạy {len(vms2)} · còn sai quyền {nb}", flush=True)
    print(f"QUYEN_KQ da_sua={len(done)} chua_sua={len(left)}" + (" main=da_mo_lai" if main_fixed else "") + (f" con_sai={nb}" if nb else ""))

def cmd_ldbase(a):
    """17/11a: máy chủ LDPlayer phải có ít nhất 1 máy trong LDPlayer (máy gốc) thì tool mới đọc được danh sách + tạo được máy khách.
       LDPlayer vừa cài chưa có máy nào → tạo máy gốc 'LDPlayer' (không bao giờ xoá máy này).
       In 1 dòng: LDBASE co · LDBASE da_tao · LDBASE bo_qua (không phải máy chủ LDPlayer) · LDBASE loi <lý do> (mã 4)."""
    if EMU != "ld" or not LD: print("LDBASE bo_qua (máy chủ này không chạy LDPlayer)"); return
    if vms_sure(tries=2): print("LDBASE co"); return
    r = memuc("ensurebase", timeout=240)
    if r.returncode == 0: print((r.stdout or "").strip() or "LDBASE co"); return
    print("LDBASE loi " + (((r.stderr or "") + " " + (r.stdout or "")).strip()[-160:] or "không rõ lý do")); sys.exit(4)

def cmd_vmlist(a):
    """In mọi máy trong giả lập (MEmu hoặc LDPlayer): số,tên,đang chạy(1/0),số nhân — cho kiemtra.py / donweb.py."""
    for i, x in sorted(vms().items()):
        o = memuc("getconfigex", "-i", i, "cpus", timeout=30).stdout or ""
        m = re.search(r"Value:\s*(\S+)", o)
        print(f"{i},{x['name']},{1 if x['running'] else 0},{m.group(1) if m else '?'}")

def cmd_tuneall(a):
    """Tối ưu lại MỌI máy đang chạy (máy nhẹ, tắt hiệu ứng…) + in kết quả từng máy."""
    v = vms()
    for p in load()["phones"]:
        if not is_running(p["name"], p, v): continue
        adb_connect(p["port"]); ok = tune(p["name"], p["port"]); grant_perms(p["name"], p["port"])
        print(("✅ " if ok else "⚠ ") + p["name"], flush=True)

def _has_su(p):
    """Máy (đang chạy) có lệnh su chưa — có su thì tool cần root chạy được."""
    try: o = (ashell(p["name"], "command -v su 2>/dev/null; ls /system/xbin/su /system/bin/su /sbin/su 2>/dev/null", timeout=20).stdout or "")
    except Exception: return False
    return bool(re.search(r"(^|/)su\s*$", o, re.M))

def _su_ready(p):
    """Máy (đang chạy) đã dùng được quyền root chưa: adb là root, hoặc có lệnh su (MuMu "Enable root" / LDPlayer root đã bật)."""
    try:
        s_ = serial(p)
        if (adb("-s", s_, "get-state", timeout=15).stdout or "").strip() != "device": adb_connect(p["port"])
        if (adb("-s", s_, "shell", "id -u", timeout=15).stdout or "").strip() == "0": return True
    except Exception:
        pass
    return _has_su(p)

def _root_enable_restart(p):
    """Bật root GỐC của giả lập cho máy đang chạy mà chưa có su: tắt máy → bật root (MuMu chỉ cho ghi lúc máy TẮT) → bật lại → chờ khởi động.
       Dùng chung cho "Root máy" (rootfix --force) và "Root theo app" (rootcfg --set --on). Trả True nếu xong đã có su."""
    v = vms(); i = IDX(p, v)
    if i is None: return False
    print(f"   {p['name']} (#{i}): bật root → khởi động lại máy (~1 phút)…", flush=True)
    _pre_slot(p)                                              # 16/11e
    with _cycle():
        _restart_mark(p.get("name")); adb("disconnect", serial(p), timeout=15); memuc("stop", "-i", i, timeout=120); time.sleep(3)
        if EMU == "mumu":
            _MUMU_KEYS.pop(str(i), None); _mumu_set(str(i), {"root": 1})
            if not _mumu_root_on(i):                           # máy bị bật lại giữa chừng (vòng tự bật của cloudphoned) → tắt lại, ghi lại
                memuc("stop", "-i", i, timeout=120); time.sleep(3); _MUMU_KEYS.pop(str(i), None); _mumu_set(str(i), {"root": 1})
        else:
            memuc("setconfigex", "-i", i, "enable_su", 1, timeout=60)
        start_phone(p)
    wait_boot(p["name"], p["port"], apps=False)
    return _su_ready(p)

def _mumu_root_on(i):
    """MuMu: "Enable root" (root_permission) của máy đã BẬT trong cài đặt chưa · None = không phải MuMu / không đọc được."""
    if EMU != "mumu": return None
    allk = _mumu_all(i)
    if "root_permission" not in allk: return None
    return str(allk.get("root_permission")).strip().lower() == "true"

def cmd_rootfix(a):
    """rootfix TÊN | --all [--force] — bật root cho máy khách.
       MuMu chỉ cho ghi "Enable root" lúc máy TẮT và root có hiệu lực sau khi BẬT LẠI (trước 09/11 ghi lúc máy đang chạy → không ăn,
       nút "Root máy" báo chờ mãi). Máy tắt → bật sẵn root (lần bật sau có). Máy chạy chưa có su: --force (khách / admin bấm Root)
       → tắt → bật root → bật lại → kiểm su; không --force (vòng 5 phút của cloudphoned) → chỉ báo, KHÔNG tự khởi động lại máy khách
       (máy nào bật lại lúc nào cũng tự có root nhờ MUMU_PERF)."""
    v = vms(); ok = setn = wait = bad = 0
    for p in load()["phones"]:
        if not (a.all or p["name"] == a.name): continue
        i = IDX(p, v)
        if i is None: print(f"ROOT_NO {p['name']}: không thấy máy trong {EMU_NAME}", flush=True); bad += 1; continue
        on = _mumu_root_on(i)
        if not v[i]["running"]:
            if on is False:
                _MUMU_KEYS.pop(str(i), None); _mumu_set(str(i), {"root": 1})
                if _mumu_root_on(i): print(f"ROOT_SET {p['name']}: máy đang tắt — đã bật root, lần bật sau có root", flush=True); setn += 1
                else: print(f"ROOT_NO {p['name']}: MuMu chưa nhận bật root (máy đang tắt)", flush=True); bad += 1
            else: print(f"ROOT_SKIP {p['name']}: máy đang tắt", flush=True)
            continue
        if _has_su(p):
            print(f"ROOT_OK {p['name']}: đã root — tool gọi su là chạy bằng quyền root", flush=True); ok += 1; continue
        if on is not False and _ksu_pkg(p):
            print(f"ROOT_OK {p['name']}: đã root kiểu KernelSU — app cần root phải được bật Superuser (🔓 Root trong Công cụ, hoặc {KSU_HOWTO})", flush=True)
            ok += 1; continue
        if not a.force:
            if EMU != "mumu": memuc("setconfigex", "-i", i, "enable_su", 1, timeout=60)   # LDPlayer / MEmu: ghi sẵn, có hiệu lực khi bật lại
            print(f"ROOT_WAIT {p['name']}: chưa có root — bấm Root máy (máy khởi động lại ~1 phút) hoặc chờ lần bật lại sau", flush=True); wait += 1
            continue
        if _root_enable_restart(p): print(f"ROOT_OK {p['name']}: đã root xong — tool gọi su là chạy bằng quyền root", flush=True); ok += 1
        elif _ksu_pkg(p):
            print(f"ROOT_OK {p['name']}: đã root kiểu KernelSU — app cần root phải được bật Superuser (🔓 Root trong Công cụ, hoặc {KSU_HOWTO})", flush=True); ok += 1
        else: print(f"ROOT_NO {p['name']}: đã bật root + khởi động lại nhưng chưa thấy lệnh su", flush=True); bad += 1
    if a.all and not a.force:                                       # vòng 5 phút: máy bật root theo app mà daemon không chạy → cài lại
        for p in load()["phones"]:
            if p.get("root_on") and is_running(p["name"], p): _root_keep(p)
        for p in load()["phones"]:                                  # 22/11: máy có 🌐 proxy mà tiến trình proxy không chạy → bật lại
            if p.get("proxy") and is_running(p["name"], p): _proxy_keep(p)
        v2 = None
        if EMU == "mumu" and (GK_FIX or MUMU_HP_VERS or CLONE_HOME):              # 10/12x · đọc danh sách máy MuMu 1 LẦN cho 2 bước dưới (trước: hỏi MuMu lại từng máy
            try: v2 = vms()                                         #   → MuMu chậm thì vòng 5 phút kéo 30 phút, giữ khoá memuc — win5 10/12)
            except Exception: v2 = None
        if EMU == "mumu" and GK_FIX:                                # 10/12o: máy đang chạy có hồ sơ clone chưa có dấu khoá → ghi (6 giờ / lần / máy)
            for p in load()["phones"]:
                try:
                    if time.time() - _GK_SEEN.get(p["name"], 0) > 21600 and p.get("kind") not in ("gpu", "real") and is_running(p["name"], p, v2):
                        gk_fix(p["name"], p, quiet=True)
                except Exception: pass
        if EMU == "mumu" and MUMU_HP_VERS:                          # 10/12m: máy đang chạy có bản vá nóng MuMu → cất (lần bật sau Chrome hết trắng)
            for p in load()["phones"]:
                try:
                    if p.get("port") and is_running(p["name"], p, v2): mumu_hp_keep(p["name"], p["port"], force=True)
                except Exception: pass
        if EMU == "mumu" and CLONE_HOME:                            # 10/12y · #61 máy có bản clone mà Home cũ → nâng Home (biểu tượng bản clone)
            for p in load()["phones"]:
                try:
                    if (p.get("port") and str(p["name"]).startswith("cp_") and p.get("kind") not in ("gpu", "real")
                            and is_running(p["name"], p, v2) and booted(p["port"])): clone_home_keep(p)
                except Exception: pass
    print(f"Root: {ok} máy có root · {setn} máy tắt đã bật sẵn · {wait} máy chờ bật lại · {bad} máy lỗi")

# ---------- ROOT THEO TỪNG APP (cpsu: lệnh su riêng + daemon, chỉ app trong danh sách mới lấy được root) ----------
# Máy chủ giữ 2 file: cpsu-x86_64 (daemon + install/uninstall/status — chạy root trong máy ảo, ngoài sandbox app) và
# cpsu-su-x86_64 (lệnh "su" KHÔNG libc — chạy bên trong app như Termux). Thiếu / sai md5 → tự tải từ GitHub (windows/…).
# Trong máy: /data/adb/cpsu/{cpsu, su, allow, log}; "cpsu install" chép su vào /debug_ramdisk/su (Termux tìm ở đó trước — Android 9 như
# LDPlayer 9 không có thư mục này: cpsu 27/11m tự tạo trong "/" nằm ở RAM, mất khi máy bật lại, máy chủ cài lại sau mỗi lần bật),
# adb là root thì gắn đè thêm lên /system/xbin/su, /system/bin/su. Tắt root = "cpsu uninstall". KHÔNG giấu root với app khác.
CPSU_DIR = os.path.join(HOME, "cpsu")
CPSU_FILES = {"cpsu": ("cpsu-x86_64", "4841f76b387938f1762486376b6ac8a2"), "su": ("cpsu-su-x86_64", "510c22af304ad95f6e733da4d60ce250")}
_REPO_RAW_MAIN = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main"
_REPO_RAW_RX = re.compile(r"^https://raw\.githubusercontent\.com/lvhien205hn-eng/cloudblue/([A-Za-z0-9][A-Za-z0-9._-]{0,60})$")
def _norm_repo_raw(v):
    s = str(v or "").strip().rstrip("/")
    return s if _REPO_RAW_RX.fullmatch(s) else _REPO_RAW_MAIN
CPSU_RAW = _norm_repo_raw(CONF.get("REPO_RAW")) + "/windows/"
CPSU_API = (CONF.get("REPO_API") or "https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents").rstrip("/") + "/windows/"
CPSU_DEV = "/data/adb/cpsu"
CPSU_BINDS = "/system/xbin/su,/system/bin/su"
_PKG_RE = re.compile(r"^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)+$")

def _fmd5(fp):
    try:
        with open(fp, "rb") as f: return hashlib.md5(f.read()).hexdigest()
    except OSError: return ""
def _cpsu_local():
    """Đường dẫn 2 file cpsu trên máy chủ (tải từ GitHub nếu thiếu / sai md5 — md5 ghim trong phonectl, file lạ không dùng)."""
    import urllib.request
    os.makedirs(CPSU_DIR, exist_ok=True); out = {}
    for key, (fn, want) in CPSU_FILES.items():
        fp = os.path.join(CPSU_DIR, fn)
        if _fmd5(fp) != want:
            data = None
            for url, hdr in ((CPSU_API + fn, {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
                             (CPSU_RAW + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"})):
                try:
                    with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=90) as r: d = r.read()
                    if hashlib.md5(d).hexdigest() == want: data = d; break
                except Exception: pass
            if data is None: raise RuntimeError(f"máy chủ chưa có file {fn} đúng bản — tải windows/{fn} lên GitHub rồi thử lại")
            with open(fp + ".tmp", "wb") as f: f.write(data)
            os.replace(fp + ".tmp", fp)
        out[key] = fp
    return out

def _root_sh(p, script, timeout=120, files=()):
    """Chạy script bằng quyền ROOT trong máy. Script + file kèm (files = [(file trên máy chủ, tên)]) đẩy vào thư mục tạm RIÊNG
       của lần chạy này ($T, tránh 2 việc cùng lúc ghi đè nhau) → adb là root thì chạy thẳng, không thì qua su -c. Trả (kết quả, adb_root?)."""
    import secrets, tempfile
    s_ = serial(p)
    if (adb("-s", s_, "get-state", timeout=15).stdout or "").strip() != "device": adb_connect(p["port"])
    is_root = (adb("-s", s_, "shell", "id -u", timeout=15).stdout or "").strip() == "0"
    T = f"/data/local/tmp/cpsu_{secrets.token_hex(4)}"
    adb("-s", s_, "shell", f"mkdir -p {T}", timeout=15)
    fd, fp = tempfile.mkstemp(suffix=".sh")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f: f.write(f"T={T}\n" + script.replace("\r", "") + "\n")
    try:
        adb("-s", s_, "push", fp, f"{T}/run.sh", timeout=60)
        for local, name in files: adb("-s", s_, "push", local, f"{T}/{name}", timeout=180)
    finally:
        try: os.remove(fp)
        except OSError: pass
    cmd = f"sh {T}/run.sh" if is_root else f"su -c 'sh {T}/run.sh'"
    r = adb("-s", s_, "shell", f"{cmd}; rm -rf {T}", timeout=timeout)
    return r, is_root

# ---------- ROOT KIỂU KernelSU (MuMu: máy Android 15 bật "Enable root" = KernelSU) ----------
# KernelSU GIẤU lệnh su với mọi app — kể cả adb shell của máy chủ — cho tới khi app được bật "Superuser" trong app KernelSU.
# → máy chủ không có su để cài cpsu, nút 🔓 Root cũ khởi động lại máy mà vẫn báo "chưa có lệnh su".
# Cách làm: công tắc 🔓 Root → máy chủ tự mở app KernelSU trong máy, bật / tắt "Superuser" cho ĐÚNG các app khách chọn (y như khách tự bấm),
# rồi đóng app KernelSU. KernelSU tự giữ quyền sau khi máy khởi động lại. KHÔNG cấp root cho adb shell, KHÔNG giấu root với app khác.
KSU_PKGS = ("me.weishu.kernelsu", "com.rifsxd.ksunext")
KSU_SU_WORDS = ("superuser", "siêu người dùng", "超级用户", "超級使用者", "суперпользователь", "superusuario", "pengguna super")
KSU_SKIP = set(KSU_PKGS) | {"shop.blueroblox.app"}
KSU_HOWTO = "mở app KernelSU › thẻ Superuser › bấm app cần root › bật công tắc Superuser, rồi tắt hẳn app đó và mở lại"

def _pkgs(p, third=False):
    """Gói app cài trong máy (third=True: chỉ app khách cài)."""
    try: o = ashell(p["name"], "pm list packages" + (" -3" if third else "") + " 2>/dev/null", port=p.get("port"), timeout=60).stdout or ""
    except Exception: return set()
    return {l.split(":", 1)[1].strip() for l in o.splitlines() if l.startswith("package:")}

def _ksu_pkg(p, have=None):
    """Gói app KernelSU của máy ('' = máy không dùng KernelSU)."""
    have = _pkgs(p) if have is None else have
    return next((k for k in KSU_PKGS if k in have), "")

def _root_flag(p):
    """MuMu "Enable root" của máy đang bật? None = không đọc được / không phải MuMu."""
    try:
        i = IDX(p, vms())
        return None if i is None else _mumu_root_on(i)
    except Exception: return None

def _ui_nodes(p):
    """Màn hình hiện tại của máy (uiautomator dump) → danh sách nút {i, par, text, desc, pkg, rid, click, check, checked, sel, b}."""
    import xml.etree.ElementTree as ET
    f = "/data/local/tmp/cb_ui.xml"
    for _ in range(3):
        try: o = ashell(p["name"], f"rm -f {f}; uiautomator dump {f} >/dev/null 2>&1; cat {f} 2>/dev/null; rm -f {f}", port=p.get("port"), timeout=45).stdout or ""
        except Exception: o = ""
        a, z = o.find("<hierarchy"), o.rfind("</hierarchy>")
        if a >= 0 and z > a:
            try: root = ET.fromstring(o[a:z + len("</hierarchy>")]); break
            except ET.ParseError: pass
        time.sleep(1)
    else: return []
    out = []
    def walk(el, par):
        for c in el:
            if c.tag != "node": continue
            m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", c.get("bounds") or "")
            b = tuple(int(x) for x in m.groups()) if m else (0, 0, 0, 0)
            n = {"i": len(out), "par": par, "text": (c.get("text") or "").strip(), "desc": (c.get("content-desc") or "").strip(),
                 "pkg": c.get("package") or "", "rid": c.get("resource-id") or "", "click": c.get("clickable") == "true",
                 "check": c.get("checkable") == "true", "checked": c.get("checked") == "true", "sel": c.get("selected") == "true", "b": b}
            out.append(n); walk(c, n["i"])
    walk(root, None)
    return out

def _ui_tap(p, n):
    x1, y1, x2, y2 = n["b"]
    ashell(p["name"], f"input tap {(x1 + x2) // 2} {(y1 + y2) // 2}", port=p.get("port"), timeout=30)

def _ui_clickable(ns, n):
    """Nút bấm được chứa n (n hoặc cha gần nhất bấm được)."""
    k = n
    while k is not None:
        if k["click"]: return k
        k = ns[k["par"]] if k["par"] is not None else None
    return n

def _ui_words(ns, n):
    """Chữ của n + mọi nút con (công tắc Compose: chữ nằm ở nút con)."""
    kids = {n["i"]}; out = [n["text"], n["desc"]]
    for k in ns[n["i"] + 1:]:
        if k["par"] in kids: kids.add(k["i"]); out += [k["text"], k["desc"]]
    return " ".join(x for x in out if x).lower()

def _is_su_word(s): return (s or "").strip().lower() in KSU_SU_WORDS
def _has_tok(n, word):
    """Nút có chữ đúng bằng word, kể cả khi Compose gộp chữ các nút con (vd "Termux, com.termux, ROOT")."""
    return any(word in re.split(r"[\s,;|·]+", x.strip()) for x in (n["text"], n["desc"]) if x)

def _ksu_switch(ns):
    """Công tắc "Superuser" trên trang 1 app của KernelSU (None = không phải trang đó)."""
    for n in ns:
        if n["check"] and any(w in _ui_words(ns, n) for w in KSU_SU_WORDS): return n
    for l in ns:                                   # công tắc không mang chữ: lấy công tắc nằm CÙNG HÀNG với chữ "Superuser"
        if l["check"] or not (_is_su_word(l["text"]) or _is_su_word(l["desc"])): continue
        cy = (l["b"][1] + l["b"][3]) // 2
        for n in ns:
            if n["check"] and n["b"][1] <= cy <= n["b"][3]: return n
    return None

def _ksu_dump_save(p, ns, why):
    """Lưu màn hình lúc KernelSU bấm không được (để admin gửi cho người sửa) — chỉ chữ trên màn hình, không có mật khẩu."""
    try:
        fp = os.path.join(HOME, f"ksu-{p['name']}.txt")
        with open(fp, "w", encoding="utf-8") as f:
            f.write(f"{now().isoformat(timespec='seconds')} {why}\n")
            for n in ns:
                if n["text"] or n["desc"] or n["check"] or n["click"]:
                    f.write(f"{n['i']}<{n['par']} {n['pkg']} {n['rid']} t={n['text']!r} d={n['desc']!r} click={int(n['click'])} "
                            f"check={int(n['check'])}/{int(n['checked'])} sel={int(n['sel'])} {n['b']}\n")
        return fp
    except Exception: return ""

def _ksu_toggle(p, ksu, app, want):
    """Trong máy: mở app KernelSU → thẻ Superuser → app → bật (want=True) / tắt công tắc Superuser. Trả (ok, câu báo)."""
    sh = lambda c, t=40: ashell(p["name"], c, port=p.get("port"), timeout=t)
    launch = f"am force-stop {ksu}; monkey -p {ksu} -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1"
    sh(launch); time.sleep(3)
    ns, scrolls, taps, last = [], 0, 0, ""
    for step in range(30):
        ns = _ui_nodes(p)
        if not ns: time.sleep(1); continue
        W = max(n["b"][2] for n in ns) or 720; H = max(n["b"][3] for n in ns) or 1280
        perm = [n for n in ns if "permissioncontroller" in n["pkg"] and re.search(r"(deny|allow)(_foreground_only)?_button$", n["rid"])]
        if perm:                                                    # hộp xin quyền của Android (vd. thông báo) → "Không cho phép"
            _ui_tap(p, next((n for n in perm if "deny" in n["rid"]), perm[0])); time.sleep(1.5); continue
        mine = sum(1 for n in ns if n["pkg"] == ksu)
        if mine * 2 < len(ns):                                      # app KernelSU chưa hiện / bị đóng → mở lại (lần 2: mở thẳng màn hình chính của app)
            if step in (6, 18): sh(launch)
            elif step == 12: sh(f"am start -n {ksu}/.ui.MainActivity >/dev/null 2>&1")
            time.sleep(1.5); continue
        sw = _ksu_switch(ns)
        if sw is not None:
            if not any(_has_tok(n, app) for n in ns):              # trang của app khác → quay lại danh sách
                sh("input keyevent 4"); time.sleep(1.5); continue
            if sw["checked"] == want:
                return True, ("đã bật" if want else "đã tắt")
            if taps >= 3: break
            _ui_tap(p, _ui_clickable(ns, sw)); taps += 1; time.sleep(1.5); continue
        row = next((n for n in ns if _has_tok(n, app) and n["b"][1] < H * 0.9), None)
        if row is not None:                                         # danh sách Superuser: dòng có tên gói của app
            _ui_tap(p, _ui_clickable(ns, row)); time.sleep(2); continue
        navs = [n for n in ns if _is_su_word(n["text"]) or _is_su_word(n["desc"])]
        bottom = [n for n in navs if n["b"][1] > H * 0.75]
        title = [n for n in navs if n["b"][3] < H * 0.15]
        in_list = any(_ui_clickable(ns, n)["sel"] or n["sel"] for n in bottom) or bool(title and bottom)
        if not in_list and bottom:                                  # thanh dưới: thẻ "Superuser"
            _ui_tap(p, _ui_clickable(ns, bottom[0])); time.sleep(2); continue
        if not navs: last = "không thấy thẻ Superuser (KernelSU chưa chạy?)"; break
        sig = "|".join(n["text"] for n in ns if n["text"])[:4000]
        if scrolls >= 12 or (scrolls and sig == last): last = f"không thấy app {app} trong danh sách Superuser"; break
        last = sig; scrolls += 1                                    # chưa thấy app → cuộn xuống
        sh(f"input swipe {W // 2} {int(H * 0.72)} {W // 2} {int(H * 0.38)} 300"); time.sleep(1.2)
    fp = _ksu_dump_save(p, ns, f"{app} want={want}: {last}")
    return False, (last if last and "|" not in last else "không bấm được trong app KernelSU") + (f" (đã lưu màn hình: {os.path.basename(fp)})" if fp else "")

def _ksu_note(p, apps):
    """Nhớ các app máy chủ đã bật trong KernelSU (để lần sau tắt đúng app) — đọc lại phones.json mới nhất rồi chỉ sửa máy này."""
    p["ksu_apps"] = sorted(set(apps))
    try:
        st = load(); r = rec(p["name"], st)
        if r is not None: r["ksu_apps"] = p["ksu_apps"]; save(st)
    except Exception: pass

def _ksu_sync(p, ksu, apps, quiet=False):
    """Đưa quyền Superuser trong KernelSU về đúng danh sách app (apps=[] → tắt hết app máy chủ từng bật). Trả (ok, câu báo)."""
    want = [a for a in dict.fromkeys(apps) if _PKG_RE.match(str(a)) and a not in KSU_SKIP]
    had = [a for a in (p.get("ksu_apps") or []) if _PKG_RE.match(str(a))]
    inst = _pkgs(p, third=True)
    todo = [(a, True) for a in want if a in inst] + [(a, False) for a in had if a not in want and a in inst]
    gone = [a for a in want if a not in inst]
    on_ok, off_ok, fail = set(), set(), []
    try:
        for a, w in todo:
            ok_, why = _ksu_toggle(p, ksu, a, w)
            if ok_: (on_ok if w else off_ok).add(a)
            else: fail.append(f"{a} ({why})")
    finally:
        try: ashell(p["name"], f"am force-stop {ksu}", port=p.get("port"), timeout=30)
        except Exception: pass
    _ksu_note(p, ((set(had) | on_ok) - off_ok) & inst)
    if fail:
        msg = "Chưa bật / tắt được root trong KernelSU cho: " + "; ".join(fail[:3]) + f". Làm tay: {KSU_HOWTO}."
        if not quiet: print(f"   🔓 {p['name']}: {msg}", flush=True)
        return False, msg
    if want:
        msg = (f"Đã BẬT root (KernelSU) cho {len(on_ok)} app: {', '.join(sorted(on_ok)[:5])}{'…' if len(on_ok) > 5 else ''}"
               " — tắt hẳn app đó rồi mở lại là dùng được lệnh su")
    else: msg = "Đã TẮT root — đã tắt quyền Superuser trong KernelSU của các app đã bật"
    if gone: msg += f" · app chưa cài trong máy: {', '.join(gone[:5])}"
    if not quiet: print(f"   🔓 {p['name']}: {msg}", flush=True)
    return True, msg

def cmd_ksuprobe(a):
    """ksuprobe TÊN — xem màn hình app KernelSU (mở app + thẻ Superuser, KHÔNG bật / tắt gì) để kiểm tra khi tự bấm không được."""
    st, p = _need(a.name)
    ksu = _ksu_pkg(p)
    print(f"KernelSU: {ksu or 'KHÔNG CÓ'} · MuMu Enable root: {_root_flag(p)} · su cho máy chủ: {_su_ready(p)}")
    if not ksu: return
    ashell(p["name"], f"am force-stop {ksu}; monkey -p {ksu} -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1", port=p.get("port")); time.sleep(3)
    for lap in range(2):
        ns = _ui_nodes(p)
        print(f"--- màn hình {lap + 1}: {len(ns)} nút")
        for n in ns:
            if n["text"] or n["desc"] or n["check"]:
                print(f"  {n['pkg']} t={n['text']!r} d={n['desc']!r} click={int(n['click'])} check={int(n['check'])}/{int(n['checked'])} sel={int(n['sel'])} {n['b']}")
        nav = [n for n in ns if _is_su_word(n["text"]) or _is_su_word(n["desc"])]
        if lap == 0 and nav: _ui_tap(p, _ui_clickable(ns, nav[-1])); time.sleep(2)
    ashell(p["name"], f"am force-stop {ksu}", port=p.get("port"))

def _root_state(p):
    """Đọc trong máy: daemon chạy chưa, SELinux, app vừa xin root (bị từ chối), danh sách app khách cài.
       Máy chưa có root gốc (chưa có su) → vẫn đọc danh sách app bằng adb thường + su=False (bấm Lưu sẽ tự khởi động lại để bật root)."""
    if not _su_ready(p):
        o = (ashell(p["name"], "echo SELINUX=$(getenforce 2>/dev/null); pm list packages -3 2>/dev/null", port=p.get("port"), timeout=60).stdout or "")
        st = {"running": False, "selinux": "?", "asked": [], "installed": [], "su": False}
        for ln in o.splitlines():
            ln = ln.strip()
            if ln.startswith("SELINUX="): st["selinux"] = ln.split("=", 1)[1] or "?"
            elif ln.startswith("package:"):
                pk = ln.split(":", 1)[1].strip()
                if _PKG_RE.match(pk) and pk != "shop.blueroblox.app": st["installed"].append(pk)
        ksu = _ksu_pkg(p)
        st["installed"] = sorted(set(st["installed"]) - (KSU_SKIP if ksu else set()))
        if ksu and _root_flag(p) is not False:    # root KernelSU: quyền theo app do KernelSU giữ — máy chủ bật hộ trong app KernelSU khi bấm Lưu
            want = sorted({a for a in (p.get("root_apps") or []) if a not in KSU_SKIP})
            st.update(su=True, ksu=ksu, selinux="KernelSU",
                      running=bool(p.get("root_on")) and want == sorted(p.get("ksu_apps") or []))
        return st
    r, _ = _root_sh(p, f"D={CPSU_DEV}\n"
                       "if [ -x $D/cpsu ]; then $D/cpsu status --dir $D; else echo NOCPSU; fi\n"
                       "echo SELINUX=$(getenforce 2>/dev/null)\n"
                       "echo ---ASKED\n[ -f $D/log ] && tail -n 300 $D/log | grep ' DENY'\n"
                       "echo ---APPS\npm list packages -3 2>/dev/null\n", timeout=60)
    o = (r.stdout or "") + (r.stderr or ""); sec = ""; st = {"running": False, "selinux": "?", "asked": [], "installed": []}
    seen = set()
    for ln in o.splitlines():
        ln = ln.strip()
        if ln.startswith("---"): sec = ln[3:]; continue
        if not sec:
            if ln.startswith("RUNNING"): st["running"] = True
            elif ln.startswith("SELINUX="): st["selinux"] = ln.split("=", 1)[1] or "?"
        elif sec == "ASKED":
            m = re.match(r"^(\S+) uid=(\d+) pkgs=(\S+) DENY$", ln)
            if m: st["asked"].append((m.group(1), [x for x in m.group(3).split(",") if _PKG_RE.match(x)]))
        elif sec == "APPS" and ln.startswith("package:"):
            pk = ln.split(":", 1)[1].strip()
            if _PKG_RE.match(pk) and pk != "shop.blueroblox.app": st["installed"].append(pk)
    asked = []
    for t, pks in reversed(st["asked"]):                       # mới nhất trước, mỗi app 1 lần
        try: t = datetime.datetime.strptime(t, "%Y-%m-%dT%H:%M:%S%z").astimezone().isoformat(timespec="seconds")   # daemon ghi giờ UTC → giờ máy chủ
        except ValueError: pass
        for pk in pks:
            if pk not in seen: seen.add(pk); asked.append({"pkg": pk, "t": t})
    st["asked"] = asked[:30]; st["installed"] = sorted(set(st["installed"])); st["su"] = True
    return st

def _root_why(o):
    """27/11m · dòng LÝ DO khi cài cpsu hỏng: INSTALL_FAIL … / cảnh báo cpsu: … trước dòng cuối (dòng cuối thường chỉ là "STOPPED"
       của lệnh status — Android 9 báo mỗi "STOPPED" khiến không biết hỏng ở đâu)."""
    ln = [x.strip() for x in (o or "").splitlines() if x.strip()]
    why = next((x for x in ln if x.startswith("INSTALL_FAIL")), "") or next((x for x in ln if x.startswith("cpsu:")), "") or (ln[-1] if ln else "")
    if why and why != (ln[-1] if ln else "") and ln and ln[-1].startswith("STOPPED"): why += " (daemon không chạy)"
    return (why or "máy không trả lời")[-200:]

def _root_apply(p, quiet=False, restart=False):
    """Đưa máy về đúng cấu hình root đã lưu (p["root_on"], p["root_apps"]). Trả (ok, câu báo).
       restart=True (khách bấm Lưu trong 🔓 Root): máy chưa có root gốc → tự tắt → bật root → bật lại (~1 phút) rồi mới cài.
       restart=False (tự giữ root lúc máy vừa bật): chưa có root gốc thì chỉ báo — KHÔNG tự khởi động lại máy khách."""
    on, apps = bool(p.get("root_on")), [x for x in (p.get("root_apps") or []) if _PKG_RE.match(str(x))]
    ready = _su_ready(p)
    if not ready:                                 # máy chủ chưa có su: máy dùng KernelSU → bật / tắt quyền ngay trong app KernelSU, không khởi động lại
        ksu = _ksu_pkg(p)
        if ksu and (not on or _root_flag(p) is not False):
            if not restart: return True, "Máy dùng KernelSU — quyền root theo app do KernelSU giữ sau khi khởi động lại."
            return _ksu_sync(p, ksu, apps if on else [], quiet)
    if not on:
        r, _ = _root_sh(p, f"D={CPSU_DEV}\n[ -x $D/cpsu ] && $D/cpsu uninstall --dir $D\nrm -f $D/allow\necho ROOT_OFF_DONE\n", timeout=90)
        ok = "ROOT_OFF_DONE" in (r.stdout or "")
        return ok, ("Đã TẮT root — không app nào dùng được lệnh su." if ok else "Chưa tắt được root: " + ((r.stdout or "") + (r.stderr or "")).strip()[-160:])
    import tempfile
    files = _cpsu_local()
    if not ready:
        if not restart:
            return False, "Máy chưa bật root gốc — mở 🔓 Root rồi bấm Lưu (máy tự khởi động lại ~1 phút để bật root)."
        if not _root_enable_restart(p):
            ksu = _ksu_pkg(p)                     # bật root xong máy dùng KernelSU (MuMu Android 15) → bật quyền cho app ngay trong KernelSU
            if ksu: return _ksu_sync(p, ksu, apps, quiet)
            return False, "Đã khởi động lại máy để bật root nhưng máy vẫn chưa có lệnh su — báo admin kiểm tra máy này."
    r, is_root = _root_sh(p, f"md5sum {CPSU_DEV}/cpsu {CPSU_DEV}/su 2>/dev/null", timeout=30)
    have = r.stdout or ""
    push = [(fp, f"up_{key}") for key, fp in files.items() if CPSU_FILES[key][1] not in have]      # chỉ đẩy file khác bản
    fd, af = tempfile.mkstemp(suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f: f.write("".join(x + "\n" for x in apps))
    # adb chưa phải root (đi qua su của giả lập) → KHÔNG gắn đè su hệ thống (daemon tắt thì vẫn còn su gốc để quản lý máy)
    binds = f" --bind {CPSU_BINDS}" if is_root else ""
    sc = (f"D={CPSU_DEV}\nmkdir -p $D; chmod 700 $D\nNEW=0\n"
          "for f in cpsu su; do if [ -f $T/up_$f ]; then cp $T/up_$f $D/$f.new && chmod 755 $D/$f.new && mv -f $D/$f.new $D/$f && NEW=1; fi; done\n"
          "cp $T/allow $D/allow.new && chmod 600 $D/allow.new && mv -f $D/allow.new $D/allow\n"
          "[ \"$NEW\" = 1 ] && $D/cpsu uninstall --dir $D >/dev/null 2>&1\n"
          f"$D/cpsu install --dir $D{binds} --notify\n$D/cpsu status --dir $D\n")
    try: r, _ = _root_sh(p, sc, timeout=180, files=push + [(af, "allow")])
    finally:
        try: os.remove(af)
        except OSError: pass
    o = ((r.stdout or "") + (r.stderr or "")).strip()
    if "INSTALL_OK" not in o or "RUNNING" not in o:
        return False, "Chưa bật được root: " + _root_why(o)
    se = (re.search(r"selinux=(\w+)", o) or [None, "?"])[1]
    msg = f"Đã BẬT root cho {len(apps)} app" + (f": {', '.join(apps[:5])}{'…' if len(apps) > 5 else ''}" if apps else " (chưa chọn app nào — app xin root sẽ bị từ chối)")
    if se == "Enforcing": msg += " · ⚠ máy đang bật SELinux Enforcing — app có thể vẫn chưa dùng được su"
    if not quiet: print(f"   🔓 {p['name']}: {msg}", flush=True)
    return True, msg

def cmd_rootcfg(a):
    """rootcfg TÊN --get | --set --on/--off [--apps a,b,c] — công tắc root + danh sách app được dùng su (giao diện 🔓 Root)."""
    st, p = _need(a.name)
    if a.set:
        if a.on == a.off: print("ROOTCFG_FAIL chọn --on hoặc --off"); sys.exit(2)
        apps = []
        for x in (a.apps or "").split(","):
            x = x.strip()
            if not x: continue
            if not _PKG_RE.match(x): print(f"ROOTCFG_FAIL tên app không hợp lệ: {x[:60]}"); sys.exit(2)
            if x not in apps: apps.append(x)
        if len(apps) > 300: print("ROOTCFG_FAIL quá 300 app"); sys.exit(2)
        p["root_on"] = bool(a.on); p["root_apps"] = apps; save(st)        # lưu TRƯỚC: máy tắt / khởi động lại vẫn áp dụng đúng
        if not is_running(p["name"], p):
            print("ROOTCFG_OK Đã lưu — máy đang tắt, cấu hình root áp dụng khi máy bật."); return
        try: ok, msg = _root_apply(p, quiet=True, restart=True)
        except Exception as e: ok, msg = False, f"Chưa áp dụng được: {e}"
        print(("ROOTCFG_OK " if ok else "ROOTCFG_FAIL ") + msg)
        if not ok: sys.exit(1)
        return
    info = {"on": bool(p.get("root_on")), "apps": list(p.get("root_apps") or []), "running": False, "selinux": "?",
            "asked": [], "installed": [], "online": False, "su": None}
    if is_running(p["name"], p):
        try: info.update(_root_state(p)); info["online"] = True
        except Exception as e: info["error"] = str(e)[:200]
    if info.get("ksu"): info["apps"] = [x for x in info["apps"] if x not in KSU_SKIP]      # máy KernelSU: không hiện app KernelSU trong danh sách
    info["asked"] = [x for x in info["asked"] if x["pkg"] not in info["apps"]]
    print("ROOTCFG " + json.dumps(info, ensure_ascii=False))

def _root_keep(p, port=None):
    """Sau khi máy bật lại (tmpfs + gắn đè mất hết) / daemon chết: máy đang bật root theo app → cài lại. Không bật → bỏ qua."""
    p = rec(p["name"]) or p
    if not p.get("root_on"): return
    if port: p = dict(p, port=port)
    try:
        if not _su_ready(p) and _ksu_pkg(p): return           # KernelSU tự giữ quyền theo app sau khi máy khởi động lại
        r, _ = _root_sh(p, f"[ -x {CPSU_DEV}/cpsu ] && {CPSU_DEV}/cpsu status --dir {CPSU_DEV}", timeout=30)
        if "RUNNING" in (r.stdout or ""): return
        ok, msg = _root_apply(p, quiet=True)
        print(f"   🔓 {p['name']}: {'bật lại root theo app' if ok else msg}", flush=True)
    except Exception as e: print(f"   ⚠ {p['name']}: root theo app lỗi: {e}", flush=True)

# ---------- 🌐 PROXY RIÊNG TỪNG MÁY (22/11: khách tự điền IP:cổng:user:pass) ----------
# Trong máy: /data/adb/cbproxy/{cbproxy, conf.json, state.json, log} — cbproxy (Go, tĩnh, mã nguồn cbproxy/main.go) chạy ROOT:
# iptables (nat OUTPUT) bắt mọi kết nối TCP của app → proxy SOCKS5 / HTTP của khách. Proxy chết / sai → máy tự đi mạng thường,
# lành thì quay lại. UDP 443 (QUIC) chặn để app chuyển sang TCP. Trạng thái công khai /data/local/tmp/cbproxy.json (adb thường đọc,
# không có mật khẩu). Cấu hình (có mật khẩu) chỉ nằm ở phones.json của máy chủ + trong máy của chính khách — KHÔNG lên web.
CBPX_FILE = ("cbproxy-x86_64", "37ea56176ecac275a2037cfd35f07ff8")
CBPX_FILE_ARM64 = ("cbproxy-arm64", "7d40905f9f33c0c9848dd8f7be75e5bd")   # 05/12 · dựng từ cbproxy/main.go (Go 1.24.7, GOARCH=arm64) cho máy thật ARM64
CBPX_VER = "02.01b"                       # 02/01r9 · #185 đổi IP là đóng kết nối cũ đang rảnh (trang mở lại ra IP mới ngay); 02/01r8 · #186 hỏi tên miền cũng đi qua IP mới
CBPX_DEV = "/data/adb/cbproxy"
CBPX_PUB = "/data/local/tmp/cbproxy.json"
_PX_HOST = re.compile(r"^(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$")
_PX_SAFE = re.compile(r"^[^\x00-\x1f\x7f]{0,255}$")

def _px_parse(text, kind="auto"):
    """Chuỗi khách dán → {kind, host, port, user, pass}. Nhận: IP:cổng · IP:cổng:user:pass · user:pass@IP:cổng · socks5://… · http://…
       Lỗi → ValueError (câu báo cho khách)."""
    s = str(text or "").strip()
    kind = str(kind or "auto").strip().lower()
    if kind not in ("auto", "socks5", "http"): raise ValueError("Kiểu proxy phải là Tự nhận / SOCKS5 / HTTP.")
    if not s: raise ValueError("Chưa nhập proxy.")
    if len(s) > 600 or any(ord(ch) < 32 for ch in s): raise ValueError("Proxy có ký tự lạ.")
    m = re.match(r"^(socks5h?|socks|http|https)://(.*)$", s, re.I)
    if m:
        sc = m.group(1).lower()
        if sc == "https": raise ValueError("Chưa hỗ trợ proxy HTTPS (mã hoá tới proxy) — dùng HTTP hoặc SOCKS5.")
        kind = "http" if sc == "http" else "socks5"
        s = m.group(2).rstrip("/")
    user = pw = ""
    if "@" in s:
        cred, _, hp = s.rpartition("@")
        user, _, pw = cred.partition(":")
        s = hp
        if s.startswith("["):                                       # [IPv6]:cổng
            h, _, rest = s[1:].partition("]"); port = rest.lstrip(":")
        else: h, _, port = s.rpartition(":")
    else:
        if s.startswith("["): raise ValueError("Chưa hỗ trợ proxy IPv6 — dùng địa chỉ IPv4 hoặc tên miền.")
        parts = s.split(":")
        if len(parts) < 2: raise ValueError("Thiếu cổng — nhập dạng IP:cổng hoặc IP:cổng:user:pass.")
        if len(parts) == 4 and not parts[1].strip().isdigit() and parts[3].strip().isdigit() and re.match(r"^\d{1,3}(\.\d{1,3}){3}$", parts[2].strip()):
            parts = [parts[2], parts[3], parts[0], parts[1]]           # nơi bán ghi kiểu user:pass:IP:cổng → đảo lại
        h, port = parts[0], parts[1]
        if len(parts) >= 3: user = parts[2]; pw = ":".join(parts[3:])
    h = h.strip().strip("[]")
    try: port = int(str(port).strip())
    except ValueError: raise ValueError("Cổng proxy phải là số (1–65535).")
    if not 1 <= port <= 65535: raise ValueError("Cổng proxy phải từ 1 đến 65535.")
    import ipaddress
    try: ip = ipaddress.ip_address(h)
    except ValueError: ip = None
    if ip is not None:
        if ip.version == 6: raise ValueError("Chưa hỗ trợ proxy IPv6 — dùng địa chỉ IPv4 hoặc tên miền.")
        if ip.is_loopback or ip.is_unspecified or ip.is_multicast: raise ValueError("Địa chỉ proxy không hợp lệ.")
    elif not _PX_HOST.match(h) or re.match(r"^[\d.]+$", h): raise ValueError("Địa chỉ proxy không hợp lệ (IP hoặc tên miền).")
    if not (_PX_SAFE.match(user) and _PX_SAFE.match(pw)): raise ValueError("User / mật khẩu proxy quá dài hoặc có ký tự lạ.")
    return {"kind": kind, "host": h, "port": port, "user": user, "pass": pw}

def _px_mask(px):
    if not px: return ""
    hp = f"[{px['host']}]" if ":" in px["host"] else px["host"]
    return f"{hp}:{px['port']}" + (f":{px['user']}:••••" if px.get("user") or px.get("pass") else "")

def _px_resolve(host):
    """IPv4 của proxy (máy chủ tự phân giải tên miền; trong máy Android không cần DNS)."""
    import socket, ipaddress
    try:
        ip = ipaddress.ip_address(host)
        return [str(ip)] if ip.version == 4 else []
    except ValueError: pass
    out = []
    try:
        for fam, _, _, _, sa in socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM):
            if sa[0] not in out: out.append(sa[0])
    except OSError: pass
    return out[:4]

def _px_local():
    """File cbproxy trên máy chủ (tải từ GitHub nếu thiếu / sai md5 — md5 ghim ở đây, file lạ không dùng)."""
    import urllib.request
    os.makedirs(CPSU_DIR, exist_ok=True)
    fn, want = CBPX_FILE; fp = os.path.join(CPSU_DIR, fn)
    if _fmd5(fp) == want: return fp
    for url, hdr in ((CPSU_API + fn, {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
                     (CPSU_RAW + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"})):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=120) as r: d = r.read()
            if hashlib.md5(d).hexdigest() == want:
                with open(fp + ".tmp", "wb") as f: f.write(d)
                os.replace(fp + ".tmp", fp); return fp
        except Exception: pass
    raise RuntimeError(f"máy chủ chưa có file {fn} đúng bản — tải windows/{fn} lên GitHub rồi thử lại")

def _px_root(p, script, files=(), timeout=120):
    """Chạy script bằng ROOT trong máy: adb là root / su (như Root theo app); máy KernelSU (Android 15, adb không có su) → "adb root"
       đúng 1 lần rồi "adb unroot" (như nới bộ nhớ). Script phải in PX_END ở cuối. Trả chữ in ra hoặc None (không có root)."""
    r, _ = _root_sh(p, script, timeout=timeout, files=files)
    o = (r.stdout or "") + (r.stderr or "")
    if "PX_END" in o: return o
    if not DG_ADBROOT: return None
    s_ = serial(p); port = p["port"]; rooted = False; o = ""
    def back_up():
        for _ in range(10):
            time.sleep(1.5)
            if _adb_fresh(port): return True
        return False
    try:
        rr = adb("-s", s_, "root", timeout=20); o0 = ((rr.stdout or "") + " " + (rr.stderr or "")).lower()
        if "as root" not in o0 or "cannot" in o0: return None
        rooted = True
        if back_up():
            r, _ = _root_sh(p, script, timeout=timeout, files=files); o = (r.stdout or "") + (r.stderr or "")
    except Exception: o = ""
    finally:
        if rooted:
            try: adb("-s", s_, "unroot", timeout=20); back_up()
            except Exception: pass
    return o if "PX_END" in o else None

def _px_state(p):
    """Trạng thái proxy trong máy (adb THƯỜNG, không cần root): {mode, ip, ms, err, kind, age…} · None = chưa từng bật / không đọc được."""
    try: o = ashell(p["name"], f"cat {CBPX_PUB} 2>/dev/null; echo; echo NOW=$(date +%s)", port=p.get("port"), timeout=20).stdout or ""
    except Exception: return None
    now = re.search(r"NOW=(\d+)", o); j = None
    for ln in o.splitlines():
        ln = ln.strip()
        if ln.startswith("{"):
            try: j = json.loads(ln)
            except ValueError: j = None
    if not isinstance(j, dict): return None
    age = (int(now.group(1)) - int(j.get("beat") or 0)) if now and j.get("beat") else None
    j["age"] = age
    j["alive"] = bool(age is not None and age < 30 and j.get("mode") in ("proxy", "direct"))
    return {k: j.get(k) for k in ("mode", "kind", "ip", "ms", "err", "since", "ok_at", "fail_at", "via", "direct", "refused", "rules", "alive", "age", "ver", "dns", "dns_ban")}

def _px_apply(p, quiet=False):
    """Đưa máy về đúng proxy đã lưu (p["proxy"]): có → đẩy cbproxy + cấu hình, bật; không có → tắt + gỡ iptables. Trả (ok, câu báo, trạng thái)."""
    px = p.get("proxy")
    if not px:
        o = _px_root(p, f"D={CBPX_DEV}\n[ -x $D/cbproxy ] && $D/cbproxy down -d $D\nrm -f $D/conf.json {CBPX_PUB}\necho PX_END\n", timeout=60)
        if o is None: return False, "Máy không cho máy chủ quyền root để tắt proxy — khởi động lại máy là proxy tự tắt.", None
        return True, "Đã TẮT proxy — máy đi mạng thường.", None
    ips = _px_resolve(px["host"])
    if not ips: return False, f"Không tìm được IP của proxy {px['host']} — kiểm tra lại địa chỉ.", None
    import tempfile
    binp = _px_local()
    conf = {"kind": px.get("kind") or "auto", "host": px["host"], "ips": ips, "port": int(px["port"]), "user": px.get("user") or "", "pass": px.get("pass") or ""}
    if px.get("vpn"): conf["dns"] = True      # 02/01r8 · #186: Thay đổi IP máy → hỏi tên miền cũng đi qua IP mới
    # 02/01r7 · #181: bỏ chế độ « rớt VPN thì ngắt mạng » — cbproxy luôn tự về mạng thường khi proxy / VPN rớt
    fd, cf = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(conf, f)
    # 1 lần chạy root duy nhất (máy KernelSU: mỗi lần = adbd khởi động lại 2 lần) — file cbproxy luôn đẩy kèm (2,8MB qua adb nội bộ, < 1 giây),
    # trong máy chỉ thay khi md5 khác bản ghim
    sc = (f"D={CBPX_DEV}\nmkdir -p $D; chmod 700 $D\n"
          f"if [ \"$(md5sum $D/cbproxy 2>/dev/null | cut -d' ' -f1)\" != \"{CBPX_FILE[1]}\" ]; then "
          "cp $T/up_cbproxy $D/cbproxy.new && chmod 755 $D/cbproxy.new && mv -f $D/cbproxy.new $D/cbproxy; fi\n"
          "cp $T/conf.json $D/conf.json && chmod 600 $D/conf.json\n"
          "$D/cbproxy up -c $D/conf.json -d $D\necho PX_END\n")
    try: o = _px_root(p, sc, files=[(binp, "up_cbproxy"), (cf, "conf.json")], timeout=120)
    finally:
        try: os.remove(cf)
        except OSError: pass
    if o is None: return False, "Máy chưa có quyền root cho máy chủ (cần để bật proxy) — bấm 🔓 Root máy rồi thử lại.", None
    j = None
    for ln in o.splitlines():
        ln = ln.strip()
        if ln.startswith("{") and '"ok"' in ln:
            try: j = json.loads(ln)
            except ValueError: pass
    if not isinstance(j, dict): return False, "Chưa bật được proxy: " + (o.replace("PX_END", "").strip().splitlines() or ["máy không trả lời"])[-1][:200], None
    stt = j.get("state") or {}
    if not j.get("ok"): return False, "Chưa bật được proxy: " + str(j.get("err") or stt.get("err") or "lỗi lạ")[:200], stt
    if stt.get("mode") == "proxy":
        msg = f"Đã BẬT proxy — IP ra: {stt.get('ip') or '?'} · {int(stt.get('ms') or 0)} ms"
    else:
        msg = "Đã lưu proxy nhưng proxy CHƯA dùng được (" + str(stt.get("err") or "không nối được")[:160] + ") — máy đang đi mạng thường, tự thử lại mỗi 15 giây."
    if not quiet: print(f"   🌐 {p['name']}: {msg}", flush=True)
    return True, msg, stt

def _vpnctl():
    """Tải mô-đun cbvpnctl (cùng thư mục phonectl.py). Máy chủ đời cũ chưa có file → None."""
    try:
        import cbvpnctl
        return cbvpnctl
    except ImportError:
        return None

def _vpn_ghi(name, sua):
    """Đọc lại phones.json ngay trước khi ghi để không đè mất thay đổi của lệnh khác trong lúc chờ."""
    st = load()
    p = rec(name, st)
    if not p:
        return None
    sua(p)
    save(st)
    return p

def _vpn_px_err(vc, msg, mac_dinh="Chưa áp dụng được thay đổi IP vào máy, thử lại sau."):
    """Biến lỗi _px_apply thành câu tiếng Việt thường cho khách, không lộ tên kỹ thuật."""
    s = str(msg or "").strip()
    if "quyền root" in s.lower():
        return "Máy chưa có quyền root — bấm Root máy rồi thử lại."
    if "proxy" in s.lower():
        return mac_dinh
    return vc.sach_loi(s, mac_dinh) if hasattr(vc, "sach_loi") else mac_dinh

def _vpn_ensure_server(p):
    """Bảo đảm cbvpn trên máy chủ biết máy đang bật VPN (sau chuyển máy chủ hoặc mất may.json)."""
    name = p["name"]
    v = p.get("vpn")
    if not isinstance(v, dict) or not v.get("cc"): return
    vc = _vpnctl()
    if not vc: return
    try:
        import urllib.parse
        q = "/may?ten=" + urllib.parse.quote(name, safe="")
        rm = vc.goi(HOME, "GET", q, timeout=5)
        if not rm.get("ok") and rm.get("ma") == "tat":
            ok_s, _ = vc.san_sang(HOME)
            if not ok_s: return
            rm = vc.goi(HOME, "GET", q, timeout=5)
        may = rm.get("may") if isinstance(rm.get("may"), dict) else {}
        if rm.get("ok") and not may.get("on"):
            p_now = rec(name)
            if not p_now:
                vc.bo(HOME, name)
                return
            v_now = p_now.get("vpn")
            if not isinstance(v_now, dict) or not v_now.get("cc"):
                return
            vc.goi(HOME, "POST", "/dat", {
                "may": name, "mk": v_now.get("mk") or "", "cc": v_now.get("cc") or "",
                "xoay": v_now.get("xoay") or "giu", "phut": int(v_now.get("phut") or 30), "ngat": False,
            }, timeout=50)
    except Exception:
        pass

def _proxy_keep(p, port=None):
    """Máy vừa bật lại (iptables + tiến trình trong máy mất hết) / tiến trình proxy chết → bật lại. Máy không đặt proxy → bỏ qua."""
    p = rec(p["name"]) or p
    if not p.get("proxy"): return
    if port: p = dict(p, port=port)
    if p.get("vpn"): _vpn_ensure_server(p)
    try:
        s = _px_state(p)
        if s and s.get("alive") and (s.get("ver") == CBPX_VER or not p.get("vpn")): return
        if s and s.get("alive"): print(f"   🌐 {p['name']}: cbproxy {s.get('ver') or '?'} → {CBPX_VER}", flush=True)
        if s and s.get("mode") == "crashed" and (s.get("age") or 0) < 1800: return       # vừa hỏng (VD máy không có iptables) → 30 phút mới thử lại
        ok, msg, _ = _px_apply(p, quiet=True)
        print(f"   🌐 {p['name']}: {'bật lại proxy · ' + msg if ok else msg}", flush=True)
    except Exception as e: print(f"   ⚠ {p['name']}: proxy lỗi: {e}", flush=True)

def cmd_proxy(a):
    """proxy TÊN --get | --set (--url "IP:cổng:user:pass" | --url-stdin) [--kind auto|socks5|http] | --off | --again — proxy riêng của máy (🌐 Proxy).
       cpapi đưa proxy qua stdin (--url-stdin): mật khẩu proxy không nằm trên dòng lệnh."""
    st, p = _need(a.name)
    if a.set or a.off or a.again:
        if a.set:
            url = sys.stdin.buffer.readline().decode("utf-8", "replace").strip() if a.url_stdin else a.url
            try: px = _px_parse(url, a.kind)
            except ValueError as e: print(f"PROXY_FAIL {e}"); sys.exit(2)
            if p.get("vpn") or (p.get("proxy") or {}).get("vpn"):
                try:
                    vc = _vpnctl()
                    if vc: vc.bo(HOME, p["name"])
                except Exception: pass
                p.pop("vpn", None); p.pop("proxy_khach", None)
            p["proxy"] = px
        elif a.off:
            if p.get("vpn") or (p.get("proxy") or {}).get("vpn"):
                print("PROXY_FAIL Máy đang dùng Thay đổi IP máy — tắt ở công cụ đó."); sys.exit(1)
            had = bool(p.pop("proxy", None))
        elif not p.get("proxy"): print("PROXY_FAIL Máy chưa đặt proxy."); sys.exit(2)
        if not a.again: save(st)                                   # lưu TRƯỚC: máy tắt / khởi động lại vẫn áp dụng đúng
        if not is_running(p["name"], p):
            print("PROXY_OK " + ("Đã tắt proxy." if a.off else "Đã lưu — máy đang tắt, proxy tự bật khi máy bật.")); return
        if a.off and not had:
            s = None
            try: s = _px_state(p)
            except Exception: pass
            if not s or (s.get("mode") in ("off", "crashed") or not s.get("alive")):
                print("PROXY_OK Máy không dùng proxy — đang đi mạng thường."); return
        try: ok, msg, _ = _px_apply(p, quiet=True)
        except Exception as e: ok, msg = False, f"Chưa áp dụng được: {e}"
        print(("PROXY_OK " if ok else "PROXY_FAIL ") + msg)
        if not ok: sys.exit(1)
        return
    px = p.get("proxy") or None
    if px and px.get("vpn"):
        info = {"set": False, "vpn": True, "kind": "auto", "show": "", "host": "", "port": 0, "user": "",
                "has_pass": False, "online": is_running(p["name"], p), "state": None}
        print("PROXY " + json.dumps(info, ensure_ascii=False)); return
    info = {"set": bool(px), "kind": (px or {}).get("kind") or "auto", "show": _px_mask(px), "host": (px or {}).get("host") or "",
            "port": (px or {}).get("port") or 0, "user": (px or {}).get("user") or "", "has_pass": bool((px or {}).get("pass")),
            "online": False, "state": None}
    if is_running(p["name"], p):
        info["online"] = True
        try: info["state"] = _px_state(p)
        except Exception as e: info["error"] = str(e)[:200]
    print("PROXY " + json.dumps(info, ensure_ascii=False))

def cmd_vpn(a):
    """vpn TÊN --get [--gon] | --stdin — Thay đổi IP máy (02/01r5 · #173)."""
    _, p0 = _need(a.name)
    name = p0["name"]
    vc = _vpnctl()
    if not vc:
        msg_old = "Máy chủ đang cập nhật công cụ đổi IP, thử lại sau ít phút."
        if a.get:
            print("VPN " + json.dumps({"ok": False, "loi": msg_old}, ensure_ascii=False))
        else:
            print("VPN_FAIL " + msg_old)
        sys.exit(1)
    if a.get:
        info = vc.trang(HOME, name, luu=p0.get("vpn"), nuoc=not a.gon)
        print("VPN " + json.dumps(info, ensure_ascii=False))
        return
    raw = sys.stdin.buffer.readline().decode("utf-8", "replace").strip()
    try: req = json.loads(raw) if raw else {}
    except ValueError: print("VPN_FAIL Dữ liệu yêu cầu không hợp lệ."); sys.exit(1)
    if not isinstance(req, dict): print("VPN_FAIL Dữ liệu yêu cầu không hợp lệ."); sys.exit(1)
    act = str(req.get("do") or "").strip().lower()
    if act == "dat":
        cc = str(req.get("cc") or "").strip().upper()
        cc = vc.ma_vao(cc) if hasattr(vc, "ma_vao") else cc              # 02/01r8 · #183: XT (« IP tốt nhất ») = XR của cbvpn
        if not re.match(r"^[A-Z]{2}$", cc):
            print("VPN_FAIL Mã nước phải gồm đúng 2 chữ cái."); sys.exit(1)
        xoay = str(req.get("xoay") or "giu").strip().lower()
        if xoay not in ("giu", "phien", "phut"):
            print("VPN_FAIL Chế độ xoay IP không hợp lệ."); sys.exit(1)
        try: phut = int(req.get("phut") if req.get("phut") is not None else 30)
        except (TypeError, ValueError): phut = 30
        phut = max(5, min(240, phut))
        ok_s, err_s = vc.san_sang(HOME)
        if not ok_s:
            print("VPN_FAIL " + (vc.sach_loi(err_s) if hasattr(vc, "sach_loi") else str(err_s or "Công cụ đổi IP chưa sẵn sàng."))); sys.exit(1)
        cur_v = p0.get("vpn") if isinstance(p0.get("vpn"), dict) else {}
        mk = str(cur_v.get("mk") or "") or vc.mk_moi()
        res = vc.goi(HOME, "POST", "/dat", {
            "may": name, "mk": mk, "cc": cc, "xoay": xoay, "phut": phut, "ngat": False,      # 02/01r7 · #181: không bao giờ ngắt mạng của máy
        }, timeout=50)
        if not res.get("ok"):
            print("VPN_FAIL " + vc.cau_loi(res, cc=cc)); sys.exit(1)
        new_px = vc.px_cho(name, mk, "10.0.2.2")
        same_px = [False]
        def _sua_dat(p):
            old_px = p.get("proxy") if isinstance(p.get("proxy"), dict) else None
            same_px[0] = bool(
                old_px and old_px.get("vpn")
                and old_px.get("host") == new_px["host"]
                and int(old_px.get("port") or 0) == int(new_px["port"])
                and old_px.get("user") == new_px["user"]
                and old_px.get("pass") == new_px["pass"]
                and not old_px.get("ngat")
            )
            if old_px and not old_px.get("vpn"):
                p["proxy_khach"] = old_px
            p["vpn"] = {"cc": cc, "xoay": xoay, "phut": phut, "ngat": False, "mk": mk}
            p["proxy"] = new_px
        p_new = _vpn_ghi(name, _sua_dat)
        if not p_new:
            vc.bo(HOME, name)
            print("VPN_FAIL Máy không còn tồn tại."); sys.exit(1)
        if not same_px[0] and is_running(p_new["name"], p_new):
            try: ok_a, msg_a, _ = _px_apply(p_new, quiet=True)
            except Exception: ok_a, msg_a = False, "Chưa áp dụng được thay đổi IP vào máy, thử lại sau."
            if not ok_a:
                print("VPN_FAIL " + _vpn_px_err(vc, msg_a)); sys.exit(1)
        may = res.get("may") if isinstance(res.get("may"), dict) else {}
        ms = int(may.get("ms") or 0)
        # 02/01r7 · #180: câu báo dùng nước thật trong res["may"]["cc"]
        tn = vc.ten_chon(may, cc) if hasattr(vc, "ten_chon") else vc.ten_nuoc(str(may.get("cc") or cc))
        print(f"VPN_OK Đã đổi sang IP {tn} · {ms} ms" if ms else f"VPN_OK Đã đổi sang IP {tn}")
        return
    if act == "tat":
        vc.bo(HOME, name)
        def _sua_tat(p):
            p.pop("vpn", None)
            khach = p.pop("proxy_khach", None)
            if khach:
                p["proxy"] = khach
            elif isinstance(p.get("proxy"), dict) and p["proxy"].get("vpn"):
                p.pop("proxy", None)
        p_new = _vpn_ghi(name, _sua_tat)
        if not p_new:
            print("VPN_FAIL Máy không còn tồn tại."); sys.exit(1)
        if is_running(p_new["name"], p_new):
            try: ok_a, msg_a, _ = _px_apply(p_new, quiet=True)
            except Exception: ok_a, msg_a = False, "Chưa áp dụng được thay đổi IP vào máy, thử lại sau."
            if not ok_a:
                print("VPN_FAIL " + _vpn_px_err(vc, msg_a)); sys.exit(1)
        print("VPN_OK Đã tắt — máy dùng lại IP thường.")
        return
    if act == "doi":
        if not p0.get("vpn"):
            print("VPN_FAIL Máy chưa bật Thay đổi IP máy."); sys.exit(1)
        res = vc.goi(HOME, "POST", "/doi", {"may": name}, timeout=50)
        if not res.get("ok"):
            print("VPN_FAIL " + vc.cau_loi(res, mac_dinh="Chưa đổi được IP mới, thử lại sau ít phút.")); sys.exit(1)
        p_new = rec(name)
        if not p_new:
            vc.bo(HOME, name)
            print("VPN_FAIL Máy không còn tồn tại."); sys.exit(1)
        may = res.get("may") if isinstance(res.get("may"), dict) else {}
        cc_luu = str((p_new.get("vpn") or {}).get("cc") or "").strip().upper()
        ms = int(may.get("ms") or 0)
        # 02/01r7 · #180: câu báo dùng nước thật trong res["may"]["cc"]
        tn = vc.ten_chon(may, cc_luu) if hasattr(vc, "ten_chon") else vc.ten_nuoc(str(may.get("cc") or cc_luu))
        print(f"VPN_OK Đã đổi sang IP {tn} mới · {ms} ms" if ms else f"VPN_OK Đã đổi sang IP {tn} mới")
        return
    if act == "cai":
        cur_v0 = p0.get("vpn")
        if not isinstance(cur_v0, dict):
            print("VPN_FAIL Máy chưa bật Thay đổi IP máy."); sys.exit(1)
        xoay = str(req.get("xoay") if req.get("xoay") is not None else cur_v0.get("xoay") or "giu").strip().lower()
        if xoay not in ("giu", "phien", "phut"):
            print("VPN_FAIL Chế độ xoay IP không hợp lệ."); sys.exit(1)
        try: phut = int(req.get("phut") if req.get("phut") is not None else cur_v0.get("phut") or 30)
        except (TypeError, ValueError): phut = 30
        phut = max(5, min(240, phut))
        res = vc.goi(HOME, "POST", "/cai", {"may": name, "xoay": xoay, "phut": phut, "ngat": False}, timeout=20)
        if not res.get("ok"):
            print("VPN_FAIL " + vc.cau_loi(res, mac_dinh="Chưa lưu được cài đặt đổi IP, thử lại sau.")); sys.exit(1)
        ngat_doi = [False]
        def _sua_cai(p):
            cv = p.get("vpn")
            if not isinstance(cv, dict):
                return
            px_v = p["proxy"] if isinstance(p.get("proxy"), dict) and p["proxy"].get("vpn") else {}
            ngat_doi[0] = bool(cv.get("ngat") or px_v.get("ngat"))      # 02/01r7 · #181: máy còn giữ chế độ ngắt mạng của bản cũ → gỡ và áp lại
            cv["xoay"] = xoay; cv["phut"] = phut; cv["ngat"] = False
            px_v.pop("ngat", None)
        p_new = _vpn_ghi(name, _sua_cai)
        if not p_new:
            vc.bo(HOME, name)
            print("VPN_FAIL Máy không còn tồn tại."); sys.exit(1)
        if ngat_doi[0] and is_running(p_new["name"], p_new):
            try: ok_a, msg_a, _ = _px_apply(p_new, quiet=True)
            except Exception: ok_a, msg_a = False, "Chưa áp dụng được thay đổi IP vào máy, thử lại sau."
            if not ok_a:
                print("VPN_FAIL " + _vpn_px_err(vc, msg_a)); sys.exit(1)
        print("VPN_OK Đã lưu cài đặt đổi IP.")
        return
    print("VPN_FAIL Yêu cầu đổi IP không hợp lệ."); sys.exit(1)

def _proxy_later(name):
    """Lệnh nền (tách khỏi lệnh đang chạy): chờ Android của máy vừa bật lại lên → bật lại proxy (proxykeep TÊN --wait)."""
    for fl in (0x00000008 | 0x00000200 | NOWIN, 0) if os.name == "nt" else (0,):
        try:
            subprocess.Popen([sys.executable, os.path.abspath(__file__), "proxykeep", name, "--wait"], cwd=HOME, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=fl, close_fds=True)
            return True
        except OSError: continue
    return False

def cmd_proxykeep(a):
    """proxykeep [TÊN | --all] [--wait] — bật lại proxy cho máy đang chạy mà tiến trình proxy chưa chạy (vòng canh của cloudphoned).
       --wait (1 máy, sau khi khởi động lại): chờ Android lên (tối đa BOOT_WAIT) rồi mới kiểm."""
    if a.wait and a.name:
        p = rec(a.name)
        if not p or not p.get("proxy"): return
        t0 = time.time()
        while time.time() - t0 < BOOT_WAIT:
            if is_running(p["name"], p) and android_ready(p["port"], 20): break
            time.sleep(5)
        else: return
        time.sleep(5)                                            # Android vừa lên: chờ dịch vụ mạng ổn định
    v = vms(); n = 0
    for p in load()["phones"]:
        if not p.get("proxy") or not (a.all or p["name"] == a.name): continue
        if not is_running(p["name"], p, v): continue
        _proxy_keep(p); n += 1
    print(f"PROXYKEEP {n} máy có proxy")

def cmd_capacity(a):
    st = load(); tot, av = mem()
    print(f"Windows: RAM {tot:.1f} GB (còn trống {av:.1f} GB, chừa {RESERVE:g} GB) · CPU {os.cpu_count()} luồng · {EMU_NAME}: {MEMU or 'KHÔNG THẤY'}"
          f" · 1 máy tối đa {MAX_RAM:g}GB · {MAX_CPU} nhân")
    nz = sum(1 for p in st["phones"] if _asleep(p))
    print(f"Đã cấp:  RAM {sum(float(p['ram']) for p in st['phones']):.1f} GB  ({len(st['phones'])} máy)"
          + (f" · {nz} máy đang ngủ (chừa {_sleep_ram(st):.1f} GB = {_sleep_factor():.0%} RAM cấp, để bật lại)" if nz else ""))

def cmd_list(a):
    st = load(); v = vms()
    if not st["phones"]: print("(chưa có máy nào)"); return
    for p in st["phones"]:
        i = IDX(p, v); on = is_running(p['name'], p, v)       # chữ cuối dòng "chạy" = đang chạy (run.py đọc) — máy ngủ ghi "ngủ"
        print(f"{p['name']:<16} #{'?' if i is None else i:<3} cổng {p['port']:<6} {p['ram']}G/{p['cpu']}  hết hạn {fmt(parse_dt(p['expires']))}  {'chạy' if on else 'ngủ' if _asleep(p) else 'tắt'}")

# ---------- KHỞI ĐỘNG LẠI CẢ MÁY CHỦ (admin bấm trên web → cpapi → rebootserver) ----------
RB_F = os.path.join(HOME, "redroid", "reboot_hold.json")      # máy khách đang GIỮ (hold) để khởi động lại máy chủ
def _uptime():
    """Số giây từ lúc Windows bật (GetTickCount64 — phải đặt kiểu trả về 64 bit, mặc định ctypes cắt còn 32 bit → sai sau 24 ngày)."""
    try:
        f = ctypes.windll.kernel32.GetTickCount64; f.restype = ctypes.c_uint64; return f() / 1000.0
    except Exception:
        try: return float(open("/proc/uptime").read().split()[0])
        except Exception: return 0.0
def _boot_time(): return time.time() - _uptime()
def _autologon():
    """Windows tự đăng nhập (bảng CloudBlue → 🔑) — không có thì khởi động lại sẽ dừng ở màn hình mật khẩu."""
    if os.name != "nt": return False
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon")
        try: v, _ = winreg.QueryValueEx(k, "AutoAdminLogon")
        finally: winreg.CloseKey(k)
        return str(v).strip() == "1"
    except Exception: return False
def _autostart():
    """Bảng CloudBlue tự mở khi đăng nhập: tác vụ BlueRoblox (nút 🔑) hoặc lối tắt Startup (setup.ps1)."""
    if os.name != "nt": return False
    lnk = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs\StartUp\BlueRoblox.lnk")
    return os.path.isfile(lnk) or run(["schtasks", "/query", "/tn", "BlueRoblox"], 30).returncode == 0
def _reboot_release(force=False):
    """Trả các máy khách đã giữ để khởi động lại máy chủ: khi Windows ĐÃ khởi động lại, hoặc quá 15 phút vẫn chưa khởi động lại
       (lệnh bị huỷ), hoặc force. Gọi đầu bootall (bảng chạy mỗi phút + lúc Windows vừa lên) → máy bật lại."""
    try: d = json.load(open(RB_F, encoding="utf-8"))
    except Exception: return []
    up = _uptime()
    rebooted = (up > 0 and up + 30 < float(d.get("up") or 0)) or _boot_time() > float(d.get("boot") or 0) + 120
    if not (force or rebooted or time.time() - float(d.get("t") or 0) > 900): return []
    names = [n for n in (d.get("names") or []) if isinstance(n, str)]
    for nm in names: set_hold(nm, False)
    try: os.remove(RB_F)
    except OSError: pass
    if names: print(f"↺ Trả {len(names)} máy khách đã giữ lúc khởi động lại máy chủ → bật lại", flush=True)
    return names
def cmd_serverinfo(a):
    st = load(); v = vms()
    print("SERVERINFO " + json.dumps({"node": CONF.get("NODE_ID", ""), "emu": EMU_NAME, "autologon": _autologon(), "autostart": _autostart(),
          "uptime_h": round(_uptime() / 3600, 1), "running": sum(1 for x in v.values() if x["running"]), "phones": len(st["phones"]),
          "sleeping": sum(1 for p in st["phones"] if _asleep(p)), "pending": os.path.isfile(RB_F),
          "boot_par": _bootall_par(), "boot_gap": BOOT_GAP, "boot_rescue": BOOT_RESCUE_S, "ver": PCTL_SUB,
          "idle_h": IDLE_H if IDLE_H > 0 and IDLE_MIN > 0 and not _ngu_off() else 0, "idle_min": IDLE_MIN, "ngu_off": _ngu_off()}, ensure_ascii=False))
def _ngu_off():
    """10/12c: lượt đo gần nhất (cloudphoned) chạy --khong-ngu = web đang TẮT ngủ đông."""
    try:
        with open(IDLE_F, encoding="utf-8") as f: return (json.load(f) or {}).get("_ngu") == 0
    except Exception: return False
def _soft_off_all(wait=90, quiet=False):
    """17/11f — TẮT ÊM mọi máy đang chạy trước khi khởi động lại / tắt máy chủ (KHÔNG mất dữ liệu): từng máy `sync` (ghi hết dữ liệu đang
       chờ xuống đĩa) rồi cho ANDROID tự tắt (reboot -p: đóng app, gỡ ổ dữ liệu sạch rồi mới tắt) — mọi máy làm CÙNG LÚC. Trước: lệnh tắt
       của giả lập = rút điện ngang → file đang ghi dở có thể hỏng (sổ khoá Android 16/11). Quá `wait` giây còn máy chưa tắt → tắt bằng
       giả lập như cũ. Trả (số máy đang chạy lúc đầu, số máy còn chạy sau cùng)."""
    import threading
    v = vms(); st = load()
    run_ = [(i, x) for i, x in sorted(v.items()) if x.get("running")]
    if not run_: return 0, 0
    byname = {p["name"]: p for p in st["phones"]}
    def off(i, x):
        try:
            p = byname.get(x["name"]) or {"name": x["name"], "port": port_of(i)}
            try: adb("-s", serial(p), "shell", "sync", timeout=8)
            except Exception: pass
            _android_off(p)
        except Exception: pass
    t0 = time.time(); left = len(run_)
    for i, x in run_: threading.Thread(target=off, args=(i, x), daemon=True).start()     # mọi máy cùng lúc; không chờ từng luồng (máy treo không giữ chân)
    time.sleep(3)
    while time.time() - t0 < wait:
        left = sum(1 for x in vms().values() if x["running"])
        if not left: break
        time.sleep(3)
    if left:
        if not quiet: print(f"   ({left} máy chưa tự tắt sau {int(wait)} giây → tắt bằng {EMU_NAME})", flush=True)
        memuc("stopall", timeout=150); t0 = time.time()
        while time.time() - t0 < 60:
            left = sum(1 for x in vms().values() if x["running"])
            if not left: break
            time.sleep(3)
    return len(run_), left
def _reboot_hold():
    """GIỮ (hold) mọi máy chưa bị giữ + ghi reboot_hold.json → bảng / cloudphoned không tự bật lại giữa lúc tắt. Windows lên lại (hoặc quá
       15 phút không khởi động lại) → bootall trả hết (_reboot_release). Trả (tên các máy vừa giữ, số máy đang chạy)."""
    st = load(); v = vms()
    names = [p["name"] for p in st["phones"] if not p.get("hold")]       # giữ MỌI máy chưa bị giữ → bảng (bootall mỗi phút) không bật lại giữa chừng
    nrun = sum(1 for p in st["phones"] if not p.get("hold") and is_running(p["name"], p, v))
    os.makedirs(os.path.dirname(RB_F), exist_ok=True)
    old = []
    try: old = [n for n in (json.load(open(RB_F, encoding="utf-8")).get("names") or []) if isinstance(n, str)]    # lần giữ trước chưa trả → giữ tiếp tên cũ
    except Exception: pass
    json.dump({"names": sorted(set(names) | set(old)), "boot": _boot_time(), "up": _uptime(), "t": time.time()}, open(RB_F, "w", encoding="utf-8"))
    for nm in names: set_hold(nm, True)
    return names, nrun
def cmd_tatem(a):
    """tatem (17/11f): TẮT ÊM mọi máy khách (Android tự ghi dữ liệu rồi tắt) và GIỮ không cho tự bật lại — dùng ngay TRƯỚC khi tự khởi động
       lại / tắt Windows bằng tay, bảo trì máy chủ. Windows lên lại → máy tự bật hết. Không khởi động lại trong 15 phút → máy cũng tự bật lại."""
    names, nrun = _reboot_hold()
    print(f"Tắt êm {nrun} máy khách đang chạy (Android ghi xong dữ liệu rồi mới tắt)…", flush=True)
    n0, left = _soft_off_all(wait=a.wait)
    print(("✓ Đã tắt êm hết " + str(n0) + " máy" if not left else f"⚠ còn {left} máy chưa tắt hẳn") + " — giờ khởi động lại / tắt Windows được, dữ liệu khách an toàn."
          " Windows lên lại → máy tự bật. KHÔNG khởi động lại trong 15 phút → máy cũng tự bật lại.", flush=True)
    print(f"TATEM {json.dumps({'held': len(names), 'running': nrun, 'left': left})}")
def _prep_off(a, budget=None):
    """10/12c: GIỮ + TẮT ÊM trước khi khởi động lại / tắt máy chủ — chạy trong luồng riêng, có HẠN GIỜ. Trước: giả lập treo (memuc đợi khoá
       mãi) → _reboot_hold / _soft_off_all kẹt theo → lệnh khởi động lại của admin không bao giờ tới shutdown, máy chủ treo luôn (win5 10/12).
       Quá hạn → bỏ qua, Windows vẫn khởi động lại (shutdown /f tắt nốt; Windows lên lại bootall bật lại máy khách). Trả (số máy đang chạy, số
       máy còn chạy) — không biết thì (-1, -1)."""
    import threading
    if budget is None: budget = min(300.0, float(getattr(a, "wait", 90) or 90) + 120.0)
    out = {}
    def body():
        try:
            names, nrun = _reboot_hold(); out["nrun"] = nrun
            print(f"1/3 Tắt êm {nrun} máy khách đang chạy — Android ghi xong dữ liệu rồi mới tắt (bảng không tự bật lại trong lúc này)…", flush=True)
            n0, left = _soft_off_all(wait=a.wait); out["left"] = left
        except BaseException as e: out["err"] = repr(e)[:160]
    th = threading.Thread(target=body, daemon=True); th.start(); th.join(budget)
    if th.is_alive():
        print(f"   ⚠ giả lập không trả lời sau {int(budget)} giây (treo) — bỏ bước tắt êm, Windows tắt nốt máy khách", flush=True)
        return out.get("nrun", -1), -1
    if out.get("err"): print("   ⚠ bước tắt êm lỗi: " + out["err"] + " — vẫn khởi động lại", flush=True)
    return out.get("nrun", -1), out.get("left", 0 if not out.get("err") else -1)
def cmd_rebootserver(a, off=False):
    """Admin ép KHỞI ĐỘNG LẠI CẢ MÁY CHỦ: giữ các máy khách đang chạy (bảng không tự bật lại giữa chừng) → tắt êm hết → shutdown /r /f.
       Windows lên lại: tự đăng nhập → bảng --auto → bootall trả các máy đã giữ rồi bật lại hết (app, dữ liệu giữ nguyên).
       off=True (23/11f · shutdownserver): TẮT HẲN máy chủ (shutdown /s) — có người bấm nút nguồn bật lại thì máy khách tự bật như trên."""
    if os.name != "nt": print("❌ Chỉ dùng cho máy chủ Windows."); sys.exit(2)
    if off: return _shutdown_server(a)
    if not _autologon() and not a.anyway:
        print("NO_AUTOLOGON Windows chưa bật tự đăng nhập (bảng CloudBlue → 🔑 Tự đăng nhập + tự chạy) — khởi động lại sẽ dừng ở màn hình mật khẩu, máy khách tắt tới khi có người đăng nhập.")
        sys.exit(7)
    nrun, left = _prep_off(a)
    if left >= 0: print("   ✓ đã tắt hết" if not left else f"   ⚠ còn {left} máy chưa tắt hẳn — Windows sẽ tắt nốt", flush=True)
    print(f"2/3 Khởi động lại Windows sau {a.delay} giây…", flush=True)
    r = run(["shutdown", "/r", "/f", "/t", str(a.delay), "/c", "CloudBlue: admin khoi dong lai may chu"], 60)
    if r.returncode not in (0, None):
        _reboot_release(force=True)
        print("❌ Windows không cho khởi động lại: " + ((r.stdout or "") + (r.stderr or "")).strip()[-200:] + " — đã trả lại máy khách (bảng tự bật lại trong ~1 phút).")
        sys.exit(8)
    print(f"REBOOT_OK Windows khởi động lại sau {a.delay} giây · {max(nrun, 0) or 'các'} máy khách tự bật lại khi Windows lên (khoảng 3–8 phút).")

def _shutdown_server(a):
    nrun, left = _prep_off(a)
    if left >= 0: print("   ✓ đã tắt hết" if not left else f"   ⚠ còn {left} máy chưa tắt hẳn — Windows sẽ tắt nốt", flush=True)
    print(f"2/3 Tắt Windows sau {a.delay} giây…", flush=True)
    r = run(["shutdown", "/s", "/f", "/t", str(a.delay), "/c", "CloudBlue: admin tat may chu"], 60)
    if r.returncode not in (0, None):
        _reboot_release(force=True)
        print("❌ Windows không cho tắt máy: " + ((r.stdout or "") + (r.stderr or "")).strip()[-200:] + " — đã trả lại máy khách (bảng tự bật lại trong ~1 phút).")
        sys.exit(8)
    print(f"SHUTDOWN_OK Windows tắt sau {a.delay} giây · bấm nút nguồn bật máy chủ lại thì {max(nrun, 0) or 'các'} máy khách tự bật lại"
          + ("" if _autologon() else " — ⚠ Windows CHƯA bật tự đăng nhập: bật máy xong phải đăng nhập Windows thì máy khách mới chạy") + ".")
def cmd_shutdownserver(a): cmd_rebootserver(a, off=True)

BOOTALL_F = os.path.join(HOME, "redroid", "bootall.json")     # đợt bật hàng loạt đang chạy: phát hình đọc để báo khách "máy chủ vừa khởi động lại"
BOOT1_MAX = 1800                                               # 1 lệnh con chạy quá 30 phút → thôi theo dõi (tính là lỗi)
def _bootall_note(total, left, t0):
    try:
        tmp = BOOTALL_F + ".%d.tmp" % os.getpid()
        with open(tmp, "w", encoding="utf-8") as f: json.dump({"t": time.time(), "t0": t0, "pid": os.getpid(), "total": total, "left": left}, f)
        os.replace(tmp, BOOTALL_F)
    except OSError: pass
def _boot1_spawn(name):
    return subprocess.Popen([sys.executable, os.path.abspath(__file__), "boot1", name], cwd=HOME, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, creationflags=NOWIN if os.name == "nt" else 0, text=True, encoding="utf-8", errors="replace")
def cmd_bootall(a):
    """Sau khi Windows khởi động lại (và mỗi phút, bảng gọi --quiet): bật mọi máy khách CÒN HẠN đang tắt ngoài ý muốn.
       17/11f: bật SONG SONG theo suất (BOOTALL_PARALLEL), máy có khách vừa dùng lên trước, khách mở máy nào máy đó được chen lên; mỗi lần
       chỉ 1 đợt chạy (đợt thứ 2 thoát ngay)."""
    try: lk = _Lock("bootall", wait=1); lk.__enter__()
    except RuntimeError:
        if not a.quiet: print("BOOTALL: đang có 1 đợt bật máy khác chạy — không chạy chồng (xem tiếp ở đợt đó).")
        return
    try: bad = _bootall(a, lk)
    finally:
        lk.__exit__()
        try:
            if json.load(open(BOOTALL_F, encoding="utf-8")).get("pid") == os.getpid(): os.remove(BOOTALL_F)
        except Exception: pass
    if bad: sys.exit(6)
def _bootall(a, lk=None):
    _reboot_release()                                        # máy giữ lúc admin khởi động lại máy chủ → trả lại (khi Windows đã lên lại)
    st = load(); v = vms(); todo = []
    only = {x for x in re.split(r"[\s,;]+", str(getattr(a, "only", "") or "")) if x}
    for p in st["phones"]:
        if only and p["name"] not in only: continue
        if parse_dt(p["expires"]) < now() or p.get("hold"): continue
        if IDX(p, v) is None: print(f"⚠ {p['name']}: không còn trong MEmu (bấm ♻ Làm mới máy khách)"); continue
        if is_running(p["name"], p, v):
            if not a.quiet: adb_connect(p["port"]); print(f"✓ {p['name']}: đang chạy")
            continue
        todo.append(p)
    if a.quiet and not todo: return 0
    try: seen = _viewers()[1]
    except Exception: seen = {}
    todo.sort(key=lambda p: -float(seen.get(str(p.get("port")), 0) or 0))     # máy có khách vừa dùng gần đây nhất lên trước
    par = _bootall_par(); t0 = time.time(); total = len(todo)
    print(f"Cần bật {total} máy khách — bật {par} máy cùng lúc, máy có khách vừa dùng lên trước, khách mở máy nào máy đó được chen lên…", flush=True)
    pend = list(todo); live = {}; bad = ok_n = skip = 0; last = None; went = set()
    def gone(nm):
        """Lệnh con của máy nm đã tới lượt (có suất / máy đang chạy sẵn / đã thoát)? Chưa → chưa gọi lệnh con kế: mỗi lúc chỉ 1 lệnh con
           đứng chờ suất nên máy được bật ĐÚNG thứ tự đã xếp."""
        if nm in went or nm not in live: return True
        if nm in _bs_load()["slots"] or os.path.isfile(_boot1_f(nm)): went.add(nm); return True
        return False
    while pend or live:
        while pend and len(live) < par + 1 and (last is None or gone(last)):
            p = pend.pop(0); last = p["name"]
            print(f"▶ Bật {p['name']}…", flush=True)
            try: os.remove(_boot1_f(last))
            except OSError: pass
            try: live[p["name"]] = (_boot1_spawn(p["name"]), time.time())
            except OSError as e: print(f"✗ {p['name']}: không chạy được lệnh bật ({e})", flush=True); bad += 1
        _bootall_note(total, [p["name"] for p in pend] + list(live), t0)
        if lk is not None:
            try: os.utime(lk.p, None)                        # đợt bật dài hơn 16 phút → khoá không bị coi là "khoá cũ"
            except OSError: pass
        time.sleep(1)
        for nm, (proc, ts) in list(live.items()):
            rc = proc.poll()
            if rc is None:
                if time.time() - ts > BOOT1_MAX:
                    try: proc.kill()                         # chỉ tắt đúng lệnh con (không /T — không đụng máy ảo)
                    except Exception: pass
                    print(f"✗ {nm}: lệnh bật chạy quá {BOOT1_MAX // 60} phút — thôi chờ (chống kẹt sẽ xử lý tiếp)", flush=True); bad += 1; live.pop(nm)
                    try: os.remove(_boot1_f(nm))
                    except OSError: pass
                continue
            try: out = (proc.communicate(timeout=10)[0] or "")
            except Exception: out = ""
            live.pop(nm)
            try: os.remove(_boot1_f(nm))
            except OSError: pass
            lines = [x.strip() for x in out.splitlines() if x.strip()]
            for x in lines:
                if x.startswith(("   (", "(", "📄", "🔑")): print("   " + x.lstrip(), flush=True)     # 17/11g: + dòng tự sửa file Android hỏng
            last = lines[-1] if lines else ""
            if rc == 0: ok_n += 1; print(f"✅ {nm}: sẵn sàng" + (f" ({last.split('sẵn sàng', 1)[-1].strip()})" if "sẵn sàng" in last else ""), flush=True)
            elif rc in (4, 7): skip += 1; print(f"· {nm}: " + ("khách vừa mở — lệnh của khách đang bật máy này" if rc == 7 else "đang tạm dừng — không bật"), flush=True)
            else: bad += 1; print(f"✗ {nm}: " + (last.replace("WAKE_FAIL ", "") or f"lệnh bật lỗi (mã {rc})"), flush=True)
    print(f"BOOTALL xong: {ok_n}/{total} máy bật thành công" + (f", {skip} máy khách tự mở" if skip else "") + ("" if not bad else f", {bad} máy lỗi")
          + f" · {int(time.time() - t0)} giây", flush=True)
    return bad

# ---------- CHỐNG KẸT: máy chạy mà Android không lên (kẹt 99%, màn đen, adb offline) ----------
HEAL_F = os.path.join(HOME, "redroid", "heal.json")
STUCK_MIN = 10         # chạy quá 10 phút mà Android chưa lên → coi là kẹt (14/11: 6 phút — máy chủ quá tải khởi động chậm bị coi là kẹt)
# Kẹt sau 2 lần khởi động lại → XOÁ máy + tạo lại máy mới (MẤT dữ liệu khách). MEmu mặc định TẮT (lỗi chung của giả lập —
# VD màn đen do cấu hình — sẽ xoá hàng loạt máy khách); bật lại: HEAL_DELETE=1 trong cloudphone.conf.
HEAL_DELETE = (CONF.get("HEAL_DELETE") or "0").strip() == "1"     # 14/11: mặc định KHÔNG tự xoá (win5: máy quá tải bị xoá → web còn, máy chủ mất)
def _hl():
    try: return json.load(open(HEAL_F, encoding="utf-8"))
    except Exception: return {}
def _hs(d):
    os.makedirs(os.path.dirname(HEAL_F), exist_ok=True); json.dump(d, open(HEAL_F, "w", encoding="utf-8"))
HEAL_SLOT_S = 120     # 16/11e: chống kẹt chờ lượt bật tối đa chừng này giây (máy vẫn chạy trong lúc chờ), quá thì để lần sau
def _recent_restart(nm, win=360):
    """Máy vừa được khởi động lại trong win giây (dấu restart_<tên>.json) → có thể đang lên chậm (máy chủ bận)."""
    try:
        d = json.load(open(os.path.join(HOME, "redroid", f"restart_{nm}.json"), encoding="utf-8"))
        return 0 <= time.time() - float(d.get("t") or 0) < win
    except Exception: return False
# ---------- 17/11h: TỰ TẮT TIẾNG WINDOWS CỦA MÁY CHỦ ----------
# Máy khách (giả lập) phát tiếng game ra loa Windows của máy chủ → máy chủ kêu loạn. Khách KHÔNG nghe tiếng từ máy chủ (phát hình không
# gửi tiếng) nên tắt tiếng Windows không ảnh hưởng khách. CHỈ bật nút "tắt tiếng" (mute) của loa mặc định Windows — không đổi mức âm
# lượng, không đụng cài đặt giả lập / máy khách. Chống kẹt (bảng gọi ~2 phút / lần) kiểm 10 phút 1 lần: đang có tiếng thì tắt.
# Thôi tự tắt: HOST_MUTE=0 trong cloudphone.conf (python phonectl.py setconf HOST_MUTE=0). Bật tiếng lại: python phonectl.py tattieng --bat
HOST_MUTE = (not may_chinh(CONF)) and (not emu_none(CONF)) and str(CONF.get("HOST_MUTE", "1")).strip() != "0"
HOST_MUTE_F = os.path.join(HOME, "redroid", "hostmute.json")
HOST_MUTE_EVERY = 120
_HM_CS = ('using System; using System.Runtime.InteropServices; '
          '[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IAudioEndpointVolume { '
          'int f(); int g(); int h(); int i(); int SetMasterVolumeLevelScalar(float fLevel, ref Guid ctx); int j(); '
          'int GetMasterVolumeLevelScalar(out float pfLevel); int k(); int l(); int m(); int n(); '
          '[PreserveSig] int SetMute([MarshalAs(UnmanagedType.Bool)] bool bMute, ref Guid ctx); [PreserveSig] int GetMute([MarshalAs(UnmanagedType.Bool)] out bool pbMute); } '
          '[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IMMDevice { '
          '[PreserveSig] int Activate(ref Guid id, int clsCtx, IntPtr activationParams, out IAudioEndpointVolume aev); } '
          '[Guid("0BD7A1BE-7A1A-44DB-8397-CC5392387B5E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IMMDeviceCollection { '
          '[PreserveSig] int GetCount(out int pcDevices); [PreserveSig] int Item(int nDevice, out IMMDevice ppDevice); } '
          '[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)] interface IMMDeviceEnumerator { '
          '[PreserveSig] int EnumAudioEndpoints(int dataFlow, int dwStateMask, out IMMDeviceCollection ppDevices); '
          '[PreserveSig] int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice endpoint); } '
          '[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumeratorComObject { } '
          'public class CbAudio { '
          'public static string SetAll(bool mute) { var e = new MMDeviceEnumeratorComObject() as IMMDeviceEnumerator; '
          'IMMDeviceCollection col = null; Marshal.ThrowExceptionForHR(e.EnumAudioEndpoints(0, 1, out col)); '
          'int cnt = 0; Marshal.ThrowExceptionForHR(col.GetCount(out cnt)); '
          'if (cnt <= 0) return "HM_ERR 0x80070490 not found"; '
          'int changed = 0; var id = typeof(IAudioEndpointVolume).GUID; '
          'for (int i = 0; i < cnt; i++) { IMMDevice dev = null; if (col.Item(i, out dev) != 0 || dev == null) continue; '
          'IAudioEndpointVolume v = null; if (dev.Activate(ref id, 23, IntPtr.Zero, out v) != 0 || v == null) continue; '
          'bool cur = false; if (v.GetMute(out cur) == 0 && cur == mute) continue; '
          'var g = Guid.Empty; if (v.SetMute(mute, ref g) == 0) changed++; } '
          'if (!mute) return "HM_UNMUTED"; '
          'return changed > 0 ? ("HM_DONE n=" + changed) : "HM_ALREADY"; } }')
def _hm_ps(unmute=False):
    """05/12d: PowerShell nạp lớp CbAudio (Core Audio) → tắt / bật nút mute của MỌI thiết bị phát đang hoạt động (EnumAudioEndpoints eRender=0, ACTIVE=1). In HM_DONE n=… / HM_ALREADY / HM_UNMUTED."""
    act = "[CbAudio]::SetAll($false)" if unmute else "[CbAudio]::SetAll($true)"
    return ("$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'; try { Add-Type -TypeDefinition '" + _HM_CS + "'; " + act
            + " } catch { 'HM_ERR ' + $_.Exception.Message }")
def _hm_run(unmute=False):
    """→ "done" (vừa tắt) · "already" (đang tắt sẵn) · "unmuted" · "nodev" (máy không có loa / thiết bị âm thanh) · "skip" (không phải Windows) · "err: …"."""
    out = os.environ.get("CB_TEST_HOSTMUTE")
    if out is None:
        if os.name != "nt": return "skip"
        import base64
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand",
                                base64.b64encode(_hm_ps(unmute).encode("utf-16-le")).decode("ascii")], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=90, creationflags=NOWIN, stdin=subprocess.DEVNULL)
            out = (r.stdout or "") + "\n" + (r.stderr or "")
        except Exception as e: return ("err: " + str(e))[:140]
    m = re.search(r"HM_(DONE|ALREADY|UNMUTED|ERR)([^\r\n]*)", out or "")
    if not m: return "err: PowerShell không trả kết quả"
    if m.group(1) == "ERR":
        t = m.group(2).strip()
        return "nodev" if re.search(r"0x80070490|not found", t, re.I) else ("err: " + t)[:140]
    return {"DONE": "done", "ALREADY": "already", "UNMUTED": "unmuted"}[m.group(1)]
def _host_mute(force=False):
    """Tắt tiếng loa Windows của máy chủ nếu đang bật. Không force: HOST_MUTE=0 thì thôi; tối đa 1 lần / HOST_MUTE_EVERY giây (dấu
       redroid/hostmute.json). Trả kết quả _hm_run, hoặc None (chưa tới lượt / đã tắt tính năng). Không bao giờ ném lỗi."""
    try:
        if may_chinh() or emu_none(): return "skip"
        if not force:
            if not HOST_MUTE: return None
            try:
                with open(HOST_MUTE_F, encoding="utf-8") as f: dt = time.time() - float(json.load(f).get("t") or 0)
                if 0 <= dt < HOST_MUTE_EVERY: return None
            except Exception: pass
        r = _hm_run()
        try:
            os.makedirs(os.path.dirname(HOST_MUTE_F), exist_ok=True)
            with open(HOST_MUTE_F, "w", encoding="utf-8") as f: json.dump({"t": time.time(), "kq": r}, f)
        except OSError: pass
        return r
    except Exception: return None
def cmd_bonho(a):
    """18/11 → 19/11: BỘ NHỚ máy khách ĐANG CHẠY (MuMu). phonectl bonho [TÊN…] → mỗi máy /data bao nhiêu, so với cỡ ĐÍCH của máy (cỡ đã
       nới / bậc theo RAM: DISK_TIERS) — chỉ đọc. phonectl bonho --sua TÊN… [--gb N] → ĐÚNG các máy được ghi tên, nhỏ hơn cỡ đích (hoặc N)
       thì nới lên (resize2fs bằng root, KHÔNG tắt máy, giữ dữ liệu). Không có lệnh nới mọi máy (chủ máy: máy cũ để nguyên).
       Dòng cuối: BONHO {json}."""
    fix = bool(getattr(a, "sua", False)); only = set(getattr(a, "names", None) or []); gbo = _int0(getattr(a, "gb", 0))
    if fix and not only:
        print("BONHO --sua phải ghi TÊN máy (VD: phonectl bonho --sua cp_ab12cd34ef) — máy cũ không tự nới (chủ máy: chỉ máy mới)", flush=True); sys.exit(2)
    if gbo and not (4 <= gbo <= DISK_MAX):
        print(f"BONHO --gb phải từ 4 tới {DISK_MAX}", flush=True); sys.exit(2)
    tiers = ",".join(f"{r:g}:{g}" for r, g in DISK_TIERS)
    res = {"emu": EMU, "tiers": tiers, "max": DISK_MAX, "fix": fix, "on": DISK_FIX, "ok": 0, "grown": 0, "small": 0, "bad": {}, "off": 0,
           "wait": 0, "host_free": None}
    if EMU != "mumu" or not DISK_FIX:
        res["skip"] = True
        print(("BONHO bỏ qua: máy chủ không chạy MuMu" if EMU != "mumu" else "BONHO đang tắt (DISK_FIX=0)"), flush=True)
        print("BONHO " + json.dumps(res, ensure_ascii=False)); return
    hf = _dg_hostfree(); res["host_free"] = round(hf, 1) if hf is not None else None
    st = load(); v = _mumu_list()
    if not v: print("BONHO lỗi: không đọc được danh sách máy MuMu", flush=True); res["err"] = "list"; print("BONHO " + json.dumps(res, ensure_ascii=False)); sys.exit(4)
    seen = set()
    for p in sorted(st["phones"], key=lambda x: str(x.get("name"))):
        nm = str(p.get("name", ""))
        if not nm.startswith(("cp_", "spare_")) or nm in seen or (only and nm not in only): continue
        seen.add(nm)
        if p.get("disk_new"): res["wait"] += 1
        i = next((k for k, x in v.items() if x["name"] == nm), None)
        if i is None or not v[i]["running"] or _asleep(p): res["off"] += 1; continue
        port = port_of(i)
        if not booted(port):
            if not _adb_fresh(port) and not booted(port): res["bad"].setdefault("?", []).append(nm); continue
        t = gbo if (fix and gbo) else _disk_target(p)
        k, msg = disk_grow(port, nm, fix=fix, want_gb=t)
        if k == "ok": res["ok"] += 1; continue
        if k == "grown":
            res["grown"] += 1; print(f"   ✓ {nm} (#{i}): {msg}", flush=True)
            try:
                st2 = load(); q = rec(nm, st2)
                if q:
                    q["disk_gb"] = max(t, _int0(q.get("disk_gb")))
                    if _int0(q.get("disk_new")) <= t:
                        for x in ("disk_new", "disk_try", "disk_buy"): q.pop(x, None)
                    save(st2)
            except Exception: pass
            continue
        if k == "small":
            res["small"] += 1
            print(f"   - {nm} (#{i}): {msg} · đích {t}GB" + (" (máy cũ — để nguyên)" if not (p.get("disk_gb") or p.get("disk_new")) else ""), flush=True); continue
        res["bad"].setdefault(k, []).append(nm); print(f"   ✗ {nm} (#{i}): {msg}", flush=True)
    print(f"BONHO {'nới' if fix else 'xem'} xong: {res['ok']} máy đủ bộ nhớ · {res['grown']} máy vừa nới · "
          + (f"{res['small']} máy nhỏ hơn cỡ đích · " if not fix else "")
          + f"{sum(len(x) for x in res['bad'].values())} máy chưa nới được · {res['off']} máy đang tắt / ngủ"
          + (f" · {res['wait']} máy hẹn nới lúc bật" if res["wait"] else "")
          + (f" · ổ máy chủ trống {hf:.0f}GB" if hf is not None else "") + f" · bậc miễn phí (RAM:GB) {tiers}", flush=True)
    print("BONHO " + json.dumps(res, ensure_ascii=False))
DISK_PERM = ("unsupported", "off", "bad", "noname", "nopart", "notext4")          # lỗi không tự hết → cloudphoned hoàn tiền ngay
def cmd_disk(a):
    """19/11: ĐẶT bộ nhớ /data của 1 máy khách lên --gb N (cloudphoned gọi khi khách MUA THÊM bộ nhớ / nâng RAM lên bậc cao hơn).
       Chỉ LỚN lên, không bao giờ thu nhỏ · giữ dữ liệu · KHÔNG tắt máy. Máy đang chạy → nới ngay · đang tắt / ngủ / đang lên → hẹn,
       lần bật tới tự nới (wait_boot) — cloudphoned gọi lại sau đến khi báo xong.
       Dòng cuối: DISK {json}. k: ok (đã đủ) · grown (vừa nới) · later (đã hẹn) · lỗi: unsupported / off / bad / noname / nopart /
       notext4 (không tự hết) · hostlow / noroot / fail / ? (thử lại sau). Mã thoát: 0 xong · 6 đã hẹn · 4 lỗi không tự hết · 5 thử lại."""
    name = str(a.name or ""); n = _int0(getattr(a, "gb", 0))
    res = {"name": name, "gb": n, "k": "", "msg": ""}
    def out(k, msg="", code=0):
        res.update(k=k, msg=msg); print("DISK " + json.dumps(res, ensure_ascii=False), flush=True); sys.exit(code)
    if EMU != "mumu": out("unsupported", "máy chủ này chưa hỗ trợ đổi bộ nhớ", 4)
    if not DISK_FIX: out("off", "máy chủ đang tắt tính năng bộ nhớ (DISK_FIX=0)", 4)
    if not (4 <= n <= DISK_MAX): out("bad", f"cỡ bộ nhớ phải từ 4 tới {DISK_MAX}GB", 4)
    if not SAFE.match(name) or not name.startswith(("cp_", "spare_")): out("noname", "tên máy không hợp lệ", 4)
    p = rec(name)
    if not p: out("noname", "không có máy tên này trên máy chủ", 4)
    def later(why):
        st = load(); q = rec(name, st)
        if not q: out("noname", "không có máy tên này trên máy chủ", 4)
        q["disk_new"] = max(n, _int0(q.get("disk_new"))); q["disk_buy"] = 1; q.pop("disk_try", None); save(st)
        out("later", why, 6)
    v = _mumu_list()
    if not v: out("?", "không đọc được danh sách máy", 5)
    i = next((k for k, x in v.items() if x["name"] == name), None)
    if i is None: out("noname", "máy không còn trong giả lập", 4)
    if not v[i]["running"] or _asleep(p): later("máy đang tắt / ngủ — tự nới lúc bật")
    port = port_of(i)
    if not booted(port) and not _adb_fresh(port) and not booted(port): later("máy đang khởi động — tự nới khi lên xong")
    k, msg = disk_grow(port, name, want_gb=n)
    if k in ("ok", "grown"):
        st = load(); q = rec(name, st)
        if q:
            q["disk_gb"] = max(n, _int0(q.get("disk_gb")))
            if _int0(q.get("disk_new")) <= n:
                for x in ("disk_new", "disk_try", "disk_buy"): q.pop(x, None)
            save(st)
        if k == "grown": print(f"   💾 {name}: {msg}", flush=True)
        out(k, msg, 0)
    out(k or "?", msg, 4 if k in DISK_PERM else 5)
def cmd_tattieng(a):
    """17/11h: tắt tiếng loa WINDOWS của máy chủ (không đụng giả lập / máy khách; khách không nghe tiếng từ máy chủ nên không ảnh hưởng).
         phonectl tattieng         → tắt tiếng ngay
         phonectl tattieng --bat   → bật tiếng lại (máy chủ sẽ tự tắt lại sau ≤ 10 phút; muốn giữ bật: phonectl setconf HOST_MUTE=0)
       Bình thường KHÔNG cần gọi: chống kẹt tự kiểm 10 phút / lần."""
    if may_chinh() or EMU == "none" or emu_none():
        print("TATTIENG skip — không có giả lập (EMU=none / MAY_CHINH=1)", flush=True)
        return
    if getattr(a, "bat", False):
        r = _hm_run(unmute=True)
        print("TATTIENG " + r + " — " + ("đã BẬT tiếng máy chủ" + (" · máy chủ sẽ tự tắt lại sau ≤ 10 phút — muốn giữ bật: python phonectl.py setconf HOST_MUTE=0" if HOST_MUTE else "")
                                         if r == "unmuted" else "máy chủ không có loa / thiết bị âm thanh" if r == "nodev" else "chưa bật được tiếng: " + r), flush=True)
        return
    r = _host_mute(force=True) or "err: không rõ"
    txt = {"done": "đã TẮT tiếng Windows của máy chủ", "already": "Windows của máy chủ đang tắt tiếng sẵn", "nodev": "máy chủ không có loa / thiết bị âm thanh — không cần tắt",
           "skip": "không phải Windows — bỏ qua"}.get(r, "chưa tắt được tiếng: " + r)
    print(f"TATTIENG {r} — {txt}", flush=True)

def cmd_heal(a):
    """Gọi định kỳ (bảng BlueRoblox ~2 phút/lần): máy kẹt → khởi động lại; kẹt 3 lần liền → XOÁ máy hỏng (máy khách sẽ được tạo lại)."""
    try:
        if _host_mute() == "done": print("   🔇 Windows của máy chủ đang bật tiếng → đã tự tắt (thôi tự tắt: python phonectl.py setconf HOST_MUTE=0)", flush=True)
    except Exception: pass
    st = load(); v = vms(); h = _hl(); t = time.time(); seen = set(); busy_n = 0
    for p in st["phones"]:
        nm = p["name"]; seen.add(nm)
        if p.get("hold") or IDX(p, v) is None or not is_running(nm, p, v): h.pop(nm, None); continue
        _adb_fresh(p["port"])
        # 16/11k2: sổ khoá Android hỏng → máy khởi động lại liên tục (kiểu "kẹt 10 phút" bên dưới chỉ tắt / bật lại, không bao giờ khỏi)
        if EMU != "ld" and (KS_FIX or BOOT_FIX) and str(nm).startswith(("cp_", "spare_")):
            try:
                if _ks_tick(nm, p, tries=3 if time.time() - t < 60 else 1): h.pop(nm, None); continue
            except Exception as e: print(f"   (kiểm sổ khoá {nm} lỗi: {e})", flush=True)
        if booted(p["port"]): h.pop(nm, None); continue
        e = h.setdefault(nm, {"since": t, "tries": 0})
        if t - e["since"] < STUCK_MIN * 60: continue
        if e["tries"] >= 2:
            if not HEAL_DELETE:                          # không tự xoá máy khách → chỉ báo 1 lần, để admin xem tay
                if not e.get("warned"):
                    print(f"KHOI_DONG_LAI {nm}: Android vẫn không lên sau {e['tries']} lần khởi động lại — KHÔNG tự xoá, cần xem tay", flush=True)
                    e["warned"] = 1
                continue
            print(f"XOA_HONG {nm}: kẹt sau {e['tries']} lần khởi động lại → xoá máy hỏng (máy khách sẽ được tạo lại mới)", flush=True)
            a.name = nm; cmd_delete(a); h.pop(nm, None); continue
        if _recent_restart(nm) or _op_busy(IDX(p, v)): continue       # 16/11e: vừa khởi động lại (đang lên chậm) / lệnh khác đang làm → không chen
        if busy_n or not _pre_slot(p, prio=False, maxwait=HEAL_SLOT_S):   # 16/11e: máy chủ bận, chưa có lượt bật → để lần sau, KHÔNG tắt máy rồi chờ
            busy_n += 1
            if busy_n == 1: print(f"   ({nm}: máy chủ đang bận, chưa có lượt bật — chống kẹt để lần sau)", flush=True)
            continue
        e["tries"] += 1; e["since"] = t
        print(f"KHOI_DONG_LAI {nm}: Android không lên quá {STUCK_MIN} phút → khởi động lại (lần {e['tries']})", flush=True)
        with _cycle():
            _restart_mark(p.get("name")); adb("disconnect", serial(p), timeout=15); memuc("stop", "-i", IDX(p), timeout=120); time.sleep(3)
            if EMU == "mumu" and is_running(nm, p):       # 10/12x · win5: máy kẹt « đang bật » không nhận lệnh tắt → mãi kẹt, MuMu chậm dần, khoá luôn bận
                ok_, how_ = force_stop(p, graceful=False); print(("   ✓ " if ok_ else "   ⚠ ") + how_, flush=True)
            start_phone(p)
    for k in list(h):
        if k not in seen: h.pop(k, None)
    _hs(h)
    if a.orphans: _cleanup(v, quiet=True)

# ---------- NGỦ KHI KHÔNG DÙNG: máy bỏ không lâu → tự tắt · khách mở máy → bluestream gọi `wake` bật lại ----------
# 18/11a (khách treo máy kêu "máy cứ tự nghỉ"): máy khách ĐANG CHẠY chỉ bị tắt êm cho NGỦ (app, dữ liệu giữ nguyên) khi đủ CẢ 3 điều:
#   (1) IDLE_STOP_H giờ liền (mặc định 18) KHÔNG AI MỞ máy (app / web / PC / ô xem trước — bluestream ghi redroid/viewers.json);
#   (2) cũng ngần ấy giờ liền, lượt đo nào (~2 phút / lần) cũng KHÔNG thấy máy có việc: không game / app nào ở màn trước (kể cả cửa
#       sổ nổi), không app của khách chạy nền có thông báo — và Android đã chạy liền ngần ấy giờ (máy vừa bật / khởi động lại thì chưa);
#   (3) IDLE_STOP_MIN phút gần nhất (mặc định 30) lượt đo nào cũng thấy máy ĐỨNG YÊN hẳn: màn hình chính + CPU trong máy thấp.
# Trước 18/11a chỉ cần (3) + 30 phút không ai xem. Máy treo game (game ở màn trước) KHÔNG BAO GIỜ bị tắt. Đo KHÔNG CHẮC (không đọc được
# màn hình / CPU, CPU cao ở màn hình chính) → lượt đó không cho ngủ, đếm lại (3), giữ mốc (2). Máy tắt / tạm dừng, hoặc máy chủ nghỉ đo
# quá IDLE_GAP_S → không tin mốc cũ: (2) tính lại từ đầu (chưa theo dõi đủ 18 giờ thì chưa ngủ). Giả lập không cho đọc danh sách máy /
# idle.json đang bận → lượt đó KHÔNG đo, giữ nguyên mốc (1 lần giả lập bận không được xoá mất mốc 18 giờ của mọi máy).
# Ngủ = hold + sleep: bootall / heal / cloudphoned không tự bật lại; bật bằng bất cứ đường nào (khách mở máy → wake, admin start /
# restart, đổi cấu hình…) là hết ngủ. RAM của máy ngủ vẫn được CHỪA (create / resize / cloudphoned) → khách mở lúc nào cũng bật lại được.
# Đổi số giờ: python phonectl.py setconf IDLE_STOP_H=12 · tắt hẳn tính năng: IDLE_STOP_MIN=0 (hoặc IDLE_STOP_H=0).
def _cf(k, d):
    try: return float(CONF.get(k, d) or 0)
    except (TypeError, ValueError): return float(d)
IDLE_MIN = _cf("IDLE_STOP_MIN", 30)          # phút ĐỨNG YÊN liền ngay trước lúc cho ngủ · 0 = tắt tính năng
IDLE_H = _cf("IDLE_STOP_H", 18)              # 18/11a: GIỜ liền không ai mở máy + không thấy máy có việc mới cho ngủ · 0 = tắt tính năng
IDLE_GAP_S = 7200                             # idle.json không được ghi quá 2 giờ (máy chủ tắt / nhận đơn dừng) → mốc cũ không còn chắc, tính lại
IDLE_HOLE_S = _cf("IDLE_HOLE_S", 1800)        # khoảng trống không đo được (máy chủ / dịch vụ tắt) > 30 phút → bù vào mốc use tránh xoá oan
IDLE_CPU = _cf("IDLE_CPU_PCT", 10)           # CPU trong máy (cộng mọi nhân) từ mức này = máy đang làm gì đó → không cho ngủ
IDLE_SKIP = {x for x in re.split(r"[\s,;]+", CONF.get("IDLE_SKIP", "")) if x}     # tên máy KHÔNG BAO GIỜ cho ngủ: cp_abc,cp_def
IDLE_IGNORE = {x for x in re.split(r"[\s,;]+", CONF.get("IDLE_IGNORE", "")) if x}    # gói (hiện trên màn / chạy nền) KHÔNG tính là máy đang làm việc
IDLE_BATCH = 3                                # mỗi lượt cho ngủ tối đa 3 máy (đo sai → không tắt hàng loạt; 12/11: 6 máy/lượt dồn lệnh tắt vào MuMu)
IDLE_F = os.path.join(HOME, "redroid", "idle.json")
VIEW_F = os.path.join(HOME, "redroid", "viewers.json")
HOMES = {"vn.cloudblue.launcher", "app.lawnchair", "com.mumu.launcher", "com.android.launcher3", "com.android.launcher", "com.android.launcher2", "com.microvirt.launcher",
         "com.microvirt.launcher2", "com.google.android.apps.nexuslauncher"}
_FG_RE = re.compile(r"\bu\d+\s+([A-Za-z][\w.]*)/")
_HOME_CACHE = {}

def _asleep(p):
    """Máy đang NGỦ thật (dấu ngủ + hold). Dấu ngủ sót lại mà hold đã gỡ (vd quay về bản cũ rồi bản cũ bật máy) → coi như thức."""
    return bool(p and p.get("sleep") and p.get("hold"))
RAM_RATIO_F = os.path.join(HOME, "redroid", "ram_ratio.json")
def _sleep_factor():
    """Máy NGỦ giữ bao nhiêu phần RAM đã cấp của nó: cloudphoned đo RAM THẬT 1 máy đang chạy dùng, chia RAM_OVER, ghi mỗi
       30 giây vào ram_ratio.json (13/11). Không có số mới (cloudphoned bản cũ / tắt quá 15 phút) → giữ đủ 100% như trước."""
    try:
        with open(RAM_RATIO_F, encoding="utf-8") as f: d = json.load(f)
        if 0 <= time.time() - float(d.get("t") or 0) < 900: return max(0.1, min(1.0, float(d["factor"])))
    except Exception: pass
    return 1.0
def _sleep_ram(st=None):
    """RAM (GB) phải CHỪA cho máy đang ngủ — khách mở là bật lại, không bán chỗ này cho máy mới (giữ theo RAM thật: _sleep_factor)."""
    return sum(min(float(p.get("ram") or 0), MAX_RAM) for p in (st or load())["phones"] if _asleep(p)) * _sleep_factor()
def _viewers():
    """(bluestream BIẾT ĐÁNH THỨC máy đang chạy?, {cổng adb: lúc có người xem gần nhất}) — bluestream ghi file mỗi 30 giây."""
    try:
        with open(VIEW_F, encoding="utf-8") as f: d = json.load(f)
        ok = time.time() - float(d.get("t") or 0) < 180 and int(d.get("wake") or 0) >= 1
        return ok, {str(k): float(x) for k, x in (d.get("seen") or {}).items()}
    except Exception: return False, {}
def _idle_load(keep_use=False):
    """Mốc từng máy {tên: {"act": lượt đo đầu tiên thấy máy KHÔNG có việc (hoặc lúc Android bật), "since": bắt đầu chuỗi đứng yên liền,
       "busy": lượt gần nhất thấy máy có việc (chỉ để xem), "use" (10/12c): lần cuối thấy máy ĐƯỢC DÙNG (có người xem / app / game ở màn
       trước / app chạy nền) — KHÔNG tính lại khi máy khởi động lại, "k": kết quả lượt đo gần nhất}} · "_ngu": 0 = lượt gần nhất chạy --khong-ngu.
       {} = chưa có / file hỏng / mốc quá cũ (tính lại từ đầu; keep_use=True → giữ riêng mốc "use") · None = file đang bận, không đọc được
       → lượt này KHÔNG đo (giữ mốc)."""
    for k in range(4):
        try:
            age = time.time() - os.path.getmtime(IDLE_F)
            with open(IDLE_F, encoding="utf-8") as f: d = json.load(f)
            if not isinstance(d, dict): return {}
            if not (-300 <= age <= IDLE_GAP_S):
                return {n: {"use": e["use"]} for n, e in d.items() if isinstance(e, dict) and e.get("use")} if keep_use else {}
            return d
        except FileNotFoundError: return {}
        except ValueError: return {}                   # file hỏng (máy chủ bị tắt ngang lúc đang ghi) → coi như chưa có
        except OSError:                                # Windows: file đang bị lệnh khác thay → đọc lại
            if k < 3: time.sleep(0.3)
    return None
def _idle_save(d):
    """→ True nếu ghi được. Không bao giờ ném lỗi (Windows: file đang bị đọc đúng lúc → thử lại; vẫn không được thì lượt sau ghi)."""
    for k in range(4):
        try:
            os.makedirs(os.path.dirname(IDLE_F), exist_ok=True)
            with open(IDLE_F + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f)
            os.replace(IDLE_F + ".tmp", IDLE_F)
            return True
        except OSError:
            if k < 3: time.sleep(0.3)
    return False
def _fg_pkgs(port):
    """Các gói đang HIỆN trên màn: cửa sổ giữ tiêu điểm + app đang mở (mọi màn hình) + MỌI cửa sổ app đang hiện (cả game ở cửa sổ
       nổi nằm cạnh màn hình chính). Rỗng = không đọc được."""
    r = adb("-s", f"127.0.0.1:{port}", "shell",
            "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'; echo ---; dumpsys window visible | grep -E 'Window[{ ]'", timeout=25)
    foc, _, vis = (r.stdout or "").partition("---")
    pk = lambda t: {m.group(1) for ln in t.splitlines() for m in [_FG_RE.search(ln)] if m}
    f = pk(foc)
    return f | pk(vis) if f else set()
def _home_pkgs(port):
    """Gói màn hình chính của máy: hỏi Android + các launcher quen của MuMu / LDPlayer / MEmu."""
    if port not in _HOME_CACHE:
        r = adb("-s", f"127.0.0.1:{port}", "shell",
                "cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME", timeout=20)
        hs = set(HOMES)
        for ln in (r.stdout or "").splitlines():
            m = re.match(r"^\s*([A-Za-z][\w.]*)/", ln)
            if m and m.group(1) not in ("android", "com.android.settings"): hs.add(m.group(1))   # hộp chọn launcher / màn chờ khởi động: không tính
        _HOME_CACHE[port] = hs
    return _HOME_CACHE[port]
def _fg_services(port):
    """App CỦA KHÁCH (không phải app hệ thống) đang chạy dịch vụ nền có thông báo (bot, tool treo, tải file…) → máy đang làm việc."""
    s = f"127.0.0.1:{port}"; cur, fg = "", set()
    r = adb("-s", s, "shell", "dumpsys activity services | grep -E '\\* ServiceRecord|isForeground=true'", timeout=25)
    for ln in (r.stdout or "").splitlines():
        if "* ServiceRecord{" in ln: m = _FG_RE.search(ln); cur = m.group(1) if m else ""
        elif "isForeground=true" in ln and cur: fg.add(cur)
    if not fg: return set()
    third = {ln.split(":", 1)[1].strip() for ln in (adb("-s", s, "shell", "pm list packages -3", timeout=25).stdout or "").splitlines() if ln.startswith("package:")}
    return {x for x in fg if x in third and x not in IDLE_IGNORE and "launcher" not in x.lower()}
def _guest_cpu_up(port):
    """(% CPU đang dùng TRONG máy — cộng mọi nhân, đo 2 giây · số giây Android đã chạy từ lần bật gần nhất). None = không đo / đọc được."""
    r = adb("-s", f"127.0.0.1:{port}", "shell", "cat /proc/uptime; grep '^cpu ' /proc/stat; sleep 2; grep '^cpu ' /proc/stat", timeout=25)
    lines = (r.stdout or "").splitlines(); up = None
    for ln in lines[:3]:
        m = re.match(r"^\s*(\d+(?:\.\d+)?)\s+\d+(?:\.\d+)?\s*$", ln)
        if m: up = float(m.group(1)); break
    rows = [ln.split()[1:9] for ln in lines if ln.startswith("cpu ")]
    if len(rows) < 2: return None, up
    try: a0, a1 = [list(map(int, x)) for x in rows[:2]]
    except ValueError: return None, up
    d = [y - x for x, y in zip(a0, a1)]; tot = sum(d)
    if tot <= 0: return None, up
    return round(100.0 * (tot - d[3] - (d[4] if len(d) > 4 else 0)) / tot, 1), up
def _guest_cpu(port):
    """% CPU đang dùng TRONG máy (cộng mọi nhân, đo 2 giây). None = không đo được."""
    return _guest_cpu_up(port)[0]
def _idle_kind(p, seen, t):
    """(loại, lý do, số giây từ lần có người xem, số giây Android đã chạy | None) của 1 máy đang chạy. Loại: "busy" = CHẮC CHẮN máy đang
       có việc (có người xem · game / app ở màn trước · app của khách chạy nền) · "idle" = đứng yên hẳn · "soft" = không chắc (không đọc
       được, CPU cao ở màn hình chính)."""
    port = p["port"]; ago = t - seen.get(str(port), 0.0)
    if ago < 90: return "busy", "đang có người xem", ago, None
    if not booted(port): return "soft", "Android chưa sẵn sàng / mất kết nối", ago, None
    fg = _fg_pkgs(port)
    if not fg: return "soft", "không đọc được màn trước", ago, None
    hs = _home_pkgs(port)
    busy = sorted(x for x in fg if x not in hs and x not in IDLE_IGNORE and "launcher" not in x.lower())
    if busy: return "busy", "đang mở " + ", ".join(busy), ago, None
    bg = _fg_services(port)
    if bg: return "busy", "app chạy nền " + ", ".join(sorted(bg)), ago, None
    c, up = _guest_cpu_up(port)
    if c is None: return "soft", "không đo được CPU", ago, up
    if up is None: return "soft", "không đọc được máy đã chạy bao lâu", ago, None
    if c >= IDLE_CPU: return "soft", f"màn hình chính nhưng CPU trong máy {c:g}%", ago, up
    return "idle", f"màn hình chính · CPU {c:g}%", ago, up
def _idle_probe(p, seen, t):
    """(rảnh?, lý do, số giây từ lần có người xem) của 1 máy đang chạy — kiểu trả cũ."""
    k, why, ago, _up = _idle_kind(p, seen, t)
    return k == "idle", why, ago
def _dur(sec):
    """Số giây → chữ cho người đọc: "17 giờ 05 phút" · "12 phút"."""
    m = max(0, int(sec // 60))
    return f"{m // 60} giờ {m % 60:02d} phút" if m >= 60 else f"{m} phút"
def _sleep_one(p, why="", check_view=True, view_s=120):
    """Cho 1 máy NGỦ: đánh dấu ngủ TRƯỚC (bootall / cloudphoned không bật lại giữa chừng) → tắt êm. Không tắt được → bỏ dấu, chạy tiếp.
       view_s: có người mở máy trong ngần ấy giây gần đây (đọc LẠI viewers.json ngay trước khi tắt) → không tắt."""
    nm = p["name"]
    if check_view:
        ok, seen = _viewers()
        if not ok: return False, "phát hình không báo người xem — để máy chạy"
        if time.time() - seen.get(str(p["port"]), 0.0) < view_s: return False, "vừa có người mở máy — để máy chạy"
    q = rec(nm)
    if not q or q.get("hold"): return False, "máy vừa bị tạm dừng / xoá — bỏ qua"
    set_hold(nm, True, sleep=True)
    adb("disconnect", serial(p), timeout=15)
    i = IDX(p)
    if i is not None: memuc("stop", "-i", i, timeout=120)
    for _ in range(30):
        if not is_running(nm, p):
            if i is not None: _op_unmark(i)                # 16/11b: máy ngủ xong → khách mở là bật lại NGAY (không tính là "lệnh khác đang làm dở")
            return True, why
        time.sleep(2)
    set_hold(nm, False)
    return False, f"{EMU_NAME} chưa tắt được máy — để máy chạy tiếp"


# ====================================================================== 27/11a · CHIA ĐỀU CARD ĐỒ HOẠ (VGA)
# Khách thuê cấu hình thấp vẫn dùng được TOÀN BỘ card (card không chia theo gói): 1 máy chạy game nặng / FPS cao làm card 98% → mọi máy
# khác trên máy chủ giật. cloudphoned gọi "phonectl gpufair" ~1 phút / lần: đo % card (3D) TỪNG MÁY bằng bộ đếm "GPU Engine" của Windows
# (Windows 10 1709+), card bận ≥ GPU_FAIR_PCT mà 1 máy dùng ≥ max(GPU_FAIR_HOG, 2 × phần chia đều) → HẠ ƯU TIÊN CARD của máy đó (bộ lập lịch
# card của Windows: D3DKMTSetProcessSchedulingPriorityClass — cách OBS giữ hình mượt khi game ăn hết card): máy khác được card trước, máy đó
# chỉ dùng phần còn thừa. Không tắt, không đổi FPS, không mất dữ liệu của khách. 10 phút vẫn ăn quá phần → hạ thêm 1 bậc; hết ăn quá phần
# 10 phút → trả lại như cũ. Kết quả: redroid/gpufair.json + 1 dòng "GPUFAIR {json}" (cloudphoned báo web: máy nào ăn card).
GF_F = os.path.join(HOME, "redroid", "gpufair.json")
GF_ON = _cfn("GPU_FAIR", 1) > 0
GF_TOTAL = _cfn("GPU_FAIR_PCT", 85)            # card bận ≥ chừng này % mới xét máy ăn quá phần
GF_HOG = _cfn("GPU_FAIR_HOG", 25)              # máy dùng ≥ chừng này % card (và ≥ 2 lần phần chia đều) = ăn quá phần
GF_HOLD_S = _cfn("GPU_FAIR_HOLD_S", 600)       # giữ mỗi bậc ít nhất chừng này giây
GF_STARVE = _cfn("GPU_FAIR_STARVE", 3); GF_NS_S = _cfn("GPU_FAIR_NOSTARVE_S", 1800); GF_CHECK_S = 4
GF_CLS = {0: 2, 1: 1, 2: 0}                    # bậc → lớp ưu tiên card (D3DKMT: 0 IDLE · 1 BELOW_NORMAL · 2 NORMAL)
GF_PERF = r"\GPU Engine(*)\Utilization Percentage"


def gpu_by_pid(samples=3, eng=None):
    """{pid: % card 3D} của mọi tiến trình (cộng các nhân 3D) — trung bình các lần đo sau lần đầu. Windows không có bộ đếm → None.
       eng = {} → điền thêm {pid: {loại nhân: %}} mọi loại nhân (3D, Compute, Copy, Video…) để tìm tiến trình KHÔNG phải máy khách ăn card."""
    import csv, io
    try:
        r = subprocess.run(["typeperf", GF_PERF, "-sc", str(int(samples)), "-si", "1"], capture_output=True, text=True, timeout=90, creationflags=NOWIN)
    except Exception:
        return None
    rows = [x for x in csv.reader(io.StringIO(r.stdout or "")) if len(x) > 1]
    if len(rows) < 2 or "GPU Engine" not in ",".join(rows[0]): return None
    head, data = rows[0], rows[1:]
    data = data[1:] if len(data) > 1 else data                   # lần đo đầu của bộ đếm tỉ lệ thường = 0
    out = {}
    for j, h in enumerate(head[1:], 1):
        m = re.search(r"pid_(\d+)_.*engtype_([A-Za-z0-9_]+)", h, re.I)
        if not m: continue
        vals = []
        for row in data:
            try: vals.append(float(row[j]))
            except (ValueError, IndexError): pass
        if not vals: continue
        pid, et, v = int(m.group(1)), m.group(2), sum(vals) / len(vals)
        if et.lower() == "3d": out[pid] = out.get(pid, 0.0) + v
        if eng is not None: d = eng.setdefault(pid, {}); d[et] = d.get(et, 0.0) + v
    return out


def _proc_names(pids):
    """{pid: tên tiến trình} (tasklist) — chỉ để báo admin tiến trình nào ăn card."""
    import csv
    try:
        r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=30, creationflags=NOWIN)
        return {int(x[1]): x[0] for x in csv.reader((r.stdout or "").splitlines()) if len(x) > 1 and x[1].isdigit() and int(x[1]) in pids}
    except Exception:
        return {}


def _gpu_prio(pid, cls):
    """Đặt lớp ưu tiên CARD (bộ lập lịch đồ hoạ của Windows) cho 1 tiến trình. → True nếu được."""
    try:
        k, g = ctypes.windll.kernel32, ctypes.windll.gdi32
        h = k.OpenProcess(0x0200 | 0x0400, False, int(pid))         # PROCESS_SET_INFORMATION | PROCESS_QUERY_INFORMATION
        if not h: return False
        try:
            f = g.D3DKMTSetProcessSchedulingPriorityClass
            f.argtypes = [ctypes.c_void_p, ctypes.c_int]; f.restype = ctypes.c_long
            return f(h, int(cls)) == 0
        finally: k.CloseHandle(h)
    except Exception:
        return False


def _phone_pids():
    """{tên máy: [pid máy ảo chạy ngầm, pid cửa sổ]} của mọi máy đang chạy (MuMu: info · LDPlayer: list2) — 1 lần gọi giả lập."""
    out = {}
    try:
        if EMU == "mumu":
            byidx = {}
            for i, v in _mumu_info().items():
                ps = [int(x) for x in (v.get("headless_pid"), v.get("pid")) if str(x).strip().isdigit() and int(x) > 0]
                if ps and v.get("name"):
                    out[str(v["name"])] = ps
                    if str(i).isdigit(): byidx[int(i)] = str(v["name"])
            # 27/11e: MuMu chạy 2 tiến trình MuMuVMMHeadless / máy (vỏ + máy ảo thật, cùng dòng lệnh), info chỉ báo 1 pid — card đồ hoạ
            # lại do tiến trình máy thật dùng → trước đây máy khách MuMu không được tính % card (web báo nhầm "Ngoài máy khách:
            # MuMuVMMHeadless.exe …"). Gộp các MuMuVMMHeadless còn lại vào đúng máy: theo số máy trong dòng lệnh, không có thì theo pid cha.
            known = {p for ps in out.values() for p in ps}
            extra = {p for p in _img_pids({"mumuvmmheadless.exe"}) if p not in known}
            if extra and out:
                owner = {p: nm for nm, ps in out.items() for p in ps}
                for pid, (ix, ppid) in sorted(_hl_info(extra).items()):
                    nm = byidx.get(ix) if ix >= 0 else None
                    nm = nm or owner.get(ppid)
                    if nm and pid not in out[nm]: out[nm].append(pid)
        elif EMU == "ld":
            for ln in (_ldrun(["list2"], 60).stdout or "").splitlines():
                q = ln.strip().split(",")
                if len(q) >= 7 and q[0].strip().isdigit():
                    ps = [int(x) for x in (q[6], q[5]) if x.strip().isdigit() and int(x) > 0]
                    if ps: out[q[1].strip()] = ps
    except Exception:
        pass
    return out


def gpu_eff(util, clk, cmax):
    """27/11b · % card THẬT (giống cloudphoned): xung < 50% tối đa (card đang nghỉ) → nhân theo tỉ lệ xung."""
    if util is None or not clk or not cmax: return util
    r = clk / cmax
    return util if r >= 0.5 else round(util * r, 1)


def _smi_exe():
    """27/11l · nvidia-smi: trong PATH → System32 → thư mục NVSMI (driver cũ không đưa vào PATH) → kho driver."""
    for p in [shutil.which("nvidia-smi") or "", r"C:\Windows\System32\nvidia-smi.exe", r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"] + \
             sorted(glob.glob(r"C:\Windows\System32\DriverStore\FileRepository\nv*\nvidia-smi.exe"), reverse=True):
        if p and os.path.isfile(p): return p
    return "nvidia-smi"


def _nv_util():
    num = lambda x: float(x) if x.replace(".", "", 1).isdigit() else None
    exe = _smi_exe()
    for q in ("utilization.gpu,clocks.sm,clocks.max.sm", "utilization.gpu"):
        try:
            r = subprocess.run([exe, "--query-gpu=" + q, "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=15, creationflags=NOWIN)
            us = []
            for line in (r.stdout or "").strip().splitlines():
                f = [num(x.strip()) for x in line.split(",")]
                if len(f) != q.count(",") + 1: raise ValueError(line)
                if f[0] is not None: us.append(gpu_eff(f[0], f[1], f[2]) if len(f) == 3 else f[0])
            if us: return max(us)
        except Exception:
            continue
    return None


def gpufair_plan(use, total, old, t, names=None):
    """Quyết định bậc hạ ưu tiên cho từng máy (hàm thuần — bộ thử gọi thẳng). use = {tên: %}, old = sổ lần trước.
       → (sổ mới {tên: {lv, t, last, pct}}, máy chia đều được bao nhiêu %, ngưỡng ăn quá phần)."""
    n = max(1, len(use)); fair = 100.0 / n; hog_min = max(GF_HOG, 2 * fair)
    busy = total is not None and total >= GF_TOTAL
    new = {}
    for name, pct in sorted(use.items(), key=lambda kv: -kv[1]):
        o = old.get(name) or {}; lv = int(o.get("lv") or 0); ns = float(o.get("ns") or 0)
        if ns <= t: ns = 0
        if lv and busy and pct < GF_STARVE:       # đã hạ mà card vẫn bận, máy gần như không được chạy card (đói) → trả lại NGAY, GF_NS_S không hạ máy này
            new[name] = {"lv": 0, "t": t, "last": t, "pct": round(pct, 1), "ns": t + GF_NS_S, "starve": 1}; continue
        hog = busy and pct >= hog_min and not ns
        if hog:
            if lv == 0: lv, since = 1, t
            elif lv == 1 and t - float(o.get("t") or t) >= GF_HOLD_S: lv, since = 2, t
            else: since = float(o.get("t") or t)
            new[name] = {"lv": lv, "t": since, "last": t, "pct": round(pct, 1)}
        elif lv and t - float(o.get("last") or 0) < GF_HOLD_S:
            new[name] = dict(o, pct=round(pct, 1)); new[name].pop("starve", None)   # vừa hết ăn quá phần → giữ bậc thêm GF_HOLD_S
        elif ns:
            new[name] = {"lv": 0, "pct": round(pct, 1), "ns": ns}   # nhớ: máy này đang trong thời gian không hạ
    return new, round(fair, 1), round(hog_min, 1)


def cmd_gpufair(a):
    if not GF_ON: print("GPUFAIR " + json.dumps({"ok": False, "why": "off"})); return
    pids = _phone_pids()
    eng = {}; use_pid = gpu_by_pid(eng=eng)
    if use_pid is None: print("GPUFAIR " + json.dumps({"ok": False, "why": "khong co bo dem GPU Engine (Windows cu hon 10 1709)"})); return
    st = load(); mine = {p["name"] for p in st["phones"] if str(p.get("name", "")).startswith("cp_")}
    use = {nm: sum(use_pid.get(pid, 0.0) for pid in ps) for nm, ps in pids.items() if nm in mine}
    total = _nv_util()
    if total is None: total = min(100.0, sum(use_pid.values()))
    t = time.time()
    try: old = json.load(open(GF_F, encoding="utf-8")) or {}
    except Exception: old = {}
    old_ph = old.get("phones") if isinstance(old.get("phones"), dict) else {}
    new, fair, hog_min = gpufair_plan(use, total, old_ph, t)
    acts = []
    olv = lambda nm: int((old_ph.get(nm) or {}).get("lv") or 0)
    newly = [nm for nm in new if int(new[nm].get("lv") or 0) > olv(nm)]
    if newly and not a.dry:                       # vừa hạ máy nào → đặt ưu tiên, đo lại ngay: card vẫn bận mà máy đó ~0% (bị đói) → trả lại bậc cũ
        for nm in newly:
            for pid in pids.get(nm, []): _gpu_prio(pid, GF_CLS[int(new[nm]["lv"])])
        time.sleep(GF_CHECK_S)
        u2 = gpu_by_pid(); tot2 = _nv_util()
        if u2 is not None:
            if tot2 is None: tot2 = min(100.0, sum(u2.values()))
            for nm in newly:
                p2 = sum(u2.get(pid, 0.0) for pid in pids.get(nm, []))
                if tot2 >= GF_TOTAL and p2 < GF_STARVE:
                    pv = olv(nm)
                    for pid in pids.get(nm, []): _gpu_prio(pid, GF_CLS[pv])
                    acts.append("%s: hạ thì máy bị ĐÓI card (card vẫn bận, máy còn %.0f%%) → trả lại %s, %d phút không hạ máy này"
                                % (nm, p2, "bậc %d" % pv if pv else "bình thường", GF_NS_S // 60))
                    new[nm] = dict(old_ph.get(nm) or {"t": t, "last": t}, lv=pv, pct=round(p2, 1), ns=t + GF_NS_S, starve=1)
                    if not pv: new[nm] = {"lv": 0, "t": t, "last": t, "pct": round(p2, 1), "ns": t + GF_NS_S, "starve": 1}
    for nm in set(old_ph) | set(new):
        lv = int((new.get(nm) or {}).get("lv") or 0)
        if lv == int((old_ph.get(nm) or {}).get("lv") or 0) and lv == 0: continue
        ok = [_gpu_prio(pid, GF_CLS[lv]) for pid in pids.get(nm, [])] if not a.dry else []
        if lv != int((old_ph.get(nm) or {}).get("lv") or 0):
            acts.append("%s: %s (%.0f%% card)" % (nm, "trả lại ưu tiên card bình thường" if lv == 0 else "HẠ ưu tiên card bậc %d" % lv, (new.get(nm) or {}).get("pct", use.get(nm, 0))))
            if (new.get(nm) or {}).get("starve"): acts[-1] += " — hạ thì máy bị ĐÓI card (card vẫn bận) → trả lại, %d phút không hạ máy này" % (GF_NS_S // 60)
            if ok and not any(ok): acts[-1] += " — KHÔNG đặt được (cần quyền Admin)"
    top = [{"n": nm, "p": round(pct, 1), "lv": int((new.get(nm) or {}).get("lv") or 0)} for nm, pct in sorted(use.items(), key=lambda kv: -kv[1])[:5] if pct >= 1]
    mine_p = {pid for ps in pids.values() for pid in ps}             # 27/11b: tiến trình KHÔNG phải máy khách mà ăn card (vd máy ảo mồ côi) → báo admin
    oth = sorted(((max(d.values()), pid, max(d, key=d.get)) for pid, d in eng.items() if pid not in mine_p and d and max(d.values()) >= 5), reverse=True)[:3]
    nm_o = _proc_names({x[1] for x in oth}) if oth else {}
    other = [{"n": nm_o.get(pid, "pid %d" % pid), "pid": pid, "e": et, "p": round(p, 1)} for p, pid, et in oth]
    res = {"ok": True, "t": int(t), "total": total, "fair": fair, "hog": hog_min, "n": len(use), "top": top, "other": other,
           "held": round(sum(use.get(nm, 0.0) for nm, x in new.items() if x.get("lv")), 1)}
    if not a.dry:
        try:
            os.makedirs(os.path.dirname(GF_F), exist_ok=True)
            with open(GF_F + ".tmp", "w", encoding="utf-8") as f: json.dump({"t": t, "phones": new, "res": res}, f)
            os.replace(GF_F + ".tmp", GF_F)
        except Exception as e: print("không ghi được %s: %r" % (GF_F, e))
    for x in acts: print("GPUFAIR_ACT " + x)
    print("GPUFAIR " + json.dumps(res, ensure_ascii=False))


# 06/12d · ⚖️ CÂN CPU GIỮA 2 CPU. Máy chủ 2 CPU (2 × 36 luồng): Windows chia "nhóm CPU" (thường 1 nhóm / CPU) và đặt MỖI tiến trình vào
# 1 nhóm lúc tạo (chia vòng, KHÔNG BAO GIỜ chia lại) → máy ảo dồn về 1 CPU: đo thật 06/12 Server 9 CPU 1 53% · CPU 2 19%, Server 11
# 25% · 46%, ảnh chủ shop ~70% · ~10% → CPU gánh nặng lag / quá tải / sập trong khi CPU kia rảnh. cloudphoned gọi "phonectl cpufair"
# ~1 phút / lần: đo % từng nhóm + CPU từng máy khách (3 giây); nhóm nóng ≥ CPU_FAIR_MIN % và lệch ≥ CPU_FAIR_DIFF điểm → DỜI vài máy
# (tối đa CPU_FAIR_MAX / lượt, chọn máy vừa khít phần lệch) sang nhóm nguội: đổi nhóm CPU cho TỪNG LUỒNG của tiến trình máy ảo
# (SetThreadGroupAffinity) — máy vẫn chạy, khách không thấy gì, không mất dữ liệu. Máy đã dời được GHIM: mỗi lượt dời nốt luồng mới
# sinh; máy khởi động lại (đổi PID) → bỏ ghim (Windows tự chia lại). Máy vừa dời → CPU_FAIR_COOL_S giây không dời nữa (không đảo qua
# đảo lại). Giả lập chặn đổi luồng (quyền) → ghi "deny", 6 giờ sau mới thử lại máy đó, báo web. Tắt: CPU_FAIR=0 (máy chủ) hoặc admin
# tắt trên web (settings.cpu_fair = false → cloudphoned gọi "cpufair --reset": trả mọi máy đã dời về nhóm cũ).
CF_F = os.path.join(HOME, "redroid", "cpufair.json")
CF_ON = _cfn("CPU_FAIR", 1) > 0
CF_MIN = _cfn("CPU_FAIR_MIN", 35)              # nhóm nóng nhất ≥ chừng này % mới dời (máy chủ rảnh thì lệch không sao)
CF_DIFF = _cfn("CPU_FAIR_DIFF", 15)            # 2 nhóm lệch ≥ chừng này điểm % mới dời
CF_MAX = max(1, int(_cfn("CPU_FAIR_MAX", 2)))  # tối đa số máy dời mỗi lượt (~1 phút)
CF_COOL_S = _cfn("CPU_FAIR_COOL_S", 900)       # máy vừa dời → chừng này giây không dời nữa
CF_DENY_S = 6 * 3600; CF_SAMPLE_S = 3.0

# 25/12 · #66 · 🛡️ TRẦN CPU CỨNG TỪNG MÁY ẢO (Windows Job Object): máy ảo khách (MuMuVMMHeadless) không được ăn CPU máy chủ quá
# số nhân đã thuê (công thức max(CPU_CAP_MIN, paid * CPU_CAP_X + CPU_CAP_ADD) / tổng_luồng). Tắt: CPU_CAP=0 hoặc cpucap --off.
CC_F = os.path.join(HOME, "redroid", "cpucap.json")
CC_ON = _cfn("CPU_CAP", 1) > 0
CC_X = max(1.0, min(4.0, _cfn("CPU_CAP_X", 1.25)))
CC_ADD = max(0.0, min(8.0, _cfn("CPU_CAP_ADD", 0.5)))
CC_MIN = max(1.0, min(32.0, _cfn("CPU_CAP_MIN", 2)))
CC_INFO_CLASS = 15                             # JobObjectCpuRateControlInformation
CC_FLAG_ENABLE = 0x1                           # JOB_OBJECT_CPU_RATE_CONTROL_ENABLE
CC_FLAG_HARD_CAP = 0x4                         # JOB_OBJECT_CPU_RATE_CONTROL_HARD_CAP
CC_JOB_ACCESS = 0x1F001F                       # JOB_OBJECT_ALL_ACCESS
CC_PROC_ACCESS = 0x0100 | 0x0001 | 0x1000      # PROCESS_SET_QUOTA | PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION
CC_DUP_ACCESS = 0x0040                         # PROCESS_DUP_HANDLE
CC_DUP_SAME = 0x2                              # DUPLICATE_SAME_ACCESS
CC_ERR_EXISTS = 183                            # ERROR_ALREADY_EXISTS
CC_ERR_NOTSUP = 50                             # ERROR_NOT_SUPPORTED (Win10 1511: Job lồng nhau không hỗ trợ)
CC_PRIO_ACCESS = 0x1000 | 0x0200               # PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SET_INFORMATION
CC_QUERY_ACCESS = 0x1000                       # PROCESS_QUERY_LIMITED_INFORMATION
CC_PRIO_BELOW = 0x4000                         # BELOW_NORMAL_PRIORITY_CLASS
CC_PRIO_NORMAL = 0x20                          # NORMAL_PRIORITY_CLASS


class JOBOBJECT_CPU_RATE_CONTROL_INFORMATION(ctypes.Structure):
    _fields_ = [("ControlFlags", ctypes.c_ulong), ("CpuRate", ctypes.c_ulong)]


def _cpucap_rate(paid, total_lp, x=CC_X, add=CC_ADD, mn=CC_MIN):
    """Tính CpuRate (1..10000) cho Windows Job Object từ số nhân thuê và tổng luồng máy chủ. Không hợp lệ → None."""
    if isinstance(paid, bool) or isinstance(total_lp, bool): return None
    try:
        p = float(paid); lp = float(total_lp)
    except (TypeError, ValueError):
        return None
    if not (p > 0 and p < float("inf") and lp > 0 and lp < float("inf")): return None
    cap = max(float(mn), p * float(x) + float(add))
    return max(1, min(10000, int(round(cap / lp * 10000.0))))


_CC_K = []
def _cc_k():
    """kernel32 RIÊNG cho Job Object & prio dự phòng (use_last_error + argtypes riêng — không đụng ctypes.windll.kernel32 dùng chung)."""
    if not _CC_K:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        H, U, B, S = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_wchar_p
        k.CreateJobObjectW.argtypes = [H, S]; k.CreateJobObjectW.restype = H
        k.OpenJobObjectW.argtypes = [U, B, S]; k.OpenJobObjectW.restype = H
        k.SetInformationJobObject.argtypes = [H, B, H, U]; k.SetInformationJobObject.restype = B
        k.AssignProcessToJobObject.argtypes = [H, H]; k.AssignProcessToJobObject.restype = B
        k.IsProcessInJob.argtypes = [H, H, ctypes.POINTER(B)]; k.IsProcessInJob.restype = B
        k.OpenProcess.argtypes = [U, B, U]; k.OpenProcess.restype = H
        k.CloseHandle.argtypes = [H]; k.CloseHandle.restype = B
        k.GetActiveProcessorCount.argtypes = [ctypes.c_ushort]; k.GetActiveProcessorCount.restype = U
        k.DuplicateHandle.argtypes = [H, H, H, ctypes.POINTER(H), U, B, U]; k.DuplicateHandle.restype = B
        k.GetCurrentProcess.argtypes = []; k.GetCurrentProcess.restype = H
        k.GetProcessTimes.argtypes = [H] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4; k.GetProcessTimes.restype = B
        k.GetPriorityClass.argtypes = [H]; k.GetPriorityClass.restype = U
        k.SetPriorityClass.argtypes = [H, U]; k.SetPriorityClass.restype = B
        k.QueryFullProcessImageNameW.argtypes = [H, U, S, ctypes.POINTER(U)]; k.QueryFullProcessImageNameW.restype = B
        k.CreateToolhelp32Snapshot.argtypes = [U, U]; k.CreateToolhelp32Snapshot.restype = H
        k.Process32FirstW.argtypes = [H, ctypes.c_void_p]; k.Process32FirstW.restype = B
        k.Process32NextW.argtypes = [H, ctypes.c_void_p]; k.Process32NextW.restype = B
        _CC_K.append(k)
    return _CC_K[0]


class _CC_PE32W(ctypes.Structure):
    _fields_ = [("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong), ("th32ProcessID", ctypes.c_ulong),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", ctypes.c_ulong), ("cntThreads", ctypes.c_ulong),
                ("th32ParentProcessID", ctypes.c_ulong), ("pcPriClassBase", ctypes.c_long), ("dwFlags", ctypes.c_ulong),
                ("szExeFile", ctypes.c_wchar * 260)]


def _cc_snap(k):
    """{pid: (tên exe chữ thường, pid cha)} mọi tiến trình — Toolhelp32 ngay trong tiến trình (không gọi tasklist / PowerShell).
       Dùng khi máy ảo có pid mà không pid nào là MuMuVMMHeadless (máy chủ tasklist hỏng / MuMu chỉ báo pid vỏ). Lỗi → {}."""
    out = {}
    fs, f1, fn = (getattr(k, x, None) for x in ("CreateToolhelp32Snapshot", "Process32FirstW", "Process32NextW"))
    if fs is None or f1 is None or fn is None: return out
    try: h = fs(0x2, 0)                                                 # TH32CS_SNAPPROCESS
    except Exception: return out
    if not h or h == ctypes.c_void_p(-1).value: return out
    try:
        e = _CC_PE32W(); e.dwSize = ctypes.sizeof(_CC_PE32W)
        ok = f1(h, ctypes.byref(e)); guard = 0
        while ok and guard < 100000:
            out[int(e.th32ProcessID)] = ((e.szExeFile or "").lower(), int(e.th32ParentProcessID))
            ok = fn(h, ctypes.byref(e)); guard += 1
    except Exception:
        pass
    finally:
        try: k.CloseHandle(h)
        except Exception: pass
    return out


# 25/12: tiến trình MuMu KHÔNG phải máy ảo (cửa sổ / dịch vụ / quản lý) — máy Android 15 không chạy bằng MuMuVMMHeadless nên
# tìm máy ảo trong mọi tiến trình mumu*/nemu* còn lại có SỐ MÁY trong dòng lệnh.
CC_NOT_VM = {"mumunxdevice.exe", "mumuplayer.exe", "mumumanager.exe", "mumuvmmsvc.exe", "mumumultiplayer.exe",
             "mumuplayerservice.exe", "mumunxmain.exe", "mumuupdate.exe", "mumuupdater.exe", "mumurouter.exe"}


class _CC_USTR(ctypes.Structure):
    _fields_ = [("Length", ctypes.c_ushort), ("MaximumLength", ctypes.c_ushort), ("Buffer", ctypes.c_void_p)]


_CC_NT = []
def _cc_cmdline(k, pid):
    """Dòng lệnh 1 tiến trình — NtQueryInformationProcess(ProcessCommandLineInformation = 60, Windows 8.1+), không cần WMI /
       PowerShell (máy chủ WMI hỏng thì _hl_info rỗng). ntdll RIÊNG (argtypes riêng). Lỗi → ""."""
    try:
        if not _CC_NT:
            f = ctypes.WinDLL("ntdll").NtQueryInformationProcess
            f.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
            f.restype = ctypes.c_long
            _CC_NT.append(f)
        f = _CC_NT[0]
    except Exception:
        return ""
    hp = k.OpenProcess(CC_QUERY_ACCESS, 0, int(pid))
    if not hp: return ""
    try:
        buf = ctypes.create_string_buffer(65536); rl = ctypes.c_ulong(0)
        if f(hp, 60, buf, len(buf), ctypes.byref(rl)) != 0: return ""
        us = _CC_USTR.from_buffer(buf)
        if not us.Buffer or not us.Length: return ""
        return ctypes.wstring_at(us.Buffer, us.Length // 2)
    except Exception:
        return ""
    finally:
        k.CloseHandle(hp)


def _cc_ix_of(cl):
    """Số máy MuMu trong dòng lệnh MuMuVMMHeadless (--comment MuMuPlayer-12.0-<số>) — cùng mẫu _hl_info. Không có → -1."""
    m = re.search(r"--comment\s+\"?[^\s\"]*?-(\d+)\"?(?:\s|$)", cl or "") or re.search(r"MuMuPlayer[^\s\"\\]*?-(\d+)(?![\d.])", cl or "")
    return int(m.group(1)) if m else -1


def _cc_is_headless(k, pid):
    """Dự phòng khi hl rỗng/thiếu: đọc tên ảnh tiến trình bằng OpenProcess(0x1000) + QueryFullProcessImageNameW."""
    fn = getattr(k, "QueryFullProcessImageNameW", None)
    if fn is None: return False
    hp = k.OpenProcess(CC_QUERY_ACCESS, 0, int(pid))
    if not hp: return False
    try:
        buf = ctypes.create_unicode_buffer(1024)
        sz = ctypes.c_ulong(len(buf))
        if fn(hp, 0, buf, ctypes.byref(sz)):
            p = (buf.value or "").replace("\\", "/")
            return os.path.basename(p).lower() == "mumuvmmheadless.exe"
        return False
    except Exception:
        return False
    finally:
        k.CloseHandle(hp)


def _cc_keep_name(k, hjob, pid):
    """Nhân bản handle Job Object sang tiến trình máy ảo để tên Job tồn tại suốt vòng đời máy ảo (KHÔNG đóng handle đích). → (ok, last_err)."""
    hp = k.OpenProcess(CC_DUP_ACCESS, 0, int(pid))
    if not hp: return False, ctypes.get_last_error()
    try:
        out = ctypes.c_void_p(0)
        if k.DuplicateHandle(k.GetCurrentProcess(), hjob, hp, ctypes.byref(out), 0, 0, CC_DUP_SAME):
            return True, 0
        return False, ctypes.get_last_error()
    finally:
        k.CloseHandle(hp)


def _cc_set_rate(k, hjob, rate, enable=True):
    """Đặt (enable=True) hoặc gỡ (enable=False → ControlFlags=0) trần CPU cứng trên Job Object. → (ok, last_err)."""
    flags = (CC_FLAG_ENABLE | CC_FLAG_HARD_CAP) if enable else 0
    info = JOBOBJECT_CPU_RATE_CONTROL_INFORMATION(flags, int(rate) if enable else 0)
    if k.SetInformationJobObject(hjob, CC_INFO_CLASS, ctypes.byref(info), ctypes.sizeof(info)):
        return True, 0
    return False, ctypes.get_last_error()


def _cc_assign_pid(k, hjob, pid):
    """Gắn 1 tiến trình vào Job Object (nếu đã ở trong job đó thì bỏ qua). Không bao giờ huỷ tiến trình. → (ok, last_err, step)."""
    hp = k.OpenProcess(CC_PROC_ACCESS, 0, int(pid))
    if not hp: return False, ctypes.get_last_error(), "open"
    try:
        in_job = ctypes.c_int(0)
        if k.IsProcessInJob(hp, hjob, ctypes.byref(in_job)) and in_job.value:
            return True, 0, "skip"
        if k.AssignProcessToJobObject(hjob, hp):
            return True, 0, "assign"
        return False, ctypes.get_last_error(), "assign"
    finally:
        k.CloseHandle(hp)


def _cc_already_capped(k, old, nm, ps, rate):
    """Tránh tạo job lồng nhau quá 100 tầng trên Windows khi lượt trước đã đóng handle nhưng máy vẫn giữ nguyên PID + mức trần."""
    if not isinstance(old, dict) or not old.get("on"): return False
    ov = (old.get("vms") or {}).get(nm)
    if not isinstance(ov, dict) or ov.get("mode") == "prio" or ov.get("err") or ov.get("rate") != rate or ov.get("pids") != ps:
        return False
    for pid in ps:
        hp = k.OpenProcess(CC_PROC_ACCESS, 0, int(pid))
        if not hp: return False
        try:
            in_job = ctypes.c_int(0)
            if not (k.IsProcessInJob(hp, None, ctypes.byref(in_job)) and in_job.value):
                return False
        finally:
            k.CloseHandle(hp)
    return True


def _cc_save(d):
    try:
        os.makedirs(os.path.dirname(CC_F), exist_ok=True)
        with open(CC_F + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f)
        os.replace(CC_F + ".tmp", CC_F)
    except Exception as e:
        print("không ghi được %s: %r" % (CC_F, e))


def _cc_prio_vm(k, nm, ps, cap_cores, off, old_vm, t):
    """Trần CPU dự phòng cho Win10 1511 (khi Job báo lỗi 50): đo CPU qua GetProcessTimes, vượt cap_cores → hạ BELOW_NORMAL (0x4000);
       đang bị hạ mà dưới 0,8×cap_cores hoặc off=True → trả lớp gốc (mặc định NORMAL 0x20). Luôn CloseHandle; mọi lỗi chỉ ghi err."""
    ov = old_vm if isinstance(old_vm, dict) else {}
    old_cpu = ov.get("cpu") if isinstance(ov.get("cpu"), dict) else {}
    old_orig = ov.get("orig") if isinstance(ov.get("orig"), dict) else {}
    was_low = bool(ov.get("low"))
    errs = []; new_cpu = {}; handles = {}; used = 0.0; valid = False
    try:
        for pid in ps:
            ip = int(pid)
            hp = k.OpenProcess(CC_PRIO_ACCESS, 0, ip)
            if not hp:
                le = ctypes.get_last_error()
                if le not in (0, 87): errs.append("open_pid_%d:%d" % (ip, le))
                continue
            handles[ip] = hp
        for ip, hp in handles.items():
            sp = str(ip)
            ct, et, kt, ut = (ctypes.c_ulonglong(), ctypes.c_ulonglong(),
                              ctypes.c_ulonglong(), ctypes.c_ulonglong())
            if k.GetProcessTimes(hp, ctypes.byref(ct), ctypes.byref(et), ctypes.byref(kt), ctypes.byref(ut)):
                c100 = int(kt.value) + int(ut.value)
                new_cpu[sp] = [c100, t]
                prev = old_cpu.get(sp, old_cpu.get(ip))
                if isinstance(prev, (list, tuple)) and len(prev) >= 2:
                    try:
                        dt = float(t) - float(prev[1])
                        dc = c100 - int(prev[0])
                    except (TypeError, ValueError):
                        dt = -1.0; dc = -1
                    if 20.0 <= dt <= 600.0 and dc >= 0:
                        used += (dc / 1e7) / dt
                        valid = True
            else:
                errs.append("times_pid_%d:%d" % (ip, ctypes.get_last_error()))
        new_orig = {}
        for ip in handles:
            sp = str(ip)
            v = old_orig.get(sp, old_orig.get(ip))
            if isinstance(v, int) and not isinstance(v, bool) and v > 0:
                new_orig[sp] = v
        low = bool(new_orig) if handles else False                  # "low" theo orig của ĐÚNG pid đang chạy (máy ảo bật lại → pid mới chưa bị hạ)
        if off:
            restore_fail = False
            if was_low or new_orig:
                for ip, hp in handles.items():
                    sp = str(ip)
                    cls = new_orig.get(sp, CC_PRIO_NORMAL)
                    if k.SetPriorityClass(hp, cls):
                        new_orig.pop(sp, None)
                    else:
                        restore_fail = True
                        errs.append("set_prio_%d:%d" % (ip, ctypes.get_last_error()))
            else:
                new_orig = {}
            low = bool(new_orig) or restore_fail
        elif valid and handles:
            if used > float(cap_cores):
                ok_any = False
                for ip, hp in handles.items():
                    sp = str(ip)
                    if sp not in new_orig:
                        cur = int(k.GetPriorityClass(hp) or 0)
                        if not cur:
                            errs.append("get_prio_%d:%d" % (ip, ctypes.get_last_error()))
                            cur = CC_PRIO_NORMAL
                        new_orig[sp] = cur
                    if k.SetPriorityClass(hp, CC_PRIO_BELOW):
                        ok_any = True
                    else:
                        errs.append("set_prio_%d:%d" % (ip, ctypes.get_last_error()))
                if ok_any: low = True
            elif (was_low or new_orig) and used < 0.8 * float(cap_cores):
                restore_fail = False
                for ip, hp in handles.items():
                    sp = str(ip)
                    cls = new_orig.get(sp, CC_PRIO_NORMAL)
                    if k.SetPriorityClass(hp, cls):
                        new_orig.pop(sp, None)
                    else:
                        restore_fail = True
                        errs.append("set_prio_%d:%d" % (ip, ctypes.get_last_error()))
                low = bool(new_orig) or restore_fail
    except Exception as e:
        errs.append(repr(e))
    finally:
        for hp in handles.values():
            try: k.CloseHandle(hp)
            except Exception: pass
    return {"mode": "prio", "low": bool(low), "used": round(used, 2),
            "cpu": new_cpu, "orig": new_orig, "err": "; ".join(errs)}


def _cc_apply_vm(k, nm, ps, rate, off, old):
    """Áp hoặc gỡ trần CPU cho 1 máy ảo MuMu (giữ tên Job sống theo tiến trình máy ảo). Lỗi 50 khi gán → chuyển chế độ prio. → {"applied", "err", "keep", "mode"}."""
    jname = "cbcap_%s_%d" % (nm, ps[0])
    vm_err = []; applied = False; keep = ""; mode = "job"
    try:
        if off:
            hj = k.OpenJobObjectW(CC_JOB_ACCESS, 0, jname)
            if hj:
                keep = "open"
                try:
                    ok_r, le = _cc_set_rate(k, hj, 0, enable=False)
                    if ok_r: applied = True
                    else: vm_err.append("clear_rate:%d" % le)
                finally:
                    k.CloseHandle(hj)
            else:
                le = ctypes.get_last_error()
                if le == 2: keep = "gone"
                elif le != 0: vm_err.append("open_job:%d" % le)
                else: keep = "gone"
        else:
            hj = k.OpenJobObjectW(CC_JOB_ACCESS, 0, jname)
            if hj:
                keep = "open"
                try:
                    ok_r, le = _cc_set_rate(k, hj, rate, enable=True)
                    if not ok_r:
                        vm_err.append("set_rate:%d" % le)
                    else:
                        for pid in ps:
                            ok_a, le, step = _cc_assign_pid(k, hj, pid)
                            if not ok_a:
                                if step == "assign" and le == CC_ERR_NOTSUP:
                                    mode = "prio"; vm_err.clear(); keep = ""; break
                                vm_err.append("%s_pid_%d:%d" % (step, pid, le))
                finally:
                    k.CloseHandle(hj)
                if mode == "job" and not vm_err: applied = True
            elif _cc_already_capped(k, old, nm, ps, rate):
                return {"applied": True, "err": "", "keep": "skip", "mode": "job"}
            else:
                hj = k.CreateJobObjectW(None, jname)
                le_cr = ctypes.get_last_error()
                if not hj:
                    vm_err.append("create_job:%d" % le_cr)
                else:
                    try:
                        ok_r, le = _cc_set_rate(k, hj, rate, enable=True)
                        if not ok_r:
                            vm_err.append("set_rate:%d" % le)
                        else:
                            for pid in ps:
                                ok_a, le, step = _cc_assign_pid(k, hj, pid)
                                if not ok_a:
                                    if step == "assign" and le == CC_ERR_NOTSUP:
                                        mode = "prio"; vm_err.clear(); keep = ""; break
                                    vm_err.append("%s_pid_%d:%d" % (step, pid, le))
                            if mode == "prio":
                                _cc_set_rate(k, hj, 0, enable=False)   # pid gán được trước lỗi 50 không bị kẹt trần cứng nửa vời (prio lo)
                            if mode == "job":
                                if le_cr == CC_ERR_EXISTS:
                                    keep = "open"
                                else:
                                    ok_k, le_k = _cc_keep_name(k, hj, ps[0])
                                    keep = "dup" if ok_k else "dup_fail:%d" % le_k
                    finally:
                        k.CloseHandle(hj)
                    if mode == "job" and not vm_err: applied = True
    except Exception as e:
        vm_err.append(repr(e))
    return {"applied": applied, "err": "; ".join(vm_err), "keep": keep, "mode": mode}


def _cpucap_apply(off=False, dry=False, pids=None):
    """Áp (off=False) hoặc gỡ (off=True) trần CPU cứng cho từng máy ảo MuMu (chỉ tiến trình mumuvmmheadless.exe)."""
    if not _WIN: return {"ok": False, "why": "khong phai Windows"}
    if EMU != "mumu": return {"ok": False, "why": "khong phai MuMu"}
    try:
        k = _cc_k()
        total_lp = int(k.GetActiveProcessorCount(0xFFFF) or 0)
    except Exception as e:
        return {"ok": False, "why": "kernel32:%r" % (e,)}
    if total_lp <= 0:
        return {"ok": False, "why": "khong doc duoc so luong CPU"}
    st = load()
    paid_map = {}
    for p in (st.get("phones") or []):
        nm = str(p.get("name") or "")
        if not nm.startswith("cp_"): continue
        c = p.get("cpu")
        if isinstance(c, bool): continue
        try: cf = float(c)
        except (TypeError, ValueError): continue
        if cf > 0 and cf < float("inf"): paid_map[nm] = cf
    raw_pids = _phone_pids() if pids is None else pids
    hl = dict(_img_pids({"mumuvmmheadless.exe"}) or {})
    try: old = json.load(open(CC_F, encoding="utf-8")) or {}
    except Exception: old = {}
    old_vms = old.get("vms") if isinstance(old.get("vms"), dict) else {}
    t = time.time()
    np_cnt = len(paid_map); nopid_cnt = 0; nohl_cnt = 0
    vms_out = {}; applied = 0; err_cnt = 0; dup_cnt = 0; pm_cnt = 0; low_cnt = 0; e1 = ""
    snap = None; taken = set(); nohl_e = ""; ix_map = None; hl_ix = {}; ot_ix = {}; ot_ex = []; a15 = set(); nx_cnt = 0                       # Toolhelp32 chỉ chụp khi cần · pid đã gắn máy · tên tiến trình máy không khớp
    for nm, paid in sorted(paid_map.items()):
        raw_ps = sorted({int(x) for x in (raw_pids.get(nm) or []) if str(x).strip().isdigit() and int(x) > 0})
        if not raw_ps:
            nopid_cnt += 1
            continue
        for pid in raw_ps:
            if pid not in hl and _cc_is_headless(k, pid):
                hl[pid] = "MuMuVMMHeadless.exe"
        ps = [pid for pid in raw_ps if pid in hl]
        if not ps:
            # 25/12: máy chủ chỉ thấy pid vỏ (vd MuMuNxDevice) / tasklist thiếu → tìm MuMuVMMHeadless bằng Toolhelp32: chính pid đó,
            # hoặc tiến trình CON / CHÁU của pid máy (MuMu chạy vỏ → máy ảo thật). Mỗi pid chỉ gắn cho 1 máy.
            if snap is None: snap = _cc_snap(k)
            hs = {p for p, (ex, _pp) in snap.items() if ex == "mumuvmmheadless.exe"}
            for p in hs: hl.setdefault(p, "MuMuVMMHeadless.exe")
            ps = [pid for pid in raw_ps if pid in hl]
            if not ps:
                kid = {p for p in hs if snap[p][1] in raw_ps and p not in taken}
                kid |= {p for p in hs if snap[p][1] in kid and p not in taken}
                ps = sorted(kid)
            if not ps and snap:
                # 25/12: MuMu chỉ báo pid cửa sổ (MuMuNxDevice) và máy ảo không phải tiến trình con → ghép theo SỐ MÁY trong
                # dòng lệnh (đọc bằng ntdll, không WMI) với số máy MuMu báo cho tên máy này: MuMuVMMHeadless trước,
                # rồi tới tiến trình mumu*/nemu* khác (máy Android 15 không chạy bằng MuMuVMMHeadless).
                if ix_map is None:
                    ix_map = {}
                    try:
                        # KHÔNG gọi mumu-cli lần 2 trong lượt (MuMu chậm → cpufair quá 180 giây, web mất số liệu): dùng kết quả
                        # _phone_pids vừa đọc (bộ đệm _MUMU_INFO ≤ 15 phút); không có thì thôi ghép theo số máy.
                        mi = _MUMU_INFO["v"] if time.time() - float(_MUMU_INFO.get("t") or 0) < 900 else {}
                        ix_map = {str(v.get("name")): int(i) for i, v in mi.items() if v.get("name")}
                        a15 = {str(v.get("name")) for v in mi.values() if v.get("name") and _mumu_major(v) == "15"}
                    except Exception: ix_map = {}
                    hl_ix = {p: _cc_ix_of(_cc_cmdline(k, p)) for p in sorted(hs)}
                    oth = sorted(p for p, (ex, _pp) in snap.items() if ex.startswith(("mumu", "nemu")) and ex not in CC_NOT_VM
                                 and ex != "mumuvmmheadless.exe")
                    ot_ix = {p: _cc_ix_of(_cc_cmdline(k, p)) for p in oth[:64]}
                    ot_ex = sorted({snap[p][0] for p in oth})[:3]
                want = ix_map.get(nm, -1)
                if want >= 0:
                    ps = sorted(p for p, ix in hl_ix.items() if ix == want and p not in taken)
                    if not ps:
                        ps = sorted(p for p, ix in ot_ix.items() if ix == want and p not in taken)
                        for p in ps: hl.setdefault(p, snap[p][0])
                if not ps and nm in a15:
                    # máy Android 15: MuMu chạy máy ảo NGAY TRONG MuMuNxDevice (không có MuMuVMMHeadless, không tiến trình nào
                    # khác mang số máy — đo trên máy chủ thật 25/12) → trần đặt lên chính MuMuNxDevice của máy (trần ≥ 2 nhân).
                    ps = sorted(p for p in raw_ps if (snap.get(p) or ("", 0))[0] == "mumunxdevice.exe" and p not in taken)
                    if ps: nx_cnt += 1
        if not ps:
            nohl_cnt += 1
            if not nohl_e:
                if snap is None: snap = _cc_snap(k)
                nohl_e = "nohl:" + ",".join((snap.get(p) or ("?", 0))[0] for p in raw_ps[:3])
                if ix_map is not None:                                     # máy ảo có / không đọc được số máy, MuMu có báo số máy không
                    nohl_e += ";hs=%d;ix=%d;want=%d" % (len(hl_ix), sum(1 for v in hl_ix.values() if v >= 0), ix_map.get(nm, -1))
                    if ot_ex: nohl_e += ";x=" + "/".join(ot_ex)                 # tên tiến trình MuMu lạ (để thêm vào cách tìm)
            continue
        taken.update(ps)
        rate = _cpucap_rate(paid, total_lp, x=CC_X, add=CC_ADD, mn=CC_MIN)
        if rate is None: continue
        cap_cores = round(min(float(total_lp), max(float(CC_MIN), paid * float(CC_X) + float(CC_ADD))), 2)
        ov = old_vms.get(nm) if isinstance(old_vms.get(nm), dict) else {}
        if dry:
            md = "prio" if ov.get("mode") == "prio" else "job"
            vms_out[nm] = {"paid": paid, "cap_cores": cap_cores, "rate": 0 if off else rate, "pids": ps, "mode": md, "err": "", "keep": ""}
            if md == "prio": pm_cnt += 1
            applied += 1
            continue
        if ov.get("mode") == "prio":
            pr = _cc_prio_vm(k, nm, ps, cap_cores, off, ov, t)
            pm_cnt += 1
            if pr["low"]: low_cnt += 1
            if pr["err"]:
                err_cnt += 1
                if not e1: e1 = str(pr["err"])[:80]
            else:
                applied += 1
            vms_out[nm] = {"paid": paid, "cap_cores": cap_cores, "rate": 0, "pids": ps,
                           "mode": "prio", "low": pr["low"], "used": pr["used"],
                           "cpu": pr["cpu"], "orig": pr["orig"], "err": pr["err"], "keep": ""}
            continue
        r = _cc_apply_vm(k, nm, ps, rate, off, old)
        if r.get("mode") == "prio":
            pr = _cc_prio_vm(k, nm, ps, cap_cores, off, ov, t)
            pm_cnt += 1
            if pr["low"]: low_cnt += 1
            if pr["err"]:
                err_cnt += 1
                if not e1: e1 = str(pr["err"])[:80]
            else:
                applied += 1
            vms_out[nm] = {"paid": paid, "cap_cores": cap_cores, "rate": 0, "pids": ps,
                           "mode": "prio", "low": pr["low"], "used": pr["used"],
                           "cpu": pr["cpu"], "orig": pr["orig"], "err": pr["err"], "keep": ""}
            continue
        if r["applied"]: applied += 1
        if r["err"]:
            err_cnt += 1
            if not e1: e1 = str(r["err"])[:80]
        if r["keep"] == "dup": dup_cnt += 1
        vms_out[nm] = {"paid": paid, "cap_cores": cap_cores, "rate": 0 if off else rate, "pids": ps,
                       "mode": "job", "err": r["err"], "keep": r["keep"]}
    if not dry:
        _cc_save({"t": int(t), "on": not off, "total_lp": total_lp, "x": CC_X, "add": CC_ADD, "min": CC_MIN,
                  "n": applied, "dup": dup_cnt, "pm": pm_cnt, "low": low_cnt,
                  "np": np_cnt, "nopid": nopid_cnt, "nohl": nohl_cnt, "vms": vms_out})
    res = {"ok": True, "n": applied, "lp": total_lp, "x": CC_X, "err": err_cnt, "dup": dup_cnt,
           "pm": pm_cnt, "low": low_cnt, "np": np_cnt, "nopid": nopid_cnt, "nohl": nohl_cnt}
    if not e1 and not nohl_e and nx_cnt: nohl_e = "a15nx=%d" % nx_cnt     # số máy Android 15 áp trần lên MuMuNxDevice
    if not e1 and nohl_e: e1 = nohl_e[:80]                           # không lỗi nào khác → báo tên tiến trình của máy không tìm ra máy ảo
    if e1: res["e1"] = e1
    return res


def _cc_cfg(cap):
    """25/12: 8 số trần CPU gắn CUỐI metrics.cpu_fair.cfg (cloudphoned chuyển nguyên cfg lên web; web chỉ đọc cfg[0..3])
       → [n, err, dup, pm, low, np, nopid, nohl] (+ e1 nếu có); trần tắt / lỗi → [] (web không đổi)."""
    if not isinstance(cap, dict) or not cap.get("ok"): return []
    try:
        out = [int(cap.get("n") or 0), int(cap.get("err") or 0), int(cap.get("dup") or 0),
               int(cap.get("pm") or 0), int(cap.get("low") or 0),
               int(cap.get("np") or 0), int(cap.get("nopid") or 0), int(cap.get("nohl") or 0)]
    except (TypeError, ValueError): return []
    if cap.get("e1"): out.append(str(cap["e1"])[:80])
    return out

def cmd_cpucap(a):
    res = _cpucap_apply(off=bool(getattr(a, "off", False)), dry=bool(getattr(a, "dry", False)))
    print("CPUCAP " + json.dumps(res, ensure_ascii=False))


def cpufair_plan(grp, vms, old, t):
    """Chọn máy dời sang nhóm CPU nào (hàm thuần — bộ thử gọi thẳng).
       grp = [{"n": số luồng, "pct": % bận}, …] từng nhóm · vms = {tên: {"g": nhóm đang chạy (None = chưa rõ), "use": số luồng đang dùng}}
       old = sổ {tên: {"home", "pin", "t", "deny"}} → ([(tên, từ nhóm, sang nhóm, use)], {"diff", "need", "hot", "cold", "why"})."""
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
    for nm, v in vms.items():
        o = old.get(nm) or {}
        if v.get("g") != hot or float(v.get("use") or 0) < 0.05: continue
        if float(o.get("deny") or 0) > t or t - float(o.get("t") or 0) < CF_COOL_S: continue
        cands.append((nm, float(v["use"]), o.get("home")))
    moves = []
    while cands and len(moves) < CF_MAX and need >= 0.25:
        fit = [c for c in cands if c[1] <= 1.5 * need]              # dời xong phần lệch còn ≤ ½ → không đảo chiều
        if not fit: break
        nm, u, home = min(fit, key=lambda c: (abs(need - c[1]) - (0.3 if c[2] == cold else 0.0), c[0]))   # máy vốn ở nhóm nguội → ưu tiên trả về nhà (RAM gần CPU)
        moves.append((nm, hot, cold, round(u, 2))); need -= u; cands = [c for c in cands if c[0] != nm]
    if not moves: info["why"] = "khongkhop" if cands else "khongcomay"
    return moves, info


class _CfGA(ctypes.Structure):
    _fields_ = [("Mask", ctypes.c_size_t), ("Group", ctypes.c_ushort), ("Res", ctypes.c_ushort * 3)]


class _CfTE(ctypes.Structure):
    _fields_ = [("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong), ("tid", ctypes.c_ulong), ("pid", ctypes.c_ulong),
                ("base", ctypes.c_long), ("delta", ctypes.c_long), ("flags", ctypes.c_ulong)]


_CF_K = []
def _cf_k():
    """kernel32 RIÊNG (use_last_error + khai kiểu đối số riêng — không đụng ctypes.windll.kernel32 các hàm khác đang dùng)."""
    if not _CF_K:
        k = ctypes.WinDLL("kernel32", use_last_error=True); H = ctypes.c_void_p; U = ctypes.c_ulong
        k.CreateToolhelp32Snapshot.restype = H; k.CreateToolhelp32Snapshot.argtypes = [U, U]
        k.Thread32First.argtypes = [H, ctypes.POINTER(_CfTE)]; k.Thread32Next.argtypes = [H, ctypes.POINTER(_CfTE)]
        k.OpenThread.restype = H; k.OpenThread.argtypes = [U, ctypes.c_int, U]
        k.OpenProcess.restype = H; k.OpenProcess.argtypes = [U, ctypes.c_int, U]
        k.CloseHandle.argtypes = [H]
        k.GetThreadGroupAffinity.argtypes = [H, ctypes.POINTER(_CfGA)]
        k.SetThreadGroupAffinity.argtypes = [H, ctypes.POINTER(_CfGA), ctypes.POINTER(_CfGA)]
        k.GetProcessTimes.argtypes = [H] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4
        k.GetActiveProcessorCount.restype = U; k.GetActiveProcessorCount.argtypes = [ctypes.c_ushort]
        k.GetActiveProcessorGroupCount.restype = ctypes.c_ushort; k.GetActiveProcessorGroupCount.argtypes = []
        _CF_K.append(k)
    return _CF_K[0]


def _cf_threads(pids):
    """{pid: [tid, …]} các luồng của các tiến trình trong pids (Toolhelp32 — 1 lần chụp cho cả máy)."""
    k = _cf_k(); out = {}; pids = {int(p) for p in pids}
    h = k.CreateToolhelp32Snapshot(4, 0)                               # TH32CS_SNAPTHREAD
    if not h or h == ctypes.c_void_p(-1).value: return out
    try:
        te = _CfTE(); te.dwSize = ctypes.sizeof(_CfTE)
        ok = k.Thread32First(h, ctypes.byref(te))
        while ok:
            if int(te.pid) in pids: out.setdefault(int(te.pid), []).append(int(te.tid))
            ok = k.Thread32Next(h, ctypes.byref(te))
    finally: k.CloseHandle(h)
    return out


def _cf_ptimes(pids):
    """{pid: giờ CPU đã dùng (100 ns, nhân + người dùng)} — PROCESS_QUERY_LIMITED_INFORMATION."""
    k = _cf_k(); out = {}
    for pid in pids:
        h = k.OpenProcess(0x1000, 0, int(pid))
        if not h: continue
        try:
            c, e, kt, ut = ctypes.c_ulonglong(), ctypes.c_ulonglong(), ctypes.c_ulonglong(), ctypes.c_ulonglong()
            if k.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(ut)): out[int(pid)] = kt.value + ut.value
        finally: k.CloseHandle(h)
    return out


def _cf_tgroups(tids):
    """{tid: nhóm CPU của luồng} — THREAD_QUERY_LIMITED_INFORMATION."""
    k = _cf_k(); out = {}
    for tid in tids:
        h = k.OpenThread(0x0800, 0, int(tid))
        if not h: continue
        try:
            ga = _CfGA()
            if k.GetThreadGroupAffinity(h, ctypes.byref(ga)): out[int(tid)] = int(ga.Group)
        finally: k.CloseHandle(h)
    return out


def _cf_move(tids, g):
    """Dời các luồng sang nhóm CPU g (được chạy MỌI luồng của nhóm) → (số luồng đã ở / đã sang g, số bị CHẶN quyền, số lỗi khác).
       Luồng đã ở nhóm g thì để nguyên (giữ mặt nạ riêng nếu giả lập tự ghim trong nhóm)."""
    k = _cf_k(); n = int(k.GetActiveProcessorCount(int(g)))
    if n <= 0: return 0, 0, len(tids)
    ga = _CfGA(); ga.Mask = (1 << n) - 1; ga.Group = int(g)
    ok = den = bad = 0
    for tid in tids:
        h = k.OpenThread(0x0020 | 0x0040, 0, int(tid))                # THREAD_SET_INFORMATION | THREAD_QUERY_INFORMATION
        if not h:
            if ctypes.get_last_error() == 5: den += 1
            else: bad += 1                                            # luồng vừa kết thúc (87) …
            continue
        try:
            cur = _CfGA()
            if k.GetThreadGroupAffinity(h, ctypes.byref(cur)) and int(cur.Group) == int(g): ok += 1; continue
            if k.SetThreadGroupAffinity(h, ctypes.byref(ga), None): ok += 1
            elif ctypes.get_last_error() == 5: den += 1
            else: bad += 1
        finally: k.CloseHandle(h)
    return ok, den, bad


def _cf_save(d):
    try:
        os.makedirs(os.path.dirname(CF_F), exist_ok=True)
        with open(CF_F + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f)
        os.replace(CF_F + ".tmp", CF_F)
    except Exception as e: print("không ghi được %s: %r" % (CF_F, e))


def cmd_cpufair(a):
    out = lambda d: print("CPUFAIR " + json.dumps(d, ensure_ascii=False))
    if not _WIN: return out({"ok": False, "why": "khong phai Windows"})
    raw_pids = None; cap = None
    try:
        if EMU == "mumu": raw_pids = _phone_pids()
        cap = _cpucap_apply(off=(a.reset or not CC_ON), dry=getattr(a, "dry", False), pids=raw_pids)
        print("CPUCAP " + json.dumps(cap, ensure_ascii=False))
    except Exception as e:
        cap = {"ok": False, "why": repr(e)}
        print("CPUCAP " + json.dumps(cap, ensure_ascii=False))
    if not CF_ON and not a.reset: return out({"ok": False, "why": "off"})
    t = time.time()
    try: old = json.load(open(CF_F, encoding="utf-8")) or {}
    except Exception: old = {}
    old_ph = old.get("phones") if isinstance(old.get("phones"), dict) else {}
    try: ng = int(_cf_k().GetActiveProcessorGroupCount() or 1)
    except Exception: ng = 1
    if ng < 2 and not a.reset: return out({"ok": False, "why": "1 nhom CPU"})
    st = load(); mine = {p["name"] for p in st["phones"] if str(p.get("name", "")).startswith("cp_")}
    pids = {nm: sorted(set(int(x) for x in ps)) for nm, ps in (raw_pids if raw_pids is not None else _phone_pids()).items() if nm in mine and ps}
    allp = {p for ps in pids.values() for p in ps}
    th = _cf_threads(allp)
    tids = lambda nm: [x for p in pids.get(nm, []) for x in th.get(p, [])]
    acts = []
    if a.reset:                                                       # admin tắt trên web → trả máy đã dời về nhóm cũ
        n = 0
        for nm, o in old_ph.items():
            if o.get("pin") is None or o.get("home") is None or o.get("pin") == o.get("home"): continue
            if nm not in pids or sorted(o.get("pids") or []) != pids[nm]: continue
            if not a.dry:
                ok, den, bad = _cf_move(tids(nm), int(o["home"])); n += 1
                acts.append("%s: trả về nhóm CPU %d (%d luồng)" % (nm, int(o["home"]) + 1, ok))
        r_rst = {"ok": True, "reset": n, "t": int(t), "cap": cap}
        if not a.dry: _cf_save({"t": t, "phones": {}, "res": r_rst})
        for x in acts: print("CPUFAIR_ACT " + x)
        return out(r_rst)
    g0 = _cpu_groups(); p0 = _cf_ptimes(allp); w0 = time.time()
    time.sleep(CF_SAMPLE_S)
    g1 = _cpu_groups(); p1 = _cf_ptimes(allp); dt = max(0.5, time.time() - w0)
    if not g0 or not g1: return out({"ok": False, "why": "khong doc duoc CPU tung nhom"})
    grp = []
    for g in sorted({x[0] for x in g1}):
        ks = [x for x in g1 if x[0] == g and x in g0]
        b = sum(g1[x][0] - g0[x][0] for x in ks); tt = sum(g1[x][1] - g0[x][1] for x in ks)
        grp.append({"n": len(ks), "pct": round(max(0.0, min(100.0, 100.0 * b / tt)), 1) if tt > 0 else 0.0})
    raw_g = [x["pct"] for x in grp]
    og = old.get("ema") if isinstance(old.get("ema"), dict) else {}
    if og.get("g") and len(og["g"]) == len(grp) and 0 <= t - float(og.get("t") or 0) < 180:     # TB với lần đo trước (≤ 3 phút, chưa dời máy nào)
        for x, p in zip(grp, og["g"]): x["pct"] = round((x["pct"] + float(p)) / 2, 1)              # → CPU vọt lên chốc lát không làm dời máy
    tg = _cf_tgroups([x for ts in th.values() for x in ts])
    vms, new = {}, {}
    for nm, ps in pids.items():
        cnt = {}
        for x in tids(nm):
            if x in tg: cnt[tg[x]] = cnt.get(tg[x], 0) + 1
        g = max(cnt, key=lambda k_: (cnt[k_], -k_)) if cnt else None       # nhóm có NHIỀU luồng của máy nhất
        use = sum(max(0, p1[p] - p0[p]) for p in ps if p in p0 and p in p1) / 1e7 / dt
        o = old_ph.get(nm) or {}; same = sorted(o.get("pids") or []) == ps
        u_ = (use + float(o["use"])) / 2 if same and o.get("use") is not None and t - float(old.get("t") or 0) < 180 else use
        vms[nm] = {"g": g, "use": round(u_, 2)}
        e = {"pids": ps, "home": o.get("home") if same and o.get("home") is not None else g, "use": round(use, 2)}
        if same:
            for kk in ("pin", "t", "deny"):
                if o.get(kk) is not None: e[kk] = o[kk]
        new[nm] = e
    rep = 0
    for nm, e in new.items():                                         # máy đã ghim: dời nốt luồng mới sinh ở nhóm cũ
        pin = e.get("pin")
        if pin is None or float(e.get("deny") or 0) > t: continue
        stray = [x for x in tids(nm) if tg.get(x) is not None and tg[x] != pin]
        if stray and not a.dry: rep += _cf_move(stray, int(pin))[0]
        vms[nm]["g"] = int(pin)
    moves, info = cpufair_plan(grp, vms, new, t)
    moved = []
    for nm, f, to, u in moves:
        if a.dry: moved.append({"n": nm, "f": f, "to": to, "u": u, "dry": 1}); continue
        ok, den, bad = _cf_move(tids(nm), to)
        if ok and ok >= den:
            new[nm].update(pin=to, t=t); vms[nm]["g"] = to; moved.append({"n": nm, "f": f, "to": to, "u": u})
            if new[nm].get("home") == to: new[nm].pop("pin", None)    # về đúng nhóm gốc → khỏi ghim
            acts.append("%s: dời sang nhóm CPU %d (máy dùng %.1f luồng, %d luồng đã dời) — nhóm %d: %.0f%% · nhóm %d: %.0f%%"
                        % (nm, to + 1, u, ok, f + 1, grp[f]["pct"], to + 1, grp[to]["pct"]))
        elif den:
            new[nm]["deny"] = t + CF_DENY_S
            acts.append("%s: KHÔNG dời được — giả lập chặn đổi luồng (%d luồng bị từ chối), %d giờ sau thử lại" % (nm, den, CF_DENY_S // 3600))
        else:
            new[nm]["t"] = t
            acts.append("%s: dời lỗi (%d luồng lỗi) — thử lại sau %d phút" % (nm, bad, CF_COOL_S // 60))
    cnt_g = [0] * len(grp); use_g = [0.0] * len(grp)
    for v in vms.values():
        if v["g"] is not None and 0 <= v["g"] < len(grp): cnt_g[v["g"]] += 1; use_g[v["g"]] += v["use"]
    res = {"ok": True, "t": int(t), "grp": grp, "vm": cnt_g, "use": [round(x, 1) for x in use_g], "n": len(vms),
           "unk": sum(1 for v in vms.values() if v["g"] is None), "diff": info.get("diff"), "need": info.get("need"), "why": info.get("why", ""),
           "moved": moved, "pinned": sum(1 for e in new.values() if e.get("pin") is not None and e.get("pin") != e.get("home")),
           "deny": sum(1 for e in new.values() if float(e.get("deny") or 0) > t), "rep": rep,
           "cfg": [CF_MIN, CF_DIFF, CF_MAX, int(CF_COOL_S)] + _cc_cfg(cap), "cap": cap}
    if not a.dry: _cf_save({"t": t, "phones": new, "res": res, "ema": {} if moved else {"t": t, "g": raw_g}})   # vừa dời → lần sau đo mới hẳn
    for x in acts: print("CPUFAIR_ACT " + x)
    out(res)


def cmd_idle(a):
    """Gọi định kỳ (cloudphoned ~2 phút/lần). 18/11a: máy chỉ NGỦ khi IDLE_STOP_H giờ (18) liền không ai mở máy + không thấy máy có việc,
       và IDLE_STOP_MIN phút (30) gần nhất lượt đo nào cũng thấy máy đứng yên. --dry: chỉ in, không tắt máy nào, không ghi mốc.
       10/12c (chủ 10/12 08:44 "tắt ngủ đông, máy không được ngủ"): --khong-ngu = vẫn đo + ghi mốc "use" (lần cuối máy được dùng) nhưng
       KHÔNG cho máy nào ngủ. Máy đã ngủ từ trước KHÔNG đánh thức (chủ 09:35 "máy nào đã mốc không dùng xoá luôn, không cần đánh thức"):
       để nguyên, khách mở là bật, không ai mở đủ hạn thì cloudphoned xoá như cũ."""
    nosleep = bool(getattr(a, "khong_ngu", False))
    mins = IDLE_MIN if a.min is None else a.min
    hrs = IDLE_H if getattr(a, "gio", None) is None else a.gio
    if mins <= 0 or hrs <= 0: print("IDLE_OFF tính năng đang tắt (IDLE_STOP_MIN=0 hoặc IDLE_STOP_H=0)"); return
    need = hrs * 3600.0
    fresh, seen = _viewers()
    if not fresh and not a.dry:
        print("IDLE_SKIP phát hình (bluestream) bản biết đánh thức máy chưa chạy → không cho máy nào ngủ"); return
    st = load(); v = vms_sure(); t = time.time()
    try: gap = max(0.0, t - os.path.getmtime(IDLE_F))
    except OSError: gap = 0.0
    hole_s = globals().get("IDLE_HOLE_S", 1800.0)
    shift = gap if gap > hole_s else 0.0
    old = _idle_load(keep_use=True); new = {}
    if not v:                                              # giả lập đang bận / lỗi → KHÔNG coi là "mọi máy đã tắt" (sẽ xoá hết mốc 18 giờ)
        print(f"IDLE_SKIP không đọc được danh sách máy của {EMU_NAME} (đang bận) → lượt này không đo, giữ nguyên mốc"); return
    if old is None:
        print("IDLE_SKIP không đọc được redroid/idle.json (file đang bận) → lượt này không đo, giữ nguyên mốc"); return
    cands = [p for p in st["phones"] if p["name"] not in IDLE_SKIP and not p.get("hold") and p.get("kind") != "gpu"
             and parse_dt(p["expires"]) > now() and is_running(p["name"], p, v)]
    def probe(p):
        try: return _idle_kind(p, seen, t)
        except Exception as e: return "soft", f"lỗi đo: {e!r}", 0.0, None
    def mark(e, *ks):
        """Mốc đã ghi (không ở tương lai) — chưa có / hỏng → bây giờ."""
        for k in ks:
            try:
                x = float(e.get(k) or 0)
                if 0 < x <= t: return x
            except (TypeError, ValueError): pass
        return t
    def adj_use(u, port):
        u = min(t, u + shift)
        if port is not None:
            try: sv = float(seen.get(str(port)) or 0)
            except (TypeError, ValueError): sv = 0.0
            if 0 < sv <= t + 60: u = max(u, min(sv, t))
        return u
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as ex: res = list(ex.map(probe, cands))
    n_idle = n_slept = 0; talk = a.dry or a.verbose
    if talk and shift > 0:
        print(f"  bỏ qua {shift / 3600:.1f} giờ không đo được")
    for p, (kind, why, ago, up) in zip(cands, res):
        nm = p["name"]; e = old.get(nm); e = e if isinstance(e, dict) else {}
        if kind == "busy":                                 # CHẮC CHẮN máy đang có việc → bỏ mốc: 18 giờ sẽ tính từ LƯỢT ĐO ĐẦU TIÊN thấy máy
            new[nm] = {"busy": t, "use": t, "k": "busy"}   # hết việc (việc có thể còn chạy tới sát lượt đó — không tính từ lượt này)
            if talk: print(f"  {nm}: không rảnh — {why}")
            continue
        use = adj_use(mark(e, "use", "act", "since"), p.get("port"))    # 10/12c: lần cuối máy được dùng — KHÔNG lùi theo lúc Android bật (máy chủ khởi động lại
                                                           # tự bật máy ≠ khách dùng); bản cũ chưa có "use" → lấy mốc "không có việc" cũ
        act = mark(e, "act", "since")                      # bản trước 18/11a chỉ ghi "since" (máy đứng yên từ lúc đó) → lấy làm mốc
        if up is not None and up >= 0: act = max(act, min(t, t - up))      # máy vừa bật / khởi động lại → 18 giờ tính từ lúc Android chạy
        if kind != "idle":                                 # không chắc → lượt này không cho ngủ, đếm lại chuỗi "đứng yên liền"
            new[nm] = {"act": act, "use": use, "k": kind}
            if talk: print(f"  {nm}: không rảnh — {why}")
            continue
        n_idle += 1
        since = mark(e, "since"); new[nm] = {"act": act, "since": since, "use": use, "k": "idle"}
        if nosleep:                                        # 10/12c: tắt ngủ đông — chỉ ghi mốc
            if talk: print(f"  {nm}: đứng yên {_dur(t - since)} ({why}) · không ai dùng {_dur(t - use)} — KHÔNG cho ngủ (đã tắt ngủ đông)")
            continue
        rest = max(mins * 60 - (t - since), need - ago, need - (t - act))
        if rest > 0:
            if talk:
                print(f"  {nm}: đứng yên {_dur(t - since)} ({why}) · không ai mở máy {_dur(ago) if ago < 3 * 86400 else 'hơn 3 ngày'}"
                      f" · không thấy máy có việc {_dur(t - act)} — còn {_dur(rest + 59)} nữa mới cho ngủ")
            continue
        if a.dry: print(f"NGU_THU {nm}: sẽ cho ngủ ({why}, {hrs:g} giờ không ai mở máy, không có việc)"); continue
        if n_slept >= IDLE_BATCH: continue
        ok, how = _sleep_one(p, f"{hrs:g} giờ không ai mở máy, không có việc · {why}", view_s=max(120.0, need))
        print(("NGU " if ok else "NGU_LOI ") + f"{nm}: {how}", flush=True)
        if ok: n_slept += 1; new.pop(nm, None)
    pmap = {p["name"]: p for p in st["phones"]}
    for nm, e in old.items():                              # 10/12c: máy lượt này không đo (đang tắt / bật lại / tạm dừng) → giữ mốc "use"
        if nm in pmap and nm not in new and isinstance(e, dict) and e.get("use"):
            new[nm] = {"use": adj_use(mark(e, "use"), pmap[nm].get("port"))}
    if not a.dry:
        new["_ngu"] = 0 if nosleep else 1
        if not _idle_save(new):
            print("IDLE_SKIP không ghi được redroid/idle.json (file đang bận) → mốc của lượt này chưa lưu, lượt sau ghi lại")
    if nosleep:
        left = sum(1 for p in st["phones"] if _asleep(p))
        print(f"IDLE_OK {len(cands)} máy đang chạy · {n_idle} máy rảnh · NGỦ ĐÔNG TẮT (không cho máy nào ngủ thêm) · {left} máy ngủ từ trước để nguyên"
              f" (khách mở là bật · không ai mở đủ hạn thì tự xoá)")
        return
    print(f"IDLE_OK {len(cands)} máy đang chạy · {n_idle} máy rảnh · {n_slept} máy vừa cho ngủ · ngưỡng {hrs:g} giờ không ai mở máy + không có việc, "
          f"{mins:g} phút đứng yên liền, CPU < {IDLE_CPU:g}%")

def cmd_sleep(a):
    """Admin cho 1 máy ngủ NGAY (thử tính năng). Khách mở máy → tự bật lại."""
    st, p = _need(a.name)
    if p.get("hold"):
        print(f"'{a.name}' " + ("đang ngủ sẵn." if _asleep(p) else "đang tạm dừng (admin khoá / hết hạn) — không cho ngủ.")); return
    if not is_running(a.name, p): print(f"'{a.name}' đang tắt — không cần cho ngủ."); return
    if not _viewers()[0] and not a.force:
        print("LỖI: phát hình (bluestream) bản biết đánh thức máy chưa chạy — khách sẽ không tự bật lại được. Cập nhật bluestream trước."); sys.exit(3)
    ok, how = _sleep_one(p, "admin cho ngủ", check_view=False)
    print(f"💤 Đã cho '{a.name}' ngủ — khách mở máy là tự bật lại." if ok else f"❌ Chưa cho ngủ được: {how}"); sys.exit(0 if ok else 5)

BOOT_RESCUE_MAX = max(1, int(_cfn("BOOT_RESCUE_MAX", 3)))      # mỗi 10 phút cả máy chủ chỉ tự bật lại tối đa ngần này máy treo lúc bật
RESCUE_F = os.path.join(HOME, "redroid", "rescue.json")
def _adb_alive():
    """Chương trình adb của máy chủ còn trả lời (adb devices)? Không → mọi máy đều "không nối được" chứ không phải máy ảo treo."""
    try:
        r = adb("devices", timeout=15)
        return r.returncode in (0, None) and "List of devices" in (r.stdout or "")
    except Exception: return False
def _rescue_take():
    """Xin 1 lượt "bật lại máy treo lúc bật" — cả máy chủ tối đa BOOT_RESCUE_MAX lượt / 10 phút (nhiều máy cùng treo = lỗi chung, bật lại
       hàng loạt chỉ làm nặng thêm)."""
    try:
        with _Lock("rescue", wait=15):
            try: ts = [float(x) for x in json.load(open(RESCUE_F, encoding="utf-8"))]
            except Exception: ts = []
            now_ = time.time(); ts = [x for x in ts if 0 <= now_ - x < 600]
            if len(ts) >= BOOT_RESCUE_MAX: return False
            ts.append(now_)
            os.makedirs(os.path.dirname(RESCUE_F), exist_ok=True)
            with open(RESCUE_F, "w", encoding="utf-8") as f: json.dump(ts, f)
            return True
    except Exception: return False
def _boot_rescue(p):
    """17/11f: máy ảo vừa được CHÍNH LỆNH NÀY bật mà suốt BOOT_RESCUE_S giây adb không nối được lần nào = máy ảo treo lúc bật (không phải
       Android lên chậm) → tắt hẳn đúng máy đó rồi bật lại 1 lần (17/11 máy chủ 156: máy chủ vừa khởi động lại, 2 máy "Android chưa lên
       sau 5 phút", khách quay mãi). Máy chủ đang quá tải (CPU ≥ BOOT_CPU_PCT) → không làm, chờ tiếp. KHÔNG dùng cho máy đang chạy sẵn."""
    nm = p["name"]; i = IDX(p)
    if i is None or _op_busy(i): return False
    if _cpu_pct() >= BOOT_CPU:
        print(f"   ({nm}: Android chưa trả lời nhưng máy chủ đang bận (CPU cao) → chờ thêm, không bật lại)", flush=True); return False
    if not _adb_alive():
        print(f"   ({nm}: Android chưa trả lời nhưng chương trình adb của máy chủ không trả lời → lỗi chung, không bật lại máy)", flush=True); return False
    if not _rescue_take():
        print(f"   ({nm}: Android chưa trả lời — 10 phút qua đã bật lại {BOOT_RESCUE_MAX} máy treo rồi: nhiều máy cùng không lên là lỗi chung của máy chủ / giả lập "
              "→ KHÔNG bật lại hàng loạt, chờ tiếp; chạy lệnh A để kiểm)", flush=True); return False
    print(f"   ({nm}: bật đã {int(BOOT_RESCUE_S)} giây mà Android chưa trả lời lần nào → máy ảo treo lúc bật — tắt hẳn rồi bật lại 1 lần)", flush=True)
    try:
        with _cycle():
            _restart_mark(nm); adb("disconnect", serial(p), timeout=15)
            ok, how = force_stop(p); print(("   ✓ " if ok else "   ⚠ ") + how, flush=True)
            if not ok: return False
            time.sleep(3); r = start_phone(p)
            if r is None or _start_failed(r): time.sleep(10); r = start_phone(p)
        return not (r is None or _start_failed(r))
    except Exception as e:
        print("   (bật lại lỗi:", repr(e)[:120], ")", flush=True); return False
def _boot1_f(nm): return os.path.join(HOME, "redroid", f"boot1_{nm}.go")
def _boot1_go(nm):
    """Lệnh con của đợt bật báo "tôi đã tới lượt" (máy đang chạy sẵn / đã gửi lệnh bật) → bootall mới gọi lệnh con kế (giữ ĐÚNG thứ tự)."""
    try:
        if _NAME_OK.fullmatch(str(nm)): open(_boot1_f(nm), "w").close()
    except OSError: pass
def _wake_one(p, boot=False):
    """Bật 1 máy đang ngủ → chờ Android lên → in WAKE_READY (bluestream cho khách vào ngay) → tối ưu / quyền / root / ẩn cửa sổ như bootall.
       boot=True (17/11f): lệnh con của đợt bật hàng loạt (bootall → boot1) — việc nền, dùng số suất của đợt bật."""
    nm = p["name"]; t0 = time.time()
    if p.get("hold") and not _asleep(p): return False, "WAKE_NO máy đang tạm dừng (admin khoá / hết hạn) — không bật"
    try: lk = _Lock("wake_" + nm, wait=1); lk.__enter__()
    except RuntimeError:
        if not boot: _prio_ask(nm)                                   # 17/11f: khách mở đúng máy đang xếp hàng trong đợt bật → cho lên trước
        return False, "WAKE_BUSY lệnh khác đang bật máy này"
    try:
        launched = False
        if is_running(nm, p):                                      # còn chạy (tắt chưa xong / dấu ngủ sót) → chỉ bỏ dấu ngủ
            print(f"WAKE_RUNNING {nm}", flush=True)                # 16/11: phát hình biết máy ĐANG CHẠY mà Android chưa trả lời (không bật gì thêm)
            if boot: _boot1_go(nm)
            set_hold(nm, False)
        else:
            def busy():                                              # 16/11b: lệnh khác vừa tắt máy này và đang làm dở?
                i_ = IDX(p)
                return i_ is not None and _op_busy(i_)
            BUSY = "WAKE_BUSY lệnh khác đang làm việc với máy này (khởi động lại / đổi cấu hình…) — xong sẽ tự bật"
            if busy(): return False, BUSY                            # → KHÔNG bật chen ngang
            r = start_phone(p, guard=busy, par=_bootall_par() if boot else None)   # kiểm lại lần nữa SAU khi chờ tới lượt bật (có thể chờ vài phút)
            if boot: _boot1_go(nm)
            if r is None: return False, BUSY
            if _start_failed(r):                                     # máy kẹt nửa chừng (tiến trình cũ chưa tắt hẳn…) → tắt hẳn rồi bật lại 1 lần
                print(f"   ({nm}: bật lần 1 chưa được — tắt hẳn rồi bật lại)", flush=True)
                try: force_stop(p)
                except Exception as e: print("   (tắt hẳn lỗi:", repr(e)[:120], ")", flush=True)
                time.sleep(5)
                r = start_phone(p)
            if _start_failed(r): return False, f"WAKE_FAIL {EMU_NAME} không bật được: " + ((r.stdout or "") + (r.stderr or "")).strip()[-160:]
            launched = True
        why = "lúc bật lại máy (đợt bật hàng loạt)" if boot else "lúc khách mở máy"
        # 10/12z: máy ảo "ĐANG CHẠY" sẵn (MuMu kẹt "đang khởi động" / máy ảo treo) mà suốt BOOT_RESCUE_S giây adb không nối được lần nào
        #   → cũng tắt hẳn + bật lại 1 lần. Trước chỉ cứu máy CHÍNH lệnh này bật → máy treo sẵn: chờ 5 phút → WAKE_FAIL → khách thử lại
        #   → lại chờ 5 phút… mãi không lên (10/12: win91 0/11 lần, win55 75 lần lỗi). WAKE_RESCUE_RUN=0 → như cũ.
        info = {}; first = int(BOOT_RESCUE_S) if (launched or WAKE_RESCUE_RUN) and 0 < BOOT_RESCUE_S < BOOT_WAIT else BOOT_WAIT
        ok = _wait_android(nm, p["port"], p, wait=first, step=2, why=why, info=info)   # 16/11k2: khách mở máy đang sập vì sổ khoá hỏng → sửa rồi mới cho vào
        if not ok and first < BOOT_WAIT:                           # 17/11f: chưa lên sau BOOT_RESCUE_S giây
            if not launched: print(f"WAKE_STUCK {nm}: máy ảo báo đang chạy mà {first} giây adb chưa nối được lần nào", flush=True)
            if not info.get("adb") and _boot_rescue(p): ok = _wait_android(nm, p["port"], p, step=2, why=why)
            else: ok = _wait_android(nm, p["port"], p, wait=BOOT_WAIT - first, step=2, why=why)
        _boot_done(nm)
        if not ok: return False, f"WAKE_FAIL Android chưa lên sau {BOOT_WAIT // 60} phút"
        try: _proxy_keep(p)                                         # 22/11: proxy riêng bật TRƯỚC khi khách vào (app khách không lộ IP máy chủ)
        except Exception as e: print("   (proxy sau khi bật:", repr(e)[:120], ")", flush=True)
        print(f"WAKE_READY {nm} {int(time.time() - t0)}", flush=True)
        for fn in (lambda: _root_keep(p), lambda: grant_perms(nm, heal=False), lambda: tune(nm, p["port"]), lambda: hide_window(nm)):
            try: fn()
            except Exception as e: print("   (sau khi bật:", repr(e)[:120], ")", flush=True)
        if not boot and launched: _ao_later(rec(nm) or p)           # 01/01r8 · #158: khách mở máy đang ngủ → tắt thật ADB ngay
        return True, f"WAKE_OK {nm} sẵn sàng sau {int(time.time() - t0)} giây"
    finally: lk.__exit__()
def cmd_boot1(a):
    """boot1 TÊN (bootall gọi, 17/11f): bật 1 máy khách đang TẮT, chờ Android lên, tự cứu máy treo lúc bật. Mã thoát: 0 xong · 7 lệnh
       khác đang bật máy này · 5 lỗi."""
    st, p = _need(a.name)
    ok, msg = _wake_one(p, boot=True); print(msg, flush=True)
    sys.exit(0 if ok else 7 if msg.startswith("WAKE_BUSY") else 4 if msg.startswith("WAKE_NO") else 5)
def cmd_wake(a):
    """wake TÊN | --all: bật lại máy đang NGỦ (bluestream gọi khi khách mở máy)."""
    if not a.all:
        st, p = _need(a.name); ok, msg = _wake_one(p); print(msg, flush=True); sys.exit(0 if ok else 5)
    bad = 0
    for p in [x for x in load()["phones"] if _asleep(x)]:
        ok, msg = _wake_one(p); print(msg, flush=True); bad += 0 if ok else 1
    print("WAKEALL xong" + (f" ({bad} máy lỗi)" if bad else "")); sys.exit(6 if bad else 0)

def _ours(nm):
    """Máy do CloudBlue tạo? MuMu hay cài chung máy có sẵn máy riêng của chủ máy → chỉ đụng máy cp_… / spare_….
       LDPlayer / MEmu: máy chủ riêng → như cũ (mọi máy)."""
    return EMU != "mumu" or str(nm).startswith(("cp_", "spare_"))
def _cleanup(v=None, quiet=False, all_=False):
    """Xoá máy trong MEmu KHÔNG thuộc danh sách BlueRoblox (giả lập cũ / thừa / tạo dở). Giữ máy mẫu (MEMU_TEMPLATE)."""
    if quiet and _creating_now(): return                 # đang tạo máy khách → để lần sau
    v = v if v is not None else vms()
    if quiet and v:
        try: _adopt(v, quiet=True)                       # 14/11: máy khách lạc khỏi danh sách → nhận lại, KHÔNG xoá
        except Exception as e: print("   (nhận lại máy lạc lỗi:", repr(e)[:120], ")", flush=True)
    mine = {p["name"] for p in load()["phones"]}; tpl = CONF.get("MEMU_TEMPLATE", "")
    web = None
    if quiet:                                            # tự động: hỏi web trước khi xoá — web còn ghi máy này (bất kỳ trạng thái nào trừ huỷ / lỗi) → giữ
        cand = [x["name"] for x in v.values() if str(x["name"]).startswith("cp_") and x["name"] not in mine]
        web = _web_rows(cand) if cand else {}
        if web is None: return                           # không đọc được web → không xoá gì
    gone = 0
    for i in sorted(v, reverse=True):          # xoá từ số lớn xuống → số máy còn lại ít bị đổi
        nm = v[i]["name"]
        if nm == tpl or (nm in mine and not all_) or (nm.startswith("spare_") and not all_): continue
        if nm.startswith("tpl_") or nm in {tpl_name(x) for x in ANDROIDS}: continue      # máy MẪU từng bản Android — không bao giờ xoá
        if EMU in ("ld", "mumu") and i == 0: continue        # LDPlayer / MuMu: giữ máy gốc số 0 (giả lập cần)
        if not _ours(nm): continue                            # máy riêng của chủ máy (MuMu dùng chung máy) — không bao giờ đụng
        if quiet and not nm.startswith("cp_"): continue     # tự động: chỉ dọn máy do BlueRoblox tạo (cp_…)
        if quiet and (_creating_now() or nm in {p["name"] for p in load()["phones"]}): continue   # kiểm lại ngay trước khi xoá
        if quiet and web is not None and nm in web and web[nm].get("status") not in ("cancelled", "error"):
            print(f"GIU_LAI {nm}: không có trong danh sách nhưng web còn ghi '{web[nm].get('status')}' (máy chủ {web[nm].get('node') or '?'}) — không xoá", flush=True)
            continue
        print(f"XOA_THUA {nm} (MEmu #{i})", flush=True)
        def _at(n):                                          # số máy HIỆN TẠI của máy tên n (MEmu đổi số khi xoá máy khác) — KHÔNG BAO GIỜ đụng máy khác tên
            return next(((k, x) for k, x in vms().items() if x["name"] == n), (None, None))
        for _t in range(3):                                  # tắt HẲN rồi mới xoá (MEmu không xoá máy đang chạy) → kiểm tra đã mất thật
            k, x = _at(nm)
            if k is None: gone += 1; _vmdata_rm_if_gone(nm); break
            if x["running"]:
                memuc("stop", "-i", k, timeout=120)
                for _w in range(20):
                    k, x = _at(nm)
                    if k is None or not x["running"]: break
                    time.sleep(3)
            k, x = _at(nm)
            if k is None: gone += 1; _vmdata_rm_if_gone(nm); break
            r = memuc("remove", "-i", k, timeout=180)
            if _at(nm)[0] is None: gone += 1; _vmdata_rm_if_gone(nm); break
            print(f"   (chưa xoá được, thử lại: {((r.stdout or '') + (r.stderr or '')).strip()[-120:]})", flush=True); time.sleep(5)
        else: print(f"   ✗ KHÔNG xoá được {nm} — tắt bằng tay trong MEmu Multi-Instance rồi chạy lại", flush=True)
    if all_:
        st = load()
        for x in list(st["phones"]): drop_phone(st, x["name"])
        save(st)
    if not quiet or gone: print(f"Đã xoá {gone} giả lập.")
def cmd_cleanup(a):
    if a.all and not a.yes: print("Thêm --yes để xác nhận XOÁ TẤT CẢ (kể cả máy khách)."); sys.exit(1)
    _cleanup(all_=a.all)

# ---------- MÁY DỰNG SẴN: tạo + khởi động + ảnh nền + cài app TRƯỚC → khách mua là có máy sau ~1 phút ----------
POOL_F = os.path.join(HOME, "redroid", "pool.json")
POOL_SIZE = int(CONF.get("POOL_SIZE", "1") or 0)          # giữ sẵn 1 máy dựng trước (đổi: POOL_SIZE=N trong cloudphone.conf, 0 = tắt)
def _pl():
    try: return json.load(open(POOL_F, encoding="utf-8"))
    except Exception: return {"ready": []}
def _ps(d):
    os.makedirs(os.path.dirname(POOL_F), exist_ok=True); json.dump(d, open(POOL_F, "w", encoding="utf-8"))
def take_spare(new_name):
    """Lấy 1 máy dựng sẵn (đang tắt) → đổi tên thành máy khách. Trả về số máy MEmu, hoặc None nếu không có."""
    if POOL_SIZE <= 0: return None
    try:
        with _Lock("poolstate", wait=20):
            d = _pl(); v = vms()
            while d["ready"]:
                nm = d["ready"].pop(0); d["building"] = [x for x in d.get("building", []) if x != nm]
                i = next((k for k, x in v.items() if x["name"] == nm and not x["running"]), None)
                if i is None: continue
                for _ in range(3):                                           # đổi tên PHẢI thành công (tìm máy theo tên)
                    memuc("rename", "-i", i, new_name, timeout=60)
                    if any(x["name"] == new_name for x in vms().values()): break
                    time.sleep(2)
                else:
                    print("   (không đổi tên được máy dựng sẵn — tạo máy mới)", flush=True); continue
                _vmdata_rm(nm)                                               # thư mục riêng của máy dựng sẵn (máy khách dùng thư mục mới theo tên mới)
                for fn in os.listdir(os.path.join(HOME, "redroid")):          # app đã cài sẵn → khỏi cài lại
                    if fn.startswith(f"pre_{nm}_"):
                        try: os.replace(os.path.join(HOME, "redroid", fn), os.path.join(HOME, "redroid", fn.replace(f"pre_{nm}_", f"pre_{new_name}_", 1)))
                        except OSError: pass
                _ps(d); return i
            _ps(d)
    except Exception as e: print("   (không lấy được máy dựng sẵn:", e, ")")
    return None
def _creating_now():
    """Có đơn máy khách đang được tạo không (để máy dựng sẵn KHÔNG giành lượt MEmu của khách)."""
    d = os.path.join(HOME, "redroid"); busy = False
    for fn in os.listdir(d) if os.path.isdir(d) else []:
        if fn.startswith("creating_") and fn.endswith(".flag"):
            pid = fn[9:-5]
            if pid.isdigit() and _pid_alive(pid): busy = True
            else:
                try: os.remove(os.path.join(d, fn))
                except OSError: pass
    return busy
def cmd_pool(a):
    """Giữ sẵn POOL_SIZE máy dựng sẵn (đang tắt, không tốn RAM — chỉ ~1GB ổ cứng mỗi máy)."""
    if POOL_SIZE <= 0 or _creating_now(): return
    try: lk = _Lock("pool", wait=1); lk.__enter__()
    except Exception: return                       # đang dựng máy khác
    try:
        d = _pl(); v = vms(); d.setdefault("building", [])
        names = {x["name"] for x in v.values()}
        mine = {p["name"] for p in load()["phones"]}
        d["ready"] = [n for n in d["ready"] if n in names]
        # CHỈ xoá máy mà CHÍNH bộ dựng sẵn đang dựng dở (ghi trong "building") — KHÔNG BAO GIỜ đụng máy đã giao cho khách
        for i, x in sorted(v.items(), reverse=True):
            if x["name"] in d["building"] and x["name"] not in d["ready"] and x["name"] not in mine:
                print(f"XOA_DO {x['name']}", flush=True)
                if x["running"]: memuc("stop", "-i", i, timeout=120); time.sleep(3)
                memuc("remove", "-i", i, timeout=180)
        d["building"] = []
        _ps(d)
        if len(d["ready"]) >= POOL_SIZE: return
        import shutil
        if shutil.disk_usage(HOME).free / 2**30 < 20: print("Ổ cứng < 20GB trống — không dựng máy sẵn."); return
        nm = f"spare_{int(time.time())}"
        if _creating_now(): return
        # có máy (khách) vừa bật < 3 phút → để nó khởi động xong đã (2 máy cùng khởi động → MEmu hay báo "memory is low")
        recent = [p for p in load()["phones"] if time.time() - os.path.getmtime(STATE) < 180]
        if recent: return
        print(f"DUNG_SAN {nm}: tạo + khởi động + cài sẵn…", flush=True)
        with _Lock("memu", wait=5):                     # không chờ: đang có việc MEmu khác (máy khách) → để lần sau
            v0 = vms()
            if not v0 and EMU == "ld" and memuc("ensurebase", timeout=240).returncode == 0: v0 = vms()     # 17/11a: LDPlayer chưa có máy nào → tạo máy gốc
            if not v0: print("LỖI dựng máy sẵn: không đọc được danh sách máy — để lần sau"); return    # danh sách rỗng → mọi máy sẽ bị coi là "mới" → không làm
            before = set(v0)
            d = _pl(); d.setdefault("building", []).append(nm); _ps(d)      # ghi trước: chương trình bị ngắt giữa chừng → lần sau tự xoá máy dở
            r, idx = create_vm(DEF_ANDROID, nm)          # bản Android mặc định của máy chủ
            v2 = vms(); new = sorted(set(v2) - before)
            def _drop(ix):                               # máy dở không đặt được tên → XOÁ NGAY (không để thành "MEmuNN" mồ côi ăn CPU)
                print(f"XOA_DO MEmu #{ix} (không đặt tên được)", flush=True)
                if (vms().get(ix) or {}).get("running"): memuc("stop", "-i", ix, timeout=120); time.sleep(3)
                memuc("remove", "-i", ix, timeout=180)
            if idx is None:
                for ix in reversed(new if (EMU != "mumu" or len(new) == 1) else []):     # MuMu: chủ máy có thể vừa tạo máy riêng → chỉ xoá khi chắc đúng 1 máy dở
                    if re.match(r"^(MEmu(_?\d+)?|new_\d+|MuMu.*)$", v2[ix]["name"]) and ix != 0: _drop(ix)
                print("LỖI dựng máy sẵn:", ((r.stdout or "") + (r.stderr or "")).strip()[-200:]); return
            for _t in range(4):
                memuc("rename", "-i", idx, nm, timeout=60)
                if (vms().get(idx) or {}).get("name") == nm: break
                time.sleep(3)
            else:
                _drop(idx); return
        # chỉnh cài đặt NGOÀI khoá "memu" → đơn máy khách chen vào được bất cứ lúc nào; có đơn khách → dừng, lần sau làm tiếp
        if _creating_now(): print(f"LỖI {nm}: nhường đơn máy khách — dựng lại sau"); return
        configure(idx, 2, 2, "720x1280", auto_dpi("720x1280")); memuc("setconfigex", "-i", idx, "fps", 30, timeout=60); apply_template(idx)
        if _creating_now(): print(f"LỖI {nm}: nhường đơn máy khách — dựng lại sau"); return
        port = port_of(idx)
        _boot_take("spare:" + nm, False)
        if _start_failed(memu_start(idx)): _boot_done("spare:" + nm); print(f"LỖI {nm}: không bật được"); return
        ok = False; t0 = time.time()
        while time.time() - t0 < BOOT_WAIT:
            adb_connect(port)
            if booted(port): ok = True; break
            time.sleep(3)
        if ok:
            try: set_wallpaper(nm, port)
            except Exception: pass
            tune(nm, port); preinstall(nm, port)
        adb("disconnect", f"127.0.0.1:{port}", timeout=15)
        i2 = next((k for k, x in vms().items() if x["name"] == nm), None)
        memuc("stop", "-i", idx if i2 is None else i2, timeout=120)     # LUÔN tắt máy dựng sẵn (không để chạy ngầm ăn CPU)
        if ok:
            d = _pl(); d["ready"].append(nm); d["building"] = [x for x in d.get("building", []) if x != nm]; _ps(d)
            print(f"SAN_SANG {nm}: máy dựng sẵn đã xong ({len(d['ready'])}/{POOL_SIZE})")
        else: print(f"LỖI {nm}: Android không lên — sẽ dựng lại lần sau")
    finally: lk.__exit__()

def _roles(v):
    """Vai trò từng máy trong giả lập → {số: tên vai trò}; None = máy THỪA (VD bản nhân bản hỏng, máy dựng sẵn mồ côi, cp_… không có trong danh sách)."""
    mine = {p["name"] for p in load()["phones"]}; d = _pl(); spares = set(d.get("ready", [])) | set(d.get("building", []))
    tnames = {tpl_name(x) for x in ANDROIDS} | ({CONF.get("MEMU_TEMPLATE", "")} - {""})
    first = {}
    for i, x in sorted(v.items()):
        nm = x["name"]
        if (nm in tnames or nm.startswith("tpl_")) and nm not in first: first[nm] = i      # trùng tên máy mẫu → máy số nhỏ nhất là máy mẫu thật
    out = {}
    for i, x in sorted(v.items()):
        nm = x["name"]
        if nm in mine: out[i] = "máy khách"
        elif first.get(nm) == i: out[i] = "máy mẫu"
        elif nm in spares: out[i] = "máy dựng sẵn"
        elif i == 0: out[i] = "máy gốc"
        elif not _ours(nm): out[i] = "máy riêng (không đụng)"
        else: out[i] = None
    return out
def cmd_strays(a):
    """strays          : liệt kê mọi máy trong giả lập + vai trò; máy THỪA = không phải máy khách / máy mẫu / máy dựng sẵn / máy gốc #0
       strays --remove : xoá các máy THỪA (tắt rồi xoá từng máy, số lớn trước, đọc lại danh sách sau mỗi lần xoá)"""
    lk = _Lock("memu", wait=180)
    try: lk.__enter__()
    except RuntimeError: print(f"{EMU_NAME} đang bận tạo máy — chạy lại sau ít phút."); sys.exit(1)
    try:
        gone, fail = 0, {}
        for rnd in range(40):
            if _creating_now(): print("Đang có đơn tạo máy khách — chạy lại sau ít phút."); sys.exit(1)
            v = vms_sure()
            if not v: print(f"LỖI: không đọc được danh sách máy của {EMU_NAME}."); sys.exit(4)
            ro = _roles(v); bad = [i for i in sorted(v) if ro[i] is None]
            if rnd == 0:
                print(f"{EMU_NAME}: {len(v)} máy · {len(bad)} máy THỪA")
                av_ = {k: _mumu_major(x) for k, x in _mumu_info().items()} if EMU == "mumu" else {}
                for i in sorted(v): print(f"  #{i} {v[i]['name']} — {ro[i] or 'THỪA'}{(' · Android ' + av_[i]) if av_.get(i) else ''}{' · đang chạy' if v[i]['running'] else ''}")
                if not bad: print("✓ Không có máy thừa."); return
                if not a.remove: print("→ Xoá các máy THỪA:  python phonectl.py strays --remove"); return
            if not bad: break
            i = bad[-1]; nm = v[i]["name"]
            if fail.get((i, nm), 0) >= 2: print(f"   ✗ KHÔNG xoá được #{i} {nm} — tắt bằng tay trong {EMU_NAME} rồi chạy lại"); break
            print(f"XOA_THUA #{i} {nm}", flush=True)
            if v[i]["running"]:
                memuc("stop", "-i", i, timeout=120)
                for _ in range(20):
                    x = vms().get(i)
                    if not x or x["name"] != nm or not x["running"]: break
                    time.sleep(3)
            x = vms().get(i)
            if not x or x["name"] != nm: continue                 # số máy đã đổi → đọc lại danh sách, không đụng máy khác
            memuc("remove", "-i", i, timeout=180)
            x = vms().get(i)
            if x and x["name"] == nm: fail[(i, nm)] = fail.get((i, nm), 0) + 1; time.sleep(3)
            else: gone += 1; _vmdata_rm_if_gone(nm)
        print(f"Đã xoá {gone} máy thừa.")
    finally: lk.__exit__()

# ---------- 27/11n · 🚚 CHUYỂN MÁY KHÁCH SANG MÁY CHỦ KHÁC (giữ nguyên dữ liệu) ----------
# cloudphoned của 2 máy chủ điều khiển (SQL v65, bảng cp_moves), mỗi bước là 1 lệnh ở đây:
#   máy chủ MỚI: create TÊN_MỚI … --nostart --movejob J → máy TRỐNG nhân bản từ máy mẫu, để TẮT (dấu move_in)
#   máy chủ CŨ:  moveout TÊN --job J --token T → dấu "đang chuyển" TRƯỚC (từ đây memuc start bị chặn: không gì bật lại được máy này) →
#                tắt êm → mở file cho máy chủ mới tải qua cpapi /cpapi/move/… (MuMu: data.vdi = toàn bộ /data của Android ·
#                LDPlayer: bản sao lưu chính thức `ldconsole backup`) + rec.json (cài đặt riêng của khách: root, proxy, bộ nhớ đã mua…)
#   máy chủ MỚI: moveset TÊN_MỚI --file … --rec … (MuMu: thay data.vdi · LDPlayer: `ldconsole restore`) → start + waitboot → web đổi máy chủ
#                (cp_move_commit) → movefin (bỏ dấu move_in) · lỗi → moveabort TÊN_MỚI --job J (chỉ xoá máy mang đúng dấu move_in của lượt đó)
#   máy chủ CŨ:  xong → movedrop TÊN (xoá bản cũ) · lỗi → moveback TÊN (bỏ dấu, máy trước đó đang chạy thì bật lại, đang tắt / ngủ thì để nguyên)
MOVE_DIR = os.path.join(HOME, "redroid", "move")
MOVE_KEEP = ("root_on", "root_apps", "ksu_apps", "proxy", "vpn", "proxy_khach", "disk_gb", "disk_new", "disk_buy", "disk_try", "created")   # cài đặt riêng của khách đi theo máy
_JOB_RX = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
def _mv_f(name): return os.path.join(MOVE_DIR, f"out_{name}.json")
def _mv_get(name):
    """Dấu "máy đang chuyển đi" của máy tên name → dict / None."""
    try:
        with open(_mv_f(name), encoding="utf-8") as f: d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError): return None
def _mv_put(name, d):
    os.makedirs(MOVE_DIR, exist_ok=True); tmp = _mv_f(name) + f".{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, _mv_f(name))
def _mv_clear(name, mk):
    """Bỏ dấu "đang chuyển" + xoá file tạm của lượt chuyển (CHỈ file nằm trong redroid\\move — không bao giờ đụng ổ dữ liệu của máy)."""
    root = os.path.normcase(os.path.abspath(MOVE_DIR))
    for x in ((mk or {}).get("files") or []):
        f = str(x.get("path") or "")
        if f and os.path.normcase(os.path.dirname(os.path.abspath(f))) == root:
            try: os.remove(f)
            except OSError: pass
    try: os.remove(_mv_f(name))
    except OSError: pass
def _mv_moving_idx(iv):
    """Tên máy đang CHUYỂN ĐI nằm ở ô số iv (có dấu moveout) — không có → None. memuc start gọi: máy này không được bật lại."""
    try: fs = [os.path.join(MOVE_DIR, x) for x in os.listdir(MOVE_DIR) if x.startswith("out_") and x.endswith(".json")]
    except OSError: return None
    for f in fs:
        try:
            with open(f, encoding="utf-8") as fh: d = json.load(fh)
            if str(d.get("idx")) == str(iv): return str(d.get("name") or "?")
        except (OSError, ValueError): continue
    return None
def _sha256f(path, bs=4 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(bs)
            if not b: return h.hexdigest()
            h.update(b)
def _mv_fail(tag, msg, code=7): print(f"{tag}_FAIL {msg}", flush=True); sys.exit(code)
_VDI_SIG, _VDI_V11, _VDI_UUID = 0xBEDA107F, 0x00010001, 0x188     # đầu file VDI (VirtualBox / MuMu): chữ ký @0x40 · bản @0x44 · kiểu @0x4C · mã ổ (uuidCreate) @0x188
def _vdi_hdr(path):
    """Đọc đầu ổ VDI → {"type", "uuid" (16 byte)} · không phải VDI 1.1 → None."""
    try:
        with open(path, "rb") as f:
            b = f.read(_VDI_UUID + 16)
    except OSError: return None
    if len(b) < _VDI_UUID + 16 or int.from_bytes(b[0x40:0x44], "little") != _VDI_SIG or int.from_bytes(b[0x44:0x48], "little") != _VDI_V11: return None
    return {"type": int.from_bytes(b[0x4C:0x50], "little"), "uuid": b[_VDI_UUID:_VDI_UUID + 16]}
def _vdi_set_uuid(path, u):
    """Ghi mã ổ (uuidCreate) vào đầu file VDI — chỉ 16 byte ở 0x188, phần còn lại giữ nguyên."""
    if len(u) != 16: raise ValueError("mã ổ phải 16 byte")
    with open(path, "r+b") as f:
        f.seek(_VDI_UUID); f.write(u); f.flush(); os.fsync(f.fileno())
def cmd_moveout(a):
    if EMU not in ("mumu", "ld"): _mv_fail("MOVEOUT", f"{EMU_NAME}: chưa chuyển được máy giả lập này sang máy chủ khác", 4)
    if not _JOB_RX.match(a.job or "") or not re.fullmatch(r"[0-9a-f]{32,128}", a.token or ""): _mv_fail("MOVEOUT", "mã việc / mã tải không hợp lệ", 2)
    st = load(); p = rec(a.name, st)
    if not p: _mv_fail("MOVEOUT", "không có máy tên này trên máy chủ", 3)
    v = vms_sure()
    if not v: _mv_fail("MOVEOUT", f"không đọc được danh sách máy của {EMU_NAME}", 4)
    i = IDX(p, v)
    if i is None: _mv_fail("MOVEOUT", f"{EMU_NAME} không còn máy tên này (máy ma)", 3)
    old = _mv_get(a.name)
    if old and old.get("job") != a.job: _mv_fail("MOVEOUT", "máy đang được 1 lượt chuyển khác giữ", 6)
    if old: was = {k: old.get(k) for k in ("was_on", "was_hold", "was_sleep")}          # lệnh lặp lại (cloudphoned khởi động lại giữa chừng) → giữ trạng thái gốc
    else: was = {"was_on": bool((v.get(i) or {}).get("running")), "was_hold": bool(p.get("hold")), "was_sleep": p.get("sleep") or 0}
    mk = dict(was, job=a.job, token=a.token, name=a.name, idx=i, t=int(time.time()), stage="stopping", files=[])
    _mv_put(a.name, mk)                                             # TRƯỚC khi tắt: từ giờ không lệnh nào bật lại được máy này
    try: adb("disconnect", serial(p), timeout=15)
    except Exception: pass
    if is_running(a.name, p):
        _guest_sync(i)                                              # Android ghi hết dữ liệu đang chờ xuống đĩa trước khi tắt
        ok, how = force_stop(p, graceful=True)
        if not ok: _mv_fail("MOVEOUT", f"không tắt được máy ({how})", 5)
    set_hold(a.name, True)
    files = []
    if EMU == "mumu":
        d = _vm_dir(i); f = os.path.join(d, "data.vdi") if d else ""
        if not f or not os.path.isfile(f): _mv_fail("MOVEOUT", "không thấy ổ dữ liệu (data.vdi) của máy", 4)
        files.append({"n": "data.vdi", "path": f})
    else:                                                           # LDPlayer: bản sao lưu chính thức (máy đang tắt)
        out = os.path.join(MOVE_DIR, f"{a.name}.ldbk")
        try: os.remove(out)
        except OSError: pass
        r = _ldrun(["backup", "--index", str(i), "--file", out], 3600)
        if not os.path.isfile(out) or os.path.getsize(out) < (1 << 20):
            _mv_fail("MOVEOUT", "LDPlayer sao lưu máy lỗi: " + ((r.stdout or "") + (r.stderr or "")).strip()[-160:], 4)
        files.append({"n": "vm.ldbk", "path": out})
    rf = os.path.join(MOVE_DIR, f"{a.name}.rec.json")
    with open(rf, "w", encoding="utf-8") as fo: json.dump({k: p[k] for k in MOVE_KEEP if k in p}, fo, ensure_ascii=False)
    files.append({"n": "rec.json", "path": rf})
    for x in files:
        x["size"] = os.path.getsize(x["path"]); x["sha256"] = _sha256f(x["path"])
    mk.update(stage="serving", files=files, emu=EMU, android=p.get("android"))
    _mv_put(a.name, mk)
    print("MOVEOUT " + json.dumps({"files": [{k: x[k] for k in ("n", "size", "sha256")} for x in files], "emu": EMU,
                                   "android": p.get("android"), "was_on": bool(was.get("was_on"))}, ensure_ascii=False), flush=True)
def cmd_moveback(a):
    """Chuyển KHÔNG thành công → bỏ dấu đang chuyển (máy bật lại được như thường) + đưa máy về trạng thái trước lúc chuyển."""
    mk = _mv_get(a.name)
    if mk and a.job and mk.get("job") != a.job: _mv_fail("MOVEBACK", "dấu đang chuyển là của lượt khác", 6)
    _mv_clear(a.name, mk)
    st = load(); p = rec(a.name, st)
    if not p: print("MOVEBACK ok — máy không còn trong danh sách", flush=True); return
    if mk and (not mk.get("was_on") or a.off):                      # trước lúc chuyển máy đang tắt (hết hạn) / ngủ, hoặc khách vừa huỷ (--off) → để tắt
        p["hold"] = bool(mk.get("was_hold"))
        if mk.get("was_sleep"): p["sleep"] = mk["was_sleep"]
        else: p.pop("sleep", None)
        save(st); print("MOVEBACK ok — máy trước đó đang tắt / ngủ, để nguyên", flush=True); return
    r = start_phone(p)
    if _start_failed(r): print("MOVEBACK_WARN đã bỏ dấu đang chuyển, chưa bật lại được máy (máy chủ tự bật lại sau): " + ((r.stdout or "") + (r.stderr or "")).strip()[-160:], flush=True); return
    _boot_short(a.name)
    print("MOVEBACK ok — đã bật lại máy", flush=True)
def cmd_movedrop(a):
    """Máy đã chạy ở máy chủ mới (web đã đổi máy chủ) → xoá bản cũ ở đây (máy ảo + dữ liệu) + bỏ dấu đang chuyển."""
    mk = _mv_get(a.name)
    if mk and a.job and mk.get("job") != a.job: _mv_fail("MOVEDROP", "dấu đang chuyển là của lượt khác", 6)
    try: cmd_delete(argparse.Namespace(name=a.name))
    except SystemExit as e:
        if e.code not in (None, 0, 1): _mv_fail("MOVEDROP", "chưa xoá được bản cũ — thử lại sau", 5)
    _mv_clear(a.name, mk)
    print("MOVEDROP ok", flush=True)
def cmd_moveset(a):
    """Máy chủ MỚI: đưa dữ liệu tải về vào máy trống (máy phải TẮT) + chép cài đặt riêng của khách từ máy cũ."""
    st = load(); p = rec(a.name, st)
    if not p: _mv_fail("MOVESET", "không có máy tên này", 3)
    if not p.get("move_in") or (a.job and str(p.get("move_in")) != a.job): _mv_fail("MOVESET", "máy này không phải máy đang nhận chuyển", 6)
    v = vms_sure(); i = IDX(p, v) if v else None
    if i is None: _mv_fail("MOVESET", f"{EMU_NAME} không còn máy tên này", 3)
    if is_running(a.name, p):
        ok, how = force_stop(p, graceful=True)
        if not ok: _mv_fail("MOVESET", f"máy nhận đang chạy, không tắt được ({how})", 5)
    if not os.path.isfile(a.file): _mv_fail("MOVESET", "không thấy file đã tải", 4)
    if EMU == "mumu":
        d = _vm_dir(i)
        if not d: _mv_fail("MOVESET", "không thấy thư mục máy ảo", 4)
        if os.path.normcase(os.path.dirname(os.path.abspath(a.file))) != os.path.normcase(os.path.abspath(d)):
            _mv_fail("MOVESET", "file tải phải nằm trong thư mục máy ảo", 4)
        dst = os.path.join(d, "data.vdi"); bak = dst + ".cbold"
        hn, ho = _vdi_hdr(a.file), (_vdi_hdr(dst) if os.path.exists(dst) else None)
        if hn and ho and hn["uuid"] != ho["uuid"]:
            # MuMu (nhân VirtualBox) ghi MÃ Ổ của máy nhận trong sổ máy ảo; ổ tải về mang mã ổ của máy cũ → lệch mã, máy ảo không bật.
            # → ghi mã ổ của máy nhận vào ổ mới (chỉ 16 byte đầu file; dữ liệu Android giữ nguyên — SHA-256 đã kiểm trước bước này).
            try: _vdi_set_uuid(a.file, ho["uuid"])
            except (OSError, ValueError) as e: _mv_fail("MOVESET", f"không ghi được mã ổ dữ liệu: {e}", 4)
            print("   ổ dữ liệu: dùng mã ổ của máy nhận (khớp sổ máy ảo MuMu)", flush=True)
        if hn and ho and hn["type"] != ho["type"]:
            print(f"   ⚠ ổ dữ liệu khác kiểu (máy cũ {hn['type']}, máy nhận {ho['type']}) — bản MuMu 2 máy chủ khác nhau?", flush=True)
        try:
            if os.path.exists(dst): os.replace(dst, bak)
            os.replace(a.file, dst)
        except OSError as e:
            if os.path.exists(bak) and not os.path.exists(dst): os.replace(bak, dst)
            _mv_fail("MOVESET", f"không thay được ổ dữ liệu: {e}", 4)
        try: os.remove(bak)
        except OSError: pass
    else:
        r = _ldrun(["restore", "--index", str(i), "--file", a.file], 3600)
        o = ((r.stdout or "") + (r.stderr or "")).strip()
        if r.returncode not in (0, None) or re.search(r"(?i)\b(fail|failed|error)\b", o): _mv_fail("MOVESET", "LDPlayer khôi phục lỗi: " + o[-160:], 4)
        try: os.remove(a.file)
        except OSError: pass
        v2 = vms_sure() or {}
        if (v2.get(i) or {}).get("name") not in (None, a.name):         # bản khôi phục mang tên máy cũ → đặt lại tên máy nhận
            memuc("rename", "-i", i, a.name, timeout=60)
        ld_cfg(i)                                                    # bật lại adb nội bộ + root (bản khôi phục có thể mang cài đặt cũ)
        res = p.get("res") or "720x1280"
        configure(i, float(p.get("ram") or 2), float(p.get("cpu") or 2), res, p.get("dpi") or auto_dpi(res))
    if a.rec:
        try:
            with open(a.rec, encoding="utf-8") as f: r0 = json.load(f)
        except (OSError, ValueError): r0 = {}
        st = load(); q = rec(a.name, st)
        if q and isinstance(r0, dict):
            for k in MOVE_KEEP:
                if k in r0: q[k] = r0[k]
            save(st)
        try: os.remove(a.rec)
        except OSError: pass
    print("MOVESET ok", flush=True)
def cmd_movefin(a):
    """Máy chủ MỚI: web đã đổi máy chủ → máy thành máy khách bình thường (bỏ dấu move_in), ghi hạn theo web."""
    st = load(); q = rec(a.name, st)
    if not q: _mv_fail("MOVEFIN", "không có máy tên này", 3)
    if q.get("move_in") and a.job and str(q.get("move_in")) != a.job: _mv_fail("MOVEFIN", "dấu nhận chuyển là của lượt khác", 6)
    q.pop("move_in", None)
    if a.until:
        try: q["expires"] = parse_dt(a.until).isoformat()
        except Exception: pass
    save(st); print("MOVEFIN ok", flush=True)
def cmd_moveabort(a):
    """Máy chủ MỚI: lượt chuyển lỗi / bị dừng → xoá máy nhận dở. CHỈ xoá máy mang đúng dấu move_in của lượt này (máy khách thật không bao giờ bị đụng)."""
    if not _JOB_RX.match(a.job or ""): _mv_fail("MOVEABORT", "mã việc không hợp lệ", 2)
    q = rec(a.name)
    if q and str(q.get("move_in") or "") != a.job: _mv_fail("MOVEABORT", "máy này không phải máy nhận của lượt chuyển này — KHÔNG xoá", 6)
    if not q:
        v = vms_sure()
        if v and any(x["name"] == a.name for x in v.values()) and not _kill_locked(a.name): _mv_fail("MOVEABORT", "chưa xoá được máy nhận dở", 5)
        print("MOVEABORT ok", flush=True); return
    try: cmd_delete(argparse.Namespace(name=a.name))
    except SystemExit as e:
        if e.code not in (None, 0, 1): _mv_fail("MOVEABORT", "chưa xoá được máy nhận dở — thử lại sau", 5)
    print("MOVEABORT ok", flush=True)
def cmd_movesize(a):
    """Cỡ ổ dữ liệu của 1 máy (byte) — web ước thời gian chuyển, máy chủ mới kiểm chỗ trống."""
    p = rec(a.name); n = 0
    i = IDX(p) if p else None
    if i is not None and EMU == "mumu":
        d = _vm_dir(i); f = os.path.join(d, "data.vdi") if d else ""
        n = os.path.getsize(f) if f and os.path.isfile(f) else 0
    elif i is not None and EMU == "ld":
        for root, _, fs in os.walk(os.path.join(LD, "vms", f"leidian{int(i)}")):
            n += sum(os.path.getsize(os.path.join(root, x)) for x in fs if x.lower().endswith((".vmdk", ".vdi")))
    print(f"MOVESIZE {n}", flush=True)
    if not p: sys.exit(3)
def cmd_noop(a): print("(bản Windows: không cần lệnh này)")
def cmd_perfset(a):
    """MuMu: bật "giữ app chạy nền", tắt "tự hạ FPS", bắt dùng card rời… (MUMU_PERF) cho máy mẫu + máy dựng sẵn + máy khách ĐANG TẮT
       (MuMu chỉ cho ghi khi máy tắt). Máy đang chạy tự ăn ở lần bật kế tiếp (lệnh start ghi trước khi bật). Máy riêng của chủ máy: không đụng."""
    if EMU != "mumu" or not MUMU_PERF: print("PERFSET bỏ qua (máy chủ không chạy MuMu)"); return
    info = _mumu_info()
    if not info: print("PERFSET lỗi: không đọc được danh sách máy MuMu"); sys.exit(4)
    ok = same = fail = 0; need = []
    for i, v in sorted(info.items()):
        nm = str(v.get("name", ""))
        if not (nm.startswith(("cp_", "spare_", "tpl_")) or nm in {tpl_name(x) for x in ANDROIDS}): continue
        cur = _mumu_json(_mumurun(["setting", "-v", i, "-a"], 60).stdout) or {}
        want = {k: val for k, val in MUMU_PERF.items() if k in cur and str(cur.get(k)).strip().lower() != val}
        if not want: same += 1; continue
        if _mumu_running(v):
            if nm.startswith("cp_"): need.append(nm)
            continue
        try:
            with _Lock("memu", wait=180):                  # không ghi chồng lúc đang nhân bản máy mẫu / dựng máy sẵn
                v2 = _mumu_info().get(i) or {}
                if str(v2.get("name", "")) != nm or _mumu_running(v2): continue
                _mumu_perf(i)
        except RuntimeError: fail += 1; print(f"  ✗ #{i} {nm}: MuMu đang bận — lần sau", flush=True); continue
        cur2 = _mumu_json(_mumurun(["setting", "-v", i, "-a"], 60).stdout) or {}
        bad = [k for k, val in want.items() if str(cur2.get(k)).strip().lower() != val]
        if bad: fail += 1; print(f"  ✗ #{i} {nm}: chưa ghi được {', '.join(bad)}", flush=True)
        else: ok += 1
    print(f"PERFSET sửa {ok} máy đang tắt · {same} máy đúng sẵn · {fail} máy lỗi · {len(need)} máy khách đang chạy sẽ tự ăn khi khởi động lại"
          + (f": {' '.join(need)}" if need else ""))
def cmd_render(a):
    """Đổi chế độ vẽ của 1 máy: opengl | directx (khởi động lại máy ~1 phút)."""
    st, p = _need(a.name); m = {"opengl": 0, "directx": 1}[a.mode]
    _pre_slot(p)                                              # 16/11e
    with _cycle():
        _restart_mark(p.get("name")); adb("disconnect", serial(p), timeout=15); memuc("stop", "-i", IDX(p), timeout=120); time.sleep(3)
        memuc("setconfigex", "-i", IDX(p), "graphics_render_mode", m, timeout=60)
        start_phone(p)
    ok = wait_boot(a.name, p["port"], apps=False)
    print(f"✅ '{a.name}' → vẽ bằng {a.mode.upper()}" + ("" if ok else " (đang kết nối lại)"))
def cmd_gfxget(a):
    """In chế độ vẽ hiện tại của máy: opengl | directx."""
    st, p = _need(a.name)
    o = (memuc("getconfigex", "-i", IDX(p), "graphics_render_mode", timeout=30).stdout or "")
    m = re.search(r"Value:\s*(\d)", o)
    print("GFX=" + ("opengl" if m and m.group(1) == "0" else "directx" if m else "unknown"))
# ---------------------------------------------------------------- 23/12c · #7: 🎲 ĐỔI THIẾT BỊ (chỉ máy ảo MuMu)
# Khách hỏi « cloud phone có đổi được thông tin máy (HWID) không ». MuMu có sẵn mục đổi thiết bị: hãng / tên máy / mã model / IMEI / số ĐT
# (lệnh setting, khoá phone_*) + Android ID / MAC Wi-Fi (lệnh simulation). Máy phải TẮT lúc ghi → đi đúng vòng tắt → ghi → bật của « đổi chế
# độ hình » (cmd_render). CHỈ THÊM 2 lệnh devget / devset — không đổi lệnh nào đang có, không đụng phần phát hình / gia hạn.
#   · Mã máy (ro.product.device / fingerprint) MuMu tự tra theo TÊN máy trong bảng của nó; ghi hãng + tên + mã model cùng lúc thì mã máy bị
#     tính theo giá trị CŨ (đo 23/12 trên MuMu 6.8.20) → ghi từng khoá rồi ghi lại 1 khoá thêm lần nữa.
#   · Thông tin GỐC của máy (lúc chưa đổi lần nào) cất trong phones.json (dev0, kèm lúc máy ảo được tạo) → « Về mặc định » ghi lại đúng số đó.
#     Máy ảo được tạo lại (đổi Android / chuyển máy chủ) → dev0 cũ tự hết hiệu lực.
#   · Ghi lỗi giữa chừng → ghi lại số cũ; kiểu gì cũng BẬT LẠI máy. Trước khi ghi kiểm lại ĐÚNG TÊN máy ở ô đó (không ghi nhầm máy khác).
#   · MuMu bản cũ thiếu khoá nào thì mục đó không có trong "fields"; không có lệnh simulation → không có Android ID / MAC (không coi là lỗi).
DEV_MODELS = (   # (id, hãng, tên máy, mã model, 1 = MuMu có cả mã máy thật — 32 mẫu đã đo từng dòng; 0 = mã máy giữ như máy mặc định)
    ("samsung-galaxy-s25-ultra", "Samsung", "Galaxy S25 Ultra", "SM-S9380", 1),
    ("samsung-galaxy-s24-ultra", "Samsung", "Galaxy S24 Ultra", "SM-S9280", 1),
    ("samsung-galaxy-s24-plus-snapdragon", "Samsung", "Galaxy S24+ Snapdragon", "SM-S9260", 1),
    ("samsung-galaxy-s24-plus-exynos", "Samsung", "Galaxy S24+ Exynos", "SM-S926B", 1),
    ("samsung-galaxy-s24-snapdragon", "Samsung", "Galaxy S24 Snapdragon", "SM-S9210", 1),
    ("samsung-galaxy-s23-ultra", "Samsung", "Galaxy S23 Ultra", "SM-S9180", 1), ("samsung-galaxy-s23-plus", "Samsung", "Galaxy S23+", "SM-S9160", 1),
    ("samsung-galaxy-s23", "Samsung", "Galaxy S23", "SM-S9110", 1), ("samsung-galaxy-s22-ultra", "Samsung", "Galaxy S22 Ultra", "SM-S9080", 1),
    ("samsung-galaxy-s22-ultra-5g-exynos", "Samsung", "Galaxy S22 Ultra 5G Exynos", "SM-S908B", 1),
    ("samsung-galaxy-s22-5g", "Samsung", "Galaxy S22 5G", "SM-S901U1", 1),
    ("samsung-galaxy-s21-ultra-5g", "Samsung", "Galaxy S21 Ultra 5G", "SM-G9980", 1),
    ("samsung-galaxy-z-fold6", "Samsung", "Galaxy Z Fold6", "SM-F956B", 1), ("samsung-galaxy-z-fold5", "Samsung", "Galaxy Z Fold5", "SM-F946B", 1),
    ("samsung-galaxy-z-fold4", "Samsung", "Galaxy Z Fold4", "SM-F936U", 1), ("samsung-galaxy-z-flip6", "Samsung", "Galaxy Z Flip6", "SM-F741N", 1),
    ("samsung-galaxy-z-flip5", "Samsung", "Galaxy Z Flip5", "SM-F731B", 1), ("samsung-galaxy-z-flip4", "Samsung", "Galaxy Z Flip4", "SM-F721N", 1),
    ("samsung-galaxy-a55", "Samsung", "Galaxy A55", "SM-A5560", 1), ("samsung-galaxy-a54", "Samsung", "Galaxy A54", "SM-A546E", 1),
    ("samsung-galaxy-a53-5g", "Samsung", "Galaxy A53 5G", "SM-A536E", 1), ("samsung-galaxy-a52s-5g", "Samsung", "Galaxy A52s 5G", "SM-A528B", 1),
    ("samsung-galaxy-a23", "Samsung", "Galaxy A23", "SM-A235F", 1), ("samsung-galaxy-a15-5g", "Samsung", "Galaxy A15 5G", "SM-A156E", 1),
    ("samsung-galaxy-tab-s6-lite", "Samsung", "Galaxy Tab S6 Lite", "SM-P615N", 1), ("asus-rog-phone-9", "Asus", "ROG Phone 9", "ASUSAI2501B", 1),
    ("asus-rog-phone-8-pro", "Asus", "ROG Phone 8 Pro", "ASUS_AI2401_D", 1), ("asus-rog-phone-8", "Asus", "ROG Phone 8", "ASUS_AI2401_C", 1),
    ("asus-rog-phone-7", "Asus", "ROG Phone 7", "ASUS_AI2205_A", 1), ("asus-rog-phone-6-5g", "Asus", "ROG Phone 6 5G", "ASUS_AI2201_A", 1),
    ("huawei-mate-x5", "Huawei", "Mate X5", "ALT-AL10", 1), ("tcl-alcatel-1", "Tcl", "Alcatel 1", "5033D", 1),
    ("google-pixel-6", "Google", "Pixel 6", "Pixel 6", 0), ("google-pixel-6a", "Google", "Pixel 6a", "Pixel 6a", 0),
    ("xiaomi-redmi-note-8-pro", "Xiaomi", "Redmi Note 8 Pro", "Redmi Note 8 Pro", 0),
    ("xiaomi-redmi-note-9-pro", "Xiaomi", "Redmi Note 9 Pro", "Redmi Note 9 Pro", 0), ("redmi-k70-pro", "Redmi", "K70 Pro", "23117RK66C", 0),
    ("redmi-k70", "Redmi", "K70", "23113RKC6C", 0), ("redmi-k50", "Redmi", "K50", "22021211RC", 0),
    ("redmi-note-11t-pro", "Redmi", "Note 11T Pro", "22041216C", 0), ("redmi-note-11-5g", "Redmi", "Note 11 5G", "21091116AC", 0),
    ("redmi-12r", "Redmi", "12R", "23076RA4BC", 0), ("oppo-f9-pro", "Oppo", "F9 Pro", "CPH1823", 0), ("oppo-a5s", "Oppo", "A5s", "CPH1909", 0),
    ("oppo-a12", "Oppo", "A12", "CPH2083", 0), ("oppo-a5-2020", "Oppo", "A5 2020", "CPH1931", 0), ("oppo-a15", "Oppo", "A15", "CPH2185", 0),
    ("vivo-v15-pro", "Vivo", "V15 Pro", "vivo 1818", 0), ("vivo-y11", "Vivo", "Y11", "vivo 1906", 0), ("vivo-y17", "Vivo", "Y17", "vivo 1902", 0),
    ("vivo-y20-2021", "Vivo", "Y20 2021", "V2043", 0), ("vivo-y3", "Vivo", "Y3", "V1901A", 0),
    ("realme-narzo-50i", "Realme", "Narzo 50i", "RMX3235", 0), ("realme-c21y", "Realme", "C21Y", "RMX3261", 0),
    ("oneplus-5", "OnePlus", "5", "ONEPLUS A5000", 0), ("oneplus-3t", "OnePlus", "3T", "ONEPLUS A3010", 0),
    ("sony-xperia-5-ii", "Sony", "Xperia 5 II", "XQ-AS72", 0), ("sony-xperia-xz3", "Sony", "Xperia XZ3", "H9436", 0),
    ("sony-xperia-xz1", "Sony", "Xperia XZ1", "G8342", 0), ("motorola-moto-g9-play", "Motorola", "Moto G9 Play", "moto g(9) play", 0),
    ("motorola-moto-e20", "Motorola", "Moto E20", "moto e20", 0), ("honor-magic6-pro", "Honor", "Magic6 Pro", "BVL-AN16", 0),
    ("honor-magic6", "Honor", "Magic6", "BVL-AN00", 0), ("honor-magic6-ultimate", "Honor", "Magic6 Ultimate", "BVL-AN20", 0),
    ("honor-magic5-pro", "Honor", "Magic5 Pro", "PGT-AN10", 0), ("honor-magic5", "Honor", "Magic5", "PGT-AN00", 0),
    ("honor-magic5-ultimate", "Honor", "Magic5 Ultimate", "PGT-AN20", 0), ("honor-magic4-pro", "Honor", "Magic4 Pro", "LGE-AN10", 0),
    ("honor-70-pro", "Honor", "70 Pro", "SDY-AN00", 0), ("honor-50", "Honor", "50", "NTH-AN00", 0), ("honor-v40", "Honor", "V40", "YOK-AN10", 0),
    ("honor-play-40-plus", "Honor", "Play 40 Plus", "RKY-AN00", 0),
)
DEV_KEYS = (("brand", "phone_brand"), ("model", "phone_model"), ("miit", "phone_miit"), ("imei", "phone_imei"), ("number", "phone_number"))
DEV_SIM = (("android_id", "android_id"), ("mac", "mac_address"))
DEV_RE = {"brand": r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,23}", "model": r"[A-Za-z0-9][A-Za-z0-9 ._+()/-]{0,39}", "miit": r"[A-Za-z0-9][A-Za-z0-9 ._()/-]{0,31}",
          "imei": r"[0-9]{15}", "number": r"(?:\+?[0-9]{6,15})?", "android_id": r"[0-9a-f]{16}", "mac": r"[0-9a-f]{2}(?::[0-9a-f]{2}){5}"}
DEV_BAD = {"brand": "Hãng chỉ gồm chữ không dấu, số, dấu cách và . _ - (1–24 ký tự, bắt đầu bằng chữ hoặc số).",
           "model": "Tên máy chỉ gồm chữ không dấu, số, dấu cách và . _ + ( ) / - (1–40 ký tự, bắt đầu bằng chữ hoặc số).",
           "miit": "Mã model chỉ gồm chữ không dấu, số, dấu cách và . _ ( ) / - (1–32 ký tự, bắt đầu bằng chữ hoặc số).",
           "imei": "IMEI phải đủ 15 chữ số và đúng số kiểm — bấm 🎲 để tạo số hợp lệ.",
           "number": "Số điện thoại để trống hoặc 6–15 chữ số (có thể có dấu + ở đầu).",
           "android_id": "Android ID phải đủ 16 ký tự 0–9, a–f — bấm 🎲 để tạo.",
           "mac": "MAC phải dạng aa:bb:cc:dd:ee:ff, byte đầu là số chẵn — bấm 🎲 để tạo."}
DEV_VI = {"brand": "hãng", "model": "tên máy", "miit": "mã model", "imei": "IMEI", "number": "số điện thoại", "android_id": "Android ID", "mac": "MAC"}
def dev_luhn(d14):
    """(hàm thuần) Số kiểm Luhn của 14 chữ số đầu IMEI → 1 ký tự."""
    s = 0
    for k, ch in enumerate(str(d14)):
        x = int(ch)
        if k % 2: x = x * 2 - (9 if x > 4 else 0)
        s += x
    return str((10 - s % 10) % 10)
def dev_valid(k, v):
    """(hàm thuần) Giá trị v hợp lệ cho mục k? Chữ đi thẳng vào dòng lệnh MuMu → chỉ nhận đúng bộ ký tự cho phép, không bắt đầu bằng dấu."""
    v = str(v)
    if k not in DEV_RE or not re.fullmatch(DEV_RE[k], v): return False
    if k == "imei": return dev_luhn(v[:14]) == v[14]
    if k == "android_id": return v.strip("0") != ""
    if k == "mac": return int(v[:2], 16) % 2 == 0 and v.replace(":", "").strip("0") != ""
    return True
def dev_new(k, rnd=None):
    """(hàm thuần) Giá trị MỚI ngẫu nhiên: IMEI 15 số đúng số kiểm (đầu 35 / 86) · Android ID 16 hex · MAC (byte đầu có 2 bit thấp = 0)."""
    import random
    rnd = rnd or random.SystemRandom()
    if k == "imei":
        d = rnd.choice(("35", "86")) + "".join(rnd.choice("0123456789") for _ in range(12))
        return d + dev_luhn(d)
    if k == "android_id":
        while True:
            v = "%016x" % rnd.getrandbits(64)
            if v.strip("0"): return v
    if k == "mac":
        b = [rnd.randrange(256) for _ in range(6)]; b[0] &= 0xFC
        if not any(b): b[5] = 1
        return ":".join("%02x" % x for x in b)
    raise ValueError(k)
def dev_plan(body, cur, dev0, fields, rnd=None):
    """(hàm thuần) Thân yêu cầu + thông tin đang có → (loại "set" | "reset", {mục: giá trị cần GHI}). Chỉ trả các mục THẬT SỰ đổi.
       android_id / mac giá trị "" = bỏ số riêng (máy dùng lại số gốc). Dữ liệu sai / không có gì đổi → ValueError(câu tiếng Việt cho khách).
       Mục máy chủ này không đổi được (không có trong fields) → bỏ qua, không báo lỗi."""
    import random
    rnd = rnd or random.SystemRandom()
    if not isinstance(body, dict): raise ValueError("Yêu cầu không hợp lệ.")
    fields = set(fields or ()); cur = cur or {}
    if body.get("reset") is True:
        if not dev0: raise ValueError("Máy đang ở thông tin gốc — chưa đổi lần nào.")
        want = {k: str(dev0.get(k) or "") for k, _ in DEV_KEYS if k in dev0 and (("model" if k in ("brand", "model", "miit") else k) in fields)}
        want = {k: v for k, v in want.items() if v or k == "number"}                 # hãng / tên / IMEI gốc trống (đọc thiếu) → không ghi rỗng
        for k, _ in DEV_SIM:
            if k in fields: want[k] = ""
        return "reset", {k: v for k, v in want.items() if str(cur.get(k) or "") != v}
    want = {}; pick = None; rand = body.get("random") is True
    if rand:
        b = " ".join(str(body.get("brand") or "").split()).lower()
        pool = [m for m in DEV_MODELS if not b or m[1].lower() == b]
        if not pool: raise ValueError("Không có hãng này trong danh sách mẫu máy.")
        pool = [m for m in pool if m[4]] or pool                                     # ưu tiên mẫu MuMu có đủ mã máy thật
        other = [m for m in pool if (m[1], m[2], m[3]) != (cur.get("brand"), cur.get("model"), cur.get("miit"))]
        pick = rnd.choice(other or pool)
    elif body.get("id") is not None:
        pick = next((m for m in DEV_MODELS if m[0] == str(body.get("id"))), None)
        if pick is None: raise ValueError("Không có mẫu máy này trong danh sách.")
    if pick is not None: want.update(brand=pick[1], model=pick[2], miit=pick[3])
    else:
        for k in ("brand", "model", "miit"):
            if body.get(k) is None: continue
            v = " ".join(str(body[k]).split())
            if not dev_valid(k, v): raise ValueError(DEV_BAD[k])
            want[k] = v
    if want and "model" not in fields: raise ValueError("Máy chủ này chưa đổi được mẫu máy.")
    for k in ("imei", "android_id", "mac"):
        v = body.get(k)
        if v is None:
            if not rand: continue
            v = "new"                                                                # « Đổi ngẫu nhiên » = máy mới hoàn toàn
        if k not in fields: continue
        v = str(v).strip().lower()
        if v == "new": v = dev_new(k, rnd)
        elif v == "" and k != "imei": pass
        elif not dev_valid(k, v): raise ValueError(DEV_BAD[k])
        want[k] = v
    if body.get("number") is not None and "number" in fields:
        v = re.sub(r"[ .()-]", "", str(body["number"]).strip())
        if not dev_valid("number", v): raise ValueError(DEV_BAD["number"])
        want["number"] = v
    want = {k: v for k, v in want.items() if str(cur.get(k) or "") != v}
    if not want: raise ValueError("Máy đang dùng đúng thông tin này rồi — chưa có mục nào thay đổi.")
    return "set", want
def _dev_can(allk):
    if EMU != "mumu": return False, "Máy chủ này chạy giả lập khác — chưa đổi được thông tin máy."
    if not allk: return False, "Chưa đọc được cài đặt của máy — thử lại sau ít phút."
    if "phone_brand" not in allk and "phone_imei" not in allk: return False, "Giả lập trên máy chủ này là bản cũ, chưa có mục đổi thông tin máy — báo hỗ trợ để cập nhật."
    return True, ""
def _dev_sim_ok():
    """MuMu bản này có lệnh simulation (đổi Android ID / MAC)? Hỏi trang trợ giúp của lệnh — không đụng máy nào."""
    try:
        r = _mumurun(["simulation", "--help"], 30)
        return "simu_key" in ((r.stdout or "") + (r.stderr or ""))
    except Exception: return False
def _dev_fields(allk, sim_ok):
    out = []
    if all(mk in allk for mk in ("phone_brand", "phone_model", "phone_miit")): out.append("model")
    if "phone_imei" in allk: out.append("imei")
    if "phone_number" in allk: out.append("number")
    if sim_ok: out += ["android_id", "mac"]
    return out
def _dev_sim_read(i):
    """{android_id, mac} đang đặt RIÊNG cho máy số i ("" = máy dùng số gốc) — tệp simulation.json của MuMu. Không tìm được thư mục máy → None."""
    d = _vm_dir(i)
    if not d: return None
    try:
        with open(os.path.join(d, "configs", "simulation.json"), encoding="utf-8-sig") as f: j = json.load(f)
    except FileNotFoundError: return {k: "" for k, _ in DEV_SIM}
    except (OSError, ValueError): return None
    if not isinstance(j, dict): return None
    return {k: str(j.get(sk) or "").strip().lower() for k, sk in DEV_SIM}
def _dev_cur(p, i, allk):
    cur = {k: str(allk.get(mk) if allk.get(mk) is not None else "").strip() for k, mk in DEV_KEYS}
    sim = _dev_sim_read(i)
    if sim is None: sim = {k: str((p.get("dev") or {}).get(k) or "") for k, _ in DEV_SIM}
    cur.update(sim)
    return cur
def _dev_dev0(p, i):
    """Thông tin GỐC đã cất của ĐÚNG máy ảo này; máy ảo đã được tạo lại (thư mục máy ảo có ngày tạo khác) → None."""
    d0 = p.get("dev0")
    if not isinstance(d0, dict): return None
    b = _vm_born(i)
    try:
        if b is not None and d0.get("vm") and abs(b.timestamp() - float(d0["vm"])) > 5: return None
    except (TypeError, ValueError): pass
    return d0
def _dev_state(p):
    i = IDX(p); allk = _mumu_all(i) if EMU == "mumu" and i is not None else {}
    can, why = _dev_can(allk)
    if not can: return {"ok": True, "can": False, "why": why}
    return {"ok": True, "can": True, "cur": _dev_cur(p, i, allk),
            "models": [{"id": m[0], "brand": m[1], "model": m[2], "miit": m[3], "full": bool(m[4])} for m in DEV_MODELS],
            "fields": _dev_fields(allk, _dev_sim_ok()), "changed": bool(_dev_dev0(p, i))}
def cmd_devget(a):
    """23/12c · #7: thông tin thiết bị ĐANG DÙNG của 1 máy + danh sách mẫu máy đổi được → 1 dòng "DEV_JSON {…}" (chỉ đọc, máy vẫn chạy)."""
    st, p = _need(a.name)
    print("DEV_JSON " + json.dumps(_dev_state(p), separators=(",", ":")), flush=True)
def _dev_write(i, want, cur):
    """Ghi các mục trong want cho máy MuMu số i (máy phải TẮT; gọi trong khoá memuc) rồi ĐỌC LẠI → [mục chưa ghi được]."""
    i = str(i)
    def put(mk, v):
        r = _mumurun(["setting", "-v", i, "-k", mk, "-val", v], 60)
        o = ((r.stdout or "") + (r.stderr or "")).lower()
        if r.returncode not in (0, None) or "errcode" in o or "invalid" in o:
            _mumurun(["setting", "--vmindex", i, "--key", mk, "--value", v], 60)
    keys = [(k, mk) for k, mk in DEV_KEYS if k in want]
    for k, mk in keys: put(mk, want[k])
    if any(k in want for k in ("brand", "model", "miit")):     # ghi lại 1 khoá: MuMu tính mã máy theo giá trị của lệnh TRƯỚC
        again = next(((mk, v) for k, mk in DEV_KEYS[:3] for v in [want.get(k, str(cur.get(k) or ""))] if v), None)
        if again: put(*again)
    sims = [(k, sk) for k, sk in DEV_SIM if k in want]
    for k, sk in sims: _mumurun(["simulation", "-v", i, "-sk", sk, "-sv", want[k] or "__null__"], 60)
    now = _mumu_all(i)
    bad = [k for k, mk in keys if str(now.get(mk) if now.get(mk) is not None else "").strip() != want[k]] if now else [k for k, _ in keys]
    got = _dev_sim_read(i) if sims else None
    if got is not None: bad += [k for k, _ in sims if got.get(k, "") != want[k]]
    return bad
def _dev_name_sync(p, olds, new):
    """23/12e · #7: « tên thiết bị » (Cài đặt › Giới thiệu về điện thoại — Android cất từ lần bật ĐẦU, không tự đổi theo mã model) còn là tên
       do giả lập đặt theo máy CŨ → đặt theo mã model mới (không thì khách nhìn Cài đặt tưởng đổi chưa ăn). Khách đã tự đặt tên khác → để
       nguyên. Làm sau khi máy bật xong; cố hết sức — lỗi thì bỏ qua (thiết bị đã đổi xong). → True nếu vừa đặt tên."""
    new = str(new or "").strip()
    if not new or not dev_valid("miit", new): return False
    try:
        known = {str(o or "").strip().lower() for o in olds} | {m[3].lower() for m in DEV_MODELS} | {m[2].lower() for m in DEV_MODELS} | {"", "null"}
        s = serial(p); adb_connect(p["port"])
        r = adb("-s", s, "shell", "settings", "get", "global", "device_name", timeout=15)
        if r.returncode not in (0, None): return False
        now = (r.stdout or "").strip()
        if now == new or now.lower() not in known: return False
        r = adb("-s", s, "shell", "settings", "put", "global", "device_name", "'" + new + "'", timeout=15)      # trong nháy đơn: tên có dấu cách / ngoặc
        return r.returncode in (0, None)
    except Exception: return False
def cmd_devset(a):
    """23/12c · #7: đổi thông tin thiết bị 1 máy ảo MuMu — tắt máy → ghi → bật lại (1–3 phút, dữ liệu giữ nguyên). Thân JSON qua --stdin
       (cpapi) hoặc --json. In tiến độ "DEV_STEP stop|write|start"; kết quả 1 dòng: DEV_OK {…} · DEV_RESET_OK {…} · DEV_FAIL lý do (máy đã
       bật lại như cũ) · DEV_REFUSE câu (chưa đụng gì vào máy). --check: chỉ kiểm yêu cầu, không tắt máy."""
    def refuse(msg): print("DEV_REFUSE " + str(msg), flush=True); sys.exit(7)
    try: body = json.loads(sys.stdin.read() if a.stdin else (a.json or ""))
    except ValueError: refuse("Yêu cầu không hợp lệ.")
    st, p = _need(a.name); nm = p["name"]
    if EMU != "mumu": refuse(_dev_can({})[1])
    i = IDX(p)
    if p.get("hold") or _asleep(p): refuse("Máy đang tạm dừng — bật máy lên rồi mới đổi thông tin máy.")
    if _mv_moving_idx(i): refuse("Máy đang được chuyển sang máy chủ khác — đợi chuyển xong rồi thử lại.")
    if _op_busy(i): refuse("Máy đang khởi động lại / đổi cấu hình — đợi xong rồi thử lại.")
    allk = _mumu_all(i); can, why = _dev_can(allk)
    if not can: refuse(why)
    cur = _dev_cur(p, i, allk); d0 = _dev_dev0(p, i)
    try: kind, want = dev_plan(body, cur, d0, _dev_fields(allk, _dev_sim_ok()))
    except ValueError as e: refuse(e)
    if getattr(a, "check", False): print("DEV_PLAN " + json.dumps({"kind": kind, "keys": sorted(want)}), flush=True); return
    if kind == "reset" and not want:                           # số trong máy đã đúng số gốc sẵn → chỉ bỏ dấu, không cần tắt máy
        try:
            s2 = load(); q = rec(nm, s2)
            if q is not None: q.pop("dev0", None); q.pop("dev", None); save(s2)
        except Exception: pass
        print("DEV_RESET_OK " + json.dumps({"brand": cur.get("brand", ""), "model": cur.get("model", ""), "miit": cur.get("miit", ""), "keys": [], "up": True, "boot": True}), flush=True)
        return
    new0 = None
    if d0 is None:                                             # lần đổi đầu của máy ảo này → cất thông tin GỐC trước khi ghi
        b = _vm_born(i)
        new0 = dict({k: cur.get(k, "") for k, _ in DEV_KEYS}, **({"vm": int(b.timestamp())} if b else {}))
    def note(**kw):
        """Ghi / bỏ dấu trong phones.json (đọc lại file ngay trước khi ghi — lệnh khác có thể vừa ghi)."""
        try:
            s2 = load(); q = rec(nm, s2)
            if q is None: return
            for k, v in kw.items():
                if v is None: q.pop(k, None)
                else: q[k] = v
            save(s2)
        except Exception as e: print(f"   (chưa ghi được dấu đổi thiết bị: {type(e).__name__}: {e})", flush=True)
    def write(w):
        def go():
            v = _mumu_list().get(int(i)) or {}
            if str(v.get("name", "")) != nm: return ["?tên"]      # ô số đó không còn là máy này → KHÔNG ghi (tránh ghi nhầm máy khác)
            if v.get("running"): return ["?bật"]
            return _dev_write(i, w, cur)
        return _mumu_locked(go)
    err = ""; wrote = False; r = None
    _pre_slot(p)                                               # 16/11e: xin lượt bật trước (máy còn chạy) → tắt xong bật liền
    with _cycle():
        _restart_mark(nm); adb("disconnect", serial(p), timeout=15)
        print("DEV_STEP stop", flush=True)
        try:
            memuc("stop", "-i", i, timeout=120)
            t0 = time.time()
            while time.time() - t0 < 20 and is_running(nm, p): time.sleep(3)
            if is_running(nm, p):                                 # máy treo, tắt êm không được → tắt hẳn đúng máy đó (như « Khởi động lại »)
                ok_, how = force_stop(p, graceful=False); print(("   ✓ " if ok_ else "   ⚠ ") + how, flush=True)
                if not ok_: err = "máy chưa tắt được (đang treo) — bấm Khởi động lại rồi thử lại"
            if not err:
                time.sleep(3)
                print("DEV_STEP write", flush=True)
                if new0 is not None: note(dev0=new0)
                _MUMU_KEYS.pop(str(i), None)
                bad = write(want)
                if bad:
                    err = ("máy chưa tắt hẳn" if bad == ["?bật"] else "số máy trong giả lập vừa đổi" if bad == ["?tên"]
                           else "giả lập không nhận " + ", ".join(DEV_VI.get(k, k) for k in bad))
                    if not bad[0].startswith("?"): write({k: str(cur.get(k) or "") for k in want})      # ghi lại số cũ → máy bật lên y như trước
                    if new0 is not None: note(dev0=None)
                else:
                    wrote = True
                    fin = _dev_cur(p, i, _mumu_all(i) or {})
                    if kind == "reset": note(dev0=None, dev=None)
                    else: note(dev=dict(fin, t=int(time.time())))
        except Exception as e:
            err = err or f"{type(e).__name__}: {e}"[:160]
        finally:                                                  # kiểu gì cũng BẬT LẠI máy
            print("DEV_STEP start", flush=True)
            try:
                r = start_phone(p)
                if _start_failed(r): time.sleep(10); r = start_phone(p)
            except Exception as e: print(f"   (bật lại máy lỗi: {type(e).__name__}: {e})", flush=True)
    up = r is not None and not _start_failed(r)
    ok = wait_boot(nm, p["port"], apps=False) if up else False
    if not up: _boot_done(nm)
    if err or not wrote:
        print("DEV_FAIL " + (err or "chưa ghi được") + ("" if up else " · máy chưa bật lại được, máy chủ sẽ tự bật lại trong ít phút"), flush=True); sys.exit(6)
    fin = _dev_cur(p, i, _mumu_all(i) or {})
    if ok and any(k in want for k in ("model", "miit")):       # 23/12e: tên thiết bị trong Cài đặt còn theo máy cũ → đặt theo máy mới
        _dev_name_sync(p, [cur.get("miit"), cur.get("model")] + ([d0.get("miit"), d0.get("model")] if d0 else []), fin.get("miit") or fin.get("model"))
    print(("DEV_RESET_OK " if kind == "reset" else "DEV_OK ")
          + json.dumps({"brand": fin.get("brand", ""), "model": fin.get("model", ""), "miit": fin.get("miit", ""), "keys": sorted(want), "up": bool(up), "boot": bool(ok)}), flush=True)
def cmd_wallpaper(a):
    v = vms(); n = 0
    for p in load()["phones"]:
        if (a.all or p["name"] == a.name) and is_running(p["name"], p, v) and not (a.nhe and p.get("hold")):
            adb_connect(p["port"])
            try:
                if set_wallpaper(p["name"], p["port"], force=a.force, gentle=a.nhe): n += 1
            except Exception as e: print(f"   ({p['name']}: ảnh nền lỗi: {e!r})", flush=True)
    print(f"WP_ALL {n} máy vừa đặt ảnh nền" if a.nhe else "Xong.")
def cmd_template(a):
    """template           : xem máy mẫu + các cài đặt sẽ chép
       template TÊN       : đặt máy mẫu (tên máy trong Multiple Instance Manager)
       template --apply   : chép cài đặt máy mẫu cho MỌI máy khách (có hiệu lực sau khi máy khởi động lại)"""
    global CONF
    if a.name:
        if not any(x["name"] == a.name for x in vms().values()): print(f"LỖI: không thấy máy '{a.name}' trong MEmu."); sys.exit(1)
        lines = [l for l in open(CONF_F, encoding="utf-8").read().splitlines() if not l.startswith("MEMU_TEMPLATE=")] if os.path.isfile(CONF_F) else []
        open(CONF_F, "w", encoding="utf-8").write("\n".join(lines + [f"MEMU_TEMPLATE={a.name}"]) + "\n")
        CONF = _conf()
    props = template_props()
    print(f"Máy mẫu: {CONF.get('MEMU_TEMPLATE') or '(chưa đặt)'} — {len(props)} cài đặt sẽ chép cho máy mới:")
    for k, v in sorted(props.items()): print(f"   {k} = {v}")
    if a.apply:
        for p in load()["phones"]:
            i = IDX(p)
            if i is not None: apply_template(i, quiet=True); print(f"   ✓ {p['name']}")
        print("Xong — máy khách nhận cài đặt mới sau lần khởi động lại kế tiếp.")
def cmd_show(a): print(f"Hiện {hide_window(a.name, show=True)} cửa sổ của '{a.name}'.")
def cmd_hide(a):
    n = 0
    for p in load()["phones"]:
        if not a.name or p["name"] == a.name: n += hide_window(p["name"])
    print(f"Đã cho {n} cửa sổ {EMU_NAME} chạy ngầm.")

ENG_POKE_F = os.path.join(HOME, "logs", "doc-lai-may-mau.txt")   # 24/11b: cloudphoned thấy file này mới hơn lần đọc trước → đọc lại máy mẫu ngay
def eng_poke():
    try:
        os.makedirs(os.path.dirname(ENG_POKE_F), exist_ok=True)
        with open(ENG_POKE_F, "w", encoding="utf-8") as f: f.write(str(int(time.time())))
    except Exception: pass

def _mktpl_one(ver):
    """Tạo 1 máy mẫu MuMu tpl_a<ver> (đúng bản Android, để TẮT). Trả (ok, chữ báo)."""
    tn = tpl_name(ver); cur = vms_sure()
    if not cur: return False, "không đọc được danh sách máy MuMu — thử lại sau."
    have = [i for i, x in cur.items() if x["name"] == tn]
    if have:
        got = _mumu_major(_mumu_info().get(have[0]))
        if got and got != str(ver):
            return False, (f"máy {tn} (#{have[0]}) đang là Android {got}, không phải Android {ver} — đổi tên máy đó (vd {tn}_sai) "
                           f"rồi chạy lại: phonectl mktpl {ver}")
        return True, f"đã có máy mẫu {tn} (#{have[0]}, Android {got or '?'}) — không tạo thêm."
    print(f"Đang tạo máy mẫu {tn} — Android {ver} trong MuMu (1–3 phút)…", flush=True)
    r = memuc("create", ver, timeout=600)                     # _mumu: không có máy mẫu → MuMu tạo mới đúng bản (create --version); sai bản → xoá đúng máy đó
    m = re.search(r"index\D*(\d+)", r.stdout or "")
    if r.returncode not in (0, None) or not m:
        return False, ("tạo máy lỗi: " + ((r.stdout or "") + " " + (r.stderr or "")).strip()[-300:]
                       + f" → tạo bằng tay: trình quản lý nhiều máy của MuMu → + New → Android {ver} → đổi tên thành {tn}, để TẮT.")
    idx = m.group(1)
    memuc("rename", "-i", idx, tn, timeout=120)
    after = vms()
    if (after.get(int(idx)) or {}).get("name") != tn:
        return False, f"đã tạo máy #{idx} (Android {ver}) nhưng chưa đổi được tên thành {tn} — đổi tên bằng tay trong MuMu."
    if (after.get(int(idx)) or {}).get("running"): memuc("stop", "-i", idx, timeout=120)
    mini = str((_mumu_all(idx) or {}).get("mini_disk", "")).strip().lower()
    note = "" if mini in ("", "true", "1") else " · ⚠ ổ KHÔNG ở chế độ nhỏ (MuMu bản này không nhận --mini) — máy khách nhân bản ra có bộ nhớ lớn sẵn"
    return True, f"✓ đã tạo máy mẫu {tn} (#{idx}, Android {ver}) — để TẮT; đơn Android {ver} sẽ nhân bản máy này{note}."

def cmd_mktpl(a):
    """mktpl 12 | mktpl 15 | mktpl all : MuMu — tạo máy mẫu tpl_a<bản> bằng lệnh (khỏi mở giao diện MuMu).
       24/11: MuMu 6 tạo mới mặc định Android 15 → dùng create --version <bản> --mini (đúng bản, ổ nhỏ như máy mẫu tạo tay).
       "all" = mọi bản trong ANDROIDS của cloudphone.conf (máy chủ MuMu: 12,15). Đã có thì thôi. Sai bản → xoá ĐÚNG máy vừa tạo + báo."""
    raw = str(a.android or "").strip().lower()
    if EMU != "mumu" or not MEMU: print("LỖI: lệnh này chỉ dùng cho máy chủ MuMu (EMU=mumu)."); sys.exit(1)
    if raw in ("all", "tat-ca", "tatca", "*"): vers = [v for v in ANDROIDS if v.isdigit()]
    else: vers = [x.split(".")[0].strip() for x in raw.replace(";", ",").split(",") if x.strip()]
    if not vers or not all(v.isdigit() for v in vers): print("LỖI: cách dùng: phonectl.py mktpl 15   |   phonectl.py mktpl all"); sys.exit(1)
    bad = 0
    for v in vers:
        ok, msg = _mktpl_one(v)
        print(("" if ok else "LỖI: ") + f"[Android {v}] " + msg, flush=True)
        bad += 0 if ok else 1
    if bad < len(vers): eng_poke()                       # 24/11b: có máy mẫu dùng được → cloudphoned đọc lại NGAY, web bán thêm bản đó sau ≤ 30 giây
    if len(vers) > 1:
        e = {x["name"] for x in vms().values()}
        print("Máy mẫu: " + " · ".join(f"{tpl_name(v)} {'✓' if tpl_name(v) in e else '✗'}" for v in vers))
    if bad: sys.exit(1)

def cmd_engine(a):
    """Cho cloudphoned biết máy chủ này chạy giả lập gì + bán bản Android nào (JSON 1 dòng).
       Chỉ báo bản Android TẠO ĐƯỢC THẬT: MEmu bản có sẵn (5/7/9) hoặc có máy mẫu tpl_aN · MuMu bản mặc định hoặc có máy mẫu.
       (VD khai ANDROIDS=7,12 mà chưa tạo máy mẫu tpl_a12 → chỉ báo 7 → web không bán Android 12 ở máy chủ này, khỏi tạo hỏng rồi hoàn tiền.)"""
    if EMU == "none" or emu_none():
        print(json.dumps({"emu": "none", "androids": [], "default": "-", "found": False, "missing_tpl": []}))
        return
    av, miss = list(ANDROIDS), []
    if EMU in ("memu", "mumu") and MEMU:
        try:
            names = {x["name"] for x in vms().values()}
            info = _mumu_info() if EMU == "mumu" else {}
            mdef = _mumu_major(info.get(0))                                      # MuMu: bản Android của máy gốc #0 = bản MuMu tạo mới mặc định
            tver = {str(x.get("name", "")): _mumu_major(x) for x in info.values()}  # MuMu: máy mẫu phải ĐÚNG bản (tpl_a12 mà là Android 15 → không tính)
            ok = [v for v in ANDROIDS if (tpl_name(v) in names and tver.get(tpl_name(v), "") in (v, "")) or (EMU == "memu" and v in MEMU_CODES) or (EMU == "mumu" and v == mdef)]
            miss = [v for v in ANDROIDS if v not in ok]
            if ok or names: av = ok                       # đọc được danh sách → chỉ báo bản tạo được thật (có thể rỗng = chưa bán gì)
        except Exception: pass
    print(json.dumps({"emu": EMU, "androids": av, "default": DEF_ANDROID, "found": bool(MEMU), "missing_tpl": [tpl_name(v) for v in miss]}))

def cmd_probe(a):
    """In thông tin giả lập để kiểm tra / gửi hỗ trợ khi cài máy chủ mới."""
    if EMU == "none" or emu_none():
        print(f"Giả lập: {EMU_NAME} (EMU=none) · chỉ phục vụ điện thoại thật cắm USB")
        print("Bản Android bán ở máy chủ này: - (không có giả lập)")
        return
    print(f"Giả lập: {EMU_NAME} (EMU={EMU}) · thư mục: {MEMU or 'KHÔNG THẤY'}" + (f" · lệnh: {MUMU_CLI}" if EMU == "mumu" else ""))
    print(f"Bản Android bán ở máy chủ này: {', '.join(ANDROIDS)} (mặc định {DEF_ANDROID}) · máy mẫu: {', '.join(tpl_name(x) for x in ANDROIDS)}")
    print(f"1 máy tối đa: {MAX_RAM:g}GB RAM · {MAX_CPU} nhân (đổi bằng MEMU_MAX_RAM / MEMU_MAX_CPU trong cloudphone.conf)")
    v = vms(); print(f"Có {len(v)} máy:"); ro = _roles(v)
    for i, x in sorted(v.items()): print(f"  #{i} {x['name']} {'đang chạy' if x['running'] else 'tắt'} · cổng adb {port_of(i)} · {ro[i] or 'THỪA (xoá: phonectl strays)'}")
    names = {x["name"] for x in v.values()}
    if EMU != "ld":
        for ver in ANDROIDS:
            print(f"Máy mẫu Android {ver} ({tpl_name(ver)}): " + ("CÓ ✓" if tpl_name(ver) in names else "CHƯA CÓ ✗ — tạo 1 máy Android " + ver + f" trong {EMU_NAME} rồi đổi tên thành {tpl_name(ver)}"))
    mine = [q["name"] for q in load()["phones"]]
    lost = [n for n in mine if n not in names]
    print(f"Máy khách trong danh sách: {len(mine)}" + (f" · KHÔNG THẤY trong {EMU_NAME}: {', '.join(lost)}" if lost else " · đều thấy trong giả lập ✓"))
    if EMU == "mumu":
        r = _mumurun(["info", "-v", "all"], 60); print("--- MuMu info ---"); print((r.stdout or r.stderr or "")[:3000])
        if v:
            i0 = sorted(v)[0]; r = _mumurun(["setting", "-v", i0, "-a"], 60); print(f"--- MuMu setting máy #{i0} ---"); print((r.stdout or r.stderr or "")[:4000])

SECRET_KEYS = {"SUPABASE_SERVICE_KEY", "CF_DNS_TOKEN", "TELEGRAM_TOKEN", "TG_TOKEN", "SEPAY_API_KEY", "WEBHOOK_SECRET"}
def cmd_setconf(a):
    """setconf KHOÁ=GIÁ_TRỊ …  → sửa / thêm dòng trong cloudphone.conf, giữ nguyên các dòng khác (kể cả khoá bí mật).
       Chép bản cũ ra cloudphone.conf.bak trước khi sửa. Không nhận khoá bí mật (khoá dán bằng nút trong bảng)."""
    want = {}
    for kv in a.pairs:
        if "=" not in kv: print(f"LỖI: '{kv}' phải viết dạng KHOÁ=GIÁ_TRỊ"); sys.exit(1)
        k, v = kv.split("=", 1); k = k.strip().upper(); v = v.strip().strip('"').strip("'")
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{1,40}", k): print(f"LỖI: tên khoá '{k}' không hợp lệ"); sys.exit(1)
        if k in SECRET_KEYS: print(f"LỖI: {k} là khoá bí mật — dán bằng nút trong bảng điều khiển, không gõ ở đây"); sys.exit(1)
        if re.search(r"[\r\n]", v): print(f"LỖI: giá trị của {k} không được xuống dòng"); sys.exit(1)
        want[k] = v
    if not want: print("Cách dùng: python phonectl.py setconf EMU=mumu ANDROIDS=12,15 MEMU_MAX_RAM=16 MEMU_MAX_CPU=32"); sys.exit(1)
    data = open(CONF_F, "rb").read() if os.path.isfile(CONF_F) else b""
    bom = data[:3] == b"\xef\xbb\xbf"; raw = data[3 if bom else 0:].decode("utf-8", errors="replace")
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines, done = [], set()
    for l in raw.splitlines():
        k = l.split("=", 1)[0].strip()
        if "=" in l and not l.lstrip().startswith("#") and k in want:
            if k in done: continue                                   # dòng trùng → bỏ (giữ 1 dòng)
            l = f"{k}={want[k]}"; done.add(k)
        lines.append(l)
    lines += [f"{k}={v}" for k, v in want.items() if k not in done]
    out = (b"\xef\xbb\xbf" if bom else b"") + (nl.join(lines) + nl).encode("utf-8")
    if data: open(CONF_F + ".bak", "wb").write(data)
    try:
        open(CONF_F + ".tmp", "wb").write(out); os.replace(CONF_F + ".tmp", CONF_F)
    except PermissionError:                                          # file đang được chương trình khác mở → ghi thẳng
        open(CONF_F, "wb").write(out)
        try: os.remove(CONF_F + ".tmp")
        except OSError: pass
    for k, v in want.items(): print(f"✓ {k}={v}")
    print("Xong. Trong bảng bấm ■ Tắt tất cả → ▶ Bật tất cả để dùng cấu hình mới.")

def main():
    ap = argparse.ArgumentParser(); s = ap.add_subparsers(dest="c", required=True)
    sc = s.add_parser("setconf"); sc.add_argument("pairs", nargs="*"); sc.set_defaults(f=cmd_setconf)
    c = s.add_parser("create"); c.add_argument("name"); c.add_argument("--ram", type=float, default=2); c.add_argument("--cpu", type=float, default=2)
    c.add_argument("--days", type=int, default=7); c.add_argument("--res", default="720x1280"); c.add_argument("--dpi", type=int, default=0)
    c.add_argument("--fps", type=int, default=30); c.add_argument("--nowait", action="store_true"); c.add_argument("--android", default="9")
    c.add_argument("--nogpu", action="store_true"); c.add_argument("--until", default="")
    c.add_argument("--disk", type=int, default=0)                    # 19/11: bộ nhớ /data (GB) web đã tính — 0 = theo bậc RAM (DISK_TIERS)
    c.add_argument("--nostart", action="store_true"); c.add_argument("--movejob", default="")   # 27/11n: máy TRỐNG nhận dữ liệu chuyển tới (để tắt)
    c.add_argument("--needgb", type=float, default=0)                # 27/11n: cỡ ổ dữ liệu sắp chép tới (GB) — kiểm chỗ trống trước khi tạo
    c.set_defaults(f=cmd_create)
    mo = s.add_parser("moveout"); mo.add_argument("name"); mo.add_argument("--job", required=True); mo.add_argument("--token", required=True); mo.set_defaults(f=cmd_moveout)
    mb = s.add_parser("moveback"); mb.add_argument("name"); mb.add_argument("--job", default=""); mb.add_argument("--off", action="store_true")
    mb.set_defaults(f=cmd_moveback)
    md = s.add_parser("movedrop"); md.add_argument("name"); md.add_argument("--job", default=""); md.set_defaults(f=cmd_movedrop)
    ms = s.add_parser("moveset"); ms.add_argument("name"); ms.add_argument("--file", required=True); ms.add_argument("--rec", default="")
    ms.add_argument("--job", default=""); ms.set_defaults(f=cmd_moveset)
    mf = s.add_parser("movefin"); mf.add_argument("name"); mf.add_argument("--job", default=""); mf.add_argument("--until", default=""); mf.set_defaults(f=cmd_movefin)
    ma = s.add_parser("moveabort"); ma.add_argument("name"); ma.add_argument("--job", required=True); ma.set_defaults(f=cmd_moveabort)
    mz = s.add_parser("movesize"); mz.add_argument("name"); mz.set_defaults(f=cmd_movesize)
    for nm, fn in (("delete", cmd_delete), ("forget", cmd_forget), ("stop", cmd_stop), ("start", cmd_start), ("restart", cmd_restart), ("show", cmd_show)):
        x = s.add_parser(nm); x.add_argument("name"); x.set_defaults(f=fn)
        if nm == "restart": x.add_argument("--force", action="store_true")      # tắt hẳn (treo thì tắt cưỡng bức) rồi bật lại
    r = s.add_parser("renew"); r.add_argument("name"); r.add_argument("--days", type=int, default=7)
    r.add_argument("--base", default=""); r.set_defaults(f=cmd_renew)      # --base: hạn hiện tại trên web (ISO) → cộng từ hạn muộn hơn
    z = s.add_parser("resize"); z.add_argument("name"); z.add_argument("--ram", type=float, default=0); z.add_argument("--cpu", type=float, default=0); z.set_defaults(f=cmd_resize)
    w = s.add_parser("waitboot"); w.add_argument("name"); w.add_argument("--noapps", action="store_true"); w.set_defaults(f=cmd_waitboot)
    ks = s.add_parser("ksfix"); ks.add_argument("names", nargs="*"); ks.add_argument("--all", action="store_true")
    ks.add_argument("--chi-kiem", dest="chi_kiem", action="store_true"); ks.add_argument("--cho", type=int, default=300)
    ks.add_argument("--bat", action="store_true"); ks.set_defaults(f=cmd_ksfix)
    kh = s.add_parser("khammay"); kh.add_argument("names", nargs="*"); kh.add_argument("--all", action="store_true"); kh.set_defaults(f=cmd_khammay)   # 17/11g
    tt = s.add_parser("tattieng"); tt.add_argument("--bat", action="store_true"); tt.set_defaults(f=cmd_tattieng)                                     # 17/11h
    bn = s.add_parser("bonho"); bn.add_argument("names", nargs="*"); bn.add_argument("--sua", action="store_true"); bn.add_argument("--gb", type=int, default=0)
    bn.set_defaults(f=cmd_bonho)                                                                                               # 18/11b · 19/11 --gb
    dk = s.add_parser("disk"); dk.add_argument("name"); dk.add_argument("--gb", type=int, required=True); dk.set_defaults(f=cmd_disk)   # 19/11
    g = s.add_parser("reconfig"); g.add_argument("name"); g.add_argument("--fps", type=int, default=0); g.add_argument("--res", default=""); g.set_defaults(f=cmd_reconfig)
    lr = s.add_parser("liveres"); lr.add_argument("name"); lr.add_argument("--res", required=True); lr.set_defaults(f=cmd_liveres)
    ff = s.add_parser("formfix"); ff.add_argument("names", nargs="*"); ff.add_argument("--all", action="store_true"); ff.set_defaults(f=cmd_formfix)   # 14/12e: sửa phóng to form chữ / WebView
    pi = s.add_parser("preinstall"); pi.add_argument("name", nargs="?", default=""); pi.add_argument("--all", action="store_true"); pi.add_argument("--force", action="store_true"); pi.set_defaults(f=cmd_preinstall)
    rf = s.add_parser("rootfix"); rf.add_argument("name", nargs="?", default=""); rf.add_argument("--all", action="store_true"); rf.add_argument("--force", action="store_true"); rf.set_defaults(f=cmd_rootfix)
    kp = s.add_parser("ksuprobe"); kp.add_argument("name"); kp.set_defaults(f=cmd_ksuprobe)
    rc = s.add_parser("rootcfg"); rc.add_argument("name"); g_ = rc.add_mutually_exclusive_group(required=True)
    g_.add_argument("--get", action="store_true"); g_.add_argument("--set", action="store_true")
    rc.add_argument("--on", action="store_true"); rc.add_argument("--off", action="store_true"); rc.add_argument("--apps", default=""); rc.set_defaults(f=cmd_rootcfg)
    px = s.add_parser("proxy"); px.add_argument("name"); g_ = px.add_mutually_exclusive_group(required=True)
    for k_ in ("--get", "--set", "--off", "--again"): g_.add_argument(k_, action="store_true")
    px.add_argument("--url", default=""); px.add_argument("--url-stdin", action="store_true")
    px.add_argument("--kind", default="auto", choices=["auto", "socks5", "http"]); px.set_defaults(f=cmd_proxy)
    vp = s.add_parser("vpn"); vp.add_argument("name"); g_ = vp.add_mutually_exclusive_group(required=True)
    g_.add_argument("--get", action="store_true"); g_.add_argument("--stdin", action="store_true")
    vp.add_argument("--gon", action="store_true"); vp.set_defaults(f=cmd_vpn)
    pk = s.add_parser("proxykeep"); pk.add_argument("name", nargs="?", default=""); pk.add_argument("--all", action="store_true"); pk.add_argument("--wait", action="store_true")
    pk.set_defaults(f=cmd_proxykeep)
    gg = s.add_parser("gfxget"); gg.add_argument("name"); gg.set_defaults(f=cmd_gfxget)
    rd = s.add_parser("render"); rd.add_argument("name"); rd.add_argument("mode", choices=["opengl", "directx"]); rd.set_defaults(f=cmd_render)
    dg = s.add_parser("devget"); dg.add_argument("name"); dg.set_defaults(f=cmd_devget)                # 23/12c · #7: 🎲 đổi thiết bị (máy ảo MuMu)
    ds = s.add_parser("devset"); ds.add_argument("name"); ds.add_argument("--json", default=""); ds.add_argument("--stdin", action="store_true")
    ds.add_argument("--check", action="store_true"); ds.set_defaults(f=cmd_devset)
    lc = s.add_parser("launcher"); lc.add_argument("name", nargs="?", default=""); lc.add_argument("--all", action="store_true"); lc.add_argument("--force", action="store_true")
    lc.add_argument("--off", action="store_true"); lc.add_argument("--guard", action="store_true"); lc.add_argument("--size", type=int, default=None)
    lc.add_argument("--wait", action="store_true")              # 04/12e: chờ máy (TÊN) khởi động xong rồi mới canh
    lc.add_argument("--flagged", action="store_true"); lc.add_argument("--since", type=int, default=0); lc.set_defaults(f=cmd_launcher)
    # 03/12f: --all --guard --since <giây epoch> = máy đã dùng giao diện mới (canh / khoá) + máy BẬT / KHỞI ĐỘNG LẠI từ mốc đó; máy cũ đang chạy từ trước mốc không đụng      # 03/12d: --all --flagged = chỉ các máy có tên trong launcher.on (máy mới / máy thử)
    # launcher còn làm cùng lượt: 🔒 share_lock — tách máy khỏi ổ chung của giả lập (mỗi máy chỉ thấy dữ liệu của mình)
    bsn = s.add_parser("brandscan"); bsn.add_argument("--quiet", action="store_true"); bsn.set_defaults(f=cmd_brandscan)
    gb = s.add_parser("gfxboot"); gb.add_argument("name", nargs="?", default=""); gb.add_argument("--xem", action="store_true"); gb.set_defaults(f=cmd_gfxboot)
    wp = s.add_parser("wallpaper"); wp.add_argument("name", nargs="?", default=""); wp.add_argument("--all", action="store_true"); wp.add_argument("--force", action="store_true")
    wp.add_argument("--nhe", action="store_true")             # 10/12c: lượt tự áp dụng cho mọi máy — không khởi động lại giao diện máy nào
    wp.set_defaults(f=cmd_wallpaper)
    tp = s.add_parser("template"); tp.add_argument("name", nargs="?", default=""); tp.add_argument("--apply", action="store_true"); tp.set_defaults(f=cmd_template)
    hd = s.add_parser("hide"); hd.add_argument("name", nargs="?", default=""); hd.set_defaults(f=cmd_hide)
    he = s.add_parser("heal"); he.add_argument("--orphans", action="store_true"); he.set_defaults(f=cmd_heal)
    gf = s.add_parser("gpufair"); gf.add_argument("--dry", action="store_true"); gf.set_defaults(f=cmd_gpufair)      # 27/11a: chia đều card đồ hoạ
    cf = s.add_parser("cpufair"); cf.add_argument("--dry", action="store_true"); cf.add_argument("--reset", action="store_true"); cf.set_defaults(f=cmd_cpufair)   # 06/12d: cân CPU giữa 2 CPU
    cc = s.add_parser("cpucap"); cc.add_argument("--off", action="store_true"); cc.add_argument("--dry", action="store_true"); cc.set_defaults(f=cmd_cpucap)          # 25/12: #66 trần CPU cứng máy ảo MuMu
    il = s.add_parser("idle"); il.add_argument("--min", type=float, default=None); il.add_argument("--dry", action="store_true")
    il.add_argument("--gio", type=float, default=None)          # 18/11a: số giờ không ai mở máy + không có việc (mặc định IDLE_STOP_H = 18)
    il.add_argument("--khong-ngu", action="store_true")         # 10/12c: tắt ngủ đông — chỉ đo + ghi mốc "use", không cho máy nào ngủ
    il.add_argument("--verbose", "-v", action="store_true"); il.set_defaults(f=cmd_idle)
    sl = s.add_parser("sleep"); sl.add_argument("name"); sl.add_argument("--force", action="store_true"); sl.set_defaults(f=cmd_sleep)
    wk = s.add_parser("wake"); wk.add_argument("name", nargs="?", default=""); wk.add_argument("--all", action="store_true"); wk.set_defaults(f=cmd_wake)
    cl = s.add_parser("cleanup"); cl.add_argument("--all", action="store_true"); cl.add_argument("--yes", action="store_true"); cl.set_defaults(f=cmd_cleanup)
    s.add_parser("pool").set_defaults(f=cmd_pool)
    s.add_parser("probe").set_defaults(f=cmd_probe)
    sy = s.add_parser("strays"); sy.add_argument("--remove", action="store_true"); sy.set_defaults(f=cmd_strays)
    s.add_parser("engine").set_defaults(f=cmd_engine)
    qy = s.add_parser("quyen"); qy.add_argument("--sua", action="store_true"); qy.set_defaults(f=cmd_quyen)      # 17/11e: lẫn quyền Admin
    s.add_parser("perfset").set_defaults(f=cmd_perfset)
    s.add_parser("ramcheck").set_defaults(f=cmd_ramcheck)
    dd = s.add_parser("dondep"); dd.add_argument("--xoa", action="store_true"); dd.add_argument("--mocoi", action="store_true"); dd.set_defaults(f=cmd_dondep)
    s.add_parser("nhanlai").set_defaults(f=cmd_nhanlai)
    rf = s.add_parser("ramfix"); rf.add_argument("names", nargs="*"); rf.add_argument("--all", action="store_true"); rf.set_defaults(f=cmd_ramfix)
    mt = s.add_parser("mktpl"); mt.add_argument("android"); mt.set_defaults(f=cmd_mktpl)
    s.add_parser("tuneall").set_defaults(f=cmd_tuneall)
    s.add_parser("vmlist").set_defaults(f=cmd_vmlist)
    s.add_parser("ldbase").set_defaults(f=cmd_ldbase)
    ba = s.add_parser("bootall"); ba.add_argument("--quiet", action="store_true"); ba.add_argument("--only", default=""); ba.set_defaults(f=cmd_bootall)
    b1 = s.add_parser("boot1"); b1.add_argument("name"); b1.set_defaults(f=cmd_boot1)                   # 17/11f: lệnh con của bootall
    te = s.add_parser("tatem"); te.add_argument("--wait", type=int, default=90); te.set_defaults(f=cmd_tatem)   # 17/11f: tắt êm mọi máy trước khi khởi động lại Windows
    si = s.add_parser("serverinfo"); si.set_defaults(f=cmd_serverinfo)
    rs = s.add_parser("rebootserver"); rs.add_argument("--anyway", action="store_true"); rs.add_argument("--wait", type=int, default=120)
    rs.add_argument("--delay", type=int, default=15); rs.set_defaults(f=cmd_rebootserver)
    rs = s.add_parser("shutdownserver"); rs.add_argument("--wait", type=int, default=120)      # 23/11f: web admin → ⏻ Tắt máy chủ
    rs.add_argument("--delay", type=int, default=15); rs.set_defaults(f=cmd_shutdownserver)
    dg = s.add_parser("diag"); dg.add_argument("names", nargs="*"); dg.set_defaults(f=cmd_diag)          # 04/12c: chẩn đoán máy kẹt khởi động (chỉ đọc)
    lt = s.add_parser("lite"); lt.add_argument("names", nargs="*"); lt.add_argument("--all", action="store_true")
    lt.add_argument("--dry", action="store_true"); lt.add_argument("--undo", action="store_true"); lt.add_argument("--force", action="store_true")
    lt.set_defaults(f=cmd_lite)                                                                         # 10/12f: máy nhẹ 2 (tắt app hệ thống không cần)
    ao = s.add_parser("adboff"); ao.add_argument("names", nargs="*"); ao.add_argument("--all", action="store_true")
    ao.add_argument("--wait", action="store_true")                                                      # 01/01r8 · #158: lệnh nền chờ máy lên
    aog = ao.add_mutually_exclusive_group()
    aog.add_argument("--on", action="store_true"); aog.add_argument("--off", action="store_true"); aog.add_argument("--st", action="store_true")
    ao.set_defaults(f=cmd_adboff)                                                                       # 01/01r6 · #158: tắt thật ADB (MuMu)
    ml = s.add_parser("mumulock"); ml.add_argument("--fix", action="store_true"); ml.add_argument("--killvm", default=""); ml.set_defaults(f=cmd_mumulock)   # 10/12t
    gk = s.add_parser("gkfix"); gk.add_argument("names", nargs="*"); gk.add_argument("--all", action="store_true")
    gk.add_argument("--show", action="store_true")
    gk.set_defaults(f=cmd_gkfix)                                                                        # 10/12o: clone tab không làm sập MuMu A12
    for nm, fn in (("connect-all", cmd_connect_all), ("reap", cmd_reap), ("perms", cmd_perms), ("capacity", cmd_capacity), ("list", cmd_list),
                   ("memfix", cmd_noop), ("boost", cmd_noop), ("gpuinfo", cmd_noop)):
        s.add_parser(nm).set_defaults(f=fn)
    a = ap.parse_args()
    # EMU=none / MAY_CHINH=1: mọi lệnh đụng giả lập trả về ngay "không có giả lập", KHÔNG gọi chương trình giả lập nào
    _NO_EMU_OK = {"engine", "setconf", "capacity", "serverinfo", "probe", "memfix", "boost", "gpuinfo"}
    if (EMU == "none" or emu_none()) and a.c not in _NO_EMU_OK:
        print("không có giả lập (EMU=none)", flush=True)
        if a.c in ("list", "connect-all", "reap", "perms", "diag"): return      # chỉ đọc / dọn: không có gì để làm = xong
        sys.exit(3)                                                             # 05/12 (soát lỗi): lệnh tạo / xoá / bật… KHÔNG được báo thành công
    global PRIO
    PRIO = a.f in (cmd_create, cmd_wake, cmd_restart, cmd_waitboot, cmd_resize, cmd_reconfig, cmd_ramfix, cmd_renew, cmd_render, cmd_rootcfg, cmd_devset) \
        or (a.f in (cmd_rootfix, cmd_adboff) and not getattr(a, "all", False))   # khách / admin đang chờ (16/11e: + đổi chế độ vẽ, root theo app, root 1 máy · 01/01r6: adboff)
    a.f(a)

if __name__ == "__main__":
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    main()
