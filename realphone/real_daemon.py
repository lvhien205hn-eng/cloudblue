#!/usr/bin/env python3
# cb-gen: 2027010301 — SỐ ĐỜI của file (chỉ tăng). sua-tat-ca / cloudphoned KHÔNG cài file có số đời nhỏ hơn file đang chạy (chống tải nhầm bản cũ lên GitHub).
# cloudphoned.py — Chương trình nền: đọc đơn từ Supabase (cloud_phones) → gọi phonectl tạo/xoá/gia hạn máy.
# Cấu hình đọc từ ~/cloudphone.conf (KEY=VALUE), KHÔNG đưa khoá bí mật lên GitHub.
#   SUPABASE_URL=https://xxxx.supabase.co
#   SUPABASE_SERVICE_KEY=eyJ...            (service_role key — bí mật)
#   PUBLIC_BASE=https://xxxx.trycloudflare.com   (link ws-scrcpy ra internet)
# Chạy:  python3 ~/cloudphoned.py           (vòng lặp mỗi 15s)
import json, os, re, sys, time, subprocess, tempfile, urllib.request, urllib.parse, urllib.error, datetime, socket, shutil, threading, random
import hashlib, http.client, secrets, ssl, zlib

def _ssl_ca_extra():
    """28/11f · Windows cũ (10 1511 Lite): kho chứng chỉ gốc của Windows có thể thiếu → Python báo CERTIFICATE_VERIFY_FAILED khi gọi Supabase /
       tải từ GitHub. Nạp THÊM bộ chứng chỉ gốc Mozilla có sẵn trên máy (certifi / bản trong pip / CloudBlue PC) — chỉ thêm, không bớt."""
    if os.name != "nt" or getattr(ssl, "_cb_extra", None) is not None: return
    try:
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
GRACE_MIN = 30          # hết hạn quá 30 phút không gia hạn → xoá máy + dữ liệu

HOME = os.path.expanduser("~")
CONF = os.path.join(HOME, "cloudphone.conf")
PHONES_JSON = os.path.join(HOME, "redroid", "phones.json")
PHONECTL = os.path.join(HOME, "phonectl.py")
POLL = 15

def load_conf():
    c = {}
    try:
        for line in open(CONF, encoding="utf-8-sig", errors="replace"):      # 30/11e: file lưu có dấu BOM (Notepad / PowerShell) không còn làm mất khoá đầu tiên
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1); c[k.strip()] = v.strip()
    except FileNotFoundError:
        print("THIẾU file cấu hình:", CONF); sys.exit(1)
    for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY", "PUBLIC_BASE"):
        if not c.get(k): print("THIẾU", k, "trong", CONF); sys.exit(1)
    return c

CFG = load_conf()
def may_chinh(cfg=None):
    cfg = CFG if cfg is None else cfg
    return str(cfg.get("MAY_CHINH", "")).strip().lower() in ("1", "true", "yes", "on")
def emu_none(cfg=None):
    cfg = CFG if cfg is None else cfg
    return str(cfg.get("EMU", "")).strip().lower() == "none" or may_chinh(cfg)
MAY_CHINH = may_chinh(CFG)
EMU_NONE = emu_none(CFG)
SB = CFG["SUPABASE_URL"].rstrip("/")
KEY = CFG["SUPABASE_SERVICE_KEY"]
BASE = CFG["PUBLIC_BASE"].rstrip("/")
H = {"apikey": KEY, "Authorization": "Bearer " + KEY, "Content-Type": "application/json"}
NODE_ID = CFG.get("NODE_ID") or socket.gethostname()           # mỗi server 1 tên riêng
PRIMARY = CFG.get("PRIMARY", "1") == "1"     # server CHÍNH (máy đầu tiên). Server thêm sau: PRIMARY=0 (cloudphone-addnode.sh tự ghi)

# ---------- NHIỀU SERVER: mỗi đơn chỉ 1 server nhận, mỗi server chỉ lo máy của mình ----------
def mine(row):
    """Máy này thuộc server này? (máy cũ chưa ghi server → thuộc server chính)"""
    n = row.get("node")
    return n == NODE_ID or (not n and PRIMARY)

WIN = os.name == "nt"                       # máy chủ Windows (MEmu)
def _f(k, d):
    try: return float(CFG.get(k, d))
    except (TypeError, ValueError): return float(d)
_MUMU = (CFG.get("EMU") or "").strip().lower() == "mumu"   # MuMu (Android 12 / 7) chạy được máy to (tới 128GB · 72 nhân) → tính đủ RAM/CPU đã bán
MEMU_MAX_RAM, MEMU_MAX_CPU = _f("MEMU_MAX_RAM", 1024 if _MUMU else 16), _f("MEMU_MAX_CPU", 1024 if _MUMU else 8)
WIN_RESERVE = _f("WIN_RAM_RESERVE", 4)
MEMU_MAX_VMS = int(_f("MEMU_MAX_VMS", 0))      # Windows: giới hạn SỐ máy (0 = không giới hạn số máy, chỉ tính theo tổng nhân + RAM)
WIN_VCPU_OVER = _f("WIN_VCPU_OVER", 0.9)        # (chỉ dùng khi ghi rõ trong cloudphone.conf) tổng nhân ảo ≤ ×K số luồng thật
# 14/11 — TRẦN CỨNG mỗi máy chủ Windows (admin: "130 nhân máy không chịu nổi, cứ sập"): đã cấp tới 68 nhân hoặc 112GB RAM là NGỪNG
# nhận máy mới / nâng cấp. Không bán vượt ("buff"): máy NGỦ tính đủ RAM + nhân đã cấp, RAM bán không vượt RAM thật − WIN_RAM_RESERVE,
# nhân bán không vượt số luồng thật − CPU_KEEP. Máy đang có KHÔNG bị tắt bớt — chỉ ngừng nhận thêm tới khi xuống dưới trần.
# 16/11 — admin NÂNG TRẦN NHÂN: cấp tới 100 nhân mới ngừng (68 làm máy chủ còn nhiều RAM mà đã báo đầy, đơn bị hoàn tiền). Nhân bán
#   không vượt số luồng thật × CPU_SELL_X − CPU_KEEP (×2: máy 72 luồng → 140, trần 100 chặn trước; máy nhỏ vẫn giữ an toàn).
#   CPU thật nóng (TB 5 phút ≥ CPU_BUSY_PCT, 85%) vẫn ngừng nhận như cũ — chỗ chặn quá tải thật.
# Đổi trong cloudphone.conf: CAP_CPU=100 · CAP_RAM=112 (0 = bỏ trần, tính như trước 14/11) · CPU_SELL_X=2 · CPU_KEEP=4
CAP_CPU, CAP_RAM, CPU_KEEP = _f("CAP_CPU", 100), _f("CAP_RAM", 112), _f("CPU_KEEP", 4)
# 30/11b · TRẦN RAM TỰ THEO RAM THẬT CỦA MÁY: cloudphone.conf KHÔNG ghi CAP_RAM → trần = CAP_RAM_PCT % RAM thật (mặc định 87,5 %), không
# bao giờ thấp hơn mức cũ 112 GB: máy 128 GB → 112 GB như cũ · 160 GB → 140 GB · 256 GB → 224 GB (trước: máy nào cũng 112 GB). Có ghi
# CAP_RAM=<số> → dùng đúng số đó (0 = bỏ trần). Máy chủ vẫn chỉ nhận máy mới khi RAM thật còn trống — trần chỉ là mức chặn trên.
CAP_RAM_AUTO = str(CFG.get("CAP_RAM", "") or "").strip() == ""
CAP_RAM_PCT = _f("CAP_RAM_PCT", 87.5)

def cap_ram(t_r=None):
    """Trần RAM bán (GB) của máy chủ này. t_r = RAM thật (GB); không đưa → tự đọc."""
    if not CAP_RAM_AUTO: return CAP_RAM
    if t_r is None:
        try: t_r = meminfo()[0]
        except Exception: t_r = 0
    return max(CAP_RAM, float(int(round(t_r) * CAP_RAM_PCT / 100))) if t_r else CAP_RAM
CPU_SELL_X = max(0.5, min(3.0, _f("CPU_SELL_X", 2.0)))
# 16/11 — tạo máy mà phonectl báo HẾT CHỖ (RAM thật lúc tạo ít hơn số ước) → không hoàn tiền ngay: còn máy chủ khác đủ chỗ thì TRẢ ĐƠN
#   cho nó nhận; máy chủ này nghỉ nhận đơn mới + báo web hết chỗ FULL_COOL_S giây (đơn không quay lại đúng máy vừa hết chỗ).
FULL_COOL_S = max(60, int(_f("FULL_COOL_S", 300)))
# 16/11e: đơn ADMIN chọn đúng máy chủ này (web: "Máy chủ (admin chọn)") mà máy chủ này đã GẦN ĐẦY (% đầy như web hiện ≥ NEAR_PCT)
# → tự chuyển đơn sang máy chủ còn trống nhất (đúng bản Android, đang chạy, đủ chỗ, trống hơn ≥ NEAR_GAP điểm %). NEAR_PCT=0 = tắt.
NEAR_PCT = max(0.0, min(100.0, _f("NEAR_PCT", 80)))
NEAR_GAP = max(0.0, min(50.0, _f("NEAR_GAP", 5)))
_HANDED = {}                       # id đơn → lúc máy chủ này đã chuyển đi (đơn quay lại thì nhận, không chuyển vòng)
_FULL = {"until": 0.0}
# 16/11f: đơn tạo máy quá STUCK_MIN phút chưa lên → tự HUỶ + HOÀN TIỀN, báo khách tạo máy mới (hàm SQL cloudphone_timeout_stuck — v36;
#   có pg_cron thì Supabase tự quét mỗi phút, mọi máy chủ cũng gọi mỗi phút cho chắc). Đơn đổi Android (giữ hạn máy cũ) KHÔNG đụng.
#   Máy đang tạo dở của đơn đã huỷ: máy chủ tự xoá (máy CHƯA giao cho khách, chưa có dữ liệu khách). STUCK_MIN=0 = tắt.
STUCK_MIN = max(0.0, _f("STUCK_MIN", 30))
PREFER_S = max(0.0, _f("PREFER_S", 40))           # 28/11d: đơn mới / đổi Android / đổi máy chủ → máy chủ TRỐNG NHẤT nhận: máy chủ khác trống hơn mình
                                                 # ≥ NEAR_GAP % thì nhường nó nhận trong PREFER_S giây đầu (nó không nhận được → hết giờ mình nhận). 0 = tắt
SW_WAIT_MIN = max(0.0, _f("SWITCH_WAIT_MIN", 20))   # 28/11c: ĐỔI ANDROID mà mọi máy chủ đúng bản đang đầy → CHỜ có chỗ tối đa N phút (máy chủ nào trống
                                                   # trước nhận luôn) thay vì hoàn / tạo lại ngay (máy cũ đã xoá — tạo lại vào máy chủ đầy chỉ hỏng tiếp). < STUCK_MIN
# 16/11f: máy chủ đang có ≥ BOOT_MAX máy MỚI chưa lên, hoặc 1 máy mới chờ Android quá BOOT_SLOW_MIN phút → máy chủ đang quá tải tạo
#   máy: tạm KHÔNG nhận đơn mới + báo web hết chỗ (đơn sang máy chủ khác, khách không phải chờ 20–30 phút). Đơn admin chọn đúng máy
#   chủ này vẫn làm. BOOT_MAX=0 = tắt.
BOOT_MAX = max(0, int(_f("BOOT_MAX", 3)))
BOOT_SLOW_S = max(60.0, _f("BOOT_SLOW_MIN", 10) * 60)
BOOT_T = {}                        # tên máy MỚI → lúc bắt đầu chờ Android lên (chưa giao cho khách)
_busy_said = {"t": 0.0}
# 16/11g: máy chủ "ốm" — máy MỚI tạo ra mà không lên (tạo lỗi / chờ ~10 phút chưa lên / đơn tự huỷ ⏱) → tự NGỪNG nhận đơn mới
#   SICK_MIN phút (mỗi lần hỏng tính lại từ đầu) + báo web hết chỗ + nhắn admin. Trước: máy chủ hỏng mà đang trống thì giành đơn
#   TRƯỚC mọi máy chủ khác (ưu tiên máy chủ trống) → khách nào cũng chờ 30 phút rồi bị hoàn tiền. SICK_MIN=0 = tắt.
SICK_MIN = max(0.0, _f("SICK_MIN", 20))
_SICK = {"until": 0.0, "why": "", "said": 0.0, "rows": set()}
# 08/12e (chủ shop 08/12 20:42 "sv nào đã quá tải thì loại, chọn sv còn tốt để đưa khách vào"): máy chủ KHÔNG ỔN ĐỊNH → ngừng nhận máy MỚI
#   (báo web hết chỗ như CPU / VGA quá tải), đơn sang máy chủ khác. Trước: chia đơn chỉ nhìn % đã cấp + điểm lag → máy chủ VỪA SẬP (win1 08/12:
#   WHEA 0x124 lúc 19:54, 4 lần / 24 giờ) máy khách chưa bật lại xong nên CPU / RAM / VGA trông rảnh nhất → vẫn được xếp nhận đơn, khách mới
#   vào đúng máy chủ đang hỏng, chờ "máy chủ vừa khởi động lại" cả tiếng.
#   • "wave"   : đang bật lại hàng loạt ≥ WAVE_MIN máy sau khởi động (phonectl bootall) / Windows mới lên chưa quá BOOT_COOL_MIN phút
#   • "crash"  : lần tắt ngang gần nhất chưa quá CRASH_COOL_MIN phút
#   • "crash24": tắt ngang ≥ CRASH_N24_MAX lần trong 24 giờ (phần cứng chập chờn) — bớt dưới mức đó là tự nhận lại
#   Máy khách đang có vẫn chạy bình thường. 0 = tắt từng luật (cloudphone.conf).
BOOT_COOL_MIN = max(0.0, _f("BOOT_COOL_MIN", 15))
CRASH_COOL_MIN = max(0.0, _f("CRASH_COOL_MIN", 60))
CRASH_N24_MAX = max(0, int(_f("CRASH_N24_MAX", 3)))
WAVE_MIN = max(1, int(_f("WAVE_MIN", 3)))
# 09/12n (chủ 09/12 23:06 "khách báo lỗi hoài"): win6 khởi động lại máy khách 105 lần / 24 giờ (11 lần / giờ — giả lập lẫn quyền Admin →
#   máy không bật được, tự sửa bật lại mãi) mà vẫn nhận khách mới. • "rstorm": ≥ RS_STORM_1H lần khởi động lại máy khách trong 1 giờ qua
#   (sổ logs/restarts.jsonl) → ngừng nhận máy MỚI tới khi bớt. 0 = tắt.
RS_STORM_1H = max(0, int(_f("RS_STORM_1H", 8)))
_RS = {"val": None}
UNSTABLE_TXT = {"wave": "đang bật lại các máy sau khi khởi động lại", "crash": "vừa tắt ngang, đang hồi phục",
                "crash24": "tắt ngang nhiều lần trong 24 giờ", "rstorm": "khởi động lại máy khách liên tục (máy không lên)"}
# ---------- Máy NGỦ giữ bao nhiêu RAM (Windows) ----------
# Trước 13/11: mỗi máy ngủ giữ ĐỦ RAM đã cấp (máy 6GB giữ 6GB) trong khi máy đang chạy thật chỉ dùng ~3GB → win1 (14 máy,
# 9 máy ngủ) báo ĐẦY lúc RAM thật mới dùng 32%. Giờ máy ngủ giữ đúng phần RAM THẬT 1 máy đang chạy dùng (đo trên chính
# máy chủ này) → mọi máy ngủ cùng thức một lúc vẫn đủ RAM. RAM_OVER (dùng chung ×K) > 1 → giữ ít hơn K lần, bán được nhiều
# hơn nhưng nếu quá nhiều máy ngủ cùng thức thì RAM có thể thiếu (giả lập giật / không bật được). Thiếu dòng RAM_OVER → ×1.
RAM_RATIO_F = os.path.join(HOME, "redroid", "ram_ratio.json")   # cloudphoned ghi mỗi 30 giây · phonectl đọc (tạo / nâng máy)
RATIO_HOURS, RATIO_MIN_N, RATIO_FLOOR = 12, 6, 0.5   # mức cao nhất 12 giờ qua · giờ cần ≥ 6 lần đo (3 phút) · giữ tối thiểu 50%
_ram_rt = {"h": {}}       # {giờ: [tổng tỉ lệ, số lần đo]} — chỉ luồng báo cáo thay CẢ bảng (luồng nhận đơn đọc bảng cũ không lỗi)
def _rr_load():
    """Đọc lại số đo cũ: khởi động lại cloudphoned / Windows không mất (máy vừa bật lại chưa chạy game → đo thấp hơn thật)."""
    try:
        with open(RAM_RATIO_F, encoding="utf-8") as f: d = json.load(f)
        t_h = int(time.time() // 3600)
        _ram_rt["h"] = {int(k): [float(v[0]), int(v[1])] for k, v in (d.get("h") or {}).items() if int(k) > t_h - RATIO_HOURS}
    except Exception: pass
def ram_ratio(sample=None):
    """RAM THẬT 1 máy ĐANG CHẠY dùng ÷ RAM đã cấp cho nó: lấy giờ CAO NHẤT trong 12 giờ qua (TB từng giờ), kẹp 0,5–1.
       Chưa đo được (vừa cài, không máy nào chạy) → 1 = giữ đủ RAM đã cấp như cũ. Truyền sample = thêm 1 lần đo (luồng báo cáo)."""
    t_h = int(time.time() // 3600)
    if sample is not None:
        h = {k: list(v) for k, v in _ram_rt["h"].items() if k > t_h - RATIO_HOURS}
        s = h.setdefault(t_h, [0.0, 0]); s[0] += sample; s[1] += 1
        _ram_rt["h"] = h
    v = [x[0] / x[1] for k, x in _ram_rt["h"].items() if k > t_h - RATIO_HOURS and x[1] >= RATIO_MIN_N]
    return max(RATIO_FLOOR, min(1.0, max(v))) if v else 1.0
def sleep_reserve(st):
    """(GB RAM giữ cho máy NGỦ, GB RAM đã cấp của chúng, số máy ngủ). Khách mở máy là bật lại → phần giữ không bán cho máy mới."""
    zz = [min(float(p.get("ram", 0)), MEMU_MAX_RAM) for p in st if p.get("sleep") and p.get("hold")]
    return sum(zz) * ram_ratio() / WIN_RAM_OVER, sum(zz), len(zz)
def ram_sample(st, rn, ram_t, ram_avail):
    """Luồng báo cáo (30 giây/lần): đo (RAM thật đang dùng − phần của Windows WIN_RAM_RESERVE) ÷ RAM đã cấp của các máy ĐANG
       CHẠY (cần ≥ 8GB đang chạy cho số đo đáng tin)."""
    a_run = sum(min(float(p.get("ram", 0)), MEMU_MAX_RAM) for p in st
                if rn and p.get("name") in rn and not (p.get("sleep") and p.get("hold")))
    if a_run >= 8: ram_ratio(max(0.0, min(1.5, (ram_t - ram_avail - WIN_RESERVE) / a_run)))
def rr_write(st, a_ram, c_ram):
    """Ghi ram_ratio.json (30 giây/lần): phonectl đọc "factor" khi tạo / nâng máy (cùng mức với web + nhận đơn) · lệnh cập nhật
       đọc để in kết quả. Trả (GB giữ cho máy ngủ, GB đã cấp của chúng, số máy ngủ)."""
    zz, full, n = sleep_reserve(st); h = _ram_rt["h"]; t_h = int(time.time() // 3600)
    try:
        tmp = RAM_RATIO_F + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"t": time.time(), "factor": round(ram_ratio() / WIN_RAM_OVER, 4), "ratio": round(ram_ratio(), 3), "over": WIN_RAM_OVER,
                       "measured": any(k > t_h - RATIO_HOURS and v[1] >= RATIO_MIN_N for k, v in h.items()),
                       "sleeping": n, "sleep_gb": round(zz, 1), "sleep_full_gb": round(full, 1), "alloc_gb": round(a_ram, 1), "cap_gb": round(c_ram, 1),
                       "h": {str(k): [round(v[0], 6), v[1]] for k, v in h.items()}}, f)
        os.replace(tmp, RAM_RATIO_F)
    except Exception as e: print("lỗi ghi ram_ratio.json:", e)
    return zz, full, n
def want(row):
    """RAM/CPU THẬT sẽ cấp cho đơn: Windows/MEmu tối đa 16GB · 16 nhân mỗi máy (gói to hơn vẫn nhận, chạy mức tối đa)."""
    r, c = float(row.get("ram") or 0), float(row.get("cpu") or 0)
    return (min(r, MEMU_MAX_RAM), min(c, MEMU_MAX_CPU)) if WIN else (r, c)
def caps_stop(a_r, a_c, c_r, c_c, why):
    """28/11h · sức chứa BÁN từ sức chứa thật + lý do ngừng nhận (win_caps full=True): CPU nóng → hết chỗ nhân · RAM chính đầy / ổ đầy → hết
       chỗ RAM · card đồ hoạ / VRAM quá tải, đủ số máy → hết chỗ cả hai (đơn mới sang máy chủ khác). Máy đang có vẫn chạy bình thường."""
    if "cpu" in why or "cpu1" in why: c_c = a_c
    if "ram" in why or "disk" in why: c_r = a_r
    if any(w in why for w in ("gpu", "gpu_stuck", "gpu_hot", "vram", "vms")): c_r, c_c = a_r, a_c
    return c_r, c_c
def win_caps(st, full=False):
    """Windows: sức chứa theo RAM TRỐNG THẬT (máy ảo đang chạy đã trừ sẵn) chứ không cộng dồn cấu hình;
       CPU dùng chung (72 luồng) → chỉ ngừng khi CPU thật đã nóng. Trả (đã cấp RAM, đã cấp CPU, trần RAM, trần CPU).
       28/11h: full=True → (đã cấp RAM, đã cấp CPU, sức chứa THẬT RAM, sức chứa THẬT CPU, [lý do ngừng nhận]) — sức chứa thật theo RAM CHÍNH
       + luồng của MỌI CPU, không kéo về "đã cấp" khi ngừng nhận vì card / ổ / CPU nóng (web hiện đúng, lý do ngừng báo riêng)."""
    a_r = sum(min(float(p.get("ram", 0)), MEMU_MAX_RAM) for p in st); a_c = sum(min(float(p.get("cpu", 0)), MEMU_MAX_CPU) for p in st)
    t_r, av_r = meminfo(); cpu_t = cpu_threads()
    hot = bool(t_r) and 100 * (1 - av_r / t_r) >= RAM_BUSY   # RAM THẬT đã đầy (chưa tính phần giữ cho máy ngủ)
    av_r -= sleep_reserve(st)[0]                              # máy NGỦ bật lại khi khách mở → chừa RAM thật của chúng, không bán
    c_r = a_r + max(0.0, av_r - WIN_RESERVE - 1)             # −1GB: khớp phonectl create (máy mới cần thêm 1GB) → web / nhận đơn / tạo máy cùng một mức, không nhận rồi hoàn tiền
    c_c = a_c + cpu_t * CPU_OVER
    if CAP_CPU > 0:                                          # 16/11: trần cứng 100 nhân (không vượt luồng thật × 2 − 4)
        lim = min(CAP_CPU, max(1.0, cpu_t * CPU_SELL_X - CPU_KEEP))
        c_c = max(a_c, min(c_c, lim))
    else:
        c_c = max(a_c, min(c_c, cpu_t * WIN_VCPU_OVER))      # TỰ GIỚI HẠN: tổng nhân ảo không vượt số luồng thật
    cap_r = cap_ram(t_r)                                     # 30/11b: tự theo RAM thật của máy (máy 160 GB → 140 GB), không còn cứng 112 GB
    if cap_r > 0:                                            # 14/11: trần RAM (không vượt RAM thật − phần của Windows)
        c_r = max(a_r, min(c_r, cap_r, (t_r - WIN_RESERVE) if t_r else cap_r))
    why = []                                                 # lý do NGỪNG NHẬN máy mới (sức chứa thật vẫn giữ để báo web)
    if (cpu_avg5() or 0) >= CPU_BUSY: why.append("cpu")      # CPU thật nóng
    elif (cpu_hot5() or 0) >= CPU_HOT: why.append("cpu1")     # 28/11h: TB cả máy chưa nóng nhưng 1 nhóm CPU (1 CPU) đã gần đầy
    if hot: why.append("ram")                                # RAM chính đã đầy
    if disk_full(): why.append("disk")
    g = gpu_busy()
    if g: why.append(g)                                      # card đồ hoạ / VRAM quá tải → hết chỗ, đơn mới sang máy chủ khác
    if gpu_hot(): why.append("gpu_hot")                      # 06/12c: card quá nóng → ngừng nhận máy mới (máy đang chạy giữ nguyên)
    if MEMU_MAX_VMS > 0 and len(st) >= MEMU_MAX_VMS: why.append("vms")   # đủ số máy tối đa → báo HẾT CHỖ, web ngừng bán
    if full: return a_r, a_c, c_r, c_c, why
    return (a_r, a_c) + caps_stop(a_r, a_c, c_r, c_c, why)

def local_load():
    """(phần trăm đã cấp, còn RAM, còn CPU) của server này theo ngưỡng LIMIT_PCT."""
    try: st = json.load(open(PHONES_JSON)).get("phones", [])
    except Exception: st = []
    gl = (gpu_avg5()[0] or 0) / 100                     # card đồ hoạ bận → nhường máy chủ card rảnh hơn nhận trước
    if WIN:
        a_r, a_c, c_r, c_c = win_caps(st)
        # 16/11: độ bận tính cả NHÂN đã cấp → máy chủ còn trống nhiều (RAM lẫn nhân) nhận đơn trước, máy sắp đầy chờ thêm vài giây
        return max(a_r / max(c_r, 1), a_c / max(c_c, 1), (cpu_avg5() or 0) / 100, gl), sell_cap(a_r, c_r) - a_r, sell_cap(a_c, c_c) - a_c
    ram_t = meminfo()[0]; cpu_t = cpu_threads()
    a_r = sum(float(p.get("ram", 0)) for p in st); a_c = sum(float(p.get("cpu", 0)) for p in st)
    c_r, c_c = ram_t * LIMIT_PCT / 100 * RAM_OVER, cpu_t * CPU_OVER
    busy = (cpu_avg5() or 0) >= CPU_BUSY
    if busy: c_c = a_c                                  # CPU thật đã nóng → coi như hết chỗ CPU
    t_r, av_r = meminfo()
    if t_r and 100 * (1 - av_r / t_r) >= RAM_BUSY: c_r = a_r          # RAM thật đã đầy → coi như hết chỗ RAM
    if disk_full(): c_r = a_r                                           # ổ cứng sắp đầy → không nhận máy mới
    if gpu_busy() or gpu_hot(): c_r, c_c = a_r, a_c                     # card đồ hoạ / VRAM quá tải hoặc quá nóng → không nhận máy mới
    return max(a_r / max(c_r, 1), (cpu_avg5() or 0) / 100, gl), c_r - a_r, c_c - a_c

def age_s(row):
    try: return (now() - parse_dt(row.get("created_at"))).total_seconds()
    except Exception: return 999

_en = {"t": 0, "v": True}
def node_enabled():
    """Admin bấm "Ngừng nhận máy" cho server này → không nhận đơn mới (máy đang chạy vẫn chạy)."""
    if time.time() - _en["t"] > 30:
        try:
            r = sb("GET", f"cloud_nodes?id=eq.{urllib.parse.quote(NODE_ID)}&select=enabled") or []
            _en["v"] = bool(r[0].get("enabled", True)) if r else True
        except Exception: pass
        _en["t"] = time.time()
    return _en["v"]

# ---------- LOẠI GIẢ LẬP + BẢN ANDROID của máy chủ này (LDPlayer 9 = Android 9 · MuMu/MEmu = Android 12, 7) ----------
_eng = {"emu": "", "androids": [], "none": False, "missing": [], "t": 0.0, "bad": 0}
ENG_POKE_F = os.path.join(HOME, "logs", "doc-lai-may-mau.txt")   # 24/11b: phonectl mktpl / lệnh A vừa tạo máy mẫu → ghi file này → đọc lại NGAY
ENG_RETRY_S = 15            # lúc bật mà đọc ra "không bản nào" → đọc lại 1 lần sau 15 giây
_eng_lk = threading.Lock()           # 10/12z: 1 lượt đọc máy mẫu / lúc (luồng nền của báo cáo + vòng chính lúc bật)
def engine(refresh=False):
    """none = THẤY giả lập mà KHÔNG bản Android nào tạo được (VD MuMu thiếu máy mẫu tpl_a12 / tpl_a15) → không nhận đơn nào.
       13/11: trước đây danh sách rỗng bị hiểu là "nhận mọi bản" + web coi là máy chủ Android 9 → win5 (MuMu) hiện thành LD9,
       giành đơn Android 9 rồi tạo lỗi, hoàn tiền. refresh: luồng báo cáo đọc lại định kỳ (tạo máy mẫu xong là bán lại, khỏi khởi động lại)."""
    if refresh or not _eng["emu"]:
        with _eng_lk:
            if refresh or not _eng["emu"]:
                first = not _eng["emu"]
                _engine_read()
                if first and _eng.get("none"):       # 13/11 win5: giả lập đang NHÂN BẢN máy mẫu → đọc danh sách thiếu đúng lúc đó → đọc lại
                    time.sleep(ENG_RETRY_S); _engine_read()
    return _eng
_eng_th = [None]
def _eng_bg():
    """10/12z: đọc lại máy mẫu ở LUỒNG RIÊNG. Trước báo cáo 30 giây / lần tự gọi `phonectl engine` (chờ tới 5 phút khi MuMu chậm / kẹt khoá)
       → web quá 3 phút không nghe tin → khách thấy "Bảo trì" / "Máy chủ tạm offline", thử lại mãi dù máy chủ vẫn chạy (10/12 win91)."""
    th = _eng_th[0]
    if th is not None and th.is_alive(): return
    def run():
        try: engine(refresh=True)
        except Exception as e: print("lỗi đọc máy mẫu:", e)
    _eng_th[0] = threading.Thread(target=run, daemon=True); _eng_th[0].start()
def _engine_read():
    if emu_none():
        _eng.update(emu="none", androids=[], none=True, missing=[], t=time.time(), bad=0)
        return
    try:
        r = phonectl(["engine"]); j = json.loads((r.stdout or "").strip().splitlines()[-1])
        av = [str(x) for x in j.get("androids") or []]
        if _eng["emu"] and not _eng.get("none") and set(av) < set(_eng["androids"]):
            # ÍT bản hơn lần trước: có thể chỉ đọc thiếu 1 lúc (giả lập đang nhân bản máy mẫu để tạo máy khách) → giữ kết quả cũ,
            # ~1 phút sau đọc lại; 3 lần liền vẫn thiếu mới tin (bớt bản / báo thiếu máy mẫu)
            _eng["bad"] = _eng.get("bad", 0) + 1
            if _eng["bad"] < 3: _eng["t"] = time.time() - 540; return
        _eng.update(emu=j.get("emu") or "", androids=av, none=bool(j.get("found")) and not av,
                    missing=[str(x) for x in j.get("missing_tpl") or []], t=time.time(), bad=0)
    except Exception:
        if not _eng["emu"]:
            _eng.update(emu=CFG.get("EMU", "") or "", androids=[x.strip() for x in (CFG.get("ANDROIDS") or "").split(",") if x.strip()],
                        t=time.time())
        else: _eng["t"] = time.time()                # đọc lại lỗi → giữ kết quả cũ, lần sau thử lại
def eng_due(t_now=None):
    """24/11b · đến lúc đọc lại máy mẫu chưa (báo cáo 30 giây / lần gọi). Vừa tạo máy mẫu (doc-lai-may-mau.txt mới hơn lần đọc trước) → đọc
       NGAY (web bán thêm bản đó sau ≤ 30 giây — trước đây chờ tới 10 phút) · còn thiếu máy mẫu → 2 phút / lần (tạo tay trong giả lập cũng
       bán sau ≤ 2 phút) · đủ máy mẫu → 10 phút / lần."""
    t_now = time.time() if t_now is None else t_now
    last = float(_eng.get("t") or 0)
    try:
        if os.path.getmtime(ENG_POKE_F) > last: return True
    except OSError: pass
    return t_now - last > (120 if (_eng.get("none") or _eng.get("missing")) else 600)
# Bản Android bán ở máy chủ RIÊNG (LDPlayer 9 · MEmu 7/12 · MuMu 12/15…). Máy chủ chính KHÔNG được nhận các bản này nếu nó
# không bán — trước đây thiếu "15" → máy chủ chính (LDPlayer, Android 9) giành đơn Android 15 rồi tạo nhầm Android 9.
KNOWN_ANDROIDS = ("7", "9", "12", "13", "14", "15", "16")
def android_ok(row):
    """Đơn này đúng bản Android máy chủ này bán? (đơn cũ không ghi bản / máy chủ chưa khai báo → nhận như cũ)"""
    if emu_none(): return False             # EMU=none / MAY_CHINH=1: chỉ máy thật, không nhận đơn máy ảo
    e = engine()
    if e.get("none") or e.get("emu") == "none": return False          # có giả lập mà không bản nào tạo được (thiếu máy mẫu) → không nhận đơn nào
    av = e["androids"]
    if not av: return True
    v = str(row.get("android") or "").strip()
    return (not v) or v in av or (v not in KNOWN_ANDROIDS and PRIMARY)   # bản lạ (đơn cũ 11…) → máy chủ chính lo

# ---------- các máy chủ KHÁC (đọc bảng cloud_nodes 30 giây/lần) → máy chủ chính biết lúc nào nên hoàn tiền ----------
_nodes = {"t": 0, "rows": []}
def live_nodes():
    """Máy chủ đang bật nhận đơn và vừa báo cáo trong 3 phút gần nhất."""
    if time.time() - _nodes["t"] > 30:
        cols = "id,enabled,updated_at,cap_ram,alloc_ram,cap_cpu,alloc_cpu"
        try: _nodes["rows"] = sb("GET", f"cloud_nodes?select={cols},engine,androids,lag:metrics->lag_pen") or []
        except urllib.error.HTTPError as e:
            if e.code == 400:                                 # web chưa chạy SQL v20 (chưa có cột engine/androids)
                try: _nodes["rows"] = sb("GET", f"cloud_nodes?select={cols}") or []
                except Exception: pass
        except Exception: pass
        _nodes["t"] = time.time()
    out = []
    for r in _nodes["rows"]:
        try:
            if r.get("enabled") is False or (now() - parse_dt(r.get("updated_at"))).total_seconds() > 180: continue
            out.append(r)
        except Exception: pass
    return out
def node_sells(r, v):
    av = [x.strip() for x in str(r.get("androids") or "").split(",") if x.strip()] or ["9"]   # máy chủ cũ chưa khai báo = Android 9
    return v in av
def others_for(row):
    """(còn máy chủ KHÁC đang chạy bán đúng bản Android của đơn?, trong đó có máy còn đủ chỗ cho đơn?)"""
    v = str(row.get("android") or "").strip() or "9"; wr, wc = want(row); live = room = False
    av = row.get("avoid_node")                       # 28/11d (SQL v67): khách đổi máy chủ → máy chủ cũ không tính
    for r in live_nodes():
        if r.get("id") == NODE_ID or (av and r.get("id") == av) or not node_sells(r, v): continue
        live = True
        try:
            if float(r.get("cap_ram") or 0) - float(r.get("alloc_ram") or 0) + 0.01 >= wr and \
               float(r.get("cap_cpu") or 0) - float(r.get("alloc_cpu") or 0) + 0.01 >= wc: room = True
        except (TypeError, ValueError): pass
    return live, room
_sw_said = {}
def sw_waiting(row, live=None):
    """28/11c (user 28/11 10:03): đơn ĐỔI ANDROID (máy cũ đã xoá) mà chưa máy chủ nào còn chỗ → GIỮ đơn chờ (không hoàn / tạo lại ngay), mọi
       máy chủ vẫn quét đơn mỗi vài giây — máy chủ nào trống ra trước (máy khác hết hạn / máy mới tạo xong / tự nhận máy lại) thì nhận và tạo luôn.
       Quá SW_WAIT_MIN phút mà vẫn không có chỗ → như cũ (hoàn / web tự tạo lại). Không máy chủ nào đang chạy bán bản đó → như cũ (không chờ)."""
    if not row.get("replaces") or SW_WAIT_MIN <= 0 or age_s(row) >= SW_WAIT_MIN * 60: return False
    if live is None: live = others_for(row)[0]
    if not (live or (android_ok(row) and row.get("avoid_node") != NODE_ID) or sw_hope(row)): return False
    rid = str(row.get("id") or "")
    if time.time() - _sw_said.get(rid, 0) > 300:
        _sw_said[rid] = time.time()
        if len(_sw_said) > 500: _sw_said.clear()
        print(f"[đổi Android] máy mới {rid[:8]}: các máy chủ Android {str(row.get('android') or '?')} đang đầy / bận → GIỮ ĐƠN chờ có chỗ "
              f"(tối đa {SW_WAIT_MIN:g} phút, đã {age_s(row) / 60:.0f} phút) — máy chủ nào trống trước nhận luôn", flush=True)
    return True

def sw_hope(row):
    """28/11c: còn máy chủ bán đúng bản Android của đơn vừa báo cáo (≤ 3 phút) — KỂ CẢ máy đang "Ngừng nhận máy": tự ngừng vì đầy thì tự nhận
       lại khi bớt đầy, máy giữ máy cũ của khách thì nhận lại đơn đổi Android ngay (own_switch) → đáng chờ, chưa nên hoàn / tạo lại."""
    v = str(row.get("android") or "").strip() or "9"; av = row.get("avoid_node")
    live_nodes()                                     # làm mới bảng cloud_nodes (30 giây / lần)
    for r in list(_nodes["rows"]):
        try:
            if av and r.get("id") == av: continue        # 28/11d: khách đổi máy chủ → máy chủ cũ không tính
            if node_sells(r, v) and (now() - parse_dt(r.get("updated_at"))).total_seconds() <= 180: return True
        except Exception: pass
    return False

_own_sw = {}
def own_switch(row):
    """28/11c: đơn ĐỔI ANDROID mà máy CŨ nằm ở chính máy chủ này → máy cũ đã xoá nên chỗ của nó trống ra: máy chủ đang "Ngừng nhận máy"
       (admin / tự ngừng vì đầy) vẫn nhận lại đơn này (tải không tăng). Đọc 1 lần / 2 phút / đơn."""
    old, rid = row.get("replaces"), str(row.get("id") or "")
    if not old or not rid: return False
    c = _own_sw.get(rid)
    if not c or time.time() - c[1] > 120:
        try: o = (sb("GET", f"cloud_phones?id=eq.{old}&select=node") or [{}])[0]
        except Exception: o = {}
        if len(_own_sw) > 500: _own_sw.clear()
        c = _own_sw[rid] = (o.get("node"), time.time())
    return c[0] == NODE_ID

def refund_unserved(row):
    """Máy chủ chính: đơn chưa ai nhận → chỉ hoàn tiền khi chắc chắn không máy chủ nào nhận được.
       Còn máy chủ khác đúng bản Android, đang chạy, còn chỗ (có thể đang bận tạo máy khác) → chờ nó tới 10 phút."""
    age = age_s(row); v = str(row.get("android") or "").strip() or "9"
    live, room = others_for(row)
    if sw_waiting(row, live): return                    # 28/11c: đổi Android → giữ đơn chờ có chỗ
    if age < (600 if room else 90 if android_ok(row) else 120): return
    if room:
        msg = f"Máy chủ Android {v} chưa nhận đơn — đã hoàn tiền, thử lại sau"
        why = "máy chủ đúng bản còn chỗ nhưng 10 phút không nhận đơn (kiểm tra cloudphoned trên máy đó)"
    elif android_ok(row) or live:
        msg = "Máy chủ đã đầy, chưa tạo được máy"; why = f"mọi máy chủ Android {v} đều đã đầy"
    else:
        msg = f"Máy chủ Android {v} đang bảo trì — đã hoàn tiền, thử lại sau"; why = f"không máy chủ Android {v} nào đang chạy"
    refund(row, msg); notify(f"⚠️ <b>Đơn Android {v} bị hoàn tiền</b>: {why}.")

# 28/11f (user 28/11 14:10 "phân tích sao vào các máy chủ nào đang vắng để giảm bị lag"): chọn máy chủ cho đơn mới theo % ĐẦY + ĐIỂM LAG.
#   Điểm lag (0–40, máy chủ tự tính, báo lên web ở metrics.lag_pen): Windows cũ không có WGC (bản < 1903, VD 10 1511 → hình phải nén trong
#   Android → chậm, lag) +LAG_OLDWIN (25) · CPU thật TB 5 phút > 50% → +0,6 mỗi % · card đồ hoạ > 60% → +0,5 mỗi %. Máy chủ đầy 40% mà
#   lag 25 điểm xếp sau máy chủ đầy 60% không lag. Chỉ đổi THỨ TỰ nhận đơn — sức chứa / tự ngừng nhận máy / % trên web giữ như cũ.
WGC_MIN_BUILD = 18362
LAG_OLDWIN = max(0.0, min(40.0, _f("LAG_OLDWIN", 25)))
def win_build():
    if not WIN: return None
    try: return int(sys.getwindowsversion().build)
    except Exception: return None
def lag_pen():
    pen = 0.0; b = win_build()
    if b and b < WGC_MIN_BUILD: pen += LAG_OLDWIN
    try:
        c = cpu_avg5()
        if c is not None and c > 50: pen += (c - 50) * 0.6
        g = gpu_avg5()[0]
        if g is not None and g > 60: pen += (g - 60) * 0.5
    except Exception: pass
    return round(min(40.0, pen), 1)
def node_lag(r):
    try: return max(0.0, min(40.0, float(r.get("lag") or 0)))
    except (TypeError, ValueError): return 0.0

def node_pct(r):
    """% đầy của 1 máy chủ khác (dòng cloud_nodes) — cùng cách web tính: max(RAM đã cấp ÷ sức chứa, nhân đã cấp ÷ sức chứa)."""
    try:
        cr, ar = float(r.get("cap_ram") or 0), float(r.get("alloc_ram") or 0)
        cc, ac = float(r.get("cap_cpu") or 0), float(r.get("alloc_cpu") or 0)
    except (TypeError, ValueError):
        return 100.0
    return 100 * max(ar / cr if cr > 0 else 1.0, ac / cc if cc > 0 else 1.0)

def my_pct():
    """% đầy của CHÍNH máy chủ này (như web hiện): đã cấp ÷ sức chứa thật. Vừa hết chỗ lúc tạo máy → 100."""
    if time.time() < _FULL["until"]: return 100.0
    try: st = json.load(open(PHONES_JSON)).get("phones", [])
    except Exception: st = []
    if WIN:
        a_r, a_c, c_r, c_c = win_caps(st)
        return 100 * max(a_r / c_r if c_r > 0 else 1.0, a_c / c_c if c_c > 0 else 1.0)
    return 100 * local_load()[0]

_seen_t = {}
def better_node(row, me=None):
    """28/11d (user 28/11 11:07 + 11:10): còn máy chủ KHÁC (không phải máy chủ khách muốn tránh) đang chạy, đang nhận máy, bán đúng bản Android,
       đủ chỗ cho đơn và TRỐNG HƠN máy này ≥ NEAR_GAP % → (tên, %) của máy trống nhất; không → None. Dùng để tự chia đơn về máy chủ trống nhất."""
    v = str(row.get("android") or "").strip() or "9"; wr, wc = want(row); av = row.get("avoid_node")
    me = (my_pct() if me is None else me) + lag_pen(); best = None        # 28/11f: % đầy + điểm lag (máy chủ dễ lag nhường máy chủ mượt)
    for r in live_nodes():
        if r.get("id") == NODE_ID or (av and r.get("id") == av) or not node_sells(r, v): continue
        try:
            room = float(r.get("cap_ram") or 0) - float(r.get("alloc_ram") or 0) + 0.01 >= wr and \
                   float(r.get("cap_cpu") or 0) - float(r.get("alloc_cpu") or 0) + 0.01 >= wc
        except (TypeError, ValueError):
            room = False
        if not room: continue
        p = node_pct(r) + node_lag(r)
        if p <= me - NEAR_GAP and (best is None or p < best[1]): best = (str(r.get("id")), p)
    return best

def prefer_other(row):
    """True = máy chủ này nên NHƯỜNG đơn chưa ai nhận cho máy chủ trống hơn (trong PREFER_S giây kể từ lúc máy này thấy đơn lần đầu)."""
    if PREFER_S <= 0: return False
    rid = str(row.get("id") or "")
    t0 = _seen_t.setdefault(rid, time.time())
    if len(_seen_t) > 2000:
        for k in [k for k, t in list(_seen_t.items()) if time.time() - t > 3600]: _seen_t.pop(k, None)
    if time.time() - t0 >= PREFER_S: return False
    return better_node(row) is not None

def handover(row):
    """16/11e: đơn ADMIN chọn máy chủ này (node = máy này, chưa tạo máy) mà máy chủ này GẦN ĐẦY → chuyển sang máy chủ còn trống nhất.
       True = đã chuyển (máy này không làm đơn đó). Không có máy chủ nào trống hơn → giữ, làm như admin chọn."""
    if NEAR_PCT <= 0 or row.get("status") != "pending" or row.get("container") or row.get("replaces"): return False
    rid = str(row.get("id") or "")
    if not rid or rid in _HANDED: return False      # đơn máy này đã chuyển đi rồi quay lại → nhận luôn (không chuyển vòng)
    if phone_state(cname(row)): return False        # máy của đơn đã có trên máy chủ này (lần tạo trước dở dang) → làm tiếp ở đây
    if not node_enabled(): return False             # 16/11h: máy chủ đang "Ngừng nhận máy" → admin cố ý tạo máy THỬ ở đây (SQL v37) → giữ
    uw = unstable_why(); me = 100.0 if uw else my_pct()   # 08/12e: máy chủ không ổn định → coi như đầy, chuyển đơn admin chọn sang máy chủ ổn định
    if me < NEAR_PCT: return False
    v = str(row.get("android") or "").strip() or "9"; wr, wc = want(row); best = None
    for r in live_nodes():
        if r.get("id") == NODE_ID or not node_sells(r, v): continue
        try:
            room = float(r.get("cap_ram") or 0) - float(r.get("alloc_ram") or 0) + 0.01 >= wr and \
                   float(r.get("cap_cpu") or 0) - float(r.get("alloc_cpu") or 0) + 0.01 >= wc
        except (TypeError, ValueError):
            room = False
        if not room: continue
        p = node_pct(r) + node_lag(r)                                   # 28/11f: tính cả điểm lag
        if p <= me + lag_pen() - NEAR_GAP and (best is None or p < best[0]): best = (p, str(r.get("id")))
    if not best: return False
    _HANDED[rid] = time.time()
    try:
        got = sb("PATCH", f"cloud_phones?id=eq.{rid}&node=eq.{urllib.parse.quote(NODE_ID, safe='')}&status=eq.pending&container=is.null",
                 {"node": best[1]}, {"Prefer": "return=representation"})
    except Exception as e:
        print("lỗi chuyển đơn sang máy chủ trống hơn:", e); return False
    if not got: return True                         # đơn vừa đổi (máy chủ khác nhận / bị huỷ) → lượt sau đọc lại rồi mới quyết
    print(f"[chuyển] đơn {rid[:8]}: {NODE_ID} " + (f"{UNSTABLE_TXT.get(uw, uw)}" if uw else f"gần đầy ({me:.0f}%)") + f" → {best[1]} ({best[0]:.0f}%) còn trống nhất")
    return True

def bootall_wave(t_now=None):
    """08/12e: phonectl bootall đang bật lại HÀNG LOẠT (≥ WAVE_MIN máy) — file redroid/bootall.json ghi mỗi giây khi đợt bật còn chạy.
       Bảng gọi bootall mỗi phút để cứu 1–2 máy tắt ngoài ý muốn → đợt nhỏ đó không tính (không phải cả máy chủ đang hồi phục)."""
    try:
        with open(os.path.join(HOME, "redroid", "bootall.json"), encoding="utf-8") as fh: d = json.load(fh)
        t = time.time() if t_now is None else float(t_now)
        return t - float(d.get("t") or 0) <= 45 and int(d.get("total") or 0) >= WAVE_MIN and bool(d.get("left"))
    except (OSError, ValueError, TypeError, AttributeError):
        return False

def unstable_why(t_now=None, cr=None, boot=None, wave=None, rs=None):
    """08/12e: máy chủ đang KHÔNG ỔN ĐỊNH? → "wave" / "crash" / "crash24"; ổn → "". Chỉ đọc số đã có (nhật ký tắt ngang quét 10 phút / lần ở
       luồng báo cáo) — nhận đơn gọi mỗi vài giây nên không chạy PowerShell ở đây. cr / boot / wave: bộ thử truyền thẳng."""
    t = time.time() if t_now is None else float(t_now)
    if cr is None: cr = (_CRASH.get("val") if "_CRASH" in globals() else None) or {}
    if wave is None: wave = bootall_wave(t)
    if wave: return "wave"
    if boot is None:
        boot = cr.get("boot")
        if not boot and WIN and "_win_boot_epoch" in globals(): boot = _win_boot_epoch()
    try:
        if BOOT_COOL_MIN > 0 and boot and 0 <= t - float(boot) < BOOT_COOL_MIN * 60: return "wave"
    except (TypeError, ValueError): pass
    try:
        lt = float(cr.get("last_t") or 0)
        if CRASH_COOL_MIN > 0 and lt > 0 and 0 <= t - lt < CRASH_COOL_MIN * 60: return "crash"
    except (TypeError, ValueError): pass
    try:
        if CRASH_N24_MAX > 0 and int(cr.get("n24") or 0) >= CRASH_N24_MAX: return "crash24"
    except (TypeError, ValueError): pass
    if rs is None: rs = _RS.get("val") or {}
    try:                                             # 09/12n: chỉ tính lần TỰ khởi động lại (không tính khách bấm) và ≥ 3 máy khác nhau
        if RS_STORM_1H > 0 and int(rs.get("n1a") or 0) >= RS_STORM_1H and int(rs.get("m1a") or 0) >= 3: return "rstorm"
    except (TypeError, ValueError, AttributeError): pass
    return ""

def unstable_txt():
    w = unstable_why()
    return f"máy chủ {UNSTABLE_TXT.get(w, w)}" if w else ""

def busy_boot():
    """16/11f: máy chủ này đang quá tải TẠO MÁY? → lý do (chuỗi); không → ''. (Xem BOOT_MAX / BOOT_SLOW_MIN ở trên.)"""
    if BOOT_MAX <= 0: return ""
    t_now = time.time(); ts = list(BOOT_T.values())
    slow = [t for t in ts if t_now - t > BOOT_SLOW_S]
    if slow: return f"1 máy mới chờ Android lên đã {(t_now - min(slow)) / 60:.0f} phút"
    if len(ts) >= BOOT_MAX: return f"{len(ts)} máy mới đang khởi động"
    return ""

def mark_sick(why):
    """16/11g: máy mới không lên → ngừng nhận đơn mới SICK_MIN phút (xem trên). Nhắn admin tối đa 10 phút / lần."""
    if SICK_MIN <= 0: return
    _SICK["until"] = max(_SICK["until"], time.time() + SICK_MIN * 60); _SICK["why"] = why
    print(f"[ốm] {why} → tạm ngừng nhận đơn mới {SICK_MIN:g} phút (đơn sang máy chủ khác)")
    if time.time() - _SICK["said"] > 600:
        _SICK["said"] = time.time()
        notify(f"⚠️ <b>{NODE_ID}</b>: {why} → tự ngừng nhận đơn mới {SICK_MIN:g} phút (đơn sang máy chủ khác). "
               f"Lặp lại nhiều lần thì kiểm máy chủ này (lệnh A) hoặc bấm \"Ngừng nhận máy\" trên web.")

def sick_why():
    """16/11g: đang trong thời gian ngừng nhận đơn vì máy mới không lên → lý do; không → ''."""
    return _SICK["why"] if time.time() < _SICK["until"] else ""

def still_pending(pid):
    """16/11f: đơn còn đang chờ tạo (chưa bị huỷ / hoàn tiền / tự huỷ vì quá STUCK_MIN phút)? Lỗi mạng → coi như còn (không xoá nhầm)."""
    try:
        rows = sb("GET", f"cloud_phones?id=eq.{pid}&select=status")
        return not rows or rows[0].get("status") == "pending"
    except Exception:
        return True

def drop_vm(name, why):
    """16/11f: xoá máy ảo VỪA TẠO của đơn đã bị huỷ / hoàn tiền trong lúc tạo (máy chưa giao cho khách — chưa có dữ liệu khách)."""
    BOOT_T.pop(name, None)
    if not phone_state(name): return
    print(f"   ✗ {name}: {why} → xoá máy vừa tạo (chưa giao cho khách)")
    try:
        r = phonectl(["delete", name])
        if r.returncode != 0: print("   lỗi xoá máy:", ((r.stdout or "") + (r.stderr or "")).strip()[-200:])
    except Exception as e: print("   lỗi xoá máy:", e)

_stuck = {"next": 0.0, "del": {}}
def stuck_sweep():
    """16/11f: gọi hàm SQL v36 — đơn tạo máy quá STUCK_MIN phút chưa lên → huỷ + hoàn tiền + báo khách tạo máy mới."""
    if STUCK_MIN <= 0 or time.time() < _stuck["next"]: return
    try:
        n = sb("POST", "rpc/cloudphone_timeout_stuck", {"p_min": int(round(STUCK_MIN))})
    except urllib.error.HTTPError as e:
        if e.code == 404:                      # web chưa chạy SQL v36 → 30 phút sau hỏi lại (chạy SQL xong là tự dùng, khỏi khởi động lại)
            _stuck["next"] = time.time() + 1800
            print("   (chưa có hàm SQL cloudphone_timeout_stuck — chạy SQL v36 trên Supabase để tự huỷ + hoàn tiền đơn treo)")
            return
        raise
    if isinstance(n, int) and n > 0:
        print(f"[⏱ quá {STUCK_MIN:g} phút] {n} đơn tạo máy chưa lên → đã tự huỷ + hoàn tiền, báo khách tạo máy mới")
        notify(f"⏱ <b>{n} đơn ĐT đám mây</b> tạo quá {STUCK_MIN:g} phút chưa lên → đã tự huỷ + hoàn tiền, khách được báo tạo máy mới "
               f"(máy chủ gọi: {NODE_ID}).")

def stuck_cleanup():
    """16/11f: đơn của máy chủ này đã tự huỷ (⏱) mà máy ảo tạo dở vẫn còn → xoá (máy chưa giao cho khách)."""
    if STUCK_MIN <= 0: return
    rows = sb("GET", f"cloud_phones?node=eq.{urllib.parse.quote(NODE_ID, safe='')}&status=eq.error"
                     f"&error=like.{urllib.parse.quote('⏱*', safe='*')}&select=id,container,updated_at&order=updated_at.desc&limit=50") or []
    for row in rows:
        try: fresh = (now() - parse_dt(row.get("updated_at"))).total_seconds() < SICK_MIN * 60 + 120
        except Exception: fresh = False
        if fresh and row.get("id") not in _SICK["rows"]:              # 16/11g: đơn ở máy chủ này vừa tự huỷ vì máy không lên → ốm
            _SICK["rows"].add(row.get("id")); mark_sick(f"đơn {str(row.get('id'))[:8]} tạo quá {STUCK_MIN:g} phút không lên (đã tự huỷ + hoàn tiền)")
        name = row.get("container") or cname(row)
        if name in BOOTING or not phone_state(name): continue          # đang chờ lên → luồng chờ tự xoá
        k = _stuck["del"].get(name, 0)
        if time.time() < k: continue
        _stuck["del"][name] = time.time() + 600                          # xoá lỗi → 10 phút sau thử lại
        drop_vm(name, "đơn đã tự huỷ vì tạo quá lâu")

def _stuck_loop():
    time.sleep(20)
    while True:
        if _ng["park"]: time.sleep(30); continue        # 30/11e: máy đỗ (trùng tên máy chủ) không huỷ / hoàn đơn của máy chủ thật
        try: stuck_sweep()
        except Exception as e: print("lỗi quét đơn tạo máy treo:", e)
        try: stuck_cleanup()
        except Exception as e: print("lỗi dọn máy của đơn đã tự huỷ:", e)
        time.sleep(60)

def fill_after(row):
    """09/12n: % đầy của máy chủ này NẾU nhận thêm đơn row (cùng cách tính % đầy với web / tự ngừng). Không đọc được → None."""
    if not WIN: return None
    try:
        st = json.load(open(PHONES_JSON)).get("phones", [])
        a_r, a_c, c_r, c_c = win_caps(st, full=True)[:4]      # sức chứa THẬT — cùng cách tính fill_pct gửi web / tự ngừng
        wr, wc = want(row)
        return 100 * max((a_r + wr) / c_r if c_r > 0 else 1.0, (a_c + wc) / c_c if c_c > 0 else 1.0)
    except Exception:
        return None

_ap_said = {"t": 0.0}
def ap_block(row, fa=None):
    """09/12n: True = nhận đơn row thì máy chủ vượt ngưỡng tự ngừng (settings.node_autopause_pct) → không nhận, để máy chủ khác nhận.
       Ngưỡng 0 (tắt tự ngừng) → không chặn. fa: bộ thử truyền thẳng % đầy sau khi nhận."""
    try: pct = float(ap_cfg()[0])
    except Exception: return False
    if pct <= 0: return False
    if fa is None: fa = fill_after(row)
    if fa is None or fa < pct: return False
    if time.time() - _ap_said["t"] > 120:
        _ap_said["t"] = time.time()
        print(f"[tự ngừng] nhận đơn {str(row.get('id') or '')[:8]} thì đầy {fa:.0f}% ≥ ngưỡng {pct:g}% → nhường máy chủ khác", flush=True)
    return True

def claim(row):
    """Giành đơn mới cho server này. Server còn trống nhiều nhận trước; không đủ chỗ thì nhường server khác.
    Trả về True nếu server này được làm đơn đó."""
    n = row.get("node")
    if n:                                           # đã có server nhận rồi (admin chọn / máy chủ khác)
        if n != NODE_ID: return False
        if row.get("real_device"): return REAL_ON   # 28/11e (SQL v70): máy thật cắm ở máy chủ này → không chuyển đi đâu được
        if emu_none(): return False                 # EMU=none: không bán máy ảo (kể cả đơn chỉ định node này)
        return not handover(row)                    # 16/11e: admin chọn máy chủ này mà nó gần đầy → chuyển sang máy chủ trống nhất
    if emu_none(): return False                     # EMU=none: chỉ nhận đơn máy thật đã ghi node này
    if row.get("avoid_node") and row.get("avoid_node") == NODE_ID:   # 28/11d (SQL v67): khách ĐỔI MÁY CHỦ → máy mới phải sang máy chủ khác
        if PRIMARY: refund_unserved(row)
        return False
    if not node_enabled():                           # 09/12n (chủ 09/12 23:06 "máy đã ngưng nhận mà khách đổi Android / máy chủ vẫn nhảy vào"):
        if PRIMARY: refund_unserved(row)             #   đang ngừng nhận máy (admin / tự ngừng vì đầy) → KHÔNG nhận đơn nào, kể cả đơn đổi Android
        return False                                 #   của máy cũ nằm ở chính nó (28/11c own_switch đã bỏ) — đơn sang máy chủ đang nhận
    if ap_block(row):                                # 09/12n: nhận đơn này là vượt ngưỡng TỰ NGỪNG (admin đặt, VD 80%) → máy chủ sẽ tự ngừng ngay sau
        if PRIMARY: refund_unserved(row)             #   khi khách vào (09/12: khách đổi máy chủ 22:23 vào win6, 22:24 win6 tự ngừng vì 87.9%) → nhường
        return False
    if time.time() < _FULL["until"]:                 # 16/11: vừa tạo máy báo HẾT CHỖ → nghỉ nhận đơn ít phút, nhường máy chủ khác
        if PRIMARY: refund_unserved(row)
        return False
    if not android_ok(row):                          # đơn Android 12/7 → máy chủ MuMu/MEmu; Android 9 → máy chủ LDPlayer
        if PRIMARY: refund_unserved(row)
        return False
    why = busy_boot() or sick_why() or unstable_txt()   # 08/12e: + máy chủ vừa sập / đang bật lại hàng loạt / sập nhiều lần → nhường máy chủ ổn định
                                                     # 16/11f: đang quá tải tạo máy / 16/11g: máy mới không lên → nhường máy chủ khác (khách khỏi chờ 20–30 phút)
    if why:
        if time.time() - _busy_said["t"] > 60:
            print(f"[bận] {why} → tạm không nhận đơn mới, nhường máy chủ khác"); _busy_said["t"] = time.time()
        if PRIMARY: refund_unserved(row)
        return False
    load, fr, fc = local_load(); age = age_s(row)
    wr, wc = want(row)
    if wr > fr + 0.01 or wc > fc + 0.01:             # máy này hết chỗ → nhường máy chủ khác
        if PRIMARY: refund_unserved(row)
        return False
    if age < load * 5: return False                 # server đang bận hơn chờ thêm vài giây để server trống hơn nhận trước
    if prefer_other(row): return False              # 28/11d: có máy chủ trống hơn hẳn → nhường nó nhận (tự chia đều, khách không chọn máy chủ)
    try:
        got = sb("PATCH", f"cloud_phones?id=eq.{row['id']}&node=is.null&status=eq.pending",
                 {"node": NODE_ID}, {"Prefer": "return=representation"})
    except Exception as e:
        print("lỗi nhận đơn:", e); return False
    return bool(got)

def adopt_old():
    """Server chính: ghi tên server cho các máy cũ chưa có (để chia đơn đúng khi có nhiều server)."""
    if not PRIMARY: return
    try:
        for row in sb("GET", "cloud_phones?node=is.null&status=in.(active,expired,creating)&select=id,container") or []:
            if row.get("container") and phone_state(row["container"]): patch(row["id"], {"node": NODE_ID})
    except Exception as e: print("lỗi ghi server cho máy cũ:", e)
NOTIFY_URL = CFG.get("NOTIFY_URL", "https://cloudblue.vn/api/notify-admin")   # tên miền chính (www.cloudblue.vn chuyển về đây) → gọi thẳng, không qua chuyển hướng
def _lim():
    try: return max(50, min(100, int(CFG.get("LIMIT_PCT", "95"))))
    except ValueError: return 95
LIMIT_PCT = _lim()                 # ngưỡng nhận đơn (% RAM/CPU máy chủ). Đổi: LIMIT_PCT=90 trong ~/cloudphone.conf
try: CPU_OVER = max(1.0, min(10.0, float(CFG.get("CPU_OVER", "4"))))     # CPU dùng chung: cấp vượt số nhân thật tối đa ×4
except ValueError: CPU_OVER = 4.0
try: CPU_BUSY = max(30, min(100, int(CFG.get("CPU_BUSY_PCT", "85"))))   # CPU thật ≥ 85% (TB 5 phút) → ngừng nhận máy mới
except ValueError: CPU_BUSY = 85
try: RAM_OVER = max(1.0, min(4.0, float(CFG.get("RAM_OVER", "2"))))     # RAM dùng chung: cấp vượt tối đa ×2
except ValueError: RAM_OVER = 2.0
try: WIN_RAM_OVER = max(1.0, min(4.0, float(CFG.get("RAM_OVER", "1"))))   # Windows: máy NGỦ giữ RAM thật ÷ ×K — thiếu dòng RAM_OVER → ×1 (an toàn)
except ValueError: WIN_RAM_OVER = 1.0
try: RAM_BUSY = max(30, min(98, int(CFG.get("RAM_BUSY_PCT", "85"))))   # RAM thật ≥ 85% → ngừng nhận máy mới
except ValueError: RAM_BUSY = 85
try: DISK_BUSY = max(50, min(98, int(CFG.get("DISK_BUSY_PCT", "90"))))  # ổ cứng ≥ 90% → ngừng nhận máy mới
except ValueError: DISK_BUSY = 90
try: FULL_PCT = max(50.0, min(100.0, float(CFG.get("FULL_PCT", "100"))))  # Windows: đã cấp tới N% sức chứa → NGỪNG nhận máy mới. 14/11: trần cứng
except ValueError: FULL_PCT = 100.0                                         #   68 nhân / 112GB đã là điểm ngừng → mặc định 100% (13/11 là 95%)
def sell_cap(a, c, pct=None):
    """Sức chứa BÁN = pct % (mặc định FULL_PCT) sức chứa thật, không thấp hơn phần đã cấp (máy đang có vẫn chạy bình thường).
       Báo lên web đúng số này → web, nâng cấp, chia đơn đều ngừng ở 95%; % đầy THẬT báo riêng trong metrics (fill_pct)."""
    return max(a, c * (FULL_PCT if pct is None else pct) / 100)
def _busy_pct(k, d, lo, hi):
    """Ngưỡng % trong cloudphone.conf — 0 = tắt kiểm tra này."""
    try: v = int(float(CFG.get(k, d)))
    except (TypeError, ValueError): v = d
    return 0 if v <= 0 else max(lo, min(hi, v))
GPU_BUSY = _busy_pct("GPU_BUSY_PCT", 85, 30, 100)    # card đồ hoạ dùng ≥ 85% (TB 5 phút) → ngừng nhận máy mới, đơn sang máy chủ khác
VRAM_BUSY = _busy_pct("VRAM_BUSY_PCT", 90, 50, 99)   # bộ nhớ card (VRAM) ≥ 90% (TB 5 phút) → ngừng nhận máy mới — từ 03/12h: chỉ khi card cũng đang bận (xem dưới)
# 03/12h · VRAM "ĐẦY" CHO CHUẨN (chủ shop 03/12: "nhiều máy chưa đầy vram mà cứ báo đầy làm máy bị ngừng nhận đơn"). Số VRAM card báo trên Windows gồm
#   cả phần các máy đang nghỉ giữ làm bộ đệm — Windows tự dọn khi máy khác cần — nên KHÔNG tỉ lệ với số máy (đo 03/12: máy chủ 8 máy báo 93%, máy chủ
#   17 máy chỉ 65%). VRAM 90–96% mà card còn rảnh không phải hết chỗ. Từ bản này chỉ ngừng nhận khi:
#     • VRAM (TB 5 phút) ≥ VRAM_FULL_PCT (97) — hết thật, hoặc
#     • VRAM ≥ VRAM_BUSY_PCT (90) VÀ card đang bận ≥ VRAM_GPU_PCT (60%) — vừa chật bộ nhớ vừa đang phải làm nhiều.
#   Card bận ≥ GPU_BUSY_PCT (85%) thì ngừng như cũ. VRAM_GPU_PCT=0 = luật cũ (VRAM ≥ VRAM_BUSY_PCT là ngừng).
VRAM_GPU = _busy_pct("VRAM_GPU_PCT", 60, 10, 100)
VRAM_FULL = _busy_pct("VRAM_FULL_PCT", 97, 60, 100)
def gpu_why(u, v):
    """Hàm thuần (bộ thử gọi thẳng): % card TB 5 phút, % VRAM TB 5 phút → "gpu" / "vram" / "" (vẫn nhận máy)."""
    if GPU_BUSY and u is not None and u >= GPU_BUSY: return "gpu"
    if VRAM_BUSY and v is not None:
        if VRAM_FULL and v >= max(VRAM_FULL, VRAM_BUSY): return "vram"
        if v >= VRAM_BUSY and (not VRAM_GPU or (u is not None and u >= VRAM_GPU)): return "vram"
    return ""
_gpu_hist = []                                       # (giờ, % card cao nhất, % VRAM cao nhất) — đo mỗi 30 giây ở luồng báo cáo
def gpu_avg5(sample=None):
    """(% card đồ hoạ TB ~5 phút, % VRAM TB ~5 phút) — máy nhiều card lấy card cao nhất; chưa đo được → None.
       Truyền sample (kết quả gpus()) để thêm 1 lần đo; không truyền thì chỉ đọc số đã đo (không gọi nvidia-smi)."""
    t = time.time()
    if sample is not None:                           # chỉ luồng báo cáo ghi / bỏ số cũ (luồng nhận đơn chỉ đọc bản chụp)
        u = [g["util"] for g in sample if g.get("util") is not None]
        v = [100 * g["mem_used"] / g["mem_total"] for g in sample if g.get("mem_used") is not None and g.get("mem_total")]
        if u or v: _gpu_hist.append((t, max(u) if u else None, max(v) if v else None))
        while _gpu_hist and t - _gpu_hist[0][0] > 300: _gpu_hist.pop(0)
    h = [x for x in list(_gpu_hist) if t - x[0] <= 300]   # luồng báo cáo dừng → số cũ hết hạn sau 5 phút
    us = [x[1] for x in h if x[1] is not None]; vs = [x[2] for x in h if x[2] is not None]
    return (round(sum(us) / len(us), 1) if us else None), (round(sum(vs) / len(vs), 1) if vs else None)
def gpu_busy():
    """Card đồ hoạ quá tải → "gpu" (dùng ≥ GPU_BUSY_PCT) / "vram" (VRAM ≥ VRAM_BUSY_PCT) / "" (bình thường)."""
    u, v = gpu_avg5()
    return gpu_why(u, v)

# 06/12c · CARD ĐỒ HOẠ QUÁ NÓNG (đo thật 06/12 Server 10: GTX 1080 93°C, hạ xung 582/1961 MHz ở 34% tải → Windows tự khởi động lại):
#   Bám nhiệt độ cao nhất các card, lấy TB ~2 phút (đo mỗi 30 giây ở luồng báo cáo).
#   Trễ hồi 8°C: đã "nóng" (TB ≥ GPU_HOT) thì chỉ hết nóng khi TB < GPU_HOT − 8 (tránh bật / tắt liên tục quanh ngưỡng).
#   Tắt kiểm tra: GPU_HOT_C=0 trong cloudphone.conf.
GPU_HOT = _busy_pct("GPU_HOT_C", 88, 70, 100)        # nhiệt độ card ≥ 88°C (TB ~2 phút) → tạm ngừng nhận máy mới + báo Telegram
GPU_HOT_GAP = 8                                      # trễ hồi (°C): hết nóng khi TB < GPU_HOT − 8
_gpu_thist = []                                      # (giờ, nhiệt độ cao nhất các card °C) — đo mỗi 30 giây ở luồng báo cáo
_gpu_hot_st = {"hot": False}                         # trạng thái nóng hiện tại (có trễ hồi)
def gpu_hot_next(temp, was_hot, lim=None, gap=GPU_HOT_GAP):
    """Hàm thuần (bộ thử gọi thẳng): nhiệt độ TB 2 phút + trạng thái trước → card có đang quá nóng không (trễ hồi gap °C)."""
    th = GPU_HOT if lim is None else lim
    if not th or temp is None: return False
    return (temp >= th - gap) if was_hot else (temp >= th)
def gpu_temp5(sample=None):
    """Nhiệt độ card đồ hoạ cao nhất, TB ~2 phút (°C); chưa đo được → None.
       Truyền sample (kết quả gpus()) để ghi 1 lần đo + cập nhật trạng thái quá nóng (có trễ hồi)."""
    t = time.time()
    if sample is not None:                           # chỉ luồng báo cáo ghi / bỏ số cũ (luồng nhận đơn chỉ đọc bản chụp)
        ts = [g["temp"] for g in sample if g.get("temp") is not None]
        if ts: _gpu_thist.append((t, max(ts)))
        while _gpu_thist and t - _gpu_thist[0][0] > 120: _gpu_thist.pop(0)
    h = [x[1] for x in list(_gpu_thist) if t - x[0] <= 120]   # luồng báo cáo dừng → số cũ hết hạn sau 2 phút
    avg = round(sum(h) / len(h), 1) if h else None
    _gpu_hot_st["hot"] = gpu_hot_next(avg, _gpu_hot_st["hot"])
    return avg
def gpu_hot():
    """Card đồ hoạ đang quá nóng (TB ~2 phút ≥ GPU_HOT, có trễ hồi GPU_HOT − 8) → True / False."""
    if not GPU_HOT: return False
    if gpu_temp5() is None: return False
    return bool(_gpu_hot_st["hot"])
def disk_full():
    try:
        d = shutil.disk_usage(os.path.join(HOME, "redroid")); return 100 * d.used / d.total >= DISK_BUSY or d.free < 15 * 1073741824
    except Exception: return False
_cpu_hist = []
def cpu_avg5(sample=None):
    """% CPU thật trung bình ~5 phút (ghi ra file cho phonectl đọc)."""
    if sample is not None:
        _cpu_hist.append((time.time(), sample))
        while _cpu_hist and time.time() - _cpu_hist[0][0] > 300: _cpu_hist.pop(0)
    if not _cpu_hist: return None
    v = round(sum(x for _, x in _cpu_hist) / len(_cpu_hist), 1)
    try:
        with open(os.path.join(HOME, "redroid", "cpu_now.json"), "w") as f: json.dump({"avg5": v, "ts": time.time()}, f)
    except Exception: pass
    return v
DATA_ROOT = os.path.join(HOME, "redroid")

# 28/11f · ĐỒNG HỒ MÁY CHỦ LỆCH (user 28/11 14:03: Server 8 điều khiển được mà web báo "Mất kết nối" 5–6 phút): đo lệch theo giờ Supabase
#   (header Date của mỗi lần gọi nhanh < 2 giây, lấy trung vị 15 lần gần nhất) → now() tự bù (đơn / hạn / máy chủ khác tính đúng giờ thật);
#   lệch ≥ 60 giây → Windows tự đồng bộ giờ (w32tm), mạng chặn NTP mà còn lệch ≥ 120 giây → tự chỉnh giờ theo Supabase. CLOCK_FIX=0 = chỉ bù, không chỉnh.
_CLK = {"off": 0.0, "s": [], "fix_t": 0.0, "set_t": 0.0, "said": 0.0, "last": ""}
def _clk_sample(r, t0, t1):
    try:
        d = r.headers.get("Date")
        if not d or t1 - t0 > 2.0: return
        import email.utils
        srv = email.utils.parsedate_to_datetime(d).timestamp() + 0.5          # Date làm tròn xuống giây → +0,5 giây
        _CLK["s"].append((t0 + t1) / 2 - srv)
        if len(_CLK["s"]) > 15: del _CLK["s"][0]
        if len(_CLK["s"]) >= 3:
            v = sorted(_CLK["s"])[len(_CLK["s"]) // 2]
            _CLK["off"] = v if abs(v) >= 3 else 0.0
    except Exception: pass
def clock_off():
    """Số giây đồng hồ máy chủ này lệch so với giờ thật (Supabase): + = chạy nhanh, − = chạy chậm. 0 = đúng (lệch < 3 giây)."""
    return _CLK["off"]

def sb(method, path, body=None, extra=None):
    url = SB + "/rest/v1/" + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={**H, **(extra or {})})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read().decode()
        _clk_sample(r, t0, time.time())
    if threading.current_thread() is threading.main_thread():
        _loop_t[0] = max(_loop_t[0], time.time())     # 14/11: vòng nhận đơn vẫn đang nhích (nhiều máy → 1 lượt dài) → không báo "đứng" nhầm
    return json.loads(t) if t else None

def get_pending(status):
    return sb("GET", f"cloud_phones?status=eq.{status}&select=*&order=created_at.asc") or []

def _q_mine():
    """02/01r6: lọc « máy của server này » ngay trong câu hỏi gửi Supabase. Trước đây cứ 15 giây mỗi server tải về TẤT CẢ máy của mọi server
       (200 KB một lần × 17 server ≈ 18 GB mỗi ngày, 70% băng thông Supabase) rồi mới bỏ phần không phải của mình."""
    n = "%22" + urllib.parse.quote(NODE_ID, safe="") + "%22"
    return f"&or=(node.eq.{n},node.is.null)" if PRIMARY else f"&node=eq.{urllib.parse.quote(NODE_ID, safe='')}"

def get_renew():
    return sb("GET", "cloud_phones?pending_renew_days=gt.0&status=in.(active,expired)" + _q_mine() + "&select=*") or []

def get_upgrade():
    return sb("GET", "cloud_phones?or=(pending_ram.not.is.null,pending_cpu.not.is.null)&status=eq.active&select=*") or []

def do_upgrade(row):
    """Khách đã trả tiền nâng RAM/CPU → cấp thêm cho máy (không khởi động lại)."""
    if row.get("real_device"): return patch(row["id"], {"pending_ram": None, "pending_cpu": None})   # máy thật không nâng được
    name = row.get("container") or cname(row)
    if mv_busy(name): return                                   # 27/11n: đang chuyển máy chủ → nâng ở máy chủ mới
    ram = int(row.get("pending_ram") or row["ram"]); cpu = int(row.get("pending_cpu") or row["cpu"])
    print(f"[nâng cấp] {name} → {ram}GB · {cpu} nhân")
    r = phonectl(["resize", name, "--ram", str(ram), "--cpu", str(cpu)])
    if r.returncode == 0:
        patch(row["id"], {"ram": ram, "cpu": cpu, "pending_ram": None, "pending_cpu": None})
        notify(f"⬆️ Máy <b>{row.get('name') or name}</b> đã nâng lên {ram}GB RAM · {cpu} nhân.")
    else:
        print("lỗi nâng cấp:", (r.stdout or "")[-300:], (r.stderr or "")[-300:])

def get_live():
    return sb("GET", "cloud_phones?status=in.(active,expired)" + _q_mine() + "&select=*") or []

_dup_note = {}; _dup_said = {}; _ghost_said = {}
LIVE_ST = "pending,creating,active,expired,cancelling"          # trạng thái "còn sống" — giống chỉ mục chặn trùng của SQL v23

def _phones_reg():
    """Danh sách máy khách phonectl đang giữ trên máy chủ này {tên: máy} · đọc lỗi → None (khi đó KHÔNG tự sửa gì)."""
    try:
        with open(PHONES_JSON, encoding="utf-8") as f: st = json.load(f)
        return {p["name"]: p for p in st.get("phones", []) if p.get("name")}
    except Exception:
        return None

def _ghost_fix(pid, fields):
    """Giao máy bị cơ sở dữ liệu từ chối (409: dòng KHÁC trên máy chủ này đang giữ cùng cổng / tên máy ảo — SQL v23 chặn 2 khách 1 máy).
       Xem từng dòng đang giữ:
         • máy ảo của dòng đó CÒN trên máy chủ này nhưng ở cổng khác → web ghi cổng cũ → ghi lại đúng cổng;
         • máy ảo của dòng đó KHÔNG còn trên máy chủ này ("máy ma": đã bị xoá trước đây mà web không biết, MuMu cấp lại số cổng
           cho máy mới) → bỏ số cổng của dòng đó (KHÔNG xoá, KHÔNG đụng tiền, khách đó vẫn thấy máy như cũ) + báo admin xử lý;
         • máy ảo còn và đúng cổng đó (2 đơn cùng 1 máy thật) → không tự sửa, để admin xem.
       Trả True nếu đã gỡ được ít nhất 1 dòng → giao lại ngay."""
    port, cont = fields.get("port"), fields.get("container")
    reg = _phones_reg()
    if reg is None or not cont or cont not in reg: return False        # chưa chắc danh sách máy trên máy chủ → không đoán
    conds = []
    try:
        if port: conds.append(f"port.eq.{int(port)}")
    except (TypeError, ValueError): pass
    conds.append("container.eq." + urllib.parse.quote(str(cont), safe=""))
    try:
        rows = sb("GET", f"cloud_phones?node=eq.{urllib.parse.quote(NODE_ID, safe='')}&status=in.({LIVE_ST})&id=neq.{pid}"
                         f"&or=({','.join(conds)})&select=id,name,status,container,port") or []
    except Exception as e:
        print("   lỗi đọc dòng đang giữ máy:", e); return False
    fixed = False
    for r in rows:
        c = r.get("container") or ""; ps = reg.get(c) if c else None; tag = f"{r.get('name') or c or '?'} (đơn {str(r['id'])[:8]}, {r.get('status')})"
        try:
            if c == cont:
                continue                                                # 2 dòng cùng tên máy ảo → admin xem
            if ps:
                real = int(ps.get("port") or 0)
                if port and real and real != int(port) and int(r.get("port") or 0) == int(port):
                    sb("PATCH", f"cloud_phones?id=eq.{r['id']}&node=eq.{urllib.parse.quote(NODE_ID, safe='')}",
                       {"port": real, "stream_url": stream_url(real), "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}, {"Prefer": "return=minimal"})
                    print(f"   🩹 {tag}: web ghi cổng cũ {port} → sửa đúng cổng {real}"); fixed = True
                continue                                                # máy thật đúng cổng → không tự sửa
            sb("PATCH", f"cloud_phones?id=eq.{r['id']}&node=eq.{urllib.parse.quote(NODE_ID, safe='')}",
               {"port": None, "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}, {"Prefer": "return=minimal"})
            print(f"   🧹 máy ma {tag}: máy ảo {c or '?'} không còn trên {NODE_ID} → bỏ số cổng {r.get('port')} để giao máy mới")
            fixed = True
            if not _ghost_said.get(r["id"]):
                _ghost_said[r["id"]] = time.time()
                try: notify(f"🧹 <b>{NODE_ID}</b>: máy <b>{r.get('name') or c}</b> (đơn {str(r['id'])[:8]}, {r.get('status')}) KHÔNG còn máy ảo trên máy chủ"
                            f" nhưng web vẫn giữ cổng {r.get('port')} → đã bỏ số cổng để giao máy mới. Khách máy đó cần <b>làm lại máy hoặc hoàn tiền</b>.")
                except Exception: pass
        except Exception as e:
            print(f"   lỗi gỡ {tag}:", e)
    return fixed

def utc_iso():
    """09/12n: giờ ghi lên web PHẢI kèm múi giờ. datetime.now() trên Windows là giờ VN không kèm múi → Supabase hiểu là UTC → cột updated_at
       lệch +7 giờ (đo 09/12: máy đổi máy chủ ghi 22:39 UTC lúc thật là 15:39) → luật tự dọn "máy cũ kẹt quá 10 phút", "lỗi quá 30 phút"
       chạy trễ 7 giờ, máy đã huỷ nằm chiếm chỗ trên máy chủ. Giờ: luôn ghi giờ UTC có múi."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def patch(pid, fields):
    fields["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        sb("PATCH", f"cloud_phones?id=eq.{pid}", fields, {"Prefer": "return=minimal"})
    except urllib.error.HTTPError as e:
        if e.code == 409 and ("port" in fields or "container" in fields):
            # SQL v23: 2 máy khách còn sống KHÔNG được chung 1 máy ảo / 1 cổng → cơ sở dữ liệu từ chối. Thường là "máy ma" (máy cũ đã bị xoá
            # trên máy chủ mà web vẫn ghi đang sống, MuMu cấp lại đúng số cổng đó cho máy mới) → tự gỡ rồi giao lại ngay.
            try:
                if _ghost_fix(pid, fields):
                    sb("PATCH", f"cloud_phones?id=eq.{pid}", fields, {"Prefer": "return=minimal"})
                    print(f"   ✓ đã gỡ dòng đang giữ máy — giao lại đơn {str(pid)[:8]} được")
                    _dup_note.pop(pid, None); _dup_said.pop(pid, None)
                    return
            except urllib.error.HTTPError as e2:
                if e2.code != 409: raise
            except Exception as e2:
                print("   lỗi tự gỡ máy ma:", e2)
            msg = f"TRÙNG MÁY: đơn {str(pid)[:8]} → {fields.get('container')} cổng {fields.get('port')} đang ghi cho máy khách KHÁC — chưa giao"
            if time.time() - _dup_said.get(pid, 0) > 60:              # in 1 lần / phút / đơn (trước: 3 giây / lần → đầy nhật ký)
                _dup_said[pid] = time.time(); print("   ⚠", msg)
            if time.time() - _dup_note.get(pid, 0) > 3600:
                _dup_note[pid] = time.time()
                try: notify(f"⚠️ <b>{NODE_ID}</b>: {msg}. Kiểm tra trang admin (2 đơn cùng 1 máy ảo).")
                except Exception: pass
        raise

# Hạn chờ từng lệnh phonectl (giây). Trước 13/11 KHÔNG có hạn → 1 lệnh treo (giả lập / adb không trả lời) làm vòng nhận đơn đứng
# MÃI: luồng báo cáo vẫn báo "còn sống" 30 phút nên web vẫn chia đơn cho máy chủ này, mà máy chủ không nhận, không làm gì.
# Quá hạn → tắt riêng lệnh đó (mã 124), máy chủ chạy tiếp. Hạn rộng hơn hẳn thời gian thật (tạo máy MuMu nhân bản vài phút…).
PCTL_T = {"connect-all": 300, "perms": 300, "list": 120, "show": 120, "hide": 120, "capacity": 120, "engine": 300, "memfix": 600,
          "idle": 900, "preinstall": 1800, "stop": 600, "start": 900, "waitboot": 1200, "renew": 1200, "delete": 1200,
          "resize": 1800, "create": 2400, "disk": 600,
          "moveout": 3600, "moveset": 3600, "movedrop": 1200, "moveback": 1200, "moveabort": 1200, "movefin": 120, "movesize": 120}   # 27/11n: chuyển máy
PCTL_T_DEF = 1800
_pc_main = {"args": None, "t": 0.0, "to": 0}     # lệnh phonectl mà VÒNG NHẬN ĐƠN đang chờ → luồng tự kiểm biết nó đứng vì đâu

def _run_tf(cmd, timeout):
    """Chạy 1 lệnh, kết quả ghi ra FILE tạm (KHÔNG dùng pipe — cùng cách phonectl.run): pipe mà bị chương trình con (adb server,
       giả lập…) giữ đầu ghi thì Python chờ MÃI, kể cả khi đã quá giờ. Quá giờ → tắt RIÊNG chương trình đó (không tắt cả cây:
       giả lập / adb server của khách có thể là "con" của nó). Trả về (mã, out, err, quá_giờ)."""
    with tempfile.TemporaryFile() as fo, tempfile.TemporaryFile() as fe:
        try: p = subprocess.Popen(cmd, stdout=fo, stderr=fe, stdin=subprocess.DEVNULL)
        except Exception as e: return 127, "", str(e), False
        hung = False
        try: code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            hung = True
            try: p.kill()
            except Exception: pass
            try: p.wait(timeout=10)
            except Exception: pass
            code = 124
        fo.seek(0); fe.seek(0)
        dec = lambda b: b.decode("utf-8", "replace").replace("\r\n", "\n")
        return code, dec(fo.read()), dec(fe.read()), hung

def _dur(sec):
    sec = int(sec)
    return f"{sec // 60} phút" if sec >= 120 else f"{sec} giây"

def phonectl(args, timeout=None):
    args = [str(x) for x in args]
    to = int(timeout or PCTL_T.get(args[0] if args else "", PCTL_T_DEF))
    main = threading.current_thread() is threading.main_thread()
    if main: _pc_main.update(args=args[:2], t=time.time(), to=to)
    cmd = ["python3", PHONECTL] + args
    try:
        code, out, err, hung = _run_tf(cmd, to)
        if hung:
            msg = f"lệnh phonectl {' '.join(args[:2])} treo quá {_dur(to)} → đã tắt riêng lệnh đó, máy chủ chạy tiếp"
            err = (err.rstrip() + "\n" if err.strip() else "") + msg
            ts_note(msg, key="pctl_" + (args[0] if args else ""), every=1800)     # 14/11: không nhắn Telegram (tin rác)
        return subprocess.CompletedProcess(cmd, code, out, err)
    finally:
        if main:
            _pc_main.update(args=None, t=0.0, to=0)
            _loop_t[0] = max(_loop_t[0], time.time())     # xong 1 lệnh = vòng nhận đơn vẫn đang nhích

def phone_state(name):
    try:
        st = json.load(open(PHONES_JSON))
        return next((p for p in st.get("phones", []) if p["name"] == name), None)
    except Exception:
        return None

def stream_url(port):
    # Phải có tham số ws= thì trang điều khiển mới hiện hình (thiếu → màn đen)
    q = urllib.parse.quote
    udid = f"127.0.0.1:{port}"
    ws = BASE.replace("https://", "wss://").replace("http://", "ws://") + "/?action=proxy-adb&remote=" + q("tcp:8886", safe="") + "&udid=" + q(udid, safe="")
    # máy GPU (máy ảo Google, cổng 5600–5699): trình phát tinyh264 — webcodecs của Chrome có thể từ chối hình máy GPU gửi ra
    pl = "tinyh264" if 5600 <= int(port) <= 5699 else "webcodecs"
    return f"{BASE}/#!action=stream&udid={q(udid, safe='')}&player={pl}&ws={q(ws, safe='')}"

def now():
    """Giờ THẬT (đã bù đồng hồ máy chủ lệch — 28/11f)."""
    try: off = _CLK["off"]
    except NameError: off = 0.0                      # hàm được chép riêng (bộ thử) → như cũ
    return datetime.datetime.fromtimestamp(time.time() - off).astimezone()
def parse_dt(s):
    d = datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return d if d.tzinfo else d.astimezone()

def cname(row):
    return "cp_" + row["id"].replace("-", "")[:10]

_until = {"v": None}
def phonectl_until():
    """phonectl.py trên máy này có hiểu --until chưa (máy đổi Android giữ đúng hạn cũ)?"""
    if _until["v"] is None:
        try: _until["v"] = '"--until"' in open(PHONECTL, encoding="utf-8").read()
        except Exception: _until["v"] = False
    return _until["v"]

# ---------- 19/11: BỘ NHỚ máy khách theo cấu hình + khách MUA THÊM bộ nhớ (SQL v40 · phonectl 19/11a) ----------
# Web tính cỡ (bậc miễn phí theo RAM + phần khách mua) → cloud_phones.disk_gb. Máy MỚI: create --disk N, phonectl nới lúc lên lần đầu.
# Khách mua thêm / nâng RAM lên bậc cao hơn → web ghi pending_disk = cỡ mới → máy chủ giữ máy đó gọi `phonectl disk TÊN --gb N`:
#   xong → disk_gb = N, bỏ pending · máy đang tắt / ngủ → phonectl hẹn lần bật, ở đây hỏi lại 5 phút / lần tới khi xong ·
#   lỗi không tự hết (máy chủ không hỗ trợ, phân vùng nhỏ…) hoặc lỗi 6 lần liền → hoàn tiền phần mua (cloudphone_disk_refund).
# Máy CŨ không bao giờ bị đụng nếu khách không mua. Web chưa chạy SQL v40 → không có cột → 10 phút hỏi lại 1 lần, không làm gì.
def _int(x):
    try: return int(float(x or 0))
    except (TypeError, ValueError): return 0
_pdisk = {"v": None}
def phonectl_disk():
    """phonectl.py trên máy này có lệnh disk + create --disk chưa (19/11a)?"""
    if _pdisk["v"] is None:
        try: _pdisk["v"] = 'add_parser("disk")' in open(PHONECTL, encoding="utf-8").read()
        except Exception: _pdisk["v"] = False
    return _pdisk["v"]
def _disk_live(ps):
    """Cột bộ nhớ ghi lên web lúc GIAO máy mới: máy chủ không nới được bộ nhớ (không phải MuMu / phonectl cũ) → bỏ số (web không hiện
       số sai) · phonectl chưa nới xong (dấu disk_new còn) → pending_disk = đích để vòng nới làm tiếp."""
    if engine().get("emu") != "mumu" or not phonectl_disk(): return {"disk_gb": None}
    w = _int((ps or {}).get("disk_new"))
    return {"pending_disk": w} if w >= 4 else {}
_dk = {"nocol": 0.0, "said": {}}
_dk_try = {}                       # id đơn → [số lần lỗi, lúc được thử lại]
DK_LATER_S, DK_RETRY_S, DK_MAX_FAIL = 300, 60, 6
def get_disk():
    if time.time() < _dk["nocol"]: return []
    try: return sb("GET", "cloud_phones?pending_disk=not.is.null&status=eq.active&select=*") or []
    except urllib.error.HTTPError as e:
        if e.code == 400: _dk["nocol"] = time.time() + 600; return []          # web chưa chạy SQL v40
        raise
def _bg_disk():
    try:
        for row in get_disk():
            if not mine(row): continue
            try: do_disk(row)
            except Exception as e: print("lỗi bộ nhớ:", e)
    except Exception as e: print("lỗi đọc đơn bộ nhớ:", e)
def disk_refund(row, msg):
    try: sb("POST", "rpc/cloudphone_disk_refund", {"p_id": row["id"], "p_err": msg})
    except Exception as e: print("   lỗi hoàn tiền bộ nhớ:", e)
def do_disk(row):
    """Đặt bộ nhớ máy khách lên pending_disk GB (khách mua thêm / nâng RAM lên bậc cao hơn) — chỉ lớn lên, giữ dữ liệu, không tắt máy."""
    pid = row["id"]; name = row.get("container") or cname(row); n = _int(row.get("pending_disk"))
    if mv_busy(name): return                                   # 27/11n: đang chuyển máy chủ → nới ở máy chủ mới
    paid = _int(row.get("pending_disk_paid")); add = _int(row.get("pending_disk_add")); label = row.get("name") or name
    tr = _dk_try.get(pid) or [0, 0.0]
    if time.time() < tr[1]: return
    if n < 4:
        return disk_refund(row, "Cỡ bộ nhớ không hợp lệ")
    if not phonectl_disk():                       # phonectl máy này chưa cập nhật (chưa chạy lệnh A) → chờ, KHÔNG hoàn tiền
        _dk_try[pid] = [tr[0], time.time() + 600]
        if time.time() - _dk["said"].get(pid, 0) > 3600:
            _dk["said"][pid] = time.time(); print(f"[bộ nhớ] {label}: phonectl máy chủ {NODE_ID} chưa có lệnh disk — chạy lệnh A cập nhật máy chủ")
        return
    print(f"[bộ nhớ] {label} ({name}) → {n}GB" + (f" (khách mua +{add}GB)" if add else ""))
    r = phonectl(["disk", name, "--gb", str(n)])
    m = re.search(r"^DISK (\{.*\})\s*$", r.stdout or "", re.M)
    try: j = json.loads(m.group(1)) if m else {}
    except ValueError: j = {}
    k = j.get("k") or "?"; msg = str(j.get("msg") or (r.stdout or r.stderr or "")[-160:]).strip()
    if r.returncode == 0 and k in ("ok", "grown"):
        _dk_try.pop(pid, None)
        try:
            sb("PATCH", f"cloud_phones?id=eq.{pid}&pending_disk=eq.{n}",       # web vừa đổi đích (khách nâng RAM giữa chừng) → không ghi đè, vòng sau làm tiếp
               {"disk_gb": n, "pending_disk": None, "pending_disk_paid": None, "pending_disk_add": None, "disk_note": None,
                "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}, {"Prefer": "return=minimal"})
        except Exception as e: print("   lỗi ghi bộ nhớ lên web:", e); return
        print(f"   ✓ {label}: bộ nhớ {msg}")
        if paid or k == "grown":
            notify(f"💾 Máy <b>{label}</b> ({NODE_ID}): bộ nhớ → {n}GB" + (f" · khách mua +{add}GB ({paid:,}đ)".replace(",", ".") if paid else ""))
        return
    if r.returncode == 6 or k == "later":         # máy tắt / ngủ / đang lên → phonectl đã hẹn lần bật, hỏi lại sau
        _dk_try[pid] = [tr[0], time.time() + DK_LATER_S]
        if time.time() - _dk["said"].get(pid, 0) > 3600: _dk["said"][pid] = time.time(); print(f"   … {label}: {msg}")
        return
    fails = tr[0] + 1
    print(f"   ✗ {label}: chưa nới được bộ nhớ ({k}: {msg[:160]}) — lần {fails}")
    if r.returncode == 4 or fails >= DK_MAX_FAIL:
        _dk_try.pop(pid, None)
        why = {"unsupported": "máy chủ chưa hỗ trợ", "nopart": "ổ máy không đủ chỗ", "notext4": "ổ máy không hỗ trợ nới",
               "hostlow": "máy chủ đang đầy ổ", "noroot": "máy chưa cho quyền nới"}.get(k, "máy chủ bận")
        disk_refund(row, f"Chưa nới được bộ nhớ ({why})")
        notify(f"⚠️ <b>{NODE_ID}</b>: máy <b>{label}</b> chưa nới được bộ nhớ lên {n}GB ({k}: {msg[:160]})"
               + (f" — đã hoàn {paid:,}đ cho khách.".replace(",", ".") if paid else "."))
    else:
        _dk_try[pid] = [fails, time.time() + DK_RETRY_S * fails]

BOOTING = set()
def do_create(row):
    """Tạo container ngay (vài giây), rồi chờ Android khởi động ở luồng riêng → nhiều máy khởi động song song."""
    if row.get("real_device"): return real_create(row)          # 28/11e · 📱 máy thật (SQL v70)
    name = cname(row)
    ps = phone_state(name)
    if not ps:
        print(f"[tạo] đơn {row['id'][:8]} → {name} ({row['ram']}GB/{row['cpu']} {row['days']}n {row.get('fps') or 30}fps)")
        r = phonectl(["create", name, "--ram", str(row["ram"]), "--cpu", str(row["cpu"]),
                      "--days", str(row["days"]), "--res", row.get("res") or "720x1280",
                      "--fps", str(row.get("fps") or 30), "--android", str(row.get("android") or "11"), "--nowait"]
                     + (["--until", str(row["until_at"])] if row.get("until_at") and phonectl_until() else [])
                     + (["--disk", str(int(row["disk_gb"]))] if _int(row.get("disk_gb")) >= 4 and phonectl_disk() else []))
        if r.returncode == 2:   # HẾT CHỖ lúc tạo (RAM thật ít hơn số ước)
            _FULL["until"] = time.time() + FULL_COOL_S
            print(f"   ✗ {NODE_ID} hết chỗ khi tạo máy → nghỉ nhận đơn {FULL_COOL_S // 60} phút, nhường đơn cho máy chủ khác")
            sw = sw_waiting(row)                             # 28/11c: đổi Android → trả đơn, máy chủ nào trống trước nhận (không hoàn / tạo lại ngay)
            if (age_s(row) < 600 and others_for(row)[1]) or sw:   # 16/11: còn máy chủ khác đủ chỗ → TRẢ ĐƠN cho nó nhận, KHÔNG hoàn tiền
                try:
                    back = sb("PATCH", f"cloud_phones?id=eq.{row['id']}&node=eq.{NODE_ID}&status=eq.pending", {"node": None},
                              {"Prefer": "return=representation"})
                    if back: print("   ↪ đã trả đơn — máy chủ còn chỗ sẽ nhận" + (" (đổi Android: giữ đơn chờ có chỗ)" if sw else "")); return
                except Exception as e: print("   lỗi trả đơn:", e)
            refund(row, "Máy chủ đã đầy, chưa tạo được máy")
            notify(f"⚠️ <b>Đơn ĐT đám mây bị hoàn tiền</b>: {NODE_ID} hết chỗ khi tạo máy và không máy chủ nào khác còn chỗ."); return
        if r.returncode != 0:
            log_err = (r.stdout + r.stderr)[-300:]
            print("   ✗", log_err)
            mark_sick("tạo máy mới bị lỗi")
            refund(row, "Tạo máy lỗi, vui lòng thử lại"); notify(f"⚠️ <b>Tạo máy lỗi</b> trên {NODE_ID} (đã hoàn tiền khách):\n<code>{log_err[-200:]}</code>"); return
        ps = phone_state(name)
        if not ps:
            refund(row, "Tạo máy lỗi, vui lòng thử lại"); return
        if not still_pending(row["id"]):             # 16/11f: đơn bị huỷ / tự huỷ (quá lâu) trong lúc nhân bản → không giao máy
            drop_vm(name, f"đơn {row['id'][:8]} đã huỷ trong lúc tạo"); return
        patch(row["id"], {"container": name, "port": ps["port"], "node": NODE_ID})
    if name in BOOTING: return
    BOOTING.add(name); BOOT_T.setdefault(name, time.time())
    threading.Thread(target=finish_boot, args=(row["id"], name, "pending_disk" in row), daemon=True).start()

def finish_boot(pid, name, v40=False):
    try:
        t0 = time.time()
        r = phonectl(["waitboot", name, "--noapps"])   # chỉ chờ Android lên → giao máy cho khách NGAY
        if r.returncode in (5, 124) and not still_pending(pid):    # 16/11f: đơn đã tự huỷ (quá lâu) / khách huỷ → thôi chờ
            return drop_vm(name, "đơn đã huỷ trong lúc chờ Android lên")
        # 14/11: Android chưa lên sau 5 phút (máy chủ bận / MuMu nhân bản máy mẫu lâu — hay gặp khi ĐỔI ANDROID) → bản cũ vẫn
        # giao máy → khách mở thấy MÀN ĐEN, bấm không được. Giờ: chờ thêm 1 lượt → vẫn chưa thì ép khởi động lại 1 lần → mới giao.
        if r.returncode in (5, 124):
            print(f"   … {name}: Android chưa lên sau {time.time() - t0:.0f}s → chờ thêm 1 lượt (chưa giao cho khách, tránh màn đen)")
            r = phonectl(["waitboot", name, "--noapps"])
        if r.returncode in (5, 124):
            mark_sick(f"máy mới {name} chờ {(time.time() - t0) / 60:.0f} phút vẫn chưa lên")
        if r.returncode in (5, 124) and not still_pending(pid):
            return drop_vm(name, "đơn đã huỷ trong lúc chờ Android lên")
        if r.returncode in (5, 124):
            print(f"   … {name}: vẫn chưa lên sau {time.time() - t0:.0f}s → ép khởi động lại 1 lần")
            phonectl(["restart", name, "--force"])
            r = phonectl(["waitboot", name, "--noapps"])
        if r.returncode in (5, 124):
            print(f"   ⚠ {name}: Android vẫn chưa lên sau {(time.time() - t0) / 60:.0f} phút — vẫn giao, bảng CloudBlue tự chống kẹt")
            notify(f"⚠️ <b>{NODE_ID}</b>: máy mới <b>{name}</b> chờ {(time.time() - t0) / 60:.0f} phút (đã ép khởi động lại 1 lần) mà Android "
                   f"chưa lên — vẫn giao cho khách. Khách báo màn đen thì xem máy này.")
        ps = phone_state(name)
        if not ps: return
        live = {"status": "active", "container": name, "port": ps["port"], "node": NODE_ID,
                "stream_url": stream_url(ps["port"]), "expires_at": parse_dt(ps["expires"]).isoformat(), "error": None}
        if v40: live.update(_disk_live(ps))                # 19/11: bộ nhớ THẬT lúc giao (SQL v40)
        # 16/11f: chỉ giao khi đơn CÒN chờ (cùng 1 lệnh với điều kiện) — đơn vừa tự huỷ + hoàn tiền (quá lâu) / khách huỷ thì KHÔNG
        # "sống lại" (trước: ghi đè thành đang chạy → khách vừa được hoàn tiền vừa có máy, hoặc máy đã huỷ vẫn chạy).
        try:
            got = sb("PATCH", f"cloud_phones?id=eq.{pid}&status=eq.pending", {**live, "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()},
                     {"Prefer": "return=representation"})
        except urllib.error.HTTPError as e:
            if e.code != 409: raise
            got = still_pending(pid)                    # trùng cổng / máy (máy ma) → đường cũ tự gỡ rồi ghi lại
            if got: patch(pid, live)
        if not got:
            return drop_vm(name, "đơn đã bị huỷ / tự huỷ trước khi giao")
        BOOT_T.pop(name, None)
        print(f"   ✓ {name} sẵn sàng sau {time.time() - t0:.0f}s, cổng {ps['port']} — đang cài app sẵn ở nền")
        r = phonectl(["preinstall", name])     # cài app sẵn song song, khách đang dùng máy vẫn được
        for ln in (r.stdout or "").splitlines():
            if ln.strip().startswith(("+", "!")): print("  ", ln.strip())
    except Exception as e:
        if getattr(e, "code", 0) != 409: print("lỗi chờ khởi động:", e)     # 409 trùng máy: patch() đã ghi nhật ký (1 lần / phút)
    finally:
        BOOTING.discard(name); BOOT_T.pop(name, None)

def refund(row, msg):
    """Tạo máy lỗi → hoàn lại tiền khách đã trả (hàm SQL cloudphone_refund)."""
    try:
        sb("POST", "rpc/cloudphone_refund", {"p_id": row["id"], "p_err": msg})
    except Exception as e:
        print("   lỗi hoàn tiền:", e)
        patch(row["id"], {"status": "error", "error": msg + " — liên hệ admin để hoàn tiền."})

def notify(text):
    try:
        req = urllib.request.Request(NOTIFY_URL, data=json.dumps({"text": text}).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "cloudphoned"})
        urllib.request.urlopen(req, timeout=10).read()
    except Exception as e:
        print("   không gửi được Telegram:", e)

# ---------------- TỰ KIỂM · TỰ SỬA (13/11) ----------------
# 13/11: 1 máy chủ "không nhận đơn mà cũng chả làm gì" = vòng nhận đơn đứng (chờ 1 lệnh không có hạn), trong khi luồng báo cáo
# vẫn báo "còn sống" tới 30 phút → web vẫn chia đơn cho nó. Giờ:
#   • mọi lệnh phonectl có hạn chờ (PCTL_T); cài app sẵn / nối lại adb chạy ở LUỒNG RIÊNG, không chặn việc nhận đơn
#   • luồng tự kiểm (30 giây/lần):
#       – vòng nhận đơn không nhích quá TS_STUCK_MIN phút → in chỗ đứng (Telegram chỉ khi lặp lại trong 1 giờ) → TỰ THOÁT, bảng CloudBlue / systemd
#         bật lại sau 5 giây (đơn đang làm dở: máy đã tạo thì bản mới chờ Android lên rồi giao tiếp, không tạo trùng)
#       – đọc đơn từ Supabase lỗi liên tục: 10 phút → báo admin · 30 phút → tự khởi động lại (đọc lại cloudphone.conf)
#       – Windows: phát hình (bluestream) ĐÓNG CỔNG 3 lần liền (~3 phút) → tắt tiến trình phát hình chính, bảng CloudBlue tự
#         bật lại (tối đa 3 lần / giờ; quá → chỉ báo admin). Mở cổng mà chậm trả lời → chỉ ghi nhật ký (14/11: không tắt nữa)
#       – Windows: máy khách đang chạy mà màn hình Android TẮT (khách bấm nút nguồn…) → bật sáng (~2 phút/lần). Phát hình
#         chạy scrcpy với power_on=false nên màn tắt = khách thấy MÀN ĐEN.
# Mỗi lần: dòng "🩺 tự sửa: …" trong nhật ký + redroid/tusua.json (20 lần gần nhất). Tắt hết: TUSUA=0 trong cloudphone.conf.
TS_ON = CFG.get("TUSUA", "1") != "0"
TS_STUCK_MIN = max(3.0, _f("TS_STUCK_MIN", 10))
TS_F = os.path.join(HOME, "redroid", "tusua.json")
_ts = {"ev": [], "noti": {}, "bs_bad": 0, "bs_seen": False, "bs_kill": 0.0, "bs_kills": [], "err_t": 0.0, "err_msg": ""}
_ts_exit = os._exit

def _ts_save():
    try:
        os.makedirs(os.path.dirname(TS_F), exist_ok=True)
        tmp = TS_F + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"node": NODE_ID, "events": _ts["ev"][-20:], "noti": _ts["noti"]}, f, ensure_ascii=False)
        os.replace(tmp, TS_F)
    except Exception: pass

def _ts_load():
    """Nhớ lần nhắn Telegram trước qua các lần khởi động lại → tự thoát lặp lại không nhắn dồn."""
    try:
        j = json.load(open(TS_F, encoding="utf-8"))
        _ts["ev"] = list(j.get("events") or [])[-20:]
        _ts["noti"] = {str(k): float(v) for k, v in (j.get("noti") or {}).items()}
    except Exception: pass

def ts_note(what, tg=False, key=None, every=600, again=True):
    """Ghi 1 lần tự kiểm / tự sửa: nhật ký "🩺 tự sửa: …" + redroid/tusua.json. tg=True → nhắn Telegram admin, mỗi loại (key)
       tối đa 1 tin / every giây. again=False → việc lặp lại trong every giây thì không ghi lại (tránh rác nhật ký)."""
    k = key or what[:40]; t = time.time()
    fresh = t - float(_ts["noti"].get(k, 0)) > every
    if not fresh and not again: return False
    print(f"🩺 tự sửa: {what}", flush=True)
    ev = _ts["ev"]; ev.append({"t": int(t), "what": what}); del ev[:-20]
    if fresh: _ts["noti"][k] = t
    _ts_save()
    if tg and fresh:
        w = what.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        notify(f"🩺 <b>{NODE_ID}</b> tự sửa: {w}")
    return True

def ts_stuck_check(now=None):
    """Vòng nhận đơn có đứng không → (đứng, mô tả). Đang chờ 1 lệnh phonectl thì chỉ coi là đứng khi quá hạn lệnh đó + 3 phút."""
    now = now or time.time()
    idle = now - _loop_t[0]
    pc = dict(_pc_main)
    if pc.get("args"):
        waited = now - pc["t"]
        return (waited > pc["to"] + 180 and idle > TS_STUCK_MIN * 60), f"chờ lệnh phonectl {' '.join(pc['args'])} {waited / 60:.0f} phút"
    return idle > TS_STUCK_MIN * 60, f"{idle / 60:.0f} phút không chạy hết 1 lượt"

def ts_main_stack():
    try:
        import traceback
        fr = sys._current_frames().get(threading.main_thread().ident)
        return "".join(traceback.format_stack(fr)[-6:]) if fr else ""
    except Exception:
        return ""

def ts_loop_err(now=None):
    """Đọc đơn từ Supabase lỗi LIÊN TỤC: 10 phút → báo admin · 30 phút → True (tự khởi động lại: đọc lại cloudphone.conf, kết nối mới)."""
    t0 = _ts.get("err_t") or 0
    if not t0: return False
    m = ((now or time.time()) - t0) / 60
    why = _ts.get("err_msg") or "?"
    if m >= 30:
        ts_note(f"đọc đơn từ Supabase lỗi liên tục {m:.0f} phút ({why}) → tự khởi động lại", tg=True, key="sb_err_restart", every=3600)
        return True
    if m >= 10:
        ts_note(f"đọc đơn từ Supabase lỗi liên tục {m:.0f} phút: {why} — kiểm tra mạng / khoá Supabase trong cloudphone.conf",
                tg=True, key="sb_err", every=3600, again=False)
    return False

def _conf_ports():
    """Cổng phát hình — đọc LẠI cloudphone.conf mỗi lần (bluestream --netcheck --fix có thể đổi STREAM_PORT lúc máy chủ đang chạy)."""
    c = {}
    try:
        for ln in open(CONF, encoding="utf-8"):
            if "=" in ln and not ln.lstrip().startswith("#"):
                a, b = ln.split("=", 1); c[a.strip().lstrip("\ufeff")] = b.strip()
    except Exception:
        c = CFG
    def num(k, d):
        try: return int(c.get(k) or d)
        except Exception: return d
    return num("STREAM_PORT", 8189), num("STREAM_WS_PORT", 8020)

def _listening(ports):
    """Cổng nào ĐANG NGHE (netstat). None = không đọc được (không kết luận gì)."""
    code, out, _, _ = _run_tf(["netstat", "-ano"], 30)
    if not out.strip(): return None
    return {p for p in ports if re.search(r":%d\s+(?:0\.0\.0\.0|\[::\]):0\s" % int(p), out)}

def _ws_probe(port, t=8):
    """Phát hình còn TRẢ LỜI không: hỏi HTTP thường vào cổng WebSocket nội bộ — bluestream trả "BlueRoblox stream v2" và không ghi
       nhật ký. Vòng xử lý của nó bị treo thì cổng vẫn mở (Windows vẫn nhận kết nối) nhưng không ai trả lời → app khách quay mãi."""
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=t) as s:
            s.settimeout(t)
            s.sendall(b"GET /tusua HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
            return s.recv(16).startswith(b"HTTP/")
    except Exception:
        return False

def _bs_pids():
    """PID tiến trình phát hình CHÍNH (bảng CloudBlue chạy: python -u bluestream.py — không kèm tham số; các lệnh kiểm
       --netcheck / --captest… có tham số → không đụng)."""
    code, out, _, _ = _run_tf(["powershell", "-NoProfile", "-Command",
                               "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and "
                               "$_.CommandLine -match 'bluestream\\.py\\W*$' } | ForEach-Object { $_.ProcessId }"], 60)
    return [int(x) for x in out.split() if x.strip().isdigit()]

def ts_bluestream(now=None):
    """Windows · ~1 phút/lần: phát hình (bluestream) còn MỞ CỔNG không. Cổng đóng 3 lần liền (~3 phút) mà tiến trình phát hình vẫn
       còn (kẹt lúc khởi động / hỏng giữa chừng) → tắt RIÊNG tiến trình đó (không tắt cả cây: giữ adb server) → bảng CloudBlue tự
       bật lại sau 5 giây. Tối đa 3 lần / giờ; quá → chỉ báo admin.
       14/11: cổng MỞ mà hỏi không trả lời (máy chủ đang bận, nhiều khách xem) → CHỈ ghi nhật ký, KHÔNG tắt. Bản 13/11 tắt luôn
       trường hợp này → mọi khách đang xem trên máy chủ đó bị ngắt cùng lúc, mở lại thấy màn đen + Telegram báo liên tục."""
    if not os.path.isfile(os.path.join(HOME, "bluestream.py")): return None
    now = now or time.time()
    port, wsp = _conf_ports()
    up = _listening([port, wsp])
    if up is None: return None
    closed = [p for p in (port, wsp) if p not in up]
    s = _ts
    if not closed:
        if s["bs_kill"]: ts_note(f"phát hình đã chạy lại sau {(now - s['bs_kill']) / 60:.0f} phút"); s["bs_kill"] = 0.0
        s["bs_seen"] = True; s["bs_bad"] = 0
        if not _ws_probe(wsp, 15):
            ts_note(f"phát hình mở cổng nhưng hỏi cổng {wsp} không trả lời trong 15 giây (máy chủ bận?) — chỉ ghi lại, KHÔNG tắt",
                    key="bs_slow", every=3600, again=False)
            return "slow"
        return "ok"
    s["bs_bad"] += 1
    if s["bs_bad"] < 3: return "wait"
    why = ", ".join(f"cổng {p} đóng" for p in closed)
    if s["bs_kill"]:
        if now - s["bs_kill"] < 150: return "waitback"         # vừa tắt: chờ bảng CloudBlue bật lại (5 giây) + bluestream mở cổng
        s["bs_kill"] = 0.0
        pids = _bs_pids()
        if not pids:
            ts_note(f"phát hình CHƯA chạy lại sau khi tự tắt ({why}) → mở bảng CloudBlue bấm ▶ Bật tất cả", tg=True, key="bs_back", every=3600)
            return "noback"
    else:
        pids = _bs_pids()
    if not pids:
        if s["bs_seen"]:
            ts_note(f"phát hình (bluestream) không chạy ({why}) — bảng CloudBlue chưa bật lại thì bấm ▶ Bật tất cả",
                    tg=True, key="bs_dead", every=3600, again=False)
        return "dead"
    s["bs_kills"] = [t for t in s["bs_kills"] if now - t < 3600]
    if len(s["bs_kills"]) >= 3:
        ts_note(f"phát hình hỏng lặp lại ({why}) — đã tự bật lại 3 lần trong 1 giờ, không tự tắt nữa: cần xem tay (nhật ký phat-hinh)",
                tg=True, key="bs_loop", every=3600, again=False)
        return "loop"
    for pid in pids: _run_tf(["taskkill", "/PID", str(pid), "/F"], 30)
    s["bs_kill"] = now; s["bs_kills"].append(now); s["bs_bad"] = 0
    ts_note(f"phát hình (bluestream) đóng cổng ~3 phút ({why}) → đã tắt để bảng CloudBlue bật lại", tg=True, key="bs_hang", every=1800)
    return "killed"

def ts_wake_screens():
    """Windows · ~2 phút/lần: máy khách đang chạy mà màn hình Android TẮT → bật sáng (KEYCODE_WAKEUP: máy đang sáng thì không gửi gì).
       Bỏ qua máy đang tắt / ngủ / tạm dừng (hold)."""
    try: st = json.load(open(PHONES_JSON, encoding="utf-8")).get("phones", [])
    except Exception: return 0
    woke = []
    for p in st:
        if p.get("hold") or p.get("sleep") or not p.get("port") or p.get("kind") == "gpu": continue
        s = f"127.0.0.1:{p['port']}"
        code, out, _, _ = _run_tf(["adb", "-s", s, "shell", "dumpsys power | grep mWakefulness="], 12)
        if "mWakefulness=" in out and "mWakefulness=Awake" not in out:
            _run_tf(["adb", "-s", s, "shell", "input keyevent 224"], 12); woke.append(str(p.get("name")))
    if woke: ts_note(f"bật sáng màn hình {len(woke)} máy khách đang tắt màn: {', '.join(woke[:6])}" + (" …" if len(woke) > 6 else ""))
    return len(woke)

def _ts_loop():
    k = 0
    while True:
        time.sleep(30); k += 1
        try:
            stuck, desc = ts_stuck_check()
            if stuck:
                stack = ts_main_stack()
                if stack: print("🩺 phần nhận đơn đang đứng ở:\n" + stack, flush=True)
                again = any(str(e.get("what", "")).startswith("phần nhận đơn ĐỨNG") and time.time() - float(e.get("t", 0)) < 3600
                            for e in _ts["ev"])           # 14/11: chỉ nhắn Telegram khi đứng LẶP LẠI trong 1 giờ
                ts_note(f"phần nhận đơn ĐỨNG ({desc}) → tự khởi động lại cloudphoned", tg=again, key="stuck" if again else "stuck1", every=1800)
            if stuck or ts_loop_err():
                time.sleep(3); _ts_exit(3); return
            if WIN and k % 2 == 0: ts_bluestream()
            if WIN and k % 4 == 1: ts_wake_screens()
        except Exception as e:
            print("lỗi tự kiểm:", e, flush=True)

# Việc bảo trì chạy ở LUỒNG RIÊNG (mỗi loại 1 luồng, lượt trước chưa xong thì bỏ lượt này) → không bao giờ chặn việc nhận đơn
_bg = {}
def bg_job(key, fn):
    th = _bg.get(key)
    if th is not None and th.is_alive(): return False
    th = threading.Thread(target=fn, name="bg-" + key, daemon=True); _bg[key] = th; th.start(); return True

def _bg_connect():
    try: phonectl(["connect-all"])
    except Exception as e: print("lỗi connect-all:", e)

# 09/12n (chủ 09/12 23:18 "nhiều máy hay dính kiểu đó, fix dứt điểm"): MuMu báo "Unable to start the Android Device — There is currently a
#   conflict, unable to start with administrator privileges" khi có máy ảo / dịch vụ máy ảo (MuMuVMMSVC) chạy QUYỀN THƯỜNG trong khi bảng
#   CloudBlue chạy quyền Admin → mọi máy bật sau đều không lên, bộ tự sửa khởi động lại mãi (win6 09/12: 10/18 máy sai quyền, 105 lần khởi
#   động lại / 24 giờ). Trước đây chỉ in cảnh báo "chạy lệnh A bằng Terminal (Admin)". Giờ cloudphoned (quyền Admin) tự kiểm ~10 phút / lần
#   (phonectl quyen — chỉ đọc) · thấy lẫn quyền → tự chạy phonectl quyen --sua (tắt êm đúng các máy sai quyền rồi bật lại bằng quyền Admin,
#   dữ liệu giữ nguyên, khách ngắt ~1–3 phút) — tối đa 1 lần / QUYEN_FIX_MIN phút. QUYEN_AUTO=0 = tắt.
QUYEN_AUTO = CFG.get("QUYEN_AUTO", "1") != "0"
QUYEN_FIX_MIN = max(5.0, _f("QUYEN_FIX_MIN", 30))
_quyen = {"fix_t": 0.0, "said": 0.0, "fails": 0, "skip_until": 0.0}
def quyen_kq(out):
    """Hàm thuần: dòng QUYEN_KQ cuối của phonectl quyen → (kết quả, số máy sai). VD "sai=11" → ("sai", 11); "dung" → ("dung", 0);
       "da_sua=3 chua_sua=0" → ("da_sua", 0); không có dòng → ("", 0)."""
    m = None
    for ln in (out or "").splitlines():
        if ln.startswith("QUYEN_KQ "): m = ln[9:].strip()
    if not m: return "", 0
    k = re.match(r"sai=(\d+)", m)
    if k: return "sai", int(k.group(1))
    return re.split(r"[\s=]", m)[0], 0
def quyen_wait_s(fails):
    """Sửa xong mà lần kiểm sau VẪN lẫn quyền → giãn dần (30 phút → 2 giờ → 8 giờ) để không tắt / bật lại máy khách mãi khi sửa không ăn."""
    return QUYEN_FIX_MIN * 60 * (4 ** max(0, min(int(fails), 2)))
# 10/12c (chủ 10/12 08:45 "nhớ thêm cái nền áp dụng all máy đó"): ảnh nền CloudBlue trước chỉ đặt lúc máy BẬT (máy chạy liền nhiều ngày từ
#   trước khi có ảnh mới thì không có). Giờ ~10 phút sau khi bật rồi WP_ALL_S giây / lần (6 giờ, 0 = tắt): phonectl wallpaper --all --nhe cho
#   MỌI máy đang chạy chưa có ảnh bản hiện tại — KHÔNG khởi động lại giao diện máy nào (Android 12+ đặt ngay bằng app trợ giúp, Android cũ
#   chép sẵn, hiện từ lần bật sau) · khách đã tự đổi ảnh nền → giữ ảnh của khách.
WP_ALL_S = max(0.0, _f("WP_ALL_S", 0))      # 10/12e (chủ 10/12 11:42 "nền mới cho máy mới / đổi Android, máy cũ kệ — đỡ lỗi"): mặc định TẮT lượt đặt nền cho máy đang chạy · WP_ALL_S=21600 bật lại
_wpall = {"t": time.time() - WP_ALL_S + 600}
def _bg_wp_all():
    if WP_ALL_S <= 0 or time.time() - _wpall["t"] < WP_ALL_S: return
    _wpall["t"] = time.time()
    try:
        r = phonectl(["wallpaper", "--all", "--nhe"], timeout=3600)
        m = re.search(r"WP_ALL (\d+)", r.stdout or "")
        if m and int(m.group(1)) > 0: print(f"[🖼 ảnh nền] đã đặt ảnh nền CloudBlue cho {m.group(1)} máy đang chạy (không khởi động lại máy nào)", flush=True)
        elif not m and "unrecognized arguments" in (r.stderr or ""): print("[🖼 ảnh nền] phonectl.py bản cũ chưa có --nhe — chạy lệnh A", flush=True)
    except Exception as e: print("lỗi ảnh nền mọi máy:", e)

def _bg_quyen():
    try:
        if not (WIN and QUYEN_AUTO) or time.time() < _quyen["skip_until"]: return
        r = phonectl(["quyen"]); kq, n = quyen_kq(r.stdout or "")
        if kq in ("khong_can",): _quyen["skip_until"] = time.time() + 6 * 3600; return     # LDPlayer / MEmu: không có lỗi này
        if kq == "dung": _quyen["fails"] = 0; return
        if kq != "sai" or n <= 0: return
        wait = quyen_wait_s(_quyen["fails"])
        if _quyen["fix_t"] and time.time() - _quyen["fix_t"] < wait:
            if time.time() - _quyen["said"] > 600:
                _quyen["said"] = time.time()
                print(f"[quyền] còn {n} máy / tiến trình MuMu lẫn quyền — {(wait - (time.time() - _quyen['fix_t'])) / 60:.0f} phút nữa tự sửa lại", flush=True)
            return
        if _quyen["fix_t"]: _quyen["fails"] += 1          # lần sửa trước chưa ăn → lần sau giãn thêm
        _quyen["fix_t"] = time.time()
        print(f"[quyền] {n} máy / tiến trình MuMu chạy LẪN QUYỀN (máy khách không bật được) → tự sửa: phonectl quyen --sua", flush=True)
        r2 = phonectl(["quyen", "--sua"], timeout=2400)
        k2, _ = quyen_kq(r2.stdout or "")
        res = ([ln[9:] for ln in (r2.stdout or "").splitlines() if ln.startswith("QUYEN_KQ ")] or ["không rõ"])[-1]
        print(f"[quyền] xong: {res}", flush=True)
        if k2 in ("bang_thuong", "khong_admin"):           # bảng / cloudphoned chạy quyền thường → không tự sửa được, báo admin (1 lần / ngày)
            _quyen["fix_t"] = time.time(); _quyen["fails"] = 2
            ts_note(f"giả lập lẫn quyền Admin ({n} máy) mà không tự sửa được ({res}) — khởi động lại Windows lúc vắng khách", tg=True, key="quyen_x", every=86400)
            return
        ts_note(f"giả lập lẫn quyền Admin ({n} máy / tiến trình) → đã tự sửa: {res}", key="quyen", every=1800)
        notify(f"🛠 <b>{NODE_ID}</b>: MuMu lẫn quyền Admin ({n} máy / tiến trình — máy khách không bật được) → đã tự tắt êm + bật lại đúng quyền: {res}.")
    except Exception as e: print("lỗi tự sửa lẫn quyền:", e)

def _bg_dondep():
    """14/11: máy khách web đã HUỶ (đổi Android, hết hạn, khách / admin huỷ) mà vẫn còn trên máy chủ (lần xoá trước lỗi, máy chủ bận
       quá 10 phút lúc đổi Android…) → xoá hẳn máy ảo + dữ liệu, như admin bấm 🧹 Xoá sạch. Máy web ghi còn dùng / không có trên web:
       KHÔNG bao giờ đụng."""
    try:
        r = phonectl(["dondep", "--xoa", "--mocoi"])                 # 28/11f: --mocoi = cả máy cp_… mồ côi (web không còn dòng) + máy mất tên không rõ của ai
        if "unrecognized arguments" in ((r.stdout or "") + (r.stderr or "")): r = phonectl(["dondep", "--xoa"])   # phonectl chưa lên 28/11f
        m = re.search(r"DONDEP (\{.*\})", r.stdout or "")
        j = json.loads(m.group(1)) if m else {}
        if j.get("deleted"):
            print(f"[tự dọn] đã xoá hẳn {j['deleted']} máy khách web đã huỷ còn sót trên máy chủ (máy ảo + dữ liệu)"
                  + (f", trong đó {j['lost']} máy mất tên" if j.get("lost") else "") + (f", {j['orphan']} máy mồ côi" if j.get("orphan") else ""))
            ts_note(f"tự dọn {j['deleted']} máy khách web đã huỷ mà còn sót trên máy chủ (đã xoá hẳn máy + dữ liệu)", key="dondep", every=1800)
        if j.get("fail"): print(f"[tự dọn] còn {j['fail']} máy đã huỷ chưa xoá được (giả lập bận) — 10 phút sau thử lại")
        if j.get("lost_live"):                              # máy khách ĐANG THUÊ bị mất tên trong giả lập → tự đặt lại tên (giữ dữ liệu), như lệnh A
            r2 = phonectl(["nhanlai"])
            got = [ln[9:] for ln in (r2.stdout or "").splitlines() if ln.startswith("NHAN_LAI ")]
            for ln in got: print("[tự sửa] " + ln)
            ts_note(f"{j['lost_live']} máy khách đang thuê bị MẤT TÊN trong giả lập" + (f" — đã tự đặt lại tên {len(got)} máy" if got else " — chưa đặt lại được, chạy lệnh A"),
                    key="lostlive", every=3600, again=False)
    except Exception as e: print("lỗi tự dọn máy sót:", e)

# ---------- 28/11f · 🧹 TỰ DỌN + 💤 XOÁ MÁY KHÔNG MỞ N NGÀY + 🕒 GIỜ MÁY CHỦ ----------
# (user 28/11 13:59–14:10) máy kẹt đổi Android / máy hết hạn / máy khách mất tên / máy không ai mở 8 ngày → tự ép xoá vĩnh viễn.
#  · cp_auto_clean (SQL v71): ~5 phút / lần (Supabase cũng tự chạy bằng pg_cron) — máy cũ đổi Android xoá kẹt, máy huỷ kẹt, máy hết hạn quá
#    1 ngày, đổi Android quá 1 giờ → huỷ lệnh, khách bấm 🔁 Thử lại. AUTO_CLEAN=0 = máy chủ này không gọi.
#  · 💤 máy NGỦ (phonectl idle: 18 giờ liền không ai mở + không có việc) mà tổng thời gian không ai dùng ≥ settings.data.idle_purge_days (mặc
#    định 8 ngày, 0 = tắt) → cp_purge_idle → máy chủ xoá vĩnh viễn, KHÔNG hoàn tiền. Máy treo game / có người xem không bao giờ ngủ → không bị xoá.
#    Thời gian máy chủ TẮT không tính (khách không mở được). Máy chủ ghi cloud_phones.idle_since → thẻ máy của khách báo trước.
CLEAN_ON = CFG.get("AUTO_CLEAN", "1") != "0"
CLOCK_FIX = (not MAY_CHINH) and (CFG.get("CLOCK_FIX", "1") != "0")
IDLE_H_CFG = max(0.0, _f("IDLE_STOP_H", 18))
ALIVE_F = os.path.join(HOME, "logs", "cpd_alive.json")
DOWN_F = os.path.join(HOME, "logs", "cpd_down.json")
_clean = {"next": 0.0, "idle_next": 0.0, "site": {}, "site_t": 0.0, "down": None, "alive_t": 0.0, "said": {}}

def _site_data(max_age=300):
    """settings.data (đọc 5 phút / lần; max_age nhỏ hơn → đọc mới hơn)."""
    if time.time() - _clean["site_t"] > max_age:
        try: _clean["site"] = ((sb("GET", "settings?id=eq.1&select=data") or [{}])[0].get("data") or {}); _clean["site_t"] = time.time()
        except Exception: pass
    return _clean["site"]
def idle_purge_days():
    v = _site_data().get("idle_purge_days")
    try: return max(0.0, min(365.0, float(v))) if v not in (None, "") else 7.0     # 09/12n: mặc định 7 ngày (trước 8)
    except (TypeError, ValueError): return 7.0

def _down_load():
    if _clean["down"] is None:
        try: _clean["down"] = [x for x in json.load(open(DOWN_F)) if isinstance(x, list) and len(x) == 2]
        except Exception: _clean["down"] = []
    return _clean["down"]
def alive_mark(start=False):
    """Ghi 'máy chủ còn chạy' mỗi phút. Lúc bật: lần ghi trước cách quá 10 phút → khoảng đó máy chủ TẮT (khách không mở máy được) → không tính vào
       thời gian 'không ai dùng' của máy ngủ."""
    t = time.time()
    if start:
        try:
            t0 = float(json.load(open(ALIVE_F)).get("t") or 0)
            if 600 < t - t0 < 60 * 86400:
                d = [x for x in _down_load() if t - x[1] < 45 * 86400] + [[t0, t]]
                _clean["down"] = d[-200:]
                os.makedirs(os.path.dirname(DOWN_F), exist_ok=True)
                with open(DOWN_F, "w") as f: json.dump(_clean["down"], f)
                print(f"[💤] máy chủ đã tắt {(t - t0) / 3600:.1f} giờ — khoảng đó không tính vào thời gian máy khách không dùng")
        except Exception: pass
    elif t - _clean["alive_t"] < 60: return
    _clean["alive_t"] = t
    try:
        os.makedirs(os.path.dirname(ALIVE_F), exist_ok=True)
        with open(ALIVE_F, "w") as f: json.dump({"t": t}, f)
    except Exception: pass
def _down_overlap(a, b):
    """Số giây máy chủ TẮT nằm trong khoảng [a, b] (đồng hồ máy này)."""
    return sum(max(0.0, min(b, y) - max(a, x)) for x, y in _down_load())

# 10/12c (chủ 10/12 08:44 + 09:35): TẮT NGỦ ĐÔNG — "máy không được ngủ", "máy nào quá 7–10 ngày không dùng (không thấy bấm chạm / màn
#   không chuyển động) xoá vĩnh viễn cho đỡ đầy", "máy đã ngủ từ trước không cần đánh thức, đủ hạn xoá luôn". Từ bản này máy khách KHÔNG tự ngủ
#   nữa (phonectl idle --khong-ngu: vẫn đo, chỉ ghi mốc). Mốc "không ai dùng" của máy ĐANG CHẠY lấy từ redroid/idle.json "use" = lần cuối
#   thấy máy được dùng (có người xem / chạm · app / game ở màn trước · app chạy nền); máy ở màn hình chính, CPU thấp, không ai mở liền ≥
#   idle_purge_days ngày (mặc định 7, trừ lúc máy chủ tắt) → xoá vĩnh viễn như máy ngủ cũ (cp_purge_idle, không hoàn tiền). Máy treo game /
#   đang chạy app không bao giờ bị xoá. Bật lại ngủ đông: web settings.data.idle_sleep = true hoặc IDLE_SLEEP=1 trong cloudphone.conf.
IDLE_USE_F = os.path.join(os.path.dirname(PHONES_JSON), "idle.json")
def ngu_on():
    """10/12c: cho máy khách tự ngủ? Mặc định KHÔNG. cloudphone.conf IDLE_SLEEP=1/0 thắng · web settings.data.idle_sleep = true → bật lại."""
    c = str(CFG.get("IDLE_SLEEP", "") or "").strip()
    if c in ("0", "1"): return c == "1"
    return _site_data().get("idle_sleep") is True
def _idle_use(path=None, t_now=None):
    """10/12c: {tên máy: (lúc cuối được dùng, kết quả lượt đo gần nhất "idle" | "busy" | "soft" | "")} từ idle.json (phonectl idle ghi
       ~2 phút / lần). File quá 30 phút chưa ghi (phonectl không đo được) → {} → lượt này không xoá máy đang chạy nào."""
    f = path or IDLE_USE_F; t = time.time() if t_now is None else t_now
    try:
        if t - os.path.getmtime(f) > 1800: return {}
        with open(f, encoding="utf-8") as h: d = json.load(h)
    except Exception: return {}
    out = {}
    for k, e in (d.items() if isinstance(d, dict) else ()):
        if isinstance(e, dict) and e.get("use"):
            try: out[k] = (float(e["use"]), str(e.get("k") or ""))
            except (TypeError, ValueError): pass
    return out

def idle_purge():
    """Ghi lúc máy bắt đầu không ai dùng (idle_since) lên web + xoá vĩnh viễn máy NGỦ quá idle_purge_days ngày (không hoàn tiền).
       10/12c: + máy ĐANG CHẠY không ai dùng (màn hình chính, không ai mở / chạm) quá idle_purge_days ngày."""
    if time.time() < _clean["idle_next"]: return
    _clean["idle_next"] = time.time() + 600
    try: st = json.load(open(PHONES_JSON)).get("phones", [])
    except Exception: return
    byname = {p.get("name"): p for p in st}
    use = _idle_use()
    rows = sb("GET", f"cloud_phones?node=eq.{urllib.parse.quote(NODE_ID, safe='')}&status=in.(active,expired)&select=id,name,container,status,idle_since") or []
    t = time.time(); days = idle_purge_days(); items = []; gone = []
    for r in rows:
        p = byname.get(r.get("container") or "")
        idle_s = None; can = False
        if p and p.get("sleep") and p.get("hold"):
            try:
                a = float(p["sleep"]) - IDLE_H_CFG * 3600         # ngủ = đã IDLE_STOP_H giờ liền không ai mở → không dùng từ trước đó
                idle_s = max(0.0, t - a - _down_overlap(a, t)); can = True
            except (TypeError, ValueError): idle_s = None
        elif p and not p.get("hold") and (r.get("container") or "") in use:      # 10/12c: máy đang chạy
            u, k = use[r["container"]]
            if 0 < u <= t + 60:
                idle_s = max(0.0, t - u - _down_overlap(u, t))
                can = k == "idle"                                 # chỉ xoá khi lượt đo gần nhất CHẮC CHẮN máy đứng yên ở màn hình chính
                if idle_s < 86400: idle_s = None                  # dưới 1 ngày: không ghi idle_since (web chỉ báo khách từ ngày N − 3)
        want = None if idle_s is None else datetime.datetime.fromtimestamp(t - clock_off() - idle_s, datetime.timezone.utc)
        have = None
        try: have = parse_dt(r["idle_since"]) if r.get("idle_since") else None
        except Exception: pass
        if (want is None) != (have is None) or (want and have and abs((want - have).total_seconds()) > 600):
            items.append({"id": r["id"], "idle_since": want.isoformat() if want else None})
        if days > 0 and can and idle_s is not None and idle_s >= days * 86400 and r.get("status") == "active":
            try:
                if sb("POST", "rpc/cp_purge_idle", {"p_id": r["id"], "p_node": NODE_ID, "p_days": round(idle_s / 86400, 2)}) is True:
                    gone.append(f"{r.get('name') or r.get('container')} ({idle_s / 86400:.0f} ngày)")
                    print(f"[💤 xoá vĩnh viễn] {r.get('container')}: {idle_s / 86400:.1f} ngày không ai dùng máy (≥ {days:g} ngày"
                          + (", máy đang ngủ" if p and p.get("hold") else ", màn hình chính không ai mở / chạm") + ") → xoá, không hoàn tiền")
            except urllib.error.HTTPError as e:
                if e.code == 404: _clean["idle_next"] = time.time() + 1800; print("   (chưa có SQL v71 — chưa xoá máy không mở được)"); return
                print("lỗi xoá máy không mở:", e)
    if items:
        try: sb("POST", "rpc/cp_idle_sync", {"p_node": NODE_ID, "p_rows": items[:400]})
        except urllib.error.HTTPError as e:
            if e.code != 404: print("lỗi ghi giờ máy ngủ:", e)
        except Exception as e: print("lỗi ghi giờ máy ngủ:", e)
    if gone:
        notify(f"💤 <b>{NODE_ID}</b>: xoá vĩnh viễn {len(gone)} máy khách không mở quá {days:g} ngày (không hoàn tiền): " + ", ".join(gone[:12])
               + (" …" if len(gone) > 12 else ""))

CLEAN_LBL = (("old_live", "máy cũ đổi Android còn chạy song song → xoá"), ("old_forced", "máy cũ đổi Android xoá kẹt → ghi đã xoá"),
             ("cancel_forced", "máy huỷ xoá kẹt → ghi đã xoá"), ("expired", "máy hết hạn quá 1 ngày → ghi đã xoá"),
             ("released", "máy mới hết chờ máy cũ → tạo luôn"), ("switch_cancelled", "đổi Android quá 1 giờ → huỷ lệnh, khách bấm Thử lại"))
def _bg_clean():
    if CLEAN_ON and time.time() >= _clean["next"]:
        _clean["next"] = time.time() + 280
        try:
            r = sb("POST", "rpc/cp_auto_clean", {})
            if isinstance(r, dict) and int(r.get("total") or 0) > 0:
                msg = " · ".join(f"{r[k]} {v}" for k, v in CLEAN_LBL if int(r.get(k) or 0) > 0)
                print("[🧹 tự dọn] " + msg)
                notify(f"🧹 <b>Tự dọn máy</b> ({NODE_ID} gọi): " + msg + ". Xem: admin → ĐT đám mây → 🧹 Sổ dọn máy.")
        except urllib.error.HTTPError as e:
            if e.code == 404: _clean["next"] = time.time() + 1800; print("   (chưa có hàm SQL cp_auto_clean — chạy SQL v71 trên Supabase để tự dọn máy kẹt)")
            else: print("lỗi tự dọn máy kẹt:", e)
        except Exception as e: print("lỗi tự dọn máy kẹt:", e)
    if WIN and IDLE_ON:
        try: idle_purge()
        except Exception as e: print("lỗi xoá máy không mở:", e)
    try: _clock_job()
    except Exception as e: print("lỗi chỉnh giờ:", e)

def _clock_job():
    """Đồng hồ lệch ≥ 60 giây (đo theo giờ Supabase) → Windows: bật + ép đồng bộ giờ (w32tm). Vẫn lệch ≥ 120 giây (mạng chặn NTP) →
       chỉnh giờ Windows theo Supabase (6 giờ / lần). Linux / CLOCK_FIX=0: chỉ báo (now() vẫn tự bù)."""
    off = clock_off()
    if abs(off) < 60 or len(_CLK["s"]) < 5: return
    if not WIN or not CLOCK_FIX:
        if time.time() - _CLK["said"] > 6 * 3600:
            _CLK["said"] = time.time(); print(f"[🕒] đồng hồ máy chủ lệch {off:+.0f} giây so với giờ thật — đã tự bù khi tính giờ (chỉnh giờ máy cho đúng)")
        return
    if time.time() - _CLK["fix_t"] > 3600:
        _CLK["fix_t"] = time.time()
        for c in (["sc", "config", "w32time", "start=", "auto"], ["net", "start", "w32time"],
                  ["w32tm", "/config", "/manualpeerlist:time.windows.com,0x9 time.google.com,0x9 pool.ntp.org,0x9", "/syncfromflags:manual", "/update"],
                  ["w32tm", "/resync", "/force"]):
            try: subprocess.run(c, capture_output=True, text=True, timeout=60)
            except Exception: pass
        print(f"[🕒] đồng hồ máy chủ lệch {off:+.0f} giây → đã bật đồng bộ giờ Windows (w32tm /resync), đo lại sau ít phút", flush=True)
        _CLK["s"].clear(); _CLK["last"] = f"w32tm {off:+.0f}s"
        return
    if abs(off) >= 120 and time.time() - _CLK["set_t"] > 6 * 3600 and time.time() - _CLK["fix_t"] > 240:
        _CLK["set_t"] = time.time()
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                                f"Set-Date -Adjust ([TimeSpan]::FromSeconds({-off:.1f})) | Out-Null"], capture_output=True, text=True, timeout=60)
            ok = r.returncode == 0
        except Exception: ok = False
        _CLK["last"] = f"Set-Date {off:+.0f}s " + ("ok" if ok else "lỗi")
        print(f"[🕒] w32tm không sửa được (mạng chặn giờ NTP?) — " + (f"đã chỉnh giờ Windows {-off:+.0f} giây theo giờ Supabase" if ok
              else "chỉnh giờ Windows lỗi (cần quyền admin) — vẫn tự bù khi tính giờ"), flush=True)
        notify(f"🕒 <b>{NODE_ID}</b>: đồng hồ máy chủ lệch {off:+.0f} giây — " + ("đã tự chỉnh giờ Windows theo giờ Supabase." if ok else
               "chưa chỉnh được giờ Windows (vẫn tự bù khi tính giờ). Vào máy chủ chỉnh giờ / bật đồng bộ giờ."))
        if ok: _CLK["s"].clear(); _CLK["off"] = 0.0

def _bg_apps():
    try:
        r = phonectl(["preinstall", "--all"])
        for ln in (r.stdout or "").splitlines():
            if ln.strip(): print("  ", ln.strip())
        phonectl(["perms"])
    except Exception as e: print("lỗi cài app sẵn / mở quyền APK:", e)

# ---------------- 23/11f · BẢN ĐANG CHẠY + TỰ CẬP NHẬT THEO MÁY CHỦ KHÁC ----------------
# Mỗi máy chủ ghi kết quả lần cập nhật gần nhất vào ~/logs/cap-nhat.json (sua-tat-ca.py ghi) và báo lên web trong metrics.sw.
# TỰ THEO: admin cập nhật 1 máy chủ (lệnh A hoặc nút Cập nhật trên web). Bản đó chạy ỔN ở máy chủ ấy đủ lâu (mặc định 20 phút: cập nhật
# sạch + dịch vụ còn sống, vẫn báo cáo đều) thì các máy chủ khác TỰ tải sua-tat-ca.py từ GitHub và chạy `--tu-dong` — chỉ khi bản trên GitHub
# ĐÚNG LÀ bản đã chạy ổn đó (không bao giờ tự cài bản chưa máy chủ nào chạy thử; chỉ cài đúng bản đang ở GitHub). Mỗi bản tự thử tối đa 2 lần; lệch
# giờ ngẫu nhiên tới 10 phút để các máy chủ không cập nhật cùng lúc. Lượt tự cập nhật KHÔNG đụng máy khách (chỉ thay file + bật lại dịch vụ).
# 24/11b · BẢN MỚI TỰ CÀI, KHÔNG CẦN AI BẤM: GitHub có bản mới mà chưa máy chủ nào chạy → máy chủ "THỬ TRƯỚC" (Windows, còn sống, ÍT MÁY
# KHÁCH NHẤT — mọi máy chủ đọc cùng bảng nên cùng chọn 1 máy) tự cài (hỏi GitHub 15 phút / lần). Chạy ổn đủ thời gian chờ → các máy chủ
# khác tự theo như trên. Bản thử hỏng (2 lần) → dừng ở đó, báo Telegram, các máy chủ khác KHÔNG cài bản đó.
# Tắt cho mọi máy chủ: web admin (settings.data.node_update.auto = false) · tắt riêng máy chủ này: TU_CAP_NHAT=0 trong cloudphone.conf.
CPD_VER = "10/12z"
SW_STATE_F = os.path.join(HOME, "logs", "cap-nhat.json")
SW_LOG_F = os.path.join(HOME, "logs", "cap-nhat.log")
SW_TRIES_F = os.path.join(HOME, "logs", "cap-nhat-tu-dong.json")
SUA_FILE = os.path.join(HOME, "sua-may-that.py")
_REPO_RAW_MAIN = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main"
_REPO_RAW_RX = re.compile(r"^https://raw\.githubusercontent\.com/lvhien205hn-eng/cloudblue/([A-Za-z0-9][A-Za-z0-9._-]{0,60})$")

def repo_raw(cfg=None):
    """05/12 · nguồn tải theo nhánh (REPO_RAW trong cloudphone.conf); sai hoặc trống → main."""
    v = (cfg.get("REPO_RAW") if isinstance(cfg, dict) else cfg) or ""
    v = str(v).strip().rstrip("/")
    return v if _REPO_RAW_RX.fullmatch(v) else _REPO_RAW_MAIN

def raw_candidates(base, path):
    """05/12 · danh sách URL raw [nhánh, main] (bỏ trùng khi base là main)."""
    b = repo_raw(base)
    p = str(path or "").lstrip("/")
    urls = [f"{b}/{p}"]
    m = f"{_REPO_RAW_MAIN}/{p}"
    if m not in urls:
        urls.append(m)
    return urls

def _sua_urls(cfg=None):
    """05/12 · danh sách URL tải sua-tat-ca.py theo nhánh REPO_RAW (quay về main nếu nhánh mất)."""
    base = repo_raw(CFG if cfg is None else cfg)
    out = []
    for ru in raw_candidates(base, "realphone/sua-may-that.py"):
        m = _REPO_RAW_RX.match(ru.rsplit("/realphone/", 1)[0])
        br = m.group(1) if m else "main"
        out.append((f"https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents/realphone/sua-may-that.py?ref={br}", {"Accept": "application/vnd.github.raw"}))
        out.append((ru, {}))
    return tuple(out)

SUA_URLS = (("https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents/realphone/sua-may-that.py?ref=main", {"Accept": "application/vnd.github.raw"}),
            ("https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main/realphone/sua-may-that.py", {}))
FOLLOW_ON = (not MAY_CHINH) and ((CFG.get("TU_CAP_NHAT", "1") or "1").strip() != "0")
FOLLOW_JITTER = _f("TU_CAP_NHAT_LECH_S", 600)     # lệch giờ ngẫu nhiên (giây) giữa các máy chủ
FOLLOW_TRIES = 2
FOLLOW_SKIP_S = 1800                              # GitHub chưa có đúng bản đó → 30 phút sau mới đối chiếu lại (không hỏi GitHub mỗi 5 phút)
_follow = {"due": 0.0, "for": None, "said": None, "skip": None, "skip_t": 0.0}
FIRST_CHECK_S = _f("TU_CAP_NHAT_THU_S", 900)     # 24/11b: máy chủ THỬ TRƯỚC hỏi GitHub có bản mới chưa — 15 phút / lần
_first = {"t": 0.0}

def sw_state():
    try:
        d = json.load(open(SW_STATE_F, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}

def sw_running(st=None):
    r = (sw_state() if st is None else st).get("running") or {}
    try: return bool(r) and time.time() - float(r.get("start") or 0) < 1800
    except (TypeError, ValueError): return False

def _small(x, n=1800):
    """x nếu viết ra JSON không quá n ký tự (metrics gửi 30 giây / lần — giữ gọn), không thì None."""
    try: return x if len(json.dumps(x, ensure_ascii=False)) <= n else None
    except (TypeError, ValueError): return None

def sw_tune(st):
    """27/11k · kết quả bước 3b / 3c của sua-tat-ca 27/11j+ (tối ưu như máy cài từ ISO + phần mềm trên máy + card) → web thẻ máy chủ."""
    tu = st.get("tune") if isinstance(st.get("tune"), dict) else {}
    iv = st.get("inv") if isinstance(st.get("inv"), dict) else {}
    cards = ((iv.get("gpu") or {}).get("cards") or []) if isinstance(iv.get("gpu"), dict) else []
    t2 = _small({k: tu.get(k) for k in ("ok", "did", "miss", "plan", "defender", "av", "whea")}) if tu else None
    fx = st.get("tune_fix") if isinstance(st.get("tune_fix"), dict) else None          # 27/11l: lần tối ưu có sửa gì (giữ cả khi các lần sau báo đủ)
    if t2 is not None and fx: t2["fix"] = _small({"at": fx.get("at"), "did": fx.get("did")}, 900)
    i2 = _small({"os": iv.get("os"), "emu": iv.get("emu"), "vga": iv.get("vga"), "adb": iv.get("adb"), "py": iv.get("py"), "tools": iv.get("clock_tools"),
                 "gpu": [{k: c.get(k) for k in ("name", "drv", "stuck", "why", "vram_full")} for c in cards[:2] if isinstance(c, dict)]}) if iv else None
    return t2, i2

# 19/12 #381/#384: điện thoại cài ở máy này cắm sang máy chủ máy thật khác là nhận ngay, không cần màn hình bấm « Cho phép gỡ lỗi USB »:
# mỗi máy chủ máy thật báo khoá ADB CÔNG KHAI (adbkey.pub — không phải khoá bí mật) ở metrics.sw.adb_pub; máy cài đọc về PEER_KEYS_F,
# ROM Tool nạp sẵn vào điện thoại lúc root.
PEER_KEYS_F = os.path.join(HOME, "logs", "peer-adb-keys.txt")
_ADB_PUB_RX = re.compile(r"[A-Za-z0-9+/]{600,800}={0,2}")
_peer_keys_t = [0.0]
def adb_pubs(paths=None):
    """Khoá ADB công khai có trên máy chủ này (bỏ tên máy đi kèm), tối đa 4."""
    if paths is None:
        paths = [os.path.join(os.path.expanduser("~"), ".android", "adbkey.pub"), os.path.join(HOME, ".android", "adbkey.pub")]
        ub = os.path.join(os.environ.get("SystemDrive", "C:") + os.sep, "Users")
        try: paths += [os.path.join(ub, u, ".android", "adbkey.pub") for u in sorted(os.listdir(ub))]
        except OSError: pass
        paths.append(os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "System32", "config", "systemprofile", ".android", "adbkey.pub"))
    out = []
    for f in paths:
        try:
            with open(f, encoding="utf-8", errors="replace") as h: w = (h.read(4000).split() or [""])[0]
        except OSError: continue
        if _ADB_PUB_RX.fullmatch(w) and w not in out: out.append(w)
    return out[:4]
def peer_keys_text(rows, me=None):
    """Hàm thuần: các dòng cloud_nodes → nội dung tệp khoá của máy chủ MÁY THẬT khác (khoá sai dạng thì bỏ)."""
    out = []
    for r in rows or []:
        sw = r.get("sw") if isinstance(r, dict) else None
        if not isinstance(sw, dict) or r.get("id") == me: continue
        if str(r.get("engine") or "").lower() != "none" and str(sw.get("channel") or "").lower() != "real": continue
        nid = re.sub(r"[^A-Za-z0-9_-]", "", str(r.get("id") or ""))[:32]
        for k in (sw.get("adb_pub") if isinstance(sw.get("adb_pub"), list) else [])[:4]:
            if isinstance(k, str) and _ADB_PUB_RX.fullmatch(k): out.append(f"{k} cloudblue@{nid}")
    return "\n".join(out) + ("\n" if out else "")
def peer_keys_sync(every=600):
    """10 phút / lần: lấy khoá của các máy chủ máy thật khác. Lỗi mạng / chưa ai báo → giữ tệp cũ."""
    if time.time() - _peer_keys_t[0] < every: return
    _peer_keys_t[0] = time.time()
    try:
        txt = peer_keys_text(sb("GET", "cloud_nodes?select=id,engine,sw:metrics->sw") or [], NODE_ID)
        if txt:
            with open(PEER_KEYS_F + ".tmp", "w", encoding="utf-8") as h: h.write(txt)
            os.replace(PEER_KEYS_F + ".tmp", PEER_KEYS_F)
    except Exception as e: print("lỗi lấy khoá ADB máy chủ khác:", repr(e)[:120])

def vpn_info():
    """02/01r8 · #185: tình trạng công cụ « Thay đổi IP máy » của máy chủ này (metrics.sw.vpn) → admin xem được mọi máy chủ một lượt."""
    try:
        v = _get_cbvpnctl()
        return _small(v.kham(HOME), 600) if v is not None and hasattr(v, "kham") else None
    except Exception: return None

def sw_info():
    """Phần báo lên web (metrics.sw): bản đang chạy, lúc cài, cập nhật sạch không, đang cập nhật không (+ 27/11k: tối ưu như ISO, phần mềm trên máy)."""
    st = sw_state(); last = st.get("last") if isinstance(st.get("last"), dict) else None
    tu, iv = sw_tune(st)
    return {"adb_pub": adb_pubs(), "ver": st.get("ver"), "at": st.get("at"), "upd": bool(st.get("upd")), "ok": bool(st.get("ok")), "auto": bool(st.get("auto")),
            "run": sw_running(st), "last": last, "cpd": CPD_VER, "channel": "real", "follow": FOLLOW_ON, "first": False, "real_first": True, "win": WIN, "tune": tu, "inv": iv,
            "home": home_info(), "brand": brand_info(), "vpn": vpn_info(), "feat": (_small(st.get("feat"), 700) if isinstance(st.get("feat"), dict) else None)}   # 03/12h: công tắc chức năng (sua-tat-ca tự bật lại)

# 03/12b · 🏠 CLOUDBLUE HOME (màn hình chính riêng trong máy khách) + 🔒 tách ổ chung của giả lập + 🔎 quét nhãn giả lập:
#   công tắc web admin settings.data.launcher_on:
#     true     → MỌI máy: ghi C:\blue\launcher.on ("*", phonectl làm lúc máy bật) + ~2 phút / lần "phonectl launcher --all --guard"
#                (máy chưa có / khách gỡ / khách đổi lại màn hình chính cũ → cài + đặt lại; máy còn gắn ổ chung → tách)
#     "admin"  → THỬ TRƯỚC: chỉ các máy của tài khoản admin nằm trên máy chủ này (launcher.on ghi tên các máy đó)
#     "new"    → 03/12d · CHỈ MÁY MỚI: máy được TẠO (mua mới / đổi máy) từ mốc settings.data.launcher_since trở đi; máy cũ của khách không đụng.
#                Máy mới có giao diện trong ~2 phút sau khi tạo xong (lượt canh kế tiếp), các lần bật sau cài ngay lúc bật.
#     "boot"   → 03/12f · MÁY MỚI + MÁY KHỞI ĐỘNG LẠI: mọi máy được đổi sang giao diện mới ở LẦN BẬT KẾ TIẾP (mua mới, đổi Android, khách khởi động
#                lại, máy ngủ được bật lại) — launcher.on = "*" (phonectl làm lúc máy bật) + lượt canh "--since <mốc>" bắt các lần khởi động lại không
#                qua phonectl (theo số giây Android đã chạy). Máy cũ ĐANG CHẠY từ trước mốc launcher_since không bị đụng cho tới khi khởi động lại.
#     "remove" → gỡ khỏi mọi máy, trả màn hình chính gốc · còn lại → không đụng.
#   LAUNCHER=1 / 0 trong cloudphone.conf thắng công tắc web (máy chủ luôn dùng / không dùng).
#   brandscan (chỉ đọc thông tin hệ thống): chạy 1 lần cho mỗi bản phonectl, kết quả báo lên metrics.sw.brand trong 3 ngày rồi tự thôi báo.
LCH_FLAG = os.path.join(HOME, "launcher.on"); BRAND_F = os.path.join(HOME, "logs", "brand-scan.json"); HOME_ST_F = os.path.join(HOME, "logs", "home-status.json")
_lch = {"mode": None, "scan": 0.0, "names": None}
def launcher_mode(site):
    """Hàm thuần (bộ thử gọi thẳng): settings.data → "on" | "admin" | "remove" | "" (không đụng)."""
    v = (site or {}).get("launcher_on")
    return "on" if v is True else v if v in ("admin", "remove", "new", "boot") else ""
_SINCE_RX = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|[+-]\d{2}:\d{2})")
def launcher_since(site):
    """Mốc "máy mới" (giờ ISO do web ghi lúc admin chọn Chỉ máy mới). Thiếu / sai dạng → "" (không máy nào được tính là mới — an toàn)."""
    s = str((site or {}).get("launcher_since") or "")
    return s if _SINCE_RX.fullmatch(s) else ""
def _home_names(mode="admin", since=""):
    """Tên máy ảo (đang hoạt động, nằm trên máy chủ này) được áp dụng: "admin" = máy của tài khoản admin (tối đa 20) · "new" = máy tạo từ mốc since."""
    base = f"cloud_phones?node=eq.{urllib.parse.quote(NODE_ID, safe='')}&status=eq.active"
    okn = lambda r: r.get("container") and re.fullmatch(r"[\w.-]{1,64}", r["container"])
    if mode == "new":
        if not since: return []
        rows = sb("GET", base + f"&created_at=gte.{urllib.parse.quote(since, safe='')}&select=container&limit=1000") or []
        return sorted({r["container"] for r in rows if okn(r)})
    ads = {r.get("id") for r in (sb("GET", "profiles?role=eq.admin&select=id") or [])}
    rows = sb("GET", base + "&select=container,user_id") or []
    return sorted({r["container"] for r in rows if okn(r) and r.get("user_id") in ads})[:20]
def _home_flag(want):
    """want: None = không có file · "*" = mọi máy · [tên…] = chỉ các máy đó."""
    txt = None if want is None else want if isinstance(want, str) else "\n".join(want)
    try:
        try:
            with open(LCH_FLAG, encoding="utf-8") as h: cur = h.read()
        except OSError: cur = None
        if txt is None:
            if cur is not None: os.remove(LCH_FLAG)
        elif cur != txt:
            with open(LCH_FLAG + ".new", "w", encoding="utf-8") as h: h.write(txt)
            os.replace(LCH_FLAG + ".new", LCH_FLAG)
    except OSError as e: print("lỗi ghi công tắc CloudBlue Home:", e)
def _home_run(args):
    try:
        r = subprocess.run(["python3", PHONECTL, "launcher"] + args, capture_output=True, text=True, timeout=1500)
        for ln in ((r.stdout or "") + (r.stderr or "")).splitlines():
            if ln.strip().startswith(("🏠", "🔒", "🙈", "⚠", "LAUNCHER_KQ")) or "CloudBlue Home" in ln: print("[home]", ln.strip())
    except Exception as e: print("lỗi canh CloudBlue Home:", e)
def _bg_home():
    conf = str(CFG.get("LAUNCHER", "") or "").strip()
    try:
        site = (sb("GET", "settings?id=eq.1&select=data") or [{}])[0].get("data") or {}
        mode, since = launcher_mode(site), launcher_since(site); _lch["since"] = since
    except Exception as e: print("lỗi đọc công tắc CloudBlue Home:", e); mode, since = _lch["mode"] or "", _lch.get("since") or ""
    if mode != _lch["mode"]:
        if _lch["mode"] is not None or mode:
            print("🏠 CloudBlue Home: " + {"on": "BẬT cho MỌI máy — máy đang chạy được cài ngay, máy bật sau tự cài, khách đổi / gỡ thì tự đặt lại; tách ổ chung của giả lập",
                                          "admin": "THỬ trên máy của tài khoản admin", "new": "CHỈ MÁY MỚI (máy tạo / đổi từ mốc admin chọn) — máy cũ của khách không đụng",
                                          "boot": "MÁY MỚI + MÁY KHỞI ĐỘNG LẠI — máy cũ đang chạy giữ nguyên tới lần khởi động lại kế tiếp", "remove": "GỠ — trả màn hình chính gốc cho mọi máy"}.get(mode, "thôi canh (máy đã cài giữ nguyên)"))
        _lch["mode"] = mode
    names = None
    if mode in ("admin", "new") and conf not in ("0", "1"):
        try: names = _home_names(mode, since)
        except Exception as e: print("lỗi đọc danh sách máy áp dụng:", e); names = _lch["names"] or []
        _lch["names"] = names
    _home_flag("*" if mode in ("on", "boot") else names if mode in ("admin", "new") and names else None)
    if conf == "0": pass
    elif conf == "1" or mode == "on": _home_run(["--all", "--guard"])
    elif mode == "boot":
        try: ep = int(parse_dt(since).timestamp()) if since else 0
        except Exception: ep = 0
        if ep > 0: _home_run(["--all", "--guard", "--since", str(ep)])     # chưa có mốc → chỉ đổi lúc máy bật qua phonectl (launcher.on = "*")
    elif mode in ("admin", "new"):
        if names: _home_run(["--all", "--flagged", "--guard"])     # 1 lượt cho mọi máy có tên trong launcher.on
    elif mode == "remove": _home_run(["--all", "--off", "--guard"])
    if time.time() - _lch["scan"] > 21600:                      # 6 giờ hỏi lại 1 lần: chưa có kết quả của bản phonectl này → quét
        _lch["scan"] = time.time()
        try:
            try:
                with open(BRAND_F, encoding="utf-8") as h: old = json.load(h)
            except (OSError, ValueError): old = {}
            with open(PHONECTL, encoding="utf-8") as h: m = re.search(r'^PCTL_SUB = "([^"]+)"', h.read(), re.M)
            if m and (old.get("pctl") != m.group(1) or not old.get("scans")):
                r = subprocess.run(["python3", PHONECTL, "brandscan", "--quiet"], capture_output=True, text=True, timeout=600)
                print("[quét nhãn]", ((r.stdout or "").strip().splitlines() or ["(không có kết quả)"])[-1])
        except Exception as e: print("lỗi quét nhãn:", e)
def home_info(now=None):
    """Tình trạng CloudBlue Home + tách ổ chung cho web admin (metrics.sw.home): chế độ + kết quả lượt canh gần nhất (≤ 15 phút)."""
    d = {"mode": _lch["mode"] or ""}
    try:
        with open(HOME_ST_F, encoding="utf-8") as h: j = json.load(h)
        if (now or time.time()) - float(j.get("at", 0)) < 900:
            d.update({k: j.get(k) for k in ("at", "all", "n", "ok", "ver", "sh_ok", "sh_bad", "skip", "lbl_bad", "lbl", "why")})   # 03/12j: + lý do từng máy chưa tách / chưa ẩn được
    except Exception: pass
    return d
def brand_info(now=None):
    """Kết quả brandscan cho web admin (metrics.sw.brand) — chỉ báo trong 3 ngày sau khi quét, cắt gọn ≤ ~9 KB."""
    try:
        with open(BRAND_F, encoding="utf-8") as h: j = json.load(h)
        if (now or time.time()) - float(j.get("at", 0)) > 259200: return None
        sc = [{k: str(v)[:900] for k, v in (x or {}).items() if v} for x in (j.get("scans") or [])[:3]]
        while len(json.dumps(sc, ensure_ascii=False)) > 9000 and any(len(v) > 200 for x in sc for v in x.values()):
            sc = [{k: v[:max(200, len(v) * 2 // 3)] for k, v in x.items()} for x in sc]
        return {"at": int(j.get("at", 0)), "scans": sc}
    except Exception:
        return None

def follow_conf(site=None):
    """(đang bật tự theo?, số phút bản mới phải chạy ổn) — web admin đặt ở settings.data.node_update; chưa đặt: bật, 20 phút."""
    if site is None: site = ((sb("GET", "settings?id=eq.1&select=data") or [{}])[0].get("data") or {})
    nu = site.get("node_update") if isinstance(site.get("node_update"), dict) else {}
    try: soak = max(5.0, min(1440.0, float(nu.get("soak_min", 20))))
    except (TypeError, ValueError): soak = 20.0
    return nu.get("auto", True) is not False, soak

def _is_real_node_row(r):
    """15/12r1 · #192: Máy chủ Máy Thật (EMU=none) CHỈ theo dõi các máy chủ Máy Thật khác (engine=none / channel=real), tách biệt 100% khỏi Cloud Phone."""
    if not isinstance(r, dict): return False
    if str(r.get("engine") or "").strip().lower() == "none": return True
    sw = (r.get("metrics") or {}).get("sw") or {}
    return str(sw.get("channel") or "").strip().lower() == "real"

def follow_cands(me_ver, rows, t_now, soak_min, me=None):
    """Các bản (khác bản của mình) đang chạy ỔN ở máy chủ MÁY THẬT khác còn sống (engine=none / channel=real)."""
    out = set(); me = NODE_ID if me is None else me
    for r in rows or []:
        try:
            if r.get("id") == me or not _is_real_node_row(r): continue
            if (now() - parse_dt(r.get("updated_at"))).total_seconds() > 180: continue
            sw = (r.get("metrics") or {}).get("sw") or {}
            v, at = sw.get("ver"), sw.get("at")
            if not v or not isinstance(v, str) or v == me_ver or not sw.get("upd") or sw.get("run") or not at: continue
            if t_now - float(at) < soak_min * 60: continue
            out.add(v)
        except Exception:
            continue
    return out

def sua_fetch(get=None):
    """Tải sua-tat-ca.py mới nhất từ GitHub (như lệnh A) → (nội dung, bản). Không tải được / file lạ → ném lỗi."""
    def _get(url, h):
        req = urllib.request.Request(url, headers=dict({"User-Agent": "cloudblue-sua-may-that", "Cache-Control": "no-cache"}, **h))
        with urllib.request.urlopen(req, timeout=60) as r: return r.read()
    for url, h in (_sua_urls(CFG) if "_sua_urls" in globals() and "CFG" in globals() else SUA_URLS):
        try: data = (get or _get)(url, h)
        except Exception: continue
        m = re.search(rb'^VER = "([0-9a-z/]{3,12})"', data or b"", re.M)
        if data and len(data) > 20000 and b"cloudblue-sua-may-that" in data and m:
            try: compile(data.decode("utf-8"), "sua-tat-ca.py", "exec")
            except Exception: continue
            g, g0 = gen_of(data), sua_gen_local()
            if g < g0:                                   # 03/12a: có người tải nhầm bản CŨ lên GitHub (đã bị 30/11 + 02/12) → không chạy, không hạ lớp bảo vệ
                raise RuntimeError(f"sua-tat-ca.py trên GitHub là bản CŨ HƠN bản máy này đã chạy (số đời {g} < {g0}) — không chạy; tải lại bản mới lên GitHub")
            return data, m.group(1).decode()
    raise RuntimeError("chưa tải được sua-tat-ca.py từ GitHub")

GEN0 = 2026120301                                  # đời đầu tiên có số đời — sua-tat-ca.py trên GitHub phải ≥ (bản cũ hơn không có dòng cb-gen)
GEN_RX = re.compile(rb"cb-gen:\s*(\d{8,12})")
def gen_of(data):
    """03/12a · số đời ghi trong file máy chủ (dòng "cb-gen: <số>") — file cũ chưa có dòng này = 0."""
    m = GEN_RX.search(data or b"")
    return int(m.group(1)) if m else 0

def sua_gen_local():
    """Số đời của sua-tat-ca.py máy này chạy gần nhất (file nằm cạnh cloudphoned.py) · chưa có / đọc lỗi / bản cũ chưa có số đời → GEN0."""
    try:
        with open(SUA_FILE, "rb") as h: return max(GEN0, gen_of(h.read(200000)))
    except OSError:
        return GEN0

def _tries_load():
    try:
        d = json.load(open(SW_TRIES_F, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}

def follow_step(t_now=None, get=None, spawn=None, rows=None, site=None, rnd=random.uniform):
    """1 nhịp tự theo (gọi ~5 phút / lần). Trả chữ cho biết đã làm gì: "off" · "run" · "none" · "wait" · "nomatch" · "tries" · "go <bản>"
       · "first <bản>" (24/11b: máy này thử trước bản mới trên GitHub)."""
    t_now = time.time() if t_now is None else t_now
    if not FOLLOW_ON: return "off"
    st = sw_state(); me_ver = st.get("ver")
    if sw_running(st): return "run"
    auto, soak = follow_conf(site)
    if not auto: _follow["due"] = 0.0; return "off"
    if rows is None: rows = sb("GET", "cloud_nodes?select=id,metrics,updated_at,phones,engine") or []
    r = first_step(t_now, me_ver, rows, get, spawn)              # 24/11b: GitHub có bản mới chưa máy chủ nào chạy → máy chủ ít khách nhất tự cài thử
    if r != "none": return r
    cands = follow_cands(me_ver, rows, t_now, soak)
    if not cands: _follow["due"] = 0.0; _follow["for"] = None; return "none"
    key = ",".join(sorted(cands))
    if _follow["skip"] == (key, me_ver) and t_now < _follow["skip_t"]: return "nomatch"      # vừa đối chiếu: GitHub không phải bản đó → chưa hỏi lại
    if not _follow["due"] or _follow["for"] != key:           # vừa thấy bản khác chạy ổn ở máy chủ khác → hẹn giờ lệch ngẫu nhiên rồi đối chiếu GitHub
        _follow["due"] = t_now + rnd(0, max(0.0, FOLLOW_JITTER)); _follow["for"] = key
        print(f"[tự cập nhật] máy chủ khác đang chạy ổn bản {key} (máy này: {me_ver or '?'}) → ~{max(0, _follow['due'] - t_now) / 60:.0f} phút nữa đối chiếu với GitHub, đúng bản đó thì tự cập nhật")
    if t_now < _follow["due"]: return "wait"
    data, ver = sua_fetch(get)
    if ver == me_ver or ver not in cands:                       # GitHub chưa có / không phải bản đã chạy ổn đó → không làm gì
        _follow["due"] = 0.0; _follow["skip"] = (key, me_ver); _follow["skip_t"] = t_now + FOLLOW_SKIP_S
        print(f"[tự cập nhật] GitHub đang là bản {ver}" + (" = bản máy này đang chạy" if ver == me_ver else " — chưa máy chủ nào chạy ổn bản đó") + " → không làm gì")
        return "nomatch"
    return follow_go(data, ver, spawn, f"bản {ver} đã chạy ổn ở máy chủ khác ≥ {soak:g} phút")

def follow_go(data, ver, spawn=None, why=""):
    """Cài bản ver (data = sua-tat-ca.py vừa tải từ GitHub): tối đa FOLLOW_TRIES lần / bản; ghi file + chạy `--tu-dong` TÁCH RỜI
       (lượt đó tắt + bật lại chính cloudphoned). Trả "go <bản>" · "tries" (đã thử đủ lần → thôi, báo admin 1 lần)."""
    tries = _tries_load(); n = int(tries.get(ver) or 0)
    if n >= FOLLOW_TRIES:
        if _follow["said"] != ver:
            _follow["said"] = ver
            print(f"[tự cập nhật] đã tự thử bản {ver} {n} lần mà chưa xong — thôi tự thử, chạy lệnh A bằng tay ở máy chủ này")
            try: notify(f"⚠️ <b>{NODE_ID}</b>: tự cập nhật lên bản {ver} {n} lần chưa xong — vào máy chủ chạy lệnh A (hoặc bấm 🛠 Quản lý › Cập nhật trên web).")
            except Exception: pass
        return "tries"
    tries[ver] = n + 1
    try:
        os.makedirs(os.path.dirname(SW_TRIES_F), exist_ok=True)
        with open(SW_TRIES_F, "w", encoding="utf-8") as f: json.dump({k: v for k, v in list(tries.items())[-20:]}, f)
    except Exception as e: print("lỗi ghi sổ tự cập nhật:", e)
    with open(SUA_FILE + ".new", "wb") as f: f.write(data)
    os.replace(SUA_FILE + ".new", SUA_FILE)
    cmd = [sys.executable, "-u", SUA_FILE, "--tu-dong"]
    print(f"[tự cập nhật] {why} → tự cập nhật máy chủ này lên {ver} (lần {n + 1}/{FOLLOW_TRIES}); nhật ký: logs/cap-nhat.log")
    if spawn: spawn(cmd)
    else:
        lf = open(SW_LOG_F, "wb")
        try:
            kw = {"creationflags": 0x08000000 | 0x00000200} if WIN else {"start_new_session": True}      # tách rời: lượt này sẽ tắt + bật lại chính cloudphoned
            subprocess.Popen(cmd, cwd=HOME, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **kw)
        finally:
            lf.close()
    _follow["due"] = 0.0; _follow["for"] = None
    return "go " + ver

CPAPI_REPAIR_MIN_S = 3600

def check_real_cpapi_on_startup(home=None, now_ts=None, spawn=None, min_interval_s=CPAPI_REPAIR_MIN_S):
    """17/12r6 · Lúc khởi động máy chủ Máy Thật: nếu HOME/cpapi.py thiếu def real_reboot_run(
    → in cảnh báo và gọi sua-may-that.py --tu-dong tách rời, tối đa 1 lần/giờ (ghi dấu thời gian vào logs/)."""
    base = home or HOME
    cpapi_p = os.path.join(base, "cpapi.py")
    if not os.path.isfile(cpapi_p):
        return "missing"
    try:
        data = open(cpapi_p, "rb").read()
    except OSError:
        return "err"
    if b"def real_reboot_run(" in data and b'act == "cp-selftest"' not in data:
        return "ok"
    print("⚠ cpapi.py đang là bản Cloud Phone", flush=True)
    t_now = time.time() if now_ts is None else float(now_ts)
    logs_d = os.path.join(base, "logs")
    stamp_p = os.path.join(logs_d, "cpapi-real-repair.ts")
    try:
        last_t = float(open(stamp_p, encoding="utf-8").read().strip() or 0)
    except Exception:
        last_t = 0.0
    if last_t > 0 and (t_now - last_t) < float(min_interval_s):
        return "cooldown"
    try:
        os.makedirs(logs_d, exist_ok=True)
        tmp = stamp_p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(str(int(t_now)))
        os.replace(tmp, stamp_p)
    except OSError:
        pass
    sua_p = os.path.join(base, "sua-may-that.py")
    cmd = [sys.executable, "-u", sua_p, "--tu-dong"]
    if spawn is not None:
        spawn(cmd)
        return "spawned"
    if not os.path.isfile(sua_p):
        try:
            sdata, _ver = sua_fetch()
            with open(sua_p + ".new", "wb") as f:
                f.write(sdata)
            os.replace(sua_p + ".new", sua_p)
        except Exception as e:
            print(f"[cpapi-guard] chưa tải được sua-may-that.py: {e}", flush=True)
            return "no_sua"
    try:
        os.makedirs(logs_d, exist_ok=True)
        lf = open(os.path.join(logs_d, "cap-nhat.log"), "ab")
        try:
            kw = {"creationflags": 0x08000000 | 0x00000200} if WIN else {"start_new_session": True}
            subprocess.Popen(cmd, cwd=base, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **kw)
        finally:
            lf.close()
        return "spawned"
    except Exception as e:
        print(f"[cpapi-guard] không chạy được sua-may-that.py --tu-dong: {e}", flush=True)
        return "err"

def _live(rows):
    """Các dòng cloud_nodes của máy chủ CÒN SỐNG (báo cáo trong 3 phút gần nhất)."""
    out = []
    for r in rows or []:
        try:
            if (now() - parse_dt(r.get("updated_at"))).total_seconds() <= 180: out.append(r)
        except Exception: continue
    return out

def first_pick(rows):
    """24/11b · máy chủ THỬ TRƯỚC bản mới: máy chủ Windows còn sống, chạy cloudphoned biết thử trước (sw.first), không tắt tự cập nhật,
       ÍT MÁY KHÁCH NHẤT (bằng nhau: mã nhỏ hơn). Mọi máy chủ đọc cùng 1 bảng → cùng chọn 1 máy. Trả mã máy chủ (None = không có)."""
    best = None
    for r in _live(rows):
        try:
            if not _is_real_node_row(r): continue
            sw = (r.get("metrics") or {}).get("sw") or {}
            if sw.get("real_first") is not True or sw.get("win") is False or sw.get("follow") is False: continue
            k = (int(float(r.get("phones") or 0)), str(r.get("id") or ""))
            if best is None or k < best: best = k
        except Exception: continue
    return best[1] if best else None

def first_step(t_now, me_ver, rows, get=None, spawn=None):
    """24/11b · phần THỬ TRƯỚC của mỗi nhịp tự cập nhật (chạy trước phần tự theo). Chỉ máy chủ được chọn (first_pick) mới hỏi GitHub, 15 phút / lần.
       GitHub có bản KHÁC bản đang chạy mà chưa máy chủ nào chạy / thử bản đó → tự cài (≤ 2 lần / bản). Máy chủ khác đang cập nhật dở → chờ.
       Trả "none" · "first <bản>" · "tries"."""
    live = _live(rows)
    if first_pick(live) != NODE_ID: return "none"
    if any(((r.get("metrics") or {}).get("sw") or {}).get("run") for r in live if r.get("id") != NODE_ID): return "none"
    if _first["t"] and t_now - _first["t"] < FIRST_CHECK_S: return "none"
    _first["t"] = t_now
    data, ver = sua_fetch(get)
    if ver == me_ver: return "none"
    for r in live:                                       # đã có máy chủ chạy / đang thử / thử hỏng bản này → để luật tự theo lo (chạy ổn đủ lâu mới theo)
        if r.get("id") == NODE_ID or not _is_real_node_row(r): continue   # 03/01r1
        sw = (r.get("metrics") or {}).get("sw") or {}
        if sw.get("ver") == ver or (isinstance(sw.get("last"), dict) and sw["last"].get("ver") == ver): return "none"
    r = follow_go(data, ver, spawn, f"GitHub có bản mới {ver} (máy này: {me_ver or '?'}), chưa máy chủ nào chạy — máy này ít khách nhất nên "
                                    f"THỬ TRƯỚC; chạy ổn đủ lâu thì các máy chủ khác tự theo")
    return ("first " + ver) if r.startswith("go ") else r

def _bg_follow():
    try: follow_step()
    except Exception as e: print("lỗi tự cập nhật:", e)

# ---------------- 30/11a · VPS trung chuyển nội địa (vnrelay.py) ----------------
# vnrelay.py tự cài / tự sửa đường qua VPS trong nước theo cấu hình ở bảng riêng cloud_relay (SQL v73): máy chủ mới tự có, admin đổi mã
# FRP / tắt trên web → tự theo, frpc chết → bật lại. Ở đây chỉ GỌI file đó ~30 phút / lần (luồng riêng) và báo trạng thái lên web.
# Tắt riêng máy chủ này: RELAY_AUTO=0 trong cloudphone.conf.
RELAY_FILE = os.path.join(HOME, "vnrelay.py")
RELAY_STATE_F = os.path.join(HOME, "logs", "relay.json")
RELAY_LOG_F = os.path.join(HOME, "logs", "relay.log")
RELAY_AUTO = (CFG.get("RELAY_AUTO", "1") or "1").strip() != "0" and not may_chinh(CFG)   # 05/12: máy chính (MAY_CHINH=1) không cài VPS trung chuyển
RELAY_EVERY_S = 1800
RELAY_MIN_S = 120                                   # 11/12i: vnrelay xin gọi lại sớm (next_s trong relay.json) — kẹp 120..1800 giây
_relay_t = [0.0]
_relay_nx = {"t": None, "p": None, "s": RELAY_EVERY_S}   # 11/12i: next_s vừa đọc (đọc lại relay.json sau ≤ 15 giây)

def relay_every(now_t=None, path=None):
    """11/12i · chu kỳ gọi vnrelay (giây) = next_s vnrelay ghi trong logs/relay.json (1800 bình thường · 300 đang đi trung chuyển dự phòng / chờ
       vắng khách · 120 vừa chuyển / dòng đang đi vừa hỏng), kẹp 120..1800. Đọc file tối đa 1 lần / 15 giây. Không có / hỏng → 1800."""
    now_t = time.time() if now_t is None else now_t
    p = path or RELAY_STATE_F
    if _relay_nx["p"] == p and _relay_nx["t"] is not None and abs(now_t - _relay_nx["t"]) < 15: return _relay_nx["s"]
    s = RELAY_EVERY_S
    try:
        with open(p, encoding="utf-8") as f: v = json.load(f).get("next_s")
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v: s = int(min(RELAY_EVERY_S, max(RELAY_MIN_S, v)))
    except Exception: pass
    _relay_nx.update(t=now_t, p=p, s=s)
    return s

def relay_due(n, now_t):
    """11/12h · tới lượt gọi vnrelay chưa: vòng thứ 12 (~3 phút sau khi bật) rồi cứ đủ chu kỳ giây ĐỒNG HỒ THẬT
       (trước đếm vòng → máy chủ vòng chậm vài giờ mới chạy). 11/12i: chu kỳ = relay_every() (next_s của vnrelay, 120..1800 giây;
       lỗi gì cũng → RELAY_EVERY_S). Tới lượt → ghi mốc, trả True."""
    try: every = relay_every(now_t)
    except Exception: every = RELAY_EVERY_S
    if n == 12 or (n > 12 and abs(now_t - _relay_t[0]) >= every):
        _relay_t[0] = now_t; return True
    return False

# 11/12i · DÒ NHANH trung chuyển đang dùng (~60 giây / lần, luồng riêng): vnrelay 30 phút mới chạy 1 lần → trung chuyển chết (VD trung chuyển nhà mất
# điện / mất mạng) thì khách phải chờ lâu. Ở đây chỉ nối TCP tới frps (serverAddr:serverPort trong frp/frpc.toml); hỏng 2 lần liền → cho vnrelay chạy
# ngay ở vòng kế (chuyển sang trung chuyển khác / tạm đỗ) — tối đa 1 lần / 300 giây. KHÔNG in địa chỉ.
RELAY_TOML_F = os.path.join(HOME, "frp", "frpc.toml")
RELAY_FAST_BAD = 2
RELAY_FAST_GAP = 300
_relay_fast = {"bad": 0, "kick": None}

def relay_frps(path=None):
    """(địa chỉ, cổng) frps của trung chuyển đang dùng — đọc serverAddr / serverPort trong frp/frpc.toml (vnrelay ghi). Không có → None."""
    try:
        with open(path or RELAY_TOML_F, encoding="utf-8-sig", errors="replace") as f: s = f.read(65536)
    except OSError: return None
    a = re.search(r"(?m)^\s*serverAddr\s*=\s*[\"']?([^\"'\s#]+)", s)
    p = re.search(r"(?m)^\s*serverPort\s*=\s*[\"']?(\d{1,5})", s)
    port = int(p.group(1)) if p else 7000
    return (a.group(1).strip("[]"), port) if a and 1 <= port <= 65535 else None

def relay_fast(now_t=None, conn=None, state_path=None, toml_path=None):
    """Chỉ dò khi relay.json báo đang đi trung chuyển (st "on"). Nối TCP 3 giây tới frps; hỏng 2 lần liền → _relay_t[0] = 0 (vnrelay chạy ở vòng
       kế) — tối đa 1 lần / RELAY_FAST_GAP giây. → True khi vừa kích vnrelay."""
    now_t = time.time() if now_t is None else now_t
    try:
        with open(state_path or RELAY_STATE_F, encoding="utf-8") as f: on = json.load(f).get("st") == "on"
    except Exception: on = False
    tg = relay_frps(toml_path) if on else None
    if not tg:
        _relay_fast["bad"] = 0; return False
    try:
        (conn or socket.create_connection)(tg, timeout=3).close()
        _relay_fast["bad"] = 0; return False
    except (OSError, ValueError, TypeError): pass
    _relay_fast["bad"] += 1
    k = _relay_fast["kick"]
    if _relay_fast["bad"] < RELAY_FAST_BAD or (k is not None and abs(now_t - k) < RELAY_FAST_GAP): return False
    _relay_fast.update(bad=0, kick=now_t); _relay_t[0] = 0.0
    print("🛰 trung chuyển đang dùng không trả lời %d lần liền → cho vnrelay kiểm / chuyển trung chuyển ngay" % RELAY_FAST_BAD)
    return True

def _bg_relayfast():
    try: relay_fast()
    except Exception as e: print("lỗi dò nhanh trung chuyển:", type(e).__name__)

def relay_info(path=None):
    """Trạng thái VPS trung chuyển của máy chủ này (vnrelay.py ghi logs/relay.json) → web (thẻ máy chủ). Chưa có gì → None."""
    try:
        with open(path or RELAY_STATE_F, encoding="utf-8") as f: d = json.load(f)
    except Exception: return None
    if not isinstance(d, dict) or not d.get("st"): return None
    out = {k: d[k] for k in ("st", "n", "t", "ver", "parked") if d.get(k) is not None}
    if d.get("msg"): out["msg"] = str(d["msg"])[:160]
    for k in ("rtt", "mbps", "rtt_max", "mbps_min"):          # 03/12m: số đo đường máy chủ ↔ VPS (vnrelay đo mỗi lượt) — chỉ nhận SỐ
        if isinstance(d.get(k), (int, float)) and not isinstance(d.get(k), bool) and 0 <= d[k] < 1e6: out[k] = round(float(d[k]), 1)
    if d.get("udp") in (1, True): out["udp"] = 1                     # 06/12f: vnrelay 06/12e mở đường UDP (WebRTC) qua VPS → thẻ máy chủ "📶 UDP"
    r_ = d.get("rid")                                                # 11/12i: đang đi trung chuyển nào (VPS r1 / nhà h1…) — KHÔNG gửi địa chỉ / mã
    if isinstance(r_, int) and not isinstance(r_, bool) and 1 <= r_ <= 1000: out["rid"] = r_
    if d.get("kind") in ("vps", "home"): out["kind"] = d["kind"]
    h_ = d.get("host")
    if (isinstance(h_, str) and len(h_) <= 80 and re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?)+", h_)
            and re.search(r"\.[a-z][a-z0-9-]*\Z", h_)): out["host"] = h_     # chỉ TÊN MIỀN (đuôi bắt đầu bằng chữ) — lỡ nhập IP thì không gửi web
    ns_ = d.get("next_s")
    if isinstance(ns_, int) and not isinstance(ns_, bool) and 0 < ns_ <= 86400: out["next_s"] = ns_
    sn_ = d.get("seen")                                              # 11/12i·d: lần dò từng trung chuyển (cả trung chuyển nhà đang TẮT) → web "h1 nối được
    if isinstance(sn_, dict):                                        #   từ N/M máy chủ" — CHỈ {rid: {ok, t, u?, same?}}, không địa chỉ / mã, tối đa 20 dòng
        sv = {}
        for k, v in sn_.items():
            if len(sv) >= 20: break
            t_ = v.get("t") if isinstance(v, dict) else None
            if (isinstance(k, str) and re.fullmatch(r"[0-9]{1,4}", k) and 1 <= int(k) <= 1000 and isinstance(v, dict) and isinstance(v.get("ok"), bool)
                    and isinstance(t_, int) and not isinstance(t_, bool) and 1e9 < t_ < 4e9):
                sv[str(int(k))] = {"ok": v["ok"], "t": t_}
                for x_ in ("u", "same"):                             # 11/12j: u = STUN 3478 của trạm nhà trả lời · same = máy chủ cùng mạng với trạm (CHỈ nhận bool)
                    if isinstance(v.get(x_), bool): sv[str(int(k))][x_] = v[x_]
        if sv: out["seen"] = sv
    return out

# ---------------- 03/12m · SỔ KHỞI ĐỘNG LẠI + SỔ ĐƯỜNG NỐI → thẻ máy chủ trên web admin ----------------
# phonectl ghi logs/restarts.jsonl (mỗi lần 1 máy bị tắt-bật lại: lúc, tên máy, lệnh, hàm ra lệnh) · bluestream ghi logs/routes.json (khách / máy PC
# cho thuê đang vào trạm bằng đường nào). Ở đây chỉ ĐỌC + tóm tắt gọn để gửi web — không đổi cách chạy máy.
RS_LOG_F = os.path.join(HOME, "logs", "restarts.jsonl")
ROUTES_F = os.path.join(HOME, "logs", "routes.json")
ROUTE_KEYS = ("lan", "pub", "vps", "cf", "?")
VT_KEYS = ("turn", "frp", "direct", "udp", "tcp", "park", "fall", "cut", "cong", "hold")     # 10/12ac: "hold" = phiên UDP bắt đầu giữ trần (hạ ≥ 3 lần / 10 phút)

def restart_info(path=None, now=None):
    """Tóm tắt 24 giờ: {n24 lần khởi động lại, n1 trong 1 giờ qua, m24 số máy khác nhau, op24 lần tắt/cho ngủ (không kèm bật lại),
       top [[lệnh/hàm, số lần]…≤5], otop [[lệnh/hàm, số lần]…≤3], last [[lúc, máy, lệnh/hàm]…≤6 — mới trước]}. Chưa có sổ → số 0."""
    now = now or time.time(); rs = []; ops = []
    try:
        with open(path or RS_LOG_F, "rb") as f:
            try: f.seek(-150000, 2)
            except OSError: f.seek(0)
            raw = f.read().decode("utf-8", "replace")
    except OSError: raw = ""
    for ln in raw.splitlines():
        try: d = json.loads(ln)
        except ValueError: continue
        if not isinstance(d, dict): continue
        try: t = float(d.get("t") or 0)
        except (TypeError, ValueError): continue
        if not (0 <= now - t <= 86400): continue
        why = "/".join(x for x in (re.sub(r"[^A-Za-z0-9_.-]", "", str(d.get("c") or ""))[:24], re.sub(r"[^A-Za-z0-9_.-]", "", str(d.get("f") or ""))[:32]) if x) or "?"
        if d.get("k") == "op": ops.append(why)
        else: rs.append((t, re.sub(r"[^A-Za-z0-9_.#-]", "", str(d.get("n") or ""))[:80], why))
    def top(xs, k):
        c = {}
        for x in xs: c[x] = c.get(x, 0) + 1
        return [[w, n] for w, n in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[:k]]
    out = {"n24": len(rs), "n1": sum(1 for t, _, _ in rs if now - t <= 3600), "m24": len({n for _, n, _ in rs}), "op24": len(ops)}
    user_c = ("restart", "resize", "root", "unroot", "reset", "wipe", "create", "quyen", "renew", "moveset", "moveback", "moveout", "launcher")   # lệnh khách / admin bấm
    a1 = [(n, w) for t, n, w in rs if now - t <= 3600 and w.split("/")[0] not in user_c]     # 09/12n: TỰ khởi động lại (heal / watch / bootall…) — rstorm
    if a1: out["n1a"], out["m1a"] = len(a1), len({n for n, _ in a1})
    if rs: out["top"] = top([w for _, _, w in rs], 5); out["last"] = [[int(t), n, w] for t, n, w in rs[-6:]][::-1]
    if ops: out["otop"] = top(ops, 3)
    return out

def routes_info(path=None, now=None):
    """Sổ đường nối của phát hình (≤ 15 phút) → {t, v: khách đang xem theo đường, v2h: lượt mở 2 giờ qua, pc: máy PC cho thuê theo đường, dok}. Không có / cũ → None."""
    now = now or time.time()
    try:
        with open(path or ROUTES_F, encoding="utf-8") as f: d = json.load(f)
        t = float(d.get("t") or 0)
    except Exception: return None
    if not (0 <= now - t <= 900): return None
    out = {"t": int(t)}
    for k in ("v", "v2h", "pc"):
        c = d.get(k)
        if isinstance(c, dict):
            c = {r: int(c[r]) for r in ROUTE_KEYS if isinstance(c.get(r), (int, float)) and not isinstance(c.get(r), bool) and 0 < c[r] < 1e6}
            if c: out[k] = c
    for k in ("vt", "vt2h"):
        c = d.get(k)
        if isinstance(c, dict):
            c = {r: int(c[r]) for r in VT_KEYS if isinstance(c.get(r), (int, float)) and not isinstance(c.get(r), bool) and 0 < c[r] < 1e6}
            if c: out[k] = c
    if isinstance(d.get("dok"), (int, float)) and not isinstance(d.get("dok"), bool) and d["dok"] > 0: out["dok"] = int(d["dok"])
    return out

def _bg_relay(run=None):
    if not os.path.isfile(RELAY_FILE): return False
    try:
        os.makedirs(os.path.dirname(RELAY_LOG_F), exist_ok=True)
        with open(RELAY_LOG_F, "wb") as lf:
            (run or subprocess.run)([sys.executable, "-u", RELAY_FILE, "--tu-dong"], cwd=HOME, stdout=lf, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, timeout=600, creationflags=0x08000000 if WIN else 0)
        return True
    except Exception as e:
        print("lỗi VPS trung chuyển:", type(e).__name__); return False

# ---------------- Bảo trì ----------------
def _mbool(v):
    if isinstance(v, bool): return v
    if isinstance(v, str): return v.strip().lower() in ("true", "1", "yes", "on")
    return bool(v)

_maint = {"t": 0, "on": False, "off_at": None, "real_on": False}
def maint_state():
    """Đang bảo trì (ĐT đám mây, máy thật hoặc toàn web)? + lúc tắt bảo trì gần nhất."""
    if time.time() - _maint["t"] < 30: return _maint
    try:
        pr = (sb("GET", "cloudphone_pricing?id=eq.1&select=maintenance,maint_off_at") or [{}])[0]
        site = ((sb("GET", "settings?id=eq.1&select=data") or [{}])[0].get("data") or {})
        if not isinstance(site, dict): site = {}
        r_on = _mbool(site.get("real_maint"))
        offs = [parse_dt(x) for x in (pr.get("maint_off_at"), site.get("maint_off_at"), site.get("real_maint_off_at")) if x]
        offs = [x for x in offs if x]
        _maint.update(t=time.time(), on=_mbool(pr.get("maintenance")) or _mbool(site.get("maint")) or r_on,
                      real_on=r_on, off_at=max(offs) if offs else None)
    except Exception as e:
        print("lỗi đọc bảo trì:", e)
    return _maint

# ---------------- Báo cáo tài nguyên máy chủ ----------------
_cpu_prev = None
def cpu_pct():
    global _cpu_prev
    with open("/proc/stat") as f: v = [int(x) for x in f.readline().split()[1:]]
    idle, tot = v[3] + (v[4] if len(v) > 4 else 0), sum(v)
    p = None
    if _cpu_prev and tot > _cpu_prev[0]:
        p = round(100 * (1 - (idle - _cpu_prev[1]) / (tot - _cpu_prev[0])), 1)
    _cpu_prev = (tot, idle)
    return p

def meminfo():
    m = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":", 1); m[k] = int(v.split()[0])
    return m.get("MemTotal", 0) / 1048576, m.get("MemAvailable", 0) / 1048576

# ---------- 28/11h · CPU ĐỦ CẢ 2 CPU + RAM CHÍNH (máy chủ Windows) ----------
# User 28/11 21:40: "máy x2 CPU mà toàn thấy báo 1 CPU · RAM cứ lấy RAM chính mà dùng, đến full mới dùng RAM ảo".
#  • Máy > 64 luồng (VD 2× Xeon 18 nhân = 72 luồng): Windows chia CPU thành NHÓM (mỗi nhóm ≤ 64 luồng, thường 1 nhóm / CPU). Cách đo cũ
#    (GetSystemTimes qua run.py) có thể chỉ cộng nhóm của luồng đang đo → "CPU thật" chỉ là 1 CPU. Giờ đọc giờ CPU TỪNG NHÓM
#    (NtQuerySystemInformationEx) rồi cộng; đếm luồng mọi nhóm + số CPU (socket) + % từng CPU → web: "2 CPU · 72 luồng · CPU 1 x% · CPU 2 y%".
#  • Sức chứa báo web (cap_*_full) = RAM CHÍNH thật + luồng mọi CPU, KHÔNG bị kéo về "đã cấp" khi máy chủ ngừng nhận vì lý do KHÁC (card kẹt
#    xung, ổ đầy, máy mới không lên…): lý do báo riêng (metrics.stop). Trước: card kẹt xung → web hiện 31/31 nhân, 41/41 GB (tưởng CPU / RAM
#    đầy) dù RAM chính mới dùng 1/3. Bán máy vẫn ngừng như cũ (cap_cpu / cap_ram = đã cấp) tới khi hết lý do.
#  • RAM ảo (tệp hoán đổi của Windows) báo riêng để xem: bán máy chỉ theo RAM chính; Windows chỉ dùng nhiều RAM ảo khi RAM chính đầy.
_CPU = {"info": None, "t": 0.0, "prev": None, "sock": None, "grp": None}
def _lpi_parse(raw, rel, psize=8):
    """Đọc kết quả GetLogicalProcessorInformationEx: mỗi bản ghi đúng loại rel (3 = 1 CPU / socket, 0 = 1 nhân) → [(nhóm, mặt nạ luồng), …]."""
    import struct
    out, off, ga = [], 0, (16 if psize == 8 else 12)
    while off + 8 <= len(raw):
        r, size = struct.unpack_from("<II", raw, off)
        if size < 8 or off + size > len(raw): break
        if r == rel and size >= 32:
            gc, ms = struct.unpack_from("<H", raw, off + 30)[0], []
            for i in range(gc):
                o = off + 32 + ga * i
                if o + psize + 2 > off + size: break
                ms.append((struct.unpack_from("<H", raw, o + psize)[0], struct.unpack_from("<Q" if psize == 8 else "<I", raw, o)[0]))
            out.append(ms)
        off += size
    return out
def _lpi(rel):
    import ctypes
    k = ctypes.windll.kernel32; n = ctypes.c_ulong(0)
    k.GetLogicalProcessorInformationEx(rel, None, ctypes.byref(n))
    if not n.value or n.value > 1 << 20: return []
    buf = ctypes.create_string_buffer(n.value)
    if not k.GetLogicalProcessorInformationEx(rel, buf, ctypes.byref(n)): return []
    return _lpi_parse(buf.raw[:n.value], rel, ctypes.sizeof(ctypes.c_void_p))
def win_cpu_info(force=False):
    """CPU của máy chủ: {threads (cộng MỌI nhóm CPU), groups, sockets (số CPU), cores, name, pk: [[(nhóm, mặt nạ), …] mỗi CPU]}. Đọc lại 10 phút / lần."""
    c = _CPU.get("info")
    if c and not force and time.time() - _CPU["t"] < 600: return c
    info = {"threads": os.cpu_count() or 1, "groups": 1, "sockets": 0, "cores": 0, "name": "", "pk": []}
    if WIN:
        try:
            import ctypes
            k = ctypes.windll.kernel32
            k.GetActiveProcessorCount.restype = ctypes.c_ulong; k.GetActiveProcessorGroupCount.restype = ctypes.c_ushort
            n, g = int(k.GetActiveProcessorCount(ctypes.c_ushort(0xFFFF))), int(k.GetActiveProcessorGroupCount())   # 0xFFFF = mọi nhóm
            if n > 0: info["threads"] = n
            if 0 < g <= 64: info["groups"] = g
        except Exception: pass
        try: info["pk"] = _lpi(3)[:16]; info["sockets"] = len(info["pk"])
        except Exception: pass
        try: info["cores"] = len(_lpi(0))
        except Exception: pass
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as kk:
                info["name"] = " ".join(str(winreg.QueryValueEx(kk, "ProcessorNameString")[0]).split())[:80]
        except Exception: pass
    _CPU.update(info=info, t=time.time())
    return info
def cpu_threads():
    """Số luồng CPU thật của CẢ máy (Windows: cộng mọi nhóm CPU — máy 2 CPU tính đủ cả 2)."""
    try: return max(1, int(win_cpu_info()["threads"])) if WIN else (os.cpu_count() or 1)
    except Exception: return os.cpu_count() or 1
def _win_cpu_times():
    """Giờ CPU từng luồng, đọc TỪNG NHÓM CPU → {(nhóm, số luồng): (bận, tổng)} (100 ns). Không đọc được → None (dùng cách cũ)."""
    import ctypes, struct
    k = ctypes.windll.kernel32; nt = ctypes.windll.ntdll
    k.GetActiveProcessorGroupCount.restype = ctypes.c_ushort; nt.NtQuerySystemInformationEx.restype = ctypes.c_long
    out = {}
    for g in range(max(1, min(64, int(k.GetActiveProcessorGroupCount() or 1)))):
        buf = ctypes.create_string_buffer(48 * 64); ret = ctypes.c_ulong(0); gi = ctypes.c_ushort(g)
        if nt.NtQuerySystemInformationEx(8, ctypes.byref(gi), 2, buf, 48 * 64, ctypes.byref(ret)) != 0: return None   # 8 = SystemProcessorPerformanceInformation
        raw = buf.raw
        for i in range(min(64, ret.value // 48)):
            idle, kern, user = struct.unpack_from("<qqq", raw, 48 * i)
            out[(g, i)] = (kern + user - idle, kern + user)       # thời gian nhân (kernel) đã gồm thời gian rảnh
    return out or None
def _cpu_split(cur, prev, pk):
    """(% cả máy, [% từng CPU] khi ≥ 2 CPU, [% từng nhóm] khi ≥ 2 nhóm) giữa 2 lần đọc _win_cpu_times."""
    def pct(keys):
        b = a = 0
        for kk in keys:
            if kk in prev and kk in cur: b += cur[kk][0] - prev[kk][0]; a += cur[kk][1] - prev[kk][1]
        return round(max(0.0, min(100.0, 100.0 * b / a)), 1) if a > 0 else None
    sock = [pct([(g, i) for g, m in ms for i in range(64) if m >> i & 1]) for ms in pk] if len(pk) > 1 else None
    grps = sorted({g for g, _ in cur})
    grp = [pct([kk for kk in cur if kk[0] == g]) for g in grps] if len(grps) > 1 else None
    return pct(list(cur)), sock, grp
CPU_HOT = max(float(CPU_BUSY), _f("CPU_HOT_PCT", 95))   # 1 nhóm CPU TB 5 phút ≥ ngần này % → ngừng nhận (máy ảo Windows chỉ chạy trong 1 nhóm, chia vòng)
def cpu_hot5(sample=None):
    """% của NHÓM CPU NÓNG NHẤT, trung bình ~5 phút (máy ≥ 2 nhóm; 1 nhóm → None). Mỗi máy ảo chỉ chạy trong 1 nhóm (Windows chia vòng
       lúc tạo tiến trình) → TB cả máy 50% vẫn có thể là 1 CPU đầy 100%: máy mới rơi vào CPU đó sẽ lag → ngừng nhận như CPU nóng."""
    h = _CPU.setdefault("hot_h", []); t = time.time()
    if sample is not None: h.append((t, sample))
    while h and t - h[0][0] > 300: h.pop(0)
    return round(sum(x for _, x in h) / len(h), 1) if h else None
if WIN:
    _cpu_pct_gst = cpu_pct                   # cách cũ (GetSystemTimes qua run.py) — dự phòng khi không đọc được từng nhóm
    def cpu_pct():
        """% CPU thật của CẢ máy (mọi nhóm CPU) từ lần đo trước; % từng CPU / nhóm → _CPU["sock"] / _CPU["grp"] (web: thẻ máy chủ)."""
        try: cur = _win_cpu_times()
        except Exception: cur = None
        if not cur:
            _CPU.update(prev=None, sock=None, grp=None); return _cpu_pct_gst()
        prev = _CPU.get("prev"); _CPU["prev"] = cur
        if not prev: return None
        try: pk = win_cpu_info().get("pk") or []
        except Exception: pk = []
        tot, _CPU["sock"], _CPU["grp"] = _cpu_split(cur, prev, pk)
        g = [x for x in (_CPU["grp"] or []) if x is not None]
        if g: cpu_hot5(max(g))                # nhóm nóng nhất (máy ≥ 2 nhóm) → chặn bán khi 1 CPU đã đầy
        return tot
def win_swap():
    """RAM ẢO của Windows (tệp hoán đổi): (GB đang dùng, GB tổng) — chỉ để xem, bán máy theo RAM chính. Không đọc được → None."""
    if not WIN: return None
    try:
        import ctypes, struct
        nt = ctypes.windll.ntdll; nt.NtQuerySystemInformation.restype = ctypes.c_long; sz = 4096
        for _ in range(4):
            buf = ctypes.create_string_buffer(sz); ret = ctypes.c_ulong(0)
            st = nt.NtQuerySystemInformation(18, buf, sz, ctypes.byref(ret)) & 0xFFFFFFFF   # 18 = SystemPageFileInformation
            if st == 0xC0000004: sz *= 4; continue                                          # bộ đệm nhỏ → to hơn
            if st: return None
            break
        else: return None
        raw, off, tot, use = buf.raw[:min(sz, ret.value)], 0, 0, 0
        while off + 16 <= len(raw):
            nxt, total, inuse = struct.unpack_from("<III", raw, off)
            tot += total; use += inuse
            if not nxt: break
            off += nxt
        return round(use * 4096 / 1073741824, 1), round(tot * 4096 / 1073741824, 1)
    except Exception:
        return None

def gpu_stuck(util, clk, cmax, pwr=None, pmax=None):
    """27/11k · card KẸT XUNG NGHỈ: bận ≥ 80% mà xung < 30% tối đa (+ điện < 25% giới hạn khi đọc được). win3 27/11: 98% ở 139/1974 MHz, 9/180 W,
       card báo "SW Power Cap" dù giới hạn điện đúng mặc định, khởi động lại vẫn kẹt (nghi nguồn điện của card) → card chậm hơn chục lần, mọi máy khách lag."""
    try: return bool(util is not None and clk and cmax and util >= 80 and clk < 0.3 * cmax and (pwr is None or not pmax or pwr < 0.25 * pmax))
    except TypeError: return False

def gpu_eff(util, clk, cmax, pwr=None, pmax=None):
    """27/11b · % card THẬT: card đang ở xung nhịp thấp (< 50% xung tối đa — chế độ nghỉ) mà nvidia-smi báo % vừa phải = việc lặt vặt
       chạy liên tục, card còn dư → nhân theo tỉ lệ xung. Card chạy nặng thật luôn lên xung cao → giữ nguyên %.
       27/11k: card BẬN gần hết mà vẫn ở xung nghỉ = KẸT (gpu_stuck), KHÔNG phải rảnh → coi là đầy 100% để máy chủ ngừng nhận máy mới
       (27/11b tính nhầm win3 là ~7% nên máy chủ kẹt card vẫn nhận khách mới)."""
    if util is None or not clk or not cmax: return util
    if gpu_stuck(util, clk, cmax, pwr, pmax): return 100.0
    r = clk / cmax
    return util if r >= 0.5 else round(util * r, 1)

_SMI = {"p": None, "t": 0.0}
def smi_bin():
    """27/11l · nvidia-smi: trong PATH, không có thì System32 / thư mục NVSMI / kho driver (driver cũ như 466.77 của máy cài từ ISO không đưa vào
       PATH → web báo "không đọc được card" dù card chạy bình thường). Dò lại 10 phút / lần (cài lại driver đổi chỗ)."""
    if _SMI["p"] is None or time.time() - _SMI["t"] > 600:
        p = shutil.which("nvidia-smi") or ""
        if not p and WIN:
            import glob
            for c in [r"C:\Windows\System32\nvidia-smi.exe", r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"] + \
                     sorted(glob.glob(r"C:\Windows\System32\DriverStore\FileRepository\nv*\nvidia-smi.exe"), reverse=True):
                if os.path.isfile(c): p = c; break
        _SMI["p"], _SMI["t"] = p or "nvidia-smi", time.time()
    return _SMI["p"]

def gpus():
    num = lambda x: float(x) if x.replace(".", "", 1).isdigit() else None
    for q in ("name,utilization.gpu,memory.used,memory.total,temperature.gpu,clocks.sm,clocks.max.sm,power.draw,power.limit",
              "name,utilization.gpu,memory.used,memory.total,temperature.gpu"):
        try:
            r = subprocess.run([smi_bin(), "--query-gpu=" + q, "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
            out = []
            for line in r.stdout.strip().splitlines():
                f = [x.strip() for x in line.split(",")]
                if len(f) != q.count(",") + 1: raise ValueError(line)
                g = {"name": f[0], "util": num(f[1]), "mem_used": num(f[2]), "mem_total": num(f[3]), "temp": num(f[4])}
                if GPU_HOT and g["temp"] is not None and g["temp"] >= GPU_HOT: g["hot"] = True     # 06/12c: card quá nóng
                if len(f) > 5:
                    g.update(clk=num(f[5]), clk_max=num(f[6]), pwr=num(f[7]), pwr_max=num(f[8]))
                    g["eff"] = gpu_eff(g["util"], g["clk"], g["clk_max"], g["pwr"], g["pwr_max"])
                    if gpu_stuck(g["util"], g["clk"], g["clk_max"], g["pwr"], g["pwr_max"]): g["stuck"] = True     # 27/11k: web + Telegram báo kẹt xung
                out.append(g)
            if out or r.returncode == 0: return out
        except Exception:
            continue
    return []

def disk(path):
    try:
        d = shutil.disk_usage(path); return {"used": round(d.used / 1073741824, 1), "total": round(d.total / 1073741824, 1)}
    except Exception:
        return None

def cpu_temp():
    best = None
    for p in ("/sys/class/hwmon",):
        try:
            for h in os.listdir(p):
                for f in os.listdir(os.path.join(p, h)):
                    if f.startswith("temp") and f.endswith("_input"):
                        v = int(open(os.path.join(p, h, f)).read()) / 1000
                        if 0 < v < 130: best = max(best or 0, v)
        except Exception:
            pass
    return best

# ---------- 28/11c · 🤖 TỰ NGỪNG / TỰ NHẬN MÁY THEO MỨC ĐẦY (user 28/11 09:52: "như này thì tự bấm ngưng nhận máy, giảm dưới mức đó ~20% thì
# tự bật nhận máy lại") ----------
# Mức đầy = metrics.fill_pct (số % trên thẻ máy chủ: "Đang chạy · 96%"). Đầy ≥ node_autopause_pct (web admin, mặc định 95%) → tự bấm
# "Ngừng nhận máy" (enabled = false, KHÔNG phải Ngừng hẳn). Đầy giảm xuống ≤ ngưỡng − node_autopause_gap (mặc định 20 → ≤ 75%) LIÊN TỤC
# node_autopause_min phút (mặc định 5) → tự "Nhận máy lại". Chỉ tự nhận lại lần ngừng do CHÍNH NÓ bấm — admin bấm Ngừng nhận máy (luật tự nhận
# lại cũ của web, SQL v39) / Ngừng hẳn → để nguyên. Admin bấm "Nhận máy lại" lúc đang tự ngừng → tôn trọng: không tự ngừng lại tới khi đầy đã
# xuống ≤ mức nhận lại 1 lần. node_autopause_pct = 0 → tắt (đang tự ngừng thì nhận lại luôn). Sổ: logs/tu-ngung.json · báo Telegram.
AP_F = os.path.join(HOME, "logs", "tu-ngung.json")
_ap = {"t": 0.0, "cfg": (95.0, 20.0, 5.0)}

def ap_cfg():
    """(ngưỡng tự ngừng %, khoảng giảm để nhận lại %, số phút phải giữ mức thấp) — web admin đặt ở settings.data, đọc lại 2 phút / lần."""
    if time.time() - _ap["t"] > 120:
        try:
            site = ((sb("GET", "settings?id=eq.1&select=data") or [{}])[0].get("data") or {})
            def num(k, d, lo, hi):
                v = str(site.get(k) if site.get(k) is not None else "").strip()
                if v == "": return d
                try: return max(lo, min(hi, float(v)))
                except ValueError: return d
            pct = num("node_autopause_pct", 95.0, 0, 100)
            if 0 < pct < 50: pct = 50.0                       # gõ nhầm (VD 9 thay vì 95) → không để mọi máy chủ tự ngừng
            _ap["cfg"] = (pct, num("node_autopause_gap", 20.0, 5, 50), num("node_autopause_min", 5.0, 1, 240))
        except Exception as e:
            print("lỗi đọc cài đặt tự ngừng:", e)
        _ap["t"] = time.time()
    return _ap["cfg"]

def autopause_plan(st, enabled, hard, lvl, now_, pct, gap, mins):
    """Hàm thuần (bộ thử gọi thẳng). st = sổ cũ {auto, at, lv, low} · enabled / hard = trạng thái nhận máy trên web · lvl = mức đầy %.
       → (sổ mới, việc: None | "pause" | "resume")."""
    st = dict(st or {}); back = max(0.0, pct - gap)
    if hard: return {}, None                                  # ⛔ Ngừng hẳn (admin sửa máy / bảo trì) → không đụng, quên tự ngừng
    if st.get("auto"):
        if enabled:                                           # ai đó (admin / luật web) đã bật nhận lại → tôn trọng
            return ({"hold": True} if lvl is not None and pct > 0 and lvl > back else {}), None
        if pct <= 0: return {}, "resume"                      # admin tắt tính năng → nhận lại luôn
        if lvl is not None and lvl <= back:
            st["low"] = st.get("low") or now_
            return ({}, "resume") if now_ - st["low"] >= mins * 60 else (st, None)
        st.pop("low", None)
        return st, None
    if st.get("hold"):
        if lvl is None or pct <= 0 or lvl <= back: st = {}    # đã xuống mức nhận lại → bật lại chế độ tự ngừng
        else: return st, None
    if not enabled or pct <= 0 or lvl is None: return {}, None   # admin đang ngừng tay → luật cũ của web lo
    if lvl >= pct: return {"auto": True, "at": now_, "lv": round(lvl, 1)}, "pause"
    return {}, None

def autopause_tick(lvl):
    """Mỗi lần báo cáo (30 giây): đọc enabled / pause_hard của máy chủ này → autopause_plan → bấm Ngừng / Nhận máy lại trên web.
       → dict cho metrics.autopause (web hiện trên thẻ máy chủ) hoặc None."""
    pct, gap, mins = ap_cfg()
    q = urllib.parse.quote(NODE_ID)
    try:
        try: r = sb("GET", f"cloud_nodes?id=eq.{q}&select=enabled,pause_hard") or []
        except urllib.error.HTTPError: r = sb("GET", f"cloud_nodes?id=eq.{q}&select=enabled") or []
    except Exception as e:
        print("lỗi đọc trạng thái nhận máy:", e); return None
    if not r: return None
    enabled = r[0].get("enabled", True) is not False; hard = bool(r[0].get("pause_hard"))
    try: old = json.load(open(AP_F, encoding="utf-8")) or {}
    except Exception: old = {}
    new, act = autopause_plan(old, enabled, hard, lvl, time.time(), pct, gap, mins)
    back = max(0.0, pct - gap)
    if act:
        on = act == "resume"
        f1 = {"enabled": on, ("auto_on_at" if on else "paused_at"): now().isoformat()}
        try:
            try: sb("PATCH", f"cloud_nodes?id=eq.{q}", f1, {"Prefer": "return=minimal"})
            except urllib.error.HTTPError: sb("PATCH", f"cloud_nodes?id=eq.{q}", {"enabled": on}, {"Prefer": "return=minimal"})   # web chưa có cột v39
        except Exception as e:
            print("lỗi bấm tự ngừng / nhận máy:", e); return None     # chưa bấm được → không ghi sổ, lượt sau thử lại
        _en.update(v=on, t=time.time())
        print(("▶ tự NHẬN MÁY LẠI" if on else "⏸ tự NGỪNG NHẬN MÁY") + f" — đầy {lvl if lvl is not None else '?'}%"
              + (f" (≤ {back:g}% liên tục {mins:g} phút)" if on else f" (ngưỡng {pct:g}%, nhận lại khi ≤ {back:g}%)"), flush=True)
        try:
            notify(f"▶ <b>{NODE_ID}</b> còn đầy {lvl:.0f}% (≤ {back:g}% liên tục {mins:g} phút) — <b>TỰ NHẬN MÁY LẠI</b>." if on and lvl is not None else
                   f"▶ <b>{NODE_ID}</b> — <b>TỰ NHẬN MÁY LẠI</b> (đã tắt tự ngừng)." if on else
                   f"⏸ <b>{NODE_ID}</b> đầy {lvl:.0f}% (ngưỡng {pct:g}%) — <b>TỰ NGỪNG NHẬN MÁY</b>. Đơn mới sang máy chủ khác; tự nhận lại khi ≤ {back:g}% liên tục {mins:g} phút.")
        except Exception: pass
    if new != old:
        try:
            os.makedirs(os.path.dirname(AP_F), exist_ok=True)
            with open(AP_F, "w", encoding="utf-8") as f: json.dump(new, f)
        except Exception as e: print("lỗi ghi sổ tự ngừng:", e)
    at = new.get("at")
    return {"on": bool(new.get("auto")), "hold": bool(new.get("hold")), "lv": new.get("lv"), "pct": pct, "back": back, "min": mins,
            "at": datetime.datetime.fromtimestamp(at, datetime.timezone.utc).isoformat() if at else None}

# ---------- 30/11e · 🪪 TRÙNG TÊN MÁY CHỦ (2 máy cùng NODE_ID) ----------
# 30/11: 1 máy chủ bị ghi nhầm NODE_ID của máy chủ khác (cloudphone.conf mất dòng → bảng CloudBlue điền mặc định). 2 máy cùng báo cáo 1 tên:
# địa chỉ phát hình trên web đổi qua lại giữa 2 máy, khách của máy này trúng máy kia rồi vào THEO SỐ CỔNG = máy của khách khác; khách của máy
# bị ghi nhầm thì "không tìm thấy máy". bluestream / cpapi 30/11e đã thôi vào máy theo số cổng. Ở đây: mỗi lần báo cáo đọc dòng cloud_nodes
# của mình TRƯỚC khi ghi — tên máy Windows trong dòng đó khác mình ≥ 3 / 6 lượt = máy khác đang ghi cùng tên. Ai là chủ tên đó: máy đang giữ
# các máy khách ĐANG THUÊ CŨ NHẤT của tên đó. Máy đến sau thì ĐỖ: thôi báo cáo (không đè địa chỉ máy thật), thôi nhận đơn / dọn / khoá / chuyển
# máy, báo admin, tự chạy sua-tat-ca.py (bước đầu của nó tìm đúng tên theo máy khách đang nằm ở đây rồi sửa cloudphone.conf). Máy thật thì
# chạy tiếp + báo web (metrics.clash) để thẻ máy chủ hiện cảnh báo. Tắt: NODE_GUARD=0.
NODE_PARK_F = os.path.join(HOME, "logs", "node-park.json")
MY_HOST = str(os.environ.get("COMPUTERNAME") or socket.gethostname() or "")[:64]
NODE_GUARD = (CFG.get("NODE_GUARD", "1") or "1").strip() != "0"
_ng = {"seen": [], "park": False, "other": "", "told": 0.0, "heal": 0.0, "clash": None, "upd": "", "still": 0}


def ng_local():
    """Tên các máy khách (cp_…) đang nằm trên máy chủ này (phones.json). Chưa có file → rỗng · đọc lỗi → None."""
    try:
        with open(PHONES_JSON, encoding="utf-8-sig") as f: d = json.load(f)
        return {str(p.get("name")) for p in (d.get("phones") or []) if isinstance(p, dict) and str(p.get("name") or "").startswith("cp_")}
    except FileNotFoundError: return set()
    except Exception: return None


def ng_senior(local, rows):
    """rows = máy ĐANG THUÊ cũ nhất của NODE_ID (cũ → mới). True = có máy trong số đó nằm ở đây (mình là chủ tên này) · False = không máy nào
       ở đây (mình là máy đến sau) · None = chưa đủ căn cứ (tên này chưa có máy đang thuê / chưa đọc được danh sách máy của mình)."""
    names = [str(r.get("container") or "") for r in rows or [] if isinstance(r, dict) and r.get("container")]
    if local is None or not names: return None
    return any(n in local for n in names)


def ng_write(park, other=""):
    try:
        os.makedirs(os.path.dirname(NODE_PARK_F), exist_ok=True)
        with open(NODE_PARK_F + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"park": bool(park), "node": NODE_ID, "t": int(time.time()), "other": other, "host": MY_HOST}, f, ensure_ascii=False)
        os.replace(NODE_PARK_F + ".tmp", NODE_PARK_F)
    except Exception as e: print("lỗi ghi node-park.json:", e)


def ng_heal():
    """Máy đến sau tự chạy sua-tat-ca.py (≤ 1 lần / 30 phút, tách rời): bước 0 của nó sửa cloudphone.conf về đúng tên rồi bật lại dịch vụ."""
    if not WIN or not os.path.isfile(SUA_FILE) or time.time() - _ng["heal"] < 1800: return False
    _ng["heal"] = time.time()
    try:
        os.makedirs(os.path.dirname(SW_LOG_F), exist_ok=True)
        with open(SW_LOG_F, "ab") as lf:
            subprocess.Popen([sys.executable, "-u", SUA_FILE, "--tu-dong"], cwd=HOME, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             creationflags=0x08000000 | 0x00000200)
        print("[trùng tên máy chủ] đã tự chạy sua-tat-ca.py để sửa tên máy chủ — nhật ký: logs/cap-nhat.log")
        return True
    except Exception as e:
        print("[trùng tên máy chủ] không tự chạy được sua-tat-ca.py:", e); return False


def node_guard():
    """Gọi đầu mỗi lần báo cáo. True = máy này đang ĐỖ (máy khác mới là chủ tên NODE_ID) → không báo cáo, không nhận việc."""
    if not NODE_GUARD: return False
    try: r = (sb("GET", f"cloud_nodes?id=eq.{urllib.parse.quote(NODE_ID)}&select=updated_at,host:metrics->>host") or [None])[0] or {}
    except Exception: return _ng["park"]
    host, upd = str(r.get("host") or ""), str(r.get("updated_at") or "")
    other = bool(host) and host != MY_HOST
    _ng["still"] = _ng["still"] + 1 if upd == _ng["upd"] else 0        # đang đỗ (mình không ghi): dòng đứng yên = máy kia cũng thôi báo
    _ng["upd"] = upd
    _ng["seen"] = (_ng["seen"] + [other])[-6:]
    if other: _ng["other"] = host
    if sum(_ng["seen"]) < 3 and not _ng["park"]:
        _ng["clash"] = None; return False
    local = ng_local()
    try: rows = sb("GET", f"cloud_phones?node=eq.{urllib.parse.quote(NODE_ID)}&status=eq.active&container=like.cp_*&select=container&order=created_at.asc&limit=12") or []
    except Exception: return _ng["park"]
    senior = ng_senior(local, rows)
    was = _ng["park"]
    if senior is True or (senior is None and (not other or _ng["still"] >= 20)):
        park = False                                   # mình giữ máy cũ nhất của tên này · hoặc không còn ai tranh tên
    elif senior is False:
        park = True
    else:
        park = was                                     # chưa đủ căn cứ → giữ nguyên trạng thái
    _ng["park"] = park
    if park:
        _ng["clash"] = None; ng_write(True, _ng["other"])
        if not was or time.time() - _ng["told"] >= 3600:
            _ng["told"] = time.time()
            print(f"⛔ TRÙNG TÊN MÁY CHỦ: máy này ({MY_HOST}) đang chạy với NODE_ID={NODE_ID}, nhưng máy {_ng['other'] or '?'} cũng báo cáo tên đó và "
                  f"các máy khách cũ nhất của {NODE_ID} KHÔNG nằm ở đây → máy này TỰ DỪNG nhận đơn / báo cáo để khách không vào nhầm máy. "
                  f"Sửa: chạy lệnh A (sua-tat-ca.py tự tìm đúng tên) hoặc sửa NODE_ID trong cloudphone.conf rồi Bật lại.")
            try: notify(f"🚨 <b>TRÙNG TÊN MÁY CHỦ</b>: máy <b>{MY_HOST}</b> đang chạy với NODE_ID=<b>{NODE_ID}</b> nhưng máy <b>{_ng['other'] or '?'}</b> mới là "
                        f"{NODE_ID} thật. Máy {MY_HOST} đã tự dừng nhận đơn và đang tự sửa tên (lệnh A). Khách của máy đó tạm chưa mở được máy tới khi sửa xong.")
            except Exception: pass
        ng_heal()
        return True
    if was:
        ng_write(False); print(f"✓ hết trùng tên máy chủ: máy này lại chạy bình thường với NODE_ID={NODE_ID}")
    if other and sum(_ng["seen"]) >= 3:
        _ng["clash"] = {"host": _ng["other"], "t": int(time.time())}
        if time.time() - _ng["told"] >= 3600:
            _ng["told"] = time.time()
            print(f"⚠ TRÙNG TÊN MÁY CHỦ: máy {_ng['other']} cũng đang báo cáo với NODE_ID={NODE_ID}. Máy này giữ các máy khách cũ nhất của {NODE_ID} nên chạy tiếp; "
                  f"máy kia cần sửa NODE_ID trong cloudphone.conf (bản 30/11e tự dừng + tự sửa khi được cập nhật).")
            try: notify(f"🚨 <b>TRÙNG TÊN MÁY CHỦ</b>: máy <b>{_ng['other']}</b> cũng đang tự nhận là <b>{NODE_ID}</b> (máy thật: {MY_HOST}). Khách có thể không mở "
                        f"được máy. Vào máy {_ng['other']} chạy lệnh A (bản 30/11e tự sửa tên) hoặc sửa NODE_ID trong cloudphone.conf.")
            except Exception: pass
    else:
        _ng["clash"] = None
    return False


# ---------------- 06/12c · GHI BẰNG CHỨNG TẮT NGANG / SẬP (Windows) ----------------
# Đọc nhật ký System 3 ngày qua bằng PowerShell (Get-WinEvent): 41 = Kernel-Power tắt ngang (có BugcheckCode),
# 1001 = BugCheck màn xanh, 6008 = tắt không bình thường · kèm giờ khởi động gần nhất. Chạy tối đa 10 phút / lần
# trong luồng báo cáo (timeout 30 giây, bọc try — KHÔNG chặn luồng nhận đơn; tương thích PowerShell 5.0 / Windows 1511).
CRASH_MEANING = {
    0x116: "card đồ hoạ (driver/nhiệt)",
    0x117: "card đồ hoạ (driver/nhiệt)",
    0x119: "card đồ hoạ (driver/nhiệt)",
    0x10E: "card đồ hoạ (driver/nhiệt)",
    0x113: "card đồ hoạ (driver/nhiệt)",
    0x124: "lỗi phần cứng (WHEA: nhiệt CPU / nguồn / RAM)",
    0x9C:  "CPU/bo mạch",
    0x101: "CPU/bo mạch",
    0x1A:  "RAM",
    0x50:  "RAM",
    0:     "mất điện / treo cứng / nguồn yếu",
}
def crash_meaning(code):
    """06/12c · gợi ý nghĩa mã lỗi BugCheck / Kernel-Power (dùng ở Telegram)."""
    if code is None or str(code).strip() == "": v = 0
    else:
        try: v = int(str(code).strip(), 0)
        except ValueError: return "lỗi hệ thống"
    return CRASH_MEANING.get(v, "lỗi hệ thống")

def _parse_bugcheck(eid, p0, msg):
    s = (p0 or "").strip()
    if eid == 41:
        if s:
            m = re.match(r"^(0x[0-9a-fA-F]+|\d+)$", s)
            if m:
                try: return int(m.group(1), 0)
                except ValueError: pass
        m = re.search(r"BugcheckCode\s*[:=]?\s*(0x[0-9a-fA-F]+|\d+)", msg or "", re.I)
        if m:
            try: return int(m.group(1), 0)
            except ValueError: pass
    if eid in (41, 1001):
        m = re.search(r"\b0x([0-9a-fA-F]{1,8})\b", s + " " + (msg or ""))
        if m:
            try: return int(m.group(1), 16)
            except ValueError: pass
    return 0

def crash_parse(text, now=None):
    """Hàm thuần (bộ thử gọi thẳng): phân tích văn bản đầu ra PowerShell (BOOT=... và EV=epoch|id|p0|msg) →
       {"n24": số lần 24h, "n72": số lần 3 ngày, "last": "dd/mm HH:MM", "codes": ["0x00000116", ...] (tối đa 5, mới nhất trước), "boot": epoch}.
       Các sự kiện trong vòng 120 giây (VD 41 + 6008 + 1001 của CÙNG 1 lần sập) gộp thành 1 lần tắt ngang."""
    now_ts = time.time() if now is None else float(now)
    boot = None; evs = []
    for raw in (text or "").splitlines():
        ln = raw.strip()
        if not ln: continue
        if ln.startswith("BOOT="):
            try:
                v = int(float(ln[5:].strip()))
                if v > 0: boot = v
            except ValueError: pass
            continue
        if ln.startswith("EV="):
            parts = ln[3:].split("|", 3)
            if len(parts) < 2: continue
            try: ts = int(float(parts[0].strip())); eid = int(parts[1].strip())
            except ValueError: continue
            if eid not in (41, 1001, 6008): continue
            if ts <= 0 or ts > now_ts + 3600 or now_ts - ts > 72 * 3600: continue
            p0 = parts[2] if len(parts) > 2 else ""
            msg = parts[3] if len(parts) > 3 else ""
            evs.append((ts, eid, _parse_bugcheck(eid, p0, msg)))
    evs.sort(key=lambda x: x[0], reverse=True)
    clusters = []                                    # [(ts, code)] — mới nhất trước, gộp các sự kiện của cùng 1 lần sập (≤ 120 giây)
    for ts, eid, code in evs:
        if clusters and abs(clusters[-1][0] - ts) <= 120:
            if not clusters[-1][1] and code:
                clusters[-1] = (clusters[-1][0], code)
        else:
            clusters.append((ts, code))
    n24 = sum(1 for ts, _ in clusters if now_ts - ts <= 24 * 3600)
    n72 = len(clusters)
    tz_vn = datetime.timezone(datetime.timedelta(hours=7))
    last = datetime.datetime.fromtimestamp(clusters[0][0], tz_vn).strftime("%d/%m %H:%M") if clusters else ""
    codes = []
    for _, c in clusters:
        if c:
            hx = f"0x{c:08x}"
            if hx not in codes: codes.append(hx)
            if len(codes) >= 5: break
    return {"n24": n24, "n72": n72, "last": last, "codes": codes, "boot": boot,
            "last_t": clusters[0][0] if clusters else None}      # 08/12e: giờ tắt ngang gần nhất (epoch) → nghỉ nhận đơn CRASH_COOL_MIN phút

def _win_boot_epoch():
    """Ước lượng thời điểm khởi động Windows (epoch giây) bằng GetTickCount64 (dự phòng khi PowerShell không trả LastBootUpTime)."""
    if not WIN: return None
    try:
        import ctypes
        ms = ctypes.windll.kernel32.GetTickCount64()
        if ms > 0: return int(time.time() - ms / 1000.0)
    except Exception: pass
    return None

_CRASH = {"t": 0.0, "val": None}
_CRASH_PS = (
    r"$b = try { (Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).LastBootUpTime } catch { $null }; "
    r"if ($b) { 'BOOT=' + [int64](($b.ToUniversalTime() - [datetime]'1970-01-01').TotalSeconds) }; "
    r"$s = (Get-Date).AddDays(-3); "
    r"try { Get-WinEvent -FilterHashtable @{LogName='System'; Id=41,1001,6008; StartTime=$s} -ErrorAction SilentlyContinue "
    r"| Where-Object { ($_.Id -eq 41 -and $_.ProviderName -match 'Kernel-Power') -or ($_.Id -eq 6008 -and $_.ProviderName -match 'EventLog') "
    r"-or ($_.Id -eq 1001 -and $_.ProviderName -match 'BugCheck|SystemErrorReporting') } "
    r"| Select-Object -First 80 | ForEach-Object { "
    r"$ts = [int64](($_.TimeCreated.ToUniversalTime() - [datetime]'1970-01-01').TotalSeconds); "
    r"$p0 = if ($_.Properties -and $_.Properties.Count -gt 0) { $_.Properties[0].Value } else { '' }; "
    r"$msg = (($_.Message -replace '[\r\n]+',' ') -replace '\|',' '); "
    r"if ($msg.Length -gt 200) { $msg = $msg.Substring(0, 200) }; "
    r"'EV=' + $ts + '|' + $_.Id + '|' + $p0 + '|' + $msg } } catch {}; exit 0"
)
def crash_scan(force=False):
    """06/12c · Windows: đọc nhật ký System 3 ngày qua (41 / 1001 / 6008) + giờ khởi động. Cache 10 phút, timeout 30s."""
    if not WIN: return None
    t = time.time()
    if not force and _CRASH["t"] and t - _CRASH["t"] < 600:
        return _CRASH["val"]
    _CRASH["t"] = t
    try:
        kw = {"creationflags": 0x08000000} if WIN else {}
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _CRASH_PS],
                           capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL, **kw)
        res = crash_parse(r.stdout or "", t)
        if res.get("boot") is None: res["boot"] = _win_boot_epoch()
        _CRASH["val"] = res
    except Exception as e:
        print("lỗi đọc nhật ký tắt ngang:", e)
    return _CRASH["val"]

def _crash_alert_load():
    try:
        d = json.load(open(os.path.join(HOME, "logs", "crash-alert.json"), encoding="utf-8"))
        if isinstance(d, dict): return float(d.get("t") or 0.0), int(d.get("n") or 0)
    except Exception: pass
    return 0.0, 0
def _crash_alert_save(t, n):
    try:
        p = os.path.join(HOME, "logs", "crash-alert.json")
        if os.path.isdir(os.path.dirname(p)):
            with open(p, "w", encoding="utf-8") as f: json.dump({"t": t, "n": n}, f)
    except Exception: pass

_alert = {"full": None, "none": None, "hot": None, "crash_t": 0.0, "crash_n": 0}
_hb_old = {"v": False}
_loop_t = [time.time()]             # lần cuối vòng chính chạy xong 1 lượt
_hb_ok = [0.0]                       # 10/12z: lần cuối báo cáo đầy đủ lên web thành công
HB_PING_S = max(40.0, _f("HB_PING_S", 75))
def _alive_ping():
    """10/12z: báo "còn sống" NHẸ — chỉ ghi giờ (không đụng giả lập / adb / đọc máy). Dùng khi báo cáo đầy đủ đang chậm / chưa chạy
       (vừa bật dịch vụ: memfix + đọc máy mẫu có thể mất 10–15 phút khi MuMu chậm)."""
    if _ng.get("park"): return                          # máy khác đang là chủ tên NODE_ID → không ghi
    sb("PATCH", f"cloud_nodes?id=eq.{urllib.parse.quote(NODE_ID)}", {"updated_at": now().isoformat()}, {"Prefer": "return=minimal"})
def _alive_loop():
    """10/12z · luồng riêng, bật NGAY đầu chương trình: báo cáo đầy đủ quá HB_PING_S giây chưa xong → ghi "còn sống". Vòng chính kẹt
       thật quá 30 phút → thôi (như _hb_loop) để web biết máy chủ có vấn đề."""
    while True:
        try:
            if time.time() - _loop_t[0] < 1800 and time.time() - _hb_ok[0] > HB_PING_S: _alive_ping()
        except Exception as e: print("lỗi báo còn sống:", e)
        time.sleep(30)
def _hb_loop():
    """Báo cáo tài nguyên + "máy chủ còn sống" mỗi 30 giây ở LUỒNG RIÊNG: tạo / bật / xoá máy lâu (nhân bản Android 12,
       bật lần lượt từng máy) không làm web tưởng máy chủ mất kết nối (quá 3 phút không báo → web ngừng bán, app báo offline).
       Vòng chính kẹt thật quá 30 phút → thôi báo, để web biết máy chủ này có vấn đề."""
    while True:
        if time.time() - _loop_t[0] < 1800:
            try: heartbeat()
            except Exception as e: print("lỗi báo cáo tài nguyên:", e)
        time.sleep(30)
def heartbeat():
    if node_guard(): return                             # 30/11e: máy khác mới là chủ tên NODE_ID → không ghi đè dòng máy chủ đó
    try:
        st = json.load(open(PHONES_JSON)).get("phones", [])
    except Exception:
        st = []
    ram_t, ram_avail = meminfo(); cpu_t = cpu_threads()
    a_ram = sum(float(p.get("ram", 0)) for p in st); a_cpu = sum(float(p.get("cpu", 0)) for p in st)
    c_ram, c_cpu = ram_t * LIMIT_PCT / 100 * RAM_OVER, cpu_t * CPU_OVER
    rn = None                                           # tên các máy đang chạy (Windows: đo RAM thật 1 máy chạy dùng)
    if emu_none():
        rn = set(); running = 0
    else:
        try:
            rn = {l for l in subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True, timeout=15).stdout.split() if l.startswith("cp_")}
            running = len(rn)
            running += len([p for p in st if p.get("kind") == "gpu" and
                            subprocess.run(["systemctl", "is-active", "-q", f"cloudgpu@{p['name']}"]).returncode == 0])
        except Exception:
            running = None
    try: up_h = round(float(open("/proc/uptime").read().split()[0]) / 3600, 1)
    except Exception: up_h = None
    cp_now = cpu_pct(); avg5 = cpu_avg5(cp_now)
    busy = avg5 is not None and avg5 >= CPU_BUSY
    if busy: c_cpu = a_cpu                              # CPU thật ≥ 85% → báo hết chỗ, web ngừng cho thuê thêm
    ram_pct = round(100 * (1 - ram_avail / ram_t), 1) if ram_t else None
    ram_busy = ram_pct is not None and ram_pct >= RAM_BUSY
    if ram_busy: c_ram = a_ram                          # RAM thật ≥ 85% → báo hết chỗ
    disk_busy = disk_full()
    if disk_busy: c_ram = a_ram                         # ổ cứng ≥ 90% → báo hết chỗ
    g_list = gpus(); gf = gf_fresh(); held = float((gf or {}).get("held") or 0)
    g_eff = [dict(g, util=max(0.0, (g["eff"] if g.get("eff") is not None else g["util"]) - held)) if g.get("util") is not None else g for g in g_list]   # 27/11b: % THẬT (theo xung)   # 27/11a: máy đã hạ ưu tiên card nhường máy khác → không chặn nhận máy mới
    g_avg, v_avg = gpu_avg5(g_eff); g_why = gpu_busy()
    g_temp5 = gpu_temp5(g_list); g_hot = gpu_hot()      # 06/12c: bám nhiệt độ cao nhất các card (TB ~2 phút, trễ hồi 8°C)
    if g_why or g_hot: c_ram, c_cpu = a_ram, a_cpu      # card đồ hoạ / VRAM quá tải hoặc quá nóng → báo hết chỗ, đơn mới sang máy chủ khác
    zz, zz_full, nz = 0.0, 0.0, 0
    why = []                                            # 28/11h: lý do ngừng nhận máy mới (web hiện riêng, không làm CPU / RAM trông như đầy)
    if WIN:
        try: ram_sample(st, rn, ram_t, ram_avail)       # đo RAM thật máy đang chạy → phần giữ cho máy ngủ
        except Exception as e: print("lỗi đo RAM máy ngủ:", e)
        a_ram, a_cpu, f_ram, f_cpu, why = win_caps(st, full=True)   # 28/11h: sức chứa THẬT (RAM chính + luồng mọi CPU) + lý do ngừng nhận
        if "gpu" in why and any(g.get("stuck") for g in g_list): why = ["gpu_stuck" if w == "gpu" else w for w in why]
        c_ram, c_cpu = caps_stop(a_ram, a_cpu, f_ram, f_cpu, why)   # sức chứa BÁN: đang ngừng nhận → = đã cấp (như cũ)
        try: zz, zz_full, nz = rr_write(st, a_ram, c_ram)
        except Exception as e: print("lỗi ghi phần giữ RAM máy ngủ:", e)
    if WIN:                                             # 13/11: sức chứa THẬT → % đầy cho web; sức chứa BÁN (95%) → cap_ram / cap_cpu
        stop = FULL_PCT
        c_ram, c_cpu = sell_cap(a_ram, c_ram), sell_cap(a_cpu, c_cpu)
        try:                                            # 09/12n: ngưỡng tự ngừng (VD 80%) = trần bán → web không bán / đổi máy chủ không chọn quá ngưỡng
            _app = float(ap_cfg()[0])
            if _app > 0: c_ram, c_cpu = max(a_ram, min(c_ram, f_ram * _app / 100)), max(a_cpu, min(c_cpu, f_cpu * _app / 100))
        except Exception: pass
        if time.time() < _FULL["until"]: c_ram, c_cpu = a_ram, a_cpu; why.append("full")    # 16/11: vừa hết chỗ lúc tạo máy → báo web hết chỗ ít phút
        bb = busy_boot(); sk_ = "" if bb else sick_why()
        if bb or sk_: c_ram, c_cpu = a_ram, a_cpu; why.append("boot" if bb else "sick")    # 16/11f/g: quá tải / máy mới không lên → web bán máy chủ khác
        uw = unstable_why()
        if uw: c_ram, c_cpu = a_ram, a_cpu; why.append(uw)  # 08/12e: vừa sập / đang bật lại hàng loạt / sập nhiều lần → web + máy chủ khác thấy hết chỗ
    else:                                               # Linux: c_ram đã là LIMIT_PCT % RAM (như cũ) → sức chứa thật = 100%
        f_ram, f_cpu, stop = (ram_t * RAM_OVER if c_ram > a_ram else c_ram), c_cpu, float(LIMIT_PCT)
    fill = 100 * max(a_ram / f_ram if f_ram > 0 else 1.0, a_cpu / f_cpu if f_cpu > 0 else 1.0)
    metrics = {"cpu_pct": cp_now, "cpu_avg5": avg5, "cpu_over": CPU_OVER, "cpu_busy_pct": CPU_BUSY, "cpu_busy": busy, "ram_over": RAM_OVER, "ram_pct": ram_pct, "ram_busy_pct": RAM_BUSY, "ram_busy": ram_busy, "disk_busy": disk_busy, "disk_busy_pct": DISK_BUSY, "load": [round(x, 2) for x in os.getloadavg()], "cpu_temp": cpu_temp(),
               "ram_used": round(ram_t - ram_avail, 1), "gpus": g_list, "gpu_avg5": g_avg, "vram_avg5": v_avg, "gpu_busy_pct": GPU_BUSY, "vram_busy_pct": VRAM_BUSY, "gpu_busy": g_why == "gpu", "vram_busy": g_why == "vram",
               "vram_gpu_pct": VRAM_GPU, "vram_full_pct": VRAM_FULL, "vram_tight": bool(VRAM_BUSY and v_avg is not None and v_avg >= VRAM_BUSY and g_why != "vram"), "disk_data": disk(DATA_ROOT), "disk_root": disk("/"),
               "running": running, "sleeping": sum(1 for p in st if p.get("sleep") and p.get("hold")), "uptime_h": up_h, "base": BASE, "primary": PRIMARY, "renew_v": 2}     # renew_v 2: gia hạn chỉ xoá ngày chờ khi đã ghi được
    metrics.update(gpu_hot_c=GPU_HOT, gpu_hot=bool(g_hot), gpu_temp5=g_temp5)   # 06/12c: ngưỡng nóng + trạng thái + TB 2 phút
    if WIN: metrics.update(ram_over=WIN_RAM_OVER, sleep_gb=round(zz, 1), sleep_full_gb=round(zz_full, 1), sleep_pct=round(100 * ram_ratio() / WIN_RAM_OVER))   # web: máy ngủ giữ bao nhiêu RAM
    metrics.update(cap_ram_full=round(f_ram, 1), cap_cpu_full=round(f_cpu, 1), full_pct=stop, fill_pct=round(min(100.0, fill), 1))   # web: % đầy cho khách (SQL v33)
    if WIN:                                             # 28/11h: lý do ngừng nhận · CPU đủ mọi nhóm (2 CPU) · % từng CPU · RAM ảo (chỉ để xem)
        metrics["stop"] = why
        try:
            ci = win_cpu_info()
            metrics.update(cpu_threads=ci.get("threads"), cpu_sockets=ci.get("sockets") or None, cpu_cores=ci.get("cores") or None,
                           cpu_groups=ci.get("groups"), cpu_name=ci.get("name") or None, cpu_rule=[CAP_CPU, CPU_SELL_X, CPU_KEEP])
            metrics["ram_rule"] = [round(cap_ram(), 1), CAP_RAM_PCT if CAP_RAM_AUTO else 0]    # 30/11b: [trần RAM bán, % RAM thật (0 = admin tự đặt CAP_RAM)]
            if _CPU.get("sock"): metrics["cpu_sock_pct"] = _CPU["sock"]
            h5 = cpu_hot5()
            if h5 is not None: metrics.update(cpu_hot5=h5, cpu_hot_pct=CPU_HOT)
            elif _CPU.get("grp"): metrics["cpu_grp_pct"] = _CPU["grp"]
        except Exception as e: print("lỗi đọc CPU:", e)
        sw_ = win_swap()
        if sw_: metrics["swap_used"], metrics["swap_total"] = sw_
    if WIN:                                             # 06/12d: cân CPU giữa 2 CPU
        try:
            cf_ = cf_metric()
            if cf_: metrics["cpu_fair"] = cf_
        except Exception as e: print("lỗi báo cân CPU:", e)
    if gf: metrics.update(gpu_top=gf.get("top") or [], gpu_held=held, gpu_fair=gf.get("fair"), gpu_hog=gf.get("hog"), gpu_other=gf.get("other") or [])   # 27/11a: máy nào ăn card
    try: metrics["sw"] = sw_info()                      # 23/11f: bản đang chạy + lần cập nhật gần nhất (web: thẻ máy chủ · máy chủ khác: tự theo)
    except Exception as e: print("lỗi đọc sổ cập nhật:", e)
    try:
        _ri = relay_info()                                 # 30/11a: VPS trung chuyển nội địa (bật / lỗi / tắt) → web: thẻ máy chủ
        if _ri: metrics["relay"] = _ri
    except Exception: pass
    cr = None
    if WIN:                                             # 03/12m: sổ khởi động lại + sổ đường nối · 06/12c: bằng chứng tắt ngang / sập
        try: metrics["rs"] = _RS["val"] = restart_info()          # 09/12n: unstable_why đọc bản này (rstorm)
        except Exception: pass
        try:
            _ro = routes_info()
            if _ro: metrics["routes"] = _ro
        except Exception: pass
        try:
            cr = crash_scan()
            if cr:
                metrics["crash"] = cr
                if metrics.get("uptime_h") is None and cr.get("boot"):
                    metrics["uptime_h"] = round(max(0.0, time.time() - cr["boot"]) / 3600, 1)
        except Exception: pass
    metrics["move"] = 1 if (MV_ON and mv_support()) else 0           # 27/11n: web chỉ cho chọn máy chủ đích đã có phần chuyển máy
    try:                                                # 28/11f: đồng hồ lệch (đã tự bù) · bản Windows (< 18362 = không có WGC → dễ lag) · điểm lag
        metrics["clock_off_s"] = round(clock_off()); metrics["lag_pen"] = lag_pen()
        if _CLK.get("last"): metrics["clock_fix"] = _CLK["last"]
        b = win_build()
        if b: metrics["win_build"] = b; metrics["wgc"] = b >= WGC_MIN_BUILD
    except Exception: pass
    if _ng["clash"]: metrics["clash"] = dict(_ng["clash"])     # 30/11e: máy khác cũng đang báo cáo tên này → thẻ máy chủ trên web hiện cảnh báo
    try: metrics["host"] = str(os.environ.get("COMPUTERNAME") or socket.gethostname() or "")[:64]   # 24/11: tên máy → web nối dòng máy chủ với "điều khiển từ xa" (agent CloudBlue PC)
    except Exception: pass
    try:                                                # 28/11c: 🤖 đầy ≥ ngưỡng → tự Ngừng nhận máy · giảm ≤ ngưỡng − 20% → tự Nhận máy lại
        ap = autopause_tick(metrics.get("fill_pct"))
        if ap: metrics["autopause"] = ap
    except Exception as e: print("lỗi tự ngừng / nhận máy:", e)
    try:                                                # 17/12r1 · C2: tình trạng các khe Box P30
        _bm = (_real.get("box_metrics") if "_real" in globals() else None) or {}
        if _bm: metrics["real_box"] = dict(_bm)
    except Exception: pass
    body = {"id": NODE_ID, "cpu_total": cpu_t, "ram_total": round(ram_t, 1), "cap_cpu": round(c_cpu, 1), "cap_ram": round(c_ram, 1),
            "alloc_cpu": a_cpu, "alloc_ram": a_ram, "phones": len(st), "limit_pct": LIMIT_PCT, "metrics": metrics,
            "updated_at": now().isoformat()}
    if eng_due() or not _eng["emu"]: _eng_bg()          # 24/11b: vừa tạo máy mẫu → đọc ngay · thiếu máy mẫu: 2 phút / lần · đủ: 10 phút / lần
    eng = _eng                                          # 10/12z: đọc ở luồng riêng — báo cáo KHÔNG chờ giả lập (chưa đọc xong → báo phần còn lại)
    metrics["missing_tpl"] = list(eng.get("missing") or [])                      # web: thẻ máy chủ báo thiếu máy mẫu
    if eng["emu"] and not _hb_old["v"]:
        body.update(engine=eng["emu"], androids=",".join(eng["androids"]) or ("-" if eng.get("none") else ""))   # "-" = không bán bản nào (KHÔNG phải Android 9)
    if not emu_none() and bool(eng.get("none")) != bool(_alert["none"]) and (_alert["none"] is not None or eng.get("none")):
        notify(f"⚠️ <b>{NODE_ID}</b>: giả lập {eng['emu']} thiếu máy mẫu {', '.join(eng.get('missing') or []) or '?'} → máy chủ này KHÔNG bán được bản Android nào, "
               f"web không chia đơn vào đây. Tạo máy mẫu (đúng tên, để tắt) là tự bán lại sau ~2 phút." if eng.get("none") else
               f"✅ <b>{NODE_ID}</b>: đã có máy mẫu — bán lại Android {', '.join(eng['androids'])}.")
    _alert["none"] = bool(eng.get("none"))
    try:
        sb("POST", "cloud_nodes", body, {"Prefer": "resolution=merge-duplicates,return=minimal"}); _hb_ok[0] = time.time()
    except urllib.error.HTTPError as e:
        if e.code == 400 and "engine" in body:      # web chưa chạy SQL v20 (chưa có cột engine/androids) → báo như cũ
            _hb_old["v"] = True; body.pop("engine", None); body.pop("androids", None)
            print("   (web chưa chạy SQL v20 — chưa báo được loại giả lập / bản Android)")
            sb("POST", "cloud_nodes", body, {"Prefer": "resolution=merge-duplicates,return=minimal"})
        else: raise
    # Báo Telegram 1 lần khi chạm ngưỡng (và khi có chỗ trở lại)
    prev_hot = _alert.get("hot")
    if bool(g_hot) != bool(prev_hot) and (prev_hot is not None or g_hot):   # 06/12c: card đồ hoạ QUÁ NÓNG / đã mát lại
        hg = max((g for g in g_list if g.get("temp") is not None), key=lambda g: g["temp"], default=None)
        t_show = round(hg["temp"]) if hg else (round(g_temp5) if g_temp5 is not None else "?")
        if g_hot:
            clk_s = f", xung còn {hg['clk']:.0f}/{hg['clk_max']:.0f} MHz" if hg and hg.get("clk") and hg.get("clk_max") else ""
            notify(f"🔥 <b>{NODE_ID}: card đồ hoạ QUÁ NÓNG {t_show}°C</b> (ngưỡng {GPU_HOT}°C{clk_s}) — tạm ngừng nhận máy mới. "
                   "Card nóng tới ~95°C là Windows sập / tự khởi động lại. "
                   "Cần: kiểm quạt card có quay không, vệ sinh bụi, thay keo tản nhiệt, thông gió thùng máy.")
        else:
            notify(f"✅ {NODE_ID}: card đồ hoạ đã mát lại ({t_show}°C) — nhận máy mới trở lại.")
    _alert["hot"] = bool(g_hot)
    if WIN and cr:                                      # 06/12c: máy chủ tắt ngang ≥ 2 lần trong 24h → báo tối đa 1 lần / 3 giờ
        n24 = int(cr.get("n24") or 0)
        if not _alert.get("crash_init"):
            ct0, cn0 = _crash_alert_load()
            if ct0 > float(_alert.get("crash_t") or 0.0): _alert["crash_t"] = ct0
            if cn0 and not _alert.get("crash_n"): _alert["crash_n"] = cn0
            _alert["crash_init"] = True
        prev_cn = int(_alert.get("crash_n") or 0); last_ct = float(_alert.get("crash_t") or 0.0); now_t = time.time()
        if n24 >= 2 and n24 > prev_cn and now_t - last_ct >= 3 * 3600:
            code = (cr.get("codes") or ["0"])[0]
            cmsg = f"🚨 {NODE_ID}: máy chủ tắt ngang {n24} lần trong 24 giờ (gần nhất {cr.get('last') or '?'}, mã {code} = {crash_meaning(code)})"
            if g_hot:
                hg = max((g for g in g_list if g.get("temp") is not None), key=lambda g: g["temp"], default=None)
                t_hot = round(hg["temp"]) if hg else (round(g_temp5) if g_temp5 is not None else "?")
                cmsg += f" — card đang {t_hot}°C, nhiều khả năng do QUÁ NHIỆT"
            notify(cmsg)
            _alert["crash_t"] = now_t; _alert["crash_n"] = n24; _crash_alert_save(now_t, n24)
        elif n24 < prev_cn:
            _alert["crash_n"] = n24; _crash_alert_save(last_ct, n24)
    full = a_ram >= c_ram - 1 or a_cpu >= c_cpu - 1
    sk = [g for g in g_list if g.get("stuck")]           # 27/11k: card kẹt xung nghỉ (lời báo riêng)
    hot_only = (full and g_hot and not (busy or ram_busy or disk_busy or g_why)) or (not full and prev_hot and not g_hot)
    if _alert["full"] is not None and full != _alert["full"] and not hot_only:
        notify((f"🚨 <b>{NODE_ID}: CPU thật đang {avg5:.0f}%</b> (ngưỡng {CPU_BUSY}%) — tạm ngừng nhận máy mới." if busy else
                f"🚨 <b>{NODE_ID}: RAM thật đang dùng {ram_pct:.0f}%</b> (ngưỡng {RAM_BUSY}%) — tạm ngừng nhận máy mới." if ram_busy else
                f"🚨 <b>{NODE_ID}: ổ cứng sắp đầy</b> (ngưỡng {DISK_BUSY}%) — tạm ngừng nhận máy mới. Xoá bớt máy hết hạn / file thừa." if disk_busy else
                (f"🚨 <b>{NODE_ID}: card đồ hoạ KẸT XUNG NGHỈ</b> — bận {sk[0]['util']:.0f}% mà chỉ {sk[0]['clk']:.0f}/{sk[0]['clk_max']:.0f} MHz"
                 + (f", {sk[0]['pwr']:.0f} W" if sk[0].get("pwr") is not None else "") + " → máy khách trên máy chủ này lag. Tạm ngừng nhận máy mới. "
                 "Khởi động lại máy chủ lúc vắng khách; vẫn kẹt → tắt máy, cắm lại chặt dây nguồn 8 pin của card (không qua dây chia / chuyển), kiểm nguồn."
                 if sk else f"🚨 <b>{NODE_ID}: card đồ hoạ đang chạy {g_avg or 0:.0f}%</b> (TB 5 phút, ngưỡng {GPU_BUSY}%) — tạm ngừng nhận máy mới.") if g_why == "gpu" else
                f"🚨 <b>{NODE_ID}: VRAM card đồ hoạ đầy {v_avg or 0:.0f}%</b> (TB 5 phút, ngưỡng {VRAM_BUSY}%) — tạm ngừng nhận máy mới." if g_why == "vram" else
                f"🚨 <b>{NODE_ID} đã đầy {min(100.0, fill):.0f}%</b> (ngưng nhận ở {stop:g}%) — RAM cấp {a_ram:.0f}/{f_ram:.0f}GB, CPU cấp {a_cpu:.0f}/{f_cpu:.0f}."
                + (f" Đang giữ {zz:.0f}GB RAM cho {nz} máy ngủ (khách mở là bật lại)." if nz else "")) + " Đơn mới sang máy chủ khác (mọi máy chủ đều đầy thì khách thấy HẾT HÀNG)."
               if full else f"✅ <b>{NODE_ID}</b> đã có chỗ trống trở lại (RAM cấp {a_ram:.0f}/{ram_t:.0f}GB).")
    _alert["full"] = full

def running(name):
    ps = phone_state(name)
    if ps and ps.get("kind") == "gpu":          # máy GPU chạy bằng dịch vụ cloudgpu@TÊN
        return subprocess.run(["systemctl", "is-active", "-q", f"cloudgpu@{name}"]).returncode == 0
    r = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", name], capture_output=True, text=True)
    if threading.current_thread() is threading.main_thread(): _loop_t[0] = max(_loop_t[0], time.time())
    return r.stdout.strip() == "true"

_sec_t = {"pull": 0.0, "watch": 0.0, "miss": 0}
def sec_tick():
    """🛡️ Bot gác bảo mật (SQL v29): máy chủ chính nhắn Telegram cảnh báo ĐỎ / VÀNG (mỗi cảnh báo chỉ 1 máy chủ gửi);
       Supabase chưa bật pg_cron thì máy chủ chạy luôn lượt quét 5 phút / lần. Chưa chạy v29 → im lặng, thử lại sau 30 phút."""
    if not PRIMARY: return
    t = time.time()
    if _sec_t["miss"] and t - _sec_t["miss"] < 1800: return
    if t - _sec_t["watch"] >= 300:
        _sec_t["watch"] = t
        try: sb("POST", "rpc/sec_watch", {})
        except Exception as e:
            if "sec_watch" in str(e) or "404" in str(e): _sec_t["miss"] = t; return
    if t - _sec_t["pull"] >= 60:
        _sec_t["pull"] = t
        try: rows = sb("POST", "rpc/sec_alerts_pull", {"p_limit": 20}) or []
        except Exception: rows = []
        for r in (rows if isinstance(rows, list) else [])[:20]:
            msg = str(r.get("msg") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            try: notify(("🚨" if r.get("level") == "crit" else "⚠️") + " <b>BẢO MẬT CLOUDBLUE</b>\n" + msg + "\n👉 Admin › 🛡️ Bảo mật")
            except Exception: pass

def asleep(name):
    """Máy đang NGỦ (phonectl idle tắt vì lâu không dùng; khách mở máy → phát hình bật lại): dấu ngủ + hold."""
    q = phone_state(name) or {}
    return bool(q.get("sleep") and q.get("hold"))

def do_locks():
    """Máy admin khoá → tắt; hết hạn khoá → tự mở khoá; máy đang chạy mà bị tắt ngoài ý muốn → bật lại."""
    rows = sb("GET", "cloud_phones?status=eq.active&select=id,container,locked,locked_until") or []
    t = now(); relaunch = []
    for row in rows:
        name = row.get("container") or cname(row)
        if not phone_state(name) or mv_busy(name): continue     # 27/11n: máy đang chuyển sang máy chủ khác → không tắt / bật lại
        lk = bool(row.get("locked"))
        if lk and row.get("locked_until") and parse_dt(row["locked_until"]) <= t:
            patch(row["id"], {"locked": False, "locked_until": None, "lock_reason": None}); lk = False
            print(f"[mở khoá] {name} (hết thời hạn khoá)")
        on = running(name)
        if lk and on:
            print(f"[khoá] tắt {name}"); phonectl(["stop", name])
        elif not lk and not on and asleep(name):
            continue                        # máy NGỦ (tự tắt vì lâu không dùng) → khách mở máy thì phát hình bật lại
        elif not lk and not on:
            relaunch.append(name)
    if relaunch:                                            # 14/11: bật lần lượt (phonectl giãn cách) ở luồng riêng — không chặn nhận đơn
        def go(names=tuple(relaunch)):
            for nm in names:
                print(f"[bật lại] {nm}")
                try: phonectl(["start", nm])
                except Exception as e: print("lỗi bật lại:", e)
        bg_job("relaunch", go)

# 27/11a · CHIA ĐỀU CARD ĐỒ HOẠ: ~1 phút / lần "phonectl gpufair" — đo % card từng máy, máy ăn quá phần lúc card bận → hạ ưu tiên card
#          (máy khác được card trước). Kết quả báo web (gpu_top) + phần card của máy đã bị hạ ưu tiên KHÔNG tính là "card quá tải".
GF_ON = WIN and (not EMU_NONE) and _f("GPU_FAIR", 1) > 0
_gfair = {"t": 0.0, "res": None, "said": 0.0}
def _gf_loop():
    while True:
        try:
            r = subprocess.run(["python3", PHONECTL, "gpufair"], capture_output=True, text=True, timeout=240)
            o = (r.stdout or "") + (r.stderr or "")
            for ln in o.splitlines():
                if ln.startswith("GPUFAIR_ACT"): print("[card]", ln[12:].strip())
                elif ln.startswith("GPUFAIR "):
                    try: j = json.loads(ln[8:])
                    except ValueError: j = None
                    if isinstance(j, dict) and j.get("ok"): _gfair.update(t=time.time(), res=j)
                    elif isinstance(j, dict) and time.time() - _gfair["said"] > 6 * 3600: _gfair["said"] = time.time(); print("[card] chưa chia đều được:", j.get("why"))
            if r.returncode == 2 and "invalid choice" in o and time.time() - _gfair["said"] > 6 * 3600:
                _gfair["said"] = time.time(); print("[card] phonectl.py bản cũ chưa có lệnh gpufair")
        except Exception as e:
            print("lỗi chia đều card:", e)
        time.sleep(60)
def gf_fresh():
    """Kết quả chia đều card gần nhất (≤ 5 phút) hoặc None."""
    return _gfair["res"] if _gfair["res"] and time.time() - _gfair["t"] <= 300 else None

# 06/12d · ⚖️ CÂN CPU GIỮA 2 CPU: ~1 phút / lần "phonectl cpufair" — Windows đặt mỗi máy ảo vào 1 nhóm CPU lúc bật (chia vòng, không chia
#          lại) → máy dồn về 1 CPU (đo 06/12: 53% · 19%). Nhóm nóng ≥ 35% và lệch ≥ 15 điểm → dời vài máy sang CPU nguội (đổi nhóm từng
#          luồng, máy vẫn chạy). Tắt cho MỌI máy chủ: web admin (settings.data.cpu_fair = false → trả máy đã dời về chỗ cũ) · riêng máy
#          chủ này: CPU_FAIR=0 trong cloudphone.conf. Kết quả báo web (metrics.cpu_fair: % từng nhóm, số máy mỗi nhóm, đã dời, bị chặn).
CF_ON = WIN and (not EMU_NONE) and _f("CPU_FAIR", 1) > 0
_cfair = {"t": 0.0, "res": None, "said": 0.0, "off": False, "log": []}
def cf_site_on():
    """Công tắc chung trên web (settings.data.cpu_fair): chưa đặt / true → BẬT; false / 0 / "off" → TẮT."""
    v = _site_data(300).get("cpu_fair")
    return not (v is False or str(v).strip().lower() in ("0", "false", "off", "no", "tat"))
def _cf_loop():
    time.sleep(90)                                          # máy chủ vừa bật: chờ máy khách lên rồi mới cân
    while True:
        try:
            on = cf_site_on()
            if on or not _cfair["off"]:
                r = subprocess.run(["python3", PHONECTL, "cpufair"] + ([] if on else ["--reset"]), capture_output=True, text=True, timeout=180)
                o = (r.stdout or "") + (r.stderr or "")
                for ln in o.splitlines():
                    if ln.startswith("CPUFAIR_ACT"): print("[cân CPU]", ln[12:].strip())
                    elif ln.startswith("CPUFAIR "):
                        try: j = json.loads(ln[8:])
                        except ValueError: j = None
                        if isinstance(j, dict) and j.get("ok"):
                            now = time.time(); lg = [x for x in _cfair["log"] if now - x[0] < 86400]
                            lg += [(now, str(m.get("n")), m.get("f"), m.get("to")) for m in (j.get("moved") or []) if not m.get("dry")]
                            _cfair.update(t=now, res=j, log=lg[-200:], off=not on)
                        elif isinstance(j, dict) and time.time() - _cfair["said"] > 6 * 3600: _cfair["said"] = time.time(); print("[cân CPU] chưa cân được:", j.get("why"))
                if r.returncode == 2 and "invalid choice" in o and time.time() - _cfair["said"] > 6 * 3600:
                    _cfair["said"] = time.time(); print("[cân CPU] phonectl.py bản cũ chưa có lệnh cpufair")
        except Exception as e:
            print("lỗi cân CPU:", e)
        time.sleep(60)
def cf_metric():
    """metrics.cpu_fair cho web (kết quả ≤ 5 phút): % + số luồng từng nhóm, số máy + luồng máy khách mỗi nhóm, đã dời 24 giờ, bị chặn."""
    j = _cfair["res"]
    if _cfair["off"] and j: return {"off": True, "t": j.get("t")}          # admin đã tắt → báo "đang tắt" suốt (vòng không chạy nữa)
    if not j or time.time() - _cfair["t"] > 300: return None
    now = time.time(); lg = [x for x in _cfair["log"] if now - x[0] < 86400]
    return {"t": j.get("t"), "g": [x.get("pct") for x in j.get("grp") or []], "n": [x.get("n") for x in j.get("grp") or []], "vm": j.get("vm"),
            "use": j.get("use"), "pin": j.get("pinned", 0), "deny": j.get("deny", 0), "unk": j.get("unk", 0), "why": j.get("why", ""),
            "mv24": len(lg), "last": [{"n": x[1], "to": x[3], "t": int(x[0])} for x in lg[-3:]], "cfg": j.get("cfg")}

IDLE_ON = WIN and (not EMU_NONE) and _f("IDLE_STOP_MIN", 30) > 0          # Windows: máy rảnh lâu tự NGỦ (phonectl idle) · IDLE_STOP_MIN=0 → tắt
_idle = {"th": None, "old": 0.0, "skip": 0.0}
def idle_job():
    """~2 phút/lần: máy khách đứng ở MÀN HÌNH CHÍNH, không ai xem, CPU thấp liền IDLE_STOP_MIN phút → phonectl cho NGỦ (tắt êm,
       giữ dữ liệu). Máy treo game không bao giờ bị tắt. Khách mở máy → bluestream gọi phonectl wake bật lại."""
    off = not ngu_on()                                              # 10/12c: mặc định TẮT ngủ đông — chỉ đo mốc "không ai dùng"
    try: r = subprocess.run(["python3", PHONECTL, "idle"] + (["--khong-ngu"] if off else []), capture_output=True, text=True, timeout=900)
    except Exception as e: print("lỗi cho máy ngủ:", e); return
    o = (r.stdout or "") + (r.stderr or "")
    if r.returncode == 2 and ("invalid choice" in o or "--khong-ngu" in o):  # phonectl.py cũ chưa có lệnh idle / chưa biết tắt ngủ → KHÔNG chạy lệnh cũ
        if time.time() - _idle["old"] > 6 * 3600: _idle["old"] = time.time(); print("[ngủ] phonectl.py bản cũ chưa biết tắt ngủ đông — tải phonectl.py mới (lệnh A)")
        return
    if off and time.time() - _idle.get("said_off", 0.0) > 6 * 3600:
        _idle["said_off"] = time.time()
        for ln in o.splitlines():
            if ln.startswith("IDLE_OK"): print("[ngủ]", ln.strip())
    for ln in o.splitlines():
        if ln.startswith("NGU"): print("[ngủ]", ln.strip())
        elif ln.startswith("IDLE_SKIP") and time.time() - _idle["skip"] > 3600: _idle["skip"] = time.time(); print("[ngủ]", ln.strip())

_cancel_try = {}          # máy xoá chưa được: {id đơn: (số lần lỗi, lúc được thử lại)}
def do_cancel(row):
    """Khách / admin / ĐỔI ANDROID bấm xoá → xoá máy ảo + toàn bộ dữ liệu. CHỈ ghi "đã huỷ" khi giả lập CHẮC CHẮN không còn máy:
       đổi Android đợi đúng lúc này mới tạo máy mới → khách không bao giờ dùng được 2 máy. Xoá chưa được (giả lập bận / lỗi)
       → giữ "đang huỷ" (khách vẫn không mở được), thử lại giãn dần 1 → 15 phút, báo admin."""
    if row.get("real_device"): return real_finish(row, "Đã huỷ — máy thật đã trả lại cửa hàng, app và file của bạn đã được xoá.")
    pid = row["id"]; n, nxt = _cancel_try.get(pid, (0, 0))
    if time.time() < nxt: return
    name = row.get("container") or cname(row)
    if mv_busy(name): return                                   # 27/11n: đang chuyển máy chủ → lượt chuyển tự bỏ (máy khách đã huỷ), xong mới xoá
    print(f"[huỷ] {name}")
    r = phonectl(["delete", name])
    o = (r.stdout or "") + (r.stderr or "")
    gone = (r.returncode == 0 and "Chưa xoá được" not in o) or (r.returncode == 1 and "Không có máy tên này" in o)
    if not gone:
        n += 1; wait = min(60 * n, 900); _cancel_try[pid] = (n, time.time() + wait)
        why = (o.strip().splitlines() or ["?"])[-1]
        print(f"   ⚠ chưa xoá được {name} (lần {n}, {wait}s sau thử lại): {why[:200]}")
        if n in (1, 5) or n % 20 == 0:
            notify(f"⚠️ <b>{NODE_ID}</b>: chưa xoá được máy <b>{row.get('name') or name}</b> ({name}) — máy chủ tự thử lại. Lý do: {why[:160]}")
        return
    _cancel_try.pop(pid, None)
    patch(pid, {"status": "cancelled"})

def release_switch_waits():
    """ĐỔI ANDROID: máy mới chờ máy cũ bị xoá (node 'wait-old'). Máy cũ xoá mãi chưa xong — máy chủ giữ nó mất kết nối > 3 phút,
       hoặc giả lập lỗi > 10 phút — thì web ghi máy cũ đã xoá (khách đằng nào cũng không mở được máy cũ) để máy mới được tạo.
       Máy ảo cũ còn sót trên máy chủ: admin bấm 🧹 Xoá sạch (phonectl dondep --xoa)."""
    rows = sb("GET", "cloud_phones?node=eq.wait-old&status=eq.pending&select=id,replaces") or []
    if not rows: return
    alive = {r.get("id") for r in live_nodes()}
    for w in rows:
        if not w.get("replaces"): continue
        o = (sb("GET", f"cloud_phones?id=eq.{w['replaces']}&select=id,status,node,updated_at,name,container") or [None])[0]
        if not o or o.get("status") == "cancelled":
            sb("PATCH", f"cloud_phones?id=eq.{w['id']}&node=eq.wait-old", {"node": None}, {"Prefer": "return=minimal"})
            print(f"[đổi Android] máy mới {w['id'][:8]} hết chờ (máy cũ đã xoá)"); continue
        if o.get("status") != "cancelling": continue
        try: age = (now() - parse_dt(o["updated_at"])).total_seconds()
        except Exception: age = 0
        off = bool(o.get("node")) and o["node"] not in alive
        if (off and age > 180) or age > 600:
            sb("PATCH", f"cloud_phones?id=eq.{o['id']}&status=eq.cancelling",
               {"status": "cancelled", "error": "Đổi Android: máy chủ chưa xoá kịp máy cũ — web ghi đã xoá để tạo máy mới ngay."},
               {"Prefer": "return=minimal"})
            why = f"máy chủ {o.get('node')} mất kết nối" if off else "giả lập chưa xoá được sau 10 phút"
            print(f"[đổi Android] {o.get('container') or o['id'][:8]}: {why} → web ghi máy cũ đã xoá, máy mới được tạo")
            notify(f"🧹 <b>Đổi Android</b>: máy cũ <b>{o.get('name') or ''}</b> ({o.get('container') or '?'}, {o.get('node') or '?'}) chưa xoá được ({why}) "
                   f"→ web ghi đã xoá để khách có máy mới. Máy ảo cũ còn sót: admin → ĐT đám mây → 🧹 Xoá sạch.")

_renew_note = {}
def do_renew(row):
    """Khách đã trả tiền gia hạn (hoặc admin cộng ngày) → cộng vào máy rồi ghi hạn mới lên web.
       CHỈ xoá số ngày chờ cộng khi máy chủ ĐÃ ghi được hạn mới (bản cũ xoá luôn dù phonectl không ghi được → khách mất ngày).
       Chưa ghi được → giữ nguyên, 15 giây sau thử lại, báo admin (1 lần / giờ / máy)."""
    if row.get("real_device"): return real_renew(row)           # 28/11e · 📱 máy thật: cộng ngày, không có máy ảo
    name = row.get("container") or cname(row)
    if mv_busy(name): return                                   # 27/11n: đang chuyển máy chủ → cộng ngày ở máy chủ mới (dòng web giữ ngày chờ)
    d = int(row["pending_renew_days"])
    before = phone_state(name)
    old = parse_dt(before["expires"]) if before and before.get("expires") else None
    db_old = parse_dt(row["expires_at"]) if row.get("expires_at") else None
    gap = datetime.timedelta(days=d) - datetime.timedelta(minutes=5)
    if before and old and db_old and old >= db_old + gap:          # lần trước ĐÃ cộng vào máy chủ nhưng ghi lên web lỗi (mạng) → chỉ ghi lại, KHÔNG cộng lần 2
        print(f"[gia hạn] {name} +{d}n đã cộng từ lần trước → chỉ ghi hạn lên web")
        patch(row["id"], {"pending_renew_days": 0, "expires_at": old.isoformat(), "status": "active", "error": None, "stream_url": stream_url(before["port"])})
        return
    print(f"[gia hạn] {name} +{d}n")
    args = ["renew", name, "--days", str(d)]
    r = phonectl(args + (["--base", db_old.isoformat()] if db_old else []))      # cộng từ hạn muộn hơn (máy chủ / web)
    if r.returncode == 2 and "--base" in (r.stderr or ""):                       # phonectl cũ chưa hiểu --base
        r = phonectl(args)
    ps = phone_state(name)
    new = parse_dt(ps["expires"]) if ps and ps.get("expires") else None
    floor = max([x for x in (old, db_old) if x] or [now()])
    if not new or new < floor + gap:                                             # máy chủ CHƯA ghi được hạn mới (thước đo: file, không phải mã thoát)
        why = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-1:] or ["?"]
        print(f"   ⚠ gia hạn {name} CHƯA ghi được (giữ +{d} ngày chờ, thử lại sau): {why[0][:200]}")
        if time.time() - _renew_note.get(name, 0) > 3600:
            _renew_note[name] = time.time()
            try: notify(f"⚠️ <b>{NODE_ID}</b>: gia hạn máy <b>{row.get('name') or name}</b> +{d} ngày chưa ghi được — máy chủ tự thử lại mỗi 15 giây. Lý do: {why[0][:160]}")
            except Exception: pass
        return
    patch(row["id"], {"pending_renew_days": 0, "expires_at": new.isoformat(), "status": "active", "error": None, "stream_url": stream_url(ps["port"])})
    _renew_note.pop(name, None)

def do_expiry(row):
    """Hết hạn → tạm dừng (giữ dữ liệu 30 phút). Quá 30 phút → xoá máy + toàn bộ dữ liệu."""
    if row.get("real_device"): return real_expiry(row)          # 28/11e · 📱 máy thật: tạm dừng → dọn máy, trả máy
    name = row.get("container") or cname(row)
    if mv_busy(name): return                                   # 27/11n: đang chuyển máy chủ → máy chủ mới lo hạn sau khi chuyển xong
    ps = phone_state(name)
    if int(row.get("pending_renew_days") or 0) > 0: return      # khách vừa gia hạn, máy chủ đang cộng → không tạm dừng / xoá
    ex = [parse_dt(x) for x in ((ps or {}).get("expires"), row.get("expires_at")) if x]
    exp = max(ex) if ex else None                            # lấy hạn MUỘN hơn (máy chủ / web) — lệch nhau thì không tắt nhầm máy khách
    if not exp: return
    t = now()
    m = maint_state()
    if m["on"]: return                       # đang bảo trì: không tạm dừng / không xoá máy khách
    start = max(exp, m["off_at"]) if m["off_at"] else exp   # hết hạn lúc bảo trì → 30 phút tính từ lúc tắt bảo trì
    if t > start + datetime.timedelta(minutes=GRACE_MIN):
        pid = row["id"]; n, nxt = _cancel_try.get(pid, (0, 0))
        if time.time() < nxt: return
        print(f"[xoá hết hạn] {name}")
        if ps or str(name).startswith("cp_"):               # 14/11: xoá hẳn (cả máy sót trong giả lập) — chưa xoá được thì CHƯA ghi huỷ, thử lại sau
            r = phonectl(["delete", name]); o = (r.stdout or "") + (r.stderr or "")
            gone = (r.returncode == 0 and "Chưa xoá được" not in o) or (r.returncode == 1 and "Không có máy tên này" in o)
            if not gone:
                n += 1; wait = min(60 * n, 900); _cancel_try[pid] = (n, time.time() + wait)
                why = (o.strip().splitlines() or ["?"])[-1]
                print(f"   ⚠ chưa xoá được {name} (lần {n}, {wait}s sau thử lại): {why[:200]}")
                if n in (1, 5) or n % 20 == 0:
                    notify(f"⚠️ <b>{NODE_ID}</b>: máy hết hạn <b>{name}</b> chưa xoá được — máy chủ tự thử lại. Lý do: {why[:160]}")
                return
        _cancel_try.pop(pid, None)
        patch(row["id"], {"status": "cancelled", "error": f"Hết hạn quá {GRACE_MIN} phút không gia hạn — máy và dữ liệu đã bị xoá."})
    elif t > exp and row["status"] == "active":
        print(f"[tạm dừng] {name} hết hạn, chờ gia hạn {GRACE_MIN} phút")
        if ps: phonectl(["stop", name])
        patch(row["id"], {"status": "expired"})

# ---------- 28/11e · 📱 BLUEREAL — ĐIỆN THOẠI THẬT (SQL v70) ----------
# Điện thoại thật cắm USB vào máy chủ này (bật "Gỡ lỗi USB", bấm "Cho phép" lần đầu): mỗi 30 giây máy chủ đọc adb devices → báo real_seen
# (admin thấy "máy đang cắm" để thêm vào kho) + ghi lần thấy / pin của máy trong kho (real_devices.node = máy chủ này). Còn hàng chỉ tính máy
# máy chủ vừa thấy (≤ 3 phút). Đơn thuê (cloud_phones.real_device): máy chủ đang cắm máy đó giao máy — đánh thức, giữ màn hình sáng khi cắm
# sạc, mở màn khoá → đang chạy, hạn = lúc giao + số ngày. Gia hạn: cộng ngày. Hết hạn: tạm dừng (không mở được) → quá GRACE_MIN phút: dọn máy
# (gỡ app khách cài, xoá ảnh / video / file tải về, xoá dữ liệu trình duyệt) rồi huỷ đơn → web để máy ở "🧹 Cần reset" (admin khôi phục cài
# đặt gốc nếu cần rồi bấm ✅ Sẵn sàng). cloudphone.conf: REAL=0 tắt · REAL_WIPE=0 không tự dọn · REAL_KEEP=gói1,gói2 (app giữ lại khi dọn).
GSFID_PKG_REAL = "vn.cloudblue.gsfid"
REAL_ON = _f("REAL", 1) > 0
REAL_WIPE = _f("REAL_WIPE", 1) > 0
REAL_KEEP = {GSFID_PKG_REAL} | {x.strip() for x in str(CFG.get("REAL_KEEP") or "").split(",") if x.strip()}
REAL_DIRS = ("DCIM", "Pictures", "Download", "Movies", "Music", "Documents", "Recordings", "Screenshots")
REAL_BLOCK_SCAN_S = max(15.0, _f("REAL_BLOCK_SCAN_S", 60))
REAL_BLOCK_LOG_F = os.path.join(HOME, "logs", "real-block.jsonl")
REAL_BLOCK_STATE_F = os.path.join(HOME, "logs", "real-block-state.json")
REAL_SEC_LOG_F = os.path.join(HOME, "logs", "real-sec.jsonl")
REAL_SEC_SCAN_S = max(30.0, _f("REAL_SEC_SCAN_S", 120))
REAL_GSF_GAP_S = 6 * 3600
REAL_GFIX_STAGES_S = (120, 3600, 21600)
REAL_GSFREG_POLL_S = 300
_real = {"t": 0.0, "devs": {}, "bat": {}, "said": {}, "off": 0.0, "seen": {}, "seen_t": 0.0, "box_by_sr": {}, "box_metrics": {}, "box_auto_prev": None, "box_lock": threading.Lock(), "kick": threading.Event(), "topo_busy": False, "topo_t": 0.0, "topo_boot": False, "bat_pin_warn": {}}
_real_st_cache = {"t": 0.0, "data": {}}
try:
    for _rbd in (os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "realphone")):
        if os.path.isfile(os.path.join(_rbd, "real_block.py")) and _rbd not in sys.path:
            sys.path.insert(0, _rbd)
    import real_block
except Exception:
    real_block = None


def _real_settings_data(force=False):
    """17/12r1 · Đọc settings.data (đệm 60 giây) dùng chung cho real_block và real_boxes."""
    now_t = time.time()
    if not force and now_t - _real_st_cache["t"] < 60:
        return _real_st_cache["data"]
    try:
        rows = sb("GET", "settings?id=eq.1&select=data") or []
        d = (rows[0].get("data") if rows and isinstance(rows[0], dict) else None) or {}
        if isinstance(d, dict):
            _real_st_cache["data"] = d
    except Exception:
        pass
    _real_st_cache["t"] = now_t
    return _real_st_cache["data"]


def real_block_cfg(force=False):
    """17/12r1 · C1: Cấu hình settings.data.real_block (đệm 60 giây; chưa đặt = bật cả 3 nhóm)."""
    d = _real_settings_data(force=force)
    raw = d.get("real_block") if isinstance(d, dict) else None
    _rbm = globals().get("real_block")
    if _rbm is not None:
        return _rbm.normalize_cfg(raw)
    return {"on": True, "mode": "all", "devices": [], "cats": {"shop": True, "social": True, "gamble": True}, "extra": [], "allow": [], "dns": ""}


def real_adb_off_plan(raw, dev_id="", on=True, base=()):
    """01/01r1 · #151 · Hàm thuần: settings.data.real_adb_off = {"mode": 0|1|2, "pkgs": [tên gói…], "on": [real_devices.id…], "off": [real_devices.id…]} →
    (chế độ, 'gói gói'). Chưa đặt = 1 theo danh sách sẵn có. Máy trong "off" → 0 (thắng "on"); máy trong "on" → 2 (luôn tắt, dùng thử 1 máy); on=False → 0.
    Chỉ dùng id máy, KHÔNG ghi serial vì settings đọc được công khai."""
    if not on:
        return 0, ""
    cfg = raw if isinstance(raw, dict) else {}
    did = str(dev_id or "")
    off_l = cfg.get("off")
    if did and isinstance(off_l, (list, tuple)) and any(x is not None and str(x) == did for x in off_l):
        return 0, ""
    on_l = cfg.get("on")
    if did and isinstance(on_l, (list, tuple)) and any(x is not None and str(x) == did for x in on_l):
        return 2, ""
    m = cfg.get("mode", 1)
    if isinstance(m, bool):
        mode = 1 if m else 0
    else:
        try:
            mode = max(0, min(2, int(m)))
        except (TypeError, ValueError):
            mode = 1
    if mode != 1:
        return mode, ""
    extra = cfg.get("pkgs")
    items = list(base or ()) + (list(extra) if isinstance(extra, (list, tuple)) else [])
    _rpm = globals().get("realphone")
    pk = _rpm.adb_off_pkgs(items) if (_rpm is not None and hasattr(_rpm, "adb_off_pkgs")) else ""
    return (1, pk) if pk else (0, "")


def real_adb_off_for(d):
    """#151: chế độ của máy d lúc này; None = chưa đọc được cấu hình web (giữ nguyên chế độ đang có trên máy)."""
    s = _real_settings_data()
    if not isinstance(s, dict) or not s:
        return None
    _rpm = globals().get("realphone")
    if _rpm is None or not hasattr(_rpm, "adb_off_pkgs"):
        return None
    did = str((d if isinstance(d, dict) else {}).get("id") or "")
    return real_adb_off_plan(s.get("real_adb_off"), did, REAL_ADB_OFF, REAL_ADB_OFF_PKGS)


def real_adb_sach_plan(raw, dev_id=""):
    """02/01r3 · #170/#171 · Hàm thuần: settings.data.real_adb_off.sach → 0/1 (tắt sạch sâu dấu ADB trong bộ nhớ).
    Thiếu / None / sai kiểu → 1; bool → 0/1; số → > 0; list/tuple → 1 nếu str(dev_id) có trong danh sách, không thì 0."""
    if not isinstance(raw, dict):
        return 1
    v = raw.get("sach")
    if v is None:
        return 1
    if isinstance(v, bool):
        return 1 if v else 0
    if isinstance(v, (int, float)):
        return (1 if v > 0 else 0) if v == v else 1
    if isinstance(v, (list, tuple)):
        did = "" if dev_id is None else str(dev_id)
        return 1 if (did and any(x is not None and str(x) == did for x in v)) else 0
    return 1


def real_adb_sach_for(d):
    """02/01r3 · #170/#171: chế độ tắt sạch sâu dấu ADB của máy d lúc này; None = chưa đọc được cấu hình web."""
    s = _real_settings_data()
    if not isinstance(s, dict) or not s:
        return None
    did = "" if not isinstance(d, dict) or d.get("id") is None else str(d.get("id"))
    return real_adb_sach_plan(s.get("real_adb_off"), did)


def real_adb_off_changed(d, sr):
    """#151 · #170: cấu hình web vừa đổi so với lần kiểm trước của máy này → kiểm cbguard ngay (60 giây thay vì 10 phút)."""
    try:
        old = (_rl.get("ao_done") or {}).get(sr)
        new = real_adb_off_for(d)
        if old is not None and new is not None and old != new:
            return True
        _fs = globals().get("real_adb_sach_for")
        if callable(_fs):
            old_s = (_rl.get("ao_sach_done") or {}).get(sr)
            new_s = _fs(d)
            if old_s is not None and new_s is not None and old_s != new_s:
                return True
        return False
    except Exception:
        return False


def real_ram_plan(raw, dev_id="", on=True):
    """01/01r3 · #152 · 01/01r4 · #161 · Hàm thuần: settings.data.real_ram = {"mode": 0|1, "keep": [tên gói…], "off": [real_devices.id…], "swap_gb": 0..8} →
    (chế độ, 'gói gói', gb). on=False → (0, '', 0); máy trong "off" → (0, '', 0); mode chưa đặt / sai kiểu → 1; mode 0 → (0, '', 0); mode ≥ 1 → (1, keep, gb)."""
    if not on:
        return 0, "", 0
    cfg = raw if isinstance(raw, dict) else {}
    did = str(dev_id or "")
    off_l = cfg.get("off")
    if did and isinstance(off_l, (list, tuple)) and any(x is not None and str(x) == did for x in off_l):
        return 0, "", 0
    m = cfg.get("mode", 1)
    if isinstance(m, bool):
        mode = 1 if m else 0
    elif m is None:
        mode = 1
    else:
        try:
            mode = 1 if int(m) >= 1 else 0
        except (TypeError, ValueError):
            mode = 1
    if mode == 0:
        return 0, "", 0
    _rpm = globals().get("realphone")
    keep = cfg.get("keep")
    if isinstance(keep, (list, tuple)):
        pk = _rpm.adb_off_pkgs(keep) if (_rpm is not None and hasattr(_rpm, "adb_off_pkgs")) else ""
    else:
        pk = ""
    gb = _rpm.ram_swap_gb(cfg.get("swap_gb")) if (_rpm is not None and hasattr(_rpm, "ram_swap_gb")) else 4
    return 1, pk, gb


def real_ram_for(d):
    """#152: chế độ giữ RAM trống của máy d lúc này; None = chưa đọc được cấu hình web (giữ nguyên chế độ đang có trên máy)."""
    s = _real_settings_data()
    if not isinstance(s, dict) or not s:
        return None
    _rpm = globals().get("realphone")
    if _rpm is None or not hasattr(_rpm, "adb_off_pkgs"):
        return None
    did = str((d if isinstance(d, dict) else {}).get("id") or "")
    return real_ram_plan(s.get("real_ram"), did, REAL_RAM)


def real_ram_changed(d, sr):
    """#152: cấu hình giữ RAM trống trên web vừa đổi so với lần kiểm trước của máy này → kiểm cbguard ngay (60 giây thay vì 10 phút)."""
    try:
        old = (_rl.get("ram_done") or {}).get(sr)
        new = real_ram_for(d)
        return old is not None and new is not None and old != new
    except Exception:
        return False


def real_boxes_cfg(force=False):
    """17/12r1 · C2: Danh sách cấu hình box từ settings.data.real_boxes (đệm 60 giây)."""
    d = _real_settings_data(force=force)
    raw = d.get("real_boxes") if isinstance(d, dict) else None
    return raw if isinstance(raw, list) else []
try:
    for _rld in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows"), os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "windows"), os.path.dirname(os.path.abspath(__file__))):
        if os.path.isfile(os.path.join(_rld, "reallan.py")) and _rld not in sys.path:
            sys.path.insert(0, _rld)
    import reallan
except Exception:
    reallan = None
def _real_lan_enabled(cfg=None):
    """15/12b · #186/#187: Chỉ tự bật quét Box P30 LAN trên máy chủ Máy Thật (EMU=none, không phải MAY_CHINH) trừ khi khai rõ REAL_LAN=1."""
    c = CFG if cfg is None else cfg
    _rlm = globals().get("reallan")
    if _rlm is not None and hasattr(_rlm, "lan_cfg"):
        return bool(_rlm.lan_cfg(c).get("on"))
    raw = str(c.get("REAL_LAN", "")).strip().lower()
    if raw != "":
        return raw not in ("0", "false", "off", "no")
    return emu_none(c) and not may_chinh(c)
REAL_LAN = REAL_ON and reallan is not None and _real_lan_enabled(CFG)
REAL_LAN_MAP_F = os.path.join(HOME, "logs", "real-lan-map.json")

def real_adb(serial, *args, timeout=20):
    _rlm = globals().get("reallan")
    tgt = _rlm.resolve_target(serial, globals().get("REAL_LAN_MAP_F")) if _rlm else serial
    code, out, err, _ = _run_tf(["adb", "-s", tgt, *args], timeout)
    return code, out or "", err or ""

def real_list(fresh=False):
    """adb devices -l → {số máy: {state, model}} — CHỈ điện thoại thật (USB + Box P30 LAN; bỏ máy ảo 127.0.0.1:… / emulator-… / localhost:…). Nhớ 10 giây."""
    if not fresh and time.time() - _real["seen_t"] < 10: return _real["seen"]
    _rlm = globals().get("reallan")
    if _rlm is not None and globals().get("REAL_LAN"):
        def _adb_r(a, timeout=15):
            c, o, e, _ = _run_tf(["adb", *a], timeout)
            return c, (o or "") + (e or "")
        u = _rlm.list_unified(home=globals().get("HOME"), cfg=globals().get("CFG"),
                              map_path=globals().get("REAL_LAN_MAP_F"), run_fn=_adb_r)
        res = {sr: {"state": v["state"], "model": v["model"], "via": v["via"], "target": v["target"], "ip": v["ip"]}
               for sr, v in u.items()}
        _real["seen"], _real["seen_t"] = res, time.time()
        return res
    code, out, _, _ = _run_tf(["adb", "devices", "-l"], 15)
    res = {}
    for ln in (out or "").splitlines()[1:]:
        p = ln.split()
        if len(p) < 2: continue
        sr, st = p[0], p[1]
        if sr.startswith(("127.0.0.1:", "emulator-", "localhost:", "[::1]:")) or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr): continue
        # 15/12b · #186/#187: Máy chủ không bật REAL_LAN (máy chủ CloudPhone) tuyệt đối không báo IP LAN Box P30 (192.168.x.x:5555) lên real_seen
        if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}:\d{1,5}", sr): continue
        model = next((x.split(":", 1)[1] for x in p[2:] if x.startswith("model:")), "")
        res[sr] = {"state": st, "model": model[:40]}
    _real["seen"], _real["seen_t"] = res, time.time()
    return res

def real_devs(force=False):
    """Máy thật trong kho của máy chủ này {id: dòng} — đọc lại mỗi 30 giây. Web chưa chạy SQL v70 → {} (thử lại sau 10 phút)."""
    if time.time() < _real["off"]: return {}
    if force or time.time() - _real["t"] > 30:
        try:
            rows = sb("GET", f"real_devices?node=eq.{urllib.parse.quote(NODE_ID, safe='')}&select=id,serial,status,phone_id,label,model_id,ended_at,note") or []
            _real["devs"] = {r["id"]: r for r in rows}
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): _real["devs"] = {}; _real["off"] = time.time() + 600
        except Exception: pass
        _real["t"] = time.time()
    return _real["devs"]

def real_dev(row):
    rid = row.get("real_device")
    if not rid: return None
    return real_devs().get(rid) or real_devs(force=True).get(rid)

def real_said(key, every=3600):
    if time.time() - _real["said"].get(key, 0) < every: return False
    _real["said"][key] = time.time(); return True

def _is_lan_addr(sr):
    """17/12r9 · True nếu sr là địa chỉ ADB LAN dạng ip:port (chưa nhận diện được serial — KHÔNG phải một máy)."""
    return bool(re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}:\d{1,5}", str(sr or "")))


def _box_fast_usb_list(out):
    """17/12r11 · Phân tích output `adb devices -l` → {serial: state} CHỈ lấy thiết bị USB (bỏ ip:port, emulator, localhost)."""
    res = {}
    for raw in str(out or "").splitlines():
        ln = raw.strip()
        if not ln or ln.lower().startswith("list of devices") or ln.startswith("*"):
            continue
        p = ln.split()
        if len(p) < 2:
            continue
        sr, st = p[0], p[1]
        if sr.startswith(("127.0.0.1:", "emulator-", "localhost:", "[::1]:")):
            continue
        if _is_lan_addr(sr):
            continue
        if not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr):
            continue
        res[sr] = st
    return res


def _box_arm_order(seen, rented_srs):
    """17/12r11 · Sắp lại dict seen để serial thuộc rented_srs đứng trước (giữ thứ tự tương đối trong từng nhóm)."""
    if not isinstance(seen, dict) or not seen:
        return {}
    rented = set(rented_srs or ())
    if not rented:
        return dict(seen)
    out = {}
    for sr, v in seen.items():
        if sr in rented:
            out[sr] = v
    for sr, v in seen.items():
        if sr not in rented:
            out[sr] = v
    return out


def _box_lost_all(prev, cur, total_slots):
    """17/12r11 · True nếu lượt trước đang chạy LAN (lan/mixed, lan_n ≥ 5) và lượt này mất ≥ max(5, 80% tổng khe)."""
    if not isinstance(prev, dict) or not isinstance(cur, dict):
        return False
    if prev.get("mode") not in ("lan", "mixed"):
        return False
    try:
        prev_lan = int(prev.get("lan_n") or 0)
    except (TypeError, ValueError):
        prev_lan = 0
    if prev_lan < 5:
        return False
    if cur.get("mode") == "usb":
        return False
    try:
        slots = max(1, int(total_slots or 0))
    except (TypeError, ValueError):
        slots = 1
    miss = cur.get("missing")
    miss_n = len(miss) if isinstance(miss, (list, tuple, set)) else 0
    return miss_n >= max(5, int(0.8 * slots))


def _box_arm_cap(seen):
    """17/12r9 · Số bo mở ADB LAN mỗi lượt: ≥ 3 bo USB (box ở chế độ USB) → mở hàng loạt 24, ngược lại 4."""
    usb_n = sum(
        1 for v in (seen or {}).values()
        if isinstance(v, dict) and v.get("state") == "device" and v.get("via") == "usb"
    )
    return 24 if usb_n >= 3 else 4


def _box_auto_boxes(seen, box_by_sr, tt, rented_srs, lan_known, now_t, boxes_cfg=None, label_by_sr=None):
    """27/12r1 · #86 · Hàm thuần tổng hợp trạng thái từng box (USB/LAN/mở LAN/khe sống). Không bao giờ ném lỗi."""
    try:
        seen_map = seen if isinstance(seen, dict) else {}
        by_sr = box_by_sr if isinstance(box_by_sr, dict) else {}
        tt_map = tt if isinstance(tt, dict) else {}
        labels = label_by_sr if isinstance(label_by_sr, dict) else {}
        try:
            rented = set(rented_srs or ())
        except Exception:
            rented = set()
        try:
            lan_ok = set(lan_known or ())
        except Exception:
            lan_ok = set()
        try:
            now_f = float(now_t or 0)
        except (TypeError, ValueError):
            now_f = 0.0

        order = []
        meta = {}
        if isinstance(boxes_cfg, (list, tuple)):
            for i, raw in enumerate(boxes_cfg):
                try:
                    if not isinstance(raw, dict):
                        continue
                    bid = str(raw.get("id") or "").strip() or f"box{i + 1}"
                    if bid in meta:
                        continue
                    bname = str(raw.get("name") or "").strip() or bid
                    raw_sn = raw.get("slots")
                    if raw_sn is None or raw_sn == "" or isinstance(raw_sn, bool):
                        sn = 20
                    else:
                        try:
                            sn = max(1, min(100, int(raw_sn)))
                        except (TypeError, ValueError):
                            sn = 20
                    order.append(bid)
                    meta[bid] = {"name": bname, "slots_n": sn, "from_cfg": True}
                except Exception:
                    continue

        by_box = {}
        for sr, info in by_sr.items():
            try:
                sr_s = str(sr).strip() if sr is not None else ""
                if not sr_s or not isinstance(info, dict):
                    continue
                bid = str(info.get("box") or "").strip()
                if not bid:
                    continue
                slot_i = 0
                raw_sl = info.get("slot")
                if raw_sl is not None and not isinstance(raw_sl, bool):
                    try:
                        slot_i = int(raw_sl)
                    except (TypeError, ValueError):
                        slot_i = 0
                if bid not in meta:
                    order.append(bid)
                    meta[bid] = {"name": bid, "slots_n": max(20, slot_i), "from_cfg": False}
                elif not meta[bid]["from_cfg"] and slot_i > meta[bid]["slots_n"]:
                    meta[bid]["slots_n"] = slot_i
                by_box.setdefault(bid, []).append((sr_s, info, slot_i))
            except Exception:
                continue

        out = []
        for bid in order:
            try:
                m = meta[bid]
                usb_n = 0
                lan_n = 0
                off_n = 0
                want_n = 0
                armed_n = 0
                need = []
                slots = {}
                for sr_s, info, slot_i in by_box.get(bid, ()):
                    try:
                        sv = seen_map.get(sr_s)
                        is_dev = isinstance(sv, dict) and sv.get("state") == "device"
                        if is_dev:
                            raw_via = str(sv.get("via") or "")
                            if raw_via == "usb":
                                via = "usb"
                            elif "lan" in raw_via:
                                via = "lan"
                            else:
                                via = ""
                        else:
                            via = ""
                        if not is_dev:
                            off_n += 1
                        elif via == "usb":
                            usb_n += 1
                            if not (sr_s in rented and sr_s not in lan_ok):
                                want_n += 1
                                rec = tt_map.get(sr_s)
                                try:
                                    rec_t = float(rec.get("t") or 0) if isinstance(rec, dict) else 0.0
                                except (TypeError, ValueError):
                                    rec_t = 0.0
                                done = bool(isinstance(rec, dict) and rec.get("ok") and (now_f - rec_t) < 1800)
                                if done:
                                    armed_n += 1
                                else:
                                    need.append(str(labels.get(sr_s) or "").strip() or sr_s[-6:])
                        elif via == "lan":
                            lan_n += 1
                        if slot_i >= 1:
                            slots[str(slot_i)] = {
                                "sr": sr_s,
                                "label": str(labels.get(sr_s) or ""),
                                "st": str(info.get("slot_state") or "missing"),
                                "via": via,
                            }
                    except Exception:
                        continue
                if usb_n > 0 and lan_n == 0:
                    bmode = "usb"
                elif lan_n > 0 and usb_n == 0:
                    bmode = "lan"
                elif usb_n > 0 and lan_n > 0:
                    bmode = "mixed"
                else:
                    bmode = "none"
                out.append({
                    "id": bid,
                    "name": m["name"],
                    "slots_n": m["slots_n"],
                    "usb_n": usb_n,
                    "lan_n": lan_n,
                    "off_n": off_n,
                    "want_n": want_n,
                    "armed_n": armed_n,
                    "need": need,
                    "mode": bmode,
                    "ready_to_switch": bool(bmode == "usb" and usb_n >= 3 and want_n > 0 and not need),
                    "slots": slots,
                })
            except Exception:
                continue

        # 27/12r1 · #86: nhóm « Box mới » cho bo cắm vào chưa thuộc box nào
        un = sorted(
            sr for sr, v in seen_map.items()
            if sr and isinstance(v, dict)
            and v.get("state") in ("device", "unauthorized")
            and sr not in by_sr
            and not re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}:\d{1,5}", str(sr))
        )
        if un:
            usb_n = 0
            lan_n = 0
            want_n = 0
            armed_n = 0
            need = []
            slots = {}
            for idx, sr_s in enumerate(un, 1):
                try:
                    sv = seen_map.get(sr_s)
                    raw_st = str(sv.get("state") or "") if isinstance(sv, dict) else ""
                    is_dev = raw_st == "device"
                    if is_dev:
                        raw_via = str(sv.get("via") or "")
                        if raw_via == "usb":
                            via = "usb"
                        elif "lan" in raw_via:
                            via = "lan"
                        else:
                            via = ""
                    else:
                        via = ""
                    if is_dev and via == "usb":
                        usb_n += 1
                        if not (sr_s in rented and sr_s not in lan_ok):
                            want_n += 1
                            rec = tt_map.get(sr_s)
                            try:
                                rec_t = float(rec.get("t") or 0) if isinstance(rec, dict) else 0.0
                            except (TypeError, ValueError):
                                rec_t = 0.0
                            done = bool(isinstance(rec, dict) and rec.get("ok") and (now_f - rec_t) < 1800)
                            if done:
                                armed_n += 1
                            else:
                                need.append(str(labels.get(sr_s) or "").strip() or sr_s[-6:])
                    elif is_dev and via == "lan":
                        lan_n += 1
                    if raw_st == "unauthorized":
                        slot_st = "unauthorized"
                    elif via == "lan":
                        slot_st = "ok"
                    else:
                        slot_st = "usb_only"
                    slots[str(idx)] = {
                        "sr": sr_s,
                        "label": str(labels.get(sr_s) or ""),
                        "st": slot_st,
                        "via": via,
                    }
                except Exception:
                    continue
            if usb_n > 0 and lan_n == 0:
                bmode = "usb"
            elif lan_n > 0 and usb_n == 0:
                bmode = "lan"
            elif usb_n > 0 and lan_n > 0:
                bmode = "mixed"
            else:
                bmode = "none"
            out.append({
                "id": "_new",
                "name": "Box mới",
                "auto": True,
                "slots_n": max(20, len(un)),
                "members_hint": un,
                "usb_n": usb_n,
                "lan_n": lan_n,
                "off_n": 0,
                "want_n": want_n,
                "armed_n": armed_n,
                "need": need,
                "mode": bmode,
                "ready_to_switch": bool(bmode == "usb" and usb_n >= 3 and want_n > 0 and not need),
                "slots": slots,
            })
        return out
    except Exception:
        return []


def _box_auto_state(seen, devs, box_by_sr, tt, rented_srs, lan_known, now_t, boxes_cfg=None):
    """17/12r9 · Hàm thuần tổng hợp trạng thái tự sửa box (USB/LAN/mở LAN/khe thiếu)."""
    dev_list = list(devs.values()) if isinstance(devs, dict) else list(devs or ())
    label_by_sr = {}
    for d in dev_list:
        if isinstance(d, dict) and d.get("serial"):
            label_by_sr[str(d["serial"])] = str(d.get("label") or "").strip()

    rented = set(rented_srs or ())
    lan_ok = set(lan_known or ())
    tt_map = tt if isinstance(tt, dict) else {}

    usb_n = 0
    lan_n = 0
    want_n = 0
    armed_n = 0
    need = []

    for sr, v in (seen or {}).items():
        if not sr or not isinstance(v, dict) or v.get("state") != "device":
            continue
        via = str(v.get("via") or "")
        if via == "usb":
            usb_n += 1
            if sr in rented and sr not in lan_ok:
                continue
            want_n += 1
            rec = tt_map.get(sr)
            done = bool(isinstance(rec, dict) and rec.get("ok") and (now_t - float(rec.get("t") or 0)) < 1800)
            if done:
                armed_n += 1
            else:
                need.append(label_by_sr.get(sr) or str(sr)[-6:])
        elif "lan" in via:
            lan_n += 1

    if usb_n >= 3 and usb_n >= lan_n:
        mode = "usb"
    elif usb_n == 0 and lan_n > 0:
        mode = "lan"
    elif usb_n > 0 or lan_n > 0:
        mode = "mixed"
    else:
        mode = "none"

    ready_to_switch = bool(mode == "usb" and want_n > 0 and not need)

    missing = []
    for sr, info in (box_by_sr or {}).items():
        if not isinstance(info, dict) or info.get("slot_state") != "missing":
            continue
        try:
            sl = int(info.get("slot") or 0)
        except (TypeError, ValueError):
            sl = 0
        missing.append({"slot": sl, "label": label_by_sr.get(sr) or str(sr)[-6:]})
    missing.sort(key=lambda x: (x["slot"], x["label"]))

    return {
        "usb_n": usb_n,
        "lan_n": lan_n,
        "mode": mode,
        "need": need,
        "armed_n": armed_n,
        "want_n": want_n,
        "ready_to_switch": ready_to_switch,
        "missing": missing,
        "t": now_t,
        "fast": True,
        "ver": "17/12r11",
        "bver": "27/12r1",
        "boxes": _box_auto_boxes(seen, box_by_sr, tt, rented_srs, lan_known, now_t, boxes_cfg, label_by_sr) if "_box_auto_boxes" in globals() else [],
    }


def _tcpip_arm_pick(seen, rented_srs, busy_fn, tt, now_t, cap=4, lan_known=None):
    """17/12r7 · Hàm thuần chọn danh sách serial USB cần mở sẵn ADB LAN 5555 trong lượt 30s hiện tại.
    - Chỉ lấy bo `state == "device"` và `via == "usb"` (bỏ `usb+lan` và `lan`).
    - Bo đang thuê (`rented_srs`) VẪN lấy: khi `via == "usb"` nghĩa là bo đã mất LAN, phiên LAN của khách đã chết,
      mở sẵn 5555 để khi box về LAN khách nối lại được — CHỈ khi serial đã từng chạy LAN (`lan_known`, có lan_target trong
      real-lan-map.json). Máy thuê cắm USB trực tiếp (S10…, không phải bo box) vẫn bỏ qua như 15/12a · #184 (không ngắt adbd giữa trận).
    - Bỏ qua bo bận (`busy_fn(sr)`).
    - Hãm theo `tt[sr] = {"t": ts, "ok": bool}`: thành công → 1800s mới thử lại; thất bại/chưa rõ → 60s.
    - Tối đa `cap` (mặc định 4) bo mỗi lượt.
    """
    try:
        limit = int(cap)
    except (TypeError, ValueError):
        limit = 4
    if limit <= 0:
        return []
    rented = set(rented_srs or ())
    lan_ok = set(lan_known or ())
    picks = []
    tt_map = tt if isinstance(tt, dict) else {}
    for sr, v in (seen or {}).items():
        if not sr or not isinstance(v, dict):
            continue
        if v.get("state") != "device" or v.get("via") != "usb":
            continue
        if sr in rented and sr not in lan_ok:
            continue
        if callable(busy_fn) and busy_fn(sr):
            continue
        rec = tt_map.get(sr)
        if isinstance(rec, dict):
            ts = float(rec.get("t") or 0)
            wait_s = 1800 if rec.get("ok") else 60
            if now_t - ts < wait_s:
                continue
        elif isinstance(rec, (int, float)) and rec > 0:
            if now_t - float(rec) < 60:
                continue
        picks.append(sr)
        if len(picks) >= limit:
            break
    return picks

def _usb_topo_refresh(serials):
    """17/12r13 · #235: Dò cây cổng USB Windows trong thread nền (không chặn real_tick / _box_fast_loop)."""
    _rlm = globals().get("reallan")
    if _rlm is None or not hasattr(_rlm, "collect_usb_topo"):
        return False
    srs = sorted({str(s).strip() for s in (serials or ()) if str(s or "").strip() and not _is_lan_addr(s)})
    if not srs:
        return False
    with _real["box_lock"]:
        if _real.get("topo_busy"):
            return False
        _real["topo_busy"] = True

    def _worker():
        try:
            tp_path = _rlm.default_usb_topo_path(HOME)
            old_tp = _rlm.load_usb_topo(tp_path)
            fresh_tp = _rlm.collect_usb_topo(srs)
            if fresh_tp:
                merged = _rlm.merge_usb_topo(old_tp, fresh_tp)
                _rlm.save_usb_topo(tp_path, merged)
            _real["topo_t"] = time.time()
        except Exception as e:
            print("   máy thật: lỗi dò cổng USB:", e)
        finally:
            with _real["box_lock"]:
                _real["topo_busy"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return True


def real_bat_pin(sr, out, devs):
    """26/12r1 · #71: bo Box không pin → ghim pin 100 %; trả mức pin để báo web, None = giữ số vừa đọc."""
    try:
        if REAL_BAT_FULL <= 0:
            return None
        rp = globals().get("realphone")
        plan_fn = getattr(rp, "battery_pin_plan", None) if rp is not None else None
        if not callable(plan_fn):
            return None
        if (_rl.get("busy") or {}).get(sr) or _real_ext_busy(sr):
            return None
        dev = None
        for d in (devs or {}).values():
            if isinstance(d, dict) and d.get("serial") == sr:
                dev = d
                break
        if dev and dev.get("status") == "off":
            return None
        nobat_hint = REAL_BAT_FULL >= 2
        if not nobat_hint:
            pm = (_rl.get("power_mem") or {}).get(sr)
            if isinstance(pm, dict) and pm.get("nobat"):
                nobat_hint = True
        if not nobat_hint and dev:
            inf = dev.get("info")
            if isinstance(inf, str):
                try:
                    inf = json.loads(inf)
                except Exception:
                    inf = None
            if isinstance(inf, dict):
                pw = inf.get("power")
                if isinstance(pw, dict) and pw.get("nobat"):
                    nobat_hint = True
        plan = plan_fn(out or "", nobat_hint)
        if not isinstance(plan, dict):
            return None
        cmd = str(plan.get("cmd") or "").strip()
        if not cmd:
            return plan.get("level") if plan.get("pinned") else None
        real_adb(sr, "shell", cmd, timeout=15)
        _, out2, _ = real_adb(sr, "shell", "dumpsys battery", timeout=10)
        plan2 = plan_fn(out2 or "", nobat_hint)
        if isinstance(plan2, dict) and plan2.get("pinned"):
            lvl = plan.get("level")
            lvl_s = str(lvl) if lvl is not None else "?"
            print(f"[máy thật] 🔋 {real_short(sr)}: bo không pin báo {lvl_s} % (không cắm sạc) → ghim 100 % (đầy)")
            return 100
        w = _real.setdefault("bat_pin_warn", {})
        now_t = time.time()
        if now_t - float(w.get(sr) or 0) >= 3600:
            w[sr] = now_t
            lvl2 = plan2.get("level") if isinstance(plan2, dict) else "?"
            print(f"[máy thật] ⚠ {real_short(sr)}: chưa ghim được pin 100 % (đọc lại mức {lvl2})")
        return None
    except Exception as e:
        try:
            w = _real.setdefault("bat_pin_warn", {})
            now_t = time.time()
            if now_t - float(w.get(sr) or 0) >= 3600:
                w[sr] = now_t
                print(f"[máy thật] ⚠ {real_short(sr)}: lỗi ghim pin 100 % ({str(e)[:120]})")
        except Exception:
            pass
        return None


def real_tick():
    """30 giây / lần (luồng riêng): quét Box P30 LAN (nếu bật) + báo máy thật đang cắm + cập nhật lần thấy / pin máy trong kho · máy đang thuê mất kết nối → báo admin."""
    if not REAL_ON or time.time() < _real["off"]: return
    peer_keys_sync()
    _rlm = globals().get("reallan")
    if _rlm is not None and globals().get("REAL_LAN"):
        try:
            def _adb_scan_r(a, timeout=15):
                c, o, e, _ = _run_tf(["adb", *a], timeout)
                return c, (o or "") + (e or "")
            _rlm.scan_if_due(cfg=globals().get("CFG"), home=globals().get("HOME"), run_fn=_adb_scan_r, log=print)
        except Exception as e:
            print("   máy thật: lỗi quét LAN Box P30:", e)
    elif _rlm is not None and hasattr(_rlm, "disconnect_lan_targets") and time.time() - _real.get("lan_drop_t", 0.0) >= 900:
        # 15/12b · #186/#187: Trên máy chủ CloudPhone (tắt REAL_LAN), tự ngắt mọi kết nối ADB LAN IP:port thừa còn sót (KHÔNG đụng 127.0.0.1/emulator/USB)
        _real["lan_drop_t"] = time.time()
        try:
            def _adb_drop_r(a, timeout=12):
                c, o, e, _ = _run_tf(["adb", *a], timeout)
                return c, (o or "") + (e or "")
            dropped = _rlm.disconnect_lan_targets(home=globals().get("HOME"), run_fn=_adb_drop_r)
            if dropped:
                print(f"   máy thật: đã ngắt {len(dropped)} kết nối Box P30 LAN thừa trên máy chủ CloudPhone (không tranh chấp cổng 5555)")
        except Exception:
            pass
    seen = real_list(fresh=True)
    devs = real_devs()
    if not seen and not devs: return
    iso = now().isoformat()
    for sr, v in seen.items():
        if v["state"] != "device" or _rl["busy"].get(sr) == "root": continue
        b = _real["bat"].get(sr)
        if not b or time.time() - b[1] > 300:
            _, out, _ = real_adb(sr, "shell", "dumpsys battery", timeout=10)
            m = re.search(r"level:\s*(\d+)", out)
            bat_v = int(m.group(1)) if m else None
            pinned_v = real_bat_pin(sr, out, devs)
            if pinned_v is not None:
                bat_v = pinned_v
            _real["bat"][sr] = (bat_v, time.time())
    bat = lambda sr: (_real["bat"].get(sr) or (None, 0))[0]
    if _rlm is not None and hasattr(_rlm, "resolve_box_slots"):
        try:
            seen_b = {sr: dict(v, battery=bat(sr)) for sr, v in seen.items() if not _is_lan_addr(sr)}
            devs_b = {k: d for k, d in devs.items() if not _is_lan_addr((d or {}).get("serial"))}
            topo_srs = sorted(set(seen_b.keys()) | {str((d or {}).get("serial") or "").strip() for d in devs_b.values() if isinstance(d, dict) and d.get("serial")})
            if topo_srs and (not _real.get("topo_boot") or time.time() - float(_real.get("topo_t") or 0.0) >= 600):
                _real["topo_boot"] = True
                _usb_topo_refresh(topo_srs)
            usb_topo = None
            if hasattr(_rlm, "load_usb_topo") and hasattr(_rlm, "default_usb_topo_path"):
                try:
                    usb_topo = _rlm.load_usb_topo(_rlm.default_usb_topo_path(HOME))
                except Exception:
                    usb_topo = None
            usb_calib = None
            if hasattr(_rlm, "load_usb_calib") and hasattr(_rlm, "default_usb_calib_path"):
                try:
                    usb_calib = _rlm.load_usb_calib(_rlm.default_usb_calib_path(HOME))
                except Exception:
                    usb_calib = None
            bres = _rlm.resolve_box_slots(boxes_cfg=real_boxes_cfg(), seen_devs=seen_b, db_devs=devs_b, node_id=NODE_ID, usb_topo=usb_topo, usb_calib=usb_calib)
            _real["box_by_sr"] = bres.get("by_serial") or {}
            _real["box_metrics"] = bres.get("metrics") or {}
        except Exception as e:
            print("   máy thật: lỗi tính khe box:", e)
    if seen:
        rows = [{"node": NODE_ID, "serial": sr, "model": v["model"] or None, "battery": bat(sr), "state": v["state"], "last_seen": iso}
                for sr, v in seen.items() if not _is_lan_addr(sr)]
        if rows:
            try: sb("POST", "real_seen?on_conflict=node,serial", rows, {"Prefer": "resolution=merge-duplicates,return=minimal"})
            except urllib.error.HTTPError as e:
                if e.code in (400, 404): _real["off"] = time.time() + 600; return       # web chưa chạy SQL v70
            except Exception as e: print("   máy thật: lỗi báo máy đang cắm:", e)
    for d in devs.values():
        sr = d.get("serial")
        if sr and (_rl["busy"].get(sr) == "root" or _real_ext_busy(sr)): continue       # 05/12: đang tự root / khởi động lại (cpapi) — không coi là mất kết nối
        if sr and seen.get(sr, {}).get("state") == "device":
            try: sb("PATCH", f"real_devices?id=eq.{d['id']}", {"last_seen": iso, "battery": bat(sr)}, {"Prefer": "return=minimal"})
            except Exception: pass
        elif d.get("status") == "rented" and real_said("off:" + str(d["id"])):
            st = seen.get(sr, {}).get("state") if sr else None
            notify(f"📵 <b>{NODE_ID}</b>: máy thật <b>{d.get('label') or sr}</b> đang có khách thuê mà mất kết nối"
                   + (f" (adb báo: {st} — bấm 'Cho phép' gỡ lỗi USB trên điện thoại)" if st else " (kiểm tra cáp USB / nguồn)") + ".")
    if REAL_AUTO:
        try: real_auto_tick(seen, devs)
        except Exception as e: print("   máy thật: lỗi tự động:", e)
    # 17/12r4 · #214: Quản lý luồng canh app cấm tức thì `real_block_guard` cho từng máy thật đang device mà real_block áp dụng
    try: _real_block_guard_sync(seen, devs)
    except Exception as e: print("   máy thật: lỗi đồng bộ real_block_guard:", e)
    # 17/12r7 + 17/12r11: Tự động mở sẵn ADB LAN cổng 5555 qua USB (tách thành _box_arm_now)
    _box_arm_now(seen, devs)
    # 17/12r9 + 17/12r11: Ghi trạng thái tự sửa box (logs/real-box-auto.json) + báo Telegram (tách thành _box_auto_report)
    _box_auto_report(seen, devs)


def _box_arm_now(seen, devs):
    """17/12r11 (tách từ real_tick 17/12r7) · Tự động mở sẵn ADB LAN cổng 5555 qua USB (ưu tiên máy đang thuê). Trả về list serial đã giao việc."""
    armed = []
    _rlm = globals().get("reallan")
    if _rlm is None or not globals().get("REAL_LAN") or not hasattr(_rlm, "enable_phone_lan_adb"):
        return armed
    with _real["box_lock"]:
        try:
            _lc = _rlm.lan_cfg(globals().get("CFG")) if hasattr(_rlm, "lan_cfg") else {"auto_tcpip": True, "ports": [5555]}
            if _lc.get("auto_tcpip", True):
                _lp = int((_lc.get("ports") or [5555])[0])
                _tt = _rl.setdefault("tcpip_t", {})
                _rented_srs = {str(x.get("serial") or "") for x in (devs or {}).values() if x.get("status") == "rented" or x.get("phone_id")}
                now_t = time.time()
                try:
                    _lan_known = {s for s, r in ((_rlm.load_map(_rlm.default_map_path(globals().get("HOME"))) or {}).get("by_serial") or {}).items()
                                  if isinstance(r, dict) and r.get("lan_target")}
                except Exception:
                    _lan_known = set()
                _ordered = _box_arm_order(seen, _rented_srs)
                _picks = _tcpip_arm_pick(
                    _ordered,
                    _rented_srs,
                    lambda s: bool(_rl["busy"].get(s) or _real_ext_busy(s)),
                    _tt,
                    now_t,
                    cap=_box_arm_cap(seen),
                    lan_known=_lan_known,
                )
                for sr in _picks:
                    v = (seen or {}).get(sr) or {}
                    def _arm(sr=sr, tgt=v.get("target") or sr, p=_lp, m=_rlm, tt=_tt):
                        def _adb_t(a, timeout=12):
                            c, o, e, _ = _run_tf(["adb", *a], timeout)
                            return c, (o or "") + (e or "")
                        ok = False
                        try:
                            res = m.enable_phone_lan_adb(tgt, port=p, home=globals().get("HOME"), run_fn=_adb_t)
                            ok = bool(res.get("ok")) if isinstance(res, dict) else bool(res)
                        except Exception:
                            ok = False
                        tt[sr] = {"t": time.time(), "ok": ok}
                    prev_rec = _tt.get(sr)
                    _tt[sr] = {"t": now_t, "ok": False}
                    if real_job(sr, "tcpip", _arm):
                        armed.append(sr)
                        if sr in _rented_srs:
                            print(f"[máy thật] 🔌 {sr}: box đang ở chế độ USB-PC → mở sẵn ADB LAN 5555 cho máy đang thuê để khi box về LAN khách nối lại được")
                    else:
                        if prev_rec is None:
                            _tt.pop(sr, None)
                        else:
                            _tt[sr] = prev_rec
        except Exception:
            pass
    return armed


def _box_auto_report(seen, devs):
    """17/12r11 (tách từ real_tick 17/12r9) · Ghi logs/real-box-auto.json + báo Telegram chuyển trạng thái (chỉ khi REAL_LAN bật)."""
    if not globals().get("REAL_LAN"):
        return
    _rlm = globals().get("reallan")
    with _real["box_lock"]:
        try:
            _ba_now = time.time()
            _ba_rented = {str(x.get("serial") or "") for x in (devs or {}).values() if x.get("status") == "rented" or x.get("phone_id")}
            _ba_lan_known = set()
            if _rlm is not None and hasattr(_rlm, "load_map") and hasattr(_rlm, "default_map_path"):
                try:
                    _ba_lan_known = {
                        s for s, r in ((_rlm.load_map(_rlm.default_map_path(globals().get("HOME"))) or {}).get("by_serial") or {}).items()
                        if isinstance(r, dict) and r.get("lan_target")
                    }
                except Exception:
                    _ba_lan_known = set()
            _cfg_here = []
            try:
                _cfg_here = [b for b in real_boxes_cfg() if isinstance(b, dict) and (not b.get("node") or str(b.get("node")) == str(NODE_ID))]
            except Exception:
                _cfg_here = []
            _box_by_sr = _real.get("box_by_sr") or {}
            _ba_st = _box_auto_state(
                seen,
                devs,
                _box_by_sr,
                _rl.get("tcpip_t") or {},
                _ba_rented,
                _ba_lan_known,
                _ba_now,
                boxes_cfg=_cfg_here,
            )
            _ba_path = os.path.join(HOME, "logs", "real-box-auto.json")
            os.makedirs(os.path.dirname(_ba_path), exist_ok=True)
            _ba_tmp = _ba_path + ".tmp"
            with open(_ba_tmp, "w", encoding="utf-8") as _ba_fh:
                json.dump(_ba_st, _ba_fh, ensure_ascii=False)
            os.replace(_ba_tmp, _ba_path)

            _prev = _real.get("box_auto_prev") or {}
            # "đang chạy LAN": toàn LAN, hoặc lẫn < 3 máy USB (máy cắm USB thẳng, không phải box ở chế độ USB)
            _on_lan = _ba_st["mode"] == "lan" or (_ba_st["mode"] == "mixed" and _ba_st["usb_n"] < 3)
            # Mode "none" cũng tính như đang LAN cho phần báo khe thiếu (17/12r11)
            _miss_watch = _on_lan or _ba_st["mode"] == "none"
            # _told: đã có sự cố được báo (box về USB / khe mất LAN) → chỉ khi đó mới báo ✅ "về LAN đủ" (tránh spam khi 1 bo chập chờn 1 lượt)
            _told = bool(_prev.get("told")) or _ba_st["mode"] == "usb"
            if _ba_st["mode"] == "usb" and _prev.get("mode") != "usb" and real_said("boxusb", every=600):
                notify(
                    f"🔌 <b>{NODE_ID}</b>: Box đã sang chế độ USB ({_ba_st['usb_n']} máy) — "
                    f"đang mở LAN cho từng máy (khoảng 10–20 giây). ĐỪNG bấm gì cho tới khi có tin ✅."
                )
            if _ba_st["ready_to_switch"] and not _prev.get("ready_to_switch") and real_said("boxready", every=300):
                notify(
                    f"✅ <b>{NODE_ID}</b>: đã mở LAN xong {_ba_st['armed_n']}/{_ba_st['want_n']} máy — "
                    f"giờ bấm ĐÚP thật nhanh nút nguồn trên box (2 lần liền) để box về LAN. "
                    f"KHÔNG bấm 1 lần, KHÔNG giữ lâu."
                )
            _bprev_old = _prev.get("bprev") if isinstance(_prev.get("bprev"), dict) else {}
            _bprev_new = {}
            for _bx in (_ba_st.get("boxes") or ()):
                if not isinstance(_bx, dict) or not _bx.get("id"):
                    continue
                _bid = str(_bx["id"])
                _bm = _bx.get("mode") or "none"
                _br = bool(_bx.get("ready_to_switch"))
                _bprev_new[_bid] = {"mode": _bm, "ready": _br}
                if _ba_st["mode"] != "usb":
                    _bp = _bprev_old.get(_bid) if isinstance(_bprev_old.get(_bid), dict) else {}
                    if _bm == "usb" and _bp.get("mode") != "usb" and int(_bx.get("usb_n") or 0) >= 3 and real_said("boxusb:" + _bid, every=600):
                        notify(
                            f"🔌 <b>{NODE_ID}</b> · <b>{_bx['name']}</b>: thấy {_bx['usb_n']} bo cắm qua USB (chưa có mạng) — "
                            f"đang mở LAN cho từng bo (10–20 giây). Chưa cần bấm gì, chờ tin ✅."
                        )
                    if _br and not _bp.get("ready") and real_said("boxready:" + _bid, every=300):
                        notify(
                            f"✅ <b>{NODE_ID}</b> · <b>{_bx['name']}</b>: đã mở LAN xong {_bx['armed_n']}/{_bx['want_n']} bo — "
                            f"cắm dây LAN vào {_bx['name']} rồi bấm ĐÚP thật nhanh nút nguồn của {_bx['name']} (2 lần liền, không giữ) để box về LAN. "
                            f"Bo chưa có mạng đang tạm ngừng bán, có mạng là tự mở bán lại."
                        )
            if _on_lan and not _ba_st["missing"] and _told:
                notify(f"✅ <b>{NODE_ID}</b>: Box chạy LAN đủ máy ({_ba_st['lan_n']} máy).")
                _told = False

            if (_box_lost_all(_prev, _ba_st, max(1, len(_box_by_sr)))
                    and time.time() - float(_real.get("usb_seen_t") or 0.0) > 20       # review: vừa thấy box sang USB = bấm OTG có chủ đích, không phải mất box
                    and real_said("boxlost", every=1800)):
                _told = True
                _k = len(_ba_st["missing"])
                notify(
                    f"⚠️ <b>{NODE_ID}</b>: mất cùng lúc {_k} máy — box vừa mất điện / khởi động lại "
                    f"(bấm 1 lần hoặc giữ lâu nút nguồn?) hoặc cáp USB box bị rút khỏi máy chủ. "
                    f"Cách cứu: cáp USB box cắm vào máy chủ → bấm ĐÚP thật nhanh nút nguồn trên box (2 lần liền, không giữ) "
                    f"→ chờ tin ✅ → bấm ĐÚP nhanh lần nữa."
                )

            _miss_since = 0.0
            if _miss_watch and _ba_st["missing"]:
                _miss_since = float(_prev.get("miss_since") or _ba_now)
                if _ba_now - _miss_since >= 180:
                    _slots = [str(x["slot"]) for x in _ba_st["missing"]]
                    if real_said("boxmiss:" + ",".join(_slots), every=7200):
                        _told = True
                        notify(
                            f"⚠️ <b>{NODE_ID}</b>: khe {', '.join(_slots)} không thấy trên LAN "
                            f"(thường do box mất điện / khởi động lại). Cách sửa: bấm ĐÚP thật nhanh nút nguồn trên box "
                            f"(2 lần liền, KHÔNG bấm 1 lần / giữ lâu; cáp USB của box phải đang cắm vào máy chủ) → chờ tin ✅ → bấm ĐÚP nhanh lần nữa."
                        )
            _real["box_auto_prev"] = {
                "mode": _ba_st["mode"],
                "usb_n": _ba_st["usb_n"],
                "lan_n": _ba_st["lan_n"],
                "ready_to_switch": _ba_st["ready_to_switch"],
                "missing": _ba_st["missing"],
                "miss_since": _miss_since,
                "told": _told,
                "bprev": _bprev_new,
            }
        except Exception:
            pass

def real_mute_boot():
    """05/12d: lượt im máy thật đầu tiên ngay khi cloudphoned khởi động cho mọi máy trong kho đang cắm (trừ máy đang có việc)."""
    if not (REAL_ON and REAL_MUTE and realphone is not None):
        return
    try:
        seen = real_list(fresh=True)
        devs = real_devs()
        for d in devs.values():
            sr = d.get("serial")
            if not sr or seen.get(sr, {}).get("state") != "device":
                continue
            if _rl["busy"].get(sr) or _rl.get("rooting") == sr or _real_ext_busy(sr):
                continue
            if time.time() - _rl["mute_t"].get(sr, 0) >= REAL_MUTE_EVERY:
                _rl["mute_t"][sr] = time.time()
                real_job(sr, "mute", lambda sr=sr: real_devobj(sr).mute())
    except Exception as e:
        print("   máy thật: lỗi im máy lúc khởi động:", e)

def _real_loop():
    if not _ng["park"]:
        real_mute_boot()                                # 05/12d: lượt im đầu ngay khi khởi động cho mọi máy
    while True:
        if _ng["park"]: time.sleep(30); continue        # 30/11e
        try: real_launcher_sync()                       # 10/12j: CloudBlue Home mới nhất cho máy thật mới (≤ 20 phút / lần, luồng nền)
        except Exception as e: print("   máy thật: lỗi tải CloudBlue Home:", e)
        try: real_gsfid_sync()                          # #245/#247: app trợ giúp đọc GSF mới nhất (≤ 20 phút / lần, luồng nền)
        except Exception as e: print("   máy thật: lỗi tải CloudBlue GSF Helper:", e)
        try: real_tick()
        except Exception as e: print("lỗi máy thật:", e)
        if time.time() - float(_rl.get("vpn_watch_t") or 0) >= 60:
            _rl["vpn_watch_t"] = time.time()
            try: real_vpn_watch_tick()
            except Exception as e: print("   máy thật: lỗi vòng canh VPN/proxy:", e)
        _real["kick"].wait(30)
        _real["kick"].clear()


def _box_fast_loop():
    """17/12r11 · Luồng nhanh 2s (chỉ khi REAL_LAN bật): phát hiện Box P30 sang USB → mở ADB LAN 5555 & báo ✅ tức thì;
    khi USB tụt từ ≥ 3 xuống 0 (vừa bấm về LAN) → kích _real['kick'] để _real_loop chạy ngay."""
    was_usb = False
    last_rep_t = 0.0
    last_err_t = 0.0
    sess = set()       # review 17/12r11: serial đã "mở lại từ đầu" trong lượt USB này
    zero_n = 0
    topo_last_n = 0
    topo_stable = 0
    topo_done_n = 0
    while True:
        try:
            if _ng["park"] or not REAL_ON or time.time() < _real["off"]:
                time.sleep(5)
                continue
            _, out, _, _ = _run_tf(["adb", "devices", "-l"], 6)
            usb = _box_fast_usb_list(out)
            box_by_sr = _real.get("box_by_sr") or {}
            devs = real_devs()
            dev_srs = {str(d.get("serial") or "") for d in (devs or {}).values() if isinstance(d, dict) and d.get("serial")}
            # review: CHỈ bo trong box (máy cắm USB thẳng không làm box "sang USB"); chưa tính khe lần nào thì tạm dùng kho máy thật
            usb_dev = [sr for sr, st in usb.items() if st == "device" and ((sr in box_by_sr) if box_by_sr else (sr in dev_srs))]
            usb_n = len(usb_dev)
            if usb_n:
                _real["usb_seen_t"] = time.time()
                zero_n = 0
            if usb_n >= 3:
                was_usb = True
                zero_n = 0
                if usb_n == topo_last_n:
                    topo_stable += 1
                else:
                    topo_last_n = usb_n
                    topo_stable = 1
                if topo_stable >= 2 and usb_n > topo_done_n:
                    if _usb_topo_refresh(set(usb_dev) | dev_srs):     # review r13: đang dò dở (busy) → thử lại lượt sau, không đánh dấu đã dò
                        topo_done_n = usb_n
                # review: bo khởi động lại sau lần mở trước (5555 đã đóng) vẫn còn bản ghi ok < 30 phút → xoá để mở lại;
                # enable_phone_lan_adb tự bỏ qua bo còn mở sẵn 5555 (không ngắt adbd)
                with _real["box_lock"]:
                    _tt = _rl.setdefault("tcpip_t", {})
                    for sr in usb_dev:
                        if sr not in sess:
                            sess.add(sr)
                            if not _rl["busy"].get(sr):
                                _tt.pop(sr, None)
                seen_fast = {
                    sr: {"state": "device", "via": "usb", "target": sr, "model": "", "ip": ""}
                    for sr in usb_dev
                }
                _box_arm_now(seen_fast, devs)
                now_t = time.time()
                if now_t - last_rep_t >= 3.0:
                    merged = dict(_real.get("seen") or {})
                    merged.update(seen_fast)
                    _box_auto_report(merged, devs)
                    last_rep_t = now_t
            elif usb_n == 0:
                zero_n += 1
                if was_usb and zero_n >= 2:          # 2 lượt liền (≈4 s) mới tính là đã về LAN — adbd khởi động lại sau tcpip làm bo biến mất 1–2 s
                    was_usb = False
                    sess.clear()
                    topo_last_n = 0
                    topo_stable = 0
                    topo_done_n = 0
                    _real["kick"].set()
        except Exception as e:
            now_e = time.time()
            if now_e - last_err_t >= 60.0:
                print("   máy thật: lỗi _box_fast_loop:", e)
                last_err_t = now_e
        time.sleep(2)

def real_prepare(sr):
    """Trước khi giao: đánh thức · cắm sạc USB thì màn hình luôn sáng · mở màn khoá (máy không đặt mật khẩu) · tắt màn sau 30 phút không dùng."""
    if REAL_AUTO:                                                 # 05/12: máy đang NGỦ ĐÔNG (Doze + có thể tắt Wi-Fi) → đánh thức đủ bước
        try: real_devobj(sr).wake(stay=True)
        except Exception as e: print("   máy thật: lỗi đánh thức:", e)
        _rl["slept"].discard(sr)
    for cmd in (("shell", "svc power stayon usb"), ("shell", "svc power stayon true"), ("shell", "input keyevent 224"), ("shell", "wm dismiss-keyguard"),
                ("shell", "settings put system screen_off_timeout 1800000"),
                ("shell", "settings put system accelerometer_rotation 0"),
                ("shell", "settings put system user_rotation 0"),
                ("shell", "wm user-rotation lock 0 >/dev/null 2>&1"),
                ("shell", "settings put global adb_allowed_connection_time 0")):       # 03/12l: Android 11+ không tự thu hồi quyền gỡ lỗi USB sau 7 ngày (máy đang thuê rớt adb) · 14/12d: stayon true cho nguồn Box P30 OTG/LAN · 14/12m #170: mặc định khoá màn dọc
        real_adb(sr, *cmd, timeout=12)
    if REAL_MUTE and realphone is not None:                       # 05/12c · H1: giao máy → tắt hết loa + rung của máy thật
        try:
            real_devobj(sr).mute(full=True)                       # giao máy: chặn rung lại MỌI gói (khách trước có thể đã gỡ / cài lại)
            _rl["mute_t"][sr] = time.time()
        except Exception as e: print("   máy thật: lỗi khoá âm thanh lúc giao máy:", e)
    if realphone is not None:                                     # 15/12a · #184: chống văng game khi giao máy (tắt Phantom Process Killer, Cached Apps Freezer, Doze, GOS)
        try:
            dv_st = real_devobj(sr)
            if hasattr(dv_st, "optimize_game_stability"):
                dv_st.optimize_game_stability()
                _rbase_set(sr, stab_ver=getattr(realphone, "REAL_GAME_STAB_VER", "15.12a"))
            # 17/12r1 · C3: bảo đảm Files by Google + SAI (.apk/.xapk/.apks) sẵn sàng đầu mỗi lượt thuê
            if hasattr(dv_st, "ensure_apk_installer"):
                try:
                    dv_st.ensure_apk_installer(files_apk=real_files_apk(), sai_apk=real_sai_apk())
                except TypeError:
                    dv_st.ensure_apk_installer(files_apk=real_files_apk())
            if hasattr(dv_st, "ensure_gsfid"):
                _g_apk = real_gsfid_apk()
                if _g_apk:
                    dv_st.ensure_gsfid(gsfid_apk=_g_apk)
        except Exception as e: print("   máy thật: lỗi tối ưu chống văng game lúc giao máy:", e)
    _rbm = globals().get("real_block")
    if _rbm is not None:                                          # 17/12r1 · C1: đặt Private DNS (tuỳ chọn) khi giao máy thuê (chỉ khi áp cho máy này)
        _rl.setdefault("blk_t", {})[sr] = time.time()
        try:
            rbc = real_block_cfg()
            if _rbm.applies_to_device(rbc, sr) and rbc.get("dns"):
                _rbm.apply_private_dns(lambda c, t=15: real_adb(sr, "shell", c, timeout=t)[:2], rbc["dns"])
                _rl.setdefault("dns_set", {})[sr] = rbc["dns"]
        except Exception as e:
            print("   máy thật: lỗi đặt Private DNS lúc giao máy:", e)

def real_wipe(sr):
    """Dọn máy sau khi khách trả: gỡ mọi app khách cài (pm list packages -3, trừ REAL_KEEP & NEVER_TOUCH) · xoá ảnh / video / file tải về · xoá dữ liệu
       trình duyệt · thu hồi quyền root của mọi app (Magisk: xoá policies uid >= 10000 + root_access=2). Trả số app đã gỡ."""
    _, out, _ = real_adb(sr, "shell", "pm list packages -3", timeout=30)
    gone = 0
    for ln in out.splitlines():
        pk = ln.split(":", 1)[1].strip() if ln.startswith("package:") else ""
        _rp = globals().get("realphone")
        if not pk or pk in REAL_KEEP or pk == GSFID_PKG_REAL or (_rp is not None and _rp.is_never_touch(pk)): continue
        _, o, _ = real_adb(sr, "uninstall", pk, timeout=90)
        if "Success" in o: gone += 1
    real_adb(sr, "shell", "rm -rf " + " ".join(f"/sdcard/{d}/*" for d in REAL_DIRS), timeout=120)
    for pk in ("com.android.chrome", "com.sec.android.app.sbrowser"):
        real_adb(sr, "shell", f"pm clear {pk}", timeout=30)
    _rbm = globals().get("real_block")
    if _rbm is not None:                                          # 17/12r1 · C1: mở chặn các gói trong sổ + trả Private DNS về mặc định khi khách trả máy
        try:
            _rbm.unblock_serial(lambda c, t=20: real_adb(sr, "shell", c, timeout=t)[:2], sr, state_path=REAL_BLOCK_STATE_F, clear_dns=True)
            _rl.setdefault("dns_set", {}).pop(sr, None)
        except Exception:
            pass
    try:
        import realtools as _rt
        _rt.real_px_store_set(REAL_PROXY_F, sr, None)
        _rt.real_vpn_set(REAL_VPN_F, sr, None)
        _rt.real_rootall_set(REAL_ROOTALL_F, sr, False)
    except Exception:
        pass
    try:
        _vpn = _get_cbvpnctl()
        if _vpn is not None:
            _vpn.bo(HOME, sr)
    except Exception:
        pass
    _, o_id, _ = real_adb(sr, "shell", "su -c id", timeout=15)
    if "uid=0" in o_id:                                       # 05/12 · E + F: hết lượt thuê thu hồi root app + bỏ tự đồng ý cả khi REAL_AUTO=0
        try:
            import realtools as _rt
            cmds = _rt.build_rootcfg_cmds(False, []) + [_rt.build_magisk_autoresp_cmd(False)]
        except Exception:
            cmds = [
                'su -c "magisk --sqlite \\"DELETE FROM policies WHERE uid >= 10000\\""',
                'su -c "magisk --sqlite \\"REPLACE INTO settings (key,value) VALUES(\'root_access\',2)\\""',
                'su -c "magisk --sqlite \\"REPLACE INTO settings (key,value) VALUES(\'su_auto_response\',1)\\""',
            ]
        for c in cmds:
            real_adb(sr, "shell", c, timeout=20)
    return gone

def real_create(row):
    """Giao máy thật cho đơn thuê (đơn đã ghi đúng máy chủ này)."""
    d = real_dev(row); pid = row["id"]
    if not d: return                                         # máy không thuộc máy chủ này / chưa đọc được kho → lượt sau
    sr = d.get("serial") or ""
    st = real_list().get(sr, {}).get("state") if sr else None
    if st != "device":
        if age_s(row) > 600:
            refund(row, "Máy thật đang mất kết nối — đã hoàn tiền, thuê lại sau ít phút hoặc chọn mẫu khác")
            notify(f"📵 <b>{NODE_ID}</b>: đơn thuê máy thật <b>{d.get('label') or sr}</b> đã hoàn tiền — máy mất kết nối quá 10 phút"
                   + (f" (adb báo: {st})" if st else "") + ".")
        elif real_said("wait:" + pid, 300):
            print(f"[máy thật] đơn {pid[:8]}: {d.get('label') or sr} chưa kết nối" + (f" ({st})" if st else "") + " — chờ tối đa 10 phút")
        return
    real_prepare(sr)
    th = int(row.get("trial_hours") or 0)
    if th > 0:
        exp_dt = now() + datetime.timedelta(hours=th)
        dur_lbl = f"{th} giờ"
    else:
        days = max(1, int(row.get("days") or 1))
        exp_dt = now() + datetime.timedelta(days=days)
        dur_lbl = f"{days} ngày"
    live = {"status": "active", "container": "real_" + str(d["id"])[:8], "node": NODE_ID,
            "stream_url": BASE, "expires_at": exp_dt.isoformat(), "error": None}
    got = sb("PATCH", f"cloud_phones?id=eq.{pid}&status=eq.pending", {**live, "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()},
             {"Prefer": "return=representation"})
    if got:
        print(f"[máy thật] ✓ giao {d.get('label') or sr} cho đơn {pid[:8]} ({dur_lbl})")
        notify(f"📱 Máy thật <b>{d.get('label') or sr}</b> đã giao cho khách ({dur_lbl}) — {NODE_ID}.")

def real_renew(row):
    d = int(row.get("pending_renew_days") or 0)
    if d <= 0: return
    base = max([x for x in (parse_dt(row["expires_at"]) if row.get("expires_at") else None, now()) if x])
    new = base + datetime.timedelta(days=d)
    print(f"[máy thật] gia hạn đơn {row['id'][:8]} +{d}n → {new:%d/%m %H:%M}")
    upd = {"pending_renew_days": 0, "expires_at": new.isoformat(), "status": "active", "error": None}
    if not row.get("stream_url"):
        upd["stream_url"] = BASE
    if row.get("trial_end"):
        upd["trial_end"] = new.isoformat()
    patch(row["id"], upd)

def real_finish(row, why):
    """14/12l · #169: Khách trả máy (hết hạn / thu hồi): tự làm sạch và tự chuyển về ✅ Sẵn sàng A→Z."""
    d = real_dev(row); lb = (d or {}).get("label") or row.get("name") or "?"
    if REAL_AUTO and d and d.get("serial") and REAL_WIPE:
        # 05/12: huỷ đơn trước (trigger _real_release → máy về 'maint'), rồi xoá sạch mềm + tự kiểm + tự về ✅ Sẵn sàng ở luồng riêng.
        _rbase_set(d["serial"], wipe_pending=True, wipe_dev=d["id"])
        patch(row["id"], {"status": "cancelled", "error": why})
        d_clean = dict(d, phone_id=None)
        print(f"[máy thật] trả {lb} (đơn {row['id'][:8]}) → dọn sạch & tự về ✅ Sẵn sàng")
        real_job(d["serial"], "wipe", lambda d_clean=d_clean: real_do_wipe(d_clean))
        return
    gone = None
    if d and d.get("serial") and REAL_WIPE:
        if real_list().get(d["serial"], {}).get("state") == "device":
            try: gone = real_wipe(d["serial"])
            except Exception as e: print("   lỗi dọn máy thật:", e)
    patch(row["id"], {"status": "cancelled", "error": why})
    if d and gone is not None:
        _rs = globals().get("_real_set")
        if _rs is not None: _rs(d["id"], {"status": "ready", "note": None}, "&phone_id=is.null")
        else: sb("PATCH", f"real_devices?id=eq.{d['id']}&phone_id=is.null", {"status": "ready", "note": None, "updated_at": now().isoformat()}, {"Prefer": "return=minimal"})
        print(f"[máy thật] ✅ trả {lb} (đơn {row['id'][:8]}) · gỡ {gone} app → tự về Sẵn sàng")
        notify(f"✅ Máy thật <b>{lb}</b> ({NODE_ID}) đã tự dọn sạch (đã gỡ {gone} app + xoá ảnh/file) → tự về Sẵn sàng.")
        return
    print(f"[máy thật] trả {lb} (đơn {row['id'][:8]})" + (f" · đã gỡ {gone} app khách cài" if gone is not None else ""))
    notify(f"🧹 Máy thật <b>{lb}</b> khách đã trả — CHƯA dọn được (máy mất kết nối). Khi cắm lại máy chủ sẽ tự dọn & về ✅ Sẵn sàng.")

def real_expiry(row):
    if int(row.get("pending_renew_days") or 0) > 0 or not row.get("expires_at"): return
    exp = parse_dt(row["expires_at"]); t = now(); m = maint_state()
    if m["on"]: return
    start = max(exp, m["off_at"]) if m["off_at"] else exp
    is_trial = bool(row.get("real_test") or int(row.get("trial_hours") or 0) > 0)
    if (is_trial and t > exp) or t > start + datetime.timedelta(minutes=GRACE_MIN):
        real_finish(row, f"Hết hạn{' (gói thử)' if is_trial else f' quá {GRACE_MIN} phút'} không gia hạn — máy thật đã tự làm sạch và trả lại kho.")
    elif t > exp and row["status"] == "active":
        print(f"[máy thật] đơn {row['id'][:8]} hết hạn → tạm dừng, chờ gia hạn {GRACE_MIN} phút")
        patch(row["id"], {"status": "expired"})

# ---------- 05/12 · 📱 VÒNG ĐỜI MÁY THẬT TỰ ĐỘNG (windows/realphone.py) ----------
# Cắm máy (đã bật Gỡ lỗi USB + 'Cho phép') → tự thêm vào kho ở trạng thái 🆕 Mới (CHƯA bán — admin bấm ✅ Sẵn sàng) nếu nhận ra mẫu máy ·
# tự chuẩn bị (chỉ còn Chrome + CH Play, màn chính CloudBlue, chặn cập nhật OTA) · rảnh thì NGỦ ĐÔNG · có khách thì đánh thức ·
# khách trả → xoá sạch mềm bằng root (app / tài khoản / file / Wi-Fi lạ; KHÔNG khôi phục cài đặt gốc) → khởi động lại → tự kiểm →
# đạt thì tự về ✅ Sẵn sàng, chưa đạt thì để 🧹 kèm lý do (cột note). cloudphone.conf: REAL_AUTO=0 tắt · REAL_AUTO_ADD=0 không tự thêm kho.
try:
    for _d in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows"), os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "windows"), os.path.dirname(os.path.abspath(__file__))):
        if os.path.isfile(os.path.join(_d, "realphone.py")) and _d not in sys.path: sys.path.insert(0, _d)   # repo: windows/ · máy chủ: thư mục cài đặt (phẳng)
    import realphone
except Exception as _e:
    realphone = None
    print("⚠ máy thật: thiếu windows/realphone.py → chạy kiểu cũ:", _e)
REAL_AUTO = REAL_ON and realphone is not None and _f("REAL_AUTO", 1) > 0
REAL_AUTO_ADD = _f("REAL_AUTO_ADD", 1) > 0
REAL_AUTO_READY = REAL_AUTO and _f("REAL_AUTO_READY", 1) > 0     # 14/12m · #170: máy mới (new) chuẩn bị + tự kiểm đạt → mặc định tự chuyển ✅ Sẵn sàng (đặt REAL_AUTO_READY=0 để tắt)
REAL_NET_HOLD = _f("REAL_NET_HOLD", 1) > 0                        # 27/12r1 · #86: bo ✅ Sẵn sàng mà ở USB không có mạng → tạm 🛠 Bảo trì (không bán), có mạng lại tự ✅ (REAL_NET_HOLD=0 để tắt)
NET_HOLD_MARK = "🔌 Chưa có mạng"
NET_HOLD_NOTE = "🔌 Chưa có mạng (Box đang ở chế độ USB) — tạm ngừng bán, có mạng là tự mở bán lại"


def real_net_hold_plan(status, phone_id, note, net_via, via, streak, ended_at="", wiped_ended_at="", wipe_ok=False):
    """27/12r1 · #86 · Trả "hold" (ready → maint, ngừng bán) / "release" (maint do mạng → ready) / "" (không làm gì)."""
    has_net = str(net_via or "").strip() not in ("", "none")
    if status == "maint" and not phone_id and str(note or "").startswith(NET_HOLD_MARK) and has_net:
        return "release"
    try:
        st_n = int(streak or 0)
    except (TypeError, ValueError):
        st_n = 0
    if (status == "ready" and not phone_id and str(via or "") == "usb" and not has_net and st_n >= 2
            and (not ended_at or (str(ended_at) == str(wiped_ended_at or "") and bool(wipe_ok)))):
        return "hold"
    return ""
# 05/12 15:01: cbguard trên điện thoại — khách TẮT NGUỒN → tự khởi động lại · CPU/GPU tối đa REAL_PERF_PCT % (mặc định 85, khách không ép xung được) ·
# khách tắt Gỡ lỗi USB → tự bật lại · chặn khôi phục cài đặt gốc. REAL_GUARD=0 tắt. Máy ở trạng thái 🚫 Tắt → gỡ cbguard (admin tắt hẳn được).
REAL_GUARD = REAL_AUTO and _f("REAL_GUARD", 1) > 0
REAL_VSYNC = REAL_AUTO and _f("REAL_VSYNC", 1) > 0          # 21/12r1 · #392: nhịp quét 60 Hz cho bo Box không có tấm nền (realvsync.py). REAL_VSYNC=0 tắt
REAL_ADBWD = REAL_AUTO and _f("REAL_ADBWD", 1) > 0          # 21/12r4 · #39: canh adbd treo khi Box chuyển USB → LAN (realadbwd.py). REAL_ADBWD=0 tắt
REAL_WEB = REAL_AUTO and _f("REAL_WEB", 1) > 0              # 21/12r8 · #48 #49: tự lấy & cập nhật WebView + Chrome cho máy thật (realweb.py). REAL_WEB=0 tắt
REAL_CLONE = REAL_AUTO and _f("REAL_CLONE", 1) > 0          # 29/12r1 · #129: tự chữa bản clone không chạy trên bo Samsung đã root (realclone.py). REAL_CLONE=0 tắt
REAL_WIN_TACH = REAL_AUTO and _f("REAL_WIN_TACH", 1) > 0    # 30/12r4 · #133: tự tách tab cửa sổ nhỏ chung ngăn (đứng hình) trên Android 10. REAL_WIN_TACH=0 tắt
REAL_PERF_PCT = int(max(50, min(100, _f("REAL_PERF_PCT", 85))))
REAL_NOBAT_PCT = int(max(45, min(100, _f("REAL_NOBAT_PCT", 60))))   # 21/12r9 · #52 #53: trần CPU/GPU cho bo không pin trong Box (tránh sụt áp khi chạy nặng)
REAL_PAGE_LOCK = _f("REAL_PAGE_LOCK", 1) > 0                        # 23/12r1 · #19: khoá trang Cài đặt làm mất kết nối (Ethernet/USB/Dev/Reset). REAL_PAGE_LOCK=0 để tắt
REAL_BAT_FULL = int(max(0, min(2, _f("REAL_BAT_FULL", 1))))         # 26/12r1 · #71: ghim pin 100 % / đầy cho bo Box không pin (tránh tụt pin / kẹt chờ pin). REAL_BAT_FULL=0 tắt, =2 ghim mọi máy
REAL_ADB_OFF = bool(globals().get("REAL_AUTO", REAL_ON)) and _f("REAL_ADB_OFF", 1) > 0              # 01/01r1 · #151: máy có game cấm ADB → cbguard tắt THẬT Gỡ lỗi USB, máy chủ điều khiển qua adbd riêng. REAL_ADB_OFF=0 tắt hẳn
REAL_ADB_OFF_PKGS = ("com.shaiyaeternity.game",) + tuple(str((globals().get("CFG") or {}).get("REAL_ADB_OFF_PKGS", "") or "").replace(",", " ").split())   # S Eternity + gói thêm trong cloudphone.conf; thêm từ xa: settings.data.real_adb_off.pkgs
REAL_RAM = bool(globals().get("REAL_AUTO", REAL_ON)) and _f("REAL_RAM", 1) > 0   # 01/01r3 · #152: giữ RAM trống trên S9 / S9+ (cbguard --ram). REAL_RAM=0 tắt hẳn + bật lại app đã tắt
# 05/12d · 05/12c: máy thật im tuyệt đối (tắt loa + tắt rung + chặn PLAY_AUDIO đồng hồ, định kỳ 180 giây cho MỌI máy trong kho đang cắm; REAL_MUTE=0 để tắt)
REAL_MUTE = REAL_ON and _f("REAL_MUTE", 1) > 0
REAL_MUTE_EVERY = 180                                            # 3 phút / lần (05/12d: giảm từ 240 xuống 180 giây)
REAL_MUTE_RENTED_EVERY = max(300, int(_f("REAL_MUTE_RENTED_EVERY", 900)))   # 15/12a · #184: máy ĐANG THUÊ giãn 15 phút + chế độ nhẹ (không spam 350+ gói / volume giữa trận)
REAL_BLOCK_RENTED_S = max(REAL_MUTE_RENTED_EVERY, int(_f("REAL_BLOCK_RENTED_S", REAL_MUTE_RENTED_EVERY)))   # 17/12r1: máy đang thuê quét chặn định kỳ ≥ REAL_MUTE_RENTED_EVERY (900s)
REAL_KEEP_FIX_VER = "17.12r2"
REAL_KEEP_SYNC_S = max(600.0, _f("REAL_KEEP_SYNC_S", 600))   # 17/12r2 · #210: máy chưa thuê gộp app cài sẵn vào baseline ≥ 10 phút/lần
if realphone is not None:
    realphone.GUARD_ON = REAL_GUARD; realphone.PERF_PCT = REAL_PERF_PCT; realphone.NOBAT_PCT = REAL_NOBAT_PCT; realphone.PAGE_LOCK = REAL_PAGE_LOCK; realphone.BAT_FULL = REAL_BAT_FULL; realphone.MUTE_ON = REAL_MUTE; realphone.RAM_ON = REAL_RAM
AUTO_ROOT = REAL_AUTO and _f("AUTO_ROOT", 1) > 0
REAL_HOME_LOCK = REAL_AUTO and _f("REAL_HOME_LOCK", 1) > 0          # 08/12: khoá màn chính CloudBlue (tắt màn chính gốc) · REAL_HOME_LOCK=0 tắt
REAL_HOME_LOCK_S = max(30.0, _f("REAL_HOME_LOCK_S", 60))
REAL_HOME_LOCK_RENTED_S = max(300.0, _f("REAL_HOME_LOCK_RENTED_S", 600))    # 15/12a · #184: máy ĐANG THUÊ 10 phút / lần + 1 lệnh đọc nhẹ, không bấm Home
REAL_HOME_UP = REAL_AUTO and _f("REAL_HOME_UP", 1) > 0              # 01/01r6 · #164: tự nâng CloudBlue Home khi máy chủ có bản mới hơn · REAL_HOME_UP=0 tắt
REAL_HOME_UP_ERR_S = 1800.0                                         # 01/01r6 · #164: lỗi nâng → tối đa 1 lần / 30 phút / máy
REAL_HOME_UP_DEFER_S = 3600.0                                       # 01/01r7 · #164: máy khách đang có người xem + mở Home ở màn trước → hoãn tối đa 1 giờ rồi vẫn nâng
REAL_HOME_UP_CHK_S = 21600.0                                        # 01/01r6 · #164: đã khớp digest → 6 giờ sau mới kiểm lại trên máy
REAL_CHECK_RENTED_S = max(300.0, _f("REAL_CHECK_RENTED_S", 600))            # 15/12a · #184: máy ĐANG THUÊ 10 phút / lần kiểm checklist (giảm nghẽn USB ADB khi chơi game)
# 09/12n (chủ 09/12 04:48 "chưa có ảnh nền" + 10/12 "xem thay cả ảnh nền, lúc trước làm dở"): ảnh nền CloudBlue trước chỉ đặt lúc vừa cài
#   CloudBlue Home / admin bấm sửa → máy đã có CloudBlue Home từ trước (S9, S10) vẫn giữ ảnh Samsung. Giờ máy TRONG KHO, KHÔNG ai thuê
#   (mới / sẵn sàng / bảo trì): lúc khoá màn chính đặt lại ảnh nền CloudBlue — lần đầu ngay khi thấy máy, sau đó REAL_BG_S giây / lần (6 giờ).
#   Máy đang có khách thuê: không đụng (giữ hình khách tự chọn). REAL_BG_S=0 tắt.
REAL_BG_S = max(0.0, _f("REAL_BG_S", 21600))
REAL_REQ_F = os.path.join(HOME, "logs", "real-req.json")              # 08/12: web admin bấm nút điều khiển máy thật → cpapi ghi, cloudphoned làm
REAL_CHECK_S = max(60.0, _f("REAL_CHECK_S", 120))                     # 08/12: 2 phút / máy đăng "còn thiếu gì + cách làm" lên web (real_devices.info)
REAL_ROOT_MIN_BAT = int(_f("REAL_ROOT_MIN_BAT", 50))                  # 08/12: pin dưới mức này chưa tự root (flash cần pin)
REAL_BUSY_F = os.path.join(HOME, "logs", "real-busy.json")       # 05/12: cpapi ghi cờ bận (VD reboot) để real_tick / real_auto_tick không đụng
REAL_ROOTALL_F = os.path.join(HOME, "logs", "real-rootall.json") # 05/12 · F: cờ root toàn máy của máy thật (cpapi ghi, cloudphoned đồng bộ mỗi ~30 giây + xoá khi dọn)
REAL_PROXY_F = os.path.join(HOME, "logs", "real-proxy.json")     # 02/01r5 · #173: proxy + VPN của máy thật
REAL_VPN_F = os.path.join(HOME, "logs", "real-vpn.json")         # 02/01r5 · #173: cài đặt Thay đổi IP máy theo serial


def _get_cbvpnctl():
    """02/01r5 · #173: Tải mô-đun cbvpnctl (nếu có); không có → None."""
    m = globals().get("cbvpnctl")
    if m is not None:
        return m
    try:
        for _d in (HOME, os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows"),
                   os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "windows"),
                   os.path.dirname(os.path.abspath(__file__))):
            if os.path.isfile(os.path.join(_d, "cbvpnctl.py")) and _d not in sys.path:
                sys.path.insert(0, _d)
        import cbvpnctl as _m
        globals()["cbvpnctl"] = _m
        return _m
    except Exception:
        return None


def real_vpn_watch_tick(seen=None, now=None):
    """02/01r5 · #173: Vòng canh ~60 giây cho Thay đổi IP máy + proxy riêng của máy thật:
    - Gọi cbvpnctl.canh(HOME, can, lan_ip).
    - Với từng máy đang nối (state == 'device'):
      • Có VPN đã lưu: cbproxy không alive (vừa khởi động lại) hoặc crashed > 30 phút hoặc IP LAN máy chủ đổi
        → đảm bảo cbvpn biết máy (GET /may → on=false thì POST /dat) rồi real_px_apply lại; giãn ≥ 3 phút / máy / lần.
      • Có proxy riêng của khách (không phải VPN): cbproxy không alive → real_px_apply lại; giãn ≥ 3 phút / máy / lần."""
    import realtools as _rt
    t_now = time.time() if now is None else float(now)
    vpn = _get_cbvpnctl()
    vpn_ready = bool(
        vpn is not None
        and (
            vpn.da_phat_hanh()
            if hasattr(vpn, "da_phat_hanh")
            else bool(
                (getattr(vpn, "CBVPN_FILE", (None, "1"))[1])
                and (getattr(vpn, "CBTOR_FILE", (None, "1"))[1])
            )
        )
    )
    vpn_map = _rt.real_vpn_all(REAL_VPN_F)
    px_map = _rt.real_px_store_all(REAL_PROXY_F)
    can = bool(vpn_map)
    if seen is None:
        seen = real_list()
    lan_ip = None
    if can and vpn_ready:
        # Ưu tiên máy đang có VPN để tìm IP mạng nhà của máy chủ
        cand_srs = [s for s in vpn_map if (seen.get(s) or {}).get("state") == "device"]
        cand_srs += [s for s, info in seen.items() if s not in cand_srs and (info or {}).get("state") == "device"]
        for sr_c in cand_srs:
            sh_c = lambda c, t=15, _s=sr_c: real_adb(_s, "shell", c, timeout=t)[1]
            lip = _rt.lan_ip_cho(sh_c)
            if lip:
                lan_ip = lip
                break
    if vpn is not None and vpn_ready:
        try:
            vpn.canh(HOME, can, lan_ip)
        except Exception as e:
            print("   máy thật: lỗi cbvpnctl.canh:", e)
        if hasattr(vpn, "chia_se_tu_dong"):          # 02/01r7 · #180: máy chủ máy thật cũng chia sẻ danh sách VPN mỗi ~20 phút (dùng chung chia_se.json)
            try:
                vpn_bat = True
                if _clean.get("site_t", 0) > 0 and isinstance(_clean.get("site"), dict):
                    raw_v = _clean["site"].get("vpn")
                    if raw_v is False:
                        vpn_bat = False
                    elif isinstance(raw_v, dict) and "on" in raw_v:
                        v0 = raw_v.get("on")
                        vpn_bat = v0 if isinstance(v0, bool) else (v0 != 0 if isinstance(v0, (int, float)) else str(v0).strip().lower() not in ("false", "0", "off", "no"))
                ban_c = _rl.setdefault("vpn_ban", {"t": 0.0, "ban": []})
                def _lay_ban_real():
                    if ban_c["t"] > 0 and (t_now - ban_c["t"]) < 43200:
                        return ban_c["ban"]
                    try:
                        rows = sb("GET", "cloud_nodes?select=id") or []
                        ban_c["ban"] = vpn.ban_tu_nodes(rows, NODE_ID)
                        ban_c["t"] = t_now
                    except Exception:
                        pass
                    return ban_c["ban"]
                vpn.chia_se_tu_dong(HOME, KEY, _lay_ban_real, NODE_ID, bat=vpn_bat, now=t_now)
            except Exception:
                pass
    re_t = _rl.setdefault("vpn_re_t", {})
    for sr, info in (seen or {}).items():
        if not isinstance(info, dict) or info.get("state") != "device":
            continue
        if _rl.get("busy", {}).get(sr):
            continue
        luu = vpn_map.get(sr)
        px_saved = px_map.get(sr)
        if not luu and not px_saved:
            continue
        if luu and not vpn_ready:
            # cbvpnctl chưa có mã SHA-256 ghim → không làm gì, không ghi log mỗi phút
            continue
        if t_now - float(re_t.get(sr) or 0) < 180:
            continue
        sh_d = lambda c, t=20, _s=sr: real_adb(_s, "shell", c, timeout=t)[1]
        push_d = lambda src, dst, t=120, _s=sr: real_adb(_s, "push", src, dst, timeout=t)
        if luu:
            lan_now = _rt.lan_ip_cho(sh_d)
            ip_changed = bool(lan_now and px_saved and px_saved.get("host") != lan_now)
            stt = _rt.real_px_state(sh_d)
            not_alive = not (isinstance(stt, dict) and stt.get("alive"))
            ver_old = bool(isinstance(stt, dict) and stt.get("alive") and stt.get("ver") != _rt.CBPX_VER)
            crashed_long = bool(isinstance(stt, dict) and stt.get("mode") == "crashed"
                                and float(stt.get("since") or 0) > 0
                                and (t_now - float(stt.get("since") or 0) > 1800))
            if not (not_alive or ver_old or crashed_long or ip_changed):
                continue
            re_t[sr] = t_now
            if (ip_changed or not px_saved) and vpn is not None:
                host_use = lan_now or (px_saved or {}).get("host") or ""
                if host_use:
                    px_new = dict(vpn.px_cho(sr, luu.get("mk") or "", host_use))
                    px_new["ngat"] = False               # 02/01r7 · #181: không bao giờ ngắt mạng của máy
                    _rt.real_px_store_set(REAL_PROXY_F, sr, px_new)
                    px_saved = px_new
            if vpn is not None:
                try:
                    r_m = vpn.goi(HOME, "GET", f"/may?ten={urllib.parse.quote(sr)}")
                    may_m = (r_m.get("may") or {}) if isinstance(r_m, dict) and r_m.get("ok") else {}
                    if not may_m.get("on"):
                        vpn.goi(HOME, "POST", "/dat", {
                            "may": sr,
                            "mk": luu.get("mk") or "",
                            "cc": luu.get("cc") or "",
                            "xoay": luu.get("xoay") or "giu",
                            "phut": int(luu.get("phut") or 30),
                            "ngat": False,
                        })
                except Exception as e:
                    print(f"[máy thật] {sr}: lỗi khôi phục VPN ở cbvpn:", e)
            if px_saved:
                try:
                    _rt.real_px_apply(sh_d, push_d, px_saved, HOME, CFG)
                except Exception as e:
                    print(f"[máy thật] {sr}: lỗi bật lại cbproxy VPN:", e)
        elif px_saved and not px_saved.get("vpn"):
            stt = _rt.real_px_state(sh_d)
            if isinstance(stt, dict) and stt.get("alive"):
                continue
            re_t[sr] = t_now
            try:
                _rt.real_px_apply(sh_d, push_d, px_saved, HOME, CFG)
            except Exception as e:
                print(f"[máy thật] {sr}: lỗi bật lại proxy riêng:", e)
ROMTOOL_DIR = (CFG.get("ROMTOOL_DIR") or "").strip() or next(
    (p for p in (os.path.join(HOME, "romtool"), os.path.join(HOME, "CloudBlue-ROM-Magisk-Tool"))
     if os.path.isfile(os.path.join(p, "romtool.py"))),
    "",
)
ROM_REPO = (CFG.get("ROM_REPO") or "").strip()
# 08/12f (chủ 08/12 21:21 "thiếu cái gì thì tự tìm link tải, auto hết"): ROM gốc chủ bấm tải (.zip) về Downloads / Desktop → hệ thống tự thấy,
#   giải nén, kiểm MD5, đưa vào kho-rom\<MODEL>\ rồi tự root. ROM_DL_DIRS=thư mục1;thư mục2 để đổi chỗ tìm. Máy chủ KHÔNG tự tải ROM từ trang ngoài.
ROM_DL_DIRS = [x.strip() for x in (CFG.get("ROM_DL_DIRS") or "").split(";") if x.strip()] or               [os.path.join(HOME, "Downloads"), os.path.join(HOME, "Desktop")]
_ROM_IMP = {"bad": {}}

def _rom_autoimport(model, sr=""):
    """08/12f: kho chưa có ROM gốc mã máy này mà Tải về có zip ROM đúng mã → nhập vào kho. True = vừa nhập xong."""
    if not (realphone and hasattr(realphone, "rom_import_zip")) or not model: return False
    repo = ROM_REPO or (os.path.join(ROMTOOL_DIR, "kho-rom") if ROMTOOL_DIR else "")
    if not repo: return False
    for z in realphone.rom_zip_candidates(ROM_DL_DIRS, model):
        try: sig = (z, os.path.getsize(z), int(os.path.getmtime(z)))
        except OSError: continue
        if _ROM_IMP["bad"].get(z) == sig: continue                         # zip này đã nhập lỗi (sai máy / sai MD5) → chờ chủ tải lại
        print(f"[máy thật] 📥 thấy ROM {model} đã tải: {os.path.basename(z)} → giải nén + kiểm MD5 vào kho…", flush=True)
        r = realphone.rom_import_zip(z, model, repo, log=lambda m: print("   " + m, flush=True))
        if r.get("ok"):
            print(f"[máy thật] ✅ ROM {model} đã vào kho ({', '.join(r['files'])}) → tự root khi đủ pin", flush=True)
            notify(f"📥 <b>{NODE_ID}</b>: ROM gốc {model} đã tự nhập vào kho ({len(r['files'])} file, MD5 đúng) — máy {sr} sẽ tự root.")
            return True
        if "tiến trình khác" not in (r.get("why") or ""):
            _ROM_IMP["bad"][z] = sig
            print(f"[máy thật] ✗ zip {os.path.basename(z)}: {r.get('why')}", flush=True)
            notify(f"⚠️ <b>{NODE_ID}</b>: ROM {model} tải về chưa dùng được — {r.get('why')}. Tải lại đúng file .zip của {model}.")
    return False
AUTO_ROOT_WAIT_H = _f("AUTO_ROOT_WAIT_H", 3)
AUTO_ROOT_POLL_S = 5.0
AUTO_ROOT_DEV_POLL_S = 30.0
REAL_BASE_F = os.path.join(HOME, "logs", "real-baseline.json")
# 10/12j · file CloudBlue Home cài cho máy thật MỚI: đọc lại MỖI LẦN dùng (trước tính 1 lần lúc import → bản cũ 05/12 mãi). Chỉ dùng cặp
#   apk + json khớp sha256 (bản cao nhất); real_launcher_sync tải bản mới nhất từ GitHub vào HOME\redroid\ và HOME\ (cai-may-that đọc HOME\).
#   Máy thật ĐÃ có launcher giữ nguyên bản đang có (realphone chỉ cài khi máy chưa có). Viết sẵn trong file này (không dựa vào realphone.py:
#   sua-tat-ca không cập nhật realphone.py → máy chủ có thể đang chạy realphone cũ).
LCH_PKG_REAL = "vn.cloudblue.launcher"

def real_launcher_dirs():
    return (os.path.join(HOME, "redroid"), HOME, os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows"), os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "windows"))

def lch_meta_ok(apk, meta):
    """Hàm thuần: APK (bytes) khớp cblauncher.json (sha256 64 ký tự, đúng gói, cỡ hợp lý)."""
    if not isinstance(meta, dict): return False
    want = str(meta.get("sha256") or "").lower()
    if len(want) != 64 or meta.get("pkg", LCH_PKG_REAL) != LCH_PKG_REAL: return False
    if not apk or not (20000 < len(apk) < 20000000): return False
    return hashlib.sha256(apk).hexdigest() == want

def _lch_rank(meta):
    g = meta.get("gen")
    if not (isinstance(g, int) and not isinstance(g, bool) and g >= 1):
        m = re.match(r"\s*(\d{1,4})\.", str(meta.get("ver") or "")); g = int(m.group(1)) if m else 1
    try: c = int(meta.get("code") or 0)
    except (TypeError, ValueError): c = 0
    return (g, c)

def lch_pick(dirs, read=None):
    """Hàm thuần (đọc qua `read`): cặp cblauncher.apk + cblauncher.json KHỚP sha256 → bản cao nhất (bằng nhau: thư mục đứng trước).
       Không cặp nào khớp → APK đầu tiên ở thư mục KHÔNG có json (file cũ đặt tay); APK lệch sha với json của nó → không dùng. Không có → None."""
    def _rd(p):
        try:
            with open(p, "rb") as h: return h.read()
        except OSError: return None
    read = read or _rd
    best = rank = loose = None
    for d in dirs or ():
        ap, jp = os.path.join(d, "cblauncher.apk"), os.path.join(d, "cblauncher.json")
        a = read(ap)
        if not a: continue
        jb = read(jp)
        if jb is None: loose = loose or ap; continue
        try: meta = json.loads(jb.decode("utf-8"))
        except Exception: continue
        if not lch_meta_ok(a, meta): continue
        rk = _lch_rank(meta)
        if rank is None or rk > rank: best, rank = ap, rk
    return best or loose

def real_launcher_apk():
    """File CloudBlue Home để cài cho máy thật CHƯA có launcher — đọc lại mỗi lần dùng."""
    try: return lch_pick(real_launcher_dirs())
    except Exception as e: print("   máy thật: lỗi chọn file CloudBlue Home:", e); return None

def real_files_apk():
    """14/12l · #168: Đường dẫn FilesByGoogle.apk trong kho-app nếu có."""
    for kd in (os.path.join(HOME, "kho-app"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows", "kho-app")):
        for fn in ("FilesByGoogle.apk", "files-by-google.apk"):
            fp = os.path.join(kd, fn)
            if os.path.isfile(fp):
                return fp
    return None


def real_sai_apk():
    """17/12r1 · C3: Đường dẫn SAI-4.5.apk (Split APKs Installer) trong kho-app (có kiểm SHA-256 ghim)."""
    _rp = globals().get("realphone")
    if _rp is None or not hasattr(_rp, "sai_apk_fetch"):
        return None
    dirs = [
        os.path.join(HOME, "kho-app"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows", "kho-app"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "windows", "kho-app"),
    ]
    try:
        return _rp.sai_apk_fetch(dirs, log=print) or None
    except Exception:
        return None

def _lch_gh_get(fn):
    """windows/<fn> từ GitHub: API contents?ref=main (Accept raw) rồi raw.githubusercontent (nhánh REPO_RAW, rồi main). Lỗi → None."""
    urls = [(f"https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents/windows/{fn}?ref=main", {"Accept": "application/vnd.github.raw"})]
    urls += [(u + f"?t={int(time.time())}", {"Cache-Control": "no-cache"}) for u in raw_candidates(CFG, "windows/" + fn)]
    for url, hdr in urls:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=dict(hdr, **{"User-Agent": "BlueRoblox"})), timeout=90) as r: return r.read()
        except Exception: pass
    return None

def lch_fetch(dirs, get=None):
    """Tải CloudBlue Home mới nhất vào MỌI thư mục `dirs` — chỉ ghi khi APK khớp sha256 của json (ghi tạm rồi os.replace); thư mục đã đúng
       bản thì bỏ qua. → (ok, bản, [thư mục đã ghi], lý do)."""
    get = get or _lch_gh_get
    raw = get("cblauncher.json")
    try: meta = json.loads(raw.decode("utf-8")) if raw else None
    except Exception: meta = None
    if not isinstance(meta, dict) or len(str(meta.get("sha256") or "")) != 64 or meta.get("pkg", LCH_PKG_REAL) != LCH_PKG_REAL:
        return False, "", [], "không tải được / sai cblauncher.json"
    want, ver = str(meta["sha256"]).lower(), str(meta.get("ver") or "")
    todo = []
    for d in dirs:
        try:
            with open(os.path.join(d, "cblauncher.apk"), "rb") as h: same = hashlib.sha256(h.read()).hexdigest() == want
            with open(os.path.join(d, "cblauncher.json"), encoding="utf-8") as h: same = same and str(json.load(h).get("sha256") or "").lower() == want
        except Exception: same = False
        if not same: todo.append(d)
    if not todo: return True, ver, [], "đã là bản mới"
    apk = get("cblauncher.apk")
    if not lch_meta_ok(apk, meta): return False, ver, [], "APK tải về lệch sha256 — giữ file cũ"
    wrote = []
    for d in todo:
        try:
            os.makedirs(d, exist_ok=True)
            ap, jp = os.path.join(d, "cblauncher.apk"), os.path.join(d, "cblauncher.json")
            with open(ap + ".tmp", "wb") as h: h.write(apk)
            with open(jp + ".tmp", "wb") as h: h.write(raw)
            os.replace(ap + ".tmp", ap); os.replace(jp + ".tmp", jp)
            wrote.append(d)
        except OSError as e: print(f"[máy thật] 🏠 chưa ghi được CloudBlue Home vào {d}: {e}", flush=True)
    return bool(wrote), ver, wrote, "" if wrote else "không ghi được file"

REAL_LAUNCHER_SYNC_S = 1200
_rls = {"t": 0.0, "run": False}

def real_launcher_sync(force=False):
    """Tải CloudBlue Home mới nhất (≤ 1 lần / 20 phút) ở luồng nền vào HOME\\redroid\\ và HOME\\ — lỗi chỉ ghi nhật ký."""
    if _rls["run"] or (not force and time.time() - _rls["t"] < REAL_LAUNCHER_SYNC_S): return False
    _rls["t"] = time.time(); _rls["run"] = True
    def go():
        try:
            ok, ver, wrote, why = lch_fetch(real_launcher_dirs()[:2])
            if wrote: print(f"[máy thật] 🏠 đã tải CloudBlue Home bản {ver} → {len(wrote)} thư mục (máy thật MỚI cài bản này)", flush=True)
            elif not ok: print("[máy thật] 🏠 chưa tải được CloudBlue Home:", why, flush=True)
        except Exception as e: print("[máy thật] 🏠 lỗi tải CloudBlue Home:", e, flush=True)
        finally: _rls["run"] = False
    threading.Thread(target=go, daemon=True).start()
    return True


def gsfid_meta_ok(apk, meta):
    """#245/#247 · Hàm thuần: cbgsfid.apk (bytes) khớp cbgsfid.json (sha256 64 hex, đúng gói vn.cloudblue.gsfid, cỡ hợp lý)."""
    if not isinstance(meta, dict):
        return False
    want = str(meta.get("sha256") or "").lower()
    if not re.fullmatch(r"[0-9a-f]{64}", want) or meta.get("pkg", GSFID_PKG_REAL) != GSFID_PKG_REAL:
        return False
    if not apk or not (64 <= len(apk) < 5000000):
        return False
    return hashlib.sha256(apk).hexdigest() == want


def gsfid_pick(dirs, read=None):
    """#245/#247 · Hàm thuần (đọc qua `read`): tìm cặp cbgsfid.apk + cbgsfid.json KHỚP sha256 → bản cao nhất (bằng nhau: thư mục đứng trước).
    Lệch sha hoặc thiếu json → bỏ qua. Không có cặp khớp → None."""
    def _rd(p):
        try:
            with open(p, "rb") as h:
                return h.read()
        except OSError:
            return None
    read = read or _rd
    best = rank = None
    for d in dirs or ():
        ap, jp = os.path.join(d, "cbgsfid.apk"), os.path.join(d, "cbgsfid.json")
        a = read(ap)
        jb = read(jp)
        if not a or jb is None:
            continue
        try:
            meta = json.loads(jb.decode("utf-8"))
        except Exception:
            continue
        if not gsfid_meta_ok(a, meta):
            continue
        rk = _lch_rank(meta)
        if rank is None or rk > rank:
            best, rank = ap, rk
    return best


def real_gsfid_apk():
    """#245/#247: Đường dẫn cbgsfid.apk khớp sha256 với cbgsfid.json trong cùng các thư mục tìm launcher."""
    try:
        return gsfid_pick(real_launcher_dirs())
    except Exception as e:
        print("   máy thật: lỗi chọn file CloudBlue GSF Helper:", e)
        return None


def gsfid_fetch(dirs, get=None):
    """#245/#247: Tải cbgsfid.apk + cbgsfid.json mới nhất từ GitHub vào `dirs` — chỉ ghi khi APK khớp sha256 của json."""
    get = get or _lch_gh_get
    raw = get("cbgsfid.json")
    try:
        meta = json.loads(raw.decode("utf-8")) if raw else None
    except Exception:
        meta = None
    if not isinstance(meta, dict) or not re.fullmatch(r"[0-9a-f]{64}", str(meta.get("sha256") or "").lower()) or meta.get("pkg", GSFID_PKG_REAL) != GSFID_PKG_REAL:
        return False, "", [], "không tải được / sai cbgsfid.json"
    want, ver = str(meta["sha256"]).lower(), str(meta.get("ver") or "")
    todo = []
    for d in dirs:
        try:
            with open(os.path.join(d, "cbgsfid.apk"), "rb") as h:
                same = hashlib.sha256(h.read()).hexdigest() == want
            with open(os.path.join(d, "cbgsfid.json"), encoding="utf-8") as h:
                same = same and str(json.load(h).get("sha256") or "").lower() == want
        except Exception:
            same = False
        if not same:
            todo.append(d)
    if not todo:
        return True, ver, [], "đã là bản mới"
    apk = get("cbgsfid.apk")
    if not gsfid_meta_ok(apk, meta):
        return False, ver, [], "APK tải về lệch sha256 — giữ file cũ"
    wrote = []
    for d in todo:
        try:
            os.makedirs(d, exist_ok=True)
            ap, jp = os.path.join(d, "cbgsfid.apk"), os.path.join(d, "cbgsfid.json")
            with open(ap + ".tmp", "wb") as h:
                h.write(apk)
            with open(jp + ".tmp", "wb") as h:
                h.write(raw)
            os.replace(ap + ".tmp", ap)
            os.replace(jp + ".tmp", jp)
            wrote.append(d)
        except OSError as e:
            print(f"[máy thật] 🔑 chưa ghi được cbgsfid vào {d}: {e}", flush=True)
    return bool(wrote), ver, wrote, "" if wrote else "không ghi được file"


REAL_GSFID_SYNC_S = 1200
_rgs = {"t": 0.0, "run": False}


def real_gsfid_sync(force=False):
    """#245/#247: Tải cbgsfid.apk + cbgsfid.json mới nhất (≤ 1 lần / 20 phút) ở luồng nền vào HOME\\redroid\\ và HOME\\."""
    if _rgs["run"] or (not force and time.time() - _rgs["t"] < REAL_GSFID_SYNC_S):
        return False
    _rgs["t"] = time.time()
    _rgs["run"] = True
    def go():
        try:
            ok, ver, wrote, why = gsfid_fetch(real_launcher_dirs()[:2])
            if wrote:
                print(f"[máy thật] 🔑 đã tải CloudBlue GSF Helper bản {ver} → {len(wrote)} thư mục", flush=True)
            elif not ok:
                print("[máy thật] 🔑 chưa tải được CloudBlue GSF Helper:", why, flush=True)
        except Exception as e:
            print("[máy thật] 🔑 lỗi tải CloudBlue GSF Helper:", e, flush=True)
        finally:
            _rgs["run"] = False
    threading.Thread(target=go, daemon=True).start()
    return True
REAL_MODEL_MAP = (("SM-G97", "s10"), ("SM-G96", "s9"), ("SM-G93", "s7"))       # mã máy adb → real_models.id (chỉ tự thêm kho mẫu đã biết) · 08/12: + S7 (G930/G935)
_rl = {
    "busy": {}, "lock": threading.Lock(), "slept": set(),
    "prep_try": {}, "add_try": {},
    "rooting": None, "root_try": {}, "root_chk": {}, "root_warned": set(),
    "guard_t": {}, "guard_off": set(), "rootall_t": {}, "mute_t": {}, "home_t": {}, "root_bat": set(),
    "lch_ok": {}, "lch_err_t": {}, "lch_defer_t": {},
}

def _real_ext_busy(sr):
    """05/12 · kiểm cờ bận do tiến trình khác (cpapi reboot) ghi vào logs/real-busy.json."""
    if not sr:
        return ""
    try:
        with open(REAL_BUSY_F, encoding="utf-8") as f:
            j = json.load(f)
        if not isinstance(j, dict):
            return ""
        rec = j.get(sr)
        if isinstance(rec, dict) and float(rec.get("until") or 0) > time.time():
            return str(rec.get("what") or "busy")
    except Exception:
        pass
    return ""

REAL_VIEW_F = os.path.join(HOME, "redroid", "viewers.json")
def _real_viewed(sr, grace=300, path=None):
    """19/12 #386 · máy thật đang có người mở xem từ xa (hoặc vừa xem trong 5 phút) — bluestream ghi viewers.json → đừng cho ngủ / tắt màn."""
    try:
        with open(path or REAL_VIEW_F, encoding="utf-8") as f: j = json.load(f)
        return time.time() - float((j.get("real") or {}).get(sr) or 0) < grace
    except Exception: return False

def _real_sleep(sr, dev=None):
    """Cho máy rảnh ngủ — có người đang xem thì thôi, vòng sau hết người xem mới ngủ."""
    if _real_viewed(sr): _rl["slept"].discard(sr); return False
    (dev or real_devobj(sr)).sleep(); _rl["slept"].add(sr); _rl.setdefault("undoze", set()).discard(sr)
    return True

def _real_undoze(sr):
    """02/01r10 · #185: gỡ ép ngủ sâu (force-idle của Dev.sleep) cho máy trống đang có người mở xem — không gỡ thì đồng hồ trên thanh trạng thái, báo thức,
       mạng nền đứng yên suốt lúc xem. Trả True khi máy báo đã hết ép ngủ."""
    o = real_adb(sr, "shell", "cmd deviceidle unforce >/dev/null 2>&1; dumpsys deviceidle disable >/dev/null 2>&1; echo F=$(cmd deviceidle get force 2>/dev/null)", timeout=12)
    txt = (o[1] if isinstance(o, (tuple, list)) and len(o) > 1 else o) or ""
    return "F=false" in str(txt)

def real_undoze_tick(now_t=None, view_f=None, spawn=None):
    """02/01r10 · #185 · 1 nhịp của luồng canh 3 giây: máy TRỐNG (chưa giao khách) đang có người xem mà chưa gỡ ép ngủ → gỡ ngay, không chờ vòng chính 30 giây.
       Chỉ đọc 1 tệp nhỏ (viewers.json); mỗi lượt xem gỡ 1 lần, hỏng thì thử lại sau 15 giây. Trả danh sách máy vừa giao gỡ."""
    if now_t is None: now_t = time.time()
    path = REAL_VIEW_F if view_f is None else view_f
    if spawn is None: spawn = lambda fn: threading.Thread(target=fn, daemon=True).start()
    try:
        with open(path, encoding="utf-8") as f: j = json.load(f)
        rm = j.get("real") if isinstance(j, dict) else None
        if not isinstance(rm, dict): return []
    except Exception:
        return []
    udz = _rl.setdefault("undoze", set())
    udz_t = _rl.setdefault("undoze_t", {})
    slept = _rl.setdefault("slept", set())
    sent = []
    for sr in list(_rl.get("rong") or ()):
        try: ts = float(rm.get(sr) or 0)
        except Exception: ts = 0.0
        if ts <= 0 or now_t - ts >= 45: continue
        if sr in udz: continue
        if sr in udz_t and now_t - udz_t[sr] < 15: continue
        if _real_ext_busy(sr): continue
        udz_t[sr] = now_t
        slept.discard(sr)
        def _run(s=sr):
            try:
                if _real_undoze(s): udz.add(s)
            except Exception:
                pass
        spawn(_run)
        sent.append(sr)
    return sent

def _real_undoze_loop():
    """02/01r10 · #185: luồng nhẹ 3 giây gọi real_undoze_tick — không đụng máy khách thuê, không chiếm vòng chính."""
    while True:
        time.sleep(3)
        if _ng["park"]: continue
        try: real_undoze_tick()
        except Exception as e: print("   máy thật: lỗi canh gỡ ép ngủ:", e)

def _romtool_ok():
    return bool(ROMTOOL_DIR) and os.path.isfile(os.path.join(ROMTOOL_DIR, "romtool.py"))

def real_root_banner():
    if AUTO_ROOT and _romtool_ok():
        return f"máy thật: tự root máy mới = BẬT (ROM Tool: {ROMTOOL_DIR})"
    if not REAL_AUTO:
        why = "REAL_AUTO=0 hoặc thiếu realphone.py"
    elif _f("AUTO_ROOT", 1) <= 0:
        why = "AUTO_ROOT=0"
    else:
        why = "chưa thấy ROM Tool (đặt ROMTOOL_DIR trong cloudphone.conf)"
    return f"máy thật: tự root máy mới = TẮT ({why})"

def _rbase_all():
    try:
        with open(REAL_BASE_F, encoding="utf-8") as f: j = json.load(f)
        return j if isinstance(j, dict) else {}
    except Exception: return {}

def _rbase_get(sr):
    v = _rbase_all().get(sr)
    return v if isinstance(v, dict) else {}

def _rbase_set(sr, **kw):
    with _rl["lock"]:
        j = _rbase_all(); cur = j.get(sr) if isinstance(j.get(sr), dict) else {}
        cur.update(kw); j[sr] = cur
        os.makedirs(os.path.dirname(REAL_BASE_F), exist_ok=True)
        tmp = REAL_BASE_F + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(j, f, ensure_ascii=False, indent=1)
        os.replace(tmp, REAL_BASE_F)


def real_keep_idle_ok(d, b, need_auto_wipe=False):
    """17/12r2 · #210: True khi máy thật KHÔNG thuê (new/ready/maint), không có phone_id và KHÔNG đang chờ/chạy dọn wipe."""
    if not isinstance(d, dict):
        return False
    st = d.get("status")
    if st not in ("new", "ready", "maint") or d.get("phone_id"):
        return False
    b = b if isinstance(b, dict) else {}
    if need_auto_wipe or b.get("wipe_pending"):
        return False
    note_s = str(d.get("note") or "")
    if note_s.startswith(("⏳ Đang tự làm trắng", "🧹 Chờ máy kết nối", "🧹 Dọn tự động chưa đạt")):
        return False
    ended = str(d.get("ended_at") or "")
    if st == "maint" and ended and ended != str(b.get("wiped_ended_at") or ""):
        return False
    return True

def real_devobj(sr, model=""):
    def sh(cmd, timeout=30):
        c, o, e = real_adb(sr, "shell", cmd, timeout=timeout)
        return c, (o or "") + (("\n" + e) if (e and c != 0) else "")
    def inst(apk):
        c, o, e = real_adb(sr, "install", "-r", apk, timeout=240)
        return c, (o or "") + (e or "")
    return realphone.Dev(sh, install=inst, model=model, log=print, serial=sr)

def _real_power_publish(d, sr, st):
    """21/12r9 · #52 #53: ghi real_devices.info.power (giữ mọi khoá khác, không đổi thì không ghi lại) + báo Telegram khi số lần sụt áp tăng."""
    if not isinstance(d, dict) or not d.get("id") or not isinstance(st, dict):
        return
    n_new = int(st.get("n") or 0)
    pct = int(st.get("pct") or 0)
    v = {
        "nobat": bool(st.get("nobat")),
        "pct": pct,
        "n": n_new,
        "reason": str(st.get("reason") or ""),
        "ts": now().isoformat(),
    }
    key = json.dumps({k: v.get(k) for k in ("nobat", "pct", "n", "reason")}, ensure_ascii=False, sort_keys=True)
    pub = _rl.setdefault("power_pub", {})
    if pub.get(sr) == key:
        return
    try:
        rows = sb("GET", f"real_devices?id=eq.{urllib.parse.quote(str(d['id']), safe='')}&select=info") or []
        cur = rows[0].get("info") if rows else None
        cur = json.loads(cur) if isinstance(cur, str) and cur.strip() else cur
        cur = dict(cur) if isinstance(cur, dict) else {}
        prev_p = cur.get("power") if isinstance(cur.get("power"), dict) else None
        prev_key = (
            json.dumps({k: prev_p.get(k) for k in ("nobat", "pct", "n", "reason")}, ensure_ascii=False, sort_keys=True)
            if prev_p is not None else None
        )
        if prev_key == key:
            pub[sr] = key
            _rl.setdefault("power_mem", {})[sr] = dict(prev_p)
            return
        cur["power"] = v
        _real_set(d["id"], {"info": json.dumps(cur, ensure_ascii=False)})
        pub[sr] = key
        _rl.setdefault("power_mem", {})[sr] = v
        if prev_p is not None and "n" in prev_p and n_new > int(prev_p.get("n") or 0):
            name = (d.get("label") or "").strip() or real_short(sr)
            extra = " — nên kiểm nguồn / khe Box của máy này" if n_new >= 3 else ""
            print(f"[máy thật] ⚡ {name}: vừa tự khởi động lại vì sụt nguồn khi chạy nặng (lần {n_new}), đã tự hạ trần CPU/GPU còn {pct} %{extra}", flush=True)
            notify(f"⚡ máy <b>{name}</b> ({NODE_ID}) vừa tự khởi động lại vì sụt nguồn khi chạy nặng (lần {n_new}), đã tự hạ trần CPU/GPU còn {pct} %{extra}")
    except Exception as e:
        print(f"[máy thật] {real_short(sr)}: nguồn: chưa ghi được lên web: {str(e)[:120]}", flush=True)

def real_win_heal(d, sr):
    """30/12r4 · #133: 10 phút 1 lần (cùng lượt kiểm cbguard) — máy Android 10 đang có 2 tab cửa sổ nhỏ chung 1 ngăn (mở từ bản cũ) thì chỉ 1 tab chạy, tab kia
    đứng hình → tách mỗi tab 1 ngăn (realtools.win_tach: ~1 giây, app không khởi động lại, đúng chỗ + cỡ cũ). Máy không có tab chung ngăn: chỉ 1 lệnh đọc.
    Không bao giờ ném lỗi. REAL_WIN_TACH=0 tắt."""
    if not REAL_WIN_TACH: return None
    bad = _rl.setdefault("win_bad", {})
    if time.time() < bad.get(sr, 0.0): return None
    try:
        import realtools as _rt
        def sh(cmd, timeout=30):
            c, o, e = real_adb(sr, "shell", cmd, timeout=timeout); return (o or "") + (e or "")
        r = _rt.win_tach(sh)
        if r is None: return None
        if not r["ok"]: bad[sr] = time.time() + 3600
        print(f"[máy thật] 🗗 {real_short(sr)}: tab nhỏ chung ngăn — đã tách {len(r['ids'])} tab" + ("" if r["ok"] else " · chưa hết (1 giờ sau thử lại)"), flush=True)
        return r
    except Exception as e:
        bad[sr] = time.time() + 3600
        print(f"[máy thật] ⚠ {real_short(sr)}: tách tab nhỏ: {str(e)[:120]}", flush=True)
        return None

def real_clone_heal(d, sr):
    """29/12r1 · #129 · 02/01r2 · #167: 10 phút 1 lần (cùng lượt kiểm cbguard) — máy có hồ sơ clone chưa chạy thì tự chữa bằng realclone (`fix`),
    chỉ có hồ sơ clone rỗng chắc chắn thì dọn ngay bằng `clean` (có KEEP thì 6 giờ sau mới thử lại).
    Máy không có bản clone: chỉ 1 lệnh đọc. Không bao giờ ném lỗi."""
    if not REAL_CLONE: return None
    st = _rl.setdefault("clone_st", {}).setdefault(sr, {"bad": 0.0, "wait": 0})
    if time.time() < st["bad"]: return None
    try:
        import realclone as RC
        def sh(cmd, timeout=30):
            c, o, e = real_adb(sr, "shell", cmd, timeout=timeout); return c, (o or "") + (e or "")
        t = sh(getattr(RC, "IDLE2_SH", RC.IDLE_SH), 20)[1]
        chua = RC.need_fix(t)
        emp = getattr(RC, "empties", None)
        rong = emp(t) if callable(emp) else []
        if not chua and not rong:
            st["wait"] = 0; return None
        if not chua and time.time() < st.get("giu", 0):
            return None
        if not RC.cap(sh(RC.CAP_SH, 20)[1]):
            st["bad"] = time.time() + 6 * 3600; return None          # máy chưa root / Android khác 9–10 → cách này không áp dụng
        if chua and _real_viewed(sr, 120) and st["wait"] < 2:
            st["wait"] += 1; return None                             # khách đang dùng máy → dời tối đa 2 lượt (~20 phút) khi cần chữa
        st["wait"] = 0
        r = RC.run(sh, "fix" if chua else "clean")
        if r["busy"]: return r
        if not r["ok"]: st["bad"] = time.time() + 3600
        if r.get("keep", 0) > 0 or (not chua and r.get("gone", 0) < len(rong)): st["giu"] = time.time() + 6 * 3600
        gone_s = f", bỏ {r['gone']} bản clone rỗng" if r.get("gone", 0) > 0 else ""
        print(f"[máy thật] 🧬 {real_short(sr)}: bản clone — làm lại {r['redo']}, bật {r['fixed']}{gone_s}, đang chạy {sum(1 for x in r['users'] if x['run'])}/{len(r['users'])}"
              + ("" if r["ok"] else f" · chưa xong: {r['why'] or 'mất kết nối giữa chừng'} (1 giờ sau thử lại)"), flush=True)
        return r
    except Exception as e:
        st["bad"] = time.time() + 3600
        print(f"[máy thật] ⚠ {real_short(sr)}: chữa bản clone: {str(e)[:120]}", flush=True)
        return None

def real_guard_job(d, sr):
    """21/12r9 · #52 #53: kiểm / cài cbguard + đọc trạng thái nguồn (bo không pin / sụt áp) và đẩy lên web."""
    dv = real_devobj(sr)
    _fa = globals().get("real_adb_off_for"); ao = None
    if callable(_fa):
        try: ao = _fa(d)
        except Exception: ao = None
    if ao is not None: dv.adb_off, dv.adb_off_pkgs = ao                # 01/01r1 · #151
    _fs = globals().get("real_adb_sach_for"); aod = None
    if callable(_fs):
        try: aod = _fs(d)
        except Exception: aod = None
    if aod is not None: dv.adb_sach = aod                              # 02/01r3 · #170/#171
    _fr = globals().get("real_ram_for"); rm = None
    if callable(_fr):
        try: rm = _fr(d)
        except Exception: rm = None
    if rm is not None: dv.ram_on, dv.ram_keep, dv.ram_gb = rm          # 01/01r3 · #152 · 01/01r4 · #161
    ok = dv.install_guard()
    if ok and ao is not None: _rl.setdefault("ao_done", {})[sr] = ao
    if ok and aod is not None: _rl.setdefault("ao_sach_done", {})[sr] = aod
    if ok and rm is not None: _rl.setdefault("ram_done", {})[sr] = rm
    _lg = getattr(dv, "last_guard", None)
    if isinstance(_lg, dict) and "ao_on" in _lg: _rl.setdefault("ao_on", {})[sr] = bool(_lg.get("ao_on"))
    if isinstance(_lg, dict) and isinstance(_lg.get("ao_ro"), list): _rl.setdefault("ao_ro", {})[sr] = list(_lg.get("ao_ro"))
    fn = getattr(dv, "power_state", None)
    if callable(fn):
        try:
            st = fn()
            if isinstance(st, dict) and st.get("read"):
                _real_power_publish(d, sr, st)
        except Exception as e:
            print(f"[máy thật] ⚠ {real_short(sr)}: đọc trạng thái nguồn: {str(e)[:120]}", flush=True)
    real_win_heal(d, sr)
    real_clone_heal(d, sr)
    return ok

# 21/12r1 + 21/12r9 · #392 #34: bo trong Box không có tấm nền → Android đói nhịp quét → chạm trễ 0,3–1 giây → tự cài nhịp 60 Hz (realvsync.py).
#   · Máy trong kho đang rảnh + máy đang thuê lúc KHÔNG ai xem (đã có 5 phút ân hạn) và đã có ít nhất 1 bo đạt bản VSYNC_VER hiện tại (máy khách không bao giờ là bo thử đầu tiên).
#   · Thử 1 bo trước: chưa bo nào đạt thì mỗi lúc chỉ 1 bo được làm; có bo đạt rồi mới mở tối đa REAL_VSYNC_N bo cùng lúc.
#   · 2 bo khác nhau hỏng mà chưa bo nào đạt → dừng hẳn tới khi có bản realvsync mới. Bo hỏng được gỡ sạch. Chỉ làm mới phần hiển thị khi bo thật sự thiếu nhịp, không bao giờ khởi động lại bo.
REAL_VSYNC_F = os.path.join(HOME, "logs", "real-vsync.json")
REAL_VSYNC_N = 4
REAL_VSYNC_BAD_S = 6 * 3600
_vs = {"lock": threading.Lock(), "live": set(), "due": {}, "pub": {}, "told": ""}

def vs_gate(j, live, sr, now_ts):
    """Hàm thuần: bo `sr` có được làm lúc này không → di (được) · cho (chờ bo khác xong) · hong (bo này vừa hỏng, 6 giờ sau thử lại, tối đa 3 lần) · dung (cầu dao)."""
    ok, bad = (j or {}).get("ok") or {}, (j or {}).get("bad") or {}
    if not ok and len(bad) >= 2: return "dung"
    b = bad.get(sr)
    if b and (int(b.get("n") or 1) >= 3 or now_ts - float(b.get("ts") or 0) < REAL_VSYNC_BAD_S): return "hong"
    return "cho" if len(set(live) - {sr}) >= (REAL_VSYNC_N if ok else 1) else "di"

def vs_note(j, sr, r, now_ts):
    """Hàm thuần: ghi kết quả 1 lượt vào sổ. Chỉ tính đạt khi có bằng chứng nhịp chạy, chỉ tính hỏng khi máy vẫn trả lời mà không nhận nhịp (mất kết nối ≠ hỏng)."""
    j = {"ver": (j or {}).get("ver") or "", "ok": dict((j or {}).get("ok") or {}), "bad": dict((j or {}).get("bad") or {})}
    st, s = r.get("state"), r.get("st") or {}
    if st == "da_bat" or (st == "muot" and s.get("running") and s.get("mounted") and s.get("period")):
        j["ok"][sr] = int(now_ts); j["bad"].pop(sr, None)
    elif st in ("chua_nhan_nhip", "khong_chay"):
        j["ok"].pop(sr, None); j["bad"][sr] = {"state": st, "ts": int(now_ts), "n": int((j["bad"].get(sr) or {}).get("n") or 0) + 1}
    return j

def _vs_load(ver):
    try:
        with open(REAL_VSYNC_F, encoding="utf-8") as f: j = json.load(f)
        if isinstance(j, dict) and j.get("ver") == ver: return j
    except Exception: pass
    return {"ver": ver, "ok": {}, "bad": {}}

def _vs_save(j):
    try:
        os.makedirs(os.path.dirname(REAL_VSYNC_F), exist_ok=True); tmp = REAL_VSYNC_F + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(j, f, ensure_ascii=False)
        os.replace(tmp, REAL_VSYNC_F)
    except Exception as e: print("[máy thật] ⚠ nhịp quét: không ghi được sổ:", str(e)[:120], flush=True)

def _vs_free(d, sr=None):
    """Đọc thẳng web: máy còn rảnh không, hoặc máy đang thuê còn đúng phone_id cũ và không ai xem. Đọc lỗi / vừa có khách / có người xem → False."""
    try:
        r = sb("GET", f"real_devices?id=eq.{urllib.parse.quote(str(d['id']), safe='')}&select=status,phone_id") or []
        if not r: return False
        row = r[0]
        if not row.get("phone_id") and row.get("status") in ("new", "ready", "maint"):
            return True
        if d.get("status") == "rented" and d.get("phone_id") and row.get("status") == "rented" and row.get("phone_id") == d.get("phone_id"):
            s = sr or d.get("serial") or d.get("id")
            vfn = globals().get("_real_viewed")
            return not (vfn(s) if callable(vfn) else False)
        return False
    except Exception: return False

def _vs_publish(d, sr, v):
    """Gộp kết quả vào real_devices.info.vsync (giữ nguyên khoá khác) để admin xem từ xa. Không đổi thì không ghi lại."""
    key = json.dumps({k: v.get(k) for k in ("state", "ver", "lcd", "log")}, ensure_ascii=False)
    if _vs["pub"].get(sr) == key: return
    try:
        rows = sb("GET", f"real_devices?id=eq.{urllib.parse.quote(str(d['id']), safe='')}&select=info") or []
        cur = rows[0].get("info") if rows else None
        cur = json.loads(cur) if isinstance(cur, str) and cur.strip() else cur
        cur = dict(cur) if isinstance(cur, dict) else {}
        cur["vsync"] = v
        _real_set(d["id"], {"info": json.dumps(cur, ensure_ascii=False)}); _vs["pub"][sr] = key
        _rl.setdefault("vsync_mem", {})[sr] = v
    except Exception as e: print(f"[máy thật] {sr}: nhịp quét: chưa ghi được lên web: {str(e)[:120]}", flush=True)

def real_vsync_due(sr):
    return REAL_VSYNC and time.time() >= _vs["due"].get(sr, 0)

def _vs_has_ok():
    """Đã có ít nhất 1 bo đạt bản VSYNC_VER hiện tại chưa (máy khách không bao giờ là bo thử đầu tiên)."""
    try:
        import realvsync as V
        return bool(_vs_load(V.VSYNC_VER).get("ok"))
    except Exception: return False

def real_vsync_fix(d, sr):
    """1 lượt kiểm / cài nhịp quét cho 1 bo rảnh (hoặc bo đang thuê lúc không ai xem và đã có bo khác đạt). Không bao giờ ném lỗi. Trả kết quả realvsync.ensure hoặc {"state": lý do chưa làm}."""
    if not REAL_VSYNC or not isinstance(d, dict) or d.get("status") not in ("new", "ready", "maint", "rented"): return None
    rented = bool(d.get("phone_id") or d.get("status") == "rented")
    vfn = globals().get("_real_viewed")
    if rented:
        if d.get("status") != "rented" or not d.get("phone_id"): return None
        if callable(vfn) and vfn(sr):
            _vs["due"][sr] = time.time() + 120
            return None
    try:
        import realvsync as V
        with _vs["lock"]:
            j = _vs_load(V.VSYNC_VER)
            if rented and not (j.get("ok") or {}):
                _vs["due"][sr] = time.time() + 600
                return None
            g = vs_gate(j, _vs["live"], sr, time.time())
            if g == "di": _vs["live"].add(sr)
        if g != "di":
            _vs["due"][sr] = time.time() + {"cho": 60, "hong": 1800}.get(g, 3600)
            if g == "dung" and _vs["told"] != V.VSYNC_VER:
                _vs["told"] = V.VSYNC_VER
                print(f"[máy thật] ⛔ nhịp quét 60 Hz ({V.VSYNC_VER}): 2 bo thử đều không nhận → dừng, không làm bo nào nữa", flush=True)
                notify(f"⛔ <b>{NODE_ID}</b>: bản chữa trễ máy thật ({V.VSYNC_VER}) không ăn trên 2 bo thử → đã tự gỡ và dừng.")
            return {"state": g}
        try:
            if not _vs_free(d, sr):
                _vs["due"][sr] = time.time() + (120 if (rented and callable(vfn) and vfn(sr)) else 600)
                return {"state": "co_khach"}
            def sh(cmd, timeout=30):
                c, o, e = real_adb(sr, "shell", cmd, timeout=timeout); return c, (o or "") + (e or "")
            def push(a, b): return real_adb(sr, "push", a, b, timeout=90)
            first = not j["ok"]
            r = V.ensure(sh, push, live=lambda: _vs_free(d, sr), log=lambda m: print(f"[máy thật] {sr}: {m}", flush=True))
            st, s = r.get("state"), r.get("st") or {}
            v = {"state": st, "ver": V.VSYNC_VER, "lcd": str(s.get("lcd") or ""), "ts": now().isoformat()}
            if st in ("chua_nhan_nhip", "khong_chay"):
                v["log"] = V.tail(sh); v["undo"] = bool(V.undo(sh))
            with _vs["lock"]:
                j = vs_note(_vs_load(V.VSYNC_VER), sr, r, time.time()); _vs_save(j)
            _vs["due"][sr] = time.time() + (3600 if st in ("da_bat", "muot", "dang_muot", "khong_can") else 1800 if st in ("chua_nhan_nhip", "khong_chay") else 600)
            if not r.get("ok"): print(f"[máy thật] ⚠ {sr}: nhịp quét 60 Hz chưa bật được ({st})" + (f" · đã gỡ: {v.get('undo')} · {v.get('log')}" if "log" in v else " — 10 phút nữa thử lại"), flush=True)
            if first and j["ok"]: print(f"[máy thật] ✅ nhịp quét 60 Hz: bo thử {sr} đạt → làm tiếp các bo còn lại, {REAL_VSYNC_N} bo / lúc", flush=True)
            _vs_publish(d, sr, v)
            return r
        finally:
            with _vs["lock"]: _vs["live"].discard(sr)
    except Exception as e:
        _vs["due"][sr] = time.time() + 600
        print(f"[máy thật] ⚠ {sr}: nhịp quét 60 Hz: {str(e)[:160]}", flush=True); return None

REAL_ADBWD_N = 5
_aw = {"lock": threading.Lock(), "live": set(), "due": {}, "pub": {}, "via": {}}

def _aw_publish(d, sr, v):
    """Gộp kết quả vào real_devices.info.adbwd (giữ nguyên khoá khác). Không đổi thì không ghi lại."""
    key = json.dumps({k: v.get(k) for k in ("state", "ver", "restarts", "backup", "backups", "probe")}, ensure_ascii=False)
    if _aw["pub"].get(sr) == key: return
    try:
        rows = sb("GET", f"real_devices?id=eq.{urllib.parse.quote(str(d['id']), safe='')}&select=info") or []
        cur = rows[0].get("info") if rows else None
        cur = json.loads(cur) if isinstance(cur, str) and cur.strip() else cur
        cur = dict(cur) if isinstance(cur, dict) else {}
        cur["adbwd"] = v
        _real_set(d["id"], {"info": json.dumps(cur, ensure_ascii=False)}); _aw["pub"][sr] = key
        _rl.setdefault("adbwd_mem", {})[sr] = v
    except Exception as e: print(f"[máy thật] {sr}: adbwd: chưa ghi được lên web: {str(e)[:120]}", flush=True)

def real_adbwd_note_via(sr, via, rented=False, t_now=None):
    """21/12r5 · #39/#41: khi bo đổi đường nối (usb ↔ lan) đặt lịch kiểm lại adbwd sau 90s (mỗi lần đổi 1 lần, không đụng máy đang thuê)."""
    v = "lan" if via == "lan" else ("usb" if via else "")
    if not v: return False
    prev = _aw["via"].get(sr)
    _aw["via"][sr] = v
    if prev and prev != v and not rented and REAL_ADBWD:
        _aw["due"][sr] = (time.time() if t_now is None else t_now) + 90
        return True
    return False

def real_adbwd_due(sr):
    return REAL_ADBWD and time.time() >= _aw["due"].get(sr, 0)

def real_adbwd_fix(d, sr):
    """1 lượt kiểm / cài canh adbd treo (realadbwd) cho 1 bo rảnh. Không bao giờ ném lỗi. Không đụng máy đang thuê."""
    if not REAL_ADBWD or not isinstance(d, dict) or d.get("phone_id") or d.get("status") not in ("new", "ready", "maint"): return None
    try:
        import realadbwd as W
        with _aw["lock"]:
            if sr in _aw["live"] or len(_aw["live"]) >= REAL_ADBWD_N:
                _aw["due"][sr] = time.time() + 30
                return {"state": "cho"}
            _aw["live"].add(sr)
        try:
            if not _vs_free(d):
                _aw["due"][sr] = time.time() + 300; return {"state": "co_khach"}
            def sh(cmd, timeout=30):
                c, o, e = real_adb(sr, "shell", cmd, timeout=timeout); return c, (o or "") + (e or "")
            def push(a, b): return real_adb(sr, "push", a, b, timeout=90)
            r = W.ensure(sh, push, live=lambda: _vs_free(d), log=lambda m: print(f"[máy thật] {sr}: {m}", flush=True))
            st, s = r.get("state"), r.get("st") or {}
            gap = 3600 if st in ("dang_chay", "da_bat", "dang_du_phong") else 21600 if st == "chua_root" else 300
            _aw["due"][sr] = time.time() + gap
            rst_n, bk_n = int(s.get("restarts") or 0), int(s.get("backups") or 0)
            v = {"state": st, "ver": str(s.get("ver") or (W.ADBWD_VER if st in ("dang_chay", "da_bat") else "")),
                 "restarts": rst_n, "backup": bool(s.get("backup")), "backups": bk_n, "ts": now().isoformat()}
            if (rst_n > 0 or bk_n > 0) and s.get("log"):
                v["log"] = str(s.get("log"))[-4000:]
            pb = s.get("probe") or ((_rl.get("adbwd_mem") or {}).get(sr) or {}).get("probe")
            if pb: v["probe"] = pb
            _aw_publish(d, sr, v)
            return r
        finally:
            with _aw["lock"]: _aw["live"].discard(sr)
    except Exception as e:
        _aw["due"][sr] = time.time() + 300
        print(f"[máy thật] ⚠ {sr}: adbwd: {str(e)[:160]}", flush=True); return None

# 21/12r8 · #48 #49: ROM gốc S9+ có WebView 81 (32-bit) → game chạy web hết bộ nhớ / đen màn → tự lấy gói mới từ máy trống / admin
#   vào kho (HOME/web-kho) rồi nâng cấp WebView + Chrome (realweb.py).
#   · Máy khách đang thuê: đang có người xem (hoặc vừa xem trong 5 phút) → KHÔNG gửi lệnh nào; app đang mở → chờ. KHÔNG lấy gói từ máy khách.
#   · Thử 1 bo trước, đạt rồi mở tối đa REAL_WEB_N (4) bo cùng lúc; 2 bo khác nhau hỏng mà chưa bo nào đạt → dừng + notify. Mất kết nối / có khách ≠ hỏng.
REAL_WEB_F = os.path.join(HOME, "logs", "real-web.json")
REAL_WEB_DIR = os.path.join(HOME, "web-kho")
REAL_WEB_N = 4
REAL_WEB_BAD_S = 6 * 3600
_wb = {"lock": threading.Lock(), "hlock": threading.Lock(), "live": set(), "due": {}, "pub": {}, "told": ""}

def wb_gate(j, live, sr, now_ts):
    """Hàm thuần: bo `sr` có được nâng WebView lúc này không → di · cho · hong (6 giờ sau thử lại, tối đa 3 lần) · dung (2 bo khác nhau hỏng, 0 đạt)."""
    ok, bad = (j or {}).get("ok") or {}, (j or {}).get("bad") or {}
    if not ok and len(bad) >= 2: return "dung"
    b = bad.get(sr)
    if b and (int(b.get("n") or 1) >= 3 or now_ts - float(b.get("ts") or 0) < REAL_WEB_BAD_S): return "hong"
    return "cho" if len(set(live) - {sr}) >= (REAL_WEB_N if ok else 1) else "di"

def wb_note(j, sr, r, now_ts):
    """Hàm thuần: ghi kết quả 1 lượt nâng WebView vào sổ. Mất kết nối / có khách KHÔNG tính là hỏng."""
    j = {"ver": (j or {}).get("ver") or "", "ok": dict((j or {}).get("ok") or {}), "bad": dict((j or {}).get("bad") or {})}
    st = (r or {}).get("state")
    if (r or {}).get("ok") and st == "da_nang":
        j["ok"][sr] = int(now_ts); j["bad"].pop(sr, None)
    elif st in ("loi_cai", "webview_hong"):
        j["ok"].pop(sr, None); j["bad"][sr] = {"state": st, "ts": int(now_ts), "n": int((j["bad"].get(sr) or {}).get("n") or 0) + 1}
    return j

def _wb_ver_key(ver, store):
    st = store or {}
    wb = int((st.get("com.google.android.webview") or {}).get("build") or 0)
    cb = int((st.get("com.android.chrome") or {}).get("build") or 0)
    return f"{ver}:{wb}:{cb}"

def _wb_load(ver):
    try:
        with open(REAL_WEB_F, encoding="utf-8") as f: j = json.load(f)
        if isinstance(j, dict) and j.get("ver") == ver: return j
    except Exception: pass
    return {"ver": ver, "ok": {}, "bad": {}}

def _wb_save(j):
    try:
        os.makedirs(os.path.dirname(REAL_WEB_F), exist_ok=True); tmp = REAL_WEB_F + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(j, f, ensure_ascii=False)
        os.replace(tmp, REAL_WEB_F)
    except Exception as e: print("[máy thật] ⚠ webview: không ghi được sổ:", str(e)[:120], flush=True)

def _wb_info(state, inst=None, res=None, store=None, why=""):
    pk = (inst or {}).get("pk") or {}
    rv = (res or {}).get("ver") or {}
    done = set((res or {}).get("done") or ())
    wv_p, ch_p = "com.google.android.webview", "com.android.chrome"
    wv_i, ch_i = pk.get(wv_p) or {}, pk.get(ch_p) or {}
    st_wv, st_ch = (store or {}).get(wv_p) or {}, (store or {}).get(ch_p) or {}
    wv_v = str(rv.get(wv_p) or rv.get("webview") or (st_wv.get("ver") if wv_p in done else "") or wv_i.get("ver") or (wv_i.get("build") or ""))
    ch_v = str(rv.get(ch_p) or rv.get("chrome") or (st_ch.get("ver") if ch_p in done else "") or ch_i.get("ver") or (ch_i.get("build") or ""))
    build = int((st_wv.get("build") if (wv_p in done and st_wv.get("build")) else wv_i.get("build")) or 0)
    return {"state": str(state or ""), "ver": {"webview": wv_v, "chrome": ch_v},
            "build": build, "why": str(why or (res or {}).get("why") or "")[:200], "ts": now().isoformat()}

def _wb_publish(d, sr, v):
    """Gộp kết quả vào real_devices.info.web (giữ nguyên khoá khác). Không đổi thì không ghi lại."""
    key = json.dumps({k: v.get(k) for k in ("state", "ver", "build", "why")}, ensure_ascii=False, sort_keys=True)
    if _wb["pub"].get(sr) == key: return
    try:
        rows = sb("GET", f"real_devices?id=eq.{urllib.parse.quote(str(d['id']), safe='')}&select=info") or []
        cur = rows[0].get("info") if rows else None
        cur = json.loads(cur) if isinstance(cur, str) and cur.strip() else cur
        cur = dict(cur) if isinstance(cur, dict) else {}
        cur["web"] = v
        _real_set(d["id"], {"info": json.dumps(cur, ensure_ascii=False)}); _wb["pub"][sr] = key
        _rl.setdefault("web_mem", {})[sr] = v
    except Exception as e: print(f"[máy thật] {sr}: webview: chưa ghi được lên web: {str(e)[:120]}", flush=True)

def real_web_due(sr):
    return REAL_WEB and time.time() >= _wb["due"].get(sr, 0)

def real_web_fix(d, sr, force=False):
    """1 lượt lấy kho / nâng cấp WebView + Chrome cho 1 bo (trống hoặc đang thuê lúc rảnh). Không bao giờ ném lỗi."""
    if not REAL_WEB or not isinstance(d, dict) or d.get("status") not in ("new", "ready", "maint", "rented"): return None
    try:
        rented = bool(d.get("phone_id") or d.get("status") == "rented")
        admin_rent = bool(rented and _real_admin_rent(d))
        if rented and not admin_rent and _real_viewed(sr):
            _wb["due"][sr] = time.time() + 300
            return {"ok": False, "state": "cho_khach_roi"}
        import realweb as RW
        def sh(cmd, timeout=30):
            c, o, e = real_adb(sr, "shell", cmd, timeout=timeout); return c, (o or "") + (e or "")
        def pull(remote, local, timeout=600):
            c, o, e = real_adb(sr, "pull", remote, local, timeout=timeout); return c, (o or "") + (e or "")
        def install(files, timeout=600):
            fs = list(files or ())
            if not fs: return 1, "no files"
            if len(fs) > 1: c, o, e = real_adb(sr, "install-multiple", "-r", *fs, timeout=timeout)
            else: c, o, e = real_adb(sr, "install", "-r", *fs, timeout=timeout)
            return c, (o or "") + (e or "")
        inst = RW.installed(sh)
        if not isinstance(inst, dict) or not inst.get("read"):
            _wb["due"][sr] = time.time() + 300; return {"ok": False, "state": "mat_ket_noi"}
        sdk, abi, pk = int(inst.get("sdk") or 0), str(inst.get("abi") or ""), inst.get("pk") or {}
        store = RW.store_get(REAL_WEB_DIR, sdk, abi) or {}
        pkgs_all = getattr(RW, "PKGS", ("com.google.android.webview", "com.android.chrome"))
        b_bad = int(getattr(RW, "BUILD_BAD", 5615))
        b_gap = int(getattr(RW, "BUILD_GAP", 300))
        if (not rented) or admin_rent:
            want_now = any(int((pk.get(p) or {}).get("build") or 0) >= b_bad and p not in store for p in pkgs_all)
            want_upd = any(int((pk.get(p) or {}).get("build") or 0) >= b_bad and p in store
                           and int((pk.get(p) or {}).get("build") or 0) >= int((store.get(p) or {}).get("build") or 0) + b_gap
                           for p in pkgs_all)
            if (want_now or (want_upd and not _real_viewed(sr))) and _wb["hlock"].acquire(blocking=False):
                try:
                    hr = RW.harvest(sh, pull, REAL_WEB_DIR, inst, log=lambda m: print(f"[máy thật] {sr}: {m}", flush=True)) or {}
                    if "da_lay" in hr.values():
                        store = RW.store_get(REAL_WEB_DIR, sdk, abi) or {}
                        with _wb["lock"]:
                            for _k in list(_wb["due"]): _wb["due"][_k] = 0
                        print(f"[máy thật] 📦 {sr}: đã lấy gói WebView/Chrome mới vào kho → đặt lại lịch kiểm toàn dàn", flush=True)
                finally:
                    _wb["hlock"].release()
        pkgs = RW.need(inst, store, rented)
        if not pkgs:
            has_old = any(p in pk and int((pk.get(p) or {}).get("build") or 0) < b_bad
                          and int((store.get(p) or {}).get("build") or 0) < b_bad for p in pkgs_all)
            st_done = "chua_co_goi" if has_old else "moi_san"
            _wb["due"][sr] = time.time() + (300 if has_old else 3600)
            _wb_publish(d, sr, _wb_info(st_done, inst, store=store))
            return {"ok": not has_old, "state": st_done}
        if rented:
            if _real_viewed(sr) or (not force and not RW.idle_ok(sh)):
                _wb["due"][sr] = time.time() + 300
                _wb_publish(d, sr, _wb_info("cho_khach_roi", inst, store=store))
                return {"ok": False, "state": "cho_khach_roi"}
            live = lambda: not _real_viewed(sr, grace=60)
        else:
            if _real_viewed(sr):
                _wb["due"][sr] = time.time() + 300
                return {"ok": False, "state": "cho_khach_roi"}
            if not _vs_free(d):
                _wb["due"][sr] = time.time() + 300
                return {"ok": False, "state": "co_khach"}
            live = lambda: _vs_free(d) and not _real_viewed(sr)
        skey = _wb_ver_key(getattr(RW, "REALWEB_VER", ""), store)
        with _wb["lock"]:
            j = _wb_load(skey); g = wb_gate(j, _wb["live"], sr, time.time())
            if g == "di": _wb["live"].add(sr)
        if g != "di":
            _wb["due"][sr] = time.time() + {"cho": 60, "hong": 1800}.get(g, 3600)
            if g == "dung" and _wb["told"] != skey:
                _wb["told"] = skey
                print(f"[máy thật] ⛔ WebView ({skey}): 2 bo thử đều hỏng → dừng, không làm bo nào nữa", flush=True)
                notify(f"⛔ <b>{NODE_ID}</b>: cập nhật WebView máy thật ({skey}) hỏng trên 2 bo thử → đã dừng.")
            return {"state": g}
        try:
            first = not j["ok"]
            r = RW.apply(sh, install, REAL_WEB_DIR, inst, pkgs, live=live, log=lambda m: print(f"[máy thật] {sr}: {m}", flush=True)) or {}
            st = str(r.get("state") or "")
            with _wb["lock"]:
                j2 = wb_note(_wb_load(skey), sr, r, time.time()); _wb_save(j2)
            _wb["due"][sr] = time.time() + (3600 if st in ("da_nang", "moi_san") else 1800 if st in ("loi_cai", "webview_hong") else 300)
            if first and j2["ok"]:
                print(f"[máy thật] ✅ WebView ({skey}): bo thử {sr} đạt → làm tiếp các bo còn lại, {REAL_WEB_N} bo / lúc", flush=True)
            if not j2["ok"] and len(j2["bad"]) >= 2 and _wb["told"] != skey:
                _wb["told"] = skey
                print(f"[máy thật] ⛔ WebView ({skey}): 2 bo thử đều hỏng → dừng, không làm bo nào nữa", flush=True)
                notify(f"⛔ <b>{NODE_ID}</b>: cập nhật WebView máy thật ({skey}) hỏng trên 2 bo thử → đã dừng.")
            if not r.get("ok") and st not in ("co_khach", "mat_ket_noi"):
                print(f"[máy thật] ⚠ {sr}: WebView chưa nâng được ({st})" + (f" · {r.get('why')}" if r.get("why") else ""), flush=True)
            _wb_publish(d, sr, _wb_info(st, inst, r, store=store))
            return r
        finally:
            with _wb["lock"]: _wb["live"].discard(sr)
    except Exception as e:
        _wb["due"][sr] = time.time() + 300
        print(f"[máy thật] ⚠ {sr}: webview: {str(e)[:160]}", flush=True); return None

_REAL_ADM = {}
def _real_admin_rent(d):
    """08/12 (Claude): máy đang thuê mà người thuê là ADMIN (chủ shop thuê thử) → vẫn được tự root / tự làm việc cần làm.
    Khách thật → KHÔNG đụng. Đọc lỗi → coi như khách thật (an toàn). Nhớ 10 phút."""
    pid = (d or {}).get("phone_id")
    if not pid:
        return False
    hit = _REAL_ADM.get(pid)
    if hit and time.time() - hit[1] < 600:
        return hit[0]
    ok = False
    try:
        ph = (sb("GET", f"cloud_phones?id=eq.{urllib.parse.quote(str(pid), safe='')}&select=user_id") or [{}])[0]
        uid = ph.get("user_id")
        if uid:
            pr = (sb("GET", f"profiles?id=eq.{urllib.parse.quote(str(uid), safe='')}&select=role") or [{}])[0]
            ok = pr.get("role") == "admin"
    except Exception as e:
        print("   máy thật: lỗi đọc người thuê:", e)
        ok = False
    _REAL_ADM[pid] = (ok, time.time())
    return ok

def _real_publish_check(d, sr):
    """08/12 (Claude): kiểm máy (root / Magisk / màn chính / pin / OEM / ROM) → realphone.device_checklist → ghi real_devices.info (JSON)
    để web admin › 📱 Máy thật hiện « còn thiếu gì + cách làm ». Chỉ ghi khi đổi (hoặc 30 phút / lần)."""
    if not (realphone and hasattr(realphone, "device_checklist")):
        return
    dv = real_devobj(sr)
    seen_one = real_list().get(sr) or {}
    model = seen_one.get("model") or ""
    adb_via = seen_one.get("via") or "usb"
    adb_lan_ip = seen_one.get("ip") or ""
    net_info = {"net_via": "none", "eth0": "", "wlan0": "", "route_dev": ""}
    _rlm = globals().get("reallan")
    if _rlm is not None and hasattr(_rlm, "probe_phone_net"):
        try:
            def _adb_net(a, timeout=8):
                c, o, e, _ = _run_tf(["adb", *a], timeout)
                return c, (o or "") + (e or "")
            tgt_net = seen_one.get("target") or sr
            net_info = _rlm.probe_phone_net(tgt_net, run_fn=_adb_net)
        except Exception:
            pass
    rs = dv.root_state()
    try: home = dv._get_home()
    except Exception: home = ""
    try: oem = (real_adb(sr, "shell", "getprop sys.oem_unlock_allowed", timeout=10)[1] or "").strip()
    except Exception: oem = ""
    bat = (_real["bat"].get(sr) or (None, 0))[0]
    rented_by = None
    if d.get("phone_id"):
        rented_by = "admin" if _real_admin_rent(d) else "customer"
    rt_ok = _romtool_ok()
    rom_dir = ROM_REPO or (os.path.join(ROMTOOL_DIR, "kho-rom") if ROMTOOL_DIR else "")
    rom_ok = realphone.rom_present([x for x in (ROM_REPO, ROMTOOL_DIR) if x], model) if (rt_ok and hasattr(realphone, "rom_present")) else None
    if rom_ok is False and _rom_autoimport(model, sr):              # 08/12f: chủ đã tải zip ROM về → tự nhập kho, tự root ngay lượt sau
        rom_ok = True
        _rl.setdefault("root_chk", {}).pop(sr, None); _rl.setdefault("root_try", {}).pop(sr, None)
    b = _rbase_get(sr)
    ist = {}
    try:
        if hasattr(dv, "integrity_status"):
            _ist = dv.integrity_status()
            if isinstance(_ist, dict):
                ist = _ist
    except Exception:
        ist = {}
    _pif_iss = ist.get("issues") if isinstance(ist.get("issues"), (list, tuple)) else []
    st = {"usb_state": "device", "model": model, "rooted": rs == "root", "magisk": rs in ("root", "magisk_no_root"), "home": home,
          "battery": bat, "rented_by": rented_by, "in_kho": True, "has_baseline": bool(b.get("baseline")), "oem_unlock": oem,
          "romtool_ok": rt_ok, "rom_ok": rom_ok, "rom_dir": rom_dir}
    c = realphone.device_checklist(st)
    _bx = (_real.get("box_by_sr") or {}).get(sr) or {}
    _blkh = (_rl.get("blocked_hist") or {}).get(sr) or []
    _prev_cert = (_rl.get("cert_cache") or {}).get(sr)
    _prev_info_obj = {}
    try:
        _old_inf = d.get("info")
        _prev_info_obj = json.loads(_old_inf) if isinstance(_old_inf, str) and _old_inf.strip() else (_old_inf if isinstance(_old_inf, dict) else {})
        if not isinstance(_prev_info_obj, dict):
            _prev_info_obj = {}
    except Exception:
        _prev_info_obj = {}
    if not isinstance(_prev_cert, dict) and isinstance(_prev_info_obj.get("cert"), dict):
        _prev_cert = _prev_info_obj["cert"]
    # 17/12r4 · #214: Chẩn đoán chỉ đọc giữ cổng ADB LAN lúc máy mới cắm (cache theo serial) → ghi info.adb_persist
    _lp_cache = _rl.setdefault("lan_persist_cache", {})
    if sr not in _lp_cache:
        try:
            import realtools as _rt_lp
            if hasattr(_rt_lp, "real_lan_persist_diag"):
                _lp_sh = lambda c, t=15: real_adb(sr, "shell", c, timeout=t)[1]
                _lp_res = _rt_lp.real_lan_persist_diag(_lp_sh)
                # 17/12r4 · #217: bo LAN chưa giữ cổng ADB qua khởi động → tự đặt persist.adb.tcp.port 1 lần rồi đọc lại
                if (isinstance(_lp_res, dict) and not _lp_res.get("persist") and adb_via == "lan"
                        and reallan is not None and hasattr(reallan, "try_persist_lan_adb")):
                    try:
                        reallan.try_persist_lan_adb(_lp_sh, port=int(net_info.get("adb_tcp_port") or 5555))
                        _lp_res = _rt_lp.real_lan_persist_diag(_lp_sh)
                    except Exception:
                        pass
                if isinstance(_lp_res, dict):
                    _lp_cache[sr] = _lp_res
        except Exception:
            pass
    _lp_diag = _lp_cache.get(sr)
    _adb_persist_val = ("ok" if _lp_diag.get("persist") else "no") if isinstance(_lp_diag, dict) else _prev_info_obj.get("adb_persist")
    _adb_persist_why = str(_lp_diag.get("why") or "") if isinstance(_lp_diag, dict) else str(_prev_info_obj.get("adb_persist_why") or "")
    info = {"v": 1, "node": NODE_ID, "model": model, "root": rs, "home": home, "bat": bat, "oem": oem, "rented_by": rented_by,
            "via": adb_via, "lan_ip": adb_lan_ip, "net_via": net_info.get("net_via") or "none",
            "eth0": net_info.get("eth0") or "", "eth_if": net_info.get("eth_if") or "", "wlan0": net_info.get("wlan0") or "",
            "adb_tcp_port": int(net_info.get("adb_tcp_port") or 0) or (int(seen_one.get("port") or 5555) if adb_via in ("lan", "usb+lan") else 0), "usb_state": net_info.get("usb_state") or "",
            "hw_board": net_info.get("hw_board") or "", "hw_bootloader": net_info.get("hw_bootloader") or "",
            "box": _bx.get("box") or "", "slot": _bx.get("slot"), "slot_state": _bx.get("slot_state") or "", "slot_src": _bx.get("src") or "",
            "blocked": list(_blkh)[-5:],
            "pif_ok": bool(ist.get("ok")) if ist else None,
            "pif_ver": str(ist.get("pif_ver") or ""),
            "zygisk": bool(ist.get("zygisk")),
            "za": bool(ist.get("zygisk_assistant")),
            "spoofed_rom": bool(ist.get("spoofed_rom")),
            "real_hw_model": str(ist.get("real_hw_model") or ""),
            "chip_family": str(ist.get("chip_family") or ""),
            "vb": str(ist.get("verified_boot") or ""),
            "dbg": str(ist.get("debuggable") or ""),
            "pif_issues": list(_pif_iss)[:3],
            "miss": c["miss"], "ok": c["ok"], "done": c["done"]}
    if _adb_persist_val in ("ok", "no"):
        info["adb_persist"] = _adb_persist_val
        if _adb_persist_why:
            info["adb_persist_why"] = _adb_persist_why
    if (_rl.get("ao_on") or {}).get(sr):
        info["adb_off"] = True
        _aoro_map = _rl.get("ao_ro") or {}
        if sr in _aoro_map and isinstance(_aoro_map[sr], list):
            _aoro = _aoro_map[sr]
            info["adb_sach"] = not _aoro
            if _aoro:
                info["adb_ro"] = ", ".join(str(x) for x in _aoro)[:160]
    if _prev_info_obj.get("need_replug"):
        info["need_replug"] = True
        if _prev_info_obj.get("need_replug_at"):
            info["need_replug_at"] = _prev_info_obj["need_replug_at"]
    if isinstance(_prev_cert, dict):
        info["cert"] = _prev_cert
    _gsf_c = (_rl.get("gsf_cache") or {}).get(sr)
    if isinstance(_gsf_c, tuple) and _gsf_c[0]:
        info["gsf"] = _gsf_c[0]
        if _gsf_c[1]:
            info["gsf_at"] = _gsf_c[1]
    elif _prev_info_obj.get("gsf"):
        info["gsf"] = str(_prev_info_obj["gsf"])
        if _prev_info_obj.get("gsf_at"):
            info["gsf_at"] = _prev_info_obj["gsf_at"]
    _sec_h = (_rl.get("sec_hist") or {}).get(sr)
    if isinstance(_sec_h, list) and _sec_h:
        info["sec"] = list(_sec_h)[-10:]
    elif isinstance(_prev_info_obj.get("sec"), list) and _prev_info_obj["sec"]:
        info["sec"] = list(_prev_info_obj["sec"])[-10:]
    _gfix_m = (_rl.get("gfix_mem") or {}).get(sr)            # 17/12r16: giữ tiến độ tự làm mới CH Play (mất khoá này = làm mới lặp lại mãi)
    if isinstance(_gfix_m, dict) and _gfix_m:
        info["gfix"] = dict(_gfix_m)
    elif isinstance(_prev_info_obj.get("gfix"), dict):
        info["gfix"] = dict(_prev_info_obj["gfix"])
    _vsm = (_rl.get("vsync_mem") or {}).get(sr) or _prev_info_obj.get("vsync")       # 21/12r1: giữ kết quả nhịp quét 60 Hz
    if isinstance(_vsm, dict): info["vsync"] = dict(_vsm)
    _awm = (_rl.get("adbwd_mem") or {}).get(sr) or _prev_info_obj.get("adbwd")       # 21/12r4: giữ kết quả canh adbd treo
    if isinstance(_awm, dict): info["adbwd"] = dict(_awm)
    _wbm = (_rl.get("web_mem") or {}).get(sr) or _prev_info_obj.get("web")           # 21/12r8: giữ kết quả cập nhật WebView / Chrome
    if isinstance(_wbm, dict): info["web"] = dict(_wbm)
    _pwm = (_rl.get("power_mem") or {}).get(sr) or _prev_info_obj.get("power")       # 21/12r9: giữ trạng thái nguồn / sụt áp bo không pin
    if isinstance(_pwm, dict): info["power"] = dict(_pwm)
    if isinstance(_prev_info_obj.get("romtool"), dict):        # 18/12 #310: giữ báo cáo ROM Tool do công cụ Cài máy thật gửi (xem từ xa bo kẹt ở đâu)
        info["romtool"] = dict(_prev_info_obj["romtool"])
    # 18/12 · Gợi ý ROM gốc cần nạp (CHỈ HIỆN, KHÔNG TỰ CHẠY)
    try:
        import realtools as _rt_sf
        if hasattr(_rt_sf, "suggest_stock_firmware"):
            _sf_in = {
                "product_name": (_prev_info_obj.get("stock_fw") or {}).get("product_name") or "",
                "hw_board": info.get("hw_board") or "",
                "chip_family": info.get("chip_family") or "",
                "real_hw_model": info.get("real_hw_model") or "",
                "bootloader": info.get("hw_bootloader") or "",
                "model": info.get("model") or "",
            }
            info["stock_fw"] = _rt_sf.suggest_stock_firmware(_sf_in)
    except Exception:
        if isinstance(_prev_info_obj.get("stock_fw"), dict):
            info["stock_fw"] = dict(_prev_info_obj["stock_fw"])
    # 27/12r1 · #86: ngừng bán / mở bán lại theo mạng (đặt TRƯỚC chỗ bỏ qua ghi trùng để lần kiểm nào cũng xét)
    if REAL_NET_HOLD:
        try:
            _nn = _rl.setdefault("nonet_n", {})
            _nn[sr] = (_nn.get(sr, 0) + 1) if (adb_via == "usb" and info.get("net_via") == "none") else 0
            _act = real_net_hold_plan(d.get("status"), d.get("phone_id"), d.get("note"), info.get("net_via"), adb_via, _nn[sr],
                                      d.get("ended_at") or "", b.get("wiped_ended_at") or "", bool(b.get("wipe_ok")))
            if _act == "hold":
                _real_set(d["id"], {"status": "maint", "note": NET_HOLD_NOTE}, "&status=eq.ready&phone_id=is.null")
                print(f"[máy thật] 🔌 {sr}: chưa có mạng (USB) → tạm ngừng bán")
                real_devs(force=True)
            elif _act == "release":
                _real_set(d["id"], {"status": "ready", "note": None}, "&status=eq.maint&phone_id=is.null")
                print(f"[máy thật] 🌐 {sr}: đã có mạng ({info.get('net_via')}) → mở bán lại")
                real_devs(force=True)
        except Exception as e:
            print(f"[máy thật] lỗi xét ngừng bán theo mạng {sr}: {e!r}")
    key = json.dumps(info, ensure_ascii=False, sort_keys=True)
    last = _rl.setdefault("chk_last", {}).get(sr)
    if last and last[0] == key and time.time() - last[1] < 1800:
        return
    info["at"] = now().isoformat()
    _real_set(d["id"], {"info": json.dumps(info, ensure_ascii=False)})
    _rl["chk_last"][sr] = (key, time.time())


# 17/12r3 · #212: Quét trạng thái chứng nhận ROM định kỳ ≥ 6 giờ (và lúc máy mới cắm), gộp vào real_devices.info.cert (không xoá khoá khác)
REAL_CERT_GAP_S = 6 * 3600


def real_merge_info_cert(old_info, cert_obj, now_iso=None):
    """Gộp cert_obj vào dict real_devices.info hiện có, GIỮ NGUYÊN mọi khoá khác (box, slot, root, via, blocked...). Trả chuỗi JSON."""
    base = {}
    if isinstance(old_info, dict):
        base = dict(old_info)
    elif isinstance(old_info, str) and old_info.strip():
        try:
            parsed = json.loads(old_info)
            if isinstance(parsed, dict):
                base = dict(parsed)
        except Exception:
            base = {}
    rec = dict(cert_obj) if isinstance(cert_obj, dict) else {"cert": "unk", "why": "", "fp": "", "spoofed_rom": False}
    rec["at"] = now_iso or now().isoformat()
    base["cert"] = rec
    return json.dumps(base, ensure_ascii=False)


def _real_cert_due(sr, d, is_rented=False, quiet_ok=True, busy=False, now_ts=None):
    """True nếu tới lượt đo chứng nhận ROM (lúc máy mới cắm hoặc ≥ 6 giờ); tôn trọng cửa sổ yên lặng / máy đang thuê."""
    if busy:
        return False
    if is_rented and not quiet_ok:
        return False
    nt = time.time() if now_ts is None else float(now_ts)
    last = _rl.setdefault("cert_t", {}).get(sr, 0)
    if last == 0:
        # Máy đang thuê đã có cert trong info.cert từ trước khi daemon khởi động lại → chờ đủ 6 giờ thay vì quét ngay giữa phiên khách
        if is_rented:
            try:
                inf = d.get("info") if isinstance(d, dict) else None
                obj = json.loads(inf) if isinstance(inf, str) and inf.strip() else (inf if isinstance(inf, dict) else {})
                if isinstance(obj.get("cert"), dict) and obj["cert"].get("cert"):
                    _rl["cert_t"][sr] = nt
                    _rl.setdefault("cert_cache", {})[sr] = obj["cert"]
                    return False
            except Exception:
                pass
        return True
    return (nt - last) >= REAL_CERT_GAP_S


def _real_cert_update(d, sr):
    """Đo real_cert_state(sh) chỉ đọc và gộp vào real_devices.info.cert (không xoá khoá khác)."""
    try:
        import realtools as _rt
    except Exception:
        return
    fn = getattr(_rt, "real_cert_state", None)
    if not callable(fn):
        return
    sh_c = lambda cmd, t=20: real_adb(sr, "shell", cmd, timeout=t)[1]
    res = fn(sh_c)
    if not isinstance(res, dict):
        return
    now_iso = now().isoformat()
    res_save = dict(res, at=now_iso)
    _rl.setdefault("cert_cache", {})[sr] = res_save
    cur_info = d.get("info")
    try:
        rows = sb("GET", f"real_devices?id=eq.{urllib.parse.quote(str(d['id']), safe='')}&select=info") or []
        if rows and isinstance(rows[0], dict) and rows[0].get("info") is not None:
            cur_info = rows[0]["info"]
    except Exception:
        pass
    merged = real_merge_info_cert(cur_info, res, now_iso=now_iso)
    # 17/12r4 · #214: Gộp luôn kết quả chẩn đoán giữ cổng ADB LAN (chỉ đọc) lúc máy mới cắm vào info.adb_persist
    lp_fn = getattr(_rt, "real_lan_persist_diag", None)
    if callable(lp_fn) and sr not in _rl.setdefault("lan_persist_cache", {}):
        try:
            lp_res = lp_fn(sh_c)
            if isinstance(lp_res, dict):
                _rl["lan_persist_cache"][sr] = lp_res
                merged = real_merge_info_lan_persist(merged, lp_res, now_iso=now_iso)
        except Exception:
            pass
    _real_set(d["id"], {"info": merged})
    d["info"] = merged


def real_merge_info_lan_persist(old_info, diag, now_iso=None):
    """17/12r4 · #214: Gộp kết quả `realtools.real_lan_persist_diag` vào `real_devices.info.adb_persist` ('ok'/'no'), giữ nguyên các khoá khác."""
    base = {}
    if isinstance(old_info, dict):
        base = dict(old_info)
    elif isinstance(old_info, str) and old_info.strip():
        try:
            parsed = json.loads(old_info)
            if isinstance(parsed, dict):
                base = dict(parsed)
        except Exception:
            base = {}
    if isinstance(diag, dict):
        base["adb_persist"] = "ok" if diag.get("persist") else "no"
        if diag.get("why"):
            base["adb_persist_why"] = str(diag["why"])[:220]
    elif diag in ("ok", "no"):
        base["adb_persist"] = str(diag)
    if now_iso:
        base["adb_persist_at"] = now_iso
    return json.dumps(base, ensure_ascii=False)


# #245/#247: Báo mã GSF lên real_devices.info (tối đa 1 lần / 6 giờ / máy, hoặc ngay sau soft_wipe; gộp vào info cũ, không xoá khoá khác)
_GSF_BCAST_CMD = "am broadcast -f 0x10000020 -a vn.cloudblue.gsfid.GET -n vn.cloudblue.gsfid/.Gsf"
_GSF_BCAST_RX = re.compile(r'result=1,\s*data="(\d{6,25})"')
_GSF_Q_CMD = "content query --uri content://com.google.android.gsf.gservices --where \"name='android_id'\""
_GSF_VAL_RX = re.compile(r"value=(\d{6,25})")


def real_merge_info_gsf(old_info, gsf_val, now_iso=None):
    """#245: Gộp `gsf` và `gsf_at` vào `real_devices.info` hiện có, giữ nguyên mọi khoá khác. Trả chuỗi JSON."""
    base = {}
    if isinstance(old_info, dict):
        base = dict(old_info)
    elif isinstance(old_info, str) and old_info.strip():
        try:
            parsed = json.loads(old_info)
            if isinstance(parsed, dict):
                base = dict(parsed)
        except Exception:
            base = {}
    gv = str(gsf_val or "").strip()
    if gv and re.fullmatch(r"\d{6,25}", gv):
        base["gsf"] = gv
        base["gsf_at"] = now_iso or now().isoformat()
    return json.dumps(base, ensure_ascii=False)


def _real_gsf_due(sr, d, is_rented=False, busy=False, now_ts=None):
    """#245: True nếu tới lượt đọc mã GSF (tối đa 1 lần / 6 giờ / máy)."""
    if busy:
        return False
    nt = time.time() if now_ts is None else float(now_ts)
    last = _rl.setdefault("gsf_t", {}).get(sr, 0)
    if last == 0:
        try:
            inf = d.get("info") if isinstance(d, dict) else None
            obj = json.loads(inf) if isinstance(inf, str) and inf.strip() else (inf if isinstance(inf, dict) else {})
            if isinstance(obj, dict) and obj.get("gsf"):
                _rl.setdefault("gsf_cache", {})[sr] = (str(obj["gsf"]), str(obj.get("gsf_at") or ""))
                at_s = str(obj.get("gsf_at") or "").strip()
                if at_s:
                    try:
                        at_dt = datetime.datetime.fromisoformat(at_s.replace("Z", "+00:00"))
                        age = nt - at_dt.timestamp()
                        if 0 <= age < REAL_GSF_GAP_S:
                            _rl["gsf_t"][sr] = at_dt.timestamp()
                            return False
                    except Exception:
                        pass
        except Exception:
            pass
        return True
    return (nt - last) >= REAL_GSF_GAP_S


REAL_GSF_RETRY_S = 900


def _real_gsfid_ensure(sr):
    """#247: Cài / nâng app trợ giúp đọc GSF (vn.cloudblue.gsfid) lên máy thật nếu thiếu — dùng bản cbgsfid.apk đã khớp sha256 trên máy chủ."""
    apk = real_gsfid_apk()
    if not apk:
        return False
    dv = real_devobj(sr)
    if not hasattr(dv, "ensure_gsfid"):
        return False
    return bool(dv.ensure_gsfid(gsfid_apk=apk))


def _real_gsf_update(d, sr, gsf_hint=None):
    """#245/#247: Đọc GSF qua realphone.read_gsf (broadcast vn.cloudblue.gsfid rồi dự phòng content query) và gộp vào real_devices.info (`gsf`, `gsf_at`)."""
    gv = str(gsf_hint or "").strip()
    if not (gv and re.fullmatch(r"\d{6,25}", gv)):
        try:
            _real_gsfid_ensure(sr)                     # #247: máy đang thuê / đã chuẩn bị từ trước chưa có app trợ giúp → cài (12 KB, không biểu tượng)
        except Exception as e:
            print(f"[máy thật] 🔑 chưa cài được CloudBlue GSF Helper cho {sr}: {e!r}")
        try:
            sh_g = lambda cmd, timeout=20: real_adb(sr, "shell", cmd, timeout=timeout)[:2]
            _rp = globals().get("realphone")
            if _rp is not None and hasattr(_rp, "read_gsf"):
                gv = _rp.read_gsf(sh_g)
            else:
                _, ob = sh_g(_GSF_BCAST_CMD, 20)
                mb = _GSF_BCAST_RX.search(ob or "")
                if mb:
                    gv = mb.group(1)
                else:
                    _, oq = sh_g(_GSF_Q_CMD, 20)
                    mq = _GSF_VAL_RX.search(oq or "")
                    gv = mq.group(1) if mq else ""
        except Exception:
            gv = ""
    # chưa đọc được (app trợ giúp chưa tải về máy chủ / máy chưa checkin Google) → thử lại sau REAL_GSF_RETRY_S thay vì đợi 6 giờ
    _rl.setdefault("gsf_t", {})[sr] = time.time() if gv else time.time() - REAL_GSF_GAP_S + REAL_GSF_RETRY_S
    if not gv:
        return ""
    now_iso = now().isoformat()
    _rl.setdefault("gsf_cache", {})[sr] = (gv, now_iso)
    cur_info = d.get("info") if isinstance(d, dict) else None
    try:
        rows = sb("GET", f"real_devices?id=eq.{urllib.parse.quote(str(d['id']), safe='')}&select=info") or []
        if rows and isinstance(rows[0], dict) and rows[0].get("info") is not None:
            cur_info = rows[0]["info"]
    except Exception:
        pass
    merged = real_merge_info_gsf(cur_info, gv, now_iso=now_iso)
    try:
        _real_set(d["id"], {"info": merged})
        if isinstance(d, dict):
            d["info"] = merged
    except Exception:
        pass
    return gv


def _real_gsfreg_map(now_ts=None):
    """#245/#253: Đọc bảng real_gsf_reg (reg=true) tối đa mỗi 300s, lưu đệm vào _rl['gsfreg'] = {'t': ts, 'map': {gsf: at_iso}}."""
    ts = time.time() if now_ts is None else float(now_ts)
    cur = _rl.get("gsfreg")
    if isinstance(cur, dict) and cur.get("t") is not None and 0 <= (ts - float(cur["t"])) < REAL_GSFREG_POLL_S:
        mp = cur.get("map")
        return mp if isinstance(mp, dict) else {}
    old_map = cur.get("map") if isinstance(cur, dict) and isinstance(cur.get("map"), dict) else {}
    try:
        rows = sb("GET", "real_gsf_reg?select=gsf,reg,at&reg=eq.true") or []
        mp = {}
        if isinstance(rows, list):
            for r in rows:
                if not isinstance(r, dict) or r.get("reg") is False:
                    continue
                g = str(r.get("gsf") or "").strip()
                at_s = str(r.get("at") or "").strip()
                if g and at_s:
                    mp[g] = at_s
        _rl["gsfreg"] = {"t": ts, "map": mp}
        return mp
    except Exception as e:
        _rl["gsfreg"] = {"t": ts, "map": old_map}
        err_t = float(_rl.get("gsfreg_err_t") or 0)
        if ts - err_t >= 1800:
            _rl["gsfreg_err_t"] = ts
            print(f"[máy thật] ⚠ không đọc được real_gsf_reg: {e!r}")
        return old_map


def real_gfix_stage(info_obj, reg_at_iso, now_ts):
    """#245/#253: Hàm thuần trả số lượt tự làm mới CH Play tiếp theo (1..3), hoặc 0 nếu chưa tới giờ / đã xong."""
    if isinstance(info_obj, dict):
        obj = info_obj
    elif isinstance(info_obj, str) and info_obj.strip():
        try:
            parsed = json.loads(info_obj)
            obj = parsed if isinstance(parsed, dict) else {}
        except Exception:
            obj = {}
    else:
        obj = {}
    gsf = str(obj.get("gsf") or "").strip()
    reg_s = str(reg_at_iso or "").strip()
    if not gsf or not reg_s:
        return 0
    try:
        dt = datetime.datetime.fromisoformat(reg_s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        reg_ts = dt.timestamp()
    except Exception:
        return 0
    nt = float(now_ts)
    elapsed = nt - reg_ts
    due = 0
    for idx, sec in enumerate(REAL_GFIX_STAGES_S, start=1):
        if elapsed >= sec:
            due = idx
    if due == 0:
        return 0
    gf = obj.get("gfix")
    done_n = 0
    last_at_ts = None
    if isinstance(gf, dict) and str(gf.get("gsf") or "").strip() == gsf and str(gf.get("reg_at") or "").strip() == reg_s:
        try:
            done_n = int(gf.get("n") or 0)
        except Exception:
            done_n = 0
        at_s = str(gf.get("at") or "").strip()
        if at_s:
            try:
                adt = datetime.datetime.fromisoformat(at_s.replace("Z", "+00:00"))
                if adt.tzinfo is None:
                    adt = adt.replace(tzinfo=datetime.timezone.utc)
                last_at_ts = adt.timestamp()
            except Exception:
                last_at_ts = None
    if done_n >= len(REAL_GFIX_STAGES_S) or due <= done_n:
        return 0
    if done_n > 0 and last_at_ts is not None and (nt - last_at_ts) < 600:
        return 0
    return due


def real_merge_info_gfix(old_info, gsf, reg_at, n, now_iso=None):
    """#245/#253: Gộp `gfix` vào `real_devices.info` hiện có, giữ nguyên mọi khoá khác. Trả chuỗi JSON."""
    base = {}
    if isinstance(old_info, dict):
        base = dict(old_info)
    elif isinstance(old_info, str) and old_info.strip():
        try:
            parsed = json.loads(old_info)
            if isinstance(parsed, dict):
                base = dict(parsed)
        except Exception:
            base = {}
    base["gfix"] = {
        "gsf": str(gsf or "").strip(),
        "reg_at": str(reg_at or "").strip(),
        "n": int(n),
        "at": now_iso or now().isoformat(),
    }
    return json.dumps(base, ensure_ascii=False)


REAL_GFIX_MIN_GAP_S = 600


def _real_gfix_due_for(d, sr, now_ts=None):
    """17/12r16: (lượt, reg_at) cần chạy cho máy sr, hoặc (0, "") — ưu tiên tiến độ trong bộ nhớ (gfix_mem) và cách lần trước ≥ 600 s."""
    nt = time.time() if now_ts is None else float(now_ts)
    if nt - float((_rl.get("gfix_t") or {}).get(sr, 0) or 0) < REAL_GFIX_MIN_GAP_S:
        return 0, ""
    inf = d.get("info") if isinstance(d, dict) else None
    try:
        obj = json.loads(inf) if isinstance(inf, str) and inf.strip() else (inf if isinstance(inf, dict) else {})
    except Exception:
        obj = {}
    if not isinstance(obj, dict):
        obj = {}
    code = str(obj.get("gsf") or "").strip()
    if not code:
        return 0, ""
    reg_at = _real_gsfreg_map(nt).get(code)
    if not reg_at:
        return 0, ""
    gm = (_rl.get("gfix_mem") or {}).get(sr)
    if isinstance(gm, dict) and gm:
        obj = dict(obj, gfix=gm)
    return real_gfix_stage(obj, reg_at, nt), reg_at


def _real_gfix_run(d, sr, stage, reg_at, rented=False):
    """#245/#253/#258: Tự làm mới CH Play theo lịch 3 lượt sau khi admin tick đã đăng ký GSF."""
    if rented:
        _, out_w = real_adb(sr, "shell", "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'", timeout=15)[:2]
        if "com.android.vending" in (out_w or ""):
            return False
    cmd = "pm clear com.android.vending; am force-stop com.google.android.gms; am force-stop com.google.android.gsf"
    real_adb(sr, "shell", cmd, timeout=40)
    cur_info = d.get("info") if isinstance(d, dict) else None
    try:
        rows = sb("GET", f"real_devices?id=eq.{urllib.parse.quote(str(d['id']), safe='')}&select=info") or []
        if rows and isinstance(rows[0], dict) and rows[0].get("info") is not None:
            cur_info = rows[0]["info"]
    except Exception:
        pass
    gsf_val = ""
    for src_inf in (cur_info, d.get("info") if isinstance(d, dict) else None):
        try:
            inf_obj = json.loads(src_inf) if isinstance(src_inf, str) and src_inf.strip() else (src_inf if isinstance(src_inf, dict) else {})
            if isinstance(inf_obj, dict) and inf_obj.get("gsf"):
                gsf_val = str(inf_obj["gsf"]).strip()
                break
        except Exception:
            pass
    now_iso = now().isoformat()
    _rl.setdefault("gfix_mem", {})[sr] = {"gsf": gsf_val, "reg_at": str(reg_at or "").strip(), "n": int(stage), "at": now_iso}
    _rl.setdefault("gfix_t", {})[sr] = time.time()
    merged = real_merge_info_gfix(cur_info, gsf_val, reg_at, int(stage), now_iso)
    try:
        _real_set(d["id"], {"info": merged})
        if isinstance(d, dict):
            d["info"] = merged
    except Exception:
        pass
    lb = (d.get("label") if isinstance(d, dict) else None) or sr
    print(f"[máy thật] 🔄 tự làm mới CH Play lượt {int(stage)}/{len(REAL_GFIX_STAGES_S)} cho {lb}")
    return True


def _real_run_sec(d, sr, sh_fn, rbc, rented=False):
    """#241/#242: Chạy real_block.scan_sec, lưu logs/real-sec.jsonl và gộp 10 sự kiện gần nhất vào real_devices.info.sec."""
    _rbm = globals().get("real_block")
    if _rbm is None or not hasattr(_rbm, "scan_sec"):
        return None
    lb = (d.get("label") if isinstance(d, dict) else None) or sr
    _rl.setdefault("sec_t", {})[sr] = time.time()
    res_s = _rbm.scan_sec(
        sh_fn, cfg=rbc, serial=sr, label=lb, rented=bool(rented),
        state_path=REAL_BLOCK_STATE_F, sec_log_path=REAL_SEC_LOG_F, block_log_path=REAL_BLOCK_LOG_F,
    )
    evs = res_s.get("events") or []
    t_blk = res_s.get("tools_blocked") or []
    if t_blk:
        hist_b = _rl.setdefault("blocked_hist", {})
        hist_b[sr] = _rbm.update_blocked_history(hist_b.get(sr), t_blk, limit=5)
        pkgs_s = ", ".join(f"{x['pkg']} ({x['cat']})" for x in t_blk[:5])
        print(f"[máy thật] 🛡 {lb}: đã tạm khoá {len(t_blk)} công cụ ADB/Shizuku: {pkgs_s}")
    if evs:
        shist = _rl.setdefault("sec_hist", {})
        shist[sr] = _rbm.update_sec_history(shist.get(sr), evs, limit=10)
        cur_info = d.get("info") if isinstance(d, dict) else None
        try:
            rows = sb("GET", f"real_devices?id=eq.{urllib.parse.quote(str(d['id']), safe='')}&select=info") or []
            if rows and isinstance(rows[0], dict) and rows[0].get("info") is not None:
                cur_info = rows[0]["info"]
        except Exception:
            pass
        merged = _rbm.merge_info_sec(cur_info, evs, limit=10)
        try:
            _real_set(d["id"], {"info": merged})
            if isinstance(d, dict):
                d["info"] = merged
        except Exception:
            pass
        kinds = ", ".join(str(e.get("kind") or "") for e in evs[:5])
        print(f"[máy thật] 🛡 {lb}: bảo mật đã xử lý {len(evs)} sự kiện ({kinds})")
    return res_s


# ---------------------------------------------------------------------------
# 17/12r4 · #214: Luồng nhẹ `real_block_guard` canh app đang mở (~2s) & app mới cài (~20s)
# Dùng 1 phiên `adb shell` chạy vòng lặp nhẹ trên máy để KHÔNG mở tiến trình adb mỗi 2s
# và KHÔNG tranh khe adb làm giật luồng hình.
# ---------------------------------------------------------------------------
REAL_BLOCK_GUARD_POLL_S = 2
REAL_BLOCK_GUARD_PKG_EVERY = 10   # 10 × 2s = ~20s so pm list packages -3
REAL_BLOCK_GUARD_ROUNDS = 300     # 30/12r4 · #133: mỗi vòng canh sống tối đa 300 nhịp (~12 phút) rồi mở lượt mới
# 30/12r4 · #133: mỗi lần dịch vụ khởi động lại, tiến trình adb.exe cũ ở lại trên máy chủ và vẫn nghe → vòng canh cũ trên điện thoại chạy MÃI (đo S9+: 6 bản
# cùng chạy, mỗi bản ~6 % một nhân CPU, có bản 7 giờ). Nay vòng mới tắt hết vòng cũ (adb.exe cũ tự thoát theo), hết hạn thì tự dừng, mất đầu nghe cũng dừng.
_REAL_BLOCK_GUARD_SH = (
    "for p in $(pgrep -f '@@PKGS_BEGI[N]' 2>/dev/null); do [ \"$p\" = \"$$\" ] || kill $p 2>/dev/null; done; "
    "i=0; while [ $i -lt " + str(REAL_BLOCK_GUARD_ROUNDS) + " ]; do "
    "t=$(dumpsys activity activities 2>/dev/null | grep -m1 -E 'topResumedActivity|mResumedActivity'); "
    "echo \"@@TOP=$t\" || exit 0; "
    "i=$((i+1)); "
    "if [ $((i % 10)) -eq 0 ] || [ $i -eq 1 ]; then "
    "echo '@@PKGS_BEGIN'; pm list packages -3 2>/dev/null; echo '@@PKGS_END'; "
    "fi; "
    "sleep 2; "
    "done; echo '@@HET'"
)


def _real_block_guard_busy(sr):
    """True nếu máy đang bận root / wipe / prep / reboot → tạm không chạy chặn tức thì."""
    if not sr:
        return True
    if _rl.get("rooting") == sr:
        return True
    if _rl.get("busy", {}).get(sr) in ("root", "wipe", "prep", "reboot"):
        return True
    if _real_ext_busy(sr):
        return True
    return False


def _real_block_guard_handle_pkg(sr, label, pkg, go_home=True, skip_if_in_state=False):
    """Kiểm tra 1 gói bằng `real_block.guard_decide` và chặn tức thì nếu thuộc nhóm cấm."""
    _rbm = globals().get("real_block")
    if _rbm is None or not pkg or _real_block_guard_busy(sr):
        return False
    rbc = real_block_cfg()
    if not _rbm.applies_to_device(rbc, sr):
        return False
    base = (_rbase_get(sr) or {}).get("baseline")
    st_all = _rbm.load_block_state(REAL_BLOCK_STATE_F)
    st_rec = st_all.get(sr) or {}
    if skip_if_in_state and pkg.lower() in {str(k).strip().lower() for k in st_rec.keys()}:
        return False
    blk, cat, _why = _rbm.guard_decide(pkg, rbc, base, st_rec, serial=sr)
    if not blk:
        return False
    cd_map = _rl.setdefault("blk_guard_cd", {})
    cd_key = (sr, pkg.lower())
    now_t = time.time()
    if now_t - cd_map.get(cd_key, 0.0) < 3.0:
        return False
    cd_map[cd_key] = now_t
    sh_b = lambda c, t=15: real_adb(sr, "shell", c, timeout=t)[:2]
    lb = str(label or sr)
    item = _rbm.block_pkg_now(
        sh_b, pkg, cat, serial=sr, label=lb,
        state_path=REAL_BLOCK_STATE_F, log_path=REAL_BLOCK_LOG_F, go_home=go_home,
    )
    if item:
        hist = _rl.setdefault("blocked_hist", {})
        hist[sr] = _rbm.update_blocked_history(hist.get(sr), [item], limit=5)
        _rl.setdefault("chk_t", {}).pop(sr, None)
        _rl.setdefault("chk_last", {}).pop(sr, None)
        print(f"[máy thật] ⛔ {lb}: đã chặn tức thì {pkg}")
        if real_said(f"rblk_now:{sr}:{pkg}", 600):
            notify(f"⛔ <b>{NODE_ID}</b> · Máy thật <b>{lb}</b>: đã chặn tức thì <code>{pkg}</code> ({cat}).")
        return True
    return False


def real_block_guard(sr, label_ref, stop_ev):
    """17/12r4 · #214: Luồng nhẹ riêng cho từng máy thật đang online mà `real_block.applies_to_device` bật.
    Đọc từng dòng từ 1 phiên `adb shell` lâu dài (top activity ~2s, pm list -3 ~20s)."""
    _rbm = globals().get("real_block")
    if _rbm is None:
        return
    prev_pkgs = None
    last_top = ""
    while not stop_ev.is_set():
        rbc = real_block_cfg()
        if not _rbm.applies_to_device(rbc, sr):
            break
        if _real_block_guard_busy(sr):
            stop_ev.wait(3.0)
            continue
        _rlm = globals().get("reallan")
        tgt = _rlm.resolve_target(sr, globals().get("REAL_LAN_MAP_F")) if _rlm else sr
        kw = {"stdout": subprocess.PIPE, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL}
        if WIN:
            kw["creationflags"] = 0x08000000
        proc, het = None, False
        try:
            proc = subprocess.Popen(["adb", "-s", tgt, "shell", _REAL_BLOCK_GUARD_SH], **kw)
            _rl.setdefault("blk_guard_procs", {})[sr] = proc
            in_pkgs = False
            pkg_buf = []
            while not stop_ev.is_set():
                raw_ln = proc.stdout.readline() if proc.stdout else b""
                if not raw_ln:
                    break
                ln = raw_ln.decode("utf-8", "replace").strip()
                if not ln:
                    continue
                if ln == "@@HET":                                   # 30/12r4: hết hạn đều đặn → mở lượt mới ngay, không nghỉ 5 giây như khi rớt kết nối
                    het = True
                    break
                if _real_block_guard_busy(sr):
                    break
                if not _rbm.applies_to_device(real_block_cfg(), sr):
                    stop_ev.set()
                    break
                if ln.startswith("@@TOP="):
                    pkg = _rbm.parse_top_pkg(ln[6:])
                    last_top = pkg
                    if pkg:
                        _real_block_guard_handle_pkg(sr, label_ref[0], pkg, go_home=True, skip_if_in_state=False)
                elif ln == "@@PKGS_BEGIN":
                    in_pkgs = True
                    pkg_buf = []
                elif ln == "@@PKGS_END":
                    in_pkgs = False
                    cur_text = "\n".join(pkg_buf)
                    cur_list = _rbm.diff_new_pkgs([], cur_text)
                    if prev_pkgs is None:
                        # Lượt đầu: kiểm tra nhanh các gói 3rd-party chưa có trong sổ để không phải chờ 900s
                        for pk in cur_list:
                            _real_block_guard_handle_pkg(sr, label_ref[0], pk, go_home=(pk == last_top), skip_if_in_state=True)
                    else:
                        for pk in _rbm.diff_new_pkgs(prev_pkgs, cur_list):
                            _real_block_guard_handle_pkg(sr, label_ref[0], pk, go_home=(pk == last_top), skip_if_in_state=False)
                    prev_pkgs = cur_list
                elif in_pkgs:
                    pkg_buf.append(ln)
        except Exception as e:
            if not stop_ev.is_set():
                print(f"[máy thật] real_block_guard {sr} tạm ngắt: {e!r}")
        finally:
            _rl.setdefault("blk_guard_procs", {}).pop(sr, None)
            if proc is not None:
                try:
                    proc.terminate()
                    proc.wait(timeout=3)
                except Exception:
                    try: proc.kill()
                    except Exception: pass
        if not stop_ev.is_set():
            stop_ev.wait(0.2 if het else 5.0)


def _real_block_guard_sync(seen, devs):
    """17/12r4 · #214: Khởi động / dừng luồng `real_block_guard` theo danh sách máy đang `device` và cấu hình `real_block`."""
    _rbm = globals().get("real_block")
    guards = _rl.setdefault("blk_guards", {})
    if _rbm is None or not REAL_ON:
        for sr, rec in list(guards.items()):
            rec["stop"].set()
            p = _rl.get("blk_guard_procs", {}).get(sr)
            if p is not None:
                try: p.terminate()
                except Exception: pass
            guards.pop(sr, None)
        return
    rbc = real_block_cfg()
    by_sr = {d.get("serial"): d for d in (devs or {}).values() if isinstance(d, dict) and d.get("serial")}
    want = set()
    for sr, v in (seen or {}).items():
        if not sr or (v or {}).get("state") != "device":
            continue
        if not _rbm.applies_to_device(rbc, sr):
            continue
        if _real_block_guard_busy(sr):
            continue
        want.add(sr)
    # Dừng các luồng không còn nằm trong danh sách cần canh
    for sr in list(guards.keys()):
        rec = guards[sr]
        if sr not in want or not rec["th"].is_alive():
            rec["stop"].set()
            p = _rl.get("blk_guard_procs", {}).get(sr)
            if p is not None:
                try: p.terminate()
                except Exception: pass
            if sr not in want or not rec["th"].is_alive():
                guards.pop(sr, None)
    # Bật luồng nhẹ cho các máy mới vào danh sách canh
    for sr in want:
        lb = (by_sr.get(sr) or {}).get("label") or sr
        if sr in guards and guards[sr]["th"].is_alive():
            guards[sr]["label"][0] = lb
            continue
        ev = threading.Event()
        lbl_ref = [lb]
        th = threading.Thread(target=real_block_guard, args=(sr, lbl_ref, ev), daemon=True, name=f"real-bguard-{sr}")
        guards[sr] = {"th": th, "stop": ev, "label": lbl_ref}
        th.start()

def _real_take_reqs(devs):
    """08/12 (Claude): yêu cầu từ web admin (cpapi ghi logs/real-req.json): lock = khoá màn chính ngay · check = kiểm lại ngay ·
    root = ép cài Root Magisk ngay · prep = chuẩn bị lại · pif = cài Ẩn root · wipe = làm trắng · lan = kiểm & bật ADB LAN 5555.
    14/12n · #172/#174: khi force=True (Admin bấm) → nghe theo quyền Admin tuyệt đối (chạy ngay cả khi máy đang có khách thuê / mọi trạng thái, báo rõ tiến độ/lỗi lên note)."""
    try:
        import realtools as _rt
        if os.path.isfile(REAL_REQ_F) and hasattr(_rt, "real_req_take_ex"):
            reqs_ex = _rt.real_req_take_ex(REAL_REQ_F)
        elif hasattr(_rt, "real_req_take"):
            raw = _rt.real_req_take(REAL_REQ_F)
            reqs_ex = {k: {"acts": ([v] if isinstance(v, str) else list(v or ())), "force": False} for k, v in (raw or {}).items()}
        else:
            reqs_ex = {}
    except Exception:
        reqs_ex = {}
    by_sr = {x.get("serial"): x for x in devs.values() if x.get("serial")}
    for sr, rec in reqs_ex.items():
        acts = list(rec.get("acts") or ()) if isinstance(rec, dict) else ([rec] if isinstance(rec, str) else list(rec or ()))
        is_force = bool(rec.get("force")) if isinstance(rec, dict) else False
        if not acts:
            continue
        d = by_sr.get(sr)
        print(f"[máy thật] 🛠 web admin yêu cầu « {', '.join(acts)} »" + (" [ÉP CHẠY ADMIN]" if is_force else "") + f" cho {sr}" + ("" if d else " — không thấy trong kho máy chủ này"))
        if not d:
            continue
        _rl.setdefault("chk_t", {}).pop(sr, None); _rl.setdefault("chk_last", {}).pop(sr, None)
        for act in acts:
            if act == "lock":
                _rl.setdefault("home_t", {}).pop(sr, None)
            elif act == "check":
                _rl["root_chk"].pop(sr, None)
            elif act == "root":
                _rl["root_try"].pop(sr, None); _rl["root_chk"].pop(sr, None); _rl["root_warned"].discard(sr)
                _rl.setdefault("root_bat", set()).discard(sr)
                if is_force:
                    with _rl["lock"]:
                        other = _rl.get("rooting")
                        if other and other != sr:
                            _real_set(d["id"], {"note": f"⏳ Chờ máy {other} root xong rồi tự cài Root Magisk cho máy này…"})
                            continue
                        _rl["rooting"] = sr
                    if not real_job(sr, "root", lambda d=d, sr=sr: real_do_root(d, sr, force=True)):
                        with _rl["lock"]:
                            if _rl.get("rooting") == sr:
                                _rl["rooting"] = None
                        _real_set(d["id"], {"note": "⏳ Máy đang bận việc khác — thử bấm lại sau ít giây."})
            elif act == "lan":
                def _do_lan(d=d, sr=sr):
                    _rlm = globals().get("reallan")
                    if not _rlm or not hasattr(_rlm, "ensure_phone_lan"):
                        return
                    def _adb_l(a, timeout=12):
                        c, o, e, _ = _run_tf(["adb", *a], timeout)
                        return c, (o or "") + (e or "")
                    seen_one = real_list(fresh=True).get(sr) or {}
                    tgt = seen_one.get("target") or sr
                    res = _rlm.ensure_phone_lan(tgt, port=5555, allow_tcpip=True, home=globals().get("HOME"), run_fn=_adb_l)
                    _rl.setdefault("chk_t", {}).pop(sr, None); _rl.setdefault("chk_last", {}).pop(sr, None)
                    print(f"[máy thật] 🌐 {sr}: {res.get('lan_hint') or res.get('tcpip_msg') or 'OK'}")
                real_job(sr, "lan", _do_lan)
            elif act == "prep":
                if not is_force and d.get("phone_id") and not _real_admin_rent(d):
                    print(f"[máy thật] ✋ {sr}: khách thật đang thuê → không chuẩn bị lại"); continue
                _rl["prep_try"][sr] = time.time()
                if not real_job(sr, "prep", lambda d=d, sr=sr: real_do_prep(d, sr)):
                    _rt.real_req_add(REAL_REQ_F, sr, "prep", force=is_force)      # 19/12 #381: máy đang bận việc khác → giữ yêu cầu, lượt sau làm
            elif act == "pif":
                if not is_force and d.get("phone_id") and not _real_admin_rent(d):
                    print(f"[máy thật] ✋ {sr}: khách thật đang thuê → không cài Ẩn root / Play Integrity"); continue
                real_job(sr, "pif", lambda d=d, sr=sr: real_do_pif(d, sr))
            elif act == "wipe":
                if not is_force and d.get("phone_id") and not _real_admin_rent(d):
                    print(f"[máy thật] ✋ {sr}: khách thật đang thuê → không làm trắng máy"); continue
                _rbase_set(sr, wipe_pending=True, wipe_dev=d["id"])
                real_job(sr, "wipe", lambda d=d: real_do_wipe(d))
            elif act == "blink":
                if d.get("phone_id") or d.get("status") == "rented":
                    print(f"[máy thật] ✋ {sr}: máy đang cho thuê → không nháy màn hình kiểm khe"); continue
                def _do_blink(d=d, sr=sr):
                    import realtools as _rt
                    bx = (_real.get("box_by_sr") or {}).get(sr) or {}
                    sl_lbl = f"#{bx['slot']}" if bx.get("slot") else (d.get("label") or sr[-6:])
                    _rt.real_blink_run(lambda c, t=15: real_adb(sr, "shell", c, timeout=t)[1], slot_label=sl_lbl, secs=10)
                real_job(sr, "blink", _do_blink)
            elif act == "web":
                _wb["due"][sr] = 0
                if not real_job(sr, "web", lambda d=d, sr=sr, f=is_force: real_web_fix(d, sr, force=f)):
                    _rt.real_req_add(REAL_REQ_F, sr, "web", force=is_force)

def real_bg_due(sr, t_now=None):
    """09/12n · hàm thuần: tới lượt đặt ảnh nền CloudBlue cho máy sr chưa (lần đầu → có)."""
    if REAL_BG_S <= 0: return False
    t = time.time() if t_now is None else t_now
    return t - _rl.setdefault("bg_t", {}).get(sr, 0) >= REAL_BG_S

# 10/12c (chủ "nền áp dụng all máy"): máy thật ĐANG THUÊ cũng được đặt ảnh nền CloudBlue — đúng 1 lần / máy (sổ logs/anh-nen-may-thue.json,
#   giữ qua lần bật lại dịch vụ), sau đó không đụng nữa (khách tự đổi thì giữ ảnh khách chọn). Máy trong kho: REAL_BG_S như cũ.
REAL_BG_ONCE_F = os.path.join(HOME, "logs", "anh-nen-may-thue.json")
def _real_bg_once_load():
    if "bg_once" not in _rl:
        try:
            d = json.load(open(REAL_BG_ONCE_F, encoding="utf-8")); _rl["bg_once"] = d if isinstance(d, dict) else {}
        except Exception: _rl["bg_once"] = {}
    return _rl["bg_once"]
def real_bg_once_due(sr):
    """10/12c · máy thật đang thuê chưa từng được đặt ảnh nền CloudBlue (theo sổ) → True."""
    return REAL_BG_S > 0 and sr not in _real_bg_once_load()
def real_bg_once_mark(sr, t_now=None):
    d = _real_bg_once_load(); d[sr] = int(time.time() if t_now is None else t_now)
    try:
        os.makedirs(os.path.dirname(REAL_BG_ONCE_F), exist_ok=True)
        with open(REAL_BG_ONCE_F + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f)
        os.replace(REAL_BG_ONCE_F + ".tmp", REAL_BG_ONCE_F)
    except OSError: pass

REAL_ICONS_S = 1800                                            # 20/12r1: 30 phút / lần soát lại app thừa trên máy trong kho

def _lch_ver_of(apk):
    """01/01r6 · #164: Đọc chuỗi bản (`ver`) từ cblauncher.json cạnh file APK để in log. Không có → ''."""
    if not apk:
        return ""
    try:
        jp = os.path.join(os.path.dirname(os.path.abspath(str(apk))), "cblauncher.json")
        with open(jp, encoding="utf-8") as fh:
            meta = json.load(fh)
        if isinstance(meta, dict):
            return str(meta.get("ver") or "").strip()
    except Exception:
        pass
    return ""


def _real_home_up(sr, dv, rented=False):
    """01/01r6 · #164 (01/01r7 · #164): Tự nâng CloudBlue Home trên máy thật theo mã tệp (digest) APK trên máy chủ.
    - Công tắc REAL_HOME_UP=0 để tắt.
    - Ghi nhớ _rl['lch_ok'][sr] = (sha256, ts); trong vòng REAL_HOME_UP_CHK_S (6 giờ) với đúng key → thoát ngay, không gọi adb.
    - Lỗi / không đọc được digest → chờ REAL_HOME_UP_ERR_S (30 phút) mới thử lại cho máy đó.
    - Kiểm trước bằng dv.launcher_digest() (1 lệnh nhẹ): khớp → ghi lch_ok, thoát (không xét hoãn, không cài).
    - 01/01r7 · #164 · Máy ĐANG CÓ KHÁCH THUÊ (rented=True) khi KHÁC bản:
      * Không ai xem trong 2 phút qua (_real_viewed(sr, grace=120) trả False) → nâng ngay, không cần hỏi màn hình / app ở trước.
      * Đang có người xem (hoặc thiếu _real_viewed → coi như có người xem) → nếu CloudBlue Home ở màn trước + màn sáng thì hoãn
        tối đa REAL_HOME_UP_DEFER_S (1 giờ) rồi vẫn nâng; mở app khác hoặc màn tắt thì nâng ngay.
    - 02/01r1 · #165: khớp bản (tối đa 6 giờ / lần / máy) → cấp / kiểm lại 2 quyền CloudBlue Home qua dv.launcher_perms() (nếu có)."""
    if not REAL_HOME_UP or dv is None or not hasattr(dv, "ensure_launcher"):
        return False
    apk = real_launcher_apk()
    if not apk:
        return False
    _rp = globals().get("realphone")
    if _rp is None or not hasattr(_rp, "launcher_digests"):
        return False
    want = _rp.launcher_digests(apk)
    key = next((d for d in want if len(d) == 64), "")
    if not key:
        return False
    now_ts = time.time()
    lch_ok = _rl.setdefault("lch_ok", {})
    prev = lch_ok.get(sr)
    if isinstance(prev, tuple) and len(prev) == 2 and prev[0] == key and (now_ts - float(prev[1] or 0)) < REAL_HOME_UP_CHK_S:
        return False
    err_t = _rl.setdefault("lch_err_t", {})
    if now_ts - float(err_t.get(sr, 0) or 0) < REAL_HOME_UP_ERR_S:
        return False
    defer_t = _rl.setdefault("lch_defer_t", {})
    if hasattr(dv, "launcher_digest"):
        try:
            cur = dv.launcher_digest()
        except Exception:
            cur = ""
        if not cur:
            err_t[sr] = now_ts
            return False
        if cur in want:
            lch_ok[sr] = (key, now_ts)
            err_t.pop(sr, None)
            defer_t.pop(sr, None)
            if hasattr(dv, "launcher_perms"):
                try:
                    dv.launcher_perms()
                except Exception:
                    pass
            return False
    if rented:
        # 01/01r7 · #164: chỉ hoãn khi có người đang xem trong 2 phút qua (redroid/viewers.json);
        # không ai xem → nâng ngay, không hỏi màn hình / app ở trước. Thiếu _real_viewed → coi như có người xem (an toàn).
        vfn = globals().get("_real_viewed")
        viewed = True
        if callable(vfn):
            try:
                viewed = bool(vfn(sr, grace=120))
            except TypeError:
                try:
                    viewed = bool(vfn(sr))
                except Exception:
                    viewed = True
            except Exception:
                viewed = True
        if viewed:
            scr_on = None
            if hasattr(dv, "is_screen_on"):
                try:
                    scr_on = dv.is_screen_on()
                except Exception:
                    scr_on = None
            if scr_on is not False:
                fg = ""
                if hasattr(dv, "foreground_pkg"):
                    try:
                        fg = str(dv.foreground_pkg() or "").strip()
                    except Exception:
                        fg = ""
                if fg == LCH_PKG_REAL:
                    first_t = float(defer_t.get(sr, 0) or 0)
                    if first_t <= 0:
                        defer_t[sr] = now_ts
                        return False
                    if now_ts - first_t < REAL_HOME_UP_DEFER_S:
                        return False
    try:
        ok = bool(dv.ensure_launcher(apk, upgrade=True))
    except TypeError:
        return False
    except Exception as e:
        err_t[sr] = now_ts
        print(f"[máy thật] 🏠 {sr}: lỗi nâng CloudBlue Home: {e!r}", flush=True)
        return False
    if ok:
        lch_ok[sr] = (key, now_ts)
        err_t.pop(sr, None)
        defer_t.pop(sr, None)
        if getattr(dv, "_launcher_upgraded", True):
            ver_s = _lch_ver_of(apk) or key[:8]
            print(f"[máy thật] 🏠 {sr}: nâng CloudBlue Home → bản {ver_s}", flush=True)
        return True
    err_t[sr] = now_ts
    return False


def _real_home_lock(sr, bg=False, rented=False):
    """08/12 (Claude): khoá màn chính CloudBlue (realphone.py cũ chưa có lock_home → chỉ đặt lại màn chính như trước).
       09/12n: bg=True (máy trong kho, không ai thuê) → kèm đặt ảnh nền CloudBlue (REAL_BG_S giây / lần).
       10/12c: rented=True (máy đang thuê) → đặt ảnh nền CloudBlue đúng 1 lần / máy.
       14/12m · #170: bg=True → khoá màn dọc mặc định 1 lần cho máy rảnh từ bản cũ.
       01/01r6 · #164: sau lock_home tự nâng CloudBlue Home nếu máy chủ có bản mới hơn."""
    _rg = globals().get("_rbase_get"); _rs = globals().get("_rbase_set"); _radb = globals().get("real_adb")
    if bg and _rg and _rs and _radb and _rg(sr).get("port_ver") != "14.12m":
        try:
            _radb(sr, "shell", "settings put system accelerometer_rotation 0; settings put system user_rotation 0; wm user-rotation lock 0 >/dev/null 2>&1", timeout=15)
            _rs(sr, port_ver="14.12m")
        except Exception:
            pass
    dv = real_devobj(sr)
    if hasattr(dv, "lock_home"):
        try:
            r = dv.lock_home(go_home=(not rented))
        except TypeError:
            r = dv.lock_home()
        try:
            _real_home_up(sr, dv, rented=rented)
        except Exception as e:
            print(f"[máy thật] lỗi nâng CloudBlue Home {sr}: {e!r}")
        if hasattr(dv, "launcher_cfg") and ((bg and real_bg_due(sr)) or (rented and real_bg_once_due(sr))):
            _rl.setdefault("bg_t", {})[sr] = time.time()
            try:
                dv.launcher_cfg()
                if rented: real_bg_once_mark(sr)
                print(f"[máy thật] 🖼 {sr}: đặt ảnh nền CloudBlue (" + ("máy đang thuê — 1 lần" if rented else "máy trong kho, không ai thuê") + ")")
            except Exception as e: print(f"[máy thật] lỗi đặt ảnh nền {sr}: {e!r}")
        if bg and hasattr(dv, "hide_icons") and time.time() - _rl.setdefault("icons_t", {}).get(sr, 0) >= REAL_ICONS_S:
            _rl["icons_t"][sr] = time.time()                      # 20/12r1: máy trong kho chỉ được hiện CH Play + Chrome (+ app chủ shop cài)
            try:
                off = [p for p in dv.extra_visible_apps() if dv._sh(f"pm disable-user --user 0 {p}")[0] == 0]
                ic = dv.hide_icons()
                if off or ic: print(f"[máy thật] 🙈 {sr}: ẩn thêm {len(off)} app + {len(ic)} biểu tượng — chỉ còn CH Play + Chrome")
            except Exception as e: print(f"[máy thật] lỗi ẩn app thừa {sr}: {e!r}")
        return r
    real_adb(sr, "shell", f"cmd package set-home-activity {getattr(realphone, 'LAUNCHER_HOME', 'vn.cloudblue.launcher/.Home')}", timeout=20)

def real_job(sr, what, fn):
    """1 việc nặng / máy / lúc, chạy ở luồng riêng (không chặn vòng 30 giây)."""
    with _rl["lock"]:
        if _rl["busy"].get(sr): return False
        _rl["busy"][sr] = what
    def run():
        try: fn()
        except Exception as e: print(f"[máy thật] lỗi {what} {sr}: {e!r}")
        finally:
            with _rl["lock"]:
                _rl["busy"].pop(sr, None)
                if what == "root" and _rl.get("rooting") == sr:
                    _rl["rooting"] = None
    threading.Thread(target=run, daemon=True, name=f"real-{what}-{sr}").start()
    return True

def real_short(sr):
    """19/12 #388 · Hàm thuần: đuôi tên máy. Samsung S9 nào cũng kết thúc « …7ece » (5 ký tự cuối trùng nhau) → lấy 6 ký tự đầu."""
    sr = str(sr or "")
    return sr[:6] if re.fullmatch(r"[0-9a-f]{12}7ece", sr) else sr[-5:]

def _real_model_id(model):
    m = (model or "").strip().upper().replace("_", "-")
    if not m.startswith("SM-"): m = "SM-" + m if m.startswith("G9") else m
    return next((mid for pre, mid in REAL_MODEL_MAP if m.startswith(pre)), None)

REAL_SIM_ON = {"LOADED", "READY", "PIN_REQUIRED", "PUK_REQUIRED", "NETWORK_LOCKED"}
def real_own_reason(sim, lock):
    """31/12r4 · #144 · Hàm thuần: máy vừa cắm (chưa có trong kho) trông như điện thoại đang dùng riêng → câu lý do; "" = bo trống, được tự thêm."""
    if {x.strip().upper() for x in str(sim or "").split(",")} & REAL_SIM_ON: return "máy đang có SIM"
    return "máy đang đặt khoá màn hình" if lock == "secure" else ""

def _real_own(sr):
    """Đọc SIM + khoá màn hình của máy chưa có trong kho. None = chưa đọc được (adb chập chờn) → lượt sau xem lại, không đoán bừa."""
    try:
        code, out, _ = real_adb(sr, "shell", "getprop gsm.sim.state", timeout=10)
        return real_own_reason(out, real_devobj(sr)._get_lock()) if code == 0 else None
    except Exception: return None

def _real_set(did, body, cond=""):
    if isinstance(body.get("note"), str) and len(body["note"]) > 300: body = dict(body, note=body["note"][:299] + "…")   # 08/12: cột note ≤ 300 ký tự (dài hơn → 400, mất cả lần ghi)
    try: sb("PATCH", f"real_devices?id=eq.{did}{cond}", {**body, "updated_at": now().isoformat()}, {"Prefer": "return=minimal"})
    except Exception as e: print("   máy thật: lỗi ghi kho:", e)

def _real_wait_boot(sr, max_s=600):
    """Chờ máy khởi động lại xong (adb 'device' + sys.boot_completed=1); máy LAN tự gọi `adb connect` mỗi vòng."""
    t0 = time.time(); time.sleep(25)
    _rlm = globals().get("reallan")
    lan_tgt = ""
    if _rlm is not None and hasattr(_rlm, "device_info_from_map"):
        try:
            mp = _rlm.device_info_from_map(sr, globals().get("REAL_LAN_MAP_F")) or {}
            t_cand = str(mp.get("lan_target") or mp.get("target") or "").strip()
            if _rlm.is_lan_target(t_cand):
                lan_tgt = t_cand
        except Exception:
            lan_tgt = ""
    while time.time() - t0 < max_s:
        if lan_tgt:
            _run_tf(["adb", "connect", lan_tgt], 8)
        if real_list(fresh=True).get(sr, {}).get("state") == "device":
            _, o, _ = real_adb(sr, "shell", "getprop sys.boot_completed", timeout=10)
            if o.strip() == "1": time.sleep(15); return True
        time.sleep(10)
    return False

def _real_oem_block(sr, d=None):
    """19/12r7 · #399: máy ROM gốc Samsung đang tắt « Mở khoá OEM » → KHÔNG khởi động lại (bộ nạp sẽ chặn, phải nạp lại ROM). True = đã chặn + ghi chú."""
    f = getattr(realphone, "oem_reboot_block", None)
    msg = f(lambda c: real_adb(sr, "shell", c, timeout=15)[1] or "") if f else ""
    if not msg: return False
    print(f"[máy thật] ⛔ {(d or {}).get('label') or sr}: {msg}")
    if d and d.get("id"): _real_set(d["id"], {"note": "⛔ " + msg})
    return True

def _real_root(sr, dev):
    """S10: root chỉ có khi khởi động qua recovery → chưa có magiskd thì 'reboot recovery' 1 lần rồi chờ."""
    try:
        r = dev.ensure_root()
        if r == "rebooting":
            print(f"[máy thật] {sr}: chưa có root → khởi động lại qua recovery (S10)")
            _real_wait_boot(sr); return dev.magisk_up()
        return bool(r)
    except Exception: return False

def real_do_prep(d, sr):
    """Chuẩn bị máy lần đầu (hoặc sau khi admin bấm ✅ mà chưa có ảnh gốc) → lưu ảnh gốc → tự kiểm lên ✅ (nếu REAL_AUTO_READY=1) → ngủ đông."""
    dev = real_devobj(sr)
    _real_root(sr, dev)
    real_vsync_fix(d, sr)                                 # 21/12r1 · #392: hết trễ điều khiển TRƯỚC khi chuẩn bị + lên ✅ Sẵn sàng (chưa tới lượt thì bỏ qua, vòng sau làm)
    try:
        r = dev.prep(launcher_apk=real_launcher_apk(), files_apk=real_files_apk(), sai_apk=real_sai_apk(), gsfid_apk=real_gsfid_apk())
    except TypeError:
        r = dev.prep(launcher_apk=real_launcher_apk(), files_apk=real_files_apk(), sai_apk=real_sai_apk())
    _rbase_set(sr, baseline=r["baseline"], prepped=now().isoformat(), ready_ver="14.12m", port_ver="14.12m")
    lb = d.get("label") or sr
    print(f"[máy thật] ✓ chuẩn bị {lb}: tắt {len(r['disabled'])} app, màn chính {r['home'] or '?'}")
    # 05/12 · A3: REAL_AUTO_READY=1 → tự kiểm cho máy 🆕 mới chưa có đơn; đạt → ✅ Sẵn sàng, chưa đạt → ghi lý do vào note (giữ 🆕)
    if REAL_AUTO_READY and d.get("status") == "new" and not d.get("phone_id"):
        issues = []
        model = (r.get("baseline") or {}).get("model") or d.get("model") or ""
        if realphone and realphone.root_supported(model) and not dev.has_root():
            issues.append("máy chưa có root (Magisk)")
        _om = getattr(realphone, "oem_reboot_block", None)                 # 19/12r7 · #400: rút điện cắm lại cũng là khởi động → chưa bật lại thì KHÔNG cho lên bán
        _om = _om(lambda c: real_adb(sr, "shell", c, timeout=15)[1] or "") if _om else ""
        if _om: issues.append(_om)
        v = dev.verify(r["baseline"], keep=REAL_KEEP)
        if v.get("issues") and hasattr(dev, "fix_issues"):       # 19/12 #381: lỗi nào công cụ sửa được thì tự sửa rồi kiểm lại, khỏi chờ admin bấm
            print(f"[máy thật] 🔧 {lb}: tự sửa {'; '.join(v['issues'])[:200]}")
            dev.fix_issues(v["issues"], launcher_apk=real_launcher_apk(), files_apk=real_files_apk())
            v = dev.verify(r["baseline"], keep=REAL_KEEP)
        for it in (v.get("issues") or []):
            if it not in issues:
                issues.append(it)
        if not issues and v.get("ok"):
            if REAL_NET_HOLD and (_rl.get("nonet_n") or {}).get(sr, 0) >= 1:
                _real_set(d["id"], {"status": "maint", "note": NET_HOLD_NOTE}, "&status=eq.new&phone_id=is.null")
                print(f"[máy thật] 🔌 {lb}: tự kiểm đạt nhưng chưa có mạng → chờ mạng rồi tự mở bán")
            else:
                _real_set(d["id"], {"status": "ready", "note": None}, "&status=eq.new&phone_id=is.null")
                print(f"[máy thật] ✅ {lb}: tự kiểm đạt → Sẵn sàng")
                notify(f"✅ Máy thật <b>{lb}</b> ({NODE_ID}) tự kiểm đạt → Sẵn sàng")
        else:
            note = ("⚠ Tự kiểm chưa đạt: " + "; ".join(issues or ["không rõ lý do"]))[:400]
            _real_set(d["id"], {"note": note}, "&status=eq.new&phone_id=is.null")
            print(f"[máy thật] ⚠ {lb}: {note}")
    if d.get("status") != "rented":
        _real_sleep(sr, dev)

def real_do_pif(d, sr):
    """14/12k · #165: cài trọn bộ Ẩn root & Play Integrity (cb_integrity.sh + Zygisk/DenyList + PlayIntegrityFork + custom.pif.prop + ẩn app Magisk) từ hàng đợi admin.
    Nếu vừa bật Zygisk/PIFork trên máy rảnh → tự khởi động lại 1 lần (qua recovery cho S10), chờ lên và kiểm lại kết quả thật vào note."""
    lb = d.get("label") or sr
    try:
        import realtools as _rt
        if not hasattr(_rt, "real_integrity_apply"):
            print(f"[máy thật] ⚠ {lb}: realtools chưa có real_integrity_apply"); return
        sh_r = lambda c, t=30: real_adb(sr, "shell", c, timeout=t)[1]
        push_r = lambda src, dst, t=90: real_adb(sr, "push", src, dst, timeout=t)
        is_cust_rent = bool(d.get("phone_id") and not _real_admin_rent(d))
        res = _rt.real_integrity_apply(sh_r, push_fn=push_r, home=HOME, install_pif=True, clear_gms=(not is_cust_rent))
        msg = res.get("msg") or ("OK" if res.get("ok") else "lỗi ẩn root")
        print(f"[máy thật] 🛡 {lb}: {msg}")
        if res.get("needs_reboot") and res.get("ok") and not is_cust_rent and _real_oem_block(sr, d):
            pass                                                          # 19/12r7 · #399: « Mở khoá OEM » đang tắt → không khởi động lại
        elif res.get("needs_reboot") and res.get("ok") and not is_cust_rent:
            rec_rb = bool(res.get("recovery_reboot")) or (realphone and realphone.model_root_via_recovery(d.get("model") or ""))
            print(f"[máy thật] ♻ {lb}: khởi động lại" + (" qua Recovery (S10)" if rec_rb else "") + " để kích hoạt Zygisk & PlayIntegrityFork…")
            if rec_rb:
                real_adb(sr, "reboot", "recovery", timeout=20)
            else:
                real_adb(sr, "reboot", timeout=20)
            if _real_wait_boot(sr):
                st_after = _rt.real_integrity_status(sh_r)
                if st_after.get("ok"):
                    print(f"[máy thật] ✅ {lb}: sau khởi động lại kiểm tra Ẩn root & Play Integrity ĐẠT")
                    _real_set(d["id"], {"note": "✅ Ẩn root & Play Integrity ĐẠT (Zygisk + PIFork + Zygisk-Assistant)" if d.get("phone_id") else None})
                else:
                    why = "; ".join(st_after.get("issues") or ()) or "chưa đạt sau khởi động lại"
                    print(f"[máy thật] ⚠ {lb}: sau khởi động lại vẫn còn lỗi ẩn root: {why}")
                    _real_set(d["id"], {"note": f"🛡 Ẩn root chưa đạt: {why}"})
        elif not res.get("ok"):
            _real_set(d["id"], {"note": f"🛡 Ẩn root chưa đạt: {msg}"})
        elif res.get("ok") and not res.get("needs_reboot"):
            if d.get("phone_id"):
                _real_set(d["id"], {"note": "✅ Ẩn root & Play Integrity ĐẠT (đã làm mới vân tay + xoá cache DroidGuard)"})
            elif str(d.get("note") or "").startswith("🛡"):
                _real_set(d["id"], {"note": None}, "&phone_id=is.null")
    except Exception as e:
        print(f"[máy thật] ⚠ {lb}: lỗi cài Ẩn root / Play Integrity: {e!r}")
    finally:
        _rl.setdefault("chk_t", {}).pop(sr, None)
        _rl.setdefault("chk_last", {}).pop(sr, None)

def real_do_wipe(d):
    """14/12j · #162 + 14/12l · #169: Xoá sạch mềm (làm trắng máy: gỡ app khách · xoá tài khoản có/không root · xoá file · đặt lại cài đặt)
       → khởi động lại nếu cần → chuẩn bị lại → tự sửa nếu còn vướng → tự kiểm → ✅ Sẵn sàng / 🧹 kèm lý do."""
    sr = d["serial"]; lb = d.get("label") or sr
    try:                                                    # 05/12: proxy (có mật khẩu) + VPN + cờ root toàn máy của khách trước KHÔNG được sang khách sau (xoá ngay cả khi máy đang offline)
        import realtools as _rt
        _rt.real_px_store_set(REAL_PROXY_F, sr, None)
        _rt.real_vpn_set(REAL_VPN_F, sr, None)
        _rt.real_rootall_set(REAL_ROOTALL_F, sr, False)
    except Exception as e: print(f"[máy thật] {lb}: chưa xoá được proxy / VPN / rootall đã lưu: {e!r}")
    try:
        _vpn = _get_cbvpnctl()
        if _vpn is not None:
            _vpn.bo(HOME, sr)
    except Exception as e: print(f"[máy thật] {lb}: chưa báo bỏ VPN cho cbvpn: {e!r}")
    _rl["rootall_t"].pop(sr, None)
    if real_list(fresh=True).get(sr, {}).get("state") != "device":
        _rbase_set(sr, wipe_pending=True, wipe_dev=d["id"])
        if not d.get("phone_id"):
            _real_set(d["id"], {"status": "maint", "note": "🧹 Chờ máy kết nối lại để tự làm trắng & về ✅ Sẵn sàng"}, "&phone_id=is.null")
        print(f"[máy thật] ⏳ {lb}: đang mất kết nối → giữ hàng đợi làm trắng tự động khi cắm lại")
        return
    if not d.get("phone_id"):
        _real_set(d["id"], {"note": "⏳ Đang tự làm trắng máy (gỡ app · xoá tài khoản · xoá file)…"}, "&phone_id=is.null")
    dev = real_devobj(sr)
    try: dev.wake(stay=True)
    except Exception: pass
    base = (_rbase_get(sr).get("baseline") or {})
    rooted = _real_root(sr, dev)
    seen_via = (real_list().get(sr) or {}).get("via") or "usb"
    allow_rb = bool(rooted or seen_via != "lan")   # 15/12d · #190: máy chưa root chạy thuần LAN không tự reboot (sẽ đóng cổng ADB 5555)
    if allow_rb and _real_oem_block(sr, d): allow_rb = False          # 19/12r7 · #399
    try:
        r = dev.soft_wipe(base, keep=REAL_KEEP, shop_ssid=base.get("wifi_ssid") or None, allow_reboot=allow_rb)
    except TypeError:
        r = dev.soft_wipe(base, keep=REAL_KEEP, shop_ssid=base.get("wifi_ssid") or None)
    if r.get("need_reboot") and allow_rb: _real_wait_boot(sr)
    if realphone.model_root_via_recovery(base.get("model") or ""): _real_root(sr, dev)
    _rbm = globals().get("real_block")
    if _rbm is not None:
        try:
            _rbm.unblock_serial(lambda c, t=20: real_adb(sr, "shell", c, timeout=t)[:2], sr, state_path=REAL_BLOCK_STATE_F, clear_dns=True)
            _rl.setdefault("dns_set", {}).pop(sr, None)
        except Exception:
            pass
    lch_apk = real_launcher_apk()
    f_apk = real_files_apk()
    s_apk = real_sai_apk()
    g_apk = real_gsfid_apk()
    try:
        dev.prep(launcher_apk=lch_apk, files_apk=f_apk, sai_apk=s_apk, gsfid_apk=g_apk)
    except TypeError:
        dev.prep(launcher_apk=lch_apk, files_apk=f_apk, sai_apk=s_apk)
    v = dev.verify(base, keep=REAL_KEEP)
    if not v.get("ok") and v.get("issues"):
        try:
            try:
                dev.fix_issues(v.get("issues"), launcher_apk=lch_apk, files_apk=f_apk, sai_apk=s_apk, gsfid_apk=g_apk)
            except TypeError:
                dev.fix_issues(v.get("issues"), launcher_apk=lch_apk, files_apk=f_apk, sai_apk=s_apk)
            v = dev.verify(base, keep=REAL_KEEP)
        except Exception as fe:
            print(f"[máy thật] {lb}: lỗi tự sửa sau làm trắng: {fe!r}")
    issues = list(v.get("issues") or [])
    if not v.get("ok"):
        for x in (r.get("issues") or []):
            if "còn tài khoản" not in x and x not in issues:
                issues.append(x)
    ok_clean = bool(v.get("ok")) and not issues
    try:
        _real_gsf_update(d, sr, gsf_hint=r.get("gsf"))
    except Exception:
        pass
    _rbase_set(sr, wipe_pending=False, wiped=now().isoformat(), wipe_ok=ok_clean,
               wiped_ended_at=str(d.get("ended_at") or ""), wipe_ver="15.12r1", port_ver="15.12r1")
    _wb["due"].pop(sr, None)  # 21/12r8: kiểm lại WebView/Chrome sau khi làm trắng máy trước khi giao khách mới
    if ok_clean:
        _real_set(d["id"], {"status": "ready", "note": None}, "&phone_id=is.null")
        try: real_devs(force=True)
        except Exception: pass
        print(f"[máy thật] ✅ {lb}: đã làm trắng + kiểm đạt → Sẵn sàng (gỡ {len(r.get('removed') or [])} app)")
        notify(f"✅ Máy thật <b>{lb}</b> ({NODE_ID}) đã tự làm trắng + kiểm đạt → tự về Sẵn sàng.")
    else:
        note = ("🧹 Dọn tự động chưa đạt: " + "; ".join(issues))[:400]
        _real_set(d["id"], {"status": "maint", "note": note}, "&phone_id=is.null")
        print(f"[máy thật] ⚠ {lb}: {note}")
        notify(f"🧹 Máy thật <b>{lb}</b> ({NODE_ID}) làm trắng xong nhưng CHƯA đạt: " + "; ".join(issues)[:300]
               + (" · máy chưa root và còn tài khoản khoá/không xoá tự động được" if not rooted else "") + ". Xử lý tay rồi bấm ✅ Sẵn sàng.")
    _real_sleep(sr, dev)

def real_root_decide(d, seen_v, root_state, now_ts, rl, auto_root, romtool_ok):
    """Hàm thuần quyết định tự root cho máy chưa có ảnh gốc: 'root' | 'prep' | 'warn_no_tool' | 'wait'."""
    if not isinstance(d, dict) or d.get("phone_id") or d.get("baseline"):
        return "wait"
    st = d.get("status")
    if st == "ready":
        return "prep"
    if st != "new":
        return "wait"
    if not auto_root:
        return "prep"
    model = (seen_v or {}).get("model") or ""
    if root_state not in ("none", "root", "magisk_no_root"):
        return "wait"                                    # 05/12: chưa đọc chắc được (adb chập chờn) → chờ lượt sau, không quyết bừa
    if root_state != "none" or not (realphone and realphone.root_supported(model)):
        return "prep"
    sr = d.get("serial") or ""
    warned = (rl or {}).get("root_warned") or ()
    if not romtool_ok:
        return "prep" if sr in warned else "warn_no_tool"
    if (rl or {}).get("rooting") is not None:
        return "wait"
    last_try = ((rl or {}).get("root_try") or {}).get(sr, 0)
    if last_try and (now_ts - last_try) < 6 * 3600:
        return "wait"
    return "root"

def _real_check_root(sr):
    """Đọc trạng thái root trong luồng nền để không chặn vòng 30 giây."""
    try:
        rs = real_devobj(sr).root_state()
        _rl["root_chk"][sr] = (rs, time.time())
    except Exception as e:
        print(f"[máy thật] lỗi kiểm root {sr}: {e}")

def real_do_root(d, sr, force=False):
    """Chạy ROM Tool --auto-headless để tự root máy mới (S7/S9/S10), theo dõi tiến độ & báo Telegram khi cần người.
    14/12n · #172/#174: force=True (Admin bấm ép cài Root Magisk) → bỏ qua trạng thái/khách thuê, thử bật Recovery Magisk nếu đã cài sẵn, luôn ghi rõ tiến độ & lý do lỗi vào cột note."""
    lb = d.get("label") or sr
    note_cond = "" if force else "&status=eq.new"
    with _rl["lock"]:
        _rl["rooting"] = sr
    log_fp = None
    try:
        if force:
            _real_set(d["id"], {"note": "⏳ Admin ép cài Root Magisk: đang kiểm tra thiết bị…"})
            try:
                dv = real_devobj(sr)
                rs_now = dv.root_state() if dv else "unknown"
                if rs_now == "root":
                    try:
                        if REAL_GUARD and dv:
                            dv.install_guard()
                    except Exception:
                        pass
                    _rl["root_chk"].pop(sr, None); _rl.setdefault("chk_last", {}).pop(sr, None)
                    _real_set(d["id"], {"note": "✅ Máy đã có quyền Root Magisk!"})
                    print(f"[máy thật] ✅ {lb}: Admin kiểm root — máy đã có Root Magisk")
                    return
                if rs_now == "magisk_no_root":
                    _real_set(d["id"], {"note": "♻ Đã có Magisk — đang khởi động qua Recovery để kích hoạt Root…"})
                    print(f"[máy thật] ♻ {lb}: magisk_no_root → reboot recovery để bật root")
                    real_adb(sr, "reboot", "recovery", timeout=20)
                    if _real_wait_boot(sr) and dv.has_root():
                        try:
                            if REAL_GUARD:
                                dv.install_guard()
                        except Exception:
                            pass
                        _rl["root_chk"].pop(sr, None); _rl.setdefault("chk_last", {}).pop(sr, None)
                        _real_set(d["id"], {"note": "✅ Đã kích hoạt lại Root Magisk (qua Recovery)!"})
                        print(f"[máy thật] ✅ {lb}: đã kích hoạt lại Root Magisk qua Recovery")
                        try: real_do_pif(d, sr)
                        except Exception: pass
                        return
                # 14/12o · #179/#182: Thử `adb root` + vá trực tiếp phân vùng boot/recovery bằng Magisk.apk (không cần Odin hay kho-rom; chạy được trên Box P30 sửa model giả!)
                _c_ar, _o_ar, _e_ar = real_adb(sr, "root", timeout=20)
                _ar_txt = ((_o_ar or "") + " " + (_e_ar or "")).strip().lower()
                if "cannot run as root" not in _ar_txt and "production" not in _ar_txt:
                    time.sleep(2.5)
                    _, _o_id, _ = real_adb(sr, "shell", "id", timeout=10)
                    if "uid=0" in (_o_id or "") and realphone and hasattr(realphone, "magisk_apk_fetch") and hasattr(dv, "patch_boot_with_magisk"):
                        _real_set(d["id"], {"note": "🔓 Máy có adb root (uid=0) → đang tải Magisk & tự vá boot trực tiếp trên máy…"})
                        _dirs_m = [os.path.join(HOME, "kho-app"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "kho-app")]
                        _mag_apk = realphone.magisk_apk_fetch(_dirs_m, log=print)
                        if _mag_apk:
                            _push_m = lambda src, dst, t=90: real_adb(sr, "push", src, dst, timeout=t)
                            _pull_m = lambda src, dst, t=60: real_adb(sr, "pull", src, dst, timeout=t)
                            _bak_m = os.path.join(HOME, "logs", "boot-bak", re.sub(r"[^A-Za-z0-9._-]", "_", str(sr)))
                            _pr = dv.patch_boot_with_magisk(_mag_apk, push_fn=_push_m, pull_fn=_pull_m, backup_dir=_bak_m)
                            if _pr.get("ok"):
                                _real_set(d["id"], {"note": "♻ Đã nạp Magisk vào boot — đang khởi động lại để kích hoạt root…"})
                                if _pr.get("recovery_reboot"):
                                    real_adb(sr, "reboot", "recovery", timeout=20)
                                else:
                                    real_adb(sr, "reboot", timeout=20)
                                if _real_wait_boot(sr) and dv.has_root():
                                    try:
                                        if REAL_GUARD:
                                            dv.install_guard()
                                    except Exception:
                                        pass
                                    _rl["root_chk"].pop(sr, None); _rl.setdefault("chk_last", {}).pop(sr, None)
                                    _real_set(d["id"], {"note": "✅ Đã tự ép cài Root Magisk thành công (vá boot trực tiếp) — đang bật 🛡 Ẩn root…"})
                                    print(f"[máy thật] ✅ {lb}: đã tự vá boot & cài Root Magisk trực tiếp")
                                    try: real_do_pif(d, sr)
                                    except Exception: pass
                                    return
                            else:
                                print(f"[máy thật] ⚠ {lb}: vá boot trực tiếp chưa xong: {_pr.get('msg')}")
            except Exception as e_chk:
                print(f"[máy thật] ⚠ {lb}: lỗi kiểm nhanh trước khi ép root: {e_chk!r}")
            sv_now = real_list(fresh=True).get(sr) or {}
            if sv_now.get("state") != "device":
                _real_set(d["id"], {"note": f"⚠ Chưa root được: máy đang mất kết nối ADB ({sv_now.get('state') or 'offline'}) — kiểm tra cáp USB / nguồn."})
                return
            if sv_now.get("via") == "lan":
                _real_set(d["id"], {"note": "⚠ Chưa nạp được Magisk qua Odin vì máy đang nối thuần LAN — chuyển Box P30 sang USB rồi bấm lại!"})
                return
            if not _romtool_ok():
                _real_set(d["id"], {"note": f"⚠ Máy chủ {NODE_ID} chưa cài ROM Tool (thiếu C:\\blue\\romtool\\romtool.py) — chép CloudBlue-ROM-Magisk-Tool vào C:\\blue\\romtool rồi bấm lại!"})
                return
            pin_now = (_real["bat"].get(sr) or (None, 0))[0]
            if pin_now is not None and pin_now < 20:
                _real_set(d["id"], {"note": f"🔋 Pin quá thấp ({pin_now}% < 20%) — cắm nguồn thêm vài phút rồi bấm ép root lại!"})
                return
            # 14/12o · #179/#182: Đọc chẩn đoán phần cứng thật trước khi gọi ROM Tool (tránh treo vô hạn ở 0/5 trên ROM Box P30 giả model)
            hw_diag = {}
            try:
                _dv_hw = real_devobj(sr)
                if hasattr(_dv_hw, "probe_hw_identity"):
                    hw_diag = _dv_hw.probe_hw_identity() or {}
            except Exception:
                hw_diag = {}

        logs_dir = os.path.join(HOME, "logs")
        os.makedirs(logs_dir, exist_ok=True)
        safe_sr = re.sub(r"[^A-Za-z0-9._-]", "_", str(sr or "")) or "dev"
        st_path = os.path.join(logs_dir, f"autoroot-{safe_sr}.json")
        cancel_path = st_path + ".cancel"
        log_path = os.path.join(logs_dir, f"autoroot-{safe_sr}.log")
        for old_f in (cancel_path, st_path):
            try: os.remove(old_f)
            except FileNotFoundError: pass
            except OSError: pass

        cmd = [
            sys.executable, "-X", "utf8",
            os.path.join(ROMTOOL_DIR, "romtool.py"),
            "--auto-headless", sr,
            "--status", st_path,
            "--max-wait-s", str(int(AUTO_ROOT_WAIT_H * 3600)),
        ]
        if ROM_REPO:
            cmd += ["--repo", ROM_REPO]

        env = dict(os.environ)
        env["CB_ADB"] = shutil.which("adb") or "adb"
        env["PYTHONIOENCODING"] = "utf-8"

        print(f"[máy thật] 🔓 bắt đầu " + ("ÉP " if force else "") + f"tự root {lb} ({sr}) bằng ROM Tool…")
        if force:
            _real_set(d["id"], {"note": "🔓 Admin ép cài Root Magisk: đang khởi chạy ROM Tool…"})
        log_fp = open(log_path, "a", encoding="utf-8", errors="replace")
        proc = subprocess.Popen(cmd, cwd=ROMTOOL_DIR, env=env, stdout=log_fp, stderr=subprocess.STDOUT)

        t0 = time.time()
        last_dev_t = t0
        last_state = None
        last_msg = ""
        wait_blk_t0 = None
        wait_blk_codes = ()
        alerted = set()
        cancel_sent = False
        max_total_s = (AUTO_ROOT_WAIT_H + 1.0) * 3600

        def _poll_status(allow_note=True):
            nonlocal last_state, last_msg, wait_blk_t0, wait_blk_codes
            try:
                with open(st_path, "r", encoding="utf-8") as sf:
                    st = json.load(sf)
            except Exception:
                return
            if not isinstance(st, dict):
                return
            phase = str(st.get("phase") or "")
            step_i = st.get("step_i", 0)
            msg = str(st.get("msg") or "").strip()
            blks = st.get("blockers") or []
            if msg:
                last_msg = msg
            if phase == "wait" and blks:
                codes = tuple(sorted(str(b.get("code") or "") for b in blks if isinstance(b, dict)))
                if codes != wait_blk_codes:
                    wait_blk_codes = codes
                    wait_blk_t0 = time.time()
            else:
                wait_blk_codes = ()
                wait_blk_t0 = None
            if allow_note and not st.get("done") and msg and (phase, step_i, msg) != last_state:
                last_state = (phase, step_i, msg)
                pfx = "🔓 Admin ép root" if force else "🔓 Tự root"
                _real_set(d["id"], {"note": f"{pfx} {step_i}/5: {msg}"[:400]}, note_cond)
            for b in blks:
                if isinstance(b, dict) and b.get("human"):
                    code = str(b.get("code") or "").strip()
                    if code and code not in alerted:
                        alerted.add(code)
                        bmsg = str(b.get("msg") or "").strip()
                        notify(f"🔓 <b>{lb}</b> ({NODE_ID}) cần bạn: {bmsg}")

        while True:
            _poll_status(allow_note=True)
            rc = proc.poll()
            if rc is not None:
                break
            now_t = time.time()
            # 14/12o · #179/#182: Khi Admin ÉP root mà ROM Tool kẹt blocker cứng (locked / rom / odin) > 35 giây → dừng ngay & báo rõ chẩn đoán phần cứng thay vì treo 3 giờ ở 0/5!
            if force and wait_blk_t0 and (now_t - wait_blk_t0) >= 35 and any(c in ("locked", "rom", "odin") for c in wait_blk_codes):
                _hw = hw_diag if "hw_diag" in locals() and isinstance(hw_diag, dict) else {}
                _chip = _hw.get("chip_family") or _hw.get("board") or "?"
                _rmdl = _hw.get("real_model") or ""
                _mdl = _hw.get("model") or "?"
                if _hw.get("spoofed_rom"):
                    last_msg = (
                        f"ROM Box P30 giả model '{_mdl}' trên {_chip}"
                        + (f" (mã thật {_rmdl})" if _rmdl else "")
                        + f" · chặn adb root (dbg={_hw.get('debuggable') or '0'}, bl={_hw.get('flash_locked') or '?'}) → ROM Tool không khớp kho-rom. Cần nạp Magisk qua TWRP hoặc thêm ROM gốc Samsung {_rmdl or _chip} vào kho-rom trên {NODE_ID}."
                    )
                else:
                    last_msg = f"Thiếu điều kiện ROM Tool ({', '.join(wait_blk_codes)}): {last_msg}"
                try:
                    with open(cancel_path, "w", encoding="utf-8") as cf:
                        cf.write("cancel\n")
                except Exception:
                    pass
                try: proc.terminate()
                except Exception: pass
                try: proc.wait(timeout=10)
                except Exception:
                    try: proc.kill()
                    except Exception: pass
                rc = 2
                break
            if (now_t - t0) > max_total_s:
                last_msg = last_msg or f"quá thời gian tối đa ({AUTO_ROOT_WAIT_H + 1:g} giờ)"
                print(f"[máy thật] ⚠ {lb}: tự root quá hạn → dừng tiến trình ROM Tool")
                try: proc.kill()
                except Exception: pass
                try: proc.wait(timeout=15)
                except Exception: pass
                rc = proc.returncode if proc.returncode is not None else 1
                break
            if not force and not cancel_sent and (now_t - last_dev_t) >= AUTO_ROOT_DEV_POLL_S:
                last_dev_t = now_t
                cur_devs = real_devs(force=True)
                cur = cur_devs.get(d["id"]) if isinstance(cur_devs, dict) else None
                # 05/12: web lỗi / chưa đọc được kho (danh sách rỗng) → KHÔNG huỷ (đang nạp dở mà huỷ là máy kẹt Download mode)
                if cur_devs and (cur is None or cur.get("status") != (d.get("status") or "new") or cur.get("phone_id") != d.get("phone_id")):   # 08/12: so với lúc bắt đầu (máy admin thuê thử root được)
                    cancel_sent = True
                    try:
                        with open(cancel_path, "w", encoding="utf-8") as cf:
                            cf.write("cancel\n")
                    except Exception:
                        pass
                    print(f"[máy thật] {lb}: admin đổi trạng thái → tạo file huỷ tự root")
            time.sleep(AUTO_ROOT_POLL_S)

        _poll_status(allow_note=False)
        _rl["root_chk"].pop(sr, None); _rl.setdefault("chk_last", {}).pop(sr, None)

        if rc == 0:
            _real_set(d["id"], {"note": "✅ Đã tự root (Magisk) — đang chuẩn bị máy"}, note_cond)
            print(f"[máy thật] ✅ {lb}: đã tự root (Magisk) — đang chuẩn bị máy")
            notify(f"✅ Máy thật <b>{lb}</b> ({NODE_ID}) đã tự root (Magisk) xong — đang chuẩn bị máy.")
            real_do_prep(d, sr)
            if force:
                try: real_do_pif(d, sr)
                except Exception: pass
        elif rc in (5, 6):
            # 05/12: máy này / máy khác đang được 1 tiến trình ROM Tool khác root (VD cloudphoned vừa khởi động lại) → 10 phút nữa xem lại
            _rl["root_try"][sr] = time.time() - 6 * 3600 + 600
            _real_set(d["id"], {"note": f"🔓 Chờ lượt tự root: {last_msg or 'đang có tiến trình root khác'}"[:400]}, note_cond)
            print(f"[máy thật] {lb}: chờ lượt tự root (mã {rc}) — 10 phút nữa xem lại")
        else:
            _rl["root_try"][sr] = time.time()
            why = last_msg or f"mã thoát {rc}"
            note = f"⚠ Tự root chưa xong: {why}"[:400]
            _real_set(d["id"], {"note": note}, note_cond)
            print(f"[máy thật] ⚠ {lb}: {note}")
            notify(f"⚠ Máy thật <b>{lb}</b> ({NODE_ID}) tự root chưa xong (mã {rc}): {why[:250]}")
    except Exception as e:
        _rl["root_chk"].pop(sr, None)
        _rl["root_try"][sr] = time.time()
        note = f"⚠ Tự root chưa xong: {e}"[:400]
        _real_set(d["id"], {"note": note}, note_cond)
        print(f"[máy thật] ⚠ {lb}: lỗi chạy tự root: {e!r}")
        notify(f"⚠ Máy thật <b>{lb}</b> ({NODE_ID}) lỗi khởi chạy tự root: {str(e)[:200]}")
    finally:
        if log_fp is not None:
            try: log_fp.close()
            except Exception: pass
        with _rl["lock"]:
            if _rl.get("rooting") == sr:
                _rl["rooting"] = None

def real_perf_pct():
    """05/12 15:15: % hiệu năng tối đa của máy thật — admin chỉnh trên web (Máy thật › ⚡ Hiệu năng tối đa → settings.real_perf_pct, 50–100).
    Web chưa đặt / giá trị hỏng → REAL_PERF_PCT trong cloudphone.conf (mặc định 85)."""
    v = _site_data(60).get("real_perf_pct")
    try:
        if v not in (None, "", True, False): return int(max(50, min(100, round(float(v)))))
    except (TypeError, ValueError): pass
    return REAL_PERF_PCT

def _real_perf_sync():
    """Mức % trên web đổi → đặt lại realphone.PERF_PCT + kiểm lại cbguard mọi máy ngay lượt này (install_guard thấy khác % → cài lại)."""
    if realphone is None or not REAL_GUARD: return
    p = real_perf_pct()
    if realphone.PERF_PCT != p:
        print(f"[máy thật] ⚡ hiệu năng tối đa {realphone.PERF_PCT}% → {p}% — áp lại cbguard cho mọi máy")
        realphone.PERF_PCT = p; _rl["guard_t"].clear()

REAL_TAKE_S = 180
def real_take_ok(row, me, t_now=None):
    """19/12 #385 · Hàm thuần: bo đang cắm ở máy chủ này mà kho ghi máy chủ khác → nhận về được không.
    Chỉ khi không có khách thuê và máy chủ cũ đã không thấy bo ≥ 3 phút (nó báo last_seen mỗi 30 giây)."""
    if not isinstance(row, dict) or row.get("phone_id") or row.get("node") == me or row.get("status") not in ("new", "ready", "maint"): return False
    try: return (t_now or time.time()) - parse_dt(row.get("last_seen")).timestamp() >= REAL_TAKE_S
    except Exception: return not row.get("last_seen")

def real_auto_tick(seen, devs):
    """Gọi từ real_tick (30 giây / lần)."""
    try: _real_perf_sync()
    except Exception as e: print("   máy thật: lỗi đọc % hiệu năng trên web:", e)
    by_sr = {d.get("serial"): d for d in devs.values() if d.get("serial")}
    _rl["rong"] = {sr for sr, d in by_sr.items() if not d.get("phone_id") and d.get("status") in ("new", "ready", "maint", "off")}   # 02/01r10: máy trống, cho luồng canh gỡ ép ngủ
    try: _real_take_reqs(devs)
    except Exception as e: print("   máy thật: lỗi đọc yêu cầu từ web:", e)
    # a) cắm máy mới chưa có trong kho → tự thêm ở trạng thái 🆕 Mới (chưa bán)
    if REAL_AUTO_ADD:
        for sr, v in seen.items():
            if _is_lan_addr(sr): continue
            if v.get("state") != "device" or sr in by_sr or _rl["busy"].get(sr) == "root": continue
            if time.time() - _rl["add_try"].get(sr, 0) < 600: continue
            _rl["add_try"][sr] = time.time()
            mid = _real_model_id(v.get("model"))
            if not mid: continue
            try:
                old = sb("GET", f"real_devices?serial=eq.{urllib.parse.quote(sr, safe='')}&select=id,node,status,phone_id,last_seen,label")
                if old:                                          # đã có ở máy chủ khác
                    o = old[0]
                    if not real_take_ok(o, NODE_ID):
                        _rl["add_try"][sr] = time.time() - 480   # bo vừa cắm sang → 2 phút nữa xem lại
                        continue
                    sb("PATCH", f"real_devices?id=eq.{o['id']}&node=eq.{urllib.parse.quote(str(o.get('node') or ''), safe='')}&phone_id=is.null",
                       {"node": NODE_ID, "status": "new", "note": f"Chuyển từ {o.get('node')} sang khi cắm box (19/12) — đang tự chuẩn bị",
                        "updated_at": now().isoformat()}, {"Prefer": "return=minimal"})
                    _rbase_set(sr, baseline=None, ready_ver=None)
                    print(f"[máy thật] 🔁 {o.get('label') or sr}: nhận về từ {o.get('node')} → tự chuẩn bị")
                    notify(f"🔁 <b>{NODE_ID}</b>: đã nhận máy thật <b>{o.get('label') or sr}</b> từ {o.get('node')}, đang tự chuẩn bị.")
                    real_devs(force=True); continue
                why = _real_own(sr)                              # 31/12r4 · #144: điện thoại dùng riêng → không tự biến thành máy cho thuê
                if why is None:
                    _rl["add_try"][sr] = time.time() - 480; continue       # 2 phút nữa xem lại
                if why:
                    if sr not in _rl.setdefault("own_told", set()):
                        _rl["own_told"].add(sr)
                        print(f"[máy thật] 📵 {real_short(sr)}: {why} → không tự thêm vào kho")
                        notify(f"📵 <b>{NODE_ID}</b>: vừa cắm điện thoại <b>{v.get('model') or '?'}</b> nhưng {why} → không tự đưa vào kho cho thuê. Muốn cho thuê: web admin › 📱 Máy thật › Máy đang cắm › ➕ Thêm.")
                    continue
                lab = {"s10": "Galaxy S10", "s9": "Galaxy S9", "s7": "Galaxy S7"}.get(mid, mid) + " · " + real_short(sr)
                sb("POST", "real_devices", {"model_id": mid, "label": lab, "node": NODE_ID, "serial": sr, "status": "new",
                                            "note": "Tự thêm khi cắm máy (05/12) — kiểm rồi bấm ✅ Sẵn sàng"}, {"Prefer": "return=minimal"})
                print(f"[máy thật] 🆕 tự thêm vào kho: {lab} ({mid})")
                notify(f"🆕 <b>{NODE_ID}</b>: đã tự thêm máy thật <b>{lab}</b> vào kho (trạng thái Mới — chưa bán). Kiểm rồi bấm ✅ Sẵn sàng.")
                real_devs(force=True)
            except Exception as e: print("   máy thật: lỗi tự thêm kho:", e)
    # b) máy trong kho đang cắm: làm tiếp việc dọn dở · tự root máy mới · chuẩn bị lần đầu · ngủ đông khi rảnh
    for d in devs.values():
        sr = d.get("serial")
        if not sr or seen.get(sr, {}).get("state") != "device" or _rl["busy"].get(sr) or _real_ext_busy(sr): continue
        st = d.get("status"); b = _rbase_get(sr)
        # 14/12j · #162 + 14/12l · #169 + 14/12m · #170: máy về Cần reset (maint) sau thu hồi / hết thuê → tự chạy làm trắng & tự về ✅ Sẵn sàng A→Z
        _ended = str(d.get("ended_at") or "")
        _note_s = str(d.get("note") or "")
        _retry_prev = bool(REAL_AUTO and _note_s.startswith("🧹 Dọn tự động chưa đạt") and b.get("wipe_ver") != "15.12r1")
        _retry_unwiped = bool(REAL_AUTO and _ended and not b.get("wipe_ok") and b.get("wipe_ver") != "15.12r1")
        _stuck_wipe = bool(REAL_AUTO and (_note_s.startswith("⏳ Đang tự làm trắng") or _note_s.startswith("🧹 Chờ máy kết nối")))
        _need_auto_wipe = bool(
            st == "maint" and not d.get("phone_id") and REAL_WIPE and (
                b.get("wipe_pending")
                or _retry_prev
                or _retry_unwiped
                or _stuck_wipe
                or (REAL_AUTO and _ended and _ended != str(b.get("wiped_ended_at") or "")
                    and not _note_s.startswith("🧹 Dọn tự động chưa đạt"))
            )
        )
        if _need_auto_wipe:
            real_job(sr, "wipe", lambda d=d: real_do_wipe(d)); continue
        # 08/12 (Claude): cắm máy là tự kiểm — máy ROOT ĐƯỢC (S7/S9/S10 bản F/N/K…, không phải bản Mỹ khoá bootloader) mà CHƯA root
        # → tự root + cài Magisk bằng ROM Tool, kể cả máy đã chuẩn bị (✅ Sẵn sàng chưa root → kéo về 🆕, không bán máy chưa root).
        sv = seen.get(sr) or {}
        real_adbwd_note_via(sr, sv.get("via"), rented=bool(st not in ("new", "ready", "maint") or d.get("phone_id")))
        # 14/12d: Odin nạp ROM chỉ hoạt động qua cáp USB — máy đang nối thuần LAN (Box P30 OTG) thì không tự gọi Odin
        rootable = bool(AUTO_ROOT and realphone and realphone.root_supported(sv.get("model") or "") and sv.get("via") != "lan")
        if rootable and st == "ready" and not d.get("phone_id") and b.get("baseline") and _romtool_ok():
            chk = _rl["root_chk"].get(sr)
            if not chk or (time.time() - chk[1]) >= 600:
                real_job(sr, "rchk", lambda sr=sr: _real_check_root(sr)); continue
            if chk[0] == "none" and time.time() - _rl["root_try"].get(sr, 0) >= 6 * 3600:
                _real_set(d["id"], {"status": "new", "note": "🔓 Máy root được nhưng chưa root → hệ thống tự root + cài Magisk"},
                          "&status=eq.ready&phone_id=is.null")
                print(f"[máy thật] 🔓 {d.get('label') or sr}: root được nhưng chưa root → kéo về 🆕 để tự root")
                d = dict(d, status="new"); st = "new"
        # 08/12 (Claude): chủ dặn "máy có khách mà chỉ là admin thuê thử thì vẫn ưu tiên làm" → máy admin đang thuê, root được, chưa root,
        # có ROM Tool, pin ≥ REAL_ROOT_MIN_BAT → tự root luôn (không đổi trạng thái đơn thuê). Khách thật đang thuê → KHÔNG đụng.
        if rootable and st == "rented" and d.get("phone_id") and _romtool_ok() and _rl.get("rooting") is None                 and time.time() - _rl["root_try"].get(sr, 0) >= 6 * 3600 and _real_admin_rent(d):
            chk = _rl["root_chk"].get(sr)
            if not chk or (time.time() - chk[1]) >= 600:
                real_job(sr, "rchk", lambda sr=sr: _real_check_root(sr)); continue
            pin = (_real["bat"].get(sr) or (None, 0))[0]
            if chk[0] == "none" and (pin is None or pin >= REAL_ROOT_MIN_BAT):
                with _rl["lock"]:
                    if _rl.get("rooting") is None:
                        _rl["rooting"] = sr
                if _rl.get("rooting") == sr:
                    print(f"[máy thật] 🔓 {d.get('label') or sr}: admin đang thuê thử → vẫn tự root + Magisk")
                    if not real_job(sr, "root", lambda d=d, sr=sr: real_do_root(d, sr)):
                        with _rl["lock"]:
                            if _rl.get("rooting") == sr:
                                _rl["rooting"] = None
                    continue
        _wait_root = False
        if st == "new" and not d.get("phone_id") and rootable and (not b.get("baseline") or _romtool_ok()):
            if True:
                now_ts = time.time()
                chk = _rl["root_chk"].get(sr)
                if not chk or (now_ts - chk[1]) >= 600:
                    real_job(sr, "rchk", lambda sr=sr: _real_check_root(sr)); continue
                dec = real_root_decide(dict(d, baseline=None), sv, chk[0], now_ts, _rl, AUTO_ROOT, _romtool_ok())
                if dec == "root":
                    pin = (_real["bat"].get(sr) or (None, 0))[0]
                    if pin is not None and pin < REAL_ROOT_MIN_BAT:
                        if sr not in _rl.setdefault("root_bat", set()):
                            _rl.setdefault("root_bat", set()).add(sr)
                            _real_set(d["id"], {"note": f"🔋 Chờ pin ≥ {REAL_ROOT_MIN_BAT}% để tự root (đang {pin}%) — cứ cắm sạc"}, "&status=eq.new")
                            print(f"[máy thật] 🔋 {d.get('label') or sr}: pin {pin}% < {REAL_ROOT_MIN_BAT}% → chờ sạc rồi mới tự root")
                        dec = "wait"
                    else:
                        _rl.setdefault("root_bat", set()).discard(sr)
                if dec == "wait" and b.get("baseline"):
                    _wait_root = True
                    dec = "skip"                 # máy đã chuẩn bị: chờ root thì vẫn chạy tiếp khoá màn chính / cbguard / im loa bên dưới
                if dec == "root":
                    with _rl["lock"]:
                        if _rl.get("rooting") is not None:
                            continue
                        _rl["rooting"] = sr
                    if not real_job(sr, "root", lambda d=d, sr=sr: real_do_root(d, sr)):
                        with _rl["lock"]:
                            if _rl.get("rooting") == sr:
                                _rl["rooting"] = None
                    continue
                if dec == "warn_no_tool":
                    _rl["root_warned"].add(sr)
                    lb = d.get("label") or sr
                    _real_set(d["id"], {"note": "⚠ Máy chưa root — máy chủ chưa có ROM Tool (ROMTOOL_DIR)"}, "&status=eq.new")
                    notify(f"⚠ Máy thật <b>{lb}</b> ({NODE_ID}) chưa root — máy chủ chưa có ROM Tool (ROMTOOL_DIR).")
                elif dec == "wait":
                    continue
                if b.get("baseline"):
                    pass                         # đã có ảnh gốc → không chuẩn bị lại, đi tiếp các việc giữ máy
        if st in ("new", "ready") and not d.get("phone_id") and not b.get("baseline") and _rl.get("rooting") != sr:
            if time.time() - _rl["prep_try"].get(sr, 0) >= 1800:
                _rl["prep_try"][sr] = time.time()
                real_job(sr, "prep", lambda d=d, sr=sr: real_do_prep(d, sr)); continue
        # 05/12 15:01: cbguard — 10 phút kiểm 1 lần (đúng bản + đang chạy thì chỉ 1 lệnh đọc), kể cả máy đang thuê: không làm gián đoạn khách
        if REAL_GUARD and b.get("baseline") and st in ("new", "ready", "rented", "maint") and time.time() - _rl["guard_t"].get(sr, 0) >= (60 if (real_adb_off_changed(d, sr) or real_ram_changed(d, sr)) else 600):
            _rl["guard_t"][sr] = time.time(); _rl["guard_off"].discard(sr)
            real_job(sr, "guard", lambda d=d, sr=sr: real_guard_job(d, sr)); continue
        # 21/12r4 · #39: canh adbd treo khi Box chuyển USB → LAN — máy rảnh, đã chuẩn bị; chưa tới lượt thì bỏ qua
        if st in ("new", "ready", "maint") and not d.get("phone_id") and b.get("baseline") and _rl.get("rooting") != sr and real_adbwd_due(sr):
            real_job(sr, "adbwd", lambda d=d, sr=sr: real_adbwd_fix(d, sr)); continue
        # 21/12r1 · #392: nhịp quét 60 Hz — máy rảnh + máy đang thuê lúc không ai xem (21/12r9: có người xem → dời 2 phút, KHÔNG chiếm vòng)
        if st in ("new", "ready", "maint", "rented") and b.get("baseline") and _rl.get("rooting") != sr and real_vsync_due(sr):
            _vs_r = bool(st == "rented" or d.get("phone_id"))
            if _vs_r and _real_viewed(sr):
                _vs["due"][sr] = time.time() + 120
            elif (not _vs_r or _vs_has_ok()) and real_job(sr, "vsync", lambda d=d, sr=sr: real_vsync_fix(d, sr)):
                continue
        # 21/12r8 · #48 #49: tự lấy kho & cập nhật WebView + Chrome — máy rảnh + máy đang thuê lúc rảnh (đang có người xem → dời 2 phút, KHÔNG chiếm lượt việc khác)
        if st in ("new", "ready", "maint", "rented") and b.get("baseline") and _rl.get("rooting") != sr and real_web_due(sr):
            if (st == "rented" or d.get("phone_id")) and _real_viewed(sr):
                _wb["due"][sr] = time.time() + 120
            elif real_job(sr, "web", lambda d=d, sr=sr: real_web_fix(d, sr)):
                continue
        if REAL_AUTO and st == "off" and not d.get("phone_id") and sr not in _rl["guard_off"]:
            _rl["guard_off"].add(sr); _rl["guard_t"].pop(sr, None)
            def _off(sr=sr):
                dv = real_devobj(sr); dv.remove_guard()
                if REAL_HOME_LOCK and hasattr(dv, "unlock_home"): dv.unlock_home()   # 08/12: máy 🚫 Tắt hẳn → trả lại màn chính gốc
            real_job(sr, "guard_off", _off); continue
        # 27/12r1 · #86: bo MỚI cắm (chưa đăng info lần nào từ lúc dịch vụ chạy) → đăng « còn thiếu gì » + box / khe / mạng NGAY
        #   (trước: việc chk đứng cuối chuỗi → bo mới cắm 15–20 phút vẫn chưa hiện ở Kiểm box). Máy đang thuê giữ nhịp cũ (không thêm ADB lúc chơi game).
        if (realphone and hasattr(realphone, "device_checklist") and _rl.get("rooting") != sr
                and not (st == "rented" or d.get("phone_id")) and sr not in _rl.setdefault("chk_t", {})):
            _rl["chk_t"][sr] = time.time()
            real_job(sr, "chk", lambda d=d, sr=sr: _real_publish_check(d, sr)); continue
        # 05/12d: máy thật im tuyệt đối (loa + rung + PLAY_AUDIO đồng hồ) cho MỌI máy trong kho đang cắm
        # (new / ready / rented / maint / off), mỗi REAL_MUTE_EVERY (180 giây; máy ĐANG THUÊ giãn REAL_MUTE_RENTED_EVERY=900s + chế độ nhẹ).
        # Nghiệm thu: đặt TRƯỚC khối root toàn máy — khối đó `continue` mỗi vòng 30 giây với máy thuê có cờ nên khối im loa đặt sau sẽ không bao giờ tới.
        _is_rented = bool(st == "rented" or d.get("phone_id"))
        _mute_gap = REAL_MUTE_RENTED_EVERY if _is_rented else REAL_MUTE_EVERY
        if REAL_MUTE and _rl.get("rooting") != sr and time.time() - _rl["mute_t"].get(sr, 0) >= _mute_gap:
            _rl["mute_t"][sr] = time.time()
            def _do_mute(sr=sr, _is_rented=_is_rented):
                dv_m = real_devobj(sr)
                try: dv_m.mute(rented=_is_rented)
                except TypeError: dv_m.mute()
            real_job(sr, "mute", _do_mute); continue
        # 14/12m · #170: máy new đã có baseline từ bản cũ & REAL_AUTO_READY=1 → tự kiểm + khoá dọc + lên ✅ Sẵn sàng 1 lần
        if st == "new" and not d.get("phone_id") and b.get("baseline") and REAL_AUTO_READY and not _wait_root and _rl.get("rooting") != sr and b.get("ready_ver") != "14.12m":
            _rl["prep_try"][sr] = time.time()
            real_job(sr, "prep", lambda d=d, sr=sr: real_do_prep(d, sr)); continue
        # 05/12 · F: root toàn máy — máy đang thuê có cờ → thêm policy ALLOW cho app mới cài mỗi vòng (~30 giây) — Magisk 31.1 từ chối im lặng uid chưa có policy, không hỏi app
        if st == "rented" and d.get("phone_id") and time.time() - _rl["rootall_t"].get(sr, 0) >= 25:
            try:
                import realtools as _rt
                if _rt.real_rootall_get(REAL_ROOTALL_F, sr):
                    _rl["rootall_t"][sr] = time.time()
                    def _sync_ra(sr=sr, _rt=_rt, d=d):
                        try:
                            sh_r = lambda c, t=20: real_adb(sr, "shell", c, timeout=t)[1]
                            n_add = _rt.real_rootall_sync(sh_r)
                            if n_add:
                                print(f"[máy thật] 🔓 {sr}: tự thêm quyền root cho {n_add} app mới")
                            if REAL_HOME_LOCK and time.time() - _rl.setdefault("home_t", {}).get(sr, 0) >= REAL_HOME_LOCK_RENTED_S:
                                _rl.setdefault("home_t", {})[sr] = time.time(); _real_home_lock(sr, False, rented=True)     # 08/12 + 15/12a: máy thuê — không bấm Home
                            if realphone and hasattr(realphone, "device_checklist") and time.time() - _rl.setdefault("chk_t", {}).get(sr, 0) >= REAL_CHECK_RENTED_S:
                                _rl["chk_t"][sr] = time.time(); _real_publish_check(d, sr)          # 08/12: … và đăng « còn thiếu gì » lên web
                        except Exception as e:
                            print(f"[máy thật] lỗi đồng bộ root toàn máy {sr}: {e!r}")
                    real_job(sr, "rootall", _sync_ra); continue
            except Exception as e:
                print(f"   máy thật: lỗi kiểm cờ root toàn máy {sr}: {e}")
        # 08/12 (Claude): KHOÁ MÀN CHÍNH bắt buộc — mọi máy trong kho đang cắm (kể cả đang thuê, máy không root):
        # máy rảnh 1 phút/lần · máy ĐANG THUÊ 10 phút/lần (go_home=False, 1 lệnh đọc nhẹ, không bấm Home đá văng game).
        _home_gap = REAL_HOME_LOCK_RENTED_S if _is_rented else REAL_HOME_LOCK_S
        if REAL_HOME_LOCK and _rl.get("rooting") != sr and b.get("baseline") and st in ("new", "ready", "rented", "maint") and time.time() - _rl.setdefault("home_t", {}).get(sr, 0) >= _home_gap:
            _rl.setdefault("home_t", {})[sr] = time.time()
            real_job(sr, "home", lambda sr=sr, bg=(st != "rented" and not d.get("phone_id")): _real_home_lock(sr, bg, rented=not bg)); continue
        # 15/12a · #184: máy đang thuê chưa áp cấu hình chống văng game 15.12a → áp 1 lần nhẹ trong nền (đặt sau mute/rootall/home để không chen các vòng ưu tiên)
        _stab_ver = getattr(realphone, "REAL_GAME_STAB_VER", "15.12a") if realphone else "15.12a"
        if _is_rented and realphone is not None and _rl.get("rooting") != sr and b.get("stab_ver") != _stab_ver and time.time() - _rl.setdefault("stab_try", {}).get(sr, 0) >= 600:
            _rl["stab_try"][sr] = time.time()
            def _do_stab(sr=sr, _sv=_stab_ver):
                dv_s = real_devobj(sr)
                if hasattr(dv_s, "optimize_game_stability"):
                    res_s = dv_s.optimize_game_stability()
                    if res_s.get("ok"):
                        _rbase_set(sr, stab_ver=_sv)
                        print(f"[máy thật] 🎮 {sr}: đã áp tối ưu chống văng game ({_sv})")
            real_job(sr, "stab", _do_stab); continue
        # 17/12r2 · #210: (A) Tự sửa 1 lần khi lên bản 17.12r2 trên mọi máy CHƯA thuê: bật lại gói `-3` đang bị tắt
        # (không thuộc sổ chặn và không thuộc nhóm chặn đang bật) rồi gộp vào baseline + ghi cờ `fix_ver="17.12r2"`.
        # (B) Định kỳ ≥ 10 phút/lần trên máy CHƯA thuê (new/ready/maint, không đang dọn/wipe): gộp `pm list packages -3` vào `baseline.user_pkgs`.
        _rbm = globals().get("real_block")
        _keep_ok = real_keep_idle_ok(d, b, need_auto_wipe=_need_auto_wipe)
        if _rbm is not None and _keep_ok and b.get("baseline") and _rl.get("rooting") != sr \
                and b.get("fix_ver") != REAL_KEEP_FIX_VER \
                and time.time() - _rl.setdefault("fix1712r2_try", {}).get(sr, 0) >= 300:
            _rl["fix1712r2_try"][sr] = time.time()
            def _do_fix_1712r2(d=d, sr=sr, _rbm=_rbm):
                sh_k = lambda c, t=25: real_adb(sr, "shell", c, timeout=t)[:2]
                cur_b = (_rbase_get(sr).get("baseline") or {})
                res_k = _rbm.keep_and_reenable_apps(
                    sh_k, serial=sr, baseline_obj=cur_b,
                    state_path=REAL_BLOCK_STATE_F, cfg=real_block_cfg(),
                    enable_disabled=True,
                )
                if res_k.get("ok"):
                    _rbase_set(sr, baseline=res_k["baseline"], fix_ver=REAL_KEEP_FIX_VER)
                    _rl.setdefault("keep_t", {})[sr] = time.time()
                    lb_k = d.get("label") or sr
                    en_k = res_k.get("enabled") or []
                    ad_k = res_k.get("added") or []
                    if en_k or ad_k:
                        print(f"[máy thật] 📌 {lb_k}: tự sửa 17.12r2 — bật lại {len(en_k)} app ({', '.join(en_k[:5])}), gộp +{len(ad_k)} app vào baseline")
            real_job(sr, "fix1712r2", _do_fix_1712r2); continue
        if _rbm is not None and _keep_ok and b.get("baseline") and _rl.get("rooting") != sr \
                and time.time() - _rl.setdefault("keep_t", {}).get(sr, 0) >= REAL_KEEP_SYNC_S:
            _rl["keep_t"][sr] = time.time()
            def _do_keep_sync(d=d, sr=sr, _rbm=_rbm):
                sh_k = lambda c, t=25: real_adb(sr, "shell", c, timeout=t)[:2]
                cur_b = (_rbase_get(sr).get("baseline") or {})
                res_k = _rbm.keep_and_reenable_apps(
                    sh_k, serial=sr, baseline_obj=cur_b,
                    state_path=REAL_BLOCK_STATE_F, cfg=real_block_cfg(),
                    enable_disabled=False,
                )
                if res_k.get("ok") and res_k.get("added"):
                    _rbase_set(sr, baseline=res_k["baseline"])
                    lb_k = d.get("label") or sr
                    print(f"[máy thật] 📌 {lb_k}: gộp +{len(res_k['added'])} app cài sẵn vào baseline ({', '.join(res_k['added'][:5])})")
            real_job(sr, "keep", _do_keep_sync); continue
        # 17/12r1 · C1: Chặn ứng dụng (suspend/disable, KHÔNG gỡ) + tự mở chặn theo sổ `logs/real-block-state.json`
        # - Khi tắt / bỏ chọn (mode=pick) / thêm vào allow: mở chặn đúng gói trong sổ + xoá DNS ngay khi phát hiện.
        # - Máy đang thuê: quét định kỳ cách nhau ≥ REAL_MUTE_RENTED_EVERY (900s) và bỏ qua trong cửa sổ yên 15.12a (stab).
        if _rbm is not None and _rl.get("rooting") != sr:
            _do_blk_now = False
            if _rbm.has_state_entries(REAL_BLOCK_STATE_F, sr):
                _rbc_chk = real_block_cfg()
                if _rbm.needs_unblock(_rbc_chk, sr, REAL_BLOCK_STATE_F, baseline_pkgs=b.get("baseline")):
                    _do_blk_now = True
            if not _do_blk_now and _rl.get("dns_set", {}).get(sr):
                _rbc_chk = real_block_cfg()
                _want_d = _rbc_chk.get("dns", "") if _rbm.applies_to_device(_rbc_chk, sr) else ""
                if _want_d != _rl["dns_set"].get(sr, ""):
                    _do_blk_now = True
            if not _do_blk_now and _is_rented and b.get("stab_ver") == _stab_ver:
                _blk_last = _rl.setdefault("blk_t", {}).get(sr, 0)
                if _blk_last == 0 and _rl["mute_t"].get(sr, 0) > 0:
                    _blk_last = _rl["mute_t"][sr]
                    _rl["blk_t"][sr] = _blk_last
                if time.time() - _blk_last >= max(REAL_MUTE_RENTED_EVERY, REAL_BLOCK_RENTED_S):
                    _do_blk_now = True
            if _do_blk_now:
                _rl.setdefault("blk_t", {})[sr] = time.time()
                def _do_rblock(d=d, sr=sr, _rbm=_rbm, _base=b.get("baseline"), _rented=_is_rented):
                    rbc = real_block_cfg()
                    sh_b = lambda c, t=25: real_adb(sr, "shell", c, timeout=t)[:2]
                    lb_b = d.get("label") or sr
                    res_b = _rbm.scan_and_remove(
                        sh_b, cfg=rbc, log_path=REAL_BLOCK_LOG_F, serial=sr, label=lb_b,
                        state_path=REAL_BLOCK_STATE_F, baseline_pkgs=_base,
                    )
                    try:
                        _real_run_sec(d, sr, sh_b, rbc, rented=_rented)
                    except Exception as esec:
                        print(f"[máy thật] ⚠ {lb_b}: lỗi quét bảo mật sec: {esec!r}")
                    if _rented:                                    # #247: máy đang thuê đọc mã GSF (tự cài app trợ giúp nếu thiếu) cùng nhịp ≥ 900s này
                        try:
                            if _real_gsf_due(sr, d, is_rented=True):
                                _rl.setdefault("gsf_t", {})[sr] = time.time()
                                _real_gsf_update(d, sr)
                        except Exception as egsf:
                            print(f"[máy thật] {lb_b}: lỗi đọc mã GSF: {egsf!r}")
                        try:                                       # #245/#253/#258: tự làm mới CH Play kèm nhịp rblock (không tạo job ADB mới)
                            _gf_st, _gf_reg_at = _real_gfix_due_for(d, sr)
                            if _gf_st > 0:
                                _real_gfix_run(d, sr, _gf_st, _gf_reg_at, rented=True)
                        except Exception as egfix:
                            print(f"[máy thật] {lb_b}: lỗi tự làm mới CH Play: {egfix!r}")
                    want_dns = rbc.get("dns", "") if _rbm.applies_to_device(rbc, sr) else ""
                    prev_dns = _rl.setdefault("dns_set", {}).get(sr, "")
                    if want_dns != prev_dns:
                        if want_dns:
                            _rbm.apply_private_dns(sh_b, want_dns)
                        elif not res_b.get("dns_cleared"):
                            _rbm.clear_private_dns(sh_b)
                        _rl["dns_set"][sr] = want_dns
                    elif res_b.get("dns_cleared"):
                        _rl.setdefault("dns_set", {}).pop(sr, None)
                    unblk = res_b.get("unblocked") or []
                    if unblk:
                        upkgs = ", ".join(f"{x['pkg']} ({x['action']})" for x in unblk[:5])
                        print(f"[máy thật] 🔓 {lb_b}: đã mở chặn {len(unblk)} app theo sổ: {upkgs}")
                    rem = res_b.get("blocked") or res_b.get("removed") or []
                    if rem:
                        hist = _rl.setdefault("blocked_hist", {})
                        hist[sr] = _rbm.update_blocked_history(hist.get(sr), rem, limit=5)
                        _rl.setdefault("chk_t", {}).pop(sr, None)
                        _rl.setdefault("chk_last", {}).pop(sr, None)
                        pkgs_s = ", ".join(f"{x['pkg']} ({x['cat']})" for x in rem[:5])
                        print(f"[máy thật] 🚫 {lb_b}: đã tạm khoá {len(rem)} app bị chặn: {pkgs_s}")
                        if real_said("rblk:" + sr, 600):
                            notify(f"🚫 <b>{NODE_ID}</b> · Máy thật <b>{lb_b}</b>: tự tạm khoá {len(rem)} ứng dụng bị chặn — {pkgs_s}.")
                real_job(sr, "rblock", _do_rblock); continue
        # #241/#242: Bảo mật (adb_wifi + adbtools + a11y) chạy trên MỌI máy online (thuê hay rảnh)
        #   17/12r15: chỉ máy RẢNH; máy ĐANG THUÊ quét kèm job rblock (≥ 900s, sau cửa sổ yên 15.12a) — không bắn thêm job ADB làm giật game khách (kiểm 15/12a 5c).
        if _rbm is not None and hasattr(_rbm, "scan_sec") and not _is_rented and _rl.get("rooting") != sr and not _real_ext_busy(sr) \
                and time.time() - _rl.setdefault("sec_t", {}).get(sr, 0) >= REAL_SEC_SCAN_S:
            _rl["sec_t"][sr] = time.time()
            def _do_rsec(d=d, sr=sr, _rented=_is_rented):
                rbc = real_block_cfg()
                sh_s = lambda c, t=25: real_adb(sr, "shell", c, timeout=t)[:2]
                _real_run_sec(d, sr, sh_s, rbc, rented=_rented)
            real_job(sr, "rsec", _do_rsec); continue
        _viewed = _real_viewed(sr)                             # 19/12 #386: đang có người xem → không ngủ; xem xong 5 phút mới ngủ lại
        if _viewed: _rl["slept"].discard(sr)
        if st in ("new", "ready", "maint", "off") and not d.get("phone_id") and sr not in _rl["slept"] and not _viewed and not _real_ext_busy(sr):
            _rl["slept"].add(sr)
            real_job(sr, "sleep", lambda sr=sr: _real_sleep(sr)); continue
        # #245: tối đa 1 lần / 6 giờ / máy đọc GSF và gộp vào real_devices.info.gsf
        #   17/12r15: máy đang thuê đọc GSF kèm job rblock (cùng nhịp ≥ 900s).
        if not _is_rented and _rl.get("rooting") != sr and _real_gsf_due(sr, d, is_rented=_is_rented, busy=_real_ext_busy(sr)):
            _rl.setdefault("gsf_t", {})[sr] = time.time()
            real_job(sr, "rgsf", lambda d=d, sr=sr: _real_gsf_update(d, sr)); continue
        # #245/#253/#258: máy RẢNH tự làm mới CH Play theo lịch 3 lượt sau khi admin tick đã đăng ký GSF
        if not _is_rented and _rl.get("rooting") != sr and not _real_ext_busy(sr):
            try:
                _gf_st, _gf_reg_at = _real_gfix_due_for(d, sr)
            except Exception:
                _gf_st, _gf_reg_at = 0, ""
            if _gf_st > 0:
                _rl.setdefault("gfix_t", {})[sr] = time.time()       # chặn đặt lại job trong 600 s kể cả khi job lỗi giữa chừng
                real_job(sr, "rgfix", lambda d=d, sr=sr, st=_gf_st, ra=_gf_reg_at: _real_gfix_run(d, sr, st, ra, rented=False)); continue
        # 17/12r3 · #212: mỗi ≥ 6 giờ (và lúc máy mới cắm) ghi trạng thái chứng nhận ROM vào real_devices.info.cert (merge, giữ các khoá khác)
        if _rl.get("rooting") != sr and _real_cert_due(sr, d, is_rented=_is_rented, quiet_ok=(not _is_rented or b.get("stab_ver") == _stab_ver), busy=_real_ext_busy(sr)):
            _rl.setdefault("cert_t", {})[sr] = time.time()
            real_job(sr, "rcert", lambda d=d, sr=sr: _real_cert_update(d, sr)); continue
        # 08/12 (Claude): 2 phút / máy (máy ĐANG THUÊ 10 phút) đăng « còn thiếu gì + cách làm » lên web admin › 📱 Máy thật (real_devices.info)
        _chk_gap = REAL_CHECK_RENTED_S if _is_rented else REAL_CHECK_S
        if realphone and hasattr(realphone, "device_checklist") and _rl.get("rooting") != sr                 and time.time() - _rl.setdefault("chk_t", {}).get(sr, 0) >= _chk_gap:
            _rl["chk_t"][sr] = time.time()
            real_job(sr, "chk", lambda d=d, sr=sr: _real_publish_check(d, sr))

def tick_orders():
    """Việc cần làm ngay (mỗi 3 giây): tạo máy mới, huỷ máy."""
    for row in get_pending("pending"):
        try:
            if not claim(row): continue
            do_create(row)
        except Exception as e:
            if getattr(e, "code", 0) != 409: print("lỗi tạo:", e)
    for row in get_pending("cancelling"):
        if not mine(row): continue
        try: do_cancel(row)
        except Exception as e: print("lỗi huỷ:", e)

def tick():
    """Việc định kỳ (mỗi 15 giây): gia hạn, hết hạn."""
    for row in get_renew():
        if not mine(row): continue
        try: do_renew(row)
        except Exception as e: print("lỗi gia hạn:", e)
    if not emu_none():
        for row in get_upgrade():
            if not mine(row): continue
            try: do_upgrade(row)
            except Exception as e: print("lỗi nâng cấp:", e)
        bg_job("disk", _bg_disk)        # 19/11: khách mua thêm bộ nhớ / nâng RAM lên bậc cao hơn → nới (luồng riêng)
    for row in get_live():
        if not mine(row): continue
        try: do_expiry(row)
        except Exception as e: print("lỗi hết hạn:", e)
    if not emu_none():
        try: release_switch_waits()
        except Exception as e: print("lỗi đổi Android chờ máy cũ:", e)

# ---------- 27/11n · 🚚 CHUYỂN MÁY KHÁCH SANG MÁY CHỦ KHÁC (giữ nguyên dữ liệu) — SQL v65 (bảng cp_moves) · phonectl / cpapi 27/11n ----------
# Admin bấm "🚚 Chuyển hết máy" trên thẻ máy chủ → mỗi máy khách thành 1 việc. Luồng riêng (_mv_loop, 5–15 giây / lần) làm cả 2 vai:
#   máy chủ ĐÍCH: nhận việc (cùng loại giả lập, bán đúng bản Android, đủ RAM / nhân / ổ cứng; máy chủ trống hơn nhận trước) → tạo máy TRỐNG
#     (create --nostart) → chờ máy chủ cũ mở file → tải: thẳng LAN / IP công khai qua cổng TLS phát hình (ghim chứng chỉ của máy chủ cũ),
#     không được thì qua Cloudflare; đứt thì tải tiếp; kiểm SHA-256 → moveset → bật máy, chờ Android lên → cp_move_commit (web đổi máy chủ
#     của máy khách sang đây) → movefin. Lỗi → cp_move_fail + xoá máy nhận dở (chỉ máy mang dấu move_in của đúng lượt đó).
#   máy chủ CŨ: máy đích sẵn sàng → cp_move_lock (khoá máy khách "🚚 Đang chuyển…") → moveout (dấu "đang chuyển" → tắt êm → mở file)
#     → done: movedrop (xoá bản cũ) · lỗi / máy chủ đích im quá MOVE_STALL_S giây: moveback (bật lại như cũ) + cp_move_unlock (trả khoá cũ).
# cloudphone.conf: MOVE=0 tắt · MOVE_PAR (máy chuyển đi cùng lúc, mặc định 2) · MOVE_IN_PAR (máy nhận cùng lúc, 1) · MOVE_STALL_S (900)
MV_ON = WIN and (not EMU_NONE) and _f("MOVE", 1) > 0
MV_PAR = max(1, min(4, int(_f("MOVE_PAR", 2))))
MV_IN_PAR = max(1, min(3, int(_f("MOVE_IN_PAR", 1))))
MV_STALL_S = max(300.0, _f("MOVE_STALL_S", 900))
MV_GONE_S = 600                    # máy chủ bên kia mất kết nối quá 10 phút → trả việc / báo lỗi
MV_LOCK_MIN = 240                  # khoá "🚚 Đang chuyển" tự hết sau 4 giờ (phòng khi mọi máy chủ đều chết giữa chừng)
MV_IO_T = 60                       # đọc mạng im quá 60 giây → nối lại, tải tiếp
MV_HTTP_OK = False                 # chỉ bộ thử: cho tải qua http:// (Cloudflare luôn https)
MV_REASON = "🚚 Đang chuyển sang máy chủ mới — dữ liệu giữ nguyên, khoảng 2–5 phút. Máy tự mở lại khi xong."
MV_DIR = os.path.join(HOME, "redroid", "move")
MV_IN_F = os.path.join(MV_DIR, "in.json")              # việc máy chủ này đang NHẬN: {mã việc: {name, dir, port, src, t}}
MV_LIVE = ("queued", "claimed", "ready", "stopping", "serving", "copying", "booting")
MV_OUT_RUN = ("stopping", "serving", "copying", "booting")
MV_IN_RUN = ("claimed", "ready", "stopping", "serving", "copying", "booting")
MV_COLS = ("id,batch,phone_id,src,want,dst,src_name,dst_name,android,engine,ram,cpu,status,token,files,bytes_total,bytes_done,size_hint,"
           "error,note,tries,created_at,step_at,src_fin,dst_fin")
MV_VIA = {"lan": "qua mạng LAN", "ip": "thẳng qua IP công khai", "cf": "qua Cloudflare"}
_mv = {"nocol": 0.0, "th": {}, "skip": {}, "later": {}, "nodes": {"t": 0.0, "rows": {}}, "sup": None, "lk": threading.RLock()}

class MvPinErr(Exception): pass

def mv_support():
    """phonectl + cpapi của máy này đã có phần chuyển máy chưa (đọc file 1 lần)."""
    if _mv["sup"] is None:
        try:
            with open(PHONECTL, encoding="utf-8") as f: a = f.read()
            with open(os.path.join(HOME, "cpapi.py"), encoding="utf-8") as f: b = f.read()
            _mv["sup"] = 'add_parser("moveout")' in a and "def move_get" in b
        except Exception: _mv["sup"] = False
    return _mv["sup"]
def mv_busy(name):
    """Máy tên name đang CHUYỂN ĐI (phonectl moveout đã ghi dấu) → các vòng khác (khoá, hết hạn, huỷ, gia hạn…) không đụng."""
    return bool(name) and os.path.exists(os.path.join(MV_DIR, f"out_{name}.json"))
def mv_now(): return now().isoformat()
def mv_q(v): return urllib.parse.quote(str(v), safe="")
def mv_json(text, tag):
    for ln in reversed((text or "").splitlines()):
        if ln.startswith(tag + " {"):
            try: return json.loads(ln[len(tag) + 1:])
            except ValueError: return None
    return None
def mv_tail(p, n=200):
    o = ((p.stdout or "") + "\n" + (p.stderr or "")).strip().splitlines()
    for ln in reversed(o):
        m = re.match(r"^[A-Z]+_(?:FAIL|WARN) (.*)$", ln.strip())
        if m: return m.group(1)[:n]
    return (o[-1] if o else f"mã {p.returncode}")[:n]
def mv_rows():
    me = mv_q('"' + NODE_ID + '"')
    flt = f"or=(status.in.({','.join(MV_LIVE)}),and(src.eq.{me},src_fin.is.false),and(dst.eq.{me},dst_fin.is.false))"
    return sb("GET", f"cp_moves?select={MV_COLS}&{flt}&order=created_at.asc&limit=400") or []
def mv_job(jid):
    try: return (sb("GET", f"cp_moves?id=eq.{jid}&select={MV_COLS}") or [None])[0]
    except Exception: return None
def mv_patch(jid, flt, body):
    body = dict(body, updated_at=mv_now())
    return sb("PATCH", f"cp_moves?id=eq.{jid}" + ("&" + flt if flt else ""), body, {"Prefer": "return=representation"}) or []
def mv_rpc(fn, args):
    try: r = sb("POST", f"rpc/{fn}", args)
    except Exception as e:
        print(f"   lỗi gọi {fn}:", e); return None
    return r if isinstance(r, dict) else None
def mv_phone(pid):
    try: return (sb("GET", f"cloud_phones?id=eq.{pid}&select=id,name,status,node,container,ram,cpu,res,fps,android,expires_at") or [None])[0]
    except Exception: return None
def mv_nodes(force=False):
    if force or time.time() - _mv["nodes"]["t"] > 20:
        try:
            rows = sb("GET", "cloud_nodes?select=id,updated_at,enabled,engine,androids,stream,metrics") or []
            _mv["nodes"] = {"t": time.time(), "rows": {r.get("id"): r for r in rows}}
        except Exception: pass
    return _mv["nodes"]["rows"]
def mv_age(nid):
    """Số giây máy chủ nid chưa báo về (không có → rất lớn)."""
    r = mv_nodes().get(nid)
    try: return (now() - parse_dt(r["updated_at"])).total_seconds() if r else 1e9
    except Exception: return 1e9
def mv_reg():
    with _mv["lk"]:
        try:
            with open(MV_IN_F, encoding="utf-8") as f: d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError): return {}
def mv_reg_set(jid, e):
    with _mv["lk"]:
        d = mv_reg()
        if e is None: d.pop(jid, None)
        else: d[jid] = e
        os.makedirs(MV_DIR, exist_ok=True); tmp = MV_IN_F + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, MV_IN_F)
def mv_running(jid):
    t = _mv["th"].get(jid); return bool(t and t.is_alive())
def mv_spawn(jid, fn, *a):
    """1 việc chỉ 1 luồng lo cùng lúc."""
    with _mv["lk"]:
        if mv_running(jid): return False
        def run():
            try: fn(*a)
            except Exception as e: print(f"[chuyển máy] lỗi {fn.__name__} ({str(jid)[:8]}):", repr(e)[:300])
            finally:
                with _mv["lk"]:
                    if _mv["th"].get(jid) is threading.current_thread(): _mv["th"].pop(jid, None)
        t = threading.Thread(target=run, daemon=True); _mv["th"][jid] = t; t.start(); return True
def mv_stale(r):
    try: return (now() - parse_dt(r.get("step_at"))).total_seconds() > MV_STALL_S
    except Exception: return False
def mv_mark(name):
    try:
        with open(os.path.join(MV_DIR, f"out_{name}.json"), encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return None

# ---- máy chủ CŨ ----
def mv_size(r):
    p = phonectl(["movesize", r["src_name"]])
    m = re.search(r"^MOVESIZE (\d+)\s*$", p.stdout or "", re.M)
    if m: mv_patch(r["id"], f"src=eq.{mv_q(NODE_ID)}", {"size_hint": int(m.group(1))})
    else: _mv["later"][r["id"]] = time.time() + 600
def mv_requeue(r, why):
    """Máy chủ đích đã nhận mà mất kết nối (chưa tắt máy cũ) → trả việc về hàng chờ cho máy chủ khác."""
    try:
        got = mv_patch(r["id"], f"src=eq.{mv_q(NODE_ID)}&dst=eq.{mv_q(r.get('dst'))}&status=in.(claimed,ready)",
                       {"status": "queued", "dst": None, "dst_name": None, "step_at": mv_now(), "note": f"{r.get('dst')}: {why}"[:300]})
        if got: print(f"[chuyển đi] {r.get('src_name')}: {r.get('dst')} {why} → trả việc về hàng chờ")
    except Exception as e: print("   lỗi trả việc:", e)
def mv_out(r, resume=False):
    jid, name = r["id"], r["src_name"]
    if not resume:
        res = mv_rpc("cp_move_lock", {"p_id": jid, "p_node": NODE_ID, "p_reason": MV_REASON, "p_min": MV_LOCK_MIN})
        if not (res or {}).get("ok"):
            if (res or {}).get("why") == "PHONE_CHANGED": print(f"[chuyển đi] {name}: máy khách đã đổi (huỷ / đổi máy chủ) → bỏ")
            return
    mk = mv_mark(name) or {}
    tok = str(mk.get("token") or "") if mk.get("job") == jid else ""
    if not re.fullmatch(r"[0-9a-f]{64}", tok): tok = secrets.token_hex(32)
    print(f"[chuyển đi] {name} → {r.get('dst')}: tắt êm máy, mở ổ dữ liệu cho máy chủ mới tải")
    p = phonectl(["moveout", name, "--job", jid, "--token", tok])
    j = mv_json(p.stdout, "MOVEOUT")
    if p.returncode != 0 or not j: return mv_src_fail(r, "máy chủ cũ chưa mở được ổ dữ liệu: " + mv_tail(p))
    files = [f for f in (j.get("files") or []) if isinstance(f, dict)]
    tot = sum(int(f.get("size") or 0) for f in files)
    got = mv_patch(jid, f"src=eq.{mv_q(NODE_ID)}&status=eq.stopping",
                   {"status": "serving", "token": tok, "files": files, "bytes_total": tot, "bytes_done": 0, "step_at": mv_now()})
    if got:
        print(f"   ✓ {name}: đã tắt, mở {len(files)} file ({tot / 2**30:.1f} GB) cho {r.get('dst')} tải"); return
    fr = mv_job(jid)                                              # việc vừa bị dừng / lỗi ở nơi khác trong lúc tắt máy
    if fr and fr.get("status") in ("failed", "cancelled"): mv_back(fr)
def mv_src_fail(r, why):
    print(f"   ✗ chuyển {r.get('src_name')}: {why}")
    res = mv_rpc("cp_move_fail", {"p_id": r["id"], "p_node": NODE_ID, "p_err": f"{NODE_ID}: {why}"[:500]})
    if res is None: _mv["later"][r["id"]] = time.time() + 30; return        # chưa gọi được web → lượt sau (máy vẫn giữ dấu, không bật)
    st = res.get("status")
    if st == "done": return mv_drop(r)                                       # máy chủ mới vừa xong đúng lúc đó → xoá bản cũ
    mv_back(dict(r, status=st or "failed"))
def mv_back(r):
    """Việc lỗi / bị dừng → máy chủ cũ đưa máy về như trước lúc chuyển (bỏ dấu, bật lại nếu trước đó đang chạy) + trả khoá cũ."""
    jid, name = r["id"], r["src_name"]
    had = mv_busy(name)
    if had:
        ph = mv_phone(r["phone_id"]) or {}
        off = ph.get("status") not in ("active", None) or ph.get("node") not in (NODE_ID, None)   # khách đã huỷ / máy đã sang chỗ khác → không bật
        p = phonectl(["moveback", name, "--job", jid] + (["--off"] if off else []))
        if p.returncode == 6: print(f"   ⚠ {name}: dấu đang chuyển là của lượt khác — không đụng")
        elif p.returncode != 0:
            _mv["later"][jid] = time.time() + 120; print(f"   ⚠ {name}: chưa đưa máy về được ({mv_tail(p)}) — 2 phút sau thử lại"); return
    res = mv_rpc("cp_move_unlock", {"p_id": jid, "p_node": NODE_ID})
    if not (res or {}).get("ok"):
        try: mv_patch(jid, f"src=eq.{mv_q(NODE_ID)}", {"src_fin": True})
        except Exception: _mv["later"][jid] = time.time() + 60; return
    if had:
        print(f"   ↩ {name}: chuyển chưa được → máy về như cũ ở {NODE_ID}")
        notify(f"⚠️ Chuyển máy <b>{name}</b> từ {NODE_ID} sang {r.get('dst') or '?'} chưa được: {str(r.get('error') or '?')[:200]}"
               f" — máy đã về như cũ ở {NODE_ID}, dữ liệu giữ nguyên.")
    mv_batch_note(r)
def mv_drop(r):
    jid, name = r["id"], r["src_name"]
    p = phonectl(["movedrop", name, "--job", jid])
    if p.returncode not in (0, 6):
        _mv["later"][jid] = time.time() + 300; print(f"   ⚠ {name}: chưa xoá được bản cũ ({mv_tail(p)}) — 5 phút sau thử lại"); return
    try: mv_patch(jid, f"src=eq.{mv_q(NODE_ID)}&status=eq.done", {"src_fin": True})
    except Exception: _mv["later"][jid] = time.time() + 60; return
    print(f"   🗑️ {name}: đã chạy ở {r.get('dst')} → xoá bản cũ ở {NODE_ID}")
    mv_batch_note(r)
def mv_batch_note(r):
    """Cả đợt (1 lần admin bấm) đã xong → nhắn admin 1 tin tóm tắt."""
    try: rows = sb("GET", f"cp_moves?batch=eq.{r['batch']}&select=status,src_fin,dst,error") or []
    except Exception: return
    if not rows or any(x.get("status") in MV_LIVE or (x.get("status") in ("done", "failed") and not x.get("src_fin")) for x in rows): return
    ok = [x for x in rows if x.get("status") == "done"]; bad = [x for x in rows if x.get("status") == "failed"]
    by = {}
    for x in ok: by[x.get("dst")] = by.get(x.get("dst"), 0) + 1
    notify(f"🚚 <b>{NODE_ID}</b>: chuyển xong {len(ok)}/{len(rows)} máy khách"
           + (" (" + " · ".join(f"{k}: {v}" for k, v in sorted(by.items())) + ")" if by else "")
           + (f" · {len(bad)} máy chưa chuyển được (vẫn ở {NODE_ID}, xem web)" if bad else "")
           + (f" · {len(rows) - len(ok) - len(bad)} máy admin dừng" if len(rows) - len(ok) - len(bad) else "") + ".")

# ---- máy chủ MỚI ----
def mv_can(r):
    """Máy chủ này nhận được việc r không: đúng giả lập + bản Android, đủ RAM / nhân / ổ cứng, máy chủ cũ còn kết nối, máy chủ trống hơn nhận trước."""
    jid = r["id"]
    if time.time() < _mv["skip"].get(jid, 0): return False
    w = r.get("want")
    if w and w != NODE_ID: return False
    e = engine()
    if e.get("emu") not in ("mumu", "ld"): return False
    if r.get("engine") and r["engine"] != e["emu"]: return False
    if not android_ok({"android": r.get("android")}): return False
    if not w and not node_enabled(): return False                 # máy chủ đang ngừng nhận máy → chỉ nhận khi admin chọn đúng máy chủ này
    if mv_age(r.get("src")) > 180: return False                    # máy chủ cũ mất kết nối → không chép được
    if r.get("size_hint") is None and age_s(r) < 180: return False  # chờ máy chủ cũ báo cỡ ổ dữ liệu (vài giây) → kiểm đủ ổ cứng trước khi nhận
    if busy_boot() or sick_why() or time.time() < _FULL["until"]: return False
    load, fr, fc = local_load(); wr, wc = want(r)
    if wr > fr + 0.01 or wc > fc + 0.01: return False
    try:
        if disk_full(): return False
        if e.get("emu") == "ld" and shutil.disk_usage(HOME).free < int(r.get("size_hint") or 0) * 1.1 + 5 * 2**30: return False   # LDPlayer: bản sao lưu tải vào HOME\redroid\move
    except Exception: pass                                         # (MuMu tải thẳng vào thư mục máy ảo — phonectl create --needgb kiểm ổ đó)
    return age_s(r) >= load * 20
def mv_claim(r):
    try: got = mv_patch(r["id"], "status=eq.queued&dst=is.null", {"status": "claimed", "dst": NODE_ID, "dst_name": None, "step_at": mv_now()})
    except Exception as e:
        print("   lỗi nhận việc chuyển máy:", e); return False
    if not got: return False
    print(f"[nhận chuyển] {r.get('src_name')} (Android {r.get('android')}, {r.get('ram')}GB · {r.get('cpu')} nhân) từ {r.get('src')} → tạo máy trống")
    mv_spawn(r["id"], mv_prep, got[0]); return True
def mv_newname(r): return "cp_" + str(r["phone_id"]).replace("-", "")[:10] + "m" + secrets.token_hex(2)
def mv_prep(r):
    jid = r["id"]; me = mv_q(NODE_ID)
    ph = mv_phone(r["phone_id"])
    if not ph or ph.get("node") != r.get("src") or ph.get("status") not in ("active", "expired"):
        mv_rpc("cp_move_fail", {"p_id": jid, "p_node": NODE_ID, "p_err": "Máy khách đã đổi (huỷ / đổi máy chủ) — không chuyển nữa"}); return
    e = mv_reg().get(jid) or {}; name = e.get("name")
    if not (name and phone_state(name)):
        name = mv_newname(r); mv_reg_set(jid, {"name": name, "src": r.get("src"), "t": time.time()})
        try: exp = parse_dt(ph.get("expires_at"))
        except Exception: exp = now() + datetime.timedelta(days=1)
        days = max(1, int(-(-(exp - now()).total_seconds() // 86400)))
        res = ph.get("res") or "720x1280"
        p = phonectl(["create", name, "--ram", str(ph.get("ram") or r.get("ram") or 2), "--cpu", str(ph.get("cpu") or r.get("cpu") or 2),
                      "--days", str(days), "--res", res, "--fps", str(ph.get("fps") or 30), "--android", str(r.get("android") or ph.get("android") or "9"),
                      "--nostart", "--movejob", jid, "--until", exp.isoformat()]
                     + (["--needgb", f"{int(r['size_hint']) / 2**30:.3f}"] if int(r.get("size_hint") or 0) > 0 else []))
        if p.returncode == 2:                                     # HẾT CHỖ lúc tạo (RAM thật ít hơn số ước) → nhường máy chủ khác
            _FULL["until"] = time.time() + FULL_COOL_S
            return mv_release(r, "hết chỗ lúc tạo máy", name)
        j = mv_json(p.stdout, "MOVEIN")
        if p.returncode != 0 or not j:
            _mv["skip"][jid] = time.time() + 1800
            return mv_release(r, "tạo máy trống lỗi: " + mv_tail(p), name)
        mv_reg_set(jid, dict(mv_reg().get(jid) or {"name": name}, dir=j.get("dir"), port=j.get("port"), idx=j.get("idx")))
    got = mv_patch(jid, f"dst=eq.{me}&status=eq.claimed", {"status": "ready", "dst_name": name, "step_at": mv_now()})
    if got: print(f"   ✓ máy trống {name} sẵn sàng — chờ {r.get('src')} tắt máy cũ")
def mv_release(r, why, name=None):
    """Chưa bắt đầu chép mà máy chủ này không làm tiếp được → trả việc về hàng chờ (máy chủ khác nhận) + xoá máy trống."""
    try: mv_patch(r["id"], f"dst=eq.{mv_q(NODE_ID)}&status=in.(claimed,ready)",
                  {"status": "queued", "dst": None, "dst_name": None, "step_at": mv_now(), "note": f"{NODE_ID}: {why}"[:300]})
    except Exception as e: print("   lỗi trả việc:", e)
    print(f"   ↪ trả việc chuyển {r.get('src_name')} về hàng chờ ({why})")
    mv_cleanup(r["id"], name)
def mv_cleanup(jid, name=None):
    """Xoá máy nhận dở + file tải dở của việc jid (phonectl moveabort chỉ xoá máy mang đúng dấu của việc này). True = đã dọn xong."""
    e = mv_reg().get(jid) or {}; name = name or e.get("name")
    junk = [os.path.join(e["dir"], "data.vdi.cbmove")] if e.get("dir") else []
    try: junk += [os.path.join(MV_DIR, x) for x in os.listdir(MV_DIR) if x.startswith(f"in_{jid}_")]
    except OSError: pass
    for f in junk:
        try: os.remove(f)
        except OSError: pass
    if name:
        p = phonectl(["moveabort", name, "--job", jid])
        if p.returncode == 6: print(f"   ⚠ {name} không phải máy nhận của lượt {jid[:8]} — không xoá")
        elif p.returncode != 0:
            _mv["later"][jid] = time.time() + 300; print(f"   ⚠ chưa xoá được máy nhận dở {name} ({mv_tail(p)}) — 5 phút sau thử lại"); return False
    mv_reg_set(jid, None); return True
def mv_dst_fail(r, why):
    print(f"   ✗ nhận {r.get('src_name')} từ {r.get('src')} lỗi: {why}")
    res = mv_rpc("cp_move_fail", {"p_id": r["id"], "p_node": NODE_ID, "p_err": f"{NODE_ID}: {why}"[:500]})
    if res is None: _mv["later"][r["id"]] = time.time() + 30; return
    if res.get("status") == "done": return
    mv_abort(r)
def mv_abort(r):
    if mv_cleanup(r["id"], (mv_reg().get(r["id"]) or {}).get("name") or r.get("dst_name")):
        try: mv_patch(r["id"], f"dst=eq.{mv_q(NODE_ID)}", {"dst_fin": True})
        except Exception: pass
def mv_orphan(jid):
    """Máy nhận dở của việc không còn là của máy chủ này (trả về hàng chờ / máy chủ khác nhận / đã xong) → dọn hoặc chốt."""
    j = mv_job(jid)
    if j and j.get("dst") == NODE_ID and j.get("status") == "done": return mv_fin(j)
    if j and j.get("dst") == NODE_ID and j.get("status") in MV_LIVE: return            # vẫn đang làm (vòng sau lo)
    mv_cleanup(jid)
def mv_paths(src):
    """Đường tải file từ máy chủ cũ, thử lần lượt: LAN (cùng mạng) → IP công khai → Cloudflare. LAN / IP: TLS cổng phát hình, ghim chứng chỉ."""
    st = src.get("stream") if isinstance(src.get("stream"), dict) else {}
    cert = str(st.get("cert") or "").lower(); lan, pub = [], []
    mine = (mv_nodes().get(NODE_ID) or {}).get("stream")
    my_lan = next((str(d.get("host") or "") for d in ((mine or {}).get("direct") or []) if isinstance(d, dict) and d.get("lan")), "") if isinstance(mine, dict) else ""
    if re.fullmatch(r"[0-9a-f]{64}", cert):
        for d in st.get("direct") or []:
            if not isinstance(d, dict) or not d.get("host") or not d.get("port"): continue
            h = str(d["host"])
            if d.get("lan"):
                if my_lan and my_lan.rsplit(".", 1)[0] == h.rsplit(".", 1)[0]: lan.append(("lan", h, int(d["port"]), cert))   # cùng mạng LAN → nhanh nhất
            else: pub.append(("ip", h, int(d["port"]), cert))
    out = lan + pub
    base = str(st.get("api") or ((src.get("metrics") or {}).get("base") if isinstance(src.get("metrics"), dict) else "") or "").rstrip("/")
    if base.startswith("https://") or (MV_HTTP_OK and base.startswith("http://")): out.append(("cf", base, None, None))
    return out
def mv_open(path, jid, fn, off, tok, z):
    kind, host, port, pin = path
    q = f"/cpapi/move/{jid}/{fn}?off={int(off)}&z={1 if z else 0}"
    hd = {"X-CB-Move": tok, "User-Agent": "cloudphoned-move/27.11n", "Accept-Encoding": "identity"}
    if kind in ("lan", "ip"):
        ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        c = http.client.HTTPSConnection(host, port, timeout=8, context=ctx); c.connect()
        if hashlib.sha256(c.sock.getpeercert(binary_form=True) or b"").hexdigest() != pin:
            c.close(); raise MvPinErr(f"{host}:{port} không phải máy chủ cũ (chứng chỉ không khớp)")
    else:
        u = urllib.parse.urlsplit(host)
        c = (http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=8, context=ssl.create_default_context()) if u.scheme == "https"
             else http.client.HTTPConnection(u.hostname, u.port or 80, timeout=8))
        c.connect(); q = u.path.rstrip("/") + q
    c.sock.settimeout(MV_IO_T)
    c.request("GET", q, headers=hd)
    resp = c.getresponse()
    if resp.status != 200:
        b = resp.read(300); c.close(); raise IOError(f"HTTP {resp.status} {b[:160].decode('utf-8', 'replace')}")
    return c, resp
def mv_sha(path, bs=4 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(bs)
            if not b: return h.hexdigest()
            h.update(b)
def mv_fetch(jid, f, dest, paths, tok, prog):
    """Tải 1 file về dest (tải tiếp từ phần đã có), kiểm SHA-256. Sai → tải lại từ đầu 1 lần. Đường nào đang chạy được thì dùng tiếp."""
    size, sha, fn = int(f["size"]), str(f["sha256"]).lower(), f["n"]
    good = None
    for attempt in (1, 2):
        have = os.path.getsize(dest) if os.path.exists(dest) else 0
        if have > size: os.remove(dest); have = 0
        prog["cur"] = have; fails = 0; t_end = time.time() + 6 * 3600
        while have < size:
            if prog.get("gone"): raise RuntimeError("lượt chuyển đã dừng")
            moved = False; last = ""
            for pth in ([good] if good else []) + [x for x in paths if x != good]:
                try: c, resp = mv_open(pth, jid, fn, have, tok, pth[0] != "lan")
                except Exception as e:
                    last = f"{MV_VIA.get(pth[0], pth[0])}: {e}"; continue
                dz = zlib.decompressobj() if resp.getheader("X-CB-Z") == "1" else None; n0 = have
                try:
                    with open(dest, "ab") as out:
                        while not prog.get("gone"):
                            b = resp.read(1 << 20)
                            if not b: break
                            if dz: b = dz.decompress(b)
                            if b:
                                b = b[: size - have]; out.write(b); have += len(b); prog["cur"] = have
                        if dz and not prog.get("gone") and have < size:
                            t_ = dz.flush()[: size - have]; out.write(t_); have += len(t_); prog["cur"] = have
                except Exception as e: last = f"{MV_VIA.get(pth[0], pth[0])}: {e}"
                finally:
                    try: c.close()
                    except Exception: pass
                if have > n0: moved = True; good = pth; prog["via"] = pth[0]
                if have >= size or prog.get("gone"): break
            if have >= size or prog.get("gone"): continue
            if not moved:
                fails += 1
                if fails > 40 or time.time() > t_end: raise IOError(f"không tải được {fn} ({last or 'không có đường nối'})")
                time.sleep(min(60, 3 * fails))
        if prog.get("gone"): raise RuntimeError("lượt chuyển đã dừng")
        if mv_sha(dest) == sha: return
        os.remove(dest); prog["cur"] = 0
        print(f"   ⚠ {fn}: tải về sai SHA-256 → tải lại từ đầu")
    raise IOError(f"{fn}: tải về sai SHA-256 2 lần liền")
def mv_copy(r):
    jid = r["id"]; me = mv_q(NODE_ID); e = mv_reg().get(jid) or {}
    name = e.get("name") or r.get("dst_name")
    if not name or not phone_state(name): return mv_dst_fail(r, "máy chủ mới không còn máy trống đã tạo")
    if r.get("status") == "serving":
        got = mv_patch(jid, f"dst=eq.{me}&status=eq.serving", {"status": "copying", "bytes_done": 0, "step_at": mv_now()})
        if not got: return
        r = got[0]
    files = [f for f in (r.get("files") or []) if isinstance(f, dict) and f.get("n") and f.get("sha256")]
    tok = str(r.get("token") or "")
    if not files or not tok: return mv_dst_fail(r, "máy chủ cũ chưa báo file / mã tải")
    if any(f["n"] == "data.vdi" for f in files) and not e.get("dir"): return mv_dst_fail(r, "không biết thư mục máy trống")
    paths = mv_paths(mv_nodes(True).get(r.get("src")) or {})
    if not paths: return mv_dst_fail(r, "không biết đường tới máy chủ cũ (máy chủ cũ chưa báo đường nối)")
    tot = sum(int(f.get("size") or 0) for f in files)
    prog = {"done": 0, "cur": 0, "t0": time.time(), "via": "", "stop": False}
    def ticker():                                                 # tiến độ 5 giây / lần = "nhịp sống" cho máy chủ cũ
        while not prog["stop"]:
            time.sleep(5)
            if prog["stop"]: break
            b = prog["done"] + prog["cur"]
            try:
                got = mv_patch(jid, f"dst=eq.{me}&status=eq.copying", {"bytes_done": b, "rate_kbs": int(b / 1024 / max(1.0, time.time() - prog["t0"])),
                                                                       "step_at": mv_now(), "note": MV_VIA.get(prog["via"]) or None})
                if not got: prog["gone"] = True                   # việc bị huỷ / lỗi ở nơi khác → thôi tải
            except Exception: pass
    th = threading.Thread(target=ticker, daemon=True); th.start()
    out = {}
    try:
        for f in files:
            dest = os.path.join(e["dir"], "data.vdi.cbmove") if f["n"] == "data.vdi" else os.path.join(MV_DIR, f"in_{jid}_{f['n']}")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            mv_fetch(jid, f, dest, paths, tok, prog)
            out[f["n"]] = dest; prog["done"] += int(f["size"]); prog["cur"] = 0
    except Exception as ex:
        if prog.get("gone"): return                               # vòng sau dọn (việc đã failed / cancelled)
        return mv_dst_fail(r, f"tải ổ dữ liệu lỗi: {ex}"[:300])
    finally:
        prog["stop"] = True
    data = out.get("data.vdi") or out.get("vm.ldbk")
    if not data: return mv_dst_fail(r, "máy chủ cũ không gửi ổ dữ liệu")
    p = phonectl(["moveset", name, "--file", data, "--job", jid] + (["--rec", out["rec.json"]] if out.get("rec.json") else []))
    if p.returncode != 0: return mv_dst_fail(r, "đưa dữ liệu vào máy mới lỗi: " + mv_tail(p))
    for ln in (p.stdout or "").splitlines():                        # dòng ghi chú của phonectl (mã ổ, khác bản MuMu…) → nhật ký
        if ln.startswith("   ") and ln.strip(): print(f"   {name}:{ln.rstrip()}")
    print(f"   ✓ đã chép {tot / 2**30:.1f} GB của {r.get('src_name')} ({MV_VIA.get(prog['via'], '?')}, {tot / 2**20 / max(1.0, time.time() - prog['t0']):.0f} MB/s) → bật máy")
    got = mv_patch(jid, f"dst=eq.{me}&status=eq.copying", {"status": "booting", "bytes_done": tot, "step_at": mv_now()})
    if got: mv_boot(got[0])
def mv_boot(r):
    jid = r["id"]; me = mv_q(NODE_ID); e = mv_reg().get(jid) or {}
    name = e.get("name") or r.get("dst_name")
    if not name or not phone_state(name): return mv_dst_fail(r, "máy chủ mới không còn máy đã nhận")
    ph = mv_phone(r["phone_id"]) or {}
    if ph.get("status") == "active":                              # máy đang thuê: bật + chờ Android lên mới đổi máy chủ (máy chờ gia hạn: để tắt)
        stop = {"v": False}
        def beat():
            while not stop["v"]:
                time.sleep(30)
                if stop["v"]: break
                try: mv_patch(jid, f"dst=eq.{me}&status=eq.booting", {"step_at": mv_now()})
                except Exception: pass
        threading.Thread(target=beat, daemon=True).start()
        try:
            p = phonectl(["waitboot", name, "--noapps"])         # máy đang tắt → bật rồi chờ Android lên (root / proxy / bộ nhớ của khách áp lại)
            if p.returncode in (5, 124):
                print(f"   … {name}: Android chưa lên → ép khởi động lại 1 lần")
                phonectl(["restart", name, "--force"]); p = phonectl(["waitboot", name, "--noapps"])
        finally: stop["v"] = True
        if p.returncode != 0: return mv_dst_fail(r, "máy ở máy chủ mới bật lên mà Android chưa chạy — " + mv_tail(p))
    ps = phone_state(name) or {}
    try: port = int(ps.get("port") or 0)
    except (TypeError, ValueError): port = 0
    res = mv_rpc("cp_move_commit", {"p_id": jid, "p_node": NODE_ID, "p_name": name, "p_port": port, "p_stream_url": stream_url(port) if port else ""})
    if not (res or {}).get("ok"):
        print(f"   ✗ chưa đổi máy chủ được cho {r.get('src_name')}: {res}"); _mv["later"][jid] = time.time() + 10; return
    print(f"   ✓ {r.get('src_name')} → {name}: đã chạy ở {NODE_ID}, web đã đổi máy chủ (dữ liệu giữ nguyên)")
    mv_fin(dict(r, status="done"), res.get("expires_at"))
def mv_fin(r, exp=None):
    jid = r["id"]; e = mv_reg().get(jid) or {}; name = e.get("name") or r.get("dst_name")
    if name and phone_state(name):
        if not exp: exp = (mv_phone(r["phone_id"]) or {}).get("expires_at")
        p = phonectl(["movefin", name, "--job", jid] + (["--until", str(exp)] if exp else []))
        if p.returncode not in (0, 6): _mv["later"][jid] = time.time() + 60; return
    mv_reg_set(jid, None)
    try: mv_patch(jid, f"dst=eq.{mv_q(NODE_ID)}", {"dst_fin": True})
    except Exception: pass

def mv_tick():
    """1 vòng: làm phần việc của máy chủ này (cũ / mới), nhận việc mới nếu còn chỗ. Trả số giây nghỉ tới vòng sau."""
    if not MV_ON or time.time() < _mv["nocol"] or not mv_support(): return 30
    try: rows = mv_rows()
    except urllib.error.HTTPError as e:
        if e.code in (400, 404):
            _mv["nocol"] = time.time() + 600; print("   (web chưa chạy SQL v65 — chưa chuyển máy được, 10 phút sau hỏi lại)"); return 30
        raise
    t = time.time(); busy = False
    out_run = sum(1 for r in rows if r.get("src") == NODE_ID and r.get("status") in MV_OUT_RUN)
    for r in rows:                                                # --- máy chủ CŨ ---
        if r.get("src") != NODE_ID: continue
        busy = True; jid = r["id"]; st = r.get("status")
        if mv_running(jid) or t < _mv["later"].get(jid, 0): continue
        if st == "queued" and r.get("size_hint") is None: mv_spawn(jid, mv_size, r)
        elif st in ("claimed", "ready") and r.get("dst") and mv_age(r["dst"]) > MV_GONE_S: mv_requeue(r, "mất kết nối")
        elif st == "ready" and out_run < MV_PAR: out_run += 1; mv_spawn(jid, mv_out, r, False)
        elif st == "stopping": mv_spawn(jid, mv_out, r, True)     # cloudphoned vừa khởi động lại giữa lúc tắt máy → làm tiếp
        elif st in ("serving", "copying", "booting") and mv_stale(r):
            mv_spawn(jid, mv_src_fail, r, f"máy chủ mới ({r.get('dst')}) không báo tiến độ quá {int(MV_STALL_S // 60)} phút")
        elif st == "done" and not r.get("src_fin"): mv_spawn(jid, mv_drop, r)
        elif st in ("failed", "cancelled") and not r.get("src_fin"): mv_spawn(jid, mv_back, r)
    in_run = 0; mine = set()
    for r in rows:                                                # --- máy chủ MỚI ---
        if r.get("dst") != NODE_ID: continue
        busy = True; jid = r["id"]; st = r.get("status"); mine.add(jid)
        if st in MV_IN_RUN: in_run += 1
        if mv_running(jid) or t < _mv["later"].get(jid, 0): continue
        if st == "claimed": mv_spawn(jid, mv_prep, r)
        elif st == "ready" and mv_age(r.get("src")) > MV_GONE_S: mv_spawn(jid, mv_release, r, "máy chủ cũ mất kết nối")
        elif st in ("stopping", "serving") and mv_age(r.get("src")) > MV_GONE_S:     # máy cũ đã tắt mà máy chủ cũ mất kết nối → lỗi (máy chủ cũ bật lại khi về)
            mv_spawn(jid, mv_dst_fail, r, f"máy chủ cũ ({r.get('src')}) mất kết nối quá {MV_GONE_S // 60} phút")
        elif st in ("serving", "copying"): mv_spawn(jid, mv_copy, r)
        elif st == "booting": mv_spawn(jid, mv_boot, r)
        elif st == "done" and not r.get("dst_fin"): mv_spawn(jid, mv_fin, r)
        elif st in ("failed", "cancelled") and not r.get("dst_fin"): mv_spawn(jid, mv_abort, r)
    for jid in list(mv_reg()):                                    # máy nhận dở của việc không còn là của máy chủ này → dọn
        if jid not in mine and not mv_running(jid) and t >= _mv["later"].get(jid, 0): busy = True; mv_spawn(jid, mv_orphan, jid)
    if in_run < MV_IN_PAR:                                        # --- nhận việc mới ---
        for r in rows:
            if r.get("status") == "queued" and not r.get("dst") and r.get("src") != NODE_ID and mv_can(r) and mv_claim(r): busy = True; break
    return 5 if busy else 15

def _mv_loop():
    time.sleep(20)
    while True:
        w = 15
        if _ng["park"]: time.sleep(30); continue        # 30/11e
        try: w = mv_tick() or 15
        except Exception as e: print("lỗi chuyển máy:", e)
        time.sleep(w)

if __name__ == "__main__":
    try: sys.stdout.reconfigure(line_buffering=True)   # in log ngay để xem bằng journalctl
    except Exception: pass
    _loop_t[0] = time.time()
    threading.Thread(target=_alive_loop, daemon=True).start()  # 10/12z: báo "còn sống" ngay từ đầu (memfix / đọc máy mẫu chậm không làm web báo Bảo trì)
    print(f"cloudphoned bản 10/12z chạy — đọc {SB} mỗi {POLL}s. Ctrl+C để dừng. Tự ngừng / tự nhận máy theo mức đầy: BẬT (web admin chỉnh ngưỡng)."
          + (f" Card đồ hoạ ≥ {GPU_HOT}°C → tạm ngừng nhận máy mới + báo Telegram." if GPU_HOT else "")
          + (" Theo dõi tắt ngang / sập Windows (41/1001/6008)." if WIN else "")
          + (" Cân CPU giữa 2 CPU (dời máy ảo từ CPU nóng sang CPU nguội)." if CF_ON else "")
          + (f" Đổi Android gặp máy chủ đầy → giữ đơn chờ chỗ trống tối đa {SW_WAIT_MIN:g} phút." if SW_WAIT_MIN > 0 else "")
          + " Khách đổi máy chủ (SQL v67) → máy mới không tạo lại ở máy chủ cũ."
          + (f" Đơn mới / đổi Android → máy chủ trống nhất nhận (nhường {PREFER_S:g} giây)." if PREFER_S > 0 else ""))
    if WIN: print("Tự cập nhật theo máy chủ khác (23/11f): " + ("BẬT — bản mới chạy ổn ở 1 máy chủ đủ lâu (web admin đặt, mặc định 20 phút) thì máy này tự cập nhật; "
                                                              "tắt riêng máy này: TU_CAP_NHAT=0" if FOLLOW_ON else "TẮT ở máy chủ này (TU_CAP_NHAT=0)"))
    print("Bộ nhớ máy khách (19/11a): máy MỚI theo cấu hình (web: bậc RAM → GB) · khách mua thêm bộ nhớ → máy chủ nới ngay, không tắt máy"
          + ("" if phonectl_disk() else " — ⚠ phonectl máy này CHƯA có lệnh disk (chạy lệnh A)"))
    if WIN: print("Tự dọn máy khách web đã HUỶ còn sót trên máy chủ (kể cả máy mất tên): ~1 phút sau khi bật, rồi 10 phút / lần (17/11f: tự dọn máy đã huỷ)")
    if SICK_MIN > 0: print(f"Máy mới tạo ra mà không lên → tự ngừng nhận đơn mới {SICK_MIN:g} phút + báo admin (máy chủ hỏng không giành đơn nữa)")
    if STUCK_MIN > 0: print(f"Đơn tạo máy quá {STUCK_MIN:g} phút chưa lên → tự huỷ + hoàn tiền, báo khách tạo máy mới (SQL v36) · máy tạo dở của đơn đó tự xoá")
    if BOOT_MAX > 0: print(f"Đang có ≥ {BOOT_MAX} máy mới chưa lên, hoặc 1 máy mới chờ quá {BOOT_SLOW_S / 60:g} phút → tạm không nhận đơn mới (đơn sang máy chủ khác)")
    if NEAR_PCT > 0: print(f"Đơn admin chọn máy chủ này lúc đã đầy ≥ {NEAR_PCT:g}% → tự chuyển sang máy chủ còn trống nhất (trống hơn ≥ {NEAR_GAP:g} điểm)")
    if WIN and CAP_CPU > 0: print(f"Trần mỗi máy chủ: {CAP_CPU:g} nhân (≤ luồng × {CPU_SELL_X:g} − {CPU_KEEP:g}) · {cap_ram():g}GB RAM ({"tự theo RAM thật " + format(CAP_RAM_PCT, "g") + "%" if CAP_RAM_AUTO else "CAP_RAM đặt tay"}) · hết chỗ lúc tạo máy → trả đơn cho máy chủ khác")
    if WIN:                                 # 28/11h: CPU đủ mọi nhóm (máy 2 CPU) · RAM chính
        try:
            ci = win_cpu_info(force=True); t_r0 = meminfo()[0]
            print(f"CPU (28/11h): {ci['sockets'] or '?'} CPU · {ci['threads']} luồng · {ci['groups']} nhóm"
                  + (f" · {ci['name']}" if ci.get("name") else "") + f" · RAM chính {t_r0:.0f} GB — bán máy theo RAM chính + luồng của mọi CPU; "
                  "card / ổ / CPU nóng làm ngừng nhận thì web ghi rõ lý do (không còn hiện CPU / RAM đầy giả)")
        except Exception as e: print("lỗi đọc CPU:", e)
    if not emu_none():
        try:                                    # nới RAM cho máy đang chạy (chống văng app khi hết RAM)
            r = phonectl(["memfix"]); print(r.stdout.strip())
        except Exception as e: print("lỗi memfix:", e)
    print(f"Server: {NODE_ID} ({'CHÍNH' if PRIMARY else 'phụ'}) · {BASE}" + (" · CHẾ ĐỘ CHỈ MÁY THẬT (EMU=none)" if emu_none() else "") + (" · MAY_CHINH=1" if may_chinh() else ""))
    print("Ngừng nhận máy mới khi: đã cấp ≥ %g%% sức chứa (%s) · CPU TB 5 phút ≥ %d%% · RAM ≥ %d%% · ổ cứng ≥ %d%% · card đồ hoạ TB 5 phút %s · VRAM %s (GPU_BUSY_PCT / VRAM_BUSY_PCT, 0 = tắt)"
          % (FULL_PCT if WIN else LIMIT_PCT, "FULL_PCT" if WIN else "LIMIT_PCT", CPU_BUSY, RAM_BUSY, DISK_BUSY, "≥ %d%%" % GPU_BUSY if GPU_BUSY else "TẮT", "≥ %d%%" % VRAM_BUSY if VRAM_BUSY else "TẮT"))
    e = engine(); print(f"Giả lập: {e['emu'] or '?'} · nhận đơn Android: "
                        + ("CHỈ MÁY THẬT (EMU=none, không bán máy ảo)" if emu_none() else
                           (f"KHÔNG bản nào — thiếu máy mẫu {', '.join(e.get('missing') or []) or '?'} (tạo trong giả lập, đúng tên, để tắt)"
                            if e.get("none") else (', '.join(e['androids']) or 'mọi bản'))))
    if WIN and not emu_none(): print("Máy rảnh tự ngủ: " + ("BẬT (web idle_sleep / IDLE_SLEEP=1) — máy ở màn hình chính, không ai xem, CPU thấp lâu → tắt; khách mở máy tự bật lại"
                                     if IDLE_ON and ngu_on() else "TẮT (10/12c) — máy không bao giờ tự ngủ")
                                    + (f" · máy không ai dùng ≥ {idle_purge_days():g} ngày tự xoá vĩnh viễn" if IDLE_ON and idle_purge_days() > 0 else ""))
    if WIN and not emu_none():
        _rr_load()
        print(f"Máy ngủ giữ RAM (SLEEP_RAM): bằng RAM thật 1 máy đang chạy dùng (mức cao nhất {RATIO_HOURS} giờ, tối thiểu "
              f"{RATIO_FLOOR:.0%} RAM cấp) ÷ RAM_OVER {WIN_RAM_OVER:g} → hiện giữ {ram_ratio() / WIN_RAM_OVER:.0%} RAM cấp của máy ngủ")
    print("🪪 Gác trùng tên máy chủ (30/11e): " + (f"BẬT — máy khác cũng báo cáo với NODE_ID={NODE_ID} mà máy khách cũ của tên đó không nằm ở đây → máy này tự dừng + tự sửa tên"
                                                    if NODE_GUARD else "TẮT (NODE_GUARD=0)"))
    if not emu_none(): adopt_old()
    n = 0; last = 0.0; _rootjob = [None]
    threading.Thread(target=_hb_loop, daemon=True).start()     # báo "còn sống" lên web ở luồng riêng
    if GF_ON and not emu_none(): threading.Thread(target=_gf_loop, daemon=True).start()   # 27/11a: chia đều card đồ hoạ giữa các máy khách
    if CF_ON and not emu_none(): threading.Thread(target=_cf_loop, daemon=True).start()   # 06/12d: cân CPU giữa 2 CPU (dời máy ảo sang CPU nguội)
    if not emu_none(): threading.Thread(target=_stuck_loop, daemon=True).start()  # 16/11f: đơn tạo máy treo quá lâu → tự huỷ + hoàn tiền (luồng riêng)
    if REAL_ON:
        if emu_none():
            try: check_real_cpapi_on_startup()
            except Exception as e: print("lỗi kiểm cpapi.py lúc khởi động:", e)
        threading.Thread(target=_real_loop, daemon=True).start()   # 28/11e: 📱 máy thật cắm USB — báo máy đang cắm, pin, lần thấy
        if REAL_LAN:
            threading.Thread(target=_box_fast_loop, daemon=True).start()   # 17/12r11: ⚡ quét USB nhanh 2s cho Box P30 — mở LAN 5555 + báo ✅ tức thì
        threading.Thread(target=_real_undoze_loop, daemon=True).start()   # 02/01r10: mở xem máy trống là gỡ ép ngủ ngay
        print("📱 Máy thật (BlueReal, SQL v70): BẬT — điện thoại cắm USB (bật Gỡ lỗi USB) tự hiện ở admin › 📱 Máy thật"
              + ("" if REAL_WIPE else " · TỰ DỌN MÁY: TẮT (REAL_WIPE=0)")
              + (" · tự động: thêm kho / chuẩn bị / ngủ đông / xoá sạch mềm + tự kiểm" if REAL_AUTO else " · tự động: TẮT")
              + (" · REAL_AUTO_READY=1 (tự đẩy Sẵn sàng)" if REAL_AUTO_READY else " · REAL_AUTO_READY=0 (chờ admin duyệt)")
              + (f" · chống phá máy (cbguard): BẬT — tắt nguồn → khởi động lại, CPU/GPU ≤ {REAL_PERF_PCT}%" + (" · khoá trang Cài đặt: BẬT" if REAL_PAGE_LOCK else " · khoá trang Cài đặt: TẮT (REAL_PAGE_LOCK=0)") if REAL_GUARD else " · cbguard: TẮT")
              + (" · ghim pin 100%: BẬT (mọi máy, REAL_BAT_FULL=2)" if REAL_BAT_FULL >= 2 else (" · ghim pin 100%: BẬT (bo không pin)" if REAL_BAT_FULL == 1 else " · ghim pin 100%: TẮT (REAL_BAT_FULL=0)"))
              + (" · game cấm ADB: tự tắt thật Gỡ lỗi USB (REAL_ADB_OFF=1)" if REAL_ADB_OFF else " · game cấm ADB: TẮT (REAL_ADB_OFF=0)")
              + (" · giữ RAM trống: BẬT (S9/S9+, REAL_RAM=1)" if REAL_RAM else " · giữ RAM trống: TẮT (REAL_RAM=0)")
              + (" · khoá âm thanh máy thật: BẬT (REAL_MUTE=1, loa + rung = 0)" if REAL_MUTE else " · khoá âm thanh máy thật: TẮT (REAL_MUTE=0)"))
        print(real_root_banner())
    alive_mark(start=True)                                     # 28/11f: máy chủ vừa tắt bao lâu → không tính vào thời gian máy khách không dùng
    print("🧹 Tự dọn máy kẹt (28/11f, SQL v71): " + ("BẬT — ~5 phút / lần" if CLEAN_ON else "TẮT (AUTO_CLEAN=0)")
          + (f" · 💤 máy không ai mở quá N ngày (admin đặt, mặc định 8) → xoá vĩnh viễn, không hoàn tiền" if WIN and IDLE_ON else "")
          + " · 🕒 đồng hồ lệch: tự bù" + (" + tự chỉnh giờ Windows" if WIN and CLOCK_FIX else ""))
    if MV_ON and not emu_none():
        threading.Thread(target=_mv_loop, daemon=True).start()     # 27/11n: 🚚 chuyển máy khách sang máy chủ khác (giữ dữ liệu)
        print(f"🚚 Chuyển máy sang máy chủ khác (27/11n): BẬT — chuyển đi {MV_PAR} máy / nhận {MV_IN_PAR} máy cùng lúc"
              + ("" if mv_support() else " · ⚠ phonectl / cpapi máy này chưa có phần chuyển máy (chạy lệnh A cập nhật)"))
    if TS_ON and not emu_none():
        _ts_load(); _loop_t[0] = time.time()
        threading.Thread(target=_ts_loop, daemon=True).start()
        print(f"Tự kiểm · tự sửa (TUSUA): lệnh phonectl có hạn chờ · phần nhận đơn đứng quá {TS_STUCK_MIN:g} phút → tự khởi động lại"
              + (" · phát hình đóng cổng ~3 phút → bật lại · màn hình máy khách tắt → bật sáng" if WIN else "") + " · nhật ký: 🩺 tự sửa (14/11)")
    else:
        print("Tự kiểm · tự sửa: TẮT (EMU=none / TUSUA=0)")
    while True:
        _loop_t[0] = time.time()
        if _ng["park"]:                             # 30/11e: 🪪 máy khác mới là chủ tên NODE_ID → không nhận đơn / khoá / dọn / đụng máy nào;
            if WIN and FOLLOW_ON and n % 100 == 17: bg_job("follow", _bg_follow)   #   vẫn tự cập nhật (bản sửa tới được) — vòng báo cáo tự gỡ đỗ khi hết trùng
            n += 1; time.sleep(3); continue
        try: tick_orders(); _ts["err_t"] = 0.0      # đơn mới: kiểm tra mỗi 3 giây → nhận đơn gần như tức thì
        except Exception as e:
            print("lỗi vòng lặp:", e)
            _ts["err_t"] = _ts["err_t"] or time.time(); _ts["err_msg"] = str(e)[:160]
        if time.time() - last < 15:
            time.sleep(3); continue
        last = time.time()
        try: tick()
        except Exception as e: print("lỗi vòng lặp:", e)
        if not emu_none():
            bg_job("connect", _bg_connect)      # mỗi 15 giây: máy nào rớt kết nối thì nối lại (tránh màn xám) — luồng riêng (13/11)
            if n % 2 == 0:                      # ~30 giây: khoá / mở khoá / bật lại máy (báo cáo tài nguyên chạy ở luồng riêng _hb_loop)
                try: do_locks()
                except Exception as e: print("lỗi khoá máy:", e)
            if IDLE_ON and n % 8 == 3:          # ~2 phút: máy rảnh lâu → cho NGỦ (luồng riêng, không chặn việc nhận đơn)
                if _idle["th"] is None or not _idle["th"].is_alive():
                    _idle["th"] = threading.Thread(target=idle_job, daemon=True); _idle["th"].start()
        if n % 4 == 1:                      # ~1 phút: 🛡️ bot gác bảo mật — nhắn Telegram cảnh báo, quét 5 phút / lần
            try: sec_tick()
            except Exception as e: print("lỗi bot gác:", e)
        if not emu_none() and n % 20 == 5:                     # ~5 phút: cài app còn thiếu (máy nào lỡ) + mở quyền cài APK cho app khách mới cài
            bg_job("apps", _bg_apps)        # luồng riêng (13/11): trước chạy ở vòng chính → 1 máy cài APK treo (chờ tới 15 phút / file)
                                            # là cả máy chủ không nhận đơn
        if WIN and not emu_none() and (n == 4 or n % 40 == 20): # 17/11f: tự dọn máy đã huỷ — ~1 phút sau khi bật (máy chủ vừa khởi động lại: máy khách huỷ lúc
            bg_job("dondep", _bg_dondep)    #   máy chủ tắt được xoá ngay) rồi ~10 phút / lần (trước 30 phút): xoá hẳn máy web đã huỷ còn sót
        if WIN and not emu_none() and (n == 8 or n % 40 == 30):   # 09/12n · ~2 phút sau khi bật rồi ~10 phút / lần: MuMu lẫn quyền → tự sửa
            bg_job("quyen", _bg_quyen)
        if WIN and FOLLOW_ON and n % 20 == 17:   # 23/11f · ~5 phút: máy chủ khác đã chạy ổn bản mới → tự cập nhật theo (luồng riêng)
            bg_job("follow", _bg_follow)
        if WIN and RELAY_AUTO and n % 4 == 3:                  # 11/12i · ~1 phút: dò nhanh trung chuyển đang dùng (TCP tới frps) — hỏng 2 lần liền → vnrelay chạy ngay
            bg_job("relayfast", _bg_relayfast)
        if WIN and RELAY_AUTO and relay_due(n, time.time()):   # 30/11a · 11/12h: ~3 phút sau khi bật rồi 30 phút ĐỒNG HỒ THẬT / lần: VPS trung chuyển (vnrelay.py)
            bg_job("relay", _bg_relay)                          #   11/12i: vnrelay xin sớm hơn (next_s 120 / 300) khi đang đi dự phòng / vừa chuyển
        if WIN and not emu_none() and n % 20 == 15:            # 10/12c · ~5 phút xem tới lượt chưa: 🖼 ảnh nền CloudBlue cho mọi máy đang chạy (6 giờ / lần)
            bg_job("wpall", _bg_wp_all)
        if WIN and not emu_none() and n % 8 == 5:              # 03/12b · ~2 phút: 🏠 CloudBlue Home (công tắc web, canh khách đổi / gỡ) + 🔎 quét nhãn giả lập
            bg_job("home", _bg_home)
        if not emu_none() and n % 20 == 9:                     # 28/11f · ~5 phút: 🧹 tự dọn máy kẹt (SQL v71) + 💤 máy không mở N ngày + 🕒 đồng hồ lệch
            bg_job("clean", _bg_clean)
        alive_mark()                        # 28/11f: mốc "máy chủ còn chạy" (máy chủ tắt bao lâu thì không tính vào thời gian máy không dùng)
        if not emu_none() and n % 20 == 12:                    # ~5 phút: máy nào chưa root → tự root (chạy nền, không chặn việc nhận đơn)
            try:
                if _rootjob[0] is None or _rootjob[0].poll() is not None:
                    _rootjob[0] = subprocess.Popen(["python3", PHONECTL, "rootfix", "--all"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception as e: print("lỗi tự root:", e)
        n += 1
        time.sleep(3)
